"""TRANSCRIPTION — ij/plugin/ControlPanel.java, `Plugins > Utilities > Control Panel...`.

1092 lines, one row, and **all 7 of `load()`'s statements run** as of
[#631](https://github.com/aseeber/PyFiji/issues/631), which built the window the last three
stop in: `ui/control_panel.TreePanel`, a Qt window holding a tree.

    :74  commands = Menus.getCommands()          menus.get_commands()      built
    :75  pluginsArray = Menus.getPlugins()       menus.get_plugins()       built
    :76  root = doRootFromMenus()                the walk below            built
    :77  if (root==null || childCount==0) return the guard below           built
    :78  loadProperties()                        prefs.get_control_panel_properties  built
    :79  restoreVisiblePanels()                  restore_visible_panels    built
    :80-81  if (panels.isEmpty()) newPanel(root) open_tree_panel           built

**THE ROW IS A RESTORE AND NOT A FIRST OPEN ON THE INSTALL THAT MEASURED IT, AND NOTHING
HAD READ THE KEY THAT SAYS SO.** `docs/wayfinder/ij-prefs-fixture.txt:7` is
`.Control_Panel.@Main=1212 247 136 402`, so on the team's machine `loadProperties` finds one
key, `visiblePanels` comes back holding one path, and `:80-81`'s `newPanel(root)` — the
statement this module's refusal named for 310 tickets, and the one every sentence about this
row pointed at — **does not run at all**: `restoreVisiblePanels` has already built the panel
through `newPanel(String)` and `panels` is no longer empty. Both arms are reachable and both
are tested; which one a click takes is decided by a preference this port reads and never
writes.

**AND THE WIDTH IN THAT KEY IS MEASURED TWICE, FROM TWO SESSIONS, AND AGREES.**
`tests/test_simple_commands.py:1452` reads `Open as Panel`'s committed cell as leaving
`Control_Panel.@Main` at `51 22 136 426` where `SimpleCommands.java:189` had just written
`51 22 92 426` — the window opened, resized itself and wrote the value back. The fixture's
own key, from a different session at a different origin and height, is **136** wide too. So
the one number ij1's own source cannot produce is the one two independent records agree on,
and `restore_geometry` is what consumes it.

**`newPanel(DefaultMutableTreeNode)` BUILDS A WINDOW AND RETURNS A DIFFERENT OBJECT.**
`TreePanel`'s three-argument constructor (`:695-697`) is `new TreePanel(root,pcp,isMainPanel,
null);` and **not** `this(root,pcp,isMainPanel,null)` — so it builds, registers and shows a
second `TreePanel` and hands back a `this` whose every field is still null. Nothing notices,
measured against all four readers of that return: `load:81` discards it,
`restoreVisiblePanels:484` assigns it to a local nothing reads, `tearOff:1031-1033` assigns
`p` and never reads it on that arm, and `actionPerformed`'s *Show Parent* (`:921-922`) does
read it — `panel.setVisible()` — where both statements of `setVisible` are guarded by
`pFrame!=null` and `pcp!=null`, the two fields the shell has not got. So the shell is inert
on the one path that touches it. **`new_panel` here returns the panel it built**, because
Python has no way to construct a half-object and no reader could tell: the divergence is
declared in `new_panel` and asserted in `tests/test_control_panel.py`.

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
* ~~**The write half of the persistence**~~ — **paid by
  [#649](https://github.com/aseeber/PyFiji/issues/649)**, and it was the last thing between
  `Help > Examples > Open as Panel` and its cell. `saveProperties` (`:420-433`),
  `clearProperties` (`:435-442`) and `recordGeometry` (`:489-504`) each end in
  `Prefs.set(String,String)` or in a removal from the same table, and each had been
  transcribed **up to** the write because ADR 0011 said there was nowhere for one to go.
  [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) gives PyFiji its own file, so
  all three now write — through `prefs.set_string`, into the same `ijPrefs` table ij1
  mutates, and out at quit into `PyFiji_Prefs.txt` rather than into `IJ_Prefs.txt`.
  **The returns are kept**, which is not redundancy: `record_geometry` answering
  `("Control_Panel.@Main", "1212 247 136 402")` is what `tests/test_control_panel.py` has
  graded since #321, and a value a test reads out of the table it just wrote is a weaker
  oracle than one the method hands back. Both arms that reach them —
  `windowClosing:945-950` and the `componentMoved` adapter `:772-781` — are wired in
  `ui/control_panel.py` now, and the second of those is what makes this row's cell
  reproduce: `:189` writes a width of **92** and the recorded value is **136**, because the
  frame came back off Win32's minimum tracking width.
* `populateNode` (`:148-...`) and `buildTreePath` — the **second** tree builder, which
  `doRootFromMenus`' own javadoc says it *"bypasses"* (`:110-111`). It sorts the command
  table's keys with `ij.util.StringSorter.sort` and builds paths from them; the table is what
  `load` reads at `:74` and PyFiji has it, so what is absent here is the path builder.
  **The sorter is not, as of [#334](https://github.com/aseeber/PyFiji/issues/334)** —
  `folder_opener.sort` is `StringSorter.sort`, built for `File > Open Next`, which is the
  third of that class's methods to land in this port and the first with a caller. Nothing in
  the row's measured arm reaches either half.
* Of `TreePanel` (`:643-1092`), which is two thirds of the file: `restoreExpandedNodes`
  (`:854-892`) — it reads the two property vectors this module fills and the vectors are only
  ever filled from the file, so on every install but one it walks the tree to do nothing —
  and the `upIcon` (`:665-693`), a 16×16 `MemoryImageSource` over a 15-entry
  `IndexColorModel` that `addMenu:761` hangs on the *Show Parent* item. Both are named in
  `ui/control_panel.py` beside the statement that would reach them.
"""
from __future__ import annotations

