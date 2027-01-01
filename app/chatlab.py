"""ChatTTS 功能独立页后端（/chattts 页面专用，不依赖某本书）。

职责：
- 暴露 ChatTTS 内核 infer 与 ChatTTS-ui /tts 层已支持的全部参数，带中文名、默认值、范围与详细说明；
- 单条合成试听（预置音色 / 随机采样候选号）、文本优化预览（refine_text_only）、中止当前合成（interrupt）；
- 随机候选号生成与「保存为预置音色」（写 speaker/<号>.csv，全局可选）；
- 把页面调好的参数「保存为正式合成配置」（.cache/chattts_formal.json），正式合成、找种子、随机音色任务统一读取；
- 音频与历史记录放 work/chatlab/（仅本地，不进 git）。
"""
import json
import logging
import os
import re
import secrets
import threading
import time
from pathlib import Path

import requests

from . import config
from .textutil import has_speakable

log = logging.getLogger("nr.chatlab")

VOICE_ID_MIN = 10000
VOICE_ID_MAX = 0x7FFFFFFF
TEXT_SEED_MIN = 1
TEXT_SEED_MAX = 0x7FFFFFFF
TEXT_MAX_CHARS = 20000  # 仅为防止误贴整本书撑爆显存，页面会提示长文本耗时风险
HISTORY_KEEP = 40

_LOCK = threading.Lock()          # 合成/文本优化互斥锁（同一时间只占用一次显存）
_BUSY_LOCK = threading.Lock()     # 仅保护 _BUSY 状态字典，避免与执行锁重入
_BUSY = {"active": False, "kind": "", "run_id": "", "started_at": 0.0}


class ChatLabError(RuntimeError):
    pass


class ChatLabBusy(ChatLabError):
    pass


# ---------------- 参数说明（页面据此渲染，唯一来源） ----------------
GROUPS = [
    {"id": "preprocess", "title": "文本预处理与规范化",
     "desc": "控制送进 ChatTTS 之前的文本处理，以及内核自己的文本规范化。小说正文对数字、符号读法有要求时再动，默认值保持现有正式合成行为。"},
    {"id": "split", "title": "切分与解码",
     "desc": "控制内核怎样把文本分段、每批同时推理几段，以及用哪个解码器把生成的 token 还原成声音。"},
    {"id": "infer", "title": "语音生成采样（语音阶段）",
     "desc": "决定语气、停顿、韵律的随机程度、采样范围和音频时长上限。这些参数只影响“怎么说”，不改变音色声纹本身。"},
    {"id": "refine", "title": "文本优化阶段（仅 skip_refine=0 时生效）",
     "desc": "ChatTTS 自带一个先改写文字、做口语化的阶段。小说正式合成默认跳过（skip_refine=1），所以下面这组参数默认不参与生成；只有把“跳过文本改写”设为 0 才会生效。"},
]

