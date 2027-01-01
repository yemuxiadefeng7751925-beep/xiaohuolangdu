"""Qwen3-TTS GGUF 适配器：走 speech.cpp 的 `speech serve`（OpenAI 兼容 POST /v1/audio/speech，默认 :9967）。
权重是 Q8_0/Q4_K 的 GGUF（见 config.SPEECHCPP_MODEL_DIR），Vulkan 后端。
全书只用一个音色，逐条发送情绪指令（instructions）——1.7B 支持 instructions，0.6B 不接受（服务端会 400）。"""
import hashlib
import http.client
import io
import json
import logging
import os
import socket
import subprocess
import threading
import urllib.parse
import wave

import requests

from pathlib import Path

from . import config
from .textutil import split_gpt_natural

log = logging.getLogger("nr.tts")


class TTSError(RuntimeError):
    pass


class TTSAborted(RuntimeError):
    """用户点了“停止”导致当前合成请求被主动中断：不是合成失败，不重试、不写缓存。
    由 pipeline 捕获后把任务标记为已停止；与 TTSError 区分，避免重试循环把中断当失败重发。"""


def _post_http(base: str, path: str, *, form: dict | None = None, json_body: dict | None = None,
               timeout: float = 1800, ctl=None, on_cancel=None, what: str = "语音服务"):
    """POST 到本地语音服务，返回 (状态码, 响应字节)；支持在阻塞等待期间被 ctl.stop_now() 立即打断。
    HTTP 请求放在守护辅助线程里跑，任务线程只等“完成或停止”：
    - Windows 上对阻塞中的 recv 调 shutdown 不能立刻唤醒，不能让任务线程卡在 socket 读取上；
    - 用户停止时任务线程立刻抛 TTSAborted 返回（正在收的响应由辅助线程丢弃，不写任何缓存），
      同时触发 on_cancel（ChatTTS 用于通知内核 /interrupt 中止当前生成、尽快释放显存）。"""
    if ctl is not None and ctl.stop.is_set():
        raise TTSAborted("用户已停止")
    u = urllib.parse.urlsplit(base + path)
    scheme = (u.scheme or "http").lower()
    host = u.hostname or "127.0.0.1"
    port = u.port or (443 if scheme == "https" else 80)
    target = (u.path or "/") + (("?" + u.query) if u.query else "")
    if form is not None:
        body = urllib.parse.urlencode(form).encode("utf-8")
        ctype = "application/x-www-form-urlencoded"
    else:
        body = json.dumps(json_body if json_body is not None else {}, ensure_ascii=False).encode("utf-8")
        ctype = "application/json; charset=utf-8"
    conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    aborted = threading.Event()
    done = threading.Event()
    box: dict = {}
    conn_box: dict = {}

    def _abort():
        aborted.set()
        if on_cancel is not None:
            try:
                on_cancel()
            except Exception:
                pass
        # 非 Windows 平台可直接唤醒阻塞读取；Windows 上不生效也无妨，任务线程不等这条连接
        s = conn_box.get("conn")
        sock = getattr(s, "sock", None) if s is not None else None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass

    def _run():
        conn = None
        try:
            if aborted.is_set() or (ctl is not None and ctl.stop.is_set()):
                return
            conn = conn_cls(host, port, timeout=timeout)
            conn_box["conn"] = conn
            conn.connect()
            if aborted.is_set() or (ctl is not None and ctl.stop.is_set()):
                return
            conn.request("POST", target, body=body, headers={"Content-Type": ctype, "Connection": "close"})
            resp = conn.getresponse()
            box["result"] = (resp.status, resp.read())
        except Exception as e:
            box["error"] = e
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            done.set()

    if ctl is not None:
        ctl.add_cancel(_abort)
    try:
        threading.Thread(target=_run, daemon=True, name="tts-http").start()
        if ctl is None:
            done.wait()
        else:
            while not done.wait(0.05):
                if aborted.is_set() or ctl.stop.is_set():
                    raise TTSAborted("用户已停止")
    finally:
        if ctl is not None:
            ctl.remove_cancel(_abort)
    if aborted.is_set() or (ctl is not None and ctl.stop.is_set()):
        raise TTSAborted("用户已停止")
    if "error" in box:
        e = box["error"]
        raise TTSError(f"{what} 请求失败: {type(e).__name__}: {e}") from e
    return box["result"]


