"""集中配置（单音色情感朗读版）。全部可用同名环境变量覆盖；路径相对项目根目录 I:\\novel_reader_lite。

一条链路：TXT/EPUB → 按章分块 → 35B 逐块标情绪（只标 text + emotion）
        → speech.cpp 的 Qwen3-TTS 1.7B（单个音色 + 情绪指令）逐句合成
        → ffmpeg 按章拼接 → out/<书名>_<章节范围>.m4b / .mp3
语音模型与引擎沿用 I:\\novel_reader 里的那一份（不重复占盘），可用环境变量指到别处。
"""
import os
import shutil
import time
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
LLM_TEMPERATURE = float(_env("LLM_TEMPERATURE", "0.1"))
LLM_TOP_P = float(_env("LLM_TOP_P", "0.5"))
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

# ---------------- 可切换的样本克隆引擎：GPT-SoVITS（api.py 常驻服务）----------------
# 保留 Qwen3-TTS 原链路；TTS_ENGINE_FILE 支持网页切换并持久化，环境变量 TTS_ENGINE 作初始默认值。
TTS_ENGINE = _env("TTS_ENGINE", "qwen3")   # qwen3 | sovits
TTS_ENGINE_FILE = Path(_env("TTS_ENGINE_FILE", str(ROOT / ".cache" / "tts_engine.json")))
SOVITS_ROOT = Path(_env("SOVITS_ROOT", str(ROOT / "GPT-SoVITS")))
SOVITS_PYTHON = Path(_env("SOVITS_PYTHON", str(SOVITS_ROOT / ".venv" / "Scripts" / "python.exe")))
SOVITS_API_PY = Path(_env("SOVITS_API_PY", str(SOVITS_ROOT / "api.py")))
SOVITS_FFMPEG = Path(_env("SOVITS_FFMPEG", str(SOVITS_ROOT / "ffmpeg.exe")))
SOVITS_BASE_URL = _env("SOVITS_BASE_URL", "http://127.0.0.1:9968")
SOVITS_GPT_MODEL = Path(_env("SOVITS_GPT_MODEL", str(SOVITS_ROOT / "GPT_SoVITS" / "pretrained_models" / "s1v3.ckpt")))
SOVITS_VITS_MODEL = Path(_env("SOVITS_VITS_MODEL", str(SOVITS_ROOT / "GPT_SoVITS" / "pretrained_models" / "v2Pro" / "s2Gv2ProPlus.pth")))
# 参考样本：支持 mp3/wav；mp3 会由适配器转成 24kHz 单声道 WAV 缓存后再送 api.py
SAMPLE_DIR = Path(_env("SAMPLE_DIR", str(ROOT / "样本")))
SAMPLE_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
SOVITS_REF_AUDIO = Path(_env("SOVITS_REF_AUDIO", str(SAMPLE_DIR / "少妇白洁001_3到18秒.mp3")))
SOVITS_REF_WAV = Path(_env("SOVITS_REF_WAV", str(ROOT / ".cache" / "sovits_ref.wav")))
SOVITS_REF_TEXT = _env("SOVITS_REF_TEXT", "")          # 留空 → get_tts_wav 自动启用 ref_free
SOVITS_REF_LANGUAGE = _env("SOVITS_REF_LANGUAGE", "zh")
SOVITS_TEXT_LANGUAGE = _env("SOVITS_TEXT_LANGUAGE", "all_zh")
SOVITS_CUT_PUNC = _env("SOVITS_CUT_PUNC", "")  # 不预切：整段交 LangSegmenter，避开 split_lang 切句越界
# GPT-SoVITS 采样参数与 GPT 批量找种子统一锁定（temperature=0.92 / top_p=0.98 / top_k=50 / speed=1.0）：
# 种子是在这组完整生成配置下筛出来的，正式生成不得再换回旧的 1.0/1.0/15，否则筛选条件对应关系失效。
SOVITS_TOP_K = 50
SOVITS_TOP_P = 0.98
SOVITS_TEMPERATURE = 0.92
SOVITS_SPEED = 1.0
SOVITS_SAMPLE_STEPS = int(_env("SOVITS_SAMPLE_STEPS", "8"))
SOVITS_IF_SR = _env("SOVITS_IF_SR", "0") == "1"
SOVITS_CFG_RATE = float(_env("SOVITS_CFG_RATE", "0.0"))
SOVITS_START_TIMEOUT = int(_env("SOVITS_START_TIMEOUT", "300"))
SOVITS_TIMEOUT = int(_env("SOVITS_TIMEOUT", "1800"))
# 实测：164 字峰值 7787MiB（余 405MiB）为已验证上限附近，200 字峰值 8013MiB（余 179MiB）不安全；
# 适配器切块上限收紧到 170 字，与 GPT_SEG_MAX=150 的安全区间一致，超限按标点切块、保留原文。
SOVITS_MAX_CHARS = int(_env("SOVITS_MAX_CHARS", "170"))
# 首请求后非 PyTorch 工作区/驱动缓存（cuFFT 计划等）只有进程退出才归还；空闲超过该秒数自动停 TTS 释放整块显存（0=关闭）。
TTS_IDLE_STOP_SEC = int(_env("TTS_IDLE_STOP_SEC", "300"))
# GPT 专用模式：纯程序确定性切段（清洗→句子识别→切段→校验，不调用模型），逐段交 GPT-SoVITS 合成
GPT_SEG_MIN = int(_env("GPT_SEG_MIN", "30"))
GPT_SEG_MAX = int(_env("GPT_SEG_MAX", "160"))
# GPT 切段处理单元：按自然段落分组，目标/上限 600 字（仅作为断点与进度单元，不送给模型）
GPT_BLOCK_MIN = int(_env("GPT_BLOCK_MIN", "300"))
GPT_BLOCK_TARGET = int(_env("GPT_BLOCK_TARGET", "600"))
GPT_BLOCK_MAX = int(_env("GPT_BLOCK_MAX", "600"))
# 校验失败重试时输入量逐级下降（600→450→340）；拆出的每片不小于该下限
GPT_RETRY_CAPS = tuple(int(x) for x in _env("GPT_RETRY_CAPS", "600,450,340").split(",") if x.strip())
GPT_PIECE_MIN = int(_env("GPT_PIECE_MIN", "200"))
# GPT 切段模式：明确上下文错字修正表（错=>正，多项用 || 分隔）。
# 只做表内确定的上下文替换（程序兜底修复），不做同音字泛化，也不猜测补写漏字/增字/乱序。
GPT_TYPO_FIXES = tuple(
    (bad.strip(), good.strip())
    for item in _env("GPT_TYPO_FIXES", "").split("||")
    if "=>" in item
    for bad, good in [item.split("=>", 1)]
    if bad.strip() and good.strip() and bad.strip() != good.strip()
)

