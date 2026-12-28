"""集中配置（单音色情感朗读版）。全部可用同名环境变量覆盖；路径相对项目根目录 I:\\novel_reader_lite。

一条链路：TXT/EPUB → 按章分块 → 35B 逐块标情绪（只标 text + emotion）
        → speech.cpp 的 Qwen3-TTS 1.7B（单个音色 + 情绪指令）逐句合成
        → ffmpeg 按章拼接 → out/<书名>_<章节范围>.m4b / .mp3
语音模型与引擎沿用 I:\\novel_reader 里的那一份（不重复占盘），可用环境变量指到别处。
"""
import os
import shutil
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


ROOT = Path(__file__).resolve().parent.parent
WORK_DIR = ROOT / "work"
OUT_DIR = ROOT / "out"
LOGS_DIR = ROOT / "logs"
BOOKS_DIR = ROOT / "books"

# 书库扫描目录（分号分隔），只读不改
LIBRARY_DIRS = [
    Path(p) for p in _env("NR_LIBRARY_DIRS", r"I:\sekuquanshuzhishiku\docs\色酷全书").split(";")
    if p.strip()
]
SUPPORTED_EXTS = {".txt", ".epub"}

# ---------------- 情绪标注：模型服务（llama-server，OpenAI 兼容）----------------
LLM_BASE_URL = _env("LLM_BASE_URL", "http://127.0.0.1:8686/v1")
LLM_API_KEY = _env("LLM_API_KEY", "not-needed")
LLM_MODEL = _env("LLM_MODEL", "auto")
LLM_TEMPERATURE = float(_env("LLM_TEMPERATURE", "0.25"))
LLM_TOP_P = float(_env("LLM_TOP_P", "0.8"))
LLM_MAX_TOKENS = int(_env("LLM_MAX_TOKENS", "2048"))
LLM_TIMEOUT = int(_env("LLM_TIMEOUT", "900"))
ENABLE_THINKING = _env("ENABLE_THINKING", "0") == "1"   # Qwen3.6 默认思考会耗光额度，必须关

# 35B 情绪标注模型的进程管理：引擎/模型沿用 F 盘那一份
LLM_SERVER_EXE = _env("LLM_SERVER_EXE", r"F:\llama-b9686-bin-win-cuda-12.4-x64\llama-server.exe")
LLM_MODEL_PATH = _env(
    "LLM_MODEL_PATH",
    r"F:\AI-Models\Huihui-Qwen3.6-35B-A3B-abliterated-MTP-Q3_K\Huihui-Qwen3.6-35B-A3B-abliterated-ggml-model-Q3_K.gguf",
)
LLM_MODEL_DIRS = [p for p in _env("LLM_MODEL_DIRS", r"F:\AI-Models").split(";") if p.strip()]
LLM_SERVER_ARGS = _env(
    "LLM_SERVER_ARGS",
    "-np 1 -fa on --jinja --load-mode none --fit on --fit-target 2393 --fit-ctx 32768",
)
LLM_MTP_ARGS = _env("LLM_MTP_ARGS", "--spec-type draft-mtp --spec-draft-n-max 2")
LLM_START_TIMEOUT = int(_env("LLM_START_TIMEOUT", "300"))
LLM_CTX = int(_env("LLM_CTX", "32768"))

# ---------------- 分块：每块送给模型的原文汉字数 ----------------
BLOCK_MIN = 250
BLOCK_TARGET = int(_env("BLOCK_TARGET", "600"))
BLOCK_MAX = int(_env("BLOCK_MAX", "800"))
SCRIPT_MAX_RETRIES = int(_env("SCRIPT_MAX_RETRIES", "2"))
MIN_COVERAGE = float(_env("MIN_COVERAGE", "0.85"))
MAX_COVERAGE = float(_env("MAX_COVERAGE", "1.15"))
DEFAULT_EMOTION = "平静"
EMOTIONS = (
    "平静", "温柔", "低沉", "悲伤", "愤怒", "激动", "急促", "惊讶", "恐惧", "高兴", "压抑", "慵懒",
    "哭泣", "笑声", "嘲弄", "冷淡", "焦急", "不安", "委屈", "倔强", "无奈", "宠溺", "怜爱", "深情",
    "得意", "调侃", "命令", "哀求", "哽咽", "叹息", "沉吟", "耳语", "暧昧", "魅惑", "娇媚", "娇羞",
    "挑逗", "撩拨", "轻佻", "痴迷", "迷离", "动情", "难耐", "渴望", "喘息", "沙哑", "气声", "克制",
    "隐忍", "占有欲", "霸道", "顺从", "迎合", "羞恼", "嗔怒", "冷笑", "嘲讽", "羞辱", "难堪", "屈辱",
    "抗拒", "挣扎", "惊恐", "绝望", "麻木", "冷漠", "决绝", "不甘",
)

