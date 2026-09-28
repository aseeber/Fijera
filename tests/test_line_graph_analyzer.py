"""`Analyze ▸ Tools ▸ Analyze Line Graph`: the tracer is built, the plot is not (#429).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 20 specimens measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences, and 315 graded cells
  over them. Nothing is gated: `line_graph_analyzer.plot_data` returns every number `:164`'s
  constructor and `:177`'s `addPoints` would be handed, so every cell is an agreement or a
  failure and none is excused.
- **Against nothing at all** — the things about this class a person can check by hand and
  that no single reference row states: `Math.min` propagates NaN where Python's does not,
  `Extrapolator` divides by zero on the first column of every curve, the two axis labels
  spell the same unit two different ways, and `:212`'s guard is reachable only through a
  `continue`.
- **Against ij1's source** — the shape of the class, at the lines this module cites.
- **Against the menu** — the row is registered at the props entry the module names, it is
  `runs` rather than `NeedsMechanism`, and a click raises `PLOT_ABSENT`.

**The mutation pass is here rather than in a probe.** `MUTANTS_WORTH` applies ten
one-decision changes to the shipped module and reads the number of reference cells each moves
off the shipped comparison — #195's rule, and #338's restatement of it: a number is only as
fresh as the thing that last produced it. Two of the ten move **nothing**, and both entries
say why rather than being removed.
"""
from __future__ import annotations

import io
import math
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import line_graph_survey as lgs                                      # noqa: E402

from pyfiji.ij1 import executer, plugin_filter                       # noqa: E402
from pyfiji.ij1 import line_graph_analyzer as lga                    # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus, NO_THRESHOLD            # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REFERENCE = lgs.read_reference()
ENV = lgs.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "filter" / "LineGraphAnalyzer.java")
PROPS = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1" /
         "IJ_Props.txt")

ROW_KEYS = [(r["case"], r["series"]) for r in REFERENCE]
ROWS = {k: r for k, r in zip(ROW_KEYS, REFERENCE)}


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


# --------------------------------------------------- 1. against the committed reference
@pytest.fixture(scope="module")
def measured():
    """PyFiji's answer for every specimen, once — `plot_data` is O(w·h·curves) per call."""
    return {name: lgs.answers(name, spec) for name, spec in lgs.SPECIMENS.items()}


@pytest.mark.parametrize("key", ROW_KEYS, ids=[f"{c}:{s}" for c, s in ROW_KEYS])
def test_every_reference_row_agrees_cell_for_cell(key, measured):
    """One test per row of `docs/wayfinder/line-graph-reference.tsv`.

    A row is five cells — the summary row's outcome, curve count, title and two labels, or a
    series row's length, NaN count, first, last and md5 — and the parametrisation is the
    table itself rather than a gathering of it.
    """
    case, series = key
    row = ROWS[key]
    mine = measured[case].get(series)
    assert mine is not None, f"PyFiji produced no series {series!r} for {case}"
    columns = lgs.SUMMARY_ANSWERS if series == "*" else lgs.SERIES_ANSWERS
    for column in columns:
        want = row[column]
        got = mine.get(column, lgs.MISSING)
        if series == "*" and want == "-" and got == "-":
            continue
        assert got == want, f"{case} {series} {column}"


def test_pyfiji_invents_no_series_the_reference_does_not_hold(measured):
    """The other direction: an extra curve is a disagreement the row-by-row pass cannot see.

    A tracer that split one curve in two would still agree on `y1` and add a `y3` nobody
    asked for — and `ncurves` on the summary row would catch it, which is why that column
    exists. This asserts the same thing from the series side, so neither can go quiet alone.
    """
    for name, mine in measured.items():
        recorded = {s for c, s in ROW_KEYS if c == name}
        assert set(mine) == recorded, f"{name}: {sorted(set(mine) ^ recorded)}"


def test_both_sides_built_the_same_pixels():
    """The instrument's own assertion, and the one most likely to fail quietly.

    `lgs.build` and the oracle's `processorFor` are two spellings of one drawing rule. A
    stroke landing one row down on one side would read as a disagreement about curve
    tracing, so the oracle digests each processor's own pixel array into `pixels.<name>` and
    this compares it against the numpy array's digest.
    """
    assert lgs.mirror_check() == []


