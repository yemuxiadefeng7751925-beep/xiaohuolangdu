"""书库扫描 + 每本书的工作目录（解析结果 / 情绪稿 / 合成 / 输出）管理。"""
import hashlib
import json
import logging
import os
import re
import threading
import time
from pathlib import Path

from . import config
from .annotate import load_script
from .parsers import SUPPORTED, parse_book
from .segmenter import build_blocks
from .synth import load_marker

log = logging.getLogger("nr.library")

_blocks_cache: dict = {"key": None, "map": {}}
_scan_cache: dict = {"at": 0.0, "items": []}
_scan_lock = threading.Lock()
_bg_started = False


def _blocks_map(bid: str, chapters: list[dict]) -> dict[int, int]:
    p = work_dir(bid) / "chapters.json"
    try:
        key = (bid, p.stat().st_mtime)
    except OSError:
        key = (bid, 0)
    if _blocks_cache["key"] != key:
        _blocks_cache["map"] = {int(c["index"]): len(build_blocks(c["text"])) for c in chapters}
        _blocks_cache["key"] = key
    return _blocks_cache["map"]


def sanitize_name(stem: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\s]+', "_", stem).strip("._")
    return s[:24] or "book"


def book_id_for(path: str | Path) -> str:
    p = Path(path)
    h = hashlib.sha1(str(p).lower().encode("utf-8")).hexdigest()[:8]
    return f"{sanitize_name(p.stem)}_{h}"


def is_safe_bid(bid: str) -> bool:
    """书号只允许是 WORK_DIR 下的一级子目录名：挡住 ..、斜杠、盘符等路径穿越。"""
    if not bid or not isinstance(bid, str):
        return False
    if any(ch in bid for ch in '/\\:\x00\r\n') or ".." in bid or bid in (".", ".."):
        return False
    try:
        return (config.WORK_DIR / bid).resolve().parent == config.WORK_DIR.resolve()
    except OSError:
        return False


def work_dir(bid: str) -> Path:
    if not is_safe_bid(bid):
        raise ValueError(f"非法书号: {bid!r}")
    return config.WORK_DIR / bid


def _do_scan() -> list[dict]:
    """os.scandir 递归（比 rglob+resolve 快一个数量级）。"""
    items: list[dict] = []
    seen: set[str] = set()
    roots = [*config.LIBRARY_DIRS, config.BOOKS_DIR]
    for root in roots:
        root = str(root)
        if not os.path.isdir(root):
            continue
        stack = [root]
        while stack:
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.is_dir():
                                stack.append(e.path)
                            elif e.is_file() and os.path.splitext(e.name)[1].lower() in SUPPORTED:
                                rp = os.path.abspath(e.path)
                                if rp in seen:
                                    continue
                                seen.add(rp)
                                st = e.stat()
                                stem, ext = os.path.splitext(e.name)
                                items.append({"id": book_id_for(rp), "name": stem, "file": e.name, "path": rp,
                                              "ext": ext.lower(), "size": st.st_size, "mtime": st.st_mtime})
                        except OSError:
                            continue
            except OSError:
                continue
    items.sort(key=lambda x: x["name"])
    return items


def _bg_scan_loop():
    while True:
        try:
            items = _do_scan()
            _scan_cache.update(at=time.time(), items=items)
        except Exception:
            log.exception("后台扫描书库失败")
        time.sleep(600)


def start_background_scan() -> None:
    global _bg_started
    with _scan_lock:
        if _bg_started:
            return
        _bg_started = True
    threading.Thread(target=_bg_scan_loop, daemon=True, name="library-scan").start()


def scan_library(force: bool = False, ttl: float = 30.0) -> list[dict]:
    if _scan_cache["items"] and not force:
        return _scan_cache["items"]
    with _scan_lock:
        if _scan_cache["items"] and not force:
            return _scan_cache["items"]
        items = _do_scan()
        _scan_cache.update(at=time.time(), items=items)
        return items


def library_count() -> int:
    return len(_scan_cache["items"])


def find_by_id(bid: str) -> dict | None:
    for it in scan_library():
        if it["id"] == bid:
            return it
    return None


def search(q: str = "", offset: int = 0, limit: int = 60) -> dict:
    items = scan_library()
    if q:
        ql = q.lower()
        items = [it for it in items if ql in it["name"].lower() or ql in it["path"].lower()]
    total = len(items)
    page = items[offset:offset + limit]
    out = []
    for it in page:
        d = {**it, "has_work": (work_dir(it["id"]) / "meta.json").exists()}
        out.append(d)
    return {"total": total, "items": out}


