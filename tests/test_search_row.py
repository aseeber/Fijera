"""`Plugins > Utilities > Search...` and the twelve built-ins behind it — #604.

**The row with no effect to grade**, which is what shapes this file. `Search...` is the
first `ij.jar:` macro row PyFiji has landed whose committed cell
(`docs/wayfinder/command-effects.tsv:392`) is `-` on both specimens: the reference clicked
it, `macros/Search.txt:33`'s modal `Dialog.show()` came up, the operator dismissed it, and
nothing any watched key can see ever moved. The two to three seconds of `ms` are a person,
not work.

So the evidence is split in three and no one part of it would do:

1. **The cell**, asserted as a difference of two 29-key snapshots across the click, with
   `was_canceled` forced — this is what says the dismissal arm leaves the application
   where it found it.
2. **The dialog**, asserted cell by cell: `Search.txt:23-32` is a string field, a labelled
   five-button radio group, two checkboxes and a two-line message, with four `setInsets`
   calls threading through ij1's own argument order. Nothing grades its *pixels* — there
   is no measured geometry for this dialog anywhere — so what is graded is the structure
   and the insets, which are arithmetic this port can be held to.
3. **The other 106 lines**, driven on a scratch folder. The cell cannot reach them and
   they are most of the macro, so a row landed on (1) and (2) alone would be a row whose
   OK button was never pressed. `test_the_whole_search_runs_over_a_scratch_folder` presses
   it.

`radio_button_size`'s assumption is pinned here too (section 6) rather than left in a
docstring: it is the one figure this ticket could not measure.
"""
from __future__ import annotations

import io
import os
import pathlib
import re
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import duplicator, executer, functions              # noqa: E402
from pyfiji.ij1 import generic_dialog as gd_module                  # noqa: E402
from pyfiji.ij1 import ij as ij_module                              # noqa: E402
from pyfiji.ij1 import macro_constants as mc                        # noqa: E402
from pyfiji.ij1 import macro, macro_runner, simple_commands         # noqa: E402
from pyfiji.ij1.functions import Functions                          # noqa: E402
from pyfiji.ij1.ij import IJ                                        # noqa: E402
from pyfiji.ij1.interpreter import Interpreter, MacroCanceled       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                     # noqa: E402

LABEL = "Search..."

ROW = next(r for r in cs.effects() if r["label"] == LABEL)

#: The macro, out of the package data `Macro_Runner.run_macro_from_ij_jar` reads — not out
#: of `build/ij1src`, which is the source tarball and not what ij1 loads.
MACRO_PATH = pathlib.Path(macro_runner.MACROS_DIR) / "Search.txt"


@pytest.fixture(autouse=True)
def _restore():
    """Three process-wide statics this row writes, put back.

    `search_arg` is `SimpleCommands`' own (`:18`), and the other two are the seams the
    tests below swap: `GenericDialog.show_dialog` and `ij.get_directory`. A leaked
    `show_dialog` would make every later dialog in the session answer without being
    shown, which is the loudest possible way for one test file to corrupt a suite.
    """
    saved = (simple_commands.search_arg, gd_module.GenericDialog.show_dialog,
             ij_module.get_directory, IJ.log)
    yield
    (simple_commands.search_arg, gd_module.GenericDialog.show_dialog,
     ij_module.get_directory, IJ.log) = saved


def _answer_dialog(fill=None):
    """Stand in for the user, by replacing `showDialog` and nothing else.

    The dialog is already fully built by the time this runs — every `add*` has gone
    through `ij1/generic_dialog.py` — so the cells it hands back are the real ones and
    `fill` edits them the way `ui/generic_dialog._read_back` does. `fill=None` is the
    cancel the reference took.
    """
    def show(self):
        _answer_dialog.last = self
        if fill is None:
            self.was_canceled = True
            return
        self.was_canceled = False
        fill(self)
    gd_module.GenericDialog.show_dialog = show


def _measure(text, font=None):
    """A measurer of the shape `ij1/generic_dialog.advance` wants — one advance per
    character, which is enough to tell two size *rules* apart and is deliberately not the
    real font: the question here is whether `radio_button_size` is `checkbox_size`, and
    any measurer answers it."""
    return 7 * len(text)


def _pick(gd, text):
    """Click one radio button, as Qt would — `ui/generic_dialog._read_back` copies every
    button's state back, so the exclusivity arrives with it."""
    for cell in gd.cells:
        if cell.kind == "Panel" and cell.children:
            for child in cell.children:
                if child.kind == "RadioButton":
                    child.state = child.text == text


# ---------------------------------------------------------------------------
# 1. The row, and the cell it is graded by
# ---------------------------------------------------------------------------

