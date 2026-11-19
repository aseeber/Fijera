"""One class, one row, and a measurement bit that decides nothing on its own — #392.

`ij.plugin.Stack_Statistics` backs `Image ▸ Stacks ▸ Statistics`, and the algorithm behind it
— `ij.process.StackStatistics`, 360 lines and three whole methods — has been in this port
since [#358](https://github.com/aseeber/PyFiji/issues/358) built it for
`ij.plugin.ContrastEnhancer`. What the row cost was one conjunction.

THE EVIDENCE
============
Three shapes:

* **Against ij1's own bytecode, run under `jjs` with no Fiji anywhere.**
  `docs/wayfinder/stack-statistics-reference.tsv` is
  `tools/stack_statistics_reference.js`'s output: `new StackStatistics(imp)` over seven
  specimens, six selections and both states of the `LIMIT` bit, and
  `Stack_Statistics().run("")` driven end to end through `WindowManager.setTempCurrentImage`
  — one statement short of a text window, because `IJ.getTextPanel()` answers null with no
  `ImageJ` instance. The env table says `prefs.foreign=-`, so those answers are ij1's and not
  this desktop's.
* **Against ij1's own source**, sliced out of `build/ij1src` rather than copied into a test,
  so an upgrade that changes one of the three guard lines fails here instead of leaving a
  stale sentence.
* **Against the reference as an experiment**, which is what `MUTANTS_WORTH` is: six design
  decisions, each deleted in turn, each moving a different block of cells. A comparison that
  passes and cannot fail is not evidence, and the mutants are how this one is shown to bite.

WHAT IS NOT TESTED HERE
=======================
The Results **window**. `results_table.show` stops at `IJ.getTextPanel()` by its own ruling
and `ij.plugin.filter.Analyzer`'s *Summarize* row already ran to the same edge; the table's
model — its headings, its counter and its cells — is what the `row` group grades, and that is
the whole of what this row puts into the world that is not a panel.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import stack_statistics_survey as sv                               # noqa: E402

from pyfiji.ij1 import (analyzer, executer, image_statistics,      # noqa: E402
                        stack_statistics)
from pyfiji.ij1.measurements import LIMIT                          # noqa: E402
from pyfiji.ij1.roi import RECTANGLE                               # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
PLUGIN_JAVA = IJ1 / "plugin" / "Stack_Statistics.java"
STATS_JAVA = IJ1 / "process" / "StackStatistics.java"
PROCESSOR_JAVA = IJ1 / "process" / "ImageProcessor.java"

#: The row this whole file is about, as `IJ_Props.txt:163` spells it.
LABEL = "Statistics"


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


# ---------------------------------------------------------------------------
# The reference is the one the oracle wrote
# ---------------------------------------------------------------------------

def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(reference, env):
    """The env table's ambient negatives, read back rather than trusted.

    `prefs.foreign` is #426's sharper witness — a preference **key** that appeared during the
    run, not the table's size, because a class can write its own defaults having read
    nothing. An empty answer is the claim that the JVM never found an `IJ_Prefs.txt`.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"
    # The default measurement word, and the bit the row turns on inside it.
    assert int(env["analyzer.measurements"]) == 19
    assert int(env["analyzer.limitBit"]) == LIMIT
    assert int(env["rows"]) == len(reference)
    assert int(env["rows.threw"]) == 0


def test_the_recipe_still_makes_the_pixels_the_oracle_measured(reference):
    """The join, and it is the one assertion that has to come first.

    Every other test here diffs PyFiji against cells that were measured over a specific image.
    A recipe that drifted would grade the port against the wrong pixels and report a
    transcription error, so the digest is checked before any answer is.
    """
    for name in sv.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in reference if r["specimen"] == name} - {"-"}
        assert want, f"{name} appears in no reference row"
        assert want == {sv.digest(sv.build(name))}


# ---------------------------------------------------------------------------
# The comparison
# ---------------------------------------------------------------------------

def _differing(reference):
    """Every cell where PyFiji and ij1 disagree, as `(row, pyfiji's answer)`."""
    sv._CASES.clear()
    out = []
    for row in reference:
        try:
            answers = sv.case_answers(row)
        except Exception as exc:                               # noqa: BLE001
            answers = {"outcome": "THREW", "exception": f"{type(exc).__name__}: {exc}"}
            sv._CASES[(row["group"], row["specimen"], row["roi"], row["thr"],
                       row["limit"])] = answers
        if answers["outcome"] != row["outcome"]:
            out.append((row, "outcome " + str(answers["outcome"])))
            continue
        got = answers.get(row["field"], sv.MISSING)
        if not sv.agrees(sv.unescape(row["value"]), got):
            out.append((row, got))
    return out


