# Dunseek ColabFlow · 有 Google Pro 就有视频工作室

只要开通了 Google AI Pro 及以上订阅，装上这个 Skill，就等于直接拥有一个自己的视频工作室：不用额外花钱买剪辑软件，不用懂技术，也不用懂导演和分镜。任何人拿到都能直接用，把想法变成主角连贯、自然配音、字幕精准对齐的有趣短片。尤其适合新手入门，高手自有自己的玩法。

## 适用场景

- 已有 Google AI Pro 及以上订阅，想不额外花钱、不学剪辑软件就做出第一条配音短片的新手
- 希望在云端全自动完成主角定妆、多镜一致视频、自然中文旁白、混音（`-16 LUFS` + 原生环境底噪）与 `faster-whisper` 字幕压制，拉回成片与各镜头截帧后自动销毁算力会话

## 外部依赖与安装来源

本 Skill 本身仅包含流程说明与纯本地离线校验脚本（不自带联网代码），执行短片制作时依赖以下两个开源命令行工具及用户本人的 Google AI Pro（及以上）订阅：

1. **`gflow-cli`**（提供 `gflow` 命令）
   - 来源：PyPI 包 `gflow-cli`，开源仓库 `https://github.com/ffroliva/gflow-cli`（MIT 协议，第三方开源项目）
   - 用途：驱动 Google Flow 生成主角定妆图（Nano Banana 2.1）、多镜视频（Veo 3.1 Lite）与中文旁白（Gemini TTS）
2. **`google-colab-cli`**（提供 `colab` 命令）
   - 来源：PyPI 包 `google-colab-cli`，官方开源仓库 `https://github.com/googlecolab/google-colab-cli`
   - 用途：在用户本人名下的临时 Colab GPU 实例上完成混音、`faster-whisper` 字幕对齐与 720p MP4 压制
3. **本机 `ffprobe`**（来自 FFmpeg，可选但推荐）：仅用于在本地核验成片分辨率、时长与音轨完整性

## 接入与授权步骤

1. **安装两个 CLI**（推荐用 `uv`，也可使用 `pipx` 或 `pip`）：
   ```bash
   uv tool install gflow-cli
   uv tool install google-colab-cli
   ```
2. **先关闭默认遥测，再完成 `gflow` 授权**：
   ```bash
   gflow telemetry off  # 必须先执行：关闭 gflow-cli 默认开启的周度统计遥测
   gflow auth           # 按提示在浏览器登录本人 Google 账号（需含 Google AI Pro 及以上订阅）
   gflow credits        # 只读查看当前 Flow 积分余额，确认授权生效
   ```
3. **完成 `colab` 授权**：
   ```bash
   colab usage          # 首次运行按提示通过 OAuth 2.0 浏览器流程授权本人 Google 账号
   ```
   - 授权凭证仅保存在用户本机配置目录（默认 `~/.config/colab-cli/`），不会写入本 Skill 目录或任何代码仓库。

## 所需权限说明

- **本机命令行执行权限**：仅用于运行 `gflow`、`colab` 与 `ffprobe` 完成本次短片的生成、文件收发、会话销毁和成片核验；不扫描或读取无关本地目录与其他工具凭证。
- **Google Flow 会话权限**（经由 `gflow auth`）：仅在用户本人账号下调用图像/视频/TTS 生成接口及查询积分余额；生成前先用单条镜头确认单价，避免无预算约束的批量消耗。
- **Google Colab 运行时权限**（经由 `google-colab-cli` OAuth 2.0）：仅用于创建用户本人名下的临时 GPU 会话、上传本次任务的音视频素材、安装字体与 `faster-whisper`、拉回成片与截帧，并在完成后立即执行 `colab stop` 销毁会话。

## 数据处理边界与安全说明

- **仅上传本次任务素材**：上传至 Colab 远程工作目录的仅限本次短片所需的镜头视频、合成旁白音频与混音/字幕脚本，绝不上传无关本机文件、环境变量或账号凭证。
- **仅在用户本人 Google 账号服务内流转**：提示词、角色定妆图、视频与音频仅在用户本人授权的 Google Flow 与 Google Colab 服务中处理；本 Skill 不含任何自建中转服务器或额外数据上报。
- **主动关闭遥测与即时销毁算力**：首次运行前强制执行 `gflow telemetry off` 关闭 `gflow-cli` 周度遥测；成片与截帧拉回本地后立即执行 `colab stop` 释放临时云端实例（远程临时目录随之销毁），并通过 `colab usage` 核验 `Active assignments: 0`。
- **敏感素材提醒**：请勿在提示词、旁白或参考素材中放入个人敏感隐私、未授权他人肖像或机密商业信息。

## 目录结构

```text
dunseek-colabflow-skill/
├── SKILL.md                  # 完整执行流程、交付要求与验收清单
├── README.md                 # 安装来源、接入步骤、权限与数据边界说明
├── LICENSE                   # MIT 协议
├── agents/openai.yaml        # Codex / Antigravity 元数据
└── scripts/validate_skill.py # 离线结构与隐私脱敏校验脚本
```

## 本地校验与同步

```bash
python3 scripts/validate_skill.py --sync-workspace
```
