"""`Edit ▸ Options ▸ Fonts...`, `ij.plugin.Text`, and the row whose cell is empty — #623.

The committed cell is `-` on both specimens (`command-effects.tsv:133`) and
`command-effects.md`'s rule is that `after=-` is never a passing grade. So this file grades
the row against the **second** reference that exists for it, which is a real Fiji driven
three times behind a settle loop: `docs/wayfinder/settle-and-sweep.tsv:17-19`. Four of its
columns are assertions here — the dialog's class and title, the command returning before the
window exists, the Window-menu row that appears, and the fact that a third click adds no
second one.

WHAT EACH SECTION GRADES
========================
    §1  the row is discharged and the queue is one shorter      the registry
    §2  the two references, and which one can grade what        the TSVs
    §3  the dialog a click lays out, control by control         GenericDialog
    §4  `getFonts`, and what the seam being unset costs         the filter
    §5  the two `Colors` statics this class is the reader of    the tables
    §6  `dialogItemChanged`, its order, and its one refusal     the statics
    §7  the re-invocation guard, which the reference can see    `wins`
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import settle_and_sweep as ss                                      # noqa: E402

from pyfiji.ij1 import (executer, fonts, generic_dialog, roi_defaults_dialog,   # noqa: E402
                        simple_commands, text, text_roi, toolbar, window_manager)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.non_blocking_generic_dialog import (                # noqa: E402
    NonBlockingGenericDialog)

LABEL = "Fonts..."

ROWS = {r["label"]: r for r in cs.effects()}

IJ1SRC = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
          / "ImageJ-1.54p" / "ij")


def real(s):
    """ij1's own measured advances at `Dialog 12`, the font a `GenericDialog` has —
    `test_roi_defaults.real`, for its reason."""
    return fonts.java_string_bounds_width(s, 12)


@pytest.fixture(autouse=True)
def _statics():
    """`TextRoi`'s seven statics and `Text`'s one, back where a fresh JVM leaves them.

    `dialogItemChanged` writes five of the seven and `showDialog` writes two more, so a test
    that drives the dialog would otherwise hand the next one its own leftovers.
    `text_roi.reset_statics` is the method that exists for this and is not ij1's; `text.gd`
    is cleared here rather than there because it belongs to the other module.

    `prefs.reset()` runs **before** rather than after, which is the one thing here that is
    not about this row: this module imports `ij1/toolbar.py` at the top and that module
    reads `fcolor` and `bcolor` at import, so by the time the first test runs the read log
    is dirty and `command_survey.pyfiji_tree`'s `prefs.load()` would raise
    `PrefsLoadedTooLate`. `conftest._fresh_menu_bar` calls the same function after every
    test, so this only matters when this file is the first one in a process —
    `tests/test_command_registry.py` has the same import shape and is saved from it by
    whatever ran before.
    """
    from pyfiji.ij1 import prefs

    prefs.reset()
    yield
    # Close whatever the test left up. `dismissed` is the dialog's own teardown — it
    # disposes and releases the plugin thread's monitor — and `dispose` is what calls
    # `WindowManager.removeWindow`, which is the half that matters here: `_non_image` is
    # process-wide and nothing in `conftest.py` clears it, so a dialog left showing would
    # put a second `Fonts` in the **next** test's `getNonImageTitles()`. §7's assertion is
    # a count, so that would read as the guard failing.
    if text.gd is not None and text.gd.visible:
        text.gd.dismissed()
    text_roi.reset_statics()
    text.gd = None
    text.available_font_families_listener = None


def laid_out():
    """Drive the row through the menu door and return the dialog it laid out.

    `executer.Executer(LABEL).run()` is the click. The plugin runs on `show_fonts`' own
    `Thread`, so this waits for the show listener the way the reference's settle loop waits
    for a window — and for the same reason, which §2 asserts is the reason.
    """
    shown = []

    def show(gd):
        shown.append(gd)
        gd.add_to_window_menu()                                    # `ui/generic_dialog._open`

    generic_dialog.measurer = lambda: real
    generic_dialog.show_listener = show
    executer.Executer(LABEL).run()
    for _ in range(500):
        if shown:
            break
        threading.Event().wait(0.01)
    assert shown, "the Fonts dialog never reached the show listener"
    return shown[0]


# ===========================================================================
# 1. The row is discharged, and the queue is one shorter for it
# ===========================================================================

def test_the_row_runs_and_leaves_the_mechanism_queue():
    """`classify_row` asks what a **click** reaches (#525), and the registry is what answers.

    The label moves from `simple_commands.MENU_GAPS` to `MENU_ROWS` and `BUILT_LABELS`, which
    is the three-way declaration `executer.is_built` reads. `live_refusals` is the queue the
    mechanism pane counts, and the row is out of it.
    """
    assert LABEL in simple_commands.MENU_ROWS
    assert LABEL in simple_commands.BUILT_LABELS
    assert LABEL not in simple_commands.MENU_GAPS
    assert LABEL not in cs.live_refusals()
    assert "fonts" not in simple_commands.NOT_TRANSCRIBED


def test_the_entry_it_leaves_is_the_widest_in_the_queue_and_keeps_its_name():
    """**The vocabulary does not move**, which is what makes this landing different from the
    five before it.

    `a non-image top-level window` is the entry `Fonts...` was filed under, and it is the one
    name in `MECHANISM_NAMES` that no single landing can retire: nine labels still carried it
    after this one. Five consecutive landings before this took a one-label entry and the name
    with it; this is the first in six that takes a row off an entry with slack.

    **Seven as of [#631](https://github.com/aseeber/PyFiji/issues/631)**, which took two off
    it in one landing — `Control Panel...` by running and `Open as Panel` by re-filing onto
    `a preference write` — and the name is still here, which is this test's whole subject.
    The count is a pin and not the claim: what it says is that an entry wide enough to
    survive #623 was wide enough to survive a landing twice that size.

    **Six as of [#657](https://github.com/aseeber/PyFiji/issues/657)**, and the entry
    has now outlived the window class it was named after: that landing emptied the
    `ij.plugin.frame.PlugInFrame` group outright, and the name is still here on six
    labels naming five other classes. Which is this test's subject stated at its
    strongest -- *the one name no single landing can retire* has survived the landing
    that took the largest of its groups to zero.
    """
    named = [cs.mechanism_named(s) for s in cs.live_refusals().values()]
    # **Five as of Batch 5 (`B5-6`)**: `Show Info...` ran and left the entry.
    # **One as of Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    assert named.count("a non-image top-level window") == 1
    assert "a non-image top-level window" in [n for n, _p in cs.MECHANISM_NAMES]


# ===========================================================================
# 2. The two references, and which one can grade what
# ===========================================================================

def test_the_committed_cell_is_empty_on_both_specimens_and_says_so_in_milliseconds():
    """`command-effects.tsv:133`. Two dashes and two single-digit `ms`, which together are
    the sampling race `empty-cells.tsv:23` files it under: the command returns in 1-2 ms
    because all it does is `t.start()`."""
    row = ROWS[LABEL]
    assert (row["klass"], row["arg"], row["tier"]) == (
        "ij.plugin.SimpleCommands", "fonts", "invariant")
    assert row["after_a"] == row["obs_a"] == "-"
    assert row["after_b"] == row["obs_b"] == "-"
    assert int(row["ms_a"]) <= 2 and int(row["ms_b"]) <= 2


def test_the_settle_sweep_is_what_grades_the_row_and_it_drove_it_three_times():
    """`settle-and-sweep.tsv:17-19`, the re-take — and every column this port reproduces.

    Three drives, all on the `fixed` arm. `dlg` is the class **and** the title, which is the
    one assertion that pins `GUI.newNonBlockingDialog(String)`'s else-arm rather than its
    headless one. `latency_ms` against `ms` is the thread: the command is back in under 2 ms
    and the window arrives 179-217 ms later, which is `getAvailableFontFamilyNames` running
    on the other thread.

    **And one thing this reference does NOT say.** All three drives report a latency, and
    `command_effects.js:2795-2812` stops that clock only on a *new* non-image window or a
    *new* dialog sighting — so a new dialog arrived on **every** drive, the third included,
    and ij1 took `run:27`'s `showDialog()` rather than `:25`'s `toFront()` each time. The
    dismisser is why: it closed the previous dialog, so `isVisible()` was false. The third
    drive's `wins_before=Fonts` is the stale registry entry `empty-cells.tsv:23` describes
    (*"the dismisser destroys the window while ij1's registry can keep the title"*), and
    `wins_after=Fonts` rather than `Fonts|Fonts` is the old window being disposed inside the
    same drive, after `wins_before` was read. So this reference **cannot** grade `run:24`'s
    guard, and §7 asserts that against the source instead.
    """
    rows = ss.rows_for(LABEL)
    assert len(rows) == 3
    for row in rows:
        assert row["arm"] == "fixed"
        assert row["outcome"] == "OK"
        assert row["dlg"] == "NonBlockingGenericDialog[Fonts]"
        assert int(row["ms"]) <= 2
        assert 150 < int(row["latency_ms"]) < 300
        assert int(row["latency_ms"]) > int(row["ms"])
    assert [r["wins_before"] for r in rows] == ["none", "none", "Fonts"]
    assert [r["wins_after"] for r in rows] == ["none", "Fonts", "Fonts"]
    # The paragraph above, as an assertion: a latency on the third drive is a dialog that
    # *arrived*, so the row with `wins_before=Fonts` is the one that did not take the guard.
    assert int(rows[2]["latency_ms"]) > 0 and rows[2]["wins_before"] == "Fonts"


# ===========================================================================
# 3. The dialog a click lays out
# ===========================================================================

def test_a_click_lays_out_ij1s_eight_controls_in_ij1s_order():
    """`Text.showDialog:49-57` — five choices, two sliders and a checkbox, through the menu.

    The order is load-bearing twice: `dialogItemChanged` reads the fields back positionally
    and a macro supplies them by label. Both are why this asserts the label sequence and not
    just the counts.
    """
    gd = laid_out()
    assert isinstance(gd, NonBlockingGenericDialog)
    assert gd.title == "Fonts"
    assert [c.text for c in gd.cells if c.kind == "Label"] == [
        "Font:", "Style:", "Just:", "Color:", "Bkgd:", "Size:", "Angle:"]
    assert len(gd.choice) == 5
    assert len(gd.slider) == 2
    assert [c.text for c in gd.checkbox] == ["Antialiased text"]


def test_the_five_choices_open_on_the_statics_text_roi_holds():
    """`:50-54`'s defaults, each of them a `TextRoi` static or `Toolbar.getForegroundColor`.

    `Bkgd:` is the one with fourteen items rather than thirteen: `getColors("None", null)`
    keeps `None` and drops the `null`, which is `:54`'s conditional second argument passing
    nothing because the fill is already `None`.
    """
    gd = laid_out()
    font, style, just, colour, bkgd = gd.choice
    assert font.items[font.selected] == text_roi.get_default_font_name() == "SansSerif"
    assert style.items == list(text.STYLES)
    assert style.items[style.selected] == "Plain"                  # Font.PLAIN is 0
    assert just.items == list(text.JUSTIFICATIONS)
    assert just.items[just.selected] == "Left"
    assert colour.items == list(roi_defaults_dialog.COLORS2)
    assert colour.items[colour.selected] == text.color_to_string2(
        toolbar.FOREGROUND_COLOR)
    assert bkgd.items == ["None"] + list(roi_defaults_dialog.COLORS2)
    assert bkgd.items[bkgd.selected] == "None"


def test_the_two_sliders_carry_ij1s_ranges_and_the_defaults_are_the_statics():
    """`addSlider("Size:", 9, 200, fontSize)` and `("Angle:", -90, 90, angle)`.

    `Cell.items` is `new Scrollbar(HORIZONTAL, value, 1, min, max+1)`'s four numbers
    (`GenericDialog.java:953`), so the upper bound reads one above ij1's — 201 and 91 — and
    `add_slider`'s docstring is where that is explained. Both spans are integral and wider
    than 5.0, so `slider_parameters` leaves the scale at 1 and the text field holds the plain
    integer.
    """
    gd = laid_out()
    size, angle = gd.slider
    assert [int(v) for v in size.items] == [9, 201, 1]
    assert int(size.selected) == text_roi.get_default_font_size() == 18
    assert [int(v) for v in angle.items] == [-90, 91, 1]
    assert int(angle.selected) == 0
    assert [f.text for f in gd.number_field] == ["18", "0"]


def test_the_ok_button_says_close_and_there_is_no_cancel_button():
    """`setOKLabel("Close")` then `hideCancelButton()` (`:68-69`) — the one caller in ij1's
    tree for the second, and the pair is why this dialog has no *answer*: `wasCanceled` stays
    false whatever the user does, so `Text` reads its controls through `dialogItemChanged`
    and never after `showDialog` returns."""
    gd = laid_out()
    assert gd.ok_label == "Close"
    assert gd.hide_cancel_button is True
    assert [b.text for b in gd.cells[-1].children] == ["Close"]


def test_the_style_and_justification_tables_are_read_off_ij1s_source():
    """`Text.java:11-12`, not retyped — `test_roi_defaults`' idiom for `Colors.colors`.

    `Bold+Italic` is the entry worth the oracle: it is `BOLD|ITALIC == 3` spelled with a `+`
    and no spaces, and position 3 of a table indexed by `java.awt.Font`'s style bits.
    """
    src = (IJ1SRC / "plugin" / "Text.java").read_text()
    styles = src.split('String[] styles = {')[1].split("}")[0]
    justs = src.split('String[] justifications = {')[1].split("}")[0]
    assert tuple(re.findall(r'"([^"]+)"', styles)) == text.STYLES
    assert tuple(re.findall(r'"([^"]+)"', justs)) == text.JUSTIFICATIONS
    assert text.STYLES[text_roi.PLAIN | text_roi.BOLD] == "Bold"
    assert text.STYLES[text_roi.BOLD | text_roi.ITALIC] == "Bold+Italic"
    assert text.JUSTIFICATIONS[text_roi.RIGHT] == "Right"


# ===========================================================================
# 4. `getFonts`, and what the unset seam costs
# ===========================================================================

def test_the_three_logical_families_are_unconditional_and_the_seam_is_what_is_absent():
    """`Text.java:78-80` adds them before the loop and `:83` excludes them from it, so the
    platform's list can only *lengthen* the Choice and never reorder its head.

    That bound is what makes the unset seam a declared absence rather than a wrong answer:
    `TextRoi.getDefaultFontName()` is `SansSerif`, which is item 0 either way, so the
    dialog's **selected** item is right with no toolkit and its item **count** is not.
    """
    assert text.available_font_families_listener is None
    assert text.get_fonts() == ["SansSerif", "Serif", "Monospaced"]
    assert text.get_fonts()[0] == text_roi.get_default_font_name()


def test_the_filter_drops_long_names_and_the_three_logicals_a_second_time():
    """`:83`'s two terms, driven through the seam.

    `<=20` is a character count on the family name, and `Bitstream Vera Sans Mono` is 24 —
    a real face, and the kind of thing the length test is in ij1 to keep out of a drop-down.
    The three-way exclusion is why `SansSerif` appears once and not twice.
    """
    text.available_font_families_listener = lambda: [
        "Arial", "SansSerif", "Serif", "Monospaced",
        "Bitstream Vera Sans Mono", "Exactly twenty char", "Twenty characters !!"]
    assert text.get_fonts() == [
        "SansSerif", "Serif", "Monospaced",
        "Arial", "Exactly twenty char", "Twenty characters !!"]


# ===========================================================================
# 5. The two `Colors` statics this class is the only reader of
# ===========================================================================

def test_color_to_string2_answers_out_of_the_capitalised_table():
    """`Colors.colorToString2`, `Colors.java:218-224` — `colorToString`'s capital twin.

    The pair differ in exactly two facts and both are asserted: the sentinel for *no colour*
    is `None` rather than `none`, and the table is `colors2`. The hex arm is the same one
    `color_picker.color_to_string` takes and is reachable here only from an `IJ_Prefs.txt`
    whose `fcolor` is an unnamed value.
    """
    from pyfiji.ij1 import color_picker

    assert text.color_to_string2(None) == "None"
    assert color_picker.color_to_string(None) == "none"
    assert text.color_to_string2((255, 255, 0)) == "Yellow"
    assert color_picker.color_to_string((255, 255, 0)) == "yellow"
    assert text.color_to_string2((192, 192, 192)) == "lightGray"
    assert text.color_to_string2((17, 34, 51)) == "#112233"


def test_get_colors_keeps_only_hex_extras_and_the_literal_none():
    """`Colors.getColors(String...)`, `:268-277` — a filter and not a check.

    An extra survives only if it does not start with a letter or is exactly `"None"`, which
    is what stops `:53`'s `getColors(colorName)` adding a second `White` to a list that
    already has one. `null` arguments are ignored, which is how `:54` passes nothing when the
    fill is already `None`.
    """
    thirteen = list(roi_defaults_dialog.COLORS2)
    assert text.get_colors("White") == thirteen
    assert text.get_colors("None", None) == ["None"] + thirteen
    assert text.get_colors("None", "#80ff00") == ["None", "#80ff00"] + thirteen
    assert text.get_colors("", None) == thirteen


# ===========================================================================
# 6. `dialogItemChanged`, its order, and its one refusal
# ===========================================================================

def test_the_listener_writes_the_statics_and_set_font_resets_the_justification_first():
    """`:93-110`, and `:106` before `:107` is the order a reader has to keep.

    `TextRoi.setFont` writes `globalJustification = LEFT` (`TextRoi.java:435`) and
    `setGlobalJustification` puts the user's choice back one statement later. Driving
    `Center` through the dialog is what tells the transcribed order from the reversed one:
    with `:107` alone the answer is the same, and with `:106` alone it is `Left`.
    """
    gd = laid_out()
    _font, style, just, _colour, bkgd = gd.choice
    style.selected = style.items.index("Bold")
    just.selected = just.items.index("Center")
    bkgd.selected = bkgd.items.index("Red")
    gd.number_field[0].text = "42"
    gd.number_field[1].text = "30"
    gd.checkbox[0].state = False
    assert gd.notify_listeners(None) is True

    assert text_roi.get_default_font_style() == text_roi.BOLD
    assert text_roi.get_default_font_size() == 42
    assert text_roi.get_global_justification() == text_roi.CENTER
    assert text_roi.is_antialiased() is False
    assert text_roi.get_default_fill_color() == (255, 0, 0)
    assert text_roi.get_default_angle() == 30.0


def test_changing_the_colour_choice_is_the_one_arm_that_refuses_and_it_is_logged():
    """`:101-105`, guarded by `colorName!=null && !colorName2.equals(colorName)`.

    Reached only when the user actually changes `Color:`, and it names
    `Toolbar.setForegroundColor` — the absence `color_picker.py:49-57` has carried since
    #499. **The refusal is logged rather than thrown**, which is
    `GenericDialog.notifyListeners:1859-1863`'s doing: ij1 catches whatever a listener
    throws, beeps, writes to the Log and carries on. So the dialog stays up and the chain
    is not cut, which is what that arm's absence should look like.
    """
    gd = laid_out()
    colour = gd.choice[3]
    assert colour.items[colour.selected] != "Magenta"
    colour.selected = colour.items.index("Magenta")
    IJ.logs.clear()
    assert gd.notify_listeners(None) is True
    assert any("Toolbar.setForegroundColor" in line for line in IJ.logs), IJ.logs
    assert any("in DialogListener" in line for line in IJ.logs)
    # and the statements after it did not run: the font is still the one the dialog opened on
    assert text_roi.get_default_font_size() == 18


def test_showing_the_dialog_clears_the_two_defaults_whatever_the_user_does():
    """`:35-36`, which run unconditionally and **before** the `textRoi` block.

    Opening the `Fonts` window resets the default fill colour to none and the default angle
    to zero for every text ROI made afterwards, whether or not a control is touched and
    whether or not `Close` is pressed. A reader who moved the two statements inside `:37`'s
    guard would have a dialog that only resets when a text selection is in front — and in
    this port, where that guard can never be true, one that never resets at all.
    """
    text_roi.set_default_fill_color((1, 2, 3))
    text_roi.set_default_angle(45.0)
    laid_out()
    assert text_roi.get_default_fill_color() is None
    assert text_roi.get_default_angle() == 0.0


# ===========================================================================
# 7. The re-invocation guard, which the reference can see
# ===========================================================================

def test_a_second_click_while_the_dialog_is_up_adds_no_second_window():
    """`run:24`'s `gd!=null && gd.isVisible()` — transcribed off the source, and **graded by
    nothing in the evidence**, which §2's last assertion is the reading of.

    `settle-and-sweep.tsv:19` looks like it grades this: a third drive with
    `wins_before=Fonts` answering `wins_after=Fonts`, where a second registration would read
    `Fonts|Fonts`. It does not. That row's `latency_ms` is 190 and
    `command_effects.js:2795-2812` stops that clock only on a *new* non-image window or a
    *new* dialog sighting, so a new dialog arrived — the dismisser had closed the previous
    one and `isVisible()` was false. The registry nets to one because the sweep disposes the
    old window inside the same drive, after `wins_before` was read, which is
    `empty-cells.tsv:23`'s own note: *"the dismisser destroys the window while ij1's registry
    can keep the title"*.

    So what this asserts is the **port's** behaviour against `Text.java:24-25`, under the one
    condition the sweep never arranged: a second click with the first dialog still showing.
    """
    gd = laid_out()
    assert gd.visible is True
    assert "Fonts" in window_manager.WindowManager.get_non_image_titles()

    shown = []
    generic_dialog.show_listener = shown.append
    executer.Executer(LABEL).run()
    threading.Event().wait(0.3)
    assert shown == [], "the guard let a second Fonts dialog through"
    assert list(window_manager.WindowManager.get_non_image_titles()).count("Fonts") == 1
    assert text.gd is gd


def test_the_guard_reopens_once_the_dialog_has_been_dismissed():
    """The other arm, and `GenericDialog.visible` is what carries it.

    `dispose:1940`'s `super.dispose()` is `java.awt.Window.dispose()`, which clears the
    field; `NonBlockingGenericDialog.dismissed` is where this port calls it. ij1 never nulls
    the `gd` static, so after a dismissal the test at `:24` answers false on its **second**
    conjunct and never on its first — which is why `visible` had to exist and `gd is not
    None` could not stand in for it.
    """
    gd = laid_out()
    gd.dismissed()
    assert text.gd is gd and gd.visible is False
    second = laid_out()
    assert second is not gd and text.gd is second
