"""`Plugins > Utilities > Control Panel...` — the window, the tree and the empty cell — #631.

`ij.plugin.ControlPanel` builds a tree of every menu command and shows it in a
`javax.swing.JFrame` (`ControlPanel.java:715-718`). [#321](https://github.com/aseeber/PyFiji/issues/321)
transcribed the walk and stopped in front of the window;
[#631](https://github.com/aseeber/PyFiji/issues/631) builds the window.

WHY A ROW THAT OPENS A WINDOW HAS AN EMPTY CELL, ASSERTED AND NOT RECITED
========================================================================
`docs/wayfinder/command-effects.tsv:389` is `-` in `after` and `obs` on **both** specimens,
at 56 ms and 59 ms, with `outcome` `OK`. The reason is the window's registration and not the
click: `ControlPanel`'s only `WindowManager` call in 1092 lines is `setWindow(getFrame())`
(`:953`), and `setWindow` assigns `frontWindow` and fills no list
(`WindowManager.java:435-441`). A second committed reference sees what that one cannot —
`docs/wayfinder/window-census.order.tsv:7-8` records `javax.swing.JFrame[Control Panel]`
arriving in `allwin` and in `showing` while `wins` stays `none` — so the pair of them is the
whole claim: *the window opens, and the instrument that grades this row cannot see it.*

**The two are asserted in one test on purpose.** Either alone is weak: the empty cell would
pass with this module deleted (`CONTEXT.md`'s twenty-ninth caution, an expectation moving
with its subject) and the window alone says nothing about the row's committed evidence.

WHAT THE PREFERENCE DECIDES, WHICH IS WHICH ARM OF `load` RUNS
==============================================================
`docs/wayfinder/ij-prefs-fixture.txt:7` is `.Control_Panel.@Main=1212 247 136 402`, so on the
team's machine `restoreVisiblePanels` (`:79`) builds the panel and `:80-81`'s `newPanel(root)`
— the statement every sentence about this row has pointed at since #321 — never runs. Both
arms are tested, and the preference is **read and never written**
([ADR 0011](../docs/adr/0011-preferences.md)).
"""
from __future__ import annotations

import io
import pathlib
import sys

import pytest
from PySide6.QtWidgets import QApplication, QMenuBar, QTreeWidget

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import window_census as wc                                         # noqa: E402

from pyfiji.ij1 import control_panel, executer, menus, prefs       # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.ui.control_panel import TreePanel                      # noqa: E402

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
FIXTURE = DOCS / "ij-prefs-fixture.txt"

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "ControlPanel.java").read_text(encoding="utf-8")

LABEL = "Control Panel..."

#: Spelled in halves so this file cannot be its own hit when a sweep looks for a refusal
#: sentence or a mechanism name — `tests/test_text_window.py:60`'s rule, and
#: `tools/redaction_sweep.py`'s *"so this file is not its own first hit"*.
MECHANISM = "a non-image top-level " + "window"

ROWS = {r["label"]: r for r in cs.effects()}

#: The geometry the team's file carries for the main panel, and the two things it decides.
GEOMETRY = (1212, 247, 136, 402)


@pytest.fixture(autouse=True)
def _empty_registry():
    """`tests/test_text_window.py`'s fixture — the registry is process-wide state."""
    WindowManager.reset()
    yield
    WindowManager.reset()


@pytest.fixture
def panels(app):
    """Install the door, collect every window built through it, and close them all.

    The door is `control_panel.show_listener`; `tests/conftest._no_leaked_control_panel_door`
    is what shuts it if a test forgets, and this closes the *windows*, which that fixture
    cannot: `ControlPanel` keeps them on the instance.
    """
    built = []

    def listener(node, pcp, is_main_panel, location):
        window = TreePanel(node, pcp, is_main_panel, location)
        built.append(window)
        return window

    control_panel.show_listener = listener
    yield built
    for window in built:
        window.hide()
        window.deleteLater()
    control_panel.show_listener = None


def _load_fixture():
    """The team's own preferences file, read as a launch would read it.

    `prefs.reset()` first because this module imports `command_survey`, whose `effects()`
    boots every command module at import and so serves a dozen keys from their defaults —
    and `prefs.load` refuses to arrive after that (`PrefsLoadedTooLate`, ADR 0011's
    ordering half). The reset is the fresh JVM the load belongs to.
    """
    prefs.reset()
    prefs.load(FIXTURE)


def _panel(cp, panels):
    """Run the row the way a click does and hand back the one window it opened."""
    cp.run("")
    assert len(panels) == 1
    return panels[0]


