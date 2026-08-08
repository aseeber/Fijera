"""SCAFFOLDING — building a QFont that matches Java's font semantics.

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

    **Kerning off, and it is not a preference (#21).** Qt kerns by default; neither
    of the systems being reproduced does. AWT measures with `GetTextExtentPoint32`
    and draws with `TextOut`, which sum per-glyph advances, and Java2D applies
    kerning only when a `TextAttribute.KERNING` is set, which ij1 never sets. The
    difference is invisible until a string contains a kern pair — which is why #17
    could prove GDI, Java2D and Qt exactly equal across the menu bar and miss it
    entirely: all eight of its labels are single words. `Show All` and `Close All`
    both carry a `" A"` pair, and Qt drew them 55 and 56 against GDI's 56 and 57.
    """
    f = QFont()
    f.setFamilies(list(families or fonts.UI_FONT_FAMILIES))
    f.setPixelSize(pixel_size)
    f.setHintingPreference(hinting_for(pixel_size))
    f.setKerning(False)
    if bold:
        f.setBold(True)
    return f


#: Above this em size Qt's grid-fitting stops agreeing with Java2D's. Measured,
#: not guessed — see `hinting_for`.
EXACT_HINTING_MAX_PX = 16


def hinting_for(pixel_size):
    """Which hinting preference reproduces Java2D's advance widths at this size.

    Java2D grid-fits its advances, and on Windows it grid-fits them to the same
    integers GDI does: `GetTextExtentPoint32` for Arial at a 15 px em returns
    `23 25 40 55 51 48 53 29` for ij1's eight menu labels, which is exactly what
    `FontMetrics.stringWidth` returns in Fiji's own JVM. So there is one target
    here, not two.

    `QFont.PreferFullHinting` hits that target on **every** one of twelve sample
    strings at every em size from 7 to 16 px, bar a single pixel on one string at
    10 px — and then stops dead:

        size:   7  8  9 10 11 12 13 14 15 16 | 17 18 19 20 21 22 23 24
        full:   0  0  0  1  0  0  0  0  0  0 |  9  4  6  6  9  7  9  7
        none:  10  9 10 10 11 10  9  7 10  9 | 11  5  6  9  9 10 12  9
                                  (mismatches of 12 strings; tools/hinting_sweep.py)

    Every size ij1 asks PyFiji for is inside that band — 9, 10, 12, 13, 15 —
    except one: the 19 px `>>` in the toolbar's "more tools" slot. And 19 px is
    the one size where full hinting also costs a row, drawing the chevron **ten**
    ink rows where `docs/wayfinder/toolbar-fiji-609x31.png` has nine. So above
    the band we keep `PreferNoHinting`, which is what #14 chose for the whole
    application on the strength of that chevron alone.

    #14's stated reason for `PreferNoHinting` — that it "moves no advance width,
    so it was free" — was measured against **Qt's own default, never against
    Java2D**. It is not free: at 10 px it makes `k` a pixel too wide and `T` a
    pixel too narrow *and* eight rows tall where Java2D's is seven, which is the
    same class of defect as the ten-row chevron it was chosen to avoid.

    A size outside the band inherits the conservative preference and no promise;
    if a new one appears, measure it with `tools/hinting_sweep.py` before assuming
    the band extends. Hinting is honoured per `QFont` and the choice does not
    leak between font objects in a process — verified, because #16 found that
    Qt's *antialiasing* mode does.
    """
    return (QFont.PreferFullHinting if pixel_size <= EXACT_HINTING_MAX_PX
            else QFont.PreferNoHinting)


def mono_font(pixel_size, bold=False):
    """Courier New and its metric-compatible substitutes — ij1's `Monospaced`."""
    return ij_font(pixel_size, fonts.MONO_FONT_FAMILIES, bold)
