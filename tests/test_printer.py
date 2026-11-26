"""One class, two rows, two new mechanism names — #308.

`ij.plugin.filter.Printer` is 154 lines and neither of its rows had a name in the vocabulary
before this ticket, because nothing else in ij1 reaches either mechanism from a backlog row:
`File ▸ Page Setup...` stops at `GenericDialog.enableYesNoCancel` and `File ▸ Print...` at
`java.awt.print.PrinterJob`, the second being the only thing `java.awt.print` is named by in
the whole pinned tree.

WHAT IS ASSERTED HERE THAT NO CELL COULD SAY
============================================

  * **`Page Setup...` refuses in two places, and which one it gets depends on whether an
    image is open.** Both are reachable from `printer.page_setup` and both are asserted. The
    row is filed under the first because the effect reference measured both specimens with an
    image open — read off `command-effects.tsv` rather than off the module.
  * **Paying `enableYesNoCancel` will not make the row work, and would make the geometry
    worse.** The dialog cannot be laid out under either measurer that measures text, and the
    three-button row the widget would add is 149 px against the dialog's 107 px of columns
    where PyFiji's two-button row is 111. That is the mechanism queue's third recorded false
    promise and the only one of the three proved by a second arm of the row itself.
  * **This is the first of the five rows reaching `arrange_grid`'s raise whose dialog a
    zero-width measurer lays out.** The other four are asserted here too, against their own
    modules, because the claim is about the population and not about this row.
  * ~~**Nothing is written by either arm**, where ij1's measured arm moved `center`.~~
    **The macro arm writes all seven and the click arm writes none**, since
    [#502](https://github.com/aseeber/PyFiji/issues/502): the `_refuse` that stood on `:48`
    was on the `enableYesNoCancel` #378 built, and `showDialog` under macro options returns
    at `:1509-1512` before `pack()`, so the layout the sentence named is a wall in front of a
    click and never in front of the cell. Asserted against
    `options-census.pristine.a.tsv`'s reading of the seven private statics rather than
    against a sentence -- which is how the divergence was visible to begin with.
  * **The `Print` button on `Page Setup...`'s dialog is the other row**, which is why this
    class's two mechanisms are one call apart on an arm nobody measured. Read out of ij1's
    source, sliced rather than retyped.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import threading

import numpy as np
import pytest

from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, fft, fonts, generic_dialog,      # noqa: E402
                        macro, overlay_commands, printer, profiler,
                        roi as roi_module, roi_defaults_dialog)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY8, GRAY16,       # noqa: E402
                                   GRAY32, ImagePlus)
from pyfiji.ij1.generic_dialog import GenericDialog                # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.ui import printer_qt                                   # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "filter" / "Printer.java").read_text(encoding="utf-8")
GD_JAVA = (IJ1 / "gui" / "GenericDialog.java").read_text(encoding="utf-8")

#: `pageSetup`'s body alone, sliced rather than retyped for `test_fft.RUN_BODY`'s reason: an
#: upgrade that moves a statement fails here instead of leaving a stale sentence behind.
PAGE_SETUP_BODY = JAVA.split("void pageSetup() {")[1].split("\n\t}")[0]

#: `print(ImagePlus)`'s body, same slice and same reason.
PRINT_BODY = JAVA.split("void print(ImagePlus imp) {")[1].split("\n\t}")[0]

#: `enableYesNoCancel(String,String)`'s body, out of `GenericDialog.java` — the three
#: statements the mechanism is, so *"it is not only a button"* is a reading of ij1's source.
ENABLE_BODY = GD_JAVA.split(
    "public void enableYesNoCancel(String yesLabel, String noLabel) {")[1].split("\n\t}")[0]

#: The two backlog paths #308 owns, off the issue body's own marker. Written out rather than
#: re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = ("File > Page Setup...", "File > Print...")


def crude(text):
    """7 px per character — `test_fft.crude`, for its reason."""
    return 7 * len(text)


def real(text):
    """ij1's own measured advances at `Dialog 12`, which is the font a `GenericDialog` has
    (`generic_dialog.DIALOG_FONT_SIZE`). The closest thing to the geometry a click would get
    without a toolkit installed."""
    return fonts.java_string_bounds_width(text, 12)


def zero(_text):
    """0 px for every string. `test_fft.test_the_refusal_does_not_depend_on_the_measurer`'s
    stand-in — and **the one this ticket's row survives**, which is the finding."""
    return 0


MEASURERS = (("real", real), ("crude", crude), ("zero", zero))