# ---------------------------------------------------------------------------
# The landing: the row runs, and the cell it is graded by is empty
# ---------------------------------------------------------------------------

def test_the_row_opens_a_window_the_instrument_that_grades_it_cannot_see(panels):
    """#150's landing rule, on a row whose committed cell is `-` on both specimens.

    Three things in one assertion, because no two of them are the claim: the cell is empty,
    the window is open, and `WindowManager` has never heard of it. The third is what joins
    the first two — `wins` is `WindowManager.getNonImageTitles()`
    (`tools/command_effects.js:1518`), the list `addWindow` fills, and this class never calls
    `addWindow`.
    """
    _load_fixture()
    cell = ROWS[LABEL]
    assert cell["outcome_a"] == cell["outcome_b"] == "OK"
    assert cell["after_a"] == cell["after_b"] == "-"
    assert cell["obs_a"] == cell["obs_b"] == "-"

    assert WindowManager.get_non_image_titles() == ()
    executer._register_command_modules()
    executer.run(LABEL)
    assert len(panels) == 1
    assert panels[0].get_title() == control_panel.ROOT_LABEL == "Control Panel"
    assert WindowManager.get_non_image_titles() == (), (
        "ControlPanel calls addWindow nowhere; a TreePanel that registered would make "
        "command-effects.tsv:389 wrong")
    assert panels[0].isVisible() is False, "the suite paints on nobody's desktop"
    assert "WindowManager.addWindow" not in JAVA
    assert "WindowManager.setWindow(getFrame())" in JAVA              # :953


def test_the_window_becomes_the_front_window_without_joining_a_list(panels, app):
    """`windowActivated`'s one statement (`:952-954`), which is the whole registration.

    `setWindow` is a field write (`WindowManager.java:435-441`), so a window can be *the
    front one* and be in no list at all — which is the shape the empty cell is made of.
    """
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert WindowManager.front_window is None
    panel.window_activated()
    assert WindowManager.front_window is panel
    assert WindowManager.get_non_image_titles() == ()


def test_the_trees_top_level_is_the_menu_bar_and_the_root_is_the_title(panels):
    """`setRootVisible(false)` (`:722`) — the root is the title and the bar is the top level."""
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    top = [panel.tree.topLevelItem(i).text(0)
           for i in range(panel.tree.topLevelItemCount())]
    assert top == [menu.label for menu in menus.menu_bar().menus]
    assert top[:3] == ["File", "Edit", "Image"]
    assert panel.windowTitle() == control_panel.ROOT_LABEL
    assert control_panel.ROOT_LABEL not in top
    # One node per menu item that is not a separator, which is `:126`'s one test.
    bar_plugins = [m for m in menus.menu_bar().menus if m.label == "Plugins"][0]
    item = [panel.tree.topLevelItem(i)
            for i in range(panel.tree.topLevelItemCount())
            if panel.tree.topLevelItem(i).text(0) == "Plugins"][0]
    assert item.childCount() == len([i for i in bar_plugins.items if not i.separator])
    # And a separator really is dropped, on whichever menu this bar has one in.
    with_separator = [m for m in menus.menu_bar().menus
                      if any(i.separator for i in m.items)][0]
    node = [panel.tree.topLevelItem(i)
            for i in range(panel.tree.topLevelItemCount())
            if panel.tree.topLevelItem(i).text(0) == with_separator.label][0]
    assert node.childCount() < len(with_separator.items)          # :126


def test_the_window_is_a_tree_under_a_one_item_menu_bar(panels):
    """`addMenu` (`:745-767`) puts a bare `JMenuItem` on the bar, and which one says what
    kind of panel it is: `Help` on the main one, `Show Parent` on a child."""
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert isinstance(panel.tree, QTreeWidget)
    assert isinstance(panel.menu_bar, QMenuBar)
    assert [a.text() for a in panel.menu_bar.actions()] == ["Help"]
    assert panel.is_main_panel is True
    child = cp.new_panel(panel.root.children[0])
    assert child.is_main_panel is False
    assert [a.text() for a in child.menu_bar.actions()] == ["Show Parent"]


# ---------------------------------------------------------------------------
# Which arm of `load` runs, and the preference that decides it
# ---------------------------------------------------------------------------