def test_every_cell_of_the_reference_agrees(reference):
    differ = _differing(reference)
    assert not differ, "\n".join(
        f"{r['group']}/{r['specimen']}/{r['roi']}/thr={r['thr']}/limit={r['limit']}"
        f"/{r['field']}: ij1 {sv.unescape(r['value'])!r} != pyfiji {got!r}"
        for r, got in differ[:20])


# ---------------------------------------------------------------------------
# The reference's own shape, asserted rather than only its cells
# ---------------------------------------------------------------------------

def test_the_limit_group_can_tell_the_conjunction_from_the_bit(reference):
    """**The finding, asserted as a property of the table and not as a cell of it.**

    Three of the four corners must be identical and the fourth must not, on a specimen that
    can hold a threshold. A `limit` group whose four corners all agreed would pass every
    cell test above while grading nothing — that is the failure `scaler_survey`'s own shape
    assertion caught one ticket earlier, and it is the reason this one exists.
    """
    def corner(specimen, thr, limit):
        return {r["field"]: r["value"] for r in reference
                if r["group"] == "limit" and r["specimen"] == specimen
                and r["thr"] == thr and r["limit"] == limit}

    for specimen in ("g8", "g16", "f32", "one8", "flat8", "hi16"):
        clear = corner(specimen, "none", "off")
        bit = corner(specimen, "none", "on")
        band_no_bit = corner(specimen, "band", "off")
        both = corner(specimen, "band", "on")
        assert clear and bit and band_no_bit and both
        assert bit == clear, f"{specimen}: the bit alone moved a cell"
        assert band_no_bit == clear, f"{specimen}: a threshold alone moved a cell"
        assert both != clear, f"{specimen}: the conjunction moved nothing to grade"

    # `rgb` is the control: `ImageProcessor.setThreshold` returns at `:511-512` for a
    # `ColorProcessor`, so an RGB stack cannot hold a threshold and all four corners agree.
    corners = [corner("rgb", thr, limit)
               for thr in ("none", "band") for limit in ("off", "on")]
    assert all(c == corners[0] for c in corners), (
        "rgb held a threshold, so it is no longer the control this group needs")


def test_the_reference_grades_a_shape_and_not_only_a_box(reference):
    """The oval selection has to count fewer pixels than its own bounding box.

    Without this the `_roi_mask` half of the port would be ungraded: a reference built only
    from rectangles agrees whether or not a mask is applied.
    """
    def count(roi_name):
        return {r["value"] for r in reference
                if r["group"] == "stats" and r["specimen"] == "g8"
                and r["roi"] == roi_name and r["thr"] == "none"
                and r["field"] == "longPixelCount"}

    assert count("oval") and count("rect")
    assert count("oval") != count("rect")
    masks = {r["value"] for r in reference
             if r["group"] == "roi" and r["roi"] == "oval" and r["field"] == "mask.on"}
    assert masks == {"16/20"}, masks


def test_the_line_selection_is_measured_before_it_is_deleted(reference):
    """`:16` constructs the statistics and `:20-24` discards the selection, in that order.

    So a line selection narrows the numerator to its bounding box and leaves the denominator
    the whole stack. If the two statements were the other way round — the order a reader
    would write from the description — `Voxels` on a line row would equal `Voxels` on a row
    with no selection at all.
    """
    def voxels(roi_name):
        return {r["value"] for r in reference
                if r["group"] == "row" and r["specimen"] == "g8"
                and r["roi"] == roi_name and r["thr"] == "none"
                and r["field"] == "col.Voxels"}

    assert voxels("line") and voxels("none")
    assert voxels("line") != voxels("none")
    # And the selection is gone by the time the row ends, on every specimen.
    after = {r["value"] for r in reference
             if r["group"] == "row" and r["roi"] == "line" and r["field"] == "roi.after"}
    assert after == {"null"}, after


def test_the_measurement_word_is_put_back(reference):
    """`:17` restores it, so a row that measured with the bit on leaves it off.

    Every `row` and `calib` case ends at the default word, which is what makes this row safe
    to click twice — and what makes the `limit` group's `off` corners meaningful, since they
    run after a `row` case has had the bit set.
    """
    after = {r["value"] for r in reference
             if r["group"] in ("row", "calib") and r["field"] == "measurements.after"}
    assert after == {"19"}, after