def test_the_row_runs_and_is_no_longer_a_mechanism_gap():
    """Acceptance criterion 1: the partition moved it out of `NeedsMechanism`.

    Asked of the registry and of the two declarations separately, because a row can be
    half-moved — `MENU_ROWS` without `BUILT_LABELS` is a row `command_survey.is_built`
    still reads as refusing.
    """
    factory, arg = executer.COMMANDS[LABEL]
    assert factory.__name__ != "NeedsMechanism"
    assert arg == "search"
    assert LABEL in simple_commands.MENU_ROWS
    assert LABEL in simple_commands.BUILT_LABELS
    assert LABEL not in simple_commands.MENU_GAPS
    assert "search" not in simple_commands.NOT_TRANSCRIBED


def test_the_committed_cell_is_empty_and_this_click_leaves_it_empty():
    """`command-effects.tsv:392`, both specimens, as a difference of two snapshots.

    The cell records `OK` with `after` and `obs` both `-`, so the assertion is that
    **nothing** in `command_survey.PRODUCED`'s 29 keys moves across the click. That is a
    weaker claim than a digest and it is the only one this row's evidence supports; what
    makes it worth asserting anyway is that a port which ran the macro's *other* 106 lines
    on a cancel — opening the Log, printing a heading, walking the plugins folder — would
    move several of them.
    """
    assert (ROW["after_a"], ROW["after_b"]) == ("-", "-")
    assert (ROW["obs_a"], ROW["obs_b"]) == ("-", "-")
    assert ROW["outcome_a"] == ROW["outcome_b"] == "OK"
    assert ROW["tier"] == "invariant"

    _answer_dialog(None)
    before = cs.observable(sorted(cs.PRODUCED))
    executer.run(LABEL)
    assert cs.observable(sorted(cs.PRODUCED)) == before


def test_the_arm_the_reference_actually_took_is_the_macro_one_and_it_exits_at_line_39(
        tmp_path):
    """**`docs/wayfinder/column-growth-rows.md` §0, applied to this row.**

    #502 established that `tools/command_effects.js:2334` drives **every** row through
    `IJ.run(label, options)` with macro options set, so `GenericDialog.showDialog` takes
    `:1509-1512` — `dispose(); return;` — and no cell in `command-effects.tsv` was taken on
    a path that shows a dialog at all. That is the arm this test drives, and it is a
    *different* arm from the cancel above: nothing is shown, `Dialog.show` does not throw,
    and the macro runs **on** to `:34`.

    What stops it there is a key lookup that returns its default by a hair.
    `addStringField("_", …)` saves the label `macro.trim_key(" ".strip())`, which is the
    **empty string**, so `Macro.getValue(options, "", default)` searches the options for a
    bare `"="`. `"path=<tmp>/o.tif"` contains one at index 4 — and `Macro.java:121-124`
    requires the character before a key not be a letter, `'h'` is, the loop finds no second
    `=`, and the default comes back. So `str` is `""`, `:38-39` is `exit("Search string is
    empty")`, and nothing is logged.

    **Had that one guard not been there, this row would have walked the whole macros and
    plugins tree** looking for a path, which is what makes the clause worth a test rather
    than a comment: the two readings differ by thousands of files.

    Both arms produce the committed `-`, which is why the cell cannot tell them apart.
    """
    ij_module.get_directory = lambda title: str(tmp_path) + os.sep
    logged = []
    IJ.log = logged.append
    # **The arm is asserted and not assumed**, and the first draft asserted the wrong
    # thing: it installed a `show_listener` as a tripwire, and that fires on *neither* arm
    # — on this one because `showDialog` disposes, and on the click one because
    # `arrange_grid` refuses before any listener is reached. Two arms, one reading, no
    # discrimination.
    #
    # `exit("Search string is empty")` is the discriminator, because only this arm gets
    # there: `Functions.exit:2873-2874` calls `IJ.showMessage("Macro", msg)`, which a
    # headless PyFiji prints (`IJ.java:816-817`). A click raises at `layout` eleven lines
    # earlier and prints nothing.
    exits = []
    saved_message = IJ.show_message
    IJ.show_message = lambda *a: exits.append(a)
    thread = threading.current_thread()
    saved_name = thread.name
    thread.name = "Run$_test_604"
    macro.set_options("path=" + str(tmp_path).replace(os.sep, "/") + "/o.tif", thread)
    try:
        before = cs.observable(sorted(cs.PRODUCED))
        executer.run(LABEL)
        assert cs.observable(sorted(cs.PRODUCED)) == before
    finally:
        macro.set_options(None, thread)
        thread.name = saved_name
        IJ.show_message = saved_message
    assert exits == [("Macro", "Search string is empty")], (
        "Search.txt:39 -- which only the macro arm reaches")
    assert logged == [], "nothing is printed, because :39 is reached before any find()"
    assert simple_commands.search_arg == "[aborted]"
    # The key lookup the arm turns on, asserted on its own so a change to `trim_key` or to
    # `get_value`'s letter guard fails here with the reason rather than in the row.
    assert macro.trim_key(" ".strip()) == ""
    assert macro.get_value("path=C:/tmp/o.tif", "", "sentinel") == "sentinel"


