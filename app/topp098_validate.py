#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""固定 top_p=0.98 的有效候选重复稳定性复核。"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_topp098_20261230"
FIXED = {"seed": DEFAULT_SEED, "top_p": 0.98, "max_seconds": 60}
INSTR_SAMPLE = "年轻女性，中高音区，语速中等偏慢，停顿较多，语气温和轻柔，音量平稳"
CANDIDATES = [
    ("cp_temp10", {"code_predictor_temperature": 1.0}),
    ("cp_dosample_false", {"code_predictor_do_sample": False}),
    ("rep108", {"repetition_penalty": 1.08}),
    ("t11", {"temperature": 1.1}),
    ("rep10", {"repetition_penalty": 1.0}),
    ("cp_topp095", {"code_predictor_top_p": 0.95}),
]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    anchor_wav = root / r"work\少妇白洁_f40ad74c\quickseed\probe_baseline_refine_20261230\wav\topp_0.98.wav"
    orig = {n: sha256(wav_dir / f"{n}.wav") for n, _ in CANDIDATES if (wav_dir / f"{n}.wav").is_file()}
    runs = []
    for name, ov in CANDIDATES:
        for rep in (1, 2):
            tag = f"repeat_{name}_r{rep}"
            wav = wav_dir / f"{tag}.wav"
            print(f"{tag} ...", flush=True)
            if not (wav.is_file() and wav.stat().st_size > 1000):
                _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, {**FIXED, **ov}, wav)
            else:
                elapsed = None
            feat = quickseed.analyze_wav(wav, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            wref = quickseed.waveform_compare(ref_wav, wav)
            w098 = quickseed.waveform_compare(anchor_wav, wav)
            m = extract_metrics(feat, sim, wref)
            h = sha256(wav)
            runs.append({"name": tag, "candidate": name, "overrides": {**FIXED, **ov}, "wav": str(wav),
                         "sha256": h, "same_as_original": h == orig.get(name, ""),
                         "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                         "metrics": m, "wave_vs_098": {"waveform_score": w098.get("waveform_score"),
                                                         "wave_corr": w098.get("wave_corr"),
                                                         "wave_local_corr": w098.get("wave_local_corr"),
                                                         "wave_rmse": w098.get("wave_rmse")}})
            print(f"    sha={h[:8]} same={runs[-1]['same_as_original']} w_ref={m.get('waveform_score')} w098={w098.get('waveform_score')} tcos={m.get('timbre_cos')}", flush=True)
    lines = ["# 固定 top_p=0.98 候选重复稳定性复核报告", "",
             f"- 固定：62 字文本、serena、seed={DEFAULT_SEED}、top_p=0.98、max_seconds=60；每候选重复 2 次并与原结果比对。",
             "- 听感仍由用户试听决定，本报告只给重复稳定性与声学/波形测量。", "",
             "| 候选 | 重复 | SHA前8 | 与原结果一致 | 时长(s) | 语速 | 基频Hz | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 | 对样板波形分 | 对0.98波形分/相关 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r["metrics"]
        w = r["wave_vs_098"]
        lines.append(f"| {r['candidate']} | r{r['name'][-1]} | {r['sha256'][:8]} | {r['same_as_original']} | {m.get('duration_s')} | {m.get('rate')} | {m.get('f0_hz')} | {m.get('pause_ratio')} | {m.get('centroid_hz')} | {m.get('rolloff85_hz')} | {m.get('timbre_cos')} | {m.get('waveform_score')} | {w.get('waveform_score')}/{w.get('wave_corr')} |")
    lines += ["", "## 结论", ""]
    for name, _ in CANDIDATES:
        cs = [r for r in runs if r["candidate"] == name]
        all_same = all(r["same_as_original"] for r in cs) and len({r["sha256"] for r in cs}) == 1
        lines.append(f"- `{name}`：两次重复{'均与原结果逐字节一致' if all_same else '存在不一致'}（原 SHA {orig.get(name,'')[:8]}，重复 {', '.join(r['sha256'][:8] for r in cs)}）。")
    lines += ["", "- 稳定性只说明同参同 seed 可复现；仍是预置 serena 声纹，未变成样板说话人。"]
    (out_dir / "top_p098重复稳定性复核报告.md").write_text("\n".join(lines), encoding="utf-8")
    (out_dir / "topp098_validate.json").write_text(json.dumps({"created_at": time.time(), "sample": sample_path.name,
                                                                "text": SAMPLE_TEXT, "fixed": FIXED,
                                                                "originals": orig, "runs": runs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report={out_dir / 'top_p098重复稳定性复核报告.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())