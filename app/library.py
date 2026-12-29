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
from .parsers import SUPPORTED, PARSER_VER, parse_book
from .segmenter import build_blocks
from .synth import chapter_lines_status, chapter_wav_path, load_marker
from .tts import get_adapter

log = logging.getLogger("nr.library")

_blocks_cache: dict = {"key": None, "map": {}}
_scan_cache: dict = {"at": 0.0, "items": []}
_scan_lock = threading.Lock()
_bg_started = False
_lite_cache: dict = {"key": None, "data": [], "idx": {}}
_src_cache: dict = {"key": None, "map": {}}


_TITLE_MARK = re.compile(r"第(?:\s*[0-9０-９零一二三四五六七八九十百千万两叁贰壹肆伍陆柒捌玖拾佰仟])+\s*[章回节卷集部篇话]")
_TITLE_HEAD = re.compile(r"(?:楔子|序章|序幕|引子|尾声|终章|番外[零一二三四五六七八九十0-9]*|后记|前言)")
_TITLE_CONT = re.compile(r"^[\s·:：\-—_]*(?:[（(]\s*[0-9０-９零一二三四五六七八九十百千万两叁贰壹肆伍陆柒捌玖拾佰仟]+\s*[）)]|[0-9０-９零一二三四五六七八九十百千万两叁贰壹肆伍陆柒捌玖拾佰仟]+\s*[、.．:：]|续|中|下|完|终|结局)")
_TITLE_TRIM = " 　·:：-_—,，、\"“”'‘’()（）《》[]【】"


def _title_prefix(title: str):
    """返回 (书名前缀, 是否带章节标记)。标题像「书名 第X章/楔子」时前缀是书名；「第一章」这类无书名时前缀为 ""。"""
    t = (title or "").strip()
    m = _TITLE_MARK.search(t) or _TITLE_HEAD.search(t)
    if not m:
        return None, False
    pref = t[:m.start()].strip(_TITLE_TRIM)
    if len(pref) > 20:
        return None, False
    return pref.replace("/", "／"), True


def _ranges_of(indices: list[int]) -> list[list[int]]:
    """把排好序的章节号压缩成连续区间 [[a,b], ...]，前端按区间切章节，避免存几千个下标。"""
    out: list[list[int]] = []
    for i in sorted(indices):
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


def _uniq_name(taken: set, name: str) -> str:
    if name not in taken:
        taken.add(name)
        return name
    k = 2
    while f"{name}（{k}）" in taken:
        k += 1
    out = f"{name}（{k}）"
    taken.add(out)
    return out


def _leaf(name: str, path: str, idxs: list[int]) -> dict:
    return {"name": name, "path": path, "count": len(idxs), "ranges": _ranges_of(idxs), "children": []}


def _group_leaf_folder(name: str, path: str, idxs: list[int], title_of) -> dict:
    """一个文件夹内再按小说名分组：同一部小说的多章收进一个子目录，无章节标记的散篇收进「散篇」。
    整目录只有一部无前缀长卷（如《兽血沸腾》目录里全是「第X章」）时不再套一层，目录本身就是那部书。"""
    pref_counts: dict[str, int] = {}
    parsed = []
    for i in idxs:
        t = (title_of(i) or "").strip()
        pref, marked = _title_prefix(t)
        parsed.append((i, t, pref, marked))
        if pref:
            pref_counts[pref] = pref_counts.get(pref, 0) + 1
    novels: dict[str, list[int]] = {p: [] for p, n in pref_counts.items() if n >= 2}
    names = sorted(novels.keys(), key=len, reverse=True)
    series: list[int] = []
    standalone: list[int] = []
    for i, t, pref, marked in parsed:
        if pref and pref in novels:
            novels[pref].append(i)
            continue
        hit = None
        if names:
            for nm in names:
                if t.startswith(nm) and _TITLE_CONT.match(t[len(nm):]):
                    hit = nm
                    break
        if hit:
            novels[hit].append(i)
        elif marked and pref == "":
            series.append(i)
        else:
            standalone.append(i)
    if not novels:
        # 整目录本来就一部书（或全散篇）：不拆，目录直接当叶子
        return _leaf(name, path, list(idxs))
    out = {"name": name, "path": path, "count": len(idxs), "ranges": [], "children": []}
    taken: set[str] = set()
    for nm, arr in novels.items():
        if not arr:
            continue
        child_name = _uniq_name(taken, nm)
        cpath = f"{path}/{child_name}"
        out["children"].append(_leaf(child_name, cpath, arr))
    if len(series) >= 2:
        child_name = _uniq_name(taken, "卷章合集")
        out["children"].append(_leaf(child_name, f"{path}/{child_name}", series))
    else:
        standalone.extend(series)
    standalone.sort()
    if standalone:
        child_name = _uniq_name(taken, "散篇")
        out["children"].append(_leaf(child_name, f"{path}/{child_name}", standalone))
    return out


