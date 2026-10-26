"""One class, three rows, and a mechanism boundary that runs straight through it — #388.

`ij.plugin.StackEditor` backs `Image ▸ Stacks ▸ Add Slice`, `▸ Delete Slice` and
`▸ Stack to Images`. `docs/wayfinder/command-effects.tsv:177`, `:178` and `:183` record all
three `OK` on both of ADR 0014's specimens. **Two of the three are transcribed and the third
refuses**, and §1 is why: the two that run move one slice through `setStack`, and the one
that refuses opens seventeen windows and closes the source's — `nimg=2>18` — which needs
`ij.gui.ImageWindow.close`, the mechanism `File ▸ Close` and `File ▸ Close All` have named
since [#305](https://github.com/aseeber/PyFiji/issues/305).

Findings: `docs/wayfinder/stack-editor-rows.md`.

§2 IS THE TWO CELLS, AND ONE OF THEIR TERMS CONTRADICTS THE OTHER SPECIMEN
=========================================================================
`Add Slice` records `img.pos` on both passes and they **disagree**:

    a   17 -> 18 slices, img.slice=1>2, img.pos **unmoved** at 1,1,1
    b   16 -> 17 slices, img.slice=1>2, img.pos=1,1,1 **>** 1,2,1

Same command, same arm, two plain z-stacks. No deterministic implementation reproduces both,
so this file has to choose, and it chooses **a** — for two reasons that are on the record
rather than on taste. The first is that a is derivable from the source and b is not:
`setCurrentSlice` reads ij1's raw `nChannels`/`nSlices`/`nFrames` fields (`ImagePlus.java:
1826-1828`) and `verifyDimensions` repairs those fields only from the four dimension
*getters* (`:1281`, `:1291`, `:1301`, `:1340`), so between `setStack(null, stack)` and
`setSlice(n+1)` — adjacent statements at `StackEditor.java:44-45` — the field still holds the
**old** count, no axis spans the stack, and the triple is left where it was. That is a's
answer, statement for statement. The second is that a was measured **twice**: `docs/wayfinder/cell-reproducibility.
tsv:177` says this row reproduces, and `tools/cell_reproducibility.py`'s own docstring says
that census is two runs of **specimen a**. b was measured once.

So PyFiji answers a's `img.pos` and `test_add_slice_leaves_the_position_where_specimen_a_did`
is where b's is asserted as the term PyFiji does not reproduce, with the count.
`ImagePlus._stale_dimensions` is the seam, and §3 is its arithmetic.

WHAT NO CELL REACHES, AND HOW §4 GRADES IT
==========================================
The two hyperstack arms, `StackEditor.java:73-160` and `:162-234`. Neither specimen is a
hyperstack or a composite, so every measured pass takes the plain arm — and the arms are
still built, because `ij.plugin.Resizer`'s `zScale` is the precedent for what a refusal here
would have been worth: #377 drafted one naming five absences and all five were already in the
tree. §4 grades them by reading, with the index arithmetic worked on paper, and §4's first
test is the one worth reading — `Add ▸ channel`'s loop floor differs by one between a prepend
and an append, and that off-by-one is the whole of how a channel lands in front of channel 1.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (commands, composite_image, executer,       # noqa: E402
                        generic_dialog, image_plus, image_stack, image_window,
                        macro, stack_editor)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.image_processor import Plane                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

ADD = "Add Slice"
DELETE = "Delete Slice"
TO_IMAGES = "Stack to Images"

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table, the abort flag and the thread name.

    This class has **no module-level state** — unlike `ij.plugin.Resizer`, whose five statics
    `tests/test_resizer.py` has to save and restore — so what is left is the three process-wide
    things a driven row moves. `StackEditor`'s four fields are per instance and `run` sets all
    four before dispatching, which `test_the_four_fields_are_read_before_the_dispatch` pins.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None
    IJ.logs.clear()


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns the front `ImagePlus`."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


@pytest.fixture
def ran(request, tmp_path):
    """The precondition for one specimen, then one row, on the arm the reference drove.

    The options string carries no key any dialog label would match, so every `get_next_*`
    reads its own default back — `command_effects.js`'s own way of suppressing a dialog.
    Neither of the two running rows opens a dialog on the arm a plain stack takes, so this is
    the *macro* arm only in the sense `docs/wayfinder/macro-fork.tsv:178` records: the one
    fork site in this class is `deleteHyperstackChannelSliceOrFrame`'s `Macro.getOptions` at
    `:180`, which a plain stack never reaches. Returns `(label, specimen)`.
    """
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    threading.current_thread().name = "Run$_test_stack_editor"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return label, which


def cell(key, label, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in ROWS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def hyperstack(channels, slices, frames, composite=False, width=4, height=3):
    """A `channels x slices x frames` image whose planes are `0, 1, 2 …` by flat index.

    The pixel value **is** the plane's one-based `getStackIndex`, which is what makes §4's
    assertions readable: after an insert or a delete the stack's values say exactly which of
    the original planes survived and in what order, and a blank slice is a plane of zeros.
    """
    n = channels * slices * frames
    arr = np.zeros((n, height, width), np.uint8)
    for i in range(n):
        arr[i, :, :] = i + 1
    imp = ImagePlus.from_array("h", arr)
    imp.set_dimensions(channels, slices, frames)
    if composite:
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    return imp


def order(imp):
    """One value per plane, in `getStackIndex` order — `hyperstack`'s readback."""
    return [int(image_stack.stack_of(imp).get_pixels(n)[0, 0])
            for n in range(1, imp.stack_size() + 1)]


