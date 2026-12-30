"""`RoiScaler.scaleText` and `TextRoi` at a magnification — the three arms #1058 built.

Every number asserted here came out of a headless run of ij1's own classes under the JRE
Fiji bundles::

    jjs -J-Djava.awt.headless=true -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar <probe>

constructing the real `ij.gui.TextRoi`, handing it to the real
`ij.plugin.RoiScaler.scale`, and reading `getBounds()`, `getCurrentFont().getSize()` and
`getJustification()` back. No window is opened and nothing on that path can reach
`Prefs.savePreferences` — `docs/agents/measuring.md` technique 3.

The three arms are separate claims and are tested separately:

* `_scale_text` (`RoiScaler.java:144-153`) re-measures the box at the **derived** font, so
  the output box is not the input box times the factors;
* `update_bounds` at `mag != 1.0` measures at `size*mag` and divides by `mag`
  (`TextRoi.java:196-204`, `:496-508`);
* `draw_text` at `mag != 1.0` rasterises the **scaled** glyphs (`:284-288`), which is a
  claim about `glyph_pixels_grey.txt` and not about arithmetic.
"""
from __future__ import annotations

import pytest

from pyfiji.ij1 import (
    fonts,
    image_plus as image_plus_module,
    roi as roi_module,
    roi_decoder,
    roi_scaler,
    text_roi,
)
from pyfiji.ij1.shortfall import NotTranscribed


def _text_roi(x, y, text, size, style="PLAIN"):
    """`new TextRoi(x, y, text, new Font("SansSerif", style, size))`."""
    return text_roi.create(x, y, text, ("SansSerif", style, size))


def _painter(w=120, h=60):
    """A `RasterPainter` in the state `ImagePlus.flatten:3231-3234` leaves it in."""
    from pyfiji.raster_painter import RasterPainter

    p = RasterPainter(w, h)
    p.set_antialias(image_plus_module.ANTIALIAS_RENDERING)
    return p


# ---------------------------------------------------------------------------
# 1. RoiScaler.scaleText
# ---------------------------------------------------------------------------

#: `(x, y, text, size, style, xscale, yscale) -> (source box, scaled box, derived size)`,
#: verbatim from the headless `RoiScaler.scale` probe. Chosen so each row separates one
#: thing: row 2 is anisotropic (only `yscale` derives the font), row 5 has two lines and a
#: `yscale` whose product is exactly 12 only after the `(float)` cast, row 6 shrinks and
#: row 7 is the `Math.round` half-up case on both origins (`17.5 -> 18`, `22.5 -> 23`).
_SCALE_PROBES = [
    ((10, 20, "Ab", 12, "PLAIN", 1.5, 1.5), (10, 20, 16, 18), (15, 30, 23, 26), 18),
    ((10, 20, "Ab", 12, "PLAIN", 2.0, 1.5), (10, 20, 16, 18), (20, 30, 23, 26), 18),
    ((3, 7, "20 pixels", 9, "PLAIN", 2.0, 2.0), (3, 7, 39, 14), (6, 14, 72, 26), 18),
    ((3, 7, "20 pixels", 9, "BOLD", 2.0, 2.0), (3, 7, 42, 14), (6, 14, 80, 26), 18),
    ((5, 5, "Hello\nWorld", 10, "PLAIN", 1.0, 1.2), (5, 5, 29, 30), (5, 6, 34, 34), 12),
    ((0, 0, "x", 30, "PLAIN", 0.5, 0.5), (0, 0, 16, 41), (0, 0, 12, 22), 15),
    ((7, 9, "Ab", 12, "PLAIN", 2.5, 2.5), (7, 9, 16, 18), (18, 23, 38, 41), 30),
]


