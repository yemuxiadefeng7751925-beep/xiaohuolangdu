"""Qwen3-TTS GGUF 适配器：走 speech.cpp 的 `speech serve`（OpenAI 兼容 POST /v1/audio/speech，默认 :9967）。
权重是 Q8_0/Q4_K 的 GGUF（见 config.SPEECHCPP_MODEL_DIR），Vulkan 后端。
全书只用一个音色，逐条发送情绪指令（instructions）——1.7B 支持 instructions，0.6B 不接受（服务端会 400）。"""
import requests

from . import config


class TTSError(RuntimeError):
    pass


# 少数情绪词直接靠字面会读出怪腔，换成更明确的口语化指令
_EMOTION_HINT = {
    "气声": "用轻柔的气声、压低声音朗读。",
    "沙哑": "用沙哑低沉的嗓音朗读。",
    "笑声": "带着笑意朗读。",
    "哭泣": "带着哭腔、哽咽地朗读。",
    "哽咽": "带着哽咽的语气朗读。",
    "耳语": "像耳语一样轻声朗读。",
    "叹息": "带着叹息的语气朗读。",
    "喘息": "带着喘息、气息不稳的语气朗读。",
    "冷笑": "带着冷笑、轻蔑的语气朗读。",
    "嘲弄": "带着嘲弄的语气朗读。",
}


def build_instruct(emotion: str) -> str:
    """情绪词 → 给 Qwen3-TTS 1.7B 的自然语言朗读指令。"""
    e = (emotion or config.DEFAULT_EMOTION).strip()
    if e in _EMOTION_HINT:
        return _EMOTION_HINT[e]
    if e == config.DEFAULT_EMOTION:
        return "用平静自然的语气朗读，吐字清晰。"
    return f"用{e}的语气和情绪朗读这段话。"


class SpeechCppAdapter:
    name = "qwen3_tts"
    label = "Qwen3-TTS 1.7B（speech.cpp）"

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
        实测正常语速约 0.2~0.35 秒/字；正常 55 字句最长约 18s，这里给 1.0 + 0.55×字数。"""
        return round(max(2.5, 1.0 + 0.55 * len(text or "")), 1)

    def synth(self, text: str, voice: str, emotion: str, seed: int | None = None) -> bytes:
        payload = {
            "input": text,
            "voice": voice.lower(),          # speech.cpp 的说话人名是小写：serena / vivian / ...
            "response_format": "wav",
            "language": config.QWEN3_LANG_CODE,
            "max_seconds": self.max_seconds_for(text),
        }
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