def test_the_calibrated_column_appears_only_when_the_scale_is_not_one(reference):
    """`:42-43` — one column, guarded by a brace-less `if`, and its heading carries the unit."""
    calib_headings = {r["value"] for r in reference
                      if r["group"] == "calib" and r["field"] == "headings"}
    assert calib_headings
    assert all("Volume(microns^3)" in h for h in calib_headings), calib_headings
    row_headings = {r["value"] for r in reference
                    if r["group"] == "row" and r["field"] == "headings"}
    assert row_headings
    assert all("Volume(" not in h for h in row_headings), row_headings


def test_every_denominator_arm_is_exercised(reference):
    """`run:27-37` is three expressions, and the reference reaches all three plus the delete."""
    arms = {r["value"] for r in reference
            if r["group"] == "voxels" and r["field"] == "arm"}
    assert arms == {"whole", "bounds", "second-pass", "deleted"}, arms


# ---------------------------------------------------------------------------
# The mutants — each design decision deleted, and what it is worth
# ---------------------------------------------------------------------------

#: `name -> cells that move when the decision is deleted`, out of the whole reference.
#: **Measured by running each mutant against the committed table**, not estimated: the test
#: below is the derivation and these numbers are its answer. A decision worth zero cells is a
#: decision this reference cannot see, which is a hole in the reference and not a free pass.
MUTANTS_WORTH = {
    "guard is the bit alone": 1205,
    "guard is the threshold alone": 80,
    "no mask, the bounding box only": 167,
    "Mode column takes stats.mode": 26,
    "non-area selection deleted first": 70,
    "%Volume denominator always the whole stack": 36,
}


def _bit_only(imp):
    """`image_statistics._limit_to_threshold` as it stood before #392 — and note that this
    one does not merely answer differently, it **refuses**: the guard it feeds used to be
    `if _limit_to_threshold(): _refuse("limit")`. The 1205 cells it moves are every cell of
    every case that reaches the LIMIT bit, which is the whole `row` group and most of the
    rest."""
    return bool(analyzer.get_measurements() & LIMIT)


def _threshold_only(imp):
    """The other half deleted: act on the threshold whether or not the bit is set."""
    return bool(imp.is_threshold())


def _no_mask(imp):
    """`ip.setRoi(roi)`'s bounds without its mask (`ImageProcessor.java:909-910`)."""
    return None


def _mutant_run(*, mode_not_dmode=False, roi_first=False, whole_denominator=False):
    """One alternative `run`, with a switch per deleted decision.

    A switch rather than a copy per mutant, so the three differ from each other by exactly
    the statement under test and a reader can see which one that is.
    """
    def run(self, arg):
        from pyfiji.ij1.ij import IJ

        imp = IJ.get_image()
        if imp is None:
            return
        roi = imp.roi
        if roi_first and roi is not None and not roi.is_area():
            imp.delete_roi()
            roi = None
        measurements = analyzer.get_measurements()
        analyzer.set_measurements(measurements | LIMIT)
        stats = image_statistics.stack_statistics(imp)
        analyzer.set_measurements(measurements)
        rt = analyzer.get_results_table()
        rt.increment_counter()
        if not roi_first:
            roi = imp.roi
            if roi is not None and not roi.is_area():
                imp.delete_roi()
                roi = None
        images = float(imp.stack_size())
        if whole_denominator or roi is None:
            stack_voxels = imp.width * imp.height * images
        elif roi.type == RECTANGLE:
            _x, _y, w, h = roi.bounds_rect()
            stack_voxels = w * h * images
        else:
            analyzer.set_measurements(measurements & ~LIMIT)
            stats2 = image_statistics.stack_statistics(imp)
            analyzer.set_measurements(measurements)
            stack_voxels = stats2.long_pixel_count
        cal = imp.calibration
        units = cal.get_units()
        scale = cal.pixel_width * cal.pixel_height * cal.pixel_depth
        rt.add_value("Voxels", stats.long_pixel_count)
        if scale != 1.0:
            rt.add_value(f"Volume({units}^3)", stats.long_pixel_count * scale)
        rt.add_value("%Volume", stats.long_pixel_count * 100.0 / stack_voxels)
        rt.add_value("Mean", stats.mean)
        rt.add_value("StdDev", stats.std_dev)
        rt.add_value("Min", stats.min)
        rt.add_value("Max", stats.max)
        rt.add_value("Mode", stats.mode if mode_not_dmode else stats.dmode)
        rt.add_value("Median", stats.median)
        rt.show("Results")
    return run


