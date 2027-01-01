"""ChatTTS 专用快速找种子（独立链路，与 Qwen3-TTS quickseed、GPT-SoVITS gptseed 完全隔离）。

隔离点：
- 不使用样板音频 / 样板文本：ChatTTS 是预训练多音色种子模型，不接收参考录音，也不做样板相似度打分；
  面板只接收试听文本 + 采样种子列表，结果按生成顺序列出，由用户逐条试听判断。
- 音色：可在面板从 24 个 ChatTTS 预置说话人向量里选择本次试听音色（默认跟随本书生产音色
  work/<bid>/voice.json 的 ChatTTS:<名>，即 speaker 目录预置说话人向量）；只影响本次试听，
  不改写本书音色；正式合成仍按主页面「朗读设置 → 音色」。
- 参数：ChatTTS 的 26 项原生参数在本面板可自由调整，只影响本批试听（未传项默认取当前正式配置）；
  不接受 Qwen3 / GPT-SoVITS 专属参数混入；种子只改 text_seed，影响语气、停顿与韵律细节，不改变音色声纹。
  试听调好后可点「保存为正式合成配置」写入 .cache/chattts_formal.json，正式合成与其它任务都从这份配置读取。
- 种子：每个种子作为 text_seed 真实传给 ChatTTS-ui /tts，每条独立推理，不复用旧音频。
- 任务状态与结果缓存：work/<bid>/chatseed/（jobs/<job_id>/cs_<seed>.wav、latest.json、results.json），
  与 work/<bid>/quickseed/、work/<bid>/gptseed/ 完全分开。
- 输入文本：不设字数上限，页面实时显示当前字数；文本只进本任务参数与结果，不写回小说原文、情绪稿或生产标注。
"""
import json
import logging
import os
import random
import re
import secrets
import threading
import time
import urllib.parse
from pathlib import Path

from . import config, gptseed, library, modelctl, quickseed, synth
from .audio import normalize_wav, wav_duration
from .textutil import has_speakable

log = logging.getLogger("nr.chatseed")

SEED_MIN, SEED_MAX, SEED_DEFAULT = 1, 20, 12

# ChatTTS 参数：本面板可调整全部 26 项（只影响本批试听，默认取当前正式配置）
PARAM_BOUNDS = dict(config.CHATTTS_BOUNDS)
# 这些是其他引擎专属参数，ChatTTS 链一律拒绝，不允许混入
FOREIGN_KEYS = ("max_seconds", "sample_steps", "cfg_rate",
                "ref_audio", "refer_wav_path", "prompt_text", "ref_text", "if_sr")


def defaults() -> dict:
    """本次试听未传参数时的默认值 = 当前正式合成配置。"""
    return config.chattts_formal_params()


class ChatSeedError(RuntimeError):
    pass


class ChatSeedBusy(ChatSeedError):
    pass


_JOB_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_ORDER: list[str] = []
_CANCEL: dict[str, threading.Event] = {}
_ACTIVE_JOB_ID: str | None = None


# ---------------- 通用 ----------------
def _atomic_write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _load_json(path: Path, default=None):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def normalize_params(raw: dict | None) -> dict:
    """校验本次试听用的 ChatTTS 参数（26 项全部可调；未传项默认取当前正式配置），拒绝其他引擎专属参数。"""
    src = dict(raw or {})
    for k in FOREIGN_KEYS:
        if k in src and src[k] is not None:
            raise ValueError(f"ChatTTS 不使用参数 {k}（那是其他引擎的专属参数，不得混入）")
    return config.normalize_chattts_params(src, base=config.chattts_formal_params(), strict=True)


def load_config() -> dict:
    fp = config.chattts_formal_params()
    return {
        "params": dict(fp),
        "locked": False,
        "defaults": dict(fp),
        "formal": fp,
        "bounds": {k: list(v) for k, v in config.CHATTTS_BOUNDS.items()},
    }


