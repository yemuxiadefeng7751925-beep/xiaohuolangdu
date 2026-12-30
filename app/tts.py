"""Qwen3-TTS GGUF 适配器：走 speech.cpp 的 `speech serve`（OpenAI 兼容 POST /v1/audio/speech，默认 :9967）。
权重是 Q8_0/Q4_K 的 GGUF（见 config.SPEECHCPP_MODEL_DIR），Vulkan 后端。
全书只用一个音色，逐条发送情绪指令（instructions）——1.7B 支持 instructions，0.6B 不接受（服务端会 400）。"""
import requests

from pathlib import Path

from . import config


class TTSError(RuntimeError):
    pass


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
              overrides: dict | None = None) -> bytes:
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
            r = requests.post(self.base + "/v1/audio/speech", json=payload, timeout=config.TTS_TIMEOUT)
        except Exception as e:
            raise TTSError(f"speech.cpp 服务请求失败: {type(e).__name__}: {e}") from e
        if r.status_code != 200:
            raise TTSError(f"speech.cpp 返回 {r.status_code}: {r.text[:300]}")
        data = r.content
        if data[:4] != b"RIFF":
            raise TTSError(f"speech.cpp 返回的不是 WAV（前 40 字节: {data[:40]!r}）")
        return data


def get_adapter() -> SpeechCppAdapter:
    return SpeechCppAdapter()