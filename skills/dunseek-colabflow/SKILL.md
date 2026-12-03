---
name: dunseek-colabflow
description: 使用本人 Google AI Pro 账号的 Flow、Gemini TTS 与 Colab 全链路制作角色一致短片：默认模式 A 走 Flow 多镜画面 + Gemini TTS 中文旁白 + Colab Whisper 自动字幕；可选开启模式 B（Colab MiniMax-H3 云端原生音画同生，支持主角中文开口对口型、环境拟音、rclone Google Drive 永久权重缓存及 L4/A100 高清档与 T4 省算力档）或双擎混搭。
---

> 本 Skill 会上报运行进度：运行前先读 scys.com/skillhub/llms/run-report.md，按本包 manifest.json 里 runEvents 的 when 在对应时机上报

# Dunseek ColabFlow · 有 Google Pro 就有视频工作室

## 模式选择（先定路线，再跑流程）

根据成片是否需要**多角色或主角精确中文开口对口型与同步动作拟音**，在以下三条路径中择一执行（面向已订阅 **Google AI Pro** 的创作者：符合条件的个人 Pro 账户通常包含 Flow 额度及月度 Colab 计算单元——常见为 200 CU/月，具体资格、地区、年龄、平台及家庭组限制以 Google 官方当下页面为准，无需单独订阅 Google AI Ultra；云端能否实时分配到 **A100 40GB / L4** 取决于 Colab 当下可用性、账号余额与区域配额，不作保证）：

1. **模式 A（默认 · Flow + Gemini TTS + Colab 旁白叙事流）**：最省额度，适合旁白解说、品牌故事、知识短片。用 Flow（Nano Banana 2.1 0 积分定妆 + Veo 3.1 Lite 单镜最高 `8s` 或 Omni 1.2 Flash `3–15s` `720p` 单镜画面）配合 Gemini TTS 自然配音与 Colab `faster-whisper` 自动字幕。
2. **模式 B（可选 · Colab MiniMax-H3 云端原生音画同生流）**：适合**多角色/主角中文开口对口型台词、环境动作拟音与单次 15 秒跨切镜不断气（`<scenetrans>`）**一次同步生成的短片。可先用 Flow 0 积分出首尾帧定妆（也可直接文生音画 `t2va`），再通过 `scripts/colab_h3_runner.py` 按实时可用性调度 Colab GPU：
   - **L4 / A100 / G4 高清加速档**（默认 `--gpu auto` 按 `L4 -> A100 -> G4 -> T4` 尝试，`--gpu max` 仅试 `A100 -> G4` 不降级，`--gpu best` 按 `A100 -> G4 -> L4` 尝试）：支持 8-step Turbo 快速档与 **A100 `1344×768` 非裁剪底模（`unpruned` + `fp16` Video VAE + 20 步原生无蒸馏）15.08 秒连贯档**（L4 自动自适应 `<= 1152×640` 与 `--lowvram`）；
   - **Tesla T4 三阶段省算力档**（`--gpu T4`）：为标准 12.7 GiB 宿主机内存设计的三进程隔离 GGUF `Q4_K_M` + Turbo v4 LoRA 管线（`864×480`、`6` 步）。
3. **模式 A+B 双擎混搭流**：大场景/空镜走模式 A Flow 快速出片，核心人物对口型特写走模式 B Colab MiniMax-H3 `i2va`/`fl2va`，最后统一混音对齐字幕并压制。

---

## 执行流程

### 1. 本地环境预检、关闭遥测与授权顺序

1. **先跑本地环境预检（有「缺少」先停下补齐，不要盲目开浏览器）**：
   - 模式 A 执行：`python3 scripts/preflight_check.py --mode flow`
   - 模式 B（MiniMax-H3）执行：`python3 scripts/preflight_check.py --mode h3 --rclone-conf ./.rclone.conf`
   - 双擎混搭执行：`python3 scripts/preflight_check.py --mode hybrid --rclone-conf ./.rclone.conf`
   - 该脚本仅检查本地命令、Python 虚拟环境导入、Chrome、密钥变量、`.rclone.conf` 文件权限与音视频校验工具是否存在，不触发登录、不改写配置、不查询余额、不启动云端会话。
