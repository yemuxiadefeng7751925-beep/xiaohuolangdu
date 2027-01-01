"""ChatTTS 本地音色库独立页后端（/voicelib，不依赖某本书）。

职责：
- 读取本地音色库总表 .cache/chattts_speaker_evaluation_results.csv（编号/性别/年龄/风格/评分/排名 + emb_data），
  提供筛选、排序、分页；识别 speaker/ 目录里已加入的编号；
- 批量试听：emb_data 解码为 768 维 float32 说话人向量 → 写入 speaker/_vlpreview_*.csv 临时文件 →
  调 ChatTTS-ui /tts（save_speaker=0，按当前正式合成参数）→ finally 删除临时文件；不写入正式音色库；
- 加入音色库：只允许加入最近一次试听中已成功生成过音频的编号（“不能直接加入”），
  写入 speaker/<编号>[_<标签>].csv（原子写，不覆盖已有同号音色文件），随后现有音色选择链路即可看到。
- 总表里的性别/年龄/风格是自动标注，页面会明确提示可能错标，必须试听后人工确认。

注意：emb_data 是 base64 的 torch.save zip 包（archive/data/0 为原始 float32 字节），
项目 .venv 没装 torch，这里用标准库 zipfile + struct 解码，不引入新依赖。
"""
import base64
import csv
import io
import json
import logging
import os
import re
import secrets
import struct
import threading
import time
import zipfile
from pathlib import Path

import requests

from . import config
from .audio import normalize_wav, wav_duration
from .textutil import has_speakable

log = logging.getLogger("nr.voicelib")

VECTOR_DIM = 768
MAX_AUDITION_SEEDS = 50
TEXT_SEED_MIN = 1
TEXT_SEED_MAX = 0x7FFFFFFF
TEXT_MAX_CHARS = int(config.CHATTTS_MAX_CHARS)   # 与 ChatTTS 单条切块上限一致，同一段文本一次合成便于对比
DEFAULT_TEXT = "夜色慢慢沉下来，院子里的灯一盏接一盏亮了。白洁把书轻轻合上，抬头看了一眼窗外，声音平静地说：“今天的事，就到这里吧。”"
DEFAULT_TEXT_SEED = 42
PREVIEW_PREFIX = "_vlpreview_"
PAGE_SIZE_MAX = 200
GENDER_VOICE = {"男": "男声", "女": "女声"}
SORT_KEYS = ("score", "seed", "rank_long", "rank_multi", "rank_single",
             "gender_pct", "age_pct", "feature_pct")


class VoiceLibError(RuntimeError):
    pass


class VoiceLibBusy(VoiceLibError):
    pass


# ---------------- 通用 ----------------
def parse_seed(raw) -> int:
    """接受 1506 / '1506' / 'seed_1506'，统一成整数编号。"""
    if isinstance(raw, bool):
        raise ValueError("音色编号必须是整数")
    s = str(raw if raw is not None else "").strip()
    m = re.fullmatch(r"(?:seed_)?(\d+)", s)
    if not m:
        raise ValueError(f"音色编号不合法：{raw!r}")
    n = int(m.group(1))
    if n < 1 or n > 0x7FFFFFFF:
        raise ValueError(f"音色编号超出范围：{raw!r}")
    return n


def _head_key(name: str) -> str:
    """与 config._chattts_voice_group_key 同规则的数字前缀（1506_青年女声_温柔 → 1506）。"""
    head = name
    for sep in ("_", "-", " "):
        if sep in head:
            head = head.split(sep, 1)[0]
    return head if head.isdigit() else name


def _parse_dist(raw) -> list[dict]:
    """解析总表里的概率分布串，例如 '男:54.66;女:45.34' → 按分值从高到低。"""
    out = []
    for seg in str(raw or "").split(";"):
        seg = seg.strip()
        if not seg:
            continue
        name, sep, val = seg.partition(":")
        if not sep:
            continue
        name = name.strip()
        try:
            pct = float(val)
        except ValueError:
            continue
        if name:
            out.append({"name": name, "pct": round(pct, 2)})
    out.sort(key=lambda x: (-x["pct"], x["name"]))
    return out


def _fmt_pct(v: float) -> str:
    return f"{v:.0f}%" if abs(v - round(v)) < 0.05 else f"{v:.1f}%"


def _fmt_dist(parts: list[dict], default: str = "未标注") -> str:
    if not parts:
        return default
    return " / ".join(f"{p['name']} {_fmt_pct(p['pct'])}" for p in parts[:3])


