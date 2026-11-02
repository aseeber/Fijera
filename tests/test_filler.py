"""PyFiji's five `ij.plugin.filter.Filler` rows against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/filler-reference.tsv` — 328 rows measured by
`tools/filler_reference.js`, which drives `ij.plugin.filter.Filler`, the ten
`ImageProcessor` doors underneath it and the two masks `fillOutside` is built out of, under
the bundled JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/filler-rows.md`
([#426](https://github.com/aseeber/PyFiji/issues/426)).

Three tiers, failing differently on purpose, the arrangement `test_filters.py` and
`test_shadows.py` share:

- **Against the committed reference** — one test per group over every answerable cell, plus
  a test of the reference's own *shape*, because a table that has quietly lost a column
  still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it. Two are run as experiments on the committed table (break the rule, count the
  cells that move) and the rest are assertions over constructed input, because **the table
  cannot tell every rule from its mutant** and saying which is which is the point.
  `Math.round` is the worked example: the reference's `drawLine` rows land on exactly one
  half-step and its floor is even, so Python's `round` and Java's agree on all fifteen of
  them. The first of the two experiments was the transcription's own bug — `ip.fill()` was
  being passed a mask ij1 never gives it, and it agreed with ij1 on every rectangle.
- **The named absences** — the two arms no headless oracle can reach, the five methods that
  end at `ImageProcessor.drawString`, and the one throw ij1 itself makes.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import filler_survey as fs                                           # noqa: E402

from pyfiji.ij1 import analyzer, executer, filler                    # noqa: E402
from pyfiji.ij1 import image_processor, plugin_filter                # noqa: E402
from pyfiji.ij1 import roi as roi_module, toolbar                    # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REF = fs.read_reference()
ENV = fs.read_env()
GROUPS = sorted({r["group"] for r in REF})


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text."""
    out = []
    for row in rows:
        ours = fs.pyfiji_row(row)
        where = (f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                 f"/{row['state']}/{row['roi']}")
        if ours["outcome"] == "REFUSED":
            out.append(f"{where}: PyFiji refused — {ours['note']}")
            continue
        if row["outcome"] == "THREW":
            accepted = fs.EQUIVALENT_THROWS.get(row["note"], ())
            if not (ours["outcome"] == "THREW" and ours["note"] in accepted):
                out.append(f"{where}: ij1 threw {row['note']!r}, PyFiji answered "
                           f"{ours['outcome']} {ours['note']!r}")
            continue
        for column in fs.RESULT_COLUMNS:
            if row[column] != ours[column]:
                out.append(f"{where} {column}: ij1 {row[column]!r} "
                           f"!= PyFiji {ours[column]!r}")
    return out


def _group(name):
    return [r for r in REF if r["group"] == name]


# ----------------------------------------------------------------- the reference itself
def test_the_reference_is_the_table_this_suite_thinks_it_is():
    """A shape test, because every test below reports *"all cells agree"* over whatever rows
    it was given — including none.

    Five things, and the last two are the ones a silent truncation moves: the column list,
    the group list, the row count, the number of rows that carry pixels, and the specimen
    join. `filters_survey`'s own `--compare` re-derives the specimen digests before it diffs
    anything for the same reason, and this is that check from the suite's side.
    """
    assert set(REF[0]) == set(fs.COLUMNS)
    assert GROUPS == ["door", "mask", "row", "setup", "type"]
    assert len(REF) == 328
    assert len([r for r in REF if r["out_md5"] != "-"]) == 202
    for name in fs.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in REF if r["specimen"] == name} - {"-"}
        assert want == {fs.digest(fs.build(name))}, name


