"""本地小说朗读 Web 服务（单音色情感版）：python -m app.server → http://127.0.0.1:8503"""
import asyncio
import json
import logging
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import urllib.parse
import sys
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import annotate, config, gptseed, library, modelctl, pipeline, progseg, quickseed, sampleprofile, synth
from .parsers import chm as chm_parser
from .jsonrepair import normalize_entries
from .logging_setup import rotate_if_big, setup as setup_logging, tail_logs
from .logzh import translate_line
from .tts import get_adapter
from .audio import normalize_wav, wav_duration
from .textutil import clean_tts_segment, has_speakable, strip_for_tts
from . import voiceguard

# pythonw（无控制台）启动时 sys.stdout / sys.stderr 是 None：重定向到日志文件，行为与有控制台一致
if sys.stdout is None or sys.stderr is None:
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    _maxb = int(config.LOG_MAX_MB * 1024 * 1024)
    if sys.stdout is None:
        rotate_if_big(config.LOGS_DIR / "web.out.log", _maxb)   # 打开前轮转：文件被占住后 Windows 改不了名
        sys.stdout = open(config.LOGS_DIR / "web.out.log", "a", encoding="utf-8", buffering=1, errors="replace")
    if sys.stderr is None:
        rotate_if_big(config.LOGS_DIR / "web.err.log", _maxb)
        sys.stderr = open(config.LOGS_DIR / "web.err.log", "a", encoding="utf-8", buffering=1, errors="replace")

setup_logging()
logger = logging.getLogger("nr.web")
library.start_background_scan()

app = FastAPI(title="小说朗读")
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    logger.exception(f"接口异常 | {request.method} {request.url.path}")
    return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)


# ---------------- 网页存活看门狗：关掉网页 → 停任务、停 35B、停语音，清空显存 ----------------
# 前端每 1.2 秒轮询 /api/overview?pid=<标签页id>&vis=<1可见|0后台>：
#   · 切标签/最小化：vis=0，不触发停止；后台标签轮询节流到约 1 分钟一次也够用（PAGE_HIDDEN_GRACE 兜底）
#   · 关标签/跳去别的网站：pagehide 信标，PAGE_LEFT_GRACE 秒内没有新心跳就停全部
#   · 刷新：pagehide 之后新页面 1 秒内重新心跳，落在 4 秒窗口内，不会误停
#   · 浏览器崩溃/强杀：前台 PAGE_GONE_GRACE 秒没心跳即停
PAGE_GONE_GRACE = float(os.environ.get("PAGE_GONE_GRACE", "45"))
PAGE_HIDDEN_GRACE = float(os.environ.get("PAGE_HIDDEN_GRACE", "600"))
PAGE_LEFT_GRACE = float(os.environ.get("PAGE_LEFT_GRACE", "4"))
_tabs: dict[str, dict] = {}
_tabs_lock = threading.Lock()
_watchdog = {"done": True}
_ui_alive = {"written": 0.0}
# TTS 空闲显存回收：首请求后非 PyTorch 工作区/驱动缓存约 1.1GB 只有进程退出才归还，
# 因此按“有合成/试听/播放音频请求或任务运行”刷新活跃时间，空闲超过 TTS_IDLE_STOP_SEC 停掉 TTS 进程。
_tts_idle = {"touch": time.time()}


def _touch_tts_activity() -> None:
    _tts_idle["touch"] = time.time()


def _mark_ui_alive() -> None:
    """把“网页还开着”记到 .cache\\ui_alive.json（最多每秒写一次，别每次 1.2 秒心跳都动盘）。
    重启服务时用它的时间戳判断旧网页是否仍在轮询：在就不再弹新浏览器窗口。"""
    now = time.time()
    if now - _ui_alive["written"] < 1.0:
        return
    _ui_alive["written"] = now
    try:
        config.UI_ALIVE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = config.UI_ALIVE_FILE.with_name(config.UI_ALIVE_FILE.name + ".tmp")
        tmp.write_text(json.dumps({"ts": now}), encoding="utf-8")
        os.replace(tmp, config.UI_ALIVE_FILE)
    except OSError:
        pass


def ui_recently_alive() -> bool:
    """最近 UI_ALIVE_FRESH 秒内有没有网页心跳（后台标签页轮询会被浏览器节流到约 1 分钟一次，所以阈值给得宽）。"""
    try:
        ts = float(json.loads(config.UI_ALIVE_FILE.read_text(encoding="utf-8")).get("ts") or 0)
        return (time.time() - ts) < config.UI_ALIVE_FRESH
    except Exception:
        return False


def _tab_ping(pid: str, visible: bool) -> None:
    with _tabs_lock:
        _tabs[pid] = {"at": time.time(), "visible": visible, "left_at": 0.0}
    _watchdog["done"] = False
    _mark_ui_alive()


def _tab_left(pid: str) -> None:
    with _tabs_lock:
        t = _tabs.setdefault(pid, {"at": time.time(), "visible": True, "left_at": 0.0})
        t["left_at"] = time.time()


def _tab_cleanup() -> int:
    now = time.time()
    with _tabs_lock:
        for pid in list(_tabs):
            t = _tabs[pid]
            idle = now - t["at"]
            if t["left_at"] and now - t["left_at"] >= PAGE_LEFT_GRACE and idle >= PAGE_LEFT_GRACE:
                del _tabs[pid]
                continue
            if idle >= (PAGE_GONE_GRACE if t["visible"] else PAGE_HIDDEN_GRACE):
                del _tabs[pid]
        return len(_tabs)


@app.middleware("http")
async def _page_alive_mw(request: Request, call_next):
    p = request.url.path
    if p == "/api/overview":
        pid = request.query_params.get("pid") or "default"
        _tab_ping(pid, request.query_params.get("vis", "1") != "0")
    elif p == "/api/pagehide":
        _tab_left(request.query_params.get("pid") or "default")
    elif p.startswith("/api/book/"):
        seg = p[len("/api/book/"):].split("/", 1)[0]
        if not library.is_safe_bid(seg):
            return JSONResponse({"error": f"非法书号: {seg}"}, status_code=400)
        # 书相关轮询也是页面存活信号；只有明确离开的标签才允许进入关闭收尾。
        with _tabs_lock:
            for t in _tabs.values():
                if t["left_at"] == 0.0:
                    t["at"] = time.time()
        _watchdog["done"] = False
        _mark_ui_alive()
        # 合成任务、种子试听、逐条音频播放都算 TTS 活跃，重置空闲停服计时
        if (p.endswith("/tts") or p.endswith("/auto") or "/seed/audition" in p
                or "/quickseed/start" in p or "/gptseed/start" in p or p.endswith("/audio")):
            _touch_tts_activity()
    elif p.startswith("/api/job/") or p == "/api/recording":
        _touch_tts_activity()
    return await call_next(request)


@app.post("/api/pagehide")
def api_pagehide():
    return {"ok": True}


@app.get("/api/ui/alive")
def api_ui_alive():
    """给启动脚本用：最近还有没有开着的网页。纯文本 "1"/"0"（bat 里 findstr 好匹配）。
    有 → 启动脚本不再新开浏览器标签；没有 → 正常打开网页。"""
    return PlainTextResponse("1" if ui_recently_alive() else "0")


def _stop_everything_by_page_gone():
    runner = pipeline.runner
    j = runner.job
    if j and j.status == "running":
        runner.stop()
        deadline = time.time() + 8
        while time.time() < deadline and j.status == "running":
            time.sleep(0.3)
    try:
        n = gptseed.cancel_all()   # 网页关闭：取消运行中的 GPT 专用批量找种子任务
        if n:
            logger.info(f"看门狗停止服务 | gptseed | 已请求停止 {n} 个 GPT 批量任务")
    except Exception:
        logger.exception("看门狗停止 GPT 批量找种子失败")
    for name in ("llm", "tts"):
        svc = modelctl.BOTH[name]
        try:
            if svc.status()["state"] != "stopped":
                ok, msg = svc.stop()
                logger.info(f"看门狗停止服务 | {name} | {msg}")
        except Exception:
            logger.exception(f"看门狗停止服务失败 | {name}")
    try:
        config.UI_ALIVE_FILE.unlink(missing_ok=True)   # 网页已关：下次启动网页要正常弹浏览器
    except OSError:
        pass
    logger.info("网页已关闭且无新请求：任务与模型服务已全部停止")


