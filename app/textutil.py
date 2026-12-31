"""文本工具：编码识别、清洗、句子切分。纯 Python，无 GPU 依赖。"""
import re
import unicodedata

_END = "。！？!?…"
_CLOSE = "”’」』\"'）)】》"
_SECONDARY = "，、；：,;:"
# GPT 专用模式的自然停顿标点集：与 9B 模式 800~1000 字长条口径隔离，
# 在原有句末/分句标点基础上明确纳入半角句点、半角冒号、全角冒号和省略号。
GPT_PAUSE_PUNCT = "。！？!?；;，,、：:.…"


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


# ---------------- 推广行清理（EPUB/TXT 解析时统一在分块/标注前执行，不进情绪稿也不进 TTS） ----------------
# 只删“整行都是网址/站点公告”的行；正文里普通出现“来源/收藏/首发/最新章节”等词的句子不动。
_PROMO_URL_RE = re.compile(
    r"(?:https?://[^\s，。！？；、）】」』\"']+"
    r"|www\.[^\s，。！？；、）】」』\"']+"
    r"|bbs\.[a-z0-9-]+(?:\.[a-z0-9-]+)+"
    r"|\b[a-z0-9-]+\.(?:com|net|org|cc|cn|la|info|me|top|vip|xyz|tw)\b)", re.I)
_PROMO_LABEL_RE = re.compile(
    r"^(?:原文|来源|出处|网址|链接|首发地址|发布地址|本章来源|原文地址|来源地址|最新章节地址|阅读地址)\s*[:：]?\s*", re.I)
_PROMO_KW_RE = re.compile(
    r"请移步|移步到|敬请记住|記住我們|记住我们?新的?网址|记住本站|一秒记住|本站域名|最新网址|永久地址|发布地址|首发地址|"
    r"请收藏本站|请收藏本书|求收藏|求推荐|求月票|最快更新|纯文字在线阅读|手机同步阅读|手机用户请|无弹窗|全文免费阅读|免费阅读全文|"
    r"百度直接搜索|百度搜索[^。！？]{0,16}(?:书名|本站|小说|最新)|看[^。！？]{0,16}最新章节到|"
    r"(?:高速)?首发[^。！？]{0,14}最新章节|章节错误|点此举报|加入书签|投推荐票|"
    r"更多精彩[^。！？]{0,6}(?:请|尽在)|尽在[^。！？]{0,6}(?:小说网|文学|读书|中文)|"
    r"学习园地|请多多分享本站|分享本站|支持本站|支持正版订阅|"
    r"正在手打中|请稍等片刻|新内容更新|重新刷新页面|获取最新更新|阅读到此章节|閱讀到此章節|"
    r"閱讀最新章節|最新章節|請移步|請收藏|記住.*網址|全文免費|純文字在線|手機同步|頂點小說", re.I)
# 站点域名残片（无 http/www 前缀）：.xbiquge. / .shumilou.com.shumilou.co / .biquge5200.
_PROMO_SITE_RE = re.compile(
    r"(?i)\.?(?:xbiquge|biquge\d*|biqu|shumilou|xxyd|shushu5)(?:\.[a-z0-9-]*)+")
# 句尾被塞进来的整段公告：从“如您已阅读到此章节…”起直接截断
_PROMO_CUT_RE = re.compile(
    r"(?:[A-Za-z0-9]{2,16})?如您已(?:阅读|閱讀)到此章[节節].*$|(?:請|请)移步到[“\"']?(?:筆|笔|顶点|頂點|阅读|閱讀).*$")
_PROMO_EDGE = r"^[\s\.。:：;；,，、\-—_/|（）()【】\[\]]+|[\s\.。:：;；,，、\-—_/|（）()【】\[\]]+$"


def is_promo_line(line: str) -> bool:
    """判断一行是不是站点推广/来源链接行（保守：只认整行网址或明显公告套话）。"""
    s = (line or "").strip()
    if not s:
        return False
    if _PROMO_URL_RE.search(s) or _PROMO_SITE_RE.search(s):
        rest = _PROMO_SITE_RE.sub("", _PROMO_URL_RE.sub("", s)).strip()
        rest = _PROMO_LABEL_RE.sub("", rest)
        rest = re.sub(_PROMO_EDGE, "", rest)
        if len(rest) <= 2:                      # 整行只有网址/来源标号/分隔符
            return True
        if _PROMO_KW_RE.search(s) and len(s) <= 120:   # 带站点公告套话的短行，如 bbs.xxyd.net学习园地…手打
            return True
        if len(s) <= 80 and re.search(r"(?:笔趣|小说|文学|阅读|书吧|书屋|小说网|阁|堂|居)$", rest):
            return True
        return False
    if _PROMO_KW_RE.search(s) and len(s) <= 90:       # 无网址的纯公告行（正文长句不动）
        return True
    return False


def _strip_inline_promo(s: str) -> str:
    """去掉句子里夹带的广告小尾巴，如“让(屋.shushu5.最快更新)他把名单…”“…R655www..”。"""
    def _drop_seg(m):
        seg = m.group(0)
        if _PROMO_KW_RE.search(seg) or _PROMO_URL_RE.search(seg):
            return ""
        return seg
    s = _PROMO_CUT_RE.sub("", s)
    s = re.sub(r"[（(【\[][^（）()【】\[\]\n]{1,80}[）)】\]]", _drop_seg, s)
    s = _PROMO_SITE_RE.sub("", s)
    # 行内残留的 www.xx / 站名缩写尾巴（不含正常正文，整行清理后会再判断空行）
    s = re.sub(r"(?:[A-Za-z0-9_#;]{0,16})?www\.+[A-Za-z0-9_./-]*", "", s, flags=re.I)
    s = re.sub(r"(?:show_read|read_show)\s*;?", "", s, flags=re.I)
    return s.strip()


