"""TRANSCRIPTION — ij/plugin/frame/Recorder.java, `Plugins ▸ Macros ▸ Record...`.

1,029 lines, one label at two paths. [#320](https://github.com/aseeber/PyFiji/issues/320)
filed the row under **a non-image top-level window**, because this class's `run` is its
*constructor* and the constructor's first statement is `super("Recorder")` (`:50`).
[#597](https://github.com/aseeber/PyFiji/issues/597) builds the window on #406's frame and
the writer underneath it. Findings: `docs/wayfinder/macros-rows.md`.

    Plugins ▸ Macros ▸ Record...    ij.plugin.frame.Recorder    IJ_Props.txt:390, macros06
    <popup> ▸ Record...                                         IJ_Props.txt:20, popup09

**The popup family stores a bare label**: `popup09` is `Record...` and nothing else, where
`macros06` is `"Record...[u]",ij.plugin.frame.Recorder`. So the popup row has no class of its
own and `command-inventory.tsv:1273` records `macros06` as *its* `props_key` too — the label
was looked up in the command table the menu bar filled. That is why one declaration answers
both paths and why neither path can disagree with the other about the class.

THE WINDOW WAS THE SMALLER HALF, AND THE LARGER HALF IS TWO CALL SITES RATHER THAN THIRTY-SIX
==============================================================================================
#320 priced this row at *"one window, and the window is the smaller half — what a built
`Recorder` would want is a `record` call in each of those places, which is a transcription
question in three dozen modules rather than a mechanism in one."* That reading was right about
the window and **wrong about the shape of the rest**, and the correction is the finding #597
landed on.

The three dozen modules that name `Recorder` are real, and they are still absences. But they
are not what makes a recorder record a menu command, because **ij1 does not record commands in
the plugins**. It records them in exactly two places:

* `Executer.java:65-69` — `setCommand(command)`, run, `saveCommand()`, around *every* command.
* `GenericDialog`'s six `getNext*` readers — one `recordOption` call each, around *every*
  dialog field in the tree (`GenericDialog.java:1230-1232`, `:1325-1334`, `:1344-1345`,
  `:1395-1396`, `:1426-1433`, `:1452-1453`, `:1490-1501`).

Two sites, and between them they write **75 of the 92 labels** `docs/wayfinder/
recorded-macros.tsv` holds ij1's own recorded text for — derived in
`tests/test_recorder.py`, not counted here. The per-plugin `Recorder.record(...)` calls are
the *remainder*: `setOption`, `setTool`, `setThreshold`, `newImage` and `imageCalculator`
lines that a plugin writes for itself because `saveCommand` cannot know them. ij1 has 100 such
call sites in 29 classes, and **36 of the 100 are `RoiManager`'s** — recording is concentrated
in the interactive frames that bypass `Executer` altogether, not spread evenly over the menu.

So the queue entry was priced correctly at one window and the sentence under it mis-shaped the
debt: *three dozen files* is the cost of recording everything ij1 records, and *two files* is
the cost of recording what a menu click does. This row only ever needed the second.

THREE JAVA NAMES COLLIDE WITH THEMSELVES AND PYTHON CANNOT CARRY THEM
======================================================================
Java keeps field names and method names in separate namespaces; Python does not. This class
uses that three times, and it is the only reason any name here departs from ij1's:

    :21   public static boolean record          :143+  public static void record(...)
    :38   private static boolean recordPath     :504   public static void recordPath(String,String)
    :39   private static boolean scriptMode     :880   public static boolean scriptMode()

**One rule, applied three times: the method keeps ij1's name and the field is renamed.** The
methods are what the other 29 classes call and what every later transcription will spell, and
ij1's own javadoc points the reader away from the fields anyway — `:19-20` says of `record`
that *"It should not be modified; one should use suspendRecording() and resumeRecording()"*,
and the public reader of it is `IJ.recording()`, which is the spelling a dozen modules of this
port already use in prose. So:

    ij1 field      here             read by
    record         recording        IJ.recording(), GenericDialog, this module
    recordPath     path_recording   record_path(), disable_path_recording()
    scriptMode     script_output    script_mode()

`tests/test_recorder.py` asserts the three pairs rather than describing them, because a fourth
collision arriving later should fail a test and not merely be absent from this paragraph.

RECORDING IS THE WINDOW BEING OPEN, AND THE SINK IS THE WINDOW'S TEXT AREA
===========================================================================
`recordingEnabled()` (`:137-141`) is `getInstance()!=null && textArea!=null` and not the
`record` flag, so **every writer in this module is a no-op until a window installs itself**.
The flag is set in the constructor (`:57`) and cleared in `close` (`:991`); there is no
separate enable. That is why nothing in this port's existing 547 test files starts recording by
accident: `recording` is false, `instance` is None, and `text_area` is None until
`Plugins ▸ Macros ▸ Record...` runs.

`text_area` is the one member `ui/` fills. `ij1/` never imports `ui/`, so the window installs
itself here the way `image_plus.show_listener` and `fitter.show_listener` are installed — and
the protocol is two methods, `append(str)` and `get_text()`. A test that wants recording builds
the real `RecorderWindow` under the `app` fixture rather than a stand-in, because
`recordingEnabled()` is a claim about the window and a stand-in would make it a claim about
the test.

WHAT THE COMMITTED CELL SAYS
============================
`command-effects.tsv:380` records `wins=Results|Recorder` on both specimens, `OK`, 90 ms and
81 ms, and **nothing else** — no preference, no image term. The `obs` column is
`wins=Results>Results|Recorder`, i.e. one window arrived and the `Results` window that was
already up stayed.

`close()` (`:989-995`) writes no preference either, which is why the cell has none: the
window's position is `PlugInFrame`'s business and `recorder.mode` (`MODE_KEY` below) is
written by `itemStateChanged` (`:893-896`) when somebody picks a language, which the reference
never did. Same shape as `frame_commands`' cell and one term short of `roi_manager`'s.

**The window's title is not the row's label**, which is `sync_windows`' point from the other
side: `Record...` opens `Recorder`, and it is not the label minus its ellipsis either — a
reader deriving one from the other would be wrong in both directions.
`sync_windows.WINDOW_TITLE`'s own note is the standing ruling: `Synchronize Windows` is the
one row in this project whose window title is its label exactly, where `Curve Fitter` and
`ROI Manager` are two more where it is not.

WHAT IS NOT TRANSCRIBED, AND EACH IS A NAMED ABSENCE RATHER THAN A STUB
========================================================================
* **The toolbar's two colours** (`saveCommand:575-578`) are wired through `_toolbar_color`
  directly to `toolbar.FOREGROUND_COLOR` and `toolbar.BACKGROUND_COLOR`.
* **The `Create` button's Java mode** (`createPlugin` `:844-873`), which wants
  `ij.plugin.NewPlugin`'s Script Editor, and **the `Run` button's JavaScript and
  BeanShell arms** (`:958-961`), which want `Macro_Runner.runJavaScript` and
  `Macro_Runner.runBeanShell` (while Python `.py` dispatches to `Macro_Runner.run_python`). Both
  are reached only by picking a language from the `Choice`, which is the one control on
  this window with no committed cell behind it. Neither is this row's stopping statement — a
  click on `Record...` builds the window and stops — which is why #320 argued at length for
  keeping them out of the mechanism sentence, and that argument stands.
* **`ij.gui.TextRoi`**, which this port has no class for at all (`ij1/text_roi.py`
  transcribes one method of it as free functions). `_is_text_roi` answers `False` for every
  roi this port can build, so `saveCommand`'s two text-selection arms (`:572`, `:670-671`)
  are decidable rather than unbuilt and the consequence is named there.
* **Nothing in `scriptMode` has ever been exercised.** `set_file_name` (`:898-913`) sets
  `script_output` from the `Choice` and is built, and `script_mode()` being true changes the
  output of nine methods here — but no committed cell in this project has been measured with
  it set, and this window opens in `Macro`. The arms are transcribed; the first ticket to
  pick a language from the Choice is the first to run any of them. `record_call` is the
  clearest case: it is `scriptMode`-only in its first statement, so every one of ij1's
  hundred `recordCall` sites would be silent here even if this port made them.

**`windowActivated` (`:1025-1027`) is the one method that overrides `PlugInFrame`'s**, and
its body is `WindowManager.setWindow(this)` — which is what keeps the recorder from becoming
the current *image* window while it has focus. It lives on `ui/recorder.py` with the rest of
the window.
"""
from __future__ import annotations

import threading

from pyfiji.ij1 import macro
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `IJ.java:57`, `micronSymbol` — `'µ'`, MICRO SIGN and not GREEK SMALL LETTER MU.
#: `save_command`'s `non_ascii` warning (`:646-649`) is the one reader: a unit written in
#: microns is the one non-ascii options string ij1 does **not** warn about.
MICRON_SYMBOL = "µ"

#: `:50`'s `super("Recorder")`, and the string `command-effects.tsv:380` saw in `wins`.
#: **Not the row's label** — `sync_windows.WINDOW_TITLE` is the one row in this project where
#: those two are the same string.
WINDOW_TITLE = "Recorder"

