# 小说朗读（单音色情感版）

整本书一个音色从第一个字读到最后，每一句按内容带情绪。项目本体仓库：**小说朗读**（GitHub 私有仓库 `xiaohuolangdu`）。

```
TXT/EPUB → 按章分块（250~800 字）→ 35B 逐块标情绪（只输出 text + emotion）
        → Qwen3-TTS 1.7B（speech.cpp，全书固定一个音色 + 固定采样种子，逐条发情绪指令）逐句合成 WAV
        → ffmpeg 按章拼接 → out/<书名>_<章节范围>.m4b / .mp3（M4B 带章节标记）
```

8G 显存互斥：35B 占 ~5.7GB、TTS 占 ~2.3GB，不能同时装下。批量生成自动完成「起 35B → 标情绪 → 停 35B → 起 TTS → 合成 → 封装」；只想听不想导出时，用网页顶部的【▶ 开始朗读】逐条现合成直接听。

## 启动

- 双击 `启动网页.bat`（无窗口后台，打开 http://127.0.0.1:8503）；或命令行：
  ```powershell
  cd I:\novel_reader_lite
  .venv\Scripts\python.exe -m app.server
  ```
- 停止：网页里点【停止】，或双击 `停止网页.bat`（杀掉网页进程与它起的模型子进程）。
- 关掉网页标签页约 4 秒后看门狗自动停掉任务和两个模型服务；刷新页面不会误停。

## 网页用法

1. 左侧选书 / 搜索 / 上传 TXT、EPUB，或填本地文件路径打开。
2. 音色固定为样本对应的 **Serena**（温暖柔和的女声，全书只用这一个；要改就设环境变量 `VOICE`）。
3. **▶ 开始朗读 / 继续朗读（直接听，不用先合成 MP3）**：
   - 网页按「每章情绪稿的每条」向后端要音频：`GET /api/book/{bid}/chapter/{idx}/line/{li}/audio`，后端第一次现合成这一条（约 1~3 秒，首次会顺带起语音服务），之后按内容 hash 命中缓存（`work/<bid>/live/*.wav`，段级缓存 `wav/*.wav` 共用）。
   - 前端队列播放：当前条播完自动取下一条，到章末自动进下一章；只读已有情绪稿的章节（没标情绪的章自动跳过）；可暂停 / 继续（⏸ 暂停 后按钮变 ▶ 继续播放）/ 停止。
   - **朗读进度记忆**：每开始念一条就把 `{chapter, line}` 存到服务端 `work/<bid>/progress.json`，刷新页面、关掉重开都会显示「上次听到：第 x 章 · 第 n/m 条」，点【▶ 继续朗读】接着念。
4. **章节勾选**：章节明细每行前有勾选框，表头可全选/全不选。**【⚡ 批量生成有声书】/【只标注情绪】/【只合成语音】/【只封装】只处理勾选的章节**（全部勾选 = 整本）；一行都没勾时会提示。行尾的【重标】【重合成】只针对该章。
5. 批量生成：勾选输出格式（M4B / MP3）点 **【⚡ 批量生成有声书】**：起 35B → 标情绪 → 停 35B → 起 TTS → 合成 → 封装。
6. 任务面板显示：当前步骤、第 i/n 章、块/条进度、已用时间、预计剩余、速度、日志；可暂停/继续/停止（断点续传）。
7. 章节明细：每章可【看/改情绪稿】（改文本或情绪后该章作废重合成）、【重标】、【重合成】。
8. 【运行日志】可切任务日志 / 应用日志 / 标注模型日志 / 语音服务日志。

> 跑批量任务和直接朗读共用 8G 显存 / 语音服务：任务运行时【开始朗读】会被禁用，点批量按钮会先停掉正在进行的朗读。

## 目录

