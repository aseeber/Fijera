"""`Plugins > Macros > Interactive Interpreter...` — [#607](https://github.com/aseeber/PyFiji/issues/607).

Three oracles, and they answer three different questions.

1. **The committed cell**, `docs/wayfinder/command-effects.tsv:379`. One `wins=` term on both
   ADR 0014 specimens, which is a registered window answering to a title. §1 below.
2. **The pinned ij1 source.** Every literal this row prints — the banner, the seven help
   lines, the exit message, the twelve-line JavaScript crib — is a string constant in
   `Editor.java`, so §3 reads them out of `build/ij1src/ImageJ-1.54p/` and compares rather
   than restating them. #598's rule: a transcription graded against a copy of itself is
   graded against nothing, and a version bump has to turn something red.
3. **`docs/wayfinder/macro-reference.tsv`**, for what the interpreter *answers*. Its `expr`
   group is 132 expressions driven through a running ij1, and its `d` field is each one's
   value rendered by Java's own `Double.toString` — which is exactly what
   `Interpreter.eval` returns for a `v=<expr>` statement, because `doAssignment:840` is
   `log(""+value)`. So §4 grades the new method against ij1's own measured answers, 98 of
   them, with no Fiji launch and no `jjs`.

**No oracle grades the keystroke itself**, and that is worth saying: `wins=` is the only
term the reference records for this row, so everything after the window opens is graded by
ij1's source and by the macro reference and by nothing that was driven through this label.
"""
from __future__ import annotations

import io
import pathlib
import re
import sys

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                      # noqa: E402
import macro_survey as ms                                        # noqa: E402

from pyfiji.ij1 import editor, executer, program                 # noqa: E402
from pyfiji.ij1 import simple_commands                           # noqa: E402
from pyfiji.ij1.interpreter import Interpreter                   # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager              # noqa: E402
from pyfiji.ui.editor import Editor                              # noqa: E402

LABEL = "Interactive Interpreter..."
TITLE = "Interactive Interpreter"

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The pinned tree, read rather than restated. `tests/test_editor.py` reaches it the same way.
IJ1_EDITOR = (pathlib.Path(__file__).resolve().parent.parent
              / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "frame"
              / "Editor.java")


def java_lines():
    """`Editor.java` as a 1-based line list, so a `:nnnn` citation indexes directly."""
    if not IJ1_EDITOR.exists():                                  # pragma: no cover
        pytest.skip(f"no pinned ij1 source at {IJ1_EDITOR}")
    text = io.open(IJ1_EDITOR, encoding="utf-8", newline="").read()
    return [""] + re.split(r"\r?\n", text)


def java_string_literals(line):
    r"""Every `"..."` on one line of Java, unescaped to the string the JVM would build.

    Only the four escapes `Editor.java` actually uses — `\"`, `\\`, `\n`, `\t`. A fifth
    would come back wrong rather than silently right, which is why this is a table and not
    a call to some general unescaper.
    """
    out = []
    for raw in re.findall(r'"((?:[^"\\]|\\.)*)"', line):
        s = raw
        for a, b in (("\\n", "\n"), ("\\t", "\t"), ('\\"', '"'), ("\\\\", "\\")):
            s = s.replace(a, b)
        out.append(s)
    return out


@pytest.fixture(autouse=True)
def _editor_door(app):
    """`editor.show_listener` installed as the bare class, `tests/test_recorder.py`'s shape.

    No `ui/main_window`: the constructor registers the window (`Editor.java:135`) and
    `get_non_image_titles()` answers with it whether or not anything was shown, which is the
    property that lets this row's cell be graded with nothing on screen.

    The teardown calls `program.reset_system_table`, and that is **not** tidiness. A second
    `eval` on one interpreter replaces `Program.systemTable` with the current program's whole
    table (`Interpreter.java:134-142`), and #597 established that a Python process is this
    port's JVM — so a window driven here would move
    `docs/wayfinder/macro-reference.tsv`'s `sysLoc` for every test collected after it.
    """
    saved = editor.show_listener
    editor.show_listener = Editor
    try:
        yield
    finally:
        editor.show_listener = saved
        for window in list(WindowManager.get_all_non_image_windows()):
            window.close()
        WindowManager.reset()
        program.reset_system_table()