#: `:27`, `modes` — the `java.awt.Choice`'s items in ij1's order, and the languages the
#: recorder can write. The five constants above them (`:26`) are `MACRO=0` through `JAVA=4`,
#: so the index *is* the constant and `MODES[0]` is what an unset preference selects.
MODES = ("Macro", "JavaScript", "BeanShell", "Python", "Java")

MACRO, JAVASCRIPT, BEANSHELL, PYTHON, JAVA = 0, 1, 2, 3, 4           # :26

#: `:37`, `defaultName` — a **static**, so the name the window opens with is the last one
#: typed in this session and `Macro.ijm` only on the first click. `set_file_name` (`:898-914`)
#: is what keeps it in step with the mode.
DEFAULT_NAME = "Macro.ijm"

#: `:898-910`, `setFileName` — the file name each language puts in the field. Keyed by the
#: `MODES` entry rather than by the index, because the `Choice` hands back a string.
FILE_NAMES = {
    "Macro": "Macro.ijm",                                            # :901-902
    "JavaScript": "Script.js",                                       # :903-904
    "BeanShell": "Script.bsh",                                       # :905-906
    "Python": "Script.py",                                           # :907-908
    "Java": "My_Plugin.java",                                        # :909-910
}

#: `:66-68`. `Prefs.get("recorder.mode", modes[MACRO])`, and then **a migration**:
#: `if (m.equals("Plugin")) m = modes[JAVA];` — a stored value from a version that called the
#: fifth language *Plugin* is rewritten to *Java* rather than falling through to the default.
#: A plain module constant and not a `prefs.Key`, `frame_commands.LOC_KEY`'s shape: that
#: registry is the audited set `tests/test_prefs.py` names key by key, and a preference no
#: PyFiji code path reads joins it when a ticket audits it there.
MODE_KEY = "recorder.mode"
MODE_MIGRATED_FROM = "Plugin"

#: `:75-87`, the three buttons, in the order the panel adds them.
BUTTONS = ("Create", "Run", "Help")

#: `:89-90`, `new TextArea("", 15, 80, SCROLLBARS_VERTICAL_ONLY)` in `Monospaced 12`.
TEXT_AREA_ROWS, TEXT_AREA_COLUMNS = 15, 80
TEXT_AREA_FONT = ("Monospaced", 12)

#: `:969-986`, `showHelp`'s message. One string so the window and a test read the same bytes.
HELP_TEXT = (
    'Click "Create" to open the recorded commands\n'
    'in an Editor window.\n'
    ' \n'
    'Click "Run" to execute the selected text or the line\n'
    'containing the cursor. Type ctrl+r as a shortcut.\n'
    ' \n'
    'In the Editor, after running "Create":\n'
    ' \n'
    '    Type ctrl+R (Macros>Run Macro) to\n'
    '    run the macro or script.\n'
    ' \n'
    '    Use File>Save As to save it and\n'
    "    ImageJ's Open command to open it.\n"
    ' \n'
    '    To create a command, save the macro or script in\n'
    '    the plugins folder and run Help>Refresh Menus.\n'
)

#: `createMacro:795`'s message, shown when *Create* is pressed with nothing recorded.
NOTHING_RECORDED = ("A macro cannot be created until at least\none command has been "
                    "recorded.")

#: `runCode:933`'s message, shown when *Run* is pressed with the caret at the very start —
#: ij1 reads `start==0 && end==0` as *no caret has been placed* rather than as a selection.
NOTHING_SELECTED = ("Executes the selected text or the line\ncontaining the cursor. Type "
                    "ctrl+r as a shortcut.")

#: **One button of three has a gap, and it is a language rather than a button.** The first
#: draft of this ticket named *Create* and *Run* both absent, on the reading `ij1/recorder.py`
#: had carried since #320 — that *Create* wants the Script Editor and *Run* wants a macro
#: interpreter. Both halves were **stale**: `ui/editor.Editor.create_macro` has existed since
#: #495 and `ij1/interpreter.Interpreter.run_with_argument` since #578, so in `Macro` mode —
#: the mode this window opens in — each button has everything it needs. The sentence survived
#: because nothing had tried to press them.
#:
#: `createMacro`'s **Java** arm (`:823-826`) is now transcribed in `create_plugin` below. What
#: is left is `runCode`'s two remaining script arms (`:958-961`), which want
#: `Macro_Runner.runJavaScript`/`runBeanShell` (`:962-963` Python now dispatches to
#: `Macro_Runner.run_python`). These are reachable only by picking a language from the `Choice`
#: or typing a `.js`/`.bsh`/`.java` suffix in the Name field.
BUTTON_GAPS = {
    "Run": ("ij.plugin.Macro_Runner's runJavaScript and runBeanShell "
            "(Recorder.java:958-961), the two script engines this port does not embed — "
            "reached only when the Name field ends in js, bsh or java"),
}

#: The file-name suffixes `runCode:958-961` still refuses on (`.py` at `:962-963` is wired).
#: ij1 tests `name.endsWith(...)` on the **Name field**, not on the mode, so a user who types
#: `Macro.js` into the field while the `Choice` says `Macro` reaches the JavaScript arm.
SCRIPT_SUFFIXES = ("js", "bsh", "java")

# ---------------------------------------------------------------------------
# The statics — Recorder.java:21-43
# ---------------------------------------------------------------------------

#: ij1's `record` (`:21`). **Renamed**, see the collision paragraph in the module docstring:
#: `record` below is the method. Set by the constructor (`:57`), cleared by `close` (`:991`),
#: and read by `IJ.recording()` — which is the spelling the rest of this port uses.
recording = False

#: `:24`, `recordInMacros`. *"Set this variable true to allow recording within IJ.run()
#: calls."* The constructor sets it **false** (`:59`), so a freshly opened window records
#: clicks and not macros, and `GenericDialog.showDialog:1511` is the one reader that needs
#: both this and `recording` before it will record a dialog driven from a macro.
record_in_macros = False

#: `:34`, `instance`. The open window, or None. `recording_enabled` is a test on this and on
#: `text_area`, which is why every writer here is inert without one.
instance = None

#: `:33`, `textArea` — the sink, installed by `ui/recorder.py`. Two methods: `append(str)`
#: and `get_text()`.
text_area = None

#: `:35-36`. The command being recorded and the options accumulated under it. Both are set by
#: `set_command` and cleared by `save_command` **outside** its `recording_enabled` guard
#: (`:685-686`), so they do not survive a command even when nothing was written.
command_name = None
command_options = None

#: ij1's `recordPath` field (`:38`). **Renamed**; `record_path` below is the method.
path_recording = True

#: ij1's `scriptMode` field (`:39`). **Renamed**; `script_mode` below is the method.
script_output = False

#: `:40-41`, the `ImageListener` pair. `scriptMode`-only.
image_updated = False
image_id = 0

#: `:42-43`. Each says *this command has already written the colour/background line*, and
#: `set_file_name` and the constructor clear all three (`:111-112`, `:911-912`).
fg_color_set = False
bg_color_set = False
bb_set = False

#: `:31`, `notRecordingThreads` — a `Vector<Thread>`, so a thread suspended twice is in it
#: twice and `resume_recording` removes one occurrence. A list and not a set for that reason.
not_recording_threads = []

#: Set by `ui/main_window` (the application) or by a test. `Recorder.run` calls it.
#: `fitter.show_listener`'s contract exactly.
show_listener = None


def reset_statics():
    """Not ij1's. Puts every static back to its class-initialiser value.

    ij1's statics live for the life of the JVM and this port's live for the life of the
    process, which is one test session rather than one click. `fitter.reset_statics`' reason,
    and `tests/conftest.py`'s `_no_leaked_recorder_door` is the caller.
    """
    global recording, record_in_macros, instance, text_area
    global command_name, command_options, path_recording, script_output
    global image_updated, image_id, fg_color_set, bg_color_set, bb_set

    recording = False
    record_in_macros = False
    instance = None
    text_area = None
    command_name = None
    command_options = None
    path_recording = True
    script_output = False
    image_updated = False
    image_id = 0
    fg_color_set = bg_color_set = bb_set = False
    not_recording_threads.clear()


# ---------------------------------------------------------------------------
# The gate — Recorder.java:120-141
# ---------------------------------------------------------------------------

def get_instance():
    """getInstance, Recorder.java:1001-1003."""
    return instance


def suspend_recording():
    """suspendRecording, Recorder.java:120-123.

    ij1's javadoc: the calls nest, so a thread that suspends twice must resume twice, and
    *"does nothing if the Recorder window is not open"* — which is the `getInstance()==null`
    guard and not a flag.
    """
    if get_instance() is None:                                       # :121
        return
    not_recording_threads.append(threading.current_thread())         # :122


def resume_recording():
    """resumeRecording, Recorder.java:129-132.

    `Vector.remove(Object)` removes the **first** occurrence, which is what makes the nesting
    work; `list.remove` is the same, and a thread that is not in the list is a no-op in Java
    (`remove` returns false) and a `ValueError` here, so the membership test is explicit.
    """
    if get_instance() is None:                                       # :130
        return
    thread = threading.current_thread()
    if thread in not_recording_threads:                              # :131
        not_recording_threads.remove(thread)


