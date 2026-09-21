"""PyFiji's `Process ▸ Filters ▸ Unsharp Mask...` against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/unsharp-mask-reference.tsv` — 126 rows measured by
`tools/unsharp_mask_reference.js`, which drives `ij.plugin.filter.UnsharpMask` and the four
lines of `PlugInFilterRunner` that feed it under the bundled JRE's `jjs` with **no Fiji
running, no file opened and no dialog constructed**. Findings in
`docs/wayfinder/unsharp-mask-rows.md`
([#448](https://github.com/aseeber/PyFiji/issues/448)).

Three tiers, failing differently on purpose, the arrangement `test_gaussian_blur.py`
established:

- **Against the committed reference** — one test per group over every answerable cell, plus
  a test of the reference's own *shape*, because a reference that has quietly lost a column
  still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it. This class has exactly one line of arithmetic, so the rules are about where
  its operands come from: which snapshot, whose `setPixels`, and what the runner does with
  the copy it takes.
- **The named absences** — `dialogItemChanged`, which no headless oracle can read numbers
  into, and the display range `_write_back` does not carry.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import unsharp_mask_survey as ums                                    # noqa: E402

from pyfiji.ij1 import executer, gaussian_blur, image_plus            # noqa: E402
from pyfiji.ij1 import image_processor, plugin_filter, unsharp_mask   # noqa: E402
from pyfiji.ij1.image_plus import NO_THRESHOLD                        # noqa: E402
from pyfiji.ij1.image_processor import Plane                          # noqa: E402

REF = ums.read_reference()
ENV = ums.read_env()
GROUPS = sorted({r["group"] for r in REF})

REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "filter"

_TYPE = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
         24: image_plus.COLOR_RGB}


def _plane(name):
    return Plane(ums.build(name), _TYPE[ums.SPECIMENS[name][0]])


@pytest.fixture(autouse=True)
def _remembered_defaults():
    """Put `SIGMA_S`/`WEIGHT_S` back after every test in this file.

    They are ij1's two `static` fields and `dialogItemChanged` assigns them on every
    keystroke with nothing guarding that on `Macro.getOptions()` — so a test that drives the
    dialog leaves module state changed for whatever runs next, and a suite is not allowed to
    depend on its own order.

    **ij1 has no such restore**, which is the behaviour and not an inconvenience: the next
    click really does start from whatever the last macro said. That is asserted directly in
    `test_a_macro_moves_the_remembered_defaults_because_nothing_guards_the_assignment`; this
    fixture is what keeps the assertion local to it.
    """
    remembered = (unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S)
    yield
    unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S = remembered


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text.

    The two exemptions are `unsharp_mask_survey`'s own and are applied here by importing
    them rather than by restating them: `PAYLOAD_RULE` for the NaN-payload columns on a row
    whose output carries more than one payload, and `RUNNER_RANGE_RULE` for the display
    range the runner does not write back. A test that spelled its own copy of either would
    stop failing when `--compare` started to.
    """
    out = []
    for row in rows:
        ours = ums.pyfiji_row(row)
        where = (f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                 f"/{row['roi']}/{row['state']}")
        ambiguous = row["payloads"] not in ("-", "0", "1")
        for column in ums.RESULT_COLUMNS:
            if ambiguous and column in ums.PAYLOAD_COLUMNS:
                continue
            if row["group"] == "runner" and column == "range":
                continue
            if row[column] != ours[column]:
                out.append(f"{where} {column}: ij1 {row[column]!r} != "
                           f"PyFiji {ours[column]!r}")
    return out