2. **必须按此顺序完成授权与遥测关闭**：
   - 首次使用 `gflow` 前立即执行 `gflow telemetry off`（关闭 `gflow-cli` 默认开启的周度遥测）；
   - 执行 `gflow auth` 完成本人 Google Flow 登录，并用 `gflow credits user` 查看余额（仅用模式 B 纯 `t2va` 且不用 Flow 首帧时可跳过）；
   - 模式 A 或混搭需配置环境变量 `GFLOW_CLI_GEMINI_TTS_API_KEY`（本人 Gemini Developer API Key），不要写入代码仓或公开对话；
   - 执行 `colab usage` 触发 Google Colab OAuth 2.0 授权（凭证默认写入本机系统 keyring）。
3. **可选：一次性配置 MiniMax-H3 Google Drive 永久免弹窗缓存（`rclone`）**：
   - Colab 自带 `drive.mount` 属于单次实例临时授权（每次新开 GPU 都要在网页重新点弹窗）。如需跑模式 B 长期缓存 30+ GiB 模型权重与无 Pickle 的 Conditioning `.safetensors` 缓存，建议用 `rclone` 在本机完成一次性 `drive.file` 范围 OAuth 授权，把仅含 `[h3drive]` 块的配置文件保存为项目根目录 `./.rclone.conf`（务必 `chmod 600 ./.rclone.conf` 并写入 `.gitignore`，绝不入库）。之后运行 `scripts/colab_h3_runner.py` 传入 `--rclone-conf ./.rclone.conf` 即可无弹窗读写本人云盘 `MiniMax-H3-Cache/`（`models/`、`conditioning/`；**最终成片默认不上传云盘**，仅当清单显式设置 `"cache_video_to_drive": true` 时才会额外备份至 `videos/`）。
4. **macOS 低打扰与单会话桌面 2 引导**：
   - `gflow` 需要打开桌面 Chrome 处理交互与人机验证。阶段一出图优先用 `gflow run --config batch.json` 单会话跑完，阶段二视频批处理使用 `scripts/gflow_video_batch.py` 单会话完成，窗口弹出后可拖至 macOS 独立「桌面 2」后台续跑；全程严禁改动系统代理、严禁绕过人机验证或授权校验。
   - 不要在首次批处理时依赖 `--max-credits` 截断预算；应先跑单条镜头核对实际扣分（例如 `veo_3_1_lite` 为 10 积分/条）。

- **完成这一步后上报 `env_ready`**（可选，需已按 https://scys.com/onepage/mcpHelp 接入生财 MCP；若未接入或用户拒绝/关闭上报则安静跳过）。

---

### 2. 剧本台词去 AI 味、0 积分定妆与全首帧过审硬门禁

1. **旁白与对白台词去 AI 味定稿（5 项约束 + 末 3 行自检）**：
   - 无论模式 A 的解说旁白，还是模式 B 要交给 H3 开口念的中文台词，写完初稿后必须按以下规则定稿：
     1. 事实、数字、顺序一个都不许改，不许凭空增加未发生的经历和感受；
     2. 像真人在跟朋友复盘试出来的东西：先说看到了什么，再说判断，允许短句，允许一句话单独成段；
     3. 删掉对仗排比、“不是……而是……”、空泛总结句、每段结尾强行升华，以及“值得一提的是”“总的来说”这类连接词；
     4. 小标题或段首改成一句人话，让人一看就知道这段的结论；
     5. 定稿末尾固定附 **3 行自检**：`删掉了哪类句子` / `保留了什么` / `哪一处拿不准需要用户确认`。
2. **单会话生成定妆图与全部首帧（0 Flow 积分）**：
   - 调 **Nano Banana 2.1**（0 Flow 积分）生成 1 张高清横屏主角定妆图；多张首帧优先编写 `batch.json` 执行 `gflow run --config batch.json --output-dir <输出目录>`（支持 `"ref": "batch:N"` 引用同批定妆图），在同一次 Chrome 会话中串行出齐所有分镜首帧。
   - 采用 **「参考图 `ref` + 固定外貌文字锚点」双保险模板**（示例：`[Character Anchor: <年龄性别/体型>, <五官发型/眼镜或饰物>, <服装材质与颜色>, <光影色调>]`），并同步写入所有分镜首帧和视频提示词；文字锚点不可替代 `ref` 参考图。
