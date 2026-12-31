"""纯程序切段（不调用任何模型）：清洗 → 句子识别 → 切段 → 校验。

口径：
- 清洗层只删除明确的章首标题、作者/来源行、推广语/站点广告、页眉页脚和乱码行，
  保留小说正文、对白和原始措辞；每条删除都记录行号、命中规则和原文片段。
- 句子识别层只记录完整句与自然停顿位置，不改写、不规范化标点。
- 切段层先保留自然段并组合相邻完整句；完整句短段允许独立成段；
  只有超过 GPT_SEG_MAX 的完整句才按逗号、顿号、分号等自然停顿拆，
  没有可用自然停顿或单个分句超限时才做均衡硬切。
- 校验层检查每段长度、切点合法性，以及所有段拼接后与清洗后正文逐字一致；
  任何校验失败抛 SegValidationError，调用方必须停止任务，不得带病继续。
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from dataclasses import dataclass

from . import config
from .textutil import _strip_inline_promo, is_promo_line

SEG_VER = 2
_SENT_END_PUNCT = "。！？!?…┅⋯"
_NATURAL_PAUSE_PUNCT = "，、；：,;:—┅⋯"
_CLOSE_PUNCT = "”’」』\"'）)】》"
_OPEN_QUOTE = "“「『\"'‘"


class SegValidationError(RuntimeError):
    """切段校验失败：上层必须停止任务，不能输出未经校验的结果。"""


def _nws(s: str) -> str:
    return re.sub(r"\s", "", s or "")


_DEFAULT_TYPO_FIXES: tuple[tuple[str, str], ...] = (
    ("嘺喘", "娇喘"),
    ("嘅喘", "娇喘"),
)


def fix_context_typos(s: str) -> str:
    """明确的上下文错字表（非模型、表内确定替换），幂等；不做任何猜测性改写。"""
    rules = list(_DEFAULT_TYPO_FIXES) + list(getattr(config, "GPT_TYPO_FIXES", ()) or ())
    uniq: dict[str, str] = {}
    for bad, good in rules:
        if bad and good and bad != good:
            uniq.setdefault(bad, good)
    out = s or ""
    for bad, good in sorted(uniq.items(), key=lambda kv: len(kv[0]), reverse=True):
        if bad in out:
            out = out.replace(bad, good)
    return out


def _nlen(s: str) -> int:
    return len(_nws(s))


def _typo_rules_sig() -> str:
    rules = list(_DEFAULT_TYPO_FIXES) + list(getattr(config, "GPT_TYPO_FIXES", ()) or ())
    uniq: dict[str, str] = {}
    for bad, good in rules:
        if bad and good and bad != good:
            uniq.setdefault(bad, good)
    return "|".join(f"{b}=>{g}" for b, g in sorted(uniq.items()))


def content_sha1(text: str) -> str:
    """清洗正文的内容指纹（忽略空白，可与切段行拼接结果互相复核）。"""
    return hashlib.sha1(_nws(text).encode("utf-8")).hexdigest()


def seg_fingerprint(clean_text: str, hi: int | None = None, lo: int | None = None) -> str:
    """切段指纹：版本 + 切段参数 + 块参数 + 错字表 + 清洗正文内容。"""
    hi = int(config.GPT_SEG_MAX if hi is None else hi)
    lo = int(config.GPT_SEG_MIN if lo is None else lo)
    base = (f"v{SEG_VER}|hi={hi}|lo={lo}|bt={int(config.GPT_BLOCK_TARGET)}|"
            f"bm={int(config.GPT_BLOCK_MAX)}|typo={_typo_rules_sig()}")
    return hashlib.sha1((base + "|" + _nws(clean_text)).encode("utf-8")).hexdigest()


# ---------------- 清洗层 ----------------
_META_LINE_RE = re.compile(
    r"^(?:作\s*者|来\s*源|出\s*处|录\s*入|录\s*入\s*者|扫\s*描|校\s*对|整\s*理|排\s*版|译\s*者|责\s*编|免责声明|OCR)"
    r"\s*[:：]\s*\S.{0,80}$",
    re.I,
)
_META_BARE_RE = re.compile(r"^(?:作者|来源|出处|录入|扫描|校对|整理|OCR)\s*$", re.I)
_HEAD_SHAPE_RE = re.compile(
    r"^(?:第[0-9０-９一二三四五六七八九十百千万零〇两]+[篇章节卷回集部幕]|[^\n]{1,18}[篇章节卷回](?:\s*[：:].{0,20})?$)"
)
_HEAD_SENT_PUNCT = set("。！？!?；;…，,、")
_PAGE_LINE_RE = re.compile(
    r"^(?:[\s\-—–=_·•]*\d{1,4}[\s\-—–=_·•]*"
    r"|第\s*\d+\s*页(?:\s*[/／,，]?\s*共?\s*\d+\s*页)?"
    r"|共\s*\d+\s*页\s*第\s*\d+\s*页"
    r"|page\s+\d+(?:\s*(?:of|/)\s*\d+)?)$",
    re.I,
)
_NAV_LINE_RE = re.compile(
    r"^(?:(?:上一章|下一章|上一页|下一页|返回目录|回目录|章节目录|目录|加入书签|加入书架|投推荐票|返回书页)"
    r"(?:[\s|｜/·•\-—]+|$))+$"
)
_END_MARK_RE = re.compile(r"^[（(【\[]?\s*(?:本章完|本章结束|未完待续|全书完|本文完)\s*[）)】\]]?$")
_MOJIBAKE_RE = re.compile(r"锟斤拷|锟洁拷|锟斤|烫烫烫+|屯屯屯+|Ã.|Â.|â€|ï»¿")
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _title_keys(title: str | None) -> tuple[str, ...]:
    if not title:
        return ()
    keys = {_nws(title)}
    for part in re.split(r"\s+", title.strip()):
        keys.add(_nws(part))
    return tuple(sorted((k for k in keys if len(k) >= 2), key=len, reverse=True))


def _is_head_title(line: str, keys: tuple[str, ...]) -> bool:
    t = line.strip()
    tn = _nws(t)
    if not tn or len(tn) > 40:
        return False
    if len(tn) >= 3:
        for k in keys:
            if tn == k or k.endswith(tn) or k.startswith(tn):
                return True
    if len(tn) <= 30 and not any(ch in _HEAD_SENT_PUNCT for ch in t):
        if _HEAD_SHAPE_RE.match(tn):
            return True
    return False


def is_header_footer_line(line: str) -> bool:
    s = (line or "").strip()
    if not s or len(s) > 60:
        return False
    return bool(_PAGE_LINE_RE.match(s) or _NAV_LINE_RE.match(s) or _END_MARK_RE.match(s))


def is_garbled_line(line: str) -> bool:
    s = (line or "").strip()
    if not s:
        return False
    if "\ufffd" in s or _MOJIBAKE_RE.search(s) or _CTRL_RE.search(s):
        return True
    content = sum(1 for ch in s if unicodedata.category(ch)[0] in ("L", "N"))
    if content == 0:
        return True  # 整行只有标点/装饰符号，没有可朗读正文
    bad = sum(1 for ch in s
              if unicodedata.category(ch) in ("Cc", "Cf", "Co", "Cs", "So") or ch in "□■▣▤▥▦▧▨▩")
    return bad >= 4 and bad / len(s) >= 0.6


def _is_continuation_line(line: str) -> bool:
    """上一行末尾没有以句末/停顿标点收尾：下一行是同一句的续行。
    末尾有右引号时看引号前最后一个有效字符，避免把“吱吱”\n的声响 这类引号内短词误当完整句。"""
    s = (line or "").rstrip()
    if not s:
        return False
    if s[-1] in _SENT_END_PUNCT or s[-1] in _NATURAL_PAUSE_PUNCT:
        return False
    k = len(s) - 1
    while k >= 0 and s[k] in _CLOSE_PUNCT:
        k -= 1
        while k >= 0 and s[k].isspace():
            k -= 1
    if k < 0:
        return False
    return s[k] not in _SENT_END_PUNCT and s[k] not in _NATURAL_PAUSE_PUNCT


def merge_continuation_lines(lines: list[str]) -> list[str]:
    """把被硬换行截断的同一句续行直接合并（不加分隔符），保留真正以标点收尾的段落边界。"""
    merged: list[str] = []
    for raw in lines or []:
        line = (raw or "").strip()
        if not line:
            continue
        if merged and _is_continuation_line(merged[-1]):
            merged[-1] += line
        else:
            merged.append(line)
    return merged


def clean_chapter(text: str, title: str | None = None, head: bool = True) -> dict:
    """清洗一章原文；返回 {text, removed, typo_fixed}。
    removed 每条：{line, rule, text, after?}，记录删除内容与命中规则。"""
    removed: list[dict] = []
    kept: list[str] = []
    at_head = bool(head)
    keys = _title_keys(title)
    raw_text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    for lineno, raw in enumerate(raw_text.split("\n"), 1):
        line = raw.strip()
        if not line:
            continue
        rule = ""
        if _META_LINE_RE.match(line) or _META_BARE_RE.match(line):
            rule = "作者/来源标记行"
        elif at_head and _is_head_title(line, keys):
            rule = "章首标题"
        elif is_header_footer_line(line):
            rule = "页眉页脚"
        elif is_garbled_line(line):
            rule = "乱码行"
        elif is_promo_line(line):
            rule = "推广/站点广告"
        else:
            cleaned = _strip_inline_promo(line)
            if cleaned != line:
                if not cleaned.strip() or is_promo_line(cleaned):
                    rule = "推广/站点广告"
                else:
                    removed.append({"line": lineno, "rule": "句内推广片段", "text": line, "after": cleaned})
                    kept.append(cleaned)
                    at_head = False
                    continue
        if rule:
            removed.append({"line": lineno, "rule": rule, "text": line})
            continue
        kept.append(line)
        at_head = False
    kept = merge_continuation_lines(kept)
    out = "\n".join(kept)
    # 明确上下文错字表（非模型、表内确定替换）沿用既有项目规则
    fixed = fix_context_typos(out)
    return {"text": fixed, "removed": removed, "typo_fixed": fixed != out}


# ---------------- 句子识别层 ----------------
def _is_sentence_end_at(s: str, i: int) -> bool:
    if i < 0 or i >= len(s):
        return False
    ch = s[i]
    if ch in _SENT_END_PUNCT:
        return True
    if ch == ".":
        prev_ch = s[i - 1] if i > 0 else ""
        next_ch = s[i + 1] if i + 1 < len(s) else ""
        return not (prev_ch.isdigit() and next_ch.isdigit())
    return False


def sentence_spans(s: str) -> list[tuple[int, int]]:
    """按句末标点（含紧跟的右引号/右括号）记录完整句的原文区间 [start, end)。"""
    spans: list[tuple[int, int]] = []
    n = len(s)
    start = 0
    i = 0
    while i < n:
        if s[i] == "\n":
            # 硬换行只有在上一行已用句末/停顿标点收尾时才是段落边界；句内硬换行按普通空白跳过
            k = i - 1
            while k >= 0 and s[k] in " \t":
                k -= 1
            pk = k
            while pk >= 0 and s[pk] in _CLOSE_PUNCT:
                pk -= 1
                while pk >= 0 and s[pk] in " \t":
                    pk -= 1
            if pk >= 0 and (_is_sentence_end_at(s, pk) or s[pk] in _NATURAL_PAUSE_PUNCT):
                j = i + 1
                while j < n and s[j].isspace():
                    j += 1
                spans.append((start, j))
                start = j
                i = j
                continue
            i += 1
            continue
        if _is_sentence_end_at(s, i):
            j = i + 1
            while j < n and (_is_sentence_end_at(s, j) or s[j] in _CLOSE_PUNCT or s[j].isspace()):
                j += 1
            spans.append((start, j))
            start = j
            i = j
            continue
        i += 1
    if start < n:
        spans.append((start, n))
    return spans


def _pause_cut_at(s: str, i: int) -> int | None:
    """若 s[i] 是可用的自然停顿标点，返回切点下标（含紧跟右引号）；否则 None。
    冒号后紧跟对白引号时不作切点，避免切出悬空说话人提示。"""
    if i < 0 or i >= len(s) or s[i] not in _NATURAL_PAUSE_PUNCT:
        return None
    j = i + 1
    while j < len(s) and s[j] in _CLOSE_PUNCT:
        j += 1
    if s[i] in "：:":
        k = j
        while k < len(s) and s[k].isspace():
            k += 1
        if k < len(s) and s[k] in _OPEN_QUOTE:
            return None
    return j


def natural_pause_cuts(s: str, start: int = 0, end: int | None = None) -> list[int]:
    end = len(s) if end is None else end
    out: list[int] = []
    i = start
    while i < end:
        cut = _pause_cut_at(s, i)
        if cut is not None and start < cut < end:
            out.append(cut)
        i += 1
    return out


@dataclass(frozen=True)
class SentenceInfo:
    start: int
    end: int
    text: str
    length: int
    pauses: list[int]


def identify_sentences(paragraph: str) -> list[SentenceInfo]:
    out: list[SentenceInfo] = []
    for a, b in sentence_spans(paragraph):
        text = paragraph[a:b].strip()
        if not _nlen(text):
            continue
        pauses = natural_pause_cuts(paragraph, a, b)
        out.append(SentenceInfo(a, b, text, _nlen(text), pauses))
    return out


# ---------------- 切段层 ----------------
def _hard_parts(s: str, hi: int) -> list[str]:
    """均衡硬切：按非空白字符数均分为不超过 hi 的最少段数；保留切片内原始空白。"""
    total = _nlen(s)
    if total <= hi:
        return [s]
    pos = [i for i, ch in enumerate(s) if not ch.isspace()]
    m = max(2, math.ceil(total / hi))
    parts: list[str] = []
    prev = 0
    for k in range(1, m):
        cut_pos = pos[min(total - 1, max(1, round(k * total / m)) - 1)] + 1
        piece = s[prev:cut_pos]
        if piece.strip():
            parts.append(piece)
        prev = cut_pos
    tail = s[prev:]
    if tail.strip():
        parts.append(tail)
    if _nws("".join(parts)) != _nws(s):
        raise SegValidationError("均衡硬切结果与原文不一致")
    return parts


def _partition_atoms(atoms: list[str], hi: int, lo: int) -> list[str]:
    """把长句的自然停顿原子组合成不超过 hi 的段：段数最少，其次长度均衡；
    优先满足每段不短于 lo，无法满足时取低于下限段数最少的方案。"""
    n = len(atoms)
    if n == 0:
        return []
    lens = [_nlen(a) for a in atoms]
    total = sum(lens)
    if total <= hi:
        return ["".join(atoms).strip()]
    min_groups = max(2, math.ceil(total / hi))
    best: tuple[tuple[int, float], list[str]] | None = None
    INF = float("inf")
    max_groups = min(n, min_groups + 4)
    for groups in range(min_groups, max_groups + 1):
        target = total / groups
        dp = [[INF] * (n + 1) for _ in range(groups + 1)]
        prev = [[-1] * (n + 1) for _ in range(groups + 1)]
        short_dp = [[10 ** 9] * (n + 1) for _ in range(groups + 1)]
        dp[0][0] = 0.0
        short_dp[0][0] = 0
        for k in range(1, groups + 1):
            for i in range(1, n + 1):
                length = 0
                for j in range(i - 1, -1, -1):
                    length += lens[j]
                    if length > hi:
                        break
                    if j > 0 and dp[k - 1][j] == INF:
                        continue
                    if j == 0 and k != 1:
                        continue
                    if k == groups and i != n:
                        continue
                    short = 1 if length < lo else 0
                    cost = dp[k - 1][j] + (length - target) ** 2
                    shorts = short_dp[k - 1][j] + short
                    if (shorts, cost) < (short_dp[k][i], dp[k][i]):
                        short_dp[k][i] = shorts
                        dp[k][i] = cost
                        prev[k][i] = j
        if dp[groups][n] == INF:
            continue
        parts: list[str] = []
        i = n
        for k in range(groups, 0, -1):
            j = prev[k][i]
            parts.append("".join(atoms[j:i]).strip())
            i = j
        parts.reverse()
        score = (short_dp[groups][n], dp[groups][n])
        if best is None or score < best[0]:
            best = (score, parts)
        if short_dp[groups][n] == 0:
            break
    if best is not None:
        return best[1]
    return _hard_parts("".join(atoms), hi)


def split_long_sentence(sentence: str, hi: int, lo: int) -> list[str]:
    """拆分超过 hi 字的完整句：优先自然停顿标点，只有单个停顿单元超限或
    没有可用自然停顿时才在该单元/整句上均衡硬切。"""
    s = (sentence or "").strip()
    if _nlen(s) <= hi:
        return [s] if s else []
    cuts = natural_pause_cuts(s)
    bounds = [0] + cuts + [len(s)]
    atoms: list[str] = []
    for a, b in zip(bounds, bounds[1:]):
        piece = s[a:b]
        if not piece.strip():
            continue
        if _nlen(piece) > hi:
            atoms.extend(_hard_parts(piece, hi))
        else:
            atoms.append(piece)
    if not atoms:
        return []
    parts = _partition_atoms(atoms, hi, lo)
    if _nws("".join(parts)) != _nws(s):
        raise SegValidationError("长句拆分结果与原文不一致")
    return parts


def _merge_pure_punct_spans(para: str, spans: list[tuple[int, int]], hi: int) -> list[tuple[int, int]]:
    """纯标点/符号句不能单独成段：并入相邻完整句（优先前一段，其次后一段）。
    直接并入会超上限时，把前一段的最后一个完整句与纯标点一起组成新段，保持每段不超限。"""
    i = 0
    while i < len(spans):
        a, b = spans[i]
        if _canon_content(para[a:b]):
            i += 1
            continue
        if i > 0 and _nlen(para[spans[i - 1][0]:b]) <= hi:
            spans[i - 1] = (spans[i - 1][0], b)
            del spans[i]
            continue
        if i + 1 < len(spans) and _nlen(para[a:spans[i + 1][1]]) <= hi:
            spans[i + 1] = (a, spans[i + 1][1])
            del spans[i]
            continue
        if i > 0:
            pa, pb = spans[i - 1]
            sub = sentence_spans(para[pa:pb])
            if len(sub) > 1:
                cut = pa + sub[-1][0]
                spans[i - 1] = (pa, cut)
                spans[i] = (cut, b)
                i += 1
                continue
            spans[i - 1] = (pa, b)
        elif i + 1 < len(spans):
            na, nb = spans[i + 1]
            sub = sentence_spans(para[na:nb])
            if len(sub) > 1:
                cut = na + sub[1][0]
                spans[i] = (a, cut)
                spans[i + 1] = (cut, nb)
                i += 1
                continue
            spans[i + 1] = (a, nb)
        del spans[i]
    return spans


def segment_text(text: str, hi: int | None = None, lo: int | None = None) -> list[str]:
    """对清洗后正文做确定性切段：保留自然段，段内组合相邻完整句到不超过 hi；
    完整句短段允许独立；超过 hi 的完整句按自然停顿拆，最后才均衡硬切。"""
    hi = int(config.GPT_SEG_MAX if hi is None else hi)
    lo = int(config.GPT_SEG_MIN if lo is None else lo)
    segments: list[str] = []
    paras = merge_continuation_lines(re.split(r"\n+", text or ""))
    for para in paras:
        sents = identify_sentences(para)
        spans: list[tuple[int, int]] = []
        buf_start: int | None = None
        buf_end = 0

        def flush() -> None:
            nonlocal buf_start, buf_end
            if buf_start is not None:
                if para[buf_start:buf_end].strip():
                    spans.append((buf_start, buf_end))
                buf_start = None

        for sent in sents:
            if sent.length > hi:
                flush()
                parts = split_long_sentence(sent.text, hi, lo)
                cur = sent.start
                for part in parts:
                    off = para.find(part, cur, sent.end)
                    if off < 0:
                        off = para.find(part, sent.start, sent.end)
                    if off < 0:
                        raise SegValidationError("长句拆分片段无法在自然段原文中定位")
                    spans.append((off, off + len(part)))
                    cur = off + len(part)
                continue
            if buf_start is None:
                buf_start, buf_end = sent.start, sent.end
            elif _nlen(para[buf_start:sent.end]) <= hi:
                buf_end = sent.end
            else:
                flush()
                buf_start, buf_end = sent.start, sent.end
        flush()
        spans = _merge_pure_punct_spans(para, spans, hi)
        for a, b in spans:
            seg = para[a:b].strip()
            if seg:
                segments.append(seg)
    return segments


# ---------------- 校验层 ----------------
def _sentence_has_usable_pause(s: str, ss: int, se: int, hi: int, lo: int) -> bool:
    for i in range(ss, se):
        cut = _pause_cut_at(s, i)
        if cut is None or cut >= se:
            continue
        left = _nlen(s[ss:cut])
        right = _nlen(s[cut:se])
        if lo <= left <= hi and right >= lo:
            return True
    return False


def _span_sentence_info(s: str, spans: list[tuple[int, int]], pos: int) -> tuple[int, int, int]:
    for a, b in spans:
        if a <= pos < b:
            return a, b, _nlen(s[a:b])
    return 0, len(s), _nlen(s)


def _classify_boundary(s: str, spans: list[tuple[int, int]], end: int, next_start: int,
                       hi: int, lo: int) -> tuple[str, int, int, int]:
    """返回 (cut_kind, sentence_start, sentence_end, sentence_len)。
    cut_kind: sentence=句末边界；para_pause=段末自然停顿边界；pause=超长句内自然停顿；invalid=其他切点。"""
    if "\n" in s[end:next_start]:
        k = end - 1
        while k >= 0 and s[k].isspace():
            k -= 1
        pk = k
        while pk >= 0 and s[pk] in _CLOSE_PUNCT:
            pk -= 1
            while pk >= 0 and s[pk].isspace():
                pk -= 1
        ss, se, slen = _span_sentence_info(s, spans, max(pk, 0))
        if pk >= 0 and _is_sentence_end_at(s, pk):
            return "sentence", ss, se, slen
        if pk >= 0 and s[pk] in _NATURAL_PAUSE_PUNCT:
            return "para_pause", ss, se, slen
        return "invalid", ss, se, slen
    k = end - 1
    while k >= 0 and s[k].isspace():
        k -= 1
    if k < 0:
        return "sentence", 0, 0, 0
    pk = k
    while pk >= 0 and s[pk] in _CLOSE_PUNCT:
        pk -= 1
        while pk >= 0 and s[pk].isspace():
            pk -= 1
    ss, se, slen = _span_sentence_info(s, spans, max(pk, 0))
    if pk >= 0 and _is_sentence_end_at(s, pk):
        return "sentence", ss, se, slen
    if pk >= 0 and _pause_cut_at(s, pk) is not None:
        return "pause", ss, se, slen
    return "invalid", ss, se, slen


def validate_segments(cleaned_text: str, segments: list[str], hi: int | None = None,
                      lo: int | None = None, allow_short_tail: bool = False) -> None:
    """严格校验：非空、段长不超上限、切点合法、拼接后与清洗正文逐字一致。
    失败直接抛 SegValidationError。"""
    hi = int(config.GPT_SEG_MAX if hi is None else hi)
    lo = int(config.GPT_SEG_MIN if lo is None else lo)
    if not isinstance(segments, list) or not segments:
        raise SegValidationError("切段结果为空")
    for j, seg in enumerate(segments, 1):
        if not isinstance(seg, str) or not seg.strip():
            raise SegValidationError(f"第 {j} 段为空")
        if "\n" in seg:
            raise SegValidationError(f"第 {j} 段内部包含换行")
        if not _canon_content(seg):
            raise SegValidationError(f"第 {j} 段只有标点或符号，没有可朗读正文")
        n = _nlen(seg)
        if n > hi:
            raise SegValidationError(f"第 {j} 段 {n} 字，超过上限 {hi} 字")

    cleaned = cleaned_text or ""
    joined = "".join(_nws(seg) for seg in segments)
    expected = _nws(cleaned)
    if joined != expected:
        pos = next((i for i, (a, b) in enumerate(zip(expected, joined)) if a != b),
                   min(len(expected), len(joined)))
        raise SegValidationError(
            f"切段拼接后与清洗正文不一致（第 {pos + 1} 个字符附近，"
            f"原文 {len(expected)} 字 / 切段 {len(joined)} 字）")

    # 逐段在清洗正文中定位，校验切点落在合法位置
    spans: list[tuple[int, int]] = []
    cursor = 0
    for j, seg in enumerate(segments, 1):
        pos = cleaned.find(seg, cursor)
        if pos < 0:
            raise SegValidationError(f"第 {j} 段无法在清洗正文中原样定位")
        if cleaned[cursor:pos].strip():
            raise SegValidationError(f"第 {j} 段前存在未覆盖正文")
        spans.append((pos, pos + len(seg)))
        cursor = pos + len(seg)
    if cleaned[cursor:].strip():
        raise SegValidationError("切段结束后仍有未覆盖正文")

    sent_spans = sentence_spans(cleaned)
    kinds = ["sentence"]
    details: list[tuple[str, int, int, int]] = [("sentence", 0, 0, 0)]
    for j in range(len(segments) - 1):
        info = _classify_boundary(cleaned, sent_spans, spans[j][1], spans[j + 1][0], hi, lo)
        kinds.append(info[0])
        details.append(info)
    kinds.append("sentence")
    details.append(("sentence", 0, 0, 0))

    for j in range(len(segments)):
        kind_r = details[j + 1][0]
        if kind_r == "pause":
            _, ss, se, slen = details[j + 1]
            if slen <= hi:
                raise SegValidationError(
                    f"第 {j + 1} 段在未超过 {hi} 字的完整句内部按自然停顿切开（该句共 {slen} 字）")
        elif kind_r == "invalid":
            _, ss, se, slen = details[j + 1]
            if slen <= hi:
                raise SegValidationError(
                    f"第 {j + 1} 段切点没有落在完整句结束处或自然停顿标点后（该句共 {slen} 字）")
            if _sentence_has_usable_pause(cleaned, ss, se, hi, lo):
                raise SegValidationError(
                    f"第 {j + 1} 段把超过 {hi} 字的完整句（共 {slen} 字）切在没有自然停顿标点的位置，"
                    "且该句存在可用自然停顿")
        complete_sentence = (kinds[j] in ("sentence", "para_pause") and kinds[j + 1] in ("sentence", "para_pause"))
        if not complete_sentence:
            n = _nlen(segments[j])
            if n < lo and not (allow_short_tail and j == len(segments) - 1):
                raise SegValidationError(f"第 {j + 1} 段只有 {n} 字，低于下限 {lo} 字")


def _canon_content(s: str) -> str:
    out: list[str] = []
    for ch in s or "":
        if ch.isspace():
            continue
        for c in unicodedata.normalize("NFKC", ch):
            if unicodedata.category(c)[0] in ("L", "N"):
                out.append(c.lower())
    return "".join(out)
