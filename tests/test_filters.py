"""PyFiji's six `ij.plugin.filter.Filters` rows against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/filters-reference.tsv` — 377 rows measured by
`tools/filters_reference.js`, which drives `ij.plugin.filter.Filters`, the five
`ImageProcessor` doors underneath it and one `GenericDialog` under the bundled JRE's `jjs`
with **no Fiji running and no file opened**. Findings in `docs/wayfinder/filters-rows.md`
([#427](https://github.com/aseeber/PyFiji/issues/427)).

Three tiers, failing differently on purpose, the arrangement `test_shadows.py` repeated from
`test_gaussian_blur.py`:

- **Against the committed reference** — one test per group over every answerable cell, plus
  a test of the reference's own *shape*, because a reference that has quietly lost a column
  still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it, run as experiments on the committed table: break the rule, count the cells
  that move. Three of the six moved cells the first time they were run and **two of them
  were the transcription's own bugs**, which is the argument for running an experiment
  rather than writing down a rule.
- **The named absences** — the dialog arm no headless oracle can reach, the three `filter`
  types and ten `filterRGB` operations that still refuse, and the `IJ.register` call that
  records rather than stores.
"""
from __future__ import annotations

import contextlib
import hashlib
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import filters_survey as fs

from pyfiji.ij1 import (
    byte_processor,
    color_processor,
    executer,
    filters,
    float_processor,
    fonts,
    image_plus,
    image_processor,
    macro,
    plugin_filter,
    prefs,
    short_processor,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane

REF = fs.read_reference()
ENV = fs.read_env()
GROUPS = sorted({r["group"] for r in REF})

_TYPE = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
         24: image_plus.COLOR_RGB}


def _plane(name):
    return Plane(fs.build(name), _TYPE[fs.SPECIMENS[name][0]])


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text."""
    out = []
    for row in rows:
        ours = fs.pyfiji_row(row)
        where = (f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                 f"/{row['state']}/{row['roi']}")
        for column in fs.RESULT_COLUMNS:
            if row[column] != ours[column]:
                out.append(f"{where} {column}: ij1 {row[column]!r} "
                           f"!= PyFiji {ours[column]!r}")
    return out


@contextlib.contextmanager
def _swapped(module, name, value):
    """One module attribute replaced for the body — the experiments' only mechanism.

    Patching rather than re-deriving, so an experiment runs through
    `filters_survey.pyfiji_row` exactly as the honest comparison does: what a breach changes
    is then a property of the transcription and not of a second implementation written to
    demonstrate the point.
    """
    before = getattr(module, name)
    setattr(module, name, value)
    try:
        yield
    finally:
        setattr(module, name, before)


def _cells_moved(rows, module, name, value):
    """How many `out_md5` cells of `rows` move with `module.name` replaced."""
    moved = 0
    with _swapped(module, name, value):
        for row in rows:
            if fs.pyfiji_row(row)["out_md5"] != row["out_md5"]:
                moved += 1
    return moved


# ---------------------------------------------------------------------------
# 1. Against the committed reference
# ---------------------------------------------------------------------------

def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """The join, asserted before any answer is compared against any other answer.

    Both languages build the specimens from `SPECIMENS`, and nothing is committed but the
    *answers*. So an edit to a fill would re-baseline 377 rows silently — every one of them
    still internally consistent and every one of them about a different image. `in_md5` is
    what makes that a red digest instead.
    """
    for name in fs.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in REF if r["specimen"] == name}
        assert want, f"{name} is in the recipe and in no reference row"
        assert want == {fs.digest(fs.build(name))}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, over `RESULT_COLUMNS` of every row in it.

    Driven through `filters_survey.pyfiji_row`, which is also what `--compare` uses — two
    spellings of *"what PyFiji answers"* is how a survey and a suite drift, and a drift here
    would read as ij1 having changed its mind.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows
    assert _divergences(rows) == []


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the population is pinned as well as the answers: the row count, the per-group counts,
    and the lists whose *membership* is load-bearing rather than incidental.
    """
    assert len(REF) == 377
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {
        # seven arguments (the six rows and one that names nothing) x fifteen specimens
        "row": 105,
        # the same seven x four rectangles x one specimen of each pixel type
        "roi": 112,
        # the same seven x the four typed specimens, with a line selection on the image
        "noroi": 28,
        # five ImageProcessor methods x fifteen specimens
        "door": 75,
        # seven arguments x three image shapes
        "setup": 21,
        # three standard deviations x the two noise rows
        "sd": 6,
        # six settings-and-window combinations x two 16-bit and two 32-bit specimens
        "invert16": 24,
        # two specimens x three slices reached
        "stack": 6,
    }
    assert tuple(fs.ARGUMENTS) == tuple(filters.MENU_ROWS.values())
    assert set(fs.SPECIMEN_ORDER) == set(fs.SPECIMENS)
    # **The four shapes that are not a comfortable rectangle, named rather than counted.**
    # `column8` and its three siblings are the `if (width>1)` guards; `row8` is the shape
    # where the guard does *not* fire and the interior bounds collapse instead. Dropping any
    # of them leaves the table smaller and stops it testing a branch.
    assert {"column8", "column16", "column32", "columnRGB", "row8"} <= set(fs.SPECIMENS)
    for one_wide in ("column8", "column16", "column32", "columnRGB"):
        assert fs.SPECIMENS[one_wide][2] == 1, one_wide
    assert fs.SPECIMENS["row8"][1] == 1
    # And the four pixel types, because every door here is four overrides and a table that
    # had lost one would still be green.
    assert {fs.SPECIMENS[n][0] for n in fs.SPECIMEN_ORDER} == {8, 16, 32, 24}
    # `alphaRGB` is the only specimen with a non-opaque pixel, and four rows' answer to it
    # is the same for four different reasons — see `color_processor.filter_rgb`.
    assert any((v[4] >> 24) != 0xFF for v in fs.SPECIMENS["alphaRGB"][3])


