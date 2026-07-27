"""TRANSCRIPTION — ij/plugin/CommandFinder.java, `Plugins ▸ Utilities ▸ Find Commands…`.

WHY THIS CLASS AND NOT FIJI'S SEARCH PANEL
==========================================

Fiji's injected search field is part of the target — ADR 0005 pulled both status-bar
widgets in — but the surface it opens is not. Measured on the team's own install
(`tools/searchbar.js`, `docs/wayfinder/search-and-tasks.md`): typing into the field
opens a **`javax.swing.JDialog`, 816×339, titled "Quick Search"**, holding a
`JSplitPane` of `org.scijava.ui.swing.search.SwingSearchBar$SwingSearchPanel` — a
256 px result list grouped under `SearchResultHeader` rows beside a 539 px details
pane with `Menu path` / `Identifier` / `Location` and Run / Help / Source buttons,
all themed FlatLaf Light.

That is ImageJ2's own SciJava UI, which the map rules out of scope. So [#15](https://github.com/aseeber/PyFiji/issues/15)
drew the boundary at the widget: **the field works, and what it opens is ij1's own
finder** — this class, which is in the target by construction and needs no second
theme. `docs/adr/0013-search-and-tasks.md` is the decision, and the divergence is
recorded there rather than left to be discovered: in Fiji the field opens Quick
Search, and here it opens a `CommandFinder`.

WHAT FILLS THE ROWS
===================

ij1 fills its table from `Menus.getCommands()` (`:450`), the same flat label→class
table the menu bar is keyed on, then adds LUTs and menu-only entries. PyFiji fills
it from **`executer.COMMANDS`**, which is 10 labels, because that is the set where a
row means something: every one reaches a command, two complete (`8-bit`, `Undo`) and
eight raise `NotTranscribed` naming the ij1 method they would need.

The alternative was `ij1/menus.py`'s 117 labels, and it was rejected twice over.
That table is **scaffolding** and its own docstring says not to cite it as ij1
behaviour; and `executer.run` **silently ignores an unknown label** (`:175-177`,
reproducing `runPlugIn` returning null), so 75 of its 85 leaf rows would answer a
Run button by doing nothing and saying nothing. A finder that lists ten commands is
smaller than Fiji's; a finder that lists 117 and runs ten is *wrong*.

So the table grows when the command layer grows, with no separate list to maintain —
which is the same property ADR 0008 gave the menu.

THE FOURTH COLUMN IS EMPTY AND THAT IS THE TRANSCRIPTION
========================================================

ij1's fourth column is `Menus.getJarFileForMenuEntry` (`:96-98`) — which jar a
command came from. PyFiji has no jars, so it is blank on every row. The column is
kept rather than dropped because the widths are measured (`:709-712`) and dropping
one would change the table's geometry; a blank column states the absence where three
columns would hide it.

NOT TRANSCRIBED
===============

`CommandFinder` is 716 lines and most of it is Swing plumbing this does not need.
Named rather than silently missing:

* **`Apply LUTs`** (`:509`) and the LUT rows it adds to the table (`:474-490`).
  PyFiji has no LUT files to list.
* **`Close window after running command`** (`:507`), whose state ij1 persists.
* **The `Source` button** (`:571`), which opens ij1's source on the web for the
  selected row, and the `Help` and `Commands` buttons beside it.
* **Keyboard scrolling** (`:536-558`) — pressing `H` in the table cycles the rows
  beginning with `H`. A property of `JTable`'s focus model; PyFiji's table is a Qt
  widget whose equivalent is Qt's, so reproducing ij1's loop would fight it.

What *is* here is the part a search is: the row set, the four columns, the match
rule, and the ordering.
"""
from __future__ import annotations

from dataclasses import dataclass

from pyfiji.ij1 import executer

#: CommandFinder.java:44-45. The table is 640 px wide and shows 18 rows; ij1 gets
#: its height from `table.getRowHeight()*TABLE_ROWS` (`:531`) rather than from a
#: pixel constant, so the row height is the renderer's and only the count is fixed.
TABLE_WIDTH = 640
TABLE_ROWS = 18

#: CommandFinder.java:677-686 — `getColumnName`'s switch, in order.
COLUMNS = ("Command", "Menu Path", "Class", "File")

#: CommandFinder.java:709-712 — `int[] widths = {170, 150, 170, 30}`, set as
#: *preferred* widths, so they sum to 520 inside a 640 px table and the columns
#: stretch. Transcribed as preferred rather than fixed for that reason.
COLUMN_WIDTHS = (170, 150, 170, 30)

#: CommandFinder.java:394 — `parseMenu(path + ">" + label, subMenu)`. No spaces, and
#: the path names the *containing* menus only: `8-bit`'s is `Image>Type`, with the
#: item's own label being column 0. `findAllMenuItems` (`:416-422`) seeds the path
#: with the top-level menu's label.
PATH_SEPARATOR = ">"


@dataclass(frozen=True)
class CommandAction:
    """CommandFinder.CommandAction, CommandFinder.java:73-87.

    ij1's holds a third field, the `MenuItem` itself, which it uses to run the row
    by firing the menu item's own action. PyFiji runs the row through
    `executer.do_command`, the same entry point a menu click uses (ADR 0009), so
    there is nothing for a widget reference to add.
    """

    class_command: str | None
    menu_location: str | None


