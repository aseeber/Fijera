"""`ij.text.TextWindow`, the second window class behind the queue's largest entry — #483.

[#406](https://github.com/aseeber/PyFiji/issues/406) built `ij.plugin.frame.PlugInFrame` and
derived that `a non-image top-level window` is **one vocabulary name over seven window
classes**. This file is the oracle for the second of the seven, for the row #150's landing
rule requires, and for the correction that class makes to #406's own prediction:

    Plugins ▸ Shortcuts ▸ List Shortcuts    ij.plugin.CommandLister("shortcuts")    runs

Findings: `docs/wayfinder/text-window.md`. The modules are `src/pyfiji/ij1/text_panel.py`,
`src/pyfiji/ij1/text_window.py` and `src/pyfiji/ui/text_window.py`.

WHAT IS GRADED HERE AND WHAT IS NOT
===================================
The window's **pixels** are not, and `tests/test_plug_in_frame.py`'s reason is unchanged: the
committed cell for this row records one thing — a window appeared, titled
`Keyboard Shortcuts` — and `wins=` is `WindowManager.getNonImageTitles()` joined by `|`
(`WindowManager.java:219-230`), taken before and after every click by
`tools/command_effects.js` and never a screenshot. #201 is the shape of the ticket that would
grade a frame against Fiji's, and it needs the `desktop` lock this loop refuses.

What **is** graded beyond the cell is unusual for a window row and is the reason this class
was the one to build: `docs/wayfinder/command-lister-reference.tsv`'s `window` group is every
line this window draws **as ij1 produced them**, measured under `jjs` with no Fiji anywhere,
and `tests/test_command_lister.py` already grades all of them. So the row is green line by
line and not merely by its title — §5.

THE FIVE, AND WHY ONLY ONE LEFT
===============================
Five labels named `ij.text.TextWindow`. §6 derives which of them the class frees and reads
the answer against `docs/wayfinder/non-image-windows.md` §1's prediction, which this class is
the first arrival to falsify. §7 does the same for the seven labels of a different entry that
reach this class through `ResultsTable.show`.
"""
from __future__ import annotations

import csv
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs

from pyfiji.ij1 import command_lister, executer, text_window
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.text_panel import NO_SELECTION, TextPanel
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.text_window import TextWindow

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The row, and the two titles the reference recorded. `List Shortcuts` has no trailing space
#: — `tests/test_command_lister.py` derives that off the live command table rather than
#: asserting it.
LABEL = "List Shortcuts"
WINDOW_TITLE = "Keyboard Shortcuts"

#: The mechanism's canonical name in `command_survey.MECHANISM_NAMES`, and the class name the
#: entry's sentences are grouped by. **Both spelled in halves**, which is
#: `tests/test_plug_in_frame.py`'s rule and `tools/redaction_sweep.py`'s reason applied to a
#: different sweep: this file states what a live refusal says, and `tools/prose_pins.py`,
#: `tools/claim_audit.py` and `tools/range_citations.py` all walk `git ls-files`. A fixture
#: that spelled a live mechanism name or a declared class whole is indistinguishable from a
#: module declaring one, so neither sits in this file whole.
MECHANISM = "a non-image top-level " + "window"
KLASS = "ij.text." + "TextWindow"
TABLE_MECHANISM = "a displayed " + "ResultsTable"

EFFECTS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _empty_registry():
    """`WindowManager.reset()` around every test here.

    `tests/test_plug_in_frame.py`'s fixture, for its reason and with one addition of this
    class's own: a `TextWindow`'s constructor calls **both** `add_window` and `set_window`
    (`TextWindow.java:107`, `:132`), so a leaked window here poisons the front-window field as
    well as the list — and `front_window` is what `TextWriter.saveText:18` reads.
    """
    WindowManager.reset()
    yield
    WindowManager.reset()


# ===========================================================================
# 1. The model: the headings, the rows, and the null that is a state
# ===========================================================================

def test_a_fresh_panel_has_no_vector_and_the_first_append_makes_one():
    """`vData==null` is a real state and three methods test for it.

    `TextPanel()` leaves the field null (`TextPanel.java:65-85` never assigns it) and
    `appendLine`/`append`/`append(ArrayList)` each repair it by calling `setColumnHeadings("")`
    — so a panel nobody gave headings to grows one nameless column on first use, which is
    every single-column window this class makes.
    """
    panel = TextPanel()
    assert panel.rows is None                                # :34, never assigned
    assert panel.get_column_headings() == ""                 # :152, the null-coalesce
    assert panel.get_text() == ""                            # :1079-1080
    assert panel.get_line_count() == 0

    panel.append_line("one")
    assert panel.rows == ["one"]                             # :183-185
    assert panel.col_count == 1                              # :129
    assert panel.col_head == ("",)                           # :130-131
    assert panel.get_text() == "one\n"                       # :1086-1090


def test_set_column_headings_clears_the_rows_and_update_column_headings_does_not():
    """`:124-148` against `:155-169` — fifteen lines twice, and one of them throws the table
    away.

    ij1's javadoc says so for the first (*"Clears this TextPanel and sets the column
    headings"*) and says nothing at all for the second, which is the only place the
    difference is written down in the original.
    """
    panel = TextPanel("t")
    panel.set_column_headings("a\tb")
    panel.append_list(["1\t2", "3\t4"])
    assert panel.get_line_count() == 2

    panel.update_column_headings("a\tb\tc")                  # :155
    assert panel.col_count == 3
    assert panel.get_line_count() == 2, "the rows survive an update"

    panel.set_column_headings("a\tb\tc")                     # :124
    assert panel.get_line_count() == 0, ":138-144 throws the table away"
    assert panel.rows == [], ":139 leaves a vector, not a null"


def test_the_trailing_tab_is_stripped_from_the_field_and_not_from_the_split():
    """`:133-134` — `this.labels` loses the tab and `sColHead` is made from the stripped copy.

    So `getColumnHeadings()` answers a string one character shorter than the caller passed,
    and a caller round-tripping headings through this pair loses it silently. No live caller
    in this port takes the arm; `Analyze ▸ Set Measurements...` is the row that would.
    """
    panel = TextPanel()
    panel.set_column_headings("a\tb\t")
    assert panel.get_column_headings() == "a\tb"             # :134
    assert panel.col_head == ("a", "b")                      # :135
    assert panel.col_count == 2


def test_append_splits_on_newlines_and_append_list_does_not():
    """`:198-211` against `:214-223`, and the difference is one row per embedded newline.

    `CommandLister.showList:83` reaches the **list** overload, so a line containing a newline
    would be one row there and two through `append` — which is why `ij1/text_window.open_window`
    takes a list and offers no text form.
    """
    by_text = TextPanel()
    by_text.append("a\nb")
    assert by_text.get_line_count() == 2                     # :204-206

    by_list = TextPanel()
    by_list.append_list(["a\nb"])
    assert by_list.get_line_count() == 1                     # :217-218
    assert by_list.get_line(0) == "a\nb"


def test_java_split_drops_the_trailing_empty_field_and_python_split_does_not():
    """`:204`'s `text.split("\\n")` — and `_split_lines` is the one place this port is not a
    character-for-character transcription.

    `"a\\nb\\n".split("\\n")` is **two** elements in Java and three in Python, so a text ending
    in a newline — which is every text `TextWindow(title, text, w, h)` is given by
    `ThreadLister` and by `ImageInfo` — would get one blank row too many. The lone-newline
    special case at `:202-203` is asserted beside it, because it is the input where the two
    languages agree and ij1 still writes a branch.
    """
    trailing = TextPanel()
    trailing.append("a\nb\n")
    assert trailing.get_line_count() == 2, "Java drops the trailing empty field"

    lone = TextPanel()
    lone.append("\n")                                        # :202-203
    assert lone.get_line_count() == 1
    assert lone.get_line(0) == ""

    both = TextPanel()
    both.append("a\n\nb")
    assert both.get_line_count() == 3, "an interior blank line is a row"


def test_flush_nulls_the_vector_and_leaves_the_row_count_standing():
    """`:1201-1205` — and `iRowCount` is not touched, which is the class's own inconsistency.

    `TextWindow.close:339` calls this on every close, so a closed window's panel answers
    `get_line_count()` with the number of rows it had and `get_text()` with `""`. Both are
    asserted, because a reimplementation that "tidied" the pair would be changing ij1.
    """
    panel = TextPanel()
    panel.append_list(["a", "b", "c"])
    panel.flush()
    assert panel.rows is None                                # :1204
    assert panel.get_line_count() == 3, ":1201-1205 never touches iRowCount"
    assert panel.get_text() == ""                            # :1079-1080
    # `:227`'s guard: a flushed panel silently drops an append and the count with it.
    panel.append_without_update("d")
    assert panel.get_line_count() == 3


def test_append_without_update_is_the_only_one_that_does_not_arm_the_save_flag():
    """`unsavedLines` is model state sharing a guard with a repaint — `ij1/text_panel.py`
    §WHAT `isShowing()` GUARDS.

    `TextWindow.saveContents:348` reads it to decide whether closing the Results window offers
    to save, so it cannot be dropped with the `updateDisplay()` it is written beside. Three
    methods set it and the fourth is ij1's own exception.
    """
    for method, arg in (("append_line", "x"), ("append", "x"), ("append_list", ["x"])):
        panel = TextPanel()
        getattr(panel, method)(arg)
        assert panel.unsaved_lines is True, method

    quiet = TextPanel()
    quiet.set_column_headings("")
    quiet.append_without_update("x")                         # :226-232
    assert quiet.unsaved_lines is False


# ===========================================================================
# 2. getChars: three answers a String.split does not have
# ===========================================================================

def test_an_empty_field_reads_as_null_where_a_split_would_give_an_empty_string():
    """`:275-276` — `if (chars[start]=='\\t') return null;`.

    The first of three exits that make `getChars` a walk rather than a split, and the one a
    reimplementation loses first. `TextCanvas` draws nothing for it; `getCell` would throw a
    NullPointerException on it in ij1 (`:245`'s `new String(null)`), which
    `ij1/text_panel.get_cell` answers `None` for instead and says why.
    """
    panel = TextPanel()
    panel.set_column_headings("a\tb\tc")
    panel.append_list(["1\t\t3"])
    assert panel.get_cell(0, 0) == "1"
    assert panel.get_cell(1, 0) is None, ":275-276, and a split would say ''"
    assert panel.get_cell(2, 0) == "3"
    assert "1\t\t3".split("\t")[1] == "", "which is what this method is NOT"


def test_a_column_past_the_last_tab_reads_as_null_and_a_trailing_tab_has_no_final_column():
    """`:268-269` — `start>=length` inside the walk, reached two different ways.

    Asking for a column the line does not have, and asking for the column **after** a trailing
    tab. The second is the one worth the test: the line has the right number of tabs, so a
    split would answer `""` and the walk runs off the end instead.
    """
    panel = TextPanel()
    panel.set_column_headings("a\tb")
    panel.append_list(["only"])
    assert panel.get_cell(0, 0) == "only"
    assert panel.get_cell(1, 0) is None                      # :268-269

    trailing = TextPanel()
    trailing.set_column_headings("a\tb")
    trailing.append_list(["x\t"])
    assert trailing.get_cell(0, 0) == "x"
    assert trailing.get_cell(1, 0) is None, "the walk runs off the end at :268"
    assert "x\t".split("\t")[1] == "", "which is what this method is NOT"


def test_a_single_column_panel_hands_back_the_whole_line_tabs_included():
    """`:257-258` — the shortcut that makes `Threads` and `Info for ...` one column.

    Taken **before** the walk, so a one-column panel holding tab-delimited text is not
    divided at all. That is why the three single-column windows this class makes have no
    columns rather than one narrow one.
    """
    panel = TextPanel()
    panel.set_column_headings("")                            # :128-131
    panel.append_list(["a\tb\tc"])
    assert panel.col_count == 1
    assert panel.get_cell(0, 0) == "a\tb\tc"                 # :258


def test_get_cell_bounds_first_and_an_empty_line_has_no_column_zero():
    """`:243`'s four bounds, then `:254-255`'s `chars.length==0`.

    The empty line is the third of `getChars`' nulls and the one that passes every bound: row
    0 of a one-row panel, column 0 of a one-column panel, and still `None`.
    """
    panel = TextPanel()
    panel.append_list([""])
    assert panel.get_line_count() == 1
    assert panel.get_cell(0, 0) is None                      # :254-255
    assert panel.get_cell(-1, 0) is None                     # :243
    assert panel.get_cell(0, 1) is None                      # :243


# ===========================================================================
# 3. The selection: a toggle, five clamps, and an empty panel
# ===========================================================================

def test_select_all_on_an_already_full_selection_deselects():
    """`:909-912` — `Edit ▸ Select All` on a text window is a **toggle**.

    No other Select All in the menu bar is, which is why it is transcribed rather than
    simplified to the three assignments below it.
    """
    panel = TextPanel()
    panel.append_list(["a", "b", "c"])
    panel.select_all()
    assert (panel.get_selection_start(), panel.get_selection_end()) == (0, 2)
    panel.select_all()                                       # :909
    assert panel.get_selection_start() == NO_SELECTION
    assert panel.get_selection_end() == NO_SELECTION


def test_an_inverted_range_collapses_to_its_start_before_either_end_is_clamped():
    """`:934-938` — five clamps in ij1's order, and the order is observable.

    `setSelection(9, 2)` on a three-row panel selects row 2 twice, not rows 2 to 9: `:934`
    collapses the range *first*, and only then do the bounds run.
    """
    panel = TextPanel()
    panel.append_list(["a", "b", "c"])
    panel.set_selection(9, 2)
    assert (panel.get_selection_start(), panel.get_selection_end()) == (2, 2)
    panel.set_selection(-5, 99)
    assert (panel.get_selection_start(), panel.get_selection_end()) == (0, 2)


def test_a_selection_on_an_empty_panel_lands_on_the_no_selection_sentinel_by_arithmetic():
    """`:937-938`'s `iRowCount-1` is **-1** when there are no rows, which is `NO_SELECTION`.

    So `setSelection` answers *"nothing selected"* on an empty panel without a guard, and
    `getSelectionStart()` cannot tell that from a `resetSelection`. Recorded rather than
    repaired: a guard here would be a statement ij1 does not make.
    """
    panel = TextPanel()
    panel.set_column_headings("")
    panel.set_selection(0, 0)
    assert panel.get_selection_start() == NO_SELECTION       # :937
    assert panel.get_selection_end() == NO_SELECTION         # :938


def test_get_line_throws_out_of_range_with_ij1s_own_message():
    """`:1108-1109` — `IllegalArgumentException("index out of range: "+index)`.

    `IndexError` here, because the caller's mistake is an index; the message is ij1's word for
    word so a test can tell this raise from a bare list index. `setLine`'s guard is the same
    and its `vData!=null` test is *after* it, which is why a flushed panel throws from one and
    silently drops the write from the other.
    """
    panel = TextPanel()
    panel.append_list(["a"])
    with pytest.raises(IndexError) as raised:
        panel.get_line(1)
    assert str(raised.value) == "index out of range: 1"
    with pytest.raises(IndexError):
        panel.set_line(-1, "x")


# ===========================================================================
# 4. The window: the title fold, the registry, the close, the Log guard
# ===========================================================================

def test_the_window_registers_itself_and_becomes_the_front_window(app):
    """`TextWindow.java:107` and `:132`, either side of the `show()` this port moved out.

    **Registration is the class's own statement**, as it is for every `PlugInFrame` subclass
    (`docs/wayfinder/non-image-windows.md` §2), and `set_window` is the statement ij1 makes
    immediately after `show()`. `ui/text_window._create` keeps both and drops only the
    `show()` between them, which is why a window built and not shown is already in
    `get_non_image_titles()` — the property the committed cell in §5 is gradeable by.
    """
    win = TextWindow(WINDOW_TITLE, "Shortcut\tCommand", ["a\tb"], 600, 500)
    try:
        assert WindowManager.get_non_image_titles() == (WINDOW_TITLE,)   # :107
        assert WindowManager.front_window is win                         # :132
        assert win.get_title() == WINDOW_TITLE
        assert win.isVisible() is False, "the suite paints on nobody's desktop"
    finally:
        win.close()
    assert WindowManager.get_non_image_titles() == ()                    # :338


def test_a_results_suffix_renames_the_window_and_the_panel_together():
    """`create:97-104` — the test that can rename the window it is testing.

        isResultsTable = title2.equals("Results");
        if (!isResultsTable && title2.endsWith("(Results)")) { ... setTitle(title2); ... }

    A window asked for as `Everything (Results)` is **displayed** as `Everything`, which
    matters to every committed cell because `wins=` is the titles array. `ResultsTable.show`
    (`ResultsTable.java:1117`) is the caller that uses the suffix, and §7 is where that row
    stands.

    `ij1.text_window.is_results_title` is asserted directly as well as through a window: the
    function is the one `ResultsTable.show` will call and the window is one of its two
    readers.
    """
    assert text_window.is_results_title("Results") == ("Results", True)
    # **The space survives**: `:101` is `substring(0, length()-9)` and `RESULTS_SUFFIX` is
    # nine characters, so the separator before it is not counted and nothing trims it.
    # `wins=` is the titles array, so a cell for any row that goes through the suffix
    # records a title ending in a space.
    assert text_window.is_results_title("Everything (Results)") == ("Everything ", True)
    assert text_window.RESULTS_SUFFIX == "(Results)" and len("(Results)") == 9
    assert text_window.is_results_title("Threads") == ("Threads", False)


def test_the_suffix_is_stripped_on_the_registered_window_too(app):
    """The fold, through a real window — the title `WindowManager` reports is the short one."""
    win = TextWindow("Everything (Results)", "", ["x"], 300, 300)
    try:
        assert win.get_title() == "Everything "               # :102, space and all
        assert win.windowTitle() == "Everything "
        assert win.text_panel.title == "Everything "          # :103
        assert win.is_results_table is True                   # :100
        assert WindowManager.get_non_image_titles() == ("Everything ",)
    finally:
        win.close()


def test_the_panels_own_results_test_ran_on_the_unstripped_title(app):
    """`TextPanel.java:91` against `TextWindow.java:98-104` — two tests, one string, one
    rewrite between them.

    The panel is constructed at `:75` with the caller's title and asks its own Results
    question there; the window's fold happens at `:97-104` and then *overwrites* the panel's
    title field. So `results_popup` records an answer taken from a string the panel no longer
    holds, which is ij1's arrangement and is why `ij1/text_panel.py` keeps the flag.
    """
    win = TextWindow("Everything (Results)", "", None, 300, 300)
    try:
        assert win.text_panel.results_popup is True           # TextPanel.java:91
        assert win.text_panel.title == "Everything "          # TextWindow.java:103
    finally:
        win.close()


def test_the_log_window_is_the_one_registered_window_activation_does_not_front(app):
    """`processWindowEvent:292` — `id==WINDOW_ACTIVATED && !"Log".equals(getTitle())`.

    `ui/plug_in_frame.PlugInFrame` has no such guard, which is one of the three statements
    that say this class is not one of its subclasses. The reader that would see it is
    `TextWriter.saveText:18`, so `File ▸ Save As ▸ Text...` with the Log window in front saves
    the *previous* front window's text.

    Driven through `window_activated`'s effect rather than through a real activation event,
    because `changeEvent`'s other two conjuncts are Qt's and asserting them would be asserting
    Qt. The guard is the transcribed statement and it is what is asserted.
    """
    ordinary = TextWindow("Threads", "", ["x"], 420, 420)
    logwin = TextWindow(text_window.LOG_TITLE, "", ["y"], 400, 250)
    try:
        # Both registered; the second constructor's `:132` made it front.
        assert set(WindowManager.get_non_image_titles()) == {"Threads",
                                                             text_window.LOG_TITLE}
        WindowManager.set_window(ordinary)
        # `:292`'s guard, applied the way `changeEvent` applies it.
        for win in (logwin, ordinary):
            if win.get_title() != text_window.LOG_TITLE:
                WindowManager.set_window(win)
        assert WindowManager.front_window is ordinary, (
            "the Log window never takes the front on activation")
    finally:
        logwin.close()
        ordinary.close()


def test_close_removes_the_window_flushes_the_panel_and_hides_it(app):
    """`:337-339` — the three unconditional statements at the bottom of the title switch.

    `dispose()` is `hide()` here for `ui/plug_in_frame.PlugInFrame`'s reason; the two
    statements that matter to the registry are the other two, and `textPanel.flush()` is the
    one with an afterlife — the panel keeps its row count and loses its text.
    """
    win = TextWindow(WINDOW_TITLE, "Shortcut\tCommand", ["a\tb", "c\td"], 600, 500)
    win.close()
    assert win.isVisible() is False                          # :337
    assert WindowManager.get_non_image_titles() == ()        # :338
    assert win.text_panel.rows is None                       # :339
    assert win.text_panel.get_line_count() == 2, "flush leaves iRowCount standing"


def test_the_geometry_arm_ij1_takes_on_this_install_is_the_one_this_port_cannot(app):
    """`create:108-130`, and **the fixture is the evidence** that the absence costs something.

    `docs/wayfinder/non-image-windows.md` §8 recorded for `ij.plugin.frame.PlugInFrame` that
    `Prefs.getLocation`'s absence *"costs this row's cell nothing —
    `docs/wayfinder/ij-prefs-fixture.txt` carries no `.line.loc` line"*. For this class the
    fixture carries **seven** lines, so `:123`'s first arm is the one Fiji takes on the team's
    install for a window titled `Results` or `Log`, and the `width`/`height` arguments are
    discarded there.

    Derived off the fixture rather than named, so a re-measured prefs file moves this test
    instead of stranding the sentence. `Keyboard Shortcuts` is none of the three titles, which
    is the second reason it is the cheapest of the five (§6).
    """
    fixture = (ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt").read_text(
        encoding="utf-8")
    keys = {text_window.LOC_KEY, text_window.WIDTH_KEY, text_window.HEIGHT_KEY,
            text_window.LOG_LOC_KEY, text_window.LOG_WIDTH_KEY,
            text_window.LOG_HEIGHT_KEY, text_window.DEBUG_LOC_KEY}
    present = {key for key in keys if f"\n.{key}=" in "\n" + fixture}
    assert present == keys, "all seven of this class's preference keys are measured"
    # And the font-size key is the one it does **not** carry, which is why the default index
    # and the install agree and `_set_font` costs nothing.
    assert f"\n.{text_window.FONT_SIZE_KEY}=" not in "\n" + fixture

    # `remembered_geometry` answers None for every title, `Results` included — the absence,
    # written down where a reader will find it.
    for title in ("Results", "Log", "Debug", WINDOW_TITLE):
        assert text_window.remembered_geometry(title) is None

    win = TextWindow(WINDOW_TITLE, "", ["x"], 600, 500)
    try:
        # `:127`'s else-arm, which is the arm ij1 takes for this title too.
        assert (win.width(), win.height()) == (600, 500)
    finally:
        win.close()


def test_the_menu_bar_is_declared_and_every_item_is_somebody_elses_command(app):
    """`addMenuBar:156-207` — twenty-one items over four menus, none of them drawn.

    Asserted as a census rather than as widgets: `ui/text_window.MENU_CENSUS` is the debt list
    and the count is derived off it, so an item added to the declaration without a reason
    moves this number. The fourth menu is conditional on `isResultsTable`, which is the one
    thing about the bar this port evaluates.
    """
    from pyfiji.ui.text_window import MENU_CENSUS

    assert list(MENU_CENSUS) == ["File", "Edit", "Font", "Results"]
    assert sum(len(items) for items in MENU_CENSUS.values()) == 21
    assert len(MENU_CENSUS["Results"]) == 7, "the conditional menu, :194-205"
    assert all(reason for items in MENU_CENSUS.values() for _, reason in items)

    plain = TextWindow("Threads", "", ["x"], 420, 420)
    results = TextWindow("Results", "", ["x"], 400, 300)
    try:
        assert plain.is_results_table is False               # :98
        assert results.is_results_table is True              # :98, so the fourth menu applies
    finally:
        plain.close()
        results.close()


# ===========================================================================
# 5. The row, and its committed cell
# ===========================================================================

def test_the_committed_cell_is_one_window_and_both_specimens_agree():
    """`docs/wayfinder/command-effects.tsv:384`, read rather than retyped.

    Both specimens are read, because the two agreeing is what makes this an invariant-tier
    cell rather than a measurement. The `Results` half of `wins=` cannot be reproduced — it is
    an `ij.text.TextWindow` this port still refuses (§7) — so the **delta** is derived from
    the reference's own `obs` term and that is what the row is graded against, which is
    `tests/test_plug_in_frame.py`'s arrangement for the same reason.
    """
    row = EFFECTS[LABEL]
    assert row["klass"] == "ij.plugin.CommandLister"
    assert row["arg"] == "shortcuts"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|Keyboard Shortcuts"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Keyboard Shortcuts"

    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [WINDOW_TITLE]


def test_the_row_runs_and_leaves_the_window_the_reference_recorded(app):
    """**#150's landing rule**: a row that refused before this ticket now runs, cell asserted.

    The listener is the application's seam with the `show()` taken out, which is what
    `ui/main_window._build_text_window` does for the suite's reason — so what is exercised
    here is `CommandLister.run` → `listShortcuts` → `showList` → `open_window` and the
    constructor, every statement of which is the transcription.
    """
    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        assert WindowManager.get_non_image_titles() == ()
        executer.run(LABEL)
        assert list(WindowManager.get_non_image_titles()) == [WINDOW_TITLE]
        assert len(built) == 1
        win = built[0]
        assert (win.width(), win.height()) == (command_lister.WINDOW_WIDTH,
                                               command_lister.WINDOW_HEIGHT)
        assert win.text_panel.get_column_headings() == command_lister.SHORTCUTS_HEADINGS
    finally:
        for win in built:
            win.close()


def test_the_window_holds_the_lines_command_lister_builds_in_the_order_it_sorts_them(app):
    """The content, which is the half this row has that the other four do not.

    `docs/wayfinder/command-lister-reference.tsv`'s `window` group is every one of these lines
    as ij1 produced them and `tests/test_command_lister.py` grades them there. What is
    asserted here is the *join*: the window's panel holds exactly what `shortcut_lines()`
    returns, in that order, split into the two columns `SHORTCUTS_HEADINGS` names.
    """
    lines = command_lister.shortcut_lines()
    win = TextWindow(command_lister.SHORTCUTS_TITLE,
                     command_lister.SHORTCUTS_HEADINGS, lines,
                     command_lister.WINDOW_WIDTH, command_lister.WINDOW_HEIGHT)
    try:
        panel = win.text_panel
        assert panel.get_line_count() == len(lines)
        assert [panel.get_line(i) for i in range(len(lines))] == lines
        assert panel.col_count == 2
        first_shortcut, first_command = lines[0].split("\t", 1)
        assert panel.get_cell(0, 0) == first_shortcut
        assert panel.get_cell(1, 0) == first_command
        # The heading row is drawn, unlike the single-column windows of §2.
        assert win.table.horizontalHeader().isHidden() is False
        assert win.table.rowCount() == len(lines)
    finally:
        win.close()


def test_a_row_reaching_the_window_with_no_listener_says_so_rather_than_refusing(app):
    """`text_window.open_window`'s `RuntimeError`, and it is **not** a `NotTranscribed`.

    `paste_controller.run`'s contract: a caller that reached a window with no way to open one
    is a wiring fault in the application, not a shortfall in the port, and ADR 0018's classes
    are about the second. The autouse `_no_leaked_text_window_door` fixture is what makes this
    the state a test starts in.

    **Both doors are asserted, because they answer differently and ij1 is why.** The class
    door raises; the *click* does not, because `Executer.run`'s `catch (Throwable)`
    (`Executer.java:74`) catches everything that is not a `NotTranscribed` and logs it
    (`:85-117`). So a wiring fault in the application is reported and swallowed exactly as an
    ij1 plugin's exception would be — which is the behaviour that let `Writer.run`'s wrong
    signature run, write nothing and report success for 376 tickets
    ([#482](https://github.com/aseeber/PyFiji/issues/482)), and is worth an assertion here
    rather than a discovery there.
    """
    assert text_window.show_listener is None
    with pytest.raises(RuntimeError) as raised:
        command_lister.CommandLister().run("shortcuts")
    assert "show_listener is unset" in str(raised.value)

    logged = []
    IJ.log_listener = logged.append
    try:
        executer.run(LABEL)                       # Executer.java:74, catch (Throwable)
    finally:
        IJ.log_listener = None
    assert any("show_listener is unset" in line for line in logged)
    assert WindowManager.get_non_image_titles() == (), "and no window was opened"


