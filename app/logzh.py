"""把推理引擎日志（llama-server / speech.cpp）的常见英文行翻成中文，供网页【运行日志】展示。
只做展示层翻译：日志文件本身仍保留引擎原文，方便排查；匹配不到的行原样返回，不丢信息。"""
import re

_LEVEL = {"I": "信息", "W": "警告", "E": "错误", "D": "调试", "T": "追踪"}


def _fmt_llama_body(rest: str) -> str:
    """翻译 llama-server 单行（去掉时间戳和级别后的部分）。匹配不到返回 None。"""
    # 引擎日志带列对齐，词之间经常有多个空格；先压成单空格，下面的正则统一按单空格写
    s = re.sub(r"\s+", " ", rest).strip()

    # ---- 槽位生命周期 ----
    m = re.search(r"slot launch_slot_: id (\d+) \| task (-?\d+) \| processing task, is_child = (\d+)", s)
    if m:
        return f"槽位启动：槽位 {m.group(1)} ｜ 任务 {m.group(2)} ｜ 开始处理任务（子任务={m.group(3)}）"
    m = re.search(r"slot select: id (\d+) \| task (-?\d+) \| selected slot by LCP similarity, f_sim_best = ([\d.]+) \(> ([\d.]+) thold\), f_keep = ([\d.]+)", s)
    if m:
        return (f"槽位选择：槽位 {m.group(1)} ｜ 任务 {m.group(2)} ｜ 按最长公共前缀相似度选中槽位"
                f"（最高相似度 {m.group(3)} > 阈值 {m.group(4)}，保留旧前缀比例 {m.group(5)}）")
    m = re.search(r"slot select: id (\d+) \| task (-?\d+) \| selected slot by LRU, n_tokens = (\d+), t_last = (-?\d+)", s)
    if m:
        return f"槽位选择：槽位 {m.group(1)} ｜ 任务 {m.group(2)} ｜ 按最久未使用(LRU)选中槽位（已有 {m.group(3)} 词，上次使用 {m.group(4)}）"
    m = re.search(r"slot release: id (\d+) \| task (-?\d+) \| stop processing: n_tokens = (\d+), truncated = (\d+)", s)
    if m:
        trunc = "未截断" if m.group(4) == "0" else "发生截断"
        return f"槽位释放：槽位 {m.group(1)} ｜ 任务 {m.group(2)} ｜ 处理结束：共 {m.group(3)} 词，{trunc}（截断标记={m.group(4)}）"
    m = re.search(r"stop: cancel task, id_task = (\d+)", s)
    if m:
        return f"停止：取消任务 id_task={m.group(1)}"

    # ---- 耗时/速度统计 ----
    m = re.search(r"slot print_timing: id (\d+) \| task (-?\d+) \| (.*)", s)
    if m:
        sid, tid, body = m.group(1), m.group(2), m.group(3).strip()
        pre = f"耗时统计：槽位 {sid} ｜ 任务 {tid} ｜ "
        x = re.match(r"n_gen =\s*(\d+), tg =\s*([\d.]+) t/s, tg_3s =\s*([\d.]+) t/s", body)
        if x:
            return pre + f"已生成 {x.group(1)} 词，生成速度 {x.group(2)} 词/秒（近 3 秒 {x.group(3)} 词/秒）"
        x = re.match(r"prompt eval time =\s*([\d.]+) ms /\s*(\d+) tokens \(\s*([\d.]+) ms per token,\s*([\d.]+) tokens per second\)", body)
        if x:
            return pre + f"提示词处理：耗时 {float(x.group(1)) / 1000:.2f} 秒 / {x.group(2)} 词（每词 {x.group(3)} 毫秒，{x.group(4)} 词/秒）"
        x = re.match(r"eval time =\s*([\d.]+) ms /\s*(\d+) tokens \(\s*([\d.]+) ms per token,\s*([\d.]+) tokens per second\)", body)
        if x:
            return pre + f"生成阶段：耗时 {float(x.group(1)) / 1000:.2f} 秒 / {x.group(2)} 词（每词 {x.group(3)} 毫秒，{x.group(4)} 词/秒）"
        x = re.match(r"total time =\s*([\d.]+) ms /\s*(\d+) tokens", body)
        if x:
            return pre + f"总耗时 {float(x.group(1)) / 1000:.2f} 秒 / 共 {x.group(2)} 词"
        x = re.match(r"draft acceptance = ([\d.]+) \(\s*(\d+) accepted /\s*(\d+) generated\), mean len =\s*([\d.]+)", body)
        if x:
            return pre + (f"投机解码草稿接受率 {float(x.group(1)) * 100:.2f}%（接受 {x.group(2)} / 生成 {x.group(3)}），"
                          f"平均每轮采纳 {x.group(4)} 词")
        x = re.match(r"graph reallocs =\s*(\d+) /\s*(\d+)", body)
        if x:
            return pre + f"计算图重新分配：同尺寸 {x.group(1)} 次 / 变尺寸 {x.group(2)} 次"
        x = re.match(r"graphs reused =\s*(\d+)", body)
        if x:
            return pre + f"计算图复用 {x.group(1)} 次"
        x = re.match(r"prompt processing, n_tokens =\s*(\d+), progress =\s*([\d.]+), t =\s*([\d.]+) s /\s*([\d.]+) tokens per second", body)
        if x:
            return pre + f"提示词处理进度：已处理 {x.group(1)} 词（{float(x.group(2)) * 100:.0f}%），用时 {x.group(3)} 秒，{x.group(4)} 词/秒"
        return pre + body

    # ---- 模型加载/初始化 ----
    m = re.search(r"common_speculative_init_result: creating MTP draft context against the target model '([^']+)'", s)
    if m:
        return f"投机解码：为目标模型创建 MTP 草稿上下文（{m.group(1)}）"
    m = re.search(r"common_speculative_init_result: loading draft model '([^']+)'", s)
    if m:
        return f"投机解码：加载草稿模型（{m.group(1)}）"
    m = re.search(r"load_model: loading model '([^']+)'", s)
    if m:
        return f"加载模型：{m.group(1)}"
    m = re.search(r"load_model: initializing, n_slots = (\d+), n_ctx_slot = (\d+), kv_unified = '(\w+)'", s)
    if m:
        kv = "是" if m.group(3).lower() == "true" else "否"
        return f"模型初始化：槽位数={m.group(1)}，单槽上下文长度={m.group(2)} 词，KV 统一={kv}"
    if "prompt sharing between slots is disabled: single slot" in s:
        return "模型初始化：槽位之间不共享提示词缓存（单槽模式）"
    if "server_run_i: model loaded" in s:
        return "模型加载完成"
    m = re.search(r"server_on_li: listening on (http\S+)", s)
    if m:
        return f"服务已就绪，开始监听：{m.group(1)}"
    if "llama_server: initializing" in s:
        return "推理服务：初始化中…"
    if "server_setup: security:" in s and "no API key" in s:
        return "服务设置：未设置 API Key 且允许所有来源（仅本机使用，正常）"
    m = re.search(r"init: llama threadpool init, n_threads = (\d+)", s)
    if m:
        return f"线程池初始化：线程数={m.group(1)}"
    if "chat template supports preserving reasoning" in s:
        return "初始化：聊天模板支持保留思考内容（默认开启）"
    m = re.search(r"making room for prompt cache entry, removing oldest entry \(size = ([\d.]+) MiB\)", s)
    if m:
        return f"内存分配：提示词缓存已满，删除最旧一条腾位置（大小 {m.group(1)} MB）"
    if "slot launch_slot_" in s:
        return None
    return None


