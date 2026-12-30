# 项目经验台账使用与维护规则

本目录是「小说实时朗读（novel_reader_lite）」的跨平台、跨会话经验台账。目标不是替代 README 或源码，而是让换机器、换会话、别人接手时，先看这里就知道：**这类文本/CHM 经历过什么、哪些方案已验证、哪些坑不能重踩、改动与备份在哪里、还有什么没解决。**

## 1. 目录与唯一事实源

| 文件 | 作用 | 是否手改 |
| --- | --- | --- |
| `docs/ledger/ledger.json` | **唯一事实源**：状态词表、原则、约束、多格式统一方法论、全部经验条目 | 手动编辑（UTF-8、2 空格缩进、保留中文） |
| `docs/ledger/LEDGER.md` | 由 `tools/ledger.py render` 生成的人读总览 | **禁止手改**；改完 JSON 后重新生成 |
| `docs/ledger/README.md` | 本文件：使用与维护规则 | 手动维护 |
| `tools/ledger.py` | 跨平台 Python 标准库工具：`check` / `render` / `query` / `list` | 手动维护代码 |

> 当前行为以源码和 `README.md` 为准；台账是经验、决策史与验证证据。三者冲突时先核对源码/实际运行，再修正台账，不能凭台账臆造当前行为。

## 2. 什么时候必须先查台账

动手前先执行（把 `<关键词>` 换成书名、格式、目录特征、报错现象、平台关键词）：

```bash
python tools/ledger.py query <关键词>
```

并打开 `docs/ledger/LEDGER.md` 的 **METHOD-001（小说朗读工程方法论）**。

必须查的场景：

- 放入新的 CHM / EPUB / TXT，或遇到陌生目录结构、乱码、标题全是 `ggz` / `H1-H6` 之类的代码；
- 改解析器（`app/parsers/*`）、索引/分片/懒加载/搜索/前端目录展示；
- 处理 `work/<bid>/` 下的重解析、迁移、缓存失效；
- 换机器、换平台、跨环境运行验证或恢复备份；
- 想尝试 OCR、旧方案或“看起来能省事”的捷径时——先看条目里的 `rejected` / `paused` / `do_not_redo`。

确认过的结论可直接引用条目 ID（如 `CHM-001`、`CHM-006`、`CHM-007`、`METHOD-001`、`CONSTRAINT-002`），不要重复试验已标记 `rejected` 的方案（例如 `Windows.Media.Ocr` 识别 269 封面已失败）。

## 3. 统一解析链路（所有格式共用检查项，不共用单本结论）

**METHOD-001** 定义 10 个阶段：

1. 识别与格式画像
2. 目录层级还原
3. 章节索引建立
4. 目录页/封面页/广告页剔除
5. 标题恢复
6. 正文读取
7. 分页渲染
8. 状态保留与兼容
9. 验证与回归
10. 经验沉淀与回写

每种格式在方法论里有独立 `format_profiles`：TXT、EPUB、CHM 标准 `.hhc`、CHM 书库模板、CHM 模板化导航（`.hhc` 全 `ggz` + `H1-H6` 代码目录）。**新格式/新 CHM 先做画像，再选规则；各格式保留自身真实结构，禁止把 269 单本规则硬套过去。** 新格式查不到画像时，先做小样本探查，把新的真实结构、坑和验证写回台账，再改代码。

语音生成遵循“生成条件一致”：批量找种子筛选的是整套条件下的音色，正式合成必须沿用同一条件快照，不能只保存种子而替换采样参数；缓存键包含条件签名，条件变化后旧缓存不得复用。

## 4. 条目结构（`ledger.json` 的 entry 字段）

新增/修改条目必须包含以下键（`check` 会验证）：

```json
{
  "id": "CHM-00x",
  "title": "一句话标题",
  "kind": "experience | decision | migration | constraint-check | experiment",
  "status": "verified | partial | paused | unresolved | rejected | obsolete",
  "scope": ["CHM", "目录解析"],
  "first_seen": "YYYY-MM-DD",
  "last_verified": "YYYY-MM-DD",
  "summary": "这段经历解决什么问题、结果是什么",
  "verified_facts": ["只能写实际检查/运行得到的事实"],
  "pitfalls": [
    {"symptom": "现象", "cause": "原因", "avoid": "下次怎么做"}
  ],
  "do_not_redo": ["不要重复的动作/结论"],
  "attempts": [
    {"date": "YYYY-MM-DD", "intent": "方案目的", "actual": "实际改动/探查", "outcome": "结果", "verdict": "kept | paused | rejected | partial | reverted"}
  ],
  "changed_files": ["仓库相对路径，如 app/parsers/chm.py"],
  "backups": [
    {"id": "BAK-YYYYMMDD-TOPIC", "path": ".cache/bak/...", "contents": "备份了什么", "persistence": "local-cache | repo", "note": "跨机能否依赖"}
  ],
  "verification": [
    {"date": "YYYY-MM-DD", "method": "怎么测的（命令/脚本/接口）", "result": "实测结果", "status": "verified | partial | 未执行"}
  ],
  "unresolved": [
    {"item": "未解决项", "impact": "影响", "next_step": "下次先做什么"}
  ],
  "tags": ["便于 query 的关键词"],
  "links": [{"label": "相关文档", "path": "README.md"}]
}
```

写法约定：

