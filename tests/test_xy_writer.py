"""`File ▸ Save As ▸ XY Coordinates...`: one row, one chooser, one fork (#450).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 24 cases of the row driven whole by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences, graded over ten columns
  that tile the file on disk plus the two predicates the class forks on. One row is gated and
  it is one absence: `OvalRoi.getFloatPolygon` flattens an `Ellipse2D` through `ShapeRoi`.
- **Against the two accessor groups** — `env.poly.<kind>` and `env.fpoly.<kind>`, both
  outlines of all eleven selections. This is the half of the reference that outlives the row:
  `Roi.getPolygon` and `Roi.getFloatPolygon` have **eight implementations across four
  classes** in the pinned tree, the twenty-four files reach seven of them, and the eighth —
  `Line.getPolygon` — is unreachable through this row at all, because a line answers `:48`
  with a literal and never arrives at `:53`.
- **Against nothing at all** — the things about this class a person can check by hand and
  that no single reference row states: two constructors of the same rectangle write different
  files, a unit with no scale makes an integer rectangle's file identical to a sub-pixel one's
  and leaves every line untouched, and the class's own `IllegalArgumentException` cannot be
  reached from the menu it is on.
- **Against ij1's source** — the shape of the class, at the lines this module cites.
- **Against the menu** — the row is registered at the props entry the module names, it refuses
  at `ij.io.SaveDialog`, and it is the fourteenth label on that mechanism.

**The mutation pass is here rather than in a probe.** `MUTANTS_WORTH` applies six
one-decision changes to the shipped module and reads the number of cells each moves off the
shipped comparison — #195's rule, and #338's restatement of it. The metric is the row cells
**plus** the accessor group, because half of what this ticket built is `Roi.polygon` and a
mutant of it moves no file at all. One of the six moves nothing, and it is recorded as
equivalent-on-this-set with the case that would move it named: that case is the gated one.

Patched through module attributes rather than by rewriting the file, which is
`tests/test_xy_coordinates.py`'s arrangement and the reason #390's first mutation run was
worthless: Python's `.pyc` key is `(mtime in seconds, size)`, so a same-size rewrite inside
the same second grades the unmutated module.
"""
from __future__ import annotations

import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import xy_writer_survey as xws                                       # noqa: E402

from pyfiji.ij1 import executer                                      # noqa: E402
from pyfiji.ij1 import roi as roi_module                             # noqa: E402
from pyfiji.ij1 import xy_writer as xw                               # noqa: E402
from pyfiji.ij1.ij import d2s                                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REFERENCE = xws.read_reference()
ENV = xws.read_env()
CRLF = "\r\n"
REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p"


def _row(name: str) -> dict:
    return next(r for r in REFERENCE if r["case"] == name)


def _java(relative: str) -> list[str]:
    """One pinned 1.54p source file as lines, 1-indexed by the caller's own arithmetic."""
    with io.open(SOURCE / relative, encoding="utf-8", newline="") as fh:
        return fh.read().splitlines()


# ------------------------------------------------------- 1. against the committed reference
def test_every_recipe_is_built_identically_on_both_sides():
    """`env.cal.<name>` and `env.roi.<kind>` — the only assertion here about the instrument.

    This row reads no pixels, so there is no `env.pixels.*` group to mirror and the specimen
    is a calibration and a selection instead. The oracle builds its own `ij.measure.
    Calibration` and its own `Roi` subclasses from four and eleven recipes; this side builds
    its own from the same ones, and a selection landing one pixel over would otherwise read as
    a disagreement about the writer.

    **The integer boxes are derived and not copied**, which is what makes the assertion worth
    taking: three different rules produce them — `int_bounds`' area arm, `int_bounds`' line
    arm and `Roi(double,…)`'s truncate-and-ceiling — and a recipe that had copied the fifteen
    answers out of the env table would agree with the table by construction.
    """
    assert xws.mirror_check() == []
    assert len(xws.CALIBRATIONS) == 4
    assert len(xws.ROI_KINDS) == 11