def test_the_run_that_measured_it_touched_nothing_of_this_machine():
    """#89's rule, and the form it had to take here.

    **`ijPrefs` is not empty during this run and a size test would have called that a loaded
    file.** Resolving `ij.gui.PointRoi` runs a static initialiser that reads two defaults out
    of the table and writes them straight back (`PointRoi.java:61-64`, `:540`, `:568`), so
    naming the class — which a roi vocabulary containing a point cannot avoid — puts
    `.point.size` and `.point.type` in it before the first row. `Prefs.load` would bring in
    two orders of magnitude more.

    So the witness is the **key set**, and `prefs.foreign` is what is left of it once this
    run's own two are accounted for. That is the claim #89 wanted; the size was standing in
    for it.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.foreign"] == "-"
    assert ENV["prefs.keysAfter"] == ".point.size,.point.type"
    assert ENV["prefs.selfWritten"] == ".point.size,.point.type"
    assert ENV["ij.instance"] == "null"
    assert ENV["rows.threw"] == "1"
    assert ENV["throws.undeclared"] == "-"
    assert ENV["throws.unseen"] == "-"


def test_the_toolbar_colours_the_run_measured_are_ij1s_defaults_and_not_this_desktops():
    """Every `fill`, `clear` and `draw` cell in the table was written with one of two
    colours, and which two is a **preference read** (`Toolbar.java:102-103`).

    So the table is only PyFiji-comparable if the JVM that made it had the same two this
    tree assumes, and the env row is where that is checked rather than assumed. White
    foreground and black background are `Prefs.getColor`'s declared defaults, which is what
    an unloaded preference table gives.

    The two *values* beside them are `Double.NaN` literals and not preferences
    (`Toolbar.java:104-105`), which is why `setGlobalForegroundColor` always takes its
    `setColor` arm here — `image_processor.global_foreground_value`'s note.
    """
    assert ENV["toolbar.foreground"] == "java.awt.Color[r=255,g=255,b=255]"
    assert ENV["toolbar.background"] == "java.awt.Color[r=0,g=0,b=0]"
    assert toolbar.FOREGROUND_COLOR == (255, 255, 255)
    assert toolbar.BACKGROUND_COLOR == (0, 0, 0)
    assert toolbar.FOREGROUND_VALUE != toolbar.FOREGROUND_VALUE      # NaN
    assert toolbar.BACKGROUND_VALUE != toolbar.BACKGROUND_VALUE


# ------------------------------------------------------------- against the reference
@pytest.mark.parametrize("group", ["setup", "row", "type", "door", "mask"])
def test_every_cell_of_the_group_agrees_with_ij1(group):
    """One test per group, so a failure names which question moved."""
    rows = _group(group)
    assert rows, group
    assert _divergences(rows) == []


def test_every_row_of_the_reference_is_answered_and_none_is_refused():
    """The whole table at once, and the count, so that *"all cells agree"* cannot be said
    over a subset.

    `--compare`'s own tally is the same derivation; this is it inside the suite, where the
    `check_sweep` ratchet cannot reach because `filler_survey` has no `--check`.
    """
    assert _divergences(REF) == []
    cells = sum(len(fs.RESULT_COLUMNS) for _ in REF)
    assert cells == 1640


# --------------------------------------------------------- against nothing at all
def test_ip_fill_takes_no_mask_and_the_runner_is_what_puts_the_corners_back(monkeypatch):
    """The rule: **`Filler.clear` and `Filler.fill` fill the selection's bounding box**, and
    `PlugInFilterRunner` restores the outside of the mask after `run` returns.

    `ImageProcessor.fill()` is `process(FILL, 0.0)` (`:1718-1720`) and `process` walks the
    roi *rectangle* with no mask in it; ij1's own javadoc says so. That is exactly what
    `SUPPORTS_MASKING` is for, and `Filler.setup` adds it to the three arms that call
    `fill()` and to none of the three that draw.

    **This was the transcription's own bug and the experiment is how it was found.** The
    first version of `filler.Filler._fill_selection` passed `roi_mask(...)` through, which
    is the reading a careful author takes from *"`ip.setRoi(roi)` sets the mask"* — and it
    disagreed with ij1 on twelve rows, every one a non-rectangular selection. The
    substitution below puts the bug back and counts.

    **The rectangle rows are the control and they must not move**, because a rectangle has
    no mask at all (`Roi.java:2226`): the bug was invisible on exactly the selections a
    careless reference would have measured.
    """
    oval = [r for r in _group("type") if r["arg"] in ("clear", "fill")
            and r["roi"] == "oval"]
    rect = [r for r in _group("type") if r["arg"] in ("clear", "fill")
            and r["roi"] == "rect"]
    assert (len(oval), len(rect)) == (10, 10)
    assert _divergences(oval + rect) == []

    real = image_processor.fill

    def bug(name):
        """`fill` as the first transcription had it — handed the selection's own mask."""
        selection = fs.make_roi(name)

        def with_the_mask(plane, rect_, value, mask=None):
            if mask is None and rect_ is not None:
                mask = image_processor.roi_mask(plane, selection)
                if mask is not None:
                    mask = image_processor.set_roi_mask(plane, rect_, mask)
            return real(plane, rect_, value, mask)
        return with_the_mask

    monkeypatch.setattr(image_processor, "fill", bug("oval"))
    moved_oval = len(_divergences(oval))
    monkeypatch.undo()
    monkeypatch.setattr(image_processor, "fill", bug("rect"))
    moved_rect = len(_divergences(rect))
    monkeypatch.undo()
    # Twelve cells over ten rows: `out_md5` moves on all ten and `probe` on two — the corner
    # and midpoint coordinates are mostly outside the oval's box, so eight of the ten rows
    # show the bug only in the digest. A reference without a digest column would have
    # reported this as agreement.
    assert moved_oval == 12, (
        "passing ip.fill() the selection's mask agrees with ij1 on every oval row, which "
        "would mean SUPPORTS_MASKING decides nothing")
    assert moved_rect == 0, "and a rectangle has no mask, so the bug cannot show there"


