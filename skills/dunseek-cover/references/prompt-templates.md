# 纯视觉（Zero-Text）底图提示词模板库

> 使用原则：以下提示词**严禁生成任何文字**（`no text, no letters, no numbers, no logos, no watermarks`），专门用于生成材质克制、负空间干净的底图，随后交给 `scripts/compose_cover.py` 完成清晰排版。

---

## 原型 A：黑盒切面 · 安全/审计/拆包类（Dark Editorial + Safety Crimson）

适用：安全评测、隐私抓包、Agent 工具深扒、逆向剖析。

```text
Ultra-wide minimal industrial tech studio photography for a 2.35:1 header background.
Deep matte obsidian-carbon studio void (#06080d) fading cleanly into dark architectural floor.
LEFT HALF (x: 0 to 52%): completely empty quiet dark obsidian negative space with ultra-faint architectural floor contact gradient, zero objects, reserved for editorial typography.
RIGHT HALF (x: 54% to 94%): ONE singular sculptural object — a precision-machined smoked-glass and brushed anodized titanium cube monolith resting cleanly on the matte dark surface. A razor-thin horizontal glowing crimson-orange (#ff4526) optical laser scanning plane slices crisply through the middle of the translucent monolith, illuminating fine monochrome silver internal circuit layers and ONE single subtle crimson data trace inside the dark glass.
Dieter Rams / Braun / Linear art direction. Restrained specular rim light, crisp studio reflections, subtle micro-grain. NO rainbow RGB glare, NO multiple floating icons, NO shields, NO coins, NO text, NO letters, NO numbers, NO watermarks.
```

---

## 原型 B：分层玻璃架构 · 方法论/工作流/Skill 体系（Light Swiss Editorial）

适用：工作流搭建、知识库架构、Skill 体系拆解、系统方法论。

```text
Ultra-wide clean Swiss editorial 3D product photography for a 2.35:1 header background.
Soft warm-cool off-white architectural studio paper surface (#f5f7fa), generous quiet empty space on the entire LEFT HALF (x: 0 to 52%) for typography.
RIGHT HALF (x: 55% to 92%): ONE cohesive stack of 5 ultra-thin frosted glass precision architectural plates floating vertically in crisp isometric perspective, joined by a delicate vertical alignment pin with tiny subtle coral-orange (#ff4526) and teal (#14b8a6) edge refractions. Minimalist gallery lighting, soft natural contact shadows, zero clutter, zero icons, NO text, NO letters, NO numbers, NO labels, NO watermarks.
```

---

## 原型 C：极简冷钛棱镜 · 对比评测/基准测试（Cool Mono）

适用：多模型横评、性能测试、硬件/算力/订阅性价比对比。

```text
Ultra-wide minimalist architectural tech photography on matte charcoal-slate background (#0a0d14), ratio 2.35:1.
LEFT HALF completely empty quiet matte charcoal void for clean typography.
RIGHT HALF: ONE precision-milled matte black aluminum and cool-ice glass prism caliper splitting a single sharp cool-cyan (#38bdf8) light beam cleanly into two measured hairline planes on a subtle dark technical surface. High-end Apple Keynote industrial studio finish, crisp shadows, zero noise, NO charts, NO UI cards, NO text, NO letters, NO numbers, NO watermarks.
```

---

## 原型 D：小红书竖版（3:4）下半区主体模板

适用：把同选题改写成小红书首图时，将主体下沉到底部 50%：

```text
Vertical 3:4 minimalist Swiss editorial industrial photography on deep matte obsidian background (#06080d).
TOP 48% of canvas: completely empty quiet matte dark void reserved for bold Chinese typography.
BOTTOM 48% of canvas: ONE precision-machined smoked-glass monolith cleanly sliced by a single thin crimson-orange (#ff4526) laser plane exposing delicate internal circuit trace geometry, soft dark floor reflection. Clean gallery lighting, NO floating icons, NO text, NO letters, NO numbers, NO watermarks.
```
