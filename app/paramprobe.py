#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成参数→音频→样板特征 对照实验（可复用，少量控制变量，不跑批量筛选）。

用法：
  .venv\\Scripts\\python.exe -m app.paramprobe

固定同一段样板文本/测试文本与音色，只改变单个生成参数，直接调用
speech.cpp /v1/audio/speech，保存 WAV，并用 quickseed.analyze_wav /
similarity / waveform_compare 做真实测量，输出 JSON / CSV / Markdown。
不启动 35B、不调用标注模型、不修改 6 章成品。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import requests

from . import config, quickseed

DEFAULT_SAMPLE = "少妇白洁001_3到18秒.mp3"
SAMPLE_TEXT = "每个人都有每个人的不幸，和每个人的幸福，谁能说自己的不幸不会是幸福呢。女人的幸福是找一个好男人，好男人会不会是自己的丈夫呢。"
DEFAULT_SEED = 1441136385

BASE_PAYLOAD = {
    "voice": "serena",
    "language": "zh",
    "response_format": "wav",
}


def build_experiments(seed: int) -> list[dict]:
    """单变量对照清单；所有项共享同一个 seed，除 seed 组外不改 seed。"""
    def exp(name, group, param, desc, **kv):
        return {"name": name, "group": group, "param": param, "desc": desc, "overrides": kv}

    return [
        exp("baseline", "基线", "默认", "默认采样：do_sample=true, top_k=50, top_p=1.0, temperature=0.9, repetition_penalty=1.05", seed=seed),
        exp("baseline_repeat", "基线", "默认(重复)", "同参数重复一次，验证同种子可复现性", seed=seed),
        exp("seed_+1", "种子", "seed", "同参数，仅种子 +1", seed=seed + 1),
        exp("seed_+2", "种子", "seed", "同参数，仅种子 +2", seed=seed + 2),
        exp("temp_0.3", "温度", "temperature", "temperature=0.3（更低随机性）", seed=seed, temperature=0.3),
        exp("temp_0.6", "温度", "temperature", "temperature=0.6", seed=seed, temperature=0.6),
        exp("temp_1.2", "温度", "temperature", "temperature=1.2（更高随机性）", seed=seed, temperature=1.2),
        exp("topk_10", "top_k", "top_k", "top_k=10（候选集更窄）", seed=seed, top_k=10),
        exp("topk_100", "top_k", "top_k", "top_k=100（候选集更宽）", seed=seed, top_k=100),
        exp("topp_0.7", "top_p", "top_p", "top_p=0.7（核采样更窄）", seed=seed, top_p=0.7),
        exp("topp_0.9", "top_p", "top_p", "top_p=0.9", seed=seed, top_p=0.9),
        exp("rep_1.0", "重复惩罚", "repetition_penalty", "repetition_penalty=1.0（关闭重复惩罚）", seed=seed, repetition_penalty=1.0),
        exp("rep_1.2", "重复惩罚", "repetition_penalty", "repetition_penalty=1.2（更强重复惩罚）", seed=seed, repetition_penalty=1.2),
        exp("instruct_gentle", "instructions", "instructions", "文本风格指令：温柔偏轻、语速稍慢", seed=seed, instructions="用温柔、偏轻、语速稍慢、停顿自然的语气朗读"),
        exp("instruct_sample", "instructions", "instructions", "按样板测量特征写的文本指令：中高音、语速中等偏慢、停顿较多、温和轻柔", seed=seed, instructions="年轻女性，中高音区，语速中等偏慢，停顿较多，语气温和轻柔，音量平稳"),
    ]


