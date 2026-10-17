"""`Analyze ▸ Tools ▸ Fractal Box Count...` — ij/plugin/filter/FractalBoxCounter.java.

Four tiers, and the order is the order of how much each one can be trusted:

  1. **Against the committed reference.** `docs/wayfinder/fractal-box-count-reference.tsv` is
     ij1 1.54p answering for itself under `jjs` with no Fiji running; every cell of it is
     diffed against PyFiji through `fractal_box_counter_survey.pyfiji_row`, which is the same
     function `--compare` uses — two spellings of *"what PyFiji answers"* is how a survey and
     a suite drift.
  2. **Against nothing at all.** Seven mutants, each one statement, and the pinned number of
     cells each moves. A reference that cannot tell a transcription from a plausible wrong one
     is a reference that grades nothing, and the smallest of these moves **two** cells of 4,381
     — which is why the specimens that produce those two are in the list at all.
  3. **The named absences.** `ij.gui.Plot`, the box size of zero that hangs, `IJ.debugMode` and
     `IJ.register` — each asserted as the *shape* the module claims, not as a promise that the
     claim is pleasant.
  4. **The row.** Its registration, its two committed cells, and the statement order inside
     `run` that no reference can reach because `:50` is a dialog.

WHAT THIS FILE CANNOT ASSERT
============================

`run` is never called by the oracle, so **its statement order is a reading and is asserted as
one**: `test_the_roi_is_deleted_above_the_binary_guard` greps the pinned ij1 source for the
two line numbers rather than measuring the order, and says so. The measurement that *does*
cover it is `docs/wayfinder/command-effects.tsv:367`'s `img.roi=0:32,32,16,16>none` on a
specimen that refuses — a real Fiji, driven, recording that the selection went away anyway.
"""
from __future__ import annotations

import io
import math
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fractal_box_counter_survey as fs                                  # noqa: E402

from pyfiji.ij1 import (analyzer, curve_fitter, executer, fractal_box_counter as fbc,  # noqa: E402
                        image_processor, plugin_filter, roi as roi_module)
from pyfiji.ij1.shortfall import NotTranscribed                          # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p"
JAVA = IJ1 / "ij" / "plugin" / "filter" / "FractalBoxCounter.java"
needs_tree = pytest.mark.skipif(not JAVA.exists(),
                                reason="build/ij1src is gitignored; unpack the 1.54p source")

LABEL = "Fractal Box Count..."

#: Every row of the committed reference, read once.
REFERENCE = fs.read_reference()
ENV = fs.read_env()


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


def as_double(hex_bits: str) -> float:
    return struct.unpack("<d", struct.pack("<Q", int(hex_bits, 16)))[0]


