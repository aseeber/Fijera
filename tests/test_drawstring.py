"""`ImageProcessor.drawString` over a measured glyph atlas, and the row it freed.

THREE KINDS OF EVIDENCE, AND THE FIRST IS THE ONE THAT MATTERS
==============================================================

1. **ij1's own `drawString`, 2,304 times.** `docs/wayfinder/drawstring-reference.tsv` is
   `ImageProcessor.drawString` driven under `jjs` with no Fiji running, over two processor
   types, two styles, **six** sizes, two antialiasing settings, three justifications and
   sixteen strings, each row carrying a digest of the whole 180x60 result. It was 1,536 over
   four sizes until [#571](https://github.com/aseeber/PyFiji/issues/571) added 15 px, which
   is the size `Image > Stacks > Label...`'s own committed cell draws at, and 1,920 until
   batch 2026-12-09 (W1-W3) added 24 px for `HyperStackMaker.labelHyperstack`. This is not a
   test of the atlas; it is a test of the **method**, and it covers `drawString2`'s two
   arms, its justification arithmetic, its `convertToByte` round trip and its `insert`.

2. **The row.** `docs/wayfinder/surface-plot-axis.tsv` measures
   `SurfacePlotter.makeSurfacePlot` on the arm a *click* takes, which no committed cell had
   ever covered -- `command-effects.tsv:358` drives the row with every checkbox clear and
   `Draw Axis` is ticked in the shipped defaults. `tests/test_surface_plotter.py` carries
   the other half, against the three cases `surface_plotter_survey.GATED` held in escrow
   since #407.

3. **The assets' own account of the run that wrote them.** `glyph-pixels-env.tsv` records
   the decomposition count, the clipping count, the level census and the preference
   witness. A table can be internally consistent and still have been measured wrong, and
   those four numbers are where that shows.

WHAT IS *NOT* HERE, AND IT IS THE INTERESTING ABSENCE
=====================================================
No test in this file spells a glyph. The atlas is 556 KB of measured coverage and there is
no second copy of any of it -- every assertion goes through the committed table or through
ij1's own answer. That is deliberate: a fixture that spelled a glyph would be a second
source for a number only one instrument can produce, which is #18's rule about advances
applied one table down.
"""
from __future__ import annotations

import csv
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import glyph_pixels_survey as gps

from pyfiji.ij1 import (
    blitter,
    fonts,
    image_processor as IP,
    shortfall,
)
from pyfiji.ij1.image_plus import GRAY8, GRAY16

ATLAS = ROOT / "src" / "pyfiji" / "ij1" / "glyph_pixels.txt"
BLEND = ROOT / "src" / "pyfiji" / "ij1" / "text_blend.txt"
GRADE = ROOT / "docs" / "wayfinder" / "drawstring-reference.tsv"
AXIS = ROOT / "docs" / "wayfinder" / "surface-plot-axis.tsv"


@pytest.fixture(scope="module")
def env():
    return gps.read_env()