def test_the_reference_header_is_the_columns_the_survey_names():
    """`COLUMNS` and the committed header, in order — the other half of the shape check."""
    with fs.REFERENCE.open(encoding="utf-8", newline="") as fh:
        header = fh.readline().rstrip("\n").split("\t")
    assert tuple(header) == fs.COLUMNS
    assert set(fs.RESULT_COLUMNS) < set(fs.COLUMNS)
    # `range` is this table's addition over `shadows-reference.tsv`'s sixteen columns, and
    # it is in the diffed set rather than in the shape set: two of the six rows move the
    # display range on two of the four pixel types, and a table carrying only `out_md5`
    # would grade those blind.
    assert "range" in fs.RESULT_COLUMNS


def test_the_run_that_produced_the_reference_measured_ij1_and_not_this_machine():
    """The env table, which is the reference's own account of the JVM it was taken in.

    `prefs.loaded` is #89's rule: resolving some ij1 classes loads this machine's
    `IJ_Prefs.txt`, and a reference taken that way is about the machine. `macro.options` is
    this oracle's own and it is in force for the **whole** run rather than for one group,
    because this class has a `GenericDialog` inside `run` — the header of
    `tools/filters_reference.js` is the account of that.
    """
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.ijPrefsSizeBefore"] == ENV["prefs.ijPrefsSizeAfter"] == "0"
    assert ENV["ij.instance"] == "null"
    assert ENV["macro.options"] == fs.MACRO_OPTIONS
    assert ENV["rows"] == "377" and ENV["rows.ok"] == "377" and ENV["rows.threw"] == "0"
    assert ENV["random.seed"] == str(fs.RANDOM_SEED)
    assert float(ENV["add.sd"]) == filters.ADD_NOISE_SD


def test_setup_returns_ninety_three_on_every_row_and_never_refuses():
    """`DOES_ALL - DOES_8C + SUPPORTS_MASKING`, and `Filters` has no refusal of its own.

    All 21 `setup` rows carry the same `value` and an empty `note` — no `IJ.error` reached
    the mailbox on any of them — which is what makes these six rows specimen-dependent at
    every tier and gives the class no invariant cell to reproduce. The number is asserted
    against the flag arithmetic rather than typed, because 93 on its own says nothing; what
    says something is that it is `Shadows`' 95 minus the 8-bit-colour bit.
    """
    ninety_three = (plugin_filter.DOES_ALL - plugin_filter.DOES_8C
                    + plugin_filter.SUPPORTS_MASKING)
    assert ninety_three == 93
    assert ninety_three == (plugin_filter.DOES_ALL
                            + plugin_filter.SUPPORTS_MASKING) - plugin_filter.DOES_8C
    rows = [r for r in REF if r["group"] == "setup"]
    assert len(rows) == 21
    assert {r["value"] for r in rows} == {str(ninety_three)}
    assert {r["note"] for r in rows} == {"-"}