def _maybe_idle_stop_tts():
    """TTS 空闲显存回收：任务运行/种子试听期间保持活跃；空闲超过阈值就停 TTS 进程，归还热态残留显存。"""
    j = pipeline.runner.job
    if (j and j.status == "running") or _seed_audition_lock.locked() or gptseed.active_job_for():
        _touch_tts_activity()
        return
    limit = config.TTS_IDLE_STOP_SEC
    if limit <= 0:
        return
    now = time.time()
    idle = now - _tts_idle["touch"]
    if idle < limit:
        return
    try:
        st = modelctl.tts_service.status()
        if st.get("state") in ("ready", "loading"):
            ok, msg = modelctl.tts_service.stop()
            logger.info(f"空闲显存回收 | tts | 空闲{int(idle)}秒>=阈值{limit}秒 | 停止={ok} {msg}")
    finally:
        _tts_idle["touch"] = time.time()


def _start_page_watchdog():
    def loop():
        while True:
            time.sleep(1.0)
            try:
                _maybe_idle_stop_tts()
            except Exception:
                logger.exception("空闲显存回收检查异常")
            if _watchdog["done"]:
                continue
            try:
                # 种子试听期间浏览器会暂停心跳，但试听是用户主动请求，不能因此把语音服务停掉
                if _seed_audition_lock.locked():
                    continue
                if _tab_cleanup() == 0:
                    _watchdog["done"] = True
                    _stop_everything_by_page_gone()
            except Exception:
                logger.exception("看门狗收尾异常")

    threading.Thread(target=loop, daemon=True, name="page-gone-watchdog").start()


def _err(msg: str, code: int = 400):
    return JSONResponse({"error": msg}, status_code=code)


def _job_running_on(bid: str) -> bool:
    j = pipeline.runner.job
    return bool(j and j.status == "running" and j.book_id == bid)


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


# 健康检查缓存：网页每 1.2 秒轮询一次，服务离线时不能让每个请求都等超时
_hc = {"at": 0.0, "llm": (False, None), "tts": (False, {})}
_hc_lock = threading.Lock()


def _health(ttl: float = 3.0):
    with _hc_lock:
        if time.time() - _hc["at"] > ttl:
            adapter = get_adapter()
            if modelctl._port_pid(modelctl.LLM_PORT):
                _hc["llm"] = annotate.llm_status()
            else:
                _hc["llm"] = (False, None)
            if modelctl._port_pid(modelctl.tts_service.port):
                _hc["tts"] = adapter.health()
            else:
                _hc["tts"] = (False, {})
            _hc["at"] = time.time()
        return _hc["llm"], _hc["tts"]


def _disk() -> dict:
    out = {}
    for label, p in (("I", "I:\\"), ("C", "C:\\")):
        try:
            u = shutil.disk_usage(p)
            out[label] = {"free_gb": round(u.free / 1073741824, 1), "total_gb": round(u.total / 1073741824, 1)}
        except Exception:
            pass
    return out


# ---------------- 总览 ----------------
@app.get("/api/overview")
def api_overview():
    adapter = get_adapter()
    (llm_ok, llm_model), (tts_ok, tts_info) = _health()
    return {
        "llm_online": llm_ok, "llm_model": llm_model or config.LLM_MODEL, "llm_base_url": config.LLM_BASE_URL,
        "tts_label": adapter.label, "tts_online": tts_ok, "tts_info": tts_info,
        "voices": adapter.voices(), "voice_default": config.VOICE_DEFAULT,
        "gpu": pipeline.gpu_memory(), "ffmpeg_ok": bool(config.ffmpeg_path()), "ffmpeg": config.ffmpeg_path() or "",
        "job": pipeline.runner.snapshot(), "library_total": library.library_count(),
        "min_free_vram_mb": config.TTS_MIN_FREE_VRAM_MB,
        "services": {"llm": modelctl.llm_service.status(), "tts": modelctl.tts_service.status()},
        "disk": _disk(), "tts_model": modelctl.tts_service.cur_model,
         "tts_model_label": config.SPEECHCPP_MODEL_LABELS.get(Path(str(modelctl.tts_service.cur_model or "")).name, modelctl.tts_service.cur_model),
         "tts_fixed_params": {
             "temperature": config.TTS_FIXED_TEMPERATURE,
             "top_p": config.TTS_FIXED_TOP_P,
             "top_k": config.TTS_FIXED_TOP_K,
             "repetition_penalty": config.TTS_FIXED_REPETITION_PENALTY,
             "max_seconds": config.TTS_FIXED_MAX_SECONDS,
             "code_predictor": "默认",
             "ref_audio": False,
             "speed": False,
         },
         "llm_model_path": modelctl.selected_llm_path(),
        "tts_engine": config.tts_engine(),
        "tts_engine_choices": [
            {"id": "qwen3", "label": "Qwen3-TTS 1.7B 预置音色"},
            {"id": "sovits", "label": "GPT-SoVITS 样本克隆（程序切段）"},
        ],
        "clone_voices": config.clone_voice_options(),
        "clone_config": {
            "ref_audio": "",
            "ref_text": config.SOVITS_REF_TEXT,
            "gpt_model": config.SOVITS_GPT_MODEL.name,
            "sovits_model": config.SOVITS_VITS_MODEL.name,
            "text_language": config.SOVITS_TEXT_LANGUAGE,
            "top_k": config.SOVITS_TOP_K, "top_p": config.SOVITS_TOP_P,
            "temperature": config.SOVITS_TEMPERATURE, "speed": config.SOVITS_SPEED,
            "sample_steps": config.SOVITS_SAMPLE_STEPS, "cfg_rate": config.SOVITS_CFG_RATE,
            "max_chars": config.SOVITS_MAX_CHARS,
            "gpt_seg_min": config.GPT_SEG_MIN, "gpt_seg_max": config.GPT_SEG_MAX,
        },
    }


# ---------------- 模型服务（网页启停 35B / TTS）----------------
@app.get("/api/services")
def api_services():
    return {"llm": modelctl.llm_service.status(), "tts": modelctl.tts_service.status(),
            "gpu": pipeline.gpu_memory(), "disk": _disk()}


@app.post("/api/service/tts/engine")
async def api_service_tts_engine(request: Request):
    """切换语音引擎（qwen3 预置音色 / sovits 样本克隆）。停旧服务、作废旧章节标记，段缓存按引擎隔离不动。"""
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        return _err("有任务在运行，等它结束再切换语音引擎")
    body = await request.json() if await request.body() else {}
    engine = str(body.get("engine") or "").strip()
    try:
        engine = config.set_tts_engine(engine)
    except ValueError as e:
        return _err(str(e))
    ok, msg = modelctl.tts_service.stop()
    modelctl.tts_service.cur_model = (config.SOVITS_VITS_MODEL.name
                                      if engine == "sovits" else config.SPEECHCPP_MODEL)
    with _hc_lock:
        _hc["at"] = 0.0
    n_markers = 0
    for p in config.WORK_DIR.glob("*/synth/ch*.json"):
        p.unlink(missing_ok=True)
        n_markers += 1
    logger.info(f"切换语音引擎 | {engine} | 停止旧服务={ok} {msg} | 作废章节标记={n_markers}")
    return {"ok": True, "engine": engine, "stop_msg": msg, "invalidated_markers": n_markers}


@app.post("/api/service/llm/model")
async def api_service_llm_model(request: Request):
    """保存标注模型下拉框选择（无需改配置）；服务在跑别的模型时提示重启，任务开始前也会自动切换。"""
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        return _err("有任务在运行，等它结束再切换标注模型")
    body = await request.json() if await request.body() else {}
    try:
        path = modelctl.set_selected_llm_model(str(body.get("model") or ""))
    except ValueError as e:
        return _err(str(e))
    st = modelctl.llm_service.status()
    restart_required = bool(st.get("restart_required"))
    logger.info(f"网页选择标注模型 | {path} | 需要重启={restart_required}")
    return {"ok": True, "selected_model": path, "restart_required": restart_required,
            "model": modelctl.llm_model_entry(path)}


@app.post("/api/service/{name}/start")
async def api_service_start(name: str, request: Request):
    if name not in modelctl.BOTH:
        return _err("未知服务（llm / tts）")
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        return _err("有任务在运行，模型服务由任务自动切换，等它结束再手动操作")
    body = await request.json() if await request.body() else {}
    model_arg = (body.get("model") or "").strip() or None
    if name == "llm":
        if model_arg:
            try:
                model_arg = modelctl.set_selected_llm_model(model_arg)   # 启动所选模型并记住选择
            except ValueError as e:
                return _err(str(e))
        else:
            model_arg = modelctl.selected_llm_path()
    svc = modelctl.BOTH[name]
    if name == "tts":
        _touch_tts_activity()   # 手动启动/重启 TTS 重置空闲计时，避免刚启动就被空闲回收
    modelctl.stop_other(name)  # 8G 显存互斥：先停另一个，再起这个
    ok, msg = svc.start(model_arg)
    if not ok:
        return _err(msg)
    logger.info(f"网页启动服务 | {name} | {msg}")
    return {"ok": True, "message": msg}


