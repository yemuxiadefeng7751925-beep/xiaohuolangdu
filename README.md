# 小说朗读（单音色情感版）

> **经验台账（新 CHM / 新格式 / 换机器前先看）**：`docs/ledger/README.md`（维护规则）、`docs/ledger/LEDGER.md`（总览）、`docs/ledger/ledger.json`（唯一事实源，`python tools/ledger.py check|render|query`）。台账记录已踩坑、多格式统一解析方法论 `METHOD-001`、每次方案/实际改动、备份位置、验证结果与未解决项；它与本 README 和源码互补，不替代源 CHM 只读、固定 seed、音色一致与 800 字长条等既定约束。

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

## ChatTTS 功能独立页（`/chattts`，2027-01-01）

顶栏「ChatTTS 功能」进入，独立于书目，单条试听 + 参数调试 + 保存预置音色 / 正式配置：

- **原生参数全部接入**：ChatTTS 内核 `infer` 与 ChatTTS-ui `/tts` 层 26 个参数都能在页面上调，逐项带中文名、默认值、范围、实际作用说明：文本预处理（`preprocess`、`do_text_normalization`、`do_homophone_replacement`、`lang`）、切分与解码（`split_text`、`max_split_batch`、`use_decoder`、`is_stream`、`stream_batch`、`stream_speed`、`pass_first_n_batches`）、语音生成采样（`temperature`、`top_p`、`top_k`、`repetition_penalty`、`speed`、`infer_max_new_token`、`infer_min_new_token`）、文本优化阶段（`skip_refine`、`refine_prompt` 含 `[oral_x][laugh_x][break_x]` 标签、`refine_temperature`、`refine_top_p`、`refine_top_k`、`refine_repetition_penalty`、`refine_max_new_token`、`refine_min_new_token`）。
- **其它原生能力**：文本内标记 `[laugh]` / `[uv_break]` / `[lbreak]` 一键插入；`refine_text_only` 文本优化预览；`chat.interrupt()` 中止当前合成；随机候选号采样与「保存为预置音色」（写 `speaker/<号>.csv`，不写盘试听）；`text_seed` 可填可随机。
- **正式合成配置**：页面上「保存为正式合成配置」原子写 `.cache/chattts_formal.json`；`app/config.py` 的 `chattts_formal_params()` 是正式合成的唯一来源，`ChatTTSAdapter` 与 `/api/overview` 的 `chattts_config` 读这一份；「清除已保存的正式配置」恢复 `.env` 初值。默认参数与改造前正式合成一致（`skip_refine=1`），不自动提交或推送。
- **快速找种子页（找种子 / 随机音色探索）**：顶部子页签切换两个工作区，每个都是「左侧固定设置栏 + 右侧结果区」各自独立滚动，结果区多列卡片网格，100 条也不用整页长滚；试听/候选设置与 26 项 ChatTTS 参数可自由调整（常用 6 项直显，其余 20 项折叠在高级参数里），默认值取当前正式合成配置；本批参数只进本批任务（`job.params` 快照），不影响正式配置。试听后满意点「保存为正式合成配置」写入 `.cache/chattts_formal.json`，正式合成与后续任务默认读这份。
- **未接入项页面明示**：`sample_audio_speaker`（参考音频编码说话人）、`load()` 加载期开关、真流式回传、`.pt` 向量、批量随机音色+样板打分（用已有「随机音色探索」面板）。
- **文件**：`app/chatlab.py`（参数表/校验/合成/预览/中止/候选号/保存/历史，`work/chatlab/` 仅本地）、`app/server.py`（`/chattts` 与 `/api/chattts/lab*`，独立页纳入看门狗心跳与 TTS 活跃计数）、`app/static/chattts.html|js|css`、`vendor/ChatTTS-ui/app.py`（`/tts` 透传全部参数 + `POST /interrupt` + `POST /refine_text` + 响应头 `X-Elapsed-Sec`/`X-Audio-Duration-Sec`，缺省值保持原行为；vendor 在 `.gitignore` 内只本地生效）。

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
│  ├─ logging_setup.py 统一日志：logs\novel-启动时间.log（启动轮换，最多 10 份）
│  └─ static\index.html 中文网页界面
├─ .venv\              独立 Python 3.11 环境（fastapi/uvicorn/requests/lxml/python-multipart）
├─ .cache\             pip/temp 缓存 + CHM 解包缓存（.cache\chm\，不写 C 盘）
├─ work\<书名>_<hash>\ meta.json / chapters.json / voice.json / progress.json / script\ch0001.json / wav\*.wav / live\*.wav / synth\ch0001.wav|.json
├─ out\                成品 M4B / MP3
├─ books\              上传的书
├─ logs\               统一运行日志（所有模块与子进程输出同一个文件）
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
| GET/DELETE | `/api/book/{bid}` | 打开书（**轻量**：元数据、紧凑章号索引、根目录直属分类、统计/可朗读清单，不含全部章节与正文）/ 删除工作目录 |
| GET | `/api/book/{bid}/tree?path=` | 按源目录路径逐层取当前节点的直属子类（含篇数、子类数、标注/合成完成数），不预展开后代 |
| GET | `/api/book/{bid}/chapters?path=&page=&size=` | 叶子节点分页取当前页 100 条篇目及逐条状态（非叶节点返回 400） |
| GET | `/api/book/{bid}/locate?idx=` | 章号定位到叶子路径与页内位置（阅读/搜索后同步目录用） |
| GET | `/api/book/{bid}/playable` | 可朗读章节清单（有情绪稿且条目数 > 0） |
| POST | `/api/book/{bid}/scope_stats` | 批量参数页统计：`{chapters:null}` 整本走缓存，数组只算所选章节 |
| POST | `/api/book/{bid}/search/start`、GET `/api/book/{bid}/search/status?task=` | 全书搜索改为后台线程流式扫描 + 前端轮询进度/结果（上限 200 条） |
| GET/POST | `/api/book/{bid}/chapter/{idx}` | 读/改某章情绪稿 |
| GET | `/api/book/{bid}/chapter/{idx}/line/{li}/audio` | **直接朗读**：取该章第 li 条（0 起）的 WAV，未缓存则现合成（只有缺缓存时才起语音服务）；任务运行中返回 409 |
| GET | `/api/ui/alive` | 最近 90 秒内有没有网页心跳，纯文本 `1`/`0`（启动脚本判断要不要新开浏览器） |
| GET | `/api/book/{bid}/chapter/{idx}/ready` | 本章每一条是否已有缓存音频（`ready:[true/false,…]`，按 `live`/`wav` 目录 mtime 缓存）；前端预取据此整章跳过已缓存条目，只去请求真缺的条目 |
| GET | `/api/book/{bid}/search?q=…&limit=200` | 本书内搜索篇名 + 正文，返回 `{total, items:[{index,title,chars,hit,snippet}], truncated}` |
| GET/POST | `/api/book/{bid}/progress` | **朗读断点**：读 `{progress:{chapter,line,ts}}` / 存 `{chapter,line}`（原子写 progress.json） |
| POST | `/api/book/{bid}/{script\|tts\|mux\|auto}` | 启动任务（`chapters` 传章节号数组只处理勾选的章节，`null`/省略 = 全部） |
| POST | `/api/book/{bid}/voice` | 改本书音色（网页已不显示，默认 Serena） |
| POST | `/api/job/{pause\|resume\|stop}` | 任务控制 |
| GET | `/api/logs?lines=300&level=all` | 当前启动的统一日志尾部（最新在上，引擎来源行展示时中文化） |
| GET/POST | `/api/logs/switches` | 日志分类开关：读/改各类日志开关，立即生效并持久化到 `.cache\log_switches.json` |
| GET | `/api/book/{bid}/output/{m4b\|mp3}` | 下载成品 |
| GET | `/chattts` | ChatTTS 功能独立页（不依赖书目） |
| GET | `/api/chattts/lab` | 独立页元信息：参数说明表、当前正式配置、预置音色、历史记录、服务状态 |
| POST | `/api/chattts/lab/synth`、`/refine`、`/interrupt` | 单条试听合成 / 文本优化预览（refine_text_only）/ 中止当前合成（chat.interrupt） |
| POST | `/api/chattts/lab/random-voice`、`/save-voice` | 生成空闲随机候选号 / 保存为 `speaker/<号>.csv` 预置音色 |
| POST | `/api/chattts/lab/formal`、`/formal/reset` | 保存/清除正式合成配置（`.cache/chattts_formal.json`） |
| GET | `/api/chattts/lab/audio/{fname}` | 独立页试听音频（`work/chatlab/audio`） |

