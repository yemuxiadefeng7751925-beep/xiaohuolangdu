"""轻量音高校验：纯标准库估算 WAV 的中位基频，用于拦截 Qwen3-TTS 偶发的换嗓/男声样本。"""
import audioop
import statistics
import wave


def median_f0(wav_path, max_windows: int = 80):
    """返回语音段的中位 F0（Hz）；采样不足或无法解析时返回 None。"""
    try:
        with wave.open(str(wav_path), "rb") as w:
            sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
            raw = w.readframes(n)
        if sw != 2 or not raw:
            return None
        if ch > 1:
            raw = audioop.tomono(raw, 2, 0.5, 0.5)
        if sr != 8000:
            raw, _ = audioop.ratecv(raw, 2, 1, sr, 8000, None)
        data = memoryview(raw).cast("h")
        length, win, step = len(data), 320, 640   # 40ms 窗，80ms 步进，最多取 80 个语音窗
        out = []
        for start in range(0, max(0, length - win), step):
            seg = data[start:start + win]
            energy = sum(x * x for x in seg) / win
            if energy < 500 * 500:
                continue
            best, best_lag = 0.0, 0
            for lag in range(28, 161):        # 50~285 Hz
                a = seg[:win - lag]
                b = seg[lag:]
                num = sum(x * y for x, y in zip(a, b))
                den = sum(x * x for x in a) + sum(y * y for y in b)
                c = 2.0 * num / den if den else 0.0
                if c > best:
                    best, best_lag = c, lag
            if best_lag and best > 0.5:
                out.append(8000.0 / best_lag)
                if len(out) >= max_windows:
                    break
        return round(statistics.median(out), 1) if len(out) >= 5 else None
    except Exception:
        return None