# 一致音色方案：TTS 默认不发送 instructions（config.SPEECHCPP_INSTRUCTIONS=0），
# 只用 speech.cpp 预置音色 + 固定 seed 朗读。instructions 会让音高、语速和性别感漂移，
# 下面仅保留作显式开启 SPECHCPP_INSTRUCTIONS=1 时的实验映射，不参与默认合成。
_STYLE_RULES = [
    (("气声", "沙哑", "耳语", "喘息", "难耐", "酥软", "迷离", "忘情", "痴迷", "动情",
      "高潮", "娇喘", "娇啼", "渴望", "心猿", "荡漾", "缠绵", "痴缠", "投入", "呻吟"),
     "语气轻柔、语速放稳地朗读"),
    (("魅惑", "娇媚", "妩媚", "撩拨", "挑逗", "暧昧", "娇羞", "羞涩", "娇嗔", "撒娇",
      "顺从", "迎合", "宠溺", "怜爱"),
     "语气柔和、带一点笑意地朗读"),
    (("愤怒", "嗔怒", "羞恼", "命令", "霸道", "占有欲", "强硬", "斥责", "冷笑", "嘲讽",
      "嘲弄", "轻蔑", "抗拒", "挣扎", "不甘", "决绝", "屈辱", "羞辱"),
     "语气加重、态度坚定或冷淡地朗读"),
    (("悲伤", "低沉", "压抑", "抑郁", "难过", "失落", "委屈", "无奈", "哽咽", "哭泣",
      "叹息", "绝望", "麻木", "木然", "呆滞", "失神", "愧疚", "心疼"),
     "语气沉静、克制地朗读"),
    (("急切", "急促", "激动", "兴奋", "惊讶", "惊呼", "慌乱", "忐忑", "紧张", "焦躁",
      "惊恐", "恐惧", "不安", "焦急", "亢奋", "失控", "爆发"),
     "语气略紧、吐字利落地朗读"),
    (("赞叹", "惊艳", "高兴", "欢快", "轻松", "俏皮", "爽朗", "调侃", "得意", "自信",
      "温馨", "欢悦", "愉悦", "明快", "闲适", "陶醉", "沉醉", "迷恋", "自然", "随意", "大方", "笑声"),
     "语气明快、自然带一点笑意地朗读"),
    (("温柔", "深情", "关切", "体贴", "平静", "平淡", "叙述", "沉稳", "冷静", "克制",
      "隐忍", "慵懒", "沉吟", "低落"),
     "语气柔和自然、平稳地朗读"),
]
_VOICE_LOCK = "始终用同一个说话人的原音色、原音高，语速均匀稳定、吐字清楚；只通过语气强弱表达情绪，不变声、不加速、不拖腔；"


def build_instruct(emotion: str) -> str:
    """情绪词 → 给 Qwen3-TTS 1.7B 的自然语言朗读指令（受控分桶，保证音色不漂）。"""
    e = (emotion or config.DEFAULT_EMOTION).strip()
    style = "语气柔和自然、平稳地朗读"
    if e:
        for kws, s in _STYLE_RULES:
            if e in kws or any(k in e for k in kws):
                style = s
                break
    return f"{_VOICE_LOCK}{style}。"


