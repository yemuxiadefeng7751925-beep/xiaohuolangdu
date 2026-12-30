#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""以恢复选定的 top_p=0.98 参数组为基准，做二阶段系统邻域与组合探测。

固定：serena、seed=1441136385、top_p=0.98、temperature=0.9、top_k=50、
repetition_penalty=1.05、code_predictor 默认、max_seconds=60。
不发送 ref_audio / speed；波形对比只在生成后进行。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_topp098_round2_20261230"
ANCHOR_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_baseline_refine_20261230\wav\topp_0.98.wav"
# 严格保留 0.98 全套参数口径；code_predictor 默认即不显式发送任何 code_predictor_* 参数。
BASE = {
    "seed": DEFAULT_SEED,
    "top_p": 0.98,
    "temperature": 0.9,
    "top_k": 50,
    "repetition_penalty": 1.05,
    "max_seconds": 60,
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def experiments() -> list[dict]:
    def e(name, group, desc, **ov):
        return {"name": name, "group": group, "desc": desc, "overrides": ov}

    return [
        # 0.98 默认点周围的细邻域单参数（避开旧轮已测的 0.8/0.85/0.95/1.0/1.1 等点）
        e("r2_t087", "temperature", "temperature=0.87", temperature=0.87),
        e("r2_t088", "temperature", "temperature=0.88", temperature=0.88),
        e("r2_t092", "temperature", "temperature=0.92", temperature=0.92),
        e("r2_t093", "temperature", "temperature=0.93", temperature=0.93),
        e("r2_tk25", "top_k", "top_k=25", top_k=25),
        e("r2_tk30", "top_k", "top_k=30", top_k=30),
        e("r2_tk35", "top_k", "top_k=35", top_k=35),
        e("r2_tk70", "top_k", "top_k=70", top_k=70),
        e("r2_rep103", "repetition_penalty", "repetition_penalty=1.03", repetition_penalty=1.03),
        e("r2_rep104", "repetition_penalty", "repetition_penalty=1.04", repetition_penalty=1.04),
        e("r2_rep106", "repetition_penalty", "repetition_penalty=1.06", repetition_penalty=1.06),
        e("r2_rep107", "repetition_penalty", "repetition_penalty=1.07", repetition_penalty=1.07),
        e("r2_cptopk25", "code_predictor", "code_predictor_top_k=25", code_predictor_top_k=25),
        e("r2_cptopk70", "code_predictor", "code_predictor_top_k=70", code_predictor_top_k=70),
        e("r2_cptop097", "code_predictor", "code_predictor_top_p=0.97", code_predictor_top_p=0.97),
        e("r2_cptop098", "code_predictor", "code_predictor_top_p=0.98", code_predictor_top_p=0.98),
        e("r2_cptemp085", "code_predictor", "code_predictor_temperature=0.85", code_predictor_temperature=0.85),
        e("r2_cptemp095", "code_predictor", "code_predictor_temperature=0.95", code_predictor_temperature=0.95),
        e("r2_cptemp105", "code_predictor", "code_predictor_temperature=1.05", code_predictor_temperature=1.05),
        # 基于前轮较接近项的未测两参数组合
        e("r2_cptemp10_rep108", "combo", "code_predictor_temperature=1.0 + repetition_penalty=1.08",
          code_predictor_temperature=1.0, repetition_penalty=1.08),
        e("r2_cptemp10_t11", "combo", "code_predictor_temperature=1.0 + temperature=1.1",
          code_predictor_temperature=1.0, temperature=1.1),
        e("r2_cpto095_rep108", "combo", "code_predictor_top_p=0.95 + repetition_penalty=1.08",
          code_predictor_top_p=0.95, repetition_penalty=1.08),
        e("r2_cpto095_t11", "combo", "code_predictor_top_p=0.95 + temperature=1.1",
          code_predictor_top_p=0.95, temperature=1.1),
        e("r2_cptemp10_cpto095", "combo", "code_predictor_temperature=1.0 + code_predictor_top_p=0.95",
          code_predictor_temperature=1.0, code_predictor_top_p=0.95),
        e("r2_cpdsfalse_rep108", "combo", "code_predictor_do_sample=false + repetition_penalty=1.08",
          code_predictor_do_sample=False, repetition_penalty=1.08),
        e("r2_rep108_t11", "combo", "repetition_penalty=1.08 + temperature=1.1",
          repetition_penalty=1.08, temperature=1.1),
        e("r2_cpto095_cptemp095", "combo", "code_predictor_top_p=0.95 + code_predictor_temperature=0.95",
          code_predictor_top_p=0.95, code_predictor_temperature=0.95),
        e("r2_cptemp095_rep106", "combo", "code_predictor_temperature=0.95 + repetition_penalty=1.06",
          code_predictor_temperature=0.95, repetition_penalty=1.06),
        e("r2_rep108_tk30", "combo", "repetition_penalty=1.08 + top_k=30",
          repetition_penalty=1.08, top_k=30),
    ]


def timbre_scaled(tcos) -> float:
    if tcos is None:
        return 0.0
    return round(100.0 * max(0.0, min(1.0, (float(tcos) - 0.2) / 0.8)), 1)


def composite_score(m: dict, w098: dict) -> float:
    """筛选用综合接近度：多特征分 55% + 对样板波形分 20% + 对 0.98 波形分 15% + 音色换算分 10%。"""
    return round(
        0.55 * float(m.get("score") or 0)
        + 0.20 * float(m.get("waveform_score") or 0)
        + 0.15 * float(w098.get("waveform_score") or 0)
        + 0.10 * timbre_scaled(m.get("timbre_cos")),
        1,
    )


def write_report(out_dir: Path, wav_dir: Path, sample_path: Path, anchor_wav: Path, anchor_sha: str,
                 anchor_m: dict, runs: list[dict], candidates: list[str]) -> None:
    lines = ["# top_p=0.98 二阶段系统邻域与组合探测报告", "",
             f"- 基准：`{anchor_wav}`（SHA256 `{anchor_sha}`，当前首选 `top_p=0.98`，SHA前8 `b2330c66`）。",
             f"- 15 秒样板：`{sample_path.name}`。",
             "- 固定参数口径：voice=serena、language=zh、seed=1441136385、top_p=0.98、temperature=0.9、top_k=50、repetition_penalty=1.05、code_predictor 默认、max_seconds=60。",
             "- 严格不发送 `ref_audio` / `speed`；模型只接收自身支持的生成参数，波形比较只在生成后进行。",
             f"- 固定测试文本（{len(SAMPLE_TEXT)} 字）：{SAMPLE_TEXT}",
             "- 所有样本保存 WAV；听感由用户最终试听确认，本报告只给真实测量与候选排序。", "",
             "## 一、0.98 基准实测（参照锚点）", "",
             f"- 时长 {anchor_m.get('duration_s')}s、语速 {anchor_m.get('rate')}、基频 {anchor_m.get('f0_hz')}Hz、停顿占比 {anchor_m.get('pause_ratio')}、质心 {anchor_m.get('centroid_hz')}Hz、滚降 {anchor_m.get('rolloff85_hz')}Hz、音色余弦 {anchor_m.get('timbre_cos')}、多特征分 {anchor_m.get('score')}、对样板波形分 {anchor_m.get('waveform_score')}/相关 {anchor_m.get('wave_corr')}。", "",
             "## 二、全部样本双波形与多特征实测", "",
             "| 名称 | 组 | 参数变化 | SHA前8 | 与0.98逐字节相同 | 时长(s) | 语速 | 基频Hz | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 | 多特征分 | 对样板波形分/相关 | 对0.98波形分/相关 | 对0.98局部相关/RMSE | 综合接近度 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r.get("metrics") or {}
        w98 = r.get("wave_vs_098") or {}
        lines.append(
            f"| {r['name']} | {r['group']} | {r['desc']} | {(r.get('sha256') or '')[:8]} | {r.get('same_as_anchor')} | "
            f"{m.get('duration_s', '—')} | {m.get('rate', '—')} | {m.get('f0_hz', '—')} | {m.get('pause_ratio', '—')} | "
            f"{m.get('centroid_hz', '—')} | {m.get('rolloff85_hz', '—')} | {m.get('timbre_cos', '—')} | {m.get('score', '—')} | "
            f"{m.get('waveform_score', '—')}/{m.get('wave_corr', '—')} | {w98.get('waveform_score', '—')}/{w98.get('wave_corr', '—')} | "
            f"{w98.get('wave_local_corr', '—')}/{w98.get('wave_rmse', '—')} | {r.get('composite_score', '—')} |"
        )
    lines += ["", "## 三、按综合接近度排序（前 10）", "",
              "综合接近度 = 0.55×多特征分 + 0.20×对样板波形分 + 0.15×对0.98波形分 + 0.10×音色余弦换算分（仅用于初筛，不代替听感）。", "",
              "| 排名 | 名称 | 综合接近度 | 多特征分 | 对样板波形分/相关 | 对0.98波形分/相关 | 基频Hz | 语速 | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    good = [r for r in runs if not r.get("error") and (r.get("metrics") or {})]
    good.sort(key=lambda r: float(r.get("composite_score") or -1), reverse=True)
    for i, r in enumerate(good[:10], 1):
        m = r["metrics"]
        w98 = r.get("wave_vs_098") or {}
        lines.append(
            f"| {i} | {r['name']} | {r.get('composite_score')} | {m.get('score')} | {m.get('waveform_score')}/{m.get('wave_corr')} | "
            f"{w98.get('waveform_score')}/{w98.get('wave_corr')} | {m.get('f0_hz')} | {m.get('rate')} | {m.get('pause_ratio')} | "
            f"{m.get('centroid_hz')} | {m.get('rolloff85_hz')} | {m.get('timbre_cos')} |"
        )
    lines += ["", "## 四、入围试听候选（已去重、排除与0.98逐字节相同项）", ""]
    for name in candidates:
        r = next((x for x in runs if x["name"] == name), None)
        if not r:
            continue
        m = r.get("metrics") or {}
        w98 = r.get("wave_vs_098") or {}
        lines.append(
            f"- `{name}`（{r['desc']}）：综合接近度 {r.get('composite_score')}，多特征分 {m.get('score')}，"
            f"对样板波形 {m.get('waveform_score')}/{m.get('wave_corr')}，对0.98波形 {w98.get('waveform_score')}/{w98.get('wave_corr')}，"
            f"基频 {m.get('f0_hz')}Hz、语速 {m.get('rate')}、停顿 {m.get('pause_ratio')}、质心 {m.get('centroid_hz')}Hz、滚降 {m.get('rolloff85_hz')}Hz、音色余弦 {m.get('timbre_cos')}，SHA {(r.get('sha256') or '')[:8]}。"
        )
    lines += ["", "## 五、边界说明", "",
              "- 所有样本仍为预置 `serena` 女声；本轮只调整支持的采样/韵律参数，不能改变说话人声纹本色。",
              "- 波形只做生成后对比，不作为模型输入；相关系数接近 0 时，波形分只能作辅助参考。",
              "- 听感由用户最终确认；不把机器高分项直接当成听感最佳。",
              "- 未启动 200 个十批，未动 6 章成品，未启动 35B，未跑 9B 投机测试。", "",
              f"- 数据：`{out_dir / 'topp098_round2_probe.json'}`", f"- WAV：`{wav_dir}`"]
    (out_dir / "top_p098二阶段探测报告.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="逗号分隔的子集名称；空=全部")
    ap.add_argument("--candidates", type=int, default=6)
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    jp = out_dir / "topp098_round2_probe.json"

    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    anchor_wav = (root / ANCHOR_REL).resolve()
    anchor_sha = sha256(anchor_wav)
    anchor_feat = quickseed.analyze_wav(anchor_wav, SAMPLE_TEXT)
    anchor_sim = quickseed.similarity(ref_feat, anchor_feat)
    anchor_wave_ref = quickseed.waveform_compare(ref_wav, anchor_wav)
    anchor_m = extract_metrics(anchor_feat, anchor_sim, anchor_wave_ref)

    exps = experiments()
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        exps = [e for e in exps if e["name"] in wanted]
        if not exps:
            raise SystemExit("--only 未命中任何实验")

    prev = {}
    if jp.is_file():
        try:
            prev = {r["name"]: r for r in json.loads(jp.read_text(encoding="utf-8")).get("runs", [])}
        except Exception:
            prev = {}

    runs = []
    for i, e in enumerate(exps, 1):
        wav = wav_dir / f"{e['name']}.wav"
        params = {**BASE, **e["overrides"]}
        print(f"[{i}/{len(exps)}] {e['name']} · {e['desc']}", flush=True)
        try:
            if not (wav.is_file() and wav.stat().st_size > 1000):
                _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, params, wav)
            else:
                elapsed = None
            feat = quickseed.analyze_wav(wav, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            w_ref = quickseed.waveform_compare(ref_wav, wav)
            m = extract_metrics(feat, sim, w_ref)
            h = sha256(wav)
            if h == anchor_sha:
                w_098 = {"waveform_score": 100.0, "wave_corr": 1.0, "wave_local_corr": 1.0,
                         "wave_rmse": 0.0, "wave_scale_applied": False, "wave_lag_ms": 0.0,
                         "wave_identical": True}
            else:
                w_098 = quickseed.waveform_compare(anchor_wav, wav)
            comp = composite_score(m, w_098)
            r = {"name": e["name"], "group": e["group"], "desc": e["desc"], "overrides": e["overrides"],
                 "params": params, "wav": str(wav), "sha256": h, "same_as_anchor": h == anchor_sha,
                 "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                 "metrics": m, "wave_vs_098": w_098, "composite_score": comp,
                 "timbre_cos_scaled": timbre_scaled(m.get("timbre_cos")), "error": ""}
            print(f"    ok sha={h[:8]} same098={r['same_as_anchor']} f0={m.get('f0_hz')} rate={m.get('rate')} "
                  f"pause={m.get('pause_ratio')} cent={m.get('centroid_hz')} roll={m.get('rolloff85_hz')} "
                  f"tcos={m.get('timbre_cos')} score={m.get('score')} wave_ref={m.get('waveform_score')} "
                  f"wave098={w_098.get('waveform_score')} corr098={w_098.get('wave_corr')} comp={comp}", flush=True)
        except Exception as ex:
            r = {"name": e["name"], "group": e["group"], "desc": e["desc"], "overrides": e["overrides"],
                 "params": params, "wav": str(wav), "sha256": "", "same_as_anchor": False,
                 "elapsed_s": None, "metrics": {}, "wave_vs_098": {}, "composite_score": None,
                 "timbre_cos_scaled": None, "error": f"{type(ex).__name__}: {ex}"}
            print(f"    FAIL {r['error']}", flush=True)
        runs.append(r)
        prev[r["name"]] = r
        # 每项后落盘，支持断点续跑
        order = [x["name"] for x in experiments()]
        all_runs = sorted(prev.values(), key=lambda x: order.index(x["name"]) if x["name"] in order else 999)
        payload = {"created_at": time.time(), "anchor": {"wav": str(anchor_wav), "sha256": anchor_sha, "metrics": anchor_m},
                   "fixed": BASE, "sample": sample_path.name, "text": SAMPLE_TEXT, "runs": all_runs,
                   "composite_formula": "0.55*score + 0.20*wave_sample + 0.15*wave_098 + 0.10*timbre_scaled"}
        jp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 候选：排除失败、含错、与 0.98 逐字节相同；按综合分降序并去重 SHA
    good = [r for r in runs if not r.get("error") and (r.get("metrics") or {}) and not r.get("same_as_anchor")]
    good.sort(key=lambda r: float(r.get("composite_score") or -1), reverse=True)
    candidates, seen = [], set()
    for r in good:
        if r["sha256"] in seen:
            continue
        seen.add(r["sha256"])
        candidates.append(r["name"])
        if len(candidates) >= args.candidates:
            break
    payload["candidates"] = candidates
    jp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 报告使用全量已跑实验（若用 --only，仍保留同轮已有结果）
    order = [x["name"] for x in experiments()]
    all_runs = sorted(prev.values(), key=lambda x: order.index(x["name"]) if x["name"] in order else 999)
    write_report(out_dir, wav_dir, sample_path, anchor_wav, anchor_sha, anchor_m, all_runs, candidates)
    print(f"report={out_dir / 'top_p098二阶段探测报告.md'}", flush=True)
    print(f"candidates={candidates}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())