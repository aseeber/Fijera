"""One class, seven rows, three of them another row's — #306.

`ij.plugin.Hotkeys` backs six of the ten rows of `Plugins ▸ Shortcuts` on the team's install
and four of the six on a fresh one; `ij.plugin.CommandLister` backs `List Shortcuts`
([#338](https://github.com/aseeber/PyFiji/issues/338)) and the rest are the install's own.
Its `run` is four `equals` tests and an `else`, and the `else` is `new Executer(arg); e.run()`
— so `*Z Project...`, `*Tile` and `*PNG...` are labels bound to other labels, and everything
they do is the other row's.

THE EVIDENCE, AND ONE PIECE OF IT IS A MEASUREMENT NOBODY HAD READ
==================================================================
Three shapes, the first of which no previous class ticket has had available:

* **Two cells of the effect reference, compared with each other.** The delegation claim is
  falsifiable without PyFiji in the picture at all: if `*Tile` is `Tile`, the harness recorded
  the same observable twice under two labels. It did — all three pairs are equal field for
  field, `outcome`, `tier`, both passes' `obs` and both passes' `after` — and nothing in this
  repository had ever put the two rows side by side. That is what makes the two lines under
  `run`'s `else` a transcription of a *measured* identity rather than a plausible reading of
  two statements.
* **Against ij1's own source**, sliced out of the tree rather than copied into a test, which
  is `test_commands.RUN_BODY`'s arrangement. The two findings that turn on a single Java line
  — the dead `CommandLister` at `:156` and the `Hashtable.contains` at `:145` — are asserted
  this way, so an upgrade that changes either fails here instead of leaving a stale sentence.
* **Against the registry and the live tables**, in both directions: every gap key is a label
  the command table really draws, every gap sentence names exactly one declared mechanism, and
  the three delegating rows are asserted to be *built* and to raise their **target's** ruling.

WHAT IS NOT TESTED HERE, AND WHY
================================
`installHotkey` and `removeHotkey` are not transcribed, so their dialogs have nothing to
assert against. What is asserted instead is that the helpers each of them would call **do**
work — `get_available_shortcuts` and `get_shortcuts` — because that is the content of the two
rulings: what is missing is the install and the removal, not the lists. `Remove Shortcut...`'s
reference is the sharpest case, and #174's reading of it is checked here rather than restated:
the entry a macro-driven click removes is decided by `getShortcuts`' sort, and PyFiji's sort
puts the same label first.
"""
from __future__ import annotations

import math
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, hotkeys, menus, prefs,           # noqa: E402
                        text_window, window_organizer, writer, z_projector)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

#: The mechanism `List Commands` refused on until
#: [#493](https://github.com/aseeber/PyFiji/issues/493) retired it. **Spelled in halves**,
#: which is `tests/test_text_window.py`'s rule and `tools/redaction_sweep.py`'s reason: three
#: tools walk `git ls-files` for prose that names a mechanism, and a fixture spelling one whole
#: is indistinguishable from a module declaring one.
RETIRED_MECHANISM = "a displayed " + "ResultsTable"

#: The mechanism both `Add Shortcut` rows refused on until
#: [#515](https://github.com/aseeber/PyFiji/issues/515) retired it. Spelled in halves for
#: `RETIRED_MECHANISM`'s reason, which is the same reason and the same three tools.
RETIRED_MENU_MECHANISM = "a menu bar that " + "gains a row after the build"

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The team's own `IJ_Prefs.txt`, committed by [#75](https://github.com/aseeber/PyFiji/issues/75)
#: and the only way this module's subject exists at all: `plugin00`-`plugin02` are what put
#: `*Z Project...`, `*Tile` and `*PNG...` in `Plugins ▸ Shortcuts`, and a bare boot has none of
#: the three. `tests/test_prefs.py` reads the same file for the same rows.
FIXTURE = ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt"

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "Hotkeys.java").read_text(encoding="utf-8")

#: `run`'s body alone, `Hotkeys.java:17-29`, sliced for `test_commands.RUN_BODY`'s reason: the
#: whole file holds four more `arg.equals` in `installHotkey`, so a whole-file regex would
#: answer six arms where the dispatch has four.
RUN_BODY = JAVA.split("public void run(String arg) {")[1].split("\n\t}")[0]

