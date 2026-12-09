"""Diff Qt's text rendering against Java2D's own glyph pixels.

`docs/wayfinder/text-java2d-<mode>-<size>.png` is Java2D drawing ij1's strings at
ij1's sizes, with the two text-antialiasing hints ij1 actually sets. Regenerate
with `tools/java_text_ref.js` (see that file for the recipe and for what the
reference does and does not cover). Run this:

    python tools/text_diff.py             # the per-sample report
    python tools/text_diff.py --sheet     # also write the review sheet

Three reports, and only the first is about antialiasing. The second checks the
*vertical metrics* — what `FontMetrics` reports rather than what a pen draws — and
the third diffs the one widget in the application whose text position is laid out
from them. See `pyfiji.ij1.fonts.java_font_metrics` (#18).

WHY BOTH MODES ARE REAL, AND WHICH ONE PyFiji SHOULD BE IN
---------------------------------------------------------
`Java2.setAntialiasedText(g, true)` sets `VALUE_TEXT_ANTIALIAS_LCD_HRGB`
(Java2.java:26 — the greyscale line above it is commented out) and twenty ij1
files call it, the image window's info line among them. Five sites ask for the
greyscale `VALUE_TEXT_ANTIALIAS_ON` instead and name it literally:
`Toolbar.java:294`, `MultiLineLabel.java:105`, `ImageCanvas.java:406`,
`LutViewer.java:50`, `MemoryMonitor.java:50`.

So ij1's common case is subpixel, which is also Qt's default on Windows — the
greyscale surfaces are the ones that need `pyfiji.ui.painter.text_antialias_on`.
`lcd` is therefore the mode to read for the menu bar, status line and info line,
and `grey` for the toolbar.

ONE THING THIS MEASURES THAT IS NOT ANTIALIASING
-----------------------------------------------
Advance widths. Java2D grid-fits them, and this is how that got found: the 15 px
sample used to drift **+9 px** over 50 characters, which dominated the pixel
agreement figure at that size and had nothing to do with antialiasing. Read the
`advance` column before reading the `equal` column, always — a tile can look badly
wrong for a reason that is purely placement.

#17 closed it, by hinting per size (`pyfiji.ui.fonts.hinting_for`). The advances now
match at 12, 13 and 19 px; the pixel left at 15 px is the *sample* rather than the
font — the tile joins the eight menu labels with spaces, and Qt accumulates the
space advance fractionally where Java2D grid-fits each one. Per label the match is
exact, which is what a real menu bar renders and what
`tests/test_menu_bar_vs_fiji.py` asserts. Closing it took the 12 / 13 / 15 px tiles
from 91.2 / 89.5 / 74.2 % agreement to 94.2 / 93.4 / 82.1 %.

What is left in the `equal` column is now shading rather than placement: Qt's
greyscale mask is not Java2D's even at identical advances. There is no threshold
here and no pass or fail — ADR 0001's bar is perceptual, and
`tests/test_text_vs_java2d.py` asserts the subset that is exactly equal.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REF = "docs/wayfinder/text-java2d-{mode}-{size}.png"
SHEET = "docs/wayfinder/text-pyfiji-vs-java2d.png"

# Must match tools/java_text_ref.js exactly, or the comparison is meaningless.
SAMPLES = [(12, "512x512 pixels; 8-bit; 256K", "info line"),
           (13, "ImageJ 1.54p; Java 1.8.0_322", "status line"),
           (15, "File Edit Image Process Analyze Plugins Window Help", "menu bar"),
           (19, ">>", 'toolbar ">>"')]
W, H, PEN_X, BASELINE = 400, 30, 10, 20
BG = (237, 237, 237)
MODES = ("lcd", "grey")


def render_pyfiji(size, text, mode):
    """PyFiji's own font and painter. `grey` goes through the same ARGB32 buffer
    the toolbar's paintEvent uses, so this measures the shipped path."""
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.fonts import ij_font

    QApplication.instance() or QApplication([])
    fmt = QImage.Format_ARGB32 if mode == "grey" else QImage.Format_RGB32
    q = QImage(W, H, fmt)
    q.fill(QColor(*BG))
    p = QPainter(q)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.setFont(ij_font(size))
    p.setPen(QColor(0, 0, 0))
    p.drawText(PEN_X, BASELINE, text)
    advance = p.fontMetrics().horizontalAdvance(text)
    p.end()
    q = q.convertToFormat(QImage.Format_RGB32)
    b = np.frombuffer(q.constBits(), dtype=np.uint8)
    arr = b.reshape(H, W, 4)[:, :, :3][:, :, ::-1]
    return Image.fromarray(arr.copy(), "RGB"), advance