3. **全首帧过审硬门禁（先审图再烧视频与 GPU 算力）**：
   - 必须逐张自检定妆照与全部分镜首帧预览图，连同分镜脚本表、台词正文与末 3 行自检一并交付用户确认。
   - **未经用户确认分镜台词与全部首帧预览前，严禁启动后续 Flow 烧积分生视频，也严禁拉起 Colab GPU 跑 H3 采样**。

- **完成这一步后上报 `frames_approved`**（提交并获得用户对脚本与全首帧的明确点头确认后上报）。

---

### 3. 核心音画生产（按所选模式二选一或混搭）

#### 路径 A：默认模式（Flow + Gemini TTS 音频先行）
1. **音频先行反推镜长（0 Flow 积分）**：全首帧过审后，先调用 `gflow` 内置 **Gemini TTS**（优先 `Puck` 音色，调 `generativelanguage.googleapis.com`）以 `1.000x` 原速合成整段中文旁白，禁用机械感强的 `edge-tts`。测算总时长与自然气口停顿后反推每镜 `duration` 填入 `videos.json`（注意 Flow `Veo 3.1` 单镜上限 `8s`，若需单镜无旁白口型的 `3–15s` `720p` 视觉长镜头可选 `omni-1.2-flash`）。若改台词需先重跑 TTS 再定镜长。
2. **离线预检与单会话批处理生视频**：
   - 准备显式固定版本的 Flow 批处理虚拟环境（只需执行一次；Python >= 3.11）：`uv venv --python 3.12 .venv-gflow && uv pip install --python .venv-gflow/bin/python gflow-cli==0.111.0`；
   - 先离线预检：`.venv-gflow/bin/python scripts/gflow_video_batch.py --config videos.json --dry-run`（强制限制路径不出 `--project-root`、仅接受常见图片后缀、未传 `--resume`/`--overwrite` 时拒绝覆盖已有成片，不弹窗不扣分）；
   - 再执行批处理：`.venv-gflow/bin/python scripts/gflow_video_batch.py --config videos.json`（在显式指定且已安装 `gflow-cli==0.111.0` 的 `.venv-gflow/bin/python` 进程内直接导入 `gflow_cli` 公开接口 `FlowApiClient`，不自动从 PATH 探测或拉起外部解释器，在单个 Chrome 会话内查批前余额、建/复用项目、串行出片并写 `batch_video_report.json`）。