#: `getAvailableShortcuts`' body, `Hotkeys.java:154-180` — where §1's dead local lives.
AVAILABLE_BODY = JAVA.split("String[] getAvailableShortcuts() {")[1].split("\n\t}")[0]

#: `getAllCommands`' body, `Hotkeys.java:139-152` — §2's `contains`.
ALL_COMMANDS_BODY = JAVA.split("String[] getAllCommands() {")[1].split("\n\t}")[0]

ROWS = {r["label"]: r for r in cs.effects()}

#: The four rows #306 discharged by name, `label -> argument`. Not a hand-written
#: subset: `test_the_gap_labels_are_the_command_tables_own` derives the same pairing out
#: of `menus.get_commands()` and fails if this and the table come apart.
#:
#: **Three of the four are still refusals.** `List Commands` runs as of
#: [#493](https://github.com/aseeber/PyFiji/issues/493) and is kept here because the pairing it
#: asserts — this label, this argument, ij1's own table — is a fact about the registry that
#: outlives the refusal, and dropping it would stop checking it.
GAPS = {
    "Add Shortcut... ": "install",
    "Add Shortcut by Name... ": "install2",
    "Remove Shortcut...": "remove",
    "List Commands": "list",
}

#: The three rows whose whole behaviour is another row's, `label -> the label it sends`. The
#: leading `*` and the argument are both `Menus.installPlugin`'s doing — `"*"+command` at
#: `Hotkeys.java:71` — which is why the mapping is *strip the star* and not a table of
#: coincidences.
DELEGATED = {
    "*Z Project...": "Z Project...",
    "*Tile": "Tile",
    "*PNG...": "PNG...",
}


@pytest.fixture(autouse=True)
def _the_teams_tree():
    """The team's preferences, the menu tree built from them, and the registry over it.

    Autouse for the whole module, because **every** question this file asks needs one of the
    three and none of them exists by default. `menus.shortcuts()` is filled by `add_item`
    during the build, so a test that read it without building answered *"no key is in use"*
    and found `s` free while `File ▸ Save` holds Ctrl+S — which is how this fixture was
    found. `register_menu_rows` is what puts the three starred labels in `COMMANDS`, since
    they arrive from a preferences file rather than from a module's table.

    `conftest._fresh_menu_bar` undoes all three afterwards, which is why loading a
    preferences file here is safe rather than leaking into the next module.

    **The `reset` is not tidiness, it is ij1's ordering guarantee meeting a module scope.**
    Importing this file imports `pyfiji.ij1.hotkeys`, which reaches `results_table` and
    through it a module that reads a preference at import — so `prefs.load` would raise
    `PrefsLoadedTooLate` on the **first** test of the module and pass on every one after it,
    because the autouse reset in `conftest` has run by then. That is the same hazard
    `command_survey.live_refusals` documents from the other end, and one test in twenty is
    exactly how it presents.
    """
    prefs.reset()
    prefs.load(FIXTURE)
    menus.menu_bar()
    executer.register_menu_rows()


# ---------------------------------------------------------------------------
# 1. The measured identity under `run`'s `else`
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("starred", sorted(DELEGATED))
def test_a_starred_rows_measured_cell_is_its_targets_measured_cell(starred):
    """The finding this ticket leads with, and it is a reading of the reference alone.

    `run`'s `else` is two lines and neither of them can produce an observable of its own, so
    the harness driving `*Tile` and `Tile` should have recorded the same thing twice. Both
    passes, both fields, and the tier as well — because a delegated row inherits its target's
    tier and could not have been classified independently.

    **The one field deliberately excluded is `ms`.** A wall-clock reading is a property of the
    run and not of the row; `*Z Project...` took 60 ms against `Z Project...`'s own timing and
    a delegation costs one constructor. Asserting it would be asserting the harness.
    """
    mine, theirs = ROWS[starred], ROWS[DELEGATED[starred]]
    for field in ("outcome", "tier", "klass", "obs_a", "obs_b", "after_a", "after_b"):
        if field == "klass":
            # The one field that must DIFFER, and it is what makes the pair worth comparing:
            # the reference recorded two different classes producing one observable.
            assert mine[field] != theirs[field], field
            assert mine[field] == "ij.plugin.Hotkeys"
            continue
        assert mine[field] == theirs[field], field
    assert mine["arg"] == DELEGATED[starred], "the argument is the label, less the star"


