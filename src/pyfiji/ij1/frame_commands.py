"""TRANSCRIPTION — ij/plugin/frame/Commands.java, `Plugins > Utilities > Commands...`.

192 lines, one row, and **the refusal is at statement one**: this class's `run` is its
*constructor*, and the constructor's first statement is `super("Commands")` — a
`ij.plugin.frame.PlugInFrame`, which is a `java.awt.Frame` (`PlugInFrame.java:8,12-24`).
PyFiji has no top-level window that is not an image, so
[#321](https://github.com/aseeber/PyFiji/issues/321) files the row under **a non-image
top-level window**, a mechanism `tools/command_survey.py` has declared since the queue
existed, and adds no vocabulary.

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

WHAT THE COMMITTED CELL SAYS, AND THE PAIR IT SHOULD BE READ WITH
=================================================================
`command-effects.tsv:391` records `wins=Results|Commands` on both specimens, 44 ms and
45 ms, and **no preference write** — even though `close()` (`:172-190`) writes both
`commands.loc` and `commands.cmds`. Its sibling `Monitor Memory...` (`:394`) records the
opposite: `prefs=(+.memory.loc=1152,318)` and **no window**.

The pair is one measurement of the harness rather than two of ij1, and
`docs/wayfinder/utilities-rows.md` §3 has it: a sweep **records before it dismisses**
([#210](https://github.com/aseeber/PyFiji/issues/210)), so a window still up at record time
shows in `wins` and its `close()` writes land after the reading. `MemoryMonitor`'s
constructor never returns — `while (!done)` at `MemoryMonitor.java:64-70` — so *that* window
had to be closed before the reading could be taken at all, which is why its preference
appears and its title does not. Neither cell is evidence about what the class does on close.

WHAT IS NOT TRANSCRIBED, AND IT IS EVERYTHING BELOW `super`
===========================================================
The whole class is below the refusal, which is what a `PlugInFrame` subclass is. Named here
rather than left implicit, in the constructor's own order:

* `:33-38` — the `instance` static and `WindowManager.toFront(instance)`. **A second click
  raises the existing window rather than building a second**, the same singleton shape
  `ij.plugin.CommandFinder` uses and `ij1/command_finder.py` transcribes for the one row of
  this submenu that runs.
* `:39-58` — the `java.awt.List` of `MAX_COMMANDS = 20` and the `commands.cmds` preference
  it is filled from. The parse is worth reading: the stored value is comma-joined, and it is
  accepted **only if one of its first 20 entries is the divider** (`:45-52`), otherwise
  `cmds` is set to null and `reset()` runs. So a preference written by a different version
  is discarded by a shape test rather than by a version number. `DEFAULT_COMMANDS` and
  `DIVIDER` below are the data half of that, declared because they are facts about this file.
* `:59-63` — `addKeyListener(ij)` and `Executer.addCommandListener(this)`. **The second is
  the same registry `ij1/event_listener.py` refuses on**, and this row reaches it one
  statement later than that one does, so paying `a listener registry` would not move this
  row: the window is in front of it either way.
* `:64-81` — the `GridBagLayout`, the `Edit` button, `pack()`, `Prefs.getLocation(LOC_KEY)`
  and `show()`.
* `:83-117` — `actionPerformed`, the `Edit` button's `GenericDialog`. **Two of its three
  widget calls are absent from `ij1/generic_dialog.py`**: `addTextAreas` (`:99`) and
  `enableYesNoCancel` (`:107`), the second being #308's declared mechanism. So this dialog
  would refuse twice over even with the frame built, and `addStringField` (`:102`) is the one
  call it makes that PyFiji has.
* `:119-136` — `itemStateChanged`, which is what a row of the list *does*: `IJ.doCommand` for
  a command, and `IJ.runMacro` for the two synthetic entries `Debug Mode` and `Hyperstack`.
  Both macro arms need `ij.macro.Interpreter`, declared since
  [#70](https://github.com/aseeber/PyFiji/issues/70).
* `:138-152` — `commandExecuting`, the `CommandListener` half: it moves the command to the
  top of the list unless the click came from the list itself, and drops the entry above the
  divider once the list is full. `"Quit"` is exempt (`:139-140`).
* `:172-190` — `close()`, the two preference writes above.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:11`, `MAX_COMMANDS` — the `java.awt.List`'s row count and the cap on the stored
#: preference. `reset` fills `MAX_COMMANDS-1` of them (`:167`) because the divider takes one.
MAX_COMMANDS = 20

#: `:14`, and it is fifteen hyphens. The list's two halves — recent commands above it,
#: editable favourites below — are separated by this string and **found by it**: `:45-52`
#: validates a stored preference by looking for it and `getDividerIndex` (`:154-164`) locates
#: it again on every insert. A datum rather than a derivation; only this file can say it.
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

#: `:9-10` — the two preference keys `close()` writes. Declared beside the data they carry so
#: that a reader of the effect reference's `prefs=` column can find the names in one place;
#: `docs/wayfinder/ij-prefs-audit.md` is the census of that file.
LOC_KEY = "commands.loc"
CMDS_KEY = "commands.cmds"

#: The window title, `:32`'s `super("Commands")` — and the string the committed cell saw in
#: `wins`.
WINDOW_TITLE = "Commands"

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `profiler.NOT_TRANSCRIBED`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (Commands.java:32, super(\"Commands\")) — a java.awt.Frame with a "
    "window and a focus listener (PlugInFrame.java:12-24) — so the whole of the class is "
    "below its first statement, including the java.awt.List of 20 rows it fills from the "
    "commands.cmds preference")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def reset_list():
    """reset, Commands.java:166-172 — the divider first, then the favourites, capped.

        list.clear();
        list.add(divider);
        int len = commands.length<MAX_COMMANDS?commands.length:MAX_COMMANDS-1;
        for (int i=0; i<len; i++) list.add(commands[i]);

    Returned as a tuple rather than pushed into a widget, which is what makes it assertable
    with no window — `profiler.plot_defaults_dialog`'s seam. It is the one method of this
    class that has no widget call in it at all bar the `add`s, so it is the one method a
    refusing module can carry honestly.

    **The cap is off `commands.length` and the divider is not counted**, so with eleven
    favourites the list holds twelve of its twenty rows and the recent half fills the rest.
    The `MAX_COMMANDS-1` arm is unreachable while `DEFAULT_COMMANDS` has eleven members and
    is transcribed anyway: it is what stops a longer table from pushing the divider off the
    list, which is the one thing `:45-52` and `getDividerIndex` both depend on.
    """
    length = min(len(DEFAULT_COMMANDS), MAX_COMMANDS - 1)              # :169
    return (DIVIDER,) + DEFAULT_COMMANDS[:length]                      # :168, :170-171


def stored_list(preference):
    """`:41-57` — the `commands.cmds` preference, accepted or discarded whole.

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

    `None` for an absent preference is ij1's `Prefs.get(CMDS_KEY, null)` (`:41`).
    """
    if preference is None:                                             # :41-42
        return reset_list()                                            # :58
    entries = preference.split(",")                                    # :43
    length = min(len(entries), MAX_COMMANDS)                           # :44
    if DIVIDER not in entries[:length]:                                # :45-51
        return reset_list()                                            # :57-58
    return tuple(entries[:length])                                     # :53-54


class Commands:
    """Commands, `ij/plugin/frame/Commands.java` lines 9-192. `PlugInFrame` **and three
    listeners**, and the frame is why `run` refuses: `Executer` builds this class by calling
    its constructor, so there is no `run` body to reach — `PlugInFrame.run(String)` is empty
    (`PlugInFrame.java:26-27`) and the work is the construction.

    **The span is spelled in words rather than in this repo's usual `<Class>.java:A-B` form,
    and that is the basename collision reaching a third tool.**
    `tools/range_citations.py` resolves a citation through an index keyed on the **file name**
    (`_tree_index`, `setdefault`), so the first `Commands.java` `os.walk` finds wins and
    `ij/plugin/Commands.java` is 175 lines: the citation this class is entitled to reads as
    `OFF THE END` of a file it is not about. Its `CITE` pattern already *accepts* a package
    path — `(?:\\b[a-z][a-z0-9_]*/)*` — and discards it, so a qualified citation resolves no
    better than a bare one, and **a sentence explaining the problem in the ordinary form is
    itself a finding**, which is how this paragraph came to be written twice.
    `docs/wayfinder/utilities-rows.md` §7 has it as work left, with `Benchmark.java` as the
    other basename ij1 duplicates. Every other citation in this file names one line or a range
    of a file with no twin, so this is the only sentence that had to move.
    """

    def run(self, arg):
        """The constructor, Commands.java:31-81, entered as `Executer` enters it.

        A `run` method rather than an `__init__` because that is the door `executer` opens and
        because this class has no state PyFiji can hold: reproducing the constructor's
        signature would put a refusal in an object's initialisation, where a caller cannot
        catch it as a row's answer. `new_plugin.py` opens the same way for the same reason.
        """
        _refuse()                                                      # :32


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `MENU_GAPS` and no `MENU_ROWS` — `profiler`'s shape.
#:
#: **The label is `Commands...` and the class's javadoc calls the row
#: `Plugins>Utiltiees>Recent Commands`** (`:8`, ij1's own typo and ij1's own wrong label).
#: `IJ_Props.txt` `utilities03` is `"Commands...[L]"`, so the shortcut is `L` and the label
#: has three dots; `Plugins > Utilities > Repeat a Recent Command` is a *different* row, a
#: `fiji.util.Recent_Commands` the install adds, and ADR 0018's repeat-slot addendum is about
#: that one. A javadoc naming another row's label is the sort of thing a reader trusts once.
MENU_GAPS = {
    "Commands...": NOT_TRANSCRIBED_SENTENCE,          # IJ_Props.txt utilities03
}
