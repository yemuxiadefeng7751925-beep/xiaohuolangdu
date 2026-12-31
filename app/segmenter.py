"""分块器：把一章切成给模型看的“块”（场景级，默认 500~1000 字，目标 1000），纯 Python。
分块只在段落/句子边界断开；单句超长时在分句标点处拆，绝不从句中硬切。"""
import re

from . import config
from .textutil import _rough_split, partition_clauses, split_clauses


def _split_big_paragraph(p: str, target: int, hard_max: int) -> list[str]:
    """单段超过上限时按句切，累计到大约 target 就切一块；单句超 hard_max 在分句标点处拆，单分句超长整句保留。"""
    out: list[str] = []
    cur = ""
    for s in _rough_split(p):
        if len(s) > hard_max:
            if cur:
                out.append(cur)
                cur = ""
            clauses = split_clauses(s)
            if len(clauses) > 1:
                out.extend(partition_clauses(clauses, hard_max))
            else:
                out.append(s)  # 单个分句超长：整句保留，不从句中硬切
            continue
        if cur and len(cur) + len(s) > target:
            out.append(cur)
            cur = s
        else:
            cur += s
    if cur:
        out.append(cur)
    return out


def _partition_units(units: list[str], minimum: int, target: int, hard_max: int) -> list[str]:
    """把段落/子段单元组合成块：块 ≤ hard_max，尽量贴近 target 且不小于 minimum。
    动态规划：代价 = (块字数 - target)²，低于 minimum 或单单元超 hard_max 加罚；O(n²)，n=一章单元数。"""
    n = len(units)
    if n == 0:
        return []
    lens = [len(u) for u in units]
    BIG = 10 ** 12
    INF = float("inf")
    dp = [INF] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = 0.0
    for i in range(1, n + 1):
        length = 0
        for j in range(i - 1, -1, -1):
            length += lens[j] + (1 if j < i - 1 else 0)
            single = (j == i - 1)
            if not single and length > hard_max:
                break
            if single and length > hard_max:
                cost = BIG + length * length  # 单段本身超上限：只能单独成块
            else:
                cost = (length - target) ** 2
                if length < minimum:
                    cost += BIG
            c = dp[j] + cost
            if c < dp[i]:
                dp[i] = c
                prev[i] = j
    chunks: list[str] = []
    i = n
    while i > 0:
        j = prev[i]
        chunks.append("\n".join(units[j:i]))
        i = j
    chunks.reverse()
    return chunks


def build_blocks(text: str, target: int | None = None, hard_max: int | None = None, minimum: int | None = None) -> list[dict]:
    """返回 [{"i": 0-based, "text": str}]；每块默认 500~1000 字，只在段落/句子/分句边界断开。"""
    target = target or config.BLOCK_TARGET
    hard_max = hard_max or config.BLOCK_MAX
    minimum = minimum or config.BLOCK_MIN

    paras = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    if not paras:
        return []
    units: list[str] = []
    for p in paras:
        if len(p) > hard_max:
            units.extend(_split_big_paragraph(p, target, hard_max))
        else:
            units.append(p)
    chunks = _partition_units(units, minimum, target, hard_max)
    return [{"i": i, "text": c} for i, c in enumerate(chunks)]


def partition_paragraphs(text: str, target: int, hard_max: int, minimum: int) -> list[str]:
    """只按自然段落边界分组：相邻完整段落用 DP 组合到 target 附近、不超过 hard_max。
    绝不从句中或段中切断；单个自然段本身超过 hard_max 时整段独立成组，保持段落完整。"""
    paras = [p.strip() for p in re.split(r"\n+", text or "") if p.strip()]
    if not paras:
        return []
    return _partition_units(paras, minimum, target, hard_max)


def build_gpt_blocks(text: str, target: int | None = None, hard_max: int | None = None,
                     minimum: int | None = None) -> list[dict]:
    """GPT 切段输入块：按自然段落边界组织，默认目标/上限 800 字（原 1000 字挡位降到 800）。"""
    chunks = partition_paragraphs(
        text,
        target or config.GPT_BLOCK_TARGET,
        hard_max or config.GPT_BLOCK_MAX,
        minimum or config.GPT_BLOCK_MIN,
    )
    return [{"i": i, "text": c} for i, c in enumerate(chunks)]