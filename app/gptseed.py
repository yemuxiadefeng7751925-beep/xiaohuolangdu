"""GPT-SoVITS 专用批量快速找种子（独立链路，与 Qwen3-TTS / 9B 的 quickseed 完全隔离）。

隔离点：
- 参数：GPT 采样配置 .cache/gptseed/config.json（temperature / top_p / top_k / speed）；
  与正式生成为同一组锁定值（0.92 / 0.98 / 50 / 1.0），不允许改档，保证种子筛选条件与正式生成一致；
  不读 TTS_FIXED_*（Qwen3-TTS）也不读 LLM_*（9B 标注）。
- 参考音频：与本书生产音色同源（work/<bid>/voice.json 的 CloneSample:<相对路径>，主页面「朗读设置 → 音色」
  与弹窗 ① 参考样本下拉写的是同一项）。弹窗选样本也会写回本书生产音色，主页面换音色后 GPT 试听自动跟随；
  不再读写独立的 .cache/gptseed/ref_selection.json，音色失效时明确报错，不回退到扫描列表第一项。
  所选音频按源文件 sha1 转成 24kHz 单声道 WAV 缓存到 .cache/gptseed/refs/，与生产 SOVITS_REF_WAV、
  quickseed 的样板缓存完全分开。参考文本仍直接取网页输入框文本（与当前参考音频逐字对应，最多 200 字）；
  参考语言固定中文普通话（prompt_language=zh / text_language=all_zh）；不读写 quickseed 的
  .cache/quickseed/ref_meta.json，也不读生产 config.SOVITS_REF_TEXT（仍为空）。
- 种子：每个种子经 api.py 请求级 seed 字段真实传入（torch.manual_seed），每条独立生成，不复制旧音频。
- 任务状态与结果缓存：work/<bid>/gptseed/（jobs/<job_id>/gs_<seed>.wav、latest.json），
  与 work/<bid>/quickseed/ 完全分开。
- 输入文本：由网页文本框传入，直接作为当前参考音频的逐字参考文本（prompt_text），同时也是本次试听朗读文本；
  只进本任务参数与结果，不写回小说原文、情绪稿或生产标注。
"""
import hashlib
import json
import logging
import os
import random
import re
import secrets
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path

from . import config, library, modelctl, quickseed, synth
from .audio import normalize_wav
from .textutil import has_speakable

log = logging.getLogger("nr.gptseed")

CACHE_DIR = config.ROOT / ".cache" / "gptseed"
CONFIG_FILE = CACHE_DIR / "config.json"
REF_AUDIO = config.SOVITS_REF_AUDIO          # 默认参考样本（仍为 样本/少妇白洁001_3到18秒.mp3）
REF_CACHE_DIR = CACHE_DIR / "refs"           # 各参考样本的 24kHz 单声道 WAV 独立缓存（按源文件 sha1 命名）
# 参考样本不再单独保存选择：直接跟随本书生产音色（work/<bid>/voice.json）；
# 旧 .cache/gptseed/ref_selection.json 仅留历史数据，不再读取，避免与主页面音色分叉
# 参考文本不再固定：每次任务用网页输入框文本作为当前参考音频的逐字参考文本（prompt_text），
# 与试听朗读文本为同一段输入；上限与测试文本一致
REF_TEXT_MAX_CHARS = 200
REF_LANGUAGE = "zh"
TEXT_LANGUAGE = "all_zh"
CUT_PUNC = ""
SAMPLE_STEPS = 8        # v2ProPlus 实测 sample_steps 不影响输出（TTS-006），固定 8
CFG_RATE = 0.0
SEED_MIN, SEED_MAX, SEED_DEFAULT = 10, 20, 12
TEST_MAX_CHARS = 200

# GPT 采样参数与正式生成统一锁定（唯一来源 config.SOVITS_*）：种子筛选条件 = 正式生成条件
LOCKED_PARAMS = {
    "temperature": float(config.SOVITS_TEMPERATURE),
    "top_p": float(config.SOVITS_TOP_P),
    "top_k": int(config.SOVITS_TOP_K),
    "speed": float(config.SOVITS_SPEED),
}
DEFAULT_PARAMS = dict(LOCKED_PARAMS)
PARAM_BOUNDS = {
    "temperature": (0.05, 2.0),
    "top_p": (0.05, 1.0),
    "top_k": (1, 200),
    "speed": (0.5, 2.0),
}
# 这些是 Qwen3-TTS 专属参数，GPT 链一律拒绝，不允许混入
QWEN3_ONLY_KEYS = ("repetition_penalty", "max_seconds")


class GptSeedError(RuntimeError):
    pass


