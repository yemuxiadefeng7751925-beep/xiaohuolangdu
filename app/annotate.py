"""情绪标注：调 :8686 的 llama-server 逐块给原文标朗读情绪（只产出 text + emotion）。
特性：按章 .part 断点续传；JSON 修复；输出/原文覆盖率校验；重试失败走规则兜底，保证每一块都有条目。"""
import json
import logging
import os
import re
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import requests

from . import config, progseg, prompts
from .jsonrepair import extract_json_text, normalize_entries, parse_entries
from .segmenter import build_blocks, build_gpt_blocks
from .textutil import _rough_split, partition_clauses, split_clauses, strip_for_tts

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


def chat(system: str, user: str, temperature: float | None = None, top_p: float | None = None,
         max_tokens: int | None = None, stop_event=None) -> str:
    """流式请求 llama-server；stop_event 置位时立刻断流抛 Aborted，不必等整块生成完。
    复杂度 O(输出 token 数)；瓶颈在模型生成速度本身（GTX 1080 上约 1 块/分钟）。"""
    payload = {
        "model": resolve_model(),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
        "top_p": config.LLM_TOP_P if top_p is None else top_p,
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
    """程序切段为唯一切段路径：不再使用模型标注/切段，也不再按引擎切换脚本目录。"""
    return True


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


def _read_script_raw(work: Path, idx: int, gpt: bool | None = None) -> dict | None:
    p = script_path(work, idx, gpt=gpt)
    if not p.exists():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except Exception:
        return None


def _doc_texts(doc: dict) -> list[str] | None:
    """取切段稿有效条目文本；空稿/损坏稿返回 None。"""
    if not isinstance(doc, dict):
        return None
    lines = doc.get("lines")
    if not isinstance(lines, list) or not lines:
        return None
    texts: list[str] = []
    for ln in lines:
        if not isinstance(ln, dict):
            return None
        t = str(ln.get("text") or "")
        if not t.strip():
            return None
        texts.append(t)
    return texts


def gpt_doc_valid(doc: dict) -> bool:
    """程序切段稿统一门禁：模式/版本/非空条目/正文指纹/切段参数指纹全部一致。"""
    if not isinstance(doc, dict):
        return False
    if doc.get("mode") != "program_seg":
        return False
    try:
        if int(doc.get("seg_ver") or 0) != progseg.SEG_VER:
            return False
    except (TypeError, ValueError):
        return False
    texts = _doc_texts(doc)
    if not texts:
        return False
    joined = "".join(texts)
    if doc.get("src_sha1") != progseg.content_sha1(joined):
        return False
    if doc.get("seg_fp") != progseg.seg_fingerprint(joined):
        return False
    return True


def load_script(work: Path, idx: int, gpt: bool | None = None) -> dict | None:
    """读取切段稿。GPT 模式统一过门禁：旧 gpt_seg/旧版本/空稿/指纹不符的稿一律返回 None。"""
    use_gpt = gpt_mode() if gpt is None else bool(gpt)
    doc = _read_script_raw(work, idx, gpt=use_gpt)
    if not doc:
        return None
    if use_gpt and not gpt_doc_valid(doc):
        return None
    if not isinstance(doc.get("lines"), list):
        return None
    return doc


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


# ---------------- GPT 专用模式：纯程序确定性切段（不调用模型） ----------------
def _nws(s: str) -> str:
    return re.sub(r"\s", "", s or "")


def _seg_preview(s: str, limit: int = 28) -> str:
    t = re.sub(r"\s+", " ", (s or "").strip())
    return t if len(t) <= limit else t[:limit] + "…"


def _log_final_segments(tag: str, slices: list[str], status: str = "通过") -> None:
    """逐段记录处理结果：最终第 1..N 段各有一条日志。"""
    total = len(slices)
    for j, s in enumerate(slices, 1):
        log.info(f"程序切段[{tag}] 第{j}段/共{total}段 完成（{status}）："
                 f"{len(_nws(s))}字 | 预览 {_seg_preview(s)!r}")


def _log_clean_events(idx: int, res: dict) -> None:
    """把清洗层每条删除记录（行号、命中规则、删除内容）写入日志。"""
    removed = res.get("removed") or []
    log.info(f"程序切段 第{idx}章 清洗：删除 {len(removed)} 行"
             + ("，明确错字表已修正" if res.get("typo_fixed") else ""))
    for ev in removed:
        extra = f" -> {str(ev.get('after') or '')[:60]!r}" if ev.get("after") else ""
        log.info(f"程序切段 第{idx}章 清洗 第{ev.get('line')}行 命中[{ev.get('rule')}]："
                 f"{str(ev.get('text') or '')[:80]!r}{extra}")


def gpt_chapter_clean(chapter: dict) -> dict:
    """GPT 模式章节清洗：只删明确非正文行，保留正文/对白/原始措辞并记录命中规则。"""
    return progseg.clean_chapter(chapter["text"], title=chapter.get("title"))


def gpt_chapter_text(chapter: dict) -> str:
    """GPT 切段所用清洗后原文。"""
    return gpt_chapter_clean(chapter)["text"]


def gpt_chapter_blocks(chapter: dict) -> list[dict]:
    """程序切段的输入块：清洗后按自然段落边界分组（300~600 字），不跨块切断自然段。"""
    return build_gpt_blocks(gpt_chapter_text(chapter))


def script_ready(work: Path, idx: int, gpt: bool | None = None,
                 chapter: dict | None = None) -> bool:
    """脚本是否可直接复用：必须过统一门禁；传入章节时还要比对清洗正文与切段参数指纹。"""
    use_gpt = gpt_mode() if gpt is None else bool(gpt)
    doc = load_script(work, idx, gpt=use_gpt)
    if not doc:
        return False
    if not use_gpt:
        return bool(doc.get("lines"))
    if not gpt_doc_valid(doc):
        return False
    if chapter is not None:
        clean_text = gpt_chapter_text(chapter)
        if not _nws(clean_text):
            return False
        if doc.get("src_sha1") != progseg.content_sha1(clean_text):
            return False
        if doc.get("seg_fp") != progseg.seg_fingerprint(clean_text):
            return False
        if not _chapter_doc_valid(doc, clean_text):
            return False
    return True


def segment_block_gpt(chunk: str, block_i: int, block_total: int, stop_event=None,
                      title: str | None = None, head: bool = True,
                      allow_short_tail: bool = False) -> dict:
    """纯程序切段单块入口：清洗→句子识别→切段→校验，全程不调用模型。
    校验失败抛 RuntimeError，绝不放行未经校验的结果。"""
    t0 = time.time()
    cleaned = progseg.clean_chapter(chunk, title=title, head=head)
    clean = cleaned["text"]
    tag = f"块{block_i + 1}/{block_total}"
    if cleaned["removed"]:
        for ev in cleaned["removed"]:
            log.info(f"程序切段[{tag}] 清洗 第{ev.get('line')}行 命中[{ev.get('rule')}]："
                     f"{str(ev.get('text') or '')[:80]!r}")
    if not clean.strip():
        raise RuntimeError(f"程序切段[{tag}] 清洗后没有正文，停止任务")
    slices = progseg.segment_text(clean)
    try:
        progseg.validate_segments(clean, slices, allow_short_tail=allow_short_tail)
    except progseg.SegValidationError as e:
        raise RuntimeError(f"程序切段[{tag}] 校验失败：{e}") from e
    _log_final_segments(tag, slices, "程序切段")
    lines = [{"text": t, "emotion": ""} for t in slices]
    return {"lines": lines, "fallback": False, "ratio": 1.0, "attempts": 0,
            "seconds": round(time.time() - t0, 3),
            "max_chars": max(len(_nws(t)) for t in slices),
            "seg_ver": progseg.SEG_VER}


def _chapter_doc_valid(doc: dict, clean_text: str) -> bool:
    """已有切段稿复用闸门：必须与清洗后正文逐字一致、切点合法、段长达标。"""
    if not isinstance(doc, dict):
        return False
    lines = doc.get("lines")
    if not isinstance(lines, list) or not lines or any(not isinstance(l, dict) for l in lines):
        return False
    texts = [str(l.get("text") or "") for l in lines]
    try:
        progseg.validate_segments(clean_text, texts, allow_short_tail=True)
    except progseg.SegValidationError:
        return False
    return True


def gen_chapter_gpt(work: Path, chapter: dict, ctl=None, on_progress=None, force: bool = False) -> dict:
    """GPT 专用模式的一章切段稿：纯程序确定性切段，完全不调用模型。
    每块产出后写断点；最终整章逐字校验，任何校验失败立即抛异常停止任务。"""
    idx = int(chapter["index"])
    prev_doc = load_script(work, idx, gpt=True)
    clean_res = gpt_chapter_clean(chapter)
    clean_text = clean_res["text"]
    _log_clean_events(idx, clean_res)
    expected_src = progseg.content_sha1(clean_text)
    expected_fp = progseg.seg_fingerprint(clean_text)
    if not clean_text.strip():
        log.warning(f"程序切段 第{idx}章 清洗后没有正文（可能只有作者/标题/广告行），生成空切段稿并跳过该章")
        from . import synth
        synth.remove_chapter_outputs(work, idx)
        doc = {
            "index": idx, "title": chapter["title"], "blocks": 0, "fallback_blocks": 0,
            "chars": len(chapter["text"]), "lines": [], "mode": "program_seg",
            "seg_ver": progseg.SEG_VER, "engine": config.tts_engine(), "empty": True,
            "seg_min": config.GPT_SEG_MIN, "seg_max": config.GPT_SEG_MAX,
            "block_target": config.GPT_BLOCK_TARGET, "block_max": config.GPT_BLOCK_MAX,
            "src_sha1": progseg.content_sha1(""), "seg_fp": progseg.seg_fingerprint(""),
            "clean_removed": len(clean_res.get("removed") or []), "ts": time.time(),
        }
        atomic_write_json(script_path(work, idx, gpt=True), doc)
        part_path(work, idx, gpt=True).unlink(missing_ok=True)
        return doc
    old_doc = None
    if (not force and gpt_doc_valid(prev_doc)
            and prev_doc.get("src_sha1") == expected_src
            and prev_doc.get("seg_fp") == expected_fp
            and _chapter_doc_valid(prev_doc, clean_text)):
        old_doc = prev_doc
    if old_doc:
        return old_doc
    # 进入重切：无论旧稿存在与否、是否损坏，旧章节 marker/章节 WAV/旧 live 一律作废
    from . import synth
    removed_outputs = synth.remove_chapter_outputs(work, idx)
    if removed_outputs:
        log.info(f"程序切段 第{idx}章 重切：已清理旧章节产物 {removed_outputs} 个")
    if force:
        part_path(work, idx, gpt=True).unlink(missing_ok=True)
        script_path(work, idx, gpt=True).unlink(missing_ok=True)
    blocks = build_gpt_blocks(clean_text)
    total = len(blocks)
    pp = part_path(work, idx, gpt=True)
    results: dict[int, dict] = {}
    if pp.exists() and not force:
        for line in pp.read_text(encoding="utf-8").splitlines():
            try:
                obj = json.loads(line)
                bi = int(obj["block"])
                if bi < 0 or bi >= total:
                    continue
                if obj.get("fallback") or int(obj.get("seg_ver") or 0) != progseg.SEG_VER:
                    continue
                texts = [str(l.get("text") or "") for l in obj.get("lines", []) if isinstance(l, dict)]
                if not texts or len(texts) != len(obj.get("lines", [])):
                    continue
                if _nws("".join(texts)) != _nws(blocks[bi]["text"]):
                    continue
                progseg.validate_segments(blocks[bi]["text"], texts,
                                          allow_short_tail=(bi == total - 1))
                results[bi] = obj
            except Exception:
                continue

    for i, blk in enumerate(blocks):
        if i in results:
            continue
        if ctl:
            ctl.checkpoint()
        res = segment_block_gpt(blk["text"], i, total, stop_event=(ctl.stop if ctl else None),
                                head=False, allow_short_tail=(i == total - 1))
        res["block"] = i
        results[i] = res
        with pp.open("a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
        if on_progress:
            on_progress(i + 1, total, res)

    lines: list[dict] = []
    for i in range(total):
        r = results.get(i)
        if r is None:
            raise RuntimeError(f"程序切段稿校验失败：第 {idx} 章第 {i + 1} 块缺少通过校验的结果")
        lines.extend(r["lines"])
    all_texts = [str(l.get("text") or "") for l in lines]
    try:
        progseg.validate_segments(clean_text, all_texts, allow_short_tail=True)
    except progseg.SegValidationError as e:
        raise RuntimeError(f"程序切段稿校验失败：第 {idx} 章{e}") from e

    doc = {
        "index": idx,
        "title": chapter["title"],
        "blocks": total,
        "fallback_blocks": 0,
        "chars": len(chapter["text"]),
        "lines": lines,
        "mode": "program_seg",
        "seg_ver": progseg.SEG_VER,
        "engine": config.tts_engine(),
        "seg_min": config.GPT_SEG_MIN,
        "seg_max": config.GPT_SEG_MAX,
        "block_target": config.GPT_BLOCK_TARGET,
        "block_max": config.GPT_BLOCK_MAX,
        "src_sha1": expected_src,
        "seg_fp": expected_fp,
        "clean_removed": len(clean_res.get("removed") or []),
        "ts": time.time(),
    }
    atomic_write_json(script_path(work, idx, gpt=True), doc)
    pp.unlink(missing_ok=True)
    return doc
