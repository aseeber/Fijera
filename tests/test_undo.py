"""`Edit ▸ Undo`: one level, one slot, typed (#33, ADR 0010).

Three tiers, which fail differently on purpose:

  1. **Against Fiji's own numbers.** `docs/wayfinder/convert-reference.tsv`'s
     `plane1_open` row is what the team's Fiji had *before* it converted a
     single-plane 16-bit image, so an undo that restores those exact bytes is
     asserted against the target rather than against PyFiji's previous output. Needs
     the fixture folder, so it skips loudly off this machine.
  2. **Against `tools/undo_reference.js`'s measured contract**, committed as
     `docs/wayfinder/undo-reference.txt` and **parsed** rather than quoted — the run
     drove the real menu path in Fiji and recorded thirteen properties before, after
     and undone. Twelve come back and one does not — `changes` — and the tests below
     name each side, because the one that does not is the one a reasonable
     implementation would get wrong.
  3. **Against ij1's source**, for the rules a measurement cannot reach: the two
     types whose `reset` returns early, the compound-filter guards, and what
     happens to a type with no restore rule. None of those is reachable from a
     built command, and every one is transcribed, so these tests are what stop the
     unreachable half rotting.

The stack case is the one worth reading first. Milestone 1's fixture is a two-slice
stack and `Undo.setup` is only on `Converter`'s single-image branch, so **the
conversion PyFiji was built for is one Fiji cannot undo either** — asserted here so
that a later session adding a poll or a buffer there has to argue with a test.
"""
from __future__ import annotations

import csv
import hashlib
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import fixture

from pyfiji.ij1 import commands, executer, image_plus, menus, prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.commands import Commands
from pyfiji.ij1.converter import Converter
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import UnsupportedConversion
from pyfiji.ij1.image_plus import COLOR_256, GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import (
    COMPOUND_FILTER,
    COMPOUND_FILTER_DONE,
    FILTER,
    NOTHING,
    OVERLAY_ADDITION,
    TRANSFORM,
    TYPE_CONVERSION,
    Undo,
)
from pyfiji.ij1.window_manager import WindowManager

#: The private specimen folder no checkout carries; `None` when this machine has not
#: been told where it is, which is a skip and not a failure. See `tools/fixture.py`.
FIXTURE = fixture.file(fixture.STACK_TIF)
DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
REFERENCE = DOCS / "convert-reference.tsv"
UNDO_REFERENCE = DOCS / "undo-reference.txt"


@pytest.fixture(autouse=True)
def _clean():
    """`Undo` is a module-level singleton, so its slot leaks between tests.

    Emptied with `setup(NOTHING, None)` rather than `reset()`, because `reset()` is
    exactly the thing that does not always work — it returns early for two types
    (`Undo.java:109-110`), and several tests below deliberately leave one of them in
    the slot.
    """
    prefs.reset()
    WindowManager.reset()
    Undo.setup(NOTHING, None)
    saved = IJ.status_listener, IJ.log_listener, menus.update_menus_listener
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.progress.clear()
    yield
    Undo.setup(NOTHING, None)
    (IJ.status_listener, IJ.log_listener, menus.update_menus_listener) = saved


def md5(a):
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def plane1_row():
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["case"] == "plane1_open":
                return r
    raise AssertionError("plane1_open missing from the reference")


def fixture_plane1():
    why = fixture.absent(FIXTURE)
    if why:
        pytest.skip(why)
    tifffile = pytest.importorskip("tifffile")
    with tifffile.TiffFile(str(FIXTURE)) as tf:
        return tf.pages[0].asarray()


def gray16(arr, title="p"):
    """A single-plane 16-bit image, current, with the range Fiji had."""
    imp = ImagePlus(title, np.asarray(arr)[None, None, None], GRAY16)
    WindowManager.set_current_image(imp)
    return imp


# =================================== 0. what Fiji itself did, diffed not quoted

def measured():
    """`docs/wayfinder/undo-reference.txt`, parsed into `{row: {field: value}}`.

    The asset exists so the claims in this file's docstrings can be *checked* rather
    than repeated — `docs/agents/measuring.md`'s rule is that a reference nobody diffs
    against is not evidence, and this whole ticket turns on one row of it."""
    out = {}
    for line in UNDO_REFERENCE.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or ": " not in line:
            continue
        name, rest = line.split(": ", 1)
        fields = {}
        for token in rest.split():
            if "=" in token:
                k, v = token.split("=", 1)
                fields[k] = v
        out[name] = fields or {"_verdict": rest}
    return out


