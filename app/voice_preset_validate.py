#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对预置女声同参数生成的有效项做重复稳定性复核。"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import config, quickseed
from .paramprobe import DEFAULT_SAMPLE, SAMPLE_TEXT, extract_metrics, synth_one
from .voice_preset_probe import ANCHOR_REL, OUT_REL, composite_score


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_dir = (root / OUT_REL).resolve()
    wav_dir = out_dir / "wav"
    probe_json = out_dir / "voice_preset_probe.json"
    data = json.loads(probe_json.read_text(encoding="utf-8"))
    valid = [r for r in data.get("runs", []) if not r.get("error") and (r.get("metrics") or {})]
    if not valid:
        raise SystemExit("没有可复核的有效女声")

    sample_path = quickseed.resolve_sample(DEFAULT_SAMPLE)
    ref_wav = quickseed.decode_to_wav(sample_path)
    ref_feat = quickseed.analyze_wav(ref_wav, SAMPLE_TEXT)
    anchor_wav = (root / ANCHOR_REL).resolve()
    anchor_sha = sha256(anchor_wav)

    runs = []
    vp = out_dir / "voice_preset_validate.json"
    for orig in valid:
        name = orig["voice"]
        for rep in (1, 2):
            tag = f"repeat_voice_{name}_r{rep}"
            wav = wav_dir / f"{tag}.wav"
            print(f"{tag} ...", flush=True)
            try:
                if not (wav.is_file() and wav.stat().st_size > 1000):
                    _, elapsed = synth_one(config.SPEECHCPP_BASE_URL, SAMPLE_TEXT, orig["params"], wav)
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
                r = {"name": tag, "voice": name, "repeat": rep, "params": orig["params"],
                     "wav": str(wav), "sha256": h, "orig_sha256": orig.get("sha256", ""),
                     "same_as_original": h == orig.get("sha256", ""),
                     "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                     "metrics": m, "wave_vs_anchor": w_anchor,
                     "composite_score": composite_score(m, w_anchor), "error": ""}
                print(f"    sha={h[:8]} same={r['same_as_original']} f0={m.get('f0_hz')} rate={m.get('rate')} "
                      f"cent={m.get('centroid_hz')} roll={m.get('rolloff85_hz')} tcos={m.get('timbre_cos')} "
                      f"score={m.get('score')} w_ref={m.get('waveform_score')} "
                      f"w_anchor={w_anchor.get('waveform_score')} corr={w_anchor.get('wave_corr')}", flush=True)
            except Exception as ex:
                r = {"name": tag, "voice": name, "repeat": rep, "params": orig["params"],
                     "wav": str(wav), "sha256": "", "orig_sha256": orig.get("sha256", ""),
                     "same_as_original": False, "elapsed_s": None, "metrics": {},
                     "wave_vs_anchor": {}, "composite_score": None, "error": f"{type(ex).__name__}: {ex}"}
                print(f"    FAIL {r['error']}", flush=True)
            runs.append(r)
            vp.write_text(json.dumps({"created_at": time.time(), "sample": sample_path.name,
                                      "text": SAMPLE_TEXT, "fixed": data["fixed"], "language": data.get("language"),
                                      "anchor_sha256": anchor_sha, "runs": runs},
                                     ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# 预置女声同参数重复稳定性复核报告", "",
             f"- 当前首选基准：`serena`、`temperature=0.92`（SHA256 `{anchor_sha}`，SHA前8 `{anchor_sha[:8]}`）；15 秒样板：`{sample_path.name}`。",
             "- 固定：`top_p=0.98`、`temperature=0.92`、`seed=1441136385`、`top_k=50`、`repetition_penalty=1.05`、`code_predictor` 默认、`max_seconds=60`、`language=zh`；不发送 `ref_audio`/`speed`。",
             "- 每个生成成功的预置女声按同参数、同 seed 重复 2 次，与原结果 SHA 逐字节比对，并重新测量双波形与多特征。", "",
             "| 女声 | 重复 | SHA前8 | 与原结果一致 | 时长(s) | 语速 | 基频Hz | 停顿占比 | 质心Hz | 滚降Hz | 音色余弦 | 多特征分 | 对样板波形分/相关 | 对serena基准波形分/相关 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        m = r.get("metrics") or {}
        wa = r.get("wave_vs_anchor") or {}
        lines.append(
            f"| {r['voice']} | r{r['repeat']} | {(r.get('sha256') or '')[:8]} | {r['same_as_original']} | "
            f"{m.get('duration_s', '—')} | {m.get('rate', '—')} | {m.get('f0_hz', '—')} | {m.get('pause_ratio', '—')} | "
            f"{m.get('centroid_hz', '—')} | {m.get('rolloff85_hz', '—')} | {m.get('timbre_cos', '—')} | "
            f"{m.get('score', '—')} | {m.get('waveform_score', '—')}/{m.get('wave_corr', '—')} | "
            f"{wa.get('waveform_score', '—')}/{wa.get('wave_corr', '—')} |"
        )
    lines += ["", "## 结论", ""]
    for orig in valid:
        name = orig["voice"]
        cs = [r for r in runs if r["voice"] == name]
        ok = len(cs) == 2 and all(not r.get("error") and r["same_as_original"] for r in cs) and len({r["sha256"] for r in cs}) == 1
        lines.append(
            f"- `{name}`：{'两次重复均与原结果逐字节一致（SHA ' + cs[0]['sha256'][:8] + '）' if ok else '存在不一致或失败，需复查'}。"
        )
    lines += ["", "- 稳定性只说明同参同 seed 可复现；所有预置女声均仍是各自预置声纹，不等于样板说话人声纹。",
              "- 听感由用户逐一试听判定；未启动 200 个十批，未动 6 章成品，未启动 35B，未跑 9B 投机测试。",
              "", f"- 数据：`{vp}`", f"- WAV：`{wav_dir}`"]
    report = out_dir / "预置女声重复稳定性复核报告.md"
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"report={report}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())