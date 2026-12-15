"""PyFiji's nine `Process ▸ Shadows` rows against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/shadows-reference.tsv` — 289 rows measured by
`tools/shadows_reference.js`, which drives `ij.plugin.filter.Shadows` and
`ImageProcessor.convolve3x3` under the bundled JRE's `jjs` with **no Fiji running and no
file opened**. Findings in `docs/wayfinder/shadows-rows.md`
([#433](https://github.com/aseeber/PyFiji/issues/433)).

Three tiers, failing differently on purpose, the arrangement `test_gaussian_blur.py`
established and `test_rank_filters.py` repeated:

- **Against the committed reference** — one test per group over every answerable cell,
  plus a test of the reference's own *shape*, because a reference that has quietly lost a
  column still reports that every cell agrees. Runs anywhere: both sides build the
  specimens from one recipe and each row carries the digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it, run as experiments on the committed table: break the rule, count the
  cells that move. A rule whose breach moves nothing is not a rule, and on this table
  **two of the five are exactly that from the menu rows alone** — which is the reason the
  oracle carries five kernels no menu row can produce.
- **The named absences** — the escape branch nothing headless can reach, the status count
  the oracle would not invent, and the one arm of this class that refuses.
"""
from __future__ import annotations

import pathlib
import sys
import time

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import shadows_survey as shs

from pyfiji.ij1 import (
    executer,
    float_processor,
    image_plus,
    image_processor,
    plugin_filter,
    shadows,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane

REF = shs.read_reference()
ENV = shs.read_env()
GROUPS = sorted({r["group"] for r in REF})

_TYPE = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
         24: image_plus.COLOR_RGB}


@pytest.fixture(autouse=True)
def _record_the_demos_waits_without_sleeping_them(monkeypatch):
    """`IJ.wait` records its argument and then really sleeps it (`ij.py`, `IJ.wait`).

    The demo loop waits fifty milliseconds a direction, 160 times a run, so each of the three
    demo runs in this module spent eight seconds on the clock and none of it on an answer.
    What is asserted is the *record* -- `IJ.waits == [50] * 160` -- and that is still written
    by the real `IJ.wait`; only the `time.sleep` beneath it is stood down, which is the same
    trade `test_the_escape_branch_is_a_condition_rather_than_a_gap` already makes.
    """
    monkeypatch.setattr(time, "sleep", lambda seconds: None)


def _plane(name):
    return Plane(shs.build(name), _TYPE[shs.SPECIMENS[name][0]])


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text."""
    out = []
    for row in rows:
        ours = shs.pyfiji_row(row)
        where = (f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                 f"/{row['kernel']}/{row['roi']}/{row['state']}")
        for column in shs.RESULT_COLUMNS:
            if row[column] != ours[column]:
                out.append(f"{where} {column}: ij1 {row[column]!r} "
                           f"!= PyFiji {ours[column]!r}")
    return out


# ---------------------------------------------------------------------------
# 1. Against the committed reference
# ---------------------------------------------------------------------------

def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """The join, asserted before any answer is compared against any other answer.

    Both languages build the specimens from `SPECIMENS`, and nothing is committed but the
    *answers*. So an edit to a fill would re-baseline 289 rows silently — every one of them
    still internally consistent and every one of them about a different image. `in_md5` is
    what makes that a red digest instead, and this test is where it is read.
    """
    for name in shs.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in REF if r["specimen"] == name}
        assert want, f"{name} is in the recipe and in no reference row"
        assert want == {shs.digest(shs.build(name))}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, over `RESULT_COLUMNS` of every row in it.

    Driven through `shadows_survey.pyfiji_row`, which is also what `--compare` uses — two
    spellings of *"what PyFiji answers"* is how a survey and a suite drift, and a drift
    here would read as ij1 having changed its mind.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows
    assert _divergences(rows) == []


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the population is pinned as well as the answers: the row count, the per-group
    counts, and the three lists whose *membership* is load-bearing rather than incidental.
    """
    assert len(REF) == 289
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {
        # eight directions x twelve specimens
        "direction": 96,
        # eight directions x four rectangles x three specimens big enough to hold them
        "roi": 96,
        # five kernels x twelve specimens, plus the same five over one rectangle
        "kernels": 65,
        # ten arguments x three image shapes
        "setup": 30,
        # one loop, with a snapshot and without
        "demo": 2,
    }
    assert tuple(sorted(shs.DIRECTIONS)) == tuple(sorted(shadows.KERNELS))
    assert set(shs.SPECIMEN_ORDER) == set(shs.SPECIMENS)
    # **The three shapes that are not a comfortable rectangle, named rather than counted.**
    # Each is one branch of the pointer arithmetic: a 1-wide image never advances the column
    # pointer, a 1-tall one never advances the row pointer, and a 3x5 has an interior of one
    # pixel. Dropping any of them leaves the table the same size and stops it testing the
    # clamp.
    assert {"column8", "row8", "tiny8"} <= set(shs.SPECIMEN_ORDER)
    assert shs.SPECIMENS["column8"][2] == 1 and shs.SPECIMENS["row8"][1] == 1
    # And the four pixel types, because `convolve3x3` is four overrides and a table that had
    # lost one would still be green.
    assert {shs.SPECIMENS[n][0] for n in shs.SPECIMEN_ORDER} == {8, 16, 32, 24}