def test_the_stack_groups_finding_is_that_five_of_its_six_rows_do_not_move():
    """`Filters.java:38`'s three-term guard, read off the committed cells.

    The `value` cell is the image's display range after the slice the row names. The window
    `filters_survey.STACK_WINDOW` sets is in force for every row of the 8-bit control and
    for the first two slices of the 16-bit one; the sixth row is the only place
    `imp.resetDisplayRange()` is reached, and it reports the specimen's own extremes.

    Asserted off the reference rather than recomputed, because the point is that ij1 does
    this and not that PyFiji agrees — the agreement is `test_every_answerable_cell` above.
    """
    windowed = f"{fs.hex64(fs.STACK_WINDOW[0])}/{fs.hex64(fs.STACK_WINDOW[1])}"
    rows = {(r["specimen"], r["state"]): r["value"]
            for r in REF if r["group"] == "stack"}
    assert len(rows) == 6
    moved = {k: v for k, v in rows.items() if v != windowed}
    assert set(moved) == {("impulse16", "3")}
    # `impulse16` is zeros and one 1000, so the reset lands on 0..1000 — which is neither
    # the window nor anything a transcription could have produced by leaving the window
    # alone. 8-bit never reaches the arm whatever the slice, which is the control.
    assert moved[("impulse16", "3")] == f"{fs.hex64(0.0)}/{fs.hex64(1000.0)}"
    assert all(v == windowed for (spec, _), v in rows.items() if spec == "impulse8")


def test_the_two_noise_rows_are_not_the_same_row_with_a_dialog():
    """`Add Noise` is a literal and `Add Specified Noise...` is a remembered static.

    The `sd` group's six rows are three standard deviations typed into the dialog, each
    followed by an `Add Noise` row that reads the static without being able to move it. The
    finding is in the `value` column: `add`'s three rows report 40, 0 and 0 — the numbers
    the `noise` row before each of them typed — while its *pixels* are the same 25.0 noise
    every time.

    So the two menu rows agree only while nobody has opened the dialog, and the divergence
    survives a restart because `Prefs.java:506` writes the static out.
    """
    rows = {(r["arg"], r["state"]): r for r in REF if r["group"] == "sd"}
    assert len(rows) == 6
    assert [rows[("noise", s)]["value"] for s in fs.SD_STATES] == [
        fs.hex64(40.0), fs.hex64(0.0), fs.hex64(0.0)]
    assert [rows[("add", s)]["value"] for s in fs.SD_STATES] == [
        fs.hex64(40.0), fs.hex64(0.0), fs.hex64(0.0)]
    # `add`'s three rows are pixel-identical to each other, because `ip.noise(25.0)` cannot
    # see the static. `noise`'s three are not.
    assert len({rows[("add", s)]["out_md5"] for s in fs.SD_STATES}) == 1
    assert len({rows[("noise", s)]["out_md5"] for s in fs.SD_STATES}) == 2
    # And the pair that are equal are `0` and `none`: a standard deviation of zero rounds
    # every draw to zero, so the pixels do not move — and neither does the third row, which
    # inherited that zero rather than typing one.
    assert (rows[("noise", "0")]["out_md5"] == rows[("noise", "none")]["out_md5"]
            == rows[("noise", "0")]["in_md5"])


# ---------------------------------------------------------------------------
# 2. The rules a reimplementation gets wrong with the reference in front of it
# ---------------------------------------------------------------------------
# Each is run as an experiment on the committed table: break the rule, count the cells that
# move. A rule whose breach moves nothing is not a rule on this evidence, and saying so is
# the point of running them rather than asserting them.

def test_the_float_blur_multiplies_by_a_reciprocal_where_a_divide_would_do():
    """`(v1+…+v9)*0.11111111f` at `FloatProcessor.java:627`, and **the literal is a ninth**.

    Two claims a reader would run together and one of them is false. The *constant* is
    exactly `np.float32(1)/np.float32(9)` — ij1's eight decimal ones round to the same
    float32 as a ninth — so a transcription that typed `1/9` gets the identical number and
    the truncated literal costs nothing.

    What is load-bearing is that the sum is **multiplied** by it rather than divided by 9:
    `x * (1/9)` and `x / 9` differ by a unit in the last place on some float32 inputs. The
    experiment is exactly that substitution over every 32-bit row that reaches the arm.
    """
    assert float_processor.BLUR_MORE_SCALE == np.float32(1) / np.float32(9)
    assert float_processor.BLUR_MORE_SCALE.view(np.uint32) == np.float32(1 / 9).view(
        np.uint32)
    rows = [r for r in REF
            if fs.SPECIMENS[r["specimen"]][0] == 32
            and ((r["group"] in ("row", "roi", "noroi") and r["arg"] == "smooth")
                 or (r["group"] == "door" and r["door"] == "smooth"))]
    assert rows, "no 32-bit smooth row in the reference"

    class _Divide:
        """A stand-in for the scale that turns `sum * scale` into `sum / 9`."""

        def __rmul__(self, total):
            return float_processor.java_float(total / np.float32(9))

    assert _cells_moved(rows, float_processor, "BLUR_MORE_SCALE", _Divide()) > 0, (
        "a float32 multiply by the reciprocal and a float32 divide by 9 agreed on every "
        "row here, so this table is no longer evidence for the multiply")


