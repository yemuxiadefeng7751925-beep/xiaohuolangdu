# GPT-SoVITS 批量快速找种子 · 网页使用说明

适用版本：I:\novel_reader_lite（8503 网页），引擎 = GPT-SoVITS（sovits）。本链路与 Qwen3-TTS / 9B 的 quickseed 完全隔离，不改生产默认配置（config.py 的 SOVITS_* 与 SOVITS_REF_TEXT 保持原值）。

## 1. 入口
1. 浏览器打开 http://127.0.0.1:8503；若页面早已打开，必须按 F5 刷新一次（新版前端为 `ui.js?v=20261231h4`，旧页没有 GPT 弹窗）。
2. 选择书目（如《白洁》），进入阅读页。
3. 在「朗读设置」卡片里，引擎为 GPT-SoVITS 时按钮显示为「GPT 批量找种子」，点击打开 GPT 专用弹窗。
   - 引擎为 Qwen3-TTS 时同一按钮仍是 Qwen 的「批量找种子」，走原 quickseed。
   - GPT 模式下旧 quickseed 的启动接口会被 409 拒绝，防止两条链路互串。

## 2. 弹窗内容（自上而下）
- 参考样本（跟随本书朗读音色，来自项目 `样本` 文件夹）：参考样本直接取本书生产音色（主页面「朗读设置 → 音色」保存的 `work/<bid>/voice.json`，同一项），与主页面双向同步。
  - 主页面选了音色并保存后，打开或刷新 GPT 弹窗即自动用同一个样本；弹窗 ① 下拉里切换也会写回本书生产音色，并使已合成章节失效（与主页面换音色同一逻辑）。
  - 下拉列出 `样本` 下任意受支持音频（mp3 / wav / m4a / ogg / flac，含子目录，例如 `豆包音色/小甜妹.mp3`）；把音频放进 `I:\novel_reader_lite\样本`（或其子目录）后，点弹窗里的「刷新列表」或刷新网页，即可选到；只扫描本地文件夹，不上传外部。
  - 所选音频按源文件 sha1 缓存 24kHz 单声道 WAV 到 `.cache/gptseed/refs/ref_<sha1前16位>.wav`（与生产 `SOVITS_REF_WAV`、quickseed 缓存分开）；不再读写独立的 `.cache/gptseed/ref_selection.json`。本书音色失效或不是样本克隆音色时明确报错，不再回退到扫描列表第一项或旧的 7 秒备份样本。
  - 选择在「开始 GPT 批量找种子」时生效：任务记录 `ref.sample_rel` / `ref.ref_wav`，每条请求把该 WAV 作为 `refer_wav_path` 传给 api.py。
  - 参考文本不再固定：本次任务直接取弹窗 ③ 输入框文本作为所选参考音频的逐字参考文本（prompt_text），与试听朗读文本为同一段输入（≤200 字），不再使用旧 62 字固定文本；参考语言仍固定中文普通话（zh / all_zh）。选哪个音频就在输入框填与该音频逐字对应的文本。9B 标注 / Qwen3-TTS 的参考文本链路保持独立，不受本改动影响。
- 固定信息：克隆音色显示本书当前音色（`CloneSample:<样本相对路径>`，与主页面一致）；实际模型 GPT-SoVITS v2ProPlus（s1v3.ckpt + s2Gv2ProPlus.pth）。
- GPT 采样参数：temperature / top_p / top_k / speed 与正式生成统一锁定为 **0.92 / 0.98 / 50 / 1.0**；固定项 sample_steps=8、cfg_rate=0.0、请求级 seed（每次请求传 api.py，触发 torch.manual_seed）。
  - 弹窗 ② 输入框已锁定只读，`.cache/gptseed/config.json` 可读写但服务端拒绝改档（POST 非 0.92/0.98/50/1.0 会 400）；服务端拒绝 Qwen3-TTS 专属键 repetition_penalty / max_seconds。
  - 正式合成同样使用 config.py 中锁定的 0.92 / 0.98 / 50 / 1.0，不再使用旧值 1.0 / 1.0 / 15；参考音频取本书生产音色、参考文本取选种子时的条件快照，长章朗读正文仍按章节原文。
- GPT 输入文本（≤200 字，必填）：原样作为参考文本（prompt_text）随所选参考音频发送，同时作为本次试听朗读文本（请求字段仍为 `test_text`）；不写回小说原文、不改生产标注，也不影响 9B 的参考文本。
- 种子输入：逗号/空格分隔最多 20 个（如 `12345,54321,22222`）；留空按「数量」随机生成（10~20）。
- 「开始批量找种子 / 停止」。