## 日志管理（`logs\`）

所有模块、uvicorn、标准输出/错误，以及标注模型 / 语音服务子进程的 stdout+stderr，统一经 `app/logging_setup.py` 写入同一个日志文件。

| 项目 | 规则 |
|---|---|
| 文件名 | `logs\novel-YYYYMMDD-HHMMSS-序号.log`，每次启动后端新建一份（启动轮换） |
| 保留份数 | 最多 `LOG_KEEP_FILES` 份（默认 10，含当前），超出时自动删除最旧的 |
| 行格式 | `时间 \| 级别 \| 中文来源 \| 内容`；来源如 网页服务 / 任务 / 语音服务 / 标注模型 / 合成 / 封装 |
| 子进程输出 | 父进程管道逐行读取后经统一日志模块写入，带来源标签 标注模型 / 语音服务 |
| 网页显示 | 只保留一个【运行日志】窗口，读取当前启动的日志文件，最新在上；任务控制台只显示当前进度摘要，不再重复显示日志 |
| 日志开关 | 【运行日志】面板顶部逐类勾选，立即生效并保存，重启后沿用：常规日志(开)、引擎输出(开)、网页访问(关)、状态轮询(关)、音频就绪等待(关)、引擎进度条(关)。告警/错误/异常始终落盘，不受开关影响 |
| 访问日志级别 | `uvicorn.run(..., log_level=None)` 由日志开关统一控制 `uvicorn.access` 级别；不要改回 `log_level="info"`，否则启动时会把访问日志级别重设回 INFO |
| 历史日志 | 旧 `app-*.log`、`error.log`、`web.*.log`、`llm-server.log`、`speechcpp-serve.log`、`sovits-api.log` 不迁移、不合并、不再写入 |

