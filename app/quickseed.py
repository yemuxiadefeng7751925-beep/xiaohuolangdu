"""快速找种子（样板比对）：
固定「样板音频 + 样板文本 + 当前小说测试文本 + 其他合成参数」，只变化采样种子做一批（10~20 个）试听合成；
每条结果与样板音频做客观相似度粗筛（基频 40% + 音色频谱 35% + 语速 25%），并保留试听与“使用此种子”入口。

约束（与全书固定种子方案一致）：
- 试听只在内存里改 seed 参数，不保存本书种子；用户点“使用此种子”才写 work/<bid>/seed.json。
- 音高守卫只检测告警，不重新合成、不自动换种子。
- 本模块只走已启动/按需拉起的语音服务 speech.cpp（TTS），不碰 35B 标注模型。
"""
import audioop
import hashlib
import json
import logging
import math
import os
import random
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.parse
import wave
from pathlib import Path

from . import config, library, modelctl, synth, voiceguard
from .audio import normalize_wav
from .textutil import clean_tts_segment, has_speakable, strip_for_tts

log = logging.getLogger("nr.quickseed")

SAMPLES_DIR = config.ROOT / "样本"
UPLOAD_DIR = SAMPLES_DIR / "上传"
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".wma"}
SEED_MIN, SEED_MAX, SEED_DEFAULT = 10, 20, 12
TEST_MAX_CHARS = 200
REF_TEXT_MAX_CHARS = 400
REF_TEXT_MIN_CHARS = 2
CACHE_DIR = config.ROOT / ".cache" / "quickseed"
REF_META_FILE = CACHE_DIR / "ref_meta.json"


def _percentile(vals: list[float], p: float):
    """最近秩百分位：用于语气轻重 P10/P90 统计（避免插值引入不存在的幅度）。"""
    if not vals:
        return None
    s = sorted(vals)
    k = min(len(s) - 1, max(0, int(round((len(s) - 1) * p))))
    return s[k]

# 评分权重：基频中心 25%，基频轮廓 15%，音高稳定 10%，音色 20%，语速 10%，停顿节奏 20%
W_PITCH, W_TIMBRE, W_RATE = 0.25, 0.20, 0.10
W_CONTOUR, W_STABILITY, W_RHYTHM = 0.15, 0.10, 0.20
F0_TOL_ST = 3.0        # 相差 3 个半音时基频分约 61
RATE_TOL_REL = 0.18    # 语速相差 18% 时语速分约 61

_SR = 8000
_WIN = 320             # 40ms
_HOP = 640             # 80ms
_BANDS = 12
_BAND_F = [120.0 * (3600.0 / 120.0) ** (k / (_BANDS - 1)) for k in range(_BANDS)]


# ---------------- 通用工具 ----------------
def _atomic_write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _load_json(path: Path, default=None):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _clean_text(text: str) -> str:
    """与试听接口一致的文本整理：先清字符，再整理标点。"""
    return clean_tts_segment(strip_for_tts(str(text or "")))


def count_chars(text: str) -> int:
    """可朗读字符数（汉字/字母/数字），用于统一计算语速。"""
    return sum(1 for ch in (text or "") if ch.isalnum())


