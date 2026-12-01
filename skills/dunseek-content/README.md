# Dunseek Content Skill (v2.0)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-1456F0.svg)](./SKILL.md)
[![Solo Creators](https://img.shields.io/badge/Solo%20Creators-133%20Seats%20%2F%20112%20People-10B981.svg)](./references/top-creators-index.md)
[![Samples](https://img.shields.io/badge/Samples-411-D7301F.svg)](./references/creator-archetypes.md)

**Dunseek Content Skill (`dunseek-content`)** 是 **Dunseek** 体系下专精**内容生产**的子引擎。本仓库从 221 个全网 AI 博主席位中剥离 88 个模型厂官号、机构媒体与大厂/学界权威 IP 后，基于 **133 个纯个人 AI 自媒体博主席位（112 位独立创作者/工作室，411 篇实证样本）** 建立定量基线，并在 **v2.0** 升级为**“四维写前证据包 + 作者体感 3 问 + 六维深度长文 + 素净排版 + 三视角红队盲审”**五阶段生产流水线。

![v2.0 深度实测五阶段流水线](assets/01-research-pipeline.jpg)

## 目录

- [快速安装](#快速安装)
- [v2.0 深度创作五阶段流水线](#v20-深度创作五阶段流水线)
- [红队盲审与素净去噪质检](#红队盲审与素净去噪质检)
- [一稿三发交付结构](#一稿三发交付结构)
- [核心实证发现](#核心实证发现为什么个人不能抄官号)
- [参考文档对照表](#参考文档对照表)
- [周度自动进化与校验](#周度自动进化与校验)
- [仓库结构](#仓库结构)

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

## v2.0 深度创作五阶段流水线

1. **四维证据包 + 作者体感 3 问**：先聚齐一手实测账单、圈内高手信息差、海外一手原话与反方争议、作者历史积累，并用参照系问、现场感问、纵深问挖出真人素材；缺项标 `[待补充：…]`，绝不编数字。
2. **结构裁剪与核心论点确认**：定下第一屏冲击方式、技术折叠方案（哪些封进 Skill 一句人话交付）、泼冷水边界与收尾气质。
3. **六维深写 + 素净排版**：第一屏冲击、论证跃迁链、复杂度折叠、干货包湿货、泼冷水自问、高阶收尾；正文保持 45 字短段与清爽版面。
4. **三视角红队盲审 + 三档收口**：交付前必须过“没耐心的普通读者 / 挑刺同行与杠精 / AI 味与排版质检员”三路隔离盲审。
5. **交付与发后 Diff 反哺**：交付修订稿、待补实测与配图清单和推荐发布时间窗；作者手改定稿后，对比初稿提炼 3–5 条规律沉淀到私有改稿学习本（若已配置）。

---

## 红队盲审与素净去噪质检

![红队盲审与素净去噪质检矩阵](assets/02-redteam-rubric.jpg)

- **三档收口裁判**：两个及以上视角同时指出的硬伤直接修改；单一视角抓出的高风险盲区（合规边界、事实缺口、技术劝退点）核实后补齐或加注适用范围；吹毛求疵的边缘挑刺主动舍弃，保住主线锐度。
- **手机端节奏硬指标**：单段中位 45 字，每段 1–3 句（30–60 字），单段严禁超过 90 字，不出现超过 4 行的密集段落。
- **素净去噪**：正文不用行内反引号高亮、不用彩色提示块、不用斜体图注，加粗只留给标题、总计行、列表小标题与每节 1–2 处核心结论。
- **固定泼冷水一节**：合规与账号风险 / 是否杀鸡用牛刀 / 失效边界，3 问至少答 2 问。

完整标准见 [depth-and-redteam.md](./references/depth-and-redteam.md) 与 [structure-and-rhythm.md](./references/structure-and-rhythm.md)。

---

## 一稿三发交付结构

![一稿三发结构化交付卡片](assets/03-output-templates.jpg)

| 平台 | 交付结构 | 篇幅与节奏 |
| --- | --- | --- |
| **微信公众号** | 1 篇深度完整长文 + 完整可复制 Prompt / Skill / 脚本交付物，固定一节泼冷水 | 深度交付长文建议 2,800–4,200 字（实证中位 3,395 字），单段中位 45 字 |
| **小红书** | 先设计 3:4 竖版封面（结果图 + 大字钩子），再做 4–7 页滑动卡片，最后写口语短正文 + 评论区互动钩子 | 正文 180–400 字 |
| **X (Twitter)** | 1 句强对比 Hook + 效果截图或动图 + 干货 Thread，侧重英文圈与极客视角的关键坑点 | Thread 3–6 条，单条 ≤ 280 字符 |

配图中的标题、卡片与推文均取自仓库自带的端到端示例 [one-topic-three-platforms.md](./examples/one-topic-three-platforms.md)（示例素材，并非真人实测案例）。

---

## 核心实证发现（为什么个人不能抄官号）

对全库去重后的 **133 个纯个人博主席位** vs **88 个机构/官号/高管席位** 的对照分析显示：

| 维度 | 纯个人 AI 博主 | 模型厂 / 媒体官号 | 个人创作者实战杠杆 |
| --- | --- | --- | --- |
| **第一人称 / 实操词占比**<br>(`我/亲测/实测/手把手/保姆级`) | **29.3%** | 4.4% | **6.7× 点击杠杆** |
| **明确交付物前置**<br>(`提示词/Prompt/Skill/工作流/开源`) | **17.7%** | 11.3% | 用“马上能带走的东西”替代权威背书 |
| **PR 分隔符标题 (`：/｜`)** | **33.3%** | **53.2%** | 远离通稿腔，控制在 **27 字中位数** |
| **长文体量与单段长度** | **3,395 字中位 / 45 字单段中位** | 偏公关综述体 | 长文本体 + 手机端每 1–3 句换行 + 素净排版 |
| **双黄金发布窗 (北京时间)** | **06:50–08:35** & **22:55–03:24** | 随发布日历 | 平时守早高峰，大更新抢夜窗首发 |

前四大纯个人甜区赛道合计占比 **67.7%**（90/133）：提示词与效率工具 (28)、AI编程与Agent (25)、AIGC视觉与多模态 (24)、AI商业与行业深度 (24)。

---

## 参考文档对照表

| 文件 | 管什么 | 什么时候读 |
| --- | --- | --- |
| [deep-research-and-brief.md](./references/deep-research-and-brief.md) | 写前四维证据包模板、作者体感 3 问、跨圈 S/A/B 信源分级 | 模式 3 阶段 1 |
| [depth-and-redteam.md](./references/depth-and-redteam.md) | 六维深度写作模型、素净排版规范、三视角红队盲审与改稿反哺协议 | 模式 3 阶段 3–5 |
| [structure-and-rhythm.md](./references/structure-and-rhythm.md) | 3,395 字中位长文、45 字短段标准、四类正文骨架与双发布窗 | 模式 3 阶段 2–3 |
| [title-formulas.md](./references/title-formulas.md) | 6 大实证标题公式、6.7× 第一人称杠杆与反 PR 禁用词 | 模式 2 |
| [creator-archetypes.md](./references/creator-archetypes.md) | 112 位纯个人博主四大原型与 6 赛道密度分布 | 模式 1 |
| [top-creators-index.md](./references/top-creators-index.md) | 全库 133 个纯个人博主席位六赛道索引表（脚本自动更新） | 模式 1 / 模式 5 |
| [platform-flywheel.md](./references/platform-flywheel.md) | X / 小红书 / 公众号一稿三发形态规范与 90 天起号路线图 | 模式 1 / 模式 4 |
| [weekly-evolution-sop.md](./references/weekly-evolution-sop.md) | 每周全网扫描与进化标准作业程序 | 模式 5 |
| [weekly-changelog.md](./references/weekly-changelog.md) | 周度版本更新日志 | 模式 5 |
| [one-topic-three-platforms.md](./examples/one-topic-three-platforms.md) | 从四维证据包到公众号 + 小红书 + X 三版本的端到端示例 | 模式 4 |

---

## 周度自动进化与校验

```bash
# 重新统计最近 14 天纯个人博主样本指标并自动刷新 133 席位索引
python3 scripts/weekly_scan.py --regenerate-index --days 14

# 校验 SKILL.md frontmatter、16 个核心文件、相对链接、单文件 ≤512KB 与隐私规则
python3 scripts/validate_skill.py

# 校验通过后同步至父工作区 .agents/skills/dunseek-content（staging + 失败回滚）
python3 scripts/validate_skill.py --sync-workspace
```

---

## 仓库结构

```text
dunseek-content-skill/
├── SKILL.md                              # 核心 Skill 指令与 v2.0 五阶段流水线路由
├── README.md                             # 项目说明与安装指南
├── LICENSE                               # MIT License
├── agents/
│   └── openai.yaml                       # Codex / Skills UI 元数据与品牌配置
├── assets/                               # README 配图（1600×900，均 < 480 KB，已去元数据）
│   ├── 01-research-pipeline.jpg          # v2.0 五阶段深度实测流水线
│   ├── 02-redteam-rubric.jpg             # 红队盲审与素净去噪质检矩阵
│   └── 03-output-templates.jpg           # 一稿三发结构化交付卡片
├── examples/
│   └── one-topic-three-platforms.md      # 四维证据包 → 公众号 + 小红书 + X 一稿三发示例
├── references/
│   ├── deep-research-and-brief.md        # v2.0 写前四维证据包、体感3问与S/A/B信源分层
│   ├── depth-and-redteam.md              # v2.0 六维深写、素净排版、三视角红队盲审协议
│   ├── creator-archetypes.md             # 112 位纯个人博主四大原型与六赛道格局
│   ├── title-formulas.md                 # 6 大爆款标题公式与反 PR 禁用词典
│   ├── structure-and-rhythm.md           # 45 字短段节奏、v2.0 升级骨架与双发布窗
│   ├── platform-flywheel.md              # X/小红书/公众号跨平台飞轮与 90 天路径
│   ├── top-creators-index.md             # 全库 133 个纯个人博主席位六赛道索引表
│   ├── weekly-evolution-sop.md           # 每周全网扫描与进化标准流程
│   └── weekly-changelog.md               # 版本演化记录
└── scripts/
    ├── weekly_scan.py                    # 样本统计刷新 + 索引表生成器
    └── validate_skill.py                 # 规范完整性校验 + 隐私边界检查 + 工作区同步
```

---

## Author

- **Yinmu** — [GitHub](https://github.com/Yinmu)
- License: [MIT](./LICENSE)
