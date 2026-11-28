#!/usr/bin/env python3
"""Validate the Dunseek suite package: structure, frontmatter, privacy, size.

Pure Python 3 standard library, read-only, no network.

Usage:
    python3 scripts/validate_package.py [--sync-workspace]

Exit code 0 means PASSED; 1 means at least one check failed.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITE_NAME = "dunseek"
EXPECTED_SUBSKILLS = ("dunseek-audit", "dunseek-content", "dunseek-cover", "dunseek-gap", "dunseek-colabflow")
REQUIRED_SUBFILES = ("SKILL.md", "README.md", "LICENSE")

# Literals that must never ship in a public package.
PRIVATE_PATTERNS = (
    re.compile(r"/Users/[A-Za-z0-9._-]+"),
    re.compile(r"[A-Za-z]:\\\\Users\\\\"),
    re.compile(r"app_token", re.IGNORECASE),
    re.compile(r"open\.feishu\.cn/open-apis"),
    re.compile(r"feishu\.cn/base"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"),
)
# Optional personal identity strings loaded only from local private config or env (never hardcoded in public repo).
def load_private_terms() -> tuple[str, ...]:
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

FORBIDDEN_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".xlsx", ".env", ".pem", ".key")
FORBIDDEN_DIRS = (".git", "__pycache__", ".venv", ".pytest_cache", "node_modules")
MAX_PACKAGE_BYTES = 20 * 1024 * 1024
MAX_FILE_BYTES = 2 * 1024 * 1024

fails: list[str] = []
notes: list[str] = []


def fail(msg: str) -> None:
    fails.append(msg)


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    meta: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta


def check_skill_md(path: Path, expected_name: str) -> None:
    if not path.is_file():
        fail(f"missing {path.relative_to(ROOT)}")
        return
    meta = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    name = meta.get("name", "")
    desc = meta.get("description", "")
    if name != expected_name:
        fail(f"{path.relative_to(ROOT)}: frontmatter name is {name!r}, expected {expected_name!r}")
    if len(desc) < 40:
        fail(f"{path.relative_to(ROOT)}: frontmatter description missing or too short")


def scan_privacy(path: Path) -> None:
    if path.suffix.lower() not in (".md", ".py", ".yaml", ".yml", ".json", ".txt", ""):
        return
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:  # unreadable is a failure, not a silent skip
        fail(f"cannot read {path.relative_to(ROOT)}: {exc}")
        return
    lines = text.splitlines()
    for pattern in PRIVATE_PATTERNS:
        for hit in pattern.finditer(text):
            line_no = text.count("\n", 0, hit.start()) + 1
            source_line = lines[line_no - 1] if line_no <= len(lines) else ""
            # Detection rules inside scanners mention these literals by design.
            if "re.compile(" in source_line:
                notes.append(f"{path.relative_to(ROOT)}:{line_no}: detection rule, not a leak")
                continue
            fail(f"{path.relative_to(ROOT)}:{line_no}: private pattern {pattern.pattern!r}")
    for term in PRIVATE_TERMS:
        if term in text:
            line = text.count("\n", 0, text.index(term)) + 1
            fail(f"{path.relative_to(ROOT)}:{line}: matched [REDACTED_PRIVATE_TERM]")


def check_git_author() -> None:
    """Prevent committing with local machine hostnames (.local) in public skill repos."""
    if not (ROOT / ".git").exists():
        return
    res = subprocess.run(["git", "-C", str(ROOT), "config", "--get", "user.email"], capture_output=True, text=True)
    email = res.stdout.strip().lower()
    if email.endswith(".local"):
        fail(f"git user.email uses local hostname ({email!r}); configure a GitHub noreply email first")


def walk_package() -> None:
    total = 0
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if rel.parts and rel.parts[0] == ".git":
            continue  # this package's own repository metadata
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            if path.is_dir() and path.name in FORBIDDEN_DIRS:
                fail(f"forbidden directory in package: {rel}")
            continue
        if path.is_symlink():
            fail(f"suspicious symlink: {rel}")
            continue
        if path.is_dir():
            continue
        size = path.stat().st_size
        total += size
        if size > MAX_FILE_BYTES:
            fail(f"file over 2MB: {rel} ({size} bytes)")
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            fail(f"forbidden file type: {rel}")
        scan_privacy(path)
    if total > MAX_PACKAGE_BYTES:
        fail(f"package too large: {total} bytes")
    notes.append(f"package size: {total / 1024:.1f} KB, {sum(1 for p in ROOT.rglob('*') if p.is_file())} files")


def check_structure() -> None:
    check_skill_md(ROOT / "SKILL.md", SUITE_NAME)
    if not (ROOT / "README.md").is_file():
        fail("missing README.md")
    if not (ROOT / "LICENSE").is_file():
        fail("missing LICENSE")
    if not (ROOT / "agents" / "openai.yaml").is_file():
        fail("missing agents/openai.yaml")

    skills_dir = ROOT / "skills"
    if not skills_dir.is_dir():
        fail("missing skills/ directory")
        return
    present = sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
    for missing in sorted(set(EXPECTED_SUBSKILLS) - set(present)):
        fail(f"missing sub-skill: skills/{missing}")
    for extra in sorted(set(present) - set(EXPECTED_SUBSKILLS)):
        fail(f"unexpected sub-skill: skills/{extra} (add it to EXPECTED_SUBSKILLS)")
    for name in EXPECTED_SUBSKILLS:
        sub = skills_dir / name
        if not sub.is_dir():
            continue
        for required in REQUIRED_SUBFILES:
            if not (sub / required).is_file():
                fail(f"missing skills/{name}/{required}")
        check_skill_md(sub / "SKILL.md", name)


def subskill_sources() -> dict[str, Path]:
    return {name: ROOT.parent / f"{name}-skill" for name in EXPECTED_SUBSKILLS}


def compare_with_sources() -> None:
    """The standalone repos are the single source of truth; detect drift."""
    for name, source in subskill_sources().items():
        vendored = ROOT / "skills" / name
        if not source.is_dir():
            fail(f"missing standalone source: {source.name}")
            continue
        if not vendored.is_dir():
            continue
        src_files = {p.relative_to(source) for p in source.rglob("*") if p.is_file()
                     and not any(part in FORBIDDEN_DIRS for part in p.relative_to(source).parts)}
        dst_files = {p.relative_to(vendored) for p in vendored.rglob("*") if p.is_file()}
        for extra in sorted(dst_files - src_files):
            fail(f"skills/{name}/{extra}: not in {source.name}/ (run --sync-subs)")
        for missing in sorted(src_files - dst_files):
            fail(f"skills/{name}/{missing}: missing (run --sync-subs)")
        for rel in sorted(src_files & dst_files):
            if (source / rel).read_bytes() != (vendored / rel).read_bytes():
                fail(f"skills/{name}/{rel}: differs from {source.name}/ (run --sync-subs)")


def _copy_clean_tree(src: Path, dst: Path) -> None:
    """Copy non-symlink files excluding FORBIDDEN_DIRS safely into dst."""
    dst.mkdir(parents=True, exist_ok=True)
    for item in sorted(src.rglob("*")):
        rel = item.relative_to(src)
        if any(part in FORBIDDEN_DIRS for part in rel.parts):
            continue
        if item.is_symlink():
            fail(f"refused symlink during sync: {src.name}/{rel}")
            continue
        out = dst / rel
        if item.is_dir():
            out.mkdir(parents=True, exist_ok=True)
        elif item.is_file():
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, out)


def sync_subs() -> None:
    for name, source in subskill_sources().items():
        if not source.is_dir():
            fail(f"cannot sync, missing source: {source}")
            continue
        target = ROOT / "skills" / name
        staging = target.parent / f".{name}.staging"
        backup = target.parent / f".{name}.backup"
        if staging.exists():
            shutil.rmtree(staging)
        if backup.exists():
            shutil.rmtree(backup)
        try:
            _copy_clean_tree(source, staging)
            if target.exists():
                target.rename(backup)
            staging.rename(target)
            if backup.exists():
                shutil.rmtree(backup)
        except Exception:
            if staging.exists():
                shutil.rmtree(staging)
            if backup.exists() and not target.exists():
                backup.rename(target)
            raise
    notes.append("sub-skills synced from standalone sources")


def sync_workspace() -> None:
    mirror = ROOT.parent / ".agents" / "skills" / SUITE_NAME
    mirror.parent.mkdir(parents=True, exist_ok=True)
    staging = mirror.parent / f".{SUITE_NAME}.staging"
    backup = mirror.parent / f".{SUITE_NAME}.backup"
    if staging.exists():
        shutil.rmtree(staging)
    if backup.exists():
        shutil.rmtree(backup)
    try:
        staging.mkdir(parents=True)
        for item in ("SKILL.md", "README.md", "LICENSE"):
            shutil.copy2(ROOT / item, staging / item)
        _copy_clean_tree(ROOT / "agents", staging / "agents")
        for name in EXPECTED_SUBSKILLS:
            _copy_clean_tree(ROOT / "skills" / name, staging / "skills" / name)
        if mirror.exists():
            mirror.rename(backup)
        staging.rename(mirror)
        if backup.exists():
            shutil.rmtree(backup)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        if backup.exists() and not mirror.exists():
            backup.rename(mirror)
        raise
    notes.append(f"workspace mirror synced: {mirror}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Dunseek suite package.")
    parser.add_argument("--sync-workspace", action="store_true", help="mirror the hub into .agents/skills/dunseek")
    parser.add_argument("--sync-subs", action="store_true", help="re-copy skills/* from the standalone dunseek-*-skill repos")
    args = parser.parse_args()

    if args.sync_subs:
        sync_subs()
    check_git_author()
    check_structure()
    walk_package()
    compare_with_sources()
    if not fails and args.sync_workspace:
        sync_workspace()

    for note in notes:
        print(f"note: {note}")
    if fails:
        print(f"\nFAILED: {len(fails)} problem(s)")
        for msg in fails:
            print(f"  - {msg}")
        return 1
    print(f"\nValidation PASSED: suite='{SUITE_NAME}', sub-skills={len(EXPECTED_SUBSKILLS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())