PARAM_DEFS = [
    # ---- 文本预处理与规范化 ----
    {"key": "preprocess", "group": "preprocess", "label": "前置规范化（ChatTTS-ui）", "kind": "bool",
     "desc": "1 = 先用 ChatTTS-ui 自带的文本规范化处理：中文数字/符号转写，超过 200 字的长行按标点拆开，再交给内核；0 = 不做这层处理，直接按换行拆行把原文送进内核。默认 1，与现有正式合成一致。"},
    {"key": "do_text_normalization", "group": "preprocess", "label": "内核文本规范化", "kind": "bool",
     "desc": "ChatTTS 内核自带 Normalizer 的开关：开启时会把数字、符号等转写成可读文字再生成语音；关闭时原样送入。默认 0（与现有 ChatTTS-ui 行为一致）。"},
    {"key": "do_homophone_replacement", "group": "preprocess", "label": "同音字替换", "kind": "bool",
     "desc": "开启时用 ChatTTS 内置同音字表把容易读错的字替换成同音字，只影响发音、不改原文显示；关闭则完全按字面。默认 1。"},
    {"key": "lang", "group": "preprocess", "label": "语言提示", "kind": "select", "options": [["", "自动"], ["zh", "中文"], ["en", "英文"]],
     "desc": "传给内核文本规范化器的语言提示：空 = 自动判断，zh = 按中文处理，en = 按英文处理。只影响规范化阶段，不影响音色。"},
    # ---- 切分与解码 ----
    {"key": "split_text", "group": "split", "label": "内核自动切分", "kind": "bool",
     "desc": "1 = 内核把收到的文本分段分批推理，并先用第一段生成的音频给后面各段做说话人参考（spk_smp），同一段长文本里音色更一致；0 = 整段一次性推理，长文本更吃显存。默认 1。"},
    {"key": "max_split_batch", "group": "split", "label": "最大批量切分数", "kind": "int",
     "desc": "开启自动切分时，每批最多同时推理多少段（内核 core.py 的参数，官方默认 4）。调大能减少批次往返、速度略快，但显存峰值升高；8GB 显存不建议调太高。"},
    {"key": "use_decoder", "group": "split", "label": "解码器开关", "kind": "bool",
     "desc": "1 = 用 Decoder 模块把生成的 token 解码成梅尔谱再出声（默认，音质好、显存略高）；0 = 改用 DVAE 解码的另一条路径（内核保留的备选解码器，音质和显存占用不同）。"},
    {"key": "is_stream", "group": "split", "label": "流式生成", "kind": "bool",
     "desc": "开启后内核按流式批次产出音频片段。ChatTTS-ui 的 /tts 接口仍会把全部片段拼成一整段 WAV 返回，所以这不是“边生成边播”，只影响内核内部的生成节奏和显存峰值。默认 0。"},
    {"key": "stream_batch", "group": "split", "label": "流式批大小", "kind": "int",
     "desc": "仅“流式生成”开启时生效：每批流式生成的关键帧数量（内核默认 24）。"},
    {"key": "stream_speed", "group": "split", "label": "流式速度", "kind": "int",
     "desc": "仅“流式生成”开启时生效：内核流式回传的采样步长参数（内核默认 12000），数值越大回传粒度越粗。"},
    {"key": "pass_first_n_batches", "group": "split", "label": "流式跳过前几批", "kind": "int",
     "desc": "仅“流式生成”开启时生效：内核流式输出时跳过最前面几批（内核默认 2，用来丢掉开头的杂音）。非流式时无作用。"},
    # ---- 语音生成采样 ----
    {"key": "temperature", "group": "infer", "label": "温度", "kind": "float",
     "desc": "控制语音生成时每一步抽词的随机程度。值越小（如 0.1）越保守，输出稳定但容易显得平；值越大（如 0.8~1.0）语调起伏、停顿和语气变化更明显，也更容易读错、拖音或出现奇怪腔调。默认 0.3。它不改变音色本身，音色由说话人向量决定。"},
    {"key": "top_p", "group": "infer", "label": "累计采样范围", "kind": "float",
     "desc": "每一步只从“累计概率达到这个比例”的候选词里抽。0.7 表示按概率从高到低累加到 70% 为止，只在这些词里选；调小（如 0.5）更保守、更稳，调大（如 0.95）选择面更宽、变化更多，也更容易出怪音。默认 0.7。"},
    {"key": "top_k", "group": "infer", "label": "候选词数量（top_k）", "kind": "int",
     "desc": "每一步最多只在概率最高的 K 个候选词（音频 token）里抽。K 越小可选范围越窄、越稳定；越大越多样也越容易出怪声。默认 20。注意：这是语音生成时的采样候选词个数，不是找种子页面的“候选数量”（那个是随机抽多少个音色），两者互不相干。"},
    {"key": "repetition_penalty", "group": "infer", "label": "重复惩罚", "kind": "float",
     "desc": "大于 1 时降低已经出现过的 token 再次被选中的概率，用来压制重复词、重复腔调或循环念同一句。1.0 等于不惩罚；常用 1.0~1.2，太大可能让句子生硬。默认 1.05（ChatTTS 内核默认值）。"},
    {"key": "speed", "group": "infer", "label": "语速档位", "kind": "int",
     "desc": "对应传给模型的提示 [speed_N]，N 取 1~9，5 是默认档位。它是生成节奏档位，不是播放倍速：数字越大整体语速越快，但 9 不是 9 倍速。默认 5。"},
    {"key": "infer_max_new_token", "group": "infer", "label": "语音生成最大新增词数", "kind": "int",
     "desc": "单次语音生成最多产生多少个音频 token，约等于时长上限（默认 2048）。调大能读更长句子，但耗时和显存上升，8GB 显存调太高有爆显存风险；调小则长句可能被截断。"},
    {"key": "infer_min_new_token", "group": "infer", "label": "语音生成最小新增词数", "kind": "int",
     "desc": "至少生成这么多个音频 token 才允许结束（默认 0 = 不限制）。调大能防止短句还没读完就停，但可能拖长停顿。"},
    # ---- 文本优化阶段 ----
    {"key": "skip_refine", "group": "refine", "label": "跳过文本改写", "kind": "bool",
     "desc": "1 = 跳过文本优化阶段，严格按输入的原文朗读（小说正式合成默认，避免模型偷偷增删字）；0 = 先让 ChatTTS 的文本优化模型把原文改写、口语化一遍再读，可能增删字、改标点。下面几个 refine 参数只有设为 0 时才生效。"},
    {"key": "refine_prompt", "group": "refine", "label": "文本优化提示词", "kind": "text",
     "desc": "传给文本优化阶段的提示词，官方常用 [oral_2][laugh_0][break_6] 这种格式：oral_0~oral_9 控制口语化程度（越大越口语），laugh_0~laugh_2 控制笑声强度，break_0~break_7 控制停顿强度（越大停顿越明显）。可自由组合，例如 [oral_1][laugh_1][break_4]；留空表示默认提示。只在 skip_refine=0 时起作用。"},
    {"key": "refine_temperature", "group": "refine", "label": "文本优化温度", "kind": "float",
     "desc": "文本优化模型改写时的随机程度，含义与语音阶段的温度相同，默认 0.7（ChatTTS 内核 RefineTextParams 默认值）。"},
    {"key": "refine_top_p", "group": "refine", "label": "文本优化累计采样范围", "kind": "float",
     "desc": "文本优化阶段每一步只从累计概率达到该比例的候选词里抽，默认 0.7。"},
    {"key": "refine_top_k", "group": "refine", "label": "文本优化候选词数量", "kind": "int",
     "desc": "文本优化阶段每一步最多在概率最高的多少个候选词里抽，默认 20。"},
    {"key": "refine_repetition_penalty", "group": "refine", "label": "文本优化重复惩罚", "kind": "float",
     "desc": "文本优化阶段抑制重复的强度，大于 1 生效，默认 1.0（不惩罚，内核默认）。"},
    {"key": "refine_max_new_token", "group": "refine", "label": "文本优化最大新增词数", "kind": "int",
     "desc": "文本优化阶段最多新生成多少个文本 token，决定改写后的文本长度上限，默认 384。"},
    {"key": "refine_min_new_token", "group": "refine", "label": "文本优化最小新增词数", "kind": "int",
     "desc": "文本优化阶段至少生成多少个 token 才允许结束，默认 0。"},
]