def test_the_measured_reference_says_a_stack_conversion_is_not_undoable():
    """**The finding, read off Fiji's own run.** Every field of `stack_converted` and
    `stack_undone` is identical, so `Edit ▸ Undo` did nothing at all — which is what
    `Converter.java:96` sitting inside the single-image branch predicts."""
    m = measured()
    assert m["stack_converted"] == m["stack_undone"]
    assert m["stack_converted"]["bits"] == "8"
    assert "UNDO DID NOTHING" in m["stack_VERDICT"]["_verdict"]


def test_the_measured_reference_says_twelve_properties_come_back_and_changes_does_not():
    """The contract PyFiji reproduces, stated as a difference rather than a list: the
    undone image matches the pre-conversion one in every field but `changes`."""
    m = measured()
    before, undone = m["plane_before"], m["plane_undone"]
    differ = {k for k in before if before[k] != undone.get(k)}
    assert differ == {"changes"}, differ
    assert (before["changes"], undone["changes"]) == ("false", "true")
    assert before["bits"] == undone["bits"] == "16"
    assert before["range"] == undone["range"] == "[245.0000,2965.0000]"
    assert m["plane_converted"]["bits"] == "8"


def test_the_measured_reference_says_there_is_no_redo_and_no_foreign_damage():
    m = measured()
    assert m["twice_after_1"] == m["twice_after_2"]
    assert m["foreign_other_before"] == m["foreign_other_after"]
    assert m["foreign_c_after"]["bits"] == "8", "the owner was undone by mistake"


# ============================================================ 1. the slot

def test_setup_saves_the_outgoing_planes_by_reference_and_copies_nothing():
    """`Undo.java:58` is `ipCopy = imp.getProcessor()` — no `duplicate()`, unlike
    `MACRO` at `:66` and `COMPOUND_FILTER` at `:72`. So one level of type-conversion
    undo costs zero extra bytes, and the whole memory question #33 raised belongs to
    `TRANSFORM` instead.

    Asserted by identity, which is the only thing that can tell a reference from a
    copy: a copy would compare equal and weigh 16 MB more."""
    imp = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4))
    live = imp.planes
    Undo.setup(TYPE_CONVERSION, imp)
    assert Undo.planes is live
    assert Undo.planes.plane(0, 0, 0) is not None


def test_the_display_range_and_calibration_are_copied_and_not_shared():
    """The other half of the same rule. ij1 clones the `Calibration` (`:59`) while
    holding the processor by reference, and PyFiji has to copy the LUTs too because
    ADR 0007 moved the display range out of the pixels — so a later
    `set_display_range` must not reach into the slot."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    imp.set_display_range(10, 20)
    imp.calibration = Calibration(pixel_width=2.5, unit="um", bit_depth=16)
    Undo.setup(TYPE_CONVERSION, imp)

    imp.set_display_range(100, 200)
    imp.calibration.pixel_width = 9.0
    assert (Undo.luts[0].min, Undo.luts[0].max) == (10.0, 20.0)
    assert Undo.calibration.pixel_width == 2.5
    assert Undo.calibration is not imp.calibration


def test_setup_with_no_image_empties_a_slot_reset_alone_could_not():
    """`:42-46` sets `NOTHING` **before** calling `reset()`, and that order is the
    whole point: `reset()` returns early for `COMPOUND_FILTER` (`:109-110`), so
    reversing the two lines would leave a compound-filter slot in place forever.
    This is `SimpleCommands.java:102`'s idiom and the only reliable empty."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(COMPOUND_FILTER, imp)
    assert Undo.what == COMPOUND_FILTER

    Undo.reset()                                  # refuses
    assert Undo.what == COMPOUND_FILTER

    Undo.setup(NOTHING, None)                     # does not
    assert Undo.what == NOTHING
    assert Undo.image_id == 0


@pytest.mark.parametrize("what", [COMPOUND_FILTER, OVERLAY_ADDITION])
def test_reset_is_a_no_op_for_the_two_types_that_refuse_it(what):
    """`Undo.java:109-110`. Unreachable from any built command and transcribed
    anyway, because it is the rule that makes `Undo.reset()` an unreliable name."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(what, imp)
    Undo.reset()
    assert Undo.what == what
    assert Undo.image_id == imp.id


def test_a_filter_setup_during_a_compound_filter_is_ignored():
    """`:48-49`. A compound filter is several filters that must undo as one step, so
    a member's own `setup` has to not overwrite the compound's buffer."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(COMPOUND_FILTER, imp)
    Undo.setup(FILTER, imp)
    assert Undo.what == COMPOUND_FILTER