def build_tree(chapters: list[dict]) -> dict | None:
    """按 cat 的文件夹层级建目录树，并在每个文件夹内按标题前缀把同一部小说的章节收进独立子目录。
    节点：{name, path, count, ranges, children}；ranges 是该节点自己的章节号连续区间，children 是子目录（小说/子文件夹/散篇）。"""
    if not any(c.get("cat") for c in chapters):
        return None
    title_map = {}
    folders: dict[str, dict] = {"": {"name": "全部", "path": "", "children": [], "idx": []}}
    for c in chapters:
        idx = int(c["index"])
        title_map[idx] = c.get("title") or ""
        cat = (c.get("cat") or "未分类").strip("/")
        cur_path = ""
        for part in [x for x in cat.split("/") if x]:
            cur_path = f"{cur_path}/{part}" if cur_path else part
            nxt = folders.get(cur_path)
            if nxt is None:
                part_clean = part.replace("/", "／")
                nxt = {"name": part_clean, "path": cur_path, "children": [], "idx": []}
                folders[cur_path] = nxt
                folders["" if "/" not in cur_path else cur_path.rsplit("/", 1)[0]]["children"].append(nxt)
            cur_path = nxt["path"]
        folders[cur_path]["idx"].append(idx)

    def build(path: str) -> dict:
        f = folders[path]
        if f["children"]:
            kids = [build(c["path"]) for c in f["children"]]
            own = sorted(f["idx"])
            if own:
                # 父目录自身也有篇目：单独挂一个「散篇」叶子，前端所有非叶子节点都只展示子目录
                taken = {c["name"] for c in kids}
                nm = _uniq_name(taken, "散篇")
                kids.append(_leaf(nm, f"{path}/{nm}" if path else nm, own))
            total = sum(c["count"] for c in kids)
            return {"name": f["name"], "path": path, "count": total, "ranges": [], "children": kids}
        return _group_leaf_folder(f["name"], path, sorted(f["idx"]), lambda i: title_map.get(i, ""))

    root_node = build("")
    if not root_node["children"]:
        return None
    return root_node


