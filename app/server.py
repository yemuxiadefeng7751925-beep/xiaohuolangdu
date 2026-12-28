"""本地小说朗读 Web 服务（单音色情感版）：python -m app.server → http://127.0.0.1:8503"""
import logging
import os
import shutil
import sys
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from . import annotate, config, library, modelctl, pipeline, synth
from .jsonrepair import normalize_entries
from .logging_setup import setup as setup_logging, tail_logs
from .tts import get_adapter

# pythonw（无控制台）启动时 sys.stdout / sys.stderr 是 None：重定向到日志文件，行为与有控制台一致
if sys.stdout is None or sys.stderr is None:
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None:
        sys.stdout = open(config.LOGS_DIR / "web.out.log", "a", encoding="utf-8", buffering=1, errors="replace")
    if sys.stderr is None:
        sys.stderr = open(config.LOGS_DIR / "web.err.log", "a", encoding="utf-8", buffering=1, errors="replace")

setup_logging()
logger = logging.getLogger("nr.web")
library.start_background_scan()

app = FastAPI(title="小说朗读")
STATIC_DIR = Path(__file__).resolve().parent / "static"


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
PAGE_GONE_GRACE = float(os.environ.get("PAGE_GONE_GRACE", "12"))
PAGE_HIDDEN_GRACE = float(os.environ.get("PAGE_HIDDEN_GRACE", "600"))
PAGE_LEFT_GRACE = float(os.environ.get("PAGE_LEFT_GRACE", "4"))
_tabs: dict[str, dict] = {}
_tabs_lock = threading.Lock()
_watchdog = {"done": True}


def _tab_ping(pid: str, visible: bool) -> None:
    with _tabs_lock:
        _tabs[pid] = {"at": time.time(), "visible": visible, "left_at": 0.0}
    _watchdog["done"] = False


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
    return await call_next(request)


@app.post("/api/pagehide")
def api_pagehide():
    return {"ok": True}


def _stop_everything_by_page_gone():
    runner = pipeline.runner
    j = runner.job
    if j and j.status == "running":
        runner.stop()
        deadline = time.time() + 8
        while time.time() < deadline and j.status == "running":
            time.sleep(0.3)
    for name in ("llm", "tts"):
        svc = modelctl.BOTH[name]
        try:
            if svc.status()["state"] != "stopped":
                ok, msg = svc.stop()
                logger.info(f"看门狗停止服务 | {name} | {msg}")
        except Exception:
            logger.exception(f"看门狗停止服务失败 | {name}")
    logger.info("网页已关闭且无新请求：任务与模型服务已全部停止")


def _start_page_watchdog():
    def loop():
        while True:
            time.sleep(1.0)
            if _watchdog["done"]:
                continue
            try:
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
            if modelctl._port_pid(modelctl.TTS_PORT):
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
        "disk": _disk(), "tts_model": modelctl.tts_service.cur_model, "llm_model_path": config.LLM_MODEL_PATH,
    }


# ---------------- 模型服务（网页启停 35B / TTS）----------------
@app.get("/api/services")
def api_services():
    return {"llm": modelctl.llm_service.status(), "tts": modelctl.tts_service.status(),
            "gpu": pipeline.gpu_memory(), "disk": _disk()}


@app.post("/api/service/{name}/start")
async def api_service_start(name: str, request: Request):
    if name not in modelctl.BOTH:
        return _err("未知服务（llm / tts）")
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        return _err("有任务在运行，模型服务由任务自动切换，等它结束再手动操作")
    body = await request.json() if await request.body() else {}
    svc = modelctl.BOTH[name]
    modelctl.stop_other(name)  # 8G 显存互斥：先停另一个，再起这个
    ok, msg = svc.start((body.get("model") or "").strip() or None)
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
def api_books(q: str = "", offset: int = 0, limit: int = 60, refresh: bool = False):
    if refresh:
        library.scan_library(force=True)
    return library.search(q.strip(), max(0, offset), max(1, min(limit, 200)))


@app.post("/api/books/open")
async def api_books_open(request: Request):
    body = await request.json()
    path = (body.get("path") or "").strip().strip('"')
    if not path:
        return _err("请填写书的完整路径（TXT 或 EPUB）")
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
        return _err("只支持 TXT / EPUB 文件")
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
    if wd.exists():
        shutil.rmtree(wd, ignore_errors=True)
    if outputs:
        for ext in ("m4b", "mp3"):
            for f in library.output_paths(bid, ext):
                if f.exists():
                    f.unlink()
    return {"ok": True}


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
    if new != old:
        wd = library.work_dir(bid)
        for c in library.load_chapters(bid):
            if synth.load_marker(wd, int(c["index"])):
                synth.invalidate_chapter(wd, int(c["index"]))
        logger.info(f"换音色 | {bid} | {old} -> {new}")
    return {"ok": True, "voice": new}


@app.get("/api/book/{bid}/chapter/{idx}")
def api_chapter(bid: str, idx: int):
    wd = library.work_dir(bid)
    chapters = library.load_chapters(bid)
    ch = next((c for c in chapters if int(c["index"]) == idx), None)
    if not ch:
        return _err("章节不存在", 404)
    doc = annotate.load_script(wd, idx)
    return {"index": idx, "title": ch["title"], "chars": len(ch["text"]), "text_head": ch["text"][:600],
            "script": doc}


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
    new_lines = normalize_entries(lines)
    old["lines"] = new_lines
    old["edited"] = True
    annotate.atomic_write_json(annotate.script_path(wd, idx), old)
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
    if j and j.status == "running":
        return _err("有任务正在运行，等它结束或先停止任务再朗读", 409)
    wd = library.work_dir(bid)
    doc = annotate.load_script(wd, idx)
    if not doc:
        return _err("本章还没有情绪稿：先点【只标注情绪】或【批量生成有声书】", 409)
    lines = doc.get("lines") or []
    if li < 0 or li >= len(lines):
        return _err(f"条目超出范围（0~{len(lines) - 1}）", 404)
    adapter = get_adapter()
    voice = library.book_voice(bid)
    with _live_lock:
        ok, h = adapter.health()
        if not ok:
            ok2, msg, _ = modelctl.ensure_tts(None)
            if not ok2:
                logger.error(f"直接朗读：语音服务启动失败 | {msg}")
                return _err(f"语音服务启动失败：{msg}", 500)
        try:
            path = synth.synth_line(wd, idx, li, lines[li], voice, adapter)
        except Exception as e:
            logger.exception(f"直接朗读：逐条合成失败 | 第{idx}章 第{li}条")
            return _err(f"合成失败：{type(e).__name__}: {e}", 500)
    return FileResponse(path, media_type="audio/wav", filename=path.name,
                        headers={"Cache-Control": "no-store"})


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
    if not any(int(c["index"]) == ch for c in library.load_chapters(bid)):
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
            t = "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
        except Exception:
            t = "（还没有日志）"
        return {"text": t or "（还没有日志）", "path": str(p)}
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
        threading.Timer(1.5, lambda: webbrowser.open(f"http://{config.WEB_HOST}:{config.WEB_PORT}")).start()
    _start_page_watchdog()
    logger.info(f"Web 服务启动 | http://{config.WEB_HOST}:{config.WEB_PORT} | 日志 {config.LOGS_DIR}")
    uvicorn.run(app, host=config.WEB_HOST, port=config.WEB_PORT, log_level="info")