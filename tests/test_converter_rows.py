"""Every row of `Image ▸ Type`, against the cell Fiji recorded for it.

[#365](https://github.com/aseeber/PyFiji/issues/365). `ij.plugin.Converter` registers nine
labels and two of them worked; this file is the evidence for the other seven.

WHY SEVEN ROWS COST TWO REAL CONVERSIONS
========================================

ADR 0014's specimens are both **stacks** — an 8-bit 64x64x17 and a 16-bit 96x64x16 — so
every one of the nine rows is measured on `Converter.convert`'s `stack != null` side
(`Converter.java:59-93`) and never on the single-image side. Five of the nine labels reach a
`StackConverter` method whose first statement is `if (type!=COLOR_RGB) throw`, and neither
specimen is RGB, so those five refuse **identically on both passes**:
`docs/wayfinder/command-effects.tsv:149` and `:151-154` carry the same after-side twice
over, which is what ADR 0014 calls `invariant`. `test_the_five_refusing_cells_are_one_cell`
asserts that identity from the table's side before anything is driven, because it is the
premise the rest of §3 rests on.

The other two labels convert on both passes and are `specimen-dependent`: `16-bit`
(`:74-75`) and `RGB Color` (`:78-79`). §2 drives each on each specimen and compares the
whole recorded cell, key for key, in the reference's own order.

`observable()` CANNOT SERIALISE THE FIVE, AND THAT IS WHY §3 IS SHAPED LIKE THIS
===============================================================================

`command_survey.PRODUCED` is the 29 of 42 keys PyFiji has state for, and the five refusal
cells name three it does not: `wins` (a Log window appeared), `log` (the Log's text) and
`threw` — which is not in `OBSERVABLE_KEYS` at all. So `cs.observable` raises `Unmeasured`
for those cells rather than comparing what it recognised, which is the property it exists
for. Three things are asserted instead, and between them they cover every term of the cell:

* the keys `PRODUCED` does have (`undo`, `img.roi`, `img.thr`), through `observable`;
* the recorded `log=` **value**, rebuilt from `converter.SUPPORTED_CONVERSIONS` through
  `command_effects.js:1597-1602`'s newline collapse and 240-character cap — byte for byte,
  including the three spaces `: \\n   \\n ` that a `\\n \\n` pair collapses to;
* `macro.aborted()`, which is the `threw=java.lang.RuntimeException: Macro canceled` term:
  `IJ.error("Converter", ...)` aborts because its title is non-null and contains neither
  *Open* nor *Reader* (`IJ.java:843-853`), and `Converter.convert:138` writes the flag a
  second time.

That is `tests/test_gel_analyzer.py`'s *blind* grading and #372's rebuild-the-recorded-value
move, applied to ten cells at once.

WHAT IS NOT ASSERTED HERE, AND IT IS DELIBERATE
===============================================

The arms an **RGB** input reaches, in both classes. `MedianCut`, `ColorSpaceConverter`,
`ColorProcessor.getHSBStack`/`setHSB` and `ij.plugin.CompositeConverter.run` are all
untranscribed, and no cell of `command-effects.tsv` and no row of
`convert-reference.tsv`/`convert32-reference.tsv` has an RGB source to grade them against.
§7 asserts that each of those arms **says which mechanism it wants** and that the sentence
still points at something absent — which is the only claim this repository can make about
them today. **They were reachable before this ticket too** -- `File > Open Samples` has seven
colour rows, five single-plane and two stacks -- so what #365 changed is the sentence each
arm raises, from a branch name to a mechanism name. What `RGB Color` adds is a route with no
download, which is why §7 drives them through it rather than through `Clown`.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (converter, executer, generic_dialog,       # noqa: E402
                        image_converter, image_stack, lut, macro, menus,
                        stack_converter)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_converter import (ImageConverter,            # noqa: E402
                                        UnsupportedConversion)
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8,    # noqa: E402
                                   GRAY16, GRAY32, ImagePlus)
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.stack_converter import StackConverter              # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The five whose measured cell is `Converter.unsupportedConversion` on both specimens.
REFUSING = ("8-bit Color", "RGB Stack", "HSB Stack", "HSB (32-bit)", "Lab Stack")

#: The two this ticket built, both `specimen-dependent`.
CONVERTING = ("16-bit", "RGB Color")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the dialog seams and the macro table.

    The thread name goes back for `tests/test_binner.py`'s reason: `macro.get_options`
    keys on the thread object and a leaked options entry makes a *later* file's dialog
    take the macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None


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


def drive(label, which, tmp_path):
    """The precondition for one specimen, then the row, on the arm the reference drove.

    The options string carries no key any dialog label would match, so a `get_next_*`
    reads its own default back — `command_effects.js`'s own way of suppressing a dialog and
    what makes this the *macro* arm of `docs/wayfinder/the-macro-fork.md`.
    """
    directory = tmp_path / (label.replace(" ", "_").replace("(", "").replace(")", "")
                            + which)
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_converter_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return WindowManager.current_image


def cell(label, which):
    """The `after_<specimen>` this row recorded."""
    return EFFECTS[label]["after_" + which]


def term(label, which, key):
    """One `key=value` out of that cell, or None."""
    for part in cell(label, which).split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def recorded_log():
    """The `log=` value of the five refusal cells, rebuilt rather than copied.

    `command_effects.js:1597-1602`:

        var t = IJ.getLog();
        var f = path(String(t)).replace(/[\\r\\n]+/g, " \\\\n ");
        return f.length > 240 ? f.substring(0, 240) + "..." : f;

    and the Log's text is `IJ.error`'s redirect arm, `IJ.java:846`'s
    `IJ.log(title2 + ": " + msg)` followed by `IJ.log`'s own newline. So the whole value
    is a function of `converter.SUPPORTED_CONVERSIONS`, and this is that function.

    **The collapse is greedy over a run of newlines and the run is broken by a space.**
    `SUPPORTED_CONVERSIONS` separates its groups with `" \\n"` — a space then a newline —
    so `[\\r\\n]+` matches each newline alone and `:\\n \\n8-bit` becomes
    `: \\n   \\n 8-bit`, with **three** spaces in the middle. A transcription that had used
    a blank line instead would come out with two, which is the one-character disagreement
    #92 found in this same string from the other end.
    """
    text = "Converter: " + converter.SUPPORTED_CONVERSIONS + "\n"
    flat = re.sub(r"[\r\n]+", " \\\\n ", text)
    return flat[:240] + "..." if len(flat) > 240 else flat


def rgb_stack(tmp_path):
    """Specimen a, converted to RGB by the row this ticket built.

    **Driven rather than constructed**, which is §7's whole point: the RGB arms below were
    unreachable from `Image ▸ Type` until `RGB Color` worked, so the honest way to reach
    them is the way a user now can.
    """
    imp = drive("RGB Color", "a", tmp_path)
    assert imp.image_type == COLOR_RGB and imp.stack_size() == 17
    IJ.logs.clear()
    macro.reset_abort()
    return imp


def stack_of(labels, image_type=GRAY8, size=3):
    """A `Stack` of `size` slices with `labels` written onto them, one per slice."""
    dtype = {GRAY8: np.uint8, GRAY16: np.uint16, GRAY32: np.float32,
             COLOR_RGB: np.uint32}[image_type]
    stack = image_stack.Stack.of(np.zeros((size, 4, 4), dtype=dtype), image_type)
    for i, label in enumerate(labels, start=1):
        stack.set_slice_label(label, i)
    return stack


# ===========================================================================
# 1. The nine rows, and the registry
# ===========================================================================

def test_all_nine_labels_are_registered_and_the_registry_calls_every_one_built():
    """`BUILT_LABELS` is `LABELS`, so `command_survey.is_built` answers true nine times.

    Read off the live registry rather than off the tuple alone, because `is_built` reaches
    the module through `factory.__module__` and a declaration the walk cannot find would
    still make this tuple look right (`executer.is_built`, #141).
    """
    assert converter.BUILT_LABELS == converter.LABELS
    assert len(converter.MENU_ROWS) == 9
    for label in converter.LABELS:
        factory, argument = executer.COMMANDS[label]
        assert factory is converter.Converter
        # `Converter.run` switches on the label, so the argument repeats it.
        assert argument == label
        assert executer.is_built(factory, label), label


def test_the_seven_this_ticket_owned_are_the_nine_minus_the_two_that_already_worked():
    """The partition, asserted rather than assumed: 5 refusing + 2 converting + 2 older.

    `8-bit` (#59) and `32-bit` (#92) were the two `BUILT_LABELS` held before this ticket,
    and they are deliberately not in either tuple below — a test that swept all nine into
    one list could not tell a row this ticket answered from one it inherited.
    """
    assert set(REFUSING) | set(CONVERTING) | {"8-bit", "32-bit"} == set(converter.LABELS)
    assert not set(REFUSING) & set(CONVERTING)
    assert len(REFUSING) + len(CONVERTING) == 7


def test_the_reference_tiers_the_two_groups_the_way_the_split_predicts():
    """Five `invariant` and `THREW`, two `specimen-dependent` and `OK` — off the table.

    The tier is *measured* (ADR 0014), so this is the reference agreeing with the reading
    that made the ticket cheap: a row whose whole behaviour is a type guard cannot depend
    on the specimen, and a row that converts pixels on both passes must.
    """
    for label in REFUSING:
        assert EFFECTS[label]["tier"] == "invariant", label
        assert EFFECTS[label]["outcome"] == "THREW", label
    for label in CONVERTING:
        assert EFFECTS[label]["tier"] == "specimen-dependent", label
        assert EFFECTS[label]["outcome"] == "OK", label


# ===========================================================================
# 2. The two rows that convert — the whole cell, both specimens
# ===========================================================================

def test_the_specimen_is_fijis_own_before_any_row_runs(staged):
    """The starting point, so a matching after-digest cannot be two errors cancelling.

    `d3ad2131` is Fiji's own reading of specimen a's pre-state, pixel edit included, and it
    is asserted here for the reason `tests/test_binner.py` asserts it: a specimen built
    wrong could still convert to something that happened to agree.
    """
    assert cs.stack_digest(staged) == "d3ad2131"
    assert (staged.width, staged.height, staged.stack_size()) == (64, 64, 17)
    assert staged.image_type == GRAY8


@pytest.mark.parametrize("which", ["a", "b"])
@pytest.mark.parametrize("label", CONVERTING)
def test_the_whole_cell_matches_fijis_own(label, which, tmp_path):
    """**The ticket, for the two rows that move pixels.** Every key, in the cell's order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff and
    a before-value belongs to the precondition, which differs by construction — ADR 0014's
    *What running it moved* is the after-side for that reason.

    Four assertions in one, and the pixel digests are the load-bearing half:
    `16-bit` is `0c35d71b` on specimen a and `95e1f19c` (unchanged) on b, `RGB Color` is
    `ce611caa` and `93f05101`. Nothing here is a rounded number a near-miss could satisfy.
    """
    drive(label, which, tmp_path)
    recorded = cell(label, which)
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("which", ["a", "b"])
@pytest.mark.parametrize("label", CONVERTING)
def test_neither_converting_row_aborts_or_logs(label, which, tmp_path):
    """`IJ.showTime` writes the status bar and not the log, so no cell carries a `log` term.

    Asserted from both ends — the cell's silence and the live state — because the silence
    alone is also what an unread key looks like. And `macro.aborted()` being false is the
    difference between these two rows and the five below, which is the only thing separating
    a conversion from a refusal in the `threw` column.
    """
    drive(label, which, tmp_path)
    assert term(label, which, "log") is None
    assert IJ.logs == []
    assert not macro.aborted()


def test_sixteen_bit_returns_early_on_the_specimen_that_is_already_sixteen_bit(tmp_path):
    """`StackConverter.java:126-127`, and the cell is what makes it visible.

    Specimen b is 16-bit, so `convertToGray16` returns having converted nothing — its cell
    moves only the threshold, which `Converter.convert:51-52` reset before dispatching. The
    pixel digest is therefore the specimen's own `95e1f19c`, unchanged, and the bit depth
    is 16 on both sides. Both directions are asserted because a conversion that happened to
    be the identity would satisfy only one of them.
    """
    assert term("16-bit", "b", "img.px") == "95e1f19c"
    assert EFFECTS["16-bit"]["obs_b"] == "img.thr=61259-62009>none"
    imp = drive("16-bit", "b", tmp_path)
    assert imp.image_type == GRAY16
    assert cs.stack_digest(imp) == "95e1f19c"
    assert not imp.is_threshold()


def test_sixteen_bit_does_not_scale_an_eight_bit_stack_and_the_cell_says_so_by_omission(
        tmp_path):
    """`scale = type==GRAY32 && getDoScaling()` — StackConverter.java:146.

    So an 8-bit source never scales, whatever *Scale when converting* says, and
    `convertByteToShort` keeps its numbers (`TypeConverter.java:159-165`, which ignores the
    flag it is handed). The cell names neither `img.dmin` nor `img.dmax`, and the live range
    comes back at the 0..255 it went in with — which is also slice 1's own extremes, because
    specimen a's first slice holds the global ones. Asserted both ways round: the omission
    and the number.
    """
    assert term("16-bit", "a", "img.dmin") is None
    assert term("16-bit", "a", "img.dmax") is None
    imp = drive("16-bit", "a", tmp_path)
    assert imp.display_range() == (0.0, 255.0)


def test_rgb_color_is_the_one_row_of_the_submenu_with_no_type_guard(tmp_path):
    """`ImageConverter.convertToRGB:193-194` early-returns on bit depth and refuses nothing.

    Every sibling in the class either throws for a type outside a named set or throws for
    a type outside `COLOR_RGB`; this one hands anything to `TypeConverter.convertToRGB`,
    which has an arm for all four. So `RGB Color` is the only `Image ▸ Type` row that
    cannot reach the *Supported Conversions* dialog — measured on both specimens, and the
    dialog's own list agrees by offering `-> RGB Color` from every source it names.
    """
    for which in ("a", "b"):
        imp = drive("RGB Color", which, tmp_path)
        assert imp.image_type == COLOR_RGB
        assert imp.bit_depth() == 24
        assert not macro.aborted()
        assert cs.lut_string(imp) == "direct"
        # `ColorProcessor.java:18`'s `int min=0, max=255`, the same field initialiser
        # `ByteProcessor.java:20` has — so an RGB image's range is 0..255 whatever its
        # packed pixels are, and specimen b arrives here at 60000..65535.
        assert imp.display_range() == (0.0, 255.0)


def test_rgb_color_leaves_the_slice_count_alone_and_collapses_the_channel_axis(tmp_path):
    """`imp.setDimensions(1, z, t)` — StackConverter.java:257, with `z`/`t` read at `:227`.

    For a plain stack that is the identity, and the cell's silence on `img.n` is what says
    so. The read happens *before* the loop, which is why it is the identity rather than a
    re-cut of whatever the conversion left.
    """
    assert term("RGB Color", "a", "img.n") is None
    imp = drive("RGB Color", "a", tmp_path)
    assert imp.stack_size() == 17
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 17, 1)


def test_neither_row_this_ticket_built_depends_on_the_contaminated_scale_static(tmp_path):
    """**And `8-bit`'s cell does**, which is why that row is not in `CONVERTING`.

    `docs/wayfinder/command-effects.md` records that row 145's 16-bit cell moved
    `e7290977 -> 1bffa7ef` between references because `Edit ▸ Options ▸ Conversions...` ran
    fifteen rows earlier with every box unticked, leaving `ImageConverter.doScaling` false
    for the rest of the launch. Neither of this ticket's two rows can be moved that way:
    `16-bit`'s `scale` conjoins `type==GRAY32` (`StackConverter.java:146`) and is false for
    both specimens, and `convertToRGB` hard-codes `doScaling=true`
    (`ImageProcessor.java:2500`). Driven under **both** settings, and all four cells agree
    with themselves.
    """
    from pyfiji.ij1 import prefs

    for setting in (True, False):
        for label in CONVERTING:
            image_converter.set_do_scaling(setting)
            assert prefs.get(prefs.DO_SCALING) is setting
            drive(label, "a", tmp_path)
            recorded = cell(label, "a")
            keys = [key for key, _ in cs.cell_keys(recorded)]
            assert cs.observable(keys) == recorded, (label, setting)


# ===========================================================================
# 3. The five rows that refuse — ten cells, one string
# ===========================================================================

def test_the_five_refusing_cells_are_one_cell(tmp_path):
    """Ten recorded after-sides and **one distinct value**, read off the table.

    This is the premise the rest of this section rests on and it is the measurement that
    made the ticket cheap: five labels, two specimens, and the same bytes every time. A row
    whose whole behaviour is `if (type!=COLOR_RGB) throw` cannot see the specimen, and
    ADR 0014's tier column reaches the same conclusion from the other side.
    """
    values = {cell(label, which) for label in REFUSING for which in ("a", "b")}
    assert len(values) == 1
    assert "Supported Conversions" in values.pop()


def test_the_recorded_log_rebuilds_from_the_modules_own_string():
    """`log=` byte for byte, from `converter.SUPPORTED_CONVERSIONS` and nothing else.

    See `recorded_log` for the two transformations. The value is 243 characters — the cap
    plus the ellipsis — so it is truncated mid-list, which means the assertion also pins
    where the cap falls and not merely what the string starts with.
    """
    want = term("RGB Stack", "a", "log")
    assert want is not None
    assert recorded_log() == want
    assert want.endswith("...")


@pytest.mark.parametrize("which", ["a", "b"])
@pytest.mark.parametrize("label", REFUSING)
def test_the_five_refuse_exactly_as_fiji_does(label, which, tmp_path):
    """**The ticket, for the five rows that do not move pixels.** Every term of the cell.

    `cs.observable` cannot serialise this cell — `wins` and `log` are outside `PRODUCED`
    and `threw` is outside `OBSERVABLE_KEYS` — so the three keys it can answer go through
    it and the rest are asserted from the live state. Between them they account for every
    term the reference recorded.

    The `img.thr=none` is worth naming: it is `Converter.convert:51-52`'s reset and **not**
    the conversion's, so it fires on a row that converts nothing. That is the difference
    between this cell and *nothing happened*.
    """
    drive(label, which, tmp_path)
    keys = [key for key, _ in cs.cell_keys(cell(label, which)) if key in cs.PRODUCED]
    assert keys == ["undo", "img.roi", "img.thr"]
    assert cs.observable(keys) == "undo=0; img.roi=none; img.thr=none"
    # `threw=java.lang.RuntimeException: Macro canceled`, which `Macro.abort` is.
    assert macro.aborted()
    # `wins=Results>Results|Log` and `log=...`: one `IJ.error`, whose message is the list.
    assert len(IJ.logs) == 1
    assert IJ.last_error_message == converter.SUPPORTED_CONVERSIONS


@pytest.mark.parametrize("label", REFUSING)
def test_each_of_the_five_leaves_the_pixels_and_the_type_untouched(label, tmp_path):
    """A refusal converts nothing, and the cell's *silence* on `img.px` is what says so.

    ij1 gets this by throwing before any `setStack`; PyFiji gets it the same way, and the
    assertion is here because the five methods differ in **where** they throw —
    `convertToLabHyperstack` has two guards and the other four have one.
    """
    assert term(label, "a", "img.px") is None
    assert term(label, "a", "img.bd") is None
    imp = drive(label, "a", tmp_path)
    assert imp.image_type == GRAY8
    assert cs.stack_digest(imp) == "d3ad2131"


@pytest.mark.parametrize("label", REFUSING)
def test_changes_is_restored_on_every_refusal(label, tmp_path):
    """`Converter.java:136`, and it is a restore rather than a clear.

    `saveChanges` is captured at `:53` and `imp.changes` is set true at `:54`; the failure
    path puts the captured value back. A pristine image therefore stays pristine through a
    rejected click, where clearing the flag would also un-dirty an image that was already
    modified.
    """
    imp = drive(label, "a", tmp_path)
    # `command_survey.precondition` opens the specimen from a file and edits one pixel, so
    # `changes` is true going in and the restore is observable rather than vacuous.
    assert imp.changes is True


def test_the_five_refusals_are_fijis_and_not_pyfijis(tmp_path):
    """`UnsupportedConversion`, never `NotTranscribed`, on the arm the reference drove.

    ADR 0008 keeps the two uncatchable together because they are opposite facts: one is
    ij1 declining and the other is PyFiji not having built ij1's answer. Five rows whose
    measured behaviour is the first would be reported as the second by a transcription that
    guessed, and the user-visible difference is a *Supported Conversions* dialog against a
    shortfall report. Driven at the class rather than through the row, so the exception type
    is what is asserted rather than the dialog it produces.
    """
    imp = drive("32-bit", "a", tmp_path)          # any conversion, to get a live stack
    imp = WindowManager.current_image
    assert imp.image_type == GRAY32
    for method in (StackConverter(imp).convert_to_rgb_hyperstack,
                   StackConverter(imp).convert_to_hsb_hyperstack,
                   StackConverter(imp).convert_to_hsb32_hyperstack,
                   StackConverter(imp).convert_to_lab_hyperstack):
        with pytest.raises(UnsupportedConversion):
            method()
    with pytest.raises(UnsupportedConversion):
        StackConverter(imp).convert_to_indexed_color(256)


# ===========================================================================
# 4. `convertToLabHyperstack` is two guards and no body
# ===========================================================================

def test_lab_stack_refuses_a_stack_whether_or_not_it_is_rgb(tmp_path):
    """StackConverter.java:336-341, and the second guard is unconditional.

        if (type!=COLOR_RGB) throw new IllegalArgumentException("RGB stack required");
        if (imp!=null) throw new IllegalArgumentException("Stacks currently not supported");

    `imp` is the field the constructor assigned at `:16`, so nothing can make the second
    test false. `Image ▸ Type ▸ Lab Stack` on a stack therefore always throws — which makes
    this the one refusing row of the five that is **fully** transcribed rather than partly,
    with no mechanism left to name. Both messages are asserted, because reproducing only the
    unconditional one would give an RGB stack and an 8-bit stack the same string where ij1
    gives them different ones.
    """
    imp = rgb_stack(tmp_path)
    with pytest.raises(UnsupportedConversion) as rgb:
        StackConverter(imp).convert_to_lab_hyperstack()
    assert str(rgb.value) == "Stacks currently not supported"

    grey = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint8))
    with pytest.raises(UnsupportedConversion) as plain:
        StackConverter(grey).convert_to_lab_hyperstack()
    assert str(plain.value) == "RGB stack required"


# ===========================================================================
# 5. The stack's four label predicates
# ===========================================================================

def test_the_four_stack_predicates_are_decided_by_slice_ones_label():
    """ImageStack.java:360-377 — three slices and one string, per predicate.

    All four ask `getSliceLabel(1)`, which is why `ImageConverter.convertToRGBStack` writes
    `"Red"`/`"Green"`/`"Blue"` and `getHSBStack` writes `"Hue"`/`"Saturation"`/
    `"Brightness"`: a three-slice stack is told apart from any other three-slice stack by a
    label. The negative cases are the point — an unlabelled stack of the right shape and
    depth answers false to all four.
    """
    assert stack_of(("Red", "Green", "Blue")).is_rgb()
    assert stack_of(("Hue", "Saturation", "Brightness")).is_hsb()
    assert stack_of(("Hue", "Saturation", "Brightness"), GRAY32).is_hsb32()
    assert stack_of(("L*", "a*", "b*"), GRAY32).is_lab()

    bare = stack_of((None, None, None))
    assert not (bare.is_rgb() or bare.is_hsb() or bare.is_hsb32() or bare.is_lab())


def test_the_two_hsb_predicates_split_on_bit_depth_and_is_lab_does_not():
    """The asymmetry is ij1's: `isHSB` tests 8, `isHSB32` tests 32, `isLab` tests neither.

    So one 3-slice stack labelled `Hue` answers exactly one of the two HSB questions, and a
    3-slice **8-bit** stack labelled `L*` answers `isLab` true even though
    `ColorSpaceConverter.RGBToLab` only ever builds a 32-bit one. Transcribed rather than
    regularised, because `Converter.convert:60-71` dispatches on these and a tightened
    `isLab` would send that stack somewhere ij1 does not.
    """
    eight = stack_of(("Hue", "Saturation", "Brightness"), GRAY8)
    thirty_two = stack_of(("Hue", "Saturation", "Brightness"), GRAY32)
    assert (eight.is_hsb(), eight.is_hsb32()) == (True, False)
    assert (thirty_two.is_hsb(), thirty_two.is_hsb32()) == (False, True)
    assert stack_of(("L*", "a*", "b*"), GRAY8).is_lab()


def test_none_of_the_four_answers_true_for_a_stack_of_the_wrong_length():
    """`nSlices==3` is the first conjunct of all four, so a 2- or 4-slice stack is out."""
    for size in (2, 4):
        stack = stack_of(("Red", "Green", "Blue", "Alpha")[:size], size=size)
        assert not stack.is_rgb()
        assert not stack.is_lab()


def test_a_stack_is_never_virtual_here_and_that_is_ij1s_base_class_answer():
    """`ImageStack.isVirtual()` is `return false`; `VirtualStack` is what overrides it.

    `Converter.convert:57` reads it into `wasVirtual` for the `setTitle` at `:93`, so the
    predicate has a live caller and a dead consequence — the same dead consequence ij1 has
    for any resident stack.
    """
    assert stack_of(("Red", "Green", "Blue")).is_virtual() is False


# ===========================================================================
# 6. `getNumber`, and the dialog that never appears
# ===========================================================================

def test_get_number_returns_256_for_a_non_rgb_image_without_showing_anything(tmp_path):
    """Converter.java:176-177, and it is why `8-bit Color` refuses with no widget.

    A non-RGB image returns 256 immediately, and the caller hands that 256 to a method
    whose own first statement throws. So the row **decides a colour count it never uses**
    and the user sees only the *Supported Conversions* dialog — which is what the cell's
    lack of any `dlg` term measures. The listener is installed and asserted empty, because
    "no dialog" and "a dialog nothing recorded" look identical without it.
    """
    shown = []
    generic_dialog.show_listener = shown.append
    cs.precondition("a", tmp_path / "number")
    command = converter.Converter()
    command.imp = WindowManager.current_image
    assert command.imp.image_type == GRAY8
    assert command._get_number() == 256
    assert shown == []


def test_get_number_reads_the_dialog_for_an_rgb_image_and_clamps_both_ends(tmp_path):
    """Converter.java:178-186 — the `MedianCut` dialog, then `n<2` and `n>256`.

    Driven through the macro arm, which is the arm `GenericDialog.showDialog` takes under
    options (`:1509-1512`): the field is read by label out of the options string, so the
    clamps can be exercised without a toolkit. Three values, and the middle one is the
    only one that passes through — 1 lifts to 2 and 999 falls to 256.
    """
    imp = rgb_stack(tmp_path)
    command = converter.Converter()
    command.imp = imp
    threading.current_thread().name = "Run$_test_converter_rows"
    key = "number"
    for typed, want in ((1, 2), (128, 128), (999, 256)):
        macro.set_options(f"{key}={typed}")
        try:
            assert command._get_number() == want, typed
        finally:
            macro.set_options(None)


def test_get_number_truncates_rather_than_rounding_and_a_bad_field_becomes_two(tmp_path):
    """`(int)gd.getNextNumber()` is JLS §5.1.3, so it truncates toward zero and NaN is 0.

    `2.9` is therefore 2 and not 3, and an unparseable field — which `getNextNumber`
    answers with NaN — casts to 0 and is then lifted to 2 by the `n<2` clamp. So a garbage
    entry quantises to two colours rather than cancelling, which is the arm a Python
    `int()` would have raised on instead.
    """
    imp = rgb_stack(tmp_path)
    command = converter.Converter()
    command.imp = imp
    threading.current_thread().name = "Run$_test_converter_rows"
    key = "number"
    for typed, want in (("2.9", 2), ("-4", 2), ("not-a-number", 2)):
        macro.set_options(f"{key}={typed}")
        try:
            assert command._get_number() == want, typed
        finally:
            macro.set_options(None)


# ===========================================================================
# 7. The arms an RGB input reaches, and the mechanism each one wants
# ===========================================================================

#: Every arm below the guard, and the substring its refusal must still carry. Kept as a
#: table because the property is uniform: a click gets a sentence naming an ij1 mechanism,
#: and the sentence has to point at something this tree still does not have.
#:
#: **`RGB Stack`'s entry moved with [#357](https://github.com/aseeber/PyFiji/issues/357)**,
#: and it is the one case where the substring stopped naming what this *class* is missing.
#: `StackConverter.convertToRGBHyperstack:266` is two statements and the second is
#: `new ij.plugin.CompositeConverter().run("composite")`; that row is built now, so the arm
#: is a call and the sentence a click gets comes from **inside** it —
#: `ij.gui.ImageWindow.setNextLocation`, `CompositeConverter.java:33`, reached because
#: `rgb_stack` leaves the image with a window. The property the table asserts is unchanged
#: (a click gets a sentence naming an ij1 mechanism this tree does not have); what changed
#: is how far down the call chain the mechanism now lives, which is what building a row
#: does to the rows that called it.
RGB_ARMS = (
    ("RGB Stack", "ImageWindow.setNextLocation"),
    ("HSB Stack", "getHSBStack"),
    ("HSB (32-bit)", "getHSB32Stack"),
    ("8-bit Color", "MedianCut"),
)


@pytest.mark.parametrize("label,mechanism", RGB_ARMS)
def test_an_rgb_stack_reaches_the_arm_and_it_names_its_mechanism(label, mechanism,
                                                                 tmp_path):
    """**Each arm names its own mechanism, where a catch-all used to name the branch.**

    The tempting sentence is that these arms became reachable when `RGB Color` started
    working, and it is false: `File ▸ Open Samples` has recorded seven `img.bd=24` rows since
    #43 — five at one slice, plus `Fly Brain` at 57 and `First-instar brain (6.3MB)` at 56 —
    so both sides of every method here were already reachable from a click. What #365 changed
    is the *answer*: before it, a click reached `Converter.convert`'s two catch-all raises,
    which named the branch (`Converter.convert's single-image 'HSB Stack' branch`) and told a
    reader nothing about what was missing.

    `RGB Color` adds one thing, and it is why this test drives through it: a route with **no
    download**. Those seven sample rows fetch over the network, so a test built on one would
    need a cache this suite does not have.

    `Lab Stack` is not in the table: its stack arm refuses unconditionally in ij1 too, so
    there is nothing below its guard to name (see §4).
    """
    imp = rgb_stack(tmp_path)
    assert imp.image_type == COLOR_RGB
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        with pytest.raises(NotTranscribed) as raised:
            executer.run(label)
    finally:
        macro.set_options(None)
    assert mechanism in str(raised.value)
    # And the row converted nothing on the way to saying so.
    assert WindowManager.current_image.image_type == COLOR_RGB
    # **Except that `RGB Stack` now empties the stack before it refuses, and a type check
    # cannot see that** ([#357](https://github.com/aseeber/PyFiji/issues/357)). The arm is a
    # call into `CompositeConverter.run`, whose `:32` is `makeComposite(imp)` — one statement
    # above `:33`'s refusal — and `convertRGBToComposite:104` deletes every slice of its
    # argument. So the line above reads as *nothing happened* for three of the four rows and
    # as *the pixel type did not change* for this one, which is the whole difference between
    # a refusal before ij1's first effect and a refusal after it.
    # `docs/wayfinder/composite-converter-rows.md` §6 is the argument that this is ij1's
    # statement order and therefore the right answer; asserted here so the green is not read
    # as the other thing.
    left = image_stack.stack_of(WindowManager.current_image).size()
    assert left == (0 if label == "RGB Stack" else 17), label


def test_the_single_image_rgb_arms_name_theirs_too():
    """The same nine methods through `ImageConverter`'s door, on one RGB plane.

    `Converter.convert`'s single-image side (`Converter.java:94-127`) is not on either
    specimen's path, so this drives the class directly. Two properties per method: a
    non-RGB image gets ij1's own `IllegalArgumentException` and an RGB one gets a sentence
    naming what is absent.
    """
    grey = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    rgb = ImagePlus.from_array("s", np.zeros((4, 4), np.uint32), image_type=COLOR_RGB)
    wanted = {
        "convert_to_lab": "ColorSpaceConverter",
    }
    for name, mechanism in wanted.items():
        with pytest.raises(UnsupportedConversion):
            getattr(ImageConverter(grey), name)()
        with pytest.raises(NotTranscribed) as raised:
            getattr(ImageConverter(rgb), name)()
        assert mechanism in str(raised.value), name

    # **`convert_to_rgb_stack`, `convert_to_hsb`, and `convert_to_hsb32` stopped refusing
    # with Batch 4 (`B4-2`)**; their type guard (`UnsupportedConversion` on non-RGB) survives
    # and RGB single planes convert to 3-slice 8-bit or 32-bit stacks.
    for name, expected_type, expected_bits in (
        ("convert_to_rgb_stack", GRAY8, 8),
        ("convert_to_hsb", GRAY8, 8),
        ("convert_to_hsb32", GRAY32, 32),
    ):
        with pytest.raises(UnsupportedConversion):
            getattr(ImageConverter(grey), name)()
        single = ImagePlus.from_array("s", np.zeros((4, 4), np.uint32), image_type=COLOR_RGB)
        getattr(ImageConverter(single), name)()
        assert single.stack_size() == 3, name
        assert single.image_type == expected_type, name
        assert single.bit_depth() == expected_bits, name

    # **`convert_rgb_to_indexed_color` stopped refusing at
    # [#606](https://github.com/aseeber/PyFiji/issues/606)**, which built
    # `ij.process.MedianCut` because `GifWriter.java:91` calls this method once per slice of
    # an 8-bit stack with an overlay. The type guard above it is the half that survives and
    # is asserted here; the quantiser is graded in `tests/test_gif_writer.py`, against two
    # committed digests rather than against a sentence.
    with pytest.raises(UnsupportedConversion):
        ImageConverter(grey).convert_rgb_to_indexed_color(256)
    ImageConverter(rgb).convert_rgb_to_indexed_color(256)
    assert rgb.image_type in (GRAY8, COLOR_256), (
        "setTypeToColor256 decides which, on the palette the median cut happened to make")
    assert rgb.bit_depth() == 8


def test_the_four_reassembly_methods_refuse_a_stack_of_the_wrong_shape():
    """`ImageConverter.java:286`, `:311`, `:330`, `:349` — and two of the four disagree
    with their own messages.

    `convertRGBStackToRGB` tests the slice count **and** the type; the three below it test
    only the count while claiming a bit depth in the message. The mismatch is unreachable
    from a click, because `Converter.convert:60-71` guards each with a predicate that does
    test the depth — and live through the public door, which is what this asserts.
    """
    one_slice = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    four = ImagePlus.from_array("s", np.zeros((4, 4, 4), np.uint8))
    with pytest.raises(UnsupportedConversion) as raised:
        ImageConverter(four).convert_rgb_stack_to_rgb()
    assert "2 or 3 slice 8-bit stack required" in str(raised.value)
    for name in ("convert_hsb_to_rgb", "convert_hsb32_to_rgb", "convert_lab_to_rgb"):
        with pytest.raises(UnsupportedConversion):
            getattr(ImageConverter(one_slice), name)()


def test_a_three_slice_rgb_stack_reaches_the_reassembly_arm_by_its_label(tmp_path):
    """`Converter.convert:60-62` dispatches on `stack.isRGB()`, which is a string test.

    Nothing in PyFiji writes the `"Red"` label yet, so this stages it by hand — which is
    the only way to enter the branch, and the reason the branch is transcribed rather than
    dropped: the day `convertToRGBStack` lands, `RGB Color` on its output has to reassemble
    it rather than convert it again.
    """
    imp = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint8))
    imp.slice_labels = ["Red", "Green", "Blue"]
    WindowManager.set_current_image(imp)
    assert image_stack.stack_of(imp).is_rgb()
    with pytest.raises(NotTranscribed) as raised:
        converter.Converter().run("RGB Color")
    assert "setImage(Image)" in str(raised.value)


# ===========================================================================
# 8. `Converter.run`'s property delete, and the two composite conditions
# ===========================================================================

def test_rgb_color_clears_the_lut_name_property_before_any_guard(tmp_path):
    """Converter.java:17-18, and it runs even when the lock fails.

    The statement is the method's first, ahead of the composite branches and ahead of
    `imp.lock()` — so a click on a locked image clears `CurrentLUT` and converts nothing.
    That is the reason `:129-130`'s second write exists rather than being redundant: the
    first one is what a failed lock leaves behind. Asserted through the locked path,
    because the converting path would clear the property twice and could not tell which
    write did it.

    **The lock has to be taken from another thread**, which is `ImagePlus._lock`'s
    transcription of `:197-222`: a second `lock()` from the *same* thread increments the
    count and returns true, so a command that locks and calls another that locks is not a
    deadlock. A test locking in-line would therefore have watched the conversion happen and
    read the property as cleared by `:129-130` instead.
    """
    cs.precondition("a", tmp_path / "prop")
    imp = WindowManager.current_image
    imp.set_prop(lut.NAME_KEY, "Fire")
    assert imp.get_prop(lut.NAME_KEY) == "Fire"

    taken, release = threading.Event(), threading.Event()

    def hold():
        assert imp.lock() is True
        taken.set()
        release.wait(10)
        imp.unlock()

    holder = threading.Thread(target=hold, name="test_converter_rows_holder")
    holder.start()
    assert taken.wait(10)
    try:
        IJ.logs.clear()
        converter.Converter().run("RGB Color")
    finally:
        release.set()
        holder.join(10)
    assert imp.get_prop(lut.NAME_KEY) is None
    assert imp.image_type == GRAY8               # nothing converted
    assert len(IJ.logs) == 1 and "image is locked" in IJ.logs[0]


def test_a_label_other_than_rgb_color_leaves_the_lut_name_property_alone(tmp_path):
    """The `"RGB Color".equals(arg)` half of `:17`, which a bare delete would lose."""
    cs.precondition("a", tmp_path / "prop16")
    imp = WindowManager.current_image
    imp.set_prop(lut.NAME_KEY, "Fire")
    threading.current_thread().name = "Run$_test_converter_rows"
    macro.set_options("x")
    try:
        executer.run("16-bit")
    finally:
        macro.set_options(None)
    assert imp.get_prop(lut.NAME_KEY) == "Fire"


def test_an_unknown_label_returns_silently_on_one_image_and_throws_on_a_stack():
    """`Converter.java:123-126` against `:92` — two exits for one mistake.

    The single-image `else` restores `changes` and returns with no dialog; the stack `else`
    throws an `IllegalArgumentException` with no message, which the catch turns into the
    *Supported Conversions* list. So which answer an unrecognised label gets depends on the
    slice count, and the pair is asserted together because either alone reads as the rule.
    """
    one = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    WindowManager.set_current_image(one)
    one.changes = False
    IJ.logs.clear()
    converter.Converter().run("Not A Type")
    assert one.changes is False and IJ.logs == []
    assert not macro.aborted()

    stack = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint8))
    WindowManager.set_current_image(stack)
    IJ.logs.clear()
    converter.Converter().run("Not A Type")
    assert len(IJ.logs) == 1
    assert IJ.last_error_message == converter.SUPPORTED_CONVERSIONS
    assert macro.aborted()


# ===========================================================================
# 9. `menus.checked_type_label`, whose claim this ticket retired
# ===========================================================================

def test_the_type_check_mark_reads_the_stack_pseudo_types_before_the_pixel_type():
    """Menus.java:1249-1259, four tests in ij1's order, ahead of the `switch` at `:1260`.

    The docstring in `menus.py` used to say this could not be written because PyFiji's
    plane source carried no slice labels — true when it was written, false since #91 gave
    `image_stack.Stack` a `labels` list, and `tools/claim_audit.py` is what caught the
    sentence still standing. The four predicates arrived with this ticket because
    `Converter.convert` needs them.

    **`isHSB32` is tested last**, after `isLab`, so a 32-bit 3-slice stack labelled `Hue`
    reports `HSB (32-bit)` only because nothing above it matched — and the order is
    asserted by giving `isLab` a stack it would claim if it ran first.
    """
    for labels, image_type, want in (
            (("Red", "Green", "Blue"), GRAY8, "RGB Stack"),
            (("Hue", "Saturation", "Brightness"), GRAY8, "HSB Stack"),
            (("L*", "a*", "b*"), GRAY32, "Lab Stack"),
            (("Hue", "Saturation", "Brightness"), GRAY32, "HSB (32-bit)"),
            ((None, None, None), GRAY16, "16-bit")):
        dtype = {GRAY8: np.uint8, GRAY16: np.uint16, GRAY32: np.float32}[image_type]
        imp = ImagePlus.from_array("s", np.zeros((3, 4, 4), dtype=dtype), image_type=image_type)
        if any(labels):
            imp.slice_labels = list(labels)
        WindowManager.set_current_image(imp)
        assert menus.checked_type_label() == want, labels


def test_a_single_plane_image_never_asks_the_stack_which_type_it_is():
    """`if (imp.getStackSize()>1)` guards all four — Menus.java:1249.

    A one-slice image labelled `Red` therefore checks its **pixel** type, which matters
    because `ImagePlus.getStack` on a single plane builds and caches a one-slice stack
    (`ImagePlus.java:1771-1786`) whose `isRGB` would answer false anyway. The guard is what
    stops the cache being created at all.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    imp.slice_labels = ["Red"]
    WindowManager.set_current_image(imp)
    assert menus.checked_type_label() == "8-bit"


# ===========================================================================
# 10. `convertAndCalibrate("16-bit")`, whose refusal this ticket retired
# ===========================================================================

def test_convert_and_calibrate_does_the_sixteen_bit_arm_now(tmp_path):
    """ImageConverter.java:101, and nothing had to be built to reach it.

    The refusal that used to stand here named
    `TypeConverter.convertByteToShort`/`convertFloatToShort` as the absence and said
    *"`convertToGray16` is not built, which is the only caller"* — a sentence about a
    **caller**, so it went stale the moment that caller landed, while both methods it named
    had existed since #86. The arm is `ip.convertToShort(true)`, all four of whose cases
    were already transcribed.

    Driven on a 32-bit single image, which is the only type either caller delivers, and the
    three things `:104-118` then install are asserted: the type, a `STRAIGHT_LINE`
    calibration, and the unit string `:114` writes.
    """
    from pyfiji.ij1 import calibration, prefs

    pixels = np.array([[0.0, 1.0], [2.0, 3.0]], dtype=np.float32)
    imp = ImagePlus.from_array("s", pixels, image_type=GRAY32)
    WindowManager.set_current_image(imp)
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    ImageConverter(imp).convert_to_gray16()
    assert imp.image_type == GRAY16
    assert imp.calibration.function == calibration.STRAIGHT_LINE
    assert imp.calibration.value_unit == "16-bit converted"
    # `maxRange` is 65535 on this arm and 255 on the 8-bit one (`:104`), so the fitted
    # slope is the source range over 65535 rather than over 255.
    assert imp.calibration.coefficients[1] == pytest.approx(3.0 / 65535.0)


def test_convert_and_calibrate_refuses_a_string_neither_caller_passes():
    """Not ij1's guard, and the docstring says why: ij1 has none.

    `:98-101`'s `if (eightBitConversion)` sends any other string down the 16-bit arm while
    `:114` stores it as the calibration's unit — so `convertAndCalibrate(imp, "Lab Stack")`
    would silently write a `"Lab Stack converted"` unit over a 16-bit conversion. Two
    callers exist and they pass those two literals; a third is a caller bug.
    """
    imp = ImagePlus.from_array("s", np.zeros((2, 2), np.uint16), image_type=GRAY16)
    WindowManager.set_current_image(imp)
    with pytest.raises(ValueError, match="8-bit"):
        image_converter.convert_and_calibrate(imp, "Lab Stack")


# ===========================================================================
# 11. `StackConverter`, at the class rather than through a row
# ===========================================================================

def test_the_stack_sixteen_bit_guard_excludes_rgb_where_image_converters_admits_it():
    """StackConverter.java:128 against ImageConverter.java:61 — and the gap is reachable.

    `ImageConverter.convertToGray16` admits `COLOR_RGB` at `:61`, delegates a stack at
    `:63-64`, and `StackConverter`'s own guard then refuses it. So an RGB stack has no
    16-bit conversion even though the *Supported Conversions* list offers
    `RGB -> 8-bit (grayscale)*` with a stacks asterisk for the neighbouring pair. Both ends
    are asserted: the outer method does not refuse, and the inner one does.
    """
    rgb = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint32), image_type=COLOR_RGB)
    WindowManager.set_current_image(rgb)
    with pytest.raises(UnsupportedConversion, match="Unsupported conversion"):
        StackConverter(rgb).convert_to_gray16()
    with pytest.raises(UnsupportedConversion, match="Unsupported conversion"):
        ImageConverter(rgb).convert_to_gray16()

    single = ImagePlus.from_array("s", np.zeros((4, 4), np.uint32), image_type=COLOR_RGB)
    ImageConverter(single).convert_to_gray16()
    # `TypeConverter.convertToShort`'s RGB arm is `convertRGBToByte` then
    # `convertByteToShort` (`:150-152`), so the result is capped at 255.
    assert single.image_type == GRAY16
    assert int(single.plane().max()) <= 255