def drive(imp, arg, choice, prepend=False):
    """One hyperstack arm, answered through the **macro** options the dialog reads.

    `GenericDialog.showDialog` returns without showing anything under macro options
    (`GenericDialog.java:1509-1512`) and every `get_next_*` then reads its value out of the
    string by the field's label -- ij1's own scripted route, and the one `command_effects.js`
    drives every row of the effect reference on. The keys are `macro.trim_key`'s: `Add` and
    `Delete current` both trim to their first word lower-cased, so `add=frame` and
    `delete=slice`. `Prepend` is a **checkbox**, so its key is bare and there is no `false`
    spelling at all -- `get_next_boolean`'s docstring is that hazard, and omitting the word is
    the only way to leave the box clear.

    The delete arm's shim (`StackEditor.java:179-186`) leaves alone an options string that
    already contains `delete=`, which is why the key is spelled out here rather than implied.
    """
    key = "add" if arg == "add" else "delete"
    options = f"{key}={choice}" + (" prepend" if prepend else "")
    WindowManager.set_current_image(imp)
    threading.current_thread().name = "Run$_test_stack_editor"
    macro.set_options(options)
    try:
        stack_editor.StackEditor().run(arg)
    finally:
        macro.set_options(None)


# ===========================================================================
# 1. The three rows, and where the class splits
# ===========================================================================

def test_this_class_owns_three_rows_and_all_three_are_registered_as_running():
    """Three labels in `MENU_ROWS`, none in a gap table, and `is_built` per label.

    ~~*"Two labels in `MENU_ROWS`, one in `MENU_GAPS`"*~~ until
    [#501](https://github.com/aseeber/PyFiji/issues/501), which built the window teardown
    `Stack to Images` was filed behind **and** the seventy lines above it that nothing had
    written. The shape `executer._register_module` requires is unchanged — no module may
    declare a label in both — and this module now declares no `MENU_GAPS` at all, which is a
    state `tests/test_menus.py`'s arithmetic reads as an empty contribution rather than a
    missing one.
    """
    assert stack_editor.MENU_ROWS == {ADD: "add", DELETE: "delete", TO_IMAGES: "toimages"}
    assert stack_editor.BUILT_LABELS == (ADD, DELETE, TO_IMAGES)
    assert not hasattr(stack_editor, "MENU_GAPS")
    assert executer.COMMANDS[ADD] == (stack_editor.StackEditor, "add")
    assert executer.COMMANDS[DELETE] == (stack_editor.StackEditor, "delete")
    assert executer.COMMANDS[TO_IMAGES] == (stack_editor.StackEditor, "toimages")
    for label in (ADD, DELETE, TO_IMAGES):
        assert executer.is_built(stack_editor.StackEditor, label)


def test_the_mechanism_this_class_shared_with_three_other_rows_is_gone():
    """`ij.gui.ImageWindow.close`, named from two files that did not know about each other.

    `ij1/commands.py` declared it for `File ▸ Close` and `File ▸ Close All` at #305; this
    class's third row reached the same method from `Image ▸ Stacks`, at `StackEditor.java:306`;
    and [#317](https://github.com/aseeber/PyFiji/issues/317) added a fourth that reaches it a
    third way — `Stack to Hyperstack...` does not call `close()` at all, it hands a live window
    to `ImageWindow`'s *replacing* constructor (`ImageWindow.java:107-131`), whose
    `previousWindow.close()` at `:125` is the same method one frame down. That set was written
    as a set of labels over one **method** rather than over one call shape, which is the
    distinction it existed to hold — and #501 is what it was holding it for: the method landed,
    three of the four ran, and the fourth turned out to want the other twenty-four statements
    of the constructor rather than the close inside it.

    So the assertion inverts: **no live refusal names that method**, and the one label left is
    filed under the constructor. Kept in this file rather than deleted, because a set that
    emptied is the evidence that the grouping was about the method and not about the class.

    **And the fourth label ran at [#580](https://github.com/aseeber/PyFiji/issues/580)**, so
    the assertion inverts a second time: the constructor is built too, and *no* live refusal
    names either member. That is the cleanest possible end for a set written over a method —
    both halves of one class paid, one ticket apart, with the grouping's own distinction (a
    set of labels over one **method** rather than over one call shape) having been load-
    bearing for exactly one ticket in between.
    """
    method = "ij.gui.ImageWindow.close"
    waiting = {label for label, gap in executer.MECHANISM_GAPS.items() if method in gap}
    assert waiting == set()
    for label in ("Close", "Close All", TO_IMAGES, "Stack to Hyperstack..."):
        assert label not in executer.MECHANISM_GAPS
    assert not [gap for gap in executer.MECHANISM_GAPS.values()
                if "replacing constructor" in gap]


def test_the_row_that_used_to_refuse_runs_at_both_doors():
    """A click and a Python caller reach the same transcription, which is what a landing
    turns `gel_analyzer._refuse`'s rule into.

    `Executer.run` reaches `StackEditor` for the label; `StackEditor().run("toimages")`
    reaches `convert_stack_to_images` directly. Neither raises, and the `None` argument that
    used to prove the refusal never touched its parameter now proves the opposite — the method
    reads `IJ.get_image()` at `:243` and returns on this port's declared divergence rather
    than on a raise.
    """
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    stack_editor.StackEditor().convert_stack_to_images(None)   # :241-245, no image
    factory, arg = executer.COMMANDS[TO_IMAGES]
    factory().run(arg)                                          # `run`'s own `get_image`


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_specimen_is_fijis_own_before_either_row_runs(staged):
    """The starting point, so a matching `after` digest cannot be two errors cancelling."""
    expected = "d3ad2131" if staged.width == 64 else "95e1f19c"
    assert cs.stack_digest(staged) == expected
    assert staged.stack_size() == (17 if staged.width == 64 else 16)
    assert staged.position == (1, 1, 1)
    assert staged.current_slice == 1


# ===========================================================================
# 2. The two cells
# ===========================================================================

