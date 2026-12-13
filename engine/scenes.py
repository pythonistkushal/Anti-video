"""
Modular Composable Editorial Vector Scene Builder (Pythonist Engine).
Works for ANY content genre — declare rooms, characters, props, and concept
diagrams directly from episode JSON without writing custom SVG code per video.
"""


def render_character(spec: dict, theme: dict, idx: int = 0) -> str:
    """Renders a modern editorial flat-vector character from a declarative JSON dict."""
    cx = float(spec.get("x", 360))
    cy = float(spec.get("y", 540))
    scale = float(spec.get("scale", 1.1))
    facing = int(spec.get("facing", 1))
    style = spec.get("style", "casual_sweater")  # casual_sweater | blazer_glasses | blazer_bun | hoodie
    expression = spec.get("expression", "neutral")  # neutral | happy | excited | worried | tense
    arm_pose = spec.get("pose", "rest")  # rest | typing | presenting | holding_tablet | folded
    uid = spec.get("id", f"char_{idx}")

    # Resolve theme color aliases or direct hex
    color_map = {
        "primary": (theme["primary_outfit"], theme["primary_outfit_dark"]),
        "secondary": (theme["secondary_outfit"], theme["secondary_outfit_dark"]),
        "tertiary": (theme["tertiary_outfit"], theme["tertiary_outfit_dark"]),
    }
    role_color = spec.get("outfitRole", "primary")
    default_o, default_od = color_map.get(role_color, (theme["primary_outfit"], theme["primary_outfit_dark"]))
    outfit = spec.get("outfit", default_o)
    outfit_dark = spec.get("outfitDark", default_od)
    collar = spec.get("collar", theme["ivory"])
    skin = spec.get("skin", "#C99670")
    skin_shadow = spec.get("skinShadow", "#AE7B57")
    hair = spec.get("hair", "#1F242D")
    accent = theme["accent"]

    if expression == "happy":
        brow_l, brow_r, mouth = "M-17,-18 Q-10,-23 -4,-18", "M4,-18 Q10,-23 17,-18", "M-10,13 Q0,22 10,13"
    elif expression == "worried":
        brow_l, brow_r, mouth = "M-18,-14 Q-11,-20 -4,-18", "M4,-18 Q11,-20 18,-14", "M-9,18 Q0,13 9,18"
    elif expression == "tense":
        brow_l, brow_r, mouth = "M-18,-18 L-4,-13", "M4,-13 L18,-18", "M-10,16 L10,16"
    elif expression == "excited":
        brow_l, brow_r, mouth = "M-17,-20 Q-10,-25 -4,-20", "M4,-20 Q10,-25 17,-20", "M-9,12 Q0,23 9,12 Z"
    else:
        brow_l, brow_r, mouth = "M-16,-17 Q-10,-19 -4,-17", "M4,-17 Q10,-19 16,-17", "M-8,15 Q0,17 8,15"

    hair_back_svg = ""
    accessory_svg = ""

    if style == "blazer_glasses":
        torso_detail = f"""
        <polygon points="-24,60 0,126 24,60" fill="{collar}"/>
        <polygon points="-5,74 5,74 7,124 0,134 -7,124" fill="{accent}"/>
        <polygon points="-24,60 -34,104 -14,126 0,126" fill="{outfit_dark}"/>
        <polygon points="24,60 34,104 14,126 0,126" fill="{outfit_dark}"/>
        """
        hair_svg = f"""
        <path d="M-29,-8 C-30,-30 -16,-42 4,-41 C24,-40 31,-26 29,-6 C23,-20 12,-25 -6,-23 C-18,-22 -24,-15 -29,-8 Z" fill="{hair}"/>
        <path d="M-29,-6 L-24,-14 L-23,-4 Z" fill="#A9B1BC"/>
        <path d="M29,-6 L24,-14 L23,-4 Z" fill="#A9B1BC"/>
        """
        accessory_svg = f"""
        <g stroke="{theme['dark_bg']}" stroke-width="2.4" fill="rgba(244,239,230,0.16)">
          <rect x="-22" y="-12" width="19" height="12" rx="3"/>
          <rect x="3" y="-12" width="19" height="12" rx="3"/>
          <line x1="-3" y1="-6" x2="3" y2="-6"/>
        </g>
        """
    elif style == "blazer_bun":
        hair_back_svg = f'<circle cx="-27" cy="10" r="15" fill="{hair}"/>'
        torso_detail = f"""
        <path d="M-20,60 Q0,88 20,60 Z" fill="{collar}"/>
        <path d="M-24,60 L-16,134 L0,116 L16,134 L24,60" fill="none" stroke="{outfit_dark}" stroke-width="4"/>
        <circle cx="-28" cy="10" r="3.5" fill="{theme['accent_glow']}"/>
        <circle cx="28" cy="10" r="3.5" fill="{theme['accent_glow']}"/>
        """
        hair_svg = f"""
        <path d="M-29,-2 C-31,-28 -16,-42 2,-42 C22,-42 30,-26 29,-2 C22,-18 10,-25 -4,-23 C-18,-21 -24,-12 -29,-2 Z" fill="{hair}"/>
        """
    elif style == "hoodie":
        torso_detail = f"""
        <path d="M-26,60 Q0,92 26,60" fill="none" stroke="{outfit_dark}" stroke-width="7" stroke-linecap="round"/>
        <line x1="-10" y1="80" x2="-10" y2="116" stroke="{collar}" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="10" y1="80" x2="10" y2="116" stroke="{collar}" stroke-width="2.6" stroke-linecap="round"/>
        """
        hair_svg = f"""
        <path d="M-29,-6 C-33,-26 -20,-44 2,-43 C18,-42 32,-32 30,-8 C24,-19 14,-27 -2,-25 C-14,-24 -22,-16 -29,-6 Z" fill="{hair}"/>
        """
    else:  # casual_sweater
        torso_detail = f"""
        <polygon points="-18,58 0,88 18,58" fill="{collar}"/>
        <path d="M-20,58 L0,90 L20,58" fill="none" stroke="{outfit_dark}" stroke-width="3.5"/>
        <line x1="0" y1="90" x2="0" y2="230" stroke="{outfit_dark}" stroke-width="2" opacity="0.35"/>
        """
        hair_svg = f"""
        <path d="M-29,-6 C-33,-26 -20,-44 2,-43 C18,-42 32,-32 30,-8 C24,-19 14,-27 -2,-25 C-14,-24 -22,-16 -29,-6 Z" fill="{hair}"/>
        <path d="M-16,-36 Q2,-45 18,-34" stroke="#3B4554" stroke-width="2.5" fill="none" opacity="0.55" stroke-linecap="round"/>
        """

    if arm_pose == "typing":
        arms = f"""
        <path d="M-52,92 Q-62,148 -24,166 L16,166" stroke="{outfit_dark}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <path d="M52,92 Q62,148 26,166 L-8,166" stroke="{outfit}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <ellipse cx="20" cy="166" rx="11" ry="8" fill="{skin}"/>
        <ellipse cx="-10" cy="166" rx="11" ry="8" fill="{skin}"/>
        """
    elif arm_pose == "presenting":
        arms = f"""
        <path d="M-52,92 Q-72,148 -46,192" stroke="{outfit_dark}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <path d="M52,92 Q90,98 118,56" stroke="{outfit}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <circle cx="122" cy="50" r="11" fill="{skin}"/>
        """
    elif arm_pose == "holding_tablet":
        arms = f"""
        <path d="M-52,92 Q-72,140 -36,158 L10,152" stroke="{outfit_dark}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <path d="M52,92 Q78,136 52,156 L22,152" stroke="{outfit}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <rect x="-18" y="94" width="122" height="84" rx="10" fill="{theme['dark_bg']}" stroke="{accent}" stroke-width="4"/>
        <rect x="-8" y="104" width="102" height="64" rx="5" fill="{theme['ivory']}"/>
        <line x1="6" y1="120" x2="72" y2="120" stroke="{theme['dark_bg']}" stroke-width="5" stroke-linecap="round"/>
        <path d="M8,154 L32,138 L54,146 L82,124" stroke="{theme['primary_outfit']}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="82" cy="124" r="5" fill="{accent}"/>
        <ellipse cx="14" cy="154" rx="11" ry="8" fill="{skin}"/>
        <ellipse cx="48" cy="154" rx="11" ry="8" fill="{skin}"/>
        """
    elif arm_pose == "folded":
        arms = f"""
        <path d="M-52,92 Q-68,136 -16,148 L36,144" stroke="{outfit_dark}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <path d="M52,92 Q68,136 16,152 L-34,146" stroke="{outfit}" stroke-width="23" stroke-linecap="round" fill="none"/>
        """
    else:
        arms = f"""
        <path d="M-52,92 Q-66,152 -52,208" stroke="{outfit_dark}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <path d="M52,92 Q66,152 52,208" stroke="{outfit}" stroke-width="23" stroke-linecap="round" fill="none"/>
        <circle cx="-52" cy="214" r="10" fill="{skin}"/>
        <circle cx="52" cy="214" r="10" fill="{skin}"/>
        """

    sx = scale * facing
    return f"""
    <g id="{uid}" class="anim-char" transform="translate({cx},{cy}) scale({sx},{scale})">
      <path d="M-60,234 L-54,90 C-54,66 -32,58 0,58 C32,58 54,66 54,90 L60,234 Z" fill="{outfit}"/>
      <path d="M-54,90 C-54,66 -32,58 -12,58 L-16,234 L-60,234 Z" fill="{outfit_dark}" opacity="0.38"/>
      {torso_detail}
      <rect x="-12" y="30" width="24" height="34" rx="10" fill="{skin_shadow}"/>
      <rect x="-10" y="26" width="20" height="30" rx="8" fill="{skin}"/>
      <g class="anim-head" transform="translate(0, 0)">
        {hair_back_svg}
        <ellipse cx="-29" cy="0" rx="5.5" ry="8.5" fill="{skin_shadow}"/>
        <ellipse cx="29" cy="0" rx="5.5" ry="8.5" fill="{skin}"/>
        <path d="M-28,-8 C-28,-28 -16,-36 0,-36 C16,-36 28,-28 28,-8 C28,14 16,32 0,34 C-16,32 -28,14 -28,-8 Z" fill="{skin}"/>
        <path d="M-28,-8 C-28,14 -16,32 0,34 L0,-36 C-16,-36 -28,-28 -28,-8 Z" fill="{skin_shadow}" opacity="0.14"/>
        {hair_svg}
        <g class="anim-eyes">
          <ellipse cx="-11" cy="-6" rx="4.4" ry="3.4" fill="#FAF8F4"/>
          <ellipse cx="11" cy="-6" rx="4.4" ry="3.4" fill="#FAF8F4"/>
          <circle cx="-10" cy="-6" r="2.4" fill="{theme['dark_bg']}"/>
          <circle cx="12" cy="-6" r="2.4" fill="{theme['dark_bg']}"/>
        </g>
        <path d="{brow_l}" stroke="{hair}" stroke-width="2.6" stroke-linecap="round" fill="none"/>
        <path d="{brow_r}" stroke="{hair}" stroke-width="2.6" stroke-linecap="round" fill="none"/>
        <path d="M0,-6 L-2,7 L4,8" stroke="#7A523B" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
        <path d="{mouth}" stroke="#6B3C2B" stroke-width="2.4" stroke-linecap="round" fill="{'none' if 'Z' not in mouth else '#8A4A36'}"/>
        {accessory_svg}
      </g>
      {arms}
    </g>
    """


