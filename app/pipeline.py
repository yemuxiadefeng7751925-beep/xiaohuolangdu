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


def kind_label(kind: str) -> str:
    """任务/阶段中文名；GPT 模式（sovits 引擎）下脚本阶段叫「GPT 切段」，不再叫情绪标注。"""
    if config.tts_engine() == "sovits":
        if kind == "script":
            return "GPT 切段"
        if kind == "auto":
            return "一键朗读（GPT 模式）"
    return KIND_LABEL.get(kind, kind)


def _dur_zh(sec) -> str:
    """日志里的秒数统一写成中文时长，避免 470.0s 这类英文单位。"""
    try:
        n = max(0, int(round(float(sec))))
    except (TypeError, ValueError):
        return str(sec)
    h, rem = divmod(n, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h} 小时 {m} 分"
    if m:
        return f"{m} 分 {s} 秒"
    return f"{s} 秒"


def _params_zh(params: dict | None) -> str:
    """任务参数转成中文日志摘要（不改变实际执行参数）。"""
    p = params or {}
    parts: list[str] = []
    ch = p.get("chapters")
    if ch is None:
        parts.append("章节：全部")
    else:
        vals = [int(x) for x in ch]
        if len(vals) <= 6:
            parts.append("章节：" + "、".join(f"第{x}章" for x in vals))
        else:
            parts.append(f"章节：{len(vals)} 章")
    if "force_tts" in p:
        parts.append("强制重做标注：" + ("是" if p.get("force") else "否"))
        parts.append("强制重做语音：" + ("是" if p.get("force_tts") else "否"))
    elif "force" in p:
        parts.append("强制重做：" + ("是" if p.get("force") else "否"))
    if p.get("formats"):
        parts.append("输出格式：" + "、".join(str(x).upper() for x in p.get("formats")))
    if p.get("tts_model"):
        parts.append(f"语音模型：{p.get('tts_model')}")
    return "；".join(parts) or "默认参数"


def _health_zh(info) -> str:
    """把健康检查返回的英文键值/状态转成中文日志文字。"""
    if not isinstance(info, dict):
        return str(info)
    status = info.get("status") or info.get("state")
    st_txt = "正常" if str(status).lower() in ("ok", "healthy", "ready") else str(status or "未知")
    out = f"接口状态：{st_txt}"
    if info.get("model"):
        out += f"，模型名称：{info.get('model')}"
    return out


def _outputs_zh(outputs: list | None) -> str:
    arr = []
    for o in outputs or []:
        fmt = str(o.get("format") or "").upper()
        size = float(o.get("bytes") or 0) / 1048576.0
        arr.append(f"{fmt} 成品 {o.get('file', '')}（{size:.2f} MB，{_dur_zh(o.get('duration_s'))}，{int(o.get('chapters') or 0)} 章）")
    return "、".join(arr)


def _stage_result_zh(kind: str, r) -> str:
    """把任务结果 dict 转成中文摘要，避免日志里直接打出英文键名和花括号。"""
    if not isinstance(r, dict):
        return "完成"
    if r.get("skipped"):
        return "已跳过"
    if kind == "script":
        mode = "GPT 切段" if config.tts_engine() == "sovits" else "情绪标注"
        return (f"{mode}：{r.get('chapters_done', 0)} 章 / {r.get('blocks', 0)} 块 / "
                f"{r.get('chars', 0)} 字 / 用时 {_dur_zh(r.get('seconds', 0))}")
    if kind == "tts":
        return (f"语音合成：{r.get('chapters_done', 0)} 章 / {r.get('lines', 0)} 条 / "
                f"音色 {r.get('voice', '')} / 用时 {_dur_zh(r.get('seconds', 0))}")
    if kind == "mux":
        outs = r.get("outputs") or []
        extra = f"，补拼章节 {r.get('assembled', 0)} 章" if r.get("assembled") else ""
        return f"封装：{len(outs)} 个成品" + ("：" + _outputs_zh(outs) if outs else "") + extra
    return str(r).replace("{", "（").replace("}", "）")