## 3. 结果区
- 每个种子一行：相似度排名/分数、种子、基频、音色/语速/时长/合成耗时、试听播放器；失败会写错误原因并继续下一个种子。
- 点「使用此种子」→ 写入本书固定种子（POST /api/book/{bid}/seed，同时把该批试听的参考样本/参考文本/锁定参数快照到 `work/<bid>/gptseed/conditions.json`）；之后正式生成沿用该快照条件，参考音频仍跟随本书生产音色。
- 音频地址：`/api/book/{bid}/gptseed/audio/{job_id}/gs_<seed>.wav`（no-store，不缓存）；任务目录 `work/<bid>/gptseed/jobs/<job_id>/`（`gs_<seed>.wav` + `results.json`），别名 `latest.json`。

## 4. 日志核验（怎么确认是真实推理、不是旧音频）
- 网页日志 `logs/app-<日期>.log`：
  - `GPT 批量找种子开始 | <bid> | 参考音频=少妇白洁001_3到18秒.mp3（跟随本书音色 样本/少妇白洁001_3到18秒.mp3，…） | 音色=CloneSample:少妇白洁001_3到18秒.mp3 | 参数 T=… top_p=… top_k=… speed=… steps=8 | 种子=[…] | 输入文本N字（同时作为参考文本与试听朗读文本，仅本次试听）`
  - `GPT 批量找种子进度 | … 种子=<seed> | 相似度=… 基频=… 时长=…秒 耗时=…秒 文件=gs_<seed>.wav`
  - `GPT 批量找种子结束 | … 状态=done | 完成 N/N | …`
- 模型日志 `logs/sovits-api.log`：`===== 开始时间 start | … api.py … -p 9968 … =====` → `POST / HTTP/1.1 200 OK` → `[seed] torch seed=<seed>` → `[sampling] version=v2ProPlus sample_steps=8 sampler=vits_flow(no_steps)` → 1500 步 tqdm 进度 → `[mem] tts len=… freed …`。
- 文件时间戳：`gs_<seed>.wav` 的 LastWriteTime 应落在该任务运行时间内。

## 5. 服务启动链路（重要）
- GPT-SoVITS 服务（127.0.0.1:9968）只由网页后端 modelctl 拉起：网页点「GPT 批量找种子 → 开始」时后台自动 `ensure_tts` 启动 api.py，不要从外部直接拉起 api.py。
- 重启 8503 网页服务时，不要从被注入 aiep_sbox 的 shell 里用 Start-Process 启动（子进程会继承 `aiep_sbox.dll` / `aiep_ipc.dll` 注入，导致 api.py 在 `get_spepc → torch.stft` 调用 cuFFT 时 access violation 0xC0000005 崩溃）。用不带注入的方式启动：

```powershell
$cmd = '"I:\novel_reader_lite\.venv\Scripts\pythonw.exe" -m app.server'
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = 'I:\novel_reader_lite' }
```

- 验证进程树干净（输出应无 aiep/sbox 模块）：
```powershell
foreach ($p in (Get-Process python,pythonw -ErrorAction SilentlyContinue)) {
  $ci = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
  $m = @(); try { $m = ($p.Modules | Where-Object { $_.ModuleName -match 'aiep|sbox' } | ForEach-Object { $_.ModuleName }) -join ',' } catch {}
  "pid=$($p.Id) ppid=$($ci.ParentProcessId) inj=[$m] $($ci.CommandLine)"
}
```

## 6. 直接调接口（调试用，等价于网页按钮）
```powershell
$bid = '白洁_3e7272c3'
$base = "http://127.0.0.1:8503/api/book/$([uri]::EscapeDataString($bid))"
# 读状态/配置/固定参考（ref.samples 为 样本 文件夹实时扫描结果，ref.ref_audio_rel 为当前选中样本）
Invoke-RestMethod "$base/gptseed"
# 切换参考样本 = 同步修改本书生产音色（与主页面「朗读设置 → 音色」同一项；只接受 样本 目录内受支持音频，拒绝 ../ 等路径，音色变化会使已合成章节失效）
Invoke-RestMethod -Method Post -Uri "$base/gptseed/ref" -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes(@{ path = '豆包音色/小甜妹.mp3' } | ConvertTo-Json))
# 启动批量种子（test_text 必填，≤200 字；原样作为参考文本 prompt_text 与试听朗读文本；seeds 可逗号或数组）
$body = @{ test_text = '测试文本……'; seeds = '12345,54321,22222'; params = @{ temperature=0.92; top_p=0.98; top_k=50; speed=1.0 } } | ConvertTo-Json -Depth 4
Invoke-RestMethod -Method Post -Uri "$base/gptseed/start" -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
# 采样参数已锁定：只接受 0.92/0.98/50/1.0，传其他值返回 400
Invoke-RestMethod -Method Post -Uri "$base/gptseed/config" -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes((@{ params = @{ temperature=0.92; top_p=0.98; top_k=50; speed=1.0 } } | ConvertTo-Json -Depth 3)))
# 停止
Invoke-RestMethod -Method Post -Uri "$base/gptseed/stop" -ContentType 'application/json' -Body '{}'
```