from collections import deque

from pyfiji.ij1 import menus as menus_module
from pyfiji.ij1 import prefs
from pyfiji.ij1.ij import IJ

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

#: `Prefs.KEY_PREFIX` (`Prefs.java:41`) — the dot `Prefs.get`/`Prefs.set` put in front of
#: every key of the dotted namespace, and the one `loadProperties:409` cuts off again.
#: **An alias since [#649](https://github.com/aseeber/PyFiji/issues/649)**, which gave
#: `prefs.set_string` a reason to need the same constant: a second literal `"."` would be
#: two spellings of one of ij1's own fields.
KEY_PREFIX = prefs.KEY_PREFIX

#: `:408` — the prefix `loadProperties` and `clearProperties` filter on, dot included. The
#: javadoc at `:385-387` says why it is a prefix at all: *"to facilitate the integration of
#: these properties with ImageJ's properties database"*.
PREFIX = KEY_PREFIX + "Control_Panel."

#: `p_str_to_key(ROOT_LABEL)` — the key `registerPanel` files the main panel under, and
#: **not** the key its geometry is written to. `:499` and `:509` rewrite exactly this one
#: into `MAIN_PANEL_KEY` so that the main panel's geometry does not collide with a child
#: panel's; `:324` undoes it. The two spellings of one panel are what makes
#: `save_properties`' loop skip an entry — see its docstring.
ROOT_KEY = "Control_Panel"
MAIN_PANEL_KEY = "Control_Panel.@Main"

#: `:556` and `:557-568` — `showHelp`'s title and its text, with ij1's `" \n"` paragraph
#: breaks (a space on the blank line, as `IJ.showMessage` elsewhere in this port records) and
#: its five-space indents.
HELP_TITLE = "About Control Panel..."
HELP_MESSAGE = (
    "This plugin displays a panel with ImageJ commands in a hierarchical tree structure.\n"
    " \n"
    "Usage:\n"
    " \n"
    "     Click on a leaf node to launch the corresponding ImageJ command (or plugin)\n"
    "     (double-click on X Window Systems)\n"
    " \n"
    "     Double-click on a tree branch node (folder) to expand or collapse it\n"
    " \n"
    "     Click and drag on a tree branch node (folder) to display its descendants,\n"
    "     in a separate (child) panel (\"tear-off\" mock-up)\n"
    " \n"
    "     In a child panel, use the \"Show Parent\" menu item to re-open the parent panel\n"
    "     if it was accidentally closed\n"
    " \n"
    "Author: Cezar M. Tigaret (c.tigaret@ucl.ac.uk)\n"
    "This code is in the public domain.")

#: ~~`NOT_TRANSCRIBED_SENTENCE`~~ and ~~`_refuse`~~ — **retired by
#: [#631](https://github.com/aseeber/PyFiji/issues/631)**, which built the window. They read
#: *"a non-image top-level window for ControlPanel's TreePanel, a javax.swing.JFrame with a
#: JTree in it that load() reaches at :80-81 through newPanel(root) — and it is a window
#: WindowManager never hears about, which is why this row's cell in command-effects.tsv is
#: empty: its only WindowManager call is setWindow(getFrame()) at :953, and setWindow fills no
#: list"*. Every clause of that was true and the **second half outlived the first**: the
#: window is here and it still registers nowhere, so `WindowManager.get_non_image_titles()`
#: does not answer with it and the committed cell stays `-` on both specimens. A refusal
#: whose reason survives the payment is worth a tombstone rather than a deletion, because the
#: next reader's question is exactly *why is the cell still empty now that it runs*.
#:
#: `:953`'s `WindowManager.setWindow(getFrame())` is transcribed in
#: `ui/control_panel.TreePanel.window_activated`, so the one `WindowManager` call this class
#: makes is made.