@pytest.mark.parametrize("ran", [(DELETE, "a"), (DELETE, "b"), (ADD, "a")], indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Every key of the recorded cell, byte for byte, in the cell's order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff and a
    before-value belongs to the precondition, which differs by construction — ADR 0014's
    *What running it moved* is the after-side for that reason.

    `(ADD, "b")` is **not** in this list and the omission is the finding, not a gap: that cell
    disagrees with `(ADD, "a")` on `img.pos` and the next test is the whole account.
    """
    label, which = ran
    recorded = ROWS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert len(keys) == (7 if label == ADD else 5)
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("ran", [(ADD, "b")], indirect=True)
def test_add_slice_leaves_the_position_where_specimen_a_did(ran):
    """The one term of one cell PyFiji does not reproduce, and it is b's rather than a's.

    Six of specimen b's seven keys match. The seventh is `img.pos`, which b records moving to
    `1,2,1` where a records it **unmoved** at `1,1,1` — the same command on two plain z-stacks,
    so the two passes contradict each other and no deterministic rule can answer both.

    a's is the one the source derives (`ImagePlus._stale_dimensions`, and §3 is its
    arithmetic) and the one `docs/wayfinder/cell-reproducibility.tsv:177` saw twice;
    `tools/cell_reproducibility.py` ran its two sweeps on **specimen a**, so b's `img.pos` has
    been measured exactly once and has no derivation behind it. Asserted here in full so that
    the divergence is a *reading of the reference* rather than a silent six-of-seven.
    """
    recorded = ROWS[ADD]["after_b"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    agreed = [key for key in keys if key != "img.pos"]
    assert cs.observable(agreed) == "; ".join(
        part for part in recorded.split("; ") if not part.startswith("img.pos="))
    assert cell("img.pos", ADD, "b") == "1,2,1"
    assert cell("img.pos", ADD, "a") == "1,1,1"
    assert cs.observable(["img.pos"]) == "img.pos=1,1,1"
    assert cs.observable(["img.slice"]) == "img.slice=2" == f"img.slice={cell('img.slice', ADD, 'b')}"


@pytest.mark.parametrize("ran", [(ADD, "a"), (ADD, "b")], indirect=True)
def test_add_slice_puts_a_blank_slice_after_the_current_one(ran):
    """`img.n` rises by one and the new slice is **zeros**, in the front processor's type.

    The digest in the cell is the whole-stack one, so this is what it is a digest *of*: slice
    2 is `ip.createProcessor(width, height)` (`:43`) and every other slice is where it was.
    `img.labels` moves for the same reason — the label array gains a `null` at index 1.
    """
    _label, which = ran
    imp = WindowManager.current_image
    assert imp.stack_size() == (18 if which == "a" else 17)
    assert not image_stack.stack_of(imp).get_pixels(2).any()
    assert imp.slice_labels[:3] == [f"{'A' if which == 'a' else 'B'}1", None,
                                    f"{'A' if which == 'a' else 'B'}2"]
    assert imp.changes


@pytest.mark.parametrize("ran", [(DELETE, "a"), (DELETE, "b")], indirect=True)
def test_delete_slice_takes_the_current_one_and_does_not_move_the_slice_index(ran):
    """`img.slice` is in **neither** delete cell, and `:67`'s post-decrement is why.

        if (n--<1) n = 1;
        imp.setSlice(n);

    The comparison reads the old `n` and the assignment the new one, so at slice 1 the call is
    `setSlice(0)` — and `ImagePlus.setSlice`'s range guard (`:1972`) does nothing at all for an
    index outside `1..size`, which is #303's finding reached from a second row. So the index
    stays 1, the position stays `1,1,1`, and both cells carry five keys rather than seven.
    """
    _label, which = ran
    imp = WindowManager.current_image
    assert imp.stack_size() == (16 if which == "a" else 15)
    assert cell("img.slice", DELETE, which) is None
    assert cell("img.pos", DELETE, which) is None
    assert imp.current_slice == 1 and imp.position == (1, 1, 1)
    # Slice 1 is gone: what is now slice 1 is the old slice 2, by its label.
    assert imp.slice_labels[0] == ("A2" if which == "a" else "B2")


@pytest.mark.parametrize("ran", [(ADD, "a"), (ADD, "b"), (DELETE, "a"), (DELETE, "b")],
                         indirect=True)
def test_neither_row_logs_anything_or_aborts(ran):
    """No `log` term in any of the four cells, and none produced.

    Worth asserting beside the cell rather than trusting it: `Executer.run` swallows a
    `Throwable` into `IJ.logs` (`Executer.java:77-78`), so an exception on an arm the cell
    does not name would leave every compared key right and one log line behind.
    """
    assert IJ.logs == []
    assert not macro.aborted()


def test_delete_slice_refuses_a_single_image_with_fijis_own_sentence():
    """`:52` — `nSlices<2` is an `IJ.error` and an abort, and no cell records it.

    The one-argument `IJ.error` aborts the macro (`IJ.java:823-829`), which is why this is
    two assertions rather than one: a row that showed the dialog and let the macro continue
    would look the same in the log.
    """
    imp = ImagePlus.from_array("one", np.zeros((3, 3), np.uint8))
    WindowManager.set_current_image(imp)
    threading.current_thread().name = "Run$_test_stack_editor"
    stack_editor.StackEditor().run("delete")
    assert IJ.logs == ['<<error>> "Delete Slice" requires a stack']
    assert macro.aborted()
    assert imp.stack_size() == 1


def test_run_takes_no_arm_for_an_argument_the_chain_does_not_name():
    """`:23-27` is an `equals` chain with **no else**, so a fourth argument is silent.

    ij1's own shape, and it is worth a test because the obvious port is an `if/elif/else`
    ending in a raise — which would make `IJ.runPlugIn("ij.plugin.StackEditor", "nonesuch")`
    an error where ij1 does nothing.
    """
    imp = ImagePlus.from_array("s", np.zeros((2, 3, 3), np.uint8))
    WindowManager.set_current_image(imp)
    stack_editor.StackEditor().run("nonesuch")
    assert imp.stack_size() == 2 and not imp.changes and IJ.logs == []


def test_the_four_fields_are_read_before_the_dispatch():
    """`:18-21` reads the image and its three sizes, then `:23` dispatches.

    All three arguments pay for the four reads, and `n_slices` is the count **before** the
    edit and stays there: `deleteSlice` tests `nSlices<2` (`:52`) and
    `nSlices==imp.getNChannels()` (`:54`) against it, so a port that re-read the count inside
    `delete_slice` would route a composite differently.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 3, 5), np.uint8))
    WindowManager.set_current_image(imp)
    editor = stack_editor.StackEditor()
    editor.run("nonesuch")
    assert editor.imp is imp
    assert (editor.n_slices, editor.width, editor.height) == (4, 5, 3)


