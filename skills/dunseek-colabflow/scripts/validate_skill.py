#!/usr/bin/env python3
"""Validate the dunseek-colabflow skill: structure, frontmatter, direct-network-import & privacy checks.

Validator itself uses pure Python 3 standard library, is read-only by default, and makes no network requests.

Usage:
    python3 scripts/validate_skill.py [--sync-workspace]
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_NAME = "dunseek-colabflow"
REQUIRED_FILES = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "agents/openai.yaml",
    "assets/01-hero-banner.jpg",
    "assets/02-case-astronaut-cat.jpg",
    "assets/03-workflow-and-cost.jpg",
    "assets/04-case-midnight-cafe.jpg",
    "scripts/validate_skill.py",
    "scripts/gflow_video_batch.py",
)
# Checks direct HTTP/socket library imports only; helper script gflow_video_batch.py
# delegates network operations to local gflow-cli, while validate_skill.py stays offline.
BANNED_DIRECT_NETWORK_IMPORTS = {
    "urllib",
    "http",
    "socket",
    "requests",
    "httpx",
    "aiohttp",
    "ftplib",
    "telnetlib",
}
FORBIDDEN_DIRS = (".git", "__pycache__", ".venv", ".pytest_cache", "node_modules")
MAX_FILE_BYTES = 2 * 1024 * 1024
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")

PRIVATE_PATTERNS = (
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "hardcoded macOS user path"),
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "hardcoded Linux user path"),
    (re.compile(r"[A-Za-z]:\\\\Users\\\\"), "hardcoded Windows user path"),
    (re.compile(r"app_token", re.IGNORECASE), "Feishu app token"),
    (re.compile(r"open\.feishu\.cn/open-apis"), "Feishu token endpoint"),
    (re.compile(r"\bsk-[A-Za-z0-9]{16,}"), "API key"),
)


def load_private_terms() -> tuple[str, ...]:
    """Load optional private terms from DUNSEEK_PRIVATE_TERMS or ../private/private_terms.txt."""
    terms: list[str] = []
    env_raw = os.environ.get("DUNSEEK_PRIVATE_TERMS", "")
    for item in env_raw.split(","):
        val = item.strip()
        if val:
            terms.append(val)
    private_file = ROOT.parent / "private" / "private_terms.txt"
    if private_file.is_file():
        for line in private_file.read_text(encoding="utf-8", errors="replace").splitlines():
            val = line.strip()
            if val and not val.startswith("#"):
                terms.append(val)
    return tuple(dict.fromkeys(terms))


PRIVATE_TERMS = load_private_terms()

fails: list[str] = []
notes: list[str] = []


def fail(msg: str) -> None:
    fails.append(msg)


def check_frontmatter() -> None:
    path = ROOT / "SKILL.md"
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---"):
        fail("SKILL.md must start with YAML front matter")
        return
    end = text.find("\n---", 3)
    if end == -1:
        fail("SKILL.md front matter is not closed")
        return
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    if meta.get("name") != SKILL_NAME:
        fail(f"front matter name is {meta.get('name')!r}, expected {SKILL_NAME!r}")
    if len(meta.get("description", "")) < 60:
        fail("front matter description missing or too short")


def check_required_files() -> None:
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            fail(f"missing {rel}")


def check_markdown_links() -> None:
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
                fail(f"{rel}: markdown link escapes skill root -> {target}")
                continue
            if not resolved.exists():
                fail(f"{rel}: broken markdown link -> {target}")


def check_python() -> None:
    for path in sorted((ROOT / "scripts").glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            fail(f"{path.name}: syntax error: {exc}")
            continue
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                if name in BANNED_DIRECT_NETWORK_IMPORTS:
                    fail(
                        f"{path.name}: direct network library import {name!r} is disallowed "
                        "(validator stays offline; helper scripts may only delegate via local gflow-cli)"
                    )


def scan_privacy() -> None:
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if path.is_symlink():
            if not any(part in FORBIDDEN_DIRS for part in rel.parts):
                fail(f"symlink not allowed: {rel}")
            continue
        if path.is_dir():
            if any(part in FORBIDDEN_DIRS for part in rel.parts) and rel.parts[0] != ".git":
                fail(f"forbidden directory: {rel}")
            continue
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            fail(f"{rel}: file over 2MB")
        if path.suffix.lower() not in (".md", ".py", ".yaml", ".yml", ".json", ".txt", ".toml", ".sh"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for pattern, label in PRIVATE_PATTERNS:
            for hit in pattern.finditer(text):
                line_no = text.count("\n", 0, hit.start()) + 1
                source_line = lines[line_no - 1] if line_no <= len(lines) else ""
                if "re.compile(" in source_line:
                    notes.append(f"{rel}:{line_no}: detection rule, not a leak")
                    continue
                fail(f"{rel}:{line_no}: {label}")
        text_lower = text.lower()
        for term in PRIVATE_TERMS:
            idx = text_lower.find(term.lower())
            if idx != -1:
                line_no = text.count("\n", 0, idx) + 1
                fail(f"{rel}:{line_no}: matched [REDACTED_PRIVATE_TERM]")


def sync_workspace() -> None:
    """Safely stage-copy to .agents/skills/dunseek-colabflow with rollback on failure."""
    skills_dir = ROOT.parent / ".agents" / "skills"
    skills_dir.mkdir(parents=True, exist_ok=True)
    target_dir = skills_dir / SKILL_NAME
    staging_dir = skills_dir / f".{SKILL_NAME}.staging"
    backup_dir = skills_dir / f".{SKILL_NAME}.backup"

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    try:
        shutil.copytree(
            ROOT,
            staging_dir,
            ignore=shutil.ignore_patterns(*FORBIDDEN_DIRS),
            symlinks=False,
        )
        if not (staging_dir / "SKILL.md").is_file():
            raise RuntimeError("Staged mirror missing SKILL.md")
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        if target_dir.exists():
            target_dir.rename(backup_dir)
        staging_dir.rename(target_dir)
    except Exception:
        if not target_dir.exists() and backup_dir.exists():
            backup_dir.rename(target_dir)
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    finally:
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)

    notes.append(f"workspace mirror synced: {target_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Validate the {SKILL_NAME} skill.")
    parser.add_argument("--sync-workspace", action="store_true", help=f"mirror into .agents/skills/{SKILL_NAME}")
    args = parser.parse_args()

    check_required_files()
    check_frontmatter()
    check_markdown_links()
    check_python()
    scan_privacy()
    if not fails and args.sync_workspace:
        sync_workspace()

    for note in notes:
        print(f"note: {note}")
    if fails:
        print(f"\nFAILED: {len(fails)} problem(s)")
        for msg in fails:
            print(f"  - {msg}")
        return 1
    print(
        f"\nValidation PASSED: skill='{SKILL_NAME}' "
        f"(validator offline; structure, frontmatter, links, no-direct-network-imports, and privacy checks passed; private_terms={len(PRIVATE_TERMS)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