#: The measurers under which `page_setup_dialog` refuses, and the one under which it does not.
#: Kept as data so the parametrisations below cannot drift apart from the module docstring.
REFUSING_MEASURERS = (("real", real), ("crude", crude))


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's seven statics.

    `printer.reset()` is not ij1's, and it matters for `fft.reset()`'s reason: they are
    session statics a dialog writes, so a test that reached a write would hand the next one a
    configured session. ~~None of them can be written today~~ -- since #502 the measured arm
    writes all seven, so this fixture stopped being a precaution against an impossible write
    and became the thing that keeps one test's answers out of the next.
    """
    yield
    IJ.logs.clear()
    IJ.set_macro_running(False)
    printer.reset()
    printer.FONT_SIZE = 12
    printer.print_listener = None
    printer_qt._parent = None
    generic_dialog.measurer = None
    generic_dialog.show_listener = None


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`.

    Both specimens carry `roi=32,32,16,16` and an open image, which is the whole reason this
    fixture is here: it is the state the reference measured, and it is the state that reaches
    `enableYesNoCancel`.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


# ---------------------------------------------------------------------------
# 1. Two rows, two mechanisms, and both are new vocabulary
# ---------------------------------------------------------------------------

def test_this_class_owns_both_rows_and_neither_answers_notbuilt():
    """**The ticket, at the level the survey can see it.**

    Counted off the inventory rather than off `MENU_GAPS`, so the class's own declaration
    cannot be the thing that decides how many rows it has. Both rows now live in
    `MENU_ROWS` and `BUILT_LABELS`: `Page Setup...` (#502) and `Print...` (#651, Ruling R5).
    """
    ours = {r["label"] for r in cs.leaves()
            if r["klass"] == "ij.plugin.filter.Printer"}
    assert len(ours) == 2, "the inventory's own count of this class's rows"
    assert ours == set(printer.MENU_GAPS) | set(printer.MENU_ROWS) == set(printer.LABELS)
    assert printer.MENU_ROWS == {"Page Setup...": "setup", "Print...": "print"}
    assert printer.MENU_COMMAND is printer.Printer
    assert printer.BUILT_LABELS == ("Page Setup...", "Print...")
    assert printer.MENU_GAPS == {}


def test_both_paths_are_still_on_fijis_menu_bar():
    """The two paths the ticket names, against the committed inventory.

    A refusal is only an answer to a row that exists. If either of these leaves the menu the
    ticket's subject has changed and this file should not quietly keep passing.
    """
    paths = {row["paths"] for row in cs.effects()
             if row["klass"] == "ij.plugin.filter.Printer"}
    assert paths == set(OWNED_PATHS)


def test_neither_row_leaves_a_mechanism_gap():
    """Both `Page Setup...` (#502) and `Print...` (#651, Ruling R5) have left `MENU_GAPS`."""
    assert printer.MENU_GAPS == {}


def test_all_three_printer_mechanisms_have_left_live_refusals():
    """#308 declared two names here; #378 retired `GenericDialog.enableYesNoCancel`, #502
    retired `GridBagLayout's column-growth pass` on `Page Setup...`, and #651 (Ruling R5)
    retired `java.awt.print.PrinterJob` on `Print...`. Neither row is in `live_refusals()`.
    """
    by_mechanism = {}
    for row, sentence in cs.live_refusals().items():
        by_mechanism.setdefault(cs.mechanism_named(sentence), []).append(row)
    assert "GenericDialog.enableYesNoCancel" not in by_mechanism, "retired by #378"
    assert "GridBagLayout's column-growth pass" not in by_mechanism, "retired by #502"
    assert "java.awt.print.PrinterJob" not in by_mechanism, "retired by #651"
    assert "Page Setup..." not in cs.live_refusals(), "the row runs"
    assert "Print..." not in cs.live_refusals(), "the row runs"
    assert None not in by_mechanism, "every live refusal names a declared mechanism"


def test_no_other_ij1_class_names_java_awt_print():
    """Why `java.awt.print.PrinterJob` could not have been declared by an earlier ticket.

    `docs/wayfinder/the-scope-floor.md` §2's grep, re-run over the pinned tree rather than
    quoted from the document — that document ran it beside three other patterns and reported
    the union, so the count it prints is not this one.
    """
    hits = sorted(p.relative_to(IJ1).as_posix() for p in IJ1.rglob("*.java")
                  if "java.awt.print" in p.read_text(encoding="utf-8", errors="replace")
                  or "PrinterJob" in p.read_text(encoding="utf-8", errors="replace"))
    assert hits == ["plugin/filter/Printer.java"]


def test_enable_yes_no_cancel_has_one_caller_in_the_population():
    """The other half of the same question, and its answer is a *count* rather than one file.

    `enableYesNoCancel(String,String)` is called from five files outside `GenericDialog`
    itself and only one of them backs a row in this map's population. Asserted as the file set
    so that a reading of *"nothing else uses it"* — which is false — cannot creep in.
    """
    callers = sorted(p.relative_to(IJ1).as_posix() for p in IJ1.rglob("*.java")
                     if "enableYesNoCancel(" in p.read_text(encoding="utf-8", errors="replace")
                     and p.name != "GenericDialog.java")
    assert callers == ["gui/PlotDialog.java", "macro/Functions.java",
                       "plugin/ScaleBar.java", "plugin/filter/Printer.java",
                       "plugin/frame/Commands.java"]


# ---------------------------------------------------------------------------
# 2. The finding: the dialog cannot be laid out, and the zero measurer lays it out
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,measure", REFUSING_MEASURERS)
@pytest.mark.parametrize("is_roi", (False, True))
def test_the_dialog_refuses_on_the_column_growth_pass_under_both_text_measurers(
        name, measure, is_roi):
    """**Paying `enableYesNoCancel` does not make this row work**, and this is the measurement.

    `:39-46` are seven widget statements and `ij1/generic_dialog.py` builds every one of them.
    Laying the result out raises. Both `is_roi` arms, because `:43-44` adds a sixth checkbox
    when the image carries an area selection and the finding must not depend on which of the
    two dialogs ij1 builds.
    """
    gd = printer.page_setup_dialog(is_roi)
    gd._add_buttons()
    with pytest.raises(NotTranscribed, match="column-growth") as raised:
        gd.layout(measure)
    assert "spanning 2 columns" in str(raised.value)


@pytest.mark.parametrize("is_roi", (False, True))
def test_a_zero_width_measurer_lays_this_dialog_out(is_roi):
    """**The finding that separates this row from the other four**, and it is a *packing*.

    `test_fft`, `test_profiler` and `test_roi_defaults` each assert their dialog refuses under
    a measurer that says every string is zero pixels wide, and each calls that
    measurer-independence. This one packs: 52 px of columns, and the height is the only thing
    the sixth checkbox moves.

    So the claim those three files share is a claim about four dialogs and not about the
    raise. `test_the_other_four_rows_still_refuse_under_the_zero_measurer` below is the other
    half — without it this test would read as the raise having been fixed.
    """
    gd = printer.page_setup_dialog(is_roi)
    gd._add_buttons()
    assert gd.layout(zero) == (52, 222 if is_roi else 199)


def test_the_other_four_rows_still_refuse_under_the_zero_measurer():
    """The population `arrange_grid`'s docstring enumerates, asked the same question.

    Built here from each module's own seam rather than copied, so a dialog that gains a
    labelled field somewhere else fails this instead of quietly making the superlative above
    false. `Add Selection...`' dialog has no seam of its own — it is inline in
    `_remove_existing_dialog`, which shows it — so its three statements are repeated with the
    citation, which is the one place this file spells a dialog ij1 owns.
    """
    others = {}

    gd = GenericDialog("No Selection")                     # OverlayCommands.java:108
    gd.add_message("\"Overlay>Add\" requires a selection.")  # :109
    gd.set_insets(15, 40, 0)                                # :110
    gd.add_checkbox("Remove existing overlay", False)       # :111
    others["Add Selection..."] = gd

    ff = fft.FFT()
    generic_dialog.measurer = lambda: zero
    generic_dialog.show_listener = lambda _gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        ff.show_dialog()

    others["Plots..."] = profiler.plot_defaults_dialog()[0]
    result = roi_defaults_dialog.roi_defaults_dialog()
    others["Roi Defaults..."] = result[0] if isinstance(result, tuple) else result

    for label, dialog in others.items():
        dialog._add_buttons()
        with pytest.raises(NotTranscribed, match="column-growth"):
            dialog.layout(zero)


def test_the_two_columns_come_from_the_one_numeric_field_and_nothing_else():
    """Why the checkboxes overflow: what gives this dialog its width is `Scale:` and a
    one-column field.

    `addNumericField("Scale:", scaling, 0, 3, "%")` asks for three columns and
    `GenericDialog.java:184`'s Windows branch takes two off, so the field is one column wide
    and its `%` panel is the whole of column 1. Pinned as the two numbers rather than as the
    verdict, which is `tests/test_roi_defaults.py`'s rule — a fix that widens either column is
    then a red test with a readable diff.
    """
    gd = printer.page_setup_dialog(False)
    singles = [c for c in gd.cells if c.gridwidth == 1]
    assert len(singles) == 2, "one label/field pair and no other single-column cell"
    label, panel = singles
    assert label.text == "Scale:" and label.gridx == 0
    assert (round(label.preferred_size(real)[0]), round(panel.preferred_size(real)[0])) \
        == (48, 59)


def test_center_on_page_is_the_first_cell_over_the_line_on_ij1s_own_advances():
    """The margin, on the only font PyFiji can draw: 124 px wanted, 107 px given.

    Each input pinned rather than the difference, for `test_roi_defaults`' reason — a
    seventeen-pixel overflow that came out of a checkbox 17 px narrower and a column 17 px
    wider would read identically here otherwise.
    """
    gd = printer.page_setup_dialog(False)
    boxes = {c.text: c for c in gd.cells if c.kind == "Checkbox"}
    # Each checkbox carries `addCheckbox`'s own 20 px left inset (`GenericDialog.java:534`),
    # which is a fifth of the width the two columns give and is therefore load-bearing here
    # rather than cosmetic. Pinned beside the advance so a change to either is readable.
    assert all(c.insets[1] == 20 for c in boxes.values())
    assert boxes["Center on page"].preferred_size(real)[0] == 104
    assert boxes["Center on page"].preferred_size(real)[0] + 20 == 124
    assert boxes["Draw border"].preferred_size(real)[0] + 20 == 107, (
        "the widest that still fits, exactly -- so 'Center on page' is the first over")
    with pytest.raises(NotTranscribed, match=r"needs 124\.0px where they give 107\.0px"):
        gd.layout(real)


def test_which_cell_overflows_moves_with_the_measurer_and_one_of_them_is_the_button_row():
    """Under the crude measurer the first overflow is `Draw border`, by a single pixel.

    The same shape `test_profiler` records for `Plots...` — the overflowing cell moves with
    the font — and here it moves by one pixel, which is #302's margin arriving on a second
    dialog and on a *different* measurer.
    """
    gd = printer.page_setup_dialog(False)
    gd._add_buttons()
    with pytest.raises(NotTranscribed, match=r"needs 116px where they give 115px"):
        gd.layout(crude)


def test_the_button_row_is_over_the_line_too_and_ij1s_own_is_worse():
    """**The cell `arrange_grid`'s struck-through sentence chose as the example.**

    That sentence read *"Nothing measured reaches that — the button panel is 111 px inside a
    226 px span"*. Here the same 111 px panel is inside 107, and ij1's own panel for this row
    is wider still: `enableYesNoCancel(" OK ", "Print")` relabels OK from `"  OK  "` to
    `" OK "` and adds a `Print` button, which is 37 + 39 + 53 px and two `BUTTON_HGAP` gaps.

    So the widget the row waits on would take the overflow from 4 px to 42. Asserted as the
    four numbers, because that is the sentence in `ij1/printer.py`'s docstring and in
    `arrange_grid`'s, and a sentence carrying a number needs something that can tell it from
    being wrong.
    """
    assert generic_dialog.button_panel_size(
        [generic_dialog.OK_LABEL, generic_dialog.CANCEL_LABEL], real)[0] == 111
    assert generic_dialog.button_panel_size([" OK ", "Print", "Cancel"], real)[0] == 149

    gd = printer.page_setup_dialog(False)
    gd._add_buttons()
    panel = gd.cells[-1]
    assert panel.kind == "Panel" and panel.gridwidth == 2
    assert panel.preferred_size(real)[0] == 111


def test_enable_yes_no_cancel_is_not_only_a_button():
    """ij1's three statements, read out of `GenericDialog.java` rather than described.

    The docstring claim this file rests on — *relabels OK **and** adds a button* — is why the
    three-button row above is 149 px and not 111 + 39 + 5. `ij1/generic_dialog._add_buttons`
    has carried *the No button* as a named absence since #37; the absence is the method.
    """
    assert "okay.setLabel(yesLabel);" in ENABLE_BODY
    assert "no = new Button(noLabel);" in ENABLE_BODY
    # **Both lines asserted absence until #378**: `enable_yes_no_cancel` did not exist and
    # `_add_buttons`' docstring carried *the No button* as a named absence.
    # `ij.plugin.ScaleBar` builds a three-button dialog whenever it already drew a bar, so the
    # method landed with that row — and the position `_add_buttons` predicted for the button,
    # between OK and Cancel, is where it went. That prediction is what the third line checks.
    assert hasattr(GenericDialog, "enable_yes_no_cancel")
    assert "enableYesNoCancel" in generic_dialog.GenericDialog._add_buttons.__doc__
    made = GenericDialog("t")
    made.enable_yes_no_cancel(" OK ", "Print")
    assert [b.text for b in made._add_buttons().children] == [" OK ", "Print", "Cancel"]


# ---------------------------------------------------------------------------
# 3. `Page Setup...`: two arms, and the reference measured the one with an image
# ---------------------------------------------------------------------------

def test_both_measured_cells_carry_an_image_so_both_reach_the_widget():
    """**Why the row is filed under `enableYesNoCancel` and not under the layout.**

    Read off the effect reference, which is what makes this a reading of the measurement
    rather than of the source: `:47`'s test is `imp!=null`, and both specimens' preconditions
    carry one.
    """
    row = next(r for r in cs.effects() if r["label"] == "Page Setup...")
    assert row["pre_a"].startswith("img=") and row["pre_b"].startswith("img=")
    assert row["outcome_a"] == row["outcome_b"] == "OK"
    assert "roi=32,32,16,16" in row["pre_a"] and "roi=32,32,16,16" in row["pre_b"]
    # And the cell itself is **empty** -- `5` and `4` in that row are milliseconds, not keys.
    # Asserted because it is easy to read the timing column as a count, and because the whole
    # of section 2 of `docs/wayfinder/printer-rows.md` rests on this row having no observable
    # a watched key could carry.
    assert (row["obs_a"], row["after_a"], row["obs_b"], row["after_b"]) == ("-", "-", "-", "-")


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_measured_arm_runs_to_the_end_and_writes_the_seven_statics(staged):
    """#150's landing rule for this row, and the whole of
    [#502](https://github.com/aseeber/PyFiji/issues/502)'s claim about it in one test.

    Driven through `executer.run` with the options string `tools/command_effects.js` uses
    (`:517`), which is the door the reference went through. `GenericDialog.show_dialog`
    returns at `:1509-1512` before `pack()`, so `:49` never asks for a layout and `:52-62`
    read eleven widget answers out of a string with none of their keys in it.

    **The cell is `-` and the test is therefore mostly about what is *not* in the cell.**
    Every one of the seven statics is a module global the sweep's observable has no key
    for, so the only way to grade this arm is to read them — which is also why the row could
    sit mis-filed for so long: its reference agrees with doing nothing and with doing
    exactly what ij1 does.

    The values are what a macro with no matching keys produces: `getNextNumber` on `Scale:`
    returns the field's own printed text (`100`), every `getNextBoolean` is a bare-key
    presence test and comes back false, and `:57-60`'s `else` writes `False` over
    `PRINT_SELECTION` because the committed specimens' `roi=32,32,16,16` *is* an area
    selection — so `is_roi` is true and the sixth checkbox is read rather than defaulted.
    """
    which, _directory = staged
    executer.register_menu_rows()
    printer.reset()
    # `IJ.logs` and `macro`'s abort flag are process-wide and this module's `_clean` fixture
    # clears them *after* a test, so an earlier module's refusal is still standing when this
    # one starts. `tests/test_binary_rows.py`'s `drive()` clears both before it runs a row
    # for the same reason, and the first full-suite run of this test is what found it --
    # it passes alone and in every subset, which is the signature of exactly this.
    IJ.logs.clear()
    macro.reset_abort()
    assert printer.CENTER is True, "the :15 initialiser, so the write below is visible"
    threading.current_thread().name = "Run$_test_printer"
    macro.set_options("path=x.tif", threading.current_thread())
    try:
        executer.run("Page Setup...")
    finally:
        macro.set_options(None, threading.current_thread())
    assert printer.SCALING == 100.0, which
    assert (printer.DRAW_BORDER, printer.CENTER, printer.PRINT_TITLE,
            printer.PRINT_SELECTION, printer.ROTATE,
            printer.ACTUAL_SIZE) == (False,) * 6, which
    assert IJ.logs == [] and macro.aborted() is False, which
    row = next(r for r in cs.effects() if r["label"] == "Page Setup...")
    assert row["after_" + which] == "-", "and the cell sees none of it"


def test_the_click_on_the_measured_state_refuses_at_the_widget(staged):
    """~~A click on the state the reference measured. `:48`, not `:49`.~~

    **`:49`, and `:48` runs** — [#502](https://github.com/aseeber/PyFiji/issues/502).
    `enableYesNoCancel` was built by #378 and the `_refuse` that stood on `:48` came out,
    so a *click* with an image open now goes through the relabel, into `showDialog`, into
    `layout`, and raises in `generic_dialog.arrange_grid` with the geometry rather than with
    a sentence this module wrote. The three-button row is what overflows and the figure is
    the one `test_the_button_row_is_over_the_line_too` pins.

    This is the exposure the ticket argued for openly: the row is drawn without a mark and a
    human click cannot draw its dialog. `tools/silent_arms.py`'s `ROW_EXPOSURE` is where
    that is counted, and it rose by this row among six.
    """
    generic_dialog.measurer = lambda: real
    generic_dialog.show_listener = lambda _gd: None
    with pytest.raises(NotTranscribed, match="column-growth pass") as raised:
        executer.run("Page Setup...")
    assert "spanning 2 columns" in str(raised.value), (
        "arrange_grid's own sentence, not one Printer wrote")
    assert "Printer.pageSetup" not in str(raised.value)

    with pytest.raises(NotTranscribed, match="column-growth pass"):
        printer.Printer().page_setup()


def test_with_no_image_open_the_same_method_refuses_one_statement_later():
    """The other arm, and it is the whole of the ticket's finding in one test.

    `WindowManager.current_image` is `None`, so `:47` is false, `:48` is skipped and `:49`'s
    `showDialog` reaches `arrange_grid`. One row, two refusals, and neither is the other's
    consequence.
    """
    generic_dialog.measurer = lambda: real
    generic_dialog.show_listener = lambda _gd: None
    assert WindowManager.current_image is None
    with pytest.raises(NotTranscribed, match="column-growth"):
        printer.Printer().page_setup()


def test_the_setup_arm_runs_inside_setup_and_returns_done(monkeypatch):
    """`:23-24` — the dialog happens in `setup` and the row never reaches `run(ip)`.

    Asserted with the refusal stubbed out, because the return value is the thing being read
    and it is below the raise. `DONE` is what tells `PlugInFilterRunner` there is no filter
    here, which is why `Page Setup...` has a measured cell that needed no image and
    `Print...`, at `DOES_ALL+NO_CHANGES`, does not.
    """
    from pyfiji.ij1.plugin_filter import DOES_ALL, DONE, NO_CHANGES

    monkeypatch.setattr(printer.Printer, "page_setup", lambda self: None)
    assert printer.Printer().setup("setup", None) == DONE
    assert printer.Printer().setup("print", None) == DOES_ALL + NO_CHANGES == 159


def test_the_print_button_on_this_dialog_is_the_other_row():
    """`:63-66`, read out of ij1's own source — the two mechanisms are one call apart.

    This is what makes `Page Setup...`'s *other* button the row below it on the File menu, and
    it is the arm `outside-the-jvm.tsv:52` says the reference never took: the macro door makes
    `wasOKed()` true, so the printer is never touched on the measured arm.
    """
    assert "if (!gd.wasOKed() && imp!=null) {" in PAGE_SETUP_BODY
    assert "print(imp);" in PAGE_SETUP_BODY
    assert "return wasOKed || macro;" in " ".join(GD_JAVA.split("\n"))


def test_the_click_arm_writes_no_static_because_it_cannot_reach_one():
    """~~**Nothing moves**, where ij1's measured arm moved `center` true to false.~~

    **The measured arm moves `center` here too now**
    ([#502](https://github.com/aseeber/PyFiji/issues/502), and
    `test_the_measured_arm_runs_to_the_end_and_writes_the_seven_statics` is where that is
    asserted). What is left of this test is the *click* arm, and it still writes nothing --
    for ij1's reason rather than PyFiji's, which is the half worth keeping: every assignment
    in `pageSetup` is below the `wasCanceled` guard at `:50-51`, and a click cannot get past
    `showDialog` because `arrange_grid` raises inside it.

    `options-census.pristine.a.tsv` is the committed reading of ij1's flip. So the two tests
    together are the row's two arms, and this one is the arm the reference never took.
    """
    before = (printer.SCALING, printer.DRAW_BORDER, printer.CENTER, printer.PRINT_TITLE,
              printer.PRINT_SELECTION, printer.ROTATE, printer.ACTUAL_SIZE)
    generic_dialog.measurer = lambda: real
    generic_dialog.show_listener = lambda _gd: None
    with pytest.raises(NotTranscribed):
        printer.Printer().page_setup()
    after = (printer.SCALING, printer.DRAW_BORDER, printer.CENTER, printer.PRINT_TITLE,
             printer.PRINT_SELECTION, printer.ROTATE, printer.ACTUAL_SIZE)
    assert before == after == (100.0, False, True, False, False, False, False)
    # The initialisers are ij1's `:13-19` and they are also what the census read back before
    # the row ran, which is the one place a transcription and a measurement meet here.
    assert PAGE_SETUP_BODY.index("wasCanceled") < PAGE_SETUP_BODY.index("scaling = gd")


def test_the_dialogs_sixth_checkbox_is_the_only_thing_an_area_selection_changes():
    """`:43-44`, and it changes the dialog's height and not its width.

    Worth an assertion because the module's finding is stated for both arms: if `Selection
    only` were the widest checkbox, the two arms would overflow on different cells and the
    numbers in every docstring here would be arm-dependent.
    """
    without = [c.text for c in printer.page_setup_dialog(False).cells if c.kind == "Checkbox"]
    with_roi = [c.text for c in printer.page_setup_dialog(True).cells if c.kind == "Checkbox"]
    assert len(without) == 5 and len(with_roi) == 6
    assert set(with_roi) - set(without) == {"Selection only"}
    assert max(real(t) for t in with_roi) == max(real(t) for t in without)


def test_the_underscore_and_the_degree_symbol_are_both_ij1s():
    """Two label details the geometry depends on, and both are transcribed rather than tidied.

    `Print_actual size` reaches the screen as `Print actual size` and the options string as
    `print_actual` (`docs/wayfinder/recorded-macros.tsv:14`); `Rotate 90` carries
    `IJ.degreeSymbol`, a `char` concatenated onto a `String`.
    """
    texts = [c.text for c in printer.page_setup_dialog(False).cells if c.kind == "Checkbox"]
    assert "Print actual size" in texts and "Print_actual size" not in texts
    assert "Rotate 90°" in texts
    assert 'addCheckbox("Print_actual size"' in PAGE_SETUP_BODY
    assert 'addCheckbox("Rotate 90"+IJ.degreeSymbol' in PAGE_SETUP_BODY


# ---------------------------------------------------------------------------
# 4. `Print...`: built under Ruling R5 (#651) via QPrinter, QPrintDialog & QPainter
# ---------------------------------------------------------------------------

def _render_to_qimage(imp, *, page_x=10, page_y=10, page_width=400, page_height=500,
                      canvas_size=(420, 520), page_index=0):
    """Render `imp` onto a white offscreen `QImage` using `printer_qt.render_page`."""
    img = QImage(canvas_size[0], canvas_size[1], QImage.Format.Format_RGB32)
    img.fill(QColor(255, 255, 255))
    qp = QPainter(img)
    try:
        status = printer_qt.render_page(
            qp, imp,
            page_x=page_x, page_y=page_y,
            page_width=page_width, page_height=page_height,
            page_index=page_index,
        )
    finally:
        qp.end()
    return status, img


def _qimage_rgb_array(qimg: QImage) -> np.ndarray:
    """Return `(H, W, 3)` uint8 RGB array from a `QImage`."""
    conv = qimg.convertToFormat(QImage.Format.Format_RGB32)
    w, h = conv.width(), conv.height()
    buf = np.frombuffer(bytes(conv.constBits()), dtype=np.uint32)
    stride = conv.bytesPerLine() // 4
    argb = buf.reshape(h, stride)[:, :w]
    r = ((argb >> 16) & 0xFF).astype(np.uint8)
    g = ((argb >> 8) & 0xFF).astype(np.uint8)
    b = (argb & 0xFF).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def test_importing_ij1_printer_does_not_import_pyside6():
    """Layer-A boundary: importing `pyfiji.ij1.printer` in a clean subprocess never pulls `PySide6`."""
    src_dir = str(pathlib.Path(__file__).resolve().parent.parent / "src")
    code = (
        "import sys, pyfiji.ij1.printer; "
        "loaded = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
        "assert not loaded, f'PySide6 imported: {loaded}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env={**dict(**__import__("os").environ), "PYTHONPATH": src_dir},
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_print_image_raises_runtime_error_when_listener_unset():
    """Without `ui/printer_qt.install` (headless), `print_image` raises `RuntimeError`, not `NotTranscribed`."""
    from pyfiji.ij1.plugin_filter_runner import PlugInFilterRunner

    imp = ImagePlus.from_array("g8", np.zeros((8, 8), np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp)
    with pytest.raises(RuntimeError, match="print_listener"):
        PlugInFilterRunner(printer.Printer(), "Print...", "")
    with pytest.raises(RuntimeError, match="print_listener"):
        printer.Printer().print_image(imp)
    IJ.logs.clear()
    executer.Executer("Print...").run()
    assert IJ.logs and "print_listener" in IJ.logs[-1]


def test_run_ignores_the_processor_the_runner_computed(monkeypatch):
    """`:31` — `print(imp)` takes the field, and `ip` is never read."""
    seen = []
    monkeypatch.setattr(printer, "print_listener", lambda imp, **kw: seen.append((imp, kw)))
    p = printer.Printer()
    p.imp = "the image"
    p.run(object())
    assert seen == [("the image", {"macro_running": False})]
    assert "ip" not in PRINT_BODY.replace("ImagePlus imp", "")


def test_the_reference_never_ran_this_row_and_says_why_as_data():
    """`command-effects.tsv` marks it `NOT RUN` with `excluded()`'s reason attached."""
    row = next(r for r in cs.effects() if r["label"] == "Print...")
    assert row["outcome_a"] == row["outcome_b"] == "NOT RUN"
    assert "excluded:" in row["note"] and "bypasses the print dialog" in row["note"]
    assert "if (IJ.macroRunning() || pj.printDialog()) {" in PRINT_BODY


def test_click_path_print_dialog_cancel_and_accept_via_pdf_printer(app, monkeypatch, tmp_path):
    """Mock `QPrintDialog.exec` (Cancel vs Accept) across `Executer` and `Printer().run('')`."""
    arr = np.full((12, 16), 90, dtype=np.uint8)
    imp = ImagePlus.from_array("click-8bit.tif", arr, image_type=GRAY8)
    WindowManager.set_current_image(imp)
    executer.register_menu_rows()
    printer_qt.install()

    # 1. Cancel arm: QPrintDialog.exec returns Rejected -> no painting occurs.
    painted = []
    orig_paint = printer_qt.paint_to_printer
    monkeypatch.setattr(printer_qt, "paint_to_printer",
                        lambda prn, i: painted.append(i) or orig_paint(prn, i))
    monkeypatch.setattr(QPrintDialog, "exec", lambda self: int(QPrintDialog.DialogCode.Rejected))
    executer.Executer("Print...").run()
    assert painted == []

    p = printer.Printer()
    p.setup("", imp)
    p.run(None)
    assert painted == []

    # 2. Accept arm: QPrintDialog.exec returns Accepted -> paints to PdfFormat QPrinter.
    pdf_paths = []

    def _pdf_printer():
        prn = QPrinter(QPrinter.PrinterMode.ScreenResolution)
        prn.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        out = tmp_path / f"print_{len(pdf_paths)}.pdf"
        pdf_paths.append(out)
        prn.setOutputFileName(str(out))
        return prn

    monkeypatch.setattr(printer_qt, "QPrinter", _pdf_printer)
    monkeypatch.setattr(QPrintDialog, "exec", lambda self: int(QPrintDialog.DialogCode.Accepted))

    executer.Executer("Print...").run()
    assert len(painted) == 1
    assert pdf_paths[0].exists() and pdf_paths[0].read_bytes().startswith(b"%PDF-")

    p2 = printer.Printer()
    p2.setup("", imp)
    p2.run(None)
    assert len(painted) == 2
    assert pdf_paths[1].exists() and pdf_paths[1].read_bytes().startswith(b"%PDF-")


def test_macro_running_bypasses_print_dialog_and_oserror_logs(app, monkeypatch, tmp_path):
    """`:73` (`IJ.macroRunning()` bypasses `QPrintDialog`) and `:76-78` (`IJ.log` on error)."""
    imp = ImagePlus.from_array("macro.tif", np.full((8, 8), 200, np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp)
    executer.register_menu_rows()
    printer_qt.install()

    dialog_calls = []
    monkeypatch.setattr(QPrintDialog, "exec", lambda self: dialog_calls.append(1) or 0)
    out = tmp_path / "macro.pdf"

    def _pdf_printer():
        prn = QPrinter(QPrinter.PrinterMode.ScreenResolution)
        prn.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        prn.setOutputFileName(str(out))
        return prn

    monkeypatch.setattr(printer_qt, "QPrinter", _pdf_printer)
    executer.run("Print...")
    assert dialog_calls == []
    assert out.exists() and out.read_bytes().startswith(b"%PDF-")

    def _failing_printer(*_a, **_kw):
        raise OSError("printer offline")

    monkeypatch.setattr(printer, "print_listener", _failing_printer)
    printer.Printer().print_image(imp)
    assert IJ.logs[-1] == "printer offline"


def test_main_window_installs_printer_hook(app):
    """`MainWindow` wires `ij1/printer.print_listener` to `ui/printer_qt`."""
    from pyfiji.ui.main_window import MainWindow

    mw = MainWindow()
    try:
        assert printer.print_listener is printer_qt._show
    finally:
        mw.close()


def test_render_page_8bit_and_rgb_and_16bit_and_32bit_to_pdf_and_qimage(app, tmp_path):
    """Grade 8-bit, 16-bit, 32-bit, and RGB rendering via offscreen `QImage` and `PdfFormat` `QPrinter`."""
    printer.CENTER = False

    # 8-bit GRAY8
    g8 = np.array([[0, 64], [128, 255]], dtype=np.uint8)
    imp8 = ImagePlus.from_array("g8.tif", g8, image_type=GRAY8)
    status, img8 = _render_to_qimage(imp8, page_x=0, page_y=0, page_width=100, page_height=100,
                                     canvas_size=(20, 20))
    assert status == printer_qt.PAGE_EXISTS
    assert printer_qt.render_page(QPainter(), imp8, page_width=100, page_height=100, page_index=1) == printer_qt.NO_SUCH_PAGE
    rgb8 = _qimage_rgb_array(img8)
    assert tuple(rgb8[0, 0]) == (0, 0, 0)
    assert tuple(rgb8[0, 1]) == (64, 64, 64)
    assert tuple(rgb8[1, 0]) == (128, 128, 128)
    assert tuple(rgb8[1, 1]) == (255, 255, 255)
    assert tuple(rgb8[5, 5]) == (255, 255, 255)  # page background outside 2x2 image

    # 16-bit GRAY16 with explicit display range
    g16 = np.array([[0, 1000], [500, 1000]], dtype=np.uint16)
    imp16 = ImagePlus.from_array("g16.tif", g16, image_type=GRAY16)
    imp16.set_display_range(0.0, 1000.0)
    _, img16 = _render_to_qimage(imp16, page_x=0, page_y=0, page_width=100, page_height=100,
                                 canvas_size=(10, 10))
    rgb16 = _qimage_rgb_array(img16)
    assert tuple(rgb16[0, 0]) == (0, 0, 0)
    assert tuple(rgb16[0, 1]) == (255, 255, 255)
    assert 120 <= int(rgb16[1, 0, 0]) <= 135

    # 32-bit GRAY32
    g32 = np.array([[0.0, 1.0], [0.5, 1.0]], dtype=np.float32)
    imp32 = ImagePlus.from_array("g32.tif", g32, image_type=GRAY32)
    _, img32 = _render_to_qimage(imp32, page_x=0, page_y=0, page_width=100, page_height=100,
                                 canvas_size=(10, 10))
    rgb32 = _qimage_rgb_array(img32)
    assert tuple(rgb32[0, 0]) == (0, 0, 0)
    assert tuple(rgb32[0, 1]) == (255, 255, 255)
    assert 120 <= int(rgb32[1, 0, 0]) <= 135

    # RGB COLOR_RGB
    packed = np.array([
        [0xFFCC2211, 0xFF11AA33],
        [0xFF2244DD, 0xFF808080],
    ], dtype=np.uint32)
    imp_rgb = ImagePlus.from_array("rgb.tif", packed, image_type=COLOR_RGB)
    _, img_rgb = _render_to_qimage(imp_rgb, page_x=0, page_y=0, page_width=100, page_height=100,
                                   canvas_size=(10, 10))
    arr_rgb = _qimage_rgb_array(img_rgb)
    assert tuple(arr_rgb[0, 0]) == (0xCC, 0x22, 0x11)
    assert tuple(arr_rgb[0, 1]) == (0x11, 0xAA, 0x33)
    assert tuple(arr_rgb[1, 0]) == (0x22, 0x44, 0xDD)
    assert tuple(arr_rgb[1, 1]) == (0x80, 0x80, 0x80)

    # PdfFormat QPrinter output for BOTH 8-bit and RGB specimens (plus QPageLayout/QPageSize)
    for tag, imp_spec, orient in (
        ("8bit", imp8, QPageLayout.Orientation.Portrait),
        ("rgb", imp_rgb, QPageLayout.Orientation.Landscape),
    ):
        prn = QPrinter(QPrinter.PrinterMode.ScreenResolution)
        prn.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        prn.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        prn.setPageOrientation(orient)
        pdf_file = tmp_path / f"specimen_{tag}.pdf"
        prn.setOutputFileName(str(pdf_file))
        assert printer_qt.paint_to_printer(prn, imp_spec) == printer_qt.PAGE_EXISTS
        data = pdf_file.read_bytes()
        assert data.startswith(b"%PDF-") and b"%%EOF" in data[-64:] and len(data) > 500


def test_page_setup_options_geometry_and_pixels(app):
    """Verify every `Page Setup` option arm (`scaling`, `actual_size`, `center`, `draw_border`,
    `label` + `font_size`, `rotate`, `print_selection`, and overlay flattening) on rendered pixels.
    """
    # RGB 4x2 specimen with distinct corner colors
    base = np.array([
        [0xFFFF0000, 0xFFFF0000, 0xFF00FF00, 0xFF00FF00],
        [0xFF0000FF, 0xFF0000FF, 0xFF102030, 0xFF102030],
    ], dtype=np.uint32)
    imp = ImagePlus.from_array("SpecimenTitle", base, image_type=COLOR_RGB)

    # 1. `SCALING` (200% -> 8x4) and `CENTER=False`
    printer.SCALING = 200.0
    printer.CENTER = False
    _, img = _render_to_qimage(imp, page_x=10, page_y=20, page_width=200, page_height=200,
                               canvas_size=(220, 220))
    px = _qimage_rgb_array(img)
    assert tuple(px[20, 10]) == (255, 0, 0)
    assert tuple(px[20, 17]) == (0, 255, 0)
    assert tuple(px[23, 10]) == (0, 0, 255)
    assert tuple(px[23, 17]) == (0x10, 0x20, 0x30)
    assert tuple(px[20, 18]) == (255, 255, 255)
    assert tuple(px[24, 10]) == (255, 255, 255)

    # 2. Scale-to-fit (`dstWidth > pageWidth`) overrides `CENTER`
    printer.SCALING = 10000.0  # 400x200 > 100x100 -> scale2 = 0.25 -> 100x50 at (10, 20)
    printer.CENTER = True
    _, img_fit = _render_to_qimage(imp, page_x=10, page_y=20, page_width=100, page_height=100,
                                   canvas_size=(120, 130))
    px_fit = _qimage_rgb_array(img_fit)
    assert tuple(px_fit[20, 10]) == (255, 0, 0)
    assert tuple(px_fit[20, 109]) == (0, 255, 0)
    assert tuple(px_fit[69, 109]) == (0x10, 0x20, 0x30)
    assert tuple(px_fit[70, 10]) == (255, 255, 255)

    # 3. `CENTER=True` when smaller than page (`SCALING=200%` -> 8x4 inside 100x100 at (10, 20))
    # dst_x = 10 + int((100 - 8)/2) = 56, dst_y = 20 + int((100 - 4)/2) = 68
    printer.SCALING = 200.0
    printer.CENTER = True
    _, img_c = _render_to_qimage(imp, page_x=10, page_y=20, page_width=100, page_height=100,
                                 canvas_size=(120, 130))
    px_c = _qimage_rgb_array(img_c)
    assert tuple(px_c[68, 56]) == (255, 0, 0)
    assert tuple(px_c[71, 63]) == (0x10, 0x20, 0x30)
    assert tuple(px_c[68, 55]) == (255, 255, 255)
    assert tuple(px_c[67, 56]) == (255, 255, 255)

    # 4. `DRAW_BORDER=True` (`margin=1` shifts image to (11, 21), black 1px border around 8x4)
    printer.CENTER = False
    printer.DRAW_BORDER = True
    _, img_b = _render_to_qimage(imp, page_x=10, page_y=20, page_width=100, page_height=100,
                                 canvas_size=(120, 130))
    px_b = _qimage_rgb_array(img_b)
    # Image interior at (11..18, 21..24)
    assert tuple(px_b[21, 11]) == (255, 0, 0)
    assert tuple(px_b[24, 18]) == (0x10, 0x20, 0x30)
    # 1px black border at x=10, x=19, y=20, y=25
    assert tuple(px_b[20, 10]) == (0, 0, 0)
    assert tuple(px_b[20, 19]) == (0, 0, 0)
    assert tuple(px_b[25, 10]) == (0, 0, 0)
    assert tuple(px_b[25, 19]) == (0, 0, 0)
    assert tuple(px_b[22, 10]) == (0, 0, 0)
    assert tuple(px_b[22, 19]) == (0, 0, 0)

    # 5. `ACTUAL_SIZE=True` with calibrated cm units (`4px * 1cm * 72*0.3937 = 113`, `2px * 1cm -> 56`)
    printer.reset()
    printer.CENTER = False
    printer.ACTUAL_SIZE = True
    imp.calibration.set_unit("cm")
    imp.calibration.pixel_width = 1.0
    imp.calibration.pixel_height = 1.0
    _, img_as = _render_to_qimage(imp, page_x=0, page_y=0, page_width=200, page_height=200,
                                  canvas_size=(200, 200))
    px_as = _qimage_rgb_array(img_as)
    want_w = int(4 * (72 * 0.3937))
    want_h = int(2 * (72 * 0.3937))
    assert tuple(px_as[0, 0]) == (255, 0, 0)
    assert tuple(px_as[want_h - 1, want_w - 1]) == (0x10, 0x20, 0x30)
    assert tuple(px_as[0, want_w]) == (255, 255, 255)
    assert tuple(px_as[want_h, 0]) == (255, 255, 255)

    # 6. `PRINT_TITLE=True` (`label`) + `FONT_SIZE` header and `:111-113` title-shift branch
    printer.reset()
    printer.CENTER = False
    printer.PRINT_TITLE = True
    printer.FONT_SIZE = 12
    # Narrow page (page_width=12, dst_width=4 -> 12 - 4 = 8 < 17) triggers `dst_y += font_size + 5`
    _, img_lbl = _render_to_qimage(imp, page_x=0, page_y=0, page_width=12, page_height=80,
                                   canvas_size=(140, 80))
    px_lbl = _qimage_rgb_array(img_lbl)
    # Image shifted down to y = 17
    assert tuple(px_lbl[17, 0]) == (255, 0, 0)
    # Title text ink drawn in header strip y in 0..16, x >= 5
    header = px_lbl[0:16, 5:130]
    assert np.any(header < 255)

    # 7. `ROTATE=True` (`rotate_left` turns 4x2 into 2x4, top-right green moves to top-left)
    printer.reset()
    printer.CENTER = False
    printer.ROTATE = True
    _, img_rot = _render_to_qimage(imp, page_x=0, page_y=0, page_width=50, page_height=50,
                                   canvas_size=(20, 20))
    px_rot = _qimage_rgb_array(img_rot)
    assert tuple(px_rot[0, 0]) == (0, 255, 0)
    assert tuple(px_rot[3, 0]) == (255, 0, 0)
    assert tuple(px_rot[0, 1]) == (0x10, 0x20, 0x30)
    assert tuple(px_rot[3, 1]) == (0, 0, 255)
    assert tuple(px_rot[0, 2]) == (255, 255, 255)
    assert tuple(px_rot[4, 0]) == (255, 255, 255)

    # 8. `PRINT_SELECTION` + ROI + `:92-94` unconditional crop + overlay flattening (`:87-89`)
    printer.reset()
    printer.CENTER = False
    printer.PRINT_SELECTION = True
    imp.set_roi(roi_module.Roi(2, 0, 2, 2))
    _, img_sel = _render_to_qimage(imp, page_x=0, page_y=0, page_width=50, page_height=50,
                                   canvas_size=(20, 20))
    px_sel = _qimage_rgb_array(img_sel)
    assert tuple(px_sel[0, 0]) == (0, 255, 0)
    assert tuple(px_sel[1, 0]) == (0x10, 0x20, 0x30)
    assert tuple(px_sel[0, 2]) == (255, 255, 255)

    # Overlay flattening (`:87-89`) deletes ROI and flattens overlay before printing
    imp_ovl = ImagePlus.from_array("ovl.tif", np.zeros((16, 16), np.uint8), image_type=GRAY8)
    imp_ovl.set_roi(roi_module.Roi(4, 4, 4, 4))
    ov_rect = roi_module.Roi(1, 1, 6, 6)
    ov_rect.stroke_color = (255, 0, 0)
    imp_ovl.set_overlay([ov_rect])
    printer.reset()
    printer.CENTER = False
    _, img_ovl = _render_to_qimage(imp_ovl, page_x=0, page_y=0, page_width=50, page_height=50,
                                   canvas_size=(20, 20))
    assert imp_ovl.roi is None  # `:88` imp2.deleteRoi()
    px_ovl = _qimage_rgb_array(img_ovl)
    assert tuple(px_ovl[1, 1]) == (255, 0, 0)  # flattened red overlay stroke


def test_the_indentation_bug_is_ij1s_and_is_written_down():
    """`:92-94` — `ip = ip.crop()` is not inside the `if` it is indented under.

    Read out of ij1's source and verified in `ui/printer_qt.render_page` as well as in
    `ij1/printer.py`'s docstring.
    """
    body = JAVA.split("public int print(Graphics g, PageFormat pf, int pageIndex) {")[1]
    guard = body.split("if (printSelection && roi!=null && roi.isArea() )")[1]
    first, second = guard.split("\n")[1:3]
    assert first.strip() == "ip.setRoi(roi);"
    assert second.strip() == "ip = ip.crop();", "the statement outside the if"
    assert "crop" in " ".join(printer.__doc__.split())
    qt_src = (pathlib.Path(printer_qt.__file__)).read_text(encoding="utf-8")
    assert "ip = image_processor.crop(ip, rect)" in qt_src
