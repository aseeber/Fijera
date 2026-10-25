"""`Analyze ▸ Set Scale...`, `GenericDialog.addPanel`, and the thing a panel really carries.

[#553](https://github.com/aseeber/PyFiji/issues/553). The mechanism `GenericDialog.addPanel`
gated four labels; this file is the one of the four that landed, plus the seam that decided
the other three.

    Set Scale...        ij.plugin.filter.ScaleDialog   command-effects.tsv:354   OK, silent
    Convert...          ij.plugin.BatchConverter       -> ij.io.DirectoryChooser
    Macro...            ij.plugin.BatchProcessor       -> ij.io.DirectoryChooser
    Virtual Stack...    ij.plugin.BatchProcessor       -> ij.io.DirectoryChooser

THE FINDING, IN ONE SENTENCE
============================
`addPanel` is nine statements of `GridBagConstraints` (`GenericDialog.java:1043-1054`) and
was never what any of the four was waiting on. Six of the nine classes that call it hand it
a `java.awt.Panel` of `Button`s, and every one of the six attaches a listener to each button
in the statement after its constructor, so what a caller hands the dialog is a picture
**plus a method of its own** — and the four labels split on
whether that method has a door in this port. `ScaleDialog`'s writes four of its own dialog's
fields; the three batch buttons open a folder chooser. `generic_dialog.Cell.action` is the
seam and `generic_dialog.new_button` is the constructor that will not build a button without
one, which is what keeps the three refusals from becoming buttons that draw and do nothing.

WHAT "RUNS" MEANS HERE, SAID OUT LOUD
=====================================
The row runs on the arm every committed cell was measured on and **not** in a window. Its
message cell overflows `arrange_grid`'s column-growth pass under all four of this tree's
measurers, so a user who clicks the row still gets a `NotTranscribed` — naming a pass
[#502](https://github.com/aseeber/PyFiji/issues/502) took out of the mechanism queue because
`GenericDialog.showDialog` returns before `pack()` under macro options. `Edit ▸ Selection ▸
Enlarge...` is the precedent and §5 is where both halves are asserted together, because a
file that asserted only one of them would be making a claim this ticket did not earn.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (batch_converter, batch_processor,          # noqa: E402
                        executer, generic_dialog, macro, scale_dialog)
from pyfiji.ij1.calibration import Calibration                     # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

LABEL = "Set Scale..."

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state` plus the thread name `drive` writes.

    This class keeps **no** static of its own — the five values its dialog opens with are
    read off the image and the selection every time (`run:25-61`) — which is why this fixture
    is three lines where `tests/test_selection_rows.py`'s is thirty. That is a fact about
    `ScaleDialog` worth leaving visible rather than a convenience.
    """
    saved_name = threading.current_thread().name
    yield
    threading.current_thread().name = saved_name
    macro.set_options(None)
    macro.reset_abort()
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


def drive(options="pyfiji-suppresses-the-dialog"):
    """The row, on the arm `command_effects.js` drove every row on.

    `tests/test_selection_rows.py`'s helper, with the options string a parameter because §4
    needs the other kind: the default names no key any of this dialog's labels match, so
    every `getNextNumber` reads its own field back, and §4 passes real keys to show that the
    same code path calibrates.
    """
    threading.current_thread().name = "Run$_test_scale_dialog"
    macro.set_options(options)
    try:
        executer.run(LABEL)
    finally:
        macro.set_options(None)


def per_char(n):
    """A measurer of `n` px a character — `tests/test_selection_rows.py`'s idiom."""
    return lambda s, font=None: n * len(s)


