---
name: dunseek-colabflow
description: 使用 gflow（Google Flow CLI）与 google-colab-cli 全链路制作角色一致、自然人声配音、带毫秒级对齐中文字幕的短片。当用户要求利用 Google AI Pro 的 Flow 与 Colab 额度、不借助本地剪辑软件生成配音短片时使用。
---

# Dunseek ColabFlow · 有 Google Pro 就有视频工作室

## 执行流程

### 1. 环境准备与遥测关闭
- 确认本地已安装 `gflow-cli`（PyPI：`gflow-cli`，开源仓 `https://github.com/ffroliva/gflow-cli`）与 `google-colab-cli`（PyPI：`google-colab-cli`，开源仓 `https://github.com/googlecolab/google-colab-cli`），并已按 `README.md` 完成本人 Google 账号授权（`gflow auth` 与 `colab usage` 触发的 OAuth 2.0 授权）。
- 首次使用 `gflow` 前立即执行 `gflow telemetry off`，因为默认会开启周度统计遥测。
- **权限与数据边界**：仅在用户本人 Google 账号的 Flow 与临时 Colab GPU 会话内处理本次短片素材；上传至 Colab 远程工作目录的仅限本次任务生成的视频、配音音频及混音/字幕脚本，禁止上传无关本机文件、环境变量或账号凭证；拉回成片后立即销毁 Colab 会话。
- 不要在首次批量生成时依赖 `--max-credits` 参数拦截预算，因为 `flow.google.com` 获取不到预报价时会保守拒发；应先生成 1 条镜头核对单价（如 `veo_3_1_lite` 为 10 积分/条）后再继续。

### 2. 生成主角定妆图
- 使用 `gflow` 调用 **Nano Banana 2.1**（0 Flow 积分）生成 1 张高清横屏主角定妆图，明确固定角色外观、服饰细节与整体画风。

### 3. 生成角色一致的多镜视频
- **镜头 1**：使用 `i2v`（图生视频）+ `veo_3_1_lite`，直接以主角定妆图作为起始画面生成动态镜头。
- **镜头 2 及后续镜头**：使用 `r2v`（参考图生视频）+ `veo_3_1_lite`，统一挂载主角定妆图作为参考，以在切换场景与景别时保持同一角色外观和画风一致。

### 4. 生成自然人声配音
- 使用 `gflow` 内置的 **Gemini TTS**（默认优先选用 `Puck` 音色，0 Flow 积分）整段合成中文旁白，保持原速（`1.000x`）与自然呼吸停顿。
- 禁止使用 `edge-tts` 作为配音方案，因为其合成人声机械感强、缺乏自然情绪停顿。

### 5. 在 Colab 上混音、对齐字幕与压制
- 启动 Colab GPU 会话（如 T4），将各镜头视频与 Gemini TTS 音频上传至远程工作目录。
- 执行安装字体包、运行 Whisper 或视频压制等长耗时命令时，必须为 `colab exec` 加上 `--timeout 300`，因为默认 30 秒无输出会触发超时断开。
- **音频混音**：对人声做静音修剪与 `-16 LUFS` 响度标准化，同时保留约 `18%` 的视频原生环境音作为底噪，避免画面干涩。
- **毫秒级字幕对齐**：使用 `faster-whisper` 对合成人声进行逐字识别，提取每句台词的精确起止时间并生成 `.ass` 字幕文件。
- **成片压制**：安装 `Noto Sans SC`（或 `Noto Sans CJK SC`）字体，将多镜视频、混音音轨与 `.ass` 字幕压制为 1280×720 的最终 MP4，并抽取各镜头带字幕截帧，全部拉回本地。

### 6. 销毁 Colab 会话
- 成片与截帧拉回本地后，立即执行 `colab stop` 销毁本次任务创建的远程会话。
- 执行 `colab sessions` 与 `colab usage` 确认本次任务的远程会话已彻底停止、无残留计费实例（若账号下无其他并发任务，则 `Active assignments: 0`）。

## 交付要求与验收标准

### 交付内容
- **成片与截帧**：直接提供最终 MP4 成片及每个镜头的带字幕实拍截帧，方便用户快速预览。
- **真实消耗账单**：如实汇报 Flow 积分明细（定妆图 0 积分 + 各镜头消耗及余额变化）与 Colab 耗时及计算单元变化。
- **透明核查说明**：简明解释关键术语（如 `i2v`/`r2v`、LUFS、Whisper 对齐），并如实注明未核查范围（例如已校验音画时长、字幕轴与截帧，但主观听感需用户亲自试听确认）。

### 验收清单
- 用 `ffprobe` 校验成片分辨率、总时长与音轨完整性。
- 核对 `faster-whisper` 生成的 `.ass` 字幕文本与时间戳，确认台词一字不差、无抢拍或滞后。
- 逐张查看各镜头成片截帧，确认主角形象连贯、中文字幕渲染正常无乱码或遮挡。
- 确认本次任务创建的 Colab 会话已通过 `colab stop` 彻底停止（`colab sessions` / `colab usage` 核验无本任务残留计费会话）。