@pytest.mark.parametrize("args,src,out,size", _SCALE_PROBES)
def test_scale_text_matches_the_reference(args, src, out, size):
    """Seven `RoiScaler.scale` calls against ij1's own answers.

    **The box is re-measured, not scaled**, which row 1 is the shortest proof of: a
    size-12 `"Ab"` measures 16x18 and scaling by 1.5 gives 23x26 rather than 24x27 —
    23 and 26 are the size-18 metrics (`21 + 2`, `24 + 2`) and nothing times 1.5.

    Row 2 says only `yscale` reaches the font: doubling `xscale` moves the origin from 15
    to 20 and leaves the box 23x26.
    """
    x, y, text, font_size, style, xscale, yscale = args
    roi = _text_roi(x, y, text, font_size, style)
    assert roi.bounds_rect() == src

    scaled = roi_scaler.scale(roi, xscale, yscale, False)
    assert scaled.bounds_rect() == out
    assert scaled.subtype == roi_decoder.SUBTYPE_TEXT
    assert scaled.text_font == ("SansSerif", style, size)


def test_scale_text_ignores_centered_and_leaves_justification_left():
    """`centered` is read by none of `scaleText`'s seven statements (`:144-153`).

    And `copyAttributes` (`Roi.java:2021-2027`) copies five fields, `justification` not
    among them — `TextRoi`'s own field initialiser is `LEFT` (`TextRoi.java:31`), so a
    `RIGHT`-justified label comes back `LEFT`. The reference reported `just=0` on all
    seven probes above.
    """
    roi = _text_roi(10, 20, "Ab", 12)
    roi.justification = text_roi.RIGHT
    roi.angle = 0.0

    plain = roi_scaler.scale(roi, 1.5, 1.5, False)
    centred = roi_scaler.scale(roi, 1.5, 1.5, True)
    assert plain.bounds_rect() == centred.bounds_rect() == (15, 30, 23, 26)
    assert plain.justification == centred.justification == text_roi.LEFT


def test_scale_text_copies_the_five_attributes_copy_attributes_copies():
    """`roi2.copyAttributes(roi)` at `:151` — `Roi.java:2021-2027`, five fields."""
    roi = _text_roi(10, 20, "Ab", 12)
    roi.stroke_color = (1, 2, 3)
    roi.fill_color = (4, 5, 6)
    roi.set_stroke_width(3.0)
    roi.name = "label"
    roi.group = 4

    scaled = roi_scaler.scale(roi, 1.5, 1.5, False)
    assert scaled.stroke_color == (1, 2, 3)
    assert scaled.fill_color == (4, 5, 6)
    assert scaled.stroke_width == 3.0           # `:117-119`'s *xscale is not on this path
    assert scaled.name == "label"
    assert scaled.group == 4


def test_scale_text_refuses_an_unmeasured_or_fractional_derived_size():
    """`16 * 0.5 -> 8` refuses, because `font_advances.txt` starts at 9.

    The table's sizes are 9..20, 24, 30, 40, 45, 48, 59, 60 and 61, so the refusal is
    about the measurement and not about the arithmetic: `30 * 0.5 -> 15` one test up
    scales, and 8 is one step below the smallest row there is.
    """
    assert fonts.advances(8, "PLAIN", "SansSerif") is None

    halved = _text_roi(4, 4, "Ab", 16)
    with pytest.raises(NotTranscribed) as absent:
        roi_scaler.scale(halved, 0.5, 0.5, False)
    assert "scaleText" in str(absent.value)
    assert "SansSerif PLAIN 8" in str(absent.value)

    with pytest.raises(NotTranscribed) as fractional:
        roi_scaler.scale(_text_roi(4, 4, "Ab", 12), 1.1, 1.1, False)
    assert "scaleText" in str(fractional.value)
    assert "13.2" in str(fractional.value)


# ---------------------------------------------------------------------------
# 2. update_bounds at a magnification
# ---------------------------------------------------------------------------