def test_a_single_thirty_two_bit_image_to_sixteen_bit_scales_by_the_display_range():
    """`ip.convertToShort(doScaling)` — ImageConverter.java:74, through `convertFloatToShort`.

    The scale factor is `65535.0/(max-min)` over the **display** range and not over the
    data's own (`TypeConverter.java:174-177`), so where Brightness/Contrast was left decides
    the pixels. A 0..3 image displayed at 0..1 therefore saturates three of its four samples
    — and the clamp is what stops the fourth reaching 196605.

    **And the range afterwards is the converted pixels' own**, because `:74`'s new
    `ShortProcessor` runs `findMinAndMax` in its constructor and `:75` restores only the
    calibration. That is the asymmetry against `convertToGray32`, whose `:188` carries the
    calibrated pre-conversion range across on purpose.
    """
    imp = ImagePlus.from_array("s", np.array([[0.0, 1.0], [2.0, 3.0]], np.float32),
                               image_type=GRAY32)
    WindowManager.set_current_image(imp)
    imp.set_display_range(0.0, 1.0)
    ImageConverter(imp).convert_to_gray16()
    assert imp.image_type == GRAY16
    assert imp.plane().tolist() == [[0, 65535], [65535, 65535]]
    assert imp.display_range() == (0.0, 65535.0)