def test_the_click_arm_cannot_lay_this_dialog_out_and_that_is_someone_elses_wall():
    """**The honest limit of this row, asserted rather than left to be discovered.**

    A click — as opposed to the macro arm above — reaches `GenericDialog.layout`, and this
    dialog is one `arrange_grid` refuses: its two-line `addMessage` spans both columns and
    wants more width than they give, which is `java.awt.GridBagLayout`'s column-growth
    pass. That pass is **not transcribed**, by a ruling older than this ticket:
    `docs/wayfinder/column-growth-rows.md` is [#502](https://github.com/aseeber/PyFiji/issues/502)
    finding that seven labels sat behind it and it gated **none** of them, because the wall
    is in front of a click and every committed cell is a macro-arm cell. The mechanism
    entry was retired on that finding.

    `Search...` is a further label in that position and a **sharper** one than the seven:
    for `FFT Options...` or `Reduce Dimensionality...` the dialog is a step on the way to
    work, and here the dialog is the whole row. So this is the case #502's ruling is most
    load-bearing for, and the honest statement is that the row's macro arm is complete, its
    committed cell is reproduced on the arm the reference took, and a human clicking the
    menu item gets `arrange_grid`'s refusal and not a window.

    Asserted so that the day somebody transcribes the growth pass, this test fails and
    points at the row that becomes clickable.
    """
    gd = gd_module.GenericDialog("Search")
    gd.add_string_field("_", "", 20)
    gd.set_insets(2, 20, 0)
    gd.add_radio_button_group(
        "Search:", ["Macros", "Scripts", "Java", "ImageJ folder", "Choose..."],
        5, 1, "Macros")
    gd.set_insets(0, 20, 0)
    gd.add_checkbox("Search_contents", True)
    gd.add_checkbox("Ignore case", False)
    gd.set_insets(10, 0, 0)
    gd.add_message("In the Log window, to open a file,\ndouble-click on its file path.")
    gd._add_buttons()
    with pytest.raises(NotTranscribed, match="column-growth pass"):
        gd.layout(lambda text, font=None: 7 * len(text))


def test_a_cancel_leaves_ij1s_own_aborted_string_in_the_static():
    """`Macro_Runner.runMacro:173` — and the static is the whole of `search()`'s effect.

    Worth its own test because it is the one thing the empty cell cannot see and the one
    thing `SimpleCommands.search` exists to do: `searchArg` is a field, the next click
    reads it, and ij1's answer for a cancelled macro is the four-syllable literal and not
    a null.
    """
    _answer_dialog(None)
    assert simple_commands.search_arg is None
    executer.run(LABEL)
    assert simple_commands.search_arg == "[aborted]"


def test_the_macro_file_is_the_jars_own_bytes():
    """`macro-reference.tsv`'s `jar Search` group, against the committed package data.

    `.gitattributes` keeps `src/pyfiji/ij1/macros/*.txt` out of git's line-ending
    rewriting for exactly this: the file is 4242 bytes with LF and a CRLF checkout would
    be 139 bytes longer and a different digest.
    """
    import hashlib

    reference = {}
    for line in io.open("docs/wayfinder/macro-reference.tsv",
                        encoding="utf-8", newline="").read().splitlines():
        parts = line.split("\t")
        if len(parts) == 4 and parts[0] == "jar" and parts[1] == "Search":
            reference[parts[2]] = parts[3]
    assert reference, "the reference still carries a jar group for this macro"
    raw = MACRO_PATH.read_bytes()
    assert len(raw) == int(reference["bytes"])
    assert hashlib.sha256(raw).hexdigest()[:8] == reference["sha8"]
    # `utf8sha8 == sha8` in the reference, which is the measurement saying the file is
    # pure ASCII — so `macro_runner.MACRO_CHARSET`'s declared divergence from ij1's
    # platform-default reader cannot bite on this one, where it does on `InvertAllLuts`.
    assert reference["utf8sha8"] == reference["sha8"]


# ---------------------------------------------------------------------------
# 2. The dialog `Search.txt:23-32` lays out
# ---------------------------------------------------------------------------

def _laid_out():
    _answer_dialog(None)
    executer.run(LABEL)
    return _answer_dialog.last