def test_compound_filter_done_promotes_only_an_open_compound_filter():
    """`:50-54`, both branches. `DONE` arriving with no compound open must not
    invent one — it returns, leaving whatever was there."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(COMPOUND_FILTER, imp)
    Undo.setup(COMPOUND_FILTER_DONE, imp)
    assert Undo.what == COMPOUND_FILTER_DONE

    Undo.setup(NOTHING, None)
    Undo.setup(TYPE_CONVERSION, imp)
    Undo.setup(COMPOUND_FILTER_DONE, imp)
    assert Undo.what == TYPE_CONVERSION


def test_an_unbuilt_type_records_the_tag_but_saves_nothing():
    """ij1's `setup` else-branch (`:89-93`) nulls `ipCopy` and still records the
    tag. Every one of the eight types PyFiji does not build lands here.

    Starts from a **full** slot rather than an empty one, which is the case that
    distinguishes nulling from doing nothing: a `TRANSFORM` setup arriving after a
    conversion must not leave the conversion's plane array reachable, or the slot
    holds 16 MB nothing can ever restore."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(TYPE_CONVERSION, imp)
    assert Undo.planes is not None

    Undo.setup(TRANSFORM, imp)
    assert Undo.what == TRANSFORM
    assert Undo.image_id == imp.id
    assert Undo.planes is None
    assert Undo.luts is None
    assert Undo.calibration is None
    assert Undo.image_type is None


def test_setup_saves_the_image_type_because_uint8_is_ambiguous():
    """`uint8` backs both `GRAY8` and `COLOR_256`, so the dtype cannot say which one
    to restore — which is why the slot carries the type where ij1 reads it off the
    `ImageProcessor`'s Java class.

    Driven directly rather than through a command, because the conversion that needs
    it is `8-bit Color` (`Converter.java:118-122`) and that raises `NotTranscribed`.
    A `GRAY16` round trip cannot tell: `type_for_dtype(uint16)` guesses right."""
    arr = np.arange(16, dtype=np.uint8).reshape(4, 4)
    imp = ImagePlus("indexed", arr[None, None, None], COLOR_256)
    WindowManager.set_current_image(imp)
    Undo.setup(TYPE_CONVERSION, imp)
    assert Undo.image_type == COLOR_256

    imp.set_processor(None, np.zeros((4, 4), np.uint8), GRAY8)   # as a conversion would
    assert imp.image_type == GRAY8
    Undo.undo()
    assert imp.image_type == COLOR_256, "the type was guessed from the dtype"


def test_the_dispatch_is_on_the_type_and_not_on_whether_a_buffer_exists():
    """Both of ij1's guards, asserted apart. The `switch` on `what` (`:148`) and the
    `if (ipCopy!=null)` (`:151`) are redundant today because only `TYPE_CONVERSION`
    stores planes — so a mutation that swaps the type check for a null check passes
    every other test. Forcing the tag is white-box on purpose: it pins that the
    dispatch is the type, which is what will make a ninth type safe to add."""
    imp = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4))
    original = md5(imp.plane())
    Undo.setup(TYPE_CONVERSION, imp)
    imp.set_processor(None, np.zeros((4, 4), np.uint8), GRAY8)

    Undo.what = TRANSFORM                        # a buffer, but not this type's
    Undo.undo()
    assert imp.image_type == GRAY8, "a TRANSFORM undo restored a conversion"

    Undo.setup(NOTHING, None)
    Undo.setup(TYPE_CONVERSION, imp)
    imp2 = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4), "again")
    Undo.setup(TYPE_CONVERSION, imp2)
    imp2.set_processor(None, np.zeros((4, 4), np.uint8), GRAY8)
    Undo.undo()
    assert md5(imp2.plane()) == original


def test_undo_of_an_unbuilt_type_does_nothing_and_then_empties_the_slot():
    """ij1's `switch` (`:133-200`) has no case for a type it cannot restore, so
    control falls out to `reset()` at `:201`. That is why `setup` does not raise for
    an unbuilt type: the degradation is ij1's own, and it is safe."""
    imp = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4))
    before = md5(imp.plane())
    Undo.setup(TRANSFORM, imp)
    Undo.undo()
    assert md5(imp.plane()) == before
    assert imp.image_type == GRAY16
    assert Undo.what == NOTHING


# ================================================ 2. the round trip, vs Fiji