def test_update_bounds_at_a_magnification_measures_the_scaled_font():
    """`:496-508` with `getScaledFont` at `:495` — measure at `size*mag`, divide by `mag`.

    `"20 pixels"` at size 9 is 37 px wide unscaled and 70 px wide at 18, and 70/2 is 35 —
    so the zoomed remeasure gives a **37**-wide box where the unscaled one gives 39. The
    two numbers differ, which is the whole reason the arm could not be approximated by
    measuring at the unscaled size and dividing.

    Both advances come from the reference's `getStringBounds(s, g).getWidth()`: 37 at
    size 9, 70 at size 18, with `getHeight()` 12 and 24.
    """
    assert fonts.java_string_bounds_width("20 pixels", 9) == 37
    assert fonts.java_string_bounds_width("20 pixels", 18) == 70
    assert fonts.java_font_metrics(9)[3] == 12
    assert fonts.java_font_metrics(18)[3] == 24

    assert text_roi.update_bounds(3, 7, 1, 1, "20 pixels", 9, mag=1.0) == (3, 7, 39, 14)
    assert text_roi.update_bounds(3, 7, 1, 1, "20 pixels", 9, mag=2.0) == (3, 7, 37, 14)

    # `12 * 1.5 -> 18` and `18 * 0.5 -> 9`, the other two whole landings.
    assert text_roi.update_bounds(4, 6, 1, 1, "20 pixels", 12, mag=1.0) == (4, 6, 51, 18)
    assert text_roi.update_bounds(4, 6, 1, 1, "20 pixels", 12, mag=1.5) == (4, 6, 49, 18)
    assert text_roi.update_bounds(4, 6, 1, 1, "20 pixels", 18, mag=0.5) == (4, 6, 76, 26)


def test_update_bounds_at_a_magnification_scales_every_line():
    """`nLines*fontHeight+2` at `:521`, with `fontHeight` the scaled font's over `mag`.

    Two lines at size 9 and mag 2.0: `getHeight()` at 18 is 24, so 24/2 is 12 and the box
    is `2*12+2 == 26` — the same height the unscaled size-9 pair has, because 12 is also
    size 9's own `getHeight()`. The **width** is where they part, and only the widest line
    decides it: `"20 pixels"` is 37 px at size 9 and 70 at 18, so 70/2 + 2 is 37 against
    39, while `"Hi"` (9 and 17) never reaches `newWidth` in either pass.

    The reference's own `new TextRoi(0,0,"20 pixels\\nHi",font)` reports `0,0,39,26` at
    size 9, which is the `mag == 1.0` line below.
    """
    assert fonts.java_string_bounds_width("Hi", 9) == 9
    assert fonts.java_string_bounds_width("Hi", 18) == 17
    assert text_roi.update_bounds(0, 0, 1, 1, "20 pixels\nHi", 9, mag=1.0) == (0, 0, 39, 26)
    assert text_roi.update_bounds(0, 0, 1, 1, "20 pixels\nHi", 9, mag=2.0) == (0, 0, 37, 26)


def test_update_bounds_still_refuses_a_fractional_or_unmeasured_scaled_size():
    """The refusal survives where the table does not reach.

    `9 * 1.05` is 9.45, a size `Font.deriveFont(float)` would accept and no measured row
    covers; `16 * 0.5` is a whole 8 and there is no row for 8 either. Two different
    reasons, two different sentences, and both name `getScaledFont`.
    """
    with pytest.raises(NotTranscribed) as fractional:
        text_roi.update_bounds(0, 0, 1, 1, "Ab", 9, mag=1.05)
    assert "getScaledFont" in str(fractional.value)
    assert "fractional" in str(fractional.value)

    with pytest.raises(NotTranscribed) as absent:
        text_roi.update_bounds(0, 0, 1, 1, "Ab", 16, mag=0.5)
    assert "no measured" in str(absent.value)
    assert "SansSerif PLAIN 8" in str(absent.value)


# ---------------------------------------------------------------------------
# 3. draw_text at a magnification
# ---------------------------------------------------------------------------

