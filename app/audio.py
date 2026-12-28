"""WAV 读写与拼接：内部统一 24kHz 单声道 16bit PCM。"""
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from . import config


def wav_duration(path: Path | str) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate() or 1)


def normalize_wav(src: bytes | str | Path, out_path: Path) -> None:
    """把合成结果转成 24k/mono/s16 的 wav。源已是目标格式就直接落盘（原子替换）。"""
    tmp_in: Path | None = None
    if isinstance(src, (bytes, bytearray)):
        td = config.WORK_DIR / "tmp"
        td.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(suffix=".wav", dir=str(td))
        os.write(fd, bytes(src))
        os.close(fd)
        tmp_in = Path(name)
        src_path = tmp_in
    else:
        src_path = Path(src)

    try:
        ok = False
        try:
            with wave.open(str(src_path), "rb") as w:
                ok = (w.getnchannels() == 1 and w.getsampwidth() == 2
                      and w.getframerate() == config.TTS_SAMPLE_RATE and w.getnframes() > 0)
        except Exception:
            ok = False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if ok:
            tmp_out = out_path.with_name(out_path.name + ".tmp")
            shutil.copyfile(src_path, tmp_out)
            os.replace(tmp_out, out_path)
            return
        ff = config.ffmpeg_path()
        if not ff:
            raise RuntimeError("找不到 ffmpeg，无法转换音频格式")
        tmp_out = out_path.with_name(out_path.name + ".conv.wav")
        cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src_path),
               "-ar", str(config.TTS_SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(tmp_out)]
        # CREATE_NO_WINDOW：隐藏窗口运行时不要让 ffmpeg 闪黑框
        subprocess.run(cmd, check=True, timeout=180, creationflags=0x08000000)
        os.replace(tmp_out, out_path)
    finally:
        if tmp_in is not None:
            try:
                tmp_in.unlink()
            except OSError:
                pass


def fade_out_tail(path: Path | str, ms: int = 80) -> None:
    """对 WAV 末尾做线性淡出（毫秒）：max_seconds 截断的段尾部仍有声，直接拼会有咔哒声。"""
    import array
    p = Path(path)
    with wave.open(str(p), "rb") as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        if sw != 2:
            return
        samples = array.array("h")
        samples.frombytes(w.readframes(n))
    nf = min(len(samples) // ch, int(rate * max(0, ms) / 1000))
    if nf <= 0:
        return
    total = len(samples) // ch
    start = total - nf
    for k in range(nf):
        g = k / float(nf)  # 从 0 线性升到 1（尾部越来越轻）
        base = (start + k) * ch
        for c in range(ch):
            samples[base + c] = int(samples[base + c] * g)
    tmp = p.with_name(p.name + ".fade.tmp")
    with wave.open(str(tmp), "wb") as out:
        out.setnchannels(ch)
        out.setsampwidth(sw)
        out.setframerate(rate)
        out.writeframes(samples.tobytes())
    os.replace(tmp, p)


def concat_wavs(part_paths: list[Path], gap_after_ms: list[int], out_path: Path,
                lead_ms: int = 0, tail_ms: int = 0, rate: int | None = None) -> int:
    """按顺序拼接 wav 并在每个分段后加静音。流式写，不把整本书读进内存。返回总帧数。"""
    rate = rate or config.TTS_SAMPLE_RATE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    total = 0
    with wave.open(str(tmp), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)

        def silence(ms: int):
            nonlocal total
            n = int(rate * max(0, ms) / 1000)
            if n <= 0:
                return
            chunk = b"\x00\x00" * min(n, rate)  # 每次最多写 1 秒，省内存
            left = n
            while left > 0:
                k = min(left, rate)
                out.writeframes(chunk[: k * 2])
                left -= k
            total += n

        silence(lead_ms)
        for i, p in enumerate(part_paths):
            with wave.open(str(p), "rb") as w:
                if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, rate):
                    raise ValueError(f"分段格式不一致，无法拼接: {p}")
                while True:
                    buf = w.readframes(1 << 16)
                    if not buf:
                        break
                    out.writeframes(buf)
                total += w.getnframes()
            if i < len(gap_after_ms):
                silence(gap_after_ms[i])
        silence(tail_ms)
    os.replace(tmp, out_path)
    return total