@app.post("/api/service/{name}/stop")
def api_service_stop(name: str):
    if name not in modelctl.BOTH:
        return _err("未知服务（llm / tts）")
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        return _err("有任务在运行，先停止任务再手动停服务")
    ok, msg = modelctl.BOTH[name].stop()
    if not ok:
        return _err(msg)
    logger.info(f"网页停止服务 | {name}")
    return {"ok": True, "message": msg}


# ---------------- 书库 ----------------
@app.get("/api/books")
def api_books(q: str = "", offset: int = 0, limit: int = 60, refresh: bool = False,
              category: str = "", sort: str = "name"):
    if refresh:
        library.scan_library(force=True)
    return library.search(q.strip(), max(0, offset), max(1, min(limit, 200)),
                          category=category.strip(), sort=sort.strip() or "name")


@app.get("/api/library/synth")
def api_synth_library():
    """已合成语音目录：每本有完整合成章节/封装成品的书一个独立目录。"""
    return library.synth_library()


@app.post("/api/books/open")
async def api_books_open(request: Request):
    body = await request.json()
    path = (body.get("path") or "").strip().strip('"')
    if not path:
        return _err("请填写书的完整路径（TXT、EPUB 或 CHM）")
    try:
        meta = library.prepare_book(path)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")
    return library.book_detail(meta["id"])


@app.post("/api/books/upload")
async def api_books_upload(file: UploadFile = File(...)):
    name = Path(file.filename or "book.txt").name
    ext = Path(name).suffix.lower()
    if ext not in library.SUPPORTED:
        return _err("只支持 TXT / EPUB / CHM 文件")
    config.BOOKS_DIR.mkdir(parents=True, exist_ok=True)
    dest = config.BOOKS_DIR / name
    with dest.open("wb") as f:
        while True:
            buf = await file.read(1 << 20)
            if not buf:
                break
            f.write(buf)
    try:
        meta = library.prepare_book(dest)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")
    return library.book_detail(meta["id"])


@app.get("/api/book/{bid}")
def api_book(bid: str):
    try:
        detail = library.book_detail(bid)
    except FileNotFoundError:
        item = library.find_by_id(bid)
        if not item:
            return _err(f"未找到这本书（{bid}）：书库目录里没有对应文件，可能已移动或删除", 404)
        try:
            library.prepare_book(item["path"])
            detail = library.book_detail(bid)
            logger.info(f"首次打开自动解析 | {bid} | {item['path']}")
        except Exception as e:
            return _err(f"解析失败：{type(e).__name__}: {e}")
    job = pipeline.runner.snapshot()
    detail["job"] = job if (job and job.get("book_id") == bid) else None
    return detail


@app.delete("/api/book/{bid}")
def api_book_delete(bid: str, outputs: bool = False):
    if _job_running_on(bid):
        return _err("这本书正在跑任务，先停止再删除")
    wd = library.work_dir(bid)
    library.cleanup_synth_folder(bid, remove_outputs=outputs)
    if wd.exists():
        shutil.rmtree(wd, ignore_errors=True)
    if outputs:
        for ext in ("m4b", "mp3"):
            for f in library.output_paths(bid, ext):
                if f.exists():
                    f.unlink()
    return {"ok": True}


def _invalidate_after_voice_change(bid: str, old: str, new: str) -> None:
    """本书音色变化后作废已合成章节标记；GPT 批量找种子的参考样本与本书音色同源，随主页面选择自动跟随。"""
    if new == old:
        return
    wd = library.work_dir(bid)
    for idx in library._indexed_files(wd / "synth"):
        if synth.load_marker(wd, int(idx)):
            synth.invalidate_chapter(wd, int(idx))
    logger.info(f"换音色 | {bid} | {old} -> {new}（GPT 批量找种子参考样本自动跟随）")


@app.post("/api/book/{bid}/voice")
async def api_book_voice(bid: str, request: Request):
    """换这本书的朗读音色（全书单音色）。已合成的章节会被作废，需要重新合成。"""
    if _job_running_on(bid):
        return _err("这本书正在跑任务，先停止再换音色")
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    body = await request.json()
    voice = (body.get("voice") or "").strip()
    try:
        old = library.book_voice(bid)
        new = library.save_book_voice(bid, voice)
    except ValueError as e:
        return _err(str(e))
    _invalidate_after_voice_change(bid, old, new)
    return {"ok": True, "voice": new}


_seed_audition_lock = threading.Lock()


def _seed_audition_voice_ok(adapter, voice: str) -> bool:
    """种子试听可用音色校验：GPT-SoVITS 用 样本 目录动态克隆音色，Qwen3-TTS 用预置音色白名单。"""
    if adapter.name.startswith("sovits:"):
        # 与主页面「朗读设置 → 音色」同一事实源（CloneSample:<样本相对路径>），不能再拿 Qwen3 白名单拦截
        return bool(config.is_clone_voice(voice) and voice in config.clone_voice_map())
    return voice in config.QWEN3_SPEAKERS


def _seed_info(bid: str) -> dict:
    wd = library.work_dir(bid)
    adapter = get_adapter()
    voice = library.book_voice(bid)
    default = synth.voice_seed(adapter.name, voice)
    saved = synth.saved_seed(wd)
    return {
        "seed": saved if saved is not None else default,
        "default_seed": default,
        "custom": saved is not None,
        "voice": voice,
        "engine": adapter.name,
    }


@app.get("/api/book/{bid}/seed")
def api_book_seed_get(bid: str):
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    return {"ok": True, **_seed_info(bid)}


@app.post("/api/book/{bid}/seed")
async def api_book_seed_set(bid: str, request: Request):
    """选定这本书固定使用的采样种子；传 null 恢复音色默认种子。"""
    if _job_running_on(bid):
        return _err("这本书正在跑任务，先停止再改种子")
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    body = await request.json()
    raw = body.get("seed")
    seed = None
    if raw is not None and raw != "":
        if isinstance(raw, bool):
            return _err("种子必须是整数")
        try:
            seed = int(raw)
        except (TypeError, ValueError):
            return _err("种子必须是 0 ~ 2147483647 的整数")
        if seed < 0 or seed > 0x7FFFFFFF:
            return _err("种子必须是 0 ~ 2147483647 的整数")
    wd = library.work_dir(bid)
    adapter = get_adapter()
    voice = library.book_voice(bid)
    old = synth.book_seed(wd, adapter.name, voice)
    try:
        synth.save_book_seed(wd, seed)
    except ValueError as e:
        return _err(str(e))
    # 选定种子时把该种子试听时的 GPT 条件快照落盘，正式生成沿用同一套条件
    if seed is not None:
        job_id = str(body.get("job_id") or "").strip()
        job = gptseed.latest_seed_job(bid, job_id or None)
        if job is None and job_id:
            job = gptseed.latest_seed_job(bid)
        gptseed.save_seed_conditions(bid, job, seed)
    info = _seed_info(bid)
    if info["seed"] != old:
        n = synth.invalidate_all_chapters(wd)
        logger.info(f"换种子 | {bid} | {old} -> {info['seed']} | 作废章节 {n}")
    return {"ok": True, **info, "invalidated": info["seed"] != old}


