"""情绪标注：调 :8686 的 llama-server 逐块给原文标朗读情绪（只产出 text + emotion）。
特性：按章 .part 断点续传；JSON 修复；输出/原文覆盖率校验；重试失败走规则兜底，保证每一块都有条目。"""
import json
import logging
import os
import re
import time
from pathlib import Path

import requests

from . import config, prompts
from .jsonrepair import extract_json_text, normalize_entries, parse_entries
from .segmenter import build_blocks
from .textutil import _rough_split, partition_clauses, split_clauses, split_gpt_clauses, strip_for_tts

log = logging.getLogger("nr.emotion")


# ---------------- 模型服务 ----------------
def llm_status() -> tuple[bool, str | None]:
    try:
        r = requests.get(config.LLM_BASE_URL.rstrip("/") + "/models", timeout=2.5)
        if r.status_code == 200:
            items = r.json().get("data") or []
            return True, items[0].get("id") if items else None
    except Exception:
        pass
    return False, None


def resolve_model() -> str:
    if config.LLM_MODEL and config.LLM_MODEL != "auto":
        return config.LLM_MODEL
    ok, name = llm_status()
    if ok and name:
        return name
    raise RuntimeError("情绪标注模型不在线（8686 无响应）。网页会自动启动它，或手动点顶栏【启动】")


class Aborted(Exception):
    """任务被停止：不落盘、不触发重试。"""


def chat(system: str, user: str, temperature: float | None = None, max_tokens: int | None = None,
         stop_event=None) -> str:
    """流式请求 llama-server；stop_event 置位时立刻断流抛 Aborted，不必等整块生成完。
    复杂度 O(输出 token 数)；瓶颈在模型生成速度本身（GTX 1080 上约 1 块/分钟）。"""
    payload = {
        "model": resolve_model(),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
        "top_p": config.LLM_TOP_P,
        "max_tokens": max_tokens or config.LLM_MAX_TOKENS,
        "stream": True,
        # Qwen3.6 默认开思考，会把额度耗在 reasoning_content 上：必须关
        "chat_template_kwargs": {"enable_thinking": config.ENABLE_THINKING},
    }
    parts: list[str] = []
    finish_reason: str | None = None
    try:
        with requests.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions", json=payload,
                           timeout=config.LLM_TIMEOUT, stream=True) as r:
            r.raise_for_status()
            for raw in r.iter_lines(chunk_size=64, decode_unicode=False):
                if stop_event is not None and stop_event.is_set():
                    raise Aborted()
                if not raw:
                    continue
                line = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else raw
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                except Exception:
                    continue
                choices = obj.get("choices") or []
                delta = (choices[0].get("delta") or {}) if choices else {}
                piece = delta.get("content")
                if piece:
                    parts.append(piece)
                fr = choices[0].get("finish_reason") if choices else None
                if fr:
                    finish_reason = fr
    except Aborted:
        raise
    except requests.RequestException as e:
        if stop_event is not None and stop_event.is_set():
            raise Aborted() from e
        raise
    content = "".join(parts).strip()
    if not content:
        raise ValueError("模型返回空正文（可能思考模式未关或模型未加载）")
    if finish_reason == "length":
        raise ValueError(f"模型输出达到 max_tokens 被截断（已输出 {len(content)} 字）")
    return content


# ---------------- 规则兜底（模型三次都不合格时用） ----------------
_Q_RE = re.compile(r"[“「『\"]([^”」』\"\n]{1,400})[”」』\"]")
_SOUND_CHARS = set("啊哦嗯咦哎哎呀哈嘿呜喂唔噢喔呃啦呀呐嘛呢吧哼唧滋啪噗呼哧哟呦嗷咻嘘嘻呵咔嗒嘀嘟咕噜吱嘎砰咚哗沙簌叮当啵嘤")
_SOUND_STRIP = "…。，、；：！？~～—“”\"'「」『』（）() \t\r\n.-"


def _is_sound(q: str) -> bool:
    core = "".join(ch for ch in (q or "") if ch not in _SOUND_STRIP)
    return bool(core) and all(ch in _SOUND_CHARS for ch in core)


