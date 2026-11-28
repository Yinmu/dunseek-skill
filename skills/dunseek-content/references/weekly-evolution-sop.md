# 每周自动化扫描与 Dunseek Content Skill 自我进化 SOP

本文件规定每周自动巡检 AI 自媒体生态、更新底座资料库与同步进化 `dunseek-content-skill` 的标准流程（由定时任务或人工主动执行）。

## 1. 执行范围与周期

- **执行频率**：每周一 `09:00`（支持随时手动触发）
- **回顾窗口**：默认扫描最近 7–14 天的新增发文与新晋爆款纯个人博主
- **工作目录**：父级知识库 `<KB_WORKSPACE_DIR>` 与独立 Skill 仓库 `<KB_WORKSPACE_DIR>/dunseek-content-skill`

## 2. 六步标准化进化流水线

### Step 1：增量抓取现有 221 位博主最新内容
```bash
uv run python scripts/sync_feeds.py --limit 6
```
若需补充近 7 天行业突发事件与新晋跑出的纯个人 AI 博主（尤其是独立开发、AI 编程/Skill、小红书多模态黑马）：
- 检索 X、小红书、微信公众号近 7 天新锐纯个人高赞作者；
- 若发现优质新个人博主，补充录入 `data/creators.json`（务必核实其 `entity_type` 为纯个人自媒体博主，严禁混入模型厂官号或机构号）。

### Step 2：重建本地多端知识库并校验完整性
```bash
uv run python scripts/build_kb.py
uv run python scripts/analyze_solo_creators.py
uv run python scripts/verify_kb.py
```
确认本地知识库索引（SQLite FTS5）、Markdown Vault、表格导出与离线工作台均无报错。

### Step 3：同步飞书线上多维表格与研究文档（可选，须用户明确确认）
如用户明确授权同步飞书多维表格，将 `<FEISHU_BASE_TOKEN>` 替换为你自己的多维表格 token：
```bash
uv run python scripts/publish_feishu_lark_cli.py --base-token <FEISHU_BASE_TOKEN>
uv run python scripts/sync_solo_analysis_to_feishu.py
```

### Step 4：运行 Dunseek Content Skill 周度扫描并更新索引
```bash
uv run python dunseek-content-skill/scripts/weekly_scan.py --regenerate-index --days 14
```
脚本将自动：
1. 重测全库 133+ 纯个人博主的标题特征分布（第一人称比例、交付物比例、PR体比例、字数中位数、单段中位数）与发布时间窗；
2. 重新生成最新的 [top-creators-index.md](./top-creators-index.md)；
3. 输出过去 14 天各赛道高热选题、高频关键词与新增发现简报。

### Step 5：按实证变化迭代 Skill 规则（不空改）
只有当观测数据发生真实显著变化时，才微调方法论文档：
- 若某类新交付物词（如新出现的框架/工具形态）出现频率上升，补充进 [title-formulas.md](./title-formulas.md)；
- 若发现更优的平台新玩法或结构模式，增补进 [platform-flywheel.md](./platform-flywheel.md) 或 [structure-and-rhythm.md](./structure-and-rhythm.md)；
- 无论是否调整规则，每次周度巡检均必须在 [weekly-changelog.md](./weekly-changelog.md) 追加一条带日期、样本基数与核心发现的记录。

### Step 6：校验、同步工作区 Skill 并推送 GitHub
```bash
uv run python dunseek-content-skill/scripts/validate_skill.py --sync-workspace
```
校验通过后，在 `dunseek-content-skill/` 内提交清晰 commit（例如 `chore(weekly): sync YYYY-MM-DD AI creator scan and index`）并 `git push origin main`。

## 3. 安全边界（不可逾越）
- 严禁将 `data/ai_media_kb.db`、`.xlsx`、`AI自媒体资料库_一键打开.html` 等大体积二进制文件提交进 `dunseek-content-skill`；
- 严禁虚构不存在的文章标题、阅读量、作者数据；若某周抓取出错或无新增，如实记录原因即可。
