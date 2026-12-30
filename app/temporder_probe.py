#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""temperature 先粗后细有序对照（固定 seed/文本/音色）。

阶段：
  coarse: 0.1→0.9 每 0.1 粗调，再 0.9、0.8 降序复核（验证同参数可复现与稳定性）
  fine:   在粗调确认有效后，围绕选定中心测试 0.001~0.005 偏移

用法：
  .venv\\Scripts\\python.exe -m app.temporder_probe --stage coarse
  .venv\\Scripts\\python.exe -m app.temporder_probe --stage fine --center 0.6 --offsets 0.001,0.002,0.003,0.004,0.005
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_temp_order_20261230"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_temp(temp: float, tag: str, out_dir: Path, ref_wav: Path, ref_feat: dict) -> dict:
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    wav_path = wav_dir / f"{tag}.wav"
    print(f"temperature={temp} [{tag}] ...", flush=True)
    if wav_path.is_file() and wav_path.stat().st_size > 1000:
        elapsed = None
    else:
        _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT,
                               {"seed": DEFAULT_SEED, "temperature": temp}, wav_path)
    feat = quickseed.analyze_wav(wav_path, SAMPLE_TEXT)
    sim = quickseed.similarity(ref_feat, feat)
    wave = quickseed.waveform_compare(ref_wav, wav_path)
    m = extract_metrics(feat, sim, wave)
    r = {"temperature": temp, "tag": tag, "wav": str(wav_path), "sha256": sha256(wav_path),
         "elapsed_s": round(elapsed, 1) if elapsed is not None else None, "metrics": m}
    print(f"    sha={r['sha256'][:12]} f0={m.get('f0_hz')} rate={m.get('rate')} "
          f"pause={m.get('pause_ratio')} centroid={m.get('centroid_hz')} "
          f"dur={m.get('duration_s')} score={m.get('score')}", flush=True)
    return r


