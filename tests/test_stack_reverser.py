"""Two rows, two submenus, one click — #391.

`ij.plugin.StackReverser` backs `Image ▸ Stacks ▸ Tools ▸ Reverse` and
`Image ▸ Transform ▸ Flip Z` and nothing else. Both props entries are bare class names, so
both arguments are empty and `run` never reads `arg`: the two labels are one behaviour, and
three separate instruments measured them agreeing before PyFiji held a line of the class.

Findings: `docs/wayfinder/stack-reverser-rows.md`.

FOUR CELLS, AND THE TWO ROWS' ARE THE SAME CELL TWICE
======================================================
`docs/wayfinder/command-effects.tsv:206` and `:219` recorded `OK` on both of ADR 0014's
specimens with identical `after_a`, identical `after_b` and identical preconditions.
`docs/wayfinder/macro-fork.tsv:206` and `:219` both read `no fork site`, so these cells are
a **click** rather than one arm of two — which is why the `ran` fixture below drives the row
with no options string. And `docs/wayfinder/cell-reproducibility.tsv:206`/`:219`
give the two rows one `run_one_digest`, `b78d46e7b01cb50e`, taken in a *second* JVM: the
identity is not an artefact of one run.

All four cells agreed on the first run of the port.

THE TIER IS A FACT ABOUT DIGESTS AND THE SPECIMENS STILL SEPARATE THE RIVALS
=============================================================================
Both rows are tiered `specimen-dependent`, which ADR 0014:165-169 prices at a purpose-built
reference. The class has one piece of arithmetic — `n-i+1` — and it has no specimen-dependent
branch at all; what is specimen-dependent is `img.px`, which differs between any two
specimens for any row that writes pixels. §4 and §5 are the argument that the committed pair
already separates the rivals that rule admits: 17 slices against 16 separates a fixed point
from none, 8-bit against 16-bit separates `bytes_of`' byteswap, and `img.labels` is a second
order the pixel digest cannot stand in for. `ij.plugin.Binner` is the standing precedent —
specimen-dependent, real arithmetic, no `binner_reference.js`.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (composite_image, executer, image_stack,    # noqa: E402
                        macro, stack_reverser)
from pyfiji.ij1 import calibration as calibration_module           # noqa: E402
from pyfiji.ij1.calibration import Calibration                     # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ImagePlus         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

LABELS = ("Reverse", "Flip Z")

EFFECTS = {r["label"]: r for r in cs.effects()}

#: Every `(label, specimen)` the reference measured for this class — four cells, and §2
#: asserts all four rather than one per row, because the two rows being one behaviour is a
#: claim this file is here to check and not one it may assume.
CELLS = [(label, which) for label in LABELS for which in ("a", "b")]

#: What the precondition leaves in front, per specimen: `command-effects.tsv`'s own `pre_a`
#: and `pre_b` opening term. Read here so §3's control cannot drift from the file.
BEFORE = {"a": "d3ad2131", "b": "95e1f19c"}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table and the thread name.

    The thread name goes back for `tests/test_binner.py`'s reason: `macro.get_options` gates
    on it (`Macro.java:86-95`) and a leaked `Run$_` name makes a *later* file's dialog take
    the macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name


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
    """The precondition for one `(label, specimen)`, then the row — **and no options string**.

    `tests/test_binner.py`'s and `tests/test_hyper_stack_maker.py`'s both set one, because
    `command_effects.js` suppresses a dialog by passing options nothing matches. This class
    builds no dialog and reads no preference, and `macro-fork.tsv:206`/`:219` say
    `no fork site` for both rows — so there is no arm an options string could select, and
    setting one would be apparatus claiming to reproduce a condition that has nothing to act
    on. Read off the table rather than inferred from the source, which is the difference
    between this and simply not bothering.
    """
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    threading.current_thread().name = "Run$_test_stack_reverser"
    executer.run(label)
    return label, which


def front(imp):
    """The image `IJ.getImage()` will answer with, and **no window**.

    `WindowManager.set_current_image` is the whole of what `IJ.get_image` reads, and the
    images below are built to exercise guards rather than chrome — so none of them is shown.
    The specimen fixtures above go through `cs.precondition`, which installs
    `image_plus.show_listener` and does open them.
    """
    WindowManager.set_current_image(imp)
    return imp


def one_slice(bit_depth=8):
    """A front, single-slice image — what `run:12`'s guard turns away."""
    dtype = np.uint8 if bit_depth == 8 else np.uint16
    return front(ImagePlus("one", np.arange(8 * 8, dtype=dtype).reshape(8, 8)))