class GptSeedBusy(GptSeedError):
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


def _sha1_file(p: Path) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------- GPT 独立参数配置 ----------------
def normalize_params(raw: dict | None) -> dict:
    """校验 GPT-SoVITS 采样参数并锁定为正式生成同款值；Qwen3 专属键或改档请求直接拒绝。"""
    src = dict(raw or {})
    for k in QWEN3_ONLY_KEYS:
        if k in src and src[k] is not None:
            raise ValueError(f"GPT-SoVITS 不支持参数 {k}（那是 Qwen3-TTS 的重复惩罚 / 最大秒数，不得混入）")
    for k in src:
        if k not in PARAM_BOUNDS and src[k] is not None:
            raise ValueError(f"GPT-SoVITS 不认识的采样参数: {k}")
    out: dict = {}
    for k, (lo, hi) in PARAM_BOUNDS.items():
        v = src.get(k)
        locked = LOCKED_PARAMS[k]
        if v is None or v == "":
            out[k] = locked
            continue
        try:
            v = int(v) if k == "top_k" else float(v)
        except (TypeError, ValueError):
            raise ValueError(f"参数 {k} 必须是数字")
        if not (lo <= v <= hi):
            raise ValueError(f"参数 {k}={v} 超出允许范围 {lo}~{hi}")
        if abs(float(v) - float(locked)) > 1e-9:
            raise ValueError(
                f"GPT 采样参数已与正式生成统一锁定为 temperature={LOCKED_PARAMS['temperature']}、"
                f"top_p={LOCKED_PARAMS['top_p']}、top_k={LOCKED_PARAMS['top_k']}、speed={LOCKED_PARAMS['speed']}，"
                f"不能改为 {k}={v}")
        out[k] = locked
    return out


def load_config() -> dict:
    d = _load_json(CONFIG_FILE, {})
    saved = isinstance(d, dict)
    raw = d.get("params") if saved and isinstance(d.get("params"), dict) else {}
    try:
        params = normalize_params(raw)
    except ValueError:
        params = normalize_params(None)
    return {
        "params": params,
        "saved": bool(saved and raw),
        "updated_at": (d or {}).get("updated_at") if saved else None,
        "defaults": dict(DEFAULT_PARAMS),
        "locked": True,
        "locked_params": dict(LOCKED_PARAMS),
        "bounds": {k: list(v) for k, v in PARAM_BOUNDS.items()},
        "fixed": {"sample_steps": SAMPLE_STEPS, "cfg_rate": CFG_RATE,
                  "ref_language": REF_LANGUAGE, "text_language": TEXT_LANGUAGE},
    }


def save_config(params: dict | None) -> dict:
    p = normalize_params(params)
    _atomic_write_json(CONFIG_FILE, {"params": p, "updated_at": time.time()})
    log.info(f"GPT 采样参数已确认锁定 | temperature={p['temperature']} top_p={p['top_p']} top_k={p['top_k']} speed={p['speed']}")
    return load_config()


# ---------------- GPT 独立参考样本（来自 样本 文件夹） ----------------
def _rel_posix(p: Path) -> str:
    """样本相对 样本 目录的 POSIX 风格路径（中文文件名原样保留）。"""
    return p.relative_to(config.SAMPLE_DIR.resolve()).as_posix()


def ensure_ref_wav(src: Path) -> Path:
    """所选样本 → 24kHz 单声道 16bit WAV（GPT 独立缓存，按源文件 sha1 分文件，与生产/quickseed 缓存分开）。
    不同样本各自缓存，切换样本不会互相覆盖；同一任务运行期间切换样本也不会改掉任务已用的 WAV 路径。"""
    src = Path(src).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"找不到参考样本：{src}")
    key = _sha1_file(src)[:16]
    dst = REF_CACHE_DIR / f"ref_{key}.wav"
    if dst.is_file() and dst.stat().st_size > 44:
        return dst
    ffmpeg = str(config.SOVITS_FFMPEG) if config.SOVITS_FFMPEG.is_file() else config.ffmpeg_path()
    if not ffmpeg:
        raise GptSeedError("找不到 ffmpeg，无法把参考样本转成 24kHz WAV")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp.wav")
    try:
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(src),
                        "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp)], check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise GptSeedError(f"参考样本转码失败: {e.stderr.decode('utf-8', 'replace')[:200]}") from e
    os.replace(tmp, dst)
    log.info(f"GPT 参考样本已解码 | {src.name} -> {dst}")
    return dst