#### 路径 B：可选模式（Colab + MiniMax-H3 云端原生音画同生）
1. **编写 H3 清单 `h3_jobs.json`（支持 15 秒原生多机位 `<scenetrans>` 生活流与多镜队列）**：
   - 多段拼接短镜容易产生画面割裂感；做人物互动故事短片时，**优先走单次 `15.0s`（对齐 `362` 帧@`24fps`）原生多机位 `<scenetrans>` 一遍出片**，并坚持「第四面墙生活感」——除非明确做口播解说，避免角色死盯镜头背稿，给人物真实动作、物品交互与视线交流（如收摊擦桌、递手机看样片、拉绳关灯）；
   - 严格按 **MiniMax-H3 官方三段式多模态提示词** 书写 `prompt`（`i2va` 传入 `first_frame`，首尾帧过渡传 `last_frame` 设 `mode: "fl2va"`）：
     1. **首帧锚定首行（`i2va`/`fl2va` 必填）**：第一行逐字写 `For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.` 并空一行；
     2. **三大顶层字段按序排列**：`integrated_multimodal_description:`、`overall_soundscape:`、`non_diegetic_music:`（写实生活流填 `N/A`）；
     3. **声纹锚定与中文台词标签**：每位说话人首次出场固定标 `(S1)` / `(S2)` 并紧跟音高/音色/语速英文描述；所有中文开口台词严格包裹在 `The speaker (S1) says: <d>[Chinese] 中文台词正文</d>` 内；
     4. **单次 15 秒原生切镜与 `<scenetrans>` 跨切不断气**：`[Shot 1]` 不写时间戳，机位切换另起段写 `[Shot 2] At 00:07.600, the camera cuts to ...`；若同一句台词横跨切镜，在前半句 `<d>` 结尾写 `<scenetrans></d>` 并注明 `while the speaker's voice continues seamlessly across the cut`，切镜后 `[Shot 2]` 接着写 `<d>[Chinese] <scenetrans>...`，即可让说话声与雨声/环境底噪跨镜丝滑延续；
     5. **`overall_soundscape` 纯拟音铁律**：用一段 1–4 句英文仅总结环境底噪、动作交互拟音与非语言人声（雨声、门铃、手机震动、开关咔哒声、轻笑），**严禁在此重复任何对白内容或声音 timbre 描述**。
   - **参数档位建议（实际 GPU 型号取决于 Colab 实时可用性与账户余额，不作保证）**：
     - **A100 40GB 高清 15 秒档**：加传 **`--gpu max --unpruned --no-lora --fp16-vae`**，配 `1344×768`、`duration_seconds: 15.0`（`362` 帧），跑 `31.70 GiB` 非裁剪底模 + `fp16` Video VAE + 20 步原生无蒸馏采样（按本次终端实测单条 `15.08s` 消耗 `6.02 CU`，具体扣除以当下计费率为准）；
     - **L4 / 默认高效档**：设 `duration_seconds` `4.0–15.0`、`steps: 8`（Turbo 加速），L4 自动自适应画幅与 `--lowvram`（3 条 ~5s 镜实测耗 `0.75 CU`）；
     - **T4 省算力档**：`--gpu T4`，默认 `864×480`、`steps: 6`（T4 GGUF 路径仅支持 Turbo LoRA 加速与 Pruned Q4_K_M 权重，`use_lora=true` 且 `lora_strength > 0`，并按配置应用 `--crf` 重编码；传入 `--no-lora` / `--unpruned` 时，`--gpu T4` 会直接拒绝，`--gpu auto` 会自动跳过 T4）；
     - 脚本内置成本与范围护栏（`steps` 限 `1–50`、`crf` 限 `0–51`、`lora_strength` 限 `0.0–2.0`、`duration_seconds` 限 `4.0–15.0`、`seed` 非负整数），拉起 GPU 前先打印完整配置清单。
2. **离线预检与单会话云端生成**：
   - 先离线校验边界、帧数与目标文件名：`python3 scripts/colab_h3_runner.py --config h3_jobs.json --dry-run`
   - 启动云端执行（`--gpu auto` 按 `L4 -> A100 -> G4 -> T4` 尝试，`--gpu high` 仅试 `L4 -> A100 -> G4`，`--gpu max` 仅试 `A100 -> G4` 不降级，`--gpu best` 按 `A100 -> G4 -> L4` 尝试；有 `./.rclone.conf` 时传 `--rclone-conf ./.rclone.conf` 走免弹窗永久云盘缓存，未传则默认 `--drive-mode auto` 走云端临时 SSD 高速下载不弹挂盘网页，仅显式传 `--drive-mode mount` 时触发网页挂盘）：
     ```bash
     python3 scripts/colab_h3_runner.py \
       --config h3_jobs.json \
       --rclone-conf ./.rclone.conf \
       --gpu max --unpruned --no-lora --fp16-vae \
       --eq-polish
     ```
   - **架构细节（透明说明）**：
     - 分配到 **L4 / G4 / A100** 时，只初始化一次固定 commit 且工作区干净的 ComfyUI + VideoHelperSuite（`scripts/h3_remote_setup.py`，使用 `--index-url https://pypi.org/simple` 与固定版本约束安装 Python 依赖并对全部权重校验字节数与 SHA-256），再串行运行 `scripts/h3_remote_infer.py`（通过本地回环 `127.0.0.1:8188` 提交工作流并由 `ffprobe` 校验音视频双流完整）；
     - 分配到 **Tesla T4** 时，自动走 `scripts/h3_remote_t4.py` 三阶段进程隔离流水线（Stage A 编码无 Pickle 的 `.safetensors` 条件张量写入缓存并退出释放 14.6 GiB 编码器 -> Stage B `--bf16-unet` GGUF Q4_K_M + Turbo v4 LoRA 采样退出释放 -> Stage C fp16 视频 VAE + fp32 音频 VAE 解码），峰值宿主机内存约 8.7 GiB（低于标准 T4 12.7 GiB 限制）；
     - 建机时自动附带 `COLAB_CLI_ASSIGN_RETRIES=3`、`COLAB_CLI_RETRY_BACKOFF=10` 保持同一 `nbh` 会话窗口避免冷启动 `503`；传入 `--eq-polish` 时本机 `ffmpeg` 以视频零重编码复制对 H3 音频跑三段去刺耳均衡与 45Hz 高通滤波；所有拉回产物经随机安全临时文件写入与 SHA-256 校验，停机前按需回传刷新的 `.rclone.conf`，并无条件执行 `finally` 强制停机与 fail-closed `colab sessions` 核验。

