"""Diff PyFiji's rendered toolbar against Java2D's own pixels, region by region.

`docs/wayfinder/toolbar-fiji-609x31.png` is ij1's toolbar as Java2D rasterised it,
obtained by making Fiji's own `Toolbar` paint into a `BufferedImage`. It sat in the
repo unused for a whole ticket; the first session to compare against it found two
bugs in ten minutes, and the second found three more. This module exists so that
comparison is a command rather than an act of archaeology.

Run it:

    python tools/toolbar_diff.py            # the per-region report
    python tools/toolbar_diff.py --sheet     # also write the review sheet

ADR 0001's bar is perceptual, so this does not pass or fail. It reports, and
`tests/test_toolbar_vs_fiji.py` asserts the subset that is *exactly* equal —
bevels, the gap, the pressed and empty slots, ink extents — deliberately without a
tolerance on the residual, which is what the sheet is for.

TWO THINGS THE REFERENCE IS NOT
-------------------------------
**909 of its pixels are black and none of them are ij1's.** `Toolbar.paint()` is
`drawButtons(g)` and nothing else (Toolbar.java:739-741), and there is no
`clearRect` anywhere in that file, so every pixel no button covers was never
written and kept the fresh `BufferedImage`'s zero. On screen the AWT peer fills
them from `setBackground(ImageJ.backgroundColor)` (Toolbar.java:139), which is
`new Color(237,237,237)` (ImageJ.java:83) — exactly what PyFiji draws. So a naive
whole-image diff reports PyFiji's correct background as its largest error.
`unpainted_mask` computes that region from `fill3DRect`'s geometry rather than by
looking for black, because black is also a legitimate colour here: the dropper's
swatch is `bcolor=#000000` in the team's prefs.

**It is one install's tool state, not a canonical toolbar.** Five icons depend on
sub-state (see `pyfiji.ij1.toolbar.MULTI_POINT_MODE`). Four of the five are always
at their defaults at startup; the fifth, multi-point mode, is persisted, and this
reference has it on.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from pyfiji import fiji_toolset
from pyfiji.ij1 import imagej, toolbar

REFERENCE = "docs/wayfinder/toolbar-fiji-609x31.png"
SHEET = "docs/wayfinder/toolbar-pyfiji-vs-fiji.png"
W, H = toolbar.TOOLBAR_W, toolbar.TOOLBAR_H
FACE = np.array(toolbar.TB_GRAY)
SLOTS = [i for i in range(toolbar.NUM_BUTTONS) if i != toolbar.GAP_INDEX]


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
def render_pyfiji(current_tool=0):
    """PyFiji's toolbar through the real widget, so a genuine `paintEvent` runs.

    `grab()` rather than `show()`: nothing appears on screen and the pixels are
    real. Do NOT reach for QT_QPA_PLATFORM=offscreen — that plugin ships no font
    database on Windows and every text measurement there is meaningless.
    """
    from PySide6.QtWidgets import QApplication
    from pyfiji.ui.toolbar import Toolbar

    QApplication.instance() or QApplication([])

    class _Sink:
        def set_status(self, _):
            pass

    tb = Toolbar(_Sink())
    tb.current = current_tool
    qimg = tb.grab().toImage().convertToFormat(
        __import__("PySide6.QtGui", fromlist=["QImage"]).QImage.Format_RGB32)
    buf = np.frombuffer(qimg.constBits(), dtype=np.uint8)
    arr = buf.reshape(qimg.height(), qimg.width(), 4)[:, :, :3][:, :, ::-1]
    return Image.fromarray(arr.copy(), "RGB")


def reference():
    return Image.open(REFERENCE).convert("RGB")


# --------------------------------------------------------------------------
# Regions
# --------------------------------------------------------------------------
def slot_span(index):
    """The button's pixel columns. `fill3DRect(g, button_x(i), 1, 30, 30)` covers
    x .. x+29, so the strip's column 0 belongs to no button at all."""
    x0 = toolbar.button_x(index)
    return x0, min(x0 + toolbar.BUTTON_WIDTH, W)


