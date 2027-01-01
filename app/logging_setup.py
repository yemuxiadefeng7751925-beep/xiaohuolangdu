"""统一日志模块：所有模块与子进程日志都经 Python logging 汇入同一个日志文件。

规则：
  · 日志文件：logs/<LOG_FILE_PREFIX>-YYYYMMDD-HHMMSS-001.log；后端每次启动新建一份（启动轮换），
    最多保留 LOG_KEEP_FILES 份（默认 10，含当前），超出时删除最旧的。
  · 所有模块 logger（nr.* / uvicorn）统一挂到 root，格式化时带中文来源标签；
    模型/语音子进程的 stdout/stderr 由父进程管道逐行读取后经 logging 写入同一文件。
  · 网页【运行日志】只读当前这次启动的日志文件，最新在最上面；
    标注模型 / 语音服务来源的行在展示时翻成中文，日志文件本身保留引擎原文。
  · 历史遗留的 app-*.log / error.log / web.out.log / web.err.log / *引擎.log 不迁移、不合并、不再写入。
"""
import json
import logging
import os
import re
import sys
import threading
from datetime import datetime
from pathlib import Path

from . import config
from .logzh import translate_line

_configured = False
_log_path: Path | None = None

# logger 名 → 网页与日志里的中文来源标签
_SOURCE_ZH = {
    "nr.web": "网页服务",
    "nr.pipeline": "任务",
    "nr.synth": "合成",
    "nr.tts": "语音接口",
    "nr.audio": "音频",
    "nr.mux": "封装",
    "nr.modelctl": "服务管理",
    "nr.annotate": "切段标注",
    "nr.emotion": "切段标注",
    "nr.progseg": "切段",
    "nr.library": "书库",
    "nr.gptseed": "找种子",
    "nr.chatseed": "找种子",
    "nr.quickseed": "找种子",
    "nr.engine.llm": "标注模型",
    "nr.engine.tts": "语音服务",
    "nr.stdio.out": "标准输出",
    "nr.stdio.err": "标准错误",
    "uvicorn": "网页服务",
    "uvicorn.error": "网页服务",
    "uvicorn.access": "网页访问",
}
_ENGINE_SOURCES = ("标注模型", "语音服务")

# 进度条、健康检查和音频就绪轮询属于高频状态噪音：默认关闭，可在网页【日志开关】逐类打开。
# 进度条：tqdm 输出 `6%|██        | 83/1500 [00:02<00:34, 41.33it/s]`，同一行内可能被拼接多条（\r 被拆开或与后续输出连在一起）。
_PROGRESS_RE = re.compile(r"\d{1,3}%\|[^\[\]\r\n]*\[[^\]\r\n]*\]")
_PROGRESS_LEAD_RE = re.compile(r"^\d{1,3}%\|")
# 健康检查与音频 409 轮询：兼容带引号（uvicorn.access 标准格式）、不带引号以及带 INFO: 前缀的引擎输出，
# 例如：127.0.0.1:6048 - "GET /health HTTP/1.1" 200 OK / INFO:     127.0.0.1:7202 - GET /health HTTP/1.1 200 OK
_HEALTH_RE = re.compile(r"""/health(?:\?[^\s"']*)?\s+HTTP/1\.[01]["']?\s+200\b""")
_AUDIO_POLL_RE = re.compile(r"""/audio(?:\?[^\s"']*)?\s+HTTP/1\.[01]["']?\s+409\b""")
# ChatTTS 加载权重时会逐模块打印 "Loading weights:"，PyTorch 会把未来版本警告拆成多行 "code:" / "code:   <路径>:<行>: FutureWarning: ..."。
# 这些行没有排障价值，只对语音服务来源默认过滤；WARNING 及以上仍由统一规则保留。
_CHATTTS_NOISE_RE = re.compile(r"^(?:Loading weights:|code:)[\s\S]*$")
_CHATTTS_FUTURE_WARNING_RE = re.compile(r"FutureWarning:.*(?:past_key_values|LlamaModel\.forward)", re.IGNORECASE | re.DOTALL)
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# 网页状态轮询：/api/overview?pid=...&vis=0|1，固定返回 200。
_OVERVIEW_POLL_RE = re.compile(r"""/api/overview(?:\?[^\s"']*)?\s+HTTP/1\.[01]["']?\s+200\b""")
# 子进程输出可能先被 StreamToLogger 加来源标签，再由 root 过滤器检查，需同时识别完整日志行。
_LINE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \| [A-Z]+ \| [^|]+ \| ")