# --------------------------------------------------------------- the reference's shape
def test_the_reference_is_the_table_this_file_thinks_it_is():
    """126 rows, eight groups, and every column the survey names actually present.

    A reference that has quietly lost a column still reports that every cell agrees, which
    is why the shape is asserted before any of the answers are.

    The env row `prefs.loaded` is the other half and it is the one that makes the table
    usable at all: `GaussianBlur.blur1Direction` reads `Prefs.getThreads()`
    (`GaussianBlur.java:277`), so a run that had loaded this desktop's `IJ_Prefs.txt` would
    have measured the team's thread count in every row. It did not, and `threads` records
    what ij1's own default came out as.
    """
    assert len(REF) == 126 == int(ENV["rows"])
    assert GROUPS == ["flags", "macro", "nosnap", "passes", "roi", "runner", "sharpen",
                      "statics", "weight"] != []
    assert set(REF[0]) == set(ums.COLUMNS)
    assert ENV["prefs.loaded"] == "false" and ENV["ij.instance"] == "null"
    assert ENV["jar"] == "ij-1.54p.jar" and int(ENV["threads"]) > 0
    # Five throws, and every one of them is the finding of its group rather than a hole.
    threw = [r for r in REF if r["outcome"] == "THREW"]
    assert len(threw) == 5 == int(ENV["rows.threw"])
    assert {r["group"] for r in threw} == {"nosnap", "roi"}
    assert {r["note"] for r in threw} == {"java.lang.NullPointerException"}


@pytest.mark.parametrize("group", ["statics", "flags", "sharpen", "weight", "roi",
                                   "nosnap", "passes", "macro", "runner"])
def test_every_answerable_cell_of_the_group_agrees_with_ij1(group):
    """One test per group, so a failure names which question PyFiji answers differently."""
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    bad = _divergences(rows)
    assert not bad, f"{len(bad)} divergent cell(s) in {group}:\n" + "\n".join(bad[:20])


# ------------------------------------------------------- against nothing at all: the rules
def test_only_one_of_the_two_identities_survives_float32_and_it_is_not_the_obvious_one():
    """`(s - w*b)/(1-w)` has two mathematical identities and ij1 honours exactly one.

    The algebra says both should give the input back:

      * **`sigma == 0`** skips both directions of `blurFloat` (`:206`, `:209`), so the
        blurred copy *is* the input and `(s - w*s)/(1-w)` is `s`.
      * **`weight == 0`** makes the mask weightless whatever the blur did: `(s - 0)/1`.

    The table says only the second one does, and the reason is structural rather than
    lucky. `weight == 0` is a multiply by zero, a subtract of zero and a divide by one —
    three operations IEEE 754 makes exact for every finite operand. `sigma == 0` is three
    *inexact* roundings that happen to cancel in the reals: `0.6f*s` rounds, `s - that`
    rounds, `/0.4f` rounds, and float32 does not get `s` back. Seven of its eight rows
    differ from their input and the eighth agrees by rounding luck on a specimen of 100s
    and zeros.

    This is why `_ieee_combine` spells the three temporaries out instead of writing one
    expression: a float64 intermediate would round once rather than three times and would
    *pass* the identity ij1 fails.

    **And the constant specimen does not come back either**, which is the same point from
    the other side: `flat32` at any positive sigma is not recovered, because a float32
    Gaussian of a constant is not that constant — the kernel sums to one only after
    normalisation, and the convolution's accumulator does not.
    """
    sigma_zero = [r for r in REF if r["group"] == "sharpen" and float(r["sigma"]) == 0]
    weight_zero = [r for r in REF if r["group"] == "weight" and float(r["weight"]) == 0]
    assert len(sigma_zero) == 8 and len(weight_zero) == 2
    assert {r["outcome"] for r in sigma_zero + weight_zero} == {"OK"}
    # The exact one, and it is exact on both specimens.
    assert all(r["out_md5"] == r["in_md5"] for r in weight_zero)
    # The inexact one: one row of eight, and it is `impulse32` at the default weight.
    survives = [r for r in sigma_zero if r["out_md5"] == r["in_md5"]]
    assert len(survives) == 1
    assert (survives[0]["specimen"], survives[0]["weight"]) == ("impulse32", "0.6")
    # The constant control, stated as what it is rather than as what the algebra predicts.
    flat = [r for r in REF if r["specimen"] == "flat32" and r["group"] == "sharpen"
            and float(r["sigma"]) > 0]
    assert len(flat) == 8
    assert ums.digest(ums.build("flat32")) not in {r["out_md5"] for r in flat}


