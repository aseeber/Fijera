"""The menu bar after the build — [#515](https://github.com/aseeber/PyFiji/issues/515).

`docs/wayfinder/live-menu-bar.md` is the note. Three things are asserted here and they are
three different kinds of claim:

1. **The peer exists and is bound to one `MenuBar` object.** `menus.set_menu_bar_peer` and
   `menus.showing` are `java.awt.MenuComponent.peer` and `getPeer()!=null`, and the whole
   reason `Help ▸ Refresh Menus` is still refusing is that `showing` asks *identity*. So
   the identity question is asserted in both directions, because a version that compared
   labels would have turned that row green by accident.
2. **A row added after the walk draws, binds its key and reaches the command.**
   `Plugins ▸ Shortcuts ▸ Add Shortcut... ` is the row, driven with `macro.set_options`
   and `executer.run` the way the effect reference drove it, and checked on the model, on
   the widget and in the registry — three places, because the ticket this builds was
   *"the model half is already here"* and only the other two are new.
3. **The committed cell**, which grades none of that and is asserted as the invariance it
   is. `docs/wayfinder/command-effects.tsv:381` is `OK` with `-` in `after` and `obs` on
   both specimens; `docs/wayfinder/the-options-census.md` §1 is why no committed reference
   watched `Menus.pluginsPrefs` for this row. Both facts are read off the files rather
   than quoted.

The whole file builds `MainWindow`s and shows nothing, which is `tests/conftest.py`'s rule.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

pytest.importorskip("PySide6")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                       # noqa: E402

import fiji_rows                                                  # noqa: E402

from pyfiji import fiji_hooks, fiji_menubar                       # noqa: E402
from pyfiji.ij1 import executer, hotkeys, macro, menus            # noqa: E402
from pyfiji.ij1.ij import IJ                                      # noqa: E402
from pyfiji.ui.main_window import MainWindow                      # noqa: E402

#: The two labels this ticket moved out of `hotkeys.MENU_GAPS`, and the one it left.
LANDED = ("Add Shortcut... ", "Add Shortcut by Name... ")
LEFT_REFUSING = "Remove Shortcut..."

#: The committed effect rows, keyed by label — `tests/test_analyzer.py`'s `ROWS`.
ROWS = {r["label"]: r for r in cs.effects()}

#: The options string every row of the effect reference was driven with
#: (`docs/wayfinder/the-macro-fork.md` §2). The path is the harness's `o.tif`; what matters
#: here is that it carries neither a `shortcut=` nor a `command=` key, so both
#: `getNextChoice` calls fall back to their defaults exactly as they did in the reference.
REFERENCE_OPTIONS = "path=o.tif"


@pytest.fixture(autouse=True)
def _fresh_hotkeys_statics():
    """`Hotkeys.command` and `Hotkeys.shortcut` are Java statics and this is one process."""
    hotkeys.reset_statics()
    yield
    hotkeys.reset_statics()
    macro.set_options(None)


def shortcuts_menu():
    return menus.find_menu("Plugins > Shortcuts")


# ---------------------------------------------------------------------------
# 1. the peer, and the identity question `Refresh Menus` turns on
# ---------------------------------------------------------------------------

def test_nothing_is_peered_until_a_window_has_walked_the_tree(app):
    """`IJ.init()` on a JVM with no frame builds a bar nobody is showing, and so does
    every test in this suite that only calls `menus.menu_bar()`. `showing` must be false
    there or `menus.install_plugin` would reach a `MainWindow` that does not exist."""
    assert menus.menu_bar_peer() is None
    assert not menus.showing(shortcuts_menu())


def test_the_window_is_the_peer_and_every_menu_on_its_bar_is_showing(app):
    """`ij.setMenuBar(mbar)` (`Menus.java:271-273`), which `_build_menus` runs last.

    Every `Menu` in the tree, not a sample: `showing` walks the `parent` chain to a root
    and asks the bar for it, so a submenu three deep is the case that could fail on its
    own.
    """
    win = MainWindow()
    assert menus.menu_bar_peer() is win
    for _path, item in menus.menu_bar().leaves():
        if isinstance(item, menus.Menu):
            assert menus.showing(item), _path
    for menu in menus.menu_bar().menus:
        assert menus.showing(menu), menu.label


def test_the_popup_is_not_on_the_bar_and_is_therefore_not_peered(app):
    """`Menus.popup` hangs off nothing — it is not in `MenuBar.menus`, which is the same
    fact `menus.PopupMenu`'s docstring keeps every leaf count honest with. So
    `MacroInstaller.installPopupMenu`'s `removeAll()` reaches no widget, which is correct:
    `ui/main_window.image_popup` builds its `QMenu` lazily on the first right click and
    therefore reads whatever the model holds at that moment."""
    MainWindow()
    popup = menus.popup_menu()
    assert popup is not None
    assert popup not in menus.menu_bar().menus
    assert not menus.showing(popup)


def test_a_rebuilt_bar_is_not_the_peered_one_and_that_is_why_refresh_menus_refuses(app):
    """**The assertion `Help ▸ Refresh Menus`' refusal rests on.**

    `Menus.updateImageJMenus` is `new Menus(); m.addMenuBar()` (`Menus.java:1707-1708`),
    which in this port is `reset_menu_bar()` and then a fresh `menu_bar()`. The new tree is
    a different set of objects, the peer still names the old bar, and `showing` answers
    `False` — so every `add` inside a rebuild is model-only, which is the answer AWT gives
    for a `Menu` with no peer.

    Asserted by identity and by label together, because the two disagree here and a
    `showing` written on labels would have made this row's refusal false without anything
    saying so.
    """
    win = MainWindow()
    old = menus.menu_bar()
    assert menus.menu_bar_peer() is win
    menus.reset_menu_bar()
    new = menus.menu_bar()
    assert new is not old
    rebuilt = menus.find_menu("Plugins > Shortcuts")
    assert rebuilt is not None
    assert rebuilt.label == "Shortcuts"
    assert not menus.showing(rebuilt)
    assert [m.label for m in new.menus] == [m.label for m in old.menus]


def test_the_two_index_spaces_are_the_same_one_over_the_whole_tree(app):
    """`qmenu.actions()[i]` draws `menu.items[i]`, which is what `_place` is a lookup
    rather than a search because of.

    An invariant of `_fill` and not of Qt: separators go in as one `QAction`, a submenu as
    its `menuAction`, and a row as itself. Asserted over the whole bar rather than over the
    one menu this ticket writes into, because the next mechanism to add a row will pick a
    different one.
    """
    win = MainWindow()
    for menu in menus.menu_bar().menus:
        _assert_parallel(win, menu)


def test_the_index_spaces_hold_on_an_install_where_a_mechanism_already_added_rows(app):
    """The same invariant at tier 3, where the install's own rows are in the tree too.

    This is the case the no-install build cannot reach: `fiji_bridge.install`'s 103 rows,
    `fiji_hooks.add_menu_items`' five and `install_recent_commands`' one are all added
    **above** `set_menu_bar_peer` in `_build_menus`, so they are drawn by the walk rather
    than by the peer. `*recent commands` is the row the old refusal sentence cited as the
    one that *"does appear, because `fiji_hooks` installs it before that walk"*, and it
    still appears for exactly that reason — which is what says the peer was added without
    moving where any existing row comes from.
    """
    fiji_rows.needs_install()
    win = fiji_rows.build()
    for menu in menus.menu_bar().menus:
        _assert_parallel(win, menu)
    sub = menus.find_menu("Plugins > Shortcuts")
    labels = [i.label for i in sub.items]
    assert "*recent commands" in labels
    qmenu = win._qmenus[id(sub)]
    at = labels.index("*recent commands")
    assert qmenu.actions()[at].text().startswith("*recent commands\t")
    assert menus.menu_bar_peer() is win


def _assert_parallel(win, menu):
    qmenu = win._qmenus[id(menu)]
    assert len(qmenu.actions()) == len(menu.items), menu.label
    for item, act in zip(menu.items, qmenu.actions()):
        if item.separator:
            assert act.isSeparator(), (menu.label, item.label)
        elif isinstance(item, menus.Menu):
            assert act.menu() is win._qmenus[id(item)], (menu.label, item.label)
            _assert_parallel(win, item)


# ---------------------------------------------------------------------------
# 2. the row that landed
# ---------------------------------------------------------------------------

def _drive_add_shortcut(label):
    """One click's worth of `Add Shortcut... `, driven the way the reference drove it."""
    macro.set_options(REFERENCE_OPTIONS)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def test_add_shortcut_puts_a_row_on_the_model_the_widget_and_the_registry(app):
    """The landing, asserted in the three places the ticket said were two short.

    `Menus.installPlugin` writes a `MenuItem` with its accelerator (`:1504-1521`) and a
    `pluginsTable` entry (`:1522`); `menus.install_plugin` has done both since
    [#76](https://github.com/aseeber/PyFiji/issues/76). What this ticket added is the
    `QAction` beside it and the registry entry behind it, so all three are checked and the
    first is checked too — a peer that drew a row the model did not have would be worse
    than no peer.

    The command and the shortcut are **derived**, not written down: `getAllCommands()` and
    `getAvailableShortcuts()` decide them, and under macro options with neither key present
    `getNextChoice` returns each list's own first member. Writing `16-bit` and `0` here
    would be asserting this install's tree rather than ij1's two defaults.
    """
    win = MainWindow()
    want_command = hotkeys.get_all_commands()[0]
    want_shortcut = hotkeys.get_available_shortcuts()[0]
    sub = shortcuts_menu()
    before = len(sub.items)
    qmenu = win._qmenus[id(sub)]

    _drive_add_shortcut("Add Shortcut... ")

    starred = "*" + want_command
    # the model
    assert len(sub.items) == before + 1
    item = sub.items[-1]
    assert item.label == starred
    assert item.shortcut == menus.shortcut_code(want_shortcut)
    assert menus.get_commands()[starred] == f'ij.plugin.Hotkeys("{want_command}")'
    assert menus.shortcuts()[item.shortcut] == starred
    # the widget
    assert len(qmenu.actions()) == len(sub.items)
    act = qmenu.actions()[-1]
    assert act.text().startswith(starred + "\t")
    assert act.data() == starred
    assert not act.shortcut().isEmpty()
    # the registry, through the door a click takes — with the dispatch stubbed, because
    # `do_command` starts a *thread* and a command outliving this test would write a
    # registry `conftest._fresh_menu_bar` has already restored. What is under test is the
    # statement above it: `_run_added` re-derives the registry before dispatching, which is
    # the one thing `_run` does not do.
    assert starred not in executer.COMMANDS, (
        "the entry is written at Menus.java:1522, after the add that drew the row, so "
        "nothing has registered it yet and this is the gap _run_added closes")
    sent = []
    real = executer.do_command
    executer.do_command = lambda label, imp=None: sent.append(label)
    try:
        win._run_added(starred)
    finally:
        executer.do_command = real
    assert sent == [starred]
    assert executer.COMMANDS[starred] == (hotkeys.Hotkeys, want_command)
    assert executer.answers(starred)


