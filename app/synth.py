"""逐句合成 + 单句缓存 + 按章拼接（单音色情感版）。
缓存键 = 规则版本|音色|种子|情绪|文本 的 hash：改一行情绪稿或换音色，只重跑受影响的那几句。
全书固定同一个音色 + 同一个采样种子（音色不漂），每条按自己的 emotion 发情绪指令；
断句只在标点处断不硬切；单段加 max_seconds 上限并给截断段补 80ms 淡出。"""
import contextlib
import hashlib
import json
import logging
import os
import re
import threading
import time
import wave
import zlib
from pathlib import Path

from . import config, voiceguard
from .annotate import atomic_write_json, load_script, script_path as script_path_for
from .audio import concat_wavs, fade_out_tail, normalize_wav, wav_duration
from .textutil import has_speakable, tts_segments
from .tts import TTSError, TTSAborted

log = logging.getLogger("nr.synth")

SEG_GAP_MS = 120   # 同一行被切成多段时，段间停顿
SYNTH_VER = 1
# 后台“只合成语音”和网页直接朗读共用同一个 speech.cpp 服务与段级缓存：
# 真正请求模型的段合成串行化，避免并发请求抢同一服务/重复写同一 wav；命中缓存的分支不拿锁。
_SEGMENT_SYNTH_LOCK = threading.RLock()


def voice_seed(engine: str, voice: str) -> int:
    """默认采样种子：同一音色 + 同一种子，逐句音色/腔调不漂。"""
    return zlib.crc32(f"v{SYNTH_VER}|{engine}|{voice}".encode("utf-8")) & 0x7FFFFFFF


def seed_path(work: Path) -> Path:
    return work / "seed.json"


_seed_cache: dict[str, tuple[tuple | None, int | None]] = {}


def saved_seed(work: Path) -> int | None:
    """用户为本书选定的种子；未设置/非法返回 None（用默认推导值）。按 seed.json mtime 缓存，逐条状态计算里不再反复读盘。"""
    p = seed_path(work)
    try:
        st = p.stat()
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        sig = None
    key = str(p)
    hit = _seed_cache.get(key)
    if hit and hit[0] == sig:
        return hit[1]
    val = None
    if sig is not None:
        try:
            v = json.loads(p.read_text(encoding="utf-8")).get("seed")
            if not isinstance(v, bool) and isinstance(v, int) and 0 <= v <= 0x7FFFFFFF:
                val = v
        except Exception:
            val = None
    if len(_seed_cache) > 512:
        _seed_cache.clear()
    _seed_cache[key] = (sig, val)
    return val


def book_seed(work: Path, engine: str, voice: str) -> int:
    """本书实际使用种子：优先 seed.json 里选定的，否则退回音色默认种子。"""
    s = saved_seed(work)
    return s if s is not None else voice_seed(engine, voice)


