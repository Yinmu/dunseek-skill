# Dunseek ColabFlow · 有 Google Pro 就有视频工作室

![Dunseek ColabFlow 首屏总览](assets/01-hero-banner.jpg)

**给谁用、解决什么痛点**：面向已订阅 **Google AI Pro**（及以上）且符合资格的创作者（符合条件的 Pro 个人账户通常包含 Flow 额度与月度 Colab 计算单元，常见为 200 CU/月；订阅价格、地区与家庭组资格及显卡可用性以 Google 官方当下页面为准，**无需额外开通 Ultra**，按所选模式另配本人 Gemini Developer API Key 或 Google Drive 缓存配置）。装上这个 Skill，你的 AI 助手（Claude Code / Codex / Cursor / Antigravity）就能把 **Google Flow**、**Gemini TTS** 与 **Google Colab（含可选 MiniMax-H3 原生音画同生）** 串成一条云端视频工作室流水线——**不用额外买剪辑软件、不用懂复杂工作流参数**，既能跑省积分的“旁白+多镜”模式，也能在实时分到 **A100 40GB / L4 / T4** 时跑通 **15 秒原生多机位切镜 + 精确中文对口型 + 环境拟音同生** 的故事短片。

> 支持三条工作流：**模式 A（默认 Flow + Gemini TTS + Whisper 字幕）**、**模式 B（可选 Colab MiniMax-H3 原生音画同生，支持 L4 高效档、`--gpu max --unpruned --no-lora --fp16-vae` 仅试 A100/G4 的 15 秒 768p 连贯档、T4 三阶段省算力档 + rclone 无 Pickle 云盘缓存）**，以及 **模式 A+B 双擎混搭**。

## 实拍流程与成片动态预览

![Dunseek ColabFlow 实拍流程与成片动态预览](assets/colabflow-promo-preview.gif)

## 适合谁 / 不适合谁

- **适合**：已有符合资格的 **Google AI Pro** 及以上订阅（通常包含 Flow 额度与月度 Colab CU，无需 Ultra；实时配额与地区限制以 Google 官方条款为准），想做出角色前后一致、带自然中文配音/字幕，甚至单次 15 秒双人第四面墙生活流对话 + 原生中文对口型短片的创作者与自媒体作者。
- **不适合**：没有 Google AI Pro 及以上订阅、无法登录本人 Google 账号与 Colab、或需要 Premiere / DaVinci 级逐帧多轨精剪与复杂合成特效的专业剪辑师。
- **边界声明**：本 Skill 只编排本地已安装的固定版本/官方来源 CLI 并仅在用户本人授权账号内流转当次任务所需素材，不代购额度、不包含任何绕过鉴权或自动狂刷逻辑。

## 双模式能力对比（按镜头需求选路线）

| 维度 | 模式 A（默认 · Flow + Gemini TTS + Colab 压制） | 模式 B（可选 · Colab MiniMax-H3 音画同生） |
|---|---|---|
| **核心能力** | 主角定妆 0 积分 + 多镜画面（Veo 3.1 单镜最高 8s；Omni 1.2 Flash 单镜可达 3–15s `720p`）+ 自然中文旁白 + Whisper 自动对齐字幕 | **画面 + 多角色中文开口对口型台词 + 原生 `<scenetrans>` 跨切不断气 + 环境拟音一次同生**（支持 `t2va`/`i2va`/`fl2va`） |
| **适用镜头** | 故事解说、跨场景空镜、大景运镜 | 人物真实互动对话、需要声场连贯 15 秒切镜与精准动作拟音同步 |
| **算力与花费** | 单镜 10 Flow 积分（`veo_3_1_lite`）+ 极低 Colab T4 压制单元 | 0 Flow 积分（Nano Banana 2.1 0 积分首帧锁角）+ 本人 Colab 账户实时可分配 GPU（**L4 / A100 40GB 高清档** 或 **T4 省算力档**，可用性视实时配额而定） |
| **云端缓存** | 随用随开、拉回即销毁，无需大模型缓存 | 支持 `rclone`（`drive.file`）一次性授权后免弹窗读写本人 Google Drive `MiniMax-H3-Cache/` |
| **双擎混搭** | 远景与转场镜走 **模式 A**，主角近景开口说台词镜头走 **模式 B**，统一压制成片 | 同左 |

---

## 真实实测案例与基准账单

### 案例 1：《橘猫宇航员出征》15.26 秒跨场景短片（模式 A · 实耗 20 Flow 积分）

![案例 1：橘猫宇航员出征全链路](assets/02-case-astronaut-cat.jpg)