def test_a_row_with_no_image_open_returns_rather_than_ending_the_process():
    """`IJ.get_image`'s declared divergence, reached from this class's first statement.

    ij1's `IJ.getImage()` calls `System.exit(0)` with no ImageJ instance (`IJ.java:1811`);
    PyFiji returns `None` and every caller tests for it. `run` is one of those callers, and
    without the test `imp.getStackSize()` at `:18` would raise an `AttributeError` where ij1
    raises nothing at all.
    """
    WindowManager.reset()
    stack_editor.StackEditor().run("add")
    assert IJ.logs == ["<<error>> No Image: There are no images open"], IJ.logs


# ===========================================================================
# 3. The four primitives the two rows needed
# ===========================================================================

def _stack_of(values, labels=None):
    """An `image_stack.Stack` whose slice `n` is filled with `values[n-1]`."""
    imp = ImagePlus.from_array("s", np.array(
        [np.full((2, 2), v, np.uint8) for v in values]))
    stack = image_stack.stack_of(imp)
    if labels is not None:
        stack.labels[:] = list(labels)
    return stack


def _values(stack):
    return [int(stack.get_pixels(n)[0, 0]) for n in range(1, stack.size() + 1)]


def test_insert_slice_processor_takes_a_zero_based_index_in_a_one_based_class():
    """`ImageStack.java:147-160` — the new slice becomes slice **n+1**.

    Every other index in `ImageStack` is one-based and this one is not, which is the whole of
    what a reader has to get right. `StackEditor.addSlice` passes `getCurrentSlice()` and then
    lands on `setSlice(n+1)`, so the plain call inserts *after* the current slice; the same
    call with `n-1` under `IJ.altKeyDown()` (`:42`) inserts in front of it.
    """
    blank = Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8)
    for n, expected in ((0, [0, 1, 2, 3]), (1, [1, 0, 2, 3]), (3, [1, 2, 3, 0])):
        stack = _stack_of([1, 2, 3])
        stack.insert_slice_processor(blank, None, n)
        assert _values(stack) == expected, n


def test_insert_slice_processor_treats_zero_and_one_alike_below_the_shift():
    """`:153`'s `int first = n>0?n:1;` — the loop's floor, and it is the only use of `n==0`.

    The rotation runs down to `first`, so `n=0` shifts from index 1 up and then writes index
    0, and `n=1` shifts from index 1 up and writes index 1. **The two produce different
    stacks**, which is what makes `first` a floor rather than a special case: it exists so the
    loop never reads `stack[-1]`.
    """
    blank = Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8)
    at_zero, at_one = _stack_of([1, 2, 3]), _stack_of([1, 2, 3])
    at_zero.insert_slice_processor(blank, "new", 0)
    at_one.insert_slice_processor(blank, "new", 1)
    assert _values(at_zero) == [0, 1, 2, 3]
    assert _values(at_one) == [1, 0, 2, 3]
    assert at_zero.labels[0] == "new" and at_one.labels[1] == "new"


def test_insert_slice_processor_raises_where_ij1_raises():
    """`:148-149` — `n<0 || n>nSlices`, against the size **before** the append.

    One of the three methods in `ImageStack` that really do throw `outOfRange`; the other two
    are `deleteSlice` (`:164-165`) and `setSliceLabel` (`:296-300`). `getSliceLabel` is the
    one that does not, which #388 corrected — see `tests/test_concatenator.py`.
    """
    stack = _stack_of([1, 2, 3])
    blank = Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8)
    for bad in (-1, 4):
        with pytest.raises(IndexError):
            stack.insert_slice_processor(blank, None, bad)
    assert stack.size() == 3, "the append at :150 did not happen either"


def test_verify_dimensions_repairs_the_three_counts_the_way_ij1_does():
    """`ImagePlus.verifyDimensions`, ImagePlus.java:1351-1364 — both arms.

    The second arm is the one every `StackEditor` row takes: `1x17x1` against 18 planes
    collapses to `1x18x1`, which is `Add Slice`'s `img.dims` term and the only place that 18
    comes from. The **first** arm is not dead — a degenerate z axis with a real channel or
    frame axis keeps that axis, so a five-channel composite losing a channel comes back as
    four channels rather than as a four-slice z-stack.
    """
    assert image_stack.verify_dimensions(1, 17, 1, 18) == (1, 18, 1)
    assert image_stack.verify_dimensions(1, 16, 1, 15) == (1, 15, 1)
    assert image_stack.verify_dimensions(5, 1, 1, 4) == (4, 1, 1)      # :1354-1355
    assert image_stack.verify_dimensions(1, 1, 5, 4) == (1, 1, 4)      # :1356-1357
    # Both axes real: the first arm's `nSlices==1` test fails and the second flattens.
    assert image_stack.verify_dimensions(2, 3, 4, 30) == (1, 30, 1)
    # Nothing to repair, and the triple comes back untouched.
    assert image_stack.verify_dimensions(2, 3, 4, 24) == (2, 3, 4)


