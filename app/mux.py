"""ffmpeg 封装：按章节拼接章节 wav → M4B（带章节标记）/ MP3。"""
import logging
import subprocess
import time
from pathlib import Path

from . import config

log = logging.getLogger("nr.mux")


def _esc(v: str) -> str:
    v = (v or "").replace("\\", "\\\\").replace("=", "\\=").replace(";", "\\;").replace("#", "\\#")
    return v.replace("\n", " ").replace("\r", " ")


def build_ffmeta(title: str, chapters: list[dict]) -> str:
    """chapters: [{"index","title","duration"}] 按顺序。"""
    lines = [";FFMETADATA1", f"title={_esc(title)}", f"artist={_esc(config.AUDIOBOOK_ARTIST)}", f"album={_esc(title)}"]
    t = 0.0
    for c in chapters:
        start = int(round(t * 1000))
        t += float(c["duration"])
        end = int(round(t * 1000))
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={start}", f"END={end}", f"title={_esc(c['title'])}"]
    return "\n".join(lines) + "\n"


def _concat_list(wavs: list[Path]) -> str:
    # concat demuxer 的路径用正斜杠，单引号转义
    return "".join(f"file '{str(p).replace(chr(92), '/').replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'\n" for p in wavs)


def run_ffmpeg(args: list[str], timeout: int = 7200) -> tuple[int, str]:
    ff = config.ffmpeg_path()
    if not ff:
        raise RuntimeError("找不到 ffmpeg，请检查 config.FFMPEG_CANDIDATES 或设置环境变量 FFMPEG")
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error"] + args
    log.info("开始调用 ffmpeg 转码封装…")
    log.debug("ffmpeg 命令：" + " ".join(cmd))
    # CREATE_NO_WINDOW：隐藏窗口运行时不要让 ffmpeg 闪黑框
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=0x08000000)
    return p.returncode, (p.stderr or p.stdout or "")[-2000:]


def mux_book(book_id: str, title: str, chapters: list[dict], formats: tuple[str, ...] = ("m4b",)) -> list[dict]:
    """chapters: [{"index","title","wav": Path, "duration": float}]，只传已完成合成的章节。返回输出文件清单。"""
    if not chapters:
        raise ValueError("没有已合成的章节，无法封装")
    from . import library  # 成品命名统一走 library.output_file（out/<书名>.m4b）
    work = config.WORK_DIR / book_id
    config.OUT_DIR.mkdir(parents=True, exist_ok=True)
    list_file = work / "mux_concat.txt"
    meta_file = work / "mux_meta.txt"
    list_file.write_text(_concat_list([c["wav"] for c in chapters]), encoding="utf-8")
    meta_file.write_text(build_ffmeta(title, chapters), encoding="utf-8")

    outputs: list[dict] = []
    common_in = ["-f", "concat", "-safe", "0", "-i", str(list_file), "-i", str(meta_file)]

    for fmt in formats:
        fmt = fmt.lower().lstrip(".")
        out = library.output_file(book_id, fmt, title, chapters)
        # 每本小说独立目录：out\\已合成语音\\<书名>\\，目录不存在先建
        out.parent.mkdir(parents=True, exist_ok=True)
        # 先写到同目录临时文件，成功后原子替换：ffmpeg 中途失败不会把上一次的成品弄丢
        tmp_out = out.with_name(out.stem + ".part" + out.suffix)
        if tmp_out.exists():
            tmp_out.unlink()
        if fmt == "m4b":
            args = common_in + ["-map", "0:a:0", "-map_metadata", "1", "-map_chapters", "1",
                                "-c:a", "aac", "-b:a", config.M4B_BITRATE, "-ac", "1", "-ar", str(config.TTS_SAMPLE_RATE),
                                "-movflags", "+faststart", str(tmp_out)]
        elif fmt == "mp3":
            args = common_in + ["-map", "0:a:0", "-map_metadata", "1", "-map_chapters", "1",
                                "-c:a", "libmp3lame", "-b:a", config.MP3_BITRATE, "-ac", "1", "-ar", str(config.TTS_SAMPLE_RATE),
                                "-id3v2_version", "3", str(tmp_out)]
        else:
            raise ValueError(f"不支持的输出格式: {fmt}")
        t0 = time.time()
        code, err = run_ffmpeg(args)
        if code != 0 or not tmp_out.exists() or tmp_out.stat().st_size < 1024:
            tmp_out.unlink(missing_ok=True)
            raise RuntimeError(f"ffmpeg 封装 {fmt} 失败（code={code}）: {err.strip()[:500]}")
        tmp_out.replace(out)
        total_d = sum(float(c["duration"]) for c in chapters)
        log.info(f"封装完成 | {out.name} | {out.stat().st_size / 1048576:.1f} MB | 音频 {total_d / 3600:.2f} 小时 | 耗时 {time.time() - t0:.1f} 秒")
        # 清掉同格式的旧成品（旧的章节范围/旧书名），并记下本次文件名，页面按索引找文件
        for p in library.output_paths(book_id, fmt):
            if p != out and p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
        library.save_out_index(book_id, fmt, out)
        outputs.append({"format": fmt, "file": out.name, "bytes": out.stat().st_size, "duration_s": round(total_d, 1),
                        "chapters": len(chapters)})
    return outputs