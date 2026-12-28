"""TXT 小说解析：编码探测 + 章节标题识别；无章节标题时按段落体量切节。"""
import re
from pathlib import Path

from ..textutil import normalize_text, read_text_file

_CN_NUM = r"[0-9０-９零一二三四五六七八九十百千万两〇]{1,10}"
_RE_CHAPTER = re.compile(rf"^第\s*{_CN_NUM}\s*[章节回卷集部篇幕][\s:：、.\-—]?.*$")
_RE_SPECIAL = re.compile(r"^(序章|序言|楔子|引子|前言|尾声|后记|番外|终章|终曲|附录|简介|内容简介|作者的话|作品相关)([\s:：、.\-—].*)?$")
_RE_JUAN = re.compile(rf"^[卷部]\s*{_CN_NUM}([\s:：、.\-—].*)?$")
_RE_NUM = re.compile(r"^\d{1,4}\s*[、.．]\s*\S.{0,24}$")
_BAD_TAIL = "。！？，；,;.!?"


def looks_like_heading(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 40:
        return False
    if s[-1] in _BAD_TAIL:
        return False
    if _RE_CHAPTER.match(s) or _RE_SPECIAL.match(s) or _RE_JUAN.match(s):
        return True
    # “1、xxx”这类编号标题只在行很短且不含句读时认
    if _RE_NUM.match(s) and not re.search(r"[，。！？；]", s):
        return True
    return False


def _pseudo_split(paras: list[str], lo: int = 6000, hi: int = 9000) -> list[dict]:
    """没有章节标题的书：按段落累计 6000~9000 字切一节。"""
    chapters: list[dict] = []
    buf: list[str] = []
    size = 0

    def flush():
        nonlocal buf, size
        if buf:
            chapters.append({"index": len(chapters) + 1, "title": f"第{len(chapters) + 1}节", "text": "\n".join(buf)})
            buf = []
            size = 0

    for p in paras:
        buf.append(p)
        size += len(p)
        if size >= hi or (size >= lo and len(p) < 200):
            flush()
    flush()
    return chapters


def parse(path: str | Path) -> list[dict]:
    text = read_text_file(str(path))
    lines = text.split("\n")
    chapters: list[dict] = []
    cur_title: str | None = None
    cur_lines: list[str] = []

    def flush():
        nonlocal cur_lines
        body = "\n".join(cur_lines).strip()
        if body and len(body) >= 20:
            title = cur_title or "前言"
            chapters.append({"index": len(chapters) + 1, "title": title[:60], "text": body})
        cur_lines = []

    for ln in lines:
        if looks_like_heading(ln):
            flush()
            cur_title = ln.strip()
        else:
            cur_lines.append(ln.rstrip())
    flush()

    headings = sum(1 for c in chapters if c["title"] != "前言")
    if headings < 2:
        paras = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
        return _pseudo_split(paras)

    # 去掉只含书名/广告的极短章（<20 字已在 flush 丢弃）；标题里若带换行已截断
    return chapters