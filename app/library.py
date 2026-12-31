"""书库扫描 + 每本书的工作目录（解析结果 / 情绪稿 / 合成 / 输出）管理。"""
import bisect
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import threading
import time
from collections import OrderedDict
from pathlib import Path

from . import config
from .annotate import gpt_chapter_blocks, load_script, script_dir as script_dir_for, script_path as script_path_for
from .parsers import SUPPORTED, PARSER_VER, CHM_NAV_VER, parse_book
from .segmenter import build_blocks
from .synth import (chapter_lines_status, chapter_wav_path, load_marker, marker_path,
                    line_ctx as synth_line_ctx, audio_dirs_sig as synth_audio_dirs_sig,
                    audio_dir_pairs as synth_audio_dir_pairs,
                    chapter_status_token as synth_chapter_status_token, _cond_sig as synth_cond_sig)
from .tts import get_adapter

log = logging.getLogger("nr.library")

_blocks_cache: dict = {"key": None, "map": {}}
_scan_cache: dict = {"at": 0.0, "items": []}
_scan_lock = threading.Lock()
_bg_started = False
_src_cache: dict[str, tuple] = {}
_meta_cache: dict[str, tuple] = {}
_idx_cache: dict[str, dict] = {}       # bid -> {"key":(mtime_ns,size), "lite":[...], "by_idx":{...}, "indices":[...]}
_status_sets_cache: dict[str, tuple] = {}
_summary_cache: dict[str, tuple] = {}
_doc_cache: dict[tuple, tuple] = {}       # (工作目录, 章号) -> (文件签名, 切段稿)；整书统计刷新不再反复读 JSON 过门禁
_marker_cache: dict[tuple, tuple] = {}    # (工作目录, 章号) -> (签名, 合成标记)
_item_cache: dict[str, dict[int, tuple]] = {}   # bid -> 章号 -> (逐章签名, 条目)；逐章条目缓存
SUMMARY_CACHE_VER = 3   # 逐章条目缓存/目录索引版本，丢弃旧统计缓存
_page_cache: dict[str, tuple] = {}     # bid -> (key, map)
_search_tasks: dict[str, dict] = {}
_search_lock = threading.Lock()
_shard_lock = threading.Lock()
_shard_build_lock = threading.Lock()
_shard_mem: "OrderedDict[tuple, tuple]" = OrderedDict()
SHARD_SIZE = 100
_INDEX_VER = 1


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


