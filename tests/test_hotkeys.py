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

WHAT WAS NOT TESTED HERE, AND IS NOW
====================================
~~*"`installHotkey` and `removeHotkey` are not transcribed, so their dialogs have nothing to
assert against."*~~ — true of the first until
[#515](https://github.com/aseeber/PyFiji/issues/515) and of the second until
[#655](https://github.com/aseeber/PyFiji/issues/655). What the paragraph then asserted
instead was that the helpers each dialog would call **do** work —
`get_available_shortcuts` and `get_shortcuts` — because that was the content of the two
rulings: what was missing was the install and the removal, not the lists.

`Remove Shortcut...`'s reference was the sharpest case and still is. #174's reading of it —
*the entry a macro-driven click removes is decided by `getShortcuts`' sort* — used to be
checked here as a property of the sort alone, because nothing could do the removing. §6
below now drives the removal and grades it against the measurement #174 read:
`docs/wayfinder/options-census.pristine.a.tsv`'s `shortcuts` term, four receipt strings
before and three after, with `*PNG...` the one that goes.
"""
from __future__ import annotations

import contextlib
import math
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import itertools

import command_survey as cs

from pyfiji import fiji_hooks
from pyfiji.ij1 import (
    executer,
    fonts,
    generic_dialog,
    hotkeys,
    macro,
    menus,
    prefs,
    text_window,
    window_organizer,
    writer,
    z_projector,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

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

#: The mechanism `Remove Shortcut...` refused on until
#: [#655](https://github.com/aseeber/PyFiji/issues/655) built the method and retired it.
#: Spelled in halves for `RETIRED_MECHANISM`'s reason — and this one needs it hardest of the
#: three, because it is a **method name** rather than a noun phrase: `claim_audit` reads
#: `Class.method` out of prose, so a whole spelling here would be this file claiming the
#: port owes a method it has.
RETIRED_METHOD = "Menus." + "uninstallPlugin"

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
#: **None of the four is a refusal any more** — `List Commands` ran at
#: [#493](https://github.com/aseeber/PyFiji/issues/493), the two installs at
#: [#515](https://github.com/aseeber/PyFiji/issues/515) and `Remove Shortcut...` at
#: [#655](https://github.com/aseeber/PyFiji/issues/655) — and all four are kept here because
#: the pairing this table asserts (this label, this argument, ij1's own table) is a fact
#: about the registry that outlives the refusal, and dropping it would stop checking it.
#: That was #493's reason for keeping the first and it has now held for all four.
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
    `IJ.error("Unrecognized command: …")` at `Executer.java:179-180`, which logs, sets the
    abort flag and returns `None`. That is the assertion: **no raise at all**, and in
    particular no `NotTranscribed` naming this class, because such a refusal would mean the
    ladder had been bypassed and the `MENU_ANY_ARGUMENT` claim would be false — and the
    error that *is* logged is the ladder's, naming the argument.

    `run("Tile")` one test down is the same path with a table entry at the end of it, so the
    two together say the `else` reaches the dispatcher rather than merely returning.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.ij import IJ

    IJ.logs.clear()
    try:
        assert hotkeys.Hotkeys().run("no command has ever been called this") is None
        assert IJ.logs == [
            '<<error>> Unrecognized command: "no command has ever been called this"']
    finally:
        macro.reset_abort()
        IJ.last_error_message = None
        IJ.logs.clear()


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
    for earlier, later in itertools.pairwise(offered):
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

    **`List Commands` was the fourth key and is not in `MENU_GAPS`**
    ([#493](https://github.com/aseeber/PyFiji/issues/493)), so `GAPS` above was asserted as a
    superset of one rather than as an equal: the label is still a row of ij1's table at the
    same argument, which is what the loop checks, and it is no longer a refusal.

    **All four are out as of [#655](https://github.com/aseeber/PyFiji/issues/655)** and
    `GAPS` is now a superset of *nothing*, which is the strongest this assertion has been
    and the weakest `MENU_GAPS` has: the loop above is the whole of what is left to check,
    and it checks the thing worth keeping — that these four labels are ij1's own table's, at
    ij1's own arguments, trailing spaces and all. The subset test becomes an emptiness test
    rather than being deleted, because an entry *arriving* in that table would be a module
    declaring a refusal this class no longer has.
    """
    table = menus.get_commands()
    for label, arg in GAPS.items():
        assert table[label] == f'ij.plugin.Hotkeys("{arg}")', label
    assert set(GAPS) - set(hotkeys.MENU_GAPS) == set(GAPS) == {
        "List Commands", "Add Shortcut... ", "Add Shortcut by Name... ",
        "Remove Shortcut..."}
    assert hotkeys.MENU_GAPS == {}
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

    **One sentence and one name from
    [#515](https://github.com/aseeber/PyFiji/issues/515)**, which built the live menu bar and
    took the two `Add Shortcut` rows with it. They were the pair #306 declared as *one
    mechanism twice over* and they left as a pair, so the assertion below went from two names
    to one without ever being two-rows-one-name for a commit in between.

    **No sentences and no names since
    [#655](https://github.com/aseeber/PyFiji/issues/655)**, so the loop runs zero times and
    the assertion that carried the gate is a check on `MECHANISM_NAMES` instead: the name
    this module was the only holder of has to be **gone from the vocabulary**, which is the
    same rule from the other end — `command_survey`'s *a name with no live refusal is dead
    vocabulary*. A loop over an empty table asserts nothing, and the retired-name list below
    is what stops this test quietly becoming a no-op. It now has three members and all three
    left this module.
    """
    names = []
    for label, sentence in hotkeys.MENU_GAPS.items():
        hits = [name for name, pattern in cs.MECHANISM_NAMES
                if re.search(pattern, sentence)]
        assert len(hits) == 1, (label, hits)
        names.append(hits[0])
    assert names == [] and hotkeys.MENU_GAPS == {}
    for retired in (RETIRED_MECHANISM, RETIRED_MENU_MECHANISM, RETIRED_METHOD):
        assert retired not in {name for name, _ in cs.MECHANISM_NAMES}
    # The two install rows shared one name and one sentence, which was the module's own
    # claim: they differ only in how their dialog asks for a command. #515 built both at
    # once for exactly that reason, so neither is in the table at all now.
    assert not {"Add Shortcut... ", "Add Shortcut by Name... "} & set(hotkeys.MENU_GAPS)


def test_the_two_new_mechanisms_are_named_for_what_pyfiji_lacks_and_not_for_what_it_has():
    """The distinction the `Add Shortcut...` ruling turns on, asserted in both directions.

    `Menus.installPlugin` **is** transcribed, so the mechanism could not be named for it —
    the sentence names an effect and says the method is present. `Menus.uninstallPlugin` was
    **not**, so that one was named for the method. `claim_audit.transcribes` is the owner of
    that question and is asked here rather than reasoned about, which is what makes the pair
    a derivation — and the derivation did exactly what its own docstring promised:

        *if somebody transcribes `uninstall_plugin` tomorrow, this fails and the ruling is
        re-read.*

    [#655](https://github.com/aseeber/PyFiji/issues/655) is that tomorrow. The test is
    re-pointed rather than deleted, because both halves of #306's distinction are still
    checkable and the *second* half is now the interesting one: a mechanism named for a
    method must leave `MECHANISM_NAMES` the moment the method exists, or the queue is
    carrying a name its own rule calls dead vocabulary. So what used to be *the port does
    not have this* is now *the port has this and the vocabulary knows*, which is the same
    clause read from the far side.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import claim_audit as ca

    assert ca.transcribes("Menus", "installPlugin")
    assert ca.transcribes("Menus", "uninstallPlugin")
    assert hasattr(menus, "install_plugin") and hasattr(menus, "uninstall_plugin")
    assert RETIRED_METHOD not in {name for name, _ in cs.MECHANISM_NAMES}
    # Both rows are out and the table is empty, which is the pair's end state: the install
    # left at #515 on a mechanism that was never a method, the removal at #655 on one that
    # always was, and neither landing moved the other row by a character.
    assert not {"Add Shortcut... ", "Remove Shortcut..."} & set(hotkeys.MENU_GAPS)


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


# ---------------------------------------------------------------------------
# 6. `Remove Shortcut...` — #655
# ---------------------------------------------------------------------------

#: The `shortcuts` column of `docs/wayfinder/options-census.pristine.a.tsv`, which is
#: `Menus.pluginsPrefs` itself and the **only** committed reference that watched this row do
#: anything. `command-effects.tsv:383` is `-` in `after` and `obs` on both specimens; the
#: census drove the row with the same options and read the Vector before and after.
CENSUS = ROOT / "docs" / "wayfinder" / "options-census.pristine.a.tsv"


@contextlib.contextmanager
def clicking(listener):
    """The two seams a **click** needs that a macro drive does not, together.

    `generic_dialog.show_listener` is the dismissal — the user pressing OK or Cancel, and
    whatever they changed before they did — and `generic_dialog.measurer` is the text
    measurer `layout` refuses without. The measurer is `tests/test_binner.py`'s `real`:
    ij1's own advances at `Dialog 12`, which is the font a `GenericDialog` has and the
    closest thing to the geometry a click gets with no toolkit installed.

    **It is the arm that decides whether this row runs**, which is #525's rule: a macro can
    only ever take index 0 of the choice, so a drive that never lays the dialog out has not
    shown that a user could pick.
    """
    generic_dialog.show_listener = listener
    # A factory, not the measure itself — `layout` calls `measurer()` to get one
    # (`generic_dialog.py:3322`), which is what lets the application install a `QFontMetrics`
    # bound to a widget that does not exist yet.
    generic_dialog.measurer = lambda: (
        lambda text: fonts.java_string_bounds_width(text, 12))
    try:
        yield
    finally:
        generic_dialog.show_listener = None
        generic_dialog.measurer = None


def census_shortcuts():
    """`n=4/<receipt> <receipt>…>n=3/…` for this row, as two lists of receipt strings.

    Parsed rather than retyped, for `test_live_menu_bar`'s reason: the four strings are
    `Menus.installPlugin:1524`'s own output from a previous session on the team's machine,
    and a copy of them here would be this file asserting against itself.

    The split is on `") ` and not on a space, which is the one boundary a receipt cannot
    contain: three of the four end in `ij.plugin.Hotkeys("<label>")` and the fourth is
    `fiji.util.Recent_Commands`, which has no argument and is last in both halves.
    """
    for line in CENSUS.read_text(encoding="utf-8").splitlines()[1:]:
        row = line.split("\t")
        if row[3] == "Remove Shortcut...":
            out = []
            for half in row[16].split(">"):
                count, receipts = half.split("/", 1)
                parts = receipts.split('") ')
                items = [p + '")' for p in parts[:-1]] + [parts[-1]]
                out.append((int(count[len("n="):]), items))
            return out
    raise AssertionError("the census no longer drives this row")


def the_teams_four():
    """The census's state, reached the way the team's machine reached it — no seeding.

    Three of the four receipts are already here: `install_plugins` read `plugin00`-`02` out
    of the fixture and kept them verbatim (`Menus.java:617`, `:633`). The fourth is Fiji's,
    and `install_plugins` is right to have dropped it — `:621`'s `found` test refuses a
    non-`ij.` class when there is no `plugins/` folder to find it in, which is why a bare
    PyFiji shows nine rows in this submenu where the team's shows ten.

    So it is installed through the statement that put it there on the team's machine:
    `fiji_hooks.install_recent_commands` calls `menus.install_plugin` with arguments read
    off `Fiji_Plugins-3.1.3.jar`'s bytecode. The receipt that produces is `:1523-1524`'s
    output and is asserted against the census's, byte for byte, by the caller.
    """
    assert menus.install_plugin(fiji_hooks.RECENT_COMMANDS, menus.SHORTCUTS_MENU,
                                *fiji_hooks.RECENT_COMMANDS_ROW, None) == menus.NORMAL_RETURN
    return list(menus.plugins_prefs())


def test_the_censuss_four_receipts_are_what_install_plugin_writes():
    """The join between the two halves of this row, and it is a format claim.

    `Menus.installPlugin:1523-1524` builds `menuCode,"command[shortcut]",plugin` and
    `uninstallPlugin:1533` matches on a substring of it. The census recorded four of those
    strings from a session on the team's machine; this asserts that PyFiji produces the
    same four bytes for byte, three of them read back out of the preferences file and the
    fourth written by `install_plugin` itself on this run.

    **The fourth is the one that tests the statement** — the other three are strings the
    port copied — and it is the hardest of the four to get right: `[9]` is `:1523`'s
    bracket arm, which only fires for a non-function key with a known code.
    """
    (before_n, before), (after_n, _after) = census_shortcuts()
    assert (before_n, after_n) == (4, 3)
    assert the_teams_four() == before
    assert before[-1] == 'h,"*recent commands[9]",fiji.util.Recent_Commands'


def test_uninstall_plugin_reproduces_the_measured_transition_exactly():
    """`n=4>n=3`, over the census's own four — the sharpest oracle this row has.

    What is under test is `Menus.uninstallPlugin` alone: given the state the team's machine
    was in, does the statement at `:1533-1536` remove the element the census says it
    removed? It does, and the one that goes is the **third** — `*PNG...` is `plugin02` —
    so this grades #174's reading from the other end as well: the entry removed is the one
    `getShortcuts`' case-insensitive sort puts first, and nothing in `uninstallPlugin`
    prefers the earliest receipt.
    """
    (_n, _before), (_m, after) = census_shortcuts()
    the_teams_four()
    assert hotkeys.get_shortcuts()[0] == "*PNG...", (
        "the choice's index 0, which is what a macro-driven click takes")
    assert menus.uninstall_plugin("*PNG...") == menus.NORMAL_RETURN
    assert list(menus.plugins_prefs()) == after


def test_a_command_no_receipt_mentions_is_command_not_found():
    """`:1542`'s other return, and the reason `removeHotkey` counts rather than trusts.

    Four of ij1's six `Menus` return codes belong to `installPlugin`; this is the one that
    is this method's own, and `Hotkeys.removeHotkey:118` is the only caller that reads it.
    """
    before = list(menus.plugins_prefs())
    assert menus.uninstall_plugin("*Nothing Like This") == menus.COMMAND_NOT_FOUND
    assert list(menus.plugins_prefs()) == before


def test_the_substring_test_matches_more_than_the_caller_means():
    """`:1533` is `cmd.contains(command)` and this is what that costs, transcribed.

    A receipt for `*Tiles` contains the string `*Tile`, so asking to remove `*Tile` takes
    whichever of the two the `Vector` holds first. ij1's, and reproduced rather than
    tightened: the labels a user can choose come out of the same table the receipts were
    written from, so on this tree the two cannot disagree — but the statement can, and a
    guard here would be a claim about the tree.
    """
    menus._plugins_prefs[:] = ['h,"*Tiles[q]",ij.plugin.Hotkeys("Tiles")',
                               'h,"*Tile[J]",ij.plugin.Hotkeys("Tile")']
    assert menus.uninstall_plugin("*Tile") == menus.NORMAL_RETURN
    assert list(menus.plugins_prefs()) == ['h,"*Tile[J]",ij.plugin.Hotkeys("Tile")']


def test_the_row_removes_a_receipt_and_leaves_the_menu_row_where_it_is():
    """#150's landing rule for `Plugins ▸ Shortcuts ▸ Remove Shortcut...`, driven.

    The whole content of this row is the first assertion and the whole content of ij1's own
    dialog message is the other four: *"Shortcuts are not removed until ImageJ is
    restarted."* The menu item, its accelerator, its command-table entry and the shortcut
    code are all still there when the row returns, and that is not a shortfall — it is
    `Menus.uninstallPlugin` touching one list and nothing else.

    Driven the way the census drove it: `macro.set_options` with no `shortcut=` key, so
    `getNextChoice` returns index 0 of the sorted list.
    """
    sub = menus.find_menu("Plugins > Shortcuts")
    before_items = [item.label for item in sub.items]
    assert "*PNG..." in before_items
    IJ.statuses.clear()
    macro.set_options("path=o.tif")
    try:
        executer.run("Remove Shortcut...")
    finally:
        macro.set_options(None)

    assert [r for r in menus.plugins_prefs() if "*PNG..." in r] == []
    assert [item.label for item in sub.items] == before_items
    assert menus.get_commands()["*PNG..."] == 'ij.plugin.Hotkeys("PNG...")'
    assert menus.shortcut_code("0") in menus.shortcuts()
    assert IJ.statuses[-1] == "1 shortcut removed; ImageJ restart required"


def test_the_committed_cell_grades_the_invariance_and_the_census_grades_the_row():
    """Both references, side by side, because neither says what the other says.

    `command-effects.tsv:383` is `OK` with `-` in `after` and `obs` on both specimens: of
    the harness's twenty-five terms not one moved, and the row had just taken a receipt out
    of `Menus.pluginsPrefs`. That is the same shape `Add Shortcut... `'s cell has
    (`tests/test_live_menu_bar.py`), and for the same reason — the Vector is not one of the
    twenty-five terms.

    The difference is that this row **is** one of the census's seven, so the thing the cell
    cannot see is measured by a committed file anyway. Both are asserted here rather than
    reasoned about: a reader who trusted only the effect reference would conclude this row
    does nothing at all.
    """
    row = ROWS["Remove Shortcut..."]
    assert row["klass"] == "ij.plugin.Hotkeys" and row["arg"] == "remove"
    assert row["tier"] == "invariant"
    for specimen in ("a", "b"):
        assert row[f"outcome_{specimen}"] == "OK"
        assert row[f"after_{specimen}"] == "-"
        assert row[f"obs_{specimen}"] == "-"
    driven = [line.split("\t")[3] for line in
              CENSUS.read_text(encoding="utf-8").splitlines()[1:]]
    assert "Remove Shortcut..." in driven


def test_the_empty_arm_prints_the_message_and_drops_the_caption(capsys):
    """`:90-92`, and it is reachable on any tree nobody has installed a shortcut on.

    `get_shortcuts` answers `None` rather than `[]` for a command table with no `*` key,
    which is the value `:90` tests. The box is captioned `Remove...` where this class's
    other two are captioned `Hotkeys` — ij1's inconsistency, transcribed — and **the
    caption is exactly what a headless run loses**: `IJ.showMessage`'s `ij==null` arm is
    `System.out.println(msg)` (`IJ.java:817`), so the title never reaches the console. That
    is `ij.show_message`'s own declared transcription and this is a second site for it.
    """
    for label in [k for k in menus.get_commands() if k.startswith("*")]:
        del menus._plugins_table[label]
    assert hotkeys.get_shortcuts() is None
    before = list(menus.plugins_prefs())
    hotkeys.Hotkeys().run("remove")
    printed = capsys.readouterr().out
    assert printed == "No shortcuts found.\n"
    assert "Remove..." not in printed, "`:817` prints msg and drops title"
    assert list(menus.plugins_prefs()) == before


def test_remove_all_is_a_second_dialog_and_a_macro_says_yes_to_it():
    """`:104-110`, the checkbox arm, and the key a macro has to spell to reach it.

    `GenericDialog.getNextBoolean` looks up `Macro.trimKey` of the saved label, which
    truncates at the first space — so *"Remove all 3 shortcuts"* is keyed **`remove`**, and
    that is what an options string has to carry. Derived here rather than written down,
    because the label counts the shortcuts and the count is the tree's.

    `IJ.showMessageWithCancel` is a `GenericDialog` (`IJ.java:876-881`), so under macro
    options it returns **OK** without showing anything — ij1's own fork, and the arm every
    reference in this repository is taken on. All three receipts go.
    """
    shortcuts = hotkeys.get_shortcuts()
    assert len(shortcuts) == 3
    key = macro.trim_key(f"Remove all {len(shortcuts)} shortcuts")
    assert key == "remove"
    IJ.statuses.clear()
    macro.set_options(f"{key} path=o.tif")
    try:
        hotkeys.Hotkeys().run("remove")
    finally:
        macro.set_options(None)
    assert list(menus.plugins_prefs()) == []
    assert IJ.statuses[-1] == "3 shortcuts removed; ImageJ restart required"
    # `:110` — the static is cleared on the remove-all arm and holds the chosen label on
    # the other. Both are ij1's and neither is read again by this class.
    assert hotkeys.command == ""


def test_a_cancelled_dialog_removes_nothing():
    """`:100-101`, and the arm no macro can take — so it is driven through the listener.

    `show_dialog` without macro options needs `generic_dialog.show_listener`, which is the
    seam every dialog row's tests use. Cancelling there is what a user clicking *Cancel*
    does, and the assertion is that the `Vector` is untouched: this row has no other state
    to leak.
    """
    before = the_teams_four()

    def cancel(gd):
        gd.was_canceled = True

    with clicking(cancel):
        hotkeys.Hotkeys().run("remove")
    assert list(menus.plugins_prefs()) == before


def test_a_click_chooses_and_the_choice_is_the_one_removed():
    """The arm a **click** takes, which is #525's rule and the reason this row counts as run.

    The macro arm above can only ever take index 0; a user picks. The listener selects
    `*Z Project...` — the last of the four by the sort and the *first* receipt in the list
    — so this separates *what the dialog chose* from *where the receipt sits*, which the
    macro drive cannot.

    Driven on the team's four rather than on this tree's three, and that is not a
    convenience: see the test below, which measures why.
    """
    the_teams_four()

    def choose(gd):
        gd.choice[0].selected = gd.choice[0].items.index("*Z Project...")

    IJ.statuses.clear()
    with clicking(choose):
        hotkeys.Hotkeys().run("remove")
    assert [r for r in menus.plugins_prefs() if "*Z Project..." in r] == []
    assert len(menus.plugins_prefs()) == 3
    assert IJ.statuses[-1] == "1 shortcut removed; ImageJ restart required"


def test_whether_the_dialog_lays_out_depends_on_the_users_own_shortcut_labels():
    """The growth-pass wall, measured across the four states this dialog can be in.

    `arrange_grid` takes a column's width from the widest **single-column** cell in it
    (`generic_dialog.py:1495`), and every widget this dialog adds but the choice spans two.
    So what decides whether the dialog lays out is the width of the `Shortcut:` label plus
    the widest **installed shortcut label** — which is the user's own data:

        1 shortcut   the message Label needs 176px, the columns give 130  refuses
        2 shortcuts  the checkbox needs 165px, the columns give 130       refuses
        3 shortcuts  the checkbox needs 165px, the columns give 152       refuses
        4 shortcuts  `*recent commands` widens the choice                 lays out

    Measured under ij1's own advances at `Dialog 12`. **The fourth is the team's**, so the
    machine the census was taken on is one where a click works, and this tree's three is
    one where it does not.

    **That is not a shortfall of this row and
    [#502](https://github.com/aseeber/PyFiji/issues/502) is the ruling.** It measured seven
    labels against `GridBagLayout's column-growth pass`, found that ij1 lays out **none** of
    them on the arm the reference took — `showDialog` under macro options is
    `dispose(); return;` — and retired the mechanism from `MECHANISM_NAMES` because no row
    was waiting on it. The wall is in front of a *click*, it is real, and it belongs to
    `generic_dialog` rather than to any row. #502 named seven labels; this row is one more
    with the same property and, as far as this repository has measured, the first on
    **both** sides of it depending on what the user installed. *One more* rather than *the
    eighth*: the name is retired, so nothing derives that population any more and a count
    here would be a hand count with no oracle.
    """
    layouts = {}
    for names in (["*PNG..."], ["*PNG...", "*Tile"],
                  ["*PNG...", "*Tile", "*Z Project..."],
                  ["*PNG...", "*recent commands", "*Tile", "*Z Project..."]):
        gd = generic_dialog.GenericDialog("Remove")
        gd.add_choice("Shortcut:", names, "")
        if len(names) > 1:
            gd.add_checkbox(f"Remove all {len(names)} shortcuts", False)
        gd.add_message("Shortcuts are not removed\nuntil ImageJ is restarted.")
        try:
            gd.layout(measure=lambda text: fonts.java_string_bounds_width(text, 12))
            layouts[len(names)] = "lays out"
        except NotTranscribed as problem:
            layouts[len(names)] = str(problem).split(";")[0]

    assert layouts[4] == "lays out", "the team's own four, and the census's"
    assert layouts[3] == ("a Checkbox spanning 2 columns needs 165.0px where they give "
                          "152.0px")
    assert layouts[2] == ("a Checkbox spanning 2 columns needs 165.0px where they give "
                          "130.0px")
    assert layouts[1] == ("a Label spanning 2 columns needs 176.0px where they give "
                          "130.0px"), (
        "with one shortcut there is no checkbox and the message is what overflows")


def test_the_receipt_survives_a_quit_and_the_removal_outlives_one_too(tmp_path):
    """The round trip the ticket asked for, end to end, through PyFiji's own file.

    Five steps, each one a thing ij1 does at a different moment:

    1. `install_plugins` reads `pluginNN` out of the loaded preferences and keeps a receipt
       (`Menus.java:603`, `:633`).
    2. `prefs.save` writes them back under the same keys (`Prefs.java:515` ->
       `Menus.savePreferences:1689-1693`), into `PyFiji_Prefs.txt` and **never** into
       `IJ_Prefs.txt` — ADR 0011 §1, enforced by `save`'s own name check.
    3. A second `load` layers PyFiji's file over ij1's, so the keys the previous session
       wrote win (ADR 0022 §2).
    4. `Remove Shortcut...` takes one out.
    5. The next save writes two keys where the first wrote three, and the receipt that was
       removed is gone from the file.

    **Step 3 is what makes the row mean anything.** `uninstallPlugin` touches no menu, so
    the only observable it has is what the *next* launch builds — which is exactly what
    ij1's own dialog says at `Hotkeys.java:98`. A test that stopped at step 4 would be
    asserting a list.

    The file goes under `tmp_path`: `conftest` has already redirected
    `prefs.pyfiji_prefs_dir` for the whole session, and this narrows it again per test so
    the two saves below are the only writes in it.
    """
    prefs.set_pyfiji_prefs_dir(tmp_path)
    try:
        first = prefs.save(when="Sat Nov 07 00:00:00 GMT 2026")
        assert first.name == "PyFiji_Prefs.txt"
        written = prefs.parse_properties(first.read_text(encoding="latin-1"))
        plugins = {k: v for k, v in written.items() if k.startswith("plugin")}
        assert plugins == {
            "plugin00": 'h,"*Z Project...[u]",ij.plugin.Hotkeys("Z Project...")',
            "plugin01": 'h,"*Tile[J]",ij.plugin.Hotkeys("Tile")',
            "plugin02": 'h,"*PNG...[0]",ij.plugin.Hotkeys("PNG...")'}

        # The relaunch: ij1's file, then PyFiji's over it, then the bar built from both.
        prefs.reset()
        prefs.load(FIXTURE)
        assert prefs.pyfiji_loaded_path() == first
        menus.reset_menu_bar()
        menus.menu_bar()
        executer.register_menu_rows()
        assert len(menus.plugins_prefs()) == 3

        macro.set_options("path=o.tif")
        try:
            executer.run("Remove Shortcut...")
        finally:
            macro.set_options(None)

        second = prefs.save(when="Sat Nov 07 00:00:01 GMT 2026")
        again = prefs.parse_properties(second.read_text(encoding="latin-1"))
        plugins = {k: v for k, v in again.items() if k.startswith("plugin")}
        assert plugins == {
            "plugin00": 'h,"*Z Project...[u]",ij.plugin.Hotkeys("Z Project...")',
            "plugin01": 'h,"*Tile[J]",ij.plugin.Hotkeys("Tile")'}
        assert "*PNG..." not in second.read_text(encoding="latin-1")
    finally:
        prefs.reset()
        prefs.load(FIXTURE)


def test_the_keys_are_ij1s_two_digit_arithmetic_and_not_a_format():
    """`"plugin" + (index/10)%10 + index%10`, `Menus.java:1690`, transcribed as written.

    Integer division on a two-digit field, so the hundred-and-first receipt is written under
    `plugin00` again — ij1's own wrap, unreachable from the reading side because
    `installPlugins` stops at 100 (`:602`). Driven here because the difference from a
    `%02d` is invisible at three receipts and total at a hundred and one.
    """
    menus._plugins_prefs[:] = [f'h,"*r{i}",ij.plugin.Hotkeys("r{i}")' for i in range(101)]
    props = {}
    menus.save_preferences(props)
    assert props["plugin00"] == 'h,"*r100",ij.plugin.Hotkeys("r100")', (
        "the 101st receipt wrapped onto the first key, which is what the arithmetic says")
    assert len([k for k in props if k.startswith("plugin")]) == 100
