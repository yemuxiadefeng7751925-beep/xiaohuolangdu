#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""按 r2_t092 选定参数，对接口暴露的全部预置女声逐一生成、测量、对照。

固定：top_p=0.98、temperature=0.92、seed=1441136385、top_k=50、
repetition_penalty=1.05、code_predictor 默认、max_seconds=60、language=zh；
不发送 ref_audio / speed。
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, SAMPLE_TEXT, extract_metrics, synth_one
from .topp098_round2_probe import composite_score, timbre_scaled

OUT_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_voices_20261230"
ANCHOR_REL = r"work\少妇白洁_f40ad74c\quickseed\probe_topp098_round2_20261230\wav\r2_t092.wav"
FIXED = {
    "seed": 1441136385,
    "top_p": 0.98,
    "temperature": 0.92,
    "top_k": 50,
    "repetition_penalty": 1.05,
    "max_seconds": 60,
}
LANGUAGE = "zh"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch_voices() -> tuple[dict, list[dict], list[dict]]:
    base = config.SPEECHCPP_BASE_URL.rstrip("/")
    r = requests.get(base + "/v1/models", timeout=20)
    r.raise_for_status()
    payload = r.json()
    data = payload.get("data") or []
    if not data:
        raise RuntimeError("模型列表为空")
    speech = data[0].get("speech") or {}
    voices = list(speech.get("voices") or [])
    female = [v for v in voices if str(v.get("gender", "")).lower() == "female"]
    return payload, voices, female