def _fmt_speech_body(s: str) -> str:
    """翻译 speech.cpp（Qwen3-TTS 语音服务）单行。匹配不到返回 None。"""
    s = re.sub(r"[ \t]+", " ", s).strip()
    m = re.match(r"^(?:(\d{2}:\d{2}:\d{2}) )?===== (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) start \| (.*) =====$", s)
    if m:
        prefix = f"{m.group(1)} " if m.group(1) else ""
        return f"{prefix}===== {m.group(2)} 启动语音服务 | {m.group(3)} ====="
    m = re.match(r"^speech\.cpp ([\d.]+) · serve$", s)
    if m:
        return f"语音引擎版本 {m.group(1)} · 服务模式"
    m = re.match(r"^\s*(\S+)\s+synthesis\s+(\S+)\s+([\d.]+) s$", s)
    if m:
        return f"模型 {m.group(1)}（合成任务）在 {m.group(2)} 加载完成，耗时 {m.group(3)} 秒"
    m = re.match(r"^\s*Ready at (http\S+)$", s)
    if m:
        return f"服务已就绪：{m.group(1)}"
    m = re.match(r"^\s*API at (http\S+); Ctrl-C stops the server$", s)
    if m:
        return f"接口地址：{m.group(1)}；按 Ctrl-C 停止服务"
    m = re.match(r"^(\d{2}:\d{2}:\d{2})\s+(GET|POST)\s+(\S+)\s+(\d{3})\s*(.*)$", s)
    if m:
        t, method, path, code, extra = m.groups()
        names = {"/health": "健康检查", "/v1/models": "查询模型列表", "/v1/audio/speech": "语音合成"}
        name = names.get(path, path)
        if path == "/v1/audio/speech" and code == "200":
            x = re.search(
                r"voice (\S+), seed (\d+): waited ([\d.]+) s, time to first audio ([\d.]+) s, "
                r"([\d.]+) s of audio in ([\d.]+) s", extra)
            if x:
                voice, seed, waited, first, dur, cost = x.groups()
                try:
                    speed = float(dur) / max(1e-6, float(cost))
                    speed_txt = f"，约 {speed:.2f} 倍实时"
                except Exception:
                    speed_txt = ""
                return (f"{t} 语音合成成功：音色 {voice}，种子 {seed} ｜ 排队 {waited} 秒，"
                        f"首段音频 {first} 秒，生成 {dur} 秒音频用时 {cost} 秒{speed_txt}")
        status = "成功" if code == "200" else ("请求错误" if code == "400" else f"状态码 {code}")
        return f"{t} {name}：{status}（{method} {path} → {code}）"
    return None


def translate_line(line: str) -> str:
    """把一行引擎日志翻成中文；识别不了的原样返回。"""
    raw = line.rstrip("\r\n")
    if not raw.strip():
        return raw
    s = raw.strip()

    # 1) llama-server：分.秒.毫秒.微秒(相对启动时间) + 级别 + 组件 + 正文
    m = re.match(r"^(\d+\.\d+\.\d+\.\d+)\s+([IWEDT])\s+(.*)$", s)
    if m:
        ts, lv, rest = m.group(1), m.group(2), m.group(3)
        zh = _fmt_llama_body(rest)
        lv_zh = _LEVEL.get(lv, lv)
        if zh:
            return f"{ts} [{lv_zh}] {zh}"
        # 认不出的行保留原文，只把级别换成中文
        return f"{ts} [{lv_zh}] {rest}"

    # 2) speech.cpp 日志（多数带 HH:MM:SS 前缀，或启动横幅/命令行）
    zh = _fmt_speech_body(s)
    if zh:
        return zh
    return raw


def translate_text(text: str) -> str:
    return "\n".join(translate_line(ln) for ln in (text or "").splitlines())