# ---------------- 语音：单个音色 + 情绪指令（speech.cpp 的 speech serve）----------------
# 引擎与 GGUF 权重沿用旧项目里的那一份（省 2.3G 空间）；删了旧项目就把这两个变量指过去
LEGACY_ROOT = Path(_env("NR_LEGACY_ROOT", r"I:\novel_reader"))
SPEECHCPP_EXE = Path(_env("SPEECHCPP_EXE", str(LEGACY_ROOT / "vendor" / "speech_cpp" / "speech.exe")))
SPEECHCPP_MODEL_DIR = Path(_env("SPEECHCPP_MODEL_DIR", str(LEGACY_ROOT / "models" / "speechcpp")))
SPEECHCPP_MODEL_LABELS = {
    "Qwen3-TTS-12Hz-1.7B-CustomVoice-Q8_0.gguf": "1.7B Q8_0 · 质量优先（2.2GB，支持情绪）",
    "Qwen3-TTS-12Hz-1.7B-CustomVoice-Q4_K.gguf": "1.7B Q4_K · 速度优先（1.3GB，支持情绪）",
    "Qwen3-TTS-12Hz-0.6B-CustomVoice-Q8_0.gguf": "0.6B Q8_0 · 小模型（1.2GB，不支持情绪）",
}
SPEECHCPP_MODEL = _env("SPEECHCPP_MODEL", "Qwen3-TTS-12Hz-1.7B-CustomVoice-Q8_0.gguf")
SPEECHCPP_BASE_URL = _env("SPEECHCPP_BASE_URL", "http://127.0.0.1:9967")
QWEN3_LANG_CODE = _env("QWEN3_LANG_CODE", "zh")
SPEECHCPP_INSTRUCTIONS = _env("SPEECHCPP_INSTRUCTIONS", "auto")  # auto=只有 1.7B 发情绪指令；1=总是发；0=不发
TTS_START_TIMEOUT = int(_env("TTS_START_TIMEOUT", "120"))
TTS_TIMEOUT = int(_env("TTS_TIMEOUT", "1800"))
TTS_MAX_CHARS = int(_env("TTS_MAX_CHARS", "55"))
TTS_SAMPLE_RATE = 24000
TTS_RETRIES = int(_env("TTS_RETRIES", "2"))
TTS_MIN_FREE_VRAM_MB = int(_env("TTS_MIN_FREE_VRAM_MB", "2600"))

# 预置音色（CustomVoice 9 个）；全书从第一个字到最后一个字只用其中一个
# 默认 Serena：温暖柔和的年轻女声，语速约 5 字/秒
VOICE_DEFAULT = _env("VOICE", "Serena")
QWEN3_SPEAKERS = {
    "Serena": ("温暖柔和的女声", "女"),
    "Vivian": ("明亮清脆的女声", "女"),
    "Uncle_Fu": ("低沉醇厚的男声", "男"),
    "Dylan": ("清朗的年轻男声", "男"),
    "Eric": ("活泼的年轻男声", "男"),
    "Ryan": ("沉稳的男声", "男"),
    "Aiden": ("阳光的男声", "男"),
    "Ono_Anna": ("轻快活泼的女声", "女"),
    "Sohee": ("温柔甜美的女声", "女"),
}

# 句间停顿（毫秒）
EMOTION_GAP_MS = 180      # 同一行切成多段时的段间停顿
LINE_GAP_MS = {"平静": 220, "叹息": 320, "哽咽": 340, "哭泣": 320, "笑声": 120, "激动": 180, "愤怒": 180,
               "急促": 120, "耳语": 260, "低沉": 280}
CHAPTER_LEAD_MS = 400
CHAPTER_TAIL_MS = 700

# ---------------- 输出 ----------------
M4B_BITRATE = _env("M4B_BITRATE", "64k")
MP3_BITRATE = _env("MP3_BITRATE", "64k")
AUDIOBOOK_ARTIST = "本地朗读"
FFMPEG_CANDIDATES = [
    os.environ.get("FFMPEG", ""),
    r"D:\Subtitle Edit\ffmpeg\ffmpeg.exe",
    r"H:\ShareX\ffmpeg.exe",
    r"D:\FormatFactory\ffmpeg.exe",
    r"D:\PotPlayer\Engine\Faster-Whisper-XXL\ffmpeg.exe",
]


def ffmpeg_path() -> str | None:
    for c in FFMPEG_CANDIDATES:
        if c and Path(c).is_file():
            return c
    return shutil.which("ffmpeg")


# ---------------- Web ----------------
WEB_HOST = _env("WEB_HOST", "127.0.0.1")
WEB_PORT = int(_env("WEB_PORT", "8503"))


def ensure_dirs() -> None:
    for d in (WORK_DIR, OUT_DIR, LOGS_DIR, BOOKS_DIR):
        d.mkdir(parents=True, exist_ok=True)