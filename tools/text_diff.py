"""Diff Qt's text rendering against Java2D's own glyph pixels.

`docs/wayfinder/text-java2d-<mode>-<size>.png` is Java2D drawing ij1's strings at
ij1's sizes, with the two text-antialiasing hints ij1 actually sets. Regenerate
with `tools/java_text_ref.js` (see that file for the recipe and for what the
reference does and does not cover). Run this:

    python tools/text_diff.py             # the per-sample report
    python tools/text_diff.py --sheet     # also write the review sheet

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
              f"{adv:>6}/{jadv:<6} {str(a['bbox']):>20} "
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
    f, fb, fsm = _font(14), _font(14, True), _font(11)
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
        for who, c in zip(("Java2D", "PyFiji"), crops):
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
    if "--sheet" in sys.argv:
        print()
        sheet()