def dialog(measure):
    """`ScaleDialog.run:66-76` on ADR 0014's precondition, as a function.

    The five seeds are the ones `run` computes for a 64x64 uncalibrated image carrying a
    16x16 rectangle: `measured` 16.0 at `get_decimal_places(16.0) == 0` places, `known` 0.0,
    `aspectRatio` 1.0 at one place, `unit` `"pixel"`, and `global1` false. Written out rather
    than driven because §5 needs the dialog object and `show_dialog` disposes it.
    """
    sd = scale_dialog.ScaleDialog()
    gd = scale_dialog.SetScaleDialog("Set Scale", scale_dialog.NO_SCALE, "16.00",
                                     measure=measure)
    gd.add_numeric_field("Distance in pixels:", 16.0, 0, 8, None)      # :67
    gd.add_numeric_field("Known distance:", 0.0, 2, 8, None)           # :68
    gd.add_numeric_field("Pixel aspect ratio:", 1.0, 1, 8, None)       # :69
    gd.add_string_field("Unit of length:", "pixel")                    # :70
    gd.add_panel(sd.make_button_panel(gd), generic_dialog.EAST, (5, 0, 0, 0))   # :71
    gd.set_insets(0, 30, 0)                                            # :72
    gd.add_checkbox("Global", False)                                   # :73
    gd.set_insets(10, 0, 0)                                            # :74
    gd.add_message(scale_dialog.SCALE_PLACEHOLDER)                     # :75
    gd.add_help(scale_dialog.URL2 + "/docs/menus/analyze.html#scale")  # :76
    gd._add_buttons()
    return gd


# ===========================================================================
# 1. The row, and the registry
# ===========================================================================

def test_the_row_runs_and_names_no_mechanism():
    """#150's landing rule, from the registry rather than from a drive.

    `MENU_GAPS` is gone from `ij1/scale_dialog.py` and `MENU_ROWS`/`MENU_COMMAND` are the
    two lines that replaced it — the swap `roi_enlarger.py`'s own comment predicted for
    itself and this module's made no prediction about.
    """
    factory, argument = executer.COMMANDS[LABEL]
    assert factory is scale_dialog.ScaleDialog
    assert argument == ""
    assert executer.is_built(factory, LABEL) is True
    assert LABEL not in executer.MECHANISM_GAPS
    assert not hasattr(scale_dialog, "MENU_GAPS")


def test_the_mechanism_left_the_vocabulary_and_the_site_table_together():
    """#290's rule in the retiring direction, which `mechanism_reach`'s `vocabulary` clause
    asks for in both: a name in `MECHANISM_NAMES` with no site is a mechanism the ranking is
    blind to, and a site with no name is a node nothing can reach."""
    import mechanism_reach

    assert "GenericDialog.addPanel" not in mechanism_reach.SITES
    assert "GenericDialog.addPanel" not in dict(cs.MECHANISM_NAMES)


def test_the_other_three_labels_re_filed_and_then_two_of_them_ran():
    """Every label the mechanism gated, accounted for — the ticket's second criterion, and
    the three labels followed for one more ticket than #553 could.

    ~~*"The entry goes 1 -> 4, which makes three of `Process ▸ Batch`'s four rows one
    mechanism"*~~ — [#561](https://github.com/aseeber/PyFiji/issues/561) built
    `ij.io.DirectoryChooser` and the entry is gone: `Convert...` runs beside `Measure...`,
    and `Macro... ` and `Virtual Stack...` moved on again to
    `GenericDialog.addTextAreas`. So all four of `addPanel`'s re-filed labels have now left
    the name they were re-filed onto, two by running and two by re-filing a second time, and
    **not one of them ever refused on `addPanel` again**.

    **And they moved a third time with
    [#562](https://github.com/aseeber/PyFiji/issues/562)**, onto `ij.macro.Interpreter` —
    which is `batch_processor`'s **own** sentence, in that module since #340 and
    unreachable until `addButtons` became the wall. So the two labels `addPanel` re-filed
    have been re-filed twice more without either row moving a statement, and the mechanism
    they end on is the one their module declared before any of the three names existed.
    Four labels, three re-filings, two rows that run, and a queue entry that was right the
    first time.

    Derived from the live refusal table rather than listed, which is why this assertion could
    be rewritten rather than deleted — three times now.

    **A fourth, at [#605](https://github.com/aseeber/PyFiji/issues/605), and this one
    empties it.** All four of `addPanel`'s re-filed labels run. So the entry was paid,
    re-filed three times, and outlived by every row it ever held — and the last of the
    three names it handed them off to failed in a way the first two did not:
    `ij.io.DirectoryChooser` and `GenericDialog.addTextAreas` were each the wrong
    *absence*, and `ij.macro.Interpreter` was the right absence in the wrong *position*,
    one guard behind a click rather than in front of it.
    """
    live = cs.live_refusals()
    assert LABEL not in live
    assert "Convert..." not in live
    for label in ("Macro... ", "Virtual Stack..."):
        assert label not in live, label
    named = {label: cs.mechanism_named(s) for label, s in live.items()}
    assert "ij.io.DirectoryChooser" not in set(named.values())
    assert "GenericDialog.addPanel" not in set(named.values())