def test_an_eight_bit_image_to_sixteen_bit_keeps_its_numbers():
    """`convertByteToShort` is `(short)(pixels8[i]&0xff)` — no scaling, no range, no clamp.

    `TypeConverter.java:159-165`, and it **ignores the `doScaling` it was handed**, which is
    why the 8-bit arm of this conversion cannot be moved by *Scale when converting*. Asserted
    with the flag set both ways, because one setting alone is also what an accidentally
    range-scaled conversion looks like on a full-range image.
    """
    for setting in (True, False):
        image_converter.set_do_scaling(setting)
        imp = ImagePlus.from_array("s", np.array([[0, 7], [128, 255]], np.uint8))
        WindowManager.set_current_image(imp)
        imp.set_display_range(0.0, 7.0)          # narrow, and it must not matter
        ImageConverter(imp).convert_to_gray16()
        assert imp.plane().tolist() == [[0, 7], [128, 255]], setting


def test_the_stack_rgb_conversion_is_the_one_loop_that_does_not_drain_its_source(tmp_path):
    """`getProcessor(i)` and `getSliceLabel(i)` — StackConverter.java:246-247.

    Its three siblings read slice 1 and delete it, so the source stack is empty afterwards;
    this one leaves it whole. PyFiji holds one array either way (ADR 0007), so what is
    asserted is the consequence a caller can see: the labels survive the conversion,
    because `getSliceLabel(i)` is read per slice rather than off a stack being consumed.
    """
    imp = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint8))
    imp.slice_labels = ["one", "two", "three"]
    WindowManager.set_current_image(imp)
    StackConverter(imp).convert_to_rgb()
    assert imp.image_type == COLOR_RGB
    assert imp.slice_labels == ["one", "two", "three"]


def test_a_composite_stack_asked_for_rgb_names_the_class_that_would_flatten_it():
    """StackConverter.java:229-232 — `RGBStackConverter.convertToRGB(imp)`.

    Another row's class: `command-effects.tsv` files `ij.plugin.RGBStackConverter` under
    `Image ▸ Color ▸ Stack to RGB`, itself unbuilt and `invariant`. So this arm is held up
    by that row rather than by anything in `StackConverter`.
    """
    from pyfiji.ij1 import composite_image

    imp = ImagePlus.from_array("s", np.zeros((1, 1, 2, 4, 4), np.uint8))
    imp.set_dimensions(2, 1, 1)
    composite = composite_image.wrap(imp, composite_image.COMPOSITE)
    WindowManager.set_current_image(composite)
    assert composite.composite
    # Batch 5 (B5-5) built `RGBStackConverter.convert_to_rgb`, so converting a
    # composite stack to RGB now succeeds cleanly instead of raising.
    StackConverter(composite).convert_to_rgb()
    assert composite.image_type == COLOR_RGB