# ---------------------------------------------------------------- 1. the reference
def test_the_reference_is_the_run_its_env_table_describes():
    """No Fiji, no preferences, no `ImageJ` instance, and the two statics where they started.

    The last of those is this oracle's own guard and not a copy of somebody else's: `:33-34`
    are `static`, `:60` and `:68` assign them, and nothing in the reference is allowed to call
    `run` — so `statics.unmoved` is what says the table's later groups measured the same
    defaults its first group read.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["ij.instance"] == "null"
    assert ENV["macro.options"] == "null"
    assert ENV["statics.unmoved"] == "true"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert int(ENV["rows"]) == len(REFERENCE)


@pytest.mark.parametrize("name", fs.SPECIMEN_ORDER)
def test_every_specimen_still_builds_the_pixels_the_reference_measured(name):
    """`in_md5` is the join, so it is checked before any answer is compared.

    A recipe edited after the reference was taken would otherwise diff PyFiji's answer about
    one image against ij1's answer about another, and every disagreement would point at the
    wrong statement.
    """
    want = {r["in_md5"] for r in REFERENCE if r["specimen"] == name} - {"-"}
    assert want == {fs.digest(fs.build(name))}


@pytest.mark.parametrize("index", range(len(REFERENCE)))
def test_pyfiji_answers_every_reference_cell(index):
    """One test per row, so a failure names the row rather than the table.

    Driven through `fractal_box_counter_survey.pyfiji_row` — the same function `--compare`
    calls — for the reason that module's docstring gives.
    """
    row = REFERENCE[index]
    ours = fs.pyfiji_row(row)
    assert ours["outcome"] != "REFUSED", (
        f"{row['group']}/{row['specimen']}/{row['state']} refused: {ours['note']} — the only "
        f"absence this class has is ij.gui.Plot and the reference stops one statement above it")
    for column in fs.RESULT_COLUMNS:
        assert ours[column] == row[column], (
            f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}/{row['state']} "
            f"{column}")


def test_the_whole_table_agrees_and_nothing_in_it_is_excused():
    """The count, as one number, and **no exemption list**.

    `unsharp_mask_survey` excuses two kinds of cell — a NaN payload the JIT decides, and a
    display range ADR 0007 moved — and this table excuses none: every answer here is an
    integer, a `float` bit pattern or a string, and the one place a rounding could have
    differed (`(float)Math.log`) is transcribed as the single narrowing it is. A cell excused
    here later would be a fact about this port and should say so out loud.
    """
    disagree = []
    for row in REFERENCE:
        ours = fs.pyfiji_row(row)
        for column in fs.RESULT_COLUMNS:
            if ours[column] != row[column]:
                disagree.append((row["group"], row["state"], column))
    assert disagree == []
    assert len(REFERENCE) * len(fs.RESULT_COLUMNS) == 337 * 13 == 4381


def test_the_five_rows_that_threw_are_the_two_failure_modes_the_module_names():
    """ij1 throwing on purpose, and only where the module says it does.

    Four `NumberFormatException`s out of `Integer.parseInt` and one
    `ArrayIndexOutOfBoundsException` out of `count`'s clearing loop. The fifth is the one the
    module docstring calls its first failure mode and it is the only throw in the table that a
    *click* can reach without typing something that is not a number.
    """
    threw = [r for r in REFERENCE if r["outcome"] == "THREW"]
    assert len(threw) == 5 == int(ENV["rows.threw"])
    assert [r["group"] for r in threw] == ["s2ints"] * 4 + ["count"]
    assert sum("NumberFormatException" in r["value"] for r in threw) == 4
    assert "ArrayIndexOutOfBoundsException" in threw[-1]["note"]


# ---------------------------------------------------------------- 2. against nothing
def cells_moved(patch) -> int:
    """How many of the 4,381 reference cells a one-statement change moves.

    `patch` is a `(module, attribute, replacement)` triple, installed for the length of one
    pass over the table and put back afterwards. The number is what says the reference
    *discriminates* — a mutant that moves zero cells is a statement nothing here grades, and
    naming it is more useful than pretending the coverage is complete.
    """
    module, attribute, replacement = patch
    original = getattr(module, attribute)
    setattr(module, attribute, replacement)
    try:
        moved = 0
        for row in REFERENCE:
            try:
                ours = fs.pyfiji_row(row)
            except Exception:                    # a mutant may not survive its own row
                moved += len(fs.RESULT_COLUMNS)
                continue
            for column in fs.RESULT_COLUMNS:
                if ours[column] != row[column]:
                    moved += 1
        return moved
    finally:
        setattr(module, attribute, original)


def _count_variant(*, partial_column=True, narrow_h=True, done_rule="y", sum_from=1):
    """`count`'s body with one of its four edge decisions replaced.

    One factory rather than four near-copies, because the four mutations are four assignments
    inside one loop and writing the loop out four times would make a reader compare bodies to
    find them. The keyword defaults are ij1's, so `_count_variant()` is the transcription and
    every mutant below names exactly what it changed.
    """
    def count(self, size, plane):
        x, y = self.roi[0], self.roi[1]
        w = size if size <= self.roi[2] else self.roi[2]
        h = size if size <= self.roi[3] else self.roi[3]
        right, bottom = self.roi[0] + self.roi[2], self.roi[1] + self.roi[3]
        max_count = size * size
        for i in range(1, max_count + 1):
            self.counts[i] = 0
        self.counts[0] = 0                  # so `sum_from=0` reads a cleared bin
        done, turns = False, 0
        while True:
            histogram = self._histogram(plane, (x, y, w, h))
            self.counts[histogram[self.foreground]] += 1
            x += size
            if x + size >= right:
                w = (right - x) if partial_column else size          # :168
                if x >= right:
                    w = size
                    x = self.roi[0]
                    y += size
                    if narrow_h and y + size >= bottom:              # :173-174
                        h = bottom - y
                    done = (y + size >= bottom) if done_rule == "y+size" else (y >= bottom)
            turns += 1
            if turns > 200000:
                raise RuntimeError("a mutant of count() stopped advancing")
            if done:
                break
        return int(sum(int(self.counts[i]) for i in range(sum_from, max_count + 1)))
    return count


def _mutant_float64_logs(box_sizes, box_count_sums):
    """`fit_line` fitting `float64` logarithms — the narrowing at `:191-193` removed."""
    from pyfiji.ij1.ij import d2s

    x_log = np.log(np.asarray(box_sizes, dtype=np.float64))      # no .astype(np.float32)
    cf = curve_fitter.CurveFitter(x_log, np.asarray(box_count_sums, dtype=np.float64))
    cf.do_fit(curve_fitter.STRAIGHT_LINE)
    p = cf.get_params()
    return x_log.astype(np.float32), p, float(-p[1]), "D=" + d2s(-p[1], 4)


def _mutant_linspace(x_log, params, box_count_sums, fit_type=curve_fitter.STRAIGHT_LINE):
    """`plot_curve` with `tmp += inc` replaced by an evenly spaced grid."""
    x_min, x_max = fbc._min_max(x_log)
    y_min, y_max = fbc._min_max(np.asarray(box_count_sums, dtype=np.float32))
    px = np.linspace(x_min, x_max, fbc.PLOT_POINTS).astype(np.float32)
    py = curve_fitter.f(fit_type, params, np.asarray(px, dtype=np.float64)).astype(np.float32)
    a_min, a_max = fbc._min_max(py)
    return px, py, x_min, x_max, min(y_min, a_min), max(y_max, a_max)


def _mutant_min_max_plain_if(a):
    """`Tools.getMinMax`'s `else if` written as a second `if` — the tidy version."""
    values = np.asarray(a, dtype=np.float32).ravel()
    minimum = maximum = np.float32("nan")
    i = 0
    while i < values.size and np.isnan(values[i]):
        i += 1
    if i < values.size:
        minimum = maximum = values[i]
    while i < values.size:
        value = values[i]
        if value < minimum:
            minimum = value
        if value > maximum:                                      # the mutation
            maximum = value
        i += 1
    return float(minimum), float(maximum)


def _mutant_split_on_commas(s):
    """`_tokenize` as `s.split(",")` — the reading of `StringTokenizer` that looks right."""
    return s.split(",")