def test_math_round_is_not_pythons_round_and_the_committed_table_cannot_tell():
    """The rule: `lineTo` rounds each step with `Math.round`, which is `floor(x+0.5)`.

    Python's `round` breaks a tie to even, so `round(8.5)` is 8 where Java's is 9 — one
    pixel, on exactly the diagonals a `Draw` click produces.

    **And the committed table cannot tell the two apart, which is why this is an assertion
    over a constructed line rather than a substitution over the reference.** The `drawLine`
    rows walk `(2,3)`-`(18,12)`: `n` is 16, `yinc` is 0.5625, and the walk lands on exactly
    one half — `y = 7.5` at step 8 — where the floor is 8 and *even*, so both spellings give
    8 and every cell agrees. A transcription using `round` would pass all fifteen of those
    rows.

    The line below is `(0,0)`-`(2,1)`, whose midpoint is `y = 0.5`: the floor is 0 and
    **odd-tie-breaking is what differs**, so `Math.round` puts the middle pixel on row 1 and
    Python's `round` puts it on row 0. Named as *inert for this table* rather than defended
    as measured, which is `polygon_filler`'s own rule for the seven mechanisms a wand
    outline never exercises.
    """
    rows = [r for r in _group("door") if r["door"] == "drawLine"]
    assert len(rows) == 15
    assert _divergences(rows) == []

    plane = fs._plane("plain8")
    value = image_processor.global_foreground_value(plane)
    out = image_processor.draw_line(plane, 0, 0, 2, 1, value)
    assert out.pixels[1, 1] == value, "Math.round(0.5) is 1"
    assert out.pixels[0, 1] != value, "and Python's round(0.5) is 0, which it is not"
    assert round(0.5) == 0 and round(8.5) == 8, "the tie-break this test exists for"


def test_draw_rect_at_width_one_is_a_pixel_bigger_than_its_bounds(monkeypatch):
    """The rule: `Roi.drawPixels` calls `drawRect(x, y, width+1, height+1)` at line width 1
    and `drawRect(x, y, width, height)` above it (`Roi.java:1497-1500`).

    Two `+1`s that a reader deletes as redundant, because `image_processor.draw_rect` then
    draws its one-wide outline *inside* the box — last column `x+width-1`. The pair cancels;
    either half alone moves the outline by a pixel on two sides.
    """
    rows = [r for r in _group("row") if r["arg"] == "draw" and r["roi"] == "rect"]
    rows += [r for r in _group("type") if r["arg"] == "draw" and r["roi"] == "rect"]
    assert len(rows) == 6
    assert _divergences(rows) == []

    real = image_processor.draw_rect
    monkeypatch.setattr(image_processor, "draw_rect",
                        lambda plane, x, y, w, h, value, lw=1:
                        real(plane, x, y, w - 1, h - 1, value, lw))
    moved = len(_divergences(rows))
    monkeypatch.undo()
    # Nine cells, not twelve: `out_md5` moves on all six rows and `probe` on three. The
    # probe is the four corners, the four edge midpoints and the centre, and a rectangle at
    # (3,2,10,8) crosses one of those nine only on the specimens whose geometry puts a probe
    # point on the outline — which is the difference between a digest and a coordinate, and
    # is why the table carries both.
    assert moved == 9, (
        "dropping Roi.drawPixels' +1 agrees with ij1, which would mean the outline lands "
        "on the same four sides either way")