def save_book_seed(work: Path, seed: int | None) -> int | None:
    """保存/重置本书种子。seed=None 表示删掉自定义种子回到默认。"""
    p = seed_path(work)
    _seed_cache.pop(str(p), None)   # 写完立即失效，下一次读取按新文件 mtime 重算
    if seed is None:
        p.unlink(missing_ok=True)
        return None
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0 or seed > 0x7FFFFFFF:
        raise ValueError("种子必须是 0 ~ 2147483647 的整数")
    work.mkdir(parents=True, exist_ok=True)
    tmp = work / "seed.json.tmp"
    tmp.write_text(json.dumps({"seed": seed}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)
    return seed


def seg_key(engine: str, text: str, voice: str, emotion: str, seed: int, cond_sig: str = "") -> str:
    raw = "\u241f".join([f"v{SYNTH_VER}", engine, str(voice), str(seed), emotion or "", cond_sig, text])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def _is_sovits_engine(engine: str) -> bool:
    return str(engine or "").startswith("sovits")


def gpt_conditions(work: Path) -> dict | None:
    """本书正式 GPT 合成条件（锁定 0.92/0.98/50 + 选种子时的参考音频/参考文本/语速）。"""
    try:
        from . import gptseed
        return gptseed.production_conditions(work.name)
    except Exception:
        log.exception(f"读取正式 GPT 条件失败 | {work.name}")
        return None


def _cond_sig(work: Path, engine: str) -> str:
    """GPT 生产条件签名：只给 sovits 链路加进缓存键，Qwen3 仍为空串保持旧缓存命中。"""
    if not _is_sovits_engine(engine):
        return ""
    try:
        from . import gptseed
        return gptseed.conditions_signature(work.name)
    except Exception:
        log.exception(f"计算 GPT 生产条件签名失败 | {work.name}")
        return ""


def _prod_overrides(work: Path, adapter) -> dict | None:
    """GPT 正式合成每次请求带上锁定条件与本书参考文本；Qwen3 路径仍走原无 overrides 逻辑。"""
    if not _is_sovits_engine(getattr(adapter, "name", "")):
        return None
    c = gpt_conditions(work)
    if not c:
        return None
    return {
        "temperature": c["temperature"],
        "top_p": c["top_p"],
        "top_k": c["top_k"],
        "speed": c["speed"],
        "sample_steps": c["sample_steps"],
        "cfg_rate": c["cfg_rate"],
        "prompt_text": c.get("ref_text") or "",
        "prompt_language": c.get("ref_language") or "zh",
        "text_language": c.get("text_language") or "all_zh",
        "cut_punc": c.get("cut_punc") or "",
    }


def wav_cache_dir(work: Path) -> Path:
    d = work / "wav"
    d.mkdir(parents=True, exist_ok=True)
    return d


def synth_dir(work: Path) -> Path:
    d = work / "synth"
    d.mkdir(parents=True, exist_ok=True)
    return d


def chapter_wav_path(work: Path, idx: int) -> Path:
    return synth_dir(work) / f"ch{idx:04d}.wav"


def marker_path(work: Path, idx: int) -> Path:
    return synth_dir(work) / f"ch{idx:04d}.json"


def load_marker(work: Path, idx: int) -> dict | None:
    p = marker_path(work, idx)
    if not p.exists():
        return None
    # 旧切段稿（gpt_seg/旧版本/空稿/指纹不符）对应的 marker 一律视为无效，所有下游入口统一拒绝
    if not load_script(work, idx):
        return None
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(m, dict) and m.get("ver") == SYNTH_VER and chapter_wav_path(work, idx).exists():
            # sovits 章节成品必须与当前锁定生成条件一致，旧参数/旧参考文本的章节不算已合成
            if config.is_clone_voice(str(m.get("voice") or "")):
                if m.get("cond_sig") != _cond_sig(work, "sovits"):
                    return None
            return m
    except Exception:
        pass
    return None


def invalidate_chapter(work: Path, idx: int) -> None:
    """改稿/换音色后作废该章的合成标记与章节音频：界面回到“未合成”，下次合成按新文本重拼（未改动的句子仍命中 wav 缓存）。"""
    marker_path(work, idx).unlink(missing_ok=True)
    chapter_wav_path(work, idx).unlink(missing_ok=True)


def invalidate_all_chapters(work: Path) -> int:
    """换种子/换音色后作废所有章节成品标记与 wav，不删段缓存（新 seed 的段键不同，旧缓存不会命中）。"""
    n = 0
    d = synth_dir(work)
    for p in d.glob("ch*.json"):
        try:
            idx = int(p.stem[2:])
        except ValueError:
            continue
        invalidate_chapter(work, idx)
        n += 1
    return n


def line_tts_segments(text: str) -> list[str]:
    """程序切段是唯一切段路径：条目本身就是原文片段，原样整条送合成，不再清洗、不再二次拆段。"""
    s = (text or "").strip()
    return [s] if s and has_speakable(s) else []


@contextlib.contextmanager
def _segment_lock(ctl=None):
    """等段级合成锁；等待期间用户点“停止”立刻抛 TTSAborted，不用等其他线程（如直接朗读）用完锁。"""
    while not _SEGMENT_SYNTH_LOCK.acquire(timeout=0.2):
        if ctl is not None and ctl.stop.is_set():
            raise TTSAborted("用户已停止")
    try:
        yield
    finally:
        _SEGMENT_SYNTH_LOCK.release()


def _sleep_abortable(sec: float, ctl=None) -> None:
    """重试退避等待；期间收到停止指令立刻醒来抛 TTSAborted，不再发下一次请求。"""
    end = time.time() + max(0.0, sec)
    while True:
        if ctl is not None and ctl.stop.is_set():
            raise TTSAborted("用户已停止")
        left = end - time.time()
        if left <= 0:
            return
        time.sleep(min(0.1, left))


def _synth_retry(adapter, text: str, voice: str, emotion: str, seed: int,
                 overrides: dict | None = None, ctl=None, log_tag: str = "") -> bytes:
    last: Exception | None = None
    for attempt in range(config.TTS_RETRIES + 1):
        if ctl is not None and ctl.stop.is_set():
            raise TTSAborted("用户已停止")
        try:
            kw = {"ctl": ctl, "log_tag": log_tag} if ctl is not None else {"log_tag": log_tag}
            if overrides:
                data = adapter.synth(text, voice, emotion, seed=seed, overrides=overrides, **kw)
            else:
                data = adapter.synth(text, voice, emotion, seed=seed, **kw)
            if data and len(data) > 100:
                return data
            last = TTSError("返回空音频")
        except TTSAborted:
            raise   # 用户停止导致的中断：不是失败，绝不重试
        except Exception as e:  # 网络/服务忙/模型偶发异常，退避重试
            if ctl is not None and ctl.stop.is_set():
                raise TTSAborted("用户已停止")
            last = e
        _sleep_abortable(1.5 * (attempt + 1), ctl)
    raise TTSError(f"合成失败（{config.TTS_RETRIES + 1} 次）: {type(last).__name__}: {last}")


def _retry_text(seg: str, attempt: int) -> str:
    """触顶重试只改文本、不改 seed：保持同一说话人音色，避免换 seed 导致换嗓。
    attempt 1 去括号/引号，attempt 2 再把省略号和连续停顿压成普通逗号。"""
    if attempt >= 1:
        plain = re.sub(r"[（）()\[\]【】“”‘’\"']", "", seg).strip()
        if plain and has_speakable(plain):
            seg = plain
    if attempt >= 2:
        plain = re.sub(r"…+|\.{3,}", "，", seg)
        plain = re.sub(r"[，、；,;]{2,}", "，", plain).strip("，、；,; ")
        if plain and has_speakable(plain):
            return plain
    return seg


def _pitch_range(voice: str) -> tuple[float, float] | None:
    info = config.QWEN3_SPEAKERS.get(voice)
    if not info:
        return None
    return config.TTS_PITCH_RANGE_FEMALE if info[1] == "女" else config.TTS_PITCH_RANGE_MALE


def _pitch_ok(wav_path: Path, voice: str) -> tuple[bool, float | None]:
    if not config.TTS_PITCH_GUARD:
        return True, None
    rng = _pitch_range(voice)
    if not rng:
        return True, None
    f0 = voiceguard.median_f0(wav_path)
    if f0 is None:
        return True, None
    return (rng[0] <= f0 <= rng[1]), f0


def _synth_segment_cached(work: Path, seg: str, voice: str, emotion: str, base_seed: int,
                          adapter, cap_fn, stats: dict, force: bool = False,
                          ctl=None, log_tag: str = "") -> tuple[Path, bool]:
    """取/合成一个分段缓存。返回 (wav 路径, 是否本次新生成)。
    全书固定 base_seed：网络错误、触顶改文本重试、音高异常检测都不换 seed，避免同章出现换嗓。
    首次触顶可通过清洗文本重试；全部仍触顶才补淡出并保留，计入 stats['truncated']。
    force=True 时无视已有段缓存强制重合成（“重合成”按钮必须走这个分支，否则只会拿旧段重新拼接）。
    ctl 用于“停止”：请求阻塞期间可被立刻中断，中断后不写缓存（不会留下半截音频）。"""
    cache = wav_cache_dir(work)
    csig = _cond_sig(work, adapter.name)
    key = seg_key(adapter.name, seg, voice, emotion, base_seed, csig)
    wpath = cache / f"{key}.wav"
    if wpath.exists() and not force:
        return wpath, False
    overrides = _prod_overrides(work, adapter)

    with _segment_lock(ctl):
        # 等锁期间可能已有另一个线程（后台合成或直接朗读）把同一段写好；再查一次缓存。
        if wpath.exists() and not force:
            return wpath, False
        cap = float(cap_fn(seg)) if cap_fn is not None else None
        attempts = max(1, int(config.TTS_TRUNC_RETRIES) + 1)
        hit_once = False
        saved_ok = False
        last_dur = 0.0
        for attempt in range(attempts):
            attempt_text = _retry_text(seg, attempt)
            # 整本书固定 base_seed 保持音色；触顶重试只改写文本，绝不换 seed。
            raw = _synth_retry(adapter, attempt_text, voice, emotion, base_seed, overrides=overrides,
                               ctl=ctl, log_tag=log_tag)
            normalize_wav(raw, wpath)
            last_dur = wav_duration(wpath)
            hit = cap is not None and last_dur >= cap - 0.06
            if hit:
                pass
            else:
                # 音高守卫只做检测与告警：F0 越界也不重新生成、不改变 seed。
                ok, f0 = _pitch_ok(wpath, voice)
                if not ok:
                    stats["pitch_fail"] += 1
                    log.warning(f"音高守卫：检测到基频 F0={f0} 赫兹，越出 {voice} 音域，保留当前结果且不更换随机种子 | 文本 {seg[:24]!r}")
            if not hit:
                saved_ok = True
                if attempt > 0:
                    stats["recovered"] += 1
                break
            hit_once = True
            if attempt < attempts - 1:
                stats["retried"] += 1
                log.info(f"单段触及时长上限，改文本重试（第{attempt + 1}次，随机种子固定）：{last_dur:.1f} 秒/{cap} 秒 | 文本 {seg[:24]!r}")
                continue
            # 最后一次仍触顶：尾部补淡出避免拼接咔哒声，并计入汇总告警
            fade_out_tail(wpath, 80)

        stats["new"] += 1
        if hit_once:
            stats["hit"] += 1
            if saved_ok:
                pass
            else:
                stats["truncated"] += 1
        return wpath, True


def synth_chapter(work: Path, chapter: dict, doc: dict, voice: str, adapter,
                  ctl=None, on_progress=None, force: bool = False) -> dict:
    """合成一章。on_progress(line_done, line_total, seg_new_total)。返回章节标记 dict。"""
    idx = int(chapter["index"])
    lines = doc.get("lines") or []
    total = len(lines)
    if not total:
        raise TTSError(f"第{idx}章切段稿没有可朗读条目，拒绝生成空音频")
    parts: list[Path] = []
    gaps: list[int] = []
    seg_total = 0
    seed = book_seed(work, adapter.name, voice)
    cap_fn = getattr(adapter, "max_seconds_for", None)
    stats = {"new": 0, "hit": 0, "retried": 0, "recovered": 0, "truncated": 0, "pitch_retry": 0, "pitch_fail": 0}
    for li, line in enumerate(lines):
        if ctl:
            ctl.checkpoint()
        # 语音服务日志只记录段落编号（第几章第几条），不带正文与音色名
        line_tag = f"第{idx}章 第{li + 1}/{total}条"
        emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
        segs = line_tts_segments(line.get("text", ""))
        if not segs:
            if on_progress:
                on_progress(li + 1, total, seg_total)
            continue
        for si, seg in enumerate(segs):
            if ctl:
                ctl.checkpoint()
            wpath, is_new = _synth_segment_cached(work, seg, voice, emotion, seed, adapter, cap_fn, stats,
                                                  force=force, ctl=ctl, log_tag=line_tag)
            if is_new:
                seg_total += 1
            parts.append(wpath)
            gaps.append(SEG_GAP_MS if si < len(segs) - 1 else config.LINE_GAP_MS.get(emotion, 220))
        if on_progress:
            on_progress(li + 1, total, seg_total)

    if not parts:
        raise TTSError(f"第{idx}章没有可朗读文本，拒绝生成静音成品")
    out = chapter_wav_path(work, idx)
    frames = concat_wavs(parts, gaps, out, lead_ms=config.CHAPTER_LEAD_MS, tail_ms=config.CHAPTER_TAIL_MS)
    marker = {
        "index": idx,
        "title": chapter.get("title", ""),
        "ver": SYNTH_VER,
        "voice": voice,
        "cond_sig": _cond_sig(work, adapter.name),
        "frames": frames,
        "duration_s": round(frames / float(config.TTS_SAMPLE_RATE), 3),
        "lines": total,
        "segs": len(parts),
        "new_segs": seg_total,
        "ts": time.time(),
    }
    atomic_write_json(marker_path(work, idx), marker)
    if stats["hit"]:
        log.warning(f"第{idx}章音频触顶汇总：新生成 {stats['new']} 段，触发上限 {stats['hit']} 段"
                    f"（改文本重试 {stats['retried']} 次，成功恢复 {stats['recovered']} 段，仍截断 {stats['truncated']} 段，随机种子固定）")
    log.info(f"章节合成完成 | 第{idx}章 {chapter.get('title', '')[:20]} | {marker['duration_s']} 秒 | {len(parts)} 段（新合成 {seg_total}）")
    return marker


# ---------------- 逐条朗读（网页“直接朗读”：按句子条目取 WAV，边合成边听，不必等整章/MP3） ----------------
def live_dir(work: Path) -> Path:
    d = work / "live"
    d.mkdir(parents=True, exist_ok=True)
    return d


def line_ctx(work: Path, engine: str, voice: str) -> dict:
    """一章逐条状态计算共用的上下文：种子/GPT 条件签名只解析一次，避免逐条重复读配置和扫样本目录。"""
    seed = book_seed(work, engine, voice)
    return {
        "engine": engine,
        "voice": voice,
        "seed": seed,
        "default_seed": voice_seed(engine, voice),
        "csig": _cond_sig(work, engine),
    }


def _ctx_key(ctx: dict) -> tuple:
    return (ctx["engine"], ctx["voice"], ctx["seed"], ctx["default_seed"], ctx["csig"])


def _line_key_ctx(line: dict, ctx: dict) -> str:
    """与 line_key 完全一致的条目缓存键（种子/条件签名由 ctx 传入，不再逐条重算）。"""
    emo = (line.get("emotion") or "").strip()
    text = line.get("text", "")
    csig = ctx["csig"]
    if not csig and ctx["seed"] == ctx["default_seed"]:
        # 默认种子沿用旧 hash 方案，避免全库已有逐条缓存全部失效
        raw = "\u241f".join(["line", f"v{SYNTH_VER}", ctx["engine"], str(ctx["voice"]), emo, text])
    else:
        raw = "\u241f".join(["line", f"v{SYNTH_VER}", ctx["engine"], str(ctx["voice"]),
                             str(ctx["seed"]), emo, csig, text])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _seg_names_ctx(line: dict, ctx: dict) -> list[str]:
    """与 line_seg_paths 完全一致的分段缓存文件名列表（不含目录）。"""
    emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
    segs = line_tts_segments(line.get("text", ""))
    if not segs:
        return []
    return [f"{seg_key(ctx['engine'], seg, ctx['voice'], emotion, ctx['seed'], ctx['csig'])}.wav"
            for seg in segs]


def _line_ready_ctx(work: Path, idx: int, li: int, line: dict, ctx: dict,
                    live: dict[str, int] | None = None, wav: dict[str, int] | None = None) -> bool:
    """单条是否已就绪。live/wav 传入目录文件名→大小索引时不再逐条 stat 磁盘。"""
    live_name = f"ch{idx:04d}_{li:04d}_{_line_key_ctx(line, ctx)}.wav"
    if live is None:
        p = work / "live" / live_name
        try:
            if p.exists() and p.stat().st_size > 44:
                return True
        except OSError:
            pass
    elif live.get(live_name, 0) > 44:
        return True
    seg_names = _seg_names_ctx(line, ctx)
    if not seg_names:
        return True   # 纯标点/无实词条目：synth_line 会直接落一个短静音，不需要启动语音模型
    if wav is None:
        d = work / "wav"
        for n in seg_names:
            p = d / n
            try:
                if not (p.exists() and p.stat().st_size > 44):
                    return False
            except OSError:
                return False
        return True
    return all(wav.get(n, 0) > 44 for n in seg_names)


def line_key(work: Path, engine: str, voice: str, line: dict, seed: int | None = None) -> str:
    emo = (line.get("emotion") or "").strip()
    text = line.get("text", "")
    csig = _cond_sig(work, engine)
    if not csig and (seed is None or seed == voice_seed(engine, voice)):
        # 默认种子沿用旧 hash 方案，避免全库已有逐条缓存全部失效
        raw = "\u241f".join(["line", f"v{SYNTH_VER}", engine, str(voice), emo, text])
    else:
        raw = "\u241f".join(["line", f"v{SYNTH_VER}", engine, str(voice), str(seed), emo, csig, text])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def line_audio_path(work: Path, idx: int, li: int, line: dict, voice: str, engine: str) -> Path:
    """单条朗读音频的缓存路径：章节+条目序号+文本/情绪/音色/种子 hash，改稿、换音色或换种子自动变新文件。"""
    seed = book_seed(work, engine, voice)
    return live_dir(work) / f"ch{idx:04d}_{li:04d}_{line_key(work, engine, voice, line, seed)}.wav"


def line_seg_paths(work: Path, line: dict, voice: str, engine: str) -> list[Path]:
    """一条朗读条目按 TTS_MAX_CHARS 切出的每一段，对应的段级缓存 wav 路径（分段 key 与 synth_line 完全一致）。"""
    emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
    segs = line_tts_segments(line.get("text", ""))
    if not segs:
        return []
    seed = book_seed(work, engine, voice)
    cache = wav_cache_dir(work)
    csig = _cond_sig(work, engine)
    return [cache / f"{seg_key(engine, seg, voice, emotion, seed, csig)}.wav"
            for seg in segs]


def line_ready(work: Path, idx: int, li: int, line: dict, voice: str, engine: str) -> bool:
    """这一条是否“不用模型也能出声”：整条 wav 已在 live 缓存，或它每一段的 wav 都已在段级缓存
    （synth_line 会直接拿段缓存拼接，不会调语音服务）。纯标点条目不送 TTS，直接写静音也算就绪，
    调用方据此决定要不要拉起 TTS 模型。"""
    return _line_ready_ctx(work, idx, li, line, line_ctx(work, engine, voice))


def lines_ready_flags(work: Path, idx: int, lines: list, voice: str, engine: str) -> list[bool]:
    """整章逐条就绪表：种子/条件上下文只解析一次，逐条直接检查磁盘（网页预取整章就绪表用）。"""
    ctx = line_ctx(work, engine, voice)
    return [_line_ready_ctx(work, idx, li, ln, ctx) for li, ln in enumerate(lines)]


_status_cache: dict[tuple, tuple[tuple, tuple[int, int]]] = {}
_status_lock = threading.Lock()

# 音频目录索引：目录名 → 文件大小，按目录 mtime/size 缓存（NTFS 新增/替换/删除文件都会更新目录 mtime）。
# 逐条就绪统计不再为每一条 line 调 stat，也不再因为另一个章节写入音频就逐条重扫所有章节。
_dir_index_cache: dict[str, tuple[tuple, dict[str, int]]] = {}
_dir_index_lock = threading.Lock()


def _dir_size_map(d: Path) -> tuple[tuple, dict[str, int]]:
    try:
        st = d.stat()
        dsig = (st.st_mtime_ns, st.st_size)
    except OSError:
        return (0, 0), {}
    key = str(d)
    with _dir_index_lock:
        hit = _dir_index_cache.get(key)
        if hit and hit[0] == dsig:
            return hit
    sizes: dict[str, int] = {}
    try:
        with os.scandir(d) as it:
            for e in it:
                if not e.name.endswith(".wav"):
                    continue
                try:
                    if e.is_file():
                        sizes[e.name] = e.stat().st_size
                except OSError:
                    continue
    except OSError:
        pass
    with _dir_index_lock:
        if len(_dir_index_cache) > 256:
            _dir_index_cache.clear()
        _dir_index_cache[key] = (dsig, sizes)
    return dsig, sizes


def audio_dir_pairs(work: Path) -> tuple:
    """live/、wav/ 两个音频目录的 ((签名, 索引), (签名, 索引))，整书统计一次取好供逐章复用。"""
    return _dir_size_map(work / "live"), _dir_size_map(work / "wav")


def audio_dirs_sig(work: Path) -> tuple[tuple, tuple]:
    """live/、wav/ 两个音频目录的当前索引签名（供上层逐章状态缓存复用同一套失效判断）。"""
    (ls, _), (ws, _) = audio_dir_pairs(work)
    return ls, ws


def chapter_status_token(work: Path, idx: int, total: int, voice: str, engine: str,
                         ctx: dict | None = None, live_sig: tuple | None = None,
                         wav_sig: tuple | None = None, script_sig: tuple | None = None) -> tuple:
    """该章逐条就绪统计的缓存签名：生成条件/种子 + 章节稿 mtime + 条目数 + 音频目录索引签名。"""
    if ctx is None:
        ctx = line_ctx(work, engine, voice)
    if live_sig is None or wav_sig is None:
        ls, ws = audio_dirs_sig(work)
        live_sig = ls if live_sig is None else live_sig
        wav_sig = ws if wav_sig is None else wav_sig
    if script_sig is None:
        try:
            st = script_path_for(work, idx).stat()
            script_sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            script_sig = (0, 0)
    return (_ctx_key(ctx), script_sig, int(total), live_sig, wav_sig)


def _audio_cache_sig(work: Path) -> tuple:
    """live/、wav/ 两个目录的 mtime 签名（兼容旧调用）。"""
    sig = []
    for sub in ("live", "wav"):
        try:
            sig.append((work / sub).stat().st_mtime_ns)
        except OSError:
            sig.append(0)
    return tuple(sig)


# 逐章条目文件名预案：同一章在切段稿/生成条件/种子不变时，每条 live 文件名与分段缓存文件名固定，
# 只需算一次 hash；之后音频落盘只做目录索引比对，不再逐条重算 hash 和解析情绪文本。
_plan_cache: dict[tuple, tuple[tuple, list]] = {}
_plan_lock = threading.Lock()


def _chapter_plan(work: Path, idx: int, lines: list, ctx: dict, script_sig: tuple) -> list:
    key = (str(work), int(idx))
    psig = (_ctx_key(ctx), script_sig, len(lines))
    with _plan_lock:
        hit = _plan_cache.get(key)
        if hit and hit[0] == psig:
            return hit[1]
    plan = []
    for li, ln in enumerate(lines):
        live_name = f"ch{idx:04d}_{li:04d}_{_line_key_ctx(ln, ctx)}.wav"
        plan.append((live_name, tuple(_seg_names_ctx(ln, ctx))))
    with _plan_lock:
        if len(_plan_cache) > 8192:
            _plan_cache.clear()
        _plan_cache[key] = (psig, plan)
    return plan


def chapter_lines_status(work: Path, idx: int, doc: dict | None, voice: str, engine: str,
                         ctx: dict | None = None, dirs: tuple | None = None,
                         script_sig: tuple | None = None) -> tuple[int, int]:
    """返回该章逐条朗声音频就绪数量 (ready, total)：整条 live wav 或全部分段缓存齐全都算就绪。
    结果按本章相关签名缓存（生成条件/种子/章节稿/音频目录索引），并用目录索引批量比对，避免逐条读配置和 stat。
    dirs=(live_pair, wav_pair) 与 script_sig 可由上层一次算好传入，整书统计时不再逐章 stat 目录。"""
    lines = (doc or {}).get("lines") or []
    total = len(lines)
    if not total:
        return 0, 0
    if ctx is None:
        ctx = line_ctx(work, engine, voice)
    if dirs is None:
        dirs = (_dir_size_map(work / "live"), _dir_size_map(work / "wav"))
    (live_sig, live), (wav_sig, wav) = dirs
    if script_sig is None:
        try:
            st = script_path_for(work, idx).stat()
            script_sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            script_sig = (0, 0)
    sig = chapter_status_token(work, idx, total, voice, engine, ctx, live_sig, wav_sig, script_sig=script_sig)
    key = (str(work), idx)
    with _status_lock:
        hit = _status_cache.get(key)
        if hit and hit[0] == sig:
            return hit[1]
    plan = _chapter_plan(work, idx, lines, ctx, script_sig)
    ready = 0
    for live_name, seg_names in plan:
        if live.get(live_name, 0) > 44:
            ready += 1
            continue
        if not seg_names:
            ready += 1   # 纯标点/无实词条目：synth_line 会直接落一个短静音，不需要启动语音模型
        elif len(seg_names) == 1:
            if wav.get(seg_names[0], 0) > 44:
                ready += 1
        elif all(wav.get(n, 0) > 44 for n in seg_names):
            ready += 1
    res = (ready, total)
    with _status_lock:
        if len(_status_cache) > 2048:
            _status_cache.clear()
        _status_cache[key] = (sig, res)
    return res


def chapter_has_audio(work: Path, idx: int, doc: dict | None, voice: str, engine: str) -> bool:
    """该章是否已有可用音频：章节级成品已生成，或全部逐条音频已就绪（待拼接）。"""
    if load_marker(work, idx):
        return True
    ready, total = chapter_lines_status(work, idx, doc, voice, engine)
    return total > 0 and ready == total


def finalize_chapter_from_live(work: Path, chapter: dict, doc: dict, voice: str, adapter,
                               ctl=None, on_progress=None) -> dict | None:
    """把已齐全的逐条 live 音频拼成章节 WAV + 标记，不调用语音模型。
    用于后台强制合成被中断、但逐条缓存已全部落盘的恢复场景；仍有缺条时返回 None。"""
    idx = int(chapter["index"])
    lines = doc.get("lines") or []
    total = len(lines)
    if not total:
        return None
    ready, _ = chapter_lines_status(work, idx, doc, voice, adapter.name)
    if ready != total:
        return None
    parts: list[Path] = []
    gaps: list[int] = []
    for li, line in enumerate(lines):
        if ctl:
            ctl.checkpoint()
        p = line_audio_path(work, idx, li, line, voice, adapter.name)
        if not (p.exists() and p.stat().st_size > 44):
            # 段缓存齐全但整条 live 缺失：synth_line 只拼段缓存（line_ready 已确认不会请求模型）
            synth_line(work, idx, li, line, voice, adapter)
        parts.append(p)
        emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
        gaps.append(config.LINE_GAP_MS.get(emotion, 220) if li < total - 1 else 0)
        if on_progress:
            on_progress(li + 1, total)
    out = chapter_wav_path(work, idx)
    frames = concat_wavs(parts, gaps, out, lead_ms=config.CHAPTER_LEAD_MS, tail_ms=config.CHAPTER_TAIL_MS)
    marker = {
        "index": idx,
        "title": chapter.get("title", ""),
        "ver": SYNTH_VER,
        "voice": voice,
        "cond_sig": _cond_sig(work, adapter.name),
        "frames": frames,
        "duration_s": round(frames / float(config.TTS_SAMPLE_RATE), 3),
        "lines": total,
        "segs": total,
        "new_segs": 0,
        "source": "live",
        "ts": time.time(),
    }
    atomic_write_json(marker_path(work, idx), marker)
    log.info(f"章节音频拼接完成（复用逐条缓存，未调用模型） | 第{idx}章 {chapter.get('title', '')[:20]} | {marker['duration_s']} 秒 | {total} 条")
    return marker


def remove_chapter_outputs(work: Path, idx: int) -> int:
    """强制重合成前清掉这一章的旧逐条缓存、章节成品 WAV 和标记；
    不清段级缓存（force=True 会在合成时逐段覆盖），避免误删别的书共用段缓存导致全库重算。"""
    removed = 0
    live = work / "live"
    if live.exists():
        for p in live.glob(f"ch{idx:04d}_*.wav"):
            try:
                p.unlink(); removed += 1
            except OSError:
                pass
    for p in (chapter_wav_path(work, idx), marker_path(work, idx)):
        if p.exists():
            try:
                p.unlink(); removed += 1
            except OSError:
                pass
    return removed


def _write_silence_wav(out: Path, ms: int = 280) -> Path:
    """给纯标点/无实词条目落一个短静音 WAV，让朗读能正常跳过它而不报错。"""
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, int(config.TTS_SAMPLE_RATE * ms / 1000))
    tmp = out.with_name(out.name + f".{os.getpid()}.tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(config.TTS_SAMPLE_RATE)
        w.writeframes(b"\x00\x00" * frames)
    os.replace(tmp, out)
    return out


def synth_line(work: Path, idx: int, li: int, line: dict, voice: str, adapter) -> Path:
    """合成一条朗读条目（text+emotion）为一个 WAV：段级走 wav 缓存，整条拼好后再缓存。
    首次约 1~3 秒/句，之后命中缓存直接返回。"""
    out = line_audio_path(work, idx, li, line, voice, adapter.name)
    if out.exists() and out.stat().st_size > 44:
        return out
    emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
    seed = book_seed(work, adapter.name, voice)
    cap_fn = getattr(adapter, "max_seconds_for", None)
    segs = line_tts_segments(line.get("text", ""))
    if not segs:
        # 旧情绪稿里的纯标点/纯省略号条目：不报错、不启动模型，直接生成短静音占位缓存
        _write_silence_wav(out)
        log.info(f"第{idx}章第{li}条没有可朗读文字，已写入静音占位")
        return out
    parts: list[Path] = []
    gaps: list[int] = []
    stats = {"new": 0, "hit": 0, "retried": 0, "recovered": 0, "truncated": 0, "pitch_fail": 0}
    for si, seg in enumerate(segs):
        wpath, _ = _synth_segment_cached(work, seg, voice, emotion, seed, adapter, cap_fn, stats,
                                         log_tag=f"第{idx}章 第{li + 1}条")
        parts.append(wpath)
        gaps.append(SEG_GAP_MS if si < len(segs) - 1 else 0)
    if stats["hit"]:
        if stats["truncated"]:
            log.warning(f"单条朗读音频触顶汇总：重试 {stats['retried']} 次，成功恢复 {stats['recovered']} 段，仍截断 {stats['truncated']} 段")
        else:
            log.info(f"单条朗读音频触顶已恢复：重试 {stats['retried']} 次，恢复 {stats['recovered']} 段")
    if not parts:
        raise TTSError("该条没有可朗读的文字")
    concat_wavs(parts, gaps, out, lead_ms=60, tail_ms=120)
    return out