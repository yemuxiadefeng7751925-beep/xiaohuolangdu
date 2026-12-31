"""目录刷新卡顿修复自检：逐条进度与整书统计分离 / 目录索引免逐条 stat / 增量失效。
在 work/ 下建临时书目录验证，结束后整个删除，不碰任何真实书目。
运行：I:\\novel_reader_lite\\.venv\\Scripts\\python.exe tools\\verify_dir_refresh.py
"""
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import annotate, config, library, progseg, synth  # noqa: E402

BID = "__verify_dir_refresh_tmp__"
FAIL = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))
    if not cond:
        FAIL.append(name)


def write_script(wd: Path, idx: int, texts: list[str]) -> dict:
    lines = [{"text": t, "emotion": "平静"} for t in texts]
    joined = "".join(texts)
    doc = {
        "index": idx, "title": f"第{idx}章", "mode": "program_seg", "seg_ver": progseg.SEG_VER,
        "src_sha1": progseg.content_sha1(joined), "seg_fp": progseg.seg_fingerprint(joined),
        "lines": lines,
    }
    p = annotate.script_path(wd, idx, gpt=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return doc


def main():
    wd = library.work_dir(BID)
    if wd.exists():
        shutil.rmtree(wd)
    wd.mkdir(parents=True)
    try:
        (wd / "live").mkdir()
        (wd / "wav").mkdir()
        (wd / "synth").mkdir()
        voice = library.book_voice(BID)
        engine = library.get_adapter().name
        texts = ["第一句测试文本。", "第二句测试文本，带逗号。", "……"]
        doc = write_script(wd, 1, texts)
        entry = {
            "key": (BID, 1, 1),
            "lite": [{"index": 1, "title": "第1章", "chars": sum(len(t) for t in texts)}],
            "by_idx": {1: {"index": 1, "title": "第1章", "chars": sum(len(t) for t in texts)}},
            "indices": [1],
        }

        def summary():
            return library._summary_and_playable(BID, entry, voice, engine)

        s, pl = summary()
        check("初始：纯标点条自动算就绪 → partial 1/3", s["script_done"] == 1 and s["synth_done"] == 0 and pl[0]["synth_state"] == "partial" and pl[0]["synth_lines_ready"] == 1, pl[0])

        # 1) 写一条 live 音频：仅该章 ready +1，状态变 partial 2/3
        p0 = synth.line_audio_path(wd, 1, 0, doc["lines"][0], voice, engine)
        p0.write_bytes(b"\x00" * 100)
        s, pl = summary()
        check("写第1条live后 partial 2/3", pl[0]["synth_state"] == "partial" and pl[0]["synth_lines_ready"] == 2 and s["synth_done"] == 0, pl[0])

        # 2) 再写第2条的分段缓存：整章 lines 待拼接
        segs = synth.line_seg_paths(wd, doc["lines"][1], voice, engine)
        for sp in segs:
            sp.write_bytes(b"\x00" * 100)
        s, pl = summary()
        check("写第2条分段后 lines 待拼接", pl[0]["synth_state"] == "lines" and pl[0]["synth_lines_ready"] == 3 and s["pending_join"] == 1 and s["synth_done"] == 1, (pl[0], s))

        # 3) 换种子：段/条缓存键变化，逐条就绪回落到只剩纯标点（整书统计自动失效）
        synth.save_book_seed(wd, 123456)
        s, pl = summary()
        check("换种子后仅纯标点就绪 partial 1/3", pl[0]["synth_state"] == "partial" and pl[0]["synth_lines_ready"] == 1 and s["pending_join"] == 0 and s["synth_done"] == 0, (pl[0], s))
        synth.save_book_seed(wd, None)
        s, pl = summary()
        check("恢复默认种子后重新就绪", pl[0]["synth_state"] == "lines" and s["pending_join"] == 1, pl[0])

        # 5) 写章节成品标记：变已合成 chapter，duration 入统计
        cond = synth._cond_sig(wd, engine)
        synth.chapter_wav_path(wd, 1).write_bytes(b"\x00" * 100)
        synth.marker_path(wd, 1).write_text(json.dumps({
            "index": 1, "title": "第1章", "ver": synth.SYNTH_VER, "voice": voice,
            "cond_sig": cond, "frames": 24000, "duration_s": 12.5, "lines": 3, "ts": time.time(),
        }, ensure_ascii=False), encoding="utf-8")
        s, pl = summary()
        check("标记出现后 chapter/时长统计", pl[0]["synth_state"] == "chapter" and pl[0]["duration_s"] == 12.5 and s["synth_done"] == 1 and s["pending_join"] == 0 and s["duration_s"] == 12.5, (pl[0], s))

        # 6) 逐条就绪与旧逐条真值函数一致
        for idx in (1,):
            flags = synth.lines_ready_flags(wd, idx, doc["lines"], voice, engine)
            old = [synth.line_ready(wd, idx, li, ln, voice, engine) for li, ln in enumerate(doc["lines"])]
            check("lines_ready_flags 与 line_ready 一致", flags == old, (flags, old))

        # 7) 删第2章稿后旧条目缓存清理（模拟换稿删除）
        doc2 = write_script(wd, 2, ["第二章句子。"])
        entry["lite"].append({"index": 2, "title": "第2章", "chars": 6})
        entry["by_idx"][2] = {"index": 2, "title": "第2章", "chars": 6}
        entry["indices"].append(2)
        s, pl = summary()
        check("第2章纳入统计", s["script_done"] == 2 and any(x["index"] == 2 for x in pl))
        annotate.script_path(wd, 2, gpt=True).unlink()
        s, pl = summary()
        check("删稿后第2章退出统计", s["script_done"] == 1 and all(x["index"] != 2 for x in pl) and 2 not in library._item_cache.get(BID, {}), s)
    finally:
        shutil.rmtree(wd, ignore_errors=True)
        library._doc_cache.clear()
        library._marker_cache.clear()
        library._item_cache.pop(BID, None)
        library._summary_cache.pop(BID, None)
        synth._status_cache.clear()
        synth._plan_cache.clear()
        synth._dir_index_cache.clear()
        synth._seed_cache.clear()
        library._voice_cache.pop(BID, None)

    print("RESULT:", "ALL PASS" if not FAIL else f"{len(FAIL)} FAILED: {FAIL}")
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