def recording_enabled():
    """recordingEnabled, Recorder.java:137-141 — **the gate, and it is the window.**

    Not `recording`. A recorder with no window writes nothing, which is why this module is
    inert in every test that does not open one. Private in ij1 and module-level here; the
    public reader of the *flag* is `IJ.recording()`.
    """
    if get_instance() is None or text_area is None:                  # :138-139
        return False
    return threading.current_thread() not in not_recording_threads   # :140


def script_mode():
    """scriptMode, Recorder.java:880-882. The accessor; `script_output` is the field."""
    return script_output


def java_mode():
    """javaMode, Recorder.java:465-470 — BeanShell or Java, read off the live Choice.

    Reads the window's selection rather than `script_output`, so the two are not the same
    question: `Python` and `JavaScript` are script modes and neither is a java mode.
    """
    if instance is None:                                             # :466-467
        return False
    m = instance.selected_mode()                                     # :468
    return m == MODES[BEANSHELL] or m == MODES[JAVA]                 # :469


# ---------------------------------------------------------------------------
# Quoting — Recorder.java:178-214, :755-778
# ---------------------------------------------------------------------------

def fix_path(path):
    """fixPath, Recorder.java:178-192 — backslash to forward slash, **on Windows only**.

    `!IJ.isWindows()` returns the path untouched (`:181-182`), so this is one of the few
    places in ij1 where the recorded text depends on the platform. PyFiji runs on Windows and
    so takes the rewriting arm; `IJ.is_windows()` is the port's reader and a test pins both
    arms rather than only the one this desktop takes.
    """
    if path is None:                                                 # :179-180
        path = ""
    if not IJ.is_windows():                                          # :181-182
        return path
    return path.replace("\\", "/")                                   # :183-191


def fix_string(s):
    """fixString, Recorder.java:195-214 — macro-string escaping, **without the quotes**.

    Four arms and the last one is the interesting one: a character below space, or above `~`
    and below `0xa0`, becomes a **three-digit octal** escape. So the escape alphabet is
    neither Python's `repr` nor Java's `String` literal rules, and `\\u00a0` and above pass
    through unescaped — which is why `save_command` has a separate `non_ascii` warning
    (`:646-649`) instead of relying on this.
    """
    out = []
    for c in s:
        if c == "\\" or c == '"':                                    # :200-201
            out.append("\\" + c)
        elif c == "\n":                                              # :202-203
            out.append("\\n")
        elif c < " " or ("~" < c < "\xa0"):                          # :204
            out.append("\\" + format(ord(c), "03o"))                 # :205-209
        else:
            out.append(c)                                            # :210-211
    return "".join(out)


def add_quotes(value):
    """addQuotes, Recorder.java:771-778 — **brackets**, despite the name.

    A value with a space in it becomes `[value]`, which is `Macro.getValue`'s counted-bracket
    form (`ij1/macro.py`'s third rule). No quote is ever added; the name is ij1's.
    """
    if value is None:                                                # :772-773
        value = ""
    if " " in value:                                                 # :774-775
        value = "[" + value + "]"                                    # :776
    return value


def strip(value):
    """strip, Recorder.java:755-769 — one option's value out of an options string.

    `key=value` to `value`, then either the bracketed literal or everything up to the first
    space. Nothing to do with `str.strip`, and it is why `save_command`'s `Open...` arm can
    hand a path to `record_open`.
    """
    index = value.find("=")                                          # :756
    if index >= 0:                                                   # :757-758
        value = value[index + 1:]
    if value.startswith("["):                                        # :759
        index2 = value.find("]")                                     # :760
        if index2 == -1:                                             # :761
            index2 = len(value)
        value = value[1:index2]                                      # :762
    else:
        index = value.find(" ")                                      # :764
        if index != -1:                                              # :765-766
            value = value[:index]
    return value


def trim_key(key):
    """trimKey, Recorder.java:547-556 — byte-identical to `Macro.trimKey` (`Macro.java:159`).

    Two copies in ij1 and one here: `macro.trim_key` is the transcription and this is the
    name `Recorder`'s own callers use. A delegation and not a second body, because two bodies
    is how the two copies would drift.
    """
    return macro.trim_key(key)


def non_ascii(s):
    """nonAscii, Recorder.java:693-700. `charAt(i)>127`, so the test is on the code unit."""
    return any(ord(c) > 127 for c in (s or ""))


def is_text_or_table(path):
    """isTextOrTable, Recorder.java:702-704."""
    return path.endswith((".txt", ".csv", ".xls", ".tsv"))


#: `:706-723`, `isSaveAs` — the fourteen command names `saveCommand` writes as `saveAs(...)`
#: instead of as `run(...)`. `Results...` is in the Java as a **commented-out** line (`:720`)
#: and so is not a member; it is left in this comment because a reader counting the arms of
#: `saveCommand` needs to know the omission is deliberate.
SAVE_AS_COMMANDS = (
    "Tiff...", "Gif...", "Jpeg...", "Text Image...", "ZIP...", "Raw Data...", "BMP...",
    "PNG...", "PGM...", "FITS...", "LUT...", "Selection...", "XY Coordinates...",
    "Text... ", "Save",
)


def is_save_as():
    """isSaveAs, Recorder.java:706-723. Reads the static, as ij1 does."""
    return command_name in SAVE_AS_COMMANDS


# ---------------------------------------------------------------------------
# The writers — Recorder.java:143-355
# ---------------------------------------------------------------------------

def _append(text):
    """`textArea.append(...)`, the one statement every writer here ends in."""
    text_area.append(text)


def record(method, *args):
    """record, Recorder.java:143-350 — **fifteen Java overloads, one Python body.**

    Java picks an overload by the static types of the arguments and Python cannot, so the
    dispatch below is on arity and runtime type and is written out rather than inferred. The
    shapes are disjoint in ij1 and they stay disjoint here; an argument list matching none of
    them is a programming error in the caller and raises `TypeError`, which is **not** a
    refusal — there is no ij1 behaviour it could be standing in for.

    `bool` is an `int` in Python and no ij1 overload takes a boolean, so a caller passing one
    would silently reach an `int` arm. The guard is explicit for that reason.
    """
    if any(isinstance(a, bool) for a in args):
        raise TypeError("Recorder.record has no boolean overload; "
                        f"got {args!r} for method {method!r}")

    n = len(args)
    if n == 0:                                                       # :143-146
        if recording_enabled():
            _append(method + ";\n")
        return

    if n == 1 and isinstance(args[0], str):                          # :216-232
        _record_1_string(method, args[0])
        return
    if n == 1 and isinstance(args[0], int):                          # :253-256
        if recording_enabled():
            _append(f"{method}({args[0]});\n")
        return
    if n == 2 and all(isinstance(a, str) for a in args):             # :234-246
        _record_2_strings(method, args[0], args[1])
        return
    if n == 3 and all(isinstance(a, str) for a in args):             # :248-251
        if recording_enabled():
            _append(f'{method}("{args[0]}", "{args[1]}","{args[2]}");\n')
        return
    if n == 2 and isinstance(args[0], str) and isinstance(args[1], int):    # :282-285
        if recording_enabled():
            _append(f'{method}("{args[0]}", {args[1]});\n')
        return
    if n == 3 and isinstance(args[0], str) and all(isinstance(a, int) for a in args[1:]):
        if recording_enabled():                                      # :287-290
            _append(f'{method}("{args[0]}", {args[1]}, {args[2]});\n')
        return
    if n == 2 and all(isinstance(a, int) for a in args):             # :258-261
        if recording_enabled():
            _append(f"{method}({args[0]}, {args[1]});\n")
        return
    if n == 2 and all(isinstance(a, float) for a in args):           # :268-273
        if recording_enabled():
            places = 9 if abs(args[0]) < 0.0001 or abs(args[1]) < 0.0001 else 4
            _append(f"{method}({d2s(args[0], places)}, {d2s(args[1], places)});\n")
        return
    if n == 3 and all(isinstance(a, int) for a in args[:2]) and isinstance(args[2], str):
        if recording_enabled():                                      # :263-266
            _append(f'{method}({args[0]}, {args[1]}, "{args[2]}");\n')
        return
    if n == 3 and all(isinstance(a, int) for a in args):             # :275-280
        if recording_enabled():
            if script_output and method.endswith("groundColor"):     # :277
                method = "IJ." + method
            _append(f"{method}({args[0]}, {args[1]}, {args[2]});\n")
        return
    if n == 4 and all(isinstance(a, int) for a in args):             # :292-332
        _record_4_ints(method, *args)
        return
    if n == 5 and all(isinstance(a, int) for a in args):             # :334-337
        if recording_enabled():
            _append(f"{method}({', '.join(str(a) for a in args)});\n")
        return
    if n == 5 and all(isinstance(a, int) for a in args[:4]) and isinstance(args[4], float):
        if recording_enabled():                                      # :339-342
            head = ", ".join(str(a) for a in args[:4])
            _append(f"{method}({head}, {d2s(args[4], 2)});\n")
        return
    if (n == 7 and all(isinstance(a, str) for a in args[:2])
            and all(isinstance(a, int) for a in args[2:])):          # :344-350
        if recording_enabled():
            path = fix_path(args[0])
            tail = ", ".join(str(a) for a in args[2:])
            _append(f'//{method}("{path}", "{args[1]}", {tail});\n')
        return

    raise TypeError(f"Recorder.record has no overload for {method!r} with {args!r}")