def reference(size, mode):
    return Image.open(REF.format(mode=mode, size=size)).convert("RGB")


def ink(img, floor=8):
    """Distance from the background. Colour-blind, so a subpixel fringe and a
    greyscale blend of the same coverage weigh the same."""
    return np.abs(np.asarray(img).astype(int) - np.array(BG)).max(axis=-1) * (
        np.abs(np.asarray(img).astype(int) - np.array(BG)).max(axis=-1) > floor)


def stats(img):
    d = ink(img)
    ys, xs = np.nonzero(d)
    a = np.asarray(img).astype(int)
    return dict(mass=int(d.sum()),
                bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
                if len(xs) else None,
                fringed=int((a[:, :, 1] != a[:, :, 2]).sum()))


def report(out=sys.stdout):
    def w(*a):
        print(*a, file=out)

    w("PyFiji vs Java2D's own glyph pixels")
    w(f"  {W}x{H}, pen at {PEN_X},{BASELINE}, background {BG}")
    w("")
    w(f"{'size':>4} {'mode':>5} {'surface':13} {'advance':>13} {'ink bbox':>20} "
      f"{'mass':>15} {'fringed':>13} {'equal':>15}")
    for size, text, surface in SAMPLES:
        for mode in MODES:
            mine, adv = render_pyfiji(size, text, mode)
            ref = reference(size, mode)
            a, b = stats(mine), stats(ref)
            eq = int((np.asarray(mine) == np.asarray(ref)).all(-1).sum())
            jadv = JAVA_ADVANCE[size]
            w(f"{size:4d} {mode:>5} {surface:13} "
              f"{adv:>6}/{jadv:<6} {a['bbox']!s:>20} "
              f"{a['mass']:>7}/{b['mass']:<7} {a['fringed']:>6}/{b['fringed']:<6} "
              f"{eq:>6}/{W*H:<8} {100*eq/(W*H):5.1f}%")
    w("")
    w("  advance and the paired numbers read PyFiji/Java2D. `equal` is exact")
    w("  pixel agreement over the whole tile. Read `advance` first: it is")
    w("  placement, and what remains in `equal` is glyph shading.")


# From tools/java_text_ref.js's own output — Java2D's FontMetrics.stringWidth for
# each sample string. Asserted in tests/test_text_vs_java2d.py so a font change
# cannot move them silently.
JAVA_ADVANCE = {12: 147, 13: 171, 15: 352, 19: 22}

# --------------------------------------------------------------------------
# THE VERTICAL METRICS, AND THE ONE WIDGET LAID OUT FROM THEM (#18)
# --------------------------------------------------------------------------
# Everything above is a pen stroke at a baseline this repo chose. These two
# sections are the other half: what `FontMetrics` *reports*, which is what ij1
# uses wherever it computes a dimension instead of drawing to a constant.
#
# Neither needs Fiji, and the metrics section needs no reference asset either --
# `pyfiji.ij1.fonts.java_font_metrics` is exact arithmetic, so this recomputes
# Java2D's answers rather than looking them up. Regenerate the numbers it is
# checked against with `tools/java_text_ref.js`, or verify independently in one
# line of jjs: `new Font("SansSerif", 0, 15)` reports 16/4/0/20.

LABEL_REF = "docs/wayfinder/statuslabel-swing-300x18.png"

