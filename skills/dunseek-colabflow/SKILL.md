---
name: dunseek-colabflow
description: 使用 gflow（Google Flow CLI，配合 GFLOW_CLI_GEMINI_TTS_API_KEY）与 google-colab-cli 全链路制作角色一致、Gemini TTS 自然配音、Whisper 自动对齐中文字幕的短片。当用户要求利用 Google AI Pro 的 Flow 与 Colab 额度、不借助本地剪辑软件生成配音短片时使用。
---

# Dunseek ColabFlow · 有 Google Pro 就有视频工作室

## 执行流程

### 1. 环境准备、遥测关闭与授权顺序
- 确认本地已安装 `gflow-cli`（PyPI：`https://pypi.org/project/gflow-cli/`，开源仓 `https://github.com/ffroliva/gflow-cli`）与 `google-colab-cli`（PyPI：`https://pypi.org/project/google-colab-cli/`，开源仓 `https://github.com/googlecolab/google-colab-cli`）。
- **必须按此顺序完成配置**：
  1. 首次使用 `gflow` 前立即执行 `gflow telemetry off`，因为默认会开启周度统计遥测；
  2. 执行 `gflow auth` 完成本人 Google 账号授权，并用 `gflow credits user` 查看当前 Flow 积分余额；
  3. 配置环境变量 `GFLOW_CLI_GEMINI_TTS_API_KEY`（来自本人 Google AI Studio / Gemini Developer API Key），供内置 Gemini TTS 合成旁白使用；
  4. 执行 `colab usage` 触发 Google Colab OAuth 2.0 授权（默认请求含 `userinfo.email`、`cloud-platform`、`drive.file` 在内的权限，凭证默认写入系统 keyring）。
- **权限与数据边界**：仅在用户本人 Google 账号名下的三项服务内流转本次任务数据——**Google Flow**（提示词与定妆图/视频镜头）、**Gemini Developer API**（`generativelanguage.googleapis.com`，仅发送当次旁白文本）与 **Google Colab**（仅上传当次短片的镜头视频、配音音频及混压/字幕脚本）。禁止上传无关本机文件、环境变量或账号凭证；拉回成片后按本次任务的唯一会话名立即销毁 Colab 会话。
- **单会话低打扰与桌面 2 引导（macOS）**：`gflow` 需通过真实有头 Chrome 驱动 Flow 页面与 reCAPTCHA。为避免逐镜启动浏览器反复弹窗抢前台，**阶段一批量出图**优先用 `gflow run --config batch.json` 单会话跑完，**阶段二多镜视频**改用随附脚本 `python3 scripts/gflow_video_batch.py --config videos.json` 在同一 `FlowApiClient` 会话内完成建项目、查余额与整批生成。每个阶段唯一窗口启动后，用户可将其拖到 macOS 独立桌面（Mission Control **桌面 2**，与日常 Chrome 进程隔离）后台续跑；全程严禁改动系统代理、严禁绕过人机验证或安全校验（注：每阶段首次冷启，以及本地上传回读或轮询超 120 秒触发内部 `bring_to_front` 时仍可能偶发切前台一次）。
- 不要在首次批量生成时依赖 `--max-credits` 参数拦截预算，因为 `flow.google.com` 获取不到预报价时会保守拒发；应先用单条镜头试跑核对单价（如 `veo_3_1_lite` 为 10 积分/条）后再继续。

### 2. 阶段一：旁白去 AI 味、单会话定妆与全首帧过审门禁
- **旁白去 AI 味定稿（5 项约束 + 末 3 行自检）**：写完中文旁白初稿后、送配音前，必须按以下规则改写定稿：
  1. 事实、数字、顺序一个都不许改，不许凭空增加未发生的经历和感受；
  2. 像真人在跟朋友复盘试出来的东西：先说看到了什么，再说判断，允许短句，允许一句话单独成段；
  3. 删掉对仗排比、“不是……而是……”、空泛总结句、每段结尾强行升华，以及“值得一提的是”“总的来说”这类连接词；
  4. 小标题或段首改成一句人话，让人一看就知道这段的结论；
  5. 定稿末尾固定附 **3 行自检**：`删掉了哪类句子` / `保留了什么` / `哪一处拿不准需要用户确认`。
- **单会话生成定妆图与批量首帧（0 Flow 积分）**：
  - 调用 **Nano Banana 2.1**（0 Flow 积分）生成高清横屏主角定妆图，明确固定角色外观、服饰细节与整体画风。
  - 若需连续生成定妆图与多张分镜首帧图，优先编写 `batch.json` 并执行 `gflow run --config batch.json --output-dir <输出目录>`（支持 `"ref": "batch:N"` 串行引用同批前序图像、或 `"ref": "./local.jpg"` 单次上传复用，并支持 `--project <project_id>` 与 `--resume` 断点续跑），在**同一次浏览器会话**内串行完成整批出图，避免每张图冷启一次 Chrome。
  - 注意：`gflow run` 每行仅支持至多 1 个 `"ref"`（不支持同框多图混搭或 `@Character` 提及）；需要多张参考图时再单条调用 `gflow image i2i`。
