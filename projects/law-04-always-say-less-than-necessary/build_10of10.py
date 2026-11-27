"""
Law 4 (Always Say Less Than Necessary) — 10/10 Full HD (1080x1920) Remaster Builder.
Preserves the existing Chatterbox studio voiceover (beat_01.wav..beat_19.wav),
characters, colour palette, gold keyword highlights, Pythonist branding,
Dev-vs-Tara split-screen, and closing quote, while implementing all 8 fixes:
  1. Zero blank cream gaps anywhere (clean cuts, immediate visuals).
  2. Continuous motion on every scene (5% push-in, 3-4s eye blinks, night lamp flicker,
     rocking balance scale, word-by-word active caption highlighting).
  3. Stronger 0-3s opening: zoomed on Dev's face with hero-size hook readable < 0.3s,
     pulling back smoothly to the full night studio.
  4. Tightened ending: 3 rules appear 0.70s apart (<1s), total video strictly < 70s.
  5. Crisp hard cut at ~10s (zero Pythonist watermark ghosting).
  6. 1080x1920 @ 30fps + soft mechanical clock-tick under Dev & Tara silence moments.
  7. End card includes "Follow for Law 5".
  8. Exact word-for-word verification against the authoritative script.
"""

import html
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, "d:/viralreel")
from engine.audio import generate_cinematic_bed_wav, master_mix, probe_duration, run_cmd
from engine.scenes import render_character, _clock
from engine.themes import get_theme

PROJ_DIR = Path("d:/viralreel/projects/law-04-always-say-less-than-necessary")
BEATS_DIR = PROJ_DIR / "assets" / "beats"
ASSETS_DIR = PROJ_DIR / "assets"

AUTHORITATIVE_SCRIPT = (
    "Have you ever walked out of a room wishing you could pull back the last three sentences you just said? "
    "Because the moment you over-explain yourself, people stop hearing your confidence and start hearing your doubt. "
    "Look at what happened to Dev in his biggest salary negotiation. "
    "He named his number, and then the director went completely quiet. "
    "Five seconds of silence felt unbearable, so Dev panicked. "
    "He started justifying, apologizing, even offering to take less — before the director said a single word. "
    "Now compare that to Tara, interviewing for the exact same role an hour later. "
    "She stated her terms in one calm sentence. "
    "She looked him in the eye and let the silence sit. "
    "Every extra word Dev spoke chipped away at his own value. "
    "Tara's silence forced the director to blink first and match her full offer. "
    "That is Law 4 of the 48 Laws of Power. "
    "Always say less than necessary. "
    "Powerful people don't try to fill every quiet gap in the room. "
    "They know that restraint makes every single word carry twice the weight. "
    "Next time the room goes quiet, remember three rules. "
    "One: stop right after your point lands. "
    "Two: let the awkward silence work for you. "
    "Three: never negotiate against yourself. "
    "Words are like gold. The rarer they are, the closer people lean in to listen."
)

# Scene & beat plan mapping every existing beat WAV (1..19) verbatim to the authoritative script.
# Each beat can split into 1 or 2 clean caption chunks so long sentences stay super legible on mobile
# while preserving EVERY SINGLE WORD in exact order.
SCENES_PLAN = [
    {
        "id": "s1_emotional_hook",
        "label": "01 · Night Hook",
        "archetype": "night_zoom_hook",
        "sfx": "sub_drop",
        "beats": [
            {
                "index": 1,
                "pauseAfter": 0.28,
                "heroHook": True,
                "chunks": [
                    ["Have you ever walked out of a room", "wishing you could <hl>pull back</hl>"],
                    ["the last three sentences", "you just said?"],
                ],
            },
            {
                "index": 2,
                "pauseAfter": 0.22,
                "chunks": [
                    ["Because the moment you", "over-explain yourself,"],
                    ["people stop hearing your confidence", "and start hearing your <hl>doubt</hl>."],
                ],
            },
        ],
    },
    {
        "id": "s2_pitch_room",
        "label": "02 · Pitch Room",
        "archetype": "day",
        "room": "day_boardroom",
        "clockHourDeg": 300,
        "clockMinDeg": 0,
        "characters": [
            {"id": "dev_pitch", "style": "casual_sweater", "outfitRole": "primary", "x": 244, "y": 546, "scale": 1.08, "expression": "excited", "pose": "presenting"},
            {"id": "sanjay_exec", "style": "blazer_glasses", "outfitRole": "secondary", "x": 496, "y": 546, "scale": 1.08, "facing": -1, "expression": "neutral", "pose": "folded"},
        ],
        "beats": [
            {
                "index": 3,
                "pauseAfter": 0.22,
                "chunks": [
                    ["Look at what happened to Dev in his", "biggest salary negotiation."],
                ],
            },
            {
                "index": 4,
                "pauseAfter": 0.45,
                "clockTickAfter": True,
                "chunks": [
                    ["He named his number, and then the", "director went <hl>completely quiet</hl>."],
                ],
            },
        ],
    },
    {
        "id": "s3_silence_trap",
        "label": "03 · Silence Trap",
        "archetype": "day",
        "room": "day_closeup_panels",
        "characters": [
            {"id": "dev_nervous", "style": "casual_sweater", "outfitRole": "primary", "x": 236, "y": 530, "scale": 1.66, "expression": "worried", "pose": "presenting"},
            {"id": "sanjay_still", "style": "blazer_glasses", "outfitRole": "secondary", "x": 556, "y": 544, "scale": 1.56, "facing": -1, "expression": "neutral", "pose": "folded"},
        ],
        "beats": [
            {
                "index": 5,
                "pauseAfter": 0.38,
                "musicDrop": True,
                "clockTick": True,
                "chunks": [
                    ["Five seconds of silence felt", "<hl>unbearable</hl>,"],
                ],
            },
            {
                "index": 6,
                "pauseAfter": 0.24,
                "sfx": "sub_drop",
                "chunks": [
                    ["so Dev panicked. He started", "justifying, apologizing,"],
                    ["even offering to take <hl>less</hl> — before", "the director said a single word."],
                ],
            },
        ],
    },
    {
        "id": "s4_tara_contrast",
        "label": "04 · Tara Calm",
        "archetype": "day",
        "room": "day_closeup_chart",
        "characters": [
            {"id": "tara_calm", "style": "blazer_bun", "outfitRole": "tertiary", "x": 360, "y": 484, "scale": 1.88, "expression": "neutral", "pose": "folded"},
        ],
        "beats": [
            {
                "index": 7,
                "pauseAfter": 0.22,
                "chunks": [
                    ["Now compare that to Tara, interviewing", "for the exact same role an hour later."],
                ],
            },
            {
                "index": 8,
                "pauseAfter": 0.50,
                "clockTick": True,
                "chunks": [
                    ["She stated her terms in", "one calm sentence."],
                    ["She looked him in the eye", "and let the <hl>silence</hl> sit."],
                ],
            },
        ],
    },
    {
        "id": "s5_split_overtalk",
        "label": "05 · Split (Dev)",
        "archetype": "split",
        "labelTop": "Dev · Filled the Silence",
        "labelBottom": "Tara · Held the Silence",
        "activePanel": "top",
        "visualTop": {
            "wall": "#D9CFC1",
            "panelColor": "#1B2432",
            "moody": True,
            "characters": [
                {"id": "sp_dev", "style": "casual_sweater", "outfitRole": "primary", "x": 328, "y": 146, "scale": 1.22, "expression": "worried", "pose": "presenting"},
            ],
        },
        "visualBottom": {
            "characters": [
                {"id": "sp_tara", "style": "blazer_bun", "outfitRole": "tertiary", "x": 328, "y": 146, "scale": 1.22, "expression": "neutral", "pose": "folded"},
            ],
        },
        "beats": [
            {
                "index": 9,
                "pauseAfter": 0.20,
                "chunks": [
                    ["Every extra word Dev spoke chipped", "away at his own <hl>value</hl>."],
                ],
            },
        ],
    },
    {
        "id": "s6_split_silence",
        "label": "06 · Split (Tara)",
        "archetype": "split",
        "labelTop": "Dev · Filled the Silence",
        "labelBottom": "Tara · Held the Silence",
        "activePanel": "bottom",
        "visualTop": {
            "wall": "#D9CFC1",
            "panelColor": "#1B2432",
            "moody": True,
            "characters": [
                {"id": "sp_dev2", "style": "casual_sweater", "outfitRole": "primary", "x": 328, "y": 146, "scale": 1.22, "expression": "worried", "pose": "presenting"},
            ],
        },
        "visualBottom": {
            "characters": [
                {"id": "sp_tara2", "style": "blazer_bun", "outfitRole": "tertiary", "x": 328, "y": 146, "scale": 1.22, "expression": "happy", "pose": "folded"},
            ],
        },
        "beats": [
            {
                "index": 10,
                "pauseAfter": 0.24,
                "chunks": [
                    ["Tara's silence forced the director to", "blink first and match her <hl>full offer</hl>."],
                ],
            },
        ],
    },
    {
        "id": "s7_chapter",
        "label": "07 · Law 4 Card",
        "archetype": "chapter",
        "sfx": "tension_swell",
        "eyebrow": "LAW 04",
        "title": "ALWAYS SAY LESS THAN NECESSARY",
        "source": "The 48 Laws of Power",
        "author": "ROBERT GREENE",
        "beats": [
            {
                "index": 11,
                "pauseAfter": 0.20,
                "sfx": "chime",
                "chunks": [
                    ["That is Law 4 of the", "48 Laws of Power."],
                ],
            },
            {
                "index": 12,
                "pauseAfter": 0.26,
                "musicDrop": True,
                "chunks": [
                    ["Always say <hl>less</hl>", "than necessary."],
                ],
            },
        ],
    },
    {
        "id": "s8_diagram",
        "label": "08 · Principles",
        "archetype": "diagram",
        "topMeta": "LAW 04 · ROBERT GREENE · THE 48 LAWS OF POWER",
        "callouts": [
            "The more you say, the more ordinary—and vulnerable—you appear",
            "Measured silence creates gravity and forces others to reveal more",
        ],
        "beats": [
            {
                "index": 13,
                "pauseAfter": 0.20,
                "chunks": [
                    ["Powerful people don't try to fill", "every quiet gap in the room."],
                ],
            },
            {
                "index": 14,
                "pauseAfter": 0.24,
                "chunks": [
                    ["They know that restraint makes every", "single word carry <hl>twice the weight</hl>."],
                ],
            },
        ],
    },
    {
        "id": "s9_takeaway",
        "label": "09 · Rules & Quote",
        "archetype": "takeaway",
        "beats": [
            {
                "index": 15,
                "pauseAfter": 0.16,
                "role": "intro",
                "text": "Next time the room goes quiet, remember three rules.",
            },
            {
                "index": 16,
                "pauseAfter": 0.14,
                "role": "rule1",
                "sfx": "chime",
                "text": "One: stop right after your point lands.",
            },
            {
                "index": 17,
                "pauseAfter": 0.14,
                "role": "rule2",
                "sfx": "chime",
                "text": "Two: let the awkward silence work for you.",
            },
            {
                "index": 18,
                "pauseAfter": 0.24,
                "role": "rule3",
                "sfx": "chime",
                "text": "Three: never negotiate against yourself.",
            },
            {
                "index": 19,
                "pauseAfter": 0.90,
                "role": "thesis",
                "musicDrop": True,
                "text": "Words are like gold. The rarer they are, the closer people lean in to listen.",
            },
        ],
    },
]