def _record_1_string(method, arg):
    """record(String,String), Recorder.java:216-232.

    The `sw` guard (`:220-221`) is the one arm of this family that drops a line rather than
    writing one: a `selectWindow`/`selectImage` **inside** a command being recorded is the
    command's own business, so it is suppressed whenever `commandName` is set.
    """
    if not recording_enabled():                                      # :218-219
        return
    sw = method == "selectWindow" or method == "selectImage"         # :220
    if (script_output and sw) or (command_name is not None and sw):      # :221
        return
    if script_output and method == "roiManager":                     # :222-223
        _append(f'rm.runCommand(imp,"{arg}");\n')
    elif script_output and method == "run":                          # :224-225
        _append(f'IJ.{method}("{arg}");\n')
    else:
        if method == "setTool":                                      # :227-228
            method = "//" + ("IJ." if script_output else "") + method
        _append(f'{method}("{arg}");\n')                             # :229


def _record_2_strings(method, arg1, arg2):
    """record(String,String,String), Recorder.java:234-246."""
    if not recording_enabled():                                      # :235-236
        return
    if arg1 == "Open" or arg1 == "Save" or method == "saveAs":       # :237-238
        arg2 = fix_path(arg2)
    if script_output and method == "roiManager":                     # :239-240
        _append(f'rm.runCommand("{arg1}", "{arg2}");\n')
    else:
        if script_output and method == "saveAs":                     # :242-243
            method = "IJ." + method
        _append(f'{method}("{arg1}", "{arg2}");\n')                  # :244


def _record_4_ints(method, a1, a2, a3, a4):
    """record(String,int,int,int,int), Recorder.java:292-332.

    `makeArrow` (`:305-329`), `makeRectangle`/`makeOval`/`makeLine`, and the general fallback
    (`:330`) are all transcribed.
    """
    if not recording_enabled():                                      # :293-294
        return
    if script_output and method.startswith("make"):                  # :295
        if method == "makeRectangle":                                # :296-297
            record_string(f"imp.setRoi({a1},{a2},{a3},{a4});\n")
        elif method == "makeOval":                                   # :298-299
            record_string(f"imp.setRoi(new OvalRoi({a1},{a2},{a3},{a4}));\n")
        elif method == "makeLine":                                   # :300-301
            record_string(f"imp.setRoi(new Line({a1},{a2},{a3},{a4}));\n")
        elif method == "makeArrow":                                  # :302-303
            record_string(f"imp.setRoi(new Arrow({a1},{a2},{a3},{a4}));\n")
        return
    if method == "makeArrow":                                        # :305-329
        from pyfiji.ij1 import arrow as arrow_module, colors, roi as roi_module

        imp = WindowManager.current_image                            # :306
        roi = imp.roi if imp is not None else None                   # :307
        if roi is not None and roi.type == roi_module.LINE:          # :308
            options = arrow_module.STYLES[roi.arrow_style]           # :310
            if roi.outline:                                          # :311-312
                options += " outline"
            if roi.double_headed:                                    # :313-314
                options += " double"
            if roi.head_size <= 5:                                   # :315-316
                options += " small"
            elif roi.head_size >= 15:                                # :317-318
                options += " large"
            options = options.lower()                                # :319
            stroke_w = int(roi.stroke_width)                         # :320
            _append(f'{method}({a1}, {a2}, {a3}, {a4}, "{options}");\n')  # :321
            if stroke_w != 1:                                        # :322-323
                _append(f"Roi.setStrokeWidth({stroke_w});\n")
            if roi.stroke_color is not None:                         # :324-326
                _append(
                    f'Roi.setStrokeColor("{colors.color_to_string(roi.stroke_color)}");\n'
                )
            return                                                   # :327
    _append(f"{method}({a1}, {a2}, {a3}, {a4});\n")                  # :330


def record_string(s):
    """recordString, Recorder.java:352-355 — the raw sink, newline and all included."""
    if recording_enabled():
        _append(s)


def record_call(call, record_command=False):
    """recordCall, Recorder.java:363-384 — **scriptMode only**, so inert in Macro mode.

    `:382-383` is the part that is not formatting: unless the caller asks otherwise, a
    `recordCall` **clears `commandName`**, so the `saveCommand` that follows writes nothing
    and the plugin's own line is the only one. That is how `ImageCalculator` and `Duplicator`
    replace their `run(...)` line with a call.
    """
    if not recording_enabled() or not script_output:                 # :370-371
        return
    is_macro = (threading.current_thread().name.endswith("Macro$")
                and not record_in_macros)                            # :372
    if is_macro or IJ.macro_running():                               # :373-374
        return
    if java_mode() and call.startswith("rm.setSelected"):            # :375-378
        call = call.replace("[", "new int[]{").replace("])", "})")
    if java_mode() and call.startswith("rt = "):                     # :379-380
        call = "ResultTable " + call
    _append(call + "\n")                                             # :381
    if not record_command:                                           # :382-383
        global command_name
        command_name = None


def record_call_in_class(class_name, call):
    """recordCall(String,String), Recorder.java:386-388.

    A second Java overload whose argument list Python cannot tell from the first one's
    `(call, recordCommand)` — both are *two* arguments and the second differs only by static
    type. So it is a separate name here, and it is the only member of this module that takes
    one for that reason rather than for the field/method collision the docstring describes.
    """
    record_call(f"{class_name} {call}" if java_mode() else call)     # :387


def record_roi(roi_or_polygon, roi_type=None):
    """recordRoi, Recorder.java:390-395 and :397-422 — two Java overloads, one body.

    The one-argument form takes a `Roi` and forwards its polygon and type (`:393-394`); the
    two-argument form is the work. Python tells them apart by the second argument's presence,
    which is faithful because ij1's own one-argument form is a two-line forwarder.

    **The polygon is a pair of sequences and not a `java.awt.Polygon`**, because
    `roi.Roi.polygon()` answers `(xs, ys)` — this port has no `Polygon` class, and the
    `npoints` ij1 reads off one is `len(xs)` here. A declared shape divergence rather than a
    silent one: it changes every index expression below and nothing else.
    """
    from pyfiji.ij1 import roi as roi_module

    if roi_type is None:                                             # :390-395
        if roi_or_polygon is None:                                   # :391-392
            return
        return record_roi(roi_or_polygon.polygon(), roi_or_polygon.type)   # :393-394

    if not recording_enabled():                                      # :398-399
        return
    xs, ys = roi_or_polygon
    if script_output:                                                # :400-401
        record_script_roi((xs, ys), roi_type)
        return
    if roi_type in (roi_module.ANGLE, roi_module.POINT):             # :402
        xarr = "newArray(" + ",".join(str(xs[i]) for i in range(3)) + ")"   # :403-409
        yarr = "newArray(" + ",".join(str(ys[i]) for i in range(3)) + ")"
        type_str = "angle" if roi_type == roi_module.ANGLE else "point"     # :410
        _append(f'makeSelection("{type_str}",{xarr},{yarr});\n')     # :411
    else:
        method = ("makeLine" if roi_module.LINE <= roi_type <= roi_module.FREELINE
                  else "makePolygon")                                # :413
        args = ",".join(f"{xs[i]},{ys[i]}" for i in range(len(xs)))  # :415-419
        _append(f"{method}({args});\n")                              # :420


def record_script_roi(polygon, roi_type):
    """recordScriptRoi, Recorder.java:424-463. `scriptMode` only; reached from `record_roi`."""
    from pyfiji.ij1 import roi as roi_module

    if not recording_enabled():                                      # :425-426
        return
    xs, ys = polygon
    n = len(xs)                                                      # `p.npoints`
    xpoints = ",".join(str(xs[i]) for i in range(n))                 # :427-432
    ypoints = ",".join(str(ys[i]) for i in range(n))                 # :433-438
    if java_mode():                                                  # :439-441
        _append("int[] xpoints = {" + xpoints + "};\n")
        _append("int[] ypoints = {" + ypoints + "};\n")
    else:
        _append("xpoints = [" + xpoints + "];\n")                    # :443-444
        _append("ypoints = [" + ypoints + "];\n")
    type_str = "POLYGON"                                             # :446
    if roi_type == roi_module.POLYLINE:                              # :448
        type_str = "POLYLINE"
    elif roi_type == roi_module.ANGLE:                               # :449
        type_str = "ANGLE"
    type_str = "Roi." + type_str                                     # :451
    if java_mode():                                                  # :452
        if roi_type == roi_module.POINT:                             # :453-454
            _append(f"imp.setRoi(new PointRoi(xpoints,ypoints,{n}));\n")
        else:                                                        # :455-456
            _append(f"imp.setRoi(new PolygonRoi(xpoints,ypoints,{n},{type_str}));\n")
    else:
        if roi_type == roi_module.POINT:                             # :458-459
            _append("imp.setRoi(new PointRoi(xpoints,ypoints));\n")
        else:                                                        # :460-461
            _append(f"imp.setRoi(new PolygonRoi(xpoints,ypoints,{type_str}));\n")


# ---------------------------------------------------------------------------
# The command bracket — Recorder.java:151-175, :472-545, :559-691
# ---------------------------------------------------------------------------