def stack_of(depth, labels=True):
    """A front z-stack of `depth` slices, each filled with its own index."""
    planes = np.zeros((1, depth, 1, 4, 3), np.uint8)
    for z in range(depth):
        planes[0, z, 0] = z + 1
    imp = ImagePlus("stack", planes)
    if labels:
        imp.slice_labels = [f"S{z + 1}" for z in range(depth)]
    return front(imp)


# ===========================================================================
# 1. The two rows are one class at one argument, and both of them run
# ===========================================================================

def test_both_labels_are_registered_against_one_class_at_one_argument():
    """The registration contract, read back off the walk rather than off the module.

    `executer.COMMANDS` is filled by `_register_command_modules`, so this asserts what a
    click would find and not what the source says. The argument is `""` for both because
    both props entries are bare class names (`IJ_Props.txt:181`, `:194`), and that is the
    whole of why one transcription answers two menu paths.
    """
    entries = {label: executer.COMMANDS[label] for label in LABELS}
    assert {factory for factory, _ in entries.values()} == {stack_reverser.StackReverser}
    assert {argument for _, argument in entries.values()} == {""}


def test_both_labels_are_built_and_neither_is_an_unbuilt_arm():
    """`BUILT_LABELS` is both, which is what keeps either row out of the backlog.

    A label in `MENU_ROWS` and not in `BUILT_LABELS` classifies as `an unbuilt arm`
    (`command_survey.classify_row`), so this is the declaration `destination_check` reads
    through. Asserted through `executer.is_built`, the function the survey delegates to.
    """
    assert set(stack_reverser.MENU_ROWS) == set(LABELS)
    assert set(stack_reverser.BUILT_LABELS) == set(LABELS)
    for label in LABELS:
        assert executer.is_built(stack_reverser.StackReverser, label)


def test_the_two_rows_cells_are_identical_and_three_instruments_say_so():
    """**Fiji's property, not PyFiji's**, and it is established here and never re-derived.

    ADR 0014:149-151 is explicit that cross-specimen identity is measured on Fiji's side; the
    same argument applies to cross-*row* identity, which is what makes one module with one
    `run` the right shape. Three committed tables agree, and the third was taken in a second
    JVM — `cell-reproducibility.tsv`'s `run_one_digest` is `sha256(outcome + NUL + obs)`
    truncated, so two rows sharing one is the whole observable agreeing, not just the keys
    this file asserts.
    """
    reverse, flip_z = (EFFECTS[label] for label in LABELS)
    for column in ("klass", "arg", "outcome", "tier", "pre_a", "pre_b",
                   "outcome_a", "outcome_b", "after_a", "after_b", "obs_a", "obs_b"):
        assert reverse[column] == flip_z[column], column
    forks = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
    assert [forks[label]["verdict"] for label in LABELS] == ["no fork site"] * 2
    again = {r["label"]: r for r in cs.read_tsv("cell-reproducibility.tsv")}
    assert [again[label]["reproduces"] for label in LABELS] == ["yes"] * 2
    assert len({again[label]["run_one_digest"] for label in LABELS}) == 1


# ===========================================================================
# 2. The whole cell, byte for byte, on both specimens and for both rows
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_specimen_is_fijis_own_before_the_row_runs(staged, request):
    """The control, so a matching `after` digest cannot be two errors cancelling.

    A stack built wrong could still reverse to something that happened to agree — and for a
    permutation that is not a remote hazard, because reversing an array PyFiji filled itself
    would agree with reversing an array Fiji filled for exactly the wrong reason.
    """
    which = request.node.callspec.params["staged"]
    assert cs.stack_digest(staged) == BEFORE[which]
    assert (staged.width, staged.height, staged.stack_size()) == (
        (64, 64, 17) if which == "a" else (96, 64, 16))