def test_a_button_cell_still_may_not_be_built_without_its_listener():
    """The rule that kept the three honest: a `Button` cell carries its listener, so a
    caller whose listener has no door may not build the button.

    ~~*"`new_button` is the guard and this is the only place in the tree that can fire
    it"*~~ — still true of the guard, and the two modules that used to demonstrate it by
    **refusing** now demonstrate it by **passing**:
    [#561](https://github.com/aseeber/PyFiji/issues/561) gave both listeners a door, so
    `add_panels` builds four buttons and four fields instead of raising. The constructor's
    own `ValueError` is what is asserted, because that is the part that did not move.
    """
    with pytest.raises(ValueError) as caught:
        generic_dialog.new_button("Input...", None)
    assert "Cell.action" in str(caught.value)
    for module in (batch_converter.BatchConverter(), batch_processor.BatchProcessor()):
        gd = generic_dialog.GenericDialog("x")
        module.add_panels(gd)
        buttons = [child for cell in gd.cells for child in cell.children
                   if child.kind == "Button"]
        assert buttons and all(b.action is not None for b in buttons)


# ===========================================================================
# 2. addPanel, both overloads
# ===========================================================================

def test_add_panel_writes_the_five_constraints_ij1_writes():
    """`:1044-1053` — `gridx`, `gridy`, `gridwidth`, `anchor`, `insets`, in that order.

    `gridwidth` is the literal **2** and not `REMAINDER`, which is the one place this method
    differs from `addTextAreas` and `addMessage`. The two spellings agree at two columns and
    nowhere else, so the assertion is on the field rather than on a laid-out box.
    """
    gd = generic_dialog.GenericDialog("x")
    gd.add_numeric_field("n", 1, 0)
    panel = generic_dialog.new_panel([], align=generic_dialog.CENTER)
    assert gd.add_panel(panel, generic_dialog.EAST, (5, 0, 0, 0)) is panel
    assert (panel.gridx, panel.gridy) == (0, 1)
    assert panel.gridwidth == 2
    assert panel.anchor == generic_dialog.EAST
    assert panel.insets == (5, 0, 0, 0)


def test_the_one_argument_overload_defaults_to_west_and_five_at_the_top():
    """`:1036-1038`, and its insets are evaluated **in the caller's frame**.

    So `getInsets(5,0,0,0)` sees `customInsets` as the caller left it — which is live at
    exactly one site in ij1, `Convolver.showDialog:80-83`, where `setInsets(5,20,0)` is
    consumed by `addTextAreas` one line earlier and this call finds the flag already clear.
    Both arms are asserted because only the second is reachable from any row today.
    """
    gd = generic_dialog.GenericDialog("x")
    plain = gd.add_panel(generic_dialog.new_panel([]))
    assert plain.anchor == generic_dialog.WEST
    assert plain.insets == (5, 0, 0, 0)

    gd.set_insets(7, 20, 3)
    custom = gd.add_panel(generic_dialog.new_panel([]))
    # `getInsets(int,int,int,int)` returns the three custom values with **right forced to 0**
    # (`GenericDialog.java:1152-1158`), which is why every custom-inset row ends `,0`.
    assert custom.insets == (7, 20, 3, 0)


def test_the_same_row_arm_takes_relative_and_inherits_the_previous_insets():
    """`:1044-1046` — the arm no caller in ij1's tree reaches.

    It is written because its two statements are not a reordering of the other arm's three:
    it leaves `gridy` alone **and** inherits `c.insets` through the one-argument overload, so
    a reader who transcribed only the live arm would have had to re-derive that the
    inheritance and the row are one decision.
    """
    gd = generic_dialog.GenericDialog("x")
    gd.add_numeric_field("n", 1, 0)
    inherited = gd._insets_now
    gd.add_to_same_row()
    panel = gd.add_panel(generic_dialog.new_panel([]))
    assert panel.gridx == generic_dialog.RELATIVE
    # The field's own row, not a new one — `add_numeric_field` took `_gridy` from -1 to 0
    # and this arm is the one that does **not** increment it.
    assert panel.gridy == 0
    assert panel.insets == inherited
    assert gd.same_row is False