#: Java2D's own `FontMetrics` at the sizes ij1 draws with, from `jjs`. Here so a
#: mistake in the derivation cannot hide behind the derivation being self-consistent.
JAVA_METRICS = {                          # size -> ascent/descent/leading/height
    "SansSerif": {9: (9, 2, 1, 12), 10: (11, 3, 0, 14), 12: (13, 3, 0, 16),
                  13: (14, 3, 1, 18), 15: (16, 4, 0, 20), 19: (20, 5, 0, 25)},
    "Monospaced": {12: (13, 4, 0, 17), 13: (14, 4, 0, 18)},
    "Arial": {12: (11, 3, 0, 14), 13: (12, 3, 1, 16), 15: (14, 4, 0, 18)},
}


def report_metrics(out=sys.stdout):
    """The derived rule against Java2D's own numbers, and against Qt's."""
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import fonts as ij_fonts
    from pyfiji.ui.fonts import ij_font

    QApplication.instance() or QApplication([])

    def w(*a):
        print(*a, file=out)

    w("VERTICAL METRICS -- the derived rule against Java2D's own answers")
    w(f"  {'family':<11}{'per 2048':<20}{'size':>5}  {'derived':<14}"
      f"{'Java2D':<14}{'Qt (Arial)':<14}")
    bad = 0
    for family, table in JAVA_METRICS.items():
        em = ij_fonts.metrics_em(family)
        for size, want in sorted(table.items()):
            got = ij_fonts.java_font_metrics(size, family)
            fm = QFontMetrics(ij_font(size))
            qt = (fm.ascent(), fm.descent(), fm.leading(), fm.height())
            flag = "OK" if got == want else "DELTA"
            bad += got != want
            w(f"  {family:<11}{em!s:<20}{size:>5}  "
              f"{'/'.join(map(str, got)):<14}{'/'.join(map(str, want)):<14}"
              f"{'/'.join(map(str, qt)):<14}{flag}")
    w(f"  {'all exact' if not bad else str(bad) + ' MISMATCHES'}"
      f"   -- Qt's column is the face that draws the glyphs, and is not the target")
    return bad


