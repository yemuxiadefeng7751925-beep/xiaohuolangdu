"""任务调度：同一时刻只跑一个任务（标注情绪 / 合成语音 / 封装 / 一键朗读），后台线程 + 协作式暂停/停止。
显存策略（GTX 1080 8G 装不下两个模型）：35B 标注模型（:8686，≈5.7GB）与 Qwen3-TTS 1.7B（:9967，≈2.3GB）互斥，
标注阶段需要 35B，语音阶段需要 TTS；各阶段自动起停对应服务并切换，步骤与耗时都写进 Job 供网页实时显示。"""
import logging
import threading
import time
from collections import deque
from pathlib import Path

from . import annotate, config, library, modelctl, mux, synth
from .modelctl import gpu_memory  # noqa: F401  (server.py 通过 pipeline.gpu_memory 调用)
from .segmenter import build_blocks
from .tts import TTSError, get_adapter

log = logging.getLogger("nr.pipeline")

KIND_LABEL = {"script": "标注情绪", "tts": "合成语音", "mux": "封装音频", "auto": "一键朗读"}
AUTO_STEPS = [("script", "标注情绪"), ("switch", "切换模型"), ("tts", "语音合成"), ("mux", "封装")]


class StopRequested(Exception):
    pass


class Ctl:
    """协作式控制：checkpoint() 在块/句之间调用；停止立刻生效，暂停等到 resume。"""

    def __init__(self):
        self.pause = threading.Event()
        self.stop = threading.Event()

    def checkpoint(self):
        if self.stop.is_set():
            raise StopRequested()
        while self.pause.is_set():
            if self.stop.is_set():
                raise StopRequested()
            time.sleep(0.25)


class Job:
    def __init__(self, kind: str, book_id: str, params: dict):
        self.kind = kind
        self.book_id = book_id
        self.params = params or {}
        self.ctl = Ctl()
        self.status = "running"          # running | done | error | stopped
        self.error = ""
        self.message = ""
        self.phase = KIND_LABEL.get(kind, kind)
        self.chapter_i = 0
        self.chapter_n = 0
        self.chapter_title = ""
        self.chapter_index: int | None = None
        self.unit_i = 0
        self.unit_n = 0
        self.unit_name = ""
        self.ch_unit_i = 0
        self.ch_unit_n = 0
        self.eta_s: float | None = None
        self.speed = ""
        self.started = time.time()
        self.ended: float | None = None
        self.result: dict | None = None
        self.logs: deque[str] = deque(maxlen=160)
        self.steps: list[dict] = []
        if kind == "auto":
            self.steps = [{"id": sid, "label": lab, "state": "pending", "detail": ""} for sid, lab in AUTO_STEPS]

    def say(self, msg: str) -> None:
        self.logs.append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        self.message = msg
        log.info(f"{self.book_id} | {msg}")

    def set_step(self, sid: str, state: str, detail: str = "") -> None:
        for s in self.steps:
            if s["id"] == sid:
                s["state"] = state
                if detail:
                    s["detail"] = detail
                return

    def snapshot(self) -> dict:
        return {
            "kind": self.kind, "kind_label": KIND_LABEL.get(self.kind, self.kind), "book_id": self.book_id,
            "status": self.status, "error": self.error, "message": self.message, "phase": self.phase,
            "chapter_i": self.chapter_i, "chapter_n": self.chapter_n, "chapter_title": self.chapter_title,
            "chapter_index": self.chapter_index,
            "unit_i": self.unit_i, "unit_n": self.unit_n, "unit_name": self.unit_name,
            "ch_unit_i": self.ch_unit_i, "ch_unit_n": self.ch_unit_n,
            "eta_s": None if self.eta_s is None else round(self.eta_s), "speed": self.speed,
            "elapsed_s": round((self.ended or time.time()) - self.started),
            "paused": self.ctl.pause.is_set(), "stopping": self.ctl.stop.is_set(),
            "started": self.started, "ended": self.ended, "result": self.result,
            "steps": [dict(s) for s in self.steps], "logs": list(self.logs)[-40:],
            "params": {k: v for k, v in self.params.items() if k in ("chapters", "force", "formats", "force_tts", "tts_model")},
        }


