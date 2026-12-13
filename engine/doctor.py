"""Environment health check:  python -m engine.doctor

Reports every dependency the engine needs, with a fix hint for anything missing.
Exit code 0 = ready to render, 1 = something required is missing.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from . import toolchain
from .config import ROOT_DIR, load_config


def collect() -> list[dict]:
    """Return a list of checks: {name, ok, required, detail, fix}."""
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str, fix: str = "", required: bool = True) -> None:
        checks.append({"name": name, "ok": bool(ok), "required": required, "detail": detail, "fix": fix})

    v = sys.version_info
    add("Python 3.12+", v >= (3, 12), sys.version.split()[0], "Install Python 3.12 from python.org")

    for mod, pkg, req in (
        ("numpy", "numpy", True),
        ("edge_tts", "edge-tts", True),
        ("faster_whisper", "faster-whisper", True),
        ("chatterbox", "chatterbox-tts", False),
        ("torch", "torch (CUDA)", False),
    ):
        found = importlib.util.find_spec(mod) is not None
        add(f"Python: {pkg}", found, "installed" if found else "missing",
            "Run .\\setup.ps1  (or pip install -r requirements.txt)", required=req)

    ff = toolchain.ffmpeg_version()
    add("FFmpeg + FFprobe", ff is not None, ff or "not on PATH", "winget install Gyan.FFmpeg")

    node_v = toolchain.path_node_version()
    fnm_vs = toolchain.fnm_node_versions()
    add("Node.js", bool(node_v or fnm_vs),
        f"PATH: {node_v or 'none'} | fnm: {', '.join(fnm_vs) or 'none'}",
        "winget install Schniz.fnm ; fnm install 22")

    hf_cmd, hf_desc = toolchain.hyperframes_command()
    hf_ver = toolchain.hyperframes_version() if hf_cmd else None
    add("HyperFrames CLI (Node >= 22)", hf_ver is not None,
        f"{hf_ver} - {hf_desc}" if hf_ver else hf_desc,
        "fnm install 22 ; fnm exec --using=22 npm install -g hyperframes")

    cuda = toolchain.cuda_status()
    add("GPU (CUDA)", cuda.startswith("CUDA ok"), cuda,
        "Optional - Chatterbox falls back to CPU, or set ttsEngine to 'edge'", required=False)

    cfg = load_config()
    ref = cfg.get("voiceCloneRef") or ""
    add("Voice clone reference", (not ref) or Path(ref).exists(), ref or "none (uses default Chatterbox voice)",
        "python -m engine.render --set-voice Rawfootage/your-voice.m4a", required=False)

    from . import elevenlabs as el
    has_key = el.api_key() is not None
    add("ElevenLabs API key", has_key, "found" if has_key else "not set",
        "Add ELEVENLABS_API_KEY=... to .env in the repo root", required=cfg.get("ttsEngine") == "elevenlabs")

    eps = Path(cfg["episodesDir"])
    n = len(list(eps.glob("*/episode.json"))) if eps.exists() else 0
    add("Episodes", n > 0, f"{n} episode specs in {eps}", "Add episodes/<slug>/episode.json")

    seed = Path(cfg["seedVcDir"])
    add("Seed-VC (voice conversion)", seed.exists(), str(seed) if seed.exists() else "not installed",
        "Optional - only needed for --remux-voice / edge+VC mode", required=False)
    return checks


def main() -> None:
    checks = collect()
    if "--json" in sys.argv:
        print(json.dumps(checks, indent=2))
        return
    print(f"\n  Pythonist Reel Engine - environment check ({ROOT_DIR})\n")
    for c in checks:
        mark = "OK  " if c["ok"] else ("FAIL" if c["required"] else "warn")
        print(f"  [{mark}] {c['name']:<32} {c['detail']}")
        if not c["ok"] and c["fix"]:
            print(f"         -> {c['fix']}")
    missing = [c for c in checks if c["required"] and not c["ok"]]
    print()
    if missing:
        print(f"  {len(missing)} required item(s) missing. Run .\\setup.ps1 to install.\n")
        sys.exit(1)
    print("  Ready to render.  Try:  python -m engine.dashboard\n")


if __name__ == "__main__":
    main()