# ---------------- 音色 / 元信息 ----------------
def voice_meta(bid: str) -> dict:
    """ChatTTS 专用元信息：只读本书生产音色与 ChatTTS 配置，不读 Qwen3 / GPT 的模型与参数。

    返回预置音色列表 voices（与主页面「朗读设置 → 音色」同源，24 个说话人向量），
    供找种子面板选择本次试听音色；默认跟随本书当前 ChatTTS 音色，本书音色非 ChatTTS 时回落到默认预置音色。
    """
    from .tts import get_adapter
    adapter = get_adapter()
    book_voice = library.book_voice(bid)
    vmap = config.chattts_voice_map()
    book_ok = bool(config.is_chattts_voice(book_voice) and book_voice in vmap)
    voices = [{"id": vid, "label": v[0]} for vid, v in vmap.items()]
    default_voice = book_voice if book_ok else (config.default_chattts_voice() or (voices[0]["id"] if voices else ""))
    label = vmap[default_voice][0] if default_voice in vmap else ""
    return {
        "engine": "chattts",
        "adapter": adapter.name,
        "voice": default_voice,
        "voice_label": label,
        "book_voice": book_voice,
        "book_voice_label": vmap[book_voice][0] if book_ok else "",
        "book_voice_ok": book_ok,
        "voices": voices,
        "voice_count": len(vmap),
        "model": str(config.CHATTTS_MODEL_DIR),
        "model_label": "ChatTTS 官方预训练 · PyTorch（多音色种子）",
        "sample_rate": 24000,
        "tts_engine": config.tts_engine(),
    }


def _check_voice(bid: str) -> str:
    """本书当前音色必须是 speaker 目录里的 ChatTTS 音色；不是时明确报错，不自动改写音色。"""
    voice = library.book_voice(bid)
    if not (config.is_chattts_voice(voice) and voice in config.chattts_voice_map()):
        raise ChatSeedError(
            f"本书当前音色不是 ChatTTS 音色（{voice or '未设置'}）："
            "请先在主页面「朗读设置 → 音色」选择 ChatTTS 音色并保存")
    return voice


def _resolve_voice(bid: str, voice: str | None = None) -> str:
    """确定本次试听音色：面板显式选择的预置音色优先，未指定时回落到本书当前音色。不改写本书音色。"""
    v = str(voice or "").strip()
    if v:
        if not (config.is_chattts_voice(v) and v in config.chattts_voice_map()):
            raise ChatSeedError(f"不支持的 ChatTTS 预置音色：{v}")
        return v
    return _check_voice(bid)


# ---------------- 种子 ----------------
def make_seeds(seeds: list | None, count: int | None) -> list[int]:
    """显式种子列表最多 20 个且去重；否则随机 1~20 个（0 ~ 2^31-1）。"""
    out: list[int] = []
    if isinstance(seeds, list) and seeds:
        if len(seeds) > 20:
            raise ValueError("一次最多 20 个种子")
        for x in seeds:
            if isinstance(x, bool):
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            try:
                s = int(str(x).strip())
            except (TypeError, ValueError):
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            if s < 0 or s > 0x7FFFFFFF:
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            if s not in out:
                out.append(s)
        if not out:
            raise ValueError("至少需要 1 个种子")
        return out
    try:
        c = int(count) if count is not None and count != "" else SEED_DEFAULT
    except (TypeError, ValueError):
        c = SEED_DEFAULT
    if c < SEED_MIN or c > SEED_MAX:
        raise ValueError(f"随机种子数量需在 {SEED_MIN}~{SEED_MAX} 之间")
    while len(out) < c:
        s = random.randint(0, 0x7FFFFFFF)
        if s not in out:
            out.append(s)
    return out


# ---------------- 任务存储 ----------------
def _jobs_root(bid: str) -> Path:
    return library.work_dir(bid) / "chatseed"


def _public_item(it: dict) -> dict:
    return {k: v for k, v in it.items() if not k.startswith("_")}


