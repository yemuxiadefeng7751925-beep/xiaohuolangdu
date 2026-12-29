"""EPUB 解析：zip + OPF spine 顺序 + lxml 提正文。不引入 ebooklib，lxml 已在依赖里。"""
import posixpath
import re
import zipfile
from pathlib import Path

from lxml import etree, html

from ..textutil import normalize_text

NS = {
    "c": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "h": "http://www.w3.org/1999/xhtml",
}
_BLOCK_TAGS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre", "tr", "section"}


def _read(zf: zipfile.ZipFile, name: str) -> bytes | None:
    try:
        return zf.read(name)
    except KeyError:
        return None


def _html_to_text(raw: bytes) -> tuple[str, str]:
    """返回 (first_heading, 正文)。按块级元素换行，保留段落。"""
    # 很多 EPUB 的 XHTML 带 <?xml version="1.0" encoding="utf-8"?>；把它解码成 str 再交给 lxml.html 会抛
    # ValueError（Unicode strings with encoding declaration are not supported），以前被 except 吞掉后整章变空。
    # 先去掉 BOM 和 XML 声明再解析，正常 XHTML 和带声明的 EPUB 都能提取正文。
    src = raw.decode("utf-8-sig", errors="replace")
    src = re.sub(r"^\s*<\?xml[^>]*\?>", "", src, count=1)
    try:
        doc = html.fromstring(src)
    except Exception:
        doc = html.fromstring("<html><body></body></html>")
    for bad in doc.xpath("//script|//style"):
        bad.drop_tree()
    first_heading = ""
    for tag in ("h1", "h2", "h3", "title"):
        el = doc.find(f".//{tag}")
        if el is not None and (el.text or "").strip():
            first_heading = "".join(el.itertext()).strip()
            break
    lines: list[str] = []
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.split("}")[-1].lower()
        if tag == "br":
            lines.append("")
        elif tag in _BLOCK_TAGS:
            txt = "".join(el.itertext()).strip()
            # div/section 常包着子块，会重复；有子块元素就只在它是叶子时取文本
            children = [c for c in el if isinstance(c.tag, str) and c.tag.split("}")[-1].lower() in _BLOCK_TAGS]
            if children:
                continue
            if txt:
                lines.append(txt)
        elif tag in ("body",):
            direct = (el.text or "").strip()
            if direct:
                lines.append(direct)
    text = normalize_text("\n".join(lines))
    return first_heading, text


def parse(path: str | Path) -> list[dict]:
    chapters: list[dict] = []
    with zipfile.ZipFile(str(path)) as zf:
        cont = _read(zf, "META-INF/container.xml")
        if cont is None:
            raise ValueError("EPUB 缺少 META-INF/container.xml")
        root = etree.fromstring(cont)
        rootfile = root.xpath("//c:rootfile/@full-path", namespaces=NS)
        if not rootfile:
            raise ValueError("EPUB container 中没有 rootfile")
        opf_path = rootfile[0]
        opf_dir = posixpath.dirname(opf_path)
        opf = etree.fromstring(_read(zf, opf_path))
        manifest: dict[str, tuple[str, str]] = {}
        for item in opf.xpath("//opf:manifest/opf:item", namespaces=NS):
            href = item.get("href") or ""
            full = posixpath.normpath(posixpath.join(opf_dir, href)) if opf_dir else posixpath.normpath(href)
            manifest[item.get("id") or ""] = (full, (item.get("media-type") or "").lower())
        order = [it.get("idref") for it in opf.xpath("//opf:spine/opf:itemref", namespaces=NS) if it.get("idref")]

        for idx, idref in enumerate(order, 1):
            full, mt = manifest.get(idref or "", ("", ""))
            if not full or not (mt in ("application/xhtml+xml", "text/html") or full.lower().endswith((".xhtml", ".html", ".htm"))):
                continue
            raw = _read(zf, full)
            if raw is None:
                continue
            heading, text = _html_to_text(raw)
            if not text.strip():
                continue
            chapters.append({"index": len(chapters) + 1, "title": (heading or f"第{len(chapters) + 1}节")[:60], "text": text})

    # 相邻超短节（<200 字，常见于封面/目录/版权页碎片）并入下一节或上一节
    merged: list[dict] = []
    pending_title = ""
    pending_text = ""
    for c in chapters:
        if len(c["text"]) < 200 and len(chapters) > 3:
            if merged:
                merged[-1]["text"] += "\n" + c["text"]
            elif not pending_text:
                pending_text = c["text"]
            continue
        if pending_text:
            c = {**c, "text": pending_text + "\n" + c["text"]}
            pending_text = ""
        merged.append(c)
    for i, c in enumerate(merged, 1):
        c["index"] = i
    return merged