def test_undo_restores_fijis_own_pre_conversion_bytes():
    """Tier 1. `plane1_open`'s `in_md5` is what Fiji held before converting, so this
    asserts the restore against the target and not against PyFiji's own input."""
    row = plane1_row()
    imp = gray16(fixture_plane1())
    imp.set_display_range(float(row["scale_min"]), float(row["scale_max"]))
    assert md5(imp.plane()) == row["in_md5"], "the fixture itself has changed"

    executer.run("8-bit")
    assert imp.image_type == GRAY8
    assert md5(imp.plane()) != row["in_md5"]

    executer.run("Undo")
    assert md5(imp.plane()) == row["in_md5"]
    assert imp.image_type == GRAY16


def test_undo_restores_the_display_range_which_ij1_gets_for_free():
    """Measured: `undo-reference.txt` shows `[245,2965]` -> `[0,255]` -> `[245,2965]`.

    ij1 never mentions the range in `Undo` — it rides inside the `ImageProcessor`
    that `setProcessor(null, ipCopy)` puts back. ADR 0007 moved it into
    `ImagePlus.luts`, so here it is an explicit save, and this test is the reason
    that is not an optional extra."""
    imp = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4) * 100)
    imp.set_display_range(245, 2965)
    executer.run("8-bit")
    assert imp.display_range() == (0.0, 255.0)
    executer.run("Undo")
    assert imp.display_range() == (245.0, 2965.0)


def test_undo_restores_the_calibration_a_conversion_replaced():
    """`Undo.java:152-153`.

    **Driven directly, because PyFiji's 8-bit conversion does not replace a
    calibration** — only `set_processor` touches it, and only `bit_depth`, which
    comes back with the type anyway. A mutation that deletes the whole restore
    therefore passes an end-to-end round trip; the line exists for ij1's *calibrated*
    conversions (`ImageConverter.convertAndCalibrate`, reached through
    `Prefs.calibrateConversions`). **Those ARE built as of
    [#224](https://github.com/aseeber/PyFiji/issues/224)**, and this test stays driven
    directly all the same: `convert_and_calibrate` installs a calibration on an image that
    had none as often as it replaces one, and the arm it can reach is uncalibrated 16-bit
    by construction. Driving it end to end would exercise the restore only incidentally,
    where this replaces the calibration the way such a conversion does and asserts the slot
    puts it back. The sentence is corrected rather than deleted because "which are not
    built" was the whole justification and is now false.
    """
    imp = gray16(np.zeros((4, 4), np.uint16))
    imp.calibration = Calibration(pixel_width=0.325, unit="um", bit_depth=16)
    Undo.setup(TYPE_CONVERSION, imp)

    imp.calibration = Calibration(pixel_width=1.0, unit="pixel", bit_depth=8)
    imp.set_processor(None, np.zeros((4, 4), np.uint8), GRAY8)
    Undo.undo()

    assert imp.calibration.pixel_width == 0.325
    assert imp.calibration.unit == "um"
    assert imp.calibration.bit_depth == 16


def test_undo_installs_a_copy_of_the_calibration_rather_than_the_slots_own():
    """The slot is emptied at `:201`, so sharing the object would be invisible until
    something mutated it. Asserted by identity while the slot is still readable."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    imp.calibration = Calibration(pixel_width=0.5, bit_depth=16)
    Undo.setup(TYPE_CONVERSION, imp)
    saved = Undo.calibration
    imp.set_processor(None, np.zeros((4, 4), np.uint8), GRAY8)
    Undo.undo()
    assert imp.calibration is not saved
    assert imp.calibration.pixel_width == 0.5


def test_a_round_trip_through_the_command_keeps_the_calibration_too():
    """The end-to-end half of the pair above: nothing the built conversion does to
    the calibration survives the undo."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    imp.calibration = Calibration(pixel_width=0.325, unit="um", bit_depth=16)
    executer.run("8-bit")
    assert imp.calibration.bit_depth == 8
    executer.run("Undo")
    assert imp.calibration.pixel_width == 0.325
    assert imp.calibration.unit == "um"
    assert imp.calibration.bit_depth == 16


def test_undo_does_not_restore_the_changes_flag():
    """**The one property of thirteen that does not come back**, and it is measured
    rather than reasoned about: `undo-reference.txt` case `plane_undo` reads
    `changes=false` before and `changes=true` after the undo. `Undo.undo()` never
    touches the flag, so an undone image still prompts to save on close.

    Asserted because restoring it is the obvious, wrong, tidier thing to do."""
    imp = gray16(np.zeros((4, 4), np.uint16))
    assert imp.changes is False
    executer.run("8-bit")
    assert imp.changes is True
    executer.run("Undo")
    assert imp.changes is True