def test_the_dispatch_answers_every_argument_ij1s_own_chain_does():
    """A ratchet against a dropped arm, and here it is also the `MENU_ANY_ARGUMENT` claim.

    ij1's four tested arguments are read out of the Java rather than listed here. What makes
    this class able to declare `executer.ANY_ARGUMENT` at all is the fifth arm: the `else` has
    no test, so no argument can fall off the end of the ladder. That is asserted directly —
    `run` on a string no table anywhere mentions reaches `Executer` and is answered by the
    ladder rather than by a `NotTranscribed` naming this class.
    """
    equals = set(re.findall(r'arg\.equals\("([^"]+)"\)', RUN_BODY))
    assert equals == {"install", "install2", "remove", "list"}
    assert equals == set(GAPS.values()), "every tested argument is a declined row"
    assert "else {" in RUN_BODY and "new Executer(arg)" in RUN_BODY
    assert hotkeys.MENU_ANY_ARGUMENT == "ij.plugin.Hotkeys"
    assert executer.ANY_ARGUMENT[hotkeys.MENU_ANY_ARGUMENT] is hotkeys.Hotkeys


def test_an_unknown_argument_is_answered_by_the_ladder_and_not_by_this_class():
    """The `else`'s consequence for a caller, which is what the `ANY_ARGUMENT` claim costs.

    An argument this class has never heard of goes to `Executer`, finds no table entry, and
    reaches `executer.else_branch` — whose last rung is ij1's own
    `IJ.error("Unrecognized command: …")` at `Executer.java:179-183`, named there and not
    transcribed, so the call returns `None`. That is the assertion: **no raise at all**, and
    in particular no `NotTranscribed` naming this class, because such a refusal would mean the
    ladder had been bypassed and the `MENU_ANY_ARGUMENT` claim would be false.

    `run("Tile")` one test down is the same path with a table entry at the end of it, so the
    two together say the `else` reaches the dispatcher rather than merely returning.
    """
    assert hotkeys.Hotkeys().run("no command has ever been called this") is None


def test_the_else_hands_a_built_target_its_own_argument(monkeypatch):
    """`new Executer(arg); e.run();` — asserted by watching the target's `run` get called.

    The delegation is two lines and the only thing worth checking about them is that the
    argument reaching the target is the *entry's* and not the label: `Z Project...` is
    registered on `ij.plugin.ZProjector` with an empty argument, so a `Hotkeys` that passed
    its own `arg` through would call `ZProjector.run("Z Project...")` and the projection type
    would be read out of a menu label.
    """
    seen = []
    monkeypatch.setattr(z_projector.ZProjector, "run", lambda self, arg: seen.append(arg))
    hotkeys.Hotkeys().run("Z Project...")
    assert seen == [executer.COMMANDS["Z Project..."][1]] == [""]


# ---------------------------------------------------------------------------
# 2. The two findings that turn on one Java line each
# ---------------------------------------------------------------------------

def test_the_command_lister_at_156_decides_nothing():
    """§1 of the module header — `getAvailableShortcuts` throws `CommandLister`'s answer away.

    Three claims, each derived from a slice rather than remembered: the local is assigned
    exactly once, it is read nowhere, and every test in the loops below it is
    `Menus.shortcutInUse`. Given those, the constructor's only possible contribution would be a
    side effect — and `CommandLister.getShortcuts` is sliced too, to show it has none: it
    reads the two `Menus` tables into a fresh `Vector` and returns it.

    The consequence is a pricing error this kills. `List Shortcuts` is #338's row and its class
    is constructed on this line, so a reader pricing `Add Shortcut...` off the classes its arm
    names would put #338 underneath it. Nothing of the sort, and #338 landing is what turned
    the claim from a prediction into a reading: `pyfiji.ij1.command_lister` exists now and
    this module neither imports it nor calls into it.

    (~~*"PyFiji has no `CommandLister`"*~~ was the assertion until then, and it was the weaker
    form of the same claim — an absence stands in for an independence only until the absence
    ends. What replaced it is the independence itself, which #338 cannot make true by
    accident.)
    """
    assert AVAILABLE_BODY.count("existingShortcuts") == 1, "assigned once"
    assert "new CommandLister()" in AVAILABLE_BODY
    tests = set(re.findall(r"if \(!(\w+)\.(\w+)\(shortcut\)\)", AVAILABLE_BODY))
    assert tests == {("Menus", "shortcutInUse")}, "every loop asks the same question"

    lister = (IJ1 / "plugin" / "CommandLister.java").read_text(encoding="utf-8")
    body = lister.split("public String[] getShortcuts() {")[1].split("\n\t}")[0]
    assert "Menus.getShortcuts()" in body and "Menus.getMacroShortcuts()" in body
    assert "=" not in body.split("return list;")[0].split("v.copyInto")[1], (
        "the method's last act is a copy and a return, so there is nothing to have happened")

    # And PyFiji's side answers without reaching the class at all.
    source = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
              / "hotkeys.py").read_text(encoding="utf-8")
    assert "import command_lister" not in source and "command_lister." not in source
    assert hotkeys.get_available_shortcuts()