def write_report(out_dir: Path, wav_dir: Path, sample_path: Path, anchor_wav: Path, anchor_sha: str,
                 anchor_m: dict, voices: list[dict], females: list[dict], runs: list[dict]) -> None:
    lines = ["# 预置女声同参数生成对照报告（r2_t092 参数口径）", "",
             f"- 对照样板：`{sample_path.name}`。",
             f"- 当前首选基准：`{anchor_wav}`（SHA256 `{anchor_sha}`，`serena`，`temperature=0.92`）。",
             "- 统一参数：`voice=接口预置女声`、`language=zh`、`top_p=0.98`、`temperature=0.92`、`seed=1441136385`、`top_k=50`、`repetition_penalty=1.05`、`code_predictor` 默认、`max_seconds=60`；不发送 `ref_audio` / `speed`。",
             f"- 固定文本（{len(SAMPLE_TEXT)} 字）：{SAMPLE_TEXT}",
             "- 听感由用户逐一试听后判定；本报告只给真实测量，不把机器分当作听感最佳。", "",
             "## 一、接口实际暴露的预置声纹清单", "",
             f"- `/v1/models` 返回总预置声纹数：{len(voices)}；其中 `gender=female` 的女声数：{len(females)}。",
             "- 全部女声名称：" + "、".join(f"`{v['name']}`" for v in females) + "。",
             "- 接口能力标记：`voice_files=false`、`voice_recordings=false`；无参考音频/声纹上传入口。", "",
             "| 名称 | 语言 | 性别 | 接口描述 |", "|---|---|---|---|"]
    for v in voices:
        mark = "（女声，已测试）" if str(v.get("gender", "")).lower() == "female" else ""
        lines.append(f"| {v.get('name')} | {v.get('language')} | {v.get('gender')} | {v.get('description','')}{mark} |")
    lines += ["", "## 二、同参数生成与双波形/多特征实测", "",
              "| 女声 | 语言 | SHA前8 | 与serena基准逐字节相同 | 时长(s) | 语速 | 基频Hz | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 | 多特征分 | 对样板波形分/相关 | 对serena基准波形分/相关 | 综合接近度 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r.get("metrics") or {}
        wa = r.get("wave_vs_anchor") or {}
        lines.append(
            f"| {r['voice']} | {r.get('voice_language','')} | {(r.get('sha256') or '')[:8]} | {r.get('same_as_anchor')} | "
            f"{m.get('duration_s', '—')} | {m.get('rate', '—')} | {m.get('f0_hz', '—')} | {m.get('pause_ratio', '—')} | "
            f"{m.get('centroid_hz', '—')} | {m.get('rolloff85_hz', '—')} | {m.get('timbre_cos', '—')} | {m.get('score', '—')} | "
            f"{m.get('waveform_score', '—')}/{m.get('wave_corr', '—')} | {wa.get('waveform_score', '—')}/{wa.get('wave_corr', '—')} | "
            f"{r.get('composite_score', '—')} |"
        )
    lines += ["", "## 三、逐女声记录", ""]
    for r in runs:
        m = r.get("metrics") or {}
        wa = r.get("wave_vs_anchor") or {}
        status = f"生成成功，SHA `{(r.get('sha256') or '')[:8]}`" if not r.get("error") else f"生成失败：{r['error']}"
        lines.append(
            f"- `{r['voice']}`（{r.get('voice_desc','')}）：{status}；多特征分 {m.get('score','—')}，"
            f"对样板波形 {m.get('waveform_score','—')}/{m.get('wave_corr','—')}，"
            f"对 serena 基准波形 {wa.get('waveform_score','—')}/{wa.get('wave_corr','—')}，"
            f"基频 {m.get('f0_hz','—')}Hz、语速 {m.get('rate','—')}、停顿 {m.get('pause_ratio','—')}、"
            f"质心 {m.get('centroid_hz','—')}Hz、滚降 {m.get('rolloff85_hz','—')}Hz、音色余弦 {m.get('timbre_cos','—')}。"
        )
    lines += ["", "## 四、边界说明", "",
              "- 测试女声全部来自 `/v1/models` 实际暴露的 `voices` 列表且 `gender=female`，未编造任何女声。",
              "- 所有预置声纹（包括 `serena`）均不等于 15 秒样板的说话人声纹；当前接口 `voice_files=false`、`voice_recordings=false`，无法上传参考音频或声纹嵌入，本测试不是声音克隆。",
              "- `ono_anna`/`sohee` 的接口语言标注分别为 ja/ko；本轮按同一组参数沿用 `language=zh`，仅测试接口是否接受并输出真实音频，语言自然度不作推断。",
              "- 波形对比仅在生成后进行，不传入模型；相关接近 0 时波形分仅作辅助参考。", "",
              f"- 数据：`{out_dir / 'voice_preset_probe.json'}`", f"- WAV：`{wav_dir}`"]
    (out_dir / "预置女声同参数对照报告.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)
    jp = out_dir / "voice_preset_probe.json"

    model_payload, voices, females = fetch_voices()
    (out_dir / "model_voices.json").write_text(json.dumps(model_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    anchor_wav = (root / ANCHOR_REL).resolve()
    anchor_sha = sha256(anchor_wav)
    anchor_feat = quickseed.analyze_wav(anchor_wav, SAMPLE_TEXT)
    anchor_sim = quickseed.similarity(ref_feat, anchor_feat)
    anchor_wave_ref = quickseed.waveform_compare(ref_wav, anchor_wav)
    anchor_m = extract_metrics(anchor_feat, anchor_sim, anchor_wave_ref)

    runs = []
    for i, v in enumerate(females, 1):
        name = str(v["name"])
        wav = wav_dir / f"voice_{name}.wav"
        params = {**FIXED, "language": LANGUAGE}
        print(f"[{i}/{len(females)}] voice={name} lang={v.get('language')} desc={v.get('description','')}", flush=True)
        try:
            if not (wav.is_file() and wav.stat().st_size > 1000):
                _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, {"voice": name, **params}, wav)
            else:
                elapsed = None
            feat = quickseed.analyze_wav(wav, SAMPLE_TEXT)
            sim = quickseed.similarity(ref_feat, feat)
            w_ref = quickseed.waveform_compare(ref_wav, wav)
            h = sha256(wav)
            if h == anchor_sha:
                w_anchor = {"waveform_score": 100.0, "wave_corr": 1.0, "wave_local_corr": 1.0,
                            "wave_rmse": 0.0, "wave_scale_applied": False, "wave_lag_ms": 0.0,
                            "wave_identical": True}
            else:
                w_anchor = quickseed.waveform_compare(anchor_wav, wav)
            m = extract_metrics(feat, sim, w_ref)
            comp = composite_score(m, w_anchor)
            r = {"voice": name, "voice_language": v.get("language"), "voice_gender": v.get("gender"),
                 "voice_desc": v.get("description", ""), "params": {"voice": name, **params},
                 "wav": str(wav), "sha256": h, "same_as_anchor": h == anchor_sha,
                 "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                 "metrics": m, "wave_vs_anchor": w_anchor, "composite_score": comp,
                 "timbre_cos_scaled": timbre_scaled(m.get("timbre_cos")), "error": ""}
            print(f"    ok sha={h[:8]} same_serena={r['same_as_anchor']} f0={m.get('f0_hz')} rate={m.get('rate')} "
                  f"pause={m.get('pause_ratio')} cent={m.get('centroid_hz')} roll={m.get('rolloff85_hz')} "
                  f"tcos={m.get('timbre_cos')} score={m.get('score')} wave_ref={m.get('waveform_score')} "
                  f"wave_anchor={w_anchor.get('waveform_score')} corr={w_anchor.get('wave_corr')} comp={comp}", flush=True)
        except Exception as ex:
            r = {"voice": name, "voice_language": v.get("language"), "voice_gender": v.get("gender"),
                 "voice_desc": v.get("description", ""), "params": {"voice": name, **params},
                 "wav": str(wav), "sha256": "", "same_as_anchor": False, "elapsed_s": None,
                 "metrics": {}, "wave_vs_anchor": {}, "composite_score": None,
                 "timbre_cos_scaled": None, "error": f"{type(ex).__name__}: {ex}"}
            print(f"    FAIL {r['error']}", flush=True)
        runs.append(r)
        jp.write_text(json.dumps({"created_at": time.time(), "sample": sample_path.name, "text": SAMPLE_TEXT,
                                  "fixed": FIXED, "language": LANGUAGE,
                                  "model_voice_files": (model_payload.get("data") or [{}])[0].get("speech", {}).get("voice_files"),
                                  "model_voice_recordings": (model_payload.get("data") or [{}])[0].get("speech", {}).get("voice_recordings"),
                                  "total_preset_voices": len(voices), "all_voices": voices,
                                  "female_voices": [v["name"] for v in females],
                                  "anchor": {"wav": str(anchor_wav), "sha256": anchor_sha, "metrics": anchor_m},
                                  "runs": runs}, ensure_ascii=False, indent=2), encoding="utf-8")

    write_report(out_dir, wav_dir, sample_path, anchor_wav, anchor_sha, anchor_m, voices, females, runs)
    print(f"report={out_dir / '预置女声同参数对照报告.md'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())