# Dunseek ColabFlow · 有 Google Pro 就有视频工作室

![Dunseek ColabFlow 首屏总览](assets/01-hero-banner.jpg)

**给谁用、解决什么痛点**：只要开通了 Google AI Pro 及以上订阅（并配备本人 Gemini Developer API Key 供自然配音调用），装上这个 Skill，你的 AI 助手（Claude Code / Codex / Cursor / Antigravity）就能把 **Google Flow**、**Gemini TTS** 与 **Google Colab** 串成一条全自动视频工作室流水线——**不用额外买剪辑软件、不用懂分镜与参数、音画混压与字幕渲染全在云端完成**，说一句话就能做出主角连贯、自然配音、Whisper 自动对齐中文字幕的配音短片。

> 特别适合想零门槛做出第一条片子的新手入门；熟手也可以直接复用它的云端音画混压与按唯一会话名用完即焚架构。

## 实拍流程与成片动态预览

![Dunseek ColabFlow 实拍流程与成片动态预览](assets/colabflow-promo-preview.gif)

## 适合谁 / 不适合谁

- **适合**：已有 Google AI Pro（及以上）订阅，想用订阅自带的 Flow 积分与 Colab 算力做出角色前后一致、带自然中文配音和中文字幕的短视频创作者、自媒体作者与 AI 新手。
- **不适合**：没有 Google AI Pro 及以上订阅、尚未开通 Flow/Colab、无法申请 Gemini Developer API Key，或只想做长篇多轨精剪（Premiere / DaVinci 级精细调色、逐帧关键帧特效）的专业剪辑师。
- **边界声明**：本 Skill 只编排本地已安装的官方/开源 CLI 并仅在用户本人授权账号内流转当次任务所需素材，不代购额度、不包含任何绕过鉴权或自动狂刷代码。

## 真实实测案例：一句话出片，主角零崩坏

### 案例 1：《橘猫宇航员出征》15.26 秒跨场景短片（实耗 20 Flow 积分）

![案例 1：橘猫宇航员出征全链路](assets/02-case-astronaut-cat.jpg)

只发一句「再做一个橘猫做宇航员出征，在太空看地球的 15s 短片」：
1. **主角定妆（0 Flow 积分）**：先调用 Nano Banana 2.1 生成 1 张 `1376×768` 定妆图，锁死胖橘圆脸、白色宇航服与胸口蓝色猫爪徽章；
2. **双镜跨场景（共 20 Flow 积分）**：镜头 1 走 `i2v`（图生视频）穿雾出征，镜头 2 走 `r2v`（参考图生视频）切入太空空间站穹顶舷窗俯瞰地球，角色外观与徽章纹丝未变；
3. **自然配音与云端压制（0 Flow 积分，需 `GFLOW_CLI_GEMINI_TTS_API_KEY`）**：用 Gemini TTS（`Puck` 音色，调 `generativelanguage.googleapis.com`）生成 `12.27s` 中文旁白，传到唯一命名的 Colab T4 会话（`colab new -s <唯一会话名> --gpu T4`）跑 `-16 LUFS` 混音 + `18%` 原生环境底噪 + Whisper（`15.79s`）自动对齐字幕，云端压出 `1280×720` MP4（原文端到端观察耗时约 `2 分 14 秒`，其中云端压制 `64.39s`、会话生命周期 `85.04s`），交付后立即执行 `colab stop -s <唯一会话名>` 停表并经 `colab sessions` 与 `colab usage` 核验释放。

### 案例 2：《深夜雨天橘猫咖啡馆》22.59 秒三镜叙事短片（实耗 30 Flow 积分）

![案例 2：深夜雨天橘猫咖啡馆三镜连贯](assets/04-case-midnight-cafe.jpg)

从手冲特写、正脸暖心递咖啡切到雨窗外远景，同一只戴圆框眼镜、穿绿围裙的橘猫跨越三个机位依旧形象统一，结尾完整保留雨夜环境底噪与双行白色电影字幕。

## 5 步全自动流水线与实测账单

![5步全自动流水线与实测账单](assets/03-workflow-and-cost.jpg)