def _scan_ref_samples() -> list[dict]:
    """只扫描样本目录，不读取当前选择，避免与 selected_ref_path 相互调用。"""
    root = config.SAMPLE_DIR
    if not root.is_dir():
        return []
    out = []
    for p in sorted(root.rglob("*"), key=lambda x: _rel_posix(x) if x.is_file() else ""):
        if p.is_file() and p.suffix.lower() in config.SAMPLE_AUDIO_EXTS:
            rel = _rel_posix(p)
            out.append({"rel": rel, "name": p.name, "size": p.stat().st_size, "selected": False})
    return out


def _book_ref_rel(bid: str) -> str:
    """本书生产音色对应的样本相对路径；不是可用样本音色时明确报错，不回退扫描列表。"""
    voice = library.book_voice(bid)
    if not config.is_clone_voice(voice):
        raise GptSeedError(
            f"本书当前音色不是样本克隆音色（{voice or '未设置'}）："
            "请先在主页面「朗读设置 → 音色」选择样本目录中的音频并保存，GPT 试听会自动跟随")
    rel = config.clone_voice_rel(voice).strip().replace("\\", "/")
    root = config.SAMPLE_DIR.resolve()
    p = (root / rel).resolve() if rel else root
    if not rel or root not in p.parents or not p.is_file() or p.suffix.lower() not in config.SAMPLE_AUDIO_EXTS:
        raise GptSeedError(
            f"本书音色对应的样本音频不可用：样本/{rel}；"
            "请先在主页面「朗读设置 → 音色」重新选择现存样本并保存")
    return _rel_posix(p)


def list_ref_samples(bid: str) -> list[dict]:
    """动态扫描样本文件夹（含子目录），列出文件名、相对路径、大小，并标出本书当前音色对应的样本。"""
    out = _scan_ref_samples()
    try:
        sel = _book_ref_rel(bid)
    except GptSeedError:
        sel = ""
    if sel:
        for x in out:
            if x["rel"] == sel:
                x["selected"] = True
                break
    return out


def selected_ref_path(bid: str) -> Path:
    """当前 GPT 批量找种子使用的参考样本：直接取本书生产音色对应的样本，与主页面音色保持同源。"""
    root = config.SAMPLE_DIR.resolve()
    rel = _book_ref_rel(bid)
    return (root / rel).resolve()


def save_ref_selection(bid: str, rel: str) -> dict:
    """选择 GPT 参考样本 = 保存本书生产音色（同一事实源，主页面与弹窗同步）。
    仅接受 样本 文件夹内受支持音频，拒绝路径穿越；先验证能转 WAV 再落盘。"""
    root = config.SAMPLE_DIR.resolve()
    rel_in = str(rel or "").strip().replace("\\", "/")
    if not rel_in or rel_in.startswith("/") or ".." in rel_in.split("/"):
        raise ValueError("请选择 样本 文件夹内的音频文件")
    p = (root / rel_in).resolve()
    if root not in p.parents or not p.is_file() or p.suffix.lower() not in config.SAMPLE_AUDIO_EXTS:
        raise ValueError("请选择 样本 文件夹内的有效音频（支持 mp3 / wav / m4a / ogg / flac）")
    rel_norm = _rel_posix(p)
    wav = ensure_ref_wav(p)   # 先验证能解码转 WAV，再落选择，避免选到坏文件
    voice_id = library.save_book_voice(bid, config.clone_voice_id(rel_norm))
    log.info(f"GPT 参考样本已选择（同步为本书生产音色）| {bid} | {voice_id} | 24kHz WAV={wav}")
    return ref_info(bid)


_REF_INFO_CACHE: dict[str, dict] = {}


def ref_info(bid: str) -> dict:
    src = selected_ref_path(bid)
    rel = _rel_posix(src)
    voice = library.book_voice(bid)
    # 状态轮询只读元信息：按书号 + 源文件大小和修改时间缓存，避免每次请求都重新读取整段音频计算哈希。
    st = src.stat()
    cache_key = f"{bid}:{rel}:{st.st_size}:{st.st_mtime_ns}"
    cached = _REF_INFO_CACHE.get(cache_key)
    if cached is not None:
        return {**cached, "samples": list_ref_samples(bid)}
    wav = ensure_ref_wav(src)
    info = {
        "ref_audio": str(src),
        "ref_audio_rel": rel,
        "ref_audio_name": src.name,
        "voice": voice,
        "voice_source": "book_voice",
        "is_default": src == config.SOVITS_REF_AUDIO.resolve(),
        "ref_wav": str(wav),
        "ref_text": "",
        "ref_text_source": "user_input",
        "ref_text_max_chars": REF_TEXT_MAX_CHARS,
        "ref_chars": 0,
        "ref_language": REF_LANGUAGE,
        "text_language": TEXT_LANGUAGE,
        "cut_punc": CUT_PUNC,
        "ref_sha1": _sha1_file(wav),
        "ref_bytes": wav.stat().st_size,
        "sample_dir": "样本",
        "sample_exts": sorted(config.SAMPLE_AUDIO_EXTS),
    }
    _REF_INFO_CACHE.clear()
    _REF_INFO_CACHE[cache_key] = dict(info)
    return {**info, "samples": list_ref_samples(bid)}