def fallback_parse(text: str) -> list[dict]:
    """纯规则拆分兜底：对白引号独立成条，拟声/短叹留在原句，不从句中硬切；情绪一律“平静”。"""
    lines: list[dict] = []

    def add_plain(s: str) -> None:
        s = strip_for_tts(s)
        for para in re.split(r"\n+", s):
            para = re.sub(r"^[\s，。；：、—\-]+|[\s，、；：—-]+$", "", para)
            if para.strip():
                lines.append({"text": para, "emotion": config.DEFAULT_EMOTION})

    pos = 0
    for m in _Q_RE.finditer(text):
        q = strip_for_tts(m.group(1)).strip()
        if _is_sound(q):
            continue
        add_plain(text[pos:m.start()])
        if q:
            lines.append({"text": q, "emotion": config.DEFAULT_EMOTION})
        pos = m.end()
    add_plain(text[pos:])
    if not lines:
        add_plain(text)
    return lines


# ---------------- 单块标注 ----------------
def _nchars(s: str) -> int:
    return len(re.sub(r"\s", "", s))


def annotate_block(chunk: str, user_prompt: str, stop_event=None) -> dict:
    """返回 {"lines", "fallback", "ratio", "attempts", "seconds"}。重试用尽 → 规则兜底。"""
    src_len = max(1, _nchars(chunk))
    reason = ""
    attempts = 0
    t0 = time.time()
    for attempt in range(config.SCRIPT_MAX_RETRIES + 1):
        attempts = attempt + 1
        prompt = user_prompt if attempt == 0 else prompts.RETRY_NOTE.format(reason=reason) + "\n\n" + user_prompt
        temp = config.LLM_TEMPERATURE + 0.15 * attempt
        try:
            raw = chat(prompts.SYSTEM_PROMPT, prompt, temperature=temp, stop_event=stop_event)
        except Aborted:
            raise
        except Exception as e:
            reason = f"请求失败：{type(e).__name__}: {e}"
            log.warning(f"标注块请求失败（第{attempts}次）: {reason}")
            time.sleep(2)
            if stop_event is not None and stop_event.is_set():
                raise Aborted()
            continue
        entries = parse_entries(raw)
        lines = normalize_entries(entries) if entries else None
        if not lines:
            reason = "不是合法的 JSON 数组" if raw else "返回为空"
            log.warning(f"标注块解析失败（第{attempts}次）: {reason} | 预览: {raw[:120]!r}")
            continue
        ratio = sum(_nchars(l["text"]) for l in lines) / src_len
        if config.MIN_COVERAGE <= ratio <= config.MAX_COVERAGE:
            return {"lines": lines, "fallback": False, "ratio": round(ratio, 3), "attempts": attempts,
                    "seconds": round(time.time() - t0, 1)}
        reason = (f"输出只有原文的 {ratio:.0%}，漏了句子" if ratio < config.MIN_COVERAGE
                  else f"输出达到原文的 {ratio:.0%}，疑似改写或重复")
        log.warning(f"标注块覆盖率异常（第{attempts}次）: {reason}")
    lines = normalize_entries(fallback_parse(chunk))
    log.warning(f"标注块走规则兜底：{len(lines)} 条")
    return {"lines": lines, "fallback": True, "ratio": 1.0, "attempts": attempts, "seconds": round(time.time() - t0, 1)}


# ---------------- 章节 ----------------
def gpt_mode() -> bool:
    """当前是否为 GPT 专用模式（TTS 引擎 = sovits）：只切段、不标情绪。"""
    return config.tts_engine() == "sovits"


SCRIPT_DIR_LONG = "script"          # 9B 模式：800~1000 字长条情绪/清洗标注产物
SCRIPT_DIR_GPT = "script_gpt"       # GPT 模式：170 字挡位独立切段产物


def gpt_script_dir(work: Path) -> Path:
    d = work / SCRIPT_DIR_GPT
    d.mkdir(parents=True, exist_ok=True)
    return d


def long_script_dir(work: Path) -> Path:
    d = work / SCRIPT_DIR_LONG
    d.mkdir(parents=True, exist_ok=True)
    return d


def script_dir(work: Path, gpt: bool | None = None) -> Path:
    """按模式返回独立目录：9B 长条稿在 script/，GPT 切段稿在 script_gpt/，互不覆盖。"""
    use_gpt = gpt_mode() if gpt is None else bool(gpt)
    return gpt_script_dir(work) if use_gpt else long_script_dir(work)


def script_path(work: Path, idx: int, gpt: bool | None = None) -> Path:
    return script_dir(work, gpt=gpt) / f"ch{idx:04d}.json"


def part_path(work: Path, idx: int, gpt: bool | None = None) -> Path:
    return script_dir(work, gpt=gpt) / f".part_ch{idx:04d}.jsonl"


def load_script(work: Path, idx: int, gpt: bool | None = None) -> dict | None:
    p = script_path(work, idx, gpt=gpt)
    if not p.exists():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) and isinstance(doc.get("lines"), list) else None
    except Exception:
        return None