@app.post("/api/book/{bid}/seed/audition")
async def api_book_seed_audition(bid: str, request: Request):
    """用指定的一个（或多个）种子合成同一音色的试听 WAV。固定种子微调：不再随机抽种子。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    j = pipeline.runner.job
    if j and j.status == "running":
        return _err("有任务正在运行，等它结束或先停止任务再试听", 409)
    body = await request.json()
    text = clean_tts_segment(strip_for_tts(str(body.get("text") or "")))
    if not text or not has_speakable(text):
        return _err("请输入要试听的文字")
    if len(text) > 160:
        return _err("试听文字请控制在 160 字以内")
    adapter = get_adapter()
    voice = str(body.get("voice") or library.book_voice(bid)).strip() or library.book_voice(bid)
    if not _seed_audition_voice_ok(adapter, voice):
        return _err(f"音色不在可用列表里: {voice}")
    raw_seeds = body.get("seeds")
    if isinstance(raw_seeds, str):
        txt = raw_seeds.replace("，", ",").replace("、", ",").replace(";", ",").replace("；", ",").replace(" ", ",")
        raw_seeds = [x.strip() for x in txt.split(",") if x.strip()]
    seeds: list[int] = []
    if isinstance(raw_seeds, list) and raw_seeds:
        if len(raw_seeds) > 6:
            return _err("一次最多试听 6 个种子")
        for x in raw_seeds:
            if isinstance(x, bool):
                return _err("种子必须是整数")
            try:
                s = int(x)
            except (TypeError, ValueError):
                return _err("种子必须是 0 ~ 2147483647 的整数")
            if s < 0 or s > 0x7FFFFFFF:
                return _err("种子必须是 0 ~ 2147483647 的整数")
            if s not in seeds:
                seeds.append(s)
    if not seeds:
        return _err("请填写要试听的种子（0 ~ 2147483647）；用 −1 / +1 微调或手动输入后试听")
    # 合成是阻塞调用（每个种子几秒到十几秒），丢到线程池跑，避免卡住整个 Web 事件循环：
    # 卡住时浏览器 /api/overview 心跳进不来，看门狗会误判网页已关并把语音服务停掉
    try:
        items, start_error = await asyncio.to_thread(
            _run_seed_audition, bid, text, voice, seeds, adapter
        )
    except Exception as e:
        logger.exception(f"种子试听异常 | {bid}")
        return _err(f"种子试听失败：{type(e).__name__}: {e}", 500)
    if start_error:
        return _err(f"语音服务启动失败：{start_error}", 500)
    info = _seed_info(bid)
    if adapter.name.startswith("sovits:"):
        cond = gptseed.production_conditions(bid)
        ref_txt_state = f"非空{len(cond['ref_text'])}字" if cond.get("ref_text") else "空（ref_free）"
        logger.info(f"种子试听 | {bid} | 引擎={adapter.name} | voice={voice} | seeds={seeds} | text={text[:24]!r}"
                    f" | 锁定参数 T={cond['temperature']} top_p={cond['top_p']} top_k={cond['top_k']}"
                    f" speed={cond['speed']} steps={cond['sample_steps']} cfg_rate={cond['cfg_rate']}"
                    f" ref_sample=样本/{cond.get('ref_sample_rel') or '—'} prompt_text={ref_txt_state}"
                    f" text_language={cond['text_language']} 条件来源={cond.get('source')}")
    else:
        logger.info(f"种子试听 | {bid} | 引擎={adapter.name} | voice={voice} | seeds={seeds} | text={text[:24]!r}")
    return {"ok": True, "voice": voice, "engine": adapter.name, "text": text, **info, "items": items}


def _run_seed_audition(bid: str, text: str, voice: str, seeds: list[int], adapter):
    """在线程中执行：锁住看门狗，逐颗种子合成；每条前确认语音服务还在，停了就重新拉起再合成。"""
    wd = library.work_dir(bid)
    is_sovits = adapter.name.startswith("sovits:")
    with _seed_audition_lock:
        ok, _ = adapter.health()
        if not ok:
            ok2, msg, _ = modelctl.ensure_tts(None)
            if not ok2:
                return [], msg
        token = secrets.token_hex(6)
        adir = wd / "audition"
        adir.mkdir(parents=True, exist_ok=True)
        items = []
        for seed in seeds:
            ok, _ = adapter.health()
            if not ok:
                ok2, msg, _ = modelctl.ensure_tts(None)
                if not ok2:
                    items.append({"seed": seed, "error": f"语音服务启动失败：{msg}"})
                    continue
            try:
                if is_sovits:
                    # 种子试听与 GPT 找种子/正式生成/长章完全同口径：锁定 0.92/0.98/50/1.0，
                    # 参考文本取本书正式生成条件快照（选种子时同款），只显式传 seed 触发 torch.manual_seed。
                    cond = gptseed.production_conditions(bid)
                    overrides = {
                        "temperature": cond["temperature"],
                        "top_p": cond["top_p"],
                        "top_k": cond["top_k"],
                        "speed": cond["speed"],
                        "sample_steps": cond["sample_steps"],
                        "cfg_rate": cond["cfg_rate"],
                        "prompt_text": cond.get("ref_text") or "",
                        "prompt_language": cond.get("ref_language") or config.SOVITS_REF_LANGUAGE,
                        "text_language": cond.get("text_language") or config.SOVITS_TEXT_LANGUAGE,
                        "cut_punc": cond.get("cut_punc") or config.SOVITS_CUT_PUNC,
                        "seed": int(seed),
                    }
                else:
                    # 手动种子试听固定参数口径；不传 ref_audio/speed，code_predictor 使用引擎默认
                    overrides = {
                        "temperature": config.TTS_FIXED_TEMPERATURE,
                        "top_p": config.TTS_FIXED_TOP_P,
                        "top_k": config.TTS_FIXED_TOP_K,
                        "repetition_penalty": config.TTS_FIXED_REPETITION_PENALTY,
                        "max_seconds": config.TTS_FIXED_MAX_SECONDS,
                    }
                raw = synth._synth_retry(
                    adapter, text, voice, config.DEFAULT_EMOTION, seed,
                    overrides=overrides,
                )
            except Exception as e:
                items.append({"seed": seed, "error": f"{type(e).__name__}: {e}"})
                continue
            fname = f"aud_{token}_{seed}.wav"
            p = adir / fname
            normalize_wav(raw, p)
            okp, f0 = synth._pitch_ok(p, voice)
            items.append({
                "seed": seed,
                "url": f"/api/book/{urllib.parse.quote(bid, safe='')}/audition/{token}/{fname}",
                "duration_s": round(wav_duration(p), 2),
                "f0": f0,
                "pitch_ok": bool(okp),
            })
        return items, None


@app.get("/api/book/{bid}/audition/{token}/{fname}")
def api_book_seed_audition_audio(bid: str, token: str, fname: str):
    if not re.fullmatch(r"[0-9a-f]{8,32}", token) or not re.fullmatch(r"aud_[0-9a-f]+_\d+\.wav", fname):
        return _err("试听音频不存在", 404)
    p = library.work_dir(bid) / "audition" / fname
    if not p.exists():
        return _err("试听音频不存在", 404)
    return FileResponse(p, media_type="audio/wav", headers={"Cache-Control": "no-store"})


# ---------------- 快速找种子（样板音频 + 样板文本 + 当前小说测试文本，只变种子） ----------------
def _qs_meta(bid: str) -> dict:
    adapter = get_adapter()
    voice = library.book_voice(bid)
    model_file = Path(str(modelctl.tts_service.cur_model or config.SPEECHCPP_MODEL)).name
    info = config.QWEN3_SPEAKERS.get(voice)
    return {
        "voice": voice,
        "voice_label": info[0] if info else "",
        "engine": adapter.name,
        "model": model_file,
        "model_label": config.SPEECHCPP_MODEL_LABELS.get(model_file, model_file),
        "model_caps": adapter.model_caps(),
    }


@app.get("/api/seed/samples")
def api_qs_samples():
    return {"ok": True, "dir": str(quickseed.SAMPLES_DIR), "items": quickseed.list_samples()}


@app.post("/api/seed/sample/upload")
async def api_qs_sample_upload(file: UploadFile = File(...)):
    """上传新的参考样板音频（保存到 样本/上传/，原文件不动）。"""
    try:
        data = await file.read()
        if len(data) > 100 * 1024 * 1024:
            return _err("样板音频不能超过 100 MB")
        item = await asyncio.to_thread(quickseed.save_upload, file.filename or "sample", data)
    except ValueError as e:
        return _err(str(e))
    except Exception as e:
        logger.exception("上传样板失败")
        return _err(f"上传样板失败：{type(e).__name__}: {e}", 500)
    logger.info(f"上传样板 | {item['name']} | {item['size']} 字节")
    return {"ok": True, "item": item, "items": quickseed.list_samples()}


@app.post("/api/seed/sample/text")
async def api_qs_sample_text(request: Request):
    """登记/更新某个样板音频对应的样板文本（样板文本只读展示，用于校准样板语速）。"""
    body = await request.json()
    try:
        m = quickseed.save_ref_text(str(body.get("sample") or ""), str(body.get("ref_text") or ""),
                                    body.get("source") if "source" in body else None)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e))
    return {"ok": True, "ref_text": m.get("ref_text") or "", "ref_source": m.get("ref_source") or "", "items": quickseed.list_samples()}


@app.get("/api/seed/sample/audio")
def api_qs_sample_audio(name: str = ""):
    try:
        p = quickseed.resolve_sample(name)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e), 404)
    media = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    return FileResponse(p, media_type=media, headers={"Cache-Control": "no-store"})


@app.get("/api/book/{bid}/quickseed")
def api_qs_state(bid: str, job: str = ""):
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    meta = library.get_meta(bid) or {}
    return {
        "ok": True,
        "defaults": {
            "seed_min": quickseed.SEED_MIN,
            "seed_max": quickseed.SEED_MAX,
            "seed_default": quickseed.SEED_DEFAULT,
            "test_max_chars": quickseed.TEST_MAX_CHARS,
            "ref_text_max_chars": quickseed.REF_TEXT_MAX_CHARS,
        },
        "samples": quickseed.list_samples(),
        "samples_dir": str(quickseed.SAMPLES_DIR),
        "job": quickseed.job_state(bid, job or None),
        "seed_info": _seed_info(bid),
        "book": {"id": bid, "title": str(meta.get("title") or bid), "source": str(meta.get("source") or "")},
        "test_versions": quickseed.related_versions(bid),
        **_qs_meta(bid),
    }


@app.get("/api/book/{bid}/quickseed/testtext")
def api_qs_testtext(bid: str, chapter: int | None = None, source_bid: str = "", sample: str = ""):
    """从当前书（或用户明确选定的同书另一版本）情绪稿/原文取测试文本。
    sample 传入当前样板名时，自动跳过与样板文本重合的开头段落，避免把样板文本当测试文本。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    src_bid = (source_bid or "").strip() or None
    if src_bid and src_bid != bid and not library.get_meta(src_bid):
        return _err("找不到指定版本的书", 404)
    avoid = ""
    if sample:
        try:
            avoid = quickseed.get_ref_text(sample)
        except (ValueError, FileNotFoundError):
            avoid = ""
    try:
        r = quickseed.suggest_test_text(bid, chapter, src_bid, avoid)
    except ValueError as e:
        return _err(str(e))
    return {"ok": True, **r}