def build_tree(chapters: list[dict], group: bool = True) -> dict | None:
    """按 cat 的文件夹层级建目录树。group=True 时文件夹内再按标题前缀把同一部小说的章节收进独立子目录；
    group=False（标准 CHM .hhc）时严格照源目录树，叶子就是源文件夹本身。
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
        if group:
            return _group_leaf_folder(f["name"], path, sorted(f["idx"]), lambda i: title_map.get(i, ""))
        return _leaf(f["name"], path, sorted(f["idx"]))

    root_node = build("")
    if not root_node["children"]:
        return None
    return root_node


def iter_chapters_file(path: Path):
    """流式逐个解析 chapters.json 数组元素：441MB/307MB 大书不整体读入内存。
    复杂度 O(文件字节)；单个对象 raw_decode，循环内由调用方按需 sleep(0) 让出线程，供搜索/建索引使用。"""
    dec = json.JSONDecoder()
    with open(path, "r", encoding="utf-8") as f:
        buf = ""
        pos = 0
        eof = False
        while True:
            while True:
                while pos < len(buf) and buf[pos] in " \t\r\n,[":
                    pos += 1
                if pos < len(buf):
                    break
                if eof:
                    return
                chunk = f.read(1 << 20)
                if not chunk:
                    eof = True
                    return
                buf = buf[pos:] + chunk
                pos = 0
            if buf[pos] == "]":
                return
            while True:
                try:
                    obj, end = dec.raw_decode(buf, pos)
                    break
                except json.JSONDecodeError:
                    if eof:
                        return
                    chunk = f.read(1 << 20)
                    if not chunk:
                        eof = True
                        return
                    buf = buf[pos:] + chunk
                    pos = 0
            pos = end
            if isinstance(obj, dict):
                yield obj


def _load_chapter_index(bid: str) -> dict:
    """章节紧凑索引：chapters_index.json 只存 [章号, 标题, 字数]，打开书不再反序列化整本 chapters.json。
    索引文件按 chapters.json 的 mtime+size 失效，缺失时自动流式生成并原子替换。"""
    p = work_dir(bid) / "chapters.json"
    try:
        st = p.stat()
        key = (bid, st.st_mtime_ns, st.st_size)
    except OSError:
        return {"key": None, "lite": [], "by_idx": {}, "indices": []}
    hit = _idx_cache.get(bid)
    if hit and hit["key"] == key:
        return hit
    ip = work_dir(bid) / "chapters_index.json"
    rows = None
    try:
        if ip.exists() and ip.stat().st_mtime_ns >= st.st_mtime_ns and ip.stat().st_size > 2:
            data = json.loads(ip.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("ver") == _INDEX_VER and isinstance(data.get("rows"), list):
                rows = data["rows"]
    except Exception:
        rows = None
    if rows is None:
        rows = []
        for c in iter_chapters_file(p):
            try:
                idx = int(c.get("index") if c.get("index") is not None else len(rows) + 1)
            except (TypeError, ValueError):
                idx = len(rows) + 1
            rows.append([idx, str(c.get("title") or ""), len(c.get("text") or "")])
        tmp = ip.with_name(f"chapters_index.json.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps({"ver": _INDEX_VER, "rows": rows}, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, ip)
        except OSError:
            log.warning(f"写章节索引失败 | {bid}")
    rows = sorted(rows, key=lambda r: int(r[0]))
    lite = [{"index": int(r[0]), "title": (r[1] or f"第{int(r[0])}章"), "chars": int(r[2] or 0)} for r in rows]
    entry = {"key": key, "lite": lite, "by_idx": {e["index"]: e for e in lite}, "indices": [e["index"] for e in lite]}
    _idx_cache[bid] = entry
    return entry


def chapters_lite(bid: str) -> list[dict]:
    """章节轻量元数据（index/title/chars，不含正文）。"""
    return _load_chapter_index(bid)["lite"]


def chapter_lite(bid: str, idx: int) -> dict | None:
    return _load_chapter_index(bid)["by_idx"].get(int(idx))


def chapter_source(bid: str, idx: int) -> str | None:
    """CHM 解析时落的 chapter_src.json：章节号 → 解包后的 txt 页文件路径（读单章只读这一页）。"""
    p = work_dir(bid) / "chapter_src.json"
    try:
        key = p.stat().st_mtime_ns
    except OSError:
        return None
    hit = _src_cache.get(bid)
    if not hit or hit[0] != key:
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            m = {}
        hit = (key, m if isinstance(m, dict) else {})
        _src_cache[bid] = hit
    return hit[1].get(str(int(idx)))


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


def _chapter_blocks_n(text: str, title: str = "") -> int:
    """分块数：GPT 模式按自然段落的 800 字输入块计，9B 模式按原 1000 字块计。"""
    if config.tts_engine() == "sovits":
        return len(gpt_chapter_blocks({"text": text, "title": title}))
    return len(build_blocks(text))


def _blocks_map(bid: str, chapters: list[dict]) -> dict[int, int]:
    p = work_dir(bid) / "chapters.json"
    try:
        key = (bid, p.stat().st_mtime, config.tts_engine())
    except OSError:
        key = (bid, 0, config.tts_engine())
    if _blocks_cache["key"] != key:
        _blocks_cache["map"] = {int(c["index"]): _chapter_blocks_n(c["text"], str(c.get("title") or ""))
                                for c in chapters}
        _blocks_cache["key"] = key
    return _blocks_cache["map"]


def sanitize_name(stem: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\s]+', "_", stem).strip("._")
    return s[:24] or "book"


def book_id_for(path: str | Path) -> str:
    p = Path(path)
    h = hashlib.sha1(str(p).lower().encode("utf-8")).hexdigest()[:8]
    return f"{sanitize_name(p.stem)}_{h}"


_safe_bid_memo: dict[str, bool] = {}
_novel_dir_cache: dict[str, tuple] = {}


def is_safe_bid(bid: str) -> bool:
    """书号只允许是 WORK_DIR 下的一级子目录名：挡住 ..、斜杠、盘符等路径穿越。"""
    if not bid or not isinstance(bid, str):
        return False
    if any(ch in bid for ch in '/\\:\x00\r\n') or ".." in bid or bid in (".", ".."):
        return False
    hit = _safe_bid_memo.get(bid)
    if hit is not None:
        return hit
    try:
        ok = (config.WORK_DIR / bid).resolve().parent == config.WORK_DIR.resolve()
    except OSError:
        ok = False
    if ok:
        _safe_bid_memo[bid] = True
    return ok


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
        sd = script_dir_for(wd)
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
    try:
        st = p.stat()
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        return None
    hit = _meta_cache.get(bid)
    if hit and hit[0] == key:
        return hit[1]
    try:
        meta = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(meta, dict):
        return None
    _meta_cache[bid] = (key, meta)
    return meta


def load_chapters(bid: str) -> list[dict]:
    p = work_dir(bid) / "chapters.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------- 朗读音色（每本书一个，默认 config.VOICE_DEFAULT） ----------------
_voice_cache: dict[str, tuple[tuple, str]] = {}


def _mtime_key(p: Path):
    try:
        st = p.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def book_voice(bid: str) -> str:
    wd = work_dir(bid)
    vp = wd / "voice.json"
    # 高频调用（逐章/逐条状态统计）：按 voice.json、样本目录、引擎选择文件的 mtime 缓存，避免每次解析音色都扫描样本目录
    key = (_mtime_key(vp), _mtime_key(config.SAMPLE_DIR), _mtime_key(config.TTS_ENGINE_FILE), config.TTS_ENGINE)
    hit = _voice_cache.get(bid)
    if hit and hit[0] == key:
        return hit[1]
    voice = ""
    if vp.exists():
        try:
            # 校验并归一化：预置音色 / 样本目录现存音频 / 旧固定 id Clone_Doujie 迁移到样本目录对应文件
            voice = config.valid_book_voice(json.loads(vp.read_text(encoding="utf-8")).get("voice"))
        except Exception:
            voice = ""
    # GPT-SoVITS 样本克隆模式下没有 voice.json 的新书默认用样本目录的默认样本；Qwen3 模式仍用预置默认音色
    if not voice and config.tts_engine() == "sovits":
        voice = config.default_clone_voice()
    if not voice:
        voice = config.VOICE_DEFAULT if config.VOICE_DEFAULT in config.QWEN3_SPEAKERS else "Serena"
    if len(_voice_cache) > 512:
        _voice_cache.clear()
    _voice_cache[bid] = (key, voice)
    return voice


def save_book_voice(bid: str, voice: str) -> str:
    v = config.valid_book_voice(voice)
    if not v:
        raise ValueError(f"音色不在可用列表里: {voice}")
    wd = work_dir(bid)
    wd.mkdir(parents=True, exist_ok=True)
    tmp = wd / "voice.json.tmp"
    tmp.write_text(json.dumps({"voice": v}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, wd / "voice.json")
    return v


def _has_scripts(wd: Path) -> bool:
    """工作目录里是否已有情绪稿：有就不动 chapters.json，避免旧脚本的条号对不上。"""
    sd = script_dir_for(wd)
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
        # 旧版解析器生成的章节未清推广链接 / CHM 目录名是模板代码：还没标注过的书自动重解析一次；已标注的保持原样不动
        old_ver = int(meta.get("parser_ver") or 0) < PARSER_VER
        old_chm_nav = (meta.get("ext") == ".chm" and int(meta.get("chm_nav_ver") or 0) < CHM_NAV_VER)
        need_migrate = (old_ver or old_chm_nav) and not _has_scripts(wd)
        if not need_migrate:
            return meta
        log.info(f"旧版章节自动重解析（清理推广行/CHM目录名与标题） | {bid}")
    parsed = parse_book(p)
    chapters = parsed["chapters"]
    if not chapters:
        raise ValueError("没有解析出任何正文")
    tree = build_tree(chapters, group=bool(parsed.get("tree_group", True)))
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
    if parsed["ext"] == ".chm":
        meta["chm_nav_ver"] = CHM_NAV_VER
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
    title0 = safe_title(meta.get("title") or "") or bid
    title = title0
    try:
        wkey = (config.WORK_DIR.stat().st_mtime_ns, (config.WORK_DIR / bid / "meta.json").stat().st_mtime_ns)
    except OSError:
        wkey = (0, 0)
    hit = _novel_dir_cache.get(bid)
    if hit and hit[0] == (title0, wkey):
        return hit[1]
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
    res = config.SYNTH_OUT_DIR / title
    _novel_dir_cache[bid] = ((title0, wkey), res)
    return res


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


def book_detail_full(bid: str) -> dict:
    """旧版一次性返回全部章节详情（小书兼容/对照用，网页已改用 book_detail 轻量 + 分页接口）。"""
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    wd = work_dir(bid)
    lite = chapters_lite(bid)
    # 小书照旧逐章算分块数；大书（CHM 2 万多篇、1.5 亿字）打开时不算分块，否则光算块就要十几秒
    bmap = _blocks_map(bid, load_chapters(bid)) if len(lite) <= 3000 else None
    script_files = _indexed_files(script_dir_for(wd))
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


# ---------------- 大书分级懒加载：节点按需取子类 / 叶子分页取篇目 / 单章分片读正文 ----------------
def _expand_ranges(ranges: list) -> list[int]:
    out: list[int] = []
    for a, b in ranges or []:
        out.extend(range(int(a), int(b) + 1))
    return out


def _node_ranges(node: dict) -> list[list[int]]:
    """节点子树覆盖的全部章节号连续区间（递归合并后按起点排序）。"""
    out: list[list[int]] = []
    for r in node.get("ranges") or []:
        try:
            out.append([int(r[0]), int(r[1])])
        except (TypeError, IndexError, ValueError):
            continue
    for c in node.get("children") or []:
        out.extend(_node_ranges(c))
    out.sort(key=lambda x: x[0])
    # 合并相邻/重叠区间，减少后续二分次数
    merged: list[list[int]] = []
    for a, b in out:
        if merged and a <= merged[-1][1] + 1:
            if b > merged[-1][1]:
                merged[-1][1] = b
        else:
            merged.append([a, b])
    return merged


def _idx_in_ranges(idx: int, ranges: list) -> bool:
    return any(a <= idx <= b for a, b in ranges)


def _pos_in_ranges(idx: int, ranges: list) -> int:
    pos = 0
    for a, b in ranges:
        if idx < a:
            return pos
        if a <= idx <= b:
            return pos + (idx - a)
        pos += b - a + 1
    return pos


def _count_in_ranges(sorted_idxs: list[int], ranges: list) -> int:
    if not sorted_idxs or not ranges:
        return 0
    total = 0
    for a, b in ranges:
        total += bisect.bisect_right(sorted_idxs, b) - bisect.bisect_left(sorted_idxs, a)
    return total


def _find_node(root: dict, path: str) -> dict | None:
    path = (path or "").strip("/")
    if not path:
        return root
    node = root
    for part in path.split("/"):
        nxt = None
        for c in node.get("children") or []:
            if c.get("name") == part:
                nxt = c
                break
        if nxt is None:
            return None
        node = nxt
    return node


def _child_list(kids: list, script_files: dict, synth_ok: set) -> list[dict]:
    script_sorted = sorted(int(x) for x in script_files)
    synth_sorted = sorted(int(x) for x in synth_ok)
    out: list[dict] = []
    for c in kids:
        ranges = _node_ranges(c)
        sub = c.get("children") or []
        out.append({
            "name": c.get("name") or "",
            "path": c.get("path") or (c.get("name") or ""),
            "count": int(c.get("count") or 0),
            "is_leaf": not sub,
            "child_count": len(sub),
            "script_done": _count_in_ranges(script_sorted, ranges),
            "synth_done": _count_in_ranges(synth_sorted, ranges),
        })
    return out


def _status_sets(bid: str, wd: Path | None = None):
    """标注章节集合 / 有效合成章节集合；按 script、synth 目录 mtime 缓存，避免每次请求都扫目录。"""
    wd = wd or work_dir(bid)

    def dsig(sub: str) -> tuple:
        try:
            st = (wd / sub).stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return (0, 0)

    sdir = script_dir_for(wd).name
    key = (bid, sdir, dsig(sdir), dsig("synth"))
    hit = _status_sets_cache.get(bid)
    if hit and hit[0] == key:
        return hit[1], hit[2]
    script_files = _indexed_files(wd / sdir)
    synth_files = _indexed_files(wd / "synth")
    # 标记校验走缓存（切段稿/标记按 mtime + GPT 条件签名失效）：合成目录每次变化不再整批重读 JSON 和条件签名
    synth_ok = set()
    if synth_files:
        sovits_sig = synth_cond_sig(wd, "sovits")
        sdir_path = wd / sdir
        for idx in synth_files:
            doc = _doc_lookup(wd, idx, sdir_path / f"ch{int(idx):04d}.json")[1]
            if doc and _marker_cached(wd, int(idx), doc, sovits_sig):
                synth_ok.add(idx)
    _status_sets_cache[bid] = (key, script_files, synth_ok)
    return script_files, synth_ok


def _file_sig(p: Path):
    try:
        st = p.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


_UNSET = object()


def _doc_lookup(wd: Path, idx: int, sp: Path, sig=_UNSET) -> tuple:
    """返回 (切段稿文件签名, 切段稿)；按 mtime/size 缓存，签名可由调用方先算好传入避免重复 stat。"""
    if sig is _UNSET:
        sig = _file_sig(sp)
    key = (str(wd), int(idx))
    hit = _doc_cache.get(key)
    if hit and hit[0] == sig:
        return sig, hit[1]
    doc = load_script(wd, int(idx)) if sig is not None else None
    if len(_doc_cache) > 8192:
        _doc_cache.clear()
    _doc_cache[key] = (sig, doc)
    return sig, doc


def _script_doc_cached(wd: Path, idx: int, script_path: Path | None = None) -> dict | None:
    """切段稿按文件 mtime/size 缓存：整书统计反复刷新时不再逐章读 JSON、重算正文指纹。"""
    p = script_path or script_path_for(wd, int(idx))
    return _doc_lookup(wd, idx, p)[1]


def _marker_cached(wd: Path, idx: int, doc: dict | None, sovits_sig: str, mk_sig=_UNSET) -> dict | None:
    """合成标记按文件签名 + GPT 条件签名缓存：避免每个轮询周期都重复读标记并重算条件签名。"""
    if not doc:
        return None
    if mk_sig is _UNSET:
        mk_sig = _file_sig(marker_path(wd, int(idx)))
    sig = (mk_sig, sovits_sig)
    key = (str(wd), int(idx))
    hit = _marker_cache.get(key)
    if hit and hit[0] == sig:
        return hit[1]
    mk = load_marker(wd, int(idx))
    if len(_marker_cache) > 8192:
        _marker_cache.clear()
    _marker_cache[key] = (sig, mk)
    return mk


def _assemble_item(idx: int, title: str, chars: int, doc: dict | None, mk: dict | None,
                   wd: Path, voice: str, engine: str, blocks: int = 0,
                   ctx: dict | None = None, dirs: tuple | None = None,
                   script_sig: tuple | None = None) -> dict:
    """按旧版 book_detail 的字段拼一章状态（前端行、播放器、批量统计共用）。"""
    n_lines = len(doc["lines"]) if doc else 0
    if mk:
        synth_state = "chapter"
        lines_ready, lines_total = n_lines, n_lines
        dur = float(mk.get("duration_s") or 0)
        has_audio = True
    else:
        lines_ready, lines_total = (chapter_lines_status(wd, idx, doc, voice, engine, ctx=ctx, dirs=dirs,
                                                         script_sig=script_sig)
                                    if doc and n_lines else (0, 0))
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
    return {
        "index": int(idx), "title": title, "chars": int(chars),
        "blocks": int(blocks or 0),
        "est_script_s": round(int(chars) / 11),
        "est_audio_s": round(int(chars) / 4.5),
        "est_tts_s": round(int(chars) / 11),
        "script": bool(doc), "lines": n_lines,
        "fallback_blocks": (doc or {}).get("fallback_blocks", 0),
        "synth": bool(has_audio), "synth_state": synth_state,
        "synth_lines_ready": lines_ready, "synth_lines_total": lines_total,
        "duration_s": round(dur, 1),
    }


def _make_chapter_item(bid: str, idx: int, title: str, chars: int,
                       script_files: dict, synth_ok: set, voice: str, engine: str, blocks: int = 0,
                       ctx: dict | None = None, sovits_sig: str | None = None,
                       dirs: tuple | None = None, wd: Path | None = None,
                       sdir: Path | None = None) -> dict:
    wd = wd or work_dir(bid)
    if int(idx) in script_files:
        sp = (sdir / f"ch{int(idx):04d}.json") if sdir is not None else script_path_for(wd, int(idx))
        script_sig, doc = _doc_lookup(wd, idx, sp)
    else:
        script_sig, doc = None, None
    if ctx is None:
        ctx = synth_line_ctx(wd, engine, voice)
    if sovits_sig is None:
        sovits_sig = synth_cond_sig(wd, "sovits")
    mk = _marker_cached(wd, idx, doc, sovits_sig) if int(idx) in synth_ok else None
    return _assemble_item(idx, title, chars, doc, mk, wd, voice, engine, blocks, ctx=ctx, dirs=dirs,
                          script_sig=script_sig if doc is not None else (0, 0))


def _summary_and_playable(bid: str, entry: dict, voice: str, engine: str):
    """顶部统计 + 可朗读章节清单。只遍历有情绪稿/合成标记的章节，不碰其余两万多章。
    逐章条目按各自输入（切段稿/合成标记/生成条件/音频目录索引）缓存复用：任一章节音频落盘后
    只重算逐条就绪数（目录索引比对），不再重读全部切段稿、也不再逐条解析音色与条件签名。"""
    wd = work_dir(bid)

    def dsig(sub: str) -> int:
        try:
            return (wd / sub).stat().st_mtime_ns
        except OSError:
            return 0

    script_files, synth_ok = _status_sets(bid, wd)
    sdir = script_dir_for(wd).name
    ctx = synth_line_ctx(wd, engine, voice)
    ctx_key = (ctx["engine"], ctx["voice"], ctx["seed"], ctx["default_seed"], ctx["csig"])
    # 种子 / 生成条件签名也进整书统计签名：换种子或改锁定条件后即使目录 mtime 没变也不会命中旧统计
    sig_obj = [SUMMARY_CACHE_VER, entry.get("key"), len(script_files), len(synth_ok), dsig(sdir), dsig("synth"),
               dsig("wav"), dsig("live"), voice, engine, list(ctx_key)]
    key = hashlib.sha1(json.dumps(sig_obj, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
    hit = _summary_cache.get(bid)
    if hit and hit[0] == key:
        return hit[1]
    # 进程重启后也直接复用上次算好的统计/可朗读清单，代价只是目录 mtime 变化才重算
    cp = wd / ".summary_cache.json"
    try:
        if cp.exists():
            raw = json.loads(cp.read_text(encoding="utf-8"))
            if raw.get("sig") == key and isinstance(raw.get("summary"), dict) and isinstance(raw.get("playable"), list):
                res = (raw["summary"], raw["playable"])
                _summary_cache[bid] = (key, res)
                return res
    except Exception:
        pass
    lite = entry["lite"]
    by_idx = entry["by_idx"]
    total_chars = sum(int(e["chars"]) for e in lite)
    script_done = synth_done = pending_join = total_lines = 0
    script_chars = synth_chars = 0
    total_dur = 0.0
    playable: list[dict] = []
    sovits_sig = synth_cond_sig(wd, "sovits")
    dirs = synth_audio_dir_pairs(wd)
    live_sig, wav_sig = dirs[0][0], dirs[1][0]
    sdir_path = wd / sdir
    items_cache = _item_cache.setdefault(bid, {})
    if len(items_cache) > 20000:
        items_cache.clear()
    for idx in sorted(set(script_files) | set(synth_ok)):
        e = by_idx.get(idx)
        chars = int(e["chars"]) if e else 0
        title = e["title"] if e else f"第{idx}章"
        sp = sdir_path / f"ch{idx:04d}.json"
        if idx in script_files:
            doc_sig, doc = _doc_lookup(wd, idx, sp)
        else:
            doc_sig, doc = None, None
        if idx in synth_ok:
            mk_sig = _file_sig(marker_path(wd, idx))
            mk = _marker_cached(wd, idx, doc, sovits_sig, mk_sig)
        else:
            mk_sig, mk = None, None
        if not doc and not mk:
            continue
        total = len(doc["lines"]) if doc else 0
        token = (synth_chapter_status_token(wd, idx, total, voice, engine, ctx, live_sig, wav_sig, script_sig=doc_sig)
                 if (doc and not mk and total) else None)
        sig_ch = (ctx_key, doc_sig, mk_sig, sovits_sig, token, chars, title)
        prev = items_cache.get(idx)
        if prev and prev[0] == sig_ch:
            item = prev[1]
        else:
            item = _assemble_item(idx, title, chars, doc, mk, wd, voice, engine, 0, ctx=ctx, dirs=dirs,
                                  script_sig=doc_sig or (0, 0))
            items_cache[idx] = (sig_ch, item)
        if doc:
            script_done += 1
            total_lines += item["lines"]
            script_chars += chars
        if item["synth"]:
            synth_done += 1
            synth_chars += chars
            total_dur += float(item["duration_s"] or 0)
        if item["synth_state"] == "lines":
            pending_join += 1
        if doc and item["lines"] > 0:
            playable.append(item)
    # 已不再有切段稿/合成标记的章节从逐章缓存里清掉，避免换稿/删章后残留
    for stale in [k for k in items_cache if k not in script_files and k not in synth_ok]:
        items_cache.pop(stale, None)
    summary = {
        "chapters": len(lite), "script_done": script_done, "synth_done": synth_done,
        "pending_join": pending_join, "lines": total_lines,
        "duration_s": round(total_dur, 1), "chars": total_chars,
        "script_chars": script_chars, "synth_chars": synth_chars,
        "est_script_s": round((total_chars - script_chars) / 11),
        "est_tts_s": round((script_chars - synth_chars) / 11),
    }
    res = (summary, playable)
    _summary_cache[bid] = (key, res)
    try:
        tmp = cp.with_name(f".summary_cache.json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"sig": key, "summary": summary, "playable": playable}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, cp)
    except OSError:
        pass
    return res


def book_detail(bid: str) -> dict:
    """打开书只返回轻量信息：元数据、紧凑章号索引、根目录直属分类、顶部统计。
    不读 chapters.json 正文、不枚举全部章节详情，也不把整棵树的后代节点一次塞给前端。"""
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    wd = work_dir(bid)
    entry = _load_chapter_index(bid)
    lite = entry["lite"]
    n = len(lite)
    voice = book_voice(bid)
    engine = get_adapter().name
    summary, playable = _summary_and_playable(bid, entry, voice, engine)
    script_files, synth_ok = _status_sets(bid, wd)
    tree = meta.get("tree")
    tree_root = None
    if tree:
        tree_root = {
            "name": tree.get("name") or "全部", "path": "",
            "count": int(tree.get("count") or n), "is_leaf": False,
            "children": _child_list(tree.get("children") or [], script_files, synth_ok),
        }
    progress = load_progress(bid)
    prog_item = None
    if progress and int(progress.get("chapter") or 0) in entry["by_idx"]:
        idx = int(progress["chapter"])
        e = entry["by_idx"][idx]
        prog_item = _make_chapter_item(bid, idx, e["title"], int(e["chars"]), script_files, synth_ok, voice, engine)
    meta_out = {k: v for k, v in meta.items() if k != "tree"}
    return {
        "meta": meta_out, "lazy": True, "flat": not bool(tree), "tree_root": tree_root,
        "chapter_count": n, "indices": entry["indices"], "chapters": [],
        "summary": summary, "voice": voice, "progress": progress,
        "progress_chapter": prog_item, "outputs": outputs_for(bid),
        "playable": playable,
    }


def tree_children(bid: str, path: str = "") -> dict:
    """只返回 path 节点的直属子分类（不预展开后代）；叶子节点返回 is_leaf=True。"""
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    entry = _load_chapter_index(bid)
    tree = meta.get("tree")
    script_files, synth_ok = _status_sets(bid)
    path = (path or "").strip("/")
    script_sorted = sorted(int(x) for x in script_files)
    synth_sorted = sorted(int(x) for x in synth_ok)
    if not tree:
        if path:
            raise KeyError(path)
        return {"name": "全部", "path": "", "count": len(entry["lite"]), "is_leaf": True, "children": [],
                "script_done": len(script_sorted), "synth_done": len(synth_sorted), "flat": True}
    node = _find_node(tree, path)
    if node is None:
        raise KeyError(path)
    kids = node.get("children") or []
    ranges = _node_ranges(node)
    return {
        "name": node.get("name") or "全部", "path": path,
        "count": int(node.get("count") or 0), "is_leaf": not kids,
        "children": _child_list(kids, script_files, synth_ok),
        "script_done": _count_in_ranges(script_sorted, ranges),
        "synth_done": _count_in_ranges(synth_sorted, ranges),
        "flat": False,
    }


def chapter_page(bid: str, path: str = "", page: int = 0, size: int = 100) -> dict:
    """叶子节点按页取篇目及逐章状态（只计算当前页 100 条，不遍历整树/整本）。"""
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    entry = _load_chapter_index(bid)
    lite = entry["lite"]
    by_idx = entry["by_idx"]
    tree = meta.get("tree")
    path = (path or "").strip("/")
    if tree:
        node = _find_node(tree, path)
        if node is None:
            raise KeyError(path)
        if node.get("children"):
            raise ValueError("该节点还有子分类，请先进入子分类")
        idx_list = _expand_ranges(_node_ranges(node))
    else:
        if path:
            raise KeyError(path)
        idx_list = entry["indices"]
    try:
        size = max(1, min(int(size or 100), 500))
    except (TypeError, ValueError):
        size = 100
    total = len(idx_list)
    pages = max(1, (total + size - 1) // size)
    try:
        page = max(0, min(int(page or 0), pages - 1))
    except (TypeError, ValueError):
        page = 0
    slice_idxs = idx_list[page * size:(page + 1) * size]
    script_files, synth_ok = _status_sets(bid)
    voice = book_voice(bid)
    engine = get_adapter().name
    wd = work_dir(bid)
    small = len(lite) <= 3000
    ctx = synth_line_ctx(wd, engine, voice)
    sovits_sig = synth_cond_sig(wd, "sovits")
    dirs = synth_audio_dir_pairs(wd)
    sdir = script_dir_for(wd)
    items: list[dict] = []
    for idx in slice_idxs:
        e = by_idx.get(idx) or {"title": f"第{idx}章", "chars": 0}
        blocks = 0
        if small:
            cont = chapter_content(bid, idx)
            if cont and cont.get("text"):
                blocks = _chapter_blocks_n(cont["text"], str(e.get("title") or ""))
        items.append(_make_chapter_item(bid, int(idx), e["title"], int(e["chars"]),
                                        script_files, synth_ok, voice, engine, blocks,
                                        ctx=ctx, sovits_sig=sovits_sig, dirs=dirs, wd=wd, sdir=sdir))
    return {"path": path, "page": page, "size": size, "total": total, "pages": pages, "items": items}


def locate_chapter(bid: str, idx: int) -> dict:
    """章号 → 所在叶子分类路径 + 在叶子内的顺序位置（用于搜索/阅读后同步目录定位）。"""
    idx = int(idx)
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    entry = _load_chapter_index(bid)
    tree = meta.get("tree")
    if not tree:
        indices = entry["indices"]
        pos = bisect.bisect_left(indices, idx)
        if pos >= len(indices) or indices[pos] != idx:
            return {"found": False, "path": [], "pos": 0, "count": len(indices), "leaf_name": "全部"}
        return {"found": True, "path": [], "pos": pos, "count": len(indices), "leaf_name": "全部"}
    node = tree
    if not _idx_in_ranges(idx, _node_ranges(node)):
        return {"found": False, "path": [], "pos": 0, "count": 0, "leaf_name": ""}
    path: list[str] = []
    while True:
        kids = node.get("children") or []
        if not kids:
            break
        found = None
        for c in kids:
            if _idx_in_ranges(idx, _node_ranges(c)):
                found = c
                break
        if found is None:
            return {"found": False, "path": path, "pos": 0, "count": 0, "leaf_name": ""}
        path.append(found.get("name") or "")
        node = found
    ranges = _node_ranges(node)
    return {"found": True, "path": path, "pos": _pos_in_ranges(idx, ranges),
            "count": int(node.get("count") or 0), "leaf_name": node.get("name") or ""}


def playable_list(bid: str) -> dict:
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    entry = _load_chapter_index(bid)
    voice = book_voice(bid)
    engine = get_adapter().name
    _, playable = _summary_and_playable(bid, entry, voice, engine)
    return {"items": playable, "total": len(playable)}


def scope_stats(bid: str, chapters: list | None = None) -> dict:
    """批量参数页的范围统计。chapters=None 表示整本（直接用缓存 summary，O(1)）；否则只算勾选章节。"""
    meta = get_meta(bid)
    if not meta:
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    entry = _load_chapter_index(bid)
    by_idx = entry["by_idx"]
    if chapters is None:
        voice = book_voice(bid)
        engine = get_adapter().name
        summary, _ = _summary_and_playable(bid, entry, voice, engine)
        n = int(summary["chapters"])
        return {
            "count": n, "chars": int(summary["chars"]),
            "script_have": int(summary["script_done"]), "script_todo": max(0, n - int(summary["script_done"])),
            "synth_have": int(summary["synth_done"]),
            "synth_todo": max(0, int(summary["script_done"]) - int(summary["synth_done"])),
            "est_s": summary["est_script_s"], "est_t": summary["est_tts_s"], "est_known": n > 0,
        }
    ids = []
    seen = set()
    for x in chapters or []:
        try:
            v = int(x)
        except (TypeError, ValueError):
            continue
        if v not in seen:
            seen.add(v)
            ids.append(v)
    script_files, synth_ok = _status_sets(bid)
    voice = book_voice(bid)
    engine = get_adapter().name
    wd = work_dir(bid)
    ctx = synth_line_ctx(wd, engine, voice)
    sovits_sig = synth_cond_sig(wd, "sovits")
    dirs = synth_audio_dir_pairs(wd)
    sdir_path = script_dir_for(wd)
    chars = script_have = script_todo = synth_have = synth_todo = 0
    est_s = est_t = 0.0
    est_known = False
    cnt = 0
    for idx in ids:
        e = by_idx.get(idx)
        if not e:
            continue
        cnt += 1
        c_chars = int(e["chars"])
        chars += c_chars
        sp = sdir_path / f"ch{idx:04d}.json"
        doc = _script_doc_cached(wd, idx, sp) if idx in script_files else None
        mk = _marker_cached(wd, idx, doc, sovits_sig) if idx in synth_ok else None
        item = _assemble_item(idx, e["title"], c_chars, doc, mk, wd, voice, engine, 0, ctx=ctx, dirs=dirs,
                              script_sig=(_file_sig(sp) if doc is not None else (0, 0)))
        if item["script"]:
            script_have += 1
            if item["synth"]:
                synth_have += 1
            elif item["synth_state"] != "lines":
                synth_todo += 1
                est_t += float(item["est_tts_s"] or 0)
                est_known = True
        else:
            script_todo += 1
            est_s += float(item["est_script_s"] or 0)
            est_known = True
    return {"count": cnt, "chars": chars, "script_have": script_have, "script_todo": script_todo,
            "synth_have": synth_have, "synth_todo": synth_todo,
            "est_s": round(est_s, 1), "est_t": round(est_t, 1), "est_known": est_known}


# ---------------- 非 CHM 正文按 100 章一片缓存，点开单章毫秒级 ----------------
def _ensure_shards(bid: str) -> bool:
    """把 chapters.json 按每 100 章切成 pages/p00000.json 分片（一次生成，原子替换）。"""
    wd = work_dir(bid)
    src = wd / "chapters.json"
    try:
        st = src.stat()
        stamp = {"mtime_ns": st.st_mtime_ns, "size": st.st_size}
    except OSError:
        return False
    d = wd / "pages"
    sp = d / ".stamp"
    try:
        if sp.exists():
            cur = json.loads(sp.read_text(encoding="utf-8"))
            if cur.get("mtime_ns") == stamp["mtime_ns"] and cur.get("size") == stamp["size"]:
                return True
    except Exception:
        pass
    with _shard_build_lock:
        try:
            if sp.exists():
                cur = json.loads(sp.read_text(encoding="utf-8"))
                if cur.get("mtime_ns") == stamp["mtime_ns"] and cur.get("size") == stamp["size"]:
                    return True
        except Exception:
            pass
        tmp = wd / f"pages.tmp{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True, exist_ok=True)
        cur_no = None
        cur: dict = {}

        def flush(no, data):
            if no is None or not data:
                return
            (tmp / f"p{no:05d}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        try:
            for c in iter_chapters_file(src):
                try:
                    idx = int(c.get("index") or 0)
                except (TypeError, ValueError):
                    continue
                if idx <= 0:
                    continue
                no = idx // SHARD_SIZE
                if no != cur_no:
                    flush(cur_no, cur)
                    cur_no = no
                    cur = {}
                cur[str(idx)] = {"title": str(c.get("title") or ""), "text": str(c.get("text") or "")}
            flush(cur_no, cur)
            (tmp / ".stamp").write_text(json.dumps(stamp), encoding="utf-8")
            old = wd / "pages.old"
            shutil.rmtree(old, ignore_errors=True)
            if d.exists():
                os.replace(d, old)
            os.replace(tmp, d)
            shutil.rmtree(old, ignore_errors=True)
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        with _shard_lock:
            for k in [k for k in _shard_mem if k[0] == bid]:
                _shard_mem.pop(k, None)
        return True


def _read_shard(bid: str, no: int) -> dict:
    p = work_dir(bid) / "pages" / f"p{no:05d}.json"
    try:
        mtime = p.stat().st_mtime_ns
    except OSError:
        return {}
    key = (bid, no, mtime)
    with _shard_lock:
        hit = _shard_mem.get(key)
        if hit:
            _shard_mem.move_to_end(key)
            return hit[1]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    with _shard_lock:
        _shard_mem[key] = (key, data)
        while len(_shard_mem) > 8:
            _shard_mem.popitem(last=False)
    return data


def chapter_content(bid: str, idx: int) -> dict | None:
    """读单章正文：CHM 有解包页直接读那一页；其余走 100 章一片的 pages 分片。"""
    idx = int(idx)
    src = chapter_source(bid, idx)
    if src:
        try:
            from .parsers import chm as chm_parser
            _, text = chm_parser.read_page(src)
        except Exception:
            text = ""
        if text.strip():
            e = chapter_lite(bid, idx) or {}
            return {"title": e.get("title") or f"第{idx}章", "text": text, "chars": len(text)}
    if not _ensure_shards(bid):
        return None
    data = _read_shard(bid, idx // SHARD_SIZE).get(str(idx))
    if not isinstance(data, dict):
        return None
    text = str(data.get("text") or "")
    title = str(data.get("title") or "")
    if not title:
        e = chapter_lite(bid, idx) or {}
        title = e.get("title") or f"第{idx}章"
    return {"title": title, "text": text, "chars": len(text)}


# ---------------- 全书搜索：后台线程流式扫描，按任务轮询进度 ----------------
def _search_worker(task: dict) -> None:
    bid = task["bid"]
    q = task["q"]
    ql = q.lower()
    need_lower = any("a" <= ch <= "z" for ch in ql)
    limit = task["limit"]
    try:
        wd = work_dir(bid)
        script_files, synth_ok = _status_sets(bid, wd)
        voice = book_voice(bid)
        engine = get_adapter().name
        items: list[dict] = []
        hits = 0
        scanned = 0
        for n, c in enumerate(iter_chapters_file(wd / "chapters.json"), 1):
            scanned = n
            title = str(c.get("title") or "")
            text = str(c.get("text") or "")
            t_hit = (ql in title.lower()) if need_lower else (q in title)
            hay = text.lower() if need_lower else text
            pos = hay.find(ql)
            if not t_hit and pos < 0:
                if n % 400 == 0:
                    _task_update(task, scanned=n)
                    time.sleep(0)
                continue
            hits += 1
            if len(items) < limit:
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
                try:
                    idx = int(c.get("index") or n)
                except (TypeError, ValueError):
                    idx = n
                item = _make_chapter_item(bid, idx, title, len(text), script_files, synth_ok, voice, engine)
                item["hit"] = "title" if t_hit else "text"
                item["snippet"] = sn
                try:
                    loc = locate_chapter(bid, idx)
                    item["cat"] = " / ".join(loc.get("path") or [])
                except Exception:
                    item["cat"] = ""
                items.append(item)
            if n % 400 == 0:
                _task_update(task, scanned=n, total_hits=hits, items=list(items))
                time.sleep(0)
        _task_update(task, state="done", scanned=scanned, total_hits=hits, items=list(items))
    except Exception as e:
        log.exception(f"全书搜索失败 | {bid} | {q}")
        _task_update(task, state="error", error=f"{type(e).__name__}: {e}")


def _task_update(task: dict, **kw) -> None:
    with _search_lock:
        task.update(kw)


def search_start(bid: str, q: str, limit: int = 200) -> dict:
    if not get_meta(bid):
        raise FileNotFoundError(f"未找到这本书的工作目录: {bid}")
    q = (q or "").strip()
    task_id = secrets.token_hex(8)
    entry = _load_chapter_index(bid)
    task = {
        "id": task_id, "bid": bid, "q": q, "state": "running" if q else "done",
        "scanned": 0, "total": len(entry["lite"]), "items": [], "total_hits": 0,
        "error": "", "started": time.time(), "limit": max(1, min(int(limit or 200), 500)),
    }
    with _search_lock:
        now = time.time()
        for k in [k for k, v in _search_tasks.items() if now - float(v.get("started") or 0) > 600]:
            _search_tasks.pop(k, None)
        _search_tasks[task_id] = task
    if q:
        threading.Thread(target=_search_worker, args=(task,), daemon=True, name="book-search").start()
    return {"task": task_id, "q": q, "total": task["total"]}


def search_status(bid: str, task_id: str) -> dict:
    with _search_lock:
        t = _search_tasks.get(task_id)
        if not t or t.get("bid") != bid:
            return {"state": "missing", "error": "搜索任务不存在或已过期"}
        snap = {k: t.get(k) for k in ("state", "scanned", "total", "total_hits", "q", "error")}
        snap["items"] = list(t.get("items") or [])
    snap["truncated"] = int(snap.get("total_hits") or 0) > len(snap["items"])
    return snap