#### 混搭模式（A+B）
- 空镜、广角动作镜走路径 A `gflow_video_batch.py` 出片，主角正脸开口对口型特写镜走路径 B `colab_h3_runner.py` 出片，统一送入下方选段、字幕与云端成片压制。

- **完成这一步后上报 `media_ready`**。

---

### 4. 一阶量化审片（逐 2 秒原片选段）

- 全部原片生成后、送入最终混压之前，逐条检查每段原始视频：按**每 2 秒给画面（及 H3 原生口型与音效）打 1–10 分**，标注扣分原因（穿帮、口型脱节、僵住、模糊、杂音），只挑高分干净片段标定每镜实际入出点。
- **反幻觉铁律**：没看清、拿不准的秒数直接明说，禁止猜测；剪辑与字幕对齐前必须对照原片亲眼核验入出点。

---

### 5. Colab 云端混音、Whisper 字幕对齐与 720p/高清压制

- 若成片需要统一多镜转场、`-16 LUFS` 响度标准化、`18%` 原生底噪混音或烧录 `Noto Sans SC` / `Noto Sans CJK SC` 双行中文字幕（模式 A 必选，模式 B/混搭按需拼接配音或口播字幕）：
  1. 为每次任务生成**唯一会话名**（例如 `colabflow-<任务短名>-<时间或随机后缀>`），因为 `google-colab-cli` 本机状态库以会话名为主键，并发任务共用同名会话会相互覆盖导致停错实例；
  2. 执行 `colab new -s <唯一会话名> --gpu T4`，所有长耗时 `colab exec` 必须带上 `--timeout 300`（防止默认 30 秒无输出断连）；
  3. 对模式 A 旁白先转纯 WAV/PCM 再跑 `faster-whisper` 识别对齐时间轴生成 `.ass` 字幕（规避 PyAV/CUDA 兼容问题）；H3 原生对口型片段若台词已定稿，优先结合音频时间轴人工校对 `.ass` 起止点；
  4. 按第 4 步核验后的入出点在云端压制为 MP4，并抽帧截图全部拉回本地。

---

### 6. 按唯一会话名销毁 Colab 会话与二阶终审验收

1. **停机与双核验**：
   - 成片与截帧拉回本地后，`scripts/colab_h3_runner.py` 会在 `finally` 无条件执行 `colab stop -s <session>` 并检查 `colab sessions` 成功返回（仅当 `session_cleanup_verified=true` 才以状态码 `0` 退出，否则明确报错退出码 `13` 禁止上报完成）；任何手动启用的临时会话也必须立即执行 **`colab stop -s <唯一会话名>`**；
   - 运行 `colab sessions` 确认 `<唯一会话名>` 已消失，并运行 `colab usage` 核对当前算力余额与活跃任务数。
2. **交付清单与真实账单**：
   - 交付最终 MP4 成片、各镜头实拍带字幕截帧、实耗 Flow 积分前后余额（`batch_video_report.json`）、Colab 计算单元消耗与阶段耗时（`h3_batch_report.json` 及 `colab usage`），以及 Gemini TTS Key 渠道说明；
   - 如实写明未核查范围（例如已完成 `ffprobe` 流检验、字幕与截帧目检，但主观听感、情绪和口型自然度需用户亲自试听确认）。
