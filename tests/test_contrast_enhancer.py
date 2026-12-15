"""PyFiji's `ij.plugin.ContrastEnhancer` row against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/contrast-enhancer-reference.tsv` — 546 rows measured by
`tools/contrast_enhancer_reference.js`, which drives `ij.plugin.ContrastEnhancer` and
`ij.process.ImageStatistics` under the bundled JRE's `jjs` with **no Fiji running and no
file opened**. Findings in `docs/wayfinder/contrast-enhancer-rows.md` (#358).

Three tiers, failing differently on purpose, the arrangement `test_rank_filters.py`
established:

- **Against the committed reference** — one test per group over every answerable cell,
  plus a test of the reference's own *shape*, because a reference that has quietly lost a
  column still reports that every cell agrees. Runs anywhere: both sides build the
  specimens from one recipe and each row carries the digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it, run as *experiments on the committed table*: break the rule, count the
  cells that move. A rule whose breach moves nothing is not a rule, and one of the six
  turns out to be exactly that — the `h<2` guard in `getWeightedValue`, which the module
  docstring already calls a fast path rather than a rule and which this file is what
  settles.
- **The named absences** — that `Equalize histogram` refuses by name on a 32-bit image and
  on no other type, that the alt-key arm is unreachable from a gesture and asserted
  anyway, and that the statistics options nothing here needs refuse on the *option word*
  rather than on the class.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import contrast_enhancer_survey as ces

from pyfiji.ij1 import (
    analyzer,
    calibration,
    contrast_enhancer as ce,
    executer,
    image_statistics,
    measurements,
    rank_filters,
)
from pyfiji.ij1.shortfall import NotTranscribed

REF = ces.read_reference()
GROUPS = sorted({r["group"] for r in REF})


def rows_of(group=None, specimens=(), doors=()):
    """The reference rows an experiment needs, and no more.

    A full pass over all 546 rows is 20 seconds, which is a wall the suite should not pay
    six times over for six one-rule experiments. Each experiment names the group and the
    specimens whose cells its rule decides, so the plant is bounded by the same reading
    that predicts it — and a plant that moves a cell *outside* that set is a finding the
    tier-1 tests catch on the next full pass.
    """
    out = []
    for r in REF:
        if group is not None and r["group"] != group:
            continue
        if specimens and r["specimen"] not in specimens:
            continue
        if doors and r["door"] not in doors:
            continue
        out.append(r)
    assert out, "an experiment with no rows would pass by vacuity"
    return out


# ---------------------------------------------------------------------------
# Tier 1 — against the committed reference
# ---------------------------------------------------------------------------

def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """The `in_md5` join. **Nothing else in this file means anything if this fails.**

    Both languages build the twelve specimens from one fill recipe and the reference
    carries the digest of what `jjs` actually built, so this is what says the two agree
    about the input before anything is claimed about the output.
    """
    seen = {}
    for r in REF:
        if r["specimen"] in ces.SPECIMENS and r["in_md5"] not in ("", "-"):
            seen.setdefault(r["specimen"], r["in_md5"])
    assert sorted(seen) == sorted(ces.SPECIMEN_ORDER)
    for name, theirs in sorted(seen.items()):
        assert ces.in_digest(name) == theirs, f"{name} is not the specimen ij1 measured"


_DRIVEN = {}


@pytest.fixture
def one_drive_per_row(monkeypatch):
    """Drive each reference row once for the two tier-1 tests that walk all of them.

    `ces.divergences` and `ces.refusals` both call `ces.pyfiji_row` on every row, so the
    546-row pass was paid twice (~22 s each, almost all of it in `image_statistics`).
    The whole returned dict is kept, so both walks still see the status, the note and
    every cell. Function-scoped and requested only by those two tests: the tier-2
    experiments plant faults in `ce.*` and must drive the real, patched code each time.
    """
    real = ces.pyfiji_row

    def memoised(row):
        key = tuple(sorted(row.items()))
        if key not in _DRIVEN:
            _DRIVEN[key] = real(row)
        return _DRIVEN[key]

    monkeypatch.setattr(ces, "pyfiji_row", memoised)


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group, one_drive_per_row):
    """One test per group over `RESULT_COLUMNS`, exactly the walk `--compare` makes."""
    bad = ces.divergences(rows_of(group))
    assert not bad, "\n".join(bad[:20])


def test_no_row_of_the_reference_is_refused_or_undriven(one_drive_per_row):
    """Every one of the 546 rows drives, and none comes back `REFUSED` or `NO DOOR`.

    The complement of the test above, and it is not implied by it: `divergences` skips a
    row PyFiji refuses rather than diffing it, so a refusal that swallowed a whole group
    would leave every remaining cell agreeing. This is what says the group was driven.
    """
    notes = ces.refusals(REF)
    assert not notes, dict(notes)


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """The row count, the groups, the per-group counts and the header.

    The numbers come off the committed file, and re-running `--measure` on a changed
    oracle is expected to move them — that is the point of pinning them rather than
    deriving them.
    """
    assert len(REF) == 546
    assert GROUPS == ["equalize", "minmax", "normalize", "normdirect", "selonly", "stack",
                      "stackstats", "statics", "stats", "stretch", "stretch2"]
    assert {r["outcome"] for r in REF} == {"OK"}
    assert len(ces.SPECIMEN_ORDER) == 12
    counts = {}
    for r in REF:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
    assert counts == {"equalize": 45, "minmax": 120, "normalize": 48, "normdirect": 90,
                      "selonly": 16, "stack": 24, "stackstats": 12, "statics": 1,
                      "stats": 34, "stretch": 120, "stretch2": 36}
    for column in ces.RESULT_COLUMNS:
        assert column in REF[0], f"the reference has lost the {column!r} column"
    # The `stats` group is 34 and not 36 because two of the three rectangles do not fit on
    # two of the specimens: `nan32` is 8 rows tall and `flat8` is 8x8, so the 4,3,8,6 box
    # is skipped there rather than clipped. `set_roi` would have clipped it silently and
    # the row would have measured a different rectangle from the one its cell names.
    assert len([r for r in REF if r["group"] == "stats" and r["roi"] == "4,3,8,6"]) == 10


def test_the_environment_table_records_the_run_as_preference_free():
    """`prefs.loaded false`, and the one preference that would have decided cells.

    `Analyzer`'s measurement word is `AREA+MEAN+MIN_MAX` = 19 in ij1's own default
    (`Analyzer.java:40`), and its `LIMIT` bit is what makes all three `StackStatistics`
    methods restrict themselves to a threshold. The reference records the word it measured
    and this joins it to PyFiji's own answer — so a divergence in either becomes a failure
    here rather than a silent difference in twelve `stackstats` rows.
    """
    env = ces.read_env()
    assert env["prefs.loaded"] == "false"
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["rows.threw"] == "0"
    assert env["rows"] == "546"
    assert env["rows.ok"] == "546"
    assert env["analyzer.measurements"] == "19"
    assert analyzer.get_measurements() == 19
    assert not analyzer.get_measurements() & measurements.LIMIT, (
        "the LIMIT arm of every StackStatistics method is unreachable from this default, "
        "which is why image_statistics refuses it by name rather than transcribing it")


# ---------------------------------------------------------------------------
# Tier 2 — experiments on the committed table
# ---------------------------------------------------------------------------

def _planted_scan(monkeypatch, threshold_of, strict=True):
    """`getMinAndMax` with one of its three rules replaced, and the other two intact.

    The whole method rather than a wrapper, because two of the three rules being tested are
    *inside* the loop and a wrapper can only reach the argument. Every line but the planted
    one is `:173-206` again — which is the cost of a plant that isolates one rule, and is
    why the three experiments below share this one function instead of spelling it apiece.
    """
    def patched(self, plane, saturated, stats):
        histogram = stats.histogram
        if stats.histogram16 is not None and plane.image_type == 1:
            histogram = stats.histogram16
        hsize = len(histogram)
        threshold = threshold_of(stats.pixel_count, saturated)
        maxindex = hsize - 1
        i, count = -1, 0
        while True:
            i += 1
            count += int(histogram[i])
            if (count > threshold if strict else count >= threshold) or i >= maxindex:
                break
        hmin = i
        i, count = hsize, 0
        while True:
            i -= 1
            count += int(histogram[i])
            if (count > threshold if strict else count >= threshold) or i <= 0:
                break
        return hmin, i

    monkeypatch.setattr(ce.ContrastEnhancer, "get_min_and_max", patched)


def _real_threshold(pixel_count, saturated):
    return int(pixel_count * saturated / 200.0) if saturated > 0.0 else 0


def test_the_plant_harness_reproduces_the_method_it_replaces(monkeypatch):
    """The control for the three experiments below, and it is not optional.

    `_planted_scan` re-spells `getMinAndMax`, so a mistake in the *harness* would move
    cells and be read as the rule being load-bearing. Planted with all three rules intact,
    it must move nothing — which is what makes the counts below attributable to the one
    rule each of them changes.
    """
    _planted_scan(monkeypatch, _real_threshold, strict=True)
    assert not ces.divergences(rows_of("minmax"))


def test_the_saturation_is_split_between_the_two_ends(monkeypatch):
    """`/200.0` and not `/100.0` (`:181`) — break it and count.

    The two-ended clip is the whole meaning of *"saturated pixels"*: 0.35% total, 0.175%
    at each end. A transcription that divided by 100 clips twice as much at both ends.

    **88 of the 240 `hmin`/`hmax` cells move** — the largest of the three, because the
    threshold doubles on every row with a non-zero saturated and most of the twelve
    specimens have a populated bin inside the wider clip. Over the whole reference it is
    200 cells; the scoped count is what this test pins and
    `docs/wayfinder/contrast-enhancer-rows.md` §4 has the command that derives both.
    """
    _planted_scan(monkeypatch,
                  lambda n, s: int(n * s / 100.0) if s > 0.0 else 0)
    assert len(ces.divergences(rows_of("minmax"))) == 88


def test_the_threshold_is_truncated_and_not_rounded(monkeypatch):
    """`(int)` and not `Math.round` (`:181`).

    768 pixels at 0.35% is 1.344, and truncation and rounding agree there — they part only
    where the fraction reaches a half, which is why this moves **29** cells where the
    divisor moves 88. It is the smallest of the three and the one a transcription is most
    likely to get wrong, because `(int)` on a positive double reads as a rounding to
    anybody who has not checked.
    """
    _planted_scan(monkeypatch,
                  lambda n, s: int(round(n * s / 200.0)) if s > 0.0 else 0)
    assert len(ces.divergences(rows_of("minmax"))) == 29


def test_the_scan_takes_strictly_more_than_the_threshold(monkeypatch):
    """`found = count>threshold` and not `>=` (`:191`, `:200`).

    `spike8` is built on this one: one pixel at grey 5 and two at grey 9 against a
    threshold of exactly 1, so the cumulative count after bin 5 is 1. Strictly-greater
    rejects it and `hmin` is 9; `>=` accepts it and `hmin` is 5.

    **8 of that specimen's 20 cells move**, which is the shape to expect: `>=` only differs
    where a cumulative count lands *exactly* on the threshold, so the rows where it does
    not are unmoved and the specimen was built to put one of them there. Over all twelve
    specimens it is 100 cells — a bigger number that says less, because most of it is the
    `threshold=0` rows where `>=` accepts an empty bin and stops the walk at index 0.
    """
    _planted_scan(monkeypatch, _real_threshold, strict=False)
    assert len(ces.divergences(rows_of("minmax", specimens=("spike8",)))) == 8


def test_a_float_histograms_bin_width_has_no_plus_one(monkeypatch):
    """`(histMax-histMin)/nBins` on a float and `+1` on every integer type.

    `FloatStatistics.java:89` against `ShortStatistics.java:94` and
    `StackStatistics.java:302`. One term, and it moves every float row's `binSize` and
    every range derived from one.
    """
    real = image_statistics._float_statistics

    # `*args`/`**kwargs` rather than the five names the first draft spelled:
    # [#569](https://github.com/aseeber/PyFiji/issues/569) added `hist_size`, `hist_min`
    # and `hist_max` to this function because `HistogramPlot.draw:69` passes a range, and a
    # mutation stub that names its parameters breaks on the signature rather than on the
    # mutation. The plant is one line and should survive the function growing arguments.
    def plus_one(*args, **kwargs):
        st = real(*args, **kwargs)
        st.bin_size = (st.hist_max - st.hist_min + 1) / st.n_bins
        return st

    monkeypatch.setattr(image_statistics, "_float_statistics", plus_one)
    moved = ces.divergences(rows_of("stats", specimens=("f32", "nan32", "stk32")))
    assert len(moved) == 8, (
        "eight cells over the eight float `stats` rows — one apiece, and it is `binsize` "
        "every time. `histmin`/`histmax`, `pixelcount` and the histogram are all computed "
        "before the term and none of them moves, which is what says this is one line and "
        "not a whole method")


def test_a_sixteen_bit_range_is_two_raw_indices(monkeypatch):
    """`:138-141`'s raw arm — the one place a range is not a bin edge.

    `histogram16!=null && ip instanceof ShortProcessor` throws the binning away. Break the
    second term and a 16-bit image's range becomes `histMin+h*binSize` over a `binSize`
    the raw indices were never scaled by, which is wrong by the whole of the bin width.
    """
    real = ce.ContrastEnhancer.stretch_histogram_stats

    def binned(self, plane, saturated, stats, rect=None, mask=None, imp=None):
        if stats.histogram16 is not None:
            stats.histogram16 = None          # the plant: lose the raw arm's first term
        return real(self, plane, saturated, stats, rect=rect, mask=mask, imp=imp)

    monkeypatch.setattr(ce.ContrastEnhancer, "stretch_histogram_stats", binned)
    moved = ces.divergences(rows_of("stretch", specimens=("narrow16", "wide16")))
    assert len(moved) == 10, (
        "ten of the twenty `stretch` rows of the two 16-bit specimens move a cell. Not "
        "twenty, because the rows where the guard at `:135` never fires — a saturated of "
        "100 or 200, where `hmax<hmin` — write no range at all and have nothing to be "
        "wrong about, which is the same guard `flat8` reaches from the other side")


def test_the_square_root_weighting_is_the_algorithm_and_the_h_less_than_two_guard_is_not(
        monkeypatch):
    """Two experiments in one, and **the second comes back zero**.

    `getWeightedValue` (`:332-336`) is
    `if (h<2 || classicEqualization) return h; return sqrt(h)`. The square root is the
    algorithm — the class's own javadoc says so (`:290-299`) — and breaking it moves every
    equalised pixel. The `h<2` guard is *not* a rule: `sqrt(0)` is 0.0 and `sqrt(1)` is
    1.0, so the guard and the square root agree on every value it protects, and removing
    it moves **nothing**.

    That is worth having precisely because it comes back zero. `image_statistics`'
    `_get_mode_from_bins` is unreachable on this option word and would also move nothing;
    the difference is that this one *looks* load-bearing, sits on the hot path, and is the
    kind of line a reader would defend.
    """
    _real = ce.ContrastEnhancer._weighted_values

    def no_guard(self, histogram, top):
        h = np.asarray(histogram)[:top + 1].astype(np.float64)
        return h if self.classic_equalization else np.sqrt(h)

    monkeypatch.setattr(ce.ContrastEnhancer, "_weighted_values", no_guard)
    assert not ces.divergences(rows_of("equalize")), (
        "the h<2 guard protects only 0 and 1, and the square root fixes both")

    def no_sqrt(self, histogram, top):
        return np.asarray(histogram)[:top + 1].astype(np.float64)

    monkeypatch.setattr(ce.ContrastEnhancer, "_weighted_values", no_sqrt)
    moved = ces.divergences(rows_of("equalize", specimens=("bimodal8", "spike8", "rgb")))
    assert len(moved) == 8, (
        "eight cells over the three specimens whose histogram has a bin above 1 — the "
        "pixels and, where the door reports one, the stack digest. The `classic` rows are "
        "unmoved by construction: that arm *is* the plant. Over all twelve specimens it is "
        "24 cells")


def test_set_process_stack_also_turns_normalisation_on(monkeypatch):
    """`:351-354` writes two fields and only one of them is in its name.

    The reference reads `normalize` back off the instance after the setter (`nflag`), so
    dropping the second write is visible before any pixel moves — and then it moves the
    pixels too, because the row stops normalising.
    """
    def one_field(self, process_stack):
        self.process_stack = process_stack

    monkeypatch.setattr(ce.ContrastEnhancer, "set_process_stack", one_field)
    moved = ces.divergences(rows_of("stack", doors=("stretchHistogram",)))
    assert len(moved) == 24, (
        "twenty-four cells over the eight `processStack` rows of the four specimens: the "
        "`nflag` cell on each, and then the pixels, the stack digest and the range, "
        "because without the second write the row stretches a display range where ij1 "
        "rewrote the pixels")


# ---------------------------------------------------------------------------
# Tier 3 — the named absences
# ---------------------------------------------------------------------------

def test_equalize_notices_on_a_thirty_two_bit_image_and_on_no_other_type(capsys):
    """`:253-256`, the one arm that would have put a window on somebody's desktop.

    **It used to refuse and the refusal named the wrong thing.** The old sentence here was
    *"`IJ.showMessage` is a raw modal `java.awt.Dialog` and PyFiji has no stand-in, so the arm
    refuses by naming the message box"* — a ruling about `ij.gui.MessageDialog` applied to a
    method that has an `ij==null` arm. `IJ.java:816-817` is `System.out.println(msg)`, so
    [#509](https://github.com/aseeber/PyFiji/issues/509) transcribed the arm and this test now
    grades the line it writes.

    **The refusal was on one pixel type**, which is why it was a raise at the site and not an
    entry in `MENU_GAPS` — and that choice is what made the landing free: there was no
    declaration to move. The row ran on the other three before and runs on all four now.

    And the processor door has no such guard (`:300-302`), so a 32-bit plane handed
    straight to `equalize_ip` is *inert* rather than noticed — the table is built and
    `FloatProcessor.applyTable` is an empty body.
    """
    from pyfiji.ij1 import image_plus

    thirty_two = image_plus.ImagePlus.from_array("f", ces.build("f32")[0])
    before = np.array(thirty_two.processor().pixels, copy=True)
    ce.ContrastEnhancer().equalize(thirty_two)
    assert capsys.readouterr().out == ce.MESSAGE_32_BIT + "\n"
    assert ce.MESSAGE_TITLE not in ce.MESSAGE_32_BIT, "IJ.java:817 prints msg alone"
    assert np.array_equal(thirty_two.processor().pixels, before), (
        ":255's return — the notice is followed by nothing, which is the half of this arm "
        "a raise could not distinguish from a notice that carried on")

    for name in ("spike8", "narrow16", "rgb"):
        imp = image_plus.ImagePlus.from_array(name, ces.build(name)[0])
        ce.ContrastEnhancer().equalize(imp)      # no notice on the other three types
    assert capsys.readouterr().out == "", "the guard is on 32-bit and on nothing else"

    before = np.array(ces.build("f32")[0], copy=True)
    plane = ce.ContrastEnhancer().equalize_ip(ces._plane_of("f32"))
    assert np.array_equal(plane.pixels, before), (
        "equalize(ImageProcessor) has no bit-depth guard and FloatProcessor.applyTable is "
        "an empty body, so the whole call is inert rather than refused")


def test_the_alt_key_arm_is_unreachable_from_a_gesture_and_measured_anyway():
    """`classicEqualization = IJ.altKeyDown()` (`:257`), and `IJ.alt_key_down` is `False`.

    So no PyFiji click can take the classic arm, and the reference drives it by reflection
    instead — `edm.set_output_type`'s arrangement for the three arms no built row reaches.
    This asserts both halves: that a click cannot get there, and that the arm is right
    when something else does.
    """
    from pyfiji.ij1.ij import IJ

    assert IJ.alt_key_down() is False
    enhancer = ce.ContrastEnhancer()
    assert enhancer.classic_equalization is False
    classic = [r for r in REF if r["group"] == "equalize" and r["flags"] == "classic"]
    assert len(classic) == 12, "one per specimen, and none of them a click"
    assert not ces.divergences(classic)


def test_the_statistics_options_refuse_on_the_word_and_not_on_the_class():
    """`image_statistics`' header, asserted: the missing bits are a method apiece.

    `MIN_MAX`, `MODE` and `CENTROID` are implemented and everything else refuses by name.
    The refusal is on the *option word*, so `Analyze ▸ Measure` will pay for `fitEllipse` and
    its siblings when it arrives and this row pays for none of them.

    **`CENTROID` moved from the refusing side to the implemented one with
    [#518](https://github.com/aseeber/PyFiji/issues/518)** and is asserted in *both*
    directions here, because the thing worth defending is the shape rather than either list:
    a bit that is implemented answers, and the seven that are not still share one sentence.
    `Image ▸ Overlay ▸ Measure Overlay` is what bought it, for one guard
    (`OverlayCommands.java:83`).

    `a processor-level threshold` is still the `LIMIT` sentence's opening words and is **no
    longer a `command_survey.MECHANISM_NAMES` entry** — #518 retired that too, from
    `ij.plugin.filter.ImageMath`'s side, where the latch at `ImageMath.java:179` made the
    read a read of the image's threshold. The wording here is unchanged and is right about a
    bare `Plane`, which is this function's subject: `image_statistics.NOT_TRANSCRIBED`'s own
    note on `_limit_to_threshold` is where the two sides are reconciled.
    """
    plane = ces._plane_of("spike8")
    assert image_statistics.get_statistics(plane, measurements.MIN_MAX).pixel_count == 768
    assert image_statistics.get_statistics(
        plane, measurements.MIN_MAX | measurements.MODE).mode == 200
    # 8x8 spike8 is 32x24 (768 px), so the whole-plane centroid is ((0+31)/2)+0.5 = 16.0 and
    # ((0+23)/2)+0.5 = 12.0 — the box's centre, which is what the base and byte overrides
    # both compute when no threshold narrows them.
    centred = image_statistics.get_statistics(plane, measurements.CENTROID)
    assert (centred.x_centroid, centred.y_centroid) == (16.0, 12.0)
    # Batch 7 (B7-2) wired LIMIT via optional threshold and retired NOT_TRANSCRIBED["limit"].
    assert "limit" not in image_statistics.NOT_TRANSCRIBED
    assert image_statistics.IMPLEMENTED & measurements.LIMIT
    assert image_statistics.get_statistics(
        plane, measurements.MIN_MAX | measurements.LIMIT).pixel_count == 768
    assert "options" not in image_statistics.NOT_TRANSCRIBED
    for bit in (measurements.ELLIPSE, measurements.MEDIAN,
                measurements.CENTER_OF_MASS, measurements.AREA_FRACTION):
        assert image_statistics.IMPLEMENTED & bit
        st = image_statistics.get_statistics(plane, measurements.MIN_MAX | bit)
        assert st.pixel_count == 768
    # **The calibration clause was `cal=object()` until
    # [#409](https://github.com/aseeber/PyFiji/issues/409), and a sentinel was enough
    # because the guard was `cal is not None`.** It is the table now, not the object:
    # `ByteStatistics.java:33-35` branches on `cal.getCTable()`, which `makeCTable` leaves
    # null for every image that is not *density* calibrated. So the pair below is the
    # narrowing, and the second half is the half that used to be red — a spatially
    # calibrated image takes the raw arm in ij1 and now takes it here.
    dense = calibration.Calibration()
    dense.bit_depth = 8
    dense.set_function(calibration.STRAIGHT_LINE, [0.0, 2.0], "gray value")
    # Density calibration (`cal.getCTable()`) is now transcribed in `image_statistics`.
    dense_stats = image_statistics.get_statistics(plane, measurements.MIN_MAX, cal=dense)
    assert dense_stats.pixel_count == 768
    assert dense_stats.max == pytest.approx(2.0 * float(plane.pixels.max()))

    spatial = calibration.Calibration()
    spatial.bit_depth = 8
    spatial.pixel_width = spatial.pixel_height = 0.25
    spatial.unit = "micron"
    assert spatial.c_table() is None
    stats = image_statistics.get_statistics(plane, measurements.MIN_MAX, cal=spatial)
    assert stats.pixel_count == 768
    # `setup:183-184` — `roiWidth = rw*pw`, so the *scaled* extent and not the raw one.
    assert stats.roi_width == pytest.approx(plane.width * 0.25)
    assert stats.roi_height == pytest.approx(plane.height * 0.25)


def test_the_row_runs_end_to_end_through_run_and_not_only_through_its_methods():
    """`run(String)` (`:20-41`), the entry point **no reference row drives.**

    Every one of the 546 cells above enters through a public method, because that is what an
    oracle under `jjs` can call without a `WindowManager` or a dialog. So `run` itself —
    `IJ.getImage()`, `trimProcessor`, `showDialog`, the `Undo` fork, the dispatch and the
    post-hoc `setMinAndMax` — is the one part of this class a green `--compare` says nothing
    about, and `command_survey` would file the row as `runs` on its registration alone. This
    is the test that makes the classification true.

    Driven through the **macro arm**, which is what `IJ.run(label, options)` takes: with
    `IJ.is_macro()` true `showDialog` reads its answers out of the options string and shows
    no dialog (`:44`, `:47`), so the row completes on a bounded thread with no widget. That
    is one of the two arms `docs/wayfinder/the-macro-fork.md` is about, and it is the arm a
    test can drive; the other one needs the screen.

    Three observables, one per branch `run` decides:

      * `saturated=5` on `spike8` puts the display range at 40..200, which is `getMinAndMax`
        reached through the dialog rather than through the method.
      * `equalize` takes the other fork at `:32-33` and moves the **pixels**.
      * `normalize` reaches `:36-39`'s `ip.maxValue()`, whose float arm is the literal 1.0 —
        the one reader `image_processor.max_value` gained in #358.
    """
    from pyfiji.ij1 import image_plus, macro, undo
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    recorded: list[int] = []

    def driven(name, options):
        imp = image_plus.ImagePlus.from_array(name, ces.build(name)[0])
        WindowManager.add_image(imp)
        # **`add_image` is not enough and that is the second thing this test found.**
        # `IJ.get_image()` reads `WindowManager.current_image`, which `add_image` does not
        # set — `setCurrentWindow` does (`window_manager.py:86`), and in ij1 an
        # `ImageWindow`'s constructor is what calls it. Without this line `run` returns at
        # its first statement and every assertion below passes vacuously against an
        # untouched image. It goes *before* the run because `set_current_image` calls
        # `Undo.reset()` (`WindowManager.java:48`), which would otherwise discard the slot
        # this test reads back.
        WindowManager.set_current_image(imp)
        try:
            IJ.set_macro_running(True)
            macro.set_options(options)
            ce.ContrastEnhancer().run("")
            # Read the undo slot **inside** the try: `remove_image` below reaches
            # `set_current_image(None)`, whose first statement is `Undo.reset()`, so a
            # reading taken after the cleanup is always `NOTHING` and would have made the
            # assertion below a tautology in the wrong direction.
            recorded.append(undo.Undo.what)
            return imp
        finally:
            macro.set_options(None)
            IJ.set_macro_running(False)
            for open_image in list(WindowManager.images):
                WindowManager.remove_image(open_image)

    stretched = driven("spike8", "saturated=5")
    assert stretched.display_range() == (40.0, 200.0), (
        "the same window the `stretch` group measures at sat=5, reached through showDialog")
    # `stackSize == 1`, so `:28-29` takes the `Undo.setup(TRANSFORM, imp)` arm rather than
    # `Undo.reset()` — which is the fork `command-effects.tsv:266`'s `undo=1>0` records from
    # the other side, both of its specimens being stacks.
    assert recorded == [undo.TRANSFORM]

    before = np.array(ces.build("bimodal8")[0], copy=True)
    equalised = driven("bimodal8", "equalize")
    assert not np.array_equal(equalised.plane(), before), (
        "`equalize` is the other fork at `:32-33`, and it moves pixels where a stretch does "
        "not")

    normalised = driven("f32", "saturated=0.35 normalize")
    assert normalised.display_range() == (0.0, 1.0), (
        "`:36-39`'s second argument is `ip.getBitDepth()==32?1.0:ip.maxValue()`, and 1.0 is "
        "the float arm — the range after `normalizeFloat` has mapped the plane into 0..1")


def _real(text):
    """ij1's own measured advances at `Dialog 12`, the font a `GenericDialog` has.

    `test_printer.real`, for its reason: the closest thing to the geometry a click would
    get without a toolkit installed. The crude 7-px-per-character stand-in and the
    zero-width one are the other two the suite uses, and this test needs all three because
    **the verdict moves with the measurer.**
    """
    from pyfiji.ij1 import fonts

    return fonts.java_string_bounds_width(text, 12)


def _crude(text):
    """7 px per character — `test_fft.crude`, for its reason."""
    return 7 * len(text)


def _zero(_text):
    """0 px for every string."""
    return 0


def _shown(monkeypatch, name, area_roi, measure=_real):
    """Drive `showDialog` down the **widget** path and hand back the dialog it built.

    A `show_listener` standing in for the human, the way `tests/test_concatenator.py` does,
    and `measurer` as a **factory** — `layout` calls `measurer()` to get the `measure(text)`
    the cells are passed to. `conftest._no_dialog_globals` clears both afterwards.
    """
    from pyfiji.ij1 import generic_dialog, image_plus, roi
    from pyfiji.ij1.window_manager import WindowManager

    seen: list = []
    monkeypatch.setattr(generic_dialog, "show_listener", seen.append)
    monkeypatch.setattr(generic_dialog, "measurer", lambda: measure)
    imp = image_plus.ImagePlus.from_array(name, ces.build(name))
    if area_roi:
        imp.roi = roi.Roi(4, 3, 8, 6)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    try:
        ok = ce.ContrastEnhancer()
        ok.stack_size = imp.stack_size()
        assert ok.show_dialog(imp) is True
        return seen[-1]
    finally:
        for open_image in list(WindowManager.images):
            WindowManager.remove_image(open_image)


def test_the_dialogs_widgets_and_its_readers_agree_on_every_branch(monkeypatch):
    """`showDialog` (`:43-98`), and this is the failure mode its docstring names.

    The dialog is conditional in **three** places — `Normalize` needs
    `bitDepth!=24 && !composite` (`:59`), the *Update all* checkbox needs an area roi
    (`:61`), and the two stack checkboxes need `stackSize>1` (`:66`) — and each condition
    removes a `getNext*` **reader** as well as a widget (`:76-88`). So the read order is the
    same set of branches written a second time, and getting one wrong shifts every later
    read by one field. Under a macro that is invisible, because `generic_dialog` reads by
    label; under a click it is silent and wrong.

    Counts and not values: the 546 cells cover the values, and what a branch can break is
    which widgets exist.
    """
    def widgets(name, area_roi):
        gd = _shown(monkeypatch, name, area_roi)
        return len(gd.number_field), len(gd.checkbox)

    # `spike8` is one slice, 8-bit, no roi: `Saturated pixels:` + `Normalize` + `Equalize`.
    assert widgets("spike8", False) == (1, 2)
    # `stk8` is three slices, so `Process_all 3 slices` and `Use stack histogram` join them.
    assert widgets("stk8", False) == (1, 4)
    # `rgb` is 24-bit, so `Normalize` is **absent** and its reader is skipped — `:76-79`
    # writes `normalize = False` instead of reading a checkbox that is not there.
    assert widgets("rgb", False) == (1, 1)
    # ...and an area roi adds one checkbox whose *label* depends on the depth (`:62`), so
    # 24-bit is the branch where the roi widget appears and the normalize widget does not.
    assert widgets("rgb", True) == (1, 2)
    labels = [c.text for c in _shown(monkeypatch, "rgb", True).cells
              if getattr(c, "text", None)]
    assert any("Update entire image" in text for text in labels), (
        "24-bit takes `:62`'s then arm; every other branch takes its else")


def test_an_area_selection_overflows_the_dialog_on_the_only_font_pyfiji_can_draw(
        monkeypatch):
    """**The row runs, except with an area selection on anything but an RGB image.**

    `:61-64` adds one checkbox whose label the bit depth chooses:

        String label = bitDepth==24?"Update entire image":"Update all when normalizing";

    and the second one does not fit. On ij1's own advances at `Dialog 12` the checkbox
    wants **195 px** where the dialog's two columns give **178 px**, so `layout` raises
    `GridBagLayout's column-growth pass` — [#324](https://github.com/aseeber/PyFiji/issues/324)'s
    mechanism, already declared in `command_survey.MECHANISM_NAMES`, and the third dialog
    to reach it after `ij.gui.RoiDefaultsDialog`'s
    ([#302](https://github.com/aseeber/PyFiji/issues/302)) and
    `ij.plugin.filter.Printer`'s ([#308](https://github.com/aseeber/PyFiji/issues/308)).

    So the row **costs no new mechanism name** and its classification is honest: it runs on
    the arm ADR 0014's reference measured (`command-effects.tsv:266`, `OK` on both
    specimens) and refuses by an already-named mechanism on an arm a selection reaches.
    That is `rank_filters`' arrangement and `printer`'s — a row that runs where a click
    usually lands and refuses by name where it does not.

    **17 px, which is `Printer`'s margin exactly** — its `Center on page` wants 124 px
    against 107 px given. Two dialogs, two different fonts' worth of text, the same
    shortfall; each input is pinned rather than the difference, for `test_printer`'s reason.

    **And it refuses under every measurer**, which is `Printer`'s stronger shape rather
    than `Profiler`'s: real is 195 against 178, the crude 7-px stand-in is 228 against 206,
    and the zero-width one refuses *earlier* — on the `%` units panel beside `Saturated
    pixels:`, before the checkbox is reached. So the third measurer cannot be used to ask
    this question at all, and that is the reading it contributes: a zero-width font makes
    the first column vanish, so **every** two-column span overflows and the cell the
    complaint names stops being evidence about which cell is the problem.
    """

    fits = _shown(monkeypatch, "rgb", True)
    assert fits.layout(_real) == (178.0, 130)
    box = {c.text: c for c in fits.cells if c.kind == "Checkbox"}
    assert round(box["Update entire image"].preferred_size(_real)[0]) + 20 <= 178, (
        "`addCheckbox`'s own 20 px left inset (`GenericDialog.java:534`) is part of the "
        "need, so it is pinned beside the advance rather than folded into it")

    # The same dialog with the longer label, which is every depth but 24.
    from pyfiji.ij1 import generic_dialog, image_plus, roi
    from pyfiji.ij1.window_manager import WindowManager

    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    monkeypatch.setattr(generic_dialog, "measurer", lambda: _real)
    imp = image_plus.ImagePlus.from_array("spike8", ces.build("spike8"))
    imp.roi = roi.Roi(4, 3, 8, 6)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    try:
        with pytest.raises(NotTranscribed,
                           match=r"Checkbox .* needs 195\.0px where they give 178\.0px"):
            ce.ContrastEnhancer().show_dialog(imp)
        # The crude measurer gives the columns 206 px and the checkbox wants 228, so the
        # same cell overflows by 22 — a different margin, the same verdict.
        monkeypatch.setattr(generic_dialog, "measurer", lambda: _crude)
        with pytest.raises(NotTranscribed,
                           match=r"Checkbox .* needs 228px where they give 206px"):
            ce.ContrastEnhancer().show_dialog(imp)
        # The zero-width one refuses on a **different cell**, the `%` units panel beside
        # `Saturated pixels:`, before the checkbox is reached — so it agrees about the
        # verdict and says nothing about the cause.
        monkeypatch.setattr(generic_dialog, "measurer", lambda: _zero)
        with pytest.raises(NotTranscribed, match=r"a Panel spanning 2 columns"):
            ce.ContrastEnhancer().show_dialog(imp)
    finally:
        for open_image in list(WindowManager.images):
            WindowManager.remove_image(open_image)


def test_the_row_is_registered_and_the_restretch_it_unblocked_is_no_longer_a_refusal():
    """The row's own registration, and the second-order win #358 bought.

    `Process ▸ Enhance Contrast...` is `executer.COMMANDS`' entry for this class, and
    `rank_filters.NOT_TRANSCRIBED` no longer carries the `stretch` key that used to make
    `Variance...` and `Top Hat...` refuse after doing their work.
    """
    factory, argument = executer.COMMANDS["Enhance Contrast..."]
    assert factory is ce.ContrastEnhancer
    assert argument == ""
    assert executer.is_built(factory, "Enhance Contrast...")
    assert ce.BUILT_LABELS == ("Enhance Contrast...",)

    assert "stretch" not in rank_filters.NOT_TRANSCRIBED
    # ~~`["outliers"]`~~ — that entry retired at
    # [#556](https://github.com/aseeber/PyFiji/issues/556) and the dict is **empty**, which
    # keeps this assertion saying what it was written to say: #358's entry is gone and the
    # tombstone pair is a comment rather than a live sentence. `rank_filters` is the first
    # module in the tree to empty a `NOT_TRANSCRIBED` and keep it.
    assert sorted(rank_filters.NOT_TRANSCRIBED) == []
    assert "Enhance Contrast..." not in getattr(ce, "MENU_GAPS", {})
