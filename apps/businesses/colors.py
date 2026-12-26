"""
Which colors can be read. Pure rules, with the formula of WCAG 2.

The app only receives the primary color of a business and works out the rest, so
what is guaranteed here is part of the contract.
"""

import re

COLOR_FORMAT = re.compile(r"#[0-9a-f]{6}")

WHITE, BLACK = "#ffffff", "#000000"
# The background of each mode that is hardest for the primary. The ones of the app go
# from here to white (light) or to black (dark).
HARDEST_BACKGROUND = {"LIGHT": "#f5f5f5", "DARK": "#1f1f1f"}

TO_READ = 4.5
TO_TELL_APART = 3


def _luminance(color: str) -> float:
    channels = [int(color[start : start + 2], 16) / 255 for start in (1, 3, 5)]
    red, green, blue = (
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    """From 1 (the same color) to 21 (black and white)."""
    dark, light = sorted((_luminance(one), _luminance(other)))
    return (light + 0.05) / (dark + 0.05)


def readable_on(primary: str) -> str:
    """White if it can be read. Otherwise black, which always can."""
    return WHITE if contrast(WHITE, primary) >= TO_READ else BLACK


def stands_out(primary: str, mode: str) -> bool:
    """Whether buttons and icons can be told apart from the background."""
    return contrast(primary, HARDEST_BACKGROUND[mode]) >= TO_TELL_APART
