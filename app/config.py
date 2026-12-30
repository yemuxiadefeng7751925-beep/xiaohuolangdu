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
# 已合成语音的成品目录：out\已合成语音\<书名>\（封装后的 M4B/MP3 也放这里，每本小说一个独立目录）
SYNTH_OUT_DIR = OUT_DIR / "已合成语音"
PLAYLIST_NAME = "合成章节.m3u8"
LOGS_DIR = ROOT / "logs"
BOOKS_DIR = ROOT / "books"

# 书库扫描目录（分号分隔），只读不改
LIBRARY_DIRS = [
    Path(p) for p in _env("NR_LIBRARY_DIRS", r"I:\sekuquanshuzhishiku\docs").split(";")
    if p.strip()
]
SUPPORTED_EXTS = {".txt", ".epub", ".chm"}

# ---------------- CHM 解析：7-Zip 解包文字页到 .cache\chm 缓存（只解一次，按文件大小+修改时间校验）----------------
CHM_7Z = _env("CHM_7Z", r"C:\Program Files\7-Zip\7z.exe")
CHM_CACHE_DIR = Path(_env("CHM_CACHE_DIR", str(ROOT / ".cache" / "chm")))
CHM_EXTRACT_TIMEOUT = int(_env("CHM_EXTRACT_TIMEOUT", "1800"))   # 7-Zip 解包超时（秒）

# ---------------- 情绪标注：模型服务（llama-server，OpenAI 兼容）----------------
LLM_BASE_URL = _env("LLM_BASE_URL", "http://127.0.0.1:8686/v1")
LLM_API_KEY = _env("LLM_API_KEY", "not-needed")
LLM_MODEL = _env("LLM_MODEL", "auto")
LLM_TEMPERATURE = float(_env("LLM_TEMPERATURE", "0.25"))
LLM_TOP_P = float(_env("LLM_TOP_P", "0.8"))
LLM_MAX_TOKENS = int(_env("LLM_MAX_TOKENS", "4096"))
LLM_TIMEOUT = int(_env("LLM_TIMEOUT", "900"))
ENABLE_THINKING = _env("ENABLE_THINKING", "0") == "1"   # Qwen3.6 默认思考会耗光额度，必须关

# 35B 情绪标注模型的进程管理：引擎/模型沿用 F 盘那一份
LLM_SERVER_EXE = _env("LLM_SERVER_EXE", r"F:\llama-b9686-bin-win-cuda-12.4-x64\llama-server.exe")
LLM_MODEL_PATH = _env(
    "LLM_MODEL_PATH",
    r"F:\AI-Models\Huihui-Qwen3.5-9B-abliterated.Q4_K_M\Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf",
)
LLM_MODEL_DIRS = [p for p in _env("LLM_MODEL_DIRS", r"F:\AI-Models").split(";") if p.strip()]
# 网页上“标注模型”下拉框的选择持久化到这里，不用改环境变量或配置；下次启动/标注任务自动沿用
LLM_SELECTED_FILE = Path(_env("LLM_SELECTED_FILE", str(ROOT / ".cache" / "llm_selected.json")))
# 下拉框显示名（未知模型回退为文件名）
LLM_MODEL_LABELS = {
    "DeepSeek-V4-Pro-Qwen3.5-9B-UNCENSORED-heretic.Q4_K_M.gguf": "DeepSeek-V4-Pro 9B · Q4_K_M（5.5GB · 去审查 · 推荐）",
    "Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf": "Huihui Qwen3.5 9B · Q4_K_M（5.4GB · 去审查）",
    "Huihui-Qwen3.6-35B-A3B-abliterated-ggml-model-Q3_K.gguf": "Huihui Qwen3.6 35B-A3B · Q3_K（16GB · MTP）",
    "Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive-Q2_K_P.gguf": "Qwen3.6 35B-A3B · Q2_K_P（14GB · 去审查）",
    "Qwen3.5-0.8B-Q8_0.gguf": "Qwen3.5 0.8B · Q8_0（795MB · 草稿/测试）",
    "Qwen3.5-0.8B-Q4_K_M.gguf": "Qwen3.5 0.8B · Q4_K_M（524MB · 草稿/测试）",
}
# 公共引擎参数；按模型类型自动追加两组参数之一（见 modelctl.llm_model_mode / llm_extra_args）：
#   - 35B-A3B 且路径含 mtp：LLM_MTP_ARGS，原生 MTP 投机 + 保留 2.4G 显存余量
#   - 普通 dense 模型（如 Qwen3.5-9B / DeepSeek-V4-Pro 9B）：LLM_DENSE_ARGS，固定 8K 上下文 + 留 700M 余量 + ngram 投机（无需额外模型）
# -cram 16384：提示词缓存放主机内存，上限从默认 8192 MiB 调到 16384 MiB（减少“缓存已满，删除最旧一条”的淘汰）
LLM_SERVER_ARGS = _env(
    "LLM_SERVER_ARGS",
    "-np 1 -fa on --jinja --load-mode none -cram 16384",
)
LLM_MTP_ARGS = _env(
    "LLM_MTP_ARGS",
    "--fit on --fit-target 2393 --fit-ctx 8192 --spec-type draft-mtp --spec-draft-n-max 4",
)
LLM_DENSE_ARGS = _env(
    "LLM_DENSE_ARGS",
    "--fit on --fit-target 700 -c 8192 --spec-type ngram-simple --spec-ngram-simple-size-n 4 --spec-ngram-simple-size-m 32",
)
LLM_START_TIMEOUT = int(_env("LLM_START_TIMEOUT", "300"))
LLM_CTX = int(_env("LLM_CTX", "8192"))