@pytest.mark.parametrize("ran", CELLS, indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Three keys, byte for byte, in the reference's own order, per cell.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff and
    a before-value belongs to the precondition, which differs by construction — ADR 0014's
    *What running it moved* is the after-side for that reason.
    """
    label, which = ran
    recorded = EFFECTS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert len(keys) == 3
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("ran", CELLS, indirect=True)
def test_nothing_the_reference_can_see_moved_but_those_three_keys(ran):
    """The other half of the cell, and the reference states it by **omission**.

    A three-key `after` is also a claim about the twenty-six produced keys it does not name:
    the ROI stayed, the overlay stayed, the slice stayed, the dimensions stayed, the display
    range stayed, the window stayed the size it was. `test_the_whole_cell_matches_fijis_own`
    above cannot see any of that, because it only ever asks for the keys the cell lists.

    The display range is the one worth naming: `setStack` swaps in a processor carrying the
    new stack's own `min`/`max`, and `:29-30` and `:42` exist to put the old pair back. Both
    specimens are uncalibrated, so this test cannot tell the restore from the identity — §6
    is where that is separated.
    """
    label, which = ran
    recorded = EFFECTS[label]["after_a" if which == "a" else "after_b"]
    moved = {key for key, _ in cs.cell_keys(recorded)}
    after = cs.snapshot()
    before = _precondition_snapshot(which)
    assert {key for key in cs.PRODUCED if before[key] != after[key]} == moved


def _precondition_snapshot(which, _cache={}):
    """Every produced key of a fresh precondition, built once per specimen.

    Not a fixture: the comparison above wants the state *before* its own `ran` fixture ran,
    and rebuilding it afterwards in the same process would overwrite the state being read.
    """
    if which not in _cache:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp) / which
            directory.mkdir(parents=True, exist_ok=True)
            cs.precondition(which, directory)
            _cache[which] = cs.snapshot()
    return _cache[which]


# ===========================================================================
# 3. The permutation itself, where a digest cannot say which rule produced it
# ===========================================================================

def test_the_slices_come_back_in_the_opposite_order():
    """`n-i+1` at `:33`, on a stack whose every slice is its own index.

    The digests above already discriminate this, and they say *wrong* without saying *how* —
    which is the difference between a ratchet and a diagnosis. Nine slices, so the middle one
    is its own image and an implementation that rotated rather than reversed would still move
    every other slice.
    """
    imp = stack_of(9)
    stack_reverser.StackReverser().run("")
    got = [int(imp.plane(1, z + 1, 1)[0, 0]) for z in range(9)]
    assert got == [9, 8, 7, 6, 5, 4, 3, 2, 1]


def test_the_labels_are_reversed_by_their_own_statement():
    """`:34`, which ij1 writes as a separate statement from `:33` — and it has to be.

    `img.labels` is a digest of the labels alone, so a transcription that reversed the pixels
    and left the labels passes nothing; one that reversed the labels and left the pixels
    passes nothing either. Two statements, two orders, and the reference grades them apart.
    """
    imp = stack_of(4)
    stack = image_stack.stack_of(imp)
    assert [stack.get_slice_label(n) for n in range(1, 5)] == ["S1", "S2", "S3", "S4"]
    stack_reverser.StackReverser().run("")
    stack = image_stack.stack_of(imp)
    assert [stack.get_slice_label(n) for n in range(1, 5)] == ["S4", "S3", "S2", "S1"]


@pytest.mark.parametrize("depth,fixed", [(17, [9]), (16, [])])
def test_an_odd_stack_has_one_fixed_point_and_an_even_stack_has_none(depth, fixed):
    """Why ADR 0014's two specimens already separate this class's rivals.

    17 and 16 are the specimens' own slice counts, and the pair is the discriminator a
    purpose-built reference would have been built to provide: a reversal spelled as a
    pairwise swap with the loop bound off by one agrees with the correct rule on the odd
    stack's midpoint and disagrees with it everywhere on the even one. Asserted as a property
    of the transcribed rule, over the counts the committed cells were measured at.
    """
    imp = stack_of(depth)
    stack_reverser.StackReverser().run("")
    same = [z + 1 for z in range(depth) if int(imp.plane(1, z + 1, 1)[0, 0]) == z + 1]
    assert same == fixed


# ===========================================================================
# 4. The three arms no committed cell reaches
# ===========================================================================

def test_a_single_image_is_turned_away_under_the_other_rows_name():
    """`run:12-14`, and the title is a literal.

    A click on `Reverse` over a single image reports *Flip Z: …*, because `IJ.error`'s first
    argument is the string `"Flip Z"` at `:13` whichever label was clicked. Transcribed as
    written; a reader who assumed the command name would be looking for a log line ij1 does
    not produce.
    """
    imp = one_slice()
    before = cs.stack_digest(imp)
    stack_reverser.StackReverser().run("")
    assert IJ.logs == ["<<error>> Flip Z: This command requires a stack"]
    assert cs.stack_digest(imp) == before


def test_a_hyperstack_is_turned_away_and_nothing_is_reversed():
    """`run:16-18`. Three channels over two slices is four dimensions, so the guard fires.

    This is also what makes `flipStack`'s composite arm unreachable from either row —
    `isHyperStack()` is `getNDimensions()>3` (`ImagePlus.java:1296-1308`) and `isComposite()`
    asks `nChannels>=1` (`:3107-3109`), so the only composite that could get past here is a
    one-channel one. See `stack_reverser.COMPOSITE_SETUP_ABSENT`.
    """
    imp = front(ImagePlus("hyper", np.arange(3 * 2 * 4 * 3, dtype=np.uint8)
                          .reshape(1, 2, 3, 4, 3)))
    assert imp.is_hyperstack()
    before = cs.stack_digest(imp)
    stack_reverser.StackReverser().run("")
    assert IJ.logs == [
        "<<error>> Flip Z: This command does not currently work with hyperstacks."]
    assert cs.stack_digest(imp) == before


def test_neither_guard_unwinds_so_the_row_returns_normally():
    """`IJ.error`'s abort is a **flag** on every thread PyFiji can name.

    `Macro.abort` throws only on a thread whose name ends `Macro$` (`Macro.java:71-78`), and
    `executer.start` names a command thread after its command — so the two guards above log
    and set `macro.aborted()` and do not raise. The reference's own cells for this class are
    `OK` with no `threw`, and they never reach either guard, so this claim rests on the source
    and says so.
    """
    one_slice()
    assert not macro.aborted()
    stack_reverser.StackReverser().run("")
    assert macro.aborted()


def test_flip_stacks_own_one_slice_return_is_unreachable_from_the_row():
    """`:26-27`, which `run:12-14` has already made impossible — for a *row*.

    `flipStack` is public and ij1 gave it its own guard because a plugin holding an
    `ImagePlus` can call it directly. Kept, and exercised through the only door that reaches
    it, so that the statement is not dead code wearing a comment claiming otherwise.
    """
    imp = one_slice()
    before = cs.stack_digest(imp)
    assert stack_reverser.StackReverser().flip_stack(imp) is None
    assert cs.stack_digest(imp) == before
    assert IJ.logs == []


def test_the_composite_arm_refuses_by_naming_what_it_wants():
    """`:38-41`, reached with an image nothing in PyFiji can build by itself.

    Constructed here through `composite_image.wrap` directly — the one door that makes a
    one-channel composite, and every one of its eight call sites in the tree refuses to take
    it (see `stack_reverser.COMPOSITE_SETUP_ABSENT`). So this test is the branch's only
    reader, which is the point: the refusal is what a caller meets the day that changes.

    **The reversal has already happened when the raise lands**, because `:37` is above `:38`.
    That is ij1's order and it is left alone: the raise costs the image its `setMinAndMax`
    restore, which is a smaller divergence than reordering statements to make a refusal tidy.

    **The `set_dimensions` call before the wrap is load-bearing as of
    [#357](https://github.com/aseeber/PyFiji/issues/357)**, and without it this specimen was
    one ij1 cannot build. `CompositeImage.java:62-63` turns a single-channel stack of eight
    slices or fewer into `channels = stackSize` unless somebody has *declared* the axes, and
    PyFiji had no `dimensionsSet` to check until that ticket — so a bare four-slice image
    came back a one-channel composite here and a **four-channel** one in ij1. Declaring the
    axes is how ij1 makes a one-channel composite too, so the specimen is now the same image
    on both sides rather than the same code with a missing branch.
    """
    planes = np.zeros((1, 4, 1, 3, 2), np.uint8)
    for z in range(4):
        planes[0, z, 0] = z + 1
    imp = ImagePlus("one-channel composite", planes)
    imp.set_dimensions(1, 4, 1)               # ImagePlus.java:1290, `dimensionsSet = true`
    composite_image.wrap(imp, composite_image.COLOR)
    assert imp.composite and not imp.is_hyperstack()
    with pytest.raises(NotTranscribed) as raised:
        stack_reverser.StackReverser().flip_stack(imp)
    assert "CompositeImage.setup" in str(raised.value)
    assert [int(imp.plane(1, z + 1, 1)[0, 0]) for z in range(4)] == [4, 3, 2, 1]


# ===========================================================================
# 5. The display range, which both specimens leave as the identity
# ===========================================================================

def test_the_display_range_survives_the_stack_swap():
    """`:29-30` and `:42`, on a 16-bit stack whose range is nothing like its extremes.

    `set_stack` replaces the processor, and a fresh one carries the incoming stack's `min`
    and `max` rather than the ones the user was looking at. Without the read-and-restore pair
    this image would come back showing 0–65535 or the scan, and the committed cells could not
    have said so: neither carries an `img.dmin`/`img.dmax` term, because on both specimens the
    range that goes out is the range that comes back.
    """
    planes = np.full((1, 4, 1, 3, 2), 1000, np.uint16)
    imp = front(ImagePlus("ranged", planes, GRAY16))
    imp.set_display_range(200.0, 900.0)
    stack_reverser.StackReverser().run("")
    assert imp.display_range() == (200.0, 900.0)


def test_a_calibrated_image_keeps_its_range_in_calibrated_units():
    """The round trip `:29-30` opens and `IJ.setMinAndMax` closes, separated.

    `getCValue` maps raw to calibrated and `IJ.setMinAndMax` maps back with `getRawValue`
    (`IJ.java:1404-1412`), so a calibrated image's range survives in the units the user reads.
    Both specimens are uncalibrated, so every cell this class has grades the pair as the
    identity — and a transcription that dropped both conversions would pass all four. This is
    the test that does not.
    """
    planes = np.full((1, 4, 1, 3, 2), 100, np.uint8)
    imp = front(ImagePlus("calibrated", planes, GRAY8))
    calibration = Calibration()
    calibration.set_function(calibration_module.STRAIGHT_LINE, [10.0, 2.0], "units")
    imp.set_calibration(calibration)
    imp.set_display_range(20.0, 60.0)
    assert imp.calibration.get_c_value(20.0) == 50.0
    stack_reverser.StackReverser().run("")
    assert imp.display_range() == (20.0, 60.0)


# ===========================================================================
# 6. `ImageStack.setPixels`, the one member this row needed and PyFiji lacked
# ===========================================================================

def test_set_pixels_names_the_type_of_an_untyped_stack():
    """`ImageStack.java:225-226`, the one-shot — `if (this.bitDepth==0) setBitDepth(pixels)`.

    `image_type is None` is ij1's `bitDepth == 0`, which is what the three-argument
    `new ImageStack(w, h, n)` leaves behind (`:36-42`). `flipStack:31` is the one caller in
    this tree that constructs one, so this is the arm that makes its stack usable.
    """
    stack = image_stack.Stack(3, 2, None, [None, None])
    assert stack.image_type is None and stack.size() == 2
    stack.set_pixels(np.zeros((2, 3), np.uint16), 1)
    assert stack.image_type == GRAY16


def test_set_pixels_leaves_a_stack_that_already_has_a_type_alone():
    """The other half of the one-shot: `bitDepth` is written only from 0.

    A caller handing an 8-bit array to a 16-bit stack is left with the contradiction rather
    than silently re-typed, which is ij1's behaviour and not a convenience. Without this the
    guard at `:225` would be decoration.
    """
    stack = image_stack.Stack(3, 2, GRAY16, [np.zeros((2, 3), np.uint16)])
    stack.set_pixels(np.zeros((2, 3), np.uint8), 1)
    assert stack.image_type == GRAY16


@pytest.mark.parametrize("n", [0, 3])
def test_set_pixels_raises_out_of_range(n):
    """`:222-223`, which really is a throw here — unlike `setSliceLabel`'s, which PyFiji
    answers silently and `image_stack.Stack.set_slice_label` records as a divergence."""
    stack = image_stack.Stack(3, 2, GRAY8, [np.zeros((2, 3), np.uint8)] * 2)
    with pytest.raises(IndexError):
        stack.set_pixels(np.zeros((2, 3), np.uint8), n)


def test_set_pixels_stores_the_array_it_was_given_and_does_not_copy():
    """`stack[n-1] = pixels` at `:224`, and `flipStack` depends on it being a reference.

    ij1 moves the planes between the two stacks rather than copying them, which is why a
    17-slice reversal allocates one `Object[17]` and no pixels at all. A transcription that
    copied would agree with every digest and cost the row its whole memory profile.
    """
    pixels = np.zeros((2, 3), np.uint8)
    stack = image_stack.Stack(3, 2, GRAY8, [None])
    stack.set_pixels(pixels, 1)
    assert stack.get_pixels(1) is pixels
