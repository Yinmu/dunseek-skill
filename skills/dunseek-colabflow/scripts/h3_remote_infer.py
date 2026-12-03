#!/usr/bin/env python3
"""Colab L4 / G4 / A100 端 MiniMax-H3 音画同生推理脚本（8 步 Turbo 与 20 步原生无蒸馏）。

支持 `t2va`（文生音画）、`i2va`（首帧图生音画）与 `fl2va`（首尾帧生音画），涵盖 4~15 秒
单次连贯多机位切镜（`<scenetrans>`）；在 22.5 GiB 显存卡自动切换 `--lowvram` 与适配画幅，
A100 40GB 支持非裁剪底模（`unpruned`）、`fp16` Video VAE 与 20 步原生采样（`1344x768`），
仅通过 curl 访问本机回环 127.0.0.1:8188 ComfyUI 服务，不导入第三方 HTTP 库。
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

CONTENT_ROOT = Path("/content").resolve()
SAFE_PREFIX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
COMFY_DIR = Path("/content/ComfyUI")
MANIFEST_PATH = Path("/content/h3_env_manifest.json")
JOB_PATH = Path("/content/h3_job.json")
OUTPUT_MP4_PATH = Path("/content/h3_output.mp4")
RESULT_JSON_PATH = Path("/content/h3_result.json")
LOG_PATH = Path("/content/comfyui_h3.log")
RCLONE_CONF = Path("/content/.h3_rclone.conf")
RCLONE_VIDEOS = "h3drive:MiniMax-H3-Cache/videos"
BASE_URL = "http://127.0.0.1:8188"


def _log(msg: str) -> None:
    print(msg, flush=True)


def _align_frames(duration_seconds: float) -> int:
    req = max(5, round(duration_seconds * 24))
    return req + (5 - req % 17) % 17


def _copy_stream(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        raise RuntimeError(f"拒绝写入符号链接目标：{dst}")
    tmp = dst.with_name(dst.name + ".tmp")
    with src.open("rb") as f_in, tmp.open("wb") as f_out:
        shutil.copyfileobj(f_in, f_out, 8 * 1024 * 1024)
    os.replace(tmp, dst)


def _curl_get_json(url: str, *, timeout_s: int = 10) -> dict[str, Any]:
    res = subprocess.run(
        ["curl", "-fsS", "--max-time", str(timeout_s), url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"请求 {url} 失败 (rc={res.returncode}): {res.stderr[-500:]}")
    return json.loads(res.stdout)


def _curl_post_json(url: str, payload: dict[str, Any], *, timeout_s: int = 60) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False)
    res = subprocess.run(
        [
            "curl",
            "-fsS",
            "--max-time",
            str(timeout_s),
            "-H",
            "Content-Type: application/json",
            "-X",
            "POST",
            "--data-binary",
            "@-",
            url,
        ],
        input=body,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"提交 {url} 失败 (rc={res.returncode}): {res.stderr[-800:]}")
    return json.loads(res.stdout)


def _start_comfyui_if_needed(low_vram: bool) -> subprocess.Popen[bytes] | None:
    try:
        _curl_get_json(f"{BASE_URL}/system_stats", timeout_s=2)
        _log("[comfy] 复用已启动的本地 ComfyUI 服务 (127.0.0.1:8188)")
        return None
    except Exception:  # noqa: BLE001
        pass

    _log(f"[comfy] 启动 ComfyUI 服务 (low_vram={low_vram})...")
    with LOG_PATH.open("ab") as log_fh:
        if low_vram:
            proc = subprocess.Popen(
                [
                    "python3",
                    "/content/ComfyUI/main.py",
                    "--listen",
                    "127.0.0.1",
                    "--port",
                    "8188",
                    "--disable-auto-launch",
                    "--lowvram",
                ],
                cwd=str(COMFY_DIR),
                stdout=log_fh,
                stderr=subprocess.STDOUT,
            )
        else:
            proc = subprocess.Popen(
                [
                    "python3",
                    "/content/ComfyUI/main.py",
                    "--listen",
                    "127.0.0.1",
                    "--port",
                    "8188",
                    "--disable-auto-launch",
                ],
                cwd=str(COMFY_DIR),
                stdout=log_fh,
                stderr=subprocess.STDOUT,
            )

    started = time.monotonic()
    last_beat = started
    deadline = started + 360.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-5000:] if LOG_PATH.exists() else ""
            raise RuntimeError(f"ComfyUI 启动退出 (code={proc.returncode}):\n{tail}")
        try:
            _curl_get_json(f"{BASE_URL}/system_stats", timeout_s=2)
            _log(f"[comfy] 服务就绪（耗时 {time.monotonic() - started:.1f}s）")
            return proc
        except Exception:  # noqa: BLE001
            pass
        now = time.monotonic()
        if now - last_beat >= 10.0:
            _log(f"[comfy] 等待服务就绪（已等待 {now - started:.0f}s）...")
            last_beat = now
        time.sleep(2.0)

    raise TimeoutError(f"ComfyUI 启动超过 360 秒超时，请检查日志：{LOG_PATH}")


def _stage_input_image(src_str: str, dst_name: str) -> str:
    src = Path(src_str)
    if src.is_symlink():
        raise ValueError(f"拒绝读取符号链接参考帧：{src}")
    resolved = src.resolve()
    if not resolved.is_relative_to(CONTENT_ROOT):
        raise ValueError(f"输入参考帧路径越界，仅允许 /content/ 目录：{resolved}")
    if not resolved.is_file():
        raise FileNotFoundError(f"找不到输入参考帧：{resolved}")
    from PIL import Image

    input_dir = COMFY_DIR / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    dst = input_dir / dst_name
    if dst.is_symlink():
        raise ValueError(f"拒绝覆盖符号链接目标：{dst}")
    with Image.open(resolved) as img:
        img.convert("RGB").save(dst)
    _log(f"[input] 已预处理输入参考帧 -> {dst}")
    return dst.name


def _filter_vhs_inputs(raw_inputs: dict[str, Any], vhs_spec: dict[str, Any]) -> dict[str, Any]:
    required = set(vhs_spec.get("required", {}))
    optional = set(vhs_spec.get("optional", {}))
    format_info = vhs_spec.get("required", {}).get("format", [None, {}])[1].get("formats", {})
    format_name = raw_inputs.get("format", "video/h264-mp4")
    if format_name not in format_info:
        raise ValueError(f"VHS_VideoCombine 不支持格式 {format_name!r}，可选={sorted(format_info)}")
    format_widgets = {widget[0] for widget in format_info[format_name]}
    allowed = required | optional | format_widgets
    filtered = {k: v for k, v in raw_inputs.items() if k in allowed}
    missing_req = required - filtered.keys()
    if missing_req:
        raise ValueError(f"VHS_VideoCombine 缺少必需输入：{sorted(missing_req)}")
    return filtered


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Colab L4/G4/A100 端 MiniMax-H3 音画同生推理脚本（支持 8 步 Turbo 与 20 步原生采样）。"
    )
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv: list[str] | None = None) -> int:
    _parse_args(argv)
    import torch

    if not MANIFEST_PATH.is_file():
        raise FileNotFoundError(f"缺少 {MANIFEST_PATH}，请先运行 h3_remote_setup.py。")
    if not JOB_PATH.is_file():
        raise FileNotFoundError(f"缺少 {JOB_PATH}，请先上传任务配置。")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    job = json.loads(JOB_PATH.read_text(encoding="utf-8"))

    mode = str(job.get("mode", "t2va")).strip().lower()
    if mode not in {"t2va", "i2va", "fl2va"}:
        raise ValueError(f"不支持的生成模式 {mode!r}，仅支持 t2va / i2va / fl2va。")

    width_raw = job.get("width", 1344)
    height_raw = job.get("height", 768)
    dur_raw = job.get("duration_seconds", 5.2)
    seed_raw = job.get("seed", 757358688076805)
    steps_raw = job.get("steps", 8)
    lora_raw = job.get("lora_strength", 1.0)
    crf_raw = job.get("crf", 19)
    for field_name, val in (("width", width_raw), ("height", height_raw), ("seed", seed_raw), ("steps", steps_raw), ("crf", crf_raw)):
        if isinstance(val, bool) or not isinstance(val, int):
            raise ValueError(f"{field_name} 必须为整数：{val!r}")
    for field_name, val in (("duration_seconds", dur_raw), ("lora_strength", lora_raw)):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"{field_name} 必须为有限数字：{val!r}")

    width = int(width_raw)
    height = int(height_raw)
    duration_seconds = float(dur_raw)
    seed = int(seed_raw)
    steps = int(steps_raw)
    lora_strength = float(lora_raw)
    crf = int(crf_raw)
    filename_prefix = str(job.get("filename_prefix", "MiniMax_H3_HD")).strip()
    if not SAFE_PREFIX_RE.fullmatch(filename_prefix) or ".." in filename_prefix:
        raise ValueError(f"filename_prefix 仅允许字母数字开头及 ._-（1~96 位）：{filename_prefix!r}")
    if not (1 <= steps <= 50):
        raise ValueError(f"steps 必须在 1~50 之间：{steps}")
    if seed < 0 or seed > (1 << 63) - 1:
        raise ValueError(f"seed 超出合法非负整数范围：{seed}")
    if not (math.isfinite(lora_strength) and 0.0 <= lora_strength <= 2.0):
        raise ValueError(f"lora_strength 必须在 [0.0, 2.0]：{lora_strength}")
    if not (0 <= crf <= 51):
        raise ValueError(f"crf 必须在 0~51 之间：{crf}")
    prompt = str(job.get("prompt", "")).strip()

    total_vram = torch.cuda.get_device_properties(0).total_memory
    low_vram = total_vram < 48 * 2**30
    auto_adapt_vram = bool(job.get("auto_adapt_vram", True))
    orig_w, orig_h = width, height
    frames_est = _align_frames(duration_seconds)
    if auto_adapt_vram and total_vram < 38 * 2**30 and width * height > 960 * 544:
        if total_vram >= 20 * 2**30 and width == 1344 and height == 768:
            width, height = (1024, 576) if frames_est > 200 else (1152, 640)
        elif width == 1344 and height == 768:
            width, height = 960, 544
        else:
            scale = math.sqrt((960 * 544) / (width * height))
            width = max(32, round((width * scale) / 32) * 32)
            height = max(32, round((height * scale) / 32) * 32)
        if (width, height) != (orig_w, orig_h):
            _log(f"[vram-adapt] 显存 {total_vram / 2**30:.2f} GiB < 38 GiB，自动缩放 {orig_w}x{orig_h} -> {width}x{height} (frames={frames_est})")

    if width <= 0 or height <= 0 or width % 32 != 0 or height % 32 != 0:
        raise ValueError(f"宽高必须为 32 的整数倍：{width}x{height}")
    if width * height > 1344 * 768:
        raise ValueError(f"分辨率总像素不可超过 1344x768：{width}x{height}")
    if not (math.isfinite(duration_seconds) and 4.0 <= duration_seconds <= 15.0):
        raise ValueError(f"单镜时长必须在 4.0~15.0 秒之间：{duration_seconds}")
    if not prompt:
        raise ValueError("提示词 prompt 不能为空。")

    frames = _align_frames(duration_seconds)
    actual_seconds = frames / 24.0
    _log(f"[job] mode={mode}, {width}x{height}, 请求 {duration_seconds:.2f}s -> 对齐 {frames} 帧 ({actual_seconds:.3f}s @ 24fps), steps={steps}")

    models = manifest["models"]
    use_lora = bool(job.get("use_lora", True)) and lora_strength > 0.0 and bool(models.get("lora"))

    comfy_proc = _start_comfyui_if_needed(low_vram=low_vram)
    object_info = _curl_get_json(f"{BASE_URL}/object_info", timeout_s=30)

    required_nodes = {
        "UNETLoader",
        "CLIPLoader",
        "VAELoader",
        "MiniMaxH3ImageToVideo",
        "BasicGuider",
        "RandomNoise",
        "KSamplerSelect",
        "BasicScheduler",
        "SamplerCustomAdvanced",
        "VAEDecode",
        "VAEDecodeAudio",
        "VHS_VideoCombine",
    }
    if use_lora:
        required_nodes.add("LoraLoaderModelOnly")
    first_frame_path = job.get("first_frame")
    last_frame_path = job.get("last_frame")
    if mode == "i2va" and not first_frame_path:
        raise ValueError("i2va 模式需要提供 first_frame 路径。")
    if mode == "fl2va" and (not first_frame_path or not last_frame_path):
        raise ValueError("fl2va 模式需要同时提供 first_frame 与 last_frame 路径。")
    if first_frame_path or last_frame_path:
        required_nodes.add("LoadImage")

    missing_nodes = sorted(required_nodes - object_info.keys())
    if missing_nodes:
        raise RuntimeError(f"ComfyUI 缺少必需节点：{missing_nodes}")

    graph: dict[str, Any] = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": models["diffusion"], "weight_dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": models["text_encoder"], "type": "minimax", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": models["video_vae"]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": models["audio_vae"]}},
    }
    if use_lora:
        graph["2"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": models["lora"], "strength_model": lora_strength}}
        active_model_ref = ["2", 0]
    else:
        active_model_ref = ["1", 0]

    h3_inputs: dict[str, Any] = {
        "clip": ["3", 0],
        "vae": ["4", 0],
        "prompt": prompt,
        "width": width,
        "height": height,
        "length": frames,
    }
    if first_frame_path:
        ff_name = _stage_input_image(str(first_frame_path), "h3_first_frame.png")
        graph["6"] = {"class_type": "LoadImage", "inputs": {"image": ff_name}}
        h3_inputs["first_frame"] = ["6", 0]
    if last_frame_path:
        lf_name = _stage_input_image(str(last_frame_path), "h3_last_frame.png")
        graph["17"] = {"class_type": "LoadImage", "inputs": {"image": lf_name}}
        h3_inputs["last_frame"] = ["17", 0]

    vhs_raw = {
        "images": ["13", 0],
        "audio": ["14", 0],
        "frame_rate": 24,
        "loop_count": 0,
        "filename_prefix": filename_prefix,
        "format": "video/h264-mp4",
        "pix_fmt": "yuv420p",
        "crf": crf,
        "save_metadata": True,
        "trim_to_audio": False,
        "pingpong": False,
        "save_output": True,
    }
    vhs_filtered = _filter_vhs_inputs(vhs_raw, object_info["VHS_VideoCombine"]["input"])

    graph.update(
        {
            "7": {"class_type": "MiniMaxH3ImageToVideo", "inputs": h3_inputs},
            "8": {"class_type": "BasicGuider", "inputs": {"model": active_model_ref, "conditioning": ["7", 0]}},
            "9": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
            "10": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
            "11": {"class_type": "BasicScheduler", "inputs": {"model": active_model_ref, "scheduler": "simple", "steps": steps, "denoise": 1.0}},
            "12": {
                "class_type": "SamplerCustomAdvanced",
                "inputs": {
                    "noise": ["9", 0],
                    "guider": ["8", 0],
                    "sampler": ["10", 0],
                    "sigmas": ["11", 0],
                    "latent_image": ["7", 1],
                },
            },
            "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}},
            "14": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["5", 0]}},
            "15": {"class_type": "VHS_VideoCombine", "inputs": vhs_filtered},
        }
    )

    for node_id, node in graph.items():
        ct = node["class_type"]
        if ct == "VHS_VideoCombine":
            continue
        spec = object_info[ct]["input"]
        known = set(spec.get("required", {})) | set(spec.get("optional", {}))
        unexpected = set(node["inputs"]) - known
        if unexpected:
            raise ValueError(f"节点 {node_id} ({ct}) 包含未知输入参数：{sorted(unexpected)}")

    t0 = time.monotonic()
    payload = _curl_post_json(f"{BASE_URL}/prompt", {"prompt": graph, "client_id": "h3-colab-runner"}, timeout_s=60)
    if payload.get("node_errors"):
        raise RuntimeError("ComfyUI 节点校验失败：\n" + json.dumps(payload["node_errors"], indent=2, ensure_ascii=False))
    prompt_id = payload["prompt_id"]
    _log(f"[infer] 已提交生成任务 prompt_id={prompt_id} (use_lora={use_lora}, steps={steps})")

    timeout_sec = float(job.get("timeout_seconds", os.environ.get("H3_JOB_TIMEOUT_SECONDS", "3600")))
    deadline = time.monotonic() + timeout_sec
    last_beat = time.monotonic()
    outputs: dict[str, Any] = {}

    while time.monotonic() < deadline:
        if comfy_proc is not None and comfy_proc.poll() is not None:
            tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-5000:] if LOG_PATH.exists() else ""
            raise RuntimeError(f"ComfyUI 推理中途退出 (code={comfy_proc.returncode}):\n{tail}")
        hist = _curl_get_json(f"{BASE_URL}/history/{prompt_id}", timeout_s=30)
        if prompt_id in hist:
            run = hist[prompt_id]
            status = run.get("status", {})
            if status.get("status_str") == "error":
                tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-4000:] if LOG_PATH.exists() else ""
                raise RuntimeError("推理报错：\n" + json.dumps(status, ensure_ascii=False, indent=2) + "\n--- 日志尾部 ---\n" + tail)
            outputs = run.get("outputs", {})
            if "15" in outputs:
                break
            if status.get("status_str") == "success":
                raise RuntimeError("任务完成但未返回节点 15 MP4 输出：" + json.dumps(outputs, ensure_ascii=False))

        now = time.monotonic()
        if now - last_beat >= 15.0:
            log_tail = ""
            if LOG_PATH.exists():
                lines = [ln.strip() for ln in LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
                if lines:
                    log_tail = re.sub(r"\s+", " ", lines[-1])[-140:]
            _log(f"[infer] 已耗时 {now - t0:.0f}s | {log_tail or '推理中...'}")
            last_beat = now
        time.sleep(5.0)
    else:
        raise TimeoutError(f"推理超过 {timeout_sec}s 超时，请检查日志：{LOG_PATH}")

    elapsed_s = round(time.monotonic() - t0, 2)
    gifs = outputs["15"].get("gifs", [])
    video_info = next((item for item in gifs if str(item.get("filename", "")).endswith(".mp4")), None)
    if video_info is None:
        raise RuntimeError(f"VHS_VideoCombine 未返回 mp4 文件：{gifs}")

    comfy_out_dir = (COMFY_DIR / "output").resolve()
    comfy_out = COMFY_DIR / "output" / video_info.get("subfolder", "") / video_info["filename"]
    if comfy_out.is_symlink() or not comfy_out.resolve().is_relative_to(comfy_out_dir):
        raise RuntimeError(f"生成 MP4 路径越界或为符号链接：{comfy_out}")
    if not comfy_out.is_file() or comfy_out.stat().st_size == 0:
        raise RuntimeError(f"生成 MP4 缺失或为空：{comfy_out}")

    probe_raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(comfy_out)],
        text=True,
    )
    probe = json.loads(probe_raw)
    streams = probe.get("streams", [])
    stream_types = {s.get("codec_type") for s in streams}
    if not {"video", "audio"} <= stream_types:
        raise RuntimeError(f"输出 MP4 缺少视频或音频流：{stream_types}")

    _copy_stream(comfy_out, OUTPUT_MP4_PATH)

    drive_video_ref = ""
    if RCLONE_CONF.is_file() and bool(job.get("cache_video_to_drive", False)) and shutil.which("rclone"):
        try:
            subprocess.run(["rclone", "mkdir", RCLONE_VIDEOS, "--config", str(RCLONE_CONF)], check=True)
            subprocess.run(
                [
                    "rclone",
                    "copyto",
                    str(OUTPUT_MP4_PATH),
                    f"{RCLONE_VIDEOS}/{filename_prefix}.mp4",
                    "--config",
                    str(RCLONE_CONF),
                    "--transfers=1",
                ],
                check=True,
            )
            drive_video_ref = f"{RCLONE_VIDEOS}/{filename_prefix}.mp4"
        except Exception as exc:  # noqa: BLE001
            _log(f"[warn] 备份成片到 Google Drive 失败（不影响本地拉回）：{exc}")

    video_stream = next(s for s in streams if s.get("codec_type") == "video")
    audio_stream = next(s for s in streams if s.get("codec_type") == "audio")
    result = {
        "status": "ok",
        "prompt_id": prompt_id,
        "mode": mode,
        "gpu_name": manifest.get("gpu_name"),
        "vram_gib": manifest.get("vram_gib"),
        "cuda_version": manifest.get("cuda_version"),
        "variant": manifest.get("variant"),
        "low_vram": low_vram,
        "requested_duration_s": duration_seconds,
        "scheduled_frames": frames,
        "actual_duration_s": float(probe.get("format", {}).get("duration", actual_seconds)),
        "width": int(video_stream.get("width", width)),
        "height": int(video_stream.get("height", height)),
        "video_codec": video_stream.get("codec_name"),
        "audio_codec": audio_stream.get("codec_name"),
        "audio_sample_rate": int(audio_stream.get("sample_rate", 0)),
        "audio_channels": int(audio_stream.get("channels", 0)),
        "file_size_bytes": OUTPUT_MP4_PATH.stat().st_size,
        "inference_elapsed_s": elapsed_s,
        "output_mp4": str(OUTPUT_MP4_PATH),
        "drive_cache_dir": manifest.get("drive_cache_dir"),
        "drive_video_copy": drive_video_ref,
    }
    RESULT_JSON_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _log(
        f"[done] MP4 生成完成：{OUTPUT_MP4_PATH} "
        f"({result['width']}x{result['height']}, {result['actual_duration_s']:.2f}s, "
        f"{result['file_size_bytes'] / 2**20:.2f} MiB, 推理耗时 {elapsed_s:.1f}s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