1. **主角定妆（0 Flow 积分）**：Nano Banana 2.1 生成 `1376×768` 定妆图，固定胖橘圆脸、白宇航服与蓝色猫爪徽章；
2. **双镜跨场景（20 Flow 积分）**：镜头 1 `i2v` 出征 + 镜头 2 `r2v` 切到太空空间站舷窗，角色造型前后一致；
3. **自然配音与云端压制**：Gemini TTS（`Puck` 音色）生成 `12.27s` 中文旁白，在唯一命名的 Colab T4 会话完成 `-16 LUFS` 混音、`18%` 原生底噪叠加与 `faster-whisper` 字幕对齐压制 `1280×720` MP4（原文端到端观察耗时约 `2 分 14 秒`，云端压制执行 `64.39s`），交付后立即停机释放。

### 案例 2：《深夜雨天橘猫咖啡馆》22.59 秒三镜叙事短片（模式 A · 实耗 30 Flow 积分）

![案例 2：深夜雨天橘猫咖啡馆三镜连贯](assets/04-case-midnight-cafe.jpg)

从手冲特写、正脸暖心递咖啡切到雨窗外远景，同一只戴圆框眼镜、穿绿围裙的橘猫跨越三个机位连贯出镜，结尾完整保留雨夜环境底噪与双行白色电影字幕。

### 案例 3（v0.2.0 门面实拍）：《雨夜手作小铺打烊》15.08 秒双人第四面墙生活流（模式 B · 0 Flow 积分 + 6.02 Colab CU）

![案例 3：雨夜手作小铺打烊三幕对照](assets/05-case-rainy-craftshop-h3.jpg)

![雨夜手作小铺打烊 15 秒实拍动图预览](assets/rainy-craftshop-h3-preview.gif)

1. **为什么不用 3 段拼接**：多条 5 秒短镜硬拼容易产生画面与声场割裂、角色盯着镜头背台词也显刻意；本片改走 **单次 `15.08s`（`362` 帧@`24fps`）原生多机位 `<scenetrans>` + 第四面墙自然对话**；
2. **Pro 账号实测 A100 40GB 满血画质与口型（视云端实时可用性而定）**：Flow Nano Banana 2.1 生成首帧定妆（**0 Flow 积分**，`22,385 → 22,385`），本次在个人 **Google AI Pro 账号**下成功于 Colab 分配到 `NVIDIA A100-SXM4-40GB`，跑 `--gpu max --unpruned --no-lora --fp16-vae`（`31.70 GiB` 非裁剪底模 + `fp16` Video VAE + 20 步原生采样），输出 `1344×768` 双人对口型成片（两机位跨切不断气 + 结尾机械拉绳关灯熄灯声），本地 `faster-whisper` 无提示词盲测识别全部 **44/44 个中文台词汉字**（四句中文台词含标点 54 字符），总耗 **`6.02 CU`**（`439.83 → 433.81`）；
3. **随用随焚、零多余消费**：生成完通过随机安全临时文件拉回本地并校验 SHA-256，经 EQ/响度微调与字幕压制后在 `finally` 无条件停机并强制通过 `colab sessions` 核验销毁；按本次 `6.02 CU` 折算可作为单条成本参考（非固定承诺，实际取决于实时可用性、区域与当下费率），若仅做 ~5 秒快测，也可切 **L4 Turbo 档（3 镜实耗 `0.75 CU`）** 或 **T4 省算力档**。

### 案例 4：模式 A 五步旁白路线图与全量实测账单总表

![模式 A 五步旁白路线图（完整双模式 6 阶段流程见 SKILL.md）与实测账单](assets/03-workflow-and-cost.jpg)

> 注：上图展示模式 A 的五步旁白简化路线图与早期两条短片账单；引入模式 B（MiniMax-H3）与终审核验后的完整 6 阶段流程见 [SKILL.md](SKILL.md)。