def set_command(command):
    """setCommand, Recorder.java:151-170 — the opening half of `Executer`'s bracket.

    **The thread-name test is ij1's own and it is a divergence here.** `:152-155` asks
    whether the current thread's name starts with `Run$_` — ij1's macro threads — and
    exempts the two menus whose threads carry a different prefix. This port names its command
    threads after the command (`executer.Executer.start`), has no `Run$_` convention, and
    tracks *is a macro running* in `IJ.macro_running()` instead. So the predicate is the
    port's and the guard it feeds is ij1's, and `tests/test_recorder.py` asserts the guard
    rather than the spelling: **a command run from a macro is recorded only when
    `record_in_macros`**, which is the sentence `:156` means.
    """
    global command_name, command_options, path_recording, image_updated, image_id

    is_macro = IJ.macro_running()                                    # :152-155, see above
    if (is_macro and not record_in_macros) or not recording_enabled():   # :156-157
        return
    command_name = command                                           # :158
    command_options = None                                           # :159
    path_recording = True                                            # :160
    image_updated = False                                            # :161
    image_id = 0                                                     # :162
    if script_output:                                                # :163
        from pyfiji.ij1 import image_plus

        imp = WindowManager.current_image                            # :164
        image_id = imp.id if imp is not None else 0            # :165
        if image_id != 0:                                            # :166-167
            image_plus.add_image_listener(instance)


def get_command():
    """getCommand, Recorder.java:173-175. `GenericDialog.getNextText` is the one reader."""
    return command_name


def get_command_options():
    """getCommandOptions, Recorder.java:781-783.

    ij1's javadoc: *"Used by GenericDialog to determine if any options have been recorded."*
    `recordCheckboxOption` is that reader and the question it asks is whether this is the
    **first** field of the dialog, which is what makes an all-unchecked dialog record `" "`.
    """
    return command_options


def reset_command_options():
    """resetCommandOptions, Recorder.java:786-788.

    `GenericDialog.notifyListeners:1856` is the one caller and only for a
    `NonBlockingGenericDialog`, so a non-blocking dialog's listener pass starts from empty
    every time rather than accumulating one copy of the options per event.
    """
    global command_options
    command_options = None


def disable_command_recording():
    """disableCommandRecording, Recorder.java:359-361.

    *"Prevents recording the dialogs for the command recently started."* Clearing the name is
    what does it: `recordOption` still appends, but `save_command` writes nothing and clears
    the lot.
    """
    global command_name
    command_name = None


def disable_path_recording():
    """disablePathRecording, Recorder.java:876-878. One shot — `record_path` resets it."""
    global path_recording
    path_recording = False


def record_option(key, value=None, _value_given=False):
    """recordOption, Recorder.java:472-482 **and** :521-533 — two Java overloads.

    Python cannot overload on arity alone when the one-argument form's argument is also a
    `String`, so the caller's intent is carried by `_value_given`; `record_option(key)` and
    `record_option(key, value)` both read naturally and `record_option(key, None)` is the
    two-argument form with a null value, which is what `addQuotes` turns into `""`. The
    sentinel is explicit rather than `value is None` for exactly that case.

    **The one-argument form is the checkbox form** and it carries ij1's oddest arm: a `" "`
    key with no options yet *is* the options (`:523-524`), which is how an all-unchecked
    dialog records `run("Duplicate...", " ")` rather than `run("Duplicate...")`. Fifteen rows
    of `recorded-macros.tsv` show it.

    Neither form tests `recording_enabled()`. ij1 does not either (`:472`, `:521`) — the
    options accumulate on a static whether or not a window is open, and `save_command` is
    where the window is checked. `tools/command_effects.js:2424-2430` is the reading that
    found it, and it is why the instrument that produced `recorded-macros.tsv` had to open a
    window it never measured.
    """
    global command_options

    if key is None:                                                  # :473, :522
        return

    if not _value_given and value is None:
        # recordOption(String key), :521-533
        if command_options is None and key == " ":                   # :523-524
            command_options = " "
            return
        key = trim_key(key)                                          # :526
        check_for_duplicate(" " + key, "")                           # :527
        if command_options is None or command_options == " ":        # :528-529
            command_options = key
        else:
            command_options += " " + key                             # :531
        return

    # recordOption(String key, String value), :472-482
    key = fix_string(key)                                            # :474
    key = trim_key(key)                                              # :475
    value = add_quotes(value)                                        # :476
    check_for_duplicate(key + "=", value)                            # :477
    if command_options is None:                                      # :478-479
        command_options = key + "=" + value
    else:
        command_options += " " + key + "=" + value                   # :481


def record_option_value(key, value):
    """The two-argument `recordOption` under a name that cannot be mistaken for the other.

    `GenericDialog._record_option` is the only caller that must not fall into the checkbox
    form when a field's value happens to be `None`, and this is how it says so.
    """
    return record_option(key, value, _value_given=True)


def record_open(path):
    """recordOpen, Recorder.java:484-502 — the `open(path)` line `Open...` records.

    **The one writer that tests `record` as well as the gate** (`:485`), which is a
    difference without a distinction today because `recording_enabled()` already implies a
    window and the window sets the flag; it is transcribed because the day something clears
    the flag with the window open, this line and no other changes behaviour.
    """
    if not recording_enabled() or not recording or path is None:     # :485-486
        return
    path = fix_path(path)                                            # :487
    s = "imp = IJ.openImage" if script_output else "open"            # :488
    opening_lut = False                                              # :489
    if script_output:                                                # :490
        if is_text_or_table(path):                                   # :491-492
            s = "IJ.open"
        elif path.endswith(".lut"):                                  # :493-495
            s = "lut = Opener.openLut"
            opening_lut = True
    _append(f'{s}("{path}");\n')                                     # :498
    imp = WindowManager.current_image                                # :499
    if opening_lut and imp is not None and not imp.title.endswith(".lut"):   # :500-501
        _append("imp.setLut(lut);\n")


def record_path(key, path):
    """recordPath, Recorder.java:504-519 — `OpenDialog`/`SaveDialog`'s way into the options.

    Three things separate it from `record_option`: the one-shot `path_recording` flag, the
    `fix_path` rewrite, and a **duplicate test that returns instead of warning** (`:512-513`)
    — a path recorded twice under one key is silently dropped where a duplicate keyword is
    a dialog box.
    """
    global command_options, path_recording

    if key is None or not path_recording:                            # :505-508
        path_recording = True
        return
    key = trim_key(key)                                              # :509
    path = fix_path(path)                                            # :510
    path = add_quotes(path)                                          # :511
    if command_options is not None and (key + "=" + path) in command_options:
        return                                                       # :512-513
    check_for_duplicate(key + "=", path)                             # :514
    if command_options is None or command_options == " ":            # :515-516
        command_options = key + "=" + path
    else:
        command_options += " " + key + "=" + path                    # :518


def check_for_duplicate(key, value):
    """checkForDuplicate, Recorder.java:535-545 — **a dialog box, not an exception.**

    ij1 shows the user a message and records the duplicate anyway: the caller appends
    whatever this said. So the recorded string of a dialog with two fields whose trimmed
    labels collide is *wrong and written down*, and the message is the only signal. Kept as
    a message because making it an error here would make PyFiji refuse a string ij1 writes.
    """
    if (command_options is not None and command_name is not None
            and key in command_options
            and (value == "" or value not in command_options)):      # :536
        if key.endswith("="):                                        # :537
            key = key[:-1]
        IJ.show_message("Recorder",                                  # :538-543
                        "Duplicate keyword:\n \n"
                        f'    Command: "{command_name}"\n'
                        f'    Keyword: "{key}"\n'
                        f"    Value: {value}\n \n"
                        "Add an underscore to the corresponding label\n"
                        "in the dialog to make the first word unique.")


def append_new_image(hyperstack):
    """appendNewImage, Recorder.java:725-753 — `newImage(...)` out of the options string.

    The one arm of `save_command` that **re-parses** what `recordOption` just built, through
    `Macro.getValue` and with a trailing space appended (`:728`) so the last key is findable.
    `Hyperstack...`, `New Hyperstack...` and `Image...` are its three labels, and the first
    two are rows 2-3 and 74-75 of `recorded-macros.tsv`.
    """
    if not recording_enabled():                                      # :726-727
        return
    options = (get_command_options() or "") + " "                    # :728
    title = macro.get_value(options, "name", "Untitled")             # :730
    image_type = macro.get_value(options, "type", "8-bit")           # :731
    fill = macro.get_value(options, "fill", "")                      # :732
    if fill != "":                                                   # :733-734
        image_type = image_type + " " + fill.lower()
    if hyperstack:                                                   # :735
        mode = macro.get_value(options, "display", "")               # :736
        if mode != "":                                               # :737-738
            image_type = image_type + " " + mode.lower() + "-mode"
        if " label" in options:                                      # :739-740
            image_type = image_type + " label"
    width = int(float(macro.get_value(options, "width", "512")))     # :742
    height = int(float(macro.get_value(options, "height", "512")))   # :743
    d1 = ", " + str(int(float(macro.get_value(options, "slices", "1"))))     # :744
    d2 = d3 = ""                                                     # :745
    if hyperstack:                                                   # :746
        d1 = ", " + str(int(float(macro.get_value(options, "channels", "1"))))   # :747
        d2 = ", " + str(int(float(macro.get_value(options, "slices", "1"))))     # :748
        d3 = ", " + str(int(float(macro.get_value(options, "frames", "1"))))     # :749
    head = "imp = IJ.createImage" if script_output else "newImage"   # :751
    _append(f'{head}("{title}", "{image_type}", {width}, {height}{d1}{d2}{d3});\n')   # :752