环境变量可改：`LOG_KEEP_FILES`（默认 10）、`LOG_FILE_PREFIX`（默认 `novel`）、`LOG_SWITCH_FILE`（默认 `.cache\log_switches.json`）。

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

## 大书逐层懒加载与分页（2026-12-30 实测记录）

**目标**：打开《色库全书(331)》《色库全书(269)》《从零开始 - 雷云风暴》等大书不再一次性返回/渲染全部章节；目录浏览对齐原生 CHM 的「根目录 → 大类 → 子类 → 小章节 → 正文」逐层体验，翻层、翻页、搜索都不能卡。

**已落地的规则**：
- 打开书 `/api/book/{bid}` 只返回元数据、紧凑章号索引（`indices`）、`tree_root` 的**根节点直属分类**、顶部统计摘要、可朗读章节清单、断点和下载输出；不读 `chapters.json` 正文、不遍历全部章节详情。
- 目录严格按源 CHM 树的节点逐层加载：点进某分类只请求该节点的直属子类（`/tree?path=`），叶子节点才请求当前页篇目（`/chapters?path=&page=&size=100`）；不预展开、不预取后代页。EPUB/TXT 无目录树的扁平书按 100 条一页从第 1 页开始。
- 状态按需计算：分类行的篇数/子类数/已标注/已合成来自节点范围与目录集合交集；叶子分页只组装当前页 100 条的逐章状态；`chapters_index.json`（仅 `[章号, 标题, 字数]`，按 `chapters.json` 的 mtime+size 自动失效）与封面式缓存 `.summary_cache.json` 由后端自动生成/复用。
- 单章正文按需读取：CHM 有解包页直接 `read_page` 读那一页；其余书首次访问时把 `chapters.json` 流式切成 `pages/p00000.json`（每 100 章一片，原子替换），之后只读所点章所在分片（内存 LRU 8 片）。前端打开书只显示“按目录选择章节”，点击章节或开始朗读才读正文。
- 搜索改为后台线程流式扫描章节文件，前端每 180→350ms 轮询进度；扫描期间仍可翻目录、翻页，不阻塞界面。
- 前端只渲染当前页签可见的浏览区（阅读页签只渲染侧栏，章节管理页签才渲染表格），避免隐藏页签重复构建 100 行节点。

