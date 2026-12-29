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

**Those are Arial's numbers, and ij1 never asks for Arial.** It asks for
`SansSerif`, which resolves to Arial for *glyphs* and to something else entirely
for *metrics* — `FontMetrics` at a 15 px em reports 16 / 4 / 20 rather than
14 / 3 / 17. See `java_font_metrics` below (#18), which is where that comes from
and what to use wherever a dimension is derived rather than drawn.
"""
import base64
import pathlib
import struct
import zlib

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


# --------------------------------------------------------------------------
# What FontMetrics reports, which is not what the face says (#18)
# --------------------------------------------------------------------------
# Wherever ij1 derives a dimension from `FontMetrics` rather than drawing to a
# transcribed constant, THESE are the numbers, and they are 2-3 px larger than the
# ones Qt reports for the face that actually draws the glyphs. Two independent
# mechanisms, both read from jdk8u rather than fitted to the observations:
#
# 1. A LOGICAL FAMILY IS A COMPOSITE, AND ONLY ITS FIRST FEW SLOTS DEFINE METRICS.
#    `new Font("SansSerif", ...)` is a `CompositeFont` of fifteen physical faces on
#    this desktop. `CompositeStrike.getFontMetrics` merges slots `0` through
#    `numMetricsSlots` and `StrikeMetrics.merge` takes the **max** of ascent,
#    descent and leading; the rest are fallback slots and contribute nothing
#    ("Only the first numMetricsSlots slots are used for font metrics",
#    CompositeFont.java:82-85). `sequence.allfonts=alphabetic/default,dingbats,symbol`
#    makes those three Arial, Wingdings and **Symbol** — and Symbol is the tallest,
#    so the ascent of every ij1 label comes from a face whose glyphs ij1 never
#    draws. `allfonts.symbols=Segoe UI Symbol` is taller still at 2210/2048, and is
#    correctly absent: the plural key belongs to the *fallback* sequences.
#
# 2. FONTMETRICS ROUNDS UP, WITH A 0.95 DEAD ZONE. `roundingUpValue = 0.95f`, and
#    each public accessor is `(int)(roundingUpValue + <float>)` — a ceiling that
#    stops just short of one. That alone puts Arial's own descent at 4 where Qt and
#    GDI both say 3, so even a physical-face target would not have matched.
#
# The scaling underneath is plain linear — `hhea` value times size over unitsPerEm,
# with no grid-fitting — which is why hinting moves none of this and why the whole
# rule is exact arithmetic rather than a table. `tools/text_diff.py --metrics`
# checks it against Java2D's own answers, and the tests assert every size 1..64 px.
#
# Line numbers are from the openjdk/jdk8u mirror's master. Fiji bundles 8u322; the
# files are stable across the release, but read them as file+method citations first
# and line numbers second, the same reading rule the UI inventory carries for 1.54u.

#: `hhea` ascender / -descender / lineGap in 2048ths of an em, parsed byte-wise from
#: the faces `fontconfig.properties` names. Arial's 2048 is its own unitsPerEm;
#: Courier New and Times New Roman are likewise 2048, so these are verbatim.
METRICS_SLOTS_2048 = {
    "Arial": (1854, 434, 67),
    "Wingdings": (1841, 432, 0),
    "Symbol": (2059, 450, 0),
    "Courier New": (1705, 615, 0),
    "Times New Roman": (1825, 443, 87),
}

#: `sequence.allfonts=alphabetic/default,dingbats,symbol` (fontconfig.properties:189)
#: with `allfonts.dingbats=Wingdings` and `allfonts.symbol=Symbol` (lines 40, 42).
#: Every logical family shares the last two and differs only in its alphabetic slot,
#: which is the same mapping the module docstring quotes.
METRICS_SLOTS = {
    "SansSerif": ("Arial", "Wingdings", "Symbol"),
    "Dialog": ("Arial", "Wingdings", "Symbol"),
    "Monospaced": ("Courier New", "Wingdings", "Symbol"),
    "Serif": ("Times New Roman", "Wingdings", "Symbol"),
}

UNITS_PER_EM = 2048

#: `java.awt.Font`'s own fallback family. A `Font` built with a name the JVM has neither as a
#: logical family nor as an installed face reports `getFamily() == "Dialog"` — measured, not
#: read: `new Font("SanSerif", PLAIN, 14).getFamily()` answers `Dialog` under the JRE Fiji
#: bundles. `Dialog` is also what `SunGraphics2D`'s default font is, which is why
#: `INFO_LINE_FONT_SIZE` above cites it.
JAVA_DEFAULT_FAMILY = "Dialog"


def resolve_family(family):
    """What `java.awt.Font` makes of a family name — **unknown becomes `Dialog`.**

    Added by [#378](https://github.com/aseeber/PyFiji/issues/378) because ij1 asks for a
    family that does not exist: `ScaleBar.java:296` and `:418` both spell `"SanSerif"`, one
    `s` short, so every non-serif scale bar is laid out in the default font rather than in
    the sans one. On the Windows target ADR 0001 pins that costs nothing — `dialog` and
    `sansserif` both resolve to Arial (module docstring, ADR 0003) — and the point of
    resolving rather than special-casing is that the *next* misspelling gets the same answer
    for the same reason.

    A name this module has metrics for is returned unchanged, which covers the four logical
    families and the five physical faces. Everything else is `Dialog`, including a real font
    installed on the machine that PyFiji has no measurement for: that is a narrower claim
    than Java's — Java would find the installed face — and it is the honest one here, since
    a face with no row in `METRICS_SLOTS_2048` has no numbers either way.
    """
    if family in METRICS_SLOTS or family in METRICS_SLOTS_2048:
        return family
    return JAVA_DEFAULT_FAMILY


#: The families `advances` and `glyph_ink` answer from their `SansSerif` rows.
#:
#: **An equivalence that was measured and not assumed.** `SansSerif` and `Dialog` are two
#: different logical composite fonts; that they report the same advances and the same glyph
#: pixel boxes is a fact about this JVM's `fontconfig.properties`, where both name Arial as
#: their alphabetic face. `tools/scale_bar_reference.js`'s `typo` group is the measurement —
#: `getStringWidth` under both spellings over 144 (size, style, label) combinations, **0
#: differing cells** — and `SanSerif` is in the tuple because that is the spelling ij1
#: actually uses and it resolves to `Dialog`.
#:
#: Deliberately not a general alias table: `Monospaced` and `Serif` are absent, so asking for
#: either still returns `None` rather than SansSerif's numbers wearing another name.
#: `"Helvetica"` is included because OpenJDK 8u322 maps AWT 1.0 `"Helvetica"` directly to
#: `"SansSerif"` (`new Font("Helvetica", PLAIN, 12).getFamily() == "SansSerif"`, identical
#: ascent/descent/height/advances — used by `GelAnalyzer.outlineLanes`).
SANS_EQUIVALENT_FAMILIES = ("SansSerif", "Dialog", "SanSerif", "Helvetica")
SERIF_EQUIVALENT_FAMILIES = ("Serif", "Times New Roman")


def _measured_face(family):
    """The key the measured tables are stored under, for a family measured equal to it."""
    if family in SANS_EQUIVALENT_FAMILIES or family == "Arial":
        return "SansSerif"
    if family in SERIF_EQUIVALENT_FAMILIES:
        return "Serif"
    return family


def metrics_em(family="SansSerif"):
    """The per-2048 triple `FontMetrics` is built from, for a logical family.

    `StrikeMetrics.merge`, StrikeMetrics.java:128-149 — max of each term
    independently, so the three can and do come from different faces. For
    `SansSerif` that is Symbol's 2059 and 450 with Arial's 67 line gap; for
    `Monospaced`, Symbol's ascent above Courier New's much deeper 615 descent.

    A physical face name is accepted too, and simply returns its own triple —
    which is what ij1 gets when a user picks a real face in a font dialog.

    **A name that is neither becomes `Dialog`**, which is `java.awt.Font`'s own rule and
    `resolve_family`'s whole subject. Added by #378, whose row asks for `"SanSerif"`.
    """
    family = resolve_family(family)
    slots = METRICS_SLOTS.get(family)
    if slots is None:
        return METRICS_SLOTS_2048[family]
    return tuple(max(METRICS_SLOTS_2048[s][i] for s in slots) for i in range(3))


def java_font_metrics(size, family="SansSerif"):
    """`FontMetrics.getAscent/getDescent/getLeading/getHeight` at a pixel size.

    FontDesignMetrics.java:118 and 554-588, transcribed:

        private static float roundingUpValue = 0.95f;
        public int getAscent()  { return (int)(roundingUpValue + this.ascent); }
        public int getDescent() { return (int)(roundingUpValue + this.descent); }
        public int getLeading() { return (int)(roundingUpValue + descent + leading)
                                       - (int)(roundingUpValue + descent); }
        public int getHeight()  { return getAscent()
                                       + (int)(roundingUpValue + descent + leading); }

    Leading is a **residual** and height is the sum of two separately rounded
    terms, not of three — the JDK's own comment says why: clients use the ascent to
    pick a baseline, so the height has to leave whole-pixel room below it. Deriving
    leading directly from the line gap gets a different answer at 13 px and again at
    17, which is the trap this shape exists to avoid.

    Returns a plain 4-tuple in `FontMetrics`' own order.
    """
    asc, desc, gap = metrics_em(family)
    a = asc * size / UNITS_PER_EM
    d = desc * size / UNITS_PER_EM
    below = int(0.95 + d + gap * size / UNITS_PER_EM)
    ascent, descent = int(0.95 + a), int(0.95 + d)
    return ascent, descent, below - descent, ascent + below


# --------------------------------------------------------------------------
# What one character advances by, which no formula reproduces (#60)
# --------------------------------------------------------------------------
# Everything above is exact arithmetic over two numbers parsed out of a font file.
# This is not, and the difference is the point: `FontMetrics`' *vertical* numbers come
# from `hhea` scaled linearly, but an **advance width** is grid-fitted through the
# face's own hinting bytecode before it is reported. So there is no `round(hmtx * size
# / unitsPerEm)` that agrees:
#
#     size:      9  10  11  12  13  14  15  16  17  18  19  20  24  30  40  48  60
#     PLAIN:    40  10  64  23  30  31  47  47  42  28  51  29  39  44  36  26  21
#     BOLD:     55   9  44  42  28  33  28  17  31  24  28  25  17  19  31  17  15
#                          (characters out of 224 the linear model gets wrong)
#
# and the error does not shrink with size — `"!"` at 40 px is 14 where linear says 11.
# Running the hinting engine is not something to reimplement, so the numbers are
# **measured** from the JVM Fiji bundles and shipped as `font_advances.txt`, the same
# shape `dicom_dictionary.txt` takes for the same reason: `src/` needs it at run time.
#
# `tools/roi_bounds_reference.js` writes it and `tools/roi_bounds_survey.py --check`
# checks it. Extending it to a size or style not in the table means running the probe;
# guessing one would be the twenty-first caution with a font in it.
#
# **This module raises nothing, and imports nothing from this package.** One of the two
# reasons has since expired and the other is the real one, which is worth separating rather
# than leaving as one argument. The expired one: `ui/fonts.py` depends on this module, so
# taking `image_converter.NotTranscribed` would have dragged the whole conversion graph into
# the UI layer for one exception class — and #118 moved that class to `ij1/shortfall.py`,
# which imports nothing, so it would now cost one module. The one that survives is
# **the measurer is not the refuser**: `advances` returns `None` for a combination nobody
# measured, which is a fact about the table, and the caller decides whether that is fatal.
# `ij1/text_roi.py` is the caller, and its `NotTranscribed` is what `Executer` reports.
# (`pathlib`, added with the table below, is stdlib and costs nothing.)

_ADVANCES_ASSET = pathlib.Path(__file__).with_name("font_advances.txt")

_ADVANCES: dict[tuple[str, str, int], tuple[int, tuple[int, ...]]] | None = None


def _load_advances():
    global _ADVANCES
    if _ADVANCES is None:
        table = {}
        with _ADVANCES_ASSET.open(encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("#") or line.startswith("family\t"):
                    continue
                family, style, size, first, payload = line.rstrip("\n").split("\t")
                table[(family, style, int(size))] = (
                    int(first), tuple(int(v) for v in payload.split(",")))
        _ADVANCES = table
    return _ADVANCES


def advances(size, style="PLAIN", family="SansSerif"):
    """`(first_code_point, per-code-point advances)`, or `None` if unmeasured.

    `None` rather than a raise, and rather than a fallback: see the note above. A caller
    that treated a missing row as "close enough to the nearest size" would be inventing
    a number Fiji can disagree with, which is the whole failure mode the table exists to
    avoid.
    """
    face = _measured_face(family)
    if face == "Serif":
        return _load_serif()["adv"].get((style, int(size)))
    return _load_advances().get((face, style, int(size)))


def java_string_bounds_width(text, size, style="PLAIN", family="SansSerif"):
    """`TextRoi.stringWidth`, `TextRoi.java:544-547` — an **unrounded double**.

        double stringWidth(String s, FontMetrics metrics, Graphics g) {
            java.awt.geom.Rectangle2D r = metrics.getStringBounds(s, g);
            return r.getWidth();
        }

    **This is the method `updateBounds` calls, and it is not `FontMetrics.stringWidth`.**
    That one (`FontDesignMetrics:459-486`) sums the same float advances and rounds the total
    with `(int)(0.5 + width)`; this one returns the sum. An earlier version of this function
    transcribed the rounding one and cited it, which code review caught — the two agree on
    every string in evidence and would part company on a face whose advances are not
    grid-fitted, where a fractional sum would be rounded down here and ceilinged by
    `Roi.setBounds` there.

    Both were driven on the real `TextRoi` to settle which is which: `stringWidth` is
    declared `double`, and all three spellings return 269 for the `HeLa Cells` line because
    every measured advance is an integer (`roi-bounds-metrics.tsv`'s `nonIntegral` column is
    0 for all 114 rows). So the difference is unobservable *here* and the citation still has
    to name the method on the path.

    Returns `None` when the (family, style, size) has no measured row, or when the text uses
    a code point outside it — see `advances`. A character outside the range must **not** be
    skipped: it would silently measure a glyph as zero-width.
    """
    row = advances(size, style, family)
    if row is None:
        return None
    first, table = row
    total = 0.0
    for ch in text:
        i = ord(ch) - first
        if not 0 <= i < len(table):
            return None
        total += table[i]
    return total


def font_metrics_string_width(text, size, style="PLAIN", family="SansSerif"):
    """`FontMetrics.stringWidth` — FontDesignMetrics.java:459-486, `(int)(0.5 + width)`.

    **This is not `ImageProcessor.getStringWidth` and the two differ by a pixel often
    enough to move a label.** `getStringWidth` takes the larger of the advance sum and the
    rasterized ink box (`ImageProcessor.java:1602-1609`, `image_processor.get_string_width`);
    this one rounds the advance sum alone and never looks at the ink. A caller has to use
    the one ij1 uses at that statement: `ij.plugin.SurfacePlotter` asks
    `ip.getFontMetrics().stringWidth(s)` at `:278`, `:301`, `:305`, `:312`, `:318` and
    `:368` — every width in the class — while `ij.plugin.ScaleBar` asks `getStringWidth`.

    Measured consequence: the Surface Plot z-axis labels are placed at `p1x - 18 - w`, and
    building the class on `getStringWidth` put all four captions **one pixel left** of where
    ij1 draws them on every row of `docs/wayfinder/surface-plot-axis.tsv`. The digest said
    so; nothing smaller would have.

    `None` outside the measured table, by `advances`' rule.
    """
    width = java_string_bounds_width(text, size, style, family)
    if width is None:
        return None
    return int(0.5 + width)


def swing_label_baseline(box_h, size, family="SansSerif"):
    """Where a `JLabel` with `VerticalAlignment.CENTER` puts its baseline.

    ij1's status line is one — `private JLabel statusLine` (ImageJ.java:113,177) —
    so this is the one surface in the current application whose text position is
    laid out from the numbers above rather than from a measured constant.

        textR.height = fm.getHeight();                        SwingUtilities:1030
        dy = (viewR.y + (viewR.height / 2))
             - (labelR_y + (labelR_height / 2));              SwingUtilities:1093
        int textY = paintTextR.y + fm.getAscent();            BasicLabelUI:195

    Two separate truncating divisions, not one of the difference, which is what
    makes the odd box heights come out where they do.

    **Qt lands on the same integer, and it is a cancellation rather than
    agreement.** Qt centres the line box by its own *height*, and its ascent is 2 px
    smaller here while its height is 3 px smaller — two wrong numbers whose errors
    cancel. Measured to hold at every box height from 13 to 32 px at this size, so
    the 18 px box Fiji actually uses is not a lucky one. Pinned by test all the same,
    because nothing about it is robust: change the status font size and the two
    formulas can part company with no other symptom.

    Qt's half of that comparison is **rendered and read back**, never modelled — the
    obvious `round((box_h - height) / 2)` reports four spurious disagreements in
    Python, whose `round` is banker's where Qt's is not. Same trap as
    `menus.menu_font_size` and `image_canvas.off_screen_x2`, and it caught this
    function's first draft.

    Both divisions floor rather than round, and Java's `/` on positive ints
    truncates, so `//` is the faithful operator here and not merely the closest one.
    """
    ascent, _, _, height = java_font_metrics(size, family)
    return box_h // 2 - height // 2 + ascent


# --------------------------------------------------------------------------
# The rasterized ink box, which is the other half of a string width (#378)
# --------------------------------------------------------------------------
# `advances` above answers *how far the pen moves*, and that is not what
# `ImageProcessor.getStringWidth` returns:
#
#     Rectangle2D rect = getStringBounds(s);              ImageProcessor.java:1602-1609
#     return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
#                          rect.getX() + rect.getWidth());
#
# The second term is `font.createGlyphVector(...).getPixelBounds(...)` (`:1613-1618`) — the
# box the glyphs' **rasterized pixels** occupy — and ij1's own comment says why both are
# needed: the advance box "often underestimates the width" and the pixel box "does not
# include the full character width of e.g. the '1' character". Measured on the pinned
# target, the ink term is the larger on **71 of the 144** (size, style, label) combinations
# a scale bar can reach -- by one pixel, and by two for a bold `WWW` and for the Angstrom
# sign. Read that 71 off `tests/test_scale_bar.py`, which derives it: an earlier draft of
# this sentence said 33, taken from a scratch probe that had set a font without then
# calling `setAntialiasedText`, so the two smallest sizes were measured in the wrong half
# of the table. #195's lesson again -- a number is only as fresh as the thing that last
# produced it, and a probe is never that thing.
#
# **#18 declined to reimplement the hinting engine and this does not reopen that.** The
# numbers below are measured exactly as the advances were. What makes a *per-character*
# table enough for a *string* is a property that had to be measured rather than assumed:
# the ink box of a string is the union of its glyphs' boxes placed at integer advances,
# with an ink-less glyph taking no part -- of which this face has none, see `glyph_ink`.
# `tools/glyph_ink_reference.js` rebuilds both edges
# from this table for 400 random strings per row and got **0 disagreements out of 30,400**,
# and the same run rebuilt the whole of `getStringWidth` with 0 out of 30,400.
#
# **Antialiasing is a key here and is a key of no other font table in this package**, because
# the glyph vector is built from the `FontRenderContext` that `setupFontMetrics` put the
# antialiasing hint into (`:1411`). The advance does not move with it; every one of these
# numbers does. `image_processor.antialiased_text` is what decides the flag, and it is not
# simply "large font": it depends on the processor's pixel type and display range.

_INK_ASSET = pathlib.Path(__file__).with_name("glyph_ink.txt")

_INK: dict[tuple[str, int, bool], tuple[int, tuple[tuple[int, int] | None, ...]]] | None = None


def _load_ink():
    global _INK
    if _INK is None:
        table = {}
        with _INK_ASSET.open(encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("#") or line.startswith("style\t"):
                    continue
                style, size, aa, first, payload, vpayload = line.rstrip("\n").split("\t")
                boxes, vboxes = [], []
                for token, out in ((payload, boxes), (vpayload, vboxes)):
                    for piece in token.split(","):
                        if piece == "-":
                            out.append(None)
                        else:
                            lo, hi = piece.split(":")
                            out.append((int(lo), int(hi)))
                table[(style, int(size), aa == "true")] = (
                    int(first), tuple(boxes), tuple(vboxes))
        _INK = table
    return _INK


def glyph_ink(size, style="PLAIN", antialiased=True, family="SansSerif"):
    """`(first_code_point, per-code-point (left, right) ink box or None)`, or `None`.

    `None` for a combination nobody measured, for `advances`' reason and by the same rule:
    the two tables carry the **same** (style, size) domain deliberately, so a caller that
    has one always has the other and there is no half-answered size.

    **The per-entry `None` is the empty-box encoding and no entry in this table uses it**,
    which is a measurement and was a surprise. `GlyphVector.getPixelBounds` of a space is
    not empty on this face: it comes back `(-1, 2)` at BOLD 14 antialiased and `(0, 1)`
    without, so the glyph has ink where the letterform has none. Over all 76 rows and
    17,024 code points the count of empty boxes is **0**, asserted in
    `tests/test_scale_bar.py`. The encoding stays because it is the rasterizer's own answer
    shape rather than this face's — a second face measured into this table could use it, and
    `string_pixel_bounds`' union is written for both cases — but nothing here reaches it
    today, and a reader should know that rather than infer a mechanism from a branch
    (`CONTEXT.md`'s twelfth caution).

    For `Serif` / `Times New Roman`, headless-exact `antialiased=False` boxes are carried
    in `glyph_serif.txt` (`antialiased=True` LCD_HRGB requires headful GDI ClearType and
    remains `None`).

    The asset gained a sixth column with
    [#570](https://github.com/aseeber/PyFiji/issues/570) and this function's answer did not
    change shape: the vertical pair is `glyph_ink_v`'s, because every caller of this one
    wants a width and a caller handed four numbers where it asked for two unpacks the wrong
    ones silently.
    """
    face = _measured_face(family)
    if face == "Serif":
        if bool(antialiased):
            return None
        row = _load_serif()["ink_off"].get((style, int(size)))
        return None if row is None else (row[0], row[1])
    if face != "SansSerif":
        return None
    row = _load_ink().get((style, int(size), bool(antialiased)))
    return None if row is None else (row[0], row[1])


def glyph_ink_v(size, style="PLAIN", antialiased=True, family="SansSerif"):
    """`(first_code_point, per-code-point (top, bottom) ink box or None)`, or `None`.

    The other two numbers of the `Rectangle` `glyph_ink` takes the first two of, measured by
    the same pass of `tools/glyph_ink_reference.js` and thrown away until
    [#570](https://github.com/aseeber/PyFiji/issues/570) needed them.
    [#378](https://github.com/aseeber/PyFiji/issues/378) kept the horizontal half because
    `getStringWidth` was the only reader it had; `ij.gui.Plot` is a reader of the other half
    at both of its text sites, and a plot measured without it can size its text and not place
    it.

    **The origin is the glyph vector's, not the image's**: `ImageProcessor.java:1614` asks
    `getPixelBounds(null, 0f, -fontMetrics.getDescent())`, so `top` is counted from a
    baseline already moved up by the descent and is negative for everything that rises above
    it. A digit at PLAIN 14 antialiased is `(-13, -3)`: ten rows of ink ending three rows
    above that shifted origin.
    """
    face = _measured_face(family)
    if face == "Serif":
        if bool(antialiased):
            return None
        row = _load_serif()["ink_off"].get((style, int(size)))
        return None if row is None else (row[0], row[2])
    if face != "SansSerif":
        return None
    row = _load_ink().get((style, int(size), bool(antialiased)))
    return None if row is None else (row[0], row[2])


def string_pixel_bounds(text, size, style="PLAIN", antialiased=True, family="SansSerif"):
    """`ImageProcessor.getStringBounds`'s x and right edge — `(x, x + width)`, or `None`.

    `ImageProcessor.java:1613-1618`, whose `Rectangle2D` is a `GlyphVector.getPixelBounds`
    and whose y offset (`-fontMetrics.getDescent()`) moves nothing horizontal. Only the
    horizontal pair is returned because only the horizontal pair is read: `getStringWidth`
    takes `getX() + getWidth()` and nothing in this package asks for the other two.

    The union is taken over glyphs **that have ink**, with the pen advancing across every
    glyph whether or not it contributes a box. On this face nothing is skipped, because
    nothing is ink-less — see `glyph_ink`, and note what that does to a **trailing space**:
    `"12 "` is a pixel wider than `"12"` rather than the same width, since the space's own
    box extends past the digits. That matters here rather than in the abstract, because
    `ij.plugin.ScaleBar`'s label is `d2s(width, digits) + " " + unit` and an image whose unit
    string is empty produces exactly that trailing space.

    A "take the last glyph's box" shortcut would agree on every string in evidence for the
    same reason, and is still not written: it is wrong the moment a face has an ink-less
    glyph or a negative right side bearing, and the union costs one comparison.

    `None` when the (style, size, antialiased) row is unmeasured **or** when the text uses a
    code point outside it, which is `java_string_bounds_width`'s rule and for its reason: a
    character silently measured as zero-width is a wrong answer wearing a right one.

    Returns `(0, 0)` for a string with no ink at all, which is what `getPixelBounds` of an
    empty glyph vector gives.
    """
    ink = glyph_ink(size, style, antialiased, family)
    adv = advances(size, style, family)
    if ink is None or adv is None:
        return None
    first, boxes = ink
    adv_first, table = adv
    pen = 0
    left = right = None
    for ch in text:
        i = ord(ch) - first
        j = ord(ch) - adv_first
        if not (0 <= i < len(boxes) and 0 <= j < len(table)):
            return None
        box = boxes[i]
        if box is not None:
            lo, hi = pen + box[0], pen + box[1]
            left = lo if left is None or lo < left else left
            right = hi if right is None or hi > right else right
        pen += table[j]
    return (0, 0) if right is None else (left, right)


def string_pixel_rect(text, size, style="PLAIN", antialiased=True, family="SansSerif"):
    """The whole of `ImageProcessor.getStringBounds` — `(x, y, width, height)`, or `None`.

    **`family` moves only `y`, and by an identity rather than a second table.**
    `ImageProcessor.java:1614` is `gv.getPixelBounds(null, 0f, -fontMetrics.getDescent())`,
    so the family enters this rectangle at exactly one place: the translation. The asset is
    measured on a `SansSerif` processor, whose composite descent at 14 px is 4 where Arial's
    own is 3 (`metrics_em` — the composite takes Symbol's 450/2048 and the physical face its
    own 434), and `ij.gui.Plot` asks `FontUtil.getFont("Arial", …)` at `Plot.java:189` where
    every other row in this port asks for `SansSerif`. The glyphs are the same glyphs —
    ADR 0003, and `docs/wayfinder/plot-reference.tsv`'s `family` group re-measures it here
    through `getStringBounds` itself — so the box is the same box one pixel lower.
    Graded rather than argued: that group drives ij1's own `getStringBounds` under both
    spellings and the port reproduces both.

    `string_pixel_bounds` with the vertical union beside it, which needs no pen: glyphs
    advance in x and not in y, so the box's top is the minimum of the inked glyphs' tops and
    its bottom is the maximum of their bottoms, with the same glyphs taking part in both.
    Graded where it is produced — `tools/glyph_ink_reference.js`'s `decomposeV` counter, 0
    disagreements over 30,400 strings, refused by `scale_bar_survey.py --measure-ink`.

    `Rectangle(x, y, width, height)` and not the four edges, because every caller is reading
    ij1's own `Rectangle` through ij1's own field names: `Plot.java:2623` wants `rect.y` and
    `rect.height`, `:2874-2876` want `rect.width` and `rect.height`, and `:2902-2903` copy
    the whole box and shift its `y`.

    Returns `(0, 0, 0, 0)` for a string with no ink at all, matching
    `string_pixel_bounds`' `(0, 0)`, and `None` on an unmeasured row or an outside code
    point for its reason.
    """
    ink = glyph_ink(size, style, antialiased, family)
    inkv = glyph_ink_v(size, style, antialiased, family)
    adv = advances(size, style, family)
    if ink is None or inkv is None or adv is None:
        return None
    first, boxes = ink
    _vfirst, vboxes = inkv
    adv_first, table = adv
    pen = 0
    left = right = top = bottom = None
    for ch in text:
        i = ord(ch) - first
        j = ord(ch) - adv_first
        if not (0 <= i < len(boxes) and 0 <= j < len(table)):
            return None
        box = boxes[i]
        if box is not None:
            lo, hi = pen + box[0], pen + box[1]
            left = lo if left is None or lo < left else left
            right = hi if right is None or hi > right else right
            vlo, vhi = vboxes[i]
            top = vlo if top is None or vlo < top else top
            bottom = vhi if bottom is None or bottom < vhi else bottom
        pen += table[j]
    if right is None:
        return 0, 0, 0, 0
    base_family = "Serif" if _measured_face(family) == "Serif" else "SansSerif"
    shift = java_font_metrics(size, base_family)[1] - java_font_metrics(size, family)[1]
    return left, top + shift, right - left, bottom - top


# --------------------------------------------------------------------------
# Which pixels inside that box are inked, and by how much (#563)
# --------------------------------------------------------------------------
# The third table, and the one the two above exist beside rather than instead of.
# `font_advances.txt` is how far the pen moves; `glyph_ink.txt` is the box the ink lands
# in; neither says which pixels inside the box are inked. `ImageProcessor.drawString`
# (`ImageProcessor.java:1425-1467`) needs exactly that, because it draws the string into a
# `BufferedImage` through a `Graphics2D` and copies the pixels back — so five menu rows
# end in a digest that includes text and a near miss is a miss.
#
# **The coverage is quantised, which is what makes the asset small enough to ship.** Java2D
# hands out no coverage, so `tools/glyph_pixels_reference.js` recovers it: one glyph over all
# 256 backgrounds gives every subpixel a 256-long curve, and the number of *distinct* curves
# is the number of levels the rasterizer can emit. Measured over six glyphs at six
# (style, size) pairs it is **2** with antialiasing off and **7** with it on, and the same
# levels in every glyph — `glyph-pixels-env.tsv` carries both counts, derived on the run that
# wrote the table rather than asserted here.
#
# **The blend is a table and not a formula**, which is `font_advances.txt`'s own finding one
# level down. The antialiased arm composites the glyph over the *cropped destination*
# (`:1458-1462`), so the port needs the arithmetic as well as the coverage; Java2D
# gamma-corrects LCD text, so it is not linear in the background, and a sweep of gamma from
# 1.0 to 2.2 left a worst residual of 4 at every gamma tried. `text_blend.txt` ships values.
#
# **The foreground is black and that is the whole domain of the blend.** Every row that
# reaches `drawString` on the pinned target draws black ink (`HistogramPlot.java:242`,
# `SurfacePlotter.java:266` and `:394`). `text_blend` answers `None` for any other ink and
# the caller raises, which is `advances`' rule and not a new one.
#
# **It decomposes, and that was not safe to assume.** A per-character table is only enough
# for a string if Java2D composites glyphs independently at integer origins —
# `glyph_ink.txt` measured that for the *boxes*, and the antialiased arm is
# `VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:26`) whose filter kernel spans its
# neighbours, so the pixels could have bled where the boxes did not. Measured: whole strings
# drawn both ways and diffed per pixel, **0 differing out of 2,400**.
#
# The levels come back as `bytes` rather than as an array because this module still imports
# nothing but `pathlib` — see the note above `advances`. `image_processor` takes the
# `memoryview` it wants.

_PIXELS_ASSET = pathlib.Path(__file__).with_name("glyph_pixels.txt")
_BLEND_ASSET = pathlib.Path(__file__).with_name("text_blend.txt")

_DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
_DIGIT_VALUE = {c: i for i, c in enumerate(_DIGITS)}

_PIXELS: dict | None = None
_BLEND: dict | None = None
_KEY_BG: dict | None = None


def _load_pixels():
    global _PIXELS
    if _PIXELS is None:
        table = {}
        with _PIXELS_ASSET.open(encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("#") or line.startswith("style\t"):
                    continue
                style, size, aa, first, payload = line.rstrip("\n").split("\t")
                glyphs = []
                for token in payload.split("|"):
                    if token == "-":
                        glyphs.append(None)
                        continue
                    head, levels = token.split(":")
                    x, y, w, h, mode = head.split(",")
                    glyphs.append((int(x), int(y), int(w), int(h), mode == "g",
                                   bytes(_DIGIT_VALUE[c] for c in levels)))
                table[(style, int(size), aa == "true")] = (int(first), tuple(glyphs))
        _PIXELS = table
    return _PIXELS


def _load_blend():
    global _BLEND, _KEY_BG
    if _BLEND is None:
        table: dict[tuple[bool, int], list] = {}
        with _BLEND_ASSET.open(encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("#") or line.startswith("aa\t"):
                    continue
                if line.startswith("keyBackground\t"):
                    _, off, on = line.rstrip("\n").split("\t")
                    _KEY_BG = {False: int(off), True: int(on)}
                    continue
                aa, fg, level, out = line.rstrip("\n").split("\t")
                row = bytes(int(v) for v in out.split(","))
                assert len(row) == 256, (aa, fg, level)
                table.setdefault((aa == "true", int(fg)), []).append((int(level), row))
        _BLEND = {k: tuple(r for _, r in sorted(v)) for k, v in table.items()}
    return _BLEND


def glyph_pixels(size, style="PLAIN", antialiased=True, family="SansSerif"):
    """`(first_code_point, per-code-point glyph or None)`, or `None` if unmeasured.

    A glyph is `(x, y, w, h, greyscale, levels)`. `x, y` are the ink box's top-left
    **relative to the pen at the baseline**, so they are usually negative in `y` and may be
    negative in `x` for a glyph with a negative left side bearing. `levels` is one byte per
    subpixel in row-major order — one per pixel when `greyscale`, else three in R, G, B
    order — and each byte indexes `text_blend`'s row for the same `antialiased`.

    **The domain is narrower than `advances`' and `glyph_ink`'s, deliberately**, and this is
    the one place in this module where the three tables do not answer together. A box is four
    integers; a glyph's pixels are up to three levels per pixel of that box, so the asset is
    three orders of magnitude larger and the grid is the sizes the rows that actually
    *rasterize* text reach: 12 (`HistogramPlot.java:34`), 14 (`SurfacePlotter.java:15`),
    18 (`StackLabeler`'s shipped default) and 9 (the overlay size). `None` outside it, and
    the caller raises — a caller that treated a missing size as the nearest one would be
    inventing pixels Fiji can disagree with, which is `advances`' rule and the reason the
    edge is worth having somewhere visible.

    For `Serif` / `Times New Roman`, headless-exact `antialiased=False` binary stencils are
    carried in `glyph_serif.txt` (`antialiased=True` LCD_HRGB remains `None`).
    """
    face = _measured_face(family)
    if face == "Serif":
        if bool(antialiased):
            return None
        return _load_serif()["pix_off"].get((style, int(size)))
    if face != "SansSerif":
        return None
    return _load_pixels().get((style, int(size), bool(antialiased)))


#: OpenJDK 8u322 `DrawGlyphListLCD.c` (`lcdTextContrast = 140`, `gamma = 1.4`) floor LUTs
#: and 7 non-zero LCD coverage levels. Verified at 0/4,096 diffs against `text_blend.txt`
#: (black and white, headful) and 0/9,583 diffs against live JDK 8u322 across arbitrary
#: non-corner 24-bit RGB inks over arbitrary backgrounds.
_LCD_GAMMA_LUT = tuple(int((i / 255.0) ** 1.4 * 255.0) for i in range(256))
_LCD_INV_GAMMA_LUT = tuple(int((i / 255.0) ** (1.0 / 1.4) * 255.0) for i in range(256))
_LCD_LEVEL_G = (0, 43, 84, 128, 170, 212, 255)
_LCD_IDENTITY = bytes(range(256))
_BLEND_CHANNEL_CACHE: dict[tuple[bool, int], tuple[bytes, ...]] = {}


def text_blend_channel(antialiased: bool = True, fg: int = 0) -> tuple[bytes, ...]:
    """Per-channel LCD / binary text compositing table for ANY 8-bit channel ink `fg`.

    Returns `(level0_row, level1_row, ...)` where each row is 256 bytes indexed by destination
    channel background `0..255`. For `antialiased=True`, computes OpenJDK 8u322's exact
    `DrawGlyphListLCD.c` (`gamma = 1.4` floor LUT + separate `MUL8` terms over the 7 non-zero
    LCD coverage levels); for `antialiased=False`, returns `(identity, constant(fg))`.
    Agrees bit-for-bit with `text_blend.txt` at `fg=0` and `fg=255` (0/4,096 diffs) and with
    live JDK 8u322 on arbitrary intermediate RGB inks.
    """
    aa = bool(antialiased)
    ch = int(fg) & 0xFF
    key = (aa, ch)
    cached = _BLEND_CHANNEL_CACHE.get(key)
    if cached is not None:
        return cached
    if not aa:
        res: tuple[bytes, ...] = (_LCD_IDENTITY, bytes([ch] * 256))
    else:
        gl = _LCD_GAMMA_LUT
        il = _LCD_INV_GAMMA_LUT
        g_fg = gl[ch]
        rows = [_LCD_IDENTITY]
        for g in _LCD_LEVEL_G:
            inv_g = 255 - g
            fg_term = (g_fg * g + 127) // 255
            rows.append(bytes(il[fg_term + (gl[bg] * inv_g + 127) // 255] for bg in range(256)))
        res = tuple(rows)
    _BLEND_CHANNEL_CACHE[key] = res
    return res


def text_blend(antialiased=True, foreground=0):
    """How a coverage level and a background make a pixel — `tuple[256-byte row]`, or `None`.

    Indexed by level, then by background value: `text_blend(aa, fg)[level][bg]` is what
    Java2D leaves where a subpixel of that coverage was composited over that background in
    that ink. Level 0 is no coverage and its row is the identity.

    **`foreground` is a packed RGB and two of them are measured** — `0` and `0xFFFFFF`,
    which are the two the rows draw: black at `HistogramPlot.java:242`,
    `SurfacePlotter.java:266` and `:394`, white at `SurfacePlotter.java:268`, the arm
    *Fill Plot Background with Black* takes. `None` for anything else, including a grey,
    which would need its own sweep of `tools/glyph_pixels_reference.js`. A coverage *level*
    is a property of the glyph and not of the ink, so both tables are indexed by the same
    level and `glyph_pixels.txt` stays one atlas.

    `ImageProcessor.drawString2`'s **non**-antialiased arm does not come through here at
    all: it builds a binary stencil and hands it to `fill`, so it draws in the processor's
    own fill value whatever that is, and only the antialiased arm needs a blend.
    """
    return _load_blend().get((bool(antialiased), int(foreground)))


def text_blend_key_background(antialiased=True):
    """The background `glyph_pixels.txt` was decoded over, and nothing else will do.

    **White is not it, and that is the finding.** The faintest non-zero coverage level
    composites over 255 to 255 — exactly what no coverage does — so a glyph decoded over a
    white background silently loses that level into level 0, and a `drawString` built on it
    reproduces every pixel of every string drawn on white while being out by one on the
    first row that crosses onto anything else. The level is not invisible everywhere: over
    200 it leaves 199.

    `tools/glyph_pixels_reference.js` searches for the brightest background at which every
    level composites to a *different* value and refuses the run if there is none. It is
    **254** antialiased and **255** not, and the two differ by exactly the level white
    cannot see.

    Anyone extending the atlas has to decode over this value. It is carried in the asset
    rather than spelled here, so the table and the number that decodes it cannot drift
    apart — `font_advances.txt`'s digest rule, one asset along.
    """
    _load_blend()
    return _KEY_BG[bool(antialiased)]


# ---------------------------------------------------------------------------
# The fifth table: greyscale glyph coverage, and the blend that is a formula
# ---------------------------------------------------------------------------
# `glyph_pixels.txt` is `VALUE_TEXT_ANTIALIAS_LCD_HRGB`, which is what
# `ij.util.Java2.setAntialiasedText` sets (`Java2.java:26`) and therefore what every caller
# of `ImageProcessor.drawString` gets. **Two rows reach Java2D's text without going through
# that helper**, and they get a different rasteriser: `LutViewer.java:50` names the
# greyscale `VALUE_TEXT_ANTIALIAS_ON` literally, and `ImagePlus.flatten:3233` sets
# `KEY_ANTIALIASING` ON and never names the text hint at all, so it stays at
# `VALUE_TEXT_ANTIALIAS_DEFAULT` and follows the shape hint down to the same place.
# `tools/glyph_grey_reference.js` measured those two settings against each other over
# **1,658,880 pixels and found 0 differing**, which is what makes this one table rather
# than two ([#629](https://github.com/aseeber/PyFiji/issues/629)).
#
# **AND THE LCD HINT IS ONLY LCD ON AN OPAQUE SURFACE**, which is the finding that reaches
# furthest. `SurfaceData.canRenderLCDText` requires `getTransparency() == OPAQUE`, so on a
# `TYPE_INT_ARGB` image `SunGraphics2D.getTextPipe` falls back to the greyscale renderer
# without saying so: the same reference measured `VALUE_TEXT_ANTIALIAS_LCD_HRGB` against
# `VALUE_TEXT_ANTIALIAS_ON` at **0 differing pixels on a translucent surface and 47,230 on
# an opaque one**, 39,420 of those with their three channels disagreeing. `flatten` makes
# exactly a `TYPE_INT_ARGB` (`ImagePlus.java:3231`), so **no overlay element drawn through
# it can be sub-pixel text whatever hint its own drawing code sets** — and `glyph_pixels.txt`
# is unreachable from there however the call gets made.
#
# **The encoding is a coverage byte and not a level index**, which is where this table parts
# company with its sibling's shape. The LCD rasteriser emits 8 distinct coverage curves, so
# one base-36 digit indexes a row of `text_blend.txt`; the greyscale one emits 253 distinct
# values over the probe set, which no single character can index.
#
# **And there is no blend table, because the blend is a formula** — the exact opposite of
# `text_blend.txt`'s own finding one rasteriser over, where Java2D gamma-corrects and no
# power law fits. `grey_blend` below is that formula and `blend.residual.srcOverMul8` in
# `docs/wayfinder/glyph-grey-env.tsv` is its worst residual over 35,389,440 measured cells.

_GREY_ASSET = pathlib.Path(__file__).with_name("glyph_pixels_grey.txt")
_SERIF_ASSET = pathlib.Path(__file__).with_name("glyph_serif.txt")
_ROTATED_GREY_ASSET = pathlib.Path(__file__).with_name("glyph_rotated_grey.txt")

_GREY: dict | None = None
_SERIF: dict | None = None
_ROTATED_GREY: dict | None = None


def _load_serif():
    """Load headless-exact `Serif` (`Times New Roman`) tables from `glyph_serif.txt`."""
    global _SERIF
    if _SERIF is None:
        adv: dict[tuple[str, int], tuple[int, tuple[int, ...]]] = {}
        ink_off: dict[tuple[str, int], tuple[int, tuple, tuple]] = {}
        pix_off: dict[tuple[str, int], tuple[int, tuple]] = {}
        grey: dict[tuple[str, int], tuple[int, tuple]] = {}
        if _SERIF_ASSET.exists():
            with _SERIF_ASSET.open(encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("#") or line.startswith("kind\t"):
                        continue
                    parts = line.rstrip("\n").split("\t")
                    kind, style, size_s, first_s = parts[0], parts[1], parts[2], parts[3]
                    key = (style, int(size_s))
                    first = int(first_s)
                    if kind == "adv":
                        adv[key] = (first, tuple(int(v) for v in parts[4].split(",")))
                    elif kind == "ink_off":
                        boxes, vboxes = [], []
                        for token, out in ((parts[4], boxes), (parts[5], vboxes)):
                            for piece in token.split(","):
                                if piece == "-":
                                    out.append(None)
                                else:
                                    lo, hi = piece.split(":")
                                    out.append((int(lo), int(hi)))
                        ink_off[key] = (first, tuple(boxes), tuple(vboxes))
                    elif kind == "pix_off":
                        glyphs = []
                        for token in parts[4].split("|"):
                            if token == "-":
                                glyphs.append(None)
                                continue
                            head, levels = token.split(":")
                            x, y, w, h, mode = head.split(",")
                            glyphs.append((int(x), int(y), int(w), int(h), mode == "g",
                                           bytes(_DIGIT_VALUE[c] for c in levels)))
                        pix_off[key] = (first, tuple(glyphs))
                    elif kind == "grey":
                        glyphs = []
                        for token in parts[4].split("|"):
                            if token == "-":
                                glyphs.append(None)
                                continue
                            head, coverage = token.split(":")
                            x, y, w, h = (int(v) for v in head.split(","))
                            glyphs.append((x, y, w, h, bytes.fromhex(coverage)))
                        grey[key] = (first, tuple(glyphs))
        _SERIF = {"adv": adv, "ink_off": ink_off, "pix_off": pix_off, "grey": grey}
    return _SERIF


def _load_grey():
    global _GREY
    if _GREY is None:
        table = {}
        with _GREY_ASSET.open(encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("#") or line.startswith("style\t"):
                    continue
                style, size, first, payload = line.rstrip("\n").split("\t")
                glyphs = []
                for token in payload.split("|"):
                    if token == "-":
                        glyphs.append(None)
                        continue
                    head, coverage = token.split(":")
                    x, y, w, h = (int(v) for v in head.split(","))
                    glyphs.append((x, y, w, h, bytes.fromhex(coverage)))
                table[(style, int(size))] = (int(first), tuple(glyphs))
        _GREY = table
    return _GREY


def cardinal_vertical_angle(angle: float) -> int | None:
    """Normalise an angle in degrees to `0`, `90`, or `270` if cardinal vertical, else `None`."""
    mod = float(angle) % 360.0
    if abs(mod) < 1e-9 or abs(mod - 360.0) < 1e-9:
        return 0
    if abs(mod - 90.0) < 1e-9:
        return 90
    if abs(mod - 270.0) < 1e-9:
        return 270
    return None


def _load_rotated_grey():
    """Load headless-exact 90°/270° rotated greyscale coverage from `glyph_rotated_grey.txt`."""
    global _ROTATED_GREY
    if _ROTATED_GREY is None:
        table: dict[tuple[str, str, int, int], tuple[int, tuple]] = {}
        if _ROTATED_GREY_ASSET.exists():
            with _ROTATED_GREY_ASSET.open(encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip() or line.startswith("#"):
                        continue
                    fam, style, size_s, ang_s, first_s, count_s, b64 = line.split()
                    raw = zlib.decompress(base64.b64decode(b64))
                    pos = 0
                    count = int(count_s)
                    glyphs = []
                    for _ in range(count):
                        gx, gy, gw, gh = struct.unpack_from(">bbBB", raw, pos)
                        pos += 4
                        if gw == 0 or gh == 0:
                            glyphs.append(None)
                        else:
                            n = gw * gh
                            glyphs.append((gx, gy, gw, gh, raw[pos:pos + n]))
                            pos += n
                    table[(fam, style, int(size_s), int(ang_s))] = (int(first_s), tuple(glyphs))
        _ROTATED_GREY = table
    return _ROTATED_GREY


def glyph_pixels_grey(size, style="PLAIN", family="SansSerif", angle=0):
    """`(first_code_point, per-code-point glyph or None)`, or `None` if unmeasured.

    A glyph is `(x, y, w, h, coverage)`. `x, y` are the ink box's top-left **relative to the
    pen at the baseline**; `coverage` is one byte per pixel in row-major order, 0 for no ink
    and 255 for full, which is Java2D's own glyph mask rather than a value recovered through
    a blend — `tools/glyph_grey_reference.js` draws each glyph **white on black**, where
    every candidate compositing rule reduces to `255*a/255` and has nothing to round. The
    black-on-white recovery agrees with it on all 11,520 probe pixels, which is measured
    rather than assumed because the first draft of that script recovered the other way and
    every blend candidate came back wrong by one.

    Covers `SansSerif` (`PLAIN` and `BOLD`, sizes 9, 10, 12, 14, 15, 16, 18, 20 and 24) and
    `Serif` / `Times New Roman` (`glyph_serif.txt`, same 9 sizes), code points 32 to 255,
    plus cardinal vertical rotations `angle=90` and `angle=270` (`glyph_rotated_grey.txt`).
    `None` outside it, and the caller raises — #18's rule that a missing row is not the
    nearest one.
    """
    face = _measured_face(family)
    if face not in ("SansSerif", "Serif"):
        return None
    rot = cardinal_vertical_angle(angle)
    if rot is None:
        return None
    if rot != 0:
        return _load_rotated_grey().get((face, style, int(size), rot))
    if face == "Serif":
        return _load_serif()["grey"].get((style, int(size)))
    return _load_grey().get((style, int(size)))


def mul8(x, y):
    """libawt's `MultiplyAlpha` — `(x*y + 127) / 255`, integer.

    Written out because the obvious alternative is wrong by one on cells a glyph's edge is
    made of, and `tools/glyph_grey_reference.js` ran four of them to say so: a single rounded
    lerp `round(bg + (fg-bg)*a/255)` is out by one at coverage 19 over a background of 1 with
    a mid-grey ink, and so are Python's half-to-even on the same expression, the truncating
    integer form, and the `>> 8` approximation. Worst residuals over 35,389,440 measured
    cells: 1, 1, 1, 1 — and **0** for the rule `grey_blend` uses.

    Numpy-friendly: an array in, an array out, because the one caller composites a glyph box
    at a time.
    """
    return (x * y + 127) // 255


def grey_blend(coverage, background, foreground):
    """What Java2D leaves where greyscale coverage `a` was composited over a background.

        out = MUL8(fg, a) + MUL8(bg, 255 - a)

    `SrcOver` over premultiplied operands, which is two independent roundings added — not an
    interpolation between two colours that is rounded once. One channel at a time; every
    argument may be an array. Measured exact over every background 0..255 at four inks and
    253 distinct coverages, `blend.residual.srcOverMul8` in
    `docs/wayfinder/glyph-grey-env.tsv`.

    **Any ink, unlike `text_blend`.** That table is measured for two foregrounds and answers
    `None` for a third because an LCD blend is gamma-corrected and cannot be extrapolated;
    this one is arithmetic, so a `Calibration Bar...` label in the user's chosen colour costs
    no new measurement.
    """
    return mul8(foreground, coverage) + mul8(background, 255 - coverage)
