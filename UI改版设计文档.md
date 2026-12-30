# 小说朗读 · 网页界面全量分析与重设计文档（工程工作台版）

| 项 | 内容 |
|---|---|
| 文档版本 | **v2.0（复核修订版）**：按上传的《风格定义（工程控制台 / 监控工作台）》重写第 3 章；同时修正 v1.0 的事实错误、草稿残留与遗漏；**未修改任何源码** |
| 编写日期 | 2026-12-30 |
| 复核基准 | 上传附件《风格定义 关键词：工程控制台、监控工作台、IDE、DAW…》；`app/static/index.html` 逐行实读（2333 行 / 118,934 字符）；`app/server.py`、`library.py`、`pipeline.py`、`modelctl.py`、`config.py`、`jsonrepair.py` 核对 |
| 涉及后端 | `app/server.py`（接口与看门狗）、`app/library.py`（书库 / 已合成目录 / 详情）、`app/pipeline.py`（任务快照）、`app/modelctl.py`（服务状态）、`app/config.py`（常量）、`app/jsonrepair.py`（情绪清洗） |
| 任务范围 | 全量读懂网页代码 → 逐板块、逐细节分析 → 按风格定义重设计覆盖全部现有功能的界面方案。实施留待确认后另起一轮 |

---

## 0. 复核结论与摘要

### 0.1 复核结论

- **现状盘点（第 1、2 章）主体可用**，但复核发现 **14 条事实错误 / 不严谨表述**与 **多处遗漏展示的后端字段**，已在本文修正（逐条见附录 D.1）。
- **v1.0 的重设计方案与上传的风格定义大面积冲突**：v1.0 是「深色石墨蓝、56px 顶栏、72px 播放条、320px 侧栏、10–14px 大圆角、雅黑 UI、发光渐变卡片」的克制阅读器路线；风格定义明确是「**工程控制台 / 监控工作台 / IDE / DAW：等宽字体 UI、2/4px 直角、1px 边框 Panel、40px 命令栏、44px 状态栏、280px 资源管理器、可选 280px 检查器、8px LED 状态灯、数据密集**」。因此 v1.0 的第 3 章已**整体废弃并重写**为工作台方案，旧方案对照表见 2.0。
- 复核后文档覆盖：现状 17 个板块 + 全局逻辑、接口与保留行为；问题分析 8 类；重设计 17 个板块 + 组件规范 + 设计令牌 + 流程 / 响应式 / 无障碍 / 文案 / 错误处理 / 工程落地 / 验收；附录含 121 项「旧控件 → 新位置」追踪矩阵、字段速查、术语表、复核记录与风格定义逐条核对表。

### 0.2 六条改造主线

1. **顶栏 54px → 命令栏 CommandBar 40px**：品牌缩小为 16px Logo + 14px/600 文字；当前书变成下拉选择器（快速切换 / 最近书）；全局搜索框进入命令栏；显存、磁盘缩写为 Meter；标注模型 / 语音服务变成 `● LLM …` `● TTS …` 状态灯 + 文本，点击开 Panel 风格 Popover（模型选择、启停、端口、PID、运行时长、错误、日志末尾）。
2. **播放条 72px → 底部状态栏 StatusBar 44px**：播放 / 停止、当前条目 + 状态（等宽 12px 单行省略）、定位正文、预生成 stepper（宽 96）、任务摘要（空闲 / 批量生成 42%）、右侧 `● LLM ● TTS ● 心跳` 三组灯；全页签常驻。
3. **左侧栏 310px → 资源管理器 Explorer 280px**：顶部 TabStrip 两个页签「书库 / 已合成」；书库 280px 内放搜索行、筛选行、紧凑书卡（28–44px 行高）、分页、底部「+ 导入书籍」；已合成目录占满高度滚动；导入（上传 + 本地路径）收进「导入书籍」Dialog。
4. **主工作区全面 Panel 化**：书头信息条（≤72px，两行：标题/格式/路径/下载/批量制作；KeyValue 统计）→ TabStrip 32px（阅读 / 章节管理 / 批量制作 / 运行日志，矩形标签顶部 2px accent 线）→ 有任务时 JobBar 32px → 内容区。阅读 = 目录树 280 Panel + 阅读 Panel + 可选检查器 280 Panel（默认收起）；章节管理 = 紧凑分类网格 + 28px 行高 DataGrid；批量制作 = 参数 Panel 400px + 任务控制台 Panel（flex）；运行日志 = 日志控制台。
5. **视觉换成工程控制台规范**：等宽 UI 字体栈（JetBrains Mono / Cascadia Mono / Consolas / Microsoft YaHei UI）+ `tabular-nums`，只有阅读正文用衬线阅读字体；2px（按钮/输入/徽章）/ 4px（Panel/浮层）圆角，仅 LED 与胶囊 999px；1px `--line` 边框、无面板阴影；单一主强调电光青蓝 `--accent #35C8FF`，`--accent-2 #7CF0D0` 用于播放进度与已合成，语义色 `--ok/--warn/--err/--seed/--info` 只用于状态与危险操作；LED 8px + 2px 光晕 + 形状 + 文本；**无渐变按钮、无发光标题、无玻璃模糊、无径向背景**（仅允许可选 16px 点阵 `--grid-dot`）；阅读正文 18/1.9、最大 44em，纸面模式 `#F5F1E8` 只作用于阅读面板。
6. **交互与工程**：危险操作统一 `confirmDlg`（420px）；编辑情绪稿未保存确认 / Ctrl+S / 自动增高；强制重做拆为「强制重标注 / 强制重合成」两个 Switch（对齐后端 `force_script` / `force_tts`）；格式未选内联 warn 并禁用任务（不再静默回退 M4B）；日志加源 Tab 选中态、刷新、回到最新、自动滚动开关、行号与级别左条；全站 SVG 图标、焦点环、键盘操作、ARIA；建议拆 `index.html + ui.css + ui.js`（需 `server.py` 加静态挂载）；不改任何接口路径 / 请求体 / 响应字段 / 数据格式。

### 0.3 硬不变量（不可变）

- **接口与数据**：不改后端接口路径、请求体、响应字段；不改 `work/`、`out/`、`logs/` 数据格式。
- **看门狗**：页面可见时约 1.2s 轮询 `GET /api/overview?pid=&vis=`；`pagehide` 发 `navigator.sendBeacon('/api/pagehide?pid=…')`；`visibilitychange` 立即补心跳；前端任何改动不得让 ≥12s 无心跳；`GET /api/ui/alive` 文本 `1/0` 与 `停止网页.bat` 依赖不变。
- **既有 localStorage 语义**：`nr_lite_bid`（上次打开的书）、`nr_lite_sel_<bid>`（章节勾选：无记录 = 全选）、`nr_lite_prefetch_ahead`（1–99999，默认 3）。
- **产品规则**：全书单音色（默认 Serena），界面不提供换音色入口；情绪词表 68 个；种子全书固定、换种子作废全部已合成章节、恢复默认种子/自选种子均走后端作废逻辑；预取两层缓冲（内存 3 条 + 后端落盘）；任务与朗读显存互斥（仅 `tts` 任务运行时可同时朗读）；日志最新在上，自动刷新只在 `viewingLogs()` 五条件全满足且 ≥1500ms；任务面板 / 任务条 / 状态栏按钮按住时不得重绘（`jobPointerDown`）；任务完成/错误/停止后刷新书详情、已合成目录、书库。

### 0.4 待确认事项（实施前请拍板）

| # | 事项 | 本方案默认 | 若不允许的退回 |
|---|---|---|---|
| 1 | 新增 localStorage 键：`nr_lite_tab`（页签）、`nr_lite_sidebar`（侧栏折叠）、`nr_lite_reader_theme`（纸面模式）、`nr_lite_synth_open`（已合成展开状态） | 全部启用；风格定义要求确认 | 状态仅存内存，刷新回默认（阅读页签 / 侧栏展开 / 深色纸面 / 已合成全收起） |
| 2 | 文件拆分：`index.html` + `ui.css` + `ui.js`，`server.py` 加 `app.mount("/static", StaticFiles(...))` | 推荐拆分 | 保持单文件 `index.html` 内联（CSS 令牌 / 类名 / 功能不变，仅体积约 150–180KB） |
| 3 | 阅读纸面模式（仅阅读正文区切 `#F5F1E8` 暖纸，不影响工作台外壳） | 实现为阅读面板标题栏切换按钮 | 去掉按钮，只保留深色 `--bg-inset` |
| 4 | 强制重做拆为两个独立 Switch（强制重标注 / 强制重合成） | 采用；映射后端 `force_script` / `force_tts` | 若坚持单开关，两个 Switch 绑定同一布尔（不推荐，问题 I-5 无法解决） |

---

## 1. 现状全量盘点

### 1.1 页面形态与技术结构

| 项 | 现状 | 位置 |
|---|---|---|
| 交付形态 | 单个 `index.html`，CSS 内联 `<style>`、JS 内联 `<script>`，无构建、无外部资源、无 CDN | `app/static/index.html:1-2333` |
| 后端托管 | `GET /` 直接 `FileResponse(static/index.html)`；**未挂载静态目录**，拆分 CSS/JS 需后端加一行静态挂载 | `app/server.py:198-200` |
| 语言 / 编码 | `lang="zh-CN"`、UTF-8、viewport 声明 | `:2-5` |
| 基础字体 | `14px/1.55 "Microsoft YaHei UI","Microsoft YaHei",system-ui,sans-serif`；日志 `Consolas,monospace` | `:15,98,116` |
| 页面骨架 | `html,body{height:100%}`、`body{overflow:hidden}` → `header` 54px → `main` `height:calc(100% - 54px)` → `aside` 310px + `section.content` | `:13,15,41,48-49,61,224-353` |
| 滚动策略 | 页面本身不滚；侧栏 `#booklist`、面板 `.panel`、章节目录 `#chapterList`、正文 `#readerBody`、日志 `#logText`、已合成目录 `.synth-tree` 各自滚动 | `:53,102,120,168,204` 等 |
| 前端状态 | 两个全局对象：`S`（界面 / 业务数据，`:408-416`）与 `P`（播放器 / 预取，`:1456-1464`） | 同左 |
| 通信 | `fetch` JSON；`api()` 统一抛 `(data.error || '请求失败 '+status)`；上传用 `FormData` 直连 `/api/books/upload` | `:428-433,791-796` |
| 轮询 | 单链 `pollOnce()` 约每 1.2 秒取 `/api/overview?pid=<PID>&vis=<0\|1>`；任何地方只「催一下」不新开链 | `:2259-2300` |
| 图标 / 样式写法 | 无 `<svg>`；用 emoji / 符号（☰ 📁 📂 🔍 📖 ⚡ 🎧 ⬇ ▶ ⏸ ⏹ ◀ ▸ ▾ 等）；HTML 内 44 处内联 `style=`；JS 模板字符串里大量内联样式 | 全文 |

### 1.2 现有视觉基础（CSS 清点）

**CSS 变量（`:8-11`）**

| 变量 | 值 | 用途 |
|---|---|---|
| `--bg` | `#05070c` | 页面底色（body 另叠一层右上角蓝色径向渐变，`:14`） |
| `--panel` / `--panel2` | `rgba(13,19,33,.86)` / `rgba(18,26,44,.92)` | 任务框 / 激活页签等面板底 |
| `--line` | `rgba(120,150,220,.16)` | 几乎所有描边 |
| `--text` | `#e8eefb` | 主文字 |
| `--muted` | `#8090b3` | 次级文字 |
| `--dim` | `#5b6a8a` | 三级文字（提示、序号、占位符） |
| `--blue` | `#4f7cff` | 主色 / 焦点 / 选中 |
| `--cyan` | `#22d3ee` | 播放高亮 / 已合成 |
| `--green` | `#34d399` | 成功 / 已标注 |
| `--red` | `#fb7185` | 错误 / 危险 |
| `--amber` | `#fbbf24` | 运行中 / 待处理 / 警告 |
| `--purple` | `#a78bfa` | 已定义，**全文件未使用** |

**组件类（`:16-220`）**

- 按钮：基础 `button`（圆角 8，蓝底描边）；变体 `.primary`（蓝→青渐变，深色字加粗）、`.danger`、`.ghost`（**全文件未使用**，仅定义在 `:23`）、`.mini`（12px）、`.big`（15px）；禁用 `opacity:.4`。
- 输入：`input:not(checkbox/radio/file/range/color)`、`select`、`textarea` 统一深底描边圆角 8，聚焦边框变蓝；`input[type=checkbox]` 仅 `accent-color`。
- 标签：`.chip`（实心胶囊）、`.svc`（顶栏服务胶囊）、`.stat`（书头统计胶囊）、`.badge`（书卡进度徽章，另有 `.y/.c/.p` 三色）、`.btag`（分类小标）、`.st`（状态徽章 `.y/.n/.w/.e/.b`）、`.jstep`（任务步骤胶囊 `.running/.done/.error/.skipped/.stopped`）、`.sd`（章节行状态点 7px，`.y` 变绿 / 内联改青色）。
- 指示：`.dot`（8px 状态点 `.ok/.bad/.wait`，wait 有脉冲动画）、`.vbar`（54px 显存条）、`.jbar`（7px 任务进度条，渐变填充）。
- 布局：`.row`、`.col`、`.pad`、`.spacer`、`.empty`、`.panel`、`.toolbar`、`.muted`、`.small`、`.hint`、`.grow`。
- 卡片 / 列表：`.book`（书卡）、`.synthdir` / `.novel-folder`（已合成目录树）、`.chapitem`（章节行）、`.sres`（搜索结果行）、`.catcard`（分类卡）、`.rline`（朗读条目行）、`.rawpara`（原文段落）、`.jobbox`（任务卡）。
- 弹窗：`.modal` + `.box`（`min(1060px,94vw) × min(700px,88vh)`）、`.mhead/.mbody/.mfoot`；`.toast` 底部居中。
- 表格：全局 `table/th/td`（13px、表头 sticky `#0a101d`、`tr:hover` 淡蓝、`tr.run` 淡黄）。
- 日志：`.logpre`（12px Consolas、`rgba(4,7,13,.6)` 底、圆角 10）、`.joblog`（11.5px、`max-height:104px`）；`#panelLogs` 纵向 flex（工具条固定 + `#logText` 滚动）。
- 断点：仅两条 `@media`——`≤1150px`：aside 260、chapterside 250、`.rline .rtext` 15px；`≤860px`：chapterside 190、aside 220、`header h1` 14px（`:219-220`）。
- 其它：`body.hide-aside aside{display:none}`（`:218`）。

**视觉现状特征**：深色 + 蓝青渐变主导；描边胶囊 / 徽章极多；`border-radius` 共出现 **3 / 4 / 5 / 6 / 8 / 9 / 10 / 11 / 12 / 14 px 十种数值**（另有 `999px` 与 `50%`）；多处内联样式；emoji / 符号作图标；全文件 `font-size` 共 **10.5 / 11 / 11.5 / 12 / 12.5 / 13 / 13.5 / 14 / 15 / 16 / 17 / 19 px 共 12 档**；小号文字 10.5–11.5px 使用 `--dim` 低对比色较多。

### 1.3 当前页面结构图

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ header 54px: [☰ 书架] 小说朗读·情感单音色  [●标注模型·X ▾select 就绪 启动/停止] [●语音服务·Q8_0 就绪 启动/停止]  [显存条…][I盘·C盘] │
├──────────────────────────────┬───────────────────────────────────────────────────────────────┤
│ aside 310px                  │ section.content                                               │
│ ┌ 已合成语音（可折叠）       │  #empty（未开书）                                              │
│ │  书名 N 本 [刷新]          │  或 #main：                                                    │
│ │  📁 书A 3/10章             │  ┌ .bookhead：书名 / source / 下载 / 统计胶囊                    │
│ │  已合成·时长·听到·成品     │  ├ .playerbar：▶开始朗读 ⏹停止 info 预取[3]条 状态              │
│ │  [▶继续收听][查看目录]     │  ├ .ctrlbar：⚡批量生成 音色 种子 格式M4B/MP3 强制重做 已勾选… 只标注/只合成/只封装 │
│ │  📂 目录路径 · 章节列表    │  ├ #jobBox：任务卡（步骤/进度/元信息/日志/暂停/停止）           │
│ ├ 搜索书名/作者 [搜索]       │  ├ .tabs：📖阅读·选段朗读 │ 章节明细 │ 运行日志                 │
│ │ [全部分类▾][排序▾]         │  └ .panel：                                                   │
│ │ 上传 TXT/EPUB/CHM  hint    │     · 阅读 = 章节目录 320px ｜ 阅读区（readerhead/tool/body）  │
│ │ 书卡×N（徽章：已标/已合成/听到）│     · 章节明细 = 面包屑 + 分类卡片 或 10 列表格 + 分页      │
│ │ 上一页 第x/y页·共n本 下一页 │     · 运行日志 = 4 个日志源按钮 + 日志路径 + 日志正文 pre       │
│ └ 本地路径输入 [打开]        │                                                               │
└──────────────────────────────┴───────────────────────────────────────────────────────────────┘
  弹窗：editModal（情绪稿） / seedModal（种子试听）    浮层：toast（底部居中）
```

### 1.4 各板块逐项盘点

#### 1.4.1 顶栏 `header`（`:224-232`，逻辑 `renderTop :538-587`、`svcAction :589-608`、`changeLlmModel :610-621`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 书架开关 | 按钮 `☰ 书架`，`toggleAside()` 切 `body.hide-aside`；无持久化 | 收起后仅此按钮能恢复 |
| 品牌标题 | `小说朗读 · 情感单音色`，渐变文字 17px | — |
| 标注模型胶囊 `#svcLlm` | 状态点 `.dot`（ready 绿 / starting·loading 黄脉冲 / error 红 / 其它灰）+ 名称 `标注模型 · <短名>` + 下拉 `#llmModelSel` + 状态文字 `#svcLlmState` + 动态追加的「启动/停止」按钮 | 名称取「运行中模型」或「已选模型」；短名规则 `llmShortName :528-537`：DeepSeek-V4-Pro 9B / Huihui 9B / Huihui 35B MTP / Qwen3.6 35B / Qwen3.5 0.8B（其它截 22 字 + …）；状态文案 `STATE_TXT :417`：就绪/加载中/未启动/出错；`restart_required` 时显示「·需重启」；`title` 提示当前运行模型+模式标签、已选模型+模式标签 |
| 模型下拉 | 选项来自 `overview.services.llm.models`（`{path,label,size_mb,mode,mode_label,…}`），显示 `label · N MB`；无模型时显示「（未扫描到标注模型）」；选项签名变化才重建；`change` 调 `POST /api/service/llm/model {model}` 后 toast（已选择…点启动；需重启时提示先停再启），失败回滚下拉 | 任务运行中禁用；后端也会拒绝运行中切换 |
| 服务启停按钮 | `svcAction(name, act)` → `POST /api/service/{llm\|tts}/{start\|stop}`；llm 启动带 `{model: sel.value}`；按钮文案「启动/停止」由 `canStop`（ready/starting/loading）决定；成功 toast，失败 toast 错误 | 任一任务运行中按钮禁用（`.disabled = running`）；启动 tts 会先停 llm（8G 显存互斥） |
| 语音服务胶囊 `#svcTts` | 状态点 + `语音服务 · Q8_0`（`ttsModelShort()` 从文件名取量化标签，`:444-448`）+ 状态文字 + 启动/停止按钮 + `title` 显示完整模型文件名和标签（`ttsModelLabel :437-443`：1.7B Q8_0 质量优先 / 1.7B Q4_K 速度优先 / 0.6B Q8_0 小模型 / 未检测到模型） | 同任务禁用；不显示模型下拉 |
| 显存胶囊 `#chipGpu` | `显存 <vbar> 已用 x / y MB（空闲 z）`；vbar 宽度 = used/total；无数据时「显存 不可用」 | 无阈值变色，不显示 `min_free_vram_mb` |
| 磁盘胶囊 `#chipDisk` | `I盘 xxG · C盘 yyG`（来自 `overview.disk`） | 无低空间警告 |

*说明：`renderTop` 里用 `btnId.replace('Btn','State')` 找状态节点，但 HTML 中并没有 `svcLlmBtn/svcTtsBtn`，实际取到的是 `#svcLlmState/#svcTtsState`；启动/停止按钮仅首次 `append`，之后复用。*

#### 1.4.2 左侧栏 · 已合成语音目录（`:236-246`，逻辑 `:678-755`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 根行 | `▸/▾` 箭头 + 📁 + 「已合成语音」 + `#synthCount`（`N 本`）+ 「刷新」按钮（阻止冒泡，`refreshSynthLibrary(true)` 后 toast「已刷新：N 本已合成语音」） | 默认收起；展开才 `GET /api/library/synth` 拉取；再刷新不自动轮询 |
| 列表容器 `#synthTree` | `max-height:260px` 内滚动（`:145`） | 空态：「暂无已合成语音的书 / 完整合成至少一章或封装成品后会出现在这里」 |
| 书文件夹 | 最新合成时间倒序（后端 `last_ts`）：`📁 书名 · synth_done/chapter_count章`，点击打开书 | 展开状态记在 `S.synth.expanded[bid]`（仅内存） |
| 副信息行 | 徽章「已合成 N 章」、总时长（`fmtDur`）、有断点时「听到 第N章」（`title` 含完整断点文案）、成品下载链接（`.dl`：`⬇ M4B · 12.3 MB`，`download` 属性，`title` 为相对路径）或「未封装」、`spacer`、「▶ 继续收听」（primary mini，`title` 为断点文案）、「查看目录 / 收起目录」 | 下载链接指向 `/api/book/{bid}/output/{fmt}` |
| 继续收听 | `continueListening(bid, ev)`：若正在播这本 → `togglePlay()` 切暂停/继续；否则 `openBook(bid)`；若在播别的书 `stopPlay()`；把章节勾选重置为全选（`S.sel=null`）以便整本续播；`togglePlay(true)` 跳过任务拦截（缓存命中时任务运行中也可播） | 出错 toast；清空部分勾选无提示 |
| 展开的目录块 | 目录路径 `📂 folder_rel 或 folder`（title 为绝对路径）；`封装成品：` 成品链接或「暂无（完成封装后也会放进这个书目录）」；`播放列表：合成章节.m3u8（N 章）`；`<details>已合成章节（总数）` → 有序列表（最多 300 条：标题 + 时长，`ol` `max-height:150px` 内部滚动），超出提示「仅列前 300 章，共 N 章；完整列表在书目录的播放列表里」 | `folder_rel` 来自后端；空目录显示「（目录未生成）」 |

#### 1.4.3 左侧栏 · 书库（`:247-276`，逻辑 `:623-676,780-801`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 搜索框 `#q` | 占位「搜索书名 / 作者」；回车或点「搜索」→ `S.lib.offset=0; refreshBooks(true)`（`refresh=1` 强制重扫书库） | 关键词变化自动重置页码（`refreshBooks :624-627`）；点按钮与回车都会触发强制重扫 |
| 分类下拉 `#libCat` | 「全部分类（N 本）」+ 各分类 `名字（n）`；选项签名变化才重建，当前分类失效回退空 | 来自 `GET /api/books` 的 `categories`；change → `offset=0; refreshBooks(false)` |
| 排序下拉 `#libSort` | 按书名（默认）/ 最近朗读 / 最近修改 / 文件大小 / 字数最多 | 对应接口 `sort` |
| 上传 `#fileLabel` | 小标签样式按钮「上传 TXT / EPUB / CHM」内藏 `input[type=file] accept=".txt,.epub,.chm"`；`uploadFile` 用 `FormData` POST `/api/books/upload`，成功后 `setBook` + 刷新书库 + toast「已导入：书名」；失败 toast；无论成败清空 input | 无上传中状态、无大小提示、无拖拽 |
| `#libCount` | `hint` 空节点，**代码里从未赋值**（死元素） | — |
| 书卡列表 `#booklist` | 每张卡：书名（`display_title`，单行省略 + title 全称）；作者（`it.author` 有才显示）；`.s`：分类小标 `dir` 或「未分类」+（有 `chapter_count` 时 `N 章 · 字数`，否则 `扩展名 · 大小`）；徽章行：`已标 x/y 章`（绿）、`已合成 x/y 章`（青）、`听到 第N章`（黄） | 当前书加 `.active`；点击 `openBook(id)`；空态「没有匹配的书」；`fmtChars` ≥1 万显示「x.x 万字」，`fmtSize` MB/KB/B |
| 分页 | `上一页` · `第 x / y 页 · 共 n 本` · `下一页`；每页 60 本（`S.lib.limit=60`，后端上限 200） | 越界夹取 |
| 本地路径打开 | 提示「或输入本地文件路径直接打开」+ 输入框 `#pathInput`（占位 `I:\...\书名.txt / .epub / .chm`）+「打开」按钮 → `POST /api/books/open {path}` → 成功 `setBook` + 刷新书库；空输入 toast「请先填写文件路径」 | 失败 toast 后端错误 |

#### 1.4.4 空态（未打开书）

`#empty`（`:279`）：居中两行文字「从左侧选一本书，或上传 TXT / EPUB / CHM 文件 / 整本书用同一个音色，按每句的情绪来朗读」。

#### 1.4.5 书籍头部 `.bookhead`（`:281-287`，逻辑 `renderBook :809-832`）

| 元素 | 现状细节 |
|---|---|
| 书名 | `#bkTitle` = `meta.title \|\| meta.id`，19px |
| 来源 | `#bkMeta` = `meta.source`（完整本地路径，自动折行） |
| 成品下载 | `#bkDl`：每个 `outputs` 一个 `.dl` 链接 `⬇ M4B · 12.3 MB`（`format.toUpperCase()` + `fmtSize(bytes)`） |
| 统计胶囊 `#bkStats` | 章节 `summary.chapters`；字数 `summary.chars`（原样数字，未用 `fmtChars`）；已标情绪 `script_done/chapters`；已合成 `synth_done/chapters`；`pending_join>0` 时显示「待拼接 n 章」；条目 `summary.lines`；音频时长 `fmtDur(summary.duration_s)` |

*另：`#voiceInfo` 不在书头，在批量工具条 `.ctrlbar`（由 `renderBook :824-825` 写入）；`updatePlayInfo()` 与 `applyJobState()` 也在 `renderBook` 末尾调用。*

#### 1.4.6 播放条 `.playerbar`（`:288-295`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 播放 / 暂停主按钮 `#btnPlay` | 文案由 `updatePlayInfo :1583-1607` 推导：未播放且有断点「▶ 继续朗读」，无断点「▶ 开始朗读」；播放中「⏸ 暂停」；暂停中「▶ 继续播放」 | 任务运行中且 `kind !== 'tts'` 时禁用（`applyJobState :1434-1438`） |
| 停止朗读 `#btnPlayStop` | 未播放时禁用；播放 / 暂停时可用；`stopPlay()` | — |
| 播放信息 `#playInfo` | 播放中队列模式：`所选 N 条 · 第 i/N 条 ｜ 第 ch 章《标题》第 li/total 条`；普通模式：`第 ch 章《标题》 · 第 li/total 条`；未播放有断点：`上次听到：第 ch 章 · 第 li/total 条`（若该章无条目数则只显示 `第 n 条`）；无断点：`从第 1 条开始朗读` | 状态实时刷新的入口是轮询 / 播放循环调 `updatePlayInfo()` |
| 预取输入 `#prefetchAhead` | 标签「预取后 [number 1–99999] 条」，`title` 解释两层缓冲、改完立刻生效、存本机；`onchange=setPrefetchAhead` 夹取后写 `localStorage['nr_lite_prefetch_ahead']`、toast 说明前 3 条放内存其余落盘 | 默认 3；常量 `PREFETCH_DEFAULT=3, MIN=1, MAX=99999, HOT_KEEP=3`（`:1444`） |
| 状态文字 `#playStatus` | 由 `setPlayStatus` 写入：空 /「准备中…」/「正在合成这一条…」/「读取已生成音频…」/「朗读中[ · 已预生成后 N 条]」/「已暂停[ · …]」/「出错：…」/「网页服务重启中，自动重连…」 | `readyAheadCount()` 最多向后数 200000 步防死循环 |

#### 1.4.7 批量生成工具条 `.ctrlbar`（`:296-308`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| ⚡ 批量生成有声书 `#btnAuto` | `runAuto()`：无勾选 toast「请先在章节列表里勾选要处理的章节」；否则 `POST /api/book/{bid}/auto {formats, chapters, force_script:forceAll, force_tts:forceAll}`；`startJob` 先 `stopPlay(false)` 停朗读再请求 | 任务运行中禁用；`chapters=null` 表示全选 = 整本 |
| 音色 `#voiceInfo` | `音色：Serena · 温暖柔和的女声`（从 `overview.voices` 按 `book.voice` 查 `{id,label}`；找不到显示 id 或默认 `voice_default`） | 只读，无切换入口（产品规则） |
| 种子按钮 `#seedBadge` | `🎧 种子 123456 · 自选/默认`；`title` 含固定种子、默认种子、引擎、音色；`refreshSeedInfo` 在开书时 GET `/api/book/{bid}/seed`；失败显示「🎧 种子：读取失败」 | 点击 `openSeedModal()` |
| 输出格式 | `#fmtM4b` 默认勾选、`#fmtMp3` 默认不勾；`fmts()` 两者都未勾时**静默回退** `['m4b']` | 无内联提示 |
| 强制重做 | 一个复选框 `#forceAll`；`auto` 同时作用于 `force_script` 与 `force_tts`；`script/tts` 步骤传 `force` | 无二次确认、无解释，无法只强制其一 |
| 已勾选提示 `#selInfo` | `已勾选 k/N 章（批量生成与整本连播按勾选顺序）`，由 `renderChaptersPanel` 写入（即使面板隐藏） | 全选时 k=N |
| 只标注情绪 `#btnScript` / 只合成语音 `#btnTts` / 只封装 `#btnMux` | `runStep(kind)`：无勾选 toast；POST `/api/book/{bid}/{kind}`，body `{formats, chapters, force:forceAll}`；后端 `script/tts` 只读 `chapters`、`force`（忽略 `formats`），`mux` 只读 `formats`、`chapters` | 任务运行中禁用 |

#### 1.4.8 任务面板 `#jobBox`（`:309`，逻辑 `renderJob :1870-1922`、`jobAction :1923-1932`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 卡片容器 | `.jobbox`，状态 `done` 绿边、`error` 红边；无任务时清空 | 显示的是全局唯一 `overview.job`，跨书也显示，标题后缀 `（book_id）` |
| 头部行 | `kind_label`（标注情绪 / 合成语音 / 封装音频 / 一键朗读）+ 状态徽章（运行中黄 / 已完成绿 / 出错红 / 已停止灰）+ 附加标记「· 已暂停」「· 停止中…」+ 当前消息 `message \|\| phase`；运行中显示「暂停/继续」和「停止」按钮 | `jobAction('pause'\|'resume'\|'stop')` → `POST /api/job/{act}`；`r.ok===false` 时 toast「操作无效：当前没有运行中的任务」；停止 toast「已发出停止指令，正在停止…」、暂停「已暂停」、继续「继续运行」 |
| 步骤胶囊 | 仅 `auto` 任务有 `steps`（标注情绪 → 切换模型 → 语音合成 → 封装）；每步显示 `label：detail`，状态类 `pending/running/done/error/skipped/stopped`，`detail` 放 `title` | 单步任务 `steps` 为空不渲染 |
| 进度条 | `job.unit_n ? Math.round(job.unit_i / job.unit_n * 100) : 0` | 仅当有 unit 进度 |
| 元信息行 | 当前步骤 `phase`；`chapter_n` 时「章节 i/n + chapter_title」；`unit_n` 时「unit_name i/n」；已用 `fmtDur(elapsed_s)`；预计剩余 `eta_s != null ? fmtDur(eta_s) : '-'`；`speed` 有才显示 | `ch_unit_i/ch_unit_n`、`started/ended`、`params`、`result` 均未展示 |
| 错误行 | `job.error` 红色 12px（`:1907`，`style="color:#ffb4c0"`） | — |
| 任务日志 | `job.logs.slice().reverse()`（最新在上）放入 `<pre class="joblog">`（`max-height:104px` 滚动） | 重绘时保留滚动位置：原在顶部就跟随最新（scrollTop=0），往下翻看旧行保持 `oldScroll` |
| 重绘保护 | `jobHtmlSig` 内容签名不变不写 DOM；`jobPointerDown` 按住时置 `jobPendingRender`，`pointerup/pointercancel` 后再补一致渲染，防止 mousedown/mouseup 落不同节点 | 监听挂在 `#jobBox` 与 `window`（`:2303-2315`） |
| 任务完成联动 | 轮询检测 `running → 非 running`：刷新当前书详情、已合成目录、书库；若正在看任务日志且 `viewingLogs()` 为真则 `loadLog('job', true)`；`done` toast「任务完成：{kind_label}」，`error` toast「任务出错：{error}」 | 任务运行在当前书时每 `Date.now()-S.lastDetailPull > 3000` 才 `refreshBook(true)`；`refreshBook` 仅在 `S.tab` 为 `read/chapters` 时调 `renderBook()`（`:2247`） |

#### 1.4.9 页签 `.tabs`（`:310-314`，逻辑 `switchTab :2109-2117`）

| 页签 | data-tab | 内容 |
|---|---|---|
| 📖 阅读 · 选段朗读 | `read` | `#panelRead`（flex） |
| 章节明细 | `chapters` | `#panelChapters`（`display:''` 块） |
| 运行日志 | `logs` | `#panelLogs`（块，纵向 flex；切到此页调 `loadLog(S.logSrc \|\| 'job')`） |

切换时只切 active 样式与显示（`div.onclick`，无 `role`）；页签不持久化，刷新回 `read`；切回 `read` 时 `renderChapters(); updatePickUI(); highlightPlaying();`。

#### 1.4.10 阅读页 · 章节目录（`#panelRead` 左栏 `:316-326`，逻辑 `:834-1068`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 栏头 | 「章节目录」+ `#chSideInfo` 小字（分类层：`N 篇 · m 个子类`；最底层：`N 篇 · 已选 k/总章数`；平铺：`已选 k/总章数 章`；搜索：`x 个结果` /「搜索中…」）+「全选」「清空」按钮（`toggleAll(true/false)`） | 无树时没有「全部分类」面包屑 |
| 本书搜索 | 输入 `#bkSearch`（占位「搜本书篇名 / 正文…（回车）」）+「搜索」按钮 → `doBookSearch()`：`GET /api/book/{bid}/search?q=&limit=200`，带 token 防竞态；空串等于清空搜索 | 进入搜索态后侧栏与「章节明细」都切到结果视图；退出搜索恢复 |
| 搜索态 | 顶部面包屑：`🔍 搜「q」· 退出搜索`；加载中「正在搜索全书（篇名 + 正文）…」；失败「搜索失败：…」；空「没有找到「q」」；结果数 `找到 N 篇（只显示前 200 篇）`；每条：章号 + 高亮标题 + 高亮片段 `snippet` + 所属分类 `📁 cat · n 字`（无树只显示字数）；点击 `readChapter(index)` | 高亮 `hlText` 大小写不敏感 `<mark class="hl">`；结果项无复选框；`hit` 字段未用 |
| 分类层级浏览（有 `meta.tree`） | 顶部粘性面包屑：`全部分类 › …当前分类`（可点回上级）；分类层每行 `📁 分类名 · n 篇`，点击进入；`node.children` 存在即分类层 | CHM 书库模板（如色库全书）有 2 万+ 篇多级分类；TXT/EPUB/普通 CHM 无树走平铺 |
| 篇目行 | `.chapitem`：复选框（勾选批量范围，`stopPropagation` + `toggleOne`，`title="加入批量生成范围"`）、章号（`.cidx` 10.5px 右对齐）、标题（两行截断，`title` 全称）、右侧两个状态点（`<i class="sd y">` 绿 = 已标注，内联 `background:#22d3ee` = 已合成；共用 `title="绿点=已标注 / 青点=已合成"`），当前阅读章 `.active`；点击整行 `readChapter(index)` | 分页 `SIDE_PAGE=100`，每页 100 条，超出一页显示 `.listpager`（上一页 / x/y 页 / 下一页） |
| 平铺模式 | 无 `tree` 时直接列表分页，同样每页 100 | — |
| 空态 | 「没有章节」/ 未开书「打开一本书后显示章节」 | — |

#### 1.4.11 阅读页 · 阅读区（`:327-338`，逻辑 `:1169-1358`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 阅读头 `#readerHead` | 「◀ 上一章」+「第 idx 章 标题」+ `muted`：`chars 字` + 状态文案（逐条已合成（x/y）· 待拼接/封装；逐条已合成 x/y；已合成/未合成；未标注情绪）+ 右侧：无情绪稿时「标注本章」（`redoScript`）+「下一章 ▶」 | `stepChapter(±1)` 到边界 toast「已经是第一章/已经是最后一章」；有稿时无「编辑情绪稿」入口（只能去章节明细） |
| 选段工具条 `#readerTool` | 仅在有情绪稿时显示：`本章全选` 复选 `#pickAll`（支持 indeterminate）、`#pickInfo`（已选 n 条 / 未选条目）、`▶ 朗读所选`（`playPicked`）、`清空选择`、提示「勾选段落/句子后只读所选；点某条的“▶ 从这里读”从该条开始」 | 任务运行中（非 tts）点朗读被 `jobBlocksPlayback()` 拦截并 toast「有任务正在运行，等它结束或先停止再朗读」 |
| 未标注章节 | 黄色提示条「本章还没有情绪稿，下面是原文（只读）。点右上角“标注本章”或上方“只标注情绪 / 批量生成有声书”，完成后即可按条选择朗读。」+ 原文段落 `.rawpara`（16px / 1.95 / 最大 46em / 两端对齐） | 从 `/api/book/{bid}/chapter/{idx}` 的 `text`（`text_head` 兜底；CHM 只读单页；大书不反序列化整本） |
| 已标注章节条目行 `.rline` | 复选框（Shift 连选 `lineCheck`）、序号 `.lnum`（11px，`--dim`）、情绪标签 `.emo`（max-width 74px≈内容 60px，6 个汉字起截断省略；统一蓝底 `rgba(79,124,255,.16)`）、正文 `.rtext`（16px/1.9 两端对齐，行宽最大 48em）、右侧「▶ 从这里读」（`.playone`，**默认 opacity 0，仅 hover 或 playing 时显示**） | 行 hover 淡蓝；`.picked` 蓝底描边；`.playing` 青色 14% 底 + 青色边 + 左侧 3px 内阴影条，若未暂停 `scrollIntoView({block:'nearest'})` 平滑滚动跟随（`:211`） |
| 正文加载过程 | 切换章节无缓存时先显示「正在加载章节…」；失败显示「加载失败：<err>」；读过的章节缓存在 `S.readCache`，签名（章号 + 是否有稿 + 条数）变化才重读 | `ensureReader()`：若当前章仍存在保留；否则用 `S.book.progress.chapter`（若在章节目录中）否则第一章 |
| 选段播放 | `playPicked()` 遍历全书章节按顺序收集勾选的 `"章:条"` 组成 `queue`，调 `startPlay(queue[0].ch, queue[0].line, queue)`；队列播完即停并 toast「所选条目已读完（共 N 条）」/「所选条目已读完」 | 勾选集合 `S.pick` 跨章保留，换书才清空 |
| 单条起播 | `playFrom(idx, li)` → `startPlay(idx, li, null)`：按当前勾选章节范围连播（从该条往后，章末自动进勾选范围内下一个有情绪稿的章） | — |
| 播放高亮 | `highlightPlaying()`：移除旧 `.playing`，若正在播的章 == 当前阅读章则加 `.playing` 并滚动跟随 | 暂停时不滚动 |

#### 1.4.12 章节明细 `#panelChapters`（`:340`，逻辑 `:1070-1163`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 顶栏 `.crumbbar` | 标题（「章节目录」树态 /「章节明细」平铺态 /「🔍 搜索结果」）+ 面包屑 + 右侧 `selTxt`（已勾选 k/N 章…） | 搜索态时同一份 `S.search` 驱动 |
| 搜索态 | 标题「🔍 搜索结果」+ `「q」退出搜索` + 右侧总数；加载/失败/空文案与侧栏一致；结果映射 `chapterByIndex` 后渲染完整 10 列表格 | 若搜索结果含当前书不存在的章号会被过滤掉；无「当前为搜索结果」提示条 |
| 分类层（有 tree 且存在子分类） | `.catcards` 网格自适应（`minmax(220px,1fr)`，gap 10）：每张 `📁 名称` + `m 个子类 · n 篇 · 已标注 x · 已合成 y`（为 0 不显示）；点击 `enterCatEl` 进入下一级 | 每张卡统计遍历 `chaptersInNode(c)`（WeakMap 缓存 `_nodeChsCache`） |
| 最底层 / 平铺态 | 10 列表格：复选框（表头全选 `#chkAll` 支持 indeterminate）、章号、章节名、字数、块、条目（有条目时显示条数，`fallback_blocks` 追加「（兜底 N 块）」）、情绪标注（`已标注` 绿 / `未标注` 灰）、语音合成（`逐条已合成` 绿 + 第二行小字「待拼接/封装」；`逐条 x/y` 灰；`已合成` 绿；`未合成` 灰）、时长（`fmtDur` / `待拼接` / `-`）、操作（有稿才有「看/改情绪稿」；恒有「重标」「重合成」） | 行 `class=run` 当任务运行在本章（`job.status==='running' && job.book_id===S.bid && job.chapter_index===c.index`）黄底高亮；`重标` → `POST script {chapters:[idx], force:true}`；`重合成` → `POST tts {chapters:[idx], force:true}`；均无确认 |
| 分页 | `DET_PAGE=100`；`第 x/y 页 · 共 n 章（每页 100）` | 切页调 `detPageMove`，不重置滚动 |
| 空态 | 「没有章节」colspan=10 | — |

#### 1.4.13 运行日志 `#panelLogs`（`:341-350`，逻辑 `:2108-2235`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 日志源按钮条 | 4 个按钮：任务日志 `loadLog('job')`、应用日志 `app`、标注模型日志 `llm`、语音服务日志 `tts`——**没有 active 高亮** | 固定在面板顶部不随日志滚动 |
| 日志路径 `#logPath` | 任务日志显示说明「任务日志（最新在最上面，停在顶部时自动刷新）」；其它显示 `r.path` 或日志目录 +「（引擎日志已自动译成中文，原始英文仍在日志文件里；最新在最上面，停在顶部时自动刷新）」 | 长路径会把工具条撑高/换行（`.toolbar` 可 wrap） |
| 日志正文 `#logText` | `<pre class="logpre">` flex:1 滚动；文本内容不变时不重写 DOM（`setLogText` 比较 `el.textContent === t`） | 各源空态：「（当前没有任务日志）」「（暂无日志）」（前端兜底）、「（还没有日志）」（服务端返回） |
| 内容来源 | `job`：取 `S.ov.job.logs` 倒序后逐行 `zhAppLogLine` 翻译；`app`：GET `/api/logs/source?src=app&lines=300` 逐行 `zhAppLogLine`；`llm/tts`：GET `/api/logs/source?src=…&lines=300`（服务端 `zh:true` 已翻译），前端若 `zh` 非真才用 `zhEngineLine`（含 `zhLlamaBody` / `zhSpeechLine` 正则中文化）；错误时非静默直接 `setLogText(e.message)` | 引擎日志只改网页显示，原始英文日志文件不变；`zhAppLogLine` 还会把「TTS 健康信息=…」「全书单音色：…」「任务完成 \| …」「任务开始 \| …」格式化成中文摘要 |
| 自动刷新 | `viewingLogs()` **五个条件**：① `S.tab==='logs'` ② 有 `S.logSrc` ③ `#panelLogs` 存在、`style.display!=='none'` 且 `clientHeight` 非 0 ④ `document.visibilityState==='visible'` ⑤ `#logText` 不存在或 `scrollTop<=4`。同时满足且 `Date.now()-(S.logPullAt\|\|0) >= 1500` 才在轮询里 `loadLog(S.logSrc, true)`；轮询本身 1.2s | 往下翻看旧行或切到别的页签/窗口即暂停刷新；重新滚回顶部才恢复（页面里没有「回到顶部」按钮，只能手动滚） |

#### 1.4.14 情绪稿编辑弹窗 `#editModal`（`:355-372`，逻辑 `:1934-1965,2093-2106`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 打开 | `openEdit(idx)` GET `/api/book/{bid}/chapter/{idx}`，把 `script.lines` 拷到 `S.edit.lines`；`#editTitle` = `第 idx 章 · 标题（n 字）`；显示弹窗 | 标题栏右侧说明「每一行是一条朗读条目：文本逐字保留，情绪决定这一句的念法」 |
| 表格 | 列：`#`、朗读文本（`<textarea>` 铺满，`min-height:44px`，可手动 resize）、情绪（`<input list="emoList">`，datalist 在首次打开时由 68 个情绪词填充）、删除按钮「删」 | 输入实时写回 `S.edit.lines[i]`；无字数提示、无校验样式；每次增删整表重绘（未保存内容已写回 S，不丢） |
| 底部 | 左「+ 添加一条」（追加空行 `{text:'', emotion:'平静'}` 并聚焦最后一个 textarea）；右 `共 n 条`、「取消」、「保存」 | 固定尺寸 `min(1060px,94vw) × min(700px,88vh)` |
| 保存 | `saveEdit()`：过滤 `text.trim()` 为空的条目；全空 toast「至少保留一条」；POST `/api/book/{bid}/chapter/{idx} {lines}`（后端 `normalize_entries` 经 `_clean_emotion` 清洗并作废本章合成标记）；成功 toast「已保存 n 条；该章需要重新合成」→ 关窗 → 删该章缓存 → `refreshBook(true)` → 若当前正在读该章则 `readChapter(idx)`；失败 toast | 任务运行中后端拒绝保存（接口返回错误，弹窗只 toast） |
| 关闭 | 「取消」按钮 `closeEdit()` 直接关闭丢弃修改；`Escape` 仅当 `S.edit` 存在时关闭；点遮罩不关闭；无未保存提示、无焦点陷阱、无 `role=dialog` | — |

#### 1.4.15 种子试听弹窗 `#seedModal`（`:373-401`，逻辑 `:1966-2092`）

| 元素 | 现状细节 | 状态 / 边界 |
|---|---|---|
| 打开 / 顶栏 | `openSeedModal()`：未开书 toast「先从左侧打开一本书」；显示弹窗、清空 `#seedResults/#seedStatus`；顶栏「种子试听」+ `#seedCurrent`（`当前种子：x（自选/默认）· 音色 V · 默认 d`）；再次 GET `/api/book/{bid}/seed` | 弹窗高度 `auto; max-height:88vh`，宽 `min(1060px,94vw)` |
| 说明文案 | 「粘贴一句正文（160 字以内），用不同采样种子合成多条试听；选定后全书统一使用该种子，已合成的章节需要重新合成。」 | — |
| 直接设置 | `#seedDirect`（`inputmode=numeric`，占位 `0 ~ 2147483647`，打开后改成 `默认 d`）+「保存为本书种子」+ `#seedDirectHint`（`默认 d，自选后全书统一按该种子合成`） | `setSeedDirect`：必须是 0~2147483647 整数，否则 toast；校验失败直接调用 `selectBookSeed(n)`，成功才清空输入 |
| 试听文本 | `#seedText` textarea（3 行，占位「粘贴要试听的一句话……」） | 前端不检查 160 字（后端超长返回错误显示在 `#seedStatus`：「试听失败：…」） |
| 随机试听 | `随机数量` number 1–6 默认 4 + 按钮「随机种子试听」`runSeedAudition('random')` | 请求 `{text, count}`；两个试听按钮同时禁用直到返回 |
| 指定种子试听 | 提示「或手填种子：」+ `#seedManual`（占位「如 123456,789012」，允许逗号/空格/中文逗号/分号分隔）+ 按钮「按指定种子试听」 | 校验：纯数字、`Number.isSafeInteger`、0~2147483647、去重、最多 6 个，否则 toast；请求 `{text, seeds}` |
| 状态行 `#seedStatus` | 合成中：「正在合成试听，请稍候（每个种子一次 TTS 请求）…」；完成：「试听完成：k/n 个种子 · 引擎 <engine>」；失败：「试听失败：<msg>」 | 请求 POST `/api/book/{bid}/seed/audition`；后端逐种子合成（必要时拉起语音服务）；期间看门狗凭 `_seed_audition_lock` 跳过收尾 |
| 试听结果 `#seedResults` | 每个种子一块（内联边框分隔）：`种子 n` + `duration_s s · 基频 f0 Hz` + 若 `pitch_ok===false` 红字「· 音高越界」+ 右侧「使用此种子」（`selectBookSeed(seed)`）+ `<audio controls preload=metadata src=url>` 铺满；失败项纯文字「种子 n：合成失败 …」；空结果显示「没有返回试听音频」 | 结果里**不标哪个是当前种子**、不区分默认/自选；试听后返回的最新 `seed/default_seed/custom/voice/engine` 会 `applySeedInfo` 刷新弹窗顶栏与种子徽章 |
| 使用此种子 | `selectBookSeed(seed)` POST `/api/book/{bid}/seed {seed}`；成功 `applySeedInfo`；toast「已选用种子 x」或「已选用种子 x；旧章节合成已作废，重新合成后生效」；`invalidated` 时 `refreshBook(true)` + `refreshSynthLibrary(false)`；失败 toast「设置种子失败：…」 | 后端换种子会 `invalidate_all_chapters` 作废全部已合成章节 |
| 恢复默认种子 | `resetBookSeed()` POST `/api/book/{bid}/seed {seed:null}`；toast「已恢复默认种子 d[；旧章节合成已作废]」；同样刷新 | 无确认；按钮在底栏左端，始终显示 |
| 关闭 | 「关闭」按钮 | 无遮罩点击关闭、无 Escape 关闭（Escape 逻辑只看 `S.edit`）、无焦点陷阱 |

#### 1.4.16 Toast（`:403`，逻辑 `toast :425-426`）

固定在页面底部居中（`bottom:26px`），深蓝底描边，最多一行宽 `80vw`，显示 3200ms 后自动消失，新的 toast 覆盖旧的（单实例）。**所有成功、错误、提示都走这一条通道**，没有类型图标、没有持久错误区（除任务面板 error 行）。

#### 1.4.17 全局 Key / 状态行为（`S`、`P`、轮询、看门狗）

**`S`（`:408-416`）**

| 字段 | 含义 |
|---|---|
| `ov` | `/api/overview` 最新快照（服务、显存、磁盘、任务、音色等） |
| `bid` / `book` | 当前书号 / `GET /api/book/{bid}` 详情（`meta, chapters, tree, summary, voice, progress, outputs`） |
| `tab` | `read \| chapters \| logs` |
| `lib` | `{q, cat, sort, offset:0, limit:60, total:0, items:[], categories:[]}` |
| `synth` | `{open, items, total, expanded:{bid:true}}` |
| `logSrc` / `edit` / `seedInfo` | 当前日志源 / 编辑弹窗草稿 `{idx, lines}` / 当前书种子信息 `{_bid, seed, default_seed, custom, voice, engine}` |
| `lastDetailPull` / `prevJobStatus` / `detailBusy` | 详情刷新节流 / 任务状态跃迁检测 / 防重入 |
| `sel` / `selBid` / `selVer` | 勾选：`null`=全选，`Set`=部分勾选；所属书号；版本号（缓存键） |
| `browse` | `{path:[], sidePage:0, detPage:0}` 分级浏览路径与两处页码（两侧联动） |
| `search` | `{open, q, items, total, loading, token, error}` 本书内搜索（侧栏 + 明细共用） |
| `pick` / `lastPickKey` | 正文选段朗读集合 `"章:条"` 与 Shift 连选锚点 |
| `readIdx` / `readChapter` / `readToken` / `readCache` / `readSig` | 当前阅读章、章节正文+情绪稿响应、竞态 token、按 `bid:idx` 缓存、加载时章节签名 |
| 其它动态字段 | `logPullAt`（`:2217`）、`logSrc`；`S.edit`、`S.seedInfo` 见上 |

**`P`（`:1456-1464`）**：`job`（播放代次，停止时 +1 让所有循环失效）、`playing`、`paused`、`chapter`、`line`、`audio`、`url`、`resolve`、`timer`（断点保存防抖 250ms）、`queue`（所选条目临时播放列表）、`hlKey`、`ahead`（预取条数）、`cache`（内存 blob 地址，仅最近 ≤3 条）、`warm`（已落盘不再占内存的键）、`ready`（章号 → 整章就绪布尔数组）、`readyPending`、`inflight`、`ctls`（AbortController 集合）。

**其它模块级状态**：`PID`（标签页身份）、`_chMap/_chMapBook`（章号 → 章节对象 Map 缓存）、`_scopeKey/_scopeList/_scopeNext/_scopeFirst`（勾选范围内可播放章的下一章 O(1) 查表）、`_nodeChsCache`（分类节点篇目缓存）、`jobHtmlSig/jobPointerDown/jobPendingRender`、`pollRunning/pollAgain/pollTimer`、`toastTimer`、`_hc`（后端健康检查 3 秒缓存）。

**localStorage**：`nr_lite_bid`（打开成功即写）、`nr_lite_sel_<bid>`（`sel===null` 时移除该键，否则存排序后的章号数组）、`nr_lite_prefetch_ahead`（1–99999）。

**轮询与看门狗（`:2261-2320` + `server.py:53-186`）**：

- `pollOnce()`：单链，正在跑再催只置 `pollAgain`，结束后 60ms 立刻再跑一次否则 1200ms 后跑；每次 GET `/api/overview?pid=<PID>&vis=<可见1/隐藏0>`。服务端中间件 `_page_alive_mw` 收到 overview 就 `_tab_ping(pid, visible)` 并最多每秒写 `.cache/ui_alive.json`。
- 任务状态变化时刷新书详情 / 已合成目录 / 书库 / 任务日志；日志自动刷新条件 `viewingLogs()`（五条件）+ ≥1500ms。
- `visibilitychange` 触发 `pollOnce()`；`pagehide` 发 `sendBeacon('/api/pagehide?pid=')`；服务端 `_tab_cleanup` 对 pagehide 的标签 4 秒无心跳（`PAGE_LEFT_GRACE=4`）、可见标签 12 秒无心跳（`PAGE_GONE_GRACE=12`）、隐藏标签 600 秒无心跳（`PAGE_HIDDEN_GRACE=600`）即判离场，最后一个标签离场即停任务 + 停两模型服务并删除 `ui_alive.json`；`_seed_audition_lock` 持锁期间看门狗跳过收尾。
- 初始化 `init()`（`:2322-2330`）：填预取输入 → `refreshBooks(false)` → `refreshSynthLibrary(false)` → `pollOnce()` → 读 `nr_lite_bid` 并 `openBook`（失败清键）→ 注册 Escape 监听（仅关闭编辑弹窗）。
- 说明：`refreshBooks(false)` 初始化时带 `refresh=0`；搜索按钮与回车带 `refresh=1` 强制重扫。

### 1.5 前端使用的接口契约速查

| 方法 | 路径 | 请求关键字段 | 响应关键字段 | 界面用在 |
|---|---|---|---|---|
| GET | `/api/overview?pid=&vis=` | — | `services.{llm,tts}`、`gpu{used_mb,total_mb,free_mb}`、`disk{I,C:{free_gb,total_gb}}`、`job`、`voices:[{id,label,gender}]`、`voice_default`、`tts_model`、`tts_model_label`、`llm_model_path`、`min_free_vram_mb`、`ffmpeg_ok`、`ffmpeg`、`library_total`、`llm_online/llm_model/tts_online/tts_info` 等 | 轮询心跳；命令栏、状态栏、任务、音色 |
| POST | `/api/service/llm/model` | `{model}` | `{ok, selected_model, restart_required, model}` | 服务 Popover 模型下拉 |
| POST | `/api/service/{llm\|tts}/start` | `{model?}`（仅 llm） | `{ok, message}` / 400 `{error}` | 服务启动 |
| POST | `/api/service/{llm\|tts}/stop` | `{}` | `{ok, message}` / 400 `{error}` | 服务停止 |
| GET | `/api/books?q=&offset=&limit=&refresh=&category=&sort=` | — | `{total, items:[{id,name,file,path,ext,size,mtime,dir,display_title,author,has_work,chapter_count,chars,script_done,synth_done,progress}], categories:[{name,count}]}` | 书库列表、命令栏最近书 |
| GET | `/api/library/synth` | — | `{total, items:[{id,title,author,chapter_count,chars,synth_done,duration_s,last_ts,outputs:[{format,file,rel,bytes,mtime,url}],folder,folder_rel,playlist,chapters:[{index,title,duration_s}],chapters_total,progress}]}` | 已合成目录 |
| POST | `/api/books/open` | `{path}` | `book_detail()` | 路径打开 |
| POST | `/api/books/upload` | multipart `file` | `book_detail()` | 上传 |
| GET | `/api/book/{bid}` | — | `{meta:{id,title,source,ext,size,mtime,chapter_count,chars,tree?}, chapters:[{index,title,chars,blocks,est_script_s,est_audio_s,est_tts_s,script,lines,fallback_blocks,synth,synth_state:"chapter"\|"lines"\|"partial"\|"",synth_lines_ready,synth_lines_total,duration_s}], tree, summary:{chapters,script_done,synth_done,pending_join,lines,duration_s,chars,script_chars,synth_chars,est_script_s,est_tts_s}, voice, progress:{chapter,line,ts}\|null, outputs, job}` | 打开书 / 定时刷新 / 任务后刷新 |
| GET | `/api/book/{bid}/chapter/{idx}` | — | `{index,title,chars,text,text_head,script:{index,title,blocks,fallback_blocks,chars,lines:[{text,emotion}],edited?}\|null}` | 阅读、编辑稿 |
| POST | `/api/book/{bid}/chapter/{idx}` | `{lines:[{text,emotion}]}` | `{ok, lines}` | 保存情绪稿（后端 `normalize_entries` + `_clean_emotion`，并作废该章合成） |
| GET | `/api/book/{bid}/chapter/{idx}/line/{li}/audio` | — | WAV 二进制（`Cache-Control:no-store`） | 直接朗读 / 预取 |
| GET | `/api/book/{bid}/chapter/{idx}/ready` | — | `{idx, ready:[bool]}` | 整章就绪表 |
| GET | `/api/book/{bid}/search?q=&limit=` | — | `{q,total,items:[{index,title,chars,hit,snippet}],truncated}` | 本书搜索 |
| GET / POST | `/api/book/{bid}/progress` | `{chapter,line}` | GET `{progress}` / POST `{ok,progress}` | 前端只 POST；断点从书详情拿 |
| POST | `/api/book/{bid}/auto` | `{formats, chapters, force_script, force_tts, tts_model?}` | `{ok,message}` / 400 `{error}` | 批量生成（后端把 `force_script` 映射为内部 `force`，见 `server.py:855-861`；`formats` 缺失/空时回退 `["m4b"]`，`:853-854`） |
| POST | `/api/book/{bid}/script`、`/tts`、`/mux` | `/script`、`/tts` 只读 `{chapters, force}`（前端多传的 `formats` 被忽略）；`/mux` 读 `{formats, chapters}`；`formats` 缺失或为空时后端回退 `["m4b"]`（`server.py:842`），仅当传入值全部非法被过滤后才报「至少选一种输出格式」（`:843-845`） | `{ok,message}` / 400 `{error}` | 单步 / 行操作 |
| POST | `/api/job/pause`、`/resume`、`/stop` | — | `{ok}` | 任务控制 |
| GET | `/api/logs/source?src=app\|llm\|tts&lines=300` | — | `{text,path}`（llm/tts 带 `zh:true`，服务端已倒序 + 中文化；app 为原始行） | 运行日志 |
| GET | `/api/book/{bid}/seed` | — | `{ok,seed,default_seed,custom,voice,engine}` | 种子 |
| POST | `/api/book/{bid}/seed` | `{seed: int\|null}` | `{ok,seed,default_seed,custom,voice,engine,invalidated}` | 设种子 / 恢复默认 |
| POST | `/api/book/{bid}/seed/audition` | `{text,count}` 或 `{text,seeds}` | `{ok,voice,engine,text,seed,default_seed,custom,items:[{seed,url?,duration_s?,f0?,pitch_ok?}\|{seed,error}]}` | 种子试听 |
| GET | `/api/book/{bid}/audition/{token}/{fname}` | — | WAV（试听 `<audio>`） | 试听播放 |
| GET | `/api/book/{bid}/output/{m4b\|mp3}` | — | 成品文件（`audio/mp4` / `audio/mpeg`） | 下载 |
| POST | `/api/pagehide?pid=` | — | `{ok}` | 页面离开信标 |
| GET | `/api/ui/alive` | — | 纯文本 `1`/`0` | 启动 bat 判断 |

*未列但后端存在的接口（本次界面不新增入口）：`DELETE /api/book/{bid}`、`POST /api/book/{bid}/voice`、`GET /api/services`、`GET /api/logs?lines=&level=`。*

### 1.6 后端已提供、界面未使用或未展示的数据（可在重设计中补齐而不改后端）

| 数据 | 来源 | 现状 | 可落地的界面位置 |
|---|---|---|---|
| `summary.est_script_s` / `est_tts_s` | 书详情（`library.py:949-950`，按剩余字数/11 估算） | 未展示 | 批量制作「处理范围」预计耗时 |
| `summary.script_chars` / `synth_chars` | 书详情 | 未展示 | 书头 KeyValue 的 title 明细（如「已标字数 / 已合成字数」） |
| `chapters[].est_script_s / est_audio_s / est_tts_s` | 书详情（`:930-932`，按字数/11 估算） | 未展示 | 批量制作按勾选章节动态汇总「预计：标注 ~x · 语音 ~y」；章节表 tooltip |
| `overview.min_free_vram_mb` | overview | 未展示 | 命令栏显存 Meter 阈值变色与 title「合成需空闲 ≥ N MB」 |
| `overview.ffmpeg_ok` / `ffmpeg` | overview | 未展示 | 批量制作「封装环境」LED 状态；title 显示路径 |
| `overview.library_total` | overview | 未展示 | 资源管理器「书库 (N)」页签计数 |
| `overview.voices[].gender` | overview | 未展示 | 音色行 title（如「女声」） |
| `services.llm.{pid,port,uptime_s,error,detail,log_tail,exe,args,model_path,mode_label,selected_mode_label,default_model,models[].mode/mode_label/recommended}` | overview | 仅拼进 `title`，大部分完全未用 | 服务 Popover 的 KeyValue、错误块、最近日志、启动互斥说明 |
| `services.tts.{pid,port,uptime_s,error,detail,log_tail,log_path,models,exe,model}` | overview | 仅拼进 `title` / 日志中文化 | 服务 Popover（模型列表只读） |
| `job.ch_unit_i / ch_unit_n` | 任务快照（`pipeline.py:186`） | 未展示 | 任务控制台 KeyValue「本章进度 x/y」 |
| `job.started / ended` | 任务快照（`:190`） | 未展示 | 任务控制台「开始 HH:MM:SS」 |
| `job.params`（`chapters/force/formats/force_tts/tts_model`） | 任务快照（`:192`） | 未展示 | 任务控制台「参数摘要」 |
| `job.result`（script `{chapters_done,blocks,chars,seconds,skipped?}`；tts `{chapters_done,lines,voice,seconds,skipped?}`；mux `{outputs,assembled}`） | 任务快照（`:190`） | 未展示 | 任务控制台「结果摘要」（完成后可读，不必只靠瞬时 toast） |
| `GET /api/book/{bid}/progress`、`GET /api/logs?level=`、`GET /api/services` | 接口 | 前端未用 | 本次不需要；`/progress` 保留（断点从书详情拿） |
| `search items[].hit`（`title`/`text`）、`truncated` | 搜索接口 | 未展示 | 搜索结果标「篇名命中 / 正文命中」与「只显示前 M 篇」 |
| `meta.ext`、`meta.size`、`meta.chapter_count`、`meta.chars`、`book_item.has_work` | 书详情 / 书库 | 书头未展示 ext/size；书库未用 has_work | 书头格式 Badge；`has_work` 本次不强求 |
| `DELETE /api/book/{bid}`、`POST /api/book/{bid}/voice` | 接口 | 界面无入口 | **本次不新增**破坏性删除入口与换音色入口（产品规则） |

### 1.7 前端必须保留的核心行为逻辑（重设计时原样迁移，不得在改样式时改坏）

1. **打开书**：`openBook(bid)` → GET 详情 → `setBook`：换书时 `stopPlay(false)`、清空选段 `S.pick`、阅读状态/搜索/缓存；恢复该书勾选 `loadSel`；存 `nr_lite_bid`；`showBook` → `renderBook` → `renderSeedBadge` + `refreshSeedInfo`。
2. **书籍勾选**：`S.sel=null` 表示全选；勾选存 `nr_lite_sel_<bid>`；`chaptersParam()` 全选时传 `null`（整本），否则传有序章号数组；`selVer` 驱动播放范围缓存重算；`selBid` 区分书。
3. **直接朗读**：
   - `togglePlay(force)`：播放中切换暂停/播放（暂停只 `audio.pause()`，预取继续）；未播放时检查 `jobBlocksPlayback` → 取勾选范围内有情绪稿的章 → 断点落在范围内则续断点，否则第一可播章第 1 条；断点在章末则跳到下一个可播章；`force=true` 跳过任务拦截（只给已合成目录「继续收听」用）。
   - `startPlay(ch, line, queue)`：`stopPlay(true)` → `P.job++` → 并行启动 `playLoop` 与 `prefetchLoop`。
   - `fetchLine(job,bid,ch,li,keep)`：有 inflight 复用；请求失败（服务重启）最多重试 150 次、600/1500ms 间隔，播放中显示「网页服务重启中，自动重连…」；`!res.ok` 抛后端 `error`；`keep=true` 取 blob 入 `P.cache`，`keep=false` 读完丢弃并入 `P.warm`。
   - `takeLine`：优先内存 `P.cache`；遇共享到「只预热」请求则等它落盘再取一次（命中磁盘缓存）。
   - `playLoop`：队列模式严格按 `P.queue` 走、播完即停并保存断点；普通模式按同一章下一条 → `nextPlayChapter` 勾选范围内下一个可播章第 1 条；到末尾 toast「已读完整本书」/「已读完勾选的章节」；每条开始 `saveProgress`（250ms 防抖 POST）；`audio.onended/onerror` 驱动循环；出错 `setPlayStatus('出错：…')` + toast + `stopPlay(true)`。
   - `prefetchLoop`：当前条请求在途先等 60ms 让路；`ensureWindowReady` 每次最多补 4 章的就绪表；窗口 `step=1..ahead`，前 `HOT_KEEP=3` 条取进内存、之后只要求后端生成落盘；窗口内都备好则 150ms 轮询；出错等 1s。
   - `stopPlay(keepStatus)`：`P.job++`、abort 全部在途 fetch、清 inflight、回收 blob 地址、清空 cache/warm/ready/readyPending、resolve 悬空 Promise、暂停卸载 audio、重置 `playing/paused/queue`、`updatePlayInfo`；`keepStatus=true` 保留状态文字。
4. **任务**：`startJob` 前先 `stopPlay(false)`；`auto` 传 `{formats, chapters, force_script, force_tts}`；`script/tts` 传 `{chapters, force}`；行内「重新标注 / 重新合成 / 标注本章」分别 `script/tts {chapters:[idx], force:true}`；运行中四个主任务按钮禁用；`job.kind==='tts'` 时允许直接朗读，其它运行中禁止；服务启停按钮和模型下拉在任务运行中禁用；任务完成/出错/停止后轮询跃迁刷新（见 1.4.8）。
5. **日志**：倒序（最新在上）；`setLogText` 内容相同不写 DOM；`viewingLogs()` 五条件 + ≥1500ms 才自动刷新；任务日志来自 `S.ov.job.logs` 的最近 40 条。
6. **异常与恢复**：所有 `api()` 抛错要 toast 或显示在对应区域；章节加载 token 防竞态；搜索 token 防竞态；`pollOnce` 单链不并行；任务面板按住按钮不重绘；`pagehide/visibilitychange` 行为不变。

---

## 2. 现有界面的问题分析

### 2.0 先给结论：v1.0 方案与本次风格定义的冲突（v1.0 视觉方案已废弃）

| 维度 | v1.0 方案（已废弃） | 本次风格定义（v2.0 采用） |
|---|---|---|
| 顶栏 | 56px Topbar，品牌 17px/700 + 副标题胶囊 | **40px 命令栏**，Logo 16px + 品牌 14px/600 + 当前书下拉 + 全局搜索 |
| 底部 | 72px 播放条（仅播放） | **44px 状态栏**：播放 + 任务摘要 + LLM/TTS/心跳灯合一 |
| 左侧栏 | 320px，页面内顶部 Segmented | **280px 资源管理器**，行高 28，紧凑书卡 |
| 阅读布局 | 两栏（目录 320 + 正文） | 三栏可选（目录 280 + 阅读 + 检查器 280 默认收起） |
| 视觉语言 | 大圆角卡片（6/10/14px）、深色石墨蓝、`#5E8BFF`/`#34CFE6` | **1px 边框 Panel、2px/4px 直角、无渐变、单一电光青蓝 `#35C8FF`、次强调 `#7CF0D0`** |
| 字体 | 雅黑 UI 主体 + 等宽仅数字/日志 | **全站等宽 UI 栈（JetBrains Mono / Cascadia Mono / Consolas / 微软雅黑兜底）；只有阅读正文用衬线阅读字体** |
| 组件 | Button h32/40、圆角 10、阴影三档 | Button h26/28/32、圆角 2px、面板无阴影、仅浮层/弹窗有阴影 |
| 数据密度 | 信息卡片化（Metric 胶囊） | **KeyValue 行高 24、DataGrid 行高 28、面板内边距 12** |
| 日志 | Segmented + pre | **LogConsole：源 Tab + 刷新 + 回到最新 + 自动滚动开关 + 行号/级别左条** |
| 弹窗 | 大圆角 14px Dialog | 4px 直角 Dialog、标题栏 36 / 内容 16 / 底栏 48 |
| 强制重做 | 单个 Switch | **两个 Switch：强制重标注 / 强制重合成** |

### 2.1 信息架构与层级

| 编号 | 问题 | 证据 / 影响 | 严重度 |
|---|---|---|---|
| IA-1 | 正文上方五条横带纵向堆叠：书头（~70px）→ 播放条 → 批量生成条 → 任务面板（最高 ~220px）→ 页签；一本书打开后内容区只剩约一半高度；1366×768 明显局促 | `:281-314`；任务运行时 `.jobbox` 常驻占据正文上方 | P0 |
| IA-2 | 「批量制作」与「直接听」混在同一条 ctrlbar：格式、强制重做、音色、种子、勾选统计、四个任务按钮与播放条紧邻；「⚡ 批量生成」与「▶ 开始朗读」两个主按钮相邻且同为蓝渐变，主次不分 | `:288-308` | P0 |
| IA-3 | 播放器只存在于 `#panelRead` 上方的 `.playerbar`；切到「章节明细 / 运行日志」后看不到正在念哪章哪条，也没有回到正文的入口 | `:288-295, 315-350` | P1 |
| IA-4 | 章节目录在「阅读」侧栏与「章节明细」页签里各有一套相同的数据与面包屑；「章节明细」实际是带操作按钮的管理表，名称与功能不符；两处标题都叫「章节目录」 | `:316-326, 1070-1163` | P1 |
| IA-5 | 勾选章节的语义是跨板块的全局范围（批量生成 + 单步任务 + 播放范围/跨章续播），但它只出现在章节目录每行的小复选框、明细表格首列、以及 ctrlbar 里一行 12px 灰字；在阅读侧栏勾选时影响朗读范围，在章节管理里勾选时影响批量任务，用户很难建立因果；行复选框 title 只写「加入批量生成范围」 | `:945, 1074, 1110, 1360-1400` | P0 |
| IA-6 | 左侧栏把「已合成语音目录」和「书库」上下叠放；已合成目录展开后 `max-height:260px`，再叠搜索/筛选/上传/路径输入，书库列表只剩一半可视区 | `:236-276, 145` | P1 |
| IA-7 | 当前页签不持久化，刷新后永远回到「阅读」；正在看日志或批量任务时刷新会丢失上下文（书和勾选还在，页签不在） | `S.tab:'read'` `:408`；`init` `:2322-2330` | P1 |
| IA-8 | 服务状态、模型选择、启停按钮、显存、磁盘全挤在 54px 顶栏一行；服务细节（端口、PID、运行时长、错误、最近 14 行日志）只藏在 `title` 原生 tooltip 里，鼠标悬停才可见，触屏无法访问 | `:224-232, 563-579`；`modelctl.status()` 返回字段大量闲置 | P1 |
| IA-9 | 空态 / 首次使用只有一行文字；导入入口是伪装成小标签的 `<label>`，夹在搜索栏和书库计数之间，不像主操作 | `:263, 279` | P2 |

### 2.2 视觉设计

| 编号 | 问题 | 证据 / 影响 | 严重度 |
|---|---|---|---|
| V-1 | 颜色系统散乱：`--purple` 定义未用；大量写死色值（`#9fb0d0`、`#9ec1ff`、`#b8c9ff`、`#b9ccff`、`#c7d5f0`、`#e2e9f8`、`#a9b8d6`、`#ffd5dd`、`#ffb4c0`、`#ffe9a8`、`#7de3f2`、`#22d3ee` 内联…），同一含义（次级文字 / 链接 / 成功）出现多种近似色 | `:9-10, 22, 69, 87, 116, 134, 150-159, 179, 201, 214-215` | P1 |
| V-2 | 低对比 + 过小字号：`--dim #5b6a8a` 用在 10.5–11.5px 的章号、结果路径、占位符、提示上，在 `#05070c` 上辨识吃力；全文件出现 10.5 / 11 / 11.5 / 12 / 12.5 / 13 / 13.5 / 14 / 15 / 16 / 17 / 19 共 12 档字号，缺少字阶纪律 | `:58, 115, 173, 178, 180-181` 等 | P1 |
| V-3 | 胶囊 / 徽章泛滥：统计胶囊、状态徽章、标签、步骤胶囊、进度徽章、下载胶囊、服务胶囊、显存/磁盘胶囊几乎每个信息都是带边框的圆角块；圆角同时存在 3/4/5/6/8/9/10/11/12/14 十种数值（另有 999px、50%）；视觉上「什么都重要 = 什么都不重要」 | `:17-24, 32-47, 67-70, 82-93, 156-159` | P1 |
| V-4 | 图标全靠 emoji / 符号（☰ 📁 📂 🔍 📖 ⚡ 🎧 ⬇ ▶ ⏸ ⏹ ◀ ▸ ▾ 等），不同系统渲染尺寸、颜色、基线不一致；没有 `<svg>`；符号与文字混排，无法统一控制态色 | 全文 | P1 |
| V-5 | 大面积渐变与发光：标题渐变文字、body 径向渐变、primary 蓝→青渐变、播放条渐变底、任务进度条渐变、`.dot.ok/.bad/.wait` 8px 发光阴影、`.playing` 3px inset 阴影——叠加后偏「霓虹控制台」，信息密度低且长时间阅读刺眼 | `:14, 20, 35-37, 40, 42, 72, 95, 211` | P2 |
| V-6 | 阅读排版缺少阅读器质感：正文与 UI 同为系统雅黑 16px；未标注原文最大 46em、标注后条目最大 48em，宽度不统一；情绪标签限宽 74px（内容区约 60px），6 个汉字及以上会被截断显示省略号，且 68 个情绪全部用同一种蓝色、无语气区分；「▶ 从这里读」默认 `opacity:0`，只能靠悬停发现（触屏看不到） | `:206-216` | P1 |
| V-7 | 焦点态缺失：只有输入框有 `:focus` 边框；按钮、页签、书卡、章节行全部依赖浏览器默认或完全没有焦点样式；键盘用户无法感知当前位置 | 全局 CSS 无 `:focus-visible` | P0（无障碍） |
| V-8 | 日志 / 表格视觉层级：表格 10 列全为 13px，无列宽约束与数值右对齐，章号/字数/时长混排；日志全部同一灰蓝色，无级别区分、无行号 | `:103-116, 1091-1094` | P2 |

### 2.3 核心交互与状态

| 编号 | 问题 | 证据 / 影响 | 严重度 |
|---|---|---|---|
| I-1 | 破坏性操作零确认：「重标」「重合成」「标注本章」立即以 `force:true` 覆盖该章情绪稿 / 作废音频；「强制重做」勾选后所有任务都是全量重做；「恢复默认种子」立即生效并作废全部已合成章节 | `:1084-1086, 1246, 1423-1428, 2083-2092`；弹窗 toast 事后才告知「需要重新合成 / 已作废」 | P0 |
| I-2 | 情绪稿编辑弹窗：无未保存修改提示（取消 / Esc 直接丢草稿）；保存后必然作废该章合成，但保存按钮旁没有提示；textarea 无自适应高度、无字数反馈；情绪是自由输入（可输入词表外情绪，后端 `_clean_emotion` **只去标点并截断到 6 字，空值回退默认情绪，不校验词表**，界面不提示）；无焦点管理（打开不聚焦、无焦点陷阱、无 `role=dialog aria-modal`）；只有 Esc 关闭且只针对编辑弹窗 | `:355-372, 1934-1965, 2093-2106`；`jsonrepair.py:148-152` | P1 |
| I-3 | 种子试听弹窗：四组控件（直接设置 / 文本 / 随机 / 指定）平铺在一屏，无分组层级；结果列表不标当前种子、不回显默认种子与已选状态；试听不校验 160 字（后端报错后才显示）；请求期间两个按钮禁用但不显示逐种子进度；无遮罩关闭、无 Esc；关闭再打开会清空上次结果；「恢复默认」无确认 | `:373-401, 2002-2092` | P1 |
| I-4 | 日志源按钮没有选中态，不知道当前看的是哪个源（只能读路径小字）；没有刷新按钮、没有「回到最新」按钮，往下翻看旧行后只能手动滚回顶部才恢复自动刷新；错误仅替换 pre 文本 | `:341-349, 2215-2235` | P1 |
| I-5 | 强制重做与格式勾选：M4B/MP3 都不勾时 `fmts()` 静默回退 M4B，界面不提示；`forceAll` 一个复选框同时影响标注与语音，无法只强制其一（`/auto` 实际支持 `force_script` / `force_tts` 两个布尔）；`只封装` 传 `force` 无意义但照传 | `:1402-1428`；`server.py:850-862` | P2 |
| I-6 | 任务面板：任务若在别的书上运行，只在标题后括注 `book_id`（哈希后缀很长）——不显示书名；当前书按钮被全局禁用但用户不知道原因；任务完成后结果摘要只存在于瞬时 toast；`job.error` 只占一行小字；`params`、`result`、`ch_unit_i/n` 未展示 | `:1880-1908`；`pipeline.py:179-193` | P1 |
| I-7 | 预取输入只有 `onchange`（失焦/回车才触发），没有 ± 步进按钮；旁边 `title` 里的解释很长（原生 tooltip 不换行且延迟出现） | `:292, 1449-1455` | P2 |
| I-8 | 上传文件没有上传中 / 解析中状态（大 EPUB/CHM 解析可能数十秒），界面只静默等待；`fetch` 失败只弹 toast，选中的文件 input 被清空，需要重新选 | `:789-801` | P2 |
| I-9 | Toast 固定在 `bottom:26px` 居中，与底部内容（翻页器、编辑弹窗底栏）可能重叠；单实例、无类型色、无堆叠；错误稍纵即逝 | `:127, 425-426` | P2 |
| I-10 | 章节表格搜索态：`sr.items.map(it => chapterByIndex(it.index)).filter(Boolean)` 直接渲染完整 10 列表格，但没有「搜索结果」与「全部章节」的返回提示差异小；搜索退出入口在两处各写一遍 | `:1116-1126` | P2 |
| I-11 | 已合成目录「继续收听」会把整书勾选范围改为全选并直接开播；用户之前自定义的勾选被清掉（设计意图是整本续听，但无提示） | `:744-755` | P2 |
| I-12 | 已合成目录只在初始化 / 展开 / 手动刷新 / 任务结束时刷新；展开状态不持久化 | `:679-700, 2280` | P2 |

### 2.4 可访问性（A11y）

- 除 `header/main/aside/section` 外没有语义角色：页签是 `div.onclick`（`:311-313`），没有 `role="tablist"/"tab"`、`aria-selected`；模态框是 `div.modal`，没有 `role="dialog"`、`aria-modal`、`aria-labelledby`，没有焦点陷阱与关闭后焦点归还（`:355, 373`）。
- 图标按钮多为 emoji + 文本，尚可读；但纯图标 / 符号按钮（`☰`、`▸/▾`、翻页符号等）无 `aria-label`；删除按钮用文字「删」。
- 状态大量依赖颜色：状态点（绿/青双点）、`.st` 徽章、`.jstep` 状态仅颜色区分，无文字形状冗余；章节目录两个点只有共享 `title` 解释（`:948-949`）。
- 键盘：只有 `Escape` 关编辑弹窗；无 `Enter/Space` 激活书卡、章节行；无快捷键（Ctrl+S 保存等）；下拉 / 弹窗无焦点管理。
- 对比度：`--dim #5b6a8a` 在深底（`#05070c`）上约 3.7:1（低于 WCAG AA 正文 4.5:1），却用于 10.5–11.5px 的说明文字；`--muted #8090b3` 约 6:1 可用。部分 `rgba` 背景上的 10.5px 徽章对比偏低。
- 触摸目标：`.mini` 按钮实际高度约 22–24px；复选框默认 13px，均小于 32–44px 推荐目标。

### 2.5 响应式

- 仅两条断点，且只是把固定宽度缩小：`≤1150px` aside 260、chapterside 250、`.rline .rtext` 15px；`≤860px` chapterside 190、aside 220、`header h1` 14px（`:219-220`）。1024px 宽窗口下：侧栏 260 + 章节目录 250 + 阅读正文只剩约 514px，且顶栏 54px 内的标题、两个服务胶囊（含 `max-width:260px` 下拉）、显存、磁盘都没有 `flex-wrap`，必然挤压 / 溢出；`.ctrlbar` 虽 wrap 但按钮与标签挤成多行；`.playerbar` wrap 后高度不可控，会进一步压缩正文。
- 触屏设备：`.playone` 仅在 hover 出现，触屏永远看不到「从这里读」；原生 `title` 提示触屏不可用；`.mini` 控件偏小；范围选择 / 日志滚动等无触摸优化。

### 2.6 性能与工程结构

| 编号 | 问题 | 说明 / 影响 |
|---|---|---|
| E-1 | 单文件 2333 行 / 119KB 内联 CSS+JS；`onclick` 内联处理器与全局函数耦合；没有分区注释之外的结构约束 | 维护成本高；建议拆 `index.html` + `ui.css` + `ui.js`（需给 `server.py` 增加静态挂载与 `StaticFiles` import） |
| E-2 | 全量 `innerHTML` 重绘：`renderBook()` 每次任务轮询（>3s）、每次勾选切换都重绘章节列表、章节管理表、阅读头部；`renderBooks()` 重绘整个书卡列表；`renderChapters()` / `renderChaptersPanel()` 每次搜索状态变化都重绘两处；勾选切换整页重绘且不保留滚动位置 | 2 万+ 章的大书依赖分页（每页 100）已缓解；重设计应改为「只更新变化区域 / 事件委托 / 保持滚动位置」 |
| E-3 | 客户端与服务端各有一套日志中文化正则（`zhLlamaBody/zhSpeechLine/zhAppLogLine` 约 170 行 vs 后端 `logzh.py`） | 重复维护；重设计保留前端任务日志格式化，引擎日志统一用服务端 `zh:true` 结果，前端引擎翻译仅作 `!r.zh` 兜底 |
| E-4 | 内联样式散落（HTML 44 处 `style=`；JS 模板字符串如 `:1976, 1987, 2032, 2050` 等）与写死色值（`#0a101d`、`#8884`、`#ff8a80`、`#080d18`、`#9fb0d0` 等） | 无法统一换肤 / 调对比度；重设计全部收进 CSS 变量和组件类 |
| E-5 | 死代码 / 未被引用资源：`#libCount` 空节点；`.ghost`、`--purple` 未使用；`GET /api/book/{bid}/progress` 未用；`S.ov.ffmpeg_ok/ffmpeg/min_free_vram_mb/library_total`、`job.ch_unit_i/n/started/ended/params/result` 未展示 | 清理或启用（见 1.6 / 3.5.10 / 3.5.13 / 附录 A） |
| E-6 | 轮询频率 1.2s 持续进行，即便本轮只需心跳；`renderTop()` 每轮都重写显存 / 磁盘的 `innerHTML` 并重复设置文本 | 重设计保留心跳间隔（看门狗依赖），但对命令栏 / 状态栏 / 任务条做签名 diff，仅在变化时更新 DOM |

### 2.7 文案与命名问题

| 现有文案 | 问题 | 新文案（见 3.9） |
|---|---|---|
| 页签「📖 阅读 · 选段朗读」/「章节明细」/「运行日志」 | 「章节明细」名不副实；页签混入 emoji；缺「批量制作」 | 「阅读」「章节管理」「批量制作」「运行日志」（纯文字，等宽 12/13） |
| 「章节目录」同时用于阅读侧栏标题与章节面板顶栏 | 重名 | 阅读侧栏「章节目录」；章节管理顶栏按状态叫「章节目录 / 全部章节 / 搜索结果」 |
| 只标注情绪 / 只合成语音 / 只封装 | 口语化且「只」与前缀按钮含义模糊（只处理已勾选） | 「仅标注情绪」「仅合成语音」「仅封装成品」，副说明「只处理勾选章节」 |
| 重标 / 重合成 | 缩写过短，且不提示破坏性 | 「重新标注」「重新合成」，点击弹确认框；表格中用 24×24 图标按钮 + tooltip（关键动作名称在确认框标题里完整给出） |
| 看/改情绪稿 | 斜杠长且表意含混 | 「编辑情绪稿」 |
| 预取后 N 条 / 已预生成后 N 条 | 术语「预取 / 预生成」混用 | 统一「预生成」：stepper「预生成后 [N] 条」，状态「朗读中 · 已备好 N 条」 |
| 强制重做 | 未说明作用范围 | 拆为「强制重标注」「强制重合成」+ 副说明 |
| 未标注章节提示里的「上方“只标注情绪 / 批量生成有声书”」 | 重设计后按钮在「批量制作」页签，不在上方 | 「点右上角“标注本章”，或到“批量制作”页签执行【仅标注情绪】/【批量生成有声书】，完成后即可按条选择朗读。」 |
| 「绿点=已标注 / 青点=已合成」只在 title | 触屏不可见 | 目录底部常驻图例：`● 已标注 ● 已合成 ☑ 勾选=批量与连播范围` |
| 「音色：Serena · 温暖柔和的女声」 | 占主操作条 | 移到「批量制作 → 朗读设置」与书头 KeyValue |
| Toast「已发出启动标注模型指令」等 | 语气机械 | 「已启动标注模型：{label}」「已停止标注模型」「已启动语音服务」「已停止语音服务」；见 3.9 |
| 任务面板 `book_id` 后缀 | 长哈希不可读 | 优先显示书名，查不到显示「其他书籍 · 短 id」 |
| 日志源「任务日志 / 应用日志 / 标注模型日志 / 语音服务日志」 | 长，Tab 排不下 1366 宽度 | Tab 文案「任务 / 应用 / 标注模型 / 语音服务」，tooltip 全称 |

### 2.8 问题优先级矩阵

| 优先级 | 条目 | 目标 |
|---|---|---|
| P0 | IA-1, IA-2, IA-5, V-7, I-1 | 释放阅读空间；播放 / 制作分离；范围全局可见；焦点可见；危险操作确认 |
| P1 | IA-3, IA-4, IA-6, IA-7, IA-8, V-1, V-2, V-3, V-4, V-6, I-2, I-3, I-4, I-6, E-1, E-4 | 常驻状态栏；命名统一；资源管理器双页签；服务 Popover；设计令牌；图标体系；弹窗体验；日志控制台；任务信息完整；拆文件 |
| P2 | IA-9, V-5, V-8, I-5, I-7, I-8, I-9, I-10, I-11, I-12, E-6（按需）、增强项 | 细节打磨与可选增强 |

---

## 3. 重设计方案（工程工作台版）

### 3.1 设计定位与原则

**风格定位（按上传的风格定义）**：工程控制台、监控工作台、IDE、DAW——面板化、数据密集、等宽数字、状态灯、细边框、直角、低装饰、高信息密度。**不是**：霓虹赛博朋克、发光渐变、玻璃拟态、大圆角卡片、营销落地页、阅读器小清新。

1. **面板即容器**：所有内容装在带标题栏的 `Panel` 里；Panel 之间 1px 分隔线；不靠大圆角卡片堆叠，不使用投影卡片。
2. **等宽为骨**：UI 字体用等宽栈（JetBrains Mono → Cascadia Mono → Consolas → SFMono → 微软雅黑 UI → monospace）；所有数字 `font-variant-numeric: tabular-nums`；只有阅读正文用阅读字体 `--font-reading`。
3. **状态灯 + 文本 + 形状**：状态 = 8px LED + 文字 + 形状（实心 / 环形 / 空心 / 叉）；颜色只是辅助，永不只靠颜色传达状态。
4. **密度优先**：表格 / 列表行高 28（文本条目行可自适应），控件高 26–32；间距只用 4 / 8 / 12 / 16 / 24 网格；面板内边距 12；1366×768 下阅读工作区 ≥ 560px（预算见 3.7）。
5. **装饰克制**：无渐变按钮 / 无发光标题 / 无玻璃模糊 / 无径向背景；仅状态灯允许 2px 光晕；背景可叠极淡 16px 点阵 `--grid-dot`（可选）。
6. **强调色单一**：主强调只用一个电光青蓝 `--accent #35C8FF`（选中 / 主操作 / 焦点）；`--accent-2 #7CF0D0` 只用于播放进度与「已合成」次强调；语义色 `--ok / --warn / --err / --seed / --info` 只用于状态与危险操作。
7. **阅读体验**：阅读正文 18px / 1.9 行高、最大宽 44em 居中、两端对齐；阅读纸面底色 `--bg-inset`，可选纸面模式 `#F5F1E8` 仅影响阅读面板，不影响工作台外壳。
8. **听书归状态栏，制作归批量制作**：全局播放与任务状态永远在 44px 状态栏；任务参数与完整控制台只在「批量制作」页签；跨页签可用任务条 JobBar 看进度 / 暂停 / 停止。
9. **可访问与可缩放**：所有交互可 Tab 聚焦、`:focus-visible` 焦点环（`0 0 0 1px var(--bg-app), 0 0 0 3px var(--accent)`）、IconButton 必有 `aria-label`；Dialog 有 `role="dialog" aria-modal="true"`、焦点陷阱、Esc、焦点归还；`prefers-reduced-motion` 关闭动效。
10. **零后端改动优先**：全部功能只用现有接口；新增存储键与文件拆分须确认（0.4）。

### 3.2 新信息架构与布局骨架

**四大区域 + 右侧可选检查器 + 四层浮层**

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 命令栏 CommandBar 40px                                                                                │
│ [☰] [◈ 小说朗读] [书库 / 当前书名 ▾]   [🔍 搜索书库…            ]   [显存 3.1/8G] [磁盘 I 85G C 21G] [● LLM 有␣就绪] [● TTS Q8_0 未启动] │
├──────────────────────┬───────────────────────────────────────────────────────────────┬───────────────┤
│ 资源管理器 Explorer  │ 主工作区 Workspace                                            │ 检查器（可选）│
│ 280px                │ ┌ 书头信息条 BookHeader ≤72px ──────────────────────────────┐ │ 280px 默认收起│
│ ┌ 书库(N)│已合成(M) ┐│ │ 书名 [TXT] path… [复制]           [M4B 12.3M][MP3 3.1M] [批量制作] │ │ 当前章 / 当前条 │
│ │ 搜索… ×  [搜索]  ││ │ 章节 3423 · 字数 1.2 亿 · 情绪稿 10/3423 ▓░ · 语音 3/3423 ▓░ · … │ │ 情绪 / 合成状态 │
│ │ [分类▾][排序▾]   ││ ├ TabStrip 32: [阅读] [章节管理] [批量制作] [运行日志]   范围：全部 3423 章 │ │ 预生成 / 缓存   │
│ │ 书卡列表（紧凑） ││ ├ JobBar 32（有任务时）: ● 一键朗读 · 书名 · 12/3423 ▓▓░ 42% [⏸][⏹] 详情 │ │ 断点            │
│ │ …                ││ ├ 内容区（按页签）                                            │ │               │
│ │ [‹ 1/57 ›]       ││ │   阅读     = 目录树 280 Panel │ 阅读 Panel flex │ (检查器)      │ │               │
│ │ [+ 导入书籍]     ││ │   章节管理 = 分类网格 / DataGrid 10 列                       │ │               │
│ └──────────────────┘│ │   批量制作 = 参数 Panel 400 │ 任务控制台 Panel               │ │               │
│                     │ │   运行日志 = 日志控制台 Panel                                │ │               │
├──────────────────────┴───────────────────────────────────────────────────────────────┴───────────────┤
│ 状态栏 StatusBar 44px: [▶/⏸32][⏹28] │ 第1072章《…》 12/31 ▓▓░ 朗读中 · 已备好 3 条 │ [定位] │ 预生成 [− 3 +] │ 任务 42% │ ●LLM ●TTS ●心跳 │
└──────────────────────────────────────────────────────────────────────────────────────────────────────┘
浮层（z-index 递增）：Popover 40 → 资源管理器抽屉 50 → Dialog 60 → Toast 栈 70
```

**区域职责**

| 区域 | 高度 / 宽度 | 职责 | 数据来源 |
|---|---|---|---|
| 命令栏 CommandBar | 高 40px，`position:relative`，z `sticky(10)` | 侧栏开关、Logo + 品牌、当前书下拉、全局书库搜索、显存 Meter、磁盘 Meter、LLM / TTS 状态灯入口 | `S.ov`、`S.lib`、`S.book` |
| 资源管理器 Explorer | 宽 280px；`≤1100px` 变抽屉（z 50） | 两个页签「书库 / 已合成」；搜索 / 筛选 / 紧凑书卡 / 分页 / 导入按钮；已合成目录 | `S.lib`、`S.synth`、`ov.library_total` |
| 主工作区 Workspace | flex:1，`min-width:0` | BookHeader → TabStrip → JobBar（条件）→ 当前页签 Panel | `S.book`、`S.ov.job`、`S.tab` |
| 检查器 Inspector | 宽 280px，默认收起，仅阅读页可用 | 只读展示当前条目、情绪、合成状态、预生成窗口、内存缓存、落盘预热、断点 | `P`、`S.readChapter`、`S.book`（无新接口） |
| 状态栏 StatusBar | 高 44px，整宽，z `statusbar(30)` | 播放 / 停止、当前条目 + 状态、定位、预生成 stepper、任务摘要、LLM/TTS/心跳三灯 | `P`、`S.ov`、`S.book.progress`、`S.lastOvAt` |
| 任务条 JobBar | 高 32px，z `jobbar(20)`，位于 TabStrip 下（`tab !== 'batch'` 且任务存在时显示） | 任务类型、书名、章节 / 进度条 / 百分比、暂停 / 停止、详情 | `S.ov.job` |
| 浮层 | Popover z 40 / Drawer z 50 / Modal z 60 / Toast z 70 | 服务详情、窄屏资源管理器、四个 Dialog、Toast 栈 | — |

**旧 → 新 导航映射**

| 旧位置 | 新位置 |
|---|---|
| 顶栏 `☰ 书架` / 品牌 / 模型下拉 / 启停按钮 / 显存 / 磁盘 | 命令栏：`[☰]` IconButton、小 Logo + 「小说朗读」、当前书下拉、全局搜索、显存 / 磁盘 Meter、`● LLM` / `● TTS` 状态入口 → 服务 Popover（保留全部字段与操作） |
| 顶栏两服务的 `title` 原生提示 | 服务 Popover 的 KeyValue（运行模型、模式、端口、PID、运行时长、引擎）+ 错误块 + 最近 6 行日志 |
| 左侧栏上方「已合成语音」+ 下方「书库」 | 资源管理器顶部 TabStrip：`书库 (N)` / `已合成 (M)`；互斥显示，各自占满高度滚动 |
| 书库内搜索 / 分类 / 排序 / 分页 / 书卡 | 资源管理器「书库」页签（搜索与命令栏全局搜索绑定同一 `S.lib.q`，双向同步） |
| 书库里的上传标签 + 本地路径行 | 资源管理器底部「+ 导入书籍」+ 空态按钮 → 导入书籍 Dialog（上传文件 / 本地路径两页） |
| 书头下方播放条 | 底部状态栏 StatusBar（全页签常驻，含播放、定位、预生成、任务摘要、三灯） |
| 批量生成条 `.ctrlbar` | 「批量制作」页签 → 左「制作参数」Panel（处理范围 / 格式 / 两个强制 Switch / 朗读设置 / 4 个任务按钮） |
| 任务面板 `#jobBox` | 「批量制作」页签右「任务控制台」Panel（完整）+ 全局 JobBar 32px（跨页签摘要）+ 状态栏任务摘要 |
| 页签：阅读 / 章节明细 / 运行日志 | TabStrip 32px：阅读 / 章节管理 / 批量制作 / 运行日志；矩形标签顶部 2px accent 线；右端范围胶囊 |
| 书头下载 + 已合成目录下载 | 两处保留，统一 `DownloadChip` 组件 |
| 种子按钮 `#seedBadge`（ctrlbar 内） | 「批量制作 → 朗读设置」种子行 + Dialog 入口（书头不展示） |
| 书头 `#voiceInfo` | 书头 KeyValue「音色」+ 批量制作朗读设置（只读，无切换） |
| 运行日志页按钮条 + 路径 + pre | 运行日志 Panel：标题栏（标题 + 源 Tab + 刷新 + 回到最新 + 自动滚动开关）+ 路径行 + LogConsole |

### 3.3 视觉系统（设计令牌与装饰规则）

> 全部颜色 / 字体 / 圆角 / 阴影 / 动效只允许引用下表令牌；组件 CSS 与 JS 模板里**不得出现十六进制字面量或 rgba 字面量**。`:root` 集中定义，未来换主题只替换变量。

#### 3.3.1 色彩令牌

| 令牌 | 值 | 用途 |
|---|---|---|
| `--bg-void` | `#080B0E` | 最底背景（HTML 底、抽屉 / 弹窗遮罩下） |
| `--bg-app` | `#0B0F13` | 应用底（主工作区背景、焦点环内圈） |
| `--bg-panel` | `#0F1419` | Panel 底（资源管理器、书头、内容区、控制台） |
| `--bg-panel-2` | `#121920` | 面板标题栏 / 表头 / 命令栏 / 状态栏 |
| `--bg-raised` | `#172029` | 输入框悬停行、浮层、按钮 secondary、hover 行、卡片 hover |
| `--bg-inset` | `#0A0E12` | 日志 / 代码 / 阅读正文纸面（深色默认） |
| `--bg-overlay` | `rgba(4,7,10,.78)` | Dialog / 抽屉遮罩 |
| `--line-faint` | `#151D24` | 面板内分隔线、表格行线 |
| `--line` | `#1E2A33` | Panel 边框、表格边线、输入框边框 |
| `--line-strong` | `#2C3D49` | 悬停 / 选中边框、dashed hover、次要描边 |
| `--grid-dot` | `rgba(90,200,255,.06)` | 背景点阵（可选，16px 间距 1px 点） |
| `--text-hi` | `#DCE6EE` | 主文字（标题、关键数值、正文 UI） |
| `--text` | `#AEBCC8` | 正文 / 表格 / 默认 UI 文字 |
| `--text-dim` | `#72828F` | 次级 / 表头 / 标签（≥12px 或非关键信息） |
| `--text-mute` | `#4E5C68` | 占位符 / 禁用文字 |
| `--accent` | `#35C8FF` | 主强调 / 选中 / 主按钮 / 活动标签顶线 / 焦点环 |
| `--accent-2` | `#7CF0D0` | 次强调 / 播放进度 / 已合成 / 下载成品 |
| `--accent-soft` | `rgba(53,200,255,.12)` | 选中行底、激活控件底、`::selection` |`n| `--accent-hover` | `#5AD4FF` | 主按钮 / 主强调 hover（单一派生色，仍属强调色） |`n| `--on-accent` | `#08131A` | 主按钮实心 `--accent` 上的深色文字 / 图标（固定对比色） |
| `--ok` | `#3DDC97` | 就绪 / 成功 / 已标注 / 完成 |
| `--warn` | `#FFB547` | 运行中 / 警告 / 待处理 / 待拼接 |
| `--err` | `#FF5C6C` | 错误 / 危险 / 删除 / 失败 |
| `--seed` | `#B79CFF` | 种子 / 自选（仅种子相关与柔系情绪族） |
| `--info` | `#6FA8FF` | 信息 / 悲系情绪族 / 听到断点 |
| `--focus` | `0 0 0 1px var(--bg-app), 0 0 0 3px var(--accent)` | 全局 `:focus-visible` 焦点环（box-shadow） |

**状态 soft 底（统一 12%）**：`--accent-soft rgba(53,200,255,.12)`、`--ok-soft rgba(61,220,151,.12)`、`--warn-soft rgba(255,181,71,.12)`、`--err-soft rgba(255,92,108,.12)`、`--seed-soft rgba(183,156,255,.12)`、`--info-soft rgba(111,168,255,.12)`、`--accent-2-soft rgba(124,240,208,.12)`（即 4.5 提到的 audio-soft，用于正在播放行底）。

**使用约束**

- 主强调只有 `--accent` 一个；`--accent-2` 只给播放进度与「已合成 / 下载」；其余语义色只用于状态、警告与危险操作，不拿来做装饰、渐变或普通按钮底色（主按钮只用 `--accent` 实心 + 深色字）。
- 状态色必须配文字；LED 允许 `box-shadow: 0 0 0 2px <soft>` 的 2px 光晕（或 `0 0 4px currentColor`），不得大面积发光。
- 纸面模式变量（仅 `.nr-reader--paper` 作用域，不改工作台外壳）：`--reader-bg:#F5F1E8`、`--reader-text:#2B2620`、`--reader-dim:#6F6455`、`--reader-line:#D8CEBC`、`--reader-hover:rgba(43,38,32,.05)`、`--reader-pick-bg:rgba(53,200,255,.16)`、`--reader-play-bg:rgba(53,200,255,.14)`、`--reader-note-bg:#FFF3D6`、`--reader-note-text:#6B4A00`、`--reader-note-bar:#C98A00`；纸面情绪 Badge 加深墨色 `--ok-ink:#1E7A52`、`--warn-ink:#8A5A00`、`--err-ink:#B42335`、`--info-ink:#2F5DB3`、`--seed-ink:#5B45A8`。
- 对比度自检：`--text` 在 `--bg-panel` 上 ≥ 7:1；`--text-dim` 在 `--bg-panel` 上约 4.7:1，仅用于 12px 及以上或非关键标签（11px 仅用于大写英文标签 / 编号，且不允许单独承载关键信息）。

#### 3.3.2 字体与字阶

| 令牌 | 值 |
|---|---|
| `--font-ui` | `"JetBrains Mono","Cascadia Mono","Consolas","SFMono-Regular","Microsoft YaHei UI",monospace` |
| `--font-reading` | `"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",var(--font-ui)` |
| `--font-num` | `var(--font-ui)` + `font-variant-numeric: tabular-nums`（所有数字、章号、字数、时长、种子、百分比、进度） |

| 字阶 | 字号 / 行高 / 字重 | 用途 |
|---|---|---|
| `title` | 18 / 1.3 / 600 | 面板大标题、书名（BookHeader `h2`）、Dialog 大标题 |
| `h2` | 15 / 1.35 / 600 | 面板标题栏文字（如「制作参数」「任务控制台」可不用大写）、Dialog 分区 |
| `h3` | 13 / 1.4 / 600 | 分区标题、步骤名、小节标题 |
| `body` | 13 / 1.5 / 400 | 默认 UI 文字、表格、按钮（按钮用 `small` 12px） |
| `small` | 12 / 1.45 / 400 | 表格、按钮、徽章（徽章 11px） |
| `micro` | 11 / 1.35 / 500 | 最小字号：大写英文标签、KeyValue 标签、编号、`letter-spacing:.08em`；不再更小 |
| `reading` | 18 / 1.9 / 400，最大宽 44em，`text-align:justify` | 阅读正文（未标注原文与标注条目共用），窄屏 ≤1100 降 17 |
| `code` | 12 / 1.65 / 400 | 日志 / 路径 / 代码 / textarea |

- 面板标题栏文字用 `micro` 或 `h3` + `letter-spacing:.08em`，可选英文大写副标（如 `LIBRARY` `EXPLORER` `TASK CONSOLE`）作为装饰性微标签，不替代中文标题。
- 阅读字体栈在 Windows 上按 宋体 / 系统衬线回退；纸面 / 深色共用同一阅读字体。

#### 3.3.3 间距 / 圆角 / 边框 / 阴影 / 动效 / 层级

| 类别 | 规则 |
|---|---|
| 间距 | `--sp-1..--sp-5` = 4 / 8 / 12 / 16 / 24 px（只用这五档；图标与文字的 2px 微调、边框 1px 除外）。面板内容区 padding 12；面板之间 1px 分隔线（不叠间距）；工具栏内元素 gap 4；表单区块间距 8–12 |
| 圆角 | `--r-xs:2px`（按钮、输入、徽章、行选中、Tag、复选框外框）；`--r-sm:4px`（Panel、Popover、Dialog、Toast、抽屉、分类卡）；`--r-full:999px`（仅 LED / 胶囊 / 状态灯）；**不允许 6/8/10/14 等其它圆角**；LED 用 `50%` |
| 边框 | 面板 `1px solid var(--line)`；面板内分隔 / 表格行线 `1px solid var(--line-faint)`；悬停 / 选中边框 `1px solid var(--line-strong)`；选中行同时叠左侧 `2px solid var(--accent)` 条；输入框 `1px solid var(--line)`，聚焦 `1px solid var(--accent)` + `--focus` |
| 阴影 | 仅浮层 / 弹窗：`--shadow-pop: 0 12px 32px rgba(0,0,0,.55)`；Panel 无阴影、无投影卡片；LED 光晕除外（2px） |
| 动效 | `--dur-fast:120ms`（hover / 按钮 / 聚焦）、`--dur-base:180ms`（展开、Tab 切换、Toast 进入、Dialog 淡入）；只允许 hover、展开、LED 脉冲、Toast 进入四类动画；`@media (prefers-reduced-motion: reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}` |
| 层级 z | `--z-sticky:10`（命令栏 / 表头 / 粘性行）、`--z-jobbar:20`、`--z-statusbar:30`、`--z-popover:40`、`--z-drawer:50`、`--z-modal:60`、`--z-toast:70` |

#### 3.3.4 背景与装饰

- 应用底：`--bg-app` 纯色；可选叠 16px 间距的 1px 点阵（`background-image: radial-gradient(var(--grid-dot) 1px, transparent 1px); background-size:16px 16px`）——**这是唯一允许的 radial-gradient 用法**；不叠大面积径向渐变、不叠网格 + 渐变混合。
- 面板标题栏：`--bg-panel-2` + 底部 `1px solid var(--line)`；活动 Panel 可在左侧带 `2px solid var(--accent)` 竖条（如当前获得焦点的面板、活动日志源）；标题栏高 32px（Dialog 标题栏 36px），可放折叠 `chevron`。
- 阅读纸面：默认 `--bg-inset`；可选纸面模式切 `#F5F1E8`（只改阅读面板正文区，不改命令栏 / 资源管理器 / 状态栏 / 其它面板）。
- 日志 / 代码 / textarea / 阅读正文：`--bg-inset`；日志行级左条 2px（错误 `--err`，警告 `--warn`）。
- 不使用：渐变按钮、渐变标题、发光文字、玻璃模糊、圆角卡片背景图、大面积 glow、阴影面板。
- 可选的极淡点阵只放在 `--bg-app` 主工作区底（或整个 app 背景），Panel 自身用不透明 `--bg-panel` 覆盖，避免干扰阅读。

#### 3.3.5 图标与情绪色系

**图标**：全站内联 SVG（viewBox `0 0 24 24`，`fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"`），统一 `aria-hidden="true"`；UI 尺寸 14px（按钮 / 行内）、16px（空态 / 标题）、20–32px（EmptyState / 空态插画）。所有 IconButton 必须有 `aria-label` + 自绘 Tooltip；关键操作不只用图标（表格行操作允许纯图标 + tooltip，因同一行有三个可辨图标；触屏用 24 热区）。

`ICONS` 字典：`menu, book, library, folder, folder-open, search, x, upload, download, play, pause, stop, skip-prev, skip-next, refresh, sliders, cpu, hard-drive, waveform, file-text, edit, trash, plus, check, chevron-right, chevron-down, chevron-left, alert-triangle, alert-circle, info, copy, list, terminal, clock, volume-2, locate, panel-right, zap, headphones, package, rotate-ccw, arrow-up, sun, moon, external-link`。

替换对照：`☰→menu`、`📁/📂→folder / folder-open`、`🔍→search`、`📖→book`、`⚡→zap`、`🎧→headphones`、`⬇→download`、`▶→play`、`⏸→pause`、`⏹→stop`、`◀/▶（翻页）→chevron-left/right`、`▸/▾→chevron-right/down`、`›→chevron-right`、`×→x`、`删→trash`。

**情绪 Badge**（六族色，68 词全量，不截断）：高 18px、圆角 2px、字号 11px、12% 同色底 + 同色文字；未知 / 自定义情绪用 `--text` 字 + 虚线 1px `--line-strong` 底透明；过长自定义情绪允许换行，不显示省略号（行高自适应）；title 仍写完整词。

| 族 | 颜色令牌 | 情绪词（全量） |
|---|---|---|
| 1 中性 / 收（13） | `--text` 字 + `--bg-raised` 底，1px `--line` | 平静、压抑、冷淡、倔强、无奈、沉吟、沙哑、克制、隐忍、麻木、冷漠、决绝、不甘 |
| 2 柔 / 亲（17） | `--seed` / `--seed-soft` | 温柔、慵懒、宠溺、怜爱、深情、耳语、暧昧、魅惑、娇媚、娇羞、痴迷、迷离、动情、渴望、顺从、迎合、气声 |
| 3 喜 / 俏（7） | `--ok` / `--ok-soft` | 高兴、笑声、得意、调侃、挑逗、撩拨、轻佻 |
| 4 悲 / 弱（10） | `--info` / `--info-soft` | 低沉、悲伤、哭泣、委屈、哀求、哽咽、叹息、难堪、屈辱、绝望 |
| 5 怒 / 厉（13） | `--err` / `--err-soft` | 愤怒、激动、嘲弄、命令、占有欲、霸道、羞恼、嗔怒、冷笑、嘲讽、羞辱、抗拒、挣扎 |
| 6 紧 / 慌（8） | `--warn` / `--warn-soft` | 急促、惊讶、恐惧、焦急、不安、难耐、喘息、惊恐 |
| 未知 | 虚线框 `--line-strong` + `--text` | 词表外自定义情绪 |

#### 3.3.6 状态语法（LED）

**LED 8px 圆 + 2px 光晕（`box-shadow:0 0 0 2px <soft>`）+ 形状 + 文本**；LED 本身 `aria-hidden="true"`，外层容器 `role="status"` 或 `aria-label="状态：就绪"`；文本永远同时出现。

| 状态 | 形状 | 颜色 / 动效 | 文本示例 | 用在哪里 |
|---|---|---|---|---|
| 就绪 / 成功 / 完成 / 已标注 / 已合成 | 实心 ● | `--ok`（已合成可用 `--accent-2`） | 就绪、已完成、已标注、已合成 | 服务、任务、表格、书卡 Badge |
| 运行中 / 处理中（任务） | 实心 ● | `--warn`，脉冲 1.2s（opacity .55↔1） | 运行中、已暂停、待拼接 | 任务控制台、JobBar、状态栏任务摘要 |
| 加载中（服务启动 / 模型加载） | 环形 ○（border 2px currentColor + 透明缺口） | `--warn`，旋转 0.9s linear infinite | 加载中 | 服务 Popover、命令栏服务灯、按钮 loading |
| 未启动 / 未合成 / 未标注 / 空闲 | 空心 ○（1.5px 边框） | `--text-mute` | 未启动、未合成、未标注、空闲 | 服务、表格、状态栏 |
| 错误 / 失败 | 叉 ✕（两条 1.5px 斜线 SVG 或 CSS 伪元素） | `--err`，不闪 | 出错、失败、音高越界 | 服务 Popover 错误块、任务错误、Toast、表格 |
| 播放中 | 实心 ● | `--accent-2`，可轻微脉冲 | 朗读中 | 状态栏、阅读行 `.is-playing` 左条 |
| 自选种子 | 实心 ● | `--seed` | 自选 | 种子 Badge / 面板 |

*实现：`.nr-led` 基础类 + `.nr-led--ok/--run/--load/--off/--err/--play/--seed`；尺寸可 6px（Badge 内嵌）/ 8px（标准）/ 10px（状态栏）。*

### 3.4 组件规范

> 所有组件类以 `nr-` 前缀 + BEM（`.nr-panel__title`、`.nr-jobbar--running`）；状态类只使用语义名：`.is-active`、`.is-playing`、`.is-picked`、`.is-running`、`.is-done`、`.is-error`、`.is-loading`、`.is-disabled`、`.is-selected`、`.is-collapsed`、`.is-paper`。保留关键语义 id（`#btnPlay` `#playInfo` `#playStatus` `#logText` 等）或集中 `data-ref` 映射，便于平滑迁移。

| 组件 | 规格 | 状态 / 变体 | 用在哪里 |
|---|---|---|---|
| `Panel` | 1px `--line` 边框、4px 圆角、底 `--bg-panel`；标题栏高 32px：`--bg-panel-2` + 底 1px `--line` + 左侧 2px `--accent` 活动条 + 标题 h3/micro + 右侧可选操作 / 折叠 `chevron`；内容区 padding 12；面板之间 1px 分隔线；无阴影 | 活动 / 非活动 / 可折叠（aria-expanded）/ 内嵌无边框变体（Panel 内分区只用 1px `--line-faint` 分隔） | 资源管理器、书头、目录树、阅读、检查器、章节管理、参数、任务控制台、运行日志、弹窗分组 |
| `Toolbar` | 高 32px，左右 padding 8，按钮组 gap 4，分组间 1px 竖线 `--line`；不换行（窄屏放入 overflow-x auto 或换行） | — | 全部工具条（TabStrip 除外） |
| `CommandButton` | 高 26（sm）/ 28（md）/ 32（lg）；圆角 2px；等宽 12px/500；左图标 14 + 文字 gap 4；padding 0 8（icon-only 用 IconButton）；**primary**：`--accent` 实心、字色 `--on-accent`、hover 底 `--accent-hover`；**secondary**：`--bg-raised` 底 + 1px `--line-strong` 边 + `--text` 字；**ghost**：透明底 hover `--accent-soft` + `--text` 字；**danger**：`--err-soft` 底 + `--err` 字 + 40% `--err` 边；hover 切换 120ms | default / hover / active / focus-visible / disabled（`--text-mute`、opacity .55、cursor not-allowed）/ loading（12px 环形 spinner + 文案保持） | 全部按钮；底部状态栏主播放 32、批量主按钮 32、行操作 26/24 |
| `IconButton` | 24×24（sm）/ 28×28（md）；圆角 2px；图标 14；`aria-label` 必填；有 Tooltip；不带文字的图标按钮仅限工具条、行尾、弹窗关闭 | 同上 + ghost/danger | 命令栏菜单、复制、刷新、行操作、Dialog 关闭、状态栏定位、静音等 |
| `Input` / `Select` / `Textarea` | 高 28px；圆角 2px；`--bg-inset` 底；1px `--line`；padding 0 8；字号 12；占位符 `--text-mute`；聚焦 `border-color:var(--accent)` + `box-shadow:var(--focus)`；invalid `border-color:var(--err)`；textarea 允许 `resize:vertical`、编辑稿里 auto-grow；Select 右侧自绘 `chevron-down`（保留原生 `<select>` 可访问性） | default / hover / focus / invalid / disabled / readonly | 搜索、分类、排序、路径、种子、设置、模型选择、日志自动滚动开关 |
| `Checkbox` / `Switch` | Checkbox：原生 input，`accent-color:var(--accent)`，外裹 24×24 可点击热区（可见框 13×13 或自绘 12×12 方框 2px 圆角）；indeterminate 支持。Switch：28×16px 方角开关（圆角 2px，轨道 `--line`，开时 `--accent`，滑块 12×12 圆角 1px，120ms 位移），必须配可见文字或 `aria-label` | checked / unchecked / indeterminate / focus-visible / disabled | 章节范围、格式、选段、强制重标注 / 强制重合成、日志自动滚动 |
| `Segmented` | 内联按钮组：高 26px；容器 1px `--line` 边走 2px 圆角 `--bg-inset`；每项 padding 0 8、12px；选中项 `--accent-soft` 底 + `--accent` 字 + 底部 2px `--accent` 线（按钮组本身矩形）；`role="group"` 内 `aria-pressed` | default / active / disabled | 种子试听方式（随机 / 指定）、导入方式（上传 / 本地路径） |
| `TabStrip` | 高 32px；标签为矩形块（圆角 0）；选中：`--bg-panel` 底 + 顶部 2px `--accent` 线 + `--text-hi` 字；未选中：透明底 + `--text-dim` 字，hover `--bg-raised`；12px 等宽；`role="tablist"`，标签 `role="tab" aria-selected tabindex` | default / hover / active / focus-visible / disabled | 主区四页签；资源管理器两页签（紧凑 28 高）；日志源 Tab（小号 26 高） |
| `StatusBar` | 高 44px，`--bg-panel-2` 底 + 顶部 1px `--line`；分段之间 1px 竖线；内置 LED + 文本、等宽数字；z 30 | 每段可点击或只读；窄屏两行 | 全站底部 |
| `LED` | 见 3.3.6；尺寸 6 / 8 / 10px；2px 光晕；必须配文本；`aria-hidden` | ok / run / load / off / err / play / seed | 命令栏、状态栏、任务条、任务控制台、表格状态、Badge 内嵌 |
| `DataGrid` | 表头 28px sticky `--bg-panel-2`（顶部 0，底 1px `--line`）；行高 28px；1px 行线 `--line-faint`；单元格 padding 0 8；文本 12px；数值列右对齐 + `--font-num`；悬停行 `--accent-soft`；当前任务行左 2px `--warn` 条 + 8% `--warn` 底 + 微 spinner；操作列 IconButton 24×24；表格外层 `overflow-x:auto`（≤1100） | default / hover / selected / running / empty | 章节管理（10 列）、编辑稿（变体行高 32）、搜索结果（复用） |
| `KeyValue` | 标签 11px `--text-dim` + 可选 `letter-spacing:.08em`（英文大写）；值 13px `--text-hi` 等宽数字；行高 24px；横向排列时 `标签 值` gap 4，项间 1px 竖线或 12px 间距；纵向表单用两列 grid（label 88px + value flex） | 单行 / 两列网格 | 书头统计、服务 Popover、参数摘要、结果摘要、检查器、种子当前值 |
| `Meter` | 高 6px 条（轨道 `--line` / 底 `--bg-inset`，填充 `--accent`）+ 文本值；正常 `--accent`，低于阈值 `--warn`，不可用 `--text-mute`；`role="meter"`/`progressbar` + `aria-valuenow/min/max` + `aria-label`；命令栏缩写版：`显存 3.1/8G` | normal / warn / disabled | 命令栏显存、磁盘（磁盘仅文本 + 低空间 `--warn`） |
| `Progress` | 高 4px（行内迷你 / 状态栏）/ 6px（任务控制台）；轨道 `--line`；填充 `--accent`（任务）、`--accent-2`（播放 / 书头语音 / 已合成）、`--ok`（完成）；无渐变；`role="progressbar" aria-valuenow` | 0–100 | 书头情绪 / 语音迷你进度、任务控制台、JobBar、状态栏播放进度 |
| `LogConsole` | 底 `--bg-inset`；等宽 12px/1.65；`white-space:pre-wrap; word-break:break-word`；可选行号 32px 宽 `--text-mute` 右对齐（用 CSS counter + `::before`，不进入文本内容）；级别左条 2px：错误 `--err` / 警告 `--warn`；行文字默认 `--text`，错误行 `--text-hi`；内容不变不重写 DOM（比较 `textContent` 或缓存文本）；顶部工具条（源 Tab、刷新、回到最新、自动滚动开关）由运行日志 Panel 提供 | default / loading / empty / error / auto-scroll off | 运行日志页、任务控制台日志区（180px 高） |
| `Popover` | 1px `--line-strong` 边框、4px 圆角、`--bg-panel` 底、`--shadow-pop`；锚点下方 6px（右对齐或左对齐自动），窄屏（<900）改为底部抽屉样式面板（宽 100%，底部圆角 0）；点击外部 / Esc / 再点锚点关闭；同一时间只开一个；焦点不强制陷阱但 Esc 关闭后焦点回锚点 | open / closed | 服务 Popover、当前书下拉（列表）、可选日期/筛选（无） |
| `Dialog` | 遮罩 `--bg-overlay`；盒体 4px 圆角、`--bg-panel` 底、1px `--line-strong` 边框、`--shadow-pop`；标题栏 36px（`--bg-panel-2` + 底 1px `--line` + 标题 h3/title + 右侧关闭 IconButton 24）；内容 padding 16；底栏 48px（顶部 1px `--line-faint`，按钮右对齐 gap 8）；`role="dialog" aria-modal="true" aria-labelledby`；打开聚焦首个输入或主按钮（危险确认聚焦取消）；Tab 焦点陷阱；Esc 关闭（脏数据走确认）；**点遮罩不关闭**（防误丢稿） | open / closing / busy | 编辑情绪稿、种子试听、导入书籍、确认弹窗 |
| `ConfirmDialog` | `Dialog` 变体，宽 420px、高度自适应：标题 + 后果说明（可多行 13px，`--text`）+ 底栏 `[取消]`（secondary）`[确认]`（primary 或 danger）；Promise 化 `confirmDlg({title, body, okText, cancelText='取消', danger=true})`；Esc=取消；Enter 触发当前聚焦按钮（危险操作默认聚焦「取消」） | 普通确认 / 危险确认 | 重标 / 重合成 / 强制任务 / 恢复默认种子 / 改种子作废旧音频 / 放弃未保存修改 / 上传中关闭 |
| `Toast` | 固定在右上（命令栏下方 8px、右 8px）；单条宽 ≤360px、1px `--line-strong` 边框 + 4px 圆角 + `--bg-raised` 底 + `--shadow-pop` + 左侧 2px 语义色条；图标 14 + 文案 12px + 关闭 IconButton 20；栈最多 3 条，新条顶部插入、超出移除最旧；成功 / 信息 3200ms、警告 4000ms、错误 6000ms，悬停暂停计时；`role="status"`（错误 `role="alert"`） | success(ok) / info(accent) / warning(warn) / error(err) | 全站反馈；关键错误同时在页面内保留 |
| `EmptyState` | 居中：线性 SVG 图标 32px `--text-dim`、标题 14px/600、说明 12px `--text-dim`、可选动作按钮（secondary sm）；最大宽 320px，文字居中；高度自适应 | 空书库 / 无合成 / 无章节 / 无搜索结果 / 无日志 / 无任务 | 主区空态、资源管理器空态、列表空态、任务控制台空态 |
| `Skeleton` | `--bg-raised` 条（圆角 2px），1.2s 闪烁（opacity / 背景交替）；只在加载超过 300ms 后显示（`setTimeout` 门控）防闪烁；尺寸贴合实际内容（书行 3 条、阅读 4 条段落、表格 5 行） | loading | 书库首次加载、阅读章节、搜索结果、书详情切换 |
| `Tooltip` | 自绘：`data-tip` + 全局单例；1px `--line-strong` 边框 + 2px 圆角 + `--bg-raised` 底 + 12px 字；延迟 300ms 显示，`focus` 也显示，`Esc` 隐藏；多行支持 `\n`；关键信息不得只放 Tooltip（如表单错误、状态文本必须可见） | — | IconButton、缩写、术语解释 |
| `Pager` | 高 28px；`‹ 上一页`（IconButton 24 + 文字 sm）· `第 x/y 页 · 共 n 条` 等宽 11/12 `--text-dim` · `下一页 ›`；按钮为 ghost sm，禁用 disabled | — | 书库、目录树、章节管理 |
| `Kbd` | 11px 等宽 + 1px 底边 `--line-strong` + 2px 圆角 + padding 0 4；用于快捷键说明 | — | 编辑稿 Ctrl+S、帮助提示 |
| `DownloadChip` | `a.nr-dl`：高 24px，1px `--line-strong` 边框，2px 圆角，`--bg-raised` 底；icon download 14 `--accent-2` + 文本 `M4B · 12.3 MB` 12px；hover `--accent-soft`；`title` 相对路径 | — | 书头、已合成目录、任务结果 |
| `AudioMini` | 原生 `<audio controls preload="metadata">` 宽 100%，`color-scheme:dark`，高 32；与种子信息 / 使用按钮同列；不自动播放 | — | 种子试听结果 |

**CSS 结构建议（若拆分 `ui.css`）**：`1) tokens :root` → `2) reset & base` → `3) layout (app grid / commandbar / explorer / workspace / statusbar)` → `4) components (panel/button/input/led/badge/tabstrip/datagrid/keyvalue/log/dialog/toast/...)` → `5) modules (explorer / bookheader / reader / chapters / batch / logs / statusbar / dialogs)` → `6) responsive @media` → `7) reduced-motion`。禁止在 JS 模板字符串里写 `style="..."`（动态宽度只能用 CSS 变量如 `style="--pct:42%"`，并统一走白名单工具函数 `setPct(el, pct)`）。

---

### 3.5 板块详细设计（按新布局逐一展开）

#### 3.5.1 命令栏 CommandBar（高 40px，`--bg-panel-2` 底，底边 1px `--line`，左右 padding 0 8，z 10）

**布局**：`[☰] [概念 Logo 16px + 小说朗读 14px/600] [书库 / 当前书名 ▾] [全局搜索框 flex:1 max-width:420px] …spacer… [显存 Meter] [磁盘 Meter] [● LLM 短名 就绪] [● TTS Q8_0 未启动]`

| 元素 | 规格 / 行为 | 状态与边界 |
|---|---|---|
| 侧栏开关 IconButton（24） | 图标 `menu`；`aria-label="收起资源管理器"` / `"展开资源管理器"`；点击切换桌面侧栏折叠（`S.ui.sidebarCollapsed`，入 `nr_lite_sidebar`，待确认项 1）或窄屏抽屉开关；快捷键 `Ctrl+B` | 折叠后命令栏与工作区左边缘对齐；≤1100 时切换的是抽屉（见 3.7） |
| 品牌 | 16px 线性 SVG 概念 Logo（`◈` 风格：书页 + 声波组合，`currentColor` 取 `--accent`）+ 「小说朗读」14px/600 `--text-hi`；不加副标题胶囊、不加渐变文字；点击等同于刷新书库并确保显示书库（若当前已开书，可聚焦书库页签，不关闭当前书） | — |
| 当前书下拉 `#curBookBtn` | 宽 `min(240px, 24vw)`、高 28px、2px 圆角、`--bg-inset` 底、1px `--line`；文字单行省略：有书 `书名 ▾`（前缀 micro `书库 /` 用 `--text-dim`），无书 `选择书籍 ▾`；`aria-haspopup="listbox" aria-expanded`；点击开 Popover（宽 300px，max-height 360px）：① 当前书（如有）置顶标 `当前`；② 最近书列表：首次打开时 `GET /api/books?q=&offset=0&limit=10&refresh=0&category=&sort=progress` 获取（按最近朗读），缓存 30 秒，开书 / 导入 / 书库刷新后失效；每项两行：标题 13/600 单行 + 元信息 11 dim（`第 N 章断点` 来自 `progress.chapter`，或 `未开始`）+ 右侧 EXT 微标；点击 `openBook(id)` 并关 Popover；③ 底部 `打开书库` ghost sm → 切资源管理器到书库页签并聚焦搜索框；④ 头部标题 `切换书籍` + 右侧 `最近朗读` micro | 加载中 3 条 Skeleton；失败显示 inline 错误 + 「重试」ghost sm；空书库显示「书库为空」+「+ 导入书籍」；键盘 ↑↓/Home/End/Enter/Esc；点击外部关闭；打开书失败 toast 且 Popover 保持；`S.book` 变更时按钮文字同步 |
| 全局搜索框 `#globalQ` | 高 28px、宽 `min(420px, 100%)`、左图标 `search` 14 dim + `<input type="search">`（去掉原生清空按钮，用自绘 `x`）；占位 `搜索书库（书名 / 作者，回车）`；**Enter** → `applyLibQuery(input.value, true)`：写 `S.lib.q`、`offset=0`、强制重扫 `refreshBooks(true)`、确保资源管理器在书库页签（不切主区页签）；有内容时右侧显示清除 IconButton（`x`，`aria-label="清除搜索"`）→ `applyLibQuery('', false)` 清空关键词、`offset=0`、`refreshBooks(false)`；IME 组合输入中按 Enter 不触发；与资源管理器搜索行共享同一个 `S.lib.q`，`syncLibSearchInputs()` 双向同步 | 清理空：不发请求；搜索中显示小 spinner（输入框右侧）；失败 toast + 资源管理器列表错误态；不改变当前打书的 `S.book` |
| 显存 Meter | 紧凑版：`显存` 11 dim + 6px×44 水平条 + `3.1/8G` 等宽 12 `--text-hi`；数据取 `ov.gpu.used_mb/total_mb/free_mb`；`used/total` 转 GB 保留 1 位；空闲（`free_mb < min_free_vram_mb` 时）条与数值切 `--warn`；无数据 `显存 不可用` `--text-mute`；`role="meter"` + `aria-valuenow/min/max`；title（自绘 Tooltip）`显存：已用 3174 MB / 8192 MB（空闲 5018 MB）｜ 语音合成需空闲 ≥ {min_free_vram_mb} MB`；点击开服务 Popover（显存段）或只读 Popover；选择只读 Tooltip + 不做点击（避免多余浮层） | 每轮签名比较，只在值变化时更新宽度与文字 |
| 磁盘 Meter | 文本 `磁盘 I 85G · C 21G`（`ov.disk.I.free_gb`、`ov.disk.C.free_gb`，各取整数 G，前缀 `I/C`）；任一空闲 <10 GB 该段切 `--warn`；无数据显示 `磁盘 —`；Tooltip 写 `I 盘剩余 85G / 共 xxxG；C 盘剩余 21G / 共 xxxG`；不单独开 Popover | 与显存一样做签名 diff |
| 服务状态入口（LLM / TTS） | 两个按钮：LED 8px（按 3.3.6 形状：ready 实心 ok、starting/loading 环形 warn 旋转、error 叉 err、其它空心 dim）+ 文本 `LLM {短名}` 或 `TTS Q8_0` + 状态词（`就绪 / 加载中 / 未启动 / 出错`，`--text-dim`，出错时 `--err`）；短名规则沿用 `llmShortName()`；TTS 量化标签沿用 `ttsModelShort()`；`aria-label="标注模型服务：DeepSeek 9B，就绪，点击查看详情"`；点击切换对应服务 Popover 并聚焦其标题；键盘 Enter/Space 打开 | 高 28px（整块可点，hover `--bg-raised`）；`S.ov` 缺失显示空心 + `未连接`；服务错误时文本切 `出错` 且 LED 叉；两条入口始终并存 |
| 溢出策略（≤1200） | 命令栏隐藏磁盘段；隐藏品牌文字与 Logo 后的间隔压缩；`当前书下拉` 最大 180px；显存只显示 `3.1/8G`；服务入口保留 LED + 短名（状态词在 ≤1100 隐藏，`aria-label` 保留） | 详细断点见 3.7 |

**服务 Popover（由命令栏显存右侧的 LLM / TTS 入口打开；宽 420px，`--bg-panel`，`role="dialog" aria-label="服务详情"`；位置锚定按钮下方 6px，右对齐防溢出）**

内容自上而下：

1. **标题行**：LED 8 + 服务名（`标注模型服务` / `语音合成服务`）13/600 + 状态 Badge（就绪 ok / 加载中 warn / 未启动 dim / 出错 err）+ 右侧关闭 IconButton 24（`x`）。标题行下 1px `--line-faint`。
2. **错误块**（`services.<name>.error` 非空或状态 `error` 时）：`--err-soft` 底 + 左 2px `--err` 条 + 12px 文案（多行折行，可选中复制）；若 `detail` 有且 error 为空，则用 `--warn-soft` 提示。
3. **KeyValue 两列网格**（label 88px，行高 24）：
   - 运行模型：`llm.running_label || llm.model_path` / `tts.running_label || tts.model`；下方 title 完整路径。
   - 已选模型（仅 LLM）：`llm.selected_label || llm.model_path`；若 `selected_path !== model_path` 追加 Badge `需重启生效`（`--warn`）当 `restart_required`。
   - 模式（有 `mode_label`）：`llm.mode_label`；LLM 选项旁显示推荐模式的 `mode_label`。
   - 监听端口：`127.0.0.1:{port}`（无则 `—`）。
   - 进程 PID：`pid`（无则 `—`）。
   - 运行时长：`uptime_s` → `fmtDur(uptime_s)`（`<60s` 显示 `n 秒`；无则 `—`）。
   - 引擎 / 可执行文件：`exe` 文件名（title 完整路径，可省略）。
   - 语音模型（仅 TTS）：`tts_model_label` 完整标签（如 `1.7B Q8_0 · 质量优先`）+ 文件短名 title。
4. **模型选择行**：
   - LLM：label `模型`（12 dim）+ `<select>`（高 28，占满）：选项来自 `services.llm.models`，每项 `label · {size_mb} MB`，无则 `（未扫描到标注模型）`；change 时若 `restart_required`（即 `!running || selected.path !== model_path`）则 `POST /api/service/llm/model {model}` → toast `已选择：{label}（点击“启动”后生效）` / 若需重启仍运行中则 `已选择：{label}；需重启标注模型服务后生效（请先停止再启动）`；失败回滚下拉并 toast 错误；任务运行中禁用 + title `有任务正在运行，不能切换模型`；下拉旁 hint 显示所选模式标签（`mode_label`）。
   - TTS：只读一行 `模型：{tts_model_label 或 tts_model}`（无模型 `未检测到语音模型`）+ hint `语音服务不提供切换；更换模型请通过服务配置`。
5. **操作行**（按钮右对齐 gap 8）：
   - LLM：主按钮（`启动` / `停止` / 启动中显示 spinner `启动中…` / 停止中 `停止中…`；按 `canStop = status in [ready,starting,loading]` 显示停止，否则启动；启动时若已选模型则带 `{model: sel.value}`；按钮高度 28）。TTS 同理无 model 字段。
   - `查看完整日志` ghost sm（图标 `terminal`）→ 关闭 Popover、`switchTab('logs')`、`loadLog('llm'|'tts')`。
   - 互斥提示（仅 LLM 且 TTS 正就绪/加载中）：11px `--warn` 文案「8GB 显存互斥：启动标注模型会先停止语音服务」；启动 TTS 且 LLM 就绪时同理「启动语音服务会先停止标注模型」。
6. **最近日志 6 行**：`<pre>` 高 6×20=120px，`--bg-inset` 底，1px `--line-faint`，等宽 11/1.65，取 `log_tail` 最后 6 行（原样或 `zhAppLogLine` 中文化），空则 `（暂无日志）`；`overflow:auto`。
7. **底部状态提示**：任务运行中时在操作行上方显示 `--warn-soft` 条「任务运行中，启停与模型切换暂不可用」。
8. **轮询同步**：Popover 打开期间每次 `renderTop` 用签名比较刷新 LED / 状态 / KeyValue / 按钮可用性 / 日志尾部；不重建正在操作的 `<select>`（选项签名不变时保留焦点），下拉变更时只在非聚焦或选项变化时重建。

**命令栏数据刷新**：由 `pollOnce` 每次调用 `renderCommandBar(ov)`；所有子块用签名比较（`gpu|disk|svcLlm|svcTts|libTotal`）避免无意义 DOM 写入。`S.lastOvAt = Date.now()` 在每次成功回调顶部写入，供状态栏心跳灯使用。

---

#### 3.5.2 资源管理器 Explorer（宽 280px，`--bg-panel` 底，右边框 1px `--line`；纵向 flex；z 自动）

**顶部 TabStrip（高 30px，紧凑变体）**：两个等宽标签：
- `书库 (N)`：N 取 `S.ov.library_total ?? S.lib.total`（`fmtNum`，>999 用 `12.3k`），等宽数字 11 `--text-dim`；未开书也显示。
- `已合成 (M)`：M 取 `S.synth.total`（`refreshSynthLibrary(false)` 后已知；未拉取时显示 `…` 或空，首次切到该页签自动拉取）；有正在合成的书时该标签右侧可加 6px LED `--warn`（仅 `S.ov.job && S.ov.job.kind !== 'mux' && status==='running'` 时，表示有内容在更新；不做轮询重拉）。
- 选中样式按 3.4 TabStrip（顶部 2px `--accent`，底 `--bg-panel`，`--text-hi`）；未选中 `--text-dim`；`role="tablist"` + 左右方向键；切换不重拉书库（已有数据），切「已合成」时若 `!S.synth.loaded` 自动 `refreshSynthLibrary(false)`。

**A. 书库页签（`role="tabpanel"`）**

1. **搜索行（高 32，padding 8 6 gap 4）**：Input（flex 1，高 26，左图标 `search` 12，placeholder `搜索书名 / 作者`，value 绑定 `S.lib.q`，Enter 触发 `applyLibQuery(val, true)`，输入时只更新本地值不实时搜索）+ 清除 IconButton 24（有值显示，清空并 `applyLibQuery('', false)`）+ 搜索 IconButton 24（`aria-label="搜索书库"`，`applyLibQuery(val, true)`，请求中换成 loading spinner 且禁用）。
2. **筛选行（高 28，padding 0 6 4 gap 4）**：分类 Select（flex 1，高 26，`全部分类（N 本）` + 各分类 `名字（n）`，选项签名变化才重建；当前分类失效回退 `''`）+ 排序 Select（flex 1，高 26：`按书名`（默认）/ `最近朗读` / `最近修改` / `文件大小` / `字数最多`，映射后端 `sort` 参数：`title/name?` 按现有 `refreshBooks` 的传值保持；`progress/updated/size/chars`）；change → `S.lib.offset=0; refreshBooks(false)`。
3. **统计 / 提示行**（可选，高 20，padding 0 8）：`共 n 本` 等宽 11 `--text-dim`，搜索时 `「q」共 n 条`；右侧当前分类 dim；**不新增额外装饰**。旧 `#libCount` 空节点由此行替代。
4. **书卡列表 `#bookList`（flex 1，overflow-y auto，padding 4 0；行间 1px `--line-faint`）**：
   - 每行 `.nr-book`（`role="button" tabindex="0"`，padding 4 8，行高自适应但压缩到 **28–44px 主体**：两行必选 + 可选第三行仅当有作者）。
     - 第一行（20–22px）：书名 13/600 `--text-hi` 单行省略（`display_title || name`），title 全称；右侧若 `has_work` 不显示；右侧 EXT 小 Badge（`ext` 大写，11px，`--text-dim`，边框 `--line`，高 18）。
     - 第二行（14–16px）：作者（有才显示，11 dim，单行省略）+ 分类（`dir`，11 dim，前面可加 `·`）+ 章数与字数（`chapter_count` 存在：`{n}章 · {fmtChars(chars)}`；否则 `{fmtSize(size)}`），全部 11px `--text-dim`，数字等宽。
     - 第三行（徽章行，18px，gap 4，仅在任一进度存在时显示）：`.nr-badge`（高 18、2px 圆角、11px、12% 语义色底）：`已标 x/y`（--ok）、`已合成 x/y`（--accent-2）、`听到 第N章`（--info，取 `progress.chapter`）；无进度则不占行高。
     - 状态：当前书 `.is-active`：`--accent-soft` 底 + 左 2px `--accent` 竖条；hover `--bg-raised`；`aria-current="true"`；键盘 Enter/Space 打开，ArrowUp/Down 在书卡间移动焦点；点击 `openBook(id)`。
   - 加载态：首次加载前显示 3 条 Skeleton 行（≥300ms 才显示）；切分类 / 搜索时列表保持旧数据并顶部细 2px indeterminate 进度条（避免闪烁），结果到达整表替换并恢复 `scrollTop`（换查询 / 换分类 / 换页恢复 0）。
   - 空态：无书库 → EmptyState 小号（`library` 图标 32 + 「书库为空」+「导入 TXT / EPUB / CHM 开始」+ 按钮 `+ 导入书籍`）；有筛选 / 搜索无结果 → 「没有匹配的书」+ ghost「清除筛选」；错误 → 错误块 + 重试。
5. **分页条（高 28，padding 0 8，顶部 1px `--line-faint`）**：`‹` IconButton 24（禁用首页）、`第 x / y 页 · 共 n 本` 等宽 11 `--text-dim`（y 至少 1）、`›` IconButton 24；点击改 `offset` 并 `refreshBooks(false)`，列表回顶。
6. **底部导入按钮（高 36 容器，padding 4 8，顶部 1px `--line-faint`）**：`+ 导入书籍` secondary 按钮高 28 占满（图标 `plus`）；打开导入 Dialog（3.5.16）。
7. 旧「本地路径打开」输入框从侧栏移出，只保留在导入 Dialog 的「本地路径」页签。

**B. 已合成页签（`role="tabpanel"`）**

1. **顶行（高 28，padding 0 8 gap 4，底 1px `--line-faint`）**：左 `共 {S.synth.total} 本` 等宽 12 `--text-dim`；`spacer`；刷新 IconButton 24（`aria-label="刷新已合成语音目录"`）；刷新时图标旋转（`.is-loading`），完成后 toast `已刷新：N 本已合成语音`；未加载且非加载时显示 Skeleton 3 行；失败显示 inline 错误 + 「重试」。
2. **目录列表 `#synthTree`（flex 1，overflow-y auto；空态同旧文案：`暂无已合成语音的书` / `完整合成至少一章或封装成品后会出现在这里`）**：
   - 每个书目录 `.nr-synth-folder`（底部 1px `--line-faint`）：
     - **标题行**（高 28–32，padding 2 8，flex，gap 4）：折叠 IconButton 24（`chevron-right/down`，`aria-expanded`，默认收起；展开状态入 `nr_lite_synth_open`（待确认）否则内存 `S.synth.expanded[bid]`）+ `folder` 图标 14 `--text-dim` + 书名 13/600 单行省略（title 全称，点击打开书）+ 右侧 `{synth_done}/{chapter_count}章` 等宽 11 `--text-dim`。
     - **信息行**（padding 0 8 4，wrap，gap 4）：Badge `已合成 {synth_done} 章`（--ok）、`{fmtDur(duration_s)}` 文本 11 dim、有断点 `听到 第N章`（--info，title 完整断点文案）、`spacer`、有 outputs 时渲染 `DownloadChip`（每个成品一个，`M4B · 12.3 MB`）；无成品则小字 `未封装` dim。
     - **操作行**（padding 0 8 6，gap 4，wrap）：`▶ 继续收听` primary sm（高 26，图标 `play`；`title` = 断点文案或「从第 1 条开始播放」；保留 `continueListening(bid, ev)` 逻辑：正在播这本 → 切暂停/继续；否则打开书并按整本续播；清空部分勾选后新增 toast `已切换为整本续播`，若原本是全选不提示）；`查看目录 / 收起目录` ghost sm（高 26，`folder-open` 图标；切换展开）。
     - **展开区**（padding 4 8 8 32；保持 `--bg-panel` 底，用左 2px `--line` 竖线区分层级，不加大圆角卡片）：
       - 路径行：`folder_rel || folder` 等宽 11 dim 单行省略 + 复制 IconButton 24（复制绝对路径，toast `已复制目录路径`；空目录显示 `（目录未生成）`、无复制按钮）。
       - 成品行：`封装成品` micro dim + 各 DownloadChip 或 `暂无（完成封装后也会放进这个书目录）` 11 dim。
       - 播放列表行：`播放列表：合成章节.m3u8（{chapters_total 或 chapter_count} 章）` 12 dim；点击如后端提供相对路径可尝试打开 `/api/book/{bid}/output/...` 不新增接口，否则只展示文本（保持现状：仅展示 + title 完整路径）。
       - 章节列表：`<details>` 改为折叠块——标题行按钮（ghost sm，`chevron-right/down` + `已合成章节（{chapters_total || chapters.length}）` 12 dim，默认收起；展开不持久化），内容为 `<ol>` 等宽 11/12，行高 24，`max-height:180px; overflow:auto`：`{title} · {fmtDur(duration_s)}`；`chapters.length < chapters_total` 时底部追加 11 dim `仅列前 300 章，共 N 章；完整列表在书目录的播放列表里`。
   - `refreshSynthLibrary(true)` 完成后保持已展开的 bid（按 id 保留展开状态）；若某 bid 已不在列表则清理其展开标记。

**C. 窄屏抽屉模式（≤1100px）**：Explorer 变成 `position:fixed; left:0; top:40px; bottom:44px; width:min(300px, 86vw); z-index:var(--z-drawer)`，外加 `--bg-overlay` 遮罩（z 50 下层同层内）；命令栏 `☰` 切换 `.is-open`；打开时遮罩点击 / Esc 关闭并把焦点还给 `☰`；抽屉内滚动不影响主区；桌面折叠宽度为 0 时不渲染占位（grid 列收为 0）。

---

#### 3.5.3 未打开书空态（主工作区，`--bg-app` 底）

`EmptyState` 居中（图标 `library` 32，标题 14/600 `从资源管理器选择一本书开始`，说明 12 dim `支持 TXT / EPUB / CHM；整本书用同一个音色，按每句情绪朗读`，动作：`+ 导入书籍` primary sm + `刷新书库` secondary sm）；资源管理器不可用（抽屉）时说明追加 `点左上角 ☰ 打开资源管理器`。打开书加载中：主区 Skeleton（书头 2 条 + 内容 3 条，≥300ms 才显示）；失败：错误块 + `重试` + 资源管理器保持可用。已有书打开时切书：保留旧内容直到新详情返回，顶部显示 2px indeterminate 线，避免闪白。

---

#### 3.5.4 书头信息条 BookHeader（高 ≤72px；`--bg-panel` 底，底边 1px `--line`，padding 8 12；两行）

**第一行（高 28，flex，gap 8）**

| 元素 | 规格 / 行为 |
|---|---|
| 书名 `#bkTitle` | 18px/600 `--text-hi`（title 字阶），单行省略，最大 40% 宽；title 属性全称 |
| 格式 Badge | `meta.ext` 大写（TXT / EPUB / CHM），高 18、11px、2px 圆角、`--bg-raised` 底 + 1px `--line` + `--text-dim`；无 ext 则不显示 |
| 路径 `#bkMeta` | `meta.source` 等宽 11 `--text-dim`，flex 1 min-width 0；**中间省略**（JS 工具 `midEllipsis(text, maxChars)` 根据可用宽度阈值：保留首 18 + `…` + 尾 28 字符，或 CSS 右侧省略；采用 JS 中间省略且 `title` 完整路径）；CHM 书库路径长时仍单行；点击路径不跳转 |
| 复制路径 IconButton 24 | `copy`；复制 `meta.source`，toast `已复制路径`；失败 toast `复制失败` |
| 成品下载 `#bkDl` | `DownloadChip` 列表（每个 outputs 一个）；无成品不占位；最多显示 2 个（M4B/MP3），更多折叠为 `+N`（后端仅 m4b/mp3 两种） |
| `批量制作` primary sm（高 26） | 图标 `zap`；点击 `switchTab('batch')` 并聚焦参数 Panel 主按钮；title `调整参数并批量生成有声书`；任务运行中仍可进入（参数只读 / 任务禁用规则在批量页处理） |

**第二行（高 24，KeyValue 横向条，gap 0；`flex-wrap:wrap` 仅在窄屏启用；项间 1px 竖线 `--line-faint`）**

| 键（11 dim） | 值 | 附加 |
|---|---|---|
| 章节 | `summary.chapters`（等宽 13 `--text-hi`） | — |
| 字数 | `fmtChars(summary.chars)`（短显示，如 `1.2 亿字`），**不再显示原始长数字**；`title` 写精确值 `summary.chars` 字（含 `summary.script_chars / summary.synth_chars` 明细） | 修复 v1 发现的未格式化问题 |
| 情绪稿 | `{summary.script_done}/{summary.chapters}` + 迷你 Progress 40×4（填充 `--ok`，已标/章节） | 完成时数值 `--ok`；title `已标注字数 {script_chars}` |
| 语音 | `{summary.synth_done}/{summary.chapters}` + 迷你 Progress 40×4（填充 `--accent-2`） | 完成时数值 `--accent-2` |
| 待拼接 | 仅 `summary.pending_join > 0` 显示：`{n}` + Badge `待拼接`（--warn，可带 6px LED） | 0 不占位 |
| 条目 | `summary.lines` | — |
| 音频时长 | `fmtDur(summary.duration_s)` | 0 显示 `0s` 或 `—`（统一 `fmtDur`） |
| 音色 | `Serena · 温暖柔和的女声`（从 `ov.voices` 按 `book.voice` 查 `label`，找不到显示 id；再找不到 `voice_default`） | 只读；title `全书统一音色；{}`（`gender` 若存在则可写入 title） |

**高度预算**：padding 上下 8 + 行1 28 + 行2 24 = **68px ≤ 72**。`@media (max-height:800px)` 紧凑模式：padding 上下 2 → **56px**（见 3.7）。窄屏（≤900）允许第二行换行，高度自适应，不强行 72px。

**更新策略**：`renderBook()` 更新书头与子区；每次 `refreshBook(true)` 后用签名比较（`title|source|summary.*|outputs|voice`）避免无变化重绘；`refreshSeedInfo` 不再影响书头。

---

#### 3.5.5 TabStrip 与范围胶囊（高 32px；`--bg-panel-2` 底，底边 1px `--line`，左右 padding 0 8）

| 元素 | 规格 / 行为 |
|---|---|
| 四个页签 | 文字（无 emoji）等宽 12/500：`阅读`、`章节管理`、`批量制作`、`运行日志`；高 32，padding 0 12，**矩形无圆角**；选中：顶 2px `--accent` 线（`box-shadow: inset 0 2px 0 var(--accent)` 或 `::before`）、底 `--bg-panel`、`--text-hi`；未选中：底透明、`--text-dim`、hover `--bg-raised` + `--text`；`role="tablist"`；页签 `role="tab" aria-selected aria-controls`，roving `tabindex`；← → Home End 移动并激活；`aria-label="工作区页签"` |
| 页签持久化 | `switchTab(tab)` 写 `S.tab` 与 `nr_lite_tab`（待确认 1）；初始化读取，若不在合法集回退 `read`；若当前无书，页签条不显示（未开书只有空态） |
| 切换行为 | 与旧版一致：`read` → `renderReader(); renderReaderHead(); renderChapters(); updatePickUI(); highlightPlaying()`；`chapters` → `renderChaptersPanel()`；`batch` → `renderBatchRange(); renderJob()`；`logs` → `loadLog(S.logSrc || 'job')`。切到 `batch` 时隐藏 JobBar（避免与任务控制台重复），其它页签显示 JobBar |
| 范围胶囊（右端） | 高 20，圆角 999（胶囊允许），11px 等宽，padding 0 8，可点击按钮（`aria-label` 完整说明）；三态：① 全选（`S.sel===null`）：`范围：全部 {总章数}`，`--bg-raised` 底 + `--text-dim`；② 部分勾选：`已选 {k}/{N}`，`--accent-soft` 底 + `--accent` 字 + 1px accent 40% 边 + 6px LED accent；③ 显式空（`S.sel` 为空 Set）：`未勾选`，`--warn-soft` 底 + `--warn` 字 + 6px LED warn；点击 → `switchTab('chapters')` 并聚焦章节管理面板标题；`title` 完整文案 `章节范围：全部 N 章（批量生成与整本连播按全部章节顺序）/ 已勾选 k/N 章（批量生成与整本连播按勾选顺序）/ 未勾选任何章节` |
| `syncScopeUI()` | 任何勾选变更（目录树复选框、表头全选、阅读选段不影响题头范围、全选/清空按钮、换书加载）后统一调用：更新胶囊文案 / 样式 / `aria-label`；更新章节管理顶栏 `已勾选 k/N`；更新批量制作范围 KeyValue 与按钮校验状态（若已渲染）；更新目录树与表格的复选框与 indeterminate；更新书库当前书卡徽章（若可见） |

**勾选语义固定（沿用现状）**：`null` = 全选（接口 `chapters` 传 `null`，播放按全部章节顺序）；`Set` = 部分或空（接口传升序数组，播放按勾选顺序）；读/写 `nr_lite_sel_<bid>`；换书 `loadSel`；空 Set 是合法状态（任何任务 / 播放都会提示未选章节）。

---

#### 3.5.6 阅读 · 目录树 Panel（宽 280px，`--bg-panel`，右侧 1px `--line`；纵向 flex）

| 区块 | 规格 / 行为 |
|---|---|
| 标题栏（32） | 左标题 `章节目录` 13/600（h3）+ `#chSideInfo` 11 dim（`N 篇 · m 个子类` / `N 篇 · 已选 k/总章数` / 搜索 `x 个结果` 或 `搜索中…`）；右 `全选` `清空` ghost sm（高 24，padding 0 4，12px）→ `toggleAll(true/false)`；`#chSideInfo` 不换行、超长省略，title 完整 |
| 搜索行（高 32，padding 4 8，gap 4） | Input（flex 1，高 26，左图标 `search` 12，placeholder `搜本书篇名 / 正文…（回车）`，value `S.search.open ? S.search.q : ''`）+ 搜索 IconButton 24（`doBookSearch()`）或清空 IconButton（搜索态，`x`，退出搜索）。Enter 触发搜索；空串 = 退出搜索 |
| 面包屑（高 28，sticky，`--bg-panel-2` 底，底 1px `--line-faint`，padding 0 8，单行横向滚动或省略） | 搜索态：`搜「q」` + ghost sm `退出搜索`；树态：`全部分类 › 一级 › 二级…`，每级可点击（最后一级非按钮 `--text-hi`，祖先 `--accent` 可点）；`≤1100` 目录折叠时不在抽屉里也保留（见 3.7） |
| 搜索态列表 | 结果数行（`找到 N 篇（只显示前 200 篇）` 11 dim，`truncated` 时追加说明）；每条 `.nr-sres`（高自适应，padding 4 8，下边 1px `--line-faint`，hover `--accent-soft`，当前阅读章 `.is-active` 左 2px `--accent`）：第一行 章号等宽 11 dim + 高亮标题 12/600 + 命中类型 micro（`hit==='title'` → `篇名`，否则 `正文`，可无）；第二行 11 dim 两行省略 `snippet`（`<mark>` 高亮：`--accent-soft` 底 + `--accent` 字，无圆角）；第三行 11 dim：`folder` 图标 12 + `cat`（仅树存在时）+ 字数；点击 `readChapter(index)` 并退出? **不退出搜索**（保留结果列表，方便连续跳转；面包屑保留「退出搜索」）；无复选框；空态：`没有找到「q」` + ghost `退出搜索`；错误：`搜索失败：…` + 重试；加载：Skeleton 3 行 |
| 分类行（高 28，padding 0 8，flex，gap 6） | `folder` 图标 14 `--text-dim` + 名称 12/500 `--text` 单行省略 + `spacer` + 数量等宽 11 dim + `chevron-right` 图标 12 dim；hover `--bg-raised`；点击 `enterCat(index)`（`S.browse.path` 追加，`sidePage=detPage=0` 两侧同步）；键盘 Enter |
| 篇目行（高 28，padding 0 8，flex，gap 4；`role="button"` 的整行，复选框 `stopPropagation`） | 复选框热区 24×24（`input[type=checkbox]` 居中，`title="加入章节范围（批量生成与连播）"`，`aria-label="选择第 idx 章"`，变更 `toggleOne(idx)` + `syncScopeUI()`；Shift 点击范围选择在整批篇目内生效）；章号 `.cidx` 等宽 11 `--text-dim` 右对齐宽 32；标题 12/13 `--text` 单行省略（title 全称）；右侧状态 LED：已标注 → 实心 8px `--ok`；已合成 → 实心 8px `--accent-2`（两者都有则并排 2 个，间距 4；title：`已标注` / `已合成`）；当前阅读章 `.is-active` 左 2px `--accent` + `--accent-soft` 底；任务运行在本章 → 行左侧加 2px `--warn` 条（与 active 并存时 active 优先，可在右侧加 6px warn LED 脉冲）；hover `--bg-raised`；点击行 `readChapter(index)` |
| 图例（高 24，padding 0 8，顶 1px `--line-faint`，`--bg-panel-2` 底，flex gap 8，11px dim） | `● 已标注`（--ok）`● 已合成`（--accent-2）`☑ 勾选=批量与连播范围`（文字说明 `勾选=批量与连播范围`，前面用 12×12 方框符号），**常驻不折叠**；搜索态也显示（`勾选` 说明仍适用章节范围） |
| 分页（高 28，padding 0 8，顶 1px `--line-faint`） | 仅当前层条目数 > 100（`SIDE_PAGE=100`）时显示：`‹` IconButton 24 + `x/y 页` 等宽 11 dim + `›` IconButton 24；`sidePage` 变化时 `detPage` 同步（沿用 `syncBrowseToChapter` / `browsePageMove` 逻辑），列表回顶 |
| 扁平模式（无 `tree`） | 直接渲染篇目行 + 图例 + 分页；无面包屑（不占高度）；列表顶部可选小字 `全部章节 · N 篇` |
| 空态 | `没有章节`；加载中列表区显示 4 条 Skeleton（≥300ms） |

**滚动**：列表区 `flex:1; overflow-y:auto`；切换页码 / 进入分类滚回顶部；勾选切换**不重绘整棵列表**（仅更新相关行的 `.is-picked` 与表头复选框），保持滚动位置（解决 E-2）。

---

#### 3.5.7 阅读面板 Panel（`flex:1`，`min-width:0`，`--bg-panel` 底）

**结构**：标题栏 32 → 选段工具条 32（仅本章有条目时）→ 正文区（flex 1，overflow-y auto，`--bg-inset` 底）→ 底部章节切换条 32（可选保留，见下）。

**1) 标题栏（高 32，`--bg-panel-2`，底 1px `--line`，左 2px `--accent` 活动条；padding 0 8，flex，gap 6）**

- 左：`第 {idx} 章` 等宽 11 `--text-dim`（不换行）+ 标题 13/600 `--text-hi` 单行省略（`#readerTitle`，title 全称）+ 元信息 11 dim 单行（`{chars} 字 · {lines} 条 · {状态}`；未标注为 `{chars} 字 · 未标注`；状态文本：`逐条已合成` / `逐条 x/y` / `合成中` / `未合成`（按 `chapter.synth_state` 与任务））。
- 右（按顺序，gap 4）：
  - 无情绪稿：`标注本章` secondary sm（高 26，图标 `edit`；点击 `redoScript(idx)` 直接 POST `script {chapters:[idx], force:true}`，不弹确认；本按钮只在无稿时显示，不覆盖任何已有稿）。
  - 有情绪稿：`编辑情绪稿` ghost sm（高 26，图标 `edit`；打开 edit Modal）。
  - 上一章 / 下一章 IconButton 24（`chevron-left` / `chevron-right`，`aria-label="上一章"` / `下一章`，`stepChapter(±1)`，边界 toast 旧文案保留）；任务运行中不禁用（只读切章安全）。
  - `目录` IconButton 24（仅 ≤1100 显示，`list` 图标，`aria-label="打开章节目录"`）：打开左侧目录抽屉（宽 280，`z-drawer`，overlay `--bg-overlay`，Esc / 遮罩关闭）。
  - 检查器开关 IconButton 24（`panel-right`，`aria-label="显示检查器"` / `"隐藏检查器"`，`aria-pressed`）：仅 ≥1200 可用（1200–1399 展开为右侧覆盖抽屉 280px，不挤压阅读宽度；≥1400 展开为栏内列 280px）；默认收起；`S.ui.inspectorOpen`（内存）。
  - `纸面` IconButton 24（`sun`/`moon`，`aria-label="切换纸面模式"`，`aria-pressed`）：切换 `.nr-reader--paper`；存 `nr_lite_reader_theme`（待确认 1；否则内存 `S.ui.readerTheme`）；纸面模式只改正文区变量（见 3.5.8）。
- 标题栏元素多时（≤1100）：元信息缩短为仅状态，`编辑情绪稿` 可为 icon-only 但保留 `aria-label` + tooltip。

**2) 选段工具条（高 32，`--bg-panel`，底 1px `--line-faint`，padding 0 8，flex gap 8；仅 `script` 存在时显示）**

- `全选本章` 复选框 + 文字（`#pickAll`，支持 indeterminate；变更 `pickAll(checked)`）。
- `#pickInfo` 等宽 11 dim：`已选 {n} 条` / `未选条目` / 空时 `勾选段落/句子后只选所选`；title 完整。
- `▶ 朗读所选` primary sm（高 26，`playPicked()`；`pick` 为空时禁用，或点击 toast `请先勾选要朗读的段落`；保持原 `pick` 空校验 toast 逻辑；任务运行中按 `jobBlocksPlayback()` 拦截并 toast `有任务正在运行，等它结束或先停止再朗读`）。
- `清空选择` ghost sm（`clearPick()`）。
- 右侧 hint（≥1200 显示）：11 dim 单行省略 `勾选段落/句子后只选所选；点条目右侧「▶ 从这里读」从该条按章范围连播`，title 完整。

**3) 正文区（`#readerBody`，`--bg-inset` 底，`overflow-y:auto`，padding 16 24；纸面类切换背景与文字变量）**

- 加载：若耗时 ≥300ms 显示 4 条字宽 100% / 92% / 96% / 60% 的 Skeleton（高 18，gap 12，`--bg-raised`）。
- 错误：`加载失败：<err>` 12px `--err` + `重试` secondary sm（重新 `readChapter(S.readIdx, true)`）。
- **未标注态**：顶部提示条 `.nr-reader-note`（`--warn-soft` 底，左 2px `--warn` 条，padding 8 12，12px `--text`，无圆角/小圆角 2px；文案「本章还没有情绪稿，下面是原文（只读）。点右上角“标注本章”，或到“批量制作”页签执行【仅标注情绪】/【批量生成有声书】，完成后即可按条选择朗读。」）；其下原文段 `p.nr-rawpara`：`--font-reading` 18/1.9、最大宽 44em、居中块（`margin:0 auto 12px`）、首行缩进 2em、两端对齐、颜色 `--reader-text`（深色模式 `--text`）、`word-break:break-word`；空文本 `（本章没有正文）`。
- **已标注态**：条目列表 `.nr-lines`（最大宽 44em 居中）。每条 `.nr-line`（`display:flex; gap:8px; padding:6px 8px; margin-bottom:2px; border:1px solid transparent; border-radius:var(--r-xs); background:transparent`）：
  - 左列：复选框（热区 24，`aria-label="选择第 li 条"`，`lineCheck(idx,li,ev,checked)` 支持 Shift 连选：从 `S.lastPickKey` 到当前条整段设同值）；序号 `.nr-lnum` 等宽 11 `--text-dim` 右对齐宽 24（`li+1`）；情绪 Badge（3.3.5 六族色，**不截断**，过长可换行，`min-width:auto`；空情绪后端已回退默认，显示兜底 `平静`）。
  - 中列：正文 `span.nr-ltext` 阅读字体 18/1.9，`flex:1; min-width:0; text-align:justify; word-break:break-word;` 颜色 `--reader-text`。
  - 右列：`▶ 从这里读` **常显**按钮（`CommandButton` ghost sm 高 28，图标 `play` 12 + 文字 `从这里读` 12；不依赖 hover，默认可见；`aria-label="从第 li 条开始朗读"`；窄屏 ≤1100 可折叠为 28×28 IconButton 但保持可见并保留 aria-label/tooltip）；点击 `playFrom(idx, li)`（按当前章节范围从该条连播）。
  - 行状态：hover `--bg-raised`；`.is-picked`：`background:var(--reader-pick-bg)`（2px 圆角）+ `border-color:var(--line-strong)`（不改字号不跳动）；`.is-playing`：**左 3px `--accent-2` 条**（`box-shadow: inset 3px 0 0 var(--accent-2)` 或 `border-left:3px solid var(--accent-2)` 且左 padding 补偿）+ `background:var(--reader-play-bg)`（深色 = `--accent-2-soft`；纸面见下）；`aria-current="true"`；若未暂停 `scrollIntoView({block:'nearest', behavior: reduced?'auto':'smooth'})`。
  - 键盘：行内复选框 Tab 可达；「从这里读」按钮 Tab 可达且 Enter/Space 触发；条目文本本身不设 tabindex（避免 100+ Tab 站）。
- **纸面模式（`.nr-reader--paper`）**：仅作用 `#readerBody`（含内部 note / rawpara / ltext / lnum / play 按钮）。背景 `var(--reader-bg)`；正文 `var(--reader-text)`；序号 / 元信息 `var(--reader-dim)`；行悬停 `var(--reader-hover)`；选中 `var(--reader-pick-bg)`；正在播放 `var(--reader-play-bg)` + 左条 `var(--accent)`。未标注提示条在纸面作用域改用 `var(--reader-note-bg)` 底 + `var(--reader-note-text)` 文字 + `var(--reader-note-bar)` 左条。情绪 Badge 在纸面作用域保留六族 12% 底，文字改用加深墨色 `var(--ok-ink) / var(--warn-ink) / var(--err-ink) / var(--info-ink) / var(--seed-ink)`，中性用 `var(--reader-text)`。以上纸面变量全部定义在 `.nr-reader--paper` 作用域（见 3.3.1），不新增全局令牌；标题栏 / 选段工具条保持外壳深色。
- 空条目：`（本章暂无朗读条目）`。
- **正文底部**（可选，低干扰）：滚动到末尾后显示上一章 / 下一章 ghost sm 两个按钮（大书连续阅读更顺）；不强制。

**4) `renderReaderHead` / `renderReader` / `renderChapters` 更新策略**：保留原函数名与调用关系；`renderReader` 比较签名 `idx|script.lines.length|edited|pick版本|playing键`；仅 `highlightPlaying` 变化时只改 `.is-playing` 不重建 DOM；勾选 / 选段只切换对应行 class 与复选框状态；换章重建列表并滚回顶部（除非是播放跟随）。

---

#### 3.5.8 检查器面板 Inspector 与纸面模式

**位置**：仅「阅读」页签可用，位于阅读面板右侧，宽 280px，`--bg-panel` 底，左边框 1px `--line`；**默认收起**（`S.ui.inspectorOpen=false`）；≥1200 通过阅读标题栏 `panel-right` 切换；1200–1399 默认收起可手动打开；≤1199 不显示（按钮隐藏）。不新增接口，不增加写操作。

**内容（只读 KeyValue 两列网格：label 88px，行高 24，值等宽 13 `--text-hi`，超长单行省略 + title）**：

| 键 | 值 | 数据来源 / 更新 |
|---|---|---|
| 当前章 | `第 {idx} 章` + 短标题（单独一行或 title） | `S.readIdx`、`S.readChapter` |
| 当前条 | 播放中 `第 {li+1}/{total} 条`；队列模式附 `（队列 {qi+1}/{qlen}）`；未播放 `上次 {progress.chapter} 章 · 第 {line+1} 条` 或 `未播放` | `P`、`S.book.progress` |
| 情绪 | 当前条情绪 Badge（找 `S.readChapter.script.lines[li]`；若当前条不在当前章或未播放 → `—`） | `S.readChapter` |
| 合成状态 | `已合成` / `逐条 {x}/{y}` / `未合成` / `未标注`（当前章 `chapter` 对象） | `S.book.chapters` |
| 预生成窗口 | `后 {P.ahead} 条`（当前 `S.prefetch`） | `P.ahead` |
| 内存缓存 | `{P.cache.size}/3 条` + 是否含当前条（`当前条已缓存 / 未缓存`） | `P.cache`（`HOT_KEEP=3`） |
| 落盘预热 | `{P.warm.size} 条`（本次会话已确认落盘的条数） | `P.warm` |
| 当前键 | `{bid}:{chapter}:{line}` 等宽 11 dim（可省略中段，title 全称） | 计算 |
| 断点 | `第 {ch} 章 · 第 {line+1} 条` 或 `无` | `S.book.progress` |
| 状态 | `朗读中` / `已暂停` / `空闲` + 队列 `队列 {qi+1}/{qlen}` | `P.playing/paused/queue` |

底部 1px `--line-faint` 提示 11 dim：`只读；数据来自当前会话与最新一次轮询`。更新时机：`pollOnce` 成功、`updatePlayInfo`、`highlightPlaying`、`updatePickUI`、`renderReader`、`setPrefetchAhead` 后调用 `renderInspector()`（打开时才计算并签名 diff）。

**纸面模式**：见 3.5.7-3；状态存 `nr_lite_reader_theme`（待确认 1，否则内存）；只切 `.nr-reader--paper`，不切外壳；切页签再回来保持；打印无需求。

---

#### 3.5.9 章节管理页签（原「章节明细」重命名；`--bg-app` 底 padding 12）

**外框**：一个填满工作区的 `Panel`（底 `--bg-panel`，1px `--line`，4px 圆角，纵向 flex）。

**Panel 标题栏（高 32，`--bg-panel-2`，底 1px `--line`，左 2px `--accent` 活动条）**：
- 左：标题 13/600（三态：树分类层 `章节目录`；最底层 / 扁平 `全部章节`；搜索 `搜索结果`）+ 面包屑（`全部分类 › …`，祖先 `--accent` 可点、当前 `--text-hi`；搜索态 `「q」` + 顶部提示条提供退出，不面包屑）+ 右侧 `已勾选 {k}/{N} 章` 等宽 12（部分勾选 `--accent`，全选 `--text-dim`，空 `--warn`；`title` 完整句子 `已勾选 k/N 章（批量生成与整本连播按勾选顺序）`）+ `全选` / `清空` ghost sm 高 24 + 搜索态 `退出搜索` ghost sm。

**内容区（padding 12，overflow-y auto，flex 1）**：

1. **搜索态**：与阅读目录共享 `S.search`。顶部提示条（`--accent-soft` 底左 2px `--accent` 条，12px）：`正在显示「q」的搜索结果（N 篇）` + 去退出；加载 → Skeleton 5 行；失败 → 错误块 + 重试；空 → EmptyState `没有找到「q」` + `退出搜索`；结果映射 `chapterByIndex`（不存在跳过）渲染与下方相同的 DataGrid（表格标题列旁可加 `篇名命中/正文命中` 微标），分页按搜索结果全量（若后端口径 `total` 与 `items` 一致则每页 100；搜索接口已返回最多 200 条，前端可按 100 分页，`DET_PAGE=100`）；「当前为搜索结果」提示条解决 I-10。
2. **分类层（有 `tree` 且当前节点存在子分类）**：紧凑网格卡片 `.nr-catcard`（`display:grid; grid-template-columns:repeat(auto-fill, minmax(200px,1fr)); gap:8px`）：1px `--line` 边框、**4px 圆角**、`--bg-panel-2` 底、padding 8 10、行高 28 标题行；内容：`folder` 图标 14 `--text-dim` + 名称 13/600 单行省略 + `chevron-right` 12 dim；第二行 11 dim：`{m} 个子类 · {n} 篇` + 有统计时 `· 已标注 x · 已合成 y`（0 不显示）；hover `--bg-raised` + 边框 `--line-strong`；focus-visible 焦点环；点击 `enterCat(index)`；Enter 进入。空 `（此分类没有章节）`。
3. **表格层（最底层 / 扁平 / 搜索结果）**：`DataGrid`（外层 `overflow-x:auto`，最小宽度约 980px，窄屏横向滚动；`role="grid"` 非必需，保留原生 `<table>` 可访问性更好）：

| # | 列 | 宽 | 内容与对齐 | 状态 / 交互 |
|---|---|---|---|---|
| 1 | 复选框 | 32 | 居中 checkbox，表头 `#chkAll` 支持 indeterminate，全选当前页 / 清空当前页（沿用原逻辑）；行复选框 `toggleOne(idx)` | `aria-label="选择第 idx 章"`；切换后 `syncScopeUI()`，**不整表重绘**（只改相关行与表头） |
| 2 | 章号 | 56 | `index` 等宽 11 dim 右对齐 | 点击行任意位置 `readChapter(idx)` + `switchTab('read')`（新行为：原章节表只能靠重标/看稿进；让行点击可跳阅读，但要避免与复选框/按钮冲突：仅非交互单元格点击触发，光标默认，hover 行提示 title `点击阅读本章`） |
| 3 | 章节名 | auto（min 160） | 标题 12/500 `--text-hi` 单行省略 + title 全称；任务运行在本章时行首加 6px LED warn 脉冲 | — |
| 4 | 字数 | 64 | `chars` 等宽 11 右对齐 `--text-dim` | title `约 {est_script_s}s 标注 / {est_tts_s}s 语音`（不直接展示） |
| 5 | 块 | 48 | `blocks` 等宽 11 右对齐；若 `fallback_blocks>0`：在章节名右侧追加 6px 实心 `--warn` LED（title `含 n 个兜底块`），字数 title 写 `兜底 N 块`；本列仍显示 `blocks` 原值 | — |
| 6 | 条目 | 96 | `lines` 等宽 11 右对齐（无稿显示 `—`）；有 `synth_lines_ready/total` 时可省略（第 8 列已有） | — |
| 7 | 情绪标注 | 96 | LED 8 + 文本 12：`已标注`（实心 --ok）/ `未标注`（空心 --text-mute）；`loading` 态不单列（任务用于第 8 列） | — |
| 8 | 语音合成 | 136 | LED + 文本：`已合成`（实心 `--ok`） / `逐条已合成`（实心 `--ok`）+ 同格 micro `待拼接/封装`（12 dim，不换行）/ `逐条 {x}/{y}`（`synth_state==='partial'` 且本章无运行任务 → 环形 `--warn` 旋转 + `逐条 x/y`；本章运行中 → 实心 `--warn` 脉冲 + `合成中 x/y`） / `未合成`（空心 dim） | 任务运行在本章：`.is-running` 行左 2px `--warn` 条 + 8% warn 底 + 行首小 spinner；`title` 说明状态 |
| 9 | 时长 | 72 | 等宽 11 右对齐：`fmtDur(duration_s)`；`synth_state==='lines'` 且有 pending_join → 显示 `待拼接` 11 dim（等价原逻辑）；无 → `—` | — |
| 10 | 操作 | 108（固定，右侧 sticky 可选） | 三个 IconButton 24 gap 2：`edit`（仅 `script` 存在；打开 `openEdit(idx)`；无稿不显示）；`rotate-ccw` / 重新标注（恒有，title `重新标注本章情绪稿`）；`waveform` / 重新合成（恒有，title `重新合成本章语音`） | 点击后 `redoScript(idx)` / `redoSynth(idx)`：**先 ConfirmDialog**（见 3.5.17 表）确认后 POST `script` / `tts` `{chapters:[idx], force:true}`；任务运行中禁用并 title `有任务正在运行`；错误 toast + inline 说明 |

- 行高 28；表头 28 sticky（`top:0`，`z:10`）；行 hover `--accent-soft`；当前阅读章 `.is-active` 左 2px `--accent` + `--accent-soft` 底；正在运行章 `.is-running` 左 2px `--warn` + 8% warn 底 + 6px LED 脉冲；焦点行 `:focus-visible` 环；行 `tabindex="0"`，Enter 打开阅读（当焦点在行不在按钮），Space 切换勾选（阻止默认滚动）；操作按钮点击不触发行点击（`stopPropagation`）。
- 空态：`没有章节`（表格内 EmptyState 行）。
4. **分页条（高 28，padding 0 8，顶 1px `--line-faint`，flex，gap 4）**：`‹` IconButton 24、`第 x/y 页 · 共 n 章（每页 100）` 等宽 11 dim、`›` IconButton 24；翻页 `detPage` 并同步 `browse.sidePage`；列表回顶；搜索态用结果分页（共用 `detPage`，重新搜索重置 0）。

**更新策略**：`renderChaptersPanel()` 按签名（搜索态 / 路径 / 页 / 勾选版本 / 当前章 / 任务运行章 / 数据版本）局部更新：翻页 / 切分类重建表格；勾选切换只改复选框 / 行 class / 顶栏计数 / 范围胶囊；任务进度只更新 `.is-running` 行，不重建整页；滚动位置保留。

---

#### 3.5.10 批量制作页签（左右两栏，间距 0，中间 1px `--line` 分隔；内容区 padding 0，两栏各自滚动）

**整体**：`display:flex; height:100%; min-height:0`。左栏 `制作参数` Panel：宽 400px、`flex:none`、无外圆角（嵌在工作区内容槽里，1px 外框由内容槽提供或 Panel 自带边框并去左/上边框，实现时统一用「无边框 Panel 变体 + 1px 分隔线」）。右栏 `任务控制台` Panel：`flex:1; min-width:0`。`≤900px` 上下堆叠（左栏全宽、右栏最小高 360px）。

##### A. 左栏「制作参数」Panel

**Panel 标题栏（32，`--bg-panel-2`，底 1px `--line`，左 2px `--accent`）**：`制作参数` 13/600 + `spacer` + micro `仅对勾选章节生效`（`--text-dim`）。

**内容（padding 12，纵向 gap 12；每个分区之间用 1px `--line-faint` 分隔，上下 padding 8；标题 h3 13/600；分区内 gap 4/8）**

**A-1 处理范围**
- KeyValue 两列（label 72px，行高 24）：
  - `范围`：`全部 {N} 章`（`S.sel===null`，值 `--text-hi`）/ `已选 {k}/{N} 章`（部分，值 `--accent`）/ `未勾选`（空，值 `--warn`，右侧 Badge `未勾选` warn）；行尾 `调整` ghost sm 高 24 → `switchTab('chapters')`。
  - `字数`：`约 {fmtChars(sumSelectedChars)}`（所选章节 `chars` 求和，如 `约 48.2 万字`）+ 11 dim 后缀 `已标 {scriptDoneAmongSelected} 章 · 已合成 {synthDoneAmongSelected} 章`。
  - `预计`：`标注 ~{fmtDur(sumEstScript)} · 语音 ~{fmtDur(sumEstTts)}`（仅统计所选章节中未标注的 `est_script_s` 与已标注未合成的 `est_tts_s`；两者都 0 显示 `无需处理`（`--ok` 字）；数据缺失显示 `—`；`title` 说明「按剩余字数 ÷ 11 估算，仅作参考」）。
- 空范围提示（只在 `S.sel` 为空 Set 时显示，位于范围 KV 下方）：`--warn-soft` 底 + 左 2px `--warn` 条 + 12px 文案 `尚未勾选任何章节；请到“章节管理”勾选，或用全选处理整本。` + ghost sm `去勾选`。

**A-2 输出格式**
- 两个 Checkbox（高 28 行）：`M4B`（默认勾选）副说明 11 dim `单文件 + 章节标记`；`MP3`（默认不勾）副说明 `单声道 64k`；行尾 `title`：`只封装已合成且待拼接的章节`。
- 未选任何格式时（`formats.length===0`）：**出现内联 warn 条**（`--warn-soft` 底 + 左 2px `--warn` 条，12px，`role="alert"`）：`请至少选择一种输出格式`；同时**禁用全部四个任务按钮**（批量生成 / 仅标注 / 仅合成 / 仅封装）并在每个按钮 `title` 写 `请先选择输出格式`；**不再静默回退 `m4b`**（`fmts()` 改为返回空数组，所有调用点按空数组处理）。

**A-3 强制重做**（两个独立 Switch；状态 `S.batch.forceScript / forceTts`，默认均关；换书重置为关）
- Switch 行 1：`强制重标注` + 说明 11 dim `忽略已有情绪稿，所选章节全部重新标注（仅「一键 / 仅标注情绪」生效）`；开启时本行左侧 2px `--warn` 条。
- Switch 行 2：`强制重合成` + 说明 11 dim `忽略已有逐条音频，所选章节全部重新合成（仅「一键 / 仅合成语音」生效）`；开启时同样标 `--warn`。
- 语义映射（对照后端）：`auto` → `{formats, chapters, force_script: forceScript, force_tts: forceTts}`；`script` → `{chapters, force: forceScript}`；`tts` → `{chapters, force: forceTts}`；`mux` → `{formats, chapters}`（两个 Switch 对封装无效，说明中已写明）；单行「重新标注 / 重新合成」始终 `force:true`（与这两个 Switch 无关）。
- 触发任务且对应 Switch 开启时弹 `ConfirmDialog`（文案见 3.5.17）；`mux` 不因 Switch 弹确认。

**A-4 朗读设置**
- `音色`：`Serena · 温暖柔和的女声`（只读；从 `ov.voices` 按 `book.voice` 查 `label`，title 可含 `gender`）；右侧 Badge `全书统一`（neutral，高 18）；无下拉、无更改入口。
- `种子`：当前值等宽 13 `--text-hi`（如 `123456`）+ Badge `自选`（seed 色）/ `默认`（neutral）；第二行 11 dim `默认 {default_seed} · 引擎 {engine}`；读取中显示 `读取中…`，失败显示 `读取失败 · 点击重试`；右侧 `试听 / 更换种子` secondary sm（高 26，图标 `headphones`）→ `openSeedModal()`；`seedInfo` 返回后局部刷新本区（`refreshSeedInfo` 调用 `renderBatchSettings()`）。
- `预生成后`：stepper（宽 96：`−` 24 + input 48×26 居中 + `+` 24，1px `--line` 边框 2px 圆角，整体高 28）+ 11 dim `条` + hint `前 3 条提前放内存，其余只提前生成落盘`；与状态栏 stepper 共用同一 `setPrefetchAhead()` 和 `P.ahead`，任一处修改两处同步；输入校验 1–99999 整数，越界夹取并 toast。
- `封装环境`：LED + 文本：`ffmpeg 可用`（实心 ok，title `ov.ffmpeg 路径`）/ `ffmpeg 未找到`（叉 err，title `未检测到 ffmpeg，封装功能不可用`）；`ov.ffmpeg_ok === undefined` 显示空心 dim `未知`。`ffmpeg_ok === false` 时不禁用按钮（仍可执行标注 / 语音），但点击 `auto` 或 `mux` 时先校验：toast `未检测到 ffmpeg，无法封装` 并阻止提交；`script` / `tts` 不受影响。

**A-5 任务按钮**
- 顶部（仅 `S.ov.job && status==='running'`）：`--warn-soft` 条（左 2px warn）`有任务正在运行（{kind_label}）；结束后可再次发起，或到右侧控制台暂停 / 停止。`
- 主按钮：`批量生成有声书` primary lg（高 32，占满宽，图标 `zap`）；副说明 11 dim `标注情绪 → 切换模型 → 语音合成 → 封装成品`（`AUTO_STEPS` 顺序，来自 `pipeline.AUTO_STEPS`）。
- 三个单步按钮一行（`display:grid; grid-template-columns:repeat(3,1fr); gap:4`；secondary sm 高 28；图标 14）：`仅标注情绪`（`edit`）/ `仅合成语音`（`waveform`）/ `仅封装成品`（`package`）。
- 禁用规则：`S.ov.job` 存在且 `status==='running'`（含 `stopping`）→ 全部禁用，title `有任务正在运行`；格式为空 → 全部禁用，title `请先选择输出格式`；否则可用（空范围 / ffmpeg 缺失在点击时校验提示）。
- 点击行为（`runAutoFlow` / `runStepFlow(kind)`）：
  1. 若格式为空 → 聚焦 A-2 提示条 + toast `请至少选择一种输出格式`（按钮已禁用时不会触发）；范围为空 → toast 旧文案 `请先在章节列表里勾选要处理的章节` + 聚焦 A-1 警告条；`kind==='mux'` 或 `auto` 且 `ov.ffmpeg_ok===false` → toast `未检测到 ffmpeg，无法封装`。
  2. 需要确认时弹 ConfirmDialog（表见 3.5.17）：`auto` 且任一 force 开启；`script` 且 `forceScript`；`tts` 且 `forceTts`；`mux` 无。取消则停在原界面。
  3. 确认（或无需确认）→ `startJob`：先 `stopPlay(false)` 停朗读再发起 POST；按钮进入 loading（`提交中…`，直到 `startJob` 返回 / 下一次轮询看到任务）；失败 toast 并恢复按钮。
  4. 请求体：`auto` → `{formats, chapters, force_script, force_tts}`（`chapters`：全选 `null`，否则升序数组）；`script` → `{chapters, force: forceScript}`；`tts` → `{chapters, force: forceTts}`；`mux` → `{formats, chapters}`。**不再向 `/script`、`/tts` 发送被忽略的 `formats` 字段**。

##### B. 右栏「任务控制台」Panel

**Panel 标题栏（32，`--bg-panel-2`，底 1px `--line`，左 2px `--accent` 活动条当有运行任务时）**：`任务控制台` 13/600 + 若有任务：状态 LED + `{kind_label}` 12 dim；`spacer`；有任务时 `查看运行日志` ghost sm（图标 `terminal`）→ `switchTab('logs'); loadLog('job')`。

**内容（padding 12，flex 1，overflow-y auto，纵向 gap 12）；用签名比较（`renderJob` 的 `jobHtmlSig` 思路）避免无变化重绘；`pointerdown → pointerup/pointercancel` 全局按住保护逻辑保留并覆盖整个控制台 + JobBar**

- **无任务空态**：`EmptyState`（图标 `sliders` 32，标题 `当前没有任务`，说明 `在左侧选择范围与参数后开始批量生成，或执行单步任务`）；若 `S.ov` 尚未返回显示 Skeleton 两条。
- **任务头行**：左：`{kind_label}` h3 13/600 + 书名（解析规则：`job.book_id === S.bid` → `S.book.meta.title`；否则若 `S.jobBooks[job.book_id]` 已缓存 → 该标题；否则若任务刚开始且未知，可异步 `GET /api/book/{book_id}` 一次并写缓存（失败忽略，不阻塞渲染）；查不到显示 `其他书籍 · {book_id 前 6 位}…`（title 全称））；+ 状态 Badge：
  - `running` → LED 实心 warn 脉冲 + `运行中`；`paused` → 实心 warn 不脉冲 + `已暂停`；`stopping` → 环形 warn + `停止中…`；`done` → 实心 ok + `已完成`；`error` → 叉 err + `出错`；`stopped` → 空心 dim + `已停止`；其它 → 空心 + 状态原文。
  - 右：按钮组（gap 4）：`暂停` / `继续` secondary sm 高 26（图标 `pause` / `play`；仅在 `running && !stopping` 显示暂停，`paused` 显示继续；`jobAction('pause'|'resume')`，请求中按钮 loading 禁用，成功后不即时伪造状态，等下一轮轮询；`count===1` 的瞬时任务可能暂停无效，保持后端行为）；`停止` danger sm 高 26（图标 `stop`；仅在 running/paused 显示；`jobAction('stop')` 成功 toast `已发出停止指令，正在停止…`；请求中 loading 禁用）；所有按钮禁用/隐藏规则以 `job.status` 与 `stopping` 为准。
- **消息行**：`job.message || job.phase || '—'` 12px `--text`，两行截断（`-webkit-line-clamp:2`），title 完整；`aria-live="polite"`（仅消息变化时更新）。
- **步骤流水线**（仅 `job.steps?.length`）：`.nr-steps`（横向 flex wrap，gap 8；每步 `.nr-step` 内联：LED 6/8 + 步骤名 12/600 + `detail` 11 dim 单行省略 max-width 160px，title 完整）：
  - `pending` → 空心 dim；`running` → 环形 warn 旋转；`done` → 实心 ok（可加 check）；`error` → 叉 err；`skipped` → 空心 dim + 删除线文字 `已跳过`；`stopped` → 空心 dim + `已停止`；未知 → 空心。
  - 步骤间用 `›` 图标 12 `--text-mute`（不换行处）。
- **进度**：`Progress` 6px 占满宽 + 右侧百分比等宽 13 `--text-hi`（`unit_n ? round(unit_i/unit_n*100) : (status==='done'?100:0)`）；`aria-valuenow`；运行中填充 `--accent`，`done` 填充 `--ok`；无 `unit_n` 时条宽 0 但显示百分比 `—`? 保持统一：`unit_n ? pct% : (done?100%:'—')`，`aria-valuetext` 同步；无进度条时用 indeterminate 2px 线仅当 running 且无 unit_n。
- **元信息（KeyValue 两列网格，label 88px，行高 24；每一项不存在时显示 `—`）**：
  - `当前步骤`：`phase`
  - `章节`：`chapter_i}/{chapter_n} · {chapter_title}`（`chapter_n` 为 0 时 `—`；跨书任务的标题来自快照）
  - `{unit_name || '当前项'}`：`{unit_i}/{unit_n}`（仅 `unit_n` 存在）
  - `本章进度`：`{ch_unit_i}/{ch_unit_n}`（`ch_unit_n` 存在且有值时才显示，否则 `—`）
  - `已用`：`fmtDur(elapsed_s)`
  - `预计剩余`：`eta_s != null ? fmtDur(eta_s) : '—'`
  - `速度`：`speed` 有才显示（否则 `—` 可省略整行）
  - `开始`：`started`（epoch 秒/毫秒按后端返回格式判断：`started > 1e12 ? started : started*1000`）→ 本地 `HH:MM:SS`；无则 `—`
  - `状态`：`paused ? '已暂停' : stopping ? '停止中…' : status`
- **错误块**（`job.error`）：`--err-soft` 底 + 左 2px `--err` 条 + padding 8 10 + 12px/1.5 `--text-hi`（可选中复制、`word-break:break-word`，多行完整显示，不只一行）；仅在 error 非空时渲染。
- **任务日志（LogConsole，高 180px）**：小标题行（h3 13/600 `任务日志` + micro `最新在上` + `spacer` + `第 {logs.length} 行`）；`<pre>` 高 180，`--bg-inset`，1px `--line-faint`，2px 圆角，等宽 12/1.65，行号默认关闭（此处为实时滚动流，保持纯文本 + 最新在上）；内容取 `job.logs.slice().reverse()` 经 `zhAppLogLine` 中文化，逐行 `span` 包裹；滚动保持旧逻辑：原本 `scrollTop<=4` → 跟随最新（0）；否则保持原 `scrollTop`；内容签名不变不写 DOM。
- **参数摘要（KeyValue 两列）**：`范围`：`params.chapters == null ? '全部章节' : key 存在 ? \`${params.chapters.length} 章\``（无 params 显示 `—`）；`格式`：`formats` 空或缺失 `—`，否则 `M4B + MP3` 等；`强制重标注`：`params.force ? '是' : '否'`；`强制重合成`：`params.force_tts ? '是' : '否'`（`params` 缺失整块显示 `—`）。
- **结果摘要（仅 `job.result` 非空时）**：按 `kind` 渲染（字段结构见 `pipeline.py:82-114, 572, 636-649`）：
  - `script`：完成章节 `chapters_done`、块数 `blocks`、字数 `chars`、用时 `fmtDur(seconds)`、跳过章节 `skipped`（>0 时 warn 字）。
  - `tts`：完成章节 `chapters_done`、条目 `lines`、音色 `voice`（查 `voices` label 或原值）、用时 `fmtDur(seconds)`、跳过 `skipped`。
  - `mux`：`outputs` 为数组 `[{format,file,bytes,duration_s?,chapters?}]`：每项一行 `format.toUpperCase() · fmtSize(bytes)` + `DownloadChip`（链接 `/api/book/{bid}/output/{format}`，title 文件名）；`assembled > 0` 显示 `补拼章节 {assembled} 章`。
  - `auto`：`result` 为 `{script?, tts?, mux?, outputs?}`：`script / tts / mux` 三段分别按上述对应格式压成摘要行（如 `情绪标注：12 章 / 480 块 / 2.1 万字 / 用时 3 分 20 秒`、`语音合成：12 章 / 480 条 / 音色 Serena / 用时 11 分`、`封装：2 个成品：M4B 成品 …、MP3 成品 …`；阶段缺失显示 `未执行` dim），`outputs` 列表渲染 DownloadChip；可参考后端 `_task_result_zh()` 的同一口径生成中文摘要，不只渲染原始 JSON。
  - 结果区右侧可加提示 11 dim `详细产物见书头下载与已合成目录`。
- **状态保留策略**：控制台保持 `S.ov.job` 最近一次任务（运行、完成、出错、停止都展示，直到下一次任务覆盖或刷新页面后 overview 仍返回最近任务——后端行为保持）；没有「收起」按钮（去掉 v1.0 的该设计），避免与 8s JobBar 逻辑混淆。

---

#### 3.5.11 全局任务条 JobBar（高 32px，`--bg-panel-2` 底，底边 1px `--line`，左 2px `--warn` 活动条（运行中）/ `--ok`（完成）/ `--err`（出错），padding 0 8，flex，gap 8，z 20）

**显示条件**：`S.ov.job` 存在 且 `S.tab !== 'batch'` 且（`job.status === 'running'` 或 `Date.now() <= S.jobBar.showUntil`）。位于 TabStrip 与内容区之间（不覆盖内容，作为工作区 flex 列的一行）。

**完成保留 8 秒逻辑**（新增）：
- `S.jobBar = { key: '', showUntil: 0, seen: false }`。
- 每轮 `renderJobBar(job)`：
  - 任务 `status === 'running'`（含 paused / stopping）：显示；`showUntil = 0`；记录 `jobBar.key = keyOf(job)`（`${kind}|${book_id}|${started}|${ended ?? ''}`）。
  - 任务从 running → 非 running（done/error/stopped）：轮询跃迁处理处（与 toast / 刷新联动同一分支）设置 `showUntil = Date.now() + 8000`，`jobBar.key = keyOf(job)`。
  - 页面首次加载就看到非 running 任务：`key` 与 `jobBar.key` 不同时视为「刚看到」→ 显示并 `showUntil = Date.now() + 8000`（避免常驻占位）；到期后隐藏。
  - 同一非 running 任务轮询刷新但 `key` 相同：超过 `showUntil` 即隐藏，不再反复显示；新任务开始时 `key` 变化且 running → 重新显示。
  - 在批量制作页签：不渲染 JobBar，但 `jobBar.key/showUntil` 照常维护（从其它页签切回时若仍在 8 秒内可再次出现，超过则不出现）。
- 8 秒到期由轮询（1.2s 间隔）触发重渲染隐藏；无需独立定时器；若 8 秒期间用户切页签等下一轮最多 1.2s 内隐藏。

**内容（单行，不换行，溢出省略）**：
- LED（6/8px：运行实心 warn 脉冲、暂停实心 warn、停止中环形、完成实心 ok、出错叉 err、停止空心 dim）+ `{kind_label}` 12/600 + `·` + 书名（同控制台解析；跨书查不到显示 `其他书籍 · 短 id`；书名 max-width 160px 省略）+ `·` + `章节 {chapter_i}/{chapter_n}`（有 `chapter_n` 才显示，否则显示 `{phase}` 省略）+ `Progress`（flex:1 max-width 200px，高 4，`--accent`；done `--ok`）+ `{pct}%` 等宽 12 + 右侧按钮组：`暂停 / 继续` IconButton 24（图标 `pause/play`，aria-label）、`停止` IconButton 24（图标 `stop`，danger ghost，aria-label）、`详情` ghost sm 高 24（文字；点击 `switchTab('batch')`；`title="查看任务控制台"`）。
- 按钮可见性规则同控制台（仅 running 显示暂停、paused 显示继续、只有 running/paused 显示停止）；按钮点击 `jobAction` 并带 loading 禁用；**按住按钮不重绘保护**：整个 `#jobBar` 复用 `jobPointerDown` 逻辑（pointerdown 记录目标、置 `jobPointerDown=true`；pointerup/pointercancel 后若 `jobPendingRender` 则补一致渲染；按钮用 `onpointerdown` 阻止事件不必要，保持旧实现语义）；`aria-live="polite"` 仅给百分比 / 状态。

---

#### 3.5.12 运行日志页签（Panel 占满工作区；`--bg-panel`，纵向 flex）

**Panel 标题栏（32，`--bg-panel-2`，底 1px `--line`，左 2px `--accent` 活动条，padding 0 8，flex，gap 4）**
- 左：`运行日志` 13/600。
- 中（源 Tab，紧凑 TabStrip 高 26，`role="tablist"`，`aria-label="日志来源"`）：四个标签等宽 12：`任务`（job）、`应用`（app）、`标注模型`（llm）、`语音服务`（tts）；未选中 `--text-dim` hover `--bg-raised`；选中顶部 2px `--accent` 线 + `--bg-panel` 底 + `--text-hi`；`title` 写全称 `任务日志 / 应用日志 / 标注模型日志 / 语音服务日志`；点击 `switchLogSource(src)`：`S.logSrc = src`；`S.search`? 无关；`loadLog(src)`（非 silent）；立即更新 Tab 选中态；`S.logView` 不持久化（维持旧行为：`S.logSrc` 可保留上次所选直到刷新）。
- 右（`spacer` 后；均为工具栏控件，始终显示）：状态小字（`≥1200` 显示，11 dim：`自动刷新中` / `已暂停` / `自动滚动已关闭` / `窗口后台已暂停`）+ `回到最新` ghost sm（高 26，图标 `arrow-up`；`#logText.scrollTop > 4` 时启用，否则禁用；点击 `logText.scrollTop=0; loadLog(src, true)`）+ `自动滚动` 文字 11 dim + Switch（28×16，`aria-label="自动滚动与自动刷新"`，`aria-checked`，默认开 `S.logAuto=true`）+ `刷新` IconButton 24（`refresh`，`aria-label="刷新日志"`，`loadLog(src)`，请求中旋转禁用）。

**Path 行（高 28，padding 0 12，底 1px `--line-faint`，flex，gap 4）**
- 左：`terminal` 图标 12 dim + 路径文本等宽 11 `--text-dim` 单行省略（`title` 完整）：
  - `job`：`任务日志 · 最新在上 · 当前任务 {kind_label}（{status}）` 或 `任务日志 · 最新在上`（无任务）；
  - 其它：`r.path || '日志路径未知'` + 11 dim 后缀 `（引擎日志已自动译成中文；原始英文仍在日志文件）`（仅 llm/tts；app 为 `（原始日志）` 可省）。
- 复制 IconButton 24（仅当有真实路径可复制；点击写剪贴板，toast `已复制日志路径` / `复制失败`）。
- 右：自动刷新状态提示（由 `logRefreshState()` 计算，每次轮询/滚动/切换后更新）：
  - `viewingLogs()` 为真：LED 6 实心 ok + `自动刷新中` 11 dim；
  - `S.logAuto===false`：LED 空心 dim + `自动滚动已关闭`；
  - 非顶部：LED 实心 warn + `已暂停（回到顶部恢复）`；
  - 页面不可见：LED 空心 dim + `窗口后台已暂停`；
  - 无源：`—`。
  - title 解释「每 ≥1.5 秒刷新；需同时满足：在本页签、有日志源、面板可见、窗口可见、在顶部、自动滚动开启」。

**日志正文区（`#logTextWrap` flex 1，`position:relative`，`--bg-inset` 底）**
- 加载中（首次 / 手动刷新 / 切源）：顶部 2px indeterminate 进度条（浅 accent）+ 保留旧文本与滚动位置直到新文本到达（切源先清空显示 Skeleton 3 行，≥300ms）。
- 错误（非 silent，如手动刷新 / 切源失败）：错误块居中（图标 `alert-triangle` 24 err、标题 13 `日志加载失败`、说明 12 dim `{err}`、`重试` secondary sm）替换正文；静默自动刷新失败保持旧内容，不弹错。
- 空：`EmptyState` 文案按旧：`（当前没有任务日志）`（job 无任务或无日志）/`（暂无日志）`/`（还没有日志）`（服务端返回），居中 12 dim。
- 正文 `pre#logText.nr-log`：`margin:0; padding:8 12; overflow:auto; height:100%; background:var(--bg-inset); font:12px/1.65 var(--font-ui); color:var(--text); white-space:pre-wrap; word-break:break-word; tab-size:2;`
  - 每一行包 `<span class="nr-log__line">`（样式 `display:block; position:relative; padding-left:36px; border-left:2px solid transparent;`）；行号由 CSS counter 生成：`.nr-log{counter-reset:ln}` `.nr-log__line::before{counter-increment:ln; content:counter(ln); position:absolute; left:0; width:28px; text-align:right; color:var(--text-mute); user-select:none;}` → 行号不进入 `textContent` 与复制内容；复制到的仍是纯日志文本。行号显示是默认行为（「可选」指可作为常量 `SHOW_LINE_NO` 开关；任务日志 `job` 也按行编号）。
  - 级别左条：对每行匹配规则（对已中文化后的文本）：错误 `/错误|失败|异常|Traceback|Exception|\bERROR\b|\[错误\]/` → `border-left-color:var(--err); color:var(--text-hi)`；警告 `/警告|\bWARN(ING)?\b|\[警告\]/` → `border-left-color:var(--warn)`；普通行 `--text`。左侧 padding 36 保持行号；左条 2px 画在行上（不是整块 pre）。
  - 内容不变不写 DOM：比较新旧完整文本（含空态文案）；相同直接返回；不同才构建 `span` 片段并替换；替换前记录 `scrollTop`，若旧 `scrollTop<=4` 则新 `scrollTop=0`（最新在上），否则恢复旧值（拉旧行时不被拉回顶部）。`zhAppLogLine` 逐行翻译后合并再比较，避免翻译抖动。
  - 滚动监听（`scroll` 事件 rAF）：更新 `S.logAtTop = logText.scrollTop<=4`、回到最新按钮禁用态、状态提示；无 `viewingLogs` 变化时不发请求。
- 悬浮按钮（可选辅助，右下角 12px）：仅当不在顶部时显示 `↑ 回到最新`（secondary sm 高 26，图标 `arrow-up`），点击等同工具栏按钮；它跟随 `#logTextWrap` 定位，不遮挡文字（`position:absolute; right:12; bottom:12`），滚动到顶即隐藏。

**数据与自动刷新（保持旧语义）**
- 源与接口：`job` → `S.ov.job ? S.ov.job.logs.slice().reverse().map(zhAppLogLine) : []`；`app` → `GET /api/logs/source?src=app&lines=300` → `r.text.split('\n').map(zhAppLogLine)`；`llm/tts` → 同接口，`r.text.split('\n')`，仅当 `!r.zh` 才逐行 `zhEngineLine` 兜底；`S.logPath = r.path`。
- `loadLog(src, silent=false)`：`S.logPullAt = Date.now()`；`S.logAtTop` 缓存；请求 token（`S.logToken`）防止慢请求覆盖新源；成功更新正文 / 路径 / 状态；失败 silent 则忽略，非 silent 显示错误块并 toast? 不 toast，错误块即可，保持旧行为「错误时 setLogText(e.message)」→ 改为错误块。
- `viewingLogs()`：**六个条件**（旧 5 条 + 自动滚动开关）：① `S.tab==='logs'` ② `!!S.logSrc` ③ `#panelLogs` 存在、`style.display!=='none'` 且 `clientHeight>0` ④ `document.visibilityState==='visible'` ⑤ `#logText` 不存在或 `scrollTop<=4` ⑥ `S.logAuto !== false`。
- 轮询中：`if (viewingLogs() && Date.now() - (S.logPullAt||0) >= 1500) loadLog(S.logSrc, true)`（原逻辑）；`loadLog` 内同步 `S.logPullAt`，所以实际刷新间隔 ≥1.5s 且受 1.2s 轮询节拍限制（实际约 1.5–2.7s 一次；保持旧行为）。
- 切到 `logs` 页签时 `switchTab`：若 `S.logSrc` 为空默认 `'job'`；`loadLog(S.logSrc)`；切离页签时自动刷新条件自动失效（`S.tab!=='logs'`）。
- `S.logAuto` 关闭：不影响手动刷新 / 切源 / 回到最新（都主动调用 loadLog）；重新打开：若在顶部立即 `loadLog(src, true)`。
- 中文化保留原有 `zhAppLogLine/zhEngineLine/zhLlamaBody/zhSpeechLine` 全部规则与输出文案，只以 `span` 行渲染；不得在显示层改写原始日志文件。

---

#### 3.5.13 底部状态栏 StatusBar（高 44px，整宽，`--bg-panel-2` 底，顶部 1px `--line`，z 30，flex，align-items:stretch）

**布局（桌面，单行）**：`[播放][停止] │ [当前条目 + 进度 + 状态] │ [定位] │ [预生成 − N +] │ [任务摘要] │ …spacer… │ [● LLM 就绪] [● TTS 未启动] [● 心跳]`
每段 `padding:0 8`，段间 `border-left:1px solid var(--line)`；首段左 padding 4；所有数字等宽；段内垂直居中。

**段 1：播放控制（padding 0 6，gap 4）**
- `#btnPlay`：32×32、2px 圆角、primary 实心 `--accent` 底 + `--on-accent` 图标（`play` / 暂停中 `pause`）；图标 14；无文字，`aria-label` 跟随状态：`继续播放` / `暂停朗读` / `开始朗读` / `继续朗读`；`title` 同文案 + 若任务拦截说明 `有任务正在运行，等它结束或先停止再朗读`。
  - 行为 `togglePlay()`（不经 `continueListening` 的 `force` 路径）；任务运行中且 `job.kind !== 'tts'` 时 `disabled`（`applyJobState`），样式 `opacity:.45`；`tts` 任务运行中可点。
  - loading 态：当播放尚未产出首条（`P.playing && !P.audio` 或 `playStatus==='准备中…'`）时图标可换成 14px spinner（保尺寸不跳动）。
- `#btnStop`（旧 `#btnPlayStop`）：28×28 secondary（`--bg-raised` 底 + 1px `--line-strong` 边框 + `stop` 图标 14），`aria-label="停止朗读"`；无播放会话时禁用；`stopPlay()`。

**段 2：当前条目与状态（flex:1，min-width:0，padding 0 12，gap 8）**
- 当前信息 `#playInfo`（单行，等宽 12，flex:1 min-width:0 省略）：
  - 未播放无断点：`从第 1 条开始朗读`（`--text-dim`）。
  - 未播放有断点：`上次听到：第 {ch} 章 · 第 {li}/{total} 条`（`--text-dim`；无条目数时 `上次听到：第 {ch} 章 · 第 {n} 条`）。
  - 播放中队列模式：`所选 {N} 条 · 第 {i}/{N} 条 ｜ 第 {ch} 章《{title}》第 {li}/{total} 条`（前半 `--accent-2`，后半 `--text`；这是一个 span 内用两个子 span）。
  - 播放中普通模式：`第 {ch} 章《{title}》 · 第 {li}/{total} 条`（章标题可省略，但 title 全称）。
  - 保持原 `updatePlayInfo()` 的文案来源（`chapter` 标题查 `S.book` / `S.readChapter`；队列信息来自 `P.queue`）。
- 播放进度（`Progress` 72×4，flex:none，aria）：有队列 → `(queueIdx+1)/queue.length`，否则播放中 / 暂停中 → `(P.line + 1) / chapter.lines总数`（总数查 `_chMap` 或 `chapter.lines` 数组长度；未知则 `0`）；未播放有断点 → 断点比例（`progress.line+1 / 该章 lines`，填充 `--line-strong` 而非 accent-2，表示历史）；无 → 0 隐藏或显示空轨；**填充色 = `--accent-2`**（播放 / 暂停）。
- 状态 `#playStatus`（等宽 12，`white-space:nowrap`，不带圆角底）：
  - `''`（空闲不占位，但保留 min-width 0）；
  - `准备中…`（`--text-dim`）；
  - `正在合成这一条…`（`--warn` 字；不加 LED，文字本身已说明状态）；
  - `朗读中 · 已备好 {n} 条`（`--accent-2` 字；`n = readyAheadCount()`，为 0 时只显示 `朗读中`；这是风格定义的示例文案）；
  - `已暂停 · 已备好 {n} 条` / `已暂停`（`--warn` 字）；
  - `出错：{msg}`（`--err` 字；保留到下轮开始 / 停止）；
  - `网页服务重启中，自动重连…`（`--warn` 字）；
  - 其它中间态（读取已生成音频… 等）沿用旧 `setPlayStatus` 文案并映射颜色：普通 `--text-dim`。
  - `aria-live="polite"` 放在状态 span；`title` = 完整状态 + 当前条目。

**段 3：定位（padding 0 4）**
- `#btnLocate` IconButton 28（`locate` 图标 14，ghost；`aria-label="定位到正文当前条目"`，title `切到阅读页并定位当前朗读条目`）；无播放会话（`!P.playing && !P.paused`）时 `disabled`；点击：`if (S.tab!=='read') switchTab('read')` → 若 `S.readIdx !== P.chapter` 则 `readChapter(P.chapter)`（加载完成后）→ `highlightPlaying(true)`（滚动到当前条居中 / nearest；`prefers-reduced-motion` 时 `behavior:'auto'`）。

**段 4：预生成 stepper（宽 96 控件 + 前置标签；padding 0 8，gap 4）**
- 标签 `预生成` 11 dim（`≤1200` 隐藏文字仅保留 title / aria-label，控件仍带 `aria-label="预生成后条数"`）。
- 组 `.nr-stepper`：宽 96、高 28、1px `--line` 边框、2px 圆角、`--bg-inset` 底，flex：`−` IconButton 24（`minus`，`aria-label="减少 1 条"`；值 ≤1 禁用）、`input[type=number]`（宽 48、高 26、居中、等宽 13、无边框、`--bg-inset` 底、`min=1 max=99999 step=1`、`inputmode=numeric`）、`+` IconButton 24（`plus`，`aria-label="增加 1 条"`；值 ≥99999 禁用）。
- 行为：点击 ± → `setPrefetchAhead(P.ahead ± 1)`；输入 `change` / Enter / blur → `setPrefetchAhead(el.value)`；`setPrefetchAhead(n)`：`Math.max(1, Math.min(99999, Math.round(Number(n)||3)))` → 与当前相同则不提示、直接回填；否则写 `P.ahead`、`localStorage['nr_lite_prefetch_ahead']`、同步批量制作 stepper 与检查器；新值立即对预取循环生效（`prefetchLoop` 每步读 `P.ahead`）；toast `预生成条数已改为 {n}：前 {min(HOT_KEEP, n)} 条放内存秒播，后面的边播边提前生成到磁盘缓存`；title 同说明；非法输入回填当前值不写存储。
- 宽度合计：label ~33 + 4 + 96 = 133（≤1200 仅 96）。

**段 5：任务摘要（padding 0 8；可点击按钮 ghost sm 高 28，`aria-label` 完整）**
- 无任务：`任务 空闲`（11 dim，不可点击，无 LED）。
- 有任务（运行 / 暂停 / 停止中）：LED 8（按状态）+ `{kind_label} {pct}%` 等宽 12（`pct` 计算同任务控制台；非 running 的 paused 加 `· 已暂停`；stopping 加 `· 停止中`）；点击 `switchTab('batch')`，title `查看任务控制台`。
- 有任务已完成 / 出错 / 停止（控制台仍展示最近任务时）：LED + `{kind_label} 已完成` / `{kind_label} 出错` / `{kind_label} 已停止`；点击同样切批量制作；一旦 JobBar 8 秒隐藏后，状态栏任务摘要保留最近任务（直到下次任务或刷新后 overview 返回新对象）；如希望更干净：非 running 任务在 8 秒后摘要改为 `任务 空闲`（**决策：采用与 JobBar 一致的 8 秒保留，8 秒后状态栏显示 `任务 空闲`，但批量制作控制台仍展示最近任务**）。
- 文案溢出：kind_label 最长 4 字（标注情绪/合成语音/封装音频/一键朗读）+ 百分比，≤120px，不截断。

**段 6：右侧三灯（padding 0 8 0 4，gap 8，`margin-left:auto`，按钮 ghost 高 28 padding 0 4）**
- `● LLM {状态}`：LED 8 形状按 3.3.6；文字 `LLM` 12/500 + 状态词 11 dim（`就绪 / 未启动 / 加载中 / 出错`，出错 `--err`）；点击打开 LLM 服务 Popover（锚定在状态栏上方，`openSvcPopover('llm', anchor, 'above')`）；`aria-label` 完整。
- `● TTS {状态}`：文字 `TTS`；同上，打开 TTS Popover；`≤1200` 时文字可缩短为 `LLM` / `TTS` + 状态词保留（状态词是文字冗余不可隐藏；最多省略为 `就绪` 用 11px）。
- `● 心跳`：LED：`Date.now() - (S.lastOvAt||0) < 5000` → 实心 ok + `心跳` 11 dim；否则叉 err + `重连中`；不可点击；`title = 最近一次轮询成功：{HH:MM:SS}` 或 `尚未连接`；`aria-label` 同。
- 三灯整体宽度约 230px；1366 宽下总宽估算：播放 70 + 当前条目弹性 ≥ 260 + 定位 36 + 预生成 133 + 任务 150 + 三灯 230 = 879 + 弹性条目，**1366 可完整显示**；≤1200 隐藏预生成文字标签（−33）与部分 padding；≤900 换两行（见 3.7）。

**播放状态 → 状态栏映射（保留旧交互，仅换展示）**

| 场景 | `#playInfo` | `#playStatus` | 主按钮图标 | 进度条 |
|---|---|---|---|---|
| 未播放、无断点 | `从第 1 条开始朗读` dim | 空 | play（aria `开始朗读`） | 0 隐藏 |
| 未播放、有断点 | `上次听到：第 ch 章 · 第 li/total 条` dim | 空 | play（aria `继续朗读`） | 断点比例 dim（--line-strong） |
| 开始播放、首条准备中 | 播放位置（普通 / 队列） | `准备中…` dim | spinner / pause 可点暂停 | 当前条 / 总数（--accent-2） |
| 当前条需现场合成 | 同上 | `正在合成这一条…` warn | pause | 同上 |
| 读取已落盘 / 缓存音频 | 同上 | `读取已生成音频…` dim | pause | 同上 |
| 正常朗读 | 普通 / 队列格式（--accent-2 + --text） | `朗读中 · 已备好 N 条`（N=0 则 `朗读中`）accent-2 | pause | 当前条（队列按队列序号） |
| 暂停 | 同上 | `已暂停 · 已备好 N 条` / `已暂停` warn | play（aria `继续播放`） | 保持 |
| 任务拦截（非 tts 任务运行中） | 同上 | 保持 | 禁用（title 说明） | 保持 |
| 队列播完 / 到书末 | 回落到停止后的断点文案 | 空（toast 由播放循环发） | play | 断点比例 |
| 服务重启重试 | 同上 | `网页服务重启中，自动重连…` warn | pause | 保持 |
| 播放出错 | 同上 | `出错：{msg}` err（保留） | play（下次可重试） | 保持 / 0 |

**保留逻辑**：`togglePlay`、`stopPlay`、`updatePlayInfo`、`setPlayStatus`、`applyJobState` 的禁用判断、队列 / 普通续播、断点写入、预取计数全部沿用 1.7；只替换 DOM 结构、类名与样式。状态栏重建不频繁：仅文字 / 图标 / 进度 / 禁用态变化时改对应节点。

---

#### 3.5.14 编辑情绪稿弹窗 Edit Script Dialog（`Dialog`，宽 `min(1060px,94vw)`，高 `min(700px,88vh)`）

**标题栏（36）**：左 `编辑情绪稿 · 第 {idx} 章 {title}`（h3 13/600，书名/章名过长省略，title 全称）+ `{chars} 字` 11 dim；右关闭 IconButton 24（`x`，`aria-label="关闭编辑情绪稿"`）。

**内容区（padding 16，flex column，min-height 0）**

1. **说明 + 六族色图例行**（高 28，gap 8，flex，wrap）：左 12 dim `每一行是一条朗读条目：文本逐字保留，情绪决定这一句的念法`；右侧六族色提示（6 个小项：6px 实心色点 + 11px 名称 + 人数，颜色取中性灰/`--seed`/`--ok`/`--info`/`--err`/`--warn`：`中性` `柔` `喜` `悲` `怒` `紧`），`title` 说明「词表外情绪以虚线框显示，不会阻断保存；后端仅清洗标点并截断到 6 字、空值回退默认」；图例在表格上方常驻（弹窗宽 ≥900 单行，窄屏 wrap）。
2. **编辑表格（DataGrid 变体，表头 28 sticky `--bg-panel-2`，行高最小 32 自适应）**：

| # | 列 | 宽 | 内容 / 行为 |
|---|---|---|---|
| 1 | `#` | 40 | 序号等宽 11 dim 居中（`i+1`） |
| 2 | `朗读文本` | auto（min 360） | `<textarea class="nr-edit__text" rows="1">` 值绑定 `S.edit.lines[i].text`；**auto-grow**：`input` 时先 `height:auto` 再 `height=scrollHeight+'px'`（最小 32、最大约 180px 后内部滚动）；背景 `--bg-inset`、1px `--line`、2px 圆角、等宽 13/1.55、padding 4 8；聚焦 accent 边框 + 焦点环；`input` 只写 `S.edit.lines[i].text` 并刷新本行字数与合计、置脏；不加 maxlength（交给后端 / 用户自由）；Tab 顺序按行 |
| 3 | `情绪` | 168 | 容器 flex：左 2px 竖色条（按当前词匹配六族色；未知词为虚线边框灰条，实时随输入更新）+ `<input list="emoList" maxlength="24">`（高 28、等宽 12、`aria-label="第 i+1 条情绪"`）；输入 `input` 事件实时匹配并写 `S.edit.lines[i].emotion`、置脏、更新色条，当前族名写入输入 `title`。`<datalist id="emoList">` 保留，首次打开（`ensureEmoList()`）填入全部 68 词；允许自由输入（后端 `_clean_emotion` 去标点截 6 字，空值回退默认 `DEFAULT_EMOTION`）；不阻断保存但未知词色条显示虚线、`title="词表外情绪：后端会保留并截断到 6 字（可能仍不在 68 词表内）"` |
| 4 | 删除 | 40 | IconButton 24 danger ghost（`trash`，`aria-label="删除第 i+1 条"`，title `删除这一条`）：从 `S.edit.lines` 删除第 i 条并重绘表格（草稿在 S 中不丢），置脏；删到 0 条允许（保存时提示至少保留一条）；重绘后焦点移到相邻行的 textarea 或「+ 添加一条」按钮 |

- 行悬停 `--bg-raised`；正在编辑行（`:focus-within`）左 2px `--accent` 条；每行底部 1px `--line-faint`；表格最多高度由弹窗 flex 滚动（内容区 `flex:1; overflow-y:auto`）。

**底部栏（48，顶 1px `--line-faint`，padding 0 16，flex，gap 8，align center）**
- 左：`+ 添加一条` secondary sm 高 28（图标 `plus`）：push `{text:'', emotion: DEFAULT_EMOTION 或 '平静'}`（与旧一致用 `'平静'`），置脏，重绘后聚焦新行 textarea 并滚入视野。
- 中（`spacer`）：`共 {n} 条 · 合计 {m} 字` 等宽 11 dim（实时更新）；`空文本条目保存时忽略` 11 dim；`保存后该章需要重新合成` 11px `--warn`（前后用小圆点分隔，窄屏换行）。
- 右：`取消` secondary sm 高 28；`保存` primary sm 高 28（保存中显示 spinner + `保存中…` 禁用）。

**行为与边界**
- 打开 `openEdit(idx)`：GET `/api/book/{bid}/chapter/{idx}` → 填 `S.edit = {idx, lines: deepCopy(script.lines), dirty:false, saving:false}`；清空错误块；`renderEdit()`；打开 Dialog（后文焦点规则）；初始焦点放到第一条 textarea（光标末尾），无条目则放到「+ 添加一条」。任务进行中仍可打开与阅读，但保存会被后端拒绝（见错误处理）。
- 脏检测：任何 textarea / 情绪 / 增删把 `S.edit.dirty = true`；保存成功后置 false；与初始拷贝比较也可（`JSON.stringify` 快照）。`Ctrl+S`（弹窗打开时拦截，`preventDefault`）→ `saveEdit()`（保存中忽略重复触发）。
- 关闭拦截：`取消` / 右上 `×` / `Esc`：若 `dirty && !saving` → `ConfirmDialog`（标题 `放弃未保存的修改？`，正文 `本章情绪稿的修改尚未保存，关闭后将丢失。`，`okText:'放弃修改'`，danger）→ 确认才 `closeEdit()`；不脏直接关；`saving` 中忽略关闭并 title `正在保存…`；**点遮罩不关闭**。关闭后焦点归还打开前的「编辑情绪稿」按钮（或章节表对应按钮；用 `lastFocus` 记录）。
- 保存 `saveEdit()`：`lines = S.edit.lines.filter(l => l.text.trim())`（空文本忽略）；若 `lines.length===0` → 表格上方 inline 错误条 `至少保留一条朗读条目` + toast `至少保留一条`，聚焦第一卷 textarea，不提交；否则禁用按钮、清错误、POST `/api/book/{bid}/chapter/{idx} {lines}`（只传 `text` 与 `emotion`，文本不 trim 保留原字；后端 `normalize_entries` 处理）；成功：`saving=false; dirty=false; closeEdit(true)`；toast `已保存 {r.lines} 条；该章需要重新合成`（`r.lines` 为后端返回的保存条数整数）；`delete S.readCache[bid:idx]`；`await refreshBook(true)`；若 `S.readIdx===idx && S.tab==='read'` → `readChapter(idx)`；`refreshSynthLibrary(false)` 可选（书目录章节状态变化，旧逻辑任务完成后才刷；手动保存后刷新一次更准，可调用但失败静默）；失败：`saving=false`，在弹窗内容顶部显示 inline 错误条（`--err-soft` + 左 2px err，12px，`保存失败：{err}`，title/文本可选中）+ toast `保存失败：{err}`，弹窗保持打开与草稿；若错误提示包含「任务」→ 追加 11 dim `任务运行中保存会被拒绝，等任务结束后再试`。
- Esc 优先级：ConfirmDialog 打开时 Esc 只关 ConfirmDialog（返回弹窗）；否则按脏规则关编辑弹窗；不冒泡到全局其它处理。
- 无障碍：`role="dialog" aria-modal="true" aria-labelledby="editTitle"`；焦点陷阱循环于弹窗内可聚焦元素；打开前记住 `document.activeElement`，关闭后归还；`datalist` 原生可用键盘操作；错误条 `role="alert"`。

---

#### 3.5.15 种子试听弹窗 Seed Dialog（`Dialog`，宽 `min(880px,94vw)`，高 `min(820px,92vh)`；标题栏 36：`种子试听 · {书名}` + 右侧关闭 IconButton 24）

内容区（padding 16，overflow-y auto，纵向 gap 12）内为**分组 Panel**（每组 1px `--line` 边框、4px 圆角、`--bg-panel`；组标题栏 28px `--bg-panel-2` + 底 1px `--line-faint` + h3 13/600）。底部栏 48px：左 `引擎 {engine} · 音色 {voice}` 11 dim（未知显示 `—`）；右 `关闭` secondary sm 高 28（请求进行中仍可关，关闭后丢弃在途结果，见 stale token）。

**组 1：当前种子**
- 内容（padding 12，flex，gap 12，align center，wrap）：
  - KeyValue 行组：`当前种子`：值 18/600 等宽 `--text-hi`（如 `123456`）+ Badge `自选`（--seed / --seed-soft）或 `默认`（neutral）；`默认种子`：`{default_seed}` 等宽 13；`音色`：`{voice label 或 id}`；`引擎`：`{engine}`；未知显示 `—`；读取中 `读取中…`；失败 `读取失败` + ghost `重试`（重新 `refreshSeedInfo` 并在成功后刷新本组）。
  - 右侧 `spacer`：`恢复默认种子` **danger sm 高 28**（`--err-soft` 底 + `--err` 字 + 40% err 边 + 图标 `rotate-ccw`）；仅 `custom===true` 时可点，否则禁用并 title `当前已是默认种子`。
- 恢复默认：点击 → `ConfirmDialog`：有已合成章节（`S.book.summary.synth_done > 0`）时标题 `恢复默认种子 {default}？`，正文 `自选种子将被清除；本书已合成的 {synth_done} 章音频将全部作废，需要重新合成。`；无已合成章节时正文 `自选种子将被清除，本书将恢复为默认种子 {default}。`；`okText:'恢复默认'`，danger → `resetBookSeed()`：POST `{seed:null}`；成功 `applySeedInfo(res)`（更新本组、批量设置、种子行）+ 若 `res.invalidated` → `refreshBook(true)` + `refreshSynthLibrary(false)`；toast `已恢复默认种子 {default}` 或 `已恢复默认种子 {default}；旧章节合成已作废，重新合成后生效`；失败 toast `恢复默认种子失败：{err}` 并恢复按钮；请求中按钮 loading 禁用。

**组 2：直接设置**
- 内容（padding 12，纵向 gap 8）：
  - 行：`设为` 12 dim + Input（宽 180、高 28、`inputmode="numeric"`、placeholder `0 ~ 2147483647`、`aria-label="输入要设置的种子"`，打开时清空，hint 写 `默认 {default_seed}`）+ `保存为本书种子` secondary sm 高 28（请求中 `保存中…` 禁用）。
  - hint 行 11 dim：`默认 {default_seed}，自选后全书统一按该种子合成；已合成章节会作废，需要重新合成。`
  - inline 错误条（校验失败 / 接口失败时显示，`--err-soft` 左条 err，12px）+ 输入框 invalid 红边（`aria-describedby` 关联）。
- 行为 `setSeedDirect()`：读取输入 trim；非 `/^\d+$/` → inline + toast `种子必须是 0 ~ 2147483647 的整数`；`Number` 非 safe int 或 `<0` 或 `>2147483647` → inline + toast `种子范围 0 ~ 2147483647`；聚焦输入框并标 invalid，不提交；等于当前 `seedInfo.seed` → toast `当前已是该种子` 并返回；否则：若 `S.book.summary.synth_done > 0` → `ConfirmDialog`（标题 `将种子设置为 {n}？`，正文 `本书已合成的 {synth_done} 章音频将全部作废，需要重新合成。`，`okText:'设置种子'`，danger）→ 确认后 `doSetSeed(n)`；无已合成章节则直接 `doSetSeed(n)`：POST `/api/book/{bid}/seed {seed:n}`（请求中禁用）；成功 `applySeedInfo(res)`；清空输入与错误；toast `已选用种子 {n}` 或 `已选用种子 {n}；旧章节合成已作废，重新合成后生效`；若 `res.invalidated` → `refreshBook(true)` + `refreshSynthLibrary(false)`；失败 inline + toast `设置种子失败：{err}`。种子输入在保存成功后保持清空；在种子变更完成后重新渲染「当前种子」组与试听结果的当前 / 默认 Badge。

**组 3：试听**
- 内容（padding 12，纵向 gap 8）：
  - 试听文本：Textarea（`rows=3`、`maxlength=160`、placeholder `粘贴要试听的一句话……`、`aria-label="试听文本"`）；右下角计数 `{len}/160` 等宽 11 dim（达 150 起 `--warn`，160 时 `--err`）；`input` 处理超过 160 的部分截断（防粘贴溢出）并刷新计数与按钮禁用；`trim()` 为空 → 不可试听。
  - 方式行：`方式` 11 dim + `Segmented`（`随机种子` / `指定种子`，`aria-pressed`，默认随机；切换保留两边输入）：
    - 随机模式：`数量` 11 dim + stepper（宽 64：− / 数字 1–6 / +，默认 4） + hint 11 dim `随机抽取 {n} 个种子各合成一次`。
    - 指定模式：Input（flex 1，高 28，placeholder `如 123456,789012`，`aria-label="指定种子列表"`）+ hint 11 dim `最多 6 个，逗号 / 空格分隔`。
  - 操作行：`开始试听` primary sm 高 28（图标 `headphones`；请求中 spinner + `正在合成试听…` 禁用；文本空或超 160 时禁用并 title `请先输入 1~160 字试听文本`）+ 状态行 `#seedStatus`（flex 1，12px，title 完整，`aria-live="polite"`）：
    - 空闲：`用不同采样种子合成同一句，选出音色 / 音高最稳定的一条。` dim
    - 合成中：LED 环 warn 旋转 + `正在合成试听，请稍候（每个种子一次语音合成，最多约 1 分钟）…`（保留原语义，措辞更明确）
    - 完成：LED 实心 ok + `试听完成：{ok 数}/{总数} 个种子 · 引擎 {engine}`
    - 失败：LED 叉 err + `试听失败：{msg}`（`--err` 字；409 任务运行中文案原样显示）
  - inline 错误条（校验失败 / 接口失败时另在按钮上方显示，可选中复制）。
- `runSeedAudition(mode)`：
  1. 清空 `#seedResults`、清空错误、`S.seedAuditionState = 'loading'`、请求中禁用 Segmented 与输入框（防止参数错配）；生成 `token = ++S.seedToken`。
  2. 校验文本：`text = textarea.value.trim()`（与旧逻辑一致，提交去首尾空白后的文本）；`!text` → inline + toast `先粘贴一句要试听的文字`；长度上限 160 由输入框硬限制；加载时清空结果并 `S.seedAuditionState='loading'`；随机模式：`count` 取 1–6 整数夹取（非法值回退 4，同旧逻辑）；指定模式：解析 `/[,\s，;；]+/` 分割非空项：为空 → toast `先填写种子，多个用逗号分隔`；任一项非纯数字 → toast `种子必须是数字`；非 safe int 或越界 → toast `种子范围 0 ~ 2147483647`；去重后超过 6 个 → toast `一次最多试听 6 个种子`；以上校验同时写 inline 错误条并聚焦对应输入。
  3. POST `/api/book/{bid}/seed/audition`，随机 `{text, count}`，指定 `{text, seeds}`。
  4. 响应：若 `token !== S.seedToken` 或弹窗已关闭（`!S.seedState.open`）丢弃；失败 → 状态行失败文案 + inline 错误条（不额外弹 toast）；恢复按钮。成功：`S.seedAuditionState='done'`；`applySeedInfo({seed:res.seed, default_seed:res.default_seed, custom:res.custom, voice:res.voice, engine:res.engine})`（刷新顶栏 / 当前种子组 / 批量朗读设置）；状态行完成文案；渲染结果组；`S.seedText` 不从响应覆盖（保留用户输入）；`ok 数` 统计 `items` 中有 `url` 且无 `error` 的项。
  5. 响应 `items` 为空：结果显示 `没有返回试听音频` 12 dim。
  6. 同一时间只允许一个试听请求（按钮禁用已保证）；关窗后 `S.seedState.open=false`，旧 token 失效；重新打开清空结果 / 状态 / token。

**组 4：试听结果**
- 空态：12 dim `试听结果会显示在这里`（居中，padding 16）。
- 结果列表（每项一行块，padding 8 12，下边 1px `--line-faint`；不套圆角卡片）：
  - 第一行（flex，gap 8，wrap）：`种子 {seed}` 13/600 等宽 `--text-hi`；Badge `当前`（实心 LED 6 ok + `当前使用中`/`当前`，`--ok`/`--ok-soft`）若 `seed === S.seedInfo.seed`；Badge `默认`（neutral）若 `seed === S.seedInfo.default_seed`；meta 11 dim：`{duration_s != null ? duration_s + ' s' : '—'} · 基频 {f0 ?? '—'} Hz`；若 `pitch_ok === false`：Badge `音高越界`（叉 + `--err-soft` + `--err` 字，title `基频偏离本节判定范围，可能存在音色失真`）；`spacer`；`使用此种子` primary sm 高 26（若已是当前种子 → 禁用，文案 `当前使用中`；请求中 loading）。
  - 第二行：`<audio controls preload="metadata" src="{url}">` 宽 100%（`AudioMini`，`color-scheme:dark`）；无 url 则显示失败行。
  - 失败项：`种子 {seed}：合成失败 {error}` 12px `--err` + 左 2px err 条，无 audio 无使用按钮（即使该种子是当前种子，也不显示使用按钮）。
  - 使用此种子 `useSeedFromResult(seed)`：`seed === S.seedInfo.seed` → 忽略；否则若 `S.book.summary.synth_done > 0` → `ConfirmDialog`（标题 `选用种子 {seed}？`，正文 `本书已合成的 {synth_done} 章音频将全部作废，需要重新合成后生效。`，`okText:'使用此种子'`，danger）→ 确认后 `selectBookSeed(seed)`；无已合成章节直接 `selectBookSeed(seed)`；`selectBookSeed` 行为沿用旧：POST `/api/book/{bid}/seed {seed}`；成功 `applySeedInfo(res)`、toast `已选用种子 {seed}` / `已选用种子 {seed}；旧章节合成已作废，重新合成后生效`、`invalidated` 时 `refreshBook(true)` + `refreshSynthLibrary(false)`；失败 toast `设置种子失败：{err}`；刷新结果列表 Badge（当前标记迁移）；按钮请求中 loading。
- 说明：弹窗列表过长时内容区滚动；为避免串音，同一时间只播放一个试听音频：某 `audio` 的 `play` 事件触发时暂停其它 `audio`；关闭弹窗时移除所有 `audio` 元素停止播放。

**焦点 / 键盘**：`role="dialog" aria-modal="true"`；打开时焦点放试听文本 textarea（主路径）；Tab 陷阱；Esc 关闭（等价点关闭 / ×，若请求中关闭则丢弃结果并中止显示）；点遮罩不关闭；关闭后焦点回到打开按钮（入口为批量制作「试听 / 更换种子」；打开时记录 `lastFocus`）；`datalist` 同编辑稿。无 `ctrl+s` 绑定。

---

#### 3.5.16 导入书籍弹窗 Import Dialog（`Dialog`，宽 `520px`，高 `auto` max-height `88vh`；标题栏 36：`导入书籍` + 关闭 IconButton 24）

内容区（padding 16，纵向 gap 12）：
- 顶部 `Segmented`（两个等宽）：`上传文件`（默认）/ `本地路径`，`aria-pressed`；请求进行中不可切换（或切换触发放弃确认，推荐禁用）。
- **上传文件页**：
  - 拖拽区（高 140，1px dashed `--line-strong`，4px 圆角，`--bg-inset` 底，居中；`role="button" tabindex="0" aria-label="选择或拖入书籍文件"`）：图标 `upload` 32 `--text-dim`；标题 13/600 `拖入文件，或点击选择`；说明 11 dim `支持 TXT / EPUB / CHM，上传后自动解析`；dragenter/over 加 `.is-dragover`（边框 `--accent`、底 `--accent-soft`）；drop 取 `dataTransfer.files[0]`；click / Enter / Space 触发隐藏 `<input type="file" accept=".txt,.epub,.chm">`；选中后 `setImportFile(file)`。
  - 已选文件行（有文件时显示，padding 8 10，1px `--line-faint`，flex，gap 8）：图标 `file-text` 14 dim + 文件名 12 单行省略 + 大小 11 dim 等宽（`fmtSize`）+ 清除 IconButton 24（`x`，`aria-label="移除已选文件"`；上传中禁用）。
  - 校验：文件扩展名不在 `.txt/.epub/.chm` → inline 错误 `仅支持 TXT / EPUB / CHM 文件`，不设置文件并清空 input；`file.size===0` → inline 错误 `文件为空，请重新选择`，不设置文件并清空 input。
  - 上传中状态（替换表单区内容）：4px indeterminate Progress 条 + 13/600 `正在上传并解析…` + 11 dim `较大的 EPUB / CHM 解析可能需要几十秒，请勿关闭页面。` + 右侧/下方 `取消上传` secondary sm。
  - inline 错误条（`--err-soft` + 左 2px err，12px，可选中）：`上传失败：{msg}`，保留已选文件与表单，允许重试或重新选择。
- **本地路径页**：
  - 标签 `本地文件完整路径（可带引号）` 11 dim + Input（高 28，placeholder `I:\...\书名.txt / .epub / .chm`，`aria-label="本地文件路径"`，打开该页自动聚焦）+ 11 dim 提示 `支持 TXT / EPUB / CHM；文件需在本机可访问`。
  - inline 错误条（校验 / 接口失败）：`打开失败：{msg}`。
  - 加载中：按钮 loading + 输入禁用。
- **底部栏（48，顶 1px `--line-faint`，padding 0 16，flex，gap 8）**：
  - 左 `取消` secondary sm（高 28，始终可点；上传中点击等同尝试关闭 → 走确认）。
  - `spacer`。
  - 右主按钮随页签：上传页 `上传并打开` primary sm（高 28；无文件时禁用，title `请选择文件`；上传中 spinner + `上传中…` 禁用）；路径页 `打开` primary sm（空输入禁用；加载中 spinner + `正在打开…` 禁用）。Enter 在输入框触发对应动作。
- **流程**：
  - `uploadFile(file)`：创建 `AbortController`（`S.importCtl`）；`FormData.append('file', file)`；`fetch('/api/books/upload', {method:'POST', body: fd, signal})`；成功 `res.json()`；若 `!r.ok` 抛 `data.error`；返回 book_detail。成功：`closeImport(true)`；`setBook(detail)`（沿用旧 `setBook` 逻辑，写入 `nr_lite_bid` 等）；`refreshBooks(false)`；`refreshSynthLibrary(false)` 可选（新书未合成，可不刷）；toast `已导入：{title}`（旧文案保留）；失败：若 `AbortError` → toast `已取消上传` 并回到表单；否则 inline 错误 + toast `上传失败：{msg}`；保留文件行。
  - `openPath(path)`：trim；空 → inline `请先填写文件路径` + toast；POST `/api/books/open {path}`；成功关窗 + `setBook` + `refreshBooks(false)` + toast `已打开：{title}`；失败 inline `打开失败：{msg}` + toast。
  - **上传中关闭确认**：`requestCloseImport()`：上传请求在途 → 弹 `ConfirmDialog`（标题 `正在上传并解析，确定关闭？`，正文 `关闭后将中止本次上传，已消耗的时间不会保留进度。`，`okText:'中止上传并关闭'`，danger）；确认 → `S.importCtl.abort()`、关窗、toast `已取消上传`；取消 → 留在上传中。右上 `×`、`取消`、Esc 都走 `requestCloseImport()`；**点遮罩不关闭**。路径页加载中关闭不确认（请求无副作用，可忽略返回，用 token 丢弃）。上传中切页签被禁用。
  - 关闭时清空 `S.import = {tab, file, uploading, error}`；`input.value=''`；`setImportTab('upload')` 下次打开重置为上传页。

---

#### 3.5.17 确认弹窗、Toast 与快捷键

**A. ConfirmDialog 统一确认场景**（`confirmDlg({title, body, okText, cancelText='取消', danger})`；宽 420；默认焦点：危险操作在「取消」，普通确认在「确认」；Enter 触发聚焦按钮；Esc=取消；遮罩不关；同一时间只允许一个 ConfirmDialog，重复调用排队或忽略——采用：若已有打开则把新请求的 resolve 以 `false` 结束，不叠加）

| 触发 | 标题 | 后果说明 | 确认按钮 | 危险 |
|---|---|---|---|---|
| 批量制作「批量生成有声书」且强制重标注开 | `强制重标注 {n} 章？`（`n` 为本次范围章数，全部时显示全部 N 章） | `将忽略所选章节已有情绪稿并全部重新标注；检查点失效，关联语音需要重新合成。`（若强制重合成也开，追加 `同时强制重新合成所选章节，已有逐条音频将作废。`） | `强制重标注并生成` | 是 |
| 批量制作「批量生成有声书」仅强制重合成开 | `强制重合成 {n} 章？` | `将忽略所选章节已有逐条音频并全部重新合成；已有音频会被覆盖。` | `强制重合成并生成` | 是 |
| 「仅标注情绪」且强制重标注开 | `强制重新标注 {n} 章？` | `所选章节已有情绪稿将被覆盖，重新标注后的章节需要重新合成语音。` | `强制重新标注` | 是 |
| 「仅合成语音」且强制重合成开 | `强制重新合成 {n} 章？` | `所选章节已有逐条音频将全部作废并重新生成。` | `强制重新合成` | 是 |
| 章节表行内「重新标注」 | `重新标注第 {idx} 章？` | `第 {idx} 章《{title}》现有的情绪稿将被重新生成覆盖，该章已合成音频需要重新合成。` | `重新标注` | 是 |
| 章节表行内「重新合成」 | `重新合成第 {idx} 章？` | `第 {idx} 章《{title}》已有的逐条音频将全部作废并重新生成。` | `重新合成` | 是 |
| 种子弹窗「恢复默认种子」 | `恢复默认种子 {d}？` | 有已合成章节：`自选种子将被清除；本书已合成的 {synth_done} 章音频将全部作废，需要重新合成。`；否则 `自选种子将被清除，本书将恢复为默认种子 {d}。` | `恢复默认` | 是 |
| 种子弹窗「保存为本书种子」且 `synth_done>0` | `将种子设置为 {n}？` | `本书已合成的 {synth_done} 章音频将全部作废，需要重新合成。` | `设置种子` | 是 |
| 种子弹窗「使用此种子」且 `synth_done>0` | `选用种子 {n}？` | `本书已合成的 {synth_done} 章音频将全部作废，需要重新合成后生效。` | `使用此种子` | 是 |
| 编辑稿有脏修改时点取消 / × / Esc | `放弃未保存的修改？` | `本章情绪稿的修改尚未保存，关闭后将丢失。` | `放弃修改` | 是 |
| 上传 / 解析中点关闭 / 取消 / Esc | `正在上传并解析，确定关闭？` | `关闭后将中止本次上传，已消耗的时间不会保留进度。` | `中止上传并关闭` | 是 |

*无需确认的既有安全操作*：无情绪稿时的「标注本章」（不覆盖任何内容，直接提交，不弹确认也不额外弹 toast，任务状态由 JobBar / 任务控制台 / 状态栏呈现）；书头 / 已合成目录下载；刷新书库 / 目录；退出搜索；清除搜索。

**B. Toast**

- 容器 `#toastStack`：`position:fixed; top:48px; right:8px; z-index:var(--z-toast); display:flex; flex-direction:column; gap:8px; width:min(360px, calc(100vw - 16px)); pointer-events:none;` 每条 `pointer-events:auto`；顶部插入新条；最多同时 3 条（超过移除最旧的并清定时器）。
- 每条：1px `--line-strong` 边框 + 4px 圆角 + `--bg-raised` 底 + `--shadow-pop` + 左侧 2px 语义色条；padding 6 8；图标 14（`check-circle` ok / `info` accent / `alert-triangle` warn / `alert-circle` err）+ 文案 12/1.45 `--text-hi` + 关闭 IconButton 20（`x`，`aria-label="关闭提示"`）；进入动画 180ms（opacity + translateY(-4px)）；悬停暂停计时；点击不关闭；文案不可选中。
- 类型：`success`(ok，3200ms)、`info`(accent，3200ms)、`warning`(warn，4000ms)、`error`(err，6000ms)；`role="status"`（info/success/warning）或 `role="alert"`（error）；错误文案原样保留后端错误，不吞细节。
- 关键错误不只用 Toast：同时在对应区域保留 inline 错误（编辑稿、种子、导入、任务控制台、日志错误块、书库错误态）。

**C. 快捷键与焦点规则**

| 按键 | 作用域 | 行为 |
|---|---|---|
| `Tab` / `Shift+Tab` | 全局；Dialog 内 | 正常移动；Dialog 打开时陷阱在 Dialog 内循环；焦点环 `--focus` |
| `Enter` / `Space` | 书卡、章节行、分类卡、行内按钮 | 激活对应打开 / 点击；Space 在 checkbox 上保持原生切换；不滚动页面 |
| `←` `→` `Home` `End` | TabStrip（主 / 资源管理器 / 日志源） | 移动并激活页签（roving tabindex） |
| `↑` `↓` | 当前书下拉 listbox、书卡列表 | 移动焦点 / 选项；Esc 关闭 |
| `Enter` | 章节管理表格行 | 打开该章阅读（`readChapter(idx)` + `switchTab('read')`）；焦点在行内按钮时不触发 |
| `Space` | 章节管理表格行（非交互控件） | 切换该行勾选 + `syncScopeUI()` |
| `Shift+点击` | 阅读选段复选框 | 从 `S.lastPickKey` 到当前条区间设同值（原有逻辑） |
| `Ctrl+S` / `⌘S` | 编辑情绪稿弹窗打开时 | 阻止浏览器保存，调用 `saveEdit()`；保存中忽略 |
| `Ctrl+B` / `⌘B` | 全局（焦点不在 input / textarea / select 时） | 切换资源管理器折叠（桌面）/ 抽屉（≤1100） |
| `Esc` | 全局 | 优先级：① ConfirmDialog 打开 → 等同取消；② Popover 打开 → 关闭并焦点回锚点；③ 资源管理器抽屉 / 目录抽屉打开 → 关闭；④ 编辑稿 → 脏检查后关闭/问询；⑤ 种子弹窗 → 关闭；⑥ 导入弹窗 → 上传中问询否则关闭；⑦ 退出搜索输入焦点（不退出搜索态）；无浮层不处理 |
| `Space`（全局播放） | 焦点不在 input/textarea/select/button/checkbox/audio/可交互行时 | 切换播放 / 暂停（增强；冲突时以交互元素自身行为优先） |

**D. 全局焦点管理**

- `:focus{outline:none}` 仅用于鼠标点击（`:focus-visible` 显示 `box-shadow:var(--focus)` + 必要时 `border-color:var(--accent)`）；`a`、`button`、`[role=tab]`、`input/select/textarea`、`[tabindex]` 全部有可见焦点环。
- 弹窗打开：`openModal(el)` 记录 `lastFocus = document.activeElement`；设置 `inert` 到背景（若支持，或 `aria-hidden` 主容器）——采用 `document.querySelectorAll('#appShell > *:not(#modalRoot)')` 设置 `inert` 并在关闭恢复；焦点移入；关闭恢复焦点。
- Toast 不抢焦点；Popover 打开后焦点进入第一个可交互元素但不强制陷阱，Esc / 点外关闭后焦点回锚点。

---

### 3.6 关键流程（新结构下逐步）

1. **启动 → 首次进入**：`init()` 填预取输入（读 `nr_lite_prefetch_ahead`，默认 3）→ 读 `nr_lite_tab` / `nr_lite_sidebar` / `nr_lite_reader_theme`（待确认；失败用默认）→ 并行 `refreshBooks(false)`、`refreshSynthLibrary(false)`、`pollOnce()` → 读 `nr_lite_bid`：有则 `openBook(bid)`（失败清键并显示空态）。轮询启动后每 1.2s 更新命令栏 / 状态栏 / 任务条 / 任务控制台（如可见）/ 日志（条件满足时）/ 检查器（打开且可见）。
2. **从资源管理器打开书**：书库页签点书卡（或当前书下拉 / 搜索 / 空态导入）→ `openBook(id)`：GET 书详情 → `setBook`（切书时 `stopPlay(false)`、清 `S.pick`、清 `S.edit`、重置 `S.batch.forceScript/forceTts=false`、清搜索输入、清阅读缓存当前书保留? 清 `S.readCache` 旧书项可选）→ `loadSel(bid)` 恢复 `nr_lite_sel_<bid>` → 写 `nr_lite_bid` → 渲染书头 / TabStrip + 范围胶囊 / 当前页签（若 `nr_lite_tab` 为 logs 等保持）→ `refreshSeedInfo()` → `renderBatchSettings()` / `renderChaptersPanel()` / `renderReader()` 按需。打开过程中旧内容保留 + 顶部 2px indeterminate；失败 toast + 保持旧书。
3. **书内搜索（书库全局搜索 vs 本书搜索）**：
   - 书库全局搜索：命令栏输入 Enter（`refreshBooks(true)`）或资源管理器搜索行 Enter / 搜索按钮 → 结果写 `S.lib.items`，书库页签显示；不切页签；清除同理。
   - 本书搜索：阅读目录搜索行输入 Enter → `GET /api/book/{bid}/search?q=&limit=200` → `S.search={open:true,q,items,total,loading:false,token}` → 阅读目录列表与章节管理页签共用结果；搜索态两处均有退出入口；点结果 `readChapter(index)`（不清搜索）；退出恢复浏览路径与分页。
4. **选段 / 单条 / 整本 / 继续朗读**：
   - 阅读页签，有情绪稿章：在条目行勾选若干（Shift 范围）→ `S.pick` 更新 → 点「▶ 朗读所选」→ `playPicked()` 跨章收集有序队列 `queue=[{ch,line}]` → `startPlay(first.ch, first.line, queue)` → 状态栏显示队列进度与状态；播完 toast。
   - 点某行「从这里读」→ `playFrom(idx,li)` → `startPlay(idx,li,null)` 按当前章节勾选范围连播。
   - 在「已合成」页签点某书 `▶ 继续收听`：正在播这本则暂停/继续；否则 `openBook(bid)`；若 `S.sel!==null` 则重置 `S.sel=null; selVer++; saveSel();` 并 toast `已切换为整本续播`（若本次编辑了部分勾选才提示）；在播别的书先 `stopPlay()`；`togglePlay(true)` 跳过任务拦截 → 有断点在范围内续断点，否则从第一可播章第 1 条。
   - 播放中切换页签 / 最小化：不受影响（看门狗仅在隐藏超过 600s 无心跳才判离场；页面仍可见轮询带 `vis=0` 心跳）。
   - 状态栏点「定位」→ 切阅读页签并定位当前条。
5. **批量制作**：
   - 书头 `批量制作` 或页签切入 → 左栏参数自动读范围 / 估算 → 选格式、按需打开两个强制 Switch、按需设置预取 / 打开种子弹窗 → 点主按钮或单步按钮 → 校验（格式、范围、ffmpeg、确认）→ `startJob` 停朗读并发 POST → 下一次轮询出现 `S.ov.job`：JobBar 出现在 TabStrip 下，状态栏任务摘要亮起，控制台完整展示；任务来自别的书时按书名 / 短 id 显示 → 完成 / 出错 / 停止：轮询跃迁刷新书 / 已合成 / 书库 / 任务日志；toast；JobBar 保留 8 秒后隐藏；控制台保留最近任务直至下次覆盖；状态栏任务摘要 8 秒后回 `任务 空闲`。
6. **单章操作 & 编辑稿**：章节管理行内 `编辑` → 编辑弹窗 → 改稿 → Ctrl+S / 保存 → 提示需重新合成 → 成功 toast → 关窗 → 刷新书头与阅读；行内 `重新标注 / 重新合成` → Confirm → POST → 任务开始（按钮禁用、行 `.is-running`）。阅读标题栏 `编辑情绪稿` 同弹窗；`标注本章` 仅无稿时出现，直接提交。
7. **日志**：切「运行日志」→ 自动载入上次源（默认任务）→ 上方源 Tab 切换 → 在顶部且开启「自动滚动」时每 ≥1.5s 静默刷新（仅任务日志来自 overview 最近 40 行；app/llm/tts 取 300 行）→ 往下翻看自动暂停 / 点「回到最新」回顶并刷新；`任务日志` 在任务运行期间持续更新；切走页签 / 窗口不可见均暂停。
8. **种子**：批量制作「试听 / 更换种子」→ 弹窗组 1–4 → 试听（随机 / 指定）→ 结果比较 `基频 / 音高越界 / 当前 / 默认` → 使用此种子（有已合成章节先确认）→ 后端作废全部合成 → 刷新书头（语音 0/N、待拼接清空）→ 回阅读/章节管理可见全部回到未合成，需重新合成。
9. **导入**：资源管理器 `+ 导入书籍` → Dialog 上传文件或本地路径 → 上传中可取消（确认）→ 成功关窗并打开新书 + 刷新书库；失败 inline + 保留输入。
10. **停止 / 刷新 / 关闭页面**：刷新 → 恢复 `nr_lite_bid`、`nr_lite_tab`、勾选、预取、侧栏；关闭网页 → `pagehide` 发 `/api/pagehide`，服务端看门狗停任务与模型服务（保持旧行为）；`停止网页.bat` 依赖 `/api/ui/alive` 不变。

---

### 3.7 响应式、窗口高度预算与触摸

**断点与布局**

| 视口 | 命令栏 | 资源管理器 | 检查器 | 目录树 | 状态栏 | 其它 |
|---|---|---|---|---|---|---|
| `≥1400px` | 完整（Logo + 品牌 + 当前书 + 搜索 + 显存 + 磁盘 + LLM/TTS） | 280px 常驻（可折叠） | 阅读页三栏：默认收起，可在栏内展开为 280px 列 | 280px | 单行 44px | 阅读正文最大 44em；批量制作 400 + flex |
| `1200–1399px` | 资源缩写：隐藏磁盘；显存只显示数字（`3.1/8G`）；服务仅 LED + 短名（状态词隐藏，`aria-label` 保留）；当前书下拉 max 180；保留 Logo + 品牌文字，搜索 max 280 | 280px 常驻 | 默认收起；展开改为**右侧覆盖抽屉** 280px（不挤压阅读宽度，z 50；无遮罩，主区仍可操作，Esc 关） | 260px | 单行 44px | 批量制作 400 + flex；1366 宽时阅读区约 826px |
| `≤1100px` | 保留菜单、Logo、当前书下拉（160）、搜索（flex）、显存数字、LLM/TTS 灯（隐藏状态词，保留 `aria-label` 与 title）；隐藏磁盘与品牌文字 | **变抽屉**（`min(300px,86vw)`，z 50 + `--bg-overlay`，菜单 / Esc / 遮罩关闭） | 不提供（按钮隐藏）；如果已开启状态忽略 | 折叠为标题栏 `目录` IconButton → 目录抽屉 280px（z 50 + 遮罩），面包屑留在阅读标题栏或抽屉内 | 单行 44px（隐藏「预生成」标签，stepper 仍 96） | 书头第二行允许换行；正文 17px；`从这里读` 可缩为 28px 图标按钮；批量制作仍左右（400 + flex）直到 900 |
| `≤900px` | **两行**（总高 72：行 1 高 40：菜单 + Logo + 当前书下拉 flex + LLM/TTS LED；行 2 高 32：搜索 flex + 显存数字） | 同抽屉 | 不提供 | 抽屉 | **两行**（高 72）：行 1：播放 / 停止 + 当前条目（省略）+ 定位；行 2：预生成 stepper + 任务摘要 + 三灯 | 书头 KeyValue 换行（高度自适应）；TabStrip 横向滚动；DataGrid 横向滚动；批量制作上下堆叠（左全宽、右 min-height 360）；阅读正文 padding 12 |

- 窄屏书卡 / 章节表 / 检查器等都不隐藏核心功能；仅重排。`.nr-tabstrip` 在 900 宽下四页签宽度合计约 4×70=280，足够不滚动；范围胶囊可放到 TabStrip 右侧或换行（≤900 放 TabStrip 第二行右对齐，增加 24px 高）。
- 所有媒体查询以 CSS 变量 / 布局类切换，不靠 JS 判断（JS 只处理抽屉开合状态与抽屉内关闭焦点）。

**高度预算（1366×768 视口，验证风格定义「阅读区 ≥560px」）**

| 行 | 常态 | 有任务 + 紧凑模式（`max-height:800px`） |
|---|---|---|
| 命令栏 | 40 | 40 |
| 书头 BookHeader | 68（≤72） | **56**（padding 上下 2） |
| TabStrip | 32 | 32 |
| JobBar（有任务时显示） | 0（假设无任务） | 32 |
| 状态栏 | 44 | 44 |
| **阅读工作区（TabStrip 下沿 → 状态栏上沿，含阅读 Panel 标题栏 32 + 选段工具条 32）** | **584** | **564（≥560 达标）** |
| 其中正文滚动区（再扣 32 + 32） | 520 | 500 |

- 实现：`@media (max-height: 800px){ .nr-bookheader{padding-top:2px;padding-bottom:2px} }`；书头两行 28 + 24 = 52 + 4 = 56。
- 若视口高度更小（<700）：不进一步压缩书头，允许阅读区缩小（低优先级），但不得出现整页纵向滚动条；阅读正文自身滚动。
- 窗宽 1366 下的水平预算：资源管理器 280 + 阅读目录 280 + 阅读正文 = 806px（检查器收起）；正文内容区最大 44em（约 792px）但内 padding 24×2 → 实际约 758，略窄于 44em 属正常（max-width 只是上限）。开启检查器（≥1400 才内联，1366 为覆盖抽屉）不挤压 1366 阅读宽度。

**触摸**

- 所有按钮 / IconButton 可点区域 ≥28×28（主操作 32×32 如播放、批量生成）；表格行内操作 IconButton 24 视觉，但通过 `::after` 将触摸热区扩到 28–32（不改变布局）。
- 复选框热区 24×24；阅读条目复选框、章节行复选框、行操作均不依赖 hover（「从这里读」常显）。
- Popover / 抽屉 / 弹窗在触摸滚动时 `-webkit-overflow-scrolling:touch`；点击遮罩关闭规则仅对 Popover / 抽屉生效，Dialog 保持不关闭防误丢。
- `@media (hover: none)`：隐藏依赖 hover 的提示（自绘 Tooltip 在触摸下通过长按或 focus 触发；关键提示已用可见文本承担）；行 hover 样式移除。

---

### 3.8 可访问性（A11y）验收清单

1. **焦点可见**：所有交互元素（按钮、链接、输入、页签、行、书卡、复选框、Switch、audio 自定义部分除外）均有 `:focus-visible` 焦点环 `--focus`；鼠标点击不显示焦点环（`:focus-visible` 语义）。
2. **语义结构**：`header`（命令栏）→ `#appMain`（`display:grid`：`aside[aria-label="资源管理器"]` + `main[aria-label="工作区"]`）→ `footer[aria-label="播放与状态栏"]`；页签 `role=tablist/tab/tabpanel` + `aria-selected` + `aria-controls`；Dialog `role=dialog aria-modal=true aria-labelledby`；Toast 按类型 `role=status/alert`；Popover `role=dialog` 或 `aria-haspopup` + `aria-expanded`；DataGrid 保留原生 `<table>`（可加 `aria-describedby` 说明），表头 `scope="col"`，行操作按钮不进入单元格的整行点击逻辑。
3. **键盘**：3.5.17-C 全部快捷键；Tab 顺序按视觉顺序（命令栏 → 资源管理器 → 书头 → TabStrip → 内容 → 检查器 → 状态栏；DOM 顺序与视觉一致，状态栏在最后）；Dialog 焦点陷阱与归还；Popover Esc 关闭焦点归还；抽屉关闭焦点回菜单按钮；章节表格行 `tabindex=0` 不淹没操作按钮（Tab 经过行后再进入行内按钮）。
4. **状态不靠颜色**：LED 形状 + 文本；表格状态 `LED + 已标注/未合成`；阅读章节状态用文字；范围胶囊用文字；Toast 有图标 + 文案；错误块有标题 + 描述。
5. **ARIA / 标签**：全部纯图标按钮有 `aria-label`；SVG `aria-hidden="true"`；LED `aria-hidden`（外层有文字或 `aria-label`）；输入有 label 或 `aria-label`；错误条 `aria-describedby` 关联字段；`aria-live="polite"` 仅用于播放状态、任务消息（内容变化才更新）、保存结果；`role=progressbar/meter` 提供 `aria-valuenow/min/max/valuetext`。
6. **对比与字号**：主文字 `--text`（对比 ≥7:1）；`--text-dim` 只用于 ≥12px 或非关键标签（对比约 4.7:1）；11px 仅用于大写英文标签 / 编号 / 计数角标，且不得承载唯一关键信息；`--text-mute` 不用于必要信息；禁用态 `--text-mute` + 低透明但 aria-disabled 说明原因（title）。
7. **动效**：`prefers-reduced-motion: reduce` 时关闭所有动画与平滑滚动（`scrollIntoView` 用 `behavior:'auto'`；LED 脉冲 / 环形旋转停止，环形仍保留静态缺口形状 + 文本「加载中」）。
8. **触摸**：3.7 触摸规则；按钮最小热区 28；不依赖 hover / 原生 title。
9. **音频**：`<audio controls>` 原生可键盘操作；播放主按钮有 `aria-label`（开始朗读 / 暂停朗读 / 继续播放）；状态文字实时但不重复播报（仅文本变化时更新 `textContent`）。
10. **Zoom**：浏览器 125% / 150% 缩放（等效视口缩小）由响应式规则承接，不出现横向整页滚动；代码/日志 `pre` 允许横向滚动或 `pre-wrap`（采用 pre-wrap + break-word）。

---

### 3.9 文案规范与对照

**原则**：全中文界面（模型短名除外）；术语统一：`预生成`（不写预取）、`条目`（朗读条目 / 情绪稿里的行）、`范围 / 勾选`、`标注`（情绪稿）、`合成`（语音）、`封装`（M4B/MP3）；数字与单位间不留空格（`10/3423`、`12.3 MB` 中英文间留半角空格）；省略号统一 `…`；按钮不加句号，提示条可加句号；不出现 emoji 图标。

| 位置 | 旧文案 / 现状 | 新文案（保留的标注「保留」） |
|---|---|---|
| 品牌 | 小说朗读 · 情感单音色 | `小说朗读`（副标题取消；产品定位在 title `小说朗读 · 情感单音色`） |
| 书架开关 | `☰ 书架` | IconButton `aria-label="收起资源管理器"` / `"展开资源管理器"`（title 同 + `(Ctrl+B)`） |
| 服务 | `标注模型 · {短名}` + 状态词 | `LLM {短名}` + `就绪 / 加载中 / 未启动 / 出错`（title 仍写「标注模型服务 · 当前运行模型…」完整） |
| 服务 | `语音服务 · Q8_0` | `TTS Q8_0` + 状态词 |
| 显存 | `显存 [bar] 已用 x / y MB（空闲 z）` | 命令栏 `显存 3.1/8G`；Tooltip `显存：已用 {used} MB / {total} MB（空闲 {free} MB）` |
| 磁盘 | `I盘 xxG · C盘 yyG` | `磁盘 I 85G · C 21G` |
| 当前书 | （无） | 下拉按钮 `书库 / {书名} ▾` 或 `选择书籍 ▾`；Popover 标题 `切换书籍`，副标 `最近朗读`，当前项 Badge `当前`；底部 `打开书库` |
| 全局搜索 | （无） | placeholder `搜索书库（书名 / 作者，回车）`；清除 `aria-label="清除搜索"` |
| 资源管理器页签 | 已合成语音 / 书库 | `书库 (N)` / `已合成 (M)`（日志中文化保留旧称「已合成语音」不涉及） |
| 书库搜索行 | 搜索书名 / 作者 + 搜索按钮 | placeholder `搜索书名 / 作者`（保留）；按钮 `aria-label="搜索书库"` |
| 排序选项 | 按书名 / 最近朗读 / 最近修改 / 文件大小 / 字数最多 | 保留 |
| 上传入口 | 上传 TXT / EPUB / CHM（伪装标签） | 资源管理器底部 `+ 导入书籍`；Dialog 标题 `导入书籍`；页签 `上传文件` / `本地路径`；拖拽区 `拖入文件，或点击选择`；`支持 TXT / EPUB / CHM，上传后自动解析` |
| 本地路径 | 或输入本地文件路径直接打开 + 占位 `I:\...\书名.txt / .epub / .chm` + 打开 | Dialog 本地路径页：标签 `本地文件完整路径（可带引号）`；占位保留；按钮 `打开` |
| 书卡徽章 | 已标 x/y 章 / 已合成 x/y 章 / 听到 第N章 | 保留文案（字号 11） |
| 已合成根 | 已合成语音 + N 本 + 刷新 | Tab `已合成 (N)`；顶行 `共 N 本` + 刷新 IconButton（toast `已刷新：N 本已合成语音` 保留） |
| 已合成空态 | 暂无已合成语音的书 / 完整合成至少一章或封装成品后会出现在这里 | 保留 |
| 继续收听 | ▶ 继续收听 | `继续收听`（图标 play；title 保留断点文案/「从第 1 条开始播放」）；切换整本时新增 toast `已切换为整本续播` |
| 目录按钮 | 查看目录 / 收起目录 | 保留 |
| 展开区 | 📂 路径 / 封装成品：/ 播放列表：/ 已合成章节（N） | `目录` `{folder_rel}`；`封装成品`；`播放列表：合成章节.m3u8（N 章）`；`已合成章节（N）`；仅列前 300 章提示保留 |
| 书头批量 | ⚡ 批量生成有声书（ctrlbar） | 书头按钮 `批量制作`（图标 zap）；页签 `批量制作`；主按钮 `批量生成有声书` |
| 书头统计 | 章节 N · 字数 123456 · … | `章节`、`字数`（简写 `1.2 亿字`，title 精确）、`情绪稿 10/3423`、`语音 3/3423`、`待拼接`、`条目`、`音频时长`、`音色` |
| 页签 | 📖 阅读 · 选段朗读 / 章节明细 / 运行日志 | `阅读` / `章节管理` / `批量制作` / `运行日志` |
| 范围胶囊 | 已勾选 k/N 章（批量生成与整本连播按勾选顺序） | 胶囊 `范围：全部 N` / `已选 k/N` / `未勾选`；完整文案 `章节范围：全部 N 章（批量生成与整本连播按全部章节顺序）` / `已勾选 k/N 章（批量生成与整本连播按勾选顺序）` / `未勾选任何章节` |
| 章节栏头 | 章节目录 + `N 篇 · 已选 k/总章数` + 全选 清空 | 标题 `章节目录`；全选 / 清空保留；信息行 `N 篇 · m 个子类` / `N 篇 · 已选 k/总章数` |
| 本书搜索 | 搜本书篇名 / 正文…（回车） | 保留；退出 `退出搜索`；空 `没有找到「{q}」`；结果线 `找到 N 篇（只显示前 200 篇）`；命中微标 `篇名命中` / `正文命中`（新增） |
| 目录图例 | （仅 title 绿点=已标注 / 青点=已合成） | `● 已标注` `● 已合成` `☑ 勾选=批量与连播范围`（常驻） |
| 阅读头 | ◀ 上一章 / 第 idx 章 标题 / 字数 / 状态 / 标注本章 / 下一章 ▶ | `上一章` `下一章`（图标 + aria-label）；`第 {idx} 章` + 标题；`{chars} 字 · {状态}`；无稿 `标注本章`；有稿 `编辑情绪稿` |
| 状态文本 | 逐条已合成（x/y）· 待拼接/封装；逐条已合成 x/y；已合成/未合成；未标注情绪 | 统一：`逐条已合成 {x}/{y} · 待拼接/封装` / `逐条已合成 {x}/{y}` / `已合成` / `未合成` / `未标注`（title 可展开） |
| 选段工具 | 本章全选 / 已选 n 条 / ▶ 朗读所选 / 清空选择 / 提示 | `全选本章`；`已选 n 条` / `未选条目`；`朗读所选`（图标 play）；`清空选择`；提示 `勾选段落/句子后只读所选；点条目右侧「从这里读」从该条按章范围连播` |
| 从这里读 | ▶ 从这里读（hover 才显示） | `从这里读`（图标 play，常显；≤1100 可 icon-only） |
| 未标注提示 | 本章还没有情绪稿…点右上角“标注本章”或上方“只标注情绪 / 批量生成有声书”… | `本章还没有情绪稿，下面是原文（只读）。点右上角“标注本章”，或到“批量制作”页签执行【仅标注情绪】/【批量生成有声书】，完成后即可按条选择朗读。` |
| 目录抽屉 | （无） | `目录`（IconButton aria-label）；抽屉标题 `章节目录` |
| 检查器 | （无） | 标题 `检查器`；字段 `当前章 / 当前条 / 情绪 / 合成状态 / 预生成窗口 / 内存缓存 / 落盘预热 / 当前键 / 断点 / 状态`；提示 `只读；数据来自当前会话与最新一次轮询` |
| 纸面模式 | （无） | 按钮 `aria-label="切换纸面模式"`，title `纸面模式：仅改变阅读正文区背景` / `深色模式` |
| 章节管理 | 章节明细 / 章节目录 / 🔍 搜索结果 | `章节管理`（页签）；标题 `章节目录` / `全部章节` / `搜索结果`；搜索提示 `正在显示「{q}」的搜索结果（{total} 篇）` |
| 表格列 | 复选框 / 章号 / 章节名 / 字数 / 块 / 条目 / 情绪标注 / 语音合成 / 时长 / 操作 | 保留；状态 `已标注` `未标注`；`已合成` `逐条已合成`（+ `待拼接/封装`）`逐条 {x}/{y}` `未合成` `合成中 {x}/{y}`；按钮 title `编辑情绪稿` `重新标注本章情绪稿` `重新合成本章语音` |
| 行操作名称 | 看/改情绪稿 · 重标 · 重合成 | 图标按钮（edit / rotate-ccw / waveform），确认框标题完整写 `重新标注第 {idx} 章？` / `重新合成第 {idx} 章？` |
| 分页 | 上一页 / 第 x/y 页 · 共 n 本 / 下一页；第 x/y 页 · 共 n 章（每页 100） | 保留文案（图标按钮 + 文字） |
| 批量参数 | 批量生成有声书 / 音色 / 种子 / 格式 / 强制重做 / 已勾选… / 只标注情绪 / 只合成语音 / 只封装 | 分组 `处理范围` `输出格式` `强制重做` `朗读设置` `任务按钮`；`范围` `字数` `预计`；`M4B` `MP3`；`强制重标注` `强制重合成`；`音色` `种子` `试听 / 更换种子` `预生成后` `封装环境`；`批量生成有声书` `仅标注情绪` `仅合成语音` `仅封装成品`；副说明 `只处理勾选章节`、`只对勾选章节生效` |
| 强制重做说明 | （无） | `忽略已有情绪稿，所选章节全部重新标注（仅「一键 / 仅标注情绪」生效）` / `忽略已有逐条音频，所选章节全部重新合成（仅「一键 / 仅合成语音」生效）` |
| 格式校验 | 静默回退 M4B | `请至少选择一种输出格式`（内联 warn + 禁用任务） |
| 范围校验 | 请先在章节列表里勾选要处理的章节 | 保留该 toast；内联 `尚未勾选任何章节；请到“章节管理”勾选，或用全选处理整本。` + `去勾选` |
| ffmpeg | （无） | `ffmpeg 可用` / `ffmpeg 未找到` / `未知`；提示 `未检测到 ffmpeg，无法封装` |
| 任务控制台 | #jobBox 无标题 | 标题 `任务控制台`；`当前没有任务` / `在左侧选择范围与参数后开始批量生成，或执行单步任务`；错误块直接显示 `job.error`；按钮 `暂停` `继续` `停止` `查看运行日志`；`任务日志` + `最新在上`；`参数摘要` `结果摘要` |
| 任务消息 | 直接显示 message/phase | 保留原文（后端中文消息） |
| 任务未知书名 | `（book_id）` | `其他书籍 · {短 id}…`（title 全称） |
| JobBar | （无） | 同 `{kind_label}` + 书名 + `章节 i/n` + `{pct}%` + 暂停/停止按钮 + `详情` |
| 状态栏播放 | ▶ 开始朗读 / ▶ 继续朗读 / ⏸ 暂停 / ▶ 继续播放；⏹ 停止朗读 | 主按钮图标 + aria-label `开始朗读` / `继续朗读` / `暂停朗读` / `继续播放`；停止按钮 aria-label `停止朗读` |
| 状态栏播放信息 | 上次听到：第 ch 章 · 第 li/total 条；从第 1 条开始朗读；所选 N 条 · 第 i/N 条 ｜ 第 ch 章《title》第 li/total 条；第 ch 章《title》 · 第 li/total 条 | 保留；队列前缀用 `--accent-2` |
| 播放状态 | 准备中… / 正在合成这一条… / 读取已生成音频… / 朗读中 · 已预生成后 N 条 / 已暂停 · … / 出错：… / 网页服务重启中，自动重连… | `准备中…` / `正在合成这一条…` / `读取已生成音频…`（保留）/ `朗读中 · 已备好 N 条`（N=0 只显示 `朗读中`）/ `已暂停 · 已备好 N 条`（N=0 只显示 `已暂停`）/ `出错：…` / `网页服务重启中，自动重连…`；控件文案统一 `预生成` |
| 预生成 tooltip | `预取后 N 条` / 两层缓冲长说明；toast `预取条数已改为 N：前 X 条放内存秒播，后面的边播边提前生成到磁盘缓存` | 标签 `预生成`；stepper；title `预生成后 N 条：前 3 条提前放内存，其余只提前生成落盘；修改立即生效并保存在本机`；toast `预生成条数已改为 {n}：前 {min(HOT_KEEP, n)} 条放内存秒播，后面的边播边提前生成到磁盘缓存` |
| 状态栏任务 | （无） | `任务 空闲`；`{kind_label} {pct}%`（`· 已暂停` / `· 停止中`）；完成 `{kind_label} 已完成` 等 |
| 状态栏服务灯 | （无） | `LLM 就绪` `TTS 未启动` `心跳` / `重连中` |
| 状态栏定位 | （无） | aria-label `定位到正文当前条目` |
| 运行日志 | 任务日志 / 应用日志 / 标注模型日志 / 语音服务日志（无选中态） | 源 Tab `任务` / `应用` / `标注模型` / `语音服务`（title 全称）；标题 `运行日志`；按钮 `回到最新`、`刷新`；开关 `自动滚动`；状态 `自动刷新中` / `已暂停（回到顶部恢复）` / `自动滚动已关闭` / `窗口后台已暂停` |
| 日志路径 | 任务日志（最新在最上面，停在顶部时自动刷新）；…（引擎日志已自动译成中文，原始英文仍在日志文件里；最新在最上面，停在顶部时自动刷新） | 任务：`任务日志 · 最新在上`；文件：`{path}` + `（引擎日志已自动译成中文；原始英文仍在日志文件）`；路径行右侧状态见上 |
| 日志空态 | （当前没有任务日志）/（暂无日志）/（还没有日志） | 保留；错误块 `日志加载失败` |
| 编辑稿弹窗 | `第 idx 章 · 标题（n 字）`；每一行是一条朗读条目…；+ 添加一条；共 n 条；取消；保存；删 | 标题栏 `编辑情绪稿 · 第 {idx} 章 {title}` + `{chars} 字`；说明保留；六族图例；按钮 `+ 添加一条` / `取消` / `保存`；合计 `共 n 条 · 合计 m 字`；`空文本条目保存时忽略`；`保存后该章需要重新合成`；删除 title `删除这一条` |
| 编辑稿 toast | 已保存 n 条；该章需要重新合成；至少保留一条；保存失败：… | 保留 |
| 种子弹窗 | 种子试听；当前种子：x（自选/默认）· 音色 V · 默认 d；说明文案；直接设置；默认 d，自选后全书统一按该种子合成；随机数量；随机种子试听；按指定种子试听；使用此种子；恢复默认种子；关闭 | 标题 `种子试听 · {书名}`；组 `当前种子` `直接设置` `试听` `试听结果`；组 1 标签 `当前种子` `默认种子` `音色` `引擎`，Badge `自选` / `默认`，按钮 `恢复默认种子`；组 2 `设为` + `保存为本书种子` + hint `默认 {d}，自选后全书统一按该种子合成；已合成章节会作废，需要重新合成。`；组 3 `方式` `随机种子` `指定种子`、`数量`、`开始试听`、状态文案 `正在合成试听，请稍候（每个种子一次语音合成，最多约 1 分钟）…` / `试听完成：k/n 个种子 · 引擎 {engine}` / `试听失败：{msg}`；组 4 空 `试听结果会显示在这里`，项 Badge `当前` `默认` `音高越界`，按钮 `使用此种子` / `当前使用中`，失败 `种子 n：合成失败 {msg}`；底栏 `关闭` |
| 种子校验 | 先粘贴一句要试听的文字；先填写种子，多个用逗号分隔；种子必须是数字；种子范围 0 ~ 2147483647；一次最多试听 6 个种子；种子必须是 0 ~ 2147483647 的整数；没有返回试听音频；试听失败：… | 保留旧 toast 文案，并同步写 inline 错误条；「没有返回试听音频」为结果区空态 |
| 种子 toast | 已选用种子 x；已恢复默认种子 d；设置种子失败：… | 保留 |
| 确认框 | （旧无） | 见 3.5.17 表 |
| 导入 | 上传 TXT / EPUB / CHM；请先填写文件路径；已导入：… | Dialog 见 3.5.16；toast `已导入：{title}` `已打开：{title}` `请先填写文件路径` 保留；新增 `已取消上传`、`仅支持 TXT / EPUB / CHM 文件`、`请选择文件` |
| 其它旧 toast | 已选择模型…；已发出启动标注模型指令 / 已停止标注模型 / 已发出启动语音服务指令 / 已停止语音服务；已刷新：N 本已合成语音；操作无效：当前没有运行中的任务；已发出停止指令，正在停止…；已暂停；继续运行；任务完成：…；任务出错：…；有任务正在运行，等它结束或先停止再朗读；已经是第一章 / 已经是最后一章；已读完整本书；已读完勾选的章节；所选条目已读完（共 N 条）；所选条目已读完；已复制路径 / 复制失败（新增） | **具体措辞按现有代码原样保留**，仅将「已发出启动…指令」这类机械表达改为「已启动标注模型：{label}」；其余均保留旧 toast 文案，语体统一 |

---

### 3.10 状态反馈与错误处理总表

| 场景 | 触发 | 展示位置 | 文案 / 行为 |
|---|---|---|---|
| 轮询失败 / 服务断开 | `/api/overview` fetch 非 ok 或网络异常 | 状态栏心跳灯 + 命令栏服务灯 | 心跳叉 + `重连中`；命令栏服务灯 `未连接`；不弹 toast（避免刷屏）；轮询继续（`pollOnce` 链不复位，失败间隔不变） |
| 服务出错 | `services.llm/tts.status === 'error'` 或 `error` 非空 | 命令栏服务灯 | LED 叉 + `出错`；Popover 内错误块（`--err-soft` + 左条）显示完整 `error`；启动 / 停止按钮保持可用 |
| 服务启停失败 | POST 返回 error 或网络失败 | Popover + Toast | Toast `启动失败：{msg}` / `停止失败：{msg}`（保留旧文案结构）；Popover 下一次轮询显示 error / detail；按钮恢复 |
| 切换模型失败 | POST `/api/service/llm/model` 失败 | Popover 下拉 + Toast | 下拉回滚到之前选项；Toast `切换模型失败：{msg}` |
| 任务运行中操作服务 | 按钮 / 下拉禁用 | 服务 Popover | 禁用 + title `有任务正在运行`；Popover 头顶提示条 `任务运行中，启停与模型切换暂不可用` |
| 打开书失败 | `GET /api/book/{bid}` 失败 | 主区 + Toast | Toast `打开失败：{msg}`（保留旧）；保持旧书内容不清空；若为初始化恢复失败，清 `nr_lite_bid` 显示空态 |
| 书库刷新失败 | `/api/books` 失败 | 资源管理器书库列表 + Toast（用户触发时） | 列表区错误块 + `重试`；自动刷新静默保留旧列表 |
| 书库搜索 / 筛选无结果 | total=0 | 书库列表 | EmptyState `没有匹配的书` + `清除筛选` |
| 已合成目录刷新失败 | `/api/library/synth` 失败 | 已合成页签 + Toast（手动刷新时） | 错误块 + `重试`；保留旧列表 |
| 上传失败 | fetch 失败或 `{error}` | 导入弹窗 + Toast | Inline `上传失败：{msg}` + Toast；保留已选文件行可重试 |
| 上传中止 | 用户确认关闭 | Toast | `已取消上传`；关窗；清状态 |
| 上传文件不合法 | 非 txt/epub/chm 或空文件 | 导入弹窗 | Inline 错误；不选入 |
| 路径打开失败 | 空 / 接口失败 | 导入弹窗 + Toast | Inline `打开失败：{msg}` + Toast；空 `请先填写文件路径` |
| 章节正文加载失败 | `GET chapter` 失败 | 阅读正文区 | 错误块 `加载失败：{err}` + `重试`；不清空书头 / 目录 |
| 本书搜索失败 | `/search` 失败 | 目录列表 + 章节管理标 | 错误态 `搜索失败：{err}` + 重试；两处一致 |
| 保存情绪稿失败 | 空全部 / 后端拒绝 / 网络 | 编辑弹窗 + Toast | 全空：inline `至少保留一条朗读条目` + Toast `至少保留一条`；接口失败：inline `保存失败：{err}` + Toast，草稿保留；任务中拒绝追加提示 |
| 情绪稿保存成功 | POST 成功 | Toast + 阅读区 | Toast `已保存 n 条；该章需要重新合成`；关窗；刷新书；当前章重读；缓存失效 |
| 种子读取失败 | GET seed 失败 | 批量设置种子行 + 种子弹窗组 1 | `读取失败 · 点击重试` / 组 1 `读取失败` + `重试` |
| 直接设置种子失败 | 校验失败 / 接口失败 | 种子弹窗组 2 + Toast | 校验 inline + Toast；接口 inline `设置种子失败：{err}` + Toast `设置种子失败：{err}`；无状态变更 |
| 试听校验失败 | 文本空 / 超 160 / 种子格式错 / >6 个 | 种子弹窗组 3 | Inline + Toast；不发请求 |
| 试听失败 | HTTP 失败（含 409 任务运行中、超长） | 种子弹窗组 3 状态行 + inline | 状态行红字 `试听失败：{msg}` + inline 错误条；按钮恢复；保留文本 |
| 试听成功 | 200 | 组 3 状态行 + 组 4 结果 | 状态 `试听完成：k/n 个种子 · 引擎 {engine}`；渲染结果；刷新种子信息；无音频项空态 |
| 使用 / 恢复默认种子失败 | POST 失败 | 种子弹窗 + Toast | Toast `设置种子失败：{err}` / `恢复默认种子失败：{err}`；按钮恢复；状态不变 |
| 任务提交失败 | POST auto/script/tts/mux 失败 | 批量制作 + Toast | Inline 错误条（左 err）+ Toast `启动任务失败：{msg}`（若后端返回中文 error 原样前置）；按钮恢复可用 |
| 任务运行中再次点击任务按钮 | 按钮已禁用 | — | 禁用 + title；不走点击逻辑 |
| 任务运行中播放拦截 | 点击状态栏 / 阅读「朗读所选」/ 条目录音 | 状态栏 + Toast | Toast 旧文案 `有任务正在运行，等它结束或先停止再朗读`；按钮禁用态 title 同文案 |
| 暂停 / 继续 / 停止失败 | 接口 `ok===false` 或网络 | 控制台 / JobBar + Toast | Toast 旧文案 `操作无效：当前没有运行中的任务`（网络 `操作失败：{msg}`）；按钮恢复；状态以下次轮询为准 |
| 任务完成 / 出错 / 停止 | 轮询跃迁 | JobBar + 控制台 + 状态栏 + Toast | 完成 Toast `任务完成：{kind_label}`；出错 `任务出错：{error}`；停止无 toast（按钮已 toast）；刷新书 / 已合成 / 书库 / 任务日志 |
| 任务日志加载失败 | `loadLog('job')`? 来自 overview 不请求 | — | 无任务时显示空态；不会失败 |
| 应用 / 引擎日志加载失败 | 手动刷新 / 切源 | 日志区 | 错误块 `日志加载失败` + 重试；自动刷新失败静默忽略 |
| 播放失败（首条 / 中段） | fetch 非 ok / audio 解码失败 | 状态栏 + Toast | `setPlayStatus('出错：{msg}')`（`--err`）+ Toast `朗读出错：{msg}` + `stopPlay(true)`（保留错误状态） |
| 播放服务重启重试 | 连续请求失败 | 状态栏 | `网页服务重启中，自动重连…`；不弹 toast；重试 150 次内成功后自动继续 |
| 读完后端无下一条 | 播完最后一条 | Toast | 保留 `已读完整本书` / `已读完勾选的章节` / `所选条目已读完（共 N 条）` |
| 断点保存失败 | POST progress 失败 | 无 | 静默忽略（不打扰播放）；下次 250ms 防抖再试 |
| 预生成输入非法 | 非数字 / 越界 / 0 | 状态栏 + Toast | 夹取到 1–99999，回填；Toast 说明最终值 |
| 格式未选 | 两框都取消 | 批量制作 A-2 | 内联 warn `请至少选择一种输出格式`；四个任务按钮禁用 + title |
| 强制重做确认取消 | ConfirmDialog 取消 / Esc | — | 不提交，按钮保持原样；无 toast |
| ffmpeg 缺失阻止封装 | 点击 auto / mux | 批量制作 + Toast | Toast `未检测到 ffmpeg，无法封装`；不提交；LED 显示 `ffmpeg 未找到` |
| 书头 / 目录下载失败 | 后端 404 / 文件缺失 | 浏览器下载失败 | 链接 title 写相对路径；失败由浏览器提示；书头输出信息以 overview / detail 为准，不前端伪造 |
| localStorage 不可用 | 隐私模式 / 配额 | 无 | `safeGet/safeSet/safeRemove` 捕获异常，状态退回内存默认，不阻断功能 |
| overview 首次未返回 | 启动阶段 | 命令栏 / 状态栏 / 控制台 | Skeleton 或 `未连接` 占位；`S.ov` 到后渲染 |
| 心跳失效 | now − lastOvAt ≥ 5s | 状态栏心跳灯 | LED 叉 + `重连中`；title 最近成功时间；恢复后自动回 `心跳` |

---

### 3.11 工程落地建议

**A. 文件结构（推荐拆分；是否允许拆需确认）**

```
app/static/
  index.html    # 结构骨架 + <template>（书卡行 / 日志行可选项）+ <link>/<script defer>
  ui.css        # 设计令牌 + 布局 + 组件 + 模块 + 响应式 + reduced-motion
  ui.js         # 全部逻辑（沿用原函数名与接口，便于逐段迁移）
```

`app/server.py` 需增加静态挂载（示例，实施前先经用户确认；不改任何 API）：

```python
# 顶部 import 区补充
from fastapi.staticfiles import StaticFiles

# STATIC_DIR 定义之后、路由定义之前（挂在 /static，不影响 / 与 /api/*）
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
```

`index.html` 中：`<link rel="stylesheet" href="/static/ui.css">`、`<script src="/static/ui.js" defer></script>`。若不拆（保持单文件），则把 `ui.css` 与 `ui.js` 内容按同样分节注释内联，`GET /` 与现有部署无需改动；类名、令牌、结构不变。

**B. JS 分节（`ui.js` 内部顺序；IIFE 包裹，不污染全局）**

1. `CONFIG/常量`（`PID`、`SIDE_PAGE`、`DET_PAGE`、`PREFETCH_DEFAULT/HOT_KEEP`、`KIND_LABEL`、`AUTO_STEPS`、`EMO_WORDS`、`ICONS`、`LS_KEYS`）。
2. `状态`：`S`（保留旧字段；新增 `ui`、`batch`、`logAuto`、`logAtTop`、`logToken`、`lastOvAt`、`jobBar`、`jobBooks`、`seedState`、`seedToken`、`seedAuditionState`、`import`、`lib.loading/error`、`synth.loaded/loading/error`、`tooltip`）；`P` 原样保留。
3. `工具`：`$`、`esc`、`fmtChars/fmtSize/fmtDur/fmtNum/uniqBy/sig`、`safeLS`、`clamp`、`midEllipsis`、`setPct(el, pct)`（只写 CSS 变量 `--pct`）、`nowHHMMSS`、`reducedMotion()`。
4. `图标/组件`：`icon(name, size)`；`toast(type, msg)`（栈）；`confirmDlg(opts)`（Promise）；`openModal/closeModal`（焦点记录、焦点陷阱、Esc 栈）；`openPopover/closePopover`（单例）；`tooltip`（全局 data-tip）。
5. `接口`：`api()`、`apiPost()`、`getOverview()`（带 PID/vis）、`bookDetail()`、日志、种子、上传（AbortController）。
6. `渲染 — 壳`：`renderCommandBar`（含当前书下拉、显存 / 磁盘 / 服务灯签名 diff）、`renderSvcPopover`、`renderExplorer`（书库 / 已合成）、`renderBookHeader`、`renderTabStrip`、`syncScopeUI`、`renderJobBar`。
7. `渲染 — 页签`：`renderReader/Head`、`renderChapters`（目录树 / 搜索）、`renderChaptersPanel`（分类 / DataGrid）、`renderBatchParams`、`renderJob`、`renderLogs`、`renderInspector`。
8. `渲染 — 弹窗`：`renderEdit`、`renderSeedModal/Results`、`renderImport`。
9. `业务`：`refreshBooks/refreshBook/refreshSynthLibrary/openBook/setBook/continueListening`、章节勾选（`loadSel/saveSel/toggleOne/toggleAll/togglePageAll`、`chaptersParam`、scope 缓存）、搜索（书库 `applyLibQuery`／本书 `doBookSearch/exitSearch`）、分级浏览（`enterCat/browseTitle/browsePageMove/syncBrowseToChapter`）。
10. `任务`：`runAutoFlow/runStepFlow/startJob/jobAction`、`applyJobState`（按钮禁用、状态栏 / JobBar / 控制台）、`renderJob` 的签名局部更新；`confirm` 触发矩阵。
11. `播放`（原逻辑尽量原样搬运）：`togglePlay/startPlay/stopPlay/playLoop/prefetchLoop/fetchLine/takeLine/ensureWindowReady/readyAheadCount/highlightPlaying/playPicked/playFrom/updatePlayInfo/setPlayStatus/saveProgress`、`jobBlocksPlayback` + 新 `buildQueue/stayInScope`。
12. `弹窗业务`：`openEdit/saveEdit/closeEdit`、`ensureEmoList`、`openSeedModal/refreshSeedInfo/applySeedInfo/runSeedAudition/selectBookSeed/setSeedDirect/resetBookSeed`、`openImport/uploadFile/openPath/requestCloseImport/setImportTab`。
13. `日志`：`switchLogSource/loadLog/setLogText(保留接口，内部构建 span)/logRefreshState/viewingLogs/zh*`；保留 `loadLog(src, silent)` 签名。
14. `轮询/初始化`：`pollOnce`（加 `S.lastOvAt`；任务跃迁设置 `jobBar.showUntil` 与刷新；调用 `renderCommandBar / renderJobBar / updatePlayInfo / renderJob（若可见）/ renderInspector（若开）/ 条件 loadLog / polling 心跳`）、`init`、`pagehide`、`visibilitychange`、全局快捷键、全局点击关闭 Popover / Tooltip。

**C. 状态新增汇总**

| 状态 | 位置 | 初值 | 持久化 |
|---|---|---|---|
| `tab` | `S.tab` | `'read'` | `nr_lite_tab`（待确认） |
| `sidebarCollapsed` | `S.ui.sidebarCollapsed` | `false` | `nr_lite_sidebar`（待确认） |
| `inspectorOpen` | `S.ui.inspectorOpen` | `false` | 不持久化（内存） |
| `readerTheme` | `S.ui.readerTheme` | `'dark'` | `nr_lite_reader_theme`（待确认） |
| `synthExpanded` | `S.synth.expanded`（对象 `{bid:true}`，由持久化数组重建） | `{}` | `nr_lite_synth_open`（待确认；JSON 字符串数组，存展开的书 id） |
| `forceScript / forceTts` | `S.batch` | `false / false` | 不持久化；换书重置 |
| `logAuto` | `S.logAuto` | `true` | 不持久化 |
| `logAtTop` | `S.logAtTop` | `true` | 不持久化 |
| `lastOvAt` | `S.lastOvAt` | `0` | 不持久化 |
| `jobBar` | `S.jobBar` | `{key:'', showUntil:0}` | 不持久化 |
| `jobBooks` | `S.jobBooks` | `{}` | 不持久化（跨书任务标题缓存） |
| `seedState` / `seedToken` / `seedAuditionState` | `S` | `{open:false} / 0 / 'idle'` | 不持久化 |
| `import` | `S.import` | `{tab:'upload', file:null, uploading:false, error:'', ctl:null, token:0}` | 不持久化 |
| `batch.submitting` | `S.batch.submitting` | `null`（`'auto' \| 'script' \| 'tts' \| 'mux'`） | 不持久化 |
| `lib.loading / lib.error`、`synth.loaded/loading/error` | `S.lib` / `S.synth` | `false / ''`、`false/false/''` | 不持久化 |

**D. 渲染与 DOM 约定**

- 用 `data-ref` / 稳定 id 拿节点，集中缓存 `els = {}`；不在模板字符串里拼内联 `style`，动态的只有进度百分比 / 条宽用 `el.style.setProperty('--pct', pct)` 或 `aria-valuenow`。
- 事件委托：在静态容器（`#bookList`、`#chaptersPanelBody`、`#readerBody`、`#synthTree`、`#jobConsole`、`#statusBar`）上 `addEventListener('click', ...)` 按 `data-action` / `closest('[data-action]')` 分发；行内操作按钮带 `data-act` 与 `data-idx`；不再写 `onclick="..."`。
- 签名 diff 助手：`sig(...parts)` → 字符串；每个渲染器缓存上次签名，不变直接 return；局部更新（`patchText(el, txt)`）。
- 列表勾选不重建：`setRowPicked(rowEl, checked)`、`syncSelectAllCheckbox()`；保持 `scrollTop`。
- 图标：`icon(name, size=14)` 返回 SVG 字符串；不可信文本（书名、作者、章节标题、路径、错误、日志）统一 `esc()`，仅高亮搜索用 `hlText` 输出受控 `<mark>`。
- 日志行构建：`buildLogLines(text)` 只在文本变化时调用；行号由 CSS counter；不把行号写入文本，复制仍是原文。
- 焦点 / 弹窗栈：`S.overlayStack = []` 统一处理 Esc 优先级（Confirm > Popover > Drawer > Edit > Seed > Import > ...）；每个 Dialog 打开时 `modalRoot.appendChild`，关闭时移除并 `restoreFocus()`。

**D-2. 旧函数迁移必改点（实现时逐条核对）**

1. **`refreshBooks(force)` 不再读 DOM**：旧实现（`index.html:624-638`）直接读 `#q` / `#libCat` / `#libSort` 的当前值。新实现只读 `S.lib.{q,cat,sort,offset,limit}`，不碰任何输入框。资源管理器搜索框 / 分类 Select / 排序 Select，以及命令栏全局搜索框的 enter / change 事件，都先写 `S.lib`，再调 `applyLibQuery(q, refresh)`（写 `S.lib.q`、`offset=0`，`refresh=true` 时传 `refresh=1` 给后端）→ `syncLibInputs()` 把两处搜索框的 value 同步为 `S.lib.q` → 再调 `refreshBooks(force)`。否则命令栏与资源管理器两个搜索框会互相覆盖、刷新后搜索词回退。
2. **`refreshBook()` 播放中保留本地断点 `localPr`**：旧实现（`index.html:2243-2245`）在播放中收到新书详情时，不会用服务端 `progress` 覆盖本地正在播放的断点，而是用 `localPr` 优先显示「听到 第N章」/状态栏断点。新实现照原语义搬运，不合并成单一来源，不改变断点写入时机。
3. **其余播放与任务函数按原逻辑搬运**：`togglePlay` / `startPlay` / `stopPlay` / `playLoop` / `prefetchLoop` / `fetchLine` / `takeLine` / `saveProgress`、`runAuto` / `runScript` / `runTts` / `runMux` / `jobAction` 只改调用入口与 DOM 目标，不改内部状态机与重试次数。

**E. 性能**

- 轮询 1.2s 保持（看门狗依赖）；每轮只做签名比较，变化才写 DOM；`renderJob()` 只在批量制作页签可见或 JobBar / 状态栏需要时计算；`renderInspector()` 仅打开时。
- 2 万+ 章书库：阅读目录每页 100（不变）、章节管理每页 100（不变）、分类节点统计沿用 WeakMap 缓存；搜索上限 200（后端）。日志最多 300 行（app/llm/tts）/ 最近 40 行（job）。
- 播放大文件：不改动 `fetchLine/takeLine` 的内存与落盘两层策略；`P.cache` blob URL 回收逻辑保留；预取循环使用 `P.ahead`。
- 避免无意义 toast 与重排：`updatePlayInfo` 只在文本变化时写 DOM；CSS 动画只用 `transform/opacity`（Toast 进入、LED 脉冲）与 border-color / background。

**F. 兼容与迁移**

- 旧 localStorage 键与语义不变；新键读取失败 / 非法值回退默认（`nr_lite_tab` 不在 `read|chapters|batch|logs` 回 `read`；`nr_lite_reader_theme` 不在 `dark|paper` 回 `dark`；`nr_lite_sidebar` 仅 `'0'|'1'`；`nr_lite_synth_open` 为已完成书 id 的 JSON 字符串数组，读取兼容对象映射与非法值回空，写入 `JSON.stringify(Object.keys(S.synth.expanded))`）。
- 旧全局函数名保留（`openBook/setBook/readChapter/togglePlay/...`），便于从旧 `<script>` 逐段替换；旧 `#id` 可选保留或集中到 `els` 映射（推荐保留关键 id：`#btnPlay` `#btnStop` `#playInfo` `#playStatus` `#prefetchAhead` `#readerBody` `#chaptersPanelBody` `#logText` `#logPath` `#synthTree` `#bookList` `#seedText` `#seedResults` `#jobConsole` `#editBody`）。
- 后端不动：接口、`work/out/logs` 结构、看门狗、`ui_alive`、`停止网页.bat`。若拆文件才需加一行 `StaticFiles` 挂载（上面 A）。
- 快速回滚：改版前备份 `index.html` 到 `.cache/bak/ui_redesign_YYYYMMDD/`（备份方案，实施时执行；本轮未动源码）。

---

### 3.12 实施顺序与验收清单

**实施顺序（按风格定义的 10 步调整）**

1. **设计令牌 + 基础组件**：`:root` 令牌全部落地；reset / 焦点环；`Panel / Toolbar / CommandButton / IconButton / TabStrip / DataGrid / LED / Badge / KeyValue / Meter / Progress / Input / Select / Checkbox / Switch / Segmented / Pager / EmptyState / Skeleton / Tooltip / Toast / Popover / Dialog / ConfirmDialog / DownloadChip / LogConsole` 样式与行为（可先做一个隐藏的组件预览区自检，完成后移除）。
2. **命令栏 + 服务 Popover**：侧栏开关、品牌、当前书下拉、全局搜索、显存 / 磁盘 Meter、LLM/TTS 灯 + 服务 Popover（KeyValue、模型 Select、启停、最近日志、错误、只读 TTS 模型）；与旧 `renderTop` 逻辑对齐。
3. **资源管理器双页签 + 导入弹窗**：书库搜索 / 分类 / 排序 / 紧凑书卡 / 分页 / 导入按钮；已合成目录（计数、刷新、折叠、继续收听、下载、展开区）；导入 Dialog（上传 / 路径 / 取消 / 关闭确认）；窄屏抽屉。
4. **书头信息条 + TabStrip + 范围胶囊**：BookHeader 两行；四页签与持久化；范围胶囊与 `syncScopeUI()`；旧书头统计迁移（字数格式化、min_free_vram 不涉及）。
5. **阅读三栏**：目录树（层级 / 搜索 / 图例 / 分页）、阅读 Panel（标题、选段工具、未标注 / 标注条目、从这里读常显、高亮与滚动、纸面模式切换）、检查器（只读项）；`≤1100` 目录抽屉。
6. **章节管理 DataGrid + 行操作确认**：标题 / 面包屑 / 范围；分类网格；10 列 DataGrid（状态 LED、运行行、搜索提示、横向滚动）；行内三按钮 + ConfirmDialog（重新标注 / 重新合成）+ 编辑入口；分页。
7. **批量制作参数 Panel + 任务控制台 + JobBar**：范围 / 预计；格式校验（内联 warn + 禁用）；双强制 Switch；朗读设置（音色 / 种子卡 / 预生成 / ffmpeg）；四个任务按钮与确认矩阵；任务控制台全字段（步骤 / 进度 / 元信息 / 错误 / 日志 / 参数 / 结果）；JobBar 与 8 秒保留；按住不重绘保护；跨书任务书名解析。
8. **底部状态栏**：播放 / 停止、当前条目 + 进度 + 状态、定位、预生成 stepper、任务摘要、三灯；`updatePlayInfo / setPlayStatus / applyJobState` 适配；≤900 两行。
9. **运行日志控制台 + 编辑稿 / 种子 / 确认弹窗**：日志源 Tab、刷新、回到最新、自动滚动开关、路径行 / 状态、行号 / 级别条、六条件 `viewingLogs`；编辑稿（auto-grow、六族图例、未保存确认、Ctrl+S、空校验）；种子试听四组、双模式试听、Badge、作废确认、stale token；Toast 栈与全部 Confirm 场景接齐。
10. **响应式、无障碍与回归**：全部断点 + `max-height:800` 紧凑书头；焦点 / 键盘 / ARIA / reduced-motion / 触摸；回归清单见下；最后删除旧内联 CSS / 旧 DOM 与无引用函数。

**功能验收清单**

- [ ] 命令栏：当前书下拉能列出最近 10 本并切换；全局搜索 Enter 触发 `refreshBooks(true)`（`refresh=1`），清除仅清 q（不强制重扫）；显存低于 `min_free_vram_mb` 变 warn；LLM/TTS 灯状态与 `overview.services` 一致。
- [ ] 服务 Popover：两种服务的 KeyValue 完整（运行模型、已选、模式、端口、PID、运行时长、引擎）；LLM 下拉可切换并给出需重启提示；启停按钮调用正确接口（llm start 带 `model`）；任务运行中禁用；错误块显示完整 error；最近 6 行日志；`查看完整日志` 跳到对应源。
- [ ] 资源管理器：书库 Tab 计数用 `library_total`；搜索与命令栏同步；分类 / 排序 / 分页；书卡显示已标 / 已合成 / 听到；`+ 导入书籍`；已合成 Tab 首次自动拉取、刷新 toast、折叠、继续收听、下载、展开路径 / 播放列表 / 章节列表（前 300 提示）。
- [ ] 导入：点击 / 拖拽选文件；扩展名校验；上传中状态与取消；上传中关闭触发确认并 `abort`；成功打开新书并刷新书库；路径打开校验与成功流程；失败保留输入并 inline 显示错误。
- [ ] 书头：标题 / 格式 Badge / 路径中间省略 + 复制 / DownloadChip / 批量制作；第二行 KeyValue 与迷你进度正确；`字数` 为格式化短串且 title 精确；高度 ≤72（≤800 高时 56）。
- [ ] 页签：四页签可点 + 键盘方向键；切页签行为正确；刷新后恢复 `nr_lite_tab`（确认后）；范围胶囊三态与 `title` 正确，点击跳章节管理。
- [ ] 阅读 · 目录树：分类层级 / 面包屑 / 分页 / 同步章节管理；搜索命中高亮、篇名 / 正文命中标识、退出搜索；图例常驻；勾选不重绘整表不丢滚动；状态 LED 正确。
- [ ] 阅读：上一章 / 下一章边界 toast；未标注提示与原文样式；标注条目六族色、不截断；复选框 / Shift 连选 / 全选 / 清空；`从这里读` 常显可用；朗读所选跨章队列正确；播放行左 3px accent-2 + 底色 + 自动滚动跟随（暂停不滚）；纸面模式只改正文且重启保留（确认后）；`目录` / 检查器开关在对应宽度正确。
- [ ] 检查器：只读字段与当前播放 / 缓存 / 断点同步；不新增请求；默认收起。
- [ ] 章节管理：三态标题与面包屑；分类卡片网格；表格 10 列、表头 sticky、行高 28、数值右对齐；搜索提示条；任务运行行左 warn 条 + 8% 底；行内三操作（编辑仅在有稿时显示）；重标 / 重合成确认后提交 `{chapters:[idx], force:true}`；行 Enter 打开阅读、Space 勾选；分页。
- [ ] 批量制作：范围 / 字数 / 预计（est 字段）正确；格式未选内联 warn 且四按钮禁用、不静默回退；两个 Switch 默认关、换书重置、影响对应接口字段正确；音色只读；种子行与弹窗联动；预生成 stepper 与状态栏同步；ffmpeg 状态与阻止逻辑；四个按钮请求体正确（`/script`、`/tts` 不再带 formats）；确认矩阵按表触发。
- [ ] 任务控制台：状态 Badge 六态；暂停 / 继续 / 停止调用与 toast；步骤流水线 7 种状态；进度 / 元信息（含 `ch_unit_i/n`、`started`）/ 错误块 / 日志 180px 最新在上保滚动 / 参数摘要 / 结果摘要（script/tts/mux/auto）正确；跨书任务显示书名或短 id；按住按钮不重绘。
- [ ] JobBar：显示条件正确（批量制作页不显示）；running 时实时进度与按钮；完成 / 出错 / 停止后保留 8 秒隐藏；新任务重新出现；详情跳批量制作；按钮按压保护。
- [ ] 状态栏：四段 + 三灯；播放 / 暂停 / 停止图标与 aria；播放信息与状态文案 11 种状态表一致；`朗读中 · 已备好 N 条`；队列进度；定位跳阅读并滚动；预生成 ± 与输入校验 / 存储 / toast；任务摘要 8 秒规则；心跳 5 秒判定；任务拦截禁用。
- [ ] 运行日志：四源 Tab 选中态；刷新；回到最新仅非顶部启用；自动滚动开关关闭后不再自动刷新、开启且在顶部立即刷新；`viewingLogs()` 六条件与 ≥1500ms；行号（CSS counter，不进入复制文本）+ 级别左条；内容不变不写 DOM；滚离顶部保持位置；空态与错误块。
- [ ] 编辑稿：auto-grow；字数总结；六族图例 + 每行色条；datalist 68 词；空文本过滤；全空 inline + toast；保存成功 toast + 缓存失效 + 重读；失败 inline + 保留草稿；未保存取消 / × / Esc 确认；Ctrl+S；保存中不可关；焦点陷阱 / 归还。
- [ ] 种子：打开 GET；组 1 恢复默认可点条件与确认；组 2 校验 / 相同种子 / 作废确认；组 3 文本 160 限制与计数 / 两种方式 / 6 个上限 / 去重 / 请求中禁用与状态文案；组 4 当前 / 默认 / 音高越界 Badge、audio、使用此种子确认、失败项；关窗后 stale 结果丢弃；成功后书头 / 批量设置 / 目录同步。
- [ ] 全局：Toast 右上栈最多 3、类型色条 / 图标 / 时长 / role；Confirm 全部场景文案与危险按钮；Esc 优先级；快捷键表；无原生 `confirm/alert`。
- [ ] 轮询与看门狗：`/api/overview?pid=&vis=` 1.2s 单链；`visibilitychange` 立即补心跳；`pagehide` beacon；任务跃迁刷新（书 / 已合成 / 书库 / 日志 / toast）；`/api/ui/alive` 行为不变。

**体验与非功能验收**

- [ ] 1366×768（视口）有任务 + 显示阅读：`max-height:800` 紧凑书头生效，阅读工作区高度实测 ≥560（预算 564）。
- [ ] 无水平整页滚动（1366 与 1024）；≤900 两行命令栏、两行状态栏；≤1100 资源管理器为抽屉、目录为抽屉；≤900 批量制作上下排。
- [ ] 字体：UI 与数字为等宽栈（Windows 实际落到 Cascadia Mono / Consolas + 微软雅黑），`tabular-nums` 在 Chrome DevTools Computed 中可见；阅读正文为衬线字体栈；无 <11px 文字（除无）。
- [ ] 令牌：CSS 中无硬编码色值（只允许 `:root` 与 `.nr-reader--paper` 作用域）；无渐变（除允许的 16px 点阵 radial-gradient）；圆角仅 2 / 4 / 999 / 50%；面板无阴影，仅浮层 / 弹窗有 `--shadow-pop`。
- [ ] 图标：无 emoji 作图标；全部 SVG 14/16/32；IconButton 有 aria-label。
- [ ] 键盘走查：全站 Tab 可达且焦点可见；页签方向键；下拉 ↑↓；Dialog 焦点陷阱；Esc 优先级；Ctrl+S / Ctrl+B；无键盘陷阱（除弹窗内）。
- [ ] 读屏语义：tablist/tab/tabpanel、dialog/aria-modal/aria-labelledby、Toast role、LED 文本、Progress/Meter aria-valuenow、SVG aria-hidden。
- [ ] `prefers-reduced-motion` 下无动画、无平滑滚动。
- [ ] 对比度抽查：`--text` / `--text-hi` / `--accent` / 语义色文字在对应底上 ≥4.5:1（`--text-dim` ≥ 4.5 仅对非关键 ≥12px 标签；若不足则调亮 `--text-dim` 至 #7D8E9C 并在附录记录；以实际工具测量为准）。
- [ ] 大书：打开 2 万+ 篇 CHM 书库模板，目录分页 / 分类层级 / 搜索 / 勾选切页不卡顿、无长任务（沿用每页 100 / 统计缓存）。
- [ ] 长时运行：30 分钟轮询无内存增长（blob 回收、日志 DOM 只在变化时更新、事件监听不重复绑定）。
- [ ] 回归：`nr_lite_bid` 恢复打开书；勾选恢复；预生成刷新保留；停止网页.bat 能识别离场（心跳与 pagehide 未改）；刷新后书 / 页签 / 布局恢复（确认项 1 启用时）。
- [ ] 控制台无报错；无 404（拆分时 `/static/ui.css`、`/static/ui.js` 正常返回 200）。

---

### 3.13 风险与不变量核对

**主要风险与对策**

| 风险 | 说明 | 对策 |
|---|---|---|
| 改 DOM id / 结构破坏旧 JS | 旧代码大量 `getElementById` 与内联 onclick；全部换新类名容易漏接 | 保留关键 id（见 3.11-F）+ 事件委托重写 + 逐板块替换（3.12 顺序）+ 每步回归 |
| 按住按钮被重绘（mousedown/mouseup 不同节点） | `jobPointerDown` 原只挂在 `#jobBox`；新控制台 / JobBar / 状态栏任务摘要都可能含暂停 / 停止按钮 | 保护范围扩大到 `#jobConsole`、`#jobBar`、`#statusBar` 的暂停 / 停止 / 详情按钮容器；在 `pointerdown` 记录并暂停这些区域重渲染，`pointerup/pointercancel` 后补一致渲染（保留 `jobPendingRender` 机制） |
| JobBar 8 秒逻辑与状态栏摘要不一致 | 两处各自计时会闪烁 | 共用 `S.jobBar.showUntil`（状态栏摘要读同一时间戳）；仅一处轮询跃迁写入 |
| 日志自动滚动关闭后误触自动刷新 / 或该刷新不刷新 | `viewingLogs()` 增加第 6 条件，但滚动事件更新 `S.logAtTop` 不同步 | `scroll` 与 `loadLog` 后统一调用 `syncLogUI()` 重算状态；手动刷新永远可用；开关关闭不阻断手动 |
| 大日志 DOM 重建卡顿 | 300 行 span 重建每次 `loadLog` | 文本签名相同不重建；日志最多 300 行；行号用 CSS counter 不增加节点 |
| 纸面模式对比度 | 六族色文字在浅纸底对比不足 | `.nr-reader--paper` 作用域使用加深 ink 变量（见 3.5.7）；逐一对比度检查 |
| 检查器读取 `P` 内部状态耦合 | 检查器依赖缓存 / 预热字段，改播放代码易脱节 | 只读展示，统一 `renderInspector()` 在播放 / 轮询后调用；取不到显示 `—`，不抛错、不影响播放 |
| 文件拆分需改 `server.py` | 用户未授权前不能动后端 | 待确认（0.4）；不确认则保持单文件交付；若拆分，静态挂载一行且不动 API |
| 新存储键过多 | 风格定义要求确认 | 全部读写成 `safeLS`，不允许则仅内存；默认值统一 |
| 双强制 Switch 语义误解 | 用户可能以为「强制重合成」也重标注 | 每个 Switch 文案明确写「仅一键 / 仅…生效」；确认框文案按实际动作；`mux` 不读 |
| 上传中止竞态 | abort 后 fetch reject 被当作失败 | 捕获 `AbortError` 单独走 `已取消上传`；token 防旧响应回填 |
| 种子弹窗关窗后旧请求返回 | 异步结果渲染到已关闭弹窗 / 污染状态 | `S.seedToken` 校验 + `seedState.open` 检查；关闭即 token++；重新打开清空 |
| 服务 Popover 重建导致下拉失焦 | 1.2s 轮询重建 select 会让打开的菜单关闭 | 下拉选项签名不变不重建；只在 `!document.activeElement.contains` 或选项签名变化时重建；按钮只在属性变化时更新 |
| 命令栏 / 状态栏高频重绘 | 每 1.2s innerHTML 会闪、丢焦点 | 全部签名 diff + 定点属性更新 |
| 风格对比度默认值 | `--text-dim #72828F` 在 `--bg-panel-2` 上是否达 4.5:1 需实测 | 实测后若不达标，把 `--text-dim` 调为更亮值并把变更记入附录 D；但先以风格定义给定值为准，且只用在 ≥12px / 非关键处 |
| 书头 `midEllipsis` 重计算 | 窗口缩放 / 字体加载后需重算 | `ResizeObserver` 节流重算或纯 CSS 右侧省略兜底（JS 不可用时仍有 title 全路径） |

**不变量核对（风格定义第 5 节 + 1.7 清单）**

| 不变量 | 本方案落点 |
|---|---|
| 接口路径 / 请求体 / 响应字段 | 3.5 各请求体注明与旧接口一致；3.11-F 明确不动后端；快速对照表 1.5 |
| `work/out/logs` 数据格式 | 3.11-F 不动后端与存储；下载链接沿用 `/api/book/{bid}/output/{fmt}` |
| 看门狗心跳 / `/api/ui/alive` | 3.5.13、3.6-10、3.10 轮询失败表；`pagehide`/`visibilitychange` 保留；`viewingLogs` 只影响日志，不影响心跳 |
| `nr_lite_bid` / `nr_lite_sel_<bid>` / `nr_lite_prefetch_ahead` | 3.5.5 勾选语义；3.5.13 预生成；3.6-2 打开恢复；3.11-F 兼容 |
| 全书单音色 | 书头 KeyValue 音色只读；批量设置只读 + Badge `全书统一`；无任何更换音色入口 |
| 68 情绪词 | 3.3.5 全表；编辑稿 datalist 由同一常量填充；未知词不阻断（虚线灰条 + title 说明） |
| 种子作废规则 | 3.5.15：直接设置 / 使用试听 / 恢复默认均按 `invalidated` 刷新书与已合成；有已合成章节先 Confirm；换种子 / 恢复默认均由后端 `invalidate_all_chapters` 处理，前端不自行假作废 |
| 预取两层缓冲 | 3.5.13 预生成 stepper 与 3.5.10 设置共用 `P.ahead` 与 `nr_lite_prefetch_ahead`；`HOT_KEEP=3`；toast / title 说明前 3 条放内存其余落盘 |
| 任务与朗读显存互斥 | 任务运行中仅 `kind==='tts'` 允许直接朗读（`jobBlocksPlayback`）；启动服务由后端自动停另一个服务；Popover 互斥提示；启停 / 切换模型任务中禁用 |
| 日志最新在上 | 任务日志 `logs.slice().reverse()`；app/llm/tts 服务端已倒序；LogConsole 顶部对齐、滚离顶部保持位置 |
| 自动刷新条件 | `viewingLogs()` 六条件（原五 + `S.logAuto`）且 ≥1500ms；轮询节拍 1.2s 不变 |
| 按住按钮保护 | 3.5.10-B、3.5.11 统一 pointerdown/pointerup 机制 |
| 停止网页.bat | 3.11-F、3.12 回归项；不改 `/api/ui/alive` 与 pagehide |
| 页面隐藏 / 最小化不误停任务 | 看门狗规则不动；轮询 `vis=0` 心跳仍发；隐藏 600s 才判离场（原行为保留） |

---

## 4. 附录

### 附录 A · 现有控件 / 行为 → 新位置追踪矩阵（121 项，逐项无遗漏）

> 类型：**保留**=功能不变仅换位置或样式；**升级**=保留功能并增强（确认、状态、提示、可访问性）；**合并**=与其它项合并为新组件；**重命名**=文案/名称调整；**清理**=移除死代码/死节点。行号均指 `app/static/index.html`（2333 行版本）。

#### A.1 命令栏 / 全局

| # | 旧元素 / 函数（行号） | 功能 | 新位置（v2.0 工作台） | 类型 |
|---|---|---|---|---|
| 1 | `☰ 书架` `toggleAside`（:225, :424） | 显隐侧栏 | 命令栏最左 IconButton `menu`（24×24）；状态写入 `S.sidebarCollapsed` 并持久化 `nr_lite_sidebar`（待确认）；`Ctrl+B`；`aria-expanded` | 升级 |
| 2 | `h1 小说朗读 · 情感单音色`（:226） | 品牌 | 命令栏 IconButton 后 16px accent Logo + 14px/600「小说朗读」；**去掉**「· 情感单音色」副标题（业务属性移入书头） | 重命名 |
| 3 | `#svcLlm` 状态点/名称/状态文字（:227, :543-576） | 标注模型状态 | 命令栏右侧 LLM 服务灯（LED 6px + `LLM` + 状态短词 `运行中/已停止/需重启`），点击打开**服务 Popover**；`data-svc="llm"`、`aria-haspopup="dialog"`、按压保护 | 升级 |
| 4 | `#llmModelSel` + `changeLlmModel`（:227, :556-576, :610-621） | 选标注模型 | 服务 Popover · LLM 段 Select（28px 高，同接口、同 toast 规则）；`restart_required` 时显示 `需重启生效` Badge | 升级 |
| 5 | LLM 启停 `svcAction('llm', …)`（:546-555, :589-608） | 启停标注模型 | 服务 Popover · LLM 段操作按钮（运行中→「停止」/已停止→「启动」，带 loading 与互斥说明；任务运行中禁用并给 title） | 升级 |
| 6 | `restart_required`「·需重启」（:573-576） | 切换待重启提示 | 服务 Popover · LLM 段 `当前已选` 行 Badge `需重启生效` + 提示句；命令栏服务灯状态文字同步显示 `需重启`（warn） | 保留 |
| 7 | `#svcTts` 状态点/名称/状态（:228, :578-579） | 语音服务状态 | 命令栏右侧 TTS 服务灯（LED 6px + `TTS` + `Q8_0` 量化短名 + 状态短词）；点击打开服务 Popover 定位到 TTS 段 | 升级 |
| 8 | TTS 启停按钮（:548-552） | 启停语音服务 | 服务 Popover · TTS 段操作按钮（同 LLM 的 loading/互斥/禁用规则） | 升级 |
| 9 | `#svcTts.title` 模型文件/标签（:579, `ttsModelLabel` :437-443） | 模型信息 | 服务 Popover · TTS 段 KeyValue「当前模型」`tts_label`/`tts_model`（等宽 11 折行）+ `title`；命令栏只显示量化短名 | 升级 |
| 10 | `#chipGpu` 显存条/文本（:230, :580-583） | 显存用量 | 命令栏显存 Meter（`used/total MB` 数值 + 4px 条，宽 96；`free < min_free_vram_mb` 时 warn/err 变色，`title` 给出全部三项与阈值） | 升级 |
| 11 | `#chipDisk` 磁盘余量（:231, :584-585） | 磁盘余量 | 命令栏磁盘文本 `I: 余 123.4G`（等宽 11；`free_gb < 5` 时 warn 色 + `!` 前缀，`title` 列所有盘）；≤1200 隐藏 | 升级 |
| 12 | `toast()` 单实例底部居中（:425-426） | 全局反馈 | 右上角 **Toast 栈**（`top:48px; right:8px; z-index:70` 最多 3 条，超限移除最旧；1px `--line-strong` + 4px 圆角 + `--bg-raised` + 2px 左语义色条 + 图标 + 关闭 20；success/info 3200ms、warning 4000ms、error 6000ms；success/info/warning `role="status"`、error `role="alert"`；每条 `pointer-events:auto`、进入动画 180ms） | 升级 |
| 13 | `PID` 心跳 `pollOnce`（:406, :2261-2300） | 轮询/看门狗 | 不变：1.2s 单链 `setTimeout`，失败退避；每次回包统一走 `renderAll(ov)` 签名 diff（命令栏/书头/任务/状态栏/JobBar/资源管理器计数） | 保留 |
| 14 | `pagehide` sendBeacon（:2317-2319） | 页面离开信标 | 不变（`/api/shutdown` 或既有停止端点） | 保留 |
| 15 | `visibilitychange → pollOnce`（:2320） | 回前台立即刷新 | 不变 | 保留 |
| 16 | `init()`（:2322-2330） | 初始化、恢复上次书 | 保留并扩展：读 `nr_lite_bid` 后恢复 `nr_lite_tab`（默认 `read`）、`nr_lite_sidebar`、`nr_lite_reader_theme`、`nr_lite_synth_open`（4 项均待确认，缺失回默认）；再按既有顺序 `refreshBooks(refresh=1)` → 恢复书 → `ensureReader` → 启动 `pollOnce` | 升级 |

#### A.2 资源管理器 · 已合成语音页签

| # | 旧元素（行号） | 功能 | 新位置（v2.0 工作台） | 类型 |
|---|---|---|---|---|
| 17 | `#synthDir` 折叠根行 `toggleSynthDir`（:236-245, :690-696） | 展开已合成目录 | 去掉折叠根，改为资源管理器顶部 **TabStrip** 的「已合成」页签（`已合成 (M)`，首次切入才 `refreshSynthLibrary(true)` 懒加载；`aria-selected`） | 合并/升级 |
| 18 | `#synthCount` 计数（:241, :703） | 已合成本数 | 页签计数 `(M)` + 列表顶行 `共 N 本`；数据取 `synth_library.items.length` 与 `overview.library_total`（书库页签计数） | 保留 |
| 19 | 刷新按钮 `refreshSynthLibrary(true)`（:242） | 刷新目录 | 已合成页签顶行 IconButton `refresh`（24×24，9s 内 `disabled` 防连点，旋转态） | 升级 |
| 20 | `#synthTree` 列表（:244, :702-742） | 目录树 | 已合成页签列表，占满资源管理器剩余高度 `overflow-y:auto`；每本小说一张紧凑卡片（1px `--line`、2px 圆角、`--bg-panel-2`） | 升级 |
| 21 | 空态文案（:705-707） | 无数据说明 | `EmptyState` 组件（同文案，新增「去书库」按钮切回书库页签） | 保留 |
| 22 | 小说文件夹行 `openBook`（:719-724） | 打开书 | 卡片标题行：左侧折叠按钮 `toggleNovelFolder`（chevron 折叠箭头）+ folder 图标 + 书名按钮（点击 `openBook` 打开书，14px/600）；整行 28px 高 | 保留 |
| 23 | 徽章「已合成 N 章」（:726） | 合成进度 | 卡片信息行 Badge `已合成 N 章`（`synth_done/chapter_count`；`!chapter_count` 时显示 `已合成 N 章` 仍保留） | 保留 |
| 24 | 总时长（:727） | 时长 | 同一信息行等宽文本 `fmtDur(duration_s)` | 保留 |
| 25 | 「听到 第N章」+ title（:728） | 朗读断点 | 同一信息行 Badge `听到 第N章`（`progress.chapter`，`title` 续播说明） | 保留 |
| 26 | 成品下载 `.dl`（:710-711） | 下载 | `DownloadChip`：标题行末尾或展开区成品列表，每项 = 格式 Badge（`M4B`/`MP3`）+ 文件名（中间省略，`title` 全名）+ 大小 + 下载 IconButton（`download` 包裹，点击不触发 `openBook`） | 升级 |
| 27 | 「未封装」（:729） | 无成品 | 卡片信息行灰字 `未封装`（`--text-dim`） | 保留 |
| 28 | 「▶ 继续收听」`continueListening`（:731, :744-755） | 续听整本 | 卡片操作行主按钮 `▶ 继续收听`（primary 28px）；逻辑保留（切书→`state.chosen=null` 全选→`ensureReader`→`startPlay`），新增切全选 toast `已切到《书名》并选中全书，从第N章续播` | 升级 |
| 29 | 「查看目录/收起目录」`toggleNovelFolder`（:732, :697-701） | 展开目录详情 | 卡片操作行 ghost 按钮（`aria-expanded`）；展开状态 `S.synthOpen[id]` 并持久化 `nr_lite_synth_open`（待确认） | 升级 |
| 30 | 展开区：路径、成品、播放列表、章节 details（:734-739） | 目录信息 | 展开块（`--bg-inset` 底，1px 顶线）：① 路径行（等宽 11 + 复制 IconButton）② 成品列表（每格式一行 `format / file / size`）③ 播放列表（m3u 文件）④ 「已合成章节 (N)」折叠列表 `max-height:180px; overflow:auto`（只渲染前 300 条，`chapters_total` 超出提示 `仅显示前 300 章`） | 升级 |

#### A.3 资源管理器 · 书库页签

| # | 旧元素（行号） | 功能 | 新位置（v2.0 工作台） | 类型 |
|---|---|---|---|---|
| 31 | `#q` + 搜索按钮 + 回车（:249-250） | 搜索书库 | 两个入口共享 `S.lib.q`：① 资源管理器书库页签搜索行 Input（高 26，带搜索图标）② 命令栏中部全局搜索 Input（宽 `clamp(180px, 22vw, 320px)`，`title` 提示「搜索书名/作者/分类，Enter 立即刷新」）。Enter → `refreshBooks(1)`；点清除 → `refreshBooks(0)`；两处输入框通过 `syncLibInputs()` 同步 | 升级 |
| 32 | `#libCat` 分类筛选（:253, :640-650） | 分类 | 书库页签筛选行 Select（高 26，占 40%）；`S.lib.cat` | 保留 |
| 33 | `#libSort` 排序（:254-260） | 5 种排序 | 筛选行 Select（高 26，占 60%，5 项同顺序：最近听/最近更新/书名/章数/大小）；`S.lib.sort` | 保留 |
| 34 | `#fileLabel` 上传 `uploadFile`（:263, :789-801） | 上传导入 | 书库页签底部 `+ 导入书籍` 按钮 → **导入 Dialog**（`导入书籍`，上传文件页：拖拽区/点击选文件/扩展名白名单同后端/上传中进度/失败错误块/成功刷新书库并打开） | 升级 |
| 35 | `#libCount` 空节点（:264） | 无实际功能 | **删除**；计数改由页签 `书库 (library_total)` 与分页行 `第 a–b 本 / 共 N 本` | 清理 |
| 36 | `#booklist` 书卡（:267, :656-676） | 书列表 | 书卡改为紧凑行卡（高 28–44：标题行 + 信息行，无圆角大卡）；listbox/option 语义；↑↓ 移动、Enter 打开；整表只在 `refreshBooks` 时替换，勾选/打开不走全量重绘 | 升级 |
| 37 | 书名、作者、分类、章数/字数/大小（:670-672） | 书信息 | 书卡两行：第一行 `EXT` Badge + 书名（14px/500，省略）+ 右侧来源图标；第二行 `作者 · 分类 · 第N章 · N字 · N MB`（等宽 11，`--text-dim`） | 保留 |
| 38 | 徽章 已标/已合成/听到（:665-668） | 进度 | 书卡徽章行（Badge 16px 紧凑：`已标 a/b`、`已合成 c/d`、`听到 d`） | 升级 |
| 39 | 当前书 active（:669） | 选中态 | `.is-active`：左 2px `--accent` + `--accent-soft` 底 + 书名 `--text-hi` | 保留 |
| 40 | 「没有匹配的书」（:661） | 空态 | `EmptyState`（`没有匹配的书` + 副文「换个关键词，或清除筛选」+ 按钮 `清除筛选` 与 `导入书籍`） | 升级 |
| 41 | 分页 pager `pageMove`（:268-272, :651-655） | 翻页 | `Pager` 组件（28px 高；`上一页 · 第 a–b 本 / 共 N 本 · 下一页`；每页 60 不变） | 保留 |
| 42 | 本地路径 `#pathInput` + `openPath`（:274-275, :780-788） | 按路径打开 | **导入 Dialog**「本地路径」页：Input 占位同旧文案 `填 .txt / .epub / .chm 的完整路径`，`Enter` 或「打开」调用既有 `openPath` 逻辑；错误 inline 显示不 alert | 升级 |

#### A.4 主区 · 书头 / 批量制作 / 任务 / 状态栏

| # | 旧元素（行号） | 功能 | 新位置（v2.0 工作台） | 类型 |
|---|---|---|---|---|
| 43 | `#empty` 空态（:279） | 未开书提示 | 工作区空态 `EmptyState`（大号 `book-open` 图标 + 「选择一本书开始」+ 说明 + `导入书籍` / `刷新书库` 按钮） | 升级 |
| 44 | `#bkTitle`（:283, :812） | 书名 | `BookHeader` 第一行：书名 18px/600 `--text-hi`（单行省略，最大 40% 宽，`title` 全称）+ 格式 Badge（`meta.ext` 大写，18 高） | 保留 |
| 45 | `#bkMeta` source（:283, :813） | 来源路径 | `BookHeader` 第一行路径（等宽 11 `--text-dim`，flex 1，**中间省略** 首 18 + `…` + 尾 28，`title` 完整路径 + 后随 24×24 复制 IconButton → toast `已复制路径`）；≤900 隐藏 | 升级 |
| 46 | `#bkDl` 下载（:284, :822-823） | 成品下载 | `BookHeader` 第一行右 `DownloadChip` 列表（每成品一项，最多显示 2 个，更多折叠 `+N`；无成品不占位）；后随 `批量制作` primary sm（高 26，图标 `zap`，点击 `switchTab('batch')` 并聚焦参数 Panel 主按钮） | 升级 |
| 47 | `#bkStats` 7 种统计（:286, :814-821） | 书统计 | `BookHeader` 第二行 KeyValue 横排（高 24，项间 1px `--line-faint` 竖线）：`章节` `summary.chapters`、`字数` `fmtChars(summary.chars)`（title 精确值 + `script_chars/synth_chars`）、`情绪稿` `{script_done}/{chapters}` + 40×4 迷你 Progress（`--ok`）、`语音` `{synth_done}/{chapters}` + 40×4 迷你 Progress（`--accent-2`）、`待拼接`（仅 `pending_join>0`，Badge warn）、`条目` `summary.lines`、`音频时长` `fmtDur(duration_s)`、`音色` `ov.voices` 按 `book.voice` 查 `label`（找不到回退 id → `voice_default`） | 升级 |
| 48 | `#btnPlay` + 4 态文案（:289, :1583-1607） | 播放/暂停 | 状态栏左端主播放 IconButton（32×32，`play`/`pause`/`loader` 三态；「▶ 继续」「⏸ 暂停」「▶ 朗读」「⏳ 准备中」四态映射为图标+aria-label+title） | 保留/升级 |
| 49 | `#btnPlayStop`（:290） | 停止朗读 | 状态栏停止 IconButton（28×28，`square`；未播放时 disabled） | 保留 |
| 50 | `#playInfo` 4 种文案（:291, :1593-1603） | 播放位置信息 | 状态栏中段第一行：`第N章 · 第i/n条` + 单行省略条目预览（`--text`）；下面 2px mini Progress；窄屏只留 `i/n` | 保留 |
| 51 | `#prefetchAhead` + `setPrefetchAhead`（:292, :1445-1455） | 预取条数 | 状态栏「预生成」stepper（宽 96：`预生成` 标签 + `−` + 输入 2 位 + `+`；持久化键仍为 `nr_lite_prefetch_ahead`，clamp 范围原样）；批量制作参数 Panel 同步一个同值 stepper | 升级 |
| 52 | `#playStatus`（:294, :1577-1581） | 播放状态 | 状态栏第二行状态文字（`--ok`/`--warn`/`--text-dim` 三色，同逻辑：`朗读中 · 已备好 N 条`/`预生成中…`/`已停止`） | 升级 |
| 53 | `#btnAuto` `runAuto`（:297, :1415-1418） | 批量生成 | 批量制作页签参数 Panel 主按钮「批量生成有声书」（primary，高 32）+ `BookHeader` 第一行右「批量制作」primary sm（高 26，切到批量制作页签并聚焦参数 Panel 主按钮）；批量生成前按 3.5.17 的确认规则（仅开启强制 Switch 时）弹 ConfirmDialog | 保留/升级 |
| 54 | `#voiceInfo`（:298, :824-825） | 音色显示 | `BookHeader` 第二行 KeyValue「音色」`Serena · 温暖柔和的女声`（`ov.voices` 按 `book.voice` 匹配 `label`，回退 id→`voice_default`）+ 批量制作参数 Panel「朗读设置」只读行 | 合并 |
| 55 | `#seedBadge` + `refreshSeedInfo`（:299, :1975-2001） | 种子显示/入口 | 批量制作参数 Panel「朗读设置 · 种子」行（当前值等宽 + 默认/自定义 Badge + `修改/试听…` 按钮）+ 种子弹窗组 1 当前种子卡；书头不再放种子徽章 | 合并/升级 |
| 56 | `#fmtM4b` / `#fmtMp3`（:300-301, :1402-1405） | 格式选择 | 批量制作参数 Panel「输出格式」：两枚 Checkbox 28px（`M4B 有声书` / `MP3 分段`，第一项默认勾选，与旧 `fmts()` 默认 `['m4b']` 一致；后端 `/mux` `/auto` 空 formats 仍回退 `["m4b"]` 不改）；空选时 inline warn `至少选一种输出格式` + 任务按钮禁用，不再静默回退 | 升级 |
| 57 | `#forceAll`（:302） | 强制重做 | 拆为两枚 Switch（待确认）：`强制重标注`（说明 `忽略已有情绪稿，所选章节全部重新标注（仅「一键 / 仅标注情绪」生效）`）与 `强制重合成`（说明 `忽略已有逐条音频，所选章节全部重新合成（仅「一键 / 仅合成语音」生效）`），开启时行左 2px `--warn`；提交时按 3.5.17-A 的 4 条强制场景弹 ConfirmDialog | 升级 |
| 58 | `#selInfo`（:303, :1110-1111） | 已勾选说明 | 三处同源（`S.chosen`）：① TabStrip 右侧**范围胶囊** `范围：已选 k/N 章`（点击跳章节管理）② 章节管理标题栏 `已勾选 {k}/{N} 章` ③ 批量制作「处理范围」块（`全部 N 章`/`已选 k 章` + 估算耗时）。完整长句保留在 `title` 与确认弹窗正文 | 升级 |
| 59 | `#btnScript` / `#btnTts` / `#btnMux`（:305-307, :1419-1422） | 单步任务 | 批量制作参数 Panel 底部三枚次级按钮：`仅标注情绪` / `仅合成语音` / `仅封装成品`（映射 `/script`、`/tts`、`/mux`；仅标注/仅合成不传 formats，仅封装传 `fmts()`；`/script` `/tts` 忽略 formats） | 重命名/升级 |
| 60 | `startJob` 先停朗读（:1406-1414） | 启动任务 | 逻辑保留：启动前 `stopPlay()`；提交瞬间按钮 loading + 禁用；`/auto` 传 `{chapters, formats, force_script, force_tts, tts_model?}`——**只传后端读取的字段**，不再塞 `force`/`force_tts` 冲突键 | 保留 |
| 61 | `#jobBox` 任务卡（:309, :1870-1922） | 任务进度/控制/日志 | 批量制作右栏 **任务控制台** Panel（占满剩余高度，独立滚动，不随参数 Panel 滚走）+ 全局 **JobBar**（32px，跨页签常驻）+ 状态栏任务摘要；`jobBox` 旧节点删除 | 升级 |
| 62 | 任务头部 kind/状态/暂停继续停止（:1888-1896） | 任务状态与操作 | 任务控制台头部（36px）：左 `book_resolve` 书名（`job.book_id` → 书库标题，缺省 `bid`）+ `kind_label` + 状态 Badge（`running` 青脉冲 / `paused` 黄 / `ok` 绿 / `error` 红 / `stopped` 灰）；右三按钮（`暂停/继续` 切换、`停止`）；JobBar 只保留暂停/停止两枚 24px 图标按钮 | 升级 |
| 63 | 步骤胶囊 `.jsteps`（:1897） | 自动任务步骤 | 任务控制台「步骤流水线」：横向 4 段（`标注 → 合成 → 拼接/封装 → 完成`，仅 `auto`；单步任务只有 1 段），每段 = 8px LED + 名称 + 等宽 detail（`pipeline.steps[]` 的 `label/detail/state`）；当前段 `--accent`，完成 `--ok`，失败 `--err` | 升级 |
| 64 | 进度条 `.jbar`（:1898） | 进度 | 任务控制台 `Progress` 6px + 右侧等宽百分比（`pct` 取 `unit_i/unit_n`，无单位时示 indeterminate 条纹）；JobBar 4px 底部迷你条；状态栏任务摘要只需百分比文本 | 升级 |
| 65 | 元信息 `.jmeta`（:1899-1906） | 步骤/章节/单位/已用/剩余/速度 | 任务控制台 KeyValue 网格 2 列（等宽 11）：`阶段` `phase`、`进度` `unit_i/unit_n unit_name`、`章节` `chapter_i/chapter_n`+`chapter_title`、`章内` `ch_unit_i/ch_unit_n`（`ch_unit_n>0` 才显示）、`已用` `fmtDur(elapsed_s)`、`剩余` `fmtDur(eta_s)`、`速度` `unit_i/elapsed` + 速度格式化、`开始` `HH:MM:SS(started)`；`message` 单行省略 | 保留 |
| 66 | 错误行（:1907） | 任务错误 | 任务控制台错误块（`--err-soft` 底 + 3px `--err` 左条 + 多行折行等宽 12，可复制）+ 首次出现时 toast（error 3200ms）；`job.result.error` 同步 | 升级 |
| 67 | `.joblog` 日志（:1908） | 任务日志 | 任务控制台「任务日志」区（高 180px，`--bg-inset`，等宽 11/1.6，**最新在上**，上限 160 行由后端 `deque(maxlen=160)` 截取，前端只渲染最新 40 行快照）；新行在顶部插入；用户上翻 >4px 暂停跟随并显示「回到最新」 | 升级 |
| 68 | 重绘保护 `jobPointerDown/jobHtmlSig`（:1870, :1910-1921, :2303-2315） | 防点不到按钮 | 保留并扩展为 `interactGuard(el)`：任务控制台、JobBar、状态栏任务按钮、服务 Popover、Toast 关闭按钮；`pointerdown` 落入其后 400ms 内跳过重绘；签名保持 `jobHtmlSig` 对比，签名未变不写 DOM；每 1.2s 轮询只更新文本与 progress 的 style，不整块 innerHTML | 保留 |
| 69 | `jobAction`（:1923-1932） | 暂停/继续/停止 | 逻辑保留；任务控制台按钮为文字+图标（`暂停`/`继续`/`停止任务`），JobBar 为 24px IconButton（`pause`/`play`/`square`）带 title；`stopping` 时停止按钮禁用并显示 `停止中…` | 升级 |
| 70 | 任务跃迁刷新与 toast（:2277-2284） | 完成后刷新 | 保留：`lastJobStatus` 变化时触发 `refreshBooks`(若书库页可见)/`refreshSynthLibrary(true)`(若已合成页可见)/`refreshBook`；toast 规则同旧（完成/失败/停止），新增 JobBar `showUntil = Date.now()+8000`，状态栏任务摘要同 8s 窗口 | 保留 |

#### A.5 主区 · 页签 / 阅读 / 章节管理 / 运行日志

| # | 旧元素（行号） | 功能 | 新位置（v2.0 工作台） | 类型 |
|---|---|---|---|---|
| 71 | `.tabs` 3 页签 `switchTab`（:310-314, :2109-2117） | 页签切换 | 主区顶部 **TabStrip** 32px：`阅读` / `章节管理` / `批量制作` / `运行日志` 四页签（矩形，2px 底圆角；选中顶 2px `--accent`；`role="tablist"`，←→/Home/End）；`S.tab` 持久化 `nr_lite_tab`（待确认）；切换时同步 URL hash 可选 | 升级 |
| 72 | 阅读页 `#panelRead`（:315） | 阅读布局 | 阅读页签变为 **三栏**：目录 Panel（280）| 阅读 Panel（flex）| 检查器 Panel（280，默认折叠，见 3.5.8） | 升级 |
| 73 | 侧栏 `章节目录` + `#chSideInfo`（:317-320） | 目录信息 | 目录 Panel 标题栏 32px：`章节目录` + 计数 `#chSideInfo`（`共N章 · 已选k` 紧凑）+ 全选/清空按钮；面板底常驻图例（LED 绿=已标注 / LED 青=已合成） | 升级 |
| 74 | 全选/清空 `toggleAll`（:321-322, :1388-1393） | 勾选范围 | 保留逻辑：`全选`（当前筛选/搜索态全选）与`清空`；执行后调用 `syncScopeUI()` 同步：目录行勾选、TabStrip 范围胶囊、章节管理计数、批量制作范围块；不重绘树 | 保留/升级 |
| 75 | 本书搜索 `#bkSearch`/`doBookSearch`/`clearBookSearch`（:324, :966-991） | 篇名+正文搜索 | 目录 Panel 内搜索行（Input 24px 高 + 搜索/清除）；搜索态：目录体替换为 `.nr-sres` 结果列表（上限 200，命中数头 `找到 N 处` + `退出搜索`）；请求中 Skeleton（>300ms 才显示）、失败错误块 + 重试；章节管理页签同步搜索态 | 升级 |
| 76 | 搜索态结果项 `searchResultItemHtml`（:992-1003） | 结果展示 | `.nr-sres` 行（高 28–44）：命中类型徽标（`篇名`/`正文`）、所在章号+标题、片段高亮 `<mark>`、字数；点击跳转该章并 `ensureReader` 定位；**无复选框**（避免误勾） | 升级 |
| 77 | 面包屑 + 分类行 + 篇目行 `chapItemHtml`（:892-952） | 分级浏览 | 目录 Panel 分级树：面包屑行（sticky，高 28，`全部 / 分类 / 子目录`）+ 分类行（高 28，chevron + folder + 名称 + 子项计数）+ 篇目行（高 28，LED×2 + 章号等宽 11 + 标题省略 + 字数）；悬停 `--bg-raised`，选中/当前章 `.is-current` 左 2px accent | 升级 |
| 78 | 双状态点 title（:949） | 标注/合成状态 | 篇目行左侧 2 枚 6px LED：绿 `--ok`=已标注、青 `--accent`=已合成；`title` 完整说明（`已标注 · 已合成`/`已标注 · 未合成`/`未标注`）；章节管理里升级为 LED + 文本 Badge | 升级 |
| 79 | 分页 `sidePageMove`（:927-934, :1047-1051） | 目录翻页 | 目录体底部 `Pager` 28px（每页 100 不变；`第 a–b / 共 N 章`）；图例在分页下方 24px 常驻 | 保留 |
| 80 | 章节行复选框 `toggleOne`（:945, :1394-1400） | 勾选章节 | 保留逻辑：行前复选框热区 24×24；`Shift` 连选由 `lineCheck` 独立负责（阅读条目）；勾选后 `syncScopeUI()` 局部更新，不重建树；`title` 改准确（`勾选本章进入批量范围`） | 升级 |
| 81 | `#readerHead` `renderReaderHead`/`stepChapter`（:328, :1219-1248） | 章头/上下章/标注本章 | 阅读 Panel 标题栏 32px：左 `第 {idx} 章` + 章名（省略）+ 元信息（`{chars} 字 · {lines} 条 · 状态`）；右：**无稿时** `标注本章` secondary sm（点击 `redoScript(idx)` 直接 POST `script {chapters:[idx], force:true}`，不弹确认、不覆盖已有稿；任务中按规则禁用/提示）、**有稿时** `编辑情绪稿` ghost sm（打开编辑弹窗）、`上一章`/`下一章` 24px IconButton、`目录`（仅 ≤1100 显示，开目录抽屉）、检查器开关（仅 ≥1200 显示）、`纸面` 模式按钮 | 升级 |
| 82 | `#readerTool` 选段工具条（:329-336, :1316-1342） | 本章全选/朗读所选/清空 | 阅读工具条（高 32，`--bg-panel-2` 底）：`全选本章` / `朗读所选 (k)`（primary sm，k=0 禁用）/ `清空选择` + 右侧提示「已选 k 条」；`lineCheck` Shift 连选提示 `title` | 保留/升级 |
| 83 | 未标注原文 `.reader-note` + `.rawpara`（:1256-1263） | 原文阅读 | 提示条（`--warn-soft` 左条 3px + 文案 `本章还没有情绪稿，以下是原文。标注后可按情绪朗读。` + 按钮 `标注本章`）+ 原文段落 18px/1.9 44em 阅读字体，段间距 0.9em | 升级 |
| 84 | 标注条目 `.rline`（:1266-1275） | 逐条展示/选段/朗读 | `.nr-line` 三栏网格（`24px 复选框 | 序号 18px 等宽 | 正文`）：情绪 Badge（六族色，`ink` 由 `--emo-*` 映射）、阅读字体正文 18px/1.9、右侧常显 `从这里读` 按钮（icon `play` only 直到 hover? 规范：≥1100 文本+图标，<1100 icon-only）；选中 `.is-sel`、播放 `.is-playing` 左 2px `--accent` + `--accent-soft`；行高自适应 | 升级 |
| 85 | `lineCheck` Shift 连选（:1301-1315） | 连选 | 保留：点击复选框后 `Shift` 从上次点击锚点范围选中；`syncReaderTool()` 更新工具条 k 与批量范围（若章节范围被改） | 保留 |
| 86 | `playFrom` 从这里读（:1273, :1343-1346） | 起播 | 保留逻辑：以当前勾选或本条为起点；按钮收敛为 `.nr-playone` 常显，点击 `playFrom(ch, idx)`；无选中时直接读本条并清空手动选择 | 升级 |
| 87 | `highlightPlaying` 行高亮+滚动（:1347-1358） | 播放跟随 | 保留：`.nr-line.is-playing` + `scrollIntoView({block:'center'})`（`prefers-reduced-motion` 时 `auto`）；同时更新检查器「当前条目」与状态栏 | 保留 |
| 88 | 加载中/加载失败（:1208, :1216） | 章加载反馈 | 加载：Skeleton 6 行（延迟 300ms 出现，避免闪烁）；失败：错误块 `--err-soft` 左条 + `重试` 按钮；空章：`EmptyState` 小号「本章没有可显示的内容」 | 升级 |
| 89 | `ensureReader` 断点/首章定位（:1169-1186） | 自动打开章 | 保留：当前无选中章时按 `progress.chapter` 或 0 打开；搜索跳转调用同一入口 | 保留 |
| 90 | `#panelChapters` 章节明细（:340, :1070-1163） | 管理表 | 「章节管理」页签 Panel：标题栏 32px（标题三态 `章节目录`/`全部章节`/`搜索结果` + 面包屑 + `已勾选 {k}/{N} 章`）；内容：搜索态提示条 / 分类卡片网格（`repeat(auto-fill, minmax(200px,1fr))`，4px 圆角，标题行 28）/ DataGrid；底部分页条 28px | 重命名/升级 |
| 91 | 搜索态表格（:1116-1126） | 搜索结果表 | 复用新 DataGrid；顶部提示条 `正在显示「q」的搜索结果（N 篇）` + 退出；章名旁微标 `篇名命中/正文命中`；空态 `没有找到「q」` + `退出搜索` | 升级 |
| 92 | 分类卡 `.catcards/.catcard`（:1133-1146） | 分类层 | 紧凑分类卡片：1px `--line`、**4px 圆角**、`--bg-panel-2`、padding 8 10、标题行 28px；`folder` 图标 + 名称 + 子项计数，第二行迷你进度条 + 标注/合成摘要；`Enter`/点击进入子分类或篇目表 | 升级 |
| 93 | 明细表 10 列 `chapterRowHtml/detailTableHtml`（:1071-1095） | 章状态表 | **DataGrid**（最小宽约 980px 外层横向滚动；表头 28 sticky `--bg-panel-2`；行高 28；数值右对齐等宽；10 列固定顺序：`复选框 32` `章号 56` `章节名 auto(min160)` `字数 64` `块 48` `条目 96` `情绪标注 96` `语音合成 136` `时长 72` `操作 108`；`块` 列遇 `fallback_blocks>0` 在章名旁加 warn LED；`语音合成` 列 LED+文本 `已合成/逐条已合成+待拼接/逐条 x/y/未合成`） | 升级 |
| 94 | 行操作 看/改稿、重标、重合成（:1084-1086, :1423-1428） | 单章操作 | 操作列 3 枚 24×24 IconButton：`edit` 改稿（仅 `script` 存在时显示）、`rotate-ccw` 重新标注（恒有）、`waveform` 重新合成（恒有）；重新标注/重新合成先 ConfirmDialog（文案见 3.5.17-A）；行非交互单元格点击 `readChapter(idx)` + `switchTab('read')` | 升级 |
| 95 | 行运行高亮 `tr.run`（:1072, :1073） | 当前章 | `tr.is-running`：左 2px `--warn` 条 + 8% `--warn` 底 + 章名旁 6px `--warn` LED 脉冲；当前阅读章 `.is-active`（左 2px `--accent` + `--accent-soft` 底）；焦点行 `:focus-visible` 环 | 升级 |
| 96 | 分页 `detPageMove/detailPagerHtml`（:935-941, :1096-1103） | 翻页 | DataGrid 分页条（28px，每页 100 不变）：`‹` IconButton 24 + `第 x/y 页 · 共 n 章（每页 100）` 等宽 11 dim + `›` IconButton 24；翻页 `detPage` 并同步 `browse.sidePage`；列表回顶 | 保留 |
| 97 | `#panelLogs` 日志页（:341-350） | 日志页 | 「运行日志」Panel：标题栏 `运行日志` + 工具条（`刷新` IconButton、`回到最新` 按钮、`自动滚动` Switch）；日志源 TabStrip（4 源）；路径行；`LogConsole` 撑满剩余高度 | 升级 |
| 98 | 4 个日志源按钮（:343-346） | 切源 | 日志源 Tab（高 26；`job` `app` `llm` `tts`；选中顶部 2px accent + `--text-hi`；保留 `data-src` 与 `S.logSrc`；中文短名 `任务` `应用` `标注模型` `语音服务`；`job` 源由前端读 `S.ov.job.logs` 倒序并经 `zhAppLogLine`，其余 3 源走 `/api/logs/source`） | 升级 |
| 99 | `#logPath`（:347, :2221, :2231） | 路径/说明 | 路径行（高 28）：`path` 等宽 11 中间省略 + 复制 IconButton + 自动刷新状态文本（`● 自动刷新中` / `● 自动刷新已暂停`，`title` 写清六条件）；`src=app` 时 `path` 是日志目录（后端返回 `str(LOGS_DIR)`）；`src=job` 显示任务日志说明文字，无真实路径时复制按钮禁用 | 升级 |
| 100 | `#logText` + `setLogText`（:349, :2119-2123） | 日志正文 | `LogConsole`：`<pre>` 等宽 11.5/1.65，`--bg-inset` 底；CSS counter 行号右对齐 36px `--text-mute` 不可选；级别左条 2px（`err`/`warn`）；`setLogText` 仍保留接口，内部按行构建 span；文本变化时重写，默认贴顶（最新在上）；「回到最新」= `scrollTo({top:0})`；复制全部复制原文（不含行号）；空日志 EmptyState「暂无日志」 | 升级 |
| 101 | `loadLog` / `zhAppLogLine` / `zhEngineLine`（:2215-2235, :449-527, :2125-2214） | 日志读取/中文化 | 保留：`/api/logs/source?src=` 返回 `{text, path, zh}`；`zh:true` 直接显示（`llm`/`tts` 服务端已翻译）；`zh:false` 时前端 `zhAppLogLine`/`zhEngineLine` 兜底；请求失败显示错误块 + 重试，不覆盖旧文本 | 保留 |
| 102 | `viewingLogs` 自动刷新（:2253-2258, :2287-2290） | 自动刷新规则 | 保留旧五条件：`S.tab==='logs'`、`S.logSrc`、`#panelLogs` 可见且有高度、`document.visibilityState==='visible'`、`#logText.scrollTop<=4`；**新增第 6 条件** `S.logAuto===true`（自动滚动 Switch）；仍要求距上次 ≥1500ms；不满足时轮询不调 `loadLog`；`S.logAuto` 初始 true、不持久化 | 升级 |

#### A.6 弹窗 / 其它

| # | 旧元素（行号） | 功能 | 新位置（v2.0 工作台） | 类型 |
|---|---|---|---|---|
| 103 | `#editModal` 结构（:355-372） | 情绪稿编辑 | **Dialog · 编辑情绪稿**（遮罩 `--bg-overlay` 无模糊；面板 `--bg-panel`、1px `--line-strong`、4px 圆角、阴影浮层；`width:min(1060px, 94vw); height:min(700px, 88vh)`；标题栏 36px、内容 16、底栏 48；`role="dialog" aria-modal="true" aria-labelledby`；打开聚焦标题或首行 textarea） | 升级 |
| 104 | `renderEdit/addEditLine/delEditLine`（:1945-1964） | 行增删/编辑 | 保留数据逻辑：每行 = 拖拽/序号 + emotion combobox（datalist）+ 自动增高 textarea（1→6 行，`field-sizing:content` 不兼容时 JS 兜底）+ 删除按钮；行左 2px 六族色条（依情绪族）；行数/总字数实时 `N 条 · 共 M 字`；新增行追加到末尾并聚焦；删除行若为最后一行保留空态+「添加一条」 | 升级 |
| 105 | `#emoList` datalist 68 词（:402, :1946-1947） | 情绪候选 | 保留 68 词 `<datalist id="emoList">`（原生只匹配前缀，保持行为；**实现备注**：依赖 `<datalist>` 无法着色；六族色以图例与行左色条呈现，不改变输入控件；如需真正 combobox 筛选是后续可选项，v2 首期不引入，避免与旧输入习惯冲突） | 升级 |
| 106 | `saveEdit` 保存作废刷新（:2093-2106） | 保存 | 保留：`POST /api/book/{bid}/chapter/{ch}`，先清洗（去首尾空白、空行过滤可选）→ 若全部 text 为空则 inline 错误 `情绪稿不能为空`，不发送；保存中按钮 loading；成功后 `r.lines` 为数字用于 toast `已保存 N 条`；关闭弹窗、刷新书详情与当前章、按需刷新书库/章节表；`Ctrl+S` 触发保存；保存失败 inline + toast，不关弹窗 | 升级 |
| 107 | `closeEdit` + Escape（:1965, :2329） | 关闭 | 脏检查（与打开时 JSON 快照对比）：有改动先 ConfirmDialog `放弃未保存的修改？`（确定=放弃并关闭，取消=留在弹窗）；无改动直接关；`Esc` 同路径；关闭后焦点归还 `编辑情绪稿` 按钮；`Ctrl+Enter` 同保存（可选） | 升级 |
| 108 | `#seedModal` 结构（:373-401） | 种子试听 | **Dialog · 种子试听**（同 Dialog 基础样式；`width:min(880px, 94vw); height:min(820px, 90vh)`；四组 `Panel`：① 当前种子 ② 直接设置 ③ 试听 ④ 结果） | 升级 |
| 109 | `openSeedModal/closeSeedModal` + seed GET（:2002-2014） | 打开/读取 | 保留：打开先 GET `/api/book/{bid}/seed` → `{ok, seed, default_seed, custom, voice, engine}` 填组 1/2；打开期间生成 `S.seedState.token` 单调递增；关闭/重开递增使旧响应失效；GET 中 loading；GET 失败 inline 错误 + 重试 | 保留 |
| 110 | `setupDirect/seedDirectHint/seedDirect`（:379-383, :2074-2082） | 直接设置 | 组 2：Input（数字，maxlength 10）+ `设为本书种子` 按钮 + 提示 `范围 0 ~ 2147483647；与当前值相同不发送`；前端 inline 校验（空/非整数/越界）；成功后更新 `S.seed`、组 1、书库与批量制作种子行；若本书已有合成章节 → ConfirmDialog `修改种子会让已合成音频与新种子不一致，确定要改吗？`（确认后仍仅保存种子，不自动重合成）；`seed === default_seed` 且当前自定义时提示可用「恢复默认」；任务运行中禁用编辑并提示（后端同样会 409 `这本书正在跑任务，先停止再改种子`） | 升级 |
| 111 | `#seedText` + 160 限制（:384, :493-496） | 试听文本 | 组 3 Textarea（高度 72，可拖拽）：`maxlength=160`，右下角计数 `n/160`（`--text-dim`，接近 160 变 warn）；空文本时右下 inline `先粘贴一句要试听的文字`；文本内容变更后清空失效的结果标记为 stale（或保留结果但标「基于旧文本」），实现二选一——文档定为**保留结果但标 stale**，避免用户误以为还没生成 | 升级 |
| 112 | `#seedCount` + 随机试听 `runSeedAudition('random')`（:386-387, :2032-2036） | 随机试听 | 组 3 随机段：数量 stepper（1–6，默认 3；`aria-label="随机试听数量"`）+ `随机试听` 按钮（primary）；点击生成 `count` 个互不重复随机合法种子（`crypto.getRandomValues` 或 `Math.random`，范围 0..2147483647），作为 `seeds` 数组一次 POST；结果行 Badge 显示 `随机`；loading 中禁用；失败 inline 错误（完整后端 error 文案） | 升级 |
| 113 | `#seedManual` + 指定试听（:389-390, :2020-2031） | 指定种子 | 组 3 指定段：Input（占位 `种子，多个用逗号分隔，最多 6 个`）+ `试听指定种子` 按钮；前端解析/校验 inline：`先填写种子，多个用逗号分隔` / `种子必须是数字` / `种子范围 0 ~ 2147483647` / `一次最多试听 6 个种子`；去重保序；合法后一次 POST `seeds` | 升级 |
| 114 | `#seedStatus`（:392, :2039, :2046, :2060） | 试听状态 | 组 3 底部状态行（高 24）：LED + 文本（`正在合成试听音频… 3/6` 可用前端逐条未知时统一 `6 个种子试听中…`）+ spinner；错误 inline（`--err` 文案 + 重试按钮重发上次请求）；成功 `试听完成` 3s 后自动淡为 `--text-dim` | 升级 |
| 115 | `#seedResults` 结果/audio/使用此种子（:393, :2047-2059） | 试听结果 | 组 4 结果列表：每行 = `种子`（等宽 12，可点击复制）+ `当前` Badge（与组 1 当前种子相同）+ `默认` Badge（等于 `default_seed`）+ `音高越界` Badge（`pitch_ok===false`，warn，`title` 解释仅提示不自动换 seed）+ 音高基频（`f0` Hz 等宽，可选）+ `duration_s` + `<audio controls preload="metadata" src=url>`（高 32）+ `使用此种子` 按钮（primary sm；已是当前则 disabled 文案 `正在使用`）；单项失败：该行显示 `--err` 文案 `error`，不提供使用按钮；列表变化时旧的 audio 先 `pause()`；新结果到达替换旧结果并回到组 4 顶部；`stale` 时行加 `--text-dim` 与「基于旧文本」微标 | 升级 |
| 116 | `selectBookSeed`（:2063-2073） | 使用种子 | 保留：POST `/api/book/{bid}/seed` `{seed}`；点击即如已有合成章节先 ConfirmDialog（文案同 110），确认后按钮 loading；成功后更新组 1、当前行 Badge→`正在使用`、`S.seed`、批量制作种子行、书库需刷新（若已合成页签可见）；toast `已把种子 12345 设为这本书的固定种子` / 失败 toast + inline | 升级 |
| 117 | `resetBookSeed`（:2083-2092） | 恢复默认 | 保留：POST `{seed: null}`；按钮位于组 1 右侧（`恢复默认种子` ghost sm）；`custom===false` 时 disabled + title `当前已是默认种子`；确认 Dialog `恢复默认种子？` 后 POST；成功 toast `已恢复默认种子 12345`；失败 inline | 升级 |
| 118 | `applySeedInfo/seedInfoText/seedBadgeText/renderSeedBadge`（:1967-2001） | 种子信息渲染 | 迁移：`applySeedInfo(info, bid)` 更新 `S.seed` 并调用 `renderSeedInline()` 写三处：批量制作「朗读设置 · 种子」行、种子弹窗组 1/4 当前标记、无稿书头不再显示；删除 `#seedBadge` 旧 DOM | 升级 |
| 119 | 所有 toast 调用点（散见全文） | 提示 | 统一 `toast(msg, type, ms)` 栈实现；全部既有文案保留（逐条见 3.9 文案对照表）；新增切全选 toast、种子已改、保存成功等见 3.9 | 升级 |
| 120 | `.ghost` 未用、`--purple` 未用（:23, :10） | 死样式 | 清理；新体系令牌与组件类名全新定义（`ui.css`），不沿用旧类名（旧类仅作迁移期对照） | 清理 |
| 121 | 旧 `libCount`（:264） | 死节点 | 删除；由书库页签计数 + 分页行替代 | 清理 |

#### A.7 新增项（风格定义 + 工作台引入，无旧对应；共 21 项）

| # | 新增项 | 位置 | 职责 / 数据来源 | 优先级 |
|---|---|---|---|---|
| N1 | 命令栏 40px 容器 | 全页顶部固定 | 左（侧栏开关 + 品牌）+ 中（当前书下拉 + 全局搜索）+ 右（LLM/TTS 灯 + 显存 + 磁盘 + 导入/设置入口无）；`role="banner"` | P0 |
| N2 | 当前书下拉 | 命令栏中左 | `book-open` + 当前书名（最大 180px 省略）+ chevron；下拉列出最近 10 本（来自 `refreshBooks` 结果按 `last_open`/`mtime` 排序）并提供「打开书库…」；缺 `S.recent` 时只用已加载 `books` 列表 | P1 |
| N3 | 全局书库搜索 | 命令栏中 | Input 高 26，宽 `clamp(180px, 22vw, 320px)`；与资源管理器搜索框共享 `S.lib.q`；Enter→`refreshBooks(1)`；`/` 快捷键聚焦；`Esc` 清除 | P1 |
| N4 | 服务 Popover | 命令栏服务灯下方 | `position:fixed`（由 `getBoundingClientRect` 计算 top/left，最大宽 360，`max-height: 70vh; overflow:auto`）；两段 Panel（LLM / TTS）：状态 KeyValue（`state` `port` `pid` `uptime_s` `exe` `args` `model_path` `mode_label` `selected_label` `selected_mode_label` `error` `detail` `log_path`）、Select 模型、启停按钮、`restart_required` 提示、`log_tail` 最近 6 行等宽、链接按钮「查看完整日志」→ 切到运行日志页签并选对应源；点击外部/Esc 关闭；打开时 1.2s 轮询期间不重绘内部控件，只改文本 | P0 |
| N5 | 资源管理器 TabStrip（书库 / 已合成） | 资源管理器顶部 32px | `已合成` 页签显示 `已合成 (M)`，M 来自 `S.synthLib.items.length`（首次懒加载前显示 `…`）；书库显示 `书库 (overview.library_total)`；`aria-controls` 对应两面板 | P0 |
| N6 | 已合成目录折叠持久化 | `nr_lite_synth_open`（待确认） | JSON 字符串数组（展开的书 id）；内存 `S.synth.expanded{bid:true}`；展开时只渲染该本详情，收起释放；`chapters` 仅前 300 条 | P2 |
| N7 | 资源管理器折叠/抽屉 | ≤1100 抽屉；≥1101 可折叠 | 桌面：宽度 280（`--w 280`），折叠为 0（状态 `S.sidebarCollapsed`，`Ctrl+B`）；≤1100 默认抽屉 `position:fixed; left:0; top:40px; bottom:0; z:40`，遮罩点击关闭，选中书/刷新不自动关（由用户手动关或打开书时关闭——定为打开书时关闭）；`nr_lite_sidebar`（待确认） | P1 |
| N8 | 书头（BookHeader） | 主区工作区最上方、TabStrip 之上? 否——顺序：命令栏(40) → 主区左资源管理器 | 右：书头(BookHeader 72/紧凑 56) → TabStrip(32) → 页签内容。书头包含：标题行、统计行（右上 DownloadChip + `批量制作…` 按钮） | P0 |
| N9 | TabStrip 四页签 + 持久化 | 书头下方 32px | `阅读` `章节管理` `批量制作` `运行日志`；`nr_lite_tab`（待确认）；右侧范围胶囊 | P0 |
| N10 | 阅读三栏 + 检查器 | 阅读页签 | 检查器 280px 右侧只读 Panel，**默认收起**（`S.ui.inspectorOpen=false`，不持久化）；仅 ≥1200 显示标题栏 `panel-right` 开关（≥1400 展开为栏内列；1200–1399 展开为右侧覆盖层，不挤压阅读宽度）；≤1199 不显示；10 项见 3.5.8，打开时随 `pollOnce`/播放/高亮/切章刷新并签名 diff | P1 |
| N11 | 纸面模式 | 阅读 Panel 的 `.nr-reader--paper` 类（只作用 `#readerBody`） | 切换按钮 `sun`/`moon` 在阅读 Panel 标题栏（`aria-pressed`）；变量在 `.nr-reader--paper` 作用域内（`--reader-bg:#F5F1E8` 等）；`nr_lite_reader_theme`（`dark|paper`，待确认）；只改阅读正文区，不改命令栏/资源管理器/状态栏/其它页签 | P2 |
| N12 | 情绪六族 Badge 与图标/行色条 | 阅读条目、编辑弹窗、检查器 | 六族：平静青、喜暖黄、怒红、哀蓝紫、惧紫、急橙（精确色值见 3.3.5）；未知词→中性 `--text-dim` Badge | P1 |
| N13 | 阅读目录常驻图例 | 目录 Panel 底部 24px | 两枚 6px LED + 文字：`已标注`（ok）、`已合成`（accent）；`title` 说明 | P2 |
| N14 | 批量制作参数 Panel | 批量制作左栏 400px | 组：处理范围（全部/已选/估算 `est_script_s`+`est_tts_s`）、输出格式（Checkbox 2 + inline warn）、高级（强制重标注/强制重合成 Switch）、朗读设置（音色只读、种子行+按钮、ffmpeg 灯 `ffmpeg_ok`）、按钮区 4 按钮（批量生成有声书主；仅标注/仅合成/仅封装次）；`overflow-y:auto` | P0 |
| N15 | 任务控制台 | 批量制作右栏 flex | 见 3.5.10 B：空态 → 当前任务 → 结果/参数摘要；控制台保持 `S.ov.job` 最近一次任务（运行/暂停/完成/出错/停止都展示，直到下一次任务覆盖；后端 `overview.job` 刷新后仍返回最近任务则继续展示，无「收起」按钮）；日志 180px 最新在上；结果摘要严格按 `pipeline._task_result_zh` 结构渲染（`script/tts/mux/auto`） | P0 |
| N16 | 全局 JobBar 32px | TabStrip 与内容区之间（工作区 flex 列一行，不覆盖内容），z 20 | 显示条件：`S.ov.job` 存在 且 `S.tab !== 'batch'` 且（`job.status` 为 running/paused/stopping 或 `Date.now() <= S.jobBar.showUntil`）；运行中显示，转入结束（ok/error/stopped）时设 `showUntil=now+8000`；批量制作页签不渲染但 `jobBar.key/showUntil` 照常维护；内容：LED + `kind_label` + `·` + 书名 + `·` + 章节/phase + 4px Progress（max 200）+ 百分比 + `暂停/继续`/`停止` 24px 按钮 + `详情`（切批量制作）；整条复用 `jobPointerDown` 按压保护 | P1 |
| N17 | 任务结果摘要 | 任务控制台底部 | `script`: `标注完成 N/总章 · 条目 K · 字符 C · 用 T`（`skipped` 时补 `跳过 S`）；`tts`: `合成完成 N/总章 · 条目 K · 音色 v · 用 T`（`skipped` 补）；`mux`: `组装完成 · 输出 F 个文件` + 每格式 `format file bytes`（`duration_s` 可选）；`auto`: `script`/`tts`/`mux` 三段均展示（缺失段不显示）+ `outputs` 列表 | P1 |
| N18 | 运行日志工具栏 | 运行日志页签 | 刷新、回到最新、自动滚动 Switch、日志源 Tabs、路径行、复制路径/复制全部、`S.logAuto` 第 6 条件、行号列、级别左条 | P0 |
| N19 | 底部状态栏 44px | 全页底部固定 z 30 | 段序：① 播放 32×32 / 停止 28×28 ② 当前条目 + 72×4 进度 + 状态文字（`朗读中 · 已备好 N 条` 等，见 3.5.13 映射表）③ `定位` 28 IconButton（切阅读页并 `highlightPlaying(true)`）④ `预生成` stepper（控件宽 96，`−/输入/+`，clamp 1..99999，同键 `nr_lite_prefetch_ahead`）⑤ 任务摘要（运行中显示 `{kind_label} {pct}%`，结束后保留 8 秒然后回 `任务 空闲`，点击切批量制作）⑥ 右侧三灯：`● LLM 状态`（点击开 Popover）、`● TTS 状态`（点击开 Popover）、`● 心跳`（`Date.now() - S.lastOvAt < 5000` → 实心 ok `心跳`，否则叉 err `重连中`；`title` 最近轮询成功时间）；≤900 换两行 | P0 |
| N20 | 导入书籍 Dialog | 全局 | 两页 Tab（上传文件 / 本地路径）；拖拽上传；上传中 xhr progress（如可）；关闭时若有上传进行中弹 ConfirmDialog `文件正在上传，关闭会中断上传，确定关闭吗？`；`AbortController` 取消 fetch；成功后 toast + 刷新书库 + 打开书 | P1 |
| N21 | ConfirmDialog + Toast 栈 + 快捷键 + 焦点管理 + 图标 sprite | 全局 | ConfirmDialog 统一 11 场景表（3.5.17）；Toast 栈；快捷键 `Ctrl+B` `Ctrl+S` `Ctrl+1..4`?（可选，不强制）`/` `Esc` `Space` 不进输入框；初期只承诺 `Ctrl+B`、`Ctrl+S`（编辑弹窗）、`/`（全局搜索）；焦点陷阱与归还；图标 sprite 44 枚内联 SVG（3.3.5 全表） | P0 |

### 附录 B · 后端可复用数据字段速查（核对后，2026-12-30）

> 仅列新 UI 会读的字段；`?` 为后端可能为 null/缺省。所有时间单位秒，字节单位字节。

#### B.1 `GET /api/overview`

| 字段 | 类型 / 示例 | 界面落点 |
|---|---|---|
| `llm_online` / `llm_model` / `llm_base_url` | bool / str / str | 兼容保留；新 UI 以 `services.llm.state` 为准，`llm_model` 兜底 |
| `tts_online` / `tts_label` / `tts_info` / `tts_model` | bool / str / obj / str | TTS 灯兜底、服务 Popover 当前模型 |
| `voices[{id,label,gender}]` / `voice_default` | 数组 / str | 朗读设置音色只读（`book.voice` 对应 `id`） |
| `gpu{total_mb, used_mb, free_mb}`（失败时 `null`） | obj/null | 命令栏显存 Meter；`null` 显示 `显存 -` |
| `ffmpeg_ok` / `ffmpeg` | bool / str | 朗读设置底部 LED `ffmpeg 可用/不可用`，`title` 路径 |
| `library_total` | int | 资源管理器「书库 (N)」 |
| `min_free_vram_mb` | int | 显存 Meter 阈值（`free_mb < min` → warn） |
| `job` | `pipeline.snapshot()` 或 `null` | JobBar、状态栏任务摘要、任务控制台、任务跃迁 |
| `services.llm` | 见 B.2 | 命令栏 LLM 灯、服务 Popover |
| `services.tts` | 见 B.2 | 命令栏 TTS 灯、服务 Popover |
| `disk` | `{"I":{free_gb,total_gb}, "C":{...}, ...}` | 命令栏磁盘文本（`I` 优先；`title` 列全部） |

#### B.2 `overview.services.{llm,tts}`（`modelctl.py` `status()`）

公共：`state`（`running`/`stopped`/`starting`/`stopping`/`error`）、`port`、`pid`、`uptime_s`、`error`、`detail`、`log_path`、`log_tail[]`（≤14 行）、`exe`、`args[]`、`model`（文件名）、`model_path`。
LLM 另：`model_label`、`mode`、`mode_label`、`models[{name,path,label,size_mb,mode,mode_label?}]`、`default_model`、`selected_model`、`selected_label`、`selected_mode`、`selected_mode_label`、`restart_required`（bool）。
TTS 另：`models[{name,label,size_mb,exists}]`、`cur_model?`（`overview.tts_model` 同值另给）。
展示规则：`state` 5 态 → LED 颜色与短词（`运行中` ok / `启动中` accent 闪 / `停止中` warn 闪 / `已停止` mute / `异常` err）；`restart_required` → `需重启生效` Badge + LLM 灯短词 `需重启`；`error`/`detail` 非空 → Popover 内错误/详情块。

#### B.3 `pipeline.runner.snapshot()`（`pipeline.py:179-193`）

`kind`（`auto`/`script`/`tts`/`mux`）、`kind_label`、`book_id`、`status`（`running`/`paused`/`stopping`/`ok`/`error`/`stopped`）、`error?`、`message`、`phase`、`chapter_i`、`chapter_n`、`chapter_title`、`chapter_index`、`unit_i`、`unit_n`、`unit_name`、`ch_unit_i`、`ch_unit_n`、`eta_s`（int/null）、`speed`、`elapsed_s`、`paused`（bool）、`stopping`（bool）、`started`（unix 秒）、`ended`（unix 秒/null）、`result`（见 B.4）、`steps[]`（每项 `label/detail/state`，`auto` 4 步）、`logs[]`（最新 40 条，内部 deque 上限 160）、`params{chapters, force, formats, force_tts, tts_model}`（仅这 5 键）。

#### B.4 `job.result` 结构（`pipeline.py:82-114, 572, 636-649`）

| kind | result 形状 |
|---|---|
| `script` | `{chapters_done:int, blocks:int, chars:int, seconds:num, skipped?:int}` |
| `tts` | `{chapters_done:int, lines:int, voice:str, seconds:num, skipped?:int}` |
| `mux` | `{outputs:[{format:str, file:str, bytes:int, duration_s?:num, chapters?:int}], assembled:bool}` |
| `auto` | `{script?:脚本结果, tts?:tts结果, mux?:mux结果, outputs:[同 outputs 项]}`（某步未跑则无对应键；`outputs` 为数组，可能为空） |

#### B.5 `GET /api/book/{bid}`（书详情）

| 字段 | 说明 |
|---|---|
| `id/title/author/category/source/format/chars/chapter_count` | 书名、作者、分类、来源路径、格式（`txt`/`epub`/`chm`）、总字数、章数 |
| `voice` | 本书音色 id（旧版可能无该键 → 回退 `overview.voice_default`） |
| `seed`? `seed_info`? | 种子以 `GET /api/book/{bid}/seed` 为准（B.8） |
| `summary` | `{chapters, script_done, synth_done, pending_join, lines, duration_s, chars, script_chars, synth_chars, est_script_s, est_tts_s}`（含义：`script_chars` 已标注字符，`synth_chars` 已合成字符，`pending_join` 逐条已完成待拼接条数/章节数按实现） |
| `chapters[]` | `{index, title, chars, blocks?, est_script_s, est_audio_s, est_tts_s, script:bool, lines:int, fallback_blocks:int, synth:bool, synth_state:'chapter'|'lines'|'partial'|'', synth_lines_ready:int, synth_lines_total:int, duration_s:num}` |
| `outputs[]` | `{format, file, rel, bytes, mtime, url}` |
| `progress?` | `{chapter, line, ts}`（听到 第N章） |
| `job?` | 仅当 `job.book_id===bid` 时给 snapshot，否则 `null` |
| `chapters_views` / `chapters_all`? | （可选）按 `chapters_views` 字段由 `server.py` 控制是否返回全量章节；新 UI 章节管理沿用旧接口分页/全量策略不变（详见 `server.py:367-382` 与 `api_book` 参数） |

#### B.6 `GET /api/books`（书库列表）

`{items:[{id,title,author,category,format,path,chars,chapter_count,size_mb?,mtime?,script_done,synth_done,progress:{chapter,line,ts}?}], total, offset?, limit?, categories:[…], …}`（前端旧 `refreshBooks` 已消费字段全部保留；新 UI 不新增后端字段，仅重排）。

#### B.7 `GET /api/synth_library`

`items[]`：`{id, title, author, chapter_count, chars, synth_done, duration_s, last_ts, outputs[], folder, folder_rel, playlist, chapters:[{index,title,duration_s}]（前 300 条）, chapters_total, progress?}`；按 `last_ts` 降序。

#### B.8 种子接口

- `GET /api/book/{bid}/seed` → `{ok:true, seed, default_seed, custom:bool, voice, engine}`
- `POST /api/book/{bid}/seed` body `{seed:int|null}`；任务运行中 409 `这本书正在跑任务，先停止再改种子`；成功返回同 GET 结构。
- `POST /api/book/{bid}/seed/audition` body `{text, seeds:[int], voice?}` → `{ok:true, voice, engine, text, token, items:[{seed, url, duration_s, f0, pitch_ok} | {seed, error}]}`（随机模式可用 `count` 不传 `seeds`，后端默认 4；新 UI 统一前端生成 `seeds` 列表一次提交）；错误文案以 `server.py:484-541` 为准（空文本、超 160、非整数、越界、>6 个、服务启动失败、任务运行中 409）。

#### B.9 其它

- `GET /api/book/{bid}/chapter/{ch}` → `{index, title, lines?:[{text,emotion}], raw?:str, script:bool, …}`（旧 `loadChapter` 已消费字段保留）。
- `POST /api/book/{bid}/chapter/{ch}`（编辑保存）→ `{ok:true, lines:int}`。
- `POST /api/book/{bid}/search` 或 `GET …/search?q=` → 旧 `doBookSearch` 已消费字段保留（命中类型/章号/片段）。
- `GET /api/logs/source?src=app|llm|tts` → `{text, path, zh}`；`app` 时 `path` 为日志目录字符串；未知 `src` 报错。第 4 源 `job` 不走上接口，由前端读 `overview.job.logs`（`slice().reverse()` 后 `zhAppLogLine`），路径行为说明文字。
- `GET /api/book/{bid}/progress` / `POST` → `{progress}` / `{ok, progress}`。
- 任务接口：`/api/book/{bid}/auto`、`/script`、`/tts`、`/mux`（POST，`chapters` 列表、`force*`、`formats?`、`tts_model?`）；`/api/job/pause|resume|stop` 或旧 `jobAction` 对应端点沿用。

### 附录 C · 术语表（v2.0 界面统一用词）

| 术语 | 含义 / 界面用词 |
|---|---|
| 命令栏 Command Bar | 顶部 40px 全局栏（旧称「顶栏」），含侧栏开关、品牌、当前书、全局搜索、服务灯、显存、磁盘 |
| 资源管理器 Explorer | 左侧 280px 栏，含「书库」「已合成」两个页签（旧称「左侧栏/书架」） |
| 服务 Popover | 点击命令栏 LLM/TTS 灯弹出的浮层，查看服务详情、切模型、启停 |
| 书头 BookHeader | 主区顶部 72px（紧凑 56px）书目信息区：标题、路径、统计、下载、批量制作入口 |
| TabStrip | 书头下方 32px 页签条：阅读 / 章节管理 / 批量制作 / 运行日志 + 范围胶囊 |
| 范围胶囊 | TabStrip 右侧 `范围：已选 k/N 章`，点击跳章节管理 |
| 章节目录面板 | 阅读页签左栏 280px：分级目录、搜索、勾选、分页、常驻图例 |
| 阅读面板 | 阅读页签中栏：章标题栏、选段工具条、渲染条目/原文；可切纸面模式 |
| 检查器 Inspector | 阅读面板右侧 280px 只读状态面板（默认收起），10 项当前状态 |
| 纸面模式 | 阅读正文区局部浅色主题（阅读 Panel 加 `.nr-reader--paper`，只作用 `#readerBody`），仅影响正文与阅读标题栏/工具条的正文配色，不改工作台外壳 |
| 批量制作 | 独立页签：左参数 Panel 400px + 右任务控制台；取代旧书头那一排按钮 |
| 任务控制台 | 批量制作右栏：当前任务步骤/进度/元信息/错误/日志（180px，最新在上）/结果摘要/参数摘要；空态与历史 |
| JobBar | 命令栏下方 32px 全局任务条，跨页签显示运行中任务，结束保留 8 秒 |
| 底部状态栏 Status Bar | 全页底部 44px：播放/停止、当前条目与进度、定位、预生成 stepper、任务摘要、三灯（含心跳） |
| 运行日志 | 独立页签：日志源 Tabs、刷新、回到最新、自动滚动 Switch、路径行、LogConsole（行号列 + 级别左条） |
| LED 状态灯 | 6–8px 圆形状态点：绿 `--ok`、青 `--accent`、黄 `--warn`、红 `--err`、灰 `--text-mute`；不靠颜色单独表意（旁有文字或 title/aria-label） |
| 情绪稿 / 情绪标注 | 每章 `script/chXXXX.json`，由大模型生成或人工编辑的 `{text, emotion}` 行；界面称「情绪稿」「情绪标注」 |
| 条目 / 朗读条目 | 情绪稿中的一行，对应一条合成音频；界面称「条目」 |
| 逐条已合成 / 待拼接 | 该章每条音频已在缓存中但尚未合并为章节 wav/封装；Badge「逐条已合成 · 待拼接」（表内标签按 `synth_state` 映射：`chapter`→已合成、`lines`→逐条已合成、`partial`→部分合成、`''`→未合成） |
| 已合成 | 章节音频已拼接完成（`synth/chXXXX.json` + `chXXXX.wav` 存在）；Badge「已合成」 |
| 预生成 / 预取 | 播放当前条时后台提前合成后续 N 条；新界面统一叫「预生成」（`PREFETCH_AHEAD`/`nr_lite_prefetch_ahead` 键名不变） |
| 种子 | 语音采样随机种子，全书固定，存于 `work/<bid>/seed.json`；界面「种子」；默认种子由引擎+音色派生 |
| 强制重标注 / 强制重合成 | 旧 `#forceAll` 拆分的两枚 Switch：分别对应 `/script` 的 `force` 与 `/tts` 的 `force_tts`、`/auto` 的 `force_script`/`force_tts` |
| 范围 / 勾选 | 章节勾选集合，决定批量任务与连播章节；界面「范围：已选 k/N 章」 |
| 已合成语音目录 | `out\已合成语音\<书名>\`，含播放列表与成品；界面「已合成」页签 |
| 任务 | 后端 `pipeline.runner.job` 的一次运行（auto/script/tts/mux）；界面「任务」「任务控制台」 |

### 附录 D · 复核记录（v1.0 → v2.0）

#### D.1 已修正的事实错误 / 草稿残留（v1.0 原文 → 事实）

| 编号 | v1.0 原文位置 | v1.0 说法 | 复核结论（证据） | v2.0 处理 |
|---|---|---|---|---|
| F-1 | 1.4.13 自动刷新（v1 第 253 行） | 「`viewingLogs()` 四条件（……列出五项）」自相矛盾 | 实际为五条件：`S.tab==='logs'`、`S.logSrc`、`#panelLogs.clientHeight>0`、`visibilityState==='visible'`、`#logText.scrollTop<=4`；且距上次 ≥1500ms（`index.html:2253-2258`） | 1.4.13 与 3.5.12 改为「旧五条件」；v2 另加 `S.logAuto` 为第 6 条件 |
| F-2 | 1.2 / 1.4.11 圆角 | 「圆角出现 5/6/8/9/10/11/12/14 多个档位」「八种」 | 实际 CSS 圆角字面量 10 种：3、4、5、6、8、9、10、11、12、14，另 `999px`/`50%`；`--r=10` 为主 | 1.2 改为「10 种 + 胶囊 999/50%」，3.3.3 新体系仅 2/4/999 |
| F-3 | 1.2 视觉现状特征 | 写作「大量 emoji 作图标（📖 ⚡ 🎧 🏠? 实际为 …）」 | 草稿式自问残留；实际图标为 `☰ 📁 🔍 ⬇ ▶ ⏹ ⏸ ⏺` 等字符号（无 emoji 字体栈） | 1.2 改为明确清单（`☰` `📁` `🔍` `▼` `▶` `⏹` `⏸` `⏺` `✎` `↻` 等），不再出现自问；新体系用内联 SVG |
| F-4 | 1.2 / 2 问题表 `.rline` 行、V-1 串 | 「情绪标签（max-width 74px，超出省略，黄底? 实际蓝底 `rgba(79,124,255,.16)`）」类似自问 | 实际 `.emo` 背景 `rgba(79,124,255,.16)`、色 `#9db4ff`、max-width 74px、12px；无黄色 | 改为确定陈述；2.x 不保留问号 |
| F-5 | 1.4.3 fetchLine（v1 第 373 行） | 「……自动重连…」；`204? 无`草稿问号 | `fetchLine` 无 204 特殊分支；`res.ok` 失败抛后端 `error` | 改为确定表述：无 204 分支；仅 !res.ok 抛错 |
| F-6 | 1.5 后端字段表（v1 第 358 行） | `services.llm` 字段清单把 `exe` 写了两遍，且缺 `detail`、`log_path`、`selected_label`、`selected_mode_label`、`models` 等 | 以 `modelctl.py` `status()` 与 `llm_model_entry` 为准 | 1.6 / 附录 B.2 重写完整字段；`exe` 只出现一次 |
| F-7 | 1.4.x 情绪清洗 | 称情绪自由输入时「后端 `_clean_emotion` 可能回退」 | `jsonrepair.py:148-152`：去标点字符、截前 6 字、空则回退 `config.DEFAULT_EMOTION="平静"`；**不做** 68 词词表校验；非空越界词会原样保留 | 1.x / 2.1 改为准确描述；v2 编辑弹窗校验只做空校验，不强制词表（与旧后端一致），提示「词表外情绪将按中性 Badge 显示」 |
| F-8 | 1.4 服务/任务字段 | `/mux`、`/auto` 的 formats 处理描述含糊（v1 未写清） | `server.py:839-847`：`/mux` 的 `fmt = body.get("formats") or ["m4b"]`，仅当传入非空但全非法过滤后为空才报「至少选一种输出格式」；`/auto` `server.py:850-861` formats 空也回退 `["m4b"]`，并读 `force_script`→内部 `force`、`force_tts`、`tts_model`；`/script` `/tts` 不读 formats | 1.6 与 3.5.10 补精确行为；v2 前端仍按风格做空选阻断，后端兼容回退不变 |
| F-9 | 附录 B `synth_library` / `chapters` 字段 | v1 缺 `chapters_total`、`progress`、`folder_rel`、`synth_lines_ready/total` 等若干键 | 实际 `library.py:823-828, 930-936` 有这些键 | 附录 B.5/B.7 全量补上 |
| F-10 | 1.4.13 日志 `src=app` 的 path | v1 未说明 `path` 是目录 | `server.py:886-900`：`app` 返回 `path: str(config.LOGS_DIR)`；`llm/tts` 返回 `{text,path,zh:true}`（已中文）；接口只接受 `app/llm/tts`，`job`（任务日志）由前端读 `overview.job.logs`，无 `synth` 源 | 3.5.12 / 附录 B.9 写明 |
| F-11 | 第 2 章/第 3 章（v1） | 整体视觉与布局：深色石墨蓝、大圆角 10–14、44px 状态栏含播放按钮、280px 资源管理器+可选检查器、胶囊按钮、渐变/大阴影、无 `工程控制台/监控工作台/IDE/DAW` 风格 | 与用户上传《风格定义》逐条冲突（见 2.0 表：40px 命令栏、44px 状态栏、2/4px 圆角、等宽数字、LED、细边、无渐变无 backdrop 等） | v1 第 3 章整章重写为 3.1–3.13（工程工作台版），第 2 章追加 2.0「旧 v1 与风格定义冲突表」 |
| F-12 | 1.4.9 队列文案 | 旧 job 元信息「步骤/章节/单位…」描述不精确 | `pipeline.py:179-193`：另有 `ch_unit_i/ch_unit_n`、`started/ended`、`params` 仅 5 键；`logs` maxlen=160 快照取 40 | 1.x / 3.5.10 补全字段；附录 B.3 |
| F-13 | 1.4.x 编辑保存返回 | v1 未明说 `lines` 是数字 | `server.py:618-634` 返回 `{"ok": True, "lines": len(new_lines)}`（int） | 3.5.14 明确 toast 使用 `r.lines` 数字；附录 B.9 |
| F-14 | 3.7 高度预算（旧 v1） | 未含 `max-height:800` 紧凑书头与 JobBar 占位 | 1366×768 下可用高：768−40 命令栏−44 状态栏=684；工作区需容纳书头 72/56 + TabStrip 32 + 阅读区；批量制作时 JobBar 32 另占，选中状态预算见 3.7 | 3.7 重算（常态阅读 584；有任务+紧凑书头 564≥560） |

#### D.2 v1.0 遗漏补全清单（按板块）

| 板块 | 遗漏项 | v2.0 补全位置 |
|---|---|---|
| 顶栏/全局 | 服务 Popover 完整字段、错误/详情、`log_tail` 展示；`selected_label`、`mode_label`；模型重启态 | 3.5.1、附录 B.2 |
| 顶栏/全局 | 当前书下拉、全局搜索、`/` `Ctrl+B` 快捷键、Toast 栈上限与 aria | 3.2、3.5.1、3.5.17、附录 A N2/N21 |
| 顶栏/全局 | 显存 `null`/阈值 `min_free_vram_mb`、磁盘多盘、磁盘低空间告警 | 3.5.1、附录 B.1 |
| 资源管理器 | 书库搜索双入口共享 `S.lib`（旧 `refreshBooks()` 直接读 DOM `#q/#libCat/#libSort`，需改为 `applyLibQuery()` 写 `S.lib` 且 `refreshBooks(force)` 读 `S.lib` 并 `syncLibInputs()`）；书库计数改由页签；导入弹窗关闭确认与上传取消；已合成折叠持久化；`chapters` 仅前 300 条提示 | 3.5.2、3.5.3、3.5.16、3.11 |
| 阅读 | 阅读三栏布局、检查器 10 项只读字段与刷新时机、纸面模式变量作用域、情绪六族 Badge 与行左色条、常驻图例、`从这里读` 常显与窄屏 icon-only | 3.5.7、3.5.8、3.3.5 |
| 阅读 | 选段工具条 `朗读所选` 与 `S.chosen`、章节范围联动 `syncScopeUI`；`ensureReader` 与 `refreshBook` 播放中保留本地断点 `localPr` 的既有行为写明不改变 | 3.5.7、3.11 |
| 章节管理 | 10 列 DataGrid 精确列宽/对齐/每列语义/键盘（行 Enter/Space 勾选）/当前运行章状；分类卡片迷你进度；分页 100；搜索态提示条 | 3.5.9 |
| 批量制作 | 旧 `#forceAll` 拆双 Switch；`/auto` 只传后端读的键（`force_script`/`force_tts`/`formats`/`chapters`/`tts_model?`）；结果摘要按 B.4 结构；任务历史（本次会话最近 1 条）；ffmpeg 灯；种子入口 | 3.5.10、3.6、3.11 |
| 任务 | JobBar 32px 跨页签+8 秒保留+按钮按压保护；任务控制台错误块/参数摘要/`ch_unit_i/n`/`started`；任务日志最新在上与滚动保持 | 3.5.10、3.5.11 |
| 运行日志 | 四源 Tabs 中文短名、刷新、回到最新、自动滚动 Switch、`S.logAuto` 第 6 条件、行号 CSS counter、级别左条、`src=app` 路径是目录、`job` 无文件路径时复制按钮禁用并显示说明、空日志 EmptyState | 3.5.12 |
| 底部状态栏 | 旧 `#playInfo` 4 态/`#playStatus`/播放 4 态按钮的精确映射；预生成 stepper 96 clamp；定位按钮；三灯与 5 秒心跳判定；窄屏折叠规则 | 3.5.13 |
| 弹窗 | 编辑弹窗脏检查/自动增高/字数/空校验/焦点/`Ctrl+S`/保存成功后刷新哪些数据；种子弹窗四组 Panel、stale token、6 项旧校验文案逐条、`pitch_ok` 含义、作废确认、`custom`/默认恢复禁用条件；上传关闭确认；ConfirmDialog 11 场景；Toast 栈；焦点归还 | 3.5.14–3.5.17、3.9 |
| 工程 | 设计令牌全表（含 soft/hover/on-accent/纸面作用域/阴影/z/动效）；字体字阶与等宽数字；图标集；LED 语法；响应式断点与高度预算；A11y 清单；文案大表；错误总表；文件拆分与 `StaticFiles`、JS 分节、新增状态、DOM 约定、性能、兼容；实施 10 步与验收清单；风险与不变量 | 3.3、3.4、3.7、3.8、3.9、3.10、3.11、3.12、3.13 |

#### D.3 风格定义逐条落点表

| 风格定义条目 | v2.0 落点 | 是否满足 |
|---|---|---|
| 关键词：工程控制台 / 监控工作台 / IDE / DAW / 数据密集 / 面板化 / 等宽数字 / 状态灯 / 细边 | 整体：命令栏 40 + 资源管理器 280 + TabStrip 32 + 三栏阅读 + 批量制作 400/任务控制台 + 状态栏 44；全部数字等宽 `font-variant-numeric: tabular-nums`；LED 状态语法；1px `--line` 细边、无大圆角无渐变 | 满足 |
| 色板 bg-void/app/panel/panel-2/raised/inset/overlay/line-faint/line/line-strong/grid-dot | 3.3.1 逐值写入 `:root` | 满足 |
| 文本 4 级 text-hi/text/dim/mute；accent/accent-2/accent-soft；ok/warn/err/seed/info | 3.3.1 逐值；`--on-accent #08131A`、`--accent-hover #5AD4FF` 派生 | 满足 |
| 焦点 `0 0 0 1px var(--bg-app),0 0 0 3px var(--accent)` | 3.3.3 `:focus-visible` 全局 | 满足 |
| 字体：JetBrains Mono / Cascadia / Consolas / 等宽栈；阅读 Noto Serif SC/Source Han Serif/SimSun | 3.3.2 `--font-ui`、`--font-read` | 满足 |
| 字阶最小 10px、正文 12–13px、标题 14–16px、全书/章名 18–20px | 3.3.2 字阶表 | 满足 |
| 圆角 2/4/999；阴影仅浮层 `0 12px 32px rgba(0,0,0,.55)`；z 10–70 | 3.3.3 | 满足 |
| 背景：纯色/2px 点阵可选 `--grid-dot`；无渐变、无 backdrop-filter（浮层遮罩除外） | 3.3.4；遮罩 `--bg-overlay` 不用 blur | 满足 |
| 布局：命令栏 40、资源管理器 280、书头 72（紧凑 56）、TabStrip 32、状态栏 44、批量制作 400、检查器 280（可折叠） | 3.2 ASCII 图 + 3.5 各节 | 满足 |
| 组件：IconButton 24/28、Button primary/ghost/danger、Input/Select 24–28、Checkbox/Switch、Badge/LED、Progress 4/6px、Panel、Tab、DataGrid 28 行、LogConsole、EmptyState、Dialog 4px、Toast 栈、Popover、Stepper | 3.4 组件规范全表；3.5 逐板块 | 满足 |
| 板块：命令栏、服务 Popover、资源管理器（书库/已合成）、空态、书头、TabStrip+范围胶囊、目录树、阅读三栏、检查器、章节管理、批量制作、任务控制台、JobBar、运行日志、状态栏、编辑情绪稿、种子试听、导入、确认、Toast | 3.5.1–3.5.17 全覆盖 | 满足 |
| 不变量：不重绘正在输入/点击的控件；任务日志最新在上；播放中不打断；关闭网页停服务；界面/日志中文；模型信息来自实际加载名；用户改过的文件备份 | 3.13；3.11 工程约束 | 满足 |
| 响应式：≥1400 检查器为阅读栏内列；1200–1399 检查器覆盖层、≤1199 隐藏检查器；≤1100 资源管理器/目录改抽屉；≤900 收窄；`max-height:800` 紧凑书头 56 | 3.7 | 满足 |
| 实施顺序 10 步 | 3.12 | 满足 |

#### D.4 待确认事项（进入编码前需拍板，均不影响本复核文档定稿）

| # | 事项 | 默认取值（文档已按此写） | 备选 |
|---|---|---|---|
| 1 | 新增 4 个 `localStorage` 键：`nr_lite_tab`、`nr_lite_sidebar`、`nr_lite_reader_theme`、`nr_lite_synth_open` | 使用（缺失回默认；旧键 3 个保持不变） | 不持久化，刷新回默认 |
| 2 | 是否把 `index.html` 内联 CSS/JS 拆为 `index.html + app/static/ui.css + app/static/ui.js`，并在 `server.py` 加 `StaticFiles` 挂载（`app.mount("/static", StaticFiles(directory=...))`） | 拆分（单文件已 118.9KB，后续难维护） | 继续单文件，仅追加 `<style>`/`<script>` |
| 3 | 纸面模式是否首期实施 | 采用（阅读标题栏切换按钮 + `.nr-reader--paper` 纯 CSS 变量作用域，只作用正文区） | 去掉按钮，只保留深色 `--bg-inset` |
| 4 | 强制重做拆为两个 Switch（强制重标注 / 强制重合成） | 拆分；兼容 `/auto` 的 `force_script`/`force_tts` 语义，旧 `#forceAll` 删除 | 保留单开关同时传两个键 |

---

*文档版本：v2.0（复核修订 · 工程工作台版） · 复核日期：2026-12-30*
