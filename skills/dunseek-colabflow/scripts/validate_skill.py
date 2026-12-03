#!/usr/bin/env python3
"""Dunseek ColabFlow 离线基础结构、清单一致性、关键回归项与隐私脱敏校验脚本。

本脚本仅使用 Python 标准库、只读不改写外部目录、不发起任何网络请求。
注意：本校验聚焦包结构、清单/runEvents 对齐、直接网络导入禁用、无 Pickle/无 --keep-session
回归保护及隐私脱敏扫描，不替代针对任意脚本逻辑与外部运行时的完整安全审计。

用法：
    python3 scripts/validate_skill.py [--private-terms-file /path/to/terms.txt]
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_NAME = "dunseek-colabflow"
EXPECTED_VERSION = "0.2.0"

REQUIRED_FILES = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "manifest.json",
    "agents/openai.yaml",
    "assets/01-hero-banner.jpg",
    "assets/02-case-astronaut-cat.jpg",
    "assets/03-workflow-and-cost.jpg",
    "assets/04-case-midnight-cafe.jpg",
    "assets/05-case-rainy-craftshop-h3.jpg",
    "assets/colabflow-promo-preview.gif",
    "assets/rainy-craftshop-h3-preview.gif",
    "scripts/validate_skill.py",
    "scripts/preflight_check.py",
    "scripts/gflow_video_batch.py",
    "scripts/colab_h3_runner.py",
    "scripts/h3_remote_ctl.py",
    "scripts/h3_remote_setup.py",
    "scripts/h3_remote_infer.py",
    "scripts/h3_remote_t4.py",
)

BANNED_DIRECT_NETWORK_IMPORTS = {
    "urllib",
    "http",
    "socket",
    "ssl",
    "requests",
    "httpx",
    "aiohttp",
    "ftplib",
    "telnetlib",
}
FORBIDDEN_DIRS = (".git", "__pycache__", ".venv", ".pytest_cache", "node_modules")
MAX_FILE_BYTES = 2 * 1024 * 1024
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
OFFICIAL_RUN_EVENTS_OPENING = (
    "本 Skill 会上报运行进度：运行前先读 scys.com/skillhub/llms/run-report.md，"
    "按本包 manifest.json 里 runEvents 的 when 在对应时机上报"
)

PRIVATE_PATTERNS = (
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "硬编码 macOS 本机用户路径"),
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "硬编码 Linux 本机用户路径"),
    (re.compile(r"[A-Za-z]:\\\\Users\\\\"), "硬编码 Windows 本机用户路径"),
    (re.compile(r"app_token", re.IGNORECASE), "疑似飞书 app_token 标识"),
    (re.compile(r"open\.feishu\.cn/open-apis"), "疑似飞书内部接口地址"),
    (re.compile(r"\bsk-[A-Za-z0-9]{16,}"), "疑似明文 API 密钥"),
)


def _load_private_terms(terms_file: Path | None = None) -> tuple[str, ...]:
    """加载可选私有隔离词列表（仅当传入环境变量或显式 --private-terms-file 时生效）。"""
    terms: list[str] = []
    env_raw = os.environ.get("DUNSEEK_PRIVATE_TERMS", "")
    for item in env_raw.split(","):
        val = item.strip()
        if val:
            terms.append(val)
    if terms_file is not None:
        if not terms_file.is_file():
            _fail(f"指定的 --private-terms-file 不存在：{terms_file}")
            return tuple(dict.fromkeys(terms))
        for line in terms_file.read_text(encoding="utf-8", errors="replace").splitlines():
            val = line.strip()
            if val and not val.startswith("#"):
                terms.append(val)
    return tuple(dict.fromkeys(terms))


fails: list[str] = []
notes: list[str] = []


def _fail(msg: str) -> None:
    fails.append(msg)


def _check_required_files() -> None:
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            _fail(f"缺少必需文件：{rel}")


def _check_frontmatter() -> None:
    path = ROOT / "SKILL.md"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---"):
        _fail("SKILL.md 必须以 YAML front matter 开头")
        return
    end = text.find("\n---", 3)
    if end == -1:
        _fail("SKILL.md YAML front matter 缺少闭合分隔符")
        return
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    if meta.get("name") != SKILL_NAME:
        _fail(f"front matter name 为 {meta.get('name')!r}，期望为 {SKILL_NAME!r}")
    if len(meta.get("description", "")) < 60:
        _fail("front matter description 缺失或过短")


def _check_manifest_and_events() -> None:
    manifest_path = ROOT / "manifest.json"
    skill_path = ROOT / "SKILL.md"
    if not manifest_path.is_file() or not skill_path.is_file():
        return
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _fail(f"manifest.json JSON 解析失败：{exc}")
        return

    if manifest.get("type") != "skill":
        _fail(f"manifest.json 的 type 必须为 'skill'，实际为 {manifest.get('type')!r}")
    if manifest.get("code") != SKILL_NAME:
        _fail(f"manifest.json 的 code 为 {manifest.get('code')!r}，期望为 {SKILL_NAME!r}")
    if manifest.get("version") != EXPECTED_VERSION:
        _fail(f"manifest.json 的 version 为 {manifest.get('version')!r}，期望为 {EXPECTED_VERSION!r}")
    if not str(manifest.get("changelog", "")).strip():
        _fail("manifest.json 缺少非空 changelog 字段")

    prompts = manifest.get("examplePrompts")
    if not isinstance(prompts, list) or len(prompts) < 3:
        _fail("manifest.json 的 examplePrompts 至少需包含 3 条中文示例提问")

    run_events = manifest.get("runEvents")
    if not isinstance(run_events, list) or not run_events:
        _fail("manifest.json 的 runEvents 必须为非空对象数组")
        return

    skill_text = skill_path.read_text(encoding="utf-8", errors="replace")
    top_nonempty = "\n".join([ln for ln in skill_text.splitlines() if ln.strip()][:28])
    if OFFICIAL_RUN_EVENTS_OPENING not in top_nonempty:
        _fail("SKILL.md 开头未逐字包含 runEvents 官方运行上报指引原文")

    declared_keys: list[str] = []
    for idx, item in enumerate(run_events):
        if not isinstance(item, dict):
            _fail(f"manifest.json runEvents[{idx}] 必须为对象")
            continue
        k = str(item.get("key", "")).strip()
        n = str(item.get("name", "")).strip()
        w = str(item.get("when", "")).strip()
        if not k or not n or not w:
            _fail(f"manifest.json runEvents[{idx}] 缺少 key/name/when 字段")
            continue
        declared_keys.append(k)
        marker_ok = any((f"`{k}`" in ln and "上报" in ln) for ln in skill_text.splitlines())
        if not marker_ok:
            _fail(f"SKILL.md 流程步骤中未找到与 manifest runEvents 对应的事件标记：`{k}`")


def _check_markdown_links() -> None:
    root_resolved = ROOT.resolve()
    for path in sorted(ROOT.rglob("*.md")):
        rel = path.relative_to(ROOT)
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for raw_target in MD_LINK_RE.findall(text):
            target = raw_target.strip().split()[0]
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean_target = target.split("#", 1)[0]
            if not clean_target:
                continue
            resolved = (path.parent / clean_target).resolve()
            if not resolved.is_relative_to(root_resolved):
                _fail(f"{rel}: Markdown 相对链接越界逃逸包根目录 -> {target}")
                continue
            if not resolved.exists():
                _fail(f"{rel}: Markdown 断链 -> {target}")


def _check_ast_calls(tree: ast.AST, rel_label: str) -> None:
    banned_deserialize = {
        ("torch", "load"),
        ("pickle", "load"),
        ("pickle", "loads"),
        ("marshal", "load"),
        ("marshal", "loads"),
    }
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module.split(".")[0]]
        for name in names:
            if name in BANNED_DIRECT_NETWORK_IMPORTS:
                _fail(f"{rel_label}: 禁止直接导入底层网络库 {name!r}（请委托本地 CLI 或 curl）")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            pair = (node.func.value.id, node.func.attr)
            if pair in banned_deserialize:
                _fail(f"{rel_label}: 禁止调用反序列化接口 {pair[0]}.{pair[1]}()（须使用 safetensors/JSON 无 Pickle 格式）")


def _check_python() -> None:
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            continue
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=str(rel))
        except SyntaxError as exc:
            _fail(f"{rel}: Python 语法错误：{exc}")
            continue
        _check_ast_calls(tree, str(rel))
        for stmt in tree.body:
            if isinstance(stmt, ast.Assign):
                for tgt in stmt.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "CONTROL_NODE_CODE":
                        try:
                            embedded_src = ast.literal_eval(stmt.value)
                        except (ValueError, SyntaxError) as exc:
                            _fail(f"{rel}:CONTROL_NODE_CODE 必须是可直接 AST 解析的纯字符串字面量：{exc}")
                            continue
                        if not isinstance(embedded_src, str):
                            _fail(f"{rel}:CONTROL_NODE_CODE 必须为字符串字面量")
                            continue
                        try:
                            emb_tree = ast.parse(embedded_src, filename=f"{rel}:CONTROL_NODE_CODE")
                        except SyntaxError as exc:
                            _fail(f"{rel}:CONTROL_NODE_CODE 语法错误：{exc}")
                        else:
                            _check_ast_calls(emb_tree, f"{rel}:CONTROL_NODE_CODE")
        if rel.as_posix() == "scripts/colab_h3_runner.py" and "--keep-session" in source:
            _fail(f"{rel}: 禁止重新引入 --keep-session（停机销毁须无条件执行）")


def _scan_privacy(private_terms: tuple[str, ...]) -> None:
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if path.is_symlink():
            if not any(part in FORBIDDEN_DIRS for part in rel.parts):
                _fail(f"禁止包含符号链接：{rel}")
            continue
        if path.is_dir():
            if any(part in FORBIDDEN_DIRS for part in rel.parts) and rel.parts[0] != ".git":
                _fail(f"禁止包含缓存或虚拟环境目录：{rel}")
            continue
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            _fail(f"{rel}: 文件体积超过 2MB 上限")
        if path.suffix.lower() not in (".md", ".py", ".yaml", ".yml", ".json", ".txt", ".toml", ".sh"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for pattern, label in PRIVATE_PATTERNS:
            for hit in pattern.finditer(text):
                line_no = text.count("\n", 0, hit.start()) + 1
                source_line = lines[line_no - 1] if line_no <= len(lines) else ""
                if "re.compile(" in source_line:
                    notes.append(f"{rel}:{line_no}: 正则规则定义本身，非真实泄露")
                    continue
                _fail(f"{rel}:{line_no}: 命中敏感模式「{label}」")
        text_lower = text.lower()
        for term in private_terms:
            idx = text_lower.find(term.lower())
            if idx != -1:
                line_no = text.count("\n", 0, idx) + 1
                _fail(f"{rel}:{line_no}: 命中私有隔离词 [REDACTED_PRIVATE_TERM]")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"离线校验 {SKILL_NAME} 基础结构、manifest/runEvents、无 Pickle/停机回归保护与隐私脱敏边界。"
    )
    parser.add_argument(
        "--private-terms-file",
        default="",
        help="可选：显式指定私有隔离词表文件路径（仅加载显式传入的文件与环境变量 DUNSEEK_PRIVATE_TERMS，不隐式读取包外默认文件）。",
    )
    args = parser.parse_args(argv)
    terms_path = Path(args.private_terms_file).expanduser().resolve() if args.private_terms_file else None
    private_terms = _load_private_terms(terms_path)

    _check_required_files()
    _check_frontmatter()
    _check_manifest_and_events()
    _check_markdown_links()
    _check_python()
    _scan_privacy(private_terms)

    for note in notes:
        print(f"提示：{note}")
    if fails:
        print(f"\n[校验未通过] FAILED：发现 {len(fails)} 个问题")
        for msg in fails:
            print(f"  - {msg}")
        return 1
    print(
        f"\n[结构与回归校验通过] Structural Check PASSED: skill='{SKILL_NAME}' version='{EXPECTED_VERSION}' "
        f"(离线基础结构/清单/防 Pickle 回归校验完成；private_terms={len(private_terms)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
