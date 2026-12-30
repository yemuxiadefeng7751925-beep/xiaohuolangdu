#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""完整生成参数探测矩阵：单变量 → 两参数交互 → 有效组合验证。

固定：同一段 62 字文本、voice=serena、seed=1441136385、模型 Qwen3-TTS-1.7B-CustomVoice-Q8_0、24kHz。
直接调用 speech.cpp /v1/audio/speech，真实保存 WAV 并测量。
不跑 200 个批量、不启动 35B、不调用 9B、不改 6 章成品。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, DEFAULT_SEED, SAMPLE_TEXT, extract_metrics, synth_one

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_matrix_20261230"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def single_experiments(seed: int) -> list[dict]:
    S = seed
    def e(name, group, desc, **ov):
        return {"name": name, "group": group, "desc": desc, "overrides": {"seed": S, **ov}}
    return [
        e("baseline", "基线", "默认：do_sample=true, top_k=50, top_p=1.0, temperature=0.9, repetition_penalty=1.05, code_predictor 全默认", max_seconds=60),
        e("temp_0.6", "温度", "temperature=0.6（上轮最接近样板）", temperature=0.6, max_seconds=60),
        e("seed_+1", "seed", "仅 seed+1", max_seconds=60, seed=S + 1),
        e("seed_+2", "seed", "仅 seed+2", max_seconds=60, seed=S + 2),
        e("topk_10", "top_k", "top_k=10", top_k=10, max_seconds=60),
        e("topk_20", "top_k", "top_k=20", top_k=20, max_seconds=60),
        e("topk_100", "top_k", "top_k=100", top_k=100, max_seconds=60),
        e("topp_0.7", "top_p", "top_p=0.7", top_p=0.7, max_seconds=60),
        e("topp_0.8", "top_p", "top_p=0.8", top_p=0.8, max_seconds=60),
        e("topp_0.9", "top_p", "top_p=0.9", top_p=0.9, max_seconds=60),
        e("rep_1.0", "重复惩罚", "repetition_penalty=1.0", repetition_penalty=1.0, max_seconds=60),
        e("rep_1.1", "重复惩罚", "repetition_penalty=1.1", repetition_penalty=1.1, max_seconds=60),
        e("rep_1.2", "重复惩罚", "repetition_penalty=1.2", repetition_penalty=1.2, max_seconds=60),
        e("dosample_false", "do_sample", "do_sample=false（关闭随机采样）", do_sample=False, max_seconds=60),
        e("cp_dosample_false", "code_predictor", "code_predictor_do_sample=false", code_predictor_do_sample=False, max_seconds=60),
        e("cp_topk_10", "code_predictor", "code_predictor_top_k=10", code_predictor_top_k=10, max_seconds=60),
        e("cp_topk_100", "code_predictor", "code_predictor_top_k=100", code_predictor_top_k=100, max_seconds=60),
        e("cp_topp_0.7", "code_predictor", "code_predictor_top_p=0.7", code_predictor_top_p=0.7, max_seconds=60),
        e("cp_topp_0.9", "code_predictor", "code_predictor_top_p=0.9", code_predictor_top_p=0.9, max_seconds=60),
        e("cp_temp_0.3", "code_predictor", "code_predictor_temperature=0.3", code_predictor_temperature=0.3, max_seconds=60),
        e("cp_temp_1.2", "code_predictor", "code_predictor_temperature=1.2", code_predictor_temperature=1.2, max_seconds=60),
        e("instruct_gentle", "instructions", "温柔、偏轻、语速稍慢、停顿自然", instructions="用温柔、偏轻、语速稍慢、停顿自然的语气朗读", max_seconds=60),
        e("instruct_sample", "instructions", "按样板测量特征写的文本描述", instructions="年轻女性，中高音区，语速中等偏慢，停顿较多，语气温和轻柔，音量平稳", max_seconds=60),
        e("instruct_bright", "instructions", "明亮、偏快、元音清晰", instructions="用明亮、偏快、元音清晰的语气朗读", max_seconds=60),
        e("speed_1.2", "speed", "speed=1.2（全局接口字段，非该模型 options 声明项）", speed=1.2, max_seconds=60),
        e("speed_0.8", "speed", "speed=0.8（全局接口字段，非该模型 options 声明项）", speed=0.8, max_seconds=60),
        e("maxsec_8", "max_seconds", "max_seconds=8（强制截断测试）", max_seconds=8),
        e("maxsec_15", "max_seconds", "max_seconds=15", max_seconds=15),
    ]