def unpainted_mask():
    """True where no button covers, i.e. where the reference holds no ij1 pixel.

    Row 0, column 0, the 9 px gap, and whatever of the last button falls off the
    609 px edge: 609 + 30 + 270 = 909 pixels.
    """
    m = np.ones((H, W), bool)
    for i in SLOTS:
        x0, x1 = slot_span(i)
        m[1:H, x0:x1] = False
    return m


def bevel_mask():
    """The four 1 px edges of every button. Flat colours on axis-aligned lines, so
    there is no legitimate rasteriser disagreement here — it either matches or
    PyFiji's geometry is wrong."""
    m = np.zeros((H, W), bool)
    for i in SLOTS:
        x0, x1 = slot_span(i)
        m[1:H, x0] = True
        if x1 - 1 < W:
            m[1:H, x1 - 1] = True
        m[1, x0:x1] = True
        m[H - 1, x0:x1] = True
    return m


def strength(img):
    """Ink strength: distance from the raised button face. 0 on the face, 228 on a
    full TB_TOOL stroke. Colour-blind on purpose — the icons use five colours and
    a per-colour alpha would need to know which."""
    return np.abs(np.asarray(img).astype(int) - FACE).max(axis=-1)


def ink_stats(s, index, floor=24):
    """Mass, centroid and extent of the ink inside one button, bevels excluded.

    Mass and centroid are what separate the two ways a region can differ. Two
    antialiasers disagreeing move the centroid a fraction of a pixel and leave the
    extent alone; a transcription error moves the extent by a whole pixel. A single
    difference count cannot tell them apart, which is how a wrong Point icon
    survived a diff that reported every slot as different.
    """
    x0, x1 = slot_span(index)
    sub = s[2:H - 1, x0 + 1:x1 - 1].astype(float)
    mass = float(sub.sum())
    if mass == 0:
        return dict(mass=0.0, cx=0.0, cy=0.0, bbox=None, npx=0)
    ys, xs = np.nonzero(sub > floor)
    yy, xx = np.mgrid[0:sub.shape[0], 0:sub.shape[1]]
    return dict(mass=mass, cx=(sub * xx).sum() / mass, cy=(sub * yy).sum() / mass,
                bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
                npx=int(len(xs)))


def slot_label(index):
    if index < len(toolbar.TOOL_NAMES):
        return toolbar.TOOL_NAMES[index]
    if index == toolbar.MORE_TOOLS_INDEX:
        return '">>"'
    return fiji_toolset.name_at(index) or "(empty)"


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------
def report(mine=None, ref=None, out=sys.stdout):
    mine = mine if mine is not None else render_pyfiji()
    ref = ref if ref is not None else reference()
    am, ar = np.asarray(mine).astype(int), np.asarray(ref).astype(int)
    sm, sr = strength(mine), strength(ref)
    bev, unp = bevel_mask(), unpainted_mask()

    def w(*a):
        print(*a, file=out)

    w(f"PyFiji vs {REFERENCE}")
    w(f"  bevel pixels           {int(bev.sum()):5d}  "
      f"mismatched: {int((bev & (am != ar).any(-1)).sum())}")
    w(f"  unpainted in reference {int(unp.sum()):5d}  "
      f"(excluded - see module docstring)")
    cmp_ = ~unp
    w(f"  comparable pixels      {int(cmp_.sum()):5d}  "
      f"exactly equal: {int((cmp_ & ~(am != ar).any(-1)).sum())}")
    w("")
    w(f"{'':3}{'region':22} {'mass':>8} {'ref':>8} {'d%':>7} {'|dc|':>5} "
      f"{'bbox':>16} {'ref bbox':>16} {'bev':>4}")
    for i in SLOTS:
        a, b = ink_stats(sm, i), ink_stats(sr, i)
        dm = 100 * (a["mass"] - b["mass"]) / b["mass"] if b["mass"] else 0.0
        dc = (((a["cx"] - b["cx"]) ** 2 + (a["cy"] - b["cy"]) ** 2) ** .5
              if a["mass"] and b["mass"] else 0.0)
        x0, x1 = slot_span(i)
        sl = (slice(None), slice(x0, x1))
        nb = int((bev[sl] & (am[sl] != ar[sl]).any(-1)).sum())
        same = "=" if a["bbox"] == b["bbox"] else " "
        w(f"{i:2d} {slot_label(i):22} {a['mass']:8.0f} {b['mass']:8.0f} "
          f"{dm:+7.1f} {dc:5.2f} {str(a['bbox']):>16} {str(b['bbox']):>16}{same} "
          f"{nb:4d}")


