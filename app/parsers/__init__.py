"""书籍解析：TXT / EPUB / CHM → 章节列表 [{"index", "title", "text"}]。"""
from pathlib import Path

from . import chm, epub, txt
from ..textutil import strip_promo_lines

SUPPORTED = {".txt", ".epub", ".chm"}
PARSER_VER = 3   # 3: 标准 CHM(.hhc) 保留原生 UL 树层级 cat（逐层浏览）；txt/EPUB 不变（2: 清理推广行）
CHM_NAV_VER = 3  # 3: 模板标题恢复支持整行尖括号排版标题（< 二. 筠梦> → 二. 筠梦），不再被 _clean_title 剥空；其余同 2；只迁移无情绪稿的 CHM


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
    # 标准 CHM(.hhc) 的目录层级要严格对齐源树，文件夹内不再按标题前缀二次分组；带 src 的是书库模板 txt 页（按文件夹分组）
    tree_group = True
    if ext == ".chm":
        tree_group = any(c.get("src") for c in chapters)
    return {"title": title, "ext": ext, "chapters": chapters, "tree_group": tree_group}