@app.post("/api/book/{bid}/quickseed/start")
async def api_qs_start(bid: str, request: Request):
    """开始一批快速找种子：固定样板/样板文本/测试文本/音色/其他参数，只变化种子（默认 12 个，范围 10~20）。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    if config.tts_engine() == "sovits":
        return _err("当前是 GPT-SoVITS 模式：请使用 GPT 专用批量找种子入口（与 Qwen3-TTS 链路完全分开）", 409)
    j = pipeline.runner.job
    if j and j.status == "running":
        return _err("有任务正在运行，等它结束或先停止任务再试听", 409)
    body = await request.json()
    voice = str(body.get("voice") or library.book_voice(bid)).strip() or library.book_voice(bid)
    try:
        job = await asyncio.to_thread(
            quickseed.start_job, bid,
            str(body.get("sample") or ""), str(body.get("ref_text") or ""),
            str(body.get("test_text") or ""), voice,
            body.get("seeds"), body.get("count"),
            {
                "test_book_title": body.get("test_book_title"),
                "test_book_source": body.get("test_book_source"),
                "test_is_current_book": body.get("test_is_current_book"),
            },
        )
    except quickseed.QuickSeedBusy as e:
        return _err(str(e), 409)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e))
    except Exception as e:
        logger.exception(f"快速找种子启动异常 | {bid}")
        return _err(f"快速找种子启动失败：{type(e).__name__}: {e}", 500)
    return {"ok": True, "job": quickseed.public_job(job), **_qs_meta(bid)}


@app.post("/api/book/{bid}/quickseed/stop")
def api_qs_stop(bid: str):
    if not quickseed.stop_job(bid):
        return _err("当前没有正在运行的快速找种子任务", 409)
    return {"ok": True}


@app.get("/api/book/{bid}/quickseed/audio/{job_id}/{fname}")
def api_qs_audio(bid: str, job_id: str, fname: str):
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    p = quickseed.job_audio_path(bid, job_id, fname)
    if p is None:
        return _err("试听音频不存在", 404)
    return FileResponse(p, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/api/book/{bid}/quickseed/screen")
def api_qs_screen_state(bid: str):
    """十批筛选状态：每批结果、逐级精筛与淘汰原因、最终候选。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    return {
        "ok": True,
        "screen": quickseed.screen_state(bid),
        "defaults": {
            "base_seed": quickseed.BASE_SEED_DEFAULT,
            "batch_count": quickseed.BATCH_DEFAULT,
            "per_batch": quickseed.SEED_MAX,
            "final_keep": quickseed.FINAL_DEFAULT,
            "batch_min": quickseed.BATCH_MIN, "batch_max": quickseed.BATCH_MAX,
            "seed_min": quickseed.SEED_MIN, "seed_max": quickseed.SEED_MAX,
            "final_min": quickseed.FINAL_MIN, "final_max": quickseed.FINAL_MAX,
        },
        **_qs_meta(bid),
    }


@app.post("/api/book/{bid}/quickseed/screen/start")
async def api_qs_screen_start(bid: str, request: Request):
    """开始十批筛选：每批 10~20 个种子 → 每批前三 → 多级精筛 → 终选复核 → 最终 N 个候选。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    if config.tts_engine() == "sovits":
        return _err("当前是 GPT-SoVITS 模式：请使用 GPT 专用批量找种子入口（与 Qwen3-TTS 链路完全分开）", 409)
    j = pipeline.runner.job
    if j and j.status == "running":
        return _err("有任务正在运行，等它结束或先停止任务再试听", 409)
    body = await request.json()
    voice = str(body.get("voice") or library.book_voice(bid)).strip() or library.book_voice(bid)
    gp = {}
    if isinstance(body.get("gen_params"), dict):
        gp.update(body["gen_params"])
    for k in ("temperature", "top_p", "top_k", "repetition_penalty", "max_seconds"):
        if body.get(k) is not None:
            gp[k] = body[k]
    try:
        screen = await asyncio.to_thread(
            quickseed.start_screen_job, bid,
            str(body.get("sample") or ""), str(body.get("ref_text") or ""),
            str(body.get("test_text") or ""), voice,
            body.get("base_seed"), body.get("batch_count"), body.get("per_batch"), body.get("final_keep"),
            {
                "test_book_title": body.get("test_book_title"),
                "test_book_source": body.get("test_book_source"),
                "test_is_current_book": body.get("test_is_current_book"),
            },
            accept_posthoc=bool(body.get("accept_posthoc_screening")),
            gen_params=gp or None,
        )
    except quickseed.QuickSeedBusy as e:
        return _err(str(e), 409)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e))
    except Exception as e:
        logger.exception(f"十批筛选启动异常 | {bid}")
        return _err(f"十批筛选启动失败：{type(e).__name__}: {e}", 500)
    return {"ok": True, "screen": screen, **_qs_meta(bid)}


@app.post("/api/book/{bid}/quickseed/screen/stop")
def api_qs_screen_stop(bid: str):
    if not quickseed.stop_screen_job(bid):
        return _err("当前没有正在运行的十批筛选任务", 409)
    return {"ok": True}


@app.get("/api/book/{bid}/quickseed/sampleprofile")
def api_qs_sampleprofile(bid: str, sample: str = ""):
    """读取当前样板的深度分析状态（profile + 中文报告 + 是否已确认）。"""
    try:
        sp = quickseed.resolve_sample(sample)
        st = sampleprofile.load_state(sp)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e), 404)
    return {"ok": True, "sample": sample, **st}


@app.post("/api/book/{bid}/quickseed/sampleprofile/analyze")
async def api_qs_sampleprofile_analyze(bid: str, request: Request):
    """对当前样板执行深度声学分析（可复用：按传入 sample / text / original 计算），不改动任何成品。"""
    body = await request.json()
    sample = str(body.get("sample") or "")
    try:
        sp = quickseed.resolve_sample(sample)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e))
    text = str(body.get("text") or "").strip()
    if not text:
        try:
            text = quickseed.get_ref_text(sample)
        except Exception:
            text = ""
    if not text:
        text = sampleprofile.DEFAULT_TEXT
    orig = str(body.get("original") or "").strip()
    orig_path = Path(orig) if orig and Path(orig).is_file() else None
    try:
        prof = await asyncio.to_thread(sampleprofile.analyze_sample, sp, text, orig_path)
        rep = sampleprofile.build_report(prof)
        st = await asyncio.to_thread(sampleprofile.save_state, sp, prof, rep)
        # 同步写一份到项目的分析记录目录，便于跨任务复用与查看
        try:
            out_dir = quickseed._jobs_root(bid)
            out_dir.mkdir(parents=True, exist_ok=True)
            quickseed._atomic_write_json(out_dir / "sample_profile.json", prof)
            tmp = out_dir / "样板声学分析报告.md.tmp"
            tmp.write_text(rep, encoding="utf-8")
            os.replace(tmp, out_dir / "样板声学分析报告.md")
        except Exception:
            pass
    except Exception as e:
        logger.exception(f"样板深度分析失败 | {bid} | {sample}")
        return _err(f"样板深度分析失败：{type(e).__name__}: {e}", 500)
    logger.info(f"样板深度分析完成 | {sample} | 确认状态={'已确认' if st.get('confirmed') else '待确认'}")
    return {"ok": True, "sample": sample, **st}


@app.post("/api/book/{bid}/quickseed/sampleprofile/confirm")
async def api_qs_sampleprofile_confirm(bid: str, request: Request):
    """确认样板分析基准：确认后才允许启动十批筛选。"""
    body = await request.json()
    sample = str(body.get("sample") or "")
    try:
        sp = quickseed.resolve_sample(sample)
        st = sampleprofile.confirm_state(sp)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e))
    logger.info(f"样板分析基准已确认 | {bid} | {sample}")
    return {"ok": True, "sample": sample, **st}


# ---------------- GPT-SoVITS 专用批量快速找种子（与 quickseed 完全隔离） ----------------
def _gp_meta(bid: str) -> dict:
    """GPT 专用元信息：只用 GPT-SoVITS 独立配置 + 本书生产音色（与主页面音色同源），不读 Qwen3 的 voice/model_caps。"""
    cfg = gptseed.load_config()
    from .tts import get_adapter as _ga
    adapter = _ga()
    voice = library.book_voice(bid)
    vinfo = config.clone_voice_map().get(voice)
    label = vinfo[0] if vinfo else (config.clone_voice_label(config.clone_voice_rel(voice))
                                    if config.is_clone_voice(voice) else voice)
    vits = Path(config.SOVITS_VITS_MODEL).name
    gpt = Path(config.SOVITS_GPT_MODEL).name
    return {
        "engine": "sovits",
        "adapter": adapter.name,
        "voice": voice,
        "voice_label": label,
        "gender": "",
        "model": vits,
        "gpt_model": gpt,
        "model_label": f"GPT-SoVITS v2ProPlus（{gpt} + {vits}）",
        "sample_rate": 32000,
        "tts_engine": config.tts_engine(),
        "defaults": {
            "seed_min": gptseed.SEED_MIN,
            "seed_max": gptseed.SEED_MAX,
            "seed_default": gptseed.SEED_DEFAULT,
            "test_max_chars": gptseed.TEST_MAX_CHARS,
            "ref_text_max_chars": gptseed.REF_TEXT_MAX_CHARS,
            "sample_steps": gptseed.SAMPLE_STEPS,
            "cfg_rate": gptseed.CFG_RATE,
            "ref_language": gptseed.REF_LANGUAGE,
            "text_language": gptseed.TEXT_LANGUAGE,
            "bounds": cfg["bounds"],
            "param_defaults": cfg["defaults"],
        },
    }


@app.get("/api/book/{bid}/gptseed")
def api_gp_state(bid: str, job: str = ""):
    """GPT 批量找种子状态：所选参考音频、GPT 独立参数、当前书 latest 任务（独立目录）。参考文本取输入框，不再返回固定文本。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    try:
        ref = gptseed.ref_info(bid)
    except (FileNotFoundError, gptseed.GptSeedError) as e:
        ref = {"error": str(e)}
    return {
        "ok": True,
        "config": gptseed.load_config(),
        "ref": ref,
        "job": gptseed.job_state(bid, job or None),
        **_gp_meta(bid),
    }


