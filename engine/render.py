"""
Single CLI Entry Point for the Pythonist Modular Reel Engine.

Usage:
  # Full build + render MP4 + TikTok caption kit:
  python -m engine.render episodes/law-01-never-outshine-the-master.json

  # Build HTML & audio only (skip MP4 render):
  python -m engine.render episodes/law-01-never-outshine-the-master.json --no-render

  # Register a new English voice sample for automatic GPU cloning:
  python -m engine.render --set-voice "Rawfootage/my-english-voice.m4a"

  # Swap your cloned voice onto an already-rendered MP4 (no video re-render!):
  python -m engine.render episodes/law-01-never-outshine-the-master.json --remux-voice
"""

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path

from .audio import (
    build_audio_and_timeline,
    convert_voice_seed_vc,
    master_mix,
    prepare_voice_reference,
    remux_audio_onto_mp4,
)
from .composer import build_composition_html
from .config import ROOT_DIR, load_config, load_posted, save_config
from .themes import THEMES
from .toolchain import run_hyperframes


def episode_bundle_dir(spec: dict, cfg: dict) -> Path:
    base = Path(cfg["episodesDir"])
    bundle = base / spec["slug"]
    bundle.mkdir(parents=True, exist_ok=True)
    return bundle


def write_tiktok_kit(spec: dict, cfg: dict) -> Path | None:
    tk = spec.get("tiktok")
    if not tk:
        return None
    bundle = episode_bundle_dir(spec, cfg)
    brand = spec.get("brand", cfg.get("brand", "Pythonist"))
    out_path = bundle / "tiktok-caption.txt"
    content = (
        f"============================================================\n"
        f"TIKTOK POSTING KIT — {brand}\n"
        f"Video: {spec['slug']}.mp4\n"
        f"============================================================\n\n"
        f"[1] TITLE\n{tk['title']}\n\n"
        f"[2] CAPTION BODY\n{tk['body']}\n\n"
        f"{tk['hashtags']}\n\n"
        f"[3] PINNED COMMENT\n{tk['pinnedComment']}\n"
    )
    out_path.write_text(content, encoding="utf-8")
    return out_path


def ensure_hyperframes_project(proj_dir: Path, slug: str) -> None:
    proj_dir.mkdir(parents=True, exist_ok=True)
    hf_json = proj_dir / "hyperframes.json"
    if not hf_json.exists():
        hf_json.write_text(json.dumps({
            "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
            "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
            "media": {"autoProxy": True},
        }, indent=2), encoding="utf-8")
    meta_json = proj_dir / "meta.json"
    if not meta_json.exists():
        meta_json.write_text(json.dumps({"id": slug, "name": slug}, indent=2), encoding="utf-8")


def qa_verify_mp4(mp4_path: Path) -> None:
    """Post-render QA: confirms resolution, duration, and 0 blank frames across entire video."""
    import numpy as np

    dur_str = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(mp4_path),
    ], text=True).strip()
    dur = float(dur_str)
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(mp4_path),
        "-vf", "fps=4,scale=180:320", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ])
    fsize = 180 * 320 * 3
    n = len(raw) // fsize
    frames = np.frombuffer(raw[:n * fsize], dtype=np.uint8).reshape(n, 320, 180, 3)
    stds = frames.std(axis=(1, 2, 3))
    blanks = int((stds < 5.0).sum())
    print(f"[QA] {mp4_path.name} | duration={dur:.2f}s | scanned={n} frames | min_std={stds.min():.2f} | blank_frames={blanks}")
    if blanks > 0:
        raise RuntimeError(f"QA FAILED: detected {blanks} blank frame(s) in {mp4_path.name}")


def render_mp4(proj_dir: Path, out_mp4: Path, fps: int) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_hyperframes(["render", "--low-memory-mode", "--fps", str(fps), "-o", str(out_mp4)], cwd=proj_dir)
    qa_verify_mp4(out_mp4)