def test_the_polyline_walk_starts_at_the_second_vertex_and_draw_polygon_at_the_first():
    """The rule: `PolygonRoi.drawPixels` loops from `i=1` (`:332`) and
    `ImageProcessor.drawPolygon` from `i=0` (`:1348`).

    Same five lines otherwise, and the difference is one degenerate `lineTo` that paints the
    first vertex. `draw_polyline` and `draw_polygon` are two functions here for that reason,
    and this is the assertion that says the two are not interchangeable — over a synthetic
    one-vertex polygon, where `drawPolygon` paints a pixel and the polyline walk paints
    nothing at all.
    """
    plane = fs._plane("plain8")
    value = image_processor.global_foreground_value(plane)
    one = image_processor.draw_polygon(plane, [5], [4], value)
    none = image_processor.draw_polyline(plane, [5], [4], value)
    assert int((one.pixels != plane.pixels).sum()) == 1
    assert int((none.pixels != plane.pixels).sum()) == 0
    assert one.pixels[4, 5] == value


def test_clear_on_a_thin_line_draws_on_the_wrong_processor_and_the_row_moves_nothing():
    """`Filler.clear:85` is `roi.drawPixels()` — the **no-argument** form, deprecated at
    `Roi.java:1478-1485`, which draws on `imp.getProcessor()` and not on the `ip` the runner
    handed the method. `Filler.fill:107` two lines later is `roi.drawPixels(ip)`.

    So `Edit ▸ Clear` with a thin line or a polyline selection leaves the image alone and
    `Edit ▸ Fill` with the same selection does not. Measured, not read: the two `clear` rows
    have `out_md5` equal to `in_md5` and the two `fill` rows do not.
    """
    def cell(arg, roi):
        rows = [r for r in _group("row") if r["arg"] == arg and r["roi"] == roi]
        assert len(rows) == 1
        return rows[0]

    for roi in ("line", "polyline"):
        assert cell("clear", roi)["out_md5"] == cell("clear", roi)["in_md5"], roi
        assert cell("fill", roi)["out_md5"] != cell("fill", roi)["in_md5"], roi
    # And the arm above it, which passes `ip`: a wide straight line goes to `fillPolygon`.
    assert cell("clear", "wideline")["out_md5"] != cell("clear", "wideline")["in_md5"]


def test_label_refuses_on_every_click_because_a_click_is_not_a_macro():
    """`Filler.label:124-127`, and it is the whole of what `Analyze ▸ Label` does.

    `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null`, and PyFiji sets
    `macroRunning` in `executer.run` — which is `IJ.run` — and never on the click path
    (`ij.Ij.set_macro_running`). ij1's `Executer.run` is the same. So all eight `label` rows
    of the reference carry the same sentence and none of them moves a pixel.

    The row is nevertheless in `BUILT_LABELS`: what a PyFiji click does is what an ij1 click
    does, and that is the definition `executer.is_built` asks for.
    """
    rows = [r for r in _group("row") if r["arg"] == "label"]
    assert len(rows) == 8
    for row in rows:
        assert row["out_md5"] == row["in_md5"]
        assert row["note"] == filler.LABEL_REFUSAL_CELL
    assert not IJ.is_macro()
    assert "Label" in filler.BUILT_LABELS
    assert filler.LABEL_REFUSAL.count("\n") == 1, "ij1's own break, inside the string"