@app.post("/api/book/{bid}/gptseed/config")
async def api_gp_config(bid: str, request: Request):
    """保存 GPT-SoVITS 独立参数（.cache/gptseed/config.json）：只作用于 GPT 链路，不动生产默认配置。"""
    body = await request.json()
    raw = body.get("params") if isinstance(body.get("params"), dict) else body
    try:
        cfg = gptseed.save_config(raw)
    except ValueError as e:
        return _err(str(e))
    logger.info(f"GPT 独立参数保存 | {bid} | {cfg['params']}")
    return {"ok": True, "config": cfg, **_gp_meta(bid)}


@app.post("/api/book/{bid}/gptseed/ref")
async def api_gp_ref(bid: str, request: Request):
    """选择 GPT 参考样本 = 设置本书生产音色（与主页面「朗读设置 → 音色」同一事实源，双向同步）。
    只接受项目 样本 文件夹内受支持音频（相对路径），本地维护、不上传文件。"""
    if _job_running_on(bid):
        return _err("这本书正在跑任务，先停止再换音色")
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    body = await request.json()
    rel = str(body.get("path") or body.get("rel") or "").strip()
    if not rel:
        return _err("请选择 样本 文件夹内的音频文件")
    old = library.book_voice(bid)
    try:
        ref = await asyncio.to_thread(gptseed.save_ref_selection, bid, rel)
    except (ValueError, FileNotFoundError, gptseed.GptSeedError) as e:
        return _err(str(e))
    except Exception as e:
        logger.exception(f"GPT 参考样本切换异常 | {bid}")
        return _err(f"切换参考样本失败：{type(e).__name__}: {e}", 500)
    new = library.book_voice(bid)
    _invalidate_after_voice_change(bid, old, new)
    logger.info(f"GPT 参考样本切换 | {bid} | 样本/{ref.get('ref_audio_rel')} | {ref.get('ref_audio_name')} | 本书音色={new} | WAV={ref.get('ref_wav')}")
    return {"ok": True, "ref": ref, **_gp_meta(bid)}