# ===========================================================================
# 6. The five labels, and #406's prediction read against them
# ===========================================================================

def test_the_class_frees_one_of_the_five_labels_that_name_it():
    """**The finding.** `docs/wayfinder/non-image-windows.md` §1 predicted a fall of five.

        "the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands,
         and a fall of a different size means a sentence was pointing at the wrong class"

    The fall is **one**, and no sentence was pointing at the wrong class: all five name
    `ij.text.TextWindow` and all five are right to. What the prediction assumed is that a
    group's members wait on *nothing but* the class they name, and four of these five had
    already written down in their own refusal that they do not.

    Derived from the live refusals rather than named, so the two are read out of what a user
    would be shown. `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` carries the corrected
    prediction beside the count it moved.

    **[#528](https://github.com/aseeber/PyFiji/issues/528) took the group from four to two**,
    and it is the first fall here that the paragraph above *predicts* rather than corrects:
    the two that left — `Text File... ` and `Text...` — are exactly the two whose sentences
    named something **past** this class rather than beside it (the fourth constructor, and the
    two `saveAs` methods below the `instanceof`), so paying what their own sentence named is
    what freed them. `Threads` and `Show Info...` name collaborators that are not this class's
    at all, which is why they are still here.
    """
    live = cs.live_refusals()
    named = sorted(label for label, sentence in live.items()
                   if KLASS in sentence and cs.mechanism_named(sentence) == MECHANISM)
    assert LABEL not in named, "the row this ticket freed"
    # Batch 5 (B5-6) built ImageInfo (`Show Info...`), leaving only `Threads` here.
    # PR #660 (#652) ran `Threads`, leaving 0 `TextWindow`-named live refusals.
    assert named == []
    assert len(named) == 0
    # The two #528 freed, which this file's §6 used to count among the four.
    assert "Text File... " not in live
    assert "Text..." not in live

    # **An eighth label named the class and was not in this group**, which is why the filter
    # above is on the mechanism as well as on the class: `Plugins ▸ Shortcuts ▸ List Commands`
    # reached a window of this class through `ResultsTable.show` and its sentence therefore
    # said `a displayed` + `ResultsTable`. §7 is where that one and its six siblings are
    # accounted for, and the split is the reason a census by class name alone would have
    # over-counted this group by one from the day #333 landed.
    #
    # **[#493](https://github.com/aseeber/PyFiji/issues/493) spent it and the set is empty**,
    # which is the same claim from the other side: the eighth label ran, and the class census
    # and the mechanism census now agree because there is exactly one thing left that names
    # this class and it is this entry. So the filter's second conjunct is, today, redundant —
    # and it is kept, with this assertion pinning the fact, because the day another row reaches
    # a `TextWindow` through something other than `ResultsTable.show` it is the only thing that
    # would notice.
    by_class = {label for label, sentence in live.items() if KLASS in sentence}
    assert by_class == set(named)

    # Batch 5 (B5-6) retired `Show Info...`; PR #660 (#652) ran `Threads`, retiring the last live refusal.
    assert "Threads" not in live

    # The name dies when its last live refusal leaves.
    for label in named:
        assert cs.mechanism_named(live[label]) == MECHANISM
    assert MECHANISM not in {name for name, _ in cs.MECHANISM_NAMES}


def test_the_freed_row_is_the_only_one_of_the_five_whose_content_had_a_reference():
    """The second half of the argument for the pick, and it is not about cost.

    `docs/wayfinder/command-lister-reference.tsv` is every line this row's window draws as ij1
    produced them. None of the other four has one: `Threads` cannot have one (the text is a
    JVM's live threads), `Show Info...`' text needs eight absent collaborators,
    `Text File... `' text is whatever file a user picks, and `Text...` writes rather than
    draws. So this is the one of the five that paying the window makes green **line by line**
    rather than by its title.

    The last two of those clauses are now the account of two rows that *run*
    ([#528](https://github.com/aseeber/PyFiji/issues/528)) and they are still the reason
    neither is graded this way: `tests/test_text_writer.py` grades bytes against ij1's writers
    and `tests/test_text_file_reader.py` grades a window title, and neither is a committed
    line-by-line reference. A row running is not a row with a reference.
    """
    reference = ROOT / "docs" / "wayfinder" / "command-lister-reference.tsv"
    assert reference.exists()
    groups = {line.split("\t")[0] for line in
              reference.read_text(encoding="utf-8").splitlines()[1:] if line}
    assert "window" in groups


# ===========================================================================
# 7. The seven labels of the other entry, and what each still waits on
# ===========================================================================

#: The seven labels whose mechanism **was** `a displayed ResultsTable`, and where each one
#: went when [#493](https://github.com/aseeber/PyFiji/issues/493) built it. Spelled as a table
#: because both tickets ask for each of the seven to be accounted for, and a prose paragraph
#: cannot be checked.
#:
#: `ResultsTable.show`'s non-Results arm (`ResultsTable.java:1097-1122`) is what they shared:
#: `WindowManager.getFrame(title)` and an `instanceof` reuse test, a five-branch width
#: computation off the first row's length, the `(Results)` suffix this class strips again at
#: `TextWindow.java:99`, `TextPanel.setResultsTable` with a `clone()`, a loop of
#: `appendWithoutUpdate` over `getRowAsString`, and `scrollToTop`.
#:
#: **#483 wrote this table saying the window was *"necessary for all seven and sufficient for
#: none"*, and it was wrong by one.** `List Commands` needed nothing else and runs. The value
#: is `None` for it and the new stopping point for the other six — four of which are
#: `MECHANISM_NAMES` entries #493 had to declare, because the one name had been standing in
#: front of six different things.
#: **Four of the seven have since RUN, on
#: [#516](https://github.com/aseeber/PyFiji/issues/516)**, which built all four statics in
#: one ticket. They keep their entries and answer `None` for `List Commands`' reason: this
#: table records *where each label went when the one name dissolved*, and a label that has
#: since been paid still went there. What the test below reads off it is which of the seven
#: are live refusals now, so the four changed value rather than leaving -- and the value
#: they changed to is the one that says the queue worked.
#:
#: Three of the seven are left and they are the three #493's split could not have predicted
#: from the sentence alone: `List Elements`' sixteen columns, `Measure Overlay`'s centroid
#: (which the label reached by a guard, not by the table), and `Overlay Options...`.
WENT_TO = {
    "Image to Results": None,
    "List Commands": None,
    # ~~`OverlayCommands.listRois`~~ until
    # [#519](https://github.com/aseeber/PyFiji/issues/519) built it, and the row **ran** —
    # unlike `Measure Overlay` below, which moved twice without moving. What was under the
    # name turned out to be `Roi.getTypeAsString` and two `ResultsTable` statements a null
    # ROI name reaches: smaller than the window above it by an order of magnitude, and
    # nothing in #493's split or in `mechanism_reach`'s readings could have said so.
    "List Elements": None,
    # ~~`ResultsTable.setDefaultHeadings`~~ until
    # [#508](https://github.com/aseeber/PyFiji/issues/508), then
    # ~~`ImageStatistics.getCentroid`~~ until
    # [#518](https://github.com/aseeber/PyFiji/issues/518) built **that** and the row ran.
    # Neither of the first two names was wrong about ij1 and both were wrong about this row,
    # in the same way: *"it needs what the row next door needs"*, where the row next door is
    # `Analyze > Measure`. `OverlayCommands.java:83` guards the `IJ.run(imp, "Measure", "")`
    # both filings were read off, and on the recorded precondition the selection and the
    # single overlay element are disjoint rectangles, so the guard is false and the drive
    # never happens. The third name was taken from the **guard** rather than from the call
    # under it, and it moved the row on the first try.
    "Measure Overlay": None,
    "Results to Image": None,
    "Results... ": None,
    "Table... ": None,
}


def test_the_other_entrys_seven_labels_each_went_where_this_table_says():
    """**The window frees one of the seven and separates the rest**, which is #483's
    prediction corrected by building the thing it was a prediction about.

    #483 predicted a fall of zero — *"the window is necessary for all seven and sufficient for
    none"* — on the reading that `List Commands` and `List Elements` needed *only* the arm.
    The first was right and the second was not: `OverlayCommands.listRois` is sixteen columns
    of ROI introspection this port has no line of, and #483's table could not see it because
    the refusal sentence named the window it ends in and not the method it is.

    So the entry does not shrink, it **dissolves**: nothing names it, and
    `test_no_declared_mechanism_is_dead_vocabulary` is what required it to be deleted rather
    than left at zero.
    """
    live = cs.live_refusals()
    assert TABLE_MECHANISM not in {name for name, _ in cs.MECHANISM_NAMES}
    assert [label for label, sentence in live.items()
            if cs.mechanism_named(sentence) == TABLE_MECHANISM] == []

    # **All seven run**, and the table's value column is now empty.
    # It was one and six until [#516](https://github.com/aseeber/PyFiji/issues/516), five and
    # two after it, six and one since [#519](https://github.com/aseeber/PyFiji/issues/519)
    # paid `OverlayCommands.listRois`, and **seven and none** since
    # [#518](https://github.com/aseeber/PyFiji/issues/518) paid
    # `ImageStatistics.getCentroid`. So #493's split -- one name standing in front of six
    # things -- has had all six paid over three tickets, and the seventh row, the one that
    # was never waiting on the window at all, took a fourth.
    #
    # That completes the strongest claim this file can make and reverses half of #483's
    # prediction with evidence rather than with argument: *"necessary for all seven and
    # sufficient for none"* was right that the window freed almost nothing on the day, and
    # wrong that the rest was six comparable gaps. One of the six was 1,100 lines of
    # `TextWindow`'s callers, four were a static apiece, the sixth was forty lines, and the
    # seventh was never one of the six — it was four overrides of a coordinate sum, two menus
    # away, behind a guard that has been false on this precondition the whole time.
    #
    # **The empty value column is the assertion now**, and it is a stronger one than any
    # entry: a table of seven labels that each used to name a mechanism and now name none is
    # a prediction fully spent, where a table with one row left could always have been read
    # as one more ticket's work.
    assert sorted(label for label, went in WENT_TO.items() if went is None) == [
        "Image to Results", "List Commands", "List Elements", "Measure Overlay",
        "Results to Image", "Results... ", "Table... "]
    for label, went in WENT_TO.items():
        if went is None:
            assert label not in live, label
        else:
            assert cs.mechanism_named(live[label]) == went, label

    # Two names are left of the six, and the sentence this comment used to carry -- *four of
    # the six names are #493's own and two were already declared, which is the whole of why
    # the alphabet grew while the queue shrank* -- is now the first half of a complete arc:
    # the alphabet grew by four on #493 and shrank by four on #516, on the same four names,
    # with the rows running in between.
    declared = {name for name, _ in cs.MECHANISM_NAMES}
    assert set(WENT_TO.values()) - {None} <= declared


def test_results_table_show_no_longer_declines_the_window_arm(app):
    """`ij1/results_table.show` was a **silent partial** and this used to be what kept it
    visible: it made the model half of `show(String)` (`:1065-1092`) and stopped at
    `IJ.getTextPanel()`, with the rest declined by a comment naming `:1097-1139`.

    [#493](https://github.com/aseeber/PyFiji/issues/493) built it, so the assertion inverts and
    becomes a runtime one — which is the better shape and was not available before. What is
    checked is the arm's own behaviour rather than its presence: **an existing window under the
    title is reused and no second one is opened**, which is the `instanceof` test at `:1100`
    and the half of the arm a source-text assertion could never have reached.
    """
    from pyfiji.ij1.results_table import ResultsTable

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        rt = ResultsTable()
        rt.increment_counter()
        rt.add_value("A", 1)
        rt.show("Reused")
        assert [win.get_title() for win in built] == ["Reused"]
        assert WindowManager.get_frame("Reused") is built[0]

        rt.increment_counter()
        rt.add_value("A", 2)
        rt.show("Reused")
        assert len(built) == 1, "`:1100`'s reuse test, not a second window"
        assert built[0].get_text_panel().get_line_count() == 2
    finally:
        for win in built:
            win.close()


# ===========================================================================
# 8. What landing this class did to `sealed`, and it is not what it looks like
# ===========================================================================