def _safe_part(s) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "", str(s or ""))[:24]


def _descriptor(gender_main: str, age_main: str, feature_main: str) -> str:
    """生成与已有文件同风格的描述后缀，例如 青年 + 女声 + 温柔 → 青年女声_温柔。"""
    g = _safe_part(gender_main)
    a = _safe_part(age_main)
    f = _safe_part(feature_main)
    head = f"{a}{GENDER_VOICE.get(g, g)}" if (a or g) else ""
    return "_".join(x for x in (head, f) if x)


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _catalog_path() -> Path:
    return config.CHATTTS_VOICE_CATALOG


# ---------------- 总表索引（按 mtime+size 缓存，只在内存保留元数据） ----------------
_CAT_LOCK = threading.Lock()
_CAT = {"key": None, "rows": [], "by_seed": {}}


def _load_catalog() -> dict:
    p = _catalog_path()
    if not p.is_file():
        raise VoiceLibError(f"找不到本地音色库总表：{p}")
    try:
        st = p.stat()
    except OSError as e:
        raise VoiceLibError(f"读取音色库总表失败：{e}")
    key = (str(p), st.st_mtime_ns, st.st_size)
    with _CAT_LOCK:
        if _CAT["key"] == key:
            return _CAT
        rows = []
        by_seed = {}
        try:
            with p.open("r", encoding="utf-8-sig", newline="") as f:
                rd = csv.DictReader(f)
                for r in rd:
                    try:
                        seed = parse_seed(r.get("seed_id"))
                    except ValueError:
                        continue
                    gd = _parse_dist(r.get("gender"))
                    ad = _parse_dist(r.get("age"))
                    fd = _parse_dist(r.get("feature"))
                    gm = gd[0]["name"] if gd else ""
                    am = ad[0]["name"] if ad else ""
                    fm = fd[0]["name"] if fd else ""
                    desc = _descriptor(gm, am, fm)
                    row = {
                        "seed": seed,
                        "seed_id": f"seed_{seed}",
                        "score": _to_float(r.get("score")),
                        "rank_long": _to_float(r.get("rank_long")),
                        "rank_multi": _to_float(r.get("rank_multi")),
                        "rank_single": _to_float(r.get("rank_single")),
                        "gender_main": gm,
                        "age_main": am,
                        "feature_main": fm,
                        "gender_dist": gd,
                        "age_dist": ad,
                        "feature_dist": fd,
                        "gender_text": _fmt_dist(gd),
                        "age_text": _fmt_dist(ad),
                        "feature_text": _fmt_dist(fd),
                        "gender_pct": gd[0]["pct"] if gd else None,
                        "age_pct": ad[0]["pct"] if ad else None,
                        "feature_pct": fd[0]["pct"] if fd else None,
                        "desc": desc,
                        "suggested_file": f"{seed}_{desc}.csv" if desc else f"{seed}.csv",
                    }
                    rows.append(row)
                    if seed not in by_seed:
                        by_seed[seed] = row
        except OSError as e:
            raise VoiceLibError(f"读取音色库总表失败：{e}")
        _CAT.update(key=key, rows=rows, by_seed=by_seed)
        return _CAT


def _speaker_index() -> dict[int, list[str]]:
    """speaker 目录里已存在的音色文件，按数字前缀归并（同号多文件算一条）。"""
    d = config.CHATTTS_SPEAKER_DIR
    out: dict[int, list[str]] = {}
    try:
        if not d.is_dir():
            return out
        for p in d.iterdir():
            if not p.is_file() or p.suffix.lower() not in (".csv", ".pt"):
                continue
            if p.name.startswith(PREVIEW_PREFIX):
                continue
            head = _head_key(p.stem)
            if head.isdigit():
                out.setdefault(int(head), []).append(p.name)
    except OSError:
        pass
    for k in out:
        out[k].sort()
    return out