def test_setup_answers_two_different_flag_words_for_one_label():
    """`Edit ▸ Clear` is 1119 with an area selection and 1055 with a line one
    (`Filler.java:36-39`), because `SUPPORTS_MASKING` is only wanted where a mask exists.

    No other row in this port does that, and `tests/test_plugin_filter_runner.py` records it
    as the fifth refusal shape its union is blind to. Read off the reference rather than
    recomputed, so the assertion is about ij1 and not about this file's arithmetic.
    """
    def flags(arg, roi, state="n1"):
        rows = [r for r in _group("setup") if r["arg"] == arg and r["roi"] == roi
                and r["state"] == state]
        assert len(rows) == 1, (arg, roi, state)
        return int(rows[0]["value"])

    base = plugin_filter.DOES_ALL + plugin_filter.ROI_REQUIRED
    assert base == 1055 == filler.BASE_CAPABILITIES
    assert flags("clear", "rect") == base + plugin_filter.SUPPORTS_MASKING
    assert flags("clear", "line") == base
    assert flags("clear", "polyline") == base
    assert flags("draw", "rect") == base
    assert flags("outside", "rect") == base
    assert flags("label", "rect") == base
    # and the stack fork, which `label` alone never asks — it returns before setupDialog
    assert flags("clear", "rect", "n17stack") == base + plugin_filter.SUPPORTS_MASKING \
        + plugin_filter.DOES_STACKS
    assert flags("label", "rect", "n17stack") == base


def test_a_point_selection_is_refused_by_two_of_the_five_rows_and_by_none_of_the_others():
    """`Filler.setup:32-35` and `:49-52` — the same two words under two different titles,
    and `draw`, `label` and `outside` do not ask.

    `outside` is the interesting one: a point is not a line, so `clearOutside` gets past
    `isLineSelection()` and is stopped by `fillOutside`'s own `!roi.isArea()` instead, with
    **no message at all**. Three different silences over one selection.
    """
    def row(arg):
        rows = [r for r in _group("row") if r["arg"] == arg and r["roi"] == "point"]
        assert len(rows) == 1
        return rows[0]

    assert row("clear")["value"] == str(plugin_filter.DONE)
    assert row("clear")["note"] == filler.POINT_REFUSAL
    assert row("fill")["value"] == str(plugin_filter.DONE)
    assert row("fill")["note"] == filler.POINT_REFUSAL
    for arg in ("draw", "label", "outside"):
        assert row(arg)["value"] != str(plugin_filter.DONE), arg
    assert row("outside")["note"] == "-"
    assert row("outside")["out_md5"] == row("outside")["in_md5"]


def test_the_shape_roi_detour_keeps_the_pixels_and_loses_a_row_of_array():
    """What `Clear Outside` turns on, and the twelfth box is why the group is twelve.

    `ImageProcessor.fillOutside` fills a `ShapeRoi` XOR rather than the selection's own
    mask, and `ShapeRoi.getMask` is **not** the Java2D rasterisation the commented-out block
    at `ShapeRoi.java:1041-1054` used to be — it is `PolygonFiller` over a flattened polygon,
    which is a class PyFiji has both arms of.

    Eleven of the twelve boxes give an array identical to `OvalRoi.getMask()`. `2x9` gives a
    different array marking the same pixels: the oval's mask has an empty first and last row
    and the polygon traced off it spans only the seven between, so `ShapeRoi` builds at a
    height of 8. The graded cell is each mask on a common canvas, which is why that row
    passes; this asserts the raw shapes really do differ, so the canvas is doing work.
    """
    rows = _group("mask")
    assert len(rows) == 12
    thin = [r for r in rows if (r["w"], r["h"]) == ("2", "9")]
    assert len(thin) == 1
    assert thin[0]["state"] == "0,0,2,9 0,0,2,8", "ShapeRoi's box is a row shorter"
    assert thin[0]["note"] == "14/14", "and it marks the same fourteen pixels"
    for row in rows:
        own, shape = row["note"].split("/")
        assert own == shape, (row["w"], row["h"])


def test_fill_outside_over_the_one_selection_the_two_masks_disagree_about():
    """The `mask` group's finding turned into pixels.

    `ovalthin` is `OvalRoi(3, 2, 2, 9)` — the selection whose two masks have different
    bounds — and the `door`/`fillOutside` rows drive `image_processor.fill_outside` over it
    on all five specimens. If the bounds difference reached the image, these five cells
    would move; they do not, which is what lets `fill_outside` be a set difference over the
    selection's own mask rather than a rasteriser PyFiji does not have.
    """
    rows = [r for r in _group("door") if r["door"] == "fillOutside"]
    assert len(rows) == 25
    thin = [r for r in rows if r["state"] == "ovalthin"]
    assert len(thin) == 5
    assert _divergences(thin) == []
    # and the non-area arm, which returns before it fills anything (`:1757`)
    line = [r for r in rows if r["state"] == "line"]
    assert len(line) == 5
    for row in line:
        assert row["out_md5"] == row["in_md5"]