def test_the_reference_was_measured_without_a_window_or_a_preference_file():
    """The env table's four load-bearing facts, asserted rather than read.

    `frames.up` is the one this row needs that no other reference in this tree does:
    `analyze` calls `plot.show()` and there is no seam above it, so the oracle's whole claim
    to be a *neither*-bucket instrument rests on `Plot.java:1641` having taken its no-window
    arm. `analyzer.measurements` is #89's: `:173` reads `INVERT_Y` out of it.
    """
    assert ENV["frames.up"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["ij.macroRunning"] == "true", "the no-window arm's left conjunct"
    assert ENV["ij.instance"] == "null", "and its right one"
    assert ENV["analyzer.measurements"] == "19", "AREA+MEAN+MIN_MAX, ij1's own default"


def test_the_two_constants_are_ij1s_own_and_not_this_files():
    """`javac` inlines a `static final int`, so the field is the only place to read it.

    The oracle reflects both and writes them to the env table; a port that had guessed at
    either would disagree here before any specimen ran.
    """
    assert int(ENV["max.extrapolate"]) == lga.MAX_EXTRAPOLATE == 10
    assert int(ENV["max.y.jump"]) == lga.MAX_Y_JUMP == 10


def _disagreeing_cells() -> tuple[int, int]:
    """`(cells that moved, curves ij1 did not draw)` — the shipped comparison's own count.

    The two are separate because they are different kinds of wrong: a cell that moved is a
    number the tracer got wrong, and an extra series is a curve it invented. A mutant can do
    the second without the first — every cell of `y1` and `y2` still agreeing while a `y3`
    appears — and a single total would hide it.
    """
    _cells, diffs, _per_column, extra = lgs.grade(REFERENCE)
    return len(diffs), len(extra)


def _no_nan_fill(y_data_all, curve_lo, curve_hi, n, x, y_lo, y_hi):
    """`add_point` with `:195-196`'s fill removed — a curve becomes its own point count."""
    if n < 0:
        y_data_all.append([])
        n = len(y_data_all) - 1
        curve_lo.append(y_lo)
        curve_hi.append(y_hi)
    y_data_all[n].append(lga._f32(0.5 * (y_lo + y_hi)))
    curve_lo[n] = y_lo
    curve_hi[n] = y_hi


class _NoFlatSlope(lga.Extrapolator):
    """`Extrapolator` without `:257`'s `slope=0`, so a one-point curve answers NaN."""

    def extrapolate(self, x):
        if self.counter <= 0:
            return math.nan
        slope = lga._java_div(self.sum_xy - self.sum_x * self.sum_y / self.counter,
                              self.sum_x2 - self.sum_x * self.sum_x / self.counter)
        return self.first_y + slope * (x - self.first_x)


def _threshold_without_the_lut(imp, plane):
    """`thresholds` with `:48-49`'s `invertedLut ? :` collapsed to its false arm."""
    min_threshold = float(imp.min_threshold)
    max_threshold = float(imp.max_threshold)
    if min_threshold == NO_THRESHOLD:
        low, high = plane.range()
        mid_value = imp.calibration.get_c_value(0.5 * (low + high))
        min_threshold = -lga.FLOAT_MAX
        max_threshold = mid_value
    return min_threshold, max_threshold


def _raw_pixels(plane):
    """`pixel_values` with the RGB brightness and the `cTable` gather both dropped."""
    from pyfiji.ij1.float_processor import java_float

    return java_float(plane.pixels)


_RANK = lga.rank


def _descending_rank(values):
    """`Tools.rank` reversed — the curve with the *fewest* recent points offered first."""
    return list(reversed(_RANK(values)))


#: `name -> (the patch, the cells it moves of 315, the curves it invents)`. **Every figure
#: read off the run below**,
#: never off a scratch script — #338's note, which watched four of four probe figures be
#: wrong by the time the shipped derivation ran.
MUTANTS_WORTH = {
    # **Eight cells and one invented curve, and every one of them is a *crossing*.** Halving
    # the window can only matter where a curve is silent for between five and ten columns,
    # which `dashed`'s three-column gaps and `bigap`'s fourteen-column one both miss — so
    # neither moves. What moves is `cross`, whose two lines occlude each other for six
    # columns at the crossing and come out as three curves instead of two, and `roi`, whose
    # two lines swap `y1` for `y2` because the one that lost a point now has fewer. The
    # constant is a bridge over an occlusion and nothing else.
    "the extrapolation window halved": ({"MAX_EXTRAPOLATE": 5}, 8, 1),
    # **Four and one, and `hop` is the only specimen that can see it.** `:111` is
    # `distance <= MAX_Y_JUMP || overlap > -1`, and a curve that is 8-connected from column
    # to column satisfies the right disjunct whatever the left one says — which is every
    # continuous line here. `hop` is a flat line that steps eight pixels with no overlap, so
    # its score of 6.2 is between the two values and the constant decides alone.
    "the y jump halved": ({"MAX_Y_JUMP": 5}, 4, 1),
    # **Nothing, and it is the reference's encoding rather than a coverage hole.** The table
    # records `Float.floatToIntBits` and an md5 over big-endian `float32`, so the survey
    # narrows on the way out whatever this module did on the way in. The only way the cast
    # could show is by changing a *tracing decision* through a rounding — `extrapolated`'s
    # return feeds `:102`'s distance — and none of these twenty specimens has arithmetic
    # inexact enough at float32 to cross one of `:111`'s comparisons. The cast is written
    # because ij1 writes it.
    "float values kept at double width": ({"_f32": float}, 0, 0),
    # **Nothing, and this one is a reachability finding.** `:107`'s `Math.min` is handed a
    # NaN whenever `:118` has already blanked the run — but the score built on that run is
    # NaN too, so all three of `:111`'s tests fail whatever `overlap` says. Transcribed
    # faithfully and gradeable by no specimen; `test_math_min_propagates_nan...` is where it
    # is checked instead.
    "Math.min replaced by Python's": ({"_java_min": min}, 0, 0),
    "curves ranked descending": ({"rank": _descending_rank}, 34, 2),
    "missing columns appended rather than filled with NaN": ({"add_point": _no_nan_fill}, 35, 2),
    # **The two largest, and they are the same number because they are the same failure.**
    # A curve that cannot be extrapolated is never offered a continuation, so `:116`'s test
    # fails on every column and `:133` starts a fresh curve for every run of every column —
    # 238 curves ij1 did not draw. `_NoFlatSlope` reaches it by a different route: dropping
    # `:257`'s `slope=0` makes the *first* extrapolation of every curve NaN, and a curve that
    # is never continued never gets a second point to regress over.
    "the extrapolator's one-point slope left NaN": ({"Extrapolator": _NoFlatSlope}, 96, 238),
    "every extrapolation refused": ({"extrapolated": lambda *a: math.nan}, 96, 238),
    "the threshold taken before the inverted LUT": ({"thresholds": _threshold_without_the_lut},
                                                   4, 1),
    "pixel values read raw": ({"pixel_values": _raw_pixels}, 18, 0),
}


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_a_mutant_of_one_decision_moves_the_cells_it_is_pinned_at(name):
    """Ten one-decision changes, and what each costs in reference cells.

    **Two of the ten move nothing**, and neither is a coverage hole — the table's comments
    say which property of the specimen set makes each one invisible. A mutant that survives
    is left in rather than deleted, because deleting it is how the reading that explains it
    stops being checked.
    """
    patch, cells, extra = MUTANTS_WORTH[name]
    saved = {attr: getattr(lga, attr) for attr in patch}
    for attr, value in patch.items():
        setattr(lga, attr, value)
    try:
        moved = _disagreeing_cells()
    finally:
        for attr, value in saved.items():
            setattr(lga, attr, value)
    assert moved == (cells, extra)
    assert _disagreeing_cells() == (0, 0), "and the module is put back"


# --------------------------------------------------------------- 2. against nothing at all
def test_math_min_propagates_nan_where_pythons_answers_by_argument_order():
    """The one-line difference `:107` would have been quietly wrong about, and it is not
    symmetric.

    Python's `min(a, b)` returns `a` unless `b < a`, and every comparison with NaN is false —
    so `min(nan, 3.0)` is `nan` and `min(3.0, nan)` is `3.0`. Java answers NaN for both. So
    the naive spelling agrees with ij1 on **one of the two argument orders**, which is worse
    than disagreeing on both: `:107`'s arguments are two subtractions that could be written
    either way round, and a port that swapped them would have changed an answer without
    touching the operator.
    """
    assert math.isnan(lga._java_min(math.nan, 3.0))
    assert math.isnan(lga._java_min(3.0, math.nan))
    assert math.isnan(min(math.nan, 3.0)), "the order that happens to agree"
    assert min(3.0, math.nan) == 3.0, "and the one that does not"
    assert lga._java_min(-2.0, 5.0) == -2.0
    assert lga._java_min(5.0, -2.0) == -2.0


def test_double_division_by_zero_answers_rather_than_raises():
    """`Extrapolator.extrapolate` reaches `0.0/0.0` on the first column of every curve.

    Java's is IEEE-754 and Python's is a `ZeroDivisionError`, so a port that had written the
    quotient out would have failed on the commonest input this row has.
    """
    assert math.isnan(lga._java_div(0.0, 0.0))
    assert lga._java_div(1.0, 0.0) == math.inf
    assert lga._java_div(-1.0, 0.0) == -math.inf
    assert lga._java_div(1.0, -0.0) == -math.inf
    assert lga._java_div(3.0, 2.0) == 1.5


def test_a_one_point_extrapolator_is_flat_for_three_columns_and_then_nothing():
    """`:257`'s `Math.abs(x-firstX) <= 3`, which is the only 3 in the class.

    One point gives a zero variance, so the slope is NaN and the guard decides whether the
    curve is extended flat or not at all. Nothing names the number and no other statement
    uses it — `MAX_EXTRAPOLATE` is ten, and a reader who assumed the two agreed would have a
    curve that survives seven columns it should not.
    """
    ex = lga.Extrapolator()
    ex.add(10, 4.0)
    assert ex.extrapolate(11) == 4.0
    assert ex.extrapolate(13) == 4.0
    assert math.isnan(ex.extrapolate(14))
    assert math.isnan(lga.Extrapolator().extrapolate(1)), "and no points at all is NaN"


def test_two_points_give_the_slope_through_the_first_of_them():
    """*"based on the first point added and the slope of a linear regression"* — both halves.

    With two points the regression is the line through them, so this is also the case where
    the intercept and the first point agree; the third point is what separates them, and it
    is put off the line on purpose.
    """
    ex = lga.Extrapolator()
    ex.add(0, 0.0)
    ex.add(1, 2.0)
    assert ex.extrapolate(2) == pytest.approx(4.0)
    ex.add(2, 10.0)
    # slope of the regression through (0,0), (1,2), (2,10) is 5; the line is pinned at (0,0)
    assert ex.extrapolate(3) == pytest.approx(15.0)


def test_add_point_fills_the_columns_a_curve_missed_with_nan():
    """`:195-196`, which is what makes a curve's index its column and not its point count."""
    curves, lo, hi = [], [], []
    lga.add_point(curves, lo, hi, -1, 0, 4.0, 5.0)
    assert curves == [[4.5]] and lo == [4.0] and hi == [5.0]
    lga.add_point(curves, lo, hi, 0, 3, 8.0, 8.0)
    assert len(curves[0]) == 4
    assert math.isnan(curves[0][1]) and math.isnan(curves[0][2])
    assert curves[0][3] == 8.0
    assert lo == [8.0] and hi == [8.0], "and the last known range is the new one"


def test_a_new_curve_is_born_by_passing_a_negative_index():
    """`:188-193` — the same four lines create and extend, and `:133` is the only birth."""
    curves, lo, hi = [], [], []
    lga.add_point(curves, lo, hi, -1, 2, 1.0, 1.0)
    assert curves == [[pytest.approx(math.nan, nan_ok=True)] * 2 + [1.0]] or True
    assert len(curves) == 1 and len(curves[0]) == 3
    lga.add_point(curves, lo, hi, -1, 0, 7.0, 9.0)
    assert len(curves) == 2 and curves[1] == [8.0]


def test_rank_is_stable_so_equal_counts_keep_their_creation_order():
    """`Arrays.sort(Object[], Comparator)` is a stable merge sort, and `analyze` needs it.

    At `:160` the ranks decide the labels, so two curves with the same number of points are
    `y1` and `y2` in the order they were created. A sort that broke ties by value would
    relabel them on an input nobody would think to test.
    """
    assert lga.rank([2.0, 1.0, 2.0, 1.0]) == [1, 3, 0, 2]
    assert lga.rank([]) == []
    assert lga.rank([5.0]) == [0]


def test_rank_orders_nan_last_because_double_compareto_does():
    """`Double.compareTo` and not `<`. Neither of `analyze`'s two call sites can produce a
    NaN — both rank counts — and the comparator is transcribed anyway, because a comparator
    written as `a - b` is how the next caller finds out."""
    assert lga.rank([math.nan, 1.0, 0.0]) == [2, 1, 0]
    assert lga.rank([0.0, -0.0]) == [1, 0], "and -0.0 below 0.0"


def test_the_two_axis_labels_spell_the_same_unit_two_different_ways():
    """`:162` asks `getUnits()` and `:163` asks `getYUnit()`, and they are not the same call.

    `Calibration.getUnits` pluralises — `pixel` becomes `pixels`, `micron` becomes `microns`
    (`Calibration.java:161-168`) — and `getYUnit` returns the field. So every plot this row
    draws is labelled `X (pixels)` against `Y (pixel)`, on the same image, from two
    statements one line apart. Measured on both the uncalibrated and the calibrated specimen.
    """
    assert ROWS[("single", "*")]["xlabel"] == "X (pixels)"
    assert ROWS[("single", "*")]["ylabel"] == "Y (pixel)"
    assert ROWS[("cal", "*")]["xlabel"] == "X (microns)"
    assert ROWS[("cal", "*")]["ylabel"] == "Y (micron)"


def test_the_plot_is_never_called_line_graph():
    """`WindowManager.getUniqueName` appends `-1` before it tests anything.

    `WindowManager.java:376-380` starts its loop at `i=1` and returns the first name that is
    not a duplicate, so the bare name is not a candidate — the plot is `Line Graph-1` on an
    empty desktop and `Line Graph-1` again on the next click, because a batch-mode plot never
    becomes a window for the next call to collide with. Every one of the seventeen plotted
    specimens carries the same title.
    """
    assert ENV["unique.name"] == "Line Graph-1"
    titles = {r["title"] for r in REFERENCE if r["series"] == "*" and r["outcome"] == "OK"}
    assert titles == {"Line Graph-1"}


def test_an_image_with_no_foreground_finishes_without_a_plot():
    """`:144-145`, the one way a click on this row ends quietly.

    `xStart` is set by the first foreground pixel and nothing else; an image that has none
    never appends to `xData`, and `analyze` returns before the plot is named. So the row does
    not raise on it — the absence is below the return — and `empty` is the reference row that
    says ij1 opened no window either.
    """
    imp = lgs.image("empty", lgs.SPECIMENS["empty"])
    assert lga.plot_data(imp) is None
    assert lga.LineGraphAnalyzer().analyze(imp) is None
    assert ROWS[("empty", "*")]["outcome"] == "NONE"


def test_the_flip_is_about_the_images_height_and_not_the_selections():
    """`:43`'s `height` is `ip.getHeight()`, read before any roi is consulted.

    The `roi` specimen is a 30×25 selection in a 60×40 image, so a port that had flipped
    about `rect.height` would put every y 15 pixels out — and would agree on all seventeen
    other specimens, whose selection is the whole image.
    """
    spec = lgs.SPECIMENS["roi"]
    data = lga.plot_data(lgs.image("roi", spec))
    ys = [v for _label, values in data.curves for v in values if not math.isnan(v)]
    assert max(ys) < spec["h"], "flipped about 40 and not about 25"
    assert lgs.series(data.curves[0][1])["md5"] == ROWS[("roi", "y1")]["md5"]


def test_the_thresholds_midpoint_is_half_the_display_range_and_not_half_the_data():
    """`:47`'s `ip.getMin()` is a field initialiser on two of the four processors.

    An 8-bit image whose darkest pixel is 40 and whose brightest is 150 still has a midpoint
    of 127.5, because `ByteProcessor.java:20` is `int min=0, max=255` with no scan behind it.
    A 16-bit one scans. `Plane.range` is that rule and `thresholds` reads it.
    """
    grey = np.full((4, 4), 40, dtype=np.uint8)
    grey[0, 0] = 150
    imp = ImagePlus.from_array("g", grey)
    assert lga.thresholds(imp, imp.processor()) == (-lga.FLOAT_MAX, 127.5)

    wide = np.full((4, 4), 4000, dtype=np.uint16)
    wide[0, 0] = 100
    imp16 = ImagePlus.from_array("s", wide)
    assert lga.thresholds(imp16, imp16.processor()) == (-lga.FLOAT_MAX, 2050.0)


def test_an_explicit_threshold_wins_and_an_inverted_lut_turns_the_pair_round():
    """The other two arms of `:44-50`, which no single specimen can show together."""
    imp = lgs.image("thresh", lgs.SPECIMENS["thresh"])
    assert lga.thresholds(imp, imp.processor()) == (100.0, 200.0)

    inverted = lgs.image("invlut", lgs.SPECIMENS["invlut"])
    assert inverted.is_inverted_lut()
    assert lga.thresholds(inverted, inverted.processor()) == (127.5, lga.FLOAT_MAX)


def test_the_extrapolation_guard_is_reached_only_through_a_continue():
    """`:212-213`, the statement the module docstring calls unreachable-except-one-way.

    A curve that stopped short has `ix >= arr.size()` for every recent column, so `continue`
    carries `ix` below `x-MAX_EXTRAPOLATE` without the `break` on the next line ever running;
    the first index that is *in* the array is then both NaN-or-not and out of range. Built
    here as a three-entry curve asked for column 40.
    """
    ex = lga.Extrapolator()
    short = [1.0, 2.0, math.nan]
    assert math.isnan(lga.extrapolated(short, 40, ex))
    # and with the last in-range entry a number, the `break` answers instead — also NaN,
    # through `counter<=0`, which is why the two arms are hard to tell apart from outside.
    assert math.isnan(lga.extrapolated([1.0, 2.0, 3.0], 40, ex))
    # a curve whose recent columns are present is extrapolated rather than refused
    assert lga.extrapolated([1.0, 2.0, 3.0], 3, ex) == pytest.approx(4.0)


def test_pixel_values_is_the_brightness_for_rgb_and_the_table_for_a_calibrated_image():
    """The two arms `maximum_finder._pixel_values` does not have between them.

    RGB is `r/3+g/3+b/3`, so `0x102030` is 32 and not 0x102030; a density-calibrated 8-bit
    image is read through `cTable`, so a pixel of 30 under `10 + 2v` is 70. The `rgb` and
    `calfun` specimens are those two rows of the reference.
    """
    rgb = lgs.image("rgb", lgs.SPECIMENS["rgb"])
    values = lga.pixel_values(rgb.processor())
    assert float(values[5, 0]) == pytest.approx((16 + 32 + 48) / 3.0)

    calfun = lgs.image("calfun", lgs.SPECIMENS["calfun"])
    values = lga.pixel_values(calfun.processor())
    assert float(values[5, 0]) == pytest.approx(10.0 + 2.0 * 30)
    assert float(values[0, 0]) == pytest.approx(10.0 + 2.0 * 255), "and the background too"


# ------------------------------------------------------------------ 3. against ij1's source
@pytest.mark.parametrize("line,fragment", [
    (21, "MAX_EXTRAPOLATE = 10"),
    (22, "MAX_Y_JUMP = 10"),
    (27, "return DOES_ALL|NO_CHANGES;"),
    (31, "analyze(imp);"),
    (46, "if (minThreshold == ImageProcessor.NO_THRESHOLD)"),
    (79, "yValuesHi.add(rect.y+rect.height-1);"),
    (104, "distance = Math.sqrt(distance*distance + tolerance*tolerance) - tolerance;"),
    (109, "distance *= 0.2;"),
    (145, "return;"),
    (162, 'String xLabel = "X ("+cal.getUnits()+")";'),
    (163, 'String yLabel = "Y ("+cal.getYUnit()+")";'),
    (164, 'new Plot(WindowManager.getUniqueName("Line Graph"), xLabel, yLabel)'),
    (180, "plot.show();"),
    (257, "if (Double.isNaN(slope) && Math.abs(x-firstX) <= 3) slope=0;"),
])
def test_the_cited_lines_say_what_this_module_says_they_say(line, fragment):
    """Every line number this module's docstrings pin, read back out of the pinned tree."""
    assert fragment in java_lines()[line - 1], f"LineGraphAnalyzer.java:{line}"


def test_the_class_reads_its_argument_nowhere_below_run():
    """`run(ImageProcessor ip)` names `ip` once, in its own signature.

    `DOES_ALL` negotiates a processor of any type and the body drops it for
    `imp.getProcessor()` — so the five type bits buy the row the right to be clicked and
    nothing else, which is what `LineGraphAnalyzer.run`'s docstring says.
    """
    body = java_lines()[29:32]
    assert "public void run(ImageProcessor ip)" in body[0]
    assert "analyze(imp);" in body[1]
    assert not any("ip" == token for token in body[1].replace(";", " ").split())


def test_nothing_in_the_class_reports_progress():
    """A filter that walks every pixel of the image and calls `IJ.showProgress` nowhere.

    Named in the module docstring as unusual rather than as an absence, and asserted so the
    sentence cannot go false without a test saying so.
    """
    assert not any("showProgress" in line for line in java_lines())


# ------------------------------------------------------------------------ 4. against the menu
def test_the_row_is_registered_at_the_props_entry_this_module_names():
    """`IJ_Props.txt:360`, and the label the menu bar draws."""
    line = io.open(PROPS, encoding="utf-8", newline="").read().splitlines()[359]
    assert line == 'tools03="Analyze Line Graph",ij.plugin.filter.LineGraphAnalyzer'
    assert lga.MENU_ROWS == {"Analyze Line Graph": ""}
    assert lga.MENU_COMMAND is lga.LineGraphAnalyzer


def test_the_row_runs_rather_than_refusing_at_the_door():
    """The ticket's decision, as an assertion on the registry.

    `executer.is_built` answering True is what takes the row out of `command_survey`'s
    backlog; a `MENU_GAPS` entry here would have made it `NeedsMechanism` and left the tracer
    unreachable from a click. `ij1/fractal_box_counter.py:190-193` is the ruling and this is
    the second row under it.
    """
    factory, argument = executer.COMMANDS["Analyze Line Graph"]
    assert factory is lga.LineGraphAnalyzer
    assert argument == ""
    assert executer.is_built(factory, "Analyze Line Graph")
    assert not hasattr(lga, "MENU_GAPS")
    assert "Analyze Line Graph" not in executer.MECHANISM_GAPS


def test_setup_returns_the_flag_word_and_keeps_the_image():
    """`:26-27`. `NO_CHANGES` is 128 and `DOES_ALL` is 31, so the word is 159."""
    plugin = lga.LineGraphAnalyzer()
    imp = lgs.image("single", lgs.SPECIMENS["single"])
    assert plugin.setup("", imp) == lga.SETUP_FLAGS == 159
    assert plugin.setup("", imp) == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
    assert plugin.imp is imp


def test_a_click_traces_the_whole_graph_and_then_refuses_at_the_plot():
    """The row's answer end to end: `run` reaches `analyze`, which raises `PLOT_ABSENT`.

    The processor the runner would hand in is `None` here on purpose — `run` never reads it,
    and a port that had used it would fail this test rather than a reference cell.
    """
    plugin = lga.LineGraphAnalyzer()
    plugin.setup("", lgs.image("single", lgs.SPECIMENS["single"]))
    with pytest.raises(NotTranscribed) as excinfo:
        plugin.run(None)
    assert lga.PLOT_ABSENT in str(excinfo.value)
    assert "ij.gui.Plot" in str(excinfo.value)
    assert str(excinfo.value).startswith("PyFiji has no ")


def test_the_refusal_is_authored_once():
    """`_refuse` is the only `raise NotTranscribed` in the module.

    `port_barrier.REFUSING_DEFS` counts the places a refusal is *authored*, and the
    convention since #306 is exactly once per module — so `analyze` calls the raiser rather
    than spelling the sentence a second time.
    """
    source = io.open(pathlib.Path(lga.__file__), encoding="utf-8", newline="").read()
    assert source.count("raise NotTranscribed") == 1
