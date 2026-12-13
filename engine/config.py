"""Central configuration & path resolution for the Pythonist Reel Engine.

All paths resolve relative to the repository root (the folder that contains
`config.json`), so the project works from any drive or clone location.
Absolute paths in config.json are still honoured.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config.json"
POSTED_PATH = ROOT_DIR / "posted.json"

DEFAULTS: dict = {
    "brand": "Pythonist",
    "brandMark": "◆",
    "theme": "pythonist_indigo",
    "themeOverride": "",
    "language": "en",
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "ttsEngine": "chatterbox",
    "voice": "en-US-AndrewNeural",
    "voiceRate": "+0%",
    "voicePitch": "+0Hz",
    "voiceCloneRef": "",
    "elevenVoice": "brian",
    "elevenModel": "eleven_multilingual_v2",
    "edgeFallbackVoice": "en-US-BrianMultilingualNeural",
    "ambientMood": "tension",
    "progressBar": True,
    "music": True,
    "seedVcDir": "tools/seed-vc",
    "episodesDir": "episodes",
    "exportDir": "export",
    "projectsDir": "projects",
}

_PATH_KEYS = ("seedVcDir", "episodesDir", "exportDir", "projectsDir")


def resolve_path(value: str | Path) -> Path:
    """Resolve a config path: relative paths are anchored at the repo root."""
    p = Path(value)
    return p if p.is_absolute() else (ROOT_DIR / p)


def load_config() -> dict:
    """Load config.json merged over defaults; path keys become absolute strings."""
    raw = {}
    if CONFIG_PATH.exists():
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    cfg = {**DEFAULTS, **raw}
    for key in _PATH_KEYS:
        cfg[key] = str(resolve_path(cfg[key])).replace("\\", "/")
    return cfg


def save_config(updates: dict) -> None:
    """Persist only changed keys into config.json, preserving the user's own layout."""
    raw = {}
    if CONFIG_PATH.exists():
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw.update(updates)
    CONFIG_PATH.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def episodes_dir(cfg: dict | None = None) -> Path:
    return Path((cfg or load_config())["episodesDir"])


def projects_dir(cfg: dict | None = None) -> Path:
    return Path((cfg or load_config())["projectsDir"])


def load_posted() -> dict:
    if POSTED_PATH.exists():
        return json.loads(POSTED_PATH.read_text(encoding="utf-8"))
    return {"posted": []}