def test_draw_dot_has_two_arms_and_the_sweep_reaches_both():
    """`ImageProcessor.drawDot:1374` forks on whether the dot's box is wholly inside the
    clip rectangle: the edge arm evaluates the circle equation and the interior arm asks
    `OvalRoi` for a mask.

    **Two rasterisers for one shape, and nothing in ij1 makes them agree.** The sweep is
    four widths at one centre over five specimens, and `tiny8` is 5x3 — so a width-5 dot at
    (7,6) is entirely off it and a width-1 dot on `plain8` is entirely inside. Both arms are
    graded; this asserts the sweep actually reaches both rather than measuring one twice.
    """
    rows = [r for r in _group("door") if r["door"] == "drawDot"]
    assert len(rows) == 20
    assert _divergences(rows) == []
    plane = fs._plane("plain8")
    value = image_processor.global_foreground_value(plane)
    # interior: a width-3 dot at the centre of a 24x16 plane
    inside = image_processor.draw_dot(plane, 12, 8, value, 3)
    # edge: the same dot at the corner, where `xmin < clipXMin`
    edge = image_processor.draw_dot(plane, 0, 0, value, 3)
    assert int((inside.pixels != plane.pixels).sum()) == 9
    assert int((edge.pixels != plane.pixels).sum()) < 9


# ----------------------------------------------------------------- the named absences
def test_the_one_throw_is_ij1s_own_and_it_is_declared():
    """`Filler.draw:118` dereferences the selection `setup:40-41` left null.

    Nothing in the class tests the roi: `ROI_REQUIRED` is the **runner's** guard, so a menu
    click never reaches this and an oracle driving `run` directly always does.
    `EXPECTED_THROWS` in the oracle declares it in both directions — an undeclared throw and
    a declaration that never fires each fail `--measure` — and `EQUIVALENT_THROWS` is where
    ij1's `NullPointerException` and CPython's `AttributeError` are held against each other.
    """
    rows = [r for r in REF if r["outcome"] == "THREW"]
    assert len(rows) == 1
    assert (rows[0]["group"], rows[0]["arg"], rows[0]["roi"]) == ("row", "draw", "none")
    assert rows[0]["note"] == "java.lang.NullPointerException"
    assert int(rows[0]["value"]) == filler.BASE_CAPABILITIES, "not DONE — 1055"
    with pytest.raises(AttributeError):
        roi_module.draw_pixels(fs._plane("plain8"), None, 255)


def test_the_five_methods_that_end_at_draw_string_all_refuse_and_name_it(monkeypatch):
    """Seven of this ticket's nine new refusals reach one absent mechanism.

    `ImageProcessor.drawString` rasterises through a `BufferedImage` under a `Graphics2D`
    with `Java2.setAntialiasedText` (`:1439-1467`) — what
    [#335](https://github.com/aseeber/PyFiji/issues/335) named and
    `hyper_stack_maker.label_hyperstack` already refuses on. Measuring the string is not the
    missing half; `fonts.java_string_bounds_width` does that already.

    Asserted as a set so a future rasteriser retires them together rather than one at a time.
    """
    f = filler.Filler()
    f.arg, f.imp, f.roi = "label", None, None
    with pytest.raises(NotTranscribed, match="drawString"):
        f._draw_label(fs._plane("plain8"))
    with pytest.raises(NotTranscribed, match="drawString"):
        f._draw_particle_labels(fs._plane("plain8"))
    # `_label`'s two macro arms, past the two refusals that normally return first: the
    # click test at `:124` and the counter test at `:128`. Both have to be got out of the
    # way, and they are the two ij1 puts in front of the drawing.
    monkeypatch.setattr(analyzer, "get_counter", lambda: 3)
    IJ.set_macro_running(True)
    try:
        analyzer.first_particle = analyzer.last_particle = 0
        with pytest.raises(NotTranscribed, match="drawString"):
            f._label(fs._plane("plain8"))
        analyzer.first_particle, analyzer.last_particle = 0, 2
        with pytest.raises(NotTranscribed, match="drawString"):
            f._label(fs._plane("plain8"))
    finally:
        IJ.set_macro_running(False)
        analyzer.first_particle = analyzer.last_particle = 0


