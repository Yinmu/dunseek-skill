#!/usr/bin/env python3
"""Validate the dunseek-gap skill: structure, frontmatter, privacy, no network code.

Pure Python 3 standard library, read-only, no network.

Usage:
    python3 scripts/validate_skill.py [--sync-workspace]
"""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_NAME = "dunseek-gap"
REQUIRED_FILES = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "agents/openai.yaml",
    "references/gap-criteria.md",
    "references/output-template.md",
    "scripts/validate_skill.py",
)
BANNED_IMPORTS = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "ftplib", "telnetlib"}
FORBIDDEN_DIRS = (".git", "__pycache__", ".venv", ".pytest_cache", "node_modules")
MAX_FILE_BYTES = 2 * 1024 * 1024

PRIVATE_PATTERNS = (
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "hardcoded macOS user path"),
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "hardcoded Linux user path"),
    (re.compile(r"[A-Za-z]:\\\\Users\\\\"), "hardcoded Windows user path"),
    (re.compile(r"app_token", re.IGNORECASE), "Feishu app token"),
    (re.compile(r"open\.feishu\.cn/open-apis"), "Feishu token endpoint"),
    (re.compile(r"\bsk-[A-Za-z0-9]{16,}"), "API key"),
)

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
                if name in BANNED_IMPORTS:
                    fail(f"{path.name}: network import {name!r} (scripts must stay offline)")


def scan_privacy() -> None:
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if path.is_dir():
            if any(part in FORBIDDEN_DIRS for part in rel.parts) and rel.parts[0] != ".git":
                fail(f"forbidden directory: {rel}")
            continue
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            fail(f"{rel}: file over 2MB")
        if path.suffix.lower() not in (".md", ".py", ".yaml", ".yml", ".json", ".txt"):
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


def sync_workspace() -> None:
    mirror = ROOT.parent / ".agents" / "skills" / SKILL_NAME
    if mirror.exists():
        shutil.rmtree(mirror)
    shutil.copytree(ROOT, mirror, ignore=shutil.ignore_patterns(*FORBIDDEN_DIRS))
    notes.append(f"workspace mirror synced: {mirror}")


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Validate the {SKILL_NAME} skill.")
    parser.add_argument("--sync-workspace", action="store_true", help=f"mirror into .agents/skills/{SKILL_NAME}")
    args = parser.parse_args()

    check_required_files()
    check_frontmatter()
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
    print(f"\nValidation PASSED: skill='{SKILL_NAME}', offline & privacy clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())