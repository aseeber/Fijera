"""Assert the parts of PyFiji's toolbar that are *exactly* Fiji's pixels.

`docs/wayfinder/toolbar-fiji-609x31.png` is ij1's toolbar as Java2D rasterised it,
so these are not tests against PyFiji's own output — they are tests against the
target. That is a stronger thing than a snapshot, and it is why they live here
rather than in a review checklist.

Deliberately no tolerance on what does NOT match exactly. The residual is
antialiasing coverage in stroke and glyph interiors, ADR 0001 sets a *perceptual*
bar and declined to name a number, and inventing one here would quietly convert
that bar into a numeric one. The residual is reviewed instead, on the sheet
`tools/toolbar_diff.py --sheet` writes. What IS asserted is everything that is
exactly equal, plus the ink *extents*, because an extent moving by a whole pixel is
a transcription error rather than a rasteriser disagreement — which is exactly how
three bugs were caught.
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools"))

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication            # noqa: E402

import toolbar_diff as td                             # noqa: E402
from pyfiji.ij1 import toolbar                        # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def rendered(app):
    if not os.path.exists(td.REFERENCE):
        pytest.skip(f"no reference at {td.REFERENCE}")
    mine, ref = td.render_pyfiji(), td.reference()
    if mine.size != ref.size:
        pytest.skip(f"size mismatch {mine.size} vs {ref.size}")
    return (np.asarray(mine).astype(int), np.asarray(ref).astype(int),
            td.strength(mine), td.strength(ref))


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
def test_reference_is_the_pinned_size():
    assert td.reference().size == (toolbar.TOOLBAR_W, toolbar.TOOLBAR_H) == (609, 31)


def test_unpainted_region_is_the_dead_space_only():
    """909 pixels: row 0, column 0, and the 9 px gap. Nothing else, because
    fill3DRect covers every button from button_x(i) to button_x(i)+29."""
    m = td.unpainted_mask()
    assert int(m.sum()) == 909
    assert m[0].all()                         # row 0 belongs to no button
    assert m[1:, 0].all()                     # nor does column 0
    assert m[1:, 361:370].all()               # the gap, GAP_SIZE wide
    assert not m[1:, 1:31].any()              # slot 0 is painted
    assert not m[1:, 370:400].any()           # slot 13 is painted


def test_reference_dead_space_is_black_and_pyfiji_paints_it_grey(rendered):
    """The reference's black there is an un-cleared BufferedImage, not ij1:
    Toolbar.paint() is drawButtons() alone and the file has no clearRect. On
    screen the peer fills it with ImageJ.backgroundColor. If this ever fails,
    read tools/toolbar_diff.py before "fixing" PyFiji."""
    am, ar, _, _ = rendered
    m = td.unpainted_mask()
    assert (ar[m] == 0).all()
    assert (am[m] == np.array(toolbar.BACKGROUND)).all()


# --------------------------------------------------------------------------
# Exact matches
# --------------------------------------------------------------------------
def test_every_bevel_pixel_is_exactly_fijis(rendered):
    """2318 pixels of asymmetric fill3DRect edging, in four flat colours on
    axis-aligned lines. No rasteriser has any latitude here."""
    am, ar, _, _ = rendered
    bev = td.bevel_mask()
    assert int(bev.sum()) == 2318
    assert int((bev & (am != ar).any(-1)).sum()) == 0


def test_the_gap_is_exactly_nine_pixels_wide_and_holds_no_button(rendered):
    """Toolbar.java:1084 — the dead slot between the two tool groups. Its width is
    GAP_SIZE and it is never scaled.

    "Holds no button" is asserted as *uniformity*, not as absence of ink: the two
    images disagree on the colour of dead space (black in the reference, 237 on
    screen — see the docstring above), but neither may put a bevel or an icon
    stroke in it, so each must be a single flat colour across the whole gap.
    """
    am, ar, _, _ = rendered
    x0 = toolbar.button_x(11) + toolbar.BUTTON_WIDTH
    x1 = toolbar.button_x(13)
    assert x1 - x0 == toolbar.GAP_SIZE == 9
    for name, img in (("reference", ar), ("pyfiji", am)):
        block = img[1:, x0:x1].reshape(-1, 3)
        assert len(np.unique(block, axis=0)) == 1, f"{name} draws in the gap"


@pytest.mark.parametrize("index,why", [
    (0, "the pressed button: sunken bevel plus an axis-aligned rectangle"),
    (6, "the multi-point icon: five crosshairs of axis-aligned lines and dots"),
    (19, "CUSTOM7, empty in the measured install"),
])
def test_slot_is_pixel_identical_to_fiji(rendered, index, why):
    am, ar, _, _ = rendered
    x0, x1 = td.slot_span(index)
    assert int((am[1:, x0:x1] != ar[1:, x0:x1]).any(-1).sum()) == 0, why


# --------------------------------------------------------------------------
# Ink extents -- a whole-pixel move here is a transcription error
# --------------------------------------------------------------------------
NON_TEXT = [i for i in td.SLOTS if i not in (13, 14, 15, 20)]


@pytest.mark.parametrize("index", NON_TEXT)
def test_ink_extent_matches_fiji_exactly(rendered, index):
    """Every slot that does not draw text. Of the four that do, slot 13 and the
    left edge of slot 20 are exact and asserted below; slots 14 and 15 still start
    one pixel left, which is Qt's glyph rasterisation rather than PyFiji's
    geometry."""
    _, _, sm, sr = rendered
    assert td.ink_stats(sm, index)["bbox"] == td.ink_stats(sr, index)["bbox"]


# --------------------------------------------------------------------------
# Text: greyscale, not subpixel
# --------------------------------------------------------------------------
def test_more_tools_glyphs_are_greyscale_like_fijis(rendered):
    """Toolbar.java:294 sets VALUE_TEXT_ANTIALIAS_ON, which is *greyscale* -- one
    of only five sites in ij1 that do, against twenty files that install the
    subpixel LCD_HRGB through Java2.setAntialiasedText. So a blend here is a pure
    alpha blend of the glyph colour and G==B wherever the ink is red.

    Slot 20 is the only valid place to test this. Its ink is C900 = (144,0,0), a
    pure red; the three Menu tools' labels are C037 = (0,48,112), a blue, so G!=B
    is legitimate there and the reference itself scores 192 "fringed".
    """
    am, ar, _, _ = rendered
    x0, x1 = td.slot_span(toolbar.MORE_TOOLS_INDEX)
    fiji = int((ar[:, x0:x1, 1] != ar[:, x0:x1, 2]).sum())
    mine = int((am[:, x0:x1, 1] != am[:, x0:x1, 2]).sum())
    assert fiji == 0, "the reference should have no fringes to begin with"
    assert mine == 0, ("subpixel text in the toolbar: 91 fringed pixels here is "
                       "what the widget's own RGB32 backing store produces, so "
                       "pyfiji.ui.painter.text_antialias_on is not being used")


@pytest.mark.parametrize("index", (13, 14, 15))
def test_menu_tool_ink_extents_match_fiji_on_every_edge_but_the_left(rendered, index):
    """Three of the four edges, and the row count, for each of Fiji's Menu tools.

    The left edge is deliberately **not** asserted, and #17 is why. These slots are
    icon strings drawing a 12 px capital and two 10 px lowercase letters, and at
    12 px Qt's grid-fitting puts `D`, `S` and `L` one pixel left of Java2D's while
    getting their advances exactly right. That is a residual in the glyph mask, not
    a transcription error -- the other three edges and the height all land -- so it
    goes on the review sheet (`tools/toolbar_diff.py --sheet`) for eyes.

    Pinning the left edge at its *current* value was the tempting alternative and
    is what #14 ruled out: it would convert a known divergence into an
    expectation, which is assertion against yesterday's output rather than against
    Java2D. Slot 13's left edge did match under `PreferNoHinting`; buying it back
    would cost the 10 px `T`'s row count and every advance width in the bar.
    """
    _, _, sm, sr = rendered
    a, b = td.ink_stats(sm, index), td.ink_stats(sr, index)
    assert a["bbox"][1:] == b["bbox"][1:], f"slot {index}: top/right/bottom moved"
    assert a["bbox"][3] - a["bbox"][1] == b["bbox"][3] - b["bbox"][1]


def test_more_tools_glyphs_start_where_fijis_do_and_are_nine_rows_tall(rendered):
    """Two of the three edges of the ">>" are exact; the right edge is one pixel
    wider and is not asserted.

    The 9 rows are why 19 px is the one size `pyfiji.ui.fonts.hinting_for` leaves
    on PreferNoHinting: full hinting draws this chevron **ten** rows. #17 kept
    that, so this is no longer a hostage to an open question -- it is the assertion
    the hinting band's upper end exists to protect.
    """
    _, _, sm, sr = rendered
    a, b = td.ink_stats(sm, 20), td.ink_stats(sr, 20)
    assert (a["bbox"][0], a["bbox"][1]) == (b["bbox"][0], b["bbox"][1])
    assert a["bbox"][3] - a["bbox"][1] + 1 == b["bbox"][3] - b["bbox"][1] + 1 == 9


@pytest.mark.parametrize("index", NON_TEXT)
def test_ink_centroid_is_within_a_third_of_a_pixel(rendered, index):
    """Not a fidelity tolerance -- a guard that stroke normalisation is still on.
    Before it, these ran to 0.9 px and the sign was systematic (PyFiji up and
    left); a regression would show here long before it showed in the extents."""
    _, _, sm, sr = rendered
    a, b = td.ink_stats(sm, index), td.ink_stats(sr, index)
    if not a["mass"] or not b["mass"]:
        return
    d = ((a["cx"] - b["cx"]) ** 2 + (a["cy"] - b["cy"]) ** 2) ** .5
    assert d < 1 / 3, f"slot {index} centroid off by {d:.2f} px"


def test_more_tools_icon_decodes_to_the_documented_constants():
    """The ">>" is an icon *string* and goes through the interpreter, which is
    what put it in the right place. These constants are now derived facts about
    that string rather than inputs, so they should agree with it."""
    from pyfiji.ij1.toolbar import (MORE_TOOLS_COLOR, MORE_TOOLS_FONT_SIZE,
                                    MORE_TOOLS_ICON, icon_digit)
    assert MORE_TOOLS_ICON == "C900T0d18>T6d18>"
    v = [icon_digit(c) for c in "900"]
    assert tuple(x * 16 for x in v) == MORE_TOOLS_COLOR
    assert icon_digit("1") * 10 + icon_digit("8") + 1 == MORE_TOOLS_FONT_SIZE