```
I:\novel_reader_lite\
├─ app\
│  ├─ config.py        全部配置（环境变量同名覆盖）
│  ├─ server.py        FastAPI 网页服务 :8503 + 页面存活看门狗
│  ├─ pipeline.py      任务调度：情绪标注 / 语音合成 / 封装 / 一键朗读（暂停·停止·进度·ETA）
│  ├─ annotate.py      35B 逐块标情绪：断点续传、覆盖率校验、重试、规则兜底
│  ├─ prompts.py       情绪标注提示词（只输出 text + emotion）
│  ├─ jsonrepair.py    LLM 输出 JSON 提取/修复 + 归一成 {"text","emotion"}
│  ├─ segmenter.py     分块器（段落/句子边界断开）
│  ├─ textutil.py      编码识别、清洗、标点断句（不从句中硬切）
│  ├─ parsers\         TXT / EPUB 章节解析
│  ├─ modelctl.py      35B（llama-server :8686）与 speech.exe（:9967）进程管理、显存互斥
│  ├─ tts.py           Qwen3-TTS GGUF 适配器 + 情绪 → 朗读指令
│  ├─ synth.py         逐句合成、单句缓存、按章拼接、时长封顶
│  ├─ audio.py         WAV 统一 24k/mono/s16、拼接、淡出
│  ├─ mux.py           ffmpeg 封装 M4B（章节标记）/ MP3
│  ├─ library.py       书库扫描、工作目录、成品命名、每本书音色
│  ├─ logging_setup.py logs\app-日期.log、logs\error.log
│  └─ static\index.html 中文网页界面
├─ .venv\              独立 Python 3.11 环境（fastapi/uvicorn/requests/lxml/python-multipart）
├─ .cache\             pip/temp 缓存（不写 C 盘）
├─ work\<书名>_<hash>\ meta.json / chapters.json / voice.json / progress.json / script\ch0001.json / wav\*.wav / live\*.wav / synth\ch0001.wav|.json
├─ out\                成品 M4B / MP3
├─ books\              上传的书
├─ logs\               应用与模型日志
├─ 启动网页.bat / 启动网页.vbs / 停止网页.bat
└─ requirements.txt
```

语音引擎与 GGUF 权重不重复占盘，默认指向旧项目 `I:\novel_reader`（`SPEECHCPP_EXE`、`SPEECHCPP_MODEL_DIR` 可改）。

## 情绪稿格式

`work\<bid>\script\ch0001.json`

```json
{"index": 1, "title": "第一章", "blocks": 3, "fallback_blocks": 0, "chars": 1508,
 "lines": [
   {"text": "夜色沉了下来，巷子里只剩一盏灯。", "emotion": "低沉"},
   {"text": "你到底还想瞒我多久？", "emotion": "愤怒"}
 ]}
```

合成时每条 `emotion` 变成 speech.cpp 的 `instructions`（例：`用愤怒的语气和情绪朗读这段话。`），同一音色 + 同一 seed。

## 关键配置（`app/config.py`，环境变量同名覆盖）