class SpeechCppAdapter:
    label = "Qwen3-TTS 1.7B（speech.cpp）"

    @property
    def name(self) -> str:
        """引擎标识进缓存键（synth.voice_seed / seg_key / line_key）：带上当前模型文件名，
        换模型（Q8_0 ↔ Q4_K）后自动走新缓存重新合成，不会把旧模型生成的 wav 混进来。"""
        tag = Path(config.SPEECHCPP_MODEL).stem.lower().replace("qwen3-tts-12hz-", "")
        return f"qwen3_tts:{tag}"

    def __init__(self, base_url: str | None = None):
        self.base = (base_url or config.SPEECHCPP_BASE_URL).rstrip("/")
        self._model_id: str | None = None
        self._supports_instruct: bool | None = None

    # ---------- 服务探测 ----------
    def _model_info(self) -> dict:
        """GET /v1/models，取 synthesis 模型；结果缓存。"""
        if self._model_id is not None:
            return {"id": self._model_id}
        r = requests.get(self.base + "/v1/models", timeout=5)
        if r.status_code != 200:
            raise TTSError(f"/v1/models 返回 {r.status_code}: {r.text[:200]}")
        data = r.json()
        arr = data.get("data") if isinstance(data, dict) else data
        syn = None
        if isinstance(data, dict):
            for k in ("synthesis", "models"):
                v = data.get(k)
                if isinstance(v, dict):
                    syn = v
                    break
                if isinstance(v, list) and v:
                    syn = v[0]
                    break
        if syn is None and isinstance(arr, list) and arr:
            syn = arr[0]
        if syn is None and isinstance(data, dict):
            syn = data
        self._model_id = str((syn or {}).get("id") or (syn or {}).get("name") or "qwen3-tts")
        return {"id": self._model_id}

    def health(self) -> tuple[bool, dict]:
        try:
            r = requests.get(self.base + "/health", timeout=2.5)
            if r.status_code == 200:
                info = r.json() if r.text.strip().startswith("{") else {"status": r.text.strip()}
                try:
                    info = dict(info)
                    info["model"] = self._model_info().get("id")
                except Exception:
                    pass
                return True, info
        except Exception:
            pass
        return False, {}

    def voices(self) -> list[dict]:
        # 页面上只显示中文描述；英文 id 只在内部传给 speech.cpp
        return [{"id": k, "label": d[0], "gender": d[1]} for k, d in config.QWEN3_SPEAKERS.items()]

    def model_caps(self) -> dict:
        """读取 /v1/models 真实能力声明，判断模型是否接受样板音频/说话人嵌入等样本驱动条件。"""
        try:
            r = requests.get(self.base + "/v1/models", timeout=3)
            data = (r.json() or {}).get("data") or []
            if not data:
                return {"ok": False, "error": "模型列表为空"}
            m = data[0]
            sp = m.get("speech") or {}
            opts = [str(o.get("name") or "") for o in (sp.get("options") or [])]
            voice_files = bool(sp.get("voice_files"))
            voice_recordings = bool(sp.get("voice_recordings"))
            has_audio_input_opt = any(k in opts for k in ("ref_audio", "reference_audio", "audio", "voice_file", "reference"))
            return {
                "ok": True,
                "model_id": str(m.get("id") or ""),
                "finetune": str(sp.get("finetune") or ""),
                "voice_files": voice_files,
                "voice_recordings": voice_recordings,
                "sample_driven": bool(voice_files or voice_recordings or has_audio_input_opt),
                "supports_instructions": "instructions" in opts,
                "options": opts,
                "voices": [str(v.get("name") or "") for v in (sp.get("voices") or [])],
                "note": "voice_files=模型接受参考录音/声音文件；voice_recordings=接受参考录音；options 为模型实际声明的请求参数",
            }
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # ---------- 合成 ----------
    def _allow_instruct(self) -> bool:
        mode = config.SPEECHCPP_INSTRUCTIONS
        if mode == "1":
            return True
        if mode == "0":
            return False
        if self._supports_instruct is None:
            try:
                mid = self._model_info()["id"].lower()
            except Exception:
                mid = ""
            self._supports_instruct = "1.7b" in mid
        return self._supports_instruct

    @staticmethod
    def max_seconds_for(text: str) -> float:
        """单段音频时长上限（秒）：只兜底模型跑飞，不限制正常长句。
        实测正常语速约 0.2~0.35 秒/字；按最长 0.55 秒/字留余量。
        800 字 → 441 秒；speech.cpp 的 max_seconds 选项硬上限为 655.36 秒，应用侧 clamp 到 650 秒。
        手动试听/测试固定 60 秒，由调用方显式传 overrides，不改变长章合成分段口径。"""
        est = max(2.5, 1.0 + 0.55 * len(text or ""))
        return round(min(config.TTS_MAX_SECONDS_LIMIT, est), 1)

    def synth(self, text: str, voice: str, emotion: str, seed: int | None = None,
              overrides: dict | None = None, ctl=None, log_tag: str = "") -> bytes:
        payload = {
            "input": text,
            "voice": voice.lower(),          # speech.cpp 的说话人名是小写：serena / vivian / ...
            "response_format": "wav",
            "language": config.QWEN3_LANG_CODE,
            # 固定采样口径；只允许这几个数值键，不传 ref_audio/speed，也不发送 code_predictor
            "temperature": config.TTS_FIXED_TEMPERATURE,
            "top_p": config.TTS_FIXED_TOP_P,
            "top_k": config.TTS_FIXED_TOP_K,
            "repetition_penalty": config.TTS_FIXED_REPETITION_PENALTY,
            "max_seconds": self.max_seconds_for(text),
        }
        # 试听/筛选允许显式固定采样参数，但只接受这些数值键，绝不透传 ref_audio/speed 等样本驱动字段
        if overrides:
            allowed = {"temperature", "top_p", "top_k", "repetition_penalty", "max_seconds"}
            for key, val in overrides.items():
                if key in allowed and val is not None:
                    payload[key] = val
        if seed is not None:
            payload["seed"] = int(seed)
        if self._allow_instruct():
            ins = build_instruct(emotion)
            if ins:
                payload["instructions"] = ins
        try:
            status, data = _post_http(self.base, "/v1/audio/speech", json_body=payload,
                                      timeout=config.TTS_TIMEOUT, ctl=ctl, what="speech.cpp")
        except TTSAborted:
            raise
        except TTSError:
            raise
        if status != 200:
            raise TTSError(f"speech.cpp 返回 {status}: {data[:300].decode('utf-8', 'replace')}")
        if data[:4] != b"RIFF":
            raise TTSError(f"speech.cpp 返回的不是 WAV（前 40 字节: {data[:40]!r}）")
        return data


