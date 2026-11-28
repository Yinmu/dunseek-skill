# 端到端实战示例：把一个 AI 新工具实测做成“一稿三发”

> 本示例演示如何使用 `$dunseek-content` 方法论，将同一个核心素材（“用 Claude Code / Agent Skills 自动化整理每周竞品研报，耗时从 3 小时降到 8 分钟”）拆解并重构为 **微信公众号 + 小红书 + X (Twitter)** 三个高转化版本。

---

## 0. 原始素材核查

- **核心场景**：每周都要翻 20 个竞品网页和文档写周报，极其枯燥。
- **我的做法**：花 15 分钟写了一个自定义 Skill，配好抓取脚本和输出模板，跑一遍直接生成带对比表的 Markdown + 飞书文档。
- **真实数字**：过去人工 **3 小时**，现在脚本全自动 **8 分钟**（其中踩坑 1 次：网页反爬导致抓空，用备用 RSS 源兜底解决）。
- **可拿走交付物**：1 份完整的 `SKILL.md` 模板 + 1 个 Python 清洗脚本。

---

## 1. 微信公众号主稿（高信任深度交付长文）

### 备选标题（严格符合“第一人称实测 + 交付物 + 27字中位数”）

1. **推荐**：`我花了15分钟手搓一个Skill，把3小时周报工作压到8分钟（附全套模板）`（35字略长 → 精简为 28 字：`我手搓了个AI Skill，把3小时周报压到8分钟（附模板）` — 27字）
2. **痛点刺破版**：`别再手动复制粘贴了！亲测用这个Agent工作流，每周白省3小时（可抄）`（33字 → `别再复制粘贴！亲测这套Agent工作流，每周白省3小时` — 26字）
3. **教程收藏版**：`保姆级教程：用Claude Skill全自动做竞品研报，零基础也能抄走`（30字）

> **反例警示（禁用官号体）**：`重磅实战｜Agent Skill赋能企业级情报收集：开启高效办公新范式` —— 直接淘汰。

### 公众号开篇正文节选（严格执行 **45 字短段节奏**）

上周五晚上十点，我又对着 18 个竞品官网和 40 篇更新公告发呆。

每周五写行业周报这件事，说难不难，但复制粘贴整理表格，硬生生要耗掉我整整 **3 个小时**。

于是我干脆停下手里的活，花了 15 分钟给 AI 写了一个专用 **Skill**。

结果跑通之后我吓了一跳。

以前要忙活一整个下午的工作量，现在敲一行指令，**8 分钟**直接生成一份带数据对比表和来源链接的完整报告。

（此处插入：跑通前 vs 跑通后的终端输出 & 最终表格对比截图）

很多人问“Agent Skill 到底是不是噱头”？

今天不聊虚的概念，我把这次从零写脚本、中间踩过的一次抓空大坑，以及最终能**直接复制拿走的 `SKILL.md` 模板**，手把手拆给你看。

---

## 2. 小红书版本（视觉首图 + 滑动干货卡片 + 极简正文）

### 首图封面文案（3:4 竖图大字设计）
- **主标题**：`3小时周报 → 8分钟！`
- **副标题**：`我给AI写了1个Skill，彻底解放双手`
- **视觉元素**：左侧灰色打叉“过去手动复制 20 个网页”，右侧高清绿色完成态“一键生成对比表格”。

### 滑动卡片结构（共 5 页）
- **图 1（封面）**：结果前后对比 + 耗时压缩大字（`3h → 8min`）
- **图 2（痛点共鸣）**：打工人每周信息收集的 3 个死循环
- **图 3（核心原理）**：极简 3 步流程图（抓取源 → 清洗规则 → 固定输出格式）
- **图 4（核心模板）**：直接可抄的 `SKILL.md` 关键 4 段提示词高亮
- **图 5（踩坑提醒）**：碰到反爬抓空怎么解决 + 领取方式

### 小红书正文（240 字短平快）
每周整理竞品动态真的太折磨人了😭 动不动就要开十几个网页、做表格做到深夜。

这周实在受不了，花 15 分钟写了一个固定工作流 Skill：
1️⃣ 自动拉取指定网站和 RSS 更新
2️⃣ 按我给的维度去重、提取关键数字
3️⃣ 直接吐出可复制的对比表格

实测从 **3小时压到 8分钟**，最爽的是以后每周只要点一下就能跑，再也不用当人工复制机了✨

中间踩了一个小坑：直接抓网页容易被拦，后来改成先拉 RSS + 摘要，准确率直接拉满。

需要完整模板和脚本的姐妹/兄弟，评论区扣【模板】或看置顶笔记自取👇

`#AI提效 #Agent #ClaudeCode #打工人神器 #自动化工作流`

---

## 3. X (Twitter) Thread 版本（一线实测 + 清晰观点）

**Tweet 1/4（Hook + 硬核对比）**：
Spent 15 mins wrapping my weekly competitor research workflow into a reusable AI Skill.

What used to take 3 hours of tab-switching and copy-pasting now finishes in 8 minutes flat—with cleaner citations.

Here is the exact 3-layer structure that made it reliable 👇

[配图：终端运行结果 + 生成的 Markdown 对比表截图]

**Tweet 2/4（核心踩坑洞察）**：
1/ Why my first attempt failed:
Don't let the agent scrape raw dynamic pages blindly. Half of them time out or return nav-bar noise.

Fix: Feed RSS/Atom + structured JSON caches first, and only fall back to targeted URL reads for top hits.

**Tweet 3/4（可复用结构）**：
2/ Keep the Skill dead simple (under 80 lines):
- Strict input schema (source list + lookback days)
- Hard anti-hallucination rule (cite exact numbers or mark missing)
- Fixed comparison table output

**Tweet 4/4（交付物与反馈收集）**：
3/ Open-sourced the starter `SKILL.md` template and validation script so anyone can adapt it to their own niche.

What weekly repetitive research task do you want automated next? Drop it below.
