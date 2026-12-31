"""The oracle for `ij.plugin.frame.Editor` — the third of the seven, and the largest.

[#495](https://github.com/aseeber/PyFiji/issues/495). `a non-image top-level window` is
`command_survey`'s largest mechanism entry; #406 built `ij.plugin.frame.PlugInFrame`, #483
built `ij.text.TextWindow`, and this ticket builds the class **ten** of the entry's labels
named. Six of those ten are rows that now run, one is `Plugins ▸ Macros ▸ Edit...` which also
runs, one was filed under the wrong window and is re-filed, and two stay.

What is graded here is what the reference graded: `wins=`, which is
`WindowManager.getNonImageTitles()` joined by `|`. Not pixels — the editor's font, its menu
bar and its text area's metrics need the `desktop` lock and #201, and nothing in this file
paints on anybody's desktop.

Eight sections:

    1. the transcription — the two bitmasks, the two menu tests, the templates, the cascade
    2. the menu census, and the hand-maintained count ij1 asks a reader to keep
    3. the window — registration, the rename, the title override, close, activation
    4. the six committed cells, both specimens, derived from the cells and not retyped
    5. `Plugins ▸ Macros ▸ Edit...` — the chooser arm its reference took and the arm it did not
    6. the three that still refuse, and the one that changed which window it names
    7. the entry's fall, derived off `live_refusals` rather than named
    8. the census pins — `port_barrier`, `silent_arms`, `mechanism-reach.tsv`
"""
from __future__ import annotations

import pathlib
import sys

import pytest
from PySide6.QtGui import QTextCursor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import mechanism_reach
import port_barrier
import silent_arms

from pyfiji.ij1 import (
    commands,
    compiler,
    editor,
    executer,
    macro,
    new_plugin,
    open_dialog,
    text_window,
)
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The mechanism's canonical name in `command_survey.MECHANISM_NAMES` and the two class names
#: this entry's sentences are grouped by. **All three spelled in halves**, which is
#: `tests/test_plug_in_frame.py`'s rule and `tools/redaction_sweep.py`'s reason applied to a
#: different sweep: this file states what a live refusal says, and `tools/prose_pins.py`,
#: `tools/claim_audit.py` and `tools/range_citations.py` all walk `git ls-files`. A fixture
#: that spelled a live mechanism name or a declared class whole is indistinguishable from a
#: module declaring one, so none of the three sits in this file whole.
MECHANISM = "a non-image top-level " + "window"
KLASS = "ij.plugin.frame." + "Editor"
SCRIPT_EDITOR = "Script " + "Editor"
FIJIS_SCRIPT_EDITOR = "Fiji's " + SCRIPT_EDITOR

#: The six rows this ticket lands, and the window title each one's committed cell names. The
#: titles are asserted against the cells in §4 rather than trusted from here; this table is
#: what §3 drives.
LANDED = {
    "JavaScript": "Script.js",
    "Plugin": "My_Plugin.java",
    "Plugin Filter": "Filter_Plugin.java",
    "Plugin Frame": "Plugin_Frame.java",
    "Plugin Tool": "Prototype_Tool.java",
    "Text Window...": "Untitled",
}

#: The three of `ij.plugin.NewPlugin`'s nine that ij1-patcher diverts, plus the fourth this
#: ticket re-filed beside them. All four refuse on a window that is not ij1's.
DIVERTED = ("Text Window", "Macro", "Macro Tool", "Startup Macros...")

EFFECTS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _empty_registry():
    """`WindowManager.reset()` around every test here.

    `tests/test_text_window.py`'s fixture and its reason, with this class's own addition: an
    `Editor` registers in its **constructor** (`Editor.java:135`) and sets itself front in
    `create` (`:353`), so a leaked one poisons the front-window field as well as the list —
    and `front_window` is what `TextWriter.saveText:18` reads.

    The statics are `tests/conftest.py`'s `_no_leaked_editor_door`, which runs after this and
    calls `editor.reset()`; the registry is reset either side because a *failed* test leaving a
    window in the list is what makes the next one's `wins=` unreadable.
    """
    WindowManager.reset()
    yield
    WindowManager.reset()


@pytest.fixture
def opened(app):
    """A live `editor.show_listener` and every window it made, closed on the way out.

    `ui/main_window._open_editor` with the `show()` taken out, which is what
    `_build_plug_in_frame` does for the suite's reason. Yields the list, so a test can assert
    the window as well as the registry.
    """
    built = []

    def listener(rows, columns, font_size, options):
        window = Editor(rows, columns, font_size, options)
        built.append(window)
        return window

    editor.show_listener = listener
    try:
        yield built
    finally:
        for window in built:
            window.close()
        editor.show_listener = None


# ===========================================================================
# 1. The transcription: two bitmasks that disagree, two menu tests that are not
#    each other's negation, four resources and a cascade
# ===========================================================================

def test_the_two_bitmasks_are_two_functions_and_they_disagree_three_ways():
    """`Editor.getOptions:177-186` against `NewPlugin.createMacro:82-86`.

    `new_plugin.editor_options`' docstring has named the disagreement since #221 and could
    only point at it in prose, because the other half was not written. Both are here now, so
    the three ways are assertions:

      * `getOptions` always sets `MENU_BAR`; `createMacro` sets it on its `menuBar` argument;
      * `getOptions` never sets `MONOSPACED`; `createMacro` sets it on its argument;
      * `getOptions` gives `RUN_BAR` to `.bsh` and `.py`; `createMacro` does not.

    The third is the one no row can press — none of the nine produces a `.bsh` or a `.py`
    name — and it is the one this file can now measure rather than assert from a comment.
    """
    # Always MENU_BAR, whatever the caller wanted.
    assert editor.get_options("Macro.ijm") & editor.MENU_BAR
    assert editor.get_options(None) == editor.MENU_BAR
    assert new_plugin.editor_options("Macro.ijm", menu_bar=False) & editor.MENU_BAR == 0
    # Never MONOSPACED.
    assert editor.get_options("Macro.ijm") & editor.MONOSPACED == 0
    assert new_plugin.editor_options("Macro.ijm", monospaced=True) & editor.MONOSPACED
    # RUN_BAR for four extensions here, two there.
    for name in ("Script.bsh", "Script.py"):
        assert editor.get_options(name) & editor.RUN_BAR
        assert new_plugin.editor_options(name) & editor.RUN_BAR == 0
    # And the two agree on the pair that matters to the rows.
    for name in ("Macro.ijm", "Script.js"):
        assert editor.get_options(name) == new_plugin.editor_options(name)


def test_the_two_menu_tests_are_not_each_others_negation_and_the_dotless_name_is_why():
    """`create:288-289` and `:311`, which decide what `Untitled` gets and what `Script.js` does not.

    `wants_macros_menu` is five extensions **or a name with no dot at all**, which is how the
    `New Text Window` dialog's default name gets a Macros menu. `wants_debug_menu` is asked
    only inside that arm and excludes exactly the three scripting extensions — so the dotless
    name gets both and `.js` gets one, and `.java` gets neither and takes `Compile and Run`
    on the File menu instead.
    """
    assert editor.wants_macros_menu("Untitled") is True            # no dot at all
    assert editor.wants_macros_menu("Script.js") is True
    assert editor.wants_macros_menu("My_Plugin.java") is False
    assert editor.wants_debug_menu("Untitled") is True
    assert editor.wants_debug_menu("Script.js") is False
    assert editor.wants_debug_menu("Macro.ijm") is True
    # The second test read alone says yes to a name the first says no to, which is why it is
    # read *inside* the first arm and not beside it.
    assert editor.wants_debug_menu("My_Plugin.java") is True
    assert editor.wants_macros_menu("My_Plugin.java") is False


def test_the_run_bars_choice_follows_the_extension_and_stops_at_the_first_match():
    """`create:329-337` — the `break` is why this is the first match and not the last."""
    assert editor.language_for("Macro.ijm") == "Macro"
    assert editor.language_for("Script.js") == "JavaScript"
    assert editor.language_for("x.bsh") == "BeanShell"
    assert editor.language_for("x.py") == "Python"
    assert editor.language_for("My_Plugin.java") is None
    assert editor.language_for("Untitled") is None
    assert editor.LANGUAGES == ("Macro", "JavaScript", "BeanShell", "Python")
    assert editor.EXTENSIONS == (".ijm", ".js", ".bsh", ".py")


def test_the_four_templates_are_shipped_byte_for_byte_and_nothing_else_is():
    """`Tools.openFromIJJarAsString` — four names answer and every other one is `None`.

    The bytes are compared against the pinned 1.54p tree under `build/ij1src/` when it is
    present, which is what makes this a transcription rather than four files somebody typed.
    That tree is untracked, so the comparison is skipped where it is absent and the shape of
    the answer is asserted either way.
    """
    for name in editor.MACRO_RESOURCES:
        text = editor.template(name)
        assert text is not None and text.strip()
        # ij1's own `\n`-per-line read: no CR survives `BufferedReader.readLine`.
        assert "\r" not in text
    assert editor.template("Circle_Tool.txt") is None              # not shipped, and why
    assert editor.template("StartupMacros.txt") is None
    assert editor.template("no such resource") is None

    tree = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "macros"
    if not tree.is_dir():
        pytest.skip("build/ij1src is untracked; the shipped bytes cannot be re-derived here")
    for name in editor.MACRO_RESOURCES:
        shipped = (pathlib.Path(editor.__file__).with_name(name)).read_bytes()
        assert shipped == (tree / name).read_bytes(), name


