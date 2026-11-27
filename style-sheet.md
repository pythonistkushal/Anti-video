# Pythonist — 10/10 Full HD Modular English Reel System

> Production standard applied to **all 48 Laws of Power** (Laws 1–48) and any future `◆ Pythonist` series.

---

## 1. 10/10 Production Standard (Built into `engine/`)

| Pillar | Enforced Specification |
| --- | --- |
| **Resolution & Codecs** | **`1080 × 1920`** (9:16 Full HD), `30 fps`, H.264 + AAC 48 kHz stereo |
| **Target Duration** | **Strictly `< 70 seconds`** (typically `60–68 s`) |
| **Voice Engine** | **Chatterbox TTS** natural expressive studio narrator (`ttsEngine: "chatterbox"`, `voiceCloneRef: ""`) with per-beat `delivery` (`hook`, `intimate`, `warm`, `excited`, `tense`, `whisper`, `reveal`, `thesis`) |
| **Audio Design** | Close-mic studio EQ + vocal compression (`-16.0 LUFS`), dynamic ambient tension bed, `sub_drop` / `tension_swell` / `chime` SFX, `musicDrop: true` silence drops, and **soft mechanical clock-ticks** (`clockTick: true` / `clockTickAfter: true`) under silence beats |
| **Verbatim Captions** | On-screen text MUST match voiceover **word for word** (no paraphrasing/condensing), split into 1–2 crisp `chunks` per beat with **word-by-word active illumination** synced via `faster-whisper` GPU timestamps + gold `<hl>` keyword highlights |
| **Stronger Opening (`0–3s`)** | Opens zoomed `2.05×` on lead character's face (`zoomHook: true`) with larger hero hook readable `< 0.25s`, then pulls back smoothly to the full night studio |
| **Continuous Motion** | Slow `5%` push-in on EVERY scene, eye blinks every `3.3s`, night lamp glow flicker, animated concept diagrams (`balance_scale` beam rock, `orbit_crown` rotation, `flow_steps` float), zero static shots `> 2s` |
| **Zero Blank Frames / Ghosting** | Crisp hard cuts between scenes, dark `#root` base, zero fade-through-cream, zero watermark ghosting |
| **Tightened Ending + CTA** | Takeaway intro visible immediately at scene start, 3 rules appear **`0.70s` apart (`< 1s`)**, closing quote verbatim + **`Follow for Law N+1`** pill + `◆ Pythonist · LAW NN` |
| **Episode Folder Layout** | Every episode lives in `d:\viralreel\episodes\<slug>\` containing `episode.json`, `<slug>.mp4`, and `tiktok-caption.txt` |

---

## 2. CLI Usage

```powershell
# Render any episode at 10/10 Full HD (auto-runs QA check: duration + 0 blank frames)
python -m engine.render episodes/<slug>/episode.json
```
