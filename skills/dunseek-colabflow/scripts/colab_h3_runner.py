#!/usr/bin/env python3
"""Dunseek ColabFlow MiniMax-H3 本机编排入口。

在单个唯一命名的 Google Colab GPU 会话内完成环境准备、可选 Google Drive 长期免弹窗权重读写、
单镜/多镜 MiniMax-H3 音画同生推理、SHA-256 分块回传、可选三段去刺耳 EQ 后处理，以及
finally 强制停机释放实例。全脚本仅依赖 Python 标准库与本地 colab / ffmpeg / ffprobe CLI。
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SKILL_SCRIPTS_DIR = Path(__file__).resolve().parent
CTL_SCRIPT = SKILL_SCRIPTS_DIR / "h3_remote_ctl.py"
SETUP_SCRIPT = SKILL_SCRIPTS_DIR / "h3_remote_setup.py"
INFER_SCRIPT = SKILL_SCRIPTS_DIR / "h3_remote_infer.py"
T4_SCRIPT = SKILL_SCRIPTS_DIR / "h3_remote_t4.py"

UPLOAD_DIRECT_MAX_BYTES = 8 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 256 * 1024
DOWNLOAD_DIRECT_MAX_BYTES = 12 * 1024 * 1024
DOWNLOAD_CHUNK_BYTES = 3 * 1024 * 1024

ALLOWED_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp"})
ALLOWED_OUTPUT_EXTENSIONS = frozenset({".mp4"})
ALLOWED_MODES = frozenset({"t2va", "i2va", "fl2va"})
ALLOWED_GPU_REQUESTS = frozenset({"auto", "high", "max", "best", "L4", "A100", "H100", "G4", "T4"})
ALLOWED_DRIVE_MODES = frozenset({"auto", "rclone", "mount", "ephemeral"})
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
MIN_STEPS, MAX_STEPS = 1, 50
MAX_SEED = (1 << 63) - 1
MIN_LORA_STRENGTH, MAX_LORA_STRENGTH = 0.0, 2.0
MIN_CRF, MAX_CRF = 0, 51


class H3ConfigError(ValueError):
    """清单或路径边界校验失败异常。"""


@dataclass(frozen=True)
class H3ShotSpec:
    shot_id: str
    mode: str
    prompt: str
    first_frame: Path | None
    last_frame: Path | None
    width: int | None
    height: int | None
    duration_seconds: float
    steps: int | None
    seed: int
    lora_strength: float
    crf: int
    cache_video_to_drive: bool
    output_file: Path


@dataclass(frozen=True)
class H3Plan:
    config_path: Path
    allowed_root: Path
    output_dir: Path
    report_path: Path
    session_config_path: Path
    rclone_conf: Path | None
    drive_mode: str
    gpu_requested: str
    session_override: str
    unpruned: bool
    use_lora: bool
    video_vae_fp16: bool
    shots: tuple[H3ShotSpec, ...]


def _ensure_within_root(resolved: Path, *, root: Path, field: str) -> Path:
    if not resolved.is_relative_to(root):
        raise H3ConfigError(f"{field} 越界逃逸允许的项目根目录 {root}：{resolved}")
    return resolved


def _reject_symlink(candidate: Path, *, root: Path, field: str) -> None:
    if candidate.is_symlink():
        raise H3ConfigError(f"{field} 不允许为符号链接：{candidate}")
    cur = Path(os.path.abspath(candidate))
    while True:
        if cur == root or cur.parent == cur:
            break
        if cur.is_symlink():
            raise H3ConfigError(f"{field} 路径中间包含符号链接：{cur}")
        cur = cur.parent


def _resolve_safe_input(raw: str, *, base_dir: Path, root: Path, field: str) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        p = base_dir / p
    _reject_symlink(p, root=root, field=field)
    resolved = _ensure_within_root(p.resolve(), root=root, field=field)
    if not resolved.is_file():
        raise H3ConfigError(f"{field} 文件不存在：{resolved}")
    if resolved.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        raise H3ConfigError(f"{field} 仅允许常见图片格式 {sorted(ALLOWED_IMAGE_EXTENSIONS)}：{resolved}")
    return resolved


def _resolve_safe_output(raw: str, *, base_dir: Path, root: Path, field: str, allow_ext: frozenset[str] | None = None) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        p = base_dir / p
    _reject_symlink(p, root=root, field=field)
    resolved = _ensure_within_root(p.resolve(), root=root, field=field)
    if allow_ext and resolved.suffix.lower() not in allow_ext:
        raise H3ConfigError(f"{field} 后缀不合法（要求 {sorted(allow_ext)}）：{resolved}")
    return resolved


def _require_strict_int(val: Any, *, field: str, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise H3ConfigError(f"{field} 必须为整数：{val!r}")
    if val < min_val or val > max_val:
        raise H3ConfigError(f"{field} 超出允许范围 [{min_val}, {max_val}]：{val}")
    return val


def _require_strict_float(val: Any, *, field: str, min_val: float, max_val: float) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise H3ConfigError(f"{field} 必须为有限数字：{val!r}")
    num = float(val)
    if not math.isfinite(num) or num < min_val or num > max_val:
        raise H3ConfigError(f"{field} 超出有限范围 [{min_val}, {max_val}]：{val!r}")
    return num


def _require_strict_bool(val: Any, *, field: str) -> bool:
    if not isinstance(val, bool):
        raise H3ConfigError(f"{field} 必须为布尔值 true/false：{val!r}")
    return val


def _atomic_install_file(src_file: Path, dst_path: Path, *, root: Path, field: str, mode: int | None = None) -> None:
    """Safely replace dst_path via a TemporaryDirectory staging file inside dst_path.parent."""
    _reject_symlink(dst_path, root=root, field=field)
    if dst_path.is_dir():
        raise H3ConfigError(f"{field} 目标不能是目录：{dst_path}")
    resolved_dst = _ensure_within_root(dst_path.resolve(), root=root, field=field)
    resolved_dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(resolved_dst.parent), prefix=".h3stage_") as td:
        tmp_path = Path(td) / "payload.tmp"
        with tmp_path.open("wb") as f_out, src_file.open("rb") as f_in:
            shutil.copyfileobj(f_in, f_out, 4 * 1024 * 1024)
            f_out.flush()
            os.fsync(f_out.fileno())
        if mode is not None:
            os.chmod(tmp_path, mode)
        _reject_symlink(resolved_dst, root=root, field=field)
        if resolved_dst.is_symlink():
            raise H3ConfigError(f"{field} 不允许为符号链接：{resolved_dst}")
        os.replace(tmp_path, resolved_dst)


def _write_bytes_atomic(dst_path: Path, data: bytes, *, root: Path, field: str, mode: int | None = None) -> None:
    _reject_symlink(dst_path, root=root, field=field)
    if dst_path.is_dir():
        raise H3ConfigError(f"{field} 目标不能是目录：{dst_path}")
    resolved_dst = _ensure_within_root(dst_path.resolve(), root=root, field=field)
    resolved_dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(resolved_dst.parent), prefix=".h3write_") as td:
        tmp_path = Path(td) / "payload.tmp"
        with tmp_path.open("wb") as f_out:
            f_out.write(data)
            f_out.flush()
            os.fsync(f_out.fileno())
        if mode is not None:
            os.chmod(tmp_path, mode)
        _reject_symlink(resolved_dst, root=root, field=field)
        if resolved_dst.is_symlink():
            raise H3ConfigError(f"{field} 不允许为符号链接：{resolved_dst}")
        os.replace(tmp_path, resolved_dst)


def _align_frames(duration_seconds: float) -> int:
    req = max(5, round(duration_seconds * 24))
    return req + (5 - req % 17) % 17


def _load_plan(args: argparse.Namespace) -> H3Plan:
    raw_config = Path(args.config).expanduser()
    if raw_config.is_symlink():
        raise H3ConfigError(f"--config 不允许为符号链接：{raw_config}")
    config_path = raw_config.resolve()
    if not config_path.is_file():
        raise H3ConfigError(f"找不到任务配置文件：{config_path}")
    manifest_dir = config_path.parent
    if args.project_root:
        raw_root = Path(args.project_root).expanduser()
        if raw_root.is_symlink():
            raise H3ConfigError(f"--project-root 不允许为符号链接：{raw_root}")
        allowed_root = raw_root.resolve()
    else:
        allowed_root = manifest_dir
    if not allowed_root.is_dir():
        raise H3ConfigError(f"--project-root 不是有效目录：{allowed_root}")
    _reject_symlink(raw_config, root=allowed_root, field="--config")
    _ensure_within_root(config_path, root=allowed_root, field="--config")

    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise H3ConfigError("任务 JSON 顶层必须为对象。")

    out_dir_raw = str(raw.get("output_dir", ".")).strip() or "."
    output_dir = _resolve_safe_output(out_dir_raw, base_dir=manifest_dir, root=allowed_root, field="output_dir")

    session_cfg_raw = str(raw.get("session_config", ".colab_h3_sessions.json")).strip()
    session_config_path = _resolve_safe_output(session_cfg_raw, base_dir=manifest_dir, root=allowed_root, field="session_config")

    rclone_conf: Path | None = None
    if args.rclone_conf:
        rp = Path(args.rclone_conf)
        if not rp.is_absolute():
            rp = manifest_dir / rp
        _reject_symlink(rp, root=allowed_root, field="--rclone-conf")
        rclone_resolved = _ensure_within_root(rp.resolve(), root=allowed_root, field="--rclone-conf")
        if not rclone_resolved.is_file():
            raise H3ConfigError(f"--rclone-conf 文件不存在：{rclone_resolved}")
        rclone_conf = rclone_resolved

    drive_mode = args.drive_mode or str(raw.get("drive_mode", "auto")).strip() or "auto"
    if drive_mode not in ALLOWED_DRIVE_MODES:
        raise H3ConfigError(f"不支持的 drive_mode={drive_mode!r}，可选={sorted(ALLOWED_DRIVE_MODES)}")
    if drive_mode == "rclone" and rclone_conf is None:
        raise H3ConfigError("--drive-mode rclone 需要同时通过 --rclone-conf 提供有效的 Google Drive 配置文件。")

    gpu_req = args.gpu or str(raw.get("gpu", "auto")).strip() or "auto"
    if gpu_req == "ultra":
        raise H3ConfigError("gpu='ultra' 已更名为 'max'（无需 Ultra 订阅，但 A100/L4 是否可分配取决于实时可用性与配额），请改传 --gpu max。")
    if gpu_req not in ALLOWED_GPU_REQUESTS:
        raise H3ConfigError(f"不支持的 gpu 配置 {gpu_req!r}，可选={sorted(ALLOWED_GPU_REQUESTS)}")
    session_override = args.session.strip()
    if session_override and not SAFE_ID_RE.fullmatch(session_override):
        raise H3ConfigError(f"--session 仅允许字母数字开头及 ._-（1~96 位）：{session_override!r}")
    unpruned = bool(args.unpruned or _require_strict_bool(raw.get("unpruned", False), field="unpruned"))
    use_lora = False if args.no_lora else _require_strict_bool(raw.get("use_lora", True), field="use_lora")
    video_vae_fp16 = bool(args.fp16_vae or _require_strict_bool(raw.get("video_vae_fp16", False), field="video_vae_fp16"))
    raw_shots = raw.get("shots")
    if raw_shots is None:
        raw_shots = [raw]
    if not isinstance(raw_shots, list) or not raw_shots:
        raise H3ConfigError("清单必须包含至少 1 条镜头配置（顶层单镜或 shots 数组）。")

    shots: list[H3ShotSpec] = []
    seen_ids: set[str] = set()
    seen_outputs: set[Path] = set()
    for idx, item in enumerate(raw_shots, 1):
        if not isinstance(item, dict):
            raise H3ConfigError(f"shots[{idx}] 必须为对象。")
        shot_id = str(item.get("id", f"shot_{idx:02d}")).strip()
        if not SAFE_ID_RE.fullmatch(shot_id) or ".." in shot_id:
            raise H3ConfigError(f"shots[{idx}].id 仅允许字母数字开头及 ._-（不含 '..'）：{shot_id!r}")
        if shot_id in seen_ids:
            raise H3ConfigError(f"镜头 id 重复：{shot_id}")
        seen_ids.add(shot_id)

        mode = str(item.get("mode", raw.get("mode", "t2va"))).strip().lower()
        if mode not in ALLOWED_MODES:
            raise H3ConfigError(f"{shot_id} 的 mode={mode!r} 不合法，仅支持 t2va / i2va / fl2va。")
        prompt = str(item.get("prompt", "")).strip()
        if not prompt:
            raise H3ConfigError(f"{shot_id} 的 prompt 不能为空。")

        ff_raw = item.get("first_frame")
        lf_raw = item.get("last_frame")
        ff_path = _resolve_safe_input(str(ff_raw), base_dir=manifest_dir, root=allowed_root, field=f"{shot_id}.first_frame") if ff_raw else None
        lf_path = _resolve_safe_input(str(lf_raw), base_dir=manifest_dir, root=allowed_root, field=f"{shot_id}.last_frame") if lf_raw else None
        if mode == "i2va" and ff_path is None:
            raise H3ConfigError(f"{shot_id} 设为 i2va 模式，必须提供 first_frame。")
        if mode == "fl2va" and (ff_path is None or lf_path is None):
            raise H3ConfigError(f"{shot_id} 设为 fl2va 模式，必须同时提供 first_frame 与 last_frame。")

        w_val = item.get("width", raw.get("width"))
        h_val = item.get("height", raw.get("height"))
        width = _require_strict_int(w_val, field=f"{shot_id}.width", min_val=32, max_val=1344) if w_val is not None else None
        height = _require_strict_int(h_val, field=f"{shot_id}.height", min_val=32, max_val=1344) if h_val is not None else None
        if (width is None) != (height is None):
            raise H3ConfigError(f"{shot_id} 的 width 与 height 必须成对设置。")
        if width is not None and height is not None:
            if width % 32 != 0 or height % 32 != 0:
                raise H3ConfigError(f"{shot_id} 分辨率必须为 32 的倍数：{width}x{height}")
            if width * height > 1344 * 768:
                raise H3ConfigError(f"{shot_id} 分辨率总像素超过 1344x768 上限：{width}x{height}")

        dur = _require_strict_float(
            item.get("duration_seconds", raw.get("duration_seconds", 5.2)),
            field=f"{shot_id}.duration_seconds",
            min_val=4.0,
            max_val=15.0,
        )

        steps_val = item.get("steps", raw.get("steps"))
        steps = _require_strict_int(steps_val, field=f"{shot_id}.steps", min_val=MIN_STEPS, max_val=MAX_STEPS) if steps_val is not None else None
        seed = _require_strict_int(
            item.get("seed", raw.get("seed", 757358688076800 + idx)),
            field=f"{shot_id}.seed",
            min_val=0,
            max_val=MAX_SEED,
        )
        lora_strength = _require_strict_float(
            item.get("lora_strength", raw.get("lora_strength", 1.0)),
            field=f"{shot_id}.lora_strength",
            min_val=MIN_LORA_STRENGTH,
            max_val=MAX_LORA_STRENGTH,
        )
        crf = _require_strict_int(
            item.get("crf", raw.get("crf", 19)),
            field=f"{shot_id}.crf",
            min_val=MIN_CRF,
            max_val=MAX_CRF,
        )
        cache_vid = _require_strict_bool(
            item.get("cache_video_to_drive", raw.get("cache_video_to_drive", False)),
            field=f"{shot_id}.cache_video_to_drive",
        )

        out_raw = str(item.get("output_file", f"{shot_id}.mp4")).strip()
        out_path = _resolve_safe_output(
            out_raw,
            base_dir=output_dir,
            root=allowed_root,
            field=f"{shot_id}.output_file",
            allow_ext=ALLOWED_OUTPUT_EXTENSIONS,
        )
        if out_path in seen_outputs:
            raise H3ConfigError(f"{shot_id} 输出路径与其他镜头冲突：{out_path}")
        seen_outputs.add(out_path)
        if out_path.is_dir():
            raise H3ConfigError(f"{shot_id}.output_file 不能是目录：{out_path}")
        if out_path.exists() and not args.overwrite and not (args.resume and out_path.is_file() and out_path.stat().st_size > 0):
            raise H3ConfigError(f"{shot_id} 输出文件已存在且未传 --overwrite/--resume：{out_path}")

        shots.append(
            H3ShotSpec(
                shot_id=shot_id,
                mode=mode,
                prompt=prompt,
                first_frame=ff_path,
                last_frame=lf_path,
                width=width,
                height=height,
                duration_seconds=dur,
                steps=steps,
                seed=seed,
                lora_strength=lora_strength,
                crf=crf,
                cache_video_to_drive=cache_vid,
                output_file=out_path,
            )
        )

    if gpu_req == "T4":
        if unpruned:
            raise H3ConfigError("T4 GGUF 路径仅支持 Pruned Q4_K_M 权重，不支持 --unpruned；完整版请改用 --gpu high 或 --gpu max。")
        if (not use_lora) or any(s.lora_strength <= 0.0 for s in shots):
            raise H3ConfigError("T4 GGUF 路径仅支持 Turbo LoRA 加速（要求 use_lora=true 且全部镜头 lora_strength > 0）；无 LoRA 档请改用 --gpu high 或 --gpu max。")

    report_path = _resolve_safe_output(
        "h3_batch_report.json",
        base_dir=output_dir,
        root=allowed_root,
        field="report_path",
    )
    if report_path.is_dir():
        raise H3ConfigError(f"report_path 不能是目录：{report_path}")
    return H3Plan(
        config_path=config_path,
        allowed_root=allowed_root,
        output_dir=output_dir,
        report_path=report_path,
        session_config_path=session_config_path,
        rclone_conf=rclone_conf,
        drive_mode=drive_mode,
        gpu_requested=gpu_req,
        session_override=session_override,
        unpruned=unpruned,
        use_lora=use_lora,
        video_vae_fp16=video_vae_fp16,
        shots=tuple(shots),
    )


def _run_colab_short(
    config_path: Path,
    args: list[str],
    *,
    timeout: float = 45.0,
    retries: int = 3,
    env_overrides: dict[str, str] | None = None,
    input_text: str | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            proc = subprocess.run(
                ["colab", "--config", str(config_path), *args],
                input=input_text,
                text=True,
                capture_output=True,
                timeout=timeout,
                env=env,
            )
            if proc.returncode == 0 or not check:
                return proc
            last_exc = RuntimeError(
                f"colab 命令失败 ({proc.returncode}): {' '.join(args)}\nSTDOUT:\n{proc.stdout[-1200:]}\nSTDERR:\n{proc.stderr[-1200:]}"
            )
        except subprocess.TimeoutExpired:
            last_exc = RuntimeError(f"colab 命令超过 {timeout}s 超时：{' '.join(args)}")
        if attempt < retries:
            time.sleep(2.0 * (attempt + 1))
    assert last_exc is not None
    raise last_exc


def _stream_colab(
    config_path: Path,
    args: list[str],
    *,
    env_overrides: dict[str, str] | None = None,
    timeout: float | None = None,
) -> None:
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(["colab", "--config", str(config_path), *args], text=True, env=env, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"colab 命令返回非零退出码 ({proc.returncode})：{' '.join(args)}")


def _try_assign_gpu(
    config_path: Path,
    new_args: list[str],
    *,
    env_overrides: dict[str, str] | None = None,
    timeout: float | None = None,
) -> None:
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        ["colab", "--config", str(config_path), *new_args],
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
    )
    if proc.stdout:
        sys.stdout.write(proc.stdout)
        sys.stdout.flush()
    if proc.stderr:
        sys.stderr.write(proc.stderr)
        sys.stderr.flush()
    if proc.returncode != 0:
        combined = "\n".join(part for part in (proc.stdout[-1200:], proc.stderr[-1200:]) if part).strip()
        raise RuntimeError(f"colab 命令返回非零退出码 ({proc.returncode})：{' '.join(new_args)}\n{combined}")


def _exec_ctl(
    config_path: Path,
    session: str,
    env_vars: dict[str, str],
    *,
    timeout: float = 45.0,
    retries: int = 4,
) -> dict[str, Any]:
    args = ["exec", "-s", session, "-f", str(CTL_SCRIPT), "--timeout", "30"]
    for k, v in env_vars.items():
        args.extend(["--env", f"{k}={v}"])
    res = _run_colab_short(config_path, args, timeout=timeout, retries=retries)
    text = res.stdout + "\n" + res.stderr
    m = re.search(r"H3_CTL_JSON_BEGIN\s*(\{.*?\})\s*H3_CTL_JSON_END", text, re.DOTALL)
    if not m:
        raise RuntimeError(f"远端控制输出缺少 JSON 标记：\n{text[-2000:]}")
    return json.loads(m.group(1))


def _run_detached_stage(
    config_path: Path,
    session: str,
    *,
    remote_script: str,
    state_path: str,
    log_path: str,
    poll_interval: float = 20.0,
    max_wait: float = 3600.0,
    max_poll_errors: int = 5,
) -> dict[str, Any]:
    print(f"[stage] 后台拉起远端脚本：{remote_script}")
    start_state = _exec_ctl(
        config_path,
        session,
        {
            "H3_CTL_ACTION": "start",
            "H3_CTL_SCRIPT": remote_script,
            "H3_CTL_STATE": state_path,
            "H3_CTL_LOG": log_path,
        },
        timeout=45.0,
        retries=3,
    )
    print(f"[stage] 已在独立会话启动 pid={start_state.get('pid')} state={start_state.get('state')}")

    started = time.monotonic()
    last_tail_line = ""
    consecutive_errors = 0
    while time.monotonic() - started < max_wait:
        time.sleep(poll_interval)
        try:
            st = _exec_ctl(
                config_path,
                session,
                {
                    "H3_CTL_ACTION": "poll",
                    "H3_CTL_STATE": state_path,
                    "H3_CTL_LOG": log_path,
                    "H3_CTL_TAIL": "25",
                },
                timeout=45.0,
                retries=3,
            )
            consecutive_errors = 0
        except Exception as exc:  # noqa: BLE001
            consecutive_errors += 1
            print(f"[warn] 轮询短暂异常 ({consecutive_errors}/{max_poll_errors}): {exc}")
            if consecutive_errors >= max_poll_errors:
                raise
            continue

        tail = st.get("log_tail") or []
        if tail and tail[-1] != last_tail_line:
            last_tail_line = tail[-1]
            print(f"[remote {time.monotonic() - started:.0f}s] {last_tail_line}")
        else:
            print(f"[remote {time.monotonic() - started:.0f}s] state={st.get('state')}")

        state_val = st.get("state")
        if state_val == "done":
            return st
        if state_val in {"failed", "crashed", "missing"}:
            tail_block = "\n".join(tail)
            raise RuntimeError(f"远端脚本 {remote_script} 异常结束 state={state_val} rc={st.get('rc')}:\n{tail_block}")

    raise TimeoutError(f"远端脚本 {remote_script} 执行超过 {max_wait}s")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(4 * 1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _upload_file(config_path: Path, session: str, local_path: Path, remote_path: str) -> None:
    size = local_path.stat().st_size
    if size <= UPLOAD_DIRECT_MAX_BYTES:
        try:
            _stream_colab(config_path, ["upload", "-s", session, str(local_path), remote_path], timeout=90)
            return
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 直接上传 {local_path.name} 失败，改用分块传输：{exc}")
    offset = 0
    with local_path.open("rb") as f:
        while True:
            chunk = f.read(UPLOAD_CHUNK_BYTES)
            if not chunk:
                break
            _exec_ctl(
                config_path,
                session,
                {
                    "H3_CTL_ACTION": "write_chunk",
                    "H3_CTL_PATH": remote_path,
                    "H3_CTL_OFFSET": str(offset),
                    "H3_CTL_B64": base64.b64encode(chunk).decode("ascii"),
                },
                timeout=45.0,
                retries=3,
            )
            offset += len(chunk)


def _download_file(config_path: Path, session: str, remote_path: str, local_path: Path) -> None:
    if local_path.is_symlink():
        raise H3ConfigError(f"下载目标不允许为符号链接：{local_path}")
    local_path.parent.mkdir(parents=True, exist_ok=True)
    st = _exec_ctl(
        config_path,
        session,
        {"H3_CTL_ACTION": "stat", "H3_CTL_PATH": remote_path},
        timeout=45.0,
        retries=3,
    )
    if not st.get("exists"):
        raise FileNotFoundError(f"远端文件不存在：{remote_path}")
    size = int(st["size"])
    expected_sha = str(st["sha256"])

    if size <= DOWNLOAD_DIRECT_MAX_BYTES:
        with tempfile.TemporaryDirectory(dir=str(local_path.parent), prefix=".h3dldir_") as dl_tmpdir:
            tmp_direct = Path(dl_tmpdir) / "payload.bin"
            try:
                _stream_colab(config_path, ["download", "-s", session, remote_path, str(tmp_direct)], timeout=90)
                if tmp_direct.is_file() and _sha256_file(tmp_direct) == expected_sha:
                    stage_path = Path(dl_tmpdir) / "payload.stage"
                    with stage_path.open("wb") as f_out, tmp_direct.open("rb") as f_in:
                        shutil.copyfileobj(f_in, f_out, 4 * 1024 * 1024)
                        f_out.flush()
                        os.fsync(f_out.fileno())
                    if local_path.is_symlink():
                        raise H3ConfigError(f"下载目标不允许为符号链接：{local_path}")
                    os.replace(stage_path, local_path)
                    return
            except H3ConfigError:
                raise
            except Exception as exc:  # noqa: BLE001
                print(f"[warn] 直接拉取 {remote_path} 失败，改用分块 SHA-256 拉取：{exc}")

    with tempfile.TemporaryDirectory(dir=str(local_path.parent), prefix=".h3part_") as chunk_tmpdir:
        tmp_path = Path(chunk_tmpdir) / "payload.part"
        offset = 0
        with tmp_path.open("wb") as f:
            while offset < size:
                chunk_res = _exec_ctl(
                    config_path,
                    session,
                    {
                        "H3_CTL_ACTION": "read_chunk",
                        "H3_CTL_PATH": remote_path,
                        "H3_CTL_OFFSET": str(offset),
                        "H3_CTL_LENGTH": str(DOWNLOAD_CHUNK_BYTES),
                    },
                    timeout=45.0,
                    retries=3,
                )
                data = base64.b64decode(chunk_res["b64"])
                if not data:
                    break
                f.write(data)
                offset += len(data)
            f.flush()
            os.fsync(f.fileno())
        actual_sha = _sha256_file(tmp_path)
        if actual_sha != expected_sha:
            raise RuntimeError(f"拉回文件 SHA-256 校验失败 ({local_path}): {actual_sha} != {expected_sha}")
        if local_path.is_symlink():
            raise H3ConfigError(f"下载目标不允许为符号链接：{local_path}")
        os.replace(tmp_path, local_path)


def _sync_rclone_conf_up(config_path: Path, session: str, rclone_conf: Path | None) -> bool:
    if rclone_conf is None or not rclone_conf.is_file():
        return False
    _upload_file(config_path, session, rclone_conf, "/content/.h3_rclone.conf")
    _run_colab_short(
        config_path,
        ["exec", "-s", session],
        input_text="import os; os.chmod('/content/.h3_rclone.conf', 0o600)\n",
        timeout=30,
        retries=3,
    )
    print("[drive] 已上传长期 .rclone.conf -> /content/.h3_rclone.conf (0600)，跳过网页挂盘弹窗。")
    return True


def _sync_rclone_conf_back(config_path: Path, session: str, rclone_conf: Path | None, *, root: Path) -> None:
    if rclone_conf is None or not rclone_conf.is_file() or rclone_conf.is_symlink():
        return
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir) / ".rclone.conf.pull"
        try:
            _download_file(config_path, session, "/content/.h3_rclone.conf", tmp)
            if tmp.is_file() and tmp.stat().st_size > 20:
                text = tmp.read_text(encoding="utf-8", errors="replace")
                if "[h3drive]" in text and "token" in text:
                    _write_bytes_atomic(rclone_conf, tmp.read_bytes(), root=root, field="--rclone-conf", mode=0o600)
                    print("[drive] 已同步刷新后的 Google Drive 凭证回本机 (0600)。")
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 回传刷新 .rclone.conf 失败（不影响下次运行）：{exc}")


def _parse_usage(text: str) -> dict[str, Any]:
    bal_m = re.search(r"Current balance:\s*([\d,]+(?:\.\d+)?)\s+compute units", text)
    rate_m = re.search(r"Usage rate:\s*([\d,]+(?:\.\d+)?)\s*/\s*hr", text)
    active_m = re.search(r"Active assignments:\s*(\d+)", text)
    return {
        "balance": float(bal_m.group(1).replace(",", "")) if bal_m else None,
        "rate_per_hr": float(rate_m.group(1).replace(",", "")) if rate_m else None,
        "active_assignments": int(active_m.group(1)) if active_m else None,
        "raw": text.strip(),
    }


def _apply_eq_polish(raw_mp4: Path, out_mp4: Path) -> bool:
    if not shutil.which("ffmpeg"):
        print("[warn] 本机未检测到 ffmpeg，保留未 EQ 调音的原片。")
        return False
    with tempfile.TemporaryDirectory() as eq_tmpdir:
        tmp_out = Path(eq_tmpdir) / "eq_out.mp4"
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_mp4),
                "-c:v",
                "copy",
                "-af",
                "equalizer=f=2100:t=q:w=1.4:g=-2.5,equalizer=f=3100:t=q:w=1.4:g=-3.0,highpass=f=45",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(tmp_out),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not tmp_out.is_file() or tmp_out.stat().st_size == 0:
            print(f"[warn] 本地 EQ 后处理失败，保留原始音频：{proc.stderr[-400:]}")
            return False
        with out_mp4.open("wb") as f_out, tmp_out.open("rb") as f_in:
            shutil.copyfileobj(f_in, f_out, 4 * 1024 * 1024)
        return True


def _probe_local_mp4(mp4_path: Path) -> dict[str, Any] | None:
    if not shutil.which("ffprobe"):
        return None
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return json.loads(proc.stdout)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dunseek ColabFlow MiniMax-H3 本机编排入口：在唯一命名 Colab GPU 会话内完成单镜/多镜音画同生生成与停机释放。"
    )
    parser.add_argument("--config", required=True, help="任务清单 JSON 路径（支持单镜或 shots 多镜配置）。")
    parser.add_argument("--project-root", default="", help="允许读写的项目根目录（默认为配置文件所在目录）。")
    parser.add_argument(
        "--gpu",
        default="",
        choices=["", "auto", "high", "max", "best", "L4", "A100", "H100", "G4", "T4"],
        help="Colab GPU 档位（auto 按 L4->A100->G4->T4；high 仅尝试 L4->A100->G4；max 仅尝试 A100->G4 不降级；best 按 A100->G4->L4；T4 走三阶段进程隔离路线）。",
    )
    parser.add_argument("--unpruned", action="store_true", help="在 A100/H100 大显存卡上启用 31.70 GiB 非裁剪完整版 MiniMax-H3（默认用 pruned 版）。")
    parser.add_argument("--no-lora", action="store_true", help="关闭 8 步蒸馏 Turbo LoRA，改用默认 20 步原生无蒸馏采样。")
    parser.add_argument("--fp16-vae", action="store_true", help="强制使用全精度 fp16 Video VAE 解码。")
    parser.add_argument("--no-high-mem", action="store_true", help="创建 A100/H100 实例时不附加 --high-mem。")
    parser.add_argument("--rclone-conf", default="", help="可选：本机 Google Drive .rclone.conf 路径（须位于项目根目录内）。")
    parser.add_argument(
        "--drive-mode",
        default="",
        choices=["", "auto", "rclone", "mount", "ephemeral"],
        help="云盘后端模式：auto（有 .rclone.conf 走 rclone，否则走实例 SSD 临时缓存不弹窗）、rclone、mount（显式触发网页挂盘）或 ephemeral。",
    )
    parser.add_argument("--session", default="", help="显式指定唯一 Colab 会话名（不传则自动生成防冲突后缀）。")
    parser.add_argument("--eq-polish", action="store_true", help="拉回 MP4 后使用本机 ffmpeg 执行三段人声去刺耳 EQ 后处理。")
    parser.add_argument("--resume", action="store_true", help="断点续跑：跳过已存在且非空的目标 MP4。")
    parser.add_argument("--overwrite", action="store_true", help="显式允许覆盖已有目标 MP4。")
    parser.add_argument("--dry-run", action="store_true", help="仅做本地清单与路径安全预检，不连接 Colab。")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果摘要。")
    return parser.parse_args(argv)


def _print_cost_summary(plan: H3Plan) -> None:
    print(
        f"[plan] 即将申请 Colab GPU（gpu={plan.gpu_requested}, unpruned={plan.unpruned}, "
        f"use_lora={plan.use_lora}, fp16_vae={plan.video_vae_fp16}, drive_mode={plan.drive_mode}）："
    )
    for s in plan.shots:
        steps_eff = s.steps if s.steps is not None else (6 if plan.gpu_requested == "T4" else (8 if (plan.use_lora and s.lora_strength > 0.0) else 20))
        res_str = f"{s.width}x{s.height}" if s.width and s.height else ("864x480(T4默认)" if plan.gpu_requested == "T4" else "1344x768(或按显存自适应)")
        print(
            f"  - {s.shot_id}: {s.mode} | {res_str} | {s.duration_seconds}s ({_align_frames(s.duration_seconds)}帧) "
            f"| steps={steps_eff}, crf={s.crf}, lora_strength={s.lora_strength}, cache_video_to_drive={s.cache_video_to_drive}"
        )


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        plan = _load_plan(args)
    except (H3ConfigError, json.JSONDecodeError, ValueError) as exc:
        if args.json:
            print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"[配置错误] {exc}")
        return 11

    if args.dry_run:
        summary = {
            "status": "dry_run_ok",
            "gpu_requested": plan.gpu_requested,
            "drive_mode": plan.drive_mode,
            "unpruned": plan.unpruned,
            "use_lora": plan.use_lora,
            "video_vae_fp16": plan.video_vae_fp16,
            "rclone_conf": str(plan.rclone_conf) if plan.rclone_conf else None,
            "output_dir": str(plan.output_dir),
            "shots": [
                {
                    "id": s.shot_id,
                    "mode": s.mode,
                    "width": s.width or ("864 (T4默认)" if plan.gpu_requested == "T4" else "960/1344 (按卡自适应)"),
                    "height": s.height or ("480 (T4默认)" if plan.gpu_requested == "T4" else "544/768 (按卡自适应)"),
                    "duration_seconds": s.duration_seconds,
                    "aligned_frames_24fps": _align_frames(s.duration_seconds),
                    "steps": s.steps if s.steps is not None else (6 if plan.gpu_requested == "T4" else (8 if (plan.use_lora and s.lora_strength > 0.0) else 20)),
                    "seed": s.seed,
                    "lora_strength": s.lora_strength,
                    "crf": s.crf,
                    "cache_video_to_drive": s.cache_video_to_drive,
                    "first_frame": str(s.first_frame) if s.first_frame else None,
                    "last_frame": str(s.last_frame) if s.last_frame else None,
                    "output_file": str(s.output_file),
                }
                for s in plan.shots
            ],
        }
        if args.json:
            print(json.dumps(summary, indent=2, ensure_ascii=False))
        else:
            print(
                f"[预检通过] 目标 GPU={plan.gpu_requested}，云盘模式={plan.drive_mode}，"
                f"unpruned={plan.unpruned}，use_lora={plan.use_lora}，fp16_vae={plan.video_vae_fp16}，"
                f"共 {len(plan.shots)} 个镜头，输出目录={plan.output_dir}"
            )
            for row in summary["shots"]:
                print(
                    f"  - {row['id']}: {row['mode']} | {row['duration_seconds']}s ({row['aligned_frames_24fps']}帧@24fps, {row['steps']}步, crf={row['crf']}, cache_video={row['cache_video_to_drive']}) -> {row['output_file']}"
                )
        return 0

    if not shutil.which("colab"):
        print("[错误] PATH 中未找到 colab 命令，请先安装 google-colab-cli==0.8.0 并执行 colab usage 完成授权。")
        return 12

    plan.output_dir.mkdir(parents=True, exist_ok=True)
    session = plan.session_override or f"colabflow-h3-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    usage_before = _parse_usage(_run_colab_short(plan.session_config_path, ["usage"], timeout=30, retries=2).stdout)
    print(f"[usage-before] 算力余额={usage_before['balance']} CU，活跃实例={usage_before['active_assignments']}")
    _print_cost_summary(plan)

    t4_incompatible = (not plan.use_lora) or plan.unpruned or any(s.lora_strength <= 0.0 for s in plan.shots)
    attempted_session = False
    created_session = False
    cleanup_verified = False
    selected_gpu = plan.gpu_requested
    use_rclone_active = False
    shot_reports: list[dict[str, Any]] = []
    cleanup_details: dict[str, Any] = {
        "stop_rc": None,
        "stop_error": "",
        "sessions_rc": None,
        "sessions_error": "",
    }
    run_exc: BaseException | None = None
    cleanup_interrupt: BaseException | None = None
    try:
        if plan.gpu_requested == "auto":
            if t4_incompatible:
                candidates = ["L4", "A100", "G4"]
                print("[plan] 当前配置启用了 --no-lora / lora_strength<=0 或 --unpruned，已从 auto 候选中排除 T4，仅尝试 L4/A100/G4。")
            else:
                candidates = ["L4", "A100", "G4", "T4"]
        elif plan.gpu_requested == "high":
            candidates = ["L4", "A100", "G4"]
        elif plan.gpu_requested == "max":
            candidates = ["A100", "G4"]
        elif plan.gpu_requested == "best":
            candidates = ["A100", "G4", "L4"]
        else:
            candidates = [plan.gpu_requested]
        last_exc: Exception | None = None
        attempted_session = True
        for idx, gpu in enumerate(candidates):
            is_last = idx == len(candidates) - 1
            env_ovr = {
                "COLAB_CLI_ASSIGN_RETRIES": "3",
                "COLAB_CLI_RETRY_BACKOFF": "10",
            }
            new_args = ["new", "-s", session, "--gpu", gpu]
            if not args.no_high_mem and gpu in {"G4", "A100", "H100"}:
                new_args.append("--high-mem")
            try:
                _try_assign_gpu(plan.session_config_path, new_args, env_overrides=env_ovr)
                selected_gpu = gpu
                created_session = True
                break
            except RuntimeError as exc:
                last_exc = exc
                if "--high-mem" in new_args and "Backend rejected accelerator" not in str(exc):
                    try:
                        _try_assign_gpu(plan.session_config_path, ["new", "-s", session, "--gpu", gpu], env_overrides=env_ovr)
                        selected_gpu = gpu
                        created_session = True
                        break
                    except RuntimeError as exc2:
                        last_exc = exc2
                if not is_last:
                    print(f"[warn] {gpu} 暂不可用，继续尝试下一档 GPU...")
        if not created_session:
            assert last_exc is not None
            raise last_exc

        if plan.drive_mode in {"auto", "rclone"} and plan.rclone_conf is not None:
            use_rclone_active = _sync_rclone_conf_up(plan.session_config_path, session, plan.rclone_conf)
        elif plan.drive_mode == "mount":
            _stream_colab(plan.session_config_path, ["drivemount", "-s", session, "/content/drive"])
        else:
            print(f"[drive] 未启用持久云盘（drive_mode={plan.drive_mode}），本轮权重与成品仅在本次临时 GPU SSD 复用，免弹窗直跑。")

        _upload_file(plan.session_config_path, session, CTL_SCRIPT, "/content/h3_remote_ctl.py")
        is_t4 = selected_gpu == "T4"
        if is_t4 and t4_incompatible:
            raise H3ConfigError("T4 GGUF 路径仅支持 Pruned + Turbo LoRA（use_lora=true 且 lora_strength > 0），拒绝在 T4 上静默降级运行不兼容配置。")
        if is_t4:
            _upload_file(plan.session_config_path, session, T4_SCRIPT, "/content/h3_remote_t4.py")
        else:
            with tempfile.TemporaryDirectory() as setup_tmp:
                setup_cfg_path = Path(setup_tmp) / "h3_setup_config.json"
                setup_cfg_path.write_text(
                    json.dumps(
                        {
                            "unpruned": plan.unpruned,
                            "use_lora": plan.use_lora,
                            "video_vae_fp16": plan.video_vae_fp16,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                _upload_file(plan.session_config_path, session, setup_cfg_path, "/content/h3_setup_config.json")
            _upload_file(plan.session_config_path, session, SETUP_SCRIPT, "/content/h3_remote_setup.py")
            _upload_file(plan.session_config_path, session, INFER_SCRIPT, "/content/h3_remote_infer.py")
            _run_detached_stage(
                plan.session_config_path,
                session,
                remote_script="/content/h3_remote_setup.py",
                state_path="/content/h3_setup_state.json",
                log_path="/content/h3_setup.log",
                poll_interval=20.0,
                max_wait=2400.0,
            )

        for shot in plan.shots:
            if args.resume and shot.output_file.is_file() and shot.output_file.stat().st_size > 0:
                print(f"[resume] 跳过已存在镜头：{shot.shot_id}")
                shot_reports.append({"id": shot.shot_id, "status": "skipped_existing", "output_file": str(shot.output_file)})
                continue

            shot_use_lora = bool(plan.use_lora and shot.lora_strength > 0.0)
            job_payload: dict[str, Any] = {
                "mode": shot.mode,
                "prompt": shot.prompt,
                "width": shot.width if shot.width is not None else (864 if is_t4 else 1344),
                "height": shot.height if shot.height is not None else (480 if is_t4 else 768),
                "duration_seconds": shot.duration_seconds,
                "steps": shot.steps if shot.steps is not None else (6 if is_t4 else (8 if shot_use_lora else 20)),
                "use_lora": shot_use_lora,
                "seed": shot.seed,
                "lora_strength": shot.lora_strength,
                "crf": shot.crf,
                "cache_video_to_drive": shot.cache_video_to_drive,
                "timeout_seconds": 5000,
                "filename_prefix": shot.shot_id,
            }
            if shot.first_frame is not None:
                job_payload["first_frame"] = "/content/input_first_frame.png"
                _upload_file(plan.session_config_path, session, shot.first_frame, "/content/input_first_frame.png")
            if shot.last_frame is not None:
                job_payload["last_frame"] = "/content/input_last_frame.png"
                _upload_file(plan.session_config_path, session, shot.last_frame, "/content/input_last_frame.png")

            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_dir = Path(tmpdir)
                staged_job = tmp_dir / "h3_job.json"
                staged_job.write_text(json.dumps(job_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                _upload_file(plan.session_config_path, session, staged_job, "/content/h3_job.json")

                remote_script = "/content/h3_remote_t4.py" if is_t4 else "/content/h3_remote_infer.py"
                _run_detached_stage(
                    plan.session_config_path,
                    session,
                    remote_script=remote_script,
                    state_path=f"/content/h3_{shot.shot_id}_state.json",
                    log_path=f"/content/h3_{shot.shot_id}.log",
                    poll_interval=25.0 if is_t4 else 15.0,
                    max_wait=5400.0,
                )

                raw_tmp = tmp_dir / "h3_raw.mp4"
                _download_file(plan.session_config_path, session, "/content/h3_output.mp4", raw_tmp)
                result_local = tmp_dir / "h3_result.json"
                _download_file(plan.session_config_path, session, "/content/h3_result.json", result_local)
                remote_result = json.loads(result_local.read_text(encoding="utf-8"))

                eq_applied = False
                final_src = raw_tmp
                if args.eq_polish:
                    eq_tmp = tmp_dir / "h3_eq.mp4"
                    eq_applied = _apply_eq_polish(raw_tmp, eq_tmp)
                    if eq_applied and eq_tmp.is_file() and eq_tmp.stat().st_size > 0:
                        final_src = eq_tmp

                _atomic_install_file(
                    final_src,
                    shot.output_file,
                    root=plan.allowed_root,
                    field=f"{shot.shot_id}.output_file",
                )

            probe_local = _probe_local_mp4(shot.output_file)
            shot_reports.append(
                {
                    "id": shot.shot_id,
                    "status": "completed",
                    "output_file": str(shot.output_file),
                    "eq_polish_applied": eq_applied,
                    "remote_result": remote_result,
                    "local_ffprobe": probe_local,
                }
            )
    except BaseException as exc:  # noqa: BLE001
        run_exc = exc
    finally:
        if created_session and use_rclone_active:
            try:
                _sync_rclone_conf_back(plan.session_config_path, session, plan.rclone_conf, root=plan.allowed_root)
            except BaseException as exc:  # noqa: BLE001
                if isinstance(exc, (KeyboardInterrupt, SystemExit)) and cleanup_interrupt is None:
                    cleanup_interrupt = exc
                print(f"[warn] 回写刷新的 .rclone.conf 失败（不阻塞停机清理）：{type(exc).__name__}: {exc}")
        if attempted_session:
            print(f"[cleanup] 正在按唯一会话名停机销毁并核验：{session}")
            stop_proc: subprocess.CompletedProcess[str] | None = None
            sess_proc: subprocess.CompletedProcess[str] | None = None
            try:
                stop_proc = _run_colab_short(
                    plan.session_config_path,
                    ["stop", "-s", session],
                    timeout=45,
                    retries=3,
                    check=False,
                )
                cleanup_details["stop_rc"] = stop_proc.returncode
            except BaseException as exc:  # noqa: BLE001
                if isinstance(exc, (KeyboardInterrupt, SystemExit)) and cleanup_interrupt is None:
                    cleanup_interrupt = exc
                cleanup_details["stop_error"] = f"{type(exc).__name__}: {exc}"
                print(f"[warn] stop -s {session} 执行异常，仍将继续执行 colab sessions 核验：{type(exc).__name__}: {exc}")

            try:
                sess_proc = _run_colab_short(
                    plan.session_config_path,
                    ["sessions"],
                    timeout=30,
                    retries=3,
                    check=False,
                )
                cleanup_details["sessions_rc"] = sess_proc.returncode
            except BaseException as exc:  # noqa: BLE001
                if isinstance(exc, (KeyboardInterrupt, SystemExit)) and cleanup_interrupt is None:
                    cleanup_interrupt = exc
                cleanup_details["sessions_error"] = f"{type(exc).__name__}: {exc}"

            cleanup_verified = (
                sess_proc is not None
                and sess_proc.returncode == 0
                and re.search(rf"(?m)(?:^|\s){re.escape(session)}(?:\s|$)", sess_proc.stdout) is None
            )
            if cleanup_verified:
                print(f"[cleanup] 已核验会话 {session} 不再处于活跃列表。")
            else:
                print(
                    f"[error] 无法确认会话 {session} 已停机（stop_rc={cleanup_details['stop_rc']}, "
                    f"stop_error={cleanup_details['stop_error'] or 'none'}, "
                    f"sessions_rc={cleanup_details['sessions_rc']}, "
                    f"sessions_error={cleanup_details['sessions_error'] or 'none'}），"
                    f"禁止上报 session_closed，请立即手动执行：colab stop -s {session} && colab sessions"
                )

    try:
        usage_after = _parse_usage(_run_colab_short(plan.session_config_path, ["usage"], timeout=30, retries=2).stdout)
    except BaseException as exc:  # noqa: BLE001
        if isinstance(exc, (KeyboardInterrupt, SystemExit)) and cleanup_interrupt is None:
            cleanup_interrupt = exc
        print(f"[warn] 查询任务后 colab usage 失败：{type(exc).__name__}: {exc}")
        usage_after = {"balance": None, "active_assignments": None, "raw": ""}
    cu_delta = (
        round(usage_before["balance"] - usage_after["balance"], 4)
        if usage_before["balance"] is not None and usage_after["balance"] is not None
        else None
    )
    if attempted_session and not cleanup_verified:
        final_status = "cleanup_unverified"
    elif run_exc is not None:
        final_status = "failed"
    else:
        final_status = "ok"
    report = {
        "status": final_status,
        "session": session,
        "session_cleanup_verified": cleanup_verified,
        "cleanup_details": cleanup_details,
        "error": f"{type(run_exc).__name__}: {run_exc}" if run_exc is not None else "",
        "gpu_requested": plan.gpu_requested,
        "gpu_selected": selected_gpu,
        "usage_before": usage_before,
        "usage_after": usage_after,
        "cu_spent": cu_delta,
        "shots": shot_reports,
    }
    _write_bytes_atomic(
        plan.report_path,
        (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
        root=plan.allowed_root,
        field="report_path",
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif final_status == "ok":
        print(f"[done] 全部镜头处理完毕（GPU={selected_gpu}, 实耗算力={cu_delta} CU），账单已保存：{plan.report_path}")
    elif final_status == "cleanup_unverified":
        print(f"[error] 云端会话清理未通过 fail-closed 核验（session={session}），账单已保存：{plan.report_path}")

    if attempted_session and not cleanup_verified:
        return 13
    if isinstance(run_exc, (KeyboardInterrupt, SystemExit)):
        raise run_exc
    if cleanup_interrupt is not None:
        raise cleanup_interrupt
    if run_exc is not None:
        raise run_exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