def _clock(cx: float, cy: float, r: float, hour_deg: float, min_deg: float, theme: dict) -> str:
    ticks = "".join(
        f'<line x1="0" y1="{-r+6}" x2="0" y2="{-r+12}" stroke="{theme["dark_bg"]}" stroke-width="2.4" transform="rotate({i*90})"/>'
        for i in range(4)
    )
    return f"""
    <g transform="translate({cx},{cy})">
      <circle cx="0" cy="0" r="{r}" fill="{theme['ivory']}" stroke="{theme['dark_bg']}" stroke-width="4.5"/>
      <circle cx="0" cy="0" r="{r-5}" fill="none" stroke="{theme['accent']}" stroke-width="1.2" opacity="0.6"/>
      {ticks}
      <line x1="0" y1="2" x2="0" y2="{-r*0.46}" stroke="{theme['dark_bg']}" stroke-width="4" stroke-linecap="round" transform="rotate({hour_deg})"/>
      <line x1="0" y1="3" x2="0" y2="{-r*0.68}" stroke="{theme['accent']}" stroke-width="2.6" stroke-linecap="round" transform="rotate({min_deg})"/>
      <circle cx="0" cy="0" r="3.5" fill="{theme['dark_bg']}"/>
    </g>
    """


def _pendant_lamp(x: float, cord_h: float, theme: dict, glow: bool = True, lamp_id: str = "lamp") -> str:
    cone = ""
    if glow:
        cone = f'<polygon id="{lamp_id}_cone" class="anim-lamp-cone" points="{x-30},{cord_h+26} {x+30},{cord_h+26} {x+230},{cord_h+470} {x-230},{cord_h+470}" fill="url(#amberLampGrad)" opacity="0.58"/>'
    return f"""
    <g>
      {cone}
      <line x1="{x}" y1="0" x2="{x}" y2="{cord_h}" stroke="{theme['dark_bg_deep']}" stroke-width="2.8"/>
      <path d="M{x-36},{cord_h+24} C{x-36},{cord_h-2} {x+36},{cord_h-2} {x+36},{cord_h+24} Z" fill="{theme['dark_bg']}"/>
      <rect x="{x-38}" y="{cord_h+22}" width="76" height="4" rx="2" fill="{theme['accent']}"/>
      <ellipse id="{lamp_id}_bulb" class="anim-lamp-bulb" cx="{x}" cy="{cord_h+27}" rx="20" ry="5" fill="#F8E2B4" opacity="0.92"/>
    </g>
    """