# ---------------- 向量解码 / 文件格式 ----------------
def decode_emb_data(emb_b64: str) -> list[float]:
    """base64 的 torch.save zip → 768 维 float32 列表；不依赖 torch。"""
    if not emb_b64:
        raise VoiceLibError("该条目没有嵌入向量数据（emb_data 为空）")
    try:
        raw = base64.b64decode(emb_b64)
    except Exception as e:
        raise VoiceLibError(f"emb_data base64 解码失败：{e}")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            bo = "little"
            if "archive/byteorder" in names:
                bo = z.read("archive/byteorder").decode("ascii", "ignore").strip() or "little"
            data_name = next((n for n in names if n.startswith("archive/data/")), None)
            if not data_name:
                raise VoiceLibError("emb_data 里找不到 archive/data 数据块")
            data = z.read(data_name)
    except zipfile.BadZipFile as e:
        raise VoiceLibError(f"emb_data 不是有效的 torch 保存包：{e}")
    if len(data) % 4 != 0:
        raise VoiceLibError("向量字节数不是 4 的倍数，无法按 float32 解码")
    dim = len(data) // 4
    if dim != VECTOR_DIM:
        raise VoiceLibError(f"向量维度不是 {VECTOR_DIM}（实际 {dim}），与 ChatTTS 说话人向量不匹配")
    fmt = ("<" if bo.startswith("little") else ">") + f"{dim}f"
    vals = list(struct.unpack(fmt, data))
    if any(v != v or v in (float("inf"), float("-inf")) for v in vals):
        raise VoiceLibError("向量里含 NaN/Inf，数据损坏")
    return vals


def format_speaker_csv(vals: list[float]) -> bytes:
    """ChatTTS-ui speaker CSV 格式：无表头、无索引、每行一个浮点数；沿用 pandas 的 CRLF 行尾。"""
    return ("\r\n".join(str(float(v)) for v in vals) + "\r\n").encode("utf-8")


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{secrets.token_hex(3)}")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _atomic_write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{secrets.token_hex(3)}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _load_emb_map(seeds: list[int]) -> dict[int, str]:
    """一次顺序读总表，只取出指定编号的 emb_data（总表约 15MB，不长期缓存在内存）。"""
    want = set(seeds)
    out: dict[int, str] = {}
    p = _catalog_path()
    if not p.is_file():
        raise VoiceLibError(f"找不到本地音色库总表：{p}")
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        for r in rd:
            try:
                s = parse_seed(r.get("seed_id"))
            except ValueError:
                continue
            if s in want:
                out[s] = r.get("emb_data") or ""
                if len(out) == len(want):
                    break
    missing = [s for s in seeds if s not in out]
    if missing:
        raise VoiceLibError("音色库总表里没有这些编号：" + "、".join(str(x) for x in missing))
    return out


