"""书籍解析：TXT / EPUB → 章节列表 [{"index", "title", "text"}]。"""
from pathlib import Path

from . import epub, txt

SUPPORTED = {".txt", ".epub"}


def parse_book(path: str | Path) -> dict:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".txt":
        chapters = txt.parse(p)
        title = p.stem
    elif ext == ".epub":
        chapters = epub.parse(p)
        title = p.stem
    else:
        raise ValueError(f"不支持的文件类型: {ext}")
    chapters = [c for c in chapters if c["text"].strip()]
    for i, c in enumerate(chapters, 1):
        c["index"] = i
    return {"title": title, "ext": ext, "chapters": chapters}