# GPT 批量找种子链路内部沿用的固定音色 id（CLONE_VOICES 只给 GPT 找种子与旧书迁移用；生产可选音色全部来自样本目录动态扫描）
SOVITS_VOICE_DEFAULT = _env("SOVITS_VOICE", "Clone_Doujie")
CLONE_VOICES = {
    SOVITS_VOICE_DEFAULT: ("白洁", "女"),
}
# 生产可选音色：Qwen3 预置音色 + 样本目录动态扫描（clone_voice_map），不再包含写死的 Clone_Doujie
ALL_VOICES = dict(QWEN3_SPEAKERS)


def clone_voice_id(rel: str) -> str:
    return "CloneSample:" + rel.replace("\\", "/")


def is_clone_voice(voice: str) -> bool:
    return isinstance(voice, str) and voice.startswith("CloneSample:")


def clone_voice_rel(voice: str) -> str:
    return voice[len("CloneSample:"):] if is_clone_voice(voice) else ""


def clone_voice_label(rel: str) -> str:
    return Path(rel).stem


# 样本目录递归扫描结果短缓存：valid_book_voice 在逐条音频状态计算里会被高频调用，
# 每次 rglob 整个样本目录会把整书统计拖慢到几十秒。按样本根目录 mtime+1 秒 TTL 失效，
# 新增/删除样本后最多 1 秒内的下一次请求即可见。
_CLONE_SCAN_TTL = 1.0
_clone_scan_cache: dict = {"sig": None, "at": 0.0, "files": []}


def _clone_voice_files() -> list[tuple[str, Path]]:
    """递归扫描样本目录（含子目录）里的受支持音频，按相对路径排序，结果稳定便于下拉框与缓存复现。"""
    try:
        st = SAMPLE_DIR.stat()
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        sig = None
    now = time.monotonic()
    hit = _clone_scan_cache
    if hit["sig"] == sig and now - hit["at"] < _CLONE_SCAN_TTL:
        return hit["files"]
    files: list[tuple[str, Path]] = []
    if SAMPLE_DIR.exists():
        for path in sorted(SAMPLE_DIR.rglob("*")):
            if path.is_file() and path.suffix.lower() in SAMPLE_AUDIO_EXTS:
                files.append((path.relative_to(SAMPLE_DIR).as_posix(), path))
    _clone_scan_cache["sig"] = sig
    _clone_scan_cache["at"] = now
    _clone_scan_cache["files"] = files
    return files


