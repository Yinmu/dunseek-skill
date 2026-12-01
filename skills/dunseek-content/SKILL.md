---
name: dunseek-content
description: Content-production sub-skill v2.0 of the Dunseek suite. Combines empirical research from 133 pure personal AI creators (112 deduplicated individuals, 411 samples) with a 4-dimension pre-write evidence brief, 3-question author体感 interview, 6-dimension deep content architecture, noise-free clean typography, and 3-perspective isolated red-team blind review across WeChat, Xiaohongshu, and X.
---

# Dunseek Content v2.0 — 纯个人 AI 自媒体深度内容生产与自我进化引擎

> **家族分工**：本 Skill 是 dunseek 体系下的**内容生产专精子引擎**（主中控负责全局调度；需要做 AI 自媒体定位、爆款标题、深度长文或一稿三发时直接调用本模块）。
> **分层加载原则（公开底座 + 可选私有覆盖层）**：本仓库只存放通用实证方法论与可复用规范。若当前工作区配置了私有定位档案、个人表达指纹、本地个人知识库或改稿学习本，**动笔前必须优先加载私有覆盖层**，再叠加本 Skill 的公开规范执行；严禁将任何个人姓名、私有路径或私有配置写回公开仓库。

本 Skill 从 **221 个全网 AI 博主席位** 中剥离 **25 个模型厂/产品官号、37 个机构媒体/社区平台、26 个大厂高管/学界权威 IP** 后，对留存的 **133 个纯个人自媒体博主席位（112 位去重个人创作者/工作室，累计 411 篇样本）** 进行定量拆解，并在 v2.0 中把生产标准从“表面字数统计”升级为**“四维写前证据包 + 六维深度写作模型 + 素净排版 + 三视角红队盲审”**全链路。

核心原则：**普通个人创作者绝不能模仿官方媒体的通稿腔与宏大叙事，也不能写满屏术语的说明书；必须靠真实账单与反例、生活化参照系、技术复杂度折叠、克制边界自问与素净耐读的长文建立复利信任。**

---

## 实证基线速览（执行基准线）

- **纯个人赛道结构**：提示词与效率工具 28 席（21.1%）、AI编程与Agent 25 席（18.8%）、AIGC视觉与多模态 24 席（18.0%）、AI商业与行业深度 24 席（18.0%）、AI产品与独立开发 19 席（14.3%）、大模型前沿与学术 13 席（9.8%）。前四大赛道合计 **67.7%**。
- **标题数据杠杆（公众号 147 篇个人 vs 248 篇官号/媒体）**：
  - 第一人称/实操动作词（我/亲测/实测/手把手/保姆级/教你）：**29.3% vs 4.4%（6.7× 差距）**
  - 明确交付物词前置（提示词/Prompt/Skill/插件/教程/工作流/开源）：**17.7% vs 11.3%**
  - PR 分隔符体（：/｜）：**33.3% vs 53.2%**（官号高出近 20 pt，个人应克制）
  - 标题长度：**均值 29.1 字 / 中位数 27 字**（比官号短 3–4 字）
- **长文正文节奏（138 篇纯个人完整长文样本）**：
  - 全文中位数 **3,395 字**（均值 4,912 字，P25–P75 为 1,499–5,613 字）
  - **单段字数中位数仅 45 字**，**16.0%** 含精简代码块
- **双黄金发布窗（北京时间）**：早高峰通勤窗 06:50–08:35 与夜间海外突发抢跑窗 22:55–03:24。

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

