"""TRANSCRIPTION — ij/plugin/ControlPanel.java, `Plugins > Utilities > Control Panel...`.

1092 lines, one row, and **4 of `load()`'s 7 statements are transcribed here** because
PyFiji has everything they read: the command table, the plugins array and the menu bar. The
fifth is where it stops.

    :74  commands = Menus.getCommands()          menus.get_commands()      built
    :75  pluginsArray = Menus.getPlugins()       menus.get_plugins()       built
    :76  root = doRootFromMenus()                the walk below            built
    :77  if (root==null || childCount==0) return the guard below           built
    :78  loadProperties()                        Prefs.getControlPanelProperties
    :79  restoreVisiblePanels()                  the window's persistence
    :80-81  if (panels.isEmpty()) newPanel(root) a javax.swing.JFrame      ← the mechanism

**BOTH FIGURES IN THAT SENTENCE WERE WRONG AND THE TABLE UNDER IT WAS MISSING A ROW**, found
by [#615](https://github.com/aseeber/PyFiji/issues/615) while accounting for this label.
It read *"three of `load()`'s six statements"* over a table that listed **four** `built`
rows, and `load()` has **seven** statements: `:79`'s `restoreVisiblePanels()` was in this
module's own *WHAT IS NOT TRANSCRIBED* section and in no line of the ledger above it. So one
sentence was wrong about its own table, the table was wrong about `load`, and the two errors
pointed in opposite directions — which is why neither looked like a slip.

`tests/test_utilities_rows.py:550` has said *"`load`'s four transcribed statements run, and
the fifth refuses"* throughout, and that is the oracle: the pin was right and the prose was
not, for the 252 tickets since #363 wrote it. Spelled in digits here and recorded as a hand
count against that test, because `tools/prose_pins.py` resolves a symbol only when it is a
module-level `UPPER_CASE = <int literal>` and there is no such pin for *a count of ij1's
statements*. [#607](https://github.com/aseeber/PyFiji/issues/607)'s own issue body repeated
the *three* and the figure has never been read by anything.

So [#321](https://github.com/aseeber/PyFiji/issues/321) files the row under **a non-image
top-level window** — whose declared pattern in `tools/command_survey.py` already spells
`ControlPanel` by name, from before any row reached it — and adds no vocabulary.

WHY THIS ROW'S CELL IS EMPTY, WHICH IS THE ONE THE GENERATED TICKET FLAGGED
===========================================================================
`command-effects.tsv:389` is the only cell in this submenu that **moved nothing on either
specimen**: `after` and `obs` are both `-`, at 56 ms and 59 ms. #321's body called that *"the
one column saying this ticket may be cheaper than its row count suggests -- but it is a
reading of the harness's arm, not a proof the row does nothing. Read the cell."*

Read: the row opens a window and the instrument cannot see it. `wins` is
`WindowManager.getNonImageTitles()` (`tools/command_effects.js:1518`), which is `nonImageList`
— the list `WindowManager.addWindow` fills. **`ControlPanel` never calls `addWindow`.** Its
only `WindowManager` call in 1092 lines is `setWindow(getFrame())` at `:953`, from
`windowActivated`, and `WindowManager.setWindow` assigns `frontWindow`/`frontFrame` and
touches no list (`WindowManager.java:436-450`). Its preferences are written by
`saveProperties` from `windowClosing` (`:947-948`), which the sweep's dismissal does not
reach either.

**So the empty cell is a property of the window's registration, not of the click**, and this
row is the counter-example to reading `--pane tier`'s `silent` predicate as *does nothing*.
`docs/wayfinder/utilities-rows.md` §3 has the three cells that measure it, this one beside
`Commands...`' and `Monitor Memory...`'.

A JAVADOC THAT DESCRIBES A FILTER ITS METHOD DOES NOT APPLY
===========================================================
`recurseSubMenu`'s javadoc (`:102-114`) says leaf nodes *"will only be added if there are any
commands associated with them, i.e. their labels correspond to keys in the hashtable returned
by `ij.Menus.getCommands()`"*. **The body has no such test** (`:115-137`): every item that is
not `"-"` becomes a leaf, and `commands` is read at `:74` and used by the *other* tree
builder, `populateNode`. Transcribed as the body, with the javadoc named — the same shape
`ij1/binner.py` found in `ImagePlus.setProcessor2` and `analyzer.py` in `hIstogram()`, and a
reason to read the method rather than the comment above it.

**And two of this class's fields are never assigned, which is what decides the root's name.**
`argLength` (`:50`) and `defaultArg` (`:36`) are declared and written nowhere in 1092 lines —
so `argLength` is Java's `int` default for ever, `:91`'s `if(argLength==0)` is always true, and
`"ImageJ Menus"` at `:90` is dead the statement after it is written. `run(String arg)` is what
makes that certain: it calls `load()` and **drops its argument** (`:64-66`), so no caller can
reach the other name either. The transcription below therefore takes no argument at all, and
`ROOT_LABEL_WITH_ARGUMENT` is recorded as unreachable rather than as an arm.

**And the tree is keyed on the action command, not the label** (`:120`,
`mItem.getActionCommand()`), which is [#169](https://github.com/aseeber/PyFiji/issues/169)'s
finding reaching a second reader: the 85 `Help > Examples` rows carry a *filename* there, so
this panel's tree spells them `Plasma_Cloud.js` where the menu bar spells them
`Plasma Cloud`. `command_survey.sends` is the same derivation, computed where it is read.

WHAT IS NOT TRANSCRIBED
=======================
* `loadProperties` (`:400-419`) — `Prefs.getControlPanelProperties()`, and every
  `.Control_Panel.`-prefixed key in it. `ij1/prefs.py` has no such accessor and no
  `Properties` object to enumerate, so this is the statement the refusal stands in front of;
  it is *above* the window in `load`'s order and below it in cost, which is why the sentence
  names the window.
* `restoreVisiblePanels` (`:478-487`), `newPanel` in all three overloads (`:306-330`),
  `saveProperties` (`:420-435`), `recordGeometry` (`:490-505`) — the window and its
  persistence.
* `populateNode` (`:148-...`) and `buildTreePath` — the **second** tree builder, which
  `doRootFromMenus`' own javadoc says it *"bypasses"* (`:110-111`). It sorts the command
  table's keys with `ij.util.StringSorter.sort` and builds paths from them; the table is what
  `load` reads at `:74` and PyFiji has it, so what is absent here is the path builder.
  **The sorter is not, as of [#334](https://github.com/aseeber/PyFiji/issues/334)** —
  `folder_opener.sort` is `StringSorter.sort`, built for `File > Open Next`, which is the
  third of that class's methods to land in this port and the first with a caller. Nothing in
  the row's measured arm reaches either half.
* `TreePanel` (`:643-1092`), which is two thirds of the file: a `JTree`, a `JFrame`, a
  `MouseListener` and the double-click rule. It is the window.
"""
from __future__ import annotations

