#!/usr/bin/env python3
"""Weekly AI self-media scanner and creator index generator for dunseek-content-skill.

Uses Python standard library only. When run inside the parent knowledge base
workspace (containing ``data/creators.json``, ``data/articles.json``, and
``scripts/analyze_solo_creators.py``), recalculates solo-creator empirical
metrics, summarizes recent posts within ``--days``, and optionally regenerates
``references/top-creators-index.md``.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import importlib.util
import json
from pathlib import Path
import re
import statistics
import sys
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = SKILL_ROOT / "references" / "top-creators-index.md"

FIRST_PERSON_RE = re.compile(r"(我|亲测|实测|手把手|保姆级|教你)")
DELIVERABLE_RE = re.compile(r"(提示词|prompt|skill|插件|教程|工作流|开源)", re.IGNORECASE)
PR_SEP_RE = re.compile(r"[：｜:|]")
MULTI_SPACE_RE = re.compile(r"\s+")

PLATFORM_LABELS = {
    "x": "X (Twitter)",
    "xiaohongshu": "小红书",
    "wechat": "微信公众号",
}


def find_kb_root(explicit_root: str | None) -> Path | None:
    """Locate the knowledge-base directory ONLY when explicitly provided via --kb-root.

    Avoids auto-discovering and executing untrusted scripts from arbitrary cwd/parent folders.
    """
    if not explicit_root:
        return None
    candidate = Path(explicit_root).expanduser().resolve()
    if (
        (candidate / "data" / "creators.json").is_file()
        and (candidate / "data" / "articles.json").is_file()
        and (candidate / "scripts" / "analyze_solo_creators.py").is_file()
        and not (candidate / "scripts" / "analyze_solo_creators.py").is_symlink()
    ):
        return candidate
    return None


def load_solo_analyzer(kb_root: Path) -> Any:
    """Dynamically import ``scripts/analyze_solo_creators.py`` from ``kb_root``."""
    analyzer_path = kb_root / "scripts" / "analyze_solo_creators.py"
    spec = importlib.util.spec_from_file_location("analyze_solo_creators", analyzer_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load analyzer module from {analyzer_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean_cell(text: str, max_len: int = 80) -> str:
    """Normalize text for Markdown table cells without newlines or broken pipes."""
    normalized = MULTI_SPACE_RE.sub(" ", (text or "").replace("|", " / ")).strip()
    if len(normalized) <= max_len:
        return normalized
    return normalized[: max_len - 1].rstrip() + "…"


def parse_pub_date(raw: str | None) -> date | None:
    """Parse ISO or YYYY-MM-DD publication timestamps into a ``date``."""
    if not raw:
        return None
    head = raw.strip()[:10]
    try:
        return datetime.strptime(head, "%Y-%m-%d").date()
    except ValueError:
        return None


def compute_canonical_individuals(
    solo_creators: list[dict[str, Any]],
    cross_platform_groups: list[tuple[str, list[str], str]],
) -> tuple[int, dict[str, list[tuple[str, list[str], str]]]]:
    """Count deduplicated solo individuals using multi-platform mapping."""
    id_to_group: dict[str, str] = {}
    for canonical, member_ids, _note in cross_platform_groups:
        for cid in member_ids:
            id_to_group[cid] = canonical

    seen_identities: set[str] = set()
    for creator in solo_creators:
        cid = creator["id"]
        identity = id_to_group.get(cid) or creator["name"].strip().lower()
        seen_identities.add(identity)

    creator_by_id = {c["id"]: c for c in solo_creators}
    grouped_details: dict[str, list[tuple[str, list[str], str]]] = {
        "三栖矩阵": [],
        "双栖标杆": [],
    }
    for canonical, member_ids, note in cross_platform_groups:
        platforms = []
        for cid in member_ids:
            c = creator_by_id.get(cid)
            if c:
                platforms.append(PLATFORM_LABELS.get(c["platform"], c["platform"]))
        bucket = "三栖矩阵" if len(platforms) >= 3 else "双栖标杆"
        grouped_details[bucket].append((canonical, platforms, note))

    return len(seen_identities), grouped_details


def compute_wechat_metrics(
    solo_articles: list[dict[str, Any]],
    non_solo_articles: list[dict[str, Any]],
) -> dict[str, Any]:
    """Recalculate WeChat solo vs non-solo headline & full-text rhythm statistics."""
    solo_wc = [a for a in solo_articles if a.get("platform") == "wechat"]
    other_wc = [a for a in non_solo_articles if a.get("platform") == "wechat"]

    def title_stats(items: list[dict[str, Any]]) -> dict[str, float | int]:
        titles = [(a.get("title") or "").strip() for a in items if (a.get("title") or "").strip()]
        n = len(titles)
        if n == 0:
            return {"count": 0, "first_person_pct": 0.0, "deliverable_pct": 0.0, "pr_sep_pct": 0.0, "mean_len": 0.0, "median_len": 0.0}
        lengths = [len(t) for t in titles]
        return {
            "count": n,
            "first_person_pct": round(100.0 * sum(1 for t in titles if FIRST_PERSON_RE.search(t)) / n, 1),
            "deliverable_pct": round(100.0 * sum(1 for t in titles if DELIVERABLE_RE.search(t)) / n, 1),
            "pr_sep_pct": round(100.0 * sum(1 for t in titles if PR_SEP_RE.search(t)) / n, 1),
            "mean_len": round(statistics.mean(lengths), 1),
            "median_len": round(statistics.median(lengths), 1),
        }

    full_articles = [
        a for a in solo_wc if a.get("content_type") == "full_article" and (a.get("content_markdown") or "").strip()
    ]
    char_counts = [len(a["content_markdown"].strip()) for a in full_articles]
    para_lengths: list[int] = []
    code_articles = 0
    for art in full_articles:
        body = art["content_markdown"]
        if "```" in body:
            code_articles += 1
        for para in re.split(r"\n\s*\n", body):
            stripped = para.strip()
            if stripped and not stripped.startswith(("```", "![", "---", "#")):
                para_lengths.append(len(stripped))

    full_stats: dict[str, Any] = {"count": len(full_articles)}
    if char_counts:
        sorted_chars = sorted(char_counts)
        n_full = len(sorted_chars)
        full_stats.update(
            {
                "median_chars": int(statistics.median(sorted_chars)),
                "mean_chars": round(statistics.mean(sorted_chars)),
                "p25_chars": sorted_chars[max(0, int(0.25 * (n_full - 1)))],
                "p75_chars": sorted_chars[min(n_full - 1, int(0.75 * (n_full - 1)))],
                "median_para_chars": int(statistics.median(para_lengths)) if para_lengths else 0,
                "code_pct": round(100.0 * code_articles / n_full, 1),
            }
        )

    return {
        "solo_titles": title_stats(solo_wc),
        "other_titles": title_stats(other_wc),
        "solo_full_articles": full_stats,
    }


def render_top_creators_index(
    all_creators: list[dict[str, Any]],
    solo_creators: list[dict[str, Any]],
    solo_articles: list[dict[str, Any]],
    dedup_count: int,
    grouped_details: dict[str, list[tuple[str, list[str], str]]],
    entity_counts: Counter[str],
    track_counts: Counter[str],
    platform_counts: Counter[str],
) -> str:
    """Render the complete 6-track solo creators Markdown index."""
    article_counts = Counter(a.get("creator_id") for a in solo_articles)
    today_str = date.today().isoformat()

    lines: list[str] = [
        "# 全库纯个人 AI 自媒体博主完整索引（按六大赛道分类）",
        "",
        f"> 自动生成时间：`{today_str}` ｜ 脚本：`scripts/weekly_scan.py --regenerate-index`",
        f"> 数据规模：全库 **{len(all_creators)}** 席位 → 剥离非个人号后留存 **{len(solo_creators)} 个纯个人博主席位**（去重 **{dedup_count} 位独立创作者/工作室**，样本 **{len(solo_articles)} 篇**）。",
        "",
        "## 1. 剥离构成与赛道总览",
        "",
        "| 实体分类 | 席位数 | 占比 | 处置策略 |",
        "| --- | ---: | ---: | --- |",
    ]
    total = len(all_creators) or 1
    for entity_name, count in entity_counts.most_common():
        strategy = "核心分析对象（纳入基线）" if entity_name == "个人自媒体博主" else "剥离剔除（存在非对称流量或机构资源）"
        lines.append(f"| **{entity_name}** | {count} | {100.0 * count / total:.1f}% | {strategy} |")

    lines.extend(
        [
            "",
            f"**纯个人平台分布**：小红书 {platform_counts.get('xiaohongshu', 0)} 席 · X (Twitter) {platform_counts.get('x', 0)} 席 · 微信公众号 {platform_counts.get('wechat', 0)} 席。",
            "",
            "| 细分赛道 | 纯个人席位 | 占比 |",
            "| --- | ---: | ---: |",
        ]
    )
    solo_total = len(solo_creators) or 1
    for track, count in track_counts.most_common():
        lines.append(f"| {track} | {count} | {100.0 * count / solo_total:.1f}% |")

    lines.extend(["", "## 2. 跨平台多栖顶流矩阵（优先对标名单）", ""])
    for bucket in ("三栖矩阵", "双栖标杆"):
        items = grouped_details.get(bucket, [])
        lines.append(f"### {bucket}（{len(items)} 位）")
        lines.append("")
        for canonical, platforms, note in items:
            plat_str = " + ".join(platforms) if platforms else "多平台"
            lines.append(f"- **{canonical}**（{plat_str}）：{note}")
        lines.append("")

    by_track: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in solo_creators:
        by_track[c.get("sub_track") or "未分类"].append(c)

    lines.append("## 3. 133 个纯个人博主席位全清单（按六大赛道）")
    lines.append("")

    platform_order = {"wechat": 0, "xiaohongshu": 1, "x": 2}
    for track, _count in track_counts.most_common():
        members = sorted(
            by_track[track],
            key=lambda x: (platform_order.get(x.get("platform", ""), 9), -article_counts.get(x["id"], 0), x["name"]),
        )
        lines.extend(
            [
                f"### {track}（{len(members)} 席）",
                "",
                "| 博主名称 | 平台 | 语言 | 账号/ID | 体量标注 | 库内样本 | 核心切入点 |",
                "| --- | --- | --- | --- | --- | ---: | --- |",
            ]
        )
        for m in members:
            name = clean_cell(m["name"], 28)
            plat = PLATFORM_LABELS.get(m.get("platform", ""), m.get("platform", ""))
            lang = m.get("language", "zh")
            handle = clean_cell(m.get("handle_or_id") or m["id"], 28)
            followers = clean_cell(m.get("followers_display") or "-", 26)
            samples = article_counts.get(m["id"], 0)
            takeaway = clean_cell(m.get("creator_takeaway") or ", ".join(m.get("tags") or []), 58)
            lines.append(f"| {name} | {plat} | {lang} | `{handle}` | {followers} | {samples} | {takeaway} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def run_scan(days: int, regenerate_index: bool, kb_root: Path) -> dict[str, Any]:
    """Execute full KB solo-creator scan and optionally update index."""
    analyzer = load_solo_analyzer(kb_root)
    creators: list[dict[str, Any]] = json.loads((kb_root / "data" / "creators.json").read_text(encoding="utf-8"))
    articles: list[dict[str, Any]] = json.loads((kb_root / "data" / "articles.json").read_text(encoding="utf-8"))

    entity_counts: Counter[str] = Counter()
    solo_creators: list[dict[str, Any]] = []
    non_solo_ids: set[str] = set()

    for creator in creators:
        entity_type = analyzer.classify_creator_entity(creator["id"])
        entity_counts[entity_type] += 1
        if entity_type == "个人自媒体博主":
            solo_creators.append(creator)
        else:
            non_solo_ids.add(creator["id"])

    solo_ids = {c["id"] for c in solo_creators}
    solo_articles = [a for a in articles if a.get("creator_id") in solo_ids]
    non_solo_articles = [a for a in articles if a.get("creator_id") in non_solo_ids]

    dedup_count, grouped_details = compute_canonical_individuals(solo_creators, analyzer.CROSS_PLATFORM_GROUPS)
    track_counts = Counter(c.get("sub_track") or "未分类" for c in solo_creators)
    platform_counts = Counter(c.get("platform") or "unknown" for c in solo_creators)
    wechat_metrics = compute_wechat_metrics(solo_articles, non_solo_articles)

    parsed_dates = [d for d in (parse_pub_date(a.get("published_at")) for a in solo_articles) if d is not None]
    latest_date = max(parsed_dates) if parsed_dates else date.today()
    cutoff_date = date.today() - timedelta(days=days)
    recent_solo = [
        a
        for a in solo_articles
        if (d := parse_pub_date(a.get("published_at"))) is not None and d >= cutoff_date
    ]
    recent_solo.sort(key=lambda x: x.get("published_at") or "", reverse=True)

    creator_map = {c["id"]: c for c in solo_creators}
    recent_tags = Counter(tag for a in recent_solo for tag in (a.get("tags") or []))
    top_recent_posts = [
        {
            "published_at": a.get("published_at"),
            "platform": a.get("platform"),
            "creator": creator_map.get(a.get("creator_id"), {}).get("name", a.get("creator_id")),
            "title": a.get("title"),
            "url": a.get("url"),
        }
        for a in recent_solo[:15]
    ]

    index_written = False
    if regenerate_index:
        rendered = render_top_creators_index(
            all_creators=creators,
            solo_creators=solo_creators,
            solo_articles=solo_articles,
            dedup_count=dedup_count,
            grouped_details=grouped_details,
            entity_counts=entity_counts,
            track_counts=track_counts,
            platform_counts=platform_counts,
        )
        INDEX_PATH.write_text(rendered, encoding="utf-8")
        index_written = True

    return {
        "scan_date": date.today().isoformat(),
        "kb_root": str(kb_root),
        "lookback_days": days,
        "cutoff_date": cutoff_date.isoformat(),
        "latest_article_date": latest_date.isoformat(),
        "total_seats": len(creators),
        "solo_seats": len(solo_creators),
        "solo_individuals_dedup": dedup_count,
        "total_articles": len(articles),
        "solo_articles": len(solo_articles),
        "entity_counts": dict(entity_counts),
        "solo_track_counts": dict(track_counts.most_common()),
        "solo_platform_counts": dict(platform_counts),
        "wechat_metrics": wechat_metrics,
        "recent_solo_count": len(recent_solo),
        "recent_top_tags": dict(recent_tags.most_common(12)),
        "recent_sample_posts": top_recent_posts,
        "index_regenerated": index_written,
        "index_path": str(INDEX_PATH),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Dunseek Content weekly AI solo-creator ecosystem scan.")
    parser.add_argument("--days", type=int, default=14, help="Lookback window in days (default: 14).")
    parser.add_argument("--regenerate-index", action="store_true", help="Regenerate references/top-creators-index.md.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON report.")
    parser.add_argument("--kb-root", type=str, default=None, help="Explicit parent KB directory.")
    args = parser.parse_args()

    kb_root = find_kb_root(args.kb_root)
    if kb_root is None:
        msg = (
            "Standalone skill installation detected (parent KB data/creators.json not found). "
            "Run from the zimeiti KB workspace or pass --kb-root to regenerate live index."
        )
        if args.json:
            print(json.dumps({"status": "standalone", "message": msg}, ensure_ascii=False, indent=2))
        else:
            print(msg)
        return 1 if args.regenerate_index else 0

    result = run_scan(days=args.days, regenerate_index=args.regenerate_index, kb_root=kb_root)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    st = result["wechat_metrics"]["solo_titles"]
    ot = result["wechat_metrics"]["other_titles"]
    sf = result["wechat_metrics"]["solo_full_articles"]
    print(f"# Dunseek Content 周度生态扫描简报 ({result['scan_date']})")
    print(f"- 全库席位：{result['total_seats']} -> 纯个人席位：{result['solo_seats']}（去重 {result['solo_individuals_dedup']} 位）")
    print(f"- 样本总量：{result['total_articles']} 篇 -> 纯个人样本：{result['solo_articles']} 篇（最新文章：{result['latest_article_date']}）")
    print(
        f"- 公众号标题对比：个人第一人称 {st['first_person_pct']}% vs 非个人 {ot['first_person_pct']}% ｜ "
        f"交付物 {st['deliverable_pct']}% vs {ot['deliverable_pct']}% ｜ PR分隔符 {st['pr_sep_pct']}% vs {ot['pr_sep_pct']}% ｜ "
        f"长度 {st['mean_len']}/{st['median_len']} 字"
    )
    if sf.get("count"):
        print(
            f"- 公众号完整长文 (n={sf['count']})：全文字数中位 {sf['median_chars']}（均值 {sf['mean_chars']}，P25–P75 {sf['p25_chars']}–{sf['p75_chars']}），"
            f"单段中位 {sf['median_para_chars']} 字，代码块占比 {sf['code_pct']}%"
        )
    print(f"- 近 {result['lookback_days']} 天内新增/活跃纯个人内容：{result['recent_solo_count']} 篇")
    if result["recent_top_tags"]:
        tags_str = ", ".join(f"{k}({v})" for k, v in list(result["recent_top_tags"].items())[:8])
        print(f"- 近 {result['lookback_days']} 天高频标签：{tags_str}")
    if result["index_regenerated"]:
        print(f"- 已刷新完整索引表：{result['index_path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