def test_there_is_no_overload_between_the_two():
    """ij1 has `addPanel(Panel)` and `addPanel(Panel,int,Insets)` and nothing else, so a
    caller supplying one of the two extra arguments is asking this method to guess the
    other. A `TypeError` rather than a quiet default, which is what a guess would be."""
    gd = generic_dialog.GenericDialog("x")
    with pytest.raises(TypeError):
        gd.add_panel(generic_dialog.new_panel([]), generic_dialog.EAST)


# ===========================================================================
# 3. The panel itself — makeButtonPanel's geometry
# ===========================================================================

def test_the_unscale_panel_is_its_button_because_the_hgap_is_zero():
    """`ScaleDialog.java:125` is `FlowLayout(CENTER, 0, 0)` — the odd one out among ij1's
    nine `Button` panels, the seven other explicit ones gapping by five.

    Graded against the one measurement this repository already has for a `FlowLayout` panel
    rather than against a new number: #37 measured the OK+Cancel row at **111** px for a
    43 px OK and a 53 px Cancel, which is `sum(widths) + hgap*(n+1)` with the gap at both
    ends. One child at `hgap=0` therefore makes the panel exactly the button, and at
    `hgap=5` exactly ten wider — the same two gaps, isolated.
    """
    m = per_char(7)
    button = generic_dialog.button_size(scale_dialog.UNSCALE_LABEL, m)
    assert button == (161, 23)                       # 21 chars * 7 + PEER_TEXT_PAD
    panel = scale_dialog.ScaleDialog().make_button_panel(
        scale_dialog.SetScaleDialog("Set Scale", "", "", measure=m))
    assert (panel.hgap, panel.vgap, panel.align) == (0, 0, generic_dialog.CENTER)
    assert panel.preferred_size(m) == button
    assert generic_dialog.panel_size([button], 5) == (button[0] + 10, button[1])


def test_the_button_carries_the_dialogs_own_listener_and_the_dialog_keeps_it():
    """`:126-127` — `gd.unscaleButton = new Button(...)` then `addActionListener(gd)`.

    Two statements of ij1 and one expression here, which is `_unscale_cell`'s whole reason:
    `new_button` will not build a button without an action, so the assignment into the
    dialog and the binding cannot come apart even by accident.
    """
    gd = scale_dialog.SetScaleDialog("Set Scale", "", "", measure=per_char(7))
    assert gd.unscale_button is None
    panel = scale_dialog.ScaleDialog().make_button_panel(gd)
    assert panel.children == [gd.unscale_button]
    assert gd.unscale_button.text == scale_dialog.UNSCALE_LABEL
    assert gd.unscale_button.action == gd.action_performed


# ===========================================================================
# 4. The subclass — setup, the button, and the field the two share
# ===========================================================================

def test_setup_runs_after_the_layout_and_writes_the_padded_label():
    """`showDialog:1564` — `pack()`, then `setup()`, then `setVisible`.

    Asserted on a dialog that **can** be laid out, because the one dialog in ij1 that
    overrides the hook cannot (§5). The order is what makes ij1's nineteen spaces a width
    reservation rather than a typo: by the time `setup` writes, the geometry is fixed.
    """
    order = []
    gd = generic_dialog.GenericDialog("x", per_char(7))
    # A label wide enough that the button row fits inside the two columns it spans — the
    # column-growth raise is `Set Scale...`'s subject (§5) and would be noise here.
    gd.add_numeric_field("A label wide enough:", 1, 0)
    gd.setup = lambda: order.append(("setup", gd.client_size))
    real_layout = gd.layout
    gd.layout = lambda *a, **k: (order.append("layout"), real_layout(*a, **k))[1]
    generic_dialog.show_listener = lambda d: order.append("show")
    gd.show_dialog()
    assert [o if isinstance(o, str) else o[0] for o in order] == ["layout", "setup", "show"]
    # `setup` sees a laid-out dialog, which is the whole point of where the call sits.
    assert order[1][1] is not None


def test_the_padding_is_nineteen_spaces_and_the_label_is_the_last_message():
    """`:148-149`, counted off the shipped source rather than described.

    `theLabel` is `GenericDialog`'s own field — the component the *last* `addMessage` made —
    and the cast at `:206` is ij1 asserting this dialog's last message is a one-line `Label`.
    """
    gd = dialog(per_char(7))
    assert gd.the_label.text == scale_dialog.SCALE_PLACEHOLDER
    gd.setup()
    assert gd.the_label.text == "Scale: " + scale_dialog.NO_SCALE + " " * 19
    assert gd.initial_scale.endswith(" " * 19)