@app.post("/api/book/{bid}/gptseed/start")
async def api_gp_start(bid: str, request: Request):
    """开始 GPT 专用批量找种子：网页输入文本（同时作为当前参考音频的参考文本与试听朗读文本）+ 所选参考样本 + GPT 独立参数 + 批量 seeds。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    if config.tts_engine() != "sovits":
        return _err("当前不是 GPT-SoVITS 模式：请先在“朗读设置”里切换到 GPT-SoVITS 引擎", 409)
    j = pipeline.runner.job
    if j and j.status == "running":
        return _err("有任务正在运行，等它结束或先停止任务再试听", 409)
    body = await request.json()
    seeds = body.get("seeds")
    if isinstance(seeds, str):
        txt = seeds.replace("，", ",").replace("、", ",").replace(";", ",").replace("；", ",").replace(" ", ",")
        seeds = [x.strip() for x in txt.split(",") if x.strip()]
    params = body.get("params") if isinstance(body.get("params"), dict) else {
        k: body.get(k) for k in ("temperature", "top_p", "top_k", "speed") if body.get(k) is not None
    }
    try:
        job = await asyncio.to_thread(
            gptseed.start_job, bid,
            str(body.get("test_text") or ""), seeds, body.get("count"), params or None,
        )
    except gptseed.GptSeedBusy as e:
        return _err(str(e), 409)
    except (ValueError, FileNotFoundError) as e:
        return _err(str(e))
    except Exception as e:
        logger.exception(f"GPT 批量找种子启动异常 | {bid}")
        return _err(f"GPT 批量找种子启动失败：{type(e).__name__}: {e}", 500)
    _touch_tts_activity()
    return {"ok": True, "job": gptseed.public_job(job), **_gp_meta(bid)}


@app.post("/api/book/{bid}/gptseed/stop")
def api_gp_stop(bid: str):
    if not gptseed.stop_job(bid):
        return _err("当前没有正在运行的 GPT 批量找种子任务", 409)
    return {"ok": True}


@app.get("/api/book/{bid}/gptseed/audio/{job_id}/{fname}")
def api_gp_audio(bid: str, job_id: str, fname: str):
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    p = gptseed.job_audio_path(bid, job_id, fname)
    if p is None:
        return _err("试听音频不存在", 404)
    return FileResponse(p, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/api/book/{bid}/chapter/{idx}")
def api_chapter(bid: str, idx: int):
    wd = library.work_dir(bid)
    # 单章正文走快速路径：CHM 直接读解包后的那一页 txt；其他格式走 100 章一片的 pages 分片。
    # 不再为了看一章去反序列化整本 441MB/307MB chapters.json。
    cont = library.chapter_content(bid, idx)
    if cont is not None:
        doc = annotate.load_script(wd, idx)
        return {"index": idx, "title": cont["title"], "chars": cont["chars"],
                "text": cont["text"], "text_head": cont["text"][:600], "script": doc}
    return _err("章节不存在", 404)


@app.post("/api/book/{bid}/chapter/{idx}")
async def api_chapter_save(bid: str, idx: int, request: Request):
    """人工修稿：整章 lines 覆盖保存（会先归一成 text/emotion 两字段）。"""
    if _job_running_on(bid):
        return _err("这本书正在跑任务，先停止再改稿")
    body = await request.json()
    lines = body.get("lines")
    if not isinstance(lines, list):
        return _err("lines 必须是数组")
    wd = library.work_dir(bid)
    old = annotate.load_script(wd, idx) or {"index": idx, "title": "", "chars": 0}
    # 程序切段只保留独立条目：不合并成长条，不套用旧标注清洗，不添加默认情绪。
    new_lines = [{"text": str(it.get("text") or "").strip(), "emotion": ""}
                 for it in lines
                 if isinstance(it, dict) and str(it.get("text") or "").strip()]
    old["lines"] = new_lines
    old["mode"] = "program_seg"
    old["seg_ver"] = progseg.SEG_VER
    old["seg_min"] = config.GPT_SEG_MIN
    old["seg_max"] = config.GPT_SEG_MAX
    old["block_target"] = config.GPT_BLOCK_TARGET
    old["block_max"] = config.GPT_BLOCK_MAX
    joined = "".join(str(it.get("text") or "") for it in new_lines)
    old["src_sha1"] = progseg.content_sha1(joined)
    old["seg_fp"] = progseg.seg_fingerprint(joined)
    old["edited"] = True
    annotate.atomic_write_json(annotate.script_path(wd, idx, gpt=True), old)
    synth.invalidate_chapter(wd, idx)  # 改稿后旧音频对不上新文本：作废该章合成标记
    return {"ok": True, "lines": len(new_lines)}


# ---------------- 直接朗读（逐条取 WAV）+ 朗读断点 ----------------
_live_lock = threading.Lock()  # 逐条合成串行化：同一句被并发请求、或与 concat 临时文件冲突时只合成一次


@app.get("/api/book/{bid}/chapter/{idx}/line/{li}/audio")
def api_line_audio(bid: str, idx: int, li: int):
    """直接朗读：返回单条（句）朗读的 WAV。首次现合成（约 1~3 秒），之后按内容 hash 命中缓存。"""
    if not library.get_meta(bid):
        return _err("找不到这本书（先打开书）", 404)
    j = pipeline.runner.job
    job_running = bool(j and j.status == "running")
    job_blocks_play = job_running and getattr(j, "kind", "") != "tts"
    wd = library.work_dir(bid)
    doc = annotate.load_script(wd, idx)
    if not doc or not (doc.get("lines") or []):
        return _err("本章还没有有效切段稿：先点【仅程序切段】或【批量生成有声书】", 409)
    lines = doc.get("lines") or []
    if li < 0 or li >= len(lines):
        return _err(f"条目超出范围（0~{len(lines) - 1}）", 404)
    adapter = get_adapter()
    voice = library.book_voice(bid)
    line = lines[li]
    with _live_lock:
        # 先看这条是不是已经有缓存音频（整条 wav 或每段 wav 都在）：在就直接拼/取，不体检也不拉起语音模型。
        # 全部已合成好时纯听书 = 0 显存占用、服务重启后也不用重新加载模型。
        ready = synth.line_ready(wd, idx, li, line, voice, adapter.name)
        if job_blocks_play and not ready:
            # 切段/封装/一键任务运行时，缺缓存的条目不抢 GPU；只合成语音(tts)任务允许边合成边直接朗读，由 synth 的段级锁串行化。
            return _err("有任务正在运行，等它结束或先停止任务再朗读", 409)
        if not ready:
            ok, h = adapter.health()
            if not ok:
                logger.info(f"直接朗读：第{idx}章第{li}条没有缓存音频，启动语音服务合成")
                ok2, msg, _ = modelctl.ensure_tts(None)
                if not ok2:
                    logger.error(f"直接朗读：语音服务启动失败 | {msg}")
                    return _err(f"语音服务启动失败：{msg}", 500)
        try:
            path = synth.synth_line(wd, idx, li, line, voice, adapter)
        except Exception as e:
            logger.exception(f"直接朗读：逐条合成失败 | 第{idx}章 第{li}条")
            return _err(f"合成失败：{type(e).__name__}: {e}", 500)
        if not ready:
            try:
                dur = wav_duration(path)
                logger.info(f"直接朗读：第{idx}章 第{li + 1}/{len(lines)} 条逐条音频完成（{dur:.1f} 秒）")
                rdy, total = synth.chapter_lines_status(wd, idx, doc, voice, adapter.name)
                if total and rdy == total:
                    logger.info(f"直接朗读：第{idx}章 {rdy}/{total} 条逐条音频已齐全（章节音频待拼接/封装）")
            except Exception:
                logger.exception(f"直接朗读：记录逐条音频完成日志失败 | 第{idx}章 第{li}条")
    return FileResponse(path, media_type="audio/wav", filename=path.name,
                        headers={"Cache-Control": "no-store"})


_ready_cache: dict[tuple, tuple[tuple[int, int], list[bool]]] = {}
_ready_lock = threading.Lock()


def _audio_dirs_sig(wd: Path) -> tuple[int, int]:
    """live/、wav/ 两个缓存目录的 mtime：任何一条音频落盘都会让它变，用来判断章节就绪表要不要重算。"""
    sig = []
    for sub in ("live", "wav"):
        try:
            sig.append((wd / sub).stat().st_mtime_ns)
        except OSError:
            sig.append(0)
    return (sig[0], sig[1])


@app.get("/api/book/{bid}/chapter/{idx}/ready")
def api_chapter_ready(bid: str, idx: int):
    """本章每一条是否已有缓存音频（True = 直接取/拼就能播，不用起语音模型）。
    前端预取一次拿整章的就绪表，直接跳过已缓存条目，不再逐条试探+下载；只有 False 的条目才去请求合成。"""
    if not library.get_meta(bid):
        return _err("找不到这本书（先打开书）", 404)
    wd = library.work_dir(bid)
    doc = annotate.load_script(wd, idx)
    if not doc or not (doc.get("lines") or []):
        return _err("本章还没有有效切段稿：先点【仅程序切段】或【批量生成有声书】", 409)
    lines = doc.get("lines") or []
    adapter = get_adapter()
    voice = library.book_voice(bid)
    sig = _audio_dirs_sig(wd)
    seed = synth.book_seed(wd, adapter.name, voice)
    key = (bid, idx, voice, adapter.name, seed, len(lines))
    with _ready_lock:
        hit = _ready_cache.get(key)
        if hit and hit[0] == sig:
            return {"idx": idx, "ready": hit[1]}
    flags = [synth.line_ready(wd, idx, li, ln, voice, adapter.name) for li, ln in enumerate(lines)]
    with _ready_lock:
        _ready_cache[key] = (sig, flags)
    return {"idx": idx, "ready": flags}


# ---------------- 大书分级目录 / 分页篇目 / 定位 / 范围统计 / 异步搜索 ----------------
@app.get("/api/book/{bid}/tree")
def api_book_tree(bid: str, path: str = ""):
    """只返回当前节点的直属子分类（一层一层取，不预展开后代）。"""
    try:
        return library.tree_children(bid, path)
    except FileNotFoundError as e:
        return _err(str(e), 404)
    except KeyError:
        return _err("分类节点不存在，可能书已重新解析，请刷新页面", 404)


@app.get("/api/book/{bid}/chapters")
def api_book_chapters(bid: str, path: str = "", page: int = 0, size: int = 100):
    """叶子分类分页取篇目（每页 100 条，逐章状态只算当前页）。"""
    try:
        return library.chapter_page(bid, path, page, size)
    except FileNotFoundError as e:
        return _err(str(e), 404)
    except KeyError:
        return _err("分类节点不存在，可能书已重新解析，请刷新页面", 404)
    except ValueError as e:
        return _err(str(e), 400)


@app.get("/api/book/{bid}/locate")
def api_book_locate(bid: str, idx: int):
    try:
        return library.locate_chapter(bid, idx)
    except FileNotFoundError as e:
        return _err(str(e), 404)


@app.get("/api/book/{bid}/playable")
def api_book_playable(bid: str):
    try:
        return library.playable_list(bid)
    except FileNotFoundError as e:
        return _err(str(e), 404)


@app.post("/api/book/{bid}/scope_stats")
async def api_scope_stats(bid: str, request: Request):
    body = await request.json() if await request.body() else {}
    chapters = body.get("chapters")
    if chapters is not None and not isinstance(chapters, list):
        return _err("chapters 必须是数组或 null")
    try:
        return library.scope_stats(bid, chapters)
    except FileNotFoundError as e:
        return _err(str(e), 404)


@app.post("/api/book/{bid}/search/start")
async def api_book_search_start(bid: str, request: Request):
    """启动后台全书搜索（流式扫描 chapters.json，不阻塞其他请求），返回任务号供轮询。"""
    body = await request.json() if await request.body() else {}
    q = str(body.get("q") or "").strip()
    limit = body.get("limit", 200)
    try:
        return library.search_start(bid, q, limit)
    except FileNotFoundError as e:
        return _err(str(e), 404)


@app.get("/api/book/{bid}/search/status")
def api_book_search_status(bid: str, task: str = ""):
    return library.search_status(bid, task)


_search_cache: dict = {}


@app.get("/api/book/{bid}/search")
def api_book_search(bid: str, q: str = "", limit: int = 200):
    """本书内搜索：章节篇名 + 正文。返回匹配章节（index/title/chars/snippet）与命中总数。
    CHM 书库 2 万多篇、1.5 亿字整本扫一遍要 1~3 秒，结果按 (书号, 关键词) 缓存 2 分钟。"""
    if not library.get_meta(bid):
        return _err("找不到这本书（先打开书）", 404)
    q = q.strip()
    if not q:
        return {"q": q, "total": 0, "items": [], "truncated": False}
    try:
        limit = max(1, min(int(limit or 200), 500))
    except (TypeError, ValueError):
        limit = 200
    ck = (bid, q, limit)
    now = time.time()
    hit = _search_cache.get(ck)
    if hit and now - hit[0] < 120:
        return hit[1]
    chapters = library.load_chapters(bid)
    ql = q.lower()
    need_lower = any("a" <= ch <= "z" for ch in ql)   # 纯中文不必对每章正文做一次整段 lower 拷贝
    items: list[dict] = []
    total = 0
    for c in chapters:
        title = str(c.get("title") or "")
        text = str(c.get("text") or "")
        t_hit = (ql in title.lower()) if need_lower else (q in title)
        hay = text.lower() if need_lower else text
        pos = hay.find(ql)
        if not t_hit and pos < 0:
            continue
        total += 1
        if len(items) >= limit:
            continue
        if pos >= 0:
            a = max(0, pos - 36)
            b = min(len(text), pos + len(q) + 50)
            sn = re.sub(r"\s+", " ", text[a:b]).strip()
            if a > 0:
                sn = "…" + sn
            if b < len(text):
                sn += "…"
        else:
            sn = re.sub(r"\s+", " ", text[:90]).strip()
        items.append({"index": int(c["index"]), "title": title, "chars": len(text),
                      "hit": "title" if t_hit else "text", "snippet": sn})
    res = {"q": q, "total": total, "items": items, "truncated": total > len(items)}
    _search_cache[ck] = (now, res)
    if len(_search_cache) > 16:
        _search_cache.pop(next(iter(_search_cache)))
    return res


@app.get("/api/book/{bid}/progress")
def api_get_progress(bid: str):
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    return {"progress": library.load_progress(bid)}


@app.post("/api/book/{bid}/progress")
async def api_set_progress(bid: str, request: Request):
    """保存朗读断点：{chapter, line}（章节号 + 条目序号）。"""
    if not library.get_meta(bid):
        return _err("找不到这本书", 404)
    body = await request.json() if await request.body() else {}
    try:
        ch = int(body.get("chapter"))
        li = int(body.get("line", 0))
    except (TypeError, ValueError):
        return _err("chapter / line 必须是整数")
    if ch < 0 or li < 0:
        return _err("chapter / line 不能为负")
    if not library.chapter_lite(bid, ch):
        return _err(f"章节 {ch} 不存在", 404)
    return {"ok": True, "progress": library.save_progress(bid, ch, li)}


# ---------------- 阶段任务 ----------------
def _chapters_param(body: dict):
    chs = body.get("chapters")
    if chs in (None, "", "all"):
        return None
    try:
        return [int(x) for x in chs]
    except (TypeError, ValueError):
        raise ValueError("chapters 必须是章节号整数数组")


@app.post("/api/book/{bid}/script")
async def api_run_script(bid: str, request: Request):
    body = await request.json() if await request.body() else {}
    ok, msg = pipeline.runner.start("script", bid, {"chapters": _chapters_param(body), "force": bool(body.get("force"))})
    return {"ok": ok, "message": msg} if ok else _err(msg)


@app.post("/api/book/{bid}/tts")
async def api_run_tts(bid: str, request: Request):
    body = await request.json() if await request.body() else {}
    ok, msg = pipeline.runner.start("tts", bid, {"chapters": _chapters_param(body), "force": bool(body.get("force"))})
    return {"ok": ok, "message": msg} if ok else _err(msg)


@app.post("/api/book/{bid}/mux")
async def api_run_mux(bid: str, request: Request):
    body = await request.json() if await request.body() else {}
    fmts = body.get("formats") or ["m4b"]
    fmts = [str(x).lower() for x in fmts if str(x).lower() in ("m4b", "mp3")]
    if not fmts:
        return _err("至少选一种输出格式")
    ok, msg = pipeline.runner.start("mux", bid, {"formats": fmts, "chapters": _chapters_param(body)})
    return {"ok": ok, "message": msg} if ok else _err(msg)


@app.post("/api/book/{bid}/auto")
async def api_run_auto(bid: str, request: Request):
    body = await request.json() if await request.body() else {}
    fmts = body.get("formats") or ["m4b"]
    fmts = [str(x).lower() for x in fmts if str(x).lower() in ("m4b", "mp3")] or ["m4b"]
    ok, msg = pipeline.runner.start("auto", bid, {
        "chapters": _chapters_param(body),
        "force": bool(body.get("force_script")),
        "force_tts": bool(body.get("force_tts")),
        "formats": fmts,
        "tts_model": (body.get("tts_model") or "").strip() or None,
    })
    return {"ok": ok, "message": msg} if ok else _err(msg)


@app.post("/api/job/pause")
def api_pause():
    return {"ok": pipeline.runner.pause()}


@app.post("/api/job/resume")
def api_resume():
    return {"ok": pipeline.runner.resume()}


@app.post("/api/job/stop")
def api_stop():
    return {"ok": pipeline.runner.stop()}


@app.post("/api/system/restart")
def api_restart_backend():
    """重启当前网页后端进程；前端收到响应后自动刷新页面。"""
    if (pipeline.runner.snapshot() or {}).get("status") == "running":
        return _err("有任务在运行，等任务结束后再重启后端")
    project_dir = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["NO_BROWSER"] = "1"
    subprocess.Popen(
        [sys.executable, "-m", "app.server"],
        cwd=str(project_dir),
        env=env,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0),
        close_fds=True,
    )
    logger.info("收到后端重启请求 | 正在启动新进程并退出当前进程")
    threading.Timer(0.6, os._exit, args=(0,)).start()
    return {"ok": True, "message": "后端正在重启，页面将自动刷新"}


# ---------------- 日志 / 输出 ----------------
@app.get("/api/logs")
def api_logs(lines: int = 300, level: str = "all"):
    return {"text": tail_logs(lines, level), "dir": str(config.LOGS_DIR)}


@app.get("/api/logs/source")
def api_logs_source(src: str = "app", lines: int = 200):
    lines = max(10, min(lines, 2000))
    if src == "app":
        return {"text": tail_logs(lines, "all"), "path": str(config.LOGS_DIR)}
    if src in modelctl.BOTH:
        p = modelctl.BOTH[src].log_path()
        try:
            all_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            # 最新在最上面；模型/语音引擎的英文日志在展示层译成中文（日志文件本身保留原文）
            t = "\n".join(translate_line(ln) for ln in reversed(all_lines[-lines:]))
        except Exception:
            t = "（还没有日志）"
        return {"text": t or "（还没有日志）", "path": str(p), "zh": True}
    return _err("未知日志源（app / llm / tts）")


@app.get("/api/book/{bid}/output/{fmt}")
def api_output(bid: str, fmt: str):
    if fmt not in ("m4b", "mp3"):
        return _err("unsupported", 400)
    f = next((p for p in library.output_paths(bid, fmt) if p.exists()), None)
    if f is None:
        return _err("文件不存在", 404)
    media = "audio/mp4" if fmt == "m4b" else "audio/mpeg"
    return FileResponse(f, media_type=media, filename=f.name)


if __name__ == "__main__":
    import webbrowser

    import uvicorn

    if os.environ.get("NO_BROWSER") != "1":
        if ui_recently_alive():
            # 旧网页还开着（重启服务加载新代码 / 重新执行启动脚本）：旧页面会自己重连，不再弹新浏览器标签
            logger.info("检测到旧网页仍在运行：本次启动不新开浏览器，旧页面自动重连")
        else:
            threading.Timer(1.5, lambda: webbrowser.open(f"http://{config.WEB_HOST}:{config.WEB_PORT}")).start()
    _start_page_watchdog()
    logger.info(f"Web 服务启动 | http://{config.WEB_HOST}:{config.WEB_PORT} | 日志 {config.LOGS_DIR}")
    uvicorn.run(app, host=config.WEB_HOST, port=config.WEB_PORT, log_level="info")