def test_the_reference_header_is_the_columns_the_survey_names():
    """`COLUMNS` and the committed header, in order — the other half of the shape check."""
    with shs.REFERENCE.open(encoding="utf-8", newline="") as fh:
        header = fh.readline().rstrip("\n").split("\t")
    assert tuple(header) == shs.COLUMNS
    assert set(shs.RESULT_COLUMNS) < set(shs.COLUMNS)


def test_the_run_that_produced_the_reference_measured_ij1_and_not_this_machine():
    """The env table, which is the reference's own account of the JVM it was taken in.

    `prefs.loaded` is #89's rule: resolving some ij1 classes loads this machine's
    `IJ_Prefs.txt`, and a reference taken that way is about the machine. `ij.instance` is
    this oracle's own: with no `ImageJ` behind the JVM, `IJ.error` is a `System.out.println`
    (`IJ.java:816-817`) rather than a modal dialog — which is what made `Shadows Demo`'s
    refusal measurable at all instead of read off the source.
    """
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.ijPrefsSizeBefore"] == ENV["prefs.ijPrefsSizeAfter"] == "0"
    assert ENV["ij.instance"] == "null"
    assert ENV["macro.options"] == shs.MACRO_OPTIONS
    assert ENV["rows"] == "289" and ENV["rows.ok"] == "289" and ENV["rows.threw"] == "0"
    assert ENV["demo.iterations"] == str(shadows.DEMO_ITERATIONS)


# ---------------------------------------------------------------------------
# 2. The rules a reimplementation gets wrong with the reference in front of it
# ---------------------------------------------------------------------------
# Each is run as an experiment on the committed table: break the rule, count the cells that
# move. A rule whose breach moves nothing is not a rule on this evidence, and saying so is
# the point of running them rather than asserting them.

def _cells_moved(rows, answer):
    """How many `out_md5` cells of `rows` a wrong implementation would change."""
    moved = 0
    for row in rows:
        plane = _plane(row["specimen"])
        roi = None if row["roi"] == "-" else shs.ROIS[row["roi"]]
        if shs.digest(answer(plane, row, roi)) != row["out_md5"]:
            moved += 1
    return moved