#: The seam the transcription reaches the screen through: `ij1/` may not import Qt
#: ([ADR 0002](../../../docs/adr/0002-gui-toolkit.md)) and `Executer` runs a row on a thread
#: Qt forbids building widgets on ([ADR 0009](../../../docs/adr/0009-command-threading.md)).
#: `text_window.show_listener`'s contract; installed by `ui/main_window.MainWindow.__init__`.
#: The signature is `(node, pcp, is_main_panel, location) -> TreePanel` — ij1's four-argument
#: constructor (`:699-708`) argument for argument, `location` being its `Point` and `None` its
#: `null`.
show_listener = None


def open_tree_panel(node, pcp, is_main_panel, location):
    """`new TreePanel(node, pcp, main, location)`, ControlPanel.java:699-708.

    The `RuntimeError` is `text_window.open_window`'s, word for word in shape: a caller that
    reached a window with no way to open one is a wiring fault in the application, not a
    shortfall in the port, so it is not a `NotTranscribed`.
    """
    if show_listener is None:
        raise RuntimeError(
            "ControlPanel has no way to open a window: "
            "control_panel.show_listener is unset. Install ui/main_window "
            "(the application does) or build a TreePanel directly "
            "(a test does).")
    return show_listener(node, pcp, is_main_panel, location)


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


# ---------------------------------------------------------------------------
# javax.swing.tree — the two classes `ControlPanel` keeps its tree in
# ---------------------------------------------------------------------------

class Node:
    """`javax.swing.tree.DefaultMutableTreeNode`, as much of it as this class uses.

    The pair tree above is the *walk*, asserted with no toolkit and no parent pointers;
    this is what `TreePath`, `getPath()` and `breadthFirstEnumeration()` need, and ij1
    builds it inline in `recurseSubMenu`. Kept apart here because the walk's assertability
    was [#321](https://github.com/aseeber/PyFiji/issues/321)'s seam and
    `node_tree` converts one into the other in six lines.

    **A leaf and an empty submenu are the same thing to every reader**, which is
    `DefaultMutableTreeNode.isLeaf()` (`DefaultMutableTreeNode.java:1086`,
    `getChildCount()==0`, since `allowsChildren` is only consulted when a `DefaultTreeModel`
    is asked to `asksAllowsChildren`). So `children` is a list and never `None`, where the
    pair tree spells a leaf `None`: the distinction exists in the walk and nowhere after it,
    and `tearOff:1019` and `toAction:1047` both read the count. An empty `Plugins > Shortcuts`
    sibling therefore *fires a command named after itself* on a double-click, which is ij1's
    and is transcribed rather than guarded.
    """

    __slots__ = ("name", "children", "parent")

    def __init__(self, name, children=(), parent=None):
        #: `setUserObject`/`toString` (`DefaultMutableTreeNode.java:1240-1245`) — the string
        #: `TreePath.toString` prints and `toAction:1048` fires.
        self.name = name
        self.children = list(children)
        self.parent = parent
        for child in self.children:
            child.parent = self

    @property
    def child_count(self):
        """`getChildCount()`."""
        return len(self.children)

    @property
    def is_leaf(self):
        """`isLeaf()`, `DefaultMutableTreeNode.java:1086` — the count and nothing else."""
        return not self.children

    def path(self):
        """`getPath()`, `DefaultMutableTreeNode.java:601-610` — root first, `self` last."""
        out = []
        node = self
        while node is not None:
            out.append(node)
            node = node.parent
        out.reverse()
        return tuple(out)

    def tree_path(self):
        """`new TreePath(node.getPath()).toString()`, `TreePath.java:348-359`.

        `"[" + ", ".join(components) + "]"`, each component through `String.valueOf`, which
        for a `DefaultMutableTreeNode` is its user object. **The format is load-bearing and
        not decoration**: `pStr2Key` parses exactly this — the brackets, the comma, the
        single space after it — to make a preference key, so a reader who guessed
        `", "` wrong would write `Control_Panel.` keys ij1 could not match. Read off
        `jdk8u322-b06`, the install's own JDK build, under `build/ij1src/`.
        """
        return "[" + ", ".join(node.name for node in self.path()) + "]"

    def breadth_first(self):
        """`breadthFirstEnumeration()`, `DefaultMutableTreeNode.java:796` — `self` first,
        then every child, then every grandchild."""
        queue = deque([self])
        while queue:
            node = queue.popleft()
            yield node
            queue.extend(node.children)

    def __repr__(self):
        return f"Node({self.name!r})"


def node_tree(pair):
    """The pair tree as `Node`s — `(name, children|None)` in, one `Node` out."""
    name, children = pair
    if children is None:
        return Node(name)
    return Node(name, [node_tree(child) for child in children])


# ---------------------------------------------------------------------------
# Helper methods — ControlPanel.java:572-621
# ---------------------------------------------------------------------------