def test_the_stale_dimension_interval_is_what_leaves_the_position_alone():
    """`ImagePlus._stale_dimensions`, and it is asserted from both sides.

    ij1's `setCurrentSlice` (`:1826-1828`) compares the **fields** to `getStackSize()`, and
    `setStack(String, ImageStack)` sets no fields — so a stack that has just grown is compared
    against the count it had, no axis spans it, and the triple is left where it was. PyFiji's
    dimensions are the plane source's shape and can never be stale, so the interval is handed
    to the image by `image_stack.set_stack` and consumed by `set_current_slice`.

    The second half is the control: with the interval **absent**, the same `set_slice` moves
    the position — so this is a property of the stale triple and not of the clamp.
    """
    imp = ImagePlus.from_array("s", np.zeros((17, 2, 2), np.uint8))
    stack = image_stack.stack_of(imp)
    stack.insert_slice_processor(
        Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8), None, 1)
    image_stack.set_stack(imp, stack)
    assert imp._stale_dimensions == (1, 17, 1)
    assert imp.dimensions()[2:] == (1, 18, 1), "the getters answer the repaired triple"
    assert imp._stale_dimensions is None, "and `getDimensions` ends the interval (:1340)"

    imp2 = ImagePlus.from_array("s", np.zeros((17, 2, 2), np.uint8))
    stack2 = image_stack.stack_of(imp2)
    stack2.insert_slice_processor(
        Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8), None, 1)
    image_stack.set_stack(imp2, stack2)
    imp2.set_slice(2)
    assert imp2.current_slice == 2 and imp2.position == (1, 1, 1)

    imp2.set_slice(3)                      # the interval is over; the axis spans the stack
    assert imp2.position == (1, 3, 1)