### 模式 3：公众号深度长文创作与精修（v2.0 五阶段深度流水线）
- **何时触发**：请求“写一篇公众号深度长文”“把大纲扩成文章”“帮我把草稿改成有深度的自媒体爆款文风”。
- **必读参考**：[deep-research-and-brief.md](./references/deep-research-and-brief.md)、[structure-and-rhythm.md](./references/structure-and-rhythm.md) 与 [depth-and-redteam.md](./references/depth-and-redteam.md)。
- **五阶段强制执行流程**：
  1. **阶段 1 — 四维证据包 + 作者体感 3 问**：先按 [deep-research-and-brief.md](./references/deep-research-and-brief.md) 聚齐一手实测账单、圈内信息差、海外一手与反方争议、作者过往积累；动笔前向作者发起“体感 3 问”（踩坑参照系、最意外瞬间、想延伸的判断），缺真实数字与体感处标明待补充。
  2. **阶段 2 — 结构裁剪与核心论点确认**：结合私有覆盖层（若有）与 [structure-and-rhythm.md](./references/structure-and-rhythm.md) 选定骨架，确认第一屏冲击方式、技术折叠方案（哪些封进 Skill 一句人话交付，哪些留给正文）、泼冷水边界与收尾气质。
  3. **阶段 3 — 撰写出稿（六维深度 + 素净排版）**：严格落实 [depth-and-redteam.md](./references/depth-and-redteam.md) 的论证跃迁链、干货包湿货、45 字短段节奏与素净去噪排版（正文禁行内反引号高亮、禁彩色提示块、禁斜体图注、克制加粗）。
  4. **阶段 4 — 三视角独立红队盲审与三档收口修订**：初稿完成后必须按“没耐心的普通读者 / 挑刺同行与杠精 / AI 味与排版质检员”三个隔离视角做只读挑刺，按三档收口规则完成修订后方可交付，**严禁跳过红队自审直接把裸初稿当成稿**。
  5. **阶段 5 — 交付与发后 Diff 反哺**：交付修订版文章、待补实测/配图清单与推荐发布时间窗；若后续作者手改定稿并配置有私有改稿学习本，对比初稿与终稿提炼 3–5 条规律反哺下次创作。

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
  2. 若在知识库父项目中执行，按 SOP 联动增量抓取与校验脚本；
  3. 仅依据真实新增数据与 S 级标杆样本规律微调参考文档，并在 [weekly-changelog.md](./references/weekly-changelog.md) 追加一条更新日志；
  4. 运行 `uv run python scripts/validate_skill.py --sync-workspace` 验证所有结构与链接零报错。

---

## 五条不可逾越的反 AI 味与排版红线

1. **禁止官号公关腔与 AI 套话**：标题和正文严禁使用 `赋能、颠覆、史诗级、重磅官宣、开启新纪元、一文读懂、不仅……而且……、值得注意的是、总而言之` 等无主语套话；必须落到 **“真实经历或账单 + 生活化参照系 + 可带走的认知或交付物”**。
2. **禁止把普通读者当程序员写**：复杂环境配置与命令优先折叠进开源 Skill 或极简动作里；保留流程步骤时必须用大白话翻译并标明“不看原理也能直接跳到下一节”。
3. **禁止花哨噪点排版与学术墙**：正文中绝不允许连续出现超过 4 行的密集段落（保持单段中位 45 字）；除标题与极少数核心结论外，正文禁用行内反引号高亮、彩色提示块、斜体图注与大面积加粗，引用统一用朴素 `>`。
4. **禁止无边界吹捧**：每篇深度实测必须有固定“泼冷水 / 局限边界”环节，讲清合规性、适用人群、真实开销与失效条件。
5. **禁止虚构数据与实测体感**：未提供的真实耗时、金钱成本、测试截图与过往踩坑经历必须用 `[待补充：你的实测数据或体感]` 明确标出，绝不编造虚假数字。

---

## 目录导航

- `references/deep-research-and-brief.md` — v2.0 写前四维证据包模板、作者体感 3 问与跨圈 S/A/B 信源分级
- `references/depth-and-redteam.md` — v2.0 六维深度写作模型、素净排版规范、三视角红队盲审与改稿反哺协议
- `references/creator-archetypes.md` — 112 位纯个人博主四大原型、6 赛道密度分布与多栖代表
- `references/title-formulas.md` — 6 大实证标题公式、6.7× 第一人称杠杆与反 PR 禁用词
- `references/structure-and-rhythm.md` — 3,395 字中位数长文、45 字短段标准、v2.0 升级骨架与双发布窗
- `references/platform-flywheel.md` — X/小红书/公众号一稿三发形态规范与 90 天起号路线图
- `references/top-creators-index.md` — 全库 133 个纯个人博主席位六赛道完整索引表（脚本自动更新）
- `references/weekly-evolution-sop.md` — 每周全网扫描与进化标准作业程序
- `references/weekly-changelog.md` — 周度版本更新日志
- `examples/one-topic-three-platforms.md` — 从四维证据包到公众号+小红书+X三版本的端到端示例
- `scripts/weekly_scan.py` — 周度样本扫描与索引表自动生成脚本（仅依赖 Python 标准库）
- `scripts/validate_skill.py` — Skill 规范完整性校验、隐私检测与工作区同步脚本