def test_the_shortcut_filter_at_145_is_a_test_on_the_values():
    """§2 — `!shortcuts.contains(cmd)` asks whether the *command* already has an accelerator.

    `java.util.Hashtable.contains` is `containsValue`; `containsKey` is the other name. So the
    line reads a `code -> label` table by label, and `get_all_commands` transcribes it as
    `cmd not in shortcuts.values()`. Derived here rather than asserted as prose: the Java is
    sliced to show the spelling, and then the *effect* is measured — every label that has an
    accelerator is absent from the offered list, and the count of them is not zero, so the
    filter is doing something.
    """
    assert "!shortcuts.contains(cmd)" in ALL_COMMANDS_BODY
    assert "containsKey" not in ALL_COMMANDS_BODY

    offered = set(hotkeys.get_all_commands())
    accelerated = set(menus.shortcuts().values())
    assert accelerated, "the vendored tree gives the bar its accelerators"
    assert not (offered & accelerated), "a command with a shortcut is not offered one"
    # The other three filters of the same line, each with a witness in the real table.
    table = set(menus.get_commands())
    assert {c for c in table if c.startswith("*")} and not any(
        c.startswith("*") for c in offered)
    # **Two of the four filters on this line are inert on the team's tree, and they are
    # asserted inert rather than left to look live.** No command table key begins with a
    # space, and the longest is 26 characters against a bound of 35 — so `!cmd.startsWith(" ")`
    # and `cmd.length()<35` exclude nothing at all, and the offered list is decided entirely by
    # the `*` test and the shortcut test above. `IJ_Props.txt` pads two `Plugins > Shortcuts`
    # labels on the *right* (`"Add Shortcut... "`) and ij1 guards the left, which is where the
    # first of the two comes from. A tree that grew either shape fails here rather than
    # quietly making a third filter live.
    assert not any(c.startswith(" ") for c in table)
    assert max(len(c) for c in table) < hotkeys.MAX_COMMAND_LENGTH
    assert all(len(c) < hotkeys.MAX_COMMAND_LENGTH for c in offered)
    # So the whole of the filtering is the two live tests, derived: what is offered is what is
    # left after the starred rows and the accelerated ones come out.
    assert offered == table - accelerated - {c for c in table if c.startswith("*")}


def test_the_offered_list_is_sorted_the_way_ij1_sorts_it():
    """`Arrays.sort(list, String.CASE_INSENSITIVE_ORDER)`, `Hotkeys.java:150`.

    The comparator is `folder_opener.compare_ignore_case`, which is public since this ticket
    gave it a second caller — `ij.util.Tools.rank` spells the same order as
    `compareToIgnoreCase`. Asserted as a property rather than against a copy of the list: a
    case-insensitive sort is one where no adjacent pair is out of order under case folding,
    and a `str.lower()` key would satisfy that too. What tells the two apart is
    `test_the_removed_shortcut_is_decided_by_this_sort` below, where the ordering picks a row.
    """
    offered = hotkeys.get_all_commands()
    for earlier, later in zip(offered, offered[1:]):
        assert earlier.upper() <= later.upper() or earlier.lower() <= later.lower(), (
            earlier, later)
    assert len(offered) == len(set(offered)), "a Hashtable's keys, so no duplicates"