def test_the_rounding_term_is_invisible_from_every_row_this_submenu_has():
    """**Every Shadows kernel sums to 1, so `(sum + scale/2)/scale` is `sum`.**

    This is the finding that decides how the reference had to be built. `convolve3x3`'s byte
    and short arms round (`ByteProcessor.java:551`, `ShortProcessor.java:728`) and its RGB
    arm does not (`ColorProcessor.java:1151`); with `scale == 1` the three agree exactly,
    and a transcription that dropped the rounding term, or added one to the RGB arm, or got
    Java's truncation backwards, would reproduce all 192 direction and roi rows.

    Measured here as the experiment: drop the rounding term from every arm and count.
    """
    assert all(sum(k) == 1 for k in shadows.KERNELS.values())
    rows = [r for r in REF if r["group"] in ("direction", "roi")]
    assert len(rows) == 192
    assert _cells_moved(rows, _unrounded) == 0, (
        "if this is not zero, a Shadows kernel has stopped summing to 1 and the "
        "`kernels` group is no longer the only evidence for the rounding term")
    # And the same breach over the kernels group, where it is the whole point: **15 of the
    # 65 rows move**, and the 15 are not spread evenly, which is the second half of the
    # finding. `_unrounded` passes the float and RGB specimens through untouched (neither
    # arm has a rounding term to drop), leaving 45 byte and short rows, and of those:
    #
    #     mean9   6 of 9 move     scale 9, so `scale/2` is 4 and every remainder above
    #                             half changes the answer
    #     big     6 of 9          scale 270, and the three that hold are the ones that
    #                             saturate at the ceiling either way
    #     neg4    3 of 9          scale -4, `scale/2` is **-2**, and the term points the
    #                             wrong way — the row a `round(sum/scale)` gets wrong
    #     zero    0 of 9          the sum is 0, so `if (scale==0) scale = 1` fires and
    #                             `scale/2` is 0. Immune, and here for that guard instead
    #     negsum  0 of 9          scale -1, so `scale/2` is 0 by truncation. Immune, and
    #                             here for the *sign* of the quotient instead
    #
    # So three of the five extra kernels reach the rounding term and two do not, which is
    # why five were needed rather than one.
    kernels = [r for r in REF if r["group"] == "kernels"]
    assert _cells_moved(kernels, _unrounded) == 15


def _unrounded(plane, row, roi):
    """`convolve3x3` with `(sum + scale/2)/scale` written as `sum/scale` — the mistake."""
    kernel = (shs.KERNELS[row["kernel"]] if row["kernel"] in shs.KERNELS
              else shs.DIRECTIONS[row["kernel"]])
    scale = sum(kernel) or 1
    src = plane.pixels
    window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
    if plane.image_type in (image_plus.COLOR_RGB, image_plus.GRAY32):
        return image_processor.convolve3x3(plane, kernel, roi=roi).pixels
    out = np.array(src, copy=True)
    total = np.zeros((rh, rw), dtype=np.int64)
    for coefficient, values in zip(kernel, window, strict=False):
        total += coefficient * values.astype(np.int64)
    total = float_processor.java_int_div(total, scale)
    ceiling = 255 if plane.image_type == image_plus.GRAY8 else 65535
    out[ry:ry + rh, rx:rx + rw] = np.clip(total, 0, ceiling).astype(src.dtype)
    return out


def test_the_float_arm_divides_by_a_reciprocal_and_a_plain_divide_is_not_the_same_number():
    """`scale = 1f/scale` at `FloatProcessor.java:596`, and `1f/9f` is not a ninth.

    The experiment is `sum / ksum` against `sum * float32(1/ksum)` over the float rows of
    the `kernels` group. It moves cells, which is what makes the reciprocal a rule; every
    float row of the *direction* group has `ksum == 1`, where the two spellings are equal.
    """
    def plain_divide(plane, row, roi):
        kernel = shs.KERNELS[row["kernel"]]
        scale = np.float32(sum(kernel) or 1)
        src = float_processor.java_float(plane.pixels)
        out = np.array(src, dtype=np.float32, copy=True)
        window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
        total = np.float32(kernel[0]) * window[0]
        for coefficient, values in zip(kernel[1:], window[1:], strict=False):
            total = float_processor.java_float(total + np.float32(coefficient) * values)
        out[ry:ry + rh, rx:rx + rw] = float_processor.java_float(total / scale)
        return out

    floats = [r for r in REF if r["group"] == "kernels" and r["bits"] == "32"]
    assert len(floats) == 10
    assert _cells_moved(floats, plain_divide) > 0


