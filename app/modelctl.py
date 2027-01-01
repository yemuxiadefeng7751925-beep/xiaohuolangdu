"""两个本地模型服务的进程管理（网页上一键启停）：

1. 情绪标注模型：35B GGUF，走 llama-server（:8686）。引擎统一用
   F:\\llama-b9686-bin-win-cuda-12.4-x64\\llama-server.exe（b13669），LocModel 的 engine.json 也指向这里，
   启动参数照 LocModel / 知识库 `启动模型.bat`：-np 1 -fa on --jinja --load-mode none --fit on --fit-target 2393 --fit-ctx 32768
2. 语音模型：Qwen3-TTS GGUF，走 speech.cpp `speech serve <gguf> --port 9967 --device gpu`
   （模型可在网页上切换 1.7B Q8_0 / 1.7B Q4_K / 0.6B Q8_0）。

8G 显存放不下两个模型（35B≈5.7GB，TTS≈2.3GB），所以 start() 之前会先停掉另一个（switch 语义）。
也兼容外部启动的服务（LocModel 起的 llama-server、命令行起的 speech.exe）：此时 stop() 按端口找到 pid 再结束它，仅限同名进程。
"""
from __future__ import annotations

import ctypes
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import urlparse

import requests

from . import config, logging_setup

log = logging.getLogger("nr.modelctl")

CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200

LLM_PORT = urlparse(config.LLM_BASE_URL).port or 8686
TTS_PORT_QWEN3 = urlparse(config.SPEECHCPP_BASE_URL).port or 9967
TTS_PORT_SOVITS = urlparse(config.SOVITS_BASE_URL).port or 9968
TTS_PORT_CHATTTS = urlparse(config.CHATTTS_BASE_URL).port or 9966
TTS_PORT = (TTS_PORT_SOVITS if config.tts_engine() == "sovits"
            else TTS_PORT_CHATTTS if config.tts_engine() == "chattts" else TTS_PORT_QWEN3)


