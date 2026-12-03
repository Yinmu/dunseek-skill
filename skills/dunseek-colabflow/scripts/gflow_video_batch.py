#!/usr/bin/env python3
"""Single-session Flow video batch runner using gflow-cli's public FlowApiClient.

Creates a project once (unless --project is supplied), optionally checks credits
at session start/end inside the same browser, and generates all shots serially
through one persistent FlowApiClient session to minimize Chrome popups and focus
stealing on macOS.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, replace
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time
from typing import Any

_ALLOWED_TOP_KEYS = frozenset(
    {
        "project",
        "project_name",
        "profile",
        "output_dir",
        "model",
        "aspect",
        "duration",
        "resolution",
        "check_credits",
        "jitter_seconds",
        "shots",
    }
)
_ALLOWED_SHOT_KEYS = frozenset(
    {
        "id",
        "mode",
        "prompt",
        "initial_frame",
        "end_frame",
        "reference_images",
        "model",
        "aspect",
        "duration",
        "resolution",
        "count",
        "output_file",
    }
)
_FLOW_ID_RE = re.compile(r"^[A-Za-z0-9\-]{1,128}$")
_SAFE_SHOT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_ALLOWED_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp"})
_ALLOWED_VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".webm"})
_DESKTOP_HINT = (
    "[ColabFlow] 即将启动唯一一次 Flow 浏览器会话；窗口出现后可拖至 macOS 独立桌面（桌面 2），"
    "后续建项目、查余额与整批镜头将复用同一窗口。"
)


class ConfigValidationError(ValueError):
    """Raised when the batch manifest or CLI flags are invalid."""


@dataclass(frozen=True)
class ShotPlan:
    """Validated shot specification paired with its gflow_cli request DTO."""

    shot_id: str
    mode: str
    prompt: str
    model_label: str
    aspect_label: str
    duration: int | None
    resolution: str | None
    count: int
    initial_frame: Path | None
    end_frame: Path | None
    reference_images: tuple[Path, ...]
    output_file: Path
    request: Any


@dataclass(frozen=True)
class BatchPlan:
    """Validated top-level manifest and ordered shot list."""

    config_path: Path
    allowed_root: Path
    project_id: str | None
    project_name: str
    profile: str | None
    output_dir: Path
    report_path: Path
    check_credits: bool
    jitter_seconds: float
    shots: tuple[ShotPlan, ...]


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Dunseek ColabFlow 单会话 Flow 视频批处理脚本：在同一 FlowApiClient 浏览器会话内"
            "完成 i2v/r2v/t2v 多镜连续生成，减少 macOS 反复弹窗抢焦点。"
        )
    )
    parser.add_argument("--config", required=True, type=Path, help="视频批处理清单 JSON 路径（例如 videos.json）。")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="允许读写的项目根目录（默认取清单文件所在目录）。",
    )
    parser.add_argument("--profile", default=None, help="覆盖清单中指定的 gflow 配置档案名。")
    parser.add_argument("--project", default=None, help="复用的既有 Flow 项目 UUID。")
    parser.add_argument(
        "--project-name",
        default=None,
        help="在当前会话内新建 Flow 项目时使用的标题。",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="覆盖生成视频的输出目录（必须在允许的项目根目录之内）。",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="JSON 状态与积分消耗报告输出路径（默认 <output_dir>/batch_video_report.json）。",
    )
    parser.add_argument(
        "--jitter",
        type=float,
        default=None,
        help="镜头间停顿秒数（覆盖清单 jitter_seconds，默认 3.0 秒）。",
    )
    overwrite_group = parser.add_mutually_exclusive_group()
    overwrite_group.add_argument(
        "--resume",
        action="store_true",
        help="断点续跑：跳过目标 output_file 已存在且非空的镜头。",
    )
    overwrite_group.add_argument(
        "--overwrite",
        action="store_true",
        help="显式允许覆盖已存在的非空成片文件。",
    )
    failure_group = parser.add_mutually_exclusive_group()
    failure_group.add_argument(
        "--fail-fast",
        action="store_true",
        default=True,
        help="任一镜头失败立即中止后续批处理（默认行为）。",
    )
    failure_group.add_argument(
        "--continue-on-error",
        action="store_true",
        help="某镜头失败后继续尝试剩余镜头。",
    )
    parser.add_argument(
        "--no-credits",
        action="store_true",
        help="跳过批前与批后在同会话内执行的积分余额查询。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="离线预检清单、本地图片路径边界与 gflow 参数对象，不启动 Chrome、不扣积分。",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 格式向标准输出打印预检或执行摘要。",
    )
    return parser.parse_args(argv)


def _ensure_gflow_runtime() -> None:
    """确认当前 Python 解释器已安装可导入的 gflow_cli 公开接口（不跨环境发现或拉起外部解释器）。"""
    try:
        import gflow_cli.api.client  # noqa: F401
        import gflow_cli.api.video  # noqa: F401
        return
    except ImportError as exc:
        print(
            "错误：当前 Python 解释器无法导入 gflow_cli.api.client / gflow_cli.api.video；"
            "请先创建固定版本虚拟环境（uv venv --python 3.12 .venv-gflow && uv pip install --python .venv-gflow/bin/python gflow-cli==0.111.0），"
            "再显式使用 .venv-gflow/bin/python 运行本脚本（含 --dry-run）。",
            file=sys.stderr,
        )
        raise SystemExit(11) from exc


def _ensure_within_root(resolved: Path, *, root: Path, field: str) -> Path:
    if not resolved.is_relative_to(root):
        raise ConfigValidationError(f"{field} escapes allowed root {root}: {resolved}")
    return resolved


def _reject_symlink_inside_root(candidate: Path, *, root: Path, field: str) -> None:
    if candidate.is_symlink():
        raise ConfigValidationError(f"{field} must not be a symlink: {candidate}")
    abs_candidate = Path(os.path.abspath(candidate))
    if abs_candidate.is_symlink():
        raise ConfigValidationError(f"{field} must not be a symlink: {abs_candidate}")
    cur = abs_candidate
    while True:
        if cur == root:
            break
        if cur.is_symlink():
            try:
                parent_resolved = cur.parent.resolve()
            except OSError:
                parent_resolved = cur.parent
            if parent_resolved == root or parent_resolved.is_relative_to(root):
                raise ConfigValidationError(f"{field} must not traverse symlink inside root: {cur}")
        if cur.parent == cur:
            break
        if cur.exists():
            try:
                if cur.resolve() == root:
                    break
            except OSError:
                pass
        cur = cur.parent


def _resolve_manifest_path(
    base_dir: Path,
    raw_path: object,
    *,
    allowed_root: Path,
    field: str,
    allow_parent_refs: bool = False,
) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ConfigValidationError(f"{field} must be a non-empty path string.")
    if "\x00" in raw_path:
        raise ConfigValidationError(f"{field} contains NUL byte.")
    cleaned = raw_path.strip()
    if cleaned.startswith("~") or Path(cleaned).is_absolute():
        raise ConfigValidationError(f"{field} must be a relative path inside the project: {cleaned!r}")
    rel = Path(cleaned)
    if not allow_parent_refs and ".." in rel.parts:
        raise ConfigValidationError(f"{field} must not contain '..' path traversal: {cleaned!r}")

    cur = base_dir
    for part in rel.parts:
        if part in ("", "."):
            continue
        if part == "..":
            cur = Path(os.path.normpath(cur / ".."))
            if cur != allowed_root and not cur.is_relative_to(allowed_root):
                raise ConfigValidationError(f"{field} escapes allowed root {allowed_root}: {cleaned!r}")
            continue
        cur = cur / part
        if cur.is_symlink():
            raise ConfigValidationError(f"{field} must not traverse symlink: {cur}")

    candidate = base_dir / rel
    _reject_symlink_inside_root(candidate, root=allowed_root, field=field)
    resolved = candidate.resolve()
    return _ensure_within_root(resolved, root=allowed_root, field=field)


def _require_existing_image(
    base_dir: Path,
    raw_path: object,
    *,
    allowed_root: Path,
    field: str,
    allow_parent_refs: bool = False,
) -> Path:
    resolved = _resolve_manifest_path(
        base_dir,
        raw_path,
        allowed_root=allowed_root,
        field=field,
        allow_parent_refs=allow_parent_refs,
    )
    if resolved.suffix.lower() not in _ALLOWED_IMAGE_EXTENSIONS:
        allowed = ", ".join(sorted(_ALLOWED_IMAGE_EXTENSIONS))
        raise ConfigValidationError(
            f"{field} must use an allowed image extension ({allowed}), got {resolved.name!r}"
        )
    if not resolved.is_file():
        raise ConfigValidationError(f"{field} does not exist or is not a file: {resolved}")
    return resolved


def _optional_non_empty_str(value: object, *, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigValidationError(f"{field} must be a non-empty string.")
    return value.strip()


def _parse_optional_int(value: object, *, field: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigValidationError(f"{field} must be an integer.")
    return value


def _parse_jitter(cli_jitter: float | None, raw_cfg_jitter: object) -> float:
    raw = cli_jitter if cli_jitter is not None else (3.0 if raw_cfg_jitter is None else raw_cfg_jitter)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ConfigValidationError("jitter_seconds must be a non-negative number.")
    value = float(raw)
    if not math.isfinite(value) or value < 0.0:
        raise ConfigValidationError("jitter_seconds must be finite and >= 0.")
    return value


def _build_shot_plan(
    raw_shot: object,
    idx: int,
    *,
    config_dir: Path,
    config_path: Path,
    allowed_root: Path,
    allow_parent_refs: bool,
    output_dir: Path,
    report_path: Path,
    defaults: dict[str, Any],
    seen_ids: set[str],
    seen_outputs: set[Path],
    resume: bool,
    overwrite: bool,
) -> ShotPlan:
    from gflow_cli.api.video import I2V_DEFAULT_MODEL, Aspect, GenerateVideoRequest, Mode, VideoModel

    if not isinstance(raw_shot, dict):
        raise ConfigValidationError(f"shots[{idx}] must be a JSON object.")
    unknown = set(raw_shot) - _ALLOWED_SHOT_KEYS
    if unknown:
        raise ConfigValidationError(
            f"shots[{idx}] has unknown key(s): {sorted(unknown)}. Allowed: {sorted(_ALLOWED_SHOT_KEYS)}"
        )

    shot_id = _optional_non_empty_str(raw_shot.get("id"), field=f"shots[{idx}].id")
    if shot_id is None or shot_id in (".", "..") or not _SAFE_SHOT_ID_RE.fullmatch(shot_id):
        raise ConfigValidationError(
            f"shots[{idx}].id must match [A-Za-z0-9._-]+ and not be '.' or '..'."
        )
    if shot_id in seen_ids:
        raise ConfigValidationError(f"Duplicate shot id {shot_id!r} at shots[{idx}].")
    seen_ids.add(shot_id)

    mode_str = (_optional_non_empty_str(raw_shot.get("mode"), field=f"shots[{idx}].mode") or "i2v").lower()
    if mode_str not in ("i2v", "r2v", "t2v"):
        raise ConfigValidationError(f"shots[{idx}].mode must be 'i2v', 'r2v', or 't2v', got {mode_str!r}.")

    prompt = _optional_non_empty_str(raw_shot.get("prompt"), field=f"shots[{idx}].prompt")
    if prompt is None:
        raise ConfigValidationError(f"shots[{idx}].prompt is required.")

    raw_model = (
        _optional_non_empty_str(raw_shot.get("model"), field=f"shots[{idx}].model")
        if "model" in raw_shot
        else defaults["model"]
    )
    resolved_model = VideoModel.from_cli(raw_model) if raw_model is not None else None
    if resolved_model is None and mode_str == "i2v":
        resolved_model = I2V_DEFAULT_MODEL

    aspect_str = (
        _optional_non_empty_str(raw_shot.get("aspect"), field=f"shots[{idx}].aspect")
        or defaults["aspect"]
        or "16:9"
    )
    aspect_enum = Aspect.from_cli(aspect_str)

    duration = (
        _parse_optional_int(raw_shot.get("duration"), field=f"shots[{idx}].duration")
        if "duration" in raw_shot
        else defaults["duration"]
    )
    resolution = (
        _optional_non_empty_str(raw_shot.get("resolution"), field=f"shots[{idx}].resolution")
        if "resolution" in raw_shot
        else defaults["resolution"]
    )
    if resolution is not None:
        resolution = resolution.lower()

    raw_count = raw_shot.get("count", 1)
    if isinstance(raw_count, bool) or not isinstance(raw_count, int):
        raise ConfigValidationError(f"shots[{idx}].count must be an integer.")

    initial_frame = (
        _require_existing_image(
            config_dir,
            raw_shot.get("initial_frame"),
            allowed_root=allowed_root,
            field=f"shots[{idx}].initial_frame",
            allow_parent_refs=allow_parent_refs,
        )
        if raw_shot.get("initial_frame") is not None
        else None
    )
    end_frame = (
        _require_existing_image(
            config_dir,
            raw_shot.get("end_frame"),
            allowed_root=allowed_root,
            field=f"shots[{idx}].end_frame",
            allow_parent_refs=allow_parent_refs,
        )
        if raw_shot.get("end_frame") is not None
        else None
    )

    raw_refs = raw_shot.get("reference_images")
    ref_paths: list[Path] = []
    if raw_refs is not None:
        if not isinstance(raw_refs, list):
            raise ConfigValidationError(f"shots[{idx}].reference_images must be a JSON array.")
        for r_idx, r_val in enumerate(raw_refs):
            ref_paths.append(
                _require_existing_image(
                    config_dir,
                    r_val,
                    allowed_root=allowed_root,
                    field=f"shots[{idx}].reference_images[{r_idx}]",
                    allow_parent_refs=allow_parent_refs,
                )
            )

    if raw_shot.get("output_file") is not None:
        target_file = _resolve_manifest_path(
            output_dir,
            raw_shot.get("output_file"),
            allowed_root=output_dir,
            field=f"shots[{idx}].output_file",
            allow_parent_refs=False,
        )
    else:
        raw_default_target = output_dir / f"{shot_id}.mp4"
        if raw_default_target.is_symlink():
            raise ConfigValidationError(
                f"shots[{idx}].output_file must not be a symlink: {raw_default_target}"
            )
        target_file = _ensure_within_root(
            raw_default_target.resolve(),
            root=output_dir,
            field=f"shots[{idx}].output_file",
        )

    if target_file == output_dir or target_file == config_path or target_file == report_path:
        raise ConfigValidationError(
            f"shots[{idx}].output_file collides with reserved path: {target_file}"
        )
    if target_file.suffix.lower() not in _ALLOWED_VIDEO_EXTENSIONS:
        allowed_vid = ", ".join(sorted(_ALLOWED_VIDEO_EXTENSIONS))
        raise ConfigValidationError(
            f"shots[{idx}].output_file must use an allowed video extension ({allowed_vid}), got {target_file.name!r}"
        )
    if target_file in seen_outputs:
        raise ConfigValidationError(f"Duplicate output_file {target_file} at shots[{idx}].")
    seen_outputs.add(target_file)

    if (
        target_file.is_symlink()
        or target_file.is_dir()
        or (target_file.exists() and not target_file.is_file())
    ):
        raise ConfigValidationError(
            f"shots[{idx}].output_file must be a regular file path: {target_file}"
        )
    if target_file.exists() and not resume and not overwrite:
        raise ConfigValidationError(
            f"shots[{idx}].output_file already exists (pass --resume to skip existing clips or --overwrite to replace): {target_file}"
        )

    req = GenerateVideoRequest(
        prompt=prompt,
        mode=Mode(mode_str),
        aspect=aspect_enum,
        model=resolved_model,
        duration=duration,
        resolution=resolution,
        count=raw_count,
        start_image=initial_frame,
        end_image=end_frame,
        reference_images=tuple(ref_paths),
    )

    return ShotPlan(
        shot_id=shot_id,
        mode=mode_str,
        prompt=prompt,
        model_label=resolved_model.value if resolved_model is not None else "flow-default",
        aspect_label=aspect_str,
        duration=duration,
        resolution=resolution,
        count=raw_count,
        initial_frame=initial_frame,
        end_frame=end_frame,
        reference_images=tuple(ref_paths),
        output_file=target_file,
        request=req,
    )


def _load_plan(args: argparse.Namespace) -> BatchPlan:
    raw_config = args.config.expanduser()
    config_path = raw_config.resolve()
    if args.project_root is not None:
        raw_root = args.project_root.expanduser()
        if raw_root.is_symlink():
            raise ConfigValidationError(f"--project-root must not be a symlink: {raw_root}")
        allowed_root = raw_root.resolve()
        if not allowed_root.is_dir():
            raise ConfigValidationError(f"--project-root must be an existing directory: {allowed_root}")
        _ensure_within_root(config_path, root=allowed_root, field="--config")
    else:
        if raw_config.is_symlink():
            _ensure_within_root(config_path, root=raw_config.parent.resolve(), field="--config")
        allowed_root = config_path.parent

    if not config_path.is_file():
        raise ConfigValidationError(f"Config file not found: {config_path}")
    try:
        raw_data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigValidationError(f"Failed to read/parse {config_path}: {exc}") from exc
    if not isinstance(raw_data, dict):
        raise ConfigValidationError("Manifest root must be a JSON object.")

    unknown = set(raw_data) - _ALLOWED_TOP_KEYS
    if unknown:
        raise ConfigValidationError(
            f"Unknown top-level key(s): {sorted(unknown)}. Allowed: {sorted(_ALLOWED_TOP_KEYS)}"
        )

    config_dir = config_path.parent
    allow_parent_refs = allowed_root != config_dir
    project_id = _optional_non_empty_str(
        args.project if args.project is not None else raw_data.get("project"),
        field="project",
    )
    if project_id is not None and not _FLOW_ID_RE.fullmatch(project_id):
        raise ConfigValidationError("project must match ^[A-Za-z0-9-]{1,128}$.")

    project_name = (
        _optional_non_empty_str(args.project_name, field="--project-name")
        or _optional_non_empty_str(raw_data.get("project_name"), field="project_name")
        or "colabflow-video-batch"
    )
    profile = _optional_non_empty_str(
        args.profile if args.profile is not None else raw_data.get("profile"),
        field="profile",
    )

    if args.output_dir is not None:
        raw_out = args.output_dir.expanduser()
        if raw_out.is_symlink():
            raise ConfigValidationError(f"--output-dir must not be a symlink: {raw_out}")
        output_dir = raw_out.resolve()
        _ensure_within_root(output_dir, root=allowed_root, field="--output-dir")
        _reject_symlink_inside_root(raw_out, root=allowed_root, field="--output-dir")
    elif raw_data.get("output_dir") is not None:
        output_dir = _resolve_manifest_path(
            config_dir,
            raw_data.get("output_dir"),
            allowed_root=allowed_root,
            field="output_dir",
            allow_parent_refs=allow_parent_refs,
        )
    else:
        default_out = config_dir / "videos"
        if default_out.is_symlink():
            raise ConfigValidationError(f"output_dir must not be a symlink: {default_out}")
        output_dir = _ensure_within_root(default_out.resolve(), root=allowed_root, field="output_dir")
    if output_dir.exists() and not output_dir.is_dir():
        raise ConfigValidationError(f"output_dir exists and is not a directory: {output_dir}")

    if args.report is not None:
        raw_report = args.report.expanduser()
        if raw_report.is_symlink():
            raise ConfigValidationError(f"--report must not be a symlink: {raw_report}")
        report_path = raw_report.resolve()
        _ensure_within_root(report_path, root=allowed_root, field="--report")
        _reject_symlink_inside_root(raw_report, root=allowed_root, field="--report")
        if report_path.suffix.lower() != ".json":
            raise ConfigValidationError(f"--report must use .json extension: {report_path.name!r}")
        if report_path == config_path:
            raise ConfigValidationError(f"--report must not overwrite manifest file: {report_path}")
    else:
        default_report = output_dir / "batch_video_report.json"
        if default_report.is_symlink():
            raise ConfigValidationError(f"report_path must not be a symlink: {default_report}")
        report_path = _ensure_within_root(
            default_report.resolve(), root=allowed_root, field="report_path"
        )
    if report_path.is_dir():
        raise ConfigValidationError(f"report_path must not be a directory: {report_path}")

    cfg_credits = raw_data.get("check_credits", True)
    if not isinstance(cfg_credits, bool):
        raise ConfigValidationError("check_credits must be a boolean.")
    check_credits = False if args.no_credits else cfg_credits

    jitter_seconds = _parse_jitter(args.jitter, raw_data.get("jitter_seconds"))

    defaults = {
        "model": _optional_non_empty_str(raw_data.get("model"), field="model"),
        "aspect": _optional_non_empty_str(raw_data.get("aspect"), field="aspect"),
        "duration": _parse_optional_int(raw_data.get("duration"), field="duration"),
        "resolution": _optional_non_empty_str(raw_data.get("resolution"), field="resolution"),
    }

    raw_shots = raw_data.get("shots")
    if not isinstance(raw_shots, list) or not raw_shots:
        raise ConfigValidationError("shots must be a non-empty JSON array.")

    seen_ids: set[str] = set()
    seen_outputs: set[Path] = set()
    shots = tuple(
        _build_shot_plan(
            raw_shot,
            idx,
            config_dir=config_dir,
            config_path=config_path,
            allowed_root=allowed_root,
            allow_parent_refs=allow_parent_refs,
            output_dir=output_dir,
            report_path=report_path,
            defaults=defaults,
            seen_ids=seen_ids,
            seen_outputs=seen_outputs,
            resume=args.resume,
            overwrite=args.overwrite,
        )
        for idx, raw_shot in enumerate(raw_shots)
    )

    return BatchPlan(
        config_path=config_path,
        allowed_root=allowed_root,
        project_id=project_id,
        project_name=project_name,
        profile=profile,
        output_dir=output_dir,
        report_path=report_path,
        check_credits=check_credits,
        jitter_seconds=jitter_seconds,
        shots=shots,
    )


def _is_resumable(path: Path) -> bool:
    return not path.is_symlink() and path.is_file() and path.stat().st_size > 0


def _dry_run_payload(plan: BatchPlan, *, resume: bool) -> dict[str, Any]:
    from gflow_cli.profile_store import resolve_profile

    resolved_profile = plan.profile
    if resolved_profile is None:
        try:
            resolved_profile = resolve_profile(None)
        except Exception:
            resolved_profile = None

    shot_rows: list[dict[str, Any]] = []
    for shot in plan.shots:
        resumed = resume and _is_resumable(shot.output_file)
        shot_rows.append(
            {
                "id": shot.shot_id,
                "mode": shot.mode,
                "model": shot.model_label,
                "aspect": shot.aspect_label,
                "duration": shot.duration,
                "resolution": shot.resolution,
                "count": shot.count,
                "initial_frame": str(shot.initial_frame) if shot.initial_frame else None,
                "end_frame": str(shot.end_frame) if shot.end_frame else None,
                "reference_images": [str(p) for p in shot.reference_images],
                "output_file": str(shot.output_file),
                "status": "resumed" if resumed else "planned",
            }
        )
    return {
        "status": "ok",
        "dry_run": True,
        "profile": resolved_profile,
        "allowed_root": str(plan.allowed_root),
        "project_id": plan.project_id,
        "project_name": plan.project_name,
        "output_dir": str(plan.output_dir),
        "report_path": str(plan.report_path),
        "check_credits": plan.check_credits,
        "jitter_seconds": plan.jitter_seconds,
        "desktop_hint": _DESKTOP_HINT,
        "shots": shot_rows,
    }


def _write_report(report_path: Path, payload: dict[str, Any]) -> None:
    if report_path.is_symlink():
        raise ConfigValidationError(f"Refusing to write report to symlink: {report_path}")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _move_output_file(
    src: Path,
    dst: Path,
    *,
    output_dir: Path,
    resume: bool,
    overwrite: bool,
) -> Path:
    resolved_dst = dst.resolve()
    _ensure_within_root(resolved_dst, root=output_dir, field="output_file")
    _reject_symlink_inside_root(dst, root=output_dir, field="output_file")
    if dst.is_symlink() or dst.is_dir():
        raise ConfigValidationError(f"Refusing to write output to symlink or directory: {dst}")
    if dst.exists() and not overwrite and not (resume and dst.is_file() and dst.stat().st_size == 0):
        raise ConfigValidationError(
            f"Refusing to overwrite existing output file without --resume or --overwrite: {dst}"
        )
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(src, dst)
    except OSError:
        tmp_dst = dst.with_name(dst.name + ".part")
        with src.open("rb") as f_in, tmp_dst.open("wb") as f_out:
            shutil.copyfileobj(f_in, f_out, 4 * 1024 * 1024)
        os.replace(tmp_dst, dst)
    return dst


async def _run_batch(plan: BatchPlan, args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    import structlog

    from gflow_cli.api.client import FlowApiClient
    from gflow_cli.config import get_settings
    from gflow_cli.data.models import OperationKind
    from gflow_cli.data.recorder import OperationRecorder, record_failed_operation_safe
    from gflow_cli.errors import FlowApiError, GFlowError, exit_code_for
    from gflow_cli.profile_store import resolve_profile
    from gflow_cli.refresh_resolver import wire_refresh_resolver
    from gflow_cli.storage import cloud_info_from_path

    log = structlog.get_logger(__name__)
    settings = get_settings()
    try:
        profile_name = resolve_profile(plan.profile)
    except Exception as exc:
        print(f"ERROR: Could not resolve gflow profile: {exc}", file=sys.stderr)
        return {"status": "error", "error": str(exc)}, 2

    profile_dir = settings.profile_subdir(profile_name)
    if not profile_dir.exists():
        msg = f"No session for profile {profile_name!r}; run `gflow auth login` first."
        print(f"ERROR: {msg}", file=sys.stderr)
        return {"status": "error", "error": msg}, 2

    plan.output_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "status": "running",
        "profile": profile_name,
        "project_id": plan.project_id,
        "project_name": plan.project_name,
        "output_dir": str(plan.output_dir),
        "credits_before": None,
        "credits_after": None,
        "credits_delta": None,
        "shots": [],
    }
    _write_report(plan.report_path, report)

    print(_DESKTOP_HINT, file=sys.stderr, flush=True)

    recorder = OperationRecorder.open(settings)
    exit_code = 0
    executed_any = False
    try:
        async with FlowApiClient(
            profile_dir=profile_dir, out_dir=plan.output_dir, settings=settings
        ) as client:
            if plan.check_credits:
                try:
                    info_before = await client.get_credits()
                    report["credits_before"] = info_before.credits
                    _write_report(plan.report_path, report)
                except Exception as exc:
                    log.warning("batch_video.credits_before_failed", error=type(exc).__name__)

            project_id = plan.project_id
            if project_id is None:
                project = await client.create_project(title=plan.project_name)
                project_id = project.project_id
                report["project_id"] = project_id
                _write_report(plan.report_path, report)

            for shot in plan.shots:
                if args.resume and _is_resumable(shot.output_file):
                    report["shots"].append(
                        {
                            "id": shot.shot_id,
                            "status": "resumed",
                            "output_file": str(shot.output_file),
                        }
                    )
                    _write_report(plan.report_path, report)
                    continue

                if executed_any:
                    if not await client.health_check():
                        raise RuntimeError(
                            "FlowApiClient health_check failed: browser context closed or off Flow."
                        )
                    if plan.jitter_seconds > 0:
                        await asyncio.sleep(plan.jitter_seconds)

                executed_any = True
                started_media_ids: list[str] = []
                started_at = time.monotonic()

                def _on_started(started: Any) -> None:
                    started_media_ids.append(started.media_id)
                    try:
                        recorder.record_started_video(
                            profile_name=profile_name,
                            profile_dir=profile_dir,
                            request=shot.request,
                            started=started,
                        )
                    except Exception as rec_exc:
                        log.warning(
                            "batch_video.record_started_failed",
                            shot_id=shot.shot_id,
                            error=type(rec_exc).__name__,
                        )

                try:
                    name_resolver = wire_refresh_resolver(
                        client, profile_name=profile_name, project_id=project_id
                    )
                    resolver_kw: dict[str, Any] = (
                        {} if name_resolver is None else {"name_resolver": name_resolver}
                    )
                    result = await client.generate_video(
                        req=shot.request,
                        project_id=project_id,
                        out_dir=plan.output_dir,
                        download=True,
                        on_started=_on_started,
                        **resolver_kw,
                    )
                    if result.local_path is not None and result.local_path.resolve() != shot.output_file:
                        moved = _move_output_file(
                            result.local_path,
                            shot.output_file,
                            output_dir=plan.output_dir,
                            resume=args.resume,
                            overwrite=args.overwrite,
                        )
                        result = replace(result, local_path=moved)

                    try:
                        recorder.record_completed_video(
                            profile_name=profile_name,
                            _profile_dir=profile_dir,
                            request=shot.request,
                            result=result,
                            cloud_storage_info=(
                                cloud_info_from_path(result.local_path)
                                if result.local_path is not None
                                else None
                            ),
                        )
                    except Exception as rec_exc:
                        log.warning(
                            "batch_video.record_completed_failed",
                            shot_id=shot.shot_id,
                            error=type(rec_exc).__name__,
                        )

                    if not result.status.succeeded:
                        reasons = (
                            ", ".join(result.status.failure_reasons)
                            or result.status.error_message
                            or "unknown reason"
                        )
                        raise FlowApiError(
                            f"Video generation failed for {shot.shot_id}: {reasons}",
                            next_action="reconcile",
                            operation_id=result.status.media_id,
                        )

                    report["shots"].append(
                        {
                            "id": shot.shot_id,
                            "status": "completed",
                            "media_id": result.status.media_id,
                            "workflow_id": result.workflow_id,
                            "quoted_credits": result.quoted_credits,
                            "elapsed_s": round(time.monotonic() - started_at, 2),
                            "output_file": str(result.local_path or shot.output_file),
                        }
                    )
                    _write_report(plan.report_path, report)
                except Exception as exc:
                    record_failed_operation_safe(
                        recorder,
                        logger=log,
                        profile_name=profile_name,
                        profile_dir=profile_dir,
                        command=f"video {shot.mode}",
                        mode=OperationKind(shot.mode),
                        exc=exc,
                        request=shot.request,
                        flow_project_id=project_id,
                        flow_media_ids=started_media_ids,
                    )
                    shot_exit = exit_code_for(exc) if isinstance(exc, GFlowError) else 1
                    if exit_code == 0:
                        exit_code = shot_exit
                    report["shots"].append(
                        {
                            "id": shot.shot_id,
                            "status": "failed",
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "exit_code": shot_exit,
                            "media_ids": started_media_ids,
                        }
                    )
                    _write_report(plan.report_path, report)
                    if not args.continue_on_error:
                        break

            if plan.check_credits and await client.health_check():
                try:
                    info_after = await client.get_credits()
                    report["credits_after"] = info_after.credits
                    if report["credits_before"] is not None:
                        report["credits_delta"] = report["credits_before"] - info_after.credits
                except Exception as exc:
                    log.warning("batch_video.credits_after_failed", error=type(exc).__name__)
    finally:
        recorder.close()

    report["status"] = "ok" if exit_code == 0 else "partial_or_failed"
    _write_report(plan.report_path, report)
    return report, exit_code


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _ensure_gflow_runtime()

    try:
        plan = _load_plan(args)
    except (ConfigValidationError, ValueError) as exc:
        if args.json:
            print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"[配置错误] {exc}", file=sys.stderr)
        return 11

    if args.dry_run:
        payload = _dry_run_payload(plan, resume=args.resume)
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(_DESKTOP_HINT)
            print(
                f"[预检通过] project={plan.project_id or '(新建: ' + plan.project_name + ')'} "
                f"镜头数={len(plan.shots)} 输出目录={plan.output_dir}"
            )
            for row in payload["shots"]:
                print(
                    f"  - {row['id']}: {row['mode']} {row['model']} {row['aspect']} "
                    f"[{row['status']}] -> {row['output_file']}"
                )
        return 0

    report, exit_code = asyncio.run(_run_batch(plan, args))
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"[批处理完成] 状态={report.get('status')} project={report.get('project_id')} "
            f"批前积分={report.get('credits_before')} 批后积分={report.get('credits_after')} "
            f"账单报告={plan.report_path}"
        )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