def test_the_unscale_button_writes_four_fields_and_restores_two_decimals():
    """`actionPerformed:185-190`, and the divergence `seed_from_roi` recorded in #301.

    `length` is the **pre-dialog** reading of the selection, formatted to two decimals at
    `run:46`, where the field itself was seeded at `get_decimal_places(measured)` places. So
    on a 16-pixel rectangle the field opens `16` and this button puts `16.00` in it. That was
    a divergence no click could reach until #553; it is reachable now.
    """
    gd = dialog(per_char(7))
    assert gd.number_field[0].text == "16"
    assert gd.scale_changed is False
    gd.action_performed()
    assert gd.number_field[0].text == "16.00"
    assert gd.number_field[1].text == "0.00"
    assert gd.number_field[2].text == "1.0"
    assert gd.string_field[0].text == "pixel"
    assert gd.the_label.text == "Scale: " + scale_dialog.NO_SCALE
    assert gd.scale_changed is True


def test_the_flag_the_button_sets_is_not_the_flag_apply_scale_reads():
    """The declared divergence, asserted so it cannot be quietly paid.

    ij1's `:98` is `if (gd.scaleChanged || IJ.macroRunning())`. PyFiji has one of the two
    writers — this button — and not the other, because no dialog here delivers a text event.
    `apply_scale` therefore takes the arm unconditionally: a faithful test would mean that
    typing a known distance and pressing OK calibrated nothing, which is the gesture the
    dialog exists for.
    """
    cal = Calibration()
    assert scale_dialog.apply_scale(cal, 16.0, 4.0, 1.0, "mm") is True
    assert cal.pixel_width == 0.25          # with scale_changed never set by anybody


# ===========================================================================
# 5. The click arm, the macro arm, and the committed cell
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_committed_cell_is_a_fixed_point_on_both_specimens(staged, request):
    """`command-effects.tsv:354` — `OK` with `after=-` and `obs=-`, 10 ms on both.

    `--pane tier`'s `silent` predicate, and on this row it is **the arithmetic returning what
    it was given** rather than a click that stopped early: the specimens are uncalibrated, so
    `known` is 0.0, `:92`'s unscale arm writes 1.0/1.0/1.0 and `"pixel"`, and `:109`'s
    `!cal.equals(calOrig)` is false because every field already held that value.

    The module docstring has had that trace since #301 and nothing could execute it. This is
    the execution.
    """
    which = request.node.callspec.params["staged"]
    assert ROWS[LABEL][f"after_{which}"] == "-"
    before = staged.calibration.copy()
    changes = staged.changes
    drive()
    assert staged.calibration.equals(before)
    assert staged.calibration.get_unit() == "pixel"
    assert staged.changes is changes
    assert IJ.logs == []


def test_the_macro_arm_calibrates_which_is_what_the_silent_cell_cannot_show(staged):
    """The same statements with an options string that names the dialog's keys.

    An empty cell is what a working row and a row that returned at its first statement both
    produce — `tests/test_selection_rows.py` §3's reading — so the control is a drive whose
    answers are *not* the defaults. `known/measured` is 4/16, and `:100`'s guard gives an
    unscaled stack the new width as its depth.
    """
    drive("distance=16 known=4 unit=mm")
    cal = staged.calibration
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.25, 0.25, 0.25)
    assert cal.get_unit() == "mm"
    assert staged.changes is True


def test_the_calibrated_arm_reaches_a_statement_no_test_had_ever_executed(staged):
    """`:60` was `IJ.d2s` and `IJ` is not imported in `ij1/scale_dialog.py`.

    A live `NameError` written at #301 and invisible for 252 tickets, because the statement
    is inside `if (isCalibrated)`, both of ADR 0014's specimens are uncalibrated, and the row
    refused eleven lines further down. The general shape is worth the test: **a refusal below
    an untaken branch hides a NameError in it**, since neither the suite nor the reference
    ever reaches the line.

    The seed this exercises is the one a calibrated image gets: `known = measured*pixelWidth`
    and the readout `IJ.d2s(measured/known, digits)+" pixels/"+unit`.
    """
    staged.calibration.pixel_width = 0.5
    staged.calibration.pixel_height = 0.5
    staged.calibration.set_unit("mm")
    drive("distance=16 known=8 unit=mm")
    assert staged.calibration.pixel_width == 0.5
    assert IJ.logs == []


