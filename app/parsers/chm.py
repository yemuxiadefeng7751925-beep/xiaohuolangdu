"""CHM 解析：7-Zip 解包到缓存 → 按 CHM 自带目录/脚本取标题与顺序 → 抽出正文章节。

解包只取文字相关文件（*.hhc / *.hhk / *.htm / *.html / *.txt / */js/page.js），结果缓存在
config.CHM_CACHE_DIR/<路径hash>；同一文件（大小、修改时间没变）第二次打开直接读缓存。
依赖 7-Zip（7z.exe，默认 C:\\Program Files\\7-Zip\\7z.exe，可用环境变量 CHM_7Z 改）。

认两种 CHM 页面组织：
1) EasyCHM 书库模板（色库全书(331).CHM 就是这种）：每本书一个文件夹，正文是 txt/ 下的 JS 片段
   document.write('...html...')，页序/标题/分组在 js/page.js：pages[i]=[id, 标题, 字数, 分组名]。
   一本 CHM 里有多少个带 txt/ 的书文件夹，就按路径顺序逐本展开，每页一章。
2) 标准 HTML Help：.hhc 目录里的 Name / Local 指向 htm/html 页面，按目录顺序抽正文。
"""
from __future__ import annotations

import hashlib
import html as _html
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from urllib.parse import unquote

from lxml import html as lxml_html

from .. import config
from ..textutil import normalize_text

_extract_lock = threading.Lock()
_READY_FILE = ".chm_ready"
# 只解这些：目录/索引、网页、txt 正文页、每本书的 page.js（页序与标题）。图片/样式/脚本不要
_EXTRACT_MASKS = ["*.hhc", "*.hhk", "*.htm", "*.html", "*.txt", "*/js/page.js"]

_WRITE_RE = re.compile(r"document\.write\s*\(\s*")
_ANCHOR_RE = re.compile(
    r"""<a\s+[^>]*?name\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))[^>]*>(.*?)(?=</a>|</b>|<p\b|<br\b|<div\b|$)""",
    re.I | re.S)
_PAGES_ENTRY_RE = re.compile(r"pages\[(\d+)\]\s*=\s*\[(.*?)\]\s*;", re.S)
_BLOCK_TAGS = {"p", "div", "br", "td", "tr", "li", "ul", "ol", "table", "h1", "h2", "h3", "h4", "h5", "h6",
               "blockquote", "pre", "section", "article"}
_HEAD_TAGS = ("h1", "h2", "h3", "title")

# ---------------- 7-Zip 解包 + 缓存 ----------------


def _7z_path() -> str:
    """找 7z.exe：环境变量 CHM_7Z → 配置默认 → PATH。"""
    cands = [os.environ.get("CHM_7Z", ""), str(getattr(config, "CHM_7Z", "") or "")]
    for c in cands:
        if c and Path(c).is_file():
            return c
    for name in ("7z", "7za", "7zz"):
        hit = shutil.which(name)
        if hit:
            return hit
    raise RuntimeError(r"未找到 7-Zip（7z.exe）：请安装 7-Zip，或设置环境变量 CHM_7Z 指向 7z.exe")


def _cache_dir_for(p: Path) -> Path:
    h = hashlib.sha1(str(p.resolve()).lower().encode("utf-8")).hexdigest()[:12]
    return config.CHM_CACHE_DIR / f"chm_{h}"


def _extract(path: Path) -> Path:
    """把 CHM 里的文字文件解到缓存目录；缓存戳（大小+修改时间）对得上就直接复用。"""
    exe = _7z_path()
    st = path.stat()
    stamp = {"source": str(path), "size": st.st_size, "mtime": st.st_mtime}
    cache = _cache_dir_for(path)
    with _extract_lock:
        ready = cache / _READY_FILE
        if ready.is_file():
            try:
                if json.loads(ready.read_text(encoding="utf-8")) == stamp:
                    return cache
            except Exception:
                pass
        tmp = cache.with_name(f"{cache.name}.tmp{os.getpid()}")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True, exist_ok=True)
        cmd = [exe, "x", "-sccUTF-8", f"-o{tmp}", str(path), *_EXTRACT_MASKS, "-r", "-y", "-bso0", "-bsp0"]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=int(config.CHM_EXTRACT_TIMEOUT), creationflags=flags)
        except subprocess.TimeoutExpired:
            shutil.rmtree(tmp, ignore_errors=True)
            raise RuntimeError(f"7-Zip 解包 CHM 超时（>{config.CHM_EXTRACT_TIMEOUT} 秒）：{path.name}")
        if r.returncode != 0:
            err = (r.stderr or b"").decode("utf-8", errors="replace").strip()[-300:]
            shutil.rmtree(tmp, ignore_errors=True)
            raise RuntimeError(f"7-Zip 解包 CHM 失败（退出码 {r.returncode}）：{err or path.name}")
        (tmp / _READY_FILE).write_text(json.dumps(stamp, ensure_ascii=False), encoding="utf-8")
        if cache.exists():
            shutil.rmtree(cache, ignore_errors=True)
        os.replace(tmp, cache)
        return cache