def test_the_rgb_arm_leaves_the_border_ring_alone_and_the_grey_arms_do_not():
    """`ColorProcessor.java:1122` loops `yMin..yMax`, which is the interior.

    Not an experiment but a direct reading of the committed answers: on an RGB specimen the
    outer ring of the output equals the outer ring of the input, and on the 8-bit specimen
    of the same shape it does not. Both are `plain8`-sized, both take `north`, and the two
    disagree about which pixels a shadow touches.
    """
    for name, border_moves in (("rgb", False), ("plain8", True)):
        before = shs.build(name)
        after = image_processor.convolve3x3(_plane(name),
                                            shadows.KERNELS["north"]).pixels
        ring = np.ones(before.shape, dtype=bool)
        ring[1:-1, 1:-1] = False
        assert np.array_equal(after[ring], before[ring]) is not border_moves
        # And the interior moves in both, so the RGB row is not simply a no-op.
        assert not np.array_equal(after[1:-1, 1:-1], before[1:-1, 1:-1])


def test_the_window_clamps_by_replication_and_a_zero_pad_would_be_a_different_image():
    """`max(x-1,0), x, min(x+1,w-1)` — what the three pointers compute.

    The experiment is the other plausible edge rule: treat outside as zero. **36 of the 48
    8-bit direction rows move, and the twelve that do not are the reason this is a test
    rather than an assertion.** All eight `impulse8` rows hold, because that specimen's
    background *is* zero and there the two rules agree; and exactly two of the eight hold on
    each of the one-pixel specimens — `north` and `south` on `row8`, `east` and `west` on
    `column8`. Those four are the kernels whose outer row (or column) coefficients cancel:
    `north` is `1 2 1 / 0 1 0 / -1 -2 -1`, so on a one-row image replication makes the top
    and bottom contributions equal and opposite and a zero pad makes them both nothing.
    Same answer, two different reasons, and a transcription with the wrong edge rule would
    still pass on those four.
    """
    def zero_padded(plane, row, roi):
        kernel = shadows.KERNELS[row["arg"]]
        src = plane.pixels.astype(np.int64)
        padded = np.zeros((src.shape[0] + 2, src.shape[1] + 2), dtype=np.int64)
        padded[1:-1, 1:-1] = src
        total = np.zeros(src.shape, dtype=np.int64)
        for i, coefficient in enumerate(kernel):
            dy, dx = divmod(i, 3)
            total += coefficient * padded[dy:dy + src.shape[0], dx:dx + src.shape[1]]
        return np.clip(total, 0, 255).astype(np.uint8)

    rows = [r for r in REF if r["group"] == "direction" and r["bits"] == "8"
            and r["roi"] == "-"]
    assert len(rows) == 48
    assert _cells_moved(rows, zero_padded) == 36
    held = [r for r in rows if shs.digest(
        zero_padded(_plane(r["specimen"]), r, None)) == r["out_md5"]]
    assert {(r["specimen"], r["arg"]) for r in held} == (
        {("impulse8", d) for d in shadows.KERNELS}
        | {("row8", "north"), ("row8", "south"),
           ("column8", "east"), ("column8", "west")})