def _mutant_ascii_digits(token):
    """`_java_parse_int` restricted to ASCII digits — the reading the reference corrected."""
    if not token:
        raise ValueError(token)
    body = token[1:] if token[0] in "+-" else token
    if not body or not all("0" <= c <= "9" for c in body):
        raise ValueError(token)
    value = int(token)
    if not (-2 ** 31 <= value <= 2 ** 31 - 1):
        raise ValueError(token)
    return value


def _margins_variant(*, top_from_left=True, tight=True):
    """`FindMargins`' body with one of its two readable decisions replaced."""
    def find_margins(self, plane):
        from pyfiji.ij1.ij import IJ

        width, height = self.imp.width, self.imp.height
        left = -1
        while True:
            left += 1
            if left >= width:
                IJ.error(fbc.NO_FOREGROUND_MESSAGE)
                return False
            if self._histogram(plane, (left, 0, 1, height))[self.foreground] != 0:
                break
        top = -1
        while True:
            top += 1
            origin = left if top_from_left else 0                     # :124
            if self._histogram(
                    plane, (origin, top, width - origin, 1))[self.foreground] != 0:
                break
        right = width + 1
        while True:
            right -= 1
            if self._histogram(plane, (right - 1, top, 1, height - top))[self.foreground] != 0:
                break
        bottom = height + 1
        while True:
            bottom -= 1
            if self._histogram(
                    plane, (left, bottom - 1, right - left, 1))[self.foreground] != 0:
                break
        pad = 0 if tight else 1                                       # :144
        self.roi = (left, top, right - left + pad, bottom - top + pad)
        return True
    return find_margins


def _plot_curve_no_range_union(x_log, params, box_count_sums,
                               fit_type=curve_fitter.STRAIGHT_LINE):
    """`plot_curve` with `:213-215` dropped -- the y-range over the measured counts alone."""
    x_min, x_max = fbc._min_max(x_log)
    y_min, y_max = fbc._min_max(np.asarray(box_count_sums, dtype=np.float32))
    inc = (x_max - x_min) / 99.0
    tmp = x_min
    px = np.empty(fbc.PLOT_POINTS, dtype=np.float32)
    for i in range(fbc.PLOT_POINTS):
        px[i] = np.float32(tmp)
        tmp += inc
    py = curve_fitter.f(fit_type, params, np.asarray(px, dtype=np.float64)).astype(np.float32)
    return px, py, x_min, x_max, y_min, y_max


def _regression_unfloored(self, params):
    """`doRegression` with `:928-929`'s floor under the residual removed."""
    sum_x = sum_x2 = sum_xy = sum_y = sum_y2 = sum_weights = 0.0
    for i in range(self.num_points):
        w, x = 1.0, float(self.x_data[i])
        y = float(self.y_data[i])
        sum_weights += w
        sum_x += x * w
        sum_x2 += x * x * w
        sum_xy += x * y * w
        sum_y2 += y * y * w
        sum_y += y * w
    factor = curve_fitter._jdiv(sum_xy - curve_fitter._jdiv(sum_x * sum_y, sum_weights),
                                sum_x2 - curve_fitter._jdiv(sum_x * sum_x, sum_weights))
    if np.isnan(factor) or np.isinf(factor):
        factor = 0.0
    offset = curve_fitter._jdiv(sum_y - factor * sum_x, sum_weights)
    params[self.offset_param] = offset
    terms = (curve_fitter._sqr(factor) * sum_x2 + sum_weights * curve_fitter._sqr(offset)
             + sum_y2)
    params[self.num_params] = (terms + 2 * factor * offset * sum_x
                               - 2 * factor * sum_xy - 2 * offset * sum_y)
    params[self.factor_param] = factor


def _fit_line_d_not_negated(box_sizes, box_count_sums):
    """`fit_line` with `:197`'s `D = -p[1]` written as `D = p[1]`."""
    from pyfiji.ij1.ij import d2s

    x_log = np.log(np.asarray(box_sizes, dtype=np.float64)).astype(np.float32)
    cf = curve_fitter.CurveFitter(np.asarray(x_log, dtype=np.float64),
                                  np.asarray(box_count_sums, dtype=np.float64))
    cf.do_fit(curve_fitter.STRAIGHT_LINE)
    p = cf.get_params()
    return x_log, p, float(p[1]), "D=" + d2s(p[1], 4)


#: Nine mutants the reference **does** tell apart, and the cells each moves -- every number read
#: off `cells_moved` rather than off a probe, which is #195's rule and #338's repeat of it. The
#: first draft of this table carried seven guessed numbers and **five of the seven were wrong**,
#: three of them by being non-zero for a mutant that moves nothing at all.
#:
#: The smallest is four, twice over, and the two are worth reading together: `residual
#: unfloored` moves four cells of the `fit` group because only four of its eight data sets have
#: a residual small enough for `:928`'s floor to bite, and `ascii digits only` moves four
#: because exactly one token of eighteen is a non-ASCII digit. A statement can be graded by one
#: specimen, and the second of those specimens exists because a reference row went red first.
MUTANTS = {
    "done plus size": ((fbc.FractalBoxCounter, "count",
                        _count_variant(done_rule="y+size")), 388),
    "roi off by one": ((fbc.FractalBoxCounter, "find_margins",
                        _margins_variant(tight=False)), 318),
    "boxSum from 0": ((fbc.FractalBoxCounter, "count", _count_variant(sum_from=0)), 127),
    "float64 logs": ((fbc, "fit_line", _mutant_float64_logs), 53),
    "D not negated": ((fbc, "fit_line", _fit_line_d_not_negated), 34),
    "no y-range union": ((fbc, "plot_curve", _plot_curve_no_range_union), 16),
    "split on commas": ((fbc, "_tokenize", _mutant_split_on_commas), 10),
    "residual unfloored": ((curve_fitter.CurveFitter, "_do_regression",
                            _regression_unfloored), 4),
    "ascii digits only": ((fbc, "_java_parse_int", _mutant_ascii_digits), 4),
}