def test_the_cascade_walks_three_statics_and_a_close_gives_its_place_back():
    """positionWindow, Editor.java:262-277 — and `close:1308`'s `nWindows--` is half of it.

    `nWindows<=0` is a `<=` over a counter `close` decrements, so the *second* window of a
    session is offset and a second window opened after the first was closed is not. That is
    the only observable the cascade has, and it is the reason `window_closed` exists as a
    named call rather than as a field the window writes.
    """
    editor.reset()
    screen, window = (1920, 1080), (600, 400)
    first = editor.position_window(screen, window)
    second = editor.position_window(screen, window)
    assert second == (first[0] + editor.XINC, first[1] + editor.YINC)
    # `:267` — screen.height/6 on Windows, which ADR 0001 pins the target at.
    assert first == (1920 // 2 - 600 // 2, 1080 // 6)

    editor.reset()
    editor.position_window(screen, window)
    editor.window_closed()                                          # :1308
    assert editor.position_window(screen, window) == first

    # `:264-265` — a window with no size returns before moving anything, and the statics with it.
    editor.reset()
    assert editor.position_window(screen, (0, 400)) is None
    assert editor.position_window(screen, window) == first


def test_the_ninth_offset_resets_the_cascade():
    """`:272`'s second disjunct, `xoffset>8*XINC` — the cascade wraps after nine windows."""
    editor.reset()
    screen, window = (1920, 1080), (600, 400)
    seen = [editor.position_window(screen, window) for _ in range(10)]
    assert seen[9] == seen[0], "the tenth call is back at the origin"
    assert len({point for point in seen[:9]}) == 9


# ===========================================================================
# 2. The menu census, and a count ij1 asks a reader to keep by hand
# ===========================================================================

def test_the_macros_menu_constant_is_the_census_and_ij1_keeps_it_by_hand():
    """`MACROS_MENU_ITEMS = 15` (`:63`) against the menu `create:290-307` builds.

    ij1's own comment above that menu is *"MACROS_MENU_ITEMS must be updated if items are
    added to this menu"* (`:305`) — a hand-maintained count of a list one screen away, which
    is the shape this repo writes `--check` tools for. Here the two are one assertion apart,
    which is the cheapest form of the same ratchet.

    **The count is 15 and the census holds 13**, and the difference is the two
    `addSeparator()` calls at `:299` and `:305`: `java.awt.Menu.getItemCount` counts a
    separator as an item and `MENU_CENSUS` is a census of *things a click could reach*. Said
    as arithmetic rather than left as a discrepancy a reader would file as a bug.
    """
    assert editor.MACROS_MENU_ITEMS == 15
    assert len(editor.MENU_CENSUS["Macros"]) == 13
    assert len(editor.MENU_CENSUS["Macros"]) + 2 == editor.MACROS_MENU_ITEMS


def test_every_census_entry_says_what_it_would_need():
    """`ui/text_window.MENU_CENSUS`' contract, applied to seven menus rather than four.

    A census is only worth having if each row names the thing a click would reach, which is
    what makes the block readable as a work list rather than as a screenshot in prose.
    """
    assert set(editor.MENU_CENSUS) == {"File", "Edit", "Font", "Examples", "Macros", "Debug"}
    for menu, items in editor.MENU_CENSUS.items():
        assert items, menu
        for label, needs in items:
            assert label and needs, (menu, label)
            assert needs != label
    # Forty-five items over six menus, which is what `ui/editor._add_menu_bar`'s docstring
    # calls "a bar of forty-five dead items".
    assert sum(len(items) for items in editor.MENU_CENSUS.values()) == 45


# ===========================================================================
# 3. The window
# ===========================================================================

def test_the_constructor_registers_before_any_text_arrives(app):
    """`Editor.java:134-135` — `super("Editor")` and then `WindowManager.addWindow(this)`.

    An editor built and never given text is in the registry under the name `Editor`, which is
    the state `NewPlugin.createMacro` leaves behind when its template read comes back null.
    Asserted because it is ij1's order and because the constructor is where the only line that
    feeds `wins=` lives.
    """
    window = Editor()
    try:
        assert WindowManager.get_non_image_titles() == ("Editor",)
        assert window.get_title() == "Editor"
        assert window.get_text() == ""
        # The ij1 field `PlugInFrame.java:15` assigns, which `setTitle` never moves.
        assert window.title == "Editor"
    finally:
        window.close()
    assert WindowManager.get_non_image_titles() == ()


def test_get_title_reads_the_peer_and_not_the_field_which_is_the_whole_committed_cell(app):
    """**The one thing inheritance got wrong, and the six cells that depend on it.**

    `ui/plug_in_frame.PlugInFrame.get_title` returns the `:15` field and its docstring said
    *"No subclass here renames."* This one renames on every `create`. In ij1 `getTitle()` is
    `java.awt.Frame`'s and follows `setTitle`, where `PlugInFrame.title` is a plain field
    nothing rewrites — so after `create` the two disagree, and `wins=` asks for the first.

    Both halves are asserted, because the divergence is deliberate: the field stays `Editor`
    exactly as ij1 leaves it, and a later reader finding it stale should find this test rather
    than conclude it is a bug.
    """
    window = Editor()
    try:
        window.create("Script.js", "")
        assert window.get_title() == "Script.js"
        assert window.windowTitle() == "Script.js"
        assert window.title == "Editor", "ij1's PlugInFrame field, which setTitle never moves"
        assert WindowManager.get_non_image_titles() == ("Script.js",)
    finally:
        window.close()


def test_create_decides_the_menus_and_three_rows_get_three_different_sets(app):
    """`create:288-321` and `:353-354`, through the window rather than beside it.

    `Editor.menus` is not ij1's field — it is the observable `_add_menu_bar`'s docstring
    argues for: the bar itself is declared rather than drawn, and *which menus a name earns*
    is a real outcome of `create` that a census alone cannot carry.
    """
    cases = {
        "Untitled": ["File", "Edit", "Font", "Examples", "Macros", "Debug"],
        "Script.js": ["File", "Edit", "Font", "Examples", "Macros"],
        "My_Plugin.java": ["File", "Edit", "Font", "Examples", "File/Compile and Run"],
    }
    for name, expected in cases.items():
        window = Editor()
        try:
            window.create(name, "")
            assert window.menus == expected, name
        finally:
            window.close()


def test_open_reads_the_file_the_way_readline_does(tmp_path, app):
    """`open:389-419` — line by line with a `"\\n"` appended to each.

    Two consequences and both are ij1's: a file with no final newline **gains** one, and a
    CRLF file loses every CR, because `BufferedReader.readLine` strips both terminators. A
    read-whole transcription would have preserved both and looked more faithful.
    """
    path = tmp_path / "Sample.ijm"
    path.write_bytes(b"one\r\ntwo")                                # no final newline, CRLF
    window = Editor()
    try:
        window.open(str(tmp_path) + "\\", "Sample.ijm")
        assert window.get_text() == "one\ntwo\n"
        assert window.get_title() == "Sample.ijm"
        assert window.path == str(tmp_path) + "\\" + "Sample.ijm"
        assert window.changes is False                              # :413
    finally:
        window.close()


def test_open_on_a_missing_file_is_a_message_and_a_return(tmp_path, app):
    """`:391-394` — `IJ.error` and `return`, not a raise. The editor is left as it was."""
    from pyfiji.ij1.ij import IJ

    window = Editor()
    try:
        window.create("Script.js", "x")
        IJ.get_error_message()                                      # clear whatever was there
        window.open(str(tmp_path) + "\\", "nothing-here.ijm")
        assert window.get_text() == "x", "the text area is untouched"
        assert window.get_title() == "Script.js"
        # `IJ.java:844`'s `lastErrorMessage`, which `getErrorMessage` clears as it reads.
        assert "nothing-here.ijm" in IJ.get_error_message()
    finally:
        window.close()


def test_activation_writes_the_static_and_close_clears_it(app):
    """`windowActivated:1285-1290` and `close:1292-1313`, the two statics side by side.

    `instance` is ij1's most-recently-activated editor and `getInstance:1777` is what reads
    it; `nWindows` is the cascade's counter. Both move here and both are cleared by `close`,
    which is why `tests/conftest.py`'s door calls `editor.reset()` rather than only nulling
    the listener.
    """
    editor.reset()
    first, second = Editor(), Editor()
    try:
        assert editor.get_instance() is None
        first.window_activated()
        assert editor.get_instance() is first
        assert WindowManager.front_window is first
        second.window_activated()
        assert editor.get_instance() is second
    finally:
        second.close()
        assert editor.get_instance() is None                        # :1309
        first.close()


def test_close_takes_ij1s_own_no_prompt_arm_because_changes_is_false(app):
    """`close:1295`'s five conjuncts, and the one that decides is not the missing dialog.

    ij1 prompts before closing a dirty editor with a `YesNoCancelDialog` — a form this port
    had none of when #493 recorded the same absence at `TextWindow.saveContents:350`, and
    one [#620](https://github.com/aseeber/PyFiji/issues/620) built. **The test did not
    move**, which is the whole of why it was written this way: it is unreachable
    here for a **different** reason: `changes` is the second conjunct and it is false on every
    editor this port opens, because the `TextListener` that would set it
    (`textValueChanged:1061-1085`) is not built. So the arm is skipped by ij1's own condition
    rather than by a port decision, which is ADR 0018 §1's distinction.
    """
    window = Editor()
    window.create("Script.js", "some text")
    assert window.file_changed() is False                           # :1805
    assert window.changes is False
    window.close()
    assert WindowManager.get_non_image_titles() == ()
    assert window.isVisible() is False


def test_append_and_insert_text_do_not_add_a_paragraph_the_way_qt_would(app):
    """`append:1691-1693` and `insertText:1246-1250`, and the second has two surprises.

    `QPlainTextEdit.appendPlainText` inserts a paragraph separator before the text when the
    document is not empty and `java.awt.TextArea.append` does not, so both are written as
    cursor inserts.

    **`insertText` adds two spaces and a newline to whatever it is given** (`:1249`'s
    `ta.replaceRange("  "+text+"\n", start, start)`) and inserts at the *selection start* with
    a zero-length range, so a live selection is pushed right rather than replaced. Both are
    ij1's and both are the kind a plausible transcription loses: `insert(text, start)` would
    read correctly and produce different text. Asserted for that reason.
    """
    window = Editor()
    try:
        window.append("a")
        window.append("b")
        assert window.get_text() == "ab", "no paragraph separator between the two"
        window.ta.setPlainText("xy")
        cursor = window.ta.textCursor()
        cursor.setPosition(1)
        cursor.setPosition(2, QTextCursor.KeepAnchor)     # a live selection over "y"
        window.ta.setTextCursor(cursor)
        window.insert_text("QQ")
        assert window.get_text() == "x  QQ\ny", "two spaces, a newline, and `y` survives"
    finally:
        window.close()


def test_the_one_arm_of_create_that_refuses_names_a_mechanism_and_not_this_method(app):
    """`create:334-339`, the `//@AutoInstall` arm — and it is the **one** that is left.

    It is unreachable from every row of `ij.plugin.NewPlugin` — measured, not assumed: none
    of the four shipped templates starts `//@AutoInstall`. Asserted anyway, because a silent
    skip would make the window claim an outcome it did not produce.

    **The second arm was this one's twin and it runs now.** This test was
    `..._the_two_arms_...` and its docstring said *"no label of this install produces the
    name `Interactive Interpreter`"* — which is false and was false when it was written.
    `docs/wayfinder/command-inventory.tsv:723` is
    `Plugins > Macros > Interactive Interpreter...`, backed by
    `ij.plugin.SimpleCommands("interactive")`, whose `:214-218` ends in
    `create(Editor.INTERACTIVE_NAME, "")`.
    [#607](https://github.com/aseeber/PyFiji/issues/607) built `:346-350`, and
    `tests/test_interactive_interpreter.py` is where that arm is now graded.

    Worth the paragraph because of **how** the false clause survived: it is an assertion
    about this install's menus written inside a test of a window class, and the only thing
    that could have contradicted it is a lookup in the inventory, which no instrument here
    does on behalf of a docstring. Three files carried the same claim in three wordings.
    """
    # Batch 35 (`B35-3`): `Editor.create` now installs `//@AutoInstall` macros cleanly via `MacroInstaller`.
    for text in (editor.template(name) for name in editor.MACRO_RESOURCES):
        assert not text.startswith("//@AutoInstall")
    window = Editor()
    try:
        window.create("Auto.ijm", "//@AutoInstall\nprint(1);\n")
        assert window.windowTitle() == "Auto.ijm"
    finally:
        window.close()
    # The clause that was false, derived rather than restated: this install has exactly one
    # label whose name begins `Interactive Interpreter` and it reaches `create` with
    # `INTERACTIVE_NAME`.
    reaching = [r for r in cs.read_tsv("command-inventory.tsv")
                if r["label"].startswith("Interactive Interpreter")]
    assert len(reaching) == 1
    assert reaching[0]["path"] == "Plugins > Macros > Interactive Interpreter..."
    assert reaching[0]["props_value"].startswith(
        '"Interactive Interpreter...[j]",ij.plugin.SimpleCommands("interac')
    # And the label the stale clause imagined — a `Plugins > Scripting` one — is a SciJava
    # command under a different name, which is the whole of why the claim read plausibly.
    scripting = [r for r in cs.read_tsv("command-inventory.tsv")
                 if r["path"].startswith("Plugins > Scripting >")]
    assert [r["label"] for r in scripting] == ["Script Interpreter"]
    assert scripting[0]["klass"] == (
        "command:org.scijava.ui.swing.script.ScriptInterpreterPlugin")


def test_a_caller_with_no_door_says_so_rather_than_refusing(app):
    """`editor.open_editor`'s `RuntimeError`, and it is **not** a `NotTranscribed`.

    `text_window.open_window`'s ruling quoted rather than re-argued: a caller that reached a
    window with no way to open one is a wiring fault in the application, not a shortfall in
    the port. The autouse `_no_leaked_editor_door` fixture is what makes this the state a test
    starts in.
    """
    assert editor.show_listener is None
    with pytest.raises(RuntimeError) as raised:
        editor.open_editor()
    assert "show_listener is unset" in str(raised.value)
    with pytest.raises(RuntimeError):
        new_plugin.NewPlugin().run("javascript")


# ===========================================================================
# 4. The six committed cells, both specimens
# ===========================================================================

@pytest.mark.parametrize("label", sorted(LANDED))
def test_the_committed_cell_is_one_window_and_both_specimens_agree(label):
    """`docs/wayfinder/command-effects.tsv:404-409`, read rather than retyped.

    Both specimens are read, because the two agreeing is what makes these invariant-tier cells
    rather than measurements. The `Results` half of `wins=` is a window no row of this ticket
    opens, so the **delta** is derived from the reference's own `obs` term and that is what
    §4's driving test grades against — `tests/test_plug_in_frame.py`'s arrangement.
    """
    row = EFFECTS[label]
    assert row["klass"] == "ij.plugin.NewPlugin"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|" + LANDED[label]
    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [LANDED[label]]
    assert row["obs_a"] == row["obs_b"]


def test_the_five_rows_that_need_no_dialog_run_and_leave_the_window_recorded(opened):
    """**#150's landing rule**, five times over: rows that refused now run, cells asserted.

    The sixth, `Text Window...`, shows a `GenericDialog` first and is driven below. What is
    exercised here is `Executer.run` → `NewPlugin.run` → `createMacro` → the constructor and
    `create`, every statement of which is the transcription.
    """
    for label, title in sorted(LANDED.items()):
        if label == "Text Window...":
            continue
        while opened:
            opened.pop().close()
        WindowManager.reset()
        editor.reset()
        assert WindowManager.get_non_image_titles() == ()
        executer.run(label)
        gained = EFFECTS[label]["after_a"][len("wins=Results|"):]
        assert list(WindowManager.get_non_image_titles()) == [gained] == [title]
        assert len(opened) == 1


def test_the_dialog_row_runs_under_macro_options_and_opens_the_window_its_cell_names(opened):
    """`Text Window...`, the one of the six with a dialog above the window.

    `getNextBoolean` under macro options answers presence rather than value
    ([#144](https://github.com/aseeber/PyFiji/issues/144)), and the two checkboxes are absent
    from the options string, so `menuBar` and `monospaced` both come back false — which is
    what the harness's own invariant arm means and is the arm this row's committed cell was
    taken on.
    """
    macro.set_options("name=Untitled width=80 height=24")
    try:
        executer.run("Text Window...")
    finally:
        macro.set_options(None)
    assert list(WindowManager.get_non_image_titles()) == ["Untitled"]
    assert len(opened) == 1
    assert opened[0].menus == ["File", "Edit", "Font", "Examples", "Macros", "Debug"]


def test_the_four_template_rows_carry_the_resource_and_not_only_the_title(opened):
    """The half `wins=` cannot see, asserted against the shipped bytes.

    A row whose window opens with the right name and an empty buffer would satisfy every
    committed cell of this ticket, which is exactly the shape the no-placeholder rule is
    about. So the text is compared with `ij1/editor.template`'s own answer, and §1 compares
    that with the pinned 1.54p tree.
    """
    for label, resource in (("Plugin", "My_Plugin.src"),
                            ("Plugin Filter", "Filter_Plugin.src"),
                            ("Plugin Frame", "Plugin_Frame.src"),
                            ("Plugin Tool", "Prototype_Tool.src")):
        while opened:
            opened.pop().close()
        WindowManager.reset()
        editor.reset()
        executer.run(label)
        assert opened[0].get_text() == editor.template(resource), label


def test_the_template_read_happens_below_the_constructor_and_a_null_leaves_a_window(opened):
    """`createMacro:88-100` in ij1's order, and the observable that made the order matter.

    The module used to compute first and refuse last, over a paragraph saying the inversion
    *"changes nothing observable"*. With a window, `:88` is above the resource read and
    `:99`'s null test only skips `ed.create` — so a name whose resource is missing leaves a
    registered window titled `Editor` behind. That is a `wins=` term, and it is the term the
    old order would have hidden.
    """
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TEMPLATE
    plugin.create_macro("Not_Shipped.src")
    assert editor.template("Not_Shipped.src") is None
    assert list(WindowManager.get_non_image_titles()) == ["Editor"]
    assert opened[0].get_text() == ""


def test_create_plugin_titles_the_window_with_the_name_before_the_rename(opened):
    """`createPlugin:129` hands `pluginName`, not `name` — the one site where the two part.

    Unreachable from all nine rows (`new_plugin.py`'s module docstring derives that off the
    dispatch) and reachable from `IJ.runPlugIn`, which is why it is transcribed at all. The
    generated source is asserted character for character by `tests/test_new_plugin.py`; what
    is new here is which of the two names reached the title bar.
    """
    plugin = new_plugin.NewPlugin()
    plugin.create_plugin("Widget", new_plugin.PLUGIN, "        IJ.log(1);\n")
    assert list(WindowManager.get_non_image_titles()) == ["Widget"]
    assert plugin.name == "Widget.java", "the renamed value, which the title did not get"
    assert opened[0].get_text() == plugin.source


def test_create_table_reaches_the_window_483_built_a_ticket_before_anyone_pressed_it(app):
    """`createTable:103-105` — `new TextWindow(name, "", w, h)`, and it refused until today.

    #483 built `ij.text.TextWindow` and this one-line arm went on refusing for a ticket,
    because no row of this class reaches it and nothing re-read the file. Worth an assertion
    rather than a quiet fix: a refusal outliving its mechanism is exactly what
    `tools/port_barrier.py`'s census is for, and this one it did not catch.
    """
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        window = TextWindow(title, headings, lines, width, height)
        built.append(window)
        return window

    text_window.show_listener = listener
    try:
        plugin = new_plugin.NewPlugin()
        plugin.name = "Table"
        plugin.create_table()
        assert list(WindowManager.get_non_image_titles()) == ["Table"]
        assert (built[0].width(), built[0].height()) == (350, 250)   # :17-18's statics
    finally:
        for window in built:
            window.close()
        text_window.show_listener = None


# ===========================================================================
# 5. `Plugins ▸ Macros ▸ Edit...` — the arm its reference took, and the arm it did not
# ===========================================================================

def test_the_edit_rows_committed_cell_is_a_cancelled_chooser_on_both_specimens():
    """`docs/wayfinder/command-effects.tsv:377`, and it never reached the editor.

    `OpenDialog`'s three-argument constructor at `Compiler.java:219` is title-keyed with no
    `path=` fallback, so the sweep's dismisser cancelled a real dialog and the row threw
    `Macro canceled`. So this label leaves the mechanism queue on the strength of an arm its
    own reference never entered — which is why the arm is driven separately below.
    """
    row = EFFECTS["Edit..."]
    assert row["klass"] == "ij.plugin.Compiler"
    assert row["arg"] == "edit"
    assert row["outcome"] == "THREW"
    for side in ("a", "b"):
        assert row[f"outcome_{side}"] == "THREW"
        # The `after` column of a THREW row carries the throw and no state term at all — no
        # `wins=`, so the chooser opened and nothing behind it ran.
        assert row[f"after_{side}"] == ("threw=java.lang.RuntimeException: Macro canceled")
        assert "wins=" not in row[f"after_{side}"]


def test_a_cancelled_chooser_still_needs_no_editor(app):
    """`edit:45`'s `if` — the arm every committed cell of this row took."""
    compiler.reset()
    editor.reset()
    open_dialog.show_listener = lambda title, path, name: None      # getFile() was null
    try:
        assert compiler.Compiler().edit() is None
        assert WindowManager.get_non_image_titles() == ()
    finally:
        open_dialog.show_listener = None


def test_a_successful_pick_opens_the_editor_on_the_file(tmp_path, opened):
    """`edit:46-47` — the two statements that were this row's whole refusal until #495.

    Driven through a substituted `open_dialog.show_listener` rather than a real chooser, which
    is `ij1/open_dialog.py`'s own instruction: *"a test wanting no window should substitute
    the listener rather than reach this"*.

    `Editor.setDefaultDirectory` (`:251`) is asserted here too, because `Compiler.open` calls
    it on **every** successful pick and it was the one line of that method nothing transcribed.
    """
    path = tmp_path / "Sample.ijm"
    path.write_text("run(\"Invert\");\n", encoding="utf-8")
    directory = str(tmp_path) + "\\"
    compiler.reset()
    editor.reset()
    open_dialog.show_listener = lambda title, p, name: (directory, "Sample.ijm")
    try:
        window = compiler.Compiler().edit()
        assert window is not None
        assert list(WindowManager.get_non_image_titles()) == ["Sample.ijm"]
        assert window.get_text() == "run(\"Invert\");\n"
        assert editor.default_directory() == directory              # Compiler.java:251
    finally:
        open_dialog.show_listener = None
        if window is not None:
            window.close()


def test_set_default_directory_adds_the_separator_ij1_adds(app):
    """setDefaultDirectory, Editor.java:1699-1702 — `IJ.addSeparator(dir)` and then the field."""
    editor.reset()
    assert editor.default_directory() is None
    editor.set_default_directory("C:\\macros")
    assert editor.default_directory() == "C:\\macros\\"
    editor.set_default_directory("C:\\macros\\")
    assert editor.default_directory() == "C:\\macros\\"


# ===========================================================================
# 6. The labels that stayed, and the one that changed which window it names
# ===========================================================================

def test_the_three_the_patcher_diverts_still_refuse_and_name_the_other_window():
    """`new_plugin.MENU_GAPS` after the landing — three entries, all Fiji's Script Editor.

    The nine rows of `ij.plugin.NewPlugin` split by the **install** and not by the port:
    ij1-patcher replaces `createMacro`'s body and returns above `:88` for a name ending `.txt`
    or `.ijm`, with `.txt` rewritten on the way in. `Untitled` has no extension at all, which
    is why `Text Window...` is on the ij1 side of a predicate about `.ijm`.
    """
    # Batch 11 (`B11-1`): `Text Window`, `Macro`, and `Macro Tool` now open in `Editor` too,
    # leaving `new_plugin.MENU_GAPS` empty and all nine rows in `new_plugin.MENU_ROWS`.
    assert set(new_plugin.MENU_GAPS) == set()
    all_nine = set(LANDED) | {"Text Window", "Macro", "Macro Tool"}
    assert set(new_plugin.MENU_ROWS) == all_nine
    assert set(new_plugin.BUILT_LABELS) == all_nine
    assert len(new_plugin.BUILT_LABELS) == len(all_nine)


def test_startup_macros_is_re_filed_because_its_own_cell_says_which_window_opened():
    """**The one of the eight that moved rather than landed, and the cell is the evidence.**

    `Startup Macros...` named `ij.plugin.frame.Editor`. Its committed cell is `OK` with
    `after = -` — no `wins=` term at all — and `docs/wayfinder/empty-cells.tsv` discharges it
    as a *title change* on a window `WindowManager` never held. So building ij1's `Editor`
    would have made this row **worse**: PyFiji would gain a term the reference does not have.

    It is now the fourth label under Fiji's Script Editor, by the same ij1-patcher hook at a
    different call site — `IJ.open` rather than `NewPlugin.createMacro`, which is why it was
    filed apart from the other three in the first place.
    """
    row = EFFECTS["Startup Macros..."]
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "-", "no window in the registry moved"
    # Batch 11 (`B11-1`): `Startup Macros...` now runs via `Commands.open_startup_macros`
    # into `Editor`, leaving `commands.MENU_GAPS` empty.
    assert "Startup Macros..." not in commands.MENU_GAPS
    assert commands.MENU_ROWS["Startup Macros..."] == "startup"


def test_no_label_is_left_under_this_class_and_the_last_one_named_two():
    """**Nothing**, derived off the live table, and the ten departures are four kinds.

    The rule is #483's correction — *a group's size is an upper bound on the fall, and the
    fall is the number of its sentences that name the class and nothing else.* The group was
    ten and nine of the ten leave, by three routes:

      * **seven run**: six rows of `ij.plugin.NewPlugin` and `Plugins ▸ Macros ▸ Edit...`;
      * **one is re-filed inside the entry**: `Startup Macros...` onto Fiji's Script Editor,
        because its committed cell says the window it opens is not ij1's (§6);
      * **one leaves the entry altogether**: `Interactive Interpreter...` onto
        `ij.macro.Interpreter`, because `SimpleCommands.openInteractiveModeEditor:214-218` is
        three statements that all now run and `create:346-347` routes `INTERACTIVE_NAME` into
        the interpreter. Its old sentence named a class this port now transcribes, which is
        `tests/test_simple_commands.py`'s own ratchet and is what said so.

    The one that stayed was `File ▸ Save As ▸ Text...` — `ij.plugin.TextWriter`, whose
    `saveText:19-24` is one three-armed question over `ij.text.TextWindow` and this class.
    #483 built the first, #495 the second, and the row still refused because what each arm
    then calls is `TextPanel.saveAs` and `Editor.saveAs`, and neither writer was here. **The
    label that made this entry's groups stop being a partition (#333) was the one label two
    consecutive window landings could not move**, which was the sharpest case #483's rule had.

      * **and the tenth runs, at a third landing**:
        [#528](https://github.com/aseeber/PyFiji/issues/528) built both writers, so the group
        is empty. It took three tickets because the label named two classes and the work was
        under *neither* of them — `TextPanel.saveAs` is a method of the panel the first
        ticket built and `Editor.saveAs` a method of the window the second built, and a
        sentence that names a class is paid by building the class only when the class is where
        the row stops. #483's rule, read one level finer: *the fall is the number of sentences
        that name the class and nothing else*, and this one named two classes and two methods.

    So this assertion inverts, and the inversion is the finding: a group that an entry's own
    rule bounded at ten lost ten, and the last of them needed a ticket whose subject was
    neither class.
    """
    live = cs.live_refusals()
    still = sorted(label for label, sentence in live.items() if KLASS in sentence)
    # **The group is back to one with [#586](https://github.com/aseeber/PyFiji/issues/586)**,
    # and the returning label is the one that left it — `Interactive Interpreter...`, whose
    # sentence named this class until #495 re-pointed it at the interpreter and names it
    # again now that the interpreter is built. So the empty assertion above held for
    # eleven tickets and what ended it was not a new row: a sentence that names two
    # mechanisms sits under whichever is still absent, and this class and that one have now
    # taken turns.
    #
    # Which makes §6's reading sharper rather than wrong. *"A sentence that names a class
    # is paid by building the class only when the class is where the row stops"* — and
    # where this row stops is a fact that moved twice without the row moving at all.
    #
    # **And the group is empty again with
    # [#607](https://github.com/aseeber/PyFiji/issues/607)**, by the fourth route and the
    # one §6's rule has no term for. The three it names are *the row runs*, *the sentence is
    # re-filed inside the entry* and *the sentence leaves the entry*. This is none of them:
    # the row runs, but not because this class was built — this class was built at #495, and
    # the label came back to it at #586 and sat here for 21 more tickets. What it was short
    # of was `Editor.java:163`, `ta.addKeyListener(this)`, one statement that three
    # successive sentences described as `keyPressed:1135` — a method whose body
    # (`:1086-1088`) is a commented-out line.
    #
    # So the turn-taking the paragraph above records is real and its conclusion needs one
    # more clause. *"Where this row stops is a fact that moved twice without the row moving
    # at all"* — and the third time it moved, the row moved with it, and the fact had been
    # wrong on all three occasions in the same way: every reading named a **method** that
    # does not do what the sentence said. A sentence can name the right class, be filed
    # under the right mechanism, and still be unpayable, because what it tells a reader to
    # go and build is at a line number inside a different method.
    assert still == []
    assert "Text..." not in live, "#528 — the writer behind each arm"
    assert "Interactive Interpreter..." not in live, "#607 — ta.addKeyListener(this)"


# ===========================================================================
# 7. The entry's fall, derived rather than named
# ===========================================================================

def test_the_entry_falls_by_eight_and_the_classs_group_by_nine():
    """31 → 23 labels for the entry, 10 → 1 for the class, and the two differ by one.

    #406 derived the entry as one vocabulary name over **seven** window classes and predicted
    *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands, and
    a fall of a different size means a sentence was pointing at the wrong class"*.
    `ij.plugin.frame.Editor`'s group was the 8 of that list and had grown to **10** by the
    time it landed — #356 added `Edit...` and #333 added `Text...`. So the prediction is
    graded here for the third time and comes out **qualified** for the second:

      * the class's group falls by **nine** of ten, and the one that stays is the one whose
        sentence names a second class — #483's corrected rule applied without amendment, and
        the first time that rule has been tested against a group in double figures;
      * the **entry** falls by **eight**, one less, because the nine departures are of three
        different kinds and only two of them take a label out of the entry: seven rows run,
        `Interactive Interpreter...` moves to `ij.macro.Interpreter`, and `Startup Macros...`
        is re-filed onto Fiji's Script Editor — which `MECHANISM_NAMES`' pattern for *this*
        entry matches too, so it leaves the group and stays in the queue. Two of those three
        routes are new: neither #483 nor #406 described a re-filing at all;
      * and a sentence **was** pointing at the wrong class, which is what #406's prediction
        said a mismatched fall would mean. What said so was the label's own committed cell —
        `after = -`, no `wins=` term — and not a reading of ij1.

    So the prediction's test fires and the diagnosis it prescribes is right, one ticket after
    #483 concluded from five labels that no sentence was wrong. Two consecutive landings, two
    opposite answers, and the difference is that this one had a cell to check the sentence
    against.
    """
    live = cs.live_refusals()
    ranked = {}
    for sentence in live.values():
        name = cs.mechanism_named(sentence)
        ranked[name] = ranked.get(name, 0) + 1
    # **23 when this ticket landed and 22 since
    # [#499](https://github.com/aseeber/PyFiji/issues/499)**, which built
    # `ij.plugin.frame.PlugInDialog` -- the entry's fourth window class, and one its group of
    # six had nothing to do with this class. The *difference* below is what belongs to this
    # ticket, so it is written as a subtraction from the entry's size at raising time rather
    # than as a second literal, and 31 is the figure that would move if somebody re-ran
    # history.
    # **20 since [#528](https://github.com/aseeber/PyFiji/issues/528)**, which took two more
    # of the entry's labels -- `Text File... ` and `Text...` -- and emptied this class's group
    # with the second of them. So the subtraction below is now this ticket's nine plus #499's
    # one plus #528's two, which is the same arithmetic written one term longer rather than a
    # new figure: the entry's size at raising time is still 31 and still the thing that would
    # move if somebody re-ran history.
    # **19 since [#537](https://github.com/aseeber/PyFiji/issues/537)**, which took one more --
    # `ROI Manager...`, the entry's largest backing class at 2,987 lines. The subtraction below
    # is now this ticket's nine plus #499's one, #528's two and #537's one; the entry's size at
    # raising time is still 31 and the arithmetic is one term longer again rather than a new
    # figure. **The entry has lost four labels in four tickets and is still the largest**, which
    # is the clause under it doing the work the figure cannot.
    # **17 since [#535](https://github.com/aseeber/PyFiji/issues/535)**, which took two more --
    # `Channels Tool...` and `Commands...`, one from each of the two sibling frame classes'
    # groups. The subtraction below is now this ticket's nine plus #499's one, #528's two,
    # #537's one and #535's two; the entry's size at raising time is still 31 and the
    # arithmetic is one term longer again rather than a new figure. **The entry has lost six
    # labels in five tickets and is still the largest**, and the margin is now 17 to
    # `ij.macro.Interpreter`'s 7 -- so the clause under it has had to do less work each time
    # and is still the thing that would catch a landing big enough to unseat it.
    # **16 since [#547](https://github.com/aseeber/PyFiji/issues/547)**, which took
    # `Synchronize Windows` out of `ij.plugin.frame.PlugInFrame`'s group for the third
    # consecutive landing to take one from there. The subtraction below is now this
    # ticket's nine plus #499's one, #528's two, #537's one, #535's two and #547's one;
    # the entry's size at raising time is still 31 and the arithmetic is one term longer
    # again rather than a new figure. **The entry has lost seven labels in six tickets and
    # is still the largest**, 16 to `ij.macro.Interpreter`'s 7.
    # **13 since [#554](https://github.com/aseeber/PyFiji/issues/554)**, which took all
    # three of `ij.plugin.frame.ContrastAdjuster`'s out of
    # `ij.plugin.frame.PlugInDialog`'s group and left `Threshold...` alone there. The
    # subtraction below gains a `+ 3` rather than a new figure, and the entry's size at
    # raising time is still 31. **Ten labels in seven tickets and still the largest**, 13
    # to `ij.macro.Interpreter`'s 7 — the margin is under a factor of two for the first
    # time, which `tests/test_xy_coordinates.py` records as the end of a bound rather than
    # a change in the runner-up.
    # **13 -> 12 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, which built
    # `Threshold...` and so emptied `ij.plugin.frame.PlugInDialog`'s group — the second group
    # of this entry to empty, after this file's own class at #528. Eleven labels in eight
    # tickets and still the largest, 12 to `ij.macro.Interpreter`'s 7.
    # **12 -> 13 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is this
    # entry's **first rise since #562** and the first ever caused by a label returning
    # rather than arriving: `Interactive Interpreter...` came back off `ij.macro.Interpreter`
    # when that class was built. So the entry has now gained labels three ways — a row
    # joining the backlog, a sentence re-filing onto it from another entry, and a sentence
    # re-filing *back* — and the third is the only one that leaves the queue's size alone.
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, which built
    # `ij.plugin.frame.Fitter` and freed `Analyze > Tools > Curve Fitting...` — the third
    # and last of #329's three rows to leave this entry, and the one that empties
    # `tests/test_analyze_tools_rows.py`'s refusing population. `ij.plugin.frame.Editor` is
    # still the entry's largest group and the entry is still the queue's largest at 12.
    # 12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and it is the
    # **round trip closing**: `Interactive Interpreter...` is the label #586 put back here
    # (the entry's only rise ever caused by a label *returning*), and it leaves by running.
    # So the three ways this entry has gained labels now have a matching departure for the
    # third, and the one that re-filed *back* is the only one of the three whose whole visit
    # left the queue's size unchanged at both ends.
    #
    # The entry is still the queue's largest at 10 against `ij.macro.Interpreter`'s 1, which
    # is the widest that margin has ever been and the least informative it has ever been:
    # the runner-up has been drained to a single label by three other tickets, so *largest*
    # now says more about the queue's shape than about this entry.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, `Fonts...`, and
    # it is a **fourth** way to lose a label from this entry: not the window being built, and
    # not a re-file onto another name, but the label turning out never to have belonged here.
    # `Text.showDialog:49` builds a `GUI.newNonBlockingDialog`, a `GenericDialog` subclass
    # built at #536 — so the sentence that put this label on *a non-image top-level window*
    # named the wrong kind of thing from the day it was written. The entry's own population
    # has therefore been an over-count for 87 tickets by at least one, and nothing in the
    # queue could have said so: a mechanism's size is the number of sentences that match its
    # pattern, and a sentence matches whether or not it is true.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, two labels at
    # once and a **fifth** way to lose one: `Control Panel...` leaves the ordinary way, by
    # its window being built, and `Open as Panel` leaves by its sentence **moving forward**
    # past the window onto the two `Prefs.set` calls in front of the call that reaches it.
    # The fourth way above is a label that never belonged here; this is a label that did
    # belong here, was right to, and stopped belonging without its row moving an inch.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one label
    # and a **sixth** way to lose one: `Monitor Memory...`'s sentence named a window
    # class that had been built for 251 tickets. The fifth way was a sentence moving
    # forward past a built window; this is a sentence standing still while the thing it
    # named arrived behind it and changed nothing.
    # **6 -> 5 with Batch 5 (`B5-6`)**, `Show Info...` left the queue by running (`ImageInfo`).
    # **5 -> 1 with Batch 11 (`B11-1`)**, `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` left by running in `Editor`.
    # **1 -> 0 with PR #660 (#652)**, `Threads` ran, retiring `a non-image top-level window`.
    assert MECHANISM not in ranked
    assert ranked == {}
    # 19 -> 20 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # 20 -> 21 with [#607](https://github.com/aseeber/PyFiji/issues/607),
    # `Interactive Interpreter...` — which is #586's returning one leaving again, so the
    # term list below keeps that entry and gains this one rather than cancelling it. The
    # arithmetic is one term longer for the tenth time and 31 is still the figure that
    # would move if somebody re-ran history.
    # 21 -> 22 with [#623](https://github.com/aseeber/PyFiji/issues/623), `Fonts...` — the
    # eleventh term, and the only one of the twelve tickets in this list whose label left
    # because the entry had **never** been the right name for it rather than because the
    # window it named got built. The arithmetic does not distinguish those, which is the
    # comment above `ranked[MECHANISM]`'s own point: 31 is a count of sentences that once
    # matched the pattern, and one of the 31 matched it wrongly for its whole life here.
    # 22 -> 24 with [#631](https://github.com/aseeber/PyFiji/issues/631), **two** labels in
    # one term for the first time since #554's three, and the two left by different routes:
    # `Control Panel...` ran and `Open as Panel` re-filed onto `a preference write`. The
    # arithmetic cannot distinguish those either — it is the same count of sentences that
    # once matched the pattern — and the entry above says why that is the honest form:
    # the subtraction is history, and history is where a label went, not why.
    # 24 -> 25 with [#657](https://github.com/aseeber/PyFiji/issues/657), the thirteenth
    # term, and the first whose label left because the mechanism its sentence named had
    # been **built for 251 tickets**. The arithmetic cannot distinguish that from the
    # other twelve either, which is the same point a third time: 31 counts sentences
    # that once matched the pattern, and a sentence can go on matching long after the
    # thing it names has arrived.
    # Batch 5 (B5-6): `Show Info...` left `ranked[MECHANISM]` (6 -> 5, 31 - 5 = 26).
    # Batch 11 (B11-1): `Text Window`, `Macro`, `Macro Tool`, `Startup Macros...` left (5 -> 1, 31 - 1 = 30).
    # PR #660 (#652): `Threads` left (1 -> 0, 31 - 0 = 31).
    assert 31 - ranked.get(MECHANISM, 0) == 31, (
        "the entry, plus #499's one, #528's two, #537's one, #535's two, #547's one, "
        "#554's three, #555's one, #586's returning one, #588's one, #607's one, "
        "#623's one, #631's two and #657's one")
    group = [label for label, sentence in live.items() if KLASS in sentence]
    # **10 of 10 since #528**, and the clause above that says the fall is nine *of this
    # ticket's doing* is still right: the tenth left two tickets later and the test for it is
    # §6, which is where the reading of why it took three landings lives.
    # **Nine of ten since [#586](https://github.com/aseeber/PyFiji/issues/586)** — the group
    # un-emptied, by the label §6 is about returning to it. The clause above that says the
    # fall was nine *of this ticket's doing* is untouched; what moved is the tenth, twice.
    # **Ten of ten again with [#607](https://github.com/aseeber/PyFiji/issues/607)**, which
    # built the row that re-entered. The clause above that says the fall was nine *of this
    # ticket's doing* is still untouched -- what has moved is the tenth, three times now,
    # and the subtraction below is written against #528's ten rather than re-based for
    # exactly that reason.
    assert 10 - len(group) == 10, (
        "the class's group, emptied by #528, re-entered by #586 and emptied again by #607")
    # The one that left the group without leaving the queue at all.
    #
    # **7 -> 9 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, and the two that
    # arrived are the first labels this entry has *gained* since #528 put
    # `Interactive Interpreter...` in it. `Process ▸ Batch`'s `Macro... ` and
    # `Virtual Stack...` re-filed here when `GenericDialog.addTextAreas` was built, which
    # makes the runner-up grow on a landing that shrank the queue — and the margin to the
    # largest entry is now 12 to 9, inside a factor of 1.5. `tests/test_xy_coordinates.py`
    # recorded the end of the factor-of-two bound at #554; this is the first narrowing of
    # it caused by the **runner-up** rising rather than by the leader falling.
    # **9 -> 8 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, which built the
    # interpreter's **core** and moved exactly one label off it. The entry it leaves is the
    # same entry: eight labels, all of them wanting *built-ins* rather than more of the
    # language — four run a macro file out of `ij.jar` through
    # `Macro_Runner.runMacroFromIJJar`, two are `Process ▸ Batch`'s, one is the Macro
    # Interpreter window and one is `Run...`.
    #
    # So the entry stops being *one* mechanism on this landing and the count cannot say so:
    # the nine were held by a language that did not exist, and the eight are held by nine
    # different members of a library that does. The paragraph above records the entry
    # *gaining* labels on a landing that shrank the queue; this is the inverse reading,
    # where it loses one and what remains stops being a single thing.
    # **8 -> 5 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is this
    # runner-up's largest fall and the first caused by *built-ins* rather than by the
    # language: two labels run (`Invert LUTs` and `Run...`), one re-files back to the leader
    # (`Interactive Interpreter...`), and the five that remain are the four the paragraph
    # above predicted minus the one that paid. The margin goes 12/8 to 13/5, back outside a
    # factor of two for the first time since #554 — and this time the leader rose and the
    # runner-up fell on the same commit, which the two entries above each did alone.
    # **5 -> 4 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, the third
    # consecutive landing to take labels off this entry and the first to take exactly one:
    # `Image ▸ Stacks ▸ Measure Stack...` runs on ten built-ins. The four that remain are
    # two jar-macro rows, the two `Process ▸ Batch` rows and nothing else — and they are
    # **two mechanisms, not one**, which is the #578 paragraph above finally reaching a
    # size where the count could say it and still cannot: `Search...` and `Display LUTs`
    # want twelve built-ins each out of a class that exists, and the batch pair needed
    # `Interpreter.runBatchMacro` (now transcribed in `B31-3`), a method of the language itself.
    # **4 -> 3 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, a fourth
    # consecutive landing off this entry and the second of exactly one:
    # `Plugins ▸ Utilities ▸ Search...` runs on twelve built-ins. The paragraph above said
    # the four were **two mechanisms** and predicted nothing about which half would go
    # first; it was the jar-macro half, and the half that is left is now one of each —
    # `Display LUTs`' twelve built-ins and the batch pair's `runBatchMacro`. So the entry
    # has reached the size at which the count finally *can* say what #578's paragraph
    # claimed, because three labels over two mechanisms cannot be read as one thing.
    # And the two jar-macro bills shared **no name**, so this landing paid twelve and moved
    # `Display LUTs` by zero: the split is real and not a matter of ordering.
    #
    # **3 -> 1 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, and the entry
    # has gone back below the size the paragraph above said it had just reached. The two
    # `Process > Batch` rows left **without `runBatchMacro` being paid** — their sentence
    # was right about the mechanism and wrong about whether a click reached it — so a
    # reader pricing `Display LUTs` off this landing has a third unusable rule, after
    # #596's shared bill and #604's disjoint one. What is left is one macro file, and it
    # is the only label on this name whose price anything in this tree can read.
    #
    # **1 -> 0 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, and the entry
    # is gone from this ranking altogether. The last label's price *was* readable — a bill
    # of twelve built-ins, derived from the jar on every run — and reading it correctly
    # did not predict the landing: the twelve were built and the row stopped on
    # `run("Select All")`, a menu command, thirteen statements into the macro. So the four
    # unusable rules a reader of this count has collected (#596's shared bill, #604's
    # disjoint one, #605's unreached mechanism) gain a fourth and the sharpest: **a
    # readable price can be the price of the wrong thing.**
    assert "ij.macro.Interpreter" not in ranked


def test_the_queue_lost_seven_labels_and_the_other_two_moved_within_it():
    """The landing's arithmetic, stated so the two numbers cannot be confused.

    **Seven labels leave the queue and two more move inside it**, which is why the queue
    falls by seven, the entry by eight and the class's group by nine:

      * `Startup Macros...` is re-filed *within* the entry — it stops naming
        `ij.plugin.frame.Editor` and starts naming Fiji's Script Editor, which
        `command_survey.MECHANISM_NAMES`' pattern for this entry matches too (the alternation
        is `non-image top-level window|Script Editor|ControlPanel`);
      * `Interactive Interpreter...` is re-filed onto **another entry**, `ij.macro.Interpreter`,
        so it leaves the entry and stays in the queue.

    Three numbers, three different populations, and a landing that moved all three by different
    amounts is the first this queue has had.
    """
    live = cs.live_refusals()
    for label in LANDED:
        assert label not in live, label
    assert "Edit..." not in live
    # Batch 11 (`B11-1`): `Startup Macros...` left the queue by running.
    assert "Startup Macros..." not in live
    # **And the second survival stopped surviving with
    # [#607](https://github.com/aseeber/PyFiji/issues/607).** The docstring above records
    # `Interactive Interpreter...` as the one of #495's ten that left the *entry* and stayed
    # in the *queue*; #586 brought it back to the entry and #607 took it out of both. So of
    # the three populations this test counts, the only one this label is still in is the
    # one it was never going to leave — `LANDED`, which is about rows that run, and it is
    # now in it in spirit and not by name, because `LANDED` is #495's list and this row ran
    # 112 tickets later.
    assert "Interactive Interpreter..." not in live
    # **126 when this ticket landed and 119 since
    # [#494](https://github.com/aseeber/PyFiji/issues/494) and
    # [#499](https://github.com/aseeber/PyFiji/issues/499)**, which freed six `File ▸ Save As`
    # rows and one `Image ▸ Color` row this class has nothing to do with. The figure is a
    # whole-queue total, so it moves under any landing; what belongs to *this* ticket is the
    # seven absences above and the two survivals, and those are asserted by name for exactly
    # that reason.
    #
    # **113 since [#502](https://github.com/aseeber/PyFiji/issues/502)**, which took six more
    # labels out on a measurement rather than on a build:
    # `GenericDialog.showDialog` returns at `:1509-1512` before `pack()`, so the layout pass
    # seven sentences named gates no committed cell. Nothing in that landing touches this
    # class, which is the sentence above holding a third time.
    #
    # **109 since [#500](https://github.com/aseeber/PyFiji/issues/500)**, four more and all four
    # because they run: three `File ▸ Show Folder` rows and `File ▸ Save As ▸ Image
    # Sequence... `, on the ten `IJ.getDirectory` arms that gated them. Nothing in that
    # landing touches this class either, which is the sentence above holding a fourth
    # time — and the fourth is the one that makes the point about the *figure* rather
    # than about this class: a whole-queue total has now moved under four consecutive
    # landings none of which this file knows anything about.
    #
    # **105 since [#507](https://github.com/aseeber/PyFiji/issues/507)**, one more, and a
    # fifth consecutive landing this class is not in. It is #502's reading applied to
    # `ij.gui.MultiLineLabel`: four labels queued behind a refusal `generic_dialog.layout`
    # raises, and `GenericDialog.showDialog`'s macro arm returns above `layout`, so none of
    # the four cells was ever taken on the arm the widget walls off. `Compiler...` runs and
    # the other three re-file. The figure has now moved under five landings in a row with
    # nothing of this class's in any of them, which is as strong as this sentence can get.
    # **104 since [#508](https://github.com/aseeber/PyFiji/issues/508)**, one fewer and a
    # sixth consecutive landing this class is not in. `ResultsTable.setDefaultHeadings` gated
    # three labels; `Measure` ran on it and the other two re-filed, so the queue fell by one
    # while the vocabulary below grew by one — the two pins moving in opposite directions for
    # the second ticket running and for opposite reasons, which the pin below records.
    # **98 since [#509](https://github.com/aseeber/PyFiji/issues/509)**, six fewer and a
    # seventh consecutive landing this class is not in -- and the largest fall this figure has
    # recorded. `IJ.showMessage` gated six labels under *two* names, and all six ran rather
    # than re-filing: `a modal message box` 4 -> 1, `ij.gui.ProfilePlot` 5 -> 2. The
    # vocabulary below does not move at all this time, which is a third shape for the pair --
    # #507 and #508 moved them in opposite directions, and here one moves and the other does
    # not, because nothing was declared and nothing was retired.
    # **96 since [#510](https://github.com/aseeber/PyFiji/issues/510)**, two fewer and an
    # eighth consecutive landing this class is not in. `ij.io.FileOpener` gated three labels;
    # two ran and the third re-filed — the ordinary #508 shape, except for where the re-filing
    # went. `TIFF Virtual Stack...` moved **upwards**, onto `TiffDecoder.getTiffInfo`, a call
    # the row reaches *before* the class that was built; every earlier re-filing in this
    # ledger named a statement further down the same walk. The vocabulary below is unmoved
    # again, this time because one entry retired and one was declared on the same commit.
    # **96 -> 91 with [#516](https://github.com/aseeber/PyFiji/issues/516)**: four rows
    # built out of one `MENU_GAPS` group and a fifth whose refusal was measured and refuted.
    # **91 -> 90 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, one row
    # (`File > Save`) on a built dispatcher -- and the ninth consecutive landing this class is
    # not in. **The vocabulary below moves by three against this one**, which no earlier entry
    # in this ledger has: two of #517's retirements were *re-filings* onto a name the table
    # already held, so they freed no row at all. The two counts have come apart before (#508's
    # entry is the first); this is the first time they have come apart by two.
    # **90 -> 87 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, three rows on two
    # names and a tenth consecutive landing this class is not in. **The vocabulary below moves
    # by two against this three**, which is the mirror image of the entry directly above and
    # arrives two tickets later: there three names left and one row did, here two names left
    # and three rows did, because `ij.gui.ImageRoi` was the one entry in the table serving two
    # labels that was ever settled by *paying* it. So the pair #517/#519 bounds the
    # relationship in both directions at once — neither delta constrains the other — and the
    # ledger has now seen every combination: equal, name-heavy, and row-heavy.
    # **87 -> 85 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, two rows on two
    # names and an eleventh consecutive landing this class is not in. **The vocabulary below
    # moves by two against this two**, which is the equal case again — but for the first time
    # the two rows left for *different kinds of reason*: one name was built and one was
    # **refuted**. So this ledger's three combinations (equal, name-heavy, row-heavy) turn
    # out not to be the only axis: a ticket can move both counts by the same amount and have
    # done half as much work as that suggests, and nothing in either number says so.
    # **85 -> 83 with [#515](https://github.com/aseeber/PyFiji/issues/515)**, two rows on
    # **one** name and a twelfth consecutive landing this class is not in. **The vocabulary
    # below does not move at all**, which is the one combination this ledger had not seen.
    # The name those two rows carried covered four labels across two of ij1's run-time
    # writers of a menu row; #515 built one of the two, so the name retired and the other
    # two labels re-filed onto a name spelled for the half that stayed — one entry out, one
    # entry in. The fourth case is therefore *rows fall, vocabulary flat*, and the reason is
    # not that less work was done: the retired name had been a bet (#315's *"the widest form
    # of that mechanism rather than the narrowest"*), and the bet came apart rather than
    # being paid whole.
    # **83 -> 81 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, two rows on
    # **one** name and a thirteenth consecutive landing this class is not in. **The
    # vocabulary below falls by one**, which is the equal-in-proportion case: one name out,
    # the two rows it served out with it, nothing re-filed. What is new is *why* the name
    # was payable at all — #314's refusal sentence had priced an arithmetic as a
    # measurement, and the ten statements it called unmeasurable were inside
    # `ij.gui.GenericDialog`, a class this port already held two thousand lines of. So a
    # fifth case joins the four above: **rows and vocabulary both fall, and the work was
    # smaller than the entry claimed.** Nothing in either number says that either, and the
    # only general test is whether the absent lines can be *cited* in ij1.
    # **81 -> 80 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one row on one
    # name and a fourteenth consecutive landing this class is not in. **The vocabulary below
    # is flat again** — #515's fourth case — but for the opposite reason to #515's: there a
    # name came apart into the half that was built and the half that stayed, and here a name
    # **retired while the mechanism it points at is still absent**. Its two labels were
    # `Paste` and `Benchmark`; `ImagePlus.java:2970` forks on `IJ.isMacro()`, both committed
    # cells were driven through `IJ.run`, so the arm they measured is the one with no
    # floating selection in it. One label ran, the other re-filed one statement down, and
    # nothing is left waiting on the canvas behaviour — which is not the same as its having
    # been built, and `port_barrier` is the pin that still counts it.
    # **80 -> 79 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, one row on one
    # name and a fifteenth consecutive landing this class is not in. **The vocabulary below is
    # flat for the third ticket running**, by a third route: #515's name came apart, #527's
    # retired while its mechanism stayed absent, and this one is **paid** with its other label
    # re-filing — one entry out, one entry in, exactly #515's bookkeeping with #525's cause.
    # So the fourth case has now been reached three ways and *rows fall, vocabulary flat* says
    # nothing at all about which.
    #
    # What is new is the **successor**. `Plugins > Install... ` did not move, because with
    # `PluginInstaller.java:97` built every statement of `install` has a counterpart here; what
    # is in front of it is a decision nobody has taken — whether PyFiji may write into the
    # measured install's `plugins/` folder. So a sixth case joins the five above: **a label
    # leaves one name for another that no ticket can discharge**, and a queue of 79 now
    # contains one row waiting on a human rather than on work.
    # **79 -> 77 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, two rows on
    # **one** name and the **sixteenth** consecutive landing this class is not in — except
    # that it is, and that is the entry. `Text...` is one of the two, it names
    # `ij.plugin.frame.Editor` in its sentence, and §6 above had to invert for it. So the
    # fifteen-ticket run of *nothing of this class's in any of them* ends here, and it ends
    # on a ticket whose subject was neither of the two classes the label names.
    #
    # **The vocabulary below is flat for the fourth ticket running**, by a fourth route, and
    # this one is the plainest: nothing retired, nothing re-filed, nothing came apart. The
    # name `a non-image top-level window` has twenty labels left and keeps its entry because
    # twenty rows still want it. The three routes above were a name coming apart, a name
    # retiring with its mechanism still absent, and a name paid with a re-file; this is
    # **two rows paid out of an entry too big to empty**, which is the case a queue with one
    # dominant name will produce most often and had somehow not produced yet.
    #
    # **76 -> 73 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, three rows on
    # **two** names, and it is the first landing in this ledger where the queue falls by three.
    # `ROI Manager...` is the dominant entry's again, and `From ROI Manager` and `To ROI
    # Manager` are `ij.plugin.frame.RoiManager`'s whole group — so the vocabulary **does** move
    # for the first time in five tickets, 34 -> 33, and it moves by a retirement with no
    # arrival. Four consecutive flat tickets reached that state four different ways and this
    # fifth one is the plain case none of them was: **a name whose every label ran on the
    # commit that built it**. That is the eighth entry retired for being paid in full, after
    # #536's seventh — and the contrast with that one is the whole reading, because #536's
    # mechanism was built completely and freed **no** label while this one freed both of its.
    # A mechanism's price and a mechanism's yield are two measurements, and two consecutive
    # retirements have now taken opposite extremes of the second.
    #
    # **73 -> 71 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, two rows on
    # **one** name, and the vocabulary is flat again at 33 by a **fifth** route none of the
    # four above describes: a ticket that wrote a new name into `MECHANISM_NAMES`, derived the
    # queue, found the entry would have counted **zero**, and took it out again. The absence
    # is real — `CompositeImage.getActiveChannels`, in `ij1/channels.ACTIVE_CHANNELS_SENTENCE`
    # — and it sits inside a row that *runs*, so no label names it and this table never sees
    # it. `tools/command_survey.py`'s retired-entry comment carries the rule it cost:
    # **a mechanism name is bought by a label, and an arm of a built row has no label to pay
    # with.**
    #
    # So five consecutive tickets have now left this vocabulary flat and the fifth is the only
    # one where flatness was a *decision* rather than an outcome. The four before it did not
    # add a name; this one added one and reversed itself, which is a different fact about the
    # same number and is the reason the route is worth counting separately.
    # **71 -> 70 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one label and
    # one retired name, and it is the **sixth** consecutive ticket to leave this vocabulary
    # no larger — by a sixth route, and the plainest of the six: an entry whose group was
    # exactly one label, paid in full, so the queue and the vocabulary fall by one each and
    # neither number needs a second fact to explain it. The five routes above are flat-by-
    # swap, flat-by-nothing-moving, flat-by-rows-paid-under-a-surviving-name, flat-by-a-name-
    # added-and-reversed, and one-out-none-in; this is one-out-one-label-freed.
    # **70 -> 69 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, one row, and a
    # **seventh** route to a flat vocabulary that none of the six above describes: the name
    # was *paid* — `a listener registry`'s four sites are all built — and it stays anyway,
    # because a second row names it and means six other registries. The six routes were a
    # name coming apart, a name retiring with its mechanism still absent, a name paid with a
    # re-file, two rows paid out of an entry too big to empty, a name added and reversed, and
    # one-out-one-label-freed. This one is **a name whose sites were all replaced while the
    # name did not move**, which is visible in `mechanism_reach.SITES` (four nodes out, two
    # in) and invisible here by construction.
    #
    # It is also the first entry in this ledger where the queue falls and `MECHANISM_NAMES`
    # holds for a reason *no instrument in the tree can print*. Every earlier flat reading
    # had a visible cause: a name that was never added, or a name added and taken out again,
    # or rows paid under a name other rows still wanted for the same thing. Here the second
    # row wants the same **word** and a disjoint set of **registries**, and nothing asks that
    # question — `mechanism_reach --check` asks whether a declared name has a site and never
    # whether the site is still something PyFiji lacks.
    # **68 with [#548](https://github.com/aseeber/PyFiji/issues/548)**: one label,
    # `Analyze > Tools > Grid...`, out of a one-label entry that retires with it, so the
    # queue and the vocabulary fall together for the second time in this ledger (#539 is the
    # first). The route is the plainest one there is and is worth a line only because of what
    # it rules out: five sentences in `src/pyfiji/` still name `ij.gui.ShapeRoi`, and not one
    # of them could keep the entry alive, because an **arm** of a row that runs is not a
    # label. The entry above is the case where a second refusing *label* kept a paid name.
    # **64 with [#546](https://github.com/aseeber/PyFiji/issues/546)**: `File > Save As >
    # ZIP...`, out of a one-label entry that retires with it — the same plainest route as
    # #548's, and the third time the queue and the vocabulary fall together. What is new is
    # how the entry was *priced* rather than how it left: it named a JDK type, so
    # `mechanism_reach.SITES` had to point at a substitute node and nothing in this tree
    # could say how big it was. It was four header records, and six of the archives ij1
    # writes fit in a reference table.
    # **64 -> 63 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and it is
    # the first fall in this ledger that moves the queue and leaves the vocabulary flat
    # *while building a window*: the entry `Synchronize Windows` leaves keeps sixteen
    # other labels, so nothing retires, and the absence the landing declares -- the
    # canvas mouse registry -- is on no label at all.
    # **63 -> 61 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and it is this
    # ledger's **first fall of two**, by two labels on two entries that both retire. The
    # pair is #545's bill: that ticket built `GenericDialog.addSlider`, freed three of its
    # five labels, and declared the other two as entries of their own -- so the queue fell
    # by 3 then and by 2 now, and the entry's own label count (5) was exact over the two
    # commits and over neither of them alone. **A queue entry's label count is an upper
    # bound on what retiring it frees *on that commit*, and an exact count of what it frees
    # eventually.** Nothing in this ledger could have said that before a split entry's
    # second half landed.
    # **61 -> 60 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, and it is the
    # **smallest fall a four-label retirement can produce**: `GenericDialog.addPanel` was
    # paid in full, one of its four labels runs (`Analyze > Set Scale...`) and the other
    # three re-filed onto `ij.io.DirectoryChooser`, which goes 1 -> 4. So the vocabulary
    # below falls by one against a queue that falls by one, which looks like #548's and
    # #546's plainest route and is arrived at by the opposite arithmetic: there a one-label
    # entry left whole, here a four-label entry left and three quarters of it stayed in the
    # queue under a different name. Every earlier equal-fall entry in this ledger was a name
    # whose labels all left with it; this is the first where the equality is a coincidence
    # of two independent numbers, and the only way to tell them apart is the re-filing.
    # It is also the sharpest available reading of the entry one line up: #556's bound was
    # exact because the two labels it did not free *became entries*, and this one's is not,
    # because the three it did not free became **somebody else's label count**. A queue has
    # a column for the first and none for the second.
    # **60 -> 57 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, three labels
    # out and the vocabulary flat — the complement of the entry above and the plainest
    # arrangement in this ledger. `a non-image top-level window` keeps thirteen labels, so
    # nothing retires, nothing re-files, and the queue's fall is exactly the rows that
    # started running. #545's bound is exact here because all three labels were on one
    # object: there was never a second mechanism behind any of them to become an entry or
    # somebody else's label.
    # **56 -> 54 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, two labels out
    # and **two more that moved without leaving**, which is the #553 arrangement two entries
    # up at a size that separates them: `ij.io.DirectoryChooser`'s four labels came out as
    # two running and two re-filed onto `GenericDialog.addTextAreas`, so the queue's fall is
    # again *exactly the rows that started running* and #545's bound is again exact — this
    # time because the two it did not free had a second mechanism behind them to become
    # **somebody else's label count**. The third of the three shapes this ledger now has for
    # a retiring entry, and the only one where the surviving entry ends up larger than the
    # retired one ever was.
    # **54 -> 52 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, two labels
    # out and **two more that moved without leaving**, which is the #561 arrangement one
    # entry up **repeated on the entry #561 moved them to** — `GenericDialog.addTextAreas`'
    # four labels came out as two running and two re-filed onto `ij.macro.Interpreter`. So
    # the queue's fall is again exactly the rows that started running and #545's bound is
    # exact a third consecutive time, and the two it did not free had, for a second time, a
    # second mechanism behind them to become somebody else's label count.
    #
    # What is new is the **chain**: the same two rows have now been re-filed twice in two
    # tickets, so this ledger has watched a pair of labels walk from one entry to another to
    # a third without either row moving a statement. A queue that can do that is measuring
    # the port's *reading* of a row and not the row.
    # **52 -> 51 with [#563](https://github.com/aseeber/PyFiji/issues/563)**, the thirteenth
    # arrangement and the first **one-and-none**: one label ran, no label was re-filed, and
    # the vocabulary did not move at all. `java.awt.Graphics2D's own rasterisation` had three
    # labels and keeps two — `Show LUT` and `Label...` — so this is the shape #545 established
    # and the four entries since have each been a variation on: a mechanism paid in full that
    # frees **some** of the labels naming it.
    #
    # **And the reason the other two did not come with it is worth more than the count.**
    # `Label...` is one `drawString` away and nothing else, so it is the cheap one.
    # `Show LUT` is not: its three captions never reach `ij.process.ImageProcessor` at all.
    # `LutViewer.java:36` takes a `Graphics2D` off an AWT `Image` the ImageJ frame made and
    # `:50` sets `KEY_TEXT_ANTIALIASING` to the **greyscale** `VALUE_TEXT_ANTIALIAS_ON`,
    # where every row this ticket paid goes through `Java2.setAntialiasedText`, which is
    # `VALUE_TEXT_ANTIALIAS_LCD_HRGB`. So the entry's three labels were never one
    # mechanism: two rasterisers, two antialiasing modes, and a live ImageJ frame on one of
    # them. The name is still right -- it says *rasterisation* and not a class, which is
    # #335's own decision -- and a queue keyed by name cannot say that the labels under it
    # want different work.
    # **51 -> 50 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, the
    # fourteenth arrangement and the **second consecutive one-and-none**: one label ran,
    # none re-filed, the vocabulary flat, because the entry keeps `Show LUT`.
    #
    # **The paragraph above was wrong about the price and right about the shape.**
    # *`Label...` is one `drawString` away and nothing else, so it is the cheap one* is
    # true of where that row stopped and false of what it cost: the `drawString` had been
    # there since #563 and `getStringWidth` since **#378, one day after `StackLabeler`
    # landed**, so both of that row's refusals were already stale when this comment was
    # written -- and what the ticket bought was a fifth size in the glyph atlas, the
    # contrast-and-frame block, a defect in `image_processor.color_value` and
    # `ImagePlus.convertIndexToPosition`. A queue entry's age is evidence about the
    # queue, not about the work, because `claim_audit` exempts a claim whose row is in
    # `MECHANISM_GAPS`.
    # **50 -> 49 with [#569](https://github.com/aseeber/PyFiji/issues/569)**: one label,
    # `Analyze > Histogram`, and `ij.gui.HistogramWindow` keeps `Distribution...` — so
    # the vocabulary is flat at 26 for a third consecutive landing and this count falls
    # for a third consecutive landing by one.
    # **49 -> 48 with [#572](https://github.com/aseeber/PyFiji/issues/572)**: one label,
    # `File > Save As > PNG...`, and `an ImageIO encoder` keeps `Jpeg...` — a **fourth**
    # consecutive one-and-none, the vocabulary flat at 26 for a fourth landing, and the first
    # survivor in this ledger kept by a name that is true of both its labels and says nothing
    # about either. Four free choices against a DCT and a lossy quality parameter: the same
    # package, never the same difficulty.
    # **48 -> 47 with [#570](https://github.com/aseeber/PyFiji/issues/570)**: one label ran
    # and one **moved**, which ends the run of four one-and-nones and is only the eleventh
    # one-and-one this ledger has. `ij.gui.ProfilePlot` gated `Plot Profile` and
    # `Plot XY Profile`; the first runs, the second re-points at `ij.gui.Plot` because the
    # constructor it stopped at now returns, and the name retires with **half its class
    # still absent** — the three line arms of `ProfilePlot`, which no row waits on.
    # **47 -> 46 with [#578](https://github.com/aseeber/PyFiji/issues/578)**: one label ran
    # and none moved, a one-and-none again, and the vocabulary is **flat at 25** because
    # `ij.macro.Interpreter` keeps its other eight. That is the first time in this ledger
    # that a label has left the single largest entry in the queue without the entry even
    # changing rank: the name was ranked second with nine and is ranked second with eight.
    # **46 -> 45 with [#580](https://github.com/aseeber/PyFiji/issues/580)**: one label ran
    # and one name retired, a **one-and-one** — and the entry that went is the shortest-lived
    # this ledger has recorded. `ij.gui.ImageWindow's replacing constructor` arrived at #501
    # with one label and left at #580 with the same one, so its whole life is the gap between
    # a sibling mechanism landing and the row it did not free being noticed. Every other
    # one-and-one above retired a name that had gated two or more labels at some point; this
    # one never gated anything but the row it was coined for.
    # **45 -> 44 with [#581](https://github.com/aseeber/PyFiji/issues/581)**: one label ran and one name retired, a **second
    # consecutive one-and-one**, and the departing entry is the second in a row that never
    # gated anything but its own row. What distinguishes it from the one directly above is
    # not duration but *accuracy*: `ij.gui.ImageWindow's replacing constructor` named the
    # whole of what its row wanted, and `TiffDecoder.getTiffInfo` named roughly a fifth of
    # it, with `ij.VirtualStack` standing behind it in the module docstring where no queue
    # can read it. So this ledger now has both failure modes of a one-label entry on
    # consecutive landings, and the count is identical for each.
    # **44 -> 43 with [#579](https://github.com/aseeber/PyFiji/issues/579)**: one label ran
    # and **no name retired**, so the vocabulary is flat at 23 and the run of three
    # consecutive one-and-ones ends. `ij.gui.Plot` gated `Plot XY Profile` and
    # `Plot Z-axis Profile`; the first runs and the second is still behind the name, so the
    # entry survives a landing that built five more lines of a class it had already built
    # 1,565 of.
    #
    # Which is the third failure mode of a queue entry, after the two the entry above
    # separates. Those are both about how *accurately* a one-label name describes its row.
    # This one is about **size**: `ij.gui.Plot` was an accurate name for both its labels and
    # the two of them wanted work four orders of magnitude apart — `Plot.getSize`, five
    # lines, against `setStyle`'s `"connected"` word selecting `drawShape` and `fillShape`.
    # A queue ranked by labels cannot show that and neither can a vocabulary keyed by class.
    # **43 -> 41 with [#586](https://github.com/aseeber/PyFiji/issues/586)**: **two** labels
    # ran off one mechanism and no name retired, so the vocabulary is flat at 23 for a
    # second consecutive landing and this is the queue's first fall of two since #562.
    #
    # Which is a **fourth** failure mode of a queue entry and the mirror of the one above.
    # There one name held two labels whose bills were four orders of magnitude apart; here
    # one name held two labels whose bills were the *same* — `Invert LUTs` and `Run...` both
    # stop at `Macro_Runner.runMacro` — and nothing in the queue could say so either. A
    # ranking by labels cannot tell a name whose rows want different work from one whose
    # rows want the same, and the two cases pay out in opposite directions: the first
    # landing frees one row where a reader expected two, the second frees two where the
    # ticket budgeted for one.
    #
    # **41 -> 40 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, which paid the
    # second of those two labels and retired the entry. And the estimate in the paragraph
    # directly above was itself wrong by an order of magnitude: `drawShape` and `fillShape`
    # are ~230 statements *together*, and a `CONNECTED_CIRCLES` marker of size 5 reaches
    # four `drawLine` calls and a 3x3 block of `drawDot` — about **fifteen**. So the
    # paragraph is right that a queue cannot show size, and is its own best example: it
    # reached for the two methods' line count because that was the only number available.
    # **40 -> 39 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one label and
    # the name **kept** — eleven other labels still refuse under `a non-image top-level
    # window`, so this is the one-of-many shape rather than the one-and-one above.
    #
    # **39 -> 38 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, a one-and-one,
    # and the fourth failure mode: a name that is accurate, correctly sized, and still not
    # the whole bill, because what it omits is *below* the statement it names rather than
    # inside it. See `tests/test_command_registry.py`'s note on the same number.
    #
    # **38 -> 37 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one label and
    # the name **kept**, and a **fifth** failure mode of a queue entry, which is the one the
    # #586 paragraph above set up without being able to name: a bill that changes while
    # nobody is looking at it. `Search.txt`'s re-reads 14 -> 12 and `ShowAllLuts.txt`'s
    # 15 -> 12 on this commit, because `run`, `exit`, `saveSettings` and `restoreSettings`
    # are on more than one of the four lists and a different row paid them. So the queue
    # cannot show size (the third mode), cannot distinguish same-bill from different-bill
    # labels (the fourth), and cannot see a bill *fall* at all — the only thing in the tree
    # that can is `tests/test_macro_language.py` re-tokenizing the jar on every run.
    # 37 -> 36 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # 36 -> 35 with [#598](https://github.com/aseeber/PyFiji/issues/598),
    # `Distribution...`, and the name goes with it — a **sixth** failure mode, and the
    # first that is not about the count at all: the entry was accurate and the *sentence*
    # under it carried a measured-sounding number about ij1 (*"differs in three
    # statements"*) that was wrong by four sites. Five readings above about what a queue
    # cannot show, and this one about what it can show **falsely**.
    # 35 -> 32 with [#599](https://github.com/aseeber/PyFiji/issues/599), `Capture Screen`,
    # `Capture Delayed...` and `Capture Image` together — a **seventh** failure mode, and
    # the one this list had been circling: the entry was accurate, the sentence beneath it
    # was accurate, and *neither could show that paying it took two seams rather than one*.
    # `java.awt.Robot` named the statement all three rows stop at; two of the three then
    # want `GUI.getScreenBounds` one statement further down, and `ij1/` had no way to
    # measure a screen. The sixth mode is a sentence that says something false about ij1;
    # this one is a name that says nothing at all about what is behind it, which is the
    # queue working exactly as specified and still not answering the question a ticket asks.
    # 32 -> 31 with [#604](https://github.com/aseeber/PyFiji/issues/604), `Search...`, one
    # label with the name **kept** — and the **eighth** failure mode, which is the fifth
    # read from the other end. #596 found a queue cannot see a bill *fall*; this one found
    # it cannot see a bill *paid in full* either, because the entry that loses this label
    # keeps two whose bills have nothing in common with the one just paid. A reader
    # watching `ij.macro.Interpreter` go 4 -> 3 would price the next label at a third of
    # the work; the real figure is zero of it, since `Search.txt`'s twelve and
    # `ShowAllLuts.txt`'s twelve share no name. The queue ranks by labels, the work is in
    # the bills, and the only instrument that reads a bill is
    # `tests/test_macro_language.py` re-tokenizing the jar.
    #
    # **31 -> 29 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, two labels
    # and no bill at all: the two `Process > Batch` rows left because the refusal they
    # named turned out to stand one guard *behind* a click rather than in front of one.
    # So the paragraph above understates its own case. A queue cannot see a bill fall
    # (#596), cannot see one paid in full (#604), and cannot see a label leave with its
    # bill untouched — which is this landing, and is the only one of the three where
    # reading the count as work remaining is wrong in the *safe* direction.
    #
    # **29 -> 28 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, one label and
    # a bill of **one statement**: `Interactive Interpreter...` wanted
    # `ta.addKeyListener(this)` (`Editor.java:163`) and nothing else, 112 tickets after its
    # class was built. That is the fourth thing this queue cannot see, and it is the one
    # that makes the other three readable as a single failure: the count has no column for
    # **how big a label's bill is**, so it cannot distinguish a label standing in front of
    # 1,900 lines of encoder from one standing in front of a line somebody could have
    # written in #495's own commit. Three successive tickets re-read this label's bill
    # (#495, #578, #586), each corrected its predecessor, and all three named the same
    # wrong method — so even the instrument that *does* read bills,
    # `tests/test_macro_language.py` re-tokenizing the jar, could not have helped, because
    # this bill was never in a jar. It was in a sentence.
    #
    # **28 -> 27 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, one
    # label, and the bill really was the 1,900 lines of encoder this paragraph used as
    # its own example of a bill the count cannot see. `File > Save As > Gif...` left on
    # a transcription of `AnimatedGifEncoder2`, `LZWEncoder2`, `NeuQuant` and
    # `ij.process.MedianCut` -- so the two extremes the sentence above named as the gap
    # this count has no column for are now one landing apart and cost one label each.
    #
    # **27 -> 26 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, one label,
    # and a third point on the same axis: `Orthogonal Views`' bill was **not in ij1 at
    # all**. `addMouseListener` and its five siblings are `java.awt.Component`'s, so there
    # was no jar to re-tokenize and no source to read — the bill was
    # `AWTEventMulticaster.add`'s two lines and the five properties they imply, and what
    # this count cannot see this time is a *specification*. One statement, 1,900 lines, and
    # a contract, three landings apart, one label each.
    #
    # **26 -> 25 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, one label, and
    # a fourth point that is not on the axis at all. The three above differ by *what kind of
    # thing* the bill was — a statement, an encoder, a specification. `Put Behind [tab]`'s
    # bill was four methods and two call sites, and what distinguishes it is that the
    # entry's sentence was **accurate in every clause** and still mis-sized the row by an
    # order of magnitude: its last clause stated a fact about storage and was read as an
    # estimate of work. So the gap this count has no column for is not only *how big* the
    # bill is — it is that a correct sentence carries no information about the size at all.
    #
    # **24 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, one label:
    # `Magic Montage Tools`. Its sentence was accurate in both conjuncts too, and the bill
    # was `MacroInstaller.openFromIJJar` (one method over a resource tree the package
    # already had) plus 280 lines of `ij1/toolbar.py`. So the previous entry's reading
    # sharpens: a correct sentence naming **two** mechanisms carries no information about
    # which of the two the work is in either, and `mechanism_reach` had the same blind spot
    # from the other side — it seeded `ij.plugin.tool.PlugInTool.<init>`, a base class with
    # eleven subclasses the one label touched none of.
    #
    # **23 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, one label:
    # `File ▸ Open Next`, and it is the **first point on this axis that is exactly where
    # the sentence put it**. `a modal message box`'s bill was 142 lines of
    # `ij.gui.YesNoCancelDialog` and one call site; the sentence said *a raw
    # `java.awt.Dialog` with nothing here to draw it*, and that is what it cost. Three of
    # the four points above are correct sentences that mis-sized their rows; this one is a
    # correct sentence that sized its row, and the only reason anyone can say so is that
    # the entry held **one label from #509 to #620**, so there was nothing else in the bill
    # to confuse it with. Which is the honest reading of the whole axis: this count has no
    # column for size, and the one time it looks like it does is the one time the entry had
    # a single label.
    #
    # **22 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, one label:
    # `Edit ▸ Options ▸ Fonts...`, and it is the **first point that is not on the axis
    # because the sentence was not about the right thing**. The five above are each a
    # correct sentence that sized its row badly or well; this one's lead named *a non-image
    # top-level window* for a row whose window is an `ij.gui.GenericDialog` subclass, built
    # at #536 and sitting in the tree while the entry went on counting the label. Its second
    # conjunct — *started on its own thread* — was exact, and the bill it implied was never
    # paid because it was never owed. So the axis this comment has been drawing needs a
    # second question in front of it: not *how big is the bill* but *is the bill for the
    # right thing*, and the queue can answer neither.
    #
    # **21 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, one label:
    # `Image ▸ Color ▸ Show LUT`, and it is the entry above's second question answered
    # the *other* way. There the bill was for the wrong thing; here the bill was for
    # exactly the right thing, it was paid in full — Java2D's greyscale glyph coverage,
    # measured into `src/pyfiji/ij1/glyph_pixels_grey.txt` — and the entry's **other**
    # label still refused afterwards, on `ij.gui.TextRoi.drawText` behind it.
    #
    # So the axis needs a third question after the second: not *how big* and not *for the
    # right thing* but **is it the last thing**, and that one is answerable by exactly one
    # method — building the mechanism and watching what the row does next. Here
    # `ImagePlus.flatten` over `Calibration Bar...`'s own overlay returned a digest
    # instead of raising, which is a sentence no amount of reading produces.
    #
    # **20 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one label out of the
    # queue — `Control Panel...` — while the entry it came off falls by **two**, because the
    # second label moved to a new name instead of leaving. So the queue and its largest entry
    # move by different amounts on one landing for the first time since #495, and the reason
    # is the third question above answered a third way: the bill was for the right thing, it
    # was paid, and for one of the two labels the thing behind it was not another mechanism
    # at all but a **ruling** — a preference write ADR 0011 forbids.
    #
    # **19 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, one label out of
    # the queue -- `File > Quit` -- and the axis needs a **fourth** question after the
    # three above. Not *how big*, not *for the right thing*, not *is it the last thing*,
    # but **is the reason still true**: every statement `ImageJ.quit`'s sentence made about
    # `ImageJ.java` checked out, and what kept the label here was a clause quoting #493's
    # ruling at a site #493 did not rule on. That one is answerable by reading the document
    # the sentence cites, which is cheaper than any of the three above and which nothing in
    # this tree asks of a sentence that cites one.
    #
    # **18 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, one label --
    # `Display LUTs` -- and its sentence was accurate too, **and derived**, which none of
    # the four above was. `tests/test_macro_language.py` recomputed the bill from the jar on
    # every run and it went 15 -> 12 -> **0** across four tickets, and the row still did not
    # move. What stopped it was `macros/ShowAllLuts.txt:16`'s `run("Select All")`, a menu
    # command in another submenu, which the sentence could not name because a bill of
    # built-ins is a count of what a macro **calls**. So the axis sharpens once more: a
    # correct sentence carries no information about the size of the work, about which of its
    # conjuncts holds the work, about whether its reason is still true, **or about whether
    # the work it names is the work at all**. A fifth question, and the only one of the five
    # that no amount of re-reading the sentence could have answered.
    #
    # **18 -> 17 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, and that
    # landing sharpens the axis once more in the direction nothing above anticipated: the
    # sentence `Jpeg...` carried named a **package** -- `an ImageIO encoder` -- and the
    # package was right, the statement was right, and the thing it pointed at was not the
    # thing that had to be built. The JDK's JPEG writer does not run IJG's table scaling,
    # which is what every reading of this row since #526 had assumed, and the disagreement
    # lands on the quality this install writes at. A sixth question: a correct sentence
    # carries no information about whether the published source of the thing it names is
    # **right about that thing**.
    #
    # **17 -> 16 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, one label --
    # `Calibration Bar...` -- and it answers the **third** question above a second time,
    # from the other side. #622 asked *is it the last thing* and found it was not, because a
    # second mechanism sat behind the first; this landing built that second mechanism, found
    # the sentence right, the method real and the work correctly priced, and the row **still**
    # did not run -- because `calibration_bar.add_text` had been placing every label thirteen
    # pixels low ever since [#354](https://github.com/aseeber/PyFiji/issues/354). A seventh
    # question, and it is not about the sentence at all:
    # **is the mechanism the only thing in the way?** The six above all ask whether a
    # sentence about ij1 is accurate, and all six could be answered yes while the row is held
    # by a defect in this port's own transcription of the caller that builds the mechanism's
    # argument. Nothing in this tree derives that, and `mechanism_reach`'s seed for this key
    # was correct, complete and reachable throughout.
    #
    # **16 -> 15 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, one label --
    # `AVI...` -- and it adds an **eighth** question, which is the sharpest of the eight
    # because it is the only one that can be answered by reading the cell rather than the
    # source. `AVI_Reader's RIFF demuxer` was an accurate sentence about an enormous
    # mechanism: 1,634 lines, correctly named, correctly sited, and reachable from this row.
    # The committed cell runs **three statements of it** -- `openAndReadHeader:633`'s
    # `new RandomAccessFile` throwing on a path the dismisser supplied -- so a sentence that
    # was right about everything it said was wrong about the only thing a reader would use it
    # for, which is *how much of this does the measured row need*. A correct sentence carries
    # no information about **which arm of the method it names a click takes**, and neither
    # does a `(class, method)` site: both are true of the method and the method is not one
    # thing.
    #
    # The demuxer was built anyway and the row needed it for the file case, so this is not an
    # argument against having filed it. It is an argument about what the filing could have
    # told anybody: the queue's largest-first ordering had this row at the top on a price
    # that the one artefact anybody would check it against disproves in its first three
    # statements.
    #
    # **15 -> 14 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, one label --
    # `Open as Panel` -- and it adds a **ninth** question, which is the only one of the nine
    # that is not about ij1 at all: **is the thing in the way code?** The eight above all
    # assume it is, and ask whether the sentence naming it is accurate, complete, correctly
    # sited, reachable, sufficient, or proportionate to the measured cell. `a preference
    # write` was accurate in every clause from the day it was written to the day it was
    # deleted, its site was built 619 tickets before the name existed, and the row still
    # refused -- because what stood in front of it was ADR 0011 deciding not to write a
    # file. A queue of mechanisms ranked by what they cost cannot price a decision, and
    # nothing in this tree can tell one entry from the other by looking.
    #
    # The one instrument that came closest said so and was not read:
    # `tools/command_survey.py`'s comment on this entry filed it as *"a decision rather than
    # a thing"* at #631 and sat there for eighteen tickets. The repair is not another column
    # -- it is that a mechanism filed as a decision belongs in front of a human, which is
    # what [#646](https://github.com/aseeber/PyFiji/issues/646) is and why this label is the
    # first in this ledger to leave through a *ruling ticket* rather than a build one.
    #
    # **14 -> 13 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, and the
    # *is the thing in the way code?* question gets its second answer on the next commit --
    # #646's R1 where the paragraph above is its R3. `the JVM's own property table` was
    # accurate in every clause too, and the two differ on the one thing this ledger's nine
    # questions would next want to ask: #649's site was built and unused, this one's is
    # **not built, not buildable here, and still not what the row was waiting on**. So
    # *is the thing in the way code* does not decompose into *and is the code there* --
    # a ruling can stand in front of a present thing or an absent one and the queue reads
    # the two identically. Two consecutive landings, and the ninth question is now the
    # commonest reason a label leaves rather than the rarest.
    # **13 -> 12 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, a third
    # consecutive departure on a #646 ruling -- two of them this time, R1 and R3 on one
    # row. The ninth question stays the commonest reason a label leaves.
    # **12 -> 11 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, a fourth
    # consecutive departure naming a #646 ruling -- R3 again, the same clause as #649's.
    # It is also the ninth question's sharpest instance yet and the one that settles the
    # paragraph above: `Menus.uninstallPlugin` was **absent, buildable and correctly
    # sited**, where #649's was built-and-unused and #648's can never be built. Three
    # points on that axis now, and the row was held by a ruling at all three.
    # **11 -> 10 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, and it
    # **ends the run**: `ij.measure.ResultsTable.sort` was absent, buildable, correctly
    # sited *and* exactly what the row was waiting on. No ruling anywhere near it, so the
    # ninth question is answered *yes, the thing in the way was code* for the first time in
    # five landings. That is the control the paragraph above has been missing: four
    # departures on rulings is consistent with the queue being unable to see anything else,
    # and the fifth shows the two kinds leaving by the same `-1` regardless.
    # **10 -> 9 with Batch 5 (`B5-6`)**: `Show Info...` ran (`ImageInfo`).
    # **9 -> 8 with Batch 6 (`B6-7`)**: `Overlay Options...` ran (`OverlayCommands.options`).
    # **8 -> 4 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # **4 -> 2 with Batch 22 (`B22-1`, `B22-2`)**: `Install... ` and `Print...` ran, leaving `Labels...` and `Threads`.
    # **2 -> 1 with Batch 23 (`B23-1` / #650)**: `Labels...` ran, leaving `Threads`.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, emptying `live`.
    assert len(live) == 0


def test_no_declared_mechanism_went_dead_and_no_sentence_lost_its_name():
    """The two vocabulary invariants, asked of this landing specifically.

    This ticket declares **no** new mechanism name and retires none: everything the class was
    standing in front of was either already an entry (`ij.macro.Interpreter`) or is below no
    row at all. `tests/test_command_registry.py` asserts both directions over the whole tree;
    what is asserted here is that this ticket is the case where they are trivially true, which
    is worth pinning because the ticket *could* have moved the alphabet and did not.
    """
    live = cs.live_refusals()
    for label, sentence in live.items():
        assert cs.mechanism_named(sentence) is not None, label
    declared = {name for name, _ in cs.MECHANISM_NAMES}
    used = {cs.mechanism_named(sentence) for sentence in live.values()}
    assert used <= declared
    # **48 when this ticket landed and 43 since
    # [#494](https://github.com/aseeber/PyFiji/issues/494)**, which retired the five encoder
    # names behind the six plain-bytes writers. The claim this assertion carries is *"unmoved
    # by this ticket"*, and the number is how it was spelled — which is the hazard the two
    # clauses above it do not have, since `used <= declared` is a property rather than a
    # total. Kept as a number anyway, because it is the only thing here that would notice a
    # name being declared and then never used.
    # **44 since [#500](https://github.com/aseeber/PyFiji/issues/500)**, one retired and two declared:
    # `IJ.getDirectory's unbuilt arms` was paid, `ij.io.DirectoryChooser` took the one
    # of its seven labels that had never belonged to it, and `the JVM's own property
    # table` is the sharper sentence for another. A net +1 covering three different
    # movements, which is what this pin exists to make somebody look at.
    # **46 since [#507](https://github.com/aseeber/PyFiji/issues/507)**, one retired and
    # **three** declared — the largest single growth this pin has recorded, and it comes
    # from a ticket that built nothing. One name gated four labels; driving all four showed
    # them stopping in three different places, so the alphabet grows by two while the queue
    # falls by one. That ratio is the thing to look at: a name that was wrong about four
    # rows was hiding three real stopping points, which is #493's *"the queue's vocabulary
    # was hiding stopping points"* arriving from a re-measurement instead of from a build.
    # **47 since [#508](https://github.com/aseeber/PyFiji/issues/508)**, one retired and two
    # declared — and the retirement is by **landing**, only the third in this table's history
    # after #378's two. The previous entry's ratio reversed: there a name wrong about four
    # rows hid three stopping points and nothing was built; here a name right about one row
    # out of three was hiding two, and paying it is what exposed them. A vocabulary that
    # grows when work is discharged is doing the job the entry above claims for it.
    # **47 -> 42 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, four names
    # retired by building them and one by refutation.
    # **42 -> 39 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, and the first
    # purely negative movement this figure has had: one name retired by building it and two by
    # **re-filing** onto `ImagePlus.flatten`, which was already declared. A re-filing is the
    # one movement the queue above cannot see -- the vocabulary falls and not one row leaves --
    # so this is the sharpest statement the two pins have ever made of being different
    # quantities, and the entry above says it from the other side.
    # **39 -> 37 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, both retired by
    # building them, and they are the last two of the five
    # [#493](https://github.com/aseeber/PyFiji/issues/493) produced when it dissolved
    # `a displayed ResultsTable`. So that split is now wholly paid, and what it is worth
    # recording is the **order**: the four #516 built and the one this ticket built looked
    # identical from this table and from `mechanism_reach`'s six readings, and the last one
    # paid turned out to be the smallest by an order of magnitude. A vocabulary entry carries
    # a stopping point and never a size, which is the clause `mechanism_reach.DIGEST`'s ledger
    # now carries too.
    # **37 -> 35 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, one retired by
    # building it (`ImageStatistics.getCentroid`) and one **refuted**
    # (`a processor-level threshold`). The second is a fourth way this table has lost an
    # entry — beside built, re-scoped and naming-nothing — and it is the one that says
    # something about the table rather than about the tree: a name can be in it because
    # somebody read one statement of ij1 without the `if` above it, and nothing re-reads a
    # mechanism's prose once it is declared. `ImageMath.java:179` is a latch; that was true
    # from #307 and it took a ticket asking *is this faithful?* to look.
    # **35 -> 34 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, one retired by
    # building it (`GenericDialog.addToSameRow`, two labels at once). A fifth way of leaving,
    # and it is the fourth one's neighbour: that entry was in the table because somebody read
    # one statement of ij1 without the `if` above it, and this one was in it because somebody
    # read a *consequence* (a layout nothing had measured) without asking where the lines
    # that produce it live. Both are failures to re-read a mechanism's own prose, and this
    # table has now lost an entry to each.
    # **35 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, which is the first
    # landing to move this count by paying a name and leaving the queue **bigger in
    # vocabulary than it found it**: `ImagePlus.flatten` retired by being built, and two
    # arrived for the three labels it gated that did not run — `Java2D's antialiased
    # coverage` and `an ImageIO encoder`. One out, two in.
    # **35 -> 34 with [#536](https://github.com/aseeber/PyFiji/issues/536)**, one retired by
    # building it (`ij.gui.NonBlockingGenericDialog`) and **nothing arriving**, because both
    # of its labels re-filed onto `GenericDialog.addPanel`, which this table already had.
    # That is a sixth distinct shape of departure and the one this ledger has been circling
    # since #517: a name paid in full whose rows go to an **existing** entry, so the
    # vocabulary falls, the queue holds, and `mechanism-reach.tsv` loses six rows and gains
    # none. The #517 entry above calls a re-filing *"the one movement the queue cannot see"*;
    # this is a landing and a re-filing in one commit, which neither pin can see **alone** —
    # the queue reads *nothing happened* and this figure reads *a mechanism was paid*, and
    # only the pair says what it was.
    # **34 -> 33 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, one retired by
    # building it (`ij.plugin.frame.RoiManager`) and nothing arriving — the same bookkeeping as
    # the entry directly above and the **opposite** event. #536's name was paid in full and its
    # labels went to an existing entry because none of them ran; this one was paid in full and
    # both of its labels **ran**, so the vocabulary falls by one and the queue falls by two on
    # the same departure. The pair of pins reads `-1, -2` here where it read `-1, 0` there, and
    # that difference is the only thing in either file that distinguishes *paid and re-filed*
    # from *paid and discharged*. Two consecutive tickets have now produced one each, which is
    # as clean a control as this ledger is going to get.
    # **33 -> 32 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one retired by
    # building it (`Toolbar.repaintTool`) and nothing arriving, and the pair of pins reads
    # `-1, -1` where #537's read `-1, -2` and #536's `-1, 0`. That completes the small
    # table this comment has been assembling: a name paid in full frees as many labels as it
    # gated, and the three entries now cover **none** of them (#536), **two of two** (#537)
    # and **one of one** (this). The sentence is a bound for the first and exact for the
    # other two; what separates this one from #537 is the group size, one label against two,
    # so here the queue's fall and the vocabulary's are the same single event.
    # **32 -> 31 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, `ij.gui.ShapeRoi`
    # retired by building it and nothing arriving, and the pair reads `-1, -1` a second time.
    # So the small table this comment assembles now has two entries at **one of one** and the
    # sentence is exact in three of its four rows -- which is the point at which *one label
    # here is one label that runs* stops being a bound worth hedging and starts being the
    # rule, with #536's none-of-two as the single exception and its reason written on it.
    # **32 -> 31 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, a third
    # **one of one**: `FileSaver.saveAsZip's ZipOutputStream wrap` built, `ZIP...` runs,
    # nothing declared in its place. (#545 ran the other way in the same ledger — one entry
    # retired and two declared, so the vocabulary came out larger.) Four of the five rows now
    # read exact and the exception is still #536's.
    # **31 -> 29 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, two entries at
    # **one of one** on one commit -- `ImageProcessor.gamma` and
    # `ImagePlus.getRawStatistics`, both built, `Gamma...` and `Remove Outliers...` both
    # running, nothing declared in either's place. That closes #545's ledger entry
    # arithmetically: it retired one and declared two, and the net over the two commits is
    # three entries out for five labels. Six of this table's rows now read exact and the
    # exception is still #536's.
    # **29 -> 28 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, this table's
    # seventh row and the first that is neither none-of-n nor all-of-n:
    # `GenericDialog.addPanel` retired by being built, **one of four** labels runs and three
    # re-file onto a name already here. So *one label here is one label that runs the day
    # that mechanism lands* goes back to being a **bound** — exact in five of the seven
    # rows, zero-of-two in #536's, and one-of-four here — and what separates the two inexact
    # rows is worth more than the tally: #536's entry was priced at a constructor whose
    # callers all stopped at the *next* statement, and this one at a container whose callers
    # all stopped one call *below* it. Both are the same error at different depths, and
    # neither is visible in a queue that counts labels per name.
    # **28 -> 27 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, this table's
    # eighth row and the first **two of four**: `ij.io.DirectoryChooser` retired by being
    # built, two of its labels run and two re-file onto `GenericDialog.addTextAreas`, which
    # this table already had. So the bound is exact in five of eight rows, zero-of-two in
    # #536's, one-of-four in #553's and two-of-four here — and the three inexact rows are now
    # the same submenu three times, which is the finding the tally itself cannot carry: each
    # was priced one call too shallow, and each landing moved the wall outward by exactly the
    # statement the previous one had been wrong about.
    #
    # **And the re-filing makes a surviving entry bigger than the retired one ever was** —
    # `GenericDialog.addTextAreas` goes 2 labels to 4 — which no earlier row here has done.
    # #536's two went onto an entry with one label; #553's three went onto an entry with one.
    # A vocabulary that falls while a *label* count rises is the shape neither this pin nor
    # the queue can see alone, and it is the third time this ledger has had to say so.
    #
    # **27 -> 26 with [#562](https://github.com/aseeber/PyFiji/issues/562)**: one entry
    # retired, two of its four labels run and two re-file onto `ij.macro.Interpreter`, which
    # this table already had. So the bound is exact in five of nine rows, and the inexact
    # ones are #536's zero-of-two, #553's one-of-four, #561's two-of-four and **this one's
    # two-of-four** — four inexact rows and all four the same two submenus, which is the
    # finding the tally cannot carry.
    #
    # **And this row ends the sequence the one above started.** #561 noted that a *surviving*
    # entry had become bigger than the retired one ever was (2 → 4) and called that new;
    # here the same four labels retire that entry and make a third one bigger (7 → 9). So a
    # re-filing can be transitive, and a vocabulary count cannot see a label's second move
    # any more than it could see its first.
    #
    # **26 -> 25 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, and it is the
    # first retirement in this ledger whose entry left **without being paid in full**. Every
    # one above went out because the mechanism arrived; `ij.gui.ProfilePlot` went out because
    # both of its labels stopped needing the half of it that arrived. A re-filing can be
    # transitive (above) and a retirement can be partial (here), and the count sees neither.
    #
    # **25 -> 24 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, and this
    # retirement is the entry above's **opposite**: `ij.gui.ImageWindow's replacing
    # constructor` went out because it was paid in full — `ImageWindow.java:107-131` is
    # transcribed, bar two statements this port has no caller for. What is new is the
    # *duration*: the entry arrived at #501, gated exactly one label, and left at #580.
    # A vocabulary count cannot see how long a name stood any more than it can see a
    # label's second move or a retirement's partiality, and the three readings together are
    # the whole of what this number is blind to.
    #
    # **24 -> 23 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, a **fourth** reading and the one the three above
    # leave out: `TiffDecoder.getTiffInfo` was paid in full *and* was never the whole debt.
    # The row behind it needed `ij.VirtualStack` as well, which this vocabulary never had an
    # entry for, because `thread_lister.NOT_TRANSCRIBED_SENTENCE` allows a refusal exactly
    # one mechanism name and `test_the_patterns_are_disjoint_over_every_live_refusal`
    # enforces it. So a count of declared names is a count of **first** absences, and the
    # rule that keeps it readable is the rule that makes it a lower bound.
    #
    # **23 -> 22 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, a **fifth**
    # reading: `ij.gui.Plot` was paid in full, *was* the whole debt its labels named, and
    # the entry still told a reader nothing about what paying it cost. Its three labels
    # left at #570, #579 and #587 for 1,565 lines, **four** statements and about
    # **fifteen** — three prices two orders of magnitude apart under one unchanged name.
    #
    # So the four readings above are each about what a *count* cannot see, and this one is
    # about what an **entry** cannot: a `MECHANISM_NAMES` row records which class a label
    # waits on and has no field for how much of it, so a price formed from one is the
    # class's own size and is an upper bound with no relation to the answer.
    #
    # **22 -> 21 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, a FIFTH
    # reading and the one that most clearly is not about names at all: `an unmeasured
    # Java2D advance` was paid in full, was the whole debt at the statement it named, and
    # was still not the whole bill for the row, because `AboutBox.run` continued for three
    # more statements. The four readings above are all about what a *name* can carry; this
    # one is about what a **sentence** can carry, which is a position in a method and not
    # an extent. It is also the only retirement in this ledger that no diff of `src/`
    # explains -- what discharged it was `tools/roi_bounds_survey.py --measure`.
    #
    # **21 -> 20 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, a SIXTH
    # reading, and it is the fifth one's mirror: `ij.gui.HistogramWindow` was paid in full,
    # was the whole debt at the statement it named, and the **sentence beside it overstated
    # nothing and understated the work by four sites** — it said the drawing behind the
    # constructor differed from the one already here *"in three statements"*, and the
    # measurement is seven across five methods. So #589's reading was *a sentence carries a
    # position and not an extent*, and this one is *a sentence that volunteers an extent is
    # a claim about ij1 that no instrument in this tree reads*. Both are about what a
    # sentence can carry; only this one is about it being wrong.
    #
    # **20 -> 19 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, a SEVENTH
    # reading: `java.awt.Robot` paid in full with **three** labels leaving, the first
    # three-of-three this vocabulary has recorded. Every reading above is about what a
    # sentence can and cannot carry; this one is about what a *name* cannot — the entry was
    # right about the wall and silent about the second seam behind it, which is the same
    # finding one level up from #589's and #598's and the first that cannot be blamed on
    # any word anybody chose.
    #
    # **19 -> 18 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, one retired
    # on its one label: `ij.plugin.GifWriter`.
    # **18 -> 17 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, an EIGHTH
    # reading, and the first about a name that could not have been right. `a listener
    # registry` named six `java.awt.Component` methods; the two nodes
    # `mechanism_reach.SITES` carried for it were `ImageCanvas.<init>` and
    # `ImageWindow.<init>`, which only *call* them. So the entry's `sealed` reading of 380
    # of 422 rows was measuring how many rows touch a window. Every reading above is about
    # what a sentence or a name can carry; this one is about a vocabulary of **ij1
    # mechanisms** being asked to hold something outside ij1, which it did by naming the
    # nearest ij1 thing and reporting that thing's reach.
    # **17 -> 16 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, a NINTH
    # reading, and the first about a name that was **right**. Every reading above is a way
    # a name or a sentence could be wrong — too general, too specific, outside ij1,
    # misattributed. `IJ.selectWindow` was an ij1 method, it was what the row reached, the
    # sentence under it named the next call down and what that call does, and all of it
    # checked out. What was wrong was the entry's **site set**: it seeded both overloads, so
    # its `sealed` column counted every class that selects a window by title while the one
    # row behind it reached the method by id, through `WindowManager.putBehind`, which
    # nothing else in ij1 calls. #614's entry above had too few nodes to name its subject
    # and this one had too many, and the two produce the same inflated reading — so the
    # ninth reading is that a *name* being correct says nothing about the *seed* under it.
    #
    # **15 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, and the **tenth**
    # reading is the seed one again at a third magnitude: `the toolbar's macro-tool slots`
    # was seeded with `("ij.gui.Toolbar", "addTool")` and
    # `("ij.plugin.tool.PlugInTool", "<init>")`, and the second is a base class **outside
    # anything the one label could reach**. Too few nodes (#614), too many within ij1
    # (#613), and now a node in ij1 that the row's own path never enters — three ways to
    # inflate a `sealed` column, all three invisible to `--check`, because a site set is
    # authored.
    #
    # **14 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, and the **eleventh**
    # reading is the seed one a fourth time, in the one shape the other three could not be:
    # `a modal message box` was seeded with `("ij.IJ", "showMessageWithCancel")`, which
    # builds a **`GenericDialog`** and is not a modal message box at all. #614's seed was
    # too narrow, #613's too wide, #615's outside the label's reach — all three defensible
    # readings of ij1's graph that turned out to measure the wrong thing. This one was
    # refuted in writing, in this tree, by `ij1/ij.py`'s own docstring, 286 tickets before
    # the name retired. So the eleventh reading is that a site set goes stale the way a
    # prose number does, and nothing re-reads it: `--check` grades the *keys* of `SITES`
    # against `MECHANISM_NAMES` and never asks whether a site still builds the class the
    # entry is named after.
    #
    # **13 with [#622](https://github.com/aseeber/PyFiji/issues/622)**, and it is the
    # **twelfth** reading taken off the seeds — this time the one the eleventh predicted.
    # `java.awt.Graphics2D's own rasterisation` retired holding three sites, and **two of
    # them had stopped being absences at #563**: `ImageProcessor.getStringWidth` and
    # `ImageProcessor.drawString` were seeded at #445 and built when the glyph atlas landed,
    # and sat here for the 59 tickets between. The eleventh reading says *a site set goes
    # stale the way a prose number does*; this is that sentence with a measurement under it,
    # and with the specific query named — `claim_audit.transcribes` over `SITES`, which no
    # clause runs today and which would have fired on both nodes the morning after #563.
    #
    # The departure itself is a **seventh** shape and the one this ledger had no row for:
    # paid by neither building nor refutation, but by the picture behind the name being
    # **built except for three statements**, after which the one label left was waiting on
    # an entry this table already had. The pair of pins reads `-1, 0` — the same numbers as
    # #536's re-filing — and the two are not the same event: there the name was paid in
    # full and its labels moved; here the name was *not* paid, and the label moved because
    # the name stopped describing what it was waiting for.
    #
    # **13 -> 14 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, and it is the
    # **first widening since #507** — one name declared, none retired. `a preference write`
    # arrives carrying `Open as Panel`, which moved off `a non-image top-level window` when
    # that entry's window was built; the pair of pins reads `+1, -1` (the vocabulary grows,
    # the queue falls), which is a combination this ledger has not recorded.
    #
    # **The reading it adds is about what a mechanism name may be.** Every entry declared by
    # refutation or by re-measurement above names something ij1 has and PyFiji has not. This
    # one names something PyFiji **will not do**: `Prefs.set` is three lines and perfectly
    # transcribable, and ADR 0011 rules out the file write it is the first half of. So the
    # second entry in this vocabulary whose subject is a ruling (`a plugins directory PyFiji
    # may write into` is the first) arrives the same way the first did — a row re-filed onto
    # the decision standing in front of it — and that is now a shape rather than an incident.
    #
    # **14 -> 13 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, one name
    # retired and none declared, so the pair reads `-1, -1` and the widening above lasted
    # exactly one landing. `ImageJ.quit` held `File > Quit` from #305 and never a second
    # label, which is why the vocabulary and the queue move together here where they moved
    # apart one entry up.
    #
    # **13 -> 12 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, one name
    # retired and none declared, so the pair reads `-1, -1` a second consecutive time --
    # and the name is `ij.macro.Interpreter`, **the biggest this vocabulary has lost**.
    # `ij/macro/` is 15,000 lines, `ij1/functions.py` answers 67 of the language's ~380
    # built-ins, and the entry went with four fifths of the interpreter unbuilt. What
    # retires an entry is its last label running, which has nothing to do with how much of
    # the mechanism exists -- and this landing is the widest gap between those two facts the
    # vocabulary has recorded.
    #
    # **12 -> 11 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, one name
    # retired and none declared, so the pair reads `-1, -1` a **third** consecutive time --
    # the longest run this ledger has. The name is `an ImageIO encoder`, the last entry this
    # vocabulary held whose subject was a *package* rather than a class or a ruling, and the
    # pair of rows it was invented for at #526 are now two built modules sharing no code.
    #
    # **11 -> 10 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, one name
    # retired and none declared, so the pair reads `-1, -1` a **fourth** consecutive time.
    # The name is `ij.gui.TextRoi.drawText`, which #629 coined seven issue numbers earlier
    # and which held `Calibration Bar...` and nothing else for its whole life -- so it is
    # `ImageJ.quit`'s shape and not `ij.macro.Interpreter`'s. What it adds to the three
    # entries above is the one thing none of them records: the mechanism was real, absent,
    # buildable and correctly named, **and it was not the only thing in the way**. The row
    # also needed a thirteen-pixel correction in `calibration_bar.add_text`, where
    # `CalibrationBar.java:371`'s `y` had been read as a top edge and is a baseline. A
    # vocabulary of mechanisms has no entry for a defect in this port's own transcription of
    # the caller that builds the mechanism's argument, and nothing here asks for one.
    #
    # **10 -> 9 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, one name retired
    # and none declared, so the pair reads `-1, -1` a **fifth** consecutive time and the run
    # is now the longest this ledger has by two. The name is `AVI_Reader's RIFF demuxer`,
    # which held `AVI...` and nothing else, so it is `ImageJ.quit`'s and
    # `ij.gui.TextRoi.drawText`'s shape rather than `ij.macro.Interpreter`'s.
    #
    # **What it adds is a third relation between an entry leaving and its mechanism being
    # built, and this vocabulary now has all three.** `ij.macro.Interpreter` left with four
    # fifths of the mechanism unbuilt; `ij.gui.TextRoi.drawText` left with the mechanism
    # built and something else in the way; this one leaves with the mechanism **mostly**
    # built and the rest refusing by name -- `avi_reader.ARM_GAPS` is five arms, two of them
    # priced against measured rows and three with a stated reason there is no price. An
    # entry retires when its last label runs, and how much of the named mechanism exists at
    # that moment can be almost none, all of it, or most of it. None of the three is
    # derivable from this count, which is the whole reason the count is pinned next to a
    # ledger instead of standing alone.
    #
    # **9 -> 8 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, one name retired
    # and none declared, so the pair reads `-1, -1` a **sixth** consecutive time. The name
    # is `a preference write`, and the entry fourteen paragraphs up is where it arrived:
    # *"the second entry in this vocabulary whose subject is a ruling … and that is now a
    # shape rather than an incident."*
    #
    # **So this ledger now has both ends of that shape, and the second end is a fourth
    # relation.** The three relations above are all about how much of the named mechanism
    # exists when its last label runs — almost none, all of it, most of it. This entry's
    # mechanism was **fully built eighteen landings before the name was coined**:
    # `prefs.set` has been in the port since #30. There was never anything to build. What
    # retired it is [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 and
    # [ADR 0022](../docs/adr/0022-what-pyfiji-writes.md) — the project deciding to write a
    # file it had decided not to write — and a vocabulary of *mechanisms* has no column for
    # that, which is why the entry could sit here for eighteen tickets looking like the
    # others. One ruling-shaped entry is left, `a plugins directory PyFiji may write into`,
    # and ADR 0022 section 5 has already ruled *it* in; what is left there is the writing.
    #
    # **And a FIFTH relation, one landing later**, which is the fourth's mirror:
    # [#648](https://github.com/aseeber/PyFiji/issues/648) retires
    # `the JVM's own property table`, whose mechanism was **never built and never will be**
    # -- `JavaProperties.doFullDump` has no counterpart in this port, because #646's R1
    # gives PyFiji's dump a different table under a different heading. The fourth relation
    # is *fully built before the name existed*; this is *never built and the name retired
    # anyway*, and between them they bracket the whole axis. Both left through a ruling
    # ticket, so the sentence above about #649 being *the first* is now the first of two,
    # and a vocabulary of mechanisms still has no column for either.
    #
    # **And a SIXTH, at [#655](https://github.com/aseeber/PyFiji/issues/655)**, which is
    # the point between the two that bracket the axis: `Menus.uninstallPlugin` was absent
    # and buildable, the name was right about the method, and the row was held by
    # ADR 0007 section 7 until #646's R3 moved it. Built-and-unused, never-buildable,
    # absent-and-buildable -- three relations between a retired name and the code under
    # it, all three retired through a ruling ticket, and this vocabulary reads all three
    # the same way.
    #
    # **And a SEVENTH, at [#647](https://github.com/aseeber/PyFiji/issues/647)**, which is
    # the control the six above it lack: `ij.measure.ResultsTable.sort` was absent,
    # buildable, correctly sited and the whole of what its row was waiting on, and it was
    # retired by **writing the code** rather than through a ruling ticket. Three of the six
    # relations above bracket an axis about the *state of the code*; this seventh says the
    # axis the last four landings were actually moving along was *who decided* -- and now
    # that there is one point off it, the vocabulary can be seen reading both the same way
    # rather than only suspected of it.
    # **5 -> 4 with Batch 6 (B6-7)**: `ij.gui.RoiProperties` retired (`Overlay Options...`).
    # **4 -> 2 with Batch 22 (B22-1/B22-2)**: `a plugins directory PyFiji may write into` and `java.awt.print.PrinterJob` retired.
    # **2 -> 1 with Batch 23 (B23-1 / #650)**: `an overlay's label properties` retired.
    # **1 -> 0 with PR #660 (#652)**: `a non-image top-level window` retired (`Threads`).
    assert len(declared) == 0


# ===========================================================================
# 8. The census pins
# ===========================================================================

def test_the_port_barrier_census_moved_by_this_class_and_its_two_callers():
    """`tools/port_barrier.py`'s three constants, and the ledger above each says which way.

    Two modules arrive (`ij1/editor.py`, `ui/editor.py`) and three refusing definitions leave:
    `NewPlugin.create_table`, `NewPlugin.create_plugin` and `Compiler.edit`.
    `ij1/editor.refuse` is the one arriving raiser, so `REFUSING_DEFS` moves by **two**.

    **`WHOLE_BODY_REFUSALS` does not move at all, and the cancellation is exact**: the one
    departing whole-body refusal is `NewPlugin.create_table` — a docstring and a raise — and
    the one arriving is `editor.refuse`, which is the same shape. `create_plugin` and
    `Compiler.edit` both compute above their raise and were never in that subset. A pin that
    does not move is not evidence that nothing moved, which is #493's finding read here as a
    reason to name both sides rather than to leave the constant alone.
    """
    # **`MODULES` was 255 when this ticket landed and is 261 since
    # [#494](https://github.com/aseeber/PyFiji/issues/494) and
    # [#499](https://github.com/aseeber/PyFiji/issues/499)**, which added four writer modules
    # in `File ▸ Save As` and two window modules in `Image ▸ Color`. The other two constants
    # were unmoved across this ticket and #494 and **disagree across #499**, which is the one
    # thing the three literals together can say that none of them can alone: `REFUSING_DEFS`
    # holds at 295 because `color_picker._refuse` left as `WindowManager.get_frame`'s raise
    # arrived, and `WHOLE_BODY_REFUSALS` falls because only the departing one was a whole
    # body. The ledger is in `tools/port_barrier.py` and is not this test's to restate.
    # **262 since [#500](https://github.com/aseeber/PyFiji/issues/500)**, which adds
    # `ij1/system_properties.py` — a ruling rather than a transcription, and the first
    # module in `src/pyfiji` to arrive with neither a `raise NotTranscribed` nor an ij1
    # source behind it. Both refusal pins stayed where they were on that landing, which
    # had not happened before: see that ledger's own entry.
    # **262/292/94 since [#509](https://github.com/aseeber/PyFiji/issues/509)**, and it is
    # the first entry where both refusal pins fall while `MODULES` holds. Eleven call sites
    # stopped refusing and the two numbers moved by 3 and 3, because five of the eleven
    # declined by *calling* a helper rather than raising and three sat in `def`s that kept
    # other raises -- which is exactly the blind spot the #327 ledger entry predicted, seen
    # for the first time from the paying side. `tools/port_barrier.py` has the arithmetic.
    # **265/295/95 since [#510](https://github.com/aseeber/PyFiji/issues/510)**, and it is
    # the complement of the entry above: `MODULES` moves for the first time in four
    # landings, by **three**, because what was paid is three ij1 *classes* —
    # `ij.io.ImageReader`, `ij.io.FileOpener` and `ij.io.ImportDialog`. The two refusal pins
    # move by three as well and the three are not the same three: four refusing `def`s
    # arrive in the new files and one leaves (`raw._refuse`, whose row runs). **A landing
    # that makes two rows run while adding refusing `def`s is not a contradiction** — the
    # ten uncompressed readers that ran the row are what make the six compressed ones worth
    # naming — and that ledger entry is the clearest case this pair has.
    # **[#517](https://github.com/aseeber/PyFiji/issues/517) is the complement again and in
    # its simplest form**: `MODULES` unmoved because no file arrived, and both refusal pins
    # down by exactly one, on the one `def` that stopped refusing (`FileSaver.save`). What the
    # pair cannot see is the five new `def`s that raise nothing and the two more that
    # *delegate* to a refusal -- a pass-through door is invisible to a predicate that reads
    # bodies for `raise`, which `port_barrier`'s own ledger now names.
    # **266/298/96 since [#519](https://github.com/aseeber/PyFiji/issues/519)**, and it is the
    # first entry where **all three rise while rows start running**. One file arrives
    # (`ij1/image_roi.py`) and it brings four refusing `def`s, two of them whole bodies —
    # `draw` and `get_serialized_image`, which are Java2D and `FileSaver.serialize` — while
    # three labels leave the queue. The two that are *not* whole bodies are the interesting
    # half: both are ij1's own guards transcribed with their bodies named, and on every path
    # either measured row takes **neither guard is true**. So `+4 refusing defs` does not mean
    # four more things a row can hit, and nothing in these three numbers could say so.
    # **266 -> 267 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and the file
    # that moved it is not under `ij1/` at all: `src/pyfiji/raster_painter.py`, the third
    # implementation of `pyfiji.painter.Painter`. Four consecutive tickets could not move
    # this pin by adding methods, classes or module functions; the first one that added an
    # **adapter** moved it on the first try. So the blind spot those four entries record is
    # about the *kind* of file a landing needs, which is decided by where the seam is.
    # **267 -> 268 with [#536](https://github.com/aseeber/PyFiji/issues/536)** and the plainest
    # move this pin has had: one `ij1/` file for one ij1 file,
    # `non_blocking_generic_dialog.py` for `ij/gui/NonBlockingGenericDialog.java`. What makes
    # it worth an entry is the pair below, which **both hold** — the new module's six `def`s
    # raise nothing, so a file can arrive here and be invisible to the other two pins. Every
    # earlier arrival in this ledger brought at least one raiser with it.
    # **268 -> 269 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, and it is the
    # second `ui/` file to move this pin after #526's adapter: `src/pyfiji/ui/roi_manager.py`,
    # the frame for a model that lives in `ij1/`. The entry above is one ij1 file for one ij1
    # file; this one is **one ij1 file for two PyFiji files**, because `RoiManager extends
    # PlugInFrame` and ADR 0009 forbids `ij1/` to import Qt. So the pin's blind spot has a
    # mirror: a landing can add no file at all (four entries above) and a landing can add two
    # for one class, and neither is visible in a count that reads *modules*.
    # **269 -> 271 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, two files for
    # two rows, and it is the first entry here where this pin moves and the other two do not
    # move at all. Both arrivals are `ui/`, which is ADR 0009 rather than a choice: `ij1/` may
    # not import Qt, so each `PlugInFrame`/`PlugInDialog` subclass body is one object in ij1
    # and two files here. See `port_barrier.MODULES`' own ledger for why the two refusal pins
    # held, and for the defect that finding cost.
    # **271 holds with [#538](https://github.com/aseeber/PyFiji/issues/538)**, a landing that
    # put four registries, eleven firing sites and **twenty-three new `def`s** into six
    # existing files and added none. That is the blind spot reached from a seventh direction
    # and the one that prices it at its widest: a mechanism can be paid in full, across four
    # ij1 classes, without this pin moving at all — because where a transcription goes is
    # decided by where ij1 keeps the state, and ij1 keeps each registry in the class that
    # owns it. The entry directly above (#539) is one method in one file and reads the same
    # zero; 3,941 defs became 3,963 and this number did not move.
    # **271 -> 272 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, and it is the
    # entry above's exact complement: one new file, `src/pyfiji/ij1/shape_roi.py`, for a class
    # ij1 has 1,212 lines of, against #538's four registries across four ij1 classes that
    # moved this pin by nothing. The pin reads `+1` for a 338-line module and `+1` for #541's
    # four-statement constructor and `0` for both of those, so the blind spot has been priced
    # from eight directions now and the reading is the same every time: this number counts
    # **files**, and where a transcription goes is decided by where ij1 keeps the state.
    # **272 -> 273 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, and the ninth
    # direction is the one the eight before it had no case of: the new file is not an ij1
    # class at all. `src/pyfiji/ij1/zip_output_stream.py` stands in for a **JDK** type, the
    # way `ij1/awt_image.py` does, so this pin counts a file whose name no walk of ij1's
    # classes would ever produce — which is the same blind spot read from the subject's side
    # rather than the transcription's.
    # **273 -> 274 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and it is
    # the **first repeat** in this ledger: `src/pyfiji/ui/sync_windows.py` arrives by #537's
    # route exactly — one ij1 class, two PyFiji files, the `ij1/` half already present as a
    # refusal module — which #535 then did twice over on one commit. Nine entries above argue
    # about *where* a transcription goes and each found a direction the one before it did not
    # have; this one finds none, and that is the entry. The blind spot is priced: a landing
    # adds a file here when ADR 0009 forbids `ij1/` to hold what it builds, and otherwise it
    # does not, whatever the size of the class.
    # **Flat at 274 across [#556](https://github.com/aseeber/PyFiji/issues/556)**, the
    # **tenth** direction and the second measurement of #538's: a landing that builds two
    # mechanisms, makes two rows run and adds three `def`s touches five files and every one
    # of them already existed. #538's was 23 new defs in six existing files; this is three in
    # three. Two entries now say the same thing from the same side, which is what the entry
    # above said the blind spot needed -- the number counts files and is blind to everything
    # else about a landing's size.
    # **274 -> 275 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, by #547's
    # route for the **third** time: ADR 0009 forbids `ij1/` to import Qt, so a
    # `PlugInDialog` subclass body is one object in ij1 and two files here and the `ij1/`
    # half already existed as a refusal module. Eleven entries in, the blind spot has
    # stopped producing new directions — and this landing is the sharpest reading of the
    # entry above, because it is the largest build the ledger has seen (three rows, 56 new
    # `def`s) and it moves this number by the same one a one-row window did.
    # **275 -> 276 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, by the same
    # route a **fourth** time and now with a control: this landing is a *one*-row window where
    # #554's was three, and the number moves by the same one. Read with the entry above --
    # three rows and 56 defs, then one row and 85 -- the pin counts neither rows nor defs but
    # **files**, and ADR 0009 is what decides how many files a window costs.
    # **276 -> 278 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, the same
    # route a **fifth** time and its first `+2`: one ij1 class, two PyFiji files, because
    # ADR 0009 forbids `ij1/` to name a Qt class — and a chooser is a window like the four
    # before it even though no row of it is a window row. Read with the two entries above
    # (three rows / 56 defs, one row / 85 defs, and now two rows / two files), the pin counts
    # **files** and nothing else, and what decides the file count is the ADR.
    # **278 -> 281 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, the same
    # route a **sixth** time and its first `+3`: two ij1 classes and one window, which is
    # `ij1/histogram_plot.py`, `ij1/histogram_window.py` and `ui/histogram_window.py`. The
    # rule the five entries above derived holds exactly — one file per ij1 class plus one
    # more for the Qt half of the one that is a window, ADR 0009 deciding the split — and
    # the control it has now that it did not have at #561 is a commit where **only one of
    # the two classes is a window**: `HistogramPlot` is an `ImagePlus` subclass and costs
    # one file, `HistogramWindow` is a frame and costs two.
    #
    # **281 -> 283 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, the same route
    # a **seventh** time and the first where **neither file is a window and only one of them
    # is ij1's**. `ij1/png_writer.py` is `ij.plugin.PNG_Writer`; `ij1/png_image_writer.py` is
    # `com.sun.imageio.plugins.png`, a JDK stand-in, which `zip_output_stream` established has
    # no ij1 class and no row behind it. So the six entries above all read *one ij1 class, two
    # PyFiji files, because an ADR forbids the second half to the first file*, and this one
    # reads *one ij1 class and one thing that is not ij1 at all*. The pin still counts files;
    # what decides the count here is not an ADR but the fact that ij1's writer is five
    # one-line calls into somebody else's encoder.
    #
    # **283 -> 284 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, the same route
    # an **eighth** time and the first where the arriving file is a *drawing* class rather
    # than a window or a writer. `ij1/plot.py` is `ij.gui.Plot` — one ij1 class, one PyFiji
    # file, which is the shape none of the seven entries above has: those are all *one class,
    # two files* (an ADR forbidding the second half to the first) or *one class and something
    # that is not ij1*. The count is the same +1 either way, which is the pin being blind to
    # the thing that distinguishes eight landings from each other.
    # **284 -> 295 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, which is
    # the **largest arrival this pin has recorded** and the first where the arriving files
    # are a *package* rather than a class: `ij/macro/` is six ij1 classes
    # (`macro_constants`, `tokenizer`, `symbol`, `program`, `variable`, `interpreter`,
    # `functions`, with `MacroException` and `ReturnException` sharing one file), plus two
    # things that are not ij1 at all -- `java_stream_tokenizer` and `java_math` -- and one
    # from `ij/gui/` (`multi_line_label`) that the row needed and the mechanism did not.
    #
    # So the eight entries above are each *one class, one or two files*, and this is eleven
    # files for one **queue entry**. The pin counts files and the queue counts labels, and
    # this landing is the widest those two readings have ever been apart.
    # **295 -> 296 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, the same route a **tenth** time, and the arriving
    # file is the first that is a *storage* class: `ij1/virtual_stack.py` is
    # `ij.VirtualStack`, one ij1 class, one PyFiji file. It is also the first arrival that
    # is deliberately **partial** -- the names half is refused by name inside it -- which no
    # entry above has been, and the pin reads the same +1 it reads for a class transcribed
    # whole. `ij.io.TiffDecoder`, the ticket's *other* mechanism, contributes **zero** to
    # this count on purpose: it is one function in `ij1/opener.py`, because a
    # `tiff_decoder.py` would credit that class to this port in every claim in the tree.
    # **296 -> 297 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, and the
    # arriving file is in `ui/` rather than `ij1/`: `ui/fitter.py` is the Qt half of
    # `ij.plugin.frame.Fitter`, whose `ij1/` half has existed since #329 as a refusal. So
    # this pin counts *modules that parse* and not *ij1 classes transcribed*, which every
    # entry above happened not to separate — a landing can add a file here and move
    # `claim_audit.transcribed_classes` by nothing at all.
    # 297 -> 298 with #597, for `src/pyfiji/ui/recorder.py`.
    # **299 -> 301 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, two at
    # once and both in `ij1/`: `gif_writer.py` and `median_cut.py`. It is the first
    # arrival of a pair where the second file exists because the *first* one calls it --
    # `GifWriter.java:91` is `new ImageConverter(tmp).convertRGBtoIndexedColor(256)` --
    # rather than because the ticket named two mechanisms. The queue moved by one label.
    # **301 -> 303 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, two at once
    # and **one in each layer**: `ij1/awt_listener.py` and `ui/awt_events.py`. It is the
    # first pair here that straddles the boundary the pin's own note above is about, and
    # the pair exists because the subject does: `java.awt.Component`'s registries are
    # toolkit-free and belong in `ij1/`, and the conversion from a `QMouseEvent` to the
    # record they dispatch cannot be. Neither file transcribes an ij1 class, so
    # `claim_audit.transcribed_classes` moves by nothing — which is the exact case the
    # `ui/fitter.py` entry above predicted and the first where it is true of *both* files.
    #
    # **303 -> 304 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, one module
    # and it is in `ij1/`: `ij1/macro_tool_runner.py`, 36 lines of ij1 and four
    # `if (installer!=null)` guards. Unlike the pair above it **does** transcribe an ij1
    # class, so `claim_audit.transcribed_classes` moves by one — and the landing's other
    # 280 lines went into `ij1/toolbar.py`, an existing module, so the count that reports
    # where transcription grows moved by one on the smallest file of the two.
    #
    # **304 -> 306 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, two at once
    # and **one in each layer** — `ij1/yes_no_cancel_dialog.py` and
    # `ui/yes_no_cancel_dialog.py` — which is #614's shape with the one difference that
    # entry said could not happen to it: the `ij1/` half **does** transcribe an ij1 class,
    # so `claim_audit.transcribed_classes` moves by one where #614's pair moved it by
    # nothing. So the three pair-arrivals this pin has seen are now one of each kind: #606's
    # both inside `ij1/` because one file calls the other, #614's straddling the boundary
    # with no ij1 class on either side, and this one straddling it with a class on the ij1
    # side and a Qt widget on the other. The boundary the note above is about is the
    # toolkit, and a `java.awt.Dialog` is the one thing in ij1 that lands on both sides of
    # it at once.
    #
    # **306 -> 308 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, two at once
    # and **both in `ij1/`** — `ij1/threshold_to_selection.py` and `ij1/selection.py` — which
    # is #606's shape (one file calls the other) and the first pair since it to put nothing
    # in `ui/` at all. The reason is worth the line because it is a property of the subject
    # and not of the ticket: the landing's product is a **selection**, which has no widget,
    # so there was nothing for a `ui/` half to be. Four pair-arrivals now, and the four
    # causes are distinct: both-in-`ij1` because one calls the other (#606), straddling with
    # no ij1 class either side (#614), straddling with a class on one side and a widget on
    # the other (#620), and both-in-`ij1` because the thing built draws nothing (this).
    #
    # **308 -> 309 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, one module
    # and it is in `ij1/`: `ij1/text.py`, `ij.plugin.Text`'s 120 lines plus the two
    # `ij.plugin.Colors` statics only that class reads. **No `ui/` half, and the absence is
    # the ticket's whole finding**: the `Fonts` window is a `GUI.newNonBlockingDialog`, so
    # `ui/generic_dialog.py` already renders it and there was nothing left for a second file
    # to be. The entry above records a landing with no `ui/` half because its product draws
    # nothing; this one has none because its product was already drawable — and the queue
    # had the row filed under *a non-image top-level window* for 87 tickets on exactly that
    # misreading.
    #
    # **309 -> 311 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, two
    # modules for one row -- `ij1/lut_window.py` and `ui/lut_window.py` -- and the pair
    # is the entry above's shape with both halves present, which this ledger had not had
    # since the two entries that each have one. `LutWindow` is an `ImageWindow` subclass
    # with a button panel, so there is arithmetic for `ij1/` and a widget for `ui/`, and
    # ADR 0002 puts them in two files.
    #
    # The ledger's own point survives: what moved this pin is where the *class* lives and
    # not what the row cost. The row cost a 323 KB table of glyph coverage measured under
    # `jjs`, which is in neither module and raises this number by nothing.
    #
    # **311 -> 312 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one module
    # for one row — `ui/control_panel.py` — and it is the entry above's shape with the
    # **other** half missing: this landing has no new `ij1/` module at all, because
    # `ij1/control_panel.py` has existed since #321 and what arrived in it is methods. So
    # the three readings this ledger now has are a landing with no `ui/` half, one with
    # both, and one with no `ij1/` half, and the ledger's own point survives all three:
    # the pin counts files, so the 350-line window raises it by one and the twenty-two
    # methods beside it raise it by nothing.
    #
    # **312 -> 313 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, one module
    # and it is the **smallest this count has ever gained**: `ij1/colors.py` transcribes
    # *one static of thirty*, the four statements of `Colors.toColor`. It exists because the
    # saturation it holds is written twice in `ij/plugin/Colors.java` and once more in
    # `Functions.setColor`, and three spellings of one rule is what `CONTEXT.md` says to
    # name rather than repeat. A fourth reading for this ledger: a module that is neither a
    # window's half nor a row's backing class, but a **shared rule** lifted out of three
    # callers. And the branch that carried this landing expected **two**; the other was
    # `ij1/selection.py`, which arrived on main with #621 while this ticket was open.
    #
    # **313 -> 315 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, two modules
    # for one row, and the split is a fifth reading for this ledger: `ij1/jpeg_writer.py` is
    # the row's backing class and `ij1/jpeg_image_writer.py` is a **JDK stand-in**, the third
    # after `zip_output_stream` and `png_image_writer`. The pair is also the first arrival
    # here that moves neither half of the barrier census, because one is module functions and
    # the other has no `.java` file to be credited against.
    # **315 -> 316 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one
    # module -- `ui/memory_monitor.py` -- and it is the first arrival here credited to a
    # `ui/` file alone, because the `ij1/` half of that row already existed as a refusal
    # module. A row can move this pin by one and add no new ij1 class at all.
    # **316 -> 317 with Batch 2 (2026-11-12, P6-P9)**: +1 module (`ij1/ellipse_fitter.py`).
    # **319 -> 330 with Batch 6 (2026-11-18, B6-6/B6-7/B6-8)**: +11 modules.
    # **330 -> 331 with Batch 11 (2026-11-22, B11-3)**: +1 module (`ij1/memory.py`).
    # **331 -> 338 with Batches 12-17 (checked at Batch 18 close)**: +5 in B12 (`pyfiji.ext` / `pyfiji.api`), +1 in B14, +1 in B17 (`ext/writers.py`), +0 in B18.
    # **338 -> 339 with Batch 19 (2026-11-24, B19)**: +1 module (`ext/batch.py` in B19-3).
    # **339 -> 340 with Batch 20 (2026-11-25, B20)**: +1 module (`ext/zarr_writer.py` in B20-3).
    # **340 -> 343 with Batch 22 (2026-11-27, B22)**: +3 modules (`ui/printer_qt.py`, `ext/samples.py`, `ext/reproducibility.py`).
    # **343 -> 346 with Batch 27 (2026-12-01, B27)**: +3 modules (`ij1/binary_interpolator.py`, `ij1/roi_interpolator.py`, `ij1/macro_builtins_roi_color.py`).
    # **346 -> 347 with Batch 28 (2026-12-01, B28)**: +1 module (`ij1/macro_builtins_ui_misc.py`).
    # **349 -> 350 with Batch 30 (2026-12-03, B30)**: +1 module (`ij1/color_space_converter.py`).
    # **350 -> 354 with Batch 35 (2026-12-05, B35)**: +4 modules (`ij1/sub_hyperstack_maker.py`, `ij1/html_dialog.py`, `ui/html_dialog.py`, `ij1/dicom_tools.py`).
    # **354 -> 357 with Batch 36 (2026-12-06, B36)**: +3 modules (`ui/color_thresholder.py`, `ui/lut_editor.py`, `ui/channel_arranger.py`).
    # Batch 2026-12-06 (B36): +3 modules (`ui/color_thresholder`, `ui/lut_editor`, `ui/channel_arranger`).
    # Batch 2026-12-06 (B37): +5 modules (`ui/plot_window`, `ij1/debugger`, `ij1/function_finder`, `ext/analysis3d`, `ext/registration`).
    # Batch 2026-12-07 (B40): 373 -> 378 (+5: `ext/optical_flow`, `ext/smlm`, `ext/profiling`, `ext/volumes`, `ext/denoise`).
    # Batch 2026-12-07 (B41): 378 -> 383 (+5: `ext/timeseries`, `ext/pathology`, `ext/morphometry`, `ext/classify`, `ext/fourier`).
    # Batch 2026-12-11 (fijera-bench W1): 383 -> 384 (+1: `bench_core`).
    # Batch 2026-12-10 (W6): 384 -> 385 (+1: `ext/doctor`).
    # Batch AM (`ui/theme`) + Batch AN (`ui/crash_log`): 385 -> 387.
    # Batch `batch/tiers-1-3`: 387 -> 393 (+6 cleanroom Layer-B modules: `ext/display`, `ext/annotations`, `ext/single_cell`, `ext/assay_qc`, `ext/optics`, `ext/plugin_scaffold`).
    # Batch `batch/wave1-improvements`: 393 -> 395 (+1 `ui/function_finder`, +1 `ext/bioimaging_plugins`).
    # Batch `batch/wave3-improvements`: 395 -> 397 (+1 `ext/spatialdata_bridge`, +1 `ext/napari_npe2`).
    # Batch `batch/boost-waves-1-4` (Wave 2C): 397 -> 398 (+1 `ext/_common`).
    # Branch `fix/linux-desktop-testing`: 398 -> 399 (+1 `ui/app_icon`).
    assert port_barrier.MODULES == 399
    # **298 -> 299 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, one def —
    # `overlay_commands.measure`'s `PointRoi.crop` arm — against **two** rows that started
    # running, because the other one (`NaN Background`) was a `MENU_GAPS` label answered by a
    # table lookup inside a `def` that keeps refusing for two other args. A row can leave the
    # mechanism queue and move this pin by zero.
    # **299 -> 300 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one def —
    # `image_plus.ImagePlus.paste`'s clicked arm — against one row that started running and
    # one module whose `MENU_GAPS` emptied. The refusal did not go anywhere, it moved
    # **inwards**: from in front of `Edit ▸ Paste` to inside the method the row now reaches,
    # where a `do_command` click still finds it. So this pin and the queue count disagree
    # about whether anything is missing, and both are right — one counts rows blocked and
    # the other counts refusals present.
    # **300 -> 299 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, one def —
    # `imagej_updater._refuse` — against one row that started running, and it is the **same
    # `def`** `WHOLE_BODY_REFUSALS` loses below. That is what a landing looks like when the
    # module's refusal was written as the one-raiser idiom: the class door and the row door
    # said one sentence through one function, so paying the row deletes the function rather
    # than narrowing it. The exact inverse of the entry above, where a landing *added* a
    # refusal because `clipboard`'s was inside a method that stayed.
    # **299 -> 297 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, two defs —
    # `text_file_reader._refuse` and `text_writer._refuse` — against two rows that started
    # running, and both are the entry above's shape doubled: each module wrote its refusal as
    # the one-raiser idiom, so each is the **same `def`** `WHOLE_BODY_REFUSALS` loses below.
    # Derived against the base tree rather than attributed (`left:` those two, `arrived: []`,
    # `flipped: []`), which is what makes *two rows, two defs* a reading instead of a guess —
    # the four entries above record landings where the two counts came apart in every other
    # combination.
    # **297 -> 300 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, which is the
    # largest single rise this pin has had on a ticket that made a row **run**, and the
    # arrivals are not a regression: `pyfiji/raster_painter.py` refuses the Java2D
    # primitives whose rasterisation that ticket measured as blended, `roi.draw_roi` refuses
    # the selection classes ij1 overrides `draw` for, and `overlay_commands.flatten` refuses
    # `flattenStack`. All of them are reachable only *inside* a row that now runs, which is
    # the state #527 called "a divergence paid correctly turns into unreachable state"
    # arriving as its opposite: a mechanism paid correctly turns into refusals a row can
    # reach on purpose, one per shape it was asked for.
    #
    # **And one def left in the same commit** — `clipboard.transfer_data`'s visible-overlay
    # arm, whose whole body was a refusal naming `ImagePlus.flatten` and which is now
    # `imp = imp.flatten()`. So the net is arithmetic over two opposite movements, and
    # counting raisers and counting blocked rows have visibly parted.
    # **300 holds with [#536](https://github.com/aseeber/PyFiji/issues/536)**, against a
    # mechanism retired by being built. Nothing left because the refusal that named it did
    # not go anywhere: `gui.new_non_blocking_dialog` still raises, on the one statement of
    # the arm it could not pay (`GUI.java:289`'s `gd.imp = imp`) rather than on the class.
    # Nothing arrived because the class the ticket built has no refusal in it. A mechanism
    # can leave `MECHANISM_NAMES` and move this pin by zero in both directions at once,
    # which is the #518 entry above with the causes swapped.
    # **300 -> 306 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the largest
    # single rise this pin has had, on the commit that makes **three** rows run. Six of the
    # seven arrivals are built methods of `ij1/roi_manager.RoiManager` naming the statement
    # each one cannot reach, and the seventh is `overlay_commands.to_roi_manager`'s. One def
    # left — `RoiManager.run`, the single-raise class door. So this is the #526 entry above
    # reaching its limit case: a 2,987-line class bought nine methods deep enough to answer
    # three rows, and every statement under those nine that is still absent had to find a
    # raise of its own. A refusal at the door is one def; a refusal *inside a transcription*
    # is one def per statement, and paying a large class converts the first into the second.
    # **306 holds with [#535](https://github.com/aseeber/PyFiji/issues/535)** across a landing
    # that makes two rows run, deletes two whole `NOT_TRANSCRIBED_SENTENCE`s and names five
    # new absences — the **first** time this pin has held while a mechanism was paid. Every
    # one of those five routes through `channels._refuse` or `frame_commands._refuse`, two
    # module-level raisers already inside the 306, and the two deleted class doors were calls
    # rather than raises and had never been in it. The entry above prices a 2,987-line class
    # at six arrivals; this one shows the same pin reading zero for two whole windows, so the
    # six was a measurement of that class's *idiom* at least as much as of its size.
    # **306 -> 305 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one def, and
    # it is the entry above's positive control. That one records the pin holding at 306
    # across five new absences because every one routed through a module-level `_refuse`;
    # this one pays a single absence that happened to be spelled as its own inline `raise`,
    # and the pin moves by exactly one. So the pin is a census of **spellings** — had
    # `roi_defaults_dialog` followed `profiler._refuse`'s one-raiser contract, paying
    # the identical mechanism would have moved it by zero.
    # **305 holds with [#538](https://github.com/aseeber/PyFiji/issues/538)**, one def out
    # and one in, **in the same file on the same commit**: `event_listener._refuse` goes
    # because the row runs, and `EventListener.event_occurred` arrives refusing one arm of
    # five on `IJ.getToolName`. Derived against a worktree of the base commit as `left:
    # [event_listener._refuse], arrived: [EventListener.event_occurred], flipped: []`. The
    # pair below it falls by one on the same two defs, which is the sharpest separation
    # these two pins have recorded — every earlier entry had at least one of them moving.
    #
    # Read with the entry directly above, this closes the set: a zero here means *nothing
    # added* (#536), or *routed through an existing raiser* (#535), or *one out and one in*
    # (this one), and the reading is not in the number. #539's `-1` is the only one of the
    # four that a reader could have taken at face value.
    # **305 -> 303 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, two defs out
    # and **none in**, derived against a worktree of the base commit. The two are
    # `grid._refuse` and `Rotator.draw_grid_lines`' raise -- the mechanism's two sites, one a
    # row and one a method of a different class whose refusal named the same absence -- and
    # nothing arrived because `ij1/shape_roi.py` contains no `raise` at all. The pair below
    # falls by the same two, which is #538's separation run the other way: there one def left
    # and one arrived so only the lower pin moved; here both move together, because a module
    # built to retire a mechanism name can be a module with no refusal in it. That is the
    # fourth way this pin can read, after the three the entries above close.
    # **303 -> 306 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, three defs in
    # and none out, on a landing that makes a row run — the largest arrival this pin has had
    # from a landing, and #548's entry above inverted in both directions at once. The three
    # are `FileSaver.save_as_zip`, whose whole body was a call into `_refuse_format` and is
    # now thirty statements with one `raise` on the virtual-stack arm, and
    # `ZipOutputStream.put_next_entry` and `._refuse_zip64`, which are the new module's two.
    # So this is the first new module in this ledger that brings refusals *with* it, where
    # #548's brought none — and the trade is the right way round: **one wide absence became
    # three narrow ones**, each naming a shape of input no reference in this tree grades,
    # where the one it replaced named a format the port could not write at all. The pair
    # below does **not** move, and that is the assertion that separates the two readings: not
    # one of the three arrivals is a whole body.
    # **306 -> 305 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, one def out
    # and none in, and it is the plainest reading this pin has had since #538 closed the
    # set of ways it can hold: `sync_windows.SyncWindows.run` stopped being a `raise` and
    # became the three-arm door `frame_commands.Commands.run` is, and the new module
    # beside it — `ui/sync_windows.py` — contains no `raise NotTranscribed` at all, so
    # nothing arrives to offset the departure. That is what a `ui/` arrival looks like under
    # ADR 0009: the layer that may not hold a transcription has nothing to refuse, and
    # `frame_commands._refuse` is reached from `ui/frame_commands.py` by a **call**, which
    # this predicate reads bodies for `raise` and cannot see.
    # **305 -> 304 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, one def out
    # and nothing in, which is the **simplest shape this pin can take** and the sixth it has
    # taken. `rank_filters._refuse` is the def: the module's last `MENU_GAPS` entry moved to
    # `MENU_ROWS`, so the single raiser had nothing left to raise and the whole helper went.
    # Two rows started running on this commit and only one of them cost a def here, because
    # `Gamma...`'s refusal was a **table lookup** (`image_math.NOT_TRANSCRIBED`) inside a
    # `def` that keeps refusing for `macro` -- the #518 entry above, repeated on a different
    # class, and the reason these two pins and the queue count can disagree by one per
    # landing.
    #
    # **All three flat at [#553](https://github.com/aseeber/PyFiji/issues/553)**, on a
    # mechanism landing that makes a row run — and #493's rule is why that is written down
    # rather than left to the absence of an entry: *a pin that does not move is not evidence
    # that nothing moved*. Ten `def`s arrived and `MODULES` holds because all ten are in files
    # that already existed; `REFUSING_DEFS` holds because the one raise that left
    # (`ScaleDialog.run`'s whole-body `addPanel` refusal) and the one that arrived (the same
    # method's *Global* arm) are **the same `def`**, which is #538's "one out and one in"
    # route with the two in one body rather than in two files; and `WHOLE_BODY_REFUSALS`
    # holds because `ScaleDialog.run` computed above its raise before this ticket and
    # computes above a different one after it, so it was never in that subset. It is the
    # exact complement of the entry above: there a row ran and the def went, here a row ran
    # and the def stayed, and the difference is whether the module had a second thing left
    # to refuse.
    # **301 -> 300 with [#564](https://github.com/aseeber/PyFiji/issues/564), against
    # `WHOLE_BODY_REFUSALS` 80 -> 81** — the first landing in this ledger where the two move
    # in **opposite directions**, and the #562 entry below bounds it from the other side:
    # there they moved by different *amounts*, here by different *signs*, so the pair has now
    # shown every relationship two counts of the same tree can have.
    #
    # Enumerated rather than subtracted. `particle_analyzer.ParticleAnalyzer.show_dialog` and
    # `.run` were two raisers and are two transcriptions, so they leave this pin (-2); and
    # `particle_analyzer._refuse` arrives as a bare one (+1). It is -1 here and +1 below, and
    # the sign is the whole finding: this pin had two defs to lose where the one below had
    # none, because neither departing method was ever **only** a raise.
    #
    # **TEN NAMED ABSENCES ARRIVED AND THIS PIN COUNTED ONE**, which is the sharpest statement
    # it has of its own granularity. `ParticleAnalyzer.NOT_TRANSCRIBED` holds an entry per
    # checkbox and per `Show:` value, and every one of them is reached by `_refuse(key)` — a
    # **call** to a raiser, which a predicate that reads bodies for `raise` cannot see. So a
    # class that went from two refusals to one raiser and ten sentences reads here as a class
    # that got *less* refusing, and the three instruments that count three different things —
    # defs here, sentences in `claim_audit`'s residue, labels in
    # `command_survey.MECHANISM_NAMES` — disagree on a single commit for the first time.
    # **302 -> 306 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, four defs in
    # and none out, and every one of the four is the **edge of a measured table** rather than
    # a wall in front of a mechanism: `png_image_writer.encode` on a BufferedImage type outside
    # the five `PNG_Writer` constructs, `._palette_chunks` on a palette that is not 256 entries
    # or a transparent index out of band, `._filtered` on a bit depth that is not 8 or 16, and
    # `png_writer._palette` on a LUT a file gave the image. Second consecutive landing where
    # this pin rises because a measurement has a boundary — #563's two were the same category
    # — and it is the direction the pin keeps answering backwards: the commit that paid an
    # encoder reads here as four more refusals.
    # **306 -> 309 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, three defs in
    # and none out, **on the commit that paid the mechanism two of them belong to** — which
    # is the third consecutive landing where this pin rises for a boundary rather than for a
    # wall, and the first where the boundary is drawn by the *same class* that stopped being
    # a wall. `profiler.get_plot` stopped raising; `profile_plot.ProfilePlot.__init__` and
    # `.get_plot_size` started, naming `ij.gui.Line.getPixels` and `GUI.getMaxWindowBounds`,
    # and `plot.py` arrives with eight more named absences inside methods that otherwise run.
    # So a class that lands with its unbuilt arms **named** costs more `raise` sites than the
    # single door it replaced, and the pin answers a payment as an increase a third time.
    # **309 -> 312 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, three defs
    # against **384 named absences** -- the built-ins `ij.macro.Functions` has and this
    # slice does not. They cost one `raise` site between them, because
    # `functions._refuse(identifier, kind)` is a call that five dispatchers end in and each
    # covers a whole id band.
    #
    # Read against the entry above it, the pair settles something those three readings were
    # circling: #570 said *a class that lands with its unbuilt arms named costs more raise
    # sites than the door it replaced*, and that is true of a class whose arms are named
    # **where they are reached**. Route a band through one helper and four hundred absences
    # cost one. **`REFUSING_DEFS` measures the spelling and not the debt**, and the only
    # thing that makes it a ratchet is that the spelling is stable between landings.
    # **312 -> 311 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, and the net
    # of one hides a cancellation worth the line: two raises left (the row, and the replacing
    # arm inside `convert_hs_to_stack`) and one arrived
    # (`HyperStackConverter.reorder_virtual_stack`). So a landing that paid a mechanism and
    # transcribed eighty lines of a class shows here as a **single site**, and
    # `WHOLE_BODY_REFUSALS` holds at 85 exactly because the refusal that left and the one
    # that arrived are both whole-body.
    # **311 -> 310 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one def and
    # no cancellation at all: `stack_plotter._refuse`, a whole-body raiser that was the
    # row's door, deleted. `WHOLE_BODY_REFUSALS` falls with it, 84 -> 83.
    #
    # It is the smallest move this pin has had on a landing that made a row run, and the
    # cleanest statement of what the three entries above are circling. #570 paid a mechanism
    # and this pin **rose by three**; #578 named 384 absences and it rose by three; #580 paid
    # one and it fell by one over a four-way cancellation; here it falls by one over nothing.
    # Four landings, four different numbers, and the only thing common to them is how many
    # `raise` statements somebody typed. The row this one freed is graded by 671 reference
    # cells and the pin saw one of them.
    # **310 -> 317 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, the largest
    # rise this pin has had on a landing that made rows run, and the first where it rises
    # while `WHOLE_BODY_REFUSALS` **falls**. Seven `def`s gained a `raise` and every one of
    # them is a transcription with a refusal on a branch — `Functions.get_lut` and
    # `set_lut`'s composite arms, `is_`'s caps-lock arm, `do_stack`'s twenty-four absent
    # members, `get_array`'s `Table` arm, `do_property`'s `setList` and
    # `Macro_Runner.run_macro_file`'s three script suffixes — while `Macro_Runner.run`
    # stopped being a bare `raise` and left the narrow pin.
    #
    # So the five entries above are completed: this pair has now moved together up, together
    # down, one-while-the-other-is-flat in both directions, and now **apart**. What the
    # fourth says is the same thing the other three do from a new angle — `REFUSING_DEFS`
    # counts raises and this one counts doors, and a built-in library is all raises and no
    # doors.
    #
    # **317 -> 316 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, one def and
    # again no cancellation — but this one is *not* whole-body, which is what separates it
    # from #579's and is why `WHOLE_BODY_REFUSALS` stays at 83. What was deleted is
    # `about_box.run`'s last statement: a `raise` naming the three statements of
    # `AboutBox.java:64-66`, at the end of a function that ran thirteen others. So a fifth
    # landing gives a fifth number, and this one adds the distinction the other four did not
    # need: a `raise` can be a module's **door** or its **tail**, this pin counts both, and
    # only the door moves the whole-body one.
    #
    # **316 -> 319 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, +3 over an
    # arrival of four and a departure of one, and it is #586's reading one slice further
    # along: a landing that **built ten built-ins** raises this pin, because every built-in
    # brings the members it does not have with it. The three arriving sites are
    # `Functions._refuse_option` (the twenty-seven declined `setOption` arms behind one
    # helper), `Functions.do_dialog`'s two and `do_table`'s one; the departing one is
    # `analyzer._save_stack_position`'s `_refuse("update")`, paid by building
    # `ResultsTable.update`. `WHOLE_BODY_REFUSALS` moves 81 -> 82 because only
    # `_refuse_option` is a door and the other three are branches, which is the
    # door/tail distinction above read in the arriving direction for the first time.
    # 319 -> 322 with #597: four arriving `raise` sites against one departing.
    # **322 -> 324 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, +2 over an
    # arrival of three and a departure of one, and it is the door/tail distinction with
    # **all four instances on the tail side** for the first time: the three arriving are
    # branches of methods that run other statements first (the `getLutUpdateMode` test, the
    # `imp==null` arm and the composite arm of the window's own drawing) and the departing
    # one is `distribution.run_table`'s, which ran thirty-eight statements above itself. So
    # `WHOLE_BODY_REFUSALS` holds at 82 without a cancellation — nothing on either side was
    # a door. 324 -> 326 with #599, over `ScreenGrabber.capture_screen`'s two seams, while
    # `WHOLE_BODY_REFUSALS` fell 82 -> 81 — the door/tail distinction a fourth time.
    #
    # **326 -> 330 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, +4 over an
    # arrival of four and a departure of **none**, and it is #596's reading at the largest
    # scale this pin has seen: a landing that built **fifteen** built-ins raises it, because
    # every built-in brings the members it does not have with it. The four arriving are
    # `Functions.do_file` (29 `File` members in two blocks either side of ij1's
    # `new File(getStringArg())` fold), `Functions.print_` (the two arms that are not the
    # Log), `Functions.show_status` (the `!` prefix, which wants `IJ.protectStatusBar`) and
    # `IJ.open_as_string` (the empty-path chooser nothing reaches). `WHOLE_BODY_REFUSALS`
    # holds at **81** over eight `raise` sites and **zero** doors, which is the widest this
    # pair has ever been apart in one landing — four defs, none of them a door, every one a
    # complete transcription with a named arm refused in place.
    # **330 -> 332 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, and
    # `WHOLE_BODY_REFUSALS` 81 -> **82** — so the pair that was *widest apart* one landing
    # ago moves together on the next, over four doors changing hands at once: two raisers
    # arrive as doors, `BatchProcessor.add_buttons` stops being one, and `open` and
    # `run_test` arrive refusing *without* being doors because each has transcribed
    # statements above its refusal. Net +1 on a column that measures how much of this
    # port is an address rather than a transcription.
    # **332 -> 335 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, with
    # `WHOLE_BODY_REFUSALS` **flat at 82** — the #604 shape again and the second-widest
    # this pair has been apart: five arriving raisers, seven `raise` sites, **zero**
    # doors. Two leave (`FileSaver.save_as_gif` and
    # `ImageConverter.convert_rgb_to_indexed_color`, both the last statement of a method
    # that now runs) and five arrive, every one of the five a complete transcription
    # with a named arm refused in place.
    # **335 -> 334 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, with
    # `WHOLE_BODY_REFUSALS` **flat at 81**: one raiser left and none arrived, and the one
    # that left (`Ij.select_window`'s timeout arm) was a **branch** refusal rather than a
    # door. So the pair moves by one and zero — the exact inverse of
    # [#614](https://github.com/aseeber/PyFiji/issues/614), where a whole-body door left and
    # a branch refusal arrived, holding the total still and moving the doors. The two
    # landings read together are the cleanest statement of what separates these counts: the
    # total is `raise` **sites** and the doors are **methods whose whole body is one**.
    # **334 -> 339 with [#615](https://github.com/aseeber/PyFiji/issues/615)**: six raisers
    # arrived and one left. The six are `toolbar.add_tool`'s strip-growth arm,
    # `toolbar.set_tool`'s `setTool2`, `toolbar.add_macro_tool`'s two (`installBuiltinTool`
    # and `setPrefs`) and `MacroInstaller.run_macro_tool`/`run_menu_tool`; the one that
    # left is `Macro_Runner.run`'s `Tool.ijm` arm, which stopped naming a mechanism because
    # the mechanism landed. **Four of the six are in a module this pin can see and the
    # census cannot** -- `ij1/toolbar.py` holds free functions, not a class named after
    # `ij.gui.Toolbar` -- so this count moves by five where the barrier census moves by
    # zero over the same code, which is the widest those two have been apart.
    # **339 -> 335 with [#620](https://github.com/aseeber/PyFiji/issues/620)**: four raisers
    # left and **none arrived**, which is the first one-way move this count has had. The four
    # are `next_image_opener._refuse`, `Histogram.setup_dialog`'s box, `IJ.setup_dialog`'s box
    # and `RoiManager.delete`'s -- one door and three branch refusals, so
    # `WHOLE_BODY_REFUSALS` falls by one. And the class that arrived raises too: its
    # constructor raises a `RuntimeError` naming an uninstalled seam, which neither count
    # sees, because a seam nobody installed is not a statement of ij1 nobody transcribed.
    # That is `generic_dialog.show_dialog`'s arrangement exactly and is the distinction
    # these two numbers exist to draw.
    # **335 -> 342 with [#621](https://github.com/aseeber/PyFiji/issues/621)**: seven raisers
    # arrived and none left, which is #620's one-way move in the other direction one landing
    # later. The seven are `selection._refuse` (the one door), `Selection.run`'s nineteen-of-
    # twenty-one branch, `threshold_to_selection._values`' packed-processor branch, and four
    # branches of `ij1/shape_roi.py`'s parser (`parse_path`, `create_roi`,
    # `get_float_polygon`, `get_mask`). **Four of the seven are in a module the census cannot
    # see** -- `shape_roi` is free functions over `roi.Roi` by ADR 0007 section 6's ruling,
    # not a class named after `ij.gui.ShapeRoi` -- which is the #615 entry above repeated
    # with a different cause, and the third distinct cause for the same blind spot.
    # So this count moves by seven where the barrier census moves by four over the same
    # code, and their intersection is one def.
    #
    # **342 -> 343 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, one def --
    # and it is a def that was **already refusing**, which this ledger has not had.
    # `raster_painter.draw_string` raised twice before that landing and was in neither
    # count, because both raises were `raise _not_transcribed(...)` and the predicate
    # matches the exception spelled `NotTranscribed`; it now **draws text** and adds three
    # raises that are spelled it (no face set, an unmeasured size, a code point outside
    # the atlas). So the pin went **up** on the landing that made the method work.
    #
    # And `roi.draw_roi` gained a whole mechanism on the same commit and moved this number
    # by zero, because the count is of *defs*: it already had a reachable raise, so the
    # subtype fork that stopped it drawing a `TextRoi`'s box in silence is invisible here.
    # Two raises arrived, the count moved by one, and the one it moved for is not the one
    # that stopped a wrong answer.
    #
    # **343 -> 342 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one def —
    # `control_panel._refuse` — and it is the ordinary one-raiser departure #529's entry
    # above describes, arriving after two consecutive landings where this pin did anything
    # but. Worth one line for the contrast: the two entries above are a pin that rose on the
    # landing that made a method work and a mechanism that arrived moving nothing, and this
    # is the shape they are exceptions to — a row lands, its one door goes, the number falls
    # by one. Measured per file against a `git archive HEAD` tree, not inferred.
    #
    # **342 -> 343 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, one def --
    # `window_manager._refuse_second_pass` -- and it moves **up** on a landing that made a
    # row run, which is the second time in three landings this pin has done that. The def
    # is `WindowManager.java:480-490`, an arm unreachable from every caller this port has,
    # and it is a `def` that is an address, so `WHOLE_BODY_REFUSALS` moves with it for once
    # (81 -> 82). **Where a refusal is placed decides which of the two counts sees it**: the
    # first draft of this landing left the raise at the end of `close_all_windows` and moved
    # only this one.
    #
    # **343 -> 353 with [#612](https://github.com/aseeber/PyFiji/issues/612)**: ten raisers
    # arrive and none leaves, and **nine of the ten are a branch of a method that works**.
    # `Functions.set_color`'s string arm and its triple arm run and only the one-argument
    # arm raises; `set_font` parses every style word and raises only on `"user"`;
    # `make_rectangle` parses five arguments and raises only on the rounded form;
    # `set_batch_mode` runs four of its five arms. The one door is `colors.get_color`.
    #
    # That ratio is the difference between this count and `WHOLE_BODY_REFUSALS`, which moves
    # by one over the same commit -- and it is what a **transcription** of a chain looks
    # like as against a declaration of one.
    #
    # **353 -> 355 with [#628](https://github.com/aseeber/PyFiji/issues/628)**: two raisers
    # arrive and none leaves, and **both are in the JDK stand-in rather than in the ij1
    # class**. `jpeg_image_writer.write` refuses a sampling the reference did not measure and
    # then encodes; `BufferedImage.__post_init__` refuses the types `JpegWriter.java:48` and
    # `:52` cannot produce. `ij1/jpeg_writer.py` -- the whole of `ij.plugin.JpegWriter`, seven
    # functions -- contributes **none**, which is the first module this port has added with
    # nothing left to refuse. So this count can rise on a landing where every line of ij1 is
    # built, because the refusals belong to the thing underneath ij1.
    #
    # **355 -> 354 with [#636](https://github.com/aseeber/PyFiji/issues/636)**: one raiser
    # arrives and **two** leave. In is `text_roi.draw_text`, sixty statements of
    # `TextRoi.drawText` with four branch refusals inside it, none on the arm a click takes;
    # out are `calibration_bar._refuse`, the ordinary one-raiser door the row was standing
    # behind, and `filler.Filler.setup`. The second of those is the one worth the line, and
    # no instrument here found it: that refusal was **wrong about its own premise**. It said
    # `TextRoi.getAngle()` was a question this port could not ask, and `Roi.angle` has been
    # a field since #378 -- what made it behave as unanswerable was `roi_decoder._text_roi`
    # dropping the blob's angle one layer down, so the sentence was false about the tree and
    # true about the tree's behaviour. The arm is three statements with no drawing in it and
    # is transcribed. A door that refuses on a premise this port has already satisfied is a
    # thing this pin counts and cannot see.
    #
    # **354 -> 352 with [#638](https://github.com/aseeber/PyFiji/issues/638)**: one raiser
    # arrives and **three** leave. In is `roi.get_mask`, which declines the rounded
    # rectangle; out are `benchmark._refuse` (the only whole-body one, which is why the two
    # pins fall by different amounts), `plugin_filter_runner.mask_of` and
    # `image_processor.roi_mask`. The last two are what this pin cannot see and the ledger
    # should: **they were refusing something another file in this repository had been
    # building for 324 issue numbers.** `tools/command_survey.py`'s `roi_string` answered the
    # polygon family, the oval and the composite, graded byte for byte against three
    # committed cells, while two transcriptions of the same ij1 method raised. This pin
    # counts raises in `src/pyfiji`; a tool is not in `src/pyfiji`; so *a refusal whose
    # answer exists in a tool* and *a refusal whose answer exists nowhere* are the same
    # number here, and two of the three departures were the first kind the whole time.
    #
    # **351 -> 349 with [#657](https://github.com/aseeber/PyFiji/issues/657)**: two
    # raisers leave and none arrives, and the two left for different reasons that this
    # pin cannot tell apart. `memory_monitor._refuse` went the ordinary way -- its row
    # runs. `raster_painter._bresenham`'s went because it was **measured**: it refused a
    # half-integer Bresenham step on #18's rule, five new specimens in
    # `flatten-reference.tsv` answered it, and the expression already under the raise
    # turned out to be the answer. So one departure is a transcription arriving and the
    # other is a guess becoming a measurement with **no line of behaviour changing**,
    # and this pin reads them as the same -2.
    #
    # **349 -> 348 with [#655](https://github.com/aseeber/PyFiji/issues/655)**: one raiser
    # leaves, `hotkeys._refuse`, and it is the plainest departure this pin records -- a
    # four-line address standing in for `Hotkeys.removeHotkey`, deleted by that method
    # being written. Read against the entry above, which is the interesting pair: there
    # two departures had two different causes and this pin called them one number; here
    # one departure has the only cause this pin was designed for.
    # **348 -> 351 with Batch 2 (2026-11-12, P6-P9)**: +3 refusing defs (`EllipseFitter.draw_ellipse`, `EllipseFitter.make_roi`, `Roi.get_pixels`).
    # **351 -> 352 with Batch 4 (2026-11-14, B4)**: +4 in `ij1/scale_bar.py` (`_draw_8bit_overlay`, `_draw_rgb_overlay`, `_text_roi_line_x`, `_validate_text_roi_for_atlas`), -3 retired in `ij1/image_converter.py` (`convert_to_hsb`, `convert_to_hsb32`, `convert_to_rgb_stack`).
    # **352 -> 355 with Batch 5 (2026-11-15, B5)**: net +3 refusing defs across B5 modules.
    # **355 -> 365 with Batch 6 (2026-11-18, B6)**: net +10 refusing defs across B6 modules.
    # **365 -> 366 with Batch 9 (2026-11-21, B9)**: +1 refusing def (`Ij._do_wand` in B9-1).
    # **366 -> 365 with Batch 10 (2026-11-21, B10)**: -1 refusing def (`wand_tool_options.py` `IJ.doWand` refusal retired in B10-3).
    # **365 -> 362 with Batch 11 (2026-11-22, B11)**: -3 refusing defs (`new_plugin._refuse`, `commands._refuse`, `toolbar.set_tool2`).
    # **362 -> 360 with Batches 12-17 (checked at Batch 18 close)**: -1 in B12, -1 in B17, +0 in B18.
    # **360 flat across Batches 18-21**: in B21, -1 (`avi_writer._refuse` retired in B21-2) cancelled +1 (`Functions.do_string` in B21-1).
    # **360 -> 357 with Batch 22 (2026-11-27, B22)**: net -3 refusing defs (`plugin_installer._refuse`, `printer._refuse`, and `PluginInstaller.install`).
    # **357 -> 356 with Batch 23 (2026-11-27, B23)**: net -1 refusing def (`Functions.do_string` in B23-2, -1 `overlay_labels._refuse` / +1 `Overlay.xor` in B23-1).
    # **356 -> 354 with Batch 24 (2026-11-27, B24)**: -2 (`Rotator.rotate_overlay`, `Transformer.rotate_overlay`).
    # **354 -> 353 with PR #660 (#652)**: -1 (`thread_lister._refuse` retired as `Threads` runs).
    # **353 -> 343 with Batch 25 (2026-11-27, B25)**: -10 refusing defs retired across B25-1..B25-3.
    # **343 -> 340 with Batch 26 (2026-12-01, B26)**: net -3 refusing defs retired across B26-1..B26-4.
    # **340 -> 344 with Batch 27 (2026-12-01, B27)**: net +4 refusing defs (`macro_builtins_roi_color.py` subcommand helpers).
    # **344 -> 341 with Batch 28 (2026-12-01, B28)**: net -3 refusing defs (`ZProjector`, `CurveFitter.get_plot`, `RoiManager.set_properties` vs `macro_builtins_ui_misc` / `macro_builtins_image_io`).
    # **330 -> 316 with Batch 30 (2026-12-03, B30)**: -14 net refusing defs (`CurveFitter`, `LineGraphAnalyzer`, `ImageConverter`/`StackConverter`, `macro_builtins_roi_color`).
    # **316 -> 295 with Batch 31 (2026-12-03, B31)**: -21 net refusing defs across FFT, calibration/stats, batch/`IJ.run`/3D filters/rotator/splitter, and ROI/Z-axis modules.
    # **295 -> 264 with Batch 32 (2026-12-03, B32)**: -31 net refusing defs across bicubic/`MaximumFinder`, `ImageCalculator`/`Projector`/`ImageMath`/`FileSaver`, `IJ`/`RoiManager`, and global-cal/`OverlayCommands`/`Roi`.
    # **264 -> 248 with Batch 33 (2026-12-04, B33)**: -16 net refusing defs across `ThresholdAdjuster`/`ContrastAdjuster`/`HistogramPlot`/`HistogramWindow`, `GelAnalyzer`/`Analyzer`/`ParticleAnalyzer`/`ProfilePlot`, `Recorder`/`Concatenator`, and `StackLabeler`/`SurfacePlotter`/`Functions`/`Clipboard`/`FolderOpener`.
    # **248 -> 212 with Batch 34 (2026-12-05, B34)**: -36 net refusing defs across `Filler`/`MontageMaker`/`ByteProcessor`/`FloatProcessor`, `Plot`/`Plot.*`/`HistogramWindow`, `Clipboard`/`Functions`/`Roi`/`RoiManager`/`Selection`/`ImagePlus`/`IJ`, and `FolderOpener`/`ListVirtualStack`/`Thresholder`/`HyperStackConverter`/`Animator`.
    # **212 -> 139 with Batch 35 (2026-12-05, B35)**: -73 net refusing defs across `B35-1`..`B35-4` (preserving `#18` font/glyph, ADR 0017 `get_group_color`, ADR 0020 `javascript`, `9.35` TIFF JPEG, and `RoiManager` popup refusals).
    # **139 -> 99 with Batch 36 (2026-12-06, B36)**: -40 net refusing defs across `B36-1`..`B36-8` (preserving `#18` font/glyph, ADR 0001 `gui.scale`, ADR 0017 `get_group_color`, and `avi2index`/`oversized` refusals).
    # Batch 2026-12-06 (B37): 99 -> 90 (-9 net refusing defs across B37-1..B37-8).
    # Batch 2026-12-09 (W1-W3): 90 -> 87 (-3 net refusing defs across waves 0-3).
    # Batch 2026-12-13 (travel-05-06..07-08, Waves 5-8): 87 -> 84 (-1 TIFF UTF-16 in 6.3, -1 FileInfoVirtualStack in 7.3, -1 avi_reader._refuse in 7.4).
    # Batch 2026-12-13 (travel-09-10, Waves 9-10): 84 -> 83 (-1 short indexed PNG palette in 9.3).
    # Batch 2026-12-14 (next-17-18, Wave 17): 83 -> 81 (-2 ZipOutputStream zip64 & method refusals in 17.4).
    # Batch 2026-12-17 (next-82-85, Waves 82-85): 81 -> 75 (-6 IJ1-oracle-verified branch refusals in Commands, OverlayCommands, Selection, Clipboard, plugin_filter_runner._reset_outside_mask, RankFilters).
    # Batch 2026-12-18 (batch/overnight-polish, Wave 112): 75 -> 72 (-3 branch refusals in BrowserLauncher.open_url, opener.open_temp_image, ScaleBar.draw_overlay_on_processor).
    # Batch 2026-12-19 (batch/daytime-finish, Wave 116): 72 -> 69 (-3 refusing defs: arrange_grid column-growth, SaveDialog._replace_file_dialog, Recorder.create_macro Java mode).
    # Batch 2026-12-27 (batch/retire-refusals): 69 -> 64 (-5 refusing defs: DirectoryChooser._get_directory_using_file_dialog, ThresholdToSelection._values COLOR_RGB, ColorProcessor.filter_ fallback, ImageWriter.write default arm, Opener.open_image UNKNOWN/CUSTOM).
    # Batch 2026-12-27 (batch/unattended-r1-r4): 64 -> 62 (-2 refusing defs: GaussianBlur.run L868 AttributeError per GaussianBlur.java:132-133, opener._file_type L665 OSError per TiffDecoder.java:439-440).
    # Batch 2026-12-29 (batch/boost-waves-1-4, Waves 3D & 4D): 62 -> 60 (-2 refusing defs: slanted RasterPainter.fill_polygon and wide-stroke miter RasterPainter.draw_polyline).
    assert port_barrier.REFUSING_DEFS == 60
    # **96 -> 95 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, one def —
    # `generic_dialog.GenericDialog.add_to_same_row`, built — while `REFUSING_DEFS` holds at
    # 299 because `roi_enlarger.RoiEnlarger.dialog_item_changed` arrives in the same commit
    # as a *branch* refusal. Two rows started running and the middle pin moved by zero, which
    # is the #518 entry above from the other side: there a row left the queue adding nothing,
    # here two rows left the queue and the port swapped one refusal for another.
    # **95 -> 94 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, and it is only
    # the **second** fall this pin has ever had (#302's `20 -> 19` was the first). `MODULES`
    # holds at 266 although the ticket added a whole new *class*, `imagej_updater.ImageJ_Updater`
    # — `executer.register` wants a factory it can call, so a module that registers a row has
    # to offer one — and it went into the file that already held the two functions. That is
    # this pin's blind spot reached from a third direction, after a new `def` that raises
    # nothing and a module-level door a `(class, method)` join cannot see.
    # **94 -> 92 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, the **third**
    # fall and the second in a row — two one-raiser `_refuse`s, the same two `REFUSING_DEFS`
    # loses above. Two consecutive tickets have now moved this pin down, where it had fallen
    # twice in its whole history before them, and both falls are the same idiom being paid:
    # a module whose class door and row door are one function loses the function.
    #
    # `MODULES` holds at 266 again, and this time against **no new file of any kind** — three
    # methods on two existing classes and three module functions in files that already parse.
    # That is the blind spot's fourth direction and the one that needs no argument: a landing
    # can add seven `def`s and move a file census by zero.
    # **92 holds with [#526](https://github.com/aseeber/PyFiji/issues/526)** against
    # `REFUSING_DEFS` 297 -> 301, and the four that arrive are all *partial* bodies:
    # `RasterPainter`'s five refusing primitives share one factory and three of them are one
    # statement each after a guard, `roi.draw_roi` raises inside a type fork it otherwise
    # draws through, and `overlay_commands.flatten` raises inside an arm it otherwise runs.
    # A built row that refuses **by shape** adds raisers without adding whole-body refusals,
    # which is the first time these two pins have been seen parting for that reason.
    # **92 holds with [#536](https://github.com/aseeber/PyFiji/issues/536)** for the entry
    # above's reason, and the pair is the ticket's whole barrier story: `MODULES` moves and
    # neither of these does. Read together they say a mechanism was paid without a raiser
    # moving — which no single one of the three could say, and which is this trio's own
    # argument for being three literals rather than one.
    # **92 holds with [#537](https://github.com/aseeber/PyFiji/issues/537)** against
    # `REFUSING_DEFS` 300 -> 306, and for a reason neither entry above has: one whole-body
    # refusal **left** and one **arrived**. `RoiManager.run` was the single-raise class door
    # #301 argued for, and `RoiManager._refuse_verb` is the one-raise `def` the thirty-one-arm
    # `runCommand` ladder looks its verbs up in. Same idiom, opposite purposes — a door closing
    # on a whole class, and twenty-two doors opening one per verb — and this pin cannot tell
    # the two apart, which is exactly what it is for and exactly its limit.
    # **92 holds with [#535](https://github.com/aseeber/PyFiji/issues/535)** against
    # `REFUSING_DEFS` *also* holding, which is the one combination this trio had never shown:
    # every entry above moves at least one of the three. It took a defect to learn what the
    # stillness meant — a `raise` spelled inline in `ui/channels.py` put both pins up by one
    # until it was routed through the module's declared raiser — so the pair held because of
    # a convention and not because nothing was added. A pin that is flat for a good reason and
    # a pin that is flat for a bad one read identically here.
    # **92 -> 91 with [#538](https://github.com/aseeber/PyFiji/issues/538)** against
    # `REFUSING_DEFS` **flat at 305**, which is the cleanest separation these two pins have
    # had: `event_listener._refuse` leaves (the third one-raiser `_refuse` paid out of
    # existence, after #529's and #528's two) and `EventListener.event_occurred` arrives in
    # the same file on the same commit, raising inside one arm of five. One def out, one def
    # in, and the only thing that moved is whether the body is *all* refusal — so a reader
    # of `REFUSING_DEFS` alone would have read this landing as touching no refusal at all.
    # The arriving arm is `IJ.getToolName`, which the row that now runs cannot reach: the
    # three `IJEventListener` ids with no publisher in this port are the two colours and the
    # tool, and the tool is the one whose *body* also needs something absent.
    # **91 -> 89 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, both pins
    # falling by the **same two** defs -- `grid._refuse` and `Rotator.draw_grid_lines`' raise,
    # the mechanism's two sites -- and nothing arriving at either. Read against the entry
    # above, the pair has now produced both of its clean readings on consecutive mechanism
    # landings: there one def out and one in moved only this pin, here two whole bodies out
    # and none in move both by two. What makes the second possible is that `ij1/shape_roi.py`
    # has no `raise` in it, which is the first new module in this ledger's history that does
    # not.
    # **88 -> 87 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, which is
    # #548's reading above at **one** def instead of two: `sync_windows.SyncWindows.run`
    # alone, and nothing arriving at either pin. What separates the two is where the defs
    # were — #548's were a module-level `_refuse` and a method of a different class, two
    # files and two mechanisms, and this is one method of the ticket's own class becoming a
    # transcription. The simplest form the pair can take, and the first time it has been
    # reached by a single def.
    # **87 -> 86 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, the same single
    # def `REFUSING_DEFS` loses above and the fourth time the two have fallen together by
    # one. `rank_filters._refuse` was a whole body -- a one-line raiser -- so this pin and
    # that one cannot come apart here, and the entry worth keeping is that a *table-lookup*
    # refusal like `image_math`'s moves neither: the sibling row that started running on this
    # same commit is invisible to both.
    # **86 -> 85 with [#555](https://github.com/aseeber/PyFiji/issues/555), WITH
    # `REFUSING_DEFS` FLAT AT 304** -- a shape this pair has not taken before, and the entry
    # above is what makes it readable: there the two fell together because the departing
    # refusal was a one-line raiser, and here the wide pin holds while the narrow one falls,
    # so what moved is *where* a raise sits in its body and not how many raises there are.
    # Enumerated: `ThresholdAdjuster.run` and `auto_thresholder.get_threshold` each stopped
    # being a bare `raise` and became a body with one in it (-2), and
    # `threshold_adjuster._refuse` arrived as a bare one (+1). All three still raise, which
    # is why the wide pin cannot see any of it.
    # **85 -> 80 with [#562](https://github.com/aseeber/PyFiji/issues/562), against
    # `REFUSING_DEFS` 304 -> 301** — the first landing in this ledger where the two move by
    # **different amounts**, -5 against -3, and the entry above is again what makes it
    # readable. #555 held one and moved the other; this moves both and by different sizes,
    # so the pair now bounds its own relationship in all four directions.
    #
    # Enumerated rather than subtracted. `convolver.{make_button_panel, save, open,
    # action_performed}` were four one-line raisers and are four transcriptions, so they
    # leave **both** (-4, -4). `calibrator.calibrate` arrives with two raises inside a body
    # that runs, so it joins the narrow pin only (+1). And
    # `generic_dialog.add_text_areas` stopped being a bare raise and became a body with one
    # guarded raise in it, so it leaves the wide pin and stays in the narrow one (-1, 0) —
    # which is #555's shape exactly, one method, pointed the other way.
    #
    # So the difference between the two deltas is **one method**, and it is the method the
    # whole ticket is named for.
    # **80 -> 81 with [#564](https://github.com/aseeber/PyFiji/issues/564), against
    # `REFUSING_DEFS` 301 -> 300** — this pin's first **rise** on a landing that makes a row
    # run, and the pair's first move in opposite directions. One def arrives,
    # `particle_analyzer._refuse`, and **nothing leaves**: the two methods the wide pin lost
    # (`ParticleAnalyzer.show_dialog` and `.run`) each computed above their raise before this
    # ticket, so neither was ever in this subset to be lost from it.
    #
    # Which finally makes the one-raiser idiom readable in both directions. #529 and #528
    # watched it **leave** both pins together when a module's last row was paid; here it
    # **arrives** in both while a row is paid, because the class kept ten absences a checkbox
    # each. So the idiom does not track whether a row runs — it tracks whether the module has
    # anything left to say no to, and those are different questions in a 1,244-line class.
    # **81 -> 83 with [#569](https://github.com/aseeber/PyFiji/issues/569), against
    # `REFUSING_DEFS` FLAT at 302** — the same idiom twice on one commit
    # (`histogram_plot._refuse` and `histogram_window._refuse`), and the first time the
    # wide pin has not moved at all while this one did. Ten named absences arrived with
    # those two modules and the wide pin counted **none** of them, because every one is
    # reached through `_refuse(key)`, a *call*; `Histogram.run` lost the one bare `raise`
    # it had, and the arithmetic lands back on 302.
    #
    # #564's entry above is the same blindness with the pair moving in opposite
    # directions; this is it with the pair moving in only one. Read together, the two say
    # what the trio measures: `REFUSING_DEFS` counts *places that raise*, this pin counts
    # *defs that are nothing but a raise*, and a module that routes ten sentences through
    # one helper is invisible to the first and worth exactly one to the second.
    # **83 -> 85 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, two of the three
    # `REFUSING_DEFS` gains — `profile_plot.get_plot_size`, whose whole body is
    # `_refuse("plot_size")`, and `plot_window.PlotWindow._refuse_buttons`, whose whole body
    # is the window's one sentence. The third, `ProfilePlot.__init__`, raises from inside a
    # constructor that otherwise runs, which is the asymmetry this pair of pins exists to
    # show: the wider one counts every raise and this one counts only the `def`s that are
    # an address and nothing else.
    # **85 -> 84 with [#581](https://github.com/aseeber/PyFiji/issues/581), against `REFUSING_DEFS` FLAT at 311** -- and the
    # arithmetic is a **four-way cancellation**, which neither pin has had before. Two
    # whole-body refusals were paid (`file_info_virtual_stack._refuse`, the row's door, and
    # `HyperStackConverter.reorder_virtual_stack`, built on the same commit); two arrived,
    # and only one of the two is whole-body (`VirtualStack.get_processor`) because the other
    # is a branch (`FileInfoVirtualStack.init`'s Bio-Formats arm). So the wide pin is flat
    # across a landing that paid two refusals and added three files, and this one falls by
    # one for a reason that is purely about **where the raise sits in the body**.
    #
    # Read against #569's entry above -- *a module that routes ten sentences through one
    # helper is invisible to the first and worth exactly one to the second* -- the pair now
    # has both of its degenerate cases on the record: a landing these pins over-count and a
    # landing they under-count to zero.
    #
    # **84 -> 83 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, and the two
    # pins move **together** for the first time in four landings: `stack_plotter._refuse` is
    # one whole-body raiser, it was the row's door, and deleting it costs each pin exactly
    # one. No cancellation, no split between whole-body and branch, nothing routed through a
    # helper.
    #
    # So the pair's third case is the trivial one, and it is worth recording precisely
    # because the two entries above are both degenerate. This is the shape these pins were
    # designed for — one door paid, one site gone — and it is also the landing where they
    # say least: the row behind that door is graded by 671 reference cells, and the two
    # numbers between them saw one `def`.
    # **83 -> 82 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, one door paid
    # again — `Macro_Runner.run`, whose whole body was the row's one sentence and is now a
    # four-arm transcription — and the entry worth keeping is what the *other* pin did on
    # the same commit: it rose by seven. That is the pair's fourth case and the only one in
    # which they disagree about the direction of a landing, which is what the paragraph
    # beside `REFUSING_DEFS` is about. A door is paid and a library's worth of branches
    # arrives; the narrow pin reads a step forward and the wide one reads seven steps back,
    # and both are true of the same seven hundred lines.
    # **82 -> 81 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, and the pair
    # above parts in the quietest way it can: `REFUSING_DEFS` is **flat** over an exact
    # cancellation — `ij1/fitter.Fitter.run` stopped being a `raise` and
    # `ij1/curve_fitter.CurveFitter.get_plot` started being one — while this pin falls,
    # because only the departing one was a *whole-body* raise. The arriving method imports
    # `NotTranscribed` on the line above its own, which is this port's standard shape for a
    # refusal in a module that does not import `shortfall` at the head. One in, one out, and
    # the two pins read `0` and `-1`.
    #
    # **81 -> 82 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, and it is the
    # pair's fifth case: `REFUSING_DEFS` rises by **three** and this one by **one**, so they
    # agree on direction and disagree by a factor of three. Four `raise` sites arrive and
    # one leaves, and only the arriving `Functions._refuse_option` is a whole-body door --
    # `do_dialog`'s two and `do_table`'s one are branches inside a built member chain, and
    # the departing `analyzer._save_stack_position` raise was a branch too. So the #586
    # entry above (*a door is paid and a library's worth of branches arrives*) is answered
    # by its mirror: a **door arrives** and so do three branches, and what separates the two
    # pins is still the same question of whether a `def`'s whole body is the refusal.
    # **81 -> 82 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, and it is
    # the same question answered four times on one commit: two raisers arrive as doors,
    # `BatchProcessor.add_buttons` **stops** being one, and `open` and `run_test` arrive
    # refusing without being doors because each has transcribed statements above its
    # refusal. Net +1, over the largest single-landing turnover of door status this pin
    # has had — and the departing door is the one that had kept two menu rows refusing.
    # **82 -> 81 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, and it is the
    # cleanest statement the pair has had of what separates them: `REFUSING_DEFS` is
    # **flat** at 335 while this falls by one. `orthogonal_views._refuse` went — a
    # whole-body door, deleted because the row runs — and `get_stack` arrived, which
    # refuses on its hyperstack branch with ij1's own `else` transcribed above it. One out,
    # one in, same total, and the difference is exactly the question of whether a `def`'s
    # whole body is the refusal. A row that starts running takes a door off this count and
    # leaves the other pin alone.
    # **81 -> 83 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, +2 against
    # `REFUSING_DEFS`' +5, and the split is the pair's definition applied to six arriving
    # raisers: `MacroInstaller.run_macro_tool` and `run_menu_tool` are **doors** -- their
    # whole body is the refusal -- and the four in `ij1/toolbar.py` are not, because each
    # has ij1's own statements transcribed above it. A landing that pays a mechanism and
    # opens four guarded arms inside it moves the total by more than the doors, which is
    # the opposite shape to the row-starts-running entries above.
    # **83 -> 82 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, -1 against
    # `REFUSING_DEFS`' -4, and it is the entry above run backwards: four raisers leave and
    # exactly **one** of them is a door. `next_image_opener._refuse` is the door and its
    # whole body was the raise; the three inside `Histogram.setup_dialog`,
    # `IJ.setup_dialog` and `RoiManager.delete` each sat under ij1's own statements, so
    # paying the box narrowed three methods and deleted one function. A landing that pays a
    # mechanism **underneath** several arms takes less off this count than off the other,
    # which is #615's split with its sign reversed and the first time both directions of it
    # have been measured on the same pair of numbers.
    # **82 -> 83 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, +1 against
    # `REFUSING_DEFS`' +7, and it is the **widest** this split has ever been: seven raisers
    # arrive and exactly one of them, `selection._refuse`, is a door. The other six each sit
    # under ij1's own statements -- one in `Selection.run`'s argument chain, one in
    # `threshold_to_selection._values`, four in `ij1/shape_roi.py`'s parser -- which is the
    # #615 entry's shape (a mechanism paid, with guarded arms left inside it) at twice the
    # ratio, because a 427-line tracer and a path parser are mostly arms. Read with the two
    # entries above, the pair now has the same reading at +2/+5, -1/-4 and +1/+7: the gap
    # between these numbers measures how much of a landing is **inside** methods it built,
    # and nothing else does.
    # **83 -> 82 with [#622](https://github.com/aseeber/PyFiji/issues/622)**, -1 against
    # `REFUSING_DEFS` **flat**, which is a ratio this pair has not shown before: one raiser
    # leaves and one arrives, and only the one that leaves is a door. `lut_viewer._refuse`
    # was a door and went because that row's refusal moved one frame down into
    # `pyfiji/raster_painter.py`; `raster_painter._bresenham` arrives with ij1's own line
    # arithmetic above its raise and so is not one. Every entry above measures how much of a
    # landing is *inside* methods it built; this one measures something the pair could
    # always have shown and never had to — a landing that moves a refusal **between files**
    # without changing how many there are. Measured rather than counted:
    # `Graph(<git archive HEAD>)` against the working tree, which is #623's recommendation
    # taken and the only thing that explained the pin.
    #
    # **82 -> 81 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, -1 against
    # `REFUSING_DEFS` **also -1**, which is the pair moving together for the first time in
    # nine landings. `control_panel._refuse` was a whole-body raise and a door, so it counts
    # once in each — the plainest reading this pair has, and it is here because the three
    # entries above are each an explanation of why the two numbers *disagreed*. The gap this
    # pair measures is how much of a landing is inside methods it built; this landing built
    # twenty-two methods that raise nothing at all, so the gap does not move.
    #
    # **81 -> 82 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, +1 against
    # `REFUSING_DEFS` **also +1** -- the pair moving together a second landing running, and
    # in the other direction. `window_manager._refuse_second_pass` is a whole-body raise and
    # a door, so it counts once in each. What is worth the line is that it nearly did not:
    # the first draft put that raise at the end of `close_all_windows`, which moved
    # `REFUSING_DEFS` alone and would have been this pair's gap opening for a reason that is
    # not about the landing at all. **Where a refusal is placed decides which of these two
    # counts sees it**, which the three entries above explain the *consequences* of and none
    # of them states.
    #
    # **82 -> 83 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, +1 against
    # `REFUSING_DEFS`' +10 -- **the widest this pair has ever split**, and the cleanest
    # statement of what separates them. The one door is `colors.get_color`, a method whose
    # whole body is the refusal; the other nine are arms inside `Functions.set_color`,
    # `set_font`, `make_rectangle`, `set_batch_mode`, `draw_string`, `get_list`,
    # `_drawing_color`, `color_picker.update` and `Ij.select_window_by_title`, every one of
    # which has ij1's own statements running above it. Nine to one is what a slice that
    # transcribes a chain looks like; the entries above are landings that declared one.
    #
    # **FLAT AT 83 ACROSS [#628](https://github.com/aseeber/PyFiji/issues/628)**, against
    # `REFUSING_DEFS`' +2 -- the pair splitting again, by the same rule and for the first time
    # with *neither* arriving raiser being a door. Both have the stand-in's own statements
    # above them, so the gap widens without this count moving at all, which is the one
    # combination the three entries above do not contain.
    #
    # **83 -> 82 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, -1 against
    # `REFUSING_DEFS`' -1 -- the pair moving together a third time in six landings, and the
    # arithmetic underneath it is the busiest this pin has had. Three defs moved and only
    # two of them are doors: `calibration_bar._refuse` and `filler.Filler.setup` both leave
    # and both counted once in each pin, while `text_roi.draw_text` arrives counting in
    # `REFUSING_DEFS` alone, because its four raises are branches with sixty statements of
    # `TextRoi.drawText` around them. So the pair agrees on **-1** by -2 and +1 on one side
    # against -2 and +0 on the other, which is the first time these two numbers have landed
    # on the same move through different sums. A pin that moves together is not evidence
    # that the same thing happened to both.
    # **82 -> 81 with [#638](https://github.com/aseeber/PyFiji/issues/638)**, -1 against
    # `REFUSING_DEFS`' -2, so the pair splits again and this time the split is the plainest
    # it has ever been: of the three defs that left, exactly one (`benchmark._refuse`) is a
    # door and the other two have ij1's own statements above them, and the one that arrived
    # (`roi.get_mask`) refuses on a branch. -3 and +1 against -1 and +0.
    # **81 -> 80 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, -1 against
    # `REFUSING_DEFS`' -1, so the pair moves **together and by the same amount** -- one
    # door, `java_properties._refuse`, out and nothing in. That is the simplest move either
    # pin can make and the entries above are three landings of it not happening, which is
    # why it is worth the line: the split the two paragraphs above measure is a property of
    # landings that build something, and this one built nothing a refusal sat in front of.
    #
    # **80 -> 79 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, where
    # `REFUSING_DEFS` fell by two -- the widest the two pins have ever parted on one
    # commit in this direction. `memory_monitor._refuse` was a whole body and is in
    # both counts; `raster_painter._bresenham`'s raise sat inside a loop with eleven
    # statements around it and is in only the first. So the pair reads *one function
    # that existed only to refuse, and one that refused in passing*, which is the
    # distinction these two pins were separated to make and the first landing where
    # one commit supplies both kinds at once.
    # **79 -> 78 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, with
    # `REFUSING_DEFS` falling by one beside it: `hotkeys._refuse` was a whole body, so
    # the two counts move together. That is the #657 entry above read from the other
    # side -- there they parted because `_bresenham`'s raise sat inside a working
    # function, and here there is no such function to leave behind.
    # **78 -> 80 with Batch 2 (2026-11-12, P6-P9)**: +2 whole-body refusals (`EllipseFitter.draw_ellipse`, `EllipseFitter.make_roi`).
    # **80 -> 79 with Batch 4 (2026-11-14, B4)**: -1 retired whole-body refusal (`ScaleBar.draw_overlay_on_processor` in B4-3).
    # **79 -> 77 with Batch 5 (2026-11-15, B5)**: net -2 whole-body refusals across B5 modules.
    # **77 -> 74 with Batch 6 (2026-11-18, B6)**: net -3 whole-body refusals (`B6-6`, `B6-7`, `B6-8`).
    # **74 -> 72 with Batch 11 (2026-11-22, B11)**: -2 whole-body refusals (`new_plugin._refuse`, `commands._refuse`).
    # **72 -> 71 with Batch 21 (2026-11-26, B21)**: -1 whole-body refusal (`avi_writer._refuse` retired in B21-2).
    # **71 -> 69 with Batch 22 (2026-11-27, B22)**: -2 whole-body refusals (`plugin_installer._refuse`, `printer._refuse`).
    # **69 -> 68 with PR #660 (#652)**: -1 whole-body refusal (`thread_lister._refuse`).
    # **68 -> 67 with Batch 26 (2026-12-01, B26)**: -1 whole-body refusal (`EllipseFitter.draw_ellipse` retired in B26-1).
    # **62 -> 61 with Batch 30 (2026-12-03, B30)**: -1 whole-body refusal (`LineGraphAnalyzer.analyze`).
    # **61 -> 49 with Batch 31 (2026-12-03, B31)**: -12 whole-body refusals retired across B31-1..B31-4.
    # **49 -> 40 with Batch 33 (2026-12-04, B33)**: -9 whole-body refusals retired across B33-1..B33-4.
    # **40 -> 32 with Batch 34 (2026-12-05, B34)**: -8 whole-body refusals retired across B34-1..B34-4.
    # **32 -> 20 with Batch 35 (2026-12-05, B35)**: -12 whole-body refusals retired across `B35-1`..`B35-4`.
    # **20 -> 13 with Batch 36 (2026-12-06, B36)**: -7 net whole-body refusals retired across `B36-1`..`B36-8`.
    # **13 -> 11 with Batch 37 (2026-12-06, B37)**: -2 whole-body refusals retired (`PlotWindow._refuse_buttons`, `frame_commands._refuse`).
    # **11 -> 9 with Batch 2026-12-09 (W1-W3)**: -2 whole-body refusals retired across waves 0-3.
    # **9 -> 8 with Batch 2026-12-13 (travel-07-08, Waves 7-8)**: -1 whole-body refusal (`avi_reader._refuse` retired in 7.4).
    # **8 -> 7 with Wave 116 (batch/daytime-finish)**: -1 whole-body refusal (`SaveDialog._replace_file_dialog` retired in w116-1).
    # **7 -> 6 with batch/retire-refusals (2026-12-27)**: -1 whole-body refusal (`DirectoryChooser._get_directory_using_file_dialog`), held at 6 in batch/unattended-r1-r4.
    assert port_barrier.WHOLE_BODY_REFUSALS == 6


def test_the_row_exposure_pin_moved_by_the_rows_that_started_running():
    """`tools/silent_arms.py`'s `ROW_EXPOSURE` — an upper bound on rows that run past a
    named absence, which is what a landing of seven rows over a class with seven named
    absences moves.

    **134 when this ticket landed, 135 since
    [#499](https://github.com/aseeber/PyFiji/issues/499)** — whose one freed row brings its
    whole module into the bound where this ticket's seven brought none, the two readings this
    ledger needs side by side — **and 141 since
    [#502](https://github.com/aseeber/PyFiji/issues/502)**, which is a third reading and the
    largest move this bound has had. Six labels left `MECHANISM_GAPS` there and five of their
    modules go on declaring absences, so six rows join the blind spot in one commit while the
    queue falls by six labels: the first time those two figures have moved by the same number
    in opposite directions — **and 151 since
    [#501](https://github.com/aseeber/PyFiji/issues/501)**, whose +6 against three freed
    rows is mostly `ij1/commands.py` entering the population on a single new sentence.
    `tools/silent_arms.py` carries all four.
    """
    # **145 since [#500](https://github.com/aseeber/PyFiji/issues/500)**, and by exactly the four
    # labels it freed — the cleanest specimen this bound has of its own arithmetic,
    # against the seven-freed-one-risen this test's own ticket recorded.
    # **152 since [#507](https://github.com/aseeber/PyFiji/issues/507)**, +1 against a queue
    # that fell by 1 — the same agreement #502 recorded at six, at the smallest size it can
    # have, and `tools/silent_arms.py`'s ledger argues there why that is not a conservation
    # law. `Compiler...` left a gap table on a module that keeps a named-absence heading for
    # `javac`, so the row joined the blind spot the day it started running.
    # **153 since [#508](https://github.com/aseeber/PyFiji/issues/508)**, +1 again and on the
    # same shape — `Measure` left `analyzer.MENU_GAPS` on a module that carries a named-absence
    # heading. The agreement with the queue is a coincidence of units this time and the ledger
    # says so: this bound counts labels, `BACKLOG_ROWS` counts rows, and `Measure` is one label
    # at two paths, so the backlog fell by two.
    # **158 since [#509](https://github.com/aseeber/PyFiji/issues/509)**, +5 against a queue
    # that fell by **6** -- the widest the two have ever disagreed, and not the unit split the
    # paragraph above is about: all six labels are one label at one path. The missing one is
    # `Insert...`, whose module's only named absence *was* the refusal sentence, so
    # `stack_inserter` left the corpus and took its row's exposure with it. The other five sit
    # on `simple_commands` and `gel_analyzer`, which keep theirs.
    # **159 since [#510](https://github.com/aseeber/PyFiji/issues/510)**, +1 against a queue
    # that fell by **2**, and the missing one is the shape #509 found one landing earlier:
    # `raw.py`'s only named absence *was* its refusal sentence, so the module left the corpus
    # and took `Raw...`'s exposure with it, where `Revert` left `commands.MENU_GAPS` on a
    # module that still declines four other arguments. Two consecutive landings have now
    # produced that shape after the #509 ledger called it rare; both were single-row modules
    # whose whole docstring was about one absence.
    # **159 -> 163 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, +4 against
    # a queue that fell by 5: the four `SimpleCommands` rows that started running sit on a
    # module that still declines eight arms by name, and the fifth (`Save XY
    # Coordinates...`) adds nothing because its module's last named absence left with its
    # refusal. This test's own subject -- a pin that moves by the rows that started running
    # -- is exactly what that arithmetic is, and #516 is the first landing where the two
    # halves can be read off one line each.
    # **163 -> 164 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, +1 against a
    # queue that fell by 1: `File > Save` started running on `commands.py`, which still
    # declines three arms by name. The same arithmetic as the entry above in its smallest
    # possible case, and the second consecutive landing where the exposed row's own dispatch
    # cannot reach a single declining arm -- which is where *upper bound* stops being a hedge.
    # **164 -> 167 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, +3 against a
    # queue that fell by 3 — the first time the two have moved by the same number in the same
    # direction, and a coincidence rather than a law for the reason the whole ledger above
    # says. All three labels sit on `overlay_commands.py`, whose `MENU_GAPS` still carries
    # five, so each row joins the bound as its own entry leaves it.
    #
    # **And it is the first entry where the down-reading is not available.** The two before it
    # could show the exposed row unable to reach a declining arm, because `Commands.run` and
    # `SimpleCommands.run` dispatch one arm per argument. `overlay_commands`' five declining
    # labels are not arms of a dispatch at all — they are `MENU_GAPS` entries refused at the
    # row, and `OverlayCommands.run`'s ladder never sees them. So the exposure here is a
    # *file* relation with no code path behind it, which is what this bound has always
    # measured and what the two convenient entries above made easy to forget.
    # **167 -> 168 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, one row, the
    # same `overlay_commands.py` file relation the last three entries record — and the other
    # row moved it by zero, because `image_math.py` names no absence in the shape that tool
    # reads and so none of its nineteen rows is in that population at all.
    # **168 -> 170 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, two rows,
    # **rising on a landing** — and honestly so. `Enlarge...` and `Properties...` left
    # `MENU_GAPS`, so `exposure['declared']` fell 66 -> 64 while `exposure['rows']` held at
    # 234: each crossed from the *declared* half of a named-absence module to the undeclared
    # half, and both modules still decline things their now-running rows can walk into
    # (`roi_enlarger`'s distance-map routes, `image_properties`' `setGlobalCalibration`).
    # With #515's zero this bounds the pin in both directions: a row leaving the queue can
    # move it by 0 or by +1, and neither is progress or regression. **It does not track the
    # queue**, which this ledger has now had to say three different ways.
    # **170 -> 171 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one row, and
    # the sharpest specimen of that sentence so far: `Edit ▸ Paste` left `MENU_GAPS` and the
    # table it left is now **empty**, so `exposure['declared']` fell while `exposure['rows']`
    # held and the row landed on a module (`ij1/clipboard.py`) that still names
    # `Recorder.recordCall` and `Clipboard.java:186`'s three-argument `IJ.run`. The queue
    # fell, the module's declared gaps went to zero, and the blind spot grew anyway.
    # **171 -> 172 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, one row and
    # the same shape a second time running: `Help ▸ Refresh Menus` left `MENU_GAPS`,
    # `ij1/imagej_updater.py`'s table emptied, `declared` fell 63 -> 62 and `rows` held at 234.
    # **And this one is an artefact, which that ledger says in as many words.** The two gaps
    # the module declares are `IJ.resetClassLoader` — a JVM classloader this port does not
    # want — and the whole of `ImageJ_Updater.java:21-82`, which is the *sibling row's* path,
    # kept away by `arg.equals("menus")` at `:17`. Neither is reachable from the row that
    # landed. So the down-reading the #517 entry above calls *where "upper bound" stops being
    # a hedge* is available here and points the other way: the bound rose on a row that cannot
    # reach either absence counted against it.
    # **172 -> 171 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, the **first
    # fall** this ledger has recorded — and the row that fell is **neither of the two the
    # ticket landed**. Derived against the base tree: `rows left: ['Results...']`,
    # `rows arrived: []`, `undeclared left: ['Results...']`, `declared` unmoved.
    #
    # `File ▸ Save As ▸ Results...` has run since #482 and sat in this bound for the whole of
    # that time, because `ij1/measurements_writer.py` carried a named absence beside a row with
    # no `MECHANISM_GAPS` entry: the `:17-26` comment declaring `MeasurementsWriter.save`'s two
    # window arms walked past. #528 built `TextPanel.saveAs` and the span with it, the module
    # stopped being a named-absence module, and the row left the bound. **The gate found what
    # it was built to find**, two tickets after the absence was declared, with a row's own
    # exposure as the evidence.
    #
    # **And the ticket's own two rows moved it by nothing.** `Text File... ` and `Text...` both
    # left `MENU_GAPS` — #527's and #529's shape — but neither module names an absence before
    # or after, so neither row was ever in this population. A reader with the figures and not
    # the derivation would have attributed the fall to the wrong rows, which is the sixth way
    # this ledger has had to say *it does not track the queue*.
    #
    # **171 -> 172 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and this time
    # the row that joined is the row the ticket landed. `Flatten` left
    # `overlay_commands.MENU_GAPS`, and that module keeps named absences, so a *declared*
    # label — outside this count by construction — became an *undeclared* row on a
    # named-absence module. #528's entry above is the mirror: there a module's gaps emptied
    # and a row left; here a row's gap emptied and the module's did not. Seven entries, and
    # the only reading that fits all of them is still the pin's own: it counts exposure, and
    # a landing moves it in whichever direction its module was already pointing.
    #
    # **172 -> 175 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the largest
    # move this ledger has had and the first where **every** joining row is one the ticket
    # landed. Derived against a worktree of the base commit: `undeclared arrived: ['From ROI
    # Manager', 'ROI Manager...', 'To ROI Manager']`, `undeclared left: []`, with `modules`
    # 105 -> 105 and `rows` 233 -> 233. Only the partition moved — `declared` 61 -> 58 — so a
    # `+3` here and a `-3` in the queue are the same three rows counted from opposite ends.
    # Eight entries now, and this is the one that finally makes the ledger's standing sentence
    # exact rather than hedged: the pin does not *fail* to track the queue, it tracks whatever
    # share of a landing's rows were already sitting on a named-absence module, which here is
    # all of them and in #528 was none.
    # **175 -> 177 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, two rows that
    # ran out of `MECHANISM_GAPS` onto modules that still name absences — the sign-reversed
    # queue, as above. The entry worth reading is in `silent_arms.ROW_EXPOSURE`'s own ledger:
    # this ticket retitled the heading carrying `silent_arms.BLOCK_MARKER` in both modules,
    # `ij1/channels.py` fell out of the tool's corpus as a result, and the pin read a plausible
    # **176** until the module membership was derived rather than the total.
    # **177 -> 178 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one row, the
    # ticket's own, onto a module that still names `Colors.colors2` — the sign-reversed queue
    # again, and the smallest step it can take. Worth one line for what it is **not**: the
    # module answers two menu paths with one label, and the pin moves by one, because one
    # `MENU_ROWS` key is one row here however many places it is drawn.
    # **178 -> 179 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, and the row
    # that joined is again the row the ticket landed — `Monitor Events...`, off
    # `event_listener.MENU_GAPS` onto `MENU_ROWS`, on a module that keeps naming absences.
    # **Five consecutive landings of the same shape**, which turns the #526 entry above from
    # a specimen into a rule: a ticket that pays a mechanism deletes the row's gap entry and
    # keeps every reason the module had written down for the arms it still does not build.
    # Here those are `Toolbar.setTool`, `Toolbar.setForegroundColor` and
    # `ImageListener.imageSaved` — three things ij1 has and this port does not, every one of
    # them still absent and still named. So the common case for a mechanism landing is that
    # this pin goes **up**, and the entries above that read `0` and `-1` are the unusual ones.
    # Reading a rise as a regression would make this an argument for leaving absences unnamed.
    # **181 -> 182 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, the sixth
    # landing in seven to raise this pin by its own row and the first where the module's
    # marked block survives the landing with its **subject unchanged**: the cursor half of
    # `ij.plugin.frame.SyncWindows` was absent before the window landed and is absent
    # after, because what it needs is a mouse registry on `ij.gui.ImageCanvas` and the
    # window needed none. #526 through #540 each rewrote what their module said was
    # missing; #546 and #548 took theirs out of the corpus altogether by having nothing
    # left to say. Here the sentence is the one that was already there.
    # **182 -> 183 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, the seventh
    # landing in nine to raise this pin by its own row -- `Analyze > Set Scale...` out of
    # `scale_dialog.MECHANISM_GAPS` onto a module that goes on naming `RAW_LENGTH_ABSENT`
    # and gains a second, `GLOBAL_CALIBRATION_ABSENT`. (#556 is the hold in between: two
    # rows ran and neither `Remove Outliers...` nor `Gamma...` is in this population --
    # `"Set Scale..." in exposure()["undeclared"]` is `True` and both of those are `False`.)
    # **It is derived
    # as an implication rather than as a set difference**, which is tighter than #545's
    # correction and is why: a label in `MECHANISM_GAPS` cannot be undeclared, so
    # `Set Scale...` was not in this set before and is in it after, the total rose by
    # exactly one, and therefore nothing else joined or left. That matters because the same
    # commit rewrote prose in **eight** other modules -- the re-aimed refusals of
    # `batch_converter`, `batch_processor`, `calibrator`, `channel_arranger`, `lut_editor`,
    # `image_properties`, `non_blocking_generic_dialog` and `generic_dialog` -- which is
    # exactly the shape #545 found seventeen phantom rows in, and the arithmetic rules all
    # eight out without reading one of them.
    # **183 -> 186 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, and it is
    # the **first rise this pin has taken larger than one**. The same implication derives
    # it exactly: none of `Brightness/Contrast...`, `Window/Level...` or `Color Balance...`
    # could have been undeclared while it sat in `MECHANISM_GAPS`, all three are in
    # `exposure()["undeclared"]` now, the total rose by exactly three, so nothing else
    # joined or left — which rules out `ij1/image_plus.py` (rewritten in the same commit,
    # and it backs no menu row) without reading it.
    #
    # Every entry above read a `+1` as *one landing's debt*. Three says the pin tracks
    # **rows**, and that every earlier `+1` was a coincidence of how many rows those
    # landings freed rather than evidence about what the pin counts.
    # **186 -> 187 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one row, by
    # the same implication at the smallest size the entry above measured the largest of.
    # `Threshold...` was in `MECHANISM_GAPS` and is in `exposure()["undeclared"]` now; the
    # total rose by exactly one; so nothing else joined or left -- which rules out
    # `ij1/auto_thresholder.py`, whose absences went 492 -> 493 over 160 -> 161 files in the
    # same commit, without reading it. A module that registers no menu row adds absences and
    # no exposure, which is #556's accident repeated deliberately.
    # **187 -> 189 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, two rows at
    # once and the first rise this pin has taken where the new exposures *are* the landing's
    # own rows: `Measure...` and `Convert...` left `MECHANISM_GAPS`, and both of their modules
    # already named an absence, so both joined the moment they stopped refusing. The control
    # sits in the same submenu — `Macro... ` and `Virtual Stack...` re-filed onto another
    # mechanism, stayed in the gap table, and stayed out of this count.
    # **191 -> 192 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, one row,
    # the plain implication again: `Label...` left `MECHANISM_GAPS` and
    # `ij1/stack_labeler.py` kept its block marker, so the row joined the exposed set.
    # The corpus is **flat at 501 absences over 161 files** -- measured by stashing that
    # one file and re-running, and flat *even though* its `NOT_TRANSCRIBED` went from
    # four keys to two, because the sweep reads the marker block in the prose and not the
    # dict. **The experiment for what makes this pin fall got run by accident on the way**:
    # a draft docstring replaced the marker heading with a prose one while leaving both
    # absences in the code, the file left the corpus (501 -> 500 over 161 -> 160), and
    # this pin read 191 on a landing that made a row run. `check_sweep` caught it.
    # **192 -> 193 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, one row and
    # a *third* consecutive rise of one for the same plain reason: `Histogram` left
    # `MECHANISM_GAPS` and `ij1/histogram.py` kept its marker block. The corpus moves for
    # the first time in three landings, 501 -> 504 over 161 -> 164 -- and **+3 where the
    # modules say +9**, because two of the three new files name their absences only in a
    # refusal dict and this sweep reads the marker block in the prose.
    # **193 -> 194 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, one row and a
    # *fourth* consecutive rise of one — and the first of the four where the module whose
    # marker block keeps the row is **not** the module the landing built. `Plot Profile` left
    # `MECHANISM_GAPS` because `ij1/plot.py` landed, and the file that keeps it exposed is
    # `ij1/profiler.py`, whose `doOptions` half still names four absences. So the sweep's
    # corpus did not have to move for the pin to: a row joins this blind spot the moment its
    # *own* module stops refusing, wherever the work that freed it was done.
    # **194 -> 195 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, one row and a
    # *fifth* consecutive rise of one. `ij1/hyper_stack_converter.py` stopped declaring
    # `MENU_GAPS` at all, so **both** of its rows are exposed and the pin rises by one only
    # because `Hyperstack to Stack` has been in this set since #317. The corpus is **flat**
    # at 542 over 174 by cancellation — two entries built, two named in their place, two
    # sentences re-pointed off an expired reason — which is the sharpest reading this pair
    # has had: a landing that built two absences, named two more and corrected two sentences
    # that had been wrong since #317 moved the corpus by exactly zero.
    # **195 -> 196 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, one row and a *sixth* consecutive rise of one --
    # and a **third** in a row where the arriving row is the row the landing made run.
    # `file_info_virtual_stack.MENU_GAPS` is gone and the module still spells the marker,
    # because its docstring names four arms the row does not take. Three in a row is enough
    # to stop calling it an inversion: **a module that pays its row's mechanism almost
    # always keeps naming the arms the row does not take**, so +1 here is the default
    # outcome of a successful landing and this pin's framing (*rising is a row that joined
    # the blind spot*) reads backwards on exactly those commits. The corpus moves 542 ->
    # 547 over 174 -> 175 files, and the fifth entry is in `ij1/stack_reducer.py` -- a file
    # this landing changed no behaviour in and opened only to correct a reason that had
    # stopped being true.
    # **196 -> 197 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one row and
    # a *seventh* consecutive rise of one — a **fourth** in a row where the arriving row is
    # the row the landing made run, so the rule the entry above states holds through four.
    # `stack_plotter.MENU_GAPS` is gone and the module still spells the marker, because
    # `StackPlotter:24` tests the selection for *not null* and `ProfilePlot`'s three line
    # arms are absent.
    #
    # **And the corpus FALLS for the first time, 547 -> 546 over 175 files**, which is the
    # entry directly above answered in the other direction one landing later. There a
    # correction in a file the landing changed no behaviour in *added* an entry; here one
    # **removes** one — `ij1/window_organizer.py` goes 5 -> 4, because its unfrozen-plot
    # bullet said *"PyFiji has no `ij.gui.PlotWindow`"* (false since #570) and re-pointing
    # it left prose with no subject this sweep can resolve. Two landings, two corrections in
    # untouched files, opposite signs: the corpus measures how the prose is written and
    # nothing else.
    # **197 -> 199 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, the
    # first move of two: that landing freed two rows, and the pin counts rows and not
    # tickets. The four single-row landings before it could not separate the two.
    # **199 -> 200 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one row, and
    # it is the row the landing made run for the fifth time in six — `ij1/fitter.py` keeps
    # naming `CurveFitter.getPlot`, `doCustomFit` and the three clipboard methods after
    # `Curve Fitting...` stops refusing. The corpus rises 546 -> 550 over a file count flat
    # at 175, on a landing that added a module: `ui/fitter.py` is scaffolding and names
    # nothing this sweep reads.
    #
    # **200 -> 201 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, a FIFTH
    # consecutive landing where the arriving row is the row the landing made run, over a
    # corpus **flat at 547 across 175 files**. Five running makes it the rule rather than a
    # pattern, and this one is the clearest case the count has had of the thing it is
    # accused of: `about_box._refuse` guards a font size nobody has measured, `AboutBox`
    # asks for 20 and 45, and the table now has both — so the named absence is real, the row
    # runs, and **no input to this row can reach the guard at all**. The sweep cannot tell a
    # branch kept deliberately dead from one a click can enter, which is exactly what
    # *an upper bound* means.
    #
    # **201 -> 202 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, a SIXTH
    # consecutive landing where the arriving row is the row the landing made run, and the
    # corpus 549 -> 553 over a file count **flat at 175**. The corpus delta is **one file
    # wide**, which is new after five landings that each spread theirs over two or three:
    # the whole of it is `ij1/functions.py` going 6 -> 10, because a slice of a built-in
    # library is prose about one class. And the four arrivals are all *declarations beside
    # built code* — `Dialog`'s and `Table`'s unbuilt members, seventeen of `saveSettings`'
    # statics and twenty-seven of `setOption`'s arms — so this denominator rose because the
    # landing built more of a class, not less: **the more of an 8,471-line class you
    # transcribe, the more of it you can name as still missing**, and nothing in the count
    # separates that from prose going stale.
    # 202 -> 203 with #597, whose arriving row is `Record...` -- a seventh in a row.
    # **203 -> 204 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, an EIGHTH
    # in a row, over a corpus **flat at 556 across 176 files** — and the flat denominator is
    # the finding, because the reading above predicts it: this landing named nothing new as
    # missing, it rewrote three declarations that were already there. The eight entries now
    # say both halves of one rule — a module acquires declarations when somebody builds
    # enough of it to see what is missing, and acquires none when the thing built had
    # already been named. 204 -> 207 with #599, three rows at once.
    #
    # **207 -> 208 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, a TENTH
    # consecutive landing whose arriving row is the row the landing made run, over a corpus
    # 556 -> **557** across 176 files. The one arriving *site* is what makes this entry
    # worth the paragraph: it is `duplicator.split_lines:253`, a sentence recording that
    # `Tools.split`'s newline branch **had been** a named absence until `macros/Search.txt`
    # arrived as its first caller. So a landing retired an entry by building it and the
    # corpus went **up**, because the prose that explains a retirement is itself a site.
    # The #596 reading above says a module names more as more of it is built; this says the
    # same thing one step further — a module names more as more of it stops being absent,
    # and nothing in the count separates a debt from its receipt.
    # **208 -> 210 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, and the
    # corpus **fell** 557 -> 552 — the first fall this pin has recorded, and the exact
    # counterpart of the reading above one landing later. There a retirement *added* a
    # site, because the prose explaining it is a site; here a landing removed five by
    # deleting prose that had stopped being true. Nothing in the count separates a debt
    # from its receipt, and nothing separates a receipt from a retraction either.
    # **210 -> 211 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, a twelfth consecutive landing whose
    # arriving row is the row the landing made run -- and the first whose module
    # *lost* one of `silent_arms`' sites on the same commit, because
    # `simple_commands.NOT_TRANSCRIBED["interactive"]` was deleted. The row is exposed
    # anyway, on the four sentences that module still carries, which is this pin saying
    # plainly that it measures the module and not the row.
    # **211 -> 212 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, a
    # thirteenth consecutive landing whose arriving row is the row the landing made run:
    # `Window > Put Behind [tab]`, answered by `ij1/commands.py`. And it is the first time
    # a module in this count has reached **all** of its rows — `--rows` prints
    # `commands 10` — which is a property of `ij.plugin.Commands` rather than of the
    # landing: eleven arguments, ten menu rows, and the two that still refuse are the two
    # whose absences the module names. So the file keeps naming absences while having no
    # row left outside the blind spot, and a module whose last gap lands cannot shrink this
    # number, only stop growing it.
    # **212 -> 213 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, one row --
    # `Magic Montage Tools` -- and `simple_commands` becomes the **second** module to reach
    # all of its rows (`--rows` prints `simple_commands 24`), one landing after the first.
    # Both are hub classes whose last gaps are being paid one at a time, so the property is
    # the class's and not the landing's, exactly as the entry above says. What #615 adds is
    # measured and new: the **corpus did not move with it** -- 566 -> 567 over 178 files,
    # per file, and the one site that arrived is in `ij1/control_panel.py`, a module this
    # landing built nothing in. A raise is not one of this tool's sites, so two new modules
    # and five raisers moved the corpus by zero.
    # **213 -> 214 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, one row --
    # `File > Open Next` -- and it is the plainest instance this streak has had after two
    # consecutive hub classes: `--rows` prints `next_image_opener 1 Open Next`, one row on
    # a module that backs nothing else. The corpus moved **only where the landing built**
    # (567 -> 573 over 178 -> 179 files, per file, every other file flat), which is #615's
    # entry above exactly inverted -- there it moved only where the landing did not. And
    # the new module is in `--rows`' *backing no row* list, so a mechanism paid as a class
    # raises the corpus and cannot raise this number, whatever it unblocks.
    # **214 -> 215 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, one row --
    # `Edit > Selection > Create Selection`, `--rows` prints `selection 1 Create Selection`
    # -- a sixteenth consecutive landing whose arriving row is the row it made run. The
    # entry above states a rule off one new module; this landing has **two**, built on the
    # same commit for the same row, and they fall on opposite sides of it:
    # `ij1/selection.py` is the row's backing class and raises this number, while
    # `ij1/threshold_to_selection.py` is the mechanism and prints under *backing no row*.
    # So the rule is separated within one landing rather than across two. The corpus rose
    # 573 -> 579 over 179 -> 181 files and all six sites are in the three files the landing
    # wrote code in -- including `ij1/shape_roi.py` (1 -> 3), which is **not** a new module,
    # so the corpus follows the lines written rather than the files created.
    # **215 -> 216 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, one row --
    # `Edit > Options > Fonts...`, a seventeenth consecutive landing whose arriving row is
    # the row it made run -- and the **first where `--rows`' own total does not move at
    # all**: 233 before and 233 after, every module's count identical, measured against a
    # worktree at `HEAD`. The row was already one of the 233 and all that changed is that it
    # stopped having a `MECHANISM_GAPS` entry to be subtracted by, so what moved is the gap
    # between this pin and its upper bound. The sixteen entries above each read a rise as
    # *a row joined the blind spot*, which is right sixteen times out of seventeen.
    # **216 -> 217 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, one row --
    # `Image > Color > Show LUT`, an eighteenth consecutive landing whose arriving row is
    # the row it made run, and the **second** consecutive one where `--rows`' own total
    # does not move (233 before, 233 after). So the reading the sixteen entries above take
    # is now right seventeen times out of eighteen and wrong on each of the last two --
    # which is what an entry predicting its own staleness looks like when the prediction
    # comes true twice running rather than once.
    # **217 -> 218 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one row --
    # `Plugins > Utilities > Control Panel...`, a nineteenth consecutive landing whose
    # arriving row is the row it made run, and the **third** consecutive one where `--rows`'
    # own total does not move (233 before, 233 after). Sixteen of nineteen now, and three in
    # a row on the wrong side: the reading *a rise means a row joined the blind spot* has
    # stopped being the common case for this pin, and what replaced it is *a row stopped
    # being excused*. The corpus rose 586 -> 590 over 182 -> 183 files, all four arriving
    # sites in the two files this landing wrote.
    # **218 -> 219 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, one row --
    # `File > Quit`, a twentieth consecutive landing whose arriving row is the row it made
    # run, and the **fourth** consecutive one where `--rows`' own total does not move (233
    # before, 233 after). Sixteen of twenty now, and four in a row on the wrong side. The
    # corpus rose 590 -> 594 over 183 -> 184 files, all four arriving sites in
    # `ij1/imagej.py`, which had carried none at all until this landing gave it four arms
    # it names and does not take.
    #
    # **219 -> 221 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it is
    # the first landing to move this pin by **two**: `Select All` arrives on
    # `ij1/selection.py` and `Display LUTs` on `ij1/simple_commands.py`. `--rows`' own total
    # moves by **one** over the same commit, and the gap is the whole of what this pin
    # measures -- `Display LUTs` did not *arrive* on its module, it crossed from that
    # module's `MENU_GAPS` half to its `MENU_ROWS` half, which `--rows` counts together and
    # this count does not. So half of this rise is a row that was already on the module with
    # a sentence excusing it, and half is a row that was not there at all.
    #
    # **221 -> 222 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, one row --
    # `Analyze > Tools > Calibration Bar...`, a twenty-second consecutive landing whose
    # arriving row is the row it made run -- and `--rows`' own total does **not** move with
    # it, 234 before and 234 after. So this is the **fifth** divergence in twenty-two and
    # not a fifth consecutive one: the entry directly above is #612, which moved both. The
    # reading those sixteen entries take is right seventeen times out of twenty-two. The row
    # crossed from `calibration_bar.MENU_GAPS` to its `MENU_ROWS`, which is #631's and
    # #630's shape rather than #612's `Select All` half, and the corpus rose 612 -> 613 over
    # 186 files on one arriving site -- `text_roi.draw_text`'s account of `Roi.nonScalable`,
    # an ij1 field with no counterpart here *and* no producer. The method's three other
    # absences are **raises**, which the test that drives them checks and this sweep cannot,
    # so a landing that turns four absences into three refusals and one declaration should
    # move this corpus by exactly one.
    #
    # **222 -> 223 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, a
    # twenty-third consecutive landing whose arriving row is the row it made run:
    # `Open as Panel` crosses from `simple_commands.MENU_GAPS` to its `MENU_ROWS`, which is
    # #612's case on the same module. `--rows`' own total is flat at 234 a second landing
    # running, so this is the **sixth** divergence in twenty-three and the first *pair* of
    # consecutive ones.
    #
    # The corpus goes 613 -> **612 over 186 files**, and it is the first fall this count has
    # taken on a landing that made a row run. The arriving row's module **deleted** a
    # sentence -- `simple_commands.NOT_TRANSCRIBED["opencp"]` -- and wrote no absence in its
    # place, because the thing that sentence named was a *ruling* and ADR 0022 moved it. A
    # sentence naming a missing method usually leaves a narrower sentence behind; one naming
    # a decision leaves nothing.
    #
    # **223 -> 224 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, a
    # twenty-fourth consecutive landing whose arriving row is the row it made run
    # (`ImageJ Properties`, out of `java_properties.MENU_GAPS`), with `--rows` **flat at
    # 234** a third landing running -- a seventh divergence and the first *triple*.
    #
    # The corpus goes 612 -> **610**, the first fall of two, and the entry above is why it
    # could be two: `java_properties`' refusal paragraph and `system_properties`' *"Do not
    # iterate it"* paragraph were one ruling stated from two ends, which the first of them
    # said in as many words. A sentence naming a decision leaves nothing behind, and a pair
    # of sentences naming one decision leaves nothing twice.
    #
    # **224 -> 225 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, a
    # twenty-fifth consecutive landing whose arriving row is the row it made run
    # (`Monitor Memory...`, out of `memory_monitor.MENU_GAPS`), with `--rows` **flat
    # at 234** a fourth landing running -- an eighth divergence and the first
    # *quadruple*.
    #
    # The corpus goes 610 -> **605** over **186 -> 187** files, and the entry above is
    # what makes the direction readable: #649's and #648's falls came from sentences
    # that named *rulings*, which leave nothing behind when the ruling lands. This row
    # landed on two rulings and its module's absences **rose**, because they are not
    # about the rulings at all -- `:55-60`'s three listener installs, `PlotCanvas
    # .update` and `createImage`'s null are AWT statements with no Qt counterpart. A
    # ruling-shaped refusal leaves nothing behind; a ruling-shaped *row* can leave a
    # dozen things behind, and nothing before this landing could tell the two apart.
    #
    # **225 -> 226 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, a
    # twenty-sixth consecutive landing whose arriving row is the row it made run
    # (`Benchmark`, out of `benchmark.MENU_GAPS`). The module's absences are **flat**: it
    # keeps `:35-38`'s delegate arm to `ij.plugin.filter.Benchmark`, a class with no line
    # here, and every struck-through entry above it was already struck. So this is the
    # plainest instance the pin has -- a row crosses, nothing else moves, and the count
    # rises by exactly one.
    #
    # **What that buys is the contrast with the three entries above.** #649's and #648's
    # corpus fell because the sentences named *rulings*; #657's rose because a
    # ruling-shaped row left AWT absences behind. This one is neither: the refusal that
    # left named a **method**, the method was built, and the sentence was deleted with
    # nothing narrower to put in its place -- and the corpus did not move, because the
    # absence that remains in this module was never the row's refusal. A refusal sentence
    # and a module's named absences are independent, which the three ruling-shaped landings
    # could not show on their own.
    # **226 -> 227 with Batch 1 (2026-11-13, P1 `Select None`)**: held at 227 across Batch 2 (`P6`-`P9`).
    # **232 -> 245 with Batch 6 (2026-11-18, B6)**: Selection/Overlay/Colors/Options rows moved under built modules.
    # **245 -> 246 with Batch 11 (2026-11-22, B11)**: `Startup Macros...` left `MECHANISM_GAPS` and joined exposed rows (`commands.py`).
    # **246 -> 248 with Batch 22 (2026-11-27, B22)**: `Install... ` (`B22-1`) and `Print...` (`B22-2`) left `MECHANISM_GAPS` and joined exposed rows.
    # **248 -> 249 with PR #660 (#652)**: `Threads` left `MECHANISM_GAPS` and joined exposed rows.
    # **249 -> 248 with Batch 27 (`B27-3`, `B27-4`)**: wide-line `ProfilePlot` and `Straightener` built,
    # while `runMacro` / `getInfo` / `makeSelection` / `RoiManager` updates shifted exposed rows net -1.
    # **248 -> 247 with Batch 31 (`B31-1..4`)**: retired `CALIBRATE_ABSENT`, `PROCESSING_ABSENT`, `MEASURE_ABSENT`, `SPLIT_GREYS_ABSENT`, `DISTANCE_MAP_ABSENT`, `NOT_TRANSCRIBED` pins.
    # **247 -> 239 with Batch 33 (`B33-1..4`)**: retired named-absence pins across adjusters, histograms, gel/particle/profile, labeler, surface plotter, clipboard, and folder opener.
    # **239 -> 238 with Batch 34 (`B34-1..4`)**: retired docstring named-absence pins across `Filler`, `Histogram`, `MontageMaker`, and `Selection`.
    # **238 -> 235 with Batch 35 (2026-12-05, B35)**: retired 3 net ROW_EXPOSURE pins across `B35-1`..`B35-4`.
    # **235 -> 232 with Batch 36 (2026-12-06, B36)**: retired 3 net ROW_EXPOSURE pins across `B36-1`..`B36-8`.
    # **232 -> 231 with Batch 37 (2026-12-06, B37)**: retired 1 net ROW_EXPOSURE pin across `B37-1`..`B37-8`.
    # Batch 2026-12-09 (W1-W3): 231 -> 229 (-2 net exposed rows across waves 0-3).
    assert silent_arms.ROW_EXPOSURE == 229


def test_mechanism_reach_is_re_derived_and_the_narrow_set_is_unmoved():
    """`docs/wayfinder/mechanism-reach.tsv`'s digest, and the `NARROW` tuple beside it.

    This ticket declares no mechanism name and retires none, so `mechanism_reach.SITES` has
    nothing to gain or lose; what moves is the `sealed` reading, which stops where PyFiji has
    built the method *and everything it needs* — and this ticket built a window three classes
    of row reach through.
    """
    asset = ROOT / "docs" / "wayfinder" / "mechanism-reach.tsv"
    assert asset.is_file()
    # **#499 re-derived this asset and it came back byte-identical**, where this ticket moved
    # the `sealed` reading. The difference is which side of PyFiji's barrier the built class
    # sits on: `ij.plugin.frame.Editor` is reached from `ij.plugin.Compiler` and
    # `ij.plugin.NewPlugin` inside ij1's own graph, and `ij.plugin.frame.ColorPicker` is a
    # leaf nothing in ij1 calls — so freeing its row moved no walk. That is the same clause
    # `mechanism_reach --check` used to refuse `StackEditor.convertStackToImages` as a
    # mechanism name, read here as an arithmetic instead of as a refusal.
    assert mechanism_reach.digest(asset.read_text(encoding="utf-8")) == mechanism_reach.DIGEST
    assert MECHANISM not in mechanism_reach.NARROW, (
        "the entry this ticket paid is the broadest there is, not a narrow one")
