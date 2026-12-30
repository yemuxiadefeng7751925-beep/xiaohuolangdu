#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""以用户试听确认的 baseline（默认参数）为当前最佳听感参照，做小幅邻近对照。

固定：62 字文本、serena、seed=1441136385、其余同 baseline；只做 baseline 附近的小改动，
针对实测差距：基频 216.2→目标 235.3Hz、频谱质心 274.3→327.0Hz、停顿占比 0.344→0.291。
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_baseline_refine_20261230"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def experiments() -> list[dict]:
    def e(name, group, desc, **ov):
        return {"name": name, "group": group, "desc": desc, "overrides": {"seed": DEFAULT_SEED, "max_seconds": 60, **ov}}
    return [
        e("baseline_repeat", "基线复核", "默认参数重复合成，验证与 matrix_single baseline 逐字节一致"),
        e("temp_0.95", "温度邻域", "temperature=0.95（默认0.9）", temperature=0.95),
        e("temp_1.0", "温度邻域", "temperature=1.0", temperature=1.0),
        e("temp_1.1", "温度邻域", "temperature=1.1", temperature=1.1),
        e("topp_0.95", "top_p邻域", "top_p=0.95（默认1.0）", top_p=0.95),
        e("topp_0.98", "top_p邻域", "top_p=0.98", top_p=0.98),
        e("topp_0.99", "top_p邻域", "top_p=0.99", top_p=0.99),
        e("rep_1.02", "重复惩罚邻域", "repetition_penalty=1.02（默认1.05）", repetition_penalty=1.02),
        e("rep_1.08", "重复惩罚邻域", "repetition_penalty=1.08", repetition_penalty=1.08),
        e("cp_temp_0.8", "code_predictor温度邻域", "code_predictor_temperature=0.8（默认0.9）", code_predictor_temperature=0.8),
        e("cp_temp_1.0", "code_predictor温度邻域", "code_predictor_temperature=1.0", code_predictor_temperature=1.0),
        e("cp_temp_1.1", "code_predictor温度邻域", "code_predictor_temperature=1.1", code_predictor_temperature=1.1),
        e("cp_topp_0.95", "code_predictor top_p邻域", "code_predictor_top_p=0.95（默认1.0）", code_predictor_top_p=0.95),
        e("topk_40", "top_k邻域", "top_k=40（默认50）", top_k=40),
        e("topk_60", "top_k邻域", "top_k=60（默认50）", top_k=60),
    ]


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    # 用 matrix_single 的 baseline 作为对比锚点
    prev = out_dir.parent / "probe_matrix_20261230" / "wav" / "baseline.wav"
    if prev.is_file():
        base_wav = prev
    else:
        base_wav = wav_dir / "baseline_repeat.wav"
    runs = []
    for e in experiments():
        wav_path = wav_dir / f"{e['name']}.wav"
        print(f"{e['name']} · {e['desc']} ...", flush=True)
        try:
            if not (wav_path.is_file() and wav_path.stat().st_size > 1000):
                _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, e["overrides"], wav_path)
            else:
                elapsed = None
            feat = quickseed.analyze_wav(wav_path, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            wave = quickseed.waveform_compare(ref_wav, wav_path)
            m = extract_metrics(feat, sim, wave)
            r = {**e, "wav": str(wav_path), "sha256": sha256(wav_path),
                 "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                 "metrics": m, "error": ""}
            print(f"    ok sha={r['sha256'][:8]} f0={m.get('f0_hz')} rate={m.get('rate')} pause={m.get('pause_ratio')} cent={m.get('centroid_hz')} score={m.get('score')}", flush=True)
        except Exception as ex:
            r = {**e, "wav": str(wav_path), "sha256": "", "elapsed_s": None, "metrics": {}, "error": f"{type(ex).__name__}: {ex}"}
            print(f"    FAIL {r['error']}", flush=True)
        runs.append(r)

    base_sha = sha256(base_wav) if base_wav.is_file() else ""
    base_m = next((r["metrics"] for r in runs if r["name"] == "baseline_repeat" and r["metrics"]), None) or {}
    base_feat = quickseed.analyze_wav(base_wav, SAMPLE_TEXT) if base_wav.is_file() else {}
    base_sim = quickseed.similarity(ref_feat, base_feat) if base_feat else {}
    base_wave = quickseed.waveform_compare(ref_wav, base_wav) if base_wav.is_file() else {}
    base_m = extract_metrics(base_feat, base_sim, base_wave) if base_feat else base_m

    for r in runs:
        if not r["metrics"]:
            r["vs_baseline"] = {}
            continue
        same = bool(base_sha and r["sha256"] == base_sha)
        if same:
            wc = {"wave_corr": 1.0, "wave_local_corr": 1.0, "wave_rmse": 0.0}
        else:
            wc = quickseed.waveform_compare(base_wav, Path(r["wav"]))
        m = r["metrics"]
        r["vs_baseline"] = {
            "same_bytes": same, "wave_corr": wc.get("wave_corr"), "wave_local_corr": wc.get("wave_local_corr"),
            "wave_rmse": wc.get("wave_rmse"),
            "d_f0_hz": round((m.get("f0_hz") or 0) - (base_m.get("f0_hz") or 0), 1),
            "d_rate": round((m.get("rate") or 0) - (base_m.get("rate") or 0), 2),
            "d_pause_ratio": round((m.get("pause_ratio") or 0) - (base_m.get("pause_ratio") or 0), 3),
            "d_centroid_hz": round((m.get("centroid_hz") or 0) - (base_m.get("centroid_hz") or 0), 1),
            "d_score": round((m.get("score") or 0) - (base_m.get("score") or 0), 1),
        }
    lines = ["# 以 baseline 为听感参照的邻近对照实验报告", "",
             f"- 用户实际试听结论：`baseline.wav` 最贴近 15 秒样板，但仍是接近、有明显差距；不把 `top_k=10` 或交互最高分当听感最佳。",
             f"- 固定：同 62 字文本、voice=serena、seed={DEFAULT_SEED}、模型 `{config.SPEECHCPP_MODEL}`；仅改 baseline 默认参数附近的小幅值。",
             "- 数值来自真实 WAV 测量；听感需人工复听确认，本报告不代替人耳结论。", "",
             "| 名称 | 组 | 参数 | SHA256前8 | 时长(s) | 语速(字/s) | 基频(Hz) | 停顿占比 | 频谱质心(Hz) | 音色余弦 | 多特征分 | 与baseline字节相同 | vs baseline Δ基频 | Δ语速 | Δ停顿占比 | Δ质心 | Δ评分 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r.get("metrics") or {}
        v = r.get("vs_baseline") or {}
        lines.append(f"| {r['name']} | {r['group']} | {r['desc']} | {(r.get('sha256') or '')[:8]} | {m.get('duration_s','—')} | {m.get('rate','—')} | {m.get('f0_hz','—')} | {m.get('pause_ratio','—')} | {m.get('centroid_hz','—')} | {m.get('timbre_cos','—')} | {m.get('score','—')} | {v.get('same_bytes','—')} | {v.get('d_f0_hz','—')} | {v.get('d_rate','—')} | {v.get('d_pause_ratio','—')} | {v.get('d_centroid_hz','—')} | {v.get('d_score','—')} | {r.get('error','')} |")
    lines += ["", "## 与样板基准的差距（同口径）", "",
              f"- 样板：基频 235.3Hz、语速 6.09 字/秒、停顿占比 0.291、频谱质心 327.0Hz、动态范围 10.5dB。",
              f"- baseline：基频 {base_m.get('f0_hz')}Hz（差 {base_m.get('f0_diff_st')} 半音）、语速 {base_m.get('rate')}、停顿占比 {base_m.get('pause_ratio')}、频谱质心 {base_m.get('centroid_hz')}Hz、音色余弦 {base_m.get('timbre_cos')}、多特征分 {base_m.get('score')}。",
              "", "## 稳定性", "",
              f"- baseline_repeat 与 matrix_single baseline：SHA 是否一致 = {next((r.get('vs_baseline', {}).get('same_bytes') for r in runs if r['name'] == 'baseline_repeat'), None)}。",
              "- 其余候选的重复稳定性需在挑出值得试听的候选后继续复测；当前先保留全部 WAV 供试听。",
              "", "## 产物", "",
              f"- JSON：`{out_dir / 'baseline_refine.json'}`",
              f"- 音频目录：`{wav_dir}`"]
    (out_dir / "baseline听感参照邻近对照报告.md").write_text("\n".join(lines), encoding="utf-8")
    payload = {"created_at": time.time(), "sample": sample_path.name, "text": SAMPLE_TEXT,
               "seed": DEFAULT_SEED, "voice": "serena", "model": config.SPEECHCPP_MODEL,
               "listening_reference": "baseline.wav（用户试听确认最贴近样板，但仍有明显差距）",
               "baseline_metrics": base_m, "runs": runs}
    (out_dir / "baseline_refine.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report={out_dir / 'baseline听感参照邻近对照报告.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())