def atomic_write_json(path: Path, obj) -> None:
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def gen_chapter(work: Path, chapter: dict, ctl=None, on_progress=None, force: bool = False) -> dict:
    """生成一章的朗读稿。每完成一块回调 on_progress(块序号, 块总数, 结果)。
    Qwen3 模式走情绪标注；GPT 专用模式走只切段（gen_chapter_gpt）。"""
    if gpt_mode():
        return gen_chapter_gpt(work, chapter, ctl=ctl, on_progress=on_progress, force=force)
    idx = int(chapter["index"])
    # 9B 模式显式读写 script/，即使运行期间引擎状态变化也不碰 GPT 的 script_gpt/
    old_doc = load_script(work, idx, gpt=False)
    if not force and old_doc:
        return old_doc
    if force:
        part_path(work, idx, gpt=False).unlink(missing_ok=True)
        script_path(work, idx, gpt=False).unlink(missing_ok=True)
    blocks = build_blocks(chapter["text"])
    total = len(blocks)
    pp = part_path(work, idx, gpt=False)
    results: dict[int, dict] = {}
    if pp.exists() and not force:
        for line in pp.read_text(encoding="utf-8").splitlines():
            try:
                obj = json.loads(line)
                if isinstance(obj, dict) and "block" in obj and isinstance(obj.get("lines"), list):
                    results[int(obj["block"])] = obj
            except Exception:
                continue
    done_idx = sorted(results)
    prev_tail = results[done_idx[-1]]["lines"][-3:] if done_idx else []

    for i, blk in enumerate(blocks):
        if i in results:
            continue
        if ctl:
            ctl.checkpoint()
        prompt = prompts.build_user_prompt(blk["text"], i, total, prev_tail)
        res = annotate_block(blk["text"], prompt, stop_event=(ctl.stop if ctl else None))
        res["block"] = i
        results[i] = res
        with pp.open("a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
        prev_tail = res["lines"][-3:]
        if on_progress:
            on_progress(i + 1, total, res)

    lines: list[dict] = []
    fallback_blocks = 0
    for i in range(total):
        r = results.get(i)
        if r is None:
            continue
        lines.extend(r["lines"])
        fallback_blocks += int(bool(r.get("fallback")))
    lines = normalize_entries(lines)

    doc = {
        "index": idx,
        "title": chapter["title"],
        "blocks": total,
        "fallback_blocks": fallback_blocks,
        "chars": len(chapter["text"]),
        "lines": lines,
        "ts": time.time(),
    }
    atomic_write_json(script_path(work, idx, gpt=False), doc)
    pp.unlink(missing_ok=True)
    if old_doc is not None and old_doc.get("lines") != lines:
        from . import synth
        synth.invalidate_chapter(work, idx)
    return doc


# ---------------- GPT 专用模式：只按安全字符区间切段（保留原文，不标情绪） ----------------
def _nws(s: str) -> str:
    return re.sub(r"\s", "", s or "")


def _parse_seg_array(raw: str) -> list[str] | None:
    """解析模型的切段输出：优先按 <<<SEG>>> 分隔的纯文本（避开引号转义问题）；兼容 JSON 数组。"""
    text = re.sub(r"```(?:json)?", "", (raw or "")).strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    if "<<<SEG>>>" in text:
        segs = [p.strip() for p in text.split("<<<SEG>>>")]
        segs = [s for s in segs if s]
        return segs or None
    dec = json.JSONDecoder()
    lists: list[list] = []
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i] != "[":
            i += 1
        if i >= n:
            break
        try:
            obj, end = dec.raw_decode(text, i)
        except Exception:
            i += 1
            continue
        if isinstance(obj, list):
            lists.append(obj)
        i = end
    if not lists:
        return None
    segs: list[str] = []
    for arr in lists:
        for it in arr:
            if isinstance(it, str):
                s = it.strip()
            elif isinstance(it, dict) and isinstance(it.get("text"), str):
                s = it["text"].strip()
            else:
                return None
            if s:
                segs.append(s)
    return segs or None