def test_the_dialog_is_the_seven_cells_the_macro_asks_for():
    """`macros/Search.txt:23-32`, cell by cell, in order.

    Seven cells for six `Dialog.add*` calls, because `addRadioButtonGroup` with a label
    adds two (`GenericDialog.java:718` calls `addMessage` and `:726` adds the panel) — the
    asymmetry a reader of the macro would not predict and the reason the group's own
    insets are not the ones `setInsets` was called with.
    """
    gd = _laid_out()
    assert gd.title == "Search"
    kinds = [(c.kind, c.text) for c in gd.cells]
    assert kinds == [
        ("Label", " "),                   # :24, `_` is addStringField's space
        ("TextField", ""),
        ("Label", "Search:"),             # :27, through addRadioButtonGroup's label arm
        ("Panel", None),
        ("Checkbox", "Search contents"),  # :29, `_` expanded by addCheckbox
        ("Checkbox", "Ignore case"),      # :30
        ("Label", "In the Log window, to open a file,\ndouble-click on its file path."),
    ]
    assert gd.cells[1].columns == 20, ":24's third argument"
    assert gd.cells[4].state is True and gd.cells[5].state is False   # :6-7's defaults


def test_the_radio_group_is_five_buttons_in_one_column_with_macros_selected():
    """`:25`'s five items under `:27`'s `GridLayout(5, 1, 0, 0)`.

    The kind is `RadioButton` and not `Checkbox`, which is ADR 0002 splitting what AWT
    fuses — ij1 builds `new Checkbox(item, cg, …)` and Windows draws it round. A port that
    reused the `Checkbox` kind would lay out the same boxes and draw the wrong widget.
    """
    panel = _laid_out().cells[3]
    assert panel.grid == (5, 1, 0, 0)
    assert [(c.kind, c.text, c.state) for c in panel.children] == [
        ("RadioButton", "Macros", True),       # :8's default
        ("RadioButton", "Scripts", False),
        ("RadioButton", "Java", False),
        ("RadioButton", "ImageJ folder", False),
        ("RadioButton", "Choose...", False)]


def test_the_four_set_insets_land_where_ij1s_argument_order_puts_them():
    """**The one piece of this dialog's geometry that is arithmetic rather than a peer.**

    `Search.txt` calls `Dialog.setInsets` three times and the group consumes a fourth
    default, and where each lands is decided by a statement *order* inside
    `addRadioButtonGroup`: `:712`'s `getInsets(5, 10, 0, 0)` reads the pending custom
    value **before** the label arm, so `:26`'s `setInsets(2,20,0)` is spent on the group
    and the label is then given `setInsets(10, insets.left, 0)` by `:717`. Reading `:712`
    after the `addMessage` instead — which is the natural way to write it — swaps the two
    rows' top insets and shifts the group left by ten.

    So this is a four-row assertion about one off-by-one-statement, and it is the only
    thing standing between the built dialog and a plausible wrong one.
    """
    cells = _laid_out().cells
    assert cells[2].insets == (10, 20, 0, 0)   # :717, the group's own label
    assert cells[3].insets == (2, 30, 0, 0)    # :719-720, top=2 and left+10
    assert cells[4].insets == (0, 20, 0, 0)    # :28's setInsets(0,20,0)
    assert cells[5].insets == (0, 20, 0, 0)    # addCheckbox's own, the custom spent
    assert cells[6].insets == (10, 0, 0, 0)    # :31's setInsets(10,0,0)


# ---------------------------------------------------------------------------
# 3. `getNextRadioButton`'s three answers
# ---------------------------------------------------------------------------

def test_an_unused_radio_reader_answers_none_and_not_an_empty_string():
    """`GenericDialog.java:1440-1441` — the odd one out among the six read-backs.

    `getNextChoice` answers `""` and `getNextChoiceIndex` answers `-1`; this one answers
    `null`, and `Functions.doDialog:4171` hands it straight to the macro.
    """
    assert gd_module.GenericDialog("x").get_next_radio_button() is None


def test_a_group_with_nothing_selected_answers_the_four_character_string_null():
    """`:1445` — the literal, which is not an empty string and not a `None`.

    Reached by a `defaultItem` that matches no item, which `macros/Search.txt` cannot
    produce (`:8`'s default is `:25`'s first item) and a plugin can.
    """
    gd = gd_module.GenericDialog("x")
    gd.add_radio_button_group("L", ["a", "b"], 2, 1, "neither")
    assert gd.get_next_radio_button() == "null"