| 实测项目 | 配置与方案 | 实耗 Flow 积分 | 实耗 Colab 算力 |
|---|---|---|---|
| **短片 1**：深夜雨天橘猫咖啡馆（`22.59s · 3 镜`） | 模式 A：Nano Banana + 3× `veo_3_1_lite` + Gemini TTS + T4 压制 | **30 积分**（`1,050 → 1,020`） | **约 0.10 单元** |
| **短片 2**：橘猫宇航员出征望地球（`15.26s · 2 镜`） | 模式 A：Nano Banana + 2× `veo_3_1_lite` + Gemini TTS + T4 压制 | **20 积分**（`1,020 → 1,000`） | 两片含 3 轮压制共 **0.17 单元** |
| **H3 门面成片**：雨夜手作小铺打烊（`15.08s · 原生切镜`） | 模式 B（A100 40GB）：`1344×768` 非裁剪底模 + `fp16` VAE + 20 步原生无蒸馏 + `<scenetrans>` | **0 积分**（`22,385 → 22,385`） | **6.02 计算单元**（`439.83 → 433.81`，含临时 SSD 拉取权重与推理 `2140.21s`） |
| **H3 快速档（L4 Turbo）**：3 条 ~5 秒对口型镜头 | 模式 B（L4 22.5GB）：`int8_convrot` 裁剪版 + 8 步 Turbo LoRA | **0 积分** | **0.75 计算单元**（`440.95 → 440.20`） |
| **H3 冷缓存首跑（Tesla T4）**：5.17 秒雨夜录音棚 | 模式 B（T4 15GB）：三阶段 GGUF `Q4_K_M` + Turbo v4 + `rclone` 备份 `31.52 GiB` 权重 | **0 积分**（首跑 `4344.25s`，含入盘 `1529.5s`） | **1.51 计算单元**（`442.55 → 441.04`） |

> 注：以上数据均来自本人账号终端 `gflow credits`、`colab usage`、`h3_batch_report.json` 与 `batch_video_report.json` 实测记录；具体耗时与计算单元扣除以你当次账号配额与云端实时调度为准。

---

## 快速上手步骤

1. **按顺序完成固定版本 CLI 与模式 A 批处理虚拟环境安装及个人授权（首次使用必关遥测）**：
   ```bash
   uv tool install gflow-cli==0.111.0
   uv tool install google-colab-cli==0.8.0
   # 仅模式 A 批处理脚本需要：创建显式固定版本运行环境（Python >= 3.11）
   uv venv --python 3.12 .venv-gflow
   uv pip install --python .venv-gflow/bin/python gflow-cli==0.111.0
   gflow telemetry off
   gflow auth
   gflow credits user
   export GFLOW_CLI_GEMINI_TTS_API_KEY="<你的 Gemini API Key>"
   colab usage
   ```
   - 如使用模式 B，建议通过 `rclone` 本机一次性完成 `drive.file` 范围授权并保存为 `./.rclone.conf`（`chmod 600`，不要写入版本库），避免每次开新 Colab GPU 都弹出网页点挂载。
2. **跑本地环境预检与离线验证**：
   - 模式 A 预检（需用已装 `gflow-cli` 的虚拟环境）：`.venv-gflow/bin/python scripts/preflight_check.py --mode flow`
   - 模式 A 批处理离线试跑：`.venv-gflow/bin/python scripts/gflow_video_batch.py --config videos.json --dry-run`
   - 模式 B（MiniMax-H3）预检（纯标准库，直接用 `python3`）：`python3 scripts/preflight_check.py --mode h3 --rclone-conf ./.rclone.conf`
   - 本地技能包完整性校验：`python3 scripts/validate_skill.py`
3. **一句人话跑全流程（先审首帧再出片）**：
   - 模式 A：`用 dunseek-colabflow 帮我做一个橘猫当宇航员出征的 15 秒配音短片，先出脚本和 0 积分首帧给我看。`
   - 模式 B（H3 满血 15 秒）：`用 dunseek-colabflow 的 H3 模式（--gpu max 优先尝试 A100/G4，视实时可用性与配额而定），帮我做一条 15 秒双人生活流对话短片（原生 <scenetrans> 切镜），先出 0 积分首帧过审后再上云端生成。`
   - 本机可通过 `python3 scripts/colab_h3_runner.py --config h3_jobs.json --gpu max --unpruned --no-lora --fp16-vae --dry-run` 先做离线预检。

---

## 外部依赖、命令行工具与开源许可声明（K5 / K6 / K7 / R3）

本 Skill 包内含说明书、配图、仅用 Python 标准库的离线校验/预检与本机调度脚本（`scripts/validate_skill.py`、`scripts/preflight_check.py`、`scripts/colab_h3_runner.py`）、Flow 单会话批处理脚本（`scripts/gflow_video_batch.py`）以及 Colab MiniMax-H3 远端编排脚本组（`scripts/h3_remote_*.py`）。使用过程中涉及的全部外部能力、固定版本与许可证边界如下：

1. **可选：生财 MCP（`scys-mcp`）运行进度上报**：使用生财 MCP 执行可选运行进度上报时，需要先按照 `https://scys.com/onepage/mcpHelp` 接入生财 MCP（仅上报进度事件键、耗时时间与标准失败类别，绝不上报用户台词、本地路径或成片；未接入或关闭上报时自动跳过）。
2. **命令行工具与固定源码来源**：

