#!/usr/bin/env python3
"""Dunseek ColabFlow 本地环境预检脚本。

不自动登录、不关闭遥测、不查询余额、不启动浏览器、不创建云端会话。
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path


def _emit(status: str, text: str) -> None:
    print(f"{status}  {text}")


def _which(name: str) -> Path | None:
    found = shutil.which(name)
    return Path(found) if found else None


def _run_gflow_version(timeout: float = 8.0) -> tuple[int | None, str]:
    try:
        completed = subprocess.run(
            ["gflow", "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return None, "超时"
    except OSError as exc:
        return None, exc.__class__.__name__
    lines = (completed.stdout or completed.stderr or "").strip().splitlines()
    return completed.returncode, (lines[0][:120] if lines else "")


def _run_rclone_version(timeout: float = 8.0) -> tuple[int | None, str]:
    try:
        completed = subprocess.run(
            ["rclone", "version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return None, "超时"
    except OSError as exc:
        return None, exc.__class__.__name__
    lines = (completed.stdout or completed.stderr or "").strip().splitlines()
    return completed.returncode, (lines[0][:120] if lines else "")


def _run_tool_version(tool: str, timeout: float = 8.0) -> bool:
    try:
        if tool == "ffmpeg":
            proc = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
            return proc.returncode == 0
        if tool == "ffprobe":
            proc = subprocess.run(
                ["ffprobe", "-version"],
                capture_output=True,
                text=True,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
            return proc.returncode == 0
    except (subprocess.TimeoutExpired, OSError):
        return False
    return False


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dunseek ColabFlow 本地环境预检：检查 CLI 工具、依赖、密钥与缓存配置，不触发登录或扣费。"
    )
    parser.add_argument(
        "--mode",
        choices=["flow", "h3", "hybrid"],
        default="flow",
        help="预检模式：flow（默认 Flow+TTS+Colab 压制）、h3（Colab MiniMax-H3 原生音画同生）或 hybrid（双擎混搭）。",
    )
    parser.add_argument(
        "--rclone-conf",
        default="",
        help="可选：指定本机 .rclone.conf 路径（仅检查存在性与 0600 权限，不读取凭证内容）。",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    need_flow = args.mode in {"flow", "hybrid"}
    need_tts = args.mode in {"flow", "hybrid"}
    need_h3 = args.mode in {"h3", "hybrid"}

    blockers = 0
    warnings = 0
    _emit("模式", f"当前预检模式={args.mode}（只读检查，不启动浏览器或 Colab）")

    if sys.version_info >= (3, 9):
        _emit("通过", f"当前 Python 版本 {sys.version.split()[0]}")
    else:
        blockers += 1
        _emit("缺少", "需要 Python 3.9 或更高版本。")

    # Colab CLI（所有模式均必需）
    if _which("colab") is None:
        blockers += 1
        _emit("缺少", "未找到 colab 命令。安装方式：uv tool install google-colab-cli==0.8.0")
    else:
        _emit("通过", "colab 命令已就绪（是否已授权将在首次执行 colab usage 时确认，预检不弹窗）。")

    # Flow + Gemini TTS 检查
    gflow = _which("gflow")
    if gflow is None:
        if need_flow:
            blockers += 1
            _emit("缺少", "未找到 gflow 命令。安装方式：uv tool install gflow-cli==0.111.0")
        else:
            warnings += 1
            _emit("要看", "未安装 gflow；若纯文字/文生音画（t2va）可不用 Flow，但如需 0 积分首帧锁角则建议安装。")
    else:
        code, summary = _run_gflow_version()
        if code == 0:
            extra = f"（{summary}）" if summary else ""
            _emit("通过", f"gflow 命令可用{extra}")
        elif code is None and summary == "超时":
            warnings += 1
            _emit("要看", "gflow 存在，但 8 秒内未返回版本，预检未继续等待。")
        else:
            if need_flow:
                blockers += 1
                _emit("缺少", "gflow 调用未成功（请确认安装完整性，预检不执行登录或查余额）。")
            else:
                warnings += 1
                _emit("要看", "gflow 调用未成功，不影响纯文本 H3 模式，但影响首帧生成。")

        if _which("uv") is None:
            warnings += 1
            _emit("要看", "未找到 uv 命令；推荐安装 uv 以按固定版本安装 gflow-cli / google-colab-cli。")
        else:
            _emit("通过", "uv 命令已就绪（可用于按固定版本安装 CLI 工具）。")

        try:
            has_gflow_pkg = (
                importlib.util.find_spec("gflow_cli.api.client") is not None
                and importlib.util.find_spec("gflow_cli.api.video") is not None
            )
        except (ModuleNotFoundError, ImportError, ValueError):
            has_gflow_pkg = False
        if has_gflow_pkg:
            _emit("通过", "当前 Python 解释器可直接导入 gflow_cli.api 公开批处理接口。")
        else:
            msg = (
                "当前 Python 解释器未安装 gflow_cli，无法运行 Flow 批处理脚本；请先创建固定版本虚拟环境"
                "（uv venv --python 3.12 .venv-gflow && uv pip install --python .venv-gflow/bin/python gflow-cli==0.111.0），"
                "再显式使用 .venv-gflow/bin/python 运行 scripts/preflight_check.py --mode flow 与 scripts/gflow_video_batch.py（脚本不会从 PATH 自动拉起外部解释器）。"
            )
            if need_flow:
                blockers += 1
                _emit("缺少", msg)
            else:
                warnings += 1
                _emit("要看", msg)

    # Gemini TTS API Key 检查
    if os.environ.get("GFLOW_CLI_GEMINI_TTS_API_KEY", "").strip():
        _emit("通过", "环境变量 GFLOW_CLI_GEMINI_TTS_API_KEY 已配置（预检不读取或打印密钥值）。")
    else:
        if need_tts:
            blockers += 1
            _emit("缺少", "未设置环境变量 GFLOW_CLI_GEMINI_TTS_API_KEY，模式 A 语音合成会中断。")
        else:
            _emit("通过", "未设置 GFLOW_CLI_GEMINI_TTS_API_KEY（纯 H3 原生对白模式无需此项）。")

    # macOS 有头 Chrome 检查
    if sys.platform == "darwin":
        if Path("/Applications/Google Chrome.app").is_dir():
            _emit("通过", "已检测到 /Applications/Google Chrome.app（用于 Flow 有头页面交互）。")
        else:
            if need_flow:
                blockers += 1
                _emit("缺少", "未检测到 Google Chrome.app，Flow 模式需要桌面版 Chrome。")
            else:
                warnings += 1
                _emit("要看", "未检测到 Google Chrome.app；仅跑纯 H3 Colab 模式不受影响。")
    else:
        if need_flow:
            warnings += 1
            _emit("要看", "当前非 macOS，请自行确认桌面版 Chrome 可用。")

    # 代理环境变量只读提醒
    proxy_names = (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    )
    if any(os.environ.get(name) for name in proxy_names):
        warnings += 1
        _emit("要看", "检测到代理环境变量（预检不改动系统或终端代理）；若 Google/Drive 连通超时请核对本机代理端口。")
    else:
        _emit("通过", "未检测到常见代理环境变量冲突。")

    # Colab 配置目录存在性检查（绝不打开凭据文件）
    colab_dir = Path.home() / ".config" / "colab-cli"
    if colab_dir.is_dir():
        _emit("通过", "已发现 Colab CLI 配置目录（具体登录态以执行 colab usage 为准）。")
    else:
        warnings += 1
        _emit("要看", "尚未发现 ~/.config/colab-cli 目录；首次使用需亲自跑一次 colab usage 完成授权。")

    # H3 永久 Google Drive 缓存检查（rclone）
    if need_h3:
        rclone_bin = _which("rclone")
        if rclone_bin is None:
            warnings += 1
            _emit("要看", "本机未检测到 rclone（若已配好 .rclone.conf 可跳过本机二进制，但建议装 rclone 以免每次重建挂盘弹窗）。")
        else:
            rc_code, rc_ver = _run_rclone_version()
            if rc_code == 0:
                _emit("通过", f"本机 rclone 可用（{rc_ver}），支持生成与核验 Google Drive 长期缓存配置。")
            else:
                warnings += 1
                _emit("要看", "检测到 rclone 命令，但查询版本返回异常。")

        if args.rclone_conf:
            conf_path = Path(args.rclone_conf)
            if conf_path.is_file():
                mode_bits = stat.S_IMODE(conf_path.stat().st_mode)
                if mode_bits == 0o600:
                    _emit("通过", "指定的 .rclone.conf 存在且权限为安全的 0600（预检不读取内容）。")
                else:
                    warnings += 1
                    _emit("要看", f"指定的 .rclone.conf 权限为 {oct(mode_bits)}，建议收紧为 chmod 600。")
            else:
                warnings += 1
                _emit("要看", "指定的 .rclone.conf 文件不存在；H3 首次运行前需先授权生成该配置，否则无法无弹窗读写云盘缓存。")
        else:
            warnings += 1
            _emit("要看", "未通过 --rclone-conf 传入 Google Drive 长期凭证；使用 H3 模式建议准备专属 drive.file 凭证。")

    # 本机 ffmpeg / ffprobe 检查
    if _which("ffmpeg") is not None and _run_tool_version("ffmpeg"):
        _emit("通过", "本机 ffmpeg 可用（可用于 H3 三段去刺耳 EQ 后处理与响度核验）。")
    else:
        warnings += 1
        _emit("要看", "未在 PATH 找到本机 ffmpeg；不影响云端压制，但本机 EQ 后处理或快速混流不可用。")

    if _which("ffprobe") is not None and _run_tool_version("ffprobe"):
        _emit("通过", "本机 ffprobe 可用（可用于成片分辨率、帧数与音轨完整性核验）。")
    else:
        warnings += 1
        _emit("要看", "未在 PATH 找到本机 ffprobe；本地验收时将缺少音视频流自动核对。")

    _emit("说明", "预检已完成：全程未关闭遥测、未启动浏览器、未查询积分或发起网络授权。正式运行前请按 SKILL.md 顺序执行 gflow telemetry off 等准备。")

    if blockers:
        _emit("结果", f"存在 {blockers} 项阻塞缺口，{warnings} 项提醒；请先补齐缺失项后再启动。")
        return 1
    if warnings:
        _emit("结果", f"无阻塞缺口，另有 {warnings} 项提醒请核对。")
        return 0
    _emit("结果", "全部环境就绪，可以开始。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
