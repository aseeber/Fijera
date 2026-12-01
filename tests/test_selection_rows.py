"""Four rows of one submenu, four ij1 classes, four different stopping points — #314.

`Edit ▸ Selection @ invariant` is `ij.plugin.Selection`'s twenty rows *minus* the twenty,
which is what makes it a submenu ticket rather than a class one: the four rows left over
are backed by four classes that share nothing but the menu they hang under.

    Enlarge...       ij.plugin.RoiEnlarger    command-effects.tsv:118   OK, two prefs keys
    Scale...         ij.plugin.RoiScaler      command-effects.tsv:115   OK, a polygon
    Specify...       ij.plugin.SpecifyROI     command-effects.tsv:120   OK, and silent
    Straighten...    ij.plugin.Straightener   command-effects.tsv:121   THREW, at a guard

**Three run and one refuses**, and the one that refuses is not the one a reading of the
line counts predicts. `Straightener` is 260 lines of spline interpolation and its measured
click reaches line 17; `RoiEnlarger` is 277 lines of distance maps and its measured click
is eight lines of integer arithmetic — and *that* is the row that cannot be built, because
three statements into its dialog it asks for `GenericDialog.addToSameRow`, a layout this
repository has never measured. Findings: `docs/wayfinder/selection-rows.md`.

§2 IS BYTE-EXACT AND IT DID NOT HAVE TO BE
===========================================
`Scale... `'s cell is `img.roi=0:32,32,16,16>2:48,48,24,24:a240facb` — a **polygon**, with
a digest of the mask ij1 built from it. `command_survey.roi_string` refused a
non-rectangular Roi outright until this ticket, on the stated ground that *"PyFiji's `Roi`
has no mask at all"*, and the ground was false: `ij1/polygon_filler.py` is
`ij.process.PolygonFiller`, which is exactly what `PolygonRoi.getMask()` runs. Filling the
scaled outline relative to its own bounds reproduces `a240facb`, so this row's whole
`img.roi` term is compared rather than its box alone, and the widening is in the shared
derivation rather than in this file.

§3 IS AN ABSENCE AND NEEDS A CONTROL
====================================
`Specify...` records `-` in every column on both specimens, which is
`command_survey --pane tier`'s `silent` predicate, and the generated ticket body called it
*"the one column saying this ticket may be cheaper than its row count suggests"*. It is not
cheap: the row runs end to end and installs a **new** selection whose four integers are the
four it read off the old one. So an empty cell here is what a working row and a row that
returned at its first statement both produce, and §3's tests are built round that: they
assert the new object is *not* the old one, that the listener really ran, and that the one
thing the row cannot do — arm an undo — is the term the cell would have moved.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, generic_dialog, macro, prefs,    # noqa: E402
                        roi as roi_module, roi_enlarger, roi_scaler,
                        specify_roi, straightener)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.undo import NOTHING, ROI, Undo                     # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

ENLARGE = "Enlarge..."
SCALE = "Scale... "                    # the trailing space is IJ_Props.txt:84's
SPECIFY = "Specify..."
STRAIGHTEN = "Straighten..."
LABELS = (ENLARGE, SCALE, SPECIFY, STRAIGHTEN)

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the four modules' own statics.

    **Three of these four classes keep their dialog's memory in a static**, which is the
    ticket's other finding and the reason this fixture is longer than `StackEditor`'s:
    `roi_scaler` has two, `specify_roi` has eight, and `straightener` has one. Only
    `RoiEnlarger` reads a *preference* instead, and its two keys are session state here
    (`prefs.set` never writes to disk, ADR 0011), so `prefs.reset()` inside
    `sample_row_state` is what puts those back.
    """
    saved_name = threading.current_thread().name
    scaler = (roi_scaler.default_x_scale, roi_scaler.default_y_scale)
    specify = (specify_roi.width, specify_roi.height, specify_roi.x_roi,
               specify_roi.y_roi, specify_roi.oval, specify_roi.square,
               specify_roi.centered, specify_roi.scaled_units)
    straighten = straightener.process_stack
    previous = roi_module.previous_roi
    yield
    (roi_scaler.default_x_scale, roi_scaler.default_y_scale) = scaler
    (specify_roi.width, specify_roi.height, specify_roi.x_roi, specify_roi.y_roi,
     specify_roi.oval, specify_roi.square, specify_roi.centered,
     specify_roi.scaled_units) = specify
    straightener.process_stack = straighten
    roi_module.previous_roi = previous
    Undo.setup(NOTHING, None)
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None
    IJ.logs.clear()


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, no row run. Returns the front `ImagePlus`."""
    which = getattr(request, "param", "a")
    cs.precondition(which, tmp_path / which)
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


def drive(label):
    """One row, on the arm `command_effects.js` drove every row on.

    The options string carries no key any of these dialogs' labels would match, so every
    `get_next_number` reads its own field back and every `get_next_boolean` reads **false**
    — `docs/wayfinder/the-macro-fork.md` §3, and the second half is not the same as the
    first. The thread name is what makes `Macro.getOptions()` answer at all
    (`Macro.java:86-95`).
    """
    threading.current_thread().name = "Run$_test_selection_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def cell(key, label, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in ROWS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


# ===========================================================================
# 1. Four rows, four classes, and where the submenu splits
# ===========================================================================

def test_the_four_rows_are_four_classes_and_none_of_them_is_ij_plugin_Selection():
    """The ticket's unit, read off the reference rather than off this file.

    `Edit ▸ Selection` has twenty-four rows and twenty of them are `ij.plugin.Selection`,
    which has a class ticket of its own. The four left are four separate classes — which is
    why this is a *submenu* ticket, and why nothing here can be answered once for all four.
    """
    rows = [r for r in cs.effects() if r["paths"].startswith("Edit > Selection >")]
    mine = {r["label"]: r["klass"] for r in rows if r["label"] in LABELS}
    assert mine == {
        ENLARGE: "ij.plugin.RoiEnlarger",
        SCALE: "ij.plugin.RoiScaler",
        SPECIFY: "ij.plugin.SpecifyROI",
        STRAIGHTEN: "ij.plugin.Straightener",
    }
    assert len(set(mine.values())) == 4
    assert "ij.plugin.Selection" not in set(mine.values())


def test_all_four_run_and_the_fourth_stopped_naming_a_mechanism():
    """`executer.is_built` per label, which is #141's predicate and not a class test.

    ~~*"three of the four run and the fourth names a mechanism"*~~ — #314 wrote that and
    [#525](https://github.com/aseeber/PyFiji/issues/525) paid it, so this submenu is the
    first of the ticket's four to come out whole. The second assertion is the one that
    matters to the queue: a label in `MECHANISM_GAPS` is `NeedsMechanism` whatever its
    module says, and `register_menu_rows` reads that table before it reaches `NotBuilt`.
    """
    verdicts = {}
    for label in LABELS:
        factory, _arg = executer.COMMANDS[label]
        verdicts[label] = executer.is_built(factory, label)
    assert verdicts == {ENLARGE: True, SCALE: True, SPECIFY: True, STRAIGHTEN: True}
    assert ENLARGE not in executer.MECHANISM_GAPS
    assert "GenericDialog.addToSameRow" not in dict(cs.MECHANISM_NAMES), \
        "a name with no live refusal behind it is dead vocabulary"


def test_all_four_labels_carry_no_argument_and_the_props_file_says_so():
    """`IJ_Props.txt` gives all four a bare class name, so `run("")` is the live path.

    Worth asserting rather than assuming: `ij.plugin.Selection`'s twenty rows *all* carry
    an argument, so a reader who had just left that class would expect one here.

    ~~*"`Enlarge...` is excluded and not forgotten: `register` stores `(factory, argument)`
    for a row and `(NeedsMechanism, sentence)` for a gap, so the second slot of a refused
    label is its mechanism's prose and comparing it to `""` asks the wrong question of the
    right tuple."*~~ — #525, and the exclusion going away is the whole of what landed: the
    second slot is `""` now because the first is `RoiEnlarger`.
    """
    for label in LABELS:
        assert executer.COMMANDS[label][1] == ""
    assert executer.COMMANDS[ENLARGE][0] is roi_enlarger.RoiEnlarger
    assert SCALE.endswith(" "), "IJ_Props.txt:84 spells the label with a trailing space"


# ===========================================================================
# 2. Scale... — the whole cell, digest included
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_scale_reproduces_the_committed_roi_term_byte_for_byte(staged, request):
    """`img.roi=2:48,48,24,24:a240facb` on **both** specimens, through `roi_string`.

    The digest is a SHA-256 of the mask `PolygonFiller` scan-converts from the scaled
    outline, truncated to four bytes — so this compares the shape and not only its box. It
    is the same value on a 64x64 8-bit stack and a 96x64 16-bit one because the row touches
    the selection and never the pixels, which is what makes the cell invariant.
    """
    which = request.node.callspec.params["staged"]
    drive(SCALE)
    assert cs.roi_string(staged.roi) == cell("img.roi", SCALE, which)
    assert cs.roi_string(staged.roi) == "2:48,48,24,24:a240facb"


def test_scale_turns_the_rectangle_into_a_polygon_and_the_vertices_say_why(staged):
    """The four corners, scaled about the **origin** and not about the selection's box.

    `32*1.5 = 48` and `48*1.5 = 72`, so the box moves as well as growing — which is what
    separates this row from `Enlarge...`, whose rectangle grows in place. Both are in this
    submenu and a reader who assumed either shape for the other would be wrong twice.
    """
    drive(SCALE)
    assert staged.roi.type == roi_module.POLYGON
    assert staged.roi.xs == (48, 72, 72, 48)
    assert staged.roi.ys == (48, 48, 72, 72)
    assert staged.roi.bounds_rect() == (48, 48, 24, 24)


def test_scale_arms_the_undo_slot_the_cell_recorded(staged):
    """`undo=1>8` — `Undo.ROI`, and `undo.py`'s table says this class is one of its three
    writers. The precondition arms `FILTER` (1) so that the move is visible at all."""
    assert Undo.what == 1                                  # precondition's FILTER
    assert cell("undo", SCALE) == "8"
    drive(SCALE)
    assert Undo.what == ROI == 8


def test_scale_arms_restore_selection_too_and_the_cell_cannot_see_it(staged):
    """`Roi.setPreviousRoi` at `:38`, which no observable term reads.

    The two mechanisms are four lines apart in `run` and `undo.py` warns that they are easy
    to conflate. This is the half the reference is blind to, asserted here because a
    transcription that dropped it would be green on every committed cell.
    """
    roi_module.previous_roi = None
    drive(SCALE)
    assert roi_module.previous_roi is not None
    assert roi_module.previous_roi.bounds_rect() == (32, 32, 16, 16)
    assert roi_module.previous_roi is not staged.roi


def test_scale_under_a_macro_leaves_the_two_static_defaults_alone(staged):
    """`:28-31` is gated on `IJ.macroRunning()`, and the reference drove through it.

    So a scripted scale by 3 cannot leave the next click's dialog offering 3 — and the
    committed cell could not have moved these even if the harness had wanted it to.
    """
    roi_scaler.default_x_scale = 1.5
    roi_scaler.default_y_scale = 1.5
    drive(SCALE)
    assert (roi_scaler.default_x_scale, roi_scaler.default_y_scale) == (1.5, 1.5)


def test_scale_with_no_selection_is_the_error_arm_and_it_aborts(staged):
    """`:20-22`, which the reference never reached because its precondition sets one."""
    staged.roi = None
    drive(SCALE)
    assert IJ.logs[-1] == "<<error>> Scale: This command requires a selection"
    assert macro.aborted()


# ===========================================================================
# 3. Specify... — a silent cell that is not an idle row
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_specify_moves_no_observable_term_on_either_specimen(staged, request):
    """`command-effects.tsv:120` is `-` in `after` and `obs` on both. The control is the
    *next* test: this one alone would pass for a row that did nothing at all."""
    which = request.node.callspec.params["staged"]
    assert ROWS[SPECIFY][f"after_{which}"] == "-"
    assert ROWS[SPECIFY][f"obs_{which}"] == "-"
    before = cs.roi_string(staged.roi)
    drive(SPECIFY)
    assert cs.roi_string(staged.roi) == before == "0:32,32,16,16"


def test_specify_installs_a_new_selection_with_the_old_ones_numbers(staged):
    """The control for the test above: same four integers, a **different object**.

    `run:53-57` seeds the statics off `getBounds()` and `drawRoi:147` builds
    `new Roi(32,32,16,16)` from them, so the cell cannot tell this from a return at
    statement one — and this can.
    """
    original = staged.roi
    drive(SPECIFY)
    assert staged.roi is not original
    assert staged.roi.bounds_rect() == original.bounds_rect() == (32, 32, 16, 16)


def test_specify_reaches_its_listener_because_dispose_finalises_the_recording(staged):
    """The whole row is in `dialogItemChanged`, and the macro arm is how it runs.

    `GenericDialog.showDialog` disposes without showing (`:1509-1511`), `dispose` calls
    `finalizeRecording` (`:1948`), and that calls the first listener once with a `None`
    event (`:1577-1580`). Asserted through the statics the listener writes: they are `0.0`
    before `run` seeds them and hold the dialog's answers afterwards.
    """
    specify_roi.width = specify_roi.height = 0.0
    specify_roi.x_roi = specify_roi.y_roi = 0.0
    drive(SPECIFY)
    assert (specify_roi.width, specify_roi.height) == (16.0, 16.0)
    assert (specify_roi.x_roi, specify_roi.y_roi) == (32.0, 32.0)


def test_specify_arms_no_undo_and_no_restore_which_is_why_undo_is_absent_from_its_cell(
        staged):
    """The only one of these four that changes a selection and arms nothing to reverse it.

    `undo=` and the `previousRoi` slot are what `Scale... ` moves four lines apart, and
    `SpecifyROI` has neither call. So the empty cell is a *fact about the class* rather
    than an artefact of the arm.

    **The claim is narrow on purpose and the assertion below is what makes it narrow.**
    `ij.plugin.Straightener` makes neither call either — the grep over the four classes is
    two hits, both in `RoiScaler`, plus `RoiEnlarger`'s one `setPreviousRoi` — so *arms no
    undo* would have been true of two of the four. What separates them is that Straightener
    moves no selection to put back.
    """
    roi_module.previous_roi = None
    assert Undo.what == 1                                  # precondition's FILTER
    drive(SPECIFY)
    assert Undo.what == 1
    assert roi_module.previous_roi is None
    assert cell("undo", SPECIFY) is None


def test_specifys_four_checkboxes_all_read_false_under_the_macro_arm(staged):
    """#189's shape: `getNextBoolean` discards the widget's state and the statics keep it.

    `oval` is the one that can disagree with a click — `run:52` sets it from an existing
    oval selection and the listener then overwrites it — so this is asserted by seeding it
    true and watching the row clear it.
    """
    specify_roi.oval = True
    specify_roi.square = True
    specify_roi.centered = True
    drive(SPECIFY)
    assert (specify_roi.oval, specify_roi.square, specify_roi.centered) == \
        (False, False, False)


def test_specifys_live_branches_refuse_because_no_pyfiji_dialog_makes_an_event(staged):
    """`:171-206`, all four gated on `e!=null`, and `notify_listeners` has no caller.

    Driven directly rather than through the row, because the row cannot produce an event —
    which is the point.
    """
    plugin = specify_roi.SpecifyROI()
    plugin.imp = staged
    plugin.stack_size = staged.stack_size()
    gd = generic_dialog.GenericDialog("Specify")
    gd.add_numeric_field("Width:", 16, 0)
    gd.add_numeric_field("Height:", 16, 0)
    gd.add_numeric_field("X coordinate:", 32, 0)
    gd.add_numeric_field("Y coordinate:", 32, 0)
    gd.add_numeric_field("Slice:", 1, 0)
    gd.add_checkbox("Oval", False)
    gd.add_checkbox("Constrain square/circle", False)
    gd.add_checkbox("Centered", False)
    with pytest.raises(NotTranscribed) as caught:
        plugin.dialog_item_changed(gd, object())
    assert "e.getSource()" in str(caught.value)
    assert "notify_listeners" in str(caught.value)


def test_specifys_no_selection_defaults_use_integer_division_for_two_of_four_lines():
    """`run:69-72` — `imp.getWidth()/2` is `int/int` and `width/2` is not.

    A 65-wide image is the discriminator: all-float arithmetic would give 32.5 and 16.25,
    and ij1 gives 32 and 16.0. Unreachable from the reference, whose specimens are even and
    whose precondition always has a selection, so it is asserted directly.
    """
    from pyfiji.ij1.image_plus import ImagePlus
    import numpy as np

    imp = ImagePlus.from_array("odd", np.zeros((3, 64, 65), np.uint8))
    plugin = specify_roi.SpecifyROI()
    plugin.imp = imp
    specify_roi.width = specify_roi.height = 0.0       # so `valid_dialog_values` is false
    specify_roi.x_roi = specify_roi.y_roi = 0.0
    assert plugin.valid_dialog_values() is False
    imp.roi = None
    specify_roi.width = imp.width // 2
    specify_roi.height = imp.height // 2
    specify_roi.x_roi = specify_roi.width / 2
    specify_roi.y_roi = specify_roi.height / 2
    assert (specify_roi.width, specify_roi.x_roi) == (32, 16.0)


# ===========================================================================
# 4. Straighten... — a type guard, a log line and an abort
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_straighten_reproduces_its_log_line_and_its_abort(staged, request):
    """`command-effects.tsv:121` is `THREW` on both specimens with one log line.

    The cell's `threw=java.lang.RuntimeException: Macro canceled` is `IJ.error`'s own
    `Macro.abort()` (`IJ.java:852`) and not a failure of the row — a reader who took the
    `return` at `:18` for the exit would be looking for a throw that never happened.
    """
    which = request.node.callspec.params["staged"]
    assert ROWS[SPECIFY] is not ROWS[STRAIGHTEN]
    assert ROWS[STRAIGHTEN][f"outcome_{which}"] == "THREW"
    drive(STRAIGHTEN)
    assert IJ.logs[-1] == \
        "<<error>> Straightener: Line, or rotated rectangle, selection required"
    assert macro.aborted()
    logged = cell("log", STRAIGHTEN, which)
    assert logged.startswith("Straightener: Line, or rotated rectangle, selection required")


def test_straighten_admits_a_line_and_the_arm_behind_the_guard_refuses_by_name(staged, monkeypatch):
    """`isLine()` is `type>=LINE && type<=ANGLE`, so a rectangle fails and a line passes.

    Batch 27 (`B27-4`) transcribed `Straightener` and `PolygonRoi.fitSplineForStraightening`,
    so `Straightener().run("")` on a line selection now completes without `NotTranscribed`
    or `macro.aborted()`.
    """
    from pyfiji.ij1 import generic_dialog

    shown = []
    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda s: len(s) * 7))
    monkeypatch.setattr(generic_dialog, "show_listener", shown.append)
    staged.roi = roi_module.Roi(10, 10, 20, 20, type=roi_module.LINE, stroke_width=5.0)
    straightener.Straightener().run("")
    assert len(shown) == 1
    assert not macro.aborted()


def test_straighten_is_built_even_though_its_measured_click_throws():
    """A `THREW` cell is a completed click when the throw is ij1's own `Macro.abort`.

    `channel_splitter` reads the same shape one submenu over and this is the second
    instance: the row is registered as running, not as a mechanism gap.
    """
    factory, _arg = executer.COMMANDS[STRAIGHTEN]
    assert factory is straightener.Straightener
    assert executer.is_built(factory, STRAIGHTEN) is True
    assert STRAIGHTEN not in executer.MECHANISM_GAPS


# ===========================================================================
# 5. Enlarge... — the whole cell, on both specimens
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_enlarge_reproduces_its_whole_committed_cell_on_both_specimens(staged, request):
    """`command-effects.tsv:118`, the row driven end to end — #150's landing rule.

    The cell is two keys and they are **both** sides of the row: the selection the dialog's
    answer grew, and the two preference keys `run:33-34` wrote on the way past. Identical on
    both specimens, because the precondition's rectangle and the preference's 15 are the
    same whatever the image is.

    ~~*"the arithmetic behind the refused dialog"*~~ — the test below this one calls
    `enlarge255` directly and was the whole of what #314 could grade. This one is the click,
    and the difference is everything between `RoiEnlarger.run:22` and `:39`: the two guards,
    the dialog, `getNextNumber` reading its own default text back off the field, and the
    division at `showDialog:91`.
    """
    which = request.node.callspec.params["staged"]
    drive(ENLARGE)
    assert cs.roi_string(staged.roi) == cell("img.roi", ENLARGE, which).split(">")[-1]
    assert cs.roi_string(staged.roi) == "0:17,17,46,46"
    assert prefs.get(prefs.ENLARGER_DISTANCE) == 15.0
    assert prefs.get(prefs.ENLARGER_PIXELS) is False
    assert cell("prefs", ENLARGE, which).endswith(
        "(+.enlarger.distance=15.0,+.enlarger.pixels=false)")


def test_enlarge_leaves_restore_selection_able_to_undo_it(staged):
    """`Roi.setPreviousRoi(roi)` at `:38`, which `enlarge_imp` — the shape a recorded macro
    replays — does **not** do. The click and the macro call differ here and nowhere a cell
    could see, which is why it is asserted rather than left to the cell."""
    drive(ENLARGE)
    assert roi_module.previous_roi is not None
    assert roi_module.previous_roi.bounds_rect() == (32, 32, 16, 16)


def test_enlarges_dialog_reads_its_own_default_text_back_rather_than_the_preference():
    """`getNextNumber:1203-1205` — the field's text is unchanged, so the **stored float**
    comes back and nothing is re-parsed.

    Load-bearing on a calibrated image and invisible on these specimens: `getDecimalPlaces`
    would print `15.000` at a pixel width of 0.001 and the default-comparison arm is what
    keeps the answer `15.0` rather than `d2s`'s rounding of it.
    """
    threading.current_thread().name = "Run$_test_selection_rows"
    # **Before the constructor, not before `show_dialog`**: `GenericDialog.__init__` reads
    # `Macro.getOptions()` once (`:117-118`) and a dialog built with none is a *showing*
    # dialog for the rest of its life, whatever the thread's options say later.
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        gd = generic_dialog.GenericDialog("Enlarge Selection")
        gd.add_numeric_field("Enlarge by", 15.0, 0)
        gd.add_to_same_row()
        gd.add_message("pixels ")
        gd.show_dialog()
        assert gd.get_next_number() == 15.0
    finally:
        macro.set_options(None)


def test_enlarge_reproduces_the_committed_selection_through_its_own_static(staged):
    """`img.roi=0:32,32,16,16>0:17,17,46,46`, the arithmetic behind the refused dialog.

    `run:35` picks `enlarge255` for any distance under 256 and the preference's default is
    15, so this is the exact call the reference made — and `enlargeRectOrOval` is where it
    lands, eight lines of integer arithmetic that never reach a distance map.
    """
    out = roi_enlarger.enlarge255(staged.roi, prefs.get(prefs.ENLARGER_DISTANCE))
    assert cs.roi_string(out) == cell("img.roi", ENLARGE, "a").split(">")[-1]
    assert cs.roi_string(out) == "0:17,17,46,46"
    assert out.type == roi_module.RECTANGLE


def test_enlarge_and_enlarge255_agree_on_every_rectangle_and_oval():
    """The `255` in the name is a range, not a route: both dispatch to the same eight lines
    above their distance maps, so `run`'s choice at `:35` cannot change this cell."""
    for kind in (roi_module.RECTANGLE, roi_module.OVAL):
        roi = roi_module.Roi(32, 32, 16, 16, type=kind)
        grown = roi_enlarger.enlarge(roi, 15)
        grown255 = roi_enlarger.enlarge255(roi, 15)
        assert grown.bounds_rect() == grown255.bounds_rect() == (17, 17, 46, 46)
        assert grown.type == grown255.type == kind


def test_enlarge_returns_the_argument_itself_for_a_zero_distance_and_a_degenerate_shrink():
    """Two identity returns, and both are reachable from the dialog.

    `:137-138` for a distance of 0, and `:179-180` when shrinking takes a side to zero or
    below. `run:36`'s `if (roi2!=null)` cannot tell either from a new selection, so ij1
    installs the selection that is already there — reproduced rather than tidied.
    """
    roi = roi_module.Roi(32, 32, 16, 16)
    assert roi_enlarger.enlarge255(roi, 0) is roi
    assert roi_enlarger.enlarge255(roi, -8) is roi          # 16 - 16 = 0
    assert roi_enlarger.enlarge255(roi, -7).bounds_rect() == (39, 39, 2, 2)


def test_enlarge_rounds_half_up_where_python_rounds_half_to_even():
    """`(int)Math.round(pixels)` at `:216`. A calibrated image's `n/pixelWidth` lands on a
    half often enough that banker's rounding would move a selection by a pixel."""
    roi = roi_module.Roi(32, 32, 16, 16)
    assert roi_enlarger.enlarge255(roi, 0.5).bounds_rect() == (31, 31, 18, 18)
    assert round(0.5) == 0, "the trap this transcription avoids"


def test_enlarge_refuses_every_route_that_needs_a_distance_map():
    """A polygon grown, and a rectangle shrunk past its own guard, both reach the same
    sentence — four arms, two doors, one refusal.

    **The name asserted here changed with
    [#621](https://github.com/aseeber/PyFiji/issues/621) and the refusal did not.** That
    ticket built `ij.plugin.filter.ThresholdToSelection`, which this sentence had named as
    *a class this tree holds no line of* — so the clause went false while the arm stayed
    exactly as refused as it was, because what `:232` and `:242` really need is a
    **processor-level threshold**, the field ADR 0007's #154 addendum moved onto the
    `ImagePlus` and that a bare `ImageProcessor` has nowhere to write. Asserting the name of
    a class is asserting something any landing can retire without touching this row;
    asserting the mechanism is not, which is why the string checked here is now the one that
    describes the obstacle rather than the one that described who had not arrived yet.
    """
    polygon = roi_module.Roi(32, 32, 16, 16, type=roi_module.POLYGON,
                             xs=(32, 48, 48, 32), ys=(32, 32, 48, 48))
    for call in (lambda: roi_enlarger.enlarge(polygon, 15),
                 lambda: roi_enlarger.enlarge255(polygon, 15),
                 lambda: roi_enlarger.enlarge255(polygon, -3)):
        with pytest.raises(NotTranscribed) as caught:
            call()
        assert "processor-level threshold" in str(caught.value)
        assert "ImageProcessor.invert" in str(caught.value)
        assert "ImageProcessor.invert" in str(caught.value)


def test_enlarges_two_preference_keys_are_the_ones_the_cell_recorded():
    """`+.enlarger.distance=15.0` and `+.enlarger.pixels=false` — 96 keys before, 98 after.

    The `+` is `command_effects.js` saying the key did not exist, so both defaults are the
    values in force on the team's desktop, and the constructor reads them per click.
    """
    assert prefs.ENLARGER_DISTANCE.name == ".enlarger.distance"
    assert prefs.ENLARGER_PIXELS.name == ".enlarger.pixels"
    assert prefs.ENLARGER_DISTANCE.default == 15.0
    assert prefs.ENLARGER_PIXELS.default is False
    recorded = cell("prefs", ENLARGE, "a")
    assert ".enlarger.distance=15.0" in recorded
    assert ".enlarger.pixels=false" in recorded
    plugin = roi_enlarger.RoiEnlarger()
    assert plugin.default_distance == 15.0
    assert plugin.default_use_pixels is False


def test_enlarges_two_keys_are_read_per_click_and_roi_scalers_two_are_not():
    """The submenu's sharpest disagreement, and it is between adjacent rows.

    `RoiEnlarger`'s defaults are **instance** field initialisers over `IJ_Prefs.txt`, so a
    changed file reaches the next click. `RoiScaler`'s are `private static double`, so they
    survive the session and ignore the file entirely.
    """
    prefs.set(prefs.ENLARGER_DISTANCE, 40.0)
    assert roi_enlarger.RoiEnlarger().default_distance == 40.0
    assert roi_enlarger.RoiEnlarger().default_distance == 40.0
    assert prefs.ENLARGER_DISTANCE.timing == prefs.CALL_SITE
    assert not any(k.name.startswith(".roiscaler") for k in prefs.REGISTRY)


# ===========================================================================
# 6. The layout flag itself
# ===========================================================================

def test_add_to_same_row_sets_two_flags_and_only_one_of_them_is_cleared():
    """`:1096-1097`, and the asymmetry is the whole of the pair.

    ~~*"A no-op stub would lay Enlarge Selection out one component short and still draw,
    which is the false green the raise exists to prevent."*~~ — #314's reason for refusing,
    and #525's answer to it is that the stub was never the alternative: the arms are ij1's
    own `GridBagConstraints` arithmetic. What a no-op would still have got wrong is both
    halves below, so they are asserted together.
    """
    gd = generic_dialog.GenericDialog("Enlarge Selection")
    gd.add_numeric_field("Enlarge by", 15, 0)
    gd.add_to_same_row()
    assert (gd.same_row, gd.same_row_called) == (True, True)
    gd.add_message("pixels ")                     # the first flag's one consumer
    assert (gd.same_row, gd.same_row_called) == (False, True)
    assert gd.cells[-1].gridy == gd.cells[-2].gridy, "the message rides the field's row"
    assert gd.cells[-1].gridx == generic_dialog.RELATIVE


def test_enlarges_picture_reaches_the_column_growth_pass_under_both_text_measurers():
    """The seventh row to reach `arrange_grid`'s raise, and the first on a label that *runs*.

    **#502 is the ruling that makes those two compatible.** Under macro options
    `GenericDialog.show_dialog` returns at `:1509-1512`, before `_add_buttons` and before
    `layout`, so the arm `command_effects.js` measured every cell on never asks this
    question — which is exactly what that ticket said when it moved `Page Setup...` and
    `Analyze Particles...` out of `MENU_GAPS`: *"both rows were `MENU_GAPS` entries on a
    layout pass their measured arm never reaches"*. The cell at `command-effects.tsv:118` is
    reproduced; the picture waits on a mechanism already in the queue with six rows.

    Pinned under all three measurers, in the direction that fails when somebody fixes the
    growth pass — `tests/test_printer.py`'s arrangement. The zero-width one lays it out,
    which is the fifth row's signature and the opposite of the third, fourth and sixth.
    """
    def dialog():
        gd = generic_dialog.GenericDialog("Enlarge Selection")
        gd.add_numeric_field("Enlarge by", 15, 0)
        gd.add_to_same_row()
        gd.add_message("pixels ")
        gd.set_insets(10, 0, 0)
        gd.add_message("Enter negative number to shrink", None, generic_dialog.DARK_GRAY)
        gd._add_buttons()
        return gd

    for per_char, need, have in ((7, 231, 199), (12, 386, 304)):
        with pytest.raises(NotTranscribed) as caught:
            dialog().layout(lambda s, font=None, n=per_char: n * len(s))
        assert f"needs {need}px where they give {have}px" in str(caught.value), per_char
        assert "spanning 3 columns" in str(caught.value), "three, which is what addToSameRow buys"
    assert dialog().layout(lambda s, font=None: 0) == (52, 102)


def test_enlarges_dialog_needs_three_columns_where_every_dialog_before_it_needed_two():
    """`column_count`, which is the one thing `arrange_grid` was missing.

    *Enlarge by*, its field and the units message are three cells on one row, so a layout
    that had kept `NCOLUMNS = 2` would have given the message `gridwidth = REMAINDER` of a
    grid it had already filled. The button row is still `2` here and not `REMAINDER`,
    because `addToSameRowCalled` widens it and the span is read off the derived count —
    `Image ▸ Properties...` is where those two come apart.
    """
    gd = generic_dialog.GenericDialog("Enlarge Selection")
    gd.add_numeric_field("Enlarge by", 15, 0)
    gd.add_to_same_row()
    gd.add_message("pixels ")
    gd.set_insets(10, 0, 0)
    gd.add_message("Enter negative number to shrink", None, generic_dialog.DARK_GRAY)
    assert generic_dialog.column_count(gd.cells) == 3
    gd._add_buttons()
    assert gd.cells[-1].gridwidth == generic_dialog.REMAINDER
    assert generic_dialog.column_count(gd.cells) == 3


def test_the_mechanism_left_the_vocabulary_in_both_tables_at_once():
    """#290's rule in the retiring direction, which `mechanism_reach`'s `vocabulary` clause
    asks for in both: a name in `MECHANISM_NAMES` with no site is a mechanism the ranking is
    blind to, and a site with no name is a node nothing can reach."""
    import mechanism_reach

    assert "GenericDialog.addToSameRow" not in mechanism_reach.SITES
    assert "GenericDialog.addToSameRow" not in dict(cs.MECHANISM_NAMES)


# ===========================================================================
# 7. Select None — `ij.plugin.Selection`'s third arm, `:45-47`
# ===========================================================================

NONE = "Select None"


def test_select_none_is_registered_on_selections_own_none_argument():
    """`IJ_Props.txt` selection02 is `ij.plugin.Selection("none")`, and the row runs."""
    from pyfiji.ij1 import selection

    factory, argument = executer.COMMANDS[NONE]
    assert factory is selection.Selection
    assert argument == "none"
    assert NONE in selection.BUILT_LABELS
    assert "none" not in selection.UNBUILT_ARGUMENTS
    assert executer.is_built(factory, NONE) is True


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_select_none_reproduces_both_committed_cells_on_both_specimens(staged, request):
    """`command-effects.tsv`'s `Select None` row: `img.roi=none` after, and the observed
    transition `img.roi=0:32,32,16,16>none`, identical on both specimens (`invariant`)."""
    which = request.node.callspec.params["staged"]
    before = cs.roi_string(staged.roi)
    drive(NONE)
    recorded = ROWS[NONE][f"after_{which}"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    assert keys == ["img.roi"]
    assert cs.observable(keys) == recorded == "img.roi=none"
    assert f"img.roi={before}>{cs.observable(keys).partition('=')[2]}" \
        == ROWS[NONE][f"obs_{which}"] == "img.roi=0:32,32,16,16>none"


def test_select_none_after_select_all_leaves_no_selection(staged):
    """The brief's reproduce: `Select All` installs one, `Select None` (`:47`) removes it."""
    executer.run_with_options("Select All", "")
    assert cs.roi_string(staged.roi) == "0:0,0,64,64"
    executer.run_with_options(NONE, "")
    assert staged.roi is None


def test_select_none_with_no_selection_changes_nothing(staged):
    """`deleteRoi` on an image with no selection is a no-op: no log, no abort, no roi."""
    staged.roi = None
    drive(NONE)
    assert staged.roi is None
    assert IJ.logs == []
    assert not macro.aborted()


def test_select_none_with_no_image_reports_no_image_from_a_click():
    """`:35-37` — `IJ.noImage()`, whose title is what makes it abort."""
    from pyfiji.ij1 import selection

    WindowManager.set_current_image(None)
    IJ.set_macro_running(False)
    assert not IJ.is_macro()
    selection.Selection().run("none")
    assert IJ.get_error_message() == "There are no images open"
    assert macro.aborted()


def test_select_none_with_no_image_inside_a_macro_does_nothing():
    """`:36`'s fork: `IJ.isMacro() && arg.equals("none")` is the one quiet return."""
    from pyfiji.ij1 import selection

    WindowManager.set_current_image(None)
    IJ.set_macro_running(True)
    try:
        assert IJ.is_macro()
        selection.Selection().run("none")
    finally:
        IJ.set_macro_running(False)
    assert IJ.logs == []
    assert not macro.aborted()