# ---------------- 列表 / 元信息 ----------------
def list_catalog(q="", gender="", age="", only_new=False, only_added=False,
                 sort="score", order="", page=1, page_size=50) -> dict:
    cat = _load_catalog()
    rows = cat["rows"]
    idx = _speaker_index()
    qn = [term.strip().lower() for term in re.split(r"[,，/／、\s]+", str(q or "")) if term.strip()]
    gsel = str(gender or "").strip()
    asel = str(age or "").strip()

    def term_weight(r: dict, term: str):
        """搜索词在三条分布里的标签概率之和；命中不到或概率为 0 返回 None。

        不用格式化文本做子串匹配，避免“青年”命中“中年”之类误伤；
        混合分布按各标签真实概率参与加权，不直接排除。
        """
        if term == str(r["seed"]) or term == r["seed_id"].lower():
            return 100.0
        hit = False
        total = 0.0
        for key in ("gender", "age", "feature"):
            for p in r.get(f"{key}_dist") or []:
                if str(p["name"]).lower() == term:
                    hit = True
                    total += float(p["pct"])
        if not hit or total <= 0:
            return None
        return total

    def pure_label(r: dict, key: str, name: str) -> bool:
        """该维度必须只有一个标签且概率为 100%，混合标签（如女66.3/男33.7）不算符合。"""
        dist = r.get(f"{key}_dist") or []
        return len(dist) == 1 and str(dist[0]["name"]).lower() == name.lower() and dist[0]["pct"] == 100.0

    def match(r: dict) -> bool:
        if qn:
            # 搜索词必须命中真实标签；凡命中的维度都必须是单一 100% 标签。
            # 例如 2011 女66.3/男33.7、青年66.3/老年33.7，搜“女 青年 温柔”不入选。
            for term in qn:
                if term == str(r["seed"]) or term == r["seed_id"].lower():
                    continue
                hit = False
                for key in ("gender", "age", "feature"):
                    for p in r.get(f"{key}_dist") or []:
                        if str(p["name"]).lower() == term:
                            hit = True
                            if not pure_label(r, key, term):
                                return False
                if not hit:
                    return False
        if gsel:
            if gsel == "未标注":
                if r["gender_main"]:
                    return False
            elif not pure_label(r, "gender", gsel):
                return False
        if asel:
            if asel == "未标注":
                if r["age_main"]:
                    return False
            elif not pure_label(r, "age", asel):
                return False
        if only_new and r["seed"] in idx:
            return False
        if only_added and r["seed"] not in idx:
            return False
        return True

    flt = [r for r in rows if match(r)]

    def search_score(r: dict) -> float:
        return sum(term_weight(r, term) or 0.0 for term in qn)

    if qn:
        # 加权求和降序（权重相同，逐词概率相加），同分按编号升序，保证翻页全局顺序稳定。
        flt.sort(key=lambda r: (-search_score(r), r["seed"]))
        try:
            page = max(1, int(page))
            page_size = max(1, min(PAGE_SIZE_MAX, int(page_size)))
        except (TypeError, ValueError):
            page, page_size = 1, 50
        total = len(flt)
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, pages)
        start = (page - 1) * page_size
        return {
            "ok": True,
            "rows": [{**r, "added": r["seed"] in idx, "files": idx.get(r["seed"], [])} for r in flt[start:start + page_size]],
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": pages,
            "catalog_total": len(rows),
            "added_count": sum(1 for r in rows if r["seed"] in idx),
        }

    sort_key = sort if sort in SORT_KEYS else "score"
    rev = (order == "desc") if order in ("asc", "desc") else (sort_key == "score")

    def sk(r: dict):
        return r["seed"] if sort_key == "seed" else r[sort_key]

    valid = [r for r in flt if sk(r) is not None]
    missing = [r for r in flt if sk(r) is None]
    valid.sort(key=lambda r: float(sk(r)), reverse=rev)
    flt = valid + missing

    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = int(page_size)
    except (TypeError, ValueError):
        page_size = 50
    page = max(1, page)
    page_size = max(1, min(PAGE_SIZE_MAX, page_size))
    total = len(flt)
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    start = (page - 1) * page_size

    out = []
    for r in flt[start:start + page_size]:
        d = dict(r)
        files = idx.get(r["seed"], [])
        d["added"] = bool(files)
        d["files"] = files
        out.append(d)

    return {
        "ok": True,
        "rows": out,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
        "catalog_total": len(rows),
        "added_count": sum(1 for r in rows if r["seed"] in idx),
        "genders": sorted({r["gender_main"] for r in rows if r["gender_main"]}),
        "ages": sorted({r["age_main"] for r in rows if r["age_main"]}),
        "speaker_dir": str(config.CHATTTS_SPEAKER_DIR),
    }


def meta() -> dict:
    p = _catalog_path()
    exists = p.is_file()
    rows = []
    if exists:
        rows = _load_catalog()["rows"]
    idx = _speaker_index()
    return {
        "ok": True,
        "catalog_path": str(p),
        "catalog_exists": exists,
        "speaker_dir": str(config.CHATTTS_SPEAKER_DIR),
        "engine": config.tts_engine(),
        "engine_is_chattts": config.tts_engine() == "chattts",
        "total": len(rows),
        "added_count": sum(1 for r in rows if r["seed"] in idx),
        "genders": sorted({r["gender_main"] for r in rows if r["gender_main"]}),
        "ages": sorted({r["age_main"] for r in rows if r["age_main"]}),
        "max_audition": MAX_AUDITION_SEEDS,
        "text_max_chars": TEXT_MAX_CHARS,
        "text_seed_min": TEXT_SEED_MIN,
        "text_seed_max": TEXT_SEED_MAX,
        "default_text": DEFAULT_TEXT,
        "default_text_seed": DEFAULT_TEXT_SEED,
        "auditioned": sorted(_auditioned_seeds()),
        "job": current_job(),
        "busy": is_busy(),
    }


# ---------------- 试听任务 ----------------
_A_LOCK = threading.Lock()
_STATE = {"job": None, "cancel": None, "thread": None}
_ADD_LOCK = threading.Lock()


def _aud_root() -> Path:
    d = config.WORK_DIR / "voicelib" / "audition"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _job_dir(job_id: str) -> Path:
    return _aud_root() / job_id