def open_row():
    """The row, clicked — `executer.run(LABEL)` and the window it leaves registered."""
    executer.register_menu_rows()
    executer.run(LABEL)
    return WindowManager.get_window(TITLE)


# -- 1. the committed cell ---------------------------------------------------------------

def test_the_committed_cell_is_one_window_and_the_row_produces_exactly_it():
    """`command-effects.tsv:379` — `wins=Results>Results|Interactive Interpreter`.

    The **delta** is asserted rather than the set, `tests/test_recorder.py`'s rule: the
    reference's precondition has a `Results` window up and this port may not.
    """
    row = EFFECTS[LABEL]
    assert row["klass"] == "ij.plugin.SimpleCommands"
    assert row["arg"] == "interactive"
    assert row["outcome"] == "OK"
    assert row["paths"] == "Plugins > Macros > Interactive Interpreter..."
    # Invariant tier: both ADR 0014 specimens recorded the same thing.
    assert row["tier"] == "invariant"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Interactive Interpreter"
    assert row["after_a"] == row["after_b"] == "wins=Results|Interactive Interpreter"

    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [t for t in after.split("|") if t not in before.split("|")]
    assert gained == [TITLE]

    executer.register_menu_rows()
    assert WindowManager.get_non_image_titles() == ()
    executer.run(LABEL)
    assert list(WindowManager.get_non_image_titles()) == gained


def test_the_label_left_the_mechanism_queue_and_its_two_neighbours_did_not():
    """The queue fell by this label and by nothing else on this name.

    `Fonts...` and `Open as Panel` were the other two `SimpleCommands` rows that named
    `a non-image top-level window`; they wanted `ij.plugin.Text`'s window and `ControlPanel`'s
    `TreePanel`, which is why one English phrase covered three rows.

    **One of the two is gone and it never wanted a window at all**
    ([#623](https://github.com/aseeber/PyFiji/issues/623)): `Text.showDialog:49` is
    `GUI.newNonBlockingDialog("Fonts")`, an `ij.gui.GenericDialog` subclass built at #536, so
    the phrase was never true of that row. This test's subject is unaffected — the claim is
    that *this* landing took one label and no others — and the clause about the neighbours is
    kept with the correction attached, because what it was evidence for is that one English
    phrase can cover rows wanting different things, and *wanting nothing of the sort* is the
    sharper version of the same point.

    **And the second neighbour has moved off the phrase too**, at
    [#631](https://github.com/aseeber/PyFiji/issues/631), by the opposite route: that
    landing **built** `ControlPanel`'s `TreePanel`, so `Open as Panel` wanted exactly what
    the phrase said and got it — and still refuses, on the two `Prefs.set` calls at
    `SimpleCommands.java:189-190` that stand in front of the call reaching the window. So the
    three rows one English phrase covered have now left it three different ways: this one by
    running, `Fonts...` because the phrase was never true of it, and `Open as Panel` because
    the phrase came true and was not the end of the row. The clause is kept with both
    corrections attached for the reason the paragraph above gives.

    **And the second neighbour runs as of
    [#649](https://github.com/aseeber/PyFiji/issues/649)**, so all three rows the phrase
    once covered are out of the queue — by three different routes, and the third is
    different again from the two above: `Open as Panel` left because
    [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed the ADR standing in
    front of it, not because anything was built. `ij.plugin.SimpleCommands` has no refusing
    row left at all. The assertion below is rewritten to say that rather than re-pointed,
    because the claim this test holds is *one label and no others*, and the neighbour clause
    was only ever evidence about how far one English phrase can stretch.
    """
    live = cs.live_refusals()
    assert LABEL not in live
    assert "Fonts..." not in live
    assert "Open as Panel" not in live
    assert not simple_commands.MENU_GAPS
    assert LABEL not in simple_commands.MENU_GAPS
    assert simple_commands.MENU_ROWS[LABEL] == "interactive"
    assert "interactive" not in simple_commands.NOT_TRANSCRIBED