- **「参考图 + 固定文字外貌锚点」双保险模板**：
  - 在保持 `batch.json` 中 `ref` 图像引用的前提下，为每个主角编写一段精简、全片一致的固定文字锚点，原样拼接进所有主角出场首帧与视频提示词中（示例模板：`[Character Anchor: <物种/年龄性别与体型>, <脸型/发型/眼镜或标志特征>, <服饰材质与主色及标志配饰>, <统一光影色调>]`）。
  - **严格约束**：固定文字锚点仅用于与 `ref` 参考图叠加形成“图+文双保险”，**绝不可替代 `ref` 参考图**。
- **全首帧过审硬门禁（先审图再烧视频）**：多镜短片进入后续配音定长与视频生成前，必须先逐张自检定妆照与全部分镜首帧预览图，连同完整分镜脚本表与去 AI 味后的旁白一并交付用户确认；**未经用户确认首帧预览前，严禁启动阶段二烧视频积分**。

### 3. 阶段二前置（音频先行）：先出自然人声配音，反推每镜精确时长
- **音频先行（Audio-First）**：全首帧过审确认后、**启动阶段二视频批处理之前**，先用 `gflow` 内置的 **Gemini TTS**（默认优先选用 `Puck` 音色）整段合成中文旁白，保持原速（`1.000x`）与自然呼吸停顿。
- **按实测语速与气口反推每镜时长**：配音生成后立即测算音频总时长、每句耗时与自然气口停顿（例如通过音频波形/静音谷检测或预对齐），据此反推每个镜头的精确 `duration`（如 Veo 4/6/8 秒、`omni-1.2-flash` 3–15 秒）与分镜切分数量，再填入阶段二 `videos.json`，彻底避免“先盲拍视频再硬凑配音”造成的超长废镜或节奏拖沓。若需修改旁白台词，应先重跑 TTS 再定镜长。
- **计费与鉴权边界**：Gemini TTS **不消耗 Flow 积分（0 Flow 积分）**，但底层向 `generativelanguage.googleapis.com` 发请求并强制校验 `GFLOW_CLI_GEMINI_TTS_API_KEY`；其可用配额与是否产生 API 费用遵循用户本人 Gemini API Key 对应的免费/计费套餐条款。
- 禁止使用 `edge-tts` 作为配音方案，因为其合成人声机械感强、缺乏自然情绪停顿。

### 4. 阶段二：按实测时长单会话生成角色一致的多镜视频与原片选段
- 新建项目与多镜生成（例如 **镜头 1** `i2v` 首帧图生视频，**镜头 2 及后续镜头** `r2v` 参考图生视频或分段 `i2v`，按需选用 `veo_3_1_lite` / `veo-fast` 等）不再在 shell 循环逐条调用 `gflow project create`、`gflow credits user` 与 `gflow video i2v|r2v`，而是按第 3 步音频先行反推的每镜 `duration` 与镜数编写 `videos.json`（每条主角镜头保留固定文字外貌锚点），并使用本技能自带脚本：
  1. 先离线预检：`python3 scripts/gflow_video_batch.py --config videos.json --dry-run`（严格校验清单与输出路径不出项目根目录、输入仅限 `.png/.jpg/.jpeg/.webp` 图片后缀、未传 `--resume` 或 `--overwrite` 时拒绝静默覆盖已有成片，并预检 `gflow-cli` 请求参数，不启动浏览器、不扣积分）；
  2. 再单会话执行：`python3 scripts/gflow_video_batch.py --config videos.json`（自动调用 `gflow-cli` 虚拟环境 Python 中的公开 API `FlowApiClient`，在**同一个浏览器会话**内完成「批前查余额 → 建项目或复用 `project` → 串行生成全部镜头并落盘 → 批后查余额」，并输出 `batch_video_report.json` 账单状态，省去中间多余 `gflow credits user` 弹窗；支持 `--resume` 断点续跑或 `--overwrite` 显式覆盖，也可通过 `--project-root` 显式放宽根目录边界）。
- 首次测试新模型时，先在 `videos.json` 放 1 条镜头核对单价后再扩为整批，仍不依赖 `--max-credits`。
- **一阶量化审片（原片逐 2 秒选段）**：全部原片生成后、送入 Colab 压制前，必须逐条检查每段原始视频——按**每 2 秒给画面打 1–10 分**，明确标注扣分原因（穿帮、僵住、模糊、杂音），只挑分数最高的干净片段标定每镜入出点与成片落位；强制要求**「没看清、拿不准的地方直接明说，不许猜」**，剪辑前必须人工对照原片核验实际入出点，防止 AI 报时偏移。