def test_a_second_install_of_the_same_command_is_refused_by_ij1s_own_guard(app):
    """`commandInUse` at `Menus.java:1482`, and the reason this is the test worth having
    for the error arms: the three `IJ.showMessage` calls under the `switch` are only
    reachable once the first install has succeeded, so they need a live bar to be reached
    at all and were unreachable before this ticket.

    The box itself is `a modal message box` and is somebody else's queue entry;
    `IJ.show_message`'s `ij!=null` fork prints to the console on a port with no
    application, which is ij1's own documented contract for the two-argument overload and
    the arm a `MainWindow`-less call takes. What is asserted here is the *return code*
    reaching the switch, because that is this row's statement and not the dialog's.
    """
    MainWindow()
    want_command = hotkeys.get_all_commands()[0]
    _drive_add_shortcut("Add Shortcut... ")
    assert menus.command_in_use("*" + want_command)
    plugin = f'ij.plugin.Hotkeys("{want_command}")'
    err = menus.install_plugin(plugin, menus.SHORTCUTS_MENU,
                               "*" + want_command, "z", None)
    assert err == menus.COMMAND_IN_USE


def test_add_shortcut_by_name_reproduces_the_cells_command_not_found(app):
    """`command-effects.tsv:382` is `THREW` on both specimens, and this is the ladder.

    Under macro options `getNextString` returns `""`, so `_resolve_by_name` probes `""`,
    `" "` and `"..."`, finds none of the three in the command table, restores `command` and
    calls the one-argument `IJ.error`. The log line is asserted byte for byte against the
    cell's own `log=` term; the `threw=` half is `Macro.abort()` unwinding on a thread
    whose name ends `Macro$`, which `ij1/macro.abort` declares as a divergence and sets a
    flag for instead.

    **And nothing is installed**, which is the half that makes this a different outcome
    from the row next door rather than the same one quietly.
    """
    MainWindow()
    sub = shortcuts_menu()
    before = len(sub.items)
    logged = len(IJ.logs)
    macro.reset_abort()
    macro.set_options(REFERENCE_OPTIONS)
    try:
        executer.run("Add Shortcut by Name... ")
    finally:
        macro.set_options(None)
    assert len(sub.items) == before
    assert IJ.logs[logged:] == ['<<error>> Command not found:\n \n   ""']
    assert macro.aborted()
    macro.reset_abort()