def test_the_three_statements_of_the_arm_are_the_three_ij1_has():
    """`SimpleCommands.java:214-218` — the frame, the size, the `create`."""
    win = open_row()
    assert isinstance(win, Editor)
    assert win.get_title() == TITLE                              # :217 via create:288
    assert (win.width(), win.height()) == (600, 500)             # :216
    # `:135` — registered by the constructor, which is what `wins=` reads.
    assert WindowManager.get_window(TITLE) is win


# -- 2. the arm `create` takes for this name and no other ---------------------------------

def test_create_enters_interactive_mode_for_this_name_alone():
    """`Editor.java:346-350`, the arm four documents called unreachable from a row.

    `Untitled` is the control: `Text Window...` builds one through the same `create` and
    must **not** come out in interactive mode.
    """
    win = open_row()
    assert win.interactive_mode is True
    assert win.message_count == 1

    other = Editor()
    other.create("Untitled", "")
    assert other.interactive_mode is False
    assert other.message_count == 0
    assert other.get_text() == ""


def test_the_caret_is_left_at_the_end_of_the_banner():
    """`:348-349` — `setCaretPosition(txt.length())`, and the length is the banner's.

    Load-bearing: `run_macro:1142` reads the caret and walks *backwards* from it, so a caret
    left at 0 by `create:287` would make the first Enter evaluate nothing.
    """
    win = open_row()
    assert win.ta.textCursor().position() == len(win.get_text())
    assert win.get_text().endswith("\n")


def test_entering_twice_is_a_no_op_and_the_help_tail_stops_after_two():
    """`:1228-1229`'s guard, and `:1241`'s `messageCount<=2`."""
    win = open_row()
    text_after_open = win.get_text()
    win.enter_interactive_mode()                                 # :1228, already in mode
    assert win.get_text() == text_after_open
    assert win.message_count == 1

    # Leave and re-enter twice. The second re-entry is the third message overall.
    for expected_count in (2, 3):
        win.interactive_mode = False
        win.enter_interactive_mode()
        assert win.message_count == expected_count
    assert win.get_text().endswith("[Macro interactive mode.]\n")


def test_the_long_text_dialog_is_reachable_only_past_a_rename(monkeypatch):
    """`:1231`'s `GenericDialog` — three conditions, and this row fails two of them.

    The guard wants text over 400 characters **and** a title starting with neither
    `Untitled` nor `Interactive Interpreter`. The row opens an empty window under exactly the
    second name, and `change_extension(".js")` leaves `Interactive Interpreter.js`, which
    still starts with it — so nothing a click can do reaches this dialog. `display:431-440`
    renames without going through `create`, which is the one built path that can, and it is
    driven here so the arm is executed rather than assumed.
    """
    from pyfiji.ij1.generic_dialog import GenericDialog

    shown = []
    monkeypatch.setattr(GenericDialog, "show_dialog",
                        lambda self: shown.append((self.title, self.ok_label)))

    win = open_row()
    win.interactive_mode = False
    win.display("Long.txt", "x" * 401)                           # :435, a rename
    win.enter_interactive_mode()
    assert shown == [("Enter Interactive Mode", "Enter")]
    assert win.interactive_mode is True

    # 400 is not over 400, and the window stays silent.
    shown.clear()
    other = Editor()
    other.display("Short.txt", "x" * 400)
    other.enter_interactive_mode()
    assert shown == []


# -- 3. every literal, against the pinned ij1 source --------------------------------------

def test_the_banner_is_ij1s_own_string():
    """`:1239-1242` assembled from the pinned source, not restated here."""
    src = java_lines()
    assert "String language = title.endsWith" in src[1239]
    assert "messageCount++;" in src[1240]
    assert "messageCount<=2" in src[1241]
    help_tail = java_string_literals(src[1241])[0]
    shell = java_string_literals(src[1242])
    # `:1239` is `title.endsWith(".js")?"JavaScript ":"Macro ";` — three literals, and the
    # **third** is the arm this window takes, because its title has no `.js` on it.
    suffix, js_arm, language = java_string_literals(src[1239])
    assert (suffix, js_arm) == (".js", "JavaScript ")
    expected = shell[0] + language + shell[1] + help_tail + shell[2]

    win = open_row()
    assert win.get_text() == expected
    # Spelled once, so a reader can see it; the assertion above is what grades it.
    assert expected == '[Macro interactive mode. Type "help" for info.]\n'


