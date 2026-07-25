"""Assert the parts of Qt's text rendering that are *exactly* Java2D's.

`docs/wayfinder/text-java2d-<mode>-<size>.png` is Java2D drawing ij1's strings at
ij1's sizes, produced by `tools/java_text_ref.js`. As with the toolbar reference,
these are tests against the target rather than against PyFiji's own output.

Two things are asserted and one deliberately is not.

Asserted: **which antialiasing mode each path produces.** That is a hard fact with
no rasteriser wiggle room — a greyscale blend cannot have G!=B — and it is the
thing this ticket changed. Also the reference assets' own geometry, so a
regenerated reference cannot silently move the target.

Asserted: **the 19 px ">>" advance**, the one sample whose advance Qt and Java2D
already agree on.

Not asserted: **any residual tolerance.** ADR 0001's bar is perceptual and named
no number. The 12/13/15 px samples do not match pixel-for-pixel, mostly because
PyFiji's fonts are built with `PreferNoHinting` while Java2D grid-fits its
advances — the 15 px sample drifts +9 px over 50 characters. That is the open
hinting question, and putting a threshold on it here would decide it by stealth.
`tools/text_diff.py --sheet` is where the residual goes for eyes.
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools"))

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication            # noqa: E402

import text_diff as tx                                # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _need(size, mode):
    p = tx.REF.format(mode=mode, size=size)
    if not os.path.exists(p):
        pytest.skip(f"no reference at {p} -- regenerate with tools/java_text_ref.js")
    return tx.reference(size, mode)


ALL = [(s, t, m) for s, t, _ in tx.SAMPLES for m in tx.MODES]


# --------------------------------------------------------------------------
# The reference assets themselves
# --------------------------------------------------------------------------
@pytest.mark.parametrize("size,text,mode", ALL)
def test_reference_is_the_pinned_tile(size, text, mode):
    assert _need(size, mode).size == (tx.W, tx.H) == (400, 30)


@pytest.mark.parametrize("size,text,mode", ALL)
def test_reference_pen_starts_where_the_generator_says(size, text, mode):
    """Ink begins at the pen x or one pixel either side of it -- a left side
    bearing, never a whole-glyph shift. Pins the generator's PEN_X against the
    assets, so regenerating with different coordinates fails loudly."""
    b = tx.stats(_need(size, mode))["bbox"]
    assert abs(b[0] - tx.PEN_X) <= 1, b


@pytest.mark.parametrize("size,text,mode", ALL)
def test_reference_ink_ends_within_the_advance(size, text, mode):
    """Java2D's own FontMetrics.stringWidth for each sample, from the generator's
    output. Guards tools/text_diff.py's JAVA_ADVANCE table against the assets."""
    b = tx.stats(_need(size, mode))["bbox"]
    assert b[2] <= tx.PEN_X + tx.JAVA_ADVANCE[size], b


# --------------------------------------------------------------------------
# Which mode each path produces -- the fact this ticket settled
# --------------------------------------------------------------------------
@pytest.mark.parametrize("size,text,_m", [(s, t, None) for s, t, _ in tx.SAMPLES])
def test_java2d_greyscale_reference_has_no_colour_fringe(size, text, _m):
    """VALUE_TEXT_ANTIALIAS_ON is a pure alpha blend of the glyph colour, so black
    text over a grey background can only produce greys."""
    assert tx.stats(_need(size, "grey"))["fringed"] == 0


@pytest.mark.parametrize("size,text,_m", [(s, t, None) for s, t, _ in tx.SAMPLES])
def test_java2d_lcd_reference_is_fringed(size, text, _m):
    """The other half of the fact, and the one that inverts the ticket's premise:
    Java2.setAntialiasedText sets LCD_HRGB (Java2.java:26), so ij1's *common* case
    is subpixel and the greyscale toolbar is the exception. Without this
    assertion, a reference regenerated in one mode would look like both."""
    assert tx.stats(_need(size, "lcd"))["fringed"] > 0


