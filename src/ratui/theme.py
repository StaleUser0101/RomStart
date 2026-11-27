"""Read the active Omarchy palette with a terminal palette fallback."""

import re

from textual.theme import Theme

from .config import read_toml, xdg


def omarchy_theme() -> Theme | None:
    paths = (
        xdg("XDG_STATE_HOME", ".local/state") / "omarchy/current/theme/colors.toml",
        xdg("XDG_CONFIG_HOME", ".config") / "omarchy/current/theme/colors.toml",
    )
    for path in paths:
        palette = read_toml(path)
        colors = {
            key: value for key, value in palette.items()
            if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
        }
        if {"background", "foreground", "accent"} <= colors.keys():
            foreground = colors["foreground"]
            muted = colors.get("muted", colors.get("color8", foreground))
            return Theme(
                "omarchy", primary=colors["accent"], accent=colors["accent"],
                background=colors["background"], foreground=foreground,
                surface=colors.get("lighter_background", colors["background"]),
                panel=colors.get("selection", colors["background"]),
                dark=palette.get("mode") != "light" and "light" not in palette,
                variables={
                    "text-muted": muted,
                },
            )
    return None
