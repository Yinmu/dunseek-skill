# 各平台封面像素规格、安全区与归档标准

## 1. 平台画布与安全区规格

| Preset (`--ratio`) | 适用平台 | 画布分辨率 | 宽高比 | 文字安全区（`text_max_x` / 高度） | 视觉主体建议落点 |
| --- | --- | --- | --- | --- | --- |
| `wechat`（默认） | 微信公众号头条大图 | **`2256 × 960` px** | `2.35 : 1` | 左起 `x: 112 .. 1150`（右侧保留 1100 px 给主体） | 右侧 `x: 1200 .. 2160` |
| `x` | X (Twitter) 长文头图 / 推文卡片 | **`1600 × 900` px** | `16 : 9` | 左起 `x: 96 .. 860` | 右侧 `x: 900 .. 1520` |
| `xhs` | 小红书竖版首图封面 | **`1200 × 1600` px** | `3 : 4` | 上方 `x: 90 .. 1110`, `y: 120 .. 680` | 下半区 `y: 720 .. 1500` |

## 2. 字体降级栈（无依赖自动匹配系统字体）

`scripts/compose_cover.py` 按以下优先级自动寻找字体（支持传 `--font-black` / `--font-sans` 覆盖）：

1. **超黑主大字**：`Noto Sans SC Black`（含 `/tmp/*/noto.ttf` 缓存或系统字体目录）→ `PingFang.ttc` Heavy/Semibold → `Hiragino Sans GB` W6 → `Arial Unicode MS`
2. **中粗情境行 / 副标题**：`PingFang.ttc` Semibold / Regular → `Hiragino Sans GB` W3/W6 → `STHeiti`
3. **等宽 Eyebrow 角标**：`Menlo.ttc` → `SFNSMono.ttf` → `Courier New`

## 3. 通用归档与可选 Frontmatter 规范

- 默认输出目录：`<文章目录>/images/` 或 `<项目目录>/assets/covers/`（若当前工作区另有私有归档目录约定，优先遵守工作区配置）
- 命名建议：`<文章主题简写>-cover-235.png`（公众号）或 `<文章主题简写>-X-16x9.png`（X）
- 若文章使用 Markdown YAML Frontmatter，可按需挂载：

```yaml
---
title: 文章标题
author: <作者名>
status: 成稿
created: YYYY-MM-DD
cover: <封面相对路径>
tags:
  - AI工具
---
```