def run_one(e: dict, out_dir: Path, ref_wav: Path, ref_feat: dict) -> dict:
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    wav_path = wav_dir / f"{e['name']}.wav"
    print(f"[{e.get('stage', 'single')}] {e['name']} · {e['desc']} ...", flush=True)
    elapsed = None
    err = ""
    try:
        if not (wav_path.is_file() and wav_path.stat().st_size > 1000):
            _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, e["overrides"], wav_path)
        feat = quickseed.analyze_wav(wav_path, SAMPLE_TEXT)
        sim = quickseed.similarity(ref_feat, feat)
        wave = quickseed.waveform_compare(ref_wav, wav_path)
        m = extract_metrics(feat, sim, wave)
        r = {"name": e["name"], "group": e["group"], "desc": e["desc"], "overrides": e["overrides"],
             "stage": e.get("stage", "single"), "wav": str(wav_path), "sha256": sha256(wav_path),
             "elapsed_s": round(elapsed, 1) if elapsed is not None else None, "metrics": m, "error": ""}
        print(f"    ok sha={r['sha256'][:8]} f0={m.get('f0_hz')} rate={m.get('rate')} "
              f"pause={m.get('pause_ratio')} dur={m.get('duration_s')} cent={m.get('centroid_hz')} score={m.get('score')}", flush=True)
    except Exception as ex:
        r = {"name": e["name"], "group": e["group"], "desc": e["desc"], "overrides": e["overrides"],
             "stage": e.get("stage", "single"), "wav": str(wav_path), "sha256": "", "elapsed_s": None,
             "metrics": {}, "error": f"{type(ex).__name__}: {ex}"}
        print(f"    FAIL {r['error']}", flush=True)
    return r