def test_add_shortcut_by_names_other_arm_is_the_one_nothing_measured_and_it_runs(app):
    """`ij1/hotkeys.py`'s third header finding, paid.

    It reads: *"The row's other arm, the one a click takes, is the one nothing has
    measured."* The reference could only ever reach the `IJ.error` because a macro with no
    `command=` key leaves `getNextString` returning `""`; **supply the key and the same
    method installs**, which is the arm a user typing into the `StringField` gets.

    Driven with both keys rather than one, because `shortcut=` is what says the choice is
    read out of the options at all: `7` is a free single character, `convertShortcutToCode`
    makes it 55, and the drawn row carries it.
    """
    win = MainWindow()
    sub = shortcuts_menu()
    qmenu = win._qmenus[id(sub)]
    macro.set_options("command=Tile shortcut=7")
    try:
        executer.run("Add Shortcut by Name... ")
    finally:
        macro.set_options(None)
    assert sub.items[-1].label == "*Tile"
    assert sub.items[-1].shortcut == menus.shortcut_code("7") == 55
    assert menus.get_commands()["*Tile"] == 'ij.plugin.Hotkeys("Tile")'
    assert qmenu.actions()[-1].text() == "*Tile\t" + fiji_menubar.accelerator_text("7", False)
    # `:83` — the static is cleared on a successful install and kept on a failed one.
    assert hotkeys.shortcut == ""
    assert hotkeys.command == "Tile"


