#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""temperature 微调粒度实测（固定 seed/文本/音色，只改 temperature）。

用法：
  .venv\\Scripts\\python.exe -m app.tempprobe
输出：
  work/少妇白洁_f40ad74c/quickseed/probe_temp_20261230/
    temperature_粒度实测报告.md  temperature_probe.json  wav/
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

TEMPS = [0.599, 0.600, 0.6001, 0.601, 0.610, 0.650, 0.700, 0.900]
OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_temp_20261230"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    runs = []
    for i, temp in enumerate(TEMPS, 1):
        name = f"temp_{temp:g}".replace(".", "_")
        wav_path = wav_dir / f"{i:02d}_{name}.wav"
        print(f"[{i}/{len(TEMPS)}] temperature={temp!r} ...", flush=True)
        if wav_path.is_file() and wav_path.stat().st_size > 1000:
            elapsed = None
        else:
            _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT,
                                   {"seed": DEFAULT_SEED, "temperature": temp}, wav_path)
        feat = quickseed.analyze_wav(wav_path, SAMPLE_TEXT)
        sim = quickseed.similarity(ref_feat, feat)
        wave = quickseed.waveform_compare(ref_wav, wav_path)
        m = extract_metrics(feat, sim, wave)
        runs.append({"temperature": temp, "wav": str(wav_path), "sha256": sha256(wav_path),
                     "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                     "metrics": m})
        print(f"    sha={runs[-1]['sha256'][:12]} f0={m.get('f0_hz')} rate={m.get('rate')} "
              f"pause={m.get('pause_ratio')} dur={m.get('duration_s')} score={m.get('score')}", flush=True)

    by_temp = {r["temperature"]: r for r in runs}
    base = by_temp[0.600]
    base_wav = Path(base["wav"])
    for r in runs:
        wav = Path(r["wav"])
        if r["sha256"] == base["sha256"]:
            cmpres = {"identical_bytes": True, "wave_corr": 1.0, "wave_local_corr": 1.0, "wave_rmse": 0.0}
        else:
            w = quickseed.waveform_compare(base_wav, wav)
            cmpres = {"identical_bytes": False, "wave_corr": w.get("wave_corr"),
                      "wave_local_corr": w.get("wave_local_corr"), "wave_rmse": w.get("wave_rmse")}
        r["vs_0_600"] = cmpres
        bm, rm = base["metrics"], r["metrics"]
        r["vs_0_600"].update({
            "d_f0_hz": round((rm.get("f0_hz") or 0) - (bm.get("f0_hz") or 0), 1),
            "d_rate": round((rm.get("rate") or 0) - (bm.get("rate") or 0), 2),
            "d_duration_s": round((rm.get("duration_s") or 0) - (bm.get("duration_s") or 0), 2),
            "d_pause_ratio": round((rm.get("pause_ratio") or 0) - (bm.get("pause_ratio") or 0), 3),
            "d_score": round((rm.get("score") or 0) - (bm.get("score") or 0), 1),
        })

    lines = ["# temperature 微调粒度实测报告", "",
             f"- 样板：`{sample_path.name}`；固定文本 {len(SAMPLE_TEXT)} 字；模型 `{config.SPEECHCPP_MODEL}`；音色 serena；seed `{DEFAULT_SEED}`，只改 temperature。",
             "- 接口：`http://127.0.0.1:9967/v1/audio/speech`，speech.cpp 0.20.1。`temperature` 在模型 schema 中为 float、只规定 >0、默认 0.9，未公布最小步进。",
             "- 说明：WAV 哈希不同只证明二进制输出发生变化；波形/特征差异是实测数值；是否入耳可感知仍需人工试听，不自动下听感结论。", ""]
    lines += ["| temperature | WAV SHA256 前12位 | 与0.600字节相同 | 时长(s) | 语速(字/s) | 基频(Hz) | 停顿占比 | 多特征分 | 波形分 | vs0.600 波形相关 | vs0.600 局部相关 | vs0.600 逐点RMSE |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m, v = r["metrics"], r["vs_0_600"]
        lines.append(f"| {r['temperature']} | {r['sha256'][:12]} | {v['identical_bytes']} | {m.get('duration_s')} | {m.get('rate')} | {m.get('f0_hz')} | {m.get('pause_ratio')} | {m.get('score')} | {m.get('waveform_score')} | {v.get('wave_corr')} | {v.get('wave_local_corr')} | {v.get('wave_rmse')} |")
    lines += ["", "## 分档结论", ""]
    def rep(key, label):
        r = by_temp[key]
        v = r["vs_0_600"]
        lines.append(f"- **{label}**（{key}）：与 0.600 字节相同={v['identical_bytes']}；Δ基频 {v['d_f0_hz']}Hz，Δ语速 {v['d_rate']} 字/秒，Δ时长 {v['d_duration_s']}s，Δ停顿占比 {v['d_pause_ratio']}，Δ多特征分 {v['d_score']}，vs0.600 波形相关 {v.get('wave_corr')}。")
    rep(0.599, "0.001 向下")
    rep(0.601, "0.001 向上")
    rep(0.6001, "0.0001 额外探针")
    rep(0.610, "0.01 步进")
    rep(0.650, "0.05 中间")
    rep(0.700, "0.1 步进")
    rep(0.900, "默认 0.9")
    lines += ["", "## 精度边界与建议", "",
              "- `temperature` 能被接口接收为小数（0.6001、0.601、0.610 均返回 200 且实际参与采样），但接口不保证 0.001 步进一定产生不同的 WAV，更不保证产生可感知的音色/语气变化。",
              "- 同 seed 下，temperature 的微小变化是否改变输出取决于 softmax 概率是否跨过采样阈值；未产生变化的邻近点会得到逐字节相同的 WAV。",
              "- 有效筛选粒度应依据上表实测的“开始出现稳定差异”的档位选取：先看 0.01 步进是否已经明显改变特征，再看 0.001 是否有效；不要宣称支持 0.001 精度控制。",
              "- 试听结论需人工听 `wav/` 下对应文件确认，本报告不把数值差异等同于听感差异。"]
    (out_dir / "temperature_粒度实测报告.md").write_text("\n".join(lines), encoding="utf-8")
    payload = {"created_at": time.time(), "sample": sample_path.name, "text": SAMPLE_TEXT,
               "seed": DEFAULT_SEED, "voice": "serena", "model": config.SPEECHCPP_MODEL,
               "ref_metrics": extract_metrics(ref_feat, {}, {}), "runs": runs}
    (out_dir / "temperature_probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report={out_dir / 'temperature_粒度实测报告.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())