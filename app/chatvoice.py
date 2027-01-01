"""ChatTTS 随机音色探索（随机采样新说话人向量 → 用样板文字合成 → 与样板对比排序）+ 固定文本种子复测。

链路：
- 随机采样：给 ChatTTS-ui /tts 传一个 speaker 目录里不存在的数字 voice，后端会执行
  torch.manual_seed(voice) + chat.speaker._sample_random() 抽一组全新的说话人向量；
  同一个候选号就是同一个随机种子，可复现同一个音色。试听请求带 save_speaker=0，
  不往 speaker/ 写候选 csv，避免污染主页面「朗读设置 → 音色」的预置音色列表。
- 候选号与文本种子：默认都随机抽取且互不绑定——候选号从 10000~2147483647 抽 count 个；
  文本种子留空时每个候选各自独立随机抽一个（不再整批共用一个值，避免固定值持续压制某些音色）；
  用户填写时本批所有候选固定为指定值（可复现）。
- 固定文本种子复测：锁定一个候选号（同一音色），用一组固定文本种子（用户填写或随机抽取）
  逐条重合成并打分，输出每个种子的试听音频、分项分和跨种子稳定性统计（均值/标准差/极差）。
- 合成文本：直接使用用户选定的样板音频对应的样板文字（一次整段合成，不分块拼接）。
- 对比排序：候选音频与样板音频各自提特征（quickseed.analyze_wav），算多特征联合分
  （quickseed.similarity）+ 对齐后波形重叠分（quickseed.waveform_compare），
  总分 = 0.75 × 特征分 + 0.25 × 波形分（与 Qwen3 快速找种子的口径一致），按总分降序排名。
- 选定候选：先调 ChatTTS-ui /speaker/save 把该候选号的向量落盘到 speaker/<号>.csv，
  再由服务端写本书音色 ChatTTS:<号>（已合成章节作废逻辑沿用主程序换音色处理）。
- 与 chatseed.py 完全隔离：独立任务目录 work/<bid>/chatvoice/，但共用“同一时间只跑一个
  ChatTTS 试听任务”的锁（chatseed / quickseed / gptseed 任一在跑都拒绝启动）。
"""
import json
import logging
import math
import os
import re
import secrets
import threading
import time
import urllib.parse
from pathlib import Path

from . import config, library, modelctl, quickseed, synth
from .audio import normalize_wav, wav_duration

log = logging.getLogger("nr.chatvoice")

COUNT_MIN, COUNT_MAX, COUNT_DEFAULT = 1, 200, 12
# 预置音色都是 5 位以内的数字号（1025 / 1234 / 9999 …），随机候选号从 10000 起避免撞号
VOICE_ID_MIN = 10000
TEXT_SEED_MIN, TEXT_SEED_MAX = 1, 0x7FFFFFFF
# 固定文本种子复测：一次最多测 20 个种子，留空时随机抽 5 个
RETEST_COUNT_MIN, RETEST_COUNT_MAX, RETEST_COUNT_DEFAULT = 1, 20, 5
TEXT_MAX_CHARS = int(config.CHATTTS_MAX_CHARS)  # 160：超过会被适配器拆块，整段波形对比就失真了

# ChatTTS 参数：本面板可调整全部 26 项（只影响本批候选，默认取当前正式配置）
# 这些是其他引擎专属参数，ChatTTS 链一律拒绝，不允许混入
_FOREIGN_KEYS = ("max_seconds", "sample_steps", "cfg_rate",
                 "ref_audio", "refer_wav_path", "prompt_text", "ref_text", "if_sr")


def normalize_params(raw: dict | None) -> dict:
    """校验本批候选用的 ChatTTS 参数（26 项全部可调；未传项默认取当前正式配置），拒绝其他引擎专属参数。"""
    src = dict(raw or {})
    for k in _FOREIGN_KEYS:
        if k in src and src[k] is not None:
            raise ValueError(f"ChatTTS 不使用参数 {k}（那是其他引擎的专属参数，不得混入）")
    return config.normalize_chattts_params(src, base=config.chattts_formal_params(), strict=True)

# 总分权重（与 Qwen3 快速找种子同一口径：多特征联合分 75% + 对齐后波形分 25%）
SCORE_W_FEATURE = 0.75
SCORE_W_WAVE = 0.25
MALE_F0_HZ = 120.0          # 低于此基频的中位音高视为明显偏低（大概率男声）
F0_WARN_ST = 6.0            # 与样板中位基频相差 ≥6 个半音给“音高偏离”标记
DURATION_WARN_RATIO = 0.70  # 候选时长不足样板 70% 给“可能漏字/截断”标记


class ChatVoiceError(RuntimeError):
    pass


class ChatVoiceBusy(ChatVoiceError):
    pass


_JOB_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_ORDER: list[str] = []
_CANCEL: dict[str, threading.Event] = {}
_ACTIVE_JOB_ID: str | None = None