@pytest.mark.parametrize("size,text,_m", [(s, t, None) for s, t, _ in tx.SAMPLES])
def test_pyfiji_greyscale_path_has_no_colour_fringe(app, size, text, _m):
    """The ARGB32 target that `pyfiji.ui.painter.text_antialias_on` uses. No render
    hint reaches this: NoSubpixelAntialias, PreferAntialias and
    setRenderHint(TextAntialiasing, False) all leave Qt's output byte-identical,
    because the raster engine picks the glyph format from the paint device."""
    _need(size, "grey")
    mine, _ = tx.render_pyfiji(size, text, "grey")
    assert tx.stats(mine)["fringed"] == 0


@pytest.mark.parametrize("size,text,_m", [(s, t, None) for s, t, _ in tx.SAMPLES])
def test_pyfiji_default_path_is_fringed_like_ij1s_common_case(app, size, text, _m):
    """Not a defect: Qt's default subpixel output is what ij1's status line, info
    line, plots, histograms, dialogs and text windows all draw. A change that made
    PyFiji greyscale everywhere would break the majority to fix the minority, and
    this is the assertion that would catch it."""
    _need(size, "lcd")
    mine, _ = tx.render_pyfiji(size, text, "lcd")
    assert tx.stats(mine)["fringed"] > 0


# --------------------------------------------------------------------------
# Ink extent
# --------------------------------------------------------------------------
@pytest.mark.parametrize("mode", tx.MODES)
def test_more_tools_advance_matches_java2d_exactly(app, mode):
    """The 19 px ">>" is the one sample whose advance Qt and Java2D agree on: 22 px
    both. The three longer samples do not, which is the hinting question."""
    _need(19, mode)
    _, adv = tx.render_pyfiji(19, ">>", mode)
    assert adv == tx.JAVA_ADVANCE[19] == 22


@pytest.mark.parametrize("mode,ref_bbox", [("lcd", (10, 9, 31, 17)),
                                           ("grey", (11, 9, 30, 17))])
def test_subpixel_widens_the_ink_extent_by_a_pixel_each_side(app, mode, ref_bbox):
    """Deliberately NOT an equality assertion. Two things are being recorded.

    **The subpixel filter changes the extent.** Java2D's own ">>" spans columns
    11..30 in greyscale and 10..31 in LCD -- the same glyph, a pixel wider each
    side, purely from the filter. That is what made three of the toolbar's four
    text slots look like they started a pixel left of Fiji's: it was the filter,
    not the geometry, and switching the toolbar to greyscale fixed two of them.

    **An extent is only evidence in place.** Qt's mask here is a row taller than
    Java2D's at this tile's baseline of 20, yet in the toolbar -- at the baseline
    drawIcon actually uses -- the left edge and the 9-row height come out exactly
    right, which `tests/test_toolbar_vs_fiji.py` asserts. Both are true, because a
    glyph's extent depends on the sub-pixel phase of its pen. So this reference
    pins advances and antialiasing mode; the toolbar reference pins extents.
    """
    ref, (mine, _) = _need(19, mode), tx.render_pyfiji(19, ">>", mode)
    assert tx.stats(ref)["bbox"] == ref_bbox
    assert tx.stats(mine)["bbox"] == (10, 8, 31, 17)


def test_advance_widths_are_recorded_as_measured(app):
    """Not an equality assertion -- PyFiji does NOT match these, and that is the
    open hinting question. This pins the *measured Java2D values* so the hinting
    ticket starts from evidence, and fails if a font change moves PyFiji's numbers
    without anyone noticing."""
    got = {}
    for size, text, _ in tx.SAMPLES:
        _, adv = tx.render_pyfiji(size, text, "lcd")
        got[size] = adv
    assert got == {12: 145, 13: 175, 15: 361, 19: 22}, (
        "PyFiji's advances moved. Java2D's are "
        f"{tx.JAVA_ADVANCE} -- if this change closes the gap, that is the hinting "
        "ticket landing and this test should be replaced by an equality one.")


def test_the_reference_says_nothing_about_the_menu_bar():
    """A boundary worth asserting because it is easy to forget: the 15 px sample is
    Java2D drawing the menu labels as a string, but ij1's menu bar is a native
    java.awt.MenuBar (Menus.java:859) whose item widths Windows measures and whose
    text Windows draws. So this reference constrains PyFiji's *painted* text only.
    """
    assert np.asarray(_need(15, "lcd")).shape == (30, 400, 3)
