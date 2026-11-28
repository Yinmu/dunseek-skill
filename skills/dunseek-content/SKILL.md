---
name: dunseek-content
description: Content-production sub-skill of the Dunseek suite. Empirical AI self-media creator research, positioning, anti-PR headline engineering, 45-char short-paragraph long-form writing, and cross-platform (X, Xiaohongshu, WeChat) production distilled from 133 pure personal AI creators (112 deduplicated individuals, 411 samples). Use when choosing an AI content sub-track, benchmarking solo creators, rewriting press-release titles into high-CTR hands-on titles, drafting or editing WeChat deep dives, adapting one topic across X/Xiaohongshu/WeChat, building a 90-day launch plan, or running weekly ecosystem scans to evolve dunseek-content.
---

# Dunseek Content — 纯个人 AI 自媒体内容实战与自我进化引擎

> **家族分工**：本 Skill 是 `dunseek` 体系下的**内容生产专精子引擎**（主中控 `dunseek` 负责全局调度；需要做 AI 自媒体定位、爆款标题、45 字短段长文或一稿多发时，可直接通过 `$dunseek-content` 唤起或由主控路由执行）。

本 Skill 从 **221 个全网 AI 博主席位** 中剥离 **25 个模型厂/产品官号、37 个机构媒体/社区平台、26 个大厂高管/学界权威 IP** 后，对留存的 **133 个纯个人自媒体博主席位（112 位去重个人创作者/工作室，累计 411 篇样本）** 进行定量拆解与方法论蒸馏。

核心原则：**普通个人创作者绝不能模仿官方媒体的通稿腔与宏大叙事，必须用“第一人称亲测 + 明确可抄交付物 + 45字短段呼吸感 + 三平台飞轮”建立复利壁垒。**

---

## 实证基线速览（执行基准线）

- **纯个人赛道结构**：提示词与效率工具 28 席（21.1%）、AI编程与Agent 25 席（18.8%）、AIGC视觉与多模态 24 席（18.0%）、AI商业与行业深度 24 席（18.0%）、AI产品与独立开发 19 席（14.3%）、大模型前沿与学术 13 席（9.8%）。前四大赛道合计 **67.7%**。
- **标题数据杠杆（公众号 147 篇个人 vs 248 篇官号/媒体）**：
  - 第一人称/实操动作词（`我/亲测/实测/手把手/保姆级/教你`）：**29.3% vs 4.4%（6.7× 差距）**
  - 明确交付物词前置（`提示词/Prompt/Skill/插件/教程/工作流/开源`）：**17.7% vs 11.3%**
  - PR 分隔符体（`：/｜`）：**33.3% vs 53.2%**（官号高出近 20 pt，个人应克制）
  - 标题长度：**均值 29.1 字 / 中位数 27 字**（比官号短 3–4 字）
- **长文正文节奏（138 篇纯个人 `full_article`）**：
  - 全文中位数 **3,395 字**（均值 4,912 字，P25–P75 为 1,499–5,613 字）
  - **单段字数中位数仅 45 字**，**16.0%** 含精简代码块
- **双黄金发布窗（北京时间）**：早高峰通勤窗 `06:50–08:35` 与夜间海外突发抢跑窗 `22:55–03:24`。

---

## 五大工作模式（按用户意图路由）

当收到 AI 自媒体相关请求时，先判断属于哪一类任务，**仅按需读取对应参考文档**后执行：

### 模式 1：赛道定位、个人对标与 90 天起号规划
- **何时触发**：询问“我想做 AI 自媒体选什么赛道”“对标哪些博主”“如何制定 30/60/90 天起号计划”。
- **必读参考**：[creator-archetypes.md](./references/creator-archetypes.md) 与 [top-creators-index.md](./references/top-creators-index.md)（起号排期同步参考 [platform-flywheel.md](./references/platform-flywheel.md) 第 3 节）。若当前工作区另有已锁定的账号定位档案，优先遵守工作区配置。
- **标准输出**：
  1. 若当前工作区已锁定账号定位则直接沿用并说明突围策略；否则结合创作者背景推荐 1 个主攻赛道 + 1 个辅助赛道（优先前四大个人甜区），说明个人突围切入点；
  2. 给出 3–5 位**纯个人**对标博主（禁止推模型官号或媒体），写清每人可借鉴的具体动作；
  3. 输出按“1–30天冷启动 / 31–60天建资产 / 61–90天跑飞轮”切分的可执行动作清单。

### 模式 2：爆款标题生成与反 PR 诊断改写
- **何时触发**：请求“起标题”“改写原标题”“诊断为什么这篇没人看”。
- **必读参考**：[title-formulas.md](./references/title-formulas.md)。
- **标准输出**：
  1. 若用户给了原标题，先做 3 项诊断（是否染上官号 PR 分隔体 / 是否缺第一人称实测视角 / 是否缺少具体数字或交付物 / 是否超过 32 字）；
  2. 套用 6 大实证公式输出 **6 组差异化备选标题**，每条标注字数（目标 **20–30 字**，靠近 27 字中位数）与击中公式；
  3. 明确给出 1 个最推荐首发标题及理由。