def test_the_reader_walks_groups_in_order_and_resets_with_the_other_five():
    """`radioButtonIndex` is `resetCounters`' sixth reset (`:1604`)."""
    gd = gd_module.GenericDialog("x")
    gd.add_radio_button_group("One", ["a", "b"], 2, 1, "b")
    gd.add_radio_button_group("Two", ["c", "d"], 1, 2, "c")
    assert [gd.get_next_radio_button(), gd.get_next_radio_button()] == ["b", "c"]
    gd.reset_counters()
    assert gd.get_next_radio_button() == "b"


def test_an_anonymous_group_invents_rbg_one_and_not_rbg_zero():
    """`:714`'s `"rbg"+radioButtonGroups.size()`, read **after** the append.

    The macro key a recorder and a macro-options read use, so the off-by-one is
    observable from outside: a plugin whose first anonymous group is addressed as `rbg0`
    gets nothing.
    """
    gd = gd_module.GenericDialog("x")
    panel = gd.add_radio_button_group("", ["a"], 1, 1, "a")
    assert gd.labels[id(panel)] == "rbg1"


# ---------------------------------------------------------------------------
# 4. The other 106 lines, which no committed cell reaches
# ---------------------------------------------------------------------------

def test_the_whole_search_runs_over_a_scratch_folder(tmp_path):
    """**The OK button, pressed.**

    `Search.txt` below `:33` is a recursive directory walk with an extension filter, a
    content match that prints at most eight numbered lines per file, a name match, a
    status count and a return value. None of it is in the cell, all of it is what the row
    is *for*, and every one of this ticket's twelve built-ins is on this path.

    The folder is built to exercise the four edits `getFileList` makes and the extension
    filter around them: `a.txt` matches by content on line 2, `sub/needle_name.txt`
    matches by name only, `b.ijm` is scanned and does not match, `skip.bin` contains the
    term and has no listed extension, and `.hidden.txt` is dropped by `:1555` before the
    filter ever sees it.

    The return value is the assertion that ties the macro's own arithmetic together:
    `:72` rebuilds `str|contents|ignore|search` out of four variables that came back
    through `Dialog.getString`, two `Dialog.getCheckbox`es and `Dialog.getRadioButton`, so
    one wrong read-back changes it.
    """
    (tmp_path / "sub").mkdir()
    io.open(tmp_path / "a.txt", "w", encoding="utf-8", newline="").write(
        "alpha\nBETA needle here\ngamma\n")
    io.open(tmp_path / "b.ijm", "w", encoding="utf-8", newline="").write("no match\n")
    io.open(tmp_path / "sub" / "needle_name.txt", "w", encoding="utf-8",
            newline="").write("nothing\n")
    io.open(tmp_path / "skip.bin", "w", encoding="utf-8", newline="").write("needle\n")
    io.open(tmp_path / ".hidden.txt", "w", encoding="utf-8", newline="").write("needle\n")

    root = str(tmp_path) + os.sep
    real = ij_module.get_directory
    ij_module.get_directory = lambda title: (
        root if title in ("macros", "imagej") else "" if title == "plugins"
        else real(title))

    logged = []
    IJ.log = logged.append

    def fill(gd):
        gd.string_field[0].text = "needle"
        _pick(gd, "Macros")
    _answer_dialog(fill)
    executer.run(LABEL)

    assert simple_commands.search_arg == "needle|1|0|Macros"         # :72
    assert IJ.statuses[-1] == "2 matches"                            # :111
    body = [s for s in logged if s]
    assert body[1] == str(tmp_path / "a.txt")
    assert body[2] == "2: BETA needle here"                          # :99, 1-based
    assert str(tmp_path / "sub") + "/needle_name.txt" in body        # :122, with :1561's /
    assert not any("skip.bin" in s for s in logged), ":127's extension filter"
    assert not any("hidden" in s for s in logged), ":1555's dot-file drop"
    assert logged[0].startswith("\\\\Heading: ") or logged[0].startswith("\\Heading: ")


def test_an_empty_search_string_exits_before_walking_anything(tmp_path):
    """`:38-39`'s `exit("Search string is empty")` — the macro's own guard, which is a
    second way out of this row and reaches `Functions.exit`'s message arm."""
    ij_module.get_directory = lambda title: str(tmp_path) + os.sep
    logged = []
    IJ.log = logged.append
    _answer_dialog(lambda gd: _pick(gd, "Macros"))
    executer.run(LABEL)
    assert not any("Heading" in s for s in logged)


# ---------------------------------------------------------------------------
# 5. The twelve built-ins, where their behaviour is not what the name says
# ---------------------------------------------------------------------------

def _run(src, arg=None):
    """One macro, with its log captured. Returns `(return value, [logged lines])`."""
    logged = []
    IJ.log = logged.append
    rtn = macro_runner.Macro_Runner().run_macro(src, arg)
    return rtn, logged


