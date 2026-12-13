"""
HyperFrames 10/10 Full HD (1080x1920) HTML/CSS/GSAP Composition Generator.
Applies the full 10/10 standard to EVERY episode (Laws 1–48 and any content type):
  - Native 1080x1920 @ 30fps layout
  - Zoomed-in 0–3s opening hook on lead character's face + hero hook readable < 0.25s
  - Continuous motion on EVERY scene (5% push-in, 3.3s eye blinks, night lamp flicker,
    animated diagrams, head sway — zero static shots > 2s)
  - Word-by-word active caption highlighting synced via Whisper word timestamps
  - Clean hard cuts (zero blank cream frames, zero watermark ghosting)
  - Tightened takeaway card (3 rules appear 0.70s apart < 1s) + "Follow for Law N+1" CTA
"""

import html
import math
import re
from pathlib import Path

from .scenes import render_diagram_svg, render_room_scene
from .themes import get_theme


def _tokenize_line(line: str) -> list[tuple[str, bool]]:
    tokens = []
    for part in re.split(r"(<hl>.*?</hl>)", line):
        if not part:
            continue
        is_hl = part.startswith("<hl>") and part.endswith("</hl>")
        text = part[4:-5] if is_hl else part
        for w in text.split():
            tokens.append((w, is_hl))
    return tokens


def _align_words(script_words: list[str], whisper_words: list, speech_dur: float) -> list[tuple[float, float]]:
    n = len(script_words)
    if n == 0:
        return []
    if not whisper_words:
        step = speech_dur / n
        return [(round(i * step, 3), round((i + 1) * step, 3)) for i in range(n)]

    w_start = max(0.0, float(whisper_words[0][0]))
    m = len(whisper_words)
    out = []
    for i in range(n):
        pos = (i / max(1, n - 1)) * (m - 1) if n > 1 else 0.0
        lo = int(math.floor(pos))
        hi = min(m - 1, lo + 1)
        frac = pos - lo
        t0 = float(whisper_words[lo][0]) * (1.0 - frac) + float(whisper_words[hi][0]) * frac
        t1 = float(whisper_words[lo][1]) * (1.0 - frac) + float(whisper_words[hi][1]) * frac
        if i == 0:
            t0 = min(t0, w_start)
        out.append([max(0.0, round(t0, 3)), min(speech_dur, round(max(t1, t0 + 0.08), 3))])

    for i in range(1, n):
        if out[i][0] < out[i - 1][0] + 0.04:
            out[i][0] = round(min(speech_dur - 0.05, out[i - 1][0] + 0.06), 3)
        out[i][1] = round(max(out[i][1], out[i][0] + 0.08), 3)
    return [(a, b) for a, b in out]


def _add_blinks(gsap_calls: list[str], sid: str, s_start: float, s_dur: float) -> None:
    t = s_start + 1.4
    while t < s_start + s_dur - 0.35:
        gsap_calls.append(
            f'tl.to("#{sid} .anim-eyes", {{ scaleY: 0.08, transformOrigin: "center center", duration: 0.08, yoyo: true, repeat: 1, ease: "power1.inOut" }}, {round(t, 3)});'
        )
        t += 3.3


# Varied camera moves so consecutive scenes never feel the same (from, to).
# Every move keeps scale >= 1.06 so pans never reveal the frame edge.
CAMERA_MOVES = [
    ("{ scale: 1.06, x: 0, y: 0 }", "{ scale: 1.17, x: 0, y: -22 }"),          # slow push-in
    ("{ scale: 1.18, x: 26, y: -14 }", "{ scale: 1.07, x: -6, y: 0 }"),        # pull-back reveal
    ("{ scale: 1.11, x: -34, y: 0 }", "{ scale: 1.13, x: 34, y: -8 }"),        # pan right
    ("{ scale: 1.11, x: 34, y: -8 }", "{ scale: 1.13, x: -34, y: 0 }"),        # pan left
    ("{ scale: 1.09, x: 0, y: 30 }", "{ scale: 1.15, x: 0, y: -30 }"),         # tilt up
]


def _camera_move(gsap_calls: list[str], target: str, idx: int, s_start: float, s_dur: float) -> None:
    frm, to = CAMERA_MOVES[idx % len(CAMERA_MOVES)]
    to = to[:-1] + f', duration: {s_dur}, ease: "sine.inOut" }}'
    gsap_calls.append(f'tl.fromTo("{target}", {frm}, {to}, {s_start});')