def test_weight_one_divides_by_zero_and_nothing_in_the_arithmetic_stops_it():
    """`1f - weight` is the divisor and `sharpenFloat` does not clamp — `showDialog` does.

    ij1 answers the division with infinities rather than an exception, which is IEEE 754
    and is why `_ieee_combine` runs under `errstate`. The clamp that keeps a *click* away
    from it is `showDialog:71-72`, two statements above the dialog and therefore not on
    this path at all.
    """
    ones = [r for r in REF if r["group"] == "weight" and float(r["weight"]) == 1.0]
    assert len(ones) == 2
    for row in ones:
        assert row["outcome"] == "OK", row
        # Every probe is an infinity or a NaN: the numerator is finite and the divisor is 0.
        cells = [c.split("=")[1] for c in row["probe"].split("|")]
        assert all(int(c, 16) & 0x7FFFFFFF >= 0x7F800000 for c in cells), row
    # PyFiji reaches the same values through the same expression rather than by a guard.
    plane, snapshot = image_processor.snapshot(_plane("impulse32"))
    out = unsharp_mask.UnsharpMask().sharpen_float(plane, 1.0, 1.0, snapshot=snapshot)
    assert not np.isfinite(out.pixels).any()
    # And the clamp is real, one method up: it is what makes the divisor unreachable.
    assert unsharp_mask.WEIGHT_CEILING == 0.99 < 1.0


def test_the_snapshot_a_short_roi_reads_is_the_blurs_own_and_a_full_height_one_throws():
    """`hasRoi` tests the height and never the width, and that decides who snapshots.

    `sharpenFloat` builds its `GaussianBlur` at `:47`, so `calledAsPlugin` is false and
    `blurGaussian:177-179` takes a snapshot whenever the roi is shorter than the image. The
    `roi` group's `filter` state supplies none from outside, so:

      * `inner` and `point` — shorter than the image — survive, because the blur made one;
      * `column` — full height, five columns wide — **throws**, because nothing did.

    That asymmetry is the whole content of ij1's `hasRoi`, and it is why this transcription
    evaluates the condition one frame up instead of reading a field back off a processor.
    A reimplementation that tested the roi's *area* against the image's, or that snapshotted
    unconditionally, passes every other test in this file and fails this one.
    """
    filter_rows = {r["roi"]: r for r in REF
                   if r["group"] == "roi" and r["state"] == "filter"}
    assert set(filter_rows) == {"inner", "column", "point"}
    assert filter_rows["column"]["outcome"] == "THREW"
    assert filter_rows["inner"]["outcome"] == filter_rows["point"]["outcome"] == "OK"
    # `column` is the full height of `f32` and `inner` is not — the one difference.
    assert ums.ROIS["column"][3] == ums.SPECIMENS["f32"][1] == 24
    assert ums.ROIS["inner"][3] < 24
    # And the two arms agree on the pixels, because the blur's snapshot is taken before it
    # blurs anything: `caller` and `filter` are the same answer wherever both exist.
    for name in ("inner", "point"):
        caller = next(r for r in REF if r["group"] == "roi" and r["roi"] == name
                      and r["state"] == "caller")
        assert caller["out_md5"] == filter_rows[name]["out_md5"], name
    # PyFiji raises the transcribed class and not an accident.
    with pytest.raises(gaussian_blur.NullSnapshot):
        unsharp_mask.UnsharpMask().sharpen_float(_plane("f32"), 1.0, 0.6,
                                                 roi=ums.ROIS["column"])


def test_without_a_snapshot_the_filter_throws_rather_than_computing_something_wrong():
    """Which is why `SNAPSHOT` is in the flag word, and the `nosnap` group is the evidence.

    All four float specimens throw with no roi and no snapshot: `hasRoi` is false so the
    blur takes none either, and `:51` reads a null. A runner that dropped the flag would
    not produce a subtly different image — it would produce none.
    """
    nosnap = [r for r in REF if r["group"] == "nosnap"]
    assert len(nosnap) == 4
    assert {r["outcome"] for r in nosnap} == {"THREW"}
    assert unsharp_mask.SETUP_FLAGS & plugin_filter.SNAPSHOT