def test_the_byte_sobel_truncates_where_the_byte_mean_rounds():
    """`(int)Math.sqrt(...)` at `ByteProcessor.java:605`, against `(p1+…+p9+4)/9` at `:600`.

    **Two arms of one switch, and they round in opposite directions.** A transcription that
    reached for `round` on both — or for `floor` on both, which is the same thing here
    because a square root is never negative — would be right about `BLUR_MORE` and wrong
    about `FIND_EDGES` on every pixel whose gradient magnitude has a fractional part above a
    half. The experiment replaces the cast with `Math.round`'s rule and counts.
    """
    rows = [r for r in REF
            if fs.SPECIMENS[r["specimen"]][0] in (8, 24)
            and ((r["group"] in ("row", "roi", "noroi") and r["arg"] == "edge")
                 or (r["group"] == "door" and r["door"] == "findEdges"))]
    assert rows

    def _rounded(a):
        return np.asarray(np.floor(np.asarray(a, dtype=np.float64) + 0.5), dtype=np.int64)

    assert _cells_moved(rows, float_processor, "java_int", _rounded) > 0


def test_sharpens_kernel_sums_to_four_so_the_rounding_term_is_live_for_the_first_time():
    """`{-1,-1,-1,-1,12,-1,-1,-1,-1}` sums to **4**, where every `Shadows` kernel sums to 1.

    [#433](https://github.com/aseeber/PyFiji/issues/433) built `convolve3x3` and could not
    reach its `(sum + scale/2)/scale` rounding term from any row of the menu — that ticket's
    reference carries five kernels no row can produce for exactly that reason. This is the
    row that reaches it: `scale/2` is 2, and dropping the term moves pixels.

    The experiment replaces Java's integer division with one that ignores the term it is
    handed, which is the shape of the mistake: `sum // scale` instead of
    `(sum + scale/2) // scale`.
    """
    assert sum(image_processor.SHARPEN_KERNEL) == 4
    rows = [r for r in REF
            if fs.SPECIMENS[r["specimen"]][0] in (8, 16)
            and ((r["group"] in ("row", "roi", "noroi") and r["arg"] == "sharpen")
                 or (r["group"] == "door" and r["door"] == "sharpen"))]
    assert rows

    def _unrounded(a, b):
        """Java's `/` with the rounding term subtracted back out before the divide.

        `convolve3x3` hands this function `sum + scale/2` and a scale, so taking `scale/2`
        off again is exactly the `sum/scale` a transcription writes when it reads `:551` as
        one division rather than as a division and a rounding term. `b` is a scalar at every
        call site, which is `java_int_div`'s own contract.
        """
        a = np.asarray(a, dtype=np.int64) - int(b) // 2
        quotient = np.abs(a) // abs(int(b))
        return np.where((a < 0) != (b < 0), -quotient, quotient)

    assert _cells_moved(rows, float_processor, "java_int_div", _unrounded) > 0


def test_the_width_guard_is_why_a_one_pixel_wide_image_comes_back_untouched():
    """`if (width>1)` at `ImageProcessor.java:1634`, `:1640` and `:1649`.

    All four `column*` specimens are returned unchanged by `Smooth`, `Sharpen` and
    `Find Edges`, **including the RGB one** — which is the finding this ticket corrected:
    `ColorProcessor.findEdges` overrides the guarded method without a guard, and the arm it
    reaches puts the guard back by calling `r.findEdges()` on three `ByteProcessor`s.

    Read off the committed cells rather than experimented on, because the experiment would
    be *"remove a guard"* and what is interesting is not that removing it moves pixels but
    that ij1 keeps it on a path where the source says it does not.
    """
    rows = [r for r in REF
            if r["specimen"].startswith("column")
            and ((r["group"] == "row" and r["arg"] in ("smooth", "sharpen", "edge"))
                 or (r["group"] == "door"
                     and r["door"] in ("smooth", "sharpen", "findEdges")))]
    assert len(rows) == 24                     # 4 specimens x 3 rows x 2 groups
    for row in rows:
        assert row["out_md5"] == row["in_md5"], row
    # `row8` is one pixel **tall**, where no guard fires: the interior bounds collapse and
    # every pixel is written by `filterEdge`. So the shape that looks symmetric with
    # `column8` is the one where the answer moves.
    tall = [r for r in REF
            if r["specimen"] == "row8" and r["group"] == "row" and r["arg"] == "smooth"]
    assert len(tall) == 1 and tall[0]["out_md5"] != tall[0]["in_md5"]