def test_there_is_no_redo_because_swap_images_cannot_succeed_here():
    """`swapImages` (`:214-231`) returns false whenever the bit depth or the size
    differs (`:215-217`) — true at all three of `TYPE_CONVERSION`'s call sites — so
    the restore is always `:158`'s `setProcessor` and control reaches `reset()` at
    `:201`. Measured: `undo-reference.txt` case `plane_twice`.

    `FILTER` is the type that *does* toggle, returning at `:141` without resetting.
    Nothing here builds it; this test is what records that the difference is real."""
    imp = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4))
    original = md5(imp.plane())
    executer.run("8-bit")
    executer.run("Undo")
    assert md5(imp.plane()) == original
    executer.run("Undo")
    assert md5(imp.plane()) == original, "the second undo redid the conversion"
    assert imp.image_type == GRAY16


# ================================================== 3. the stack, which cannot

def test_converting_a_stack_leaves_nothing_to_undo():
    """The finding. `Undo.setup` is inside `Converter`'s single-image `else`
    (`Converter.java:96`); the stack branch (`:59-93`) has neither a `setup` nor a
    `reset`. Measured in Fiji too — `undo-reference.txt` case `stack_undo`."""
    planes = np.stack([np.arange(16, dtype=np.uint16).reshape(4, 4),
                       np.full((4, 4), 7, np.uint16)])
    imp = ImagePlus("s", planes[None, :, None], GRAY16)
    WindowManager.set_current_image(imp)
    executer.run("8-bit")
    assert imp.image_type == GRAY8
    assert Undo.what == NOTHING
    assert Undo.planes is None


def test_undo_after_a_stack_conversion_does_nothing_at_all():
    planes = np.stack([np.arange(16, dtype=np.uint16).reshape(4, 4),
                       np.full((4, 4), 7, np.uint16)])
    imp = ImagePlus("s", planes[None, :, None], GRAY16)
    WindowManager.set_current_image(imp)
    executer.run("8-bit")
    after = [md5(imp.plane(z=z)) for z in (1, 2)]
    executer.run("Undo")
    assert [md5(imp.plane(z=z)) for z in (1, 2)] == after
    assert imp.image_type == GRAY8


def test_a_stack_conversion_does_not_discard_a_previous_images_buffer():
    """The other half of the same absence: the stack branch has no `Undo.reset()`
    either, so a buffer belonging to another image survives it. Reproduced rather
    than tidied — adding a reset there would be an improvement on ij1, not a
    transcription of it."""
    single = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4), "single")
    executer.run("8-bit")
    assert Undo.what == TYPE_CONVERSION
    kept = Undo.image_id

    planes = np.zeros((1, 2, 1, 4, 4), np.uint16)
    stack = ImagePlus("s", planes, GRAY16)
    WindowManager.set_temp_current_image(stack)      # does NOT reset, as ij1's
    try:
        executer.run("8-bit")
    finally:
        WindowManager.set_temp_current_image(None)
    assert Undo.what == TYPE_CONVERSION
    assert Undo.image_id == kept == single.id


# ========================================== 4. the wrong image, and no image

def test_undo_with_a_foreign_image_in_front_touches_nothing_and_keeps_the_slot():
    """`Undo.java:124-132`. ij1 does not refuse — it calls `swapPixelArrays()` on
    whatever *is* in front, which is a named absence here because PyFiji has no
    snapshot arrays for it to swap. The structural half is the early return, and it
    returns **without** resetting: only the `imp==null` path reaches `:130`.

    Measured in Fiji as a no-op too (`undo-reference.txt`, case `foreign`)."""
    victim = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4), "victim")
    executer.run("8-bit")
    owner_id = Undo.image_id

    other = ImagePlus("other", np.full((1, 1, 1, 4, 4), 5, np.uint16), GRAY16)
    before = md5(other.plane())
    WindowManager.set_temp_current_image(other)
    try:
        executer.run("Undo")
    finally:
        WindowManager.set_temp_current_image(None)

    assert md5(other.plane()) == before
    assert other.image_type == GRAY16
    assert Undo.what == TYPE_CONVERSION, "the slot was discarded"
    assert Undo.image_id == owner_id
    assert victim.image_type == GRAY8, "the owner was undone behind its back"