def test_a_one_pixel_wide_image_collapses_the_window_instead_of_reading_off_the_array():
    """`column8` and `row8`, and what they are for.

    With `width == 1` the test `x<width-1` is false on every step, so all three columns of
    the window are column 0 and the nine coefficients multiply three distinct pixels. The
    consequence is checkable without the reference: a kernel whose rows sum to zero
    annihilates a 1-wide image, whatever its pixels are, because each row's three
    coefficients meet the same value.
    """
    rows_sum_zero = (1, -2, 1, 2, -4, 2, 1, -2, 1)
    plane = _plane("column8")
    out = image_processor.convolve3x3(plane, rows_sum_zero)
    assert out.pixels.shape == (6, 1)
    assert np.array_equal(out.pixels, np.zeros((6, 1), dtype=np.uint8))
    # The transposed statement on the 1-tall specimen, with the columns summing to zero.
    columns_sum_zero = (1, 2, 1, -2, -4, -2, 1, 2, 1)
    out = image_processor.convolve3x3(_plane("row8"), columns_sum_zero)
    assert np.array_equal(out.pixels, np.zeros((1, 6), dtype=np.uint8))


def test_the_impulse_response_is_the_kernel_and_that_is_how_the_kernels_were_checked():
    """`impulse32` recovers all nine coefficients exactly, because floats do not clamp.

    A 3x3 *correlation* of a lone 1.0 puts `k[i]` at the offset opposite the one `k[i]`
    reads from, so the 3x3 patch around the spike is the kernel rotated by 180 degrees.
    This is the one test here that checks the **numbers** in `shadows.KERNELS` against ij1
    rather than against `Shadows.java` as read — the reference measured it, and the
    reference's `impulse32` rows are what this reads back.

    It does not work on the other three impulses, and that is the second half of the
    reading: every Shadows kernel has negative coefficients, and the byte, short and RGB
    arms clamp them to zero.
    """
    for name, kernel in shadows.KERNELS.items():
        out = image_processor.convolve3x3(_plane("impulse32"), kernel).pixels
        patch = out[2:5, 2:5]
        assert np.array_equal(patch, np.array(kernel, dtype=np.float32
                                              ).reshape(3, 3)[::-1, ::-1]), name
    clamped = image_processor.convolve3x3(_plane("impulse8"),
                                          shadows.KERNELS["north"]).pixels
    assert clamped[2:5, 2:5].min() == 0 and min(shadows.KERNELS["north"]) == -2


# ---------------------------------------------------------------------------
# 3. The rows, the class, and the named absences
# ---------------------------------------------------------------------------

def test_the_nine_rows_are_registered_and_every_one_of_them_is_built():
    """The registration the backlog reads: nine labels, one command, no gaps.

    `command_survey.classify_row` asks `executer.COMMANDS` for the label and then
    `is_built` for the arm, so a label in `MENU_ROWS` and not in `BUILT_LABELS` reads as
    `an unbuilt arm` and stays in the backlog. All nine are in both.
    """
    assert len(shadows.MENU_ROWS) == 9
    assert shadows.BUILT_LABELS == tuple(shadows.MENU_ROWS)
    assert not hasattr(shadows, "MENU_GAPS")
    for label, arg in shadows.MENU_ROWS.items():
        assert executer.COMMANDS[label] == (shadows.Shadows, arg)
        assert executer.is_built(shadows.Shadows, label)
    # The eight directions plus `demo`, and the arguments are `IJ_Props.txt`'s own words.
    assert set(shadows.MENU_ROWS.values()) == set(shadows.KERNELS) | {"demo"}


def test_every_direction_row_goes_through_the_runner_and_writes_the_reference_pixels():
    """The click path, end to end — `PlugInFilterRunner(Shadows(), label, arg)`.

    Everything above this drives `shadows.north(plane)` or `Shadows.run` directly, which
    tests the arithmetic and says nothing about whether a **row** works: the runner is what
    finds the image, reads `setup`'s flags, decides the snapshot, calls `run` and writes the
    pixels back into the `ImagePlus`'s own store. `test_edm.drive`'s idiom, and
    `WindowManager.set_temp_current_image` is how the runner finds the image
    (`PlugInFilterRunner.java:47`).

    The expected pixels are the reference's, not a recomputation: each row's `out_md5` is
    what ij1 produced, so a runner that wrote the right array into the wrong place, or wrote
    nothing, fails here rather than in the arithmetic tests.
    """
    from pyfiji.ij1 import macro, plugin_filter_runner as pfr
    from pyfiji.ij1.window_manager import WindowManager

    wanted = {r["arg"]: r for r in REF
              if r["group"] == "direction" and r["specimen"] == "plain8"}
    assert len(wanted) == 8
    for label, arg in shadows.MENU_ROWS.items():
        if arg == "demo":
            continue
        imp = image_plus.ImagePlus.from_array("s", shs.build("plain8").copy())
        WindowManager.reset()
        WindowManager.set_temp_current_image(imp)
        IJ.logs.clear()
        macro.reset_abort()
        try:
            pfr.PlugInFilterRunner(shadows.Shadows(), label, arg)
        finally:
            WindowManager.set_temp_current_image(None)
        assert shs.digest(imp.processor().pixels) == wanted[arg]["out_md5"], label
        assert IJ.logs == [], label


