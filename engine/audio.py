"""
Cinematic Expressive Audio Engine for Pythonist Reels:
  - Primary Voice Engine: Chatterbox TTS on CUDA GPU — direct zero-shot expressive
    human voice cloning from voiceCloneRef with per-beat emotional modulation
    (hook | intimate | warm | excited | tense | whisper | reveal | thesis).
  - Fallback Voice Engine: Edge-TTS (+ optional Seed-VC) when ttsEngine="edge".
  - Cinematic Sound Design: procedural sub-bass hits (sub_drop), rising swells
    (tension_swell), and warm bell chimes (chime), plus dynamic music silence drops.
  - Studio Close-Mic Mastering: warm proximity shelf, vocal presence, smooth
    compression, and -16.0 LUFS broadcast loudness.
"""

import asyncio
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import numpy as np

# Per-beat emotional delivery presets for Chatterbox TTS
DELIVERY_PRESETS: dict[str, dict[str, float]] = {
    "hook":     {"exaggeration": 0.72, "cfg_weight": 0.36, "temperature": 0.82, "gain_db": 0.6},
    "intimate": {"exaggeration": 0.46, "cfg_weight": 0.30, "temperature": 0.74, "gain_db": 0.0},
    "warm":     {"exaggeration": 0.56, "cfg_weight": 0.38, "temperature": 0.78, "gain_db": 0.0},
    "excited":  {"exaggeration": 0.78, "cfg_weight": 0.42, "temperature": 0.84, "gain_db": 0.5},
    "tense":    {"exaggeration": 0.70, "cfg_weight": 0.28, "temperature": 0.75, "gain_db": 0.3},
    "whisper":  {"exaggeration": 0.38, "cfg_weight": 0.26, "temperature": 0.70, "gain_db": -2.0},
    "reveal":   {"exaggeration": 0.66, "cfg_weight": 0.32, "temperature": 0.76, "gain_db": 0.8},
    "thesis":   {"exaggeration": 0.54, "cfg_weight": 0.28, "temperature": 0.72, "gain_db": 0.4},
}


def run_cmd(cmd: list[str], cwd: str | None = None) -> str:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def probe_duration(media_path: Path) -> float:
    out = run_cmd([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ])
    return float(out)