def test_each_design_decision_moves_cells_and_this_is_how_many(reference, monkeypatch):
    """Every entry of `MUTANTS_WORTH`, run as an experiment against the committed table.

    This is the test that says the comparison above can fail. Six decisions, six different
    blocks of cells, and no two of them the same size — so no single cell is carrying the
    whole comparison and no decision is riding on another's evidence.
    """
    measured = {}

    monkeypatch.setattr(image_statistics, "_limit_to_threshold", _bit_only)
    measured["guard is the bit alone"] = len(_differing(reference))
    monkeypatch.setattr(image_statistics, "_limit_to_threshold", _threshold_only)
    measured["guard is the threshold alone"] = len(_differing(reference))
    monkeypatch.undo()

    monkeypatch.setattr(image_statistics, "_roi_mask", _no_mask)
    measured["no mask, the bounding box only"] = len(_differing(reference))
    monkeypatch.undo()

    for name, kwargs in (
            ("Mode column takes stats.mode", {"mode_not_dmode": True}),
            ("non-area selection deleted first", {"roi_first": True}),
            ("%Volume denominator always the whole stack", {"whole_denominator": True})):
        monkeypatch.setattr(stack_statistics.Stack_Statistics, "run", _mutant_run(**kwargs))
        measured[name] = len(_differing(reference))
        monkeypatch.undo()

    assert measured == MUTANTS_WORTH
    # And the unmutated port is still green after all of it, which is what says the
    # monkeypatching was undone rather than that the mutants happened to agree.
    assert not _differing(reference)


# ---------------------------------------------------------------------------
# Against ij1's own source
# ---------------------------------------------------------------------------

def test_the_three_guards_are_still_conjunctions_in_the_pinned_tree():
    """The finding, asserted against the Java rather than against a sentence about it.

    Two methods spell it `ip.isThreshold()` and one spells the same test out; an ij1 upgrade
    that made any of them the bare bit would change this row's answer, and this is where that
    would surface.
    """
    lines = STATS_JAVA.read_text(encoding="utf-8").splitlines()
    assert "limitToThreshold && ip.isThreshold()" in lines[35]            # :36
    assert "limitToThreshold && ip.isThreshold()" in lines[167]           # :168
    assert ("limitToThreshold && ip.getMinThreshold()!=ImageProcessor.NO_THRESHOLD"
            in lines[249])                                                # :250
    # …and the third spelling is the first two, because this is what isThreshold() is.
    proc = PROCESSOR_JAVA.read_text(encoding="utf-8").splitlines()
    assert "return getMinThreshold()!=ImageProcessor.NO_THRESHOLD;" in proc[804]    # :805


def test_the_plugin_sets_the_bit_itself_and_puts_it_back():
    """`:15` and `:17`, the two statements that made the bit reachable at all."""
    lines = PLUGIN_JAVA.read_text(encoding="utf-8").splitlines()
    assert "Analyzer.setMeasurements(measurements | Measurements.LIMIT);" in lines[14]
    assert "Analyzer.setMeasurements(measurements);" in lines[16]
    # `:16` is between them, and it is the only statement the widened word reaches.
    assert "new StackStatistics(imp)" in lines[15]


def test_the_row_is_the_only_ij1_statement_that_widens_the_word_unasked():
    """A grep over the pinned tree, so the module header's claim is derived and not written.

    `ij.macro.Functions` is the macro language's own `setOption` door and reaches the bit
    only because a script asked for it; `ij.IJ:709` is `getStatistics`' option word, built
    per call and never stored. This row is the one that edits the **system** word.
    """
    hits = []
    for path in sorted(IJ1.rglob("*.java")):
        for n, line in enumerate(path.read_text(encoding="utf-8",
                                                errors="replace").splitlines(), 1):
            if "setMeasurements(" in line and "LIMIT" in line and "~" not in line:
                hits.append(f"{path.relative_to(IJ1).as_posix()}:{n}")
    assert hits == ["plugin/Stack_Statistics.java:15"], hits


# ---------------------------------------------------------------------------
# The registry
# ---------------------------------------------------------------------------

def test_the_row_is_declared_the_way_executer_reads_declarations():
    assert stack_statistics.MENU_ROWS == {LABEL: ""}
    assert stack_statistics.MENU_COMMAND is stack_statistics.Stack_Statistics
    # One label, so nothing to disambiguate and no `BUILT_LABELS`.
    assert not hasattr(stack_statistics, "BUILT_LABELS")
    assert not hasattr(stack_statistics, "MENU_GAPS")


def test_the_row_runs_rather_than_refusing():
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is stack_statistics.Stack_Statistics
    assert arg == ""
    assert executer.is_built(factory, LABEL)
    assert LABEL not in executer.MECHANISM_GAPS