def test_the_committed_cell_grades_the_invariance_and_nothing_else(app):
    """#150's landing rule, and the honest reading of what this cell can say.

    `after` and `obs` are `-` on both specimens: of the harness's twenty-five terms, not
    one moved — and the row installed a menu row, an accelerator, a command-table entry and
    a `Menus.pluginsPrefs` receipt. The last of those is watched by
    `tools/options_census.js`'s `shortcuts` term, which is `Menus.pluginsPrefs` itself; that
    census drives **seven** rows and this is not one of them, so no committed reference
    anywhere in this repository recorded what `Add Shortcut... ` wrote.

    So the cell is asserted as the invariance it is — read off the file, both specimens —
    and the install is asserted against the model in the test above. Writing it the other
    way round would be claiming the reference agreed with something it never looked at.
    """
    row = ROWS["Add Shortcut... "]
    for specimen in ("a", "b"):
        assert row[f"outcome_{specimen}"] == "OK"
        assert row[f"after_{specimen}"] == "-"
        assert row[f"obs_{specimen}"] == "-"
    assert row["tier"] == "invariant"
    census = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
              / "options-census.pristine.a.tsv").read_text(encoding="utf-8")
    driven = [line.split("\t")[3] for line in census.splitlines()[1:]]
    assert "Remove Shortcut..." in driven
    assert "Add Shortcut... " not in driven


def test_the_two_probe_repairs_and_the_bracket_repair_are_measured_not_asserted(app):
    """The three string repairs `install_hotkey` carries, each against the real table.

    `_resolve_by_name`'s two probes are `IJ_Props.txt`'s two label shapes — a trailing
    space and a trailing `...` — and the *order* decides which one `Add Shortcut` itself
    reaches, because `Add Shortcut...` and `Add Shortcut... ` are different keys.

    The bracket repair at `:65-68` is the one worth measuring, because its comment used to
    say *"no key of `menus.get_commands()` contains a `[` at all"* and **eight do**. What
    makes the arm unreachable is not the absence of brackets: it is that both ways a value
    can arrive return a *whole* key. The `Choice` hands back one of its own items, and
    `Macro.getValue`'s `[...]` quoting counts nesting (`Macro.java:132-145`) rather than
    stopping at the first `]` — so `command=[Put Behind [tab]]` round-trips. Transcribed
    anyway, because a parser that stopped at the first `]` is what the arm was written for.
    """
    MainWindow()
    table = menus.get_commands()
    assert len(table) == 416
    assert sum(1 for k in table if k.endswith(" ")) == 20
    bracketed = sorted(k for k in table if "[" in k)
    assert len(bracketed) == 8
    # Seven of the eight end in the bracket; `Reslice [/]...` carries one mid-label, which
    # is the case a first-`]` parser would truncate *and* a `+ "]"` retry would not repair.
    assert sum(1 for k in bracketed if k.endswith("]")) == 7
    for key in bracketed:
        assert macro.get_value(f"command=[{key}] path=o.tif", "command", "") == key
    assert "Add Shortcut... " in table
    assert "Add Shortcut..." not in table
    assert "Add Shortcut" not in table