# ---------------------------------------------------------------------------
# 3. The two lists the refused arms would have used
# ---------------------------------------------------------------------------

def test_the_available_shortcuts_are_the_free_keys_in_ij1s_own_order():
    """`getAvailableShortcuts`, `Hotkeys.java:154-180` — digits, lower, upper, then `F1`-`F12`.

    Order is load-bearing and nothing sorts afterwards, because `installHotkey` offers
    `shortcuts[0]` as the dialog's default: under macro options that first element is what
    gets installed. So the assertion is on the sequence and not on the set.

    `F1`-`F12` and not the `F1`-`F24` the error message at `:77` promises, which is ij1 being
    wrong about its own dialog — `Menus.validShortcut` accepts the spelling and
    `convertShortcutToCode` then answers 0 for anything above `F12`.
    """
    available = hotkeys.get_available_shortcuts()
    assert available == [c for c in hotkeys.DIGITS + hotkeys.LOWERCASE + hotkeys.UPPERCASE
                         if not menus.shortcut_in_use(c)] + [
        "F" + str(i) for i in range(1, hotkeys.FUNCTION_KEYS + 1)
        if not menus.shortcut_in_use("F" + str(i))]
    assert "F13" not in available and "F24" not in available
    assert menus.valid_shortcut("F24"), "the spelling passes and the code does not"
    assert menus.shortcut_code("F24") == 0
    # Every offered key is free and every taken key is withheld, which is the whole method.
    assert not any(menus.shortcut_in_use(s) for s in available)
    assert "s" not in available, "Ctrl+S is File > Save on the vendored tree"


def test_the_installed_shortcuts_are_the_starred_rows_and_none_but_them():
    """`getShortcuts`, `Hotkeys.java:182-196` — command table keys beginning with `*`.

    Three on this tree, and they are exactly `DELEGATED`'s keys: the team's `plugin00`-`02`,
    read back by `Menus.installPlugins`. `plugin03` is `*recent commands`, which Fiji installs
    through `fiji_hooks` and a bare boot does not have — so this list is three here and four on
    the measuring machine, which is #174's correction and the reason the count is derived from
    `menus.get_commands()` rather than pinned.
    """
    installed = hotkeys.get_shortcuts()
    assert installed == sorted(DELEGATED)
    assert all(c.startswith("*") for c in installed)
    assert {c for c in menus.get_commands() if c.startswith("*")} == set(installed)


def test_the_removed_shortcut_is_decided_by_this_sort(monkeypatch):
    """#174's reading, checked rather than restated: `Remove Shortcut...` removes `*PNG...`.

    `gd.addChoice("Shortcut:", shortcuts, "")` selects nothing — `java.awt.Choice.select` is a
    no-op for an item the list has not got — so under macro options `getNextChoice` returns
    index 0, and index 0 is whatever `Arrays.sort(CASE_INSENSITIVE_ORDER)` put first.
    `docs/wayfinder/options-census.pristine.a.tsv` measured the removal as `n=4>n=3` on the
    `Menus.pluginsPrefs` term, and #174 read the *entry* out of this ordering.

    The measuring machine had four installed shortcuts where this tree has three, so the
    fourth is planted rather than assumed absent: with `*recent commands` in the table the
    sort still puts `*PNG...` first, which is the claim that decides the cell. A `str.lower()`
    key would agree here; what this test pins is the answer, and the answer is what #174
    corrected twice.
    """
    assert hotkeys.get_shortcuts()[0] == "*PNG..."

    table = dict(menus.get_commands())
    table["*recent commands"] = "fiji.util.Recent_Commands"
    monkeypatch.setattr(menus, "get_commands", lambda: table)
    with_fiji = hotkeys.get_shortcuts()
    assert with_fiji == ["*PNG...", "*recent commands", "*Tile", "*Z Project..."]
    assert with_fiji[0] == "*PNG...", "four shortcuts, same first entry"


def test_a_table_with_no_installed_shortcut_answers_none_rather_than_empty():
    """`:190-191` — `if (v.size()==0) return null;`, which `removeHotkey` tests at `:90`.

    The distinction is the whole of the `IJ.showMessage("No shortcuts found.")` arm: an empty
    list would index-error one line later, and ij1 returns a null so the caller can refuse
    first. Planted, because the tree this suite boots always has three.
    """
    class Bare:
        @staticmethod
        def get_commands():
            return {"Close": 'ij.plugin.Commands("close")'}

    saved = hotkeys.menus
    try:
        hotkeys.menus = Bare
        assert hotkeys.get_shortcuts() is None
    finally:
        hotkeys.menus = saved