def render_room_scene(visual: dict, theme: dict, width: int = 720, height: int = 1280) -> str:
    """Composes a complete SVG scene from a room preset + declarative characters + optional props."""
    room = visual.get("room", "day_boardroom")
    chars_svg = "".join(render_character(c, theme, i) for i, c in enumerate(visual.get("characters", [])))
    clock_h = float(visual.get("clockHourDeg", -30))
    clock_m = float(visual.get("clockMinDeg", 0))
    sparks = visual.get("sparks", False)

    defs = f"""
    <defs>
      <linearGradient id="amberLampGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#F7DC9F" stop-opacity="0.72"/>
        <stop offset="55%" stop-color="{theme['accent']}" stop-opacity="0.18"/>
        <stop offset="100%" stop-color="{theme['accent']}" stop-opacity="0"/>
      </linearGradient>
      <linearGradient id="laptopGlow" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" stop-color="{theme['accent_glow']}" stop-opacity="0.42"/>
        <stop offset="100%" stop-color="{theme['accent_glow']}" stop-opacity="0"/>
      </linearGradient>
      <linearGradient id="skyDay" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#C9D8E4"/>
        <stop offset="100%" stop-color="#F2ECE2"/>
      </linearGradient>
    </defs>
    """

    if room == "night_office":
        return f"""
        <svg viewBox="0 0 720 1280" width="720" height="1280" xmlns="http://www.w3.org/2000/svg">
          {defs}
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
          {_clock(248, 198, 52, clock_h, clock_m, theme)}
          <g transform="translate(46, 304)">
            <rect x="0" y="54" width="176" height="9" rx="2" fill="{theme['wood']}"/>
            <rect x="14" y="10" width="22" height="44" rx="2" fill="{theme['primary_outfit']}"/>
            <rect x="40" y="16" width="20" height="38" rx="2" fill="{theme['accent']}"/>
            <rect x="64" y="6" width="24" height="48" rx="2" fill="{theme['tertiary_outfit']}"/>
            <rect x="92" y="18" width="20" height="36" rx="2" fill="{theme['ivory']}"/>
            <rect x="128" y="28" width="32" height="26" rx="4" fill="{theme['tertiary_outfit']}"/>
            <ellipse cx="144" cy="18" rx="16" ry="12" fill="{theme['primary_outfit']}"/>
          </g>
          {_pendant_lamp(336, 374, theme, True)}
          {chars_svg}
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

    if room == "day_boardroom":
        spark_svg = ""
        if sparks:
            spark_svg = f"""
            <g stroke="{theme['accent']}" stroke-width="4" stroke-linecap="round" opacity="0.88">
              <line x1="330" y1="418" x2="314" y2="390"/>
              <line x1="360" y1="406" x2="360" y2="374"/>
              <line x1="390" y1="418" x2="406" y2="390"/>
            </g>
            """
        return f"""
        <svg viewBox="0 0 720 1280" width="720" height="1280" xmlns="http://www.w3.org/2000/svg">
          {defs}
          <rect width="720" height="1280" fill="{theme['sand']}"/>
          <rect x="0" y="736" width="720" height="544" fill="{theme['day_panel']}"/>
          <rect x="0" y="730" width="720" height="6" fill="{theme['accent']}"/>
          <g transform="translate(502, 114)">
            <path d="M0,84 A84,84 0 0,1 168,84 L168,224 L0,224 Z" fill="url(#skyDay)" stroke="{theme['wood_dark']}" stroke-width="8"/>
            <line x1="84" y1="0" x2="84" y2="224" stroke="{theme['wood_dark']}" stroke-width="5"/>
            <line x1="0" y1="126" x2="168" y2="126" stroke="{theme['wood_dark']}" stroke-width="5"/>
          </g>
          <g transform="translate(46, 146)">
            <rect width="268" height="190" rx="10" fill="#F9F6F0" stroke="{theme['secondary_outfit']}" stroke-width="7"/>
            <line x1="26" y1="42" x2="180" y2="42" stroke="{theme['dark_bg']}" stroke-width="7" stroke-linecap="round"/>
            <line x1="26" y1="68" x2="136" y2="68" stroke="#9AA3AE" stroke-width="5" stroke-linecap="round"/>
            <rect x="28" y="106" width="36" height="54" rx="4" fill="{theme['secondary_outfit']}"/>
            <rect x="78" y="122" width="36" height="38" rx="4" fill="{theme['accent']}"/>
            <rect x="128" y="92" width="36" height="68" rx="4" fill="{theme['primary_outfit']}"/>
            <circle cx="216" cy="126" r="26" fill="none" stroke="{theme['tertiary_outfit']}" stroke-width="9" stroke-dasharray="104 60"/>
          </g>
          {_clock(406, 190, 46, clock_h, clock_m, theme)}
          {_pendant_lamp(360, 336, theme, False)}
          {spark_svg}
          {chars_svg}
          <polygon points="34,784 686,784 720,860 0,860" fill="{theme['wood']}"/>
          <rect x="0" y="860" width="720" height="420" fill="{theme['wood_dark']}"/>
          <rect x="116" y="796" width="112" height="16" rx="3" fill="{theme['ivory']}"/>
          <rect x="492" y="798" width="110" height="15" rx="3" fill="{theme['dark_bg']}"/>
        </svg>
        """

    if room == "day_closeup_panels":
        return f"""
        <svg viewBox="0 0 720 1280" width="720" height="1280" xmlns="http://www.w3.org/2000/svg">
          {defs}
          <rect width="720" height="1280" fill="{theme['sand']}"/>
          <rect x="0" y="838" width="720" height="442" fill="{theme['day_panel']}"/>
          <rect x="0" y="832" width="720" height="6" fill="{theme['accent']}"/>
          <rect x="86" y="110" width="160" height="200" rx="10" fill="{theme['secondary_outfit']}" opacity="0.92"/>
          <circle cx="166" cy="210" r="46" fill="none" stroke="{theme['accent']}" stroke-width="4"/>
          <rect x="278" y="110" width="160" height="200" rx="10" fill="{theme['primary_outfit']}" opacity="0.92"/>
          <rect x="320" y="158" width="76" height="104" rx="4" fill="none" stroke="{theme['ivory']}" stroke-width="4"/>
          <rect x="470" y="110" width="160" height="200" rx="10" fill="{theme['tertiary_outfit']}" opacity="0.88"/>
          {chars_svg}
          <rect x="0" y="968" width="720" height="312" fill="{theme['wood_dark']}"/>
          <rect x="0" y="962" width="720" height="12" fill="{theme['wood']}"/>
        </svg>
        """

    if room == "day_closeup_chart":
        return f"""
        <svg viewBox="0 0 720 1280" width="720" height="1280" xmlns="http://www.w3.org/2000/svg">
          {defs}
          <rect width="720" height="1280" fill="{theme['sand']}"/>
          <rect x="0" y="844" width="720" height="436" fill="{theme['day_panel']}"/>
          <rect x="0" y="838" width="720" height="6" fill="{theme['accent']}"/>
          <rect x="116" y="106" width="488" height="196" rx="12" fill="{theme['ivory']}" stroke="{theme['secondary_outfit']}" stroke-width="5"/>
          <line x1="156" y1="164" x2="360" y2="164" stroke="{theme['secondary_outfit']}" stroke-width="8" stroke-linecap="round"/>
          <line x1="156" y1="196" x2="292" y2="196" stroke="{theme['accent']}" stroke-width="6" stroke-linecap="round"/>
          <path d="M410,256 L458,208 L502,226 L562,156" stroke="{theme['primary_outfit']}" stroke-width="8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
          <circle cx="562" cy="156" r="9" fill="{theme['accent']}"/>
          {chars_svg}
          <rect x="0" y="970" width="720" height="310" fill="{theme['wood_dark']}"/>
          <rect x="0" y="964" width="720" height="12" fill="{theme['wood']}"/>
        </svg>
        """

    if room == "day_notice_desk":
        return f"""
        <svg viewBox="0 0 720 1280" width="720" height="1280" xmlns="http://www.w3.org/2000/svg">
          {defs}
          <rect width="720" height="1280" fill="#DFD8CE"/>
          <rect x="0" y="830" width="720" height="450" fill="{theme['day_panel']}"/>
          <rect x="0" y="824" width="720" height="6" fill="{theme['accent']}"/>
          <g transform="translate(82, 142)">
            <rect width="246" height="190" rx="10" fill="#F9F6F0" stroke="{theme['secondary_outfit']}" stroke-width="6"/>
            <rect x="26" y="28" width="146" height="14" rx="4" fill="{theme['dark_bg']}"/>
            <rect x="26" y="68" width="16" height="16" rx="4" fill="{theme['accent']}"/>
            <rect x="54" y="71" width="134" height="10" rx="3" fill="#7D8694"/>
            <rect x="26" y="104" width="16" height="16" rx="4" fill="{theme['accent']}"/>
            <rect x="54" y="107" width="116" height="10" rx="3" fill="#7D8694"/>
            <rect x="26" y="140" width="16" height="16" rx="4" fill="{theme['tertiary_outfit']}"/>
            <rect x="54" y="143" width="88" height="10" rx="3" fill="{theme['tertiary_outfit']}" opacity="0.55"/>
          </g>
          {_clock(556, 214, 50, clock_h, clock_m, theme)}
          {chars_svg}
          <rect x="0" y="968" width="720" height="312" fill="{theme['wood_dark']}"/>
          <rect x="0" y="962" width="720" height="12" fill="{theme['wood']}"/>
          <rect x="242" y="982" width="236" height="140" rx="8" fill="#F9F6F0" transform="rotate(-3 360 1052)"/>
          <line x1="274" y1="1014" x2="430" y2="1006" stroke="{theme['dark_bg']}" stroke-width="6" stroke-linecap="round"/>
          <line x1="278" y1="1044" x2="412" y2="1036" stroke="#9AA3AE" stroke-width="5" stroke-linecap="round"/>
          <line x1="282" y1="1074" x2="394" y2="1066" stroke="#9AA3AE" stroke-width="5" stroke-linecap="round"/>
        </svg>
        """

    if room == "split_panel":
        wall = visual.get("wall", theme["sand"])
        panel_c = visual.get("panelColor", theme["day_panel"])
        mood_tint = '<rect width="656" height="380" fill="rgba(18,24,34,0.14)"/>' if visual.get("moody") else ""
        return f"""
        <svg viewBox="0 0 656 380" width="656" height="380" xmlns="http://www.w3.org/2000/svg">
          {defs}
          <rect width="656" height="380" fill="{wall}"/>
          <rect x="0" y="286" width="656" height="94" fill="{panel_c}"/>
          <rect x="0" y="281" width="656" height="5" fill="{theme['accent']}"/>
          {chars_svg}
          {mood_tint}
        </svg>
        """

    # Generic minimal studio fallback (great for coding/finance/explainer topics)
    return f"""
    <svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">
      {defs}
      <rect width="{width}" height="{height}" fill="{theme['sand']}"/>
      <rect x="0" y="{int(height*0.66)}" width="{width}" height="{int(height*0.34)}" fill="{theme['day_panel']}"/>
      <rect x="0" y="{int(height*0.655)}" width="{width}" height="6" fill="{theme['accent']}"/>
      {chars_svg}
    </svg>
    """


def render_diagram_svg(diagram_type: str, theme: dict, svg_id: str) -> str:
    """Reusable geometric concept diagrams for ANY content type."""
    acc = theme["accent"]
    glow = theme["accent_glow"]
    cream = theme["cream"]
    dark = theme["dark_bg"]

    if diagram_type == "flow_steps":
        return f"""
        <svg class="py-diagram-svg" id="{svg_id}" viewBox="0 0 560 300" width="780" height="418" fill="none">
          <g class="anim-diag-flow">
            <rect x="34" y="106" width="126" height="88" rx="14" fill="#233044" stroke="{acc}" stroke-width="2.4"/>
            <rect x="217" y="106" width="126" height="88" rx="14" fill="#233044" stroke="{glow}" stroke-width="2.8"/>
            <rect x="400" y="106" width="126" height="88" rx="14" fill="#233044" stroke="{acc}" stroke-width="2.4"/>
            <line x1="168" y1="150" x2="208" y2="150" stroke="{acc}" stroke-width="2.6" stroke-dasharray="6 5"/>
            <line x1="351" y1="150" x2="391" y2="150" stroke="{acc}" stroke-width="2.6" stroke-dasharray="6 5"/>
            <circle cx="97" cy="150" r="16" stroke="{cream}" stroke-width="2.5"/>
            <polygon points="280,130 298,166 262,166" stroke="{glow}" stroke-width="2.5" fill="rgba({theme.get('accent_rgb', '212, 148, 58')},0.18)"/>
            <rect x="448" y="135" width="30" height="30" rx="6" stroke="{cream}" stroke-width="2.5"/>
          </g>
        </svg>
        """

    if diagram_type == "balance_scale":
        return f"""
        <svg class="py-diagram-svg" id="{svg_id}" viewBox="0 0 560 320" width="780" height="446" fill="none">
          <line x1="280" y1="54" x2="280" y2="274" stroke="{cream}" stroke-width="3.2"/>
          <line x1="210" y1="274" x2="350" y2="274" stroke="{acc}" stroke-width="3.8" stroke-linecap="round"/>
          <g class="anim-diag-beam" transform-origin="280 106">
            <line x1="110" y1="116" x2="450" y2="96" stroke="{acc}" stroke-width="3.2" stroke-linecap="round"/>
            <path d="M110,116 L80,192 L140,192 Z" stroke="{cream}" stroke-width="2.4" fill="rgba(244,239,230,0.08)"/>
            <path d="M450,96 L420,172 L480,172 Z" stroke="{glow}" stroke-width="2.6" fill="rgba({theme.get('accent_rgb', '212, 148, 58')},0.18)"/>
          </g>
          <circle cx="280" cy="106" r="10.5" fill="{glow}"/>
        </svg>
        """

    # Default: orbit_crown
    return f"""
    <svg class="py-diagram-svg" id="{svg_id}" viewBox="0 0 560 340" width="780" height="474" fill="none">
      <g class="anim-diag-orbit" transform-origin="280 170">
        <circle cx="280" cy="170" r="136" stroke="{acc}" stroke-width="1.6" stroke-dasharray="6 8" opacity="0.55"/>
        <circle cx="144" cy="170" r="9" fill="{acc}"/>
        <circle cx="416" cy="170" r="9" fill="{acc}"/>
      </g>
      <circle cx="280" cy="170" r="90" stroke="{cream}" stroke-width="1.5" opacity="0.28"/>
      <circle cx="280" cy="170" r="50" fill="{dark}" stroke="{acc}" stroke-width="2.6"/>
      <path d="M254,180 L260,156 L280,168 L300,156 L306,180 Z" stroke="{glow}" stroke-width="2.8" fill="rgba({theme.get('accent_rgb', '212, 148, 58')},0.18)" stroke-linejoin="round"/>
      <line x1="160" y1="170" x2="222" y2="170" stroke="{acc}" stroke-width="2" stroke-dasharray="5 5"/>
      <line x1="338" y1="170" x2="400" y2="170" stroke="{acc}" stroke-width="2" stroke-dasharray="5 5"/>
    </svg>
    """