# ---------------------------------------------------------------- GPT-SoVITS 音色克隆适配器


def _wav_concat(chunks: list[bytes]) -> bytes:
    """把多段 WAV 拼成一段：统一到第一段的声道/位深/采样率，按 PCM 帧拼接。"""
    if len(chunks) == 1:
        return chunks[0]
    parsed = []
    for data in chunks:
        with wave.open(io.BytesIO(data), "rb") as w:
            parsed.append((w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())))
    ch, sw, sr, _ = parsed[0]
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(sw)
        w.setframerate(sr)
        for c, s, r, frames in parsed:
            if (c, s, r) != (ch, sw, sr):
                import audioop  # Python 3.11 可用；不同采样率时才需要重采样
                if c != ch:
                    frames = audioop.tomono(frames, s, 0.5, 0.5) if ch == 1 else audioop.tostereo(frames, s, 1, 1)
                if s != sw:
                    frames = audioop.lin2lin(frames, s, sw)
                if r != sr:
                    frames, _ = audioop.ratecv(frames, sw, ch, r, sr, None)
            w.writeframes(frames)
    return out.getvalue()


class GPTSoVITSAdapter:
    """样本克隆引擎：通过 I:\\novel_reader_lite\\GPT-SoVITS\\api.py 常驻服务合成，输出 WAV。

    生产路径（无 overrides）：参数读 config.SOVITS_*；调用方传入 seed（全书固定种子）时也原样送 api.py→torch.manual_seed，
    与种子试听同口径，保证同一条/同章节重合成不换嗓。
    请求级覆盖（种子试听 / GPT 专用批量找种子用，不改生产默认配置）：
      - 采样参数：top_k / top_p / temperature / speed / sample_steps / cfg_rate
      - 参考音频/文本/语言：refer_wav_path / prompt_text / prompt_language / text_language / cut_punc
      - 随机种子：overrides["seed"]（或 send_seed=True 时取 seed 入参）→ api.py 请求级 seed 字段
    """

    label = "GPT-SoVITS 音色克隆（v2ProPlus）"

    @property
    def name(self) -> str:
        tag = Path(config.SOVITS_VITS_MODEL).stem.lower()
        return f"sovits:{tag}"

    def __init__(self, base_url: str | None = None):
        self.base = (base_url or config.SOVITS_BASE_URL).rstrip("/")
        self._ref_wav: Path | None = None

    def health(self) -> tuple[bool, dict]:
        try:
            r = requests.get(self.base + "/health", timeout=2.5)
            if r.status_code == 200:
                info = r.json() if r.text.strip().startswith("{") else {"status": r.text.strip()}
                return True, info
        except Exception:
            pass
        return False, {}

    def voices(self) -> list[dict]:
        return config.clone_voice_options()

    def model_caps(self) -> dict:
        return {
            "ok": True,
            "model_id": Path(config.SOVITS_VITS_MODEL).stem,
            "finetune": "样本克隆",
            "voice_files": True,
            "voice_recordings": True,
            "sample_driven": True,
            "supports_instructions": False,
            "options": ["refer_wav_path", "prompt_text", "prompt_language", "text_language",
                        "top_k", "top_p", "temperature", "speed", "sample_steps", "cfg_rate", "seed"],
        }

    @staticmethod
    def max_seconds_for(text: str) -> float:
        return SpeechCppAdapter.max_seconds_for(text)

    def _ensure_ref_wav(self, voice: str) -> Path:
        """生产音色直接对应样本目录中的音频，按源文件哈希缓存转码结果。"""
        rel = config.clone_voice_rel(voice)
        if not rel:
            raise TTSError(f"不支持的样本音色：{voice}")
        src = config.SAMPLE_DIR / rel
        if not src.is_file():
            raise TTSError(f"找不到克隆参考音频：{src}")
        # 缓存名取源文件内容 sha1 前 16 位：同名文件被替换内容后自动改用新缓存，不会误用旧转码结果
        digest = hashlib.sha1(src.read_bytes()).hexdigest()[:16]
        dst = config.ROOT / ".cache" / "sovits_refs" / f"ref_{digest}.wav"
        if dst.is_file() and dst.stat().st_size > 44:
            self._ref_wav = dst
            return dst
        ffmpeg = str(config.SOVITS_FFMPEG) if config.SOVITS_FFMPEG.is_file() else config.ffmpeg_path()
        if not ffmpeg:
            raise TTSError("找不到 ffmpeg，无法把克隆参考音频转换为 WAV")
        dst.parent.mkdir(parents=True, exist_ok=True)
        # 先写线程独占临时文件再原子替换：并发首次合成同一新样本时不会两个 ffmpeg 写同一个目标文件
        tmp = dst.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp.wav")
        try:
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(src),
                            "-ar", "24000", "-ac", "1", str(tmp)], check=True, capture_output=True)
            os.replace(tmp, dst)
        except subprocess.CalledProcessError as e:
            tmp.unlink(missing_ok=True)
            raise TTSError(f"参考音频转码失败: {e.stderr.decode('utf-8', 'replace')[:200]}") from e
        except OSError as e:
            tmp.unlink(missing_ok=True)
            raise TTSError(f"参考音频缓存写入失败: {e}") from e
        self._ref_wav = dst
        return dst

    @staticmethod
    def _split_text(text: str) -> list[str]:
        """程序切段是唯一切段路径：单条已按非空白字符数 ≤160 切好，整条送合成；
        这里仅用同一非空白口径做 170 字硬上限兜底，空白不占额度、不会触发二次拆段。"""
        return split_gpt_natural(text, max(60, config.SOVITS_MAX_CHARS))

    def synth(self, text: str, voice: str, emotion: str, seed: int | None = None,
              overrides: dict | None = None, ctl=None, log_tag: str = "") -> bytes:
        # GPT 批量找种子传 refer_wav_path 覆盖参考音频（WAV 与本书当前音色同源，走 GPT 独立缓存），此处直接用覆盖路径
        if overrides and overrides.get("refer_wav_path"):
            ref_wav = Path(str(overrides["refer_wav_path"]))
        else:
            ref_wav = self._ensure_ref_wav(voice)
        params = {
            "top_k": config.SOVITS_TOP_K,
            "top_p": config.SOVITS_TOP_P,
            "temperature": config.SOVITS_TEMPERATURE,
            "speed": config.SOVITS_SPEED,
            "sample_steps": config.SOVITS_SAMPLE_STEPS,
            "if_sr": config.SOVITS_IF_SR,
            "cfg_rate": config.SOVITS_CFG_RATE,
        }
        if overrides:
            for key in ("top_k", "top_p", "temperature", "speed", "sample_steps", "cfg_rate"):
                if key in overrides and overrides[key] is not None:
                    params[key] = overrides[key]
        # 请求级参考音频/文本/语言覆盖：GPT 找种子传所选样本与输入文本；正式合成传本书锁定条件（0.92/0.98/50 + 参考文本）
        ref_path = str(ref_wav)
        prompt_text = config.SOVITS_REF_TEXT
        prompt_language = config.SOVITS_REF_LANGUAGE
        text_language = config.SOVITS_TEXT_LANGUAGE
        cut_punc = config.SOVITS_CUT_PUNC
        send_seed: int | None = int(seed) if seed is not None else None
        if overrides:
            if overrides.get("refer_wav_path"):
                ref_path = str(overrides["refer_wav_path"])
            if overrides.get("prompt_text") is not None:
                prompt_text = str(overrides["prompt_text"])
            if overrides.get("prompt_language"):
                prompt_language = str(overrides["prompt_language"])
            if overrides.get("text_language"):
                text_language = str(overrides["text_language"])
            if overrides.get("cut_punc") is not None:
                cut_punc = str(overrides["cut_punc"])
            if overrides.get("send_seed") and seed is not None:
                send_seed = int(seed)
            elif overrides.get("seed") is not None:
                send_seed = int(overrides["seed"])
        chunks: list[bytes] = []
        for seg in self._split_text(text):
            payload = {
                "refer_wav_path": ref_path,
                "prompt_text": prompt_text,
                "prompt_language": prompt_language,
                "text": seg,
                "text_language": text_language,
                "cut_punc": cut_punc,
                **params,
            }
            if send_seed is not None:
                payload["seed"] = send_seed   # 生产与试听统一把全书 seed 送 api.py→torch.manual_seed；只有未传 seed 时才不带
            status, data = _post_http(self.base, "/", json_body=payload,
                                      timeout=config.SOVITS_TIMEOUT, ctl=ctl, what="GPT-SoVITS")
            if status != 200:
                raise TTSError(f"GPT-SoVITS 返回 {status}: {data[:300].decode('utf-8', 'replace')}")
            if data[:4] != b"RIFF":
                raise TTSError(f"GPT-SoVITS 返回的不是 WAV（前 40 字节: {data[:40]!r}）")
            chunks.append(data)
        if not chunks:
            raise TTSError("GPT-SoVITS 输入文本为空")
        return _wav_concat(chunks)