MARKERS = [
    {"token": "[laugh]", "label": "笑声",
     "desc": "在文本该位置插入笑声。ChatTTS 官方支持的语气标记，自然程度取决于音色和上下文。"},
    {"token": "[uv_break]", "label": "短停顿",
     "desc": "在文本该位置产生一次短停顿（unguided voice break）。"},
    {"token": "[lbreak]", "label": "长停顿",
     "desc": "在文本该位置产生一次较长的停顿。"},
]

NOT_EXPOSED = [
    {"name": "sample_audio_speaker（参考音频编码说话人向量）",
     "reason": "内核有这一接口，但项目已有 GPT-SoVITS 样本克隆路线，ChatTTS 官方定位是随机多音色，本次不接。"},
    {"name": "load() 加载期开关：compile / use_flash_attn / use_vllm / experimental",
     "reason": "属于模型加载参数，必须重启 ChatTTS-ui 进程才生效，不能页面热改；当前启动配置已固定。"},
    {"name": "边生成边播的真流式回传",
     "reason": "ChatTTS-ui /tts 是一次性汇总返回整段 WAV；is_stream 只控制内核内部批次，接口不提供分段回传。"},
    {"name": ".pt 说话人向量文件",
     "reason": "ChatTTS-ui 能读取 .pt，但采样保存统一走 speaker/<号>.csv，页面不单独提供 .pt 上传。"},
    {"name": "批量随机音色 + 样板对比排序",
     "reason": "已有“ChatTTS 随机音色探索”面板专门做这件事；独立页只做单条试听、参数调试、保存预置音色与正式配置。"},
]


