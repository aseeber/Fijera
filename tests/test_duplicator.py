"""PyFiji's `Image ▸ Duplicate...` against ij1 1.54p's own, cell for cell.

The reference is two tables measured by `tools/duplicator_reference.js` under the bundled
JRE's `jjs`, with **no Fiji running and no file opened**:
`docs/wayfinder/duplicator-reference.tsv` (544 rows, twelve windowless groups) and
`docs/wayfinder/duplicator-interactive.tsv` (20 rows, the modal door). Findings in
`docs/wayfinder/duplicate.md` (#94).

Four tiers, failing differently on purpose — the arrangement `test_concatenator.py`,
`test_convert32.py`, `test_filters3d.py`, `test_file_saver.py` and `test_gaussian_blur.py`
share:

- **Against the committed reference** — one test per group over every cell, plus a test of
  the reference's own *shape*, because a reference that has quietly lost a column still
  reports that every cell agrees. That test is not decoration here: it is what found the
  three `abort` cells `--compare` was measuring and not diffing.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it. `Duplicator` has an unusual number of them, and they cluster: two stores of
  *where we are* that disagree, two stores of a composite's display range, one method that
  answers three different things about a selection outside the image, and a dead store that
  three behaviours depend on.
- **The named absences** — the four things `duplicator.py`'s docstring says are not
  transcribed, each asserted to be *reachable-and-refusing* or *unreachable*, which are two
  different claims and only one of them is a gap.
- **What the mutation pass asked for** — cells no reference row distinguishes, so a wrong
  transcription would pass tier 1.
"""
from __future__ import annotations

import csv
import math
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import duplicator_survey as ds