# --------------------------------------------------------------------------
# Sheet
# --------------------------------------------------------------------------
def _font(sz, bold=False):
    for n in (("arialbd.ttf",) if bold else ()) + ("arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(n, sz)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(path=SHEET, scale=5, per_row=11):
    """The reviewed artifact: whole strip at 3x, then every slot at 5x, Fiji above
    PyFiji. ADR 0001 rules screenshot thresholds out, so this is the acceptance
    test — a human looking at it."""
    ref, mine = reference(), render_pyfiji()
    pad, lab, bg, fg, muted = 12, 22, (250, 250, 250), (20, 20, 20), (120, 120, 120)
    f, fb, fsm = _font(14), _font(14, True), _font(11)

    cw, ch = toolbar.BUTTON_WIDTH * scale, H * scale
    cell_h = lab + 2 * (ch + 2) + 16
    nrows = (len(SLOTS) + per_row - 1) // per_row
    top = 2 * (H * 3 + lab) + 3 * pad
    img = Image.new("RGB", (max(W * 3 + 2 * pad, per_row * (cw + pad) + pad),
                            top + nrows * (cell_h + pad) + pad), bg)
    d = ImageDraw.Draw(img)

    y = pad
    for src, text in ((ref, "Fiji 2.14.0 / ij1 1.54p — Java2D's own pixels"
                            "   (black = never painted, see toolbar_diff.py)"),
                      (mine, "PyFiji")):
        d.text((pad, y), text, fill=fg, font=fb)
        y += lab
        big = src.resize((W * 3, H * 3), Image.NEAREST)
        img.paste(big, (pad, y))
        d.rectangle([pad - 1, y - 1, pad + big.width, y + big.height],
                    outline=(170, 170, 170))
        y += big.height + pad

    d.text((pad, top - pad + 2), "each cell: Fiji above PyFiji, 5x",
           fill=muted, font=f)
    for n, i in enumerate(SLOTS):
        cx = pad + (n % per_row) * (cw + pad)
        cy = top + 14 + (n // per_row) * (cell_h + pad)
        d.text((cx, cy), f"{i}  {slot_label(i).replace(' Tool', '')}",
               fill=fg, font=fb)
        x0, x1 = slot_span(i)
        yy = cy + lab
        for src in (ref, mine):
            crop = src.crop((x0, 0, x1, H))
            crop = crop.resize((crop.width * scale, crop.height * scale),
                               Image.NEAREST)
            img.paste(crop, (cx, yy))
            d.rectangle([cx - 1, yy - 1, cx + crop.width, yy + crop.height],
                        outline=(200, 200, 200))
            yy += ch + 2
        a = ink_stats(strength(mine), i)
        b = ink_stats(strength(ref), i)
        if a["bbox"] == b["bbox"]:
            note, col = "extent exact", (0, 120, 0)
        else:
            dx = a["bbox"][0] - b["bbox"][0]
            note, col = f"extent {dx:+d} px in x", (170, 90, 0)
        d.text((cx, yy + 1), note, fill=col, font=fsm)
    img.save(path)
    print("wrote", path, img.size)


if __name__ == "__main__":
    report()
    if "--sheet" in sys.argv:
        print()
        sheet()