> **新版流程顺序已升级为「音频先行（Audio-First）」**：**① 一句话想法与旁白去 AI 味定稿** → **② 单会话定妆与全首帧出图（参考图 `ref` + 固定外貌文字锚点双保险，全首帧过审确认门禁）** → **③ 先跑 0 Flow 积分的 Gemini TTS 合成中文旁白并测算分句时长与气口，反推每镜精确 `duration`** → **④ 按实测时长单会话生成角色一致多镜视频，并逐 2 秒量化选段去穿帮** → **⑤ Colab 云端混压字幕、挑剔审片官 10 分制终审与按唯一会话名停表即焚**。（注：上方示意配图展示的是早期先拍视频再配音的基线实测顺序，当前 `SKILL.md` 已升级为音频先行与双阶审片闭环。）

以下为连续制作上述两条短片时的真实终端实测记录（统计含中途重制与烟雾验证；月度赠送权益受 Google 地区、年龄、家庭组及账号条款限制，具体以本人官方实时页面为准）：

| 实测项目 | 画面与配音方案 | 实耗 Flow 积分 | 实耗 Colab 算力 |
|---|---|---|---|
| 短片 1：深夜雨天橘猫咖啡馆（`22.59 秒 · 3 镜`） | Nano Banana 定妆 + 3 段 `veo_3_1_lite` + Gemini TTS + Colab 压制 | **30 积分**（`1,050 → 1,020`） | **约 0.10 单元** |
| 短片 2：橘猫宇航员出征望地球（`15.26 秒 · 2 镜`） | Nano Banana 定妆 + 2 段 `veo_3_1_lite` + Gemini TTS + Colab 压制 | **20 积分**（`1,020 → 1,000`） | 几乎 0 波动（前后显示 `448.70`） |
| **两片连跑合计（含 3 轮云端压制）** | **2 张定妆图 + 5 段视频 + 2 条自然配音 + 3 轮压制** | **共 50 Flow 积分**（不含独立 TTS API） | **共 0.17 计算单元**（`448.87 → 448.70`） |

> 按上述单价推算，两条完整成片仅花掉月度参考 1,000 Flow 积分的 **5%**（约够做 33–50 条同款短片）和 200 Colab 计算单元的不足 **0.1%**，所有重耗时混压与字幕渲染均在云端完成。

## 3 步快速上手（不用自己敲复杂命令）

1. **安装 Skill 与依赖并完成本人授权**：按下方「接入与授权步骤」装好 `gflow-cli` 与 `google-colab-cli`，先关掉默认遥测再完成 Flow 授权、`GFLOW_CLI_GEMINI_TTS_API_KEY` 配置与 Colab 授权；
2. **直接说一句人话发指令**（不用写提示词模板或学分镜术语）：
   - `用 dunseek-colabflow 帮我做一个橘猫当宇航员出征、在太空看地球的 15 秒配音短片。`
   - `用 dunseek-colabflow 帮我做一个深夜雨天橘猫在咖啡馆端热拿铁的 22 秒短片。`
   - `用 dunseek-colabflow 帮我做一条 15 秒产品故事短片，做完把成片、各镜头截帧和真实消耗账单发我。`
3. **审首帧、音频先行再出片与收账单**：多镜短片会先交付去 AI 味后的旁白脚本与全套首帧预览图确认；确认后 AI 会先合成自然中文配音测算各句耗时，再按实测时长单会话批量生视频、做双阶量化审片，最终交付 720p MP4 成片、逐镜实拍截帧与真实积分/算力账单，并在交付前按唯一会话名销毁本次临时 Colab 会话。

## 实测避坑提醒（7 个关键细节）