#: The five that move **nothing**, each with its reason -- and four of the five are *provably*
#: equivalent rather than merely unmeasured, which is the finding this tier turned up.
#:
#: **`FindMargins` is what kills three of them.** It returns the tightest rectangle containing a
#: foreground pixel, so by construction nothing outside it is foreground -- and
#: `ImageProcessor.setRoi` clips at the image edge. So `count`'s two edge narrowings (`:168`'s
#: `w = right-x` and `:173-174`'s `h = bottom-y`) can only ever widen a box over pixels that are
#: background, which cannot change `histogram[foreground]` and therefore cannot change which bin
#: of `counts` is incremented; and `:124`'s `width-left` origin can only ever skip columns
#: already known to hold none. All three are optimisations wearing the shape of decisions, and
#: no specimen can be built that would grade them.
#:
#: The fourth is arithmetic and the fifth is a rounding: see
#: `test_the_five_equivalent_mutants_are_equivalent_by_argument`.
EQUIVALENT = {
    "no partial column": ((fbc.FractalBoxCounter, "count",
                           _count_variant(partial_column=False)),
                          ":168 can only widen a box over background FindMargins excluded"),
    "h never narrowed": ((fbc.FractalBoxCounter, "count", _count_variant(narrow_h=False)),
                         ":173-174 is the same widening, one axis over"),
    "margins from zero": ((fbc.FractalBoxCounter, "find_margins",
                           _margins_variant(top_from_left=False)),
                          ":124 skips columns left of `left`, which hold no foreground"),
    "min/max plain if": ((fbc, "_min_max", _mutant_min_max_plain_if),
                         "a value cannot be below min and above max while min <= max"),
    "linspace grid": ((fbc, "plot_curve", _mutant_linspace),
                      "the float32 store at :208 absorbs the accumulation's last bits"),
}


@pytest.mark.parametrize("name", sorted(MUTANTS))
def test_the_reference_tells_each_transcription_from_a_plausible_wrong_one(name):
    patch, expected = MUTANTS[name]
    assert cells_moved(patch) == expected


@pytest.mark.parametrize("name", sorted(EQUIVALENT))
def test_the_five_equivalent_mutants_are_equivalent_by_argument(name):
    """Zero cells, and the **reason** beside each one.

    A mutant that moves nothing is either a gap in the specimen set or a statement that cannot
    be observed. Four of these five are the second and their arguments are in `EQUIVALENT`'s
    comment, so they are not coverage holes to be filled by a cleverer image -- building one
    would be work with a guaranteed zero at the end of it. The fifth, `linspace grid`, is
    measured rather than argued: the two grids differ in the last bits of a `float64` and the
    `float32` store at `:208` rounds the difference away for these limits, which is a fact
    about these numbers and not a theorem about all of them.

    Kept and asserted rather than deleted, for `CONTEXT.md`'s reason: a zero that is derived is
    a different artefact from a zero nobody measured, and if `FindMargins` ever stopped
    returning a tight rectangle three of these would start moving cells on the same commit.
    """
    patch, _reason = EQUIVALENT[name]
    assert cells_moved(patch) == 0


def test_every_equivalent_mutant_carries_its_reason_and_the_two_tables_are_disjoint():
    assert set(MUTANTS) & set(EQUIVALENT) == set()
    assert all(reason and not reason.endswith(".") for _p, reason in EQUIVALENT.values())
    assert all(moved > 0 for _p, moved in MUTANTS.values())
    assert (len(MUTANTS), len(EQUIVALENT)) == (9, 5)


# ---------------------------------------------------------------- 3. the named absences
def test_the_row_stops_at_ij_gui_plot_and_the_sentence_names_the_four_statements():
    """`plot()` raises, and everything above `:216` has already been computed when it does.

    The raise is **inside a row that runs** and not a `MENU_GAPS` entry, so it names no
    mechanism in `command_survey.MECHANISM_NAMES` and is not supposed to — see
    `test_the_row_registers_a_command_and_declares_no_mechanism_gap`.

    **The sentence moved down two statements with
    [#570](https://github.com/aseeber/PyFiji/issues/570)**, which built `ij.gui.Plot`'s
    default line plot: `:216`'s constructor and `:217`'s `setLimits` both run now, and what
    is left is `:218`'s `PlotWindow.CIRCLE` markers and `:219`'s `addLabel`. The name goes
    with it — `ij.gui.Plot.addLabel` rather than the bare class — because
    `tools/claim_audit.py` resolves a claim at the granularity it is made at, and a sentence
    naming a class this port now transcribes reads as a debt already paid.
    """
    f, _imp, plane = fs._primed("border", fs.DEFAULT_SIZES, True)
    assert f.find_margins(plane)
    for i, size in enumerate(fs.DEFAULT_SIZES):
        f.box_count_sums[i] = np.float32(np.log(float(f.count(size, plane))))
    with pytest.raises(NotTranscribed) as excinfo:
        f.plot()
    message = str(excinfo.value)
    assert message == f"PyFiji has no {fbc.PLOT_ABSENT} yet"
    assert "ij.gui.Plot.addLabel" in message
    assert "FractalBoxCounter.plot:219" in message