def test_the_row_writes_one_results_row_when_it_is_clicked():
    """The whole row, through the registry rather than through the class.

    `_imp` gives it the 8-bit specimen with the recorded rectangle and the recorded
    threshold, which is as close to `command-effects.tsv:192`'s click as a test with no
    desktop gets.
    """
    from pyfiji.ij1 import window_manager

    imp = sv._imp("g8", "bigrect", True)
    base = analyzer.get_measurements()
    analyzer.set_results_table(None)
    window_manager.WindowManager.set_temp_current_image(imp)
    try:
        factory, arg = executer.COMMANDS[LABEL]
        factory().run(arg)
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        analyzer.set_measurements(base)
    rt = analyzer.get_results_table()
    assert rt.size() == 1
    headings = rt.get_column_headings().split("\t")
    assert [h for h in headings if h not in ("", " ")] == [
        "Voxels", "%Volume", "Mean", "StdDev", "Min", "Max", "Mode", "Median"]
    # The reference's own answer for the same case, so this is not a second opinion.
    want = {r["field"]: r["value"] for r in sv.read_reference()
            if r["group"] == "row" and r["specimen"] == "g8"
            and r["roi"] == "bigrect" and r["thr"] == "band"}
    for column in ("Voxels", "%Volume", "Mean", "Min", "Max"):
        assert sv.agrees(want["col." + column], rt.get_value(column, 0)), column


def test_a_thresholded_stack_measures_only_the_band():
    """The row's reason for existing, as one assertion a reader can hold in their head.

    Both specimens `command-effects.tsv:192` recorded carry a threshold, so this is the
    normal case for this row rather than an edge of it.
    """
    thresholded = sv._stats_case("g8", "none", True, True)
    plain = sv._stats_case("g8", "none", False, True)
    assert int(thresholded["longPixelCount"]) < int(plain["longPixelCount"])
    assert thresholded["min"] == float(sv.THRESHOLDS["g8"][0])
    assert thresholded["max"] == float(sv.THRESHOLDS["g8"][1])
    # And with the bit clear the threshold is inert, which is the conjunction from this side.
    inert = sv._stats_case("g8", "none", True, False)
    assert inert["longPixelCount"] == plain["longPixelCount"]


def test_the_plane_door_still_refuses_the_limit_bit():
    """The seam, asserted: the stack path reads a threshold and the plane path now takes one.

    Batch 7 (B7-2) wired `LIMIT` on `get_statistics` via the optional `threshold` argument
    and retired `NOT_TRANSCRIBED["limit"]`. With `threshold=None` it matches unthresholded
    stats; with `threshold=(lo, hi)` it restricts to `[lo, hi]`.
    """
    from pyfiji.ij1.measurements import MIN_MAX

    plane = sv._imp("g8", "none", False).processor()
    unthresholded = image_statistics.get_statistics(plane, MIN_MAX)
    with_limit_none = image_statistics.get_statistics(plane, MIN_MAX | LIMIT)
    assert with_limit_none.pixel_count == unthresholded.pixel_count
    with_limit = image_statistics.get_statistics(plane, MIN_MAX | LIMIT, threshold=(100.0, 200.0))
    assert 0 < with_limit.pixel_count < unthresholded.pixel_count


def test_the_two_histogram_arrays_are_what_the_summers_leave_behind(reference):
    """`histogram` is 256 `int` bins on every path and `histogram16` exists only for 16-bit.

    Both are digested in the reference, so this is a claim about the table's coverage rather
    than a second computation of the same thing.
    """
    def cell(specimen, field):
        return {r["value"] for r in reference
                if r["group"] == "stats" and r["specimen"] == specimen
                and r["roi"] == "none" and r["thr"] == "none" and r["field"] == field}

    for specimen in sv.SPECIMEN_ORDER:
        assert all(v.endswith(":256") for v in cell(specimen, "histogram.md5")), specimen
    for specimen in ("g16", "hi16"):
        assert all(v.endswith(":65536") for v in cell(specimen, "histogram16.md5")), specimen
    for specimen in ("g8", "f32", "rgb", "one8", "flat8"):
        assert cell(specimen, "histogram16.md5") == {"null"}, specimen


def test_the_empty_band_is_a_nan_mean_and_not_a_division_error():
    """`flat8`'s band selects no pixel, so `mean = sum/longPixelCount` is `0.0/0` — which is
    `NaN` in Java and a `ZeroDivisionError` here without `image_statistics._div`."""
    st = sv._stats_case("flat8", "none", True, True)
    assert st["longPixelCount"] == "0"
    assert np.isnan(float(st["mean"]))
    assert np.isnan(float(st["median"]))