def test_noise_rejects_and_redraws_where_a_clamp_would_pile_up_at_the_ends():
    """`do { … } while (!inRange)` at `ByteProcessor.java:883-890` — a truncated Gaussian.

    An out-of-range sum is **rejected and redrawn**, not clipped, so the number of draws
    behind a pixel depends on that pixel's value and every pixel after it in the walk sees a
    different stream. A clamp would agree on the pixels that never went out of range and
    diverge on everything downstream of the first one that did, which is why this experiment
    moves far more cells than the rule's own footprint.

    The experiment is `min(max(v,0),255)` in place of the loop, over the 8-bit and RGB noise
    rows — the two types whose specimens sit near an end.
    """
    rows = [r for r in REF
            if fs.SPECIMENS[r["specimen"]][0] in (8, 24)
            and ((r["group"] in ("row", "roi") and r["arg"] in ("add", "noise"))
                 or (r["group"] == "door" and r["door"] == "noise"))]
    assert rows

    def _clamped(pixels, standard_deviation, roi=None):
        rnd = image_processor._reseed()
        out = np.array(pixels, dtype=np.uint8, copy=True)
        height, width = out.shape
        x, y, w, h = ((0, 0, width, height) if roi is None
                      else tuple(int(v) for v in roi))
        for r in range(y, y + h):
            for c in range(x, x + w):
                ran = image_plus.java_round_to_int(
                    rnd.next_gaussian() * standard_deviation)
                out[r, c] = min(max(int(out[r, c]) + ran, 0), 255)
        return out

    assert _cells_moved(rows, byte_processor, "noise", _clamped) > 0


def test_a_line_selection_makes_all_six_rows_filter_the_whole_image():
    """`setup:22-24` and `run:32-33` — `noRoi`, and it is the only state `setup` computes.

    The `noroi` group sets a rectangle on the processor **and** a line on the image, so the
    row that answers is the one where `ip.resetRoi()` threw the rectangle away. Asserted as
    an identity against the `row` group, which had no selection at all: the two must produce
    the same pixels for every argument and specimen, and the `roi` group's `inner` rows must
    not.
    """
    by_key = {(r["group"], r["arg"], r["specimen"], r["roi"]): r for r in REF}
    checked = 0
    for arg in (*tuple(fs.ARGUMENTS), fs.UNKNOWN_ARGUMENT):
        for name in fs.ROI_SPECIMENS:
            whole = by_key[("row", arg, name, "-")]
            reset = by_key[("noroi", arg, name, "inner")]
            kept = by_key[("roi", arg, name, "inner")]
            assert reset["out_md5"] == whole["out_md5"], (arg, name)
            if arg != fs.UNKNOWN_ARGUMENT:
                # The argument that names nothing returns the plane untouched either way,
                # so it is the one pair that cannot discriminate — which is why it is
                # excluded here and included above.
                assert kept["out_md5"] != whole["out_md5"], (arg, name)
            checked += 1
    assert checked == 28


# ---------------------------------------------------------------------------
# 3. The named absences
# ---------------------------------------------------------------------------

def test_the_cancelled_dialog_is_the_one_arm_no_headless_oracle_can_reach():
    """`Filters.java:77-80`, and **this test is about PyFiji rather than about ij1**.

    `GenericDialog.showDialog` under macro options disposes without showing
    (`GenericDialog.java:1509-1512`) and `wasCanceled` is written only by the Cancel
    button's action listener, so no row of `filters-reference.tsv` can carry this arm. It is
    transcribed from source; what is asserted here is that the transcription's own two
    consequences hold — the slice is returned unchanged, and the flag stops every slice
    after it without asking again.

    Said in as many words because an assertion that looks like the others and is not one is
    the way a table stops meaning what it says.
    """
    shown = []

    def _cancel(gd):
        shown.append(gd.title)
        gd.was_canceled = True

    plane = _plane("impulse8")
    f = filters.Filters()
    f.setup("noise", fs._image("impulse8", 1))
    import pyfiji.ij1.generic_dialog as gd_module
    before = gd_module.show_listener
    before_measurer = gd_module.measurer
    # `tests/test_binner.py`'s measurer — ij1's own advances at `Dialog 12`, which is the
    # font a `GenericDialog` has. Needed because `show_dialog`'s non-macro arm lays the
    # dialog out before it shows it, and this is the one test here that takes that arm.
    gd_module.measurer = lambda: (lambda text: fonts.java_string_bounds_width(text, 12))
    gd_module.show_listener = _cancel
    try:
        first = f.run(plane)
        assert f.canceled is True
        assert first.pixels.tobytes() == plane.pixels.tobytes()   # :79, untouched
        second = f.run(plane)                                     # :70-71, no dialog
        assert second.pixels.tobytes() == plane.pixels.tobytes()
    finally:
        gd_module.show_listener = before
        gd_module.measurer = before_measurer
    assert shown == [filters.DIALOG_TITLE], "the dialog was shown once, on slice 1 only"


