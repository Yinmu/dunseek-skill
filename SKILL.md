---
name: dunseek
description: Orchestrator hub of the Dunseek suite — one entry point that routes to five sub-skills: empirical security/privacy auditing of AI tools (dunseek-audit), information-gap indexing for experienced practitioners overwhelmed by 生财 posts via scys MCP with verbatim quotes and original post links reminding readers to return and interact (dunseek-gap), WeChat/X/Xiaohongshu cover production (dunseek-cover), deep AI self-media writing v2.0 with 4-dimension evidence briefs, 3-question author interviews, noise-free clean long-form, and 3-perspective red-team blind review (dunseek-content), and narrated short video production via Google Flow CLI and Colab GPU with character consistency, Gemini TTS, and faster-whisper subtitles (dunseek-colabflow). Use when a task spans multiple steps or when unsure which Dunseek sub-skill applies.
---

# Dunseek — 整合包总入口

一个入口，五个子能力：**查真伪（audit）· 挖信息差（gap）· 写成文（content）· 出封面（cover）· 做短片（colabflow）**。这套工作流的用途是把"重度实测"和一手细节变成可复核的长文、短片与可复用的作品，而不是搬运资讯。

## 先选子 Skill

| 你真正要做的事 | 走哪个 | 目录 |
| --- | --- | --- |
| 判断一款 AI 工具 / 桌面应用 / MCP / 第三方 Skill 会不会偷偷上报、读凭证、升级后改口 | `dunseek-audit` | `skills/dunseek-audit/SKILL.md` |
| 帖太多看不过来，给熟手从生财精华/中标/航海手册/高手领航/群聊精华里捞高手「细节绝活」信息差索引（附原话与原帖链接，需生财 MCP） | `dunseek-gap` | `skills/dunseek-gap/SKILL.md` |
| 选题、起标题、写公众号深度长文（v2.0 四维证据包 + 体感三问 + 素净排版 + 三视角红队盲审）、一稿三发 | `dunseek-content` | `skills/dunseek-content/SKILL.md` |
| 出封面：公众号 2.35:1、X 16:9、小红书 3:4 | `dunseek-cover` | `skills/dunseek-cover/SKILL.md` |
| 利用 Google AI Pro 的 Flow 与 Colab 额度全链路制作角色一致、Gemini TTS 自然配音、毫秒级对齐中文字幕的短片 | `dunseek-colabflow` | `skills/dunseek-colabflow/SKILL.md` |

只有一件事时，直接读对应子 Skill，不要绕过它自己发挥。

## 两件以上时的顺序

需要从生财站内找细节线索时，先跑 `gap`（只作索引、不洗稿，且私群/关系型信息不写进对外稿）或先跑 `audit` 取一手实测证据 → 再走 `content` 写稿 → 最后走 `cover` 出封面：

1. **先 gap / audit**：用 `gap` 发现信息差线索后务必回原帖细读核验，或用 `audit` 拿到真实实测证据（哪个版本、命中什么、发到哪）。
2. **再 content**：先凑齐四维证据包与作者体感三问，按六维深写与素净排版出初稿，再过三视角红队盲审修订。
3. **最后 cover**：文案定稿后再出封面，避免标题改动导致返工。

## 三条共用铁律

1. **不编测**：没有实测数据的结论不写。只做过一部分就写"只测了这部分"。
2. **公开与对内分开**：这一层只放通用规则；个人定位、账号数据、本机路径、私有素材放私有层，不进这个包。
3. **写给小白的实测读者**：讲人话，不用技术缩写堆砌；结论在前，证据在后。

## 边界

- 不做纯资讯搬运，不做程序员源码教学。
- 涉及对外发布、投稿、发消息的动作，先交给使用者自己确认再执行。