def _task_result_zh(job: "Job") -> str:
    r = job.result
    if job.kind == "auto" and isinstance(r, dict):
        parts = []
        if isinstance(r.get("script"), dict):
            parts.append(_stage_result_zh("script", r["script"]))
        if isinstance(r.get("tts"), dict):
            parts.append(_stage_result_zh("tts", r["tts"]))
        if isinstance(r.get("mux"), dict):
            parts.append(_stage_result_zh("mux", r["mux"]))
        elif r.get("outputs"):
            parts.append("封装：" + _outputs_zh(r.get("outputs")))
        return "；".join(parts) or "完成"
    return _stage_result_zh(job.kind, r)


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
        self.phase = kind_label(kind)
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
            self.steps = [{"id": sid, "label": ("GPT 切段" if (sid == "script" and config.tts_engine() == "sovits") else lab),
                           "state": "pending", "detail": ""} for sid, lab in AUTO_STEPS]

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
            "kind": self.kind, "kind_label": kind_label(self.kind), "book_id": self.book_id,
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
                return False, f"已有任务在运行：{kind_label(self.job.kind)}（{self.job.book_id}），请等它结束或先停止"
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
        log.info(f"任务开始 | {kind_label(job.kind)} | {job.book_id} | {_params_zh(job.params)}")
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
            log.info(f"任务完成 | {kind_label(job.kind)} | {job.book_id} | 耗时 {_dur_zh(time.time() - job.started)} | {_task_result_zh(job)}")
        except (StopRequested, annotate.Aborted):
            job.status = "stopped"
            job.message = job.message or "已停止，进度已保存，下次会从断点继续"
            for s in job.steps:
                if s["state"] == "running":
                    s["state"] = "stopped"
            log.info(f"任务被停止 | {kind_label(job.kind)} | {job.book_id}")
        except Exception as e:
            if job.ctl.stop.is_set():
                job.status = "stopped"
                job.message = job.message or "已停止，进度已保存，下次会从断点继续"
                for s in job.steps:
                    if s["state"] == "running":
                        s["state"] = "stopped"
                log.info(f"任务被停止（收尾时忽略异常 {type(e).__name__}） | {kind_label(job.kind)} | {job.book_id}")
                return
            job.status = "error"
            job.error = f"{type(e).__name__}: {e}" if not isinstance(e, (RuntimeError, TTSError)) else str(e)
            job.say(f"出错：{job.error}")
            for s in job.steps:
                if s["state"] == "running":
                    s["state"] = "error"
            log.exception(f"任务失败 | {kind_label(job.kind)} | {job.book_id}")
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
        gpt = config.tts_engine() == "sovits"
        mode_name = "GPT 切段" if gpt else "情绪标注"
        model_name = "切段模型" if gpt else "情绪标注模型"
        todo = [c for c in chapters if force or not annotate.load_script(wd, int(c["index"]))]
        if not todo:
            job.say(f"所选章节都已{'切好段' if gpt else '标好情绪'}，跳过{mode_name}")
            return {"chapters_done": 0, "blocks": 0, "skipped": True, "seconds": 0.0}

        total_chars = sum(len(c["text"]) for c in todo)
        job.say(f"{mode_name}：{len(todo)} 章 / {total_chars} 字（约 {round(total_chars / 11)} 秒）")
        desired = modelctl.selected_llm_path()
        ent = modelctl.llm_model_entry(desired)
        job.say(f"{model_name}选择：{ent['label']}（{ent['mode_label']}）")
        ok, active = annotate.llm_status()
        if ok and not modelctl.llm_model_matches(str(active or ""), desired):
            job.say(f"在线模型 {Path(str(active)).name or active} 与已选模型 {ent['name']} 不一致，自动切换…")
            modelctl.llm_service.stop()
            ok = False
        if not ok:
            job.message = f"启动{model_name} {ent['name']}（llama-server :8686）…"
            job.say(f"{model_name}不在线，正在启动 {ent['label']}（约 30~80 秒加载）")
            t_s = time.time()

            def tick(el):
                job.message = f"正在加载{model_name} {ent['name']} … 已等 {int(el)} 秒"

            ok, msg, _ = modelctl.ensure_llm(model=desired, ctl=job.ctl, tick=tick)
            if not ok:
                raise RuntimeError(msg)
            ok2, _ = annotate.llm_status()
            if not ok2:
                raise RuntimeError(f"{model_name}进程已启动但接口未就绪，请查看 llm-server.log")
            job.say(f"{model_name}就绪：{ent['name']}｜{ent['mode_label']}（{round(time.time() - t_s)} 秒）")
        else:
            job.say(f"{model_name}就绪：{ent['name']}｜{ent['mode_label']}（使用中）")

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
            job.phase = job.phase if job.kind == "auto" else mode_name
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
            job.say(f"第 {idx} 章{mode_name}完成：{len(doc.get('lines', []))} 条{('（规则兜底 %d 块）' % fb) if fb else ''}，用时 {round(time.time() - tc)} 秒")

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
        voice = library.book_voice(bid)
        adapter = get_adapter()
        live_pairs = []   # 逐条音频已齐全：只拼接章节 WAV，不启动 TTS
        work_pairs = []   # 仍有缺条：需要 TTS 模型
        for c in chapters:
            idx = int(c["index"])
            doc = annotate.load_script(wd, idx)
            if not doc:
                continue
            if not force and synth.load_marker(wd, idx):
                continue
            if not force:
                ready, total = synth.chapter_lines_status(wd, idx, doc, voice, adapter.name)
                if total and ready == total:
                    live_pairs.append((c, doc, ready, total))
                    continue
            work_pairs.append((c, doc))
        if not live_pairs and not work_pairs:
            job.say("所选章节没有可合成的（没有情绪稿或都已合成过，重做请勾选“强制重做”）")
            return {"chapters_done": 0, "lines": 0, "skipped": True, "seconds": 0.0}

        t_stage = time.time()
        t0 = time.time()
        job.unit_name = "条"
        job.unit_n = (sum(len(doc.get("lines", [])) for _, doc, _, _ in live_pairs) +
                      sum(len(doc.get("lines", [])) for _, doc in work_pairs))
        job.chapter_n = len(live_pairs) + len(work_pairs)
        done_lines = 0
        done_chapters = 0

        # 先收编“逐条音频已齐全但章节 WAV 未生成”的章节：只拼接，不启动语音模型
        for ci, (c, doc, ready, total) in enumerate(live_pairs, 1):
            idx = int(c["index"])
            job.chapter_i, job.chapter_title, job.chapter_index = ci, c["title"], idx
            job.ch_unit_n, job.ch_unit_i = total, 0
            job.phase = job.phase if job.kind == "auto" else "拼接章节音频"
            job.say(f"第 {idx} 章《{c['title']}》：逐条音频已齐全（{ready}/{total}），无需启动语音模型，直接拼接章节音频")
            tc = time.time()

            def on_join(li, ltotal, _base=done_lines):
                job.unit_i = _base + li
                job.ch_unit_i = li
                el = max(1e-6, time.time() - t0)
                if job.unit_i:
                    job.eta_s = (job.unit_n - job.unit_i) * el / job.unit_i
                    job.speed = f"{job.unit_i / el * 60:.1f} 条/分钟"

            marker = synth.finalize_chapter_from_live(wd, c, doc, voice, adapter, ctl=job.ctl, on_progress=on_join)
            if not marker:
                raise RuntimeError(f"第 {idx} 章逐条音频状态变化，无法拼接章节音频")
            done_lines += total
            done_chapters += 1
            job.unit_i = done_lines
            job.ch_unit_i = total
            job.say(f"第 {idx} 章章节音频拼接完成：音频 {marker['duration_s']} 秒，复用 {total} 条逐条音频（未调用模型），用时 {round(time.time() - tc)} 秒")
            try:
                library.sync_synth_folder(bid)
            except Exception:
                log.exception(f"更新已合成语音目录失败 | {bid}")

        if work_pairs:
            # 只有存在真正缺音频的章节时才确认 TTS 服务在线；不在线则自动（停 35B → 起 speech.cpp）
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
                if config.tts_engine() == "sovits":
                    job.message = "启动语音服务 GPT-SoVITS 克隆（api.py :9968）…"
                    job.say(f"语音服务不在线，正在启动 GPT-SoVITS（{adapter.label}）…")
                else:
                    job.message = "启动语音服务 Qwen3-TTS（speech.cpp）…"
                    job.say(f"语音服务不在线，正在启动 speech.cpp（模型 {tts_model or config.SPEECHCPP_MODEL}）")

                def tick(el):
                    job.message = f"正在加载语音模型 … 已等 {int(el)} 秒"

                ok, msg, _ = modelctl.ensure_tts(model=tts_model, ctl=job.ctl, tick=tick)
                if not ok:
                    raise RuntimeError(msg)
                ok, info = adapter.health()
                if not ok:
                    log_name = "sovits-api.log" if config.tts_engine() == "sovits" else "speechcpp-serve.log"
                    raise RuntimeError(f"语音服务进程已启动但接口未就绪，请查看 {log_name}")
                job.say("语音服务就绪")
            if config.tts_engine() == "sovits":
                job.say(f"语音引擎：{adapter.label}｜权重 {Path(str(config.SOVITS_VITS_MODEL)).name}")
                job.say(f"全书单音色：{voice}")
                log.info(f"语音服务校验通过 | 引擎 {adapter.label} | {_health_zh(info)}")
            else:
                # 注意：speech.cpp 允许 1.7B 发情绪指令；0.6B 不支持情绪，提醒一下
                tts_model_file = str(modelctl.tts_service.cur_model or config.SPEECHCPP_MODEL)
                tts_model_label = config.SPEECHCPP_MODEL_LABELS.get(Path(tts_model_file).name, tts_model_file)
                job.say(f"语音模型：{tts_model_file}（{tts_model_label}）")
                job.say(f"全书单音色：{voice}" + ("（当前 0.6B 模型不支持情绪指令）" if "0.6b" in tts_model_file.lower() else ""))
                log.info(f"语音服务校验通过 | 模型 {tts_model_file}（{tts_model_label}）| {_health_zh(info)}")

            work_lines = sum(len(doc.get("lines", [])) for _, doc in work_pairs)
            est_audio_total = sum(len(ln.get("text", "")) for _, doc in work_pairs for ln in doc.get("lines", []))
            job.say(f"语音合成：{len(work_pairs)} 章 / {work_lines} 条，按 2.5x 实时估算约 {round(est_audio_total / 11)} 秒"
                    + (f"（另有 {len(live_pairs)} 章已从逐条音频拼接）" if live_pairs else ""))

            for wi, (c, doc) in enumerate(work_pairs, 1):
                ci = len(live_pairs) + wi
                idx = int(c["index"])
                lines_n = len(doc.get("lines", []))
                job.chapter_i, job.chapter_title, job.chapter_index = ci, c["title"], idx
                job.ch_unit_n, job.ch_unit_i = lines_n, 0
                job.phase = job.phase if job.kind == "auto" else "合成语音"
                job.say(f"第 {idx} 章《{c['title']}》开始合成：{lines_n} 条")
                tc = time.time()
                last_log = {"line": 0}
                step = max(1, lines_n // 20)

                def on_prog(li, ltotal, seg_new, _base=done_lines, _idx=idx, _tc=tc, _step=step, _last=last_log):
                    job.unit_i = _base + li
                    job.ch_unit_i = li
                    el = max(1e-6, time.time() - t0)
                    if job.unit_i:
                        job.eta_s = (job.unit_n - job.unit_i) * el / job.unit_i
                        job.speed = f"{job.unit_i / el * 60:.1f} 条/分钟"
                    if li >= ltotal or li - _last["line"] >= _step:
                        _last["line"] = li
                        job.say(f"第 {_idx} 章合成进度：{li}/{ltotal} 条（累计新合成 {seg_new} 段，已用 {round(time.time() - _tc)} 秒）")

                if force:
                    # 真·重合成：先删该章旧逐条缓存/章节 WAV/标记，再逐段强制重算，不能拿旧段缓存拼回旧音频
                    synth.remove_chapter_outputs(wd, idx)
                    job.say(f"第 {idx} 章强制重做：清掉旧章节输出与逐条缓存，所有分段重新合成")
                marker = synth.synth_chapter(wd, c, doc, voice, adapter, ctl=job.ctl, on_progress=on_prog, force=force)
                done_lines += lines_n
                done_chapters += 1
                job.unit_i = done_lines
                job.ch_unit_i = lines_n
                job.say(f"第 {idx} 章语音完成：音频 {marker['duration_s']} 秒，新合成 {marker.get('new_segs', 0)} 段，用时 {round(time.time() - tc)} 秒")
                # 已合成语音目录随每章完成同步更新（只写播放列表，不复制大 WAV）
                try:
                    library.sync_synth_folder(bid)
                except Exception:
                    log.exception(f"更新已合成语音目录失败 | {bid}")
        return {"chapters_done": done_chapters, "lines": done_lines, "voice": voice, "seconds": round(time.time() - t_stage)}

    # ---------------- 阶段：封装 ----------------
    def _stage_mux(self, job: Job) -> dict:
        bid = job.book_id
        wd = library.work_dir(bid)
        meta = library.get_meta(bid) or {}
        selected = self._selected(library.load_chapters(bid), job.params.get("chapters"))
        adapter = get_adapter()
        voice = library.book_voice(bid)
        items = []
        assembled = 0
        job.phase = job.phase if job.kind == "auto" else "拼接章节音频"
        for c in selected:
            idx = int(c["index"])
            mk = synth.load_marker(wd, idx)
            if not mk:
                doc = annotate.load_script(wd, idx)
                if doc:
                    ready, total = synth.chapter_lines_status(wd, idx, doc, voice, adapter.name)
                    if total and ready == total:
                        job.say(f"第 {idx} 章：{ready}/{total} 条逐条音频已齐全，跳过语音合成，直接拼接章节音频（未调用模型）")
                        tc = time.time()
                        mk = synth.finalize_chapter_from_live(wd, c, doc, voice, adapter, ctl=job.ctl)
                        if mk:
                            assembled += 1
                            job.say(f"第 {idx} 章章节音频拼接完成：音频 {mk['duration_s']} 秒，用时 {round(time.time() - tc)} 秒")
                        else:
                            job.say(f"第 {idx} 章逐条音频状态变化，未能拼接章节音频")
                    else:
                        job.say(f"第 {idx} 章逐条音频未齐（{ready}/{total}），无法拼接章节音频")
            if mk:
                items.append({"index": idx, "title": c["title"], "wav": synth.chapter_wav_path(wd, idx),
                              "duration": float(mk["duration_s"])})
        if assembled:
            try:
                library.sync_synth_folder(bid)
            except Exception:
                log.exception(f"更新已合成语音目录失败 | {bid}")
        if not items:
            if job.params.get("chapters") is not None:
                raise RuntimeError("所选章节都还没有完成合成，无法封装（逐条音频未齐，请先完成合成或勾选已合成的章节）")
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
        return {"outputs": outs, "assembled": assembled}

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
        gpt = config.tts_engine() == "sovits"
        gpt_seg_label = "GPT 切段" if gpt else "情绪标注"
        gpt_model_label = "切段模型" if gpt else "情绪标注模型"
        need_script = [c for c in sel if force_script or not annotate.load_script(wd, int(c["index"]))]
        job.set_step("script", "pending", f"{len(need_script)} 章" if need_script else "无需处理")
        job.set_step("switch", "pending", "")
        job.set_step("tts", "pending", "待标注完成后统计")
        job.set_step("mux", "pending", "")
        job.say(f"全流程开始：选中 {len(sel)} 章，待{'切段' if gpt else '标注'} {len(need_script)} 章；语音将在完成后按缺口统计")

        res: dict = {}
        # ① 标注情绪 / GPT 切段
        if need_script:
            job.phase = f"① {gpt_seg_label}"
            job.set_step("script", "running")
            r = self._stage_script(job, force=force_script)
            res["script"] = r
            job.set_step("script", "done", f"{r['chapters_done']} 章 / {r['blocks']} 块 / {r['seconds']} 秒")
        else:
            job.set_step("script", "skipped", "已有切段稿" if gpt else "已有情绪稿")

        # 标注完成后重新统计语音缺口
        voice = library.book_voice(bid)
        adapter = get_adapter()
        need_tts = []
        pending_live = 0
        for c in sel:
            doc_doc = annotate.load_script(wd, int(c["index"]))
            if not doc_doc:
                continue
            has_audio = synth.chapter_has_audio(wd, int(c["index"]), doc_doc, voice, adapter.name)
            if force_tts or not has_audio:
                need_tts.append(c)
            elif not synth.load_marker(wd, int(c["index"])):
                pending_live += 1
        job.set_step("tts", "pending", f"{len(need_tts)} 章" if need_tts else "无需处理")

        # ② 切换模型：35B → TTS
        if need_tts:
            job.phase = "② 切换模型"
            job.set_step("switch", "running", f"停止 {gpt_model_label}，释放显存")
            if modelctl.llm_service.status()["state"] != "stopped":
                job.say(f"停止{gpt_model_label} 35B，释放显存 …")
                ok, msg = modelctl.llm_service.stop()
                if not ok:
                    raise RuntimeError(f"停止{gpt_model_label}失败：{msg}")
                job.say("35B 已停止")
            else:
                job.say(f"{gpt_model_label}已是停止状态")
            job.set_step("switch", "done", "35B 已停止")

            job.phase = "③ 语音合成"
            job.set_step("tts", "running")
            r = self._stage_tts(job, force=force_tts)
            res["tts"] = r
            job.set_step("tts", "done", f"{r['chapters_done']} 章 / {r['lines']} 条 / {r['seconds']} 秒" if r.get("chapters_done") else "无需处理")
        else:
            job.set_step("switch", "skipped", "不需要语音")
            job.set_step("tts", "skipped", f"逐条已合成 {pending_live} 章，封装时自动拼接" if pending_live else "已全部合成或无朗读稿")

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
            job.say(f"全流程结束，已停止{gpt_model_label} 35B 释放显存")


runner = Runner()