| 工具名 | 用途 | 固定版本与官方安装方式 | 所需权限与许可 |
|---|---|---|---|
| `gflow` | 调用 Google Flow（Nano Banana 2.1 / Veo 3.1 Lite）及 Gemini TTS（第三方 PyPI `gflow-cli`） | `uv tool install gflow-cli==0.111.0`（批处理另有 `.venv-gflow` 安装同版本包） | 本机执行、Chrome 交互、本人 Flow 登录与 `GFLOW_CLI_GEMINI_TTS_API_KEY`（`MIT`） |
| `colab` | 创建、收发文件、执行远端脚本与停止本人 Colab 会话（Google Colab 官方 `google-colab-cli`） | `uv tool install google-colab-cli==0.8.0` | 本机执行与 Google Colab OAuth 2.0（含 `userinfo.email`/`cloud-platform`/`drive.file`，`Apache-2.0`） |
| `uv` | 按固定版本安装 `gflow-cli` / `google-colab-cli` 工具及创建 `.venv-gflow` | 官方 `uv` 安装渠道 | 仅本机受限安装权限 |
| `rclone` | 本机一次性生成受限凭证并在 Colab 内自动读写本人云盘 `MiniMax-H3-Cache/` | 本机官网/包管理器安装；Colab 通过 `apt-get` 安装 | Google Drive `drive.file` 权限（`0600` 凭据仅存本机或临时云端） |
| `ffmpeg` / `ffprobe` | 本地 EQ 音频调音、流完整性核验及 Colab 云端混压压制字幕 | 本机可选安装；Colab 通过 `apt-get` 安装 | 仅对当次任务 MP4 文件读写或只读检测 |
| `python3` | 执行本地及远端控制/推理脚本 | 纯标准库本机脚本兼容 Python 3.9+；模式 A 批处理 `.venv-gflow/bin/python` 需 Python 3.11+；Colab 远端推理环境需 Python 3.11+ | 仅限于当前任务工作目录内执行 |
| `apt-get` / `git` / `aria2c` / `curl` / `nvidia-smi` | 仅在用户本次创建的临时 Colab GPU 实例内按固定提交与 clean 校验部署开源 ComfyUI（`GPL-3.0`：`82994d9cb928d3d88cbf1c0e02d87a715aca6398` / `9a9fdb10ed144ce760d9682cb247526ea23cc525`）、VideoHelperSuite（`GPL-3.0`：`775ae691ecbab6a6d09a2c186f95d130cf8a10d3`）、ComfyUI-GGUF（`Apache-2.0`：`6ea2651e7df66d7585f6ffee804b20e92fb38b8a`）、ComfyUI-MiniMax-H3-Turbo（`Apache-2.0`：`55fee864dd7b2976b1c4ce3c3d5f7968f181409f`），经 `--index-url https://pypi.org/simple` 与固定版本约束安装 Python 依赖，拉取 Hugging Face 固定版本权重并核验字节数与 SHA-256（`Comfy-Org/MiniMax-H3` `4b53a35191437de05370da548e59aeabe2a5a09a` 与 `Abiray/MiniMax-H3-Pruned-GGUF` `76061e7fe4866dbc68903bfdf852430f0f1b2487` 均受 **`MiniMax-H3 Community License Agreement`** 约束；`larryvrh/MiniMax-H3-Turbo-Lora` `43a74557ac3f6539db8e0f2a959d03feb7a81480` 为 `Apache-2.0`），请求容器回环 `127.0.0.1:8188` 及只读显存监控 | Colab 基础镜像自带或容器内从 Ubuntu/PyPI 官方源按锁安装 | 仅作用于用户本人当次临时 Colab 容器内部；上述第三方代码与模型各自适用原协议，不适用本包 MIT 协议 |

### 视觉资产来源与版权声明（R3）

包内 `assets/` 下全部 7 项素材（`01-hero-banner.jpg`、`02-case-astronaut-cat.jpg`、`03-workflow-and-cost.jpg`、`04-case-midnight-cafe.jpg`、`05-case-rainy-craftshop-h3.jpg`、`colabflow-promo-preview.gif`、`rainy-craftshop-h3-preview.gif`）均由本 Skill 作者使用本人账户实跑 Google Flow（Nano Banana 2.1 / Veo 3.1 Lite）与 MiniMax-H3 产出的原始成片截帧及自制排版对照图，未搬运第三方图库、他人文章或带水印素材；图版排版归本包 `MIT` 协议，所含 AI 生成视频/图像帧的商用边界同步遵循 Google 与 MiniMax-H3 各自上游许可。