3. **二阶量化审片（挑剔审片官 10 分制终审）**：
   - 按同类爆款水准对成品从头到尾打 10 分制（禁止只因“比上一版好”虚高打分），核查 **画面（模糊/切头/压字/错别字/穿帮/僵住）**、**节奏（前 3 秒钩子/中段拖沓）**、**声音（口型/字幕错位、杂音/爆音）** 三维度；
   - 优点最多写 `3` 句，其余全部列问题并按「**必须改 / 建议改**」排序，标明大约秒数、现象与改法；执行任何返工前，必须拖回对应秒数亲眼/亲耳复核。

- **完成这一步后上报 `session_closed`**（仅在交付成片与截帧、且 `colab sessions` 核验云端会话已完全销毁 `session_cleanup_verified=true` 之后上报）。

---

## 外部能力与命令行工具清单（K5 / K6 / K7 / R3 声明）

本 Skill 纯标准库本机入口与校验脚本（`scripts/validate_skill.py`、`scripts/preflight_check.py`、`scripts/colab_h3_runner.py`）支持 Python 3.9+；`scripts/gflow_video_batch.py` 需使用显式创建的固定版本虚拟环境 `.venv-gflow/bin/python`（Python 3.11+ 并安装 `gflow-cli==0.111.0`）直接进程内导入 `gflow_cli` 公开接口（不会从 PATH 自动探测或拉起外部解释器）；远端编排脚本（`scripts/h3_remote_*.py`）在用户本人临时 Colab GPU 容器内从官方 PyPI（`--index-url https://pypi.org/simple`）按固定版本约束文件（`/content/h3_pip_constraints.txt` / `/content/h3_t4_work/torch_lock.txt`）安装开源推理依赖，保护 Colab 原生 `torch`/`triton` 版本不被破坏，**不内置任何独立远程服务器**。所调用的全部命令行工具、固定版本及官方来源如下：

| 命令行工具 | 用途 | 固定版本与官方安装方式 | 所需权限 |
|---|---|---|---|
| `gflow` | 驱动 Google Flow 出图/生视频与 Gemini TTS 合成旁白（第三方开源包 `gflow-cli`；另有批处理脚本 `.venv-gflow` 同版本包依赖） | `uv tool install gflow-cli==0.111.0`（批处理另有 `uv venv --python 3.12 .venv-gflow && uv pip install --python .venv-gflow/bin/python gflow-cli==0.111.0`） | 本机执行权限、本人 Google Flow 登录态与 `GFLOW_CLI_GEMINI_TTS_API_KEY` |
| `colab` | 创建、收发文件、执行命令与停止本人 Colab 实例（Google Colab 官方开源 CLI `google-colab-cli`） | `uv tool install google-colab-cli==0.8.0` | 本机执行权限与 Google Colab OAuth 2.0（含 `userinfo.email`/`cloud-platform`/`drive.file`） |
| `uv` | 按固定版本安装独立 CLI 工具及创建批处理 `.venv-gflow` 虚拟环境 | 官方 `uv` CLI 工具（Astral 官方发布渠道） | 仅本机受限安装权限 |
| `rclone` | 本机一次性授权与 Colab 端免弹窗同步 `MiniMax-H3-Cache/` 权重与无 Pickle 缓存 | 本机推荐官网/包管理器安装；Colab 端通过 `apt-get` 安装 | Google Drive 最小范围权限 `drive.file`（仅限工具创建和授权的缓存目录） |
| `ffmpeg` | 本机 H3 音轨去刺耳 EQ 后处理及云端音画混压烧录字幕 | 本机可选安装；Colab 端通过 `apt-get` 安装 | 仅读写本次任务指定的音视频文件路径 |
| `ffprobe` | 本地与云端核验成片分辨率、帧率、时长与音视频双流完整性 | 随 FFmpeg 附带；Colab 端通过 `apt-get` 安装 | 对目标 MP4 文件的只读检测权限 |
| `python3` | 运行本地与云端编排脚本 | 纯标准库本机脚本兼容 Python 3.9+；模式 A 批处理 `.venv-gflow/bin/python` 需 Python 3.11+（`gflow-cli==0.111.0` 要求）；Colab 远端推理环境需 Python 3.11+（Colab 默认 3.12，固定依赖 `transformers==5.25.1` 要求 `>=3.11`） | 仅执行本 Skill 脚本与本次任务目录读写 |
| `apt-get` | 仅在用户本次临时 Colab 实例内安装官方源工具（`aria2`/`ffmpeg`/`rclone`） | Colab Ubuntu 基础镜像自带 | 仅在本次临时云端容器内安装所需软件 |
| `git` | 在临时 Colab 实例内按固定 commit 检出并校验 ComfyUI 与开源节点仓 | Colab 镜像自带 | 从公开 GitHub 只读拉取指定固定提交，不推送任何内容 |
| `aria2c` | 在临时 Colab 实例内多线程拉取公开 Hugging Face 模型权重并强制核验字节数与 SHA-256 | 在临时 Colab 容器通过 `apt-get install aria2` 安装 | 仅从 `huggingface.co` 下载指定固定版本公开模型权重 |
| `curl` | 在临时 Colab 容器内向本机回环地址 `127.0.0.1:8188` 的 ComfyUI 提交与查询本地任务 | Colab 镜像自带 | 仅请求容器本机回环服务 `127.0.0.1:8188`，不对外发任何数据 |
| `nvidia-smi` | 在 Colab T4 执行采样期间轮询显存占用用于日志监控 | Colab GPU 实例驱动自带 | 对当前实例 GPU 状态的只读查询 |

