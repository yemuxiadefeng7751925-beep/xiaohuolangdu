"""日志：logs/app-YYYY-MM-DD.log（INFO+，按天切）、logs/error.log（ERROR+ 堆栈，2MB×3 轮转）、控制台。

日志管理策略：
  · app-YYYY-MM-DD.log：每天一个文件（跨过零点自动换新文件），保留 LOG_KEEP_DAYS 天（默认 14），
    启动和跨天时删除超期的旧日日志。
  · error.log：RotatingFileHandler，单文件 2MB，最多 3 份（error.log / .1 / .2）。
  · 服务日志 llm-server.log / speechcpp-serve.log、web.out.log / web.err.log：追加写，
    超过 LOG_MAX_MB（默认 5MB）时在启动/服务重启前轮转成 .log.1（只留 1 份旧的，再旧的覆盖）。
"""
import logging
import os
import sys
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import config

_configured = False


def rotate_if_big(path: Path, max_bytes: int, backups: int = 1) -> bool:
    """单文件超过 max_bytes 就轮转：path → path.1（更旧的依次后移，只留 backups 份）。失败（文件被占用等）返回 False，不抛异常。"""
    try:
        if not path.exists() or path.stat().st_size <= max_bytes:
            return False
        p = Path(path)
        for i in range(backups, 1, -1):
            src, dst = p.with_name(f"{p.name}.{i - 1}"), p.with_name(f"{p.name}.{i}")
            if src.exists():
                os.replace(src, dst)
        os.replace(p, p.with_name(f"{p.name}.1"))
        return True
    except OSError:
        return False


def purge_old_day_logs(log_dir: Path, keep_days: int) -> list[str]:
    """删除超过保留天数的 app-YYYY-MM-DD.log（keep_days 含今天）。返回被删文件名。"""
    removed: list[str] = []
    if keep_days <= 0:
        return removed
    today = datetime.now().date()
    for p in sorted(Path(log_dir).glob("app-????-??-??.log")):
        try:
            d = datetime.strptime(p.stem[4:], "%Y-%m-%d").date()
        except ValueError:
            continue
        if (today - d).days >= keep_days:
            try:
                p.unlink()
                removed.append(p.name)
            except OSError:
                pass
    return removed


class DailyFileHandler(logging.FileHandler):
    """按天切文件：app-YYYY-MM-DD.log。跨过零点自动换到新一天的文件，跨天时顺手清理超期旧日志。"""

    def __init__(self, log_dir: Path):
        self.log_dir = Path(log_dir)
        self._date = datetime.now().strftime("%Y-%m-%d")
        super().__init__(self.log_dir / f"app-{self._date}.log", encoding="utf-8")

    def emit(self, record):
        d = datetime.now().strftime("%Y-%m-%d")
        if d != self._date:
            self.acquire()
            try:
                if d != self._date:
                    self.stream.close()
                    self._date = d
                    self.baseFilename = str(self.log_dir / f"app-{d}.log")
                    self.stream = self._open()
                    purge_old_day_logs(self.log_dir, config.LOG_KEEP_DAYS)
            finally:
                self.release()
        super().emit(record)


def cleanup_logs() -> list[str]:
    """启动时整理日志：轮转超大的服务日志 + 删除超期的日日志。返回被删文件名。"""
    config.ensure_dirs()
    max_bytes = int(config.LOG_MAX_MB * 1024 * 1024)
    for name in ("web.out.log", "web.err.log", "llm-server.log", "speechcpp-serve.log"):
        rotate_if_big(config.LOGS_DIR / name, max_bytes, backups=1)
    return purge_old_day_logs(config.LOGS_DIR, config.LOG_KEEP_DAYS)


def setup() -> None:
    global _configured
    if _configured:
        return
    _configured = True
    config.ensure_dirs()
    cleanup_logs()
    root = logging.getLogger("nr")
    root.setLevel(logging.INFO)
    root.propagate = False
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s", "%Y-%m-%d %H:%M:%S")

    fh = DailyFileHandler(config.LOGS_DIR)
    fh.setLevel(logging.INFO)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    eh = RotatingFileHandler(config.LOGS_DIR / "error.log", maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8")
    eh.setLevel(logging.ERROR)
    eh.setFormatter(fmt)
    root.addHandler(eh)

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    # 第三方库降噪
    for name in ("uvicorn.access", "urllib3", "httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


def tail_logs(lines: int = 300, level: str = "all") -> str:
    """返回最近 N 行日志，最新的在最上面（网页【运行日志】直接从头往下看）。"""
    lines = max(10, min(int(lines), 2000))
    path = config.LOGS_DIR / "error.log" if level == "error" else config.LOGS_DIR / f"app-{datetime.now():%Y-%m-%d}.log"
    if not path.exists():
        return "（暂无日志）"
    data = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(reversed(data[-lines:]))