def get_meta(bid: str) -> dict | None:
    p = work_dir(bid) / "meta.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_chapters(bid: str) -> list[dict]:
    p = work_dir(bid) / "chapters.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------- 朗读音色（每本书一个，默认 config.VOICE_DEFAULT） ----------------
def book_voice(bid: str) -> str:
    p = work_dir(bid) / "voice.json"
    if p.exists():
        try:
            v = json.loads(p.read_text(encoding="utf-8")).get("voice")
            if v in config.QWEN3_SPEAKERS:
                return v
        except Exception:
            pass
    return config.VOICE_DEFAULT if config.VOICE_DEFAULT in config.QWEN3_SPEAKERS else "Serena"


def save_book_voice(bid: str, voice: str) -> str:
    if voice not in config.QWEN3_SPEAKERS:
        raise ValueError(f"音色不在可用列表里: {voice}")
    wd = work_dir(bid)
    wd.mkdir(parents=True, exist_ok=True)
    tmp = wd / "voice.json.tmp"
    tmp.write_text(json.dumps({"voice": voice}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, wd / "voice.json")
    return voice


def prepare_book(path: str | Path) -> dict:
    """解析书并落盘 chapters.json / meta.json；已解析过则直接返回元数据。"""
    p = Path(path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"文件不存在: {p}")
    if p.suffix.lower() not in SUPPORTED:
        raise ValueError(f"只支持 TXT / EPUB，收到: {p.suffix}")
    bid = book_id_for(p)
    wd = work_dir(bid)
    wd.mkdir(parents=True, exist_ok=True)
    meta = get_meta(bid)
    if meta and (wd / "chapters.json").exists():
        return meta
    parsed = parse_book(p)
    chapters = parsed["chapters"]
    if not chapters:
        raise ValueError("没有解析出任何正文")
    (wd / "chapters.json").write_text(json.dumps(chapters, ensure_ascii=False), encoding="utf-8")
    total_chars = sum(len(c["text"]) for c in chapters)
    meta = {
        "id": bid, "title": parsed["title"], "source": str(p), "ext": parsed["ext"],
        "size": p.stat().st_size, "mtime": p.stat().st_mtime,
        "chapter_count": len(chapters), "chars": total_chars, "created": time.time(),
    }
    (wd / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    if not any(x["id"] == bid for x in _scan_cache["items"]):
        _scan_cache["items"].append({"id": bid, "name": p.stem, "file": p.name, "path": str(p),
                                     "ext": p.suffix.lower(), "size": p.stat().st_size, "mtime": p.stat().st_mtime})
    log.info(f"书籍已解析 | {bid} | {meta['chapter_count']} 章 | {total_chars} 字 | 来源 {p}")
    return meta


def safe_title(title: str) -> str:
    """书名转成 Windows 可用文件名：去掉路径非法字符，压空白，最多 60 字。"""
    t = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", title or "")
    t = re.sub(r"\s+", " ", t).strip(" .")
    return t[:60].strip(" .")


def chapter_scope(chapters: list[dict] | None) -> str:
    """章节范围短文字：单章=章名；连续多章=「首章-末章」；不连续=「章名、章名…」；太长=「首章等N章」。"""
    if not chapters:
        return ""
    chs = sorted(chapters, key=lambda c: int(c.get("index") or 0))
    names = [safe_title(str(c.get("title") or f"第{c.get('index')}章"))[:24] for c in chs]
    names = [n for n in names if n] or ["未命名章节"]
    if len(chs) == 1:
        s = names[0]
    else:
        idx = [int(c.get("index") or 0) for c in chs]
        contiguous = all(b - a == 1 for a, b in zip(idx, idx[1:]))
        s = f"{names[0]}-{names[-1]}" if contiguous else "、".join(names)
    if len(s) > 40:
        s = f"{names[0]}等{len(chs)}章"
    return s


def output_file(bid: str, ext: str, title: str | None = None, chapters: list[dict] | None = None) -> Path:
    """成品音频路径：out/<书名>_<章节范围>.<ext>。"""
    ext = ext.lower().lstrip(".")
    if title is None:
        meta = get_meta(bid) or {}
        title = meta.get("title") or ""
    t = safe_title(title)
    base = t
    if t:
        clash = False
        try:
            for d in config.WORK_DIR.iterdir():
                if d.is_dir() and d.name != bid:
                    m = get_meta(d.name) or {}
                    if safe_title(m.get("title") or "") == t:
                        clash = True
                        break
        except OSError:
            pass
        if clash:
            base = ""
    if not base:
        base = bid
    scope = safe_title(chapter_scope(chapters))
    stem = f"{base}_{scope}" if scope else base
    return config.OUT_DIR / f"{stem[:110]}.{ext}"


def _out_index(bid: str) -> dict:
    """mux 封装时写的成品索引 work/<bid>/outputs.json：{格式: 文件名}，记录本次成品带的是哪段章节名。"""
    try:
        d = json.loads((work_dir(bid) / "outputs.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_out_index(bid: str, fmt: str, filename: str) -> None:
    d = _out_index(bid)
    d[fmt] = filename
    try:
        work_dir(bid).mkdir(parents=True, exist_ok=True)
        (work_dir(bid) / "outputs.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        log.warning(f"写成品索引失败 | {bid} | {filename}")


def output_paths(bid: str, ext: str) -> list[Path]:
    """某格式成品的候选路径（按优先级，可能含不存在的）：outputs.json 记录的 → 书名_章范围 → 书号。"""
    ext = ext.lower().lstrip(".")
    cands: list[Path] = []
    nm = _out_index(bid).get(ext)
    if nm:
        nm = str(nm)
        if nm and Path(nm).name == nm and (config.OUT_DIR / nm).resolve().parent == config.OUT_DIR.resolve():
            cands.append(config.OUT_DIR / nm)
    cands.append(output_file(bid, ext))
    cands.append(config.OUT_DIR / f"{bid}.{ext}")
    out: list[Path] = []
    for p in cands:
        if p not in out:
            out.append(p)
    return out


def outputs_for(bid: str) -> list[dict]:
    res = []
    for ext in ("m4b", "mp3"):
        f = next((p for p in output_paths(bid, ext) if p.exists()), None)
        if f is not None:
            res.append({"format": ext, "file": f.name, "bytes": f.stat().st_size, "mtime": f.stat().st_mtime,
                        "url": f"/api/book/{bid}/output/{ext}"})
    return res


def load_progress(bid: str) -> dict | None:
    """网页“直接朗读”的断点：work/<bid>/progress.json = {chapter, line, ts}。"""
    p = work_dir(bid) / "progress.json"
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("chapter"), int) and isinstance(d.get("line"), int):
            return {"chapter": d["chapter"], "line": max(0, d["line"]), "ts": d.get("ts", 0)}
    except Exception:
        pass
    return None


def save_progress(bid: str, chapter: int, line: int) -> dict:
    """原子写朗读断点（先写临时文件再替换，避免半截 JSON）。"""
    wd = work_dir(bid)
    wd.mkdir(parents=True, exist_ok=True)
    d = {"chapter": int(chapter), "line": max(0, int(line)), "ts": time.time()}
    p = wd / "progress.json"
    tmp = p.with_name("progress.json.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)
    return d


def book_detail(bid: str) -> dict:
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    wd = work_dir(bid)
    chapters = load_chapters(bid)
    bmap = _blocks_map(bid, chapters)
    ch_list = []
    script_done = synth_done = 0
    total_dur = 0.0
    total_lines = 0
    total_chars = 0
    script_chars = synth_chars = 0
    # 经验速度：标注 ≈ 11 字/秒（1509 字 134 秒）；语音 ≈ 11 字/秒（2.5x 实时）
    for c in chapters:
        idx = int(c["index"])
        doc = load_script(wd, idx)
        mk = load_marker(wd, idx)
        n_lines = len(doc["lines"]) if doc else 0
        dur = float(mk["duration_s"]) if mk else 0.0
        n_chars = len(c["text"])
        total_chars += n_chars
        script_chars += n_chars if doc else 0
        synth_chars += n_chars if mk else 0
        ch_list.append({
            "index": idx, "title": c["title"], "chars": n_chars,
            "blocks": bmap.get(idx, 1),
            "est_script_s": round(n_chars / 11),
            "est_audio_s": round(n_chars / 4.5),
            "est_tts_s": round(n_chars / 11),
            "script": bool(doc), "lines": n_lines, "fallback_blocks": (doc or {}).get("fallback_blocks", 0),
            "synth": bool(mk), "duration_s": round(dur, 1),
        })
        script_done += int(bool(doc))
        synth_done += int(bool(mk))
        total_lines += n_lines
        total_dur += dur
    return {
        "meta": meta, "chapters": ch_list,
        "summary": {"chapters": len(chapters), "script_done": script_done, "synth_done": synth_done,
                    "lines": total_lines, "duration_s": round(total_dur, 1),
                    "chars": total_chars, "script_chars": script_chars, "synth_chars": synth_chars,
                    "est_script_s": round((total_chars - script_chars) / 11),
                    "est_tts_s": round((script_chars - synth_chars) / 11)},
        "voice": book_voice(bid),
        "progress": load_progress(bid),
        "outputs": outputs_for(bid),
    }