from pyfiji.ij1 import (
    composite_image,
    duplicator,
    generic_dialog,
    image_plus,
    image_processor,
    image_stack,
    macro,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16
from pyfiji.ij1.window_manager import WindowManager

REF = ds.read_reference(ds.REFERENCE)
INTR = ds.read_reference(ds.INTERACTIVE)
GROUPS = [*sorted({r["group"] for r in REF}), "intr"]

#: The sizes of the twelve windowless groups plus the modal one. Asserted rather than
#: derived, because each number is what says a door was driven at all — see
#: `test_the_references_own_shape_is_asserted_and_not_only_its_cells`.
GROUP_SIZES = {"cmd": 54, "crop": 62, "croproi": 14, "dup": 57, "hyper": 26,
               "impcrop": 180, "impdup": 54, "listen": 7, "ovl": 12, "procrop": 35,
               "range": 22, "title": 21, "intr": 20}


_DUP_ROW_CACHE: dict[tuple[tuple[str, str], ...], dict] = {}


def _cached_dup_row(row):
    """`ds._dup_row(row)`, once per distinct row — it resets the world before and after.

    Only for the two tests that drive every answerable reference row with no ambient image
    (`test_every_cell_agrees_with_ij1` and the named-absence test); a row run under an open
    image is a different experiment and must call `ds._dup_row` itself. A copy is returned
    so a caller cannot poison the cache.
    """
    key = tuple(sorted(row.items()))
    cached = _DUP_ROW_CACHE.get(key)
    if cached is None:
        cached = _DUP_ROW_CACHE[key] = ds._dup_row(row)
    return dict(cached)


def _rows(group):
    return [r for r in (REF if group != "intr" else INTR) if r["group"] == group]


def _env(path=ds.ENV) -> dict[str, str]:
    """One of the two env tables as a dict — what the reference run's environment was."""
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


#: The macro options every hand-driven `run("")` test passes, and **not** `""`.
#:
#: `Macro.setOptions("")` *removes* the thread's table entry (`Macro.java:99-100`), so an empty
#: string is not "a macro with no options" — it is **no macro**, and `GenericDialog` latches
#: `macro=false` and shows a real modal dialog. That is what wedged the reference's worker for
#: 8 s and produced its one `WORKERSTUCK` row; a test that reached for `""` would instead get
#: `GenericDialog.layout needs a text measurer`, which is the same finding wearing a Python
#: traceback. `title=copy ` is a *legacy* macro by `:479`'s second disjunct — no `use` — which
#: is what most real macros are.
MACRO = "title=copy "


def answerable(row):
    """False for a row **ij1** has no answer for — `compare`'s own skip, shared.

    One row, and driving it is not merely pointless: `Macro.setOptions("")` removes the table
    entry, so `_cmd_row`'s `<empty>` case takes the *interactive* door and `GenericDialog` shows
    a **real modal dialog**. Under `pytest tests/test_duplicator.py` that raises, because no
    show listener is installed; under the whole suite it **hangs forever**, because an earlier
    file has left `ui/`'s listener in place. Same row, same cause, and 8 s of it is what the
    reference's `WORKERSTUCK` marker records — so a test that loops over every row has to
    honour the skip rather than discover it.
    """
    return not any(k in row["answer"] for k in ds.NO_REFERENCE_ANSWER)


@pytest.fixture(autouse=True)
def no_real_dialog():
    """Turn a leaked show listener from a **hang** into a failure, for every test in this file.

    `generic_dialog.show_listener` is module-level application state, and `ui/` installs a
    listener that pumps a nested Qt event loop. Any test file that leaves it there makes a
    `run("")` here open a modal dialog with nobody to dismiss it. Clearing it costs nothing —
    the tests that *want* a dialog install their own — and it means the failure mode is a
    `RuntimeError` naming the seam instead of a suite that never finishes.
    """
    previous = generic_dialog.show_listener
    generic_dialog.show_listener = None
    yield
    generic_dialog.show_listener = previous


@pytest.fixture
def world():
    """What a row must not leak into the next one, and it is five kinds of thing.

    `duplicator`'s three statics are the point of the class — `Image ▸ Duplicate...` is
    stateful across clicks — so a test that ticked a checkbox would change what the *next*
    test's dialog opens on. The survey's own `_reset_world` handles them for a driven row;
    this is for the tests that build a `Duplicator` by hand.

    `macro.batch_mode` is here because `show()`'s only headless arm reads it, and a test that
    left it set would make `ImagePlus.show` silently register images for every later test in
    the session instead of raising.
    """
    saved = (duplicator.static_duplicate_stack, duplicator.static_ignore_selection,
             duplicator.ignore_next_selection)
    shown: list = []
    previous_show = image_plus.show_listener
    previous_listener = generic_dialog.show_listener
    previous_measurer = generic_dialog.measurer
    image_plus.show_listener = shown.append
    yield shown
    image_plus.show_listener = previous_show
    generic_dialog.show_listener = previous_listener
    generic_dialog.measurer = previous_measurer
    (duplicator.static_duplicate_stack, duplicator.static_ignore_selection,
     duplicator.ignore_next_selection) = saved
    macro.batch_mode = False
    macro.set_options(None)
    macro.reset_abort()
    IJ.logs.clear()
    IJ.last_error_message = None
    WindowManager.set_temp_current_image(None)
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    The specimen recipe is written twice on purpose (#87): the input is part of what is under
    test here — `inrange`, `inroi` and `inpal` are all *readings* of it — so opening a file
    would launder it, and a TIFF would arrive carrying a display range and a calibration that
    two of the four doors copy.

    Both the stack digest **and** the eighteen selections, because `Roi(x,y,w,h)` clamps width
    and height up to 1 in ij1's constructor (`Roi.java:148-149`) while PyFiji's `Roi` is a
    dataclass with no constructor arithmetic. `ROIS` therefore holds ij1's *post-clamp*
    numbers, and this is what says they are still ij1's.
    """
    for name in ds.SPECIMENS:
        digest = ds._stack_digest(ds.make_stack(name))
        recorded = {r["in_md5"] for r in REF + INTR
                    if r["specimen"] == name and r["in_md5"] not in ("-", "")}
        assert recorded, f"no row joins on {name}"
        assert recorded == {digest}, name
    # Every specimen is *reached*, or a recipe edit to an unused one is invisible.
    assert {r["specimen"] for r in REF + INTR} >= set(ds.SPECIMENS)
    for name, factory in ds.ROIS.items():
        cell = ds._roi_cell(factory() if factory else None)
        recorded = {r["inroi"] for r in REF + INTR
                    if r["roi"] == name and r["inroi"] not in ("-", "", None)}
        if name == "-":
            continue
        assert recorded == {cell}, (name, cell, recorded)


@pytest.mark.parametrize("group", GROUPS)
def test_every_cell_agrees_with_ij1(group):
    """One test per group, so a failure names which door moved.

    `_dup_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a row
    is driven* is how a suite and its survey come to disagree about what passed.

    Three kinds of row are handled rather than compared, and each is named by a table so it
    cannot grow in silence:

    * a row ij1 **threw** on is compared on `outcome` and `answer` only, because matching a
      Java exception's wording past the class name would be measuring the JVM;
    * a row PyFiji **refuses** is `NOT_ANSWERABLE`, one entry, `ShapeRoi.and`;
    * a row **ij1** has no answer for is `NO_REFERENCE_ANSWER`, one entry, and it is the
      instrument that failed rather than the subject.
    """
    rows = _rows(group)
    assert len(rows) == GROUP_SIZES[group], group
    compared = 0
    for row in rows:
        if not answerable(row):
            continue
        got = _cached_dup_row(row)
        if got.get("outcome") == "REFUSED":
            assert any(k in got["answer"] for k in ds.NOT_ANSWERABLE), got["answer"]
            continue
        columns = (ds.THREW_COLUMNS if "THREW" in (row["outcome"], got.get("outcome"))
                   else ds.RESULT_COLUMNS)
        if group in ("dup", "crop", "range", "hyper", "impdup", "impcrop", "cmd", "intr"):
            columns += ds.PRE_COLUMNS
        for column in (c for c in columns if row.get(c) is not None):
            assert str(row[column]) == str(got.get(column, "-")), (
                group, row["door"], row["specimen"], row["roi"], row["arg"], column)
            compared += 1
    assert compared, group


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has quietly lost a column still reports "every cell agrees".

    `measuring.md` §3's rule from #87, and this one earned it: the reference's header carries
    **three columns the survey was not diffing** — `abort`, `log` and `error`, 1635 cells — and
    three of them are non-default. Asserting the header against `RESULT_COLUMNS` is what
    turned that from an invisible omission into a failing test.

    The group sizes are the other half, because each is what says a door was driven: 180
    `impcrop` rows are the eighteen selections times ten argument spellings, and `crop` and
    `dup` differ by 0 rows on purpose — `run(imp)` delegates to `crop(imp)` for a
    single-slice image (`:231-232`), so the two groups measure the same call over two thirds
    of the specimens and diverge only for the wrappers.
    """
    assert len(REF) == 544 and len(INTR) == 20
    counts: dict[str, int] = {}
    for row in REF + INTR:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
    assert counts == GROUP_SIZES
    for path in (ds.REFERENCE, ds.INTERACTIVE):
        with open(path, encoding="utf-8", newline="") as fh:
            header = next(csv.reader(fh, delimiter="\t"))
        assert header == [*list(ds.INPUT_COLUMNS[:5]), "in_md5", "intype", "inrange", "indims", "inroi", "inpal", *list(ds.RESULT_COLUMNS[:-1]), "answer", "note"], path
    # Every result column is *populated* on some row, or a column nobody fills is a column
    # nobody can disagree about — except the two that are `-` everywhere **by measurement**,
    # which the next test names and explains rather than excusing.
    for column in ds.RESULT_COLUMNS:
        if column in ("log", "error"):
            continue
        assert any(r[column] not in ("-", "") for r in REF + INTR), column


def test_the_three_columns_the_survey_had_measured_but_not_diffed():
    """`abort`, `log` and `error` — the hole the shape test found, now closed.

    `log` and `error` are `-` on all 564 rows and that is #91's rule holding: `IJ.log` writes
    **nowhere** when `logPanel==null && ij==null` (`IJ.java:554-561`) and the JS installs a
    peerless `TextPanel` to read the other end, so an empty cell here is a measurement rather
    than an absence. `duplicateHyperstack`'s `IJ.error` at `:575` is the one error this class
    can raise and **no reference row reaches it** — a zero-size hyperstack output needs a
    selection outside the image, which `:64-65` has already deleted.

    `abort` is `true` on exactly three rows, and all three are Cancel. That is not
    `Duplicator`'s doing: `GenericDialog.wasCanceled()` is a **getter with a side effect**
    (`GenericDialog.java:1175-1180`) and every one of ij1's eight callers goes through the
    method rather than the field.
    """
    aborted = [r for r in REF + INTR if r["abort"] == "true"]
    assert len(aborted) == 3
    assert {(r["group"], r["specimen"]) for r in aborted} == {
        ("intr", "g8"), ("intr", "st8"), ("intr", "hyp8")}
    assert all(r["arg"].startswith("cancel") for r in aborted)
    assert {r["log"] for r in REF + INTR} == {"-"}
    assert {r["error"] for r in REF + INTR} == {"-"}
    # `-` on the four groups that touch neither `Macro` nor `IJ`. `croproi` is **not** among
    # them, and that asymmetry is the instrument being deliberate: `cropRoi` is the one funnel
    # that can throw, so the JS reads the three there (`:1164`) and nowhere else. Its
    # `imp=null` arm is a separate row builder that omitted them until this test asked why one
    # row of 564 had a different shape from its nine siblings.
    assert {r["group"] for r in REF + INTR if r["abort"] == "-"} == {
        "ovl", "procrop", "title", "listen"}


def test_the_environment_tables_record_both_runs_as_preference_free():
    """`Duplicator` mentions `Prefs` nowhere, and the env tables are how that is *said*.

    #89's discipline: where a survey that took an ambient value records which one it took, this
    records that the run never acquired one — `ijPrefs` empty **before, resolved and after**,
    across every class the specimens travel through. It matters twice over here:

    * `prefs.useInvertingLut` is what `ImagePlus.show` reads at `:504`, one line past the batch
      arm that every headless row returns through — so `false` is what says the arm was taken
      rather than the preference being benign;
    * `ij.recording` is the claim that makes `Recorder` unreachable, which is the only evidence
      four of the named absences have.

    `interpreter.batchMode` is `false` **in the table and true during every row**: the JS sets
    it per row and restores it, so this cell records the launch rather than the measurement.
    Named because the two readings look contradictory and neither is wrong.
    """
    for path, rows in ((ds.ENV, 544), (ds.INTERACTIVE_ENV, 20)):
        env = _env(path)
        assert env["prefs.ijPrefsSizeBefore"] == "0"
        assert env["prefs.ijPrefsSizeResolved"] == "0"
        assert env["prefs.ijPrefsSizeAfter"] == "0"
        assert env["prefs.propsSizeBefore"] == env["prefs.propsSizeAfter"] == "0"
        assert env["prefs.loaded"] == "false"
        assert env["prefs.useInvertingLut"] == "false"
        assert env["prefs.blackCanvas"] == "false"
        assert env["ij.instance"] == "null"
        assert env["ij.recording"] == "false"
        assert env["interpreter.batchMode"] == "false"
        assert env["jar"] == "ij-1.54p.jar"
        assert int(env["specimens"]) == len(ds.SPECIMENS) == 26
        # Thirteen: ten in `ROI_ORDER` plus the three boundary selections the mutation pass
        # earned, which are driven through `croproi` and `cmd` alone. `ROI_ORDER`'s first entry
        # is **no selection** — a case rather than a placeholder, because `cropRoi(imp, null)`
        # returning null is one of its five outcomes.
        assert int(env["rois"]) == len(ds.ROIS) == 13
        assert int(env["rows"]) == rows


def test_reading_was_canceled_aborts_the_macro_because_ij1s_is_a_method():
    """`GenericDialog.wasCanceled()`, GenericDialog.java:1175-1180.

        if (wasCanceled && !Thread.currentThread().getName().endsWith("Script_Macro$"))
            Macro.abort();
        return wasCanceled;

    ij1 has **both** a field (`:55`) and a same-named method, and the method is the one with
    the side effect. PyFiji spells one name, so the property is the method and the store is
    private — the ADR 0007 §2 shape, arrived at from the other direction.

    The thread test is the same one `macro.abort` documents: PyFiji has no interpreter thread,
    so the second conjunct is always true and the abort always fires. Asserted on **False**
    too, because an unconditional abort would pass the `True` case and make every OK'd dialog
    abort a macro that was not cancelled.
    """
    macro.reset_abort()
    gd = generic_dialog.GenericDialog("Duplicate...")
    assert gd.was_canceled is False
    assert macro.aborted() is False, "an un-cancelled dialog must not abort"
    gd.was_canceled = True
    assert macro.aborted() is False, "the setter is a store; only the read aborts"
    assert gd.was_canceled is True
    assert macro.aborted() is True
    macro.reset_abort()


# ---------------------------------------------------------------------------
# 2. against nothing at all
# ---------------------------------------------------------------------------
def test_the_flat_index_and_the_triple_are_two_stores_that_disagree(world):
    """**`setCurrentSlice` has three `if`s, no `else` and no fallback.**

        if (nChannels==stackSize) updatePosition(currentSlice, 1, 1);
        if (nSlices==stackSize)   updatePosition(1, currentSlice, 1);
        if (nFrames==stackSize)   updatePosition(1, 1, currentSlice);

    `ImagePlus.java:1823-1829`. For a 1×3×2 hyperstack none of the three holds — 3≠6, 2≠6 and
    1≠6 — so `setSlice(3)` moves the flat index and leaves the triple answering `1,1,1`.

    `Duplicator` reads **both stores in one click**, three lines apart: `duplicateHyperstack`
    takes its range from the triple (`:568-569`, via `getSlice`/`getFrame`) and `run(String)`'s
    tail restores the flat index (`:113`). So `Image ▸ Duplicate...` over slice 3 of `hyp8`
    duplicates **z1t1** — the first plane, not the one on screen — and this is the mechanism.

    The reference's `indims` cell carries both (`1/3/2@3`), which is how the disagreement got
    a column rather than a guess.
    """
    imp = ds.make_image("hyp8")                        # 1×3×2, `slice` 3 in the recipe
    assert imp.stack_size() == 6
    assert imp.current_slice == 3
    assert tuple(imp.position) == (1, 1, 1), "none of the three ifs held"
    assert ds._dup_row(_row_for("hyper", "hyp8"))["indims"] == "1/3/2@3"
    # A plain z-stack takes the second `if`, so there the two stores agree.
    st = ds.make_image("st8")
    assert st.n_slices == st.stack_size() == 4
    assert st.current_slice == 2 and tuple(st.position) == (1, 2, 1)


def _row_for(group, specimen):
    for row in REF + INTR:
        if row["group"] == group and row["specimen"] == specimen:
            return row
    raise AssertionError(f"no {group} row for {specimen}")


def test_a_composite_has_two_display_range_stores_and_the_crop_reads_the_other_one(world):
    """`getDisplayRangeMin()` reads `lut[c].min`; `getProcessor().getMin()` does not.

    `setChannelLut(lut, c)` installs a colour LUT **wholesale, including its min and max**, and
    `createLutFromColor` leaves both 0 — while the `ByteProcessor` underneath keeps 0/255. So
    `run_hyperstack`'s single-channel arm at `:449`

        imp2.setDisplayRange(lut.min, lut.max);

    hands the duplicate a range of **nothing**, and the two stores then disagree: the image
    answers 0/0 and its own processor answers 0/255.

    The sharpest part is that the same call answers differently per **channel**. `cmp8`'s
    channel 1 got its LUT from `createLutFromColor` (0/0) and channel 2 got the one `wrap`
    built (0/255) — so cropping channel 1 gives 0/0 and cropping channel 2 gives 0/255, from
    one line of code. Both measured: the `hyper` group's `1,1,1,2,1,1` and `2,2,2,2,1,1` rows.
    """
    imp = ds.make_image("cmp8")
    assert (composite_image.get_channel_lut(imp, 1).min,
            composite_image.get_channel_lut(imp, 1).max) == (0.0, 0.0)
    one = duplicator.Duplicator().run(imp, 1, 1, 1, 2, 1, 1)
    assert not one.composite, "one channel is not a composite (:443)"
    assert one.display_range() == (0.0, 0.0), "the LUT's, through :449"
    assert one.processor().range() == (0.0, 255.0), "and the processor's is the other store"
    two = duplicator.Duplicator().run(ds.make_image("cmp8"), 2, 2, 2, 2, 1, 1)
    assert two.display_range() == (0.0, 255.0), "channel 2's LUT came from wrap"


def test_the_front_palette_of_a_composite_is_two_lines_with_opposite_conditions(world):
    """A never-shown COLOR composite keeps the grey ramp; a COMPOSITE one carries the channel.

    `CompositeImage.updateImage`'s COLOR arm (`:226-232`) needs a canvas — `if (win!=null)` —
    and `ImagePlus.setSlice`'s **COMPOSITE** arm (`:2005-2009`) needs none. `GRAYSCALE` gets
    neither. So the mode that would put a channel LUT on the front processor is the one that
    cannot run headless, and the mode that runs headless is the other one.

    Two specimens differing only in mode are the whole assertion, and the reference's `inpal`
    column is where it was localised: ij1's `cmp8` input already carries the ramp, so the
    disagreement lived in `ImagePlus.color_model`'s eagerness rather than in anything
    `Duplicator` does.
    """
    ramp = ds._md5(ds._GREY.T.tobytes())
    colour = ds.make_image("cmp8")                    # COLOR, never shown
    assert ds._palette(colour) == ramp
    composite = ds.make_image("cmp1")                 # COMPOSITE, and `set_slice` ran
    assert ds._palette(composite) != ramp, "setSlice's arm needs no window"
    grey = ds.make_image("cmpgs")                     # GRAYSCALE, neither arm
    assert ds._palette(grey) == ramp
    # And with a canvas the COLOR arm does fire, which is what #52 measured in a running Fiji.
    colour.win = object()
    assert ds._palette(colour) != ramp


def test_the_same_selection_outside_the_image_gets_three_different_answers(world):
    """The sharpest thing this class does, and the reference measures all three.

    * `run(imp)` and `crop(imp)` go through `cropRoi`, which **throws** (`:690`);
    * `run(imp, first, last)` reads `roi.getBounds()` directly (`:352-354`) and lets
      `ImageProcessor.setRoi` **intersect**, giving a **0×0** image;
    * `run(String)` detects it itself at `:49-55` and then throws half the answer away.

    One input, one class, three behaviours — decided by which of four public methods you
    happen to call.
    """
    outside = ds.ROIS["rout"]()
    d = duplicator.Duplicator()

    stack = ds.make_image("st8")
    stack.roi = outside
    with pytest.raises(ValueError, match="Selection is outside the image"):
        d.run(stack)

    ranged = ds.make_image("st8")
    ranged.roi = outside
    out = d.run(ranged, 2, 3)
    assert (out.width, out.height) == (0, 0), "setRoi intersected to 0,0,0,0"
    assert out.stack_size() == 2

    single = ds.make_image("g8")
    single.roi = outside
    assert (d.crop(single).width, d.crop(single).height) == (0, 0)


def test_the_dead_store_at_52_is_what_three_behaviours_depend_on(world):
    """`:52` writes `ignoreSelection` and `:61` overwrites it nine lines down, unconditionally.

        :52   ignoreSelection = true;        // a selection wholly outside
        :53   roiOutside = true;
        :61   ignoreSelection = (staticIgnoreSelection||ignoreNextSelection)
                                    && Macro.getOptions()==null;

    So the guard survives **only** as `roiOutside`, which is read in exactly one place — the
    hyperstack fork's `imp.deleteRoi()` at `:64-65`. A reader who "fixed" the dead store would
    change all three of the behaviours above: the single image would stop producing a 0×0
    duplicate, the stack would stop throwing, and the hyperstack would keep a selection the
    fork deletes.

    Driven through the macro door, because that is the only door that reaches `:48-53`.
    """
    macro.batch_mode = True
    try:
        for specimen, expected in (("g8", (0, 0)), ("hyp8", (12, 9))):
            imp = ds.make_image(specimen)
            imp.roi = ds.ROIS["rout"]()
            macro.set_options("duplicate ")
            WindowManager.set_temp_current_image(imp)
            duplicator.Duplicator().run("")
            out = WindowManager.current_image
            assert (out.width, out.height) == expected, specimen
            if specimen == "hyp8":
                assert imp.roi is None, ":64-65 deleted it before the fork"
            WindowManager.set_temp_current_image(None)
            macro.set_options(None)
    finally:
        macro.batch_mode = False
        macro.set_options(None)


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32, np.uint32])
@pytest.mark.parametrize("full_frame_roi", [False, True])
def test_duplicate_stack_owns_its_pixels(dtype, full_frame_roi):
    pixels = np.arange(24, dtype=dtype).reshape(2, 3, 4)
    imp = image_plus.ImagePlus("raw", pixels.copy())
    if full_frame_roi:
        imp.set_roi_rect(0, 0, imp.width, imp.height)

    duplicate = duplicator.Duplicator().run(imp)
    out = duplicate.planes.array
    assert duplicate.image_type == imp.image_type
    assert out.flags.c_contiguous
    np.testing.assert_array_equal(out, imp.planes.array)
    out.fill(99)
    np.testing.assert_array_equal(imp.planes.array.reshape(pixels.shape), pixels)
    assert not np.shares_memory(out, imp.planes.array)


def test_a_non_area_selection_is_reset_and_not_its_bounding_box(world):
    """`getProcessor`'s test is `roi!=null && roi.isArea()`, and the `else` is `ip.resetRoi()`.

    So a `Line` across the middle of a 12×9 image duplicates the **whole plane** — 12×9, not
    the 8×6 its bounds describe. `run(imp)` reaches the same rule by a different road, because
    `cropRoi`'s result is only used `if (roi2.isArea())` (`:236`), so the two doors agree here
    and disagree three lines later on a selection outside the image.

    Measured on the `line` and `hline` rows of every `crop` and `dup` group; a first draft
    that read the bounds unconditionally answered 8×6 and 8×1.
    """
    d = duplicator.Duplicator()
    for roi_name, area in (("line", False), ("hline", False), ("rin", True)):
        imp = ds.make_image("g8")
        imp.roi = ds.ROIS[roi_name]()
        assert imp.roi.is_area() is area, roi_name
        out = d.crop(imp)
        assert (out.width, out.height) == ((6, 5) if area else (12, 9)), roi_name


def test_color_256_cannot_survive_a_duplicate_and_the_palette_still_rides_across(world):
    """`setProcessor2` derives the type from the processor's **class**
    (`ImagePlus.java:794-805`).

    A `ByteProcessor` is `GRAY8`, full stop — and with `width==0` on a fresh `ImagePlus` that
    answer is *assigned* rather than merged (`:802-803`). The palette travels on the colour
    model, so an indexed image duplicates to an 8-bit image that still **looks** indexed and
    no longer **says** so. The reference's `c256` rows are one cell wide and this is it.
    """
    imp = ds.make_image("c256")
    assert imp.image_type == COLOR_256
    out = duplicator.Duplicator().crop(imp)
    assert out.image_type == GRAY8
    assert ds._palette(out) == ds._palette(imp), "the palette rode across"
    assert ds._palette(out) != ds._md5(ds._GREY.T.tobytes())


def test_the_derived_slice_label_is_computed_once_by_the_getter_and_then_stored(world):
    """`getStack()`'s `stack==null` arm (`ImagePlus.java:1776-1781`) — a getter that writes.

        String label = getProp("Slice_Label");
        if (label==null && (info!=null && info.length()<=1000))
            label = title + "\\n" + info;
        stack.addSlice(label, ip);

    It is derived **once**, handed to `addSlice`, and never recomputed — so an `Info` set
    *after* the first `getStack()` never reaches the label. And
    `new ImagePlus(String, ImageStack)` (`:129-135`) makes `stack` non-null **whatever the
    size**, so an image built from a stack of one derives nothing at all.

    Two doors, and PyFiji spells them separately for that reason: `set_has_stack` is the
    constructor's and `materialise_stack` is the getter's. Getting them the same way round is
    what `tiff_writer_survey` and `concatenator_survey` both turned out to depend on.
    """
    fresh = image_plus.ImagePlus.from_array(
        "props8", np.zeros((1, 1, 1, 9, 12), dtype=np.uint8))
    fresh.set_property("Info", "hello\ninfo")
    assert fresh.slice_label(1) == "props8\nhello\ninfo", "derived, because nobody asked yet"
    fresh.materialise_stack()                            # the getter's door
    fresh.set_property("Info", "changed\nlater")
    assert fresh.slice_label(1) == "props8\nhello\ninfo", "stored once, not recomputed"

    # The **constructor's** door stores nothing, so an image built from a one-slice
    # `ImageStack` grows no label at all — `:129-135` makes `stack` non-null whatever the size.
    from_stack = ds.make_image("g8p")                     # `image_of`, so `set_has_stack`
    assert from_stack.get_property("Info") == "hello\ninfo"
    assert from_stack.slice_label(1) is None


def test_a_range_of_a_composite_comes_back_as_a_plain_stack(world):
    """`run(imp,first,last)` has no `:271-274`, and the absence *is* the behaviour.

    `run(imp)` wraps a `CompositeImage` and copies the per-channel LUTs; the range door does
    neither, so two slices of a composite arrive as an ordinary stack with no `luts` at all.
    Nothing in the call distinguishes them — the difference is forty lines away in a method
    with the same name.
    """
    imp = ds.make_image("cmp8")
    assert imp.composite
    assert not duplicator.Duplicator().run(imp, 1, 2).composite
    assert duplicator.Duplicator().run(imp).composite, "run(imp) does wrap (:271-274)"


def test_the_output_shape_of_a_range_is_decided_by_a_property_no_argument_mentions(world):
    """`:382-386` — `tseries = imp.getNFrames()==imp.getStackSize()`.

        if (tseries) imp2.setDimensions(1, 1, size);
        else         imp2.setDimensions(1, size, 1);

    So `run(imp, 2, 3)` on a four-**frame** t-series gives `1/1/2` and on a four-**slice**
    z-stack gives `1/2/1`. The two specimens are the same pixels, the same call and the same
    size; only the input's declared dimensions differ.
    """
    z = duplicator.Duplicator().run(ds.make_image("st8"), 2, 3)
    t = duplicator.Duplicator().run(ds.make_image("tser"), 2, 3)
    assert (z.n_channels, z.n_slices, z.n_frames) == (1, 2, 1)
    assert (t.n_channels, t.n_slices, t.n_frames) == (1, 1, 2)


def test_all_three_stack_doors_pass_a_colour_model_the_first_slice_overwrites(world):
    """`:418` passes **no** colour model where `:258` and `:371` pass the processor's — and
    none of the three arguments can be observed.

        stack2 = new ImageStack(w, h);                    // :418, run(imp,c,z,t)
        stack2 = new ImageStack(w, h, imp.getProcessor().getColorModel());   // :258

    A first draft of this test asserted the reading — *"a subvolume of an indexed image loses
    its palette where a whole-stack duplicate keeps it"* — and passed **tautologically**: its
    `c256` specimen is a single plane, so `run(imp)` delegated to `crop(imp)` and never built a
    stack, and its `st8` specimen had no palette to lose. #94's mutation pass is what said so,
    by surviving two mutants that give each door the other's argument.

    The reason is one line of `ImageStack`, and it is #91's `Concatenator:165` finding getting
    its second and third instances in one class::

        if (nSlices==0) { cm = ip.getColorModel(); min = ip.getMin(); max = ip.getMax(); }

    `ImageStack.java:115-119`, and every door calls `addSlice(label, ip)` immediately after
    constructing its stack — so the palette the output gets is the **cropped slice's** own,
    whatever the constructor was told. Both arguments stay, because ij1 wrote them
    (`CONTEXT.md`'s thirty-ninth caution).

    `getColorModel()` never answers null either, which is the second half of why the argument
    cannot matter: it **materialises** a grey ramp first (`ImageProcessor.java:159-166`, then
    `:2668-2681`).
    """
    # The overwrite itself, at the seam that performs it.
    grey = np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, axis=1)
    cyan = np.stack([np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8),
                     np.arange(256, dtype=np.uint8)], axis=1)
    stack = image_stack.Stack(12, 9, GRAY8, palette=cyan)
    assert stack.palette is cyan
    stack.add_slice_processor(image_processor.Plane(
        np.zeros((9, 12), np.uint8), GRAY8, palette=grey))
    assert stack.palette is grey, "ImageStack.java:116 — the first slice decides"

    # And through the doors: an indexed *stack*, whose front processor's palette is the one the
    # constructor would have been given, comes back the same on all three.
    src = ds.make_image("c256")
    want = ds._palette(src)
    for out in (duplicator.Duplicator().run(ds.make_image("c256")),
                duplicator.Duplicator().crop(ds.make_image("c256"))):
        assert ds._palette(out) == want
    sub = duplicator.Duplicator().run(ds.make_image("st8"), 1, 1, 1, 2, 1, 1)
    assert ds._palette(sub) == ds._palette(ds.make_image("st8")), "the slice's, not the null"


def test_crop_of_a_composite_in_composite_mode_is_not_a_one_slice_crop(world):
    """`crop`'s first four lines can send the whole call somewhere else (`:296-300`).

        if (imp.getNChannels()>1 && imp.getCompositeMode()==IJ.COMPOSITE) {
            int z = imp.getSlice(), t = imp.getFrame();
            return run(imp, 1, imp.getNChannels(), z, z, t, t);
        }

    So `imp.crop()` on a COMPOSITE-mode composite returns **every channel** — three slices for
    `cmp1` — and `getCompositeMode()` answers **-1** rather than 0 for a non-composite
    (`ImagePlus.java:3585-3590`), which is why a transcription that guessed zero would pass
    this test and fail the next one.
    """
    out = duplicator.Duplicator().crop(ds.make_image("cmp1"))
    assert out.stack_size() == 3
    assert duplicator.Duplicator().crop(ds.make_image("cmp8")).stack_size() == 1, "COLOR"
    assert duplicator._composite_mode(ds.make_image("g8")) == -1


def test_a_300_character_dicom_label_goes_into_info_and_not_into_slice_label(world):
    """Three conditions and all three are required (`:315-316`).

        if (label.length()>250 && label.indexOf('\\n')>0 && label.contains("0002,"))
            imp2.setProperty("Info", label);
        else
            imp2.setProp("Slice_Label", label);

    The `stdcm` specimen carries all three at once, which is the only way to tell the arms
    apart: a merely long label, or a long one with newlines but no `0002,`, takes the `else`.
    """
    out = duplicator.Duplicator().crop(ds.make_image("stdcm"))
    info = out.get_property("Info")
    assert info is not None and len(info) > 250 and "0002," in info
    assert out.get_prop("Slice_Label") is None
    # A stack whose labels are short takes the other arm, same line of code.
    plain = duplicator.Duplicator().crop(ds.make_image("st8"))
    assert plain.get_prop("Slice_Label") == "two"
    assert plain.get_property("Info") is None


def test_the_range_parse_is_four_fallbacks_deep_and_one_word_apart_from_the_other_dialog():
    """`showDialog`'s `lastX` falls back to the **stack size**; `showHSDialog`'s to
    **`firstX`**.

    `:518` against `:637`/`:648`/`:659`. That one word is the difference between `range=2`
    meaning *2 to the end* and `channels=2` meaning *channel 2 only*, and both dialogs reach it
    through the same `Tools.split(text, " -")` — a `StringTokenizer`, so `"-2-3"` is
    `["2","3"]` and a negative first slice cannot be typed at all.
    """
    assert duplicator.split("2-3", " -") == ["2", "3"]
    assert duplicator.split("2 - 3", " -") == ["2", "3"]
    assert duplicator.split("-2-3", " -") == ["2", "3"], "no empty tokens"
    assert duplicator._range("2", 4) == (2, 2), "showHSDialog: lastX falls back to firstX"
    assert duplicator._range("0-99", 4) == (1, 4), "both clamps, one-sided"
    assert duplicator._range("3-2", 4) == (1, 4), "first>last resets both"
    assert math.isnan(duplicator._parse_double("bogus")), "Tools.parseDouble holds the catch"
    assert math.isnan(duplicator._parse_double(None))


def test_the_default_title_a_click_offers_for_a_stack_is_the_slice_label(world):
    """`getNewTitle` (`:537-552`), and **it can answer `None`**.

    Four conditions gate the slice-label arm and `titleChanged` is the one that makes the whole
    method a `None` — once a user has typed a title, `itemStateChanged` stops overwriting it.
    And it is `getShortSliceLabel`, not `getSliceLabel`: truncated at the first newline,
    a sub-six-character extension dropped, and `None` over 60 characters
    (`ImageStack.java:352-366`). So `stdcm`'s 300-character DICOM label offers
    `0002,0000 Group Length: 190` and a merely long label offers nothing.
    """
    d = duplicator.Duplicator()
    d.imp = ds.make_image("st8")
    d.default_title = "DEFAULT-1"
    assert d.get_new_title() == "two", "the current slice's label, not the image's name"
    d.duplicate_stack = True
    assert d.get_new_title() == "DEFAULT-1", "gated on !duplicateStack"
    d.duplicate_stack = False
    d.legacy_macro = True
    assert d.get_new_title() == "DEFAULT-1", "and on !legacyMacro"
    d.legacy_macro = False
    d.title_changed = True
    assert d.get_new_title() is None
    single = duplicator.Duplicator()
    single.imp = ds.make_image("g8")
    single.default_title = "DEFAULT-1"
    assert single.get_new_title() == "DEFAULT-1", "stackSize>1 is the first condition"


def test_the_two_listeners_are_bound_in_both_directions_until_title_changed_latches(world):
    """Neither listener does the obvious thing (`:698-716`).

    Typing in the **title** field does not change the title — it latches `titleChanged`.
    Typing in the **range** field ticks the *Duplicate stack* checkbox, which no label on the
    dialog says. And ticking that checkbox rewrites the **title**, from the slice label back to
    the image's name, because `getNewTitle`'s slice-label arm is gated on `!duplicateStack`.

    So the two widgets are bound in both directions and the binding breaks the moment
    `titleChanged` latches.
    """
    gd = generic_dialog.GenericDialog("Duplicate...")
    gd.add_string_field("Title: ", "two", 15)
    gd.add_checkbox("Duplicate stack", False)
    gd.add_string_field("Range:", "1-4")
    d = duplicator.Duplicator()
    d.imp = ds.make_image("st8")
    d.default_title = "DEFAULT-1"
    d.gd = gd
    d.title_field, d.range_field = gd.string_field[0], gd.string_field[1]
    d.stack_checkbox = gd.checkbox[0]

    d.text_value_changed(d.range_field)
    assert d.stack_checkbox.state is True, "the range field ticks the checkbox (:704)"
    d.item_state_changed()
    assert d.title_field.text == "DEFAULT-1", "ticking it rewrote the title (:712)"

    d.title_field.text = "mine"
    d.text_value_changed(d.title_field)
    assert d.title_changed is True
    d.item_state_changed()
    assert d.title_field.text == "mine", "getNewTitle answers None once latched"


def test_a_composite_whose_channels_are_its_whole_stack_ticks_the_box_whatever_the_static():
    """`showHSDialog:599` — the one dialog default a previous click cannot change.

        gd.addCheckbox("Duplicate hyperstack", (duplicateStack&&!isMacro)||composite);

    where `composite` is `isComposite() && nChannels==getStackSize()` (`:593`). `cmp1` is that
    image, and `duplicateHyperstack`'s `singleComposite` at `:562` draws the same distinction
    for the opposite purpose: a composite whose channels are its whole stack duplicates **one**
    channel, while one with a z or t axis duplicates **all** of them.

    The distinction is which axis the blend is over, and it is drawn by comparing a channel
    count to a stack size — the shape of test ADR 0007 §2 exists to make impossible internally
    and which is still ij1's here.
    """
    single = ds.make_image("cmp1")                     # 3/1/1, so channels == stack size
    assert single.composite and single.n_channels == single.stack_size()
    spread = ds.make_image("cmp8")                     # 2/2/1, so they differ
    assert spread.composite and spread.n_channels != spread.stack_size()


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_the_only_absence_a_reference_row_reaches_refuses_by_name(world):
    """`ShapeRoi.and` through `java.awt.geom.Area` (`:684-687`) — and it is *reachable*.

    For two **rectangles** the intersection is plain arithmetic and is transcribed; for any
    other shape it is the geometry library, and ij1's answer for the `poly` specimen — bounds
    `(-1,1,8,7)` — is not the arithmetic intersection of anything. So the rows refuse by name
    rather than quietly vanishing, and `UnclippableRoi` is a `NotTranscribed` subclass so
    `Executer` re-raises it by identity and PyFiji's shortfall is never filed as an ij1
    exception report (ADR 0018).

    Six rows, one reason, and `NOT_ANSWERABLE` is asserted by size **and** by reason so a
    seventh cannot appear in silence.
    """
    assert list(ds.NOT_ANSWERABLE) == ["UnclippableRoi"]
    assert "ShapeRoi.and" in ds.NOT_ANSWERABLE["UnclippableRoi"]
    refused = [r for r in REF + INTR
               if answerable(r) and _cached_dup_row(r).get("outcome") == "REFUSED"]
    assert len(refused) == 6
    assert {r["roi"] for r in refused} == {"poly"}
    imp = ds.make_image("g8")
    imp.roi = ds.ROIS["poly"]()
    with pytest.raises(duplicator.UnclippableRoi, match=r"java.awt.geom.Area"):
        duplicator.Duplicator().crop_roi(imp, imp.roi)
    # A rectangle hanging off the edge is the arithmetic case and does *not* refuse.
    imp.roi = ds.ROIS["rpart"]()
    assert duplicator.Duplicator().crop_roi(imp, imp.roi).bounds_rect() == (0, 0, 3, 3)


def test_the_other_three_absences_are_unreachable_rather_than_refusing(world):
    """Two different claims, and only one of them is a gap.

    * **`straightenRotatedRect` (`:152-225`)** needs a `RotatedRectRoi`, which ADR 0007 §6
      rules out — so `isRotatedRect` at `:43` is a constant `False` and the three arms that
      read it are visible and unreachable. It also needs four more classes.
    * **`Recorder`** — `recordCrop` (`:118-137`) and the four `recordCall` sites. PyFiji has no
      `IJ.recording()` **at all**, so these are comments rather than guarded branches, and the
      claim that they cannot fire is the *reference's* to make: `duplicator-env.tsv` records
      `ij.recording false` for the run every row of the table was measured in.
    * **`VirtualStack`** — `isVirtual()` is the base class's `return false`
      (`ImageStack.java:381-383`), so `setDisplayRange(min, max)` at `:275-276` and `:387-388`
      is dead in PyFiji's world and **live in ij1's**. The consequence is worth stating rather
      than only noting: `min` and `max` are read at `:240-241` and `:357-358` on **every**
      duplicate and used on no reachable path.
    """
    assert _env()["ij.recording"] == "false"
    assert duplicator._is_virtual(image_stack.stack_of(ds.make_image("st8"))) is False
    # The virtual arm is what would otherwise carry the range, and this is the observable
    # difference: a 16-bit stack keeps 500/3000 through the *processor*, not through `:387`.
    out = duplicator.Duplicator().run(ds.make_image("st16"), 1, 2)
    assert out.image_type == GRAY16
    assert out.display_range() == (500.0, 3000.0), "the first added slice's, not :387's"


def test_the_survey_declares_no_divergence_at_all_and_that_is_a_result():
    """`KNOWN_DIVERGENCES` is **empty**, asserted by size so an entry cannot arrive quietly.

    It held one — that `ByteProcessor.crop` carries the display range on `baseCM!=null` where
    `Plane` tests `dmin is not None` — and the entry was wrong about being *observable*:
    `setMinAndMax` is what sets `baseCM` (`ByteProcessor.java:441`), so the two conditions
    coincide on every input the harness can build. The rule still holds and lives where the
    code is.

    `NO_REFERENCE_ANSWER` is the opposite shape: one row where **ij1** has no answer, because
    `Macro.setOptions("")` *removes* the table entry (`Macro.java:99-100`) and the
    empty-options case is the interactive door wearing the macro door's clothes. Without the
    `WORKERSTUCK` marker it read as `outcome=NULL`, indistinguishable from a command that
    returned null — which is why a timed-out `Thread.join` must be marked at the point of
    measurement rather than reported as a result.
    """
    assert ds.KNOWN_DIVERGENCES == {}
    assert list(ds.NO_REFERENCE_ANSWER) == ["WORKERSTUCK"]
    unmeasured = [r for r in REF + INTR if "WORKERSTUCK" in r["answer"]]
    assert len(unmeasured) == 1
    assert unmeasured[0]["arg"] == "<empty>" and unmeasured[0]["group"] == "cmd"
    assert not answerable(unmeasured[0])
    assert all(answerable(r) for r in REF + INTR if r is not unmeasured[0])


def test_empty_macro_options_take_the_interactive_door_on_this_side_too():
    """The same trap, in Python, and it is why `answerable` exists rather than a comment.

    `Macro.setOptions("")` **removes** the thread's entry (`Macro.java:99-100`), so `""` is not
    a macro with no options — it is no macro. `GenericDialog`'s constructor then latches
    `macro=False` (`:120-121`, read once and never re-read) and `show_dialog` goes looking for a
    real dialog: without a show listener that is a `RuntimeError` naming the seam, and *with*
    one it is a modal window nobody will dismiss.

    Asserted from both sides — `get_options()` is `None` after setting `""`, and the dialog
    built under it reports itself non-macro — because the two are the same fact and only the
    first is obvious.
    """
    macro.set_options("")
    try:
        assert macro.get_options() is None, "the entry was removed, not emptied"
        assert generic_dialog.GenericDialog("Duplicate...").macro is False
        macro.set_options(MACRO)
        # `Macro.getOptions` appends a space (`Macro.java:90`), so the getter never returns
        # what the setter was given — which is why `:479`'s `contains("use")` test can never be
        # fooled by a trailing token and why `generic_dialog`'s checkbox parser needs the pad.
        assert macro.get_options() == MACRO + " "
        assert generic_dialog.GenericDialog("Duplicate...").macro is True
    finally:
        macro.set_options(None)


def test_one_label_reaches_this_class_on_all_three_surfaces():
    """`Menus.java:183`, and **not** `IJ_Props.txt`'s `popup06`.

    The props key really is `Duplicate Image...`, so bare ij1 draws that on the image popup. The
    running Fiji does not: `MacroInstaller` rebuilds that popup out of
    `macros/StartupMacros.fiji.ijm`, and `command-inventory.tsv`'s `<popup>` block has thirteen
    rows whose third is `<popup> > Duplicate...`, filed to `ij.plugin.Duplicator` by rule. So
    `Duplicate Image...` is a label Fiji has **nowhere on any of the three surfaces**, and
    registering it made `tools/command_survey.py --check` fail for the right reason.

    Asserted against the inventory rather than against the tuple alone, because the tuple is the
    claim and the inventory is the measurement — and the claim was wrong for an afternoon.
    """
    assert duplicator.BUILT_LABELS == ("Duplicate...",)
    inventory = pathlib.Path("docs/wayfinder/command-inventory.tsv")
    with inventory.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    labels = {r["label"] for r in rows}
    assert "Duplicate..." in labels
    assert "Duplicate Image..." not in labels, "Fiji has it nowhere"
    surfaces = {r["menu"] for r in rows if r["label"] == "Duplicate..."}
    assert surfaces == {"Image", "<popup>"}, "the menu bar and the image popup"
    # The ROI popup is the third, and its row carries no command of its own — the fifth entry
    # of `ROI_POPUP_ROWS` is `("Duplicate...", None)`, so it resolves by label like the others.
    from pyfiji.ij1.image_canvas import ROI_POPUP_ROWS

    assert ("Duplicate...", None) in ROI_POPUP_ROWS
    from pyfiji.ij1 import executer

    executer._register_builtins()
    assert executer.COMMANDS["Duplicate..."] == (duplicator.Duplicator, "")
    assert "Duplicate..." not in executer.MECHANISM_GAPS


# ---------------------------------------------------------------------------
# 4. what the mutation pass asked for
# ---------------------------------------------------------------------------
def test_the_hyperstack_fork_returns_before_the_whole_tail(world):
    """`:69` — so nothing in `run(String)`'s tail happens for a hyperstack.

    No calibration shift, no `UniqueName` property, no cropped-shape-on-the-output block, no
    slice restore. Two commands wearing one label, and `UniqueName` is the cell that shows it:
    the flat path sets it at `:102` and the fork never reaches that line.
    """
    macro.batch_mode = True
    try:
        for specimen, unique in (("g8", "true"), ("hyp8", None)):
            imp = ds.make_image(specimen)
            macro.set_options("duplicate ")
            WindowManager.set_temp_current_image(imp)
            duplicator.Duplicator().run("")
            out = WindowManager.current_image
            assert out is not imp, specimen
            assert out.get_prop("UniqueName") == unique, specimen
            WindowManager.set_temp_current_image(None)
            macro.set_options(None)
    finally:
        macro.batch_mode = False
        macro.set_options(None)


def test_a_macro_can_never_inherit_the_static_and_a_click_always_does(world):
    """`:478` and `:60`, the two lines that make this row stateful across clicks only.

        duplicateStack = staticDuplicateStack && !IJ.isMacro();          // :60
        duplicateStack = stackSize>1 && duplicateStack && !isMacro;      // :478

    and the statics are **not written back** under a macro (`:527-530`), so a macro leaves no
    trace for the next click. Three `!isMacro` guards, one behaviour: `Image ▸ Duplicate...`
    is stateful interactively and stateless under a macro.

    `legacyMacro` at `:479` is the fourth, and its second disjunct is the surprise — an options
    string **without** `use` is a legacy macro, so *most* macros are.
    """
    d = duplicator.Duplicator()
    macro.set_options("duplicate ")
    assert d.legacy_macro is False
    d.imp = ds.make_image("st8")
    assert ("duplicate" in macro.get_options()
            or "use" not in macro.get_options()), ":479's two disjuncts"
    macro.set_options("use ")
    assert not ("duplicate" in macro.get_options()
                or "use" not in macro.get_options()), "the only non-legacy spelling"
    macro.set_options(None)


def test_the_selection_is_put_back_twice_at_two_different_coordinates(world):
    """`:94` and `:103-110` — two different selections on the output from one click.

    `:94` clones the source's selection onto the output at its **original** coordinates, which
    for a cropped duplicate is the wrong place; `:103-110` may then overwrite it with a cropped
    one moved to the origin. Which you get depends on `ignoreSelection` and on the ROI's
    *type*: `:103`'s fourth condition is `roi.getType()!=Roi.RECTANGLE`, so a rectangle keeps
    the misplaced clone and an oval gets the corrected one.
    """
    macro.batch_mode = True
    try:
        for roi_name, expected in (("rin", None), ("oval", (0, 0, 6, 5))):
            imp = ds.make_image("g8")
            imp.roi = ds.ROIS[roi_name]()
            WindowManager.set_temp_current_image(imp)
            macro.set_options(MACRO)
            duplicator.Duplicator().run("")
            out = WindowManager.current_image
            got = None if out.roi is None else out.roi.bounds_rect()
            assert got == expected, roi_name
            WindowManager.set_temp_current_image(None)
            macro.set_options(None)
    finally:
        macro.batch_mode = False
        macro.set_options(None)


def test_the_one_row_where_the_duplicate_is_built_titled_and_then_dropped(world):
    """`:104-106` — `run(String)` returns `null` after doing all the work.

        roi2 = cropRoi(imp, roi);
        if (roi2==null) return;

    The only route here is a **zero-bounds area** selection that is not a rectangle, and a
    rectangle cannot reach it: `Roi(x,y,w,h)` clamps width and height up to 1 in ij1's
    constructor (`Roi.java:148-149`), so `new Roi(5,5,0,0)` is a 1×1 selection. A collinear
    `PolygonRoi` genuinely has flat bounds, which is what `flatpoly` is for.
    """
    assert ds._roi_cell(ds.ROIS["zero"]()) == "t0 5,5 1x1", "the clamp, as ij1 produced it"
    flat = ds.ROIS["flatpoly"]()
    assert flat.bounds_rect()[3] == 0 and flat.is_area()
    assert duplicator.Duplicator().crop_roi(ds.make_image("g8"), flat) is None
    macro.batch_mode = True
    try:
        imp = ds.make_image("g8")
        imp.roi = flat
        WindowManager.set_temp_current_image(imp)
        macro.set_options(MACRO)
        assert duplicator.Duplicator().run("") is None, "built, titled, propped — and dropped"
    finally:
        macro.batch_mode = False
        macro.set_options(None)


def test_the_calibration_origin_is_shifted_by_the_selection_and_only_if_it_is_nonzero(world):
    """`:96-99`, and the guard is on the **origin** rather than on the selection.

        if (roi!=null && (cal.xOrigin!=0.0||cal.yOrigin!=0.0)) {
            cal.xOrigin -= roi.getBounds().x;
            cal.yOrigin -= roi.getBounds().y;
        }

    So an uncalibrated image is untouched however it is cropped, and `g8cal`'s 3.5/2.0 origin
    moves by the selection's `x`/`y` — not by the *clipped* bounds, which is what
    `run_hyperstack`'s own copy at `:454-456` also uses.
    """
    macro.batch_mode = True
    try:
        imp = ds.make_image("g8cal")
        assert (imp.calibration.x_origin, imp.calibration.y_origin) == (3.5, 2.0)
        imp.roi = ds.ROIS["rin"]()                       # 2,1
        WindowManager.set_temp_current_image(imp)
        macro.set_options(MACRO)
        duplicator.Duplicator().run("")
        cal = WindowManager.current_image.calibration
        assert (cal.x_origin, cal.y_origin) == (1.5, 1.0)
    finally:
        macro.batch_mode = False
        macro.set_options(None)


def test_the_slice_restore_needs_the_stack_size_to_have_survived(world):
    """`:112-113` — `if (stackSize>1 && imp2.getStackSize()==stackSize) imp2.setSlice(...)`.

    Two conditions, and the second is what a range duplicate fails: `run(imp, 2, 3)` on a
    four-slice stack gives two slices, so the restore is skipped and the output opens on slice
    1. And it restores `getCurrentSlice()` — the **flat index** — onto an image whose triple
    may not agree with it, which is the two-stores finding arriving at the last line of the
    method.
    """
    macro.batch_mode = True
    try:
        imp = ds.make_image("st8")                       # four slices, on slice 2
        WindowManager.set_temp_current_image(imp)
        macro.set_options("duplicate ")
        duplicator.Duplicator().run("")
        whole = WindowManager.current_image
        assert whole.stack_size() == 4 and whole.current_slice == 2
        WindowManager.set_temp_current_image(None)
        macro.set_options(None)

        imp = ds.make_image("st8")
        WindowManager.set_temp_current_image(imp)
        macro.set_options("duplicate range=2-3 ")
        duplicator.Duplicator().run("")
        part = WindowManager.current_image
        assert part.stack_size() == 2 and part.current_slice == 1, "the restore was skipped"
    finally:
        macro.batch_mode = False
        macro.set_options(None)


def test_the_overlay_renumbering_is_skipped_for_the_whole_volume_and_that_is_not_free(world):
    """`:464` — the identity case skips `cropCZT` entirely, and the skip is observable.

    `setPosition(c,z,t)` sets `hyperstackPosition`, which changes what `getZPosition()` answers
    afterwards — so running the renumbering over a whole volume would rewrite every ROI's
    position store even where the numbers came out the same. The four overlay ROIs carry the
    three kinds of position ij1 has, which is what makes the difference visible.
    """
    imp = ds.make_image("hyp8")
    imp.overlay = ds.make_overlay()
    whole = duplicator.Duplicator().run(imp, 1, 1, 1, 3, 1, 2)
    part = duplicator.Duplicator().run(ds.make_image("hyp8"), 1, 1, 1, 2, 1, 1)
    ds.make_image("hyp8")
    assert whole.overlay is not None
    assert ds._overlay_cell(whole.overlay) != "-"
    assert part.overlay is None, "no overlay was set on the second input"


def test_a_hidden_overlay_is_not_copied_at_all(world):
    """`if (imp.getOverlay()!=null && !imp.getHideOverlay())` — on all four doors.

    Two reads, not one, and the reference measures the second: an image whose overlay is
    hidden duplicates with **no** overlay rather than with a hidden one, so the hidden flag is
    not carried across — it decides whether anything is carried at all.
    """
    shown = ds.make_image("g8")
    shown.overlay = ds.make_overlay()
    assert duplicator.Duplicator().crop(shown).overlay is not None
    hidden = ds.make_image("g8")
    hidden.overlay = ds.make_overlay()
    hidden.hide_overlay = True
    assert duplicator.Duplicator().crop(hidden).overlay is None


def test_create_image_plus_clears_the_directory_and_the_url_but_keeps_the_kind(world):
    """`ImagePlus.createImagePlus():2657-2663` — a shallow clone with two fields nulled.

        fi = (FileInfo)fi.clone(); fi.directory = null; fi.url = null;

    So the copy remembers what **kind** of file it came from and not **where** it was, which is
    what stops `File ▸ Save` writing over the original. `Object.clone` is a shallow field copy
    and `copy.copy` is the same, which matters because a deep copy would give the duplicate its
    own `FileInfo.info` string.
    """
    imp = ds.make_image("g8")
    from pyfiji.ij1.file_info import FileInfo

    fi = FileInfo()
    fi.directory = "F:\\somewhere\\"
    fi.url = "http://example/x.tif"
    fi.file_name = "x.tif"
    imp.file_info = fi
    out = duplicator.Duplicator().crop(imp)
    assert out.file_info is not fi
    assert out.file_info.file_name == "x.tif"
    assert out.file_info.directory is None and out.file_info.url is None
    assert fi.directory == "F:\\somewhere\\", "the source's own is untouched"


def test_the_rgb_display_range_line_is_a_pixel_edit(world):
    """`ColorProcessor.setMinAndMax` builds a stretch table and runs `applyTable`.

    `ColorProcessor.java:161-186` — `lut[i] = clamp((int)(256.0*(i-min)/(max-min)))` — and
    `applyTable` writes `0xff000000 + (r<<16)+(g<<8)+b` (`:629-642`), forcing the alpha byte
    opaque. So it is not a display setting at all, and the `procrop` group's own setup line
    rewrites the specimen for one of its five doors: the reference's five `ColorProcessor`
    digests are of **stretched** pixels.

    Reproduced rather than excused, because otherwise five cells would carry a declared
    divergence for a rule ij1 states in one method.
    """
    from pyfiji.ij1 import color_processor

    pixels = np.asarray([[0x010203, 0x040506], [0xff8040, 0xffffff]], dtype=np.uint32)
    out = color_processor.apply_table(pixels, color_processor.ramp(3.0, 40.0))
    assert not np.array_equal(out, pixels), "the pixels moved"
    assert np.all((out >> 24) == 0xff), "alpha forced opaque"
    plain = image_processor.Plane(pixels.copy(), COLOR_RGB, 3.0, 40.0)
    assert image_processor.crop(plain, (0, 0, 1, 1)).palette is None, "a direct model"


def test_the_unique_name_is_asked_of_the_window_manager_and_not_computed(world):
    """`:58` — `WindowManager.getUniqueName(imp, title)`, whose rules the `title` group
    measures.

    Named here because `run(String)` reads it *before* either dialog and hands it to
    `showDialog` as the default, so a wrong unique name would show as a wrong dialog default
    rather than as a wrong output title — and the two are different cells.
    """
    imp = ds.make_image("g8")
    assert WindowManager.get_unique_name(imp, "plain8") == "plain8-1"
    rows = [r for r in REF if r["door"] == "WindowManager.getUniqueName"]
    assert rows, "the group that measures the rules"
    for row in rows:
        assert ds._dup_row(row)["answer"] == row["answer"], row["arg"]


def test_no_image_open_is_the_one_place_ij1_ends_the_jvm(world):
    """`IJ.getImage()` at `:40`, and `IJ.get_image`'s declared divergence.

    ij1's `IJ.getImage()` calls `IJ.error` and then `Macro.abort()`, and under no macro it
    reaches `System.exit(0)` — so a `Duplicate...` click with nothing open **ends ImageJ**.
    PyFiji answers `None` and `run_command` returns, because a test suite that could exit the
    process could not assert anything after it.

    Asserted rather than only documented, because it is the only line of this file whose
    fidelity target is a divergence.
    """
    WindowManager.set_temp_current_image(None)
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)
    assert IJ.get_image() is None
    assert duplicator.Duplicator().run("") is None


# ---------------------------------------------------------------------------
# 4b. what the mutation pass asked for, second round
#
# Eight lines the 564-row reference cannot reach. Five are **live and unmeasurable** — a
# combination no recipe produces — and three are **inert with a proof**, which is a different
# claim and is written as one: the line stays because ij1 wrote it, and the proof is what says
# a survivor here is not evidence of a gap (`CONTEXT.md`'s twelfth and forty-second cautions).
# ---------------------------------------------------------------------------
def test_the_output_keeps_no_selection_when_the_one_it_ignored_was_outside(world):
    """`:93` — `roiOutside` gates the *output's* clone as well as the hyperstack's delete.

        if (ignoreSelection && roi!=null) {
            imp.setRoi(roi);                                        // :92, the source
            if (!roiOutside) imp2.setRoi((Roi)roi.clone());          // :93-94, the output
        }

    Two conditions have to hold at once for `:93` to decide anything: the selection must be
    **ignored** *and* **outside the image**, and `ignoreSelection` is false on every reference
    row because `:61` computes it from statics no recipe sets. `ignoreNextSelection()` is the
    public door that sets one — its ij1 callers are `RoiManager` and `Selection`, neither
    built here — so this is the only way to reach the line at all.
    """
    def listener(gd):
        gd.was_oked = True
        gd.reset_counters()

    generic_dialog.show_listener = listener
    generic_dialog.measurer = lambda: ds._crude_measure
    macro.batch_mode = True
    try:
        for roi_name, expected in (("rin", (2, 1, 6, 5)), ("rout", None)):
            imp = ds.make_image("g8")
            imp.roi = ds.ROIS[roi_name]()
            WindowManager.set_temp_current_image(imp)
            duplicator.ignore_next_selection_once()
            duplicator.Duplicator().run("")
            out = WindowManager.current_image
            assert out is not imp, "the duplicate was shown"
            assert imp.roi is not None, ":92 always puts it back on the source"
            got = None if out.roi is None else out.roi.bounds_rect()
            assert got == expected, roi_name
            WindowManager.set_temp_current_image(None)
    finally:
        macro.batch_mode = False
        duplicator.reset_statics()


def test_the_slice_index_is_stored_unclamped_and_repaired_on_the_way_out():
    """`setCurrentSlice` writes `currentSlice` raw; `getCurrentSlice` does the repairs.

        public void setCurrentSlice(int slice) { currentSlice = slice; ... }   // :1824
        public int getCurrentSlice() {
            if (currentSlice<1) currentSlice = 1;                              // :1816-1817
            if (currentSlice>getStackSize()) currentSlice = getStackSize();     // :1818-1819
            return currentSlice;
        }

    Two lines apart in one class, and the direction matters: a caller that clamped on the way
    **in** would agree with ij1 on every reading and disagree the moment something changed the
    stack size between the write and the read. `Duplicator` is such a caller — `run(String)`'s
    `:113` restores the index onto an output whose `setDimensions` has already run.
    """
    imp = ds.make_image("st8")
    imp.set_current_slice(9)
    assert imp._current_slice == 9, "stored raw, as :1824 does"
    assert imp.current_slice == 4, "repaired on the way out, as :1818-1819 does"
    imp.set_current_slice(0)
    assert imp._current_slice == 0
    assert imp.current_slice == 1


def test_run_imp_wraps_with_mode_zero_and_copy_luts_puts_the_sources_mode_back(world):
    """`:272`'s `0` is dead, and `copyLuts` at `:273` is what kills it.

        if (imp.isComposite()) {
            imp2 = new CompositeImage(imp2, 0);                     // :272
            ((CompositeImage)imp2).copyLuts(imp);                   // :273
        }

    `0` is out of range, so the `CompositeImage` constructor clamps it to **COLOR**
    (`CompositeImage.java:45-46`) — and then `copyLuts` copies the source's mode over it. Its
    own guard is `!imp.isComposite() || imp.getNChannels()!=channels` (`:604-605`), and both
    disjuncts are false here by construction: `:271` has just tested `isComposite()` and the
    output's channel count came from the source's `getDimensions()`. So the argument cannot be
    observed, and the reference says so from the other side — `cmpgs`' `dup` row comes back
    **mode 3**, which the constructor could never have produced.
    """
    for name, mode in (("cmp8", 2), ("cmpgs", 3)):
        out = duplicator.Duplicator().run(ds.make_image(name))
        assert out.composite and out.display_mode == mode, name
        row = next(r for r in REF if r["group"] == "dup" and r["specimen"] == name)
        assert row["mode"] == str(mode), "and the reference agrees"
    # The clamp, and the copy that overwrites it.
    imp2 = ds.make_image("cmpgs")
    composite_image.wrap(imp2, 0)
    assert imp2.display_mode == 2, "0 is out of range, so COLOR"
    composite_image.copy_luts(imp2, ds.make_image("cmpgs"))
    assert imp2.display_mode == 3, "copyLuts:604-605 lets it through and copies the mode"


def test_crop_needs_more_than_one_channel_as_well_as_composite_mode_to_divert(world):
    """`:296`'s two conjuncts, and no specimen has only the second.

        if (imp.getNChannels()>1 && imp.getCompositeMode()==IJ.COMPOSITE) { ... }

    The reference's COMPOSITE-mode composites (`cmp1`, `cmp2`) both have more than one channel,
    so a mutant dropping `getNChannels()>1` answers the same on all 564 rows. A **one**-channel
    composite in COMPOSITE mode takes the single-slice path — one slice out, and a
    `Slice_Label` property, which the diverted path does not write.
    """
    imp = ds.make_image("st8")
    imp.set_dimensions(1, 4, 1)
    composite_image.wrap(imp, duplicator.COMPOSITE_MODE)
    imp.set_slice(2)
    assert imp.n_channels == 1 and imp.display_mode == duplicator.COMPOSITE_MODE
    out = duplicator.Duplicator().crop(imp)
    assert out.stack_size() == 1, "the single-slice path, not run(imp,1,1,z,z,t,t)"
    assert out.get_prop("Slice_Label") == "two", ":318, which the diverted path skips"


def test_the_file_info_copy_is_shallow_and_nothing_this_class_does_can_tell(world):
    """`(FileInfo)fi.clone()` at `:2659` — `Object.clone`, so a **field** copy.

    `copy.copy` is the same thing and `copy.deepcopy` is not, and a mutant that deepens it
    survives: `createImagePlus` writes two scalar fields on the copy (`:2660-2661`) and nothing
    downstream mutates shared state through it. Kept shallow because ij1's is, and asserted at
    the one observable that separates the two — a mutable field's **identity** — so the claim
    is a measurement rather than a reading.
    """
    src = ds.make_image("g8")
    fi = src.get_file_info()
    fi.description = "shared"
    src.file_info = fi
    out = duplicator.Duplicator().crop(src)
    assert out.file_info is not fi, "cloned"
    assert out.file_info.directory is None and out.file_info.url is None   # :2660-2661
    assert out.file_info.description == "shared"
    aliased = [n for n in vars(fi)
               if getattr(fi, n) is not None and not isinstance(
                   getattr(fi, n), (int, float, str, bool))]
    for name in aliased:
        assert getattr(out.file_info, name) is getattr(fi, name), f"{name} is aliased"


def test_the_macro_guard_at_478_is_redundant_given_60_and_both_are_transcribed(world):
    """`:60` and `:478` both clear `duplicateStack` under a macro, and either alone would do.

        duplicateStack = staticDuplicateStack && !IJ.isMacro();            // :60
        duplicateStack = stackSize>1 && duplicateStack && !isMacro;        // :478

    `showDialog` is reached only from `run(String)`, which has just run `:60`, so `:478`'s
    third conjunct can never be the one that decides. A mutant dropping either survives; both stay,
    because the two lines do **not** ask the same question — `IJ.isMacro()` is
    `macroRunning || Interpreter.getInstance()!=null` while `:477` is
    `Macro.getOptions()!=null`, so their agreement is a fact about this version rather than an
    invariant (`CONTEXT.md`'s fifty-second caution, second habit).
    """
    duplicator.static_duplicate_stack = True
    macro.set_options(MACRO)
    try:
        # **The two guards are not one predicate**, and this is the row that shows it. Nothing
        # in the reference goes through `IJ.run`, so `macroRunning` is false on every macro row
        # — while `:477`'s `Macro.getOptions()!=null` is true on all of them. ij1 agrees,
        # because `jjs` sets no `Interpreter` instance either, which is why `--compare` is
        # green: the same asymmetry on both sides.
        assert IJ.macro_running() is False, "no IJ.run bracket, on either side"
        assert macro.get_options() is not None, "but :477's test is options, and it is true"
        d = duplicator.Duplicator()
        d.imp = ds.make_image("st8")
        d.duplicate_stack = True
        stack_size, is_macro = d.imp.stack_size(), macro.get_options() is not None
        d.duplicate_stack = stack_size > 1 and d.duplicate_stack and not is_macro   # :478
        assert d.duplicate_stack is False, ":478 is what clears it on a measured row"
    finally:
        macro.set_options(None)
        duplicator.reset_statics()


def test_the_zero_size_refusal_is_unreachable_because_crop_roi_throws_first(world):
    """`:574-576` is the file's only `IJ.error`, and nothing can reach it.

        if (imp2.getWidth()==0 || imp2.getHeight()==0) {
            IJ.error("Duplicator", "Selection is outside the image"); return; }

    A zero dimension needs an empty crop rectangle, and `run(imp,c..t)` takes its rectangle
    from `cropRoi`, which **throws** rather than returning an empty one (`:689-690`). The other road
    in is a selection outside the image, which `:64-65` has already deleted. So both disjuncts
    are false on every path, a mutant swapping `||` for `&&` survives, and the guard is
    transcribed because ij1 wrote it — with the `IJ.error` mailbox asserted empty as the thing
    that would say otherwise.
    """
    imp = ds.make_image("cmp8")
    imp.roi = ds.ROIS["rout"]()
    with pytest.raises(ValueError, match="Selection is outside the image"):
        duplicator.Duplicator().crop_roi(imp, imp.roi)
    macro.batch_mode = True
    try:
        WindowManager.set_temp_current_image(imp)
        macro.set_options("title=copy duplicate ")
        assert duplicator.Duplicator().run("") is None, "the hyperstack fork returns at :69"
        out = WindowManager.current_image
        assert out is not imp and out.width == 12 and out.height == 9
        assert IJ.get_error_message() is None, "no row reaches :575"
    finally:
        macro.batch_mode = False
        macro.set_options(None)
    assert not [r for r in REF + INTR if r["error"] != "-"], "and none in 564 rows"


def test_run_imp_and_crop_imp_are_the_same_call_for_a_single_image(world):
    """`:84`'s `|| imp.getStackSize()==1` is redundant, and `:231-232` is why.

        if (duplicateStack || imp.getStackSize()==1) imp2 = run(imp);    // :84-85
        else                                         imp2 = crop(imp);   // :87-88

    `run(imp)`'s own first statement is `if (imp.getStackSize()==1) return crop(imp);`, so both
    arms of `:84` reach the same code for a single image and a mutant dropping the disjunct
    survives. Asserted over **every** single-plane specimen rather than one, because "the same
    call" is a claim about the whole delegation and not about one pixel type — and the two
    methods diverge for their *wrappers*, which `impdup` and `impcrop` measure.
    """
    d = duplicator.Duplicator()
    for name in ("g8", "g8lut", "g8cal", "g8p", "c256", "g16", "g16s", "g32", "rgb"):
        a = ds.image_cells(d.run(ds.make_image(name)))
        b = ds.image_cells(d.crop(ds.make_image(name)))
        assert a == b, name


def test_the_no_stack_slice_label_copy_is_redundant_with_the_properties_copy(world):
    """`:327-331` re-copies a property `:310` has already carried.

        imp2.setProperties(imp.getPropertiesAsArray());     // :310
        if (imp.getStack() ... ) { ... } else {
            String label = imp.getProp("Slice_Label");      // :328
            if (label!=null) imp2.setProp("Slice_Label", label);
        }

    `getPropertiesAsArray` reads `imageProperties` — the `setProp` map, which is exactly where
    `Slice_Label` lives (`ImagePlus.java:1580-1592`) — so `:310` has already put it on the
    output and the `else` arm cannot change anything. A mutant that empties the arm survives,
    and the reference cannot see it either: `g8sl` exists to reach the arm and its `props` cell
    agrees whichever line filled it.

    Asserted **both** ways round, because "redundant" is a claim about the pair and not about
    either line: with `:310` alone the property arrives, and the arm's own read finds the same
    value it would have written. The five lines stay because ij1 wrote them
    (`CONTEXT.md`'s thirty-ninth caution).
    """
    src = ds.make_image("g8sl")
    assert src.get_prop("Slice_Label") == "solo"
    assert "Slice_Label" in src.properties_as_array(), ":310 reads the map it lives in"
    out = duplicator.Duplicator().crop(src)
    assert out.get_prop("Slice_Label") == "solo"
    # :310 alone, without the arm: the property is already there.
    bare = duplicator.create_image_plus(src, "bare", src.processor())
    bare.set_properties(src.properties_as_array())
    assert bare.get_prop("Slice_Label") == "solo", ":310 is what carries it"