def _scene_cut(gsap_calls: list[str], sid: str, s_start: float, has_shake: bool) -> None:
    """Punch-in cut + accent flash on every scene change; impact shake on sub-drops."""
    gsap_calls.append(f'tl.fromTo("#{sid}", {{ scale: 1.09 }}, {{ scale: 1, duration: 0.45, ease: "expo.out" }}, {s_start});')
    gsap_calls.append(f'tl.fromTo("#py_flash", {{ opacity: 0.26 }}, {{ opacity: 0, duration: 0.28, ease: "power2.out", immediateRender: false }}, {s_start});')
    if has_shake:
        _shake(gsap_calls, f"#{sid}", s_start)


def _shake(gsap_calls: list[str], target: str, t: float) -> None:
    gsap_calls.append(
        f'tl.to("{target}", {{ keyframes: {{ x: [0, -14, 12, -8, 5, -2, 0], y: [0, 8, -7, 5, -3, 1, 0] }}, duration: 0.5, ease: "none" }}, {round(t, 3)});'
    )


def _breathe(gsap_calls: list[str], sid: str, s_start: float, s_dur: float) -> None:
    gsap_calls.append(
        f'tl.to("#{sid} .anim-char", {{ scaleY: "+=0.018", y: "-=4", transformOrigin: "50% 100%", duration: 1.5, yoyo: true, repeat: {max(1, int(s_dur / 1.5))}, ease: "sine.inOut" }}, {s_start});'
    )


