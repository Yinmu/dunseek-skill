#!/usr/bin/env python3
"""Validate dunseek-cover-skill structure and optionally mirror it to .agents/skills/dunseek-cover/.

Pure Python standard library only.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import sys

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_SKILL_NAME = "dunseek-cover"
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".xlsx", ".xls", ".zip", ".tar", ".gz"}
IGNORE_COPY_NAMES = {".git", "__pycache__", ".DS_Store", ".pytest_cache", ".venv"}

REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "LICENSE",
    "agents/openai.yaml",
    "references/visual-grammar.md",
    "references/platform-specs.md",
    "references/prompt-templates.md",
    "scripts/compose_cover.py",
    "scripts/test_cover.py",
    "scripts/validate_skill.py",
]


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, ["SKILL.md is missing valid YAML frontmatter delimited by ---"]

    meta: dict[str, str] = {}
    for raw_line in match.group(1).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")

    name = meta.get("name", "")
    desc = meta.get("description", "")
    if name != EXPECTED_SKILL_NAME:
        errors.append(f"Frontmatter 'name' must be '{EXPECTED_SKILL_NAME}', got '{name}'")
    if not desc:
        errors.append("Frontmatter 'description' must be non-empty")
    elif len(desc) > 1024:
        errors.append(f"Frontmatter 'description' too long ({len(desc)} > 1024 chars)")
    if "<" in desc or ">" in desc:
        errors.append("Frontmatter 'description' cannot contain XML angle brackets (< or >)")
    return meta, errors


def check_markdown_links(md_path: Path) -> list[str]:
    errors: list[str] = []
    content = md_path.read_text(encoding="utf-8")
    for raw_target in MD_LINK_RE.findall(content):
        target = raw_target.strip().split()[0]
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        clean_target = target.split("#", 1)[0]
        resolved = (md_path.parent / clean_target).resolve()
        if not resolved.exists():
            errors.append(f"Broken relative link in {md_path.name}: '{raw_target}' -> {resolved}")
    return errors


def check_openai_yaml(yaml_path: Path) -> list[str]:
    errors: list[str] = []
    text = yaml_path.read_text(encoding="utf-8")
    for required_key in ("display_name:", "short_description:", "default_prompt:", "allow_implicit_invocation:"):
        if required_key not in text:
            errors.append(f"{yaml_path} is missing required key '{required_key}'")
    return errors


TEXT_SCAN_SUFFIXES = {".md", ".py", ".yaml", ".yml", ".json", ".txt", ".toml", ".sh"}
PRIVATE_LEAK_PATTERNS = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "hardcoded macOS user path (/Users/...)"),
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "hardcoded Linux user path (/home/...)"),
    (re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"), "hardcoded Windows user path"),
    (re.compile(r"https?://[a-z0-9-]+\.feishu\.cn/base/[A-Za-z0-9]+"), "hardcoded Feishu Bitable URL"),
    (re.compile(r"--base-token\s+(?!<)[A-Za-z0-9]{16,}"), "hardcoded Feishu base token"),
    (re.compile(r"本工作区为.+本人账号服务"), "personal account lock leaked into public skill"),
]


def check_public_privacy(skill_root: Path = SKILL_ROOT) -> list[str]:
    """Ensure no hardcoded local machine paths, private tokens, or personal locks appear in the public skill."""
    errors: list[str] = []
    self_path = Path(__file__).resolve()
    for item in skill_root.rglob("*"):
        if any(part in IGNORE_COPY_NAMES for part in item.parts) or item.is_symlink() or not item.is_file():
            continue
        if item.resolve() == self_path or item.suffix.lower() not in TEXT_SCAN_SUFFIXES:
            continue
        text = item.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern, label in PRIVATE_LEAK_PATTERNS:
                if pattern.search(line):
                    errors.append(f"{item.relative_to(skill_root)}:{lineno}: {label}")
    return errors


def validate(skill_root: Path = SKILL_ROOT) -> tuple[bool, list[str], dict[str, str]]:
    errors: list[str] = []

    for rel in REQUIRED_FILES:
        if not (skill_root / rel).exists():
            errors.append(f"Missing required skill file: {rel}")

    if not (skill_root / "SKILL.md").exists():
        return False, errors, {}

    skill_text = (skill_root / "SKILL.md").read_text(encoding="utf-8")
    meta, fm_errors = parse_frontmatter(skill_text)
    errors.extend(fm_errors)

    for md_file in [skill_root / "SKILL.md", skill_root / "README.md", *(skill_root / "references").glob("*.md")]:
        if md_file.exists():
            errors.extend(check_markdown_links(md_file))

    yaml_path = skill_root / "agents/openai.yaml"
    if yaml_path.exists():
        errors.extend(check_openai_yaml(yaml_path))

    for p in skill_root.rglob("*"):
        if any(part in IGNORE_COPY_NAMES for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append(f"Forbidden heavy binary artifact inside skill directory: {p}")

    errors.extend(check_public_privacy(skill_root))
    return len(errors) == 0, errors, meta


def sync_workspace(skill_root: Path = SKILL_ROOT, mirror_dir: Path | None = None) -> Path:
    workspace_root = skill_root.parent
    target_dir = mirror_dir or (workspace_root / ".agents" / "skills" / EXPECTED_SKILL_NAME)
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = target_dir.parent / f".tmp-{EXPECTED_SKILL_NAME}-staging"
    backup_dir = target_dir.parent / f".tmp-{EXPECTED_SKILL_NAME}-backup"

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    shutil.copytree(
        skill_root,
        staging_dir,
        ignore=shutil.ignore_patterns(*IGNORE_COPY_NAMES),
    )

    moved_old = False
    try:
        if target_dir.exists():
            target_dir.rename(backup_dir)
            moved_old = True
        staging_dir.rename(target_dir)
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        if moved_old and backup_dir.exists() and not target_dir.exists():
            backup_dir.rename(target_dir)
        raise
    else:
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
    return target_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate dunseek-cover-skill package")
    parser.add_argument(
        "--sync-workspace",
        action="store_true",
        help="Copy validated skill to ../.agents/skills/dunseek-cover/",
    )
    args = parser.parse_args()

    ok, errors, meta = validate(SKILL_ROOT)
    if not ok:
        print("Validation FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"Validation PASSED: name='{meta.get('name')}', files={len(REQUIRED_FILES)}.")
    if args.sync_workspace:
        mirror = sync_workspace(SKILL_ROOT)
        print(f"Workspace mirror synced -> {mirror}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
