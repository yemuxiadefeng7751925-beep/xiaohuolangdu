"""纯程序切段（不调用任何模型）：清洗 → 句子识别 → 切段 → 校验。

口径：
- 清洗层只删除明确的章首标题、作者/来源行、推广语/站点广告、页眉页脚和乱码行，
  保留小说正文、对白和原始措辞；每条删除都记录行号、命中规则和原文片段。
- 句子识别层只记录完整句与自然停顿位置，不改写、不规范化标点。
- 切段层先保留自然段并组合相邻完整句；完整句短段允许独立成段；纯标点句并入相邻
  有正文的完整句，不丢弃文本；只有超过 GPT_SEG_MAX 的完整句才按逗号、顿号、分号等
  自然停顿拆，单个停顿单元超限、无可用自然停顿或停顿切法会产生低于下限的碎片时
  才均衡硬切（硬切切点优先靠拢右引号/右括号收尾或词间空白）。
- 校验层检查每段长度、切点合法性（超长句无标点切点仅在切点所在停顿单元超限或
  该句无法按停顿切成合法长度段时放行），以及所有段拼接后与清洗后正文逐字一致；
  任何校验失败抛 SegValidationError，调用方必须停止任务，不得带病继续。
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from array import array
from dataclasses import dataclass

from . import config
from .textutil import _strip_inline_promo, is_promo_line

SEG_VER = 7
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
# ChatTTS 只接受汉字、英文字母、逗号、句号和空格；清洗层统一规范化或删除其余标点。
_CHATTTS_PUNCT_MAP = str.maketrans({
    "：": "，", "；": "，", "！": "。", "？": "。",
    "（": "，", "）": "，", "【": "，", "】": "，",
    "『": "，", "』": "，", "「": "，", "」": "，",
    "《": "，", "》": "，", "－": "，", ":": ",", ";": ",",
    "!": ".", "(": ",", ")": ",", ">": ",", "<": ",", "-": ",",
    "“": "", "”": "", "‘": "", "’": "", "…": "", "～": "",
})
_CHATTTS_ALLOWED_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z，。、,\. ]")


def clean_chattts_punct(text: str) -> str:
    """把 ChatTTS 不支持的标点规范化为逗号/句号或删除，保留正文措辞。"""
    return _CHATTTS_ALLOWED_RE.sub("", (text or "").translate(_CHATTTS_PUNCT_MAP))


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
    # 相邻自然段的完整句合并为同一逻辑段落，供切段器按 GPT_SEG_MAX 组合；
    # 不增删正文，只消除会阻止跨段合并的换行边界。
    merged_paragraphs: list[str] = []
    for line in kept:
        if merged_paragraphs and _nlen(merged_paragraphs[-1]) + _nlen(line) <= int(config.GPT_SEG_MAX):
            merged_paragraphs[-1] += line
        else:
            merged_paragraphs.append(line)
    out = "\n".join(merged_paragraphs)
    # 明确上下文错字表（非模型、表内确定替换）沿用既有项目规则
    fixed = fix_context_typos(out)
    # 最后统一清洗 ChatTTS 不支持的标点，避免送入引擎后再被静默删除。
    cleaned = clean_chattts_punct(fixed)
    return {"text": cleaned, "removed": removed, "typo_fixed": cleaned != out}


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
def _hard_parts(s: str, hi: int, lo: int = 0) -> list[str]:
    """均衡硬切：按非空白字符数均分为不超过 hi 的最少段数；保留切片内原始空白。
    切点优先在均分位附近，并优先落在右引号/右括号收尾或空白边界，避免劈开对白和英文词。"""
    total = _nlen(s)
    if total <= hi:
        return [s]
    pos = [i for i, ch in enumerate(s) if not ch.isspace()]
    m = max(2, math.ceil(total / hi))
    # 特征切点（非空白序号 -> 优先级）：0=右引号/右括号收尾，1=词间空白
    pref: dict[int, int] = {}
    for oi in range(1, total):
        ci, cj = pos[oi - 1], pos[oi]
        if s[ci] in _CLOSE_PUNCT and s[cj] not in _CLOSE_PUNCT:
            pref.setdefault(oi, 0)
        elif cj > ci + 1:
            pref.setdefault(oi, 1)
    cuts: list[int] = [0]
    prev_t = 0
    for k in range(1, m):
        ideal = k * total / m
        rem = m - k
        lo_t = max(prev_t + 1, total - rem * hi)
        hi_t = min(prev_t + hi, total - rem)
        if lo > 0:
            lo2 = max(prev_t + lo, total - rem * hi)
            hi2 = min(prev_t + hi, total - rem * lo)
            if lo2 <= hi2:
                lo_t, hi_t = lo2, hi2
        target = min(max(int(round(ideal)), lo_t), hi_t)
        window = max(2, int(round(total / m * 0.3)))
        best = None
        for t, pr in pref.items():
            if lo_t <= t <= hi_t and abs(t - ideal) <= window:
                score = (pr, abs(t - ideal))
                if best is None or score < best:
                    best = score
                    target = t
        cuts.append(target)
        prev_t = target
    cuts.append(total)
    parts: list[str] = []
    prev_ci = 0
    for b in cuts[1:]:
        cut_pos = pos[b - 1] + 1
        piece = s[prev_ci:cut_pos]
        if piece.strip():
            parts.append(piece)
        prev_ci = cut_pos
    if _nws("".join(parts)) != _nws(s):
        raise SegValidationError("均衡硬切结果与原文不一致")
    return parts


def _partition_atoms(atoms: list[str], hi: int, lo: int) -> list[str] | None:
    """把长句的自然停顿原子组合成不超过 hi、且每段不短于 lo 的段：段数最少，其次长度均衡。
    不存在满足长度约束的停顿分法时返回 None，由调用方整句均衡硬切（不输出低于下限的碎片）。"""
    n = len(atoms)
    if n == 0:
        return []
    lens = [_nlen(a) for a in atoms]
    total = sum(lens)
    if total <= hi:
        return ["".join(atoms).strip()]
    if max(lens) > hi:
        return None
    INF_G = n + 1
    # 最少段数 DP：每段非空白长度必须落在 [lo, hi]
    min_dp = [INF_G] * (n + 1)
    min_dp[0] = 0
    for i in range(1, n + 1):
        length = 0
        for j in range(i - 1, -1, -1):
            length += lens[j]
            if length > hi:
                break
            if length < lo:
                continue
            if min_dp[j] + 1 < min_dp[i]:
                min_dp[i] = min_dp[j] + 1
    if min_dp[n] >= INF_G:
        return None
    groups = min_dp[n]
    target = total / groups
    INF = float("inf")
    # 代价只需上一行滚动；前驱矩阵用 int 数组压缩，避免超长句 n/groups 很大时内存暴涨
    prev = [array("i", [-1]) * (n + 1) for _ in range(groups + 1)]
    dp_prev = [INF] * (n + 1)
    dp_prev[0] = 0.0
    for k in range(1, groups + 1):
        dp_cur = [INF] * (n + 1)
        prev_row = prev[k]
        i_range = (n,) if k == groups else range(1, n + 1)
        for i in i_range:
            length = 0
            best_cost = INF
            best_j = -1
            for j in range(i - 1, -1, -1):
                length += lens[j]
                if length > hi:
                    break
                if length < lo:
                    continue
                base = dp_prev[j]
                if base == INF:
                    continue
                cost = base + (length - target) ** 2
                if cost < best_cost:
                    best_cost = cost
                    best_j = j
            dp_cur[i] = best_cost
            prev_row[i] = best_j
        dp_prev = dp_cur
    if dp_prev[n] == INF:
        return None
    parts: list[str] = []
    i = n
    for k in range(groups, 0, -1):
        j = prev[k][i]
        parts.append("".join(atoms[j:i]).strip())
        i = j
    parts.reverse()
    return parts


def split_long_sentence(sentence: str, hi: int, lo: int) -> list[str]:
    """拆分超过 hi 字的完整句：优先自然停顿标点，只有单个停顿单元超限或
    没有可用自然停顿（或停顿切法会产生低于下限的碎片）时才在该单元/整句上均衡硬切。"""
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
            atoms.extend(_hard_parts(piece, hi, lo))
        else:
            atoms.append(piece)
    if not atoms:
        return []
    parts = _partition_atoms(atoms, hi, lo)
    if parts is None:
        # 停顿分法无法满足每段不短于 lo：整句均衡硬切（段数最少、长度均衡、全部 ≥lo）
        parts = _hard_parts(s, hi, lo)
    if _nws("".join(parts)) != _nws(s):
        raise SegValidationError("长句拆分结果与原文不一致")
    return parts


def _attach_pure_punct_sentences(para: str, sents: list[SentenceInfo]) -> list[SentenceInfo]:
    """纯标点/符号句不单独成段：作为前缀并入紧随其后的完整句；段末的并入前句末尾。
    所有区间保持连续覆盖原文，不丢弃任何标点。"""
    grouped: list[list[int]] = []
    pending: list[int] | None = None
    for sent in sents:
        if not _canon_content(sent.text):
            if pending is None:
                pending = [sent.start, sent.end]
            else:
                pending[1] = sent.end
            continue
        start = pending[0] if pending is not None else sent.start
        pending = None
        grouped.append([start, sent.end])
    if pending is not None:
        if not grouped:
            raise SegValidationError("自然段只有标点或符号，没有可朗读正文")
        grouped[-1][1] = pending[1]
    out: list[SentenceInfo] = []
    for a, b in grouped:
        text = para[a:b].strip()
        n = _nlen(text)
        if not n:
            continue
        out.append(SentenceInfo(a, b, text, n, natural_pause_cuts(para, a, b)))
    return out


def _merge_pure_punct_spans(para: str, spans: list[tuple[int, int]], hi: int) -> list[tuple[int, int]]:
    """兜底：拆分长句后若仍出现纯标点/符号片段，并入相邻段且保证不超上限；
    并入后超上限时把相邻段里的完整句拆出与它组成新段；实在无法并入则报错，不丢弃也不输出超限段。"""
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
        merged = False
        if i > 0:
            pa, pb = spans[i - 1]
            sub = sentence_spans(para[pa:pb])
            if len(sub) > 1:
                cut = pa + sub[-1][0]
                if _nlen(para[cut:b]) <= hi:
                    spans[i - 1] = (pa, cut)
                    spans[i] = (cut, b)
                    i += 1
                    merged = True
        if not merged and i + 1 < len(spans):
            na, nb = spans[i + 1]
            sub = sentence_spans(para[na:nb])
            if len(sub) > 1:
                cut = na + sub[1][0]
                if _nlen(para[a:cut]) <= hi:
                    spans[i] = (a, cut)
                    spans[i + 1] = (cut, nb)
                    i += 1
                    merged = True
        if not merged:
            raise SegValidationError(
                f"纯标点片段 {para[a:b][:20]!r} 无法并入相邻段且不超上限 {hi} 字")
    return spans


def segment_text(text: str, hi: int | None = None, lo: int | None = None) -> list[str]:
    """对清洗后正文做确定性切段：跨自然段组合完整句，hi 仅作上限；
    完整句短段允许独立；超过 hi 的完整句按自然停顿拆，最后才均衡硬切。"""
    hi = int(config.GPT_SEG_MAX if hi is None else hi)
    lo = int(config.GPT_SEG_MIN if lo is None else lo)
    segments: list[str] = []
    paras = merge_continuation_lines(re.split(r"\n+", text or ""))
    for para in paras:
        sents = _attach_pure_punct_sentences(para, identify_sentences(para))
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
def _cut_in_overlong_clause(s: str, ss: int, se: int, cut: int, hi: int) -> bool:
    """切点是否落在超过 hi 字的无停顿单元内（相邻自然停顿之间）。
    切段层只在单个停顿单元本身超过 hi 字时才均衡硬切；
    停顿单元不超过 hi 时的无标点切点属于非法硬切，必须拒绝。"""
    a, b = ss, se
    for c in natural_pause_cuts(s, ss, se):
        if c < cut:
            a = c
        else:
            b = c
            break
    return _nlen(s[a:b]) > hi


def _pause_partition_feasible(s: str, ss: int, se: int, hi: int, lo: int) -> bool:
    """该完整句只按自然停顿切分时，能否切成每段非空白长度都在 [lo, hi] 的合法段。"""
    bounds = [ss] + natural_pause_cuts(s, ss, se) + [se]
    lens = [_nlen(s[a:b]) for a, b in zip(bounds, bounds[1:])]
    n = len(lens)
    if not n:
        return False
    INF = n + 1
    dp = [INF] * (n + 1)
    dp[0] = 0
    for i in range(1, n + 1):
        length = 0
        for j in range(i - 1, -1, -1):
            length += lens[j]
            if length > hi:
                break
            if length < lo:
                continue
            if dp[j] + 1 < dp[i]:
                dp[i] = dp[j] + 1
    return dp[n] < INF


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

    # 逐段在清洗正文中定位：按非空白字符流一一对应，允许段内空白与清洗正文的续行/缩进差异
    nw_pairs = [(i, ch) for i, ch in enumerate(cleaned) if not ch.isspace()]
    nw_text = "".join(ch for _, ch in nw_pairs)
    spans: list[tuple[int, int]] = []
    k = 0
    cursor = 0
    for j, seg in enumerate(segments, 1):
        seg_nw = _nws(seg)
        if not seg_nw or nw_text[k:k + len(seg_nw)] != seg_nw:
            raise SegValidationError(f"第 {j} 段无法在清洗正文中逐字定位")
        start = nw_pairs[k][0]
        end = nw_pairs[k + len(seg_nw) - 1][0] + 1
        if cleaned[cursor:start].strip():
            raise SegValidationError(f"第 {j} 段前存在未覆盖正文")
        spans.append((start, end))
        cursor = end
        k += len(seg_nw)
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
            # 超长完整句内：切点落在超过 hi 字的停顿单元（必须硬切）放行；
            # 或者该句按自然停顿根本无法切成合法长度段（只能整句均衡硬切）时放行；
            # 其余无标点切点说明本可在停顿处切成合法段，拒绝
            cut_pos = spans[j][1]
            if not _cut_in_overlong_clause(cleaned, ss, se, cut_pos, hi):
                if _pause_partition_feasible(cleaned, ss, se, hi, lo):
                    raise SegValidationError(
                        f"第 {j + 1} 段把超过 {hi} 字的完整句（共 {slen} 字）切在没有自然停顿标点的位置，"
                        f"且该句可按自然停顿切成合法长度段")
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