# ---------------------------------------------------------------------------
# 4. `List Commands`' table, which is built, and its window, which is not
# ---------------------------------------------------------------------------

def test_the_commands_table_is_one_string_pair_per_offered_command():
    """`listCommands`' rows, `Hotkeys.java:128-135`.

    Two columns, both written through `addValue(String,String)` — which stores NaN in the
    numeric column and the text in a parallel list (`ResultsTable.java:261-262`), so every
    numeric read of this table is NaN by construction and that is ij1's behaviour rather than
    an artefact. The row count is `get_all_commands`' length, derived, and the `Plugin` cell is
    the command table's own entry, which is asserted against the table rather than against a
    spelling.
    """
    rt = hotkeys.commands_table()
    offered = hotkeys.get_all_commands()
    assert rt.size() == len(offered)
    assert rt.get_column_headings().split("\t") == ["Command", "Plugin"]
    table = menus.get_commands()
    for row, command in enumerate(offered):
        assert rt.get_string_value("Command", row) == command
        assert rt.get_string_value("Plugin", row) == table[command]
        assert math.isnan(rt.get_value("Command", row))
    assert rt.get_counter() == len(offered)


def test_the_committed_cell_for_list_commands_is_one_window_and_both_specimens_agree():
    """`docs/wayfinder/command-effects.tsv:385`, read rather than retyped
    ([#493](https://github.com/aseeber/PyFiji/issues/493)).

    **The whole of what a running ij1 did when this row was clicked is one non-image window
    appearing**, on both ADR 0014 specimens, with every other observable unmoved — so the
    landing rule for this row is a title and a count, and that is what makes it the cheapest of
    the seven labels the mechanism held. The table's 363 rows are graded by
    `test_the_commands_table_is_one_string_pair_per_offered_command` above, against
    `menus.get_commands()` rather than against the cell, because the cell says nothing about
    them: `wins=` is `WindowManager.getNonImageTitles()` joined by `|` and never a content.

    The gained title is **derived** from the `before>after` delta rather than asserted, which
    is `tests/test_text_window.py:568`'s arrangement for `List Shortcuts` and its reason: a
    reference whose pre-state gained a second window would then fail here instead of agreeing
    with a retyped constant.
    """
    row = ROWS["List Commands"]
    assert row["klass"] == "ij.plugin.Hotkeys"
    assert row["arg"] == "list"
    assert row["outcome"] == row["outcome_a"] == row["outcome_b"] == "OK"
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"] == "wins=Results|Commands"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Commands"

    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [hotkeys.COMMANDS_TITLE]


def test_list_commands_hands_its_table_to_the_window_and_no_longer_refuses(app):
    """**#150's landing rule** for `Plugins ▸ Shortcuts ▸ List Commands`
    ([#493](https://github.com/aseeber/PyFiji/issues/493)).

    This test asserted the opposite until #493: `rt.show("Commands")` was the last line of the
    method and the first line PyFiji had not got, so the arm refused *after* the rows existed
    and `MENU_GAPS` carried the sentence. `ResultsTable.show`'s non-`"Results"` arm is built
    now, and what the method does is what ij1's does — the table, then the window.

    The window itself is `tests/test_text_window.py` §9's; what is asserted here is the join
    that this module owns: **the rows the window holds are `commands_table`'s rows**, in the
    order `get_all_commands` sorted them, and the label is out of every gap table.
    """
    assert "List Commands" not in hotkeys.MENU_GAPS
    assert "list" not in hotkeys.NOT_TRANSCRIBED
    # `executer.MECHANISM_GAPS` and not `cs.live_refusals()`, which is the same dictionary
    # through a function that calls `prefs.load()` on its way in — and this module has already
    # read a preference, so asking for it here is `PrefsLoadedTooLate` rather than an answer.
    # `tests/test_text_window.py` §7 is where the live queue is read.
    assert "List Commands" not in executer.MECHANISM_GAPS

    # Imported here rather than at the top: `pyfiji.ui` reads `prefs.options2` while it
    # imports, and `_fresh_menu_bar` calls `prefs.load()` before every test in this file.
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        hotkeys.Hotkeys().run("list")
        assert [win.get_title() for win in built] == [hotkeys.COMMANDS_TITLE]
        panel = built[0].get_text_panel()
        offered = hotkeys.get_all_commands()
        assert panel.get_line_count() == len(offered)
        table = menus.get_commands()
        assert panel.get_line(0) == f"{offered[0]}\t{table[offered[0]]}"
        assert panel.get_column_headings().split("\t") == ["Command", "Plugin"]
    finally:
        for win in built:
            win.close()


