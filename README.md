# Dunseek Skill Suite

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Sub-skills](https://img.shields.io/badge/Sub--skills-5-34D399.svg)](./SKILL.md)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-1456F0.svg)](./SKILL.md)
[![Validate](https://img.shields.io/badge/validate__package.py-stdlib%20only-22D3EE.svg)](./scripts/validate_package.py)

一套可安装的 AI 工作流：**查真伪、挖信息差、写成文、出封面、做短片**。五个子 Skill 共享一层公开规则，相互之间按需调用。

- GitHub：`https://github.com/Yinmu/dunseek-skill`（主仓，收拢全部子 Skill）
- 协议：MIT

![dunseek-colabflow 宣传短片预览](assets/colabflow-promo-preview.gif)

> 上方动图是 `dunseek-colabflow` 的宣传短片预览（约 10 秒）。

![Dunseek Skill Suite 五合一工作流全景](assets/01-suite-overview.jpg)

## 目录

- [五个子 Skill](#五个子-skill)
- [它们怎么配合](#它们怎么配合)
- [能力与门禁矩阵](#能力与门禁矩阵)
- [安装](#安装)
- [目录结构](#目录结构)
- [统一校验命令](#统一校验命令)
- [公开层与私有层](#公开层与私有层)
- [它们各自也能单独用](#它们各自也能单独用)

## 五个子 Skill

### `dunseek-audit` · 只读安全与隐私审计

- **典型触发**：「这工具能不能信」「帮我扫一下这个 app」「升级改了什么」
- **怎么做**：确定性本地扫描 + `Source → Sink → Default → Disclosure` 四步复核，覆盖源码与 Git 差分、已安装 `.app` / `app.asar`、运行时快照、手机 ↔ 电脑远程 E2EE 四问验真。
- **真实数字**：纯 Python 3 标准库、零联网；`test_audit.py` 14 项对抗回归；附 10 款 AI 工具的脱敏实测审计档案。
- **入口**：[skills/dunseek-audit/SKILL.md](./skills/dunseek-audit/SKILL.md)

### `dunseek-gap` · 熟手信息差阅读索引（需生财 MCP）

- **典型触发**：「精华帖太多看不过来」「捞这篇里的细节绝活」「查近 90 天信息差」
- **怎么做**：只通过生财 MCP 只读精华 / 中标 / 航海手册 / 高手领航 / 群聊精华，三问准入，列出十条以内、每条不超过 40 字的信息差，附逐字原话与出处，被排除的内容逐条写理由。
- **边界**：只作阅读索引，不替代原文；提醒读者回原帖点赞交流；私群与关系型信息只给使用者本人。
- **入口**：[skills/dunseek-gap/SKILL.md](./skills/dunseek-gap/SKILL.md)

### `dunseek-content` · 深度实测写作 v2.0

- **典型触发**：「帮我起标题」「写一篇深度实测长文」「一稿三发」
- **怎么做**：四维证据包 + 作者体感 3 问 → 结构裁剪 → 六维深写 + 素净排版 → 三视角红队盲审 + 三档收口 → 交付与发后 Diff 反哺。
- **真实数字**：基于 133 个纯个人 AI 博主席位（112 位创作者、411 篇样本）的定量基线；长文中位 3,395 字、单段中位 45 字。
- **入口**：[skills/dunseek-content/SKILL.md](./skills/dunseek-content/SKILL.md)

### `dunseek-cover` · 两段式极简封面

- **典型触发**：「出公众号封面」「小红书封面」「X 头图」
- **怎么做**：生图模型只出零文字底图，文字由 `compose_cover.py` 确定性排版，再做高清原图 + 450px 缩略图双检。
- **规格**：公众号 2256×960、X 1600×900、小红书 1200×1600。
- **入口**：[skills/dunseek-cover/SKILL.md](./skills/dunseek-cover/SKILL.md)

### `dunseek-colabflow` · Flow + Colab 配音短片

- **典型触发**：「用 Flow 和 Colab 做一条配音短片」「角色一致多镜短片」
- **怎么做**：Nano Banana 定妆 → Veo 3.1 Lite 多镜 → Gemini TTS 配音先行 → Colab 混压与 Whisper 中文字幕，交付 1280×720 MP4，按唯一会话名停表销毁临时会话。
- **依赖**：`gflow-cli` + `google-colab-cli`，使用本人 Google AI Pro 账号。
- **入口**：[skills/dunseek-colabflow/SKILL.md](./skills/dunseek-colabflow/SKILL.md)

根目录的 `dunseek`（[SKILL.md](./SKILL.md)）是总入口，只负责路由：一次要做多件事、或不确定该用哪个时从这里进。

## 它们怎么配合

只有一件事时，直接读对应子 Skill。两件以上时按这个顺序：

1. **先 gap / audit 取证**：用 `gap` 发现信息差线索后回原帖细读核验，或用 `audit` 拿到真实实测证据（哪个版本、命中什么、发到哪）。
2. **再 content 写稿**：凑齐四维证据包与作者体感三问，按六维深写与素净排版出初稿，再过三视角红队盲审修订。
3. **最后 cover 出封面**：文案定稿后再出封面，避免标题改动导致返工。

## 能力与门禁矩阵

![五合一真实能力与门禁验证矩阵](assets/02-showcase-matrix.jpg)

| 子 Skill | 核心脚本与依赖 | 校验门禁 |
| --- | --- | --- |
| `dunseek-audit` | `scan_source.py` / `scan_app.py` / `probe_runtime.py`，纯标准库 | `test_audit.py` 14 项；`validate_skill.py` 13 个必需文件、AST 零联网、单文件 ≤ 512 KB |
| `dunseek-gap` | 生财 MCP（只读，不抓站） | `validate_skill.py` 7 个必需文件、脚本禁网络库、单文件 ≤ 2 MB |
| `dunseek-content` | `weekly_scan.py`（标准库） | `validate_skill.py` 16 个核心文件、0 断链、单文件 ≤ 512 KB |
| `dunseek-cover` | `compose_cover.py`（Pillow） | `test_cover.py` 3 项；`validate_skill.py` 10 个必需文件 |
| `dunseek-colabflow` | `gflow-cli` + `google-colab-cli` + `gflow_video_batch.py` | `validate_skill.py` 10 个必需文件、0 断链、单文件 ≤ 2 MB |
| `dunseek`（根） | `validate_package.py` | 5 个子 Skill 齐全、frontmatter、与独立仓逐字节比对、单文件 ≤ 2 MB、整包 ≤ 20 MB、隐私扫描 |

## 安装

```bash
# 一次装齐
git clone https://github.com/Yinmu/dunseek-skill.git
cp -R dunseek-skill/skills/* ~/.agents/skills/
cp -R dunseek-skill ~/.agents/skills/dunseek   # 可选：要总入口再装这个
```

按客户端选路径：

- **Codex / Antigravity**：`~/.agents/skills/` 或工作区 `.agents/skills/`（每个子 Skill 自带 `agents/openai.yaml`）
- **Claude Code**：`~/.claude/skills/`
- **Cursor**：`.cursor/skills/`，或在规则里直接引用 `SKILL.md`

只要其中一个能力时，单独装对应子目录即可，各子 Skill 不互相依赖。

## 目录结构

```text
dunseek-skill/
├── SKILL.md                    # 总入口：路由 + 共用铁律
├── README.md
├── LICENSE
├── agents/openai.yaml          # Codex / Antigravity 元数据
├── assets/                     # README 配图（已去元数据与脱敏）
│   ├── colabflow-promo-preview.gif   # colabflow 宣传短片预览动图
│   ├── 01-suite-overview.jpg         # 五合一工作流全景（1600×900）
│   └── 02-showcase-matrix.jpg        # 能力与门禁矩阵（1600×900）
├── skills/
│   ├── dunseek-audit/          # 只读审计：脚本 + 规则库 + 实测档案 + 配图
│   ├── dunseek-content/        # v2.0 四维调研 / 体感三问 / 素净深写 / 红队盲审 / 一稿三发 + 配图
│   ├── dunseek-cover/          # 封面两段式流水线 + 合成脚本
│   ├── dunseek-gap/            # 生财精华/中标/手册信息差阅读索引（需生财 MCP）+ 配图
│   └── dunseek-colabflow/      # Flow + Colab 配音短片全链路制作
└── scripts/validate_package.py # 整包校验：结构、frontmatter、隐私、体积、与独立仓比对
```

每个子 Skill 目录都是独立可发布的单元，子目录里保留各自的 `README.md`、`LICENSE` 与验证脚本。

## 统一校验命令

```bash
python3 scripts/validate_package.py          # 整包结构、隐私、体积与独立仓比对（纯标准库）
python3 skills/dunseek-audit/scripts/test_audit.py
python3 skills/dunseek-audit/scripts/validate_skill.py
python3 skills/dunseek-content/scripts/validate_skill.py
python3 skills/dunseek-gap/scripts/validate_skill.py
python3 skills/dunseek-cover/scripts/validate_skill.py
python3 skills/dunseek-colabflow/scripts/validate_skill.py
```

## 公开层与私有层

这个仓库只放通用规则和可复用的脚本。个人定位、账号数据、本机路径、素材库留在使用者的私有层，由各自的本地配置提供；子 Skill 里不写死任何个人配置。整包校验的私有词表也只从本地读取，不进仓库。

## 它们各自也能单独用

- `dunseek-audit`：`https://github.com/Yinmu/dunseek-audit-skill`
- `dunseek-content`：`https://github.com/Yinmu/dunseek-content-skill`
- `dunseek-gap`：已提交生财 SkillHub（`dunseek-gap`），依赖生财 MCP，随本包同步维护
- `dunseek-cover`：目前只随本包发布，没有单独的仓库
- `dunseek-colabflow`：`https://github.com/Yinmu/dunseek-colabflow-skill`（使用 `gflow-cli` 与 `google-colab-cli`）