## 7. 本次实测结果（job 94374059，网页后端触发，3/3 成功）
固定：参考音频 15.0s 白洁样本 + 中文普通话；测试文本 work/steps_test/text_used.txt（150 字）；sample_steps=8、cfg_rate=0.0；每请求带 seed。文件输出为项目统一 24kHz 单声道 16bit（normalize_wav）。
（注：本次实测 job 94374059 是在旧版固定 62 字参考文本下跑的，仅作历史记录；现行版本参考文本取 ③ 输入框文本。）

| 排名 | 种子 | 相似度 | 基频 Hz | 时长 s | 合成耗时 s | 文件 |
|---|---|---|---|---|---|---|
| 1 | 12345 | 81.6 | 242.4 | 30.22 | 20.64 | work/白洁_3e7272c3/gptseed/jobs/94374059/gs_12345.wav |
| 2 | 22222 | 81.0 | 228.6 | 32.46 | 15.33 | work/白洁_3e7272c3/gptseed/jobs/94374059/gs_22222.wav |
| 3 | 54321 | 79.4 | 235.3 | 35.62 | 17.24 | work/白洁_3e7272c3/gptseed/jobs/94374059/gs_54321.wav |

- 三个 seed 的 WAV 哈希互不相同；seed=54321 本次结果与 01:47:55 旧产物（32k 直出）重采样到 24k 后逐样本一致（长度 854880 帧、相关性 1.0000），证明同 seed 可复现且本次确为真实推理。
- 试听副本：`out/GPT批量找种子试听/`。
- 参考样本切换实测（2026-12-31）：GET `/gptseed` 的 `ref.samples` 扫到 9 个（根目录 2 个 + `豆包音色` 子目录 7 个，jpg 被过滤）；POST `/gptseed/ref {"path":"豆包音色/小甜妹.mp3"}` 返回 `ref_audio_rel=豆包音色/小甜妹.mp3`、`ref_wav=.cache/gptseed/refs/ref_0422b784dcbfdd47.wav`（24kHz mono 16bit，116430B，2.42s）；随后 job `dac71536`（seed=12345，测试文本 16 字）真实合成成功 1/1（`job.ref.sample_rel=豆包音色/小甜妹.mp3`、`job.ref.ref_wav` 指向该独立缓存；sovits-api.log 有 `[mem] tts start len=16`→`POST / 200`→`[seed] torch seed=12345`→`[sampling]`→1500 步 tqdm→`[mem] … freed`）。之后已切回默认 `少妇白洁001_3到18秒.mp3`（sha1 7a0700506143d0239120a24e83320eea208ed741）。非法路径（`../GPT-SoVITS/api.py`、目录、不存在文件、jpg、绝对路径）全部 400 拒绝；`.cache/quickseed/ref_meta.json`、`.cache/sovits_ref.wav`、`config.py` 时间戳未变。

## 8. 常见故障
- 弹窗没出现：旧页缓存，F5 刷新 8503（当前静态版本 `ui.js?v=20261231h13`）。
- 弹窗提示「本书音色对应的样本音频不可用」或「本书当前音色不是样本克隆音色」：说明主页面保存的音色引用失效或不是样本克隆音色；直接在主页面「朗读设置 → 音色」重新选一个现存样本并保存，GPT 试听会自动跟随。
- 409「请使用 GPT 专用批量找种子入口」：在 GPT 模式下调了旧 quickseed 接口；改走本弹窗。
- 任务 0/N、api.py 秒退：看 `sovits-api.log` 是否在 `[sampling]` 后无 tqdm 进度、无 `[mem] freed`，且 `app-*.log` 报 ConnectionError；若是，按第 5 节用 WMI 方式重启 8503 后重试。
- 生产配置未改：config.SOVITS_TOP_K=15、SOVITS_TOP_P=1.0、SOVITS_TEMPERATURE=1.0、SOVITS_REF_TEXT=""，GPT 专用值只在 `.cache/gptseed/config.json`。
