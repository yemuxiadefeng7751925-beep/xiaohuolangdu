"""逐句合成 + 单句缓存 + 按章拼接（单音色情感版）。
缓存键 = 规则版本|音色|种子|情绪|文本 的 hash：改一行情绪稿或换音色，只重跑受影响的那几句。
全书固定同一个音色 + 同一个采样种子（音色不漂），每条按自己的 emotion 发情绪指令；
断句只在标点处断不硬切；单段加 max_seconds 上限并给截断段补 80ms 淡出。"""
import hashlib
import json
import logging
import os
import time
import zlib
from pathlib import Path

from . import config
from .annotate import atomic_write_json
from .audio import concat_wavs, fade_out_tail, normalize_wav, wav_duration
from .textutil import split_sentences, strip_for_tts
from .tts import TTSError

log = logging.getLogger("nr.synth")

SEG_GAP_MS = 120   # 同一行被切成多段时，段间停顿
SYNTH_VER = 1


def voice_seed(engine: str, voice: str) -> int:
    """整本书固定一个采样种子：同一音色 + 同一种子，逐句音色/腔调不漂。"""
    return zlib.crc32(f"v{SYNTH_VER}|{engine}|{voice}".encode("utf-8")) & 0x7FFFFFFF


def seg_key(engine: str, text: str, voice: str, emotion: str, seed: int) -> str:
    raw = "\u241f".join([f"v{SYNTH_VER}", engine, str(voice), str(seed), emotion or "", text])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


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
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(m, dict) and m.get("ver") == SYNTH_VER and chapter_wav_path(work, idx).exists():
            return m
    except Exception:
        pass
    return None


def invalidate_chapter(work: Path, idx: int) -> None:
    """改稿/换音色后作废该章的合成标记与章节音频：界面回到“未合成”，下次合成按新文本重拼（未改动的句子仍命中 wav 缓存）。"""
    marker_path(work, idx).unlink(missing_ok=True)
    chapter_wav_path(work, idx).unlink(missing_ok=True)


def _synth_retry(adapter, text: str, voice: str, emotion: str, seed: int) -> bytes:
    last: Exception | None = None
    for attempt in range(config.TTS_RETRIES + 1):
        try:
            data = adapter.synth(text, voice, emotion, seed=seed)
            if data and len(data) > 100:
                return data
            last = TTSError("返回空音频")
        except Exception as e:  # 网络/服务忙/模型偶发异常，退避重试
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise TTSError(f"合成失败（{config.TTS_RETRIES + 1} 次）: {type(last).__name__}: {last}")


def synth_chapter(work: Path, chapter: dict, doc: dict, voice: str, adapter,
                  ctl=None, on_progress=None) -> dict:
    """合成一章。on_progress(line_done, line_total, seg_new_total)。返回章节标记 dict。"""
    idx = int(chapter["index"])
    lines = doc.get("lines") or []
    total = len(lines)
    cache = wav_cache_dir(work)
    parts: list[Path] = []
    gaps: list[int] = []
    seg_total = 0
    seed = voice_seed(adapter.name, voice)
    cap_fn = getattr(adapter, "max_seconds_for", None)

    for li, line in enumerate(lines):
        if ctl:
            ctl.checkpoint()
        emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
        text = strip_for_tts(line.get("text", ""))
        if not text:
            continue
        segs = split_sentences(text, config.TTS_MAX_CHARS)
        for si, seg in enumerate(segs):
            if ctl:
                ctl.checkpoint()
            key = seg_key(adapter.name, seg, voice, emotion, seed)
            wpath = cache / f"{key}.wav"
            if not wpath.exists():
                raw = _synth_retry(adapter, seg, voice, emotion, seed)
                normalize_wav(raw, wpath)
                if cap_fn is not None:
                    cap = float(cap_fn(seg))
                    if wav_duration(wpath) >= cap - 0.06:
                        # 触到 max_seconds 硬截断：尾部补淡出，避免拼接时咔哒声
                        fade_out_tail(wpath, 80)
                        log.warning(f"单段触及时长上限被截断：{cap}s | 文本 {seg[:30]!r}")
                seg_total += 1
            parts.append(wpath)
            gaps.append(SEG_GAP_MS if si < len(segs) - 1 else config.LINE_GAP_MS.get(emotion, 220))
        if on_progress:
            on_progress(li + 1, total, seg_total)

    out = chapter_wav_path(work, idx)
    frames = concat_wavs(parts, gaps, out, lead_ms=config.CHAPTER_LEAD_MS, tail_ms=config.CHAPTER_TAIL_MS)
    marker = {
        "index": idx,
        "title": chapter.get("title", ""),
        "ver": SYNTH_VER,
        "voice": voice,
        "frames": frames,
        "duration_s": round(frames / float(config.TTS_SAMPLE_RATE), 3),
        "lines": total,
        "segs": len(parts),
        "new_segs": seg_total,
        "ts": time.time(),
    }
    atomic_write_json(marker_path(work, idx), marker)
    log.info(f"章节合成完成 | 第{idx}章 {chapter.get('title', '')[:20]} | {marker['duration_s']}s | {len(parts)} 段（新合成 {seg_total}）")
    return marker