def test_the_snapshot_a_runner_hands_this_filter_equals_the_pixels_it_is_given():
    """The premise `filters.Filters._copy_mode` rests on, and it is not this class's alone.

    `Filters.run` sets the one-shot copy mode around three of its six arms (`:44`, `:51`,
    `:58`), so ij1's next `getPixelsCopy` hands back the *snapshot buffer* instead of
    allocating a copy. That is an allocation saved exactly while the two are equal, and this
    asserts they are: the runner snapshots immediately before `run`, and this filter writes
    nothing first.

    `tests/test_binary_rows.py`'s version of this test is the same assertion for #412's
    caller, and the two are separate on purpose — the premise is about *this* filter's
    statement order, and `Binary` and `Filters` reach the flag from different methods.

    A **non-rectangular** selection, because `PlugInFilterRunner.java:243` snapshots for a
    `SUPPORTS_MASKING` filter only when the selection carries a mask. With a rectangle there
    is no snapshot at all and `_copy_mode` returns `None`, which is the ordinary case and
    the one every row of `filters-reference.tsv` was measured in.
    """
    from pyfiji.ij1 import image_plus, plugin_filter_runner as pfr, roi as roi_module
    from pyfiji.ij1.window_manager import WindowManager

    pixels = fs.build("plain8")
    seen = []

    class Recording(filters.Filters):
        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            seen.append((np.array(plane.pixels, copy=True),
                         None if snapshot is None else np.array(snapshot, copy=True)))
            return filters.Filters.run(self, plane, roi=roi, mask=mask, snapshot=snapshot)

    imp = image_plus.ImagePlus.from_array("smooth", pixels.copy())
    imp.roi = roi_module.Roi(x=2, y=2, width=12, height=10, type=roi_module.OVAL)
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    try:
        pfr.PlugInFilterRunner(Recording(), "Smooth", "smooth")
    finally:
        WindowManager.set_temp_current_image(None)
        WindowManager.reset()
    assert len(seen) == 1
    plane_pixels, snapshot = seen[0]
    assert np.array_equal(plane_pixels, pixels)
    # **The premise.** `DOES_ALL - DOES_8C + SUPPORTS_MASKING` carries the bit that asks the
    # runner for a snapshot, one is supplied, and it equals the pixels handed over with it.
    # The day the runner starts passing a *stale* snapshot, this is the assertion that moves
    # and `_copy_mode`'s paragraph is what it sends a reader to.
    assert plugin_filter.SUPPORTS_MASKING == 64
    assert snapshot is not None
    assert np.array_equal(snapshot, plane_pixels)
    # And a snapshot threaded through `smooth` gives the same pixels as none at all, which
    # is what *"unobservable"* means here rather than what it is assumed to mean.
    plane = _plane("plain8")
    assert np.array_equal(
        image_processor.smooth(plane, None, snapshot).pixels,
        image_processor.smooth(plane, None, None).pixels)


def test_the_three_filter_types_this_ticket_did_not_read_still_refuse_by_name():
    """`byte_processor._UNREAD_ARMS` — empty as of Batch 34 (`B34-1`); `MEDIAN_FILTER`,
    `MIN`, and `MAX` are now transcribed alongside `BLUR_MORE` and `FIND_EDGES`.
    """
    assert byte_processor._UNREAD_ARMS == {}
    pixels = fs.build("plain8")
    for arm in (byte_processor.MEDIAN_FILTER, byte_processor.MIN, byte_processor.MAX):
        out = byte_processor.filter_(pixels, arm)
        assert out.shape == pixels.shape and out.dtype == pixels.dtype
    # Batch 35 (`B35-4`): `ShortProcessor.filter_` now matches `ShortProcessor.filter3x3`'s
    # default arm cleanly (no-op copy), alongside `FloatProcessor.filter3x3`.
    short_in = fs.build("imp16")
    assert np.array_equal(short_processor.filter_(short_in, byte_processor.MEDIAN_FILTER), short_in)
    f_in = fs.build("f32")
    assert np.array_equal(float_processor.filter_(f_in, byte_processor.MEDIAN_FILTER), f_in)