def test_setup_returns_the_two_flags_and_refuses_exactly_one_of_thirty_combinations():
    """`setup:16` is a conjunction of three terms, so one row of nine can reach it.

    Read off the committed reference rather than re-derived: of the thirty
    argument-by-image-shape rows, twenty-nine return `DOES_ALL + SUPPORTS_MASKING` and one
    returns `DONE` with `IJ.error`'s message beside it. That one is `demo` on a
    seventeen-slice stack, which is `command-effects.a.tsv:281`'s cell measured a second
    way.
    """
    setups = [r for r in REF if r["group"] == "setup"]
    refused = [r for r in setups if r["value"] != "95"]
    assert len(setups) == 30 and len(refused) == 1
    assert (refused[0]["arg"], refused[0]["state"]) == ("demo", "n17")
    assert refused[0]["value"] == str(plugin_filter.DONE) == "4096"
    assert refused[0]["note"] == "Shadows Demo does not work with stacks."
    assert (plugin_filter.DOES_ALL + plugin_filter.SUPPORTS_MASKING) == 95
    # **The misspelling is in the table because the class does not check.** `run`'s eight
    # `else if`s end without an `else` (`:42-49`), so a bad argument is a successful
    # no-op — which is worth a row precisely because it looks like it should be an error.
    bogus = [r for r in setups if r["arg"] == "notadirection"]
    assert len(bogus) == 3 and {r["value"] for r in bogus} == {"95"}
    unchanged = shadows.Shadows()
    unchanged.arg = "notadirection"
    plane = _plane("plain8")
    assert np.array_equal(unchanged.run(plane).pixels, plane.pixels)


def test_a_stack_click_asks_process_stack_and_a_single_image_does_not():
    """The one *dialog* a click on these rows can reach, and it is not this class's.

    `setup` ends in `IJ.setupDialog(imp, DOES_ALL+SUPPORTS_MASKING)`, whose stack arm is a
    modal `YesNoCancelDialog` — the same box `Gaussian Blur...` and every other `DOES_ALL`
    filter reaches. **Built as of [#620](https://github.com/aseeber/PyFiji/issues/620)**,
    so the three answers are driven here rather than a refusal: Cancel is
    `PlugInFilter.DONE`, Yes adds `DOES_STACKS`, No leaves the flag word alone.

    The reference could not measure it (a dialog is a window) and it is reachable here, so
    this is where it is pinned.
    """
    from pyfiji.ij1 import plugin_filter, yes_no_cancel_dialog

    stack = shs._image("plain8", 17)

    def press(button):
        yes_no_cancel_dialog.show_listener = lambda d: d.action_performed(button)

    press("cancel")
    assert shadows.Shadows().setup("north", stack) == plugin_filter.DONE
    press("yes")
    assert shadows.Shadows().setup("north", stack) == 95 | plugin_filter.DOES_STACKS
    press("no")
    assert shadows.Shadows().setup("north", stack) == 95
    assert shadows.Shadows().setup("north", shs._image("plain8", 1)) == 95
    assert shadows.Shadows().setup("north", None) == 95