def test_the_reference_records_every_case_and_only_noroi_threw():
    """24 cases, and the guard cells that say nothing reached the screen.

    `windows.open` counts **showing** windows. `xy-coordinates-env.tsv`'s sibling cell counts
    twelve-ish constructed ones and churns with the collector, because that row builds a
    `GenericDialog` per case; this class builds no `java.awt.Window` at all — `SaveDialog`
    returns from its constructor before it makes one — so there is no `windows.constructed`
    cell here and nothing for a reader to mistake for a failed guard.
    """
    assert len(REFERENCE) == len(xws.CASES) == 24
    assert {r["case"] for r in REFERENCE} == set(xws.CASES)
    assert [r["case"] for r in REFERENCE if r["outcome"] != "OK"] == ["noroi"]
    assert _row("noroi")["message"] == "ROI required"
    assert ENV["threads.timed.out"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["frames.up"] == "0"
    assert ENV["ij.instance"] == "<null>"
    assert ENV["line.separator"] == "\\r\\n"


def test_pyfiji_agrees_with_every_ungated_cell():
    """The comparison itself: 230 cells over 23 rows, 10 gated over one.

    The gate is `ovalf` and it is the port's rather than the row's — ij1 wrote all 369 bytes
    of it and the reference has them. `docs/wayfinder/xy-writer-rows.md` §6.
    """
    cells, diffs, gated, per_column = xws.grade(REFERENCE)
    assert diffs == []
    assert (cells, gated) == (230, 10)
    assert per_column == {}
    assert set(xws.GATED) == {"ovalf"}


def test_the_gated_row_is_refused_by_name_and_not_silently_answered():
    """A gated row that quietly produced bytes would be a port claiming a `ShapeRoi`.

    So the gate is checked from the other end: the port **raises**, and the sentence names the
    method and the class ADR 0007 declines rather than the row.
    """
    roi = xws.make_roi("ovalf")
    with pytest.raises(NotTranscribed) as excinfo:
        roi.float_polygon()
    message = str(excinfo.value)
    assert "OvalRoi.getFloatPolygon:337-339" in message
    assert "ShapeRoi" in message
    assert int(_row("ovalf")["bytes"]) == 369


# ------------------------------------------------------- 2. against the two accessor groups
def test_both_polygon_accessors_agree_for_every_selection():
    """22 outlines — eleven selections times two accessors — with two gated.

    `:49` and `:53` reach one of eight implementations per case, so a table of files grades
    whichever arm that case happened to need. This group is every arm of `Roi.getPolygon` and
    `Roi.getFloatPolygon` in the pinned tree bar the composite and text families ADR 0007
    declines, and it is the only thing in the landing that grades `Line.getPolygon` at all.
    """
    sampled, agreed, gated, unexpected = xws.polygon_check()
    assert unexpected == []
    assert (sampled, agreed, gated) == (20, 20, 2)
    assert set(xws.POLY_GATED) == {"fpoly.oval", "fpoly.ovalf"}


def test_the_int_accessor_of_a_line_is_unreachable_through_this_row():
    """`Line.getPolygon:498-501` is the one implementation of the eight no file reaches.

    `:53` is inside the `else` of `:48`, and a `Line` answers `:48` with a literal `true`
    (`Line.java:654-657`), so no selection this row will ever be given arrives at
    `roi.getPolygon()` as a line. `env.poly.line` and `env.poly.linef` are therefore not a
    second spelling of anything in the reference's rows — they are the only grading that
    implementation gets, and the two values differ from the float ones by `toIntR`, which is
    `floor(v+0.5)` and not Python's banker's rounding.
    """
    assert all(_row(name)["subpixel"] == "true" for name in ("line", "linef"))
    assert ENV["poly.line"] == "1,1;12,9"
    assert ENV["poly.linef"] == "2,1;13,10"        # toIntR of 1.5, 12.75 / 1.25, 9.5
    xs, ys = xws.make_roi("linef").polygon()
    assert list(xs) == [2, 13] and list(ys) == [1, 10]
    # `Roi.toIntR` is `Math.round`, which is `floor(v+0.5)` and breaks every tie **upward**;
    # Python's `round` breaks a tie to even. `linef`'s own values do not separate the two —
    # `1.5` and `12.75` round the same way under both — so the rule is asserted where it
    # does, which is `roi.py:1290-1296`'s reason for existing.
    assert roi_module.to_int_r([0.5, 1.5, 2.5]) == [1, 2, 3]
    assert [round(v) for v in (0.5, 1.5, 2.5)] == [0, 2, 2]


def test_the_ovals_two_accessors_are_two_different_shapes():
    """Twenty staircase corners against twenty-four ellipse points, and neither is the other
    rounded.

    `OvalRoi.getPolygon:317-334` hands the mask to a `Wand`; `OvalRoi.getFloatPolygon:337-339`
    flattens an `Ellipse2D.Double` grown by `0.0008` on each axis through a `ShapeRoi`. The
    `0.0004` is visible in the measurement — the first point is `12.0004` — which is what says
    this is ij1's fudge and not a rounding of the staircase.
    """
    assert len(ENV["poly.oval"].split(";")) == 20
    assert len(ENV["fpoly.oval"].split(";")) == 24
    assert ENV["fpoly.oval"].startswith("12.0004,5.5;")
    # And the float accessor does not read the predicate at all, so both ovals reach it.
    assert ENV["fpoly.oval"] == ENV["fpoly.ovalf"]
    assert ENV["poly.oval"] == ENV["poly.ovalf"]


def test_the_float_polygons_base_is_not_the_int_polygons_offset():
    """`polyf` is the one cell that tells `toIntR(abs - base) + x` from `toIntR(abs)`.

    ij1 keeps `xpf` relative to `getXBase()` and `PolygonRoi.getPolygon:1549-1571` rounds the
    relative value before adding the **integer** `x`. Vertices at `2.5, 11.25, 6.75` off a
    base of `2.5` and an `x` of `2` give `2, 11, 6`; rounding the absolute values gives
    `3, 11, 7`, and only the first is ij1's.
    """
    assert ENV["fpoly.polyf"] == "2.5,1.5;11.25,3.25;6.75,9.5"
    assert ENV["poly.polyf"] == "2,1;11,3;6,9"
    xs, ys = xws.make_roi("polyf").polygon()
    assert list(xs) == [2, 11, 6] and list(ys) == [1, 3, 9]
    assert [round(v) for v in (2.5, 11.25, 6.75)] != [2, 11, 6]


def test_a_line_answers_its_endpoints_even_when_it_carries_vertices():
    """`Line.getFloatPolygon` is an **override on the class**, so the type dispatch has to run
    before the vertex arm.

    This one is against ij1's source rather than against a reference cell, and the reason is
    that ij1 cannot build the input: `Line` has no vertex arrays at all, and a PyFiji `Roi`
    that is a line *and* carries `xs` is `roi_decoder`'s shape and nobody else's
    (`roi.py:1329-1341` — `bounds` carries the endpoints for a line). Before #450
    `float_polygon` tested `xs` first and answered such a line's vertices; the only caller was
    `roi_scaler`, which refuses `LINE` three statements above the call, so nothing could see
    it until `:49` became a reader.
    """
    decoded = roi_module.Roi(x=1, y=1, width=12, height=9, type=roi_module.LINE,
                             bounds=(1.0, 1.0, 12.0, 9.0), xs=(1, 12), ys=(1, 9))
    decoded_with_junk = roi_module.Roi(x=1, y=1, width=12, height=9, type=roi_module.LINE,
                                       bounds=(1.0, 1.0, 12.0, 9.0), xs=(5, 6), ys=(7, 8))
    assert decoded.float_polygon() == ([1.0, 12.0], [1.0, 9.0])
    assert decoded_with_junk.float_polygon() == ([1.0, 12.0], [1.0, 9.0])


# ---------------------------------------------------------------- the mutation pass
def _disagreeing_cells() -> int:
    """The metric: reference rows **and** the accessor group.

    Half of what this row needed was `Roi.polygon`, and a mutant of it moves no file in the
    table — `polyf` is the only selection whose two accessors disagree about the rounding and
    it takes the float arm. A metric that counted files alone would call that mutant
    equivalent and would be measuring the case list rather than the decision.
    """
    return len(xws.grade(REFERENCE)[1]) + len(xws.polygon_check()[3])


_write = xw.write_xy_coordinates


def _field_not_method(roi) -> bool:
    """`:48` reading `subPixel` instead of calling `subPixelResolution()` — the whole of §2."""
    return roi.sub_pixel


def _float_arm_asks_scaled(imp, path, *, line_separator=None):
    """The `cal.scaled()` test the int arm has, added to the float arm it does not."""
    roi = imp.roi
    if roi is not None and xw.sub_pixel_resolution(roi) and not imp.calibration.scaled():
        flat = imp.calibration.pixel_width, imp.calibration.pixel_height
        imp.calibration.pixel_width = imp.calibration.pixel_height = 1.0
        try:
            xs, ys = roi.float_polygon()
            lines = [f"{int(x)}\t{int(y)}" for x, y in zip(xs, ys)]
        finally:
            imp.calibration.pixel_width, imp.calibration.pixel_height = flat
        separator = CRLF if line_separator is None else line_separator
        xw._write_bytes(path, "".join(line + separator for line in lines))
        return lines
    return _write(imp, path, line_separator=line_separator)


def _int_arm_always_formats(imp, path, *, line_separator=None):
    """`:54`'s `scaled` pinned true — the unscaled `pw.print(int + "\\t" + int)` at `:59`
    never taken."""
    roi = imp.roi
    if roi is not None and not xw.sub_pixel_resolution(roi):
        xs, ys = roi.polygon()
        cal = imp.calibration
        lines = [d2s(x * cal.pixel_width, 4) + "\t" + d2s(y * cal.pixel_height, 4)
                 for x, y in zip(xs, ys)]
        separator = CRLF if line_separator is None else line_separator
        xw._write_bytes(path, "".join(line + separator for line in lines))
        return lines
    return _write(imp, path, line_separator=line_separator)


def _one_multiplier(imp, path, *, line_separator=None):
    """`cal.pixelHeight` at `:51` and `:57` replaced by `cal.pixelWidth` — the swap an
    anisotropic calibration exists to catch."""
    cal = imp.calibration
    saved = cal.pixel_height
    cal.pixel_height = cal.pixel_width
    try:
        return _write(imp, path, line_separator=line_separator)
    finally:
        cal.pixel_height = saved


def _no_narrowing(value):
    """`java_float` dropped — the `FloatPolygon`'s 32 bits carried as a Python double."""
    return value


def _polygon_rounds_absolute(self):
    """`PolygonRoi.getPolygon` rounding the absolute vertices instead of the relative ones."""
    if self.xs and self.type not in (roi_module.OVAL, roi_module.LINE):
        return roi_module.to_int_r(list(self.xs)), roi_module.to_int_r(list(self.ys))
    return _polygon(self)


_polygon = roi_module.Roi.polygon


MUTANTS_WORTH = {
    # **Twenty over six line cases, and only three of the six lose a byte.** `thirdline`,
    # `umline` and `unitline` move the `subpixel` cell and nothing else: a whole-pixel line
    # under a scaled calibration gets the *same numbers* through either arm, because
    # `getPolygon` on a `Line` is `toIntR(getFloatPolygon())` and rounding `1.0` is `1`. So
    # the defect §2 is about is **invisible in the file** on half the lines in this table, and
    # visible only where the calibration is absent (`line`, `linef`) or the endpoints are not
    # whole (`umlinef`).
    #
    # `point` moves **nothing**, and that is the finding underneath the finding:
    # `PointRoi`'s override is redundant with its own constructor — it reaches the float
    # `PolygonRoi` one, which sets the field — where `Line`'s is the only thing standing
    # between a line and the integer arm. Two classes say `return true` and only one of them
    # needs to.
    "the fork reads the subPixel field instead of the method": (
        {"sub_pixel_resolution": _field_not_method}, xw, 20),
    # **Thirty over the six uncalibrated sub-pixel cases** — `line`, `linef`, `point`,
    # `polyf`, `rectf`, `rectint`, which is every case whose file only exists in its current
    # form because `:48`'s arm has no `cal.scaled()` in it. Five columns each and `lines` is
    # not among them: the same points are written either way, in a different format.
    "the float arm gains the scaled() test the int arm has": (
        {"write_xy_coordinates": _float_arm_asks_scaled}, xw, 30),
    # **Twenty over the four uncalibrated integer cases** — `oval`, `poly`, `polyline`,
    # `rect`. The complement of the mutant above, and between them the two pin `:54` from
    # both sides: one asks what happens if the test spreads to the arm that lacks it, the
    # other what happens if it is dropped from the arm that has it.
    "the int arm's unscaled branch is never taken": (
        {"write_xy_coordinates": _int_arm_always_formats}, xw, 20),
    # **Twenty-four, and every one of them a `um` case.** The three other calibrations are
    # isotropic by design, so a file written with one multiplier for both axes is a *different
    # file* on exactly the one specimen built to notice. #429's lesson again: the number is
    # small because the specimen set is honest about which case grades which decision.
    "pixelHeight replaced by pixelWidth on both arms": (
        {"write_xy_coordinates": _one_multiplier}, xw, 24),
    # **Zero — equivalent on this specimen set, and the case that would move it is the gated
    # one.** Every float coordinate in the twenty-three ungated rows is exactly representable
    # in 32 bits (quarters, halves, thirds of whole pixels), so narrowing is the identity.
    # `ovalf`'s twenty-four ellipse points are not — `11.908967` is a float32 and its double
    # is not the same number — so the day `ShapeRoi` lands, this mutant stops being
    # equivalent. Recorded rather than deleted, because a mutant that scores 0 is a missing
    # case before it is an equivalent mutant (#390), and here the missing case is named and
    # already in the table.
    "the FloatPolygon's coordinates are not narrowed to float32": (
        {"java_float": _no_narrowing}, xw, 0),
    # **One, and it is not a file at all.** `poly.polyf` moves from `2,1;11,3;6,9` to
    # `3,2;11,3;7,10` and no reference row moves, because `polyf` is the only selection whose
    # two accessors disagree about the rounding and it takes the float arm. This is the entry
    # the metric was widened for: counted over files alone this decision is invisible, and it
    # is half of what `Roi.polygon` had to get right.
    "getPolygon rounds the absolute vertices": (
        {"polygon": _polygon_rounds_absolute}, roi_module.Roi, 1),
}


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_a_mutant_of_one_decision_moves_the_cells_it_is_pinned_at(name):
    """Six one-decision changes, and what each costs in cells.

    Five of the six move something and the sixth is named equivalent with its missing case
    identified rather than asserted away. What is recorded beside each number is *which cases
    moved*, because that is the part a count cannot say — and in two entries here the
    interesting half is a case that did **not** move.
    """
    patch, target, cells = MUTANTS_WORTH[name]
    saved = {attr: getattr(target, attr) for attr in patch}
    for attr, value in patch.items():
        setattr(target, attr, value)
    try:
        moved = _disagreeing_cells()
    finally:
        for attr, value in saved.items():
            setattr(target, attr, value)
    assert moved == cells
    assert _disagreeing_cells() == 0, "and the module is put back"


# --------------------------------------------------------------- 3. against nothing at all
def test_the_same_four_corners_two_constructors_apart_are_two_different_files():
    """`rect` and `rectint`: one outline, 22 bytes against 62.

    Nothing distinguishes the two selections on screen, in the bounds, in either accessor or
    in the calibration. The whole of the difference is `Roi.java:186`'s `subPixel = true` in
    the double constructor.
    """
    assert ENV["poly.rect"] == ENV["poly.rectint"] == "3,2;10,2;10,7;3,7"
    assert ENV["fpoly.rect"] == ENV["fpoly.rectint"]
    assert ENV["roi.rect"].endswith(";false") and ENV["roi.rectint"].endswith(";true")
    assert ENV["roi.rect"].split(";")[1] == ENV["roi.rectint"].split(";")[1] == "3,2,7,5"
    assert int(_row("rect")["bytes"]) == 22
    assert int(_row("rectint")["bytes"]) == 62
    assert _row("rect")["first"] == "3\\t2"
    assert _row("rectint")["first"] == "3.0000\\t2.0000"


def test_a_line_at_whole_pixels_on_an_uncalibrated_image_is_written_with_four_decimals():
    """§2: the fork is not about precision.

    `Line(1,1,12,9)` is whole pixels and the image has no calibration, and the file still has
    four decimals on every number — because `Line.java:654-657` answers `:48` with a literal
    and the float arm has no `cal.scaled()` test in it.
    """
    assert ENV["roi.line"] == "Straight Line;1,1,12,9;true"
    assert ENV["roi.point"].endswith(";true")
    assert _row("line")["scaled"] == "false"
    assert _row("line")["body"] == "1.0000\\t1.0000\\r\\n12.0000\\t9.0000\\r\\n"
    assert _row("rect")["body"] == "3\\t2\\r\\n10\\t2\\r\\n10\\t7\\r\\n3\\t7\\r\\n"
    # And the field the method is overriding is false on both of them, which is the half a
    # reader would get wrong: nothing sets it, `Line` overrides the reader.
    assert xws.make_roi("line").sub_pixel is False
    assert xws.make_roi("line").sub_pixel_resolution() is True


def test_a_unit_with_no_scale_moves_every_area_row_and_no_line_row():
    """§4, and the evidence is two md5s each appearing twice.

    `Calibration.scaled():92-94` tests the unit string as well as the three pixel sizes, so a
    `mm` image with both multipliers at 1.0 sends the integer arm through `IJ.d2s(x*1.0,4)`.
    The result is `rectint`'s file — a sub-pixel rectangle on an *uncalibrated* image — by a
    route that shares no statement with it.
    """
    assert _row("unitrect")["scaled"] == "true"
    assert _row("unitrect")["md5"] == _row("rectint")["md5"]
    assert _row("unitrect")["subpixel"] == "false"
    assert _row("rectint")["subpixel"] == "true"
    # The control: the float arm had already multiplied by pixelWidth, so a unit-only
    # calibration leaves every line row exactly where it was.
    assert _row("unitline")["md5"] == _row("line")["md5"]
    assert _row("unitline")["scaled"] == "true"
    assert _row("umline")["md5"] != _row("line")["md5"]


def test_the_anisotropic_calibration_is_the_one_that_can_see_a_swapped_multiplier():
    """`um` is `0.25` by `0.5`, so the two axes scale differently and a file that used one
    multiplier for both is a different file.

    `unitonly` and `third` are isotropic by design — they answer other questions — so this is
    the only calibration in the table that grades the pairing of `:51`'s two expressions.
    """
    assert ENV["cal.um"] == "0.25;0.5;micron;true"
    assert _row("umrect")["first"] == "0.7500\\t1.0000"      # 3*0.25 and 2*0.5
    assert _row("umline")["first"] == "0.2500\\t0.5000"      # 1*0.25 and 1*0.5


def test_the_classs_own_exception_cannot_be_reached_from_the_menu_it_is_on():
    """`:30-31` against `:21`.

    `setup` returns `ROI_REQUIRED`, so `PlugInFilterRunner` answers a selectionless image
    before `run` is called and the throw is reachable only by a caller holding the
    `ImagePlus`. `noroi` is that caller, and it is the one row in the reference ij1 answers by
    raising rather than by writing.
    """
    from pyfiji.ij1 import plugin_filter

    assert xw.SETUP_FLAGS == (plugin_filter.DOES_ALL + plugin_filter.ROI_REQUIRED
                              + plugin_filter.NO_CHANGES)
    assert xw.SETUP_FLAGS & plugin_filter.ROI_REQUIRED
    assert _row("noroi")["outcome"] == "THREW"
    with pytest.raises(ValueError, match="ROI required"):
        xw.XYWriter().save_xy_coordinates(_blank_image())
    with pytest.raises(ValueError, match="ROI required"):
        xw.write_xy_coordinates(_blank_image(), REPO / "build" / "unreached.txt")


def _blank_image():
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    return ImagePlus.from_array("blank", np.zeros((4, 4), dtype=np.uint8))


def test_d2s_has_one_named_residue_and_its_neighbours_say_why():
    """§7: `DecimalFormat` rounds a decimal spelling and Python rounds a binary value.

    The two values either side of the residue agree for *different* reasons, which is why
    three samples were taken instead of one: `2.00005` is a tie in its shortest spelling and
    below it in binary, `2.00015` is a tie in its shortest spelling and above it in binary,
    and both sides write the same answer for each.
    """
    sampled, agreed, unexpected = xws.d2s_check()
    assert unexpected == []
    assert (sampled, agreed) == (18, 17)
    assert set(xws.D2S_RESIDUE) == {"5.0E-5"}
    assert ENV["d2s.5.0E-5"] == "0.0000" and d2s(5.0e-5, 4) == "0.0001"
    assert ENV["d2s.2.00005"] == d2s(2.00005, 4) == "2.0000"
    assert ENV["d2s.2.00015"] == d2s(2.00015, 4) == "2.0002"


def test_no_product_any_case_computes_reaches_the_residue():
    """The residue is named because it is real and excused because nothing in the table meets
    it — and that is checked against the **products**, not against the output.

    Re-rounding a number the file already carries would be trivially idempotent and would
    prove nothing: `0.6667` rounds to `0.6667` under any rule. What has to agree is the
    `coordinate * pixelWidth` each case hands `IJ.d2s`, before it has been through either
    formatter — so this rebuilds every one of them from the recipes and runs both rules over
    it. If a future calibration or selection ever lands on a fifth-decimal tie whose shortest
    spelling and whose binary value disagree, this fails and the residue's scope has changed.
    """
    import decimal

    checked = 0
    for name, case in xws.CASES.items():
        if name in xws.GATED or case["roi"] == "-":
            continue
        roi, cal = xws.make_roi(case["roi"]), xws.calibration(case["cal"])
        xs, ys = (roi.float_polygon() if roi.sub_pixel_resolution() else roi.polygon())
        for coordinates, scale in ((xs, cal.pixel_width), (ys, cal.pixel_height)):
            for coordinate in coordinates:
                product = float(coordinate) * scale
                # `DecimalFormat` rounds the double's shortest decimal spelling, which is
                # what `repr` gives; Python's formatter rounds the exact binary value.
                java_side = str(decimal.Decimal(repr(product)).quantize(
                    decimal.Decimal("0.0001"), rounding=decimal.ROUND_HALF_EVEN))
                assert d2s(product, 4) == java_side, f"{name}: {product!r}"
                checked += 1
    # Every coordinate of every ungated case, both axes — and the count is asserted so a
    # recipe that stopped producing products would not read as a pass.
    assert checked == 232


# ---------------------------------------------------------------- 4. against ij1's source
def test_the_forks_two_liars_say_return_true_at_the_lines_this_module_cites():
    """`Line.java:654-657` and `PointRoi.java:614-617`, read out of the pinned tree.

    A citation no test can check is a claim with no oracle — `roi.py:979`'s note about #447
    is the precedent — and this citation is the whole of §2, so it is the one most worth
    grounding.
    """
    line = _java("ij/gui/Line.java")
    point = _java("ij/gui/PointRoi.java")
    assert "public boolean subPixelResolution() {" in line[654]
    assert line[655].strip() == "return true;"
    assert "public boolean subPixelResolution() {" in point[614]
    assert point[615].strip() == "return true;"
    base = _java("ij/gui/Roi.java")
    assert "public boolean subPixelResolution() {" in base[2366]
    assert base[2367].strip() == "return subPixel;"


def test_the_chooser_is_the_second_statement_of_the_method():
    """`:32`, and the two statements above it — which is why this row's gap is one deep."""
    source = _java("ij/plugin/filter/XYWriter.java")
    assert "public void saveXYCoordinates(ImagePlus imp) {" in source[27]
    assert source[28].strip() == "Roi roi = imp.getRoi();"
    assert source[30].strip() == 'throw new IllegalArgumentException("ROI required");'
    assert 'new SaveDialog("Save Coordinates as Text...", imp.getTitle(), ".txt")' in source[31]
    assert source[20].strip() == "return DOES_ALL+ROI_REQUIRED+NO_CHANGES;"
    # And the class builds no dialog of any kind, which is what makes the gap one deep.
    assert not [l for l in source if "GenericDialog" in l]


def test_the_two_arms_are_the_lines_the_module_transcribes():
    """`:48-60` — the fork, the two accessors, and the one `cal.scaled()` that is in only one
    of them."""
    source = _java("ij/plugin/filter/XYWriter.java")
    assert source[47].strip() == "if (roi.subPixelResolution()) {"
    assert source[48].strip() == "FloatPolygon p = roi.getFloatPolygon();"
    assert source[52].strip() == "Polygon p = roi.getPolygon();"
    assert source[53].strip() == "boolean scaled = cal.scaled();"
    # One `scaled()` call in sixty-five lines, and it is inside the else.
    assert len([l for l in source if "cal.scaled()" in l]) == 1
    assert source[46].strip() == 'String ls = System.getProperty("line.separator");'


# ---------------------------------------------------------------- 5. against the menu
def test_the_row_is_registered_at_the_props_entry_the_module_names():
    """`IJ_Props.txt`'s `save15`, and the label reaches the menu through the props table."""
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'save15="XY Coordinates...",ij.plugin.filter.XYWriter' in props
    assert set(xw.MENU_GAPS) == {"XY Coordinates..."}
    assert not hasattr(xw, "MENU_ROWS")


def test_the_row_refuses_at_the_chooser_and_says_so_once():
    """One sentence, one raiser — `avi_writer._refuse`'s contract.

    `ij.io.SaveDialog` is first in the sentence because that is what
    `command_survey.MECHANISM_NAMES` matches on, and a sentence that buried it would drop the
    row out of the mechanism queue silently.
    """
    sentence = xw.NOT_TRANSCRIBED_SENTENCE
    assert sentence.startswith("ij.io.SaveDialog")
    assert "XYWriter.saveXYCoordinates:32" in sentence
    assert xw.MENU_GAPS["XY Coordinates..."] is sentence
    roi = xws.make_roi("rect")
    imp = _blank_image()
    imp.roi = roi
    with pytest.raises(NotTranscribed) as excinfo:
        xw.XYWriter().save_xy_coordinates(imp)
    assert str(excinfo.value) == f"PyFiji has no {sentence} yet"


def test_the_chooser_entrys_labels_are_counted_off_the_queue_and_not_off_a_sentence():
    """`ij.io.SaveDialog` now holds **sixteen** labels, thirteen of them `File ▸ Save As`.

    Derived rather than recited, and that is worth a paragraph. The ordinals in
    `tests/test_command_registry.py`'s queue comments do **not** all count the same thing —
    #410's *"eleven rows to twelve"* is this submenu's rows, #339's *"twelve labels to
    thirteen"* is the whole entry — so an arrival that added its own ordinal to the sequence
    would be extending a run of numbers that were never one series. `cs.live_refusals()` is
    what owns the count; this test reads it, and the two figures below say which is which.
    """
    labels = {label for label, mechanism in cs.live_refusals().items()
              if "ij.io.SaveDialog" in mechanism}
    assert "XY Coordinates..." in labels
    # **Sixteen to seventeen with [#430](https://github.com/aseeber/PyFiji/issues/430)**, which
    # is `save14` — the props line directly above this row's — and takes `File ▸ Save As` from
    # thirteen to fourteen. Derived here for the same reason it was derived then, so a pin that
    # had been a recital would have needed editing and this one needed a number.
    #
    # **Seventeen to eighteen with [#373](https://github.com/aseeber/PyFiji/issues/373)**,
    # `save16`, the props line directly *below* this row's, and `File ▸ Save As` from fourteen
    # to fifteen. Three tickets, three consecutive props lines, and the docstring above did not
    # have to be edited once — which is what the paragraph was arguing for.
    assert len(labels) == 18
    save_as = labels - {"Save", "Install... ", "Save XY Coordinates..."}
    assert len(save_as) == 15


def test_the_row_is_on_screen_and_does_not_run():
    """The walk finds the module and the label is registered as a gap rather than as a row.

    `MECHANISM_GAPS` is the table the walk *writes*, so reading it here is reading what a
    click would meet rather than what this module declares — and `COMMANDS` holds the label
    too, bound to `NeedsMechanism` rather than to a class, which is what *on screen and does
    not run* means in this registry.
    """
    assert "XY Coordinates..." in cs.live_refusals()
    assert executer.MECHANISM_GAPS.get("XY Coordinates...") == xw.NOT_TRANSCRIBED_SENTENCE
    command, argument = executer.COMMANDS["XY Coordinates..."]
    assert command is executer.NeedsMechanism
    assert argument == xw.NOT_TRANSCRIBED_SENTENCE


def test_the_reader_of_this_format_is_the_same_label_one_trailing_space_away():
    """`File ▸ Import ▸ XY Coordinates... ` is **built**, and it parses what this row writes.

    `IJ_Props.txt` disambiguates the two rows by a trailing space —
    `import12="XY Coordinates... "` against `save15="XY Coordinates..."` — which is the same
    device `AVI... ` and `Image Sequence... ` use in this submenu, and it is the only thing
    between a registry keyed by label and a collision.

    The pair is worth asserting rather than noting: `ij.plugin.XY_Reader` reads a two-column
    text file of coordinates and `ij1/xy_reader.py:155` decides between an integer and a float
    `PolygonRoi` by asking whether every value it parsed is whole. So the reader's fork is
    this class's fork seen from the other end — what `:48` decides on the way out,
    `all_integers` decides on the way in — and one of the two rows runs today.
    """
    from pyfiji.ij1 import xy_reader

    assert set(xy_reader.MENU_ROWS) == {"XY Coordinates... "}
    assert "XY Coordinates... " != "XY Coordinates..."
    reader, _ = executer.COMMANDS["XY Coordinates... "]
    assert reader is xy_reader.XY_Reader
    assert "XY Coordinates... " not in executer.MECHANISM_GAPS