**第三方代码、CLI 与模型固定修订及许可证清单（注意：上游仓库与模型各自适用其原始许可，不适用本包 MIT 协议）**：

| 组件 | 作者 / 组织 | 官方来源 | 固定版本 / Commit | 许可证 | 商用与使用边界 |
|---|---|---|---|---|---|
| `gflow-cli` | Flavio Oliva | `https://github.com/ffroliva/gflow-cli` | `0.111.0` | `MIT` | 遵循 Google Flow/Gemini 条款及本包用户自担责边界 |
| `google-colab-cli` | Google Colab | `https://github.com/googlecolab/google-colab-cli` | `0.8.0` | `Apache-2.0` | 仅操作用户本人授权的 Colab 运行时与 Drive |
| `ComfyUI` | Comfy-Org | `https://github.com/Comfy-Org/ComfyUI` | `82994d9cb928d3d88cbf1c0e02d87a715aca6398` (L4/A100)<br>`9a9fdb10ed144ce760d9682cb247526ea23cc525` (T4) | `GPL-3.0` | 若基于 ComfyUI 二次分发修改版源码须遵守 GPL-3.0 |
| `ComfyUI-VideoHelperSuite` | Kosinkadink | `https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite` | `775ae691ecbab6a6d09a2c186f95d130cf8a10d3` | `GPL-3.0` | 若二次分发衍生源码须遵守 GPL-3.0 |
| `ComfyUI-GGUF` | city96 | `https://github.com/city96/ComfyUI-GGUF` | `6ea2651e7df66d7585f6ffee804b20e92fb38b8a`（仅向 `loader.py` 注入 `minimax_h3` 并校验前后 SHA-256） | `Apache-2.0` | 保留原版权声明 |
| `ComfyUI-MiniMax-H3-Turbo` | Larryvrh | `https://github.com/Larryvrh/ComfyUI-MiniMax-H3-Turbo` | `55fee864dd7b2976b1c4ce3c3d5f7968f181409f` | `Apache-2.0` | 保留原版权声明 |
| `Comfy-Org/MiniMax-H3` | Comfy-Org / MiniMax | `https://huggingface.co/Comfy-Org/MiniMax-H3` | `4b53a35191437de05370da548e59aeabe2a5a09a` | `minimax-h3-community-license-agreement` | 商用须遵守 MiniMax-H3 社区许可（不归属本包 MIT） |
| `Abiray/MiniMax-H3-Pruned-GGUF` | Abiray | `https://huggingface.co/Abiray/MiniMax-H3-Pruned-GGUF` | `76061e7fe4866dbc68903bfdf852430f0f1b2487` | `minimax-h3-community-license-agreement` | 同上，T4 Q4_K_M 量化衍生件同样受社区许可约束 |
| `larryvrh/MiniMax-H3-Turbo-Lora` | larryvrh | `https://huggingface.co/larryvrh/MiniMax-H3-Turbo-Lora` | `43a74557ac3f6539db8e0f2a959d03feb7a81480` | `Apache-2.0` | 权重微调件按 Apache-2.0，配合基础模型时须同步守基模协议 |
| `assets/*` (7 件配图与动图) | 本 Skill 作者 | 包内 `assets/` 目录 |随 `v0.2.0` 同库发布 | 本包图版 `MIT` + 生成帧受对应模型协议约束 | 系作者本人实跑 Google Flow 与 MiniMax-H3 的原片截帧与自绘长图，不含第三方图库或水印 |