# ---------------- 正式生成条件快照（选中的种子 = 正式生成沿用同一套条件） ----------------
_COND_LOCK = threading.Lock()
_COND_CACHE: dict[str, tuple[tuple, dict]] = {}


def conditions_file(bid: str) -> Path:
    return _jobs_root(bid) / "conditions.json"


def _locked_condition_base() -> dict:
    """正式生成与种子试听共用的锁定条件（采样参数、语速、步数、引导强度、语言）。"""
    return {
        "temperature": float(config.SOVITS_TEMPERATURE),
        "top_p": float(config.SOVITS_TOP_P),
        "top_k": int(config.SOVITS_TOP_K),
        "speed": float(config.SOVITS_SPEED),
        "sample_steps": SAMPLE_STEPS,
        "cfg_rate": CFG_RATE,
        "ref_language": REF_LANGUAGE,
        "text_language": TEXT_LANGUAGE,
        "cut_punc": CUT_PUNC,
    }


def _conditions_from_job(bid: str, job: dict | None) -> dict | None:
    """从 GPT 找种子任务记录提取条件；只接受参考样本与本书当前音色一致且有参考文本的任务。"""
    if not isinstance(job, dict):
        return None
    ref = job.get("ref") or {}
    p = job.get("params") or {}
    rel = str(ref.get("sample_rel") or "")
    ref_text = str(ref.get("ref_text") or p.get("ref_text") or "").strip()
    try:
        cur_rel = _book_ref_rel(bid)
    except GptSeedError:
        return None
    if not cur_rel or rel != cur_rel or not ref_text:
        return None
    cond = _locked_condition_base()
    cond.update({
        "ref_sample_rel": cur_rel,
        "ref_text": ref_text,
        "job_id": str(job.get("job_id") or ""),
        "source": "seed_job",
        "updated_at": job.get("finished_at") or job.get("created_at"),
    })
    return cond


def latest_seed_job(bid: str, job_id: str | None = None) -> dict | None:
    """读取 GPT 找种子任务记录：内存任务优先，服务重启后回退磁盘 latest.json（public_job 不含 kind 字段）。"""
    j = latest_job(bid, job_id)
    if j:
        return j
    d = _load_json(_jobs_root(bid) / "latest.json", None)
    if isinstance(d, dict) and d.get("bid") == bid and (not job_id or d.get("job_id") == job_id):
        return d
    return None


def save_seed_conditions(bid: str, job: dict | None, seed: int | None = None) -> dict | None:
    """选定种子时把该种子试听所用条件落盘为本书正式生成条件快照。"""
    if not job:
        job = latest_seed_job(bid)
    cond = _conditions_from_job(bid, job)
    if not cond:
        return None
    cond["selected_seed"] = int(seed) if seed is not None else None
    cond["updated_at"] = time.time()
    _atomic_write_json(conditions_file(bid), cond)
    with _COND_LOCK:
        _COND_CACHE.pop(str(conditions_file(bid)), None)
    log.info(f"正式生成条件已锁定 | {bid} | 种子={cond['selected_seed']} | 参考样本=样本/{cond['ref_sample_rel']}"
             f" | 参考文本{len(cond['ref_text'])}字 | T={cond['temperature']} top_p={cond['top_p']} top_k={cond['top_k']} speed={cond['speed']}")
    return cond