class Runner:
    def __init__(self):
        self._lock = threading.Lock()
        self.job: Job | None = None

    def snapshot(self) -> dict | None:
        return self.job.snapshot() if self.job else None

    def start(self, kind: str, book_id: str, params: dict | None = None) -> tuple[bool, str]:
        with self._lock:
            if self.job and self.job.status == "running":
                return False, f"已有任务在运行：{KIND_LABEL.get(self.job.kind)}（{self.job.book_id}），请等它结束或先停止"
            if not library.get_meta(book_id):
                return False, "这本书还没解析，请先点开它"
            ch = (params or {}).get("chapters")
            if ch is not None and len(ch) == 0:
                return False, "没有选中任何章节，请先在章节明细里勾选"
            p = dict(params or {})
            if ch is not None:
                p["chapters"] = sorted({int(x) for x in ch})
            job = Job(kind, book_id, p)
            self.job = job
            t = threading.Thread(target=self._worker, args=(job,), daemon=True, name=f"job-{kind}")
            t.start()
            return True, "started"

    def pause(self) -> bool:
        if self.job and self.job.status == "running":
            self.job.ctl.pause.set()
            self.job.say("已暂停")
            return True
        return False

    def resume(self) -> bool:
        if self.job and self.job.status == "running":
            self.job.ctl.pause.clear()
            self.job.say("继续运行")
            return True
        return False

    def stop(self) -> bool:
        if self.job and self.job.status == "running":
            self.job.ctl.stop.set()
            self.job.ctl.pause.clear()
            self.job.say("收到停止指令，正在停止…")
            return True
        return False

    # ---------------- worker ----------------
    def _worker(self, job: Job):
        log.info(f"任务开始 | {KIND_LABEL.get(job.kind)} | {job.book_id} | params={job.params}")
        try:
            if job.kind == "script":
                job.result = self._stage_script(job)
            elif job.kind == "tts":
                job.result = self._stage_tts(job)
            elif job.kind == "mux":
                job.result = self._stage_mux(job)
            elif job.kind == "auto":
                self._run_auto(job)
            else:
                raise ValueError(f"未知任务类型: {job.kind}")
            job.status = "done"
            job.message = job.message or "完成"
            job.eta_s = 0
            log.info(f"任务完成 | {KIND_LABEL.get(job.kind)} | {job.book_id} | 耗时 {time.time() - job.started:.1f}s | {job.result}")
        except (StopRequested, annotate.Aborted):
            job.status = "stopped"
            job.message = job.message or "已停止，进度已保存，下次会从断点继续"
            for s in job.steps:
                if s["state"] == "running":
                    s["state"] = "stopped"
            log.info(f"任务被停止 | {KIND_LABEL.get(job.kind)} | {job.book_id}")
        except Exception as e:
            if job.ctl.stop.is_set():
                job.status = "stopped"
                job.message = job.message or "已停止，进度已保存，下次会从断点继续"
                for s in job.steps:
                    if s["state"] == "running":
                        s["state"] = "stopped"
                log.info(f"任务被停止（收尾时忽略异常 {type(e).__name__}） | {KIND_LABEL.get(job.kind)} | {job.book_id}")
                return
            job.status = "error"
            job.error = f"{type(e).__name__}: {e}" if not isinstance(e, (RuntimeError, TTSError)) else str(e)
            job.say(f"出错：{job.error}")
            for s in job.steps:
                if s["state"] == "running":
                    s["state"] = "error"
            log.exception(f"任务失败 | {KIND_LABEL.get(job.kind)} | {job.book_id}")
        finally:
            job.ended = time.time()

    @staticmethod
    def _selected(chapters: list[dict], only) -> list[dict]:
        if only is None:
            return chapters
        s = {int(i) for i in only}
        return [c for c in chapters if int(c["index"]) in s]

    # ---------------- 阶段：情绪标注 ----------------
    def _stage_script(self, job: Job, force: bool | None = None) -> dict:
        bid = job.book_id
        wd = library.work_dir(bid)
        chapters = self._selected(library.load_chapters(bid), job.params.get("chapters"))
        if not chapters:
            job.say("没有选中任何章节，跳过")
            return {"chapters_done": 0, "blocks": 0, "skipped": True, "seconds": 0.0}
        force = bool(job.params.get("force")) if force is None else force
        todo = [c for c in chapters if force or not annotate.load_script(wd, int(c["index"]))]
        if not todo:
            job.say("所选章节都已标好情绪，跳过情绪标注")
            return {"chapters_done": 0, "blocks": 0, "skipped": True, "seconds": 0.0}

        total_chars = sum(len(c["text"]) for c in todo)
        job.say(f"情绪标注：{len(todo)} 章 / {total_chars} 字（约 {round(total_chars / 11)} 秒）")
        desired = modelctl.selected_llm_path()
        ent = modelctl.llm_model_entry(desired)
        job.say(f"情绪标注模型选择：{ent['label']}（{ent['mode_label']}）")
        ok, active = annotate.llm_status()
        if ok and not modelctl.llm_model_matches(str(active or ""), desired):
            job.say(f"在线模型 {Path(str(active)).name or active} 与已选模型 {ent['name']} 不一致，自动切换…")
            modelctl.llm_service.stop()
            ok = False
        if not ok:
            job.message = f"启动情绪标注模型 {ent['name']}（llama-server :8686）…"
            job.say(f"情绪标注模型不在线，正在启动 {ent['label']}（约 30~80 秒加载）")
            t_s = time.time()

            def tick(el):
                job.message = f"正在加载情绪标注模型 {ent['name']} … 已等 {int(el)} 秒"

            ok, msg, _ = modelctl.ensure_llm(model=desired, ctl=job.ctl, tick=tick)
            if not ok:
                raise RuntimeError(msg)
            ok2, _ = annotate.llm_status()
            if not ok2:
                raise RuntimeError("情绪标注模型进程已启动但接口未就绪，请查看 llm-server.log")
            job.say(f"情绪标注模型就绪：{ent['name']}｜{ent['mode_label']}（{round(time.time() - t_s)} 秒）")
        else:
            job.say(f"情绪标注模型就绪：{ent['name']}｜{ent['mode_label']}（使用中）")

        t_stage = time.time()
        job.unit_name = "块"
        job.unit_n = sum(len(build_blocks(c["text"])) for c in todo)
        job.chapter_n = len(todo)
        done_blocks = 0
        t0 = time.time()

        for ci, c in enumerate(todo, 1):
            idx = int(c["index"])
            blocks_n = len(build_blocks(c["text"]))
            job.chapter_i, job.chapter_title, job.chapter_index = ci, c["title"], idx
            job.ch_unit_n, job.ch_unit_i = blocks_n, 0
            job.phase = job.phase if job.kind == "auto" else "标注情绪"
            job.say(f"第 {idx} 章《{c['title']}》开始：{len(c['text'])} 字 / {blocks_n} 块 / 预计 {round(len(c['text']) / 11)} 秒")
            tc = time.time()

            def on_prog(b_done, b_total, res, _base=done_blocks):
                job.unit_i = _base + b_done
                job.ch_unit_i = b_done
                el = max(1e-6, time.time() - t0)
                if job.unit_i:
                    job.eta_s = (job.unit_n - job.unit_i) * el / job.unit_i
                    job.speed = f"{job.unit_i / el * 60:.1f} 块/分钟"

            doc = annotate.gen_chapter(wd, c, ctl=job.ctl, on_progress=on_prog, force=force)
            done_blocks += blocks_n
            job.unit_i = done_blocks
            job.ch_unit_i = blocks_n
            fb = doc.get("fallback_blocks", 0) if isinstance(doc, dict) else 0
            job.say(f"第 {idx} 章情绪标注完成：{len(doc.get('lines', []))} 条{('（规则兜底 %d 块）' % fb) if fb else ''}，用时 {round(time.time() - tc)} 秒")

        secs = round(time.time() - t_stage)
        return {"chapters_done": len(todo), "blocks": done_blocks, "chars": total_chars, "seconds": secs}

    # ---------------- 阶段：语音 ----------------
    def _stage_tts(self, job: Job, force: bool | None = None) -> dict:
        bid = job.book_id
        wd = library.work_dir(bid)
        force = bool(job.params.get("force")) if force is None else force
        chapters = self._selected(library.load_chapters(bid), job.params.get("chapters"))
        if not chapters:
            job.say("没有选中任何章节，跳过")
            return {"chapters_done": 0, "lines": 0, "skipped": True, "seconds": 0.0}
        pairs = []
        for c in chapters:
            doc = annotate.load_script(wd, int(c["index"]))
            if not doc:
                continue
            if not force and synth.load_marker(wd, int(c["index"])):
                continue
            pairs.append((c, doc))
        if not pairs:
            job.say("所选章节没有可合成的（没有情绪稿或都已合成过，重做请勾选“强制重做”）")
            return {"chapters_done": 0, "lines": 0, "skipped": True, "seconds": 0.0}

        # 先确认 TTS 服务在线；不在线则自动（停 35B → 起 speech.cpp）
        adapter = get_adapter()
        ok, info = adapter.health()
        if not ok:
            gm = gpu_memory()
            if gm and gm["free_mb"] < config.TTS_MIN_FREE_VRAM_MB:
                job.say(f"显存不足（空闲 {gm['free_mb']} MB），先停止标注模型释放显存")
                if modelctl.llm_service.status()["state"] != "stopped":
                    modelctl.llm_service.stop()
                    time.sleep(1.5)
                gm = gpu_memory()
                if gm and gm["free_mb"] < config.TTS_MIN_FREE_VRAM_MB:
                    raise RuntimeError(
                        f"显卡空闲显存只有 {gm['free_mb']} MB（已用 {gm['used_mb']}/{gm['total_mb']} MB），需要至少 {config.TTS_MIN_FREE_VRAM_MB} MB。"
                        f"请关闭占显存的其他程序（或点顶栏【停止标注模型】）再试")
            tts_model = job.params.get("tts_model") or None
            job.message = "启动语音服务 Qwen3-TTS（speech.cpp）…"
            job.say(f"语音服务不在线，正在启动 speech.cpp（模型 {tts_model or config.SPEECHCPP_MODEL}）")

            def tick(el):
                job.message = f"正在加载语音模型 … 已等 {int(el)} 秒"

            ok, msg, _ = modelctl.ensure_tts(model=tts_model, ctl=job.ctl, tick=tick)
            if not ok:
                raise RuntimeError(msg)
            ok, info = adapter.health()
            if not ok:
                raise RuntimeError("语音服务进程已启动但接口未就绪，请查看 speechcpp-serve.log")
            job.say("语音服务就绪")
        # 注意：speech.cpp 允许 1.7B 发情绪指令；0.6B 不支持情绪，提醒一下
        tts_model_file = str(modelctl.tts_service.cur_model or config.SPEECHCPP_MODEL)
        tts_model_label = config.SPEECHCPP_MODEL_LABELS.get(Path(tts_model_file).name, tts_model_file)
        job.say(f"语音模型：{tts_model_file}（{tts_model_label}）")
        job.say(f"全书单音色：{library.book_voice(bid)}" + ("（当前 0.6B 模型不支持情绪指令）" if "0.6b" in tts_model_file.lower() else ""))
        log.info(f"TTS 模型={tts_model_file} | 标签={tts_model_label} | 健康检查={info}")
        log.info(f"TTS 健康信息={info}")

        voice = library.book_voice(bid)
        est_audio_total = sum(len(ln.get("text", "")) for _, doc in pairs for ln in doc.get("lines", []))
        job.unit_name = "条"
        job.unit_n = sum(len(doc.get("lines", [])) for _, doc in pairs)
        job.chapter_n = len(pairs)
        done_lines = 0
        t_stage = time.time()
        t0 = time.time()
        job.say(f"语音合成：{len(pairs)} 章 / {job.unit_n} 条，按 2.5x 实时估算约 {round(est_audio_total / 11)} 秒")

        for ci, (c, doc) in enumerate(pairs, 1):
            idx = int(c["index"])
            lines_n = len(doc.get("lines", []))
            job.chapter_i, job.chapter_title, job.chapter_index = ci, c["title"], idx
            job.ch_unit_n, job.ch_unit_i = lines_n, 0
            job.phase = job.phase if job.kind == "auto" else "合成语音"
            job.say(f"第 {idx} 章《{c['title']}》开始合成：{lines_n} 条")
            tc = time.time()

            def on_prog(li, ltotal, seg_new, _base=done_lines):
                job.unit_i = _base + li
                job.ch_unit_i = li
                el = max(1e-6, time.time() - t0)
                if job.unit_i:
                    job.eta_s = (job.unit_n - job.unit_i) * el / job.unit_i
                    job.speed = f"{job.unit_i / el * 60:.1f} 条/分钟"

            if force:
                # 真·重合成：先删该章旧逐条缓存/章节 WAV/标记，再逐段强制重算，不能拿旧段缓存拼回旧音频
                synth.remove_chapter_outputs(wd, idx)
                job.say(f"第 {idx} 章强制重做：清掉旧章节输出与逐条缓存，所有分段重新合成")
            marker = synth.synth_chapter(wd, c, doc, voice, adapter, ctl=job.ctl, on_progress=on_prog, force=force)
            done_lines += lines_n
            job.unit_i = done_lines
            job.ch_unit_i = lines_n
            job.say(f"第 {idx} 章语音完成：音频 {marker['duration_s']} 秒，新合成 {marker.get('new_segs', 0)} 段，用时 {round(time.time() - tc)} 秒")
            # 已合成语音目录随每章完成同步更新（只写播放列表，不复制大 WAV）
            try:
                library.sync_synth_folder(bid)
            except Exception:
                log.exception(f"更新已合成语音目录失败 | {bid}")
        return {"chapters_done": len(pairs), "lines": done_lines, "voice": voice, "seconds": round(time.time() - t_stage)}

    # ---------------- 阶段：封装 ----------------
    def _stage_mux(self, job: Job) -> dict:
        bid = job.book_id
        wd = library.work_dir(bid)
        meta = library.get_meta(bid) or {}
        selected = self._selected(library.load_chapters(bid), job.params.get("chapters"))
        items = []
        for c in selected:
            mk = synth.load_marker(wd, int(c["index"]))
            if mk:
                items.append({"index": int(c["index"]), "title": c["title"], "wav": synth.chapter_wav_path(wd, int(c["index"])),
                              "duration": float(mk["duration_s"])})
        if not items:
            if job.params.get("chapters") is not None:
                raise RuntimeError("所选章节都还没有完成合成，无法封装（先合成语音，或勾选已合成的章节）")
            raise RuntimeError("还没有任何章节完成合成，无法封装")
        formats = tuple(job.params.get("formats") or ("m4b",))
        job.phase = job.phase if job.kind == "auto" else "封装音频"
        job.unit_name = "格式"
        job.unit_n = len(formats)
        job.unit_i = 0
        job.say(f"开始封装：{len(items)} 章 → {' / '.join(formats)}")
        outs = mux.mux_book(bid, meta.get("title", bid), items, formats)
        job.unit_i = len(formats)
        job.eta_s = 0
        job.say("封装完成：" + "、".join(f"{o['file']}（{round(o['bytes'] / 1048576, 2)} MB）" for o in outs))
        return {"outputs": outs}

    # ---------------- 一键朗读 ----------------
    def _run_auto(self, job: Job):
        """标注 → 切换模型（停 35B、起 TTS）→ 合成 → 封装；只处理有缺口的章节。"""
        bid = job.book_id
        wd = library.work_dir(bid)
        sel = self._selected(library.load_chapters(bid), job.params.get("chapters"))
        if not sel:
            job.say("没有选中任何章节，跳过")
            return
        force_script = bool(job.params.get("force"))
        force_tts = bool(job.params.get("force_tts", job.params.get("force")))
        need_script = [c for c in sel if force_script or not annotate.load_script(wd, int(c["index"]))]
        job.set_step("script", "pending", f"{len(need_script)} 章" if need_script else "无需处理")
        job.set_step("switch", "pending", "")
        job.set_step("tts", "pending", "待标注完成后统计")
        job.set_step("mux", "pending", "")
        job.say(f"全流程开始：选中 {len(sel)} 章，待标注 {len(need_script)} 章；语音将在标注完成后按缺口统计")

        res: dict = {}
        # ① 情绪标注
        if need_script:
            job.phase = "① 标注情绪"
            job.set_step("script", "running")
            r = self._stage_script(job, force=force_script)
            res["script"] = r
            job.set_step("script", "done", f"{r['chapters_done']} 章 / {r['blocks']} 块 / {r['seconds']} 秒")
        else:
            job.set_step("script", "skipped", "已有情绪稿")

        # 标注完成后重新统计语音缺口
        need_tts = []
        for c in sel:
            doc_doc = annotate.load_script(wd, int(c["index"]))
            if doc_doc and (force_tts or not synth.load_marker(wd, int(c["index"]))):
                need_tts.append(c)
        job.set_step("tts", "pending", f"{len(need_tts)} 章" if need_tts else "无需处理")

        # ② 切换模型：35B → TTS
        if need_tts:
            job.phase = "② 切换模型"
            job.set_step("switch", "running", "停止 35B，释放显存")
            if modelctl.llm_service.status()["state"] != "stopped":
                job.say("停止情绪标注模型 35B，释放显存 …")
                ok, msg = modelctl.llm_service.stop()
                if not ok:
                    raise RuntimeError(f"停止情绪标注模型失败：{msg}")
                job.say("35B 已停止")
            else:
                job.say("情绪标注模型已是停止状态")
            job.set_step("switch", "done", "35B 已停止")

            job.phase = "③ 语音合成"
            job.set_step("tts", "running")
            r = self._stage_tts(job, force=force_tts)
            res["tts"] = r
            job.set_step("tts", "done", f"{r['chapters_done']} 章 / {r['lines']} 条 / {r['seconds']} 秒" if r.get("chapters_done") else "无需处理")
        else:
            job.set_step("switch", "skipped", "不需要语音")
            job.set_step("tts", "skipped", "已全部合成或无情绪稿")

        # ④ 封装
        job.phase = "④ 封装音频"
        job.set_step("mux", "running")
        r = self._stage_mux(job)
        res["mux"] = r
        job.set_step("mux", "done", "、".join(f"{o['file']}" for o in r["outputs"]))
        res["outputs"] = r["outputs"]
        job.result = res

        # 收尾：别把 35B 留在显存里
        if modelctl.llm_service.status()["state"] != "stopped":
            modelctl.llm_service.stop()
            job.say("全流程结束，已停止情绪标注模型 35B 释放显存")


runner = Runner()