# ---------------------------------------------------------------- ChatTTS 适配器（本地 ChatTTS-ui 服务）


class ChatTTSAdapter:
    """ChatTTS-ui 常驻服务适配器：POST /tts 取 wav=1 返回的 WAV（默认 24kHz 单声道）。

    - 音色：speaker 目录下的预训练说话人向量（ChatTTS:<名>），不是短样本克隆；
    - 种子：text_seed 固定，全书同一 seed 保证条间腔调/采样一致；
    - 参数：默认跳过 refine_text，保持小说原文不被改写；超长文本按自然停顿二次切块后拼接。
    """

    label = "ChatTTS（多音色 · PyTorch）"

    @property
    def name(self) -> str:
        return "chattts:ui-py"

    def __init__(self, base_url: str | None = None):
        self.base = (base_url or config.CHATTTS_BASE_URL).rstrip("/")

    def health(self) -> tuple[bool, dict]:
        try:
            r = requests.get(self.base + "/health", timeout=2.5)
            if r.status_code == 200:
                info = r.json() if r.text.strip().startswith("{") else {"status": "ok"}
                return True, dict(info)
        except Exception:
            pass
        return False, {}

    def voices(self) -> list[dict]:
        return config.chattts_voice_options()

    def model_caps(self) -> dict:
        return {
            "ok": True,
            "model_id": "ChatTTS",
            "finetune": "官方预训练（无 SFT）",
            "voice_files": True,
            "voice_recordings": False,
            "sample_driven": False,
            "supports_instructions": False,
            "options": ["voice", "temperature", "top_p", "top_k", "repetition_penalty", "speed",
                        "skip_refine", "text_seed", "refine_max_new_token", "infer_max_new_token",
                        "infer_min_new_token", "refine_temperature", "refine_top_p", "refine_top_k",
                        "refine_repetition_penalty", "refine_min_new_token", "refine_prompt",
                        "use_decoder", "split_text", "max_split_batch", "preprocess",
                        "do_text_normalization", "do_homophone_replacement", "lang",
                        "is_stream", "stream_batch", "stream_speed", "pass_first_n_batches", "wav"],
        }

    @staticmethod
    def max_seconds_for(text: str) -> float:
        # ChatTTS-ui 输出上限由infer_max_new_token控制，此处仅沿用统一接口返回保守值
        return SpeechCppAdapter.max_seconds_for(text)

    @staticmethod
    def _split_text(text: str) -> list[str]:
        # 单条切段稿一般已在 160 字内；超限时按自然停顿再切，避免长输入触发 8GB 显存尾部爆显存
        return split_gpt_natural(text, max(60, config.CHATTTS_MAX_CHARS))

    @staticmethod
    def _locked_params(overrides: dict | None = None) -> dict:
        """ChatTTS 生成参数：默认取当前正式合成配置（.cache/chattts_formal.json 可覆盖），
        试听/筛选/独立页只允许按 config.CHATTTS_DEFAULTS 内的键覆盖并逐项校验。"""
        base = config.chattts_formal_params()
        if not overrides:
            return dict(base)
        return config.normalize_chattts_params(overrides)

    @staticmethod
    def formal_params() -> dict:
        """当前正式合成生效的 ChatTTS 参数（含独立页保存的覆盖）。"""
        return config.chattts_formal_params()

    def _interrupt_server(self) -> None:
        """调用 ChatTTS-ui /interrupt（chat.interrupt()）：让内核在下一个 token 检查点中止当前生成，立刻释放显存。"""
        try:
            r = requests.post(self.base + "/interrupt", timeout=3)
            if r.status_code == 200:
                log.info("已通知 ChatTTS 内核中断当前生成")
            else:
                log.warning(f"通知 ChatTTS 内核中断返回异常状态：HTTP {r.status_code}")
        except Exception as e:
            log.warning(f"通知 ChatTTS 内核中断失败：{type(e).__name__}: {e}")

    def _interrupt_async(self) -> None:
        # 在后台线程发出 /interrupt，不阻塞网页“停止”接口的返回
        threading.Thread(target=self._interrupt_server, daemon=True, name="chattts-interrupt").start()

    def _post_tts(self, payload: dict, ctl=None) -> bytes:
        status, data = _post_http(self.base, "/tts", form=payload, timeout=config.CHATTTS_TIMEOUT,
                                  ctl=ctl, on_cancel=self._interrupt_async, what="ChatTTS")
        if status != 200:
            raise TTSError(f"ChatTTS 返回 {status}: {data[:300].decode('utf-8', 'replace')}")
        if data[:4] != b"RIFF":
            raise TTSError(f"ChatTTS 返回的不是 WAV（前 80 字节: {data[:80]!r}）")
        return data

    def synth(self, text: str, voice: str, emotion: str, seed: int | None = None,
              overrides: dict | None = None, ctl=None, log_tag: str = "") -> bytes:
        raw_voice = config.chattts_voice_raw(voice)
        if not raw_voice or voice not in config.chattts_voice_map():
            raise TTSError(f"不支持的 ChatTTS 音色：{voice}")
        params = self._locked_params(overrides)
        chunks: list[bytes] = []
        segs = self._split_text(text)
        for si, seg in enumerate(segs):
            payload = {
                "text": seg,
                "voice": raw_voice,
                "custom_voice": 0,
                "wav": 1,
                **params,
            }
            if seed is not None:
                payload["text_seed"] = int(seed)
            # 只把段落编号带给 ChatTTS-ui：语音服务日志只打印编号，不打印正文和音色名
            tag = log_tag or ""
            if len(segs) > 1:
                part = f"分{si + 1}/{len(segs)}段"
                tag = f"{tag} {part}".strip() if tag else part
            payload["log_tag"] = tag
            chunks.append(self._post_tts(payload, ctl=ctl))
        if not chunks:
            raise TTSError("ChatTTS 输入文本为空")
        return _wav_concat(chunks)

    def synth_random_voice(self, text: str, voice_id: int, seed: int | None = None,
                           overrides: dict | None = None, save_speaker: int = 0,
                           ctl=None, log_tag: str = "随机音色试听") -> bytes:
        """随机音色试听：voice_id 不在 speaker/ 目录时，ChatTTS-ui 以 torch.manual_seed(voice_id)
        采样一组新的说话人向量；save_speaker=0 时不写 speaker/ 目录，避免污染主页面预置音色列表。
        整段一次合成（调用方保证文本不超过 CHATTTS_MAX_CHARS），不再分块拼接，保证与样板整段可对比。"""
        vid = int(voice_id)
        if vid < 0:
            raise TTSError(f"候选号不合法：{voice_id}")
        payload = {
            "text": text,
            "voice": str(vid),
            "custom_voice": 0,
            "wav": 1,
            "save_speaker": 1 if save_speaker else 0,
            "log_tag": log_tag or "",
            **self._locked_params(overrides),
        }
        if seed is not None:
            payload["text_seed"] = int(seed)
        return self._post_tts(payload, ctl=ctl)

    def save_speaker_vector(self, voice_id: int) -> dict:
        """把随机候选号的说话人向量落盘为 speaker/<voice_id>.csv（设为正式音色前调用）。"""
        vid = int(voice_id)
        try:
            r = requests.post(self.base + "/speaker/save", data={"seed": str(vid)}, timeout=120)
        except Exception as e:
            raise TTSError(f"ChatTTS 服务请求失败: {type(e).__name__}: {e}") from e
        if r.status_code == 404:
            raise TTSError("ChatTTS 服务还是旧进程，未加载 /speaker/save 接口：请先通过网页重启语音服务后再设为本书音色")
        try:
            d = r.json()
        except Exception:
            d = {}
        if r.status_code != 200 or not isinstance(d, dict) or d.get("code") != 0:
            raise TTSError(f"保存音色向量失败: HTTP {r.status_code} {str(d)[:200]}")
        return d


def get_adapter():
    """按当前引擎配置返回 TTS 适配器；各引擎接口一致，缓存键由 adapter.name 隔离。"""
    eng = config.tts_engine()
    if eng == "sovits":
        return GPTSoVITSAdapter()
    if eng == "chattts":
        return ChatTTSAdapter()
    return SpeechCppAdapter()