| 变量 | 默认 | 说明 |
|---|---|---|
| `WEB_PORT` | `8503` | 网页端口（旧项目占 8502） |
| `NR_LIBRARY_DIRS` | `I:\sekuquanshuzhishiku\docs\色酷全书` | 书库扫描目录（分号分隔，只读） |
| `LLM_BASE_URL` | `http://127.0.0.1:8686/v1` | 标注模型 llama-server |
| `LLM_SERVER_EXE` | `F:\llama-b9686-bin-win-cuda-12.4-x64\llama-server.exe` | 推理引擎 |
| `LLM_MODEL_PATH` | `F:\AI-Models\Huihui-Qwen3.6-35B-A3B-abliterated-MTP-Q3_K\...Q3_K.gguf` | 标注模型 |
| `LLM_SERVER_ARGS` | `-np 1 -fa on --jinja --load-mode none --fit on --fit-target 2393 --fit-ctx 32768` | 启动参数 |
| `LLM_MTP_ARGS` | `--spec-type draft-mtp --spec-draft-n-max 2` | 模型名含 mtp 且未写 --spec-type 时追加 |
| `ENABLE_THINKING` | `0` | 关思考 |
| `BLOCK_TARGET` / `BLOCK_MAX` | `600` / `800` | 每块原文汉字数（下限 250） |
| `SPEECHCPP_EXE` | `I:\novel_reader\vendor\speech_cpp\speech.exe` | 语音引擎 |
| `SPEECHCPP_MODEL_DIR` | `I:\novel_reader\models\speechcpp` | GGUF 目录 |
| `SPEECHCPP_MODEL` | `Qwen3-TTS-12Hz-1.7B-CustomVoice-Q8_0.gguf` | 语音模型（0.6B 不支持情绪指令） |
| `SPEECHCPP_BASE_URL` | `http://127.0.0.1:9967` | 语音服务地址 |
| `TTS_MAX_CHARS` | `55` | 单段字数上限（只在标点处断） |
| `TTS_MIN_FREE_VRAM_MB` | `2600` | 合成前显存闸门 |
| `VOICE` | `Serena` | 全书唯一音色（按你给的样本选的 Serena：温暖柔和女声，约 5 字/秒） |
| `M4B_BITRATE` / `MP3_BITRATE` | `64k` / `64k` | 单声道语音码率 |
| `FFMPEG` | `D:\Subtitle Edit\ffmpeg\ffmpeg.exe` | 找不到依次试其他候选 |

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/overview?pid=&vis=` | 总览：服务状态、显存、磁盘、任务快照、音色列表 |
| POST | `/api/service/{llm\|tts}/{start\|stop}` | 手启/手停模型服务（先停另一个） |
| GET | `/api/books?q=&offset=&limit=&refresh=` | 书库搜索 |
| POST | `/api/books/open`、`/api/books/upload` | 按路径打开 / 上传导入 |
| GET/DELETE | `/api/book/{bid}` | 书详情（章节、进度、输出）/ 删除工作目录 |
| GET/POST | `/api/book/{bid}/chapter/{idx}` | 读/改某章情绪稿 |
| GET | `/api/book/{bid}/chapter/{idx}/line/{li}/audio` | **直接朗读**：取该章第 li 条（0 起）的 WAV，未缓存则现合成（首次会起语音服务）；任务运行中返回 409 |
| GET/POST | `/api/book/{bid}/progress` | **朗读断点**：读 `{progress:{chapter,line,ts}}` / 存 `{chapter,line}`（原子写 progress.json） |
| POST | `/api/book/{bid}/{script\|tts\|mux\|auto}` | 启动任务（`chapters` 传章节号数组只处理勾选的章节，`null`/省略 = 全部） |
| POST | `/api/book/{bid}/voice` | 改本书音色（网页已不显示，默认 Serena） |
| POST | `/api/job/{pause\|resume\|stop}` | 任务控制 |
| GET | `/api/logs/source?src=app\|llm\|tts` | 日志尾部 |
| GET | `/api/book/{bid}/output/{m4b\|mp3}` | 下载成品 |

## 可借鉴的开源项目（调研结论：没有同架构可直接替换的，只借交互/机制）

| 项目 | 技术栈 | 可借鉴点 | 本项目的落地 |
|---|---|---|---|
| [richardr1126/openreader](https://github.com/richardr1126/openreader) | Next.js + 自托管 TTS 服务 | 网页阅读器预加载后面的音频、服务端持久缓存、导出 m4b | 逐条取音频 + `live/`、`wav/` 服务端缓存（同句不重复合成） |
| [nikhilprasanth/Auris](https://github.com/nikhilprasanth/Auris) | Python Flask | 离线 TXT/EPUB 有声书、朗读同步高亮 | 朗读进度按「章+条」记录 |
| [mrj888/EchoRead](https://github.com/mrj888/EchoRead) | Swift | 本地优先、阅读位置记忆 | progress.json + 页面重开自动续播 |
| [abogen](https://github.com/abogen/abogen) | Python（Kokoro） | 段落切分 → 逐段合成 → 导出 | 已有（按标点断句 + 逐条合成） |
| [EasyVoice](https://gitee.com/liplog/easyVoice) | 流式 TTS 服务 | 边合成边播（流式返回） | 逐条请求 + 浏览器队列播放（按条天然支持先听） |
| TTSFlow（Firefox 扩展，闭源） | 浏览器扩展 | 跨章连续朗读、自动续下一章、记住位置 | 章末自动进下一章、断点续读 |

## 直接朗读的实现要点

- 后端 `synth.synth_line(work, idx, li, line, voice, adapter)`：单条（text+emotion）→ 段级合成（`wav/<key>.wav` 缓存）→ 拼成 `live/ch{章}_{条}_{hash}.wav`；hash 含规则版本、引擎、音色、情绪、文本，改稿或换音色自动换新文件。
- 前端 `playLoop()`：`fetch` 这一条 → `Audio` 播放 → `onended` 后取下一条；每开始一条 `saveProgress()`（POST `/progress`，250ms 防抖）；暂停只是 `audio.pause()`（保留当前条，继续时 `audio.play()`）；停止/换书/开任务都会 `stopPlay()` 使当前循环失效。
- 首次点击会触发 `ensure_tts()` 启动语音服务（停掉 35B 让出显存），看门狗照旧在页面关闭后停掉服务。