def _color_rgb(color):
    """Unpack a `(r, g, b)` tuple or AWT-style Color (`get_red`/`get_green`/`get_blue`)."""
    if isinstance(color, (tuple, list)):
        return color[0], color[1], color[2]
    return color.get_red(), color.get_green(), color.get_blue()


def set_foreground_color(color):
    """setForegroundColor, Recorder.java:1005-1008."""
    global fg_color_set
    r, g, b = _color_rgb(color)
    record("setForegroundColor", r, g, b)
    fg_color_set = True                                              # :1007


def set_background_color(color):
    """setBackgroundColor, Recorder.java:1010-1013."""
    global bg_color_set
    r, g, b = _color_rgb(color)
    record("setBackgroundColor", r, g, b)
    bg_color_set = True                                              # :1012


def set_black_background():
    """setBlackBackground, Recorder.java:1015-1022.

    Writes `setOption("BlackBackground", true);` — which is exactly the line
    `recorded-macros.tsv:105-108` carries above `Convert to Mask` on both specimens, and the
    only `save_command` side effect that appears in the committed table.
    """
    global bb_set
    from pyfiji.ij1 import prefs

    bb = "true" if prefs.black_background() else "false"             # :1016
    if script_output:                                                # :1017-1018
        record_string(f"Prefs.blackBackground = {bb};\n")
    else:
        record_string(f'setOption("BlackBackground", {bb});\n')      # :1020
    bb_set = True                                                    # :1021


#: `:653`, the four labels whose recorded line is a **comment**. Each opens a non-modal
#: window, so a macro that replayed the line would leave the window open and the next command
#: would run against it; ij1 writes the line and comments it out rather than omitting it.
#: `recorded-macros.tsv:50-51` is `Brightness/Contrast...`, the one of the four the reference
#: drove.
COMMENTED_COMMANDS = ("Threshold...", "Fonts...", "Brightness/Contrast...",
                      "Channels Tool...")


def save_command():
    """saveCommand, Recorder.java:559-691 — the closing half of the bracket and the largest
    method in the class.

    **It is not a formatter.** Before it writes anything it renames two commands, turns a
    `Make Binary` on a single image into a `Convert to Mask`, supplies `slice` for
    `Fill`/`Clear`/`Draw`, and emits up to two *further* lines of its own
    (`setForegroundColor`, `setOption("BlackBackground", …)`). Then it chooses between
    thirteen output shapes.

    **The two clears at the end are outside the guard** (`:685-686`), so `commandName` and
    `commandOptions` do not survive a command even when the window was closed mid-run. That
    is the fact `tools/command_effects.js:2427-2430` had to discover to get a string out of
    ij1 at all: the statics are gone by the time the command returns and the text area is the
    only surviving copy.
    """
    global command_name, command_options, image_id

    name = command_name                                              # :560
    imp = WindowManager.current_image                                # :561
    if name is not None and recording_enabled():                     # :563
        name = _save_command_body(name, imp)
    command_name = None                                              # :685
    command_options = None                                           # :686
    if image_id != 0:                                                # :687
        from pyfiji.ij1 import image_plus

        image_plus.remove_image_listener(instance)                   # :688
        image_id = 0                                                 # :689


def _save_command_body(name, imp):
    """`:564-683`, the part under `saveCommand`'s one guard. Split out so the two
    unconditional clears above are visibly outside it, as `:685-686` are."""
    global command_options

    if name == "Duplicate Image...":                                 # :564-565
        name = "Duplicate..."
    if name == "Make Binary" and imp is not None and imp.stack_size() == 1:
        name = "Convert to Mask"                                     # :566-567
        command_options = None                                       # :568
    if command_options is None and name in ("Fill", "Clear", "Draw"):    # :570
        roi = imp.roi if imp is not None else None                   # :571
        if not (roi is not None and _is_text_roi(roi) and name == "Draw"):   # :572
            command_options = "slice"                                # :573
    if not fg_color_set and name in ("Fill", "Draw"):                # :575-576
        set_foreground_color(_toolbar_color("foreground"))
    elif not bg_color_set and name in ("Clear", "Clear Outside"):    # :577-578
        set_background_color(_toolbar_color("background"))
    if not bb_set and name in ("Convert to Mask", "Erode", "Dilate", "Skeletonize"):
        set_black_background()                                       # :579-581
    if name == "Add Shortcut by Name... ":                           # :582-583
        name = "Add Shortcut... "
    if command_options is not None:                                  # :584
        _save_with_options(name, imp)
    else:
        _save_without_options(name, imp)                             # :651
    return name


def _save_with_options(name, imp):
    """`:585-650` — the eleven shapes a command with recorded options can take."""
    global command_options

    if name == "Open..." or name == "URL...":                        # :585-586
        record_open(strip(command_options))
    elif name == "TIFF Virtual Stack..." and script_output:          # :587-590
        _append(f'imp = IJ.openVirtual("{strip(command_options)}");\n')
    elif is_save_as():                                               # :591
        if name.endswith("..."):                                     # :592-593
            name = name[:-3]
        if name == "Save":                                           # :594-595
            name = "Tiff"
        path = strip(command_options)                                # :596
        s = "IJ.saveAs(imp, " if script_output else "saveAs("        # :597
        _append(f'{s}"{name}", "{path}");\n')                        # :598
    elif name == "Image...":                                         # :599-600
        append_new_image(False)
    elif name in ("Hyperstack...", "New Hyperstack..."):             # :601-602
        append_new_image(True)
    elif name == "Set Slice...":                                     # :603-604
        head = "imp." if script_output else ""
        _append(f"{head}setSlice({strip(command_options)});\n")
    elif name == "Rename...":                                        # :605-606
        head = "imp.setTitle" if script_output else "rename"
        _append(f'{head}("{strip(command_options)}");\n')
    elif name == "Wand Tool...":                                     # :607-608
        _append(f'//run("{name}", "{command_options}");\n')
    elif name == "Results... " and ".txt" not in command_options:    # :609-610
        head = "IJ." if script_output else ""
        _append(f'{head}open("{strip(command_options)}");\n')
    elif name == "Results...":                                       # :611-612, Save As>Results
        pass
    elif name == "Run...":                                           # :613-614, Plugins>Macros>Run
        pass
    elif script_output and name == "Text Image... ":                 # :615-616
        pass
    else:
        _save_run_line(name, imp)                                    # :617-650


def _save_run_line(name, imp):
    """`:618-649`, the default shape — `run("Label", "options")` and two label-keyed edits.

    Both edits rewrite `commandOptions` **in place** before the line is written, so they are
    about the recorded text and not about what the command did. `Calibrate...`'s truncates a
    no-op calibration back to `function=None` (`:618-626`, and `recorded-macros.tsv:153-154`
    is the result); `Scale Bar...`'s deletes five defaults it considers noise (`:627-636`).
    """
    global command_options

    if name == "Calibrate...":                                       # :618
        if command_options.startswith("function=None unit=[Gray Value]"):    # :619-620
            command_options = command_options[:13]
        elif command_options.startswith("function=None"):            # :621
            index = command_options.find(" text1=")                  # :622
            if index > 0:                                            # :623-624
                command_options = command_options[:index]
    if name == "Scale Bar...":                                       # :627
        for noise in ("thickness=4 ", "location=[Lower Right] ", "font=14 ",
                      "color=White ", "background=None "):           # :628-632
            command_options = command_options.replace(noise, "")
        if "height=50" in command_options or "thickness=" in command_options:    # :633
            command_options = command_options.replace("horizontal ", "")     # :634
    prefix = "run("                                                  # :637
    if script_output:                                                # :638
        add_imp = image_updated or (WindowManager.current_image is not None
                                    and (name in ("Properties... ", "Fit Spline")
                                         or "save=" in command_options))      # :639-640
        if "open=" in command_options:                               # :641-642
            add_imp = False
        prefix = "IJ.run(imp, " if add_imp else "IJ.run("            # :643
    _append(f'{prefix}"{name}", "{command_options}");\n')            # :645
    if non_ascii(command_options):                                   # :646
        if "=" + MICRON_SYMBOL + "m" not in command_options:         # :647
            _append("  <<warning: the options string contains one or more "
                    "non-ascii characters>>\n")                      # :648