def menu_paths():
    """`parseMenu` over PyFiji's menu tables — label -> containing menu path.

    ij1 walks the live `MenuBar` (`:387-409`); PyFiji walks `ij1/menus.py`'s tables,
    which is the same shape of walk over the same kind of data.

    **This reads a scaffolding table and the result is used for one column of ten
    rows.** Only the ten labels `executer.COMMANDS` holds ever reach the finder, and
    each of their paths is independently citable — `Edit ▸ Undo` at `Menus.java:140`
    and the nine `Image ▸ Type` rows at `Menus.java:159-169`. So the *values* that
    reach the table are transcribed even though the table they are looked up in is
    not; a label with no entry gets `None`, which ij1 also allows (`:92-93`).
    """
    from pyfiji.ij1 import menus

    paths: dict[str, str] = {}

    def label_of(entry):
        # menus.py's own notation: "Open... ^O" is a shortcut, "New>" a submenu.
        return entry.split(" ^")[0].rstrip(">").strip()

    for menu_name, items in menus.MENUS:
        for entry in items:
            if entry == "-":
                continue
            if entry.rstrip().endswith(">"):
                # A submenu header: its children are keyed under the joined path.
                # **`SUBMENU_ITEMS` is keyed on the header *with* its `>`** — the
                # keys are `Type>`, `Lookup Tables>`, `Shortcuts>` — so the lookup
                # uses the entry rather than the stripped label. It was the stripped
                # label at first, which matched nothing: every submenu row came out
                # with no path, and the nine `Image ▸ Type` rows only had one because
                # a second block special-cased `TYPE_ITEMS`. A mutation on the dead
                # branch survived, which is how it was found. `CONTEXT.md`'s twelfth
                # caution, and the special case is gone with it.
                header = entry.split(" ^")[0].strip()
                child = label_of(entry)
                for sub in menus.SUBMENU_ITEMS.get(header, ()):
                    if sub != "-":
                        paths[label_of(sub)] = menu_name + PATH_SEPARATOR + child
                continue
            paths[label_of(entry)] = menu_name
    return paths


def class_command(factory, arg):
    """The third column's text — which code the row runs.

    ij1 puts its command table's raw value here, so `8-bit` reads
    `ij.plugin.Converter("8-bit")`. PyFiji puts **its own** class in the same shape,
    `pyfiji.ij1.converter.Converter("8-bit")`, because the column's job is to say
    what runs and printing ij1's class would be a claim about ij1 rather than an
    answer about this row.
    """
    name = f"{factory.__module__}.{factory.__qualname__}"
    return f'{name}("{arg}")' if arg else f"{name}()"


def command_actions():
    """label -> CommandAction for every command PyFiji has.

    ij1's equivalent is `run`'s first half (`:445-472`), which clones the command
    table, drops separators and whitespace-only labels, then adds the menu-only and
    LUT entries. Nothing needs dropping here: `executer.COMMANDS` is keyed by real
    labels and holds no separators.
    """
    paths = menu_paths()
    return {label: CommandAction(class_command(factory, arg), paths.get(label))
            for label, (factory, arg) in executer.COMMANDS.items()}


def sorted_commands(actions=None):
    """CommandFinder.java:471-472 — `keySet().toArray()` then `Arrays.sort`.

    Java sorts `String` by UTF-16 code unit and Python's `sorted` by code point,
    which agree on everything outside the surrogate range. Every label here is
    ASCII, so the orders are identical; the *reason* they are is worth stating
    because a label with an accent would need checking rather than assuming.
    """
    return sorted((command_actions() if actions is None else actions))


def make_row(command, ca):
    """CommandFinder.makeRow, CommandFinder.java:89-100.

    ij1 builds a `String[]` of `getColumnCount()` entries and leaves the ones it has
    no value for as Java's `null`; the empty string here is the same absence, since
    the fourth column has no source at all (see the module docstring).
    """
    return (command,
            ca.menu_location or "",
            ca.class_command or "",
            "")                       # :96-98 — the jar, which PyFiji has none of


def populate_list(matching_substring, actions=None):
    """CommandFinder.populateList, CommandFinder.java:102-124.

    The match rule, and it is not a plain substring test:

        String[] words = matchingSubstring.toLowerCase().split("\\s+");
        ...
        if (!(command.contains(word) || menuPath.contains(word)))

    So the query is split on whitespace and **every** word must appear in either the
    command name or its menu path — an AND across words, an OR across the two
    fields. `type 8` therefore finds `8-bit`, matching `Image>Type` on one word and
    `8-bit` on the other, and `8 type` finds it too because order does not matter.

    Two details that fall out of Java's `split` and are reproduced by Python's:
    `"".split()` gives `[""]` in Java, and `"".contains("")` is true, so an empty
    query matches every row. Python's `"".split()` gives `[]`, over which `all` is
    also true — same answer by a different route, which is why this does not use
    `str.split()` bare but keeps the empty-word case explicit.

    ij1 ends with `prompt.requestFocus()` (`:122`), a widget call; that belongs to
    `ui/command_finder.py` and is not smuggled in here.
    """
    actions = command_actions() if actions is None else actions
    words = matching_substring.lower().split()
    rows = []
    for command in sorted_commands(actions):
        ca = actions[command]
        haystack_command = command.lower()
        haystack_path = (ca.menu_location or "").lower()
        if all(word in haystack_command or word in haystack_path
               for word in words):
            rows.append(make_row(command, ca))
    return rows


def run_command(label):
    """CommandFinder.runCommand — the row's own action, fired.

    ij1 reaches the `MenuItem` and dispatches through the menu's listener, so a
    command found here runs by exactly the path a click would take. PyFiji's
    equivalent of that path is `executer.do_command`, which is the **threaded**
    entry point (ADR 0009) — a finder Run button is a click, not a script, so it
    threads, and Escape means this command.

    Returns the thread, as `do_command` does. Nothing in the application waits on it
    — ij1's `Executer` is fire-and-forget from a menu and so is this — but a test
    that asserts the row *ran* has to join something, and the alternative was
    scanning `threading.enumerate()` and guessing which thread was the command's.
    """
    return executer.do_command(label)
