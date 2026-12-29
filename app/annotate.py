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
from .jsonrepair import normalize_entries, parse_entries
from .segmenter import build_blocks
from .textutil import strip_for_tts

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
def script_dir(work: Path) -> Path:
    d = work / "script"
    d.mkdir(parents=True, exist_ok=True)
    return d


def script_path(work: Path, idx: int) -> Path:
    return script_dir(work) / f"ch{idx:04d}.json"


def part_path(work: Path, idx: int) -> Path:
    return script_dir(work) / f".part_ch{idx:04d}.jsonl"


def load_script(work: Path, idx: int) -> dict | None:
    p = script_path(work, idx)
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
    """生成一章的情绪稿。每完成一块回调 on_progress(块序号, 块总数, 结果)。"""
    idx = int(chapter["index"])
    old_doc = load_script(work, idx)
    if not force and old_doc:
        return old_doc
    if force:
        part_path(work, idx).unlink(missing_ok=True)
        script_path(work, idx).unlink(missing_ok=True)
    blocks = build_blocks(chapter["text"])
    total = len(blocks)
    pp = part_path(work, idx)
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
    atomic_write_json(script_path(work, idx), doc)
    pp.unlink(missing_ok=True)
    if old_doc is not None and old_doc.get("lines") != lines:
        from . import synth
        synth.invalidate_chapter(work, idx)
    return doc