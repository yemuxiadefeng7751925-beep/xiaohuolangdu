# 小说朗读（单音色情感版）

整本书一个音色从第一个字读到最后，每一句按内容带情绪。项目本体仓库：**小说朗读**（GitHub 私有仓库 `xiaohuolangdu`）。

- 输入：TXT / EPUB / CHM 按章解析，切段、情绪标注、语音合成、播放/封装全流程可视化。
- 链路：原文 → 清洗切段 → 情绪标注 → 逐条语音合成（固定音色 + 固定 seed）→ 网页朗读播放或 ffmpeg 封装 M4B / MP3。
- 支持引擎：Qwen3-TTS（speech.cpp，默认）、ChatTTS（第三引擎，独立功能页 `/chattts`）、GPT-SoVITS（保留）。
- 入口：双击 `启动网页.bat` 打开 `http://127.0.0.1:8503`。

## 启动

- 启动：双击 `启动网页.bat`（无窗口后台，自动打开网页）；或命令行：
  ```powershell
  cd I:\novel_reader_lite
  .venv\Scripts\python.exe -m app.server
  ```
- 停止：网页点【停止】，或双击 `停止网页.bat`。
- 服务只能在本机真实环境通过网页或启动脚本启动；禁止从豆包/沙箱或 `aiep_sbox` 注入环境启动。

## 基本操作

1. **选书**：左侧选书、搜索、上传 TXT/EPUB/CHM，或填本地路径打开；大书目录逐层加载、章节分页，支持本书内搜索。
2. **勾选章节**：章节明细勾选决定朗读范围与顺序；批量任务只处理勾选章节，一行不勾会提示。
3. **直接朗读**：【▶ 开始朗读 / 继续朗读】逐条现合成直接播，边播边预取后 N 条，跨章按勾选顺序继续，进度存入 `work/<bid>/progress.json`。
4. **批量生成**：勾选格式后【⚡ 批量生成有声书】按「标注 → 合成 → 封装」执行，可暂停/继续/停止，断点续传。
5. **标注与合成管理**：章节明细可查看/修改情绪稿、重标、重合成；音色与种子在朗读设置中维护。
6. **ChatTTS 功能**：顶栏「ChatTTS 功能」进入 `/chattts`，调参、试听、文本优化预览、保存预置音色与正式配置；左侧「快速找种子」含找种子与随机音色探索两个子页签。
7. **运行日志**：面板内切任务/应用/标注模型/语音服务日志，最新在上；分类开关在日志顶部，高频噪音默认关闭，WARNING 以上始终落盘。

> 批量任务与直接朗读共用显存与语音服务：任务运行时【开始朗读】禁用，点批量会先停朗读。

## 目录结构

```
I:\novel_reader_lite\
├─ app\            网页服务、任务调度、标注/切段、解析器、TTS 适配、合成、封装、日志
├─ tools\          台账工具 ledger.py、离线验证脚本
├─ docs\           技术文档、台账、协作交流、事故复盘、设计文档
│  ├─ 技术文档.md
│  └─ ledger\      台账：LEDGER.md / METHOD.md / CHANGELOG.md / ledger.json / README.md / archive\
├─ .venv\          独立 Python 3.11 环境
├─ vendor\         本地部署的 ChatTTS-ui（被 .gitignore 忽略，改动需备份并在台账留痕）
├─ work\<书名>_<hash>\  每本书的 meta / 章节 / 情绪稿 / 音频缓存 / 进度
├─ out\            成品 M4B / MP3
├─ books\          上传的书
├─ logs\           统一运行日志
├─ .cache\         缓存、备份、聊天实验临时数据（仅本机）
└─ 启动网页.bat / 停止网页.bat / 重启网页.bat / requirements.txt
```

## 当前核心配置（`app/config.py`，环境变量同名覆盖）

| 配置 | 当前值 | 说明 |
| --- | --- | --- |
| `WEB_PORT` | `8503` | 网页后端端口 |
| `NR_LIBRARY_DIRS` | `I:\sekuquanshuzhishiku\docs` | 源书库目录（只读） |
| `LLM_BASE_URL` | `http://127.0.0.1:8686/v1` | 标注模型服务 |
| `LLM_MODEL_PATH` | Qwen3.5-9B Q4_K_M | 默认标注模型（按路径自动匹配 MTP/dense 参数） |
| `BLOCK_MIN / BLOCK_TARGET / BLOCK_MAX` | `500 / 800 / 800` | 标注输入块字数 |
| `TTS_MAX_CHARS` | `800` | 单条朗读上限，长条不再二次拆碎 |
| `VOICE` | `Serena` | 全书固定音色 |
| `SPEECHCPP_BASE_URL` | `http://127.0.0.1:9967` | Qwen3-TTS 语音服务（`Q8_0` 模型） |
| ChatTTS 语音服务 | `http://127.0.0.1:9966` | 第三引擎，模型权重与端口见 `app/config.py` |
| `chattts_formal_params()` | `.cache/chattts_formal.json` | ChatTTS 正式合成唯一参数来源 |

完整配置表、接口清单、日志规则、模块说明与历史实测见 `docs/技术文档.md`。

## 相关文档索引

| 文档 | 作用 |
| --- | --- |
| `docs/技术文档.md` | 技术文档：总链路、模块结构、完整配置、接口、日志、历史实测记录 |
| `docs/ledger/LEDGER.md` | **经验与避坑台账**：控制台、项目事实、控制链、46 张问题卡片（问题/根因/控制/实测证据/未解决项） |
| `docs/ledger/METHOD.md` | **项目专属方法论**：8 条方法（台账闭环、新书接入、切段、标注、条件一致、服务治理、网页交互、验证留痕） |
| `docs/ledger/CHANGELOG.md` | **变更记录**：台账与文档体系变更史（逐项改动证据见问题卡片） |
| `docs/ledger/README.md` | 台账维护规则：四层结构、字数上限、控制链用法、维护流程 |
| `docs/ledger/ledger.json` | 台账机读索引（唯一事实源，`python tools/ledger.py check\|render\|query\|list\|controls\|status`） |
| `docs/ledger/archive/LEDGER-v1.md` | 旧版台账归档（历史证据原文，只读） |
| `docs/小说朗读项目协作交流.md` | 协作过程与专题记录 |
| `docs/事故复盘_20261231_浏览器越权与误改00卷.md` | 事故复盘 |
| `docs/音色克隆引擎-适配方案.md` | 音色克隆引擎适配方案 |
| `docs/gpt_seg_prompt.md`、`docs/GPT批量找种子使用说明.md` | GPT 切段提示词与批量找种子说明 |
| `UI改版设计文档.md` | UI 改版设计记录 |

## 台账速用

```powershell
python tools/ledger.py check      # 校验台账
python tools/ledger.py status     # 看各阶段状态与未解决项
python tools/ledger.py query 切段  # 按关键词查经验
python tools/ledger.py controls   # 看控制链检查点
```

- 台账只记结论、根因、控制与实测证据；实现细节看技术文档与源码。
- 模型相关经验、参数与项目特例只留本项目台账；`H:\工具设计通用规则` 只读参考，不修改。
