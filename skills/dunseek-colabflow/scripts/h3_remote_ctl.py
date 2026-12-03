#!/usr/bin/env python3
"""Colab 远端后台控制脚本：支持独立会话拉起、短轮询日志与分块 SHA-256 传输。

本脚本运行于用户本人授权的 Google Colab 实例 /content 目录，通过环境变量传递动作指令，
不主动发起外部网络请求。
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

BEGIN_MARKER = "H3_CTL_JSON_BEGIN"
END_MARKER = "H3_CTL_JSON_END"

ALLOWED_REMOTE_SCRIPTS = frozenset(
    {
        "/content/h3_remote_setup.py",
        "/content/h3_remote_infer.py",
        "/content/h3_remote_t4.py",
    }
)
CONTENT_ROOT = Path("/content").resolve()
CTL_SELF_PATH = "/content/h3_remote_ctl.py"
BG_JOB_SPEC = Path("/content/_h3_bg_job.json")


def _emit(payload: dict[str, Any]) -> None:
    print(BEGIN_MARKER, flush=True)
    print(json.dumps(payload, ensure_ascii=False), flush=True)
    print(END_MARKER, flush=True)


def _safe_content_path(raw: str, *, expect_suffix: str | None = None) -> Path:
    candidate = Path(raw).resolve()
    if not candidate.is_relative_to(CONTENT_ROOT):
        raise ValueError(f"路径越界，仅允许操作 /content/ 目录内文件：{raw}")
    if expect_suffix and candidate.suffix != expect_suffix:
        raise ValueError(f"文件后缀不合法（期望 {expect_suffix}）：{raw}")
    return candidate


def _write_state_atomic(state_path: Path, obj: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path.with_name(state_path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, state_path)


def _pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _spawn_allowlisted_remote(script_raw: str, log_fh: Any) -> subprocess.Popen[bytes]:
    if script_raw == "/content/h3_remote_setup.py":
        return subprocess.Popen(
            ["python3", "-u", "/content/h3_remote_setup.py"],
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
    if script_raw == "/content/h3_remote_infer.py":
        return subprocess.Popen(
            ["python3", "-u", "/content/h3_remote_infer.py"],
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
    if script_raw == "/content/h3_remote_t4.py":
        return subprocess.Popen(
            ["python3", "-u", "/content/h3_remote_t4.py"],
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
    raise ValueError(f"拒绝执行未在白名单内的远端脚本：{script_raw}")


def _run_daemon_worker() -> int:
    if not BG_JOB_SPEC.is_file():
        raise FileNotFoundError(f"缺少后台任务配置：{BG_JOB_SPEC}")
    spec = json.loads(BG_JOB_SPEC.read_text(encoding="utf-8"))
    script_raw = str(spec.get("script", "")).strip()
    if script_raw not in ALLOWED_REMOTE_SCRIPTS:
        raise ValueError(f"拒绝执行未在白名单内的远端脚本：{script_raw}")
    state_path = _safe_content_path(str(spec.get("state", "")))
    log_path = _safe_content_path(str(spec.get("log", "")))
    log_path.parent.mkdir(parents=True, exist_ok=True)

    started = time.time()
    _write_state_atomic(
        state_path,
        {
            "state": "running",
            "pid": os.getpid(),
            "script": script_raw,
            "started_at": started,
        },
    )

    rc = 1
    err = ""
    try:
        with log_path.open("wb") as log_fh:
            proc = _spawn_allowlisted_remote(script_raw, log_fh)
            _write_state_atomic(
                state_path,
                {
                    "state": "running",
                    "pid": os.getpid(),
                    "child_pid": proc.pid,
                    "script": script_raw,
                    "started_at": started,
                },
            )
            rc = proc.wait()
    except BaseException as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"
        rc = 1

    finished = time.time()
    _write_state_atomic(
        state_path,
        {
            "state": "done" if rc == 0 else "failed",
            "pid": os.getpid(),
            "script": script_raw,
            "rc": rc,
            "error": err,
            "started_at": started,
            "finished_at": finished,
            "elapsed_s": round(finished - started, 2),
        },
    )
    return 0 if rc == 0 else 1


def _action_start() -> None:
    script_raw = os.environ["H3_CTL_SCRIPT"].strip()
    if script_raw not in ALLOWED_REMOTE_SCRIPTS:
        raise ValueError(f"拒绝启动未授权的远端脚本：{script_raw}")
    state_path = _safe_content_path(os.environ["H3_CTL_STATE"])
    log_path = _safe_content_path(os.environ["H3_CTL_LOG"])
    if not Path(CTL_SELF_PATH).is_file():
        raise FileNotFoundError(f"缺少远端控制器文件：{CTL_SELF_PATH}")

    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("wb"):
        pass
    _write_state_atomic(BG_JOB_SPEC, {"script": script_raw, "state": str(state_path), "log": str(log_path)})
    _write_state_atomic(state_path, {"state": "starting", "script": script_raw, "started_at": time.time()})

    proc = subprocess.Popen(
        ["python3", "-u", "/content/h3_remote_ctl.py", "--daemon"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    time.sleep(0.4)
    if state_path.is_file():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    else:
        state = {"state": "running", "pid": proc.pid}
    _emit(state)


def _action_poll() -> None:
    state_path = _safe_content_path(os.environ["H3_CTL_STATE"])
    log_path = _safe_content_path(os.environ["H3_CTL_LOG"])
    tail_lines = max(1, min(200, int(os.environ.get("H3_CTL_TAIL", "20"))))

    if not state_path.is_file():
        state: dict[str, Any] = {"state": "missing"}
    else:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state.get("state") in {"running", "starting"}:
            pid = state.get("pid")
            if pid and not _pid_alive(int(pid)):
                state["state"] = "crashed"

    lines: list[str] = []
    if log_path.is_file():
        raw_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = raw_lines[-tail_lines:]
    state["log_tail"] = lines
    _emit(state)


def _action_stat() -> None:
    path = _safe_content_path(os.environ["H3_CTL_PATH"])
    if not path.is_file():
        _emit({"exists": False})
        return
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(4 * 1024 * 1024)
            if not buf:
                break
            h.update(buf)
    _emit({"exists": True, "size": path.stat().st_size, "sha256": h.hexdigest()})


def _action_read_chunk() -> None:
    path = _safe_content_path(os.environ["H3_CTL_PATH"])
    offset = int(os.environ["H3_CTL_OFFSET"])
    length = int(os.environ["H3_CTL_LENGTH"])
    if offset < 0 or length <= 0 or length > 8 * 1024 * 1024:
        raise ValueError(f"分块读取参数越界：offset={offset}, length={length}")
    with path.open("rb") as f:
        f.seek(offset)
        data = f.read(length)
    _emit(
        {
            "offset": offset,
            "nbytes": len(data),
            "b64": base64.b64encode(data).decode("ascii"),
        }
    )


def _action_write_chunk() -> None:
    path = _safe_content_path(os.environ["H3_CTL_PATH"])
    offset = int(os.environ["H3_CTL_OFFSET"])
    if offset < 0:
        raise ValueError(f"分块写入偏移不合法：offset={offset}")
    data = base64.b64decode(os.environ["H3_CTL_B64"])
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "wb" if offset == 0 else "r+b"
    with path.open(mode) as f:
        if offset > 0:
            f.seek(offset)
        f.write(data)
    _emit({"offset": offset, "written": len(data)})


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Colab 远端后台任务控制器：管理独立进程执行、短轮询与分块校验传输。"
    )
    parser.add_argument("--daemon", action="store_true", help="内部后台守护模式：读取 /content/_h3_bg_job.json 拉起白名单推理脚本。")
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.daemon:
        return _run_daemon_worker()

    action = os.environ.get("H3_CTL_ACTION", "").strip()
    handlers = {
        "start": _action_start,
        "poll": _action_poll,
        "stat": _action_stat,
        "read_chunk": _action_read_chunk,
        "write_chunk": _action_write_chunk,
    }
    if action not in handlers:
        raise ValueError(f"不支持的控制指令 H3_CTL_ACTION={action!r}（可选 start/poll/stat/read_chunk/write_chunk）")
    handlers[action]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