def build_composition_html(spec: dict, manifest: dict, cfg: dict, proj_dir: Path) -> Path:
    w = int(spec.get("width") or cfg.get("width", 1080))
    h = int(spec.get("height") or cfg.get("height", 1920))
    total_dur = manifest["totalDuration"]
    brand = (spec.get("brand") if "brand" in spec else cfg.get("brand", "Pythonist")).strip()
    brand_mark = spec.get("brandMark") or cfg.get("brandMark", "◆")
    theme = get_theme(spec.get("theme") or cfg.get("theme", "pythonist_indigo"))

    scene_blocks = []
    caption_blocks = []
    gsap_calls = []

    for sc_idx, sc in enumerate(manifest["scenes"]):
        sid = sc["id"]
        s_start = sc["start"]
        s_dur = sc["duration"]
        arch = sc["archetype"]
        sub_drop = sc.get("sfx") == "sub_drop" or any(b.get("sfx") == "sub_drop" for b in sc.get("beats", []))
        if sc_idx > 0:
            _scene_cut(gsap_calls, sid, s_start, sub_drop)
        elif sub_drop:
            _shake(gsap_calls, f"#{sid}", s_start + 0.05)

        wm_html = ""
        if brand:
            wm_cls = "py-wm--dark" if arch == "night" else ("py-wm--indigo" if arch in ("chapter", "diagram") else "py-wm--light")
            wm_html = f'<div class="py-wm {wm_cls}" data-layout-ignore="true"><span class="py-wm-dot">{html.escape(brand_mark)}</span> {html.escape(brand)}</div>'

        if arch == "night":
            art_svg = render_room_scene(sc["visual"], theme, 720, 1280)
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-night" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-cam" id="{sid}_cam" data-layout-allow-overflow="true">{art_svg}</div>
              <div class="py-night-vignette"></div>
              {wm_html}
            </section>
            """)
            # Zoomed-in 0–3s opening on character's face -> smooth pullback -> continuous 5% push-in
            if sc_idx == 0 and sc.get("zoomHook", True):
                gsap_calls.append(f'tl.set("#{sid}_cam", {{ transformOrigin: "46% 43%", scale: 2.05, y: 40 }}, {s_start});')
                pull_dur = min(3.1, max(1.8, s_dur * 0.42))
                gsap_calls.append(f'tl.to("#{sid}_cam", {{ scale: 1.02, y: 0, duration: {round(pull_dur, 2)}, ease: "power2.inOut" }}, {round(s_start + 0.35, 2)});')
                rem_start = round(s_start + 0.35 + pull_dur, 2)
                if s_start + s_dur - rem_start > 0.4:
                    gsap_calls.append(f'tl.to("#{sid}_cam", {{ scale: 1.07, y: -14, duration: {round(s_start + s_dur - rem_start, 3)}, ease: "none" }}, {rem_start});')
            else:
                _camera_move(gsap_calls, f"#{sid}_cam", sc_idx, s_start, s_dur)

            # Organic lamp glow flicker
            t_fl = s_start + 0.2
            flickers = [0.46, 0.62, 0.50, 0.65, 0.44, 0.60, 0.52, 0.64]
            fi = 0
            while t_fl < s_start + s_dur - 0.3:
                v = flickers[fi % len(flickers)]
                gsap_calls.append(f'tl.to("#{sid} .anim-lamp-cone", {{ opacity: {v}, duration: 0.55, ease: "sine.inOut" }}, {round(t_fl, 2)});')
                gsap_calls.append(f'tl.to("#{sid} .anim-lamp-bulb", {{ opacity: {min(1.0, round(v + 0.34, 2))}, duration: 0.55, ease: "sine.inOut" }}, {round(t_fl, 2)});')
                t_fl += 0.95
                fi += 1
            _add_blinks(gsap_calls, sid, s_start, s_dur)
            _breathe(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(f'tl.to("#{sid} .anim-head", {{ rotation: 2.0, transformOrigin: "center bottom", duration: 2.0, yoyo: true, repeat: {max(1, int(s_dur / 2.0))}, ease: "sine.inOut" }}, {s_start});')

        elif arch == "day":
            art_svg = render_room_scene(sc["visual"], theme, 720, 1280)
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-day" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-day-frame">
                <div class="py-cam" id="{sid}_cam" data-layout-allow-overflow="true">{art_svg}</div>
              </div>
              {wm_html}
            </section>
            """)
            # Continuous 5% push-in on every daylight scene
            _camera_move(gsap_calls, f"#{sid}_cam", sc_idx, s_start, s_dur)
            _breathe(gsap_calls, sid, s_start, s_dur)
            _add_blinks(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(f'tl.to("#{sid} .anim-head", {{ rotation: 1.8, transformOrigin: "center bottom", duration: 2.1, yoyo: true, repeat: {max(1, int(s_dur / 2.1))}, ease: "sine.inOut" }}, {s_start});')

        elif arch == "split":
            top_svg = render_room_scene({"room": "split_panel", **sc["visualTop"]}, theme, 656, 380)
            bot_svg = render_room_scene({"room": "split_panel", **sc["visualBottom"]}, theme, 656, 380)
            active = sc.get("activePanel", "top")
            top_cls = "py-split-panel--active" if active == "top" else "py-split-panel--dim"
            bot_cls = "py-split-panel--active" if active == "bottom" else "py-split-panel--dim"
            lbl_top = html.escape(sc.get("labelTop", ""))
            lbl_bot = html.escape(sc.get("labelBottom", ""))
            chip_top = f'<div class="py-panel-chip">{lbl_top}</div>' if lbl_top else ""
            chip_bot = f'<div class="py-panel-chip">{lbl_bot}</div>' if lbl_bot else ""
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-split" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              {wm_html}
              <div class="py-split-panel {top_cls}" id="{sid}_top">{chip_top}<div class="py-cam" id="{sid}_top_cam" data-layout-allow-overflow="true">{top_svg}</div></div>
              <div class="py-split-panel {bot_cls}" id="{sid}_bot">{chip_bot}<div class="py-cam" id="{sid}_bot_cam" data-layout-allow-overflow="true">{bot_svg}</div></div>
            </section>
            """)
            active_cam = f"#{sid}_top_cam" if active == "top" else f"#{sid}_bot_cam"
            _camera_move(gsap_calls, active_cam, sc_idx, s_start, s_dur)
            _breathe(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(f'tl.fromTo("#{sid}_top", {{ x: -90 }}, {{ x: 0, duration: 0.5, ease: "expo.out" }}, {s_start});')
            gsap_calls.append(f'tl.fromTo("#{sid}_bot", {{ x: 90 }}, {{ x: 0, duration: 0.5, ease: "expo.out" }}, {round(s_start + 0.06, 3)});')
            _add_blinks(gsap_calls, sid, s_start, s_dur)
            gsap_calls.append(f'tl.to("#{sid} .anim-head", {{ rotation: 1.8, transformOrigin: "center bottom", duration: 1.8, yoyo: true, repeat: {max(1, int(s_dur / 1.8))}, ease: "sine.inOut" }}, {s_start});')

        elif arch == "chapter":
            # Crisp instant cut into Deep Indigo (no fade over cream -> zero blank flashes!)
            eyebrow = html.escape(sc.get("eyebrow", ""))
            title = html.escape(sc.get("title", ""))
            subtitle = html.escape(sc.get("subtitle", ""))
            source = html.escape(sc.get("source", ""))
            author = html.escape(sc.get("author", ""))
            sub_html = f'<div class="py-chapter-sub">{subtitle}</div>' if subtitle else ""
            title_html = " ".join(f'<span class="py-tw" id="{sid}_tw{i}">{w}</span>' for i, w in enumerate(title.split()))
            for i in range(len(title.split())):
                gsap_calls.append(f'tl.fromTo("#{sid}_tw{i}", {{ opacity: 0.12, y: 70, rotationX: -70 }}, {{ opacity: 1, y: 0, rotationX: 0, duration: 0.55, ease: "back.out(1.7)" }}, {round(s_start + 0.12 + i * 0.09, 3)});')
            gsap_calls.append(f'tl.fromTo("#{sid} .py-diamond-rule", {{ scaleX: 0.1 }}, {{ scaleX: 1, duration: 0.6, ease: "expo.out", stagger: 0.12 }}, {s_start});')
            gsap_calls.append(f'tl.fromTo("#{sid} .py-eyebrow", {{ scale: 1.35, opacity: 0.3 }}, {{ scale: 1, opacity: 1, duration: 0.7, ease: "expo.out" }}, {s_start});')
            src_html = f'<div class="py-chapter-source">{source}</div>' if source else ""
            auth_html = f'<div class="py-chapter-author">{author}</div>' if author else ""
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-dark" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-arch-frame"></div>
              {wm_html}
              <div class="py-chapter-card" id="{sid}_card">
                <div class="py-diamond-rule"><span>{html.escape(brand_mark)}</span></div>
                <div class="py-eyebrow">{eyebrow}</div>
                <h1 class="py-chapter-title">{title_html}</h1>
                {sub_html}
                <div class="py-diamond-rule"><span>{html.escape(brand_mark)}</span></div>
                {src_html}
                {auth_html}
              </div>
            </section>
            """)
            gsap_calls.append(f'tl.fromTo("#{sid}_card", {{ scale: 0.98 }}, {{ scale: 1.05, duration: {s_dur}, ease: "none" }}, {s_start});')

        elif arch == "diagram":
            meta = html.escape(sc.get("topMeta", ""))
            dtype = sc.get("diagramType", "orbit_crown")
            diag_svg = render_diagram_svg(dtype, theme, f"{sid}_svg")
            callout_html = []
            for ci, text in enumerate(sc.get("callouts", []), start=1):
                callout_html.append(
                    f'<div class="py-callout-card" id="{sid}_c{ci}">'
                    f'<span class="py-callout-mark">{ci:02d}</span>'
                    f'<span>{html.escape(text)}</span>'
                    f'</div>'
                )
                ox = -24 if ci % 2 == 1 else 24
                gsap_calls.append(f'tl.fromTo("#{sid}_c{ci}", {{ opacity: 0.25, x: {ox} }}, {{ opacity: 1, x: 0, duration: 0.45, ease: "power2.out" }}, {round(s_start + (ci - 1) * 0.38, 3)});')
            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-dark" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-arch-frame"></div>
              {wm_html}
              <div class="py-top-meta" data-layout-ignore="true">{meta}</div>
              <div class="py-diagram-wrap" id="{sid}_wrap">
                {diag_svg}
                <div class="py-callout-stack">{"".join(callout_html)}</div>
              </div>
            </section>
            """)
            gsap_calls.append(f'tl.fromTo("#{sid}_wrap", {{ scale: 1.0 }}, {{ scale: 1.05, duration: {s_dur}, ease: "none" }}, {s_start});')
            gsap_calls.append(f'tl.fromTo("#{sid}_svg", {{ scale: 0.72, rotation: -6, opacity: 0.35 }}, {{ scale: 1, rotation: 0, opacity: 1, duration: 0.7, ease: "back.out(1.6)" }}, {s_start});')
            if dtype == "balance_scale":
                gsap_calls.append(f'tl.fromTo("#{sid} .anim-diag-beam", {{ rotation: -3.2 }}, {{ rotation: 3.2, duration: 2.2, yoyo: true, repeat: {max(1, int(s_dur / 2.2))}, ease: "sine.inOut" }}, {s_start});')
            elif dtype == "orbit_crown":
                gsap_calls.append(f'tl.to("#{sid} .anim-diag-orbit", {{ rotation: 24, duration: {s_dur}, ease: "none" }}, {s_start});')
            else:
                gsap_calls.append(f'tl.to("#{sid} .anim-diag-flow", {{ y: -8, duration: 1.8, yoyo: true, repeat: {max(1, int(s_dur / 1.8))}, ease: "sine.inOut" }}, {s_start});')

        elif arch == "takeaway":
            # Zero blank cream frames + 3 rules appear 0.70s apart (<1s) + verbatim word-by-word highlight + Follow CTA
            beats = sc["beats"]
            intro_b = next((b for b in beats if b.get("revealStep") == 0 or b.get("role") == "intro"), beats[0])
            rule_bs = [b for b in beats if (isinstance(b.get("revealStep"), int) and b["revealStep"] >= 1) or str(b.get("role", "")).startswith("rule")]
            th_b = next((b for b in beats if b.get("revealStep") == "thesis" or b.get("role") == "thesis"), beats[-1])

            def _word_spans(text: str, prefix: str, b_obj: dict) -> str:
                clean = re.sub(r"<br\s*/?>", " ", text)
                words = clean.split()
                timings = _align_words(words, b_obj.get("whisperWords", []), b_obj["speechDuration"])
                spans = []
                for wi, (w_txt, (wt0, _)) in enumerate(zip(words, timings)):
                    wid = f"{prefix}_w{wi}"
                    spans.append(f'<span id="{wid}" class="py-tk-word">{html.escape(w_txt)}</span>')
                    gsap_calls.append(f'tl.to("#{wid}", {{ color: "{theme["ink"]}", opacity: 1, duration: 0.08 }}, {round(b_obj["start"] + wt0, 3)});')
                return " ".join(spans)

            intro_text = intro_b.get("text") or intro_b["tts"]
            intro_spans = _word_spans(intro_text, f"{sid}_intro", intro_b)

            takeaway_items = sc.get("takeaways", [])
            items_html = []
            for ti in range(len(rule_bs)):
                rb = rule_bs[ti]
                num = str(takeaway_items[ti]["num"]) if ti < len(takeaway_items) else str(ti + 1)
                r_text = rb.get("text") or (takeaway_items[ti]["text"] if ti < len(takeaway_items) else rb["tts"])
                r_spans = _word_spans(r_text, f"{sid}_r{ti+1}", rb)
                items_html.append(
                    f'<li class="py-takeaway-item" id="{sid}_item{ti+1}">'
                    f'<span class="py-sq-badge">{html.escape(num)}</span>'
                    f'<span>{r_spans}</span>'
                    f'</li>'
                )

            th_text = th_b.get("text") or sc.get("thesis") or th_b["tts"]
            th_spans = _word_spans(th_text, f"{sid}_th", th_b)
            signoff = html.escape(sc.get("signoff", brand))
            follow_cta = sc.get("followCta", "").strip()
            cta_html = f'<div class="py-follow-cta" id="{sid}_cta">{html.escape(follow_cta)}</div>' if follow_cta else ""

            scene_blocks.append(f"""
            <section id="{sid}" class="clip py-scene py-takeaway" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
              <div class="py-ivory-border"></div>
              {wm_html}
              <div class="py-tk-stage" id="{sid}_stage">
                <div class="py-tk-intro" id="{sid}_intro">{intro_spans}</div>
                <ol class="py-takeaway-list" id="{sid}_list">
                  {"".join(items_html)}
                </ol>
                <div class="py-thesis-block" id="{sid}_thesis">
                  <p class="py-thesis">{th_spans}</p>
                  {cta_html}
                  <div class="py-signoff"><span class="py-wm-dot">{html.escape(brand_mark)}</span> {signoff}</div>
                </div>
              </div>
            </section>
            """)
            # Continuous 5% push-in on takeaway stage — ZERO blank frames!
            gsap_calls.append(f'tl.fromTo("#{sid}_stage", {{ scale: 1.0 }}, {{ scale: 1.048, duration: {s_dur}, ease: "none" }}, {s_start});')
            # Rules appear 0.70s apart (< 1s!) immediately from s_start + 0.15s
            for ti, rb in enumerate(rule_bs, start=1):
                gsap_calls.append(f'tl.fromTo("#{sid}_item{ti}", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }}, {round(s_start + 0.15 + (ti - 1) * 0.70, 3)});')
                gsap_calls.append(f'tl.fromTo("#{sid}_item{ti} .py-sq-badge", {{ scale: 0, rotation: -140 }}, {{ scale: 1, rotation: 0, duration: 0.5, ease: "back.out(2.2)" }}, {round(s_start + 0.15 + (ti - 1) * 0.70, 3)});')
                gsap_calls.append(f'tl.to("#{sid}_item{ti} .py-sq-badge", {{ scale: 1.22, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out" }}, {rb["start"]});')
                gsap_calls.append(f'tl.to("#{sid}_item{ti}", {{ x: 10, duration: 0.20, ease: "power2.out" }}, {rb["start"]});')
                next_t = rule_bs[ti]["start"] if ti < len(rule_bs) else th_b["start"]
                gsap_calls.append(f'tl.to("#{sid}_item{ti}", {{ x: 0, duration: 0.20 }}, {next_t});')

            gsap_calls.append(f'tl.set("#{sid}_thesis", {{ opacity: 0, y: 20 }}, {s_start});')
            gsap_calls.append(f'tl.to(["#{sid}_intro", "#{sid}_list"], {{ opacity: 0.45, duration: 0.40, ease: "power2.out" }}, {th_b["start"]});')
            gsap_calls.append(f'tl.to("#{sid}_thesis", {{ opacity: 1, y: 0, duration: 0.45, ease: "power2.out" }}, {th_b["start"]});')
            if follow_cta:
                gsap_calls.append(f'tl.fromTo("#{sid}_cta", {{ scale: 0.92, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.35, ease: "back.out(1.6)" }}, {round(th_b["start"] + 0.50, 3)});')
                pulses = max(1, int((s_start + s_dur - th_b["start"] - 0.9) / 0.9))
                gsap_calls.append(f'tl.to("#{sid}_cta", {{ scale: 1.07, duration: 0.45, yoyo: true, repeat: {pulses}, ease: "sine.inOut" }}, {round(th_b["start"] + 0.9, 3)});')
            continue

        # Word-by-word active captions for Scenes 1..N-1 (supports `chunks` or `lines`)
        for b in sc["beats"]:
            chunks = b.get("chunks")
            if not chunks:
                lns = b.get("lines") or []
                if not lns:
                    continue
                chunks = [lns]

            chunk_tokens = []
            flat_words = []
            for ch in chunks:
                ch_lines = [_tokenize_line(ln) for ln in ch]
                chunk_tokens.append(ch_lines)
                for ln_toks in ch_lines:
                    for w_txt, _ in ln_toks:
                        flat_words.append(w_txt)

            timings = _align_words(flat_words, b.get("whisperWords", []), b["speechDuration"])
            word_cursor = 0

            for ci, ch_lines in enumerate(chunk_tokens):
                n_w = sum(len(ln) for ln in ch_lines)
                ch_timings = timings[word_cursor:word_cursor + n_w]
                word_cursor += n_w

                is_opening_hook = (b["index"] == 1 and ci == 0)
                if is_opening_hook:
                    c_start = 0.05
                elif ci == 0:
                    c_start = b["start"]
                else:
                    c_start = round(b["start"] + ch_timings[0][0], 3)

                if ci < len(chunk_tokens) - 1:
                    c_end = round(b["start"] + timings[word_cursor][0], 3)
                else:
                    c_end = round(b["start"] + b["speechDuration"] + min(0.18, b["duration"] - b["speechDuration"]), 3)
                c_dur = round(max(0.35, c_end - c_start), 3)

                cid = f"cap_{b['index']:02d}_{ci}"
                hero_cls = " py-cap-hero" if is_opening_hook else ""

                line_htmls = []
                local_w = 0
                for ln_toks in ch_lines:
                    span_parts = []
                    for w_txt, is_hl in ln_toks:
                        wid = f"{cid}_w{local_w}"
                        hl_cls = " py-w-hl" if is_hl else ""
                        span_parts.append(f'<span id="{wid}" class="py-w{hl_cls}">{html.escape(w_txt)}</span>')
                        wt0 = round(b["start"] + ch_timings[local_w][0], 3)
                        target_color = theme["accent_glow"] if is_hl else "#FFFFFF"
                        t_on = max(c_start, wt0)
                        glow = f', textShadow: "0 0 18px rgba({theme["accent_rgb"]}, 0.6)"' if is_hl else ""
                        gsap_calls.append(f'tl.to("#{wid}", {{ opacity: 1, color: "{target_color}"{glow}, y: 0, scale: {1.10 if is_hl else 1.05}, duration: 0.08, ease: "power1.out" }}, {t_on});')
                        gsap_calls.append(f'tl.to("#{wid}", {{ scale: 1, duration: 0.16, ease: "power2.out" }}, {round(t_on + 0.10, 3)});')
                        local_w += 1
                    line_htmls.append(f'<div class="py-cap-line{hero_cls}">{" ".join(span_parts)}</div>')

                caption_blocks.append(f"""
                <div id="{cid}" class="clip py-cap-wrap{hero_cls}" data-start="{c_start}" data-duration="{c_dur}" data-track-index="1">
                  {"".join(line_htmls)}
                </div>
                """)
                if is_opening_hook:
                    gsap_calls.append(f'tl.fromTo("#{cid}", {{ opacity: 0.85, y: 6, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.2, ease: "back.out(2)" }}, {c_start});')
                else:
                    gsap_calls.append(f'tl.fromTo("#{cid}", {{ opacity: 0, y: 36, scale: 0.86 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.3, ease: "back.out(2.2)" }}, {c_start});')

    progress_html = ""
    if cfg.get("progressBar", True) and spec.get("progressBar", True):
        progress_html = '<div class="py-progress" data-layout-ignore="true"><div class="py-progress-fill" id="py_progress_fill"></div></div>'
        gsap_calls.append(f'tl.fromTo("#py_progress_fill", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {total_dur}, ease: "none" }}, 0);')

    html_content = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={w}, height={h}" />
    <title>{html.escape(brand)} — {html.escape(spec.get('title', spec['slug']))}</title>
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
        --py-accent-rgb: {theme['accent_rgb']};
        --py-dark-rgb: {theme['dark_rgb']};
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
        background: var(--py-sand); border: 2px solid rgba(var(--py-dark-rgb), 0.10);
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
        box-shadow: 0 18px 40px rgba(var(--py-dark-rgb), 0.15);
      }}
      .py-panel-chip {{
        position: absolute; top: 21px; left: 24px; z-index: 6;
        background: rgba(var(--py-dark-rgb), 0.90); color: var(--py-cream);
        font-family: var(--font-sans); font-size: 22px; font-weight: 700;
        letter-spacing: 0.12em; text-transform: uppercase;
        padding: 8px 20px; border-radius: 9px; border: 1.5px solid rgba(var(--py-accent-rgb), 0.5);
      }}

      .py-dark {{
        background: radial-gradient(circle at 50% 42%, var(--py-dark) 0%, var(--py-dark-deep) 100%);
        color: var(--py-cream); display: flex; flex-direction: column;
        justify-content: center; align-items: center; text-align: center;
        padding: 150px 84px 210px;
      }}
      .py-arch-frame {{
        position: absolute; inset: 50px; border: 1.5px solid rgba(var(--py-accent-rgb), 0.26);
        border-radius: 20px; pointer-events: none;
      }}
      .py-chapter-card {{ display: flex; flex-direction: column; align-items: center; }}
      .py-diamond-rule {{
        display: flex; align-items: center; width: 372px; gap: 18px;
        margin: 22px auto; color: var(--py-accent); font-size: 20px;
      }}
      .py-diamond-rule::before, .py-diamond-rule::after {{
        content: ""; flex: 1; height: 2px; background: rgba(var(--py-accent-rgb), 0.65);
      }}
      .py-eyebrow {{
        font-family: var(--font-sans); font-size: 28px; font-weight: 700;
        letter-spacing: 0.26em; text-transform: uppercase; color: var(--py-accent);
        margin-top: 6px;
      }}
      .py-chapter-title {{
        font-family: var(--font-display); font-size: 80px; font-weight: 700;
        line-height: 1.12; letter-spacing: 0.02em; text-transform: uppercase;
        color: var(--py-cream); margin: 26px 0 14px;
      }}
      .py-chapter-sub {{
        font-family: var(--font-serif); font-style: italic; font-size: 34px;
        color: var(--py-accent-glow); margin-bottom: 12px;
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
        letter-spacing: 0.18em; text-transform: uppercase; color: rgba(var(--py-accent-rgb), 0.85);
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

      .py-takeaway {{
        background: var(--py-ivory); color: var(--py-ink);
        display: flex; flex-direction: column; justify-content: center;
        align-items: center; padding: 210px 84px 190px;
      }}
      .py-ivory-border {{
        position: absolute; inset: 44px; border: 1.5px solid rgba(var(--py-dark-rgb), 0.12);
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
      .py-tk-word {{ display: inline; opacity: 0.45; color: var(--py-ink-muted); }}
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
        box-shadow: 0 12px 28px rgba(var(--py-dark-rgb), 0.22);
      }}
      .py-signoff {{
        margin-top: 30px; align-self: center; font-family: var(--font-sans);
        font-size: 25px; font-weight: 700; letter-spacing: 0.18em; color: var(--py-ink-muted);
      }}

      .py-wm {{
        position: absolute; top: 96px; left: 76px; z-index: 70;
        font-family: var(--font-sans); font-size: 27px; font-weight: 700;
        letter-spacing: 0.06em; padding: 10px 24px; border-radius: 12px;
        display: inline-flex; align-items: center; gap: 10px;
      }}
      .py-wm-dot {{ color: var(--py-accent); font-size: 20px; }}
      .py-wm--light {{ background: rgba(244, 239, 230, 0.90); color: var(--py-ink); border: 1.5px solid rgba(var(--py-dark-rgb), 0.14); }}
      .py-wm--dark {{ background: rgba(19, 25, 36, 0.78); color: var(--py-cream); border: 1.5px solid rgba(var(--py-accent-rgb), 0.38); }}
      .py-wm--indigo {{ background: transparent; padding: 0; color: var(--py-cream); }}

      .py-cap-wrap {{
        top: auto !important; height: auto !important;
        left: 52px; right: 52px; bottom: 268px; z-index: 80;
        display: flex; flex-direction: column; align-items: center;
        text-align: center; pointer-events: none;
      }}
      .py-cap-wrap.py-cap-hero {{ bottom: 340px; }}
      .py-cap-line {{
        display: inline-block; background: var(--py-pill-bg);
        border: 1.5px solid var(--py-pill-border); font-family: var(--font-sans);
        font-size: 40px; font-weight: 700; line-height: 1.32; letter-spacing: -0.01em;
        padding: 13px 30px; border-radius: 15px;
        box-shadow: 0 12px 32px rgba(12, 17, 25, 0.34);
      }}
      .py-cap-line.py-cap-hero {{
        font-size: 44px; padding: 15px 30px;
        border: 2px solid rgba(var(--py-accent-rgb), 0.60);
      }}
      .py-cap-line + .py-cap-line {{ margin-top: -5px; }}
      .py-w {{
        display: inline-block; transform-origin: center 70%; margin: 0 0.05em;
        color: rgba(246, 244, 239, 0.56);
        opacity: 0.72;
        transform: translateY(2px);
      }}
      .py-w.py-w-hl {{ color: rgba(var(--py-accent-rgb), 0.62); text-shadow: 0 0 0 rgba(var(--py-accent-rgb), 0); }}

      .py-tw {{ display: inline-block; transform-origin: 50% 100%; }}
      .py-chapter-title {{ perspective: 900px; }}
      .py-flash {{
        position: absolute; inset: 0; z-index: 85; pointer-events: none; opacity: 0;
        background: radial-gradient(circle at 50% 45%, rgba(255, 255, 255, 0.9), rgba(var(--py-accent-rgb), 0.5));
        mix-blend-mode: screen;
      }}
      .py-progress {{
        position: absolute; top: 0; left: 0; height: 9px; width: 100%; z-index: 90;
        background: rgba(255, 255, 255, 0.10);
      }}
      .py-progress-fill {{
        height: 100%; width: 100%; transform-origin: left center; transform: scaleX(0);
        background: linear-gradient(90deg, var(--py-accent), var(--py-accent-glow));
        box-shadow: 0 0 14px rgba(var(--py-accent-rgb), 0.7);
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
      {progress_html}
      <div class="py-flash" id="py_flash" data-layout-ignore="true"></div>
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
      tl.set("#py_flash", {{ opacity: 0 }}, 0);
      {chr(10).join("      " + c for c in gsap_calls)}
      tl.set("#root", {{}}, {total_dur});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""
    out_html = proj_dir / "index.html"
    out_html.write_text(html_content, encoding="utf-8")
    return out_html