def _cleanup_preview_files(max_age: float | None = None) -> int:
    """清掉异常退出残留的 _vlpreview_*.csv 临时向量文件；只动带本模块前缀的 csv。"""
    d = config.CHATTTS_SPEAKER_DIR
    n = 0
    try:
        if not d.is_dir():
            return 0
        now = time.time()
        for p in d.iterdir():
            if not p.is_file() or not p.name.startswith(PREVIEW_PREFIX) or p.suffix.lower() != ".csv":
                continue
            if max_age is not None:
                try:
                    if now - p.stat().st_mtime < max_age:
                        continue
                except OSError:
                    continue
            try:
                p.unlink()
                n += 1
            except OSError:
                pass
    except OSError:
        pass
    return n


def _public_item(it: dict, idx: dict[int, list[str]]) -> dict:
    d = dict(it)
    files = idx.get(int(d.get("seed") or 0), [])
    d["added"] = bool(files)
    d["files"] = files
    return d


def public_job(job: dict | None) -> dict | None:
    if not job:
        return None
    idx = _speaker_index()
    with _A_LOCK:
        d = {k: v for k, v in job.items() if not k.startswith("_")}
        d["items"] = [_public_item(it, idx) for it in job.get("items", [])]
    return d


def _persist_job(job: dict) -> None:
    jid = job.get("job_id")
    if not jid:
        return
    with _A_LOCK:
        snap = {k: v for k, v in job.items() if not k.startswith("_")}
        snap["items"] = [dict(x) for x in job.get("items", [])]
    try:
        _atomic_write_json(_job_dir(jid) / "job.json", snap)
        _atomic_write_json(_aud_root() / "latest.json", snap)
    except OSError:
        log.warning("音色库试听进度落盘失败", exc_info=True)


def _load_latest() -> dict | None:
    p = _aud_root() / "latest.json"
    if not p.is_file():
        return None
    try:
        job = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(job, dict) or not job.get("job_id"):
            return None
        if job.get("status") == "running":
            job["status"] = "error"
            job["error"] = "上次试听任务已中断（服务重启或页面关闭）"
            job["message"] = "上次试听任务已中断；已完成的试听音频仍可播放，确认后仍可加入音色库"
        return job
    except Exception:
        return None


def current_job() -> dict | None:
    with _A_LOCK:
        job = _STATE["job"]
    if job is not None:
        return public_job(job)
    return public_job(_load_latest())


def is_busy() -> bool:
    with _A_LOCK:
        j = _STATE["job"]
        return bool(j and j.get("status") == "running")


def _auditioned_seeds() -> set[int]:
    """所有试听任务里已成功生成音频、且音频文件仍存在的编号（加入音色库的前置条件）。
    不只认最近一次：上一批试听后还没加入的编号，再开新一批试听时仍然允许加入。"""
    jobs = []
    with _A_LOCK:
        if _STATE["job"] is not None:
            jobs.append(_STATE["job"])
    latest = _load_latest()
    if latest:
        jobs.append(latest)
    try:
        for p in _aud_root().glob("*/job.json"):
            try:
                j = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(j, dict):
                    jobs.append(j)
            except Exception:
                continue
    except OSError:
        pass
    out = set()
    for job in jobs:
        jid = job.get("job_id") or ""
        if not re.fullmatch(r"[0-9a-f]{8}", jid):
            continue
        for it in job.get("items", []):
            if it.get("status") != "done":
                continue
            try:
                seed = int(it.get("seed"))
            except (TypeError, ValueError):
                continue
            fname = it.get("file") or ""
            if fname and (_job_dir(jid) / fname).is_file():
                out.add(seed)
    return out


