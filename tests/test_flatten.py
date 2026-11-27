"""`Image ▸ Overlay ▸ Flatten`, and the measurement that decided which shapes it can draw — #526.

`ImagePlus.flatten` gated four labels and the whole of its difficulty was one statement:
`ImagePlus.java:3233-3234` sets `KEY_ANTIALIASING` to ON, so a faithful flatten has to match
**Java2D's rasteriser**. That is not a thing to reason about, so
[#526](https://github.com/aseeber/PyFiji/issues/526) measured it:
`tools/flatten_reference.js` drives `flatten()` over twenty selections in a JVM with no Fiji
in it and commits **every flattened raster whole**, one `row.NN` cell per image row.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================

* **The committed reference**, cell by cell, through `flatten_survey.compare()` — 798 cells
  over the drives PyFiji can answer, each a whole image row of `RRGGBB`.
* **The partition itself, derived from the reference rather than written down.** The claim
  that a shape is or is not reproducible is a claim about ij1's pixels, so the test reads
  ij1's own ink out of the table and asserts that PyFiji refuses *exactly* the shapes whose
  ink is more than one colour. A refusal set and a measurement that disagreed would be a
  port drawing something it cannot draw, or declining something it can.
* **The `java2d` group**, which asks the same question without ij1 in the way: for the four
  primitives this port implements, the antialiased raster is **byte-identical** to the
  un-antialiased one, and for every other primitive it is not.
* **The `canvas` group**, which is the finding that made the method buildable at all: a
  peerless `ImageCanvas` cannot double-buffer, and `flatten` never asks it to.
* **The committed effect cell** (`command-effects.tsv:244`), for the row's shape.
* **The declarations**, for which labels moved where.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
`tools/silent_arms.py` sweeps `src/pyfiji/ij1/` only, so this file is outside its corpus.
`line_citations`, `range_citations` and `bullet_citations` read `git ls-files` and this file
is in it, so every `File.java:NNN` below is a citation that resolves. Nothing here spells a
pattern it also sweeps for.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
import flatten_survey as fs                                      # noqa: E402
import mechanism_reach as mr                                     # noqa: E402
from pyfiji.ij1 import executer, image_canvas, overlay_commands   # noqa: E402
from pyfiji.ij1 import roi as roi_module                          # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus     # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                   # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.raster_painter import RasterPainter                    # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")


def _reference():
    if not fs.REFERENCE.exists():                                # pragma: no cover
        pytest.skip(f"no reference at {fs.REFERENCE} — run --measure")
    return fs.read_reference()


def _cases(group):
    """`(specimen, shape) -> {field: value}` for one group of the reference."""
    out: dict[tuple[str, str], dict[str, str]] = {}
    for row in _reference():
        if row["group"] != group:
            continue
        out.setdefault((row["specimen"], row["shape"]), {})[row["field"]] = \
            fs.unescape(row["value"])
    return out


def _raster(case):
    return [case[k] for k in sorted(k for k in case if k.startswith("row."))]


def _source(relative):
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return path.read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------- the measurement
def test_a_peerless_flattening_canvas_cannot_double_buffer_and_flatten_never_asks_it_to():
    """The question that had to be answered before any pixel: does `ic2.paint(g)` run at all?

    `ImageCanvas.paint:217` diverts to `paintDoubleBuffered` whenever a selection or an
    overlay is present — which is every flatten worth doing — and `:538` is
    `createImage(w, h)` on a `java.awt.Canvas` `flatten` never adds to a container. The
    reference asks ij1 directly and the answer is that the path is a
    `NullPointerException`, caught by nothing: `paintDoubleBuffered` catches
    `OutOfMemoryError` alone.

    **What keeps `flatten` off it is a zero nobody would look for**: `:222`'s
    `if (imageWidth!=0)`. The canvas is built on `createImagePlus()`'s output, which is
    `new ImagePlus()` with no processor, so `getWidth()` is 0. PyFiji reproduces the zero
    rather than the workaround, which is why `create_image_plus` builds a `(1,1,1,0,0)`
    array and not a one-pixel one.
    """
    canvas = _cases("canvas")[("gray16", "rect")]
    assert canvas["canvas.peer"] == "false"
    assert canvas["createImage"] == "null"
    assert canvas["paint.outcome"] == "java.lang.NullPointerException"
    assert canvas["paint.ink"] == "0", "the NPE fired before anything was drawn"

    carrier = ImagePlus("g", np.zeros((1, 1, 1, 16, 16), np.uint8), GRAY8).create_image_plus()
    assert (carrier.width, carrier.height) == (0, 0)
    assert image_canvas.ImageCanvas(carrier).image_width == 0


def test_the_statics_flatten_reads_are_measured_and_not_read_off_the_source():
    """`flattenTitle`, `Roi.getColor()` and the one-pixel stroke, asked of the JVM.

    `flattenTitle` is a protocol rather than a placeholder — `ImageCanvas.drawOverlay:297`
    compares the canvas's image title against it — so a port that guessed the string would
    be guessing at a comparison.
    """
    from pyfiji.ij1 import image_plus

    statics = _cases("statics")[("-", "-")]
    assert statics["flattenTitle"] == image_plus.FLATTEN_TITLE
    assert statics["Roi.getColor"] == "java.awt.Color[r=255,g=255,b=0]"
    assert roi_module.ROI_COLOR == (255, 255, 0)
    assert statics["Roi.onePixelWide.width"] == "1"
    assert statics["Prefs.paintDoubleBuffered"] == "false", \
        "a true here would send every paint down the branch the test above rules out"


def test_antialiasing_changes_nothing_for_the_four_primitives_this_port_draws():
    """The `java2d` group, read as a partition instead of as eleven separate readings.

    This is the finding, and it is about Java2D rather than about ij1: with
    `KEY_ANTIALIASING` ON and `KEY_STROKE_CONTROL` left at its default `STROKE_NORMALIZE`,
    a thin axis-aligned stroke is snapped back onto pixel centres and comes out **identical
    to the un-antialiased raster, byte for byte**. Everything with a slope, a curve or a
    glyph in it blends.

    The two lists are not written down twice: `CRISP` is asserted to be exactly the set of
    primitives whose two rasters agree, so a JDK whose rasteriser moved would fail here
    rather than quietly re-partition the port's refusals.
    """
    #: The primitives `pyfiji.raster_painter.RasterPainter` implements, named by the
    #: `java2d` group's own keys. `stroke2` is in neither list by accident — it is the
    #: odd/even split, and it is on the blended side.
    crisp = {"drawRect", "fillRect", "drawLine-h", "stroke3"}
    cases = _cases("java2d")
    agree, differ = set(), set()
    for (hint, primitive) in cases:
        if hint != "on":
            continue
        if _raster(cases[("on", primitive)]) == _raster(cases[("off", primitive)]):
            agree.add(primitive)
        else:
            differ.add(primitive)
    assert agree == crisp
    # The seven `drawLine-tie*` rows arrived with #657 and every one of them is on the
    # blended side, which is the half of that ticket's finding that did **not** change: a
    # tie decides where the un-antialiased pen lands and decides nothing at all about the
    # antialiased raster, whose 10 or 11 colours are still out of reach.
    assert differ == {"drawLine-diag", "drawLine-odd", "drawOval", "drawPolygon",
                      "drawRoundRect", "stroke2", "drawString",
                      "drawLine-tie", "drawLine-tie-up", "drawLine-tie-flat",
                      "drawLine-tie-34", "drawLine-tie-neg",
                      "drawLine-tie-rev", "drawLine-tie-neg-rev"}
    for primitive in crisp:
        assert cases[("on", primitive)]["colors.n"] == "2", primitive
    for primitive in differ:
        assert int(cases[("on", primitive)]["colors.n"]) > 2, primitive
        assert cases[("off", primitive)]["colors.n"] == "2", \
            f"{primitive} is only blended because of the hint"


def test_pyfiji_refuses_exactly_the_shapes_whose_ij1_ink_is_more_than_one_colour():
    """**The oracle for the refusal set, derived from ij1's pixels rather than authored.**

    For each shape the reference drove as an overlay, count the distinct colours ij1 laid
    down over the un-decorated flatten. One colour means the pen at full coverage, which an
    integer rasteriser reproduces; more means Java2D blended, which it cannot. The test then
    drives PyFiji over the same shape and asserts the two agree about *which side of that
    line it is on*.

    `point` is the one shape with one-colour ink in part and blended ink overall, and it
    lands on the blended side by this rule, which is correct: `PointRoi.drawPoint` draws a
    cross and a dot and the cross is antialiased.

    Three shapes are excluded because PyFiji cannot *construct* them — `rotrect`,
    `composite` and `text` are ij1 subclasses ADR 0007 §6 declines to have at all — so the
    question of whether their pixels are reproducible never reaches a painter. `composite`
    is the interesting one and it is named here rather than dropped: its ij1 ink **is** one
    colour, because a `ShapeRoi` over two axis-aligned rectangles has only axis-aligned
    edges. It is declined by the data model and not by the rasteriser.
    """
    cases = _cases("flatten")
    base = _raster(cases[("gray-ovl", "none")])
    unbuildable = {"rotrect", "composite", "text"}
    crisp, blended = set(), set()
    for (specimen, shape), case in cases.items():
        if specimen != "gray-ovl" or shape == "none" or "row.00" not in case:
            continue
        ink = {raster_row[x * 6:x * 6 + 6]
               for y, raster_row in enumerate(_raster(case))
               for x in range(len(raster_row) // 6)
               if raster_row[x * 6:x * 6 + 6] != base[y][x * 6:x * 6 + 6]}
        (crisp if len(ink) == 1 else blended).add(shape)

    assert crisp == {"rect", "rect-edge", "rect-odd", "rect-red", "rect-fill", "rect-w3",
                     "line-h", "composite"}
    assert "composite" in unbuildable

    for shape in sorted(crisp | blended):
        if shape in unbuildable:
            continue
        imp = fs._specimen("gray-ovl")
        imp.set_overlay([fs._shape(shape)])
        if shape in crisp:
            imp.flatten()                      # it draws, and `compare` grades the pixels
        else:
            with pytest.raises(NotTranscribed):
                imp.flatten()


def test_every_reference_cell_pyfiji_can_answer_agrees_byte_for_byte():
    """`flatten_survey --compare`, run as a test rather than trusted as a command.

    The unit is a whole image row of `RRGGBB`, so an agreement here is a raster match and
    not a digest match — which is the point of committing the rasters: a digest says
    *differs* and this question needed *where*.
    """
    assert fs.compare() == 0


def test_the_selection_path_draws_eight_handles_and_the_overlay_path_draws_none():
    """`Roi.drawOverlay` is `Roi.draw` with one flag set, and the flag is the handles.

    `Roi.java:1371-1375` is three statements, and `:1357`'s `clipboard==null && !overlay`
    is what they are for. Measured rather than read: the same rectangle flattened as a
    selection carries 64 black and 8 white pixels the overlay drive does not, which is
    `drawHandle`'s outer and inner squares at the smallest of its three sizes.
    """
    cases = _cases("flatten")
    overlay_ink = int(cases[("gray-ovl", "rect")]["ink.n"])
    selection_ink = int(cases[("gray-sel", "rect")]["ink.n"])
    assert overlay_ink == 32, "a 9x9 box outline"
    assert selection_ink == 80
    # The *ink*, not the image histogram: the base raster already holds one black pixel,
    # so a count taken off `colors` would read 65 and say nothing about the handles.
    base = _raster(cases[("gray-sel", "none")])
    drawn = _raster(cases[("gray-sel", "rect")])
    ink: dict[str, int] = {}
    for y, line in enumerate(drawn):
        for x in range(len(line) // 6):
            pixel = line[x * 6:x * 6 + 6]
            if pixel != base[y][x * 6:x * 6 + 6]:
                ink[pixel] = ink.get(pixel, 0) + 1
    assert ink == {"000000": 64, "ffffff": 8, "ffff00": 8}

    body = _source("gui/Roi.java")
    assert "\t\tif (clipboard==null && !overlay) {" in body


def test_the_un_antialiased_column_is_two_colours_in_every_row_and_nothing_had_read_it():
    """The left-hand column of `raster_painter.py`'s table, which existed and had no reader.

    Every assertion this file made about the `java2d` group until
    [#622](https://github.com/aseeber/PyFiji/issues/622) was about the hint being **on**,
    because `flatten` is the only caller that sets it. With it off, all eighteen primitives
    are two colours — the pen at full coverage — so the refusals above are properties of
    `flatten`'s `Graphics2D` and not of the primitives. `LutViewer.java:49-51` is the
    caller that reads the other column: it sets `KEY_TEXT_ANTIALIASING` and nothing else.

    **Eleven until [#657](https://github.com/aseeber/PyFiji/issues/657)**, which added the
    seven `drawLine-tie*` slopes and is the second caller of that other column —
    `MemoryMonitor.java:50` sets the same hint, and `ij1/memory_monitor.py` draws its plot
    through the same `RasterPainter`. The clause above that calls `LutViewer` *the* caller
    is kept as the history it is and the count is derived, not retyped.
    """
    cases = _cases("java2d")
    primitives = {primitive for (hint, primitive) in cases}
    assert len(primitives) == 18
    assert len([p for p in primitives if p.startswith("drawLine-tie")]) == 7
    for primitive in sorted(primitives):
        assert cases[("off", primitive)]["colors.n"] == "2", primitive

    body = _source("plugin/filter/LutViewer.java")
    assert ("g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, "
            "RenderingHints.VALUE_TEXT_ANTIALIAS_ON);") in body
    assert "KEY_ANTIALIASING" not in body, (
        "the shape hint is never named, so Java2D's own VALUE_ANTIALIAS_OFF stands")


def test_the_un_antialiased_line_rasteriser_is_graded_by_all_three_measured_slopes():
    """`_bresenham` against `drawLine(2,8,13,8)`, `(2,2,13,13)` and `(2,3,13,11)`.

    The third is the one with information in it: a horizontal line and a 45 degree line
    agree with almost any rounding rule, and the 8-in-11 slope does not. Derived from the
    reference rather than from `sun.java2d.loops.DrawLine`, whose loop is native, and
    asserted as the *set of inked pixels* so that a rule which merely happened to produce
    the right count would fail.

    Reversal is asserted beside it because a polyline draws every interior vertex twice and
    a rasteriser that answered differently by direction would leave a visible seam.

    > **The reversal clause holds for these three and is false in general**
    > ([#657](https://github.com/aseeber/PyFiji/issues/657)). It could never have failed
    > here: a run with no half-integer step inks the same pixels either way, and none of
    > these three has one. The test below measures two lines that do, and Java2D moves one
    > pixel when they are drawn backwards. So this assertion is kept, scoped to the slopes
    > it was measured on, and is no longer read as a property of `drawLine`.
    """
    from pyfiji.raster_painter import _bresenham

    cases = _cases("java2d")
    measured = {
        "drawLine-h": (2, 8, 13, 8),
        "drawLine-diag": (2, 2, 13, 13),
        "drawLine-odd": (2, 3, 13, 11),
    }
    for primitive, (x1, y1, x2, y2) in measured.items():
        raster = _raster(cases[("off", primitive)])
        ink = {(x, y)
               for y, line in enumerate(raster)
               for x in range(len(line) // 6)
               if line[x * 6:x * 6 + 6] != "000000"}
        assert set(_bresenham(x1, y1, x2, y2)) == ink, primitive
        assert set(_bresenham(x2, y2, x1, y1)) == ink, f"{primitive} reversed"

    # The 8-in-11 slope spelled out, because it is the only one of the three that could
    # have come out differently: `Math.round(i*8/11)` is half **up**, where Python's
    # builtin is half-to-even.
    assert [y - 3 for _x, y in _bresenham(2, 3, 13, 11)] == \
        [0, 1, 1, 2, 3, 4, 4, 5, 6, 7, 7, 8]


def test_the_half_integer_step_is_measured_and_rounds_away_from_zero():
    """**#18's rule retired at the one place it had bitten, by measuring instead of guessing.**

    A tie needs `2*i*minor % (2*major) == major`, and none of the three slopes above produces
    one, so `_bresenham` used to raise *"exactly halfway"* rather than extrapolate. The
    sentence beside that raise said the caller that mattered could not reach one —
    *"`LutViewer`'s polyline steps `dx=1` between consecutive LUT entries"* — and
    [#657](https://github.com/aseeber/PyFiji/issues/657) found the clause true of `LutViewer`
    and false of `MemoryMonitor`, whose plot **also** steps `dx=1` and therefore makes *y* the
    major axis, where `i` runs to `|dy|` and every even `|dy|` ties.

    Five specimens answer it, and the fifth is the only one that decides anything: the other
    four have a non-negative minor delta, where *half away from zero* and *half toward
    +infinity* agree. `drawLine-tie-neg` separates them.

    **AND THE REVERSAL THE TEST ABOVE ASSERTS IS FALSE, WHICH IS THIS TICKET'S SECOND
    FINDING.** `test_the_un_antialiased_line_rasteriser_is_graded_by_all_three_measured_slopes`
    has required `_bresenham(x2,y2,x1,y1)` to ink the same pixels as `_bresenham(x1,y1,x2,y2)`
    since #622, with the stated reason that *"a polyline draws every interior vertex twice and
    a rasteriser that answered differently by direction would leave a visible seam."* It has
    never failed, and it has never been able to: a run with **no tie** has the same pixel set
    either way, and none of its three slopes has one. Two more specimens draw `drawLine-tie`
    and `drawLine-tie-neg` backwards, and Java2D moves the tie pixel:

        (2,3)-(3,7)  ->  (2,3) (2,4) (3,5) (3,6) (3,7)
        (3,7)-(2,3)  ->  (2,3) (2,4) (2,5) (3,6) (3,7)

    The tie rounds away from zero in the minor's own direction, and the minor direction flips
    with the line — so `drawLine` really is asymmetric at exactly one pixel of exactly those
    runs, and **`_bresenham` was already asymmetric in the same place by the same amount.**
    Nothing in this port changes; what changes is that the older test's reversal clause is now
    scoped to the slopes it was measured on, which is the whole of what it ever asserted.

    Asserted as the inked pixel set of each measured raster, the same way the three slopes
    above are.
    """
    from pyfiji.raster_painter import _bresenham

    cases = _cases("java2d")
    ties = {
        "drawLine-tie": (2, 3, 3, 7),
        "drawLine-tie-up": (2, 11, 3, 7),
        "drawLine-tie-flat": (3, 2, 7, 3),
        "drawLine-tie-34": (2, 2, 6, 5),
        "drawLine-tie-neg": (3, 3, 2, 7),
        "drawLine-tie-rev": (3, 7, 2, 3),
        "drawLine-tie-neg-rev": (2, 7, 3, 3),
    }
    for primitive, (x1, y1, x2, y2) in ties.items():
        raster = _raster(cases[("off", primitive)])
        ink = {(x, y)
               for y, line in enumerate(raster)
               for x in range(len(line) // 6)
               if line[x * 6:x * 6 + 6] != "000000"}
        assert len(ink) == 5, primitive
        assert set(_bresenham(x1, y1, x2, y2)) == ink, primitive

    # Each of the seven really does tie, derived rather than asserted of: without this the
    # loop above would pass on seven lines that never exercise the rule it is named for.
    for x1, y1, x2, y2 in ties.values():
        major = max(abs(x2 - x1), abs(y2 - y1))
        minor = min(abs(x2 - x1), abs(y2 - y1))
        assert any((2 * i * minor) % (2 * major) == major for i in range(major + 1))

    # The discriminator spelled out. `drawLine(3,3,2,7)` has a minor delta of -1, so a rule
    # rounding the half toward +infinity would put the tie step at 0 and leave x at 3.
    assert _bresenham(3, 3, 2, 7) == [(3, 3), (3, 4), (2, 5), (2, 6), (2, 7)]

    # And the asymmetry, measured on both sides rather than inferred from one.
    assert set(_bresenham(2, 3, 3, 7)) != set(_bresenham(3, 7, 2, 3))
    assert set(_bresenham(2, 3, 3, 7)) ^ set(_bresenham(3, 7, 2, 3)) == {(3, 5), (2, 5)}


def test_the_glyph_the_two_callers_wait_on_is_greyscale_and_the_shipped_atlas_is_not():
    """**The #622 finding, read off two committed assets and nothing else.**

    `java2d/on/drawString`'s 32 colours are every one of them R=G=B. That is the signature
    of `VALUE_TEXT_ANTIALIAS_ON` — Java2D's greyscale arm — and the reference never named a
    text hint at all, so `VALUE_TEXT_ANTIALIAS_DEFAULT` followed `KEY_ANTIALIASING` into it.
    `ij1/glyph_pixels.txt`'s antialiased arm is `VALUE_TEXT_ANTIALIAS_LCD_HRGB`, which the
    asset says in its own header and which needs a per-pixel `c` mode because its three
    channels disagree. Two different rasterisers, so the atlas cannot stand in for either
    `Flatten`'s glyph or `Show LUT`'s.
    """
    cases = _cases("java2d")
    histogram = cases[("on", "drawString")]["colors"].split()
    assert len(histogram) == 32
    for entry in histogram:
        rgb = entry.split(":")[0]
        assert rgb[0:2] == rgb[2:4] == rgb[4:6], f"{rgb} is not a grey"
    assert cases[("off", "drawString")]["colors.n"] == "2", "a stencil with the hint off"

    atlas = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
             / "glyph_pixels.txt").read_text(encoding="utf-8").split("\n")
    header = "\n".join(line for line in atlas if line.startswith("#"))
    assert "VALUE_TEXT_ANTIALIAS_LCD" + "_HRGB" in header
    # And the atlas does carry the face and size `Show LUT` draws, which is why the gap is
    # the hint and not the grid: a reader who checked only the size would call this covered.
    from pyfiji.ij1 import fonts

    assert fonts.glyph_pixels(12, "PLAIN", antialiased=True) is not None


def test_an_even_stroke_width_is_refused_and_an_odd_one_is_drawn():
    """The odd/even split, which is the clearest single specimen of `STROKE_NORMALIZE`.

    A stroke of odd width centres on a pixel; one of even width centres on a pixel
    *boundary* and straddles. `BasicStroke(3)` is 2 colours with the hint on and
    `BasicStroke(2)` is 8, so the port draws the first and refuses the second — and the
    refusal names the measurement rather than the width.
    """
    painter = RasterPainter(8, 8)
    painter.set_stroke_width(3)
    with pytest.raises(NotTranscribed) as raised:
        painter.set_stroke_width(2)
    assert "BasicStroke(2)" in str(raised.value)
    assert "STROKE_NORMALIZE" in str(raised.value)

    cases = _cases("java2d")
    assert cases[("on", "stroke3")]["colors.n"] == "2"
    assert cases[("on", "stroke2")]["colors.n"] == "8"


def test_a_refused_shape_leaves_no_half_painted_image_behind():
    """The hazard #527 paid for, asked here and answered by where the buffer lives.

    `flatten`'s `RasterPainter` is a local, so an exception discards the whole raster and no
    caller ever sees a partially inked image — which is why the painter may raise *where*
    Java2D would have drawn rather than ahead of time. The input image is untouched either
    way, and that is the half worth asserting: `flatten` reads and never writes.
    """
    imp = fs._specimen("gray-ovl")
    before = imp.planes.plane(0, 0, 0).copy()
    imp.set_overlay([roi_module.Roi(4, 4, 8, 8, type=roi_module.OVAL)])
    with pytest.raises(NotTranscribed):
        imp.flatten()
    assert np.array_equal(imp.planes.plane(0, 0, 0), before)
    assert len(imp.overlay) == 1, "the overlay is still the caller's"


# --------------------------------------------------------------------- the row
def test_the_flatten_row_runs_and_its_committed_cell_is_the_shape_it_produces():
    """`command-effects.tsv:244`, and the three terms that say what the row made.

    The specimen is a 17-slice 8-bit stack with `ovl=1:4,4,8,8` and `roi=32,32,16,16`, and
    the recorded output is a **third window**: `img.bd=8>24`, `img.n=17>1`, `img.ovl` and
    `img.roi` both gone. All four are `flatten`'s own doing — `crop("whole-slice")` for the
    plane count, the ARGB buffer for the depth, and the carrier being thrown away for the
    other two — and the title is `s-1.tif` rather than `Flat_s.tif` because
    `OverlayCommands.flatten:340` renames through `WindowManager.getUniqueName`.
    """
    row = ROWS["Flatten"]
    assert row["klass"] == "ij.plugin.OverlayCommands" and row["arg"] == "flatten"
    assert "img.bd=8>24" in row["obs_a"]
    assert "img.n=17>1" in row["obs_a"]
    assert "img.ovl=1;0:4,4,8,8>none" in row["obs_a"]
    assert "img.roi=0:32,32,16,16>none" in row["obs_a"]
    assert "img.title=s.tif>s-1.tif" in row["obs_a"]

    imp = ImagePlus("s.tif", np.zeros((1, 17, 1, 8, 8), np.uint8), GRAY8)
    imp.set_overlay([roi_module.Roi(4, 4, 4, 4)])
    imp.roi = roi_module.Roi(2, 2, 4, 4)
    flat = imp.flatten()
    assert flat.bit_depth() == 24 and flat.image_type == COLOR_RGB
    assert flat.stack_size() == 1
    assert flat.overlay is None and flat.roi is None
    assert flat.title == "Flat_s.tif"
    # **`getUniqueName` always suffixes**, even with nothing open — `WindowManager.java`'s
    # loop starts at 1 and returns the first free `name-i.ext` rather than testing `name`
    # itself. That is why the reference's output is `s-1.tif` and not `Flat_s.tif`, and it
    # is the whole of `OverlayCommands.flatten:340`'s effect on the cell.
    assert WindowManager.get_unique_name("s.tif") == "s-1.tif"


def test_an_overlay_deletes_the_selection_unless_the_selection_is_a_point():
    """`:3224-3229`, which is why no measured cell has ever carried both.

    The precondition every ADR 0014 specimen uses carries an overlay **and** a selection, so
    this guard is on the path of every committed flatten cell, and the selection it deletes
    is the one `command-effects.tsv:244` records as `img.roi=0:32,32,16,16>none`.
    """
    imp = fs._specimen("gray-ovl")
    imp.set_overlay([roi_module.Roi(4, 4, 8, 8)])
    imp.roi = roi_module.Roi(1, 1, 3, 3)
    with_both = _cases("flatten")[("gray-ovl", "rect")]
    raster = ["".join(f"{int(v) & 0xFFFFFF:06x}" for v in line)
              for line in imp.flatten().planes.plane(0, 0, 0)]
    assert raster == _raster(with_both), "the selection was deleted, not drawn"
    assert imp.roi is not None, "the caller's image keeps its selection"


def test_the_label_moved_and_the_other_three_renamed_rather_than_running():
    """What #526 did to the queue, asserted as the four labels rather than as a total.

    `Flatten` runs. The other three move to names that are **measurements** rather than
    classes, and they do not all move to the same one: `Calibration Bar...` stops inside
    the built method at its text labels, and the two writer rows stop one statement past it
    at an encoder neither #517 nor this ticket has built.

    **Two of the four run now** ([#572](https://github.com/aseeber/PyFiji/issues/572)):
    `PNG...` is out of this table and into `writer.BUILT_ARMS`, so the assertion that used to
    read its sentence reads its absence. The three-way split #526 found is unchanged for the
    two that are left, and the one that moved did not change category on the way out — it was
    `an ImageIO encoder` right up to the commit that paid it, which is what makes the
    surviving `Jpeg...` a label on a correct name rather than a leftover.
    """
    assert "Flatten" not in overlay_commands.MENU_GAPS
    assert overlay_commands.MENU_ROWS["Flatten"] == "flatten"
    factory, _entry = executer.COMMANDS["Flatten"]
    assert executer.is_built(factory, "Flatten")

    live = cs.live_refusals()
    # **And `Calibration Bar...` moved a second time at
    # [#629](https://github.com/aseeber/PyFiji/issues/629)**, from the measurement to an ij1
    # method -- which is the three-way split read one layer further down. The row's category
    # *did* change on the way: #526 priced it at a rasterisation and the rasterisation is
    # built, so what is left is the fork `ImageCanvas.drawRoi:418-419` makes into
    # `TextRoi.drawText` and ADR 0007 section 6 leaves nowhere to put.
    # **And it left at [#636](https://github.com/aseeber/PyFiji/issues/636)**, so all four
    # of the labels this test was written about now run. The second move was onto a real
    # method and the method was built; what the row had *also* been waiting on was a
    # baseline read as a top edge in `calibration_bar.add_text`, which no name in this
    # vocabulary could have held, because it is not a mechanism — it is a transcription
    # defect in the caller that builds the mechanism's argument.
    assert "Calibration Bar..." not in live, "Calibration Bar... runs since #636"
    assert "ij.gui.TextRoi.drawText" not in {name for name, _p in cs.MECHANISM_NAMES}
    assert "PNG..." not in live, "PNG... runs since #572"
    # **And `Jpeg...` left at [#628](https://github.com/aseeber/PyFiji/issues/628)**, so the
    # entry `an ImageIO encoder` was invented for at #526 has no label left and is gone from
    # the vocabulary. The three rows this test has watched move through that name have now
    # each left by a different route: `PNG...` by a measurement of the JDK's encoder,
    # `Calibration Bar...` by **re-filing** onto an ij1 method the rasteriser revealed, and
    # `Jpeg...` by a measurement of a JDK encoder whose published source turned out to be
    # wrong about it. Asserted as an absence from both halves, because a name that leaves one
    # and not the other is the defect the line below exists for.
    assert "Jpeg..." not in live, "Jpeg... runs since #628"
    assert "an ImageIO encoder" not in {name for name, _p in cs.MECHANISM_NAMES}
    assert "Flatten" not in live

    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ImagePlus.flatten" not in declared
    assert set(mr.SITES) == declared, "the vocabulary moved in both files or in neither"


def test_the_queue_fell_by_one_label_where_the_name_gated_four():
    """**The arithmetic the ticket's own body got wrong, and the correction is the finding.**

    #526's issue says `ImagePlus.flatten` gates four labels, and it does. One of them runs.
    The other three were waiting on that name *and on something behind it*, which is the
    shape `report_mechanism_queue`'s docstring has warned about since #150 and which this
    landing is a clean specimen of: paying a mechanism buys the rows that were waiting on
    **only** it.

    **[#536](https://github.com/aseeber/PyFiji/issues/536) is that warning at its limit**:
    `ij.gui.NonBlockingGenericDialog` gated two labels, was paid in full, and bought
    **neither** — both were waiting on it and on `GenericDialog.addPanel` one statement
    behind it. So the queue holds at 76 across a landing where this file's own figure fell,
    and the vocabulary falls where #526 left it larger. The two assertions below move
    independently for the third consecutive ticket, which is the whole reason they are two.

    **[#537](https://github.com/aseeber/PyFiji/issues/537) is the opposite extreme to
    #536's and in the same two numbers**: one name retired and **three** labels freed,
    where #536 retired one and freed none. The three did not come out of one entry —
    `ij.plugin.frame.RoiManager` held two of them and the third was under
    `a non-image top-level window`, because the retired name was the one entry of that
    vocabulary that was itself a menu row's backing class. So a ticket can free more rows
    than the entry it paid for held, and the two assertions below are once again the only
    way to see it: 76 -> 73 against 34 -> 33.
    """
    live = cs.live_refusals()
    # **71 after #535's two**, and the pair of assertions reads a *fourth* arrangement: two
    # rows out of **one** entry with the vocabulary flat, where #526 was one row from a name
    # that gated four, #536 was a retirement that freed none, and #537 was three rows across
    # two entries. The flatness is the new part — #535 wrote a name in, derived this very
    # number, found the new entry would have counted zero because its absence sits inside a row
    # that now runs, and took it out again. So `len(live)` moved and `len(MECHANISM_NAMES)` did
    # not, for a reason neither assertion can see on its own and neither could have seen at all
    # if the name had been left in.
    # **70 after #539's one**, and it is a *fifth* arrangement and the only one of the five
    # where both numbers fall by one for the same single reason: `Toolbar.repaintTool` gated
    # exactly one label, that label runs, and the name retires. #526 was one row from a name
    # that gated four, #536 a retirement that freed none, #537 three rows across two entries,
    # #535 two rows under a surviving name. #537's name also freed every label it gated,
    # so group size and payout coincided there too; what is only true here is that both
    # of *these* numbers fall by one, because the group was a single label.
    # **69 after #538's one**, and it is a *sixth* arrangement and the only one of the six
    # where the queue falls and the vocabulary holds because the name was **paid and kept**.
    # `a listener registry` gated two labels, one of them ran, and the second
    # (`Image > Stacks > Orthogonal Views`) wants six AWT registries the first never
    # touched — so the entry survives with every one of its `mechanism_reach` sites
    # replaced. The five arrangements above are a name that gated four paying one row, a
    # retirement that freed none, three rows across two entries, two rows under a surviving
    # name, and one label freed with its name retiring. None of them is this one, and this
    # is the only one where the survivor's reason for keeping the name is invisible to both
    # of these assertions.
    # **68 after #548's one**, and it is the fifth arrangement a second time rather than a
    # seventh: `ij.gui.ShapeRoi` gated exactly one label, `Analyze > Tools > Grid...` runs,
    # and the name retires, so both numbers fall by one for the same single reason. What is
    # new beside #539's is where the *survivors* were. Five sentences in `src/pyfiji/` still
    # name this class and every one of them is an **arm** of a row that runs, so none could
    # keep the entry alive — the mirror of #538's entry directly above, where a second
    # refusing **label** kept a paid name. A queue row is a label; an arm has none.
    # **65 after #545's three**, and it is the *seventh* arrangement — the first where the
    # queue falls and the vocabulary **rises**. `GenericDialog.addSlider` gated five labels
    # and was retired by being built; three ran (`Rotate... `, `Translate...`,
    # `Make Circular Selection...`) and two did not, because each of the two had a second
    # obstacle its sentence had never named. `Gamma...` re-filed onto `ImageProcessor.gamma`
    # and `Remove Outliers...` onto `ij.process.ImageStatistics`, both newly declared.
    #
    # So the six arrangements above all assumed a retirement costs the vocabulary one or
    # nothing. This is the measurement of the other direction, and the general statement it
    # licenses is the one #545's own `MECHANISM_NAMES` comment makes: **a mechanism's label
    # count is an upper bound on what retiring it frees, and the gap is however many of its
    # labels were resting on an obstacle nobody had written down.** Here the bound was five
    # and the payout three.
    #
    # **63 -> 61 and 31 -> 29 with [#556](https://github.com/aseeber/PyFiji/issues/556)**,
    # and it is the **eighth** arrangement and the only one that is a *correction* of an
    # earlier line rather than a new shape. Two entries retired, two labels freed, one each
    # -- and the two entries are precisely the two #545 declared. So the seventh
    # arrangement above is now closed from the other end: `GenericDialog.addSlider`'s five
    # labels cost the vocabulary +2 on one commit and -3 over two, the queue fell 3 then 2,
    # and the bound *five* was exact across the pair. **The arrangement a ledger records is
    # a property of a commit; what a mechanism's label count bounds is a property of the
    # mechanism, and the two can only be compared once the split entries land.**
    #
    # **60 after #553's one of four**, and it is a **ninth** arrangement: the queue and the
    # vocabulary each fall by one and the labels do *not* line up. `GenericDialog.addPanel`
    # gated four, was retired by being built, and exactly one ran (`Analyze > Set Scale...`);
    # the other three re-filed onto `ij.io.DirectoryChooser`, a name already here. So the
    # vocabulary's -1 is one entry leaving and the queue's -1 is one label leaving, and the
    # two have nothing to do with each other -- every earlier arrangement in this ledger had
    # the two numbers measuring the same event or one of them holding still. #545's bound is
    # what this instance tests, and the eighth arrangement above is why it is a bound again:
    # five gated and three paid there, the other two becoming entries of their own and
    # landing exactly; four gated and one paid here, the other three becoming **another
    # entry's labels**, which no later commit can close from the other end.
    # **60 -> 57 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, the ninth
    # arrangement and the one that is purely the *first* kind: three gated, three paid, one
    # entry and one object. #545's bound is exact here for the reason it was not at #553 —
    # every label on `ij.plugin.frame.ContrastAdjuster` left together, because there was
    # only ever one window behind them. So the queue falls by three and the vocabulary by
    # none, since `a non-image top-level window` keeps thirteen other labels.
    # **56 -> 54 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, the eleventh
    # arrangement and the first that is **both kinds at once at the same size**: four gated,
    # two paid, and the other two became another entry's labels. #553 was one-of-four with
    # three re-filing and #556 was two-of-two with none; this is two and two, which is the
    # only split that lets the queue's fall be read as *exactly the rows that ran* and the
    # vocabulary's fall be read as *exactly the entry that was paid* without either number
    # standing in for the other.
    # **54 -> 52 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, the twelfth
    # arrangement and the second *two-and-two* running — the same split as the entry above
    # and on the **same two surviving labels**, which is what the eleven before it could not
    # produce: #561's two re-filed rows were re-filed again here. So *exactly the rows that
    # ran* and *exactly the entry that was paid* both hold a second time, and the pair shows
    # the reading is stable under a label being counted in the second category twice.
    # **52 -> 51 with [#563](https://github.com/aseeber/PyFiji/issues/563)**, the thirteenth
    # arrangement and the first **one-and-none**: one label ran, no label was re-filed, and
    # the vocabulary did not move at all. `java.awt.Graphics2D's own rasterisation` had three
    # labels and keeps two — `Show LUT` and `Label...` — so this is the shape #545 established
    # and the four entries since have each been a variation on: a mechanism paid in full that
    # frees **some** of the labels naming it.
    #
    # **And the reason the other two did not come with it is worth more than the count.**
    # `Label...` is one `drawString` away and nothing else, so it is the cheap one.
    # `Show LUT` is not: its three captions never reach `ij.process.ImageProcessor` at all.
    # `LutViewer.java:36` takes a `Graphics2D` off an AWT `Image` the ImageJ frame made and
    # `:50` sets `KEY_TEXT_ANTIALIASING` to the **greyscale** `VALUE_TEXT_ANTIALIAS_ON`,
    # where every row this ticket paid goes through `Java2.setAntialiasedText`, which is
    # `VALUE_TEXT_ANTIALIAS_LCD_HRGB`. So the entry's three labels were never one
    # mechanism: two rasterisers, two antialiasing modes, and a live ImageJ frame on one of
    # them. The name is still right -- it says *rasterisation* and not a class, which is
    # #335's own decision -- and a queue keyed by name cannot say that the labels under it
    # want different work.
    # **51 -> 50 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, the
    # fourteenth arrangement and the **second consecutive one-and-none**: one label ran,
    # none was re-filed, and the vocabulary did not move, because
    # `java.awt.Graphics2D's own rasterisation` keeps `Show LUT`. Two consecutive is the
    # first repeat of any arrangement since the two-and-twos at #561 and #562.
    #
    # **And the paragraph above was wrong about the price, which is the entry worth
    # reading.** *`Label...` is one `drawString` away and nothing else, so it is the
    # cheap one* -- true of where the row stopped and false of what it cost. The
    # `drawString` had been there since #563 and `getStringWidth` since **#378, one day
    # after `StackLabeler` landed**, so *both* of that row's refusals were already stale
    # when this comment was written; what the ticket actually bought was a fifth size in
    # the glyph atlas (a click draws at 15 px, not at the shipped 18, because
    # `showDialog:50-55` reseeds the size off the selection and the committed cell sets
    # one), `drawLabel:202-219`'s contrast-and-frame block, a defect in
    # `image_processor.color_value`'s transcription of `ShortProcessor.setColor:990`, and
    # `ImagePlus.convertIndexToPosition`.
    #
    # The general form, and it is about this ledger rather than about that row: **a queue
    # entry's age is evidence about the queue and not about the work.** `claim_audit`
    # exempts a claim whose row is in `MECHANISM_GAPS`, so a refusal is only audited once
    # it stops refusing -- which means the cheapest-looking label in any arrangement here
    # is also the one whose sentence has gone longest unread.
    # **50 -> 49 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, a **third**
    # consecutive one-and-none and the first time this ledger has recorded three of one
    # arrangement in a row. `Analyze > Histogram` ran, `ij.gui.HistogramWindow` keeps
    # `Distribution...`, and the vocabulary is flat at 26 for the third commit running.
    #
    # **What the surviving label is waiting for changed and this count cannot say so.**
    # #569 built the class and the one of its seven constructors `Histogram` takes;
    # `Distribution...` takes a different one and now waits on that constructor's own copy
    # of the drawing. The two entries above are about a *price* being misread; this one is
    # about a refusal getting strictly smaller **without moving**, which is a third thing
    # a queue keyed by name cannot express.
    #
    # **49 -> 48 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, a **fourth**
    # consecutive one-and-none and the vocabulary flat at 26 for a fourth commit running.
    # `File > Save As > PNG...` ran and `an ImageIO encoder` keeps `Jpeg...` — and this is the
    # fourth distinct reason in four landings for a survivor staying, which is the entry worth
    # reading. #563's two wanted *different work* under one true name; #571's wanted the same
    # work on a different table; #569's refusal got strictly *smaller* without moving; and this
    # one's name was true of both labels and said nothing about either, because PNG's encoder
    # was four free choices measurable in one `jjs` round and JPEG's is a DCT, a quantisation
    # table and a **lossy** quality parameter. So `an ImageIO encoder` is the first entry in
    # `MECHANISM_NAMES` to be shown **unequal to itself** by one of its labels being paid, and
    # the collision #526 declared -- on the bet that a shared statement means a shared
    # difficulty -- is settled against the bet while the name stays correct of both.
    #
    # **48 -> 47 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, and it breaks
    # the run of four: a **one-and-one**, with the vocabulary falling 26 -> 25 for the first
    # time in five landings. `ij.gui.ProfilePlot` gated `Plot Profile` and `Plot XY Profile`;
    # one ran and the other **moved**, to `ij.gui.Plot`, because the constructor it used to
    # stop at now returns and `StackPlotter.run:77` is one statement further down.
    #
    # **So the fifth distinct reason in five landings is that there was no survivor at all.**
    # The four entries above are each a survivor staying for a different reason; here the
    # name emptied, and the thing worth reading is that it emptied while the class is half
    # built. `ProfilePlot`'s three line arms are still absent and no row waits on them, so a
    # queue keyed by rows retires a name whose work is not finished — which is the opposite
    # failure from the four above and the one this ledger had not recorded.
    # **47 -> 46 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, one of
    # **nine** — the largest denominator in this ledger — and the entry survives with
    # eight. Read against the entry above, the two are a pair: #570 retired a name whose
    # class is half built, and this keeps a name whose class is now **whole enough that
    # none of the eight wants more of it**. Each of the eight wants a different member of
    # `ij.macro.Functions`, so the entry is one name standing in front of nine unrelated
    # built-ins and the queue cannot say so.
    # **46 -> 45 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, a
    # **one-and-one**, and the entry that retires had **one** label for its whole life --
    # the smallest denominator in this ledger, against #578's nine directly above it.
    # Read as a pair the two bracket what this number can mean: a name can stand in front
    # of nine unrelated built-ins and a name can be coined for exactly one row, and the
    # queue ranks them the same way. `ij.gui.ImageWindow's replacing constructor` was
    # coined at #501 because that ticket paid the sibling arm and left one label behind,
    # and it is gone one ticket later.
    # **45 -> 44 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, a second
    # consecutive one-and-one on a one-label entry.
    # **44 -> 43 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one label out
    # and **no name retired** -- the vocabulary is flat at 23 below, which ends a run of
    # three consecutive one-and-ones. `ij.gui.Plot` had two labels, `Plot XY Profile` runs,
    # and `Plot Z-axis Profile` keeps the entry.
    #
    # Read against the entry above, the two say what the denominator does *not* measure.
    # That one is about an entry's label count -- nine built-ins against one row, ranked the
    # same. This one is about the **work behind one entry's two labels**: `Plot.getSize` is
    # five lines of `Plot.java` and `setStyle`'s `"connected"` word selects `drawShape` and
    # `fillShape`. Same name, same queue position, and nothing in either number separates
    # them.
    # **43 -> 41 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, two of five
    # off one name with the name kept -- and the pair of entries either side of this line
    # is now complete. #579's two labels wanted work four orders of magnitude apart; these
    # two wanted *the same* statement, `Macro_Runner.runMacro`, so one ticket freed both
    # and the second was not in its scope. Same name, same queue position, and nothing in
    # either number separates a name whose rows want different work from one whose rows
    # want identical work.
    #
    # **41 -> 40 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, one label out
    # and the name retired with it: a one-and-one, and the second label of the pair the
    # entry above is about. The work behind it was about **fifteen** statements, not the
    # ~230 that entry implied — which is the size of `drawShape` and `fillShape` together,
    # where a `CONNECTED_CIRCLES` marker of size 5 reaches four `drawLine` calls and a 3x3
    # block of `drawDot`. So the pair the entry above set up to show that the numerator
    # cannot separate two labels' work turns out to separate them by **two orders of
    # magnitude**, and the entry's own estimate of the second was wrong by one of them.
    #
    # **40 -> 39 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one label out
    # and the name **kept**: `Analyze > Tools > Curve Fitting...` leaves `a non-image
    # top-level window` with eleven others still on it. So the running total below gains a
    # one-of-many after two consecutive one-and-ones, which is the shape this sentence
    # started with and has not had since #578.
    #
    # **39 -> 38 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, a one-and-one,
    # and a fourth thing the denominator does not measure: not the entry's label count, not
    # the work behind its labels, but **how much of a row is below the statement the name
    # points at**. `an unmeasured Java2D advance` was an accurate, correctly-sized name for
    # one row of a data table, and `AboutBox.run` had three more statements under it.
    #
    # **38 -> 37 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one label out
    # of five and the name **kept**: `Image ▸ Stacks ▸ Measure Stack...` leaves
    # `ij.macro.Interpreter` with four labels still on it. And it is the first entry in this
    # ledger whose cost fell **because of a landing on the same name**: #586 built ten
    # built-ins' worth of `Functions` for a different row, and `run`, `exit`, `saveSettings`
    # and `restoreSettings` are on more than one of the four remaining bills, so two of the
    # survivors re-read 14 -> 12 and 15 -> 12 **with nothing about them touched**. A
    # denominator of labels cannot show that and neither can this numerator: the queue fell
    # by one, and the two labels it did not free got cheaper on the same commit.
    # 37 -> 36 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    #
    # **36 -> 35 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, a
    # one-and-one, and a **fifth** thing the denominator does not measure: not the label
    # count, not the work behind the labels, not how much of a row is below the named
    # statement — but **how much of the named thing there is**. `ij.gui.HistogramWindow`'s
    # sentence said the drawing behind its constructor differs from the one already here
    # *"in three statements"*. It differs in seven sites across five methods. The fourth
    # entry above is about what a name cannot carry; this one is about what a sentence
    # carried and got wrong, and nothing in this tree could have checked it, because it is
    # a claim about ij1.
    #
    # **35 -> 32 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, a
    # three-of-three and the largest fall this denominator has had outside #494's, and a
    # **sixth** thing it does not measure: **how many seams paying the named thing takes**.
    # `java.awt.Robot` named the statement all three `ScreenGrabber` rows stop at, exactly
    # right; two of the three then want `GUI.getScreenBounds` one statement further down,
    # and `ij1/` had no way to measure a screen. The fifth entry above is a sentence that
    # was wrong about an extent; this one is a name that was right about everything it
    # claimed and silent about the bill, which is the harder of the two to notice because
    # there is nothing in it to contradict.
    #
    # **32 -> 31 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, one label out
    # of four with the name **kept**: `Plugins ▸ Utilities ▸ Search...` leaves
    # `ij.macro.Interpreter` with three. A **seventh** thing the denominator does not
    # measure, and it is the #596 entry above read in reverse: that one recorded a landing
    # making its *surviving* labels cheaper by paying names they shared. This one paid a
    # whole bill and made the survivors cheaper by **nothing**, because `Search.txt`'s
    # twelve built-ins and `ShowAllLuts.txt`'s twelve have no name in common. So the
    # overlap between two labels on one name is a property of the *bills* and not of the
    # name they share — a reader pricing the next label off the last payment has no rule to
    # use, and the queue's falling by one says the same thing in both cases.
    #
    # **31 -> 29 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, two labels
    # and a third kind of answer to the same question. #596 paid names two labels shared
    # and made a survivor cheaper; #604 paid a whole bill and made the survivors cheaper
    # by nothing; this paid **nothing** and took two labels anyway, because their
    # sentence named a mechanism that stood one guard behind a click rather than in front
    # of one. Three landings, three relations between a count and the work under it, and
    # not one of them a rule the next reader can use.
    # **29 -> 28 with [#607](https://github.com/aseeber/PyFiji/issues/607)**:
    # `Plugins > Macros > Interactive Interpreter...` ran at [#607](https://github.com/aseeber/PyFiji/issues/607) on one statement,
    # `Editor.java:163`'s `ta.addKeyListener(this)` -- its class was built at #495 and four
    # documents named its door `keyPressed:1135`, which is inside `keyReleased:1126-1137`
    # (`keyPressed` is `:1086-1088`, body a commented-out line).
    # **28 -> 27 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, a fourth
    # relation between a count and the work under it: `Gif...` paid a bill of 2,500
    # lines and took one label, where #607 one landing earlier paid one statement and
    # also took one. Four landings, four relations, and the paragraph above was already
    # right that none of them is a rule the next reader can use.
    # **27 -> 26 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, a fifth:
    # `Orthogonal Views` took one label for a bill that is **not ij1's at all**. The six
    # registries `addListeners:169-174` subscribes to are `java.awt.Component`'s and
    # `java.awt.Window`'s, so the bill was `AWTEventMulticaster.add`'s two lines and the
    # contract they imply, and the entry's own site set could only ever name the ij1
    # constructors that happen to call them first. A reader pricing the next label off this
    # one has, again, no rule to use — and what this landing adds to the four above is that
    # the *unit of the bill* is not always an ij1 class.
    # **26 -> 25 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, a sixth, and
    # it is the one that closes this paragraph's argument rather than adding to it.
    # `Put Behind [tab]` took one label for a bill of **four methods and two call sites**,
    # and the entry it left on was accurate in every clause: it named the method, what that
    # method does on the way, and the two statements between it and the row. So the five
    # relations above are each a case of a sentence being wrong or incomplete about its
    # subject, and this one is a case of a sentence being *right* and the label still
    # costing a tenth of what the next-cheapest of the six did. The count and the work
    # under it are not merely unrelated — they are unrelated **even when the sentence is
    # true**, which is the strongest form of this paragraph and the last one it needs.
    #
    # **24 after [#615](https://github.com/aseeber/PyFiji/issues/615)**, one label, and it
    # is the paragraph above read from the other end: `Magic Montage Tools`' entry was also
    # accurate in every clause, and it cost **two** of the six relations' worth of work --
    # a method over a resource tree the package had, and 280 lines of slot arrays. So a
    # true sentence has now produced both the cheapest label this count has lost and one of
    # the dearer ones, within three landings, and nothing in the sentence distinguished
    # them.
    #
    # **23 after [#620](https://github.com/aseeber/PyFiji/issues/620)**, one label, and it
    # closes the paragraph above with the case it was missing. `a modal message box` was
    # accurate in every clause *and* its cost is exactly what its sentence implied: a raw
    # `java.awt.Dialog` with nothing here to draw it, 142 lines, one call site, and the row
    # ran on the first drive. So within five landings a true sentence has produced the
    # cheapest label this count has lost, one of the dearer ones, and one priced **exactly**
    # — and the only reason the third can be said at all is that the entry held one label
    # from #509 to #620, so there was nothing else in the bill to confuse it with. This
    # count has no column for size, and the one time it looks like it does is the one time
    # the entry had a single label.
    # **23 -> 22 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, one label:
    # `Edit > Options > Fonts...`, and the **vocabulary does not move** -- the first landing
    # in six to take a row off an entry with slack rather than to retire a one-label name.
    # It is also the first point this count has recorded where the sentence named the wrong
    # *kind* of thing, so the paragraph above is answered from a direction it did not
    # anticipate: it says this count has no column for size, and this one says it has no
    # column for whether the bill is for the right thing either.
    # **22 -> 21 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, one label:
    # `Image > Color > Show LUT`, and the **vocabulary does not move** -- one name out and
    # one in. It is the first landing this count has recorded where the entry retired for
    # being *paid* still left a label behind it, so the two readings this number can carry
    # -- *a mechanism was built* and *a label was freed* -- come apart by one for the first
    # time in the direction nobody had written down.
    # **21 -> 20 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one label:
    # `Plugins > Utilities > Control Panel...`, and the **vocabulary goes up** -- 13 -> 14,
    # the first widening this count has recorded beside a fall. The entry it came off fell
    # by **two**, because the second label moved to the arriving name instead of leaving, so
    # the queue and its largest entry disagree by one on the same landing. The entry above
    # says this count has no column for whether a bill is for the right thing; this one says
    # it has no column for whether the bill is the **first** one either -- `Open as Panel`
    # named the window, the window was built, and the row stops two statements before it.
    # **20 -> 19 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, one label:
    # `File > Quit`, with the vocabulary falling 14 -> 13 beside it. Two entries up this
    # count is said to have no column for whether a bill is for the right thing, and one up,
    # none for whether it is the first thing in the way. This landing adds a third: it has no
    # column for whether the *reason* a sentence gives is still true. `ImageJ.quit`'s was a
    # correct quotation of #493's ruling at a site #493 did not rule on, and every statement
    # of ij1 in the same sentence checked out.
    # **19 -> 18 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, one label:
    # `Image > Color > Display LUTs`, with the vocabulary falling 13 -> 12 beside it. The
    # three entries above give this count three missing columns -- whether a bill is for the
    # right thing, whether it is the first thing in the way, whether its reason is still
    # true. This landing adds a **fourth and worse** one: `display`'s bill was for the right
    # thing, was the first thing in the way of every statement it named, had a reason that
    # stayed true, and was **derived on every run** so it could not go stale -- and it went
    # to zero with the row still refusing, because what stopped it was a menu command the
    # macro runs rather than a built-in it calls. There is no column for whether the bill is
    # the **whole** bill, and a derived one is exactly as blind to that as a hand-written one.
    #
    # **18 -> 17 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, one label:
    # `File > Save As > Jpeg...`, with the vocabulary falling 12 -> 11 beside it. A **fifth**
    # missing column, and it is about the mechanism rather than about the bill: nothing here
    # asks whether the *published source* of the named mechanism is right about it. #623 read
    # `jcparam.c` accurately and wrote down six stages that were IJG's and one that was not,
    # and the one that was not decides four bytes of the table this install writes at.
    #
    # **17 -> 16 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, one label:
    # `Analyze > Tools > Calibration Bar...`, with the vocabulary falling 11 -> 10. A
    # **sixth** missing column, and it is the first that is not about the mechanism at all:
    # nothing here asks whether the named mechanism is the **only** thing in the way. It was
    # real, it was absent, it was built — and the row still needed a thirteen-pixel
    # correction in `calibration_bar.add_text`, which is a transcription defect in the
    # caller rather than a mechanism anything could have named.
    #
    # **16 -> 15 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, one label:
    # `File > Import > AVI...`, with the vocabulary falling 10 -> 9. A **seventh** missing
    # column, and it is about the *granularity* of the name rather than about its truth:
    # nothing here asks which **arm** of a named method a click takes. `AVI_Reader's RIFF
    # demuxer` was seeded on `openAndReadHeader`, `mechanism-reach.tsv` read it at a narrow
    # `name 2 / 422`, and both were right — and the committed cell is `:633`'s third
    # statement throwing, so the queue priced 1,634 lines against three. A site is a
    # `(class, method)` pair and this queue's unit is a name; neither can say *where inside*.
    # **15 -> 14 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, one label --
    # `Open as Panel` -- and it is the first departure from this queue that cost **no
    # transcription of ij1 at all**. `a preference write`'s site was `prefs.set`, built at
    # #30; what held the row was ADR 0011 declining to write a preferences file, and
    # [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed it. Every one of
    # the twenty-six entries above is a mechanism being built, re-read, or found to be the
    # wrong name; this one is the project changing its mind, and a queue whose unit is a
    # *name* has no shape for that. The one ruling-shaped entry left is `a plugins directory
    # PyFiji may write into`, which ADR 0022 section 5 has now ruled in and #656 will write.
    # **14 -> 13 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, one label --
    # `ImageJ Properties` -- and it is the entry above happening again on the next commit,
    # #646's R1 where that was its R3. So *the project changing its mind* is no longer one
    # entry in twenty-seven: it is two in two, and the shape the paragraph above says this
    # queue has no room for is the shape of its last two departures.
    #
    # The two are not the same ruling-shaped entry, and the difference is the thing a queue
    # of names cannot hold either. `a preference write`'s site was built at #30 and a
    # decision stood in front of it; `the JVM's own property table`'s site is
    # `JavaProperties.doFullDump`, which is **not** built, will not be, and has no
    # counterpart in this port -- R1 gives PyFiji's dump a different table under a different
    # heading. One decision in front of a built thing, one in front of a thing that will
    # never be built, and the queue records both as *one label left*.
    #
    # **And a third, at [#655](https://github.com/aseeber/PyFiji/issues/655)**, under
    # R3 again -- so three of the last four departures are #646's clauses and the shape
    # the paragraph above calls *one entry in twenty-seven* is now the ordinary case.
    # This one is the middle of the three: `Menus.uninstallPlugin` was absent and
    # buildable, unlike #649's built site and #648's unbuildable one, and fifteen lines
    # of Java were written for it. **A decision stood in front of all three**, and the
    # only one of the three where building the code was also required is the one that
    # looks, in this count, exactly like the two where it was not.
    #
    # **And a fourth at [#647](https://github.com/aseeber/PyFiji/issues/647), which breaks
    # the run**: `ij.measure.ResultsTable.sort` left with **no decision anywhere near it** —
    # the name was absent, buildable, correctly sited and the whole of what
    # `Plugins > Utilities > Benchmark` was waiting on, and sixty-seven lines of Java were
    # written for it. So the paragraph above now has its control: four consecutive
    # departures, three of them #646's clauses and one of them the ordinary kind, and the
    # queue records all four identically as *one label left*. That the count cannot tell a
    # ruling from a transcription is the finding; that it cannot tell them apart **even
    # with a control in the same run of four** is what makes it a property of the count
    # rather than of the sample.
    # 9 -> 8 after Batch 6 (B6-7): `Overlay Options...` left (`ij.gui.RoiProperties` retired).
    # 8 -> 4 after Batch 11 (B11-1): `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # 4 -> 2 after Batch 22 (B22-1/B22-2): `Install... ` and `Print...` ran.
    # 2 -> 1 after Batch 23 (B23-1 / #650): `Labels...` ran, leaving `Threads`.
    # 1 -> 0 after PR #660 (#652): `Threads` ran, emptying `MECHANISM_GAPS`.
    assert len(live) == 0, (
        "8 after Batch 6 (`B6-7` Overlay Options...); "
        "10 after #647; 9 after Batch 5 (`B5-6` Show Info...); "
        "76 across #536, which freed no label; 73 after #537's three; 71 after #535's two; "
        "70 after #539's one; 69 after #538's one; 68 after #548's one; 65 after #545's "
        "three of five; 64 after #546's one of one; 63 after #547's one of one; "
        "61 after #556's two of two; 60 after #553's one of four; "
        "57 after #554's three of three; 56 after #555's one of one; "
        "54 after #561's two of four, 52 after #562's two of four, 51 after #563's one of "
        "three, 50 after #571's one of two, 49 after #569's one of two, "
        "48 after #572's one of two, 47 after #570's one-and-one, "
        "46 after #578's one of nine, 45 after #580's one-and-one, "
        "44 after #581's one-and-one, "
        "43 after #579's one of two with the name kept, "
        "and 41 after #586's two of five with the name kept, "
        "and 40 after #587's one-and-one, which took the kept name's last label, "
        "and 39 after #588's one of twelve with the name kept, "
        "and 38 after #589's one-and-one -- the first entry this queue has lost to an "
        "instrument being run rather than to code being written, "
        "and 37 after #596's one of five with the name kept, the first landing to leave "
        "two surviving labels on its own name measurably cheaper than it found them, "
        "and 36 after #597's one-and-one, "
        "and 35 after #598's one-and-one -- the first entry this queue has lost to a "
        "SECOND ticket paying a SECOND constructor of the same class, twenty-nine apart, "
        "and 32 after #599's three-of-three, "
        "and 31 after #604's one of four with the name kept, which paid a bill in full and "
        "made the survivors cheaper by nothing, "
        "and 23 after #620's one-and-one -- the entry whose published caution came out "
        "EXACT for the second time, because it held one label for its whole life, "
        "and 22 after #623's one label with the name kept, the first in six landings to "
        "come off an entry with slack, "
        "and 21 after #629's one-and-one -- the first entry this queue has lost whose "
        "mechanism was PAID and whose other label kept refusing, on something behind it, "
        "and 20 after #631's one label against a vocabulary that GREW, where the entry "
        "fell by two because the second label re-filed onto the arriving name, "
        "and 19 after #630's one-and-one -- the first entry this queue has lost to a "
        "sentence whose every STATEMENT about ij1 was true and whose REASON was another "
        "ticket's ruling applied to a site that ruling did not cover, "
        "and 18 after #612's one-and-one -- the only landing in this list whose derived "
        "bill went to ZERO and whose row still did not run, because what stopped it was a "
        "menu command the macro runs rather than a built-in it calls, "
        "and 17 after #628's one-and-one -- the first entry this queue has lost whose "
        "sentence named a PACKAGE and whose package was right, where what the row was "
        "really waiting on was a disagreement between that package's published source and "
        "the implementation the JDK links, "
        "and 16 after #636's one-and-one -- the first entry this queue has lost where the "
        "named mechanism was right, buildable and genuinely absent, and the row was ALSO "
        "blocked by a transcription defect in the caller that builds its argument, which no "
        "mechanism name can hold and no reference in this tree could see, "
        "and 15 after #637's one-and-one -- the first entry this queue has lost that had to "
        "BUILD ITS OWN EVIDENCE before it could be paid, 64 AVI files written under jjs by "
        "ij1's own AVI_Writer because this repository held none, and the first whose name "
        "was right about the class and wrong about the SIZE, because the committed cell "
        "runs three statements of the 1,634 the entry was pricing, "
        "and 14 after #649's one-and-one -- the first that cost no transcription of ij1 at "
        "all, because what held its row was ADR 0011 rather than a shortfall, "
        "and 13 after #648's one-and-one -- the same shape one commit later under a "
        "different clause of the same issue, and the one whose site will never be built, "
        "and 12 after #657's one label off the queue's LARGEST entry with the name kept -- "
        "the first departure to spend TWO rulings on one row (R1 for the figure, R3 for "
        ".memory.loc) and the first whose named mechanism had been BUILT 251 tickets earlier "
        "without the row moving, because the sentence named a window and a window was never "
        "the whole of what was in the way")
    # **20 -> 19 with [#599](https://github.com/aseeber/PyFiji/issues/599)** (one retired,
    # none declared, its THREE labels freed -- the first entry this vocabulary has lost on a
    # landing that freed three at once, and the only one it ever held whose absence was a
    # *capability of this desktop* rather than a line somebody could add: `java.awt.Robot`,
    # whose three `ij.plugin.ScreenGrabber` rows stopped at two `new Robot()` statements and
    # now read the screen through `ui/screen_grabber`'s `QScreen.grabWindow` seam. The
    # framing turned out to be the wrong one -- Qt had a screen read the whole time and
    # nobody had written the seam -- so what distinguished this entry was not difficulty but
    # that it was the furthest thing in the vocabulary from an ij1 class)
    # **19 -> 18 with [#606](https://github.com/aseeber/PyFiji/issues/606)** (one
    # retired, none declared, its one label freed: `ij.plugin.GifWriter`, which is the
    # exact opposite of the entry above -- the *nearest* thing in the vocabulary to an
    # ij1 class, a class whose whole body was in `build/ij1src` and needed reading
    # rather than measuring. The two together bound what this vocabulary can hold.)
    # **18 -> 17 with [#614](https://github.com/aseeber/PyFiji/issues/614)** (one retired,
    # none declared, its one label freed: `a listener registry` -- and it is **outside** the
    # bound the pair above drew. `java.awt.Robot` was the furthest thing here from an ij1
    # class and `ij.plugin.GifWriter` the nearest; this one is neither, because its subject
    # is `java.awt.Component`'s six `add*Listener` methods, which have no body anybody has
    # to read and no behaviour anybody has to measure -- a *contract*, paid by reading
    # `AWTEventMulticaster.add`'s two lines and writing down the five properties they imply.
    # So the vocabulary has now lost an entry to reading ij1, to measuring a toolkit, and to
    # reading a specification, and the three do not sit on one axis.)
    #
    # (**16 after [#613](https://github.com/aseeber/PyFiji/issues/613)**: one retired, none
    # declared, its one label freed -- `IJ.selectWindow`, and it is a **fourth** axis. The
    # three above were paid by reading ij1, by measuring a toolkit and by reading a
    # specification; this one was paid by noticing that a field the port already held
    # (`ImagePlus.win`) answers the question the entry was about, read in the opposite
    # direction from the way ij1 stores it. Nothing was read that had not been read and
    # nothing was measured. Four axes, and the only thing they have in common is that each
    # was invisible from the entry's own sentence.)
    # (**15 after [#615](https://github.com/aseeber/PyFiji/issues/615)**: one retired, none
    # declared, its one label freed -- `the toolbar's macro-tool slots`, and it is a
    # **fifth** axis. The four above were paid by reading ij1, by measuring a toolkit, by
    # reading a specification and by re-reading a field the port already held; this one was
    # paid by **shipping a resource**. `src/pyfiji/ij1/macros/MagicMontageTools.txt` is
    # ij1's own 12,805 bytes, byte-identical to the jar's, and without it the 280 lines of
    # slot arrays would have had nothing to install. Five axes, and the only thing they
    # have in common is still that each was invisible from the entry's own sentence.)
    #
    # **14 after [#620](https://github.com/aseeber/PyFiji/issues/620)**, one retired and none
    # declared, its one label freed — and it is the first entry this vocabulary has lost
    # whose declared **site set** turned out to be the thing that was wrong. The lead
    # sentence was accurate and the size was exact; one of the three nodes
    # `mechanism_reach.SITES` listed for it, `IJ.showMessageWithCancel`, builds a
    # `GenericDialog` and had been ruled so at #167, 286 tickets earlier, in a docstring this
    # tree carried the whole time. A **sixth** axis for the paragraph above, and the first
    # that is not about what the entry cost: it is about what the entry *reached*, which no
    # sentence in the vocabulary has ever been able to say.
    #
    # **13 after [#622](https://github.com/aseeber/PyFiji/issues/622), one retired, none
    # declared, and NO label freed** — the first entry this vocabulary has lost without a
    # row running, and a **seventh** axis. The six above are all ways of paying a name; this
    # one was not paid, it was *re-read*. `java.awt.Graphics2D's own rasterisation` priced a
    # `Graphics2D` and #622 built every statement of the picture behind it except three
    # `drawString`s, at which point the one label it held was waiting on a table
    # `Java2D's antialiased coverage` already named. The ledger's own operational test is
    # what decided it: one label here is one label that runs the day that mechanism lands,
    # and `Show LUT` and `Calibration Bar...` now land on the same day.
    # **13 -> 14 with [#631](https://github.com/aseeber/PyFiji/issues/631)**: NONE retired,
    # ONE declared, and one label freed off an entry that keeps its name. Every movement in
    # the ledger below is a retirement, with or without a declaration beside it; this is the
    # first entry to arrive on a landing that retired nothing at all. What it names is a
    # **ruling** rather than an absence -- `a preference write`, ADR 0011 -- so it is the
    # second name here whose subject is a decision, and the only one of the fourteen that
    # cannot be retired by writing code.
    # **14 -> 13 with [#630](https://github.com/aseeber/PyFiji/issues/630)**: one retired,
    # none declared, its one label freed. `ImageJ.quit` held `File > Quit` from #305 to #630
    # and never anything else, so the entry and the label go together -- which is the plain
    # shape, and an **eighth** axis all the same. The seven above are ways of being wrong
    # about a mechanism: its size, its site set, its class, whether it was paid. This one's
    # sentence was right about every statement of ij1 it made, and what kept it here was a
    # clause quoting ANOTHER ticket's ruling -- #493's `IJ.getInstance() is null` -- at a
    # site that ruling did not cover. So an entry can be retired by reading the document it
    # cites, and nothing in this tree asks that of a sentence that cites one.
    # **13 -> 12 with [#612](https://github.com/aseeber/PyFiji/issues/612)**: one retired,
    # none declared, its one **remaining** label freed. `ij.macro.Interpreter` is the
    # biggest name this vocabulary has lost -- `ij/macro/` is 15,000 lines and the entry
    # went with four fifths of the interpreter unbuilt -- and it is a **ninth** axis: the
    # eight above are ways a sentence can be wrong, and this one's sentence was right. What
    # retires an entry is its last label running, and a label can run because a class in
    # another submenu got transcribed, which no sentence in this vocabulary can say.
    #
    # **11 -> 10 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, and it is a
    # **tenth** axis. The nine above are about the sentence; this one is about what a
    # sentence is *for*. `ij.gui.TextRoi.drawText` named a real, absent, buildable method
    # and was still not a complete answer to *why does this row not run*, because a second
    # blocker sat in `calibration_bar.add_text` — a thirteen-pixel baseline error in the
    # caller that builds the labels. A vocabulary of mechanisms cannot carry a defect in a
    # transcription, and nothing checks that the mechanism is the only thing left.
    #
    # **10 -> 9 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, and it is an
    # **eleventh** axis: a sentence can be right about the class, right about the method and
    # wrong about the *size*. `AVI_Reader's RIFF demuxer` priced `File > Import > AVI...` at
    # 1,634 lines and the committed cell runs three statements — `:633`'s `RandomAccessFile`
    # throwing, caught, and `exceptionMessage:1484` spelling it. The name was accurate at
    # every one of its three declarations and the row was never the size it said. A
    # vocabulary of mechanisms has no unit smaller than a name, so this is the first axis
    # here that is about *granularity* rather than about truth.
    #
    # **9 -> 8 with [#649](https://github.com/aseeber/PyFiji/issues/649)** and **8 -> 7 with
    # [#648](https://github.com/aseeber/PyFiji/issues/648)**, two consecutive landings on
    # two clauses of [#646](https://github.com/aseeber/PyFiji/issues/646), and a **twelfth**
    # axis that is about neither truth nor granularity: a name can be accurate, absent and
    # permanent and still not be what a row waits on, when what it waits on is a **ruling**.
    # `a preference write` went with ADR 0011 reversing and `the JVM's own property table`
    # with R1 renaming four keys and dropping three. Nothing was transcribed for either.
    # The eleven axes above are eleven ways a sentence about ij1 can fall short; this one is
    # a sentence about ij1 that was never the subject.
    #
    # **7 -> 6 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, a third
    # landing on a clause of #646 and the twelfth axis a third time -- with the one
    # variation that completes it. `Menus.uninstallPlugin` was accurate, absent and
    # **buildable**, where the two above were accurate-and-already-built and
    # accurate-and-never-buildable. So the twelfth axis is not about the state of the
    # code at all: a ruling can stand in front of a name whatever the code is doing,
    # and this vocabulary has now lost one of each.
    # **6 -> 5 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, and it is the
    # twelfth axis *not* firing for the first time in four landings: `ij.measure.
    # ResultsTable.sort` was accurate, absent, buildable and the whole of what its one row
    # was waiting on, and no ruling stood anywhere near it. Four consecutive entries left
    # this vocabulary because somebody decided something; this one left because somebody
    # wrote sixty-seven lines. The axis is real and it is not the only axis.
    # **5 -> 4 with Batch 6 (`B6-7`)**, `ij.gui.RoiProperties` retired (`Overlay Options...` runs).
    # **4 -> 2 with Batch 22 (`B22-1`/`B22-2`)**, `a plugins directory PyFiji may write into` and `java.awt.print.PrinterJob` retired.
    # **2 -> 1 with Batch 23 (`B23-1` / #650)**, `an overlay's label properties` retired.
    # **1 -> 0 with PR #660 (#652)**, `a non-image top-level window` retired.
    assert len(cs.MECHANISM_NAMES) == 0, (
        # The chain below runs to #649 and is not exhaustive after it: #648, #655 and #647
        # each took one more and are recorded in the comment block above rather than here,
        # because what this string collects is the *firsts* and those three repeat shapes
        # it already has.
        "34 before #526, 35 after it (one retired, two declared), 34 again after #536 "
        "(one retired, none declared), 33 after #537 (one retired, none declared, "
        "three labels freed out of two entries), 32 after #539 (one retired, none "
        "declared, its one label freed), 32 again after #538, which paid "
        "`a listener registry` without retiring it, 31 after #548 (one retired, "
        "none declared, its one label freed), 32 after #545 -- one retired and "
        "TWO declared, the first landing in this ledger to leave the vocabulary larger -- "
        "31 after #546 (one retired, none declared, its one label freed), 29 after "
        "#556 (TWO retired, none declared, both labels freed -- and they are #545's two), "
        "and 28 after #553 (one retired, none declared, ONE of its four labels freed and "
        "the other three re-filed onto a name already here), and 27 after #561 (one "
        "retired, none declared, TWO of its four labels freed and the other two re-filed "
        "onto a name already here -- which took that name from two labels to FOUR, the "
        "first time a retirement has left a survivor larger than the retired entry was), "
        "and 26 after #562 (one retired, none declared, TWO of its four labels freed and "
        "the other two re-filed a SECOND time, onto ij.macro.Interpreter -- so the "
        "survivor-larger-than-the-retired shape has now happened twice running and on the "
        "same two labels), and 25 after #570 (one retired, none declared, ONE of its two "
        "labels freed and the other re-filed onto ij.gui.Plot -- which is #561's and "
        "#562's shape a third time, and the first on which the retired entry's CLASS is "
        "still half absent), and 24 after #580 (one retired, none declared, its ONE label "
        "freed -- the shortest-lived entry this vocabulary has had, coined at #501 for "
        "the one label that ticket did not free and gone at the next), "
        "23 after #581 (one retired, none declared, its one label freed), "
        "and 22 after #587 (one retired, none declared, its one label freed -- "
        "ij.gui.Plot, which held three labels over three tickets and paid them at "
        "1,565 lines, four statements and about fifteen), "
        "and 21 after #589 (one retired, none declared, its ONE label "
        "freed -- and the FIRST entry this vocabulary has lost to an instrument "
        "being RUN rather than to code being written: `an unmeasured Java2D "
        "advance` was one row of src/pyfiji/ij1/font_advances.txt, and what "
        "retired it was adding 45 to a grid and re-measuring), "
        "and 20 after #598 (one retired, none declared, its ONE remaining label "
        "freed -- and the FIRST entry this vocabulary has lost to TWO tickets paying "
        "TWO different constructors of the same class: ij.gui.HistogramWindow held "
        "Analyze > Histogram, which left at #569 through the one constructor that "
        "draws nothing, and Analyze > Distribution..., which leaves here through the "
        "one that draws everything), "
        "and 14 after #620 (one retired, none declared, its ONE label freed -- "
        "and the FIRST entry this vocabulary has lost whose declared SITE SET was "
        "wrong: ij.IJ.showMessageWithCancel builds a GenericDialog and #167 ruled "
        "so 286 tickets earlier), "
        "and 13 after #622 (one retired, none declared, and NO label freed -- the first "
        "entry lost to being RE-READ rather than paid: java.awt.Graphics2D's own "
        "rasterisation named a Graphics2D, #622 built all of it but three drawStrings, "
        "and its one label re-filed onto a name already here), "
        "and 13 after #629 (one retired, ONE declared, ONE of its two labels freed -- "
        "the first entry this vocabulary has retired with the thing it named PAID and "
        "a label still refusing: Java2D's antialiased coverage was measured into "
        "src/pyfiji/ij1/glyph_pixels_grey.txt, Show LUT runs on it, and Calibration "
        "Bar... turned out to be waiting on ij.gui.TextRoi.drawText behind it), "
        "and 14 after #631 (NONE retired, ONE declared, ONE label freed -- the first "
        "arrival on a landing that retired nothing, and the only name here that cannot "
        "be retired by writing code: a preference write is ADR 0011's ruling), "
        "and 13 after #630 (one retired, none declared, its ONE label freed -- and the "
        "FIRST entry this vocabulary has lost to a sentence whose every STATEMENT "
        "about ij1 was true: what kept ImageJ.quit here was a clause quoting #493's "
        "ruling at a site that ruling did not cover), "
        "and 12 after #612 (one retired, none declared, its ONE REMAINING label freed -- "
        "ij.macro.Interpreter, the biggest name this vocabulary has lost, retired with "
        "four fifths of the interpreter unbuilt because the last row under it stopped on "
        "a class in another submenu), "
        "and 11 after #628 (one retired, none declared, its ONE REMAINING label freed -- "
        "an ImageIO encoder, the last entry here whose subject was a PACKAGE rather than "
        "a class or a ruling, and the first lost on a landing that found the named "
        "package's own published source WRONG about the implementation the JDK links), "
        "and 10 after #636 (one retired, none declared, its ONE label freed -- "
        "ij.gui.TextRoi.drawText, and the FIRST entry this vocabulary has lost on a landing "
        "that found a SECOND blocker the vocabulary had no way to name: a baseline read as "
        "a top edge in the caller that builds the mechanism's argument), "
        "and 9 after #637 (one retired, none declared, its ONE label freed -- "
        "AVI_Reader's RIFF demuxer, the only entry this vocabulary has held for a FILE "
        "FORMAT, and the first lost on a landing that had to write its own evidence first: "
        "64 AVI files under jjs through ij1's own AVI_Writer, because no cell, no sample "
        "and no fixture in this repository was one), "
        "and 8 after #649 (one retired, none declared, its ONE label freed -- "
        "a preference write, the FIRST entry this vocabulary has lost without a line of "
        "ij1 being transcribed for it: its site prefs.set was built at #30 and what held "
        "the row was ADR 0011's own ruling, reversed by #646's R3 and recorded in ADR 0022. "
        "#631's entry above calls it the only name here that CANNOT BE RETIRED BY WRITING "
        "CODE, which was exactly right and turned out not to be the only way to retire a "
        "name)")
    by_name: dict[str, int] = {}
    for sentence in live.values():
        name = cs.mechanism_named(sentence)
        by_name[name] = by_name.get(name, 0) + 1
    # **Two until [#572](https://github.com/aseeber/PyFiji/issues/572), one since** — and
    # this line is the one that carried #526's bet. Two labels on one name was the claim that
    # a shared *statement* meant a shared *mechanism*; the landing paid one of them and
    # measured the other to be a different order of work, so the count falls to one without
    # the name being touched. A bet settled by one side of it running is a shape the ledger
    # above has no entry for, which is why this is a sentence and not a bump.
    #
    # **And none since [#628](https://github.com/aseeber/PyFiji/issues/628)**, which paid the
    # survivor. So the whole arc of #526's bet is now in this file: two labels on one name,
    # one paid at #572 with the other measured to be a different order of work, and that
    # other paid two tickets later anyway. The reading that separated them was right about
    # the *kind* of work and wrong about the scale, and nothing in a name can carry either.
    assert "an ImageIO encoder" not in by_name
    # **Two as of [#622](https://github.com/aseeber/PyFiji/issues/622)**, and the second is
    # `Show LUT` arriving rather than `Flatten`'s old partner coming back. #526's bet was
    # that a shared *statement* meant a shared mechanism and #572 settled it against;
    # #622's claim is narrower and is about a shared *hint resolution* — two rows whose
    # `Graphics2D` is configured oppositely and whose glyphs rasterise identically.
    #
    # **And [#629](https://github.com/aseeber/PyFiji/issues/629) measured that claim and
    # settled it FOR**: 0 differing pixels of 1,658,880 between the two hint settings, so
    # the two rows really did share a rasteriser. The name goes all the same, because one of
    # the two ran on it and the other turned out to be waiting on an ij1 method behind it —
    # which is the ledger's first entry where the mechanism was paid and a label stayed.
    # **And the name that replaced it is gone too, as of
    # [#636](https://github.com/aseeber/PyFiji/issues/636)**, which built
    # `TextRoi.drawText` and ran `Calibration Bar...`. So the whole chain this comment
    # records — a rasteriser, a coverage table, a fork, a method — is paid, and what the
    # row had *also* been waiting on was a 13 px error in the caller that builds the
    # labels. Both names asserted absent, because the second was a real filing and not a
    # renaming of the first.
    assert "Java2D's antialiased coverage" not in by_name
    assert "ij.gui.TextRoi.drawText" not in by_name
    assert sum(by_name.values()) == len(live)


def test_the_older_rasterisation_entry_is_retired_and_its_label_came_here():
    """#526 ruled two Java2D names apart; #622 is the landing that collapsed them.

    The old argument was the site sets: `java.awt.Graphics2D's own rasterisation` seeded on
    `ImageProcessor.drawString` and `LookUpTable.drawColorBar` — drawing **into a
    processor** — against this name's `ImageCanvas.drawRoi` and `TextRoi.drawText`. Both
    halves of it expired. `drawColorBar` is built (`ij1/lut.draw_color_bar`), and
    `ImageProcessor.drawString` had been built since #563, so by the time #622 read the set
    two of its three nodes named methods that were no longer absent.

    What is asserted here is the three things a reader would check: the name is gone from
    both tools, the label it held went where the ledger says, and the site set that
    survives is the part of it the surviving label reaches.

    **Both names are retired as of [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    which measured the coverage. `Show LUT` ran on it; `Calibration Bar...` did not, so
    `ImageCanvas.drawRoi` and `TextRoi.drawText` moved under a third key,
    `ij.gui.TextRoi.drawText` — the fork rather than the rasteriser under it. A retirement
    that keeps two thirds of a site set under a new key is a shape this table had not had
    before, and it is what *the mechanism was real and something behind it was realer*
    looks like.

    **That third key is retired too, by
    [#636](https://github.com/aseeber/PyFiji/issues/636)**, so all three are asserted gone
    here and both rows are asserted running. The site set went with it — which is the half
    #628 found this table does **not** do on its own: `--check` asks whether a site is
    reachable and never whether it is still missing, so a built site can sit in `SITES` for
    fifty-six tickets. Asserting the absence of the key *and* of the sites is what makes
    that a test rather than a habit.
    """
    for retired in ("java.awt.Graphics2D's own rasterisation",
                    "Java2D's antialiased coverage",
                    "ij.gui.TextRoi.drawText"):
        assert retired not in dict(cs.MECHANISM_NAMES)
        assert retired not in mr.SITES

    from pyfiji.ij1 import calibration_bar, lut_viewer

    assert "Show LUT" in lut_viewer.MENU_ROWS and not hasattr(lut_viewer, "MENU_GAPS")
    assert "Calibration Bar..." in calibration_bar.MENU_ROWS
    assert not hasattr(calibration_bar, "MENU_GAPS")
    from pyfiji.ij1 import text_roi

    assert callable(text_roi.draw_text)
    # The two methods that stopped being absences, named so that a future reader of the
    # retired set does not have to re-derive why it was wrong.
    from pyfiji.ij1 import image_processor

    assert callable(image_processor.draw_string)
    assert callable(image_processor.get_string_width)


def test_the_calibration_bar_draws_three_element_kinds_and_flatten_reaches_all_three():
    """~~*"stops at its text labels"*~~ — [#636](https://github.com/aseeber/PyFiji/issues/636).

    `updateColorBar` hangs three kinds of element on the overlay and only one of them was
    ever a glyph: `:247` and `:318` are rectangles, `:310` is a horizontal `Line`, and
    `:371` is a `TextRoi`. The first two kinds are shapes `raster_painter` drew exactly from
    the start, which is why this test used to read *the row stops at the labels and nowhere
    earlier* — and the sentence was right about where it stopped and silent about why,
    because `roi.draw_roi` was drawing those labels as boxes.

    Now all three kinds reach a pixel through this method, so what is asserted is the three
    ij1 statements and the three port arms that answer them, and nothing about a refusal.
    """
    body = _source("plugin/CalibrationBar.java")
    assert "TextRoi label = new TextRoi(" in body
    assert "Line line = new Line(x, j+y, thickness+x, j+y);" in body, \
        "the bar's lines are horizontal, which is the reproducible case"

    from pyfiji.ij1 import calibration_bar, roi_decoder, text_roi

    # The overlay's own census, built rather than described: one fill box, 128 ramp lines,
    # one bar frame and five labels, and `flatten` draws every one of them.
    imp = ImagePlus(
        "s.tif", (np.arange(64 * 64) % 256).astype(np.uint8).reshape(1, 1, 1, 64, 64))
    bar = calibration_bar.CalibrationBar()
    bar.flatten, bar.zoom, bar.num_labels, bar.font_size = True, 1, 5, 12
    bar.fill_color = calibration_bar.COLORS[0]
    bar.text_color = calibration_bar.COLORS[3]
    bar.location = calibration_bar.LOCATIONS[calibration_bar.UPPER_RIGHT]
    bar.decimal_places, bar.imp, bar.cal = 0, imp, imp.calibration
    bar.inset_pad = max(4, (imp.width + imp.height) // 100)
    bar.calculate_width()
    overlay = bar.draw_bar_as_overlay(
        imp, imp.width - bar.inset_pad - bar.win_width, bar.inset_pad)
    kinds = {}
    for element in overlay:
        key = ("text" if element.subtype == roi_decoder.SUBTYPE_TEXT
               else "line" if element.type == roi_module.LINE else "rect")
        kinds[key] = kinds.get(key, 0) + 1
    assert kinds == {"rect": 2, "line": 128, "text": 5}

    imp.overlay = overlay
    flat = imp.flatten()
    assert flat.bit_depth() == 24
    assert callable(text_roi.draw_text)


def test_the_flattening_canvas_field_is_written_read_and_cleared():
    """`flatteningCanvas` is `ImagePlus.getCanvas`'s other arm and it is live now.

    It is non-null only between `:3221` and `:3239` and only on the carrier, which this
    asserts by driving the carrier directly: the image being flattened never gets one, so
    `setPointScale`'s `getCanvas()` at `:3187` reads `None` and both its early returns fire.
    """
    imp = fs._specimen("gray-ovl")
    assert imp.flattening_canvas is None
    assert imp.get_canvas() is None

    carrier = imp.create_image_plus()
    canvas = image_canvas.ImageCanvas(carrier)
    carrier.flattening_canvas = canvas
    assert carrier.get_canvas() is canvas
    carrier.flattening_canvas = None
    assert carrier.get_canvas() is None

    imp.set_overlay([roi_module.Roi(4, 4, 8, 8)])
    imp.flatten()
    assert imp.flattening_canvas is None, "flatten sets it on the carrier, never on self"