1. **为每次任务分配唯一 Colab 会话名**：`google-colab-cli` 本机状态库按会话名保存（`sessions[state.name]`），并发任务若共用同一个会话名会相互覆盖映射导致停错实例；创建（`colab new -s <唯一会话名> --gpu T4`）、传文件、执行、拉取与停机（`colab stop -s <唯一会话名>`）必须全程使用同一个唯一会话名；
2. **Colab 长耗时命令要加 `--timeout 300`**：`colab exec` 默认 30 秒无输出会断连，装依赖、跑 Whisper 或视频压制时必须加宽超时；
3. **新版 Colab 运行 `faster-whisper` 需留意音轨预处理**：遇到 PyAV 或 CUDA 库兼容报错时，先转纯音频（如 WAV/PCM）并以稳妥配置完成识别对齐，避免中途卡死；
4. **首次必先执行 `gflow telemetry off`，且切勿死循环刷量**：默认按正常创作节奏先跑单镜核对单价（`veo_3_1_lite` 默认 10 积分/段）再继续，并留意 `GFLOW_CLI_GEMINI_TTS_API_KEY` 所属套餐的配额与计费说明；
5. **macOS 低打扰单会话批处理 + 桌面 2 引导**：`gflow` 依赖真实有头 Chrome 处理页面交互与 reCAPTCHA，逐镜调用 CLI 会反复弹窗抢焦点。建议**阶段一**多张首帧图统一改用 `gflow run --config batch.json`（支持 `"ref": "batch:N"` 串行引用），**阶段二**多镜视频先用 `python3 scripts/gflow_video_batch.py --config videos.json --dry-run` 离线校验、再在同一会话内完成建项目、查余额与整批生成（脚本强制限制清单与输出路径在项目根目录内、仅允许 `.png/.jpg/.jpeg/.webp` 图片输入，且未传 `--resume` 或 `--overwrite` 时拒绝覆盖已有成片）；唯一 Chrome 窗口弹出后可拖到 macOS 独立「桌面 2」后台续跑（不改系统代理、不绕过人机验证，但首次冷启及偶发内部 `bring_to_front` 时仍可能切回前台一次）。
6. **音频先行 + 全首帧过审再烧视频（省分防废镜）**：动用最贵的视频积分前，先完成旁白去 AI 味定稿（事实零篡改、删排比与套话、附 3 行删改自检）并用「参考图 `ref` + 固定文字外貌锚点」双保险出齐全部首帧预览图交用户确认；过审后先跑 0 Flow 积分的 Gemini TTS 测算每句时长与气口，反推每镜精确 `duration` 再进阶段二生视频，避免先盲拍再凑配音导致浪费积分；
7. **双阶量化审片与反幻觉复核**：原片先按每 2 秒打分剔除穿帮、僵住、模糊或杂音区间再入镜（看不清不许猜）；成片再用“挑剔审片官”按同类爆款 10 分制逐项核查画面、节奏与声音，且 AI 报出的每个问题秒数在返工前都须人工对照原片/成片核实，防止时间偏移或幻觉误改。

---

## 外部依赖与安装来源

本 Skill 包含流程说明、宣传配图、纯本地离线校验脚本（`scripts/validate_skill.py`）以及本地单会话批处理包装脚本（`scripts/gflow_video_batch.py`，仅调用本机 `gflow-cli` 公开 Python API `FlowApiClient`，不自带独立网络客户端或任何绕过逻辑），执行短片制作时依赖以下开源命令行工具及用户本人账号下的对应服务权限：

1. **`gflow-cli`**（提供 `gflow` 命令）
   - 来源：PyPI 页面 `https://pypi.org/project/gflow-cli/`，开源仓库 `https://github.com/ffroliva/gflow-cli`（MIT 协议，第三方开源项目）
   - 用途：驱动 Google Flow 生成主角定妆图（Nano Banana 2.1）与多镜视频（Veo 3.1 Lite），并经 Gemini Developer API 合成中文旁白（Gemini TTS）
2. **`google-colab-cli`**（提供 `colab` 命令）
   - 来源：PyPI 页面 `https://pypi.org/project/google-colab-cli/`，官方开源仓库 `https://github.com/googlecolab/google-colab-cli`
   - 用途：在用户本人名下的临时 Colab GPU 实例上完成混音、`faster-whisper` 字幕对齐与 720p MP4 压制
3. **本机 `ffprobe`**（来自 FFmpeg，可选但推荐）：仅用于在本地核验成片分辨率、时长与音轨完整性

## 接入与授权步骤

1. **安装两个 CLI**（推荐用 `uv`，也可使用 `pipx` 或 `pip`）：
   ```bash
   uv tool install gflow-cli
   uv tool install google-colab-cli
   ```
2. **先关闭默认遥测，再完成 `gflow` 授权与额度查看**：
   ```bash
   gflow telemetry off   # 必须先执行：关闭 gflow-cli 默认开启的周度统计遥测
   gflow auth            # 按提示在浏览器登录本人 Google 账号（需含 Google AI Pro 及以上订阅）
   gflow credits user    # 只读查看当前用户 Flow 积分余额，确认授权生效
   ```
3. **配置 Gemini TTS API Key**（用于自然中文配音）：
   ```bash
   export GFLOW_CLI_GEMINI_TTS_API_KEY="<你的 Gemini API Key>"
   ```
   - `gflow-cli` 的 Gemini TTS 不会扣除 Flow 积分，但底层强制校验该环境变量并调用 Gemini Developer API；密钥请在本人 Google AI Studio 后台创建并写入个人环境变量，切勿写进仓库或公开对话。