def test_the_help_text_is_ij1s_seven_lines_in_ij1s_order():
    """`:1166-1176`, with `IJ.isMacOSX()` false — ADR 0001 pins the target at Windows."""
    src = java_lines()
    expected = []
    for n in (1166, 1167, 1168, 1169):
        expected.append(java_string_literals(src[n])[0])
    # `:1170` and `:1175` are `"  "+(IJ.isMacOSX()?"cmd":"ctrl")+"...\n"` — three literals.
    for n in (1170, 1175):
        head, mac, pc, tail = java_string_literals(src[n])
        assert (mac, pc) == ("cmd", "ctrl")
        if n == 1175:
            expected.append(head + pc + tail)
        else:
            ctrl_m = head + pc + tail
    expected.insert(4, ctrl_m)
    expected.append(java_string_literals(src[1176])[0])

    win = open_row()
    win.ta.setFocus()
    QTest.keyClicks(win.ta, "help")
    QTest.keyClick(win.ta, Qt.Key_Return)
    printed = win.get_text().split("help\n", 1)[1]
    assert printed == "".join(expected)
    assert len(expected) == 7


def test_the_exit_message_and_the_javascript_crib_are_ij1s_literals():
    """`:1196`, and `ij1/editor.JS_EXAMPLES` against `:45-58`."""
    src = java_lines()
    assert java_string_literals(src[1196]) == ["[Exiting interactive mode.]\n"]

    # The declaration is found rather than cited, so the thirteen continuation lines are
    # located by `Editor.java`'s own shape: everything from the line after
    # `private static String JS_EXAMPLES =` to the one that ends the statement.
    first = next(n for n, line in enumerate(src) if "String JS_EXAMPLES =" in line) + 1
    last = next(n for n in range(first, len(src)) if src[n].rstrip().endswith(";"))
    assert (first, last) == (47, 59)
    crib = "".join(java_string_literals(src[n])[-1] for n in range(first, last + 1))
    assert editor.JS_EXAMPLES == crib
    assert crib.count("\n") == last - first + 1 == 13


def test_the_door_is_keyreleased_and_keypressed_has_an_empty_body():
    """The finding, pinned so that a version bump that moves either method says so.

    Four documents in this tree named `keyPressed:1135` as the statement that runs a line of
    the Interactive Interpreter. `keyPressed` is `:1086-1088` and its body is one
    commented-out line; `:1135` is inside `keyReleased:1126-1137`. The distinction decides
    the caret arithmetic — see `ui/editor.Editor.key_released`.
    """
    src = java_lines()
    assert src[1086].strip() == "public void keyPressed(KeyEvent e) {"
    assert src[1087].strip() == "//IJ.setKeyDown(e.getKeyCode());"
    assert src[1088].strip() == "}"
    assert src[1126].strip() == "public void keyReleased(KeyEvent e) {"
    assert src[1135].strip() == "if (interactiveMode && e.getKeyChar()=='\\n')"
    assert src[1136].strip() == "runMacro(e);"
    assert src[1137].strip() == "}"
    # And `:1135` is inside `keyReleased`, not merely after it: no method opens in between.
    assert not any("void " in src[n] and "(" in src[n] and src[n].rstrip().endswith("{")
                   for n in range(1127, 1135))


# -- 4. what the window answers, against ij1's measured answers ---------------------------

def _expr_cases():
    """The `expr` group of `macro-reference.tsv`, keyed by case.

    Derived from the file on every run rather than counted here, so a reference that grew
    moves the number this test grades over instead of leaving it behind.
    """
    out = {}
    for r in ms.read_tsv(ms.REFERENCE):
        if r["group"] == "expr":
            out.setdefault(r["case"], {})[r["field"]] = r["value"]
    return out


