"""TRANSCRIPTION — ij/plugin/frame/Recorder.java, `Plugins ▸ Macros ▸ Record...`.

1,029 lines, one label at two paths, and **the refusal is at statement one**: this class's
`run` is its *constructor*, and the constructor's first statement is `super("Recorder")`
(`:50`) — a `ij.plugin.frame.PlugInFrame`, which is a `java.awt.Frame`
(`PlugInFrame.java:8,12-24`). So [#320](https://github.com/aseeber/PyFiji/issues/320) files
the row under **a non-image top-level window**, the mechanism `frame_commands`,
`memory_monitor`, `line_width_adjuster`, `profiler`, `thread_lister`, `fitter`,
`roi_manager` and `sync_windows` already wait on, and adds no vocabulary.
Findings: `docs/wayfinder/macros-rows.md`.

    Plugins ▸ Macros ▸ Record...    ij.plugin.frame.Recorder    IJ_Props.txt:390, macros06
    <popup> ▸ Record...                                         IJ_Props.txt:20, popup09

**The popup family stores a bare label**: `popup09` is `Record...` and nothing else, where
`macros06` is `"Record...[u]",ij.plugin.frame.Recorder`. So the popup row has no class of its
own and `command-inventory.tsv:1273` records `macros06` as *its* `props_key` too — the label
was looked up in the command table the menu bar filled. That is why one `MECHANISM_GAPS` entry
answers both paths and why neither path can disagree with the other about the class.

THE MOST-NAMED ABSENT CLASS IN THE PORT, AND THIS IS ITS OWN ROW
================================================================
`ij1/macro.py`'s docstring names two absences side by side — *"the interpreter that would
write this string and the `Recorder` that would record one. Neither is stubbed."* — and of
the two, **this is the one more of the tree has had to mention**: **36** of `src/pyfiji`'s 182
modules spell `Recorder`, against **26** that spell `Interpreter`, and this file is the first
of either group to be about the class rather than about its absence.
`tests/test_macros_rows.py` derives both counts rather than quoting them, and this ticket's
own three modules are inside both — subtract them and the pair is 34 to 23, so the gap the
ticket found was wider than the gap it leaves.

That is not a curiosity about prose. Every one of the rest is a *call site ij1 has and
PyFiji does not make*: `Recorder.record(...)` at the end of a command, `Recorder.recordOption`
inside a dialog reader, `Recorder.recordPath` inside `OpenDialog.getFileName` (`:212-213`,
named there since #43). So the queue entry this row joins is priced at one window, and the
window is the smaller half — what a built `Recorder` would want is a `record` call in each of
those places, which is a transcription question in three dozen modules rather than a
mechanism in one. The mechanism queue ranks *labels that run the day the mechanism lands*,
and this row is one of them; the rest are what ADR 0014's #150 addendum means by the
difference between that number and the rows a mechanism gates.

WHAT THE COMMITTED CELL SAYS
============================
`command-effects.tsv:380` records `wins=Results|Recorder` on both specimens, `OK`, 90 ms and
81 ms, and **nothing else** — no preference, no image term. The `obs` column is
`wins=Results>Results|Recorder`, i.e. one window arrived and the `Results` window that was
already up stayed.

`close()` (`:989-995`) writes no preference either, which is why the cell has none: the
window's position is `PlugInFrame`'s business and `recorder.mode` (`MODE_KEY` below) is
written by `itemStateChanged` (`:893-896`) when somebody picks a language, which the reference
never did. Same shape as `frame_commands`' cell and one term short of
`roi_manager`'s.

**The window's title is not the row's label**, which is `sync_windows`' point from the other
side: `Record...` opens `Recorder`, and it is not the label minus its ellipsis either — a
reader deriving one from the other would be wrong in both directions.
`sync_windows.WINDOW_TITLE`'s own note is the standing ruling: `Synchronize Windows` is the
one row in this project whose window title is its label exactly, where `Curve Fitter` and
`ROI Manager` are two more where it is not.

WHAT `macro-fork.tsv` SAYS, AND WHY ITS SITES ARE IN SOMEBODY ELSE'S FILE
=========================================================================
`macro-fork.tsv:380` reads `verdict=needs a reading` over
`checkbox+get-options+macro-running`, and three of its four sites are **`NewPlugin`'s**:
`via:checkbox@NewPlugin.showDialog:158`, `:160` and `via:get-options@NewPlugin.run:55`. The
fourth is this class's own, `class-level:macro-running@Recorder.recordCall:373`.

That is `createPlugin` (`:844-874`) reached through the *Create* button: it hands the
recorded text to `ij.plugin.NewPlugin`, whose dialog has the two checkboxes the fork table
found. So the reach walk is right and the reading it asks for is not about this row at all —
a click on `Record...` builds a window and stops, and nothing in `NewPlugin` is entered until
somebody presses a button that does not exist yet. A verdict here would be a verdict about
`Plugins ▸ New ▸ Macro`, which is #294's row and already has one.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order (`:49-113`):

* `:51-54` — the `instance` static and `WindowManager.toFront(instance)`, so a second click
  raises the window rather than building a second. `sync_windows.py:94-101` is where the
  three spellings of this guard are compared; this one returns before writing any field.
* `:55-59` — `WindowManager.addWindow(this)`, `instance = this`, and the three statics the
  window *is*: `record = true`, `scriptMode = false`, `recordInMacros = false`. **`record` is
  the flag every one of those 34 modules would read**, and it is set here and cleared at
  `close:991` — so *recording is the window being open*, with no separate state.
* `:60-87` — the control panel: a `java.awt.Choice` over `MODES` (`:62-68`), the `Name:`
  field seeded from `DEFAULT_NAME` (`:71`), and the *Create*, *Run* and *Help* buttons.
* `:88-104` — the `java.awt.TextArea` the macro is written into, monospaced, 15 by 80, and a
  `KeyAdapter` that runs the code on Ctrl+R.
* `:105-112` — `GUI.scale`, `pack`, `GUI.centerOnImageJScreen`, `show()` at `:109` and
  `IJ.register`.

Then the class, which is a *writer* rather than a window. Method extents are the brace
walk's, `tools/macro_fork.py`'s `_method_spans` over the pinned file:

* **The sixteen `record` overloads** (`:143-350`) and `recordString` (`:352-355`) — the
  whole output protocol, from `record(String method)` to the eight-argument
  `record(method, path, args, a1..a5)`.
* `saveCommand` (`:559-691`) — the largest method in the file and the one `Executer.run`
  calls after every command. It is not a formatter: it renames `Duplicate Image...` to
  `Duplicate...`, turns `Make Binary` on a single image into `Convert to Mask`, supplies
  `slice` for `Fill`/`Clear`/`Draw`, and decides between a `run(...)` line and a
  `IJ.run(imp, ...)` call by `scriptMode`.
* `recordOption` (`:472-482`, `:521-533`), `recordOpen` (`:484-502`), `recordPath`
  (`:504-519`) and `checkForDuplicate` (`:535-545`) — the half `ij1/generic_dialog.py` would
  call from inside every `getNext*`.
* `fixPath` (`:178-192`) and `fixString` (`:195-214`) — backslash and quote escaping, and
  `nonAscii` (`:693-700`), which is what decides whether a path is written as a literal.
* `createMacro` (`:790-842`), `createPlugin` (`:844-873`) and `runCode` (`:924-966`) — the
  three buttons. `runCode` needs a macro interpreter and `createPlugin` needs the Script
  Editor; both are named in `LADDER_GAPS` already and neither is this row's stopping
  statement, so neither is in the refusal below.
* `suspendRecording` (`:120-123`), `resumeRecording` (`:129-132`) and `notRecordingThreads`
  (`:31`) — a per-thread suspend count, the same thread-keyed shape `ij1/macro.py`'s options
  table has and for the same reason.
* `recordRoi` (`:390-395`, `:397-422`), `recordScriptRoi` (`:424-463`), `setForegroundColor`
  (`:1005-1008`), `setBackgroundColor` (`:1010-1013`) and `setBlackBackground`
  (`:1015-1022`) — the state-change hooks other classes call into.

**`windowActivated` (`:1025-1027`) is the one method that overrides `PlugInFrame`'s**, and
its body is `WindowManager.setWindow(this)` — which is what keeps the recorder from becoming
the current *image* window while it has focus. Recorded because a reader comparing this class
to `frame_commands` would otherwise read the override list as identical.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:50`'s `super("Recorder")`, and the string `command-effects.tsv:380` saw in `wins`.
#: **Not the row's label** — `sync_windows.WINDOW_TITLE` is the one row in this project where
#: those two are the same string.
WINDOW_TITLE = "Recorder"

#: `:27`, `modes` — the `java.awt.Choice`'s items in ij1's order, and the languages the
#: recorder can write. The five constants above them (`:26`) are `MACRO=0` through `JAVA=4`,
#: so the index *is* the constant and `MODES[0]` is what an unset preference selects.
MODES = ("Macro", "JavaScript", "BeanShell", "Python", "Java")

#: `:37`, `defaultName` — a **static**, so the name the window opens with is the last one
#: typed in this session and `Macro.ijm` only on the first click. `setFileName` (`:898-914`)
#: is what keeps it in step with the mode.
DEFAULT_NAME = "Macro.ijm"

#: `:66-68`. `Prefs.get("recorder.mode", modes[MACRO])`, and then **a migration**:
#: `if (m.equals("Plugin")) m = modes[JAVA];` — a stored value from a version that called the
#: fifth language *Plugin* is rewritten to *Java* rather than falling through to the default.
#: A plain module constant and not a `prefs.Key`, `frame_commands.LOC_KEY`'s shape: that
#: registry is the audited set `tests/test_prefs.py` names key by key, and a preference no
#: PyFiji code path reads joins it when a ticket audits it there.
MODE_KEY = "recorder.mode"
MODE_MIGRATED_FROM = "Plugin"

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism —
#: `sync_windows.NOT_TRANSCRIBED_SENTENCE`'s rule, and here it costs something to keep:
#: the *Run* button needs a macro interpreter and the *Create* button needs the Script Editor,
#: and naming either would file this row under a mechanism it reaches only after the window it
#: cannot open. `command_survey.mechanism_named` takes the first matching pattern and asserts
#: the patterns disjoint, so a second mechanism in this string would move the row rather than
#: describe it.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (Recorder.java:50, super(\"Recorder\")) — and the whole class is below "
    "that statement: a java.awt.Choice of five languages, a name field, three buttons and "
    "the java.awt.TextArea every command's own record() call would write into (:60-104), "
    "shown at :109")


class Recorder:
    """Recorder, Recorder.java:17-1029 — a `PlugInFrame` and three listeners
    (`ActionListener`, `ImageListener`, `ItemListener`, `:17`), and the class three dozen of
    this project's modules name and none of them builds.

    **Two constructors and the click takes the pair**, `sync_windows.SyncWindows.run`'s shape:
    `IJ.runPlugIn` instantiates through the no-argument one (`:45-47`), whose whole body is
    `this(true)`, and the `boolean` constructor (`:49-113`) is where `super` is. The argument
    it forwards is `showFrame`, and `:108-109`'s `if (showFrame) show()` is the only statement
    it reaches — so ij1 has a way to build this object *without* a window, used by nothing in
    `ij/` and therefore not a second arm of this row.

    `PlugInFrame.run(String)` is empty (`PlugInFrame.java:26-27`), so there is no `run` body
    to reach and the work is the construction. That is `frame_commands.Commands`' sentence and
    it is the sixth time this project has written it.
    """

    def run(self, arg):
        """The constructor, Recorder.java:45-113, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `frame_commands.Commands.run`'s reason: the
        door `executer` opens, and a refusal inside an object's initialisation is one a caller
        cannot catch as a row's answer.

        **The raise is here and there is no `_refuse` helper**, which is
        [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied rather than
        `frame_commands`' shape copied: `claim_audit.refusing_functions` grades a whole `def`,
        so a `run` whose body is a *call* reads as a transcription and `mechanism_reach`'s
        `sealed` walk seals on it.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")   # :46, :50


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:390`'s `macros06`, whose value is
#: `"Record...[u]"`: the bracket is the accelerator and `Menus.addPluginItem` strips it, which
#: is why the label is `Record...` and `Ctrl+U` is on the row.
#:
#: **One label, two paths.** `command-inventory.tsv` has it at `Plugins ▸ Macros ▸ Record...`
#: and at `<popup> ▸ Record...`, and `MECHANISM_GAPS` is keyed by label — so this entry
#: answers both, which is what `report_mechanism_queue`'s *"a label is not always one row"*
#: paragraph is about. Only the menu-bar path is in the backlog: `command_survey.classify_row`
#: files every `<popup>` row under *the popup installer's* before it looks at the table at
#: all, because a popup row answers through `MacroInstaller.actionPerformed` and never reaches
#: an `Executer`.
#:
#: **No `MENU_ROWS` and no `MENU_COMMAND`**: `executer._register_module` reads that as a module
#: which registers a refusal and no command.
MENU_GAPS = {
    "Record...": NOT_TRANSCRIBED_SENTENCE,               # IJ_Props.txt:390 macros06
}