# ---------------- 通用 ----------------
def _atomic_write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _load_json(path: Path, default=None):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def defaults() -> dict:
    return {
        "count_min": COUNT_MIN, "count_max": COUNT_MAX, "count_default": COUNT_DEFAULT,
        "voice_id_min": VOICE_ID_MIN, "voice_id_max": 0x7FFFFFFF,
        # 文本种子默认留空 = 每个候选各自随机抽取（长期固定一个值会持续压制某些音色）
        "text_seed_min": TEXT_SEED_MIN, "text_seed_max": TEXT_SEED_MAX, "text_seed_default": "",
        "text_max_chars": TEXT_MAX_CHARS,
        "retest_count_min": RETEST_COUNT_MIN, "retest_count_max": RETEST_COUNT_MAX,
        "retest_count_default": RETEST_COUNT_DEFAULT, "retest_seed_max": RETEST_COUNT_MAX,
    }


def load_config() -> dict:
    fp = config.chattts_formal_params()
    return {
        "params": dict(fp),
        "locked": False,
        "defaults": dict(fp),
        "formal": fp,
        "bounds": {k: list(v) for k, v in config.CHATTTS_BOUNDS.items()},
        "weights": {"feature": SCORE_W_FEATURE, "wave": SCORE_W_WAVE},
        "score_note": "总分 = 0.75×特征联合分 + 0.25×对齐后波形分；只代表声学特征接近，不等于听感像样板",
    }


# ---------------- 版本串 ----------------
def _jobs_root(bid: str) -> Path:
    return library.work_dir(bid) / "chatvoice"


def _public_item(it: dict) -> dict:
    return {k: v for k, v in it.items() if not k.startswith("_")}


