#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""固定 top_p=0.98，逐项微调其他生成参数，并做双重波形对比与特征综合分析。

对比对象：
  1) 当前选定的 0.98 样本：probe_baseline_refine_20261230/wav/topp_0.98.wav（SHA b2330c66）
  2) 15 秒样板：样本/少妇白洁001_3到18秒.mp3
模型只接收 speech.cpp 支持的生成参数；不发送 ref_audio / speed；波形只在生成后对比。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_topp098_20261230"
FIXED = {"seed": DEFAULT_SEED, "top_p": 0.98, "max_seconds": 60}
INSTR_SAMPLE = "年轻女性，中高音区，语速中等偏慢，停顿较多，语气温和轻柔，音量平稳"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def experiments() -> list[dict]:
    def e(name, group, desc, **ov):
        return {"name": name, "group": group, "desc": desc, "overrides": {**FIXED, **ov}}
    return [
        e("t08", "temperature", "temperature=0.8（默认0.9）", temperature=0.8),
        e("t085", "temperature", "temperature=0.85", temperature=0.85),
        e("t095", "temperature", "temperature=0.95", temperature=0.95),
        e("t10", "temperature", "temperature=1.0", temperature=1.0),
        e("t11", "temperature", "temperature=1.1", temperature=1.1),
        e("tk10", "top_k", "top_k=10（默认50）", top_k=10),
        e("tk20", "top_k", "top_k=20", top_k=20),
        e("tk40", "top_k", "top_k=40", top_k=40),
        e("tk60", "top_k", "top_k=60", top_k=60),
        e("tk100", "top_k", "top_k=100", top_k=100),
        e("rep10", "repetition_penalty", "repetition_penalty=1.0（默认1.05）", repetition_penalty=1.0),
        e("rep102", "repetition_penalty", "repetition_penalty=1.02", repetition_penalty=1.02),
        e("rep108", "repetition_penalty", "repetition_penalty=1.08", repetition_penalty=1.08),
        e("rep12", "repetition_penalty", "repetition_penalty=1.2", repetition_penalty=1.2),
        e("cp_dosample_false", "code_predictor", "code_predictor_do_sample=false", code_predictor_do_sample=False),
        e("cp_topk10", "code_predictor", "code_predictor_top_k=10", code_predictor_top_k=10),
        e("cp_topk100", "code_predictor", "code_predictor_top_k=100", code_predictor_top_k=100),
        e("cp_topp09", "code_predictor", "code_predictor_top_p=0.9", code_predictor_top_p=0.9),
        e("cp_topp095", "code_predictor", "code_predictor_top_p=0.95", code_predictor_top_p=0.95),
        e("cp_temp08", "code_predictor", "code_predictor_temperature=0.8", code_predictor_temperature=0.8),
        e("cp_temp10", "code_predictor", "code_predictor_temperature=1.0", code_predictor_temperature=1.0),
        e("cp_temp11", "code_predictor", "code_predictor_temperature=1.1", code_predictor_temperature=1.1),
        e("dosample_false", "do_sample", "do_sample=false", do_sample=False),
        e("instr_gentle", "instructions", "温柔、偏轻、语速稍慢、停顿自然", instructions="用温柔、偏轻、语速稍慢、停顿自然的语气朗读"),
        e("instr_sample", "instructions", "按样板测量特征写的文字描述", instructions=INSTR_SAMPLE),
        e("instr_bright", "instructions", "明亮、偏快、元音清晰", instructions="用明亮、偏快、元音清晰的语气朗读"),
        e("seed_plus1", "seed", "seed+1", seed=DEFAULT_SEED + 1),
        e("seed_plus2", "seed", "seed+2", seed=DEFAULT_SEED + 2),
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="逗号分隔的子集名称；空=全部")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    anchor_wav = root / r"work\少妇白洁_f40ad74c\quickseed\probe_baseline_refine_20261230\wav\topp_0.98.wav"
    anchor_sha = sha256(anchor_wav)
    anchor_feat = quickseed.analyze_wav(anchor_wav, SAMPLE_TEXT)
    anchor_sim = quickseed.similarity(ref_feat, anchor_feat)
    anchor_wave_ref = quickseed.waveform_compare(ref_wav, anchor_wav)
    anchor_m = extract_metrics(anchor_feat, anchor_sim, anchor_wave_ref)

    exps = experiments()
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        exps = [e for e in exps if e["name"] in wanted]
    runs = []
    for i, e in enumerate(exps, 1):
        wav = wav_dir / f"{e['name']}.wav"
        print(f"[{i}/{len(exps)}] {e['name']} · {e['desc']}", flush=True)
        try:
            if not (wav.is_file() and wav.stat().st_size > 1000):
                _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, e["overrides"], wav)
            else:
                elapsed = None
            feat = quickseed.analyze_wav(wav, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            w_ref = quickseed.waveform_compare(ref_wav, wav)
            m = extract_metrics(feat, sim, w_ref)
            h = sha256(wav)
            if h == anchor_sha:
                w_098 = {"waveform_score": 100.0, "wave_corr": 1.0, "wave_local_corr": 1.0, "wave_rmse": 0.0,
                         "wave_scale_applied": False, "wave_lag_ms": 0.0, "wave_identical": True}
            else:
                w_098 = quickseed.waveform_compare(anchor_wav, wav)
            r = {**e, "stage": "topp098", "wav": str(wav), "sha256": h, "same_as_098": h == anchor_sha,
                 "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                 "metrics": m, "wave_vs_098": w_098, "error": ""}
            print(f"    ok sha={h[:8]} same098={r['same_as_098']} f0={m.get('f0_hz')} rate={m.get('rate')} "
                  f"pause={m.get('pause_ratio')} cent={m.get('centroid_hz')} roll={m.get('rolloff85_hz')} "
                  f"tcos={m.get('timbre_cos')} score={m.get('score')} wave_ref={m.get('waveform_score')} "
                  f"wave098={w_098.get('waveform_score')} corr098={w_098.get('wave_corr')}", flush=True)
        except Exception as ex:
            r = {**e, "stage": "topp098", "wav": str(wav), "sha256": "", "same_as_098": False,
                 "elapsed_s": None, "metrics": {}, "wave_vs_098": {}, "error": f"{type(ex).__name__}: {ex}"}
            print(f"    FAIL {r['error']}", flush=True)
        runs.append(r)

    # 汇总：与 0.98 锚点差异、与样板差距
    prev = {}
    jp = out_dir / "topp098_probe.json"
    if jp.is_file():
        try:
            prev = {r["name"]: r for r in json.loads(jp.read_text(encoding="utf-8")).get("runs", [])}
        except Exception:
            prev = {}
    for r in runs:
        prev[r["name"]] = r
    all_runs = list(prev.values())
    for r in all_runs:
        m = r.get("metrics") or {}
        r["vs_098"] = {
            "same_bytes": bool(r.get("same_as_098")),
            "d_f0_hz": round((m.get("f0_hz") or 0) - (anchor_m.get("f0_hz") or 0), 1) if m else None,
            "d_rate": round((m.get("rate") or 0) - (anchor_m.get("rate") or 0), 2) if m else None,
            "d_pause_ratio": round((m.get("pause_ratio") or 0) - (anchor_m.get("pause_ratio") or 0), 3) if m else None,
            "d_centroid_hz": round((m.get("centroid_hz") or 0) - (anchor_m.get("centroid_hz") or 0), 1) if m else None,
            "d_rolloff85_hz": round((m.get("rolloff85_hz") or 0) - (anchor_m.get("rolloff85_hz") or 0), 1) if m else None,
            "d_timbre_cos": round((m.get("timbre_cos") or 0) - (anchor_m.get("timbre_cos") or 0), 3) if m else None,
            "d_score": round((m.get("score") or 0) - (anchor_m.get("score") or 0), 1) if m else None,
        }

    order = [e["name"] for e in experiments()]
    rank = {n: i for i, n in enumerate(order)}
    all_runs.sort(key=lambda r: rank.get(r["name"], 999))

    lines = ["# 固定 top_p=0.98 的单参数微调与双波形对比报告", "",
             f"- 当前选定 0.98 样本：`{anchor_wav}`（SHA256 `{anchor_sha}`）；15 秒样板：`{sample_path.name}`。",
             f"- 固定：{len(SAMPLE_TEXT)} 字同段文本、serena、seed={DEFAULT_SEED}、top_p=0.98、max_seconds=60；每次只改一个参数；模型不接收 ref_audio/speed，波形仅生成后对比。",
             "- 听感结论由用户试听决定，本报告只给真实测量与候选列表。", "",
             "## 0.98 锚点特征", "",
             f"- 时长 {anchor_m.get('duration_s')}s，语速 {anchor_m.get('rate')}，基频 {anchor_m.get('f0_hz')}Hz（样板 235.3Hz），停顿占比 {anchor_m.get('pause_ratio')}，质心 {anchor_m.get('centroid_hz')}Hz（样板 327.0Hz），滚降 {anchor_m.get('rolloff85_hz')}Hz，音色余弦 {anchor_m.get('timbre_cos')}，多特征分 {anchor_m.get('score')}；vs 样板波形分 {anchor_m.get('waveform_score')}、相关 {anchor_m.get('wave_corr')}。",
             "", "| 名称 | 参数变化 | SHA前8 | 与0.98相同 | 时长(s) | 语速 | 基频Hz | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 | 多特征分 | 对样板波形分/相关 | 对0.98波形分/相关 | 对0.98局部相关/RMSE |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in all_runs:
        m = r.get("metrics") or {}
        w98 = r.get("wave_vs_098") or {}
        lines.append(f"| {r['name']} | {r['desc']} | {(r.get('sha256') or '')[:8]} | {r.get('same_as_098')} | {m.get('duration_s','—')} | {m.get('rate','—')} | {m.get('f0_hz','—')} | {m.get('pause_ratio','—')} | {m.get('centroid_hz','—')} | {m.get('rolloff85_hz','—')} | {m.get('timbre_cos','—')} | {m.get('score','—')} | {m.get('waveform_score','—')}/{m.get('wave_corr','—')} | {w98.get('waveform_score','—')}/{w98.get('wave_corr','—')} | {w98.get('wave_local_corr','—')}/{w98.get('wave_rmse','—')} |")
    lines += ["", "## 观察说明（客观测量，不代替听感）", "",
              "- `与0.98相同=True` 表示参数改动未改变输出（逐字节与 0.98 样本一致）；否则给出对齐后波形分数、相关、局部相关与逐点 RMSE。",
              "- `对样板波形分` 以 15 秒样板为基准；`对0.98波形分` 以当前选定 0.98 样本为基准。",
              "- 所有候选仍是预置 serena 女声；参数只能改变韵律/采样与粗粒度频谱统计，不能改变声纹本色；听感由用户试听决定。",
              "- 未启动 200 个十批，未动 6 章成品，未启动 35B，未跑 9B 投机测试。", "",
              f"- 数据：`{jp}`", f"- WAV：`{wav_dir}`"]
    (out_dir / "top_p098单参数微调报告.md").write_text("\n".join(lines), encoding="utf-8")
    jp.write_text(json.dumps({"created_at": time.time(), "anchor": {"wav": str(anchor_wav), "sha256": anchor_sha, "metrics": anchor_m},
                              "fixed": FIXED, "sample": sample_path.name, "text": SAMPLE_TEXT,
                              "runs": all_runs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report={out_dir / 'top_p098单参数微调报告.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())