# ---------------------------------------------------------------------------
# 5. The registry, in both directions
# ---------------------------------------------------------------------------

def test_the_gap_labels_are_the_command_tables_own():
    """Every gap key is a label ij1's own table draws, at the argument ij1 gives it.

    Two of the three carry a **trailing space** — `shortcuts01="Add Shortcut... "` and
    `shortcuts02="Add Shortcut by Name... "` — and a table written without it would register
    two rows nothing can click, because `COMMANDS` is keyed by what a click sends. Derived out
    of `menus.get_commands()` rather than trusted to `GAPS` above, so the two coming apart is a
    failure here.

    **`List Commands` is the fourth key and is not in `MENU_GAPS`**
    ([#493](https://github.com/aseeber/PyFiji/issues/493)), so `GAPS` above is asserted as a
    superset of one rather than as an equal: the label is still a row of ij1's table at the
    same argument, which is what the loop checks, and it is no longer a refusal.
    """
    table = menus.get_commands()
    for label, arg in GAPS.items():
        assert table[label] == f'ij.plugin.Hotkeys("{arg}")', label
    assert set(GAPS) - set(hotkeys.MENU_GAPS) == {
        "List Commands", "Add Shortcut... ", "Add Shortcut by Name... "}
    assert set(hotkeys.MENU_GAPS) < set(GAPS)
    assert [label for label in GAPS if label.endswith(" ")] == [
        "Add Shortcut... ", "Add Shortcut by Name... "]


def test_every_gap_sentence_names_exactly_one_declared_mechanism():
    """ADR 0018's vocabulary gate, asked of this module's three sentences.

    `command_survey.mechanism_named` is first-wins over `MECHANISM_NAMES`, so a sentence that
    matched two patterns would be filed under whichever came first and the queue's count would
    be right for the wrong reason — which is the trap #327 sprang on a bare class name. Here
    every sentence is matched against *all* the patterns and asserted to hit exactly one.

    It was four sentences and three names until
    [#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show`; what left
    is `a displayed ResultsTable`, and it left the alphabet as well as this list.

    **One sentence and one name since
    [#515](https://github.com/aseeber/PyFiji/issues/515)**, which built the live menu bar and
    took the two `Add Shortcut` rows with it. They were the pair #306 declared as *one
    mechanism twice over* and they left as a pair, so the assertion below went from two names
    to one without ever being two-rows-one-name for a commit in between.
    """
    names = []
    for label, sentence in hotkeys.MENU_GAPS.items():
        hits = [name for name, pattern in cs.MECHANISM_NAMES
                if re.search(pattern, sentence)]
        assert len(hits) == 1, (label, hits)
        names.append(hits[0])
    assert sorted(set(names)) == ["Menus.uninstallPlugin"]
    for retired in (RETIRED_MECHANISM, RETIRED_MENU_MECHANISM):
        assert retired not in {name for name, _ in cs.MECHANISM_NAMES}
    # The two install rows shared one name and one sentence, which was the module's own
    # claim: they differ only in how their dialog asks for a command. #515 built both at
    # once for exactly that reason, so neither is in the table at all now.
    assert not {"Add Shortcut... ", "Add Shortcut by Name... "} & set(hotkeys.MENU_GAPS)


