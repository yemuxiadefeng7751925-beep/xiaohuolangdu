"""情绪标注输出的 JSON 提取与修复 + 归一成 {"text", "emotion"} 两字段。
JSON 修复链沿用原项目（Alexandria MIT 的 clean_json_string / repair_json_array 思路）。"""
import json
import re

from . import config

_THINK_RE = re.compile(r"<(think|thinking|reasoning|reflection)>[\s\S]*?</\1>|<(think|thinking|reasoning|reflection)>[\s\S]*$")


def _is_string_end(text: str, i: int) -> bool:
    """text[i] 是未转义的 ASCII 双引号：看后面第一个非空白字符判断它是 JSON 字符串结束引号还是正文里的裸引号。
    小说原文里常有 `“啪啪"直响` 这种中文左引号配英文右引号，模型照抄进 JSON 字符串后会把字符串提前截断。"""
    j = i + 1
    n = len(text)
    while j < n and text[j] in " \t\r\n":
        j += 1
    return j >= n or text[j] in ",}]:"


def _escape_stray_quotes(js: str) -> str:
    """把 JSON 字符串内部未转义的 ASCII 双引号转成 \\"，让 json.loads 能完整解析。"""
    out: list[str] = []
    in_str = False
    i, n = 0, len(js)
    while i < n:
        ch = js[i]
        if in_str:
            if ch == "\\":
                out.append(ch)
                if i + 1 < n:
                    out.append(js[i + 1])
                    i += 2
                    continue
            elif ch == '"':
                if _is_string_end(js, i):
                    out.append(ch)
                    in_str = False
                else:
                    out.append('\\"')
            else:
                out.append(ch)
        else:
            if ch == '"':
                in_str = True
            out.append(ch)
        i += 1
    return "".join(out)


def extract_json_text(text: str) -> str | None:
    text = _THINK_RE.sub("", text or "")
    if "```" in text:
        m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if m:
            text = m.group(1).strip()
    start = text.find("[")
    if start == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    end = -1
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"' and _is_string_end(text, i):
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end == -1:
        # 被 max_tokens 截断：退到最后一个完整对象（上层还会按覆盖率拦下来重试）
        last = text.rfind("},")
        if last > start:
            return text[start:last + 1] + "]"
        last = text.rfind("}")
        if last > start:
            return text[start:last + 1] + "]"
        return None
    return text[start:end]


def _fix_control_chars(s: str) -> str:
    """字符串字面量里的裸换行/制表符转义掉（模型常犯）。"""
    def repl(m):
        return m.group(0).replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    return re.sub(r'"[^"\\]*(?:\\.[^"\\]*)*"', repl, s)


def _salvage_objects(s: str) -> list[dict]:
    """逐个抠出完整的 {...} 对象，容忍缺逗号、尾逗号、单引号等。"""
    out: list[dict] = []
    for m in re.finditer(r"\{[^{}]*\}", s, re.DOTALL):
        candidate = m.group(0)
        candidate = candidate.replace("'", '"') if '"' not in candidate else candidate
        candidate = re.sub(r",\s*}", "}", candidate)
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                out.append(obj)
        except Exception:
            continue
    return out


def parse_entries(text: str) -> list[dict] | None:
    js = extract_json_text(text)
    if not js:
        return None
    js = _escape_stray_quotes(js)
    candidates = [js, _fix_control_chars(js)]
    for c in candidates:
        try:
            data = json.loads(c)
            if isinstance(data, list):
                entries = [e for e in data if isinstance(e, dict)]
                if entries:
                    return entries
        except Exception:
            pass
    fixed = re.sub(r"\}\s*\{", "},\n{", js)
    for c in (fixed, _fix_control_chars(fixed), re.sub(r",\s*\]", "]", fixed)):
        try:
            data = json.loads(c)
            if isinstance(data, list):
                entries = [e for e in data if isinstance(e, dict)]
                if entries:
                    return entries
        except Exception:
            pass
    salvaged = _salvage_objects(_fix_control_chars(js))
    return salvaged or None


def _clean_emotion(raw) -> str:
    s = str(raw or "")
    s = re.sub(r"[“”\"'「」『』（）()。，,；;：:!！?？\s]+", "", s)
    s = s[:6].strip()
    return s or config.DEFAULT_EMOTION


def _strip_orphan_quotes(text: str) -> str:
    """去掉没有对应左引号的孤立右引号（模型照抄 `“啊……”虽说` 后外层左引号被剥掉，留下 `啊……”虽说`）。"""
    out: list[str] = []
    depth = 0
    for ch in text:
        if ch == "“":
            depth += 1
            out.append(ch)
        elif ch == "”":
            if depth > 0:
                depth -= 1
                out.append(ch)
        else:
            out.append(ch)
    return "".join(out)


def _plain_key(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text or "")


def normalize_entries(entries: list[dict]) -> list[dict]:
    """统一成 [{"text", "emotion"}]，丢掉空条目。
    - 文本去掉外层成对引号（对白朗读时不读引号），其余逐字保留；
    - 相邻的重复条目（模型把已包含在前一条里的短句又单独列了一遍）只保留前一条；
    - 相邻两条 emotion 相同且都不长时合并成一条，避免碎成单字。"""
    lines: list[dict] = []
    for e in entries:
        text = str(e.get("text") or e.get("content") or e.get("sentence") or "").strip()
        if text[:1] in "“「『\"":
            text = text.strip("“”「」『』\"'").strip()
        text = _strip_orphan_quotes(text)
        if not text:
            continue
        emotion = _clean_emotion(e.get("emotion") or e.get("instruct") or e.get("语气") or e.get("tone"))
        lines.append({"text": text, "emotion": emotion})

    deduped: list[dict] = []
    for ln in lines:
        k = _plain_key(ln["text"])
        if deduped and 0 < len(k) <= 14 and k in _plain_key(deduped[-1]["text"]):
            continue  # 相邻重复：前一条已经读过这句，保留前一条
        deduped.append(ln)

    merged: list[dict] = []
    for ln in deduped:
        if (merged and merged[-1]["emotion"] == ln["emotion"]
                and len(merged[-1]["text"]) + len(ln["text"]) <= 240):
            prev = merged[-1]["text"]
            sep = "" if prev[-1:] in "。！？!?…，、；：”」』）)" else "。"
            merged[-1]["text"] = prev + sep + ln["text"]
        else:
            merged.append(ln)
    return merged