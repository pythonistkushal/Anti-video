"""Pluggable editorial color themes for the Pythonist Reel Engine."""

THEMES: dict[str, dict[str, str]] = {
    "pythonist_indigo": {
        "ivory": "#F4EFE6",
        "sand": "#EAE0D0",
        "dark_bg": "#1B2432",
        "dark_bg_deep": "#121822",
        "night_wall": "#2F3D4F",
        "night_panel": "#1C2634",
        "day_panel": "#243447",
        "accent": "#D4943A",
        "accent_glow": "#F2C166",
        "badge_bg": "#B37929",
        "ink": "#1E242E",
        "ink_muted": "#5D6673",
        "cream": "#F6F3EC",
        "pill_bg": "rgba(19, 25, 36, 0.92)",
        "pill_border": "rgba(212, 148, 58, 0.34)",
        "pill_text": "#F6F4EF",
        "primary_outfit": "#4A6B5D",
        "primary_outfit_dark": "#365045",
        "secondary_outfit": "#2B3E54",
        "secondary_outfit_dark": "#1D2B3B",
        "tertiary_outfit": "#B85D43",
        "tertiary_outfit_dark": "#924631",
        "wood": "#9A714C",
        "wood_dark": "#775436",
    },
    "emerald_parchment": {
        "ivory": "#F3F1EA",
        "sand": "#E6E2D5",
        "dark_bg": "#152B24",
        "dark_bg_deep": "#0E1D18",
        "night_wall": "#233C34",
        "night_panel": "#142620",
        "day_panel": "#1F3B32",
        "accent": "#CFA04E",
        "accent_glow": "#F2CA7B",
        "badge_bg": "#A67C32",
        "ink": "#192622",
        "ink_muted": "#5B6B65",
        "cream": "#F6F5F0",
        "pill_bg": "rgba(15, 30, 25, 0.92)",
        "pill_border": "rgba(207, 160, 78, 0.35)",
        "pill_text": "#F6F5F0",
        "primary_outfit": "#3B5E73",
        "primary_outfit_dark": "#2A4657",
        "secondary_outfit": "#1F3B32",
        "secondary_outfit_dark": "#142822",
        "tertiary_outfit": "#B8634B",
        "tertiary_outfit_dark": "#8F4A37",
        "wood": "#8F6B49",
        "wood_dark": "#6E5035",
    },
    "obsidian_copper": {
        "ivory": "#F5F2EE",
        "sand": "#E9E3DC",
        "dark_bg": "#1F1D21",
        "dark_bg_deep": "#141316",
        "night_wall": "#312E36",
        "night_panel": "#1C1A1F",
        "day_panel": "#2E2B33",
        "accent": "#D48453",
        "accent_glow": "#F3B084",
        "badge_bg": "#B0683C",
        "ink": "#201E22",
        "ink_muted": "#67636B",
        "cream": "#F7F4F0",
        "pill_bg": "rgba(22, 20, 25, 0.92)",
        "pill_border": "rgba(212, 132, 83, 0.36)",
        "pill_text": "#F7F4F0",
        "primary_outfit": "#3F5C6E",
        "primary_outfit_dark": "#2D4452",
        "secondary_outfit": "#333038",
        "secondary_outfit_dark": "#232026",
        "tertiary_outfit": "#B86B43",
        "tertiary_outfit_dark": "#8F5131",
        "wood": "#8C6548",
        "wood_dark": "#6B4B34",
    },
    "noir_crimson": {
        "ivory": "#F3EEEA",
        "sand": "#E8DFD8",
        "dark_bg": "#1A1418",
        "dark_bg_deep": "#0F0B0E",
        "night_wall": "#2B2228",
        "night_panel": "#1A1418",
        "day_panel": "#2A1F25",
        "accent": "#C8334A",
        "accent_glow": "#F06A7C",
        "badge_bg": "#A3263A",
        "ink": "#1D171B",
        "ink_muted": "#685D63",
        "cream": "#F7F2EF",
        "pill_bg": "rgba(16, 11, 14, 0.92)",
        "pill_border": "rgba(200, 51, 74, 0.40)",
        "pill_text": "#F7F2EF",
        "primary_outfit": "#3D4A5C",
        "primary_outfit_dark": "#2B3644",
        "secondary_outfit": "#3A2C33",
        "secondary_outfit_dark": "#271D22",
        "tertiary_outfit": "#B5543F",
        "tertiary_outfit_dark": "#8C3F2F",
        "wood": "#80604A",
        "wood_dark": "#5F4535",
    },
}


THEME_LABELS: dict[str, str] = {
    "pythonist_indigo": "Pythonist Indigo - night studio & warm gold",
    "emerald_parchment": "Emerald Parchment - forest slate & antique gold",
    "obsidian_copper": "Obsidian Copper - charcoal & burnished copper",
    "noir_crimson": "Noir Crimson - black velvet & power red",
}


def hex_to_rgb(hex_color: str) -> str:
    """'#D4943A' -> '212, 148, 58' for use inside CSS rgba()."""
    h = hex_color.lstrip("#")
    return ", ".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def get_theme(name: str) -> dict[str, str]:
    theme = dict(THEMES.get(name, THEMES["pythonist_indigo"]))
    theme.setdefault("accent_rgb", hex_to_rgb(theme["accent"]))
    theme.setdefault("ink_rgb", hex_to_rgb(theme["ink"]))
    theme.setdefault("dark_rgb", hex_to_rgb(theme["dark_bg"]))
    return theme