# ---------------- 通用 ----------------
def _root() -> Path:
    return config.WORK_DIR / "chatlab"


def _audio_dir() -> Path:
    d = _root() / "audio"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _atomic_write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _load_history_raw() -> list[dict]:
    try:
        p = _root() / "history.json"
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, list):
                return d
    except Exception:
        pass
    return []


def history() -> list[dict]:
    return _load_history_raw()[:HISTORY_KEEP]


def busy() -> dict:
    with _BUSY_LOCK:
        return dict(_BUSY)


def is_busy() -> bool:
    with _BUSY_LOCK:
        return bool(_BUSY["active"])


def _set_busy(active: bool, kind: str = "", run_id: str = "") -> None:
    with _BUSY_LOCK:
        _BUSY.update({"active": active, "kind": kind if active else "",
                      "run_id": run_id if active else "",
                      "started_at": time.time() if active else 0.0})


def _base() -> str:
    return config.CHATTTS_BASE_URL.rstrip("/")


def _require_chattts_engine() -> None:
    if config.tts_engine() != "chattts":
        raise ChatLabError("当前不是 ChatTTS 模式：请先在主页面「朗读设置 → 语音引擎」切换到 ChatTTS，本页不自动切换引擎")


def _ensure_service() -> None:
    """确认 ChatTTS-ui 在线；不在线时沿用主程序的方式启动一次。"""
    try:
        r = requests.get(_base() + "/health", timeout=2.5)
        if r.status_code == 200:
            return
    except Exception:
        pass
    from . import modelctl
    ok, msg, _ = modelctl.ensure_tts(None)
    if not ok:
        raise ChatLabError(f"ChatTTS 语音服务启动失败：{msg}")


