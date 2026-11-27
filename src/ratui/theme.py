"""Read-only detection of the active Omarchy theme."""

import os
import re

from textual.theme import Theme

from .config import read_toml, xdg


HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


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