def p_str_to_key(path_string):
    """pStr2Key, ControlPanel.java:575-591 — a `TreePath` string as a preference key.

    ij1's own comment is the specification: *"1. trim away the eclosing brackets 2. replace
    comma-space with dots 3. replace spaces with underscores"* (`:572-574`), and the body
    does the second of those with a `StringTokenizer` and a leading-space test rather than a
    replace. So `"[Control Panel, Plugins, Utilities]"` becomes
    `"Control_Panel.Plugins.Utilities"`, and that — with a dot in front — is the key
    `IJ_Prefs.txt` carries.

    **`StringTokenizer` drops empty tokens where `split` keeps them**, which is why this is
    a comprehension with an `if` and not `path_string.split(",")`: a doubled comma would
    produce an empty element and an extra dot. Unreachable from a menu tree and transcribed
    because the next reader of this function may not be a menu tree.

    `result[:-1]` is `:588`'s `substring(0,length()-1)`, which **throws** on an empty result
    in Java and answers `""` here. The input is always a `TreePath` of at least one
    component, so neither behaviour is reachable; recorded because a silent divergence in an
    unreachable arm is still a divergence.
    """
    keyword = path_string
    if keyword.startswith("["):                                          # :577-578
        keyword = keyword[keyword.index("[") + 1:]
    if keyword.endswith("]"):                                            # :579-580
        keyword = keyword[:keyword.rindex("]")]
    result = ""
    for token in [t for t in keyword.split(",") if t]:                   # :581-584
        if token.startswith(" "):                                        # :585
            token = token[1:]
        result += token + "."                                            # :586
    result = result[:-1]                                                 # :588
    return result.replace(" ", "_")                                      # :589-590


def key_to_p_str(keyword):
    """key2pStr, ControlPanel.java:593-605 — the key back as a `TreePath` string.

    Not quite `p_str_to_key`'s inverse, and ij1 knows: `:594` is a commented-out
    `keyword.replace('_',' ')` and the live `:603` does the same replacement *after* the
    brackets go on, so an underscore in a menu label — `Plasma_Cloud.js`, which the tree is
    full of, because `:120` keys on the action command — comes back as a space. A round trip
    through both functions is therefore lossy on exactly the rows
    [#169](https://github.com/aseeber/PyFiji/issues/169) is about. It is never asked to be
    lossless: the one caller is `newPanel(String)`, which compares the result against
    `TreePath.toString()` of nodes whose names it is matching, and a `Help > Examples` panel
    is only reachable from a preference key no install has.
    """
    result = ""
    for token in [t for t in keyword.split(".") if t]:                   # :595-598
        result += token + ", "                                           # :599
    result = result[:-2]                                                 # :601
    return ("[" + result + "]").replace("_", " ")                        # :602-603


def s2ints(s):
    """s2ints, ControlPanel.java:611-621 — *"Thank you, Wayne!"*, ij1's comment at `:608`.

    `StringTokenizer(s, ", \\t")` splits on **any** of comma, space and tab and drops empty
    tokens, so `"1212 247 136 402"` and `"1212, 247, 136, 402"` are the same four ints.
    `None` for an empty string (`:614`) and `None` for anything that will not parse
    (`:618`), which is ij1's `return null` and is what `restoreGeometry` tests.

    **`Integer.parseInt` is narrower than `int()`**: it accepts a leading `+`/`-` and ASCII
    digits and nothing else, where Python's `int()` also takes surrounding whitespace (the
    tokenizer has removed it), underscores, and non-ASCII digits. A key reading `1_2` would
    parse to 12 here and throw there, so the ASCII test is explicit.
    """
    tokens = [t for t in s.replace("\t", " ").replace(",", " ").split(" ") if t]
    if not tokens:                                                       # :613-614
        return None
    ints = []
    for token in tokens:                                                 # :616-619
        body = token[1:] if token[:1] in "+-" else token
        if not body.isdigit() or not body.isascii():
            return None                                                  # :618
        ints.append(int(token))
    return ints