## 数据用途、保存方式与发送去向（P3 说明）

- **上传范围**：上传至 Colab 临时实例 `/content` 的文件严格限定为当次任务的音视频素材、首尾帧参考图、任务配置 JSON、推理脚本与（可选）专用 `[h3drive]` `.rclone.conf`，绝不读取或上传无关本机目录、浏览器历史、SSH 密钥或其他应用凭证。
- **保存方式与保留/删除边界**：本地成片、截帧与 `batch_video_report.json` / `h3_batch_report.json` 均经安全随机临时文件校验后写入用户指定 `--project-root` 内（脚本强制校验路径不逃逸且拒绝符号链接）；模式 B 的模型权重（`models/`）与无 Pickle 条件张量缓存（`conditioning/*.safetensors`）可选择保存在用户本人 Google Drive `MiniMax-H3-Cache/` 中。**默认不向 Google Drive 上传最终成片**；仅当任务清单显式传入 `"cache_video_to_drive": true` 且启用云盘后端时，才额外备份至 `MiniMax-H3-Cache/videos/`，用户可随时在个人云盘自行查看保留期限或删除对应文件。
- **发送去向**：仅在用户本人 Google 账号名下的 **Google Flow**、**Gemini Developer API**（`generativelanguage.googleapis.com`）、**Google Colab** 与 **Google Drive** 内流转；任务拉回本地后在 `finally` 无条件按唯一会话名停机并用 `colab sessions` 执行 fail-closed 销毁核验，绝无第三方中转服务或隐蔽回传。

## 已知局限

- **配额与卡型不确定性**：是否拥有每月 200 Colab CU 取决于 Google AI Pro 当时地区、年龄、平台及家庭组资格；Colab 每次能否分到 **A100 / L4** 也取决于实时云端可用性与配额，不保证固定价格或必得高配卡。T4 凭三阶段进程隔离可压住 ~8.7 GiB 宿主机内存跑通，但单镜采样仍约 40 分钟（A100 15 秒 20 步无蒸馏满血档实测总耗时约 `2140s`）。
- **人工审核不可省略**：无论 Flow 还是 H3，都不保证单次盲出 100% 零穿帮或绝对口型完美；务必先审全首帧定妆，并在成片交付前亲眼/亲耳核验重点秒数。
- **macOS 弹窗提示**：`gflow` 需使用有头 Chrome，阶段初始化或内部超 120s 轮询时仍可能切回前台一次。

## 目录结构

```text
dunseek-colabflow-skill/
├── SKILL.md                      # 完整双模式工作流指令、门禁、K5/K6/K7/P3/R3 声明与审片标准
├── README.md                     # 图文说明、双模式对比、固定版本安装、实测基准、许可清单与边界
├── manifest.json                 # SkillHub v0.2.0 元数据、示例提问、更新日志与 runEvents 声明
├── LICENSE                       # MIT 协议（仅覆盖本 Skill 自有脚本与文档，不含第三方模型/仓库）
├── agents/openai.yaml            # Codex / Antigravity 元数据
├── assets/                       # 作者实测自产宣传配图（JPG < 500KB、GIF < 2MB）
│   ├── 01-hero-banner.jpg
│   ├── 02-case-astronaut-cat.jpg
│   ├── 03-workflow-and-cost.jpg
│   ├── 04-case-midnight-cafe.jpg
│   ├── 05-case-rainy-craftshop-h3.jpg
│   ├── colabflow-promo-preview.gif
│   └── rainy-craftshop-h3-preview.gif
└── scripts/
    ├── preflight_check.py        # 本地环境预检脚本（flow / h3 / hybrid）
    ├── validate_skill.py         # 离线结构、清单、防 Pickle/保留会话回归与隐私脱敏校验脚本
    ├── gflow_video_batch.py      # 基于 FlowApiClient 的单会话 Flow 视频批处理脚本
    ├── colab_h3_runner.py        # MiniMax-H3 本机统一调度入口（无条件 fail-closed 停机 + 边界检查）
    ├── h3_remote_ctl.py          # Colab 远端独立会话拉起与 SHA-256 分块传输控制器
    ├── h3_remote_setup.py        # Colab L4/G4/A100 固定提交与 SHA-256 校验初始化脚本
    ├── h3_remote_infer.py        # Colab L4/G4/A100 音画同生推理（8 步 Turbo / 20 步原生无蒸馏）
    └── h3_remote_t4.py           # Colab T4 三阶段进程隔离与无 Pickle .safetensors 推理流水线
```

## 本地离线校验

```bash
python3 scripts/validate_skill.py
```
