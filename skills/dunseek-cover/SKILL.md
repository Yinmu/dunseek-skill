---
name: dunseek-cover
description: Visual cover-production sub-skill of the Dunseek content suite. Generates viral X and WeChat tech editorial covers (2.35:1 WeChat 2256x960, 16:9 X 1600x900, 3:4 Xiaohongshu 1200x1600) via a two-stage pipeline: text-free industrial/Swiss-editorial artwork followed by deterministic OS/Noto typography compositing and 450px mobile thumbnail verification. Use whenever designing or regenerating an AI article cover, WeChat 2.35:1 banner, X header, or Xiaohongshu cover card.
---

# Dunseek Cover — 极简科技编辑风封面生产引擎

> **全家桶分工**：本 Skill 是 `dunseek` 内容创作体系下的**视觉封面专精子引擎**，与负责选题、标题、45 字短段写作的 `$dunseek-content` 以及负责安全实测的 `$dunseek-audit` 并列配合，可通过 `$dunseek-cover` 直接调用。

核心设计哲学：**不让生图模型画中文字，也不堆砌土味 3D 卡通小图标。用“单一强隐喻工业视觉底图 + 瑞士网格确定性字体排版 + 手机缩略图双检”，做出能直接在 X 和微信公众号信息流里让人停下来的高级封面。**

---

## 一、反土味硬红线（做封面先排除这 4 类廉价感）

1. **严禁悬浮图标拼盘**：同一张封面里不要同时出现 3–4 个互不相连的 3D 卡通盾牌、金币、紫色 macOS 窗口或点赞气泡，视觉重心必须收敛到 **1 个单一强隐喻实体**。
2. **严禁彩虹光污染**：拒绝多色荧光灯带与地面五颜六色镜面乱反光；每张封面只允许 **单色极简基底（暗炭黑或瑞士白）+ 1 个高反差战略强调色**（如安全橙红 `#FF4526` 或电青 `#22D3EE`）。
3. **严禁发光字阴影字**：主标题必须实色锐利、字偶距紧凑，不得加外发光霓虹光晕或厚重投影。
4. **严禁生图模型直出中文字**：生图模型只负责生成**零文字纯视觉底图**并留出排版负空间；所有中英文、角标、极细分割线必须通过 `scripts/compose_cover.py` 用本地 Noto / PingFang / Menlo 字体确定性合成。

---

## 二、标准六步生产工作流（SOP）

### 第 1 步：提炼“1 个视觉隐喻 + 2 行短标题”
- **核心视觉隐喻**：把抽象主题压成 1 个工业级物理隐喻（不要概念堆叠）。例：“只读安全审计 10 款黑盒工具” → 一只被极细红色激光切面剖开内部隐藏走线的烟熏玻璃黑盒。
- **两行短标题**（单行不超过 10 个中文等价宽度）：
  - **Eyebrow 等宽角标**：2–4 个英文词（如 `SECURITY AUDIT  //  10 AI TOOLS`）
  - **Line 1 情境/品牌引入**（3–8 字，中等粗细）：如 `T3 Code 暴雷后`
  - **Line 2 核心钩子大字**（6–9 字，超黑粗体）：如 `我扒了10款AI工具`
  - **Subtitle 一句话副题**（10–18 字）：如 `开源只读审计 Skill · 谁在背后偷传遥测？`

### 第 2 步：选定平台比例与美学预设
按目标平台读取 [platform-specs.md](./references/platform-specs.md) 与 [visual-grammar.md](./references/visual-grammar.md)：
- 公众号头条横图：`wechat`（`2256 × 960` px，严格 `2.35:1`）
- X / Twitter 长文头图：`x`（`1600 × 900` px，`16:9`）
- 小红书首图：`xhs`（`1200 × 1600` px，`3:4`）
- 预设主题：`dark-editorial`（暗夜炭黑 + `#FF4526` 安全橙红，默认首选）、`light-swiss`（瑞士浅灰白底 + `#111827` 深墨 + `#FF4526` 强调）、`cool-mono`（冷钛灰黑 + `#38BDF8` 冰蓝）。

### 第 3 步：生成“零文字”纯视觉底图
使用 [prompt-templates.md](./references/prompt-templates.md) 中对应原型，调用可用生图模型（Codex ImageGen / `image-generator` / Gemini / 等）生成高质感底图：
- 必须明确要求 **no text, no letters, no numbers, no logos, no watermarks**；
- 横版封面（`wechat` / `x`）把主体固定在画面 **右半区 46% 宽度内**，左半区保留安静纯黑或纯白负空间；竖版（`xhs`）把主体放在 **下半区 50% 高度内**，上方留出排字区。

### 第 4 步：执行 `scripts/compose_cover.py` 确定性排版
运行脚本将底图裁剪对齐画布，叠加瑞士角标十字线（`+`）、状态方点、等宽 Eyebrow、极细分割线与自动缩放防越界的两行主标题：

```bash
uv run --offline --no-project --with pillow python scripts/compose_cover.py \
  --bg /path/to/clean-artwork.png \
  --out /path/to/output-cover-235.png \
  --ratio wechat \
  --theme dark-editorial \
  --eyebrow "SECURITY AUDIT  //  10 AI TOOLS" \
  --line1 "T3 Code 暴雷后" \
  --line2 "我扒了10款AI工具" \
  --subtitle "开源只读审计 Skill · 谁在背后偷传遥测？" \
  --thumb-out /tmp/cover-thumb-450.png
```

- 脚本内置安全区断言：若标题偏长会自动微调字号，仍越界则直接报错退出，防止大字压住右侧主体。

### 第 5 步：双尺度视觉验收（高清原图 + 450px 缩略图）
**必须亲自读图验收**生成后的高清大图和 `--thumb-out` 缩略图，确认全部满足：
1. 缩略图下主标题依然锐利清晰，一眼能看懂主题；
2. 左侧文字边缘与右侧 3D 主体之间留有明确安全间距，零碰撞、零遮挡；
3. 像素尺寸与宽高比严格符合平台规格（`2256×960` / `1600×900` / `1200×1600`）。

### 第 6 步：归档输出与可选元数据挂载
- 将封面成品保存至用户指定的输出目录（默认建议 `<文章目录>/images/<文章主题>-cover-235.png` 或 `<项目目录>/assets/covers/`）；
- 若文章使用 Markdown YAML Frontmatter（如静态博客或本地笔记库），按需写入 `cover: <封面相对路径>`（若当前工作区另有私有归档目录或作者署名约定，优先遵守工作区配置）。