def _recover_original_slices(chunk: str, segs: list[str]) -> list[str] | None:
    """模型输出各段文本，这里只取每段开头的 8 个字当切点锚点，在原文上切出片段。
    因此段内即使被模型润色/改写也不会进入朗读稿——送去合成的每段都是原文的连续子串。
    锚点找不到或切出空段判失败（返回 None），由调用方重试或规则兜底。"""
    if not segs:
        return None
    pos_map = [i for i, ch in enumerate(chunk) if not ch.isspace()]
    nws = "".join(chunk[i] for i in pos_map)
    if not nws:
        return None
    anchors: list[int] = []
    prev = 0
    for j in range(1, len(segs)):
        s = _nws(segs[j])
        if not s:
            return None
        idx = nws.find(s[:8], prev)
        if idx < 0 and len(s) >= 5:
            idx = nws.find(s[:5], prev)
        if idx <= prev:
            return None
        anchors.append(idx)
        prev = idx
    bounds = [0] + anchors + [len(nws)]
    out: list[str] = []
    for a, b in zip(bounds, bounds[1:]):
        if b <= a:
            return None
        raw_a = 0 if a == 0 else pos_map[a]
        raw_b = pos_map[b - 1] + 1
        piece = chunk[raw_a:raw_b].strip()
        if not piece:
            return None
        out.append(piece)
    if _nws("".join(out)) != nws:
        return None
    return out


def _seg_lengths_ok(segs: list[str], lo: int, hi: int) -> tuple[bool, str]:
    """检查段长：目标区间 lo~hi，给 ±10 字容差（模型对字数计数有偏差；上限一侧仍保证 TTS 安全）。
    每段不超过 hi+10；除最后一段（允许收尾偏短）外不低于 lo-10。"""
    hi_ok = hi + 10
    lo_ok = max(60, lo - 10)
    for j, s in enumerate(segs):
        n = len(_nws(s))
        if n > hi_ok:
            return False, f"第 {j + 1} 段 {n} 字超过上限 {hi_ok}"
        if j < len(segs) - 1 and n < lo_ok:
            return False, f"第 {j + 1} 段只有 {n} 字，低于下限 {lo_ok}"
    return True, ""


def _gpt_rule_segments(chunk: str, lo: int, hi: int) -> list[str]:
    """确定性规则切段兜底：按统一 GPT 自然停顿标点（含半角句点/冒号/全角冒号/省略号）切，
    绝不改字；按原文顺序贪心合并到 ≤ hi。单条自然停顿片段本身超限时保持整段，
    最终由 GPT-SoVITS 适配器的 170 字硬上限兜底。"""
    units = [u for u in split_gpt_clauses(chunk) if u.strip()]
    if not units:
        return [chunk.strip()] if chunk.strip() else []
    segs: list[str] = []
    buf = ""
    for u in units:
        if not buf:
            buf = u
        elif len(_nws(buf)) + len(_nws(u)) <= hi:
            buf += u
        else:
            segs.append(buf.strip())
            buf = u
    if buf.strip():
        segs.append(buf.strip())
    # 非末段偏短时尝试与后一段合并（合并后仍 ≤ 上限），减少碎条
    merged: list[str] = []
    for s in segs:
        if merged and len(_nws(merged[-1])) < lo and len(_nws(merged[-1])) + len(_nws(s)) <= hi:
            merged[-1] = merged[-1] + s
        else:
            merged.append(s)
    if len(merged) > 1 and len(_nws(merged[-1])) < lo and len(_nws(merged[-2])) + len(_nws(merged[-1])) <= hi:
        merged[-2] = merged[-2] + merged[-1]
        merged.pop()
    if _nws("".join(merged)) != _nws(chunk):
        raise RuntimeError("GPT 规则切段丢字（内部错误）")
    return merged