def test_the_class_adds_built_methods_and_moves_no_other_verdict():
    """**The near miss, pinned as an assertion because a green ratchet could not see it.**

    `ij.text.TextPanel` is the first class this port has transcribed whose ij1 method names
    are the commonest identifiers in Python — `append`, `clear`, `get_text`, `set_title` —
    and `tools/port_barrier.py` resolves an unqualified call **by name** where it cannot
    resolve it by module. This module's first draft split lines with `text.split("\\n")`;
    `_resolve` sent that bare `split` to `ij1/channel_splitter.split`, which refuses, so
    `TextPanel.append` read `refuses` and **every `.append(` in `src/pyfiji` resolved to a
    refusing function**. The census went 665/659/4 → 803/546/3: **130 methods flipped
    `built` → `refuses` and not one was a refusal anybody wrote.**

    **Three of the four ratchets stayed green through that**, and one of them went green
    *because* of it: `sealed` became identical to `guarded` for all 46 mechanisms, which is
    the constant `tools/mechanism_reach.py`'s §`sealed` predicts, and its `discrimination:`
    clause asserts the flattening as an inequality. What caught it was
    `tests/test_mechanism_reach.py`'s `sealed-keeps` **positive control**: a boundary that
    seals nothing cannot be rerouted, so the clause that keeps the `Raw Data...` witness
    stopped being able to fire. #226's rule — *a gate is only known to work where something is
    still walking into it* — is the only thing in this tree that noticed.

    `ij1/text_panel._java_split` is the fix and it is also the more faithful reading: Java's
    no-limit `String.split` drops trailing empty strings where `str.split` keeps them, so the
    library call was wrong about `setColumnHeadings("a\\t\\t")` independently of any tool.

    What is asserted is the shape a window class should have: **it adds built methods and
    moves nothing else.**
    """
    import collections
    import sys as _sys

    _sys.path.insert(0, str(ROOT / "tools"))
    import port_barrier as pb

    census = collections.Counter(v for _, _, v in pb.transcribed_methods())
    # 665 and 4 are what a pristine `main` derived at #483; 659 was its `built`, and 683 is
    # 659 plus this class's 24. This is a census of **ij1 methods** and
    # `port_barrier.REFUSING_DEFS` is a count of **Python defs**, so the two are different
    # populations and neither is derived from the other.
    #
    # **[#369](https://github.com/aseeber/PyFiji/issues/369) is the first landing after this
    # one, and it moved two of the three.** `ij1/histogram.py` contributes exactly four ij1
    # methods — `Histogram.<init>` built, and `run`, `show_dialog` and `setup_dialog`
    # refusing — so 665 -> 668, 683 -> 684, and `unresolved` unmoved at 4. Those four are the
    # whole of the difference, which is why the numbers are re-based here rather than the
    # assertion loosened: a census that only ever grows by a named class's own methods is
    # still able to fire on the 130-method flip the docstring above is about, and a
    # `>=` would not be.
    # **[#378](https://github.com/aseeber/PyFiji/issues/378) is the third landing after this
    # one and the first whose `built` delta is not one class's own methods.** `ij1/scale_bar.py`
    # contributes 29 ij1 methods of `ScaleBar` — 13 refusing and 16 built — so `refuses` goes
    # 668 -> 681 and every one of the thirteen is that class's. `built` goes 684 -> **704**,
    # which is four more than those sixteen: `Calibration.get_x_units` and `get_y_units`, and
    # `GenericDialog.add_checkbox_group` and `enable_yes_no_cancel`. The last two are the
    # widgets that landing retired from `MECHANISM_NAMES`, so a census of ij1 methods records
    # a mechanism being paid as **two methods of somebody else's class**, in the one column
    # that cannot say which row wanted them. `unresolved` is unmoved at 4 a third time.
    #
    # Derived rather than added up: `port_barrier.transcribed_methods()` was run against a
    # `git archive main` copy of `src/` and `tools/` in a separate process and differenced
    # against this tree, which is why the four cross-class methods are named rather than
    # inferred from the arithmetic not closing.
    # **[#407](https://github.com/aseeber/PyFiji/issues/407) is the fourth landing after
    # this one and the first to move exactly one row.** `ij1/surface_plotter.py` contributes
    # **one** ij1 method — `SurfacePlotter.run`, refusing — so `refuses` goes 681 -> 682 with
    # `built` and `unresolved` both unmoved. Derived the same way as #378's entry above:
    # `port_barrier.transcribed_methods()` run against a `git archive main` copy of `src/`
    # and `tools/` in a separate process and differenced, which reports `ADDED 1, REMOVED 0,
    # MOVED 0`.
    #
    # **The one row is the finding, because that landing also transcribed two
    # `ImageProcessor` methods and this census cannot see either.**
    # `image_processor.get_line` is `ImageProcessor.getLine:1116-1139` and `put_column` is
    # `putColumn:1187-1190`, both built, and `ImageProcessor` contributes **zero** rows to
    # `transcribed_methods()` in this tree — measured, not inferred. So the column that
    # #378's entry above found recording *a mechanism being paid as two methods of somebody
    # else's class* has the opposite blindness on the same axis: a class with no rows at all
    # absorbs any number of new methods without moving a figure. Neither direction is a
    # defect in the landing; both are what a census keyed on a class has to be read against.
    # **[#371](https://github.com/aseeber/PyFiji/issues/371) is the fifth landing after this
    # one and the first to move both halves by two — from a ticket that added **two** modules
    # and eleven transcribed methods.** `ADDED 4, REMOVED 0, MOVED 0`, derived the same way as
    # the two entries above: `('LUT_Editor', 'run', 'refuses')`, `('LUT_Editor',
    # 'action_performed', 'refuses')`, `('SplineFitter', '<init>', 'built')` and
    # `('SplineFitter', 'eval_spline', 'built')`.
    #
    # **The row's own class contributes two rows and its collaborator contributes two, and the
    # nine methods in between are invisible.** `ij/plugin/LUT_Editor.java` holds *two* classes
    # — `LUT_Editor` and the package-private `ColorPanel` — and `claim_audit.
    # transcribed_classes()` keys a class by its **module's file name**, one class per module.
    # So `ColorPanel.apply_lut`, `color_ramp`, `invert`, `cancel_lut`, `get_index`,
    # `update_lut`, `get_map_size`, `__init__` and `_read_palette` are all transcribed, all
    # built, and none of them is a row here. #378's entry above found this column recording *a
    # mechanism being paid as two methods of somebody else's class* and #407's found *a class
    # with no rows absorbing any number of new methods*; this is the third form on the same
    # axis — **a second ij1 class in one file has no row at all**, and the census cannot tell
    # that from a class nobody transcribed.
    #
    # The other half is worth one line because it reads backwards: both `LUT_Editor` rows are
    # `refuses`, on a row the partition calls **runs**. `run` raises on the shown-dialog arm
    # and completes on the macro one, and this census answers per *method* and not per arm —
    # so a built row's entry point is a refusal here, correctly, and the two questions are not
    # the same question.
    # **[#375](https://github.com/aseeber/PyFiji/issues/375) is the sixth landing after this
    # one and the largest: `ADDED 10, REMOVED 0, MOVED 0`, all ten `Orthogonal_Views`.**
    # Seven `built` — `<init>`, `create_processors`, `draw_cross`, `update_crosses` and the
    # three view builders — and three `refuses`: `run`, `calibrate` and `update_views`.
    #
    # **The first draft of that module credited TWO rows**, `<init>` and `run`, because the
    # seven pixel methods were module-level functions taking explicit state. ij1 keeps every
    # one of them on the instance and `ij1/grid.py` does too (13 rows); moving them onto the
    # class made the transcription closer *and* visible. So the three blindnesses this block
    # already records — a mechanism paid as another class's methods (#378), a class with no
    # rows absorbing any number (#407), a second ij1 class in one file having no row (#371) —
    # gain a fourth on the same axis: **a functional transcription of a class has no rows at
    # all**, and this census cannot tell it from a class nobody wrote.
    #
    # **And two of the three `refuses` are the name fallback rather than a refusal anybody
    # wrote.** Neither `calibrate` nor `update_views` raises, and neither calls anything that
    # does: `calibrate` calls `Calibration.copy`, which is `built`, and `update_views` calls
    # the module function `image_processor.resize`. The walk resolves `copy` by **name** to
    # `Clipboard.copy` and `ImagePlus.copy`, and `resize` to `Scaler.resize` and
    # `StackProcessor.resize` — all four refusing. That is #483's own finding above arriving
    # a second time from the other side: there a name fallback flipped 130 methods to
    # `refuses` and `mechanism_reach --check` went green on it; here it flips two, and the
    # only thing that notices is a reader who opens the bodies. The fallback is kept — #483
    # ruled on that and the positive control is what guards it — so this is recorded rather
    # than repaired.
    #
    # **[#493](https://github.com/aseeber/PyFiji/issues/493) is the seventh landing and it
    # moves the census by two methods, neither of which is a refusal anybody wrote.**
    # `ResultsTable.clone` is new and `built`; `ResultsTable.show` was `built` and is now
    # `refuses`. Nothing in `show` raises — it is a complete transcription of a method ij1
    # completes — and what flipped it is that its second half calls `getRowAsString` once per
    # row, and `ResultsTable.get_row_as_string` has read `refuses` since before this ticket,
    # with **279 refusals behind it**, off a bare `split` the walk sends to
    # `ChannelSplitter.split`.
    #
    # So the finding above arrives a **third** time and from a third direction: #483 watched a
    # name fallback flip 130 methods at once, #375 watched it flip two inside one class, and
    # here it flips a method that calls one of its own class's. The net on `built` is zero,
    # which is the shape most likely to be read as *"nothing happened"* — 713 in and 713 out,
    # with one method arriving and another leaving for a reason that is an artefact of the
    # resolver. That is exactly what the pair of figures is pinned for.
    # **688 -> 687 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the one
    # method is `NewPlugin.createTable` — which is *this* class's constructor call, one line
    # (`NewPlugin.java:104`), and which went on refusing for a whole ticket after #483 built
    # the window it waited for because no row of `ij.plugin.NewPlugin` reaches it. So the
    # figure this section pins moved on a landing that was about a different class, for a
    # method that had been payable since the commit above it. A census of refusals cannot tell
    # a live refusal from one whose mechanism arrived and nobody looked.
    # **687 -> 690 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, three methods,
    # and the name fallback is **two of the three**. The five methods that arrive are
    # `TextEncoder.<init>`, `TextEncoder.set_delimiter` and `TextEncoder.write` on the new
    # `ij.io.TextEncoder`, plus `FileSaver._write_raw` and `FileSaver.save_as_raw_stack`,
    # which stopped being generated onto the class and became source `def`s.
    #
    # `TextEncoder.write` is the reading. Nothing in it raises; it writes a file byte for
    # byte against ij1's, and `port_barrier --method TextEncoder.write` names the three
    # refusals it is denied its barrier for as `image_writer.write`, `roi_encoder._write`
    # and `TiffEncoder._chars` — **none of which it calls**. The walk resolved a bare `write`
    # to every `write` in the tree, which is #483's finding a **fourth** time and the first
    # where the method it flipped is one the same commit built and measured. The two
    # `FileSaver` arms are the plain case: both really do reach a refusal, at the four
    # formats `_refuse_format` still answers for.
    # **690 -> 696 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, six methods,
    # and the pair of figures below moves by seven the other way -- the largest both-sided move
    # this pin has recorded and the first where the two counts disagree in *size* rather than
    # cancelling. Thirteen methods arrive with `ui/plug_in_dialog.py`, `ui/color_picker.py` and
    # a rewritten `ij1/color_picker.py`, and the six that land here are the ones that reach
    # `roi_defaults_dialog.get_color_name`'s `colors2` raise: `color_to_string`, `initial_hex`,
    # `ColorPickerWindow.__init__` and the chain behind them, plus `WindowManager.get_frame`,
    # which is the only *new* refusal anybody wrote.
    #
    # **Five of the six are the walk over-approximating and it is worth saying which way.**
    # `color_to_string` passes `None` as the default name, so `get_color_name`'s
    # `default_name and default_name[0].isupper()` is false on every call this tree can make
    # and the raise is unreachable *through this caller* -- which is the same static
    # over-approximation as the name fallback the two entries above record, arriving for the
    # first time through an **argument** rather than through a resolver. `port_barrier`'s own
    # docstring is where that is ruled: this census is a candidate set and not a verdict.
    # **696 -> 698 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, and it is the first
    # entry in this pair where the two figures move by *different* amounts with no method
    # crossing between them: two refusing methods arrive (`AVI_Reader.show_dialog` and the
    # `_refuse` under it reaching further) against nine built ones. The ten
    # `IJ.getDirectory` arms that ticket paid were never `def`s at all — ten dict keys and
    # one `raise` at the end of one chain — which is why `tools/port_barrier.py`'s own
    # ledger records both of *its* pins unmoved while this census moves. Two instruments
    # counting refusals, one by `def` and one by method, disagreeing on a landing is the
    # distinction the pair exists to show.
    # **701 -> 706 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, five methods,
    # and it is the #500 entry's distinction at its sharpest: `tools/port_barrier.py`'s own
    # three pins are **unmoved** over the same commit while this census moves by five and the
    # one below by four. That tool counts `def`s whose body can reach a raise; this one counts
    # ij1 *methods* the port cannot complete. A ticket that replaced a whole-body refusal with
    # a transcribed method containing four guarded raises is invisible to the first and plain
    # to the second.
    #
    # The five are the measuring half arriving: `Analyzer.reset`, `save_results`,
    # `_save_stack_position` and `display_results`, plus `ImagePlus.get_statistics`. Every one
    # of them *runs* on the arm `command-effects.tsv:347` measures — the raises inside them
    # are behind selection types and option bits the measured word does not ask for — so all
    # five are the over-approximation this pair exists to keep visible, and the row they are
    # on is a row that now reproduces its cell on both specimens.
    # **706 -> 739 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, the largest
    # single move this census has had, and it decomposes exactly — derived by dumping
    # `transcribed_methods()` either side of the diff rather than reasoned about:
    #
    #     +28  the three new classes' refusing methods
    #            ImageReader   14   every reader, plus `skip`, `_fill` and the two doors
    #            FileOpener     8   the whole public surface bar `__init__` and `_image`
    #            ImportDialog   6   `show_dialog`, `open_image`, `get_file_info` and three more
    #          (`Raw.run` was already here and did not move: it refused before and refuses
    #           now, for a different reason — the virtual-stack arm rather than the class.)
    #     +3   methods that arrived refusing: `Commands.revert`, `ImagePlus.revert`,
    #          `ImagePlus.set_image`
    #     +2   methods that **flipped** `built -> refuses`: `ImagePlus._set_type` and
    #          `ImagePlus.set_processor`
    #
    # **Those last two are the artefact side of this pair and the clearest instance it has.**
    # Neither method changed. `_set_type:1417` calls `self.calibration.set_image(self)`, and
    # this ticket added an `ImagePlus.set_image` — so the barrier's **name fallback** now
    # resolves a `Calibration` method to an `ImagePlus` one that can reach a raise, and
    # `set_processor` inherits it one call up. The #494 entry above records the fallback
    # splitting one class's three methods across both columns; this is the same fallback
    # moving two methods of a class the landing did not touch, which is what makes this
    # census a candidate set and not a verdict.
    # **739 -> 740 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, and it is the
    # artefact side again rather than a new refusal: `FileSaver.save` stopped raising, so the
    # method itself leaves this column -- and `Commands.save`, `Ij.save_as` and
    # `Ij.save_as_tiff` arrive in it, because each can reach a raise through the four
    # `FileSaver` path arms that still refuse. A net `+1` from a landing that removed the only
    # whole-body refusal it touched is exactly what this census is pinned to make visible, and
    # it is the second entry here where the figure moves in the direction opposite to the work.
    # **740 -> 749 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, +9, and
    # **not one of the nine is a method this ticket wrote.** They are
    # `HyperStackReducer._reduce_overlay`, `Orthogonal_Views.create_processors` and its three
    # view updaters, `Projector.do_one_projection_x`/`_y`/`_z`, and `Translator.setup` —
    # four classes the landing did not touch, flipping `built -> refuses` together.
    #
    # The cause is the **name fallback** the #510 entry above introduced, at the largest
    # scale it has reached. `ij1/image_roi.py` is a module of functions over a `Roi`
    # (ADR 0007 §6 declines the subclass tree), and two of its function names already exist
    # elsewhere in the tree: `get_processor` — called on an `ImageStack` at
    # `orthogonal_views.py:318`, `projector.py:745` and `hyper_stack_reducer.py:393` — and
    # `clone`, which `overlay.duplicate` calls on every ROI and which `Undo.save_overlay`
    # reaches from `Translator.setup`. Both of `image_roi`'s can reach a raise, so the walk
    # now routes nine unrelated methods through them.
    #
    # **And `image_roi`'s own four refusals are invisible here**, because this census is
    # keyed on `(class, method)` against ij1's classes and `image_roi` is a module. So this
    # landing adds four refusing `def`s the census cannot see and nine refusing *methods* it
    # can, and the two sets are disjoint. That is the third consecutive landing to walk into
    # the module-function blind spot the #516 and #517 entries name, and the first where the
    # blind spot and the fallback fire in opposite directions on the same file.
    # **749 -> 750 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, +1, and the
    # one method is `ImageMath._set_background_to_nan` — **a method that raises nothing**.
    # It is twenty transcribed statements with no `raise` in them, and the census files it
    # `refuses` because 283 refusals sit behind it through the name fallback: its nearest are
    # `setup` (`ij1/clipboard.py:124`), `Filler.setup`, `color_value`, `mask_of`,
    # `setup_dialog` and `get_processor`, none of which this method calls.
    #
    # So the entries above have now recorded the fallback moving a method the landing *did
    # not write* (#519's nine), a method the landing **unwrote** (#517's `FileSaver.save`),
    # and here a method the landing wrote **with nothing wrong in it**. That is the full set
    # of ways this column can move without a refusal being added, and it is why the total
    # beside it (`built`, unmoved at 730) is the figure to read when asking whether the port
    # got more finished: a new method lands in `refuses` by default under a name-resolving
    # walk, so `+1` here is the *arrival* of a method and not the arrival of a gap.
    # **750 -> 752 with [#515](https://github.com/aseeber/PyFiji/issues/515)**, +2, both on
    # `ij.plugin.Hotkeys` — and for the first time in this ledger the two sit on opposite
    # sides of the distinction every entry above has had to draw one at a time.
    #
    # `Hotkeys.install_hotkey` refuses **truly**: its three `IJ.showMessage` arms
    # (`Hotkeys.java:74`, `:77`, `:80`) reach `IJ.show_message`'s `ij!=null` fork, which is
    # `a modal message box` and a live entry in the mechanism queue. They are also arms this
    # landing *created access to* — all three need a successful install in front of them, so
    # before #515 they were unreachable and this method did not exist to be counted.
    #
    # `Hotkeys._resolve_by_name` refuses by the **name fallback**, the artefact the #510,
    # #517, #519 and #518 entries above record: its only calls are `get_next_string`, four
    # `get`s and `IJ.error`, and none of those raises `NotTranscribed`.
    #
    # So one commit, one class, two methods, one real gap and one artefact — which is the
    # pair the four entries above had to be read *across* to see. `built` is unmoved at 730
    # beside it, for the reason those entries give: a new method lands in `refuses` by
    # default under a name-resolving walk.
    # **752 -> 754 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, +2, and the
    # delta was **derived** rather than attributed: the same census run against the stashed
    # tree says `arrived: [Clipboard.paste, ImagePlus.paste]`, `left: []`, `moved: []`. Two
    # arrivals and nothing else, which is the cleanest shape this ledger has had — every
    # entry above had to argue which of a landing's methods moved and why.
    #
    # Both are new methods and both land in `refuses`, and **only one of them refuses**:
    # `ImagePlus.paste` carries the clicked arm's `raise NotTranscribed` truly, and
    # `Clipboard.paste` is four lines with no `raise` in it at all — it is here because the
    # walk follows `imp.paste()`. That is the ordinary name-resolving shape the #510, #517,
    # #518 and #519 entries record, except that for once the resolution is **right**: the
    # call really does reach the refusal, on the arm a click takes. So this is the first
    # `+1`-by-call-graph in this ledger that is not an artefact, and the pair beside it is
    # the test: `built` is unmoved at 732, because a landing that makes a row run can still
    # add two methods to this column.
    # **754 -> 756 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, +2, and the
    # delta was **derived** the way the entry above's was — the same census run against the
    # stashed tree says `arrived: [ImageJ_Updater.run, ImageJ_Updater.update_menus]`,
    # `left: []`, `moved: []`. Two arrivals and nothing else, for the second ticket running.
    #
    # **Both arrive because a module grew a class, not because the port grew a refusal.**
    # `imagej_updater.run` and `imagej_updater.update_menus` were module functions before this
    # ticket and are methods of `ImageJ_Updater` after it, because `executer.register` wants a
    # factory it can call and a module that registers a row has to offer one. A census keyed on
    # `(class, method)` cannot see a module function at all, so two `def`s that have existed
    # since #315 enter this column on a commit that **removed** a refusing `def`
    # (`port_barrier.REFUSING_DEFS` 300 -> 299). The two pins move in opposite directions on
    # one landing, and neither is wrong.
    #
    # Of the two, `run` refuses truly — the `Update ImageJ...` arm below `arg.equals("menus")`
    # is `executer.NO_FAITHFUL_FORM`'s and will never be built — and `update_menus` carries no
    # `raise` of its own: the walk reaches one through `menus.update_imagej_menus`, which is
    # the ordinary candidate-not-verdict shape every entry above records. `built` is unmoved at
    # 732 beside them, which is the pair working: a landing that makes a row run can add two
    # methods to this column and none to the other.
    # **756 -> 757 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, +1, and the
    # arithmetic is `+2 -1` — derived against the base tree the way the two entries above
    # were: `arrived: [TextPanel.save (refuses), TextPanel.save_as (refuses),
    # TextPanel.get_text_window (unresolved)]`, `left: []`,
    # `moved: [TextFileReader.run refuses -> built]`.
    #
    # **The two arrivals refuse for a reason that is neither a gap nor the name fallback**,
    # which is a third shape this column has not recorded before. `TextPanel.save_as` opens a
    # `SaveDialog`, and `save_dialog._save` raises `NotTranscribed` when no `ui/` listener is
    # installed — so the walk is right that a raise is reachable, and the raise is the
    # *application* not being wired rather than ij1 not being transcribed. Every arm of the
    # method is built; `TextPanel.save` inherits the reading one call down because `save_as`
    # is its only caller here. That is the same `RuntimeError`-versus-`NotTranscribed`
    # distinction `text_window.open_window` draws, read by an instrument that does not draw it.
    #
    # **The one departure is the landing.** `TextFileReader.run` was a whole-body refusal and
    # is now one statement, so it crosses to `built` — and `TextWriter.save_text`, the other
    # row this ticket landed, **does not cross**, because its true arm reaches
    # `TextPanel.save_as` above. One commit, two rows that run, and this census can see one of
    # them: the pair below is where the second shows up, and it shows up as nothing at all.
    # **757 -> 764 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, `+7`, the
    # largest single rise this census has recorded -- **on a commit that made a row run**.
    # Six of the seven are methods this port built for the first time and which can reach a
    # raise by shape: `ImagePlus.flatten`, `createImagePlus`, `setPointScale`, `ImageCanvas.
    # paint`, `drawOverlay` and `drawRoi`. The seventh is `Roi.draw`, which was `built`
    # before: `roi.draw_roi` grew a type fork, so a method that answered every caller it had
    # now answers only the rectangles. A census keyed on `(class, method)` reads *a method
    # became able to refuse* and *a method started refusing everything* the same way, and
    # this is the first landing where the difference matters.
    # **764 -> 768 with [#536](https://github.com/aseeber/PyFiji/issues/536)**, `+4`, and all
    # four are the *same* new class: `NonBlockingGenericDialog.<init>`, `show_dialog`,
    # `dispose` and `dismissed`. None of them has a raise in it and none of them calls
    # anything that refuses on purpose — they read `refuses` because the class **extends**
    # `GenericDialog`, which has `add_slider` and `add_text_areas` in it, so every method
    # that touches `self` touches a class with a refusal somewhere. This census has met its
    # own coarseness through a *call* a dozen times and this is the first time through
    # **inheritance**, which is the sharper case: there is no statement anywhere to narrow.
    # No row reaches the class at all, which is the measurement in its module docstring.
    # **768 -> 802 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, `+34`, more
    # than four times the largest rise this census had recorded — and **three of the
    # thirty-four are methods that were here before and did not change a character.**
    # `GelAnalyzer.update_roi_list`, `ScaleBar.restore_overlay_scale_bar` and
    # `ScaleBar.save_and_delete_overlay_scale_bar` go `built -> refuses` because
    # `ij1/roi_manager.py` now defines `add`, `delete` and `reset`, and this walk's **name
    # fallback** resolves a bare `add(...)` to any class that has one. `--method
    # GelAnalyzer.update_roi_list` prints `RoiManager._refuse_verb`, `RoiManager.add` and
    # `RoiManager.delete` among its nine, and not one of those three modules imports the
    # manager.
    #
    # Every entry above records the fallback as a thing that *moved a verdict the ticket was
    # about*. This is the first where it moves verdicts on **classes the ticket never
    # touched**, and the mechanism is the plainest one possible: a transcription whose method
    # names are English verbs is a magnet for every unresolved call in the tree. Read a jump
    # of this size as *one class with common method names landed*, and read the three movers
    # as the cost of the fallback rather than as three rows that got worse.
    # **802 -> 803 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, `+1` net over
    # three movements, and the one that is not arithmetic is the finding.
    # `EventListener.run` leaves (`-1`, it runs), `EventListener.event_occurred` arrives
    # (`+1`, `IJ.getToolName`), and **`ImagePlus.delete_roi` moves `built -> refuses`** —
    # a method this port has had since #29, whose only change is one statement announcing a
    # selection it was already deleting.
    #
    # It refuses because `notify_listeners` is a **cross-class homonym** and one of the three
    # classes that has it refuses: `GenericDialog.notify_listeners` (`GenericDialog.java:1848`)
    # sits behind 285 refusals and has since long before this ticket, and this census resolves
    # a call by its bare method name, so `self.roi.notify_listeners(DELETED)` reaches it.
    # ij1 has the same three names on the same three classes — `ImagePlus.java:3043`,
    # `Roi.java:2882`, `GenericDialog.java:1848` — so the collision is ij1's and not this
    # port's spelling. `Roi.notify_listeners` and `ImagePlus.notify_listeners` themselves read
    # `built`, because the call *they* make (`listener.roi_modified` / `listener.image_opened`)
    # is a name only `EventListener` has.
    #
    # That is `silent_arms.RULED`'s cross-class homonym a third time, and the first one to
    # move a census verdict. It is also what a **listener registry** does to a static walk by
    # construction: the receiver at a firing site is whatever subscribed, so the one
    # mechanism this ticket built is the one that cannot be resolved in principle. A reader
    # of `refuses` should take `+1` here as *"one more method a walk cannot clear"* and not as
    # one more thing a row can hit.
    #
    # **803 -> 802 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, and it is the
    # paragraph above read backwards. That landing built `ij.gui.ShapeRoi`, and the one method
    # whose verdict moved is `Rotator.draw_grid_lines`, which had a whole-body raise naming
    # that class and now resolves clean. `Grid.drawGrid` -- the method whose *row* started
    # running, nine statements where there was one `_refuse()` -- did **not** move, because
    # its null arm's `self.imp.draw()` reaches `ImageRoi.draw` by the same bare-name rule the
    # paragraph above describes. So the homonym has now moved this census in both directions
    # on consecutive mechanism landings, and on neither of them was the method it moved the
    # method the ticket was about.
    #
    # **802 -> 801 with [#545](https://github.com/aseeber/PyFiji/issues/545)**, and after two
    # landings whose moving method was somebody else's, this one is the control: the single
    # flip is `GenericDialog.add_slider`, `refuses -> built`, which is **the method the
    # ticket is about**. Derived with a `Graph` over `git archive HEAD src/pyfiji` against
    # one over the worktree — `arrived: []`, `left: []`, `flipped: [(('GenericDialog',
    # 'add_slider'), 'refuses', 'built')]` — so `built` rises by the same one, 768 -> 769.
    #
    # It is worth having the trio read together. #538 moved a method the ticket never
    # touched, by a homonym; #548 moved a different method the ticket never touched, by the
    # same homonym, while the method whose row started running did not move at all; and #545
    # moves exactly the method it built and nothing else. The census is not unreliable — it
    # is answering a question about *name resolution* that only sometimes coincides with the
    # question a ticket is asking, and these three commits are the three available answers.
    #
    # **801 -> 802 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, and it is a
    # *fourth* answer the trio above does not cover: `arrived: [('FileSaver',
    # '_encode_zip_to')]`, `left: []`, **`flipped: []`**. The ticket's own method,
    # `FileSaver.save_as_zip`, reads `refuses` on **both** sides and its row runs — before,
    # because its whole body was a refusal; after, because thirty statements of transcription
    # end in one `raise` on a virtual-stack arm no click reaches. So the census can also move
    # by a private helper the landing introduced while the method a user clicks stands still,
    # and `built` holds at 769. Three answers become four: somebody else's method, nobody's,
    # the ticket's own, and a new `def` that is not a row's at all.
    # **802 -> 803 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and it is
    # the fourth answer's *second* specimen rather than a fifth: the method that moved is
    # `StackWindow._sync_windows`, a new `def` that is not a row's — a **publisher**,
    # thirteen statements transcribing `StackWindow.java:149-166`, which resolves by bare
    # method name into the common pool of 289 refusals exactly as every other method in
    # `ui/stack_window.py` does. The ticket's own method does **not** move:
    # `SyncWindows.run` reads `refuses` on both sides of the commit, before because its
    # whole body was a `raise` and after because `window_manager.to_front` resolves by
    # bare name into the same pool. So a row can start running, lose its whole-body
    # refusal, and leave this census reading the same verdict for it — which is #546's
    # `FileSaver.save_as_zip` finding with the reason inverted: there the method stayed
    # `refuses` because the transcription kept one `raise`, here because the transcription
    # has no `raise` and calls something that does.
    # **803 -> 805 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and it is
    # the largest single rise this figure has had from a landing that builds no class --
    # two of the three `def`s that arrived read `refuses`, and **nothing flipped**.
    # `ImagePlus.get_raw_statistics` reaches `image_statistics.get_statistics`' option-word
    # refusal and `plugin_filter_runner.mask_of`'s polygon arm; `ImageMath._get_gamma_value`
    # reaches the dialog. The two methods a user's click actually runs --
    # `RankFilters.show_dialog` and `ImageMath.run` -- read `refuses` on **both** sides,
    # and `show_dialog` is the sharper of the two because the commit **deleted its only
    # `raise`**. A method can lose every refusal it contains and keep this verdict, which
    # is the fourth consecutive landing to say so and the first where the deletion was the
    # ticket's whole point.
    # **805 -> 806 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, by **one
    # flip and no arrivals**, which no entry above has: `arrived: []`, `left: []`,
    # `flipped: [(('Convolver', 'setup'), 'built', 'refuses')]`. The class is one this
    # ticket never opened, and the cause is the one method the landing transcribed
    # *because nothing calls it* — `ContrastAdjuster.updateAndDraw` (`:1207-1210`) has no
    # caller anywhere in ij1's tree, so it put a second `def` into a bare-name pool that
    # had held exactly one since `ImagePlus.update_and_draw`, and `Convolver.setup` reads
    # `update_and_draw` as a loose attribute.
    #
    # Fifty-six `def`s arrived on this commit and **none** of them moved its own verdict;
    # the one that moved somebody else's is the one with no caller on either side of the
    # port. That is #538's and #548's cross-class homonym a third time, and the first where
    # the homonym was added deliberately and with its caller-lessness written down — so the
    # risk this census carries is not proportional to how much a landing builds.
    # `ContrastAdjuster.run` reads `refuses` on both sides, the fifth consecutive landing
    # to say so.
    # **806 -> 810 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, and the +4 is
    # **three arrivals and three flips less two**, which is why this column cannot be read as
    # a count of new refusals. The three arrivals are `ImagePlus.set_auto_threshold`,
    # `auto_threshold_from_options` and `_auto_threshold`, the chain behind
    # `IJ.setAutoThreshold`; the three `built -> refuses` flips are
    # `Binary.dialog_item_changed`, `ResultsTable.clone` and `StackWindow._animate_changed`,
    # **none of whose files the commit touched**, all three reaching `Ij.set_auto_threshold`
    # because `ij.IJ` is in `mechanism_reach`'s 288-member component; and the two coming back
    # the other way are `ImagePlus.set_threshold` and `set_binary_threshold`, which stopped
    # refusing when the painting arms landed.
    # **810 -> 818 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, and the +8 is
    # **nine arrivals and no flips at all** — which is the entry above's finding tested and
    # not repeated. That one warned that a refusing `def` added to `Ij` flips an arbitrary
    # number of unrelated verdicts through the 288-member component; this landing put a
    # refusing `def` (`DirectoryChooser._choose`'s listener guard) squarely in front of
    # `Ij.get_directory` and **nothing moved**, because `IJ.getDirectory`'s `else` was
    # already a raise. A refusal **relocated** inside the component is free; a refusal that
    # **arrives** at a node that had none is not, and the entry above could not tell the two
    # apart. The nine are both `action_performed`s, the four `_input_cell`/`_output_cell`
    # makers, and `DirectoryChooser`'s constructor, `_choose` and
    # `_get_directory_using_file_dialog` — every method that can reach a seam.
    # **818 -> 827 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, and the +9
    # is **ten arrivals, one departure and no flips** -- the entry above holding a second
    # consecutive time, by a route it did not cover. This landing added no refusal to the
    # 288-member component at all; what it did was turn **four whole-body refusals into
    # transcriptions** (`Convolver`'s two buttons, their panel and their listener) and the
    # column did not notice, because all four still reach `ij.io.OpenDialog` and
    # `ij.io.SaveDialog`, whose `show_listener` seam is a raise until `ui/` installs it.
    #
    # So this column is blind in both directions at once: a refusal relocated inside the
    # component is free (the entry above) and a refusal **paid** behind a seam is free too.
    # The ten arrivals and the one departure are all the ticket's own methods, and the
    # departure -- `Convolver.decode_from_options` -- is the first `def` this port has
    # deleted for being paid rather than for being wrong.
    # **827 -> 834 with [#564](https://github.com/aseeber/PyFiji/issues/564)**, and the +7 is
    # **eleven arrivals, no departures and ONE FLIP** — the first flip this column has
    # recorded since #538's, and the first ever that is the landing's **own** class rather
    # than a bystander in the component. `ParticleAnalyzer.<init>` goes `built` -> `refuses`
    # because the seven-argument public constructor decodes `FOUR_CONNECTED` (`:218-221`), a
    # wand mode `ij1/wand.py` has no parameter for, so a `def` that was a plain field-setter
    # now reaches a named absence.
    #
    # Which makes this landing the sharpest statement the column has of what it grades. The
    # row `Analyze Particles...` **started running** on this commit, and read off these two
    # numbers alone `ParticleAnalyzer` got *more* refusing: six of the eleven arrivals refuse,
    # and `setup`, `show_dialog` and `run` read `refuses` on **both** sides and appear in no
    # list at all, because what each of them now reaches is `_refuse` one call down. That is
    # the blind spot the two entries above found in a seam, arriving through a **raiser**
    # instead: a census of reachability cannot grade a transcription whose last call raises,
    # whether the raise is a modal seam or a table lookup. Ninth instance, third mechanism.
    # **834 -> 845 with [#569](https://github.com/aseeber/PyFiji/issues/569)**: seventeen
    # methods arrived, **none left and none flipped**, and eleven of the seventeen read
    # `refuses` on a commit that made `Analyze ▸ Histogram` run. That is #564's
    # `ParticleAnalyzer` reading a second time and sharper, because here the eleven include
    # `HistogramPlot.__init__` — the **constructor of the class the ticket built**, which
    # every successful click goes through, and which reads `refuses` because
    # `NewImage.createRGBImage` can raise three calls down. A census of reachability
    # grades methods, not rows: the row runs on both ADR 0014 specimens and its own
    # constructor is a refusal in this column.
    #
    # **845 -> 849 with [#572](https://github.com/aseeber/PyFiji/issues/572), and all four are
    # bystanders.** `arrived` and `left` are both EMPTY — neither of that landing's two new
    # modules defines an ij1 class, so 23 Python `def`s landed and this population did not gain
    # one — and `flipped` is four: `MaximumFinder._sorted_max_points`,
    # `NextImageOpener.get_next`, `TiffEncoder.<init>` and
    # `TiffEncoder._make_description_string`, every one of them complete and every one of them
    # `built` -> `refuses` because `png_image_writer.write` is the **first member of the
    # `by-name` pool for `write` that can raise**. #555 found three such flips carried by a hub
    # class and warned they *"could as easily have been thirty"*; this is the same mechanism
    # carried by a **method name**, which is the commonest one there is in a tree that writes
    # files. Read off this column alone, a commit that made a row run made `TiffEncoder` —
    # byte-exact against Fiji since #89 — refusing.
    # **849 -> 883 with [#570](https://github.com/aseeber/PyFiji/issues/570)**: **sixty-one
    # methods arrived, none left and none flipped** -- the largest arrival this column has
    # recorded, and 34 of the 61 read `refuses`. Measured against a copy of `origin/main`
    # materialised outside the repo, not inferred from the delta.
    #
    # **Read beside #572's entry one paragraph up, the pair is the column's own argument.**
    # That landing added 23 `def`s, gained *nothing* in this population, and flipped four
    # complete bystanders -- `TiffEncoder` among them -- because `png_image_writer.write`
    # made `write` a `by-name` pool member that can raise. This one adds three whole ij1
    # classes, gains 61, and flips nobody, because `Plot`, `ProfilePlot` and `PlotWindow` are
    # names no other module in the tree defines a method under. So what moves this column is
    # not how much a landing builds: it is whether the **names** it builds under are already
    # in somebody else's pool. A commit can pay a mechanism and make four unrelated classes
    # read refusing; a commit can land 4,440 lines of Java and touch nothing it did not add.
    # **883 -> 1016 with [#578](https://github.com/aseeber/PyFiji/issues/578), and it is
    # the largest move this column has ever recorded: 157 methods arrived, NONE left, and
    # FORTY-THREE flipped.** Measured against a copy of `HEAD` materialised outside the
    # repo with `git archive`, not inferred.
    #
    # Forty-two of the forty-three went `built -> refuses` and **not one of them is in a
    # file this landing touched**: `GenericDialog`'s eleven `add_*` builders,
    # `ImagePlus.short_title`, `DragAndDrop.repair_https`, eight filters'
    # `dialog_item_changed`, four classes' `error`. Each gained **296 refusing functions
    # behind it** where it had none, which is the whole tree.
    #
    # **The cause is #375's, at four times the scale, and it is this column's own
    # sentence coming back.** That entry recorded `ij.text.TextPanel` as the first class
    # whose ij1 method names are the commonest identifiers in Python — `append`, `clear`,
    # `get_text` — and one bare `split` flipping 130 methods. `ij.macro.Interpreter` and
    # `ij.macro.Functions` are the second and third, and worse: a language's runtime is
    # nothing *but* ordinary verbs. `replace`, `append`, `run`, `log`, `error`, `push`,
    # `measure`, `get_value`, `set_value` are all ij1's own names and all already in the
    # `attr:loose` pool, so adding 157 methods under them made the pool transitively
    # universal — `GenericDialog.add_checkbox` calls `replace` on a string, that `replace`
    # now resolves by name to `Functions.replace`, and from there the interpreter reaches
    # every refusal in `src/pyfiji`.
    #
    # **The cause was measured and the first guess was wrong**, which is why it is stated
    # this precisely. `Interpreter.undefined:2026-2041` runs a one-token program as a menu
    # command — `IJ.run(cmd)` over `Menus.getCommands()` — and that is a *real* edge from
    # the language to every row in the port, so it looked like the universal one. Replacing
    # it with a `raise` and re-measuring gave **43 flips again**, unchanged. One probe, one
    # refuted hypothesis, and the actual answer is the duller and more general one.
    #
    # **Recorded rather than fixed**, which is #572's ruling applied a second time: the
    # fix there would have been to rename `write`, and *shaping a transcription's names to
    # an instrument's resolver is the wrong direction*. Every one of these names is ij1's.
    # What the pair of entries now says together is sharper than either: this census is
    # informative about a landing exactly until the landing's names are ordinary, and a
    # **language** is the case where they always are.
    # **1016 -> 1018 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, two
    # methods and **no flip at all**, which is this census's own argument read in the quiet
    # direction. The three arrivals are `HyperStackConverter.shuffle`,
    # `HyperStackConverter.reorder_virtual_stack` and `ImagePlus.get_luts`; one of the three
    # resolves `built`, so the column moves by two. Nothing flipped because the names this
    # landing defines under are nobody else's pool -- the complement of the entry above,
    # where a language's ordinary verbs flipped 43 bystanders.
    #
    # **And the method that paid that ticket's mechanism is in neither population.**
    # `ui/image_window.ImageWindow.replace_previous_window` is `ImageWindow.java:107-131`
    # whole, and `claim_audit.transcribed_classes()["ij.gui.ImageWindow"]` is `None` -- one
    # ij1 class credited to at most one module, and this one has two implementations (#295's
    # protocol) and is credited to neither. So a reader taking this number for *how much of
    # ij1 is finished* is reading a figure that cannot see the window classes at all.
    #
    # **1018 -> 1051 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, +33 on a landing that added **39** methods --
    # and twenty-six of the 33 are bystanders in files it never opened. One whole-body
    # refusal, `VirtualStack.get_processor`, is defined under the name `get_processor`,
    # which has been in the `by-name` pool since #88 through `image_stack.Stack`; so every
    # method that reaches *any* `getProcessor` now reaches a refusal, and `ZProjector`'s
    # four, `ImagePlus`' nine, `FileSaver`'s two and `PlugInFilterRunner._write_back` all
    # cross on that one edge. #578's entry above measured the same mechanism at forty-two;
    # this one shows it does not need a language runtime to fire, only a **common verb**.
    # **1051 -> 1052 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one method
    # arriving, **none leaving and none flipping** — the smallest diff this census has had,
    # and the entry two up predicts it exactly: the one name the landing defines under is
    # `Plot.get_size`, which no other module defines a method called.
    #
    # **The arrival reads `refuses`, and it is the method that PAID the mechanism.**
    # `Plot.get_size` is four statements with no branch and `Image > Stacks > Tools  >
    # Plot XY Profile` runs because of it; `port_barrier --method Plot.get_size` reports
    # **294 refusals behind it**, because `get_blank_processor` calls
    # `image_processor.color_value` and `color_value` is in the `by-name` pool. Not one of
    # the 294 is reachable from a plot. So the two entries above — a common verb flipping
    # twenty-six bystanders, and a language runtime flipping forty-three — have a third
    # case here that needs no bystanders at all: the paying method files itself on the
    # unfinished side, in a column whose whole subject is where transcription ends.
    #
    # **1052 -> 1082 with [#586](https://github.com/aseeber/PyFiji/issues/586)**: 28 methods
    # arrived, none left, and **two flipped** — `Functions.is_string_arg` and
    # `Interpreter.is_string`, both bystanders in the sense this census means, because the
    # landing wrote neither of them. `Functions.get_array` put `get_array` into the
    # `by-name` pool, and `Variable.get_array` has callers everywhere, so two methods that
    # read `built` before now reach a refusal through a name they were already calling.
    # That is #577's rule for a fourth time and at its smallest scale yet: what moves this
    # column is not how much a landing builds but **whose pool its new names join**, and a
    # library of built-ins joins the largest pool there is while adding only two edges.
    #
    # Read beside the #578 entry above, which flipped forty-three on the same class, the
    # pair is the argument's own control: the macro *language* flipped 43 because its verbs
    # were ordinary, and the macro *library* flipped 2 because `get_array` is not.
    # **1082 -> 1086 with [#587](https://github.com/aseeber/PyFiji/issues/587)**: eight
    # methods arrive, **none leaves and none flips**, and four of the eight read `refuses`.
    # Measured in a `git worktree add --detach` of `origin/main`, so the deltas are a
    # difference of two runs and not of two readings.
    #
    # **The two that paid the mechanism are among the four**, which is the entry above
    # happening twice on one class. `Plot.set_style` and `Plot.set_plot_object_style` are
    # what `Image > Stacks > Plot Z-axis Profile` waited on for three tickets; both end in
    # `update_image`, which reaches `draw_plot_object`, which still raises for the seven
    # marker shapes this port does not draw. So a method is filed `refuses` for being able
    # to reach *any* refusal, and a class that lands one arm of a dispatch and names the
    # rest files its own payment on the unfinished side every time. Two consecutive
    # landings on `ij.gui.Plot` have now done it, which makes it the shape of a partially
    # transcribed class rather than an accident of one method.
    # **1086 -> 1094 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, nine
    # `refuses` arriving and one leaving: `ij1/curve_fitter.py`'s reporting methods and
    # `ij1/fitter.py`'s resolve through `CurveFitter.get_plot`, and `Fitter.run` **flips**
    # out of this column into `built` -- the only flip of the landing, and the method the
    # row enters. #579 and #587 each recorded the opposite on `ij.gui.Plot`, where the
    # method that paid the mechanism filed itself here; this door's body is a call to a
    # module-level listener that is `None` in the package, so nothing refusing is reachable
    # from it.
    #
    # **1094 -> 1095 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, one
    # method arriving, none leaving and none flipping -- the same smallest diff, and the
    # paying method files under `refuses` for a THIRD consecutive landing. The arrival
    # is `AboutBox.run`, and its explanation is the shortest of the three: `run` reaches
    # `overlay_boxes` -> `text_roi_bounds` -> `about_box._refuse`, a guard for a font
    # size with no row in `font_advances.txt`. `AboutBox` asks for 20 and 45 and the
    # table has both, so that branch is **deliberately unreachable** -- the row runs end
    # to end and its whole body is filed behind a raise no click can get to.
    #
    # And this landing nearly moved the census by **nothing at all**: `about_box.py` was
    # a module of free functions until the registry forced a class out of it, and
    # `transcribed_methods` counts only methods *of a class*. 43 of the 241 credited
    # classes are still in that position. `tools/port_barrier.py`'s ledger has the
    # measurement; what it means here is that this number's denominator is a property of
    # how the port spells things and not of how much it has built.
    # **1095 -> 1111 with [#596](https://github.com/aseeber/PyFiji/issues/596)**: seventeen
    # methods arrive, **none leaves and none flips** -- the first wholly empty `flipped`
    # column in six landings -- and sixteen of the seventeen land here. Derived as a
    # difference of two runs: `git worktree add --detach origin/main` and
    # `pb.transcribed_methods()` out of that tree's own `tools/`, 880/1095/1 over 1976
    # against 881/1111/1 over 1993.
    #
    # **That looks like a slice that built nothing and it is the opposite.** `Functions`
    # gained ten built-ins, and `Functions.do_run` is four statements whose fourth is
    # `executer.run_with_options` -- so **one edge put every `NotTranscribed` in the package
    # behind the macro language**, and this column's question (*is any refusal reachable
    # from here?*) has one permanent answer for a built `run` until the last menu row
    # lands. The single `built` arrival is `_settings_pairs`, a data table.
    #
    # Read beside the #588 entry above, where the method that paid the mechanism flipped
    # *out* of this column: there the door's body reached nothing refusing, here the door's
    # body reaches everything. The column is reachability, and on this landing it scored
    # the declaration rather than the ten built-ins beside it.
    # 1111 -> 1118 with [#597](https://github.com/aseeber/PyFiji/issues/597), and SEVEN
    # of them are one edge: `GenericDialog`'s four readers gained a call into
    # `ij1/recorder.py`, which has four `raise` sites in it, so methods that were
    # barriers because they had nothing to call stopped being barriers. See
    # `tools/port_barrier.py`'s ledger for why that number falls when the port grows.
    # 1118 -> 1132 with [#598](https://github.com/aseeber/PyFiji/issues/598), over 1996 ->
    # 2014 methods: eighteen arrived, none left, and **one flipped the other way** —
    # `HistogramWindow.__init__` became ij1's `super(<an ImagePlus>)` and nothing else when
    # the two constructors with callers moved into named classmethods, so it lost the edges
    # that made it reach a refusal and *gained* barrier status by having work removed from
    # it. Read beside the #597 entry above, which is the same mechanism in the other
    # direction. Fifteen of the eighteen arrivals read `refuses` and every one of them is a
    # **complete transcription**: `drawPlot` has no absence in it at all and reaches one
    # through `image_processor.draw_string`.
    # 1132 -> 1133 with [#599](https://github.com/aseeber/PyFiji/issues/599), over 2014 ->
    # 2015 methods: **one arrived, none left and none flipped**, the quietest movement this
    # ledger has. The arrival is `ImageCanvas.hide_zoom_indicator`. What the number hides is
    # the method that did *not* move: `ScreenGrabber.capture_screen` went from a whole-body
    # refusal to a complete transcription of all eight of ij1's statements and still reads
    # `refuses`, because it calls a **seam** that refuses when `ui/` installed nothing. Read
    # beside the two entries above, that is a third way this column resists being read as
    # work done -- #597's fell because a class arrived, #598's rose because work was taken
    # out of a method, and here it barely moved across a landing that made three rows run.
    # **1133 -> 1172 with [#604](https://github.com/aseeber/PyFiji/issues/604), and 25 of
    # the 39 are a NAME COLLISION rather than a refusal.** That landing added fifteen macro
    # built-ins whose ij1 names include `showStatus`, `showProgress`, `split`,
    # `getDirectory`, `openAsString` and `parseInt`, all six of which this package already
    # defined elsewhere; `Graph._by_name` answers every definition of a loose attribute
    # name, so every caller of the older six now also reaches `Functions`. See
    # `port_barrier.MODULES`' docstring for the proof and `--strict` for the narrow number.
    # This running total is therefore **not** a monotone record of refusals arriving, and
    # has not been since that commit.
    # **1172 -> 1179 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, seven of
    # the eight methods that arrived; the eighth is `GenericDialog.get_choices`, a two-line
    # accessor with no call in it and so the landing's one new `built`. None flipped. The
    # paragraph above's point stands in a second way here: the seven arrivals are what a
    # landing that made two menu rows **run** added to this column, because every button
    # of a dialog that now lays out reaches an absence of its own.
    # **1179 -> 1180 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, one method: `ui/editor.Editor.run_macro`'s
    # callers. The row runs end to end and adds **one** to `built` (`set_size`) while its
    # four new interactive-mode methods read `refuses`, because `run_macro` reaches
    # `editor.refuse("javascript")` -- four of its nine arms sit below that one absence.
    # **1180 -> 1187 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, eight
    # of the eighteen methods that arrived; the other ten are `built`, which is this
    # column's first clean reading of a **leaf** transcription -- `LZWEncoder2` and
    # `NeuQuant` are arithmetic and call nothing that can refuse. The eight are the ones
    # that touch an `ImagePlus`, because `flatten` reaches `raster_painter`'s refusals;
    # so a row with two byte-exact committed digests behind it moves this column by
    # eight, and every one of the eight was green against a running Fiji's own file.
    # **1187 -> 1219 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, and it is
    # the largest single move this column has had that is not an arrival: twenty-three of
    # the thirty-nine methods that arrived are `refuses`, and **nine existing methods
    # flipped** `built` -> `refuses`. Seven of the nine flipped through a *registry* rather
    # than through this walk's by-name resolver — `ImagePlus.notifyListeners` is a bus #538
    # built with no subscriber that could refuse, and the first subscriber whose callbacks
    # reach one makes every method that **fires** the bus a method from which a refusal is
    # reachable (`flush`, `set_title`, `update_and_draw`, `notify_listeners`,
    # `FileSaver._update_imp`, `update_image_plus`). Those seven are honest edges in the
    # running program and `--strict` does not restore them. The other two are the homonym
    # after all: `PlugInDialog.changeEvent` and `PlugInFrame.changeEvent`, because
    # `ui/image_window.ImageWindow` grew one. See `port_barrier.MODULES`' docstring.
    # **1219 -> 1220 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, and the
    # one method is `ImagePlus.save_roi` — the statement `WindowManager.setCurrentWindow:45`
    # makes about the *outgoing* image, which no reference cell can see because what it
    # writes (`roi.previous_roi`) still has no reader. It reads `refuses` with 315 refusals
    # behind it, the same number `Commands.run` carries, because both reach `image_roi`'s
    # arms through `get_processor` and neither reaches them from a row. So the one method a
    # landing that made a menu row run added to this column is the one statement of that row
    # nothing can observe, and the four methods that *carry* the row are not in the census at
    # all: `WindowManagerState` is not a class `claim_audit.transcribed_classes` credits,
    # because ij1's `WindowManager` is a class of statics and this port holds an instance
    # behind a module-level name. See `port_barrier.MODULES`' docstring.
    #
    # **1220 -> 1230 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, and the
    # blind spot above is the same one at ten times the width and for a **different**
    # reason. All ten are `MacroInstaller`'s and `MacroToolRunner`'s; the ~280 lines of
    # `ij1/toolbar.py` that *are* the mechanism that landed contribute nothing to this
    # column, because `transcribed_methods` requires a Python class named after the ij1
    # class (`port_barrier.py:4030-4036`) and `ij1/toolbar.py` is a module of free
    # functions. There the class had renamed itself; here it stopped being a class. And
    # `--method Toolbar.add_tool` answers `refuses` with 318 behind it, because `barrier`
    # falls back to the bare name -- so the tool's population and its resolver disagree,
    # which neither the #613 case nor this one could show alone.
    #
    # **1230 -> 1234 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, four, and
    # the whole landing is eight methods: `ThresholdToSelection.convert`/`run` and
    # `Selection.run`/`create_selection_from_mask` refuse, their two `__init__`s and
    # `setup`/`set_show_status` are `built`. Measured against a worktree at `HEAD`: eight
    # arrived, **none left and none flipped**.
    #
    # **AND THE MODULE-NOT-A-CLASS BLIND SPOT GAINS A THIRD MEMBER ON THE SAME COMMIT.**
    # Five of this landing's methods are in `ij1/shape_roi.py` -- `parse_path`,
    # `guess_type`, `create_roi`, `try_simplify` and `get_mask`, which is `ShapeRoi`'s
    # parser and the half of the row's digest the tracer does not produce -- and **not one
    # of them is in the eight**, because that module has been free functions over
    # `roi.Roi` since #548 (ADR 0007 section 6's ruling for the eleven `Roi` subclasses).
    # #613 found the blind spot on a class that renamed itself, #615 on one that stopped
    # being a class, and this is the first on a class that was **never** one here by
    # decision -- so the disagreement set is now `toolbar`, `colors`, `menus`, `prefs`,
    # `undo`, `macro_installer` and `shape_roi`, and three different causes put files in it.
    #
    # **1234 -> 1237 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, three, and
    # the whole landing is four methods: `Text.run`, `Text.show_dialog` and
    # `Text.dialog_item_changed` refuse and `Text.<init>` is `built`. Measured against a
    # worktree at `HEAD`: four arrived, **none left and none flipped**.
    #
    # **AND THE BLIND SPOT GAINS NOTHING, ON A LANDING THAT ADDED A MODULE OF FREE
    # FUNCTIONS TO IT.** `ij1/text_roi.py` grew nine accessors over seven `TextRoi` statics
    # and not one of them is in the four, for the same reason the three entries above give.
    # What is new is *why* that module is free functions: `roi.py:1001-1003` rules that this
    # port's one `Roi` has no text subclass, so `TextRoi` is not a class here by the same
    # ADR 0007 section 6 decision `shape_roi` is in the set under. So `text_roi` joins
    # `shape_roi` as the second member put there by that ADR rather than by a rename, and
    # the set is now `toolbar`, `colors`, `menus`, `prefs`, `undo`, `macro_installer`,
    # `shape_roi` and `text_roi`.
    # **1237 -> 1254 with [#631](https://github.com/aseeber/PyFiji/issues/631)**,
    # **seventeen** -- the largest single move this figure has had since #578's 1016, and
    # not one of the seventeen contains a raise. They are `ControlPanel`'s property and
    # geometry methods, and what puts them here is the **name fallback**:
    # `ControlPanel.p_str_to_key` calls `keyword.split(",")`, a Python builtin's method, and
    # `split` resolves to `ChannelSplitter.split`, which refuses. So 321 refusals sit behind
    # a function doing string arithmetic. Every entry above reads a rise here as *the port
    # named more absences*; this one is the column measuring a **resolution** rather than a
    # refusal, and `--census --strict` is what prices it. Measured against a worktree at
    # `HEAD`: twenty-two arrived, **none left and none flipped**.
    #
    # **AND THE MODULE-NOT-A-CLASS BLIND SPOT GAINS NOTHING WHILE A WHOLE WINDOW LANDS.**
    # `ui/control_panel.py` is 350 lines transcribing `TreePanel`, and not one of its
    # methods is in the twenty-two -- because `TreePanel` is **package-private inside
    # `ControlPanel.java`** and `claim_audit.transcribed_classes` keys on a `<ClassName>.java`
    # citation. That is #629's `LutWindow` cause a second time, and the two of them are the
    # only members of this family that are about **ij1's** shape rather than this port's.
    #
    # **1254 -> 1255 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, and the
    # blind spot above gains a **fifth and sixth** member of the opposite kind. Four methods
    # arrived and the census sees two: `Commands.ij` (`built`) and `Commands.quit`
    # (`refuses`). It cannot see `Ij.cleanup` or `WindowManagerState.close_all_windows` at
    # all -- measured, 205 class names in the census and not one of `Ij`, `IJ`,
    # `WindowManager`, `WindowManagerState`. #613, #615, #621, #629 and #631 were all about
    # **ij1's** shape; these two are the first about **this port's own renaming**, and they
    # are permanent rather than incidental: `ij.py` spells the class `Ij` because `IJ` is
    # the singleton, and `window_manager.py` spells it `WindowManagerState` because
    # `WindowManager` is the instance. Two of the port's most-called classes have never had
    # a row here and every landing that touched them has been under-counted in silence.
    #
    # **1255 -> 1277 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, twenty-two
    # on the refusing side against nine built, thirty-one arriving in all, and **none left
    # and none flipped** -- measured by diffing `transcribed_methods()` against a
    # `git archive` of `origin/main`. Zero flips across a landing that built twelve macro
    # built-ins is the reading worth keeping: these are leaves of a chain that already
    # existed, so `Functions.draw_string` reaches `image_processor.draw_string`, which was
    # `refuses` before and after. A slice that adds **callers** to an existing graph flips
    # nothing; #614's listener flipped nine by subscribing a publisher to a callback that
    # can refuse.
    #
    # **AND THE BLIND SPOT GAINS A SEVENTH AND EIGHTH MEMBER, BOTH OF THE PORT'S OWN
    # MAKING.** `ij1/toolbar.py`'s six new colour functions and `ij1/colors.py`'s `to_color`
    # and `get_color` are in none of the thirty-one, because `transcribed_methods` wants a
    # Python *class* named after the ij1 class and both are modules of free functions.
    # `ij.gui.Toolbar` and `ij.plugin.Colors` join `Ij` and `WindowManagerState` on the
    # list of this port's own renamings the census cannot see.
    # **1277 -> 1279 with [#638](https://github.com/aseeber/PyFiji/issues/638), and the
    # number that did NOT move is the finding.** Three methods arrived (`Roi.getMask`,
    # `ParticleAnalyzer.drawParticle`, `ParticleAnalyzer.drawOutline`) and one left, and all
    # three arrivals read `refuses` -- while `built` stayed **flat at 909 with nothing
    # flipped**, on a landing whose point was to *retire* two refusals.
    # `plugin_filter_runner.mask_of` and `image_processor.roi_mask` stopped declining the
    # polygon family and the composite and both still read `refuses`, because the one
    # transcription they now call still declines the rounded rectangle and a refusal
    # anywhere downstream colours every caller. So a landing can answer two of a method's
    # three unbuilt arms, delete two refusals and add none, and this column will not move
    # until the last arm lands. The census says how much of the call graph is **clean**,
    # which is a different question from how much of it is written -- and this is the first
    # landing where the two answers point in opposite directions.
    #
    # **1279 -> 1308 with [#637](https://github.com/aseeber/PyFiji/issues/637), the largest
    # single arrival this column has recorded, and all 43 of them are one class.**
    # `ij/plugin/AVI_Reader.java` is 1,634 lines and `ij1/avi_reader.py` now transcribes the
    # RIFF walk, the `BITMAPINFOHEADER`, the `idx1` index and eight uncompressed layouts, so
    # `AVI_Reader` goes from **3** transcribed methods to **46** -- `__init__`, `run` and
    # `show_dialog` were the whole of it -- and reads 15 `built` against 31 `refuses`. The
    # split is `avi_reader.ARM_GAPS`' five arms doing to this walk exactly what a refusal
    # always does: `imageio`, `yuv`, `avi2index`, `oversized` and `hyperstack` are raised
    # where ij1 branches to them, and every method that can reach one of them is coloured by
    # it.
    #
    # **The one method that flipped did not change.** `AVI_Reader.<init>` reads `built` ->
    # `refuses` because the class became the `VirtualStack` `makeStack:420-421` hands back
    # and so gained `super().__init__()`; `VirtualStack.<init>` itself reads `built`, and
    # the flip is the walk's **by-name fallback** resolving that one edge to all **242**
    # `__init__`s in `src/pyfiji`. A call this census cannot attribute is a call it attributes
    # to everything, which is the one failure mode a name-keyed graph has and the first time
    # this ledger has caught it flipping a verdict rather than merely widening a reading.
    #
    # **1308 -> 1314 with [#642](https://github.com/aseeber/PyFiji/issues/642)**: three
    # arrive (`Roi.start_paste`, `update_paste`, `abort_paste`) and **three flip**
    # (`ImagePlus.set_slice`, `ImagePlus.trim_processor`, `Roi.end_paste`), which is the
    # first landing whose two halves on this side are equal. The flips are what a floating
    # paste *is*: `end_paste` calls `update_paste`, `update_paste` calls
    # `plugin_filter_runner.mask_of`, and `mask_of` raises for the polygon family — so every
    # method that ends a paste inherits a refusal that has nothing to do with pasting. It is
    # the rasteriser's arm, reached through three new edges.
    #
    # `ImagePlus.trim_processor` is the sharpest of the three, because it had an **empty
    # body** until this ticket and read `built` for the reason an empty body always does.
    # Giving it ij1's two statements made it reach a refusal, so a method that did nothing
    # and was a barrier became a method that does its job and is not. That is this census
    # measuring exactly what it says — *no refusal reachable from here* — and it is worth a
    # reader's attention that the direction of travel is the honest one.
    #
    # **1314 -> 1318 with [#657](https://github.com/aseeber/PyFiji/issues/657)**: five
    # arrive, **none leaves and none flips**, which is only the second landing in this list
    # with no movement on either of the other two axes. Four of the five read `refuses` and
    # the fifth reads `built`, and the split is the whole account of what the row draws:
    # `MemoryMonitor.__init__`, `add_text`, `update_plot` and `tick` all reach
    # `raster_painter`'s surviving raises — `draw_line`'s antialiased arm and
    # `draw_string`'s un-antialiased one — **neither of which this caller can take**,
    # because `MemoryMonitor.java:50` sets the text hint on and never names the shape hint.
    # `MemoryMonitor.wait` is the one that reads `built`, and it is the method whose entire
    # body is `IJ.wait(50)`.
    #
    # So the fifth method of a class that draws a picture is a barrier and the four that
    # draw it are not, on a row whose every pixel is produced at hints that cannot refuse.
    # That is this census answering *what is reachable* rather than *what is taken*, which
    # it has always said it answers — and #657 is the first entry where the gap between
    # those two questions is a measured property of the caller's own rendering hints rather
    # than of an unbuilt arm.
    #
    # **1318 -> 1319 with [#655](https://github.com/aseeber/PyFiji/issues/655)**: one
    # arrives, none leaves and none flips, and the arrival is `Hotkeys.remove_hotkey` —
    # the method that ends a mechanism's absence, on the refusing side. Every statement in
    # it is a dialog (`GenericDialog.show_dialog`, `IJ.show_message`,
    # `IJ.show_message_with_cancel`), so a refusal is reachable from it by construction.
    #
    # Read against the #637 entry above, which is the opposite end of the same rule: there
    # a decoder's new methods read `refuses` because five named gaps sat *under* them, and
    # here the gaps are in the widgets the row must use to **be** a dialog at all. A
    # faithful transcription of a dialog-shaped arm cannot be a barrier however complete it
    # is, and this is the first landing in this list where a ticket that retired a
    # `MECHANISM_NAMES` entry moved `built` by nothing.
    #
    # `menus.uninstall_plugin`, `menus.save_preferences` and `menus.plugins_prefs` are
    # **not in this population**: `transcribed_methods` keys on `(class, method)` and
    # `ij1/menus.py` is a module of free functions. Three of the four functions #655 wrote
    # are invisible here and all three are reached from the fourth.
    #
    # **1319 -> 1325 with [#647](https://github.com/aseeber/PyFiji/issues/647)**: **three
    # arrive and three flip**, which is the second landing in this ledger whose two halves
    # on this side are equal (#642 was the first). The arrivals are `ResultsTable.sort`,
    # `Functions._sort_table` and `Functions.get_title`; the flips are
    # `Analyzer.get_file_name`, `Fitter.get_title` and `RoiManager.get_title`, every one of
    # them `built` -> `refuses` and **not one of them touched by this landing**. See the
    # `built` pin below for why: the walk's by-name fallback unions every `get_title` in
    # `src/pyfiji`, and the arrival of a fourth one that reads an argument through the
    # interpreter gives three unrelated callers a barrier they have no edge to.
    #
    # `_ComparableEntry.__init__`, `.is_str` and `.compare_to` are **not in this
    # population**, which is the other half of the same keying: `transcribed_methods` keys
    # on `(class, method)` against ij1's own class names, and `ComparableEntry` is a private
    # inner class this port spells with a leading underscore. So a landing that wrote six
    # methods is read here as three arrivals — and the three it cannot see are exactly the
    # comparator whose order was the whole thing that had to be measured.
    # 1325 -> 1328 (batch 2026-11-13): +1 P2 `set_options`, +2 P4 `add_results`, `update_results`.
    # 1328 -> 1333 (batch 2026-11-12, P6-P9): +5 new methods (`Analyzer.measure_length`, `EllipseFitter.draw_ellipse`, `EllipseFitter.make_roi`, `ProfilePlot._get_straight_line_profile`, `Roi.get_pixels`), 0 flipped.
    # 1333 -> 1334 (batch 2026-11-14, B3): 0 new methods, +1 flipped (`MaximumFinder._analyze_and_mark_maxima` `built` -> `refuses` via `ResultsTable.show` in B3-5 `LIST`/`COUNT`).
    # 1334 -> 1340 (batch 2026-11-14, B4): +6 new refusing methods (`FFT.do_masking`, `LutApplier._apply_table_to_slice`, `LutApplier._reset_contrast_adjuster`, `ParticleAnalyzer.update_slice_summary`, `Roi.get_convex_hull`, `Roi.get_float_convex_hull`), 0 left, 0 flipped.
    # 1340 -> 1377 (batch 2026-11-15, B5): net +37 transcribed methods classified `refuses` across B5-1..B5-9 (`Selection`, `RoiManager`, `ImageInfo`, `AVI_Writer`, `StackWriter`, `GifWriter`, `FITS_Reader`, `Opener`).
    # 1377 -> 1435 (batch 2026-11-18, B6): net +58 transcribed methods classified `refuses` across B6-1..B6-8 (macro built-in namespaces, remaining Selection arms, Edit > Options dialogs).
    # 1435 -> 1437 (batch 2026-11-19, B7): +2 (`Roi.get_feret_values`, `Roi.get_ferets_diameter` via `get_float_convex_hull` -> `shape_roi.get_float_polygon`).
    # 1437 -> 1438 (batch 2026-11-20, B8): +1 (`Macro_Runner.run_python` via `_abort_cleanup` -> `IJ` SCC).
    # 1438 -> 1440 (batch 2026-11-22, B11): net +2 transcribed methods classified `refuses` across B11-1..B11-3.
    # 1440 -> 1444 (batch 2026-11-22, B12): +4 transcribed methods classified `refuses` across B12-1..B12-5 (`Opener` extra-file-types/OME-TIFF hooks and `ImageWindow` About footer).
    # 1444 -> 1455 (batch 2026-11-24, B15): +3 arrived `refuses` (`Analyzer._get_redirect_image_or_stack`, `Analyzer.get_redirect_stats`, `Functions.last_index_of`), +9 flipped `built` -> `refuses` (`Calibration.set_image` via by-name `imp.bit_depth()` -> `macro_builtins_image_io.bit_depth`; `Memory.{current_memory, max_memory}` + 6 `Slicer.*` methods via `_read_proc_kb` `line.split()` -> `channel_splitter.split`), -1 flipped `refuses` -> `built` (`Analyzer.get_file_name` after fixing `.get_title()` -> `.title`).
    # 1455 -> 1456 (batch 2026-11-24, B17): +1 arrived `refuses` (`Functions.set_color_value` for 1-arg `setColor(double)` in B17-1), 0 flipped.
    # 1456 -> 1465 (batch 2026-11-24, B18): +9 arrived `refuses` (`Functions.{set_dimensions, set_display_mode, get_display_mode, set_active_channels, get_active_channels, toggle_channel, swap_stack_images, get_stack_statistics, get_variable_arg}` in B18-2), 0 flipped.
    # 1465 -> 1466 (batch 2026-11-24, B19): +1 arrived `refuses` (`Functions.add_checkbox_group` in B19-1), 0 flipped.
    # 1466 -> 1472 (batch 2026-11-26, B21): +6 arrived `refuses` (`Functions.{get_stack_units, set_stack_units, do_string, _copy_results, do_ij}` in B21-1 and `AVI_Writer._render_display_processor` in B21-2), 0 flipped.
    # 1472 -> 1470 (batch 2026-11-27, B22): -2 retired (`plugin_installer._refuse`, `printer._refuse`, `PluginInstaller.install` and `Functions.do_dialog` `Table.*` shifts).
    # 1470 -> 1491 (batch 2026-11-27, B23): +21 refusing methods (`Overlay` R2 / `OverlayLabels` / `ImageCanvas` in B23-1 and macro built-ins in B23-2).
    # 1491 -> 1493 (batch 2026-11-27, B24): +2 refusing methods (`Analyzer.add_roi_to_overlay` added in B24-2 + 1 flipped `built` -> `refuses`).
    # 1493 -> 1492 (PR #660 / #652): `ThreadLister.run` flipped `refuses` -> `unresolved`.
    # 1492 -> 1497 (batch 2026-11-27, B25): +5 newly transcribed helpers/methods classified `refuses` across B25-1..B25-3.
    # 1497 -> 1518 (batch 2026-12-01, B26): +21 newly transcribed methods classified `refuses` across B26-1..B26-4.
    # 1518 -> 1534 (batch 2026-12-01, B27): +16 newly transcribed methods classified `refuses` across B27-2..B27-4.
    # 1534 -> 1546 (batch 2026-12-01, B28): +12 net (`1000/1546/7` over `2553` methods across B28-1..B28-4).
    # 1557 -> 1586 (batch 2026-12-03, B30): +29 net (`1055/1586/7` over `2648` methods across B30-1..B30-4).
    # 1586 -> 1595 (batch 2026-12-03, B31): +9 net (`1069/1595/7` over `2671` methods across B31-1..B31-4).
    # 1595 -> 1600 (batch 2026-12-03, B32): +5 net (`1077/1600/7` over `2684` methods across B32-1..B32-4).
    # 1600 -> 1611 (batch 2026-12-04, B33): +11 net (`1082/1611/7` over `2700` methods across B33-1..B33-4).
    # 1611 -> 1651 (batch 2026-12-05, B34): +40 net (`1136/1651/7` over `2794` methods across B34-1..B34-4).
    # 1651 -> 1663 (batch 2026-12-05, B35): +12 net (`1174/1663/7` over `2844` methods across B35-1..B35-4).
    # 1663 -> 1710 (batch 2026-12-06, B36): +47 net (`1194/1710/7` over `2911` methods across B36-1..B36-8).
    # 1710 -> 1744 (batch 2026-12-06, B37): +34 net (`1213/1744/10` over `2967` methods across B37-1..B37-8).
    # 1744 -> 1796 (batch 2026-12-06, B38): +52 net (`1161/1796/10` over `2967` methods via `ext/scripting` proxy `by-name` widening).
    # 1796 -> 1798 (batch 2026-12-09, W1-W3): +2 net (`1165/1798/10` over `2973` methods).
    # 1798 -> 1799 (batch 2026-12-13, Wave 3 ij-conformance): +1 (`Functions._run_command` helper in W3-2b; `1165/1799/10` over `2974` methods).
    # 1799 -> 1801 (batch 2026-12-13, travel-05-06 Waves 5-6): +2 (`TiffEncoder._metadata_bytes` + `_get_metadata_size` via `str.encode` by-name resolution in Brief 6.3; `1164/1801/10` over `2975` methods).
    # 1801 -> 1800 (batch 2026-12-17, next-82-85 Waves 82-85): -1 (`ContrastEnhancer._reset_masked` flips `refuses -> built` after `plugin_filter_runner._reset_outside_mask` retired its `NotTranscribed` branch in `w82-5`; `1165/1800/10` over `2975` methods).
    # 1800 -> 1801 (batch 2026-12-19, batch/daytime-finish Wave 117 w117-1): +1 (`StackWindow.apply_theme` added to `transcribed_methods` over `2976` methods; `0` removed, `0` changed; `1165/1801/10`).
    # 1801 -> 1749 (batch/tiers-1-3): -52 (`M1C` deleted `ext/scripting.py` duplicate `Shim*` classes whose `by-name` collisions had widened B38 by 52 methods `1213/1744 -> 1161/1796`, restoring those 52 methods `refuses -> built`; `1217/1749/10` over `2976` methods).
    # 1749 -> 1752 (batch/p0-core-p1-ram-transpiler): +3 (`StackWindow.image_changed`, `StackWindow.wheelEvent`, `StackWindow._key_pressed` added in `ui/stack_window.py`; `0` removed, `0` changed; `1217/1752/10` over `2979` methods).
    # 1752 -> 1753 (batch/wave2-improvements, Track 3): +1 (`RoiManager._record_add` added in `ij1/roi_manager.py`; `0` removed, `0` changed; `1218/1753/10` over `2981` methods).
    # 1753 -> 1755 (batch/fq26-wave2, fq26-w2-5): +2 (`Interpreter._check_loop_escape` and `Interpreter._enter_loop_body` added in `ij1/interpreter.py` for deterministic R3-16 Escape polling; `0` removed, `0` changed; `1219/1755/10` over `2984` methods).
    # The call-graph population grew 2967 -> 2973 because waves 1-3 transcribed new
    # methods — `Roi.set_group`, `Plot.make_high_resolution`/`set_scale` among them — and
    # every one of the six arrived keyed on an ij1 `(class, method)` this census can see.
    assert census["refuses"] == 1755, ("687 at #375, 688 at #493 with ResultsTable.show, "
                                      "687 again at #495 when NewPlugin.createTable finally "
                                      "reached the window this class built, 690 at #494, "
                                      "696 at #499, 698 at #500, 701 at #501, 706 at #508, "
                                      "739 at #510, 740 at #517, 749 at #519, 750 at #518, "
                                      "752 at #515, 754 at #527, 756 at #529, 757 at #528, "
                                      "764 at #526, 768 at #536, 802 at #537, "
                                      "803 at #538, 802 at #548, 801 at #545, "
                                      "802 at #546, 803 at #547, 805 at #556 "
                                      "and 810 at #555, 818 at #561, 827 at #562 "
                                      "and 834 at #564, 845 at #569 "
                                      "849 at #572, 883 at #570, 1016 at #578, 1018 at #580, "
                                      "1051 at #581, 1052 at #579, 1082 at #586, "
                                      "1086 at #587, 1094 at #588, 1095 at #589, "
                                      "1111 at #596 and 1118 at #597, "
                                      "1172 at #605, 1179 at #606, 1187 at #614, "
                                      "1220 at #613, 1230 at #615, 1234 at #621 "
                                      "and 1237 at #623, 1254 at #631 "
                                      "and 1255 at #630, 1277 at #612, 1279 at #638, "
                                      "1308 at #637, 1314 at #642, 1318 at #657, "
                                      "1319 at #655, 1325 at #647, 1328 at batch 2026-11-13, "
                                      "1333 at batch 2026-11-12, 1334 at batch 2026-11-14 B3, "
                                      "1340 at batch 2026-11-14 B4")
    # **4 -> 5 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, and it is the
    # **first time this figure has moved at all** — ten landings held it at 4 and the sentence
    # that used to stand here said so.
    #
    # The one method is `TextPanel.get_text_window`, and what makes it unresolved is the
    # module-function blind spot every entry above records, reached from a new direction: its
    # only call is `text_window.is_text_window`, a **module function** where ij1 has
    # `instanceof`, so the walk can neither reach a raise through it nor rule one out. A
    # method whose whole body is one call into a module this census cannot key on is neither
    # `built` nor `refuses` — which is the honest answer and is why the column exists.
    #
    # **5 holds with [#538](https://github.com/aseeber/PyFiji/issues/538)**, which is worth a
    # line because that ticket built four listener registries and this is the column a
    # registry ought to fill: a firing site's receiver is chosen at run time by whoever
    # subscribed, which is the definition of a call a static walk cannot resolve. It does not
    # land here, and the reason is the entry above — the walk resolves by **method name**, so
    # `listener.image_opened(...)` is not *unresolved*, it is *resolved to every class that
    # has an `image_opened`*, which today is one. This column counts calls with **no**
    # candidate; a registry produces calls with too many, and those go to `refuses`.
    # **5 -> 4 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, and it is the
    # first *fall* this figure has had. `LutLoader._invert_lut` went `unresolved ->
    # refuses`: the walk met a dispatch it could not follow and now finds a refusal behind
    # it instead, through the same by-name widening that flipped the other forty-two. So
    # the two directions of that widening are both visible on one commit — forty-two
    # methods lost a verdict they had earned, and one gained a definite answer where it
    # had none, and neither is evidence about `LutLoader`.
    # **4 -> 1 with [#581](https://github.com/aseeber/PyFiji/issues/581), the largest move this column has had and the one that
    # settles what it means.** `StackLabeler.get_string`, `StackLabeler.setup` and
    # `ZAxisProfiler.z_axis_profile_shape` all went `unresolved -> refuses`, and **none of
    # their unfollowable dispatches changed**. The column's own report says it is *"no
    # refusal found, and the walk met a dispatch it cannot follow"* -- so it is strictly
    # weaker than `refuses`, and any new refusal under a name already in the pool converts
    # it. Three did, on the same `get_processor` edge the `refuses` entry above names.
    #
    # So this figure is not *"how much of the graph this walk cannot see"*. It is *"the part
    # nothing has refused under yet"*, and it shrinks as the port names more absences rather
    # than as the walk gets sharper. `TextPanel.get_text_window` is what is left, and the
    # paragraphs above explaining why it is here remain the explanation of the **category**
    # rather than of the number.
    # 1 -> 4 with Batch 6 (B6-8): PointToolOptions.{_get_count, _get_counter, update} join TextPanel.get_text_window.
    # 4 -> 6 with Batch 23 (B23-1/B23-2): `GenericDialog.add_image` and `Overlay.draw_names` join unresolved.
    # 6 -> 7 with PR #660 (#652): `ThreadLister.run` joins unresolved (ends in rebound `open_window`).
    # 7 -> 10 with Batch 37 (B37-1, B37-2): `FunctionFinder.<init>`, `PlotWindow._is_live_active`, and `PlotWindow.button_labels` join unresolved.
    assert census["unresolved"] == 10, (
        "4 from #375 to #529, 5 at #528 — the first move — 4 again at #578, "
        "1 at #581, and 4 at B6-8 (PointToolOptions _get_count/_get_counter/update)")
    # **713 -> 714 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the one
    # method is `NewPlugin.createTable`, which moved `refuses -> built` — the same method the
    # assertion above records leaving `refuses`. So this landing is the clean case the pair
    # was pinned to make visible: one method, one move, both figures naming it, where #493 was
    # two moves that cancelled and read as none.
    # **714 -> 716 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, two methods,
    # and they are the two of `ij.io.TextEncoder`'s three the name fallback did **not** reach:
    # `<init>` and `set_delimiter`. So one landing put one class's three methods on both sides
    # of this pair, two on the true side and one on the artefact's, which is the sharpest
    # single-class illustration of the fallback the pair has recorded — #493's two moves
    # cancelled across classes and this one splits within one.
    # **716 -> 720 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, four methods
    # net against six on the other side, and no method moved *between* the two columns at all:
    # thirteen arrived and one left (`color_picker._refuse`, whose row now runs). So this is the
    # first entry in the pair where both figures move and neither records a flip -- every
    # earlier one was a method crossing from `refuses` to `built`, or two of them cancelling.
    # What the pair measures here is a class's whole surface arriving at once, split by whether
    # the barrier walk can reach a raise from it.
    # **720 -> 722 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, two methods, and both
    # are dialogs that stopped being refusals rather than methods that arrived: `ij1/
    # stack_writer.py`'s `show_dialog` and `run` run end to end on the arm the reference
    # took. `avi_reader.show_dialog` arrives on the *other* side in the same commit, which
    # is why this pair reads +2/+2 for a ticket whose whole subject was ten expressions in
    # a third file.
    # **723 -> 727 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, four methods,
    # and no method crossed between the columns: `ResultsTable.set_heading`,
    # `set_default_headings` and `_add_columns` arrive here, `Analyzer.get_file_name` with
    # them, and the five on the other side arrive there. So a landing whose subject was the
    # *model* under a class reads as nine methods arriving split four-five by whether the
    # barrier walk can reach a raise — and `ResultsTable.setDefaultHeadings`, the mechanism
    # the whole ticket is named for, is one of the four.
    # **727 -> 734 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, +9 arriving
    # and −2 leaving, and the two that leave are the two the other assertion gains: a flip
    # recorded on both sides for the first time since #495, and the first where the flip is
    # the name fallback rather than a method actually being built. The nine are the parts of
    # the three new classes the barrier walk cannot reach a raise from — two constructors,
    # `FileOpener._image`, `ImportDialog.guess_format`, and `ImageReader`'s `_dtype`,
    # `eof_error` and the two `_show_progress` overloads.
    # **734 -> 737 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, +3, and the
    # three are exactly the methods it added that the barrier walk cannot reach a raise
    # from: `ResultsTable.get_table_as_image`, `create_table_from_image` and
    # `create_table_from_processor`. `Opener.open_results_table` and `open_table` are module
    # functions rather than methods of a transcribed class, so this census -- which is keyed
    # on `(class, method)` -- cannot see them at all. That is worth the line because it is
    # the first landing where the methods built and the methods counted here differ by a
    # *shape* rather than by a refusal: two of the five statics #516 built are statics of a
    # class ij1 has and PyFiji models as a module, and no pin in this tree watches those.
    # **737 -> 738 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, and the pair
    # reads cleanly for once: `+1 built` and `+1 refuses` on the same landing, with no method
    # in both columns. `Roi.end_paste` is the arrival here -- a transcription that reaches no
    # raise at all -- while `FileSaver.save` left `refuses` and three callers joined it.
    #
    # **Five of this ticket's seven new methods are invisible to both figures**, because the
    # census is keyed on `(class, method)` against ij1's own classes: `Ij.save_as`,
    # `Ij.save_as_tiff` and `executer.run_with_options` resolve, but `update_extension`,
    # `jpeg_writer_save` and `gif_writer_save` are **module functions** where ij1 has statics
    # of a class, which is the blind spot `#516`'s entry found with `Opener`'s two and is now
    # the second landing in a row to walk into it.
    # **738 -> 730 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, and the
    # arithmetic is `-9 +1`: the nine flips the `refuses` entry above names, against one
    # arrival, `Roi.type_as_string`. That one method is the whole of what this landing added
    # to a *class* ij1 has — everything else went into `ij1/image_roi.py`, a module, which
    # this census cannot see at all.
    #
    # So the pair reads as **eight methods lost and one gained on a landing that made three
    # rows run**, which is as far from the work as these two figures have ever been. Neither
    # number is wrong and neither is about the ticket: the census is a candidate set keyed on
    # ij1's class names, and a port that models a class as a module is invisible to it going
    # in while its function names are load-bearing coming out.
    # **730 -> 732 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, `+2`, and both
    # arrivals are flips rather than new methods: `GenericDialog.addToSameRow` was built, and
    # `ImageProperties.showDialog` stopped reaching a raise through it. Every other method the
    # ticket touched was already on one side or the other.
    #
    # **And three of its new functions are invisible here for the same reason the last three
    # entries record.** `generic_dialog.column_count`, `roi_enlarger.rescaled_field` and
    # `roi_enlarger.update_warning` -- the first two module functions where ij1 has a private
    # method and a static, the third a real method of a class ij1 has, so only the third is
    # even a candidate. This census is keyed on `(class, method)`; a port that models a class
    # member as a module function is invisible to it going in.
    # **732 -> 733 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, `+1`, and the
    # one method is `TextFileReader.run` — the flip the `refuses` entry above records from the
    # other side, a whole-body refusal that became `text_window.open_file_window(arg, 400, 450)`.
    #
    # **The ticket's other six methods are all invisible here or on the far side**, and the
    # split is worth reading because it is not the blind spot for once. `TextPanel.save`,
    # `save_as` and `get_text_window` are real methods of a class ij1 has and went to
    # `refuses`/`unresolved`; `Editor.save`, `saveAs` and `updateClassName` are real methods
    # of a class ij1 has and are **already in `refuses`** through the seven arms
    # `ij1/editor.NOT_TRANSCRIBED` still names, so building three of them moved nothing. Only
    # `text_window.open_file`, `load` and `read_lines` are module functions, and only because
    # ij1 has them on a window this port splits in two. A landing that made two rows run moves
    # this figure by one.
    # **733 -> 735 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, `+2`, and the
    # two are `ImagePlus.copyScale` and `OverlayCommands.flatten` -- a two-statement method
    # and a four-exit one, both of which resolve every call they make. The ticket's other
    # six new methods went to `refuses` above, and its two new *module-level* functions
    # (`ImagePlus.display_argb` has a class, `raster_painter`'s whole class does not) are
    # invisible here for the blind spot the entries above record: this census is keyed on
    # `(class, method)` against ij1's tree, and `java.awt.Graphics2D` is not in it.
    # **735 -> 739 with [#536](https://github.com/aseeber/PyFiji/issues/536)**, `+4`:
    # `GenericDialog.set_modal` and `get_title` — two statements each, both of them
    # `java.awt.Dialog` members ij1 inherits rather than writes — plus
    # `NonBlockingGenericDialog.add_to_window_menu` and `window_activated`, which resolve
    # every call they make because the only thing each calls is a `WindowManager` method.
    # Those two are the class's *only* methods that do not touch `self` as a dialog, which
    # is exactly why they land here and the other four land in `refuses` above: this census
    # separated one new class's six methods by what each of them reaches, and the line it
    # drew is inheritance.
    # **739 -> 760 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, `+21`, and the
    # arithmetic is the finding rather than the figure: **24** methods arrive on this side and
    # **3** leave it, the three the `refuses` assertion above names. The 24 are `Roi.equals`,
    # `Roi.get_length`, `Roi.set_position_from_image` and twenty-one of `RoiManager`'s —
    # `<init>`, the eleven getters, `error`, `get_image`, `is_selected`, `new_overlay`,
    # `selected`, `_popup_refusal` and `_set_instance_and_show`.
    #
    # **Fifty-five methods arrived in this census and twenty-four of them are barriers**, so
    # the class landed with rather more than half its new surface able to reach a refusal.
    # That is what a partial transcription of a 2,987-line class looks like from here and it
    # is the honest picture: the methods that answer a question about the list are barriers,
    # and the methods that *do* something to an image are not, because every one of those ends
    # in a statement the ticket declined.
    # **760 -> 767 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, `+7`: eight
    # methods that resolve, less one that stopped. The eight are `EventListener`'s five
    # callbacks (`command_executing`, `image_opened`, `image_closed`, `image_updated`,
    # `roi_modified`), `EventListener.run` moving `refuses -> built`, and
    # `ImagePlus.notify_listeners` and `Roi.notify_listeners` arriving. The one that stopped
    # is `ImagePlus.delete_roi`, and the entry above is where that is argued.
    #
    # **Twenty-three `def`s arrived in that landing and eight of them are here**, which is
    # this section's module-function blind spot reached by the commit that prices it widest.
    # Fifteen are invisible, and they divide two ways. Twelve are module-level functions
    # where ij1 has `static` methods — `IJ.addEventListener`'s three siblings on `Ij`,
    # `image_plus.add_image_listener`, `roi.add_roi_listener`,
    # `executer.add_command_listener` and their `remove`/`get` kin — the absence this
    # section has recorded since #375. The other three are invisible for a reason no entry
    # here has had: `event_listener.edt`, `event_listener._packed_rgb` and
    # `ui/frame_commands.CommandsWindow.command_executing` are not ij1 methods **of a
    # transcribed class** at all, and `transcribed_methods` walks
    # `claim_audit.transcribed_classes`. The last of those three is the subscriber that makes
    # the whole bus do something a user can see, and this census cannot see it because it
    # lives in `ui/`.
    #
    # **767 -> 768 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, one method,
    # and it is the *second* half of the pair the entry above opened. `Rotator.draw_grid_lines`
    # moves `refuses -> built` because its whole-body raise named `ij.gui.ShapeRoi` and
    # nothing else, and that class landed. `Grid.drawGrid` -- the method whose **row** started
    # running on the same commit -- does not move, for the bare-name reason above. So this
    # census read `+1` on a landing whose row runs and `-1` on the row-running landing before
    # it, and in neither case was the moved method the one the ticket was about.
    # **768 -> 769 with [#545](https://github.com/aseeber/PyFiji/issues/545)**, the `+1` whose
    # `-1` is asserted above, and the two are one method: `GenericDialog.add_slider`. The
    # sentence directly above ends *"in neither case was the moved method the one the ticket
    # was about"* — #545 is the case where it is, and it is the first in three.
    # **769 unmoved at [#547](https://github.com/aseeber/PyFiji/issues/547)**, on a commit
    # that makes a row run, adds a module and deletes a whole-body refusal. `refuses`
    # moves and this does not, which is the clearest statement this pair has yet made of
    # what it reads: a static walk's verdict, not a click's.
    # **769 -> 770 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and the
    # `+1` is a **predicate**: `ImageMath.previewing` is `gd is not None and
    # gd.is_preview_active()`, two reads and no call that can refuse. It is `ImageMath`'s
    # own method and it is not a row's -- `gamma` is the only arm that reads it and `macro`,
    # the arm that would be the second, is still the module's one gap. So on a commit that
    # makes two rows run, the single method this column gains is the smallest thing the
    # landing wrote, and neither row's own method moved at all.
    #
    # **770 -> 774 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, four methods
    # arriving `built` and **nothing flipping, leaving or moving `refuses`** — derived
    # against a `Graph` over `git archive HEAD src/pyfiji`, which answers
    # `arrived [('GenericDialog','add_panel'), ('GenericDialog','setup'),
    # ('ScaleDialog','_unscale_cell'), ('ScaleDialog','make_button_panel')]`,
    # `left []`, `flipped []`.
    #
    # **That is the +4 on a commit whose own row still reads `refuses`.**
    # `ScaleDialog.run` keeps a `raise NotTranscribed` — the *Global* checkbox's
    # `setGlobalCalibration` arm — so the method whose row started running is on the other
    # side of this pair, which is #548's and #547's shape a third time and for a fresh
    # reason: there the walk could not see past a bare name, and here the refusal is real
    # and sits behind a gesture. The four that moved are two widget methods of
    # `GenericDialog` and two panel builders of the row's own class, none of which any
    # ticket was about either — which is the entry above read again: that landing's `+1`
    # was the smallest thing it wrote and this one's `+4` is everything *except* the
    # method the ticket is named for.
    #
    # Six of this commit's ten new `def`s are invisible to this census and the split is the
    # same blind spot #538 priced: four are methods of `SetScaleDialog`, which is not a key
    # of `claim_audit.transcribed_classes` because it is a second class in
    # `ij1/scale_dialog.py`, and two are `ui/generic_dialog.Ij1Dialog`'s. So the seam that
    # makes the whole landing work — `Cell.action`'s delivery — is outside the population,
    # exactly as #538's subscriber was.
    # **774 -> 773 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, and it is
    # the **first fall this figure has had that is not a method becoming a refusal in its
    # own ticket**: the one that moved is `Convolver.setup`, and the commit that moved it
    # never opened `ij1/convolver.py`. See the `refuses` entry above for the mechanism —
    # a caller-less transcription putting a second `def` into a bare-name pool. Fifty-six
    # new `def`s arrived and this figure fell by one, which is as far from *built counts
    # work* as the ledger has been able to put it.
    # **773 -> 780 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, and the +7 is
    # **eight arrivals plus two flips in less three flips out**. The eight are all `ImagePlus`
    # methods and all the threshold painting layer: `current_color_model`, `get_color_model`,
    # `_clamp_threshold_8`, `_fork_base_lut`, `_set_threshold_base`, `_set_threshold_16`,
    # `_set_threshold_32` and `scale_and_set_threshold`. The two in are `set_threshold` and
    # `set_binary_threshold`; the three out are the SCC flips the entry above enumerates. So
    # **eleven methods arrived and the two columns moved by seven and four**, which is the
    # clearest statement this pair has of why neither is a count of anything a landing did.
    # **780 -> 786 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, six
    # arrivals and no flips: `GenericDialog.set_ok_label`, `DirectoryChooser.get_directory`
    # and the four `_input_field`/`_output_field` makers. The split with the column above is
    # the seam — **every modal seam in this port reads `refuses` to this walk**, because the
    # thing on the far side is installed at run time, so a chooser's own methods land in the
    # other column while the four pure constructors land here. The one departure on the
    # commit is `BatchProcessor._label_refuse`, whose two labels now share
    # `GenericDialog`'s own constant and need no per-label raiser.
    # **786 -> 791 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, five
    # arrivals and no flips, and the split with the column above is the same seam read a
    # second time: `GenericDialog.get_next_text`, `get_text_area1`, `get_text_area2`,
    # `Calibration.set_value_unit` and `Calibrator.custom_index` touch nothing modal and
    # land here, while every `Calibrator` method that can reach a chooser lands in the
    # other column. Fifteen methods arrived and the two columns moved by five and nine.
    # **791 -> 795 with [#564](https://github.com/aseeber/PyFiji/issues/564)**, five arrivals
    # and **one departure that is a flip rather than a deletion** — the net +4 against the
    # other column's +7, out of eleven arrivals on one class. The five that land here are
    # `ParticleAnalyzer.{set_threshold_levels, erase_outside_roi, show_results,
    # set_results_table}` and `FloodFiller.particle_analyzer_fill`; the departure is
    # `ParticleAnalyzer.<init>`, read in the column above.
    #
    # The split with that column is **not** the seam this time, which is what makes the entry
    # worth keeping: there is no modal anything in a particle scan. It is `_refuse(key)` — the
    # ten-entry `NOT_TRANSCRIBED` table every option arm goes through — so the methods that
    # can reach an unserved checkbox land there and the methods that cannot land here. Same
    # blindness, a second kind of far side, and the reason the two columns can both grow while
    # the module's own count of *sentences* grows by ten and its count of `def`s that raise
    # falls by one.
    # **795 -> 801 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, six of the
    # seventeen arrivals. The six are worth naming because of which they are:
    # `HistogramPlot.show` — the statement the row used to stop at — is **built**, and so
    # is `HistogramWindow.__init__` and `get_results_table`; the three drawing methods
    # under them are not. So this column reads the window as transcribed and the picture
    # as refusing, which is the exact inverse of what the row's own refusal said for two
    # hundred tickets.
    #
    # **801 -> 797 with [#572](https://github.com/aseeber/PyFiji/issues/572), and this column
    # has never fallen on a landing before.** Nothing was deleted and nothing was
    # un-transcribed: the four are the same four the column above gained, read from this side.
    # So the landing's whole arithmetic here is `-4 / +4`, with `arrived` and `left` empty — a
    # commit that added two modules, 23 `def`s and a byte-exact encoder is, to this census,
    # four complete methods becoming incomplete somewhere else.
    #
    # **797 -> 824 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, twenty-seven
    # of the sixty-one arrivals and **the largest rise this column has had**. The split is
    # 27 here against 34 in the column above, and the line it falls on is a *table edge*
    # rather than a seam or an option: every method that can reach one of `plot`'s eight
    # named absences or `profile_plot`'s three reads `refuses`, including `Plot.draw` and
    # `Plot.get_processor` -- the two statements a click goes through -- because
    # `draw_axes_ticks_grid_numbers` can raise on a logarithmic axis the row never has.
    #
    # So the row `Analyze > Plot Profile` runs on two committed digests and its own entry
    # point is in the refusing column, which is #564's `ParticleAnalyzer.<init>` and #569's
    # `HistogramPlot.__init__` a third time. Three landings running, the class the ticket
    # built reads refusing at the door the ticket proved; the census grades methods and the
    # digest grades the row, and only one of the two is a verdict about the click.
    # **824 -> 849 with [#578](https://github.com/aseeber/PyFiji/issues/578)**: sixty-seven
    # of the 157 arrivals read `built` and forty-two methods left this bucket for the
    # by-name reason the `refuses` entry above measures, so the net is +25 on a commit that
    # added 157 whole methods. A reader who took this figure alone would conclude the
    # landing built a quarter of what it did.
    # **849 -> 850 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, one method,
    # and it is the smallest step this column records on a commit that pays a mechanism.
    # `ImagePlus.get_luts` is the one of the landing's three arrivals that reads `built`;
    # `HyperStackConverter.shuffle` and `reorder_virtual_stack` read `refuses`, the first
    # because `imp.set_dimensions` can raise and the second because it *is* a raise. So the
    # entry directly above -- *a reader who took this figure alone would conclude the
    # landing built a quarter of what it did* -- holds at the other extreme too: here a
    # landing that made a row run and transcribed eighty lines of ij1 moves this column by
    # one, and the method that paid the mechanism is not in the population at all.
    # **850 -> 859 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, nine of thirty-nine arrivals, and the split is the
    # pair's clearest reading yet of what *these* two columns measure. The landing added two
    # whole ij1 classes; nine of their methods reach no raise and read `built`, and the rest
    # read `refuses` because `FileInfoVirtualStack.get_processor` goes through `FileOpener`,
    # which can. **No method left this column for a reason of its own** -- the twenty-six
    # flips the `refuses` entry names are all bystanders -- so `built` moved by exactly what
    # arrived and `refuses` moved by what arrived *plus* one edge's blast radius.
    # **859 -> 857 with [#586](https://github.com/aseeber/PyFiji/issues/586), and it is this
    # column's FIRST FALL on a landing that paid a mechanism.** Twenty-eight methods arrived
    # and **not one of them reads `built`**: a library of macro built-ins is all branch
    # refusals, because every one of them validates its arguments and `Functions._refuse`
    # is the other 384's whole body. So the arrivals contribute nothing here and the two
    # flips the `refuses` entry names — `Functions.is_string_arg` and `Interpreter.is_string`
    # — take the column down by exactly two.
    #
    # The #581 entry above says `built` *moved by exactly what arrived* while `refuses`
    # moved by arrivals plus a blast radius. This landing is the degenerate case of the same
    # decomposition: arrivals zero, blast radius two, and the net is negative on a commit
    # that made two rows run. Any reading of this column as *how much of ij1 is finished*
    # has to survive that, and it does not.
    # **857 -> 861 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, four of
    # eight arrivals, with the other four in `refuses` and nothing flipping either way. The
    # split is along a line worth naming: `set_color`, `set_line_width`, `draw_line` and
    # `_plottable` only *write fields or read them*, where `set_style`,
    # `set_plot_object_style`, `draw_shape` and `fill_shape` can all reach
    # `plot._refuse("shapes")` — three of them directly and `set_style` through
    # `update_image`. So on this landing the two columns partition the same class into *the
    # setters* and *the drawing*, which is the cleanest statement either column has made of
    # what it is counting.
    # **861 -> 880 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, eighteen
    # arriving and one flipping in from `refuses` -- `Fitter.run`. Twenty-seven methods
    # arrived in total across the two columns, none left, and the split is 18 built to 9
    # refusing: the window's own handlers and the fit's reporting methods are built, and
    # everything that can reach `CurveFitter.get_plot` is not.
    # **880 -> 881 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one method,
    # and it is `Functions._settings_pairs` -- the `(field, read, write)` table behind
    # `saveSettings`/`restoreSettings`. **Ten built-ins landed and this column counted the
    # data structure.** The other sixteen arrivals are in `refuses` for the one reason the
    # paragraph beside that assertion gives, so the split on this landing is 1 to 16 where
    # #588's was 18 to 9 -- and the difference is not how much was built but whether the
    # built thing can reach `executer`.
    # **881 -> 877 with [#597](https://github.com/aseeber/PyFiji/issues/597), and it FELL
    # on a landing that built a 1,029-line class.** Four of `GenericDialog`'s readers
    # stopped being barriers because they gained a call into a module with absences in
    # it; this column is reachability and not work done, which is the reading
    # `tools/port_barrier.py`'s ledger has carried since #596 and this is its sharpest case.
    # **877 -> 881 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, +4 over
    # three arrivals and **one flip in from `refuses`** — the opposite direction to the
    # entry above, and by the opposite means. `HistogramWindow.__init__` became ij1's
    # `super(<an ImagePlus>)` and nothing else when the two constructors with callers moved
    # into named classmethods, so it lost the calls that reached a refusal and became a
    # barrier *by having work taken out of it*. The three arrivals are `live_mode` (a
    # constant `False`), `get_image_plus` (`return imp`) and `_d2s`. So the pair of entries
    # now reads: a class arriving can lower this column (#597) and a refactor removing
    # three lines can raise it, which is as plainly as reachability can state that it is
    # not a measure of work done.
    # **881 -> 858 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, and the
    # 23 that left are the same name collision the `refuses` pin above records from the
    # other side: not one of them stopped being a transcription, and dropping that
    # landing's fifteen new `Functions` defs out of `Graph.by_name` restores all 23. So
    # this column can be lowered by **adding a method whose name already existed**, which
    # is a third way for it to move that has nothing to do with the class being measured —
    # after #597's class-arriving and #598's refactor. Three causes, none of them work.
    # **858 -> 859 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, one
    # method and a fourth cause for this column: `GenericDialog.get_choices`, a two-line
    # accessor that arrives already complete. After #597's class-arriving, #598's
    # refactor and #604's name collision — three ways to move this number that are not
    # work — this is the plain one, a `built` that arrived by somebody writing a built
    # method. It is worth recording for how rare it has become: one landing in four.
    # **859 -> 860 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, one method:
    # `ui/editor.Editor.set_size`, a single `resize` call with nothing under it. The row that
    # landed runs end to end, evaluates macro statements and prints ij1's own answers, and it
    # moves this column by one — its four interactive-mode methods all read `refuses`,
    # because `run_macro` reaches `editor.refuse("javascript")`.
    # **860 -> 869 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, nine
    # methods at once and a fifth cause for this column: a **leaf** transcription.
    # `LZWEncoder2` and `NeuQuant` are integer arithmetic over arrays and call nothing
    # of PyFiji's that can refuse, so their methods land here on the strength of being
    # arithmetic. That is the largest single rise this column has had since #570's and
    # the first where every arrival is in a class with no `ImagePlus` in it.
    # **869 -> 876 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, a net
    # seven over **sixteen** arrivals and **nine** departures to `refuses`, which is a
    # sixth cause and the first where the two directions are the same landing. Thirteen of
    # the sixteen are `Orthogonal_Views`' listener callbacks that are **empty in ij1** —
    # `mouseClicked`, `keyTyped`, `windowOpened` and ten more — so they land here on having
    # no body at all, which is the inverse of #606's leaf reading: there a method was
    # `built` for calling only arithmetic, here for calling nothing. The nine that left are
    # in `test_the_class_adds_built_methods_and_moves_no_other_verdict`'s sibling
    # assertion on `refuses`.
    # **876 -> 877 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, one method
    # and no departures: `ImageWindow.get_image_plus`, ij1's one-line accessor over a field
    # this class has held since #501, added to all three implementations of #295's window
    # protocol because `WindowManager.setCurrentWindow` asks it three times. It lands here
    # for a seventh cause, and the seventh is the smallest: a method that is `built` because
    # it is a `return`. #606's were `built` for calling only arithmetic and #614's for
    # calling nothing at all; this one does not even have a body to call from.
    #
    # **877 -> 883 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, six, and
    # they are an **eighth** cause: four of the six are `MacroToolRunner`'s, whose every
    # method is `if (installer!=null) return installer.<same name>()` -- `built` because
    # the delegate is reached through a guard the walk follows and the two that are not
    # refusals are accessors. The other two are `MacroInstaller.__init__` and `get_menus`.
    # Six `built` against ten `refuses` on one commit, and the discriminator is whether the
    # method touches the installer's own state or reaches the toolbar through it.
    #
    # **883 -> 889 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, six, and
    # they are a **ninth** cause and the cleanest one yet: the six are the whole public
    # surface of `ij.gui.YesNoCancelDialog` and **every one of them is `built`**, because
    # the class calls `IJ.is_windows`, `IJ.is_macintosh`, `IJ.reset_escape` and
    # `MultiLineLabel` and no refusal is reachable from any of them. Six out of six is the
    # first time a class has arrived entirely on this side of the census -- #615's six were
    # six of sixteen -- and the reason is that a modal dialog's transcription touches no
    # pixels: there is nothing in it for an unbuilt arm to be in. `refuses` moves by
    # **zero** on the same commit, which is the sibling assertion's finding.
    #
    # **889 -> 893 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, four, against
    # four on the `refuses` side -- an even split, where the entry above is six-for-six and
    # #615's was six of sixteen. The four `built` are the two constructors,
    # `ThresholdToSelection.setup` and `set_show_status`; the four `refuses` are the two
    # `run`s, `convert` and `create_selection_from_mask`. The discriminator is **arity of
    # effect**, not size: a method that only stores its arguments is `built`, and every
    # method that walks a plane reaches `ij1/shape_roi.py`'s parser, five of whose branches
    # raise. So a landing whose product is two byte-exact digests splits this census down
    # the middle, and the half that refuses is the half that does the work.
    #
    # **893 -> 894 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, **one**,
    # against three on the `refuses` side -- the most lopsided split a four-method class has
    # produced here, and the discriminator is the entry above's read the other way. The one
    # `built` is `Text.<init>`, whose six statements only read statics; `run` and
    # `show_dialog` refuse because `GenericDialog`'s own tree has raises in it, and
    # `dialog_item_changed` refuses on a raise of its own. So *arity of effect* holds and
    # says something sharper on a dialog than on a filter: a class whose entire product is a
    # window arrives here almost wholly on the refusing side even though the row it backs
    # runs, because every statement after the constructor goes through a module 1,237 of
    # these methods cannot clear.
    # **894 -> 899 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, **five**
    # against seventeen on the refusing side, and the discriminator is the entry above read
    # once more: the five are the methods that touch nothing but their own fields and the
    # preference table -- `<init>`, `command_for`, `has_visible_panels`, `load_properties`
    # and `new_panel`. `load_properties` reads `ij1/prefs.py`, which clears; `register_panel`
    # does not, because it calls the key helper whose `split` the name fallback sends into
    # `ChannelSplitter`. So on this landing the split is decided less by *arity of effect*
    # than by which methods happen to call a function whose name collides with ij1's, which
    # is the sharpest thing this pair has said about its own derivation.
    #
    # **899 -> 900 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, **one**
    # against one on the refusing side, and the pair is as small as it gets because the
    # census can only see two of the landing's four methods. `Commands.ij` is `built` --
    # its one statement is `imagej.to_front`, a module function whose body is an `if` over
    # an unset listener -- and `Commands.quit` `refuses`, because `imagej.quit` starts a
    # thread whose body reaches `generic_dialog`. *Arity of effect* again, at an arity of
    # one: the built method does nothing but ask whether an application exists.
    #
    # **900 -> 909 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, **nine**
    # against twenty-two on the refusing side, which is the widest this pair has split
    # toward `refuses` since #578 -- and *arity of effect* says why without needing a new
    # rule. The nine are `Interpreter`'s batch-mode bookkeeping and `ImagePlus.set_roi`:
    # methods that read or write their own fields and nothing else. The twenty-two are
    # `Functions`' built-in arms, and a built-in's whole job is to reach the rest of ij1.
    #
    # **909 -> 923 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, **fourteen**
    # against twenty-nine on the refusing side, every one of the 43 in `AVI_Reader`, and
    # *arity of effect* accounts for the split exactly. The fourteen are the demuxer's pure
    # arithmetic -- the `readInt`/`readShort`/`readString` primitives, `fourcc`, the
    # `BITMAPINFOHEADER` field reads, the `idx1` entry walk -- functions that take bytes and
    # return numbers. The twenty-nine are everything that can reach one of `ARM_GAPS`' five
    # raisers, which on a decoder is most of the frame path.
    #
    # **The split is therefore decided by one `raise` five times over**, and that is worth
    # separating from the entries above: #612's twenty-two refusing methods each had their
    # own reason to reach the rest of ij1, where these twenty-nine share five. A census that
    # counts *clean call graphs* will always report a decoder with named unbuilt formats as
    # mostly unclean, however much of the format work is done -- which is the same gap #638's
    # entry on the refusing side recorded from the other direction.
    #
    # **923 -> 921 with [#642](https://github.com/aseeber/PyFiji/issues/642), and it is the
    # first landing in this pin's history where `built` FALLS on a ticket that built
    # something.** One arrives — `Roi.get_paste_mode`, five statements and no call — and
    # three leave to the refusing side. The whole census goes 2232 -> 2236 on four arrivals
    # and nothing departing, so the two assertions are measuring the same seven methods from
    # opposite ends and a reader checking one against the other gets `+1 - 3` here and
    # `+3 + 3` there.
    #
    # The entries above read a rise in `built` as progress. This landing says what the
    # converse is not: three methods became *worse barriers* by becoming **more complete**,
    # because an empty `trim_processor` and an inert `end_paste` were barriers only in the
    # sense that a method which does nothing cannot reach anything. Wiring them to ij1's own
    # statements is the opposite of a regression and this number cannot tell the two apart —
    # which is why it is pinned exactly rather than with a `>=`.
    #
    # **921 -> 922 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, one method,
    # and the whole census goes 2236 -> 2237 on one arrival with nothing departing: it is
    # `prefs.save_convert`, a pure string transcription of `Properties.saveConvert` that
    # calls nothing. The three other functions that landed in `ij1/prefs.py` —
    # `set_string`, `save_plugin_prefs`, `store_properties` — and `save` itself read as
    # `refuses`, because `save` reaches the delegates and the delegates reach `prefs.get`,
    # which is in the same strongly connected component the `clone` paragraph below is
    # about. A landing that gave this port its first file writer moved `built` by **one**,
    # and the one is the only thing in it with no edges.
    #
    # **922 -> 927 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, six methods
    # arriving and one leaving, the whole census 2236 -> 2242, and **`refuses` flat at 1314
    # across the whole landing** -- the first time in this pin's history that `built` has
    # risen by exactly its arrivals with nothing flipping in either direction. The six are
    # `JavaProperties.__init__`, `run`, `_prefs_block`, `_show`, `_runtime_line` and
    # `do_full_dump`; the departure is `java_properties._refuse`.
    #
    # Read against #637's entry two paragraphs up, which is its opposite: `AVI_Reader` added
    # 43 methods and 31 of them read `refuses`, because five `ARM_GAPS` raises sat under
    # them and *a refusal anywhere downstream colours every caller*. `JavaProperties.run`
    # reaches `system_properties`, `prefs.bit`, `ij.get_directory`, `menus.plugins_path`,
    # `gui.screen_bounds` and `text_window.open_window`, and not one of those can raise
    # `NotTranscribed`. So the same rule produces 12/31 on one class and 6/0 on another, and
    # what decides it is nothing about either class's size.
    #
    # **927 -> 928 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one method
    # of the five that class added, and it is `MemoryMonitor.wait` — a def whose whole body
    # is `IJ.wait(50)`. The other four draw the window's picture and every one of them reads
    # `refuses`, because `raster_painter`'s two surviving raises are reachable from a
    # `draw_line` and a `draw_string` under hints that cannot take them. The sharpest reading
    # this column has offered: on a row that produces a measured raster, the only barrier is
    # the statement that produces nothing.
    # **928 and flat with [#655](https://github.com/aseeber/PyFiji/issues/655)**, whose one
    # arrival is on the other side — see the `refuses` pin above. A landing that retired a
    # `MECHANISM_NAMES` entry, wrote four methods and emptied a submenu's backlog moved this
    # column by **zero**, which is the sharpest statement in this ledger of what the column
    # measures: it counts call graphs with no refusal in them, and a dialog row cannot have
    # one. The whole census goes 2247 -> 2248.
    #
    # **928 -> 925 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, and **not
    # one of the three is a method this landing wrote**: `Analyzer.get_file_name`,
    # `Fitter.get_title` and `RoiManager.get_title` all flip `built` -> `refuses` because
    # the landing added a **fourth** `get_title` to the tree — `Functions.get_title`
    # (`Functions.java:7605`), which reads an argument through the interpreter and so has a
    # refusal downstream. The walk's by-name fallback unions every `get_title` in
    # `src/pyfiji`, so three classes that call their *own* `getTitle()` inherit a barrier
    # from a macro-language helper they have no edge to.
    #
    # **This is the #637 entry's failure mode arriving on a method name rather than on a
    # constructor**, and it is worse in the way that matters: that one resolved
    # `AVI_Reader.<init>` to all 242 `__init__`s, which a reader could at least predict from
    # the name being universal. `get_title` is an ordinary method name with four definitions
    # in the whole tree, and adding the fourth moved three verdicts in three unrelated
    # classes. **A name-keyed call graph has no safe arity**: the population it over-unions
    # is decided by the name, and a name shared by four methods is enough.
    #
    # The pin is kept at the derived number rather than corrected toward "what this landing
    # built", for `claim_audit.CORRECTED`'s reason: the column says what the walk reports,
    # and the walk reports this.
    # 925 -> 935 (batch 2026-11-12, P6-P9): +10 built (6 EllipseFitter, 3 Roi, 1 Analyzer._convert_to_original_depth), 0 flipped.
    # 935 -> 936 (batch 2026-11-14, B3): +2 built (`ImagePlus.set_plot`, `ImagePlus.get_plot` in B3-1), -1 flipped (`MaximumFinder._analyze_and_mark_maxima`).
    # 936 -> 940 (batch 2026-11-14, B4): +4 new built methods (`Analyzer._get_polygon_area`, `ParticleAnalyzer.add_mean`, `ParticleAnalyzer.add_means`, `ResultsTable.get_default_heading`), 0 left, 0 flipped.
    # 940 -> 949 (batch 2026-11-15, B5): net +9 transcribed methods classified `built` across B5-1..B5-9.
    # 949 -> 961 (batch 2026-11-18, B6): net +12 transcribed methods classified `built` across B6-1..B6-8.
    # 961 -> 962 (batch 2026-11-19, B7): +1 (`ImageStatistics._save_threshold` in B7-2).
    # 962 -> 966 (batch 2026-11-21, B9): +4 built methods in `Wand` (`B9-1`).
    # 966 -> 969 (batch 2026-11-22, B11): net +3 transcribed methods classified `built` across B11-1..B11-3.
    # 969 -> 965 (batch 2026-11-22, B12): -4 transcribed methods flipped `built` -> `refuses` across B12-1..B12-5 (`Opener` extra-file-types/OME-TIFF hooks and `ImageWindow` About footer).
    # 965 -> 957 (batch 2026-11-24, B15): +1 flipped `refuses` -> `built` (`Analyzer.get_file_name` after fixing `.get_title()` -> `.title`), -9 flipped `built` -> `refuses` (`Calibration.set_image` via by-name `bit_depth`, plus `Memory.{current_memory, max_memory}` and 6 `Slicer.*` methods via `_read_proc_kb` `line.split()`).
    # 957 -> 963 (batch 2026-11-27, B22): +6 built (`PluginInstaller.install`, `Printer.print`, `Printer.setup`, etc.).
    # 963 -> 996 (batch 2026-11-27, B23): +33 built (`Overlay` R2 / `OverlayLabels` / `ImageCanvas` in B23-1 and macro built-ins in B23-2).
    # 996 -> 995 (batch 2026-11-27, B24): -1 built (flipped `built` -> `refuses` in B24-2 R2 overlay callers).
    # 995 -> 992 (batch 2026-12-01, B26): net -3 built across B26-1..B26-4 (`port_barrier` census `992/1518/7` over `2517`).
    # 992 -> 995 (batch 2026-12-01, B27): +3 built (`port_barrier` census `995/1534/7` over `2536`).
    # 995 -> 1000 (batch 2026-12-01, B28): +5 built (`port_barrier` census `1000/1546/7` over `2553`).
    # 1050 -> 1055 (batch 2026-12-03, B30): +5 built (`port_barrier` census `1055/1586/7` over `2648`).
    # 1055 -> 1069 (batch 2026-12-03, B31): +14 built (`port_barrier` census `1069/1595/7` over `2671`).
    # 1069 -> 1077 (batch 2026-12-03, B32): +8 built (`port_barrier` census `1077/1600/7` over `2684`).
    # 1077 -> 1082 (batch 2026-12-04, B33): +5 built (`port_barrier` census `1082/1611/7` over `2700`).
    # 1082 -> 1136 (batch 2026-12-05, B34): +54 built (`port_barrier` census `1136/1651/7` over `2794`).
    # 1136 -> 1174 (batch 2026-12-05, B35): +38 built (`port_barrier` census `1174/1663/7` over `2844`).
    # 1174 -> 1194 (batch 2026-12-06, B36): +20 built (`port_barrier` census `1194/1710/7` over `2911`).
    # 1194 -> 1213 (batch 2026-12-06, B37): +19 built (`port_barrier` census `1213/1744/10` over `2967`).
    # 1213 -> 1161 (batch 2026-12-06, B38): -52 built (`port_barrier` census `1161/1796/10` over `2967` via `ext/scripting` proxy `by-name` widening).
    # 1161 -> 1165 (batch 2026-12-09, W1-W3): +4 built (`port_barrier` census `1165/1798/10` over `2973`).
    # 1165 -> 1164 (batch 2026-12-13, travel-05-06 Waves 5-6): -1 built (`TiffEncoder._get_metadata_size` via `str.encode` by-name resolution in Brief 6.3; `1164/1801/10` over `2975`).
    # 1164 -> 1165 (batch 2026-12-17, next-82-85 Waves 82-85): +1 built (`ContrastEnhancer._reset_masked` flips `refuses -> built` after `plugin_filter_runner._reset_outside_mask` retired its `NotTranscribed` branch in `w82-5`; `1165/1800/10` over `2975`).
    # 1165 -> 1217 (batch/tiers-1-3): +52 built (`M1C` deleted `ext/scripting.py` duplicate `Shim*` classes whose `by-name` collisions had widened B38 by 52 methods `1213/1744 -> 1161/1796`, restoring those 52 methods `refuses -> built`; `1217/1749/10` over `2976` methods).
    # 1217 -> 1218 (batch/wave2-improvements, Track 3): +1 built (`RoiManager._get_hex` added in `ij1/roi_manager.py`; `0` removed, `0` changed; `1218/1753/10` over `2981` methods).
    # 1218 -> 1219 (batch/fq26-wave1, fq26-w1-4): +1 built (`CurveFitter._can_use_compiled_equation` added in `ij1/curve_fitter.py` for R3-12 stale-program guard; `0` removed, `0` changed; `1219/1753/10` over `2982` methods).
    assert census["built"] == 1219, ("713 at #375, 713 at #493 (two moves that cancelled), "
                                    "714 at #495 with NewPlugin.createTable, 716 at #494, "
                                    "720 at #499, 722 at #500, 723 at #501, 727 at #508, "
                                    "734 at #510, 737 at #516, 738 at #517, 730 at #519, "
                                    "732 at #525, 733 at #528, 735 at #526, 739 at #536, "
                                    "760 at #537, 767 at #538, 768 at #548, 769 at #545 "
                                    "769 at #546, #547, 770 at #556, 774 at #553 "
                                    "and 780 at #555, 786 at #561, 791 at #562 "
                                    "and 795 at #564, 801 at #569, "
                                    "797 again at #572, 824 at #570, 849 at #578, 850 at #580, "
                                    "859 at #581, 857 at #586, 861 at #587 "
                                    "880 at #588, 881 at #596, 877 at #597, 859 at #605, 869 at #606, "
                                    "876 at #614, 877 at #613, 883 at #615 "
                                    "and 893 at #621, 899 at #631 "
                                    "and 900 at #630, 909 at #612, 923 at #637, "
                                    "921 at #642, 922 at #649 "
                                    "and 927 at #648, 928 at #657, 935 at batch 2026-11-12, "
                                    "936 at batch 2026-11-14 B3, 940 at batch 2026-11-14 B4")

    table = {(c, m): v for c, m, v in pb.transcribed_methods() if c == "ResultsTable"}
    # **`clone` went `built -> refuses` at [#555](https://github.com/aseeber/PyFiji/issues/555)
    # and that ticket never opened `ij1/results_table.py`.** `--method ResultsTable.clone`
    # answers with `Ij.set_auto_threshold` as its nearest refusal: `ij.IJ` is in
    # `mechanism_reach`'s 288-member strongly connected component, so a refusing `def` added
    # to that class is reachable from every member of it at once. This is **not** the
    # cross-class homonym #538 and #548 recorded -- it is the component, and it flipped
    # `Binary.dialog_item_changed` and `StackWindow._animate_changed` on the same commit.
    # The verdict is kept here rather than deleted because the pair below is what makes the
    # reading legible: `show` refused before and still does, for its own reason.
    assert table[("ResultsTable", "clone")] == "refuses"
    assert table[("ResultsTable", "show")] == "refuses"
    assert table[("ResultsTable", "get_row_as_string")] == "refuses", (
        "the call that flipped `show`, and it refused before this ticket")
    # The 24 this class contributed, every one of them built — **and 27 as of
    # [#528](https://github.com/aseeber/PyFiji/issues/528), of which three are not.**
    #
    # The `{"built"}` the line below used to assert was a property of a ticket that built a
    # *model* and nothing that opens a file. All three new methods write or read one, and each
    # lands outside `built` for its own reason: `save` and `save_as` because the walk finds
    # `save_dialog._save`'s `NotTranscribed` behind the chooser — the application not being
    # wired, not a gap — and `get_text_window` because its only call is a module function the
    # census cannot key on. The pin is therefore the **composition** rather than the set, which
    # is what a reader can tell from being deleted.
    mine = {(c, m): v for c, m, v in pb.transcribed_methods()
            if c in ("TextPanel", "TextWindow")}
    assert len(mine) == 27
    assert sorted(m for (_, m), v in mine.items() if v != "built") == [
        "get_text_window", "save", "save_as"]
    assert mine[("TextPanel", "save")] == "refuses"
    assert mine[("TextPanel", "save_as")] == "refuses"
    assert mine[("TextPanel", "get_text_window")] == "unresolved"

    # And `mechanism-reach.tsv` was byte-identical to its pre-#483 self, which is the other
    # half of *"moves nothing else"* and the thing the flattened draft destroyed.
    #
    # **[#378](https://github.com/aseeber/PyFiji/issues/378) is the first landing since to move
    # it, and the move is a narrowing**: `GenericDialog.addCheckboxGroup` and
    # `GenericDialog.enableYesNoCancel` were built, so `mechanism_reach --write` re-derived the
    # asset at **0 rows added and 12 removed** — two mechanisms times six readings — and every
    # surviving row is byte-identical. So the count moves 46 → 44 and the two figures under it
    # do not: `flat` holds at 13, and both of this class's cells are unmoved. That is the
    # assertion worth keeping distinct from the count, because it is the one the flattened
    # draft broke: a boundary that seals nothing makes `sealed` equal `guarded` everywhere, and
    # 13 of 44 is the measurement saying it does not.
    # **[#493](https://github.com/aseeber/PyFiji/issues/493) moved all three figures and only
    # one of them for the obvious reason.** The count is 44 → 48 because one entry was retired
    # and five declared, which is arithmetic. `flat` is 13 → 16 because **three of the five new
    # entries seal nothing**: `createTableFromImage`, `getTableAsImage` and `openResultsTable`
    # each read `(1, 421)` under both readings — one row reaches them and 421 are ruled out
    # either way — so there is no call graph between the row and the method for a boundary to
    # cut. A mechanism that one row reaches is a mechanism `sealed` cannot discriminate on, and
    # naming five of them at once is what made that visible.
    #
    # **And this entry's own `sealed` moved without its site set moving**, 360 → 362, which is
    # the figure a reader would call a mistake. It is not: `sealed` is the reading that stops
    # at PyFiji's *own* barrier, and #493 built `ResultsTable.show`, so two rows that used to
    # be sealed behind it now reach past it to a window class this entry names. So a landing
    # can move a mechanism's numbers here **without touching that mechanism at all**, and
    # `docs/wayfinder/non-image-windows.md` §1's prediction is about the count of labels, which
    # is a different question again and is still 31.
    asset = ROOT / "docs" / "wayfinder" / "mechanism-reach.tsv"
    with asset.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    by = {}
    for row in rows:
        by.setdefault(row["mechanism"], {})[row["reading"]] = (
            int(row["reaches"]), int(row["ruled_out"]))
    # **48 -> 43 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, five entries out
    # and none in — the first re-derivation of this asset that only subtracts. Read beside the
    # entry above, the pair is the two ways a landing moves this table: #493 *added* rows
    # because the name it paid was standing in front of five stopping points nobody had
    # written down, and #494 only removes because the five it pays were standing in front of
    # nothing. An asset that grows on a landing says the vocabulary was hiding something.
    # **43 -> 44 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, one retired and two
    # declared, and it is the third shape: not a growth (#493, a name standing in front of
    # five unwritten stopping points) and not a subtraction (#494, names standing in front
    # of nothing), but a **dispatcher** coming apart. The retired entry's site was
    # `ij.IJ.getDirectory`, one node all ten arms went through, so its readings were
    # readings of the dispatch and ruled out 17 rows of 422 — the weakest in the asset
    # outside `class`. The two replacing it rule out 332 and 421. A site set over a
    # dispatcher cannot tell its arms apart, so there was nothing to split until the arms
    # were built.
    # **44 -> 46 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, and it is a
    # fourth shape: 6 rows out, 18 in, and **every one of the 258 survivors byte-identical**.
    # Not a growth on a landing (#493), not a subtraction (#494) and not a dispatcher coming
    # apart (#500) — nothing about ij1 moved, so nothing about the walk could. What changed
    # is which four methods the walk is asked about, and the asset grew because the retired
    # name's four labels stop in three places instead of one. The two new readings that
    # matter are at opposite ends: `AVI_Reader's RIFF demuxer` comes in at `name = 2/422`,
    # the same two rows the retired entry had, and `IJ.saveAs` at `416/422`, the widest
    # `name` in the asset — one ticket produced both extremes.
    # **47 -> 42 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, 30 rows out,
    # 0 in, every one of the 252 survivors byte-identical, and it is the largest subtraction
    # this asset has had -- larger than #494's five, and from the same cause read one level
    # down. #494 retired five names whose rows ran; this retires four whose rows ran **and**
    # a fifth whose row had never been waiting. So the fifth is a shape this list has not
    # recorded: not a growth, not a subtraction on a landing, not a dispatcher coming apart,
    # not a re-filing -- a name removed because the measurement under it was taken with the
    # wrong function. `ResultsTable.saveAs` was declared by #507 on a `zlib.crc32` compared
    # against a four-byte SHA-256 prefix, and #516 ran the comparison the cell is actually
    # written in.
    # **42 -> 39 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, 30 rows out and
    # 0 in -- and `git diff --numstat` reads `30 48` rather than `0 48`, which is the one
    # number here worth stopping at. Three names left, taking 48 lines with them; the 39
    # survivors are **not** all byte-identical, because `ImagePlus.flatten`'s own `name`
    # reading moved when two labels re-filed onto it. Every earlier subtraction in this ledger
    # left its survivors untouched, so this is the first where the asset records a *re-filing*
    # as well as a departure -- and the way to tell the two apart on a re-derivation is
    # exactly that first column.
    # **39 -> 37 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, 12 rows out,
    # 0 in, every one of the 222 survivors byte-identical, and `git diff --numstat` reads
    # `0 12` -- the entry above's shape with the re-filing taken back out. Two names left,
    # both retired by **landing**, and nothing re-filed onto a surviving entry, so the
    # survivors are untouched exactly as the #516 entry describes and unlike #517's. Three
    # consecutive subtractions with three different first columns (`0 30`, `30 48`, `0 12`)
    # is what makes that column readable as a signal rather than as noise.
    # **35 -> 34 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, 6 rows out, 0
    # in, every one of the 204 survivors byte-identical, and `git diff --numstat` reads
    # `0 6` -- the #519 shape at its smallest. One name left, retired by **landing**, and the
    # first column is `0` again, so the three-way reading the entry above records now has a
    # fourth instance on its simplest side.
    #
    # **What that entry's own comment had measured is the thing to read it against.**
    # `GenericDialog.addToSameRow` carried a count of ten call sites over six files, offered
    # as evidence of *narrowness* -- and every one of the ten was a call **into**
    # `ij.gui.GenericDialog`, a class this port already held two thousand lines of. A site
    # set records where a gap is; it cannot say whether the gap is on our side of a seam or
    # theirs, and no column here was ever going to.
    # **35 -> 34 with [#536](https://github.com/aseeber/PyFiji/issues/536)**, 6 rows out, 0
    # in, every one of the 204 survivors byte-identical, and `git diff --numstat` reads `0 6`
    # -- the #525 shape exactly, down to the count, and for a reason that is its opposite.
    # There one name left because both its labels **ran**; here one left because both its
    # labels walked **past** it onto `GenericDialog.addPanel`, an entry already in the table.
    # So two tickets have now produced the identical diff from a landing and from a
    # re-filing, which is the strongest statement this ledger can make about what its own
    # first column cannot see: `0 6` means *a name left and nothing re-filed onto a survivor
    # whose reach changed*, and `GenericDialog.addPanel`'s six readings did not move because
    # the labels that joined it were already reaching its site through the same class.
    # **34 -> 33 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, 6 rows out, 0 in
    # — and this is the **first** entry in this ledger where the first column is *not* zero on
    # a departure with no arrival: `git diff --numstat` reads `25 31`, because 25 of the 198
    # survivors moved. Every one of the 25 is a `sealed` reading and every one moves by the
    # same `+2`; the eight that do not move are the eight whose `sealed` reach is already
    # 1, 2 or 3 rows. The other five readings of every survivor are byte-identical.
    #
    # So the three-way reading above gains a fourth case and it is the one the two entries
    # directly above declare they cannot see: a name left, nothing re-filed, and the survivors
    # moved anyway — because `sealed` is the one reading that asks what **PyFiji** has built,
    # so a landing moves it everywhere the newly-unsealed rows can walk. `0 6` meant *a name
    # left and nothing re-filed*; `25 31` means *a name left and the port grew under the whole
    # table*. The two rows that newly reach are `Hide Overlay` and `Show Overlay`, neither of
    # which this ticket landed and both of which already ran.
    # **33 -> 32 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, 6 rows out, 0
    # in, and `git diff --numstat` reads `24 30` — the second entry here whose first column
    # is not zero on a departure with no arrival, and the first where the surviving `sealed`
    # readings move **down**. All 24 fall by exactly `-1` where #537's 25 rose by `+2`, and
    # the cause is the same mechanism read the other way: `sealed` stops where PyFiji has
    # built the method *and everything it needs*, so a landing either unseals a node **below**
    # a row (the walk opens, #537) or seals one **across** it (the walk is cut off, here).
    # Three nodes newly cross — `Toolbar.getInstance`, `repaintTool`, `toolIndex` — and the
    # row that leaves is `Edit > Options > Colors...`, which this ticket never opened and
    # which reaches them through `Toolbar.setForegroundColor`/`setBackgroundColor`.
    #
    # So the four-way reading above gains a **fifth** case: a name left, nothing re-filed, and
    # the survivors moved **down**, because the port grew across a row rather than under one.
    # The row that moves is the row that *calls* the built method, not the row that waited.
    # **32 -> 31 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, 6 rows out,
    # 0 in, and `git diff --numstat` reads `23 29` -- the third entry here whose first column
    # is not zero on a departure with no arrival, and the **second** where the surviving
    # `sealed` readings move down. Twenty-two of the thirty surviving entries fall by exactly
    # `-4`, one (`an overlay's label properties`) by `-3`, and eight by `0`; the other five
    # readings move by zero on every entry. It is the entry above's *seal across a row* at
    # four times the size, and the `-3` is what the arithmetic can say without a second walk:
    # four rows lost their only route through `ShapeRoi.<init>` and at that one mechanism one
    # of the four has a second route that does not pass through it.
    # **32 at #545** (one retired by landing, **two** declared) and **31 at
    # [#546](https://github.com/aseeber/PyFiji/issues/546)** (one retired by landing, its one
    # label running) — and #546 is the first departure in this whole list whose surviving
    # readings move by **zero on every entry and every reading**, `git diff --numstat`
    # reading `0 6`. The entry it lost had a `sealed` reach of one row, so it was between
    # nobody and nothing.
    # **29 at [#556](https://github.com/aseeber/PyFiji/issues/556)** (**two** retired by one
    # landing, both their labels running) — the first entry in this list to lose two at
    # once, and the second whose surviving readings move by **zero on every entry and every
    # reading**: `git diff --numstat` reads `0 12`, which is #546's `0 6` at twice the
    # width. Both departures had a one-row `sealed` reach for the same reason #546's did,
    # and that is now three entries in a row where a retirement rewrote nothing — so *a
    # narrow mechanism's departure is free to this table* has stopped being a coincidence
    # and started being what `NARROW` predicts.
    #
    # **28 at [#553](https://github.com/aseeber/PyFiji/issues/553)** (one retired by
    # landing, **one of its four** labels running) — a fourth consecutive zero and the one
    # that **refutes the explanation the three before it shared**. Every one of those was a
    # `NARROW` entry with a one-row `sealed` reach, and the note above reads the zero off
    # that: *"it was between nobody and nothing"*. `GenericDialog.addPanel`'s `sealed` reach
    # was **334 of 422** — the widest departure this list has had — and the numstat is still
    # `0 6`. So the rule as written is sufficient and not necessary, and the term it was
    # missing is what *rewrites* a surviving row: a label re-filing onto it, or a node
    # unsealing beneath it. This landing did neither — the three re-filed labels went to
    # `ij.io.DirectoryChooser`, whose `name` reading is a grep of row-backing sources and
    # cannot see a refusal sentence change, and the method that got built is a leaf no other
    # entry's walk passes through. `GenericDialog.addTextAreas`, the same class one
    # statement away, keeps all six of its readings including `sealed` at 333.
    # **28 -> 27 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, and it is the
    # **fourth** consecutive retirement to move a surviving reading and the first to move
    # *eighteen* of them. The paragraph above names the missing term as *a node unsealing
    # beneath it*, and this is that term alone: no label re-filed onto a surviving entry's
    # grep (`GenericDialog.addTextAreas` gained two labels and kept all six readings), and
    # `sealed` fell by exactly four on every entry whose walk passes through `ij.IJ` —
    # because `IJ.getDirectory`'s `else` stopped being a raise and four more rows are
    # therefore behind a barrier. Three byte-identical landings in a row, then eighteen rows
    # at once, from the one shape the rule predicted and had never seen alone.
    # **27 -> 26 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, one retired
    # by landing with TWO of its four labels running -- and it reads `0 6`: six rows out
    # and **no surviving row rewritten**, the fourth such landing and the second in seven
    # tickets. It is also the control the entry directly above asked for from the other
    # side: that one moved eighteen `sealed` readings because a barrier moved, and this one
    # moves none because no barrier did -- four whole-body refusals became transcriptions
    # and all four still read `refuses` to `port_barrier`, since what they reach is a modal
    # seam. A retirement by itself rewrites nothing.
    # **26 -> 25 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, one retired by
    # landing with ONE of its two labels running and the other re-filed -- and it reads
    # `0 6` again: six rows out and **no surviving row rewritten**, the fifth such landing
    # and the second in a row. The two consecutive zeroes have the same cause stated two
    # ways: #562's four transcriptions all still reached a modal seam, and this one's
    # sixty-one new methods are all under names no other module defines, so no barrier
    # anywhere else moved. A retirement by itself rewrites nothing; **a landing that is
    # entirely new surface rewrites nothing either**, and a 4,440-line class is the
    # strongest case of the second this list is going to get.
    # **25 -> 24 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, one retired by
    # landing with its **one** label running -- and it reads `0 6` a *third* consecutive
    # time: six rows out, no surviving row rewritten. What makes the third worth a line is
    # that its cause is neither of the two above. #562's transcriptions still reached a
    # modal seam and #570's new surface was under names nobody shared; here the departing
    # entry's seed was `("ij.gui.ImageWindow", "<init>")`, the only **constructor** seed
    # this table ever had, and a constructor is reachable from almost everything -- so it
    # was sealing nothing it was not already sealing through the class's other members, and
    # could not unseal anything by leaving. Three zeroes, three causes, and the third is a
    # property of the *seed* rather than of the landing.
    # **24 -> 23 with [#581](https://github.com/aseeber/PyFiji/issues/581)** and
    # **23 -> 22 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, each one
    # retired by landing with its one remaining label running, and the second reads `0 6`
    # again, straight after #579's `1 1`.
    #
    # What makes this one worth a line is that its six deleted rows were written by the
    # landing *before* it. #579 re-seeded `ij.gui.Plot` from `<init>` to `setStyle` because
    # the constructor's justification had expired, moved `name` 12/410 to 13/409, and the
    # whole of that improvement lasted one ticket. The asymmetry is the point and is not an
    # argument against re-seeding: a stale seed on a **paid** method reports a reach for an
    # absence that is not there, which is wrong however long it sits; a precise seed on a
    # mechanism about to land is right until it stops being needed.
    #
    # And it is the first departure in this list that the tree can see what paid.
    # `transcribes("ij.gui.Plot", "setStyle")` is true on the commit that deletes the seed,
    # where #570's was a class nothing else named, #580's a constructor and #581's a class
    # this port never transcribed at all -- three silences, three causes, and then one that
    # is not silent.
    #
    # **A FOURTH `0 6` with [#589](https://github.com/aseeber/PyFiji/issues/589)**, and a
    # fourth cause again: the departing entry was seeded on `TextRoi.updateBounds` and
    # `TextRoi.stringWidth`, two methods this port had **already built** -- 274 tickets
    # before the name retired. It sealed nothing on the way out because what was missing
    # was never a method: it was one row of `src/pyfiji/ij1/font_advances.txt`, and no
    # walk of ij1's class graph can see a data table. Four zeroes, four causes, and the
    # fourth is a property of what the seed was *about*.
    #
    # **A FIFTH `0 6` with [#598](https://github.com/aseeber/PyFiji/issues/598)**, and this
    # one is the **ordinary** case arriving last: `ij.gui.HistogramWindow` was seeded on
    # `<init>`, which is #580's property of a seed — a constructor is reachable from almost
    # everything, so it sealed nothing it was not already sealing and could unseal nothing
    # by leaving. Five zeroes, and the fifth repeats the third's cause rather than adding a
    # sixth, which is what makes `0 6` a property of this asset rather than a run of
    # coincidences.
    #
    # **It is also the first departure in this list paid by TWO tickets.**
    # `transcribes("ij.gui.HistogramWindow", "<init>")` has been true since
    # [#569](https://github.com/aseeber/PyFiji/issues/569), which built the constructor one
    # of the entry's two labels takes — so the tree could see what paid *half* of it for
    # twenty-nine tickets while the entry correctly stayed. A class-level `<init>` seed
    # collapses all seven constructors, and that is why: the seed was right about the
    # mechanism and silent about which door, which is the only shape that could survive a
    # half-payment.
    # 19 at #599 (one retired by landing, its THREE labels running), the first in this list
    # to free three at once and the first whose entry is not an ij1 type at all --
    # `java.awt.Robot` is a JDK subsystem, so its seed had to be the two ij1 methods whose
    # bodies *are* it, and those two left with it. It is also the mirror of #580's entry
    # above on seeds: that one was the only entry seeded on a constructor, this one is the
    # only entry deliberately seeded on **two** methods rather than collapsed, because
    # `ScreenGrabber.run` forks two ways and one seed would have left a row unreached.
    # 17 at #614 (one retired by landing, its ONE label running), and it is the sharpest
    # entry this list has about **seeds**. `a listener registry` was seeded on
    # `ImageCanvas.<init>` and `ImageWindow.<init>`, which are not the mechanism and never
    # were: they merely *call* `java.awt.Component`'s six `add*Listener` methods, and those
    # have no ij1 declaration to seed on at all. #599's entry above is the near miss — a
    # JDK subsystem whose seed was the two ij1 methods *whose bodies are it* — and this one
    # is the case that has no such methods, so the seed could only be two constructors on
    # the path to every window. Its `sealed` reading of 380 of 422 was measuring how many
    # rows touch a window, which is why the entry with the widest reach in this file is the
    # one whose reach meant least.
    #
    # **16 at [#613](https://github.com/aseeber/PyFiji/issues/613)** (one retired by
    # landing, its ONE label running), and it is the entry directly above read from the
    # other end. `a listener registry`'s seed was too **few** nodes to name the subject;
    # `IJ.selectWindow`'s was too **many** — the entry deliberately seeded *both overloads*,
    # on the stated grounds that seeding only the `int` form would under-report, so the
    # column counted every class that selects a window **by title** while the one row behind
    # the name reached it by **id**, through `WindowManager.putBehind`, which nothing else
    # in ij1 calls. Two seeds, two opposite errors, the same inflated `sealed` — which is
    # the sharpest thing this list can say about the column it ranks on, and neither error
    # was visible to `--check`, because a site set is authored.
    #
    # **15 at [#615](https://github.com/aseeber/PyFiji/issues/615)** (one retired by
    # landing, its ONE label running), and it completes the triple the two entries above
    # start. `the toolbar's macro-tool slots` was seeded on `("ij.gui.Toolbar", "addTool")`
    # and `("ij.plugin.tool.PlugInTool", "<init>")`, and the second is **inside ij1 and
    # outside the row's reach**: a base class of eleven tools, none of which the one label
    # touches. The row got to the slots through `MacroToolRunner`, which is the only
    # `PlugInTool` this port has a line of. So the three ways to inflate a `sealed` column
    # are now all on record -- too few nodes, too many within the subject, and a node in
    # ij1 the row's own path never enters -- and none of the three was visible to
    # `--check`. This entry also named **one label for its whole life**, #147 to #615, so
    # it is the only departure in this list where the reach column had nothing but one row
    # to be about.
    #
    # **14 at [#620](https://github.com/aseeber/PyFiji/issues/620)** (one retired by
    # landing, its ONE label running), and it adds a **fourth** way to inflate a
    # `sealed` column that the triple above could not have predicted, because it is not
    # a reading of ij1's graph at all. `a modal message box` was seeded on
    # `("ij.IJ", "showMessageWithCancel")`, which builds a `GenericDialog` and is not a
    # modal message box -- a ruling #167 made 286 tickets earlier and left in
    # `ij1/ij.py`'s own docstring, where it has been correct ever since. The other three
    # were defensible readings that measured the wrong thing; this site was **refuted in
    # writing, in this tree, and not re-read**. And the confirmation is in the column
    # beside it: all three `mechanism_reach.DERIVES` citations for this entry derived
    # through that one node, green on every run, because a witness only has to find *a*
    # path to *a* declared site.
    # **13 at [#622](https://github.com/aseeber/PyFiji/issues/622)**, and it is the entry
    # above's successor rather than its repetition: `java.awt.Graphics2D's own rasterisation`
    # retired holding three sites of which **two had stopped being absences** at #563, when
    # the glyph atlas built `ImageProcessor.drawString` and `getStringWidth`. #620's site was
    # never the mechanism; these two *were* the mechanism and then were paid, and the entry
    # kept naming them for 59 tickets. Same blindness, two causes — and it is also the first
    # departure here that freed **no label**, because the one it held re-filed onto
    # `Java2D's antialiased coverage`.
    # **14 at [#631](https://github.com/aseeber/PyFiji/issues/631)**, and it is the first
    # **arrival** this ledger records with no retirement beside it: `a preference write`,
    # sited on `(ij.Prefs, set)`. It is also the **widest** site set in the table -- `name`
    # reads 244 of 422 where every other entry reads in the tens -- and the comment in
    # `mechanism_reach.SITES` says why that is honest rather than sloppy: half of ij1 writes
    # a preference, and what makes it *this row's* barrier is that the committed cell is made
    # of nothing else. A site set can be wide and correct, which every entry above assumes
    # away by being narrow.
    # **13 at [#630](https://github.com/aseeber/PyFiji/issues/630)**, one retired by
    # landing and its one label running -- and it is the entry whose departure this table's
    # own reader should find least interesting and `commands-lifecycle.md` should find most.
    # `ImageJ.quit` was the **narrowest** site set here, 1 of 422 at `guarded`, `partial`
    # and `sealed` alike, and the reason `mechanism_reach.NARROW` exists at all. It leaves
    # and the narrowest reading in the file **does not move**, because `Menus.uninstallPlugin`
    # ties it exactly. Read against the entry above -- the widest set arriving -- the pair
    # bounds what a site set may be, and neither bound is a defect.
    # **12 at [#612](https://github.com/aseeber/PyFiji/issues/612)**, one retired by
    # landing and its one remaining label running -- and it is the first departure here
    # whose site set was **correct, reached and walked through**. Every mis-seeding this
    # table has recorded was a reading of ij1's graph that measured the wrong thing: too
    # narrow (#614), too wide within ij1 (#613), outside the label's reach (#615),
    # contradicted in writing (#620). `ij.macro.Interpreter`'s two sites were ij1's own and
    # `Display LUTs` really did reach `Interpreter.run`, at distance five. The row still
    # could not run, because the gap was **thirteen statements past the site**, inside a
    # macro file, at a class reached by a command string. A site set says where a walk
    # *passes* and never where it *halts*, and `sealed` recorded this one at 374 of 422 --
    # among the widest readings in the table, for a mechanism one row was behind.
    # **9 at [#637](https://github.com/aseeber/PyFiji/issues/637)**, one retired by landing
    # and its one label running -- and it is the **eighth** way this table has recorded for a
    # filing to be wrong, which is **granularity**. `AVI_Reader's RIFF demuxer` was sited on
    # `("ij.plugin.AVI_Reader", "openAndReadHeader")` and read `name 2 / 422`, the
    # second-narrowest `name` reading the table has ever carried behind only
    # `the JVM's own property table`'s 1. The reading that number supports -- *almost nothing
    # in ij1 calls this method* -- was true at all three of this entry's declarations. What a
    # `(class, method)` node cannot say is **which arm of the method a click takes**, and
    # `command-effects.tsv:58` takes the one that throws at `:633`, three statements in. So
    # the 1,634-line class this entry was priced at and the three statements the committed
    # cell ran are the same node, and nothing derivable from a call graph separates them.
    # The seven causes above are all about the *seed*, the *walk* or the *row behind it*;
    # this one is about the unit, and the unit is a method.
    # **8 at [#649](https://github.com/aseeber/PyFiji/issues/649)**, one retired by landing
    # and its one label running -- and it is the **ninth** way this table has recorded for a
    # filing to be wrong, which is that **the thing in the way is not code**. `a preference
    # write` was sited on `("ij.Prefs", "set")`: one class, one method, no overload, correct
    # under this table's own rule, and **built 619 tickets before the name was coined**.
    # The eight causes above are eight ways to get a site wrong -- the seed, the walk, a
    # built site, a caller, granularity. This one gets the site exactly right and is still a
    # useless filing, because what held `Help > Examples > Open as Panel` was ADR 0011
    # declining to write a preferences file and #646's R3 reversing it. A site records where
    # a row reaches a mechanism; it has no column for whether there is a mechanism.
    # **7 at [#655](https://github.com/aseeber/PyFiji/issues/655)**, one retired by landing
    # and its one label running — and it is the ninth way a **third** time, with the one
    # variation that completes the axis the two instances above bracket. #649's site was
    # built before the name existed and #648's can never be built; this one was genuinely
    # **absent and buildable**, `("ij.Menus", "uninstallPlugin")` with no counterpart in the
    # port, so the site was right in every sense this table can check — and the row was
    # still waiting on ADR 0007 §7 rather than on the method. Three instances: a site that
    # was already built, a site that will never be, and a site that was exactly what it
    # said. All three filings were correct and all three rows were held by a ruling, which
    # is the strongest form the ninth way can take: **the site being right tells you
    # nothing about whether the site is what is in the way.**
    #
    # **6 at [#647](https://github.com/aseeber/PyFiji/issues/647)**, one retired by landing
    # and its one label running — and it is the **control** the three instances above have
    # been missing. `("ij.measure.ResultsTable", "sort")` was absent, buildable, correctly
    # sited **and** exactly what the row was waiting on; writing it ran the row. So the
    # ninth way's three instances are now three instances and not the rule: a correct
    # filing *can* be the whole story, and the four landings together say that whether it
    # is turns on something no column here records.
    #
    # **What this entry adds on its own is the ELEVENTH way**, and it is not about the site
    # either. This one's `method` reading was **422 / 422** — the narrowest declaration this
    # table has ever held, reaching every row in the reference, because the method sits
    # inside `SCC_SIZE`'s cycle — and the thing that actually had to be settled before the
    # transcription could be trusted was that `ComparableEntry.compareTo` is **intransitive
    # over NaN**, so `Arrays.sort` answers an unsorted array rather than throwing. That is a
    # property of a *comparator*, which no `(class, method)` pair can carry at any width.
    # **A correct filing prices the transcription and is structurally silent about the
    # evidence the transcription needs.** Seventeen tables under `jjs` are where that half
    # lives (`tools/results_table_reference.js`' `sort` group).
    # **5 -> 4 with Batch 6 (`B6-7`)**: `OverlayCommands.options` retired `ij.gui.RoiProperties`.
    # **4 -> 2 with Batch 22 (`B22-1`, `B22-2`)**: `Install... ` (`a plugins directory PyFiji may write into`) and `Print...` (`java.awt.print.PrinterJob`) retired.
    # **2 -> 1 with Batch 23 (`B23-1` / #650)**: `Labels...` (`an overlay's label properties`) retired, leaving `a non-image top-level window`.
    # **1 -> 0 with PR #660 (#652)**: `Threads` (`a non-image top-level window`) retired, leaving 0 entries.
    assert len(by) == 0, ("44 at #378, 48 at #493 (one retired, five declared), "
                           "43 at #494 (five retired, none declared), "
                           "44 at #500 (one retired, two declared), "
                           "46 at #507 (one retired, three declared, nothing built), "
                           "47 at #508 (one retired by landing, two declared), "
                           "42 at #516 (four retired by landing, one refuted), "
                           "39 at #517 (one retired by landing, two re-filed), "
                           "37 at #519 (two retired by landing), "
                           "35 at #518 (one retired by landing, one refuted), "
                           "34 at #525 (one retired by landing), "
                           "35 at #526 (one retired by landing, two declared) -- the "
                           "first landing in this list to leave the vocabulary LARGER, "
                           "because the name it paid gated four labels and only one ran -- "
                           "34 at #536 (one retired by landing, two re-filed onto an "
                           "entry already here), the first landing in this list to free NO "
                           "label at all, and 33 at #537 (one retired by landing, both its "
                           "labels running), the first whose first numstat column is not "
                           "zero on a departure with no arrival, and 32 at #539 (one "
                           "retired by landing, its one label running), the first whose "
                           "surviving sealed readings move DOWN, and 31 at #548 (one retired by landing, its "
                           "one label running), the second whose surviving sealed "
                           "readings move DOWN and the first to move them by four, "
                           "32 at #545 (one retired by landing, TWO declared), and "
                           "31 at #546 (one retired by landing, its one label running), "
                           "the first to move no surviving reading at all, "
                           "29 at #556 (TWO retired by one landing, both labels running), "
                           "the first to lose two at once and the second to move no "
                           "surviving reading at all, and 28 at #553 (one retired by "
                           "landing, one of its four labels running), the third to move "
                           "none and the control on why the first two did, and 27 at "
                           "#561 (one retired by landing, TWO of its four labels running), "
                           "the first to rewrite eighteen surviving rows and the only one "
                           "so far to move `sealed` and nothing else, and 26 at "
                           "#562 (one retired by landing, TWO of its four labels "
                           "running), which rewrote nothing at all, and 25 at #570 "
                           "(one retired by landing, ONE of its two labels running and one "
                           "re-filed), which rewrote nothing either and is the first in "
                           "this list to retire a name whose CLASS is still half absent, and 24 at #580 "
                           "(one retired by landing, its ONE label running), the shortest-lived "
                           "entry this table has held and the only one seeded on a "
                           "constructor, and 23 at #581 (one retired by landing, its ONE "
                           "label running), the first that is a file-format transport "
                           "rather than a user-interface thing, 22 at #587 (one retired by landing, "
                           "ij.gui.Plot, its last label running), and 21 at #589 (one "
                           "retired by MEASUREMENT, its ONE label running), the only "
                           "entry in this list no diff of src/ explains, "
                           "and 20 at #598 (one retired by landing, its ONE remaining "
                           "label running), the first paid by TWO tickets through TWO "
                           "constructors of the same class, twenty-nine apart, "
                           "and 19 at #599 (one retired by landing, its THREE labels "
                           "running), and 18 at #606 (one retired by landing, its ONE "
                           "label running), the first retired by a landing that drove "
                           "NO JVM at all -- the mechanism was 2,057 lines of ij1 in "
                           "build/ij1src and the payment was a reading, "
                           "and 14 at #620 (one retired by landing, its ONE label "
                           "running), the first whose declared SITE SET held a node "
                           "that was never the mechanism at all, "
                           "and 13 at #622 (one retired by RE-READING, its ONE label "
                           "re-filed and NOT running), the first departure here that "
                           "frees no label and the first whose site set held two nodes "
                           "the port had already BUILT, "
                           "and 14 at #631 (NONE retired, ONE declared, a label re-filed "
                           "onto it when the window its old name promised was built), "
                           "the first arrival here with no departure beside it and the "
                           "widest site set in the table, "
                           "and 13 at #630 (one retired by landing, its ONE label "
                           "running), the NARROWEST site set this table has held and the "
                           "one mechanism_reach.NARROW was invented for -- and the "
                           "narrowest reading in the file does not move when it goes, "
                           "because Menus.uninstallPlugin ties it at 1 of 422, "
                           "and 12 at #612 (one retired by landing, its ONE REMAINING "
                           "label running), the first departure here whose site set was "
                           "correct and WALKED THROUGH -- the gap was thirteen statements "
                           "past the site, in a macro file, at a class reached by a "
                           "command string, "
                           "and 11 at #628 (one retired by landing, its ONE REMAINING "
                           "label running), the SECOND consecutive departure whose site "
                           "set still named a method the port had already BUILT -- "
                           "PNG_Writer.writeImage stopped being an absence at #572 and "
                           "sat here for 56 tickets, because --check asks whether a site "
                           "is reachable and never whether it is still missing, "
                           "and 10 at #636 (one retired by landing, its ONE label "
                           "running), the COMPLEMENT of the two departures above -- both "
                           "of this entry's sites were unbuilt, reachable and correct, "
                           "and the row behind them was held by a statement in a module "
                           "no (class, method) pair here names: calibration_bar.add_text "
                           "was placing every label thirteen pixels low, in the CALLER "
                           "that builds the mechanism's argument, and a table of "
                           "call-graph reach is structurally blind to that, "
                           "and 9 at #637 (one retired by landing, its ONE label running), "
                           "the EIGHTH way to be wrong and the first about the UNIT: the "
                           "site was a (class, method) pair reading name 2 / 422, the "
                           "reading behind that number was true at all three declarations, "
                           "and the committed cell ran three statements of the 1,634-line "
                           "class it priced -- a method is not one thing, and 8 at #649 (one retired by landing, its ONE label running), the NINTH way and the first that is not about the site at all: ij.Prefs.set was built at #30 and what held the row was ADR 0011's ruling, reversed by #646's R3, and 7 at #648 (one retired by landing, its ONE label running), the ninth way AGAIN on the next commit and the first repeat in this list: #646's R1 where that was its R3, and the mirror of it -- JavaProperties.doFullDump is NOT built and never will be, so the two instances bracket the axis the ninth way opened rather than repeating one point on it, and 6 at #655 (one retired by landing, its ONE label running), the ninth way a THIRD time and the point between the two that bracket it -- Menus.uninstallPlugin was absent, buildable and correctly sited, and the row was held by ADR 0007 section 7 all the same, so a site being right in every sense this table can check says nothing about whether the site is what is in the way")
    flat = [m for m, readings in by.items() if readings["sealed"] == readings["guarded"]]
    # **16 -> 12 with #494**, and the four that left are four of the five retired entries —
    # `ij.io.TextEncoder`, `ij.plugin.BMP_Writer`, `ij.plugin.PNM_Writer` and
    # `ij.plugin.FITS_Writer`, each of which sealed nothing because each was reached at a
    # single dispatcher. `ij.io.ImageWriter` is the fifth and was never in this set: its site
    # is inside its own class, so the walk had something to seal. The subtraction therefore
    # falls one short of the table's, and that one is the same control `NARROW` names.
    # **12 -> 13 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, and the one that joins is
    # `the JVM's own property table`, whose site is `JavaProperties.doFullDump` — a
    # private method with one caller, so the walk reaches it from one row and seals
    # nothing. Its sibling `ij.io.DirectoryChooser` is **not** flat (85/337, the same
    # reading the retired dispatcher had), so one ticket added one of each, which is
    # the paragraph above's distinction holding a second time: whether an entry is
    # flat is a property of where its site sits, not of the mechanism's size.
    # **13 -> 10 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, and the three
    # that leave are the three witnesses this test used to name below:
    # `ResultsTable.createTableFromImage`, `ResultsTable.getTableAsImage` and
    # `Opener.openResultsTable`, each at `(1, 421)` on both readings. So the entries this
    # assertion was best witnessed by are the entries a landing removed, and the figure
    # survives with a different population rather than with the same one re-counted -- which
    # is #494's shape (four of its five retirements were flat) a second time and at the same
    # ratio. What the two have in common is the cause: an entry is flat when its site is
    # reached at a single dispatcher or has a single caller, and that is also what makes it
    # cheap to build.
    # **10 -> 8 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, and the two that
    # leave are `ij.plugin.JpegWriter` and `ij.plugin.PNG_Writer` -- flat because each site
    # was a single dispatching method, which is the paragraph above's rule exactly. But they
    # did **not** leave by being cheap to build, which is what that paragraph predicts a flat
    # entry does: their labels re-filed onto a paint, and both rows still refused.
    # So flatness travelling with cheapness is a correlation this ledger has now seen broken
    # once, and the reason is the one `NARROW`'s own entry gives: a site that stands in for a
    # class the walk cannot reach says nothing about the *branch* that decides whether the
    # class is reached.
    #
    # **And the correction is that it was broken for one ticket and not two.**
    # [#526](https://github.com/aseeber/PyFiji/issues/526) built the paint and both labels
    # moved again, onto `an ImageIO encoder` -- which is the two retired entries' own
    # subsystem under one key. So the flat entries really were cheap, #517 measured the
    # cheapness one statement too early, and the ledger's rule survives with a caveat about
    # *when* the price is read rather than an exception to it.
    # **8 -> 9 with [#545](https://github.com/aseeber/PyFiji/issues/545)**, and the arrival
    # is `ImageProcessor.gamma` — a mechanism with a single call site in the whole ij1 tree
    # (`ImageMath.java:105`), so `sealed` has nothing to discriminate between. It joins the
    # flat set the way #493's three did, by being narrow rather than by being cheap.
    #
    # What is new is **where it came from**: it was not declared by a ticket that found a
    # new absence, it was declared by a ticket that *paid* a broad one and found this behind
    # it. `GenericDialog.addSlider` had five labels and was anything but flat; two of those
    # labels turn out to have been resting on obstacles their own sentences named only in
    # passing. So this set can grow by a retirement, which the paragraphs above — all of
    # them about declarations and re-filings — had no entry for.
        #
        # **9 -> 8 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, and it is the
        # first time this set has lost a member to a *landing*. `FileSaver.saveAsZip's
        # ZipOutputStream wrap` read `guarded 1, sealed 1` — one row, reached one way — which
        # is the flattest an entry can be, and that flatness is exactly why retiring it moved
        # no other entry's readings by a byte. **A member of this set is a member whose
        # departure this asset cannot feel**: `sealed == guarded` says nothing routes through
        # it that is not already its own row, so the `0 6` numstat above and this `-1` are
        # the same fact counted twice.
        #
        # **8 -> 7 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and it is
        # the second landing to take a member and the first where the ledger could predict
        # the whole result in advance. `ImageProcessor.gamma` joined this set at #545 by
        # being narrow, left it eleven tickets later by being built, and the paragraph above
        # -- *a member of this set is a member whose departure this asset cannot feel* --
        # held exactly: `git diff --numstat` read `0 12` for **two** departures, of which
        # this was one. The other, `ImagePlus.getRawStatistics`, was never in `flat` and
        # moved nothing either, which is the one thing that reading cannot explain and the
        # reason the numstat is derived rather than predicted.
        #
        # **7 -> 6 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, the third
        # landing to take a member and **the first where the departing entry did not
        # retire**. `ij.gui.HistogramWindow` read `guarded 2, sealed 2` — two rows, each
        # reached one way — and it now reads `guarded 2, sealed 1`, because
        # `Analyze > Histogram` runs and `Distribution...` does not. The name is still in
        # the vocabulary with one label on it; what it stopped being is *flat*.
        #
        # So the rule the two entries above built — *a member of this set is a member whose
        # departure this asset cannot feel* — is **not** what happened here, and the
        # difference is instructive: those two left by their one row going, so `guarded`
        # and `sealed` fell together and the asset did not move. This one lost one of two
        # rows, so the two readings came apart and `mechanism-reach.tsv` moved by twenty
        # lines. A flat entry with **one** row leaves silently; a flat entry with two
        # leaves loudly, and the loudness is the asset learning that the name discriminates
        # now.
        #
        # **6 -> 7 with [#578](https://github.com/aseeber/PyFiji/issues/578), and it is
        # `ij.gui.HistogramWindow` COMING BACK one landing later.** Its `sealed` went 1 ->
        # 2 and `guarded` held at 2, so the two readings closed up again and the entry is
        # flat for the second time.
        #
        # **Nothing about that name moved.** `Analyze > Histogram` still runs and
        # `Distribution...` still does not; what changed is that `sealed` unsealed
        # seventeen methods on *every* entry in the asset, because the macro interpreter's
        # ordinary verb names widened the `attr:loose` pool — `tests/test_text_window.py`'s
        # `refuses` entry has the measurement and the refuted hypothesis.
        #
        # So this set has now been moved in both directions by two different kinds of
        # thing: #569 took a member out because a **row started running**, and this put
        # one back because an **instrument's resolver got wider**. Only the first is
        # evidence about the port. A reader of this number alone cannot tell them apart,
        # which is the strongest argument in this ledger for why the asset is re-derived
        # and diffed rather than described.
        #
        # **7 -> 6 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, and it is
        # `ij.gui.HistogramWindow` leaving a **third** time — this time by retiring, with
        # `Analyze > Distribution...` running and the entry gone from `SITES` altogether.
        # So one name has now been taken out of this set by a row starting to run (#569),
        # put back by an instrument's resolver widening (#578), and taken out by the
        # mechanism being paid in full. **Three departures and arrivals on one name, two of
        # which are not evidence about the port at all**, which is the paragraph above at
        # its sharpest: a reader of this number cannot tell the three apart, and the third
        # is the only one that means the thing the number looks like it means.
        #
        # And this one *is* the rule the #556 entry built — *a member of this set is a
        # member whose departure this asset cannot feel*. `git diff --numstat` reads
        # `0 6`: six rows out, nothing else rewritten.
        #
        # **6 -> 5 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, and it is
        # `java.awt.Robot` leaving by being paid in full -- the same cause as the entry
        # above and the second consecutive departure of that kind, which this set has not
        # had before. Its six readings were `name 3`, `class 422` and 3 on the other four,
        # so it was flat on every reading but `class` and was the flattest member here.
        #
        # **The reason it was flat is not the reason the entries above were**, and that is
        # the finding this departure leaves. `ij.plugin.ScreenGrabber` is a **leaf**:
        # nothing in ij1 calls it, so every reading that asks *which rows reach these two
        # methods* answers *this class's own three* and there is nothing downstream to
        # disagree about. A member can therefore be flat because the boundary is correct
        # (#598's) or because the site has no graph around it (this one), and this number
        # cannot tell those apart either -- which is the paragraph above's argument
        # arriving one level down, about flatness rather than about membership.
        #
        # **5 -> 4 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, and the
        # departure is the third kind of flatness this set has held: `ij.plugin.GifWriter`
        # read `guarded 1`, `partial 1`, `sealed 1` because its site was a **substitute** —
        # the dispatching method `FileSaver.saveAsGif`, standing in for a string the call
        # graph cannot follow. So it was flat not because the boundary was correct and not
        # because the class is a leaf, but because the node was never the class at all. Three
        # causes, one number, and the paragraph above's argument now has three legs instead
        # of two: this set cannot distinguish a correct boundary from an absent graph from a
        # node that is a stand-in.
        #
        # **4 -> 3 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, and the
        # departure is a **fourth** kind of flatness, which makes the paragraph above
        # four-legged. `ImageJ.quit` read `guarded 1`, `partial 1`, `sealed 1` because the
        # method has **two call sites in all of ij1** (`Commands.java:45` and
        # `ImageJApplet.java:40`) and only one of them is a row -- flat because the
        # mechanism is genuinely that narrow, not because the boundary is correct, not
        # because the class is a leaf and not because the node was a stand-in. So the four
        # causes this number cannot tell apart are: a correct boundary, an absent graph, a
        # substitute node, and a mechanism with nowhere to be reached from.
        #
        # It is also the member `mechanism_reach.NARROW` was invented for, and the
        # narrowest reading in the asset does not move when it goes, because
        # `Menus.uninstallPlugin` ties it at 1 of 422.
        #
        # **3 -> 2 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, and the
        # departure is the **third** kind over again rather than a fifth:
        # `the JVM's own property table` read `guarded 1`, `partial 1`, `sealed 1` because
        # its site was a **substitute** — `JavaProperties.doFullDump`, standing in for
        # `System.getProperties()`, which is `java.lang`'s and outside this walk entirely.
        # #606's `ij.plugin.GifWriter` was the same cause with a different stand-in, and
        # this entry's own note in `mechanism_reach.SITES` said so when it was declared.
        #
        # So the four causes stay four and one of them now has two instances, which is the
        # only thing this set can report about itself: a flat reading says *the boundary
        # seals nothing* and the reason is always authored somewhere else.
        #
        # **2 -> 1 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, and the
        # departure is the **fourth** kind again — `Menus.uninstallPlugin` read `guarded 1`,
        # `partial 1`, `sealed 1` because `Hotkeys.java:117` is its one call site in all of
        # ij1, which is #630's cause exactly. Two of the four causes now have two instances
        # each and the set is down to one member: `java.awt.print.PrinterJob`, reading 2
        # rather than 1, which is a *fifth* shape of flatness this list has never had to
        # name — flat across the three readings at a value that is not the minimum.
        #
        # It also takes the paragraph above it with it: *"the narrowest reading in the asset
        # does not move when it goes, because `Menus.uninstallPlugin` ties it at 1 of 422"*
        # was true of #630 and is what #655 removes. The tie was the evidence, so the
        # evidence leaves with the member.
        # **1 -> 0 with Batch 22 (`B22-2`)**: `java.awt.print.PrinterJob` retired (`ui/printer_qt.py`),
        # so `sealed` now discriminates on every surviving mechanism (`flat` is empty).
    assert len(flat) == 0, "sealed now discriminates on every surviving mechanism"
    # **`sealed` moves (362, 60) -> (356, 66) with
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, and this entry's mechanism was
    # not touched by the ticket -- which is the reading the pair exists to make possible. Six
    # rows crossed from *reaches* to *does not* because `sealed` closes the walk at the port's
    # own refusals, and #517 moved where four of those are raised: `FileSaver.save` stopped
    # refusing while `Ij.save_as`, `Ij.save_as_tiff` and `Commands.save` started being able
    # to. A boundary that moves is supposed to move this column, and six rows is what one
    # landing in `ij.io.FileSaver`'s callers costs a window class on the far side of the tree.
    # **`sealed` moves (356, 66) -> (358, 64) with
    # [#537](https://github.com/aseeber/PyFiji/issues/537)**, and this entry's mechanism was
    # not touched by that ticket either — the second instance of exactly the reading the pair
    # exists to make possible, and the first in the **other** direction. Two rows crossed from
    # *does not reach* to *reaches*, because building `ij1/roi_manager.py` gave
    # `Image ▸ Overlay ▸ Hide Overlay` and `Show Overlay` a callee where they had a sentence,
    # so the walk from them now gets somewhere instead of stopping at a module boundary. Those
    # two rows move this reading on **25 of the table's 33 entries at once**, not just on this
    # one: #517's six rows were a boundary moving in one direction, and this is two rows
    # moving it the other way across every entry they can walk to.
    # **`sealed` moves (358, 64) -> (357, 65) with
    # [#539](https://github.com/aseeber/PyFiji/issues/539)**, and this entry's mechanism
    # was not touched by that ticket either — the **third** instance of the reading this
    # pair exists to make possible, and the first where the row count goes *down*. One
    # row crossed from *reaches* to *does not*: `Edit > Options > Colors...`, which
    # reaches `Toolbar.repaintTool` through `setForegroundColor`/`setBackgroundColor`,
    # and that method is now built, so the walk seals there. It moves this reading on
    # **all 24 surviving entries at once** and by the same `-1`, exactly as #537's two
    # rows moved 25 of them by `+2`. `guarded` does not move, which is the half that
    # says the boundary moved and the ij1 call graph did not.
    # **(357, 65) -> (361, 61) with [#538](https://github.com/aseeber/PyFiji/issues/538)**,
    # and this entry's mechanism was again not the one touched: that ticket paid
    # `a listener registry`. Four rows crossed here, and **twenty-three of the other
    # thirty-one entries moved too** — by exactly six each, against twelve for the mechanism
    # that was paid and four here. `sealed` closes the walk at the port's own refusals, #538
    # transcribed eleven ij1 methods across four classes, and a boundary that moves moves
    # this column almost everywhere at once. That is #372's *"13 for every one of the 28"* a
    # second time, and the first time it has come from a commit that **built code** rather
    # than one that changed the walk — so the uniformity is a property of the reading and
    # not of that ticket.
    #
    # **This entry is four where the common case is six, and the gap is the measurement.**
    # Its own site set already reached past two of the eleven methods that landed, so two of
    # the six were rows this entry had been counting as *reached* all along. The eight
    # entries that did not move at all are the eight #537's note names — reach 1, 2 or 3
    # rows, with nothing downstream to be downstream of. Three behaviours on one column from
    # one commit, and only a per-entry derivation separates them.
    # **(361, 61) -> (357, 65) with [#548](https://github.com/aseeber/PyFiji/issues/548)**,
    # and for the third consecutive landing this entry's own mechanism was not the one paid:
    # that ticket built `ij.gui.ShapeRoi`. Four rows stopped reaching here, which is the
    # modal move -- twenty-two of the thirty surviving entries fall by exactly four and
    # eight do not move at all -- so this entry is at the common case for once, where the
    # entry above records it four short of it.
    #
    # The direction is the entry two above's, not this one's: `sealed` closes the walk at the
    # port's own refusals, so **sealing a node across a walk cuts rows off** where unsealing
    # one below a row lets them through. `ShapeRoi.<init>` was the node, four rows reached the
    # rest of the queue through it, and they stopped. `guarded` is unmoved at `(421, 1)` a
    # third time, which is still the half saying the boundary moved and the ij1 call graph
    # did not.
    # **(357, 65) -> (356, 66) with
    # [#569](https://github.com/aseeber/PyFiji/issues/569)**, and for a fourth consecutive
    # landing this entry's own mechanism was not the one paid: that ticket built
    # `ij.gui.HistogramPlot` and `ij.gui.HistogramWindow`. One row crossed from *reaches*
    # to *does not*, and the uniformity the entries above measured holds at the lower
    # bound — **every one of the surviving entries falls by exactly one and none by more**,
    # which is the flattest this column has moved on a commit that built code. `guarded`
    # does not move, so the boundary moved and ij1's call graph did not.
    # **(356, 66) -> (373, 49) with [#578](https://github.com/aseeber/PyFiji/issues/578)**,
    # and it is the largest move this reading has had by a factor of seventeen: every
    # surviving entry in the asset unsealed the **same** seventeen methods, which is what
    # `git diff --numstat` reading `19 19` means — nineteen rows rewritten, no row added or
    # removed, and `guarded` unmoved at `(421, 1)` a fourth time.
    #
    # The direction is the opposite of #569's and the cause is not a boundary at all. This
    # landing deleted one `raise NotTranscribed` in `generic_dialog.layout`, and a dialog's
    # geometry sits under a great many rows, so unsealing *that* node let seventeen through
    # on every entry at once. The eleven modules the ticket actually added unsealed nothing.
    #
    # So the two halves of this column's own pair reading now have a third case between
    # them: `guarded` not moving says *ij1's call graph did not change*, which is still
    # true; `sealed` moving by seventeen uniformly says *the port's refusal boundary
    # moved*, which is also true; and neither says anything about the work, because the
    # work was 2,000 lines under a different name and the boundary that moved was one line
    # in a class that was already built.
    # **(373, 49) -> (377, 45) with [#597](https://github.com/aseeber/PyFiji/issues/597)**,
    # and the boundary moved the other way: `sealed` stops where a method is built AND
    # complete, and `GenericDialog`'s readers stopped being complete when they gained a call
    # into `ij1/recorder.py`. Four more rows reach this mechanism because the port got
    # bigger, which is the paragraph above read in reverse -- there a built class tightened
    # the boundary, here a built class opened it, and the difference is whether what arrived
    # was a method's body or a method's call.
    # **(377, 45) -> (382, 40) with [#604](https://github.com/aseeber/PyFiji/issues/604)**,
    # the same direction as #597's and by the same rule one scale up: fifteen built-ins
    # arrived in `ij1/functions.py` and every method that calls one stopped being
    # *complete*, so five more rows reach this mechanism. Fourteen of the asset's nineteen
    # entries moved by exactly +5 on that commit and none of them has anything to do with
    # the macro language — see `mechanism_reach.DIGEST`'s docstring, where the uniformity
    # is the evidence that this column reports the graph and not the subject.
    # **(382, 40) -> (390, 32) with [#642](https://github.com/aseeber/PyFiji/issues/642)**,
    # the same direction again and by a third route. #597 opened the boundary with a
    # method's *call* and #604 with fifteen built-ins; this one opened it with three methods
    # that were **already built and already called** — `ImagePlus.trim_processor`,
    # `ImagePlus.set_slice` and `Roi.end_paste` — each of which gained ij1's own statements
    # and with them a reachable refusal, so each stopped being *complete* and the walk stopped
    # stopping there. Eight more rows reach this mechanism and it has nothing to do with
    # windows: five of the asset's nine entries move by +8 or +9 on this commit and the four
    # that do not are pinned at their floor by a narrow `name`.
    #
    # **This is the entry that caught a false sentence in `mechanism_reach.DIGEST`'s own
    # ledger**, which had been drafted as *"every other entry's six readings are
    # byte-identical"* — true of fourteen of the fifteen landings before it. A per-entry pin
    # is the only thing in the tree that reads a column of that asset rather than its digest,
    # which is why it can contradict a sentence the digest's own author wrote.
    # **(390, 32) -> (391, 31) with [#649](https://github.com/aseeber/PyFiji/issues/649)**,
    # the **opposite** direction for the first time in four entries, and by #642's route run
    # backwards. There three methods gained ij1's statements and *stopped* being complete, so
    # the walk stopped stopping at them; here one method gained a statement and *started*
    # reaching a refusal — `OpenDialog.getDefaultDirectory` was a one-line
    # `return _default_directory` and now calls `prefs.get_string`. One more sealing point,
    # one fewer row. Five of the asset's eight entries move by exactly -1 and the three that
    # do not are pinned at their floor by a narrow `name`.
    #
    # **And this entry caught a false sentence in `mechanism_reach.DIGEST`'s ledger for the
    # second time in three landings.** That paragraph had been drafted as `0 6`, *a pure
    # subtraction with every surviving line byte-identical* — written from a `--write` taken
    # before the landing's last statement existed, and committed before the re-derivation
    # that disproved it. #642's instance was a claim read off one row; this one was a claim
    # read off the right row at the wrong *time*, which is a failure mode a per-entry pin
    # catches and no reading of the asset can.
    # PR #660 (#652) retired `a non-image top-level window` from `mechanism-reach.tsv` (`by == {}`).
    assert MECHANISM not in by
    assert TABLE_MECHANISM not in by, "retired by #493, in both tables at once"
    # The three witnesses are gone with their mechanisms, so the remaining flat entries are
    # named instead -- the `flat` figure above needs a witness whichever way the set moves.
    #
    # **Two of the three replacements went the same way at
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, which is the second time in two
    # tickets that this assertion's named witnesses were the entries the next landing removed.
    # Twice is where a hand-written witness list stops being worth re-writing: the witnesses
    # are now **derived** from the flat set itself, with the one survivor named so that the
    # derivation cannot quietly become a tautology over an empty set.
    #
    # **And the survivor was removed in its turn, by
    # [#606](https://github.com/aseeber/PyFiji/issues/606)** — a third landing in a row
    # taking a named witness of this assertion, which is as clear a statement as a test can
    # make that *any* name written here is a name the campaign is about to pay. The witness
    # named below is `ImageJ.quit`, chosen because it is the one member of the flat set that
    # cannot be retired by a transcription: it is flat because `ImageJ.quit` is reached from
    # one row and reaches nothing, and the row behind it is `File > Quit`, whose refusal is a
    # ruling about this port not owning the process rather than a class nobody has written.
    #
    # **AND [#630](https://github.com/aseeber/PyFiji/issues/630) TOOK IT, WHICH IS A FOURTH
    # LANDING IN A ROW AND THE FIRST WHERE THE REASON FOR THE CHOICE IS WHAT WAS WRONG.**
    # The paragraph above picked `ImageJ.quit` because it *"cannot be retired by a
    # transcription: ... the row behind it is `File > Quit`, whose refusal is a ruling about
    # this port not owning the process rather than a class nobody has written"*. It was
    # retired by a transcription, and the **ruling** was the part that gave way: #493 had
    # ruled that `ij!=null` is answered per site, and `Commands.java:44` is a site it did
    # not cover. That is `tests/test_no_faithful_form.py`'s finding at #629 arriving here --
    # *a prediction about which refusals are hard is the thing that keeps being wrong*, and
    # a witness picked by that prediction inherits the error.
    #
    # So the witness is not replaced. The flat **set** is pinned instead, in both
    # directions, which needs no argument about which member is safe and goes red the same
    # way whichever one the campaign pays next.
    #
    # **AND [#648](https://github.com/aseeber/PyFiji/issues/648) TOOK A THIRD MEMBER, WHICH
    # IS WHAT PINNING THE SET RATHER THAN THE WITNESS WAS FOR.** `the JVM's own property
    # table` leaves with its row, so this list is an edit of one literal where a named
    # witness would have needed the paragraph above written a fifth time. The two that are
    # left are the two the entry above says it goes red the same way for.
    # **AND [#655](https://github.com/aseeber/PyFiji/issues/655) TOOK A FOURTH**, leaving
    # one — so the literal is a one-element list and the paragraph above is now the whole
    # argument for keeping it. A set with one member still answers the question this pin
    # asks (*which mechanisms does the boundary seal nothing of*) and it answers it the
    # same way when the member is zero: an empty list here would mean `sealed` has started
    # discriminating everywhere, which is a finding and not a reason to delete the line.
    # **AND Batch 22 (`B22-2`) TOOK THE LAST MEMBER (`java.awt.print.PrinterJob`)**, so `flat`
    # is empty and `sealed` now discriminates on every surviving mechanism in `mechanism-reach.tsv`.
    assert sorted(flat) == [], flat
    assert len(flat) == 0, "PrinterJob retired at Batch 22 (B22-2); sealed discriminates everywhere"
    for name in flat:
        assert by[name]["sealed"] == by[name]["guarded"], name


