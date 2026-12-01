#!/usr/bin/env python3
"""Validate dunseek-content-skill structure and optionally mirror it to .agents/skills/dunseek-content/.

Uses Python standard library only. Checks YAML frontmatter, relative Markdown links,
OpenAI agent metadata, required files, absence of heavy binary blobs, and clean sync.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import sys

SKILL_ROOT = Path(__file__).resolve().parent.parent

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".xlsx", ".xls", ".zip", ".tar", ".gz"}
IGNORE_COPY_NAMES = {".git", "__pycache__", ".DS_Store", ".pytest_cache", ".venv"}

REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "LICENSE",
    "agents/openai.yaml",
    "examples/one-topic-three-platforms.md",
    "references/deep-research-and-brief.md",
    "references/depth-and-redteam.md",
    "references/creator-archetypes.md",
    "references/title-formulas.md",
    "references/structure-and-rhythm.md",
    "references/platform-flywheel.md",
    "references/top-creators-index.md",
    "references/weekly-evolution-sop.md",
    "references/weekly-changelog.md",
    "scripts/weekly_scan.py",
    "scripts/validate_skill.py",
]


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    """Parse minimal two-field YAML frontmatter from SKILL.md without PyYAML."""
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
    if not name or not re.fullmatch(r"[a-z0-9-]{1,64}", name):
        errors.append(f"Invalid frontmatter name '{name}': must match ^[a-z0-9-]{{1,64}}$")
    if not desc:
        errors.append("Frontmatter 'description' must be non-empty")
    elif len(desc) > 1024:
        errors.append(f"Frontmatter 'description' too long ({len(desc)} > 1024 chars)")
    if "<" in desc or ">" in desc:
        errors.append("Frontmatter 'description' cannot contain XML angle brackets (< or >)")
    return meta, errors


def check_markdown_links(md_path: Path) -> list[str]:
    """Verify every relative Markdown file link resolves inside SKILL_ROOT."""
    errors: list[str] = []
    content = md_path.read_text(encoding="utf-8")
    for raw_target in MD_LINK_RE.findall(content):
        target = raw_target.strip().split()[0]
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        clean_target = target.split("#", 1)[0]
        if not clean_target:
            continue
        resolved = (md_path.parent / clean_target).resolve()
        try:
            resolved.relative_to(SKILL_ROOT.resolve())
        except ValueError:
            errors.append(f"{md_path.relative_to(SKILL_ROOT)}: link escapes skill root -> {target}")
            continue
        if not resolved.exists():
            errors.append(f"{md_path.relative_to(SKILL_ROOT)}: broken link -> {target}")
    return errors


def check_openai_yaml(path: Path) -> list[str]:
    """Ensure Codex / Skills UI metadata keys exist in agents/openai.yaml."""
    if not path.is_file():
        return ["Missing agents/openai.yaml"]
    text = path.read_text(encoding="utf-8")
    required_keys = ["interface:", "display_name:", "short_description:", "default_prompt:", "policy:", "allow_implicit_invocation:"]
    missing = [k for k in required_keys if k not in text]
    return [f"agents/openai.yaml missing key: {k}" for k in missing]


TEXT_SCAN_SUFFIXES = {".md", ".py", ".yaml", ".yml", ".json", ".txt", ".toml", ".sh"}
PRIVATE_LEAK_PATTERNS = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "hardcoded macOS user path (/Users/...)"),
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "hardcoded Linux user path (/home/...)"),
    (re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"), "hardcoded Windows user path"),
    (re.compile(r"https?://[a-z0-9-]+\.feishu\.cn/base/[A-Za-z0-9]+"), "hardcoded Feishu Bitable URL"),
    (re.compile(r"--base-token\s+(?!<)[A-Za-z0-9]{16,}"), "hardcoded Feishu base token"),
    (re.compile(r"本工作区为.+本人账号服务"), "personal account lock leaked into public skill"),
]


def check_repo_hygiene() -> list[str]:
    """Reject accidental large files or binary datasets inside dunseek-content-skill."""
    errors: list[str] = []
    for item in SKILL_ROOT.rglob("*"):
        if ".git" in item.parts or "__pycache__" in item.parts:
            continue
        if not item.is_file():
            continue
        if item.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append(f"Forbidden binary/dataset file in skill repo: {item.relative_to(SKILL_ROOT)}")
        if item.stat().st_size > 512 * 1024:
            errors.append(f"Oversized file (>512KB) in skill repo: {item.relative_to(SKILL_ROOT)} ({item.stat().st_size} bytes)")
    return errors


def check_public_privacy() -> list[str]:
    """Ensure no hardcoded local machine paths, private tokens, or personal locks appear in the public skill."""
    errors: list[str] = []
    self_path = Path(__file__).resolve()
    for item in SKILL_ROOT.rglob("*"):
        if any(part in IGNORE_COPY_NAMES for part in item.parts) or item.is_symlink() or not item.is_file():
            continue
        if item.resolve() == self_path or item.suffix.lower() not in TEXT_SCAN_SUFFIXES:
            continue
        text = item.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern, label in PRIVATE_LEAK_PATTERNS:
                if pattern.search(line):
                    errors.append(f"{item.relative_to(SKILL_ROOT)}:{lineno}: {label}")
    return errors


def validate_skill() -> tuple[list[str], dict[str, str]]:
    """Run all structural, frontmatter, link, metadata, hygiene, and privacy checks."""
    errors: list[str] = []
    for rel in REQUIRED_FILES:
        file_path = SKILL_ROOT / rel
        if not file_path.is_file():
            errors.append(f"Missing required file: {rel}")
        elif file_path.stat().st_size == 0:
            errors.append(f"Empty required file: {rel}")

    skill_md = SKILL_ROOT / "SKILL.md"
    meta: dict[str, str] = {}
    if skill_md.is_file():
        meta, fm_errors = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        errors.extend(fm_errors)

    for md_file in SKILL_ROOT.rglob("*.md"):
        if ".git" in md_file.parts:
            continue
        errors.extend(check_markdown_links(md_file))

    errors.extend(check_openai_yaml(SKILL_ROOT / "agents" / "openai.yaml"))
    errors.extend(check_repo_hygiene())
    errors.extend(check_public_privacy())
    return errors, meta


ALLOWED_SYNC_PARENTS = ((".agents", "skills"), (".claude", "skills"), (".cursor", "skills"))


def _validate_sync_target(target_dir: Path, skill_name: str) -> None:
    """Refuse destructive sync targets outside standard skills mirror directories."""
    parts = target_dir.resolve().parts
    if len(parts) < 4 or parts[-1] != skill_name or parts[-3:-1] not in ALLOWED_SYNC_PARENTS:
        raise ValueError(
            f"Refusing unsafe sync target '{target_dir}': expected .../{{.agents|.claude|.cursor}}/skills/{skill_name}"
        )


def sync_workspace(target_dir: Path, skill_name: str = "dunseek-content") -> int:
    """Mirror clean dunseek-content-skill files into target_dir safely with staging & rollback."""
    _validate_sync_target(target_dir, skill_name)
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = target_dir.parent / f".{target_dir.name}.staging"
    backup = target_dir.parent / f".{target_dir.name}.backup"
    if staging.exists():
        shutil.rmtree(staging)
    if backup.exists():
        shutil.rmtree(backup)

    copied = 0
    try:
        staging.mkdir(parents=True, exist_ok=True)
        for src in SKILL_ROOT.rglob("*"):
            rel = src.relative_to(SKILL_ROOT)
            if any(part in IGNORE_COPY_NAMES or part.endswith(".pyc") for part in rel.parts):
                continue
            if src.is_symlink():
                continue
            dst = staging / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                copied += 1
        if target_dir.exists():
            target_dir.rename(backup)
        staging.rename(target_dir)
        if backup.exists():
            shutil.rmtree(backup)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        if backup.exists() and not target_dir.exists():
            backup.rename(target_dir)
        raise
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate dunseek-content-skill and optionally mirror to .agents/skills/dunseek-content.")
    parser.add_argument("--sync-workspace", action="store_true", help="Copy validated skill to parent .agents/skills/<name>/.")
    parser.add_argument("--target", type=str, default=None, help="Custom target directory when syncing.")
    args = parser.parse_args()

    errors, meta = validate_skill()
    if errors:
        print("VALIDATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    skill_name = meta.get("name", "dunseek-content")
    print(f"OK: validated skill '{skill_name}' ({len(REQUIRED_FILES)} core files verified, 0 broken links).")

    if args.sync_workspace:
        target = Path(args.target).expanduser().resolve() if args.target else SKILL_ROOT.parent / ".agents" / "skills" / skill_name
        copied = sync_workspace(target, skill_name)
        print(f"SYNCED: {copied} files mirrored to {target}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
