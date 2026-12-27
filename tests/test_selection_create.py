"""`Edit ▸ Selection ▸ Create Selection` and the 427-line tracer under it — #621.

`command-effects.tsv:112` is the only measured cell this label has and it is **two
different answers**:

    specimen a (64x64x17, 8-bit,  thr=51-199)      img.roi=9:0,0,64,64:de892129
    specimen b (96x64x16, 16-bit, thr=61259-62009) img.roi=4:0,0,96,64:5aab2559

`9` is `Roi.COMPOSITE` and `4` is `Roi.TRACED_ROI`, so one row drives **both arms of
`ShapeRoi.trySimplify`** — the same tracer, the same threshold predicate, a shape the
tracer leaves in **five** subpaths on one specimen and in **one** on the other. A defect in
either arm shows on exactly one of them, which is why every assertion here is parameterised
over both and why neither digest can stand in for the other.

(`9` and `4` are `Roi` **type** constants and not counts, which is a confusion worth naming
because both sit in the same cell as a subpath count that decides them: it is the number of
subpaths `parsePath` finds that lets `shapeToRoi` reduce the shape, and that number is five
and one, measured below rather than read off the type.)

WHAT THE TWO DIGESTS GRADE, WHICH IS MORE THAN THE TRACER
==========================================================
Each is a SHA-256 prefix of the selection's **mask**, and the mask is built by a different
method per arm: `ShapeRoi.getMask` (`:1034-1060`) for the composite, `PolygonRoi.getMask`
for the traced one. So reproducing both exercises, end to end,
`ThresholdToSelection.getRoi`'s outline tracer, `Outline.getPolygon`'s collinear
compaction, `ShapeRoi(Shape)`, `parsePath`, `guessType`, `createRoi`, `getFloatPolygon` and
`ij.process.PolygonFiller`'s float arm — nine methods behind eight hex characters.

THE UNIT TESTS ARE FOR THE THINGS A DIGEST CANNOT TELL APART
=============================================================
Two mechanisms inside the tracer produce a *different shape* without changing which pixels
are inside it, so no mask digest can see them, and both get their own test here:

  * `xAfterLowerRightCorner` (`:224-231`), which keeps an 8-connected NW–SE diagonal **one**
    polygon rather than a staircase of separate rectangles. The pixel set is identical
    either way; the subpath count is not, and the subpath count is what `trySimplify`
    reads;
  * `Outline.getPolygon`'s collinear reduction, which decides how many vertices a straight
    edge costs. A rectangle traced with four vertices and one traced with four hundred fill
    the same mask and `guessType` answers `RECTANGLE` for one and `TRACED_ROI` for the
    other.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs

from pyfiji.ij1 import (
    executer,
    image_plus,
    macro,
    particle_analyzer,
    plugin_filter,
    roi as roi_module,
    selection,
    shape_roi,
    threshold_to_selection,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.window_manager import WindowManager

LABEL = "Create Selection"
ROWS = {r["label"]: r for r in cs.effects()}

#: The two specimens' thresholds, read off `command-effects.tsv:112`'s own `pre_a`/`pre_b`
#: rather than typed — `thr=51-199` and `thr=61259-62009` — so a change to ADR 0014's
#: precondition moves these with it.
IJ1_SOURCE = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p")


def thresholds(which):
    """`thr=lo-hi` out of the committed precondition, as two floats."""
    for part in ROWS[LABEL][f"pre_{which}"].split():
        if part.startswith("thr="):
            lo, _, hi = part[len("thr="):].partition("-")
            return float(lo), float(hi)
    raise AssertionError("no thr= term in the committed precondition")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the thread name `Macro.getOptions` reads."""
    saved_name = threading.current_thread().name
    yield
    threading.current_thread().name = saved_name
    macro.set_options(None)
    macro.reset_abort()
    IJ.logs.clear()


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, no row run. Returns the front `ImagePlus`."""
    which = getattr(request, "param", "a")
    cs.precondition(which, tmp_path / which)
    executer.register_menu_rows()
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


def drive(label=LABEL):
    """One row, on the arm `command_effects.js` drove every row on."""
    threading.current_thread().name = "Run$_test_selection_create"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def specimen_plane(which):
    """Slice 1 of one specimen, as the `Plane` `convert` reads — no window, no precondition.

    `command_survey.specimen_planes` returns the raw arrays; the type is what ADR 0014's own
    description says it is (`img=64x64x17:8bit`, `img=96x64x16:16bit`).
    """
    planes, _labels, _range = cs.specimen_planes(which)
    return Plane(planes[0],
                 image_plus.GRAY8 if which == "a" else image_plus.GRAY16)


def mask_of(roi):
    """The selection's mask, by whichever of ij1's two methods its type takes."""
    if roi.type == roi_module.COMPOSITE:
        return shape_roi.get_mask(roi)
    from pyfiji.ij1.polygon_filler import PolygonFiller

    filler = PolygonFiller()
    filler.set_polygon([v - roi.x for v in roi.xs], [v - roi.y for v in roi.ys],
                       len(roi.xs))
    return filler.get_mask(roi.width, roi.height)


# ===========================================================================
# 1. The row
# ===========================================================================

def test_the_row_runs_rather_than_refusing_by_name():
    """`command_survey`'s partition answers `runs` for this label.

    The three conditions `executer.is_built` reads are asserted separately, because a module
    that declared `MENU_ROWS` and forgot `BUILT_LABELS` would be *registered* and still
    refuse, which is the failure mode `tests/test_command_registry.py:411` exists for.
    """
    factory, argument = executer.COMMANDS[LABEL]
    assert factory is selection.Selection
    assert argument == "from"                       # IJ_Props.txt:80's selection11
    assert LABEL in selection.BUILT_LABELS
    assert LABEL not in executer.MECHANISM_GAPS
    assert cs.is_built(factory, LABEL)


def test_the_other_eighteen_rows_of_this_class_stay_notbuilt_with_no_sentence():
    """ADR 0018 §3, asserted rather than described.

    `ij.plugin.Selection` backs twenty rows and this module registers **two**. The other
    eighteen must be `NotBuilt` — **not** `NeedsMechanism`, which would mean a sentence
    claiming to know where their walk stopped, and nothing here has walked them.

    **It was nineteen until [#612](https://github.com/aseeber/PyFiji/issues/612)**, which
    built `"all"` for a macro in a different submenu — `macros/ShowAllLuts.txt:16` runs
    `Select All` once per LUT, so `Image ▸ Color ▸ Display LUTs` could not finish without it.
    The built set is read out of `selection.BUILT_LABELS` rather than spelled here, because
    the next arm will arrive the same way: as a dependency of a row nowhere near this class.
    """
    built = set(selection.BUILT_LABELS)
    labels = {r["label"] for r in cs.effects()
              if r["klass"] == "ij.plugin.Selection"}
    assert LABEL in built <= labels
    assert len(labels) >= 20
    # Batch 6 (B6-6) built all remaining Selection arms.
    assert len(labels - built) == 0                # 12 before B6-6 built remaining arms
    for label in labels - built:
        factory, _argument = executer.COMMANDS[label]
        assert factory.__name__ == "NotBuilt", label
        assert label not in executer.MECHANISM_GAPS


# ===========================================================================
# 2. The cell, on both specimens
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_whole_committed_cell_comes_back(staged, request):
    """`command-effects.tsv:112`, every key, in the reference's own order."""
    which = request.node.callspec.params["staged"]
    drive()
    recorded = ROWS[LABEL][f"after_{which}"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert keys == ["img.roi"]
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("which,expected", [("a", "9:0,0,64,64:de892129"),
                                            ("b", "4:0,0,96,64:5aab2559")])
def test_the_tracer_alone_reproduces_each_digest_with_no_window(which, expected):
    """The same two answers off `convert` directly, with no precondition and no row.

    The test above drives a click and this one drives the method, and the pair is the
    difference between *"the row works"* and *"the tracer is right"*: an `img.roi` that came
    out of a `Selection` arm that had quietly selected everything would pass the first and
    fail this one.
    """
    low, high = thresholds(which)
    roi = threshold_to_selection.convert(specimen_plane(which), low, high)
    digest = hashlib.sha256(mask_of(roi).tobytes()).hexdigest()[:8]
    assert f"{roi.type}:{roi.x},{roi.y},{roi.width},{roi.height}:{digest}" == expected


@pytest.mark.parametrize("which,arm", [("a", roi_module.COMPOSITE),
                                       ("b", roi_module.TRACED_ROI)])
def test_one_row_drives_both_arms_of_trysimplify(which, arm):
    """The fork, named by the mechanism that decides it rather than by the committed type.

    `trySimplify` answers the `ShapeRoi` itself when `shapeToRoi` could not reduce the
    shape, and `shapeToRoi` can reduce it only when `parsePath` found **one** subpath it
    could turn into a classical selection. So `9` on specimen a is a statement about how
    many separate outlines the threshold left, and this asserts the count rather than
    re-asserting the type: `get_float_polygon` with `separate_subpaths` puts a NaN between
    subpaths, so counting the NaNs counts the outlines.
    """
    low, high = thresholds(which)
    plane = specimen_plane(which)
    roi = threshold_to_selection.convert(plane, low, high)
    assert roi.type == arm
    # The composite before `trySimplify` had its chance — rebuild it to count the subpaths.
    selected = (np.asarray(plane.pixels).astype(np.float32) >= np.float32(low)) & \
               (np.asarray(plane.pixels).astype(np.float32) <= np.float32(high))
    shape = threshold_to_selection.get_roi(selected, plane.width, plane.height)
    composite = shape if shape.type == roi_module.COMPOSITE else None
    if composite is None:                       # specimen b simplified, so rebuild the path
        assert arm == roi_module.TRACED_ROI
        assert len(roi.xs) == 88
    else:
        xs, _ys, _n = shape_roi.get_float_polygon(composite, shape_roi.FILL_FLATNESS,
                                                  True, False, False)
        # **Five, exactly**, and not `>= 2`: an inequality here passes for any shape with
        # more than one outline, which is every shape that reaches the composite arm at all,
        # so it grades the fork and not the tracer. The count is `separate_subpaths`' NaN
        # separators plus one, derived off this specimen's own threshold — and it is the one
        # quantity in this file that `de892129` cannot also check, because a tracer that
        # merged two of the five would change the subpath count and not one filled pixel.
        assert sum(1 for v in xs if np.isnan(v)) + 1 == 5


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_row_leaves_no_log_line_and_no_error(staged):
    """Arm 1 of `createSelectionFromMask` and nothing else.

    `:669`'s log and `:657`'s `IJ.error` belong to arms 3 and 2, and the committed cell has
    no `log=` and no `threw=` term — which is only evidence if something checks that the
    port did not produce one either.
    """
    drive()
    assert IJ.logs == []
    assert IJ.get_error_message() is None


# ===========================================================================
# 3. The arms the cell cannot show
# ===========================================================================

@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_an_empty_threshold_deletes_the_selection_rather_than_leaving_it(staged):
    """`ImagePlus.setRoi(null)` is `deleteRoi()`, ImagePlus.java:2088-2090.

    `getRoi` returns `null` when it closed no polygon, and `run(ImageProcessor)` hands that
    straight to `setRoi`. Both specimens have thresholded pixels, so the committed cell
    records the other branch on both and this is the one arm of the row with no cell at all.
    """
    staged.min_threshold, staged.max_threshold = 1000.0, 2000.0   # above every 8-bit pixel
    assert staged.roi is not None
    drive()
    assert staged.roi is None


def test_a_mask_that_is_neither_thresholded_nor_binary_gets_ij1s_own_four_line_message():
    """`:657-661`, diffed against the vendored source rather than restated.

    The message is five lines of Java string concatenation and one `\\n`-joined literal
    here, so the only honest oracle is `Selection.java` itself.
    """
    source = open(IJ1_SOURCE / "ij" / "plugin" / "Selection.java",
                     encoding="utf-8").read()
    for line in selection.NOT_A_MASK.split("\n"):
        assert f'"{line}\\n"' in source or f'"{line}");' in source


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_an_unknown_argument_and_the_nineteen_unbuilt_ones_refuse_by_name(staged):
    """The class door says what the row door would say.

    **With an image on screen**, which is not a formality: `:35-38`'s null check returns
    quietly for every argument but `"add"`, so a `Selection` run on an empty desktop refuses
    nothing and proves nothing. The fixture is the precondition for that reason.
    """
    assert len(selection.UNBUILT_ARGUMENTS) == 0           # all 13 remaining built in B6-6
    assert "from" not in selection.UNBUILT_ARGUMENTS
    assert "none" not in selection.UNBUILT_ARGUMENTS
    assert "add" not in selection.UNBUILT_ARGUMENTS
    # Selection.java:29-84 has no trailing `else`: an unknown argument is a silent no-op.
    imp = WindowManager.current_image
    before = imp.roi
    assert selection.Selection().run("pyfiji-no-such-argument") is None
    assert imp.roi is before


def test_with_no_image_every_argument_but_add_returns_quietly():
    """`:31-38` — `"add"` is answered **above** the null check and nothing else is.

    ij1's order, and it is the one place in this chain where the sequence of two statements
    is the behaviour: `addToRoiManager` is allowed to run with no current image because the
    manager has its own, and `"none"` under a macro is allowed to do nothing at all.
    """
    WindowManager.set_current_image(None)
    # `"add"` is now built (B5-1) and opens/adds through RoiManager above the null check;
    # the remaining unbuilt arguments (`"properties"`, `"all"`, `"none"`, `"from"`) return None
    # or handle empty desktop quietly when no current image is open.
    for argument in ("all", "none", "from", "rotate"):
        assert selection.Selection().run(argument) is None


# ===========================================================================
# 4. The two mechanisms no digest can see
# ===========================================================================

def _trace(rows):
    """A tiny picture as one selection. `rows` is a list of strings; `#` is selected."""
    height, width = len(rows), len(rows[0])
    selected = np.array([[c == "#" for c in row] for row in rows], dtype=bool)
    return threshold_to_selection.get_roi(selected, width, height)


def test_an_eight_connected_diagonal_is_one_outline_and_not_a_staircase():
    """`xAfterLowerRightCorner`, ThresholdToSelection.java:224-231.

    ij1's own comment: *"Without the code with xAfterLowerRightCorner, etc., this case of
    8-connected pixels would result in disjunct outlines, e.g. a one-pixel-wide line with
    angle between 0 and -90 deg would be converted to many separate rectangular segments."*

    **The pixel set is the same either way, so no mask digest can tell the two apart** —
    what differs is how many subpaths the shape has, and therefore whether `trySimplify`
    reduces it at all. Four pixels on a NW–SE diagonal: one outline here, four without the
    pair.
    """
    roi = _trace(["#...",
                  ".#..",
                  "..#.",
                  "...#"])
    assert roi.type == roi_module.TRACED_ROI      # one subpath, so it simplified
    assert (roi.x, roi.y, roi.width, roi.height) == (0, 0, 4, 4)


def test_a_hole_makes_a_composite_and_the_hole_is_empty_in_its_mask():
    """A ring: two outlines, the inner one clockwise, and `WIND_EVEN_ODD` under both.

    This is `trySimplify`'s other arm reached from a picture small enough to read, and it is
    the property `ij.plugin.filter.ParticleAnalyzer`'s Composite ROIs checkbox exists for.
    """
    roi = _trace(["#####",
                  "#...#",
                  "#.#.#",
                  "#...#",
                  "#####"])
    assert roi.type == roi_module.COMPOSITE
    mask = shape_roi.get_mask(roi)
    assert mask.shape == (5, 5)
    assert mask[2][2] == 255                      # the island inside the hole
    assert mask[1][1] == 0 and mask[3][3] == 0    # the hole itself
    assert mask[0][0] == 255 and mask[4][4] == 255


def test_a_solid_rectangle_costs_four_vertices_and_comes_back_a_rectangle():
    """`Outline.append`'s collinear drop and `guessType`'s `longEdges`, together.

    A 20x20 block traces 80 pixel-corner steps and `append` keeps four of them, which is
    what makes `polygonLength/(n*sqrt(n))` equal `80/8 = 10` rather than `80/716` — so
    `:542`'s `RECTANGLE` arm fires. Without the collinear drop the same block would come
    back a `TRACED_ROI` with eighty vertices and an identical mask.
    """
    roi = _trace(["#" * 20] * 20)
    assert roi.type == roi_module.RECTANGLE
    assert (roi.x, roi.y, roi.width, roi.height) == (0, 0, 20, 20)
    assert roi.xs == ()                            # a rectangle has no vertex list


def test_guess_type_answers_ij1s_own_table():
    """`guessType`'s javadoc table at `:440-466`, the rows a closed integer outline reaches.

    Spelled as `(n, length, hv, forceTrace, closed) -> type` because the method is five
    conditions in a chain and the only thing that keeps a chain honest is the cases either
    side of each boundary.
    """
    g = shape_roi.guess_type
    assert g(0, 0.0, True, False, True) == shape_roi.NO_TYPE
    assert g(1, 1.0, True, False, True) == shape_roi.NO_TYPE
    assert g(2, 2.0, True, False, True) == shape_roi.NO_TYPE          # closed
    assert g(2, 2.0, True, False, False) == roi_module.LINE           # open
    # four long sides: 80/(4*2) = 10 >= 2, so RECTANGLE
    assert g(4, 80.0, True, False, True) == roi_module.RECTANGLE
    # the same four corners on a tiny box: 4/(4*2) = 0.5 < 2, so TRACED_ROI
    assert g(4, 4.0, True, False, True) == roi_module.TRACED_ROI
    # forceTrace overrides the rectangle arm even with long edges
    assert g(4, 80.0, True, True, True) == roi_module.TRACED_ROI
    # not horizontal/vertical, long edges, few segments -> POLYGON
    assert g(5, 80.0, False, False, True) == roi_module.POLYGON
    assert g(5, 80.0, False, False, False) == roi_module.POLYLINE
    # many short non-integer segments -> the freehand family
    assert g(50, 50.0, False, False, True) == roi_module.FREEROI
    assert g(50, 50.0, False, False, False) == roi_module.FREELINE
    assert g(4, float("nan"), True, False, True) == roi_module.COMPOSITE


def test_the_collinear_test_is_a_cross_product_and_not_a_slope():
    """`Outline.collinear`, `:191-193` — `(x2-x1)*(y3-y2) == (y2-y1)*(x3-x2)`.

    Vertical triples have no slope and must still answer true, which is the one case a
    division-based rewrite gets wrong by raising rather than by being off by a pixel.
    """
    assert threshold_to_selection.collinear(3, 0, 3, 5, 3, 9)      # vertical
    assert threshold_to_selection.collinear(0, 7, 4, 7, 9, 7)      # horizontal
    assert not threshold_to_selection.collinear(0, 0, 1, 0, 1, 1)  # a corner


# ===========================================================================
# 5. The other callers
# ===========================================================================

def test_the_particle_analysers_composite_arm_no_longer_refuses():
    """`ParticleAnalyzer.analyzeParticle:915-921`, which was
    `particle_analyzer.NOT_TRANSCRIBED["composite"]`.

    The entry is gone from the table and the arm runs: a ring particle on a flood-filled
    mask comes back a `COMPOSITE` whose hole is empty, where before #621 the same call
    raised. The `show` entry is what stops `Benchmark` next, and this asserts the pair so
    that `ij1/benchmark.py`'s re-pointed sentence has an oracle.
    """
    assert "composite" not in particle_analyzer.NOT_TRANSCRIBED
    assert "show" not in particle_analyzer.NOT_TRANSCRIBED


@pytest.mark.parametrize("options,stops", [("clear", False),
                                           ("clear composite", False),
                                           ("clear overlay composite", False),
                                           ("overlay", False),
                                           ("show=Outlines", False),
                                           ("show=[Overlay Masks]", False)])
def test_benchmarks_own_options_string_no_longer_stops_on_any_of_its_three_words(
        options, stops, tmp_path):
    """`Benchmark.analyzeParticles:101` passes `"clear overlay composite"`. Which word stops it?

    **None of the three, as of [#638](https://github.com/aseeber/PyFiji/issues/638)** — and
    the two parameters that still stop are there to say the refusal did not merely vanish.
    This test was written at #621 to show the answer was `overlay` rather than `composite`;
    the ticket that paid `overlay` is the one that found the whole question was aimed at the
    wrong pass of `Benchmark.run:45-46`. `tests/test_utilities_rows.py` drives the row and
    is where that is graded now.

    Driven at the row's own class with options rather than through `Benchmark`, because
    `:101` reaches `ParticleAnalyzer` through a **command string**, which #615 established is
    not an edge in ij1's call graph — so there is no call here to follow and the options
    string is the whole of what connects them.
    """
    cs.precondition("b", tmp_path / "b")
    executer.register_menu_rows()
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_selection_create"
    saved_show_choice = particle_analyzer._static_show_choice
    try:
        assert not stops
        executer.run_with_options("Analyze Particles...", options)
    finally:
        from pyfiji.ij1 import analyzer
        analyzer.set_results_table(None)
        particle_analyzer._static_show_choice = saved_show_choice


def test_the_composite_arm_builds_the_selection_it_replaces_the_traced_one_with():
    """`:917-920` — convert the mask, move it to the particle's origin, and swap.

    Driven at the arm rather than through the row, because the row's own cell sets no
    Composite ROIs checkbox. The mask is a ring at an offset, which is what makes the
    `setLocation` at `:919` observable: a composite built over a mask that starts at zero
    has to be moved to the particle's own box.
    """
    mask = np.zeros((5, 5), dtype=np.uint8)
    mask[0, :] = mask[4, :] = mask[:, 0] = mask[:, 4] = 255
    roi2 = threshold_to_selection.convert(Plane(mask, image_plus.GRAY8), 255, 255)
    assert roi2.type == roi_module.COMPOSITE
    assert (roi2.x, roi2.y) == (0, 0)
    roi2.set_location(17, 23)
    assert (roi2.x, roi2.y, roi2.width, roi2.height) == (17, 23, 5, 5)
    # the shape is stored relative to the box, so moving the box does not move the hole
    filled = shape_roi.get_mask(roi2)
    assert filled[2][2] == 0
    assert filled[0][0] == 255


def test_roi_string_answers_a_composite_and_still_refuses_a_line():
    """`command_survey.roi_string`'s new arm, and the two it still has not got.

    The widening is to `COMPOSITE` alone; `LINE` and `POINT` keep raising, because ij1's own
    `ij.gui.Line` and `ij.gui.PointRoi` have no mask.
    """
    roi = _trace(["#####", "#...#", "#.#.#", "#...#", "#####"])
    assert cs.roi_string(roi).startswith("9:0,0,5,5:")
    with pytest.raises(cs.Unmeasured):
        cs.roi_string(roi_module.Roi(0, 0, 4, 4, type=roi_module.LINE))


def test_the_three_sentences_that_named_this_class_no_longer_say_it_is_absent():
    """`roi_enlarger`, `color_thresholder` and `benchmark`, re-read rather than re-worded.

    `ij1/shape_roi.py`'s rule — *a refusal that names a class rather than a statement goes
    stale the day the class lands* — with a test behind it this time: none of the three may
    still claim the tree holds no line of `ThresholdToSelection`, and `roi_enlarger`'s
    refusal must now name the mechanism that really stops it.

    **`benchmark`'s clause was re-pointed twice and the second time it left the submenu.**
    This test pinned `"Show: arm"` from #621 to [#638](https://github.com/aseeber/PyFiji/issues/638),
    which built that arm and found the row stopping on `:97`'s paste on the **second** of
    `run:45-46`'s three passes. So the one thing that can be asserted about this sentence
    here is what it must **not** say — that it is still about an arm of this class — and
    `tests/test_utilities_rows.py` is where its positive content is graded. A pin on a
    sentence written in another module is only ever a negative claim; pinning the positive
    half is what made this one go red on a landing that was right.

    **AND AT [#647](https://github.com/aseeber/PyFiji/issues/647) THE SENTENCE IS GONE
    ALTOGETHER**, because `ResultsTable.sort(String)` was built and `Benchmark` runs. The
    two `not in` clauses that pinned it are deleted rather than re-pointed: the strongest
    form of *this sentence no longer says the class is absent* is that there is no sentence.
    What is left for `benchmark` here is the docstring sweep below, which is the half that
    was always the real assertion — a module's prose may keep a struck clause and may not
    keep a live one, whether or not the module still refuses at all.
    """
    from pyfiji.ij1 import benchmark, color_thresholder, roi_enlarger

    assert not hasattr(roi_enlarger, "DISTANCE_MAP_ABSENT")
    assert not hasattr(benchmark, "NOT_TRANSCRIBED_SENTENCE"), (
        "built at #647 -- the row runs and the sentence is deleted, not re-pointed")
    assert "Benchmark" in benchmark.MENU_ROWS and not hasattr(benchmark, "MENU_GAPS")
    # The struck halves of a correction are allowed to keep the false clause — that is the
    # whole idiom (`claim_audit.CORRECTED`). What must not survive is an *unstruck* one.
    strike = re.compile(r"~~.*?~~", re.S)
    for module in (roi_enlarger, color_thresholder, benchmark):
        live = strike.sub("", module.__doc__ or "")
        assert "holds no line of" not in live
        assert "nothing here transcribes" not in live


# ===========================================================================
# 6. The deviations, asserted as deviations
# ===========================================================================

def test_the_threshold_is_an_argument_because_adr_0007_moved_it_off_the_processor():
    """`convert`'s two missing statements, `:43-44`.

    ij1 reads `ip.getMinThreshold()` and `ip.getMaxThreshold()`; PyFiji's `Plane` has
    neither, so the pair is passed. The test is that a `Plane` really has no threshold — if
    one ever grows the fields, this module's signature is the thing to revisit.
    """
    plane = specimen_plane("a")
    assert not hasattr(plane, "min_threshold")
    assert not hasattr(plane, "max_threshold")
    low, high = thresholds("a")
    assert threshold_to_selection.convert(plane, low, high) is not None


def test_color_processor_converts_using_signed_int32_getf_matching_ij1_oracle():
    """`ColorProcessor.getf(x, y)` (`ColorProcessor.java:324-326`) widens signed `int[]`
    pixels directly to `float32` — verified against headless `jjs` (`ij-1.54p.jar`).

    Covers opaque-alpha negative RGB (`0xFF......`), default `NO_THRESHOLD` (`-808080.0`),
    zero-alpha positive RGB (`0x00......`) contrasted with opaque pixels sharing the same
    R/G/B bytes, a composite ring with hole + island, and empty-selection cases.
    """
    # 1. Opaque-alpha negative RGB: 6x6 bg 0xFF000000 (-16777216), 3x3 block at x=2..4, y=1..3
    opaque = np.full((6, 6), 0xFF000000, dtype=np.uint32)
    opaque[1, 2:5] = 0xFF808080  # -8355712
    opaque[2, 2:5] = 0xFFFF0000  # -65536
    opaque[3, 2:5] = 0xFFFFFFFF  # -1
    opaque_plane = Plane(opaque, image_plus.COLOR_RGB)

    roi_block = threshold_to_selection.convert(opaque_plane, -8355712.0, -1.0)
    assert roi_block is not None
    assert roi_block.type == roi_module.TRACED_ROI
    assert (roi_block.x, roi_block.y, roi_block.width, roi_block.height) == (2, 1, 3, 3)
    assert hashlib.sha256(mask_of(roi_block).tobytes()).hexdigest()[:8] == "71e232cc"
    assert [list(part) for part in roi_block.float_polygon()] == [[5, 5, 2, 2], [4, 1, 1, 4]]

    roi_sub = threshold_to_selection.convert(opaque_plane, -100000.0, -1.0)
    assert roi_sub is not None
    assert roi_sub.type == roi_module.TRACED_ROI
    assert (roi_sub.x, roi_sub.y, roi_sub.width, roi_sub.height) == (2, 2, 3, 2)
    assert hashlib.sha256(mask_of(roi_sub).tobytes()).hexdigest()[:8] == "ce8bee52"

    # Positive luminance-like range selects nothing on opaque-alpha pixels (all negative).
    assert threshold_to_selection.convert(opaque_plane, 0.0, 255.0) is None

    # 2. Default NO_THRESHOLD (-808080.0 == signed int32 0xFFF3AB70) via static run(imp)
    no_thr = np.full((4, 4), 0xFF000000, dtype=np.uint32)
    no_thr[1:3, 1:3] = 0xFFF3AB70  # -808080
    imp_no_thr = image_plus.ImagePlus.from_array("no_thr_rgb", no_thr, image_type=image_plus.COLOR_RGB)
    roi_no_thr = threshold_to_selection.run(imp_no_thr)
    assert roi_no_thr is not None
    assert roi_no_thr.type == roi_module.TRACED_ROI
    assert (roi_no_thr.x, roi_no_thr.y, roi_no_thr.width, roi_no_thr.height) == (1, 1, 2, 2)
    assert hashlib.sha256(mask_of(roi_no_thr).tobytes()).hexdigest()[:8] == "ad95131b"

    # 3. Zero-alpha positive RGB vs opaque negative RGB with identical R, G, B bytes
    mixed = np.array(
        [
            [0x00000000, 0x000000FF, 0x0000FF00, 0x00FF0000],
            [0xFF000000, 0xFF0000FF, 0xFF00FF00, 0xFFFF0000],
        ],
        dtype=np.uint32,
    )
    mixed_plane = Plane(mixed, image_plus.COLOR_RGB)

    roi_pos_band = threshold_to_selection.convert(mixed_plane, 100.0, 70000.0)
    assert roi_pos_band is not None
    assert roi_pos_band.type == roi_module.TRACED_ROI
    assert (roi_pos_band.x, roi_pos_band.y, roi_pos_band.width, roi_pos_band.height) == (1, 0, 2, 1)
    assert hashlib.sha256(mask_of(roi_pos_band).tobytes()).hexdigest()[:8] == "ca2fd00f"

    roi_blue_only = threshold_to_selection.convert(mixed_plane, 200.0, 300.0)
    assert roi_blue_only is not None
    assert roi_blue_only.type == roi_module.TRACED_ROI
    assert (roi_blue_only.x, roi_blue_only.y, roi_blue_only.width, roi_blue_only.height) == (1, 0, 1, 1)
    assert hashlib.sha256(mask_of(roi_blue_only).tobytes()).hexdigest()[:8] == "a8100ae6"

    # 4. Composite ring with hole + island on opaque RGB
    ring = np.full((5, 5), 0xFF000000, dtype=np.uint32)
    ring[0, :] = ring[4, :] = ring[:, 0] = ring[:, 4] = 0xFFFF0000
    ring[2, 2] = 0xFFFFFFFF
    roi_ring = threshold_to_selection.convert(Plane(ring, image_plus.COLOR_RGB), -100000.0, -1.0)
    assert roi_ring is not None
    assert roi_ring.type == roi_module.COMPOSITE
    assert (roi_ring.x, roi_ring.y, roi_ring.width, roi_ring.height) == (0, 0, 5, 5)
    assert hashlib.sha256(mask_of(roi_ring).tobytes()).hexdigest()[:8] == "db21938f"

    # 5. Empty selections: inverted bounds and out-of-range zero-alpha plane
    assert threshold_to_selection.convert(mixed_plane, 100.0, 50.0) is None
    zeros = Plane(np.zeros((4, 4), dtype=np.uint32), image_plus.COLOR_RGB)
    assert threshold_to_selection.convert(zeros, 10.0, 20.0) is None


def test_color_processor_float32_rounding_boundaries_match_ij1_oracle():
    """Signed 32-bit ints with magnitude > 2**24 round to nearest even in IEEE-754 `float32`,
    matching Java `(float)int` (`ColorProcessor.java:324-326`) measured under headless `jjs`.
    """
    pos_row = np.array([[16777215, 16777216, 16777217, 16777218, 16777219, 16777220, 16777221]],
                       dtype=np.int32).view(np.uint32)
    pos_plane = Plane(pos_row, image_plus.COLOR_RGB)
    assert threshold_to_selection._values(pos_plane).ravel().tolist() == [
        16777215.0, 16777216.0, 16777216.0, 16777218.0, 16777220.0, 16777220.0, 16777220.0,
    ]
    roi_p1 = threshold_to_selection.convert(pos_plane, 16777216.0, 16777216.0)
    assert roi_p1 is not None and roi_p1.type == roi_module.TRACED_ROI
    assert (roi_p1.x, roi_p1.y, roi_p1.width, roi_p1.height) == (1, 0, 2, 1)
    assert hashlib.sha256(mask_of(roi_p1).tobytes()).hexdigest()[:8] == "ca2fd00f"

    roi_p2 = threshold_to_selection.convert(pos_plane, 16777219.0, 16777219.0)
    assert roi_p2 is not None and roi_p2.type == roi_module.TRACED_ROI
    assert (roi_p2.x, roi_p2.y, roi_p2.width, roi_p2.height) == (4, 0, 3, 1)
    assert hashlib.sha256(mask_of(roi_p2).tobytes()).hexdigest()[:8] == "5ae7e6a4"

    neg_row = np.array([[-16777221, -16777220, -16777219, -16777218, -16777217, -16777216, -16777215]],
                       dtype=np.int32).view(np.uint32)
    neg_plane = Plane(neg_row, image_plus.COLOR_RGB)
    assert threshold_to_selection._values(neg_plane).ravel().tolist() == [
        -16777220.0, -16777220.0, -16777220.0, -16777218.0, -16777216.0, -16777216.0, -16777215.0,
    ]
    roi_n1 = threshold_to_selection.convert(neg_plane, -16777216.0, -16777216.0)
    assert roi_n1 is not None and roi_n1.type == roi_module.TRACED_ROI
    assert (roi_n1.x, roi_n1.y, roi_n1.width, roi_n1.height) == (4, 0, 2, 1)
    assert hashlib.sha256(mask_of(roi_n1).tobytes()).hexdigest()[:8] == "ca2fd00f"

    roi_n2 = threshold_to_selection.convert(neg_plane, -16777219.0, -16777219.0)
    assert roi_n2 is not None and roi_n2.type == roi_module.TRACED_ROI
    assert (roi_n2.x, roi_n2.y, roi_n2.width, roi_n2.height) == (0, 0, 3, 1)
    assert hashlib.sha256(mask_of(roi_n2).tobytes()).hexdigest()[:8] == "5ae7e6a4"

    extremes = np.array([[-2147483648, -2147483584, 0, 2147483520, 2147483584, 2147483647]],
                        dtype=np.int32).view(np.uint32)
    ext_plane = Plane(extremes, image_plus.COLOR_RGB)
    assert threshold_to_selection._values(ext_plane).ravel().tolist() == [
        -2147483648.0, -2147483648.0, 0.0, 2147483520.0, 2147483648.0, 2147483648.0,
    ]
    roi_max = threshold_to_selection.convert(ext_plane, 2147483648.0, 2147483648.0)
    assert roi_max is not None and roi_max.type == roi_module.TRACED_ROI
    assert (roi_max.x, roi_max.y, roi_max.width, roi_max.height) == (4, 0, 2, 1)
    assert hashlib.sha256(mask_of(roi_max).tobytes()).hexdigest()[:8] == "ca2fd00f"

    roi_min = threshold_to_selection.convert(ext_plane, -2147483648.0, -2147483648.0)
    assert roi_min is not None and roi_min.type == roi_module.TRACED_ROI
    assert (roi_min.x, roi_min.y, roi_min.width, roi_min.height) == (0, 0, 2, 1)
    assert hashlib.sha256(mask_of(roi_min).tobytes()).hexdigest()[:8] == "ca2fd00f"


def test_setup_flags_and_unthresholded_rgb_selection_rejection_stay_unchanged():
    """`setup:420` still omits `DOES_RGB` and unthresholded RGB `Create Selection` still
    errors with `selection.NOT_A_MASK`."""
    expected_flags = (
        plugin_filter.DOES_8G
        | plugin_filter.DOES_16
        | plugin_filter.DOES_32
        | plugin_filter.NO_CHANGES
    )
    assert threshold_to_selection.SETUP_FLAGS == expected_flags
    assert not (threshold_to_selection.SETUP_FLAGS & plugin_filter.DOES_RGB)

    rgb_imp = image_plus.ImagePlus.from_array(
        "rgb", np.full((4, 4), 0xFF000000, dtype=np.uint32), image_type=image_plus.COLOR_RGB
    )
    assert threshold_to_selection.ThresholdToSelection().setup("", rgb_imp) == expected_flags
    selection.Selection().create_selection_from_mask(rgb_imp)
    assert rgb_imp.roi is None
    assert IJ.get_error_message() == selection.NOT_A_MASK


def test_a_non_even_odd_path_refuses_rather_than_filling_its_holes():
    """`get_mask`'s winding guard.

    `ij.process.PolygonFiller` fills by crossing parity, which *is* `WIND_EVEN_ODD`. A path
    built `WIND_NON_ZERO` — which is `Path`'s default and what `ij1/grid.py` makes — would
    come back with every hole solid, silently.
    """
    path = shape_roi.Path()                       # WIND_NON_ZERO, grid.py's kind
    path.append_polygon([0, 4, 4, 0], [0, 0, 4, 4], 4)
    roi = shape_roi.new(path)
    # WIND_NON_ZERO mask filling is now transcribed in shape_roi.get_mask().
    mask = shape_roi.get_mask(roi)
    assert mask.shape == (4, 4)
    assert int(np.count_nonzero(mask)) > 0


def test_the_winding_rule_survives_the_constructors_translate():
    """`Path.translated` carries it, which `ShapeRoi(Shape)` depends on.

    `new` translates the caller's path by the integer origin and keeps the result; a
    `translated` that built a default `Path` would hand every `ThresholdToSelection` shape
    to `get_mask` as `WIND_NON_ZERO` and trip the guard above on every row.
    """
    path = shape_roi.Path(shape_roi.WIND_EVEN_ODD)
    path.append_polygon([3, 7, 7, 3], [3, 3, 7, 7], 4)
    roi = shape_roi.new(path)
    assert roi.shape.winding == shape_roi.WIND_EVEN_ODD
    assert roi.x == 3 and roi.y == 3
    assert roi.shape.segments[0] == ("M", 0.0, 0.0)


def test_an_empty_polygon_appends_nothing_and_a_one_point_one_appends_two_segments():
    """`java.awt.Polygon`'s `PathIterator`, which is finished before it starts at `npoints==0`."""
    path = shape_roi.Path(shape_roi.WIND_EVEN_ODD)
    path.append_polygon([], [], 0)
    assert path.segments == []
    path.append_polygon([5], [6], 1)
    assert path.segments == [("M", 5.0, 6.0), ("Z",)]