def test_the_runner_hands_the_filter_the_snapshot_it_takes_in_the_float_arm():
    """#448's defect, as a test that goes red the moment the argument stops being threaded.

    `plugin_filter_runner._process_one_image` takes `fp.snapshot()` under `CONVERT_TO_FLOAT`
    (`PlugInFilterRunner.java:252`) and passed `snapshot=None` to the filter until #448. In
    ij1 the two are one field on the `FloatProcessor`; here they are a local and an
    argument, and nothing before this row read the argument — `convolver` is the only other
    `CONVERT_TO_FLOAT` filter in the tree and it refuses above the read.

    The assertion is on what the filter was *given*, not on what came out, because a
    passing pixel test is exactly what a re-broken runner would still produce on the
    specimens whose roi spans the image: `sharpen_float` would raise instead, so the
    failure would read as a crash rather than as a dropped argument.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1 import plugin_filter_runner as pfr
    from pyfiji.ij1.window_manager import WindowManager

    seen = []

    class Recorder(unsharp_mask.UnsharpMask):
        def run(self, plane, roi=None, mask=None, snapshot=None):
            seen.append(snapshot)
            return super().run(plane, roi=roi, mask=mask, snapshot=snapshot)

    imp = image_plus.ImagePlus.from_array("s", ums.build("plain8").copy())
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    macro.reset_abort()
    macro.set_options(ums.MACRO_OPTIONS)
    try:
        pfr.PlugInFilterRunner(Recorder(), "Unsharp Mask...", "")
    finally:
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)

    assert len(seen) == 1
    assert seen[0] is not None, (
        "the CONVERT_TO_FLOAT arm took a snapshot and did not give it to the filter — "
        "plugin_filter_runner._process_one_image, #448")
    # It is the **pre-filter** float conversion of the 8-bit specimen, not the result.
    assert seen[0].dtype == np.float32
    assert np.array_equal(seen[0], ums.build("plain8").astype(np.float32))


def test_the_same_cell_is_cleared_by_two_different_lines_and_the_flag_word_picks_which():
    """`img.thr=...>none` on both of `command-effects.tsv:331`'s specimens, twice over.

    Every arm reaches a `setPixels(int, FloatProcessor)` whose trailing `setMinAndMax`
    clears the minimum threshold. Which processor it lands on is the whole question:

      * 8-bit, 16-bit and RGB convert, so the blur's `setPixels` clears a throwaway and
        `PlugInFilterRunner.java:260`'s clears the image — `plugin_filter_runner` does it.
      * 32-bit does not convert, so the blur's is the only one — `UnsharpMask.run` does it.

    The `runner` group has `thr=none` on all six rows, both arms included, which is what
    turns *"two lines, one observable"* into a measurement. Its RGB row is the control: it
    reads `none` because a `ColorProcessor` never carried a threshold, not because anything
    cleared one, and `ColorProcessor` is the one override with no `setMinAndMax` at all.
    """
    runner = {r["specimen"]: r for r in REF if r["group"] == "runner"}
    assert len(runner) == 6
    assert {r["thr"] for r in runner.values()} == {"none"}
    assert {runner[n]["state"] for n in ("plain8", "tiny8", "imp16", "rgb")} == {"float arm"}
    assert {runner[n]["state"] for n in ("f32", "impulse32")} == {"direct arm"}
    # RGB is the one specimen that never had a threshold to lose.
    assert ums.RUNNER_THRESHOLDS[24] is None
    assert ums.RUNNER_THRESHOLDS[8] == (51.0, 199.0)          # command-effects.a.tsv:331
    assert ums.RUNNER_THRESHOLDS[16] == (61259.0, 62009.0)    # command-effects.b.tsv:331


def test_the_row_runs_through_the_props_table_and_adds_no_menu_item():
    """One label, one class, no argument — and the label is `IJ_Props.txt`'s, not a new item.

    `filters07="Unsharp Mask...",ij.plugin.filter.UnsharpMask` is already in the props file
    this port ships, so `menus.py` was putting the row on screen before anything backed it.
    That is what makes this a *backlog* row rather than a missing menu entry, and it is why
    `MENU_ROWS` here adds a command and not an item.
    """
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'filters07="Unsharp Mask...",ij.plugin.filter.UnsharpMask' in props
    assert unsharp_mask.MENU_ROWS == {"Unsharp Mask...": ""}
    assert unsharp_mask.MENU_COMMAND is unsharp_mask.UnsharpMask
    entry = executer.COMMANDS["Unsharp Mask..."]
    assert entry[0] is unsharp_mask.UnsharpMask
    assert executer.is_built(entry[0], "Unsharp Mask...")


def test_setup_returns_one_int_for_every_argument_and_every_image_shape():
    """Twenty-seven rows, one value — which is `return flags` measured rather than read.

    `Shadows.setup` is the control this shape exists for: it looks the same and has a
    `getStackSize()>1` conjunction inside it, so one of its thirty rows differs. This one's
    twenty-seven do not, including the nine that pass a null image.
    """
    setups = [r for r in REF if r["group"] == "flags"]
    assert len(setups) == 27
    assert {r["value"] for r in setups} == {str(unsharp_mask.SETUP_FLAGS)}
    assert len({r["arg"] for r in setups}) == 9
    assert {r["state"] for r in setups} == {"null", "n1", "n17"}
    # The five names the word is made of, each measured as its own row.
    bits = {r["arg"]: int(r["value"]) for r in REF
            if r["group"] == "statics" and r["door"] == "bit"}
    assert bits == {"DOES_ALL": plugin_filter.DOES_ALL,
                    "SUPPORTS_MASKING": plugin_filter.SUPPORTS_MASKING,
                    "CONVERT_TO_FLOAT": plugin_filter.CONVERT_TO_FLOAT,
                    "SNAPSHOT": plugin_filter.SNAPSHOT,
                    "KEEP_PREVIEW": plugin_filter.KEEP_PREVIEW,
                    "union": unsharp_mask.SETUP_FLAGS}
    assert unsharp_mask.SETUP_FLAGS == bits["union"]


def test_the_remembered_defaults_are_ij1s_own_fields_and_not_a_reading_of_the_source():
    """`sigma = 1.0` and `weight = 0.6`, read off the private statics by reflection.

    The bit patterns rather than the decimals, because `0.6` is not representable and a
    transcription that wrote `0.60` would agree with a decimal comparison and not with
    this one.
    """
    fields = {r["arg"]: r["value"] for r in REF
              if r["group"] == "statics" and r["door"] == "field"}
    assert fields["sigma"] == ums.double_bits(unsharp_mask.SIGMA_S) == "3ff0000000000000"
    assert fields["weight"] == ums.double_bits(unsharp_mask.WEIGHT_S)
    assert fields["flags"] == str(unsharp_mask.SETUP_FLAGS)
    assert (unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S) == (1.0, 0.6)


def test_the_blur_under_this_row_is_not_the_blur_the_gaussian_row_makes():
    """`0.01` is hard-coded at `:48` and is coarser than either accuracy the class computes.

    `GaussianBlur.run` would have used `0.0002` for a `FloatProcessor` and `0.002` for a
    byte or colour one (`GaussianBlur.java:135-136`). So *Unsharp Mask at sigma 1* and
    *Gaussian Blur at sigma 1* are not the same blur, and every row of the `sharpen` group
    is measured at this number and no other — a reimplementation that reached for
    `accuracy_for` here agrees with nothing in the table.
    """
    assert unsharp_mask.ACCURACY == 0.01
    assert gaussian_blur.accuracy_for(image_plus.GRAY32) == 0.0002
    assert gaussian_blur.accuracy_for(image_plus.GRAY8) == 0.002
    assert unsharp_mask.ACCURACY not in (0.0002, 0.002)


def test_set_n_passes_forwards_to_a_blur_that_never_learned_it_has_three_channels():
    """`2 * nChannels * n` with `nChannels` at its field initialiser of 1.

    The only line that sets `GaussianBlur.nChannels` to 3 is its own `showDialog:79`, and
    nothing in `UnsharpMask` calls it — so an RGB image reports two passes per channel three
    times rather than six once. The `passes` group is the arithmetic; `gb` being `null` on
    the `fresh` row is the other half, and it is what says the field is made lazily in two
    places rather than in the constructor.
    """
    passes = {r["state"]: r["value"] for r in REF if r["group"] == "passes"}
    assert passes["fresh"] == "null"
    assert [passes[f"n{n}"] for n in (1, 2, 3, 17)] == ["2", "4", "6", "34"]
    # `setNPasses(0)` leaves it at 0 until a blur runs, and `blurGaussian:180` then
    # recomputes it — the one line in the blur that `if (nPasses<=1)` can reach.
    assert passes["n0"] == "0" and passes["n0 then sharpen"] != "0"
    assert passes["sharpen only"] == "2"


def test_the_old_macro_rule_is_one_rule_split_across_the_method():
    """`gaussian=` → `radius=` at `:66` and `sigma /= 2.5` at `:79`, guarded by one flag.

    Two properties of `replaceAll` a hand-read gets wrong, both measured: an option string
    naming the key twice has **both** occurrences rewritten and takes the division once, and
    a string naming `gaussian` without an `=` takes neither half. `GAUSSIAN=` takes neither
    either — `indexOf` is case-sensitive.
    """
    rewrites = {r["arg"]: r for r in REF
                if r["group"] == "macro" and r["state"] in ("oldMacro", "modern")}
    assert rewrites["gaussian=1 gaussian=2"]["state"] == "oldMacro"
    assert rewrites["gaussian=1 gaussian=2"]["value"] == "radius=1 radius=2"
    assert rewrites["gaussian 2.5"]["state"] == "modern"
    assert rewrites["gaussian 2.5"]["value"] == "gaussian 2.5"
    assert rewrites["GAUSSIAN=2.5"]["state"] == "modern"
    assert unsharp_mask.OLD_MACRO_KEY == "gaussian=" != "GAUSSIAN="
    assert unsharp_mask.NEW_MACRO_KEY == "radius="
    assert unsharp_mask.OLD_MACRO_SIGMA_RATIO == 2.5


# ------------------------------------------------------------------- the named absences
def test_dialog_item_changed_is_pinned_against_the_source_because_nothing_measured_it():
    """**A reading, not a measurement**, and this test is where that is written down.

    `dialogItemChanged` reads two numbers off a live `GenericDialog`, which is a
    `java.awt.Dialog`; `tools/unsharp_mask_reference.js`'s header says why it constructs
    none. So the predicate is asserted against the pinned 1.54p source text instead, which
    catches a transcription that drifted from it and catches nothing about what ij1 *does*.

    Three things the source says and the transcription has to keep: both numbers are read
    **before** the test, so a veto still leaves both fields assigned; the ceiling is `0.99`
    and not `1`; and `invalidNumber()` is the last disjunct rather than a guard above.
    """
    text = (SOURCE / "UnsharpMask.java").read_text(encoding="utf-8")
    body = text.split("public boolean dialogItemChanged")[1].split("}")[0]
    assert body.index("sigma = gd.getNextNumber();") < body.index("weight = gd.getNextNumber();")
    assert body.index("weight = gd.getNextNumber();") < body.index("if (sigma < 0")
    assert "weight > 0.99 || gd.invalidNumber()" in body
    assert unsharp_mask.WEIGHT_CEILING == 0.99

    class _Dialog:
        def __init__(self, values):
            self._values = list(values)
            self.invalid_number = False

        def get_next_number(self):
            return self._values.pop(0)

    um = unsharp_mask.UnsharpMask()
    assert um.dialog_item_changed(_Dialog([1.0, 0.6]), None) is True
    assert um.dialog_item_changed(_Dialog([-1.0, 0.6]), None) is False
    assert um.dialog_item_changed(_Dialog([1.0, 0.995]), None) is False
    # The veto still assigned both fields, which is what `:70-72` clamps again next time.
    assert (um.sigma, um.weight) == (1.0, 0.995)


def test_a_macro_moves_the_remembered_defaults_because_nothing_guards_the_assignment():
    """And the two numbers really do reach the pixels, which the `runner` group cannot say.

    Two things this test exists for, and the reference can say neither:

      * **The macro's numbers are read.** Every `runner` row is driven at sigma 1.0 and
        weight 0.6, which are also the remembered defaults — so a dialog that ignored its
        options string would produce identical pixels and the whole group would still agree
        with ij1. Driving the row at `radius=2.5 mask=0.30` and comparing against
        `sharpen_float` called directly with those numbers is what closes that.
      * **The statics move.** `UnsharpMask` has no instance fields in ij1;
        `dialogItemChanged:85-86` assigns the two `static`s and nothing guards it on
        `Macro.getOptions()`. `gaussian_blur.show_dialog:99-102` is the contrast — that
        class copies into its statics only when `options` is `None`, so a macro leaves its
        remembered sigma alone and a macro here does not.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1 import plugin_filter_runner as pfr
    from pyfiji.ij1.window_manager import WindowManager

    imp = image_plus.ImagePlus.from_array("s", ums.build("plain8").copy())
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    macro.reset_abort()
    macro.set_options("radius=2.5 mask=0.30 ")
    try:
        pfr.PlugInFilterRunner(unsharp_mask.UnsharpMask(), "Unsharp Mask...", "")
    finally:
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)

    assert (unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S) == (2.5, 0.30)

    # The same four lines the runner ran, at the numbers the macro named.
    plane = Plane(ums.build("plain8"), image_plus.GRAY8)
    fp = image_processor.to_float(plane, 0, None)
    fp, snapshot = image_processor.snapshot(fp)
    unsharp_mask.UnsharpMask().sharpen_float(fp, 2.5, 0.30, snapshot=snapshot)
    expected = image_processor.set_pixels(plane, 0, fp)
    assert ums.digest(imp.processor().pixels) == ums.digest(expected.pixels)
    # And it is a *different* answer from the default one, so the comparison discriminates.
    default = {r["out_md5"] for r in REF
               if r["group"] == "runner" and r["specimen"] == "plain8"}
    assert ums.digest(expected.pixels) not in default