def _validate_text(raw) -> str:
    text = str(raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("请输入要合成的文本")
    if not has_speakable(text):
        raise ValueError("文本里没有可朗读的内容（只有空白或符号）")
    if len(text) > TEXT_MAX_CHARS:
        raise ValueError(f"单次试听文本请控制在 {TEXT_MAX_CHARS} 字以内（当前 {len(text)} 字）；长文本请分段试听")
    return text


def _validate_seed(raw) -> int:
    if raw is None or raw == "":
        return secrets.randbelow(TEXT_SEED_MAX) + 1
    if isinstance(raw, bool):
        raise ValueError("文本种子必须是整数")
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError("文本种子必须是 1 ~ 2147483647 的整数")
    if v < TEXT_SEED_MIN or v > TEXT_SEED_MAX:
        raise ValueError("文本种子必须在 1 ~ 2147483647 之间")
    return v


def validate_voice_id(raw) -> int:
    if isinstance(raw, bool):
        raise ValueError("候选号必须是整数")
    try:
        vid = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError("候选号必须是整数")
    if vid < VOICE_ID_MIN or vid > VOICE_ID_MAX:
        raise ValueError(f"候选号必须在 {VOICE_ID_MIN} ~ 2147483647 之间")
    return vid


def _speaker_taken(vid: int) -> bool:
    d = config.CHATTTS_SPEAKER_DIR
    return (d / f"{vid}.csv").exists() or (d / f"{vid}.pt").exists()


def _validate_params(raw) -> dict:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("参数格式不正确")
    return config.normalize_chattts_params(raw, strict=True)


# ---------------- 元信息 ----------------
def meta() -> dict:
    fp = config.chattts_formal_params()
    schema = []
    for g in GROUPS:
        items = []
        for d in PARAM_DEFS:
            if d["group"] != g["id"]:
                continue
            item = dict(d)
            item["default"] = fp.get(d["key"], config.CHATTTS_DEFAULTS.get(d["key"]))
            if d["key"] in config.CHATTTS_BOUNDS:
                lo, hi = config.CHATTTS_BOUNDS[d["key"]]
                item["min"], item["max"] = lo, hi
            items.append(item)
        schema.append({"id": g["id"], "title": g["title"], "desc": g["desc"], "params": items})
    vmap = config.chattts_voice_map()
    return {
        "ok": True,
        "engine": config.tts_engine(),
        "engine_is_chattts": config.tts_engine() == "chattts",
        "base_url": config.CHATTTS_BASE_URL,
        "model": str(config.CHATTTS_MODEL_DIR),
        "model_label": "ChatTTS 官方预训练 · PyTorch（多音色种子）",
        "sample_rate": 24000,
        "voices": [{"id": vid, "label": v[0]} for vid, v in vmap.items()],
        "formal": fp,
        "env_defaults": dict(config.CHATTTS_DEFAULTS),
        "formal_saved": config.CHATTTS_FORMAL_FILE.is_file(),
        "formal_file": str(config.CHATTTS_FORMAL_FILE),
        "schema": schema,
        "markers": MARKERS,
        "not_exposed": NOT_EXPOSED,
        "limits": {
            "text_seed_min": TEXT_SEED_MIN, "text_seed_max": TEXT_SEED_MAX,
            "voice_id_min": VOICE_ID_MIN, "voice_id_max": VOICE_ID_MAX,
            "text_max_chars": TEXT_MAX_CHARS,
        },
        "max_chars_formal": config.CHATTTS_MAX_CHARS,
        "history": history(),
        "busy": busy(),
    }


# ---------------- 合成 ----------------
def _record_history(entry: dict) -> None:
    items = [x for x in _load_history_raw() if x.get("id") != entry.get("id")]
    items.insert(0, entry)
    _atomic_write_json(_root() / "history.json", items[:HISTORY_KEEP])


def _check_gpu_free() -> None:
    """与主流程 / 各类找种子任务共用一张显存，互斥执行。"""
    from . import chatseed, chatvoice, gptseed, pipeline, quickseed
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        raise ChatLabBusy("主页面有合成任务正在运行，等它结束或先停止再试听")
    if (chatseed.active_job_for() or chatvoice.active_job_for()
            or gptseed.active_job_for() or quickseed.active_job_for()):
        raise ChatLabBusy("找种子或随机音色探索任务正在运行，等它结束或先停止")


def synthesize(body: dict) -> dict:
    """单条试听合成：完全按页面参数调用 ChatTTS-ui /tts（wav=1），音频落 work/chatlab/audio/。"""
    body = body or {}
    _require_chattts_engine()
    _check_gpu_free()
    if not _LOCK.acquire(blocking=False):
        raise ChatLabBusy("已有一条试听合成正在进行，等它结束或先中止")

    run_id = ""
    try:
        _set_busy(True, "synth")
        text = _validate_text(body.get("text"))
        seed = _validate_seed(body.get("text_seed"))
        params = _validate_params(body.get("params"))

        mode = str(body.get("voice_mode") or "preset").strip().lower()
        if mode == "random":
            vid = validate_voice_id(body.get("random_voice_id"))
            if vid < 10000:
                raise ValueError("随机采样候选号必须 ≥ 10000")
            if _speaker_taken(vid):
                raise ValueError(f"候选号 {vid} 已是 speaker 目录里的预置音色，换一个未被占用的数字号（≥10000）")
            raw_voice = str(vid)
            voice_id = f"{config.CHATTTS_VOICE_PREFIX}{vid}"
            voice_label = f"随机采样候选 {vid}"
        else:
            mode = "preset"
            voice_id = str(body.get("voice") or "").strip()
            vmap = config.chattts_voice_map()
            if voice_id not in vmap:
                raise ValueError("请选择有效的 ChatTTS 预置音色")
            voice_label = vmap[voice_id][0]
            raw_voice = config.chattts_voice_raw(voice_id)

        _ensure_service()
        payload = {
            "text": text,
            "voice": raw_voice,
            "custom_voice": 0,
            "wav": 1,
            "save_speaker": 0,
            "text_seed": int(seed),
            "log_tag": "独立页试听",
            **params,
        }
        t0 = time.time()
        try:
            r = requests.post(_base() + "/tts", data=payload, timeout=config.CHATTTS_TIMEOUT)
        except Exception as e:
            raise ChatLabError(f"ChatTTS 服务请求失败: {type(e).__name__}: {e}")
        elapsed = round(time.time() - t0, 2)
        if r.status_code != 200:
            detail = r.text[:300]
            try:
                j = r.json()
                if isinstance(j, dict) and j.get("msg"):
                    detail = str(j["msg"])
            except Exception:
                pass
            raise ChatLabError(f"ChatTTS 返回 {r.status_code}: {detail}")
        data = r.content
        if data[:4] != b"RIFF":
            raise ChatLabError(f"ChatTTS 返回的不是 WAV（前 80 字节: {data[:80]!r}）")

        run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
        _set_busy(True, "synth", run_id)
        fname = run_id + ".wav"
        out = _audio_dir() / fname
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, out)

        duration_s = None
        try:
            h = r.headers.get("X-Audio-Duration-Sec")
            if h:
                duration_s = round(float(h), 2)
        except (TypeError, ValueError):
            duration_s = None
        if duration_s is None:
            try:
                from .audio import wav_duration
                duration_s = round(wav_duration(out), 2)
            except Exception:
                duration_s = None
        try:
            infer_elapsed = round(float(r.headers.get("X-Elapsed-Sec")), 2)
        except (TypeError, ValueError):
            infer_elapsed = elapsed

        entry = {
            "id": run_id,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "url": f"/api/chattts/lab/audio/{fname}",
            "file": fname,
            "voice": voice_id,
            "voice_label": voice_label,
            "voice_mode": mode,
            "random_voice_id": int(raw_voice) if mode == "random" else None,
            "text_seed": int(seed),
            "text_chars": len(text),
            "text_preview": text[:60],
            "duration_s": duration_s,
            "elapsed_s": infer_elapsed,
            "total_elapsed_s": elapsed,
            "params": params,
            "engine": "chattts:ui-py",
        }
        _record_history(entry)
        log.info(f"ChatTTS 独立页试听 | 音色={voice_id}（{voice_label}）| 种子={seed} | 文本={len(text)}字 | "
                 f"时长={duration_s}秒 推理={infer_elapsed}秒 | T={params['temperature']} top_p={params['top_p']} "
                 f"top_k={params['top_k']} speed={params['speed']} skip_refine={params['skip_refine']} | 文件={fname}")
        return {"ok": True, "result": entry}
    except (ValueError, ChatLabError) as e:
        raise
    finally:
        _set_busy(False)
        try:
            _LOCK.release()
        except RuntimeError:
            pass


