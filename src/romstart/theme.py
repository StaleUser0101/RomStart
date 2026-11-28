"""RomStart’s built-in palette and read-only Omarchy theme detection."""

import re

from textual.theme import Theme

from .config import read_toml, xdg


HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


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
            "control-background": background,
            "control-tint": f"{foreground} 19%",
            "control-hover-tint": f"{foreground} 26%",
            "control-focus-tint": f"{foreground} 32%",
            "control-disabled-tint": f"{foreground} 7%",
            "dropdown-tint": f"{foreground} 14%",
            "dropdown-border": f"{foreground} 45%",
            "checkbox-background": f"{foreground} 22%",
            "divider": f"{foreground} 22%",
            "list-separator": f"{foreground} 25%",
            "dialog-border": accent,
            "focused-row-style": "bold reverse",
            "focused-row-foreground": foreground,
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


def romstart_theme() -> Theme:
    theme = palette_theme(
        "romstart", background="#080F0A", foreground="#C7E5C9", accent="#39FF14",
        surface="#0E1C12", selection="#214D28", muted="#98B49B", error="#FF9292",
    )
    theme.warning = "#FFD176"
    theme.success = theme.accent
    theme.variables.update({
        "control-background": "#17291B",
        "control-tint": "transparent",
        "control-hover-tint": "#39FF14 7%",
        "control-focus-tint": "#39FF14 12%",
        "control-disabled-tint": "#080F0A 60%",
        "dropdown-tint": "transparent",
        "dropdown-border": "#286438",
        "checkbox-background": "#17291B",
        "divider": "#286438",
        "list-separator": "#286438",
        "dialog-border": "#286438",
        "focused-row-style": "bold",
        "focused-row-foreground": "#39FF14",
    })
    return theme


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