def test_the_teams_file_restores_a_panel_so_the_statement_the_refusal_named_never_runs(panels):
    """`:79` builds the panel and `:80-81` does not run — on the install that measured it.

    The geometry is the file's, through `restoreGeometry` (`:506-522`), and the width is the
    one number about this window that is measured twice: `136` here and `136` in the cell
    `tests/test_simple_commands.py:1452` reads off `Open as Panel`.
    """
    _load_fixture()
    assert prefs.file_value(".Control_Panel.@Main") == "1212 247 136 402"
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert cp.visible_panels == ["Control_Panel.@Main", "Control_Panel"], (
        "the first is the file's key and the second is registerPanel's, and they differ: "
        "that is why saveProperties' loop skips an entry")
    assert list(cp.panels) == ["Control_Panel"]
    assert panel.bounds() == GEOMETRY
    assert panel.default_location == (1212, 247)
    assert GEOMETRY[2] == 136


def test_with_no_preference_the_window_is_packed_and_centred_instead(panels):
    """`:80-81`, the arm the refusal named — reachable, and this is what reaches it.

    `prefs.reset()` leaves no file at all, so `loadProperties` finds nothing,
    `restoreVisiblePanels` builds nothing and `panels` is empty at `:80`.
    """
    prefs.reset()
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert cp.visible_panels == ["Control_Panel"], "registerPanel's, and nothing else"
    assert panel.bounds() != GEOMETRY
    assert panel.x() != 0, "`if (pFrame.getLocation().x==0) GUI.center(pFrame)`, :736-737"


def test_the_guard_is_reachable_and_an_empty_bar_opens_nothing(panels):
    """`root==null || getChildCount()==0` (`:77`) — a bar nobody filled."""
    assert control_panel.root_from_menus(menus.MenuBar()) == ("Control Panel", [])
    empty = control_panel.node_tree(("Control Panel", []))
    assert empty.child_count == 0
    assert empty.is_leaf is True


def test_two_clicks_leave_two_windows_because_the_registry_is_the_instances(panels):
    """`docs/wayfinder/window-census.order.tsv:7-8`, reproduced.

    `panels` is a field (`:33`) and `IJ.runPlugIn` builds a `ControlPanel` per click, so the
    second click restores from the preference again and opens a second window with the same
    title. `tests/test_window_census.py:112` asserts the reference; this asserts the port.
    """
    _load_fixture()
    executer._register_command_modules()
    executer.run(LABEL)
    executer.run(LABEL)
    assert len(panels) == 2
    assert [p.get_title() for p in panels] == ["Control Panel", "Control Panel"]
    assert panels[0] is not panels[1]
    row = next(r for r in wc.read("order")
               if r["label"] == LABEL and r["pass"] == "2")
    assert row["after"].count("javax.swing.JFrame[Control Panel]") == 2


# ---------------------------------------------------------------------------
# The click actions the panel offers
# ---------------------------------------------------------------------------

def test_a_double_click_on_a_leaf_fires_the_rows_own_command(panels, monkeypatch):
    """toAction (`:1044-1053`) — the node's name, through `treeCommands`, to `IJ.doCommand`.

    `executer.do_command` is the threaded entry point a menu click takes (ADR 0009), and it
    is stubbed here rather than driven: the leaf under test is a real menu row and running it
    would be the test opening somebody else's window.
    """
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    fired = []
    monkeypatch.setattr("pyfiji.ui.control_panel.executer.do_command",
                        lambda cmd: fired.append(cmd))
    image = [c for c in panel.root.children if c.name == "Image"][0]
    leaf = [c for c in image.children if c.is_leaf][0]
    panel.tree.setCurrentItem(panel._items[id(leaf)])
    panel.to_action()
    assert fired == [leaf.name]
    # A branch fires nothing: `if (nde.getChildCount()>0) return` (:1047).
    fired.clear()
    panel.tree.setCurrentItem(panel._items[id(image)])
    panel.to_action()
    assert fired == []
    assert cp.command_for(image) is None


def test_the_reload_plugins_remap_is_the_one_special_case_and_it_is_dead_here(panels):
    """`:130-133` and `:926-934` — one label, two spellings, and no row on this install."""
    cp = control_panel.ControlPanel()
    _panel(cp, panels)
    assert cp.tree_commands == {}, (
        "the running Fiji has no Reload Plugins row; command-inventory.tsv has none")
    cp.tree_commands = {control_panel.RELOAD_PLUGINS_LABEL:
                        control_panel.RELOAD_PLUGINS_ACTION}
    leaf = control_panel.Node(control_panel.RELOAD_PLUGINS_LABEL)
    assert cp.command_for(leaf) == control_panel.RELOAD_PLUGINS_ACTION
    assert cp.command_for(control_panel.Node("8-bit")) == "8-bit"