def gradeable_expr_cases():
    """The subset `eval` can be asked for directly, and why the rest are not in it.

    Two exclusions, both properties of the *question* rather than of the interpreter:

    * **A case with a binding** (`macro_survey.BINDINGS`) needs `x`, `y` or `w` set before
      the expression runs. `run_body` sets them between two `run` calls; `eval` takes one
      string and has nowhere to put them.
    * **A case with a `;` in it** is more than one statement, and `eval` returns what the
      *last* one printed. For `v=0; i=0; while (i<5) {v+=i; i++;}` that is the last `i++`
      and not `v`, so the committed `d` — which is `v` — is answering a different question.
      `doFor:663` also sets `looseSyntax` false and never restores it, so a multi-statement
      source needs the trailing `;` that `run_body`'s wrapper supplies and a bare `eval`
      does not.

    What is left is every single-statement `v=<expression>` ij1 answered `OK`.
    """
    cases = _expr_cases()
    return {case: f for case, f in sorted(cases.items())
            if f.get("outcome") == "OK" and not ms.BINDINGS.get(case) and ";" not in f["src"]}


def test_eval_reproduces_ij1s_own_answer_for_every_single_statement_expression():
    """`Interpreter.eval` against `macro-reference.tsv`'s `d` field, 98 of them.

    The `d` field is the value rendered by Java's `Double.toString`, and
    `doAssignment:840` under `evaluating` is `log(""+value)` — the same rendering. So this
    is not a derivation: it is the committed measurement, compared.

    **It is also what caught two defects.** `:345` and `:840` were transcribed at #578 with
    Python's `str()` in place of `""+value`, which agrees on `3.5` and disagrees on every
    NaN, infinity and exponent: `str(1e16)` is `1e+16` where Java writes `1.0E16`. Nothing
    could run either arm until `eval` existed, so neither had ever been executed.
    """
    WindowManager.set_temp_current_image(ms._temp_image())
    try:
        graded = gradeable_expr_cases()
        wrong = []
        for case, f in graded.items():
            got = Interpreter().eval(f["src"])
            if got != f["d"]:
                wrong.append((case, f["src"], got, f["d"]))
        assert wrong == []
        assert len(graded) == 98
    finally:
        WindowManager.set_temp_current_image(None)


def test_the_special_doubles_are_java_spelled_and_nan_is_not_printed_at_all():
    """Three readings of `toString`, and the third is a guard in `doStatement`.

    `:333`'s `!s.equals("NaN")` means a bare expression whose value is NaN prints **nothing**
    — the window stays silent — while the same value *assigned* comes back as `NaN`, because
    `doAssignment:840` has no such test. Both are ij1's and the asymmetry is the finding.
    """
    assert Interpreter().eval("v=0/0") == "NaN"
    assert Interpreter().eval("v=1/0") == "Infinity"
    assert Interpreter().eval("v=-1/0") == "-Infinity"
    assert Interpreter().eval("0/0") is None                     # :333, the NaN guard
    assert Interpreter().eval("1/0") == "Infinity"


def test_reuse_symbol_table_grows_the_static_and_only_from_the_second_eval():
    """`:116`'s guard and `:134-142`'s replacement, and the figure the reference pins.

    `sysLoc` is 225 on all 29 `tok` cases of `macro-reference.tsv`, measured against an ij1
    that had evaluated nothing. One `eval` on a fresh interpreter leaves it there; the
    second moves it, because `eval:116` is `if (pgm!=null) reuseSymbolTable()`.
    """
    from pyfiji.ij1.program import Program

    base = len(program.system_table())
    assert Program().stLoc == base - 1

    interp = Interpreter()
    interp.eval("qqq=1")
    assert len(program.system_table()) == base                   # :116, pgm was null

    interp.eval("rrr=2")
    grown = len(program.system_table())
    assert grown > base
    assert Program().stLoc == grown - 1

    program.reset_system_table()
    assert len(program.system_table()) == base


# -- 5. the keystroke, end to end ---------------------------------------------------------

def type_line(win, text):
    """What a user does: the characters, then Enter, through Qt's own event delivery.

    `QTest.keyClick` sends a press **and** a release, which is the whole point — the press
    is what puts the newline in the document and the release is what `key_released` sees, in
    that order, exactly as AWT delivers them.
    """
    win.ta.setFocus()
    QTest.keyClicks(win.ta, text)
    QTest.keyClick(win.ta, Qt.Key_Return)


