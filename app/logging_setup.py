"""日志：logs/app-YYYY-MM-DD.log（INFO+）、logs/error.log（ERROR+ 堆栈）、控制台。"""
import logging
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler

from . import config

_configured = False


def setup() -> None:
    global _configured
    if _configured:
        return
    _configured = True
    config.ensure_dirs()
    root = logging.getLogger("nr")
    root.setLevel(logging.INFO)
    root.propagate = False
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s", "%Y-%m-%d %H:%M:%S")

    day_file = config.LOGS_DIR / f"app-{datetime.now():%Y-%m-%d}.log"
    fh = logging.FileHandler(day_file, encoding="utf-8")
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
    """返回最近 N 行日志，网页右上角【日志】用。"""
    lines = max(10, min(int(lines), 2000))
    path = config.LOGS_DIR / "error.log" if level == "error" else config.LOGS_DIR / f"app-{datetime.now():%Y-%m-%d}.log"
    if not path.exists():
        return "（暂无日志）"
    data = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(data[-lines:])