def test_a_box_size_of_zero_never_advances_and_is_asserted_without_being_run():
    """The hang, as the predicate that causes it — **`count(0, ...)` is never called here.**

    `:166` is `x+=size` and `:167` is `if (x+size>=right)`. For `size == 0` the first is a
    no-op and the second is `x >= right`, which is false for every `x` inside a roi of positive
    width — so `done` is never assigned and the `do/while` at `:162-178` runs for ever. The
    test evaluates those two expressions at the first turn and asserts the loop cannot end;
    calling the method would hang the suite exactly as it hangs a click.

    `tools/fractal_box_counter_reference.js`'s header refuses to measure it for the same
    reason, so this is the only place in the tree that says what `0` does.
    """
    roi = (4, 4, 24, 24)
    size = 0
    x, right = roi[0], roi[0] + roi[2]
    assert x + size == x                      # :166, `x += size` moves nothing
    assert not (x + size >= right)            # :167, so the bookkeeping is never entered
    # and the one statement that could have set `done` is inside that `if`
    assert java_line(175).replace(" ", "") == "done=y>=bottom;"
    assert java_line(167) == "if (x+size>=right) {"


def test_the_two_statements_named_as_absent_are_the_two_lines_the_module_cites():
    """`:84`'s `IJ.register` and `:102`'s `IJ.debugMode` guard, read off the pinned source.

    Both are named in `fractal_box_counter`'s docstring rather than transcribed, and this is
    what makes those two sentences claims about ij1 rather than about the docstring: a line
    number that moved would fail here before a reader could be misled by it.
    """
    pytest.importorskip("pathlib")
    assert java_line(84).startswith("IJ.register(FractalBoxCounter.class);")
    assert java_line(102) == 'if (IJ.debugMode) IJ.log("FindMargins");'


test_the_two_statements_named_as_absent_are_the_two_lines_the_module_cites = needs_tree(
    test_the_two_statements_named_as_absent_are_the_two_lines_the_module_cites)
test_a_box_size_of_zero_never_advances_and_is_asserted_without_being_run = needs_tree(
    test_a_box_size_of_zero_never_advances_and_is_asserted_without_being_run)


@needs_tree
def test_the_roi_is_deleted_above_the_binary_guard_and_this_is_a_reading():
    """**A reading of the source, not a measurement**, and it is the one `run` claim that is.

    The oracle never calls `run` — `:50` is a `java.awt.Dialog` — so the statement order inside
    it is asserted here against the pinned text. What measures it is
    `docs/wayfinder/command-effects.tsv:367`'s `img.roi=0:32,32,16,16>none` on a specimen that
    refuses: a real Fiji, driven, recording that the selection went away anyway.
    """
    assert java_line(72) == "imp.deleteRoi();"
    assert java_line(73) == "if (!ip.isBinary()) {"
    assert java_line(74) == f'IJ.error("{fbc.NOT_BINARY_MESSAGE}");'


@needs_tree
def test_the_two_messages_are_ij1s_spelling_including_the_typo():
    """`backround`, at `:113`, in a message a user reads. Transcribed and not corrected.

    `NOT_BINARY_MESSAGE` is the same string `ij/plugin/filter/EDM.java` raises;
    `tests/test_edm.py:301-337` is what holds the two files to one spelling and this asserts
    the second one is still here.
    """
    assert java_line(113) == f'IJ.error("{fbc.NO_FOREGROUND_MESSAGE}");'
    assert "backround" in fbc.NO_FOREGROUND_MESSAGE
    assert "background" not in fbc.NO_FOREGROUND_MESSAGE


# ---------------------------------------------------------------- 4. the row
def test_the_row_registers_a_command_and_declares_no_mechanism_gap():
    """One label, one class, the empty argument — and **nothing in `MECHANISM_GAPS`**.

    The row runs. Its only absence is four statements deep and raises from inside, which is
    `ij1/z_projector.py`'s shape: `command_survey.classify_row` files this under `runs`,
    `destination_check` counts it discharged, and `tests/test_menu_marks.py` does not click it
    because `executer.is_built` says it is built.
    """
    assert fbc.MENU_ROWS == {LABEL: ""}
    assert fbc.MENU_COMMAND is fbc.FractalBoxCounter
    assert not hasattr(fbc, "BUILT_LABELS")
    assert LABEL not in executer.MECHANISM_GAPS
    factory, argument = executer.COMMANDS[LABEL]
    assert factory is fbc.FractalBoxCounter and argument == ""
    assert executer.is_built(factory, LABEL)


@needs_tree
def test_the_props_row_is_the_label_and_the_class_the_registry_uses():
    """`IJ_Props.txt:359` — the label reaches the menu through the props table, not through
    this module, so a rename there and a rename here cannot drift apart silently."""
    props = io.open(ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt",
                    encoding="utf-8", newline="").read().splitlines()
    assert props[358] == f'tools02="{LABEL}",ij.plugin.filter.FractalBoxCounter'


def test_the_flag_word_is_does_8g_plus_no_changes_and_asks_no_stack_question():
    """`:45`, and the two bits that are **not** in it are the ones worth asserting.

    `DOES_STACKS` is absent, so the runner filters the current slice; `IJ.setupDialog` is not
    called at all, so a stack in front of this row raises no *Process all N images?* question —
    where `salt_and_pepper.setup` reaches one and refuses. `NO_CHANGES` is what makes `run`
    returning `None` legal (`plugin_filter_runner._call`).
    """
    assert fbc.SETUP_FLAGS == plugin_filter.DOES_8G + plugin_filter.NO_CHANGES == 129
    assert not fbc.SETUP_FLAGS & plugin_filter.DOES_STACKS
    assert not fbc.SETUP_FLAGS & plugin_filter.SUPPORTS_MASKING
    assert not fbc.SETUP_FLAGS & plugin_filter.DOES_16


