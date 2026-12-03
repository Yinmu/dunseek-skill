#!/usr/bin/env python3
"""Colab Tesla T4 专用 MiniMax-H3 GGUF Q4_K_M 三阶段进程隔离推理脚本。

为适配标准 Colab T4 实例的 12.7 GiB 宿主机内存与 15 GiB 显存限制，将全链路拆为三个独立
ComfyUI 子进程依次执行并退出释放内存（实测宿主机内存峰值约 8.7 GiB）：
  阶段 A：Qwen3VL-32B NVFP4/AWQ 条件与首尾帧编码 -> ~5–11 MiB .safetensors（无 Pickle，自动缓存在云盘）
  阶段 B：GGUF Q4_K_M DiT + Turbo v4 LoRA（--bf16-unet）采样音画潜变量
  阶段 C：视频 fp16 VAE + 原生 fp32 音频 VAE 解码合成 MP4（含流完整性核验）
仅通过 curl 访问本机回环 127.0.0.1:8188，不导入第三方 HTTP 库。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as importlib_metadata
import json
import math
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

CONTENT_DIR = Path("/content")
WORK_DIR = CONTENT_DIR / "h3_t4_work"
CONDITIONING_DIR = WORK_DIR / "conditioning"
LATENT_DIR = WORK_DIR / "latents"
COMFY_DIR = CONTENT_DIR / "ComfyUI"
GGUF_NODE_DIR = COMFY_DIR / "custom_nodes" / "ComfyUI-GGUF"
TURBO_NODE_DIR = COMFY_DIR / "custom_nodes" / "ComfyUI-MiniMax-H3-Turbo"
CONTROL_NODE_DIR = COMFY_DIR / "custom_nodes" / "H3BenchmarkControl"
COMFY_LOG = WORK_DIR / "comfyui_t4.log"

DRIVE_ROOT = CONTENT_DIR / "drive" / "MyDrive"
DRIVE_CACHE_MODELS = DRIVE_ROOT / "MiniMax-H3-Cache" / "models"
DRIVE_CACHE_COND = DRIVE_ROOT / "MiniMax-H3-Cache" / "conditioning"
DRIVE_CACHE_VIDEOS = DRIVE_ROOT / "MiniMax-H3-Cache" / "videos"
RCLONE_CONF = CONTENT_DIR / ".h3_rclone.conf"
RCLONE_REMOTE = "h3drive:MiniMax-H3-Cache"

JOB_PATH = CONTENT_DIR / "h3_job.json"
OUTPUT_MP4_PATH = CONTENT_DIR / "h3_output.mp4"
RESULT_JSON_PATH = CONTENT_DIR / "h3_result.json"

COMFY_REPO = "https://github.com/Comfy-Org/ComfyUI.git"
COMFY_COMMIT = "9a9fdb10ed144ce760d9682cb247526ea23cc525"
GGUF_REPO = "https://github.com/city96/ComfyUI-GGUF.git"
GGUF_COMMIT = "6ea2651e7df66d7585f6ffee804b20e92fb38b8a"
GGUF_LOADER_ANCHOR = '"qwen_image"}'
GGUF_LOADER_PATCHED = '"qwen_image", "minimax_h3"}'
TURBO_NODE_REPO = "https://github.com/Larryvrh/ComfyUI-MiniMax-H3-Turbo.git"
TURBO_NODE_COMMIT = "55fee864dd7b2976b1c4ce3c3d5f7968f181409f"

BASE_MODEL_REPO = "Comfy-Org/MiniMax-H3"
BASE_MODEL_REV = "4b53a35191437de05370da548e59aeabe2a5a09a"
GGUF_MODEL_REV = "76061e7fe4866dbc68903bfdf852430f0f1b2487"
TURBO_LORA_REV = "43a74557ac3f6539db8e0f2a959d03feb7a81480"
GGUF_LOADER_ORIG_SHA256 = "ffff39d209ce22654e67378b80c6a3ca3d349cf8f00ec267085bd16e194730c2"
GGUF_LOADER_PATCHED_SHA256 = "48beaad2a6167d8215c0947f78bc579ab2380d594e2896f4b029d83fc0be83e7"
SAFE_PREFIX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
GIB = 1024**3
COPY_CHUNK_BYTES = 16 * 1024 * 1024
BASE_URL = "http://127.0.0.1:8188"
PYPI_INDEX_URL = "https://pypi.org/simple"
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
    "comfy-aimdo": "0.4.11",
    "comfy-angle": "0.1.1",
    "comfy-kitchen": "0.2.26",
    "comfyui-embedded-docs": "0.5.9",
    "comfyui-frontend-package": "1.47.12",
    "comfyui-workflow-templates": "0.11.27",
    "comfyui-workflow-templates-core": "0.3.292",
    "comfyui-workflow-templates-json": "0.1.27",
    "comfyui-workflow-templates-media-api": "0.3.84",
    "comfyui-workflow-templates-media-assets-01": "0.1.17",
    "comfyui-workflow-templates-media-image": "0.3.160",
    "comfyui-workflow-templates-media-other": "0.3.229",
    "comfyui-workflow-templates-media-video": "0.3.101",
    "einops": "0.8.2",
    "filelock": "4.3.2",
    "frozenlist": "1.8.0",
    "fsspec": "2026.9.0",
    "gguf": "0.19.0",
    "h11": "0.16.0",
    "hf-xet": "1.8.0",
    "httpcore2": "2.17.0",
    "httpx2": "2.17.0",
    "huggingface-hub": "2.5.0",
    "idna": "3.20",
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

MODEL_SPECS: list[dict[str, Any]] = [
    {
        "key": "text_encoder",
        "rel_path": "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
        "url": f"https://huggingface.co/{BASE_MODEL_REPO}/resolve/{BASE_MODEL_REV}/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
        "repo": BASE_MODEL_REPO,
        "hf_filename": "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
        "revision": BASE_MODEL_REV,
        "bytes": 15_687_142_551,
        "sha256": "35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6",
    },
    {
        "key": "video_vae",
        "rel_path": "vae/minimax_h3_video_vae_fp16.safetensors",
        "url": f"https://huggingface.co/{BASE_MODEL_REPO}/resolve/{BASE_MODEL_REV}/vae/minimax_h3_video_vae_fp16.safetensors",
        "repo": BASE_MODEL_REPO,
        "hf_filename": "vae/minimax_h3_video_vae_fp16.safetensors",
        "revision": BASE_MODEL_REV,
        "bytes": 5_207_808_496,
        "sha256": "7c1f131492e7eddacaac9069a61b81bdd39de5cc96561e677c5eab1cdce5e522",
    },
    {
        "key": "audio_vae",
        "rel_path": "vae/minimax_h3_audio_vae_fp32.safetensors",
        "url": f"https://huggingface.co/{BASE_MODEL_REPO}/resolve/{BASE_MODEL_REV}/vae/minimax_h3_audio_vae_fp32.safetensors",
        "repo": BASE_MODEL_REPO,
        "hf_filename": "vae/minimax_h3_audio_vae_fp32.safetensors",
        "revision": BASE_MODEL_REV,
        "bytes": 605_254_808,
        "sha256": "8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48",
    },
    {
        "key": "dit_gguf",
        "rel_path": "diffusion_models/MiniMax-H3-FL2VA-Pruned-Q4_K_M.gguf",
        "url": f"https://huggingface.co/Abiray/MiniMax-H3-Pruned-GGUF/resolve/{GGUF_MODEL_REV}/MiniMax-H3-FL2VA-Pruned-Q4_K_M.gguf",
        "repo": "Abiray/MiniMax-H3-Pruned-GGUF",
        "hf_filename": "MiniMax-H3-FL2VA-Pruned-Q4_K_M.gguf",
        "revision": GGUF_MODEL_REV,
        "bytes": 11_564_180_576,
        "sha256": "d74e644906fe95b8c7bf4837ba9d3f9392925f7301675a0993d419b62a4824a3",
    },
    {
        "key": "turbo_lora",
        "rel_path": "loras/minimax_h3_turbo_v4_step600_ema.safetensors",
        "url": f"https://huggingface.co/larryvrh/MiniMax-H3-Turbo-Lora/resolve/{TURBO_LORA_REV}/minimax_h3_turbo_v4_step600_ema.safetensors",
        "repo": "larryvrh/MiniMax-H3-Turbo-Lora",
        "hf_filename": "minimax_h3_turbo_v4_step600_ema.safetensors",
        "revision": TURBO_LORA_REV,
        "bytes": 779_849_816,
        "sha256": "5f3a626cd72c93a8b9318d6760c510bc5092d2ab13aaba1f932c5bab07a416d3",
    },
]

CONTROL_NODE_CODE = r'''
import hashlib
import json
import logging
import math
import os
import re
import tempfile
from pathlib import Path
from safetensors import safe_open
from safetensors.torch import save_file
import torch

SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
ALLOWED_STORE_ROOT = Path("/content/h3_t4_work").resolve()


def _is_comfy_nested(obj):
    return (not isinstance(obj, torch.Tensor)
            and bool(getattr(obj, "is_nested", False))
            and hasattr(obj, "unbind"))


def _safe_store_file(store_dir, key, suffix):
    if not SAFE_KEY_RE.fullmatch(str(key)) or ".." in str(key):
        raise ValueError(f"Unsafe conditioning/latent key: {key!r}")
    dir_raw = Path(store_dir)
    if dir_raw.is_symlink():
        raise ValueError(f"Refusing symlink store_dir: {dir_raw}")
    directory = dir_raw.resolve()
    if not directory.is_relative_to(ALLOWED_STORE_ROOT):
        raise ValueError(f"store_dir escapes /content/h3_t4_work: {directory}")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{key}{suffix}"
    if target.is_symlink():
        raise ValueError(f"Refusing symlink file: {target}")
    resolved = target.resolve()
    if not resolved.is_relative_to(directory):
        raise ValueError(f"Resolved path escapes store_dir: {resolved}")
    return directory, resolved


def _pack_tree(obj, tensors):
    if isinstance(obj, torch.Tensor):
        if bool(getattr(obj, "is_nested", False)):
            return {"__h3_t__": "torch_nested", "p": [_pack_tree(p, tensors) for p in obj.unbind()]}
        tkey = f"t{len(tensors)}"
        tensors[tkey] = obj.detach().cpu().contiguous().clone()
        return {"__h3_t__": "tensor", "k": tkey}
    if _is_comfy_nested(obj):
        return {"__h3_t__": "comfy_nested", "p": [_pack_tree(p, tensors) for p in obj.unbind()]}
    if isinstance(obj, tuple):
        return {"__h3_t__": "tuple", "v": [_pack_tree(v, tensors) for v in obj]}
    if isinstance(obj, list):
        return {"__h3_t__": "list", "v": [_pack_tree(v, tensors) for v in obj]}
    if isinstance(obj, dict):
        items = []
        for k, v in obj.items():
            if not isinstance(k, str):
                raise TypeError(f"Non-string dict key not supported in zero-pickle serializer: {type(k).__name__}")
            items.append([k, _pack_tree(v, tensors)])
        return {"__h3_t__": "dict", "v": items}
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float in conditioning/latent: {obj!r}")
        return obj
    raise TypeError(f"Unsupported type in zero-pickle serializer: {type(obj).__name__}")


def _unpack_tree(node, f):
    if isinstance(node, dict) and "__h3_t__" in node:
        tag = node["__h3_t__"]
        if tag == "tensor":
            return f.get_tensor(node["k"]).clone()
        if tag == "torch_nested":
            return torch.nested.nested_tensor([_unpack_tree(p, f) for p in node["p"]])
        if tag == "comfy_nested":
            from comfy.nested_tensor import NestedTensor
            return NestedTensor([_unpack_tree(p, f) for p in node["p"]])
        if tag == "tuple":
            return tuple(_unpack_tree(v, f) for v in node["v"])
        if tag == "list":
            return [_unpack_tree(v, f) for v in node["v"]]
        if tag == "dict":
            return {k: _unpack_tree(v, f) for k, v in node["v"]}
        raise ValueError(f"Unknown node tag: {tag!r}")
    return node


def _save_zero_pickle(destination, directory, payload_obj):
    tensors = {}
    tree = _pack_tree(payload_obj, tensors)
    if not tensors:
        tensors["__h3_empty__"] = torch.zeros(1, dtype=torch.uint8)
    with tempfile.TemporaryDirectory(dir=str(directory), prefix=".h3st_") as td:
        tmp_path = Path(td) / "payload.safetensors"
        save_file(tensors, str(tmp_path), metadata={"h3_schema": "2", "h3_tree": json.dumps(tree, ensure_ascii=False, allow_nan=False)})
        if destination.is_symlink():
            raise ValueError(f"Refusing symlink file: {destination}")
        os.replace(tmp_path, destination)


def _load_zero_pickle(source):
    with safe_open(str(source), framework="pt", device="cpu") as f:
        meta = f.metadata() or {}
        if meta.get("h3_schema") != "2":
            raise RuntimeError(f"Unsupported zero-pickle schema: {meta.get('h3_schema')!r}")
        tree = json.loads(meta["h3_tree"])
        return _unpack_tree(tree, f)


def _summarize(obj):
    if _is_comfy_nested(obj):
        return {"kind": "comfy_nested_tensor", "parts": [_summarize(p) for p in obj.unbind()]}
    if isinstance(obj, torch.Tensor):
        if bool(getattr(obj, "is_nested", False)):
            return {"kind": "nested_tensor", "parts": [_summarize(p) for p in obj.unbind()]}
        return {"kind": "tensor", "shape": list(obj.shape), "dtype": str(obj.dtype),
                "device": str(obj.device),
                "finite": bool(torch.isfinite(obj).all().item()) if obj.is_floating_point() else None}
    if isinstance(obj, dict):
        return {key: _summarize(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_summarize(value) for value in obj]
    return {"kind": type(obj).__name__, "repr": repr(obj)[:200]}


class H3SaveConditioning:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "conditioning": ("CONDITIONING",), "samples": ("LATENT",),
            "store_dir": ("STRING", {"default": ""}),
            "key": ("STRING", {"default": "conditioning"})}}
    RETURN_TYPES = ()
    FUNCTION = "save"
    CATEGORY = "H3 benchmark/control"
    OUTPUT_NODE = True

    def save(self, conditioning, samples, store_dir, key):
        directory, destination = _safe_store_file(store_dir, key, ".safetensors")
        payload = {"conditioning": conditioning, "samples": samples}
        _save_zero_pickle(destination, directory, payload)
        h = hashlib.sha256()
        with destination.open("rb") as f_sum:
            while True:
                buf = f_sum.read(4 * 1024 * 1024)
                if not buf:
                    break
                h.update(buf)
        (directory / f"{key}.summary.json").write_text(json.dumps(
            {"key": key, "bytes": destination.stat().st_size, "sha256": h.hexdigest(),
             "conditioning": _summarize(conditioning),
             "samples": _summarize(samples)}, indent=2), encoding="utf-8")
        logging.info("H3_SAVE_CONDITIONING %s", json.dumps(
            {"key": key, "bytes": destination.stat().st_size}, separators=(",", ":")))
        return {}


class H3LoadConditioning:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "store_dir": ("STRING", {"default": ""}),
            "key": ("STRING", {"default": "conditioning"}),
        }}
    RETURN_TYPES = ("CONDITIONING", "LATENT")
    RETURN_NAMES = ("conditioning", "samples")
    FUNCTION = "load"
    CATEGORY = "H3 benchmark/control"

    def load(self, store_dir, key):
        _directory, source = _safe_store_file(store_dir, key, ".safetensors")
        if not source.is_file():
            raise RuntimeError(f"Precomputed conditioning is missing: {source}")
        payload = _load_zero_pickle(source)
        logging.info("H3_LOAD_CONDITIONING %s", json.dumps(
            {"key": key, "bytes": source.stat().st_size}, separators=(",", ":")))
        return (payload["conditioning"], payload["samples"])


class H3LatentProbe:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "samples": ("LATENT",),
            "filename_prefix": ("STRING", {"default": "h3_probe/probe"}),
        }}
    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("samples",)
    FUNCTION = "save_summary"
    CATEGORY = "H3 benchmark/control"
    OUTPUT_NODE = True

    def save_summary(self, samples, filename_prefix):
        import folder_paths
        summary = _summarize(samples)
        packed = samples.get("samples")
        parts = packed.unbind() if (_is_comfy_nested(packed)
                                    or getattr(packed, "is_nested", False)) else [packed]
        finite = [bool(torch.isfinite(p).all().item()) for p in parts
                  if isinstance(p, torch.Tensor)]
        out_root = Path(folder_paths.get_output_directory()).resolve()
        output_path = (out_root / f"{filename_prefix}.latent_summary.json").resolve()
        if not output_path.is_relative_to(out_root):
            raise ValueError(f"filename_prefix escapes output directory: {filename_prefix!r}")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"summary": summary,
                   "shapes": [list(p.shape) for p in parts if isinstance(p, torch.Tensor)],
                   "finite": finite}
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        logging.info("H3_LATENT_PROBE %s", json.dumps(payload["shapes"], separators=(",", ":")))
        if not finite or not all(finite):
            raise RuntimeError(f"Sampled latent contains non-finite values: {summary}")
        return (samples,)


class H3SaveLatent:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "samples": ("LATENT",),
            "store_dir": ("STRING", {"default": ""}),
            "key": ("STRING", {"default": "latent"}),
        }}
    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("samples",)
    FUNCTION = "save"
    CATEGORY = "H3 benchmark/control"
    OUTPUT_NODE = True

    def save(self, samples, store_dir, key):
        directory, path = _safe_store_file(store_dir, key, ".safetensors")
        _save_zero_pickle(path, directory, {"key": str(key), "samples": samples})
        logging.info("H3_SAVE_LATENT %s", json.dumps(
            {"key": key, "path": str(path), "bytes": path.stat().st_size,
             "summary": _summarize(samples)}, separators=(",", ":")))
        return (samples,)


class H3LoadLatent:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "store_dir": ("STRING", {"default": ""}),
            "key": ("STRING", {"default": "latent"}),
        }}
    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("samples",)
    FUNCTION = "load"
    CATEGORY = "H3 benchmark/control"

    def load(self, store_dir, key):
        _directory, path = _safe_store_file(store_dir, key, ".safetensors")
        if not path.is_file():
            raise RuntimeError(f"No latent at {path}. Run the sampling stage first.")
        payload = _load_zero_pickle(path)
        samples = payload["samples"]
        logging.info("H3_LOAD_LATENT %s", json.dumps(
            {"key": key, "bytes": path.stat().st_size,
             "summary": _summarize(samples)}, separators=(",", ":")))
        return (samples,)


class H3Fp32TextBranch:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",)}}
    RETURN_TYPES = ("MODEL",)
    RETURN_NAMES = ("model",)
    FUNCTION = "apply"
    CATEGORY = "H3 benchmark/control"

    def apply(self, model):
        target = getattr(getattr(model, "model", None), "diffusion_model", None)
        proj = getattr(target, "condition_proj", None)
        if proj is None:
            logging.warning("H3_FP32_TEXT_BRANCH no condition_proj found; nothing patched")
            return (model,)
        if getattr(proj, "_h3_fp32_text_branch", False):
            logging.info("H3_FP32_TEXT_BRANCH already_applied")
            return (model,)
        original = proj.forward

        def forward(x, *args, **kwargs):
            if isinstance(x, torch.Tensor) and x.dtype == torch.float16:
                x = x.to(torch.float32)
            return original(x, *args, **kwargs)

        proj.forward = forward
        proj._h3_fp32_text_branch = True
        logging.info("H3_FP32_TEXT_BRANCH applied to condition_proj")
        return (model,)


def _install_fp32_rmsnorm():
    import comfy.ops as ops
    target = ops.disable_weight_init.RMSNorm
    if getattr(target, "_h3_fp32_rmsnorm", False):
        return "already_applied"

    def forward_comfy_cast_weights(self, input):
        if self.weight is not None:
            weight, bias, offload_stream = ops.cast_bias_weight(self, input, offloadable=True)
        else:
            weight = bias = offload_stream = None
        if input.dtype == torch.float16:
            x = torch.nn.functional.rms_norm(
                input.float(), self.normalized_shape,
                weight.float() if weight is not None else None,
                self.eps).to(input.dtype)
        else:
            x = torch.nn.functional.rms_norm(input, self.normalized_shape, weight, self.eps)
        uncast = getattr(ops, "uncast_bias_weight", None)
        if uncast is not None:
            uncast(self, weight, bias, offload_stream)
        return x

    target.forward_comfy_cast_weights = forward_comfy_cast_weights
    target._h3_fp32_rmsnorm = True
    return "applied"


try:
    logging.info("H3_FP32_RMSNORM %s", _install_fp32_rmsnorm())
except Exception as exc:
    logging.warning("H3_FP32_RMSNORM failed: %s: %s", type(exc).__name__, exc)

NODE_CLASS_MAPPINGS = {
    "H3SaveConditioning": H3SaveConditioning,
    "H3LoadConditioning": H3LoadConditioning,
    "H3LatentProbe": H3LatentProbe,
    "H3Fp32TextBranch": H3Fp32TextBranch,
    "H3SaveLatent": H3SaveLatent,
    "H3LoadLatent": H3LoadLatent,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "H3SaveConditioning": "H3 Save Precomputed Conditioning",
    "H3LoadConditioning": "H3 Load Precomputed Conditioning",
    "H3LatentProbe": "H3 Sampled Latent Probe",
    "H3Fp32TextBranch": "H3 fp32 Text Branch",
    "H3SaveLatent": "H3 Save Sampled Latent",
    "H3LoadLatent": "H3 Load Sampled Latent",
}
'''

COMFY_PROCESS: subprocess.Popen[bytes] | None = None
COMFY_LOG_HANDLE: Any = None


def _log(msg: str) -> None:
    print(msg, flush=True)


def _curl_get_json(url: str, *, timeout_s: int = 30) -> dict[str, Any]:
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


def _curl_post_json(url: str, payload: dict[str, Any], *, timeout_s: int = 120) -> dict[str, Any]:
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


def _run_apt(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    _log(f"$ apt-get {' '.join(args)}")
    res = subprocess.run(["apt-get", *args], capture_output=True, text=True, check=False)
    if check and res.returncode != 0:
        raise RuntimeError(f"apt-get 失败 ({res.returncode}): {res.stderr[-1500:]}")
    return res


def _run_git(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    _log(f"$ git {' '.join(args)}")
    res = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if check and res.returncode != 0:
        raise RuntimeError(f"git 失败 ({res.returncode}): {res.stderr[-1500:]}")
    return res


def _run_rclone_cmd(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(["rclone", *args], capture_output=True, text=True, check=False)
    if check and res.returncode != 0:
        raise RuntimeError(f"rclone 失败 ({res.returncode}): {res.stderr[-1500:]}")
    return res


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


def _write_torch_constraints() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    installed: dict[str, str] = {}
    for dist in importlib_metadata.distributions():
        raw = dist.metadata.get("Name")
        if not raw or not _is_protected_pkg(raw):
            continue
        installed[_canonical_pkg(raw)] = str(dist.version)
    pins = dict(PINNED_COLAB_DEPS)
    pins.update(installed)
    lines = [f"{k}=={v}" for k, v in sorted(pins.items())]
    (WORK_DIR / "torch_lock.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _pip_install_without_touching_torch(label: str) -> None:
    before = _protected_snapshot()
    _write_torch_constraints()
    _log(f"[pip] 为 {label} 安装固定版本约束依赖（锁定 torch/triton）...")
    if label == "comfyui":
        res = subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "install",
                "-q",
                "--index-url",
                PYPI_INDEX_URL,
                "-c",
                "/content/h3_t4_work/torch_lock.txt",
                "-r",
                "/content/ComfyUI/requirements.txt",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    elif label == "gguf":
        res = subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "install",
                "-q",
                "--index-url",
                PYPI_INDEX_URL,
                "-c",
                "/content/h3_t4_work/torch_lock.txt",
                "-r",
                "/content/ComfyUI/custom_nodes/ComfyUI-GGUF/requirements.txt",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    else:
        raise ValueError(f"未知依赖清单标识：{label}")
    if res.returncode != 0:
        raise RuntimeError(f"pip 安装 {label} 失败 ({res.returncode}): {res.stderr[-1500:]}")

    after = _protected_snapshot()
    if before != after:
        raise RuntimeError(f"受保护的 torch/triton 运行时版本发生变化 ({label}): {before} -> {after}")
    _log(f"[pip] {label} 依赖就绪，torch/triton 未被修改")


def _ensure_checkout(
    repo: str,
    dst: Path,
    commit: str,
    *,
    allow_dirty_files: dict[str, str] | None = None,
) -> None:
    if not dst.exists():
        _run_git(["clone", "--filter=blob:none", repo, str(dst)])
    dirty_lines = [
        ln for ln in _run_git(["-C", str(dst), "status", "--porcelain", "--untracked-files=no"]).stdout.splitlines() if ln.strip()
    ]
    if dirty_lines:
        if not allow_dirty_files:
            raise RuntimeError(f"仓库存在未清理改动 ({dst}): {'; '.join(dirty_lines[:5])}")
        for ln in dirty_lines:
            rel_file = ln[3:].strip()
            expected_hash = allow_dirty_files.get(rel_file)
            candidate = dst / rel_file
            if not expected_hash or not candidate.is_file() or _sha256_file(candidate) != expected_hash:
                raise RuntimeError(f"仓库改动文件未通过哈希校验 ({dst}): {ln}")
    head = _run_git(["-C", str(dst), "rev-parse", "HEAD"]).stdout.strip()
    if head != commit:
        _run_git(["-C", str(dst), "fetch", "origin", commit])
        _run_git(["-C", str(dst), "checkout", "--force", "--detach", commit])
    head2 = _run_git(["-C", str(dst), "rev-parse", "HEAD"]).stdout.strip()
    if head2 != commit:
        raise RuntimeError(f"仓库提交核验失败 ({dst}): {head2} != {commit}")


def _ensure_system_tools(need_rclone: bool) -> None:
    req = ["aria2c", "ffmpeg", "ffprobe"] + (["rclone"] if need_rclone else [])
    missing = [t for t in req if not shutil.which(t)]
    if missing:
        _log(f"[setup] 通过 apt-get 安装缺失系统工具：{', '.join(missing)}")
        _run_apt(["update", "-qq"])
        pkgs = ["aria2", "ffmpeg"] + (["rclone"] if need_rclone else [])
        _run_apt(["install", "-y", "-qq", *pkgs])
    for t in req:
        if not shutil.which(t):
            raise RuntimeError(f"PATH 缺少必需系统工具：{t}")


def _run_rclone_stream(args: list[str], *, label: str) -> None:
    _log(f"$ rclone {' '.join(args)}")
    started = time.monotonic()
    proc = subprocess.Popen(["rclone", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail: list[str] = []
    done = threading.Event()

    def _reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            s = line.strip()
            if s:
                tail.append(s)
                if len(tail) > 20:
                    del tail[:-20]
        done.set()

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    last_beat = started
    while not done.is_set() or proc.poll() is None:
        now = time.monotonic()
        if now - last_beat >= 15.0:
            last_msg = tail[-1] if tail else "传输中..."
            _log(f"[{label} {now - started:.0f}s] {last_msg[:140]}")
            last_beat = now
        done.wait(timeout=1.0)
    t.join(timeout=2.0)
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"rclone {label} 失败 (rc={rc}):\n" + "\n".join(tail[-10:]))
    _log(f"[{label}-ok] 完成（耗时 {time.monotonic() - started:.1f}s）")


def _rclone_free_bytes() -> int:
    res = _run_rclone_cmd(["about", "h3drive:", "--json", "--config", str(RCLONE_CONF)])
    return int(json.loads(res.stdout).get("free", 10**15))


def _rclone_mkdir(rel_dir: str) -> None:
    target = f"{RCLONE_REMOTE}/{rel_dir}" if rel_dir else RCLONE_REMOTE
    _run_rclone_cmd(["mkdir", target, "--config", str(RCLONE_CONF)])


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
    expected_size: int | None = None,
    expected_sha256: str = "",
    label: str = "rclone-pull",
) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        raise RuntimeError(f"拒绝覆盖符号链接：{dst}")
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
        if expected_size is not None and actual != expected_size:
            raise RuntimeError(f"rclone 拉取字节数不一致 ({rel_remote}): {actual} != {expected_size}")
        if expected_sha256:
            _log(f"[verify] 核验拉取文件 SHA-256：{dst.name}")
            actual_sha = _sha256_file(tmp_dst)
            if actual_sha != expected_sha256:
                raise RuntimeError(f"rclone 拉取 SHA-256 校验失败 ({rel_remote}): {actual_sha} != {expected_sha256}")
        if dst.is_symlink():
            raise RuntimeError(f"拒绝覆盖符号链接：{dst}")
        os.replace(tmp_dst, dst)


def _rclone_push(src: Path, rel_remote: str, *, label: str = "rclone-push") -> None:
    actual = src.stat().st_size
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
    if remote_sz != actual:
        raise RuntimeError(f"rclone 上传核验失败 ({rel_remote}): 远端={remote_sz} != {actual}")


def _ensure_python_basics() -> None:
    _write_torch_constraints()
    try:
        import huggingface_hub  # noqa: F401
    except ImportError:
        subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "install",
                "-q",
                "--index-url",
                PYPI_INDEX_URL,
                "-c",
                "/content/h3_t4_work/torch_lock.txt",
                "huggingface-hub==2.5.0",
            ],
            check=True,
        )
    try:
        import psutil  # noqa: F401
    except ImportError:
        subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "install",
                "-q",
                "--index-url",
                PYPI_INDEX_URL,
                "-c",
                "/content/h3_t4_work/torch_lock.txt",
                "psutil==7.2.2",
            ],
            check=True,
        )
    try:
        import PIL  # noqa: F401
    except ImportError:
        subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "install",
                "-q",
                "--index-url",
                PYPI_INDEX_URL,
                "-c",
                "/content/h3_t4_work/torch_lock.txt",
                "Pillow==13.0.0",
            ],
            check=True,
        )
    try:
        import safetensors  # noqa: F401
    except ImportError:
        subprocess.run(
            [
                "python3",
                "-m",
                "pip",
                "install",
                "-q",
                "--index-url",
                PYPI_INDEX_URL,
                "-c",
                "/content/h3_t4_work/torch_lock.txt",
                "safetensors==0.8.0",
            ],
            check=True,
        )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(16 * 1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _copy_sequential(
    src: Path,
    dst: Path,
    *,
    expected_size: int | None = None,
    expected_sha256: str = "",
    label: str,
    fsync: bool = False,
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
                if expected_size and now - last_beat >= 12.0:
                    pct = copied / expected_size * 100.0
                    mb_s = copied / (1024 * 1024) / max(0.1, now - started)
                    _log(f"[copy] {label}: {copied / GIB:.2f}/{expected_size / GIB:.2f} GiB ({pct:.1f}%, {mb_s:.1f} MiB/s)")
                    last_beat = now
            f_out.flush()
            if fsync:
                os.fsync(f_out.fileno())
        if expected_size is not None and tmp_dst.stat().st_size != expected_size:
            raise RuntimeError(f"文件复制大小校验失败：{dst}")
        if expected_sha256:
            _log(f"[verify] 核验复制文件 SHA-256：{dst.name}")
            actual_sha = _sha256_file(tmp_dst)
            if actual_sha != expected_sha256:
                raise RuntimeError(f"文件复制 SHA-256 校验失败 ({dst}): {actual_sha} != {expected_sha256}")
        if dst.is_symlink():
            raise RuntimeError(f"拒绝写入符号链接目标：{dst}")
        os.replace(tmp_dst, dst)


def _download_via_aria2_or_hf(spec: dict[str, Any], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise RuntimeError(f"拒绝覆盖符号链接：{target}")
    expected = int(spec["bytes"])
    _log(f"[aria2] 并发拉取 {spec['rel_path']} ({expected / GIB:.2f} GiB)...")
    started = time.monotonic()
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
            str(target.parent),
            "-o",
            target.name,
            spec["url"],
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    tail: list[str] = []
    done = threading.Event()

    def _reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            s = line.strip()
            if s:
                tail.append(s)
                if len(tail) > 15:
                    del tail[:-15]
        done.set()

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    last_beat = started
    while not done.is_set() or proc.poll() is None:
        now = time.monotonic()
        if now - last_beat >= 15.0:
            cur = target.stat().st_size if target.is_file() else 0
            pct = cur / expected * 100.0 if expected > 0 else 0.0
            mb_s = cur / (1024 * 1024) / max(0.1, now - started)
            _log(f"[aria2] {target.name}: {cur / GIB:.2f}/{expected / GIB:.2f} GiB ({pct:.1f}%, ~{mb_s:.1f} MiB/s)")
            last_beat = now
        done.wait(timeout=1.0)
    t.join(timeout=2.0)
    rc = proc.wait()

    if rc != 0 or not target.is_file() or target.stat().st_size != expected:
        _log(f"[warn] aria2c 未能完整拉取 (rc={rc})，改用 hf_hub_download 续传...")
        from huggingface_hub import hf_hub_download

        with tempfile.TemporaryDirectory() as tmpdir:
            fetched = Path(
                hf_hub_download(
                    repo_id=spec["repo"],
                    filename=spec["hf_filename"],
                    revision=spec.get("revision"),
                    local_dir=tmpdir,
                    token=False,
                )
            )
            _copy_sequential(fetched, target, expected_size=expected, label=target.name)

    if not target.is_file() or target.stat().st_size != expected:
        raise RuntimeError(f"模型下载大小校验失败：{target}")
    _log(f"[verify] 正在核验 SHA-256：{target.name} ({expected / GIB:.2f} GiB)...")
    digest = _sha256_file(target)
    if digest != spec["sha256"]:
        with target.open("wb"):
            pass
        raise RuntimeError(f"SHA-256 校验失败 ({target.name}): {digest} != {spec['sha256']}")
    _log(f"[download-ok] {target.name} 核验通过（耗时 {time.monotonic() - started:.1f}s）")


def _stage_and_cache_models(skip_text_encoder: bool, *, use_rclone: bool, use_fuse: bool) -> None:
    if use_rclone:
        _rclone_mkdir("models")

    missing_drive_bytes = 0
    for spec in MODEL_SPECS:
        if skip_text_encoder and spec["key"] == "text_encoder":
            continue
        if use_rclone:
            sz = _rclone_remote_size(f"models/{spec['rel_path']}")
            if sz != int(spec["bytes"]):
                missing_drive_bytes += int(spec["bytes"])
        elif use_fuse:
            drive_file = DRIVE_CACHE_MODELS / spec["rel_path"]
            if not (drive_file.is_file() and drive_file.stat().st_size == spec["bytes"]):
                missing_drive_bytes += int(spec["bytes"])

    if (use_rclone or use_fuse) and missing_drive_bytes > 0:
        drive_free = _rclone_free_bytes() if use_rclone else shutil.disk_usage(DRIVE_ROOT).free
        if drive_free < missing_drive_bytes + 2 * GIB:
            raise RuntimeError(f"Google 云盘可用空间不足：当前 {drive_free / GIB:.2f} GiB，需要 {missing_drive_bytes / GIB:.2f} GiB + 2 GiB。")

    for spec in MODEL_SPECS:
        rel_path = spec["rel_path"]
        expected = int(spec["bytes"])
        comfy_file = COMFY_DIR / "models" / rel_path
        comfy_file.parent.mkdir(parents=True, exist_ok=True)

        if skip_text_encoder and spec["key"] == "text_encoder":
            _log(f"[skip] {rel_path}：条件编码已在云盘命中，跳过拉取 14.6 GiB 文本编码器。")
            continue

        in_local = (
            comfy_file.is_file()
            and not comfy_file.is_symlink()
            and comfy_file.stat().st_size == expected
            and _sha256_file(comfy_file) == spec["sha256"]
        )
        if use_rclone:
            if _rclone_remote_size(f"models/{rel_path}") == expected:
                _log(f"[cache-hit] {RCLONE_REMOTE}/models/{rel_path} ({expected / GIB:.2f} GiB)")
                if not in_local:
                    _rclone_pull(
                        f"models/{rel_path}",
                        comfy_file,
                        expected_size=expected,
                        expected_sha256=spec["sha256"],
                        label=f"Drive->SSD {comfy_file.name}",
                    )
            else:
                if not in_local:
                    _download_via_aria2_or_hf(spec, comfy_file)
                _rclone_push(comfy_file, f"models/{rel_path}", label=f"SSD->Drive {comfy_file.name}")
        elif use_fuse:
            drive_file = DRIVE_CACHE_MODELS / rel_path
            drive_file.parent.mkdir(parents=True, exist_ok=True)
            if drive_file.is_file() and drive_file.stat().st_size == expected:
                if not in_local:
                    _copy_sequential(
                        drive_file,
                        comfy_file,
                        expected_size=expected,
                        expected_sha256=spec["sha256"],
                        label=f"Drive->SSD {comfy_file.name}",
                        fsync=False,
                    )
            else:
                if not in_local:
                    _download_via_aria2_or_hf(spec, comfy_file)
                _copy_sequential(
                    comfy_file,
                    drive_file,
                    expected_size=expected,
                    expected_sha256=spec["sha256"],
                    label=f"SSD->Drive {comfy_file.name}",
                    fsync=True,
                )
        else:
            if not in_local:
                _download_via_aria2_or_hf(spec, comfy_file)
        if _sha256_file(comfy_file) != spec["sha256"]:
            with comfy_file.open("wb"):
                pass
            raise RuntimeError(f"模型最终 SHA-256 校验失败：{comfy_file}")


def _stop_comfy(timeout_s: float = 15.0) -> None:
    global COMFY_PROCESS, COMFY_LOG_HANDLE
    if COMFY_PROCESS is not None and COMFY_PROCESS.poll() is None:
        try:
            os.killpg(COMFY_PROCESS.pid, signal.SIGTERM)
            COMFY_PROCESS.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            os.killpg(COMFY_PROCESS.pid, signal.SIGKILL)
            COMFY_PROCESS.wait(timeout=15.0)
        except ProcessLookupError:
            pass
    COMFY_PROCESS = None
    if COMFY_LOG_HANDLE is not None:
        COMFY_LOG_HANDLE.close()
        COMFY_LOG_HANDLE = None


def _supported_cli_flags() -> set[str]:
    text = (COMFY_DIR / "comfy" / "cli_args.py").read_text(encoding="utf-8")
    return set(re.findall(r'"(--[a-z0-9][a-z0-9-]*)"', text)) | set(re.findall(r"'(--[a-z0-9][a-z0-9-]*)'", text))


def _start_comfy(dtype_flag: str | None = None, *, timeout_s: float = 900.0) -> tuple[dict[str, Any], int]:
    global COMFY_PROCESS, COMFY_LOG_HANDLE

    _stop_comfy()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    log_offset = COMFY_LOG.stat().st_size if COMFY_LOG.exists() else 0
    COMFY_LOG_HANDLE = COMFY_LOG.open("a", encoding="utf-8", buffering=1)

    supported = _supported_cli_flags()
    use_bf16 = bool(dtype_flag == "--bf16-unet" and "--bf16-unet" in supported)
    use_triton = "--enable-triton-backend" in supported

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    _log(f"[comfy] 启动子进程 (bf16_unet={use_bf16}, triton={use_triton})")
    if use_bf16 and use_triton:
        COMFY_PROCESS = subprocess.Popen(
            ["python3", "main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch", "--preview-method", "none", "--cache-classic", "--bf16-unet", "--enable-triton-backend"],
            cwd=str(COMFY_DIR),
            env=env,
            stdout=COMFY_LOG_HANDLE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    elif use_bf16:
        COMFY_PROCESS = subprocess.Popen(
            ["python3", "main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch", "--preview-method", "none", "--cache-classic", "--bf16-unet"],
            cwd=str(COMFY_DIR),
            env=env,
            stdout=COMFY_LOG_HANDLE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    elif use_triton:
        COMFY_PROCESS = subprocess.Popen(
            ["python3", "main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch", "--preview-method", "none", "--cache-classic", "--enable-triton-backend"],
            cwd=str(COMFY_DIR),
            env=env,
            stdout=COMFY_LOG_HANDLE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    else:
        COMFY_PROCESS = subprocess.Popen(
            ["python3", "main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch", "--preview-method", "none", "--cache-classic"],
            cwd=str(COMFY_DIR),
            env=env,
            stdout=COMFY_LOG_HANDLE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    deadline = time.monotonic() + timeout_s
    last_beat = time.monotonic()
    while time.monotonic() < deadline:
        if COMFY_PROCESS.poll() is not None:
            tail = COMFY_LOG.read_text(encoding="utf-8", errors="replace")[-6000:]
            raise RuntimeError(f"ComfyUI 启动退出 (code={COMFY_PROCESS.returncode}):\n{tail}")
        try:
            stats = _curl_get_json(f"{BASE_URL}/system_stats", timeout_s=5)
            _log("[comfy] 服务就绪。")
            return stats, log_offset
        except Exception:  # noqa: BLE001
            pass
        now = time.monotonic()
        if now - last_beat >= 15.0:
            _log("[comfy] 等待服务启动...")
            last_beat = now
        time.sleep(2.0)
    raise TimeoutError("ComfyUI 启动超时。")


def _tail_log_since(offset: int) -> str:
    if COMFY_LOG_HANDLE is not None:
        COMFY_LOG_HANDLE.flush()
    if not COMFY_LOG.exists():
        return ""
    with COMFY_LOG.open("rb") as f:
        f.seek(offset)
        return f.read().decode("utf-8", errors="replace")


def _align_frames(duration_seconds: float) -> int:
    n = max(5, round(duration_seconds * 24))
    return n + (5 - (n % 17)) % 17


TQDM_RE = re.compile(r"(\d+)%\|[^|\n]*\|\s*(\d+)/(\d+)\s*\[([0-9:]+)<([0-9:]+|\?)(?:,\s*([0-9.]+)(s/it|it/s))?")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _latest_tqdm_line(text: str) -> str:
    clean = ANSI_RE.sub("", text).replace("\r", "\n")
    matches = list(TQDM_RE.finditer(clean))
    if not matches:
        return ""
    pct, done, total, elapsed, rem, rate, unit = matches[-1].groups()
    return f"step {done}/{total} ({pct}%) elapsed={elapsed} rem={rem} rate={rate or '?'}{unit or ''}"


def _gpu_and_rss_str() -> str:
    import psutil

    rss_str = "?"
    vram_str = "?"
    try:
        if COMFY_PROCESS is not None and COMFY_PROCESS.poll() is None:
            p = psutil.Process(COMFY_PROCESS.pid)
            rss = p.memory_info().rss + sum(c.memory_info().rss for c in p.children(recursive=True))
            rss_str = f"{rss / GIB:.2f}GiB"
    except Exception:  # noqa: BLE001
        pass
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        ).strip().splitlines()[0]
        used, tot = [float(x) for x in out.split(",")]
        vram_str = f"{used:.0f}/{tot:.0f}MiB"
    except Exception:  # noqa: BLE001
        pass
    return f"RSS={rss_str} VRAM={vram_str}"


def _poll_prompt(prompt_id: str, log_offset: int, *, stage_label: str, timeout_s: float) -> dict[str, Any]:
    started = time.monotonic()
    last_beat = started
    while time.monotonic() < timeout_s:
        if COMFY_PROCESS is not None and COMFY_PROCESS.poll() is not None:
            tail = _tail_log_since(log_offset)[-5000:]
            raise RuntimeError(f"ComfyUI 在 {stage_label} 中途退出：\n{tail}")
        try:
            hist = _curl_get_json(f"{BASE_URL}/history/{prompt_id}", timeout_s=60)
            if prompt_id in hist:
                run = hist[prompt_id]
                status = run.get("status", {})
                if status.get("status_str") == "error":
                    tail = _tail_log_since(log_offset)[-5000:]
                    raise RuntimeError(f"{stage_label} 失败：\n{json.dumps(status, indent=2, ensure_ascii=False)}\n--- 日志 ---\n{tail}")
                if status.get("completed") is True or status.get("status_str") == "success":
                    return run
        except RuntimeError:
            raise
        except Exception:  # noqa: BLE001
            pass
        now = time.monotonic()
        if now - last_beat >= 20.0:
            slice_txt = _tail_log_since(log_offset)
            prog = _latest_tqdm_line(slice_txt)
            last_nonempty = ""
            for ln in reversed(slice_txt.splitlines()):
                s = ln.strip()
                if s:
                    last_nonempty = re.sub(r"\s+", " ", s)[-120:]
                    break
            info = prog or last_nonempty or "执行中..."
            _log(f"[{stage_label} {now - started:.0f}s] {info} | {_gpu_and_rss_str()}")
            last_beat = now
        time.sleep(5.0)
    raise TimeoutError(f"{stage_label} 超过 {timeout_s}s 超时")


def _decode_fill(node_type: str, known: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    spec_in = schema[node_type].get("input", {})
    required = spec_in.get("required") or {}
    optional = spec_in.get("optional") or {}
    inputs: dict[str, Any] = {}
    for name, value in known.items():
        if name in optional and name not in required:
            inputs[name] = value
    unknown = sorted(set(known) - set(required) - set(optional))
    if unknown:
        raise RuntimeError(f"{node_type} 不支持参数：{unknown}")
    for name, spec in required.items():
        if name in known:
            inputs[name] = known[name]
            continue
        options = spec[0] if spec else None
        config = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
        dynamic = config.get("options") if options == "COMFY_DYNAMICCOMBO_V3" else None
        if dynamic:
            choice = next(
                (o for o in dynamic if o.get("key") == "auto" and not ((o.get("inputs") or {}).get("required") or {})),
                next((o for o in dynamic if not ((o.get("inputs") or {}).get("required") or {})), None),
            )
            if choice is None:
                raise RuntimeError(f"{node_type}.{name} 缺少无必填子项的动态选项")
            inputs[name] = choice["key"]
        elif isinstance(options, list) and options:
            inputs[name] = config.get("default", options[0])
        elif "default" in config:
            inputs[name] = config["default"]
        else:
            raise RuntimeError(f"{node_type} 缺少必填输入：{name}")
    return inputs


def _stage_input_image(src_str: str, dst_name: str) -> tuple[str, str]:
    src = Path(src_str)
    if src.is_symlink():
        raise ValueError(f"拒绝读取符号链接参考帧：{src}")
    resolved = src.resolve()
    if not resolved.is_relative_to(CONTENT_DIR.resolve()):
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
    return dst.name, _sha256_file(resolved)


def _validate_cond_tree_node(node: Any, available_keys: set[str], f: Any, torch_mod: Any) -> int:
    if isinstance(node, dict) and "__h3_t__" in node:
        tag = node["__h3_t__"]
        if tag == "tensor":
            tkey = node.get("k")
            if not isinstance(tkey, str) or tkey not in available_keys:
                raise ValueError(f"缺失张量键：{tkey!r}")
            tensor = f.get_tensor(tkey)
            if int(tensor.numel()) <= 0:
                raise ValueError(f"张量元素数为空：{tkey} (shape={tuple(tensor.shape)})")
            if not tensor.is_floating_point():
                return 0
            if not bool(torch_mod.isfinite(tensor).all().item()):
                raise ValueError(f"张量包含非有限值：{tkey}")
            return 1
        if tag in {"torch_nested", "comfy_nested"}:
            parts = node.get("p")
            if not isinstance(parts, list):
                raise ValueError(f"{tag} 缺少 parts 列表")
            return sum(_validate_cond_tree_node(part, available_keys, f, torch_mod) for part in parts)
        if tag in {"tuple", "list"}:
            vals = node.get("v")
            if not isinstance(vals, list):
                raise ValueError(f"{tag} 缺少 values 列表")
            return sum(_validate_cond_tree_node(val, available_keys, f, torch_mod) for val in vals)
        if tag == "dict":
            items = node.get("v")
            if not isinstance(items, list):
                raise ValueError("dict 缺少键值对列表")
            total = 0
            for entry in items:
                if not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[0], str):
                    raise ValueError("dict 项格式非法")
                total += _validate_cond_tree_node(entry[1], available_keys, f, torch_mod)
            return total
        raise ValueError(f"未知序列化标签：{tag!r}")
    if node is None or isinstance(node, (bool, int, str)):
        return 0
    if isinstance(node, float):
        if not math.isfinite(node):
            raise ValueError(f"元数据包含非有限浮点值：{node!r}")
        return 0
    raise ValueError(f"元数据包含非法节点类型：{type(node).__name__}")


def _clear_corrupt_cond_files(*paths: Path) -> None:
    for p in paths:
        if p.is_file() and not p.is_symlink():
            with p.open("wb"):
                pass


def _validate_cond_cache(cond_file: Path, *, expected_key: str, summary_file: Path | None = None) -> tuple[bool, str]:
    try:
        if not cond_file.is_file() or cond_file.is_symlink():
            return False, "条件缓存文件不存在或为符号链接"
        actual_bytes = cond_file.stat().st_size
        if actual_bytes <= 0:
            return False, "条件缓存文件为空"
        if summary_file is None or summary_file.is_symlink() or not summary_file.is_file():
            return False, "缺少有效的 summary.json，无法校验条件缓存 SHA-256"
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
        if not isinstance(summary, dict):
            return False, "summary.json 顶层必须为对象"
        if summary.get("key") != expected_key:
            return False, f"summary.key 不匹配 ({summary.get('key')!r} != {expected_key!r})"
        if summary.get("bytes") != actual_bytes:
            return False, f"summary.bytes 不匹配 ({summary.get('bytes')!r} != {actual_bytes})"
        expected_sha = summary.get("sha256")
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            return False, "summary.json 缺少有效的 sha256 摘要"
        actual_sha = _sha256_file(cond_file)
        if actual_sha != expected_sha:
            return False, f"cond SHA-256 与 summary 不匹配 ({actual_sha} != {expected_sha})"
        from safetensors import safe_open
        import torch

        with safe_open(str(cond_file), framework="pt", device="cpu") as f:
            meta = f.metadata() or {}
            if meta.get("h3_schema") != "2":
                return False, f"h3_schema 版本非法 ({meta.get('h3_schema')!r})"
            tree_raw = meta.get("h3_tree")
            if not isinstance(tree_raw, str) or not tree_raw:
                return False, "缺少 h3_tree 元数据"
            tree = json.loads(tree_raw)
            if not isinstance(tree, dict) or tree.get("__h3_t__") != "dict" or not isinstance(tree.get("v"), list):
                return False, "h3_tree 顶层结构必须为序列化字典"
            top_map: dict[str, Any] = {}
            for entry in tree["v"]:
                if not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[0], str):
                    return False, "h3_tree 顶层字典条目格式非法"
                top_map[entry[0]] = entry[1]
            if not {"conditioning", "samples"} <= set(top_map):
                return False, f"条件缓存缺少必需顶层键：{sorted({'conditioning', 'samples'} - set(top_map))}"
            cond_node = top_map["conditioning"]
            samples_node = top_map["samples"]
            if not isinstance(cond_node, dict) or cond_node.get("__h3_t__") not in {"list", "tuple"}:
                return False, "conditioning 字段结构必须为序列化 list/tuple"
            if not isinstance(samples_node, dict) or samples_node.get("__h3_t__") != "dict":
                return False, "samples 字段结构必须为序列化 dict"
            avail_keys = set(f.keys())
            cond_tensors = _validate_cond_tree_node(cond_node, avail_keys, f, torch)
            if cond_tensors < 1:
                return False, "conditioning 未包含有效张量"
            sample_tensors = _validate_cond_tree_node(samples_node, avail_keys, f, torch)
            if sample_tensors < 1:
                return False, "samples 未包含有效张量"
            _validate_cond_tree_node(tree, avail_keys, f, torch)
        return True, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Colab T4 专用 MiniMax-H3 三阶段分离推理脚本（GGUF Q4_K_M + Turbo v4 LoRA + 云盘永久缓存）。"
    )
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv: list[str] | None = None) -> int:
    _parse_args(argv)
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("当前 Colab 运行时未检测到 CUDA GPU。")
    use_rclone = RCLONE_CONF.is_file()
    use_fuse = (not use_rclone) and DRIVE_ROOT.is_dir()
    if not JOB_PATH.is_file():
        raise FileNotFoundError(f"缺少任务配置：{JOB_PATH}")

    job = json.loads(JOB_PATH.read_text(encoding="utf-8"))
    mode = str(job.get("mode", "t2va")).strip().lower()
    if mode not in {"t2va", "i2va", "fl2va"}:
        raise ValueError(f"不支持的模式：{mode!r}")

    width_raw = job.get("width", 864)
    height_raw = job.get("height", 480)
    dur_raw = job.get("duration_seconds", 5.0)
    steps_raw = job.get("steps", 6)
    seed_raw = job.get("seed", 42)
    lora_raw = job.get("lora_strength", 1.0)
    use_lora_raw = job.get("use_lora", True)
    crf_raw = job.get("crf", 19)
    if not isinstance(use_lora_raw, bool):
        raise ValueError(f"use_lora 必须为布尔值：{use_lora_raw!r}")
    use_lora = bool(use_lora_raw)
    for field_name, val in (("width", width_raw), ("height", height_raw), ("steps", steps_raw), ("seed", seed_raw), ("crf", crf_raw)):
        if isinstance(val, bool) or not isinstance(val, int):
            raise ValueError(f"{field_name} 必须为整数：{val!r}")
    for field_name, val in (("duration_seconds", dur_raw), ("lora_strength", lora_raw)):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"{field_name} 必须为数字：{val!r}")

    width = int(width_raw)
    height = int(height_raw)
    duration_seconds = float(dur_raw)
    steps = int(steps_raw)
    seed = int(seed_raw)
    lora_strength = float(lora_raw)
    crf = int(crf_raw)
    if not use_lora:
        raise ValueError("T4 GGUF 路径仅支持 Turbo LoRA 加速（要求 use_lora=true 且 lora_strength > 0）；无 LoRA 档请改用 L4/A100/G4。")
    if not (0 <= crf <= 51):
        raise ValueError(f"crf 必须在 0~51 之间：{crf}")
    filename_prefix = str(job.get("filename_prefix", "sample_t4_864x480")).strip()
    if not SAFE_PREFIX_RE.fullmatch(filename_prefix) or ".." in filename_prefix:
        raise ValueError(f"filename_prefix 仅允许字母数字开头及 ._-（1~96 位）：{filename_prefix!r}")
    prompt = str(job.get("prompt", "")).strip()

    if width <= 0 or height <= 0 or width % 32 != 0 or height % 32 != 0 or width * height > 1344 * 768:
        raise ValueError(f"宽高必须为 32 的倍数且不超过 1344x768：{width}x{height}")
    if not (math.isfinite(duration_seconds) and 4.0 <= duration_seconds <= 15.0):
        raise ValueError(f"时长必须在 4.0~15.0s：{duration_seconds}")
    if not (1 <= steps <= 50):
        raise ValueError(f"steps 必须在 1~50 之间：{steps}")
    if seed < 0 or seed > (1 << 63) - 1:
        raise ValueError(f"seed 超出合法非负整数范围：{seed}")
    if not (math.isfinite(lora_strength) and 0.0 < lora_strength <= 2.0):
        raise ValueError(f"T4 GGUF 路径要求 lora_strength 位于 (0.0, 2.0]：{lora_strength}")
    if not prompt:
        raise ValueError("提示词不能为空。")

    first_frame_path = job.get("first_frame")
    last_frame_path = job.get("last_frame")
    if mode == "i2va" and not first_frame_path:
        raise ValueError("i2va 模式必须提供 first_frame 路径。")
    if mode == "fl2va" and (not first_frame_path or not last_frame_path):
        raise ValueError("fl2va 模式必须提供 first_frame 与 last_frame 路径。")

    frames = _align_frames(duration_seconds)
    gpu_name = torch.cuda.get_device_name(0)
    vram_gib = round(torch.cuda.get_device_properties(0).total_memory / GIB, 2)
    _log(f"[env] GPU={gpu_name} ({vram_gib} GiB VRAM), CUDA={torch.version.cuda}, 云盘后端={'rclone' if use_rclone else ('fuse' if use_fuse else 'none')}")
    _log(f"[job] T4 mode={mode}, {width}x{height}, {frames} 帧 ({frames / 24:.3f}s @ 24fps), steps={steps}")

    _ensure_system_tools(need_rclone=use_rclone)
    if use_rclone:
        os.chmod(RCLONE_CONF, 0o600)
    _ensure_python_basics()
    import psutil

    _log(f"[env] 宿主机内存：总计 {psutil.virtual_memory().total / GIB:.2f} GiB，可用 {psutil.virtual_memory().available / GIB:.2f} GiB")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    CONDITIONING_DIR.mkdir(parents=True, exist_ok=True)
    LATENT_DIR.mkdir(parents=True, exist_ok=True)

    setup_t0 = time.monotonic()
    _ensure_checkout(COMFY_REPO, COMFY_DIR, COMFY_COMMIT)
    _pip_install_without_touching_torch("comfyui")
    _ensure_checkout(
        GGUF_REPO,
        GGUF_NODE_DIR,
        GGUF_COMMIT,
        allow_dirty_files={"loader.py": GGUF_LOADER_PATCHED_SHA256},
    )
    _pip_install_without_touching_torch("gguf")

    loader_path = GGUF_NODE_DIR / "loader.py"
    loader_text = loader_path.read_text(encoding="utf-8")
    if GGUF_LOADER_PATCHED not in loader_text:
        if _sha256_file(loader_path) != GGUF_LOADER_ORIG_SHA256:
            raise RuntimeError(f"ComfyUI-GGUF loader.py 原始哈希与预期不一致：{loader_path}")
        if loader_text.count(GGUF_LOADER_ANCHOR) != 1:
            raise RuntimeError(f"ComfyUI-GGUF loader.py 补丁锚点数量异常：{loader_path}")
        loader_path.write_text(loader_text.replace(GGUF_LOADER_ANCHOR, GGUF_LOADER_PATCHED, 1), encoding="utf-8")
        if _sha256_file(loader_path) != GGUF_LOADER_PATCHED_SHA256:
            raise RuntimeError(f"ComfyUI-GGUF loader.py 补丁后哈希校验失败：{loader_path}")
        _log("[patch] 已向 ComfyUI-GGUF IMG_ARCH_LIST 注入 minimax_h3 并校验补丁后 SHA-256")
    elif _sha256_file(loader_path) != GGUF_LOADER_PATCHED_SHA256:
        raise RuntimeError(f"ComfyUI-GGUF loader.py 补丁校验不通过：{loader_path}")

    _ensure_checkout(TURBO_NODE_REPO, TURBO_NODE_DIR, TURBO_NODE_COMMIT)
    if not (TURBO_NODE_DIR / "h3_silu_temb_grid.safetensors").is_file():
        raise FileNotFoundError("缺少 h3_silu_temb_grid.safetensors")

    CONTROL_NODE_DIR.mkdir(parents=True, exist_ok=True)
    (CONTROL_NODE_DIR / "__init__.py").write_text(CONTROL_NODE_CODE, encoding="utf-8")

    ff_name, ff_sha = _stage_input_image(str(first_frame_path), "h3_first_frame.png") if first_frame_path else ("", "")
    lf_name, lf_sha = _stage_input_image(str(last_frame_path), "h3_last_frame.png") if last_frame_path else ("", "")

    geometry = {"width": width, "height": height, "length": frames}
    cond_key = "cond-" + hashlib.sha256(
        json.dumps(
            {
                "repo": BASE_MODEL_REPO,
                "revision": BASE_MODEL_REV,
                "mode": mode,
                "text_encoder_sha256": MODEL_SPECS[0]["sha256"],
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                "first_frame_sha256": ff_sha,
                "last_frame_sha256": lf_sha,
                **geometry,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()[:32]

    local_cond_file = CONDITIONING_DIR / f"{cond_key}.safetensors"
    local_summary_file = CONDITIONING_DIR / f"{cond_key}.summary.json"
    drive_cond_file = DRIVE_CACHE_COND / f"{cond_key}.safetensors"
    drive_summary_file = DRIVE_CACHE_COND / f"{cond_key}.summary.json"
    has_cached_cond = False
    if local_cond_file.is_file():
        cond_ok, cond_reason = _validate_cond_cache(
            local_cond_file,
            expected_key=cond_key,
            summary_file=local_summary_file,
        )
        if cond_ok:
            has_cached_cond = True
            _log(f"[Stage A] 复用并已核验本地 SSD 条件缓存：{local_cond_file}")
        else:
            _log(f"[warn] 本地条件缓存校验失败（{cond_reason}），将尝试云盘恢复或重跑 Stage A")
            _clear_corrupt_cond_files(local_cond_file, local_summary_file)

    if not has_cached_cond and use_rclone:
        rclone_cond_sz = _rclone_remote_size(f"conditioning/{cond_key}.safetensors")
        sum_sz = _rclone_remote_size(f"conditioning/{local_summary_file.name}")
        if rclone_cond_sz is not None and rclone_cond_sz > 0 and sum_sz is not None and sum_sz > 0:
            try:
                _log(f"[Stage A] 拉取云盘无 Pickle 条件编码缓存与 summary 进行完整性核验：{RCLONE_REMOTE}/conditioning/{cond_key}.safetensors")
                _rclone_pull(
                    f"conditioning/{cond_key}.safetensors",
                    local_cond_file,
                    expected_size=rclone_cond_sz,
                    label="Drive->SSD cond",
                )
                _rclone_pull(
                    f"conditioning/{local_summary_file.name}",
                    local_summary_file,
                    expected_size=sum_sz,
                    label="Drive->SSD cond summary",
                )
                cond_ok, cond_reason = _validate_cond_cache(
                    local_cond_file,
                    expected_key=cond_key,
                    summary_file=local_summary_file,
                )
                if cond_ok:
                    has_cached_cond = True
                else:
                    _log(f"[warn] 云盘条件缓存校验失败（{cond_reason}），自动失效并回退 Stage A 重新拉取文本编码器重建缓存")
                    _clear_corrupt_cond_files(local_cond_file, local_summary_file)
            except Exception as exc:  # noqa: BLE001
                _log(f"[warn] 拉取/核验云盘条件缓存失败（{exc}），自动回退 Stage A 重新拉取文本编码器")
                _clear_corrupt_cond_files(local_cond_file, local_summary_file)
        elif rclone_cond_sz is not None and rclone_cond_sz > 0:
            _log("[warn] 云盘缺少对应 cond .summary.json 校验摘要，跳过缓存并重跑 Stage A 重建完整校验缓存")
    elif not has_cached_cond and use_fuse:
        cond_exists = drive_cond_file.is_file() and not drive_cond_file.is_symlink() and drive_cond_file.stat().st_size > 0
        sum_exists = drive_summary_file.is_file() and not drive_summary_file.is_symlink() and drive_summary_file.stat().st_size > 0
        if cond_exists and sum_exists:
            try:
                _log(f"[Stage A] 复制云盘无 Pickle 条件编码缓存与 summary 进行完整性核验：{drive_cond_file}")
                _copy_sequential(
                    drive_cond_file,
                    local_cond_file,
                    expected_size=drive_cond_file.stat().st_size,
                    label="Drive->SSD cond",
                )
                _copy_sequential(
                    drive_summary_file,
                    local_summary_file,
                    expected_size=drive_summary_file.stat().st_size,
                    label="Drive->SSD cond summary",
                )
                cond_ok, cond_reason = _validate_cond_cache(
                    local_cond_file,
                    expected_key=cond_key,
                    summary_file=local_summary_file,
                )
                if cond_ok:
                    has_cached_cond = True
                else:
                    _log(f"[warn] 云盘条件缓存校验失败（{cond_reason}），自动失效并回退 Stage A 重新拉取文本编码器重建缓存")
                    _clear_corrupt_cond_files(local_cond_file, local_summary_file)
            except Exception as exc:  # noqa: BLE001
                _log(f"[warn] 复制/核验云盘条件缓存失败（{exc}），自动回退 Stage A 重新拉取文本编码器")
                _clear_corrupt_cond_files(local_cond_file, local_summary_file)
        elif cond_exists:
            _log("[warn] 云盘挂载缺少对应 cond .summary.json 校验摘要，跳过缓存并重跑 Stage A 重建完整校验缓存")

    _stage_and_cache_models(skip_text_encoder=has_cached_cond, use_rclone=use_rclone, use_fuse=use_fuse)
    setup_elapsed_s = round(time.monotonic() - setup_t0, 2)

    # --- 阶段 A：文本与首尾帧编码 ---
    stage_a_t0 = time.monotonic()
    if has_cached_cond:
        _log(f"[Stage A] 已通过条件编码缓存完整性核验（schema/tree/tensor/sha256），跳过阶段 A：{local_cond_file}")
    else:
        _log("[Stage A] 启动独立 ComfyUI 进程执行文本/首尾帧编码...")
        _, log_off = _start_comfy(dtype_flag=None)
        obj_a = _curl_get_json(f"{BASE_URL}/object_info", timeout_s=300)
        req_a = ["CLIPLoader", "VAELoader", "MiniMaxH3ImageToVideo", "H3SaveConditioning"]
        if ff_name or lf_name:
            req_a.extend(["LoadImage", "ImageScaleToTotalPixels"])
        for n in req_a:
            if n not in obj_a:
                raise RuntimeError(f"阶段 A 缺少 ComfyUI 节点：{n}")

        pid_a = str(uuid.uuid4())
        h3_in: dict[str, Any] = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, **geometry}
        graph_a: dict[str, Any] = {
            "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": Path(MODEL_SPECS[0]["rel_path"]).name, "type": "minimax", "device": "default"}},
            "3": {"class_type": "VAELoader", "inputs": {"vae_name": Path(MODEL_SPECS[1]["rel_path"]).name}},
        }
        megapixels = round((width * height) / 1_000_000.0, 2)
        if ff_name:
            graph_a["6"] = {"class_type": "LoadImage", "inputs": {"image": ff_name}}
            graph_a["16"] = {
                "class_type": "ImageScaleToTotalPixels",
                "inputs": {"image": ["6", 0], "upscale_method": "nearest-exact", "megapixels": megapixels, "resolution_steps": 32},
            }
            h3_in["first_frame"] = ["16", 0]
        if lf_name:
            graph_a["17"] = {"class_type": "LoadImage", "inputs": {"image": lf_name}}
            graph_a["18"] = {
                "class_type": "ImageScaleToTotalPixels",
                "inputs": {"image": ["17", 0], "upscale_method": "nearest-exact", "megapixels": megapixels, "resolution_steps": 32},
            }
            h3_in["last_frame"] = ["18", 0]

        graph_a["5"] = {"class_type": "MiniMaxH3ImageToVideo", "inputs": h3_in}
        graph_a["40"] = {
            "class_type": "H3SaveConditioning",
            "inputs": {"conditioning": ["5", 0], "samples": ["5", 1], "store_dir": str(CONDITIONING_DIR), "key": cond_key},
        }
        resp_a = _curl_post_json(f"{BASE_URL}/prompt", {"prompt": graph_a, "client_id": "h3-t4-stageA", "prompt_id": pid_a}, timeout_s=120)
        if resp_a.get("node_errors"):
            raise RuntimeError(f"阶段 A 节点报错：{resp_a['node_errors']}")
        _poll_prompt(pid_a, log_off, stage_label="StageA-编码", timeout_s=1800.0)
        cond_ok, cond_reason = _validate_cond_cache(
            local_cond_file,
            expected_key=cond_key,
            summary_file=local_summary_file,
        )
        if not cond_ok:
            raise RuntimeError(f"阶段 A 新生成条件编码文件核验失败：{cond_reason}")
        summary_src = local_summary_file
        if use_rclone:
            _rclone_mkdir("conditioning")
            _rclone_push(local_cond_file, f"conditioning/{cond_key}.safetensors", label="SSD->Drive cond")
            if summary_src.is_file():
                _rclone_push(summary_src, f"conditioning/{summary_src.name}", label="SSD->Drive cond summary")
        elif use_fuse:
            DRIVE_CACHE_COND.mkdir(parents=True, exist_ok=True)
            _copy_sequential(
                local_cond_file,
                drive_cond_file,
                expected_size=local_cond_file.stat().st_size,
                expected_sha256=_sha256_file(local_cond_file),
                label="SSD->Drive cond",
                fsync=True,
            )
            if summary_src.is_file():
                _copy_sequential(
                    summary_src,
                    DRIVE_CACHE_COND / summary_src.name,
                    expected_size=summary_src.stat().st_size,
                    expected_sha256=_sha256_file(summary_src),
                    label="SSD->Drive summary",
                    fsync=True,
                )
        _stop_comfy()
        _log("[Stage A] 编码完成并已关闭进程释放 14.6 GiB 内存页。")
    stage_a_elapsed_s = round(time.monotonic() - stage_a_t0, 2)

    # --- 阶段 B：GGUF Q4_K_M 采样 (--bf16-unet) ---
    stage_b_t0 = time.monotonic()
    _log("[Stage B] 启动独立 ComfyUI (--bf16-unet) 执行 Q4_K_M + Turbo LoRA 采样...")
    _, log_off_b = _start_comfy(dtype_flag="--bf16-unet")
    obj_b = _curl_get_json(f"{BASE_URL}/object_info", timeout_s=300)
    for n in (
        "UnetLoaderGGUF",
        "MiniMaxH3TurboLoRA",
        "H3Fp32TextBranch",
        "H3LoadConditioning",
        "RandomNoise",
        "BasicScheduler",
        "MiniMaxH3TurboSampler",
        "BasicGuider",
        "SamplerCustomAdvanced",
        "H3SaveLatent",
        "H3LatentProbe",
    ):
        if n not in obj_b:
            raise RuntimeError(f"阶段 B 缺少 ComfyUI 节点：{n}")

    latent_key = f"{filename_prefix}_{uuid.uuid4().hex[:8]}"
    pid_b = str(uuid.uuid4())
    graph_b = {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": Path(MODEL_SPECS[3]["rel_path"]).name}},
        "19": {
            "class_type": "MiniMaxH3TurboLoRA",
            "inputs": {"model": ["1", 0], "lora_name": Path(MODEL_SPECS[4]["rel_path"]).name, "strength": lora_strength, "low_vram": False},
        },
        "17": {"class_type": "H3Fp32TextBranch", "inputs": {"model": ["19", 0]}},
        "41": {"class_type": "H3LoadConditioning", "inputs": {"store_dir": str(CONDITIONING_DIR), "key": cond_key}},
        "6": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "7": {"class_type": "BasicScheduler", "inputs": {"model": ["17", 0], "scheduler": "simple", "steps": steps, "denoise": 1.0}},
        "8": {"class_type": "MiniMaxH3TurboSampler", "inputs": {}},
        "9": {"class_type": "BasicGuider", "inputs": {"model": ["17", 0], "conditioning": ["41", 0]}},
        "10": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["6", 0], "guider": ["9", 0], "sampler": ["8", 0], "sigmas": ["7", 0], "latent_image": ["41", 1]},
        },
        "18": {"class_type": "H3SaveLatent", "inputs": {"samples": ["10", 0], "store_dir": str(LATENT_DIR), "key": latent_key}},
        "15": {"class_type": "H3LatentProbe", "inputs": {"samples": ["18", 0], "filename_prefix": f"h3_probe/{latent_key}"}},
    }
    resp_b = _curl_post_json(f"{BASE_URL}/prompt", {"prompt": graph_b, "client_id": "h3-t4-stageB", "prompt_id": pid_b}, timeout_s=120)
    if resp_b.get("node_errors"):
        raise RuntimeError(f"阶段 B 节点报错：{resp_b['node_errors']}")
    _poll_prompt(pid_b, log_off_b, stage_label="StageB-采样", timeout_s=4500.0)
    latent_file = LATENT_DIR / f"{latent_key}.safetensors"
    if not latent_file.is_file() or latent_file.stat().st_size == 0:
        raise RuntimeError(f"采样潜变量未生成：{latent_file}")
    _stop_comfy()
    _log("[Stage B] 采样完成并释放显存与内存。")
    stage_b_elapsed_s = round(time.monotonic() - stage_b_t0, 2)

    # --- 阶段 C：视频/原生 fp32 音频 VAE 解码 ---
    stage_c_t0 = time.monotonic()
    _log("[Stage C] 启动独立 ComfyUI (原生 fp32 Audio VAE) 解码合成 MP4...")
    _, log_off_c = _start_comfy(dtype_flag=None)
    obj_c = _curl_get_json(f"{BASE_URL}/object_info", timeout_s=300)
    for n in ("VAELoader", "H3LoadLatent", "VAEDecode", "VAEDecodeAudio", "CreateVideo", "SaveVideo"):
        if n not in obj_c:
            raise RuntimeError(f"阶段 C 缺少 ComfyUI 节点：{n}")

    video_prefix = f"h3_video/{filename_prefix}_{uuid.uuid4().hex[:6]}"
    pid_c = str(uuid.uuid4())
    graph_c = {
        "1": {"class_type": "VAELoader", "inputs": _decode_fill("VAELoader", {"vae_name": Path(MODEL_SPECS[1]["rel_path"]).name}, obj_c)},
        "2": {"class_type": "VAELoader", "inputs": _decode_fill("VAELoader", {"vae_name": Path(MODEL_SPECS[2]["rel_path"]).name}, obj_c)},
        "3": {"class_type": "H3LoadLatent", "inputs": _decode_fill("H3LoadLatent", {"store_dir": str(LATENT_DIR), "key": latent_key}, obj_c)},
        "4": {"class_type": "VAEDecode", "inputs": _decode_fill("VAEDecode", {"samples": ["3", 0], "vae": ["1", 0]}, obj_c)},
        "5": {"class_type": "VAEDecodeAudio", "inputs": _decode_fill("VAEDecodeAudio", {"samples": ["3", 0], "vae": ["2", 0]}, obj_c)},
        "6": {"class_type": "CreateVideo", "inputs": _decode_fill("CreateVideo", {"images": ["4", 0], "audio": ["5", 0], "fps": 24.0}, obj_c)},
        "7": {"class_type": "SaveVideo", "inputs": _decode_fill("SaveVideo", {"video": ["6", 0], "filename_prefix": video_prefix}, obj_c)},
    }
    resp_c = _curl_post_json(f"{BASE_URL}/prompt", {"prompt": graph_c, "client_id": "h3-t4-stageC", "prompt_id": pid_c}, timeout_s=120)
    if resp_c.get("node_errors"):
        raise RuntimeError(f"阶段 C 节点报错：{resp_c['node_errors']}")
    run_c = _poll_prompt(pid_c, log_off_c, stage_label="StageC-解码", timeout_s=1800.0)
    _stop_comfy()

    produced: list[Path] = []
    out_root = COMFY_DIR / "output"
    for node_out in (run_c.get("outputs") or {}).values():
        for entry in node_out.get("videos", []) + node_out.get("gifs", []) + node_out.get("images", []):
            if isinstance(entry, dict) and entry.get("filename"):
                produced.append(out_root / entry.get("subfolder", "") / entry["filename"])
    if not produced:
        vdir = out_root / "h3_video"
        if vdir.is_dir():
            produced = sorted(vdir.rglob("*.mp4"), key=lambda p: p.stat().st_mtime)
    out_root_resolved = out_root.resolve()
    produced = [
        p
        for p in produced
        if not p.is_symlink()
        and p.resolve().is_relative_to(out_root_resolved)
        and p.is_file()
        and p.stat().st_size > 0
    ]
    if not produced:
        raise RuntimeError("阶段 C 未产出有效 MP4。")
    mp4_path = produced[-1]

    raw_probe = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4_path)],
            text=True,
        )
    )
    raw_streams = raw_probe.get("streams", [])
    raw_types = {s.get("codec_type") for s in raw_streams}
    if not {"video", "audio"} <= raw_types:
        raise RuntimeError(f"阶段 C 输出 MP4 缺少视频或音频流：{raw_types}")

    if OUTPUT_MP4_PATH.is_symlink():
        raise RuntimeError(f"拒绝覆盖符号链接：{OUTPUT_MP4_PATH}")
    with tempfile.TemporaryDirectory(dir=str(OUTPUT_MP4_PATH.parent), prefix=".h3enc_") as enc_dir:
        encoded_tmp = Path(enc_dir) / "h3_encoded.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(mp4_path),
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                "-movflags",
                "+faststart",
                str(encoded_tmp),
            ],
            check=True,
        )
        probe = json.loads(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(encoded_tmp)],
                text=True,
            )
        )
        streams = probe.get("streams", [])
        types = {s.get("codec_type") for s in streams}
        if not {"video", "audio"} <= types:
            raise RuntimeError(f"CRF 重编码 MP4 缺少视频或音频流：{types}")
        os.replace(encoded_tmp, OUTPUT_MP4_PATH)

    drive_video_ref = ""
    if bool(job.get("cache_video_to_drive", False)):
        if use_rclone:
            _rclone_mkdir("videos")
            _rclone_push(OUTPUT_MP4_PATH, f"videos/{filename_prefix}.mp4", label="SSD->Drive MP4")
            drive_video_ref = f"{RCLONE_REMOTE}/videos/{filename_prefix}.mp4"
        elif use_fuse:
            DRIVE_CACHE_VIDEOS.mkdir(parents=True, exist_ok=True)
            drive_mp4 = DRIVE_CACHE_VIDEOS / f"{filename_prefix}.mp4"
            _copy_sequential(
                OUTPUT_MP4_PATH,
                drive_mp4,
                expected_size=OUTPUT_MP4_PATH.stat().st_size,
                expected_sha256=_sha256_file(OUTPUT_MP4_PATH),
                label="SSD->Drive MP4",
                fsync=True,
            )
            drive_video_ref = str(drive_mp4)
    stage_c_elapsed_s = round(time.monotonic() - stage_c_t0, 2)

    vstream = next(s for s in streams if s.get("codec_type") == "video")
    astream = next(s for s in streams if s.get("codec_type") == "audio")
    result = {
        "status": "ok",
        "mode": mode,
        "pipeline": "t4_3stage_gguf_q4_k_m",
        "use_lora": use_lora,
        "lora_strength": lora_strength,
        "crf": crf,
        "drive_backend": "rclone" if use_rclone else ("fuse" if use_fuse else "none"),
        "gpu_name": gpu_name,
        "vram_gib": vram_gib,
        "cuda_version": torch.version.cuda,
        "width": int(vstream.get("width", width)),
        "height": int(vstream.get("height", height)),
        "scheduled_frames": frames,
        "actual_duration_s": float(probe.get("format", {}).get("duration", frames / 24.0)),
        "video_codec": vstream.get("codec_name"),
        "audio_codec": astream.get("codec_name"),
        "audio_sample_rate": int(astream.get("sample_rate", 0)),
        "audio_channels": int(astream.get("channels", 0)),
        "file_size_bytes": OUTPUT_MP4_PATH.stat().st_size,
        "conditioning_key": cond_key,
        "drive_cache_models": f"{RCLONE_REMOTE}/models" if use_rclone else (str(DRIVE_CACHE_MODELS) if use_fuse else ""),
        "drive_cache_cond": f"{RCLONE_REMOTE}/conditioning/{cond_key}.safetensors" if use_rclone else (str(drive_cond_file) if use_fuse else ""),
        "drive_video_copy": drive_video_ref,
        "timings_s": {
            "setup_and_cache": setup_elapsed_s,
            "stage_a_encode": stage_a_elapsed_s,
            "stage_b_sample": stage_b_elapsed_s,
            "stage_c_decode": stage_c_elapsed_s,
            "total": round(setup_elapsed_s + stage_a_elapsed_s + stage_b_elapsed_s + stage_c_elapsed_s, 2),
        },
        "output_mp4": str(OUTPUT_MP4_PATH),
    }
    RESULT_JSON_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _log(f"[done] T4 MP4 就绪：{OUTPUT_MP4_PATH} ({result['width']}x{result['height']}, {result['actual_duration_s']:.2f}s)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        _stop_comfy()