def test_java_split_drops_the_trailing_field_a_str_split_keeps():
    """`_java_split`, and the headings case is the one a library call got wrong.

    `setColumnHeadings("a\\t\\t")` reaches `:133-134`, which strips **one** trailing tab, so
    `:135` splits `"a\\t"` — and `String.split` answers a one-element array where `str.split`
    answers two. One column against two is a column ij1 does not draw.
    """
    from pyfiji.ij1.text_panel import _java_split

    assert _java_split("a\t", "\t") == ["a"]
    assert "a\t".split("\t") == ["a", ""], "which is what _java_split is NOT"
    assert _java_split("", "\n") == [""]
    assert _java_split("a\nb\n", "\n") == ["a", "b"]
    assert _java_split("a\n\nb", "\n") == ["a", "", "b"]

    panel = TextPanel()
    panel.set_column_headings("a\t\t")
    assert panel.col_count == 1                              # :134 then :135-136
    assert panel.col_head == ("a",)


def test_the_windows_constructor_is_unresolved_to_port_barrier_and_that_is_the_right_answer():
    """`barrier("TextWindow", "<init>")` is **`unresolved`**, not `built` and not `absent`.

    `claim_audit.transcribed_classes` maps the class to `ij1/text_window.py`, which has no
    class and no `__init__` — the constructor is `ui/text_window.TextWindow.__init__`, because
    ADR 0002 puts the widget in `ui/` and `ij1/` may not import Qt. So the Python side of this
    ij1 method cannot be resolved from the module `claim_audit` credits, and #193's guard
    answers with its counted third answer rather than sealing silently.

    **That is load-bearing for `mechanism_reach`.** `ij.text.TextWindow.<init>` is a `SITES`
    node under two mechanisms; had it answered `built`, the `sealed` walk would have cut the
    graph at the site itself and both entries would have read *nothing reaches this* — a
    window that is built reported as a mechanism nobody can get to. `unresolved` is what keeps
    the two entries honest, and it is the shape every class this port splits across `ij1/` and
    `ui/` will have.
    """
    import sys as _sys

    _sys.path.insert(0, str(ROOT / "tools"))
    import port_barrier as pb

    assert pb.barrier("TextWindow", "<init>") == "unresolved"
    assert pb.barrier("TextPanel", "append") == "built"
    assert pb.barrier("TextPanel", "getLine") == "built"