def _validate_text(raw) -> str:
    text = str(raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("请填写试听文本")
    if not has_speakable(text):
        raise ValueError("试听文本里没有可朗读的内容（只有空白或符号）")
    if len(text) > TEXT_MAX_CHARS:
        raise ValueError(
            f"试听文本请控制在 {TEXT_MAX_CHARS} 字以内（当前 {len(text)} 字）；多个音色要用同一段文本对比才公平")
    return text


def _validate_text_seed(raw) -> int:
    if raw is None or raw == "":
        return DEFAULT_TEXT_SEED
    if isinstance(raw, bool):
        raise ValueError("文本种子必须是整数")
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError("文本种子必须是 1 ~ 2147483647 的整数")
    if v < TEXT_SEED_MIN or v > TEXT_SEED_MAX:
        raise ValueError("文本种子必须在 1 ~ 2147483647 之间")
    return v


def _check_other_busy() -> None:
    """与其他占用 ChatTTS 显存的任务互斥（和 ChatTTS 独立页试听同一套检查口径）。"""
    from . import chatlab, chatseed, chatvoice, gptseed, pipeline, quickseed
    if pipeline.runner.job and pipeline.runner.job.status == "running":
        raise VoiceLibBusy("主页面有合成任务正在运行，等它结束或先停止再试听")
    if (chatseed.active_job_for() or chatvoice.active_job_for()
            or gptseed.active_job_for() or quickseed.active_job_for()):
        raise VoiceLibBusy("找种子或随机音色探索任务正在运行，等它结束或先停止再试听")
    if chatlab.is_busy():
        raise VoiceLibBusy("ChatTTS 功能独立页正在合成试听，等它结束或先中止再试听")


def _ensure_service() -> tuple[bool, str]:
    base = config.CHATTTS_BASE_URL.rstrip("/")
    try:
        r = requests.get(base + "/health", timeout=2.5)
        if r.status_code == 200:
            return True, ""
    except Exception:
        pass
    from . import modelctl
    ok, msg, _ = modelctl.ensure_tts(None)
    return ok, msg


def _synth_preview(voice_name: str, text: str, text_seed: int, params: dict) -> bytes:
    """用临时 speaker 名称调 ChatTTS-ui /tts（save_speaker=0，只读向量不写盘）。"""
    payload = {
        "text": text,
        "voice": voice_name,
        "custom_voice": 0,
        "wav": 1,
        "save_speaker": 0,
        "text_seed": int(text_seed),
        "log_tag": "音色库试听",
        **params,
    }
    url = config.CHATTTS_BASE_URL.rstrip("/") + "/tts"
    last: Exception | None = None
    for attempt in range(config.TTS_RETRIES + 1):
        try:
            r = requests.post(url, data=payload, timeout=config.CHATTTS_TIMEOUT)
            if r.status_code != 200:
                detail = r.text[:300]
                try:
                    j = r.json()
                    if isinstance(j, dict) and j.get("msg"):
                        detail = str(j["msg"])
                except Exception:
                    pass
                raise VoiceLibError(f"ChatTTS 返回 {r.status_code}: {detail}")
            data = r.content
            if data[:4] != b"RIFF":
                raise VoiceLibError(f"ChatTTS 返回的不是 WAV（前 80 字节: {data[:80]!r}）")
            return data
        except Exception as e:
            last = e
            if attempt < config.TTS_RETRIES:
                time.sleep(1.5 * (attempt + 1))
    raise VoiceLibError(f"合成失败（{config.TTS_RETRIES + 1} 次）: {type(last).__name__}: {last}")


def start_audition(body: dict) -> dict:
    body = body or {}
    if config.tts_engine() != "chattts":
        raise ValueError("当前不是 ChatTTS 模式：请先在主页面「朗读设置 → 语音引擎」切换到 ChatTTS 再试听")
    raw_seeds = body.get("seeds")
    if not isinstance(raw_seeds, (list, tuple)) or not raw_seeds:
        raise ValueError("请先勾选至少 1 个要试听的音色")
    seeds: list[int] = []
    for x in raw_seeds:
        s = parse_seed(x)
        if s not in seeds:
            seeds.append(s)
    if len(seeds) > MAX_AUDITION_SEEDS:
        raise ValueError(f"一次最多试听 {MAX_AUDITION_SEEDS} 个音色（当前 {len(seeds)} 个），请分批试听")
    text = _validate_text(body.get("text"))
    text_seed = _validate_text_seed(body.get("text_seed"))
    cat = _load_catalog()
    by_seed = cat["by_seed"]
    missing = [s for s in seeds if s not in by_seed]
    if missing:
        raise ValueError("音色库总表里没有这些编号：" + "、".join(str(x) for x in missing))
    with _A_LOCK:
        cur = _STATE["job"]
        if cur and cur.get("status") == "running":
            raise VoiceLibBusy("已有试听任务正在运行，等它完成或先点「停止试听」")
    _check_other_busy()
    _cleanup_preview_files()

    job_id = secrets.token_hex(4)
    jdir = _job_dir(job_id)
    jdir.mkdir(parents=True, exist_ok=True)
    now = time.time()
    items = []
    for s in seeds:
        row = by_seed[s]
        items.append({
            "seed": s, "seed_id": row["seed_id"], "status": "pending",
            "gender_text": row["gender_text"], "age_text": row["age_text"],
            "feature_text": row["feature_text"], "score": row["score"],
            "rank_long": row["rank_long"], "rank_multi": row["rank_multi"], "rank_single": row["rank_single"],
            "desc": row["desc"], "url": "", "file": "", "bytes": 0,
            "duration_s": None, "elapsed_s": None, "error": "",
        })
    job = {
        "job_id": job_id, "status": "running", "phase": "准备",
        "message": f"准备试听 {len(seeds)} 个音色…",
        "text": text, "text_chars": len(text), "text_seed": text_seed,
        "total": len(seeds), "done": 0, "error": "",
        "created_at": now, "finished_at": None, "items": items,
    }
    cancel = threading.Event()
    with _A_LOCK:
        _STATE["job"] = job
        _STATE["cancel"] = cancel
        _STATE["thread"] = None
    _persist_job(job)
    t = threading.Thread(target=_run_audition, args=(job, cancel, jdir, text, text_seed),
                         name=f"voicelib-audition-{job_id}", daemon=True)
    with _A_LOCK:
        _STATE["thread"] = t
    t.start()
    log.info(f"音色库试听开始 | job={job_id} | 音色 {len(seeds)} 个：{seeds} | 文本 {len(text)} 字 | 文本种子={text_seed}")
    return {"ok": True, "job": public_job(job)}


def _finalize(job: dict, status: str, message: str, error: str = "") -> None:
    with _A_LOCK:
        job["status"] = status
        job["phase"] = "已结束"
        job["message"] = message
        if error:
            job["error"] = error
        job["finished_at"] = time.time()
        cur = _STATE["job"]
        if cur is job:
            _STATE["cancel"] = None
    _persist_job(job)
    log.info(f"音色库试听结束 | job={job.get('job_id')} | 状态={status} | 完成 {job.get('done')}/{job.get('total')} | {message}")


def _run_audition(job: dict, cancel: threading.Event, jdir: Path, text: str, text_seed: int) -> None:
    total = len(job["items"])
    try:
        with _A_LOCK:
            job["phase"] = "启动语音服务"
            job["message"] = "正在确认 ChatTTS 语音服务在线…"
        _persist_job(job)
        ok, msg = _ensure_service()
        if not ok:
            _finalize(job, "error", f"ChatTTS 语音服务启动失败：{msg}", f"ChatTTS 语音服务启动失败：{msg}")
            return
        if config.tts_engine() != "chattts":
            _finalize(job, "error", "引擎已切换，试听任务终止", "引擎已切换")
            return
        seeds = [int(it["seed"]) for it in job["items"]]
        emb_map = _load_emb_map(seeds)
        params = config.chattts_formal_params()

        for i, it in enumerate(job["items"]):
            seed = int(it["seed"])
            if cancel.is_set():
                _finalize(job, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个音色")
                return
            if config.tts_engine() != "chattts":
                _finalize(job, "error", "引擎已切换，试听任务终止", "引擎已切换")
                return
            with _A_LOCK:
                it["status"] = "running"
                job["phase"] = "试听合成"
                job["message"] = f"正在合成第 {i + 1}/{total} 个音色（编号 {seed}）…"
            _persist_job(job)
            t0 = time.time()
            tmp_name = f"{PREVIEW_PREFIX}{job['job_id']}_{seed}_{secrets.token_hex(3)}"
            tmp_csv = config.CHATTTS_SPEAKER_DIR / f"{tmp_name}.csv"
            try:
                vals = decode_emb_data(emb_map[seed])
                _atomic_write_bytes(tmp_csv, format_speaker_csv(vals))
                raw = _synth_preview(tmp_name, text, text_seed, params)
                fname = f"voicelib_{seed}.wav"
                out = jdir / fname
                normalize_wav(raw, out)
                dur = None
                try:
                    dur = round(wav_duration(out), 2)
                except Exception:
                    pass
                with _A_LOCK:
                    it["status"] = "done"
                    it["url"] = f"/api/voicelib/audio/{job['job_id']}/{fname}"
                    it["file"] = fname
                    it["bytes"] = out.stat().st_size
                    it["duration_s"] = dur
                    it["elapsed_s"] = round(time.time() - t0, 2)
                    it["error"] = ""
                    job["done"] = i + 1
                    job["message"] = f"已完成 {i + 1}/{total}（编号 {seed}，时长 {dur if dur is not None else '?'} 秒）"
            except Exception as e:
                log.exception(f"音色库试听失败 | job={job.get('job_id')} | 编号={seed}")
                with _A_LOCK:
                    it["status"] = "error"
                    it["error"] = f"{type(e).__name__}: {e}"
                    it["elapsed_s"] = round(time.time() - t0, 2)
                    job["done"] = i + 1
                    job["message"] = f"已完成 {i + 1}/{total}（编号 {seed} 生成失败，继续下一个）"
            finally:
                try:
                    tmp_csv.unlink(missing_ok=True)
                except OSError:
                    pass
            _persist_job(job)
            log.info(
                f"音色库试听进度 | job={job.get('job_id')} | {i + 1}/{total} | 编号={seed} | 状态={it.get('status')} | "
                f"耗时={it.get('elapsed_s')}秒 | 时长={it.get('duration_s')}秒"
                + (f" | 失败={it.get('error')}" if it.get("error") else "")
            )
        if cancel.is_set():
            _finalize(job, "cancelled", f"已停止：完成 {job.get('done')}/{total} 个音色")
            return
        ok_n = sum(1 for x in job["items"] if x.get("status") == "done")
        _finalize(job, "done", f"试听完成：成功 {ok_n}/{total} 个；听完逐个确认后再点「加入音色库」")
    except Exception as e:
        log.exception(f"音色库试听任务异常 | job={job.get('job_id')}")
        _finalize(job, "error", f"试听失败：{type(e).__name__}: {e}", f"{type(e).__name__}: {e}")


def stop_audition() -> bool:
    with _A_LOCK:
        j = _STATE["job"]
        ev = _STATE["cancel"]
        if not j or j.get("status") != "running" or not ev:
            return False
        ev.set()
        j["message"] = "正在停止，等当前这条合成结束…"
    _persist_job(j)
    return True


def cancel_all() -> int:
    with _A_LOCK:
        j = _STATE["job"]
        ev = _STATE["cancel"]
        if j and j.get("status") == "running" and ev:
            ev.set()
            return 1
    return 0


def audio_path(job_id: str, fname: str) -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{8}", job_id or ""):
        return None
    if not re.fullmatch(r"voicelib_\d+\.wav", fname or ""):
        return None
    p = _job_dir(job_id) / fname
    return p if p.is_file() else None


# ---------------- 加入音色库 ----------------
def _add_result(seed: int, fname: str, already: bool) -> dict:
    stem = Path(fname).stem
    voice_id = f"{config.CHATTTS_VOICE_PREFIX}{stem}"
    label = f"ChatTTS 音色 {stem}"
    try:
        for o in config.chattts_voice_options():
            raw = config.chattts_voice_raw(o["id"])
            if _head_key(raw) == str(seed):
                voice_id = o["id"]
                label = o["label"]
                break
    except Exception:
        pass
    return {"ok": True, "seed": seed, "file": fname, "already": already,
            "voice": voice_id, "voice_id": voice_id, "label": label}


def add_voice(raw_seed) -> dict:
    """把试听确认过的编号写入 speaker 目录；必须先有最近一次试听成功生成的音频。"""
    seed = parse_seed(raw_seed)
    if seed not in _auditioned_seeds():
        raise ValueError(f"编号 {seed} 还没有试听音频：请先勾选并点「试听选中」，听完确认后再加入")
    existing = _speaker_index().get(seed, [])
    if existing:
        return _add_result(seed, existing[0], True)
    cat = _load_catalog()
    row = cat["by_seed"].get(seed)
    if not row:
        raise VoiceLibError(f"音色库总表里没有编号 {seed}")
    emb_map = _load_emb_map([seed])
    vals = decode_emb_data(emb_map[seed])
    fname = row["suggested_file"]
    path = config.CHATTTS_SPEAKER_DIR / fname
    with _ADD_LOCK:
        cur_files = _speaker_index().get(seed, [])
        if cur_files:
            return _add_result(seed, cur_files[0], True)
        _atomic_write_bytes(path, format_speaker_csv(vals))
        try:
            lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
            if len(lines) != VECTOR_DIM:
                raise VoiceLibError(f"写入的说话人向量行数不对（{len(lines)} 行，应为 {VECTOR_DIM} 行）")
        except Exception:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
    res = _add_result(seed, fname, False)
    log.info(
        f"音色库加入 | 编号={seed} | 文件={fname} | voice={res['voice']} | "
        f"自动标注(仅供参考)：性别={row['gender_text']} 年龄={row['age_text']} 风格={row['feature_text']} 评分={row['score']}"
    )
    return res