# ---------------- 分块：每块送给模型的原文汉字数 ----------------
# 1000 字测试挡位：500~1000 字一个标注块，目标 1000 字；整条送 TTS，减少碎片带来的音色/语速跳变
BLOCK_MIN = int(_env("BLOCK_MIN", "500"))
BLOCK_TARGET = int(_env("BLOCK_TARGET", "1000"))
BLOCK_MAX = int(_env("BLOCK_MAX", "1000"))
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
SPEECHCPP_INSTRUCTIONS = _env("SPEECHCPP_INSTRUCTIONS", "0")  # 0=锁死预置音色，不发情绪指令；避免 instructions 改音高/语速/性别
TTS_START_TIMEOUT = int(_env("TTS_START_TIMEOUT", "120"))
TTS_TIMEOUT = int(_env("TTS_TIMEOUT", "1800"))
TTS_MAX_CHARS = int(_env("TTS_MAX_CHARS", "1000"))
# 标注后处理相邻条合并上限：与 TTS_MAX_CHARS 对齐，保证 1000 字条不会在合成阶段被再次拆碎
NORMALIZE_MERGE_MAX = int(_env("NORMALIZE_MERGE_MAX", str(TTS_MAX_CHARS)))
# 引擎 max_seconds 选项上限 655.36 秒；应用侧留出余量，1000 字按公式为 551 秒
TTS_MAX_SECONDS_LIMIT = float(_env("TTS_MAX_SECONDS_LIMIT", "650"))
TTS_SAMPLE_RATE = 24000
TTS_RETRIES = int(_env("TTS_RETRIES", "2"))
# 单段触及时长上限（模型拖音/跑飞被 speech.cpp 硬截断）时，仅改文本重试，seed 始终固定
TTS_TRUNC_RETRIES = int(_env("TTS_TRUNC_RETRIES", "2"))
# 手动生成/全书合成固定采样口径（不传 ref_audio/speed；code_predictor 保持 speech.cpp 默认）
TTS_FIXED_TEMPERATURE = float(_env("TTS_FIXED_TEMPERATURE", "0.92"))
TTS_FIXED_TOP_P = float(_env("TTS_FIXED_TOP_P", "0.98"))
TTS_FIXED_TOP_K = int(_env("TTS_FIXED_TOP_K", "50"))
TTS_FIXED_REPETITION_PENALTY = float(_env("TTS_FIXED_REPETITION_PENALTY", "1.05"))
TTS_FIXED_MAX_SECONDS = float(_env("TTS_FIXED_MAX_SECONDS", "60"))
TTS_PITCH_GUARD = _env("TTS_PITCH_GUARD", "1").strip().lower() not in ("0", "false", "no", "off")
TTS_PITCH_RANGE_FEMALE = (155.0, 265.0)   # 预置女声允许的中位基频范围（Hz）
TTS_PITCH_RANGE_MALE = (70.0, 170.0)      # 预置男声允许的中位基频范围（Hz）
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
# 网页存活记录：前端心跳最多每秒写一次到 .cache\ui_alive.json；重启服务时最近 UI_ALIVE_FRESH 秒内还有心跳，
# 说明旧网页还开着——这次启动就不再新开浏览器标签（旧页面自己重连）；网页关闭散场时看门狗会删掉它
UI_ALIVE_FILE = Path(_env("UI_ALIVE_FILE", str(ROOT / ".cache" / "ui_alive.json")))
UI_ALIVE_FRESH = float(_env("UI_ALIVE_FRESH", "90"))

# ---------------- 日志清理 ----------------
LOG_KEEP_DAYS = int(_env("LOG_KEEP_DAYS", "14"))   # app-日期.log 保留天数，超期在启动/跨天时删除
LOG_MAX_MB = float(_env("LOG_MAX_MB", "5"))        # 单个服务日志超过这么大，在启动/服务重启前轮转成 .1（保留 1 份）


def ensure_dirs() -> None:
    for d in (WORK_DIR, OUT_DIR, SYNTH_OUT_DIR, LOGS_DIR, BOOKS_DIR):
        d.mkdir(parents=True, exist_ok=True)