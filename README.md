# 小说朗读（单音色情感版）

整本书一个音色从第一个字读到最后，每一句按内容带情绪。项目本体仓库：**小说朗读**（GitHub 私有仓库 `xiaohuolangdu`）。

```
TXT/EPUB → 按章分块（250~800 字）→ 35B 逐块标情绪（只输出 text + emotion）
        → Qwen3-TTS 1.7B（speech.cpp，全书固定一个音色 + 固定采样种子，逐条发情绪指令）逐句合成 WAV
        → ffmpeg 按章拼接 → out/<书名>_<章节范围>.m4b / .mp3（M4B 带章节标记）
```

8G 显存互斥：35B 占 ~5.7GB、TTS 占 ~2.3GB，不能同时装下。一键朗读自动完成「起 35B → 标情绪 → 停 35B → 起 TTS → 合成 → 封装」。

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
2. 音色固定为样本对应的 **Serena**（温暖柔和的女声，全书只用这一个；要改就设环境变量 `VOICE`）。勾输出格式（M4B / MP3），点 **【▶ 一键朗读】**。
3. 任务面板显示：当前步骤、第 i/n 章、块/条进度、已用时间、预计剩余、速度、日志；可暂停/继续/停止（断点续传）。
4. 章节明细：每章可【看/改情绪稿】（改文本或情绪后该章作废重合成）、【重标】、【重合成】。
5. 【运行日志】可切任务日志 / 应用日志 / 标注模型日志 / 语音服务日志。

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
├─ work\<书名>_<hash>\ meta.json / chapters.json / voice.json / script\ch0001.json / wav\*.wav / synth\ch0001.wav|.json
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
| POST | `/api/book/{bid}/{script\|tts\|mux\|auto}` | 启动任务 |
| POST | `/api/book/{bid}/voice` | 改本书音色（网页已不显示，默认 Serena） |
| POST | `/api/job/{pause\|resume\|stop}` | 任务控制 |
| GET | `/api/logs/source?src=app\|llm\|tts` | 日志尾部 |
| GET | `/api/book/{bid}/output/{m4b\|mp3}` | 下载成品 |