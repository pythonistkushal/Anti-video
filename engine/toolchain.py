"""External toolchain discovery: FFmpeg, Node >= 22 (via PATH or fnm), HyperFrames CLI, CUDA.

Used by the renderer to launch HyperFrames reliably and by `engine.doctor`
to report what is installed.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

MIN_NODE_MAJOR = 22
IS_WINDOWS = os.name == "nt"


def _run(cmd: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return res.returncode, (res.stdout + res.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def _node_major(version: str) -> int:
    m = re.search(r"v?(\d+)\.", version)
    return int(m.group(1)) if m else 0


def which(name: str) -> str | None:
    if IS_WINDOWS:
        return shutil.which(f"{name}.cmd") or shutil.which(name)
    return shutil.which(name)


def ffmpeg_version() -> str | None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return None
    code, out = _run(["ffmpeg", "-version"])
    return out.splitlines()[0] if code == 0 and out else None


def path_node_version() -> str | None:
    if not shutil.which("node"):
        return None
    code, out = _run(["node", "--version"])
    return out if code == 0 else None


def fnm_node_versions() -> list[str]:
    """Installed fnm Node versions, highest first (e.g. ['v26.13.1', 'v22.9.0'])."""
    if not shutil.which("fnm"):
        return []
    code, out = _run(["fnm", "list"])
    if code != 0:
        return []
    found = re.findall(r"v\d+\.\d+\.\d+", out)
    return sorted(set(found), key=lambda v: [int(x) for x in v[1:].split(".")], reverse=True)


def hyperframes_command() -> tuple[list[str] | None, str]:
    """Return (command prefix to invoke HyperFrames under Node >= 22, human description)."""
    hf = which("hyperframes")
    node_v = path_node_version()
    if hf and node_v and _node_major(node_v) >= MIN_NODE_MAJOR:
        return [hf], f"hyperframes on PATH (node {node_v})"

    for ver in fnm_node_versions():
        if _node_major(ver) >= MIN_NODE_MAJOR:
            exe = "hyperframes.cmd" if IS_WINDOWS else "hyperframes"
            return ["fnm", "exec", f"--using={ver}", exe], f"hyperframes via fnm node {ver}"

    if not hf:
        return None, "HyperFrames CLI not installed (run setup.ps1)"
    return None, f"Node >= {MIN_NODE_MAJOR} required (found {node_v or 'none'}; run setup.ps1)"


def hyperframes_version() -> str | None:
    cmd, _ = hyperframes_command()
    if not cmd:
        return None
    code, out = _run(cmd + ["--version"], timeout=60)
    return out.splitlines()[-1] if code == 0 and out else None


def run_hyperframes(args: list[str], cwd: Path) -> None:
    cmd, desc = hyperframes_command()
    if not cmd:
        raise RuntimeError(desc)
    subprocess.run(cmd + args, cwd=str(cwd), check=True)


def cuda_status() -> str:
    try:
        import torch  # noqa: WPS433 (optional heavy import)

        if torch.cuda.is_available():
            return f"CUDA ok ({torch.cuda.get_device_name(0)})"
        return "PyTorch installed, CUDA not available (CPU fallback - slow)"
    except Exception:  # noqa: BLE001
        return "PyTorch not installed"
