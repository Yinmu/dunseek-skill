#!/usr/bin/env python3
"""Colab L4 / G4 / A100 环境初始化与 MiniMax-H3 权重永久缓存脚本。

运行于用户本人 Colab 实例内，优先通过 /content/.h3_rclone.conf 自动读写个人 Google Drive
`MiniMax-H3-Cache/models/`，避免每次新建云端机器反复弹窗和重复下载数十 GB 权重。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as importlib_metadata
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

COMFY_DIR = Path("/content/ComfyUI")
VHS_DIR = COMFY_DIR / "custom_nodes" / "ComfyUI-VideoHelperSuite"
SETUP_MARKER = Path("/content/.h3_comfyui_setup_v3")
DRIVE_ROOT = Path("/content/drive/MyDrive")
DRIVE_CACHE_MODELS = DRIVE_ROOT / "MiniMax-H3-Cache" / "models"
RCLONE_CONF = Path("/content/.h3_rclone.conf")
RCLONE_REMOTE = "h3drive:MiniMax-H3-Cache/models"
MANIFEST_PATH = Path("/content/h3_env_manifest.json")
SETUP_CONFIG_PATH = Path("/content/h3_setup_config.json")

COMFY_REPO = "https://github.com/Comfy-Org/ComfyUI.git"
COMFY_COMMIT = "82994d9cb928d3d88cbf1c0e02d87a715aca6398"
VHS_REPO = "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git"
VHS_COMMIT = "775ae691ecbab6a6d09a2c186f95d130cf8a10d3"

BASE_REPO = "Comfy-Org/MiniMax-H3"
BASE_MODEL_REV = "4b53a35191437de05370da548e59aeabe2a5a09a"
PYPI_INDEX_URL = "https://pypi.org/simple"
PIP_CONSTRAINTS_PATH = Path("/content/h3_pip_constraints.txt")
PROTECTED_PKGS = {"torch", "torchvision", "torchaudio", "triton"}
PINNED_COLAB_DEPS: dict[str, str] = {
    "aiohappyeyeballs": "2.7.1",
    "aiohttp": "3.14.5",
    "aiosignal": "1.4.0",
    "alembic": "1.20.1",
    "annotated-doc": "0.0.7",
    "annotated-types": "0.8.0",
    "anyio": "4.16.0",
    "attrs": "26.1.0",
    "av": "19.0.2",
    "blake3": "1.0.11",
    "certifi": "2026.11.20",
    "charset-normalizer": "3.5.3",
    "click": "8.5.1",
    "comfy-aimdo": "0.6.0",
    "comfy-angle": "0.1.1",
    "comfy-kitchen": "0.2.42",
    "comfyui-embedded-docs": "0.5.18",
    "comfyui-frontend-package": "1.60.3",
    "comfyui-workflow-templates": "0.11.124",
    "comfyui-workflow-templates-core": "0.3.414",
    "comfyui-workflow-templates-json": "0.1.149",
    "comfyui-workflow-templates-media-api": "0.3.84",
    "comfyui-workflow-templates-media-assets-01": "0.1.48",
    "comfyui-workflow-templates-media-assets-02": "0.1.36",
    "comfyui-workflow-templates-media-assets-03": "0.1.7",
    "comfyui-workflow-templates-media-image": "0.3.160",
    "comfyui-workflow-templates-media-other": "0.3.229",
    "comfyui-workflow-templates-media-video": "0.3.101",
    "einops": "0.8.2",
    "filelock": "4.3.2",
    "frozenlist": "1.8.0",
    "fsspec": "2026.9.0",
    "h11": "0.16.0",
    "hf-xet": "1.8.0",
    "httpcore2": "2.17.0",
    "httpx2": "2.17.0",
    "huggingface-hub": "2.5.0",
    "idna": "3.20",
    "imageio-ffmpeg": "0.8.2",
    "jinja2": "3.1.6",
    "kernels": "0.19.1",
    "kornia": "0.9.2",
    "kornia-rs": "0.2.0",
    "mako": "1.4.3",
    "markdown-it-py": "4.3.0",
    "markupsafe": "3.0.4",
    "mdurl": "0.1.2",
    "mpmath": "1.3.0",
    "multidict": "7.2.1",
    "networkx": "3.7",
    "numpy": "2.5.5",
    "opencv-python": "5.1.0.95",
    "packaging": "26.4",
    "pillow": "13.0.0",
    "propcache": "0.5.4",
    "protobuf": "7.36.2",
    "psutil": "7.2.2",
    "pydantic": "2.14.4",
    "pydantic-core": "2.50.5",
    "pydantic-settings": "2.16.3",
    "pygments": "2.21.0",
    "pyopengl": "3.1.10",
    "python-dotenv": "1.2.4",
    "pyyaml": "6.0.4",
    "regex": "2026.12.2",
    "requests": "2.34.2",
    "rich": "15.0.0",
    "safetensors": "0.8.0",
    "scipy": "1.18.1",
    "sentencepiece": "0.2.3",
    "setuptools": "84.2.1",
    "shellingham": "1.5.4",
    "simpleeval": "1.0.8",
    "spandrel": "0.4.2",
    "sqlalchemy": "2.1.9",
    "sympy": "1.14.0",
    "tokenizers": "0.23.3",
    "tomlkit": "0.15.3",
    "torchsde": "0.2.6",
    "tqdm": "4.70.1",
    "trampoline": "0.1.2",
    "transformers": "5.25.1",
    "truststore": "0.10.5",
    "typer": "0.29.3",
    "typing-extensions": "4.16.0",
    "typing-inspection": "0.4.5",
    "urllib3": "2.8.0",
    "yarl": "1.25.1",
}
PINNED_MODEL_SPECS: dict[str, tuple[int, str]] = {
    "diffusion_models/minimax_h3_fl2va_int8_convrot.safetensors": (
        34_038_892_334,
        "7ad4c73e6e378b822ffd1629f27f632d3787d95f5e468e3af958f98c58df96a5",
    ),
    "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors": (
        20_970_379_616,
        "e889202c41dafb67b10d67b97f0d8541508036a6090af23425a5c2615d03c47a",
    ),
    "diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors": (
        20_958_205_608,
        "12944c1f7791637e7de12208aef04da82bd26b95271b1b47d817364315ade993",
    ),
    "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors": (
        15_687_142_551,
        "35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6",
    ),
    "vae/minimax_h3_video_vae_fp16.safetensors": (
        5_207_808_496,
        "7c1f131492e7eddacaac9069a61b81bdd39de5cc96561e677c5eab1cdce5e522",
    ),
    "vae/minimax_h3_video_vae_int8_convrot.safetensors": (
        2_811_065_184,
        "52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e",
    ),
    "vae/minimax_h3_audio_vae_fp32.safetensors": (
        605_254_808,
        "8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48",
    ),
    "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors": (
        1_956_193_000,
        "2339acdf19bfe123f46b971ea35d367a84adb85de43627e1eceafa5a5b2b111e",
    ),
}

COPY_CHUNK_BYTES = 16 * 1024 * 1024
DRIVE_SAFETY_HEADROOM_BYTES = 2 * 2**30
SSD_SAFETY_HEADROOM_BYTES = 4 * 2**30


def _log(msg: str) -> None:
    print(msg, flush=True)


def _stream_process(proc: subprocess.Popen[str], *, label: str, heartbeat_s: float = 15.0) -> None:
    last_lines: list[str] = []
    done = threading.Event()

    def _reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            s = line.rstrip("\n")
            if s:
                last_lines.append(s)
                if len(last_lines) > 30:
                    del last_lines[:-30]
        done.set()

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    started = time.monotonic()
    last_beat = started
    while not done.is_set() or proc.poll() is None:
        now = time.monotonic()
        if now - last_beat >= heartbeat_s:
            tail = last_lines[-1] if last_lines else "执行中..."
            _log(f"[heartbeat] {label} ({now - started:.0f}s): {tail[:140]}")
            last_beat = now
        done.wait(timeout=1.0)
    t.join(timeout=2.0)
    rc = proc.wait()
    if rc != 0:
        tail_block = "\n".join(last_lines[-20:])
        raise RuntimeError(f"{label} 执行失败（退出码 {rc}）：\n{tail_block}")
    _log(f"[ok] {label} 完成（耗时 {time.monotonic() - started:.1f}s）")


def _run_apt(args: list[str], *, label: str) -> None:
    _log(f"[apt-get] {label}")
    proc = subprocess.Popen(
        ["apt-get", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    _stream_process(proc, label=label)


def _run_git(args: list[str], *, label: str, cwd: Path | None = None) -> str:
    _log(f"[git] {label}")
    res = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"git {label} 失败（{res.returncode}）：{res.stderr[-1500:]}")
    return res.stdout


def _canonical_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def _is_protected_pkg(name: str) -> bool:
    c = _canonical_pkg(name)
    return c in PROTECTED_PKGS or c.startswith(("nvidia-", "cuda-"))


def _protected_snapshot() -> dict[str, str]:
    snap: dict[str, str] = {}
    for dist in importlib_metadata.distributions():
        raw = dist.metadata.get("Name")
        if raw and _is_protected_pkg(raw):
            snap[_canonical_pkg(raw)] = str(dist.version)
    return dict(sorted(snap.items()))


def _write_pip_constraints() -> None:
    installed: dict[str, str] = {}
    for dist in importlib_metadata.distributions():
        raw = dist.metadata.get("Name")
        if not raw or not _is_protected_pkg(raw):
            continue
        installed[_canonical_pkg(raw)] = str(dist.version)
    pins = dict(PINNED_COLAB_DEPS)
    pins.update(installed)
    lines = [f"{k}=={v}" for k, v in sorted(pins.items())]
    PIP_CONSTRAINTS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(16 * 1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _install_comfyui_deps() -> None:
    before = _protected_snapshot()
    _write_pip_constraints()
    _log("[pip] 安装固定版本约束的 ComfyUI Python 依赖")
    proc = subprocess.Popen(
        [
            "python3",
            "-m",
            "pip",
            "install",
            "-q",
            "--index-url",
            PYPI_INDEX_URL,
            "-c",
            "/content/h3_pip_constraints.txt",
            "-r",
            "/content/ComfyUI/requirements.txt",
            "huggingface-hub==2.5.0",
            "hf-xet==1.8.0",
            "Pillow==13.0.0",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    _stream_process(proc, label="安装 ComfyUI Python 依赖")
    after = _protected_snapshot()
    if before != after:
        raise RuntimeError(f"受保护的 torch/triton 运行时版本发生变化：{before} -> {after}")


def _install_vhs_deps() -> None:
    before = _protected_snapshot()
    _write_pip_constraints()
    _log("[pip] 安装固定版本约束的 VideoHelperSuite 依赖")
    proc = subprocess.Popen(
        [
            "python3",
            "-m",
            "pip",
            "install",
            "-q",
            "--index-url",
            PYPI_INDEX_URL,
            "-c",
            "/content/h3_pip_constraints.txt",
            "-r",
            "/content/ComfyUI/custom_nodes/ComfyUI-VideoHelperSuite/requirements.txt",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    _stream_process(proc, label="安装 VideoHelperSuite 依赖")
    after = _protected_snapshot()
    if before != after:
        raise RuntimeError(f"受保护的 torch/triton 运行时版本发生变化：{before} -> {after}")


def _run_rclone_stream(args: list[str], *, label: str) -> None:
    _log(f"[rclone] {label}")
    proc = subprocess.Popen(
        ["rclone", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    _stream_process(proc, label=label)


def _ensure_system_tools(need_rclone: bool) -> None:
    required = ["aria2c", "ffmpeg", "ffprobe"] + (["rclone"] if need_rclone else [])
    missing = [t for t in required if not shutil.which(t)]
    if not missing:
        return
    _log(f"[setup] 通过 apt-get 安装缺失系统工具：{', '.join(missing)}")
    _run_apt(["update", "-qq"], label="更新 apt 索引")
    apt_pkgs = ["aria2", "ffmpeg"] + (["rclone"] if need_rclone else [])
    _run_apt(["install", "-y", "-qq", *apt_pkgs], label="安装系统依赖工具")
    for tool in required:
        if not shutil.which(tool):
            raise RuntimeError(f"安装后仍未在 PATH 找到必需工具：{tool}")


def _rclone_free_bytes() -> int:
    res = subprocess.run(
        ["rclone", "about", "h3drive:", "--json", "--config", str(RCLONE_CONF)],
        capture_output=True,
        text=True,
        check=True,
    )
    return int(json.loads(res.stdout).get("free", 10**15))


def _rclone_mkdir(rel_dir: str) -> None:
    target = f"{RCLONE_REMOTE}/{rel_dir}" if rel_dir else RCLONE_REMOTE
    subprocess.run(["rclone", "mkdir", target, "--config", str(RCLONE_CONF)], check=True)


def _rclone_remote_size(rel_remote: str) -> int | None:
    parts = rel_remote.rsplit("/", 1)
    if len(parts) == 2:
        parent, name = parts
        target = f"{RCLONE_REMOTE}/{parent}"
    else:
        name = parts[0]
        target = RCLONE_REMOTE
    res = subprocess.run(
        ["rclone", "lsjson", target, "--files-only", "--config", str(RCLONE_CONF)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        err_low = (res.stderr or "").lower()
        if res.returncode == 3 or "directory not found" in err_low or "not found" in err_low:
            return None
        raise RuntimeError(f"rclone lsjson 失败 ({res.returncode})：{res.stderr[-1000:]}")
    for item in json.loads(res.stdout or "[]"):
        if item.get("Name") == name and not item.get("IsDir"):
            return int(item.get("Size", 0))
    return None


def _rclone_pull(
    rel_remote: str,
    dst: Path,
    *,
    expected_size: int,
    expected_sha256: str = "",
    label: str,
) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        raise RuntimeError(f"拒绝写入符号链接目标：{dst}")
    with tempfile.TemporaryDirectory(dir=str(dst.parent), prefix=".h3rc_") as td:
        tmp_dst = Path(td) / "payload.tmp"
        _run_rclone_stream(
            [
                "copyto",
                f"{RCLONE_REMOTE}/{rel_remote}",
                str(tmp_dst),
                "--config",
                str(RCLONE_CONF),
                "--transfers=1",
                "--checkers=1",
                "--stats=15s",
                "--stats-one-line",
                "-v",
            ],
            label=label,
        )
        actual = tmp_dst.stat().st_size if tmp_dst.is_file() else -1
        if actual != expected_size:
            raise RuntimeError(f"rclone 拉取字节数不一致 ({rel_remote}): {actual} != {expected_size}")
        if expected_sha256:
            _log(f"[verify] 核验拉取模型 SHA-256：{dst.name}")
            actual_sha = _sha256_file(tmp_dst)
            if actual_sha != expected_sha256:
                raise RuntimeError(f"rclone 拉取 SHA-256 校验失败 ({rel_remote}): {actual_sha} != {expected_sha256}")
        if dst.is_symlink():
            raise RuntimeError(f"拒绝写入符号链接目标：{dst}")
        os.replace(tmp_dst, dst)


def _rclone_push(src: Path, rel_remote: str, *, expected_size: int, label: str) -> None:
    _run_rclone_stream(
        [
            "copyto",
            str(src),
            f"{RCLONE_REMOTE}/{rel_remote}",
            "--config",
            str(RCLONE_CONF),
            "--drive-chunk-size=64M",
            "--transfers=1",
            "--checkers=1",
            "--stats=15s",
            "--stats-one-line",
            "-v",
        ],
        label=label,
    )
    remote_sz = _rclone_remote_size(rel_remote)
    if remote_sz != expected_size:
        raise RuntimeError(f"rclone 上传核验失败 ({rel_remote}): 远端={remote_sz} != {expected_size}")


def _copy_sequential(
    src: Path,
    dst: Path,
    *,
    expected_size: int,
    expected_sha256: str = "",
    label: str,
    fsync: bool,
) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        raise RuntimeError(f"拒绝写入符号链接目标：{dst}")
    copied = 0
    started = time.monotonic()
    last_beat = started
    with tempfile.TemporaryDirectory(dir=str(dst.parent), prefix=".h3cp_") as td:
        tmp_dst = Path(td) / "payload.tmp"
        with src.open("rb") as f_in, tmp_dst.open("wb") as f_out:
            while True:
                buf = f_in.read(COPY_CHUNK_BYTES)
                if not buf:
                    break
                f_out.write(buf)
                copied += len(buf)
                now = time.monotonic()
                if now - last_beat >= 10.0:
                    pct = (copied / expected_size * 100.0) if expected_size > 0 else 0.0
                    mb_s = copied / (1024 * 1024) / max(0.1, now - started)
                    _log(f"[copy] {label}: {copied / 2**30:.2f}/{expected_size / 2**30:.2f} GiB ({pct:.1f}%, {mb_s:.1f} MiB/s)")
                    last_beat = now
            f_out.flush()
            if fsync:
                os.fsync(f_out.fileno())
        if expected_sha256:
            _log(f"[verify] 核验复制模型 SHA-256：{dst.name}")
            actual_sha = _sha256_file(tmp_dst)
            if actual_sha != expected_sha256:
                raise RuntimeError(f"复制 SHA-256 校验失败 ({dst}): {actual_sha} != {expected_sha256}")
        if dst.is_symlink():
            raise RuntimeError(f"拒绝写入符号链接目标：{dst}")
        os.replace(tmp_dst, dst)
    actual_size = dst.stat().st_size
    if actual_size != expected_size:
        raise RuntimeError(f"复制校验失败 ({dst}): {actual_size} != {expected_size}")
    _log(f"[copy-ok] {label} -> {dst} ({actual_size / 2**30:.2f} GiB)")


def _ensure_pinned_repo(repo_url: str, dst: Path, commit: str, *, label: str) -> None:
    if not dst.exists():
        _run_git(["clone", "--filter=blob:none", repo_url, str(dst)], label=f"克隆 {label}")
    dirty = _run_git(["-C", str(dst), "status", "--porcelain", "--untracked-files=no"], label=f"检查 {label} 工作区干净状态").strip()
    if dirty:
        raise RuntimeError(f"{label} 存在未清理改动：{dirty[:500]}")
    head = _run_git(["-C", str(dst), "rev-parse", "HEAD"], label=f"读取 {label} HEAD").strip()
    if head != commit:
        _run_git(["-C", str(dst), "fetch", "origin", commit], label=f"拉取 {label} 固定提交")
        _run_git(["-C", str(dst), "checkout", "--force", "--detach", commit], label=f"检出 {label} 固定提交")
    head2 = _run_git(["-C", str(dst), "rev-parse", "HEAD"], label=f"核验 {label} HEAD").strip()
    if head2 != commit:
        raise RuntimeError(f"{label} 提交校验不匹配：{head2} != {commit}")


def _ensure_comfyui() -> None:
    expected_marker = f"comfy={COMFY_COMMIT}\nvhs={VHS_COMMIT}\n"
    _ensure_pinned_repo(COMFY_REPO, COMFY_DIR, COMFY_COMMIT, label="ComfyUI")
    _ensure_pinned_repo(VHS_REPO, VHS_DIR, VHS_COMMIT, label="ComfyUI-VideoHelperSuite")
    if SETUP_MARKER.is_file() and SETUP_MARKER.read_text(encoding="utf-8", errors="replace") == expected_marker:
        _log("[setup] ComfyUI 与 VideoHelperSuite 提交核验通过，复用已安装依赖")
        return

    _install_comfyui_deps()
    _install_vhs_deps()
    SETUP_MARKER.write_text(expected_marker, encoding="utf-8")


def _download_hf_fallback(remote_name: str, local_models_dir: Path, expected_size: int, expected_sha256: str = "") -> Path:
    from huggingface_hub import hf_hub_download

    target = local_models_dir / remote_name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise RuntimeError(f"目标路径不允许为符号链接：{target}")

    with tempfile.TemporaryDirectory(dir=str(target.parent), prefix=".h3hf_") as stage_dir:
        stage_root = Path(stage_dir)
        staged_target = stage_root / remote_name
        error_box: list[BaseException] = []
        result_box: list[Path] = []
        done = threading.Event()

        def _worker() -> None:
            try:
                fetched = Path(
                    hf_hub_download(
                        repo_id=BASE_REPO,
                        filename=remote_name,
                        revision=BASE_MODEL_REV,
                        local_dir=str(stage_root),
                        token=False,
                    )
                )
                result_box.append(fetched)
            except BaseException as exc:  # noqa: BLE001
                error_box.append(exc)
            finally:
                done.set()

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        started = time.monotonic()
        last_beat = started
        blobs_dir = stage_root / ".cache" / "huggingface" / "download"

        while not done.is_set():
            now = time.monotonic()
            if now - last_beat >= 15.0:
                partial = staged_target.stat().st_size if staged_target.is_file() else 0
                if not partial and blobs_dir.is_dir():
                    for p in blobs_dir.rglob("*.incomplete"):
                        try:
                            partial += p.stat().st_size
                        except OSError:
                            pass
                _log(f"[hf-download] {remote_name}: 已耗时 {now - started:.0f}s, 已落盘 {partial / 2**30:.2f}/{expected_size / 2**30:.2f} GiB")
                last_beat = now
            done.wait(timeout=1.0)

        t.join(timeout=2.0)
        if error_box:
            raise RuntimeError(f"hf_hub_download 下载失败 ({remote_name}): {error_box[0]}") from error_box[0]
        fetched = result_box[0]
        if not fetched.is_file() or fetched.stat().st_size != expected_size:
            raise RuntimeError(f"hf_hub_download 文件校验失败：{fetched}")
        if expected_sha256:
            _log(f"[verify] 核验 hf_hub 模型 SHA-256：{target.name}")
            actual_sha = _sha256_file(fetched)
            if actual_sha != expected_sha256:
                raise RuntimeError(f"hf_hub_download SHA-256 校验失败 ({remote_name}): {actual_sha} != {expected_sha256}")
        if target.is_symlink():
            raise RuntimeError(f"目标路径不允许为符号链接：{target}")
        os.replace(fetched, target)
    _log(f"[download-ok] {remote_name} 下载完成")
    return target


def _download_with_aria2_or_hf(
    remote_name: str,
    local_models_dir: Path,
    expected_size: int,
    expected_sha256: str = "",
) -> Path:
    target = local_models_dir / remote_name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise RuntimeError(f"目标路径不允许为符号链接：{target}")

    url = f"https://huggingface.co/{BASE_REPO}/resolve/{BASE_MODEL_REV}/{remote_name}"
    _log(f"[aria2] 并发拉取模型 {remote_name}（{expected_size / 2**30:.2f} GiB）...")
    started = time.monotonic()
    with tempfile.TemporaryDirectory(dir=str(target.parent), prefix=".h3aria_") as stage_dir:
        staged_target = Path(stage_dir) / target.name
        proc = subprocess.Popen(
            [
                "aria2c",
                "-x",
                "16",
                "-s",
                "16",
                "-k",
                "1M",
                "--file-allocation=none",
                "--allow-overwrite=true",
                "--auto-file-renaming=false",
                "--console-log-level=warn",
                "-d",
                stage_dir,
                "-o",
                staged_target.name,
                url,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        tail_lines: list[str] = []
        done = threading.Event()

        def _reader() -> None:
            assert proc.stdout is not None
            for line in proc.stdout:
                s = line.strip()
                if s:
                    tail_lines.append(s)
                    if len(tail_lines) > 20:
                        del tail_lines[:-20]
            done.set()

        t = threading.Thread(target=_reader, daemon=True)
        t.start()
        last_beat = started
        while not done.is_set() or proc.poll() is None:
            now = time.monotonic()
            if now - last_beat >= 15.0:
                cur = staged_target.stat().st_size if staged_target.is_file() else 0
                pct = (cur / expected_size * 100.0) if expected_size > 0 else 0.0
                mb_s = cur / (1024 * 1024) / max(0.1, now - started)
                _log(f"[aria2] {target.name}: {cur / 2**30:.2f}/{expected_size / 2**30:.2f} GiB ({pct:.1f}%, ~{mb_s:.1f} MiB/s)")
                last_beat = now
            done.wait(timeout=1.0)
        t.join(timeout=2.0)
        rc = proc.wait()

        if rc == 0 and staged_target.is_file() and staged_target.stat().st_size == expected_size:
            sha_ok = (not expected_sha256) or (_sha256_file(staged_target) == expected_sha256)
            if sha_ok:
                if target.is_symlink():
                    raise RuntimeError(f"目标路径不允许为符号链接：{target}")
                os.replace(staged_target, target)
                _log(f"[aria2-ok] {remote_name} 拉取成功（{time.monotonic() - started:.1f}s）")
                return target
            _log(f"[warn] aria2c SHA-256 不一致 ({remote_name})，改用 huggingface_hub 重新拉取...")
        else:
            _log(f"[warn] aria2c 返回 rc={rc}，改用 huggingface_hub 续传...")

    return _download_hf_fallback(remote_name, local_models_dir, expected_size, expected_sha256)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Colab L4/G4/A100 端初始化：拉取固定版本 ComfyUI 并从 Google Drive 缓存或镜像准备 MiniMax-H3 权重。"
    )
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv: list[str] | None = None) -> int:
    _parse_args(argv)
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("当前 Colab 运行时未检测到 CUDA GPU，请使用带 GPU 的会话。")

    gpu_name = torch.cuda.get_device_name(0)
    vram_bytes = torch.cuda.get_device_properties(0).total_memory
    vram_gib = round(vram_bytes / 2**30, 2)
    cuda_ver = torch.version.cuda or "0"
    cuda_major = int(cuda_ver.split(".", 1)[0]) if cuda_ver else 0
    cap = list(torch.cuda.get_device_capability(0))

    use_rclone = RCLONE_CONF.is_file()
    use_fuse = (not use_rclone) and DRIVE_ROOT.is_dir()
    _log(f"[env] GPU={gpu_name} ({vram_gib:.2f} GiB VRAM, CUDA={cuda_ver}, 云盘后端={'rclone' if use_rclone else ('fuse' if use_fuse else 'none')})")
    _ensure_system_tools(need_rclone=use_rclone)

    if use_rclone:
        os.chmod(RCLONE_CONF, 0o600)
        _rclone_mkdir("")
        drive_free = _rclone_free_bytes()
        _log(f"[env] {RCLONE_REMOTE} 可用空间：{drive_free / 2**30:.2f} GiB")
    elif use_fuse:
        drive_free = shutil.disk_usage(DRIVE_ROOT).free
        _log(f"[env] {DRIVE_ROOT} 可用空间：{drive_free / 2**30:.2f} GiB")
    else:
        drive_free = 0
        _log("[warn] 未检测到 .h3_rclone.conf 与 Google Drive 挂载，本轮权重仅缓存于临时实例 SSD。")

    _ensure_comfyui()
    from huggingface_hub import get_hf_file_metadata, hf_hub_url

    setup_cfg: dict[str, Any] = {}
    if SETUP_CONFIG_PATH.is_file():
        setup_cfg = json.loads(SETUP_CONFIG_PATH.read_text(encoding="utf-8"))
    unpruned = bool(setup_cfg.get("unpruned", False))
    use_lora = bool(setup_cfg.get("use_lora", True))
    video_vae_fp16 = bool(setup_cfg.get("video_vae_fp16", False))

    use_int8_convrot = cuda_ver.startswith("13.")
    use_unpruned = bool(unpruned and use_int8_convrot and vram_gib >= 38.0)
    if unpruned and use_int8_convrot and not use_unpruned:
        _log(f"[warn] 当前卡显存 {vram_gib:.2f} GiB < 38 GiB，无法加载 31.70 GiB 非裁剪底模，自动回落 pruned 版。")

    if use_int8_convrot:
        diffusion_remote = (
            "diffusion_models/minimax_h3_fl2va_int8_convrot.safetensors"
            if use_unpruned
            else "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors"
        )
        video_vae_remote = (
            "vae/minimax_h3_video_vae_fp16.safetensors"
            if video_vae_fp16
            else "vae/minimax_h3_video_vae_int8_convrot.safetensors"
        )
    else:
        diffusion_remote = "diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors"
        video_vae_remote = "vae/minimax_h3_video_vae_fp16.safetensors"

    text_encoder_remote = "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
    audio_vae_remote = "vae/minimax_h3_audio_vae_fp32.safetensors"
    lora_remote = "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"

    specs = [
        (diffusion_remote, "diffusion_models"),
        (text_encoder_remote, "text_encoders"),
        (video_vae_remote, "vae"),
        (audio_vae_remote, "vae"),
    ]
    if use_lora:
        specs.append((lora_remote, "loras"))
    _log(
        f"[plan] unpruned={use_unpruned}, use_lora={use_lora}, "
        f"video_vae={'fp16' if video_vae_remote.endswith('fp16.safetensors') else 'int8_convrot'}"
    )

    metadata_list: list[dict[str, Any]] = []
    missing_drive_bytes = 0
    for remote_name, folder in specs:
        pinned = PINNED_MODEL_SPECS.get(remote_name)
        if pinned is not None:
            expected_size, expected_sha256 = pinned
        else:
            url = hf_hub_url(repo_id=BASE_REPO, filename=remote_name, revision=BASE_MODEL_REV)
            meta = get_hf_file_metadata(url)
            expected_size = int(meta.size or 0)
            expected_sha256 = ""
        if expected_size <= 0:
            raise RuntimeError(f"无法获取模型文件大小元数据：{remote_name}")
        filename = Path(remote_name).name
        local_file = COMFY_DIR / "models" / folder / filename
        if use_rclone:
            in_drive = _rclone_remote_size(f"{folder}/{filename}") == expected_size
            drive_ref = f"{RCLONE_REMOTE}/{folder}/{filename}"
        elif use_fuse:
            drive_path = DRIVE_CACHE_MODELS / folder / filename
            in_drive = drive_path.is_file() and drive_path.stat().st_size == expected_size
            drive_ref = str(drive_path)
        else:
            in_drive = False
            drive_ref = ""
        if (use_rclone or use_fuse) and not in_drive:
            missing_drive_bytes += expected_size
        metadata_list.append(
            {
                "remote_name": remote_name,
                "folder": folder,
                "filename": filename,
                "expected_size": expected_size,
                "expected_sha256": expected_sha256,
                "drive_file": drive_ref,
                "local_file": str(local_file),
                "in_drive": in_drive,
            }
        )
        _log(f"[plan] {remote_name}: {expected_size / 2**30:.2f} GiB (云盘命中={'是' if in_drive else '否'})")

    if (use_rclone or use_fuse) and missing_drive_bytes > 0:
        cur_free = _rclone_free_bytes() if use_rclone else shutil.disk_usage(DRIVE_ROOT).free
        if cur_free < missing_drive_bytes + DRIVE_SAFETY_HEADROOM_BYTES:
            raise RuntimeError(f"Google 云盘可用空间不足：当前 {cur_free / 2**30:.2f} GiB，需预留 {missing_drive_bytes / 2**30:.2f} GiB + 2 GiB。")

    ssd_free = shutil.disk_usage(Path("/content")).free
    missing_local_bytes = 0
    for item in metadata_list:
        lf = Path(item["local_file"])
        size_ok = lf.is_file() and not lf.is_symlink() and lf.stat().st_size == item["expected_size"]
        sha_ok = (not item["expected_sha256"]) or (size_ok and _sha256_file(lf) == item["expected_sha256"])
        if not (size_ok and sha_ok):
            missing_local_bytes += item["expected_size"]
    _log(
        f"[env] /content SSD 可用空间：{ssd_free / 2**30:.2f} GiB，"
        f"待落盘权重：{missing_local_bytes / 2**30:.2f} GiB"
    )
    if missing_local_bytes > 0 and ssd_free < missing_local_bytes + SSD_SAFETY_HEADROOM_BYTES:
        raise RuntimeError(
            f"/content SSD 可用空间不足：当前 {ssd_free / 2**30:.2f} GiB，"
            f"需预留 {missing_local_bytes / 2**30:.2f} GiB + 4 GiB。"
        )

    local_models_dir = COMFY_DIR / "models"
    staged_records: list[dict[str, Any]] = []
    for item in metadata_list:
        remote_name = item["remote_name"]
        expected_size = item["expected_size"]
        expected_sha256 = item["expected_sha256"]
        local_file = Path(item["local_file"])
        local_file.parent.mkdir(parents=True, exist_ok=True)
        size_ready = local_file.is_file() and not local_file.is_symlink() and local_file.stat().st_size == expected_size
        local_ready = size_ready and (not expected_sha256 or _sha256_file(local_file) == expected_sha256)

        if use_rclone:
            rel_remote = f"{item['folder']}/{item['filename']}"
            if item["in_drive"]:
                if local_ready:
                    staging_mode = "local_ssd_existing"
                else:
                    _rclone_pull(
                        rel_remote,
                        local_file,
                        expected_size=expected_size,
                        expected_sha256=expected_sha256,
                        label=f"Drive->SSD {item['filename']}",
                    )
                    staging_mode = "rclone_pulled_to_ssd"
            else:
                if not local_ready:
                    _download_with_aria2_or_hf(remote_name, local_models_dir, expected_size, expected_sha256)
                _rclone_push(local_file, rel_remote, expected_size=expected_size, label=f"SSD->Drive {item['filename']}")
                staging_mode = "hf_downloaded_and_cached_rclone"
        elif use_fuse:
            drive_file = Path(item["drive_file"])
            drive_file.parent.mkdir(parents=True, exist_ok=True)
            if item["in_drive"]:
                if not local_ready:
                    _copy_sequential(
                        drive_file,
                        local_file,
                        expected_size=expected_size,
                        expected_sha256=expected_sha256,
                        label=f"Drive->SSD {item['filename']}",
                        fsync=False,
                    )
                    staging_mode = "fuse_copied_to_ssd"
                else:
                    staging_mode = "local_ssd_existing"
            else:
                if not local_ready:
                    _download_with_aria2_or_hf(remote_name, local_models_dir, expected_size, expected_sha256)
                _copy_sequential(
                    local_file,
                    drive_file,
                    expected_size=expected_size,
                    expected_sha256=expected_sha256,
                    label=f"SSD->Drive {item['filename']}",
                    fsync=True,
                )
                staging_mode = "hf_downloaded_and_cached_fuse"
        else:
            if not local_ready:
                _download_with_aria2_or_hf(remote_name, local_models_dir, expected_size, expected_sha256)
            staging_mode = "ephemeral_local_ssd"

        if not local_file.is_file() or local_file.stat().st_size != expected_size:
            raise RuntimeError(f"模型落盘验证失败：{local_file}")
        if expected_sha256:
            _log(f"[verify] 核验模型 SHA-256：{item['filename']}")
            actual_sha256 = _sha256_file(local_file)
            if actual_sha256 != expected_sha256:
                with local_file.open("wb"):
                    pass
                raise RuntimeError(f"模型 SHA-256 校验失败 ({remote_name}): {actual_sha256} != {expected_sha256}")
        staged_records.append(
            {
                "remote_name": remote_name,
                "folder": item["folder"],
                "filename": item["filename"],
                "size_bytes": expected_size,
                "sha256": expected_sha256,
                "drive_file": item["drive_file"],
                "local_file": str(local_file),
                "staging_mode": staging_mode,
            }
        )

    manifest = {
        "gpu_name": gpu_name,
        "vram_bytes": vram_bytes,
        "vram_gib": vram_gib,
        "cuda_version": cuda_ver,
        "cuda_major": cuda_major,
        "gpu_capability": cap,
        "variant": ("int8_convrot_unpruned" if use_unpruned else "int8_convrot") if use_int8_convrot else "fp8_scaled",
        "unpruned": use_unpruned,
        "use_lora": use_lora,
        "video_vae_fp16": bool(video_vae_fp16 or not use_int8_convrot),
        "drive_backend": "rclone" if use_rclone else ("fuse" if use_fuse else "none"),
        "comfyui_dir": str(COMFY_DIR),
        "drive_cache_dir": RCLONE_REMOTE if use_rclone else (str(DRIVE_CACHE_MODELS) if use_fuse else ""),
        "models": {
            "diffusion": Path(diffusion_remote).name,
            "text_encoder": Path(text_encoder_remote).name,
            "video_vae": Path(video_vae_remote).name,
            "audio_vae": Path(audio_vae_remote).name,
            "lora": Path(lora_remote).name if use_lora else "",
        },
        "staged_files": staged_records,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _log(f"[done] 初始化完成，已写入环境清单：{MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