# ---------------- 逐条朗读（网页“直接朗读”：按句子条目取 WAV，边合成边听，不必等整章/MP3） ----------------
def live_dir(work: Path) -> Path:
    d = work / "live"
    d.mkdir(parents=True, exist_ok=True)
    return d


def line_key(engine: str, voice: str, line: dict) -> str:
    raw = "\u241f".join(["line", f"v{SYNTH_VER}", engine, str(voice),
                         (line.get("emotion") or "").strip(), line.get("text", "")])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def line_audio_path(work: Path, idx: int, li: int, line: dict, voice: str, engine: str) -> Path:
    """单条朗读音频的缓存路径：章节+条目序号+文本/情绪/音色 hash，改稿或换音色自动变新文件。"""
    return live_dir(work) / f"ch{idx:04d}_{li:04d}_{line_key(engine, voice, line)}.wav"


def synth_line(work: Path, idx: int, li: int, line: dict, voice: str, adapter) -> Path:
    """合成一条朗读条目（text+emotion）为一个 WAV：段级走 wav 缓存，整条拼好后再缓存。
    首次约 1~3 秒/句，之后命中缓存直接返回。"""
    out = line_audio_path(work, idx, li, line, voice, adapter.name)
    if out.exists() and out.stat().st_size > 44:
        return out
    emotion = (line.get("emotion") or config.DEFAULT_EMOTION).strip()
    text = strip_for_tts(line.get("text", ""))
    if not text:
        raise TTSError("该条没有可朗读的文字")
    seed = voice_seed(adapter.name, voice)
    cap_fn = getattr(adapter, "max_seconds_for", None)
    cache = wav_cache_dir(work)
    segs = split_sentences(text, config.TTS_MAX_CHARS)
    parts: list[Path] = []
    gaps: list[int] = []
    for si, seg in enumerate(segs):
        key = seg_key(adapter.name, seg, voice, emotion, seed)
        wpath = cache / f"{key}.wav"
        if not wpath.exists():
            raw = _synth_retry(adapter, seg, voice, emotion, seed)
            normalize_wav(raw, wpath)
            if cap_fn is not None:
                cap = float(cap_fn(seg))
                if wav_duration(wpath) >= cap - 0.06:
                    fade_out_tail(wpath, 80)
                    log.warning(f"单段触及时长上限被截断：{cap}s | 文本 {seg[:30]!r}")
        parts.append(wpath)
        gaps.append(SEG_GAP_MS if si < len(segs) - 1 else 0)
    if not parts:
        raise TTSError("该条没有可朗读的文字")
    concat_wavs(parts, gaps, out, lead_ms=60, tail_ms=120)
    return out