def table_report(title: str, runs: list[dict], extra: list[str], out_dir: Path) -> None:
    lines = [f"# {title}", "",
             f"- 样板：`{DEFAULT_SAMPLE}`；固定文本 {len(SAMPLE_TEXT)} 字；模型 `{config.SPEECHCPP_MODEL}`；voice=serena；seed=`{DEFAULT_SEED}`。",
             "- 所有数值来自真实合成 WAV 的测量；听感需人工试听 `wav/` 文件确认，不把数值差异直接当作听感结论。", "",
             "| 阶段 | 组 | 名称 | 参数变化 | SHA256前8 | 时长(s) | 语速(字/s) | 基频(Hz) | 停顿占比 | 频谱质心(Hz) | 音色余弦 | 动态范围(dB) | 多特征分 | 波形分 | 错误 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r.get("metrics") or {}
        lines.append(f"| {r.get('stage', '')} | {r['group']} | {r['name']} | {r['desc']} | {(r.get('sha256') or '')[:8]} | {m.get('duration_s', '—')} | {m.get('rate', '—')} | {m.get('f0_hz', '—')} | {m.get('pause_ratio', '—')} | {m.get('centroid_hz', '—')} | {m.get('timbre_cos', '—')} | {m.get('dynamic_range_db', '—')} | {m.get('score', '—')} | {m.get('waveform_score', '—')} | {r.get('error', '')} |")
    lines += [""] + extra + [""]
    (out_dir / f"{title}.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["single", "interact", "validate"], default="single")
    ap.add_argument("--combos", default="")  # JSON file: [{"name","group","desc","overrides"}]
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)

    json_path = out_dir / f"matrix_{args.stage}.json"
    old = {}
    if json_path.is_file():
        try:
            old = {r["name"]: r for r in json.loads(json_path.read_text(encoding="utf-8")).get("runs", [])}
        except Exception:
            old = {}

    if args.stage == "single":
        exps = single_experiments(DEFAULT_SEED)
    else:
        if not args.combos or not Path(args.combos).is_file():
            raise SystemExit("需要 --combos <json 文件> 指定两参数交互/组合验证清单")
        raw = json.loads(Path(args.combos).read_text(encoding="utf-8"))
        exps = []
        for x in raw:
            ov = {"seed": DEFAULT_SEED}
            ov.update(x.get("overrides") or {})
            exps.append({"name": x["name"], "group": x.get("group", ""), "desc": x.get("desc", ""),
                         "overrides": ov, "stage": args.stage})

    runs = []
    for e in exps:
        if e["name"] in old and old[e["name"]].get("metrics") and not old[e["name"]].get("error"):
            runs.append(old[e["name"]])
            continue
        runs.append(run_one(e, out_dir, ref_wav, ref_feat))

    base = next((r for r in runs if r["name"] == "baseline" and not r.get("error")), None)
    if base is None:
        # 交互/验证阶段对照固定 baseline 文件
        bp = out_dir / "wav" / "baseline.wav"
        if not bp.is_file():
            be = {"name": "baseline", "group": "基线", "desc": "默认参数", "overrides": {"seed": DEFAULT_SEED, "max_seconds": 60}, "stage": "ref"}
            base = run_one(be, out_dir, ref_wav, ref_feat)
        else:
            feat = quickseed.analyze_wav(bp, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            wave = quickseed.waveform_compare(ref_wav, bp)
            base = {"name": "baseline", "group": "基线", "desc": "默认参数", "overrides": {},
                    "wav": str(bp), "sha256": sha256(bp), "metrics": extract_metrics(feat, sim, wave), "error": ""}

    for r in runs:
        if not r.get("metrics"):
            r["vs_baseline"] = {}
            continue
        same = bool(base.get("sha256") and r.get("sha256") == base["sha256"])
        if same:
            wr = {"wave_corr": 1.0, "wave_local_corr": 1.0, "wave_rmse": 0.0}
        else:
            wr = quickseed.waveform_compare(Path(base["wav"]), Path(r["wav"]))
        bm, rm = base["metrics"], r["metrics"]
        def dv(k):
            a, b = bm.get(k), rm.get(k)
            return round((b or 0) - (a or 0), 3) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else None
        r["vs_baseline"] = {"same_bytes": same, "wave_corr": wr.get("wave_corr"), "wave_local_corr": wr.get("wave_local_corr"),
                            "wave_rmse": wr.get("wave_rmse"), "d_f0_hz": dv("f0_hz"), "d_rate": dv("rate"),
                            "d_pause_ratio": dv("pause_ratio"), "d_centroid_hz": dv("centroid_hz"),
                            "d_score": dv("score"), "d_duration_s": dv("duration_s")}

    extra = ["## 与基线对比（同 seed，仅参数变化）", ""]
    for r in runs:
        if r["name"] == "baseline":
            continue
        v = r.get("vs_baseline") or {}
        if r.get("error"):
            extra.append(f"- **{r['name']}**（{r['group']}）：请求失败 — `{r['error']}`")
        else:
            extra.append(f"- **{r['name']}**（{r['group']}）：{'与基线字节相同' if v.get('same_bytes') else '输出有变化（SHA 不同）'}；"
                         f"Δ基频 {v.get('d_f0_hz')}Hz，Δ语速 {v.get('d_rate')} 字/秒，Δ停顿占比 {v.get('d_pause_ratio')}，Δ频谱质心 {v.get('d_centroid_hz')}Hz，Δ多特征分 {v.get('d_score')}，vs基线波形相关 {v.get('wave_corr')}。")
    extra += ["", "## 边界说明", "",
              "- 本阶段为单变量对照；`speed` 为 speech.cpp 全局解析字段但不在该 CustomVoice 模型 `/v1/models` 的 options 声明列表里，若报错则属于模型不支持，不代表矩阵遗漏。",
              "- `instructions` 仅为文字风格提示，不是样板音频/说话人嵌入；且生产链路默认 `SPEECHCPP_INSTRUCTIONS=0` 未启用。",
              "- `do_sample=false` 时随机采样相关参数可能不生效；其输出是否与基线不同以实测为准。",
              "- `max_seconds` 只控制时长上限，不改变期望音色；小于自然时长会截断。",
              "- 听感结论须人工试听确认；本实验未跑 200 批量、未启动 35B、未跑 9B 投机、未动 6 章成品。"]
    title = {"single": "参数单变量探测矩阵", "interact": "参数两参数交互实测", "validate": "有效组合验证实测"}[args.stage]
    table_report(title, runs, extra, out_dir)
    payload = {"stage": args.stage, "created_at": time.time(), "sample": sample_path.name, "text": SAMPLE_TEXT,
               "seed": DEFAULT_SEED, "voice": "serena", "model": config.SPEECHCPP_MODEL,
               "baseline": base, "runs": runs}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report={out_dir / (title + '.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())