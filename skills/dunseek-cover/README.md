# Dunseek Cover Skill

Dunseek 内容创作全家桶的**视觉封面专精子引擎**：把 X（Twitter）与微信公众号（卡兹克 / 歸藏风格）经过验证的极简科技编辑风封面制作流程，固化为“**纯视觉底图 + 系统字体确定性排版 + 缩略图验收**”标准流水线。

## 为什么做两段式生成？

1. 直接让文生图模型出中文字体，90% 概率出现笔画粘连、伪汉字或廉价霓虹发光感。
2. 直接把全部装饰堆进一张提示词，容易产出一堆悬浮 3D 卡通盾牌/金币拼盘，缺乏高级编辑质感。
3. 把**工业视觉隐喻（生图模型负责）**和**瑞士网格字体排版（确定性 Python 引擎负责）**拆开，既保留电影/产品摄影级材质，又能 100% 保证汉字锐利、安全区不越界、缩略图一眼可读。

## 目录结构

```text
dunseek-cover-skill/
├── .gitignore
├── LICENSE
├── README.md
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── visual-grammar.md        # 爆款科技封面设计文法与反土味红线
│   ├── platform-specs.md        # 公众号 2.35:1 / X 16:9 / 小红书 3:4 像素与安全区规范
│   └── prompt-templates.md      # 4 类高质感纯视觉（无文字）提示词模板
└── scripts/
    ├── compose_cover.py         # 确定性封面合成、瑞士角标、自动字号防碰撞与 450px 缩略图导出
    ├── test_cover.py            # 多比例/多主题/超长标题安全区自动化测试
    └── validate_skill.py        # 结构、相对链接检查与工作区镜像原子同步
```

## 快速安装与联动

- **与 `$dunseek-content` 联动**：写完长文与标题后，直接唤起 `$dunseek-cover` 输出对应平台封面。
- **同步到工作区**：

```bash
python3 scripts/validate_skill.py --sync-workspace
uv run --offline --no-project --with pillow python scripts/test_cover.py
```

## 快速合成命令

```bash
uv run --offline --no-project --with pillow python scripts/compose_cover.py \
  --bg /path/to/artwork.png \
  --out cover-235.png \
  --ratio wechat \
  --theme dark-editorial \
  --eyebrow "SECURITY AUDIT  //  10 AI TOOLS" \
  --line1 "T3 Code 暴雷后" \
  --line2 "我扒了10款AI工具" \
  --subtitle "开源只读审计 Skill · 谁在背后偷传遥测？" \
  --thumb-out /tmp/thumb-450.png
```

如暂无外部生图底图，可传入 `--solid-bg` 生成纯排版瑞士极简科技封面，适合快讯/方法论文章先出图后替换视觉主体。