def test_the_text_and_arrow_selections_refuse_by_name_where_ij1_would_have_drawn():
    """PyFiji has no `TextRoi` class and no `Arrow` class, so a decoded selection carries
    `subtype` and the drawing refuses on it.

    ~~*"Two refusals rather than one ... `setup` stops `draw`/`fill` on a text selection
    before `run`"*~~ — **one refusal as of
    [#636](https://github.com/aseeber/PyFiji/issues/636)**, and the change is a correction
    rather than a relaxation. `Filler.setup:24` forks on `getAngle()!=0.0`, not on being a
    `TextRoi`, and ij1 lets an **unrotated** one straight through; the old refusal stopped
    both, on the stated ground that `getAngle()` was unanswerable here. It was answerable —
    `Roi.angle` has been a field since #378 — and what made it read as 0.0 for every decoded
    selection was `roi_decoder` dropping the blob's angle. The test below is the rotated arm.
    """
    from pyfiji.ij1 import roi_decoder

    text = roi_module.Roi(x=1, y=1, width=8, height=4,
                          subtype=roi_decoder.SUBTYPE_TEXT)
    arrow = roi_module.Roi(x=1, y=1, width=8, height=4, type=roi_module.LINE,
                           bounds=(1.0, 1.0, 9.0, 5.0),
                           subtype=roi_decoder.SUBTYPE_ARROW)
    for roi in (text, arrow):
        with pytest.raises(NotTranscribed, match="drawString|ShapeRoi"):
            roi_module.draw_pixels(fs._plane("plain8"), roi, 255)


def test_an_unrotated_text_selection_gets_past_setup_and_a_rotated_one_does_not():
    """`Filler.setup:24-28`, both arms, and `:25`'s message byte for byte.

    The arm is three statements with no drawing in it — an `IJ.error` carrying a keyboard
    hint and a `DONE` — so it is transcribed rather than refused, and the hint points at
    `Image > Overlay > Add Selection`, which is the route that *would* draw rotated text:
    through the overlay and `TextRoi.drawText`, which `text_roi.draw_text` now is. ij1 is
    sending the user at a mechanism this port has.

    Both arms, because either alone is satisfiable by deleting the angle test.
    """
    from pyfiji.ij1 import roi_decoder
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.plugin_filter import DONE

    imp = ImagePlus("t", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8))
    for arg in ("draw", "fill"):
        turned = roi_module.Roi(x=1, y=1, width=8, height=4,
                                subtype=roi_decoder.SUBTYPE_TEXT, angle=90.0)
        imp.roi = turned
        IJ.get_error_message()
        assert filler.Filler().setup(arg, imp) == DONE                 # `:27`
        key = "command+b" if IJ.is_mac_osx() else "ctrl+b"             # `:25`
        assert IJ.get_error_message() == (
            "Draw rotated text by pressing " + key
            + " (Image>Overlay>Add Selection).")                       # `:26`

        # And the unrotated one is **not** stopped here: `setup` returns its capabilities
        # and the refusal that is left is `roi.draw_pixels`, two calls later.
        flat = roi_module.Roi(x=1, y=1, width=8, height=4,
                              subtype=roi_decoder.SUBTYPE_TEXT)
        imp.roi = flat
        assert filler.Filler().setup(arg, imp) != DONE
        assert IJ.get_error_message() is None


def test_fill_value_set_is_false_for_the_same_reason_is_macro_is():
    """`Filler.fill:98` is `!IJ.isMacro() || !ip.fillValueSet()` — **two disjuncts, one
    absent mechanism**.

    `fillColorSet` is written by `ij/macro/Functions.java:772`, `:790` and `:816` and by
    nothing else outside the toolbar, so a tree with no macro interpreter has both halves
    false. That is why the foreground colour is always taken here, and why no oracle on this
    rung could have measured the other arm either.
    """
    assert not IJ.is_macro()
    assert not image_processor.fill_value_set(fs._plane("plain8"))
    assert not image_processor.fill_value_set(fs._plane("f32"))


