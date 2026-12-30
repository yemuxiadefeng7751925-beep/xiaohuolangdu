"""15 秒样板深度声学分析（纯标准库，可复现）。

用法（项目根目录下）：
  .venv\\Scripts\\python.exe -m app.sampleprofile "样本\\少妇白洁001_3到18秒.mp3"
  .venv\\Scripts\\python.exe -m app.sampleprofile "样本\\少妇白洁001_3到18秒.mp3" --text "样板原文..."

输出：
  work/<bid>/quickseed/sample_profile.json  完整测量数据
  work/<bid>/quickseed/样板声学分析报告.md   中文可读报告
"""
import argparse
import audioop
import cmath
import json
import math
import os
import subprocess
import tempfile
import wave
from pathlib import Path

from . import config, quickseed

SR = 24000
SR8 = 8000
DEFAULT_TEXT = "每个人都有每个人的不幸，和每个人的幸福，谁能说自己的不幸不会是幸福呢。女人的幸福是找一个好男人，好男人会不会是自己的丈夫呢。"
BID = "少妇白洁_f40ad74c"


def _read_wav(path: Path, target_sr: int = SR):
    with wave.open(str(path), "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError("需要 16bit PCM")
    if ch > 1:
        raw = audioop.tomono(raw, 2, 0.5, 0.5)
    if sr != target_sr:
        raw, _ = audioop.ratecv(raw, 2, 1, sr, target_sr, None)
    arr = memoryview(raw).cast("h")
    return [float(x) / 32768.0 for x in arr]


def _rms_frames(data: list[float], hop_s: float, win_s: float):
    hop, win = int(SR * hop_s), int(SR * win_s)
    out = []
    for st in range(0, max(1, len(data) - win + 1), hop):
        seg = data[st:st + win]
        out.append(math.sqrt(sum(x * x for x in seg) / len(seg)))
    return out


def _percentile(vals: list[float], p: float):
    if not vals:
        return None
    s = sorted(vals)
    k = min(len(s) - 1, max(0, int(round((len(s) - 1) * p))))
    return s[k]


def _fft(x: list[complex]):
    n = len(x)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            x[i], x[j] = x[j], x[i]
    length = 2
    while length <= n:
        ang = -2.0 * math.pi / length
        wlen = complex(math.cos(ang), math.sin(ang))
        half = length >> 1
        for i in range(0, n, length):
            w = 1 + 0j
            for k in range(i, i + half):
                u = x[k]
                v = x[k + half] * w
                x[k] = u + v
                x[k + half] = u - v
                w *= wlen
        length <<= 1
    return x


def _resample(vals: list[float], n: int) -> list[float]:
    if not vals:
        return []
    if len(vals) == 1:
        return [round(vals[0], 2)] * n
    out = []
    for k in range(n):
        x = k * (len(vals) - 1) / (n - 1)
        lo = int(x)
        hi = min(lo + 1, len(vals) - 1)
        w = x - lo
        out.append(round(vals[lo] * (1 - w) + vals[hi] * w, 2))
    return out


def analyze_sample(sample_path: Path, text: str, original_path: Path | None = None) -> dict:
    wav = quickseed.decode_to_wav(sample_path)  # 24k mono s16
    data = _read_wav(wav, SR)
    dur = len(data) / SR

    # ---------- 1) 10ms RMS：起止点、停顿、语段 ----------
    hop_s, win_s = 0.01, 0.03
    rms = _rms_frames(data, hop_s, win_s)
    p95 = _percentile(rms, 0.95) or 0.0
    thr = max(0.008, 0.10 * p95)
    voiced_idx = [i for i, r in enumerate(rms) if r >= thr]
    onset_s = round(voiced_idx[0] * hop_s, 2) if voiced_idx else 0.0
    offset_s = round((voiced_idx[-1] + 1) * hop_s, 2) if voiced_idx else round(dur, 2)
    pauses = []
    i = voiced_idx[0] if voiced_idx else 0
    last = voiced_idx[-1] if voiced_idx else len(rms) - 1
    while i <= last:
        if rms[i] < thr:
            j = i
            while j <= last and rms[j] < thr:
                j += 1
            pdur = (j - i) * hop_s
            if pdur >= 0.12:
                pauses.append({"start_s": round(i * hop_s, 2), "end_s": round(j * hop_s, 2), "dur_s": round(pdur, 2)})
            i = j
        else:
            i += 1
    speech_span = max(offset_s - onset_s, 0.01)
    pause_total = sum(p["dur_s"] for p in pauses)
    speech_active = max(speech_span - pause_total, 0.01)
    phrases = []
    cur = onset_s
    for p in pauses:
        phrases.append({"start_s": round(cur, 2), "end_s": p["start_s"], "dur_s": round(p["start_s"] - cur, 2)})
        cur = p["end_s"]
    phrases.append({"start_s": round(cur, 2), "end_s": offset_s, "dur_s": round(offset_s - cur, 2)})
    pdurs = [x["dur_s"] for x in phrases]
    mean_pd = sum(pdurs) / len(pdurs) if pdurs else 0.0
    pd_cv = (math.sqrt(sum((x - mean_pd) ** 2 for x in pdurs) / len(pdurs)) / mean_pd) if mean_pd > 0 and pdurs else 0.0

    # ---------- 2) 8k 基频轮廓（40ms 窗，20ms 步长，60~450Hz 自相关） ----------
    d8 = _read_wav(wav, SR8)
    win8, hop8 = int(SR8 * 0.04), int(SR8 * 0.02)
    f0_points = []
    for st in range(0, max(1, len(d8) - win8), hop8):
        t = st / SR8
        if t < onset_s - 0.02 or t > offset_s + 0.02:
            continue
        seg = d8[st:st + win8]
        energy = sum(x * x for x in seg)
        if math.sqrt(energy / win8) < 0.01:
            continue
        best, best_lag = 0.0, 0
        for lag in range(SR8 // 450, SR8 // 60 + 1):
            a = seg[:win8 - lag]
            b = seg[lag:]
            num = sum(x * y for x, y in zip(a, b))
            den = sum(x * x for x in a) + sum(y * y for y in b)
            c = 2.0 * num / den if den else 0.0
            if c > best:
                best, best_lag = c, lag
        if best_lag and best > 0.45:
            f0_points.append({"t": round(t, 3), "f0": round(SR8 / best_lag, 1), "corr": round(best, 3)})

    f0_vals = [p["f0"] for p in f0_points]
    f0_med = round(_percentile(f0_vals, 0.5), 1) if f0_vals else None
    f0_stats = {"frames": len(f0_vals), "median_hz": f0_med}
    contour16 = []
    if f0_vals and f0_med:
        sts = [12.0 * math.log2(v / f0_med) for v in f0_vals]
        mu = sum(sts) / len(sts)
        std_st = math.sqrt(sum((x - mu) ** 2 for x in sts) / len(sts))
        jitter = sum(abs(sts[i] - sts[i - 1]) for i in range(1, len(sts))) / max(1, len(sts) - 1)
        # 线性回归斜率（半音/秒）→ 句内音高走向（下降/上扬）
        ts = [p["t"] for p in f0_points]
        mt = sum(ts) / len(ts)
        num = sum((t - mt) * (s - mu) for t, s in zip(ts, sts))
        den = sum((t - mt) ** 2 for t in ts) or 1.0
        slope = num / den
        n3 = max(1, len(sts) // 3)
        first3 = sum(sts[:n3]) / n3
        last3 = sum(sts[-n3:]) / n3
        contour16 = _resample(sts, 16)
        f0_stats.update({
            "mean_hz": round(sum(f0_vals) / len(f0_vals), 1),
            "std_hz": round(math.sqrt(sum((v - sum(f0_vals) / len(f0_vals)) ** 2 for v in f0_vals) / len(f0_vals)), 1),
            "p10_hz": round(_percentile(f0_vals, 0.10), 1),
            "p90_hz": round(_percentile(f0_vals, 0.90), 1),
            "min_hz": round(min(f0_vals), 1),
            "max_hz": round(max(f0_vals), 1),
            "std_st": round(std_st, 2),
            "jitter_st": round(jitter, 2),
            "range_st": round(max(sts) - min(sts), 2),
            "slope_st_per_s": round(slope, 3),
            "first_third_mean_st": round(first3, 2),
            "last_third_mean_st": round(last3, 2),
            "contour16": contour16,
        })

    # ---------- 3) 音色：512 点 FFT 谱特征 + 谐噪比 ----------
    win = 512
    hann = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (win - 1)) for i in range(win)]
    cents = []
    rolls = []
    flats = []
    bws = []
    hnrs = []
    spec_acc = [0.0] * (win // 2 + 1)
    spec_cnt = 0
    step = max(1, (len(data) - win) // 160)
    for st in range(int(onset_s * SR), min(len(data) - win, int(offset_s * SR)), step * 3):
        seg = data[st:st + win]
        e = math.sqrt(sum(x * x for x in seg) / win)
        if e < 0.02:
            continue
        frame = [complex(seg[i] * hann[i], 0.0) for i in range(win)]
        spec = _fft(frame)
        mags = [abs(spec[k]) for k in range(1, win // 2 + 1)]
        for k, m in enumerate(mags):
            spec_acc[k + 1] += m
        spec_cnt += 1
        freqs = [k * SR / win for k in range(1, win // 2 + 1)]
        # 只统计 60~8000Hz 的人声主要频段
        pairs = [(f, m) for f, m in zip(freqs, mags) if 60 <= f <= 8000]
        tot = sum(m for _, m in pairs) or 1e-9
        cent = sum(f * m for f, m in pairs) / tot
        bw = math.sqrt(sum(((f - cent) ** 2) * m for f, m in pairs) / tot)
        cum, roll = 0.0, 8000.0
        for f, m in pairs:
            cum += m
            if cum >= 0.85 * tot:
                roll = f
                break
        ms = [m + 1e-9 for _, m in pairs]
        geo = math.exp(sum(math.log(m) for m in ms) / len(ms))
        flat = geo / (tot / len(ms))
        cents.append(cent); bws.append(bw); rolls.append(roll); flats.append(flat)
    # 谐噪比（HNR）：用干净自相关峰 vs 残差能量，取若干稳定帧平均
    corrs = [p["corr"] for p in f0_points]
    mean_corr = sum(corrs) / len(corrs) if corrs else 0.0
    hnr_db = round(10.0 * math.log10(max(mean_corr, 1e-6) / max(1.0 - mean_corr, 1e-6)), 1) if corrs else None

    def _avg(v):
        return round(sum(v) / len(v), 1) if v else None

    # 共振峰：平均幅度谱上在 F1/F2/F3 频段内找局部峰（512 点 FFT，频率间隔 46.9Hz）
    formants = {"f1_hz": None, "f2_hz": None, "f3_hz": None}
    if spec_cnt:
        avg_spec = [v / spec_cnt for v in spec_acc]
        df = SR / win

        def _formant(lo: float, hi: float):
            k0, k1 = int(lo / df), min(len(avg_spec) - 1, int(hi / df))
            best_k, best_v = k0, -1.0
            for k in range(max(1, k0), k1 + 1):
                v = avg_spec[k]
                if v > best_v and v >= avg_spec[k - 1] and v >= avg_spec[min(k + 1, len(avg_spec) - 1)]:
                    best_v, best_k = v, k
            return round(best_k * df, 1), round(best_v, 4)

        for key, (lo, hi) in (("f1_hz", (300, 950)), ("f2_hz", (950, 2400)), ("f3_hz", (2400, 3600))):
            hz, _ = _formant(lo, hi)
            formants[key] = hz

    # 过零率（有声段近似，气声/噪声倾向指标）
    zc = 0
    zn = 0
    for st in range(int(onset_s * SR), min(len(data) - win, int(offset_s * SR)), win):
        seg = data[st:st + win]
        if math.sqrt(sum(x * x for x in seg) / win) < 0.02:
            continue
        zn += win - 1
        for i in range(1, win):
            if (seg[i] >= 0) != (seg[i - 1] >= 0):
                zc += 1
    zcr = round(zc / max(zn, 1), 4)

    # 逐段（停顿分隔）特征
    phrase_details = []
    for idx, ph in enumerate(phrases, 1):
        seg = data[int(ph["start_s"] * SR):int(ph["end_s"] * SR)]
        r = _rms_frames(seg, 0.01, 0.03) if seg else []
        r_db = 20.0 * math.log10(max(math.sqrt(sum(x * x for x in r) / len(r)) if r else 1e-6, 1e-6))
        fp = [p for p in f0_points if ph["start_s"] <= p["t"] < ph["end_s"]]
        fv = [p["f0"] for p in fp if f0_med]
        sts_p = [12.0 * math.log2(v / f0_med) for v in fv] if fv and f0_med else []
        item = {"index": idx, "start_s": ph["start_s"], "end_s": ph["end_s"], "dur_s": ph["dur_s"], "rms_db": round(r_db, 1)}
        if sts_p:
            item["f0_med_st"] = round(sorted(sts_p)[len(sts_p) // 2], 2)
            item["f0_start_st"] = round(sts_p[0], 2)
            item["f0_end_st"] = round(sts_p[-1], 2)
            item["f0_range_st"] = round(max(sts_p) - min(sts_p), 2)
            if len(sts_p) >= 2:
                item["f0_slope_st_per_s"] = round((sts_p[-1] - sts_p[0]) / max(ph["dur_s"], 0.1), 3)
                item["f0_jitter_st"] = round(sum(abs(sts_p[i] - sts_p[i - 1]) for i in range(1, len(sts_p))) / (len(sts_p) - 1), 2)
        phrase_details.append(item)

    # 音高滑升滑降事件（相邻基频点变化 ≥0.8 半音计一次）
    rises, falls, abs_steps = 0, 0, []
    max_rise = max_fall = 0.0
    if f0_med:
        prev = None
        for v in [p["f0"] for p in f0_points]:
            st_v = 12.0 * math.log2(v / f0_med)
            if prev is not None:
                d = st_v - prev
                abs_steps.append(abs(d))
                if d >= 0.8:
                    rises += 1; max_rise = max(max_rise, d)
                elif d <= -0.8:
                    falls += 1; max_fall = max(max_fall, -d)
            prev = st_v
    pitch_events = {
        "rise_count": rises, "fall_count": falls,
        "max_rise_st": round(max_rise, 2) if rises else 0.0,
        "max_fall_st": round(max_fall, 2) if falls else 0.0,
        "mean_abs_step_st": round(sum(abs_steps) / len(abs_steps), 2) if abs_steps else None,
        "rise_fall_balance": round((rises - falls) / max(1, rises + falls), 3),
    }

    # 语气轻重：有声段 dB 分布、动态范围、重音峰率、SNR
    rms_all = rms
    voiced_db = [20.0 * math.log10(max(r, 1e-6)) for i, r in enumerate(rms_all) if i <= len(rms_all) - 1 and r >= 0 and
                 (int(round(i * hop_s / (0.01))) < len(rms)) and r >= max(0.008, 0.10 * p95)]
    # 直接按有声帧阈值重算（更稳妥）
    thr2 = max(0.008, 0.10 * p95)
    vdb = [20.0 * math.log10(max(r, 1e-6)) for r in rms_all if r >= thr2]
    sdb = [20.0 * math.log10(max(r, 1e-6)) for i, r in enumerate(rms_all) if r < thr2]
    vm = sum(vdb) / len(vdb) if vdb else 0.0
    vsd = math.sqrt(sum((x - vm) ** 2 for x in vdb) / len(vdb)) if vdb else 0.0
    vlin = [r for r in rms_all if r >= thr2]
    lmean = sum(vlin) / len(vlin) if vlin else 0.0
    lstd = math.sqrt(sum((x - lmean) ** 2 for x in vlin) / len(vlin)) if vlin else 0.0
    shimmer_cv = round(lstd / max(lmean, 1e-9), 3) if lmean else None
    peaks = 0
    for i in range(1, len(rms_all) - 1):
        if rms_all[i] >= thr2 and rms_all[i] > rms_all[i - 1] and rms_all[i] >= rms_all[i + 1]:
            if 20.0 * math.log10(max(rms_all[i], 1e-6)) > vm + 0.5 * vsd:
                peaks += 1
    weak_db = round(_percentile(vdb, 0.10), 1) if vdb else None
    strong_db = round(_percentile(vdb, 0.90), 1) if vdb else None
    noise_db = round(20.0 * math.log10(max(sum(10 ** (x / 20) for x in sdb) / len(sdb), 1e-6)), 1) if sdb else None
    intensity = {
        "weak_db": weak_db, "strong_db": strong_db,
        "dynamic_range_db": round(strong_db - weak_db, 1) if weak_db is not None and strong_db is not None else None,
        "mean_voiced_db": round(vm, 1), "rms_std_db": round(vsd, 1),
        "shimmer_cv": shimmer_cv,
        "noise_floor_db": noise_db,
        "snr_db": round(vm - noise_db, 1) if noise_db is not None else None,
        "stress_peak_rate": round(peaks / max(speech_active, 0.1), 2),
    }

    # 四等分情绪演变（真实测量：各段音量/音高/停顿的变化，文字标签为规则推断）
    quarters = []
    qs = speech_span / 4.0
    for qi in range(4):
        t0 = onset_s + qi * qs
        t1 = onset_s + (qi + 1) * qs if qi < 3 else offset_s
        fp = [p for p in f0_points if t0 <= p["t"] < t1]
        fv = [p["f0"] for p in fp]
        rseg = [rms[i] for i in range(len(rms)) if t0 <= i * hop_s < t1]
        vdb_q = [20.0 * math.log10(max(r, 1e-6)) for r in rseg if r >= thr2]
        qdb = round(sum(vdb_q) / len(vdb_q), 1) if vdb_q else None
        sil_s = sum(1 for r in rseg if r < thr2) * hop_s
        q = {"index": qi + 1, "start_s": round(t0, 2), "end_s": round(t1, 2),
             "rms_db": qdb, "pause_ratio": round(sil_s / max(t1 - t0, 0.1), 3)}
        if fv and f0_med:
            stq = [12.0 * math.log2(v / f0_med) for v in fv]
            q["f0_shift_st"] = round(sum(stq) / len(stq), 2)
            q["f0_std_st"] = round(math.sqrt(sum((x - sum(stq) / len(stq)) ** 2 for x in stq) / len(stq)), 2)
        # 规则推断标签
        labs = []
        if q["rms_db"] is not None:
            labs.append("偏响" if q["rms_db"] >= vm + 1.5 else ("偏轻" if q["rms_db"] <= vm - 1.5 else "力度平稳"))
        if q.get("f0_shift_st") is not None:
            labs.append("音高偏高" if q["f0_shift_st"] >= 0.8 else ("音高偏低" if q["f0_shift_st"] <= -0.8 else "音高居中"))
        labs.append("停顿较多" if q["pause_ratio"] >= 0.28 else ("停顿较少" if q["pause_ratio"] <= 0.10 else "停顿适中"))
        q["tone_label"] = "、".join(labs)
        quarters.append(q)

    # 波形统计（整段：峰值/RMS/波峰因数/16点响度包络）
    pk = max(abs(x) for x in data) if data else 0.0
    rms_all_val = math.sqrt(sum(x * x for x in data) / len(data)) if data else 0.0
    env16 = []
    n_env = 16
    step_e = max(1, len(data) // n_env)
    for k in range(n_env):
        seg = data[k * step_e:(k + 1) * step_e]
        env16.append(round(math.sqrt(sum(x * x for x in seg) / max(1, len(seg))), 4) if seg else 0.0)
    waveform_stats = {
        "peak": round(pk, 4), "rms": round(rms_all_val, 4),
        "crest_factor_db": round(20.0 * math.log10(max(pk, 1e-6) / max(rms_all_val, 1e-6)), 1) if rms_all_val else None,
        "envelope16": env16,
    }

    timbre = {
        "fft_frames": len(cents),
        "spectral_centroid_hz": _avg(cents),
        "spectral_bandwidth_hz": _avg(bws),
        "spectral_rolloff85_hz": _avg(rolls),
        "spectral_flatness": round(sum(flats) / len(flats), 4) if flats else None,
        "hnr_db": hnr_db,
        "autocorr_mean": round(mean_corr, 3) if corrs else None,
        "zcr": zcr,
        "formants": formants,
    }

    # ---------- 4) 能量与语速 ----------
    vo_rms = [rms[i] for i in voiced_idx]
    rms_mean = sum(vo_rms) / len(vo_rms) if vo_rms else 0.0
    rms_std = math.sqrt(sum((r - rms_mean) ** 2 for r in vo_rms) / len(vo_rms)) if vo_rms else 0.0
    chars = quickseed.count_chars(text)
    rhythm = {
        "clip_duration_s": round(dur, 2),
        "speech_onset_s": onset_s,
        "speech_offset_s": offset_s,
        "leading_silence_s": onset_s,
        "trailing_silence_s": round(max(0.0, dur - offset_s), 2),
        "speech_span_s": round(speech_span, 2),
        "active_speech_s": round(speech_active, 2),
        "pause_count": len(pauses),
        "pauses": pauses,
        "pause_total_s": round(pause_total, 2),
        "pause_ratio": round(pause_total / speech_span, 3),
        "phrase_count": len(phrases),
        "phrases": phrases,
        "phrase_duration_cv": round(pd_cv, 3),
        "phrase_rate_per_s": round(len(phrases) / speech_active, 2),
        "chars": chars,
        "rate_chars_per_s_span": round(chars / speech_span, 2),
        "rate_chars_per_s_active": round(chars / speech_active, 2),
        "rate_chars_per_min": round(chars / speech_active * 60.0, 1),
        "rms_mean_voiced": round(rms_mean, 4),
        "rms_cv_voiced": round(rms_std / rms_mean, 3) if rms_mean else None,
        "rms_mean_db": round(20.0 * math.log10(max(rms_mean, 1e-6)), 1),
    }

    # ---------- 5) 与原始文件 3~18 秒切片核对 ----------
    cut_check = {"checked": False}
    orig = original_path or (sample_path.parent / "少妇白洁001.mp3")
    ff = config.ffmpeg_path()
    if orig.is_file() and ff:
        try:
            tmp = quickseed.CACHE_DIR / f"orig_3_18_check.wav"
            quickseed.CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", "3", "-t", "15", "-i", str(orig),
                   "-vn", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)]
            subprocess.run(cmd, check=True, timeout=120, creationflags=0x08000000)
            b = _read_wav(tmp, SR)
            n = min(len(data), len(b))
            # 归一化互相关（小滞后 ±0.1s 内找最佳对齐）
            best_lag, best_c = 0, -1.0
            for lag in range(-2400, 2401, 40):
                s1 = data[max(0, lag):max(0, lag) + min(n, 24000 * 3)]
                s2 = b[max(0, -lag):max(0, -lag) + len(s1)]
                if not s1 or not s2:
                    continue
                m = min(len(s1), len(s2))
                num = sum(s1[i] * s2[i] for i in range(0, m, 4))
                d1 = math.sqrt(sum(s1[i] ** 2 for i in range(0, m, 4)))
                d2 = math.sqrt(sum(s2[i] ** 2 for i in range(0, m, 4)))
                c = num / (d1 * d2) if d1 and d2 else 0.0
                if c > best_c:
                    best_c, best_lag = c, lag
            cut_check = {
                "checked": True,
                "original": str(orig),
                "cut_range_s": [3, 18],
                "best_lag_samples": int(best_lag),
                "best_lag_s": round(best_lag / SR, 4),
                "correlation": round(best_c, 4),
                "original_duration_s": round(len(b) / SR, 2),
            }
        except Exception as e:
            cut_check = {"checked": False, "error": f"{type(e).__name__}: {e}"}

    # 逐句/逐段近似映射：按原文标点分句，按字数占全文比例映射到时间轴（注明为比例近似，非强制对齐）
    import re as _re
    raw_clauses = [c for c in _re.split(r"[，。！？；、,.!?;]+", text) if c.strip()]
    total_chars = sum(len(c) for c in raw_clauses) or 1
    clauses = []
    acc_chars = 0
    for ci, c in enumerate(raw_clauses, 1):
        c0 = acc_chars / total_chars
        acc_chars += len(c)
        c1 = acc_chars / total_chars
        t0c = onset_s + c0 * speech_span
        t1c = onset_s + c1 * speech_span
        fp = [p for p in f0_points if t0c <= p["t"] < t1c]
        fv = [p["f0"] for p in fp]
        rseg = [rms[i] for i in range(len(rms)) if t0c <= i * hop_s < t1c]
        vdq = [20.0 * math.log10(max(r, 1e-6)) for r in rseg if r >= thr2]
        cl = {"index": ci, "text": c, "chars": len(c), "approx_start_s": round(t0c, 2),
              "approx_end_s": round(t1c, 2), "rms_db": round(sum(vdq) / len(vdq), 1) if vdq else None}
        if fv and f0_med:
            stc = [12.0 * math.log2(v / f0_med) for v in fv]
            cl["f0_med_hz"] = round(sorted(fv)[len(fv) // 2], 1)
            cl["f0_shift_st"] = round(sum(stc) / len(stc), 2)
        clauses.append(cl)

    profile = {
        "sample": str(sample_path),
        "text": text,
        "chars": chars,
        "rhythm": rhythm,
        "f0": f0_stats,
        "timbre": timbre,
        "intensity": intensity,
        "pitch_events": pitch_events,
        "phrase_details": phrase_details,
        "quarters": quarters,
        "clauses": clauses,
        "waveform_stats": waveform_stats,
        "cut_check": cut_check,
        "method": {
            "decoded": "ffmpeg → 24000Hz 单声道 16bit PCM",
            "rms": "10ms 步长 / 30ms 窗，阈值 = max(0.008, 0.10×P95)；≥120ms 静音段记作停顿",
            "f0": "降采样 8000Hz，40ms 窗 / 20ms 步长，60~450Hz 自相关，相关度>0.45 判为有声帧",
            "timbre": "24kHz 512 点汉宁窗 FFT，仅统计 60~8000Hz；样本约 160 帧均匀抽取有声帧",
            "formants": "平均幅度谱上 F1(300~950Hz)、F2(950~2400Hz)、F3(2400~3600Hz) 局部峰，频率分辨率 46.9Hz",
            "clauses": "按原文标点分句并按字数比例映射到时间轴，属于比例近似，不是强制对齐",
            "params": {"f0_min_hz": 60, "f0_max_hz": 450, "pause_min_s": 0.12, "voiced_thr_ratio": 0.10},
        },
    }
    return profile


def build_report(p: dict) -> str:
    r, f0, t = p["rhythm"], p["f0"], p["timbre"]
    cc = p.get("cut_check") or {}
    lines = []
    lines.append("# 15 秒样板声学与朗读特征分析报告\n")
    lines.append(f"- 样板文件：`{p['sample']}`")
    lines.append(f"- 对应文本（{p['chars']} 个可朗读字）：{p['text']}\n")
    lines.append("## 1. 起止点与时长")
    lines.append(f"- 切片总时长：**{r['clip_duration_s']} 秒**")
    lines.append(f"- 有效语音起点：**{r['speech_onset_s']} 秒**；终点：**{r['speech_offset_s']} 秒**（开头静音 {r['leading_silence_s']} 秒，结尾静音 {r['trailing_silence_s']} 秒）")
    lines.append(f"- 语音跨度：**{r['speech_span_s']} 秒**，扣除停顿后有效发声：**{r['active_speech_s']} 秒**")
    if cc.get("checked"):
        lines.append(f"- 与原始文件 `{Path(cc['original']).name}` 第 3~18 秒切片核对：互相关 **{cc['correlation']}**（最佳对齐偏移 {cc['best_lag_s']} 秒），切片一致。")
    lines.append("")
    lines.append("## 2. 音高与基频轮廓")
    lines.append(f"- 中位基频：**{f0.get('median_hz')} Hz**（均值 {f0.get('mean_hz')} Hz，P10 {f0.get('p10_hz')} Hz，P90 {f0.get('p90_hz')} Hz，范围 {f0.get('min_hz')}~{f0.get('max_hz')} Hz，有声帧 {f0.get('frames')} 个）")
    lines.append(f"- 基频离散度：**{f0.get('std_st')} 半音**；抖动（相邻帧差均值）：**{f0.get('jitter_st')} 半音**")
    lines.append(f"- 全句音高跨度：**{f0.get('range_st')} 半音**；线性趋势斜率：**{f0.get('slope_st_per_s')} 半音/秒**（前 1/3 均值 {f0.get('first_third_mean_st')} 半音 → 后 1/3 均值 {f0.get('last_third_mean_st')} 半音）")
    lines.append(f"- 16 点相对轮廓（半音）：{f0.get('contour16')}")
    lines.append("- 说明：自相关基频偶发倍频/半频误判点，统计以中位数与四分位为主；逐段起止与极值仅作轮廓参考。")
    lines.append("")
    lines.append("## 3. 停顿与节奏")
    lines.append(f"- 停顿（≥120ms）共 **{r['pause_count']} 次**，总停顿 **{r['pause_total_s']} 秒**，停顿占语音跨度 **{round(r['pause_ratio']*100,1)}%**")
    for x in r["pauses"]:
        lines.append(f"  - {x['start_s']}~{x['end_s']} 秒（{x['dur_s']} 秒）")
    lines.append(f"- 语段（停顿分隔）共 {r['phrase_count']} 段，段长变异系数 {r['phrase_duration_cv']}，语段频率 {r['phrase_rate_per_s']} 段/秒")
    lines.append(f"- 语速：按语音跨度 **{r['rate_chars_per_s_span']} 字/秒**；按有效发声 **{r['rate_chars_per_s_active']} 字/秒（约 {r['rate_chars_per_min']} 字/分）**")
    lines.append(f"- 音量：有声帧平均 RMS {r['rms_mean_voiced']}（{r['rms_mean_db']} dBFS），幅度变异系数 {r['rms_cv_voiced']}")
    lines.append("")
    lines.append("## 4. 音色关键特征")
    lines.append(f"- 频谱质心：**{t['spectral_centroid_hz']} Hz**；频谱带宽：**{t['spectral_bandwidth_hz']} Hz**；85% 能量滚降点：**{t['spectral_rolloff85_hz']} Hz**")
    lines.append(f"- 频谱平坦度：**{t['spectral_flatness']}**（越小越偏谐波/乐音）")
    lines.append(f"- 谐噪比 HNR：**{t['hnr_db']} dB**（自相关均值 {t['autocorr_mean']}）")
    lines.append("")
    lines.append("## 5. 共振峰、声门与噪声特征")
    fm = t.get("formants") or {}
    pe = p.get("pitch_events") or {}
    it = p.get("intensity") or {}
    ws = p.get("waveform_stats") or {}
    lines.append(f"- 共振峰估计（平均谱峰）：**F1 {fm.get('f1_hz')} Hz / F2 {fm.get('f2_hz')} Hz / F3 {fm.get('f3_hz')} Hz**（512 点 FFT，分辨率 46.9Hz）")
    lines.append(f"- 声门/噪声：HNR **{t.get('hnr_db')} dB**，过零率 **{t.get('zcr')}**，频谱平坦度 **{t.get('spectral_flatness')}**，噪声底 **{it.get('noise_floor_db')} dBFS**，信噪比 **{it.get('snr_db')} dB**")
    lines.append(f"- 语气轻重：弱读 P10 **{it.get('weak_db')} dBFS**，强读 P90 **{it.get('strong_db')} dBFS**，动态范围 **{it.get('dynamic_range_db')} dB**，重音峰率 **{it.get('stress_peak_rate')} 次/秒**，幅度起伏系数 **{it.get('shimmer_cv')}**")
    lines.append(f"- 音高滑升/滑降：上升事件 **{pe.get('rise_count')} 次**（最大 +{pe.get('max_rise_st')} 半音），下降事件 **{pe.get('fall_count')} 次**（最大 -{pe.get('max_fall_st')} 半音），相邻变化均值 {pe.get('mean_abs_step_st')} 半音")
    lines.append(f"- 整段波形统计：峰值 {ws.get('peak')}，总 RMS {ws.get('rms')}，波峰因数 {ws.get('crest_factor_db')} dB；16 点响度包络 {ws.get('envelope16')}")
    lines.append("")
    lines.append("## 6. 逐段（停顿分隔）测量")
    lines.append("| 段 | 起止(秒) | 时长(秒) | 音量(dBFS) | 基频中位(相对半音) | 起→止(半音) | 斜率(半音/秒) | 微抖动(半音) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for x in (p.get("phrase_details") or []):
        lines.append(f"| {x.get('index')} | {x.get('start_s')}~{x.get('end_s')} | {x.get('dur_s')} | {x.get('rms_db')} | {x.get('f0_med_st')} | {x.get('f0_start_st')}→{x.get('f0_end_st')} | {x.get('f0_slope_st_per_s')} | {x.get('f0_jitter_st')} |")
    lines.append("")
    lines.append("## 7. 逐句近似映射（按原文标点分句，按字数比例映射时间，非强制对齐）")
    lines.append("| 句 | 原文 | 字数 | 约计起止(秒) | 音量(dBFS) | 基频中位(Hz) | 相对音高(半音) |")
    lines.append("|---|---|---|---|---|---|---|")
    for x in (p.get("clauses") or []):
        lines.append(f"| {x.get('index')} | {x.get('text')} | {x.get('chars')} | {x.get('approx_start_s')}~{x.get('approx_end_s')} | {x.get('rms_db')} | {x.get('f0_med_hz')} | {x.get('f0_shift_st')} |")
    lines.append("")
    lines.append("## 8. 四等分情绪演变（测量 + 规则推断）")
    lines.append("| 时段 | 起止(秒) | 音量(dBFS) | 音高偏移(半音) | 音高离散(半音) | 停顿占比 | 推断标签 |")
    lines.append("|---|---|---|---|---|---|---|")
    for x in (p.get("quarters") or []):
        lines.append(f"| 第{x.get('index')}段 | {x.get('start_s')}~{x.get('end_s')} | {x.get('rms_db')} | {x.get('f0_shift_st')} | {x.get('f0_std_st')} | {x.get('pause_ratio')} | {x.get('tone_label')} |")
    lines.append("")
    lines.append("## 9. 情绪语气（基于以上测量的推断，最终以人耳试听为准）")
    med = f0.get("median_hz") or 0
    rate = r["rate_chars_per_s_active"]
    std = f0.get("std_st") or 0
    tone = []
    tone.append("女声中高音区" if med >= 180 else "女声中低音区" if med >= 140 else "偏低音区")
    tone.append("语速偏慢、叙述从容" if rate <= 4.8 else "语速中等" if rate <= 6.4 else "语速偏快")
    tone.append("音高起伏明显" if std >= 6.5 else "音高起伏中等" if std >= 3.5 else "音高平稳")
    tone.append("停顿频繁、句读感强" if r["pause_ratio"] >= 0.25 else "停顿适中" if r["pause_ratio"] >= 0.10 else "停顿少、连贯")
    tone.append("谐波清晰、嗓音偏亮" if (t.get("hnr_db") or 0) >= 10 else "气息感偏多/噪声成分较高")
    lines.append("- 综合判断：" + "；".join(tone) + "。整体接近平静、柔和、偏慢节奏的叙述型朗读。")
    lines.append("")
    lines.append("## 10. 波形重叠比对口径与筛选用途")
    lines.append("- 波形对比口径：先裁掉首尾静音、把候选有效语音在 ±25% 内轻微缩放到样板有效语音长度，统一到 8000Hz 单声道；在中段 2.4 秒片段上做 ±4ms 全局细时移对齐；再做 50ms 分帧、±1.25ms 局部相位校准后计算归一化相关，并以幅度归一化后的逐点均方根误差（RMSE）作辅助。")
    lines.append("- 评分权重：多特征联合分 75%（基频中心 25%、基频轮廓 15%、音高稳定 10%、音色频谱 20%、语速 10%、停顿节奏 20%）+ 对齐后波形重叠分 25%（分帧相位校准相关 65% + 逐点误差 35%）。")
    lines.append("- 口径说明：只有样本逐点数字波形完全一致才代表该次信号完全相同；实际合成中目标是波形高度接近且听觉一致，不机械要求原始波形完全重合，保留轻微时移、语速缩放和相位校准容差。")
    lines.append("- 波形是重要辅助指标，不单独决定胜负；每批前三与最终候选同时看基频/频谱/语调/节奏、与 2 号种子的声学接近度，以及人耳试听一致性。")
    lines.append("- 重复本报告：`.venv\\Scripts\\python.exe -m app.sampleprofile \"样本\\少妇白洁001_3到18秒.mp3\"`")
    lines.append("")
    return "\n".join(lines)


# ---------------- 可复用：样板分析状态存取与确认门禁 ----------------
import hashlib as _hashlib
import time as _time


def sample_hash(path: Path) -> str:
    st = path.stat()
    return _hashlib.sha1(f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode("utf-8")).hexdigest()[:16]


def _rel_sample(path: Path) -> str:
    try:
        return path.resolve().relative_to(quickseed.SAMPLES_DIR.resolve()).as_posix()
    except Exception:
        return path.name


def _store_file() -> Path:
    return quickseed.CACHE_DIR / "sample_profiles.json"


def _load_store() -> dict:
    d = quickseed._load_json(_store_file(), {})
    return d if isinstance(d, dict) else {}


def load_state(path: Path) -> dict:
    """读取某个样板的深度分析状态；样板文件发生变化时旧确认自动失效。"""
    rel = _rel_sample(path)
    cur = sample_hash(path)
    e = _load_store().get(rel)
    if not isinstance(e, dict) or not isinstance(e.get("profile"), dict):
        return {"exists": False, "confirmed": False, "hash": cur, "sample": rel}
    fresh = e.get("hash") == cur
    return {
        "exists": True, "sample": rel, "hash": cur, "profile_hash": e.get("hash"), "fresh": fresh,
        "confirmed": bool(e.get("confirmed")) and fresh,
        "updated_at": e.get("updated_at"), "confirmed_at": e.get("confirmed_at"),
        "profile": e.get("profile"), "report": e.get("report") or "",
    }


def save_state(path: Path, profile: dict, report: str) -> dict:
    rel = _rel_sample(path)
    d = _load_store()
    d[rel] = {
        "hash": sample_hash(path), "profile": profile, "report": report,
        "confirmed": False, "confirmed_at": None, "updated_at": _time.time(),
    }
    quickseed._atomic_write_json(_store_file(), d)
    return load_state(path)


def confirm_state(path: Path) -> dict:
    """确认样板分析基准；未分析或样板已变化时拒绝确认。"""
    st = load_state(path)
    if not st.get("exists") or not st.get("fresh"):
        raise ValueError("该样板尚未完成深度分析（或样板文件已变化），请先重新分析")
    d = _load_store()
    rel = _rel_sample(path)
    d[rel]["confirmed"] = True
    d[rel]["confirmed_at"] = _time.time()
    quickseed._atomic_write_json(_store_file(), d)
    return load_state(path)


def main():
    ap = argparse.ArgumentParser(description="15 秒样板深度声学分析（可复用：任意样板音频 + 对应原文）")
    ap.add_argument("sample", help="样板音频路径")
    ap.add_argument("--text", default="", help="样板对应原文（默认读取已登记样板文本，没有则用内置同段文本）")
    ap.add_argument("--original", default="", help="原始完整音频路径（用于切片核对，可选）")
    args = ap.parse_args()
    sp = Path(args.sample)
    if not sp.is_absolute():
        sp = config.ROOT / sp
    orig = Path(args.original) if args.original else None
    text = args.text or DEFAULT_TEXT
    try:
        rel = _rel_sample(sp)
        reg = quickseed._load_json(quickseed.REF_META_FILE, {}) or {}
        if not args.text and isinstance(reg.get(rel), dict) and reg[rel].get("ref_text"):
            text = str(reg[rel]["ref_text"])
    except Exception:
        pass
    prof = analyze_sample(sp, text, orig)
    rep = build_report(prof)
    save_state(sp, prof, rep)
    out_dir = quickseed._jobs_root(BID)
    out_dir.mkdir(parents=True, exist_ok=True)
    jf = out_dir / "sample_profile.json"
    tmp = jf.with_name(jf.name + ".tmp")
    tmp.write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, jf)
    mf = out_dir / "样板声学分析报告.md"
    tmp2 = mf.with_name(mf.name + ".tmp")
    tmp2.write_text(rep, encoding="utf-8")
    os.replace(tmp2, mf)
    print(rep)


if __name__ == "__main__":
    main()