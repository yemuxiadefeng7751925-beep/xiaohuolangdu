"""情绪标注输出的 JSON 提取与修复 + 归一成 {"text", "emotion"} 两字段。
JSON 修复链沿用原项目（Alexandria MIT 的 clean_json_string / repair_json_array 思路）。"""
import json
import re

from . import config
from .textutil import _rough_split, has_speakable, partition_clauses, split_clauses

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


def _split_text_to_limit(text: str, max_len: int) -> list[str]:
    """把单条文本按句末标点切成 <= max_len 的朗读块。
    只有单个句子本身超限时才退到逗号/顿号/分号分句；单个分句仍超限则整句保留，绝不从句中硬切。"""
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_len:
        return [text]
    out: list[str] = []
    cur = ""
    for sent in _rough_split(text):
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > max_len:
            if cur:
                out.append(cur)
                cur = ""
            clauses = split_clauses(sent)
            if len(clauses) > 1:
                out.extend(partition_clauses(clauses, max_len))
            else:
                out.append(sent)  # 单个分句无法再拆：整句保留，宁可不硬切
            continue
        if cur and len(cur) + len(sent) > max_len:
            out.append(cur)
            cur = sent
        else:
            cur += sent
    if cur:
        out.append(cur)
    return out


def _join_read_text(prev: str, nxt: str) -> str:
    """拼接两个完整句条：前一条已有句读/停顿标点就不再插入，否则补句号。"""
    sep = "" if prev[-1:] in "。！？!?…，、；：”」』）)" else "。"
    return prev + sep + nxt


def _dominant_emotion(parts: list[tuple[str, str]]) -> str:
    """按各段实词字数投票取主情绪；同票取先出现的，避免整块情绪被一个短叹词带跑。"""
    scores: dict[str, int] = {}
    for txt, emo in parts:
        key = emo or config.DEFAULT_EMOTION
        scores[key] = scores.get(key, 0) + max(1, len(_plain_key(txt)))
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else config.DEFAULT_EMOTION


def _coalesce_lines(lines: list[dict], max_len: int) -> list[dict]:
    """把相邻朗读条合并成目标粒度（默认上限 800 字），不跨过 max_len。
    模型仍吐碎条时，这一步确定性兜底；情绪取合并块里字数占主导的那一个。"""
    out: list[dict] = []
    cur_text = ""
    cur_parts: list[tuple[str, str]] = []

    def flush():
        nonlocal cur_text, cur_parts
        if cur_text:
            out.append({"text": cur_text, "emotion": _dominant_emotion(cur_parts)})
        cur_text = ""
        cur_parts = []

    for ln in lines:
        emo = ln.get("emotion") or config.DEFAULT_EMOTION
        for part in _split_text_to_limit(str(ln.get("text") or ""), max_len):
            if not cur_text:
                cur_text = part
                cur_parts = [(part, emo)]
                continue
            cand = _join_read_text(cur_text, part)
            if len(cand) <= max_len:
                cur_text = cand
                cur_parts.append((part, emo))
            else:
                flush()
                cur_text = part
                cur_parts = [(part, emo)]
    flush()
    return out


def normalize_entries(entries: list[dict]) -> list[dict]:
    """统一成 [{"text", "emotion"}]，清理碎条并按 800 字级合并。
    - 文本去掉外层成对引号（对白朗读时不读引号），其余逐字保留；
    - 相邻的重复条目（模型把已包含在前一条里的短句又单独列了一遍）只保留前一条；
    - 先修冒号悬空/纯标点碎片，再把相邻条目合并到 NORMALIZE_MERGE_MAX（默认 800）；
    - 超过上限的条只在句末标点处拆，绝不从句中硬切。"""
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

    polished = _polish_annotation_lines(deduped)
    max_len = max(1, int(config.NORMALIZE_MERGE_MAX))
    merged = _coalesce_lines(polished, max_len)
    return _polish_annotation_lines(merged)


def _polish_annotation_lines(lines: list[dict]) -> list[dict]:
    """模型标注后的确定性兜底，保证交给 TTS 的条目是完整句子：
    - “小阿姨：”这种冒号结尾片段必须和下一句对白合并，情绪取说出来的那句话；
    - 纯标点/纯省略号条目不单独标情绪、不单独成条；
    - 去掉最后仍悬空的冒号。"""
    # 先丢掉纯标点/纯省略号条目：否则“小阿姨：”后面紧跟一条“.....”时，
    # 冒号会错误并到标点上，真正的对白反而接不上；纯标点也不该单独占一条朗读。
    lines = [ln for ln in lines if has_speakable(str(ln.get("text") or "").strip())]
    merged: list[dict] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        txt = str(ln.get("text") or "").strip()
        if re.search(r"[：:]+[”’\"'」』）)]*$", txt):
            prefix = re.sub(r"[：:]+[”’\"'」』）)]*$", "", txt).strip()
            if i + 1 < len(lines):
                nxt = lines[i + 1]
                nt = str(nxt.get("text") or "").strip()
                combined = f"{prefix}：{nt}" if prefix and nt else (prefix or nt)
                lines[i + 1] = {"text": combined,
                                "emotion": nxt.get("emotion") or ln.get("emotion") or config.DEFAULT_EMOTION}
                i += 1
                continue
            txt = prefix
            ln = {"text": txt, "emotion": ln.get("emotion") or config.DEFAULT_EMOTION}
        merged.append(ln)
        i += 1
    out: list[dict] = []
    for ln in merged:
        txt = re.sub(r"[：:]+[”’\"'」』）)]*$", "", str(ln.get("text") or "")).strip()
        if txt and has_speakable(txt):
            out.append({"text": txt, "emotion": ln.get("emotion") or config.DEFAULT_EMOTION})
    return out