def strip_promo_lines(text: str) -> str:
    """删掉章节正文里的整行推广链接/站点公告，并去掉句内夹带的广告片段。"""
    out = []
    for ln in (text or "").split("\n"):
        if is_promo_line(ln):
            continue
        cleaned = _strip_inline_promo(ln)
        if ln.strip() and not cleaned.strip():
            continue                      # 整行基本就是广告尾巴
        if cleaned and is_promo_line(cleaned):
            continue
        out.append(cleaned)
    return normalize_text("\n".join(out))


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


_SPEAKABLE_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fffA-Za-z0-9]")


def has_speakable(text: str) -> bool:
    """至少有一个真正能读出来的字/数字；纯标点（……、!!!）不送 TTS。"""
    return bool(_SPEAKABLE_RE.search(text or ""))


def clean_tts_segment(seg: str) -> str:
    """只整理送进 TTS 的单个分段，不改情绪稿/正文里的原文标点。
    保留正常的，。！？… 供模型断句；处理会诱发模型拖到上限的重复标点和行尾冒号。"""
    s = (seg or "").strip()
    # 连续重复停顿标点压成一个：！！！→！、？？？→？；省略号统一成……
    s = re.sub(r"([！？!?。，、；,;])\1+", r"\1", s)
    s = re.sub(r"\.{3,}", "……", s)
    s = re.sub(r"…{3,}", "……", s)
    # 行尾冒号是说话人提示（如“小阿姨：”），不是要读出的内容；原样送模型会等“下文”而拖到硬上限
    s = re.sub(r"[：:]+[”’\"'」』）)]*$", "", s)
    s = s.strip()
    # 首尾悬空的逗号/分号没什么可读的停顿意义，去掉；句末问号/感叹号/句号保留
    if s and not re.search(r"[！？!?。…]$", s):
        s = s.strip("，、；,;：:")
    return s.strip()


def tts_segments(text: str, max_len: int = 55) -> list[str]:
    """章节合成、逐条朗读、缓存命中判断共用同一套分段：先清洗字符，再整理标点。
    整条不超过 max_len 时整条一次送 TTS，避免同一条里多句/多分句独立合成造成音色和语速跳变；
    只有超长条目才按标点拆段。返回的字符串直接参与段缓存 key，三处必须共用本函数。"""
    s = strip_for_tts(text)
    if not s:
        return []
    if len(s) <= max_len:
        seg = clean_tts_segment(s)
        return [seg] if seg and has_speakable(seg) else []
    out: list[str] = []
    for seg in split_sentences(s, max_len):
        seg = clean_tts_segment(seg)
        if seg and has_speakable(seg):
            out.append(seg)
    return out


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


def split_gpt_clauses(text: str) -> list[str]:
    """GPT 模式自然停顿切分：统一识别句末/分句标点及半角句点、半角冒号、全角冒号、省略号。
    逐字符扫描并保留原始字符（包括引号/空白）；连续半角点号（如 ...）和连续省略号作为一个停顿单元；
    半角句点位于两个数字之间（小数点/版本号）时不断开，避免把 2.73 切成两条。"""
    out: list[str] = []
    buf: list[str] = []
    i, n = 0, len(text or "")
    while i < n:
        ch = text[i]
        buf.append(ch)
        pause = False
        if ch == "\n":
            pause = True
        elif ch == ".":
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < n else ""
            if not (prev.isdigit() and nxt.isdigit()):
                while i + 1 < n and text[i + 1] == ".":
                    i += 1
                    buf.append(text[i])
                pause = True
        elif ch == "…":
            while i + 1 < n and text[i + 1] in "….":
                i += 1
                buf.append(text[i])
            pause = True
        elif ch in "。！？!?；;，,、：:":
            pause = True
        if pause:
            while i + 1 < n and text[i + 1] in _CLOSE:
                i += 1
                buf.append(text[i])
            out.append("".join(buf))
            buf = []
        i += 1
    if buf:
        out.append("".join(buf))
    return out


def _nws_len(text: str) -> int:
    return sum(1 for ch in (text or "") if not ch.isspace())


def _hard_split_nws(text: str, limit: int) -> list[str]:
    """按非空白字符数硬切，保留原始空白字符不丢不改字。"""
    out: list[str] = []
    start = 0
    cnt = 0
    for i, ch in enumerate(text):
        if ch.isspace():
            continue
        if cnt >= limit:
            out.append(text[start:i])
            start = i
            cnt = 0
        cnt += 1
    if start < len(text):
        out.append(text[start:])
    return [x for x in out if x]


def split_gpt_natural(text: str, max_len: int) -> list[str]:
    """GPT 适配器 170 字硬上限兜底：按统一自然停顿标点切块，单块按非空白字符数超限才硬切。
    未触发硬切时各块按原顺序拼接等于原文（仅去掉首尾空白），不改字、不删字。
    长度口径与程序切段一致：只统计非空白字符，行内空白不占额度、不触发二次拆段。"""
    raw = (text or "").strip()
    if not raw:
        return []
    limit = max(1, int(max_len))
    if _nws_len(raw) <= limit:
        return [raw]
    chunks: list[str] = []
    buf = ""
    for p in split_gpt_clauses(raw):
        if buf and _nws_len(buf) + _nws_len(p) > limit:
            chunks.append(buf)
            buf = p
        else:
            buf += p
    if buf:
        chunks.append(buf)
    out: list[str] = []
    for c in chunks:
        if _nws_len(c) <= limit:
            out.append(c)
        else:
            out.extend(_hard_split_nws(c, limit))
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