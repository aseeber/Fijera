"""TRANSCRIPTION — ij/plugin/frame/Commands.java, `Plugins > Utilities > Commands...`.

192 lines, one row, and **the row runs** as of
[#535](https://github.com/aseeber/PyFiji/issues/535). Until that ticket the refusal was at
statement one: this class's `run` is its *constructor*, and the constructor's first statement
is `super("Commands")` (`:33`) — a `ij.plugin.frame.PlugInFrame`, which is a `java.awt.Frame`
(`PlugInFrame.java:8,12-24`). [#321](https://github.com/aseeber/PyFiji/issues/321) filed the
row under **a non-image top-level window**; #406 built that frame and
`ui/frame_commands.CommandsWindow` is the subclass body on top of it.

THE MODULE NAME, WHICH IS THE ONE THING HERE THAT IS NOT ij1's
==============================================================
`ij1/commands.py` is **`ij/plugin/Commands.java`** — a different class, in the parent
package, with eleven rows of its own ([#305](https://github.com/aseeber/PyFiji/issues/305)).
Two ij1 source files named `Commands.java` cannot both be `commands.py`, so this one carries
its Java package's last segment in front: `plugin/frame/Commands.java` -> `frame_commands.py`.
The rule it sets is the narrowest one that resolves it — qualify the *newcomer*, leave the
incumbent's name alone, since #305's module is cited from four other files.

**ij1 has exactly two duplicated basenames and this ticket's eight rows own both of them.**
`python -c "import collections, pathlib; print([n for n, c in collections.Counter(p.name for p in
pathlib.Path('build/ij1src/ImageJ-1.54p/ij').rglob('*.java')).items() if c > 1])"` answers
`['Benchmark.java', 'Commands.java']` — `ij/plugin/Benchmark.java` beside
`ij/plugin/filter/Benchmark.java`, and `ij/plugin/Commands.java` beside this file. Only this
pair has both halves transcribed (`ij1/benchmark.py` is the plugin and the filter is a named
absence in its guard), which is why only this one has needed a name.

THE COLLISION IS NOT A NAMING INCONVENIENCE, IT IS A BLIND SPOT, AND IT HAD DEFECTS IN IT
==========================================================================================
The paragraph below this one used to say that `tools/range_citations.py` resolves a citation
through an index keyed on the **file name** (`_tree_index`, `setdefault`), so the first
`Commands.java` `os.walk` finds wins and `ij/plugin/Commands.java` — 175 lines — is what every
`Commands.java:A-B` in this file is graded against. That is still true. What #535 found is
what it *cost*: with the instrument unable to read this file's citations, **eleven of them had
been wrong since the file was written**, every one by one to three lines, and nothing in the
tree could say so. They are corrected here and listed so the correction is reviewable rather
than silent:

| was | is | what it names |
|---|---|---|
| `:9-10` | `:10-11` | `LOC_KEY`, `CMDS_KEY` |
| `:11` | `:12` | `MAX_COMMANDS` |
| `:32` (x3) | `:33` | `super("Commands")` — the refusal sentence, `WINDOW_TITLE`, `run` |
| `:33-38` | `:34-37` | the `instance` test and `WindowManager.toFront` |
| `:39-58` | `:40-60` | the `java.awt.List` and the preference it is filled from |
| `:59-63` | `:61-63` | `addKeyListener(ij)` and `Executer.addCommandListener(this)` |
| `:64-81` | `:64-83` | the layout, the `Edit` button, `pack`, the location and `show` |
| `:83-117` | `:86-117` | `actionPerformed` |
| `:41-57` | `:42-60` | `stored_list`'s span, and its six inline citations with it |
| `:172-190` | `:175-190` | `close()` |

**A twelfth figure was suspected and is correct**, which is worth recording because the
suspicion was reasonable and acting on it would have put a false finding in this file. The
paragraph below says `ij/plugin/Commands.java` is 175 lines; `wc -l` says **174**, and so does
`str.splitlines`. Both are right: `tools/range_citations.py` measures a file as
`len(text.split("\\n"))` (`:687`'s `last`), which counts the empty string after the final
newline, so **175 is the number that tool will quote at a reader** and is the number this
paragraph is for. Left at 175, with the convention named, rather than corrected to a figure
that would disagree with every message the instrument prints.

The shape of the defect is the shape of the hazard: **every citation this file makes into a
file with no twin was right** (`PlugInFrame.java`, `GenericDialog.java`), and the ones into
its own class were not. An instrument that cannot see a file does not leave that file at the
tree's average error rate; it leaves it at the rate of prose nobody checks.
`docs/wayfinder/utilities-rows.md` §7 still has the fix as work left — a citation that carries
its package path and an index that keys on it — and #535 is the measurement of what the gap is
worth rather than the ticket that closes it.

WHAT THE COMMITTED CELL SAYS, AND THE PAIR IT SHOULD BE READ WITH
=================================================================
`command-effects.tsv:391` records `wins=Results|Commands` on both specimens, 44 ms and
45 ms, and **no preference write** — even though `close()` (`:175-190`) writes both
`commands.loc` and `commands.cmds`. Its sibling `Monitor Memory...` (`:394`) records the
opposite: `prefs=(+.memory.loc=1152,318)` and **no window**.

The pair is one measurement of the harness rather than two of ij1, and
`docs/wayfinder/utilities-rows.md` §3 has it: a sweep **records before it dismisses**
([#210](https://github.com/aseeber/PyFiji/issues/210)), so a window still up at record time
shows in `wins` and its `close()` writes land after the reading. `MemoryMonitor`'s
constructor never returns — `while (!done)` at `MemoryMonitor.java:64-70` — so *that* window
had to be closed before the reading could be taken at all, which is why its preference
appears and its title does not. Neither cell is evidence about what the class does on close.

**That is what makes this row landable without ruling on persistence.** ADR 0007 §7 leaves
whether PyFiji reads a preferences file undecided and every key serves its default; the
default of `commands.cmds` is `null` (`:42`'s `Prefs.get(CMDS_KEY, null)`), `stored_list(None)`
is `reset_list()`, and the list the window opens on is therefore the twelve entries
`reset()` installs. The committed cell agrees, and it could not have disagreed: the reference
read `wins` before anything wrote the key, so **the cell this row is graded against is the
cell a port that never reads the file produces.** `stored_value` below is `close()`'s join and
is built and tested as a function; nothing calls it, because calling it would be the write
this port has not decided to make.

WHAT IS BUILT, AND WHAT IS STILL NAMED
=======================================
The constructor (`:32-83`) is `ui/frame_commands.CommandsWindow.__init__` statement for
statement bar four, and `itemStateChanged`, `commandExecuting`, `getDividerIndex` and `reset`
are below. What is named rather than built, in ij1's own order:

* `:62` and `:65` and `:74` — `addKeyListener(ij)` on the frame, the list and the button.
  The main window's key handling, which `ij1/color_picker.py` names as absent for the same
  three statements and for the same reason.
* `:79` — `Dimension size = getSize()`, assigned and never read. **Dead in ij1**, like
  `ColorGenerator.colors` in `ij1/color_picker.py` and `Channels.id` next door; named because
  a reader diffing the two files needs to find it and its deadness is the finding.
* `:80-82` — `Prefs.getLocation(LOC_KEY)`, not called, so this is `null` on every open and
  the window keeps `pack()`'s position; `ui/color_picker.py` records the same absence and
  the same evidence that it costs the cell nothing. The reason used to be *"`ij1/prefs.py`
  has no location family"* and is not since
  [#657](https://github.com/aseeber/PyFiji/issues/657) built the pair; what is absent is
  this class's call, on ADR 0022's clause that each key arrives with its own window.
* `:87-117`'s `actionPerformed`, the `Edit` button's `GenericDialog`. ~~*"Two of its three
  widget calls are absent from `ij1/generic_dialog.py`: `addTextAreas` (`:99`) and
  `enableYesNoCancel` (`:106`)"*~~ — **all three are built**, the second since #378 and the
  first since [#562](https://github.com/aseeber/PyFiji/issues/562). The button is still a
  `BUTTON_REFUSALS` entry — `ij1/roi_manager.py`'s idiom — and the sentence now names what is
  below the dialog rather than in it; see that table for why nothing caught the staleness.
  `edit_summary` below is the half of that method that is arithmetic
  rather than widgets, and it is built and graded: the text area's contents are a string this
  file can compute without a dialog to put it in.
* `:128` and `:130` — the two `IJ.runMacro` arms of `itemStateChanged`, which are
  `ij.macro.Interpreter`, declared since [#70](https://github.com/aseeber/PyFiji/issues/70).
  `Debug Mode` and `Hyperstack` are the only two entries of this list that are not menu
  labels, and they are the only two a click cannot run.
* `:179` and `:189` — `Prefs.saveLocation` and `Prefs.set`, the two writes the paragraph above
  declines to make.

`:63` AND `:178` ARE THE PAIR THE PREVIOUS DRAFT OF THIS SECTION GOT WRONG
===========================================================================
They were two of the bullets above until
[#538](https://github.com/aseeber/PyFiji/issues/538), and the sentence that held them there
is worth keeping because it was **right and then stopped being right in the other file**.
It said `Executer.addCommandListener(this)` was *"the one statement of this constructor with
no counterpart at all"* and that `command_executing` below was *"built as a function over the
entries and reachable from nothing"*. Both were true when written. #538 built
`executer.add_command_listener` for `Plugins ▸ Utilities ▸ Monitor Events...`, four hundred
lines away in a class this row never mentions, and the second sentence stopped being true
without a character of this file changing.

**So this is the first statement in the port that neither of the two landings that paid it
could have paid alone**, and the ordering is the finding rather than the code: #535 built the
window with the registry absent and wrote down that *"paying `a listener registry` would not
move this row — the window is in front of it either way"*, which was exactly correct about
the **row** and said nothing about the statement; #538 built the registry with the window
absent and had no `CommandListener` in the tree to subscribe. The two met on `main` with one
statement left over, and `ui/frame_commands.CommandsWindow.command_executing` is it.
Every other statement this port has built was payable by the commit that named it.

`:178`'s `Executer.removeCommandListener(this)` comes with it and is where the pair is
load-bearing rather than tidy: ij1's list is a `static Vector` and so is this one, so a
window closed without it would go on rewriting a `QListWidget` that `close()` has already
hidden, on the next command any caller runs. `closed` below is still the statics half and
`:177` is still all of it — the removal is the window's, because the thing in the list is
the window.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:12`, `MAX_COMMANDS` — the `java.awt.List`'s **visible** row count and the cap on the
#: stored preference. `reset` fills `MAX_COMMANDS-1` of them (`:169`) because the divider
#: takes one. `new List(MAX_COMMANDS)` (`:40`) is rows shown and not rows held: the list
#: scrolls past twenty and `commandExecuting` is what keeps it from having to.
MAX_COMMANDS = 20

#: `:14`, and it is fifteen hyphens. The list's two halves — recent commands above it,
#: editable favourites below — are separated by this string and **found by it**: `:46-52`
#: validates a stored preference by looking for it and `divider_index` (`:154-164`) locates
#: it again on every insert. A datum rather than a derivation; only this file can say it.
#:
#: **Nine hyphens is a different class's divider.** `ij1/channels.MODES[3]` is `"---------"`,
#: and the two strings are four characters apart in two files one package apart; a reader who
#: took either for the other would get a `divider_index` of 0 and silently lose the list's
#: whole top half.
DIVIDER = "---------------"

#: `:15-27` — the eleven favourites `reset()` installs, in ij1's order. Every one is a live
#: menu label; `Blobs` is `File > Open Samples`' (built here), and the other ten are rows this
#: project either runs or refuses by name.
DEFAULT_COMMANDS = (
    "Blobs",
    "Open...",
    "Show Info...",
    "Close",
    "Close All",
    "Appearance...",
    "Histogram",
    "Gaussian Blur...",
    "Record...",
    "Capture Screen",
    "Find Commands...",
)

#: `:10-11` — the two preference keys `close()` writes. Declared beside the data they carry so
#: that a reader of the effect reference's `prefs=` column can find the names in one place;
#: `docs/wayfinder/ij-prefs-audit.md` is the census of that file. **Neither is a
#: `ij1/prefs.Key`**, which is the module docstring's ruling and not an oversight: a `Key`
#: would be a decision about reading the file, and `stored_list(None)` is what serving the
#: default means.
LOC_KEY = "commands.loc"
CMDS_KEY = "commands.cmds"

#: The window title, `:33`'s `super("Commands")` — and the string the committed cell saw in
#: `wins`. The label and the title agree here bar the ellipsis, which `ij1/color_picker.py`'s
#: do not.
WINDOW_TITLE = "Commands"

#: `:72`'s `new Button("Edit")`, the window's one button.
EDIT_BUTTON = "Edit"

#: The two entries of this list that are **not** menu labels, `:127-130`. Both are
#: `IJ.runMacro` and therefore `ij.macro.Interpreter`; `item_selected` raises on them by name.
#: They appear in `edit_summary`'s text area (`:96`) whether or not they are in the list,
#: which is ij1's own oddity: the summary advertises two commands the recent half may not
#: hold.
MACRO_ITEMS = {
    "Debug Mode": "setOption('DebugMode')",                        # :128
    "Hyperstack": ("newImage('HyperStack', '8-bit color label', "
                   "400, 300, 3, 4, 25)"),                         # :130
}

#: The one widget of this window that refuses, keyed as `ij1/roi_manager.BUTTON_REFUSALS` is.
#:
#: ~~*"the sentence names the **first** of the method's two absent widget calls because `:99`
#: is four statements above `:106` and a caller only ever meets one"*~~ — **both of those
#: calls are built and neither was ever the obstacle**, which is the correction
#: [#562](https://github.com/aseeber/PyFiji/issues/562) made here without opening this
#: window. `addTextAreas` (`:99`) landed with that ticket and `enableYesNoCancel` (`:106`)
#: landed with #378 — one of the first two names `MECHANISM_NAMES` ever retired for being
#: paid — so this sentence has named a built widget since #378 and a doubly built one
#: since #562. Nothing caught it because a `BUTTON_REFUSALS` entry is not in
#: `executer.MECHANISM_GAPS`: it is a button inside a window and not a row, so
#: `live_refusals` never reads it and the mechanism queue never counted it.
#:
#: **That is the finding and it generalises past this file**: the queue is an index of
#: *rows*, and a refusal that is not a row ages with nothing watching it. `claim_audit`'s
#: residue is the only sweep that can see one at all, and it reads the sentence rather than
#: the tree it names.
#:
#: What is left is below the dialog rather than in it, and the **Reset** arm is not it:
#: `:104`'s `IJ.showMessageWithCancel` was built by
#: [#509](https://github.com/aseeber/PyFiji/issues/509) and `reset()` (`:135-141`) is this
#: module's own `stored_list`. What has no door is the **OK** arm, `:107-108`'s
#: `list.replaceItem(gd.getNextString(), i)` — a write into the `java.awt.List` this window
#: *is*, which `ui/frame_commands.py` has no method for in either direction. So the dialog
#: opens, lays out and reads back, and one of its two exits cannot land its answers.
BUTTON_REFUSALS = {
    EDIT_BUTTON: (
        "a write back into the window's own java.awt.List: Commands.actionPerformed:107-108 "
        "is list.replaceItem(gd.getNextString(), i) once per recent command, and "
        "ui/frame_commands.py has no door onto the widget's items -- the list is built once "
        "from stored_list and handed to the window, which is a direction and not a seam. "
        "The dialog is whole as of #562: addTextAreas (:99), addStringField (:104) and "
        "enableYesNoCancel (:106) are all here, and so is the Reset arm's "
        "showMessageWithCancel"),
}

#: What `ui/` installs so that this class can open its window — the same seam as
#: `color_picker.show_listener`, and installed by `ui/main_window.MainWindow.__init__`.
#:
#: Called with **the entries the window opens on** and returns the window. One argument where
#: `color_picker.show_listener` takes none, because `:40-60` computes the list's contents
#: before any widget exists and `stored_list` is where that computation lives: a window handed
#: the entries cannot disagree with the model about what `commands.cmds` meant.
show_listener = None

#: `:13`, `private static Frame instance` — held opaquely, never called into, exactly as
#: `color_picker.instance` is. What it is for is the test at `:34`: whether a window is
#: already up, and therefore whether a click raises one or builds one.
#:
#: A module global rather than a class attribute because that is what ij1's `static` is, and
#: because `Executer` builds a fresh object per click.
#:
#: **Cleared by `ui/frame_commands`'s `close`**, which is `:177`'s `instance = null`.
instance = None


def _refuse(sentence):
    """One raiser, so every absence this module names says it the same way.

    `roi_manager`'s contract rather than `thread_lister._refuse`'s, because this module no
    longer has one absence to name: the class door runs and the sentences left are a widget's
    and a registry's.
    """
    raise NotTranscribed(f"PyFiji has no {sentence} yet")


def reset_list():
    """reset, Commands.java:166-172 — the divider first, then the favourites, capped.

        list.clear();
        list.add(divider);
        int len = commands.length<MAX_COMMANDS?commands.length:MAX_COMMANDS-1;
        for (int i=0; i<len; i++) list.add(commands[i]);

    Returned as a tuple rather than pushed into a widget, which is what makes it assertable
    with no window — `profiler.plot_defaults_dialog`'s seam, and the reason this function
    survived the window landing unchanged.

    **The cap is off `commands.length` and the divider is not counted**, so with eleven
    favourites the list holds twelve of its twenty rows and the recent half fills the rest.
    The `MAX_COMMANDS-1` arm is unreachable while `DEFAULT_COMMANDS` has eleven members and
    is transcribed anyway: it is what stops a longer table from pushing the divider off the
    list, which is the one thing `:46-52` and `divider_index` both depend on.
    """
    length = min(len(DEFAULT_COMMANDS), MAX_COMMANDS - 1)              # :169
    return (DIVIDER,) + DEFAULT_COMMANDS[:length]                      # :168, :170-171


def stored_list(preference):
    """`:42-60` — the `commands.cmds` preference, accepted or discarded whole.

        String[] cmd = cmds.split(",");
        int len = cmd.length<=MAX_COMMANDS?cmd.length:MAX_COMMANDS;
        boolean isDivider = false;
        for (int i=0; i<len; i++) if (divider.equals(cmd[i])) { isDivider = true; break; }
        if (isDivider) { for (int i=0; i<len; i++) list.add(cmd[i]); } else cmds = null;
        if (cmds==null) reset();

    Returns the entries to install, which is `reset_list()`'s output when the stored value is
    absent or has no divider in its first `MAX_COMMANDS`. **The shape test is the whole
    validation** — no version, no count, no known-label check — and the truncation is applied
    to the *scan* as well as to the install, so a divider at index 20 of a 25-entry
    preference is not found and the whole thing is discarded.

    `None` for an absent preference is ij1's `Prefs.get(CMDS_KEY, null)` (`:42`), and it is
    **the only argument the application ever passes**: see the module docstring on why serving
    the default is the whole of this port's answer to `commands.cmds`.
    """
    if preference is None:                                             # :42-43
        return reset_list()                                            # :59-60
    entries = preference.split(",")                                    # :44
    length = min(len(entries), MAX_COMMANDS)                           # :45
    if DIVIDER not in entries[:length]:                                # :46-52
        return reset_list()                                            # :56-57, :59-60
    return tuple(entries[:length])                                     # :53-55


def stored_value(entries):
    """The join half of `close()`, `ij/plugin/frame/Commands.java` lines 180-189.

    **Spelled in words**, which is the class docstring's convention and not a stylistic choice:
    189 is past the 175 the basename collision makes this file's citations resolve against, so
    the ordinary form reads as `OFF THE END` to `tools/range_citations.py` and fires a finding
    about a file this sentence is not describing. Every span in this module that crosses 175
    is written this way; the ones below it are not, because they resolve wrongly in silence and
    a reader is better served by the usual shape.

        StringBuilder sb = new StringBuilder(200);
        for (int i=0; i<list.getItemCount(); i++) { sb.append(cmd); sb.append(","); }
        String cmds = sb.toString();
        cmds = cmds.substring(0, cmds.length()-1);
        Prefs.set(CMDS_KEY, cmds);

    `stored_list`'s inverse, and **nothing in this port calls it**: `:189` is the preference
    write ADR 0007 §7 has not decided to make, so the function that computes the value exists
    and the statement that stores it does not. Built rather than left out because the round
    trip is the only thing that can show `stored_list`'s parse is the parse of what ij1 writes,
    and `tests/test_frame_commands.py` grades it that way.

    **An empty list is ij1's `StringIndexOutOfBoundsException`**, not an empty string: `:187`
    takes `substring(0, -1)` of `""`. Reproduced as the same refusal to answer rather than
    smoothed over, because a port that returned `""` here would write a preference ij1 cannot
    write and `stored_list` would then read it back as a discard — a round trip that looked
    clean and was not. `close()` cannot reach it, since the list always holds the divider.
    """
    if not entries:                                                    # :187, substring(0,-1)
        raise ValueError(
            "Commands.close joins an empty list into Prefs.set(CMDS_KEY, ...) and "
            "Commands.java:187's substring(0, -1) throws on it; the window's list always "
            "holds the divider, so ij1 cannot reach this either")
    return ",".join(entries)                                           # :180-187


def divider_index(entries):
    """getDividerIndex, Commands.java:154-164 — the first `MAX_COMMANDS` rows, scanned.

        int index = 0;
        for (int i=0; i<MAX_COMMANDS; i++) {
            String cmd = list.getItem(i);
            if (divider.equals(cmd)) { index = i; break; }
        }
        return index;

    **Two of ij1's answers are the same number and they mean opposite things.** `0` is both
    *"the divider is the first row"* — which is what `reset()` leaves (`:168`) — and *"there is
    no divider at all"*, because `index` is initialised to 0 and the loop may fall through.
    The second reading is unreachable from a window: `reset()` runs whenever the preference
    has no divider (`:59-60`), so the list always has one. It is reachable from here, and the
    0 is returned rather than an error, because collapsing ij1's two cases into one answer is
    what ij1 does.

    **The scan is unconditionally over 0..19 and the list may be shorter.** `reset()` leaves
    twelve rows, so `list.getItem(12)` is ij1's `ArrayIndexOutOfBoundsException` the moment
    the divider is absent — a throw out of a `private` helper with no catch anywhere on the
    path. The loop is bounded by `len(entries)` here as well as by `MAX_COMMANDS`, which is a
    **declared divergence**: ij1 throws where this returns 0, and the throw is only reachable
    in the state the paragraph above says a window cannot be in. Named rather than
    reproduced, because reproducing it would mean raising out of a function whose every live
    caller has a divider in hand.
    """
    for i in range(min(MAX_COMMANDS, len(entries))):                   # :156
        if entries[i] == DIVIDER:                                      # :158
            return i                                                   # :159-160
    return 0                                                           # :155, :163


def command_executing(entries, command, clicked=None):
    """commandExecuting, Commands.java:138-152 — the `CommandListener` half.

        if ("Quit".equals(cmd2)) return cmd2;
        String cmd1 = command;
        if (cmd1==null || !cmd1.equals(cmd2)) {
            try { list.remove(cmd2); } catch(Exception e) {}
            if (list.getItemCount()>=MAX_COMMANDS) list.remove(getDividerIndex()-1);
            list.add(cmd2, 0);
        }
        command = null;
        return cmd2;

    **`ui/frame_commands.CommandsWindow.command_executing` is the one caller**, and it became
    one at [#538](https://github.com/aseeber/PyFiji/issues/538) rather than at the commit that
    wrote this function: `:63`'s `Executer.addCommandListener(this)` is the subscription, and
    until that ticket built `executer.add_command_listener` there was nothing in the tree to
    subscribe to. Written as a function over the entries so that the method would be here,
    graded, on the day the registry landed — a `CommandListener` is one method and this is it —
    and the module docstring's last section is what that day turned out to cost.

    Returns `(entries, command)`: the new list and `:150`'s `command = null`, which is the
    field this method clears and the next click sets. ij1 returns `cmd2` unchanged at `:151`
    and every caller ignores it, because this listener never rewrites a command; the chain at
    `Executer.java:57-63` is what *could*, and `ij1/event_listener.py` is where that is said.

    `clicked` is ij1's `command` field (`:29`, set at `:125` by `item_selected`), i.e. the
    label the user picked **in this window**. A command that is its own click is not promoted,
    which is what stops a click on row 5 from moving row 5 to the top under the pointer.

    `"Quit"` is exempt at `:139-140` and returns before `command` is cleared, so a Quit
    between a click and its execution leaves the field set — ij1's own ordering, kept.
    """
    if command == "Quit":                                              # :139
        return tuple(entries), clicked                                 # :140
    rows = list(entries)
    if clicked is None or clicked != command:                          # :142
        if command in rows:                                            # :144, the caught throw
            rows.remove(command)
        if len(rows) >= MAX_COMMANDS:                                  # :146
            del rows[divider_index(rows) - 1]                          # :147
        rows.insert(0, command)                                        # :148
    return tuple(rows), None                                           # :150


def item_selected(entries, index):
    """itemStateChanged, Commands.java:119-136 — what a row of the list *does*.

        if (e.getStateChange()==ItemEvent.SELECTED) {
            int index = list.getSelectedIndex();
            if (index<0) return;
            command = list.getItem(index);
            if (!command.equals(divider)) {
                if (command.equals("Debug Mode")) IJ.runMacro("setOption('DebugMode')");
                else if (command.equals("Hyperstack")) IJ.runMacro("newImage(...)");
                else IJ.doCommand(command);
            }
            list.deselect(index);
        }

    Returns the label to set as `command` (`:125`) so the window can hold ij1's field, and
    runs the row. **The divider is inert** (`:126`) and is still assigned to `command` one
    statement earlier, which matters because `command_executing` compares against it: a
    divider click arms the suppression for whatever command runs next. ij1's order, kept.

    `index<0` (`:123-124`) returns before the assignment, so a deselect leaves the field
    alone.

    The two `MACRO_ITEMS` arms raise, which is `ij.macro.Interpreter`; `IJ.doCommand` is
    `executer.do_command`, the threaded door a menu click uses (ADR 0009), and the thread is
    returned for nothing to wait on exactly as `command_finder` returns it.
    """
    from pyfiji.ij1 import executer

    if index < 0:                                                      # :123
        return None                                                    # :124
    command = entries[index]                                           # :125
    if command != DIVIDER:                                             # :126
        if command in MACRO_ITEMS:                                     # :127, :129
            _refuse(                                                   # :128, :130
                "ij.macro.Interpreter, which Commands.itemStateChanged needs for the "
                f"IJ.runMacro({MACRO_ITEMS[command]!r}) at Commands.java:"
                f"{128 if command == 'Debug Mode' else 130} that the {command!r} row is")
        executer.do_command(command)                                   # :132
    return command                                                     # :125


def edit_summary(entries):
    """The arithmetic half of `actionPerformed`, Commands.java:88-97.

        sb.append("| ");
        for (int i=0; i<dividerIndex; i++) { sb.append(cmd); sb.append(" | "); }
        sb.append("Debug Mode | Hyperstack |");

    The string `:99` puts in the text area, computed with no dialog to put it in — which is
    what makes it gradeable while `BUTTON_REFUSALS[EDIT_BUTTON]` stands. `:99`'s widget is the
    reason the button refuses; this is the half of the method that is not a widget.

    **The two trailing names are literals and not list contents** (`:96`), so the summary
    always advertises `Debug Mode` and `Hyperstack` whether or not the recent half holds
    them. On a freshly `reset()` list the divider is at 0, the loop runs zero times, and the
    whole summary is `"| Debug Mode | Hyperstack |"` — eleven favourites in the window and
    none of them in the line that is supposed to list it.
    """
    parts = ["| "]                                                     # :90
    for i in range(divider_index(entries)):                            # :91
        parts.append(entries[i])                                       # :93
        parts.append(" | ")                                            # :94
    parts.append("Debug Mode | Hyperstack |")                          # :96
    return "".join(parts)                                              # :97


def edit_field_labels(entries):
    """The `Cmd01:` ladder of `actionPerformed`, Commands.java:100-105.

        int index = dividerIndex + 1;
        int n = 1;
        for (int i=index; i<list.getItemCount(); i++)
            gd.addStringField("Cmd"+IJ.pad(n++,2)+":", list.getItem(i), 20);

    Returns `(label, value)` pairs — the editable half of the list, one field each.
    `IJ.pad(n,2)` is the zero-pad, so the eleventh field is `Cmd11:` and the first `Cmd01:`.

    Built beside `edit_summary` for its reason and reaching the one widget call of this dialog
    that PyFiji *has* (`addStringField`, `:104`); the dialog still refuses, because `:99` is
    four statements above `:104` and nothing gets that far.
    """
    start = divider_index(entries) + 1                                 # :100
    return tuple((f"Cmd{n:02d}:", entries[i])                          # :104
                 for n, i in enumerate(range(start, len(entries)), 1))  # :101-102


def closed():
    """The statics half of `close()`, `ij/plugin/frame/Commands.java` lines 175-190.

    Spelled in words for `stored_value`'s reason: 190 is past 175.

        super.close();
        instance = null;
        Executer.removeCommandListener(this);
        Prefs.saveLocation(LOC_KEY, getLocation());
        ... Prefs.set(CMDS_KEY, cmds);

    `super.close()` is `ui/plug_in_frame.PlugInFrame.close` — hide plus
    `WindowManager.removeWindow` — and the last **two** statements are the module docstring's
    named absences, `:178` having joined the built half at
    [#538](https://github.com/aseeber/PyFiji/issues/538). It is not here, because the thing
    the registry holds is the *window*: `ui/frame_commands.CommandsWindow.close` makes that
    call beside this one. What is here is the one statement that outlives the window:
    `instance = null` (`:177`), which is what makes the row work a second time.
    """
    global instance

    instance = None                                                    # :177


class Commands:
    """Commands, `ij/plugin/frame/Commands.java` lines 9-192. `PlugInFrame` **and three
    listeners**, two of which this port installs.

    **The span is spelled in words rather than in this repo's usual `<Class>.java:A-B` form,
    and that is the basename collision reaching a third tool.** `tools/range_citations.py`
    resolves a citation through an index keyed on the **file name** (`_tree_index`,
    `setdefault`), so the first `Commands.java` `os.walk` finds wins and
    `ij/plugin/Commands.java` is 175 lines: the citation this class is entitled to reads as
    `OFF THE END` of a file it is not about. Its `CITE` pattern already *accepts* a package
    path — `(?:\\b[a-z][a-z0-9_]*/)*` — and discards it, so a qualified citation resolves no
    better than a bare one, and **a sentence explaining the problem in the ordinary form is
    itself a finding**, which is how this paragraph came to be written twice. The module
    docstring's table is what that blindness cost; `docs/wayfinder/utilities-rows.md` §7 has
    the fix as work left, with `Benchmark.java` as the other basename ij1 duplicates.
    """

    def run(self, arg):
        """The constructor, Commands.java:32-83, entered as `Executer` enters it.

        A `run` method rather than an `__init__` because that is the door `executer` opens.
        It kept that shape when the row stopped refusing, for `color_picker.ColorPicker.run`'s
        reason: the shape is about where a *caller* stands and not about what the body does.

        `arg` is never read; `IJ_Props.txt` `utilities03` is `"Commands...[L]"`, a bare class
        name with a shortcut, so it is `""`.

        **The instance test happens after the frame in ij1 and before it here**, which is
        `color_picker.ColorPicker.run`'s divergence word for word: `:33`'s `super("Commands")`
        is above `:34`'s `if (instance!=null)`, so a second click on this row builds a whole
        `java.awt.Frame` and abandons it unshown and unregistered. The abandoned frame is
        never `show()`n, never reaches `WindowManager.addWindow` and never gets a title on
        screen, so nothing a reference can record distinguishes the two orders.

        **`:35` is `WindowManager.toFront(instance)` where `ColorPicker` writes
        `instance.toFront()`** — the static helper rather than the method, on a field typed
        `java.awt.Frame` (`:13`) rather than as this class. Transcribed as the static, because
        the two are one call apart in ij1 (`WindowManager.java:636-645`) and only the static
        asks `getState()==Frame.ICONIFIED` first; a `Commands` window the user minimised is
        therefore restored by this row and a `CP` window is not, which is a difference between
        two rows and not between two spellings.
        """
        global instance

        # `:33` — `super("Commands")` is `ui/plug_in_frame.PlugInFrame.__init__`, made by the
        # listener below rather than here; see the docstring on the reordering.
        if instance is not None:                                       # :34
            from pyfiji.ij1 import window_manager

            window_manager.to_front(instance)                          # :35
            return                                                     # :36
        if show_listener is None:
            raise RuntimeError(
                "Commands.run has no way to open a window: "
                "frame_commands.show_listener is unset. Install ui/main_window "
                "(the application does) or build a CommandsWindow directly "
                "(a test does).")
        # `:38-83` — `instance = this`, `WindowManager.addWindow(this)`, the list, the
        # preference, the layout, the button, `pack`, the location and `show()`, all of which
        # the window does for itself. `:42`'s `Prefs.get(CMDS_KEY, null)` is the `None` below:
        # the module docstring is the ruling, and it is the default rather than a read.
        instance = show_listener(stored_list(None))                    # :38-83


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers.
#:
#: **The label is `Commands...` and the class's javadoc calls the row
#: `Plugins>Utiltiees>Recent Commands`** (`:8`, ij1's own typo and ij1's own wrong label).
#: `IJ_Props.txt` `utilities03` is `"Commands...[L]"`, so the shortcut is `L` and the label
#: has three dots; `Plugins > Utilities > Repeat a Recent Command` is a *different* row, a
#: `fiji.util.Recent_Commands` the install adds, and ADR 0018's repeat-slot addendum is about
#: that one. A javadoc naming another row's label is the sort of thing a reader trusts once.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of #535. **No `BUILT_LABELS`**, which
#: `executer.ROW_DECLARATIONS` requires only of a module whose `MENU_ROWS` holds more than
#: one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Commands...": "",                                # IJ_Props.txt utilities03 · Ctrl+L
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = Commands