---

## 数据用途、上传范围与发送去向（P3 说明）

- **数据用途与上传范围**：本 Skill 仅用于生成本次短片与云端后处理。上传至用户本人临时 Colab 实例 `/content` 目录的文件严格限定为本次分镜首尾帧图片、任务配置 JSON、混音/推理脚本以及可选的专用 `[h3drive]` `.rclone.conf`；**绝不扫描、读取或上传无关本机文件、浏览器 Cookie、SSH 私钥或其他工具凭证**。
- **保存方式与保留/删除边界**：生成的图视频素材、账单报告 JSON 与成片均以随机安全临时文件校验后写入用户指定的本地 `--project-root` 项目目录内（`colab_h3_runner.py` 与 `gflow_video_batch.py` 强制禁止路径穿越与符号链接读写）；模式 B 的模型权重（`models/`）与无 Pickle 条件张量缓存（`conditioning/*.safetensors`）可选择保存在用户自己 Google Drive 的 `MiniMax-H3-Cache/` 目录下。**默认不向 Google Drive 上传最终成片**；仅当用户在任务清单显式传入 `"cache_video_to_drive": true` 且启用云盘后端时，才额外备份至本人 Google Drive `MiniMax-H3-Cache/videos/`，云盘缓存长期保留直至用户本人按需在 Google Drive 手动删除或清理目录。
- **发送去向**：提示词与首帧定妆仅发往本人账号下的 **Google Flow**；旁白文本仅发往 `GFLOW_CLI_GEMINI_TTS_API_KEY` 对应的 **Gemini Developer API**（`generativelanguage.googleapis.com`）；云端推理/压制文件与权重缓存仅在用户本人 **Google Colab** 临时会话及本人 **Google Drive** 之间流转；若用户同意开启可选运行上报，仅向生财 SkillHub 上报运行步骤键、时间与标准失败类型键，绝不上报任何用户输入、台词、文件路径或成片内容。

---

## 已知局限与使用边界

1. **算力与排队耗时差异**：Flow 依靠网页 Chrome 会有少量焦点抢占；Colab **L4 / A100** 跑 5 秒级 8 步 Turbo 推理通常仅数分钟，若开启 A100 15 秒 20 步无蒸馏满血档实测总耗时约 `2140s`（~35 分钟，消耗 `6.02 CU`），**Tesla T4** 虽能靠三阶段进程隔离将峰值内存压在 ~8.7 GiB 跑通，单镜 6 步采样仍需约 40 分钟（冷缓存首跑含上传 `31.52 GiB` 权重实测 `4344.25s`、消耗 `1.51 CU`）。
2. **口型与一致性上限**：参考图 + 文字锚点显著提升角色连贯性，H3 可生成原生中文开口对口型与环境拟音，但复杂长句仍可能偶发口型略漂移、咬字发飘或细节穿帮，必须依赖第 2 步审首帧与第 4/6 步量化审片把关。
3. **本 Skill 仅编排用户本人合法订阅工具**：不提供订阅代买，不包含任何自动绕过登录、绕过 reCAPTCHA 或篡改代理的逻辑；所有外网连通以用户当下网络环境为准。