def test_the_demo_loop_undoes_itself_only_when_the_runner_gave_it_a_snapshot():
    """`ip.reset()` at `Shadows.java:56` is a no-op without one, and usually there is none.

    `PlugInFilterRunner.java:243` snapshots for a `SUPPORTS_MASKING` filter only when the
    selection carries a mask, and `Shadows` asks for no `SNAPSHOT` flag — so the ordinary
    click composes 160 convolutions and the non-rectangular selection undoes each one. The
    two reference rows are those two answers, and they are nothing alike.
    """
    rows = {r["state"]: r for r in REF if r["group"] == "demo"}
    assert set(rows) == {"snapshot", "nosnapshot"}
    assert rows["snapshot"]["out_md5"] == rows["snapshot"]["in_md5"], (
        "with a snapshot every direction is reset, so the loop ends where it started")
    assert rows["nosnapshot"]["out_md5"] != rows["nosnapshot"]["in_md5"]
    # The loop's shape, which is a **reading of the source and not a measurement**: the
    # oracle left `value` empty rather than invent a status count no `ImageJ`-less JVM
    # records. Eight `update` calls per iteration (`:28-35`) over `iterations = 20` (`:25`).
    assert rows["snapshot"]["value"] == rows["nosnapshot"]["value"] == "-"
    assert shadows.DEMO_ITERATIONS == 20
    assert len(shadows.DEMO_ORDER) == 8
    before = len(IJ.statuses), len(IJ.waits)
    shadow = shadows.Shadows()
    shadow.setup("demo", shs._image("tiny8", 1))
    shadow.run(_plane("tiny8"))
    assert len(IJ.statuses) - before[0] == 8 * shadows.DEMO_ITERATIONS == 160
    assert IJ.waits[before[1]:] == [50] * 160


def test_the_demo_walks_a_third_order_and_it_is_neither_the_menus_nor_the_classs():
    """Three orders for eight directions, and only one of them decides the pixels.

    `IJ_Props.txt:256-263` lists them clockwise from north for the menu; `Shadows.java`
    declares the methods `north south east west northwest southeast northeast southwest`;
    and `run`'s demo arm (`:28-35`) walks them clockwise. The first and the third agree and
    the second does not — which is easy to read past, and would silently change the demo's
    answer.
    """
    assert shadows.DEMO_ORDER == tuple(shadows.MENU_ROWS.values())[:8]
    assert tuple(shadows.KERNELS) == ("north", "south", "east", "west",
                                      "northwest", "southeast", "northeast", "southwest")
    assert tuple(shadows.KERNELS) != shadows.DEMO_ORDER


def test_the_escape_branch_is_a_condition_rather_than_a_gap(monkeypatch):
    """`:36-39`'s `if (IJ.escapePressed()) { IJ.beep(); break; }`.

    Written out and unreachable in an ordinary headless run, which is `rank_filters.run`'s
    `ip.reset()` arm and the same argument: the flag is written by a key press and nothing
    in a test presses a key. It is not a `NotTranscribed` — the day the UI can set the flag
    the loop already stops — so the assertion is that setting it *does* stop it.

    **Setting it before the call proves nothing, and that is worth a line**: `:26`'s
    `IJ.resetEscape()` is the loop's own first statement, so a flag set beforehand is
    cleared and all twenty iterations run. The press has to land *during* the loop, which is
    what it would do in ij1 — so the press here is a `IJ.wait` that sets it, standing in for
    the fifty milliseconds ij1 spends waiting for exactly this.
    """
    real_wait = IJ.wait
    pressed = []

    def wait(msecs):
        real_wait(0)                         # record the call, sleep for none of it
        IJ.waits[-1] = msecs
        if not pressed:
            pressed.append(True)
            IJ._escape_pressed = True

    monkeypatch.setattr(IJ, "wait", wait)
    IJ.reset_escape()
    assert IJ.escape_pressed() is False
    beeps, statuses = IJ.beeps, len(IJ.statuses)
    shadow = shadows.Shadows()
    shadow.setup("demo", shs._image("tiny8", 1))
    try:
        shadow.run(_plane("tiny8"))
    finally:
        IJ.reset_escape()
    # The flag is set inside the **first** `update`, and the test is only reached at the end
    # of the iteration (`:36`), so all eight directions of that iteration run and the loop
    # then breaks: eight status lines, one beep, nineteen iterations never started.
    assert len(IJ.statuses) - statuses == 8
    assert IJ.beeps - beeps == 1


