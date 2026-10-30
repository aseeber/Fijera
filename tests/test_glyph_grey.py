"""The greyscale glyph table, and PyFiji's raster `drawString` graded against Java2D's.

[#629](https://github.com/aseeber/PyFiji/issues/629). `tools/glyph_grey_survey.py --measure`
is what wrote the assets, under `jjs` with no Fiji running; this file is the ratchet over
them, and it is the suite rather than the sweep for `tools/glyph_pixels_survey.py`'s reason:
a reference grader of that shape has no `--check`, because the assertions would then have
two owners.

WHAT THE ASSETS ARE AND WHY THERE ARE TWO ATLASES
=================================================
`src/pyfiji/ij1/glyph_pixels.txt` is `VALUE_TEXT_ANTIALIAS_LCD_HRGB` — what
`ij.util.Java2.setAntialiasedText` sets (`Java2.java:26`) and therefore what every caller of
`ImageProcessor.drawString` gets. `src/pyfiji/ij1/glyph_pixels_grey.txt` is
`VALUE_TEXT_ANTIALIAS_ON`, which two rows reach through a `Graphics2D` instead:
`LutViewer.java:50` names it, and `ImagePlus.flatten` sets `KEY_ANTIALIASING` ON and leaves
the text hint deferring to it.

The measurement that makes those one table rather than two is in
`docs/wayfinder/glyph-grey-env.tsv` and is asserted below: **0 differing pixels of
1,658,880** between the two hint settings.

THE FINDING THAT REACHES FURTHEST IS ABOUT A SURFACE AND NOT A HINT
===================================================================
`SurfaceData.canRenderLCDText` requires `getTransparency() == OPAQUE`, so on a
`TYPE_INT_ARGB` image `SunGraphics2D.getTextPipe` falls back to the greyscale renderer
without saying so. `ImagePlus.flatten:3231` makes exactly a `TYPE_INT_ARGB`, so **no overlay
element drawn through it can be sub-pixel text whatever hint its own drawing code sets** —
and `glyph_pixels.txt` is unreachable from there however the call gets made. The env table
carries both readings and §1 asserts the contrast rather than one side of it.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import glyph_grey_survey as ggs                                   # noqa: E402

from pyfiji.ij1 import fonts                                      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                   # noqa: E402
from pyfiji.raster_painter import RasterPainter                   # noqa: E402

ENV = ggs.read_env()


# ===========================================================================
# 1. What the jjs round measured
# ===========================================================================

def test_the_two_hint_settings_the_rows_set_are_one_rasteriser():
    """The first thing [#629](https://github.com/aseeber/PyFiji/issues/629) asked, answered
    as a count rather than as an argument.

    `LutViewer.java:50` sets `KEY_TEXT_ANTIALIASING` to `VALUE_TEXT_ANTIALIAS_ON` and leaves
    `KEY_ANTIALIASING` at Java2D's own OFF; `ImagePlus.flatten` sets `KEY_ANTIALIASING` ON
    and never names the text hint, so it stays at `VALUE_TEXT_ANTIALIAS_DEFAULT` and follows.
    Over ten faces, twelve strings and six backgrounds the two draw the same pixels.
    """
    assert int(ENV["hint.pixels"]) == 1658880
    assert int(ENV["hint.showlutVsFlatten"]) == 0
    assert int(ENV["hint.nonGrey"]) == 0, "every pixel is a grey, so one level per pixel"
    assert int(ENV["hint.argbVsRgbSurface"]) == 0, (
        "and the surface does not move the greyscale arm, which is what lets one table "
        "serve a flatten's ARGB buffer and a createImage offscreen")


def test_the_lcd_hint_is_only_lcd_on_an_opaque_surface():
    """**The finding that is not about either row and reaches further than both.**

    `SurfaceData.canRenderLCDText` requires `Transparency.OPAQUE`. Measured over the same
    population: `VALUE_TEXT_ANTIALIAS_LCD_HRGB` differs from `VALUE_TEXT_ANTIALIAS_ON` in
    **0** pixels on a `TYPE_INT_ARGB` surface and in tens of thousands on a `TYPE_INT_RGB`
    one, most of those with their three channels disagreeing — which is what sub-pixel text
    looks like and what the translucent surface never produces.

    The first draft of `tools/glyph_grey_reference.js` measured the LCD arm on `TYPE_INT_ARGB`
    only, reported 0, and that reads as *the two rasterisers agree*. It is the opposite.
    """
    assert int(ENV["hint.lcdOnTranslucentVsGrey"]) == 0
    assert int(ENV["hint.lcdOnOpaqueVsGrey"]) > 0
    assert int(ENV["hint.lcdOnOpaqueNonGrey"]) > 0
    assert int(ENV["hint.lcdOnOpaqueNonGrey"]) < int(ENV["hint.lcdOnOpaqueVsGrey"]), (
        "a sub-pixel glyph has grey pixels in it too, so the non-grey count is a subset")


def test_the_blend_is_a_formula_and_the_four_that_lost_are_named():
    """`grey_blend` is `MUL8(fg, a) + MUL8(bg, 255 - a)`, measured exact.

    The reference evaluated five candidate rules at every background 0..255, four inks and
    253 distinct coverages — 35,389,440 cells — and only this one is right everywhere. The
    four that lose are each out by **one**, which is the amount that makes a glyph edge wrong
    and a test on round numbers green.

    `fonts.grey_blend` is re-derived here against the losing candidate the worst cell names,
    so the difference is a worked example and not a claim.
    """
    assert int(ENV["blend.cells"]) == 35389440
    assert int(ENV["blend.residual.srcOverMul8"]) == 0
    for name in ("roundHalfUp", "roundHalfEven", "truncDiv", "mul8"):
        assert int(ENV[f"blend.residual.{name}"]) == 1, name

    # The worst cell `roundHalfUp` records: coverage 19, background 1, a mid-grey ink.
    assert fonts.grey_blend(19, 1, 128) == 11
    assert round(1 + (128 - 1) * 19 / 255) == 10, "the rounded lerp, and it is wrong by one"
    assert fonts.mul8(128, 19) + fonts.mul8(1, 255 - 19) == 11


def test_the_coverage_is_decoded_white_on_black_and_the_round_trip_agrees():
    """Why the atlas carries no key background where its sibling must.

    `glyph_pixels.txt` is decoded over 254, because the LCD blend is gamma-corrected and its
    faintest level composites over 255 to 255 — indistinguishable from no coverage. Here a
    glyph drawn **white on black** leaves `255*a/255` under every candidate above, an exact
    integer with nothing to round, so the coverage comes back whatever the compositing rule
    turns out to be.

    The black-on-white recovery is measured against it rather than argued about: 0 of 11,520
    probe pixels disagree. That number is only interesting because the first draft recovered
    the other way and every blend candidate came back wrong by one for it.
    """
    assert int(ENV["blend.coverRoundTrip"]) == 0
    assert int(ENV["blend.coverPixels"]) == 11520
    assert int(ENV["blend.coverageValues"]) > 36, (
        "and this is why the encoding is a byte rather than one base-36 digit: the LCD "
        "rasteriser emits 8 distinct coverage curves and this one emits far more than a "
        "single character can index")
    body = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
            / "glyph_pixels_grey.txt").read_text(encoding="utf-8")
    assert "keyBackground" not in body


def test_it_decomposes_so_a_per_character_table_is_enough_for_a_string():
    """Whole strings drawn both ways and diffed per pixel: 0 of 1,500 differ.

    The LCD sibling had to ask because an LCD filter kernel spans its neighbours. This arm
    has no such kernel, which is a reason to expect the answer and not a reason to skip the
    question — `raster_painter.draw_string` composites glyph by glyph at the running advance
    and would be wrong for every string if this were not 0.
    """
    assert int(ENV["decompose.failed"]) == 0
    assert int(ENV["decompose.tested"]) == 1500


def test_the_round_touched_no_preference_and_had_no_fiji_in_it():
    """#89's witness, and `docs/agents/measuring.md` §3's claim about this rung.

    The witness is the preference **key set** and not its size (#426), and the instrument
    says in its own output that there was no ImageJ instance.
    """
    assert ENV["prefs.foreign"] == "-"
    assert int(ENV["prefs.keysBefore"]) == int(ENV["prefs.keysAfter"]) == 0
    assert ENV["ij.instance"] == "false"
    assert ENV["instrument"].startswith("jjs")


# ===========================================================================
# 2. The atlas, read back
# ===========================================================================

def test_the_grey_atlas_has_its_siblings_domain_and_answers_none_outside_it():
    """`glyph_pixels_grey` and `glyph_pixels` cover the same grid, deliberately.

    One rule in `ij1/fonts.py` then covers both, which is what makes a caller's refusal
    sentence the same shape whichever atlas it needed. Outside the grid both answer `None`
    and the caller raises — #18's rule that a missing row is not the nearest one.
    """
    sizes = sorted(int(v) for v in ENV["sizes"].split(","))
    for size in sizes:
        for style in ("PLAIN", "BOLD"):
            grey = fonts.glyph_pixels_grey(size, style)
            lcd = fonts.glyph_pixels(size, style, True)
            assert grey is not None and lcd is not None, (size, style)
            assert grey[0] == lcd[0] == int(ENV["firstChar"])
            assert len(grey[1]) == len(lcd[1])
    assert fonts.glyph_pixels_grey(13, "PLAIN") is None
    assert fonts.glyph_pixels_grey(12, "ITALIC") is None


def test_a_glyphs_coverage_box_matches_the_ink_box_the_other_table_measured():
    """Two assets, one measured as a box and one as pixels, agreeing on the box.

    `glyph_ink.txt` is `GlyphVector.getPixelBounds`; this atlas is what `drawString`
    actually inks. They are different measurements and they are allowed to disagree — the
    space is the standing example, where the box is `(-1, 2)` and the raster is empty — so
    the assertion is over the digits these rows draw, where both tables have ink.
    """
    first, glyphs = fonts.glyph_pixels_grey(12, "PLAIN")
    for ch in "0255":
        glyph = glyphs[ord(ch) - first]
        assert glyph is not None, ch
        x, y, w, h, coverage = glyph
        assert len(coverage) == w * h
        assert (x, y, w, h) == (1, -9, 5, 9), "all three digits share a box at this face"
        assert min(coverage) == 0, "a box has corners the glyph does not reach"
        assert max(coverage) > 200
        assert y < 0, "the box's top is above the baseline"
    # **`0` has no fully covered pixel at this size and `2` and `5` have four each**, which
    # is the measurement worth keeping out of the three: a round stroke at 12 px never
    # covers a whole pixel, so an implementation that treated 255 as *the* ink value would
    # draw this row's first label and nothing else wrong.
    assert max(glyphs[ord("0") - first][4]) == 253
    for ch in "25":
        assert sum(1 for v in glyphs[ord(ch) - first][4] if v == 255) == 4
    assert glyphs[ord(" ") - first] is None, "the space inks nothing"


# ===========================================================================
# 3. The port drives the reference
# ===========================================================================

def test_every_row_of_the_grading_set_reproduces():
    """**The ticket.** 223 whole-raster digests from Java2D, reproduced by `RasterPainter`.

    `tools/glyph_grey_survey.py --compare` is the same comparison behind a flag and this is
    the suite's copy of it, called rather than restated so the two cannot drift. The digest
    is over the packed ARGB raster, four big-endian bytes per pixel, so the background fill
    and the clip are inside the answer as well as the glyphs.

    The last three rows are `LutViewer.java:116-118`'s own strings at their own coordinates
    on a 326x188 canvas, which is the row's text graded on its own geometry rather than on a
    sample.
    """
    assert ggs.compare() == 0


def test_the_grading_set_covers_both_hint_settings_and_three_inks():
    """What §3's one call is actually over, stated so a shrunken asset is visible.

    A grader that silently lost its `flatten` half would still pass the call above.
    """
    import csv

    with ggs.GRADE.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    assert len(rows) == int(ENV["grade.rows"])
    assert {(r["shape_aa"], r["text_aa"]) for r in rows} == {
        ("false", "true"), ("true", "default")}
    assert len({r["fg"] for r in rows}) == 3
    assert len({r["bg"] for r in rows}) == 4
    assert {(r["string"], int(r["x"]), int(r["y"])) for r in rows
            if int(r["w"]) == 326} == {("0", 31, 177), ("255", 281, 177), ("255", 7, 24)}


# ===========================================================================
# 4. What the painter still refuses, and that it refuses by name
# ===========================================================================

def _painter(size=12, bold=False, text_aa=True):
    p = RasterPainter(40, 24)
    p.set_color((255, 255, 255))
    p.fill_rect(0, 0, 40, 24)
    p.set_text_antialias(text_aa)
    if size is not None:
        p.set_font(size, bold)
    p.set_color((0, 0, 0))
    return p


def test_an_unmeasured_size_a_missing_face_and_an_outside_code_point_each_refuse_by_name():
    """Three arms, three sentences, and none of them a wrong answer quietly drawn.

    The size and the code point are `fonts.glyph_pixels_grey`'s domain edge seen from the
    caller; the face is `java.awt.Graphics`'s own default, which is a component's font and
    which a raster with no component has no way to read.
    """
    with pytest.raises(NotTranscribed, match="SansSerif PLAIN 13"):
        _painter(size=13).draw_string("0", 4, 18)
    with pytest.raises(NotTranscribed, match="code points"):
        _painter().draw_string("中", 4, 18)
    with pytest.raises(NotTranscribed, match="setFont was never called"):
        _painter(size=None).draw_string("0", 4, 18)


def test_the_un_antialiased_arm_is_declared_and_unreached():
    """`VALUE_TEXT_ANTIALIAS_OFF` is a stencil `glyph_pixels.txt` already measured, and
    nothing asks for it: both callers resolve the hint to on, so the arm is a declaration.
    """
    with pytest.raises(NotTranscribed, match="2 distinct colours for drawString"):
        _painter(text_aa=False).draw_string("0", 4, 18)


def test_the_pen_walks_every_character_including_the_ones_that_ink_nothing():
    """A character skipped rather than advanced past is a wrong answer wearing a right one.

    The space inks nothing and advances 3 px at SansSerif PLAIN 12, so `"0 0"` and `"00"`
    put their second glyph in different columns — asserted as a difference rather than as a
    position, which is the part that cannot be got right by accident.
    """
    adv_first, widths = fonts.advances(12, "PLAIN")
    assert widths[ord(" ") - adv_first] == 3

    gapped, tight = _painter(), _painter()
    gapped.draw_string("0 0", 4, 18)
    tight.draw_string("00", 4, 18)
    assert not np.array_equal(gapped.buffer, tight.buffer)
    assert int(np.count_nonzero(gapped.buffer != 0xFFFFFFFF)) > \
        int(np.count_nonzero(tight.buffer != 0xFFFFFFFF)) - 1


def test_a_glyph_clipped_by_the_raster_edge_is_drawn_and_not_refused():
    """`java.awt.Graphics` clips silently, which `RasterPainter._fill` already does for
    shapes; the glyph compositor has its own clip and this is the test that it is one.
    """
    p = _painter()
    p.draw_string("255", -6, 18)
    assert int(np.count_nonzero(p.buffer != 0xFFFFFFFF)) > 0
    off = _painter()
    off.draw_string("255", -200, 18)
    assert int(np.count_nonzero(off.buffer != 0xFFFFFFFF)) == 0
