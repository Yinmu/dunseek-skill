# Dunseek Skill Suite

一套可安装的 AI 工作流：**查真伪、挖信息差、写成文、出封面、做短片**。五个子 Skill 共享一层公开规则，相互之间按需调用。

- GitHub：`https://github.com/Yinmu/dunseek-skill`（主仓，收拢全部子 Skill）
- 协议：MIT

## 里面有什么

| 子 Skill | 一句话 | 典型触发 |
| --- | --- | --- |
| `dunseek-audit` | 只读安全与隐私审计 | 「这工具能不能信」「帮我扫一下这个 app」「升级改了什么」 |
| `dunseek-gap` | 熟手信息差阅读索引（需生财 MCP） | 「精华帖太多看不过来」「捞这篇里的细节绝活」「查近 90 天信息差」 |
| `dunseek-content` | 实测向自媒体写作 | 「帮我起标题」「写一篇实测长文」「一稿三发」 |
| `dunseek-cover` | 两段式极简科技风封面 | 「出公众号封面」「小红书封面」「X 头图」 |
| `dunseek-colabflow` | Flow 与 Colab 配音短片制作 | 「用 Flow 和 Colab 做一条配音短片」「角色一致多镜短片」 |
| `dunseek`（本包根目录） | 总入口，负责路由 | 一次要做多件事、或不确定该用哪个 |

## 安装

```bash
# 一次装齐
git clone https://github.com/Yinmu/dunseek-skill.git
cp -R dunseek-skill/skills/* ~/.agents/skills/
cp -R dunseek-skill ~/.agents/skills/dunseek   # 可选：要总入口再装这个
```

按客户端选路径：

- **Codex / Antigravity**：`~/.agents/skills/` 或工作区 `.agents/skills/`（每个子 Skill 自带 `agents/openai.yaml`）
- **Claude Code**：`~/.claude/skills/`
- **Cursor**：`.cursor/skills/`，或在规则里直接引用 `SKILL.md`

只要其中一个能力时，单独装对应子目录即可，各子 Skill 不互相依赖。

## 目录结构

```text
dunseek-skill/
├── SKILL.md                    # 总入口：路由 + 共用铁律
├── agents/openai.yaml          # Codex / Antigravity 元数据
├── skills/
│   ├── dunseek-audit/          # 只读审计：脚本 + 规则库 + 实测档案
│   ├── dunseek-content/        # 选题 / 标题 / 长文 / 一稿三发
│   ├── dunseek-cover/          # 封面两段式流水线 + 合成脚本
│   ├── dunseek-gap/            # 生财精华/中标/手册信息差阅读索引（需生财 MCP）
│   └── dunseek-colabflow/      # Flow + Colab 配音短片全链路制作
└── scripts/validate_package.py # 整包校验：结构、frontmatter、隐私泄露
```

每个子 Skill 目录都是独立可发布的单元，子目录里保留各自的 `README.md`、`LICENSE` 与验证脚本。

## 校验

```bash
python3 scripts/validate_package.py          # 整包结构与隐私检查（纯标准库）
python3 skills/dunseek-audit/scripts/test_audit.py
python3 skills/dunseek-cover/scripts/validate_skill.py
python3 skills/dunseek-content/scripts/validate_skill.py
python3 skills/dunseek-gap/scripts/validate_skill.py
python3 skills/dunseek-colabflow/scripts/validate_skill.py
```

## 公开层与私有层

这个仓库只放通用规则和可复用的脚本。个人定位、账号数据、本机路径、素材库留在使用者的私有层，由各自的本地配置提供；子 Skill 里不写死任何个人配置。

## 它们各自也能单独用

- `dunseek-audit`：`https://github.com/Yinmu/dunseek-audit-skill`
- `dunseek-content`：`https://github.com/Yinmu/dunseek-content-skill`
- `dunseek-gap`：已提交生财 SkillHub（`dunseek-gap`），依赖生财 MCP，随本包同步维护
- `dunseek-cover`：目前只随本包发布，没有单独的仓库
- `dunseek-colabflow`：`https://github.com/Yinmu/dunseek-colabflow-skill`（使用 `gflow-cli` 与 `google-colab-cli`）