### 模式 3：公众号深度长文创作与 45 字短段精修
- **何时触发**：请求“写一篇公众号深度长文”“把大纲扩成文章”“帮我把草稿改成自媒体爆款文风”。
- **必读参考**：[structure-and-rhythm.md](./references/structure-and-rhythm.md)。
- **写作规范**：
  1. 从 A/B/C/D 四类骨架中明确选用 1 类契合主题的结构；
  2. **前 150 字直接开炮**：痛点场景 + 真实结果/对比截图位置，不写“随着 AI 的发展……”等空话开场；
  3. **严格执行 45 字短段节奏**：每段 1–3 句即换行（单段不超过 90 字），每 2–3 个短段插入截图占位符 `[配图建议：...]`、对比表格、关键代码/Prompt 框或加粗金句；
  4. **诚实翻车边界**：主动写出一两处真实限制、成本或踩坑点；
  5. **推送时机建议**：按内容类型建议挂入 `06:50–08:35` 早高峰或 `22:55–03:24` 突发夜窗。

### 模式 4：一稿三发跨平台重构（X ↔ 小红书 ↔ 公众号）
- **何时触发**：请求“一鱼三吃”“改写成小红书和推特版本”“把一篇测试变成全平台矩阵”。
- **必读参考**：[platform-flywheel.md](./references/platform-flywheel.md) 与 [one-topic-three-platforms.md](./examples/one-topic-three-platforms.md)。
- **重构铁律（严禁直接复制粘贴）**：
  1. **X (Twitter)**：1 句强对比 Hook + 效果截图/动图提示 + 3–6 条干货 Thread（侧重英文圈/极客视角与关键坑点）；
  2. **小红书**：先设计 3:4 竖版封面大字与 4–7 页滑动卡片结构，再写 180–400 字口语短正文 + 评论区互动钩子；
  3. **微信公众号**：1 篇深度完整长文 + 完整可复制 Prompt/Skill/脚本交付物。

### 模式 5：周度全网扫描与 Skill 自我进化
- **何时触发**：执行定期巡检、更新最新 133+ 个人博主数据与索引、复盘本周 AI 自媒体新趋势。
- **必读参考**：[weekly-evolution-sop.md](./references/weekly-evolution-sop.md) 与 [weekly-changelog.md](./references/weekly-changelog.md)。
- **标准动作**：
  1. 运行 `uv run python scripts/weekly_scan.py --regenerate-index --days 14` 复算指标并刷新 [top-creators-index.md](./references/top-creators-index.md)；
  2. 若在知识库父项目中执行，按 SOP 联动增量抓取、`verify_kb.py` 与飞书同步；
  3. 仅依据真实新增数据微调参考文档，并在 [weekly-changelog.md](./references/weekly-changelog.md) 追加一条更新日志；
  4. 运行 `uv run python scripts/validate_skill.py --sync-workspace` 验证所有结构与链接零报错。

---

## 三条不可逾越的反 AI 味红线

1. **禁止官号公关腔**：标题和正文严禁使用 `赋能、颠覆、史诗级、重磅官宣、开启新纪元、一文读懂` 等无主语通稿词；必须落到 **“我测了什么 + 具体数据/耗时 + 给读者的可复制交付物”**。
2. **禁止学术墙长段落**：正文中绝不允许连续出现超过 4 行的密集文字段落；必须保持 **单段中位 45 字** 的手机端呼吸节奏。
3. **禁止虚构数据与实测结论**：未提供的真实耗时、金钱成本、测试截图与阅读量必须用 `[待补充你的实测数据/截图]` 明确标出，绝不编造虚假数字。

---

## 目录导航

- `references/creator-archetypes.md` — 112位纯个人博主四大原型、6赛道密度分布与多栖代表
- `references/title-formulas.md` — 6大实证标题公式、6.7×第一人称杠杆与反PR禁用词
- `references/structure-and-rhythm.md` — 3,395字中位数长文、45字短段标准、4类正文骨架与双发布窗
- `references/platform-flywheel.md` — X/小红书/公众号一稿三发形态规范与90天起号路线图
- `references/top-creators-index.md` — 全库133个纯个人博主席位六赛道完整索引表（脚本自动更新）
- `references/weekly-evolution-sop.md` — 每周全网扫描与自我进化标准作业程序
- `references/weekly-changelog.md` — 周度版本更新日志
- `examples/one-topic-three-platforms.md` — 从同源素材拆解出公众号+小红书+X三版本的端到端示例
- `scripts/weekly_scan.py` — 周度样本扫描与 `top-creators-index.md` 自动生成脚本（仅依赖 Python 标准库）
- `scripts/validate_skill.py` — Skill 规范校验与工作区 `.agents/skills/dunseek-content/` 同步脚本