def test_undo_with_no_image_open_says_so_and_empties_the_slot():
    """Two rules at once. `Commands.undo` (`Commands.java:74-77`) is what produces
    the *"no images open"* message — `Undo.undo()` alone is silent — and
    `Undo.java:125-130`'s null path is the one branch of the mismatch that resets."""
    _imp = gray16(np.zeros((4, 4), np.uint16))
    executer.run("8-bit")
    assert Undo.what == TYPE_CONVERSION

    WindowManager.reset()                            # no current image
    executer.run("Undo")
    assert any("no images open" in m for m in IJ.logs)
    Undo.undo()                                      # the transcription, unwrapped
    assert Undo.what == NOTHING


def test_an_image_id_is_negative_so_the_empty_slot_can_never_match_one():
    """`ImagePlus.java:77, 166-168` — `ID = --currentID` from -1, so the first image
    is -2 and 0 is not a valid id. `Undo`'s empty value is 0 (`Undo.java:112`), which
    only works because of that."""
    ids = [ImagePlus(f"i{n}", np.zeros((1, 1, 1, 2, 2), np.uint16), GRAY16).id
           for n in range(3)]
    assert all(i < 0 for i in ids)
    assert len(set(ids)) == 3
    assert ids == sorted(ids, reverse=True), "ids count down"


def test_the_very_first_image_of_the_process_is_not_id_zero(monkeypatch):
    """The counter's **starting point**, which the test above cannot reach: by the
    time it runs, `_current_id` is deep negative, so a mutation that walks the
    counter the wrong way still yields negative ids and only the process's first
    image collides with `Undo`'s empty slot. Reset and check the first two."""
    monkeypatch.setattr(image_plus, "_current_id", -1)
    first = ImagePlus("first", np.zeros((1, 1, 1, 2, 2), np.uint16), GRAY16).id
    second = ImagePlus("second", np.zeros((1, 1, 1, 2, 2), np.uint16), GRAY16).id
    assert first == -2                     # ImagePlus.java:167, `ID = --currentID`
    assert second == -3
    assert 0 not in (first, second)


# ============================================================ 5. the resets

def test_switching_the_current_image_discards_undo():
    """`WindowManager.java:48`. One global slot cannot belong to two images, so
    activating another has to empty it — which is why undo does not survive a
    window switch in Fiji."""
    _imp = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4))
    executer.run("8-bit")
    assert Undo.what == TYPE_CONVERSION

    WindowManager.set_current_image(
        ImagePlus("other", np.zeros((1, 1, 1, 2, 2), np.uint16), GRAY16))
    assert Undo.what == NOTHING
    assert Undo.planes is None


def test_closing_an_image_discards_undo():
    """`WindowManager.java:431`, and it is the **last** statement of `removeWindow`
    — after the current window has been reassigned. Closing a *different* image is
    the case that shows the reset is unconditional rather than a side effect of the
    reassignment."""
    keep = gray16(np.arange(16, dtype=np.uint16).reshape(4, 4), "keep")
    doomed = ImagePlus("doomed", np.zeros((1, 1, 1, 2, 2), np.uint16), GRAY16)
    WindowManager.add_image(doomed)
    executer.run("8-bit")
    assert Undo.what == TYPE_CONVERSION

    WindowManager.remove_image(doomed)
    assert WindowManager.current_image is keep
    assert Undo.what == NOTHING


def test_a_failed_conversion_discards_undo(monkeypatch):
    """`Converter.java:135`, in ij1's order: after the dialog and the blank status,
    before `changes` goes back. Injected for the reason `test_convert.py` gives — no
    image type can reach `unsupportedConversion` through the `8-bit` row."""
    class Raiser:
        def __init__(self, imp):
            pass

        def convert_to_gray8(self):
            raise UnsupportedConversion("injected")

    monkeypatch.setattr("pyfiji.ij1.converter.ImageConverter", Raiser)
    imp = gray16(np.zeros((4, 4), np.uint16))
    conv = Converter()
    conv.imp = imp
    conv.convert("8-bit")
    assert Undo.what == NOTHING
    assert imp.changes is False, "changes must still be restored"


# ====================================================== 6. the command layer

def test_edit_undo_is_registered_as_commands_undo():
    """`Menus.java:140` — `ij.plugin.Commands("undo")`. ADR 0008's shape, so the
    menu row needed a registry line and not a new mechanism."""
    factory, arg = executer.COMMANDS["Undo"]
    assert factory is Commands
    assert arg == "undo"


