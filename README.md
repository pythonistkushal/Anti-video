<div align="center">

# ◆ Pythonist — Modular Viral Reel Engine & Daily TikTok Publisher

**Automated 9:16 Full HD vertical video engine turning declarative JSON scripts into studio-grade short-form reels — paired with zero-intervention daily TikTok publishing via GitHub Actions.**

![Resolution](https://img.shields.io/badge/Resolution-1080×1920%20(9%3A16)-1B2432?style=for-the-badge)
![Frame Rate](https://img.shields.io/badge/FPS-30%20fps-D4943A?style=for-the-badge)
![Loudness](https://img.shields.io/badge/Mastering--16.0%20LUFS-4A6B5D?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-2B3E54?style=for-the-badge)
![Automation](https://img.shields.io/badge/GitHub%20Actions-Daily%20TikTok-121822?style=for-the-badge)

</div>

---

## ⚡ Quick Start (Windows)

```powershell
# 1. Install everything (Python packages, CUDA PyTorch, FFmpeg, Node 22 via fnm, HyperFrames)
powershell -ExecutionPolicy Bypass -File .\setup.ps1

# 2. Verify the environment
python -m engine.doctor

# 3. Open the studio dashboard (http://127.0.0.1:8765)
python -m engine.dashboard
```

The **Studio dashboard** lets you browse all episodes, watch the rendered MP4s, preview one frame per scene in any theme, start renders with a live log (*Restyle* reuses the voice for fast visual re-renders), see the TikTok queue and next post, copy the caption kit, and change default settings.

`setup.ps1` flags: `-Cpu` (no NVIDIA GPU) and `-Venv` (install into a local `.venv`).

---

## ✨ Overview

`Anti-video` powers the **◆ Pythonist** short-form series (*The 48 Laws of Power*, Laws 1–48). From a single `episode.json` spec, the engine synthesizes expressive narration, aligns word-level timestamps, composes animated SVG scenes & concept diagrams in **HyperFrames + GSAP**, masters broadcast audio, renders `1080×1920` MP4s, runs automated post-render QA, and publishes one episode per day to TikTok.

### Core Capabilities

- **🎙️ Expressive AI Narration & Voice Cloning**
  - **Primary:** [Chatterbox TTS](engine/audio.py) on CUDA GPU with zero-shot voice cloning (`voiceCloneRef`) and per-beat emotional delivery presets (`hook`, `intimate`, `warm`, `excited`, `tense`, `whisper`, `reveal`, `thesis`).
  - **Fallback / Swap:** Edge-TTS (`en-US-AndrewNeural`) with optional **Seed-VC** GPU voice conversion and lossless `--remux-voice` audio replacement.
- **🗣️ ElevenLabs Studio Narration** *(new)*
  - `--tts elevenlabs` (or `ttsEngine: "elevenlabs"` in `config.json`) narrates with ElevenLabs `eleven_multilingual_v2`, default voice **Brian** (`--voice brian|adam|george|daniel|bill` or any voice ID). Per-beat `delivery` maps to expressiveness, and every line is cached in `.cache/elevenlabs/` so re-renders never spend credits twice.
  - Put your key in a gitignored `.env` file: `ELEVENLABS_API_KEY=...`. Free plan = 10,000 characters/month (~9 episodes; one episode ≈ 1,050 characters). The free plan requires attribution and has no commercial license.
- **🔊 Cinematic Sound Design & Mastering**
  - Procedural ambient tension beds, `sub_drop`, `tension_swell`, and `chime` SFX, `musicDrop` silence beats, and mechanical clock-ticks (`clockTick` / `clockTickAfter`).
  - Close-mic studio EQ, vocal presence, compression, and **-16.0 LUFS** broadcast loudness mastering.
- **📝 Verbatim Word-Sync Captions**
  - Word-by-word active illumination synced via `faster-whisper` timestamps with `<hl>` gold keyword highlights.
- **🎬 Continuous-Motion SVG Scenes & Diagrams**
  - Punch-in cuts with accent flash, varied camera moves per scene (push, pull-back, pans, tilt), impact shake on sub-drops, breathing characters, sliding split panels, 3D kinetic chapter titles, pop-in diagrams, spinning takeaway badges and a pulsing CTA.
  - `2.05×` zoomed face hook (`0–3s`), continuous camera motion on every scene, `3.3s` eye blinks, flickering pendant lamps, animated concept diagrams (`balance_scale`, `orbit_crown`, `flow_steps`), and crisp hard cuts.
- **✅ Automated Post-Render QA**
  - Every render runs `qa_verify_mp4()` via `ffprobe`/`ffmpeg` + `numpy` to verify duration and guarantee **0 blank frames**.
- **📱 Daily Automated TikTok Publishing**
  - [`.github/workflows/daily-tiktok.yml`](.github/workflows/daily-tiktok.yml) runs daily at **14:00 UTC (9:00 AM EST)**, refreshes the OAuth token automatically, downloads the next unposted MP4 from your GitHub Release, publishes it with full title + body + hashtags, and commits `posted.json`.

---

## 🎨 Editorial Themes

Defined in [`engine/themes.py`](engine/themes.py) and configurable per-project or per-episode:

| Theme | Palette Mood | Primary Accent |
| --- | --- | --- |
| `pythonist_indigo` *(default)* | Deep night studio & warm ivory | `#D4943A` (Warm Gold) |
| `emerald_parchment` | Forest slate & parchment | `#CFA04E` (Antique Gold) |
| `obsidian_copper` | Charcoal obsidian & copper | `#D48453` (Burnished Copper) |
| `noir_crimson` | Black velvet & power red | `#C8334A` (Crimson) |

Every theme now fully recolors frames, borders, chips, diagrams and captions. Override per render with `--theme <name>`, or set `themeOverride` in `config.json` (also available in the dashboard Settings). Every reel also shows a thin accent **progress bar** at the top (`progressBar: false` to disable), and caption words get a subtle pop as they are spoken.

---

## 📁 Project Structure

```text
viralreel/
├── .github/workflows/
│   └── daily-tiktok.yml     # Daily 14:00 UTC TikTok publisher + manual dry-run trigger
├── setup.ps1                # One-command Windows installer
├── requirements.txt         # Python dependencies
├── config.json              # Global brand, resolution, TTS, theme & directory settings (paths relative to repo)
├── style-sheet.md           # 10/10 Full HD production standard & episode spec rules
├── posted.json              # Persistent queue state of published episode slugs
├── engine/
│   ├── render.py            # CLI entry point & post-render QA
│   ├── config.py            # Config loading & repo-relative path resolution
│   ├── toolchain.py         # FFmpeg / Node 22+ (PATH or fnm) / HyperFrames discovery
│   ├── doctor.py            # `python -m engine.doctor` environment check
│   ├── dashboard.py/.html   # `python -m engine.dashboard` local studio web app
│   ├── audio.py             # Chatterbox/Edge-TTS, Seed-VC, SFX, ambient bed & -16 LUFS mix
│   ├── composer.py          # HyperFrames HTML + GSAP timeline & word-sync caption builder
│   ├── scenes.py            # Procedural SVG characters, studio rooms & animated diagrams
│   └── themes.py            # Pluggable editorial color palettes
├── scripts/
│   ├── post_daily.py        # TikTok Content Posting API v2 publisher + token auto-refresh
│   └── get_tiktok_token.py  # Local OAuth2 PKCE helper (http://localhost:3455/callback/)
├── docs/                    # GitHub Pages (Terms, Privacy, TikTok verification, app icon)
├── episodes/
│   └── <slug>/
│       ├── episode.json     # Declarative script, beats, visuals & TikTok metadata
│       ├── tiktok-caption.txt
│       └── <slug>.mp4       # Rendered output (gitignored; hosted in GitHub Releases)
├── projects/                # Generated HyperFrames build workspaces (gitignored)
├── Rawfootage/              # Raw voice recordings for cloning (gitignored)
├── voice/                   # Prepared 22s reference WAVs (gitignored)
└── tools/                   # External tools such as Seed-VC (gitignored)
```

---

## 🚀 Rendering Episodes Locally

### Prerequisites

- **Python 3.12+** (with `edge-tts`, `numpy`, `faster-whisper`, `chatterbox-tts` / PyTorch CUDA)
- **FFmpeg & FFprobe** on `PATH`
- **Node.js 22+** (via `fnm`; the engine finds it automatically even if your PATH node is older) + **HyperFrames CLI** (`hyperframes`)

All of the above are installed by `setup.ps1`.

### CLI Usage

```powershell
# 1. Full build: audio + HTML + TikTok kit + 1080x1920 MP4 + QA check
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json

# 2. Build audio, HTML & TikTok kit only (skip MP4 render)
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json --no-render

# 3. Rebuild HTML only using existing timeline.json & audio
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json --html-only

# 4. Skip GPU voice cloning (use clean Edge-TTS voice)
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json --no-vc

# 5. Register a new voice sample as the default Seed-VC reference
python -m engine.render --set-voice "Rawfootage/my-voice.m4a"

# 6. Swap a cloned voice onto an already-rendered MP4 (no video re-render)
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json --remux-voice

# 7. Re-render with a different look (reuses voice & timing)
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json --html-only --theme noir_crimson

# 8. Narrate with ElevenLabs (Brian voice)
python -m engine.render episodes/law-01-never-outshine-the-master/episode.json --tts elevenlabs --voice brian

# 9. List all episodes with render / posted status
python -m engine.render --list
```

---

## 🤖 Daily TikTok Automation (GitHub Actions)

[`.github/workflows/daily-tiktok.yml`](.github/workflows/daily-tiktok.yml) runs every day at **14:00 UTC (19:45 Nepal time)** and does the whole job in the cloud - your PC can be off:

1. Picks the next unposted episode from `posted.json` (`python scripts/post_daily.py --next`).
2. Renders it fresh: **ElevenLabs "Brian"** narration while free credits last, then automatically the free **Edge-TTS Brian** voice (whole episode, never mixed), CPU Whisper captions, HyperFrames 1080×1920 video, QA check.
3. Sends it to TikTok (**inbox** mode by default: the video arrives as a draft in your TikTok app - tap to publish), adds the required "Voice: ElevenLabs" credit when ElevenLabs was used, and commits `posted.json`.
4. Keeps the MP4 as a downloadable workflow artifact for 14 days.

**Repository secrets** (*Settings → Secrets and variables → Actions*): `ELEVENLABS_API_KEY`, `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`, `TIKTOK_ACCESS_TOKEN`, `GH_SECRETS_PAT` (lets the job save the rotated TikTok refresh token).
**Optional variables:** `TIKTOK_MODE` (`inbox` default, `direct` once TikTok approves your app audit), `TIKTOK_PRIVACY_LEVEL`.

**Test without posting:** *Actions → Daily TikTok Post → Run workflow* with *dry_run* ticked (renders the episode, skips TikTok). ElevenLabs audio is cached between runs, so the real post afterwards costs no extra credits.

**Season 2** started 2026-12-13 from Law 1; Season 1 history is kept under `archived_season_1` in `posted.json`.

---

## 📜 Production Standard

See [`style-sheet.md`](style-sheet.md) for the full **10/10 Full HD Modular English Reel** specification (target `< 70s` duration, verbatim captions, opening hook framing, and closing CTA rules).