def test_the_two_new_mechanisms_are_named_for_what_pyfiji_lacks_and_not_for_what_it_has():
    """The distinction the `Add Shortcut...` ruling turns on, asserted in both directions.

    `Menus.installPlugin` **is** transcribed, so the mechanism cannot be named for it — the
    sentence names an effect and says the method is present. `Menus.uninstallPlugin` is
    **not**, so that one is named for the method. `claim_audit.transcribes` is the owner of
    that question and is asked here rather than reasoned about, which is what makes the pair a
    derivation: if somebody transcribes `uninstall_plugin` tomorrow, this fails and the ruling
    is re-read.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import claim_audit as ca

    assert ca.transcribes("Menus", "installPlugin")
    assert not ca.transcribes("Menus", "uninstallPlugin")
    assert hasattr(menus, "install_plugin") and not hasattr(menus, "uninstall_plugin")
    assert "Menus.uninstallPlugin" in hotkeys.MENU_GAPS["Remove Shortcut..."]
    # The install half of this pair is gone and the half that made the pair worth asserting
    # is what is left: `transcribes` says the port has `installPlugin`, and the row that
    # waited on it now runs, which is the direction this test was written to watch.
    assert "Add Shortcut... " not in hotkeys.MENU_GAPS


@pytest.mark.parametrize("starred", sorted(DELEGATED))
def test_a_delegating_row_is_built_and_raises_its_targets_ruling(starred):
    """The registry's half of §1, and the reason these three left the backlog.

    Each starred row registers `Hotkeys` at the target's label as its argument, and
    `command_survey.is_built` says built — because `MENU_ANY_ARGUMENT` claims it and no
    `MENU_ROWS` entry exists to be outside a `BUILT_LABELS`. What a click then gets is the
    *target* row's answer: `Z Project...` is built and runs, and the other two raise the
    sentence their own rows raise, which `executer.report_shortfall` reports under #99's rule
    that a message names the raiser when that is not the row.

    **`*Tile` crossed from one arm of this test to the other at
    [#326](https://github.com/aseeber/PyFiji/issues/326), and nothing in `ij1/hotkeys.py`
    moved.** That ticket built `ij.plugin.WindowOrganizer`, so `Window ▸ Tile` stopped
    refusing and this row stopped refusing with it. The `else` arm below was written by #306
    naming one target class and saying *"if a second lands, extend the arm below"* — the
    second landed from another class's ticket, which is the delegation claim demonstrated
    rather than asserted: a row whose whole behaviour is another row's tracks that row without
    an edit here.

    **`*PNG...` crossed the same way at [#572](https://github.com/aseeber/PyFiji/issues/572)**,
    which is the third class and the second time the `else` arm's own invitation has been
    taken up by a ticket that never opened this file. The shape is now worth more than the
    count: three starred rows, three different classes, and all three crossings were made by
    the *target's* ticket. A delegating row has no state of its own to go stale, so the only
    thing that can be wrong here is this tuple — which is why it is spelled out rather than
    derived from `executer.REFUSALS`' complement, where a target that stopped being either
    would pass silently.
    """
    factory, arg = executer.COMMANDS[starred]
    assert factory is hotkeys.Hotkeys and arg == DELEGATED[starred]
    assert executer.is_built(factory, starred)
    assert not executer.owes_a_ticket(starred), "the gap is the target row's, counted there"

    target = executer.COMMANDS[DELEGATED[starred]]
    if target[0] in executer.REFUSALS:
        with pytest.raises(NotTranscribed) as mine:
            hotkeys.Hotkeys().run(arg)
        with pytest.raises(NotTranscribed) as theirs:
            executer.Executer(DELEGATED[starred]).run()
        assert str(mine.value) == str(theirs.value)
    else:
        assert target[0] in (z_projector.ZProjector,
                             window_organizer.WindowOrganizer,
                             writer.Writer), (
            "the built targets; if a fourth lands, extend this tuple")
        # Driven rather than asserted from the class: a built target has to answer the click,
        # and `*Tile`'s does so through `WindowManager.getIDList()` returning None — which is
        # `IJ.noImage`, not a `NotTranscribed`. `*Z Project...` needs an image and refuses
        # without one, and so does `*PNG...` — `ij.plugin.filter.Writer` is a `PlugInFilter`
        # and a filter with no image never reaches its argument — so only the arm that can run
        # with nothing open is driven here.
        if target[0] is window_organizer.WindowOrganizer:
            IJ.logs.clear()
            hotkeys.Hotkeys().run(arg)
            assert IJ.logs == ["<<error>> No Image: There are no images open"]