def verify_exact_script() -> None:
    """Guarantees every single on-screen word matches AUTHORITATIVE_SCRIPT verbatim."""
    pieces = []
    for sc in SCENES_PLAN:
        for b in sc["beats"]:
            if "chunks" in b:
                for ch in b["chunks"]:
                    for line in ch:
                        pieces.append(re.sub(r"</?hl>", "", line))
            elif "text" in b:
                pieces.append(re.sub(r"</?hl>", "", b["text"]))
    assembled = re.sub(r"\s+", " ", " ".join(pieces)).strip()
    expected = re.sub(r"\s+", " ", AUTHORITATIVE_SCRIPT).strip()
    if assembled != expected:
        raise AssertionError(f"SCRIPT MISMATCH!\nEXPECTED:\n{expected}\n\nASSEMBLED:\n{assembled}")
    print("[OK] Authoritative script verified 100% word-for-word!")


def extract_word_timings_for_beats(beat_wavs: dict[int, Path]) -> dict[int, list[tuple[float, float, str]]]:
    """Uses faster-whisper on GPU to extract real spoken word timestamps for each beat WAV."""
    from faster_whisper import WhisperModel
    import librosa
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute = "float16" if device == "cuda" else "int8"
    print(f"[1/4] Extracting exact spoken word timestamps with faster-whisper ({device})...")
    model = WhisperModel("base.en", device=device, compute_type=compute)
    result: dict[int, list[tuple[float, float, str]]] = {}
    for idx, wav_path in sorted(beat_wavs.items()):
        audio_16k, _ = librosa.load(str(wav_path), sr=16000, mono=True)
        segs, _ = model.transcribe(audio_16k.astype(np.float32), word_timestamps=True, language="en")
        words = []
        for s in segs:
            for w in (s.words or []):
                words.append((float(w.start), float(w.end), w.word.strip()))
        result[idx] = words
    del model
    if device == "cuda":
        torch.cuda.empty_cache()
    return result


def align_script_words(script_words: list[str], whisper_words: list[tuple[float, float, str]], speech_dur: float) -> list[tuple[float, float]]:
    """
    Maps exact authoritative script words onto Whisper spoken timestamps (monotonic linear
    interpolation fallback when Whisper merges contractions or hyphens like 'over-explain').
    """
    n = len(script_words)
    if n == 0:
        return []
    if not whisper_words:
        step = speech_dur / n
        return [(round(i * step, 3), round((i + 1) * step, 3)) for i in range(n)]

    # Build character-weighted timeline anchored by Whisper start/end
    w_start = max(0.0, whisper_words[0][0])
    w_end = min(speech_dur, max(whisper_words[-1][1], w_start + 0.25))
    # If word counts match closely, map proportionally across Whisper word centers
    m = len(whisper_words)
    out = []
    for i in range(n):
        pos = (i / max(1, n - 1)) * (m - 1) if n > 1 else 0.0
        lo = int(math.floor(pos))
        hi = min(m - 1, lo + 1)
        frac = pos - lo
        t0 = whisper_words[lo][0] * (1.0 - frac) + whisper_words[hi][0] * frac
        t1 = whisper_words[lo][1] * (1.0 - frac) + whisper_words[hi][1] * frac
        if i == 0:
            t0 = min(t0, w_start)
        out.append([max(0.0, round(t0, 3)), min(speech_dur, round(max(t1, t0 + 0.08), 3))])

    # Ensure strictly monotonic non-decreasing starts
    for i in range(1, n):
        if out[i][0] < out[i - 1][0] + 0.04:
            out[i][0] = round(min(speech_dur - 0.05, out[i - 1][0] + 0.06), 3)
        out[i][1] = round(max(out[i][1], out[i][0] + 0.08), 3)
    return [(a, b) for a, b in out]