class ControlPanel:
    """ControlPanel, ControlPanel.java:25-1092. `PlugIn`, one row, and `run` is one call.

    The constructor (`:56-59`) is two commented-out lines, so `requireDoubleClick` and
    `Java2.setSystemLookAndFeel()` are both disabled in ij1 itself — the first of those is
    why a click on a leaf is a *double* click on every platform (`:785-786` tests the count
    whatever the flag says) and the second is why the window is Metal and not the system
    look and feel.

    **The state is the instance's and that is what makes two clicks two windows.**
    `panels`, `visiblePanels` and `expandedNodes` are fields (`:33-35`) and `Executer` builds
    a new `ControlPanel` per click, so a second click finds an empty `panels`, restores from
    the preference again and opens a **second** window with the same title.
    `docs/wayfinder/window-census.order.tsv:7-8` measured exactly that — `allwin` 7 → 8,
    `showing` 4 → 5, and `javax.swing.JFrame[Control Panel]` twice in the second `after` —
    and `tests/test_window_census.py:112` is the assertion over it. A port that made this a
    singleton would be contradicted by a committed reference.
    """

    def __init__(self):
        #: `:33` — `pStr2Key(rootPath)` → panel, the registry `load:80` tests for emptiness.
        self.panels = {}
        #: `:34-35` — the two preference vectors, filled from the file by `load_properties`.
        self.visible_panels = []
        self.expanded_nodes = []
        #: `:38-42`. `savePropsUponClose` has one reader, `TreePanel.setAutoSaveProps`, which
        #: is called by nothing; `closeChildPanelOnExpand` has **none** in 1092 lines;
        #: `requireDoubleClick` is the commented-out constructor's. Declared because a reader
        #: finding only the two that matter would go looking for the rest.
        self.save_props_upon_close = True
        self.properties_changed = True
        self.close_child_panel_on_expand = True
        self.require_double_click = False
        self.quitting = True
        #: `:46-53` — `menuCommands` and `menus`/`allMenus` are the *other* tree builder's
        #: and stay absent with it.
        self.commands = {}
        self.plugins_array = None
        self.tree_commands = {}
        self.root = None

    def run(self, arg):
        """run(String), ControlPanel.java:64-66 — `load()`, and the argument is dropped.

        Dropped in ij1 too, which is the module docstring's point about `argLength`: this
        method is the reason no caller can reach the tree's other root name.
        """
        self.load()                                                      # :65

    def load(self):
        """load, ControlPanel.java:73-82 — seven statements, and the last one often does not run.

        `Menus.getPlugins()` (`:75`) is read into a field nothing in the measured arm uses —
        `pluginsArray` has one reader, `populateNode`'s sibling tree builder — and is called
        here anyway because ij1 calls it and because it is what a `plugins` scan costs on a
        click.

        The `root==null || getChildCount()==0` guard (`:77`) is reproducible and reachable:
        `root_from_menus` returns an empty child list for a bar with no menus, which is what
        `menus.MenuBar()` is before `add_menu_bar` runs.

        **`:80-81` is the arm this install does not take.** With
        `.Control_Panel.@Main` in the file, `:79` has already built the main panel and
        `panels` is not empty — see the module docstring. `synchronized` is ij1's and is not
        reproduced: `IJ.runPlugIn` builds a new `ControlPanel` per click (`:73`'s monitor is
        therefore a different object every time) and every field this method writes is this
        instance's, which is `text.run`'s finding at
        [#623](https://github.com/aseeber/PyFiji/issues/623) in a class where it is benign
        rather than a race.
        """
        self.commands = menus_module.get_commands()                      # :74
        self.plugins_array = menus_module.get_plugins()                  # :75
        self.root = self.do_root_from_menus()                            # :76
        if self.root is None or self.root.child_count == 0:              # :77
            return
        self.load_properties()                                           # :78
        self.restore_visible_panels()                                    # :79
        if not self.panels:                                              # :80
            self.new_panel(self.root)                                    # :81

    def do_root_from_menus(self):
        """`doRootFromMenus` (`:89-100`) as a `Node`, and `treeCommands` filled on the way.

        The walk itself is the module-level `root_from_menus`; this is the two statements
        around it that ij1 does inside the recursion — the node tree and the
        `Reload Plugins` remap (`:129-133`), which is a field there and a return here.
        """
        pair = root_from_menus(menus_module.menu_bar())
        self.tree_commands = tree_commands(pair)                         # :129-133
        return node_tree(pair)

    # -- Factories, ControlPanel.java:299-334 -------------------------------

    def new_panel(self, node, location=None):
        """newPanel, ControlPanel.java:306-316 — both node overloads, and the discarded `this`.

        `main` is `node.getUserObject().equals(root.getUserObject())` (`:307`, `:313`) — an
        equality on the *name* and not an identity on the node, which is why a torn-off panel
        of a submenu called `Control Panel` would call itself the main one. No such submenu
        exists and ij1 would be fooled too.

        **The three-argument constructor throws away the window it builds** (`:695-697`,
        `new TreePanel(...)` where `this(...)` was meant) and this returns the window instead.
        The module docstring has the four readers of that return and why none can tell.
        """
        main = node.name == self.root.name                               # :307, :313
        return open_tree_panel(node, self, main, location)               # :308, :314

    def new_panel_for_key(self, path):
        """newPanel(String), ControlPanel.java:323-334 — a panel named by a preference key.

        `"Control_Panel.@Main"` is the key `recordGeometry:499` writes for the main panel, and
        `:324` turns it back into the root's own path before the search. The search is a
        breadth-first walk comparing `TreePath.toString()` — a **string** comparison over the
        whole tree rather than a descent, which is ij1's, and which keeps going after a match
        (`:330-331` has no `break`), so a tree with two identically-pathed nodes would build
        two panels and return the last. Transcribed as the loop it is.

        Answers `None` when no node matches, which is `:326`'s `pnl = null` surviving to
        `:333` — reachable with a stale key for a submenu an install has since lost, and the
        caller (`restoreVisiblePanels`) ignores it either way.
        """
        if path == MAIN_PANEL_KEY:                                       # :324
            path = ROOT_KEY
        path = key_to_p_str(path)                                        # :325
        pnl = None                                                       # :326
        for node in self.root.breadth_first():                           # :327-328
            if node.tree_path() == path:                                 # :329-330
                pnl = self.new_panel(node)                               # :331
        return pnl                                                       # :333

    # -- Accessors, ControlPanel.java:336-370 -------------------------------

    def has_panel_for_node(self, node):
        """hasPanelForNode, ControlPanel.java:344-347."""
        return p_str_to_key(node.tree_path()) in self.panels

    def get_panel_for_node(self, node):
        """getPanelForNode, ControlPanel.java:349-356 — and its `else` is `null`.

        `:354` is a commented-out `else return newPanel(node)`, which is what makes
        *Show Parent* (`:920-922`) two statements rather than one.
        """
        return self.panels.get(p_str_to_key(node.tree_path()))

    def has_visible_panels(self):
        """hasVisiblePanels, ControlPanel.java:366-368 — no caller in 1092 lines."""
        return len(self.visible_panels) > 0

    # -- Properties and panels, ControlPanel.java:374-536 -------------------

    def register_panel(self, panel):
        """registerPanel, ControlPanel.java:378-383 — called from `TreePanel`'s constructor.

        So a panel is in `panels` before it is visible and before `load` looks, which is what
        makes `:80`'s emptiness test answer the way it does after a restore.
        """
        key = p_str_to_key(panel.root_path())                            # :379
        self.panels[key] = panel                                         # :380
        self.set_panel_showing_property(panel.root_path())               # :381
        self.properties_changed = True                                   # :382

    def load_properties(self):
        """loadProperties, ControlPanel.java:400-418 — the file, read and sorted into two lists.

        ij1's javadoc (`:385-398`) is the key grammar: every key starts `Control_Panel`, the
        tokens are node names with spaces as underscores, and the value is either four ints
        — `x y w h`, *"in the following fixed order"* — or the word `expand`. The body sorts
        on that: `Character.isDigit(val.charAt(0))` makes it a visible panel, `"expand"`
        makes it an expanded node, **and anything else is silently dropped**, which is a third
        arm the javadoc does not mention.

        The round trip at `:409-410` is ij1's and is kept: the key is taken from the table
        *with* its leading dot, the dot is cut off, and `Prefs.get` puts it back
        (`Prefs.java:265-271`). `prefs.file_value` is `ijPrefs.getProperty` and
        `Prefs.get(key, null)` is that with `KEY_PREFIX` in front, so the two halves are one
        lookup here as they are there.

        **Hashtable order is unspecified and neither consumer can see it**:
        `restoreVisiblePanels` sorts its list before using it and `expandedNodes` is only ever
        asked `contains`. So a dict's insertion order is not a divergence, and that is a
        property of the two readers rather than a lucky coincidence.

        `IJ.debugMode`'s two log lines (`:401`, `:411`) are a named absence here as everywhere
        in this port: nothing writes the flag.
        """
        self.visible_panels.clear()                                      # :402
        self.expanded_nodes.clear()                                      # :403
        self.panels.clear()                                              # :404
        properties = prefs.get_control_panel_properties()                # :405
        for key in properties:                                           # :406-407
            if key.startswith(PREFIX):                                   # :408
                key = key[1:]                                            # :409
                val = prefs.file_value(KEY_PREFIX + key)                 # :410
                if val[:1].isdigit() and val[:1].isascii():              # :412
                    self.visible_panels.append(key)                      # :413
                elif val == "expand":                                    # :414
                    self.expanded_nodes.append(key)                      # :415

    def save_properties(self):
        """saveProperties, ControlPanel.java:420-433 — **up to the write**, which never happens.

            if (propertiesChanged) {
                clearProperties();
                for (... visiblePanels ...) { TreePanel p = panels.get(s); if (p!=null) recordGeometry(p); }
                for (... expandedNodes ...) Prefs.set(e.nextElement(), "expand");
            }
            propertiesChanged = false;

        **Writes, since [#649](https://github.com/aseeber/PyFiji/issues/649)**, and returns
        the `(key, value)` pairs as well — in ij1's order, the geometries first and then the
        expansions. `Prefs.set` mutates the table `Prefs.savePreferences` copies to disk at
        quit (`Prefs.java:674-680`, the dotted keys that round-trip on the leading dot alone
        — and every key here is dotted); what
        [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) changed is which file that
        copy lands in, and `IJ_Prefs.txt` is still not it.

        **The return is kept and is still the oracle.** It was the only form a test could
        grade while the write was forbidden, and it is the better one now: a value read back
        out of the table this method just wrote cannot tell a correct write from a wrong key
        written twice. `clearProperties` (`:435-442`) is the removal half and is built below.

        **`visiblePanels` holds keys `panels` is not keyed by, so the loop at `:424-428`
        skips the main panel's own entry.** `loadProperties` puts `Control_Panel.@Main` in the
        list and `registerPanel` keys the panel `Control_Panel`, so `panels.get(s)` answers
        `null` for the restored entry and the geometry is recorded through the *second* entry
        the same `registerPanel` added. Both are in the list; one of them matches. That is
        ij1's, it is why `recordGeometry` has the `@Main` special case at `:499`, and it is
        the sort of thing a port that tidied the keys would silently fix.
        """
        pairs = []
        if self.properties_changed:                                      # :422
            self.clear_properties()                                      # :423
            for key in list(self.visible_panels):                        # :424-425
                panel = self.panels.get(key)                             # :426
                if panel is not None:                                    # :427
                    pairs.append(self.record_geometry(panel))            # :427
            for key in list(self.expanded_nodes):                        # :429-430
                prefs.set_string(key, "expand")                          # :430
                pairs.append((key, "expand"))                            # :430
        self.properties_changed = False                                  # :432
        return pairs

    def clear_properties(self):
        """clearProperties, ControlPanel.java:435-442 — every `.Control_Panel.` key, removed.

            Properties properties = Prefs.getControlPanelProperties();
            for (Enumeration e=properties.keys(); e.hasMoreElements();) {
                String key = (String)e.nextElement();
                if (key.startsWith(".Control_Panel."))
                    properties.remove(key);
            }

        **ij1 removes through the reference `getControlPanelProperties` hands back**, which
        is the live `ijPrefs`; `prefs.get_control_panel_properties` returns a **copy**, for
        the reason its own docstring gives, so the removal goes through
        `prefs.set_string(key, None)` instead. That is `Prefs.set`'s `text==null` arm
        (`Prefs.java:228-229`, `ijPrefs.remove(KEY_PREFIX+key)`) — the same statement ij1
        reaches from `Prefs.saveLocation` — so one door into the table does both halves and
        nothing hands a caller the table itself. The key is sliced back to its undotted
        spelling for that call and `set_string` puts the dot on again, which is
        `loadProperties:409-410`'s round trip in the other direction.

        **Only `saveProperties` calls it**, and it is why a session that collapsed a node
        does not leave the old geometry behind: the whole prefix is cleared and then
        rewritten from the live panels.
        """
        properties = prefs.get_control_panel_properties()                # :436
        for key in properties:                                           # :437-438
            if key.startswith(PREFIX):                                   # :439
                prefs.set_string(key[1:], None)                          # :440

    def set_expanded_state_property(self, item):
        """setExpandedStateProperty, ControlPanel.java:444-448 — the list, not the file."""
        self.expanded_nodes.append(p_str_to_key(item))                   # :445-446
        self.properties_changed = True                                   # :447

    def has_expanded_state_property(self, item):
        """hasExpandedStateProperty, ControlPanel.java:450-453."""
        return p_str_to_key(item) in self.expanded_nodes

    def unset_expanded_state_property(self, item):
        """unsetExpandedStateProperty, ControlPanel.java:455-459.

        `Vector.remove(Object)` removes the **first** occurrence and answers whether it found
        one; `treeExpanded:988` can add the same path twice, so the asymmetry is reachable.
        """
        key = p_str_to_key(item)
        if key in self.expanded_nodes:                                   # :457
            self.expanded_nodes.remove(key)
        self.properties_changed = True                                   # :458

    def set_panel_showing_property(self, item):
        """setPanelShowingProperty, ControlPanel.java:461-466 — the `contains` guard is `:463`."""
        key = p_str_to_key(item)
        if key not in self.visible_panels:                               # :463
            self.visible_panels.append(key)                              # :464
        self.properties_changed = True                                   # :465

    def unset_panel_showing_property(self, item):
        """unsetPanelShowingProperty, ControlPanel.java:468-471.

        **It does not set `propertiesChanged`** where its three siblings do, so a session that
        only closed panels saves nothing. ij1's; worth naming because the omission is the kind
        a port tidies by accident.
        """
        key = p_str_to_key(item)
        if key in self.visible_panels:                                   # :470
            self.visible_panels.remove(key)

    def has_panel_showing_property(self, item):
        """hasPanelShowingProperty, ControlPanel.java:473-476."""
        return p_str_to_key(item) in self.visible_panels

    def restore_visible_panels(self):
        """restoreVisiblePanels, ControlPanel.java:478-487 — one panel per key, in sorted order.

        `Arrays.sort(String[])` is `compareTo`, i.e. UTF-16 code unit order, which for these
        keys — ASCII, `@` at 0x40 sorting before every letter — is Python's `sorted` exactly.
        The loop reads a snapshot taken before the first panel is built, which matters because
        `registerPanel` appends to `visiblePanels` while it runs.
        """
        vis_panls = sorted(self.visible_panels)                          # :479-481
        for key in vis_panls:                                            # :482
            if key not in self.panels:                                   # :483
                self.new_panel_for_key(key)                              # :484

    def record_geometry(self, panel):
        """recordGeometry, ControlPanel.java:489-504 — and `:503`'s write is built.

        Returns the `(key, "x y w h")` pair as well as setting it, or `None` when the panel
        has no frame (`:493`'s `if (frame!=null)`, which the discarded shell of `:695-697`
        is the only way to reach). The bounds are `JFrame.getBounds()`, the **outer**
        rectangle — `ui/control_panel.TreePanel.bounds` says what Qt measures there and what
        it costs.

        `:499`'s `@Main` special case is the one that makes the key in
        `docs/wayfinder/ij-prefs-fixture.txt:7` the shape it is.

        **This is the statement `Help > Examples > Open as Panel`'s committed cell is made
        of.** `SimpleCommands.java:189` writes `51 22 92 426`; the cell records
        `51 22 136 426`, and the 136 arrives here, off the frame, because Win32 will not
        give a decorated top-level window a tracking width below
        `image_window.MIN_FRAME_WIDTH`. The port applies that floor in
        `ui/control_panel.TreePanel.set_bounds`, where the window is, and this method reads
        whatever the frame says — as ij1 does.
        """
        p_title = p_str_to_key(panel.root_path())                        # :490-491
        bounds = panel.bounds()                                          # :492-494
        if bounds is None:                                               # :493
            return None
        x, y, width, height = bounds                                     # :495-498
        if p_title == ROOT_KEY:                                          # :499
            p_title = MAIN_PANEL_KEY
        geometry = f"{x} {y} {width} {height}"                           # :500
        prefs.set_string(p_title, geometry)                              # :503
        return p_title, geometry

    def restore_geometry(self, panel):
        """restoreGeometry, ControlPanel.java:506-522 — the read half, and it is not symmetric.

        `Prefs.get(pTitle, null)` is the file (`prefs.file_value` with the dot in front), so
        this is a **read** and ADR 0011 allows it. Three outcomes, all ij1's: four ints become
        `setBounds`; a value that will not parse into four falls back to the panel's
        `defaultLocation` *if it has one*; and a missing key does nothing at all — note that
        the fallback is inside `if (geom!=null)` (`:512`), so a panel with a default location
        and no key is left where `pack()` put it.
        """
        p_title = p_str_to_key(panel.root_path())                        # :507-508
        if p_title == ROOT_KEY:                                          # :509
            p_title = MAIN_PANEL_KEY
        geom = prefs.file_value(KEY_PREFIX + p_title)                    # :511
        if geom is None:                                                 # :512
            return
        coords = s2ints(geom)                                            # :513
        if coords is not None and len(coords) == 4:                      # :514
            panel.set_bounds(*coords)                                    # :515
        else:
            pnt = panel.default_location                                 # :517
            if pnt is not None:                                          # :518
                panel.move(*pnt)                                         # :519

    def close_all(self, die):
        """closeAll, ControlPanel.java:524-536 — every panel, and the properties first.

        No caller inside `load`'s reach: `closeAll(false)` is `actionPerformed`'s two
        `Reload Plugins` arms (`:927`, `:932`), which this install cannot produce — the row
        is absent from `command-inventory.tsv` — and nothing calls `closeAll(true)` at all.
        `quitting` is written twice and read nowhere (`:534`'s reader is commented out).
        """
        self.quitting = die                                              # :525
        saved = None
        if self.visible_panels:                                          # :526
            self.properties_changed = True                               # :527
            saved = self.save_properties()                               # :528
        for panel in list(self.panels.values()):                         # :530-532
            panel.close()                                                # :532
        self.quitting = True                                             # :535
        return saved

    def command_for(self, node):
        """toAction's first three statements, ControlPanel.java:1044-1051.

        The command a double-click fires, or `None` for a node with children — which is
        `getChildCount()>0` and **not** `isLeaf()`, the same test by the same arithmetic.
        The remap is `treeCommands`, which has an entry only for `Reload Plugins`.

        Here rather than in `ui/` because it is the rule and not the event: the Qt half asks
        what a node sends and `processEvent` (`:1052`) does the sending.
        """
        if node.child_count > 0:                                         # :1047
            return None
        a_cmd = node.name                                                # :1048
        return self.tree_commands.get(a_cmd, a_cmd)                      # :1050-1051

    def show_help(self):
        """showHelp, ControlPanel.java:555-569 — `IJ.showMessage`, and the text is the usage.

        The `Help` item on the main panel's menu bar (`:750-753`) and nothing else reaches it.
        """
        IJ.show_message(HELP_TITLE, HELP_MESSAGE)                        # :556-568


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, on **two** paths — `Plugins > Utilities` and the image
#: popup (`command-effects.tsv:389`'s `paths` column). Keyed on the label, so one entry
#: answers both. `IJ_Props.txt utilities01` is `"Control Panel...[U]",ij.plugin.ControlPanel`
#: with no parenthesised argument, so the argument is `""` and `run` drops it anyway.
#:
#: A `MENU_ROWS` entry as of [#631](https://github.com/aseeber/PyFiji/issues/631), where it
#: was a `MENU_GAPS` one for the whole of this module's history.
MENU_ROWS = {
    "Control Panel...": "",                            # IJ_Props.txt utilities01
}
MENU_COMMAND = ControlPanel