### 5. 在 Colab 上混音、对齐字幕与压制
- **必须为每次任务生成唯一会话名**（例如 `colabflow-<任务短名>-<日期时间或随机后缀>`，下称 `<唯一会话名>`）：因为 `google-colab-cli` 本机状态库以会话名作为主键（`sessions[state.name]`），并发任务若共用同名会话会互相覆盖映射并导致停错实例。
- 启动带 GPU 的命名会话：`colab new -s <唯一会话名> --gpu T4`（不传 `--gpu` 时 CLI 默认创建 CPU 会话），后续所有上传、执行、拉取与停机命令都必须显式传入同一个 `-s <唯一会话名>`。
- 执行安装字体包、运行 Whisper 或视频压制等长耗时命令时，必须为 `colab exec` 加上 `--timeout 300`，因为默认 30 秒无输出会触发超时断开。
- **音频混音**：对第 3 步生成的中文旁白做静音修剪与 `-16 LUFS` 响度标准化，同时保留约 `18%` 的视频原生环境音作为底噪，避免画面干涩。
- **Whisper 字幕对齐**：使用 `faster-whisper` 对合成人声进行自动语音识别（若新版 Colab 出现 PyAV/CUDA 兼容问题，可先转纯 WAV/PCM 音频再识别），提取每句台词起止时间并生成 `.ass` 字幕文件。
- **成片压制**：安装 `Noto Sans SC`（或 `Noto Sans CJK SC`）字体，按第 4 步核验后的原片入出点将多镜视频、混音音轨与 `.ass` 字幕在云端压制为 1280×720 的最终 MP4，并抽取各镜头带字幕截帧，全部拉回本地。

### 6. 按唯一会话名销毁 Colab 会话
- 成片与截帧拉回本地后，立即按步骤 5 创建的唯一会话名执行 **`colab stop -s <唯一会话名>`**（多活跃会话环境下裸跑 `colab stop` 会报错退出）。
- 执行 `colab sessions` 确认本任务创建的 `<唯一会话名>` 已消失，并用 `colab usage` 核对当前算力变化（仅当账号下无其他并发任务时，`Active assignments` 应为 `0`）。

## 交付要求与验收标准

### 交付内容
- **成片、截帧与审片结论**：直接提供最终 MP4 成片、每个镜头的带字幕实拍截帧，以及成片终审打分与问题清单摘要，方便用户快速预览与决策。
- **真实消耗账单**：如实汇报 Flow 积分明细（定妆图 0 积分 + 各镜头消耗及 `gflow credits user` / `batch_video_report.json` 前后余额变化）、Colab 计算单元消耗与时长（注：案例中原文端到端约 `2 分 14 秒`，云端压制执行 `64.39s`、Colab 会话生命周期 `85.04s`），以及 Gemini TTS 所使用的独立 API Key 渠道说明。
- **透明核查说明**：简明解释关键术语（如 `i2v`/`r2v`、LUFS、Whisper 对齐），并如实注明未核查范围（例如已校验音画时长、字幕与截帧，但主观听感需用户亲自试听确认）。

### 验收清单（含二阶「挑剔审片官」终审）
- 用 `ffprobe` 校验成片分辨率、总时长与音轨完整性。
- 核对 `.ass` 字幕文本与起止时间戳，确认台词完整无错字。
- 逐张查看各镜头成片截帧，确认主角形象连贯、中文字幕渲染正常无乱码或遮挡。
- **二阶量化审片（挑剔审片官 10 分制终审）**：从头到尾看完并听完最终成片，按市面上同类爆款水准给出 `10` 分制评分，**禁止因为“已经比上一版好”就虚高打分**；强制核查三维度：
  1. **画面**：模糊、切头、压字、错别字、穿帮、僵住；
  2. **节奏**：前 3 秒能否留住人，中段哪几秒拖沓；
  3. **声音**：人声和字幕是否错位，有无杂音、配乐或底噪是否盖过人声。
  - 输出格式：优点最多写 `3` 句，其余全部列问题并按「**必须改 / 建议改**」排序，每条写清大概第几秒、看到或听到了什么、怎么改。
  - **反幻觉复核铁律**：AI 审片报出的秒数会偏，且偶有说出片子里不存在画面的幻觉；执行任何返工修改前，**必须拖回对应秒数亲眼/亲耳复核**，确认问题真实存在再动手。
- 确认本次任务的唯一 Colab 会话已通过 `colab stop -s <唯一会话名>` 停止，并经 `colab sessions` 与 `colab usage` 核验无本任务残留。