def render_status_label(box_h=18, width=300, text="ImageJ 1.54p; Java 1.8.0_322"):
    """PyFiji's own status label, at Fiji's measured box, into an image."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication, QLabel

    from pyfiji.ij1 import imagej
    from pyfiji.ui.fonts import ij_font

    QApplication.instance() or QApplication([])
    lab = QLabel(text)
    lab.setFont(ij_font(imagej.STATUS_FONT_SIZE))
    lab.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    lab.setGeometry(0, 0, width, box_h)
    # The widget's own palette, not the image's fill: `render` paints the background
    # first, so filling the QImage alone leaves Qt's 240 grey over every pixel and
    # the whole tile reads as ink.
    pal = lab.palette()
    pal.setColor(lab.backgroundRole(), QColor(*BG))
    lab.setPalette(pal)
    lab.setAutoFillBackground(True)
    q = QImage(width, box_h, QImage.Format_RGB32)
    q.fill(QColor(*BG))
    lab.render(q)
    arr = np.frombuffer(q.constBits(), np.uint8).reshape(
        box_h, width, 4)[:, :, :3][:, :, ::-1]
    return Image.fromarray(arr.copy(), "RGB")


def report_label(out=sys.stdout):
    """PyFiji's status label against Swing's own pixels, in the same currency
    as the tiles above: extent and mass, not a difference count."""
    def w(*a):
        print(*a, file=out)

    w("THE STATUS LABEL -- against Swing's own pixels")
    if not os.path.exists(LABEL_REF):
        w(f"  no reference at {LABEL_REF} -- regenerate with tools/java_text_ref.js")
        return None
    ref = Image.open(LABEL_REF).convert("RGB")
    mine = render_status_label(ref.height, ref.width)
    a, b = stats(mine), stats(ref)
    ra = np.asarray(ref).astype(int)
    ma = np.asarray(mine).astype(int)
    same_ink = bool((((ra != BG[0]).any(-1)) == ((ma != BG[0]).any(-1))).all())
    eq = int((ra == ma).all(-1).sum())
    total = ref.width * ref.height
    w(f"  {ref.width}x{ref.height}, box {ref.height} px, 13 px SansSerif")
    w(f"  ink bbox   {a['bbox']} / {b['bbox']}"
      f"   {'OK' if a['bbox'] == b['bbox'] else 'DELTA'}")
    w(f"  ink mask   {'identical' if same_ink else 'DIFFERS'}"
      f"   every inked pixel in the same place")
    w(f"  mass       {a['mass']} / {b['mass']}")
    w(f"  fringed    {a['fringed']} / {b['fringed']}")
    w(f"  exact      {eq}/{total}  {100 * eq / total:.1f}%"
      f"   -- the remainder is glyph shading, as in the tiles above")

    # And the cancellation itself, across every box height a status row could
    # plausibly have. MEASURED on Qt's side, not modelled: Qt's own rounding of the
    # half-pixel is not Python's, and `round(0.5)` here would report four spurious
    # disagreements -- the same banker's-rounding trap `ij1.menus.menu_font_size`
    # and `ij1.image_canvas.off_screen_x2` both carry a comment about.
    from pyfiji.ij1 import fonts as ij_fonts

    ra_ink = (np.asarray(ref).astype(int) != BG[0]).any(-1)
    cap = (ij_fonts.swing_label_baseline(ref.height, 13)
           - int(np.flatnonzero(ra_ink.any(axis=1))[0]))
    w("")
    w(f"  baseline vs box height, 13 px -- Swing's arithmetic against PyFiji's ink"
      f" (cap top is {cap} px above the baseline)")
    line, off = [], 0
    for box in range(13, 33):
        a = (np.asarray(render_status_label(box, ref.width)).astype(int)
             != BG[0]).any(-1)
        rows = np.flatnonzero(a.any(axis=1))
        mine = int(rows[0]) + cap if len(rows) else None
        want = ij_fonts.swing_label_baseline(box, 13)
        off += mine != want
        line.append(f"{box}:{want}" + ("" if mine == want else f"!={mine}"))
    w("    " + "  ".join(line))
    w(f"    {'all agree' if not off else str(off) + ' DISAGREE'}"
      f"   -- two different formulas, one integer at every height")
    return same_ink and not off


def _font(sz, bold=False):
    for n in (("arialbd.ttf",) if bold else ()) + ("arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(n, sz)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(path=SHEET, scale=4):
    """Java2D above PyFiji for every sample, at 4x, cropped to the ink. The
    reviewed artifact: ADR 0001 rules thresholds out, so a human judges this."""
    pad, lab, bg, fg, muted = 12, 20, (250, 250, 250), (20, 20, 20), (120, 120, 120)
    _f, fb, fsm = _font(14), _font(14, True), _font(11)
    rows = []
    for size, text, surface in SAMPLES:
        for mode in MODES:
            mine, adv = render_pyfiji(size, text, mode)
            ref = reference(size, mode)
            box = stats(ref)["bbox"]
            x0, x1 = max(0, box[0] - 2), min(W, box[2] + 3)
            crops = [s.crop((x0, 0, x1, H)) for s in (ref, mine)]
            rows.append((f"{size} px {mode} — {surface}"
                         f"   advance {adv} vs Java2D {JAVA_ADVANCE[size]}",
                         [c.resize((c.width * scale, c.height * scale),
                                   Image.NEAREST) for c in crops]))
    width = max(max(c.width for c in cs) for _, cs in rows) + 2 * pad
    height = pad + sum(lab + sum(c.height + 2 for c in cs) + 14 for _, cs in rows)
    img = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(img)
    y = pad
    for title, crops in rows:
        d.text((pad, y), title, fill=fg, font=fb)
        y += lab
        for who, c in zip(("Java2D", "PyFiji"), crops, strict=False):
            img.paste(c, (pad, y))
            d.rectangle([pad - 1, y - 1, pad + c.width, y + c.height],
                        outline=(200, 200, 200))
            d.text((pad + c.width + 6, y + c.height // 2 - 6), who,
                   fill=muted, font=fsm)
            y += c.height + 2
        y += 14
    img.save(path)
    print("wrote", path, img.size)


if __name__ == "__main__":
    report()
    print()
    report_metrics()
    print()
    report_label()
    if "--sheet" in sys.argv:
        print()
        sheet()