def test_a_typed_statement_runs_and_its_answer_is_inserted_two_spaces_in():
    """The row's whole behaviour after the window opens, in four lines of ij1's output format.

    `insert_text:1249` is `"  "+text+"\\n"`, so every answer is indented by two — which is
    what tells an answer from a line the user typed when both are in one text area.
    """
    win = open_row()
    banner = win.get_text()

    type_line(win, "1+1")
    assert win.get_text() == banner + "1+1\n  2\n"

    type_line(win, "v=round(0.5)")
    assert win.get_text() == banner + "1+1\n  2\nv=round(0.5)\n  1.0\n"

    # `1+1` is a bare expression and goes through `toString`, which returns `IJ.d2s(x,0)`
    # for an integral value; `v=round(0.5)` is an assignment and goes through `""+value`.
    # Two renderings of 2 and 1 in one window, and both are ij1's.


def test_a_statement_that_prints_nothing_inserts_nothing():
    """`:1214`'s `if (rtn!=null)` — `eval` answers `None` for a statement with no value."""
    win = open_row()
    before = win.get_text()
    type_line(win, "x=1; y=2")
    # `x=1; y=2` prints the last assignment; a bare `;` prints nothing at all.
    assert win.get_text() != before
    before = win.get_text()
    type_line(win, ";")
    assert win.get_text() == before + ";\n"


def test_the_banner_is_skipped_by_prefix_rather_than_by_position():
    """`:1212`'s `!code.startsWith("[Macro ")`.

    Putting the caret at the end of the banner line and pressing Enter re-runs that line,
    which is what ij1's own help promises — and the guard is why it is not a syntax error.
    """
    win = open_row()
    banner = win.get_text()
    cursor = win.ta.textCursor()
    cursor.setPosition(len(banner) - 1)                          # end of the banner line
    win.ta.setTextCursor(cursor)
    win.ta.setFocus()
    QTest.keyClick(win.ta, Qt.Key_Return)
    # The newline went in; nothing was evaluated and nothing was inserted.
    assert win.get_text() == banner[:-1] + "\n" + "\n"


def test_quit_leaves_interactive_mode_and_the_next_enter_runs_nothing():
    """`:1192-1196`, and the flag `key_released:1135` reads."""
    win = open_row()
    type_line(win, "quit")
    assert win.interactive_mode is False
    assert win.interpreter is None
    assert win.get_text().endswith("[Exiting interactive mode.]\n")

    after = win.get_text()
    type_line(win, "1+1")
    assert win.get_text() == after + "1+1\n"                     # typed, not evaluated


def test_js_renames_the_window_and_then_every_enter_refuses_by_name():
    """`:1180-1185`, and the absence that sits above all nine arms.

    `change_extension:1221` takes the title up to its **first** dot and appends, so a title
    with no dot gains one rather than swapping an extension. The rename moves `getTitle()`
    and therefore `wins=`, and it does not move the application's `Window` menu, because
    `:1224` is `setTitle` and not `setWindowTitle`.
    """
    win = open_row()
    type_line(win, "js")
    assert win.get_title() == "Interactive Interpreter.js"
    assert win.interactive_mode is True
    assert win.get_text().endswith(
        '[JavaScript interactive mode. Type "help" for info.]\n')

    # `:1151-1155` builds the evaluator before any arm is tested, so even `macro` refuses.
    for line in ("1+1", "macro", "examples", ""):
        with pytest.raises(NotTranscribed) as excinfo:
            type_line(win, line)
        assert "ij.plugin.JavaScriptEvaluator" in str(excinfo.value)


def test_a_key_that_is_not_enter_reaches_no_interpreter():
    """`:1135`'s second conjunct, and the reason the first one is not enough."""
    win = open_row()
    before = win.get_text()
    win.ta.setFocus()
    QTest.keyClicks(win.ta, "abc")
    assert win.get_text() == before + "abc"
    assert win.interpreter is None                               # :1157, never reached


def test_the_listener_is_installed_on_the_text_area_and_not_on_the_frame():
    """`Editor.java:163` is `ta.addKeyListener(this)` — the *text area*'s key, not the frame's.

    A filter on the frame would see nothing: Qt delivers a key to the focused widget, and
    the focused widget is the `QPlainTextEdit`. Driven rather than inspected, because
    `installEventFilter` leaves nothing a test can read back.
    """
    win = open_row()
    before = win.get_text()
    win.setFocus()
    QTest.keyClick(win, Qt.Key_Return)                           # at the frame, not the area
    assert win.get_text() == before
