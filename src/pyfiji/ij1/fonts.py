"""TRANSCRIPTION — the physical faces ij1's logical families resolve to.

Was the one module here that guessed. It no longer guesses: the mapping is read
from the JDK's own Windows font configuration, which is the thing that actually
performs the resolution. See docs/adr/0003-font-faces.md and, for every citation,
docs/wayfinder/font-faces.md.

    src/java.desktop/windows/data/fontconfig/fontconfig.properties   (OpenJDK)
    jdk/src/windows/classes/sun/awt/windows/fontconfig.properties    (jdk8u)

Both files agree, verbatim:

    sansserif.plain.alphabetic=Arial          # 45 sites in ij1
    dialog.plain.alphabetic=Arial             #  2 sites, plus the typo fallback
    monospaced.plain.alphabetic=Courier New
    serif.plain.alphabetic=Times New Roman
    filename.Arial=ARIAL.TTF

So every family ij1 asks for in its chrome — `SansSerif`, `Dialog`, the
misspelled `SanSerif`, and even `Helvetica` — lands on **Arial** on the Windows
target ADR 0001 pins.


SIZES ARE PIXELS, NOT POINTS
============================

Java 2D "adopts the convention that one point is equivalent to one unit in user
coordinates" (java.awt.Font), and the screen's default transform makes one
user-space unit one device pixel. `new Font("SansSerif", PLAIN, 15)` therefore has
a **15-pixel em**.

Every size in this package is a pixel size. Build Qt fonts with
`pyfiji.ui.fonts.ij_font`, which calls `setPixelSize`. Never `setPointSize`: at
96 dpi that produces a 20 px em from a 15 and inflates every derived dimension
by 4/3.

Verified against `arial.ttf` parsed byte-wise — at a 15 px em the TTF gives
ascent 13.58, descent 3.18, height 17.25, advance('n') 8.34; Qt's
`setPixelSize(15)` reports 14 / 3 / 17 / 8, and `setPointSize(15)` reports
18 / 4 / 22 / 11.
"""

# Arial is proprietary and cannot be bundled. Liberation Sans is metric-compatible
# with it (SIL OFL 1.1, so redistributable) and is ij1's OWN nominated substitute
# — FontUtil.getSimilarFontsList returns
#   {"Arial", "Helvetica", "Helvetica Neue", "Liberation Sans", "SansSerif"}
# at ij/util/FontUtil.java:47-48. The order below is that list narrowed to faces
# that are metric-compatible with Arial, so a substitution changes letterforms but
# never a dimension.
#
# Deliberately no generic family at the end: ij1's author warns in the same file
# that Java's logical "SansSerif" has "significantly different metrics" from the
# rest and should be a last resort.
UI_FONT_FAMILIES = ("Arial", "Liberation Sans", "Helvetica")

MONO_FONT_FAMILIES = ("Courier New", "Liberation Mono", "Courier")
SERIF_FONT_FAMILIES = ("Times New Roman", "Liberation Serif", "Times")

# --------------------------------------------------------------------------
# Sizes, in pixels, at gui.scale 1.0
# --------------------------------------------------------------------------
# The full table with one citation per row is in docs/wayfinder/font-faces.md.
# Only the sizes something currently draws with live here; the rest arrive with
# the surfaces that need them.

#: ImageWindow.drawInfo, ImageWindow.java:298-302 — and this one is an ABSENCE,
#: not a literal. At scale 1.0 the `if (SCALE>1.0)` branch is skipped and the
#: subtitle inherits the Graphics default, which the JDK fixes at
#: `new Font(Font.DIALOG, Font.PLAIN, 12)` (sun/java2d/SunGraphics2D.java:211,
#: identical in jdk8u). Hence 12, not the 9 an earlier version of this code used.
INFO_LINE_FONT_SIZE = 12

#: ImageCanvas.java:386 — smallFont, for overlay and ROI labels.
SMALL_FONT_SIZE = 9
