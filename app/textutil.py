"""文本工具：编码识别、清洗、句子切分。纯 Python，无 GPU 依赖。"""
import re
import unicodedata

_END = "。！？!?…"
_CLOSE = "”’」』\"'）)】》"
_SECONDARY = "，、；：,;:"


def read_text_file(path: str) -> str:
    """按 BOM → UTF-8 → GB18030 → 繁体 BIG5 的顺序尝试解码（抽样：色酷全书 40/40 是 GBK）。"""
    raw = open(path, "rb").read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return normalize_text(raw.decode("utf-16", errors="replace"))
    if raw.startswith(b"\xef\xbb\xbf"):
        return normalize_text(raw.decode("utf-8-sig", errors="replace"))
    for enc in ("utf-8", "gb18030", "big5"):
        try:
            return normalize_text(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    return normalize_text(raw.decode("utf-8", errors="replace"))


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\ufeff", "")
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"[\u200b-\u200f\u2028\u2029\u202a-\u202e]", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # PDF 转出来的 TXT 常在中文字之间夹空格（“映入眼 的是”）：去掉但不跨行
    text = re.sub(r"(?<=[\u4e00-\u9fff，。！？、；：”」』）])[ \t]+(?=[\u4e00-\u9fff“「『（])", "", text)
    return text.strip()


def strip_for_tts(text: str) -> str:
    """清理不利于 TTS 的字符：控制符、emoji、装饰符号、多余空白。保留中文标点。"""
    out = []
    for ch in text:
        cp = ord(ch)
        if ch in "\n\t":
            out.append(" ")
            continue
        if cp < 32 or cp == 127:
            continue
        cat = unicodedata.category(ch)
        if cat in ("So", "Sk", "Cf", "Cs", "Co", "Cn"):  # emoji / 装饰 / 控制
            continue
        out.append(ch)
    s = "".join(out)
    s = re.sub(r"[★☆※△▲●○◆◇■□♪♫→←↑↓]+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _rough_split(text: str) -> list[str]:
    out: list[str] = []
    buf = ""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        buf += ch
        if ch in _END:
            while i + 1 < n and (text[i + 1] in _END or text[i + 1] in _CLOSE):
                i += 1
                buf += text[i]
            out.append(buf)
            buf = ""
        i += 1
    if buf.strip():
        out.append(buf)
    return [s.strip() for s in out if s.strip()]


def split_clauses(text: str) -> list[str]:
    """按分句标点（，、；：,;:）切成最小分句单元，标点和紧跟的右引号/右括号留在前一分句末尾。"""
    out: list[str] = []
    buf = ""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        buf += ch
        if ch in _SECONDARY:
            while i + 1 < n and text[i + 1] in _CLOSE:
                i += 1
                buf += text[i]
            if buf.strip():
                out.append(buf.strip())
            buf = ""
        i += 1
    if buf.strip():
        out.append(buf.strip())
    return out


def partition_clauses(clauses: list[str], max_len: int) -> list[str]:
    """把同一个句子的连续分句分组，每组 ≤ max_len，绝不拆开单个分句。
    分组规则：先保证组数最少，再让各组字数尽量均衡；单个分句本身超过 max_len 时整句单独成组。
    复杂度 O(k²)，k=一个长句的分句数（通常 < 20）。"""
    k = len(clauses)
    if k <= 1:
        return list(clauses)
    lens = [len(c) for c in clauses]
    pref = [0]
    for l in lens:
        pref.append(pref[-1] + l)
    BIG = 10 ** 9
    INF = float("inf")
    dp = [INF] * (k + 1)
    prev = [-1] * (k + 1)
    dp[0] = 0
    for i in range(1, k + 1):
        for j in range(i - 1, -1, -1):
            length = pref[i] - pref[j]
            single = (j == i - 1)
            if not single and length > max_len:
                break  # 再往前并只会更长
            if single and length > max_len:
                cost_seg = BIG + length * length + 10 ** 6  # 单个超长分句不得不单独成组
            else:
                cost_seg = BIG + length * length  # 组数最少优先，其次各组尽量均衡
            c = dp[j] + cost_seg
            if c < dp[i]:
                dp[i] = c
                prev[i] = j
    groups: list[str] = []
    i = k
    while i > 0:
        j = prev[i]
        groups.append("".join(clauses[j:i]))
        i = j
    groups.reverse()
    return groups


def split_sentences(text: str, max_len: int = 55) -> list[str]:
    """按句末标点切句；超长句只在逗号/顿号/分号等分句标点处分组，绝不从句中硬切。
    单个分句超过 max_len 时整句保留（宁可略超也不破坏语义停顿）。"""
    text = (text or "").strip()
    if not text:
        return []
    out: list[str] = []
    for s in _rough_split(text):
        s = s.strip()
        if not s:
            continue
        if len(s) <= max_len:
            out.append(s)
            continue
        clauses = split_clauses(s)
        if len(clauses) <= 1:
            out.append(s)  # 没有可切的分句标点：整句保留，不从句中硬切
        else:
            out.extend(partition_clauses(clauses, max_len))
    return out