def prepare_voice_reference(raw_audio: Path, out_wav: Path, max_seconds: int = 22) -> Path:
    """Cleans and normalizes any user voice recording into a crisp 22.05kHz mono prompt."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_audio),
        "-af", "silenceremove=start_periods=1:start_silence=0.1:start_threshold=-40dB,highpass=f=85,afftdn=nf=-25,loudnorm=I=-18:TP=-1.5",
        "-t", str(max_seconds), "-ar", "22050", "-ac", "1", str(out_wav),
    ])
    return out_wav


async def _synth_edge_beat(text: str, out_mp3: Path, voice: str, rate: str, pitch: str) -> None:
    clean = text.replace("—", ", ").replace("’", "'").strip()
    attempts = [
        {"voice": voice, "rate": rate, "pitch": pitch},
        {"voice": voice, "rate": rate},
        {"voice": voice},
    ]
    last_err = None
    for kwargs in attempts:
        for _ in range(2):
            try:
                comm = edge_tts.Communicate(clean, **kwargs)
                await comm.save(str(out_mp3))
                return
            except Exception as e:
                last_err = e
                await asyncio.sleep(0.4)
    raise last_err


def _load_chatterbox_model():
    import warnings
    warnings.filterwarnings("ignore")
    import torch
    from chatterbox.tts import ChatterboxTTS

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"      Loading ChatterboxTTS expressive voice engine on {device}...")
    return ChatterboxTTS.from_pretrained(device=device)


def _synth_chatterbox_beat(model, text: str, ref_wav: Path | None, out_wav: Path, delivery: str = "intimate") -> None:
    import torchaudio

    preset = DELIVERY_PRESETS.get(delivery, DELIVERY_PRESETS["intimate"])
    # Preserve natural punctuation pauses; convert em-dashes into smooth breath breaks
    spoken = text.replace("—", "... ").replace("“", '"').replace("”", '"').strip()
    gen_kwargs = {
        "exaggeration": preset["exaggeration"],
        "cfg_weight": preset["cfg_weight"],
        "temperature": preset["temperature"],
    }
    if ref_wav and ref_wav.exists():
        gen_kwargs["audio_prompt_path"] = str(ref_wav)
    wav = model.generate(spoken, **gen_kwargs)
    # Apply subtle per-beat intimate/punch gain before normalization
    gain_db = preset.get("gain_db", 0.0)
    if gain_db != 0.0:
        wav = wav * (10.0 ** (gain_db / 20.0))
    raw_tmp = out_wav.with_suffix(".raw.wav")
    torchaudio.save(str(raw_tmp), wav.cpu(), model.sr)
    # Trim dead leading/trailing air cleanly & resample to 44.1kHz stereo
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_tmp),
        "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-46dB,areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-46dB,areverse",
        "-ar", "44100", "-ac", "2", str(out_wav),
    ])
    raw_tmp.unlink(missing_ok=True)


def _add_sfx_layer(buf: np.ndarray, sr: int, sfx_events: list[tuple[float, str]]) -> None:
    """Renders subtle cinematic SFX directly into the stereo ambient/SFX buffer."""
    n_total = len(buf)
    for t_sec, kind in sfx_events:
        start_i = max(0, int(t_sec * sr))
        if start_i >= n_total:
            continue

        if kind == "sub_drop":
            # Deep, warm cinematic sub-bass drop (68 Hz -> 34 Hz over 1.1s)
            dur = 1.15
            n = min(int(dur * sr), n_total - start_i)
            t = np.arange(n, dtype=np.float32) / sr
            freq = 68.0 * np.exp(-0.62 * t)
            phase = 2.0 * np.pi * np.cumsum(freq) / sr
            env = np.minimum(1.0, t / 0.025) * np.exp(-2.8 * t)
            wave_s = 0.24 * np.sin(phase) * env
            buf[start_i:start_i + n] += wave_s

        elif kind == "tension_swell":
            # Soft warm reverse swell leading into Chapter Card (1.4s)
            dur = 1.45
            n = min(int(dur * sr), n_total - start_i)
            t = np.arange(n, dtype=np.float32) / sr
            env = (t / dur) ** 2.2 * np.minimum(1.0, (dur - t) / 0.12)
            wave_s = (
                0.08 * np.sin(2.0 * np.pi * 164.81 * t)
                + 0.06 * np.sin(2.0 * np.pi * 246.94 * t)
                + 0.04 * np.sin(2.0 * np.pi * 329.63 * t)
            ) * env
            buf[start_i:start_i + n] += wave_s

        elif kind == "chime":
            # Soft warm editorial bell chime (E5 + B5 harmonic shimmer, 1.3s)
            dur = 1.35
            n = min(int(dur * sr), n_total - start_i)
            t = np.arange(n, dtype=np.float32) / sr
            env = np.minimum(1.0, t / 0.015) * np.exp(-3.4 * t)
            wave_s = (
                0.075 * np.sin(2.0 * np.pi * 659.25 * t)
                + 0.035 * np.sin(2.0 * np.pi * 987.77 * t)
                + 0.018 * np.sin(2.0 * np.pi * 1318.5 * t)
            ) * env
            buf[start_i:start_i + n] += wave_s



# Original procedural beat (royalty-free: generated by the engine itself).
BEAT_PROGRESSIONS = {
    # (root Hz, chord tones Hz) per bar - dark minor cinematic trap feel
    "tension": [(55.00, [220.00, 261.63, 329.63]),   # Am
                (43.65, [174.61, 220.00, 261.63]),   # F
                (65.41, [261.63, 329.63, 392.00]),   # C
                (49.00, [196.00, 246.94, 293.66])],  # G
    "reflective": [(41.20, [164.81, 196.00, 246.94]),  # Em
                   (65.41, [261.63, 329.63, 392.00]),  # C
                   (49.00, [196.00, 246.94, 293.66]),  # G
                   (61.74, [246.94, 293.66, 369.99])], # Bm
}


def _music_layer(n_samples: int, sr: int, mood: str, bpm: float = 86.0, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    prog = BEAT_PROGRESSIONS.get(mood, BEAT_PROGRESSIONS["tension"])
    beat = 60.0 / bpm
    bar = 4 * beat
    out = np.zeros(n_samples, dtype=np.float32)
    n_bars = int(math.ceil(n_samples / sr / bar))

    def place(sig: np.ndarray, t0: float, gain: float = 1.0) -> None:
        i0 = int(t0 * sr)
        if i0 >= n_samples:
            return
        n = min(len(sig), n_samples - i0)
        out[i0:i0 + n] += gain * sig[:n]

    # One-shot drum sounds
    tk = np.arange(int(0.42 * sr), dtype=np.float32) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-tk * 28)) / sr) * np.exp(-tk * 9.0)
    kick[: int(0.004 * sr)] += 0.6 * rng.standard_normal(int(0.004 * sr))
    tc = np.arange(int(0.22 * sr), dtype=np.float32) / sr
    noise = rng.standard_normal(len(tc)).astype(np.float32)
    clap = np.diff(noise, prepend=0) * np.exp(-tc * 22) * 0.55
    th = np.arange(int(0.05 * sr), dtype=np.float32) / sr
    hat_noise = rng.standard_normal(len(th)).astype(np.float32)
    hat = np.diff(np.diff(hat_noise, prepend=0), prepend=0) * np.exp(-th * 90) * 0.12

    for b in range(n_bars):
        t_bar = b * bar
        root, tones = prog[b % len(prog)]
        drums_on = b >= 1                      # bar 1 = intro (pad + arp only)
        # Pad: soft detuned chord with slow swell
        tb = np.arange(int(bar * sr), dtype=np.float32) / sr
        env = np.minimum(1.0, tb / 0.6) * np.minimum(1.0, (bar - tb) / 0.5)
        pad = np.zeros_like(tb)
        for f in tones:
            for det in (-0.6, 0.6):
                ff = f * (1 + det / 100)
                pad += np.sin(2 * np.pi * ff * tb) + 0.35 * np.sin(2 * np.pi * 2 * ff * tb) + 0.12 * np.sin(2 * np.pi * 3 * ff * tb)
        place(pad * env * 0.035, t_bar)
        # Sub bass on the root (beat 1 and the "and" of 2)
        for off, ln in ((0.0, 1.6), (1.5, 1.2)):
            ts = np.arange(int(ln * beat * sr), dtype=np.float32) / sr
            sub = np.sin(2 * np.pi * root * 2 * ts) * np.minimum(1.0, ts / 0.01) * np.exp(-ts * 1.8)
            place(sub * 0.42, t_bar + off * beat)
        # Arpeggio pluck: 8th notes through the chord, an octave up
        arp = tones + [tones[1] * 2, tones[2] * 2]
        for k in range(8):
            f = arp[(k * 3 + b) % len(arp)]
            tp = np.arange(int(0.45 * sr), dtype=np.float32) / sr
            pl = (np.sin(2 * np.pi * f * tp) + 0.3 * np.sin(2 * np.pi * 2 * f * tp)) * np.exp(-tp * 7.5)
            place(pl * (0.05 if k % 2 == 0 else 0.032), t_bar + k * beat / 2)
        if not drums_on:
            continue
        # Drums: kick on 1 and 3 (+ pickup), clap on 2 and 4, hats in 8ths with 16th rolls
        for kb in (0.0, 2.0) + ((3.5,) if b % 2 == 1 else ()):
            place(kick, t_bar + kb * beat, 0.62)
        for cb in (1.0, 3.0):
            place(clap, t_bar + cb * beat, 0.5)
        for h in range(8):
            place(hat, t_bar + h * beat / 2, 1.0 if h % 2 == 0 else 0.6)
        if b % 4 == 3:
            for h in range(4):
                place(hat, t_bar + 3 * beat + h * beat / 4, 0.7)
    return out


def generate_cinematic_bed_wav(
    out_wav: Path,
    duration_sec: float,
    mood: str = "reflective",
    music_drops: list[tuple[float, float]] | None = None,
    sfx_events: list[tuple[float, str]] | None = None,
    sr: int = 44100,
    music: bool = False,
) -> None:
    """Generates a warm cinematic ambient chord bed (or an original beat when music=True)
    with dramatic silence drops & SFX."""
    progressions = {
        "reflective": [
            [164.81, 246.94, 293.66, 369.99],  # Em9
            [130.81, 196.00, 246.94, 329.63],  # Cmaj7
            [196.00, 246.94, 293.66, 369.99],  # Gmaj7
            [123.47, 185.00, 246.94, 329.63],  # Bsus4
        ],
        "tension": [
            [146.83, 220.00, 261.63, 311.13],  # Dm(add b9/m7)
            [138.59, 207.65, 246.94, 293.66],  # C#dim7 color
            [130.81, 196.00, 233.08, 293.66],  # Cm9
            [110.00, 164.81, 220.00, 261.63],  # Am
        ],
        "upbeat": [
            [130.81, 196.00, 246.94, 329.63],  # Cmaj7
            [174.61, 220.00, 261.63, 329.63],  # Fmaj7
            [146.83, 220.00, 261.63, 329.63],  # Dm9
            [196.00, 246.94, 293.66, 392.00],  # G6
        ],
    }
    chords = progressions.get(mood, progressions["reflective"])
    n_samples = int(duration_sec * sr)
    chord_len = 8.0
    t = np.arange(n_samples, dtype=np.float32) / sr
    sig = np.zeros(n_samples, dtype=np.float32)

    for idx in range(int(math.ceil(duration_sec / chord_len))):
        c = chords[idx % len(chords)]
        start_s = int(idx * chord_len * sr)
        end_s = min(n_samples, int((idx + 1) * chord_len * sr))
        seg_t = t[start_s:end_s] - idx * chord_len
        seg_len = end_s - start_s
        if seg_len <= 0:
            continue
        env = np.sin(np.pi * np.clip(seg_t / chord_len, 0.0, 1.0)) ** 0.65
        chord_wave = np.zeros(seg_len, dtype=np.float32)
        for fi, freq in enumerate(c):
            amp = 0.28 if fi == 0 else (0.18 if fi == 1 else 0.10)
            chord_wave += amp * np.sin(2.0 * np.pi * freq * seg_t)
            chord_wave += (amp * 0.12) * np.sin(2.0 * np.pi * freq * 2.0 * seg_t)
        sig[start_s:end_s] += chord_wave * env

    sig *= 0.85 + 0.15 * np.sin(2.0 * np.pi * 0.11 * t)
    if music:
        seed = int(duration_sec * 1000) % 100000
        sig = 0.25 * sig / (float(np.max(np.abs(sig))) or 1.0) + _music_layer(n_samples, sr, mood, seed=seed)
    fi_n = min(n_samples, int(1.6 * sr))
    fo_n = min(n_samples, int(2.6 * sr))
    sig[:fi_n] *= np.linspace(0.0, 1.0, fi_n, dtype=np.float32)
    sig[-fo_n:] *= np.linspace(1.0, 0.0, fo_n, dtype=np.float32)

    # Dynamic silence drops for dramatic emotional twists
    if music_drops:
        drop_env = np.ones(n_samples, dtype=np.float32)
        for d_start, d_end in music_drops:
            s0 = max(0, int((d_start - 0.35) * sr))
            s1 = max(s0, int(d_start * sr))
            e0 = min(n_samples, int(d_end * sr))
            e1 = min(n_samples, int((d_end + 0.55) * sr))
            if s1 > s0:
                drop_env[s0:s1] = np.minimum(drop_env[s0:s1], np.linspace(1.0, 0.06, s1 - s0, dtype=np.float32))
            if e0 > s1:
                drop_env[s1:e0] = np.minimum(drop_env[s1:e0], 0.06)
            if e1 > e0:
                drop_env[e0:e1] = np.minimum(drop_env[e0:e1], np.linspace(0.06, 1.0, e1 - e0, dtype=np.float32))
        sig *= drop_env

    peak = float(np.max(np.abs(sig))) or 1.0
    sig = (sig / peak) * (0.30 if music else 0.12)

    # Overlay crisp subtle cinematic SFX cues
    if sfx_events:
        _add_sfx_layer(sig, sr, sfx_events)

    pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(np.column_stack((pcm, pcm)).ravel().tobytes())


def add_clock_ticks_to_wav(wav_path: Path, tick_windows: list[tuple[float, float]]) -> None:
    """Overlays soft mechanical clock-tick ('tick... tock...') impulses under silence moments."""
    if not tick_windows:
        return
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
            n = min(int(0.042 * sr), n_total - idx)
            if idx >= 0 and n > 10:
                t = np.arange(n, dtype=np.float32) / sr
                f1 = 2350.0 if is_tick else 1820.0
                f2 = 4100.0 if is_tick else 3150.0
                click = (0.095 * np.sin(2.0 * np.pi * f1 * t) + 0.045 * np.sin(2.0 * np.pi * f2 * t)) * np.exp(-145.0 * t)
                stereo[idx:idx + n, 0] += click
                if nch > 1:
                    stereo[idx:idx + n, 1] += click
            t_cur += 0.50
            is_tick = not is_tick

    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(nch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def extract_word_timings(beat_wavs: dict[int, Path]) -> dict[int, list[list]]:
    """Extracts exact spoken word timestamps from beat WAVs via faster-whisper on GPU."""
    import gc
    import librosa
    from faster_whisper import WhisperModel

    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:  # CPU-only environments (e.g. GitHub Actions)
        torch = None
        device = "cpu"
    compute = "float16" if device == "cuda" else "int8"
    print(f"      Extracting word-level timestamps via faster-whisper ({device})...")
    model = WhisperModel("base.en", device=device, compute_type=compute)
    out: dict[int, list[list]] = {}
    for idx, wav_path in sorted(beat_wavs.items()):
        audio_16k, _ = librosa.load(str(wav_path), sr=16000, mono=True)
        segs, _ = model.transcribe(audio_16k.astype(np.float32), word_timestamps=True, language="en")
        words = []
        for s in segs:
            for w in (s.words or []):
                words.append([round(float(w.start), 3), round(float(w.end), 3), w.word.strip()])
        out[idx] = words
    del model
    gc.collect()
    if device == "cuda" and torch is not None:
        torch.cuda.empty_cache()
    return out


def convert_voice_seed_vc(
    source_wav: Path,
    ref_wav: Path,
    out_dir: Path,
    seed_vc_dir: str,
    steps: int = 35,
    cfg_rate: float = 0.7,
) -> Path:
    """Zero-shot GPU voice conversion (used only when ttsEngine='edge')."""
    out_dir.mkdir(parents=True, exist_ok=True)
    run_cmd([
        sys.executable, "inference.py",
        "--source", str(source_wav.resolve()),
        "--target", str(ref_wav.resolve()),
        "--output", str(out_dir.resolve()),
        "--diffusion-steps", str(steps),
        "--length-adjust", "1.0",
        "--inference-cfg-rate", str(cfg_rate),
        "--fp16", "true",
    ], cwd=seed_vc_dir)
    vc_files = sorted(out_dir.glob("vc_*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not vc_files:
        raise RuntimeError(f"Seed-VC produced no output wav in {out_dir}")
    return vc_files[0]


def master_mix(voice_wav: Path, bgm_wav: Path | None, out_mp3: Path) -> float:
    """Intimate studio close-mic vocal chain + ambient/SFX cinema mix (-16.0 LUFS)."""
    vocal_chain = (
        "highpass=f=75,"
        "equalizer=f=150:t=q:w=1.2:g=2.4,"
        "equalizer=f=3200:t=q:w=1.5:g=1.8,"
        "equalizer=f=9500:t=q:w=1.2:g=1.4,"
        "acompressor=threshold=-20dB:ratio=2.8:attack=12:release=140:makeup=2,"
        "loudnorm=I=-16.0:TP=-1.2:LRA=8"
    )
    if bgm_wav and bgm_wav.exists():
        run_cmd([
            "ffmpeg", "-y",
            "-i", str(voice_wav),
            "-i", str(bgm_wav),
            "-filter_complex",
            f"[0:a]{vocal_chain}[v];"
            "[1:a]volume=0.42[b];"
            "[v]asplit=2[v1][vsc];"
            "[b][vsc]sidechaincompress=threshold=0.03:ratio=4:attack=25:release=350:makeup=1[bd];"
            "[v1][bd]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.93[out]",
            "-map", "[out]",
            "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            str(out_mp3),
        ])
    else:
        run_cmd([
            "ffmpeg", "-y", "-i", str(voice_wav),
            "-af", f"{vocal_chain},alimiter=limit=0.93",
            "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            str(out_mp3),
        ])
    return round(probe_duration(out_mp3), 2)


def remux_audio_onto_mp4(mp4_path: Path, new_audio_mp3: Path) -> None:
    tmp = mp4_path.with_suffix(".tmp.mp4")
    run_cmd([
        "ffmpeg", "-y",
        "-i", str(mp4_path),
        "-i", str(new_audio_mp3),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
        str(tmp),
    ])
    tmp.replace(mp4_path)


async def build_audio_and_timeline(spec: dict, cfg: dict, proj_dir: Path, use_vc: bool = True) -> dict:
    assets_dir = proj_dir / "assets"
    beats_dir = assets_dir / "beats"
    beats_dir.mkdir(parents=True, exist_ok=True)

    tts_engine = (spec.get("ttsEngine") or cfg.get("ttsEngine", "chatterbox")).lower()
    vc_ref_str = (spec.get("voiceCloneRef") or cfg.get("voiceCloneRef") or "").strip()
    vc_ref = Path(vc_ref_str) if vc_ref_str else None
    voice = spec.get("voice") or cfg.get("voice", "en-US-AndrewNeural")
    rate = spec.get("voiceRate") or cfg.get("voiceRate", "+0%")
    pitch = spec.get("voicePitch") or cfg.get("voicePitch", "+0Hz")
    mood = spec.get("ambientMood") or cfg.get("ambientMood", "reflective")

    cb_model = None
    el_voice = spec.get("elevenVoice") or cfg.get("elevenVoice")
    el_model = spec.get("elevenModel") or cfg.get("elevenModel")
    all_beat_texts = [b["tts"] for sc in spec["scenes"] for b in sc["beats"]]
    if tts_engine == "elevenlabs":
        from .config import ROOT_DIR
        from . import elevenlabs as el
        el_cache = ROOT_DIR / ".cache" / "elevenlabs"
        print(f"      Using ElevenLabs voice '{el_voice or el.DEFAULT_VOICE}' ({el_model or el.DEFAULT_MODEL}).")
    elif tts_engine == "chatterbox":
        cb_model = _load_chatterbox_model()
        if vc_ref and vc_ref.exists():
            print(f"      Using cloned voice reference: {vc_ref.name}")
        else:
            print("      Using Chatterbox built-in natural expressive studio narrator voice.")
    else:
        tts_engine = "edge"

    lead_in = 0.15
    current_t = lead_in
    concat_inputs: list[tuple[str, float]] = [("silence", lead_in)]
    timeline_scenes = []
    sfx_events: list[tuple[float, str]] = []
    music_drops: list[tuple[float, float]] = []
    clock_windows: list[tuple[float, float]] = []
    beat_wavs: dict[int, Path] = {}
    beat_counter = 0

    for scene in spec["scenes"]:
        scene_start = current_t
        scene_beats = []

        if scene.get("sfx"):
            sfx_events.append((max(0.0, scene_start - 0.15 if scene["sfx"] == "tension_swell" else scene_start), scene["sfx"]))

        for beat in scene["beats"]:
            beat_counter += 1
            wav_path = beats_dir / f"beat_{beat_counter:02d}.wav"
            delivery = beat.get("delivery", "intimate")

            if tts_engine == "elevenlabs":
                print(f"      [Beat {beat_counter:02d} · {delivery}] {beat['tts'][:56]}...")
                mp3_path = beats_dir / f"beat_{beat_counter:02d}.mp3"
                i = beat_counter - 1
                el.synth_beat(
                    beat["tts"], mp3_path, el_cache, delivery=delivery, voice=el_voice, model=el_model,
                    previous_text=all_beat_texts[i - 1] if i > 0 else "",
                    next_text=all_beat_texts[i + 1] if i + 1 < len(all_beat_texts) else "",
                )
                run_cmd([
                    "ffmpeg", "-y", "-i", str(mp3_path),
                    "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-46dB,areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-46dB,areverse",
                    "-ar", "44100", "-ac", "2", str(wav_path),
                ])
            elif cb_model is not None:
                print(f"      [Beat {beat_counter:02d} · {delivery}] {beat['tts'][:56]}...")
                _synth_chatterbox_beat(cb_model, beat["tts"], vc_ref, wav_path, delivery=delivery)
            else:
                mp3_path = beats_dir / f"beat_{beat_counter:02d}.mp3"
                await _synth_edge_beat(beat["tts"], mp3_path, voice, rate, pitch)
                run_cmd([
                    "ffmpeg", "-y", "-i", str(mp3_path),
                    "-af", "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-45dB,areverse",
                    "-ar", "44100", "-ac", "2", str(wav_path),
                ])

            beat_wavs[beat_counter] = wav_path
            dur = probe_duration(wav_path)
            pause = float(beat.get("pauseAfter", 0.24))

            if beat.get("sfx"):
                sfx_events.append((current_t, beat["sfx"]))
            if beat.get("musicDrop"):
                music_drops.append((current_t, current_t + dur + pause))
            if beat.get("clockTickAfter"):
                clock_windows.append((max(0.0, current_t + dur - 0.65), current_t + dur + pause + 0.10))
            if beat.get("clockTick"):
                clock_windows.append((current_t + 0.15, current_t + dur + pause))

            scene_beats.append({
                **beat,
                "index": beat_counter,
                "start": round(current_t, 3),
                "speechEnd": round(current_t + dur, 3),
                "duration": round(dur + pause, 3),
                "speechDuration": round(dur, 3),
                "delivery": delivery,
                "wav": str(wav_path),
            })
            concat_inputs.append(("file", str(wav_path)))
            if pause > 0:
                concat_inputs.append(("silence", pause))
            current_t += dur + pause

        timeline_scenes.append({
            **scene,
            "start": round(scene_start, 3),
            "duration": round(current_t - scene_start, 3),
            "beats": scene_beats,
        })

    # Free Chatterbox VRAM before Whisper word-alignment & Chrome rendering
    if cb_model is not None:
        import gc, torch
        del cb_model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    # Extract exact word-level timestamps for word-by-word caption highlighting
    whisper_map = extract_word_timings(beat_wavs)
    for sc in timeline_scenes:
        for b in sc["beats"]:
            b["whisperWords"] = whisper_map.get(b["index"], [])

    if timeline_scenes:
        timeline_scenes[0]["duration"] = round(timeline_scenes[0]["duration"] + timeline_scenes[0]["start"], 3)
        timeline_scenes[0]["start"] = 0.0
        for i in range(len(timeline_scenes) - 1):
            timeline_scenes[i]["duration"] = round(timeline_scenes[i + 1]["start"] - timeline_scenes[i]["start"], 3)

    total_duration = round(current_t, 2)

    voice_wav = assets_dir / "voice_raw.wav"
    ff_inputs: list[str] = []
    filter_parts: list[str] = []
    stream_refs: list[str] = []
    in_idx = 0

    for idx, (kind, val) in enumerate(concat_inputs):
        if kind == "file":
            ff_inputs.extend(["-i", str(val)])
            stream_refs.append(f"[{in_idx}:a]")
            in_idx += 1
        else:
            filter_parts.append(f"aevalsrc=0:d={float(val):.4f}:s=44100:c=stereo[sil{idx}]")
            stream_refs.append(f"[sil{idx}]")

    filter_parts.append("".join(stream_refs) + f"concat=n={len(stream_refs)}:v=0:a=1[vout]")
    run_cmd([
        "ffmpeg", "-y", *ff_inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]", "-ar", "44100", "-ac", "2", str(voice_wav),
    ])

    voice_for_mix = voice_wav
    if tts_engine == "edge" and use_vc and vc_ref and vc_ref.exists():
        print(f"      Converting Edge-TTS narration into cloned voice via Seed-VC GPU...")
        voice_for_mix = convert_voice_seed_vc(
            voice_wav, vc_ref, assets_dir / "vc_out", cfg["seedVcDir"]
        )

    bgm_wav = None
    if mood != "none":
        bgm_wav = assets_dir / "bgm_ambient.wav"
        generate_cinematic_bed_wav(
            bgm_wav,
            total_duration + 0.5,
            mood=mood,
            music_drops=music_drops,
            sfx_events=sfx_events,
            music=bool(spec.get("music", cfg.get("music", True))),
        )
        add_clock_ticks_to_wav(bgm_wav, clock_windows)

    mix_mp3 = assets_dir / "narration_mix.mp3"
    actual_audio_dur = master_mix(voice_for_mix, bgm_wav, mix_mp3)

    if timeline_scenes:
        last_s = timeline_scenes[-1]
        last_s["duration"] = round(max(last_s["duration"], actual_audio_dur - last_s["start"]), 3)
    total_duration = round(max(total_duration, actual_audio_dur), 2)

    manifest = {
        "slug": spec["slug"],
        "ttsEngine": tts_engine,
        "totalDuration": total_duration,
        "audioPath": "assets/narration_mix.mp3",
        "scenes": timeline_scenes,
    }
    (proj_dir / "timeline.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
