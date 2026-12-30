#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对 top_p=0.98 二阶段探测入围候选做重复稳定性复核。"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, SAMPLE_TEXT, extract_metrics, synth_one
from .topp098_round2_probe import ANCHOR_REL, OUT_REL, composite_score


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default="", help="逗号分隔候选名；空=读取探测 JSON 的 candidates")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    probe_json = out_dir / "topp098_round2_probe.json"
    data = json.loads(probe_json.read_text(encoding="utf-8"))
    runs_by_name = {r["name"]: r for r in data.get("runs", [])}
    if args.candidates:
        names = [x.strip() for x in args.candidates.split(",") if x.strip()]
    else:
        names = list(data.get("candidates") or [])
    if not names:
        raise SystemExit("没有可复核的候选")
    missing = [n for n in names if n not in runs_by_name]
    if missing:
        raise SystemExit(f"候选不在探测 JSON 中: {missing}")

    fixed = data["fixed"]
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    anchor_wav = (root / ANCHOR_REL).resolve()
    anchor_sha = sha256(anchor_wav)

    runs = []
    vp = out_dir / "topp098_round2_validate.json"
    for name in names:
        orig = runs_by_name[name]
        params = {**fixed, **orig.get("overrides", {})}
        for rep in (1, 2):
            tag = f"repeat_{name}_r{rep}"
            wav = wav_dir / f"{tag}.wav"
            print(f"{tag} ...", flush=True)
            try:
                if not (wav.is_file() and wav.stat().st_size > 1000):
                    _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, params, wav)
                else:
                    elapsed = None
                feat = quickseed.analyze_wav(wav, SAMPLE_TEXT)
                sim = quickseed.similarity(ref_feat, feat)
                w_ref = quickseed.waveform_compare(ref_wav, wav)
                w_098 = quickseed.waveform_compare(anchor_wav, wav)
                m = extract_metrics(feat, sim, w_ref)
                h = sha256(wav)
                comp = composite_score(m, w_098)
                r = {"name": tag, "candidate": name, "repeat": rep, "params": params,
                     "wav": str(wav), "sha256": h, "orig_sha256": orig.get("sha256", ""),
                     "same_as_original": h == orig.get("sha256", ""),
                     "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                     "metrics": m, "wave_vs_098": w_098, "composite_score": comp, "error": ""}
                print(f"    sha={h[:8]} same={r['same_as_original']} f0={m.get('f0_hz')} rate={m.get('rate')} "
                      f"cent={m.get('centroid_hz')} roll={m.get('rolloff85_hz')} tcos={m.get('timbre_cos')} "
                      f"score={m.get('score')} w_ref={m.get('waveform_score')} "
                      f"w098={w_098.get('waveform_score')} corr={w_098.get('wave_corr')} comp={comp}", flush=True)
            except Exception as ex:
                r = {"name": tag, "candidate": name, "repeat": rep, "params": params,
                     "wav": str(wav), "sha256": "", "orig_sha256": orig.get("sha256", ""),
                     "same_as_original": False, "elapsed_s": None, "metrics": {},
                     "wave_vs_098": {}, "composite_score": None, "error": f"{type(ex).__name__}: {ex}"}
                print(f"    FAIL {r['error']}", flush=True)
            runs.append(r)
            vp.write_text(json.dumps({"created_at": time.time(), "sample": sample_path.name, "text": SAMPLE_TEXT,
                                      "fixed": fixed, "anchor_sha256": anchor_sha, "candidates": names,
                                      "runs": runs}, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# top_p=0.98 二阶段入围候选重复稳定性复核报告", "",
             f"- 基准：当前首选 `top_p=0.98`（SHA256 `{anchor_sha}`，SHA前8 `b2330c66`）；15 秒样板：`{sample_path.name}`。",
             "- 固定：serena、seed=1441136385、top_p=0.98、temperature=0.9、top_k=50、repetition_penalty=1.05、code_predictor 默认、max_seconds=60；不传 ref_audio/speed。",
             "- 每个入围候选按同参数、同 seed 重复 2 次，与原结果 SHA 逐字节比对，并重新测量双波形与多特征。", "",
             "| 候选 | 重复 | SHA前8 | 与原结果一致 | 时长(s) | 语速 | 基频Hz | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 | 多特征分 | 对样板波形分/相关 | 对0.98波形分/相关 | 综合接近度 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r.get("metrics") or {}
        w98 = r.get("wave_vs_098") or {}
        lines.append(
            f"| {r['candidate']} | r{r['repeat']} | {(r.get('sha256') or '')[:8]} | {r['same_as_original']} | "
            f"{m.get('duration_s', '—')} | {m.get('rate', '—')} | {m.get('f0_hz', '—')} | {m.get('pause_ratio', '—')} | "
            f"{m.get('centroid_hz', '—')} | {m.get('rolloff85_hz', '—')} | {m.get('timbre_cos', '—')} | "
            f"{m.get('score', '—')} | {m.get('waveform_score', '—')}/{m.get('wave_corr', '—')} | "
            f"{w98.get('waveform_score', '—')}/{w98.get('wave_corr', '—')} | {r.get('composite_score', '—')} |"
        )
    lines += ["", "## 结论", ""]
    for name in names:
        cs = [r for r in runs if r["candidate"] == name]
        ok = len(cs) == 2 and all(not r.get("error") and r["same_as_original"] for r in cs) and len({r["sha256"] for r in cs}) == 1
        lines.append(
            f"- `{name}`：{'两次重复均与原结果逐字节一致（SHA ' + cs[0]['sha256'][:8] + '）' if ok else '存在不一致或失败，需复查'}。"
        )
    lines += ["", "- 稳定性只说明同参同 seed 可复现；仍是预置 serena 女声，未变成样板说话人。",
              "- 是否试听最佳仍由用户最终确认；未启动 200 个十批，未动 6 章成品，未启动 35B，未跑 9B 投机测试。",
              "", f"- 数据：`{vp}`", f"- WAV：`{wav_dir}`"]
    report = out_dir / "top_p098二阶段重复稳定性复核报告.md"
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"report={report}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())