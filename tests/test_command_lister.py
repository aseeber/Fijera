"""One class, one row, and a window whose every line is computable — #338.

`ij.plugin.CommandLister` backs `Plugins ▸ Shortcuts ▸ List Shortcuts`, the one row of that
submenu [#306](https://github.com/aseeber/PyFiji/issues/306) left behind, and the row's whole
committed observable is a window: `command-effects.tsv:384` recorded
`wins=Results|Keyboard Shortcuts` on both specimens and no other field at all.

THE EVIDENCE, AND WHY IT IS STRONGER THAN A ROW WHOSE CELL IS A WINDOW USUALLY GETS
===================================================================================
Three shapes:

* **Against ij1's own bytecode, run under `jjs` with no Fiji anywhere.**
  `docs/wayfinder/command-lister-reference.tsv` is `tools/command_lister_reference.js`'s
  output: `KeyEvent.getKeyText` per key code, `addShortcutsToVector` reached by reflection
  with tables of the oracle's own, `String.contains` for the `(macro)` test,
  `Arrays.sort(…, CASE_INSENSITIVE_ORDER)` for the order, and — from the two shortcut tables
  `tools/command_inventory.js` measured off the team's running install — every line of the
  window this row would draw. The env table says `menus.loaded=false`, so those answers are
  ij1's and not this install's.
* **Against ij1's own source**, sliced out of `build/ij1src` rather than copied into a test,
  which is `test_hotkeys.RUN_BODY`'s arrangement. The three findings that turn on a single
  Java line are asserted that way, so an upgrade that changes one fails here instead of
  leaving a stale sentence.
* **Against the registry and the live tables**: the gap key is a label the command table
  really draws, the gap sentence names exactly one declared mechanism, and the class is
  reached by exactly one command-table entry in the whole bar.

WHAT IS NOT TESTED HERE, AND WHY
================================
`showList`'s window, which was this row's mechanism until
[#483](https://github.com/aseeber/PyFiji/issues/483) built `ij.text.TextWindow`. The window
is now `tests/test_text_window.py`'s subject — including this row's committed cell, which is
the one #150's landing rule asks that ticket for — and what this file keeps is the half it
always had: everything above the window, graded line by line against ij1's own.
§4 below is the registration, and it is the only part of this file #483 moved.

And `command_lister.shortcut_lines()` is **not** compared with the reference's `window` group.
That function reads `menus.shortcuts()`, which is PyFiji's own bar; the reference's lines come
from the install's two tables. Whether those two agree is a different claim with a different
oracle — `menus.shortcuts` reports more entries than the vendored props file alone can
produce — and a comparison that conflated them would have failed for that reason while
reporting this class as wrong. `test_the_live_bar_feeds_the_same_shapes` is what keeps the
live path covered without asking it that question.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_lister_survey as cls                                # noqa: E402

from pyfiji import fiji_menubar                                    # noqa: E402
from pyfiji.ij1 import command_lister, executer, hotkeys, menus    # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
JAVA_PATH = IJ1 / "plugin" / "CommandLister.java"

#: The row's label, as `IJ_Props.txt`'s `shortcuts04` spells it. No trailing space on this
#: one — two of its neighbours have one and `hotkeys.MENU_GAPS` says what a table written
#: without it costs — and `test_the_gap_label_is_the_command_tables_own` is what proves this
#: spelling rather than asserting it.
LABEL = "List Shortcuts"


def java() -> str:
    """ij1's source for the class, or a skip where the tree is not unpacked.

    `build/ij1src` is gitignored, so a clone without it must not fail this file — the same
    arrangement `tools/check_sweep.py` describes for `mechanism_reach`.
    """
    if not JAVA_PATH.exists():
        pytest.skip(f"no ij1 source tree at {IJ1}")
    return JAVA_PATH.read_text(encoding="utf-8")


def body(source: str, signature: str) -> str:
    """One method's body, sliced on its signature and the file's own closing indent."""
    return source.split(signature)[1].split("\n\t}")[0]


# ---------------------------------------------------------------------------
# 1. The reference — every cell ij1 produced
# ---------------------------------------------------------------------------

REFERENCE = cls.read_reference()


def test_the_reference_is_there_and_measured_ij1_rather_than_this_desktop():
    """The two env assertions, read rather than trusted.

    `prefs.loaded` is #89's rule — a JVM that read this machine's `IJ_Prefs.txt` measured
    this machine. `menus.loaded` is this reference's own and the sharper of the two: asking
    `ij.Menus` anything initialises it, so the oracle reaches `addShortcutsToVector` by
    reflection with tables of its own and reports out of the class loader whether that held.
    """
    env = cls.read_env()
    assert env["prefs.loaded"] == "false"
    assert env["menus.loadedBefore"] == "false"
    assert env["menus.loaded"] == "false"
    assert env["jar"] == "ij-1.54p.jar"


@pytest.mark.parametrize("row", REFERENCE,
                         ids=[f"{r['group']}-{r['name']}" for r in REFERENCE])
def test_every_reference_cell_is_reproduced(row):
    """One test per cell, so a divergence names the code and not the table.

    `cls.port_answer` is the same function `--compare` calls, which is deliberate: two
    spellings of *"what does PyFiji say here"* is how a survey and its test drift into
    asking different questions.
    """
    port = cls.port_answer(row)
    assert cls.agrees(row, port), (
        f"{row['group']}/{row['name']}: ij1 {cls.unescape(row['value'])!r} != {port!r}")


def test_the_reference_covers_every_group_the_survey_can_answer():
    """No group may be empty, because an empty one passes the parametrised test silently.

    The groups are named here rather than counted: a reference that lost its `window` rows
    would still be *all agreeing* and this is what says so.
    """
    groups = {r["group"] for r in REFERENCE}
    assert groups == {"keytext", "entry", "macrotag", "sort", "window", "literal"}
    assert len([r for r in REFERENCE if r["group"] == "window"]) == \
        len(cls.window_lines())


def test_the_window_is_the_two_measured_tables_and_nothing_else():
    """The line count is the two tables' sizes, derived from the install measurement.

    Not a pinned 58: `addShortcutsToVector` appends one entry per key, so the window's length
    is `len(shortcuts) + len(macroShortcuts)` and reading it off the file is what makes this
    fail when the measurement changes rather than when the constant goes stale.
    """
    shortcuts, macro = cls.install_tables()
    env = cls.read_env()
    assert len(shortcuts) == int(env["keys.shortcuts"])
    assert len(macro) == int(env["keys.macroShortcuts"])
    assert len(cls.window_lines()) == len(shortcuts) + len(macro)


#: What each of the four decisions inside `addShortcutsToVector` and `showList` is worth, in
#: reference cells moved when it is deleted. Pinned because the *spread* is the finding and a
#: spread nothing derives is a sentence: the `(macro)` mark is the cheapest decision in the
#: class to get wrong and the one a whole-table comparison would almost miss, which is why the
#: reference carries a `macrotag` group instead of leaving the claim to the window.
#:
#: `docs/wayfinder/command-lister-rows.md` §3 quotes these four numbers, and
#: `test_each_decision_is_worth_the_cells_the_note_says` is what keeps them honest.
MUTANTS_WORTH = {
    "no leading space": 21,
    "no case fold": 29,
    "no shift decode": 59,
    "the mark without its separator": 2,
}


def _without(space=True, fold=True, decode=True):
    """`add_shortcuts_to_vector` with one of its three decisions deleted.

    A missing decode leaves `get_key_text` with a code it has no measurement for, and the
    stand-in is ij1's own answer there rather than a raise — otherwise the mutant would fail
    by crashing, which measures nothing about the reference.
    """
    def add(shortcuts, v):
        for key in list(shortcuts):
            code, upper = key, False
            if decode and code in command_lister.SHIFT_ENCODED:
                upper, code = True, code - command_lister.SHIFT_OFFSET
            try:
                text = command_lister.get_key_text(code)
            except ValueError:
                text = cls.UNKNOWN_PREFIX + format(code, "x")
            if fold and not upper and len(text) == 1 and "A" <= text <= "Z":
                text = text.lower()
            if space and len(text) > 1:
                text = " " + text
            v.append(text + "\t" + shortcuts[key])
    return add


def test_each_decision_is_worth_the_cells_the_note_says(monkeypatch):
    """Delete one decision at a time and count what the reference notices.

    The mutants are spelled against this module's own functions rather than against ij1, so
    what is measured is *this transcription's* sensitivity — which is the question a reader
    of the note is asking: if I had got this wrong, would anything here have said so.
    """
    def moved(**overrides):
        for name, value in overrides.items():
            monkeypatch.setattr(command_lister, name, value)
        monkeypatch.setattr(cls, "_WINDOW", None)
        count = sum(1 for row in REFERENCE if not cls.agrees(row, cls.port_answer(row)))
        monkeypatch.undo()
        cls._WINDOW = None
        return count

    got = {
        "no leading space": moved(add_shortcuts_to_vector=_without(space=False)),
        "no case fold": moved(add_shortcuts_to_vector=_without(fold=False)),
        "no shift decode": moved(add_shortcuts_to_vector=_without(decode=False)),
        "the mark without its separator": moved(MACRO_MARK="^"),
    }
    assert got == MUTANTS_WORTH
    # And the unmutated tree, so a mutant that moved nothing is not read as a clean one.
    assert sum(1 for row in REFERENCE if not cls.agrees(row, cls.port_answer(row))) == 0


# ---------------------------------------------------------------------------
# 2. The three findings that turn on one Java line each
# ---------------------------------------------------------------------------

def test_the_macro_suffix_is_a_test_on_the_command_and_not_on_the_table():
    """`:37`'s mark includes the separator, which is what makes it read the command.

    The two tables were poured into one list two methods earlier (`:46`, `:48`) and nothing
    marks which entry came from which, so ij1 recovers the provenance from a convention: a
    `Menus.macroShortcuts` value is `^` plus the macro's name. Asserted against the source so
    that a mark written without the tab — the cheapest thing in this class to get wrong —
    fails here and not only on the one window line it moves.
    """
    source = java()
    mark = command_lister.MACRO_MARK
    assert mark.startswith("\t")
    assert 'contains("\\t^")' in source
    # The convention it leans on, on the team's install: the one macro entry's value.
    _, macro = cls.install_tables()
    assert macro
    assert all(v.startswith("^") for v in macro.values())
    # And the entries it must not tag: a caret anywhere but directly after the separator.
    assert mark not in "z\tUn^do"
    assert mark not in "^\tUndo"


def test_the_leading_space_puts_every_multi_character_key_above_every_other_line():
    """`:72-73` is a sort key, and the window's first line is where that shows.

    Derived from the window rather than asserted about it: every line whose shortcut column
    is more than one character starts with a space, those lines sort first, and on this
    install there is exactly one of them.
    """
    lines = cls.window_lines()
    spaced = [ln for ln in lines if ln.startswith(" ")]
    assert spaced == lines[:len(spaced)]
    for line in spaced:
        assert len(line.split("\t")[0].lstrip(" ")) > 1
    for line in lines[len(spaced):]:
        assert len(line.split("\t")[0]) == 1
    assert lines[0].split("\t")[0] == " " + command_lister.KEY_TEXT[93]


def test_a_shifted_letter_and_its_own_letter_are_two_lines():
    """`:59-62` keeps the capital and `:64-71` folds everything else, so both survive.

    The asymmetry is the finding: the decode is one-way and the fold is the other, which is
    the visible form of `Menus.shortcutInUse` treating `a` and `A` as two shortcuts.
    """
    for code in range(65, 91):
        plain: list[str] = []
        command_lister.add_shortcuts_to_vector({code: "plain"}, plain)
        shifted: list[str] = []
        command_lister.add_shortcuts_to_vector(
            {code + command_lister.SHIFT_OFFSET: "shifted"}, shifted)
        assert plain[0].split("\t")[0] == chr(code).lower()
        assert shifted[0].split("\t")[0] == chr(code)
    assert command_lister.SHIFT_ENCODED == menus.SHIFT_ENCODED


def test_the_else_arm_is_dead_from_every_row_in_the_bar(qapp_menu_bar):
    """`run`'s `else` reaches `listCommands`, and no command-table entry takes it.

    The row a reader would look for — `List Commands` — is `ij.plugin.Hotkeys("list")` and
    builds a `ResultsTable`, not this class's `TextWindow`. Two methods of one name in two
    classes, one window title, different widgets. Derived from the live command table, so a
    props file that grew a second entry for this class would fail here.
    """
    table = menus.get_commands()
    mine = {label: value for label, value in table.items()
            if "CommandLister" in value}
    assert list(mine) == [LABEL]
    assert mine[LABEL] == 'ij.plugin.CommandLister("shortcuts")'
    assert "List Commands" in table
    assert "Hotkeys" in table["List Commands"]
    # **The two rows diverged for one ticket and converged again.**
    # [#483](https://github.com/aseeber/PyFiji/issues/483) built this class's window and left
    # `List Commands` refusing on the other one; `hotkeys`' sentence said so, and this test
    # asserted it. [#493](https://github.com/aseeber/PyFiji/issues/493) built that one too, so
    # both rows run and neither module has a sentence — which is worth pinning rather than
    # deleting, because *"two classes, one window title, different widgets"* is a claim about
    # the classes and it survives both of them being built. `Keyboard Shortcuts` and `Commands`
    # are two windows of the same Qt class holding two tables nothing shares.
    assert "List Commands" not in hotkeys.MENU_GAPS
    assert not hasattr(command_lister, "NOT_TRANSCRIBED_SENTENCE")
    assert command_lister.SHORTCUTS_TITLE != hotkeys.COMMANDS_TITLE


# ---------------------------------------------------------------------------
# 3. The key-text table, and the claim that it is exhaustive
# ---------------------------------------------------------------------------

def test_no_shortcut_a_props_file_can_spell_falls_outside_the_measured_codes():
    """`get_key_text` is total over what can reach it, and this is the sweep that says so.

    Every string `Menus.convertShortcutToCode` accepts, tried: the single characters of the
    whole byte range, `F1`-`F24`, and the `N<x>` keypad forms. Each non-zero code it returns
    must have a measured name, shifted or not. That is the licence `command_lister.KEY_TEXT`
    claims, checked by exhaustion rather than by reading the grammar.
    """
    tokens = [chr(c) for c in range(256)]
    tokens += [f"F{n}" for n in range(1, 25)]
    tokens += [f"N{c}" for c in "0123456789/*-+."]
    seen = 0
    for token in tokens:
        code = menus.shortcut_code(token)
        if code == 0:
            continue
        seen += 1
        if code in command_lister.SHIFT_ENCODED:
            code -= command_lister.SHIFT_OFFSET
        assert command_lister.get_key_text(code)
    assert seen > len(tokens) // 4        # the grammar accepts a real share of them
    # And the one code no props file can produce, which `Menus.java:234` passes by hand.
    assert command_lister.get_key_text(93) == "Close Bracket"


def test_the_table_covers_every_writer_of_the_table_it_reads():
    """`KEY_TEXT`'s exhaustiveness is a claim about `Menus.shortcuts`' writers — count them.

    The sweep above proves the *grammar*'s output is covered; this proves nothing else writes
    that table. Six `shortcuts.put` sites in `ij/Menus.java`, and the module lists which is
    which — a 1.54q that grew a seventh fails here rather than quietly widening the set.
    """
    source = (IJ1 / "Menus.java")
    if not source.exists():
        pytest.skip(f"no ij1 source tree at {IJ1}")
    text = source.read_text(encoding="utf-8")
    assert text.count("shortcuts.put(") == command_lister.SHORTCUT_PUT_SITES
    # The macOS-only one, which is why the count is six and the reachable writers are five.
    assert "if (IJ.isMacOSX()) {" in text


def test_a_code_with_no_measurement_is_refused_rather_than_named():
    """A guessed key name is invisible and a raise is not.

    ij1 answers its own *unknown* form here; this module declines, and the reference records
    what ij1 said for the four codes either side of the shift window so the difference is
    readable rather than asserted.
    """
    for code in (0, 8, 10, 27, 264, 291, 1000):
        with pytest.raises(ValueError):
            command_lister.get_key_text(code)


def test_the_two_independently_measured_key_text_tables_agree():
    """`fiji_menubar.ACCEL_KEY_TEXT` and `command_lister.KEY_TEXT` are one fact twice.

    Different measurements of it: #21 read `MenuShortcut.toString()` in Fiji's own JVM and
    keyed the answers by ij1's bracket token; this one called `KeyEvent.getKeyText` under
    `jjs` and keyed them by key code. Nothing joined the two before, and an agreement across
    two techniques is worth more than either table's own pin.
    """
    joined = 0
    for token, text in fiji_menubar.ACCEL_KEY_TEXT.items():
        code = menus.shortcut_code(token) if len(token) != 1 or token.isalnum() else 0
        if token == "]":
            code = 93
        if code == 0:
            continue
        joined += 1
        assert command_lister.KEY_TEXT[code] == text
    assert joined == len(fiji_menubar.ACCEL_KEY_TEXT)


# ---------------------------------------------------------------------------
# 4. The row: its label, its refusal, its registration
# ---------------------------------------------------------------------------

@pytest.fixture
def qapp_menu_bar():
    """The built bar, so `menus.get_commands()` answers the install's table.

    Requested by name rather than autouse: most of this file asks about a class and not
    about a menu, and building a bar for those tests would make the cheap half of the file
    depend on the expensive half.
    """
    menus.add_menu_bar()
    return menus.menu_bar()


def test_the_row_label_is_the_command_tables_own(qapp_menu_bar):
    """Measured off `menus.get_commands()` rather than copied out of `IJ_Props.txt`.

    `hotkeys`' four gap labels needed this because two of them end in a space; this one does
    not, and the test is the same either way — a label the table does not draw registers a
    row nothing can click. It was `MENU_GAPS` here until #483 and is `MENU_ROWS` now; the
    question the test asks is unchanged by that, which is why it survived the move.
    """
    assert set(command_lister.MENU_ROWS) <= set(menus.get_commands())


def test_the_row_registers_its_class_and_declares_no_mechanism(qapp_menu_bar):
    """**The shape of the landing**: a click runs the class, and nothing names a mechanism.

    Before [#483](https://github.com/aseeber/PyFiji/issues/483) this label was in
    `executer.MECHANISM_GAPS` and both the click and a direct Python call raised
    `NotTranscribed` with one sentence. After it, the label is in the registry with its
    class and its argument, and `MECHANISM_GAPS` does not mention it at all — which is what
    `command_survey`'s queue reads, and is the whole of *"the entry's count falls by exactly
    the labels turned green"*.

    The argument is asserted because `run:14` branches on it: a registry entry passing `""`
    would take the `else` and open the *Commands* window under the *Keyboard Shortcuts* row.
    """
    executer.register_menu_rows()
    assert LABEL not in executer.MECHANISM_GAPS
    assert command_lister.MENU_ROWS == {LABEL: "shortcuts"}
    assert command_lister.MENU_COMMAND is command_lister.CommandLister


def test_no_refusal_is_reachable_from_either_arm_of_run():
    """`showList` was the only raiser in the module and both arms went through it.

    Asserted as an absence over the module's own source rather than by calling `run`, which
    needs a window: a `NotTranscribed` left anywhere in this file would be a row that refuses
    on a path no test happens to drive.
    """
    text = (ROOT / "src" / "pyfiji" / "ij1" / "command_lister.py").read_text(
        encoding="utf-8")
    assert "NotTranscribed" not in text
    assert not hasattr(command_lister, "MENU_GAPS")


def test_the_module_declares_rows_and_a_command_and_no_gaps():
    """`MENU_ROWS` + `MENU_COMMAND` — the shape `executer._register_module` reads as *these
    labels run this class*. A `MENU_GAPS` beside them would claim the label twice and raise
    `MisdeclaredRows` naming this module in both halves, which is exactly what the old
    declaration would have become if #483 had added rather than replaced.
    """
    expected = {"MENU_ROWS", "MENU_COMMAND"}
    for name in executer.ROW_DECLARATIONS:
        declared = getattr(command_lister, name, None)
        assert (declared is not None) == (name in expected), name


# ---------------------------------------------------------------------------
# 5. The live path, asked the question it can answer
# ---------------------------------------------------------------------------

def test_the_live_bar_feeds_the_same_shapes(qapp_menu_bar):
    """`shortcut_lines()` over PyFiji's own tables — the *shape* of every line, not the set.

    The set is a different claim: `menus.shortcuts()` is PyFiji's bar and the reference's
    lines came from the install's measured tables. What is asserted here is that the live
    path reaches the same code — one entry per key in both tables, every line a shortcut, a
    separator and a command, sorted, and the macro tag only where the command carries the
    caret.
    """
    lines = command_lister.shortcut_lines()
    assert len(lines) == len(menus.shortcuts()) + len(menus.macro_shortcuts())
    assert lines == command_lister.sorted_lines(lines)
    for line in lines:
        shortcut, command = line.split("\t", 1)
        assert shortcut
        tagged = command.endswith(command_lister.MACRO_SUFFIX)
        assert tagged == command.startswith("^")


def test_list_commands_numbers_the_enumeration_and_the_sort_scatters_it(qapp_menu_bar):
    """`:23,26-27` counts the enumeration and `:79` reorders it, so the column is not sorted.

    The dead arm, built anyway because `run` reaches it for every argument that is not
    `"shortcuts"`. Three columns, the index from one, and the plugin column is the command
    table's own value.
    """
    lines = command_lister.command_lines()
    table = menus.get_commands()
    assert len(lines) == len(table)
    assert [line.split("\t")[0] for line in lines] == \
        [str(n) for n in range(1, len(table) + 1)]
    for line in lines:
        _, command, plugin = line.split("\t", 2)
        assert table[command] == plugin
    ordered = command_lister.sorted_lines(lines)
    assert [line.split("\t")[0] for line in ordered] != \
        [line.split("\t")[0] for line in lines]


def test_the_two_get_shortcuts_are_two_methods_with_one_name(qapp_menu_bar):
    """`CommandLister.getShortcuts` and `Hotkeys.getShortcuts` answer different questions.

    One file apart, one name, and `Hotkeys.java:156` builds the first and throws the answer
    away. This one returns `shortcut\\tcommand` pairs for every accelerator in the bar; that
    one returns the labels of rows somebody installed, `*`-prefixed.
    """
    mine = command_lister.get_shortcuts()
    theirs = hotkeys.get_shortcuts() or []
    assert all("\t" in entry for entry in mine)
    assert all("\t" not in label and label.startswith("*") for label in theirs)
    assert not set(mine) & set(theirs)


def test_the_window_geometry_and_headings_are_the_two_call_sites(qapp_menu_bar):
    """`:31` and `:40` pass different titles and different headings to one method.

    Kept as constants although the refusal is above them, and asserted against the source so
    that they are a reading of ij1 rather than of this module.

    The separators are written back as the two-character escape ij1's source spells them
    with: a Java string literal holds `\\t` and the constants here hold the character.
    """
    source = java()

    def literal(s):
        return s.replace("\t", "\\t")

    assert f'showList("{literal(command_lister.SHORTCUTS_TITLE)}", ' \
           f'"{literal(command_lister.SHORTCUTS_HEADINGS)}"' in source
    assert f'showList("{literal(command_lister.COMMANDS_TITLE)}", ' \
           f'"{literal(command_lister.COMMANDS_HEADINGS)}"' in source
    assert f"{command_lister.WINDOW_WIDTH}, {command_lister.WINDOW_HEIGHT})" in source