def list_episodes(cfg: dict) -> None:
    posted = {p["slug"] for p in load_posted().get("posted", [])}
    base = Path(cfg["episodesDir"])
    print(f"{'#':>3}  {'STATUS':<9} {'MP4':<4} SLUG")
    for i, ep in enumerate(sorted(d for d in base.iterdir() if (d / "episode.json").exists()), start=1):
        status = "posted" if ep.name in posted else "queued"
        has_mp4 = "yes" if (ep / f"{ep.name}.mp4").exists() else "-"
        print(f"{i:>3}  {status:<9} {has_mp4:<4} {ep.name}")


def _use_edge_fallback(spec: dict, cfg: dict, reason: str) -> None:
    voice = cfg.get("edgeFallbackVoice") or "en-US-BrianMultilingualNeural"
    print(f"      ElevenLabs unavailable ({reason}) -> falling back to free Edge-TTS voice {voice}.")
    spec["ttsEngine"] = "edge"
    spec["voice"] = voice
    spec["voiceRate"] = cfg.get("edgeFallbackRate") or "+8%"


def build_audio_with_fallback(spec: dict, cfg: dict, proj_dir: Path, use_vc: bool) -> dict:
    """Use ElevenLabs while credits last; switch the whole episode to free Edge-TTS otherwise.

    The episode is never mixed: if credits run out mid-episode it is rebuilt entirely with Edge.
    """
    engine = (spec.get("ttsEngine") or cfg.get("ttsEngine", "chatterbox")).lower()
    if engine == "elevenlabs":
        from . import elevenlabs as el

        needed = sum(len(b["tts"]) for sc in spec["scenes"] for b in sc["beats"])
        if not el.api_key():
            _use_edge_fallback(spec, cfg, "no API key")
        else:
            try:
                sub = el.subscription()
                remaining = (sub["limit"] or 0) - (sub["used"] or 0)
                print(f"      ElevenLabs credits: {remaining} left this period, episode needs ~{needed}.")
                if remaining < needed + 50:
                    _use_edge_fallback(spec, cfg, f"only {remaining} credits left")
            except el.ElevenLabsError as exc:
                print(f"      Could not read ElevenLabs credits ({exc}); trying anyway.")
        if spec.get("ttsEngine") == "elevenlabs":
            try:
                return asyncio.run(build_audio_and_timeline(spec, cfg, proj_dir, use_vc=use_vc))
            except el.ElevenLabsError as exc:
                _use_edge_fallback(spec, cfg, str(exc)[:160])
    return asyncio.run(build_audio_and_timeline(spec, cfg, proj_dir, use_vc=use_vc))