def test_parse_int_rounds_because_its_base_ten_arm_parses_a_double():
    """`Functions.java:3652-3653` — `parseInt("3.7")` is 4.

    The arm only reaches `Integer.parseInt` when a radix is given (`:3656`), so the
    function's name describes its *return* and not its parse. `Math.round` is
    floor(x+0.5), which disagrees with Python's banker's rounding on every half.
    """
    assert _run('print(""+parseInt("3.7"));')[1] == ["4"]
    assert _run('print(""+parseInt("2.5"));')[1] == ["3"]      # Python's round() gives 2
    assert _run('print(""+parseInt("12 34"));')[1] == ["12"]   # :3637's space truncation
    assert _run('print(""+parseInt("ff", 16));')[1] == ["255"]
    assert _run('print(""+parseInt("ff", 99));')[1] == ["NaN"]  # :3648, radix folds to 10
    assert _run('print(""+parseInt("oops"));')[1] == ["NaN"]


def test_split_has_three_rules_and_the_delimiter_decides_which():
    """`Functions.java:1528-1535`.

    A lone comma is a regex with empty fields kept; anything else is a
    `StringTokenizer` over the delimiter's *characters*, which drops them. So the two
    spellings below differ on consecutive delimiters, and `macros/Search.txt:12`'s `"|"`
    takes the second — had it taken the first it would have been a regex alternation and
    split every character apart.
    """
    assert _run('a=split("x,,y", ","); print(""+a.length);')[1] == ["3"]
    assert _run('a=split("x||y", "|"); print(""+a.length);')[1] == ["2"]
    assert _run('a=split("a b\\tc"); print(""+a.length);')[1] == ["3"]   # :1534, whitespace
    assert _run('a=split("a1b2c", "(\\\\d)"); print(""+a.length);')[1] == ["3"]  # :1530-1533


def test_split_on_a_newline_is_a_reader_and_not_a_delimiter_set():
    """`Tools.java:251-252` routes it to `splitLines`, which is a `BufferedReader`.

    The branch `ij1/duplicator.split`'s docstring called unreachable for 237 tickets;
    `macros/Search.txt:92` is the caller that arrived. What it buys is CRLF: a tokenizer
    over `"\\n"` would leave a `\\r` on the end of every line of a Windows file.
    """
    assert duplicator.split("a\r\nb", "\n") == ["a", "b"]
    assert duplicator.split("a\n\nb", "\n") == ["a", "", "b"], "readLine keeps the blank"
    assert duplicator.split("a\n\nb", "\nx") == ["a", "b"], "the tokenizer does not"
    assert duplicator.split("a\nb\n", "\n") == ["a", "b"], "no empty final element"


def test_get_file_list_makes_four_edits_to_the_folder(tmp_path):
    """`Functions.java:1544-1576` — a trailing slash, two dropped names, no sort, and an
    empty array for everything that is not a readable directory."""
    (tmp_path / "d").mkdir()
    for name in ("z.txt", ".dot", "Thumbs.db", "a.txt"):
        io.open(tmp_path / name, "w", encoding="utf-8", newline="").write("x")
    rtn, logged = _run('a=getFileList("%s"); for(i=0;i<a.length;i++) print(a[i]);'
                       % str(tmp_path).replace("\\", "/"))
    assert sorted(logged) == ["a.txt", "d/", "z.txt"]
    assert _run('a=getFileList("%s"); print(""+a.length);'
                % str(tmp_path / "nope").replace("\\", "/"))[1] == ["0"]
    assert _run('a=getFileList("%s"); print(""+a.length);'
                % str(tmp_path / "a.txt").replace("\\", "/"))[1] == ["0"], "a file, not a dir"


def test_get_argument_turns_a_missing_argument_into_an_empty_string():
    """`Functions.java:264` — the whole built-in, and the fold is ij1's.

    `macros/Search.txt:11` compares the result against `""`, so a `None` reaching the
    macro would make that comparison false on the very call that has no argument.
    """
    assert _run('print("["+getArgument+"]");')[1] == ["[]"]
    assert _run('print("["+getArgument+"]");', "hi")[1] == ["[hi]"]


def test_print_joins_its_arguments_with_single_spaces():
    """`:3682-3688` — a `StringBuffer` and a `" "` per extra argument."""
    assert _run('print("a", "b", "c");')[1] == ["a b c"]