def segment_block_gpt(chunk: str, block_i: int, block_total: int, stop_event=None) -> dict:
    """单块 GPT 切段：模型只给每段结尾锚点，程序在原文上切（不改字）；失败重试用尽走规则兜底。"""
    lo, hi = config.GPT_SEG_MIN, config.GPT_SEG_MAX
    t0 = time.time()
    if len(_nws(chunk)) <= hi:
        # 整块本身不超过上限：直接整块成一段，无须模型也给不出更优切点
        lines = [{"text": chunk.strip(), "emotion": ""}]
        return {"lines": lines, "fallback": False, "ratio": 1.0, "attempts": 0,
                "seconds": 0.0, "max_chars": len(_nws(chunk))}
    reason = ""
    attempts = 0
    for attempt in range(config.SCRIPT_MAX_RETRIES + 1):
        attempts = attempt + 1
        prompt = prompts.gpt_seg_user_prompt(chunk, block_i, block_total)
        if attempt:
            prompt = prompts.GPT_SEG_RETRY_NOTE.format(reason=reason, lo=lo, hi=hi) + "\n\n" + prompt
        temp = config.LLM_TEMPERATURE + 0.1 * attempt
        try:
            raw = chat(prompts.GPT_SEG_SYSTEM_PROMPT, prompt, temperature=temp, stop_event=stop_event)
        except Aborted:
            raise
        except Exception as e:
            reason = f"请求失败：{type(e).__name__}: {e}"
            log.warning(f"GPT 切段块请求失败（第{attempts}次）: {reason}")
            time.sleep(2)
            if stop_event is not None and stop_event.is_set():
                raise Aborted()
            continue
        segs = _parse_seg_array(raw)
        if not segs:
            reason = "不是合法的 JSON 字符串数组"
            log.warning(f"GPT 切段解析失败（第{attempts}次）: {reason} | 预览: {raw[:120]!r}")
            continue
        slices = _recover_original_slices(chunk, segs)
        if slices is None:
            reason = "每段开头的 8 个字（切点锚点）在原文对不上顺序。请逐字照抄原文，每段按顺序从原文切出，不改写、不增删字"
            log.warning(f"GPT 切段锚点匹配失败（第{attempts}次）: {reason} | 预览: {[s[:14] for s in segs][:8]!r}")
            continue
        ok, why = _seg_lengths_ok(slices, lo, hi)
        if ok:
            lines = [{"text": t, "emotion": ""} for t in slices]
            return {"lines": lines, "fallback": False, "ratio": 1.0, "attempts": attempts,
                    "seconds": round(time.time() - t0, 1), "max_chars": max(len(_nws(t)) for t in slices)}
        reason = why
        log.warning(f"GPT 切段长度不合格（第{attempts}次）: {reason}")
    segs = _gpt_rule_segments(chunk, lo, hi)
    log.warning(f"GPT 切段块走规则兜底：{len(segs)} 条")
    return {"lines": [{"text": t, "emotion": ""} for t in segs], "fallback": True, "ratio": 1.0,
            "attempts": attempts, "seconds": round(time.time() - t0, 1),
            "max_chars": max((len(_nws(t)) for t in segs), default=0)}


def gen_chapter_gpt(work: Path, chapter: dict, ctl=None, on_progress=None, force: bool = False) -> dict:
    """GPT 专用模式的一章切段稿：逐块让模型切段，逐字校验原文，不产生情绪字段。
    显式读写 script_gpt/，绝不读取、覆盖或删除 9B 模式的 script/ 长条标注。"""
    idx = int(chapter["index"])
    old_doc = load_script(work, idx, gpt=True)
    if not force and old_doc:
        return old_doc
    if force:
        part_path(work, idx, gpt=True).unlink(missing_ok=True)
        script_path(work, idx, gpt=True).unlink(missing_ok=True)
    blocks = build_blocks(chapter["text"])
    total = len(blocks)
    pp = part_path(work, idx, gpt=True)
    results: dict[int, dict] = {}
    if pp.exists() and not force:
        for line in pp.read_text(encoding="utf-8").splitlines():
            try:
                obj = json.loads(line)
                if isinstance(obj, dict) and "block" in obj and isinstance(obj.get("lines"), list):
                    results[int(obj["block"])] = obj
            except Exception:
                continue

    for i, blk in enumerate(blocks):
        if i in results:
            continue
        if ctl:
            ctl.checkpoint()
        res = segment_block_gpt(blk["text"], i, total, stop_event=(ctl.stop if ctl else None))
        res["block"] = i
        results[i] = res
        with pp.open("a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
        if on_progress:
            on_progress(i + 1, total, res)

    lines: list[dict] = []
    fallback_blocks = 0
    for i in range(total):
        r = results.get(i)
        if r is None:
            continue
        lines.extend(r["lines"])
        fallback_blocks += int(bool(r.get("fallback")))
    # 最终兜底校验：所有切段拼起来必须与原文逐字一致（忽略空白）
    if _nws("".join(l["text"] for l in lines)) != _nws(chapter["text"]):
        raise RuntimeError(f"GPT 切段稿校验失败：第 {idx} 章拼接后与原文不一致")

    doc = {
        "index": idx,
        "title": chapter["title"],
        "blocks": total,
        "fallback_blocks": fallback_blocks,
        "chars": len(chapter["text"]),
        "lines": lines,
        "mode": "gpt_seg",
        "engine": "sovits",
        "seg_min": config.GPT_SEG_MIN,
        "seg_max": config.GPT_SEG_MAX,
        "ts": time.time(),
    }
    atomic_write_json(script_path(work, idx, gpt=True), doc)
    pp.unlink(missing_ok=True)
    if old_doc is not None and old_doc.get("lines") != lines:
        from . import synth
        synth.invalidate_chapter(work, idx)
    return doc