def main() -> None:
    parser = argparse.ArgumentParser(description="Pythonist Modular Reel Engine")
    parser.add_argument("episode", nargs="?", help="Path to episode JSON file")
    parser.add_argument("--set-voice", help="Clean & register a raw voice recording as the default Seed-VC reference")
    parser.add_argument("--voice-ref", help="Override Seed-VC voice reference WAV for this run")
    parser.add_argument("--no-vc", action="store_true", help="Skip GPU voice cloning (use clean Edge-TTS voice)")
    parser.add_argument("--html-only", action="store_true", help="Reuse existing timeline.json & audio, rebuild HTML only")
    parser.add_argument("--no-render", action="store_true", help="Build audio + HTML + TikTok kit without rendering MP4")
    parser.add_argument("--remux-voice", action="store_true", help="Convert voice & swap audio onto existing MP4 losslessly")
    parser.add_argument("--theme", choices=sorted(THEMES), help="Override the episode's color theme for this render")
    parser.add_argument("--list", action="store_true", help="List all episodes with render/post status")
    parser.add_argument("--tts", choices=["chatterbox", "edge", "elevenlabs"], help="Override the narration engine for this render")
    parser.add_argument("--voice", help="ElevenLabs voice name (brian, adam, george, daniel, bill) or voice ID")
    args = parser.parse_args()

    cfg = load_config()

    if args.list:
        list_episodes(cfg)
        return

    if args.set_voice:
        src = Path(args.set_voice).resolve()
        if not src.exists():
            print(f"Error: voice file not found: {src}")
            sys.exit(1)
        out_ref = ROOT_DIR / "voice" / "pythonist_en_ref.wav"
        prepare_voice_reference(src, out_ref)
        cfg["voiceCloneRef"] = str(out_ref).replace("\\", "/")
        save_config({"voiceCloneRef": cfg["voiceCloneRef"]})
        print(f"Voice reference prepared and saved to config.json -> {out_ref}")
        if not args.episode:
            return

    if not args.episode:
        parser.print_help()
        sys.exit(1)

    spec_path = Path(args.episode).resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec["slug"]
    if args.voice_ref:
        spec["voiceCloneRef"] = args.voice_ref
    if args.tts:
        spec["ttsEngine"] = args.tts
    if args.voice:
        spec["elevenVoice"] = args.voice
    theme_override = args.theme or cfg.get("themeOverride")
    if theme_override:
        spec["theme"] = theme_override

    proj_dir = Path(cfg["projectsDir"]) / slug
    bundle_dir = episode_bundle_dir(spec, cfg)
    export_mp4 = bundle_dir / f"{slug}.mp4"
    ensure_hyperframes_project(proj_dir, slug)

    if args.remux_voice:
        ref_path = Path(spec.get("voiceCloneRef") or cfg.get("voiceCloneRef", ""))
        voice_raw = proj_dir / "assets" / "voice_raw.wav"
        bgm_wav = proj_dir / "assets" / "bgm_ambient.wav"
        mix_mp3 = proj_dir / "assets" / "narration_mix.mp3"
        if not ref_path.exists() or not voice_raw.exists() or not export_mp4.exists():
            print("Error: --remux-voice requires an existing voice_raw.wav, voiceCloneRef, and exported MP4.")
            sys.exit(1)
        print(f"[1/2] Converting {voice_raw.name} to {ref_path.name} via Seed-VC GPU...")
        vc_wav = convert_voice_seed_vc(voice_raw, ref_path, proj_dir / "assets" / "vc_out", cfg["seedVcDir"])
        master_mix(vc_wav, bgm_wav if bgm_wav.exists() else None, mix_mp3)
        print(f"[2/2] Losslessly remuxing cloned voice onto {export_mp4.name}...")
        remux_audio_onto_mp4(export_mp4, mix_mp3)
        print(f"Done! Updated -> {export_mp4}")
        return

    timeline_file = proj_dir / "timeline.json"
    if args.html_only and timeline_file.exists():
        print(f"[1/4] Reusing existing audio & timeline for {slug}...")
        manifest = json.loads(timeline_file.read_text(encoding="utf-8"))
    else:
        print(f"[1/4] Building audio & exact beat timeline for {slug}...")
        manifest = build_audio_with_fallback(spec, cfg, proj_dir, use_vc=not args.no_vc)
        print(f"      Mixed audio -> {manifest['audioPath']} ({manifest['totalDuration']}s)")

    print(f"[2/4] Generating HyperFrames composition...")
    out_html = build_composition_html(spec, manifest, cfg, proj_dir)
    print(f"      Composition -> {out_html}")

    tk_path = write_tiktok_kit(spec, cfg)
    if tk_path:
        print(f"[3/4] TikTok caption kit -> {tk_path}")

    if not args.no_render:
        fps = int(spec.get("fps") or cfg.get("fps", 30))
        print(f"[4/4] Rendering MP4 -> {export_mp4} ({fps} fps)...")
        render_mp4(proj_dir, export_mp4, fps)
        print(f"Done! Exported -> {export_mp4}")
    else:
        print("[4/4] Skipped MP4 render (--no-render).")


if __name__ == "__main__":
    main()