def interrupt() -> dict:
    """中止当前正在进行的生成（调用 ChatTTS-ui /interrupt → chat.interrupt()）。"""
    try:
        r = requests.post(_base() + "/interrupt", timeout=5)
        if r.status_code == 404:
            raise ChatLabError("ChatTTS 服务还是旧进程，没有 /interrupt 接口：请先重启语音服务")
        d = r.json() if r.text.strip().startswith("{") else {}
        if r.status_code != 200 or d.get("code") != 0:
            raise ChatLabError(f"中止失败：HTTP {r.status_code} {str(d)[:200]}")
    except ChatLabError:
        raise
    except Exception as e:
        raise ChatLabError(f"中止请求失败：{type(e).__name__}: {e}")
    return {"ok": True}


def refine_preview(body: dict) -> dict:
    """只跑文本优化阶段（refine_text_only），返回改写后的文字，不生成音频。"""
    body = body or {}
    _require_chattts_engine()
    _check_gpu_free()
    if not _LOCK.acquire(blocking=False):
        raise ChatLabBusy("已有一条试听合成正在进行，请等它结束或先中止")
    try:
        _set_busy(True, "refine")
        text = _validate_text(body.get("text"))
        params = _validate_params(body.get("params"))
        _ensure_service()
        payload = {
            "text": text,
            "preprocess": params["preprocess"],
            "do_text_normalization": params["do_text_normalization"],
            "do_homophone_replacement": params["do_homophone_replacement"],
            "lang": params["lang"],
            "temperature": params["temperature"],
            "top_p": params["top_p"],
            "top_k": params["top_k"],
            "refine_prompt": params["refine_prompt"],
            "refine_temperature": params["refine_temperature"],
            "refine_top_p": params["refine_top_p"],
            "refine_top_k": params["refine_top_k"],
            "refine_repetition_penalty": params["refine_repetition_penalty"],
            "refine_max_new_token": params["refine_max_new_token"],
            "refine_min_new_token": params["refine_min_new_token"],
        }
        try:
            r = requests.post(_base() + "/refine_text", data=payload, timeout=min(600, config.CHATTTS_TIMEOUT))
        except Exception as e:
            raise ChatLabError(f"ChatTTS 服务请求失败: {type(e).__name__}: {e}")
        if r.status_code == 404:
            raise ChatLabError("ChatTTS 服务还是旧进程，没有 /refine_text 接口：请先重启语音服务")
        try:
            d = r.json()
        except Exception:
            raise ChatLabError(f"ChatTTS 返回无法解析：HTTP {r.status_code}")
        if r.status_code != 200 or d.get("code") != 0:
            raise ChatLabError(f"文本优化预览失败：HTTP {r.status_code} {str(d.get('msg') or d)[:200]}")
        return {"ok": True, "text": str(d.get("text") or ""), "elapsed_s": d.get("elapsed"),
                "skip_refine": params["skip_refine"]}
    finally:
        _set_busy(False)
        try:
            _LOCK.release()
        except RuntimeError:
            pass


