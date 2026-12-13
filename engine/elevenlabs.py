"""ElevenLabs text-to-speech narration (works on the free plan).

API key lookup order: ELEVENLABS_API_KEY environment variable, then a
`.env` file in the repo root containing  ELEVENLABS_API_KEY=...  (gitignored).

Every beat is cached by (text, voice, model, settings) hash, so re-rendering
an episode never spends credits twice.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import ROOT_DIR

API_BASE = "https://api.elevenlabs.io/v1"

# Premade voices (usable via API on the free plan).
PREMADE_VOICES = {
    "brian": "nPczCjzI2devNBz1zQrb",    # deep, resonant American narrator
    "adam": "pNInz6obpgDQGcFmaJgB",     # deep American, dominant
    "george": "JBFqnCBsd6RMkjVDRZzb",   # warm British storyteller
    "daniel": "onwK4e9ZLuTAKqWW03F9",   # authoritative British broadcaster
    "bill": "pqHfZKP75CyOlORrAAq8",     # wise, mature American
}
DEFAULT_VOICE = "brian"
DEFAULT_MODEL = "eleven_multilingual_v2"

# Per-beat delivery -> ElevenLabs voice_settings (lower stability = more expressive).
DELIVERY_SETTINGS: dict[str, dict[str, float]] = {
    "hook":     {"stability": 0.32, "style": 0.55, "speed": 1.00},
    "intimate": {"stability": 0.50, "style": 0.30, "speed": 0.97},
    "warm":     {"stability": 0.45, "style": 0.38, "speed": 1.00},
    "excited":  {"stability": 0.30, "style": 0.60, "speed": 1.05},
    "tense":    {"stability": 0.38, "style": 0.50, "speed": 0.98},
    "whisper":  {"stability": 0.55, "style": 0.25, "speed": 0.94},
    "reveal":   {"stability": 0.35, "style": 0.58, "speed": 0.98},
    "thesis":   {"stability": 0.48, "style": 0.42, "speed": 0.96},
}


class ElevenLabsError(RuntimeError):
    pass


def api_key() -> str | None:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key
    env_file = ROOT_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("ELEVENLABS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'") or None
    return None


def resolve_voice(voice: str | None) -> str:
    v = (voice or DEFAULT_VOICE).strip()
    return PREMADE_VOICES.get(v.lower(), v)


def _request(method: str, path: str, key: str, body: dict | None = None, timeout: int = 120) -> bytes:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, method=method, headers={
        "xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg, application/json",
    })
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                msg = json.loads(detail).get("detail", detail)
                if isinstance(msg, dict):
                    msg = f"{msg.get('status', '')}: {msg.get('message', '')}"
            except json.JSONDecodeError:
                msg = detail
            if exc.code == 429 and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            if exc.code == 401:
                raise ElevenLabsError(f"ElevenLabs rejected the API key or it lacks permission (401): {msg}") from exc
            raise ElevenLabsError(f"ElevenLabs HTTP {exc.code}: {msg}") from exc
        except urllib.error.URLError as exc:
            if attempt < 2:
                time.sleep(2)
                continue
            raise ElevenLabsError(f"Cannot reach ElevenLabs: {exc.reason}") from exc
    raise ElevenLabsError("ElevenLabs request failed after retries")


def subscription(key: str | None = None) -> dict:
    """Return {tier, used, limit} for the account (needs user_read permission)."""
    key = key or api_key()
    if not key:
        raise ElevenLabsError("No ElevenLabs API key")
    info = json.loads(_request("GET", "/user/subscription", key, timeout=30))
    return {"tier": info.get("tier"), "used": info.get("character_count"), "limit": info.get("character_limit")}


def synth_beat(
    text: str,
    out_mp3: Path,
    cache_dir: Path,
    delivery: str = "intimate",
    voice: str | None = None,
    model: str | None = None,
    previous_text: str = "",
    next_text: str = "",
) -> Path:
    """Synthesize one beat to MP3 (cached). Returns the MP3 path."""
    key = api_key()
    if not key:
        raise ElevenLabsError(
            "No ElevenLabs API key. Add ELEVENLABS_API_KEY=... to a .env file in the repo root "
            "(get one free at elevenlabs.io -> Developers -> API Keys)."
        )
    voice_id = resolve_voice(voice)
    model_id = model or DEFAULT_MODEL
    preset = DELIVERY_SETTINGS.get(delivery, DELIVERY_SETTINGS["intimate"])
    settings = {
        "stability": preset["stability"], "similarity_boost": 0.80,
        "style": preset["style"], "use_speaker_boost": True, "speed": preset["speed"],
    }
    spoken = text.replace("—", ", ").replace("“", '"').replace("”", '"').replace("’", "'").strip()
    payload = {"text": spoken, "model_id": model_id, "voice_settings": settings}
    if previous_text:
        payload["previous_text"] = previous_text
    if next_text:
        payload["next_text"] = next_text

    digest = hashlib.sha256(json.dumps([voice_id, payload], sort_keys=True).encode("utf-8")).hexdigest()[:20]
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached = cache_dir / f"{digest}.mp3"
    if not cached.exists() or cached.stat().st_size < 1000:
        audio = _request("POST", f"/text-to-speech/{voice_id}?output_format=mp3_44100_128", key, payload)
        if len(audio) < 1000:
            raise ElevenLabsError(f"ElevenLabs returned no audio: {audio[:200]!r}")
        cached.write_bytes(audio)
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(cached.read_bytes())
    return out_mp3