# ---------------- 日志开关 ----------------
# 每类日志独立开关：默认只关高频噪音；网页切换后立即生效并持久化到 .cache/log_switches.json。
# WARNING 及以上（告警/错误/异常）始终落盘，不受开关影响，避免排查时把关键报错关掉。
LOG_CATEGORIES = [
    ("core", "常规日志", "任务、合成、服务管理、书库等常规信息（警告与错误始终保留）", True),
    ("engine", "引擎输出", "标注模型 / 语音服务子进程的原始输出", True),
    ("access", "网页访问", "普通接口请求访问日志（不含下方轮询类）", False),
    ("poll", "状态轮询", "/api/overview、/health 等高频状态查询", False),
    ("audio_wait", "音频就绪等待", "/audio 未就绪 409 轮询", False),
    ("progress", "引擎进度条", "tqdm 进度条", False),
]
_SWITCH_DEFAULTS = {cid: default for cid, _, _, default in LOG_CATEGORIES}
_SWITCH_LABELS = {cid: label for cid, label, _, _ in LOG_CATEGORIES}
_switches: dict[str, bool] | None = None
_switch_lock = threading.RLock()


def _load_switches() -> dict[str, bool]:
    """读取开关状态（进程内缓存）；文件缺失或损坏时回落到默认值。"""
    global _switches
    with _switch_lock:
        if _switches is not None:
            return _switches
        sw = dict(_SWITCH_DEFAULTS)
        try:
            raw = json.loads(config.LOG_SWITCH_FILE.read_text(encoding="utf-8"))
            src = raw.get("switches", raw) if isinstance(raw, dict) else {}
            if isinstance(src, dict):
                for k in sw:
                    if k in src:
                        sw[k] = bool(src[k])
        except (OSError, ValueError, TypeError):
            pass
        _switches = sw
        return sw


def get_switches() -> dict[str, bool]:
    with _switch_lock:
        return dict(_load_switches())


def log_switch_meta() -> list[dict]:
    """网页渲染开关条用：顺序、中文名、说明、默认值。"""
    return [{"id": cid, "label": label, "desc": desc, "default": default} for cid, label, desc, default in LOG_CATEGORIES]


def set_switches(changes: dict) -> dict[str, bool]:
    """修改并持久化日志开关，随后立即调整 uvicorn.access 级别。返回完整开关表。"""
    with _switch_lock:
        sw = _load_switches()
        for k, v in (changes or {}).items():
            if k in sw:
                sw[k] = bool(v)
        _save_switches(sw)
        _apply_uvicorn_access_level(sw)
        return dict(sw)


def _save_switches(sw: dict[str, bool]) -> None:
    path = config.LOG_SWITCH_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"switches": sw}, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass  # 持久化失败不影响本次运行期生效


def _apply_uvicorn_access_level(sw: dict[str, bool]) -> None:
    """访问类（普通访问/轮询/音频等待）全部关闭时把 uvicorn.access 压到 WARNING，源头不生成访问记录。"""
    need_access = bool(sw.get("access") or sw.get("poll") or sw.get("audio_wait"))
    lg = logging.getLogger("uvicorn.access")
    lg.handlers.clear()
    lg.propagate = True
    lg.setLevel(logging.INFO if need_access else logging.WARNING)


def _classify(name: str, message: str) -> tuple[str, str, str]:
    """把一条日志归入类别。返回 (类别, 去掉噪音后的正文, 原始正文)；类别为空串表示普通日志。"""
    body = _LINE_PREFIX_RE.sub("", message, count=1)
    has_progress = bool(_PROGRESS_RE.search(body)) or bool(_PROGRESS_LEAD_RE.match(body.strip()))
    rest = _PROGRESS_RE.sub("", body).strip()
    if _HEALTH_RE.search(rest) or _OVERVIEW_POLL_RE.search(rest):
        return ("poll", rest, body)
    if _AUDIO_POLL_RE.search(rest):
        return ("audio_wait", rest, body)
    # 语音服务引擎噪音：必须返回专用类别 noise，_SourceFilter 只对非空类别判定开关，空类别会被当常规日志保留
    if _source_of(name) == "语音服务":
        plain = _ANSI_RE.sub("", rest).strip()
        if _CHATTTS_NOISE_RE.match(plain) or _CHATTTS_FUTURE_WARNING_RE.search(plain):
            return ("noise", "", body)
    if has_progress:
        if not rest or _PROGRESS_LEAD_RE.match(rest):
            rest = ""
        return ("progress", rest, body)
    if name == "uvicorn.access":
        return ("access", body, body)
    if _source_of(name) in _ENGINE_SOURCES:
        return ("engine", body, body)
    return ("", body, body)