def test_the_display_range_the_runner_does_not_write_back_is_a_named_gap_with_ij1s_values():
    """`_write_back` copies pixels and not the display range, and here are the two cells.

    ADR 0007's `Plane` is a value object and the range lives on the image's LUT, so
    `plugin_filter_runner._write_back:756-758` writes into the plane view and stops. ij1 has
    no such seam: its processor *is* the image's, so `setPixels`' trailing `setMinAndMax` is
    already on the image.

    It shows on exactly the two 32-bit `runner` rows, where ij1 reports the **pre-blur**
    range that `ip.snapshot()` fixed (`FloatProcessor.java:243-251`). The other four agree by
    arithmetic: an 8-bit range is `ByteProcessor`'s 0..255 field initialisers, RGB's is
    `ColorProcessor`'s, and `imp16`'s input already spans its type.

    **Pinned rather than excused in silence.** `unsharp_mask_survey.RUNNER_RANGE_RULE` skips
    the column and this names the numbers it skipped, so the day `_write_back` carries a
    range one of these two assertions fails and says to delete the rule.
    """
    rows = {r["specimen"]: r for r in REF if r["group"] == "runner"}
    assert rows["f32"]["range"] == (f"{ums.double_bits(-1000.0)}|"
                                    f"{ums.double_bits(1000000.0)}")
    assert rows["impulse32"]["range"] == f"{ums.double_bits(0.0)}|{ums.double_bits(100.0)}"
    # The four that agree, so the gap is bounded rather than asserted to be small.
    for name in ("plain8", "tiny8", "rgb"):
        assert rows[name]["range"] == f"{ums.double_bits(0.0)}|{ums.double_bits(255.0)}"
    assert rows["imp16"]["range"] == f"{ums.double_bits(0.0)}|{ums.double_bits(65535.0)}"
    # And the port really does re-scan: this is the state the rule is excusing.
    ours = ums.pyfiji_row(rows["f32"])
    assert ours["range"] != rows["f32"]["range"]
    assert ours["out_md5"] == rows["f32"]["out_md5"]


def test_the_module_adds_no_refusal_and_that_is_the_whole_of_the_ninety_nine_lines():
    """Five methods, all transcribed — the only `MODULES` +1 on `port_barrier`'s list with
    no `raise NotTranscribed` behind it.

    Three things are named as absent in the module docstring instead, and none of them can
    reach a cell: the two `isInterrupted()` returns inside `blurGaussian`, `IJ.register`'s
    garbage-collection protection, and the `ProgressBar` `setNPasses` forwards to.
    `NullSnapshot` is not a refusal — it is the transcription of ij1's own
    `NullPointerException` and five reference rows require it.
    """
    source = (REPO / "src" / "pyfiji" / "ij1" / "unsharp_mask.py").read_text(
        encoding="utf-8")
    assert "raise NotTranscribed" not in source
    assert "NotTranscribed" not in source.split('"""', 2)[2]
    assert issubclass(gaussian_blur.NullSnapshot, RuntimeError)
    methods = {"setup", "run", "sharpen_float", "show_dialog", "dialog_item_changed",
               "set_n_passes"}
    assert methods <= set(vars(unsharp_mask.UnsharpMask))