- **只写实测**：性能、章数、验证结论必须来自实际运行；没跑就写“未执行”，不能编造。
- **事实与推测分开**：不确定的结论写进 `unresolved` 或注明“推测”，不要写成 `verified_facts`。
- **不记密钥/个人隐私/大段正文**；不把整本小说内容或大文件复制进台账。
- **时间统一 ISO 日期** `YYYY-MM-DD`；ID 稳定且永不复用：`CHM-00x` / `EPUB-00x` / `TXT-00x` / `ENV-00x` / `LEDGER-00x`。
- **状态语义**见 `ledger.json.status_vocab`；过时条目标 `obsolete` 并指向替代条目，不删除历史。

## 5. 维护流程（每次实质改动照做）

1. **先查**：`python tools/ledger.py query <关键词>`；读相关条目和 `METHOD-001`，确认不重复已否决的方案。
2. **评估保护边界**：查 `CONSTRAINT-001~006`：源书库/CHM 只读；331/雷云等有情绪稿/成品的书禁止改章号或重解析；固定 seed/音色/800 字规则不改；备份与原子替换；逐层/分页体验验收；单本手工映射不是长期方案。
3. **改前备份**：受影响代码/工作数据备份到 `.cache/bak/<日期>_<主题>/`；文档用临时文件 + 原子替换。记录备份路径、内容、是否跨机可用（`.cache` 一般标 `local-cache`）。
4. **实施并实测**：至少验证首开、翻层/翻页、读单章、相关格式回归、受保护书未变；性能数字记录环境和日期，不写成跨机承诺。新格式必须用**新样例/fixture**验证，不能只看旧书缓存。
5. **回写**：
   - 在 `ledger.json` 对应条目更新 `last_verified`、`verified_facts`、`attempts`（写清意图 vs 实际改动）、`changed_files`、`backups`、`verification`、`unresolved`；
   - 新坑/新格式新增条目，并在 `methodology.format_profiles` 补该格式画像/禁止套用项；
   - 若结论改变旧条目状态（如通用自动提取完成），旧条目降级/标 `obsolete` 或说明替代关系，不删历史。
6. **生成与校验（必须通过）**：

```bash
python tools/ledger.py render
python tools/ledger.py check
```

`check` 会验证：JSON 可解析、必填字段齐全、ID 唯一、状态/日期合法、路径不含盘符/反斜杠、`LEDGER.md` 与 JSON 生成结果一致。`render` 会原子替换 `docs/ledger/LEDGER.md`。

7. **交付说明**：在给用户的说明/README 里写清更新了哪些台账条目和路径；如果只改了 `.cache` 备份，要明确它不跨机器。

## 6. 典型场景操作卡

### 新放入同型 CHM（如又一个 `.hhc` 全 ggz）

- 先查 `CHM-001`、`CHM-002`、`CHM-005`、`CHM-006`、`CHM-007`、`METHOD-001` 的模板化导航画像；标题出现 `>>>`/`HTMLBUILERPART0`/正文首句时先读 `CHM-006`，标题出现整行 `< 二. 筠梦>` 这类尖括号排版被剥空时先读 `CHM-007`。
- 注意 `CHM-005` 状态是 `paused`：通用自动提取尚未实现，`chm_dir_names.json` 只绑定 269，**不要复制表硬套**。
- 先做只读结构嗅探（`.hhc` Name 分布、文件夹名、index/bbb/aaa 页面、正文首行），记录新发现；如需实现通用方案，构造新同型 fixture 验证并更新 `CHM-005` 状态与证据。

### 新格式/新平台迁移

- 先查 `METHOD-001` 与 `ENV-001`；按格式画像做小样本验证。
- 路径只写项目相对路径与 POSIX 斜杠；外部书库用 `<LIBRARY_DIRS>/...` 逻辑位置，执行时按当前机器解析。
- 重建或重测关键链路（不能只复用旧缓存性能）；在 `verification` 记录新环境结果，并标注原机数值仅作历史参考。

### 失败/被否决的尝试

- 不要删；新增/更新条目，状态 `rejected` 或 `paused`，写清做了什么都失败/暂停、为什么，加入 `do_not_redo` 与 `pitfalls`，避免下次换人重复投入。

### 恢复暂停项（如 CHM-005）

- 先读该条目的 `unresolved` 与 `do_not_redo`；把恢复条件写成可验证的 fixture（新文件、新目录、缓存清空），完成后更新状态为 `verified`/`partial`，并在 `attempts` 记录真实改动与结果。

## 7. 与其他文档/约束的边界

- **不替代**：源 CHM/书库保护、331/雷云成品不动、固定 seed/音色一致性、800 字长条方案、备份/原子替换、不擅自 git push、逐层分页体验——这些是约束（`CONSTRAINT-001~006` + README + 源码），台账只引用和提醒。
- **与 README 互补**：README 记录当前使用方式与历史实测；台账记录“为什么这样做、踩过什么坑、哪些不能重做、证据与未解决项”。新增 README 记录时，同步在台账留条目/链接。
- **`.cache` 不是台账**：备份与临时脚本放在 `.cache/bak`、`.cache/tmp` 仅本机有效；跨机器/跨会话必须依赖仓库内 `docs/ledger/`、源码与 README。

## 8. 常用命令

```bash
python tools/ledger.py list
python tools/ledger.py query CHM
python tools/ledger.py query 分页
python tools/ledger.py render
python tools/ledger.py check
```

工具只用 Python 3 标准库，Windows / Linux / macOS 通用；在项目根目录或任意目录运行都可以（脚本按自身位置定位 `docs/ledger/ledger.json`）。