def _strip_noise(message: str) -> str:
    """兼容保留：按默认噪音规则去掉一行里的噪音，整行都属于噪音时返回空串。"""
    cat, kept, _ = _classify("", message)
    if cat == "progress":
        return kept
    if cat:
        return ""
    return kept


def _is_noise(message: str) -> bool:
    return not _strip_noise(message)


def _source_of(name: str) -> str:
    if name in _SOURCE_ZH:
        return _SOURCE_ZH[name]
    for prefix, zh in _SOURCE_ZH.items():
        if name.startswith(prefix + "."):
            return zh
    if name.startswith("nr."):
        return name[3:]
    return name or "系统"


class _SourceFilter(logging.Filter):
    """给每条记录补上中文来源标签，并按日志开关决定是否落盘。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.source = _source_of(record.name)
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        if record.levelno >= logging.WARNING:
            return True   # 告警/错误不受开关影响
        sw = _load_switches()
        cat, kept, raw = _classify(record.name, message)
        if cat == "noise":
            return False   # ChatTTS 加载噪音：始终不落盘（WARNING 及以上已在上方放行）
        if cat == "progress":
            text = raw if sw.get("progress") else kept
            if not text:
                return False
            record.msg = text
            record.args = ()
            return True
        if cat:
            if not sw.get(cat, _SWITCH_DEFAULTS.get(cat, True)):
                return False
            record.msg = kept
            record.args = ()
            return True
        return bool(sw.get("core", True))


class StreamToLogger:
    """把 sys.stdout / sys.stderr 的写入按行转入 logging，统一进入同一个日志文件。"""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, logger: logging.Logger, level: int = logging.INFO):
        self._logger = logger
        self._level = level
        self._buf = ""
        self._lock = threading.Lock()

    def write(self, s):
        if not s:
            return 0
        with self._lock:
            self._buf += str(s)
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                line = line.rstrip("\r")
                if line.strip():
                    self._logger.log(self._level, line)
        return len(s)

    def flush(self):
        with self._lock:
            if self._buf.strip():
                self._logger.log(self._level, self._buf.rstrip("\r\n"))
            self._buf = ""

    def isatty(self):
        return False

    def fileno(self):
        raise OSError("StreamToLogger 不支持 fileno")


def _log_order(p: Path) -> tuple[str, int]:
    """从统一日志文件名解析（启动时间戳, 同秒序号）作为新旧排序键，不依赖文件 mtime（Windows 时间粒度较粗）。"""
    pat = re.compile(r"^" + re.escape(config.LOG_FILE_PREFIX) + r"-(\d{8}-\d{6})(?:-(\d+))?\.log$")
    m = pat.match(p.name)
    if not m:
        return ("", 0)
    return (m.group(1), int(m.group(2) or 1))


def _new_log_path(log_dir: Path) -> Path:
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    seq = 1
    for p in log_dir.glob(f"{config.LOG_FILE_PREFIX}-*.log"):
        t, s = _log_order(p)
        if t == ts:
            seq = max(seq, s + 1)
    return log_dir / f"{config.LOG_FILE_PREFIX}-{ts}-{seq:03d}.log"


def prune_old_logs(log_dir: Path, keep: int) -> list[str]:
    """只保留最新的 keep 份统一日志（含当前），删除更旧的。返回被删文件名。"""
    removed: list[str] = []
    keep = max(1, int(keep))
    try:
        files = [p for p in Path(log_dir).glob(f"{config.LOG_FILE_PREFIX}-*.log") if p.is_file()]
        files.sort(key=_log_order, reverse=True)
    except OSError:
        return removed
    for p in files[keep:]:
        try:
            p.unlink()
            removed.append(p.name)
        except OSError:
            pass
    return removed


def redirect_std_streams() -> None:
    """把 stdout/stderr 改为经 logging 输出（保留日志文件统一的来源标签）。"""
    sys.stdout = StreamToLogger(logging.getLogger("nr.stdio.out"), logging.INFO)
    sys.stderr = StreamToLogger(logging.getLogger("nr.stdio.err"), logging.ERROR)


def setup() -> Path:
    """初始化统一日志：新建本次启动的日志文件、清理超份数旧日志、配置 root logger。"""
    global _configured, _log_path
    if _configured and _log_path is not None:
        return _log_path
    _configured = True
    config.ensure_dirs()
    log_dir = config.LOGS_DIR
    path = _new_log_path(log_dir)
    _log_path = path
    path.touch(exist_ok=True)   # 先建空文件，清理旧日志时把本次启动的算在保留份数内
    prune_old_logs(log_dir, config.LOG_KEEP_FILES)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for h in list(root.handlers):
        root.removeHandler(h)
    # 子 logger（nr.*）不单独挂 handler，全部冒泡到 root 统一落盘
    nr = logging.getLogger("nr")
    nr.handlers.clear()
    nr.setLevel(logging.NOTSET)
    nr.propagate = True

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(source)s | %(message)s", "%Y-%m-%d %H:%M:%S")
    sf = _SourceFilter()

    fh = logging.FileHandler(path, mode="a", encoding="utf-8")
    fh.setLevel(logging.INFO)
    fh.addFilter(sf)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # 控制台输出写到原始 stdout（可能为 None：pythonw 无控制台），避免与 StreamToLogger 递归
    orig_stdout = sys.stdout
    if orig_stdout is not None and not isinstance(orig_stdout, StreamToLogger):
        ch = logging.StreamHandler(orig_stdout)
        ch.setLevel(logging.INFO)
        ch.addFilter(sf)
        ch.setFormatter(fmt)
        root.addHandler(ch)

    # 第三方库降噪；uvicorn.access 的级别由日志开关决定（见 _apply_uvicorn_access_level）。
    for name in ("urllib3", "httpx", "httpcore", "multipart", "watchfiles", "asyncio"):
        logging.getLogger(name).setLevel(logging.WARNING)
    _apply_uvicorn_access_level(_load_switches())
    return path


def current_log_path() -> Path:
    """当前这次启动使用的统一日志文件路径。"""
    if _log_path is not None:
        return _log_path
    try:
        files = [p for p in config.LOGS_DIR.glob(f"{config.LOG_FILE_PREFIX}-*.log") if p.is_file()]
        if files:
            files.sort(key=_log_order)
            return files[-1]
    except OSError:
        pass
    return config.LOGS_DIR / f"{config.LOG_FILE_PREFIX}.log"


def _read_last_lines(path: Path, want: int) -> list[str]:
    """从文件尾部按块读取最后 want 行，避免每次刷新把整个大日志读进内存。"""
    if not path.exists():
        return []
    try:
        with path.open("rb") as f:
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            data = b""
            block = 64 * 1024
            while pos > 0 and data.count(b"\n") <= want:
                step = min(block, pos)
                pos -= step
                f.seek(pos)
                data = f.read(step) + data
        if pos > 0:
            idx = data.find(b"\n")
            if idx >= 0:
                data = data[idx + 1:]
        lines = data.decode("utf-8", "replace").splitlines()
        return lines[-want:]
    except OSError:
        return []


_LINE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \| [A-Z]+ \| )([^|]+)( \| )(.*)$")


def _display_line(line: str) -> str:
    """引擎来源的行（标注模型 / 语音服务）在展示时把正文翻成中文；日志文件本身保留原文。"""
    m = _LINE_RE.match(line)
    if m and m.group(2).strip() in _ENGINE_SOURCES:
        return m.group(1) + m.group(2) + m.group(3) + translate_line(m.group(4))
    return line


def tail_logs(lines: int = 300, level: str = "all") -> str:
    """返回当前统一日志最近 N 行，最新在最上面（网页【运行日志】直接从头往下看）。"""
    lines = max(10, min(int(lines), 2000))
    path = current_log_path()
    want = lines
    ls = _read_last_lines(path, want * 8 if level == "error" else want)
    if not ls:
        return "（暂无日志）"
    if level == "error":
        ls = [ln for ln in ls if "| ERROR |" in ln or "| CRITICAL |" in ln][-lines:]
        if not ls:
            return "（暂无错误日志）"
    return "\n".join(_display_line(ln) for ln in reversed(ls))