def test_the_five_rows_are_registered_and_every_one_of_them_is_built():
    """`executer`'s walk finds `filler.py` by being a module in the package — #143's rule,
    *"a ticket adds a file and touches no line another ticket is in"* — and
    `BUILT_LABELS` is what keeps all five out of the backlog.
    """
    executer._register_builtins()
    for label, arg in filler.MENU_ROWS.items():
        factory, argument = executer.COMMANDS[label]
        assert factory is filler.Filler, label
        assert argument == arg, label
        assert executer.is_built(factory, label), label
    assert set(filler.BUILT_LABELS) == set(filler.MENU_ROWS)
    assert len(filler.MENU_ROWS) == 5


def test_the_dead_fields_are_carried_because_ij1_has_them():
    """`sliceCount` (`:14`) has no reader and no writer anywhere in `Filler.java`, and
    `mask` (`:15`) is written only by `makeMask` (`:221-231`), which nothing calls.

    Carried so a reader checking this file against the Java finds six fields where ij1 has
    six, which is `filters.Filters`' arrangement for its five.
    """
    f = filler.Filler()
    assert f.slice_count == 0
    assert f.mask is None
    assert not hasattr(filler.Filler, "make_mask"), (
        "makeMask has no caller in ij1 either; a port that grew one would be inventing a "
        "call site")


def test_mark_width_is_zero_and_the_clamp_is_what_makes_a_point_draw_one_pixel():
    """`Analyzer.markWidth` is `PointRoi.drawPixels`' line width (`PointRoi.java:332`) and
    its only ij1 writer is a commented-out `prefs.put` (`Analyzer.java:989`).

    So it is 0 for every session, `setLineWidth` clamps it up to 1
    (`ImageProcessor.java:1210-1213`), and `Edit ▸ Draw` on a point selection paints exactly
    one pixel. This is the field's second reader; `analyzer.mark_width`'s note used to say
    it had none.
    """
    assert analyzer.mark_width == 0
    plane = fs._plane("plain8")
    out = roi_module.draw_pixels(plane, fs.make_roi("point"),
                                 image_processor.global_foreground_value(plane))
    assert int((out.pixels != plane.pixels).sum()) == 1
    assert out.pixels[6, 7] == image_processor.global_foreground_value(plane)


def test_the_float_arm_of_polygon_filler_has_a_caller_at_last():
    """`Edit ▸ Fill` on a wide straight line is `Roi.convertLineToArea` — a `RotatedRectRoi`
    whose four vertices are floats — and it is what took the float arm of
    `PolygonFiller.buildEdgeTable` out of `polygon_filler.py`'s named absences.

    The module's own docstring predicted this caller in as many words: *"a second caller
    with a diagonal edge reaches all seven"* of the mechanisms a wand outline leaves inert.
    This asserts the prediction's premise — that the edges really are diagonal, so `eslope`
    is not `{0.0}` any more.
    """
    from pyfiji.ij1.polygon_filler import PolygonFiller

    line = fs.make_roi("wideline")
    x0, y0, mask = roi_module.line_area_mask(line)
    assert mask.any()
    filler_ = PolygonFiller()
    xs, ys = roi_module.line_polygon(line)
    filler_.set_polygon_float([x - min(xs) for x in xs], [y - min(ys) for y in ys], 4,
                              0.0, 0.0)
    filler_.allocate_arrays(4)
    filler_.build_edge_table()
    slopes = {filler_.eslope[i] for i in range(filler_.edges)}
    assert slopes != {0.0}, "a rotated rectangle's edges are not axis-aligned"
    assert np.asarray(mask).dtype == np.uint8


def test_the_polyline_arm_of_convert_line_to_area_refuses_and_no_click_reaches_it():
    """`Roi.convertLineToArea`'s `else` (`Roi.java:2763-2820`) walks a polyline building a
    rectangle per segment and a triangle per joint.

    `Filler.fill:101` guards on `isStraightLine()`, so the only caller in this tree cannot
    reach it — which is what makes the refusal safe and is why it is named rather than
    silently narrowed.
    """
    with pytest.raises(NotTranscribed, match="polyline"):
        roi_module.line_area_mask(fs.make_roi("polyline"))
    assert fs.make_roi("polyline").is_line()
    row = [r for r in _group("row") if r["arg"] == "fill" and r["roi"] == "polyline"]
    assert len(row) == 1
    assert row[0]["outcome"] == "OK", "the row itself takes drawPixels, not this arm"