def test_a_branch_torn_off_becomes_its_own_panel_and_the_branch_folds(panels):
    """tearOff (`:1014-1041`) — the drag gesture's one statement, and its registry key."""
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    plugins = [c for c in panel.root.children if c.name == "Plugins"][0]
    panel.tree.setCurrentItem(panel._items[id(plugins)])
    panel._items[id(plugins)].setExpanded(True)
    child = panel.tear_off()
    assert child is not None and child.get_title() == "Plugins"
    assert cp.has_panel_for_node(plugins) is True
    assert sorted(cp.panels) == ["Control_Panel", "Control_Panel.Plugins"]
    assert panel._items[id(plugins)].isExpanded() is False      # :1034
    # A leaf cannot be torn off, and neither can an empty submenu: both are `isLeaf()`.
    leaf = [c for c in plugins.children if c.is_leaf][0]
    panel.tree.setCurrentItem(panel._items[id(leaf)])
    assert panel.tear_off() is None                             # :1019


def test_show_parent_re_opens_the_panel_above_and_the_discarded_shell_cannot_be_told(panels):
    """`actionPerformed`'s *Show Parent* arm (`:917-925`), the one reader of `newPanel`'s return.

    In ij1 that return is a `TreePanel` whose fields are all null — `:695-697` builds a
    second object and hands back `this` — and the two statements `setVisible` would run are
    both guarded by a field the shell has not got (`:1056`, `:1076`). So the window the user
    sees is the one the discarded constructor registered. This port returns the panel it
    built; the assertion is that the *state* is the same either way.
    """
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    plugins = [c for c in panel.root.children if c.name == "Plugins"][0]
    panel.tree.setCurrentItem(panel._items[id(plugins)])
    child = panel.tear_off()
    before = (sorted(cp.panels), sorted(cp.visible_panels))
    child.action_performed("Show Parent")
    assert (sorted(cp.panels), sorted(cp.visible_panels)) == before, (
        "the parent panel is already registered and showing, so Show Parent is a no-op "
        "on this path — which is what makes the shell undetectable")
    assert "new TreePanel(root,pcp,isMainPanel,null);" in JAVA, (
        "ij1's three-argument constructor builds an object and returns another; if this "
        "line ever becomes `this(...)` the paragraph above is wrong")


def test_help_is_a_message_and_the_text_is_ij1s(panels, capsys):
    """showHelp (`:555-569`) — `IJ.showMessage`, whose headless arm prints."""
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    panel.action_performed("Help")
    printed = capsys.readouterr().out
    assert "hierarchical tree structure" in printed
    assert control_panel.HELP_MESSAGE.split("\n")[0] in JAVA
    assert "tear-off" in control_panel.HELP_MESSAGE


def test_expanding_a_branch_records_it_and_closes_the_panel_that_duplicates_it(panels):
    """treeExpanded (`:973-989`) — and the key it builds is the torn-off panel's own."""
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    plugins = [c for c in panel.root.children if c.name == "Plugins"][0]
    panel._items[id(plugins)].setExpanded(True)
    assert cp.has_expanded_state_property("[Control Panel, Plugins]") is True
    panel._items[id(plugins)].setExpanded(False)                # :963-971
    assert cp.has_expanded_state_property("[Control Panel, Plugins]") is False
    # With a panel open for the same branch, expanding closes it (:983-987).
    panel.tree.setCurrentItem(panel._items[id(plugins)])
    child = panel.tear_off()
    assert child.isVisible() is False
    assert cp.has_panel_showing_property("[Control Panel, Plugins]") is True
    panel._items[id(plugins)].setExpanded(True)
    assert cp.has_panel_showing_property("[Control Panel, Plugins]") is False, (
        "the duplicate panel was closed, which is what unsets the property")


# ---------------------------------------------------------------------------
# The write half: computed, returned, and never written
# ---------------------------------------------------------------------------

