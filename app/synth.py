"""逐句合成 + 单句缓存 + 按章拼接（单音色情感版）。
缓存键 = 规则版本|音色|种子|情绪|文本 的 hash：改一行情绪稿或换音色，只重跑受影响的那几句。
全书固定同一个音色 + 同一个采样种子（音色不漂），每条按自己的 emotion 发情绪指令；
断句只在标点处断不硬切；单段加 max_seconds 上限并给截断段补 80ms 淡出。"""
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
from .tts import TTSError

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


def saved_seed(work: Path) -> int | None:
    """用户为本书选定的种子；未设置/非法返回 None（用默认推导值）。"""
    p = seed_path(work)
    if not p.exists():
        return None
    try:
        v = json.loads(p.read_text(encoding="utf-8")).get("seed")
        if isinstance(v, bool) or not isinstance(v, int):
            return None
        if 0 <= v <= 0x7FFFFFFF:
            return v
    except Exception:
        pass
    return None


def book_seed(work: Path, engine: str, voice: str) -> int:
    """本书实际使用种子：优先 seed.json 里选定的，否则退回音色默认种子。"""
    s = saved_seed(work)
    return s if s is not None else voice_seed(engine, voice)


def save_book_seed(work: Path, seed: int | None) -> int | None:
    """保存/重置本书种子。seed=None 表示删掉自定义种子回到默认。"""
    p = seed_path(work)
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


def _synth_retry(adapter, text: str, voice: str, emotion: str, seed: int,
                 overrides: dict | None = None) -> bytes:
    last: Exception | None = None
    for attempt in range(config.TTS_RETRIES + 1):
        try:
            if overrides:
                data = adapter.synth(text, voice, emotion, seed=seed, overrides=overrides)
            else:
                data = adapter.synth(text, voice, emotion, seed=seed)
            if data and len(data) > 100:
                return data
            last = TTSError("返回空音频")
        except Exception as e:  # 网络/服务忙/模型偶发异常，退避重试
            last = e
        time.sleep(1.5 * (attempt + 1))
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
                          adapter, cap_fn, stats: dict, force: bool = False) -> tuple[Path, bool]:
    """取/合成一个分段缓存。返回 (wav 路径, 是否本次新生成)。
    全书固定 base_seed：网络错误、触顶改文本重试、音高异常检测都不换 seed，避免同章出现换嗓。
    首次触顶可通过清洗文本重试；全部仍触顶才补淡出并保留，计入 stats['truncated']。
    force=True 时无视已有段缓存强制重合成（“重合成”按钮必须走这个分支，否则只会拿旧段重新拼接）。"""
    cache = wav_cache_dir(work)
    csig = _cond_sig(work, adapter.name)
    key = seg_key(adapter.name, seg, voice, emotion, base_seed, csig)
    wpath = cache / f"{key}.wav"
    if wpath.exists() and not force:
        return wpath, False
    overrides = _prod_overrides(work, adapter)

    with _SEGMENT_SYNTH_LOCK:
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
            raw = _synth_retry(adapter, attempt_text, voice, emotion, base_seed, overrides=overrides)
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
        emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
        segs = line_tts_segments(line.get("text", ""))
        if not segs:
            if on_progress:
                on_progress(li + 1, total, seg_total)
            continue
        for si, seg in enumerate(segs):
            if ctl:
                ctl.checkpoint()
            wpath, is_new = _synth_segment_cached(work, seg, voice, emotion, seed, adapter, cap_fn, stats, force=force)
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
    out = line_audio_path(work, idx, li, line, voice, engine)
    if out.exists() and out.stat().st_size > 44:
        return True
    segs = line_seg_paths(work, line, voice, engine)
    if not segs:
        return True   # 纯标点/无实词条目：synth_line 会直接落一个短静音，不需要启动语音模型
    return all(p.exists() and p.stat().st_size > 44 for p in segs)


_status_cache: dict[tuple, tuple[tuple, tuple[int, int]]] = {}
_status_lock = threading.Lock()


def _audio_cache_sig(work: Path) -> tuple:
    """live/、wav/ 两个目录的 mtime 签名：目录里新增音频后，逐条就绪统计需要重算。"""
    sig = []
    for sub in ("live", "wav"):
        try:
            sig.append((work / sub).stat().st_mtime_ns)
        except OSError:
            sig.append(0)
    return tuple(sig)


def chapter_lines_status(work: Path, idx: int, doc: dict | None, voice: str, engine: str) -> tuple[int, int]:
    """返回该章逐条朗声音频就绪数量 (ready, total)：整条 live wav 或全部分段缓存齐全都算就绪。
    结果按音频目录签名 + 章节稿 mtime + 种子 + 音色/引擎缓存，避免网页轮询反复扫描每一条文件。"""
    lines = (doc or {}).get("lines") or []
    total = len(lines)
    if not total:
        return 0, 0
    sp = script_path_for(work, idx)
    try:
        st = sp.stat()
        script_sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        script_sig = (0, 0)
    seed = book_seed(work, engine, voice)
    sig = (_audio_cache_sig(work), script_sig, voice, engine, seed, total)
    key = (str(work), idx)
    with _status_lock:
        hit = _status_cache.get(key)
        if hit and hit[0] == sig:
            return hit[1]
    ready = sum(1 for li, ln in enumerate(lines) if line_ready(work, idx, li, ln, voice, engine))
    res = (ready, total)
    with _status_lock:
        if len(_status_cache) > 512:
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
        wpath, _ = _synth_segment_cached(work, seg, voice, emotion, seed, adapter, cap_fn, stats)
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