def test_commands_other_arguments_raise_rather_than_quietly_doing_nothing():
    """A class named after an ij1 file is only as transcribed as the branch you reach.

    `Commands.run`'s chain is **eleven** `cmd.equals` tests — the count read 31 here and
    in `ij1/commands.py` until #15 counted them against the tree — and **five** are now
    built: `undo` since #33, `open` since #61, `new` since #93, and `close` and `close-all`
    since [#501](https://github.com/aseeber/PyFiji/issues/501). So each of those has left
    this list in turn, which is the whole point of a test that enumerates the unbuilt arms
    rather than asserting a number: the arm that got built is the one that fails the test.
    #501 is the first landing to take **two** out at once, and the two came out together
    because they are the two arms of one method — `close()` at `:83` and `closeAll()` at
    `:31` both end at `ImagePlus.close`, whose window arm that ticket built.

    **And #93's departure cost more than a line here, which is worth recording.** `"new"`
    reaches `NewImage.openImage`, so with the arm built this loop opened a **real Qt modal
    dialog** — `ui/generic_dialog`'s show listener was still installed by an earlier module,
    and the suite died with `Windows fatal exception: code 0x8001010d` two files later.
    `CONTEXT.md`'s fifty-eighth caution had prescribed the fixture that stops it; the caution
    was written and the fixture was not, so `conftest._no_leaked_dialog_door` is that fixture
    now. A test that enumerates *unbuilt* arms is one built arm away from driving the
    application, and this is the shape of what happens then.

    **[#305](https://github.com/aseeber/PyFiji/issues/305) split the list in two and neither
    half got smaller.** Seven of the eight then refused by *naming the mechanism they wait on*
    rather than by naming this class's own line, which is `NeedsMechanism`'s wording reaching
    a class door — so the arms still raise and the message they raise is a different claim.
    `ij` is the one left on the old wording, and it is the argument with no menu row: nothing
    is waiting behind it, so it has no mechanism to name and falls to `run`'s terminal raise.

    That makes the loop below the sharper of the two shapes this file has had. The old one
    asked *"does an unbuilt arm raise"*; this asks *"does each arm raise with the sentence its
    own row would give"*, which is the property `tests/test_commands.py` asserts from the other
    end by comparing the two doors' strings. An arm that got built still fails here, and an arm
    that started refusing with somebody else's sentence now fails too.
    """
    # **`revert` left this loop with [#510](https://github.com/aseeber/PyFiji/issues/510)**,
    # which built `ij.io.FileOpener` — so the row runs and the arm is no longer an arm that
    # raises. The loop is derived from `commands.NOT_TRANSCRIBED` rather than listed, which is
    # what the paragraph above asks of it: *"an arm that got built still fails here"* is only
    # true if the population is the table and not a tuple somebody keeps in step by hand.
    # **`save` left it with [#517](https://github.com/aseeber/PyFiji/issues/517)**, the
    # second arm of this class to be built out of the loop, and the paragraph above is why
    # the set is derived: nothing here had to be edited for the arm to leave, only for this
    # line to agree that it had.
    # **`tab` left it with [#613](https://github.com/aseeber/PyFiji/issues/613)**, the third,
    # and it is the one that tests the derivation's *other* direction: `tab` is now an arm of
    # `run` that is **built and reachable only from a click**, because its body is a
    # `WindowManager` walk that returns at `putBehind:502` unless two image windows are open.
    # So the loop below is the right population for exactly the reason it was derived — an
    # arm can leave this table by being built without becoming something `Commands().run`
    # can be made to demonstrate here, and a hand-kept tuple would have hidden that.
    # **`quit` left it with [#630](https://github.com/aseeber/PyFiji/issues/630)**, the
    # fourth, and it leaves this loop with **one** member — the first time the population has
    # been small enough for the derivation to matter the other way round: a one-element set
    # makes *"does each arm raise with its own row's sentence"* a claim about one string, and
    # `tests/test_commands.py`'s two-door comparison is what still holds it.
    #
    # The same landing built the `ij` arm, which is why the line below it moved too. The
    # docstring above calls `ij` *"the one left on the old wording ... it has no mechanism to
    # name and falls to `run`'s terminal raise"*: the first half is still true and the second
    # stopped being, because the arm's two statements are `IJ.getInstance()` and `toFront()`
    # and `imagej.to_front` has been both since `Window ▸ Main Window [enter]`. So the
    # terminal raise is now reached by an argument that does not exist and by nothing else,
    # which is the stronger assertion and is what is made here.
    # Batch 11 (`B11-1`) built `"startup"` (`Startup Macros...`), emptying `commands.NOT_TRANSCRIBED`.
    assert set(commands.NOT_TRANSCRIBED) == set()
    for arg in commands.NOT_TRANSCRIBED:
        with pytest.raises(NotTranscribed, match="PyFiji has no ") as raised:
            Commands().run(arg)
        assert str(raised.value) == f"PyFiji has no {commands.NOT_TRANSCRIBED[arg]} yet"
    assert Commands().run("ij") is None
    # Batch AF (Waves 82-85, w82-1) retired Commands.run's PyFiji-only terminal raise to match
    # Commands.java:17-48's silent fall-through (verified via headless jjs on ij-1.54p.jar).
    assert Commands().run("<no-such-argument>") is None