def test_convolve3x3_dispatches_by_pixel_type_and_the_four_arms_disagree():
    """`ImageProcessor.java:2259` is abstract and the four overrides are four answers.

    The smallest image that says so: a 5x5 of zeros with a single **5** in the middle, under
    `mean9`. Every window that contains the spike sums to 5, and 5 is below half of 9 — so
    the byte arm's `(5+4)/9` is **1** and the RGB arm's `5/9` is **0**, on the same pixels,
    with the same kernel, differing only in how the image was typed. Nine pixels apart on an
    image of twenty-five.

    The border is the other difference and needs no arithmetic at all: the grey arm writes
    it from a replicated edge, the RGB arm does not write it.
    """
    grey = np.zeros((5, 5), dtype=np.uint8)
    grey[2, 2] = 5
    as_byte = image_processor.convolve3x3(
        Plane(grey, image_plus.GRAY8), shs.KERNELS["mean9"]).pixels
    as_rgb = image_processor.convolve3x3(
        Plane((grey.astype(np.uint32) * 0x010101) | 0xFF000000, image_plus.COLOR_RGB),
        shs.KERNELS["mean9"]).pixels
    rgb_blue = (as_rgb & 0xFF).astype(np.uint8)
    assert as_byte[1:4, 1:4].tolist() == [[1, 1, 1], [1, 1, 1], [1, 1, 1]]
    assert rgb_blue[1:4, 1:4].tolist() == [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
    # And the border, which needs a second image: the spike above is three pixels from the
    # edge and so cannot reach it. A step does — row 0 is 0 and rows 1..4 are 90, so the
    # replicated window at `(0,0)` is three zeros, three zeros and three 90s, and `270/9` is
    # 30. The grey arm writes that 30; the RGB arm never visits the pixel.
    step = np.full((5, 5), 90, dtype=np.uint8)
    step[0] = 0
    step_byte = image_processor.convolve3x3(
        Plane(step, image_plus.GRAY8), shs.KERNELS["mean9"]).pixels
    step_rgb = image_processor.convolve3x3(
        Plane((step.astype(np.uint32) * 0x010101) | 0xFF000000, image_plus.COLOR_RGB),
        shs.KERNELS["mean9"]).pixels
    assert step_byte[0].tolist() == [30, 30, 30, 30, 30]
    assert (step_rgb[0] & 0xFF).tolist() == step[0].tolist() == [0, 0, 0, 0, 0]


def test_java_int_div_truncates_toward_zero_where_python_floors():
    """`float_processor.java_int_div`, the helper the rounding term needs.

    JLS §15.17.2. Asserted on its own as well as through the rows, because the rows reach
    it only through kernels the menu does not carry and a helper whose only witness is a
    table is a helper nobody can read.
    """
    assert int(float_processor.java_int_div(-7, 2)) == -3 == -(7 // 2) + 0
    assert -7 // 2 == -4, "Python floors, which is the mistake this exists to avoid"
    assert int(float_processor.java_int_div(7, -2)) == -3
    assert int(float_processor.java_int_div(-7, -2)) == 3
    assert int(float_processor.java_int_div(-1, 2)) == 0, (
        "`scale/2` for the `negsum` kernel, and it is zero rather than minus one")
    assert int(float_processor.java_int_div(-4, 2)) == -2
    assert np.array_equal(float_processor.java_int_div(np.array([-5, 5]), 2),
                          np.array([-2, 2]))