from pyfiji.ij1 import menus as menus_module
from pyfiji.ij1.shortfall import NotTranscribed

#: `:130-133` — the one label `recurseSubMenu` treats specially, and what it maps it to.
#: The leaf is added under its own name and `treeCommands` gets a **different** action for it,
#: *"to avoid clashes with the action fired from ImageJ Plugins->Utilties->Reload Plugins menu
#: item"* (`:106-109`, ij1's typo). So the panel's copy of that row runs a different command
#: from the menu's, and it is the only row this walk treats specially — `treeCommands` has no
#: other writer in the file.
RELOAD_PLUGINS_LABEL = "Reload Plugins"
RELOAD_PLUGINS_ACTION = "Reload Plugins From Panel"

#: `:90-91` — the root node's name, and the name it never keeps. `doRootFromMenus` constructs
#: the node as `"ImageJ Menus"` and overwrites it with `"Control Panel"` on the next statement
#: whenever `argLength==0`, which is **always**: nothing in the class assigns `argLength`. Both
#: are declared because the dead one is a reading — a later reader finding only `ROOT_LABEL`
#: would have to go and check whether the other arm exists.
ROOT_LABEL_WITH_ARGUMENT = "ImageJ Menus"
ROOT_LABEL = "Control Panel"

#: The mechanism this row waits on. One sentence naming one mechanism,
#: `profiler.NOT_TRANSCRIBED`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ControlPanel's TreePanel, a javax.swing.JFrame with a "
    "JTree in it that load() reaches at :80-81 through newPanel(root) — and it is a window "
    "WindowManager never hears about, which is why this row's cell in command-effects.tsv is "
    "empty: its only WindowManager call is setWindow(getFrame()) at :953, and setWindow fills "
    "no list")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def _sends(item):
    """`MenuItem.getActionCommand()` — the action command, or the label when none was set.

    AWT's contract, and `command_survey.sends` is the same derivation for the same reason:
    `setActionCommand` has one caller in ij1 (`Menus.addExample`, `:406-411`) so all but 85
    rows fall back to the label, and PyFiji's `menus.MenuItem` stores `None` where AWT stores
    the label. Computed where it is read rather than stored, which is #169's ruling.
    """
    return item.action_command if item.action_command is not None else item.label


