# Dunseek Content Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-1456F0.svg)](./SKILL.md)
[![Solo Creators](https://img.shields.io/badge/Solo%20Creators-133%20Seats%20%2F%20112%20People-10B981.svg)](./references/top-creators-index.md)

**Dunseek Content Skill (`dunseek-content`)** 是 **Dunseek** 体系下专精**内容生产**的子引擎（主中控 `dunseek` 负责全局协同，`dunseek-content` 负责 AI 自媒体全链路内容实战）。本仓库从 221 个全网高影响力 AI 博主席位中剥离 88 个模型厂官号、机构媒体与大厂/学界权威 IP 后，对留存的 **133 个纯个人 AI 自媒体博主席位（112 位独立创作者/工作室，411 篇实证样本）** 定量蒸馏而成，并支持**每周一自动全网扫描进化**。

---

## 快速安装

### 方式一：通过 `skills` CLI 一键安装（推荐）

```bash
npx skills add Yinmu/dunseek-content-skill
```

### 方式二：安装到任意项目工作区（Antigravity / Codex / Claude Code）

```bash
git clone https://github.com/Yinmu/dunseek-content-skill.git /tmp/dunseek-content-skill
mkdir -p .agents/skills/dunseek-content
cp -R /tmp/dunseek-content-skill/* .agents/skills/dunseek-content/
```

---

## 典型触发用法

在支持 Skills / `$dunseek-content` 的 Agent 中直接对话调用（或通过主中控 `dunseek` 路由）：

```text
$dunseek-content 我想做“AI编程与Agent”方向个人公众号和小红书，帮我挑 5 位纯个人对标博主并定一份 90 天起号计划。
```

```text
$dunseek-content 帮我诊断下面这个官方腔标题，按 6 大公式改写成 6 个高点击率的个人实测标题：
《重磅发布｜XXX Agent 工具全面升级：开启自动化办公新范式》
```

```text
$dunseek-content 把这份工具实测草稿严格改成公众号“45字短段节奏”长文，并同步重构为小红书图文卡片脚本 + X Thread。
```

---

## 核心实证发现（为什么个人不能抄官号）

对全库去重后的 **133 个纯个人博主席位** vs **88 个机构/官号/高管席位** 的对照分析显示：

| 维度 | 纯个人 AI 博主 | 模型厂 / 媒体官号 | 个人创作者实战杠杆 |
| --- | --- | --- | --- |
| **第一人称 / 实操词占比**<br>(`我/亲测/实测/手把手/保姆级`) | **29.3%** | 4.4% | **6.7× 点击杠杆** |
| **明确交付物前置**<br>(`提示词/Prompt/Skill/工作流/开源`) | **17.7%** | 11.3% | 用“马上能抄走的东西”替代权威背书 |
| **PR 分隔符标题 (`：/｜`)** | **33.3%** | **53.2%** | 远离通稿腔，控制在 **27 字中位数** |
| **长文体量与单段长度** | **3,395 字中位 / 45 字单段中位** | 偏公关综述体 | 长文本体 + 手机端每 1–3 句换行 |
| **双黄金发布窗 (北京时间)** | **06:50–08:35** & **22:55–03:24** | 随发布日历 | 平时守早高峰，大更新抢夜窗首发 |

前四大纯个人甜区赛道合计占比 **67.7%**（90/133）：提示词与效率工具 (28)、AI编程与Agent (25)、AIGC视觉与多模态 (24)、AI商业与行业深度 (24)。

---

## 周度自动进化架构

`dunseek-content-skill` 内置纯标准库扫描与自检工具，可配合本地知识库与定时任务实现每周自我迭代：

```bash
# 重新统计最近 14 天纯个人博主样本指标并自动刷新 133 席位索引
python3 scripts/weekly_scan.py --regenerate-index --days 14

# 校验 SKILL.md frontmatter、相对链接、agents/openai.yaml 并同步至工作区
python3 scripts/validate_skill.py --sync-workspace
```

详细操作规范见 [references/weekly-evolution-sop.md](./references/weekly-evolution-sop.md) 与 [references/weekly-changelog.md](./references/weekly-changelog.md)。

---

## 仓库结构

```text
dunseek-content-skill/
├── SKILL.md                              # 核心 Skill 指令与 5 大工作模式路由
├── README.md                             # 项目说明与安装指南
├── LICENSE                               # MIT License
├── agents/
│   └── openai.yaml                       # Codex / Skills UI 元数据与品牌配置
├── examples/
│   └── one-topic-three-platforms.md      # 公众号 + 小红书 + X 一稿三发完整示例
├── references/
│   ├── creator-archetypes.md             # 112 位纯个人博主四大原型与六赛道格局
│   ├── title-formulas.md                 # 6 大爆款标题公式与反 PR 禁用词典
│   ├── structure-and-rhythm.md           # 45 字短段节奏、4 类骨架与双发布窗
│   ├── platform-flywheel.md              # X/小红书/公众号跨平台飞轮与 90 天路径
│   ├── top-creators-index.md             # 全库 133 个纯个人博主席位六赛道索引表
│   ├── weekly-evolution-sop.md           # 每周全网扫描与进化标准流程
│   └── weekly-changelog.md               # 周度版本演化记录
└── scripts/
    ├── weekly_scan.py                    # 样本统计刷新 + 索引表生成器
    └── validate_skill.py                 # 规范完整性校验 + 工作区同步工具
```

---

## Author

- **Yinmu** — [GitHub](https://github.com/Yinmu)
- License: [MIT](./LICENSE)
