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

THE MENU ROW, WHICH THIS MODULE COULD ANSWER BEFORE IT DID
==========================================================

[#321](https://github.com/aseeber/PyFiji/issues/321) registers
`Plugins > Utilities > Find Commands...`, and the finding is that **nothing was missing**.
This class had been transcribed since [#15](https://github.com/aseeber/PyFiji/issues/15) for
Fiji's search field, `ui/command_finder.CommandFinderWindow` had been the window since, and
`WindowManager` had been registering it from `showEvent` since
[#326](https://github.com/aseeber/PyFiji/issues/326) — while the row ij1 answers with this
same class went on saying `NotBuilt`, i.e. *"ij1 answers this row with
ij.plugin.CommandFinder"*, to a user in front of a working Command Finder. That is exactly
the sentence `executer.MECHANISM_GAPS`' docstring calls *"true and useless once the class is
transcribed"*, and it was the last row in `Plugins > Utilities` anybody would have looked at
for it: seven of the submenu's eight rows end in a window PyFiji has not got, and this one
ended in the only one it has.

Its whole recorded observable is that window: `command-effects.tsv:390` is
`wins=Results|Command Finder` on both specimens, 73 ms and 76 ms, and nothing else moves.

**One divergence, and it is the one `search` already ruled.** `run(initialSearch)` disposes
its frame and rebuilds it for a non-empty query (`:437-444`) *"at the same screen location"*;
PyFiji keeps one widget and re-queries it, which `ui/command_finder.search` records and
`ui/command_finder.hideEvent` completes by clearing `frame` here — so the two agree on what
is on screen and differ on whether the object survives. The row itself sends `""` (a bare
class name in `IJ_Props.txt` `utilities02`), so a click takes the `toFront` arm or the build
arm and never the dispose.
"""
from __future__ import annotations

from dataclasses import dataclass

from pyfiji.ij1 import executer
from pyfiji.ij1 import window_manager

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
    """`parseMenu`, `CommandFinder.java:387-409` — label -> containing menu path.

    **A walk of the live menu bar, as ij1's is** (#68). It used to walk `menus.MENUS`
    and `menus.SUBMENU_ITEMS`, two hand-written tables, and this docstring said so at
    length: *"the values that reach the table are transcribed even though the table they
    are looked up in is not"*. Both tables are gone and `menus.menu_bar()` is the thing
    ij1 walks, so the qualification goes with them.

    ij1 recurses on a `Menu` and records a leaf (`:391-397`); the path names the
    **containing** menus only, so `8-bit`'s is `Image>Type` with the item's own label in
    column 0. `findAllMenuItems` (`:416-422`) seeds it with the top-level menu's label,
    which is what the outer loop here does.

    Keyed by label, so a label at two paths keeps the **last** one — which is ij1's
    behaviour too: its `menuItemPath` is a `Hashtable` written in the same walk order.
    Fifteen labels appear twice in Fiji's full tree and eleven of those are the popup
    repeating a menu row, a surface this walk does not reach at all.
    """
    from pyfiji.ij1 import menus

    paths: dict[str, str] = {}

    def parse(menu, path):
        for item in menu.items:
            if item.separator:
                continue
            if isinstance(item, menus.Menu):                # :391-394
                parse(item, path + PATH_SEPARATOR + item.label)
            else:
                paths[item.label] = path                    # :396-405

    for menu in menus.menu_bar().menus:                     # :416-422
        parse(menu, menu.label)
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


# ---------------------------------------------------------------------------
# The menu row — #321
# ---------------------------------------------------------------------------

#: `CommandFinder.java:48`, `private static JFrame frame` — **held opaquely, never called
#: into**, exactly as `ImagePlus.win` is (`image_plus.py:739`). What it is for is the two
#: tests at `:437-443`: whether a finder is already up, and therefore whether a click raises
#: one or builds one.
#:
#: A module global rather than a class attribute because that is what ij1's `static` is, and
#: for `image_plus.clipboard`'s second reason: a class attribute would let one instance shadow
#: it, and `Executer` builds a fresh `CommandFinder` per click.
#:
#: **Cleared by `ui/command_finder.hideEvent`**, which is ij1's `dispose()` nulling it
#: (`:483-488`). Without that clearing, a click after the user closed the window would take
#: the `to_front` arm on a hidden widget and do nothing at all — the silent row ADR 0018 §3
#: refuses to have.
frame = None

#: What `ui/` installs so that this class can open its window — the same seam as
#: `image_plus.show_listener`, `IJ.status_listener` and `progress_bar`'s, and installed by
#: `ui/main_window.MainWindow.__init__`.
#:
#: Called with the initial search string and **returns the window**, which is then `frame`
#: above. The argument is passed because ij1 passes it: `:562-563` puts it in the prompt after
#: the frame is built, and the two callers of the far end — this row and Fiji's search field —
#: differ only in what they put there.
show_listener = None


class CommandFinder:
    """CommandFinder, CommandFinder.java:42-716 — the `PlugIn` half, which is `run`.

    The rest of the class is the model this module already transcribes and the window
    `ui/command_finder.py` draws; this is the door `Executer` opens.
    """

    def run(self, arg):
        """run(String initialSearch), CommandFinder.java:436-481.

            if (frame != null) {
                if (initialSearch != null && !initialSearch.isEmpty())
                    frame.dispose();          // rebuild with the new search string
                else { WindowManager.toFront(frame); return; }
            }
            ... build the model, sort it, then frame = new JFrame("Command Finder") ...

        Three arms, and the row takes two of them: with a finder up and no query it raises
        that window and returns, and otherwise it opens one. The **dispose-and-rebuild** arm
        is a divergence this module's docstring rules — PyFiji re-queries one widget — so a
        non-empty argument reaches the same listener with the query in it.

        The model between the tests and the frame (`:445-471`) is not rebuilt here: it is
        `command_actions()`, which `ui/command_finder.CommandFinderWindow` reads when it is
        constructed and which is derived from `executer.COMMANDS` rather than cached. ij1 has
        to rebuild because its `commandsHash` is a field; here there is nothing to invalidate.
        """
        global frame

        if frame is not None and not arg:                      # :437, :441
            # `WindowManager.toFront` is a **module function** here and a static there:
            # `window_manager.to_front` says why it is not a method on the manager.
            window_manager.to_front(frame)                     # :441
            return                                             # :442
        if show_listener is None:
            raise RuntimeError(
                "CommandFinder.run has no way to open a window: "
                "command_finder.show_listener is unset. Install ui/main_window "
                "(the application does) or build a CommandFinderWindow directly "
                "(a test does).")
        frame = show_listener(arg)                             # :476-481


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row this class answers, keyed to the argument the command table sends —
#: `IJ_Props.txt` `utilities02` is `"Find Commands...[l]"`, a bare class name, so the argument
#: is `""` and `run("")` is the live path.
#:
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Find Commands...": "",
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = CommandFinder