def recurse_sub_menu(menu):
    """recurseSubMenu, ControlPanel.java:115-137 — one menu's children as a tree.

        int items = menu.getItemCount();
        if (items==0) return;
        for (...) {
            String label = mItem.getActionCommand();
            if (mItem instanceof Menu) { subNode = new ...(label); recurse(...); node.add(subNode); }
            else if (mItem instanceof MenuItem) { if (!label.equals("-")) node.add(new ...(label)); }
        }

    Returns a list of `(name, children)` pairs — `children` is a list for a submenu and
    `None` for a leaf — instead of `DefaultMutableTreeNode`s, because the nodes are Swing's
    and the *shape* is ij1's. A tuple tree is what makes the walk assertable with no toolkit,
    which is `profiler.plot_defaults_dialog`'s seam.

    **A separator inside a submenu is dropped and a submenu named `"-"` is not**: the
    `equals("-")` test is only on the leaf arm (`:126`), and ij1's tree has no such submenu,
    so the asymmetry is unobservable and transcribed anyway.

    **An empty submenu still becomes a node.** `:117`'s `if (items==0) return` returns from
    the *recursion*, after `:122` has already made the node and before `:124` adds it — so the
    node is added by the caller either way and arrives childless. `Plugins > Shortcuts`'
    siblings make that reachable in a tree an install has grown.

    `treeCommands` (`:129-133`) is the `Reload Plugins` remap and is returned by
    `tree_commands` below rather than accumulated here, so this function stays a pure walk.
    """
    out = []
    if menu.item_count == 0:                                            # :116-117
        return out
    for item in menu.items:                                             # :118-119
        name = _sends(item)                                             # :120
        if isinstance(item, menus_module.Menu):                         # :121
            out.append((name, recurse_sub_menu(item)))                  # :122-124
        elif name != "-":                                               # :126
            out.append((name, None))                                    # :127-128
    return out


def root_from_menus(menu_bar):
    """doRootFromMenus, ControlPanel.java:89-100 — the whole bar as one tree.

        DefaultMutableTreeNode node = new DefaultMutableTreeNode("ImageJ Menus");
        if (argLength==0) node.setUserObject("Control Panel");
        MenuBar menuBar = Menus.getMenuBar();
        for (int i=0; i<menuBar.getMenuCount(); i++) { ... recurseSubMenu(menu, menuNode); ... }

    Returns `(name, children)`, the same pair shape `recurse_sub_menu` yields, so the root is
    a node like any other.

    **The top-level nodes are keyed on `menu.getLabel()` and not on the action command**
    (`:95`), where every level below is keyed on the action command — ij1's inconsistency,
    unobservable because `Menus` sets no action command on a `Menu`, and transcribed as
    written.

    No argument, because `argLength` has no writer — see the module docstring. `:90`'s
    `"ImageJ Menus"` is therefore never the name this returns.
    """
    children = []
    for menu in menu_bar.menus:                                         # :93-98
        children.append((menu.label, recurse_sub_menu(menu)))            # :94-97
    return ROOT_LABEL, children                                         # :90-91, :99


def tree_commands(node):
    """`:128-133`'s `treeCommands`, collected over a built tree.

    `label -> the action the panel fires for it`, and today it has **at most one entry**: the
    `Reload Plugins` remap. A function over the tree rather than an out-parameter of the walk,
    because ij1's is a field the recursion writes and a returned dictionary is the same datum
    without the shared state.

    Absent from ij1's tree on the team's install, which is worth stating: `Reload Plugins` is
    `Plugins > Utilities`' row in ij1's own props (`utilities` in the 1.48-era file) and the
    running Fiji has no such row — `docs/wayfinder/command-inventory.tsv` has no
    `Reload Plugins` at all. So the one special case in this walk is dead on this install and
    is transcribed because the *walk* is what is being reproduced.
    """
    found = {}

    def walk(children):
        for name, kids in children:
            if kids is None and name == RELOAD_PLUGINS_LABEL:            # :130
                found[name] = RELOAD_PLUGINS_ACTION                      # :132
            elif kids is not None:
                walk(kids)

    walk(node[1])
    return found


class ControlPanel:
    """ControlPanel, ControlPanel.java:25-1092. `PlugIn`, one row, and `run` is one call.

    The constructor (`:56-59`) is two commented-out lines, so there is no state to hold:
    `requireDoubleClick` and `Java2.setSystemLookAndFeel()` are both disabled in ij1 itself.
    """

    def run(self, arg):
        """run(String), ControlPanel.java:64-66 — `load()`, and the argument is dropped.

        Dropped in ij1 too, which is the module docstring's point about `argLength`: this
        method is the reason no caller can reach the tree's other root name.
        """
        self.load()                                                      # :65

    def load(self):
        """load, ControlPanel.java:73-82 — four statements, then the window.

        `Menus.getPlugins()` (`:75`) is read into a field nothing in the measured arm uses —
        `pluginsArray` has one reader, `populateNode`'s sibling tree builder — and is called
        here anyway because ij1 calls it and because it is what a `plugins` scan costs on a
        click.

        The `root==null || getChildCount()==0` guard (`:77`) is reproducible and reachable:
        `root_from_menus` returns an empty child list for a bar with no menus, which is what
        `menus.MenuBar()` is before `add_menu_bar` runs.
        """
        menus_module.get_commands()                                      # :74
        menus_module.get_plugins()                                       # :75
        root = root_from_menus(menus_module.menu_bar())                  # :76
        if not root[1]:                                                  # :77
            return
        _refuse()                                                        # :78-81


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, on **two** paths — `Plugins > Utilities` and the image
#: popup (`command-effects.tsv:389`'s `paths` column). `MENU_GAPS` is keyed on the label, so
#: one gap answers both.
MENU_GAPS = {
    "Control Panel...": NOT_TRANSCRIBED_SENTENCE,      # IJ_Props.txt utilities01
}