**实测（Windows 本机，8503 新服务 + 无头 Chrome 端到端脚本 `.cache\tmp\ui_e2e.py`）**：
- 打开首屏：269 版（9906 章）根目录 **68ms**，331 版（23248 章）**85ms**，雷云风暴（3384 章扁平）首页 100 条 **251ms**；接口体积从旧版 4.6~7.3MB 降到 37~133KB。
- 逐层点击：269 `根 → H1(44 子类)` **17ms**，`H1 → 1001_03(31 篇)` **16ms**；331 `根 → 一千零一夜(2 子类)` **18ms**，`→ 散篇(148 篇，100 条/页)` **17ms**；翻到第 2 页 **16ms**，返回已缓存页 **0ms**。
- 章节管理页签：331 叶子页 100 行表格打开即用（本地缓存）**0ms**，翻第 2 页 48 行约 0.03s；批量参数统计 66ms（整本走缓存）。
- 单章阅读：269 首章 **39ms**；331 首章（7.8 万字）含正文排版 **386ms**；雷云第 101 章 **59ms**。打开书不自动读正文。
- 搜索：331 搜「金庸」后台扫描 23248 章约 2.6~3.5s，期间界面可继续操作；269 搜「金庸」1.67s；结束返回结果并带所在分类 `cat`。

