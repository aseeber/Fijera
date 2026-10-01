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
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, fft, fonts, generic_dialog,      # noqa: E402
                        macro, overlay_commands, printer, profiler,
                        roi_defaults_dialog)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.generic_dialog import GenericDialog                # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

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
    printer.reset()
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
    cannot be the thing that decides how many rows it has.
    """
    ours = {r["label"] for r in cs.leaves()
            if r["klass"] == "ij.plugin.filter.Printer"}
    assert len(ours) == 2, "the inventory's own count of this class's rows"
    assert ours == set(printer.MENU_GAPS) | set(printer.MENU_ROWS) == set(printer.LABELS)
    # ~~neither row runs, so there is no MENU_ROWS and no MENU_COMMAND -- #141's split~~.
    # [#502](https://github.com/aseeber/PyFiji/issues/502) split them the other way: one row
    # each, because `Page Setup...`' measured arm never lays the dialog out and now runs to
    # `pageSetup:65`, and `Print...` still has no measured arm at all. The split itself is
    # #141's and is unchanged -- what moved is which side a row is on.
    assert printer.MENU_ROWS == {"Page Setup...": "setup"}
    assert printer.MENU_COMMAND is printer.Printer
    assert set(printer.MENU_GAPS) == {"Print..."}
    assert not hasattr(printer, "BUILT_LABELS"), (
        "one label in MENU_ROWS and it is built, so executer.is_built needs no declaration")


def test_both_paths_are_still_on_fijis_menu_bar():
    """The two paths the ticket names, against the committed inventory.

    A refusal is only an answer to a row that exists. If either of these leaves the menu the
    ticket's subject has changed and this file should not quietly keep passing.
    """
    paths = {row["paths"] for row in cs.effects()
             if row["klass"] == "ij.plugin.filter.Printer"}
    assert paths == set(OWNED_PATHS)


@pytest.mark.parametrize("label,mechanism", [
    ("Print...", "java.awt.print.PrinterJob"),
])
def test_each_row_names_a_mechanism_the_survey_recognises(label, mechanism):
    """`command_survey.mechanism_named` on the sentence the row's door raises.

    ~~`("Page Setup...", "GridBagLayout's column-growth pass")`~~ was the other case until
    [#502](https://github.com/aseeber/PyFiji/issues/502), which measured that the layout is
    never asked on the arm `command-effects.tsv:88` records and retired that name from
    `command_survey.MECHANISM_NAMES` entirely. One row, one mechanism, here now.
    """
    assert cs.mechanism_named(printer.MENU_GAPS[label]) == mechanism


def test_both_mechanisms_are_new_vocabulary_and_each_has_exactly_this_one_row():
    """~~**The ticket's cost to `MECHANISM_NAMES`, which is two names for two rows.**~~
    **One name for one row, and the class has paid both of the other two back.**

    Read off `live_refusals` rather than off the module. #308 declared two names here;
    [#378](https://github.com/aseeber/PyFiji/issues/378) retired
    `GenericDialog.enableYesNoCancel` by building it, and
    [#502](https://github.com/aseeber/PyFiji/issues/502) retired the name
    `Page Setup...` fell through to by measuring that nothing on the row's arm reaches it.
    So this class is the one place in the tree where both kinds of retirement can be read
    off one pair of rows: a mechanism paid, and a mechanism that was never in the way.
    """
    by_mechanism = {}
    for row, sentence in cs.live_refusals().items():
        by_mechanism.setdefault(cs.mechanism_named(sentence), []).append(row)
    assert "GenericDialog.enableYesNoCancel" not in by_mechanism, "retired by #378"
    assert "GridBagLayout's column-growth pass" not in by_mechanism, "retired by #502"
    assert "Page Setup..." not in cs.live_refusals(), "the row runs"
    assert by_mechanism["java.awt.print.PrinterJob"] == ["Print..."]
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
# 4. `Print...`: the row that has no cell at all
# ---------------------------------------------------------------------------

def test_the_row_refuses_by_name_at_the_print_job():
    """A click. `executer` raises the `MENU_GAPS` sentence and the class raises the same one.

    Both doors, because `_refuse` exists to keep them from drifting.
    """
    with pytest.raises(NotTranscribed, match=r"java\.awt\.print\.PrinterJob"):
        executer.run("Print...")
    with pytest.raises(NotTranscribed, match=r"java\.awt\.print\.PrinterJob") as raised:
        printer.Printer().print_image(None)
    assert "Printer.print:70" in str(raised.value)


def test_run_ignores_the_processor_the_runner_computed():
    """`:31` — `print(imp)` takes the field, and `ip` is never read.

    So `DOES_ALL` buys the runner nothing but permission for any image type, and the refusal
    is reached with whatever `ip` is. Asserted with a sentinel rather than by reading the
    source, because this is PyFiji's own method signature agreeing with ij1's body.
    """
    p = printer.Printer()
    p.imp = "the image"
    with pytest.raises(NotTranscribed, match=r"java\.awt\.print\.PrinterJob"):
        p.run(object())
    assert "ip" not in PRINT_BODY.replace("ImagePlus imp", "")


def test_the_reference_never_ran_this_row_and_says_why_as_data():
    """`command-effects.tsv` marks it `NOT RUN` with `excluded()`'s reason attached.

    The row has no cell, so nothing here can be a comparison — and that is exactly why the
    exclusion is asserted: a `NOT RUN` with no reason is indistinguishable from a measured
    blank, which is `tools/empty_cells.py`'s whole subject.
    """
    row = next(r for r in cs.effects() if r["label"] == "Print...")
    assert row["outcome_a"] == row["outcome_b"] == "NOT RUN"
    assert "excluded:" in row["note"] and "bypasses the print dialog" in row["note"]
    assert "if (IJ.macroRunning() || pj.printDialog()) {" in PRINT_BODY


def test_the_callback_is_named_and_not_built():
    """`:82-152` is `Printable.print`, and PyFiji has no method for it at all.

    A named absence rather than a stub: nothing but a `PrinterJob` calls it, so a method here
    would be `CONTEXT.md`'s twelfth caution — a line that does nothing while its name claims a
    mechanism. The three things it would need are in the module docstring; asserted here is
    only that the method is absent and that the docstring says so.
    """
    assert not hasattr(printer.Printer, "print")
    doc = " ".join(printer.__doc__.split())
    assert "Printable" in doc and "ImageProperties" in doc
    assert "PageFormat pf, int pageIndex" in JAVA


def test_the_indentation_bug_is_ij1s_and_is_written_down():
    """`:92-94` — `ip = ip.crop()` is not inside the `if` it is indented under.

    Read out of ij1's source so that whoever builds the callback copies the behaviour rather
    than the indentation. It is below the refusal, so nothing here executes it; what this test
    protects is the paragraph in `ij1/printer.py` that says it exists.
    """
    body = JAVA.split("public int print(Graphics g, PageFormat pf, int pageIndex) {")[1]
    guard = body.split("if (printSelection && roi!=null && roi.isArea() )")[1]
    first, second = guard.split("\n")[1:3]
    assert first.strip() == "ip.setRoi(roi);"
    assert second.strip() == "ip = ip.crop();", "the statement outside the if"
    assert "crop" in " ".join(printer.__doc__.split())