4. **完成 `colab` 授权**：
   ```bash
   colab usage           # 首次运行按提示通过 OAuth 2.0 浏览器流程授权本人 Google 账号
   ```
   - `google-colab-cli` 默认请求的 OAuth 权限范围包括 `userinfo.email`、`cloud-platform`、`drive.file`（含 `openid` / `userinfo.profile` / `colaboratory`）；OAuth Token 默认写入**本机系统 keyring**（`~/.config/colab-cli/token.json` 仅为旧版迁移路径），不会写入本 Skill 目录或任何代码仓库。

## 所需权限说明

- **本机命令行执行权限**：仅用于运行 `gflow`、`colab` 与可选 `ffprobe` 完成本次短片的生成、文件收发、按唯一会话名销毁和成片核验；不扫描或读取无关本地目录与其他工具凭证。
- **Google Flow 会话权限**（经由 `gflow auth`）：仅在用户本人账号下调用图像/视频生成接口及执行 `gflow credits user` 查询积分余额；生成前先用单条镜头确认单价，避免无预算约束的批量消耗。
- **Gemini Developer API Key 权限**（经由 `GFLOW_CLI_GEMINI_TTS_API_KEY`）：仅在合成中文旁白时调用 `generativelanguage.googleapis.com`（不传视频或无关本地文件）；实际速率、配额与计费遵循本人密钥所属套餐条款。
- **Google Colab 运行时权限**（经由 `google-colab-cli` OAuth 2.0，含 `userinfo.email` / `cloud-platform` / `drive.file` 等范围）：仅用于创建本人名下唯一的临时 GPU 会话（`colab new -s <唯一会话名> --gpu T4`）、上传本次任务音视频与脚本、安装字体与 `faster-whisper`、拉回成片与截帧，并在完成后立即执行 `colab stop -s <唯一会话名>` 销毁该会话。

## 数据处理边界与安全说明

- **仅上传本次任务素材**：上传至 Colab 远程临时工作目录的仅限本次短片所需的镜头视频、合成旁白音频与混音/字幕脚本，绝不上传无关本机文件、环境变量或账号凭证。
- **仅在用户本人授权的 Google 服务内流转**：提示词、角色定妆图与视频在本人 **Google Flow** 账号处理；旁白文本发往本人 Key 绑定的 **Gemini Developer API**（`generativelanguage.googleapis.com`）；混音压制在本人 **Google Colab** 临时会话运行。本 Skill 不含任何自建中转服务器或额外数据上报。
- **主动关闭遥测与按唯一会话名精确销毁**：首次运行前强制执行 `gflow telemetry off` 关闭 `gflow-cli` 周度遥测；成片与截帧拉回本地后立即执行 **`colab stop -s <唯一会话名>`** 销毁本次任务会话（远程临时目录随之清除），并通过 `colab sessions` 确认该会话已消失、再用 `colab usage` 复核算力余额。
- **敏感素材提醒**：请勿在提示词、旁白或参考素材中放入个人敏感隐私、未授权他人肖像或机密商业信息。

## 目录结构

```text
dunseek-colabflow-skill/
├── SKILL.md                    # 完整执行流程、交付要求与验收清单
├── README.md                   # 图文宣传册、安装来源、接入步骤、权限与数据边界说明
├── assets/                     # 宣传册配图（JPG 均 < 500KB、GIF < 2MB，且均已脱敏）
│   ├── 01-hero-banner.jpg
│   ├── 02-case-astronaut-cat.jpg
│   ├── 03-workflow-and-cost.jpg
│   ├── 04-case-midnight-cafe.jpg
│   └── colabflow-promo-preview.gif
├── LICENSE                     # MIT 协议
├── agents/openai.yaml          # Codex / Antigravity 元数据
└── scripts/
    ├── validate_skill.py       # 离线结构与隐私脱敏校验脚本
    └── gflow_video_batch.py    # 基于 FlowApiClient 的单会话视频批处理脚本
```

## 本地校验与同步

- **日常只读校验**（推荐，安全不改动外部目录）：
  ```bash
  python3 scripts/validate_skill.py
  ```
- **可选：覆盖同步到本地 `.agents/skills/dunseek-colabflow` 镜像**：
  ```bash
  python3 scripts/validate_skill.py --sync-workspace
  ```
  *(注意：`--sync-workspace` 会先在临时目录暂存并校验后再原子替换 `.agents/skills/dunseek-colabflow`，失败时自动回滚；若镜像目录中有尚未回写的本地修改，运行前仍建议先备份。)*
