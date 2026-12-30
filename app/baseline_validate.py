#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对 baseline 邻近对照中值得试听的候选做重复合成稳定性复核。"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_baseline_refine_20261230"

CANDIDATES = [
    ("topp_0.99", {"top_p": 0.99, "max_seconds": 60}),
    ("topp_0.98", {"top_p": 0.98, "max_seconds": 60}),
    ("cp_temp_1.0", {"code_predictor_temperature": 1.0, "max_seconds": 60}),
    ("topp_0.95", {"top_p": 0.95, "max_seconds": 60}),
]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    orig = {}
    for name, _ in CANDIDATES:
        p = wav_dir / f"{name}.wav"
        orig[name] = sha256(p) if p.is_file() else ""
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    runs = []
    for name, ov in CANDIDATES:
        for rep in (1, 2):
            tag = f"repeat_{name}_r{rep}"
            wav = wav_dir / f"{tag}.wav"
            print(f"{tag} ...", flush=True)
            if not (wav.is_file() and wav.stat().st_size > 1000):
                _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, {"seed": DEFAULT_SEED, **ov}, wav)
            else:
                elapsed = None
            feat = quickseed.analyze_wav(wav, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            wave = quickseed.waveform_compare(ref_wav, wav)
            m = extract_metrics(feat, sim, wave)
            runs.append({"name": tag, "candidate": name, "overrides": {"seed": DEFAULT_SEED, **ov},
                         "wav": str(wav), "sha256": sha256(wav),
                         "same_as_original": sha256(wav) == orig.get(name, ""),
                         "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                         "metrics": m})
            print(f"    sha={runs[-1]['sha256'][:8]} same={runs[-1]['same_as_original']} f0={m.get('f0_hz')} rate={m.get('rate')} cent={m.get('centroid_hz')}", flush=True)
    lines = ["# baseline 邻近候选重复稳定性复核报告", "",
             f"- 固定：62 字文本、serena、seed={DEFAULT_SEED}、模型 `{config.SPEECHCPP_MODEL}`；每候选重复合成 2 次并与原结果比对。",
             "- 听感仍需人工试听，本报告只判定重复合成稳定性与声学特征。", "",
             "| 候选 | 重复 | SHA256前8 | 与原结果字节一致 | 时长(s) | 语速(字/s) | 基频(Hz) | 停顿占比 | 频谱质心(Hz) | 音色余弦 | 多特征分 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r["metrics"]
        lines.append(f"| {r['candidate']} | r{r['name'][-1]} | {r['sha256'][:8]} | {r['same_as_original']} | {m.get('duration_s')} | {m.get('rate')} | {m.get('f0_hz')} | {m.get('pause_ratio')} | {m.get('centroid_hz')} | {m.get('timbre_cos')} | {m.get('score')} |")
    lines += ["", "## 结论", ""]
    for name, _ in CANDIDATES:
        cs = [r for r in runs if r["candidate"] == name]
        all_same = all(r["same_as_original"] for r in cs) and len({r["sha256"] for r in cs}) == 1
        lines.append(f"- `{name}`：两次重复{'均与原结果逐字节一致' if all_same else '存在不一致'}（原 SHA {orig.get(name,'')[:8]}，重复 {', '.join(r['sha256'][:8] for r in cs)}）。")
    lines += ["", "- 上述只证明参数与种子可稳定复现；预置 serena 声纹仍固定，不能据此声称已复刻样板声纹。"]
    (out_dir / "baseline候选重复稳定性复核报告.md").write_text("\n".join(lines), encoding="utf-8")
    (out_dir / "baseline_validate.json").write_text(json.dumps({"created_at": time.time(), "sample": sample_path.name,
                                                                "text": SAMPLE_TEXT, "seed": DEFAULT_SEED,
                                                                "originals": orig, "runs": runs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report={out_dir / 'baseline候选重复稳定性复核报告.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())