def test_the_measured_cell_is_threw_on_both_specimens_and_neither_reaches_the_plot():
    """`docs/wayfinder/command-effects.tsv:367`, which is the row's own evidence.

    Pass a is 8-bit and not binary, so it stops at `:74` **after** `:72` cleared the selection;
    pass b is 16-bit, so `PlugInFilterRunner`'s type check answers before `run` is called. So
    the absence this module names is below every statement either measured specimen reaches,
    which is why the row is `runs` and not a mechanism gap.
    """
    sys.path.insert(0, str(ROOT / "tools"))
    import command_survey as cs

    cell = {r["label"]: r for r in cs.effects()}[LABEL]
    assert cell["klass"] == "ij.plugin.filter.FractalBoxCounter"
    assert cell["tier"] == "specimen-dependent"
    assert cell["outcome"] == cell["outcome_a"] == cell["outcome_b"] == "THREW"
    assert fbc.NOT_BINARY_MESSAGE in cell["after_a"]
    assert "img.roi=0:32,32,16,16>none" in cell["obs_a"]
    assert "requires an image of type" in cell["after_b"]
    assert "8-bit grayscale" in cell["after_b"]
    # Neither cell mentions a Plot window: `wins` moves by the Log and nothing else.
    assert "Plot" not in cell["obs_a"] and "Plot" not in cell["obs_b"]