def test_file_exists_answers_the_strings_one_and_zero(tmp_path):
    """`:4425-4426` — the whole `File` namespace is in the `STRING_FUNCTION` band, so a
    predicate comes back as text and the language coerces it where `Search.txt:41` uses
    it as a condition."""
    p = tmp_path / "f.txt"
    io.open(p, "w", encoding="utf-8", newline="").write("x")
    q = str(p).replace("\\", "/")
    assert _run('print("["+File.exists("%s")+"]");' % q)[1] == ["[1]"]
    assert _run('print("["+File.exists("%s.nope")+"]");' % q)[1] == ["[0]"]


def test_open_as_string_normalises_line_endings_and_adds_a_final_newline(tmp_path):
    """`IJ.java:2239-2243` — `readLine()` plus `"\\n"`, which is not the file's bytes.

    Both halves are observable on one file: the CRLF comes back as a single `\\n`, and
    the missing final newline is supplied. A port that used `read()` would get the first
    wrong and a port that used `splitlines()` alone would get the second.
    """
    p = tmp_path / "f.txt"
    io.open(p, "wb").write(b"a\r\nb")
    assert IJ.open_as_string(str(p)) == "a\nb\n"


def test_open_as_string_returns_an_error_string_and_the_caller_untangles_it(tmp_path):
    """`IJ.java:2232-2233` and `Functions.java:4543-4544` — one `String` slot, three
    meanings, and the prefix is a protocol between two methods.

    The macro-level observable is that a missing file is an interpreter *error* and not
    the text `"Error: file not found"` arriving in a variable. The **exception** says
    `Macro canceled` either way — `Interpreter.error:1357-1408` puts the detail in
    `errorMessage` and raises ij1's one abort — so the assertion is on the field, which is
    where ij1 puts it too.
    """
    assert IJ.open_as_string(str(tmp_path / "nope")) == "Error: file not found"
    interp = Interpreter()
    with pytest.raises(MacroCanceled):
        interp.run('s=File.openAsString("%s");'
                   % str(tmp_path / "nope").replace("\\", "/"))
    assert interp.errorMessage == "Error: file not found"


def test_show_status_and_show_progress_report_through_ij(tmp_path):
    """`:2893` and `:2906` — and the two-argument progress fraction carries ij1's `+1`,
    so a zero-based loop reaches 1.0 on its last pass rather than one step short."""
    before = len(IJ.progress)
    _run('showStatus("hello"); showProgress(4, 5);')
    assert IJ.statuses[-1] == "hello"
    assert IJ.progress[before] == 1.0                              # (4+1)/5


def test_finish_up_erases_a_progress_bar_the_macro_left_on_screen():
    """`Interpreter.java:2080-2081`, which arrived with the built-in that sets its flag.

    `IJ.showProgress(0, 0)` is the overload whose `finalIndex==0` reports -1 and erases,
    so the last reading after a macro that showed progress is negative and not a
    fraction.
    """
    _run('showProgress(1, 10);')
    assert IJ.progress[-1] == -1.0


# ---------------------------------------------------------------------------
# 6. What is declared absent, named rather than silently working
# ---------------------------------------------------------------------------

def test_the_declared_dialog_and_file_members_split_the_two_namespaces_exactly():
    """Both declarations graded against `Functions.java` itself, so an ij1 upgrade that
    adds a member fails here rather than leaving it to fall through to *Unrecognized*."""
    java = pathlib.Path(
        "build/ij1src/ImageJ-1.54p/ij/macro/Functions.java").read_text(encoding="utf-8")
    if not java:
        pytest.skip("no pinned ij1 source")
    import re

    body = java[java.index("String doDialog()"):java.index("void addCheckboxGroup(")]
    declared = set(Functions.DIALOG_MEMBERS) | set(Functions.DIALOG_MEMBERS_ABSENT)
    assert set(re.findall(r'name\.equals\("(\w+)"\)', body)) == declared
    assert not set(Functions.DIALOG_MEMBERS) & set(Functions.DIALOG_MEMBERS_ABSENT)

    body = java[java.index("String doFile()"):java.index("private void openSequence()")]
    declared = (set(Functions.FILE_MEMBERS) | set(Functions.FILE_MEMBERS_ABSENT)
                | set(Functions.FILE_MEMBERS_ABSENT2))
    assert set(re.findall(r'name\.equals\("(\w+)"\)', body)) == declared
    assert (set(re.findall(r'name\.startsWith\("(\w+)"\)', body))
            == set(Functions.FILE_PREFIXES) | set(Functions.FILE_PREFIXES_ABSENT) | set(Functions.FILE_PREFIXES_ABSENT2))
    # 30 -> 12 in Batch 6 -> 11 in Batch 15 -> 2 in Batch 20 (B20-1 built File.open/close/openAsRawString/directory/name/nameWithoutExtension/setDefaultDir/getDefaultDir/openSequence).
    assert Functions.FILE_ABSENT_COUNT == 2