# ---------------- 子进程随主进程退出（Windows 作业对象） ----------------
class _KillOnCloseJob:
    """把模型子进程放进一个 KILL_ON_JOB_CLOSE 作业对象：
    网页服务进程退出/被结束（关控制台、任务管理器、停止脚本）时，系统内核连带结束 35B / speech.exe，
    不会留下占显存的孤儿进程。整个进程只创建一个作业句柄，关闭即触发清理。"""

    def __init__(self):
        self.handle = None
        self._k32 = None
        if os.name != "nt":
            return
        try:
            from ctypes import wintypes

            class _IO_COUNTERS(ctypes.Structure):
                _fields_ = [(n, ctypes.c_uint64) for n in (
                    "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                    "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

            class _BASIC_LIMIT(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class _EXTENDED_LIMIT(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", _BASIC_LIMIT),
                    ("IoInfo", _IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateJobObjectW.restype = wintypes.HANDLE
            k32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
            k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
            k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            h = k32.CreateJobObjectW(None, None)
            if not h:
                raise OSError(f"CreateJobObjectW 失败 err={ctypes.get_last_error()}")
            info = _EXTENDED_LIMIT()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not k32.SetInformationJobObject(h, 9, ctypes.byref(info), ctypes.sizeof(info)):  # 9 = JobObjectExtendedLimitInformation
                raise OSError(f"SetInformationJobObject 失败 err={ctypes.get_last_error()}")
            self.handle = h
            self._k32 = k32
            self._Assign = k32.AssignProcessToJobObject
        except Exception as e:  # 作业对象只是兜底，失败不影响服务启动
            log.warning(f"创建作业对象失败（子进程将不会随主进程自动退出）：{e}")
            self.handle = None

    def add(self, pid: int, proc_handle: int) -> None:
        """注意：AssignProcessToJobObject 的第二个参数是进程 HANDLE（Popen._handle），不是 pid。"""
        if self.handle is None:
            return
        try:
            ok = self._Assign(self.handle, int(proc_handle))
            if not ok:
                log.warning(f"子进程 pid={pid} 加入作业对象失败 err={ctypes.get_last_error()}，离开网页时仍会按端口清理")
        except Exception as e:
            log.warning(f"子进程 pid={pid} 加入作业对象异常：{e}")


_JOB = None


def _job() -> _KillOnCloseJob:
    global _JOB
    if _JOB is None:
        _JOB = _KillOnCloseJob()
    return _JOB


# ---------------- 通用 ----------------
def gpu_memory() -> dict | None:
    try:
        # 必须带 CREATE_NO_WINDOW：pythonw 无控制台运行，网页每 1.2 秒轮询一次，漏掉就会每次闪一个黑框
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total,memory.used,memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10, creationflags=CREATE_NO_WINDOW,
        ).stdout.strip().splitlines()[0]
        total, used, free = [int(x.strip()) for x in out.split(",")[:3]]
        return {"total_mb": total, "used_mb": used, "free_mb": free}
    except Exception:
        return None


def _http_health(url: str, timeout: float = 1.5) -> tuple[str, str]:
    """返回 (state, detail)：state ∈ ready | loading | down。"""
    try:
        r = requests.get(url, timeout=timeout)
        if r.status_code == 200:
            return "ready", ""
        if r.status_code in (503, 500):
            try:
                j = r.json()
                msg = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else str(j.get("error") or j.get("status") or "")
            except Exception:
                msg = r.text[:120]
            return "loading", msg or f"HTTP {r.status_code}"
        return "down", f"HTTP {r.status_code}"
    except Exception as e:
        return "down", type(e).__name__


_port_cache: dict[int, tuple[float, int | None]] = {}
_img_cache: dict[int, str] = {}


def _port_pid(port: int) -> int | None:
    """Windows: netstat -ano 找 LISTENING 在该端口的 pid（netstat 较慢，缓存 1.2 秒）。"""
    now = time.time()
    hit = _port_cache.get(port)
    if hit and now - hit[0] < 1.2:
        return hit[1]
    pid = None
    try:
        raw = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, timeout=8,
                             creationflags=CREATE_NO_WINDOW).stdout
        for line in raw.decode("gbk", "replace").splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[3].upper() == "LISTENING" and parts[1].endswith(f":{port}"):
                pid = int(parts[4])
                break
    except Exception:
        pass
    _port_cache[port] = (now, pid)
    return pid


def _pid_image(pid: int) -> str:
    if pid in _img_cache:
        return _img_cache[pid]
    img = ""
    try:
        raw = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, timeout=8,
                             creationflags=CREATE_NO_WINDOW).stdout
        line = raw.decode("gbk", "replace").strip().splitlines()[0] if raw.strip() else ""
        if line.startswith('"'):
            img = line.split('","')[0].strip('"')
    except Exception:
        pass
    _img_cache[pid] = img
    return img


def _kill_pid(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW)
    _port_cache.clear()
    _img_cache.pop(pid, None)


# ---------------- 服务基类 ----------------
class _Service:
    name = ""
    label = ""
    port = 0
    exe_name = ""          # 用于判断外部占用进程能否被我们结束
    health_timeout = 1.5

    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.started_at: float | None = None
        self.owned = False          # 是否由本进程启动
        self.error = ""
        self._lock = threading.RLock()
        self._tail: deque[str] = deque(maxlen=200)   # 本服务最近输出（同时已写入统一日志）

    # 子类实现
    def _health_url(self) -> str: raise NotImplementedError
    def _build(self, model: str | None) -> tuple[list[str], Path]: raise NotImplementedError
    def _model_arg(self, cmd: list[str]) -> str: return cmd[2] if len(cmd) > 2 and cmd[1] == "serve" else cmd[1]
    def _model_info(self) -> dict: return {}

    def log_path(self) -> Path:
        """统一日志文件路径（所有服务日志都汇入同一个文件）。"""
        return logging_setup.current_log_path()

    def tail_lines(self, n: int = 14) -> list[str]:
        return [ln for ln in list(self._tail) if ln.strip()][-n:]

    def tail_text(self, n: int = 220) -> str:
        return "\n".join(list(self._tail))[-n:].strip()

    def _pump_output(self, proc: subprocess.Popen, logger_name: str) -> None:
        """逐块读取子进程 stdout+stderr（含 \\r 进度行），按行经统一日志模块写入同一个日志文件。"""
        logger = logging.getLogger(logger_name)
        stream = proc.stdout
        buf = ""
        try:
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    break
                buf += chunk
                parts = re.split(r"[\r\n]+", buf)
                buf = parts.pop()
                for raw in parts:
                    line = raw.strip()
                    if line:
                        self._tail.append(line)
                        # 原样交给统一日志过滤器：是否落盘由网页【日志开关】逐类决定
                        logger.info(line)
            tail = buf.strip()
            if tail:
                self._tail.append(tail)
                logger.info(tail)
        except Exception as e:
            log.warning(f"读取 {self.label} 输出失败：{type(e).__name__}: {e}")
        finally:
            try:
                stream.close()
            except Exception:
                pass

    def _reap(self):
        if self.proc and self.proc.poll() is not None:
            rc = self.proc.returncode
            if rc not in (0, None) and not self.error:
                self.error = f"进程退出码 {rc}：{self.tail_text()}"
            self.proc = None
            self.owned = False

    def status(self) -> dict:
        with self._lock:
            self._reap()
            # Windows 上连本机未监听端口要 ~1.6 秒才拒绝：先看端口有没有人听，没人听就不发 HTTP
            listen_pid = _port_pid(self.port)
            proc_alive = self.proc is not None and self.proc.poll() is None
            if listen_pid or proc_alive:
                st, detail = _http_health(self._health_url(), self.health_timeout)
            else:
                st, detail = "down", ""
            pid = None
            if st == "ready":
                state = "ready"
                pid = self.proc.pid if self.proc else listen_pid
            elif proc_alive:
                state = "starting"
                pid = self.proc.pid
            elif st == "loading":
                state = "loading"
                pid = listen_pid
            elif listen_pid and _pid_image(listen_pid).lower() == self.exe_name.lower():
                state = "loading"       # 外部启动的同名进程正在加载模型（端口已开，/health 未 200）
                pid = listen_pid
            elif self.error:
                state = "error"
            else:
                state = "stopped"
            info = {
                "name": self.name, "label": self.label, "state": state, "port": self.port,
                "pid": pid or None, "owned": bool(self.owned and self.proc),
                "started_at": self.started_at, "uptime_s": round(time.time() - self.started_at) if (self.started_at and state != "stopped") else None,
                "error": self.error if state == "error" else "",
                "detail": detail, "log_tail": self.tail_lines(14),
                "log_path": str(self.log_path()),
            }
            info.update(self._model_info())
            return info

    def stop(self) -> tuple[bool, str]:
        with self._lock:
            pids: list[int] = []
            if self.proc and self.proc.poll() is None:
                pids.append(self.proc.pid)
            port_pid = _port_pid(self.port)
            if port_pid and port_pid not in pids:
                img = _pid_image(port_pid).lower()
                if img == self.exe_name.lower():
                    pids.append(port_pid)
                else:
                    return False, f"端口 {self.port} 被其他程序占用（{img or 'pid ' + str(port_pid)}），不是本服务，无法从网页停止"
            for pid in pids:
                _kill_pid(pid)
            self.proc = None
            self.owned = False
            self.started_at = None
            self.error = ""
            t0 = time.time()
            while time.time() - t0 < 10:
                _port_cache.pop(self.port, None)
                if not _port_pid(self.port):
                    break
                time.sleep(0.4)
            else:
                return False, f"停止失败：端口 {self.port} 仍被占用"
        log.info(f"服务已停止 | {self.name} | pids={pids}")
        return True, "已停止"

    def start(self, model: str | None = None, timeout: int | None = None) -> tuple[bool, str]:
        with self._lock:
            self.error = ""
            st, _ = _http_health(self._health_url(), 1.5)
            if st == "ready":
                return True, "已在运行"
            if st == "loading":
                return True, "模型正在加载中"
            if _port_pid(self.port):
                return False, f"端口 {self.port} 被其他程序占用，先释放端口"
            try:
                cmd, cwd = self._build(model)
            except RuntimeError as e:
                self.error = str(e)
                return False, str(e)
            if not Path(cmd[0]).exists():
                return False, f"找不到可执行文件：{cmd[0]}"
            # 强制子进程标准输出和标准错误使用 UTF-8，避免 Windows 默认 GBK 编码中文日志。
            child_env = os.environ.copy()
            child_env["PYTHONIOENCODING"] = "utf-8"
            child_env["PYTHONUTF8"] = "1"
            model_arg = self._model_arg(cmd)
            if not Path(model_arg).exists():
                return False, f"找不到模型文件：{model_arg}"
            self._tail.clear()
            engine_logger = "nr.engine.llm" if self.name == "llm" else "nr.engine.tts"
            logging.getLogger(engine_logger).info(f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} 启动 {self.label} | {' '.join(cmd)} =====")
            try:
                # 子进程输出按 UTF-8 解码；Windows 默认 GBK 会把中文音色名和合成文本变成乱码。
                self.proc = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             stdin=subprocess.DEVNULL, bufsize=0,
                                             encoding="utf-8", errors="replace", env=child_env,
                                             creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP)
            except Exception as e:
                self.error = f"启动失败：{type(e).__name__}: {e}"
                return False, self.error
            threading.Thread(target=self._pump_output, args=(self.proc, engine_logger), daemon=True,
                             name=f"engine-log-{self.name}").start()
            _job().add(self.proc.pid, int(self.proc._handle))  # 主进程退出时由系统连带结束它
            self.owned = True
            self.started_at = time.time()
            log.info(f"服务启动 | {self.name} | pid={self.proc.pid} | {' '.join(cmd)}")
            return True, "已启动，加载中"

    def wait_ready(self, timeout: int, tick=None, ctl=None) -> tuple[bool, str]:
        """等待就绪；tick(elapsed_s) 每次轮询回调；ctl 有 checkpoint() 可响应暂停/停止。"""
        t0 = time.time()
        while time.time() - t0 < timeout:
            if ctl:
                ctl.checkpoint()
            st, detail = _http_health(self._health_url(), 1.5)
            if st == "ready":
                return True, ""
            self._reap()
            if self.proc is not None:
                if tick:
                    tick(time.time() - t0)
                time.sleep(0.6)
                continue
            if self.owned:
                # 我们起的进程中途退出
                self.owned = False
                self.error = f"进程提前退出：{self.tail_text()}"
                return False, f"{self.label} 启动失败：{self.error}"
            # 外部启动的服务（LocModel / 命令行）：按端口 pid 判断是否还在加载
            pid = _port_pid(self.port)
            if pid and _pid_image(pid).lower() == self.exe_name.lower():
                if tick:
                    tick(time.time() - t0)
                time.sleep(0.6)
                continue
            return False, f"{self.label} 启动失败：{self.error or self.tail_text() or '进程已退出'}"
        return False, f"{self.label} 加载超时（{timeout}s）。日志：{self.tail_text()}"


# ---------------- 标注模型：下拉选择 + 按模型自动配置 ----------------
_LLM_MODEL_ORDER = [
    "DeepSeek-V4-Pro-Qwen3.5-9B-UNCENSORED-heretic.Q4_K_M.gguf",
    "Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf",
    "Huihui-Qwen3.6-35B-A3B-abliterated-ggml-model-Q3_K.gguf",
    "Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive-Q2_K_P.gguf",
    "Qwen3.5-0.8B-Q8_0.gguf",
    "Qwen3.5-0.8B-Q4_K_M.gguf",
]


def llm_model_mode(model_path: str) -> str:
    """判断模型走哪套自动启动参数：mtp（原生 MTP 投机）或 dense（8K + ngram 投机）。
    MTP 只给 35B-A3B-MTP 系列；路径带 mtp 的 0.8B 草稿目录按 dense 处理，避免错配。"""
    low = str(model_path or "").replace("/", "\\").lower()
    if "mtp" in low and ("35b" in low or "a3b" in low):
        return "mtp"
    return "dense"


def llm_mode_label(mode: str) -> str:
    if mode == "mtp":
        return "自动配置：MTP 投机解码 · 8K 上下文 · 留 2.4G 显存"
    return "自动配置：8K 上下文 · ngram-simple 投机（n=4 · m=32）"


def llm_extra_args(model_path: str) -> list[str]:
    args = config.LLM_SERVER_ARGS.split()
    if "--spec-type" in args:   # 环境变量里显式写了投机参数：完全按环境变量走
        return args
    mode = llm_model_mode(model_path)
    if mode == "mtp" and config.LLM_MTP_ARGS.strip():
        args += config.LLM_MTP_ARGS.split()
    elif mode == "dense" and config.LLM_DENSE_ARGS.strip():
        args += config.LLM_DENSE_ARGS.split()
    return args


def llm_model_entry(path: str | Path) -> dict:
    p = Path(path)
    name = p.name
    mode = llm_model_mode(str(p))
    label = config.LLM_MODEL_LABELS.get(name, name)
    return {
        "path": str(p),
        "name": name,
        "dir": p.parent.name,
        "label": label,
        "mode": mode,
        "mode_label": llm_mode_label(mode),
        "recommended": name in _LLM_MODEL_ORDER[:2],
    }


def selected_llm_path() -> str:
    """当前选中的标注模型：优先 .cache\\llm_selected.json，文件不在就回退 LLM_MODEL_PATH。"""
    f = config.LLM_SELECTED_FILE
    try:
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            saved = str(d.get("path") or "").strip()
            if saved and Path(saved).exists():
                return str(Path(saved).resolve())
            if saved:
                log.warning(f"已保存的标注模型不存在，回退默认模型：{saved}")
    except Exception as e:
        log.warning(f"读取标注模型选择失败，回退默认模型：{e}")
    p = Path(config.LLM_MODEL_PATH)
    return str(p.resolve()) if p.exists() else str(p)


def set_selected_llm_model(model: str) -> str:
    """校验并保存下拉框选择的标注模型路径（原子写）；支持传完整路径或文件名。"""
    raw = str(model or "").strip().strip('"')
    if not raw:
        raise ValueError("缺少模型路径")
    p = Path(raw)
    if not p.exists():
        matches = [m for m in llm_service.list_models() if m["name"] == raw or m["name"] == p.name]
        if not matches:
            raise ValueError(f"找不到模型文件：{raw}")
        p = Path(matches[0]["path"])
    if "mmproj" in p.name.lower() or p.suffix.lower() != ".gguf":
        raise ValueError(f"不是可用的标注模型 GGUF：{p.name}")
    rp = str(p.resolve())
    f = config.LLM_SELECTED_FILE
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps({"path": rp, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, f)
    log.info(f"标注模型选择已保存：{rp}")
    return rp


def llm_active_model_id() -> str:
    """向 llama-server /v1/models 查当前真正加载的模型 id；服务不在线返回空串。"""
    try:
        r = requests.get(config.LLM_BASE_URL.rstrip("/") + "/models", timeout=2.0)
        if r.status_code == 200:
            items = r.json().get("data") or []
            if items:
                return str(items[0].get("id") or "")
    except Exception:
        pass
    return ""


def llm_model_matches(active: str, desired: str) -> bool:
    """比较 llama-server 返回的模型 id 与下拉框选择的路径/文件名。"""
    if not active or not desired:
        return False
    a = str(active).replace("/", "\\").strip().lower()
    d = str(desired).replace("/", "\\").strip().lower()
    if a == d or Path(a).name == Path(d).name or Path(a).stem == Path(d).stem:
        return True
    return d.endswith("\\" + a) or d.endswith("/" + a)


# ---------------- 情绪标注模型（可选 9B / 35B）----------------
class LLMService(_Service):
    name = "llm"
    label = "情绪标注模型"
    port = LLM_PORT
    exe_name = "llama-server.exe"
    health_timeout = 1.5

    def __init__(self):
        super().__init__()
        self.cur_model = selected_llm_path()
        self._exe: str | None = None

    def _health_url(self) -> str:
        base = config.LLM_BASE_URL.rstrip("/")
        if base.endswith("/v1"):
            base = base[:-3]
        return base + "/health"

    def find_exe(self) -> str | None:
        if self._exe and Path(self._exe).exists():
            return self._exe
        cands: list[str] = []
        if config.LLM_SERVER_EXE:
            cands.append(config.LLM_SERVER_EXE)
        try:  # LocModel 的 engine.json（和 LocModel 用同一套 llama.cpp）
            ej = Path(os.environ.get("LOCALAPPDATA", "")) / "LocModel" / "engines" / "engine.json"
            if ej.exists():
                cands.append(json.loads(ej.read_text(encoding="utf-8")).get("server_path", ""))
        except Exception:
            pass
        cands += [r"F:\llama-b9686-bin-win-cuda-12.4-x64\llama-server.exe"]
        w = shutil.which("llama-server.exe") or shutil.which("llama-server")
        if w:
            cands.append(w)
        for c in cands:
            if c and Path(c).exists():
                self._exe = c
                return c
        return None

    def list_models(self) -> list[dict]:
        out, seen = [], set()
        paths: list[Path] = []
        if config.LLM_MODEL_PATH:
            paths.append(Path(config.LLM_MODEL_PATH))
        try:
            saved = selected_llm_path()
            if saved:
                paths.append(Path(saved))
        except Exception:
            pass
        for d in config.LLM_MODEL_DIRS:
            dp = Path(d)
            if dp.exists():
                paths += sorted(dp.rglob("*.gguf"))
        for p in paths:
            try:
                rp = str(p.resolve())
                if rp in seen or not p.exists() or "mmproj" in p.name.lower():
                    continue
                seen.add(rp)
                ent = llm_model_entry(rp)
                ent["size_mb"] = round(p.stat().st_size / 1048576)
                out.append(ent)
            except OSError:
                continue
        order = {n: i for i, n in enumerate(_LLM_MODEL_ORDER)}
        out.sort(key=lambda x: (order.get(x["name"], len(order)), x["name"].lower()))
        return out

    def _model_arg(self, cmd: list[str]) -> str:
        return cmd[2] if len(cmd) > 2 and cmd[1] in ("-m", "--model") else cmd[2]

    def _extra_args(self, model_path: str) -> list[str]:
        return llm_extra_args(model_path)

    def _model_info(self) -> dict:
        cur = self.cur_model or config.LLM_MODEL_PATH
        sel = selected_llm_path()
        mode = llm_model_mode(cur)
        sel_mode = llm_model_mode(sel)
        running = bool(self.proc and self.proc.poll() is None) or bool(_port_pid(self.port))
        return {
            "model": Path(cur).name, "model_path": cur,
            "model_label": config.LLM_MODEL_LABELS.get(Path(cur).name, Path(cur).name),
            "mode": mode, "mode_label": llm_mode_label(mode),
            "exe": self.find_exe() or "", "args": " ".join(self._extra_args(cur)),
            "models": self.list_models(), "default_model": config.LLM_MODEL_PATH,
            "selected_model": sel,
            "selected_label": config.LLM_MODEL_LABELS.get(Path(sel).name, Path(sel).name),
            "selected_mode": sel_mode, "selected_mode_label": llm_mode_label(sel_mode),
            "restart_required": bool(running and not llm_model_matches(cur, sel)),
        }

    def _build(self, model: str | None) -> tuple[list[str], Path]:
        exe = self.find_exe()
        if not exe:
            raise RuntimeError("找不到 llama-server.exe（可在环境变量 LLM_SERVER_EXE 指定）")
        mp = Path(model or self.cur_model or config.LLM_MODEL_PATH)
        if not mp.exists():
            raise RuntimeError(f"模型文件不存在：{mp}")
        self.cur_model = str(mp)
        args = [exe, "-m", str(mp), *self._extra_args(str(mp)), "--host", "127.0.0.1", "--port", str(self.port)]
        return args, Path(exe).parent


# ---------------- Qwen3-TTS GGUF（speech.cpp）----------------
def _sovits_ref_audio() -> Path:
    """GPT-SoVITS 启动参数里的默认参考音频（仅作启动加载校验；每次合成请求都会带 refer_wav_path）。
    GPT 找种子的参考样本已跟随本书生产音色、不再有独立选择；此处优先生产默认 SOVITS_REF_AUDIO，
    其次样本目录默认克隆音色，最后样本目录扫描到的第一个受支持音频。"""
    p = config.SOVITS_REF_AUDIO
    if p.is_file():
        return p
    try:
        v = config.default_clone_voice()
        if config.is_clone_voice(v):
            q = config.SAMPLE_DIR / config.clone_voice_rel(v)
            if q.is_file():
                return q
        if config.SAMPLE_DIR.is_dir():
            for q in sorted(config.SAMPLE_DIR.rglob("*")):
                if q.is_file() and q.suffix.lower() in config.SAMPLE_AUDIO_EXTS:
                    return q
    except Exception as e:
        log.warning(f"读取样本目录参考音频失败，回退生产默认参考音频：{e}")
    return p


class TTSService(_Service):
    name = "tts"
    health_timeout = 1.2

    @property
    def _is_sovits(self) -> bool:
        return config.tts_engine() == "sovits"

    @property
    def _is_chattts(self) -> bool:
        return config.tts_engine() == "chattts"

    @property
    def label(self) -> str:
        if self._is_sovits:
            return "语音服务 GPT-SoVITS 克隆"
        if self._is_chattts:
            return "语音服务 ChatTTS"
        return "语音服务 Qwen3-TTS"

    @property
    def port(self) -> int:
        if self._is_sovits:
            return TTS_PORT_SOVITS
        if self._is_chattts:
            return TTS_PORT_CHATTTS
        return TTS_PORT_QWEN3

    @property
    def exe_name(self) -> str:
        if self._is_sovits or self._is_chattts:
            return "python.exe"
        return "speech.exe"

    def __init__(self):
        super().__init__()
        if self._is_sovits:
            self.cur_model = config.SOVITS_VITS_MODEL.name
        elif self._is_chattts:
            self.cur_model = "ChatTTS · PyTorch（本地官方权重）"
        else:
            self.cur_model = config.SPEECHCPP_MODEL

    def _health_url(self) -> str:
        if self._is_sovits:
            return config.SOVITS_BASE_URL.rstrip("/") + "/health"
        if self._is_chattts:
            return config.CHATTTS_BASE_URL.rstrip("/") + "/health"
        return config.SPEECHCPP_BASE_URL.rstrip("/") + "/health"

    def _model_arg(self, cmd: list[str]) -> str:
        if self._is_sovits:
            return str(config.SOVITS_API_PY)
        if self._is_chattts:
            return str(config.CHATTTS_ROOT / "asset" / "gpt" / "model.safetensors")
        return super()._model_arg(cmd)

    def list_models(self) -> list[dict]:
        if self._is_sovits:
            mp = config.SOVITS_VITS_MODEL
            return [{"name": mp.name, "label": "GPT-SoVITS v2ProPlus · 样本克隆",
                     "size_mb": round(mp.stat().st_size / 1048576) if mp.exists() else 0,
                     "exists": mp.exists()}]
        if self._is_chattts:
            total = 0
            try:
                total = sum(p.stat().st_size for p in (config.CHATTTS_ROOT / "asset").rglob("*") if p.is_file())
            except OSError:
                pass
            mp = config.CHATTTS_ROOT / "asset" / "gpt" / "model.safetensors"
            return [{"name": "ChatTTS", "label": "ChatTTS 官方预训练 · PyTorch（多音色种子）",
                     "size_mb": round(total / 1048576) if total else (round(mp.stat().st_size / 1048576) if mp.exists() else 0),
                     "exists": mp.exists()}]
        out = []
        d = config.SPEECHCPP_MODEL_DIR
        if d.exists():
            for p in sorted(d.glob("*.gguf")):
                out.append({"name": p.name, "label": config.SPEECHCPP_MODEL_LABELS.get(p.name, p.name),
                            "size_mb": round(p.stat().st_size / 1048576), "exists": True})
        return out

    def _model_info(self) -> dict:
        if self._is_sovits:
            return {"model": self.cur_model, "models": self.list_models(),
                    "exe": str(config.SOVITS_PYTHON), "engine": "sovits"}
        if self._is_chattts:
            return {"model": self.cur_model, "models": self.list_models(),
                    "exe": str(config.CHATTTS_PYTHON), "engine": "chattts"}
        return {"model": self.cur_model, "models": self.list_models(),
                "exe": str(config.SPEECHCPP_EXE), "engine": "qwen3"}

    def _build(self, model: str | None) -> tuple[list[str], Path]:
        if self._is_sovits:
            if not config.SOVITS_PYTHON.is_file():
                raise RuntimeError(f"找不到 GPT-SoVITS Python：{config.SOVITS_PYTHON}")
            if not config.SOVITS_API_PY.is_file():
                raise RuntimeError(f"找不到 GPT-SoVITS 服务脚本：{config.SOVITS_API_PY}")
            ref_audio = _sovits_ref_audio()
            for label, p in (("GPT 权重", config.SOVITS_GPT_MODEL),
                             ("SoVITS 权重", config.SOVITS_VITS_MODEL),
                             ("参考音频", ref_audio)):
                if not p.is_file():
                    raise RuntimeError(f"找不到{label}：{p}")
            self.cur_model = config.SOVITS_VITS_MODEL.name
            # api.py 启动时直接加载权重并设置默认参考音频；-d cuda 保证全 GPU 推理
            cmd = [str(config.SOVITS_PYTHON), str(config.SOVITS_API_PY),
                   "-s", str(config.SOVITS_VITS_MODEL), "-g", str(config.SOVITS_GPT_MODEL),
                   "-dr", str(ref_audio), "-dt", config.SOVITS_REF_TEXT,
                   "-dl", config.SOVITS_REF_LANGUAGE,
                   "-d", "cuda", "-a", "127.0.0.1", "-p", str(self.port),
                   "-cp", config.SOVITS_CUT_PUNC]
            # api.py 与 sv.py 均按 os.getcwd() 构造 sys.path，cwd 必须是 SOVITS_ROOT
            return cmd, config.SOVITS_ROOT
        if self._is_chattts:
            if not config.CHATTTS_PYTHON.is_file():
                raise RuntimeError(f"找不到 ChatTTS-ui Python：{config.CHATTTS_PYTHON}")
            if not config.CHATTTS_APP_PY.is_file():
                raise RuntimeError(f"找不到 ChatTTS-ui 服务脚本：{config.CHATTTS_APP_PY}")
            for label, p in (("ChatTTS 主模型", config.CHATTTS_ROOT / "asset" / "gpt" / "model.safetensors"),
                             ("ChatTTS 解码器", config.CHATTTS_ROOT / "asset" / "Decoder.safetensors"),
                             ("ChatTTS 声码器", config.CHATTTS_ROOT / "asset" / "Vocos.safetensors"),
                             ("ChatTTS 词表", config.CHATTTS_ROOT / "asset" / "tokenizer" / "tokenizer.json")):
                if not p.is_file():
                    raise RuntimeError(f"找不到{label}：{p}")
            self.cur_model = "ChatTTS · PyTorch（本地官方权重）"
            # uilib/cfg.py 用 Path.cwd() 定位 models/speaker/logs，cwd 必须是 CHATTTS_ROOT
            cmd = [str(config.CHATTTS_PYTHON), str(config.CHATTTS_APP_PY)]
            return cmd, config.CHATTTS_ROOT
        name = model or self.cur_model or config.SPEECHCPP_MODEL
        # 允许传完整路径或文件名；从 sovits/chattts 切回 qwen3 时 cur_model 可能是 .pth/文本，回退默认 GGUF
        mp = Path(name) if Path(name).is_absolute() else config.SPEECHCPP_MODEL_DIR / name
        if not mp.exists() or mp.suffix.lower() != ".gguf":
            name = config.SPEECHCPP_MODEL
            mp = config.SPEECHCPP_MODEL_DIR / name
        if not mp.exists():
            raise RuntimeError(f"模型文件不存在：{mp}")
        self.cur_model = mp.name
        exe = str(config.SPEECHCPP_EXE)
        return [exe, "serve", str(mp), "--port", str(self.port), "--device", "gpu"], Path(exe).parent


llm_service = LLMService()
tts_service = TTSService()
BOTH = {"llm": llm_service, "tts": tts_service}


def get(name: str) -> _Service:
    return BOTH[name]


def stop_other(name: str) -> None:
    """8G 显存装不下两个模型：启动某一个之前先停掉另一个（若在跑）。"""
    other = "tts" if name == "llm" else "llm"
    st = BOTH[other].status()
    if st["state"] != "stopped":
        ok, msg = BOTH[other].stop()
        log.info(f"为显存让路，停止 {other}: ok={ok} {msg}")
        time.sleep(1.0)
    # 再确认显存已回落到能装下新模型（最多等 12 秒，等驱动回收）
    for _ in range(12):
        gm = gpu_memory()
        if not gm or gm["free_mb"] > 5000:
            break
        time.sleep(1.0)


def ensure_llm(ctl=None, tick=None, model: str | None = None) -> tuple[bool, str, bool]:
    """确保所选标注模型在线；在线但模型不一致时自动停掉旧模型换新模型。
    返回 (ok, msg, started_by_us)。"""
    desired = str(Path(model or selected_llm_path()))
    st = llm_service.status()
    if st["state"] == "ready":
        active = llm_active_model_id()
        if not active or llm_model_matches(active, desired):
            return True, "已在运行", False
        log.info(f"在线标注模型与所选不一致，自动切换 | 当前={active} | 目标={desired}")
        llm_service.stop()
    elif st["state"] in ("loading", "starting"):
        cur = str(llm_service.cur_model or "")
        if cur and not llm_model_matches(cur, desired):
            log.info(f"正在加载的标注模型与所选不一致，自动切换 | 当前={cur} | 目标={desired}")
            llm_service.stop()
        else:
            ok, msg = llm_service.wait_ready(config.LLM_START_TIMEOUT, tick=tick, ctl=ctl)
            return ok, msg, False
    stop_other("llm")
    ok, msg = llm_service.start(desired)
    if not ok:
        return False, msg, False
    ok, msg = llm_service.wait_ready(config.LLM_START_TIMEOUT, tick=tick, ctl=ctl)
    return ok, ("已启动" if ok else msg), True


def ensure_tts(model: str | None = None, ctl=None, tick=None) -> tuple[bool, str, bool]:
    st = tts_service.status()
    if st["state"] == "ready":
        return True, "已在运行", False
    if st["state"] in ("loading", "starting"):
        ok, msg = tts_service.wait_ready(config.TTS_START_TIMEOUT, tick=tick, ctl=ctl)
        return ok, msg, False
    stop_other("tts")
    ok, msg = tts_service.start(model)
    if not ok:
        return False, msg, False
    ok, msg = tts_service.wait_ready(config.TTS_START_TIMEOUT, tick=tick, ctl=ctl)
    return ok, ("已启动" if ok else msg), True