def production_conditions(bid: str) -> dict:
    """本书正式 GPT 合成使用的条件：锁定采样参数 + 选种子时的参考音频/参考文本/语速。
    优先条件快照 conditions.json；旧书尚无快照时回退到最近一次同参考样本的 GPT 找种子任务；
    都没有则回退 config.SOVITS_REF_TEXT（通常为空 → ref_free）。"""
    base = _locked_condition_base()
    try:
        cur_rel = _book_ref_rel(bid)
    except GptSeedError:
        cur_rel = ""
    try:
        voice = library.book_voice(bid)
    except Exception:
        voice = ""
    path = conditions_file(bid)
    latest_path = _jobs_root(bid) / "latest.json"
    sig = []
    for p in (path, latest_path):
        try:
            st = p.stat()
            sig.append((st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append(None)
    cache_key = (tuple(sig), cur_rel, voice)
    with _COND_LOCK:
        hit = _COND_CACHE.get(str(path))
        if hit and hit[0] == cache_key:
            return dict(hit[1])

    cond = None
    snap = _load_json(path, None)
    if (isinstance(snap, dict) and cur_rel and snap.get("ref_sample_rel") == cur_rel
            and str(snap.get("ref_text") or "").strip()):
        cond = dict(base)
        cond.update({
            "ref_sample_rel": cur_rel,
            "ref_text": str(snap["ref_text"]).strip(),
            "voice": voice,
            "selected_seed": snap.get("selected_seed"),
            "job_id": str(snap.get("job_id") or ""),
            "source": "seed_conditions",
            "updated_at": snap.get("updated_at"),
        })
    if cond is None:
        latest = latest_seed_job(bid)
        c = _conditions_from_job(bid, latest)
        if c:
            cond = dict(c)
            cond["voice"] = voice
    if cond is None:
        cond = dict(base)
        cond.update({
            "ref_sample_rel": cur_rel,
            "ref_text": str(config.SOVITS_REF_TEXT or ""),
            "voice": voice,
            "selected_seed": None,
            "job_id": "",
            "source": "config_fallback",
            "updated_at": None,
        })
    with _COND_LOCK:
        if len(_COND_CACHE) > 64:
            _COND_CACHE.clear()
        _COND_CACHE[str(path)] = (cache_key, dict(cond))
    return cond


def conditions_signature(bid: str) -> str:
    """正式生成条件的短签名：进入段/条/章节缓存键，条件变化后旧音频不会被误复用。"""
    c = production_conditions(bid)
    raw = "\u241f".join(str(x) for x in (
        c.get("temperature"), c.get("top_p"), c.get("top_k"), c.get("speed"),
        c.get("sample_steps"), c.get("cfg_rate"), c.get("ref_sample_rel"),
        c.get("ref_text"), c.get("ref_language"), c.get("text_language"), c.get("cut_punc"),
    ))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


# ---------------- 种子 ----------------
def make_seeds(seeds: list | None, count: int | None) -> list[int]:
    """显式种子列表最多 20 个且去重；否则随机 10~20 个（0 ~ 2^31-1）。"""
    out: list[int] = []
    if isinstance(seeds, list) and seeds:
        if len(seeds) > 20:
            raise ValueError("一次最多 20 个种子")
        for x in seeds:
            if isinstance(x, bool):
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            try:
                s = int(str(x).strip())
            except (TypeError, ValueError):
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            if s < 0 or s > 0x7FFFFFFF:
                raise ValueError("种子必须是 0 ~ 2147483647 的整数")
            if s not in out:
                out.append(s)
        if not out:
            raise ValueError("至少需要 1 个种子")
        return out
    try:
        c = int(count) if count is not None and count != "" else SEED_DEFAULT
    except (TypeError, ValueError):
        c = SEED_DEFAULT
    if c < SEED_MIN or c > SEED_MAX:
        raise ValueError(f"随机种子数量需在 {SEED_MIN}~{SEED_MAX} 之间")
    while len(out) < c:
        s = random.randint(0, 0x7FFFFFFF)
        if s not in out:
            out.append(s)
    return out


# ---------------- 任务存储 ----------------
def _jobs_root(bid: str) -> Path:
    return library.work_dir(bid) / "gptseed"


def _public_item(it: dict) -> dict:
    return {k: v for k, v in it.items() if not k.startswith("_")}


def public_job(job: dict | None) -> dict | None:
    if not job:
        return None
    return {
        "kind": "gptseed",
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
        "ref": job.get("ref") or {},
        "items": [_public_item(x) for x in (job.get("items") or [])],
    }


def active_job_for(bid: str | None = None) -> dict | None:
    with _JOB_LOCK:
        j = _JOBS.get(_ACTIVE_JOB_ID) if _ACTIVE_JOB_ID else None
        if j and j.get("status") == "running" and (bid is None or j.get("bid") == bid):
            return j
        return None


def latest_job(bid: str, job_id: str | None = None) -> dict | None:
    with _JOB_LOCK:
        if job_id:
            j = _JOBS.get(job_id)
            if j and j.get("bid") == bid:
                return j
        else:
            for jid in reversed(_ORDER):
                j = _JOBS.get(jid)
                if j and j.get("bid") == bid:
                    return j
    p = _jobs_root(bid) / "latest.json"
    d = _load_json(p)
    # public_job 旧版本落盘没有 kind 字段：兼容旧 latest.json，避免后端重启后读不到上次结果
    if isinstance(d, dict) and d.get("bid") == bid and d.get("kind") in (None, "gptseed"):
        if job_id and d.get("job_id") != job_id:
            return None
        return d
    return None


def job_state(bid: str, job_id: str | None = None) -> dict:
    j = latest_job(bid, job_id)
    if j and j.get("status") == "running" and job_id not in _JOBS and not _ACTIVE_JOB_ID:
        j = dict(j)
        j["status"] = "error"
        j["error"] = "网页服务重启，上次 GPT 批量找种子任务已中断"
        j["message"] = j["error"]
    return public_job(j) or {}


def job_audio_path(bid: str, job_id: str, fname: str) -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{8}", job_id or ""):
        return None
    if not re.fullmatch(r"gs_\d+\.wav", fname or ""):
        return None
    p = _jobs_root(bid) / "jobs" / job_id / fname
    return p if p.is_file() else None


# ---------------- 启动批量 ----------------
def _meta(bid: str) -> dict:
    from .tts import get_adapter
    adapter = get_adapter()
    voice = library.book_voice(bid)
    vinfo = config.clone_voice_map().get(voice)
    label = vinfo[0] if vinfo else (config.clone_voice_label(config.clone_voice_rel(voice))
                                    if config.is_clone_voice(voice) else voice)
    gpt_name = Path(config.SOVITS_GPT_MODEL).name
    vits_name = Path(config.SOVITS_VITS_MODEL).name
    return {
        "engine": "sovits",
        "adapter": adapter.name,
        "voice": voice,
        "voice_label": label,
        "gender": "",
        "model": vits_name,
        "gpt_model": gpt_name,
        "model_label": f"GPT-SoVITS v2ProPlus（{gpt_name} + {vits_name}）",
        "sample_rate": 32000,
    }


def start_job(bid: str, test_text: str,
              seeds: list | None = None, count: int | None = None,
              params: dict | None = None) -> dict:
    """校验输入并启动 GPT 专用后台批量试听。仅 sovits 模式可用，参数缺省用 GPT 独立配置。"""
    global _ACTIVE_JOB_ID
    if config.tts_engine() != "sovits":
        raise ValueError("当前不是 GPT-SoVITS 模式：请先切换到 GPT-SoVITS 引擎再使用 GPT 专用批量找种子")
    with _JOB_LOCK:
        if _ACTIVE_JOB_ID:
            aj = _JOBS.get(_ACTIVE_JOB_ID)
            if aj and aj.get("status") == "running":
                raise GptSeedBusy("已有 GPT 批量找种子任务在运行，等它完成或先停止")
    if quickseed.active_job_for():
        raise GptSeedBusy("Qwen3-TTS 的快速找种子（或十批筛选）任务正在运行，等它结束或先停止")
    sj = quickseed._SCREEN_JOBS.get(quickseed._ACTIVE_SCREEN_ID) if quickseed._ACTIVE_SCREEN_ID else None
    if sj and sj.get("status") == "running":
        raise GptSeedBusy("Qwen3-TTS 的十批筛选正在运行，等它结束或先停止")

    text = quickseed._clean_text(test_text)
    if not text or not has_speakable(text):
        raise ValueError("请填写本次批量试听用的输入文本（网页文本框自行输入）")
    if len(text) > TEST_MAX_CHARS:
        raise ValueError(f"测试文本请控制在 {TEST_MAX_CHARS} 字以内（当前 {len(text)} 字）")
    # 参考文本直接取输入框文本（逐字对应当前参考音频），不再使用固定参考文本；与朗读文本同一段输入
    ref_text = text
    if len(ref_text) > REF_TEXT_MAX_CHARS:
        raise ValueError(f"参考文本请控制在 {REF_TEXT_MAX_CHARS} 字以内（当前 {len(ref_text)} 字）")
    p = normalize_params(params if params is not None else load_config()["params"])
    seed_list = make_seeds(seeds if seeds is not None else None, count)

    ref_src = selected_ref_path(bid)
    ref_rel = _rel_posix(ref_src)
    wav_ref = ensure_ref_wav(ref_src)
    ref_feat = quickseed.analyze_wav(wav_ref, ref_text)
    meta = _meta(bid)
    voice = meta["voice"]

    job_id = secrets.token_hex(4)
    jdir = _jobs_root(bid) / "jobs" / job_id
    jdir.mkdir(parents=True, exist_ok=True)
    now = time.time()
    job = {
        "kind": "gptseed",
        "job_id": job_id,
        "bid": bid,
        "status": "running",
        "phase": "准备",
        "message": f"已准备 {len(seed_list)} 个种子，等待 GPT-SoVITS 服务…",
        "total": len(seed_list),
        "done": 0,
        "error": "",
        "created_at": now,
        "started_at": now,
        "finished_at": None,
        "params": {
            "voice": voice,
            "voice_label": meta["voice_label"],
            "engine": meta["adapter"],
            "model": meta["model"],
            "gpt_model": meta["gpt_model"],
            "model_label": meta["model_label"],
            "sample_rate": meta["sample_rate"],
            "test_text": text,
            "test_chars": quickseed.count_chars(text),
            "test_source": "user_input",
            "ref_text": ref_text,
            "ref_chars": quickseed.count_chars(ref_text),
            "ref_text_source": "user_input",
            "ref_language": REF_LANGUAGE,
            "text_language": TEXT_LANGUAGE,
            "temperature": p["temperature"],
            "top_p": p["top_p"],
            "top_k": p["top_k"],
            "speed": p["speed"],
            "sample_steps": SAMPLE_STEPS,
            "cfg_rate": CFG_RATE,
            "seed_count": len(seed_list),
            "seeds": seed_list,
            "seed_min": SEED_MIN,
            "seed_max": SEED_MAX,
            "test_max_chars": TEST_MAX_CHARS,
            "params_saved": bool(load_config().get("saved")),
        },
        "ref": {
            "sample": ref_src.name,
            "sample_rel": ref_rel,
            "sample_path": str(ref_src),
            "voice": voice,
            "voice_source": "book_voice",
            "ref_wav": str(wav_ref),
            "ref_sha1": _sha1_file(wav_ref),
            "ref_text": ref_text,
            "ref_language": REF_LANGUAGE,
            "text_language": TEXT_LANGUAGE,
            **quickseed._ref_summary(ref_feat, ref_text),
        },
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
    t = threading.Thread(target=_run_job, args=(job, cancel, ref_feat, text, voice, seed_list, jdir),
                         name=f"gptseed-{job_id}", daemon=True)
    t.start()
    log.info(f"GPT 批量找种子开始 | {bid} | 参考音频={ref_src.name}（跟随本书音色 样本/{ref_rel}，{ref_feat['duration_s']}秒 基频{ref_feat['f0']}Hz 语速{ref_feat['rate']}字/秒）"
             f" | 音色={voice} | 参数 T={p['temperature']} top_p={p['top_p']} top_k={p['top_k']} speed={p['speed']} steps={SAMPLE_STEPS}"
             f" | 种子={seed_list} | 输入文本{len(text)}字（同时作为参考文本与试听朗读文本，仅本次试听）")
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
    """网页关闭 / 服务停用：请求取消所有运行中的 GPT 批量任务。"""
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
    with _JOB_LOCK:
        job["status"] = status
        job["phase"] = "已结束" if status != "running" else job.get("phase")
        job["message"] = message
        if error:
            job["error"] = error
        job["finished_at"] = time.time()
        items = job.get("items") or []
        ranked = sorted([it for it in items if it.get("score") is not None],
                        key=lambda x: (-float(x.get("score") or 0), x.get("seed") or 0))
        for r, it in enumerate(ranked, 1):
            it["rank"] = r
        _atomic_write_json(jdir / "results.json", {
            "kind": "gptseed", "job_id": job["job_id"], "bid": job["bid"], "status": status,
            "finished_at": job["finished_at"], "params": job["params"], "ref": job["ref"],
            "items": items,
        })
        _atomic_write_json(_jobs_root(job["bid"]) / "latest.json", public_job(job))
        if _ACTIVE_JOB_ID == job["job_id"]:
            _ACTIVE_JOB_ID = None
        _CANCEL.pop(job["job_id"], None)
    log.info(f"GPT 批量找种子结束 | {job['bid']} | 状态={status} | 完成 {job.get('done')}/{job.get('total')} | {message}")


def _build_overrides(job: dict, seed: int, ref_wav: Path) -> dict:
    p = job["params"]
    # 参考文本取本次任务记录里的输入文本；缺失时直接报错，不回退到任何固定文本
    prompt_text = str(p.get("ref_text") or "").strip()
    if not prompt_text:
        raise GptSeedError("本次任务的参考文本为空（应取网页输入框文本）")
    return {
        "temperature": p["temperature"],
        "top_p": p["top_p"],
        "top_k": p["top_k"],
        "speed": p["speed"],
        "sample_steps": p["sample_steps"],
        "cfg_rate": p["cfg_rate"],
        "refer_wav_path": str(ref_wav),
        "prompt_text": prompt_text,
        "prompt_language": p.get("ref_language") or REF_LANGUAGE,
        "text_language": p.get("text_language") or TEXT_LANGUAGE,
        "cut_punc": CUT_PUNC,
        "seed": int(seed),   # adapter 把 seed 放进 api.py 请求体，api.py 做 torch.manual_seed
    }


def _run_job(job: dict, cancel: threading.Event, ref_feat: dict, text: str, voice: str,
             seeds: list[int], jdir: Path) -> None:
    from .tts import get_adapter
    try:
        with _JOB_LOCK:
            job["phase"] = "启动语音服务"
            job["message"] = "正在确认 GPT-SoVITS 语音服务在线…"
        adapter = get_adapter()
        if not adapter.name.startswith("sovits:"):
            _finalize(job, jdir, "error", "当前引擎不是 GPT-SoVITS，任务终止", "引擎不是 GPT-SoVITS")
            return
        ok, _ = adapter.health()
        if not ok:
            ok2, msg, _ = modelctl.ensure_tts(None)
            if not ok2:
                _finalize(job, jdir, "error", f"GPT-SoVITS 服务启动失败：{msg}", f"GPT-SoVITS 服务启动失败：{msg}")
                return
        ref_wav = Path(job["ref"]["ref_wav"])
        total = len(seeds)
        for i, seed in enumerate(seeds):
            if cancel.is_set():
                _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个种子")
                return
            if config.tts_engine() != "sovits":
                _finalize(job, jdir, "error", "引擎已切换到 Qwen3-TTS，GPT 批量任务终止",
                          "引擎已切换，任务终止")
                return
            with _JOB_LOCK:
                job["phase"] = "批量合成"
                job["message"] = f"正在合成第 {i + 1}/{total} 个种子（{seed}）…"
            ok, _ = adapter.health()
            if not ok:
                ok2, msg, _ = modelctl.ensure_tts(None)
                if not ok2:
                    item = {"seed": seed, "error": f"GPT-SoVITS 服务启动失败：{msg}"}
                    with _JOB_LOCK:
                        job["items"].append(item)
                        job["done"] = i + 1
                    continue
            t0 = time.time()
            try:
                overrides = _build_overrides(job, seed, ref_wav)
                raw = synth._synth_retry(adapter, text, voice, config.DEFAULT_EMOTION, seed, overrides=overrides)
                wav_path = jdir / f"gs_{seed}.wav"
                normalize_wav(raw, wav_path)
                feat = quickseed.analyze_wav(wav_path, text)
                sim = quickseed.similarity(ref_feat, feat)
                item = {
                    "seed": seed,
                    "url": f"/api/book/{urllib.parse.quote(job['bid'], safe='')}/gptseed/audio/{job['job_id']}/gs_{seed}.wav",
                    "duration_s": feat["duration_s"],
                    "voiced_s": feat["voiced_s"],
                    "rate": feat["rate"],
                    "f0": feat["f0"] if feat["f0"] is not None else None,
                    "f0_std_st": feat["f0_std_st"],
                    "pitch_ok": True,
                    "score": sim.get("score"),
                    "scores": {k: v for k, v in sim.items() if k != "score"},
                    "elapsed_s": round(time.time() - t0, 2),
                    "file": wav_path.name,
                    "bytes": wav_path.stat().st_size,
                    "rank": None,
                }
            except Exception as e:
                item = {"seed": seed, "error": f"{type(e).__name__}: {e}"}
            with _JOB_LOCK:
                job["items"].append(item)
                job["done"] = i + 1
                if item.get("error"):
                    job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} 合成失败，继续下一个）"
                else:
                    job["message"] = f"已完成 {i + 1}/{total}（种子 {seed} · 相似度 {item.get('score')} 分）"
            log.info(f"GPT 批量找种子进度 | {job['bid']} | {i + 1}/{total} | 种子={seed} | "
                     + (f"失败 {item.get('error')}" if item.get("error") else
                        f"相似度={item.get('score')} 基频={item.get('f0')} 时长={item.get('duration_s')}秒 耗时={item.get('elapsed_s')}秒 文件={item.get('file')}"))
        if cancel.is_set():
            _finalize(job, jdir, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个种子")
            return
        with _JOB_LOCK:
            good = len([x for x in job["items"] if x.get("score") is not None])
        _finalize(job, jdir, "done", f"GPT 批量试听完成：成功 {good}/{total} 个种子，已按与所选参考样本的相似度排序")
    except Exception as e:
        log.exception(f"GPT 批量找种子异常 | {job.get('bid')}")
        try:
            _finalize(job, jdir, "error", f"GPT 批量试听失败：{type(e).__name__}: {e}", f"{type(e).__name__}: {e}")
        except Exception:
            pass