def _label(text, size, style="PLAIN", **kw):
    box = text_roi.box_from_baseline(0, 0, text, size, style=style)
    return roi_module.Roi(*box, type=roi_module.RECTANGLE,
                          subtype=roi_decoder.SUBTYPE_TEXT, text=text,
                          text_font=("SansSerif", style, size), **kw)


@pytest.mark.parametrize("size,mag,scaled", [(9, 2.0, 18), (12, 1.5, 18), (18, 0.5, 9)])
def test_draw_text_at_a_magnification_draws_the_scaled_glyphs(size, mag, scaled):
    """`:284-288` — `g.setFont(getScaledFont())`, so the glyphs are `size*mag`'s.

    The observable is the pixels, and the claim is an identity: drawing a size-`size`
    label at magnification `mag` must put down exactly the ink a size-`scaled` label puts
    down at magnification 1, at the same screen origin. Both sides come out of
    `glyph_pixels_grey.txt`, whose domain is 9, 12, 14, 15 and 18 — the three pairs here
    are the ones whose product stays inside it.

    The un-magnified drawing at `size` is asserted *different*, so the test cannot pass by
    the magnification being dropped on the floor.
    """
    assert fonts.glyph_pixels_grey(scaled) is not None

    zoomed = _painter()
    text_roi.draw_text(zoomed, _label("Ab", size), 6, 8, 40, 30, mag=mag)

    direct = _painter()
    text_roi.draw_text(direct, _label("Ab", scaled), 6, 8, 40, 30, mag=1.0)

    unscaled = _painter()
    text_roi.draw_text(unscaled, _label("Ab", size), 6, 8, 40, 30, mag=1.0)

    assert (zoomed.buffer == direct.buffer).all()
    assert not (zoomed.buffer == unscaled.buffer).all()


def test_draw_text_at_a_magnification_keeps_the_non_scalable_arm_unscaled():
    """`:200` — `nonScalable` returns the font unscaled whatever `getMagnification()` is.

    `StackLabeler.drawLabel:235` and `Functions.overlayDrawString:7148-7149` are the two
    writers of that flag, and `:290-293` pairs it with the unscaled box. So a
    non-scalable label at mag 2.0 draws the same pixels as at mag 1.0.
    """
    roi = _label("Ab", 12, non_scalable=True)
    at_two = _painter()
    text_roi.draw_text(at_two, roi, 6, 8, 40, 30, mag=2.0)
    at_one = _painter()
    text_roi.draw_text(at_one, roi, 6, 8, 40, 30, mag=1.0)
    assert (at_two.buffer == at_one.buffer).all()


def test_draw_text_still_refuses_outside_the_grey_table():
    """`15 * 2.0 -> 30` has advances and **no glyphs**, which is the distinction.

    `font_advances.txt` carries 30 and `glyph_pixels_grey.txt` does not (Wave 3D
    measured 10/16/20/24 so `12 * 2.0 -> 24` now draws cleanly), so a size this
    port can *measure* is still one it cannot *draw* — the refusal is per table and not
    per size. `9 * 1.05` is the fractional reason, as in `update_bounds`.
    """
    assert fonts.advances(24) is not None
    assert fonts.glyph_pixels_grey(24) is not None
    p24 = _painter()
    text_roi.draw_text(p24, _label("Ab", 12), 6, 8, 40, 30, mag=2.0)
    assert (p24.buffer != 0xFFFFFFFF).any()

    assert fonts.advances(30) is not None
    assert fonts.glyph_pixels_grey(30) is None

    p = _painter()
    with pytest.raises(NotTranscribed) as absent:
        text_roi.draw_text(p, _label("Ab", 15), 6, 8, 40, 30, mag=2.0)
    assert "getScaledFont" in str(absent.value)
    assert "glyph_pixels_grey.txt" in str(absent.value)

    with pytest.raises(NotTranscribed) as fractional:
        text_roi.draw_text(p, _label("Ab", 9), 6, 8, 40, 30, mag=1.05)
    assert "getScaledFont" in str(fractional.value)