def chapters_lite(bid: str) -> list[dict]:
    """章节轻量元数据（index/title/chars，不含正文），按 chapters.json 的 mtime+size 缓存：
    打开大书（色库全书 23248 章、421MB）不用每次重读整份 JSON，点开书秒回。"""
    p = work_dir(bid) / "chapters.json"
    try:
        st = p.stat()
        key = (bid, st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    if _lite_cache["key"] == key:
        return _lite_cache["data"]
    data = [{"index": int(c["index"]), "title": c.get("title") or f"第{c['index']}章", "chars": len(c.get("text") or "")}
            for c in load_chapters(bid)]
    _lite_cache["key"] = key
    _lite_cache["data"] = data
    _lite_cache["idx"] = {e["index"]: e for e in data}
    return data


def chapter_lite(bid: str, idx: int) -> dict | None:
    chapters_lite(bid)
    return _lite_cache["idx"].get(int(idx)) if _lite_cache["key"] and _lite_cache["key"][0] == bid else None


def chapter_source(bid: str, idx: int) -> str | None:
    """CHM 解析时落的 chapter_src.json：章节号 → 解包后的 txt 页文件路径（读单章只读这一页）。"""
    p = work_dir(bid) / "chapter_src.json"
    try:
        key = (bid, p.stat().st_mtime_ns)
    except OSError:
        return None
    if _src_cache["key"] != key:
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            m = {}
        _src_cache["key"] = key
        _src_cache["map"] = m if isinstance(m, dict) else {}
    return _src_cache["map"].get(str(int(idx)))


def _indexed_files(d: Path) -> dict[int, str]:
    """目录里 ch<数字>.json 形式的文件 → {章号: 文件名}（一次 listdir，避免对 2 万章逐章 exists）。"""
    out: dict[int, str] = {}
    if not d.is_dir():
        return out
    try:
        for n in os.listdir(d):
            if n.startswith("ch") and n.endswith(".json") and not n.startswith("."):
                try:
                    out[int(n[2:-5])] = n
                except ValueError:
                    pass
    except OSError:
        pass
    return out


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
        root_dir = Path(root)
        root = str(root)
        if not os.path.isdir(root):
            continue
        is_upload_root = (root_dir.resolve() == config.BOOKS_DIR.resolve())
        stack = [(root, "上传" if is_upload_root else "")]
        while stack:
            d, cat = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.is_dir():
                                # 分类只取书库根目录下的一级文件夹（07.8禁书 / A / B ...）
                                stack.append((e.path, cat if (cat or is_upload_root) else e.name))
                            elif e.is_file() and os.path.splitext(e.name)[1].lower() in SUPPORTED:
                                rp = os.path.abspath(e.path)
                                if rp in seen:
                                    continue
                                seen.add(rp)
                                st = e.stat()
                                stem, ext = os.path.splitext(e.name)
                                items.append({"id": book_id_for(rp), "name": stem, "file": e.name, "path": rp,
                                              "ext": ext.lower(), "size": st.st_size, "mtime": st.st_mtime,
                                              "dir": cat or "未分类"})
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


_AUTHOR_RE = re.compile(r"(?:作\s*者|著)\s*[:：]?\s*([^\[\(（【《]+)")
_info_cache: dict[str, tuple[float, dict]] = {}
_INFO_TTL = 8.0


def display_title_author(stem: str, meta: dict | None = None) -> tuple[str, str]:
    """从文件名/元数据里拆出干净书名和作者：去掉《》、'作者：xxx'、[已完结] 之类后缀。"""
    raw = str(stem or "").strip()
    author = ""
    m = _AUTHOR_RE.search(raw)
    if m:
        author = m.group(1).strip(" -_—·")
        raw = raw[:m.start()]
    raw = re.sub(r"[\[\(（【][^\]\)）】]*[\]\)）】]", "", raw).strip(" -_—·")
    if raw.startswith("《") and "》" in raw:
        raw = raw[1:raw.index("》")]
    title = raw.strip("《》 -_—·") or str(stem or "")
    if meta and meta.get("title"):
        title = str(meta["title"]).strip() or title
    if meta and meta.get("author"):
        author = str(meta["author"]).strip() or author
    return title, author


def _quick_info(it: dict) -> dict:
    """书架上每本书的摘要：元数据/章节数/标注与合成进度/朗读断点。带 8 秒缓存，不读正文。"""
    bid = it["id"]
    now = time.time()
    hit = _info_cache.get(bid)
    if hit and now - hit[0] < _INFO_TTL:
        return hit[1]
    info = {"has_work": False, "chapter_count": 0, "chars": 0,
            "script_done": 0, "synth_done": 0, "progress": None}
    wd = config.WORK_DIR / bid
    if wd.is_dir():
        meta = None
        mp = wd / "meta.json"
        if mp.exists():
            try:
                meta = json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                meta = None
        if meta:
            info["has_work"] = True
            info["chapter_count"] = int(meta.get("chapter_count") or 0)
            info["chars"] = int(meta.get("chars") or 0)
        sd = wd / "script"
        if sd.is_dir():
            try:
                info["script_done"] = sum(1 for n in os.listdir(sd)
                                          if n.startswith("ch") and n.endswith(".json") and not n.startswith("."))
            except OSError:
                pass
        yd = wd / "synth"
        if yd.is_dir():
            try:
                info["synth_done"] = sum(1 for n in os.listdir(yd)
                                         if n.startswith("ch") and n.endswith(".json") and not n.startswith("."))
            except OSError:
                pass
        pr = load_progress(bid)
        if pr:
            info["progress"] = {"chapter": pr["chapter"], "line": pr["line"], "ts": pr.get("ts", 0)}
    _info_cache[bid] = (now, info)
    return info


def _invalidate_info(bid: str) -> None:
    _info_cache.pop(bid, None)


def search(q: str = "", offset: int = 0, limit: int = 60, category: str = "", sort: str = "name") -> dict:
    items = scan_library()
    cats: dict[str, int] = {}
    for it in items:
        c = it.get("dir") or "未分类"
        cats[c] = cats.get(c, 0) + 1
    filtered = items
    if q:
        ql = q.lower()
        filtered = [it for it in filtered
                    if ql in it["name"].lower() or ql in it["path"].lower()
                    or ql in display_title_author(it["name"])[0].lower()]
    if category:
        filtered = [it for it in filtered if (it.get("dir") or "未分类") == category]
    # 排序：name=按书名（默认）；mtime=最近修改；size=文件大小；progress=最近朗读；chars=字数
    if sort in ("mtime", "size"):
        key = "mtime" if sort == "mtime" else "size"
        filtered = sorted(filtered, key=lambda x: x.get(key) or 0, reverse=True)
    elif sort in ("progress", "chars"):
        def sk(x):
            inf = _quick_info(x)
            if sort == "progress":
                return (inf["progress"] or {}).get("ts", 0)
            return inf["chars"]
        filtered = sorted(filtered, key=sk, reverse=True)
    # 按书名排序时把“00卷”这种纯编号放前面没意义，保持自然名序
    total = len(filtered)
    page = filtered[offset:offset + limit]
    out = []
    for it in page:
        inf = _quick_info(it)
        title, author = display_title_author(it["name"])
        out.append({**it, **inf, "display_title": title, "author": author})
    cat_list = [{"name": k, "count": v} for k, v in sorted(cats.items(), key=lambda kv: (-kv[1], kv[0]))]
    return {"total": total, "items": out, "categories": cat_list}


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


def _has_scripts(wd: Path) -> bool:
    """工作目录里是否已有情绪稿：有就不动 chapters.json，避免旧脚本的条号对不上。"""
    sd = wd / "script"
    if not sd.is_dir():
        return False
    try:
        return any(n.startswith("ch") and n.endswith(".json") for n in os.listdir(sd))
    except OSError:
        return False


def prepare_book(path: str | Path) -> dict:
    """解析书并落盘 chapters.json / meta.json；已解析过则直接返回元数据。"""
    p = Path(path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"文件不存在: {p}")
    if p.suffix.lower() not in SUPPORTED:
        raise ValueError(f"只支持 TXT / EPUB / CHM，收到: {p.suffix}")
    bid = book_id_for(p)
    wd = work_dir(bid)
    wd.mkdir(parents=True, exist_ok=True)
    meta = get_meta(bid)
    if meta and (wd / "chapters.json").exists():
        # 旧版解析器生成的章节未清推广链接：还没标注过的书自动重解析一次；已标注的保持原样不动
        need_migrate = int(meta.get("parser_ver") or 0) < PARSER_VER and not _has_scripts(wd)
        if not need_migrate:
            return meta
        log.info(f"旧版章节自动重解析（清理推广行） | {bid}")
    parsed = parse_book(p)
    chapters = parsed["chapters"]
    if not chapters:
        raise ValueError("没有解析出任何正文")
    tree = build_tree(chapters)
    src_map: dict[str, str] = {}
    for c in chapters:
        src = c.pop("src", None)
        if src:
            src_map[str(int(c["index"]))] = str(src)
        c.pop("cat", None)      # 分类层级只在 meta.tree 里存一份，chapters.json 不重复
    (wd / "chapters.json").write_text(json.dumps(chapters, ensure_ascii=False), encoding="utf-8")
    if src_map:
        (wd / "chapter_src.json").write_text(json.dumps(src_map, ensure_ascii=False), encoding="utf-8")
    else:
        (wd / "chapter_src.json").unlink(missing_ok=True)
    total_chars = sum(len(c["text"]) for c in chapters)
    old_meta = meta or {}
    meta = {
        "id": bid, "title": parsed["title"], "source": str(p), "ext": parsed["ext"],
        "size": p.stat().st_size, "mtime": p.stat().st_mtime,
        "chapter_count": len(chapters), "chars": total_chars,
        "parser_ver": PARSER_VER, "created": old_meta.get("created") or time.time(),
    }
    if tree:
        meta["tree"] = tree
    (wd / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    if not any(x["id"] == bid for x in _scan_cache["items"]):
        _scan_cache["items"].append({"id": bid, "name": p.stem, "file": p.name, "path": str(p),
                                     "ext": p.suffix.lower(), "size": p.stat().st_size, "mtime": p.stat().st_mtime,
                                     "dir": "上传" if p.parent == config.BOOKS_DIR.resolve() else "未分类"})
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


def _output_stem(bid: str, title: str | None = None, chapters: list[dict] | None = None) -> str:
    """成品文件名主干：<书名>_<章节范围>；重名书用书号，避免覆盖。"""
    if title is None:
        meta = get_meta(bid) or {}
        title = meta.get("title") or ""
    t = safe_title(title)
    base = t
    if t:
        clash = False
        try:
            for d in config.WORK_DIR.iterdir():
                if d.is_dir() and d.name != bid and d.name != "tmp" and is_safe_bid(d.name):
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
    return stem[:110]


def novel_out_dir(bid: str) -> Path:
    """每本小说在 out\\已合成语音\\ 下独占一个目录；同名书追加短书号避免写到一起。"""
    meta = get_meta(bid) or {}
    title = safe_title(meta.get("title") or "") or bid
    same: list[str] = []
    try:
        for d in config.WORK_DIR.iterdir():
            if d.is_dir() and d.name != "tmp" and is_safe_bid(d.name):
                m = get_meta(d.name) or {}
                if (safe_title(m.get("title") or "") or d.name) == title:
                    same.append(d.name)
    except OSError:
        pass
    if len(same) > 1 and bid in same:
        # 取书号末尾 4 位，保证同名书目录稳定且互不覆盖
        title = f"{title}_{bid.rsplit('_', 1)[-1][-4:]}"
    return config.SYNTH_OUT_DIR / title


def output_file(bid: str, ext: str, title: str | None = None, chapters: list[dict] | None = None) -> Path:
    """封装成品路径：out/<已合成语音>/<书名>/<书名>_<章节范围>.<ext>。"""
    ext = ext.lower().lstrip(".")
    return novel_out_dir(bid) / f"{_output_stem(bid, title, chapters)}.{ext}"


def legacy_output_file(bid: str, ext: str, title: str | None = None, chapters: list[dict] | None = None) -> Path:
    """旧版平铺成品路径：out/<书名>_<章节范围>.<ext>，仅用于兼容读取/迁移/清理。"""
    ext = ext.lower().lstrip(".")
    return config.OUT_DIR / f"{_output_stem(bid, title, chapters)}.{ext}"


def _out_index(bid: str) -> dict:
    """mux 封装时写的成品索引 work/<bid>/outputs.json：{格式: 相对 out 的路径或文件名}。"""
    try:
        d = json.loads((work_dir(bid) / "outputs.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_out_index(bid: str, fmt: str, filename: str | Path) -> None:
    d = _out_index(bid)
    p = Path(str(filename))
    try:
        rel = p.resolve().relative_to(config.OUT_DIR.resolve()).as_posix() if p.is_absolute() else p.as_posix()
    except Exception:
        rel = p.name
    d[fmt] = rel
    try:
        wd = work_dir(bid)
        wd.mkdir(parents=True, exist_ok=True)
        tmp = wd / "outputs.json.tmp"
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, wd / "outputs.json")
    except OSError:
        log.warning(f"写成品索引失败 | {bid} | {filename}")


def _indexed_output_path(bid: str, ext: str) -> Path | None:
    nm = str(_out_index(bid).get(ext) or "").replace("\\", "/")
    if not nm or nm.startswith("/") or ".." in Path(nm).parts or ":" in nm:
        return None
    p = (config.OUT_DIR / nm)
    try:
        p.resolve().relative_to(config.OUT_DIR.resolve())
        return p
    except Exception:
        return None


def output_paths(bid: str, ext: str) -> list[Path]:
    """某格式成品的候选路径（按优先级，可能含不存在的）：索引记录 → 新目录 → 旧版平铺路径 → 书号。"""
    ext = ext.lower().lstrip(".")
    cands: list[Path] = []
    nm = _indexed_output_path(bid, ext)
    if nm is not None:
        cands.append(nm)
    cands.extend([
        output_file(bid, ext),
        legacy_output_file(bid, ext),
        config.OUT_DIR / f"{bid}.{ext}",
    ])
    out: list[Path] = []
    for p in cands:
        if p not in out:
            out.append(p)
    return out


def organize_legacy_outputs(bid: str) -> list[str]:
    """把旧版平铺在 out/ 根目录的成品移到该书的独立目录（保留原文件名，不丢章节范围）。"""
    moved: list[str] = []
    for ext in ("m4b", "mp3"):
        old_cands: list[Path] = []
        idxp = _indexed_output_path(bid, ext)
        try:
            if idxp and idxp.exists() and idxp.resolve().parent == config.OUT_DIR.resolve():
                old_cands.append(idxp)
        except OSError:
            pass
        for p in (legacy_output_file(bid, ext), config.OUT_DIR / f"{bid}.{ext}"):
            if p.exists() and p.resolve().parent == config.OUT_DIR.resolve() and p not in old_cands:
                old_cands.append(p)
        if not old_cands:
            continue
        old = old_cands[0]
        target_dir = novel_out_dir(bid)
        newp = target_dir / old.name
        if newp.exists() and newp.resolve() != old.resolve():
            # 已有一份同名新成品，不再覆盖；旧文件留给 mux 清理候选处理
            continue
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            old.replace(newp)
            save_out_index(bid, ext, newp)
            moved.append(str(newp))
        except OSError as e:
            log.warning(f"成品迁移失败 | {bid} | {old} -> {newp} | {e}")
    return moved


def outputs_for(bid: str) -> list[dict]:
    res = []
    for ext in ("m4b", "mp3"):
        f = next((p for p in output_paths(bid, ext) if p.exists()), None)
        if f is not None:
            res.append({"format": ext, "file": f.name, "rel": f.relative_to(config.OUT_DIR).as_posix() if f.is_relative_to(config.OUT_DIR) else f.name,
                        "bytes": f.stat().st_size, "mtime": f.stat().st_mtime,
                        "url": f"/api/book/{bid}/output/{ext}"})
    return res


def _synth_entries(bid: str) -> list[tuple[int, dict, Path]]:
    """有效合成章节（标记 + 章节 wav 都存在），按章号排序。"""
    wd = work_dir(bid)
    files = _indexed_files(wd / "synth")
    out: list[tuple[int, dict, Path]] = []
    for idx in sorted(files):
        mk = load_marker(wd, idx)
        if mk:
            out.append((idx, mk, chapter_wav_path(wd, idx)))
    return out


def sync_synth_folder(bid: str) -> Path | None:
    """在 out\\已合成语音\\<书名>\\ 写播放列表（不复制大 WAV），并把旧成品迁进来。
    没有任何已合成章节/成品时返回 None；每本小说目录独立。"""
    organize_legacy_outputs(bid)
    entries = _synth_entries(bid)
    outputs = outputs_for(bid)
    if not entries and not outputs:
        return None
    d = novel_out_dir(bid)
    d.mkdir(parents=True, exist_ok=True)
    playlist = d / config.PLAYLIST_NAME
    if entries:
        lines = ["#EXTM3U"]
        for idx, mk, wav in entries:
            dur = int(round(float(mk.get("duration_s") or 0)))
            title = str(mk.get("title") or f"第{idx}章").replace("\n", " ").replace("\r", " ")
            lines.append(f"#EXTINF:{dur},{title}")
            # Windows 播放器（VLC/PotPlayer）可直接打开正斜杠绝对路径
            lines.append(wav.resolve().as_posix())
        tmp = playlist.with_name(playlist.name + ".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(tmp, playlist)
    else:
        playlist.unlink(missing_ok=True)
    return d


def synth_library() -> dict:
    """已合成语音目录：列出有完整合成章节或已封装成品的书；每本书一个独立目录。"""
    items = []
    try:
        dirs = sorted(config.WORK_DIR.iterdir(), key=lambda p: p.name)
    except OSError:
        dirs = []
    for d in dirs:
        if not d.is_dir() or d.name == "tmp" or not is_safe_bid(d.name):
            continue
        bid = d.name
        meta = get_meta(bid)
        if not meta:
            continue
        entries = _synth_entries(bid)
        outputs = outputs_for(bid)
        if not entries and not outputs:
            continue
        try:
            folder = sync_synth_folder(bid)
            outputs = outputs_for(bid)
        except Exception:
            log.exception(f"同步已合成目录失败 | {bid}")
            folder = novel_out_dir(bid)
        title, author = display_title_author(str(meta.get("title") or bid), meta)
        chs = [{"index": idx, "title": mk.get("title") or f"第{idx}章",
                "duration_s": round(float(mk.get("duration_s") or 0), 1)}
               for idx, mk, _ in entries]
        duration_s = round(sum(x["duration_s"] for x in chs), 1)
        last_ts = max([float(mk.get("ts") or 0) for _, mk, _ in entries] +
                      [float(o.get("mtime") or 0) for o in outputs] + [0.0])
        folder_rel = ""
        if folder:
            try:
                folder_rel = folder.relative_to(config.ROOT).as_posix()
            except Exception:
                folder_rel = str(folder)
        items.append({
            "id": bid, "title": title, "author": author,
            "chapter_count": int(meta.get("chapter_count") or 0), "chars": int(meta.get("chars") or 0),
            "synth_done": len(chs), "duration_s": duration_s, "last_ts": last_ts,
            "outputs": outputs, "folder": str(folder) if folder else "", "folder_rel": folder_rel,
            "playlist": config.PLAYLIST_NAME if chs else "",
            "chapters": chs[:300], "chapters_total": len(chs),
            "progress": load_progress(bid),
        })
    items.sort(key=lambda x: -x["last_ts"])
    return {"total": len(items), "items": items}


def cleanup_synth_folder(bid: str, remove_outputs: bool = False) -> None:
    """删除工作目录前清理已合成目录里的播放列表（可选清成品）；只删软件生成的文件和空目录。"""
    d = novel_out_dir(bid)
    if not d.is_dir():
        return
    (d / config.PLAYLIST_NAME).unlink(missing_ok=True)
    if remove_outputs:
        for ext in ("m4b", "mp3"):
            for p in output_paths(bid, ext):
                try:
                    p.resolve().relative_to(config.OUT_DIR.resolve())
                    if p.exists():
                        p.unlink(missing_ok=True)
                except Exception:
                    pass
    try:
        if not any(d.iterdir()):
            d.rmdir()
    except OSError:
        pass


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
    lite = chapters_lite(bid)
    # 小书照旧逐章算分块数；大书（CHM 2 万多篇、1.5 亿字）打开时不算分块，否则光算块就要十几秒
    bmap = _blocks_map(bid, load_chapters(bid)) if len(lite) <= 3000 else None
    script_files = _indexed_files(wd / "script")
    synth_files = _indexed_files(wd / "synth")
    ch_list = []
    script_done = synth_done = pending_join = 0
    total_dur = 0.0
    total_lines = 0
    total_chars = 0
    script_chars = synth_chars = 0
    voice = book_voice(bid)
    engine = get_adapter().name
    # 经验速度：标注 ≈ 11 字/秒（1509 字 134 秒）；语音 ≈ 11 字/秒（2.5x 实时）
    for e in lite:
        idx = int(e["index"])
        n_chars = int(e["chars"])
        doc = load_script(wd, idx) if idx in script_files else None
        mk = load_marker(wd, idx) if idx in synth_files else None
        n_lines = len(doc["lines"]) if doc else 0
        if mk:
            synth_state = "chapter"
            lines_ready, lines_total = n_lines, n_lines
            dur = float(mk["duration_s"])
            has_audio = True
        else:
            lines_ready, lines_total = chapter_lines_status(wd, idx, doc, voice, engine) if doc and n_lines else (0, 0)
            if lines_total and lines_ready == lines_total:
                synth_state = "lines"
                has_audio = True
            elif lines_ready:
                synth_state = "partial"
                has_audio = False
            else:
                synth_state = ""
                has_audio = False
            dur = 0.0
        total_chars += n_chars
        script_chars += n_chars if doc else 0
        synth_chars += n_chars if has_audio else 0
        ch_list.append({
            "index": idx, "title": e["title"], "chars": n_chars,
            "blocks": (bmap.get(idx, 1) if bmap is not None else 0),
            "est_script_s": round(n_chars / 11),
            "est_audio_s": round(n_chars / 4.5),
            "est_tts_s": round(n_chars / 11),
            "script": bool(doc), "lines": n_lines, "fallback_blocks": (doc or {}).get("fallback_blocks", 0),
            "synth": bool(has_audio), "synth_state": synth_state,
            "synth_lines_ready": lines_ready, "synth_lines_total": lines_total,
            "duration_s": round(dur, 1),
        })
        script_done += int(bool(doc))
        synth_done += int(has_audio)
        pending_join += int(synth_state == "lines")
        total_lines += n_lines
        total_dur += dur
    return {
        "meta": meta, "chapters": ch_list, "tree": meta.get("tree"),
        "summary": {"chapters": len(lite), "script_done": script_done, "synth_done": synth_done,
                    "pending_join": pending_join,
                    "lines": total_lines, "duration_s": round(total_dur, 1),
                    "chars": total_chars, "script_chars": script_chars, "synth_chars": synth_chars,
                    "est_script_s": round((total_chars - script_chars) / 11),
                    "est_tts_s": round((script_chars - synth_chars) / 11)},
        "voice": voice,
        "progress": load_progress(bid),
        "outputs": outputs_for(bid),
    }