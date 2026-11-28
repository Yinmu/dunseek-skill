---
name: dunseek-gap
description: Information-gap index for experienced practitioners overwhelmed by high-quality 生财有术 (scys.com) posts. While experts share common playbooks and beginners need complete structured tutorials first, practitioners often just need the 1-2 hidden signature details each expert knows. Reads 精华/中标/风向标/航海手册/高手领航/群聊精华 via scys MCP, extracts concrete numbers, undisclosed rules, and non-obvious steps with verbatim quotes and original post links, and reminds readers to click back to read in full, like, and interact.
---

# Dunseek Gap — 生财帖里的信息差

生财的优质信息很多，很多朋友看不过来。高手的操作背后都有大量相同之处，但每个人手里又各自藏着几个**细节绝活**。**对新手来说，完整成体系的教程更重要；但对熟手来说，或许需要的就是这一两句信息差**——所以才有了这个 Skill。

这个 Skill 只做一件事：把大部分人不知道、只有干过的人才会留下的那几句细节捞出来，列清楚，附上逐字原话和原帖链接。不写教程、不写摘要、不教怎么用。**知道有什么，本身就值得。**

它只是一个方便筛查的**阅读索引**，不替代原文。看到打动你的内容，请一定点回原帖读完整上下文，顺手给作者点赞、评论或交流——**毕竟人和人直接的链接，比获取只言片语的信息差更珍贵。**

## 三条铁律

1. **只留"差"，不留"全"**：不写帖子摘要，不写目录。一条压到 40 字以内，一句话说清是什么。
2. **必附原句**：每条后面跟作者的原文引用，不改写、不润色，标明帖名、作者、日期。指不回去的，就不是信息差，是读后感。
3. **不替作者补东西**：原文没给数字就不写数字，没标时间就写"原文未标时间"。你的推断单独写，混进作者结论里就算编造。

## 什么算信息差（五类）

| 类型 | 长什么样 |
| --- | --- |
| 事实型 | 具体数字、费率、结算周期、审核口径、内测规则 |
| 做法型 | 顺序、参数、工具组合、某个必须做在前面的小动作 |
| 认知型 | 把一件事重新定义，听完会觉得"原来是这样" |
| 门槛型 | 谁有资格、怎么拿到资格、什么条件会被拒 |
| 关系型 | 谁对接谁、哪个群或渠道能直接找到人（只给使用者本人，不写进对外内容） |

**明确不算**：通用建议（要坚持、要利他）、引流钩子、公开文档能查到的、只有结果没有过程的炫耀、已经过时的规则、无法验证的断言。

判据和反例见 [references/gap-criteria.md](./references/gap-criteria.md)。

## 三步流程

### 1. 定范围
确认主题关键词和时间窗（默认近 90 天）。别的不用问。

### 2. 取帖并读全文（只用 scys MCP，绝不抓站）

| 想找什么 | 用什么 |
| --- | --- |
| 精华区按关键词 | `contentSearch(pageScene="good", keyword=…, orderBy="gmt_digested")` |
| 精华且热门（质量最高） | `searchTopic(isHot=true, isDigested=true, keyword=…)` |
| 最近被加精的 | `searchTopic(isDigested=true, orderBy="gmt_digested", gmtCreateStart=…)` |
| 中标作品（真跑通过的） | `contentSearch(pageScene="winBid", orderBy="gmt_win_bid")` |
| 航海手册里的 SOP 细节 | `activityManualSearch(keyword=…)` → `activityManualDetail` |
| 高手领航的实战答疑 | `activityPilotSearch(keyword=…)` |
| 群聊 / 公众号 / 推文精华 | `searchTrustedContent(…)` → `getTrustedContentSection` |
| 单帖全文 | `topicDetail(entityType, entityId)` |

- 搜索结果只有 100–220 字摘要，**摘要里出不了信息差**，候选帖必须读全文。
- `articleContentContainFeishuDoc` 为空只说明没取到飞书全文，不代表没正文。
- 一次最多深读 8–12 帖，宁少勿滥。

### 3. 捞出来，列清楚

读的时候只判断一件事：**这句话，是不是大部分人不知道？** 是 → 抄下来。

判断就靠三问，不需要额外去搜、去评论区对账：

1. 这是常识，还是只有干过的人才知道？常识直接跳过。
2. 有没有具体的东西（数字、规则、顺序、门槛）？只有情绪和口号的不算。
3. 现在还成不成立？明显过时的标一句"可能已过期"，但不用替使用者去核实。

按 [references/output-template.md](./references/output-template.md) 输出：一张清单 + 一句话点出最狠的那条 + 被排除的内容（附一句为什么排除，防止使用者以为漏了）。

若使用者本地私有配置指定了信息差沉淀库（如多维表格或本地索引），输出清单后按其私有配置的脚本或流程落库并去重；未配置时仅输出清单。

## 反编造

- 原话引用不改写；转述写"作者的意思是"。
- 作者没给数字，不替它补；没写时间，标注"原文未标时间"。
- 你的推断单独标明，不与作者结论混排。
- 这批帖里确实没有，就直说"没有"，并说明是哪一种情况（都是通用建议 / 都是广告 / 都过时了）。

## 隐私与边界

- 只通过 scys MCP 读站内数据，不抓站、不导出全文。
- 每次输出必须保留原帖链接，并在文末提醒使用者回原文阅读、点赞与互动，尊重原作者劳动，不做洗稿或替代阅读。
- 关系型和私群内容只给使用者本人，不写进对外内容。
- 引用公开帖保留出处；付费内容只留关键句，不整段搬运。
- 对外发布前，涉及他人的数字和身份先脱敏。