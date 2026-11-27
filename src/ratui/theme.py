"""Built-in palettes and read-only detection of the active Omarchy theme."""

import os
import re

from textual.theme import Theme

from .config import read_toml, xdg


THEME_CHOICES = {
    "automatic": "Automatic (Omarchy)",
    "terminal": "Terminal Default",
    "tokyo-night": "Tokyo Night",
    "catppuccin-mocha": "Catppuccin Mocha",
    "gruvbox-dark": "Gruvbox Dark",
    "nord": "Nord",
    "everforest": "Everforest",
    "catppuccin-latte": "Catppuccin Latte",
}
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def theme_choice(value: str) -> str:
    return value if value in THEME_CHOICES else "automatic"


def terminal_theme() -> str:
    # Some terminals export the ANSI index of their background as the last field.
    background = os.environ.get("COLORFGBG", "").rsplit(";", 1)[-1]
    return "ansi-light" if background in {"7", "15"} else "ansi-dark"


def luminance(color: str) -> float:
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
              for channel in channels]
    return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast_ratio(first: str, second: str) -> float:
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def palette_theme(
    name: str, *, background: str, foreground: str, accent: str, surface: str,
    selection: str, muted: str, error: str | None = None, dark: bool = True,
) -> Theme:
    button_text = max((background, foreground, "#000000", "#ffffff"),
                      key=lambda candidate: contrast_ratio(candidate, accent))
    if contrast_ratio(foreground, selection) < 4.5:
        selection = surface if contrast_ratio(foreground, surface) >= 4.5 else background
    return Theme(
        name, primary=accent, accent=accent, background=background, foreground=foreground,
        surface=surface, panel=selection, error=error, dark=dark,
        variables={
            "accent": accent,
            "primary": accent,
            "text-muted": muted,
            "block-cursor-background": selection,
            "block-cursor-foreground": foreground,
            "input-selection-background": selection,
            "input-selection-foreground": foreground,
            "button-color-foreground": button_text,
            "footer-key-foreground": accent if contrast_ratio(accent, background) >= 4.5 else foreground,
            "footer-description-foreground": foreground,
        },
    )


# Values come from the upstream palettes cited in THIRD_PARTY.md. RATui assigns
# its own UI roles to these colors.
PRESETS = {
    "tokyo-night": palette_theme(
        "ratui-tokyo-night", background="#1a1b26", foreground="#c0caf5",
        accent="#7aa2f7", surface="#202330", selection="#29355a", muted="#a9b1d6", error="#f7768e",
    ),
    "catppuccin-mocha": palette_theme(
        "ratui-catppuccin-mocha", background="#1e1e2e", foreground="#cdd6f4",
        accent="#cba6f7", surface="#313244", selection="#45475a", muted="#a6adc8", error="#f38ba8",
    ),
    "gruvbox-dark": palette_theme(
        "ratui-gruvbox-dark", background="#282828", foreground="#ebdbb2",
        accent="#fabd2f", surface="#3c3836", selection="#504945", muted="#bdae93", error="#fb4934",
    ),
    "nord": palette_theme(
        "ratui-nord", background="#2e3440", foreground="#eceff4",
        accent="#88c0d0", surface="#3b4252", selection="#434c5e", muted="#d8dee9", error="#bf616a",
    ),
    "everforest": palette_theme(
        "ratui-everforest", background="#2d353b", foreground="#d3c6aa",
        accent="#a7c080", surface="#232a2e", selection="#3d484d", muted="#9da9a0", error="#e67e80",
    ),
    "catppuccin-latte": palette_theme(
        "ratui-catppuccin-latte", background="#eff1f5", foreground="#4c4f69",
        accent="#8839ef", surface="#eff1f5", selection="#ccd0da", muted="#5c5f77",
        error="#d20f39", dark=False,
    ),
}


def omarchy_theme() -> Theme | None:
    paths = (
        xdg("XDG_STATE_HOME", ".local/state") / "omarchy/current/theme/colors.toml",
        xdg("XDG_CONFIG_HOME", ".config") / "omarchy/current/theme/colors.toml",
    )
    for path in paths:
        palette = read_toml(path)
        colors = {key: value for key, value in palette.items()
                  if isinstance(value, str) and HEX_COLOR.fullmatch(value)}
        if not {"background", "foreground", "accent"} <= colors.keys():
            continue
        background = colors["background"]
        foreground = colors["foreground"]
        surface = colors.get("lighter_background", background)
        muted = next(
            (colors[key] for key in ("muted", "color8", "light_foreground", "dark_foreground")
             if key in colors and min(contrast_ratio(colors[key], base)
                                      for base in (background, surface)) >= 4.5),
            foreground,
        )
        mode = palette.get("mode")
        dark = mode == "dark" if mode in ("dark", "light") else (
            palette.get("light") is not True and luminance(background) < 0.5
        )
        return palette_theme(
            "omarchy", background=background, foreground=foreground, accent=colors["accent"],
            surface=surface, selection=colors.get("selection", background), muted=muted,
            error=colors.get("red"), dark=dark,
        )
    return None