# ---------------- 样板文件管理 ----------------
def _safe_rel(name: str) -> str:
    n = str(name or "").replace("\\", "/").strip()
    if not n or n.startswith("/") or ":" in n:
        raise ValueError("样板文件名不合法")
    parts = [p for p in n.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError("样板文件名不合法")
    if not any(p.lower().endswith(tuple(AUDIO_EXTS)) for p in parts[-1:]):
        raise ValueError("样板必须是音频文件（mp3 / wav / m4a / flac / ogg / aac / wma）")
    return "/".join(parts)


def resolve_sample(name: str) -> Path:
    rel = _safe_rel(name)
    base = SAMPLES_DIR.resolve()
    p = (base / rel).resolve()
    if p != base and base not in p.parents:
        raise ValueError("样板文件不在样本目录内")
    if not p.is_file():
        raise FileNotFoundError("样板文件不存在")
    return p


def _load_ref_meta() -> dict:
    d = _load_json(REF_META_FILE, {})
    return d if isinstance(d, dict) else {}


def get_ref_meta(name: str) -> dict:
    rel = _safe_rel(name)
    v = _load_ref_meta().get(rel)
    return v if isinstance(v, dict) else {}


def get_ref_text(name: str) -> str:
    return str(get_ref_meta(name).get("ref_text") or "")


def save_ref_text(name: str, text: str, source: str | None = None) -> dict:
    rel = _safe_rel(name)
    t = str(text or "").strip()
    if len(t) > REF_TEXT_MAX_CHARS:
        t = t[:REF_TEXT_MAX_CHARS]
    meta = _load_ref_meta()
    old = meta.get(rel) if isinstance(meta.get(rel), dict) else {}
    src = str(source).strip() if source is not None else str(old.get("ref_source") or "")
    meta[rel] = {"ref_text": t, "ref_source": src, "updated_at": time.time()}
    _atomic_write_json(REF_META_FILE, meta)
    return meta[rel]


def list_samples() -> list[dict]:
    """列出项目 样本/ 目录下所有参考音频（含 上传/ 子目录），带上次保存的样板文本。"""
    out: list[dict] = []
    if not SAMPLES_DIR.exists():
        return out
    meta = _load_ref_meta()
    base = SAMPLES_DIR.resolve()
    for p in sorted(SAMPLES_DIR.rglob("*")):
        try:
            if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS or p.name.startswith("."):
                continue
            rel = p.relative_to(base).as_posix()
            m = meta.get(rel) if isinstance(meta.get(rel), dict) else {}
            out.append({
                "name": rel,
                "size": p.stat().st_size,
                "mtime": p.stat().st_mtime,
                "ref_text": str(m.get("ref_text") or ""),
                "ref_source": str(m.get("ref_source") or ""),
            })
        except OSError:
            continue
    return out


def save_upload(filename: str, data: bytes) -> dict:
    """保存上传的样板音频到 样本/上传/，不覆盖已有文件。"""
    raw_name = Path(str(filename or "sample")).name.strip() or "sample"
    ext = Path(raw_name).suffix.lower()
    if ext not in AUDIO_EXTS:
        raise ValueError("仅支持音频文件：mp3 / wav / m4a / flac / ogg / aac / wma")
    if not data:
        raise ValueError("上传的文件为空")
    if len(data) > 100 * 1024 * 1024:
        raise ValueError("样板音频不能超过 100 MB")
    stem = re.sub(r"[^\w\u4e00-\u9fff.\- ]+", "_", Path(raw_name).stem).strip(" .") or "sample"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    final = UPLOAD_DIR / f"{stem}{ext}"
    k = 2
    while final.exists():
        final = UPLOAD_DIR / f"{stem}_{k}{ext}"
        k += 1
    tmp = final.with_name(final.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, final)
    rel = final.relative_to(SAMPLES_DIR.resolve()).as_posix()
    return {"name": rel, "size": final.stat().st_size, "mtime": final.stat().st_mtime, "ref_text": "", "ref_source": ""}


# ---------------- 音频解码 + 特征提取（纯标准库） ----------------
def decode_to_wav(src: Path) -> Path:
    """任意音频 → 24k/mono/s16 WAV，缓存到 .cache/quickseed/dec_<key>.wav。"""
    st = src.stat()
    key = hashlib.sha1(f"{src.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode("utf-8")).hexdigest()[:16]
    out = CACHE_DIR / f"dec_{key}.wav"
    if out.exists() and out.stat().st_size > 44:
        return out
    ff = config.ffmpeg_path()
    if not ff:
        raise RuntimeError("找不到 ffmpeg，无法读取样板音频")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp.wav")
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vn",
           "-ar", str(config.TTS_SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)]
    subprocess.run(cmd, check=True, timeout=180, creationflags=0x08000000)
    if not tmp.exists() or tmp.stat().st_size <= 44:
        raise RuntimeError("样板音频解码失败（没有音频轨道）")
    os.replace(tmp, out)
    return out


def _goertzel_power(frame, n: int, coeff: float) -> float:
    s1 = 0.0
    s2 = 0.0
    for i in range(n):
        s0 = frame[i] + coeff * s1 - s2
        s2 = s1
        s1 = s0
    return s1 * s1 + s2 * s2 - coeff * s1 * s2


def analyze_wav(wav_path: Path, text: str = "") -> dict:
    """提取 24k mono s16 WAV 的时长、有效语音时长、语速、中位基频/离散度、12 波段频谱轮廓。"""
    with wave.open(str(wav_path), "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    duration = n / float(sr or 1)
    if sw != 2 or not raw:
        raise ValueError("音频格式不支持（需要 16bit PCM）")
    if ch > 1:
        raw = audioop.tomono(raw, 2, 0.5, 0.5)
    if sr != _SR:
        raw, _ = audioop.ratecv(raw, 2, 1, sr, _SR, None)
    data = memoryview(raw).cast("h")
    length = len(data)
    if length < _WIN:
        return {"duration_s": round(duration, 2), "voiced_s": round(duration, 2), "chars": count_chars(text),
                "rate": round(count_chars(text) / max(duration, 0.1), 2), "f0": None, "f0_std_st": None,
                "f0_range_st": None, "f0_slope_st_per_s": None, "jitter_st": None,
                "contour16": [], "pauses": {"count": 0, "total_s": 0.0, "ratio": 0.0}, "phrase_count": 1,
                "phrase_rate": 0.0, "phrase_details": [], "quarters": [],
                "intensity": {"weak_db": None, "strong_db": None, "dynamic_range_db": None, "mean_voiced_db": None,
                              "noise_floor_db": None, "snr_db": None, "stress_peak_rate": 0.0, "rms_cv": None},
                "formants": {"f1_hz": None, "f2_hz": None, "f3_hz": None}, "zcr": None,
                "profile": [0.0] * _BANDS, "spectral_centroid_hz": None, "spectral_bandwidth_hz": None,
                "spectral_rolloff85_hz": None, "spectral_flatness": None}

    starts = list(range(0, max(1, length - _WIN), _HOP))
    rms: list[float] = []
    for st in starts:
        seg = data[st:st + _WIN]
        e = sum(x * x for x in seg) / float(_WIN)
        rms.append(math.sqrt(e))
    srt = sorted(rms)
    p95 = srt[int(len(srt) * 0.95)] if srt else 0.0
    thr = max(140.0, 0.15 * p95)
    voiced = [i for i, r in enumerate(rms) if r >= thr]
    if len(voiced) < 3:
        voiced = list(range(len(starts)))
    voiced_s = max(len(voiced) * _HOP / float(_SR), 0.1)

    # 均匀取最多 36 个语音帧算基频（50~285Hz 自相关）
    step = max(1, len(voiced) // 36)
    sample_idx = voiced[::step][:36]
    f0s: list[float] = []
    f0_ts: list[float] = []
    for vi in sample_idx:
        st = starts[vi]
        seg = data[st:st + _WIN]
        best, best_lag = 0.0, 0
        for lag in range(28, 161):
            a = seg[: _WIN - lag]
            b = seg[lag:]
            num = 0.0
            na = 0.0
            nb = 0.0
            for x, y in zip(a, b):
                num += x * y
                na += x * x
                nb += y * y
            den = na + nb
            c = 2.0 * num / den if den else 0.0
            if c > best:
                best, best_lag = c, lag
        if best_lag and best > 0.45:
            f0s.append(_SR / float(best_lag))
            f0_ts.append(st / float(_SR))
    f0_med = round(sorted(f0s)[len(f0s) // 2], 1) if f0s else None
    f0_std_st = None
    sts: list[float] = []
    contour16: list[float] = []
    jitter_st = None
    f0_range_st = None
    f0_slope_st_per_s = None
    if f0s and f0_med:
        sts = [12.0 * math.log2(v / f0_med) for v in f0s if v > 0]
        mu = sum(sts) / len(sts)
        f0_std_st = round(math.sqrt(sum((x - mu) ** 2 for x in sts) / len(sts)), 2)
        if len(sts) >= 2:
            jitter_st = round(sum(abs(sts[i] - sts[i - 1]) for i in range(1, len(sts))) / (len(sts) - 1), 2)
        f0_range_st = round(max(sts) - min(sts), 2)
        if len(f0_ts) >= 2 and len(sts) == len(f0_ts):
            mt = sum(f0_ts) / len(f0_ts)
            num = sum((t - mt) * (s - mu) for t, s in zip(f0_ts, sts))
            den = sum((t - mt) ** 2 for t in f0_ts) or 1.0
            f0_slope_st_per_s = round(num / den, 3)
        # 将基频相对轮廓（半音）重采样成 16 点，用于候选与样板轮廓形状比对
        n_c = 16
        if len(sts) == 1:
            contour16 = [round(sts[0], 2)] * n_c
        else:
            for k in range(n_c):
                x = k * (len(sts) - 1) / (n_c - 1)
                lo = int(x)
                hi = min(lo + 1, len(sts) - 1)
                w = x - lo
                contour16.append(round(sts[lo] * (1 - w) + sts[hi] * w, 2))

    # 停顿与节奏：帧长 80ms，阈值以下连续 ≥2 帧（0.16 秒）且位于有声区间内记作停顿
    first_v = next((i for i, r in enumerate(rms) if r >= thr), 0)
    last_v = max((i for i, r in enumerate(rms) if r >= thr), default=len(rms) - 1)
    pause_list: list[dict] = []
    i = first_v
    while i <= last_v:
        if rms[i] < thr:
            j = i
            while j <= last_v and rms[j] < thr:
                j += 1
            dur = (j - i) * _HOP / float(_SR)
            if dur >= 0.16:
                pause_list.append({"start_s": round(starts[i] / float(_SR), 2), "dur_s": round(dur, 2)})
            i = j
        else:
            i += 1
    span_s = max((last_v - first_v) * _HOP / float(_SR), 0.1)
    pause_total = sum(p["dur_s"] for p in pause_list)
    pauses = {"count": len(pause_list), "total_s": round(pause_total, 2),
              "ratio": round(pause_total / span_s, 3), "items": pause_list}
    phrase_count = len(pause_list) + 1
    phrase_rate = round(phrase_count / max(voiced_s, 0.1), 2)

    # 逐段（停顿分隔）特征：时长、音量、基频起止/斜率/跨度；四等分情绪演变；语气轻重与噪声/声门近似特征
    def _rms_db(vals):
        if not vals:
            return None
        m = sum(vals) / len(vals)
        return round(20.0 * math.log10(max(m, 1e-6)), 1)

    def _f0_in(t0: float, t1: float):
        if not sts or len(f0_ts) != len(sts):
            return []
        return [s for t, s in zip(f0_ts, sts) if t0 <= t < t1]

    phrase_details: list[dict] = []
    bounds: list[tuple[int, int]] = []
    cur_f = first_v
    for p in pause_list:
        ps = int(round(p["start_s"] * _SR / _HOP))
        pe = int(round((p["start_s"] + p["dur_s"]) * _SR / _HOP))
        if ps > cur_f:
            bounds.append((cur_f, ps))
        cur_f = max(cur_f, pe)
    if last_v + 1 > cur_f:
        bounds.append((cur_f, last_v + 1))
    for bi, (s0, s1) in enumerate(bounds, 1):
        t0, t1 = s0 * _HOP / float(_SR), s1 * _HOP / float(_SR)
        fr = [r for r in rms[s0:s1] if r >= thr]
        fv = _f0_in(t0, t1)
        entry = {
            "index": bi, "start_s": round(t0, 2), "end_s": round(t1, 2), "dur_s": round(t1 - t0, 2),
            "rms_db": _rms_db(fr), "f0_points": len(fv),
        }
        if fv:
            entry["f0_start_st"] = round(fv[0], 2)
            entry["f0_end_st"] = round(fv[-1], 2)
            entry["f0_range_st"] = round(max(fv) - min(fv), 2)
            if len(fv) >= 2:
                entry["f0_slope_st_per_s"] = round((fv[-1] - fv[0]) / max(t1 - t0, 0.1), 3)
                entry["f0_jitter_st"] = round(sum(abs(fv[i] - fv[i - 1]) for i in range(1, len(fv))) / (len(fv) - 1), 2)
        phrase_details.append(entry)

    voiced_rms_db = [20.0 * math.log10(max(r, 1e-6)) for r in rms if r >= thr]
    silent_rms_db = [20.0 * math.log10(max(r, 1e-6)) for i, r in enumerate(rms) if r < thr and first_v <= i <= last_v]
    weak_db = round(_percentile(voiced_rms_db, 0.10), 1) if voiced_rms_db else None
    strong_db = round(_percentile(voiced_rms_db, 0.90), 1) if voiced_rms_db else None
    mean_db = _rms_db([r for r in rms if r >= thr])
    noise_floor_db = _rms_db([r for i, r in enumerate(rms) if r < thr]) if any(r < thr for r in rms) else None
    # 重音峰：有声帧 RMS 局部极大且超过均值+0.5 标准差
    if voiced_rms_db:
        vm = sum(voiced_rms_db) / len(voiced_rms_db)
        vsd = math.sqrt(sum((x - vm) ** 2 for x in voiced_rms_db) / len(voiced_rms_db))
        peaks = 0
        for i in range(1, len(rms) - 1):
            if rms[i] >= thr and rms[i] > rms[i - 1] and rms[i] >= rms[i + 1] and 20.0 * math.log10(max(rms[i], 1e-6)) > vm + 0.5 * vsd:
                peaks += 1
        stress_peak_rate = round(peaks / max(voiced_s, 0.1), 2)
    else:
        stress_peak_rate = 0.0
    vlin = [r for r in rms if r >= thr]
    lm = sum(vlin) / len(vlin) if vlin else 0.0
    ls = math.sqrt(sum((x - lm) ** 2 for x in vlin) / len(vlin)) if vlin else 0.0
    intensity = {
        "weak_db": weak_db, "strong_db": strong_db, "dynamic_range_db": round(strong_db - weak_db, 1) if weak_db is not None and strong_db is not None else None,
        "mean_voiced_db": mean_db, "noise_floor_db": noise_floor_db,
        "snr_db": round(mean_db - noise_floor_db, 1) if mean_db is not None and noise_floor_db is not None else None,
        "stress_peak_rate": stress_peak_rate,
        "rms_cv": round(ls / max(lm, 1e-9), 3) if lm else None,
    }
    # 过零率（有声帧近似，用于区分气声/噪声倾向）
    zc = 0
    tot_n = 0
    for vi in voiced[:200]:
        st = starts[vi]
        seg = data[st:st + _WIN]
        tot_n += max(0, len(seg) - 1)
        for i in range(1, len(seg)):
            if (seg[i] >= 0) != (seg[i - 1] >= 0):
                zc += 1
    zcr = round(zc / max(tot_n, 1), 4)

    # 四等分：观察音量、音高、停顿的走势（情绪演变测量）
    quarters: list[dict] = []
    qspan = max(1, (last_v - first_v + 1) // 4)
    for qi in range(4):
        s0 = first_v + qi * qspan
        s1 = last_v + 1 if qi == 3 else min(last_v + 1, s0 + qspan)
        if s0 >= s1:
            continue
        t0, t1 = s0 * _HOP / float(_SR), s1 * _HOP / float(_SR)
        fr = [r for r in rms[s0:s1] if r >= thr]
        fv = _f0_in(t0, t1)
        sil = sum(1 for r in rms[s0:s1] if r < thr) * _HOP / float(_SR)
        qdb = _rms_db(fr)
        q = {"index": qi + 1, "start_s": round(t0, 2), "end_s": round(t1, 2),
             "rms_db": qdb, "pause_ratio": round(sil / max(t1 - t0, 0.1), 3),
             "voiced_ratio": round(len(fr) / max(1, s1 - s0), 3)}
        if fv:
            q["f0_std_st"] = round(math.sqrt(sum((x - sum(fv) / len(fv)) ** 2 for x in fv) / len(fv)), 2)
            q["f0_shift_st"] = round(sum(fv) / len(fv), 2)
        quarters.append(q)

    # 12 个对数间隔频段能量（Goertzel），去均值后 L2 归一化成音色频谱轮廓
    n_fft = 256
    hann = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (n_fft - 1)) for i in range(n_fft)]
    coeffs = [2.0 * math.cos(2.0 * math.pi * f / _SR) for f in _BAND_F]
    acc = [0.0] * _BANDS
    cnt = 0
    for vi in sample_idx:
        st = starts[vi]
        if st + n_fft > length:
            continue
        seg = data[st:st + n_fft]
        frame = [seg[i] * hann[i] for i in range(n_fft)]
        for k, cf in enumerate(coeffs):
            acc[k] += _goertzel_power(frame, n_fft, cf)
        cnt += 1
    ens = [p / cnt for p in acc] if cnt else [0.0] * _BANDS
    tot_e = sum(ens)
    centroid_hz = bandwidth_hz = rolloff85_hz = flatness = None
    if cnt and tot_e > 0:
        centroid_hz = sum(ens[k] * _BAND_F[k] for k in range(_BANDS)) / tot_e
        bandwidth_hz = math.sqrt(sum(ens[k] * (_BAND_F[k] - centroid_hz) ** 2 for k in range(_BANDS)) / tot_e)
        acc_cum = 0.0
        for k in range(_BANDS):
            acc_cum += ens[k]
            if acc_cum >= 0.85 * tot_e:
                rolloff85_hz = _BAND_F[k]
                break
        mean_e = tot_e / _BANDS
        geo = math.exp(sum(math.log(e + 1e-9) for e in ens) / _BANDS)
        flatness = geo / max(mean_e, 1e-9)
    if cnt:
        logs = [math.log1p(p / cnt) for p in acc]
        mu = sum(logs) / _BANDS
        vec = [v - mu for v in logs]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        profile = [round(v / norm, 4) for v in vec]
    else:
        profile = [0.0] * _BANDS

    chars = count_chars(text)
    rate = round(chars / voiced_s, 2) if chars else 0.0

    def _band_peak(lo: float, hi: float):
        ks = [k for k in range(_BANDS) if lo <= _BAND_F[k] <= hi]
        if not ks or not cnt:
            return None
        best = max(ks, key=lambda k: ens[k])
        return round(_BAND_F[best], 1)

    formants = {"f1_hz": _band_peak(300, 1000), "f2_hz": _band_peak(1000, 2400), "f3_hz": _band_peak(2400, 3600)}
    return {
        "duration_s": round(duration, 2),
        "voiced_s": round(voiced_s, 2),
        "chars": chars,
        "rate": rate,
        "f0": f0_med,
        "f0_std_st": f0_std_st,
        "f0_range_st": f0_range_st,
        "f0_slope_st_per_s": f0_slope_st_per_s,
        "jitter_st": jitter_st,
        "contour16": contour16,
        "pauses": {"count": pauses["count"], "total_s": pauses["total_s"], "ratio": pauses["ratio"]},
        "phrase_count": phrase_count,
        "phrase_rate": phrase_rate,
        "phrase_details": phrase_details,
        "quarters": quarters,
        "intensity": intensity,
        "formants": formants,
        "zcr": zcr,
        "spectral_centroid_hz": round(centroid_hz, 1) if centroid_hz is not None else None,
        "spectral_bandwidth_hz": round(bandwidth_hz, 1) if bandwidth_hz is not None else None,
        "spectral_rolloff85_hz": round(rolloff85_hz, 1) if rolloff85_hz is not None else None,
        "spectral_flatness": round(flatness, 4) if flatness is not None else None,
        "profile": profile,
    }


def similarity(ref: dict, cand: dict) -> dict:
    """候选音频相对 15 秒样板的多特征联合贴合度（0~100 综合分 + 分项）。
    特征：基频中心、基频轮廓形状、音高稳定性、音色频谱、语速、停顿节奏；只作初筛，最终仍由人耳试听。"""
    parts: dict = {}
    weights: dict = {}
    if ref.get("f0") and cand.get("f0"):
        diff_st = abs(12.0 * math.log2(float(cand["f0"]) / float(ref["f0"])))
        parts["pitch_score"] = round(100.0 * math.exp(-0.5 * (diff_st / F0_TOL_ST) ** 2), 1)
        parts["f0_diff_st"] = round(diff_st, 2)
        weights["pitch_score"] = W_PITCH
    rp, cp = ref.get("profile") or [], cand.get("profile") or []
    if len(rp) == _BANDS and len(cp) == _BANDS:
        cos = sum(a * b for a, b in zip(rp, cp))
        parts["timbre_cos"] = round(cos, 3)
        t_score = 100.0 * max(0.0, min(1.0, (cos - 0.2) / 0.8))
        # 频谱质心 / 滚降 / 平坦度：与样板越接近越加分（对数频率距离）
        extra, ew = [], []
        rc, cc = ref.get("spectral_centroid_hz"), cand.get("spectral_centroid_hz")
        if rc and cc:
            d = abs(math.log2(float(cc) / float(rc)))
            extra.append(100.0 * math.exp(-0.5 * (d / 0.35) ** 2)); ew.append(0.5)
            parts["centroid_diff"] = round(d, 3)
        rr, cr = ref.get("spectral_rolloff85_hz"), cand.get("spectral_rolloff85_hz")
        if rr and cr:
            d = abs(math.log2(float(cr) / float(rr)))
            extra.append(100.0 * math.exp(-0.5 * (d / 0.35) ** 2)); ew.append(0.25)
        rf, cf = ref.get("spectral_flatness"), cand.get("spectral_flatness")
        if rf and cf:
            d = abs(float(cf) - float(rf))
            extra.append(100.0 * math.exp(-0.5 * (d / 0.12) ** 2)); ew.append(0.25)
        rfm, cfm = ref.get("formants") or {}, cand.get("formants") or {}
        fsc = []
        for key in ("f1_hz", "f2_hz", "f3_hz"):
            a, b = rfm.get(key), cfm.get(key)
            if a and b:
                d = abs(math.log2(float(b) / float(a)))
                fsc.append(math.exp(-0.5 * (d / 0.25) ** 2))
        if fsc:
            fs = 100.0 * sum(fsc) / len(fsc)
            parts["formant_score"] = round(fs, 1)
            extra.append(fs); ew.append(0.75)
        if extra:
            ew_sum = sum(ew)
            parts["timbre_score"] = round(0.7 * t_score + 0.3 * sum(x * w for x, w in zip(extra, ew)) / ew_sum, 1)
        parts["timbre_detail_score"] = round(100.0 * sum(x * w for x, w in zip(extra, ew)) / sum(ew), 1) if extra else None
        parts["timbre_score"] = round(parts.get("timbre_score", t_score), 1)
        weights["timbre_score"] = W_TIMBRE
    rr, cr = float(ref.get("rate") or 0), float(cand.get("rate") or 0)
    if rr > 0 and cr > 0:
        rel = abs(cr / rr - 1.0)
        parts["rate_rel"] = round(rel, 3)
        parts["rate_score"] = round(100.0 * math.exp(-0.5 * (rel / RATE_TOL_REL) ** 2), 1)
        weights["rate_score"] = W_RATE
    # 基频轮廓形状（16 点相对半音轮廓的均方根差）
    rc16, cc16 = ref.get("contour16") or [], cand.get("contour16") or []
    if len(rc16) == len(cc16) == 16:
        rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(rc16, cc16)) / 16.0)
        parts["contour_rmse_st"] = round(rmse, 2)
        cs = 100.0 * math.exp(-0.5 * (rmse / 2.5) ** 2)
        rs, cs2 = ref.get("f0_slope_st_per_s"), cand.get("f0_slope_st_per_s")
        if rs is not None and cs2 is not None:
            ss = 100.0 * math.exp(-0.5 * (abs(float(cs2) - float(rs)) / 0.5) ** 2)
            parts["slope_diff_st_s"] = round(abs(float(cs2) - float(rs)), 3)
            cs = 0.75 * cs + 0.25 * ss
        parts["contour_score"] = round(cs, 1)
        weights["contour_score"] = W_CONTOUR
    # 音高稳定性：基频离散度 + 抖动 + 信噪比（声门/噪声近似）
    rstd, cstd = ref.get("f0_std_st"), cand.get("f0_std_st")
    if rstd is not None and cstd is not None:
        d1 = abs(float(cstd) - float(rstd))
        s1 = 100.0 * math.exp(-0.5 * (d1 / 1.5) ** 2)
        rj, cj = ref.get("jitter_st"), cand.get("jitter_st")
        if rj is not None and cj is not None:
            s2 = 100.0 * math.exp(-0.5 * (abs(float(cj) - float(rj)) / 1.2) ** 2)
            s1 = 0.5 * s1 + 0.5 * s2
        ri = ref.get("intensity") or {}
        ci = cand.get("intensity") or {}
        if ri.get("snr_db") is not None and ci.get("snr_db") is not None:
            s3 = 100.0 * math.exp(-0.5 * (abs(float(ci["snr_db"]) - float(ri["snr_db"])) / 6.0) ** 2)
            parts["snr_diff_db"] = round(abs(float(ci["snr_db"]) - float(ri["snr_db"])), 1)
            s1 = 0.75 * s1 + 0.25 * s3
        parts["stability_score"] = round(s1, 1)
        weights["stability_score"] = W_STABILITY
    # 停顿与节奏：停顿占比 + 短句频率 + 语气轻重动态范围
    rpz, cpz = ref.get("pauses") or {}, cand.get("pauses") or {}
    if rpz and cpz:
        d_ratio = abs(float(cpz.get("ratio") or 0) - float(rpz.get("ratio") or 0))
        ps = 100.0 * math.exp(-0.5 * (d_ratio / 0.05) ** 2)
        rfr, cfr = float(ref.get("phrase_rate") or 0), float(cand.get("phrase_rate") or 0)
        phs = 100.0 * math.exp(-0.5 * (abs(cfr - rfr) / max(rfr * 0.3, 0.3)) ** 2) if rfr > 0 else 60.0
        rs = 0.5 * ps + 0.25 * phs
        rdy = (ref.get("intensity") or {}).get("dynamic_range_db")
        cdy = (cand.get("intensity") or {}).get("dynamic_range_db")
        if rdy is not None and cdy is not None:
            ds = 100.0 * math.exp(-0.5 * (abs(float(cdy) - float(rdy)) / 6.0) ** 2)
            parts["dynamic_range_diff_db"] = round(abs(float(cdy) - float(rdy)), 1)
            rs += 0.25 * ds
        parts["pause_diff"] = round(d_ratio, 3)
        parts["rhythm_score"] = round(rs, 1)
        weights["rhythm_score"] = W_RHYTHM
    ws = sum(weights.values())
    parts["score"] = round(sum(parts[k] * w for k, w in weights.items()) / ws, 1) if ws > 0 else 0.0
    return parts


def _ref_summary(feat: dict, ref_text: str) -> dict:
    return {
        "duration_s": feat["duration_s"],
        "voiced_s": feat["voiced_s"],
        "chars": feat["chars"],
        "rate": feat["rate"],
        "f0": feat["f0"],
        "f0_std_st": feat["f0_std_st"],
        "ref_text": ref_text,
    }


# ---------------- 测试文本（从当前小说的情绪稿/原文摘一段） ----------------
_PUNCT_END = "。！？!?…"


def _trim_at_punct(s: str, max_len: int) -> str:
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    for i in range(len(cut) - 1, max(0, max_len // 2), -1):
        if cut[i] in _PUNCT_END:
            return cut[: i + 1]
    return cut


def build_test_text_from_lines(lines: list[str], min_chars: int = 60, max_chars: int = TEST_MAX_CHARS) -> str:
    buf = ""
    for ln in lines:
        t = _clean_text(ln)
        if not has_speakable(t):
            continue
        if not buf:
            buf = t
        else:
            buf = buf + t
        if count_chars(buf) >= min_chars:
            break
        if len(buf) >= max_chars:
            break
    return _trim_at_punct(buf, max_chars)


def _norm_plain(s: str) -> str:
    """只保留可朗读字符，用于判断两段文字是否实质相同。"""
    return "".join(ch for ch in (s or "") if ch.isalnum())


def text_overlaps_ref(text: str, ref_text: str) -> tuple[bool, bool]:
    """返回 (是否实质相同=禁止, 是否高度重合=提醒)。
    样板文本只做语速基准，测试文本必须来自小说原文；与样板完全相同的文字禁止拿来测试。"""
    t, r = _norm_plain(text), _norm_plain(ref_text)
    if not t or not r:
        return False, False
    if t == r or (r in t and len(t) - len(r) < 8) or (t in r and len(r) - len(t) < 8):
        return True, True
    prefix = 0
    for a, b in zip(t, r):
        if a != b:
            break
        prefix += 1
    overlap = prefix >= 12 or r in t
    return False, overlap


def related_versions(bid: str) -> list[dict]:
    """列出书库里同一本书的其他版本（名称互为包含关系），供用户确认是否切换测试底本；默认仍用当前书。"""
    meta = library.get_meta(bid) or {}
    title = str(meta.get("title") or "").strip()
    out = []
    items = []
    # 书名带前缀（如《少妇白洁》）时，另一版本可能只叫核心名（《白洁》），需再用去前缀的短词检索
    queries = [title]
    if len(title) > 2:
        short = re.sub(r"^(少妇|新版|旧版|全本|精校|未删减)", "", title).strip()
        if short and short != title and len(short) >= 2:
            queries.append(short)
        queries.append(title[-2:])
    seen_ids: set[str] = set()
    for q in queries:
        try:
            res = library.search(q=q, limit=60)
        except Exception:
            continue
        for it in (res.get("items") or []):
            iid = str(it.get("id") or "")
            if iid and iid not in seen_ids:
                seen_ids.add(iid)
                items.append(it)
    if not items:
        try:
            items = library.search(q=title, limit=60).get("items") or []
        except Exception:
            items = []
    cur_norm = _norm_plain(title)
    for it in items:
        it_title = str(it.get("title") or it.get("name") or "")
        tn = _norm_plain(it_title)
        if not tn or not cur_norm:
            continue
        # 同一本书的不同版本：标题有一方包含另一方（如《少妇白洁》与《白洁》）
        if not (cur_norm in tn or tn in cur_norm):
            continue
        ib = str(it.get("id") or "")
        if not ib:
            continue
        out.append({
            "id": ib,
            "title": it_title,
            "path": str(it.get("path") or it.get("source") or ""),
            "current": ib == bid,
            "chars": it.get("chars") or 0,
            "has_script": _has_script(ib),
        })
    out.sort(key=lambda x: (not x["current"], -int(x["chars"] or 0)))
    return out


def _has_script(bid: str) -> bool:
    sd = library.work_dir(bid) / "script"
    return bool(sd.exists() and any(sd.glob("ch*.json")))


def suggest_test_text(bid: str, chapter: int | None = None, source_bid: str | None = None,
                      avoid_text: str = "") -> dict:
    """从当前书（或用户明确选定的同书另一版本）的情绪稿/原文取一段测试文本（≤200 字）。
    默认用当前书版本；avoid_text（样板文本）只用来跳过与其重合的开头段落，避免把样板文本当测试文本。"""
    cur_bid = bid
    bid = source_bid or bid
    meta = library.get_meta(bid)
    if not meta:
        raise ValueError("找不到指定版本的书")
    wd = library.work_dir(bid)
    chs = library.load_chapters(bid)
    if not chs:
        raise ValueError("这本书没有章节")
    by_idx = {int(c["index"]): c for c in chs}
    idx = int(chapter) if chapter else None
    script_dir = wd / "script"
    if idx is None:
        files = sorted(script_dir.glob("ch*.json")) if script_dir.exists() else []
        if files:
            try:
                idx = int(files[0].stem[2:])
            except ValueError:
                idx = None
        if idx is None:
            idx = int(chs[0]["index"])
    if idx not in by_idx:
        raise ValueError("章节不存在")
    title = by_idx[idx].get("title") or f"第{idx}章"
    sp = script_dir / f"ch{idx:04d}.json"
    source = "script"
    lines: list[str] = []
    if sp.exists():
        d = _load_json(sp, {})
        for it in (d.get("lines") or []):
            if isinstance(it, dict) and it.get("text"):
                lines.append(str(it["text"]))
    if not lines:
        source = "source"
        src_txt = library.chapter_source(bid, idx)
        if src_txt is None:
            src_txt = str(by_idx[idx].get("text") or "")
        lines = [ln.strip() for ln in src_txt.split("\n") if ln.strip()][:30]
    avoid_norm = _norm_plain(avoid_text)
    if avoid_norm:
        kept = []
        for ln in lines:
            n = _norm_plain(ln)
            # 跳过与样板文本实质相同/互为开头的段落（长段正文中间出现样板句仍保留）
            if n and len(n) >= 4 and (n in avoid_norm or avoid_norm.startswith(n) or (n.startswith(avoid_norm) and len(n) - len(avoid_norm) < 8)):
                continue
            kept.append(ln)
        if kept:
            lines = kept
    # 原文按 180 字起拼（200 字内截到标点），保证测试文本是一段完整段落；情绪稿仍按 60 字起拼
    text = build_test_text_from_lines(lines, min_chars=(180 if source == "source" else 60))
    if not text:
        raise ValueError("这一章没有可用正文")
    return {
        "text": text,
        "chapter": idx,
        "title": title,
        "source": source,
        "source_label": "情绪稿" if source == "script" else "原文",
        "chars": count_chars(text),
        "length": len(text),
        "max_chars": TEST_MAX_CHARS,
        "book_id": bid,
        "book_title": str(meta.get("title") or bid),
        "book_source": str(meta.get("source") or ""),
        "is_current_book": bid == cur_bid,
    }


# ---------------- 批量任务（后台线程 + 轮询进度） ----------------
_JOB_LOCK = threading.RLock()
_JOBS: dict[str, dict] = {}
_ORDER: list[str] = []
_CANCEL: dict[str, threading.Event] = {}
_ACTIVE_JOB_ID: str | None = None


class QuickSeedError(RuntimeError):
    pass


class QuickSeedBusy(QuickSeedError):
    pass


def _jobs_root(bid: str) -> Path:
    return library.work_dir(bid) / "quickseed"


def _public_item(it: dict) -> dict:
    return {k: v for k, v in it.items() if not k.startswith("_")}


def public_job(job: dict | None) -> dict | None:
    if not job:
        return None
    return {
        "job_id": job["job_id"],
        "bid": job["bid"],
        "book_title": job.get("book_title") or "",
        "book_source": job.get("book_source") or "",
        "status": job["status"],
        "phase": job.get("phase") or "",
        "message": job.get("message") or "",
        "total": job.get("total", 0),
        "done": job.get("done", 0),
        "error": job.get("error") or "",
        "created_at": job.get("created_at"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
        "params": job.get("params") or {},
        "ref": job.get("ref") or {},
        "items": [_public_item(x) for x in (job.get("items") or [])],
    }


def active_job_for(bid: str | None = None) -> dict | None:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if j and j.get("status") == "running" and (bid is None or j.get("bid") == bid):
            return j
        return None


def latest_job(bid: str, job_id: str | None = None) -> dict | None:
    with _JOB_LOCK:
        # 先查内存
        if job_id:
            j = _JOBS.get(job_id)
            if j and j.get("bid") == bid:
                return j
        else:
            for jid in reversed(_ORDER):
                j = _JOBS.get(jid)
                if j and j.get("bid") == bid:
                    return j
    # 再查落盘的上一次结果（服务重启后仍可看）
    p = _jobs_root(bid) / "latest.json"
    d = _load_json(p)
    if isinstance(d, dict) and d.get("bid") == bid:
        if job_id and d.get("job_id") != job_id:
            return None
        return d
    return None


def make_seeds(seeds: list | None, count: int | None) -> list[int]:
    """校验/生成一批种子：随机批次数量强制 10~20；显式列表最多 20 个且去重。"""
    out: list[int] = []
    if isinstance(seeds, list) and seeds:
        if len(seeds) > 20:
            raise ValueError("一次最多 20 个种子")
        for x in seeds:
            if isinstance(x, bool):
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            try:
                s = int(x)
            except (TypeError, ValueError):
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            if s < 0 or s > 0x7FFFFFFF:
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            if s not in out:
                out.append(s)
        if len(out) < 1:
            raise ValueError("至少需要 1 个种子")
        return out
    try:
        c = int(count) if count is not None and count != "" else SEED_DEFAULT
    except (TypeError, ValueError):
        c = SEED_DEFAULT
    if c < SEED_MIN or c > SEED_MAX:
        raise ValueError(f"每批随机种子数量需在 {SEED_MIN}~{SEED_MAX} 个之间")
    rng = secrets.SystemRandom()
    while len(out) < c:
        s = rng.randint(1, 0x7FFFFFFF)
        if s not in out:
            out.append(s)
    return out


def start_job(bid: str, sample_name: str, ref_text: str, test_text: str, voice: str,
              seeds: list | None = None, count: int | None = None,
              test_meta: dict | None = None) -> dict:
    """校验输入并启动后台批量试听；参考特征同步算好，输入错误当场抛错。"""
    global _ACTIVE_JOB_ID
    with _JOB_LOCK:
        if _ACTIVE_JOB_ID:
            aj = _JOBS.get(_ACTIVE_JOB_ID)
            if aj and aj.get("status") == "running":
                raise QuickSeedBusy("已有快速找种子任务在运行，等它完成或先停止")
        sj = _SCREEN_JOBS.get(_ACTIVE_SCREEN_ID) if _ACTIVE_SCREEN_ID else None
        if sj and sj.get("status") == "running":
            raise QuickSeedBusy("已有十批筛选任务在运行，等它完成或先停止")

    ref_raw = str(ref_text or "").strip()
    if not ref_raw or not has_speakable(ref_raw):
        raise ValueError("请填写样板音频里对应的样板文本（用来校准样板语速）")
    if len(ref_raw) > REF_TEXT_MAX_CHARS:
        raise ValueError(f"样板文本请控制在 {REF_TEXT_MAX_CHARS} 字以内")
    text = _clean_text(test_text)
    if not text or not has_speakable(text):
        raise ValueError("请填写要批量的测试文本")
    if len(text) > TEST_MAX_CHARS:
        raise ValueError(f"测试文本请控制在 {TEST_MAX_CHARS} 字以内（当前 {len(text)} 字）")
    if voice not in config.QWEN3_SPEAKERS and not config.is_chattts_voice(voice):
        raise ValueError(f"音色不在可用列表里: {voice}")
    seed_list = make_seeds(seeds, count)

    sp = resolve_sample(sample_name)
    rel_sample = sp.relative_to(SAMPLES_DIR.resolve()).as_posix()
    same, overlap = text_overlaps_ref(text, ref_raw)
    # 用户已明确确认：样板文本与测试文本使用同一段原文（第9023章/《白洁.txt》引子开头），不再拦截同段
    ref_meta = save_ref_text(rel_sample, ref_raw)
    wav_ref = decode_to_wav(sp)
    ref_feat = analyze_wav(wav_ref, ref_raw)

    adapter = get_adapter_safe()
    model_file = Path(str(modelctl.tts_service.cur_model or config.SPEECHCPP_MODEL)).name
    model_label = config.SPEECHCPP_MODEL_LABELS.get(model_file, model_file)

    job_id = secrets.token_hex(4)
    jdir = _jobs_root(bid) / job_id
    jdir.mkdir(parents=True, exist_ok=True)
    tm = test_meta if isinstance(test_meta, dict) else {}
    cur_meta = library.get_meta(bid) or {}
    test_book_title = str(tm.get("test_book_title") or cur_meta.get("title") or bid)
    test_book_source = str(tm.get("test_book_source") or cur_meta.get("source") or "")
    test_is_current = bool(tm.get("test_is_current_book", True))
    job = {
        "job_id": job_id,
        "bid": bid,
        "book_title": str(cur_meta.get("title") or bid),
        "book_source": str(cur_meta.get("source") or ""),
        "status": "running",
        "phase": "准备",
        "message": f"已生成 {len(seed_list)} 个随机种子，准备启动语音服务…" if not seeds else f"已读取 {len(seed_list)} 个指定种子，准备启动语音服务…",
        "total": len(seed_list),
        "done": 0,
        "error": "",
        "created_at": time.time(),
        "started_at": time.time(),
        "finished_at": None,
        "params": {
            "voice": voice,
            "emotion": config.DEFAULT_EMOTION,
            "test_book_title": test_book_title,
            "test_book_source": test_book_source,
            "test_is_current_book": test_is_current,
            "engine": adapter.name,
            "model": model_file,
            "model_label": model_label,
            "sample_rate": config.TTS_SAMPLE_RATE,
            "test_text": text,
            "test_chars": count_chars(text),
            "ref_chars": count_chars(ref_raw),
            "seed_count": len(seed_list),
            "seeds": seed_list,
            "pitch_guard": bool(config.TTS_PITCH_GUARD),
            "seed_min": SEED_MIN,
            "seed_max": SEED_MAX,
            "test_max_chars": TEST_MAX_CHARS,
        },
        "ref": {
            "sample": rel_sample,
            "sample_path": str(sp),
            "ref_source": str(ref_meta.get("ref_source") or ""),
            "test_overlaps_sample": bool(overlap),
            **_ref_summary(ref_feat, ref_raw),
        },
        "items": [],
    }
    cancel = threading.Event()
    with _JOB_LOCK:
        _JOBS[job_id] = job
        _ORDER.append(job_id)
        _CANCEL[job_id] = cancel
        # 只保留最近 8 个任务的内存记录
        while len(_ORDER) > 8:
            old = _ORDER.pop(0)
            _JOBS.pop(old, None)
            _CANCEL.pop(old, None)
        _ACTIVE_JOB_ID = job_id
    t = threading.Thread(target=_run_job, args=(job, cancel, ref_feat, text, voice, seed_list, jdir),
                         name=f"quickseed-{job_id}", daemon=True)
    t.start()
    log.info(f"快速找种子开始 | {bid} | 采样样板={rel_sample}（{ref_feat['duration_s']}秒 基频{ref_feat['f0']}Hz 语速{ref_feat['rate']}字/秒）"
             f" | 音色={voice} | 种子={seed_list} | 测试文本{len(text)}字")
    return job


def get_adapter_safe():
    from .tts import get_adapter
    return get_adapter()


def stop_job(bid: str) -> bool:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if not j or j.get("status") != "running" or j.get("bid") != bid:
            return False
        ev = _CANCEL.get(j["job_id"])
        if ev:
            ev.set()
        j["message"] = "正在停止，等当前这条合成结束…"
        return True


def _finalize(job: dict, jdir: Path, status: str, message: str, error: str = "") -> None:
    global _ACTIVE_JOB_ID
    with _JOB_LOCK:
        job["status"] = status
        job["phase"] = "已结束" if status != "running" else job.get("phase")
        job["message"] = message
        if error:
            job["error"] = error
        job["finished_at"] = time.time()
        items = job.get("items") or []
        ranked = sorted([it for it in items if it.get("score") is not None],
                        key=lambda x: (-float(x.get("score") or 0), x.get("seed") or 0))
        for r, it in enumerate(ranked, 1):
            it["rank"] = r
        # 落盘（不含内部字段），供页面/服务重启后查看
        _atomic_write_json(jdir / "results.json", {
            "job_id": job["job_id"], "bid": job["bid"], "status": status,
            "finished_at": job["finished_at"], "params": job["params"], "ref": job["ref"],
            "items": items,
        })
        _atomic_write_json(_jobs_root(job["bid"]) / "latest.json", public_job(job))
        if _ACTIVE_JOB_ID == job["job_id"]:
            _ACTIVE_JOB_ID = None
        _CANCEL.pop(job["job_id"], None)
    log.info(f"快速找种子结束 | {job['bid']} | 状态={status} | 完成 {job.get('done')}/{job.get('total')} | {message}")


def _run_job(job: dict, cancel: threading.Event, ref_feat: dict, text: str, voice: str,
             seeds: list[int], jdir: Path) -> None:
    adapter = get_adapter_safe()
    try:
        with _JOB_LOCK:
            job["phase"] = "启动语音服务"
            job["message"] = "正在确认语音服务（speech.cpp）在线…"
        ok, _ = adapter.health()
        if not ok:
            ok2, msg, _ = modelctl.ensure_tts(None)
            if not ok2:
                _finalize(job, jdir, "error", f"语音服务启动失败：{msg}", f"语音服务启动失败：{msg}")
                return
        total = len(seeds)
        for i, seed in enumerate(seeds):
            if cancel.is_set():
                _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个种子")
                return
            with _JOB_LOCK:
                job["phase"] = "批量合成"
                job["message"] = f"正在合成第 {i + 1}/{total} 个种子（{seed}）…"
            ok, _ = adapter.health()
            if not ok:
                ok2, msg, _ = modelctl.ensure_tts(None)
                if not ok2:
                    item = {"seed": seed, "error": f"语音服务启动失败：{msg}"}
                    with _JOB_LOCK:
                        job["items"].append(item)
                        job["done"] = i + 1
                    continue
            try:
                # 固定文本/音色/情绪/模型，只变化 seed；触顶重试只改文本不换 seed（synth._synth_retry 只重试同 seed）
                raw = synth._synth_retry(adapter, text, voice, config.DEFAULT_EMOTION, seed)
                wav_path = jdir / f"qs_{seed}.wav"
                normalize_wav(raw, wav_path)
                okp, f0 = synth._pitch_ok(wav_path, voice)
                feat = analyze_wav(wav_path, text)
                sim = similarity(ref_feat, feat)
                item = {
                    "seed": seed,
                    "url": f"/api/book/{urllib.parse.quote(job['bid'], safe='')}/quickseed/audio/{job['job_id']}/qs_{seed}.wav",
                    "duration_s": feat["duration_s"],
                    "voiced_s": feat["voiced_s"],
                    "rate": feat["rate"],
                    "f0": feat["f0"] if feat["f0"] is not None else f0,
                    "f0_std_st": feat["f0_std_st"],
                    "pitch_ok": bool(okp),
                    "score": sim.get("score"),
                    "scores": {k: v for k, v in sim.items() if k != "score"},
                    "rank": None,
                }
            except Exception as e:
                item = {"seed": seed, "error": f"{type(e).__name__}: {e}"}
            with _JOB_LOCK:
                job["items"].append(item)
                job["done"] = i + 1
                if item.get("error"):
                    job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} 合成失败，继续下一个）"
                else:
                    job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} · 相似度 {item.get('score')} 分）"
            log.info(f"快速找种子进度 | {job['bid']} | {i + 1}/{total} | 种子={seed} | "
                     + (f"失败 {item.get('error')}" if item.get("error") else f"相似度={item.get('score')} 基频={item.get('f0')} 时长={item.get('duration_s')}秒"))
        if cancel.is_set():
            _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个种子")
            return
        with _JOB_LOCK:
            good = len([x for x in job["items"] if x.get("score") is not None])
        _finalize(job, jdir, "done", f"批量试听完成：成功 {good}/{total} 个种子，已按相似度排序")
    except Exception as e:
        log.exception(f"快速找种子异常 | {job.get('bid')}")
        try:
            _finalize(job, jdir, "error", f"批量试听失败：{type(e).__name__}: {e}", f"{type(e).__name__}: {e}")
        except Exception:
            pass


def job_audio_path(bid: str, job_id: str, fname: str) -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{8}", job_id or ""):
        return None
    if not re.fullmatch(r"qs_\d+\.wav", fname or ""):
        return None
    p = _jobs_root(bid) / job_id / fname
    return p if p.is_file() else None


def job_state(bid: str, job_id: str | None = None) -> dict:
    j = latest_job(bid, job_id)
    if j and j.get("status") == "running" and job_id not in _JOBS and not _ACTIVE_JOB_ID:
        # 服务重启后落盘的 running 状态已失效
        j = dict(j)
        j["status"] = "error"
        j["error"] = "网页服务重启，上次批量任务已中断"
        j["message"] = j["error"]
    return public_job(j) or {}


# ---------------- 十批筛选 + 逐级精筛（固定样板/文本/参数，只变化种子） ----------------
BATCH_DEFAULT, BATCH_MIN, BATCH_MAX = 10, 1, 10
FINAL_DEFAULT, FINAL_MIN, FINAL_MAX = 10, 1, 20
BASE_SEED_DEFAULT = 1441136385
BATCH_TOP_N = 3
STAGE2_MIN_KEEP = 15
STAGE3_MIN_KEEP = 12
# 以 2 号种子为中心，扰动半径逐批扩大；第 10 批退化为全范围随机探索
_BATCH_RADII = [11, 30, 100, 300, 1000, 3000, 10000, 50000, 200000, 0x7FFFFFFF]
_BATCH_LABELS = ["±11 邻域", "±30 邻域", "±100 邻域", "±300 邻域", "±1000 邻域",
                 "±3000 邻域", "±1万 邻域", "±5万 邻域", "±20万 邻域", "全范围探索"]

_SCREEN_JOBS: dict[str, dict] = {}
_SCREEN_ORDER: list[str] = []
_SCREEN_CANCEL: dict[str, threading.Event] = {}
_ACTIVE_SCREEN_ID: str | None = None


def _screen_file(bid: str) -> Path:
    return _jobs_root(bid) / "screen.json"


def _save_screen(job: dict) -> None:
    _atomic_write_json(_screen_file(job["bid"]), job)


def public_screen(job: dict | None) -> dict | None:
    """返回给页面的状态快照（深拷贝，避免后台线程与序列化竞争）。"""
    if not job:
        return None
    return json.loads(json.dumps(job, ensure_ascii=False))


def screen_state(bid: str) -> dict:
    """取本项目最近一次十批筛选状态：优先内存，其次落盘。"""
    with _JOB_LOCK:
        j = _SCREEN_JOBS.get(_ACTIVE_SCREEN_ID) if _ACTIVE_SCREEN_ID else None
        if j and j.get("bid") == bid:
            return public_screen(j) or {}
        for sid in reversed(_SCREEN_ORDER):
            x = _SCREEN_JOBS.get(sid)
            if x and x.get("bid") == bid:
                return public_screen(x) or {}
    d = _load_json(_screen_file(bid))
    if isinstance(d, dict) and d.get("bid") == bid:
        if d.get("status") == "running":
            d = dict(d)
            d["status"] = "error"
            d["error"] = "网页服务重启，上次十批筛选已中断"
            d["message"] = d["error"]
        return d
    return {}


def _batch_seeds(base: int, batch_index: int, per_batch: int, used: set[int]) -> list[int]:
    r = _BATCH_RADII[min(batch_index - 1, len(_BATCH_RADII) - 1)]
    lo, hi = max(1, base - r), min(0x7FFFFFFF, base + r)
    rng = random.Random((base * 1000003 + batch_index * 9176) & 0x7FFFFFFF)
    out: list[int] = []
    attempts = 0
    while len(out) < per_batch and attempts < 50000:
        attempts += 1
        s = rng.randint(lo, hi)
        if s == base or s in used or s in out:
            continue
        out.append(s)
    while len(out) < per_batch:
        s = rng.randint(1, 0x7FFFFFFF)
        if s != base and s not in used and s not in out:
            out.append(s)
    used.update(out)
    return out


def _find_anchor(bid: str, base_seed: int) -> dict:
    """找 2 号种子在历史试听里的实测特征，作为“2号方向”的声学锚点。"""
    root = _jobs_root(bid)
    files = sorted(root.glob("*/results.json"), key=lambda p: p.stat().st_mtime, reverse=True) if root.exists() else []
    for p in files:
        d = _load_json(p, {}) or {}
        for it in (d.get("items") or []):
            try:
                if int(it.get("seed")) == int(base_seed) and it.get("f0") and it.get("rate"):
                    return {
                        "seed": int(base_seed), "f0": it.get("f0"), "rate": it.get("rate"),
                        "score": it.get("score"), "source": f"历史试听任务 {p.parent.name}",
                    }
            except (TypeError, ValueError):
                continue
    return {"seed": int(base_seed), "f0": None, "rate": None, "score": None,
            "source": "未找到该种子历史合成记录，2号接近度按中性 50 分处理"}


def _anchor_metrics(anchor: dict, it: dict) -> dict:
    if not anchor.get("f0") or not anchor.get("rate") or not it.get("f0") or not it.get("rate"):
        return {"anchor_score": 50.0, "anchor_f0_diff_st": None, "anchor_rate_rel": None}
    diff_st = abs(12.0 * math.log2(float(it["f0"]) / float(anchor["f0"])))
    ps = 100.0 * math.exp(-0.5 * (diff_st / F0_TOL_ST) ** 2)
    rel = abs(float(it["rate"]) / float(anchor["rate"]) - 1.0)
    rs = 100.0 * math.exp(-0.5 * (rel / RATE_TOL_REL) ** 2)
    return {
        "anchor_score": round(0.6 * ps + 0.4 * rs, 1),
        "anchor_f0_diff_st": round(diff_st, 2),
        "anchor_rate_rel": round(rel, 3),
    }


def _stability_score(ref_feat: dict, it: dict) -> float:
    if it.get("pitch_ok") is False:
        return 30.0
    ref_std = ref_feat.get("f0_std_st")
    cstd = it.get("f0_std_st")
    if ref_std is not None and cstd is not None and float(cstd) > float(ref_std) + 2.0:
        return 70.0
    return 100.0


def _screen_url(bid: str, job_id: str, seed: int) -> str:
    return f"/api/book/{urllib.parse.quote(bid, safe='')}/quickseed/audio/{job_id}/qs_{seed}.wav"


_SCREEN_GEN_PARAM_KEYS = ("temperature", "top_p", "top_k", "repetition_penalty", "max_seconds")


def _normalize_screen_gen_params(raw: dict | None) -> dict:
    """十批筛选固定生成参数：只允许采样/时长数值键，不发送 ref_audio/speed/instructions。"""
    if not isinstance(raw, dict):
        return {}
    out: dict = {}
    for k in _SCREEN_GEN_PARAM_KEYS:
        if k not in raw or raw[k] in (None, ""):
            continue
        try:
            if k == "top_k":
                out[k] = int(raw[k])
            elif k == "max_seconds":
                v = float(raw[k])
                out[k] = int(v) if v.is_integer() else v
            else:
                out[k] = round(float(raw[k]), 4)
        except (TypeError, ValueError):
            raise ValueError(f"生成参数 {k} 必须是数字")
    if "temperature" in out and not (0 < out["temperature"] <= 2.0):
        raise ValueError("temperature 需在 (0, 2] 之间")
    if "top_p" in out and not (0 < out["top_p"] <= 1.0):
        raise ValueError("top_p 需在 (0, 1] 之间")
    if "top_k" in out and out["top_k"] <= 0:
        raise ValueError("top_k 必须为正整数")
    if "repetition_penalty" in out and out["repetition_penalty"] <= 0:
        raise ValueError("repetition_penalty 必须大于 0")
    if "max_seconds" in out and out["max_seconds"] <= 0:
        raise ValueError("max_seconds 必须大于 0")
    return out


def start_screen_job(bid: str, sample_name: str, ref_text: str, test_text: str, voice: str,
                     base_seed=None, batch_count=None, per_batch=None, final_keep=None,
                     test_meta: dict | None = None, accept_posthoc: bool = False,
                     gen_params: dict | None = None) -> dict:
    """启动十批筛选：每批 10~20 个种子取前三 → 多级精筛 → 同参数重合成复核 → 最终 N 个候选。"""
    gen = _normalize_screen_gen_params(gen_params)
    global _ACTIVE_SCREEN_ID
    with _JOB_LOCK:
        aj = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if aj and aj.get("status") == "running":
            raise QuickSeedBusy("已有单批快速找种子任务在运行，等它完成或先停止")
        sj = _SCREEN_JOBS.get(_ACTIVE_SCREEN_ID) if _ACTIVE_SCREEN_ID else None
        if sj and sj.get("status") == "running":
            raise QuickSeedBusy("已有十批筛选任务在运行，等它完成或先停止")

    ref_raw = str(ref_text or "").strip()
    if not ref_raw or not has_speakable(ref_raw):
        raise ValueError("请填写样板音频里对应的样板文本（用来校准样板语速）")
    if len(ref_raw) > REF_TEXT_MAX_CHARS:
        raise ValueError(f"样板文本请控制在 {REF_TEXT_MAX_CHARS} 字以内")
    text = _clean_text(test_text)
    if not text or not has_speakable(text):
        raise ValueError("请填写要批量的测试文本")
    if len(text) > TEST_MAX_CHARS:
        raise ValueError(f"测试文本请控制在 {TEST_MAX_CHARS} 字以内（当前 {len(text)} 字）")
    if voice not in config.QWEN3_SPEAKERS and not config.is_chattts_voice(voice):
        raise ValueError(f"音色不在可用列表里: {voice}")
    try:
        base = int(base_seed) if base_seed not in (None, "") else BASE_SEED_DEFAULT
        bc = int(batch_count) if batch_count not in (None, "") else BATCH_DEFAULT
        pb = int(per_batch) if per_batch not in (None, "") else SEED_MAX
        fk = int(final_keep) if final_keep not in (None, "") else FINAL_DEFAULT
    except (TypeError, ValueError):
        raise ValueError("基准种子、批数、每批数量、最终保留数量都必须是整数")
    if base < 1 or base > 0x7FFFFFFF:
        raise ValueError("基准种子必须在 1 ~ 2147483647 之间")
    if bc < BATCH_MIN or bc > BATCH_MAX:
        raise ValueError(f"批数需在 {BATCH_MIN}~{BATCH_MAX} 之间")
    if pb < SEED_MIN or pb > SEED_MAX:
        raise ValueError(f"每批种子数量需在 {SEED_MIN}~{SEED_MAX} 之间")
    max_final = bc * BATCH_TOP_N
    if fk < FINAL_MIN or fk > min(FINAL_MAX, max_final):
        raise ValueError(f"最终保留数量需在 {FINAL_MIN}~{min(FINAL_MAX, max_final)} 之间（最多不超过各批前三总数 {max_final}）")

    sp = resolve_sample(sample_name)
    rel_sample = sp.relative_to(SAMPLES_DIR.resolve()).as_posix()
    # 第一条原则：样板深度分析未完成或未确认，不进入批量合成
    from . import sampleprofile as _sp
    _ast = _sp.load_state(sp)
    if not _ast.get("exists") or not _ast.get("confirmed"):
        raise ValueError("样板深度分析尚未完成或未确认：请先在“样板深度分析”里执行分析并确认样板基准，确认后才允许开始十批筛选")
    ref_meta = save_ref_text(rel_sample, ref_raw)
    wav_ref = decode_to_wav(sp)
    ref_feat = analyze_wav(wav_ref, ref_raw)

    adapter = get_adapter_safe()
    # 生成链路能力门禁：speech.cpp 的 CustomVoice 等预置音色模型不接受样板音频/嵌入；
    # 若模型不支持样本驱动，必须由调用者明确确认“仅生成后筛选”，不能默认把样板分析当成模型端条件。
    caps = adapter.model_caps() if hasattr(adapter, "model_caps") else {"ok": False, "sample_driven": False}
    sample_driven = bool(caps.get("sample_driven")) if isinstance(caps, dict) else False
    if not sample_driven and not accept_posthoc:
        raise ValueError(
            "生成链路阻塞：当前模型 speech.cpp 接口未声明样板音频/说话人嵌入输入（voice_files/voice_recordings=false，"
            "options 中无 ref_audio 等字段），无法在模型生成时使用样板驱动；样板深度分析只能用于生成后波形/声学对比筛选。"
            "如确认按“预置音色+种子生成、样板仅作生成后筛选基准”继续，请勾选确认后再启动。"
        )
    model_file = Path(str(modelctl.tts_service.cur_model or config.SPEECHCPP_MODEL)).name
    model_label = config.SPEECHCPP_MODEL_LABELS.get(model_file, model_file)
    cur_meta = library.get_meta(bid) or {}
    tm = test_meta if isinstance(test_meta, dict) else {}

    used: set[int] = {base}
    batches: list[dict] = []
    for bi in range(1, bc + 1):
        seeds = _batch_seeds(base, bi, pb, used)
        batches.append({
            "index": bi, "label": _BATCH_LABELS[min(bi - 1, len(_BATCH_LABELS) - 1)],
            "job_id": "", "status": "pending", "seeds": seeds, "items": [],
            "top3": [], "done": 0, "total": len(seeds), "top_n": BATCH_TOP_N,
        })

    stage2_keep = min(max(fk + 5, STAGE2_MIN_KEEP), bc * BATCH_TOP_N)
    stage3_keep = min(max(fk + 2, STAGE3_MIN_KEEP), stage2_keep)
    sid = secrets.token_hex(4)
    anchor = _find_anchor(bid, base)
    job = {
        "screen_id": sid, "bid": bid,
        "book_title": str(cur_meta.get("title") or bid),
        "book_source": str(cur_meta.get("source") or ""),
        "status": "running", "phase": "准备",
        "message": f"已生成 {bc} 批 × {pb} 个种子（基准种子 {base}），准备启动语音服务…",
        "created_at": time.time(), "started_at": time.time(), "finished_at": None,
        "error": "",
        "config": {
            "base_seed": base, "base_label": f"2号种子 {base}（用户确认最接近15秒样板）",
            "batch_count": bc, "per_batch": pb, "total_seeds": bc * pb,
            "batch_top_n": BATCH_TOP_N,
            "stage2_keep": stage2_keep, "stage3_keep": stage3_keep, "final_keep": fk,
            "voice": voice, "emotion": config.DEFAULT_EMOTION,
            "gen_params": gen,
            "test_book_title": str(tm.get("test_book_title") or cur_meta.get("title") or bid),
            "test_book_source": str(tm.get("test_book_source") or cur_meta.get("source") or ""),
            "test_is_current_book": bool(tm.get("test_is_current_book", True)),
            "engine": adapter.name, "model": model_file, "model_label": model_label,
            "voice_conditioning": {
                "sample_driven": sample_driven,
                "mode": "sample_driven" if sample_driven else "preset_voice_plus_seed_posthoc_screening",
                "accept_posthoc": bool(accept_posthoc),
                "caps": caps,
                "note": ("模型接口声明支持样板/嵌入驱动" if sample_driven else
                         "当前模型 speech.cpp 接口不支持样板音频/嵌入输入；生成使用预置音色+seed，样板深度分析与波形特征仅用于生成后测量、排序、淘汰与试听对比；未向模型发送任何样板音频或特征。"),
            },
            "sample_rate": config.TTS_SAMPLE_RATE,
            "test_text": text, "test_chars": count_chars(text),
            "ref_chars": count_chars(ref_raw),
            "pitch_guard": bool(config.TTS_PITCH_GUARD),
            "test_max_chars": TEST_MAX_CHARS,
            "anchor": anchor,
            "rules": {
                "stage1": f"{bc} 个批次，每批 {pb} 个种子，按联合分取前 {BATCH_TOP_N} 名（音高守卫越界不得入选）",
                "stage2": f"各批前三共 {max_final} 个 → 取前 {stage2_keep}：综合分 = 联合分 50% + 与2号种子声学接近度 30% + 音高稳定 20%",
                "stage3": f"前 {stage2_keep} → 取前 {stage3_keep}：2号方向贴合度 = 与2号接近度 35% + 基频轮廓 20% + 停顿节奏 15% + 音色频谱 15% + 音高稳定 15%",
                "stage4": f"前 {stage3_keep} → 逐一同种子同文本重合成复核，取稳定通过的前 {fk} 个：音高守卫通过 + 两次基频差 ≤1.5 半音 + 语速差 ≤8% + 音色余弦 ≥0.90",
            },
            "weights": {"feature": 0.75, "waveform": 0.25,
                        "feature_detail": {"基频中心": 0.25, "基频轮廓": 0.15, "音高稳定": 0.10,
                                           "音色频谱": 0.20, "语速": 0.10, "停顿节奏": 0.20}},
        },
        "ref": {
            "sample": rel_sample, "sample_path": str(sp),
            "ref_source": str(ref_meta.get("ref_source") or ""),
            **_ref_summary(ref_feat, ref_raw),
        },
        "progress": {"batches_done": 0, "batches_total": bc, "seeds_done": 0,
                     "seeds_total": bc * pb, "items_done": 0, "items_total": bc * pb},
        "batches": batches,
        "stage2": {"name": f"二级精筛（{max_final} → {stage2_keep}）", "status": "pending",
                   "rule": f"综合分 = 联合分 50% + 与2号种子声学接近度 30% + 音高稳定 20%，取前 {stage2_keep} 名（联合分 = 多特征 75% + 对齐波形重叠 25%）",
                   "keep": stage2_keep, "items": [], "selected": []},
        "stage3": {"name": f"三级精筛（{stage2_keep} → {stage3_keep}）", "status": "pending",
                   "rule": f"2号方向贴合度 = 与2号接近度 35% + 基频轮廓 20% + 停顿节奏 15% + 音色频谱 15% + 音高稳定 15%，取前 {stage3_keep} 名",
                   "keep": stage3_keep, "items": [], "selected": []},
        "stage4": {"name": f"终选复核（{stage3_keep} → {fk}）", "status": "pending",
                   "rule": f"同种子同文本重合成一次：音高守卫通过 + 两次基频差 ≤1.5 半音 + 语速差 ≤8% + 音色余弦 ≥0.90，按综合分取前 {fk} 名",
                   "keep": fk, "job_id": "", "items": [], "selected": []},
        "final_candidates": [],
    }
    cancel = threading.Event()
    with _JOB_LOCK:
        _SCREEN_JOBS[sid] = job
        _SCREEN_ORDER.append(sid)
        _SCREEN_CANCEL[sid] = cancel
        while len(_SCREEN_ORDER) > 4:
            old = _SCREEN_ORDER.pop(0)
            _SCREEN_JOBS.pop(old, None)
            _SCREEN_CANCEL.pop(old, None)
        _ACTIVE_SCREEN_ID = sid
    _save_screen(job)
    t = threading.Thread(target=_run_screen_job, args=(job, cancel, ref_feat, text, voice, wav_ref), name=f"screen-{sid}", daemon=True)
    t.start()
    log.info(f"十批筛选开始 | {bid} | 样板={rel_sample} | 基准种子={base} | {bc}批×{pb}个 | 最终保留{fk}个 | 音色={voice}")
    return public_screen(job) or {}


def stop_screen_job(bid: str) -> bool:
    with _JOB_LOCK:
        j = _SCREEN_JOBS.get(_ACTIVE_SCREEN_ID) if _ACTIVE_SCREEN_ID else None
        if not j or j.get("status") != "running" or j.get("bid") != bid:
            return False
        ev = _SCREEN_CANCEL.get(j["screen_id"])
        if ev:
            ev.set()
        j["message"] = "正在停止十批筛选，等当前这条合成结束…"
        return True


def _finalize_screen(job: dict, status: str, message: str, error: str = "") -> None:
    global _ACTIVE_SCREEN_ID
    with _JOB_LOCK:
        job["status"] = status
        job["phase"] = "已结束" if status != "running" else job.get("phase")
        job["message"] = message
        if error:
            job["error"] = error
        job["finished_at"] = time.time()
        if _ACTIVE_SCREEN_ID == job["screen_id"]:
            _ACTIVE_SCREEN_ID = None
        _SCREEN_CANCEL.pop(job["screen_id"], None)
        _save_screen(job)
    log.info(f"十批筛选结束 | {job['bid']} | 状态={status} | {message}")


def _ensure_tts(adapter) -> tuple[bool, str]:
    ok, _ = adapter.health()
    if ok:
        return True, ""
    ok2, msg, _ = modelctl.ensure_tts(None)
    return bool(ok2), ("" if ok2 else str(msg))


def _rank_batch(b: dict, ref_feat: dict, anchor: dict) -> None:
    """每批按样板相似度排名并取前三（音高守卫越界者不得入选），写清淘汰原因。"""
    items = b.get("items") or []
    good = [it for it in items if not it.get("error") and it.get("score") is not None]
    good.sort(key=lambda x: (-float(x.get("score") or 0), int(x.get("seed") or 0)))
    for r, it in enumerate(good, 1):
        it["batch_rank"] = r
        it["passed"] = False
        it["eliminate_reason"] = f"本批第 {r} 名（相似度 {it.get('score')}），未进前三（取前 {BATCH_TOP_N} 名）"
        if it.get("pitch_ok") is False:
            it["eliminate_reason"] = f"音高守卫越界（基频 {it.get('f0')} Hz），本批第 {r} 名，不得进入前三"
    eligible = [it for it in good if it.get("pitch_ok") is not False]
    top = eligible[:BATCH_TOP_N]
    for r, it in enumerate(top, 1):
        it["passed"] = True
        it["eliminate_reason"] = f"入选本批前三（第 {r} 名，相似度 {it.get('score')}）"
    b["top3"] = [it.get("seed") for it in top]
    for it in items:
        if it.get("error"):
            it["passed"] = False
            it.setdefault("eliminate_reason", f"合成失败：{it.get('error')}，未进入前三")
        elif it.get("score") is None:
            it["passed"] = False
            it.setdefault("eliminate_reason", "未算出相似度，未进入前三")
    b["status"] = "done"


def _run_screen_job(job: dict, cancel: threading.Event, ref_feat: dict, text: str, voice: str, ref_wav: Path) -> None:
    adapter = get_adapter_safe()
    bid = job["bid"]
    try:
        job["phase"] = "启动语音服务"
        job["message"] = "正在确认语音服务（speech.cpp）在线…"
        _save_screen(job)
        ok, msg = _ensure_tts(adapter)
        if not ok:
            _finalize_screen(job, "error", f"语音服务启动失败：{msg}", f"语音服务启动失败：{msg}")
            return

        cfg = job["config"]
        anchor = cfg.get("anchor") or {}
        bc = cfg["batch_count"]
        # ---------- 第一级：逐批合成 + 每批取前三 ----------
        job["phase"] = "分批合成"
        for b in job["batches"]:
            if cancel.is_set():
                _finalize_screen(job, "cancelled", f"已停止：完成 {job['progress']['seeds_done']}/{job['progress']['seeds_total']} 个种子")
                return
            job["message"] = f"第 {b['index']}/{bc} 批 · 准备合成 {len(b['seeds'])} 个种子"
            jid = secrets.token_hex(4)
            b["job_id"] = jid
            b["status"] = "running"
            jdir = _jobs_root(bid) / jid
            jdir.mkdir(parents=True, exist_ok=True)
            for i, seed in enumerate(b["seeds"]):
                if cancel.is_set():
                    _finalize_screen(job, "cancelled", f"已停止：完成 {job['progress']['seeds_done']}/{job['progress']['seeds_total']} 个种子")
                    return
                job["message"] = f"第 {b['index']}/{bc} 批（{b['label']}）· 第 {i + 1}/{len(b['seeds'])} 个 · 种子 {seed}"
                ok, msg = _ensure_tts(adapter)
                if not ok:
                    item = {"seed": seed, "error": f"语音服务启动失败：{msg}", "passed": False,
                            "eliminate_reason": f"语音服务启动失败：{msg}，未进入前三"}
                else:
                    try:
                        raw = synth._synth_retry(adapter, text, voice, config.DEFAULT_EMOTION, seed,
                                                 overrides=cfg.get("gen_params"))
                        wav_path = jdir / f"qs_{seed}.wav"
                        normalize_wav(raw, wav_path)
                        okp, f0 = synth._pitch_ok(wav_path, voice)
                        feat = analyze_wav(wav_path, text)
                        sim = similarity(ref_feat, feat)
                        wave = waveform_compare(ref_wav, wav_path)
                        feature_score = float(sim.get("score") or 0)
                        wave_score = float(wave.get("waveform_score") or 0)
                        # 多特征联合分 75% + 对齐后波形重叠分 25%（波形是重要辅助，但不是唯一判据）
                        total_score = round(0.75 * feature_score + 0.25 * wave_score, 1)
                        item = {
                            "seed": seed,
                            "url": _screen_url(bid, jid, seed),
                            "duration_s": feat["duration_s"], "voiced_s": feat["voiced_s"],
                            "rate": feat["rate"], "f0": feat["f0"] if feat["f0"] is not None else f0,
                            "f0_std_st": feat["f0_std_st"], "pitch_ok": bool(okp),
                            "f0_slope_st_per_s": feat.get("f0_slope_st_per_s"),
                            "formants": feat.get("formants"),
                            "intensity": feat.get("intensity"),
                            "phrase_count": feat.get("phrase_count"),
                            "pauses": feat.get("pauses"),
                            "score": total_score,
                            "scores": {"feature_score": round(feature_score, 1), "waveform_score": round(wave_score, 1),
                                       **{k: v for k, v in sim.items() if k != "score"}, **wave},
                            "passed": False, "eliminate_reason": "",
                        }
                    except Exception as e:
                        item = {"seed": seed, "error": f"{type(e).__name__}: {e}", "passed": False,
                                "eliminate_reason": f"合成失败：{type(e).__name__}: {e}，未进入前三"}
                with _JOB_LOCK:
                    b["items"].append(item)
                    b["done"] = i + 1
                    job["progress"]["seeds_done"] += 1
                _save_screen(job)
            _rank_batch(b, ref_feat, anchor)
            with _JOB_LOCK:
                job["progress"]["batches_done"] += 1
                job["message"] = f"第 {b['index']}/{bc} 批完成，前三名：{', '.join(str(x) for x in b['top3']) or '无'}"
            _save_screen(job)
            log.info(f"十批筛选批次完成 | {bid} | 第{b['index']}/{bc}批 | 前三={b['top3']}")

        if cancel.is_set():
            _finalize_screen(job, "cancelled", "已取消")
            return

        # ---------- 第二级：各批前三 → 综合分前 N ----------
        job["phase"] = "二级精筛"
        job["message"] = "正在汇总各批前三，按综合分精筛…"
        s2 = job["stage2"]
        pool: list[dict] = []
        for b in job["batches"]:
            for it in b["items"]:
                if it.get("passed"):
                    pool.append(dict(it, batch=b["index"]))
        s2_items = []
        for it in pool:
            am = _anchor_metrics(anchor, it)
            stab = _stability_score(ref_feat, it)
            comp = round(0.50 * float(it.get("score") or 0) + 0.30 * float(am["anchor_score"]) + 0.20 * stab, 1)
            s2_items.append(dict(it, **am, stability_score=stab, comp_score=comp,
                                 stage2_rank=None, passed=False,
                                 eliminate_reason="", stage3_rank=None, fit_score=None))
        s2_items.sort(key=lambda x: (-float(x.get("comp_score") or 0), int(x.get("seed") or 0)))
        s2_keep = int(s2["keep"])
        for r, it in enumerate(s2_items, 1):
            it["stage2_rank"] = r
            it["passed"] = r <= s2_keep and it.get("pitch_ok") is not False
            if it["passed"]:
                it["eliminate_reason"] = f"入选二级前 {s2_keep}（第 {r} 名，综合分 {it['comp_score']}）"
            elif it.get("pitch_ok") is False:
                it["eliminate_reason"] = f"音高守卫越界，二级精筛第 {r} 名（综合分 {it['comp_score']}），淘汰"
            else:
                it["eliminate_reason"] = f"二级精筛第 {r} 名（综合分 {it['comp_score']}），未进前 {s2_keep}（门槛：前 {s2_keep} 名）"
        s2["status"] = "done"
        s2["items"] = s2_items
        s2["selected"] = [it["seed"] for it in s2_items if it["passed"]]
        _save_screen(job)
        if cancel.is_set():
            _finalize_screen(job, "cancelled", "已取消")
            return

        # ---------- 第三级：2号方向贴合度 → 前 N ----------
        job["phase"] = "三级精筛"
        job["message"] = "正在按 2 号方向贴合度精筛…"
        s3 = job["stage3"]
        s3_keep = int(s3["keep"])
        stage3_pool = [it for it in s2_items if it.get("passed")]
        s3_items = []
        for it in stage3_pool:
            sc = it.get("scores") or {}
            contour = float(sc.get("contour_score") if sc.get("contour_score") is not None else 50)
            rhythm = float(sc.get("rhythm_score") if sc.get("rhythm_score") is not None else 50)
            timbre = float(sc.get("timbre_score") if sc.get("timbre_score") is not None else 50)
            stab = float(it.get("stability_score") if it.get("stability_score") is not None else 50)
            fit = round(0.35 * float(it.get("anchor_score") or 50) + 0.20 * contour + 0.15 * rhythm
                        + 0.15 * timbre + 0.15 * stab, 1)
            s3_items.append(dict(it, stage2_rank=it.get("stage2_rank"), passed=False, fit_score=fit,
                                 eliminate_reason="", stage3_rank=None))
        s3_items.sort(key=lambda x: (-float(x.get("fit_score") or 0), int(x.get("seed") or 0)))
        for r, it in enumerate(s3_items, 1):
            it["stage3_rank"] = r
            it["passed"] = r <= s3_keep and it.get("pitch_ok") is not False
            if it["passed"]:
                it["eliminate_reason"] = f"入选三级前 {s3_keep}（第 {r} 名，2号方向贴合度 {it['fit_score']}）"
            elif it.get("pitch_ok") is False:
                it["eliminate_reason"] = f"音高守卫越界，三级精筛第 {r} 名（贴合度 {it['fit_score']}），淘汰"
            else:
                it["eliminate_reason"] = f"三级精筛第 {r} 名（2号方向贴合度 {it['fit_score']}），未进前 {s3_keep}（门槛：前 {s3_keep} 名）"
        s3["status"] = "done"
        s3["items"] = s3_items
        s3["selected"] = [it["seed"] for it in s3_items if it["passed"]]
        _save_screen(job)
        if cancel.is_set():
            _finalize_screen(job, "cancelled", "已取消")
            return

        # ---------- 第四级：同参数重合成复核 → 最终保留 N 个 ----------
        job["phase"] = "终选复核"
        job["message"] = "正在对三级入选者做同种子同文本重合成复核…"
        s4 = job["stage4"]
        keep_final = int(s4["keep"])
        rid = secrets.token_hex(4)
        s4["job_id"] = rid
        rdir = _jobs_root(bid) / rid
        rdir.mkdir(parents=True, exist_ok=True)
        stage4_pool = [it for it in s3_items if it.get("passed")]
        s4_items = []
        for n, it in enumerate(stage4_pool, 1):
            if cancel.is_set():
                _finalize_screen(job, "cancelled", "已取消")
                return
            seed = int(it["seed"])
            job["message"] = f"终选复核 {n}/{len(stage4_pool)} · 种子 {seed} 重合成比对"
            recheck = {"job_id": rid, "url": "", "error": ""}
            stable = False
            fail_reasons: list[str] = []
            ok, msg = _ensure_tts(adapter)
            if not ok:
                recheck["error"] = f"语音服务启动失败：{msg}"
                fail_reasons.append(recheck["error"])
            else:
                try:
                    raw = synth._synth_retry(adapter, text, voice, config.DEFAULT_EMOTION, seed,
                                             overrides=cfg.get("gen_params"))
                    wav_path = rdir / f"qs_{seed}.wav"
                    normalize_wav(raw, wav_path)
                    okp2, f02 = synth._pitch_ok(wav_path, voice)
                    feat2 = analyze_wav(wav_path, text)
                    # 与原合成比对
                    f0a, f0b = it.get("f0"), (feat2.get("f0") if feat2.get("f0") is not None else f02)
                    if f0a and f0b:
                        f0_diff = abs(12.0 * math.log2(float(f0b) / float(f0a)))
                    else:
                        f0_diff = None
                    rate_a, rate_b = it.get("rate"), feat2.get("rate")
                    rate_rel = abs(float(rate_b) / float(rate_a) - 1.0) if rate_a and rate_b else None
                    # 音色轮廓：原任务没有落盘 profile，用统一分析重算原音频
                    orig_wav = _jobs_root(bid) / _batch_job_id(job, seed) / f"qs_{seed}.wav"
                    timbre_cos = None
                    if orig_wav.is_file():
                        feat_orig = analyze_wav(orig_wav, text)
                        pa, pb = feat_orig.get("profile") or [], feat2.get("profile") or []
                        if len(pa) == _BANDS and len(pb) == _BANDS:
                            timbre_cos = round(sum(a * b for a, b in zip(pa, pb)), 3)
                    recheck.update({
                        "url": _screen_url(bid, rid, seed),
                        "duration_s": feat2.get("duration_s"), "voiced_s": feat2.get("voiced_s"),
                        "rate": feat2.get("rate"), "f0": f0b, "f0_std_st": feat2.get("f0_std_st"),
                        "pitch_ok": bool(okp2),
                        "f0_diff_st": round(f0_diff, 2) if f0_diff is not None else None,
                        "rate_rel": round(rate_rel, 3) if rate_rel is not None else None,
                        "timbre_cos": timbre_cos,
                    })
                    if not okp2:
                        fail_reasons.append("复核音高守卫越界")
                    if f0_diff is None or f0_diff > 1.5:
                        fail_reasons.append(f"两次基频差 {recheck['f0_diff_st']} 半音（阈值 ≤1.5）")
                    if rate_rel is None or rate_rel > 0.08:
                        fail_reasons.append(f"两次语速差 {recheck['rate_rel']}（阈值 ≤8%）")
                    if timbre_cos is None or timbre_cos < 0.90:
                        fail_reasons.append(f"两次音色余弦 {timbre_cos}（阈值 ≥0.90）")
                    stable = not fail_reasons
                except Exception as e:
                    recheck["error"] = f"{type(e).__name__}: {e}"
                    fail_reasons.append(f"复核合成失败：{recheck['error']}")
            item4 = dict(it, recheck=recheck, stable=bool(stable), final_rank=None,
                         passed=False,
                         eliminate_reason=("复核通过：" if stable else "复核未通过：" + "；".join(fail_reasons)))
            s4_items.append(item4)
        # 排序：稳定通过者优先，其次按二级综合分；不足 N 个时用未通过者补位并标注
        stable_items = sorted([x for x in s4_items if x.get("stable")],
                              key=lambda x: (-float(x.get("comp_score") or 0), int(x.get("seed") or 0)))
        unstable_items = sorted([x for x in s4_items if not x.get("stable")],
                                key=lambda x: (-float(x.get("comp_score") or 0), int(x.get("seed") or 0)))
        chosen = stable_items[:keep_final]
        if len(chosen) < keep_final:
            chosen += unstable_items[:keep_final - len(chosen)]
        chosen_seeds = {int(x["seed"]) for x in chosen}
        for r, it in enumerate(chosen, 1):
            it["final_rank"] = r
            it["passed"] = True
            if it.get("stable"):
                it["eliminate_reason"] = f"终选复核通过，进入最终 {len(chosen)} 个候选（第 {r} 名）"
            else:
                it["eliminate_reason"] = f"复核未通过，因稳定通过者不足 {keep_final} 个而补位进入最终候选（第 {r} 名）：{it['eliminate_reason']}"
        for it in s4_items:
            if int(it["seed"]) not in chosen_seeds:
                if not it.get("stable"):
                    it["eliminate_reason"] = it["eliminate_reason"] + f"，未进入最终 {keep_final} 个"
                else:
                    it["eliminate_reason"] = f"复核通过，但综合分排名第 {stable_items.index(it) + 1 if it in stable_items else '—'}，未进入最终 {keep_final} 个"
                it["passed"] = False
        chosen.sort(key=lambda x: x.get("final_rank") or 999)
        s4["status"] = "done"
        s4["items"] = s4_items
        s4["selected"] = [it["seed"] for it in chosen]
        job["final_candidates"] = chosen
        _save_screen(job)
        msg = f"十批筛选完成：{bc} 批 × {int(cfg['per_batch'])} 个 → 每批前三 {len(pool)} 个 → 二级 {len(s2['selected'])} 个 → 三级 {len(s3['selected'])} 个 → 终选 {len(chosen)} 个候选"
        _finalize_screen(job, "done", msg)
    except Exception as e:
        log.exception(f"十批筛选异常 | {job.get('bid')}")
        try:
            _finalize_screen(job, "error", f"十批筛选失败：{type(e).__name__}: {e}", f"{type(e).__name__}: {e}")
        except Exception:
            pass


def _load8k(path: Path) -> list[float]:
    with wave.open(str(path), "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2 or not raw:
        return []
    if ch > 1:
        raw = audioop.tomono(raw, 2, 0.5, 0.5)
    if sr != 8000:
        raw, _ = audioop.ratecv(raw, 2, 1, sr, 8000, None)
    arr = memoryview(raw).cast("h")
    return [x / 32768.0 for x in arr]


def _active_region_8k(data: list[float], hop: int = 40, win: int = 160):
    """按 5ms 步长 / 20ms 窗 RMS 找有效语音起止样本点。"""
    if not data:
        return data, 0, 0
    rms = []
    for st in range(0, max(1, len(data) - win + 1), hop):
        seg = data[st:st + win]
        rms.append(math.sqrt(sum(x * x for x in seg) / len(seg)))
    if not rms:
        return data, 0, len(data)
    srt = sorted(rms)
    p90 = srt[int(len(srt) * 0.90)] if srt else 0.0
    thr = max(0.006, 0.08 * p90)
    first = next((i for i, r in enumerate(rms) if r >= thr), 0)
    last = max((i for i, r in enumerate(rms) if r >= thr), default=len(rms) - 1)
    a = max(0, first * hop)
    b = min(len(data), last * hop + win)
    return data[a:b], a, b


def _resample_to(data: list[float], n: int) -> list[float]:
    if not data or n <= 0:
        return [0.0] * max(0, n)
    if len(data) == n:
        return data
    m = len(data)
    out = [0.0] * n
    for k in range(n):
        x = k * (m - 1) / max(1, n - 1)
        lo = int(x)
        hi = min(lo + 1, m - 1)
        w = x - lo
        out[k] = data[lo] * (1 - w) + data[hi] * w
    return out


def waveform_compare(ref_wav: Path, cand_wav: Path) -> dict:
    """对齐后的波形重叠对比（重要辅助指标，不作为唯一音色判据）。
    步骤：裁掉首尾静音→按有效语音时长做轻微时间缩放(±25%内)→细时移对齐(±4ms)→
    幅度归一化→逐点误差 + 分帧小相位校准相关(±1.25ms)，避免把人耳不敏感的微小相位差判成不同音色。
    注意：只有样本逐点完全一致才代表该次信号完全相同；合成目标是波形高度接近且听觉一致。"""
    try:
        raw_a = ref_wav.read_bytes()
        raw_b = cand_wav.read_bytes()
        identical = (raw_a == raw_b)
        a = _load8k(ref_wav)
        b = _load8k(cand_wav)
        if not a or not b:
            return {"waveform_score": 0.0, "wave_identical": False, "wave_error": "空音频"}
        a_act, _, _ = _active_region_8k(a)
        b_act, _, _ = _active_region_8k(b)
        if len(a_act) < 800 or len(b_act) < 800:
            return {"waveform_score": 0.0, "wave_identical": False, "wave_error": "有效语音过短"}
        ratio = len(a_act) / float(len(b_act))
        scaled = False
        if 0.80 <= ratio <= 1.25:
            b_use = _resample_to(b_act, len(a_act))
            scaled = abs(ratio - 1.0) > 0.002
        else:
            n = min(len(a_act), len(b_act))
            a_act = a_act[:n]
            b_use = b_act[:n]
        n = len(a_act)
        # 细时移对齐：取中段 2.4 秒片段，在 ±4ms 内找归一化互相关最大偏移
        seg_len = min(n, 8000 * 2400 // 1000)
        s0 = max(0, (n - seg_len) // 2)
        sa = a_act[s0:s0 + seg_len]
        best_lag, best_c = 0, -2.0
        for lag in range(-32, 33):
            num = 0.0
            da = 0.0
            db = 0.0
            for i in range(0, seg_len, 2):
                j = i + lag
                if 0 <= j < n:
                    x, y = sa[i], b_use[j]
                    num += x * y; da += x * x; db += y * y
            c = num / math.sqrt(da * db) if da > 0 and db > 0 else 0.0
            if c > best_c:
                best_c, best_lag = c, lag
        # 应用全局时移
        bb = [0.0] * n
        for i in range(n):
            j = i + best_lag
            if 0 <= j < n:
                bb[i] = b_use[j]
        # 幅度归一化（只比形状，不因整体音量差扣分）
        def _unit(v):
            m = sum(v) / len(v)
            z = [x - m for x in v]
            rms = math.sqrt(sum(x * x for x in z) / len(z)) or 1.0
            return [x / rms for x in z]
        an, bn = _unit(a_act), _unit(bb)
        dot = sum(x * y for x, y in zip(an, bn))
        den = math.sqrt(sum(x * x for x in an) * sum(y * y for y in bn)) or 1.0
        corr = dot / den
        rmse = math.sqrt(sum((x - y) ** 2 for x, y in zip(an, bn)) / n)
        # 分帧小相位校准：50ms 帧 / 100ms 步，±10 样本(±1.25ms) 局部对齐后取最大相关
        fw, fh = 400, 800
        lc = []
        for st in range(0, n - fw, fh):
            fa = an[st:st + fw] if False else a_act[st:st + fw]
            if math.sqrt(sum(x * x for x in fa) / fw) < 0.012:
                continue
            best_fc = -2.0
            for lag in range(-10, 11):
                num = da_ = db_ = 0.0
                for i in range(0, fw, 2):
                    j = st + i + lag
                    if 0 <= j < n:
                        x = a_act[st + i]; y = bb[j]
                        num += x * y; da_ += x * x; db_ += y * y
                fc = num / math.sqrt(da_ * db_) if da_ > 0 and db_ > 0 else 0.0
                if fc > best_fc:
                    best_fc = fc
            if best_fc > -1.5:
                lc.append(best_fc)
        local_corr = sum(lc) / len(lc) if lc else corr
        # 逐段波形差异：把对齐后的重叠区间等分 6 段，分别算小相位校准相关与逐点误差
        segs = []
        nseg = 6
        sl = max(1, n // nseg)
        for si in range(nseg):
            a0 = si * sl
            a1 = n if si == nseg - 1 else min(n, a0 + sl)
            if a1 - a0 < 80:
                continue
            seg_a = a_act[a0:a1]
            best_sc = -1.5
            for lg in range(-8, 9):
                num = da_ = db_ = 0.0
                for i in range(0, len(seg_a), 2):
                    j = a0 + i + lg
                    if 0 <= j < n:
                        x = seg_a[i]; y = bb[j]
                        num += x * y; da_ += x * x; db_ += y * y
                sc = num / math.sqrt(da_ * db_) if da_ > 0 and db_ > 0 else 0.0
                if sc > best_sc:
                    best_sc = sc
            seg_rmse = math.sqrt(sum((an[i] - bn[i]) ** 2 for i in range(a0, a1)) / (a1 - a0))
            segs.append({"index": si + 1, "start_s": round(a0 / 8000.0, 2), "end_s": round(a1 / 8000.0, 2),
                         "corr": round(max(0.0, best_sc), 3), "rmse": round(seg_rmse, 3)})
        if identical:
            score = 100.0
        else:
            corr_part = max(0.0, min(1.0, local_corr))
            point_part = max(0.0, min(1.0, 1.0 - rmse / 1.4))
            score = round(100.0 * (0.65 * corr_part + 0.35 * point_part), 1)
        return {
            "waveform_score": score,
            "wave_identical": bool(identical),
            "wave_corr": round(corr, 3),
            "wave_local_corr": round(local_corr, 3),
            "wave_rmse": round(rmse, 3),
            "wave_scale_applied": bool(scaled),
            "wave_lag_ms": round(best_lag / 8.0, 2),
            "wave_compared_ms": round(n / 8.0, 1),
            "wave_segments": segs,
            "wave_note": "数字波形逐点完全一致" if identical else "对齐后波形高度接近（辅助指标，仍需人耳确认听觉一致）",
        }
    except Exception as e:
        return {"waveform_score": 0.0, "wave_identical": False, "wave_error": f"{type(e).__name__}: {e}"}


def _batch_job_id(job: dict, seed: int) -> str:
    for b in job.get("batches") or []:
        for it in b.get("items") or []:
            if int(it.get("seed") or -1) == int(seed):
                return str(b.get("job_id") or "")
    return ""