def public_job(job: dict | None) -> dict | None:
    """对外状态：成功项按总分降序排在前并写入 rank，失败项排最后；复测任务额外附带稳定性统计。"""
    if not job:
        return None
    kind = job.get("kind") or "chatvoice"
    items = [_public_item(x) for x in (job.get("items") or [])]
    ok = [it for it in items if it.get("score") is not None and not it.get("error")]
    bad = [it for it in items if it.get("error") or it.get("score") is None]
    ok.sort(key=lambda x: (-float(x.get("score") or 0), int(x.get("voice_id") or 0), int(x.get("text_seed") or 0)))
    for r, it in enumerate(ok, 1):
        it["rank"] = r
    for it in bad:
        it["rank"] = None
    out = {
        "kind": kind,
        "job_id": job["job_id"],
        "bid": job["bid"],
        "status": job["status"],
        "phase": job.get("phase") or "",
        "message": job.get("message") or "",
        "total": job.get("total", 0),
        "done": job.get("done", 0),
        "error": job.get("error") or "",
        "created_at": job.get("created_at"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
        "params": job.get("params") or {},
        "sample": job.get("sample") or {},
        "items": ok + bad,
    }
    if kind == "chatvoice_retest":
        out["voice_id"] = (job.get("params") or {}).get("voice_id")
        out["stability"] = _stability(ok)
    return out


def active_job_for(bid: str | None = None) -> dict | None:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if j and j.get("status") == "running" and (bid is None or j.get("bid") == bid):
            return j
        return None


def latest_job(bid: str, job_id: str | None = None, kind: str = "chatvoice") -> dict | None:
    with _JOB_LOCK:
        if job_id:
            j = _JOBS.get(job_id)
            if j and j.get("bid") == bid and (j.get("kind") or "chatvoice") == kind:
                return j
        else:
            for jid in reversed(_ORDER):
                j = _JOBS.get(jid)
                if j and j.get("bid") == bid and (j.get("kind") or "chatvoice") == kind:
                    return j
    fn = "latest_retest.json" if kind == "chatvoice_retest" else "latest.json"
    d = _load_json(_jobs_root(bid) / fn)
    if isinstance(d, dict) and d.get("bid") == bid and d.get("kind") == kind:
        if job_id and d.get("job_id") != job_id:
            return None
        return d
    return None


def job_state(bid: str, job_id: str | None = None, kind: str = "chatvoice") -> dict:
    j = latest_job(bid, job_id, kind)
    if j and j.get("status") == "running" and j.get("job_id") not in _JOBS:
        j = dict(j)
        j["status"] = "error"
        j["error"] = ("网页服务重启，上次 ChatTTS 文本种子复测任务已中断"
                      if kind == "chatvoice_retest" else "网页服务重启，上次 ChatTTS 随机音色探索任务已中断")
        j["message"] = j["error"]
    return public_job(j) or {}


def retest_state(bid: str, job_id: str | None = None) -> dict:
    return job_state(bid, job_id, kind="chatvoice_retest")


def job_audio_path(bid: str, job_id: str, fname: str) -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{8}", job_id or ""):
        return None
    # 随机候选：cv_<候选号>_s<文本种子>.wav；固定文本种子复测：cv_<候选号>_s<文本种子>.wav
    if not re.fullmatch(r"cv_\d+_s\d+\.wav", fname or ""):
        return None
    p = _jobs_root(bid) / "jobs" / job_id / fname
    return p if p.is_file() else None


# ---------------- 候选号 ----------------
def validate_voice_id(raw) -> int:
    if isinstance(raw, bool):
        raise ValueError("候选号必须是整数")
    try:
        vid = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError("候选号必须是整数")
    if vid < VOICE_ID_MIN or vid > 0x7FFFFFFF:
        raise ValueError(f"候选号必须在 {VOICE_ID_MIN} ~ 2147483647 之间")
    return vid


def _speaker_taken(vid: int) -> bool:
    d = config.CHATTTS_SPEAKER_DIR
    return (d / f"{vid}.csv").exists() or (d / f"{vid}.pt").exists()


def make_voice_ids(start_voice: int | None, count: int) -> list[int]:
    """随机抽取 count 个未被 speaker/ 占用的候选号；同号可复现同一音色。

    start_voice 为空：整批完全随机，不按顺序递增。
    start_voice 指定：该号固定为本批第一个候选（可复现），其余 count-1 个仍随机；
    指定号若已被 speaker/ 占用，报错（占用号会走已有预置音色而非随机采样）。
    """
    n = max(1, int(count))
    out: list[int] = []
    used: set[int] = set()
    if start_voice not in (None, ""):
        try:
            sv = int(str(start_voice).strip())
        except (TypeError, ValueError):
            raise ValueError("起始候选号必须是整数")
        if sv < VOICE_ID_MIN or sv > 0x7FFFFFFF:
            raise ValueError(f"起始候选号必须在 {VOICE_ID_MIN} ~ 2147483647 之间")
        if _speaker_taken(sv):
            raise ValueError(f"起始候选号 {sv} 已被 speaker 目录占用（是已有预置音色），请换一个未被占用的编号或留空随机")
        out.append(sv)
        used.add(sv)
    while len(out) < n:
        v = secrets.randbelow(0x7FFFFFFF - VOICE_ID_MIN + 1) + VOICE_ID_MIN
        if v in used or _speaker_taken(v):
            continue
        used.add(v)
        out.append(v)
    return out


def make_text_seed() -> int:
    """在 1~2147483647 内随机抽一个文本种子。"""
    return secrets.randbelow(TEXT_SEED_MAX - TEXT_SEED_MIN + 1) + TEXT_SEED_MIN


def parse_text_seed(raw, label: str = "文本种子") -> int | None:
    """空/None → None（调用方改随机抽取）；否则校验为 1~2147483647 的整数。"""
    if raw in (None, ""):
        return None
    if isinstance(raw, bool):
        raise ValueError(f"{label}必须是整数")
    s = str(raw).strip()
    if s == "":
        return None
    try:
        v = int(s)
    except (TypeError, ValueError):
        raise ValueError(f"{label}必须是整数")
    if v < TEXT_SEED_MIN or v > TEXT_SEED_MAX:
        raise ValueError(f"{label}必须在 {TEXT_SEED_MIN} ~ {TEXT_SEED_MAX} 之间")
    return v


def parse_seed_list(raw) -> list[int]:
    """解析用户填写的固定文本种子列表（逗号/空格/分号分隔字符串或列表），去重并保持填写顺序。"""
    if raw in (None, ""):
        return []
    if isinstance(raw, str):
        parts = [x for x in re.split(r"[\s,，;；、]+", raw.strip()) if x]
    elif isinstance(raw, (list, tuple)):
        parts = list(raw)
    else:
        parts = [raw]
    out: list[int] = []
    seen: set[int] = set()
    for x in parts:
        if isinstance(x, bool):
            raise ValueError("文本种子必须是整数")
        try:
            v = int(str(x).strip())
        except (TypeError, ValueError):
            raise ValueError(f"文本种子必须是整数：{x}")
        if v < TEXT_SEED_MIN or v > TEXT_SEED_MAX:
            raise ValueError(f"文本种子必须在 {TEXT_SEED_MIN} ~ {TEXT_SEED_MAX} 之间（非法值 {v}）")
        if v in seen:
            continue
        seen.add(v)
        out.append(v)
    if len(out) > RETEST_COUNT_MAX:
        raise ValueError(f"固定文本种子一次最多 {RETEST_COUNT_MAX} 个（当前 {len(out)} 个）")
    return out


def make_retest_seeds(raw, count=None) -> tuple[list[int], str]:
    """复测用文本种子：填了固定列表就原样用（去重）；留空则随机抽 count 个互不重复的种子。"""
    seeds = parse_seed_list(raw)
    if seeds:
        return seeds, "固定列表"
    try:
        cnt = int(count) if count not in (None, "") else RETEST_COUNT_DEFAULT
    except (TypeError, ValueError):
        raise ValueError("随机文本种子数量必须是整数")
    if cnt < RETEST_COUNT_MIN or cnt > RETEST_COUNT_MAX:
        raise ValueError(f"随机文本种子数量需在 {RETEST_COUNT_MIN}~{RETEST_COUNT_MAX} 之间")
    out: list[int] = []
    seen: set[int] = set()
    while len(out) < cnt:
        v = make_text_seed()
        if v in seen:
            continue
        seen.add(v)
        out.append(v)
    return out, "随机抽取"


def _stat(vals: list[float]) -> dict | None:
    """一组数值的均值/标准差（总体）/最小/最大/极差，空列表返回 None。"""
    xs = [float(v) for v in vals if v is not None]
    if not xs:
        return None
    n = len(xs)
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / n
    return {
        "n": n,
        "mean": round(mean, 2),
        "std": round(math.sqrt(var), 2),
        "min": round(min(xs), 2),
        "max": round(max(xs), 2),
        "range": round(max(xs) - min(xs), 2),
    }


def _stability(ok_items: list[dict]) -> dict:
    """同一音色跨文本种子的稳定性统计（只统计评分成功的种子）。"""
    def vals(key, sub=None):
        out = []
        for it in ok_items:
            v = (it.get("scores") or {}).get(sub) if sub else it.get(key)
            if isinstance(v, (int, float)):
                out.append(v)
        return out
    scored = [it for it in ok_items if it.get("score") is not None]
    best = max(scored, key=lambda x: float(x.get("score") or 0), default=None)
    worst = min(scored, key=lambda x: float(x.get("score") or 0), default=None)
    return {
        "n": len(scored),
        "score": _stat([it.get("score") for it in scored]),
        "f0": _stat(vals("f0")),
        "duration_s": _stat(vals("duration_s")),
        "rate": _stat(vals("rate")),
        "pause_ratio": _stat([((it.get("pauses") or {}).get("ratio")) for it in ok_items]),
        "feature_score": _stat(vals("scores", "feature_score")),
        "waveform_score": _stat(vals("scores", "waveform_score")),
        "best_seed": best.get("text_seed") if best else None,
        "best_score": best.get("score") if best else None,
        "worst_seed": worst.get("text_seed") if worst else None,
        "worst_score": worst.get("score") if worst else None,
        "note": "只统计评分成功的种子；总分或基频/时长的标准差越小，同一音色在不同文本种子下越稳定",
    }


# ---------------- 打分 ----------------
def compare_candidate(ref_feat: dict, ref_wav: Path, cand_wav: Path, text: str) -> tuple[dict, dict]:
    """候选 vs 样板：返回 (候选特征, 评分包)。评分包含总分、分项分、标记。"""
    feat = quickseed.analyze_wav(cand_wav, text)
    sim = quickseed.similarity(ref_feat, feat)
    wave = quickseed.waveform_compare(ref_wav, cand_wav)
    feature_score = float(sim.get("score") or 0)
    wave_score = float(wave.get("waveform_score") or 0)
    total = round(SCORE_W_FEATURE * feature_score + SCORE_W_WAVE * wave_score, 1)

    warnings: list[str] = []
    f0r, f0c = ref_feat.get("f0"), feat.get("f0")
    f0_diff = None
    if f0r and f0c:
        f0_diff = round(abs(12.0 * math.log2(float(f0c) / float(f0r))), 2)
        if f0_diff >= F0_WARN_ST:
            warnings.append(f"音高偏离样板 {f0_diff} 个半音（可能不是同一音区）")
        if float(f0c) < MALE_F0_HZ:
            warnings.append(f"基频 {f0c} Hz 偏低（偏男声）")
    elif f0c is None:
        warnings.append("未测到基频（可能是气声或噪声）")
    dur_r = float(ref_feat.get("duration_s") or 0)
    dur_c = float(feat.get("duration_s") or 0)
    if dur_r > 0 and dur_c < dur_r * DURATION_WARN_RATIO:
        warnings.append(f"时长 {dur_c} 秒明显短于样板 {dur_r} 秒（可能漏字或截断）")

    scores = {"feature_score": round(feature_score, 1), "waveform_score": round(wave_score, 1)}
    for k in ("pitch_score", "f0_diff_st", "timbre_score", "formant_score", "rate_score", "rate_rel",
              "contour_score", "contour_rmse_st", "stability_score", "rhythm_score", "pause_diff",
              "timbre_cos", "centroid_diff", "dynamic_range_diff_db", "slope_diff_st_s", "snr_diff_db"):
        if k in sim:
            scores[k] = sim[k]
    for k in ("wave_corr", "wave_local_corr", "wave_rmse", "wave_lag_ms", "wave_scale_applied", "wave_error"):
        if k in wave:
            scores[k] = wave[k]
    pack = {"score": total, "scores": scores, "warnings": warnings, "f0_diff_st": f0_diff,
            "feature_score": round(feature_score, 1), "waveform_score": round(wave_score, 1)}
    return feat, pack


# ---------------- 启动批量 ----------------
def _ensure_idle() -> None:
    """随机探索与固定文本种子复测共用的前置校验：引擎必须是 ChatTTS，且没有其他 ChatTTS 试听任务在跑。"""
    if config.tts_engine() != "chattts":
        raise ValueError("当前不是 ChatTTS 模式：请先在“朗读设置”里切换到 ChatTTS 引擎再使用随机音色探索/复测")
    with _JOB_LOCK:
        if _ACTIVE_JOB_ID:
            aj = _JOBS.get(_ACTIVE_JOB_ID)
            if aj and aj.get("status") == "running":
                raise ChatVoiceBusy("已有 ChatTTS 随机音色探索或文本种子复测任务在运行，等它完成或先停止")
    if quickseed.active_job_for():
        raise ChatVoiceBusy("Qwen3-TTS 的快速找种子（或十批筛选）任务正在运行，等它结束或先停止")
    sj = quickseed._SCREEN_JOBS.get(quickseed._ACTIVE_SCREEN_ID) if quickseed._ACTIVE_SCREEN_ID else None
    if sj and sj.get("status") == "running":
        raise ChatVoiceBusy("Qwen3-TTS 的十批筛选正在运行，等它结束或先停止")
    # 与 ChatTTS 找种子、GPT 批量找种子互斥（不同时占显存）
    from . import chatseed as _cs, gptseed as _gs
    if _cs.active_job_for():
        raise ChatVoiceBusy("ChatTTS 找种子任务正在运行，等它完成或先停止")
    if _gs.active_job_for():
        raise ChatVoiceBusy("GPT-SoVITS 批量找种子任务正在运行，等它结束或先停止")


def _prepare_sample_text(sample_name, sample_text) -> tuple[Path, str, str]:
    """校验样板音频与样板文字，并把样板文字写回样板元数据（换下次打开仍能看到）。"""
    sample_rel = str(sample_name or "").replace("\\", "/").strip()
    if not sample_rel:
        raise ValueError("请先选择样板音频")
    sp = quickseed.resolve_sample(sample_rel)
    sample_rel = sp.relative_to(quickseed.SAMPLES_DIR.resolve()).as_posix()

    text = str(sample_text or "").strip()
    if not text or not quickseed.has_speakable(text):
        raise ValueError("请填写所选样板音频里实际朗读的文字（样板文字）")
    if len(text) > TEXT_MAX_CHARS:
        raise ValueError(f"样板文字请控制在 {TEXT_MAX_CHARS} 字以内（当前 {len(text)} 字），整段一次合成才能和样板对比")

    try:
        quickseed.save_ref_text(sample_rel, text, None)
    except Exception:
        log.warning("保存样板文字失败（不阻断任务）", exc_info=True)
    return sp, sample_rel, text


def _count_parse(count) -> int:
    try:
        cnt = int(count) if count not in (None, "") else COUNT_DEFAULT
    except (TypeError, ValueError):
        raise ValueError("候选数量必须是整数")
    if cnt < COUNT_MIN or cnt > COUNT_MAX:
        raise ValueError(f"候选数量需在 {COUNT_MIN}~{COUNT_MAX} 之间（自己填，1 个也行）")
    return cnt


def _create_job(kind: str, bid: str, sp: Path, sample_rel: str, text: str, p: dict,
                params_extra: dict, plan: list[dict], message: str) -> dict:
    """建任务（kind=chatvoice 随机探索 / chatvoice_retest 固定文本种子复测），登记到唯一活动任务位并起线程。"""
    global _ACTIVE_JOB_ID
    from .tts import get_adapter
    adapter = get_adapter()
    try:
        from . import chatseed as _cs2
        meta = _cs2.voice_meta(bid)
    except Exception:
        meta = {}

    job_id = secrets.token_hex(4)
    jdir = _jobs_root(bid) / "jobs" / job_id
    jdir.mkdir(parents=True, exist_ok=True)
    now = time.time()
    job = {
        "kind": kind,
        "job_id": job_id,
        "bid": bid,
        "status": "running",
        "phase": "准备",
        "message": message,
        "total": len(plan),
        "done": 0,
        "error": "",
        "created_at": now,
        "started_at": now,
        "finished_at": None,
        "params": {
            "sample": sample_rel,
            "sample_text": text,
            "sample_chars": quickseed.count_chars(text),
            **params_extra,
            **p,
            "engine": adapter.name,
            "model": str(config.CHATTTS_MODEL_DIR),
            "model_label": "ChatTTS 官方预训练 · PyTorch（多音色种子）",
            "sample_rate": 24000,
            "book_voice": (meta or {}).get("book_voice") or library.book_voice(bid),
            "weights": {"feature": SCORE_W_FEATURE, "wave": SCORE_W_WAVE},
        },
        "sample": {},
        "items": [],
    }
    cancel = threading.Event()
    with _JOB_LOCK:
        _JOBS[job_id] = job
        _ORDER.append(job_id)
        _CANCEL[job_id] = cancel
        while len(_ORDER) > 8:
            old = _ORDER.pop(0)
            _JOBS.pop(old, None)
            _CANCEL.pop(old, None)
        _ACTIVE_JOB_ID = job_id
    t = threading.Thread(target=_run_job, args=(job, cancel, sp, text, plan, jdir),
                         name=f"chatvoice-{job_id}", daemon=True)
    t.start()
    return job


def start_job(bid: str, sample_name: str, sample_text: str,
              count=None, start_voice=None, text_seed=None, params=None) -> dict:
    """校验并启动 ChatTTS 随机音色探索任务。样板音频/样板文字/本批参数由调用方传入，不写死。

    候选号与文本种子相互独立随机：候选号留空 → make_voice_ids 随机抽；
    文本种子留空 → 每个候选各自随机抽一个（默认）；填写则每个候选都固定该值（可复现）。
    """
    _ensure_idle()
    sp, sample_rel, text = _prepare_sample_text(sample_name, sample_text)
    cnt = _count_parse(count)
    try:
        sv = int(start_voice) if start_voice not in (None, "") else None
    except (TypeError, ValueError):
        raise ValueError("起始候选号必须是整数")
    if sv is not None and (sv < VOICE_ID_MIN or sv > 0x7FFFFFFF):
        raise ValueError(f"起始候选号必须在 {VOICE_ID_MIN} ~ 2147483647 之间")
    ts_fixed = parse_text_seed(text_seed, "文本种子")
    ts_mode = "固定" if ts_fixed is not None else "每条随机"

    voice_ids = make_voice_ids(sv, cnt)
    text_seeds = [ts_fixed if ts_fixed is not None else make_text_seed() for _ in voice_ids]
    p = normalize_params(params)
    job = _create_job(
        kind="chatvoice", bid=bid, sp=sp, sample_rel=sample_rel, text=text, p=p,
        params_extra={
            "count": cnt,
            "start_voice": sv if sv is not None else "随机",
            "voice_ids": voice_ids,
            "text_seed": ts_fixed if ts_fixed is not None else "每条随机",
            "text_seed_mode": ts_mode,
            "text_seeds": text_seeds,
        },
        plan=[{"voice_id": vid, "text_seed": ts} for vid, ts in zip(voice_ids, text_seeds)],
        message=f"已准备 {len(voice_ids)} 个随机候选号（文本种子{ts_mode}），等待分析样板…",
    )
    log.info(f"ChatTTS 随机音色探索开始 | {bid} | 样板={sample_rel}（{len(text)}字）| 候选 {len(voice_ids)} 个 "
             f"{voice_ids[0]}~{voice_ids[-1]} | 文本种子{ts_mode}={text_seeds} | 本次参数 T{p['temperature']} "
             f"top_p={p['top_p']} top_k={p['top_k']} repetition_penalty={p['repetition_penalty']} speed={p['speed']} skip_refine={p['skip_refine']}")
    return job


def start_retest(bid: str, sample_name: str, sample_text: str, voice_id,
                 seeds=None, count=None, params=None) -> dict:
    """固定文本种子复测：锁定一个候选号（同一音色），只换 text_seed 逐条重合成、对比打分并统计稳定性。

    seeds 可以是逗号/空格分隔字符串或列表；留空则随机抽 count 个互不重复的固定文本种子。
    """
    _ensure_idle()
    sp, sample_rel, text = _prepare_sample_text(sample_name, sample_text)
    vid = validate_voice_id(voice_id)
    seed_list, seed_mode = make_retest_seeds(seeds, count)
    p = normalize_params(params)
    job = _create_job(
        kind="chatvoice_retest", bid=bid, sp=sp, sample_rel=sample_rel, text=text, p=p,
        params_extra={
            "voice_id": vid,
            "voice_id_taken": _speaker_taken(vid),
            "count": len(seed_list),
            "text_seed_mode": seed_mode,
            "text_seeds": seed_list,
        },
        plan=[{"voice_id": vid, "text_seed": ts} for ts in seed_list],
        message=f"已准备复测候选 {vid} 的 {len(seed_list)} 个文本种子，等待分析样板…",
    )
    log.info(f"ChatTTS 文本种子复测开始 | {bid} | 样板={sample_rel}（{len(text)}字）| 候选={vid} | "
             f"文本种子（{seed_mode}）={seed_list} | 本次参数 T{p['temperature']} top_p={p['top_p']} "
             f"top_k={p['top_k']} repetition_penalty={p['repetition_penalty']} speed={p['speed']} skip_refine={p['skip_refine']}")
    return job


def stop_job(bid: str) -> bool:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if not j or j.get("status") != "running" or j.get("bid") != bid:
            return False
        ev = _CANCEL.get(j["job_id"])
        if ev:
            ev.set()
        j["message"] = "正在停止，等当前这条合成结束…"
        return True


def cancel_all() -> int:
    n = 0
    with _JOB_LOCK:
        for jid, ev in _CANCEL.items():
            j = _JOBS.get(jid)
            if j and j.get("status") == "running":
                ev.set()
                n += 1
    return n


def _finalize(job: dict, jdir: Path, status: str, message: str, error: str = "") -> None:
    global _ACTIVE_JOB_ID
    kind = job.get("kind") or "chatvoice"
    with _JOB_LOCK:
        job["status"] = status
        job["phase"] = "已结束" if status != "running" else job.get("phase")
        job["message"] = message
        if error:
            job["error"] = error
        job["finished_at"] = time.time()
        pub = public_job(job)
        _atomic_write_json(jdir / "results.json", {
            "kind": kind, "job_id": job["job_id"], "bid": job["bid"], "status": status,
            "finished_at": job["finished_at"], "params": job["params"], "sample": job.get("sample") or {},
            "items": pub.get("items") if pub else [],
        })
        # 随机探索与固定文本种子复测各有独立 latest，互不覆盖
        latest_fn = "latest_retest.json" if kind == "chatvoice_retest" else "latest.json"
        _atomic_write_json(_jobs_root(job["bid"]) / latest_fn, pub)
        if _ACTIVE_JOB_ID == job["job_id"]:
            _ACTIVE_JOB_ID = None
        _CANCEL.pop(job["job_id"], None)
    label = "ChatTTS 文本种子复测" if kind == "chatvoice_retest" else "ChatTTS 随机音色探索"
    log.info(f"{label}结束 | {job['bid']} | 状态={status} | 完成 {job.get('done')}/{job.get('total')} | {message}")


def _build_overrides(job: dict) -> dict:
    p = job["params"]
    return {k: p[k] for k in config.CHATTTS_DEFAULTS if k in p}


def _synth_random(adapter, text: str, voice_id: int, text_seed: int, overrides: dict) -> bytes:
    last: Exception | None = None
    for attempt in range(config.TTS_RETRIES + 1):
        try:
            data = adapter.synth_random_voice(text, voice_id, seed=text_seed, overrides=overrides, save_speaker=0)
            if data and len(data) > 100:
                return data
            last = synth.TTSError("返回空音频")
        except Exception as e:
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise synth.TTSError(f"合成失败（{config.TTS_RETRIES + 1} 次）: {type(last).__name__}: {last}")


def _run_job(job: dict, cancel: threading.Event, sp: Path, text: str,
             plan: list[dict], jdir: Path) -> None:
    """按 plan（每项 voice_id + text_seed）逐条随机采样音色并合成、对比打分；随机探索与固定种子复测共用。"""
    from .tts import get_adapter
    bid = job["bid"]
    is_retest = (job.get("kind") or "chatvoice") == "chatvoice_retest"
    unit = "种子" if is_retest else "候选"
    title = "文本种子复测" if is_retest else "随机音色探索"
    try:
        with _JOB_LOCK:
            job["phase"] = "分析样板"
            job["message"] = "正在解码样板音频并提取样板声学特征…"
        ref_wav = quickseed.decode_to_wav(sp)
        ref_feat = quickseed.analyze_wav(ref_wav, text)
        job["sample"] = {
            "sample": job["params"]["sample"],
            "duration_s": ref_feat.get("duration_s"),
            "voiced_s": ref_feat.get("voiced_s"),
            "rate": ref_feat.get("rate"),
            "f0": ref_feat.get("f0"),
            "f0_std_st": ref_feat.get("f0_std_st"),
            "formants": ref_feat.get("formants"),
            "pauses": ref_feat.get("pauses"),
        }

        with _JOB_LOCK:
            job["phase"] = "启动语音服务"
            job["message"] = "正在确认 ChatTTS 语音服务在线…"
        adapter = get_adapter()
        if not adapter.name.startswith("chattts:"):
            _finalize(job, jdir, "error", "当前引擎不是 ChatTTS，任务终止", "引擎不是 ChatTTS")
            return
        ok, _ = adapter.health()
        if not ok:
            ok2, msg, _ = modelctl.ensure_tts(None)
            if not ok2:
                _finalize(job, jdir, "error", f"ChatTTS 服务启动失败：{msg}", f"ChatTTS 服务启动失败：{msg}")
                return
        overrides = _build_overrides(job)
        total = len(plan)
        for i, step in enumerate(plan):
            vid = int(step["voice_id"])
            ts = int(step["text_seed"])
            if cancel.is_set():
                _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个{unit}")
                return
            if config.tts_engine() != "chattts":
                _finalize(job, jdir, "error", f"引擎已切换，{title}任务终止", "引擎已切换，任务终止")
                return
            with _JOB_LOCK:
                job["phase"] = "复测文本种子" if is_retest else "随机采样并合成"
                job["message"] = (
                    f"正在复测候选 {vid} 的文本种子 {ts}（第 {i + 1}/{total} 个）…" if is_retest
                    else f"正在随机采样第 {i + 1}/{total} 个候选（候选号 {vid}，文本种子 {ts}）…"
                )
            ok, _ = adapter.health()
            if not ok:
                ok2, msg, _ = modelctl.ensure_tts(None)
                if not ok2:
                    item = {"voice_id": vid, "seed": vid, "text_seed": ts, "error": f"ChatTTS 服务启动失败：{msg}"}
                    with _JOB_LOCK:
                        job["items"].append(item)
                        job["done"] = i + 1
                        job["message"] = f"已完成 {i + 1}/{total}（{unit} {ts if is_retest else vid} 合成失败，继续下一个）"
                    continue
            t0 = time.time()
            fname = f"cv_{vid}_s{ts}.wav"
            try:
                raw = _synth_random(adapter, text, vid, ts, overrides)
                wav_path = jdir / fname
                normalize_wav(raw, wav_path)
                feat, pack = compare_candidate(ref_feat, ref_wav, wav_path, text)
                item = {
                    "voice_id": vid,
                    "seed": vid,
                    "text_seed": ts,
                    "url": f"/api/book/{urllib.parse.quote(bid, safe='')}/chatvoice/audio/{job['job_id']}/{fname}",
                    "duration_s": feat.get("duration_s"),
                    "voiced_s": feat.get("voiced_s"),
                    "rate": feat.get("rate"),
                    "f0": feat.get("f0"),
                    "f0_diff_st": pack.get("f0_diff_st"),
                    "pauses": feat.get("pauses"),
                    "phrase_count": feat.get("phrase_count"),
                    "score": pack["score"],
                    "scores": pack["scores"],
                    "warnings": pack["warnings"],
                    "elapsed_s": round(time.time() - t0, 2),
                    "file": wav_path.name,
                    "bytes": wav_path.stat().st_size,
                    "rank": None,
                }
            except Exception as e:
                item = {"voice_id": vid, "seed": vid, "text_seed": ts, "error": f"{type(e).__name__}: {e}"}
            with _JOB_LOCK:
                job["items"].append(item)
                job["done"] = i + 1
                if item.get("error"):
                    job["message"] = f"已完成 {i + 1}/{total}（{unit} {ts if is_retest else vid} 合成失败，继续下一个）"
                else:
                    job["message"] = (
                        f"已完成 {i + 1}/{total}（候选 {vid} · 文本种子 {ts} · 总分 {item.get('score')} · "
                        f"时长 {item.get('duration_s')} 秒）" if is_retest else
                        f"已完成 {i + 1}/{total}（候选 {vid} · 总分 {item.get('score')} · 时长 {item.get('duration_s')} 秒）"
                    )
            log.info(f"ChatTTS {title}进度 | {bid} | {i + 1}/{total} | 候选={vid} | 文本种子={ts} | "
                     + (f"失败 {item.get('error')}" if item.get("error") else
                        f"总分={item.get('score')} 特征分={item['scores'].get('feature_score')} "
                        f"波形分={item['scores'].get('waveform_score')} 基频={item.get('f0')} "
                        f"时长={item.get('duration_s')}秒 耗时={item.get('elapsed_s')}秒 文件={item.get('file')}"))
        if cancel.is_set():
            _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个{unit}")
            return
        with _JOB_LOCK:
            good = [x for x in job["items"] if not x.get("error") and x.get("score") is not None]
        if is_retest:
            vid0 = int(plan[0]["voice_id"]) if plan else 0
            st = _stability(good)
            sc = st.get("score") or {}
            extra = (f"，总分均值 {sc.get('mean')}（标准差 {sc.get('std')}，极差 {sc.get('range')}）"
                     if sc else "")
            _finalize(job, jdir, "done",
                      f"文本种子复测完成：候选 {vid0} 成功 {len(good)}/{total} 个种子{extra}；请结合试听选稳定的文本种子")
            return
        best = max(good, key=lambda x: float(x.get("score") or 0), default=None)
        _finalize(job, jdir, "done",
                  f"随机音色探索完成：成功 {len(good)}/{total} 个候选"
                  + (f"，当前最高分候选 {best['voice_id']}（{best['score']} 分）" if best else "")
                  + "；请试听后点“设为本书音色”或“复测文本种子”")
    except Exception as e:
        log.exception(f"ChatTTS {title}异常 | {job.get('bid')}")
        try:
            _finalize(job, jdir, "error", f"{title}失败：{type(e).__name__}: {e}", f"{type(e).__name__}: {e}")
        except Exception:
            pass


# ---------------- 选中候选：落盘说话人向量 ----------------
def save_speaker_vector(voice_id) -> int:
    """把候选号对应的说话人向量写入 speaker/<号>.csv（供正式朗读使用）。"""
    vid = validate_voice_id(voice_id)
    if config.tts_engine() != "chattts":
        raise ChatVoiceError("当前不是 ChatTTS 模式：请先在“朗读设置”里切换到 ChatTTS 引擎")
    from .tts import get_adapter
    adapter = get_adapter()
    if not adapter.name.startswith("chattts:"):
        raise ChatVoiceError("当前语音引擎不是 ChatTTS")
    path = config.CHATTTS_SPEAKER_DIR / f"{vid}.csv"
    if path.is_file():
        return vid
    ok, _ = adapter.health()
    if not ok:
        ok2, msg, _ = modelctl.ensure_tts(None)
        if not ok2:
            raise ChatVoiceError(f"ChatTTS 服务启动失败：{msg}")
    adapter.save_speaker_vector(vid)
    if not path.is_file():
        raise ChatVoiceError("音色向量保存后没有生成 speaker 文件")
    return vid