@pytest.mark.parametrize("src,name", [
    ('Dialog.create("t"); Dialog.addImage("x");', "Dialog.addImage"),
    ('Dialog.create("t"); Dialog.addMessage("m", 14);', "Dialog.addMessage"),
    ('s=File.openDialog("t");', "File.openDialog"),
    ('print("[Log]", "x");', 'print("[Title]"'),
    ('showStatus("!busy");', 'showStatus("!...")'),
])
def test_every_unbuilt_arm_refuses_by_name_rather_than_doing_something_else(src, name):
    """ADR 0018 §2, per arm.

    Each of these is a statement ij1 has and this port does not, inside a built-in it
    does. The failure they are here to prevent is the quiet one: `print("[Log]", s)` and
    `print(s)` reach different ij1 code, so a port that joined-and-logged both would
    silently redirect the first and no count anywhere would notice.
    """
    # **Driven through `Interpreter.run` and not `Macro_Runner.runMacro`**, because
    # `Macro_Runner.java:165` catches `Throwable` and answers `"[aborted]"` — so a test
    # that went in through the runner would assert nothing at all about which arm fired.
    with pytest.raises(NotTranscribed, match=re.escape(name)):
        Interpreter().run(src)


def test_the_radio_button_metric_is_the_checkbox_metric_and_that_is_unmeasured():
    """**The one figure #604 could not pay**, pinned so that paying it is a visible change.

    `docs/wayfinder/awt-peer-metrics.tsv` sweeps `new Checkbox(label)`; ij1's radio
    buttons are `new Checkbox(label, cg, state)`, and whether the Windows peer sizes the
    two alike is unmeasured here. `radio_button_size` delegates and says so.

    Nothing in this tree grades it — this row's cell is `-` and carries no geometry — so
    the assertion is of the *delegation*, not of the number. A ticket that measures a
    `sweep:CheckboxGrouped` row and finds a different pad will fail this test, which is
    the point: the assumption cannot be retired quietly.
    """
    measure = _measure
    for text in ("Macros", "ImageJ folder", "Choose..."):
        assert (gd_module.radio_button_size(text, measure)
                == gd_module.checkbox_size(text, measure))
    rows = io.open("docs/wayfinder/awt-peer-metrics.tsv",
                   encoding="utf-8", newline="").read()
    assert "sweep:CheckboxGrouped" not in rows, (
        "the measurement that would retire radio_button_size's assumption")


# ---------------------------------------------------------------------------
# 7. The slice, as data
# ---------------------------------------------------------------------------

def test_the_fifteen_ids_this_ticket_added_are_twelve_names_and_three_passengers():
    """The bill was twelve and the slice is fifteen, and the gap is ij1's `switch`.

    `startsWith`, `getDir` and `write` each share a `case` with a billed name (`:225`,
    `:263`, `:105`), so they could not be left out without inventing a distinction ij1
    does not make. Derived from the dispatchers rather than listed: each of the fifteen
    must *not* refuse, and `test_built_ids_and_the_five_dispatchers_agree_in_both_
    directions` in `tests/test_macro_language.py` is the other half.
    """
    billed = {"File", "endsWith", "getArgument", "getDirectory", "getFileList",
              "getString", "indexOf", "parseInt", "print", "showProgress",
              "showStatus", "split"}
    passengers = {"startsWith", "getDir", "write"}
    names = {mc.FUNCTION_NAMES[i] for i in functions.BUILT_IDS}
    assert billed <= names and passengers <= names
    # **55 -> 67 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, whose twelve
    # ids are `macros/ShowAllLuts.txt`'s whole bill and have **no passengers at all**:
    # every one of them has a `case` of its own (`Functions.java:101`, `:110`, `:111`,
    # `:112`, `:116`, `:125`, `:150`, `:151`, `:160`, `:164`, `:168`, `:302`). So the
    # reading this test is named for -- *the bill was twelve and the slice is fifteen, and
    # the gap is ij1's switch* -- has its control: a second twelve-name bill, paid whole,
    # costing exactly twelve ids. The gap is a property of which `case` labels ij1 shares
    # and of nothing about the ticket.
    # **67 -> 68 with Batch 5 (`B5-2`)**: built `roiManager` (`_ROI_MANAGER = 1048`).
    # **68 -> 115 with Batch 6 (`B6-1`/`B6-2`/`B6-3`)**.
    # **115 -> 118 with Batch 15 (`B15-3`)**: built `bitDepth`, `getThreshold`, `lastIndexOf`.
    # **118 -> 119 with Batch 17 (`B17-1`)**: built `getProfile` (`mc.GET_PROFILE = 3000`).
    assert len(functions.BUILT_IDS) == 119
