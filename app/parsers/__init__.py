"""书籍解析：TXT / EPUB / CHM → 章节列表 [{"index", "title", "text"}]。"""
from pathlib import Path

from . import chm, epub, txt
from ..textutil import strip_promo_lines

SUPPORTED = {".txt", ".epub", ".chm"}
PARSER_VER = 2   # 2: 解析时清理整行推广链接/站点公告（新书与未标注的旧书自动重新解析）


def parse_book(path: str | Path) -> dict:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".txt":
        chapters = txt.parse(p)
        title = p.stem
    elif ext == ".epub":
        chapters = epub.parse(p)
        title = p.stem
    elif ext == ".chm":
        chapters = chm.parse(p)
        title = p.stem
    else:
        raise ValueError(f"不支持的文件类型: {ext}")
    # 推广链接/站点公告在进分块、情绪标注、TTS 之前统一清掉（TXT 与 EPUB 都走这里）
    for c in chapters:
        c["text"] = strip_promo_lines(c["text"])
    chapters = [c for c in chapters if c["text"].strip()]
    for i, c in enumerate(chapters, 1):
        c["index"] = i
    return {"title": title, "ext": ext, "chapters": chapters}