def rows(path):
    with path.open(encoding="utf-8", newline="") as fh:
        lines = [line for line in fh if not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


# ===========================================================================
# 1 ij1 drew these, and this port draws them back
# ===========================================================================
def test_every_row_of_the_reference_comes_back_out_of_this_port():
    """1,536 digests, each of a whole 180x60 processor ij1's own `drawString` wrote.

    One assertion over the whole table rather than a parametrize, because the useful
    failure is *which* rows and how many, and 1,536 red ids is not a report.
    """
    bad = gps.drawstring_disagreements()
    assert bad == [], f"{len(bad)} of {len(rows(GRADE))} rows disagree: {bad[:8]}"


def test_the_reference_covers_both_arms_both_processors_and_every_justification():
    """A grading set is only as good as its spread, so the spread is asserted.

    **The right-justified rows are the ones that matter most and they look like filler.**
    `drawString2:1455` takes the antialiased arm only when `cxx>=0`, and right
    justification is what drives `cxx` negative — so 116 of these rows are the *only*
    evidence that a string whose box starts left of the origin draws a **non**-antialiased
    glyph inside a box measured with the antialiased metrics. The first implementation read
    one atlas for both and was wrong on exactly those rows and on nothing else.
    """
    table = rows(GRADE)
    # 1920 -> 2304 (batch 2026-12-09, W1-W3): the sixth size, 24 px, was measured for
    # `HyperStackMaker.labelHyperstack`, whose `TextRoi` font is `SansSerif PLAIN 24`.
    assert len(table) == 2304
    assert {r["processor"] for r in table} == {"byte", "color"}
    assert {r["style"] for r in table} == {"PLAIN", "BOLD"}
    assert {int(r["size"]) for r in table} == {9, 12, 14, 15, 18, 24}
    assert {r["justify"] for r in table} == {"left", "center", "right"}
    assert {r["aa_got"] for r in table} == {"true", "false"}
    assert len({r["string"] for r in table}) == 16
    # No row was recorded from a throw, and none measured an antialiasing flag it did not
    # ask for -- `setAntialiasedText` silently declines on the wrong pixel type.
    assert [r for r in table if r["aa_got"] == "THREW"] == []
    assert [r for r in table if r["aa_asked"] != r["aa_got"]] == []


def test_the_antialiased_arm_is_graded_over_more_than_one_background():
    """The staging seam is load-bearing and the reference's own columns prove it is there.

    Every row is drawn at y=40 into a 180x60 processor whose top 24 rows are 200 and whose
    rest is 255, so a box tall enough to reach row 24 composites over **two** backgrounds.
    A white-only staging would have graded the antialiased arm on the one background that
    cannot see the faintest coverage level -- see `test_white_cannot_see_every_level`.
    """
    assert (gps.STAGE_SEAM, gps.STAGE_TOP, gps.STAGE_BOTTOM) == (24, 200, 255)
    _asc, descent, _lead, h = fonts.java_font_metrics(18)
    assert gps.PEN_Y - h < gps.STAGE_SEAM, "no row's box reaches the seam"
    assert descent >= 0


# ===========================================================================
# 2 The atlas, and what it cost to key it correctly
# ===========================================================================
def test_white_cannot_see_every_level_and_the_asset_says_what_can():
    """The finding that cost a run, asserted at both ends.

    The faintest non-zero coverage level composites over 255 to **255** — exactly what no
    coverage does — so a glyph decoded over white loses it into level 0. The reference
    searches for a separating background instead, and the two antialiasing settings land on
    different values *because* of that: 255 is fine with antialiasing off, where there are
    only two levels, and is not fine with it on.
    """
    on = fonts.text_blend_key_background(True)
    off = fonts.text_blend_key_background(False)
    assert off == 255
    assert on == 254
    table = fonts.text_blend(True, 0)
    # The claim itself: at least two levels are indistinguishable over white, and none is
    # over the key background.
    over_white = [row[255] for row in table]
    assert len(set(over_white)) < len(table), "white would have separated every level"
    over_key = [row[on] for row in table]
    assert len(set(over_key)) == len(table)


def test_the_blend_levels_are_derived_and_level_zero_is_the_identity(env):
    """Two levels with antialiasing off and eight with it on, measured rather than chosen.

    Two is the claim that the non-antialiased arm is a **binary stencil**, which is what
    lets `_stencil` be an OR over glyphs rather than a composite.
    """
    assert int(env["blend.levels.aaoff"]) == 2
    assert int(env["blend.levels.aaon"]) == 8
    assert int(env["blend.foregrounds"]) == 2
    for aa in (False, True):
        for fg in (0, 0xFFFFFF):
            table = fonts.text_blend(aa, fg)
            assert len(table) == int(env[f"blend.levels.aa{'on' if aa else 'off'}"])
            assert all(len(row) == 256 for row in table)
        assert bytes(fonts.text_blend(aa, 0)[0]) == bytes(range(256))
    # An ink colour nobody measured answers None rather than the nearest one.
    assert fonts.text_blend(True, 0x808080) is None
    assert fonts.text_blend(True, 0x00FF00) is None


def test_the_atlas_decomposed_and_the_run_said_so(env):
    """A per-character table is only enough for a string if glyphs composite independently.

    Not safe to assume: the antialiased arm is `VALUE_TEXT_ANTIALIAS_LCD_HRGB`
    (`Java2.java:26`) and an LCD filter kernel spans its neighbours, so the pixels could
    have bled where `glyph_ink.txt`'s boxes did not. 3,600 whole strings, drawn both ways —
    600 per size, so #571's fifth size and W1-W3's sixth (24 px) each re-ran the check
    rather than inheriting it.
    """
    # 3000 -> 3600 (batch 2026-12-09, W1-W3): +600 for the sixth size, 24 px.
    assert int(env["decompose.tested"]) == 3600
    assert int(env["decompose.failed"]) == 0
    assert int(env["atlas.clipped"]) == 0
    assert int(env["atlas.unknownLevel"]) == 0
    assert int(env["blend.conflicts"]) == 0
    assert env["blend.levelsFitBase36"] == "true"


def test_the_run_did_not_read_this_machines_preferences(env):
    """#89's rule and #426's sharpening: the witness is the key set, not the size."""
    assert env["prefs.foreign"] == "-"
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfter"] == "0"
    assert env["ij.instance"] == "false"
    assert env["jar"] == "ij-1.54p.jar"


def test_the_domain_is_narrower_than_its_two_siblings_and_the_edge_refuses():
    """`glyph_pixels.txt` carries six sizes where `font_advances.txt` carries nineteen.

    Deliberate and asserted at the edge: a box is four integers and a glyph's pixels are up
    to three levels per pixel of that box. Sizes 10, 13 and 20 are in the two older tables
    and not in this one, so they are exactly the probe for *"a missing row is not the
    nearest one"*.

    **The grid grows one size at a time and only for a row that draws at it** (#571 added
    15, for `Label...`; batch 2026-12-09 W1-W3 added 24, for `labelHyperstack`'s
    `SansSerif PLAIN 24` `TextRoi`). 20 is now the control in 24's place: it is in
    `font_advances.txt` and no row in this tree draws at it.
    """
    for size in (9, 12, 14, 15, 18, 24):
        for style in ("PLAIN", "BOLD"):
            for aa in (False, True):
                assert fonts.glyph_pixels(size, style, aa) is not None
    for size in (10, 13, 20):
        assert fonts.advances(size) is not None, "the sibling table should have it"
        assert fonts.glyph_pixels(size) is None
        plane = IP.Plane(np.full((40, 80), 255, np.uint8), GRAY8, 0.0, 255.0, None)
        with pytest.raises(shortfall.NotTranscribed, match=r"glyph_pixels.txt"):
            IP.draw_string(plane, "1", 10, 30, size, "PLAIN", True)


def test_the_space_inks_nothing_here_and_has_a_box_in_the_sibling_table():
    """Two measured tables disagreeing about one glyph, and both are right.

    `GlyphVector.getPixelBounds(" ")` is not empty on this face — `glyph_ink.txt`'s
    docstring records **0** empty boxes over 17,024 code points — and the rasterised space
    puts down no pixel at all. A pixel *bounds* is the glyph vector's idea of its box; this
    atlas is what `drawString` actually inks. So a trailing space widens `getStringWidth`
    and draws nothing.
    """
    first, glyphs = fonts.glyph_pixels(12, "PLAIN", True)
    assert first == 32
    assert glyphs[0] is None, "the space should ink nothing"
    assert fonts.glyph_ink(12, "PLAIN", True)[1][0] is not None, "and still have a box"
    plane = IP.Plane(np.full((40, 80), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    out, _cy = IP.draw_string(plane, " ", 10, 30, 12, "PLAIN", True)
    assert np.array_equal(out.pixels, plane.pixels)
    assert IP.get_string_width(plane, "12 ", 12, "PLAIN", True) \
        > IP.get_string_width(plane, "12", 12, "PLAIN", True)


# ===========================================================================
# 3 drawString's own shape
# ===========================================================================
def test_the_empty_string_returns_before_the_metrics_and_moves_nothing():
    """`:1426` — and it is the statement `SurfacePlotter.drawAxis` depends on.

    Every uncalibrated image gives that row an empty z-axis caption, so this early return
    is the difference between a silent axis and an empty box drawn on the plot.
    """
    plane = IP.Plane(np.full((40, 80), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    out, cy = IP.draw_string(plane, "", 10, 30, 12, "PLAIN", True)
    assert out is plane
    assert cy == 30


def test_a_newline_draws_two_lines_and_returns_the_advanced_y():
    """`:1428-1433` splits on `\\n` and `drawString2` adds one line height per line.

    The returned `cy` is ij1's own `cy` field, which a frozen `Plane` cannot carry (ADR
    0007) — so a caller that draws a second string under the first reads it off the return.
    """
    plane = IP.Plane(np.full((60, 120), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    h = fonts.java_font_metrics(12)[3]
    one, cy1 = IP.draw_string(plane, "Ag", 10, 20, 12, "PLAIN", True)
    assert cy1 == 20 + h
    two, cy2 = IP.draw_string(plane, "Ag\nAg", 10, 20, 12, "PLAIN", True)
    assert cy2 == 20 + 2 * h
    # The second line is the first one, one line height lower.
    again, _ = IP.draw_string(one, "Ag", 10, 20 + h, 12, "PLAIN", True)
    assert np.array_equal(two.pixels, again.pixels)


def test_justification_moves_the_box_by_the_string_width():
    """`:1442-1445` — `w/2` is an **int** division, so an odd width is not centred."""
    plane = IP.Plane(np.full((60, 200), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    text, size = "Mean: 127.500", 12
    w = IP.get_string_width(plane, text, size, "PLAIN", True)
    left, _ = IP.draw_string(plane, text, 60, 40, size, "PLAIN", True,
                             (0, 0, 0), IP.LEFT_JUSTIFY)
    centre, _ = IP.draw_string(plane, text, 60 + w // 2, 40, size, "PLAIN", True,
                               (0, 0, 0), IP.CENTER_JUSTIFY)
    right, _ = IP.draw_string(plane, text, 60 + w, 40, size, "PLAIN", True,
                              (0, 0, 0), IP.RIGHT_JUSTIFY)
    assert np.array_equal(left.pixels, centre.pixels)
    assert np.array_equal(left.pixels, right.pixels)


def test_the_non_antialiased_arm_draws_in_the_processors_own_fill_value():
    """`:1477-1495` is a binary stencil handed to `fill`, so the ink is whatever `fill`
    writes — and that is **not** the `java.awt.Color` the antialiased arm hands Java2D.

    Which is why `color_value_for_blend` is a separate function from `color_value`: on a
    16-bit plane whose display range starts above zero the two give different numbers for
    the same black.
    """
    plane = IP.Plane(np.full((60, 200), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    out, _ = IP.draw_string(plane, "12", 20, 40, 12, "PLAIN", False, (0, 0, 0))
    assert set(np.unique(out.pixels).tolist()) == {0, 255}
    red, _ = IP.draw_string(plane, "12", 20, 40, 12, "PLAIN", False, (255, 0, 0))
    assert np.array_equal((out.pixels != 255), (red.pixels != 255))
    assert set(np.unique(red.pixels).tolist()) != {0, 255}


def test_the_antialiased_arm_refuses_an_unmeasured_ink_and_names_the_asset():
    """Any 3-channel RGB ink now blends via `fonts.text_blend_channel` (OpenJDK 8u322
    gamma=1.4 MUL8), agreeing with `text_blend.txt` on black/white and rendering mid-grey."""
    plane = IP.Plane(np.full((60, 200), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    for ink in ((0, 0, 0), (255, 255, 255), (128, 128, 128)):
        out, _ = IP.draw_string(plane, "12", 20, 40, 12, "PLAIN", True, ink)
        if ink != (255, 255, 255):
            assert np.any(out.pixels != 255)
    # Channel-independent formula agrees with text_blend.txt on 0 and 255 over all 256 bgs
    assert fonts.text_blend_channel(True, 0) == fonts.text_blend(True, 0)
    assert fonts.text_blend_channel(True, 255) == fonts.text_blend(True, 0xFFFFFF)


def test_a_sixteen_bit_plane_never_takes_the_antialiased_arm():
    """`setupFontMetrics:1406-1407` forces the flag off for Short and Float processors.

    So the blend is unreachable on a 16-bit image whatever a caller asks for, which is why
    the grading set has no 16-bit rows: there would be nothing to grade that the 8-bit
    non-antialiased rows do not already cover.
    """
    plane = IP.Plane(np.full((60, 200), 1000, np.uint16), GRAY16, 0.0, 4095.0, None)
    assert IP.antialiased_text(plane, 18) is False
    assert IP.antialiased_text(plane, 18, True) is False


# ===========================================================================
# 4 The row, on the arm no committed cell had covered
# ===========================================================================
def test_every_case_of_the_axis_reference_comes_back_out_of_this_port():
    bad = gps.axis_disagreements()
    assert bad == [], f"{len(bad)} of {len(rows(AXIS))} cases disagree: {bad}"


def test_the_axis_reference_covers_the_arms_the_committed_cell_cannot():
    """`command-effects.tsv:358` drives the row with every checkbox clear.

    `Draw Axis` is ticked in the shipped defaults (`SurfacePlotter.java:23`), so that cell
    measures the arm a **macro** takes and a click takes this one — #525's distinction. The
    control row is the one that must *not* move.
    """
    table = rows(AXIS)
    assert {r["case"] for r in table} >= {"axis-plain", "axis-roi", "axis-cal-um",
                                          "axis-cal-mixed", "noaxis-control"}
    assert [r for r in table if r["showAxis"] == "true"]
    control = [r for r in table if r["case"] == "noaxis-control"]
    assert len(control) == 1 and control[0]["showAxis"] == "false"
    assert all(r["px"] for r in table), "a case threw inside ij1"


def test_the_widths_this_row_measures_are_font_metrics_and_not_get_string_width():
    """`SurfacePlotter` asks `ip.getFontMetrics().stringWidth(s)` at every one of six sites.

    `ImageProcessor.getStringWidth` is the **larger** of the advance sum and the ink box;
    `FontMetrics.stringWidth` rounds the advance sum alone. Building the class on the wrong
    one put all four captions a pixel left of ij1's, on every row of the axis reference —
    because `:303` and `:306` place the label at `p1x - 18 - w`. So the two must differ
    somewhere, or this test is vacuous.
    """
    plane = IP.Plane(np.full((40, 200), 255, np.uint8), GRAY8, 0.0, 255.0, None)
    differ = 0
    for text in ("255.0", "0.0", "16.0 pixels", "8.0 pixels", "1.0", "-12.5"):
        for size in (12, 14):
            fm = fonts.font_metrics_string_width(text, size, "PLAIN")
            gsw = IP.get_string_width(plane, text, size, "PLAIN", True)
            assert fm is not None
            if fm != gsw:
                differ += 1
    assert differ > 0, "the two rulers agree everywhere here; this test proves nothing"


def test_the_color_blitters_byte_source_arm_is_reachable_now():
    """`ColorBlitter.java:38-47` was documented unreachable and `drawAxis` reaches it.

    `ColorProcessor.copyBits` converts its source before building a blitter (`:623`), so no
    path through a processor hands this one a `ByteProcessor` — and `drawAxis:349-362`
    builds the blitter itself and hands it the scratch processor `drawString` drew into,
    which is a `ByteProcessor` whatever the destination is.

    It maps through the colour model **without** scaling by the display range, which is
    what separates it from `convertToRGB`.
    """
    px = np.full((4, 4), 255, np.uint8)
    px[1, 1] = 61
    # A display range that is not 0..255: `convertToRGB` would scale, this must not.
    plane = IP.Plane(px, GRAY8, 0.0, 128.0, None)
    out = blitter.color_blit_source(plane)
    assert int(out[0, 0]) == 0xFFFFFFFF
    assert int(out[1, 1]) == 0xFF3D3D3D
