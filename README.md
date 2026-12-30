# 小说朗读（单音色情感版）

整本书一个音色从第一个字读到最后，每一句按内容带情绪。项目本体仓库：**小说朗读**（GitHub 私有仓库 `xiaohuolangdu`）。

```
TXT/EPUB/CHM → 按章分块（250~800 字）→ 35B 逐块标情绪（只输出 text + emotion）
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
  - **重启服务不新开网页**：前端心跳最多每秒写一次 `.cache\ui_alive.json`；重启时最近 90 秒（`UI_ALIVE_FRESH` 可改）内有心跳 = 旧网页还开着 → 不再弹浏览器标签，旧页面自己重连（`fetchLine` 遇到连不上每 0.6~1.5 秒重试，最多约 4 分钟，状态栏显示「网页服务重启中，自动重连…」，重连后接着念）；没有旧网页才正常弹浏览器。`启动网页.bat` 在端口已监听时也用 `GET /api/ui/alive`（返回 `1`/`0`）判断，旧页在就不再 `start` 新标签。
- 停止：网页里点【停止】，或双击 `停止网页.bat`（杀掉网页进程与它起的模型子进程，并删掉 `.cache\ui_alive.json`，下次启动会正常弹浏览器）。
- 关掉网页标签页约 4 秒后看门狗自动停掉任务和两个模型服务；刷新页面不会误停。

## 网页用法

1. 左侧选书 / 搜索 / 上传 TXT、EPUB、CHM，或填本地文件路径打开。
   - CHM 由 7-Zip 解包到 `.cache\chm\chm_<hash>\`（只解 .hhc/.hhk/.htm/.html/.txt 和 `*/js/page.js`，按文件大小+修改时间校验，第二次直接读缓存）。书库模板的 CHM（如色库全书）按「书目录 → txt 页」展开，页序/标题/分组取 `js/page.js` 与 txt 页头锚文本；标准 CHM 按 `.hhc` 目录顺序抽 htm 页。7z.exe 路径可用环境变量 `CHM_7Z` 改，缓存目录用 `CHM_CACHE_DIR` 改，解包超时用 `CHM_EXTRACT_TIMEOUT` 改（秒，默认 1800）。
2. 音色固定为样本对应的 **Serena**（温暖柔和的女声，全书只用这一个；要改就设环境变量 `VOICE`）。
3. **▶ 开始朗读 / 继续朗读（直接听，不用先合成 MP3）**：
   - 网页按「每章情绪稿的每条」向后端要音频：`GET /api/book/{bid}/chapter/{idx}/line/{li}/audio`，后端第一次现合成这一条（约 1~3 秒，首次会顺带起语音服务），之后按内容 hash 命中缓存（`work/<bid>/live/*.wav`，段级缓存 `wav/*.wav` 共用）。**已缓存（整条 wav 或每一段 wav 都在）的条目直接返回，不体检也不拉起语音模型**——全部合成好后纯听书不占显存，语音服务没开也能播。
   - **边播边预生成**：「预取后 N 条」是跟随播放位置的**滑动窗口**，不是一个固定总数：播放每前进一条，后台就向后找窗口内第一条还没缓存的条目补上（`prefetchLoop`，同一句只发一次请求、后端串行合成）。启动/换播放位置时先用 `GET /api/book/{bid}/chapter/{idx}/ready` 拿窗口覆盖章节的整章就绪表：后端磁盘已有音频的条目直接计入「已预生成」，**不逐条请求、不重复下载、也不会起语音模型**；只有就绪表里 `false` 的条目才真的去请求合成（并会拉起语音服务）。窗口内已备好的数量 = 从当前条往后连续已备好的条数（跨章按勾选顺序数到范围末尾为止），所以满盘缓存时数字一次跳到真实值，不会在后台标签页里慢慢爬。N 在播放条「预取后 __ 条」里直接改（1~99999，默认 3，存浏览器 localStorage，改完立刻生效）。两层缓冲：最近 3 条取回内存（`P.cache`）保证秒接，更远的只让后端生成落到 `work/<bid>/live/*.wav` 磁盘缓存（`P.warm`，浏览器不留音频数据，不占内存）。播完当前条立刻接上下一条，不用等合成；状态栏显示「朗读中 · 已预生成后 N 条」。
   - **跨章按勾选顺序继续**：一章读完自动进「勾选范围内」下一个有情绪稿的章节（没勾选的、没情绪稿的章节跳过）；勾选范围内读完就停，提示「已读完勾选的章节」（整本全选时提示「已读完整本书」）。勾选按书记在浏览器 localStorage，刷新/重开接着上次的勾选。
   - **CHM 分级预览**：书库模板 CHM（如色库全书）解析时把解包目录层级写进 `meta.tree`（顶层分类 → 子分类 → 篇目，篇目是连续章节号范围，如 都市生活 2136 篇、乱伦下还有 叔嫂篇/母女篇…）。左侧“章节目录”和“章节明细”按层级浏览：先列分类（篇数/已标注/已合成），点进子分类，最底层才是篇目；每一层只渲染当前页（每页 100 条），不再把 23248 篇一次性塞进 DOM。分类信息与每章原页路径（`chapter_src.json`）只在解析时生成；读单章直接读解包后的那一页 txt，不开整本 `chapters.json`。没有分类层级的 TXT/EPUB/普通 CHM 仍是平铺列表，超过 100 章同样分页。
   - 断点在勾选范围内就从上次听到的那条接着念；断点不在勾选范围内就从勾选的第一个可朗读章第 1 条开始。可暂停 / 继续（⏸ 暂停 后按钮变 ▶ 继续播放）/ 停止。
   - **朗读进度记忆**：每开始念一条就把 `{chapter, line}` 存到服务端 `work/<bid>/progress.json`，刷新页面、关掉重开都会显示「上次听到：第 x 章 · 第 n/m 条」，点【▶ 继续朗读】接着念。
4. **章节勾选**：章节明细每行前有勾选框，表头可全选/全不选。**朗读范围与顺序、【⚡ 批量生成有声书】/【只标注情绪】/【只合成语音】/【只封装】都按勾选章节走**（全部勾选 = 整本）；一行都没勾时会提示。行尾的【重标】【重合成】只针对该章。
   - **本书内搜索**：阅读页左侧目录顶部的搜索框（`GET /api/book/{bid}/search?q=…`）同时搜篇名和正文，返回命中总数 + 前 200 篇（命中的关键词高亮 + 正文片段 + 所属分类），点结果直接打开那一章；搜索时侧栏和“章节明细”都切到结果视图，点“退出搜索”回到分类浏览。色库全书 2 万多篇 / 1.5 亿字整本扫一遍约 1.7 秒，同一关键词结果缓存 2 分钟（再次搜索约 70ms）。
5. 批量生成：勾选输出格式（M4B / MP3）点 **【⚡ 批量生成有声书】**：起 35B → 标情绪 → 停 35B → 起 TTS → 合成 → 封装。
6. 任务面板显示：当前步骤、第 i/n 章、块/条进度、已用时间、预计剩余、速度、日志；可暂停/继续/停止（断点续传）。
7. 章节明细：每章可【看/改情绪稿】（改文本或情绪后该章作废重合成）、【重标】、【重合成】。
8. 【运行日志】可切任务日志 / 应用日志 / 标注模型日志 / 语音服务日志。**最新在最上面**；只有正在看日志时（日志页签激活 + 面板可见 + 浏览器标签在前台 + 日志正文停在顶部）才约每 1.6 秒自动刷新，切到别的页签/后台、或把日志往下翻看旧行时不刷新（内容没变也不重写）；日志源按钮条固定在面板顶部不随日志滚动。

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
│  ├─ parsers\         TXT / EPUB / CHM 章节解析（chm.py：7-Zip 解包 → page.js / .hhc 取顺序标题 → 抽正文）
│  ├─ modelctl.py      35B（llama-server :8686）与 speech.exe（:9967）进程管理、显存互斥
│  ├─ tts.py           Qwen3-TTS GGUF 适配器 + 情绪 → 朗读指令
│  ├─ synth.py         逐句合成、单句缓存、按章拼接、时长封顶
│  ├─ audio.py         WAV 统一 24k/mono/s16、拼接、淡出
│  ├─ mux.py           ffmpeg 封装 M4B（章节标记）/ MP3
│  ├─ library.py       书库扫描、工作目录、成品命名、每本书音色
│  ├─ logging_setup.py logs\app-日期.log、logs\error.log
│  └─ static\index.html 中文网页界面
├─ .venv\              独立 Python 3.11 环境（fastapi/uvicorn/requests/lxml/python-multipart）
├─ .cache\             pip/temp 缓存 + CHM 解包缓存（.cache\chm\，不写 C 盘）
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
| `NR_LIBRARY_DIRS` | `I:\sekuquanshuzhishiku\docs` | 书库扫描目录（分号分隔，只读；递归扫描子目录，TXT / EPUB / CHM 都在这里扫到） |
| `LLM_BASE_URL` | `http://127.0.0.1:8686/v1` | 标注模型 llama-server |
| `LLM_SERVER_EXE` | `F:\llama-b9686-bin-win-cuda-12.4-x64\llama-server.exe` | 推理引擎 |
| `LLM_MODEL_PATH` | `F:\AI-Models\Huihui-Qwen3.5-9B-abliterated.Q4_K_M\Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf` | 标注模型（默认 Qwen3.5-9B dense；换回 `...35B-A3B-abliterated-MTP...` 会按路径自动改用 MTP 参数） |
| `LLM_SERVER_ARGS` | `-np 1 -fa on --jinja --load-mode none` | 公共启动参数 |
| `LLM_MTP_ARGS` | `--fit on --fit-target 2393 --fit-ctx 8192 --spec-type draft-mtp --spec-draft-n-max 4` | 路径含 `mtp` 的模型追加：原生 MTP 投机解码 |
| `LLM_DENSE_ARGS` | `--fit on --fit-target 700 -c 8192 --spec-type ngram-simple --spec-ngram-simple-size-n 4 --spec-ngram-simple-size-m 32` | 普通 dense 模型追加：固定 8K 上下文 + ngram-simple 投机（n=4 · m=32，不需草稿模型） |
| `ENABLE_THINKING` | `0` | 关思考 |
| `BLOCK_MIN` / `BLOCK_TARGET` / `BLOCK_MAX` | `500` / `800` / `800` | 每块原文汉字数；整块优先合成一条 600~800 字的朗读条目 |
| `SPEECHCPP_EXE` | `I:\novel_reader\vendor\speech_cpp\speech.exe` | 语音引擎 |
| `SPEECHCPP_MODEL_DIR` | `I:\novel_reader\models\speechcpp` | GGUF 目录 |
| `SPEECHCPP_MODEL` | `Qwen3-TTS-12Hz-1.7B-CustomVoice-Q8_0.gguf` | 语音模型（0.6B 不支持情绪指令）；模型名参与缓存键，换模型自动重合成 |
| `SPEECHCPP_BASE_URL` | `http://127.0.0.1:9967` | 语音服务地址 |
| `TTS_MAX_CHARS` | `800` | 单段字数上限（只在标点处断）；800 字条一次送 TTS，不再二次拆碎 |
| `NORMALIZE_MERGE_MAX` | `800` | 标注后处理相邻条合并上限，默认与 `TTS_MAX_CHARS` 对齐 |
| `TTS_MAX_SECONDS_LIMIT` | `650` | speech.cpp 单段时长上限（模型上限 655.36 秒，留安全余量） |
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
| GET | `/api/book/{bid}/chapter/{idx}/line/{li}/audio` | **直接朗读**：取该章第 li 条（0 起）的 WAV，未缓存则现合成（只有缺缓存时才起语音服务）；任务运行中返回 409 |
| GET | `/api/ui/alive` | 最近 90 秒内有没有网页心跳，纯文本 `1`/`0`（启动脚本判断要不要新开浏览器） |
| GET | `/api/book/{bid}/chapter/{idx}/ready` | 本章每一条是否已有缓存音频（`ready:[true/false,…]`，按 `live`/`wav` 目录 mtime 缓存）；前端预取据此整章跳过已缓存条目，只去请求真缺的条目 |
| GET | `/api/book/{bid}/search?q=…&limit=200` | 本书内搜索篇名 + 正文，返回 `{total, items:[{index,title,chars,hit,snippet}], truncated}` |
| GET/POST | `/api/book/{bid}/progress` | **朗读断点**：读 `{progress:{chapter,line,ts}}` / 存 `{chapter,line}`（原子写 progress.json） |
| POST | `/api/book/{bid}/{script\|tts\|mux\|auto}` | 启动任务（`chapters` 传章节号数组只处理勾选的章节，`null`/省略 = 全部） |
| POST | `/api/book/{bid}/voice` | 改本书音色（网页已不显示，默认 Serena） |
| POST | `/api/job/{pause\|resume\|stop}` | 任务控制 |
| GET | `/api/logs/source?src=app\|llm\|tts` | 日志尾部 |
| GET | `/api/book/{bid}/output/{m4b\|mp3}` | 下载成品 |

## 日志管理（`logs\`）

| 文件 | 写入方式 | 清理/轮转 |
|---|---|---|
| `app-YYYY-MM-DD.log` | 应用 INFO+ 日志，`DailyFileHandler` 按天切（跨零点自动换新文件） | 保留 `LOG_KEEP_DAYS` 天（默认 14），启动时和跨天时删超期日日志 |
| `error.log` | 应用 ERROR+ 堆栈 | `RotatingFileHandler`，2MB 一份，保留 3 份（`.1` `.2`） |
| `llm-server.log`、`speechcpp-serve.log` | 标注模型 / 语音服务的 stdout+stderr，追加写 | 每次服务启动前检查，超过 `LOG_MAX_MB`（默认 5MB）就轮转成 `.log.1`（只留 1 份旧的） |
| `web.out.log`、`web.err.log` | pythonw 无控制台时重定向的 stdout/stderr，追加写 | 每次启动网页服务前检查，超过 `LOG_MAX_MB` 同样轮转成 `.1` |

环境变量可改：`LOG_KEEP_DAYS`（默认 14）、`LOG_MAX_MB`（默认 5）。网页日志接口返回的行序是**最新在最上面**（`tail_logs` 和 `/api/logs/source` 的模型日志都做了倒序）。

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
- 前端 `playLoop()` + `prefetchLoop()`：`playLoop` 用 `takeLine()` 取当前条（命中 `P.cache` 直接播，没有才现请求）→ `Audio` 播放 → `onended` 后取下一条；`prefetchLoop` 与播放并行，始终让当前条之后 `P.ahead` 条先备好（网页「预取后 __ 条」可改，`localStorage['nr_lite_prefetch_ahead']`，1~99999，默认 3；前 `HOT_KEEP=3` 条取回内存 blobs，其余先看 `P.ready` 整章就绪表（`GET .../ready`），已缓存的直接算备好（计入 `P.warm` 语义的「已预生成后 N 条」），只有真缺的才 `fetchLine(..., keep=false)` 让后端合成落盘，播到时从磁盘缓存再取，快且不占内存；当前条请求还在途时先让路，不抢队）；跨章用 `nextPos()` / `nextPlayChapter()` 只在勾选的章节里找下一个有情绪稿的章。每开始一条 `saveProgress()`（POST `/progress`，250ms 防抖）；暂停只是 `audio.pause()`（保留当前条，继续时 `audio.play()`，预取不停）；停止/换书/开任务都会 `stopPlay()`：`P.job` 递增、abort 在途请求、释放全部 blob 地址。
- 首次点击会触发 `ensure_tts()` 启动语音服务（停掉 35B 让出显存），之后只剩已缓存的条目时 `line_ready()` 为真，不再调用 `health()`/`ensure_tts()`，语音服务可以一直不开；看门狗照旧在页面关闭后停掉服务。

## 长条朗读一致性方案（2026-12-29 实测记录）

**目标**：减少 644 条碎片造成的音色漂移和音速不稳；全书固定 seed，从标注到合成不再自动换种子。

**已落地的规则**：
- 标注输入块按 500~800 字切分，目标 800 字；提示词要求完整逐句保留原文，只清洗广告、乱码、重复及错误标点，并把整块整理成 1 条 600~800 字朗读条。
- 标注后处理 `normalize_entries()` 将相邻条合并到 `NORMALIZE_MERGE_MAX=800`，超长条只在句末标点处拆分；主情绪按字数投票。
- `TTS_MAX_CHARS=800`，800 字级条目直接送 TTS，不再经过 160 字二次拆句。
- 全书固定同一 seed；触顶重试只改文本不改 seed；音高守卫只检测并告警，**不自动换 seed**。
- `max_seconds = min(650, 1.0 + 0.55 × 字数)`；800 字对应 441 秒，低于引擎 655.36 秒上限。

**第 1072 章《姐弟篇 我性感的小阿姨和表姐》实测**：
- 重标结果：旧 644 条 → 新 **31 条**，平均 719.3 字，最短 585、最长 771，无超过 800 字的条；`fallback_blocks=0`，标注用时 427 秒。
- 词级清洗后总字数 22298 / 23356（95.5%）；31 条的 `tts_segments(800)` 全部为 1 段。
- 真实 TTS 实测第 1 条 698 字：24kHz 单声道，输出 156.82 秒，合成耗时 80.2 秒，未触顶、未出现音高守卫告警。
- 标注模型对比：`DeepSeek-V4-Pro-Qwen3.5-9B-UNCENSORED-heretic` 在长块上会漏句；本次实际使用 `Huihui-Qwen3.5-9B-abliterated.Q4_K_M` 完成，模型下拉框仍可切换。

**备份与文件**：
- 原始配置/代码备份：`.cache\bak\longchunk_20261229\`（config、jsonrepair、prompts、annotate、tts、synth）
- 第 1072 章旧标注稿：`.cache\bak\longchunk_20261229\ch1072.before.json`
- 旧提示词备份：`.cache\bak\longchunk_20261229\prompts.before_fidelity.py`
- 新标注稿：`work\色库全书(331)_f68d8a0c\script\ch1072.json`