def _save_without_options(name, imp):
    """`:651-683` — the nine shapes a command with no recorded options can take."""
    roi = imp.roi if imp is not None else None                       # :652
    if name in COMMENTED_COMMANDS:                                   # :653
        head = "//IJ." if script_output else "//"
        _append(f'{head}run("{name}");\n')                           # :654
    elif name == "Start Animation [\\]":                             # :655-656
        _append('doCommand("Start Animation [\\\\]");\n')
    elif name == "Blobs":                                            # :657-658
        _append('run("Blobs (25K)");\n')
    elif name == "Split Channels" and script_output:                 # :659-663
        text = "channels = ChannelSplitter.split(imp);\n"
        if java_mode():
            text = "ImagePlus[] " + text
        _append(text)
    elif name == "Add to Manager":                                   # :664-665
        pass
    elif name == "Find Commands...":                                 # :666-667
        pass
    elif script_output and name == "Create Mask":                    # :668-669
        pass
    elif roi is not None and _is_text_roi(roi) and name in ("Draw", "Add Selection..."):
        # :670-671, `((TextRoi)roi).getMacroCode(name, imp)` — unreachable, see
        # `_is_text_roi`. The branch is transcribed so the `else` below is ij1's `else`.
        raise AssertionError("_is_text_roi is constantly False; see its docstring")
    else:
        if IJ.alt_key_down() and name in ("Open Next", "Plot Profile"):      # :673-674
            _append('setKeyDown("alt"); ')
        if script_output:                                            # :675
            add_imp = image_updated or (imp is not None and name in (
                "Select None", "Draw", "Fit Spline", "Add Selection..."))     # :676-677
            prefix = "IJ.run(imp, " if add_imp else "IJ.run("        # :678
            _append(f'{prefix}"{name}", "");\n')                     # :679
        else:
            _append(f'run("{name}");\n')                             # :681


def _is_text_roi(roi):
    """`roi instanceof TextRoi`, `saveCommand:572` and `:670` — **always false here.**

    `ij.gui.TextRoi` is 743 lines and `ij1/text_roi.py` transcribes **one method** of it
    (`updateBounds`) as module-level functions, by that file's own stated discipline: *"What
    a reopened overlay needs is a box, so this transcribes the method that computes one and
    stops."* There is no `TextRoi` class in this port, and therefore no `Roi` that could be
    an instance of one — so the predicate is not unbuilt, it is **answerable**, and the
    answer is `False` on every input this port can construct.

    That is a transcription with a consequence rather than a refusal, and the consequence is
    worth naming because it is two arms rather than one: a `Draw` with a text selection
    records `commandOptions = "slice"` where ij1 records nothing (`:572`), and a `Draw` or
    `Add Selection...` with one records a `run(...)` line where ij1 records the roi's own
    `getMacroCode` output (`:670-671`). Both become reachable on the day a `TextRoi` class
    arrives, and both are a line of this file rather than a ticket of their own.
    """
    return False                                                     # see above


def _toolbar_color(which):
    """`Toolbar.getForegroundColor()` / `getBackgroundColor()`, `saveCommand:576,578`."""
    from pyfiji.ij1 import toolbar

    if which == "foreground":                                        # :576
        return toolbar.FOREGROUND_COLOR
    return toolbar.BACKGROUND_COLOR                                  # :578


# `TextRoi.getMacroCode(name, imp)` (`saveCommand:671`) has **no function here and that is
# not an omission**: `_is_text_roi` answers `False` for every roi this port can build, so a
# refusal written for that arm could never be reached and `claim_audit.refusing_functions`
# would count a door nothing can open. The absence is named where it is decidable — in
# `_is_text_roi` — which is #301's rule read in the direction it is usually not: a refusal
# whose guard is a constant is not a smaller claim than a comment, it is a false one.


# ---------------------------------------------------------------------------
# The window's own members — Recorder.java:884-918, :968-999
# ---------------------------------------------------------------------------

def set_file_name(mode_name):
    """setFileName, Recorder.java:898-913 — **and it is what sets `scriptMode`.**

    `:900` is the statement: `scriptMode = !name.equals(modes[MACRO])`, so the recorder's
    whole output language is a function of the `Choice`'s selection and of nothing else. The
    three colour flags are cleared with it (`:911-912`), which is why switching language
    mid-session re-emits the `setForegroundColor` line.

    Returns the file name rather than writing a field, because the field is a widget's and
    `ij1/` has no widgets. `ui/recorder.py` is the one caller.
    """
    global script_output, fg_color_set, bg_color_set, bb_set

    script_output = mode_name != MODES[MACRO]                        # :900
    fg_color_set = bg_color_set = False                              # :911
    bb_set = False                                                   # :912
    return FILE_NAMES[mode_name]                                     # :901-910


def stored_mode(stored):
    """`:66-68` — the stored preference, with the `Plugin` migration applied.

    A value written by a version that called the fifth language *Plugin* becomes `Java`
    rather than falling through to the default, and a value that names no language at all
    falls through to `MODES[MACRO]` because `Choice.select` of an absent item is a no-op in
    AWT. Both arms are the window's, and both are here so a test can ask them without one.

    `None` is the third input and it is this port's: `Prefs.get(key, default)` folds the
    missing-key case into the default and `prefs.get_string` returns `None` for it, so the
    defaulting that is ij1's second argument happens here instead.
    """
    if stored == MODE_MIGRATED_FROM:                                 # :67
        return MODES[JAVA]
    return stored if stored in MODES else MODES[MACRO]               # :66, :68


def get_text():
    """getText, Recorder.java:997-999 — **empty when recording is disabled**, not None."""
    return text_area.get_text() if recording_enabled() else ""


def image_updated_by(imp):
    """imageUpdated, Recorder.java:915-918. `scriptMode`'s `IJ.run(imp, …)` turns on this."""
    global image_updated
    if imp.id == image_id:                                     # :916
        image_updated = True                                         # :917


def show_help():
    """showHelp, Recorder.java:968-987. One `IJ.showMessage` over one string."""
    IJ.show_message("Recorder", HELP_TEXT)


def macro_file_name(name):
    """`createMacro:833-837`, the **Macro**-mode arm of the name rewriting.

    *"if (!name.endsWith(\".txt\"))"* — strip whatever extension is there and append `.ijm`.
    So a field reading `Macro.ijm` becomes `Macro.ijm` again and one reading `Macro.txt` is
    left alone, which is ij1 keeping the one extension its own `Open...` filter knows.

    The four script arms (`:804-832`) rewrite the *text* as well as the name; three end in
    `ed.createMacro` and the fourth (Java) returns `create_plugin(text, name)`.
    """
    if name.endswith(".txt"):                                        # :834
        return name
    dot = name.rfind(".")                                            # :803
    if dot >= 0:                                                     # :835
        name = name[:dot]
    return name + ".ijm"                                             # :836


def create_macro(text, name, mode_name):
    """createMacro, Recorder.java:790-842 — the *Create* button, down to the `Editor` call.

    Returns `(editor_name, text)` for the caller to hand to `ui/editor.Editor.create_macro`,
    or `None` when there is nothing to create. `ui/recorder.py` is the one caller, and the
    split is `ij1/`'s standing one: the text and the name are arithmetic and the window is
    not.

    **Three statements of state at the end** (`:840-841`) and they are not bookkeeping:
    clearing the three colour flags means the *next* recorded `Fill` writes its
    `setForegroundColor` line again, so a macro created from the window starts a fresh
    colour context. A reader who dropped them would get a second macro silently missing a
    line the first one had.
    """
    if not recording_enabled():                                      # :791-792
        return None
    global fg_color_set, bg_color_set, bb_set

    if text is None or text == "":                                   # :794
        IJ.show_message("Recorder", NOTHING_RECORDED)                # :795
        return None                                                  # :796
    if script_output:                                                # :804
        text = _script_preamble(text, mode_name)
        dot = name.rfind(".")                                        # :803
        if dot >= 0:                                                 # :805
            name = name[:dot]
        if mode_name == MODES[JAVA]:                                 # :823-826
            name += ".java"                                          # :824
            # Return before :840-841 so fg_color_set, bg_color_set, and bb_set stay set.
            return create_plugin(text, name)                         # :825-826
        name += {MODES[BEANSHELL]: ".bsh", MODES[PYTHON]: ".py"}.get(mode_name, ".js")
    else:
        name = macro_file_name(name)                                 # :833-837
    fg_color_set = bg_color_set = False                              # :840
    bb_set = False                                                   # :841
    return name, text                                                # :839


def create_plugin(text, name):
    """createPlugin, Recorder.java:844-873 — pure-string Java plugin generation.

    Transcribes `Recorder.createPlugin` without opening a GUI window (so `ui/recorder.py`
    opens a single `Editor` from the returned `(name, source)` instead of duplicating one via
    `NewPlugin.create_plugin`). Formats the body through `new_plugin.plugin_source`
    (`NewPlugin.java:70, 114-128`) and applies `Editor.updateClassName`
    (`Editor.java:1361-1375`) starting from `"Converted_Macro.java"`.
    """
    from pyfiji.ij1 import new_plugin

    imp_declared = False                                             # :847
    lut_declared = False                                             # :848
    parts = []                                                       # :850
    for line in (tok for tok in text.split("\n") if tok):            # :845-852
        if len(line) > 3:                                            # :853
            parts.append("\t\t")                                     # :854
            if line.startswith("imp =") and not imp_declared:        # :855
                parts.append("ImagePlus ")                           # :856
                imp_declared = True                                  # :857
            if line.startswith("lut =") and not lut_declared:        # :859
                parts.append("LUT ")                                 # :860
                lut_declared = True                                  # :861
            parts.append(line)                                       # :863
            parts.append("\n")                                       # :864
    text2 = "".join(parts).replace("print", "IJ.log")                # :867-868
    source = new_plugin.plugin_source("Converted_Macro", text2)      # :869
    old_name = "Converted_Macro.java"                                # NewPlugin.java:70
    if "_" not in name:                                              # Editor.java:1362
        IJ.show_message(                                             # Editor.java:1363-1364
            "Plugin Editor",
            "Plugins without an underscore in their name will not\n"
            "be automatically installed when ImageJ is restarted.")
    if (old_name != name and old_name.endswith(".java")              # Editor.java:1365
            and name.endswith(".java")):
        old_stem = old_name[:-5]                                     # Editor.java:1367
        new_stem = name[:-5]                                         # Editor.java:1368
        decl = "public class "
        index = source.find(decl + old_stem)                         # Editor.java:1370
        if index >= 0:                                               # Editor.java:1371
            head = index + len(decl)                                 # Editor.java:1373
            source = source[:head] + new_stem + source[head + len(old_stem):]
    return name, source                                              # :872