def test_the_geometry_a_close_writes_goes_into_the_table_and_never_into_ij1s_file(panels):
    """`recordGeometry` (`:489-504`) and `saveProperties` (`:420-433`), write included.

    **It read *up to the write* until [#649](https://github.com/aseeber/PyFiji/issues/649)**,
    because ADR 0011 ruled `Prefs.set` out and the returned pair was the only form a test
    could grade. [ADR 0022](../docs/adr/0022-what-pyfiji-writes.md) gives the write a file,
    so both ends are asserted now — and the return is *still* the oracle for the value,
    because a value read back out of the table the method just wrote cannot tell a correct
    write from a wrong key written twice.

    `IJ_Prefs.txt` is untouched, which is the half of ADR 0011 that did not move: the
    fixture's bytes are compared before and after, and `prefs.save` would refuse that
    destination by name anyway (`tests/test_prefs.py`).
    """
    _load_fixture()
    before = io.open(FIXTURE, encoding="utf-8").read()
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert cp.record_geometry(panel) == ("Control_Panel.@Main", "1212 247 136 402")
    panel.set_bounds(51, 22, 136, 426)
    assert cp.record_geometry(panel) == ("Control_Panel.@Main", "51 22 136 426"), (
        "the value Open as Panel's committed cell records, which is the measurement "
        "tests/test_simple_commands.py reads")
    assert cp.save_properties() == [("Control_Panel.@Main", "51 22 136 426")], (
        "visiblePanels holds Control_Panel.@Main, which panels is not keyed by, so the "
        "entry that records is registerPanel's")
    assert prefs.file_value(".Control_Panel.@Main") == "51 22 136 426", (
        "the table ij1 mutates, which Prefs.savePreferences copies out at quit")
    assert io.open(FIXTURE, encoding="utf-8").read() == before, (
        "ADR 0011 section 1 is untouched: IJ_Prefs.txt is still read-only")


def test_closing_a_panel_unsets_the_showing_property_and_writes_nothing(panels):
    """close (`:1083-1086`) — the half of `windowClosing` that is not a preference write."""
    _load_fixture()
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert cp.has_panel_showing_property(panel.root_path()) is True
    panel.close()
    assert cp.has_panel_showing_property(panel.root_path()) is False
    assert prefs.file_value(".Control_Panel.@Main") == "1212 247 136 402"


# ---------------------------------------------------------------------------
# The helpers, which are what make a preference key out of a tree path
# ---------------------------------------------------------------------------

def test_a_tree_path_is_a_preference_key_and_the_comma_space_is_load_bearing():
    """`TreePath.toString` (`TreePath.java:348-359`) feeding `pStr2Key` (`:575-591`)."""
    root = control_panel.node_tree(
        ("Control Panel", [("Plugins", [("Utilities", None)])]))
    utilities = root.children[0].children[0]
    assert utilities.tree_path() == "[Control Panel, Plugins, Utilities]"
    assert control_panel.p_str_to_key(utilities.tree_path()) == \
        "Control_Panel.Plugins.Utilities"
    assert utilities.path() == (root, root.children[0], utilities)
    assert [n.name for n in root.breadth_first()] == \
        ["Control Panel", "Plugins", "Utilities"]


def test_the_round_trip_is_lossy_on_exactly_the_rows_169_is_about():
    """`key2pStr` (`:593-605`) replaces every underscore, including a label's own."""
    assert control_panel.key_to_p_str("Control_Panel.@Main") == "[Control Panel, @Main]"
    assert control_panel.key_to_p_str(
        control_panel.p_str_to_key("[Control Panel, Plasma_Cloud.js]")) != \
        "[Control Panel, Plasma_Cloud.js]", (
        "an action command with an underscore does not survive, which is ij1's :603")
    assert control_panel.MAIN_PANEL_KEY == "Control_Panel.@Main"
    assert control_panel.ROOT_KEY == control_panel.p_str_to_key(
        "[" + control_panel.ROOT_LABEL + "]")


def test_s2ints_is_integer_parse_int_and_not_pythons():
    """`s2ints` (`:611-621`) — three separators, `None` twice, and ASCII digits only."""
    assert control_panel.s2ints("1212 247 136 402") == [1212, 247, 136, 402]
    assert control_panel.s2ints("51, 22,\t136 426") == [51, 22, 136, 426]
    assert control_panel.s2ints("") is None                      # :613-614
    assert control_panel.s2ints("1 2 x") is None                 # :618
    assert control_panel.s2ints("1_2") is None, "Integer.parseInt throws; int() would not"
    assert control_panel.s2ints("-5 +6") == [-5, 6]


def test_an_unparseable_geometry_falls_back_and_a_missing_key_does_not(panels, tmp_path):
    """`restoreGeometry`'s three outcomes (`:512-521`), and the fallback is inside the guard."""
    written = tmp_path / "IJ_Prefs.txt"
    written.write_text(".Control_Panel.@Main=nonsense\n", encoding="utf-8")
    prefs.load(written)
    cp = control_panel.ControlPanel()
    panel = _panel(cp, panels)
    assert panel.bounds()[2:] != (136, 402), "a value that will not parse sets no bounds"