# ---------------- 随机候选号 / 保存预置音色 ----------------
def next_voice_id(start=None) -> dict:
    """生成一个未被 speaker/ 占用的候选号；同号在同一模型下对应当前模型采样出的同一个随机音色。"""
    try:
        v = int(start) if start not in (None, "") else (VOICE_ID_MIN + secrets.randbelow(900000))
    except (TypeError, ValueError):
        raise ValueError("起始候选号必须是整数")
    v = max(VOICE_ID_MIN, v)
    for _ in range(100000):
        if not _speaker_taken(v):
            return {"ok": True, "voice_id": v}
        v += 1
    raise ValueError("附近没有空闲候选号了，请手动换一个更大的数字")


def save_voice(body: dict) -> dict:
    """把随机候选号对应的说话人向量落盘为 speaker/<号>.csv，成为全局可选预置音色。"""
    body = body or {}
    _require_chattts_engine()
    vid = validate_voice_id(body.get("voice_id"))
    if vid < 10000:
        raise ValueError("只能保存随机采样的候选号（≥10000）；预置音色已经在 speaker 目录中")
    path = config.CHATTTS_SPEAKER_DIR / f"{vid}.csv"
    if path.is_file():
        return {"ok": True, "voice_id": vid, "voice": f"{config.CHATTTS_VOICE_PREFIX}{vid}",
                "file": path.name, "already": True}
    _ensure_service()
    from .tts import ChatTTSAdapter
    adapter = ChatTTSAdapter()
    try:
        adapter.save_speaker_vector(vid)
    except Exception as e:
        raise ChatLabError(str(e))
    if not path.is_file():
        raise ChatLabError("音色向量保存后没有生成 speaker 文件")
    log.info(f"ChatTTS 独立页保存随机音色 | 候选号={vid} | 文件={path.name}")
    return {"ok": True, "voice_id": vid, "voice": f"{config.CHATTTS_VOICE_PREFIX}{vid}", "file": path.name,
            "already": False}


# ---------------- 正式合成配置 ----------------
def apply_formal(body: dict) -> dict:
    body = body or {}
    raw = body.get("params") if isinstance(body.get("params"), dict) else body
    merged = config.save_chattts_formal_params(raw)
    log.info("ChatTTS 独立页保存正式合成配置 | " + " ".join(f"{k}={merged[k]}" for k in config.CHATTTS_DEFAULTS))
    return {"ok": True, "formal": merged, "file": str(config.CHATTTS_FORMAL_FILE)}


def reset_formal() -> dict:
    merged = config.reset_chattts_formal_params()
    log.info("ChatTTS 独立页恢复默认正式配置 | 已删除保存的覆盖文件")
    return {"ok": True, "formal": merged, "file": str(config.CHATTTS_FORMAL_FILE)}


def audio_path(fname: str) -> Path | None:
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{4}\.wav", fname or ""):
        return None
    p = _audio_dir() / fname
    return p if p.is_file() else None