def test_a_click_on_a_non_binary_image_clears_the_selection_and_then_refuses():
    """The `graded` specimen through the real `run`, with the dialog answered by a macro.

    This is the closest a test can get to pass a of the measured cell without a Fiji: the
    dialog is in macro mode, `:72` runs, `:73` is false and `IJ.error` stores the message and
    aborts the macro. `run` returns `None` — `NO_CHANGES` — and the roi is gone.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.ij import IJ

    imp = fs._image("graded")
    # A real `Roi` and not `object()` as of
    # [#538](https://github.com/aseeber/PyFiji/issues/538): `delete_roi` announces the
    # deletion on the `RoiListener` bus (`ImagePlus.java:2198-2199`), so the field has to hold
    # what ij1's holds. It still only needs to be *a* selection — the test is that the click
    # clears it.
    imp.roi = roi_module.Roi(x=0, y=0, width=4, height=4)
    f = fbc.FractalBoxCounter()
    f.setup("", imp)
    IJ.get_error_message()
    # **`:68`'s `sizes = s` is above `:73`'s guard**, so even this refusing click moves the
    # remembered default — restored here for the reason the other `run` test gives, and the
    # order is the finding: a row that refuses has already rewritten what the next click sees.
    before = (fbc.SIZES_S, fbc.BLACK_BACKGROUND_S)
    macro.set_options("box=2,3,4 ")
    try:
        assert f.run(imp.processor()) is None
        assert (fbc.SIZES_S, fbc.BLACK_BACKGROUND_S) == ("2,3,4", False)
    finally:
        macro.set_options(None)
        fbc.SIZES_S, fbc.BLACK_BACKGROUND_S = before
    assert imp.roi is None
    assert IJ.get_error_message() == fbc.NOT_BINARY_MESSAGE
    assert not image_processor.is_binary(imp.processor())


def test_a_click_on_a_binary_image_fills_the_table_and_then_stops_at_the_plot():
    """The other side of the same statement order: `:228-233` happen, `:236-237` do not.

    `do_box_counts` writes the `C<size>` columns and then calls `plot()`, which raises — so the
    table a refused click leaves behind is a real, labelled row with no `D`. That is ij1's own
    order with one statement missing, and it is the whole of what `ij.gui.Plot` costs this row.
    """
    from pyfiji.ij1 import macro

    rt = analyzer.get_results_table()
    rt.reset()
    imp = fs._image("border")
    f = fbc.FractalBoxCounter()
    f.setup("", imp)
    # **The two statics are restored afterwards, and the restore is the point of the `finally`
    # rather than housekeeping**: `:60` and `:68` assign them with no `Macro.getOptions()` guard
    # anywhere near, so driving the row through a macro moves what the *next* click starts from
    # — and `test_the_two_remembered_statics_are_this_classs_own...` reads exactly those two.
    before = (fbc.SIZES_S, fbc.BLACK_BACKGROUND_S)
    macro.set_options("box=2,4,8 black ")
    try:
        with pytest.raises(NotTranscribed):
            f.run(imp.processor())
        moved = (fbc.SIZES_S, fbc.BLACK_BACKGROUND_S)
    finally:
        macro.set_options(None)
        fbc.SIZES_S, fbc.BLACK_BACKGROUND_S = before
    assert moved == ("2,4,8", True), "the two statics are what a macro moves (:60, :68)"
    assert rt.size() == 1
    assert rt.get_label(0) == "border"
    assert [rt.get_column_heading(i) for i in range(rt.get_last_column() + 1)
            if rt.column_exists(i)] == ["C2", "C4", "C8"]
    assert "D" not in rt.get_column_headings()
    rt.reset()


def test_the_two_remembered_statics_are_this_classs_own_and_not_the_tree_wide_preference():
    """`:34`'s `blackBackground` is a field of this class, not `Prefs.blackBackground`.

    Nothing copies one into the other, so this row's idea of which phase is the object is
    independent of the one every `Process ▸ Binary` command reads — a difference between two
    fields of the same name, which is exactly the kind a reader assumes away.
    """
    from pyfiji.ij1 import prefs

    assert fbc.BLACK_BACKGROUND_S is False
    assert fbc.SIZES_S == "2,3,4,6,8,12,16,32,64"
    # Moving the tree-wide preference moves nothing here, which is the claim — asserted by
    # moving it rather than by reading the module for the absence of an import, because an
    # import that existed and was unread would pass the second test and fail this one.
    remembered = prefs.black_background()
    try:
        prefs.set_black_background(not remembered)
        assert fbc.BLACK_BACKGROUND_S is False
    finally:
        prefs.set_black_background(remembered)
    assert prefs.black_background() == remembered


# ---------------------------------------------------------------- the arithmetic's own edges
def test_the_carpet_does_not_recover_its_own_closed_form_and_the_box_list_is_why():
    """**The number this row reports is a property of the box-size list as much as of the
    image**, and the Sierpinski carpet is the specimen that says so out loud.

    A three-level carpet has `D = log 8 / log 3 = 1.8928` exactly, and the count is exactly
    `8**k` at every box size that is a power of three — the reference measures **512** at 1 and
    **64** at 3. Fit those two points alone and the answer is the closed form to six digits.

    The default list `:33` remembers is `2,3,4,6,8,12,16,32,64`, which contains exactly **one**
    power of three; the other eight sizes straddle the self-similarity, the two largest cover
    the whole 27-pixel object and count 1 apiece, and the fitted slope comes back **1.5757**.
    ij1 fits all nine and reports it without a word.

    Not a defect in this transcription and not one in ij1 either: it is what *"boxes that are 2
    to 64 pixels wide"* means on an image smaller than 64. Asserted so that a reader who expects
    the closed form finds the reason here rather than in their own data.
    """
    measured = {r["state"]: as_double(r["d"]) for r in REFERENCE
                if r["group"] == "plot" and r["specimen"] == "carpet"}
    closed_form = math.log(8.0) / math.log(3.0)
    assert closed_form == pytest.approx(1.892789, abs=1e-6)
    assert measured["fg255"] == pytest.approx(1.575726, abs=1e-6)
    assert abs(measured["fg255"] - closed_form) > 0.3

    # The counts, read off the reference's `count` group rather than recomputed.
    per_size = {int(r["size"]): int(r["value"]) for r in REFERENCE
                if r["group"] == "count" and r["specimen"] == "carpet"
                and r["state"] == "fg255" and r["value"] != "-"}
    assert per_size[1] == 8 ** 3 and per_size[3] == 8 ** 2
    assert per_size[32] == per_size[64] == 1
    assert [s for s in fs.DEFAULT_SIZES if s in (1, 3, 9, 27)] == [3]

    # And the pipeline recovers the closed form from the two self-similar sizes it measured.
    exact = [1, 3]
    sums = np.array([np.float32(np.log(float(per_size[s]))) for s in exact], dtype=np.float32)
    _x, _p, d_exact, _label = fbc.fit_line(exact, sums)
    assert d_exact == pytest.approx(closed_form, abs=1e-6)


def test_one_foreground_pixel_fits_a_slope_of_negative_zero():
    """The `dot` specimen: every box holds the one pixel, so every log-count is exactly 0.

    `doRegression:915` then divides a zero numerator by a positive denominator, `factor` is
    `+0.0`, and `D = -p[1]` is **negative zero** — which `IJ.d2s(D,4)` prints as `D=-0.0000`.
    A transcription that computed `D` as `0.0 - p[1]` would print `D=0.0000` and agree on
    every other specimen in the table.
    """
    row = next(r for r in REFERENCE
               if r["group"] == "plot" and r["specimen"] == "dot" and r["state"] == "fg255")
    d = as_double(row["d"])
    assert d == 0.0 and math.copysign(1.0, d) == -1.0
    assert row["label"] == "D=-0.0000"
    _x, params, our_d, our_label = fbc.fit_line(
        [2, 3, 4, 6, 8, 12, 16, 32, 64], np.zeros(9, dtype=np.float32))
    assert params[1] == 0.0 and math.copysign(1.0, our_d) == -1.0
    assert our_label == "D=-0.0000"


def test_the_fitter_drops_a_nan_pair_and_keeps_an_infinity():
    """`CurveFitter:162`'s test is `isNaN(xData[jj] + yData[jj])`, so the pair goes and the
    infinity stays — and a `-Infinity` is exactly what `(float)Math.log(0)` would produce.

    No specimen can make one (`count` returns at least 1 for a roi `FindMargins` found), which
    is why the `fit` group reaches it directly. The kept infinity poisons the offset to
    `-Infinity` and the residual to `NaN`, and ij1 reports that rather than refusing.
    """
    nan_row = next(r for r in REFERENCE if r["group"] == "fit" and r["arg"] == "nanpair")
    inf_row = next(r for r in REFERENCE if r["group"] == "fit" and r["arg"] == "neginf")
    assert nan_row["counts"] == "3", "one of four pairs dropped"
    assert inf_row["counts"] == "3", "nothing dropped: -Infinity is not a NaN"
    params = [as_double(v) for v in inf_row["params"].split("|")]
    assert params[0] == float("-inf") and params[1] == 0.0 and math.isnan(params[2])


def test_the_straight_line_fit_is_the_only_one_and_the_rest_name_the_minimizer():
    """`CurveFitter.doFit:214-218` against `:219-245`, as the two exceptions they become here.

    `:201`'s range check is **above** the refusal, so an out-of-range fit type is ij1's
    `IllegalArgumentException` and an in-range unbuilt one is a `NotTranscribed`. A
    transcription that refused first would report a legal fit type and an illegal one the same
    way.
    """
    cf = curve_fitter.CurveFitter([1.0, 2.0], [1.0, 2.0])
    with pytest.raises(ValueError, match="Invalid fit type"):
        cf.do_fit(len(curve_fitter.FIT_LIST))
    with pytest.raises(ValueError, match="Invalid fit type"):
        cf.do_fit(-1)
    with pytest.raises(NotTranscribed, match="ij.measure.Minimizer"):
        cf.do_fit(curve_fitter.POLY2)
    cf.do_fit(curve_fitter.STRAIGHT_LINE)
    assert cf.linear_regression_used is True
    assert cf.num_regression_params == cf.num_params == 2
    assert len(cf.get_params()) == 3, "numParams+1: the last element is the residual"


def test_the_residual_is_floored_rather_than_reported_as_zero():
    """`doRegression:928-929` — a perfect fit reports `2e-15` of the terms, not zero.

    Six terms of alternating sign, each large when the answer is near zero, so ij1 refuses to
    report a residual below 2e-15 of what built it. The `perfect` row of the `fit` group is a
    line through four exact points and its residual is positive.
    """
    row = next(r for r in REFERENCE if r["group"] == "fit" and r["arg"] == "perfect")
    params = [as_double(v) for v in row["params"].split("|")]
    assert params[:2] == [0.0, 2.0]
    assert 0.0 < params[2] < 1e-11


def test_the_system_table_takes_the_union_of_two_clicks_columns_and_zero_fills():
    """`doBoxCounts:227`'s table is the **system** one, so clicks accumulate.

    Two clicks with different box-size lists leave a table whose columns are the union — and
    the cells a click did not measure read **0**, not blank. That is `ResultsTable`'s own
    behaviour and not this row's, and it means the second row of a two-click table reports a
    box count of zero for a box size nobody counted.
    """
    rows = {r["state"]: r for r in REFERENCE if r["group"] == "rt"}
    assert rows["click1"]["headings"] == " |Label|C2|C4|C8"
    assert rows["click2"]["headings"] == " |Label|C2|C4|C8|C3|C9"
    assert rows["click2"]["value"].split("|")[2:5] == ["0", "0", "0"]
    assert rows["click2"]["value"].split("|")[5:] == ["64", "8"]
    assert rows["after plot"]["headings"].endswith("|D")
    # The leading empty heading is the row-number column `show("Results")` turns on
    # (`results_table.show`, `:1074-1075`) — a table shown as "Results" grows it and a table
    # nothing ever showed does not, so its presence here is `getColumnHeadings`' own.
    assert rows["click1"]["headings"].split("|")[0] == " "


def test_the_state_the_rt_group_normalises_is_the_state_a_fresh_import_gives():
    """`fractal_box_counter_survey._rt_row` sets two display fields before it measures, and
    **this is what stops that normalisation hiding a change.**

    The oracle measured the system `ResultsTable` as `Analyzer`'s static initialiser leaves it:
    row numbers on, precision 3. The survey sets those two explicitly because a 9,000-test
    process shares the singleton and `analyzer.set_results_table` can replace it with a table
    whose row numbers are off — but a normalisation nothing checks is a way to make a
    comparison agree with itself. So the initialiser is asserted from the source that performs
    it, and a fresh `ResultsTable()` is asserted to *not* be in that state, which is what makes
    the initialiser's line load-bearing rather than decorative.
    """
    from pyfiji.ij1 import analyzer, results_table

    source = io.open(ROOT / "src" / "pyfiji" / "ij1" / "analyzer.py",
                     encoding="utf-8", newline="").read()
    assert "_system_rt.show_row_numbers(True)" in source, (
        "the survey normalises to this line's effect; if it goes, the normalisation is "
        "asserting a state nothing produces")
    assert results_table.ResultsTable().show_row_numbers() is False, (
        "a bare table has row numbers off, so the initialiser above is what turns them on")
    assert fs.RT_PRECISION == 3 == analyzer.get_precision()
    # And `show_row_numbers(False)` is refused on the system table, which is why the survey's
    # restore is one-way (`ResultsTable.java:888-892`).
    rt = analyzer.get_results_table()
    rt.show_row_numbers(True)
    rt.show_row_numbers(False)
    assert rt.show_row_numbers() is True


def test_only_the_left_scan_is_bounded_and_the_empty_specimen_is_what_proves_it():
    """`FindMargins:112-115` is the one guard, and the other three loops need none.

    Measured rather than reasoned: `empty` at foreground 255 is the only row of the `margins`
    group that answers `false`, and every other row answers `true` with a rectangle — so no
    unguarded loop ran off any specimen, including the one that touches all four edges.
    """
    margins = [r for r in REFERENCE if r["group"] == "margins"]
    false_rows = [r for r in margins if r["value"] == "false"]
    assert len(false_rows) == 1
    assert (false_rows[0]["specimen"], false_rows[0]["fg"]) == ("empty", "255")
    assert false_rows[0]["note"] == fbc.NO_FOREGROUND_MESSAGE
    assert all(r["roi"] != "null" for r in margins if r["value"] == "true")
    edge = next(r for r in margins if r["specimen"] == "edge" and r["state"] == "fg255")
    assert edge["roi"] == "0,0,16,16", "the object touches all four edges"
