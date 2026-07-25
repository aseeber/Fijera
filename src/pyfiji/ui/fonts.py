"""Building a QFont that matches Java's font semantics.

One function, and it exists to make a single mistake impossible: `QFont(family,
size)` and `setPointSize` interpret `size` as **points**, which at 96 dpi is 4/3
of what ij1 renders. Java's font sizes are pixels (see pyfiji.ij1.fonts and
docs/adr/0003-font-faces.md), so every font in PyFiji is built here.

If you find yourself writing `QFont(...)` anywhere else, that is the bug.
"""
from PySide6.QtGui import QFont

from pyfiji.ij1 import fonts


def ij_font(pixel_size, families=None, bold=False):
    """A QFont at `pixel_size` **pixels**, matching Java's size semantics.

    `families` is a preference list, defaulting to `fonts.UI_FONT_FAMILIES`
    (Arial, then metric-compatible substitutes). Qt walks it and takes the first
    available, which is the same thing ij1's FontUtil does by hand.
    """
    f = QFont()
    f.setFamilies(list(families or fonts.UI_FONT_FAMILIES))
    f.setPixelSize(pixel_size)
    # Qt's default hinting grid-fits Arial's outlines a pixel taller than Java2D
    # does: ij1's 19 px ">>" is 9 rows of ink in
    # docs/wayfinder/toolbar-fiji-609x31.png, and Qt drew 10. PreferNoHinting
    # matches the reference row count and — measured, not assumed — moves no
    # advance width at all, so every dimension ADR 0003 pinned is untouched (the
    # menu bar's eight labels still total 332 px). PreferFullHinting would move
    # them, to 324.
    f.setHintingPreference(QFont.PreferNoHinting)
    if bold:
        f.setBold(True)
    return f


def mono_font(pixel_size, bold=False):
    """Courier New and its metric-compatible substitutes — ij1's `Monospaced`."""
    return ij_font(pixel_size, fonts.MONO_FONT_FAMILIES, bold)