def test_ten_of_the_twelve_filterRGB_operations_refuse_and_the_two_that_do_not_are_this_rows():
    """`color_processor._UNREAD_RGB_ARMS` — empty as of Batch 34 (`B34-1`); all 12
    `filter_rgb` operations (0..11) are now wired.
    """
    assert color_processor._UNREAD_RGB_ARMS == {}
    pixels = fs.build("rgb")
    for arm in range(12):
        kwargs = {"arg2": 2.0} if arm == color_processor.RGB_SCALE else {}
        if arm == color_processor.RGB_RESIZE:
            out = color_processor.filter_rgb(pixels, arm, arg=float(pixels.shape[1]), arg2=float(pixels.shape[0]))
        else:
            out = color_processor.filter_rgb(pixels, arm, arg=1.0, **kwargs)
        assert out.shape == pixels.shape and out.dtype == pixels.dtype


def test_color_processors_filter_falls_through_to_blur_more_like_ij1():
    """`ColorProcessor.filter` has no default arm — its `else` is `blurMore()` (`:1203-1204`).

    Every `type` other than `FIND_EDGES`, `MEDIAN_FILTER`, `MIN`, and `MAX` (including
    `BLUR_MORE`, `CONVOLVE`, negative ints, and undeclared ints) executes `blurMore()`,
    matching `ij-1.54p.jar` pixel-for-pixel both with and without an ROI.
    """
    fallthrough = (
        image_processor.CONVOLVE,
        999,
        -1,
        -42,
        6,
        -(1 << 31),
        (1 << 31) - 1,
    )
    for specimen, rois in (
        ("rgb", (None, (4, 2, 10, 6), (0, 0, 6, 5))),
        ("alphaRGB", (None, (2, 2, 3, 3))),
    ):
        pixels = fs.build(specimen)
        for roi in rois:
            expected = color_processor.filter_(pixels, image_processor.BLUR_MORE, roi=roi)
            assert np.array_equal(expected, color_processor.blur_more(pixels, roi=roi))
            assert not np.array_equal(expected, pixels)
            for ftype in fallthrough:
                got = color_processor.filter_(pixels, ftype, roi=roi)
                assert np.array_equal(got, expected), (specimen, roi, ftype)
                plane = Plane(pixels.copy(), image_plus.COLOR_RGB)
                via_ip = image_processor.filter_(plane, ftype, roi=roi)
                assert np.array_equal(via_ip.pixels, expected), (specimen, roi, ftype)
            for named in (
                image_processor.FIND_EDGES,
                image_processor.MEDIAN_FILTER,
                image_processor.MIN,
                image_processor.MAX,
            ):
                named_out = color_processor.filter_(pixels, named, roi=roi)
                assert not np.array_equal(named_out, expected), (specimen, roi, named)

    # Exact pixel-for-pixel MD5 parity against headless `ij-1.54p.jar` `ColorProcessor.filter`
    # across full-frame, interior/origin/corner ROIs, and 1-wide / 1-tall shapes.
    oracle_cases = (
        (7, 6, None, "bfea23a197e6b86f52b1a4c8f3fbebfc"),
        (7, 6, (2, 1, 3, 4), "1cddd97d503a57740f21789c66d5aa83"),
        (7, 6, (0, 0, 3, 3), "da2fa7580cebeb835fadd6004f22b292"),
        (7, 6, (4, 3, 3, 3), "8a4e9f352b6f035edb58cf0471ffd27b"),
        (1, 6, None, "61cc17870a77156c563dd739e250f56c"),
        (6, 1, None, "02a5ad2250673798de4ff58426a7c4f1"),
    )
    for w, h, roi, want_md5 in oracle_cases:
        xs = np.arange(w, dtype=np.uint32)[None, :]
        ys = np.arange(h, dtype=np.uint32)[:, None]
        r = (xs * 41 + ys * 23 + 17) & 0xFF
        g = (xs * 19 + ys * 53 + 91) & 0xFF
        b = (xs * 71 + ys * 11 + 203) & 0xFF
        a = np.full((h, w), 0xFF, dtype=np.uint32)
        a[0, 0] = 0x20
        if h > 1 and w > 1:
            a[1, 1] = 0x20
        src = (a << 24) | (r << 16) | (g << 8) | b
        for ftype in (image_processor.BLUR_MORE, image_processor.CONVOLVE, 999, -1):
            out = color_processor.filter_(src, ftype, roi=roi)
            got_md5 = hashlib.md5(out.astype("<u4").tobytes()).hexdigest()
            assert got_md5 == want_md5, (w, h, roi, ftype)