def test_the_landed_rows_are_out_of_the_queue_and_the_third_is_not(app):
    """`command_survey`'s partition, which is what the ticket's acceptance is written on.

    The two that left are the pair #306 declared as one mechanism twice over; the one that
    stays is `Menus.uninstallPlugin`, which never touches a menu and so was never waiting
    on this.
    """
    live = cs.live_refusals()
    for label in LANDED:
        assert label not in live, label
        assert label not in hotkeys.MENU_GAPS, label
        assert cs.is_built(executer.COMMANDS[label][0], label), label
    assert LEFT_REFUSING in live
    assert cs.mechanism_named(live[LEFT_REFUSING]) == "Menus.uninstallPlugin"


def test_a_run_time_row_is_not_marked_and_the_mark_is_pyfijis_own(app):
    """ADR 0021's overlay stops at the measured inventory, deliberately.

    `qmenu.marked` is computed by `_fill` from `executer.owes_a_ticket`, and
    `add_item` does not extend it: `Menus.installPlugin` writes the command-table entry one
    statement *after* the `menu.add` that draws the row, so the predicate would be asked
    before there is anything to ask it about — and its answer for a label with no entry is
    `False` anyway (ADR 0021 §4's `else_branch` residue). A run-time row is in no inventory,
    so `tests/test_menu_marks.py`'s equality between `owes_a_ticket` and
    `command_survey.backlog_rows()` is untouched by this.
    """
    win = MainWindow()
    sub = shortcuts_menu()
    qmenu = win._qmenus[id(sub)]
    before = qmenu.marked
    _drive_add_shortcut("Add Shortcut... ")
    assert qmenu.marked == before
    assert "*" + hotkeys.get_all_commands()[0] not in qmenu.marked


# ---------------------------------------------------------------------------
# 3. the other half of the peer: a row leaving
# ---------------------------------------------------------------------------

def test_null_shortcut_takes_the_accelerator_off_a_drawn_row_in_place(app):
    """`SearchBarHacker.nullShortcut`'s remove/insert pair, now that there is a peer.

    AWT needs the pair because `MenuItem.deleteShortcut` writes the field without telling
    the peer, so a realised row keeps drawing the accelerator until it is re-created
    (`fiji_hooks.null_shortcut`). PyFiji did not need it and now does, for the same reason
    and at the same statement — which is the one place in this tree where a transcription
    kept *"for a peer this port does not have"* and then acquired one.

    Driven after the build rather than during it: at startup this runs above
    `set_menu_bar_peer` and is model-only, so a test that only exercised
    `_build_menus` would assert nothing about either half.
    """
    win = MainWindow()
    util = menus.find_menu("Plugins > Utilities")
    qmenu = win._qmenus[id(util)]
    labels = [i.label for i in util.items]
    at = labels.index("Find Commands...")
    # Put an accelerator back, because `add_search_bar` already took this one off during
    # the build — the row is the one Fiji's own hack targets and the state under test is
    # *a drawn row that has one*.
    # Lower case, because `convertShortcutToCode` adds 200 to an upper-case letter
    # (`Menus.java:1587`) and `MenuItem.shortcut` holds the *key code* with the shift state
    # in its own field — the `265 <= code <= 290` split `install_plugin` makes at `:1514`.
    util.items[at].shortcut = menus.shortcut_code("l")
    qmenu.removeAction(qmenu.actions()[at])
    win.add_item(util, util.items[at], at)
    assert qmenu.actions()[at].shortcut().toString() == "Ctrl+L"

    fiji_hooks.null_shortcut(menus, "Plugins", "Utilities", "Find Commands...")

    assert [i.label for i in util.items] == labels
    assert len(qmenu.actions()) == len(util.items)
    assert qmenu.actions()[at].shortcut().isEmpty()
    assert qmenu.actions()[at].text() == "Find Commands..."