def test_ticking_global_raises_rather_than_writing_a_static_nothing_reads(staged):
    """`:113`'s `imp.setGlobalCalibration(global2?cal:null)`, and the two statements with it.

    `ij1/image_properties.py:730` has had exactly this shape since #525 — same checkbox, same
    three statements, same raise on the true arm — and this row is the second of ij1's three
    writers. The false arm is `setGlobalCalibration(null)`, which is faithfully nothing in a
    runtime with no global calibration to clear, so the committed cell above never meets it.
    """
    with pytest.raises(NotTranscribed) as caught:
        drive("distance=16 known=4 unit=mm global")
    assert "setGlobalCalibration" in str(caught.value)


def test_the_picture_reaches_the_column_growth_pass_under_every_measurer(app):
    """The eighth dialog to reach `arrange_grid`'s raise, and the first to overflow on two
    different **cells** depending on the measuring stick.

    Under the three text measurers it is the 38-character message spanning two columns the
    fields make narrower; under the zero-width one it is the *Global* checkbox behind
    `setInsets(0, 30, 0)`'s left inset. #502 is the ruling that makes *this* and *the row
    runs* compatible: under macro options `show_dialog` returns at `:1509-1512`, before
    `_add_buttons` and before `layout`, so the arm every committed cell was measured on never
    asks the question.

    Pinned in the direction that fails when somebody fixes the growth pass, which is
    `tests/test_printer.py`'s arrangement.
    """
    from pyfiji.ui import generic_dialog as gdui

    for measure, need, have, kind in ((per_char(7), 280, 227, "Label"),
                                      (per_char(12), 470, 362, "Label"),
                                      (gdui.measurer(), 227, 194, "Label"),
                                      (per_char(0), 49, 38, "Checkbox")):
        with pytest.raises(NotTranscribed) as caught:
            dialog(measure).layout()
        assert f"a {kind} spanning 2 columns needs {need}px where they give {have}px" \
            in str(caught.value)


# ===========================================================================
# 6. The ui/ seam — a caller's listener on a Qt button
# ===========================================================================

def test_a_caller_action_folds_the_widgets_in_and_pushes_them_back_out(app):
    """`ui/generic_dialog.Ij1Dialog._caller_action` — read back, call, write back.

    ij1's listener reads and writes the dialog's `TextField`s directly, because in AWT the
    widget *is* the field object; here the `Cell` is the field object and the widget is a
    copy, so the copy has to be folded in before and pushed out after. Both halves matter and
    they fail differently: without the read-back a listener that leaves a field alone loses
    what the user typed into it, and without the write-back nothing the listener wrote
    appears.

    Driven on a two-field dialog rather than on `Set Scale...`, because that one cannot be
    laid out (§5) and `Ij1Dialog.__init__` needs a client size.
    """
    from PySide6.QtWidgets import QLineEdit
    from pyfiji.ui import generic_dialog as gdui

    gd = generic_dialog.GenericDialog("Seam", gdui.measurer())
    # Labels wide enough that the button row fits the two columns it spans; `Set Scale...`'s
    # own dialog does not and that is §5's subject rather than this one's.
    gd.add_numeric_field("Kept by the listener:", 1, 0)
    gd.add_numeric_field("Written by the listener:", 2, 0)

    def listener():
        gd.number_field[1].text = "99"

    gd.add_panel(generic_dialog.new_panel([generic_dialog.new_button("Go", listener)]),
                 generic_dialog.WEST, (5, 0, 0, 0))
    gd._add_buttons()
    gd.layout()
    dlg = gdui.Ij1Dialog(gd)
    fields = [w for w in dlg.findChildren(QLineEdit)]
    assert len(fields) == 2
    fields[0].setText("7")                       # what the user typed and nothing rewrites
    button = next(b for b in dlg.findChildren(type(dlg._ok)) if b.text() == "Go")
    button.click()
    assert fields[0].text() == "7"               # the read-back kept it
    assert fields[1].text() == "99"              # the write-back pushed the listener's
    assert gd.number_field[0].text == "7"
    dlg.deleteLater()