def test_ij_register_is_called_once_per_slice_and_stores_nothing():
    """`IJ.register(Filters.class)` at `Filters.java:84` — **outside** the `slice==1` block.

    So a 17-slice stack calls it seventeen times and `ImageJ.register`'s
    `if (!classes.contains(c))` makes sixteen no-ops. With no `ImageJ` instance the whole
    call is `IJ.java:1070`'s guarded nothing, which is every session PyFiji has; the list is
    a recorder so that *which* row makes the call is assertable, and this is the only row in
    the menu that does.
    """
    before = len(IJ.registered)
    macro.set_options(fs.MACRO_OPTIONS)
    try:
        f = filters.Filters()
        f.setup("noise", fs._image("impulse8", 1))
        for _ in range(3):
            f.run(_plane("impulse8"))
    finally:
        macro.set_options(None)
    assert IJ.registered[before:] == [filters.Filters] * 3
    # And `Add Noise` does not, which is the asymmetry `:84`'s placement makes.
    before = len(IJ.registered)
    g = filters.Filters()
    g.setup("add", fs._image("impulse8", 1))
    g.run(_plane("impulse8"))
    assert IJ.registered[before:] == []


def test_the_six_rows_are_registered_built_and_owned_by_this_module():
    """The registration contract, and `BUILT_LABELS` being every row rather than a subset.

    `executer._register_command_modules` reads `MENU_ROWS` and `MENU_COMMAND` off every
    module of the package, so a file is the whole of a ticket's registration. `BUILT_LABELS`
    is what `command_survey.is_built` asks, and a label in `MENU_ROWS` and not in it
    classifies as `an unbuilt arm` and stays in the backlog.
    """
    assert filters.BUILT_LABELS == tuple(filters.MENU_ROWS)
    assert len(filters.MENU_ROWS) == 6
    for label, argument in filters.MENU_ROWS.items():
        factory, arg = executer.COMMANDS[label]
        assert factory is filters.Filters, label
        assert arg == argument, label
        assert executer.is_built(factory, label), label


def test_the_noise_standard_deviation_is_a_read_key_outside_the_startup_set():
    """`prefs.NOISE_SD`, and why it is **not** in `prefs.REGISTRY`.

    That tuple is the startup-read set — ADR 0011 decision 2's list, asserted in
    `tests/test_prefs.py`. `Filters.sd` is a field initialiser of a *plugin* class, so ij1
    reads the file the first time the row is clicked and not at launch; `div-by-zero` and
    `.javac.target` are the two keys already outside the tuple for the same reason.

    `get_sd` reading lazily is the other half: `prefs.load` refuses to arrive after a value
    has been served, so a module that read at import would make importing `pyfiji.ij1` pin
    the configuration.
    """
    assert prefs.NOISE_SD.read_from_file
    assert prefs.NOISE_SD not in prefs.REGISTRY
    assert prefs.NOISE_SD.timing == prefs.CLASS_LOAD
    before = filters._sd
    try:
        filters.set_sd(None)
        assert filters._sd is None, "set_sd(None) is the unread state, not a zero"
        assert filters.get_sd() == prefs.NOISE_SD.default == 25.0
        filters.set_sd(7.5)
        assert filters.get_sd() == 7.5
    finally:
        filters._sd = before


def test_the_full_range_16bit_inversion_preference_has_a_reader_now():
    """`Prefs.fullRange16bitInversions`' one reader in 1.54p is `ShortProcessor.java:583`.

    `options.NOT_TRANSCRIBED` carried a `full` entry naming that method as one PyFiji did
    not have, and this ticket built it. The entry is gone rather than reworded, which is
    what `tests/test_options.py` asserts from the other side; what is asserted here is that
    both arms are reachable and that they answer differently.
    """
    from pyfiji.ij1 import options

    assert "full" not in options.NOT_TRANSCRIBED
    plane = _plane("impulse16")
    answers = {}
    before = prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS)
    try:
        for full in (False, True):
            prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, full)
            answers[full] = image_processor.invert(plane)
    finally:
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, before)
    assert answers[False].pixels.tobytes() != answers[True].pixels.tobytes()
    # The `if` arm inverts about the full 16-bit span, so an impulse of 1000 becomes 64535
    # and the zeros become 65535; the `else` arm inverts about 0..1000 and swaps the two.
    assert answers[True].pixels.max() == 65535
    assert answers[False].pixels.max() == 1000