def write_report(out_dir: Path, title: str, runs: list[dict], extra_lines: list[str]) -> None:
    lines = [f"# {title}", "",
             f"- 样板：`{DEFAULT_SAMPLE}`；固定文本 {len(SAMPLE_TEXT)} 字；模型 `{config.SPEECHCPP_MODEL}`；voice=serena；seed=`{DEFAULT_SEED}`；仅变 temperature。",
             "- 所有数值来自真实 WAV 的 `quickseed.analyze_wav / similarity / waveform_compare` 测量；听感需人工试听 `wav/` 下文件确认。", "",
             "| 温度 | 标签 | SHA256前12 | 字节/参数 | 时长(s) | 语速(字/s) | 基频(Hz) | 停顿占比 | 频谱质心(Hz) | 滚降85(Hz) | 音色余弦 | 动态范围(dB) | 多特征分 | 波形分 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r["metrics"]
        lines.append(f"| {r['temperature']} | {r['tag']} | {r['sha256'][:12]} | — | {m.get('duration_s')} | {m.get('rate')} | {m.get('f0_hz')} | {m.get('pause_ratio')} | {m.get('centroid_hz')} | {m.get('rolloff85_hz')} | {m.get('timbre_cos')} | {m.get('dynamic_range_db')} | {m.get('score')} | {m.get('waveform_score')} |")
    lines += [""] + extra_lines + [""]
    (out_dir / f"{title}.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["coarse", "fine"], default="coarse")
    ap.add_argument("--center", type=float, default=0.6)
    ap.add_argument("--offsets", default="0.001,0.002,0.003,0.004,0.005")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    json_path = out_dir / ("temp_order.json" if args.stage == "coarse" else "temp_fine.json")

    if args.stage == "coarse":
        temps = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
        runs = [run_temp(t, f"coarse_{t:.1f}", out_dir, ref_wav, ref_feat) for t in temps]
        # 降序复核：0.9、0.8 各重跑一次，检查同参数是否逐字节复现
        recheck = [run_temp(t, f"recheck_{t:.1f}", out_dir, ref_wav, ref_feat) for t in (0.9, 0.8)]
        extra = ["## 降序复核", ""]
        by_tag = {r["tag"]: r for r in runs}
        for rr in recheck:
            base_tag = f"coarse_{rr['temperature']:.1f}"
            b = by_tag[base_tag]
            same = rr["sha256"] == b["sha256"]
            extra.append(f"- {rr['temperature']}：{'与粗调 WAV 逐字节一致' if same else '与粗调 WAV 不一致'}（{b['sha256'][:12]} / {rr['sha256'][:12]}）；"
                         f"基频 {b['metrics'].get('f0_hz')}→{rr['metrics'].get('f0_hz')}Hz，语速 {b['metrics'].get('rate')}→{rr['metrics'].get('rate')}，多特征分 {b['metrics'].get('score')}→{rr['metrics'].get('score')}。")
        extra += ["", "## 相邻 0.1 档位差异（粗调）", ""]
        for a, b in zip(runs, runs[1:]):
            am, bm = a["metrics"], b["metrics"]
            extra.append(f"- {a['temperature']}→{b['temperature']}：SHA 不同={a['sha256'] != b['sha256']}，Δ基频 {round((bm.get('f0_hz') or 0)-(am.get('f0_hz') or 0),1)}Hz，Δ语速 {round((bm.get('rate') or 0)-(am.get('rate') or 0),2)} 字/秒，Δ停顿占比 {round((bm.get('pause_ratio') or 0)-(am.get('pause_ratio') or 0),3)}，Δ多特征分 {round((bm.get('score') or 0)-(am.get('score') or 0),1)}。")
        write_report(out_dir, "temperature_粗调0.1到0.9与降序复核报告", runs + recheck, extra)
        payload = {"stage": "coarse", "created_at": time.time(), "sample": sample_path.name, "text": SAMPLE_TEXT,
                   "seed": DEFAULT_SEED, "voice": "serena", "model": config.SPEECHCPP_MODEL,
                   "runs": runs + recheck, "recheck": [r["tag"] for r in recheck]}
    else:
        offsets = [float(x) for x in args.offsets.split(",") if x.strip()]
        runs = []
        for off in offsets:
            temp = round(args.center + off, 6)
            runs.append(run_temp(temp, f"fine_{temp:g}", out_dir, ref_wav, ref_feat))
        base_path = out_dir / "wav" / f"coarse_{args.center:.1f}.wav"
        if not base_path.is_file():
            base_path = out_dir / "wav" / f"fine_{args.center:g}.wav"
        extra = ["## 与中心温度对照", ""]
        base = None
        if base_path.is_file():
            base = run_temp(args.center, base_path.stem.replace("coarse_", "fine_center_"), out_dir, ref_wav, ref_feat)
            for r in runs:
                same = r["sha256"] == base["sha256"]
                wr = {"wave_corr": 1.0, "wave_local_corr": 1.0, "wave_rmse": 0.0} if same else quickseed.waveform_compare(Path(base["wav"]), Path(r["wav"]))
                bm, rm = base["metrics"], r["metrics"]
                extra.append(f"- 温度 {r['temperature']}：与中心 {args.center} 字节相同={same}；Δ基频 {round((rm.get('f0_hz') or 0)-(bm.get('f0_hz') or 0),1)}Hz，Δ语速 {round((rm.get('rate') or 0)-(bm.get('rate') or 0),2)}，Δ停顿占比 {round((rm.get('pause_ratio') or 0)-(bm.get('pause_ratio') or 0),3)}，Δ多特征分 {round((rm.get('score') or 0)-(bm.get('score') or 0),1)}，波形相关 {wr.get('wave_corr')}，局部相关 {wr.get('wave_local_corr')}，RMSE {wr.get('wave_rmse')}。")
            runs = [base] + runs
        write_report(out_dir, f"temperature_微调偏移实测中心{args.center:g}", runs, extra)
        payload = {"stage": "fine", "center": args.center, "offsets": offsets, "created_at": time.time(),
                   "sample": sample_path.name, "text": SAMPLE_TEXT, "seed": DEFAULT_SEED,
                   "runs": runs}
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"json={json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())