def public_job(job: dict | None) -> dict | None:
    if not job:
        return None
    return {
        "kind": "chatseed",
        "job_id": job["job_id"],
        "bid": job["bid"],
        "status": job["status"],
        "phase": job.get("phase") or "",
        "message": job.get("message") or "",
        "total": job.get("total", 0),
        "done": job.get("done", 0),
        "error": job.get("error") or "",
        "created_at": job.get("created_at"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
        "params": job.get("params") or {},
        "items": [_public_item(x) for x in (job.get("items") or [])],
    }


def active_job_for(bid: str | None = None) -> dict | None:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if j and j.get("status") == "running" and (bid is None or j.get("bid") == bid):
            return j
        return None


def latest_job(bid: str, job_id: str | None = None) -> dict | None:
    with _JOB_LOCK:
        if job_id:
            j = _JOBS.get(job_id)
            if j and j.get("bid") == bid:
                return j
        else:
            for jid in reversed(_ORDER):
                j = _JOBS.get(jid)
                if j and j.get("bid") == bid:
                    return j
    p = _jobs_root(bid) / "latest.json"
    d = _load_json(p)
    # public_job 旧版本落盘没有 kind 字段：兼容旧 latest.json，避免后端重启后读不到上次结果（看不到种子）
    if isinstance(d, dict) and d.get("bid") == bid and d.get("kind") in (None, "chatseed"):
        if job_id and d.get("job_id") != job_id:
            return None
        return d
    return None


def job_state(bid: str, job_id: str | None = None) -> dict:
    j = latest_job(bid, job_id)
    if j and j.get("status") == "running" and job_id not in _JOBS and not _ACTIVE_JOB_ID:
        j = dict(j)
        j["status"] = "error"
        j["error"] = "网页服务重启，上次 ChatTTS 找种子任务已中断"
        j["message"] = j["error"]
    return public_job(j) or {}


def job_audio_path(bid: str, job_id: str, fname: str) -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{8}", job_id or ""):
        return None
    if not re.fullmatch(r"cs_\d+\.wav", fname or ""):
        return None
    p = _jobs_root(bid) / "jobs" / job_id / fname
    return p if p.is_file() else None


# ---------------- 测试文本建议（从本书取一段，不涉及样板） ----------------
def suggest_test_text(bid: str, chapter: int | None = None) -> dict:
    """从当前书情绪稿/原文取一段试听文本（沿用 quickseed 的取段与 200 字内截断，不涉及样板）。"""
    r = quickseed.suggest_test_text(bid, chapter, None, "")
    r.pop("max_chars", None)  # ChatTTS 试听文本不设字数上限，不向面板暴露 quickseed 的 200 字限制
    text = str(r.get("text") or "")
    r["chars"] = quickseed.count_chars(text)
    return r


# ---------------- 启动批量 ----------------
def start_job(bid: str, test_text: str,
              seeds: list | None = None, count: int | None = None,
              params: dict | None = None, voice: str | None = None) -> dict:
    """校验输入并启动 ChatTTS 专用后台批量试听。仅 chattts 模式可用，参数锁定为正式合成值。

    voice 为面板选择的 ChatTTS 预置音色（可选）；不传时沿用本书当前音色。只影响本次试听，不改本书音色。
    """
    global _ACTIVE_JOB_ID
    if config.tts_engine() != "chattts":
        raise ValueError("当前不是 ChatTTS 模式：请先在“朗读设置”里切换到 ChatTTS 引擎再使用 ChatTTS 专用找种子")
    with _JOB_LOCK:
        if _ACTIVE_JOB_ID:
            aj = _JOBS.get(_ACTIVE_JOB_ID)
            if aj and aj.get("status") == "running":
                raise ChatSeedBusy("已有 ChatTTS 找种子任务在运行，等它完成或先停止")
    if quickseed.active_job_for():
        raise ChatSeedBusy("Qwen3-TTS 的快速找种子（或十批筛选）任务正在运行，等它结束或先停止")
    sj = quickseed._SCREEN_JOBS.get(quickseed._ACTIVE_SCREEN_ID) if quickseed._ACTIVE_SCREEN_ID else None
    if sj and sj.get("status") == "running":
        raise ChatSeedBusy("Qwen3-TTS 的十批筛选正在运行，等它结束或先停止")
    if gptseed.active_job_for():
        raise ChatSeedBusy("GPT-SoVITS 的批量找种子任务正在运行，等它结束或先停止")
    from . import chatvoice as _chatvoice
    if _chatvoice.active_job_for():
        raise ChatSeedBusy("ChatTTS 随机音色探索任务正在运行，等它完成或先停止")

    text = quickseed._clean_text(test_text)
    if not text or not has_speakable(text):
        raise ValueError("请填写本次批量试听用的输入文本")
    p = normalize_params(params)
    want_voice = str(voice or "").strip()
    voice = _resolve_voice(bid, voice)
    seed_list = make_seeds(seeds if seeds is not None else None, count)
    meta = voice_meta(bid)
    vmap = config.chattts_voice_map()
    voice_label = vmap[voice][0] if voice in vmap else ""

    job_id = secrets.token_hex(4)
    jdir = _jobs_root(bid) / "jobs" / job_id
    jdir.mkdir(parents=True, exist_ok=True)
    now = time.time()
    job = {
        "kind": "chatseed",
        "job_id": job_id,
        "bid": bid,
        "status": "running",
        "phase": "准备",
        "message": f"已准备 {len(seed_list)} 个种子，等待 ChatTTS 语音服务…",
        "total": len(seed_list),
        "done": 0,
        "error": "",
        "created_at": now,
        "started_at": now,
        "finished_at": None,
        "params": {
            "voice": voice,
            "voice_label": voice_label,
            "book_voice": meta["book_voice"],
            "voice_from": "panel" if want_voice else "book",
            "engine": meta["adapter"],
            "model": meta["model"],
            "model_label": meta["model_label"],
            "sample_rate": meta["sample_rate"],
            "test_text": text,
            "test_chars": quickseed.count_chars(text),
            "test_source": "user_input",
            **p,
            "seed_count": len(seed_list),
            "seeds": seed_list,
            "seed_min": SEED_MIN,
            "seed_max": SEED_MAX,
            "uses_reference_sample": False,
            "similarity_scored": False,
        },
        "items": [],
    }
    cancel = threading.Event()
    with _JOB_LOCK:
        _JOBS[job_id] = job
        _ORDER.append(job_id)
        _CANCEL[job_id] = cancel
        while len(_ORDER) > 8:
            old = _ORDER.pop(0)
            _JOBS.pop(old, None)
            _CANCEL.pop(old, None)
        _ACTIVE_JOB_ID = job_id
    t = threading.Thread(target=_run_job, args=(job, cancel, text, voice, seed_list, jdir),
                         name=f"chatseed-{job_id}", daemon=True)
    t.start()
    log.info(f"ChatTTS 找种子开始 | {bid} | 试听音色={voice}（{voice_label}）"
             f" | 本书音色={meta['book_voice'] or '未设置'} | 本次参数 T={p['temperature']} top_p={p['top_p']} top_k={p['top_k']} repetition_penalty={p['repetition_penalty']} speed={p['speed']} skip_refine={p['skip_refine']}"
             f" | 种子={seed_list} | 试听文本{len(text)}字（不使用样板音频、不做相似度打分）")
    return job


def stop_job(bid: str) -> bool:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if not j or j.get("status") != "running" or j.get("bid") != bid:
            return False
        ev = _CANCEL.get(j["job_id"])
        if ev:
            ev.set()
        j["message"] = "正在停止，等当前这条合成结束…"
        return True


def cancel_all() -> int:
    """网页关闭 / 服务停用：请求取消所有运行中的 ChatTTS 找种子任务。"""
    n = 0
    with _JOB_LOCK:
        for jid, ev in _CANCEL.items():
            j = _JOBS.get(jid)
            if j and j.get("status") == "running":
                ev.set()
                n += 1
    return n


def _finalize(job: dict, jdir: Path, status: str, message: str, error: str = "") -> None:
    global _ACTIVE_JOB_ID
    with _JOB_LOCK:
        job["status"] = status
        job["phase"] = "已结束" if status != "running" else job.get("phase")
        job["message"] = message
        if error:
            job["error"] = error
        job["finished_at"] = time.time()
        _atomic_write_json(jdir / "results.json", {
            "kind": "chatseed", "job_id": job["job_id"], "bid": job["bid"], "status": status,
            "finished_at": job["finished_at"], "params": job["params"], "items": job["items"],
        })
        _atomic_write_json(_jobs_root(job["bid"]) / "latest.json", public_job(job))
        if _ACTIVE_JOB_ID == job["job_id"]:
            _ACTIVE_JOB_ID = None
        _CANCEL.pop(job["job_id"], None)
    log.info(f"ChatTTS 找种子结束 | {job['bid']} | 状态={status} | 完成 {job.get('done')}/{job.get('total')} | {message}")


def _build_overrides(job: dict) -> dict:
    """本批任务开始时快照的参数原样传给 ChatTTSAdapter；text_seed 由 synth 的 seed 入参单独传递。"""
    p = job["params"]
    return {k: p[k] for k in config.CHATTTS_DEFAULTS if k in p}


def _audio_metrics(wav_path: Path, text: str) -> tuple[float, float, float, float | None]:
    """只量时长 / 有效语音 / 语速 / 中位基频用于展示，不做样板相似度。"""
    try:
        feat = quickseed.analyze_wav(wav_path, text)
        return feat["duration_s"], feat["voiced_s"], feat["rate"], feat.get("f0")
    except Exception:
        dur = round(wav_duration(wav_path), 2)
        rate = round(quickseed.count_chars(text) / max(dur, 0.1), 2)
        return dur, dur, rate, None


def _run_job(job: dict, cancel: threading.Event, text: str, voice: str,
             seeds: list[int], jdir: Path) -> None:
    from .tts import get_adapter
    try:
        with _JOB_LOCK:
            job["phase"] = "启动语音服务"
            job["message"] = "正在确认 ChatTTS 语音服务在线…"
        adapter = get_adapter()
        if not adapter.name.startswith("chattts:"):
            _finalize(job, jdir, "error", "当前引擎不是 ChatTTS，任务终止", "引擎不是 ChatTTS")
            return
        ok, _ = adapter.health()
        if not ok:
            ok2, msg, _ = modelctl.ensure_tts(None)
            if not ok2:
                _finalize(job, jdir, "error", f"ChatTTS 服务启动失败：{msg}", f"ChatTTS 服务启动失败：{msg}")
                return
        overrides = _build_overrides(job)
        total = len(seeds)
        for i, seed in enumerate(seeds):
            if cancel.is_set():
                _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个种子")
                return
            if config.tts_engine() != "chattts":
                _finalize(job, jdir, "error", "引擎已切换，ChatTTS 找种子任务终止", "引擎已切换，任务终止")
                return
            with _JOB_LOCK:
                job["phase"] = "批量合成"
                job["message"] = f"正在合成第 {i + 1}/{total} 个种子（{seed}）…"
            ok, _ = adapter.health()
            if not ok:
                ok2, msg, _ = modelctl.ensure_tts(None)
                if not ok2:
                    item = {"seed": seed, "error": f"ChatTTS 服务启动失败：{msg}"}
                    with _JOB_LOCK:
                        job["items"].append(item)
                        job["done"] = i + 1
                        job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} 合成失败，继续下一个）"
                    continue
            t0 = time.time()
            try:
                raw = synth._synth_retry(adapter, text, voice, config.DEFAULT_EMOTION, int(seed), overrides=overrides)
                wav_path = jdir / f"cs_{seed}.wav"
                normalize_wav(raw, wav_path)
                duration_s, voiced_s, rate, f0 = _audio_metrics(wav_path, text)
                item = {
                    "seed": seed,
                    "url": f"/api/book/{urllib.parse.quote(job['bid'], safe='')}/chatseed/audio/{job['job_id']}/cs_{seed}.wav",
                    "duration_s": duration_s,
                    "voiced_s": voiced_s,
                    "rate": rate,
                    "f0": f0 if f0 is not None else None,
                    "elapsed_s": round(time.time() - t0, 2),
                    "file": wav_path.name,
                    "bytes": wav_path.stat().st_size,
                    "rank": None,
                }
            except Exception as e:
                item = {"seed": seed, "error": f"{type(e).__name__}: {e}"}
            with _JOB_LOCK:
                job["items"].append(item)
                job["done"] = i + 1
                if item.get("error"):
                    job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} 合成失败，继续下一个）"
                else:
                    job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} · 时长 {item.get('duration_s')} 秒）"
            log.info(f"ChatTTS 找种子进度 | {job['bid']} | {i + 1}/{total} | 种子={seed} | "
                     + (f"失败 {item.get('error')}" if item.get("error") else
                        f"时长={item.get('duration_s')}秒 语速={item.get('rate')}字/秒 基频={item.get('f0')} 耗时={item.get('elapsed_s')}秒 文件={item.get('file')}"))
        if cancel.is_set():
            _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个种子")
            return
        with _JOB_LOCK:
            good = len([x for x in job["items"] if not x.get("error") and x.get("url")])
        _finalize(job, jdir, "done",
                  f"ChatTTS 试听完成：成功 {good}/{total} 个种子，请逐条试听比较自然度、停顿与漏字（不做样板相似度打分）")
    except Exception as e:
        log.exception(f"ChatTTS 找种子异常 | {job.get('bid')}")
        try:
            _finalize(job, jdir, "error", f"ChatTTS 试听失败：{type(e).__name__}: {e}", f"{type(e).__name__}: {e}")
        except Exception:
            pass