# ---------------- 文本解码 / JS 片段 / HTML 转正文 ----------------


def _decode(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    for enc in ("utf-8", "gb18030", "big5"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("gb18030", errors="replace")


def _js_writes(src: str) -> list[str]:
    """按出现顺序取出 document.write('...') / ("...") 里的字符串字面量，还原常见转义。"""
    out: list[str] = []
    i, n = 0, len(src)
    while True:
        m = _WRITE_RE.search(src, i)
        if not m:
            break
        j = m.end()
        if j >= n or src[j] not in "'\"":
            i = m.end()
            continue
        q = src[j]
        j += 1
        buf: list[str] = []
        while j < n:
            ch = src[j]
            if ch == "\\" and j + 1 < n:
                nx = src[j + 1]
                if nx == "n":
                    buf.append("\n"); j += 2
                elif nx == "r":
                    buf.append("\r"); j += 2
                elif nx == "t":
                    buf.append("\t"); j += 2
                elif nx == "x" and j + 4 <= n:
                    try:
                        buf.append(chr(int(src[j + 2:j + 4], 16))); j += 4
                    except ValueError:
                        buf.append(nx); j += 2
                elif nx == "u" and j + 6 <= n:
                    try:
                        buf.append(chr(int(src[j + 2:j + 6], 16))); j += 6
                    except ValueError:
                        buf.append(nx); j += 2
                else:
                    buf.append(nx); j += 2
                continue
            if ch == q:
                break
            buf.append(ch)
            j += 1
        out.append("".join(buf))
        i = j + 1   # 结尾引号之后可能不是 ')'（字符串拼接等），从这继续找下一个 document.write
    return out


def _html_to_text(frag: str) -> str:
    """HTML 片段/整页 → 纯文本：块级元素换行，script/style 丢掉，套用 normalize_text 清洗。"""
    s = re.sub(r"^\s*<\?xml[^>]*\?>", "", (frag or "").strip(), count=1)
    if not s:
        return ""
    is_doc = bool(re.search(r"(?i)<html\b|<body\b", s[:4000]))
    try:
        doc = lxml_html.fromstring(s if is_doc else f"<html><body>{s}</body></html>")
    except Exception:
        doc = None
    if doc is None:
        # lxml 解不动时退回按标签剥
        t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", s)
        t = re.sub(r"(?i)</?(?:br|p|div|tr|li|h[1-6]|table)[^>]*>", "\n", t)
        t = re.sub(r"<[^>]+>", "", t)
        return normalize_text(_html.unescape(t))
    for bad in doc.xpath("//script|//style|//noscript"):
        bad.drop_tree()
    out: list[str] = []

    def walk(el) -> None:
        tag = el.tag.split("}")[-1].lower() if isinstance(el.tag, str) else ""
        if tag in _BLOCK_TAGS:
            out.append("\n")
        if el.text:
            out.append(el.text)
        for c in el:
            walk(c)
            if c.tail:
                out.append(c.tail)
            if isinstance(c.tag, str) and c.tag.split("}")[-1].lower() in _BLOCK_TAGS:
                out.append("\n")
        if tag in _BLOCK_TAGS:
            out.append("\n")

    body = doc.find(".//body")
    walk(body if body is not None else doc)
    return normalize_text(_html.unescape("".join(out)))


def _clean_title(s: str) -> str:
    """标题清洗：去标签、解实体、全角空格转半角并压空白（不做 normalize_text 的“汉字间空格删除”，
    否则“都市生活 爱吃窝边草”会被粘成一个词）。"""
    s = re.sub(r"<[^>]+>", "", s or "")
    s = _html.unescape(s).replace("\u3000", " ").replace("\xa0", " ")
    s = re.sub(r"[\u200b-\u200f\u2028\u2029]", "", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------- 书库模板（txt/ 页 + js/page.js） ----------------


def _natural_key(name: str) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _split_js_list(s: str) -> list[str]:
    """拆 JS 数组字面量里的字符串项（按逗号，引号内的逗号不算）。"""
    vals: list[str] = []
    cur: list[str] = []
    q = ""
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            if ch == "\\" and i + 1 < len(s):
                cur.append(s[i + 1]); i += 2; continue
            if ch == q:
                q = ""
            else:
                cur.append(ch)
        elif ch in "'\"":
            q = ch
        elif ch == ",":
            vals.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        vals.append(tail)
    return vals


def _page_js(book_dir: Path) -> list[dict]:
    """读 <书目录>/js/page.js 的 pages[...] 数组 → [{id, title, group}]（按数组下标排序）。"""
    p = book_dir / "js" / "page.js"
    if not p.is_file():
        return []
    try:
        src = _decode(p.read_bytes())
    except OSError:
        return []
    out: list[dict] = []
    for m in _PAGES_ENTRY_RE.finditer(src):
        vals = _split_js_list(m.group(2))
        if len(vals) < 2 or not vals[0]:
            continue
        out.append({"n": int(m.group(1)), "id": vals[0].strip(), "title": _clean_title(vals[1]),
                    "group": _clean_title(vals[3]) if len(vals) > 3 else ""})
    out.sort(key=lambda e: e["n"])
    return out


def _txt_page(path: Path) -> tuple[str, str]:
    """一页 txt：JS document.write 包着的 HTML（或直接 HTML / 纯文本）→ (页内标题, 正文)。"""
    try:
        src = _decode(path.read_bytes())
    except OSError:
        return "", ""
    if "document.write" in src:
        frag = "".join(_js_writes(src))
    elif re.search(r"<[a-zA-Z][^>]*>", src):
        frag = src
    else:
        return "", normalize_text(src)
    title = ""
    m = _ANCHOR_RE.search(frag[:2000])
    if m:
        title = _clean_title(m.group(4))
    body = _html_to_text(frag)
    t_norm = normalize_text(title)      # 正文走 normalize_text（会删汉字间空格），按同样的形态去掉开头重复的标题
    if t_norm and body.startswith(t_norm):
        body = body[len(t_norm):].lstrip()
    return title, body


def _txt_book_dirs(root: Path) -> list[Path]:
    """CHM 里所有带 txt/*.txt 的书目录，按相对路径排序（确定的章序）。"""
    books: list[Path] = []
    for d, dirs, _files in os.walk(root):
        if "txt" in dirs:
            td = Path(d) / "txt"
            try:
                if any(x.lower().endswith(".txt") for x in os.listdir(td)):
                    books.append(Path(d))
            except OSError:
                pass
    books.sort(key=lambda p: p.relative_to(root).as_posix())
    return books


def _parse_txt_book(book_dir: Path) -> list[dict]:
    td = book_dir / "txt"
    try:
        files = {p.stem: p for p in td.iterdir() if p.is_file() and p.suffix.lower() == ".txt"}
    except OSError:
        return []
    entries = _page_js(book_dir)
    order: list[tuple[str, str]] = []       # (txt 文件名主干, page.js 兜底标题)
    seen: set[str] = set()
    for e in entries:
        if e["id"] in files and e["id"] not in seen:
            fb = e["title"]
            if e["group"] and fb and e["group"] not in fb:
                fb = f"{e['group']} {fb}"
            order.append((e["id"], fb or e["group"]))
            seen.add(e["id"])
    for stem in sorted((s for s in files if s not in seen), key=_natural_key):
        order.append((stem, ""))

    chapters: list[dict] = []
    for pid, fb in order:
        p = files[pid]
        title, text = _txt_page(p)
        if not text.strip():
            continue
        if not title:
            title = fb or f"{book_dir.name} {pid}"
        # src = 这一页的 txt 文件绝对路径：library 落盘 chapter_src.json，读单章时直接读这一页，不用重新加载整本 chapters.json
        chapters.append({"index": len(chapters) + 1, "title": title[:60], "text": text, "src": str(p)})
    return chapters


# ---------------- 标准 HTML Help（.hhc 目录 + htm 页面） ----------------

_OBJ_RE = re.compile(r"<object\b[^>]*>(.*?)</object>", re.I | re.S)
_PARAM_TAG_RE = re.compile(r"<param\b[^>]*>", re.I)
_ATTR_RE = re.compile(r"""([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def _hhc_entries(hhc: Path) -> list[tuple[str, str]]:
    """解析 .hhc 里的 <OBJECT type="text/sitemap">：返回 [(Name, Local)]（保持目录顺序）。"""
    try:
        s = _decode(hhc.read_bytes())
    except OSError:
        return []
    out: list[tuple[str, str]] = []
    for om in _OBJ_RE.finditer(s):
        name = local = ""
        for pm in _PARAM_TAG_RE.finditer(om.group(1)):
            attrs = {}
            for am in _ATTR_RE.finditer(pm.group(0)):
                key = am.group(1).lower()
                val = next((g for g in am.groups()[1:] if g is not None), "")
                attrs[key] = val
            k = (attrs.get("name") or "").lower()
            if k == "name":
                name = attrs.get("value") or ""
            elif k == "local":
                local = attrs.get("value") or ""
        if name or local:
            out.append((_clean_title(name), local.strip()))
    return out


def _html_index(root: Path) -> dict[str, Path]:
    """相对路径（小写、'/' 分隔）→ 实际文件，解决 CHM 里 href 大小写/反斜杠不一致。"""
    idx: dict[str, Path] = {}
    for d, _dirs, files in os.walk(root):
        for f in files:
            if f.lower().endswith((".htm", ".html", ".xhtml")):
                p = Path(d) / f
                idx[p.relative_to(root).as_posix().lower()] = p
    return idx


def _page_title_from_html(raw: bytes) -> str:
    try:
        doc = lxml_html.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", _decode(raw), count=1))
    except Exception:
        return ""
    for tag in _HEAD_TAGS:
        el = doc.find(f".//{tag}")
        if el is not None:
            t = _clean_title("".join(el.itertext()))
            if t:
                return t
    return ""


def _parse_hhc(root: Path) -> list[dict]:
    """标准 CHM：按 .hhc 目录顺序，把每个 htm/html 页面抽成章节；相邻超短页并入上一章。"""
    hhcs = sorted(root.rglob("*.hhc"), key=lambda p: (-p.stat().st_size, str(p)))
    idx = _html_index(root)
    order: list[tuple[str, Path]] = []      # (目录标题, 页面文件)
    seen: set[str] = set()
    for hhc in hhcs[:1]:
        for name, local in _hhc_entries(hhc):
            loc = unquote(local.split("#", 1)[0].split("?", 1)[0]).replace("\\", "/").lstrip("/")
            while loc.startswith("./"):
                loc = loc[2:]
            if not loc.lower().endswith((".htm", ".html", ".xhtml")):
                continue
            key = loc.lower()
            p = idx.get(key)
            if p is None:
                cand = root / loc
                p = cand if cand.is_file() else None
            if p is None or key in seen:
                continue
            seen.add(key)
            order.append((name, p))

    if not order:
        # 没有 .hhc（或目录里没有页面链接）：退化为按文件名序遍历全部 html，跳过常见模板页
        skip = {"chapter.htm", "volume.htm", "readall.htm", "start.htm", "index.htm"}
        for key in sorted(idx, key=_natural_key):
            p = idx[key]
            if p.name.lower() in skip:
                continue
            order.append(("", p))

    chapters: list[dict] = []
    pending_title, pending_text = "", ""
    for name, p in order:
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        text = _html_to_text(_decode(raw))
        if len(text) < 20:
            continue
        title = name or _page_title_from_html(raw) or p.stem
        if len(text) < 200 and len(order) > 3:
            # 封面/版权/导航碎片：并入上一章，第一章之前的先攒着并入下一章
            if chapters:
                chapters[-1]["text"] += "\n" + text
            else:
                pending_text = (pending_text + "\n" + text).strip()
            continue
        if pending_text:
            text = pending_text + "\n" + text
            pending_text = ""
            if not title:
                title = pending_title
        chapters.append({"index": len(chapters) + 1, "title": _clean_title(title)[:60], "text": text})
    if pending_text and chapters:
        chapters[-1]["text"] += "\n" + pending_text
    return chapters


# ---------------- 入口 ----------------


def read_page(path: str | Path) -> tuple[str, str]:
    """读一个已解包 txt 页 → (页内标题, 正文)。供读单章走快速路径用（只读这一页，不碰 chapters.json）。"""
    return _txt_page(Path(path))


def parse(path: str | Path) -> list[dict]:
    """解析 CHM → [{"index", "title", "text"}]（章节按 CHM 内书目录顺序展开）。"""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"文件不存在: {p}")
    root = _extract(p)

    chapters: list[dict] = []
    books = _txt_book_dirs(root)
    for book in books:
        cat = book.relative_to(root).as_posix()   # 分类路径（顶层文件夹/子文件夹…），前端按它做分级预览
        for c in _parse_txt_book(book):
            c["cat"] = cat
            chapters.append(c)
    if chapters:
        # 多本书目录依次展开后统一连续编号
        for i, c in enumerate(chapters, 1):
            c["index"] = i
        return chapters

    chapters = _parse_hhc(root)
    if not chapters:
        raise ValueError("CHM 里没有解析出正文")
    for i, c in enumerate(chapters, 1):
        c["index"] = i
    return chapters