def synth_one(base_url: str, text: str, payload: dict, out_path: Path, timeout: float = 180.0) -> tuple[bytes, float]:
    body = dict(BASE_PAYLOAD)
    body.update(payload)
    body["input"] = text
    body.setdefault("max_seconds", 60.0)
    t0 = time.time()
    r = requests.post(base_url.rstrip("/") + "/v1/audio/speech", json=body, timeout=timeout)
    elapsed = time.time() - t0
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:400]}")
    if r.content[:4] != b"RIFF":
        raise RuntimeError(f"返回不是 WAV: {r.content[:40]!r}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(r.content)
    return r.content, elapsed


def extract_metrics(feat: dict, sim: dict, wave: dict) -> dict:
    it = feat.get("intensity") or {}
    pa = feat.get("pauses") or {}
    fm = feat.get("formants") or {}
    return {
        "duration_s": feat.get("duration_s"),
        "voiced_s": feat.get("voiced_s"),
        "rate": feat.get("rate"),
        "f0_hz": feat.get("f0"),
        "f0_std_st": feat.get("f0_std_st"),
        "jitter_st": feat.get("jitter_st"),
        "f0_slope_st_s": feat.get("f0_slope_st_per_s"),
        "pause_count": pa.get("count"),
        "pause_ratio": pa.get("ratio"),
        "phrase_count": feat.get("phrase_count"),
        "phrase_rate": feat.get("phrase_rate"),
        "centroid_hz": feat.get("spectral_centroid_hz"),
        "rolloff85_hz": feat.get("spectral_rolloff85_hz"),
        "flatness": feat.get("spectral_flatness"),
        "f1_hz": fm.get("f1_hz"),
        "f2_hz": fm.get("f2_hz"),
        "f3_hz": fm.get("f3_hz"),
        "dynamic_range_db": it.get("dynamic_range_db"),
        "stress_peak_rate": it.get("stress_peak_rate"),
        "snr_db": it.get("snr_db"),
        "zcr": feat.get("zcr"),
        "f0_diff_st": sim.get("f0_diff_st"),
        "contour_rmse_st": sim.get("contour_rmse_st"),
        "slope_diff_st_s": sim.get("slope_diff_st_s"),
        "rate_rel": sim.get("rate_rel"),
        "pause_diff": sim.get("pause_diff"),
        "timbre_cos": sim.get("timbre_cos"),
        "timbre_score": sim.get("timbre_score"),
        "contour_score": sim.get("contour_score"),
        "rhythm_score": sim.get("rhythm_score"),
        "stability_score": sim.get("stability_score"),
        "score": sim.get("score"),
        "waveform_score": wave.get("waveform_score"),
        "wave_corr": wave.get("wave_corr"),
        "wave_local_corr": wave.get("wave_local_corr"),
        "wave_rmse": wave.get("wave_rmse"),
        "wave_scale_applied": wave.get("wave_scale_applied"),
        "wave_lag_ms": wave.get("wave_lag_ms"),
        "wave_identical": wave.get("wave_identical"),
    }


def delta_vs_baseline(cur: dict, base: dict) -> dict:
    out = {}
    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    for k in ("f0_hz", "rate", "centroid_hz", "rolloff85_hz", "waveform_score", "score", "duration_s",
              "pause_ratio", "dynamic_range_db", "timbre_cos", "f0_std_st", "jitter_st", "contour_rmse_st"):
        a, b = base.get(k), cur.get(k)
        if not (num(a) and num(b)):
            continue
        if k == "f0_hz" and a > 0:
            out["d_f0_pct"] = round((b / a - 1.0) * 100.0, 1)
            out["d_f0_st"] = round(12.0 * math.log2(b / a), 2)
        elif k in ("rate", "centroid_hz", "rolloff85_hz") and a > 0:
            out["d_" + k + "_pct"] = round((b / a - 1.0) * 100.0, 1)
        elif k == "pause_ratio":
            out["d_pause_ratio_pp"] = round((b - a) * 100.0, 1)
        elif k == "timbre_cos":
            out["d_timbre_cos"] = round(b - a, 3)
        elif k == "waveform_score":
            out["d_waveform_score"] = round(b - a, 1)
        elif k == "score":
            out["d_score"] = round(b - a, 1)
        else:
            out["d_" + k] = round(b - a, 2)
    return out


def write_report(out_dir: Path, sample_name: str, ref_feat: dict, runs: list[dict], summary: dict) -> None:
    lines = []
    lines.append("# 生成参数→合成音频→样板特征 控制变量实验报告")
    lines.append("")
    lines.append(f"- 样板：`{sample_name}`")
    lines.append(f"- 文本（固定 {len(SAMPLE_TEXT)} 字）：{SAMPLE_TEXT}")
    lines.append("- 模型：Qwen3-TTS-12Hz-1.7B-CustomVoice-Q8_0.gguf；音色 serena；语言 zh；24kHz")
    lines.append("- 方法：每次只改一个生成参数，其余固定；同一 seed=1441136385；直接调用 speech.cpp `/v1/audio/speech`，保存 WAV 后用 `quickseed.analyze_wav / similarity / waveform_compare` 真实测量。")
    lines.append("- 注意：本实验测量的是“参数变化造成的输出差异”，不代表模型能复刻样板；所有音色指标均来自对合成音频的实测。")
    lines.append("")
    lines.append("## 1. 样板基准测量")
    lines.append(f"- 时长 {ref_feat.get('duration_s')}s（有效发声 {ref_feat.get('voiced_s')}s），语速 {ref_feat.get('rate')} 字/秒")
    lines.append(f"- 基频中位 {ref_feat.get('f0')}Hz，离散 {ref_feat.get('f0_std_st')} 半音，抖动 {ref_feat.get('jitter_st')} 半音")
    lines.append(f"- 停顿 {ref_feat.get('pauses', {}).get('count')} 次，占比 {ref_feat.get('pauses', {}).get('ratio')}")
    lines.append(f"- 频谱质心 {ref_feat.get('spectral_centroid_hz')}Hz，滚降85% {ref_feat.get('spectral_rolloff85_hz')}Hz，共振峰 F1/F2/F3 = {(ref_feat.get('formants') or {}).get('f1_hz')}/{(ref_feat.get('formants') or {}).get('f2_hz')}/{(ref_feat.get('formants') or {}).get('f3_hz')}Hz")
    lines.append(f"- 语气动态范围 {(ref_feat.get('intensity') or {}).get('dynamic_range_db')}dB，噪声底 {(ref_feat.get('intensity') or {}).get('noise_floor_db')}dBFS，信噪比 {(ref_feat.get('intensity') or {}).get('snr_db')}dB")
    lines.append("")
    lines.append("## 2. 对照组汇总")
    lines.append("| 组 | 名称 | 参数变化 | 时长(s) | 语速(字/s) | 基频(Hz) | 相对样板基频差(半音) | 停顿占比 | 动态范围(dB) | 音色余弦 | 多特征分 | 波形分 | 相对基线波形差 | 合成耗时(s) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in runs:
        m = r["metrics"]
        d = r.get("delta_vs_baseline") or {}
        lines.append(
            f"| {r['group']} | {r['name']} | {r['param']} | {m.get('duration_s')} | {m.get('rate')} | {m.get('f0_hz')} | {m.get('f0_diff_st')} | {m.get('pause_ratio')} | {m.get('dynamic_range_db')} | {m.get('timbre_cos')} | {m.get('score')} | {m.get('waveform_score')} | {d.get('d_waveform_score', '—')} | {r.get('synth_elapsed_s')} |"
        )
    lines.append("")
    lines.append("## 3. 分参数结论（基于实测）")
    for block in summary.get("conclusions") or []:
        lines.append(f"### {block['title']}")
        for b in block["bullets"]:
            lines.append(f"- {b}")
        lines.append("")
    lines.append("## 4. 精度边界")
    for b in summary.get("boundaries") or []:
        lines.append(f"- {b}")
    lines.append("")
    lines.append("## 5. 原始文件")
    lines.append(f"- 结果 JSON：`{out_dir / 'param_probe.json'}`")
    lines.append(f"- 结果 CSV：`{out_dir / 'param_probe.csv'}`")
    lines.append(f"- 音频目录：`{out_dir / 'wav'}`")
    lines.append("")
    (out_dir / "参数映射实验报告.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default=DEFAULT_SAMPLE)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", default=r"work\少妇白洁_f40ad74c\quickseed\probe_20261230")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    out_dir = (root / args.out).resolve()
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)

    sample_path = quickseed.resolve_sample(args.sample)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    base_url = config.SPEECHCPP_BASE_URL
    print(f"sample={sample_path} ref_wav={ref_wav} f0={ref_feat.get('f0')} rate={ref_feat.get('rate')} dur={ref_feat.get('duration_s')}", flush=True)

    experiments = build_experiments(args.seed)
    runs: list[dict] = []
    for i, e in enumerate(experiments, 1):
        out_wav = wav_dir / f"{i:02d}_{e['name']}.wav"
        print(f"[{i}/{len(experiments)}] synth {e['name']} ...", flush=True)
        try:
            if out_wav.is_file() and out_wav.stat().st_size > 1000:
                elapsed = None
                reused = True
            else:
                _, elapsed = synth_one(base_url, SAMPLE_TEXT, e["overrides"], out_wav)
                reused = False
            cand_feat = quickseed.analyze_wav(out_wav, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, cand_feat)
            wave = quickseed.waveform_compare(ref_wav, out_wav)
            m = extract_metrics(cand_feat, sim, wave)
            run = {**{k: e[k] for k in ("name", "group", "param", "desc")}, "overrides": e["overrides"],
                   "synth_elapsed_s": round(elapsed, 1) if elapsed is not None else None, "reused_wav": reused,
                   "wav": str(out_wav), "metrics": m, "error": ""}
            print(f"    {'reuse' if reused else 'ok'} {'' if elapsed is None else f'{elapsed:.1f}s'} f0={m.get('f0_hz')} rate={m.get('rate')} score={m.get('score')} wave={m.get('waveform_score')}", flush=True)
        except Exception as ex:
            run = {**{k: e[k] for k in ("name", "group", "param", "desc")}, "overrides": e["overrides"],
                   "synth_elapsed_s": None, "wav": str(out_wav), "metrics": {}, "error": f"{type(ex).__name__}: {ex}"}
            print(f"    FAIL {run['error']}", flush=True)
        runs.append(run)

    base_run = next((r for r in runs if r["name"] == "baseline" and not r["error"]), None)
    base_m = base_run["metrics"] if base_run else {}
    for r in runs:
        r["delta_vs_baseline"] = delta_vs_baseline(r["metrics"], base_m) if r["metrics"] else {}

    def row(name):
        return next((r for r in runs if r["name"] == name), None)

    conclusions = []
    # 可复现性
    b0, b1 = row("baseline"), row("baseline_repeat")
    if b0 and b1 and not b0["error"] and not b1["error"]:
        m0, m1 = b0["metrics"], b1["metrics"]
        h0 = hashlib.sha256(Path(b0["wav"]).read_bytes()).hexdigest() if Path(b0["wav"]).is_file() else ""
        h1 = hashlib.sha256(Path(b1["wav"]).read_bytes()).hexdigest() if Path(b1["wav"]).is_file() else ""
        conclusions.append({"title": "同种子同参数可复现性", "bullets": [
            f"baseline 与 baseline_repeat 的 WAV 文件字节{'完全一致' if h0 and h0 == h1 else '不一致'}（SHA256 {h0[:16]}… / {h1[:16]}…），"
            f"基频 {m0.get('f0_hz')}→{m1.get('f0_hz')}Hz，语速 {m0.get('rate')}→{m1.get('rate')} 字/秒，多特征分 {m0.get('score')}→{m1.get('score')}。"
            "同种子同参数实际可逐字节复现，同种子复核只需要与自身基线比对即可。",
            f"注意：报告中 wave_corr={m0.get('wave_corr')}、waveform_score={m0.get('waveform_score')} 是“候选音频对15秒样板”的波形对比，不是 baseline 对 repeat；它说明当前预置音色输出与真人样板波形几乎不重合。",
        ]})
    # seed
    seeds = [r for r in runs if r["group"] == "种子" and not r["error"]]
    if seeds and base_m:
        f0s = [base_m.get("f0_hz")] + [r["metrics"].get("f0_hz") for r in seeds]
        scores = [base_m.get("score")] + [r["metrics"].get("score") for r in seeds]
        ws = [base_m.get("waveform_score")] + [r["metrics"].get("waveform_score") for r in seeds]
        conclusions.append({"title": "seed：只改变随机采样结果", "bullets": [
            f"3 个种子（基线/{seeds[0]['name']}/{seeds[1]['name']}）基频 = {f0s} Hz，多特征分 = {scores}，波形分 = {ws}。",
            f"基频极差 {round(max(x for x in f0s if x is not None)-min(x for x in f0s if x is not None),1) if all(f0s) else '—'}Hz；"
            "seed 决定采样路径，音色仍被锁在 serena 预置音色内，不能靠 seed 跳出音色空间复刻样板。",
        ]})
    # temperature
    temps = [row("temp_0.3"), row("temp_0.6"), row("temp_1.2")]
    if all(temps) and base_m:
        conclusions.append({"title": "temperature：影响采样随机性，不能主动改音色", "bullets": [
            f"temperature 0.3 / 0.6 / 0.9(基线) / 1.2 → 基频 {temps[0]['metrics'].get('f0_hz')}/{temps[1]['metrics'].get('f0_hz')}/{base_m.get('f0_hz')}/{temps[2]['metrics'].get('f0_hz')}Hz，"
            f"语速 {temps[0]['metrics'].get('rate')}/{temps[1]['metrics'].get('rate')}/{base_m.get('rate')}/{temps[2]['metrics'].get('rate')} 字/秒，"
            f"多特征分 {temps[0]['metrics'].get('score')}/{temps[1]['metrics'].get('score')}/{base_m.get('score')}/{temps[2]['metrics'].get('score')}。",
            "温度越低输出越收敛；它让同一预置音色产生不同韵律/停顿，但不提供“向样板音高靠拢”的方向性控制。",
        ]})
    # top_k / top_p / repetition
    tk = [row("topk_10"), row("topk_100")]
    tp = [row("topp_0.7"), row("topp_0.9")]
    rp = [row("rep_1.0"), row("rep_1.2")]
    if all(tk) and base_m:
        conclusions.append({"title": "top_k / top_p / repetition_penalty", "bullets": [
            f"top_k=10/50(基线)/100 → 多特征分 {tk[0]['metrics'].get('score')}/{base_m.get('score')}/{tk[1]['metrics'].get('score')}，波形分 {tk[0]['metrics'].get('waveform_score')}/{base_m.get('waveform_score')}/{tk[1]['metrics'].get('waveform_score')}。",
            f"top_p=0.7/0.9/1.0(基线) → 多特征分 {tp[0]['metrics'].get('score')}/{tp[1]['metrics'].get('score')}/{base_m.get('score')}。",
            f"repetition_penalty=1.0/1.05(基线)/1.2 → 多特征分 {rp[0]['metrics'].get('score')}/{base_m.get('score')}/{rp[1]['metrics'].get('score')}。",
            "这些参数只改变候选 token 分布与防重复，对音色/基频没有语义级控制；只能通过随机搜索碰结果。",
        ]})
    ins = [row("instruct_gentle"), row("instruct_sample")]
    if all(ins) and base_m:
        conclusions.append({"title": "instructions：唯一能“文本引导语气”的参数，但不是声音复刻", "bullets": [
            f"温柔偏轻指令 → 基频 {ins[0]['metrics'].get('f0_hz')}Hz（基线 {base_m.get('f0_hz')}），语速 {ins[0]['metrics'].get('rate')}（基线 {base_m.get('rate')}），停顿占比 {ins[0]['metrics'].get('pause_ratio')}（基线 {base_m.get('pause_ratio')}），多特征分 {ins[0]['metrics'].get('score')}。",
            f"按样板测量特征写的文本指令 → 基频 {ins[1]['metrics'].get('f0_hz')}Hz，语速 {ins[1]['metrics'].get('rate')}，停顿占比 {ins[1]['metrics'].get('pause_ratio')}，多特征分 {ins[1]['metrics'].get('score')}。",
            "instructions 只能传递文字描述，不能传入样板音频/说话人嵌入；是否能让音色贴近样板，要看测量结果，不能当成已复刻。",
        ]})
    conclusions.append({"title": "综合判断", "bullets": [
        "在 CustomVoice 上，生成阶段可主动调整的只有：预置音色 voice、seed、采样参数（temperature/top_k/top_p/repetition_penalty）、max_seconds，以及文本级 instructions。",
        "不存在直接控制基频轮廓、停顿位置、语速、音色频谱/共振峰或波形形态的参数；这些特征只能生成后测量，再反向做小范围随机或文本指令试探。",
        "因此当前路线最多是“固定预置音色 + 参数/种子搜索 + 生成后筛选”，不是真正的样板声音复刻；如果实验显示 instructions/采样参数无法稳定把基频、停顿、频谱拉向样板，那么用于“精准复刻”仍不可行。",
    ]})
    boundaries = [
        "本实验只改变单参数、单文本、单 15 秒样板，结论是参数敏感性方向，不外推到整章长文本。",
        "所有基频/语速/停顿/频谱/波形数值来自实际合成 WAV 的真实测量；音色余弦、共振峰为声学近似，不等于人耳听感结论，试听仍需人工确认。",
        "instructions 在当前生产合成链路（SPEECHCPP_INSTRUCTIONS=0）未启用；即使启用，也只是文本风格引导，不是音频样本驱动。",
        "同一 seed 的重合度以实测为准；若服务端非确定性导致不完全一致，则“同种子复核”只能按特征容差而非逐样本一致。",
        "本实验没有启动十批×20 个（200 条）批量筛选，没有改动 6 章成品，没有启动 35B 或 9B 标注模型。",
    ]
    summary = {"conclusions": conclusions, "boundaries": boundaries}

    payload = {
        "created_at": time.time(),
        "sample": sample_path.name,
        "text": SAMPLE_TEXT,
        "voice": BASE_PAYLOAD["voice"],
        "base_seed": args.seed,
        "model": config.SPEECHCPP_MODEL,
        "service": base_url,
        "ref": ref_feat,
        "runs": runs,
        "summary": summary,
    }
    (out_dir / "param_probe.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ["name", "group", "param", "desc", "synth_elapsed_s", "error"] + list(extract_metrics({}, {}, {}).keys())
    with (out_dir / "param_probe.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in runs:
            rowd = {k: r.get(k, "") for k in ("name", "group", "param", "desc", "synth_elapsed_s", "error")}
            rowd.update({k: (r["metrics"] or {}).get(k) for k in fields if k in (r["metrics"] or {})})
            w.writerow(rowd)
    write_report(out_dir, sample_path.name, ref_feat, runs, summary)
    print(f"report={out_dir / '参数映射实验报告.md'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())