def test_an_unregistered_label_is_still_a_silent_no_op():
    """Undo being wired must not have made `Executer` louder about a row nothing backs.

    **The example had to move with #68.** It was `Fill`, which was silent while
    `ij1/menus.py` was a hand-written table and now refuses by naming
    `ij.plugin.filter.Filler("fill")` — the whole point of porting `Menus`.
    `Process ▸ Repeat Command` is the honest replacement and a better one: it is the one
    row in the entire tree ij1 adds with `addItem` rather than `addPlugInItem`
    (`Menus.java:208`), so it has **no command-table entry at all** and
    `Executer.runCommand`'s `repeatingCommand` rung is what answers it there. So this is
    still the silent-no-op branch, now reached through a row that is permanently in it.
    """
    imp = gray16(np.zeros((4, 4), np.uint16))
    assert "Repeat Command" not in menus.get_commands()
    # Two-arg `do_command` (`Executer.java:37-38, 55`) with no previous command is the silent
    # no-op; one-arg `executer.run` reaches `Executer.java:180` (`w3-2b`) without touching `imp`.
    saved_prev = executer._previous_command
    try:
        executer._previous_command = None
        executer.do_command("Repeat Command").join(5)
        assert IJ.logs == []
        executer.run("Repeat Command")
        assert IJ.logs == ['<<error>> Unrecognized command: "Repeat Command"']
        assert imp.image_type == GRAY16
    finally:
        executer._previous_command = saved_prev


# ================================================= 7. the status-bar click

def test_clicking_the_status_bar_discards_undo(app):
    """`ImageJ.java:404`'s `mousePressed`, whose listener is on `statusLine` and
    `progressBar` (`:181, 185`). The one `Undo.reset()` site that lives in `ui/`.

    Nothing is shown: the widget is constructed and sent a synthetic press."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from pyfiji.ui.status_bar import StatusBar

    def press(widget):
        QTest.mousePress(widget, Qt.LeftButton)

    bar = StatusBar()
    for target in (bar.label, bar.pbar):
        imp = gray16(np.zeros((4, 4), np.uint16))
        Undo.setup(TYPE_CONVERSION, imp)
        assert Undo.what == TYPE_CONVERSION
        press(target)
        assert Undo.what == NOTHING, f"{target} did not discard undo"

    # Fiji's injected search field is a sibling in the same panel that ij1's listener
    # does not cover (`ImageJ.java:181, 185` name two children and the search field
    # is neither), so clicking it must NOT discard undo. This is a test of the
    # install list, which is the only thing that scopes the filter.
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(TYPE_CONVERSION, imp)
    press(bar.search)
    assert Undo.what == TYPE_CONVERSION


def test_the_status_bar_filter_observes_the_press_and_does_not_swallow_it(app):
    """`addMouseListener` is an observer: ij1's status line still gets its own
    clicks. A filter returning True would take the undo reset *and* the press, which
    nothing else here would notice — the label ignores mouse presses either way.

    Detected through propagation: an unaccepted press on a child travels to the
    parent, so a spy on the panel sees it only if the filter let it through."""
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtTest import QTest

    from pyfiji.ui.status_bar import StatusBar

    class Spy(QObject):
        def __init__(self):
            super().__init__()
            self.presses = 0

        def eventFilter(self, _w, event):
            if event.type() == QEvent.MouseButtonPress:
                self.presses += 1
            return False

    bar = StatusBar()
    spy = Spy()
    bar.installEventFilter(spy)          # the parent, reached only by propagation
    QTest.mousePress(bar.label, Qt.LeftButton)
    assert spy.presses == 1, "the filter consumed the press instead of observing it"


def test_clicking_the_toolbar_does_not_discard_undo(app):
    """`ImageJ.java:169` adds only a *key* listener to the toolbar, so picking a
    tool keeps your undo where clicking the status strip loses it. Asserted because
    resetting on any press in the window would be the simpler, wrong thing."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    imp = gray16(np.zeros((4, 4), np.uint16))
    Undo.setup(TYPE_CONVERSION, imp)
    QTest.mousePress(win.toolbar, Qt.LeftButton)
    assert Undo.what == TYPE_CONVERSION