def clone_voice_map() -> dict[str, tuple[str, str]]:
    """生产音色直接扫描样本目录，不维护固定音频文件名。新增音频后下次请求即出现，无需改代码。"""
    files = _clone_voice_files()
    stems = [Path(rel).stem for rel, _ in files]
    result: dict[str, tuple[str, str]] = {}
    for (rel, _), stem in zip(files, stems):
        # 不同子目录同名文件（样本/白洁.mp3 与 样本/豆包音色/白洁.mp3）用「子目录/文件名」消歧，避免下拉框出现两个无法区分的同名项
        label = stem if stems.count(stem) == 1 else rel
        result[clone_voice_id(rel)] = (label, "")
    return result


def clone_voice_options() -> list[dict]:
    """网页下拉与适配器 voices() 统一使用的选项列表：[{id, label, gender}]。"""
    return [{"id": k, "label": v[0], "gender": v[1]} for k, v in clone_voice_map().items()]


def clone_voice_aliases() -> dict[str, str]:
    """旧固定音色 id（Clone_Doujie）→ 样本目录中对应文件的动态 id，兼容历史 voice.json 不失效。"""
    out: dict[str, str] = {}
    try:
        rel = SOVITS_REF_AUDIO.resolve().relative_to(SAMPLE_DIR.resolve()).as_posix()
        if (SAMPLE_DIR / rel).is_file():
            out[SOVITS_VOICE_DEFAULT] = clone_voice_id(rel)
    except Exception:
        pass
    return out


def valid_book_voice(voice: str) -> str:
    """校验并归一化书级音色：预置音色 / 样本目录现存音频 / 旧固定 id 别名；无效返回空串。"""
    if not isinstance(voice, str) or not voice:
        return ""
    if voice in QWEN3_SPEAKERS:
        return voice
    if is_clone_voice(voice):
        return voice if voice in clone_voice_map() else ""
    return clone_voice_aliases().get(voice, "")


def default_clone_voice() -> str:
    """样本目录下的默认克隆音色：优先 SOVITS_REF_AUDIO 对应文件，否则按路径排序取第一个。"""
    alias = clone_voice_aliases().get(SOVITS_VOICE_DEFAULT, "")
    if alias:
        return alias
    opts = clone_voice_options()
    return opts[0]["id"] if opts else ""


def tts_engine() -> str:
    """当前生效的 TTS 引擎：网页切换文件 > 环境变量 > 默认 qwen3。"""
    try:
        import json
        v = json.loads(TTS_ENGINE_FILE.read_text(encoding="utf-8")).get("engine")
        if v in ("qwen3", "sovits"):
            return v
    except Exception:
        pass
    return TTS_ENGINE if TTS_ENGINE in ("qwen3", "sovits") else "qwen3"


def set_tts_engine(engine: str) -> str:
    """持久化网页切换的引擎选择，供后续进程沿用。"""
    import json
    if engine not in ("qwen3", "sovits"):
        raise ValueError(f"未知 TTS 引擎: {engine}")
    TTS_ENGINE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = TTS_ENGINE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"engine": engine}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, TTS_ENGINE_FILE)
    return engine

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

# ---------------- 日志 ----------------
LOG_KEEP_FILES = int(_env("LOG_KEEP_FILES", "10"))   # 统一日志每次启动新开一份，最多保留 LOG_KEEP_FILES 份（含当前）
LOG_FILE_PREFIX = _env("LOG_FILE_PREFIX", "novel")   # 日志文件名前缀：logs/novel-YYYYMMDD-HHMMSS.log
# 网页【日志开关】逐类开关状态，重启后沿用
LOG_SWITCH_FILE = Path(_env("LOG_SWITCH_FILE", str(ROOT / ".cache" / "log_switches.json")))


def ensure_dirs() -> None:
    for d in (WORK_DIR, OUT_DIR, SYNTH_OUT_DIR, LOGS_DIR, BOOKS_DIR):
        d.mkdir(parents=True, exist_ok=True)