def _script_preamble(text, mode_name):
    """`:806-822`, the five lines a script needs that a macro does not.

    Pure string work and transcribed whole, although nothing in this port can reach it until
    somebody picks a language: every line it can add is one `recordCall` or another would
    have written, and `recordCall` is `scriptMode`-only.
    """
    java = mode_name == MODES[JAVA]
    if "rm." in text:                                                # :806-809
        text = ("RoiManager " if java else "") + "rm = RoiManager.getRoiManager();\n" + text
    if "overlay.add" in text:                                        # :810-811
        text = ("Overlay " if java else "") + "overlay = new Overlay();\n" + text
    if (("imp." in text or "(imp" in text or "overlay.add" in text)
            and "IJ.openImage" not in text and "IJ.openVirtual" not in text
            and "IJ.createImage" not in text):                       # :812-814
        text = ("ImagePlus " if java else "") + "imp = IJ.getImage();\n" + text
    if "overlay.add" in text:                                        # :815-816
        text = text + "imp.setOverlay(overlay);\n"
    if ("imp =" in text and not ("IJ.getImage" in text or "IJ.saveAs" in text
                                 or "imp.close" in text)):           # :817-818
        text = text + "imp.show();\n"
    if mode_name == MODES[PYTHON]:                                   # :819-822
        text = text.replace("new ", "").replace("\n//", "\n#")
    return text


def selection_to_run(text, start, end):
    """`runCode:930-954` — the selection the *Run* button executes, as a `(start, end)` pair.

    **Three cases and the middle one is the whole feature.** A caret at the very start of
    the area (`start==0 and end==0`) is ij1 reading *nothing has been clicked* rather than
    *an empty selection at the top*, and it is an error (`:932-935`); a real selection runs
    as it is; and a **collapsed** caret is widened to the line containing it by walking back
    to the previous newline and forward to the next (`:936-954`). So a user who clicks
    anywhere in a recorded line and types Ctrl+R runs that line.

    Returns `None` for the error case, which `ui/recorder.py` turns into `IJ.error`. The
    walk is ij1's, including `:945-946`'s decrement — which is what stops a caret sitting
    *on* a newline from running the line after it as well.
    """
    if start == 0 and end == 0:                                      # :932
        return None
    if start == end:                                                 # :936
        while start > 0:                                             # :938-944
            start -= 1
            if text[start] == "\n":
                start += 1
                break
        if end < len(text) and text[end] == "\n":                    # :945-946
            end -= 1
        while end < len(text) - 1:                                   # :947-951
            end += 1
            if text[end] == "\n":
                break
    return start, end


def run_code(selected, name):
    """runCode, Recorder.java:924-966 — the *Run* button, once the selection is in hand.

    The dispatch is on the **Name field's suffix** and not on the mode (`:958-963`), which is
    ij1's and is observable: a field reading `Macro.js` reaches the JavaScript arm from a
    window whose `Choice` says `Macro`. Two of the four arms are `BUTTON_GAPS["Run"]` (JS
    and BeanShell/Java), Python (`.py`) dispatches to `Macro_Runner().run_python`, and the
    fourth is `IJ.runMacro(text, "")`, which this port has had since
    [#578](https://github.com/aseeber/PyFiji/issues/578) built the interpreter.
    """
    if instance is None or not recording_enabled():                  # :925-926
        return None
    if name is None:                                                 # :928-929
        return None
    if selected is None:                                             # :956-957
        return None
    if name.endswith("py"):                                          # :962-963
        from pyfiji.ij1.macro_runner import Macro_Runner

        return Macro_Runner().run_python(selected, "")
    for suffix in SCRIPT_SUFFIXES:                                   # :958-961
        if name.endswith(suffix):
            raise NotTranscribed(f"PyFiji has no {BUTTON_GAPS['Run']} yet")
    from pyfiji.ij1.interpreter import Interpreter

    return Interpreter().run_with_argument(selected, "")             # :965


def opened(window, text_sink):
    """`:55-59` and `:110-112` — the statements the constructor runs after `super`.

    Called by `ui/recorder.py` once the widgets exist, because the statics they set are
    `ij1/`'s and the widgets are `ui/`'s. The `instance!=null` guard above them (`:51-54`) is
    the window's own, as `line_width_adjuster`'s is.
    """
    global instance, text_area, recording, script_output, record_in_macros
    global fg_color_set, bg_color_set, bb_set

    WindowManager.add_window(window)                                 # :55
    instance = window                                                # :56
    text_area = text_sink                                            # :33, filled here
    recording = True                                                 # :57
    script_output = False                                            # :58
    record_in_macros = False                                         # :59
    fg_color_set = bg_color_set = False                              # :111
    bb_set = False                                                   # :112


def closed():
    """close, Recorder.java:989-995, minus `super.close()`.

    **Four statements and one of them is the row's whole state**: `record = false` is what
    stops every writer in this module, and `instance = null` is what stops them a second time
    through `recording_enabled`. `textArea` is *not* cleared by ij1 — the static keeps the
    dead widget — so `recording_enabled`'s second test is the instance and not the sink.
    This port clears it anyway and says so: a Qt widget kept past its window is a reference
    into a deleted C++ object, which is a crash where Java's is a leak.
    """
    global recording, command_name, instance, text_area

    recording = False                                                # :991
    not_recording_threads.clear()                                    # :992
    command_name = None                                              # :993
    instance = None                                                  # :994
    text_area = None                                                 # divergence, see above


# ---------------------------------------------------------------------------
# The row
# ---------------------------------------------------------------------------

class Recorder:
    """Recorder, Recorder.java:17-1029 — a `PlugInFrame` and three listeners
    (`ActionListener`, `ImageListener`, `ItemListener`, `:17`).

    **Two constructors and the click takes the pair**, `sync_windows.SyncWindows.run`'s
    shape: `IJ.runPlugIn` instantiates through the no-argument one (`:45-47`), whose whole
    body is `this(true)`, and the `boolean` constructor (`:49-113`) is where `super` is. The
    argument it forwards is `showFrame`, and `:108-109`'s `if (showFrame) show()` is the only
    statement it reaches — so ij1 has a way to build this object *without* a window, used by
    nothing in `ij/` and therefore not a second arm of this row. `tools/command_effects.js`
    uses it from outside, which is how #155's instrument recorded without measuring a window.

    `PlugInFrame.run(String)` is empty (`PlugInFrame.java:26-27`), so there is no `run` body
    to reach and the work is the construction. That is `frame_commands.Commands`' sentence
    and it is the sixth time this project has written it.
    """

    def run(self, arg):
        """The constructor, Recorder.java:45-113, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `frame_commands.Commands.run`'s reason: the
        door `executer` opens, and a refusal inside an object's initialisation is one a
        caller cannot catch as a row's answer.

        **The `instance` guard is ij1's `:51-54` and it returns before writing any field** —
        `line_width_adjuster`'s shape, and the one of the three spellings `sync_windows.py:94`
        compares that raises the existing window rather than building a second.
        """
        if instance is not None:                                     # :51
            WindowManager.to_front(instance)                         # :52
            return instance                                          # :53
        if show_listener is None:
            raise RuntimeError(
                "Recorder.run has no way to open a window: recorder.show_listener is unset. "
                "Install ui/main_window (the application does) or build a RecorderWindow "
                "directly (a test does).")
        return show_listener()                                       # :49-113


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:390`'s `macros06`, whose value is
#: `"Record...[u]"`: the bracket is the accelerator and `Menus.addPluginItem` strips it, which
#: is why the label is `Record...` and `Ctrl+U` is on the row.
#:
#: **One label, two paths.** `command-inventory.tsv` has it at `Plugins ▸ Macros ▸ Record...`
#: and at `<popup> ▸ Record...`, and one declaration answers both. Only the menu-bar path is
#: in the backlog: `command_survey.classify_row` files every `<popup>` row under *the popup
#: installer's* before it looks at the table at all, because a popup row answers through
#: `MacroInstaller.actionPerformed` and never reaches an `Executer`.
MENU_ROWS = {
    "Record...": "",                                     # IJ_Props.txt:390 macros06
}

#: The class that label runs — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = Recorder