**改动文件与备份**：
- 源码：`app/library.py`（轻量详情、索引、逐层树/分页/定位/范围统计、正文分片 LRU、后台搜索、summary 缓存）、`app/server.py`（新路由、正文/进度/换音色快速路径）、`app/parsers/chm.py`（按 `.hhc` `<UL>/<LI>` 嵌套保留原生层级，目录路径用 `cat`）、`app/parsers/__init__.py`（`PARSER_VER=3`、`tree_group`）、`app/static/ui.js`（逐层懒加载、分页、异步搜索、按需阅读）、`app/static/ui.css`、`app/static/index.html`。
- 备份目录：`.cache\bak\largebook_lazy_20261230\`（旧 `library.py`、`server.py`、`parsers/chm.py`、`parsers/__init__.py`、`static/ui.js|ui.css|index.html`、旧 269 `meta.json`/`chapters.json`）。
- 数据：269 版已按新解析器重解析（`PARSER_VER=3`，9906 章、104432603 字与旧版一致，根目录 11 个子类；原始 CHM 未改动）；三本书均已生成 `chapters_index.json` 与 `.summary_cache.json`，有 `pages/` 分片的书自动复用。
- 旧版已打开页面需要刷新一次（F5）加载新前端；刷新后即按上述逐层方式工作。

## 大书目录中文名与章节标题修正（2026-12-30 实测记录）

**问题**：《色酷全书(269).CHM》的 `.hhc` 是模板生成的，所有页面节点 `Name` 都是 `ggz` / `New Page 1`，文件夹名是 `H1`~`H6`、`abin`、`1001_03` 这类代码；真正的中文目录名只印在各层 GGZ/封面图上，原网页直接显示了这些英文/拼音代码，且章节标题全是 `ggz`，目录页也被当成正文章节。

**已落地**：
- 新增 `app/parsers/chm_dir_names.json`：按源 CHM 文件名记录 `.hhc` 原生文件夹链 → GGZ 封面/目录中文名（仅 269 版需要，155 个纯 ASCII 节点全部映射，例如 `H1` → `网络情色小说合集 典藏版1`、`H1/abin` → `少年阿宾`、`H1/1001_03` → `2003 一千零一夜`、`H1/1001_04/05` → `第五夜·女警传说之泯情圈套`）。
- `app/parsers/chm.py`：检测到 `.hhc` 页面名 ≥90% 为 `ggz`/`New Page 1` 的模板化 CHM 时启用导航修正：① 文件夹链套用 `chm_dir_names.json` 中文名；② 跳过 `aaa.htm`/`bbb.htm`/`index.htm` 等声明、封面、目录页，不再当作章节；③ 章节标题取正文首行（无标题长首行续页并回同目录上一章，避免把正文当标题）；非模板 CHM（331 版）逻辑不变。
- `app/parsers/__init__.py`：新增 `CHM_NAV_VER=1`；`app/library.py` 的 `prepare_book` 仅对**无情绪标注稿**的 CHM 自动重解析迁移，331 版（3 个情绪稿）和雷云风暴均未改动。
- 269 版重解析后：9761 章、104331155 字，根目录 11 个大类全部为中文；如 根 → `网络情色小说合集 典藏版1`（44 个中文子目录）→ `2004 一千零一夜`（4 个子目录）→ `第五夜·女警传说之泯情圈套`（20 章）→ 点章节读正文。原先混在章节里的 200 个目录页已剔除，章节标题恢复为 `少年阿宾系列( 01 )~房东太太`、`契子`、`一千零一夜第一夜·水夏` 等真实标题，无 `ggz` 标题残留。
- `app/static/index.html` 前端脚本缓存号更新为 `ui.js?v=20261230y`。

**实测（8503 服务 + 无头 Chrome `.cache\tmp\ui_e2e_titles.py`）**：
- 269 打开根目录 **69ms**（11 个中文大类）；点大类 **18ms**（44 个中文组目录）；点子目录 **18ms**；进叶子列 20 章 **21ms**；《焚天》171 篇翻第 2 页 **17ms**、返回已缓存第 1 页 **0ms**；点章读正文含排版 **131ms**。
- 章节管理页签：269 叶子表格正常显示真实章节名，面包屑回上一级 44 个中文目录卡片 0ms；搜索「金庸」111 条命中后台异步完成（1.87s，期间可操作），结果分类为中文（如 `网络情色小说合集 典藏版1 / 少年阿宾`）。
- 回归：331 版根 17 类 → `一千零一夜/散篇` 100/48 条分页、阅读正常（脚本稿未动）；雷云风暴 3384 章/34 页、阅读正常；全程 0 个 JS 异常。

**改动文件与备份**：
- 源码：`app/parsers/chm.py`、`app/parsers/__init__.py`、`app/parsers/chm_dir_names.json`（新增）、`app/library.py`、`app/static/index.html`；原始 CHM 与 331/雷云已完成标注/成品未改。
- 备份：`.cache\bak\chm_titles_20261230\`（旧 `chm.py`、`parsers_init.py`、`library.py`、`index.html` 及 269 旧工作目录 `work269\`）。

## 269 第6204~6213章标题恢复修正（2026-12-30 复核实测）

**误判撤销**：此前“3 个无标题长首行续页全部验证通过”的结论作废。复核源页 `mydoc047~058.htm` 后确认：`6204~6213` 并非无标题续页；此前标题变成 `>>>`、`HTMLBUILERPART0` 或正文首句，是标题恢复逻辑没有跳过模板碎片、并把对白/呻吟行当成了标题。

**源页真实标题恢复结果（1-based 章号，已同步 `chapters.json` / `chapters_index.json` / `meta.json` / `pages/p00062.json`）**：

| 章号 | 标题 | 来源说明 |
| --- | --- | --- |
| 6204 | 《天龙八部外传》之月夜探母 | 跳过 `>>>` 与两行 `HTMLBUILERPART0` 后取正文第一真实标题行 |
| 6205 | 色情之天龙八部 | 同上 |
| 6206 | 天龙八部 | 同上 |
| 6207 | 天龙淫传 | 同上 |
| 6208 | 王语嫣惨失处女身 | 同上 |
| 6209 | 王语嫣惨失处女身 | 同上 |
| 6210 | 王语嫣惨失处女身 | 源页 `mydoc053` 顶部为对白，沿用同篇上一章标题；`mydoc054/055` 仍按超长首行续页并入本章正文 |
| 6211 | 王语嫣惨失处女身 | 源页 `mydoc056` 顶部为呻吟行，沿用同篇上一章标题 |
| 6212 | 木婉清被奸记 | 跳过 `>>>` 与两行 `HTMLBUILERPART0` 后取正文第一真实标题行 |
| 6213 | 木婉清後传 | 同上 |

**逻辑修正**：
- `app/parsers/chm.py`：`_html_to_text` 跳过 HTML 注释节点（不再把 `HTMLBUILERPART0` 当正文），但保留注释后的 tail 正文；模板化导航分支先过滤纯 `>>>` / `HTMLBUILERPART0` 碎片，再取正文第一真实标题行；对白、呻吟或超长正文行判定为正文续页：超长首行（>40 字）仍并回同目录上一章，短的对白/呻吟行保留独立章并沿用同目录上一章标题，不再用正文首句当标题。`_is_template_junk` 不能先走 `_clean_title`，避免把 `< 二. 筠梦>` 这类尖括号标题误当 HTML 标签剥空。
- `app/parsers/__init__.py`：`CHM_NAV_VER=1 → 2`（仅迁移无情绪稿的 CHM，331/雷云仍受保护、未改动）。
- 269 重解析后仍为 **9761 章**、根目录 11 个中文大类、`金庸改编/天龙八部` 仍为 57 章 `[6157,6213]`，原生树结构与逐层懒加载接口未变；因清除了 HTML 注释碎片 `HTMLBUILERPART0` 与 `>>>` 装饰行，总字数 **104331155 → 103937378**，已同步更新 `meta.chars`、`chapters_index.json`、`pages` 全部分片与 `.summary_cache.json`。
- `app/static/index.html` 前端缓存号递增为 `ui.js?v=20261230z`，8503 已重启并加载新数据。

**验证（本机 8503 HTTP 只读验证）**：
- `GET /api/book/色酷全书(269)_7726a388`：`chapter_count=9761`、`chars=103937378`、`chm_nav_ver=2`；首开 211ms（含首次摘要初始化）。
- 逐层接口：`金庸改编` 翻层 7ms，`金庸改编/天龙八部` 叶子 3ms；叶子 `/chapters` 返回 57 条，`6204~6213` 标题全部为上表真实标题；`/chapter/6204` 正文首行即 `《天龙八部外传》之月夜探母`，`/chapter/6210` 标题为 `王语嫣惨失处女身`；`/locate?idx=6204` 正常。
- 保护边界：源 CHM 未改；331（`色库全书(331)_f68d8a0c`）与雷云（`从零开始_-_雷云风暴_-_3423CHS_beaedeba`）工作目录 `meta.json`/`chapters.json` 修改时间仍为 2026-12-29，未被本轮触碰。
- 通用自动解析中文目录名仍保持暂停，未集成 OCR、未改 `chm_dir_names.json`。

**改动前备份**：`.cache\bak\chm_269_titles_20261230\`（含修改前 `app/parsers/chm.py`、`app/parsers/__init__.py`、`app/static/index.html`、`README.md`、台账文件，以及 269 旧工作目录完整 `work269\`；仅本机缓存，不跨机器）。台账已回写并撤销旧误判，详见 `CHM-006`、`CHM-001`、`CHM-002` 与 `METHOD-001`。

## 269 第417/418章尖括号标题恢复修正（2026-12-30 实测）

**问题**：源页 `H1/abin/mydoc067.htm` 正文首行为 `< 二. 筠梦>`，`mydoc068.htm` 首行为 `< 三. 羚羚>`；旧 `_clean_title` 用 `<[^>]+>` 去 HTML 标签时把整行当标签剥空，导致 `chapters.json` 中第 417/418 章 `title` 为空。

**修正**：
- `app/parsers/chm.py`：新增 `_clean_heading_line()`，仅用于模板化导航分支的正文首行标题清洗。整行被一对尖括号包住且内部不是标签形态时，只脱掉最外层装饰括号、保留中间文字；行内尖括号（如 416 的 `阿宾系列( 68 )~三个好友 < 一.Candy >`）与 `<br>`/`<font ...>` 等标签形态仍沿用原 `_clean_title`；`_clean_title` 本身未改。
- `app/parsers/__init__.py`：`CHM_NAV_VER 2 → 3`（仍只迁移无情绪稿的 CHM，331/雷云受保护）。
- 269 重解析并严格 diff：新旧均 **9761 章**、**103,937,378 字**，`meta.tree` 完全一致，逐章正文 SHA1 全部一致；仅第 417/418 章标题由空变为 `二. 筠梦`、`三. 羚羚`，全书空标题数 0，正文首行仍保留原始尖括号排版。
- 原子落盘 `chapters.json`、`meta.json`、`chapters_index.json`，删除 `.summary_cache.json` 由服务按新索引重建，重建 `pages` 全部分片；`app/static/index.html` 缓存号递增为 `ui.js?v=20261230z1`。

**验证（8503 现有服务未重启，只读接口 + 文件核对）**：
- `GET /api/book/色酷全书(269)_7726a388`：首开约 102ms，`chapter_count=9761`、`chars=103937378`、`chm_nav_ver=3`、根目录 11 个中文大类。
- `GET /api/book/色酷全书(269)_7726a388/chapter/417` → 标题 `二. 筠梦`，首行 `< 二. 筠梦>`；`chapter/418` → 标题 `三. 羚羚`，首行 `< 三. 羚羚>`；叶子 `网络情色小说合集 典藏版1/少年阿宾` 的 `/chapters` 列表中 417/418 标题正确；`/locate?idx=417`、`/locate?idx=418` 路径正常。
- 保护边界：源 CHM、331（`色库全书(331)_f68d8a0c`）、雷云（`从零开始_-_雷云风暴_-_3423CHS_beaedeba`）的 `meta.json`/`chapters.json` 修改前后 SHA256 完全一致、修改时间未变；通用自动解析仍暂停，未改 `chm_dir_names.json`，未恢复已删新版。

**改动前备份**：`.cache\bak\chm_269_417_418_20261230\`（含修改前 `app/parsers/chm.py`、`app/parsers/__init__.py`、`app/static/index.html`、`README.md`、`docs/ledger/` 全部文件，以及 269 工作目录完整 `work/色酷全书(269)_7726a388/`；仅本机缓存，不跨机器）。台账已新增 `CHM-007` 并关闭 `CHM-006` 中 417/418 未解决项。

## 经验台账与解析交接（2026-12-30）

- 入口：`docs/ledger/README.md`（维护规则与更新流程）、`docs/ledger/LEDGER.md`（自动生成总览）、`docs/ledger/ledger.json`（唯一事实源）。
- 常用：`python tools/ledger.py query CHM`、`python tools/ledger.py list`、`python tools/ledger.py render`、`python tools/ledger.py check`（仅标准库，Windows/Linux/macOS 通用）。
- 已记录：`METHOD-001` 多格式统一解析方法论（TXT/EPUB/CHM 标准/CHM 书库模板/CHM 模板化导航画像，10 阶段：识别→目录层级→索引→目录页剔除→标题恢复→正文读取→分页渲染→状态保留→验证→沉淀）；`CHM-001~007`（模板化 CHM 结构坑、269 9906→9761 临时映射与验证、逐层懒加载性能、331/雷云保护边界、通用自动解析暂停项、269 第6204~6213章标题恢复修正与误判撤销、269 第417/418章尖括号标题恢复）；`ENV-001` 跨平台交接；`CONSTRAINT-001~006`（源 CHM 只读、331/雷云成品保护、固定 seed/音色/800 字规则、备份原子替换、逐层分页验收、手工映射非长期方案）。
- 当前状态：269 仍使用 `app/parsers/chm_dir_names.json` 单本临时映射；通用自动提取中文目录名暂停（未实现），不得把它当通用能力或复制给新 CHM；恢复前先读 `CHM-005` 与 `METHOD-001` 并用新同型 CHM fixture 验证。
- 本台账与 README/源码互补，不替代源 CHM 只读、固定 seed、音色一致与长条 800 字等既定约束。

## GPT 模式显存治理落地（2026-12-30/31 实测）

- **字数—显存需求表（GTX 1080 8G，cudaMallocAsync）**：150 字峰值 7248MiB（alloc 4473 / resv 5376）、164 字峰值 7787MiB（4660 / 5920，余 405MiB）、200 字峰值 8013MiB（5017 / 6432，余 179MiB，不安全）。生产 GPT 切段 100~150 字，硬上限 `SOVITS_MAX_CHARS=170`；200 字被预检 HTTP 413 拦截。
- **动态控制**：`GPT-SoVITS/api.py` 默认 `backend:cudaMallocAsync`，新增 `_vram_plan` / `_vram_preflight`（按当前占用 + 1950MB 非 PyTorch 开销预估峰值，留 150MB 余量；不足先 trim 再判，仍不足 507）、每请求 `reset_peak_memory_stats`、`/debug/plan?chars=`、`/debug/trim`、`/debug/alloc`、`/debug/mem`。
- **请求后释放与残留**：`empty_cache`/trim 后 `reserved≈allocated+0~400MB`（`inactive_split=0`）；热态 4.8GB = 活张量 2.7GB + 非 PyTorch 工作区/上下文约 1.1GB + 其他进程 0.7GB。停 TTS 进程后整卡 4934→503MiB，冷启动回到 3137~3248MiB。`app/server.py` 新增 `TTS_IDLE_STOP_SEC=300` 空闲自动停 TTS 回收显存。空闲回收临时 12s 阈值实测：就绪 3137MiB→空闲后 stopped/528MiB，验证后已恢复默认 300s。
- **网页 GPT 模式实测**：第 6 章 9/9 重新合成成功，音频 198.44s、用时 98s、逐请求 `[mem-plan]` 全通过、整卡峰值 6412MiB、结束回落 4791MiB；原文去换行后逐字一致、`emotion` 全空、`fallback_blocks=0`。原始数据 `work/sovits_limit_test/tier_results.jsonl`、`web_gpt_ch6_vram.csv`。
- 详细记录见 `docs/小说朗读项目协作交流.md` 与台账 `TTS-005`。