def test_a_set_stack_that_does_not_change_the_size_opens_no_interval():
    """`image_stack.set_stack`'s guard — the triple is written only when the repair moved it.

    Every other caller of that function (`binner`, `filters3d`, `resizer`) either keeps the
    plane count or changes it and never calls `set_current_slice` afterwards, so the guard is
    what keeps their cells where they were. Asserted rather than assumed, because a stale
    triple left on an image is read by the **next** command to move its slice.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 2, 2), np.uint8))
    stack = image_stack.stack_of(imp)
    image_stack.set_stack(imp, stack)
    assert imp._stale_dimensions is None
    imp.set_slice(3)
    assert imp.position == (1, 3, 1)


def test_get_short_slice_label_is_one_rule_read_through_two_stores():
    """`ImageStack.java:281-293`, on a `Stack` and on an `ImagePlus`, through one function.

    ADR 0007 puts the canonical labels on the image and the adapter keeps its own list, so the
    shortening had to stop being a method body before there could be a second door onto it.
    Three rules and the middle one is easy to miss — a 4-character tail starting `.` is dropped
    only when the last character is **not** a digit.
    """
    labels = ["plain", "slice.tif", "scan.001", "\nleading", "head\ntail", "z" * 70, None]
    stack = _stack_of(range(1, len(labels) + 1), labels)
    got = [stack.get_short_slice_label(n) for n in range(1, len(labels) + 1)]
    assert got == ["plain", "slice", "scan.001", None, "head", "z" * 60, None]

    imp = ImagePlus.from_array("s", np.zeros((len(labels), 2, 2), np.uint8))
    imp.slice_labels = list(labels)
    assert [imp.short_slice_label(n) for n in range(1, len(labels) + 1)] == got
    assert image_plus.shorten_slice_label("slice.tif", 3) == "sli", "`max` is a parameter"


def test_get_short_slice_label_has_no_bounds_check_of_its_own():
    """`:282-283` is the getter plus one null test, which is why `getSliceLabel` returns null.

    An out-of-range `n` and an unlabelled slice take the same exit. That only works because
    the getter answers `null` rather than throwing — the inversion #388 corrected, and the
    reason it had to be corrected before this method could be written.
    """
    stack = _stack_of([1, 2], ["a", "b"])
    assert stack.get_short_slice_label(0) is None
    assert stack.get_short_slice_label(3) is None
    assert stack.get_slice_label(3) is None


# ===========================================================================
# 4. The two hyperstack arms — no cell reaches either
# ===========================================================================

def test_add_slice_routes_a_hyperstack_away_and_delete_slice_uses_a_different_test():
    """`:31` and `:54`, and the asymmetry is ij1's.

    Adding routes away for **any** composite; deleting routes away for a composite only when
    the stack is all channels, because the delete dialog's choice list is built from the axes
    that are real (`:169-174`) and a composite with a real z or t axis is already a hyperstack
    by the first test. A port that wrote the same condition twice would send a
    three-channel-by-four-slice composite down the delete arm's channel branch.
    """
    both = hyperstack(1, 3, 2)
    assert both.is_hyperstack()

    channels_only = hyperstack(3, 1, 1, composite=True)
    assert not channels_only.is_hyperstack(), "one real axis is not a hyperstack"
    assert channels_only.composite
    editor = stack_editor.StackEditor()
    editor.imp, editor.n_slices = channels_only, channels_only.stack_size()
    assert editor.n_slices == channels_only.n_channels, "so :54's second conjunct holds"


def test_add_frame_appends_one_blank_plane_per_channel_and_slice():
    """`:98-107` — `channels*slices` blanks at one index, which does not move in the loop.

    A 2x3x2 image is twelve planes in `getStackIndex` order; adding a frame after the current
    one puts six zeros at the end of frame 1's block, so the second frame's planes shift up by
    six and the flat order reads `1..6, 0 x6, 7..12`.
    """
    imp = hyperstack(2, 3, 2)
    imp.set_position(1, 1, 1)
    drive(imp, "add", "frame", prepend=False)
    assert imp.dimensions()[2:] == (2, 3, 3)
    assert order(imp) == [1, 2, 3, 4, 5, 6] + [0] * 6 + [7, 8, 9, 10, 11, 12]


def test_prepending_a_frame_puts_the_blanks_at_index_zero():
    """`:100-101` — `if (prepend) index = 0`, and the two `setPosition`s at `:155-158`.

    The double move is ij1's own: after a prepend the image is sent to the *last* position and
    then to `1,1,1`, which is how the three sliders re-read their ranges before landing at the
    origin. Both calls clamp, so the observable is the origin either way — asserted because a
    port that dropped the first call would be right by accident.
    """
    imp = hyperstack(2, 3, 2)
    imp.set_position(2, 2, 2)
    drive(imp, "add", "frame", prepend=True)
    assert order(imp) == [0] * 6 + list(range(1, 13))
    assert imp.position == (1, 1, 1)


def test_add_slice_to_all_volumes_walks_the_frames_backwards():
    """`:108-119` — one blank per channel, per frame, and `for (int t=frames; t>=1; t--)`.

    The direction is the finding: an index computed for frame `t` is still valid when frame
    `t+1` has already grown, and a forward walk would insert every later frame's blanks in the
    wrong place. A 2x2x2 image adding a z after z1 reads `1,2, 0,0, 3,4` per frame.
    """
    imp = hyperstack(2, 2, 2)
    imp.set_position(1, 1, 1)
    drive(imp, "add", "slice", prepend=False)
    assert imp.dimensions()[2:] == (2, 3, 2)
    assert order(imp) == [1, 2, 0, 0, 3, 4, 5, 6, 0, 0, 7, 8]


def test_add_channel_steps_down_by_channels_and_its_floor_moves_with_prepend():
    """`:120-136` — and `minIndex` is **0** for a prepend and 1 otherwise.

    The loop walks `index` down by `channels` from the current channel's last plane, so one
    blank lands in every (z, t) volume. The floor is the whole of how a prepended channel gets
    *ahead* of channel 1: `addSlice(…, 0)` is the only index that writes `stack[0]`, and a
    floor of 1 could never reach it. `c1` is set to 0 at `:128` for the same reason, which is
    what puts the new LUT at index 0 in the test below.
    """
    appended = hyperstack(2, 2, 1)
    appended.set_position(2, 1, 1)
    drive(appended, "add", "channel", prepend=False)
    assert appended.dimensions()[2:] == (3, 2, 1)
    assert order(appended) == [1, 2, 0, 3, 4, 0]

    prepended = hyperstack(2, 2, 1)
    prepended.set_position(2, 1, 1)
    drive(prepended, "add", "channel", prepend=True)
    assert order(prepended) == [0, 1, 2, 0, 3, 4]


def test_a_composite_gaining_a_channel_gets_a_white_lut_at_the_new_index():
    """`:139-152` — `luts2` is one longer, `createLutFromColor(white)` goes in at `c1`.

    Two things have to be true for this to work and both are #388's: the LUT array is
    re-derived at the **new** length by `image_stack.set_stack_dimensions` (ij1's
    `completeReset` at `ImagePlus.java:858`), and only then can `set_channel_lut` accept the
    extra index. White is the grayscale ramp — `LUT.java:83-99` — so the assertion is on the
    ramp rather than on a colour name.
    """
    imp = hyperstack(2, 1, 1, composite=True)
    composite_image.set_channel_lut(imp, composite_image.lut_from_color((255, 0, 0)), 1)
    composite_image.set_channel_lut(imp, composite_image.lut_from_color((0, 255, 0)), 2)
    imp.set_position(1, 1, 1)
    drive(imp, "add", "channel", prepend=True)
    assert imp.n_channels == 3 and len(imp.luts) == 3
    ramp = np.arange(256, dtype=np.uint8)
    assert np.array_equal(imp.luts[0].palette[:, 0], ramp), "white at the prepended index"
    assert np.array_equal(imp.luts[1].palette[:, 0], ramp), "the old channel 1, red"
    assert not imp.luts[1].palette[:, 1].any()


def test_delete_offers_only_the_axes_that_are_real_and_add_offers_all_three():
    """`:169-174` against `:80` — the two dialogs of one class do not offer the same thing.

    `Add` offers `channel`, `slice`, `frame` whatever the image is, because a degenerate axis
    is exactly what a caller might want to grow. `Delete` offers only what there is more than
    one of, so `choices[0]` is `channel` for a three-channel z-stack and `slice` for a
    single-frame one — which is the value `default_choice` falls back to when neither of its
    two tests fires.

    Asserted through `stack_editor.delete_choices` because ij1's list is a local and the
    **widget arm of this dialog cannot lay out** — see the test below. Without the seam this
    rule would have had no door onto it at all.
    """
    assert stack_editor.CHOICES == ("channel", "slice", "frame")
    assert stack_editor.delete_choices(1, 3, 2) == ["slice", "frame"]
    assert stack_editor.delete_choices(3, 4, 1) == ["channel", "slice"]
    assert stack_editor.delete_choices(4, 1, 1) == ["channel"]
    assert stack_editor.delete_choices(2, 3, 4) == list(stack_editor.CHOICES)


def test_one_default_rule_serves_both_dialogs_and_its_test_order_decides_a_5d_image():
    """`:81-85` and `:175-179` — written twice in ij1, identical but for `choices[0]`.

    A t-series with one z defaults to `frame`, anything with a real z axis to `slice`, and
    only an image with neither keeps whatever the list's first entry is. **The order of the
    two tests is what a 5-D image turns on**: it has `slices>1` and `frames>1`, the first test
    fails on `slices==1`, and it lands on `slice`. Reversing them gives a 5-D image the same
    answer a t-series gets, which is the reading a skim produces.

    The fall-through is where the two dialogs differ, and it is why `first` is a parameter:
    `Add`'s is always `channel` and `Delete`'s is its own list's head.
    """
    default = stack_editor.default_choice
    assert default("channel", 1, 4) == "frame"              # a t-series
    assert default("channel", 4, 1) == "slice"              # a z-stack
    assert default("channel", 3, 2) == "slice"              # 5-D: the order decides
    assert default("channel", 1, 1) == "channel"            # neither test fires
    assert default("slice", 1, 1) == "slice", "Delete's list head, not CHOICES'"


@pytest.mark.parametrize("arg", ["add", "delete"])
def test_both_dialogs_refuse_to_lay_out_under_the_widget_arm(arg):
    """Neither hyperstack dialog can be *shown*, and the mechanism is not this class's.

    `generic_dialog.arrange_grid` raises `GridBagLayout's column-growth pass`
    ([#324](https://github.com/aseeber/PyFiji/issues/324)) for both of them, so the arms §4
    drives are the **macro** arms — which is the arm every row of the effect reference was
    measured on and the one `drive` uses. `ij.plugin.Resizer`'s `Size...` is the nearest
    neighbour: `tests/test_resizer.py` §7 pins the same split for the same reason, a row that
    runs scripted and refuses at its own dialog.

    Driven with **no** macro options, which is the state a click arrives in, and under a zero
    measurer so the verdict cannot be blamed on the font: the two columns the `Panel` spans
    are short by a pixel, and no measurer changes that they are short.
    """
    imp = hyperstack(2, 3, 2)
    WindowManager.set_current_image(imp)
    generic_dialog.measurer = lambda: (lambda _text: 0)
    try:
        with pytest.raises(NotTranscribed, match="column-growth"):
            stack_editor.StackEditor().run(arg)
    finally:
        generic_dialog.measurer = None
    assert imp.stack_size() == 12, "it stops at showDialog, before :94's lock"


def test_delete_frame_and_delete_slice_subtract_i_from_one_index():
    """`:197-210` — `stack.deleteSlice(index-i)` for `i` in `0..channels-1`.

    Neither arm recomputes `getStackIndex` per channel, which is correct only because that
    method lays channels out **adjacent and contiguous** (`ImagePlus.java:1916-1924`). Both
    walk the outer axis backwards for the reason the add arms do.
    """
    frames = hyperstack(2, 2, 2)
    frames.set_position(1, 1, 2)
    drive(frames, "delete", "frame")
    assert frames.dimensions()[2:] == (2, 2, 1)
    assert order(frames) == [1, 2, 3, 4]

    slices = hyperstack(2, 2, 2)
    slices.set_position(1, 2, 1)
    drive(slices, "delete", "slice")
    assert slices.dimensions()[2:] == (2, 1, 2)
    assert order(slices) == [1, 2, 5, 6]


def test_delete_channel_slides_the_luts_down_and_drops_the_tail():
    """`:211-219` and `:223-228` — the flat walk, then `luts[i] = luts[i+1]` from `c1-1`.

    The tail entry is left in place and never read, which is ij1's: the write-back loop stops
    at the **new** channel count. `set_luts` is deliberately not used for that reason.
    """
    imp = hyperstack(3, 2, 1, composite=True)
    for c, colour in enumerate(((255, 0, 0), (0, 255, 0), (0, 0, 255)), start=1):
        composite_image.set_channel_lut(imp, composite_image.lut_from_color(colour), c)
    imp.set_position(2, 1, 1)
    drive(imp, "delete", "channel")
    assert imp.dimensions()[2:] == (2, 2, 1)
    assert order(imp) == [1, 3, 4, 6]
    assert imp.luts[0].palette[:, 0].any() and not imp.luts[0].palette[:, 1].any()
    assert imp.luts[1].palette[:, 2].any(), "green went; blue slid down into channel 2"


def test_the_macro_shim_rewrites_the_options_three_ways():
    """`:180-188` — the one fork site this class has, and it is a compatibility shim.

    `docs/wayfinder/macro-fork.tsv:178` files `Delete Slice` at
    `arg:get-options@StackEditor.deleteHyperstackChannelSliceOrFrame:180` and records both
    arms as `unread`, because no plain stack reaches the method. Driven here, the three
    rewrites are: a bare `delete` becomes `delete=frame`, any other option string with no
    `delete` key becomes `delete=slice`, and a **composite whose stack is all channels**
    driven with no options at all becomes `delete=channel`.

    So the row's answer to an option-less macro depends on the image, which is `:185-186`.

    Through `executer.run` and not `StackEditor().run`, because `IJ.isMacro()` reads
    `macroRunning` — a flag `IJ.run` brackets itself in (`IJ.java:324-327`) and a thread name
    does not set. All three arms of the shim are guarded by it, so a direct call reaches none
    of them; `macro_running`'s own docstring is the pair of methods this turns on.
    """
    for given, expected in (("delete", "delete=frame"), ("other=1", "delete=slice")):
        WindowManager.set_current_image(hyperstack(1, 3, 2))
        macro.set_options(given)
        executer.run(DELETE)
        assert macro.get_options().strip() == expected, given
        macro.set_options(None)

    WindowManager.set_current_image(hyperstack(3, 1, 1, composite=True))
    macro.set_options(None)
    executer.run(DELETE)
    assert macro.get_options().strip() == "delete=channel"         # :185-186


def test_an_options_string_that_already_names_the_axis_is_left_alone():
    """`:181`'s third conjunct — `!options.contains("delete=")`, so a real answer survives.

    The shim exists for macros written before the dialog had a key; one written after must
    reach the dialog with its own choice intact.
    """
    WindowManager.set_current_image(hyperstack(1, 3, 2))
    macro.set_options("delete=frame")
    executer.run(DELETE)
    assert macro.get_options().strip() == "delete=frame"


def test_the_blank_slice_is_a_duplicate_and_not_a_created_processor():
    """`:103-105` against `:43` — **two ways of making an empty slice in one class**.

    `addSlice` uses `ip.createProcessor(width, height)`, whose rules are per subclass; the
    hyperstack arms use `getProcessor(1).duplicate()` filled with 0, which carries slice 1's
    palette and display range whatever they are. The difference is observable for a 16-bit
    stack, where `createProcessor` carries `getMin()`/`getMax()` unconditionally
    (`ShortProcessor.java:185`) and a duplicate carries whatever the stack was holding.
    """
    stack = _stack_of([7, 8, 9])
    stack.dmin, stack.dmax = 3.0, 11.0
    blank = stack_editor._blank(stack)
    assert not blank.pixels.any()
    assert blank.range() == (3.0, 11.0)
    assert stack.get_pixels(1)[0, 0] == 7, "the source slice was not zeroed"


# ===========================================================================
# 5. IJ.selectWindow, and the arm `Add Slice` reaches through it
# ===========================================================================

def test_add_slice_on_a_single_image_selects_the_window_it_just_made_a_stack_of():
    """`:38-39` and `:48` — `id` is non-zero only when `getStack().size()==1`.

    ij1's own comment says what it is for: *"prevents macros from failing"*. A one-slice image
    becoming a stack has its window **replaced** by a `StackWindow` (`ImagePlus.java:867-871`)
    and the id is how the row gets back to it. PyFiji has no window replacement — the absence
    is named in `ImagePlus.set_stack` — so what is left of the call is `win.to_front()`.
    """
    calls = []

    class Win:
        bounds, mag = (0, 0, 10, 10), 1.0

        def to_front(self):
            calls.append("front")

        def set_extended_state(self, state):
            calls.append(state)

        def update_image(self, imp):
            pass

    imp = ImagePlus.from_array("one", np.zeros((3, 3), np.uint8))
    imp.win = Win()
    WindowManager.set_current_image(imp)
    stack_editor.StackEditor().run("add")
    assert imp.stack_size() == 2
    assert calls == ["front", 0], "toFront then setState(NORMAL) — IJ.java:1594-1595"


def test_select_window_returns_at_once_when_the_image_is_already_current():
    """`IJ.java:1604-1608` unrolled — the poll's first read decides.

    `WindowManager.current_image` cannot move under this thread, so the `while (true)` has a
    loop-invariant condition and exactly two outcomes, both reachable in one pass. Spelling it
    as a loop would add a second of `IJ.wait(10)` to the arm `Add Slice` takes.
    """
    imp = ImagePlus.from_array("one", np.zeros((3, 3), np.uint8))
    WindowManager.set_current_image(imp)
    IJ.select_window(imp.id)                    # no window, so :1593's guard declines
    assert WindowManager.current_image is imp
    assert IJ.logs == []


def test_select_windows_timeout_arm_makes_the_other_image_current():
    """`:1609-1611` — `WindowManager.setCurrentWindow(win)`, built by
    [#613](https://github.com/aseeber/PyFiji/issues/613).

    This is the arm `Window ▸ Put Behind [tab]` reaches: `WindowManager.putBehind` walks the
    image list backwards and calls `IJ.selectWindow` on a **different** image's id
    (`WindowManager.java:516`), so the poll never agrees and the timeout is what answers.
    ~~*"`ij1/commands.py`'s `tab` gap is that row, and it is why the refusal is here rather
    than a silent return"*~~ — the gap is gone and so is the refusal, and what stands in its
    place is the call ij1 makes.

    The window is `image_window.ImageWindow`, the `ij1/`-side implementation of #295's
    protocol, because that is the one a test can build without Qt and `setCurrentWindow`
    asks it three questions: `isClosed()`, `getImagePlus()` and — through `:41` — the
    outgoing image's again.
    """
    first = ImagePlus.from_array("first", np.zeros((3, 3), np.uint8))
    second = ImagePlus.from_array("second", np.zeros((3, 3), np.uint8))
    first.win = image_window.ImageWindow(first)
    second.win = image_window.ImageWindow(second)
    WindowManager.set_current_image(first)
    WindowManager.set_current_image(second)

    IJ.select_window(first.id)

    assert WindowManager.current_image is first, "IJ.java:1610"
    assert WindowManager.front_window is first.win, ":1596's setWindow"
    assert first.win.fronted == 1, ":1594's toFront"


def test_select_window_returns_where_ij1_spins_for_an_image_with_no_window():
    """`:1609`'s second conjunct, `win!=null` — and ij1's `while(true)` has no other exit.

    An image in the list whose window has gone reaches `:1604` with both arms false for
    ever: `:1607` wants the current image to become this one and nothing on this thread can
    make it, `:1609` wants a window and there is none. **ij1 1.54p hangs here**, and the
    unrolled transcription returns instead — which `ij.select_window`'s docstring records as
    a reading of ij1 rather than as a divergence invented for the port.

    Reachable from `putBehind` too, by the `:513` guard that is dead in ij1 and live here:
    `window_manager.put_behind` walks an image list that is the *image* half of ij1's, so a
    windowless member is a thing it can land on.
    """
    first = ImagePlus.from_array("first", np.zeros((3, 3), np.uint8))
    second = ImagePlus.from_array("second", np.zeros((3, 3), np.uint8))
    WindowManager.set_current_image(first)
    WindowManager.set_current_image(second)

    IJ.select_window(first.id)                  # no window: one pass and out

    assert WindowManager.current_image is second, "nothing moved"
    assert IJ.logs == []


def test_select_window_reports_an_id_that_names_no_image():
    """`:1578-1580` — `IJ.error("Macro Error", ...)`, and then the else-arm's `return`.

    Two statements rather than one: ij1 shows the error and **falls through** to `:1590`'s
    null test, so the message and the return are separate. A port that raised at the error
    would abort a macro ij1 lets continue past the dialog.
    """
    WindowManager.reset()
    IJ.select_window(-999)
    assert IJ.logs == ["<<error>> Macro Error: Image -999 not found or no images are open."]