def add_clock_ticks_to_wav(wav_path: Path, tick_windows: list[tuple[float, float]]) -> None:
    """Overlays soft, realistic mechanical clock-tick ('tick... tock...') sounds during silence moments."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
    stereo = raw.reshape(-1, nch)
    n_total = len(stereo)

    for w_start, w_end in tick_windows:
        t_cur = w_start
        is_tick = True
        while t_cur < w_end:
            idx = int(t_cur * sr)
            dur = 0.042
            n = min(int(dur * sr), n_total - idx)
            if idx >= 0 and n > 10:
                t = np.arange(n, dtype=np.float32) / sr
                # Crisp wooden/mechanical escapement impulse (tick slightly brighter than tock)
                f1 = 2350.0 if is_tick else 1820.0
                f2 = 4100.0 if is_tick else 3150.0
                env = np.exp(-145.0 * t)
                click = (0.095 * np.sin(2.0 * np.pi * f1 * t) + 0.045 * np.sin(2.0 * np.pi * f2 * t)) * env
                stereo[idx:idx + n, 0] += click
                if nch > 1:
                    stereo[idx:idx + n, 1] += click
            t_cur += 0.50  # 120 BPM half-second subtle tick-tock pulse
            is_tick = not is_tick

    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(nch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_tight_audio(whisper_map: dict[int, list[tuple[float, float, str]]]) -> tuple[dict, list[dict]]:
    """Re-assembles the 19 existing beat WAVs into a tight <70s mix with clock ticks & SFX."""
    print("[2/4] Assembling tightened <70s audio mix with soft clock ticks under silence moments...")
    lead_in = 0.15
    current_t = lead_in
    concat_inputs: list[tuple[str, float]] = [("silence", lead_in)]
    sfx_events: list[tuple[float, str]] = []
    music_drops: list[tuple[float, float]] = []
    clock_windows: list[tuple[float, float]] = []
    timeline_scenes = []

    for sc in SCENES_PLAN:
        sc_start = current_t
        if sc.get("sfx"):
            t_sfx = max(0.0, sc_start - 0.15 if sc["sfx"] == "tension_swell" else sc_start)
            sfx_events.append((t_sfx, sc["sfx"]))

        sc_beats = []
        for b in sc["beats"]:
            idx = b["index"]
            wav_path = BEATS_DIR / f"beat_{idx:02d}.wav"
            dur = probe_duration(wav_path)
            pause = float(b["pauseAfter"])

            if b.get("sfx"):
                sfx_events.append((current_t, b["sfx"]))
            if b.get("musicDrop"):
                music_drops.append((current_t, current_t + dur + pause))
            if b.get("clockTickAfter"):
                # Starts right as "went completely quiet" finishes into the pause
                clock_windows.append((max(0.0, current_t + dur - 0.65), current_t + dur + pause + 0.1))
            if b.get("clockTick"):
                clock_windows.append((current_t + 0.15, current_t + dur + pause))

            sc_beats.append({
                **b,
                "start": round(current_t, 3),
                "speechEnd": round(current_t + dur, 3),
                "speechDuration": round(dur, 3),
                "duration": round(dur + pause, 3),
                "wav": str(wav_path),
                "whisperWords": whisper_map.get(idx, []),
            })
            concat_inputs.append(("file", str(wav_path)))
            if pause > 0:
                concat_inputs.append(("silence", pause))
            current_t += dur + pause

        timeline_scenes.append({
            **sc,
            "start": round(sc_start, 3),
            "duration": round(current_t - sc_start, 3),
            "beats": sc_beats,
        })

    # Scene 1 starts at 0.000
    timeline_scenes[0]["duration"] = round(timeline_scenes[0]["duration"] + timeline_scenes[0]["start"], 3)
    timeline_scenes[0]["start"] = 0.0

    # Ensure zero micro-gaps between consecutive scenes
    for i in range(len(timeline_scenes) - 1):
        timeline_scenes[i]["duration"] = round(timeline_scenes[i + 1]["start"] - timeline_scenes[i]["start"], 3)

    total_dur = round(current_t, 2)
    print(f"      Planned total duration: {total_dur}s (target < 70s)")
    if total_dur >= 70.0:
        raise RuntimeError(f"Duration {total_dur}s is >= 70s! Tighten pauses further.")

    # Concatenate voice WAVs
    voice_wav = ASSETS_DIR / "voice_raw_10of10.wav"
    ff_inputs: list[str] = []
    filter_parts: list[str] = []
    stream_refs: list[str] = []
    in_i = 0
    for idx, (kind, val) in enumerate(concat_inputs):
        if kind == "file":
            ff_inputs.extend(["-i", str(val)])
            stream_refs.append(f"[{in_i}:a]")
            in_i += 1
        else:
            filter_parts.append(f"aevalsrc=0:d={float(val):.4f}:s=44100:c=stereo[sil{idx}]")
            stream_refs.append(f"[sil{idx}]")
    filter_parts.append("".join(stream_refs) + f"concat=n={len(stream_refs)}:v=0:a=1[vout]")
    run_cmd([
        "ffmpeg", "-y", *ff_inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]", "-ar", "44100", "-ac", "2", str(voice_wav),
    ])

    # Generate ambient tension bed + SFX + soft clock ticks under silence moments
    bgm_wav = ASSETS_DIR / "bgm_10of10.wav"
    generate_cinematic_bed_wav(
        bgm_wav,
        total_dur + 0.4,
        mood="tension",
        music_drops=music_drops,
        sfx_events=sfx_events,
    )
    add_clock_ticks_to_wav(bgm_wav, clock_windows)

    mix_mp3 = ASSETS_DIR / "narration_mix_10of10.mp3"
    actual_dur = master_mix(voice_wav, bgm_wav, mix_mp3)
    timeline_scenes[-1]["duration"] = round(max(timeline_scenes[-1]["duration"], actual_dur - timeline_scenes[-1]["start"]), 3)
    total_dur = round(max(total_dur, actual_dur), 2)
    print(f"      Mastered audio -> {mix_mp3.name} ({total_dur}s) | clock-tick windows: {[(round(a,1), round(b,1)) for a,b in clock_windows]}")

    manifest = {
        "slug": "law-04-always-say-less-than-necessary",
        "totalDuration": total_dur,
        "audioPath": "assets/narration_mix_10of10.mp3",
        "scenes": timeline_scenes,
    }
    (PROJ_DIR / "timeline_10of10.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest, timeline_scenes


def render_night_scene_with_flicker(theme: dict) -> str:
    """Night studio scene with dedicated IDs on lamp glow cone & bulb for continuous flicker animation."""
    dev = render_character(
        {"id": "dev_night", "style": "casual_sweater", "outfitRole": "primary", "x": 334, "y": 574, "scale": 1.18, "expression": "worried", "pose": "typing"},
        theme, 0,
    )
    return f"""
    <svg viewBox="0 0 720 1280" width="1080" height="1920" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="amberLampGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#F7DC9F" stop-opacity="0.76"/>
          <stop offset="55%" stop-color="{theme['accent']}" stop-opacity="0.20"/>
          <stop offset="100%" stop-color="{theme['accent']}" stop-opacity="0"/>
        </linearGradient>
        <linearGradient id="laptopGlow" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="{theme['accent_glow']}" stop-opacity="0.44"/>
          <stop offset="100%" stop-color="{theme['accent_glow']}" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <rect width="720" height="1280" fill="{theme['night_wall']}"/>
      <rect x="0" y="724" width="720" height="556" fill="{theme['night_panel']}"/>
      <rect x="0" y="718" width="720" height="6" fill="{theme['accent']}" opacity="0.85"/>
      <g transform="translate(468, 96)">
        <path d="M0,96 A96,96 0 0,1 192,96 L192,262 L0,262 Z" fill="{theme['dark_bg_deep']}" stroke="#445266" stroke-width="9"/>
        <circle cx="132" cy="76" r="18" fill="#F2D89F"/>
        <circle cx="141" cy="70" r="16" fill="{theme['dark_bg_deep']}"/>
        <circle cx="48" cy="64" r="2.2" fill="{theme['ivory']}" opacity="0.85"/>
        <circle cx="78" cy="126" r="1.8" fill="{theme['ivory']}" opacity="0.7"/>
        <circle cx="152" cy="158" r="2.0" fill="{theme['ivory']}" opacity="0.8"/>
        <line x1="96" y1="0" x2="96" y2="262" stroke="#445266" stroke-width="6"/>
        <line x1="0" y1="146" x2="192" y2="146" stroke="#445266" stroke-width="6"/>
        <rect x="-10" y="260" width="212" height="12" rx="3" fill="#232D3D"/>
      </g>
      {_clock(248, 198, 52, 330, 180, theme)}
      <g transform="translate(46, 304)">
        <rect x="0" y="54" width="176" height="9" rx="2" fill="{theme['wood']}"/>
        <rect x="14" y="10" width="22" height="44" rx="2" fill="{theme['primary_outfit']}"/>
        <rect x="40" y="16" width="20" height="38" rx="2" fill="{theme['accent']}"/>
        <rect x="64" y="6" width="24" height="48" rx="2" fill="{theme['tertiary_outfit']}"/>
        <rect x="92" y="18" width="20" height="36" rx="2" fill="{theme['ivory']}"/>
        <rect x="128" y="28" width="32" height="26" rx="4" fill="{theme['tertiary_outfit']}"/>
        <ellipse cx="144" cy="18" rx="16" ry="12" fill="{theme['primary_outfit']}"/>
      </g>
      <!-- Flickering Pendant Lamp -->
      <g>
        <polygon id="lamp_cone" points="306,400 366,400 566,844 106,844" fill="url(#amberLampGrad)" opacity="0.58"/>
        <line x1="336" y1="0" x2="336" y2="374" stroke="{theme['dark_bg_deep']}" stroke-width="2.8"/>
        <path d="M300,398 C300,372 372,372 372,398 Z" fill="{theme['dark_bg']}"/>
        <rect x="298" y="396" width="76" height="4" rx="2" fill="{theme['accent']}"/>
        <ellipse id="lamp_bulb" cx="336" cy="401" rx="20" ry="5" fill="#F8E2B4" opacity="0.92"/>
      </g>
      {dev}
      <rect x="48" y="772" width="624" height="22" rx="4" fill="{theme['wood']}"/>
      <rect x="64" y="794" width="592" height="252" fill="{theme['dark_bg']}"/>
      <rect x="100" y="830" width="232" height="72" rx="6" fill="{theme['day_panel']}"/>
      <rect x="192" y="862" width="48" height="7" rx="3.5" fill="{theme['accent']}"/>
      <rect x="388" y="830" width="232" height="72" rx="6" fill="{theme['day_panel']}"/>
      <rect x="480" y="862" width="48" height="7" rx="3.5" fill="{theme['accent']}"/>
      <polygon points="434,704 320,664 320,772 434,772" fill="url(#laptopGlow)"/>
      <polygon points="434,702 540,702 522,772 418,772" fill="{theme['dark_bg_deep']}"/>
      <rect x="386" y="766" width="144" height="7" rx="3" fill="#445266"/>
      <rect x="144" y="732" width="32" height="40" rx="4" fill="{theme['ivory']}"/>
      <path d="M176,740 Q190,740 190,752 Q190,764 176,764" stroke="{theme['ivory']}" stroke-width="5" fill="none"/>
      <rect x="556" y="744" width="84" height="9" rx="2" fill="{theme['ivory']}"/>
      <rect x="560" y="753" width="80" height="9" rx="2" fill="{theme['accent']}"/>
      <rect x="552" y="762" width="88" height="10" rx="2" fill="{theme['primary_outfit']}"/>
      <rect x="0" y="1046" width="720" height="234" fill="{theme['dark_bg_deep']}"/>
    </svg>
    """


def render_animated_balance_scale(theme: dict, svg_id: str) -> str:
    """Balance scale SVG with dedicated rocking beam group for continuous motion."""
    acc, glow, cream = theme["accent"], theme["accent_glow"], theme["cream"]
    return f"""
    <svg class="py-diagram-svg" id="{svg_id}" viewBox="0 0 560 320" width="780" height="446" fill="none">
      <line x1="280" y1="54" x2="280" y2="274" stroke="{cream}" stroke-width="3.2"/>
      <line x1="210" y1="274" x2="350" y2="274" stroke="{acc}" stroke-width="3.8" stroke-linecap="round"/>
      <g id="{svg_id}_beam" transform-origin="280 106">
        <line x1="110" y1="116" x2="450" y2="96" stroke="{acc}" stroke-width="3.2" stroke-linecap="round"/>
        <path d="M110,116 L80,192 L140,192 Z" stroke="{cream}" stroke-width="2.4" fill="rgba(244,239,230,0.08)"/>
        <path d="M450,96 L420,172 L480,172 Z" stroke="{glow}" stroke-width="2.6" fill="rgba(212,148,58,0.18)"/>
      </g>
      <circle cx="280" cy="106" r="10.5" fill="{glow}"/>
    </svg>
    """


def tokenize_line_with_hl(line: str) -> list[tuple[str, bool]]:
    """Splits a caption line into (word, is_gold_highlight) tokens preserving exact punctuation."""
    tokens = []
    for part in re.split(r"(<hl>.*?</hl>)", line):
        if not part:
            continue
        is_hl = part.startswith("<hl>") and part.endswith("</hl>")
        text = part[4:-5] if is_hl else part
        for w in text.split():
            tokens.append((w, is_hl))
    return tokens


def add_blink_animations(gsap_calls: list[str], sid: str, s_start: float, s_dur: float) -> None:
    """Schedules natural eye blinks every 3.2 seconds throughout any character scene."""
    t = s_start + 1.4
    while t < s_start + s_dur - 0.35:
        gsap_calls.append(
            f'tl.to("#{sid} .anim-eyes", {{ scaleY: 0.08, transformOrigin: "center center", duration: 0.08, yoyo: true, repeat: 1, ease: "power1.inOut" }}, {round(t, 3)});'
        )
        t += 3.3


def build_1080p_html(manifest: dict) -> Path:
    """Generates full 1080x1920 HyperFrames HTML/GSAP with all 8 fixes."""
    from engine.scenes import render_room_scene

    print("[3/4] Generating 1080x1920 HyperFrames composition with word-by-word highlighting & continuous motion...")
    theme = get_theme("pythonist_indigo")
    w, h = 1080, 1920
    total_dur = manifest["totalDuration"]

    scene_blocks = []
    caption_blocks = []
    gsap_calls = []

    for sc in manifest["scenes"]:
        sid = sc["id"]
        s_start = sc["start"]
        s_dur = sc["duration"]
        arch = sc["archetype"]

        # Clean per-scene watermark with ZERO crossfade overlap (fixes ~10s ghosting!)
        wm_cls = "py-wm--dark" if arch == "night_zoom_hook" else ("py-wm--indigo" if arch in ("chapter", "diagram") else "py-wm--light")
        wm_html = f'<div class="py-wm {wm_cls}" data-layout-ignore="true"><span class="py-wm-dot">◆</span> Pythonist</div>'

        if arch == "night_zoom_hook":
            art_svg = render_night_scene_with_flicker(theme)
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-night" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-cam" id="{sid}_cam" data-layout-allow-overflow="true">{art_svg}</div>
              <div class="py-night-vignette"></div>
              {wm_html}
            </section>
            """)
            # Fix #3: Open zoomed in tight on Dev's face (0..3s), pull back smoothly to full night scene,
            # then continue gentle 5% push-in so there is ZERO static moment!
            gsap_calls.append(
                f'tl.set("#{sid}_cam", {{ transformOrigin: "46% 43%", scale: 2.05, y: 40 }}, 0);'
            )
            gsap_calls.append(
                f'tl.to("#{sid}_cam", {{ scale: 1.02, y: 0, duration: 3.1, ease: "power2.inOut" }}, 0.35);'
            )
            if s_dur > 3.5:
                gsap_calls.append(
                    f'tl.to("#{sid}_cam", {{ scale: 1.07, y: -14, duration: {round(s_dur - 3.45, 3)}, ease: "none" }}, 3.45);'
                )
            # Lamp glow subtle organic flicker throughout night scene
            t_fl = 0.2
            flicker_vals = [0.46, 0.62, 0.50, 0.65, 0.44, 0.60, 0.52, 0.64]
            fi = 0
            while t_fl < s_dur - 0.3:
                v = flicker_vals[fi % len(flicker_vals)]
                gsap_calls.append(
                    f'tl.to("#lamp_cone", {{ opacity: {v}, duration: 0.55, ease: "sine.inOut" }}, {round(t_fl, 2)});'
                )
                gsap_calls.append(
                    f'tl.to("#lamp_bulb", {{ opacity: {min(1.0, round(v + 0.34, 2))}, duration: 0.55, ease: "sine.inOut" }}, {round(t_fl, 2)});'
                )
                t_fl += 0.95
                fi += 1
            add_blink_animations(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(
                f'tl.to("#{sid} .anim-head", {{ rotation: 2.0, transformOrigin: "center bottom", duration: 2.0, yoyo: true, repeat: {max(1, int(s_dur / 2.0))}, ease: "sine.inOut" }}, {s_start});'
            )

        elif arch == "day":
            art_svg = render_room_scene(
                {
                    "room": sc["room"],
                    "clockHourDeg": sc.get("clockHourDeg", 300),
                    "clockMinDeg": sc.get("clockMinDeg", 0),
                    "characters": sc.get("characters", []),
                },
                theme, 720, 1280,
            )
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-day" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-day-frame">
                <div class="py-cam" id="{sid}_cam" data-layout-allow-overflow="true">{art_svg}</div>
              </div>
              {wm_html}
            </section>
            """)
            # Slow continuous 5% push-in over every daylight scene
            gsap_calls.append(
                f'tl.fromTo("#{sid}_cam", {{ scale: 1.0 }}, {{ scale: 1.055, duration: {s_dur}, ease: "none" }}, {s_start});'
            )
            add_blink_animations(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(
                f'tl.to("#{sid} .anim-head", {{ rotation: 1.8, transformOrigin: "center bottom", duration: 2.1, yoyo: true, repeat: {max(1, int(s_dur / 2.1))}, ease: "sine.inOut" }}, {s_start});'
            )

        elif arch == "split":
            top_svg = render_room_scene({"room": "split_panel", **sc["visualTop"]}, theme, 656, 380)
            bot_svg = render_room_scene({"room": "split_panel", **sc["visualBottom"]}, theme, 656, 380)
            active = sc["activePanel"]
            top_cls = "py-split-panel--active" if active == "top" else "py-split-panel--dim"
            bot_cls = "py-split-panel--active" if active == "bottom" else "py-split-panel--dim"
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-split" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              {wm_html}
              <div class="py-split-panel {top_cls}" id="{sid}_top">
                <div class="py-panel-chip">{html.escape(sc["labelTop"])}</div>
                <div class="py-cam" id="{sid}_top_cam" data-layout-allow-overflow="true">{top_svg}</div>
              </div>
              <div class="py-split-panel {bot_cls}" id="{sid}_bot">
                <div class="py-panel-chip">{html.escape(sc["labelBottom"])}</div>
                <div class="py-cam" id="{sid}_bot_cam" data-layout-allow-overflow="true">{bot_svg}</div>
              </div>
            </section>
            """)
            # Continuous 5% push-in on active panel + blinks + head motion
            active_cam = f"#{sid}_top_cam" if active == "top" else f"#{sid}_bot_cam"
            gsap_calls.append(
                f'tl.fromTo("{active_cam}", {{ scale: 1.0 }}, {{ scale: 1.055, duration: {s_dur}, ease: "none" }}, {s_start});'
            )
            add_blink_animations(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(
                f'tl.to("#{sid} .anim-head", {{ rotation: 1.8, transformOrigin: "center bottom", duration: 1.8, yoyo: true, repeat: {max(1, int(s_dur / 1.8))}, ease: "sine.inOut" }}, {s_start});'
            )

        elif arch == "chapter":
            # Fix #1: NO fade from opacity 0 over cream root -> crisp instant cut into Deep Indigo!
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-dark" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-arch-frame"></div>
              {wm_html}
              <div class="py-chapter-card" id="{sid}_card">
                <div class="py-diamond-rule"><span>◆</span></div>
                <div class="py-eyebrow">{html.escape(sc["eyebrow"])}</div>
                <h1 class="py-chapter-title">{html.escape(sc["title"])}</h1>
                <div class="py-diamond-rule"><span>◆</span></div>
                <div class="py-chapter-source">{html.escape(sc["source"])}</div>
                <div class="py-chapter-author">{html.escape(sc["author"])}</div>
              </div>
            </section>
            """)
            # Continuous 5% push-in from frame 0 of chapter card (zero static freeze!)
            gsap_calls.append(
                f'tl.fromTo("#{sid}_card", {{ scale: 0.98 }}, {{ scale: 1.05, duration: {s_dur}, ease: "none" }}, {s_start});'
            )

        elif arch == "diagram":
            diag_svg = render_animated_balance_scale(theme, f"{sid}_svg")
            callout_html = []
            for ci, text in enumerate(sc["callouts"], start=1):
                callout_html.append(
                    f'<div class="py-callout-card" id="{sid}_c{ci}">'
                    f'<span class="py-callout-mark">{ci:02d}</span>'
                    f'<span>{html.escape(text)}</span>'
                    f'</div>'
                )
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-dark" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-arch-frame"></div>
              {wm_html}
              <div class="py-top-meta" data-layout-ignore="true">{html.escape(sc["topMeta"])}</div>
              <div class="py-diagram-wrap" id="{sid}_wrap">
                {diag_svg}
                <div class="py-callout-stack">{"".join(callout_html)}</div>
              </div>
            </section>
            """)
            # Continuous 5% push-in + gentle balance-scale beam tilt motion
            gsap_calls.append(
                f'tl.fromTo("#{sid}_wrap", {{ scale: 1.0 }}, {{ scale: 1.05, duration: {s_dur}, ease: "none" }}, {s_start});'
            )
            gsap_calls.append(
                f'tl.fromTo("#{sid}_svg_beam", {{ rotation: -3.2 }}, {{ rotation: 3.2, duration: 2.2, yoyo: true, repeat: {max(1, int(s_dur / 2.2))}, ease: "sine.inOut" }}, {s_start});'
            )
            gsap_calls.append(
                f'tl.fromTo("#{sid}_c1", {{ opacity: 0.25, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power2.out" }}, {s_start});'
            )
            gsap_calls.append(
                f'tl.fromTo("#{sid}_c2", {{ opacity: 0.25, x: 24 }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power2.out" }}, {round(s_start + 0.40, 3)});'
            )

        elif arch == "takeaway":
            # Fix #1 (zero blank cream screen!), Fix #4 (3 rules appear <1s apart!), Fix #7 ("Follow for Law 5"!),
            # AND word-by-word highlight matching the exact authoritative script!
            b_by_role = {b["role"]: b for b in sc["beats"]}
            intro_b = b_by_role["intro"]
            r1_b = b_by_role["rule1"]
            r2_b = b_by_role["rule2"]
            r3_b = b_by_role["rule3"]
            th_b = b_by_role["thesis"]

            def build_word_spans(text: str, prefix: str, beat_obj: dict) -> str:
                words = text.split()
                timings = align_script_words(words, beat_obj["whisperWords"], beat_obj["speechDuration"])
                spans = []
                for wi, (w_txt, (wt0, _)) in enumerate(zip(words, timings)):
                    wid = f"{prefix}_w{wi}"
                    spans.append(f'<span id="{wid}" class="py-tk-word">{html.escape(w_txt)}</span>')
                    abs_t = round(beat_obj["start"] + wt0, 3)
                    gsap_calls.append(
                        f'tl.to("#{wid}", {{ color: "#1E242E", opacity: 1, duration: 0.08 }}, {abs_t});'
                    )
                return " ".join(spans)

            intro_spans = build_word_spans(intro_b["text"], f"{sid}_intro", intro_b)
            r1_spans = build_word_spans(r1_b["text"], f"{sid}_r1", r1_b)
            r2_spans = build_word_spans(r2_b["text"], f"{sid}_r2", r2_b)
            r3_spans = build_word_spans(r3_b["text"], f"{sid}_r3", r3_b)
            th_spans = build_word_spans(th_b["text"], f"{sid}_th", th_b)

            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-takeaway" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-ivory-border"></div>
              {wm_html}
              <div class="py-tk-stage" id="{sid}_stage">
                <div class="py-tk-intro" id="{sid}_intro">{intro_spans}</div>
                <ol class="py-takeaway-list" id="{sid}_list">
                  <li class="py-takeaway-item" id="{sid}_item1"><span class="py-sq-badge">1</span><span>{r1_spans}</span></li>
                  <li class="py-takeaway-item" id="{sid}_item2"><span class="py-sq-badge">2</span><span>{r2_spans}</span></li>
                  <li class="py-takeaway-item" id="{sid}_item3"><span class="py-sq-badge">3</span><span>{r3_spans}</span></li>
                </ol>
                <div class="py-thesis-block" id="{sid}_thesis">
                  <p class="py-thesis">{th_spans}</p>
                  <div class="py-follow-cta" id="{sid}_cta">Follow for Law 5</div>
                  <div class="py-signoff"><span class="py-wm-dot">◆</span> Pythonist · LAW 04</div>
                </div>
              </div>
            </section>
            """)
            # Continuous 5% push-in on takeaway stage — ZERO blank frames at s_start!
            gsap_calls.append(
                f'tl.fromTo("#{sid}_stage", {{ scale: 1.0 }}, {{ scale: 1.048, duration: {s_dur}, ease: "none" }}, {s_start});'
            )
            # Three rules appear 0.70s apart (< 1 second apart!) starting immediately at s_start + 0.15s
            gsap_calls.append(f'tl.fromTo("#{sid}_item1", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }}, {round(s_start + 0.15, 3)});')
            gsap_calls.append(f'tl.fromTo("#{sid}_item2", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }}, {round(s_start + 0.85, 3)});')
            gsap_calls.append(f'tl.fromTo("#{sid}_item3", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }}, {round(s_start + 1.55, 3)});')
            # Highlight active rule card smoothly as each rule is spoken
            gsap_calls.append(f'tl.to("#{sid}_item1", {{ x: 10, duration: 0.22, ease: "power2.out" }}, {r1_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_item1", {{ x: 0, duration: 0.22 }}, {r2_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_item2", {{ x: 10, duration: 0.22, ease: "power2.out" }}, {r2_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_item2", {{ x: 0, duration: 0.22 }}, {r3_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_item3", {{ x: 10, duration: 0.22, ease: "power2.out" }}, {r3_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_item3", {{ x: 0, duration: 0.22 }}, {th_b["start"]});')
            # Reveal closing quote + Follow for Law 5 smoothly as thesis begins
            gsap_calls.append(f'tl.set("#{sid}_thesis", {{ opacity: 0, y: 20 }}, {s_start});')
            gsap_calls.append(f'tl.to(["#{sid}_intro", "#{sid}_list"], {{ opacity: 0.45, duration: 0.40, ease: "power2.out" }}, {th_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_thesis", {{ opacity: 1, y: 0, duration: 0.45, ease: "power2.out" }}, {th_b["start"]});')
            gsap_calls.append(f'tl.fromTo("#{sid}_cta", {{ scale: 0.92, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.35, ease: "back.out(1.6)" }}, {round(th_b["start"] + 0.55, 3)});')
            continue

        # Word-by-word animated stepped-pill captions for Scenes 1..8
        for b in sc["beats"]:
            chunks = b.get("chunks") or []
            if not chunks:
                continue

            # Flatten all tokens across chunks of this beat to align with Whisper word timings
            chunk_tokens = []
            flat_words = []
            for ch in chunks:
                ch_lines = [tokenize_line_with_hl(ln) for ln in ch]
                chunk_tokens.append(ch_lines)
                for ln_toks in ch_lines:
                    for w_txt, _ in ln_toks:
                        flat_words.append(w_txt)

            timings = align_script_words(flat_words, b["whisperWords"], b["speechDuration"])

            word_cursor = 0
            for ci, ch_lines in enumerate(chunk_tokens):
                n_words_in_chunk = sum(len(ln) for ln in ch_lines)
                ch_timings = timings[word_cursor:word_cursor + n_words_in_chunk]
                word_cursor += n_words_in_chunk

                # Chunk start/end relative to timeline (first chunk of Beat 1 visible at 0.05s so hook is readable < 1s!)
                if b["index"] == 1 and ci == 0:
                    c_start = 0.05
                elif ci == 0:
                    c_start = b["start"]
                else:
                    c_start = round(b["start"] + ch_timings[0][0], 3)

                if ci < len(chunk_tokens) - 1:
                    next_first_t = timings[word_cursor][0]
                    c_end = round(b["start"] + next_first_t, 3)
                else:
                    c_end = round(b["start"] + b["speechDuration"] + min(0.18, b["duration"] - b["speechDuration"]), 3)
                c_dur = round(max(0.35, c_end - c_start), 3)

                cid = f"cap_{b['index']:02d}_{ci}"
                hero_cls = " py-cap-hero" if (b.get("heroHook") and ci == 0) else ""

                line_htmls = []
                local_w = 0
                for ln_toks in ch_lines:
                    span_parts = []
                    for w_txt, is_hl in ln_toks:
                        wid = f"{cid}_w{local_w}"
                        hl_cls = " py-w-hl" if is_hl else ""
                        span_parts.append(f'<span id="{wid}" class="py-w{hl_cls}">{html.escape(w_txt)}</span>')
                        wt0 = round(b["start"] + ch_timings[local_w][0], 3)
                        target_color = "#F2C166" if is_hl else "#FFFFFF"
                        # Word illuminates crisp & bright right as it's spoken!
                        gsap_calls.append(
                            f'tl.to("#{wid}", {{ opacity: 1, color: "{target_color}", y: 0, duration: 0.08, ease: "power1.out" }}, {max(c_start, wt0)});'
                        )
                        local_w += 1
                    line_htmls.append(f'<div class="py-cap-line{hero_cls}">{" ".join(span_parts)}</div>')

                caption_blocks.append(f"""
                <div id="{cid}" class="clip py-cap-wrap{hero_cls}" data-start="{c_start}" data-duration="{c_dur}" data-track-index="1">
                  {"".join(line_htmls)}
                </div>
                """)
                # Hook chunk 1 visible immediately (readable within <0.2s!), others smooth quick entrance
                if b["index"] == 1 and ci == 0:
                    gsap_calls.append(f'tl.fromTo("#{cid}", {{ opacity: 0.85, y: 6 }}, {{ opacity: 1, y: 0, duration: 0.14, ease: "power2.out" }}, {c_start});')
                else:
                    gsap_calls.append(f'tl.fromTo("#{cid}", {{ opacity: 0, y: 8 }}, {{ opacity: 1, y: 0, duration: 0.12, ease: "power2.out" }}, {c_start});')

    html_content = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={w}, height={h}" />
    <title>Pythonist — Law 4: Always Say Less Than Necessary (1080p)</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link
      href="https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,500;0,600;0,700;1,500;1,600&family=Playfair+Display:ital,wght@0,600;0,700;1,600&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
      rel="stylesheet"
    />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      :root {{
        --py-ivory: {theme['ivory']};
        --py-sand: {theme['sand']};
        --py-dark: {theme['dark_bg']};
        --py-dark-deep: {theme['dark_bg_deep']};
        --py-night: {theme['night_wall']};
        --py-accent: {theme['accent']};
        --py-accent-glow: {theme['accent_glow']};
        --py-badge-bg: {theme['badge_bg']};
        --py-ink: {theme['ink']};
        --py-ink-muted: {theme['ink_muted']};
        --py-cream: {theme['cream']};
        --py-pill-bg: {theme['pill_bg']};
        --py-pill-border: {theme['pill_border']};
        --font-sans: 'Plus Jakarta Sans', -apple-system, sans-serif;
        --font-serif: 'Lora', Georgia, serif;
        --font-display: 'Playfair Display', 'Lora', Georgia, serif;
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{
        width: {w}px; height: {h}px; overflow: hidden;
        background: var(--py-dark-deep);
        -webkit-font-smoothing: antialiased;
      }}
      #root {{
        position: relative; width: {w}px; height: {h}px;
        overflow: hidden; background: var(--py-dark-deep);
      }}
      #root::after {{
        content: ""; position: absolute; inset: 0; pointer-events: none; z-index: 95;
        opacity: 0.045; mix-blend-mode: multiply;
        background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 180 180' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
        background-size: 270px 270px;
      }}
      .clip {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
      .py-scene {{ overflow: hidden; }}
      .py-cam {{ width: 100%; height: 100%; transform-origin: center center; }}
      .py-cam svg {{ display: block; width: 100%; height: 100%; }}

      .py-night {{ background: var(--py-night); }}
      .py-night-vignette {{
        position: absolute; inset: 0; pointer-events: none; z-index: 25;
        background: radial-gradient(circle at 47% 43%, rgba(244, 217, 166, 0.16) 0%, rgba(18, 24, 34, 0.10) 45%, rgba(12, 17, 25, 0.74) 100%);
      }}

      .py-day {{ background: var(--py-ivory); padding: 27px; }}
      .py-day-frame {{
        width: 100%; height: 100%; border-radius: 24px; overflow: hidden;
        background: var(--py-sand); border: 2px solid rgba(27, 36, 50, 0.10);
      }}

      .py-split {{
        background: var(--py-ivory); display: flex; flex-direction: column;
        padding: 204px 42px 490px; gap: 27px;
      }}
      .py-split-panel {{
        position: relative; flex: 1; border-radius: 24px; overflow: hidden;
        background: var(--py-sand);
      }}
      .py-split-panel svg {{ display: block; width: 100%; height: 100%; }}
      .py-split-panel--dim {{ opacity: 0.44; border: 4px solid transparent; }}
      .py-split-panel--active {{
        opacity: 1; border: 4px solid var(--py-accent);
        box-shadow: 0 18px 40px rgba(27, 36, 50, 0.15);
      }}
      .py-panel-chip {{
        position: absolute; top: 21px; left: 24px; z-index: 6;
        background: rgba(27, 36, 50, 0.90); color: var(--py-cream);
        font-family: var(--font-sans); font-size: 22px; font-weight: 700;
        letter-spacing: 0.12em; text-transform: uppercase;
        padding: 8px 20px; border-radius: 9px; border: 1.5px solid rgba(212, 148, 58, 0.5);
      }}

      .py-dark {{
        background: radial-gradient(circle at 50% 42%, var(--py-dark) 0%, var(--py-dark-deep) 100%);
        color: var(--py-cream); display: flex; flex-direction: column;
        justify-content: center; align-items: center; text-align: center;
        padding: 150px 84px 210px;
      }}
      .py-arch-frame {{
        position: absolute; inset: 50px; border: 1.5px solid rgba(212, 148, 58, 0.26);
        border-radius: 20px; pointer-events: none;
      }}
      .py-chapter-card {{ display: flex; flex-direction: column; align-items: center; }}
      .py-diamond-rule {{
        display: flex; align-items: center; width: 372px; gap: 18px;
        margin: 22px auto; color: var(--py-accent); font-size: 20px;
      }}
      .py-diamond-rule::before, .py-diamond-rule::after {{
        content: ""; flex: 1; height: 2px; background: rgba(212, 148, 58, 0.65);
      }}
      .py-eyebrow {{
        font-family: var(--font-sans); font-size: 28px; font-weight: 700;
        letter-spacing: 0.26em; text-transform: uppercase; color: var(--py-accent);
        margin-top: 6px;
      }}
      .py-chapter-title {{
        font-family: var(--font-display); font-size: 82px; font-weight: 700;
        line-height: 1.12; letter-spacing: 0.02em; text-transform: uppercase;
        color: var(--py-cream); margin: 26px 0 16px;
      }}
      .py-chapter-source {{
        font-family: var(--font-serif); font-style: italic; font-size: 40px;
        color: var(--py-cream); margin-top: 20px;
      }}
      .py-chapter-author {{
        font-family: var(--font-sans); font-size: 26px; font-weight: 600;
        letter-spacing: 0.24em; text-transform: uppercase; color: var(--py-accent);
        margin-top: 12px;
      }}
      .py-top-meta {{
        position: absolute; top: 204px; left: 86px; right: 86px; text-align: left;
        font-family: var(--font-sans); font-size: 20px; font-weight: 600;
        letter-spacing: 0.18em; text-transform: uppercase; color: rgba(212, 148, 58, 0.85);
      }}
      .py-diagram-wrap {{
        width: 100%; display: flex; flex-direction: column;
        align-items: center; gap: 34px; margin-top: -60px;
      }}
      .py-diagram-svg {{ width: 780px; height: 446px; }}
      .py-callout-stack {{ display: flex; flex-direction: column; gap: 22px; width: 100%; max-width: 840px; }}
      .py-callout-card {{
        display: flex; align-items: center; gap: 24px;
        background: rgba(244, 239, 230, 0.96); color: var(--py-ink);
        border-left: 7px solid var(--py-accent); border-radius: 15px;
        padding: 22px 30px; text-align: left;
        font-family: var(--font-serif); font-weight: 600; font-size: 32px; line-height: 1.3;
        box-shadow: 0 14px 34px rgba(10, 14, 20, 0.34);
      }}
      .py-callout-mark {{
        font-family: var(--font-sans); font-size: 22px; font-weight: 800;
        color: #FFFFFF; background: var(--py-dark);
        padding: 8px 15px; border-radius: 9px; flex-shrink: 0;
      }}

      /* Takeaway & Closing Quote Frame (Zero Blank Frames + Follow for Law 5) */
      .py-takeaway {{
        background: var(--py-ivory); color: var(--py-ink);
        display: flex; flex-direction: column; justify-content: center;
        align-items: center; padding: 210px 84px 190px;
      }}
      .py-ivory-border {{
        position: absolute; inset: 44px; border: 1.5px solid rgba(27, 36, 50, 0.12);
        border-radius: 20px; pointer-events: none;
      }}
      .py-tk-stage {{
        width: 100%; max-width: 850px;
        display: flex; flex-direction: column; align-items: flex-start;
      }}
      .py-tk-intro {{
        font-family: var(--font-sans); font-size: 34px; font-weight: 700;
        line-height: 1.35; color: var(--py-ink); margin-bottom: 42px;
      }}
      .py-tk-word {{
        display: inline; opacity: 0.45; color: #5D6673;
      }}
      .py-takeaway-list {{
        list-style: none; display: flex; flex-direction: column;
        align-items: flex-start; gap: 36px; width: 100%;
      }}
      .py-takeaway-item {{
        display: flex; align-items: center; gap: 26px;
        font-family: var(--font-serif); font-size: 40px; font-weight: 600;
        line-height: 1.32; color: var(--py-ink);
      }}
      .py-sq-badge {{
        width: 58px; height: 58px; border-radius: 13px; background: var(--py-badge-bg);
        color: #FFFFFF; font-family: var(--font-sans); font-size: 29px; font-weight: 800;
        display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
      }}
      .py-thesis-block {{
        margin-top: 86px; width: 100%;
        display: flex; flex-direction: column; align-items: flex-start;
      }}
      .py-thesis {{
        font-family: var(--font-serif); font-style: italic; font-size: 44px; font-weight: 600;
        line-height: 1.38; color: var(--py-ink);
        border-left: 6px solid var(--py-accent); padding-left: 30px; text-align: left;
      }}
      .py-follow-cta {{
        margin-top: 48px; align-self: center;
        background: var(--py-dark); color: var(--py-accent-glow);
        border: 2px solid var(--py-accent);
        font-family: var(--font-sans); font-size: 30px; font-weight: 800;
        letter-spacing: 0.08em; text-transform: uppercase;
        padding: 16px 42px; border-radius: 999px;
        box-shadow: 0 12px 28px rgba(27, 36, 50, 0.22);
      }}
      .py-signoff {{
        margin-top: 30px; align-self: center; font-family: var(--font-sans);
        font-size: 25px; font-weight: 700; letter-spacing: 0.18em; color: #4D5663;
      }}

      .py-wm {{
        position: absolute; top: 96px; left: 76px; z-index: 70;
        font-family: var(--font-sans); font-size: 27px; font-weight: 700;
        letter-spacing: 0.06em; padding: 10px 24px; border-radius: 12px;
        display: inline-flex; align-items: center; gap: 10px;
      }}
      .py-wm-dot {{ color: var(--py-accent); font-size: 20px; }}
      .py-wm--light {{ background: rgba(244, 239, 230, 0.90); color: var(--py-ink); border: 1.5px solid rgba(27, 36, 50, 0.14); }}
      .py-wm--dark {{ background: rgba(19, 25, 36, 0.78); color: var(--py-cream); border: 1.5px solid rgba(212, 148, 58, 0.38); }}
      .py-wm--indigo {{ background: transparent; padding: 0; color: var(--py-cream); }}

      /* Word-by-Word Highlighted Stepped-Pill Captions (1080p) */
      .py-cap-wrap {{
        top: auto !important; height: auto !important;
        left: 52px; right: 52px; bottom: 268px; z-index: 80;
        display: flex; flex-direction: column; align-items: center;
        text-align: center; pointer-events: none;
      }}
      .py-cap-wrap.py-cap-hero {{
        bottom: 340px;
      }}
      .py-cap-line {{
        display: inline-block; background: var(--py-pill-bg);
        border: 1.5px solid var(--py-pill-border); font-family: var(--font-sans);
        font-size: 40px; font-weight: 700; line-height: 1.32; letter-spacing: -0.01em;
        padding: 13px 30px; border-radius: 15px;
        box-shadow: 0 12px 32px rgba(12, 17, 25, 0.34);
      }}
      .py-cap-line.py-cap-hero {{
        font-size: 44px;
        padding: 15px 30px;
        border: 2px solid rgba(212, 148, 58, 0.60);
      }}
      .py-cap-line + .py-cap-line {{ margin-top: -5px; }}
      .py-w {{
        display: inline-block;
        color: rgba(246, 244, 239, 0.56);
        opacity: 0.72;
        transform: translateY(2px);
      }}
      .py-w.py-w-hl {{
        color: rgba(242, 193, 102, 0.68);
      }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{total_dur}"
      data-width="{w}"
      data-height="{h}"
    >
      {"".join(scene_blocks)}
      {"".join(caption_blocks)}
      <audio
        id="narration_audio"
        src="{manifest['audioPath']}"
        data-start="0"
        data-duration="{total_dur}"
        data-volume="1"
        data-track-index="2"
      ></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + c for c in gsap_calls)}
      tl.set("#root", {{}}, {total_dur});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""
    out_html = PROJ_DIR / "index.html"
    out_html.write_text(html_content, encoding="utf-8")
    print(f"[4/4] Written 1080x1920 HyperFrames composition -> {out_html}")
    return out_html


def main() -> None:
    verify_exact_script()
    beat_wavs = {i: BEATS_DIR / f"beat_{i:02d}.wav" for i in range(1, 20)}
    whisper_map = extract_word_timings_for_beats(beat_wavs)
    manifest, scenes = build_tight_audio(whisper_map)
    build_1080p_html(manifest)

    # Print exact snapshot timestamps (1 per scene + zoomed opening + closing quote)
    snap_times = []
    # 0.6s: zoomed-in opening hook on Dev's face
    snap_times.append(("01a_hook_zoom", 0.6))
    for sc in scenes:
        if sc["id"] == "s1_emotional_hook":
            snap_times.append(("01b_night_full", round(sc["start"] + 6.2, 2)))
        elif sc["id"] == "s9_takeaway":
            # Frame right at start of takeaway (verifies NO blank gap!) + closing quote frame
            snap_times.append(("09a_rules_start", round(sc["start"] + 1.8, 2)))
            snap_times.append(("09b_quote_cta", round(manifest["totalDuration"] - 1.2, 2)))
        else:
            snap_times.append((sc["id"], round(sc["start"] + sc["duration"] * 0.55, 2)))
    (PROJ_DIR / "snapshot_times.json").write_text(json.dumps(snap_times, indent=2), encoding="utf-8")
    print("SNAPSHOT_AT:", ",".join(str(t) for _, t in snap_times))


if __name__ == "__main__":
    main()
