"""TRANSCRIPTION — ij/plugin/BatchProcessor.java, `Process > Batch > Macro... ` and
`Process > Batch > Virtual Stack...`.

482 lines, **two rows of one class**, told apart by one argument: `IJ_Props.txt`'s `batch03`
is bare and `batch04` is `ij.plugin.BatchProcessor("stack")`, and `run`'s first statement is
the test on it (`:66`). Everything after that is shared until the dialog.

WHERE BOTH ROWS STOP, AND IT IS WHERE THE SIBLING IN THIS SUBMENU STOPS AFTER ALL
================================================================================
`showDialog`'s second statement is `gd = GUI.newNonBlockingDialog("Batch Process")` (`:124`)
— the **one-argument** overload, which is a different method from the two-argument one #145
lifted three rows out of `MECHANISM_GAPS` on. That one branches on
`Prefs.nonBlockingFilterDialogs` and its else-arm is the plain `GenericDialog` PyFiji builds
(`GUI.java:286-293`). This one branches on `GraphicsEnvironment.isHeadless()` and its
else-arm is `new NonBlockingGenericDialog(title)` (`GUI.java:273-278`) — so on a desktop
there is no preference to point at.

**For six tickets that was where the refusal sat, and
[#536](https://github.com/aseeber/PyFiji/issues/536) built the arm.**
`gui.new_non_blocking_dialog_without_image` returns the subclass and
`ij1/non_blocking_generic_dialog.py` is the class, so `:124` runs here now and the two rows
walk one statement further — to `:125`'s `addPanels` and its `gd.addPanel`, which is
**exactly what `Convert...` waits on** (`ij1/batch_converter.py`) and what this module's
old text said they would reach if the constructor ever ran. The paragraph that stood here
said these two rows *"do not wait on what `Convert...` waits on"*; it was true of the port
and never of ij1, and the thing that made it true was one absent constructor.

A refusal is placed at the first absence. For these two that absence is no longer the
object's class but the first widget of the first panel that goes into it;
`docs/wayfinder/batch-rows.md` §4 and `non_blocking_generic_dialog`'s module docstring are
the two halves of the account.

**[#553](https://github.com/aseeber/PyFiji/issues/553) built `addPanel` and these two rows
did not move again**, which is the second time in seventeen tickets that a mechanism they
were filed under was paid without freeing them — and the sentence above is why it reads as
a confirmation rather than a surprise. *The first widget of the first panel* was always the
right place; what was wrong was the name on it. A `Panel` is a picture this port can now
make, and the widget inside it is a `Button` whose listener opens a folder chooser, so the
two rows re-file on `ij.io.DirectoryChooser` without the refusal moving one statement.

WHAT THE TWO COMMITTED CELLS DID, AND THEY DIFFER BY A CONJUNCT THAT IS DEAD IN THE SIBLING
==========================================================================================
`docs/wayfinder/command-effects.tsv:343-344`, each agreeing across both specimens:

    Macro...          log=Batch Processor: Please choose an input folder \\n
    Virtual Stack...  log=Batch Processor: There is no macro code in the text area \\n

both with `threw=java.lang.RuntimeException: Macro canceled`, which is `IJ.error`'s abort.
The reference's arm accepted the dialog in both — `ms_a=52` and `60` — and what separates the
two sentences is `run`'s own `virtualStack==null` tests. `Macro... ` takes `:81-93`, asks for
an input folder and has none. `Virtual Stack...` skips that block entirely, reaches `:97`'s
`!outputPath.equals("") && ...` with an empty output path, and **passes** — because the first
conjunct is false — landing on `:101`'s empty-macro test instead.

`ij.plugin.BatchConverter` writes the identical guard at `BatchConverter.java:44` and there
it is **dead**: that class returns for an empty output path four lines earlier. One conjunct,
live in one class and unreachable in the other, and it is the whole difference between the
two log lines the reference recorded. `docs/wayfinder/batch-rows.md` §5.

Both arms are transcribed in `process` below, which no click of either row can reach; the
dialog is the gap and the validation behind it is not, so `tests/test_batch_rows.py` §3
drives it and grades both cells to the byte.

NOT TRANSCRIBED
===============
* ~~`GenericDialog.addTextAreas` (`:134`)~~ — **built by
  [#562](https://github.com/aseeber/PyFiji/issues/562)**, so this dialog holds its macro and
  `:134` is no longer where a click stops. `frame_commands.py:65` declared the same call
  absent and is retired with it.
* ~~`addButtons` (`:135`, `:293-307`) — **where both rows stop now**, and the reason is
  the *Test* button rather than the panel … `:379-382`'s listener starts a thread that
  runs `process`, which is `PROCESSING_ABSENT` … `Open...` and `Save...` beside it *do*
  have doors (`IJ.openAsString`, `IJ.saveString`) and are built in `open`/`save`
  below.~~ — **built by [#605](https://github.com/aseeber/PyFiji/issues/605), and that
  paragraph was wrong twice over.**

  The listener does not run `process`. It runs `BatchProcessor.run()`, the `Runnable`
  at `:412-447`, which is a **different method** from `run(String)` whose tail `process`
  is; Java separates them by arity and this file had fused them. And `open`/`save` were
  not *"built below"* — there were no such methods in this module, and three lines
  further down the same block named `IJ.saveString` absent. Two false sentences thirty
  lines apart, one of them self-contradicting, and the cost of the pair was two menu rows.
  `add_buttons`' docstring is the full account.
* ~~`BatchProcessor.actionPerformed` (`:369-387`) and the `ij.io.DirectoryChooser` behind
  its first two arms~~ — the chooser was paid by
  [#561](https://github.com/aseeber/PyFiji/issues/561) and the remaining three arms by
  #605. All five are built and the method raises nothing.
* ~~`GenericDialog.setOKLabel` (`:136`) — the `Process` button.~~ — built by #561, one
  statement below the wall.
* ~~`GenericDialog.getNextText` (`:146`) and `getTextArea1` (`:117`)~~ — both built by
  #562 with the widget they read, and both reached by #605.
* `GenericDialog.getChoices` (`:137`) — **built by #605**, in `ij1/generic_dialog.py`,
  because `:138`'s `elementAt(1)` is an index into construction order and this class
  discarded both `addChoice` return values.
* `IJ.getScreenSize` (`:133`) — the read that chooses ten rows of text area or fifteen.
  `ij1/plot_window.py` declares the same absence. `SCREEN_SIZE_ABSENT`.
* `IJ.openAsString`'s empty-path chooser (`:390`) — **`ij1/ij.py`'s sentence and not
  this module's.** `open` below calls the method and the method refuses, which is one
  object for one absence; what changed here is that the arm has a caller for the first
  time, and #604's *"no caller in this tree reaches it"* was corrected in the same commit.
* ~~`itemStateChanged`'s insert (`:341-345`) and the fourteen bodies above it~~ —
  transcribed in `item_state_changed` and `open_macro_from_jar` (`:309-367`).
* `:380-382`'s thread — `TEST_THREAD_DIVERGENCE`, a divergence and not an absence.

WHAT RUNS, AND WHAT A CLICK ON EACH BUTTON SAYS
===============================================
Both rows run as of #605, and the batch processing loops (`processFolder`,
`processVirtualStack`, `runMacro`, `run_test`, and `IJ.saveString`) are wired via
`Interpreter.run_batch_macro` and `IJ.run`. A click lays the dialog out, a dismissal with
the defaults reproduces the committed cell, and each button answers for itself:

    Process           the OK button -- `process`
    Test              `run_test`; empty text area logs and returns, else runs macro on 1st image
    Open...           OPEN_TEXT_FILE_ABSENT, at its first statement
    Save...           reads the text area, then calls `IJ.save_string(macro, "")`
    Add macro code:   inserts the selected snippet (or `TimeStamp.ijm`) at caret; ignores `[Select from list]`
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import (
    folder_opener, generic_dialog, gui, image_stack, macro, open_dialog,
)
from pyfiji.ij1.batch_converter import (
    FOLDER_FIELD_COLUMNS, INPUT_LABEL, INPUT_WORD, OUTPUT_LABEL, OUTPUT_WORD, PANEL_HGAP,
    is_directory)
from pyfiji.ij1.batch_measure import file_list
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FILE_SEPARATOR, IJ, get_directory
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.results_table import open_as_string
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:16` — the file this class reads its macro out of and writes it back to, under
#: `IJ.getDirectory("macros")`. The reference install has none, which is what leaves `macro`
#: empty and is why `Virtual Stack...`'s cell says what it says.
MACRO_FILE_NAME = "BatchMacro.ijm"

#: `:17` — the eleven `Output_format:` choices. Identical to `batch_converter.FORMATS` and
#: declared separately for that module's stated reason: they are two literals in ij1.
FORMATS = (
    "TIFF", "8-bit TIFF", "JPEG", "GIF", "PNG", "PGM", "BMP", "FITS", "Text Image", "ZIP",
    "Raw",
)

#: `:20-36` — the `Add macro code:` choice. Fifteen entries, of which the first is a prompt
#: and the other fourteen name a canned snippet `itemStateChanged` (`:309-346`) inserts into
#: the text area. Declared whole because the list is the dialog's shape and because a reader
#: finding it absent could not tell a reading from an oversight; the snippets themselves are
#: behind two absences (the text area, and the choice's listener).
CODE = (
    "[Select from list]", "Add Border", "Convert to RGB", "Crop", "Gaussian Blur", "Invert",
    "Label", "Timestamp", "Max Dimension", "Measure", "Print Index and Title", "Resize",
    "Scale", "Show File Info", "Unsharp Mask",
)

#: `:124` — the dialog's title, and the key `Macro.getOptions` matches on.
DIALOG_TITLE = "Batch Process"

#: `:136` — `setOKLabel`'s argument. Not `DIALOG_TITLE`'s word and not `ERROR_TITLE`'s:
#: the dialog is *Batch Process*, the errors come from *Batch Processor*, and the button
#: says *Process*. Three spellings of one stem, one per widget, and they are kept apart
#: here so a reader cannot derive one from another.
PROCESS_LABEL = "Process"

#: `:38-51` — the help text, and `:139-140` shows the button **only** on the stack row.
#: Fourteen string concatenations in ij1 with no separator between them, so the value is
#: one line per source line joined end to end; a `"\n"` anywhere in here would be a
#: character `addHelp` never receives.
#:
#: Transcribed whole rather than named absent because `add_help` takes the string and
#: `Virtual Stack...`'s dialog has one more widget than `Macro... `'s on the strength of
#: it — a row's laid-out shape is the thing this project grades, and the shape differs.
HELP = (
    "<html>"
    "<h1>Process&gt;Batch&gt;Virtual Stack</h1>"
    "<font size=+1>"
    "This command runs macro code on each image in a virtual stack.<br>"
    "The processed images are saved in the <i>Output</i> folder,<br>"
    "in the specified <i>Format</i>, allowing them to be opened as a<br>"
    "virtual stack. Make sure the <i>Output</i> folder is empty<br>"
    "before clicking on <i>Process</i>.<br>"
    "<br>"
    "In the macro code, the 'i' (slice index) and 'n' (stack size) variables<br>"
    "are predefined. Call <i>setOption('SaveBatchOutput',false)</i> to<br>"
    "prevent the image currently being processed from being saved,<br>"
    "effectively removing it from the output virtual stack.<br> <br>"
    "</font>")

#: `:409` — `IJ.error`'s title on every one of this class's five arms. The dialog title one
#: line up is `Batch Process`; this is `Batch Processor`, which is what both committed log
#: lines begin with.
ERROR_TITLE = "Batch Processor"

#: `:429` — `Runnable.run`'s one log line, which is **not** an `error` and therefore not
#: prefixed with `ERROR_TITLE`. ij1 writes it with `IJ.log` directly (`:428-429`) and
#: only when `errorDisplayed` is clear, so the two ways this method can fail to get an
#: image report once between them rather than twice.
NULL_IMAGE_LOG = "IJ.openImage() returned null"

#: The five messages `error` is called with: `:69`, `:84`, `:90`, `:98`, `:102`. The second
#: and the fifth are the two the reference recorded.
NOT_A_STACK = "This command requires a stack or virtual stack."
NO_INPUT_FOLDER = "Please choose an input folder"
BAD_INPUT_FOLDER = "Input does not exist or is not a folder\n \n"
BAD_OUTPUT_FOLDER = "Output does not exist or is not a folder\n \n"
NO_MACRO_CODE = "There is no macro code in the text area"

#: `:395-396` — `open`'s sixth error arm and the only one of this class's that is not in
#: `error`'s five. `java.awt.TextArea` has no documented limit; 30000 is ij1's own number
#: and `Editor.java` uses the same one for the same reason.
MAX_MACRO_LENGTH = 30000
FILE_TOO_LARGE = "File is too large"

#: `:75` — `IJ.openAsString`'s failure marker, tested with `startsWith` and then sliced at 7.
#: `results_table.open_as_string` returns `"Error: file not found"` for a missing file
#: (`IJ.java:2233-2234`), which is the string this class meets on the reference install.
ERROR_PREFIX = "Error: "

#: `arg` for the second of the two rows, `IJ_Props.txt`'s `batch04`. The first carries none.
STACK_ARG = "stack"

#: ~~`_FACTORY` and `NOT_TRANSCRIBED_SENTENCES`~~ — **two per-label sentences from #340 to
#: [#561](https://github.com/aseeber/PyFiji/issues/561), and one shared object after it.**
#: The #553 spelling read:
#:
#:     "ij.io.DirectoryChooser, which the Buttons of this dialog's panels open:
#:      BatchProcessor.addPanels builds Input... and Output... with addActionListener(this)
#:      at :278 and :287 ... addPanels stops at the Button"
#:
#: with a per-label tail: `Macro... ` typed its folder into the first panel's field and
#: `Virtual Stack...` skipped that panel entirely, because `addPanels:276` tests
#: `virtualStack==null`. **That distinction was real and it is gone**, which is this ticket's
#: sharpest bookkeeping result: the two rows differed only while the wall stood *inside* the
#: conditional, and `:134`'s `gd.addTextAreas` is nine statements past the last line
#: `virtualStack` decides. So the re-file collapses two sentences into one object — the first
#: time in this tree a label pair has *converged* rather than split — and
#: `tests/test_non_blocking_generic_dialog.py` asserts the convergence where it used to
#: assert the difference.
#:
#: There is no constant here at all now: `MENU_GAPS` holds
#: `GenericDialog.TEXT_AREAS_ABSENT` itself, which is `ij1/calibrator.py`'s arrangement
#: (*"the widget raises, so this is the identity a helper buys, bought for free"*) and is
#: what makes the class door and the row door the **same object** rather than two equal
#: strings.

#: `:134`'s two literal arguments, and the one of them that is a ternary in ij1.
#:
#: `gd.addTextAreas(macro, null, screen.width<=600?10:15, 60)` — the row count depends on
#: `IJ.getScreenSize()`, which is `GUI.getScreenBounds()` (`IJ.java:2448-2451`) and has no
#: counterpart here: `gui.get_max_window_bounds` answers a *different* question (the work
#: area, minus the taskbar) and `ij1/` may name no Qt. **Declared rather than guessed**: 15
#: is the arm every desktop wider than 600 px takes, which is every display ADR 0001's target
#: can run on, and `add_text_areas` refuses either way so no laid-out dialog depends on it.
#: `SCREEN_SIZE_ABSENT` is the absence; this is the value the absence makes unreachable.
TEXT_AREA_ROWS = 15
TEXT_AREA_COLUMNS = 60

#: `:372` and `:376` — ij1's two **literal** chooser titles, where `BatchConverter.java:145-146`
#: builds the same two strings by concatenating `"Input"`/`"Output"` with `" Folder"`. Both
#: miss `IJ.java:1867-1903`'s fourteen named titles, which is what sends them to the chooser
#: rather than to a path expression. Declared rather than inlined so that
#: `tests/test_batch_rows.py` can hold the two spellings against each other: they are the one
#: pair in this submenu that could silently stop agreeing.
INPUT_FOLDER_TITLE = "Input Folder"
OUTPUT_FOLDER_TITLE = "Output Folder"

#: `:324`, `:348-367` — `/macros/TimeStamp.ijm` from the ImageJ jar, embedded so
#: `open_macro_from_jar("TimeStamp.ijm")` resolves without requiring `build/ij1src` on disk.
TIME_STAMP_MACRO = (
    "x=20; y=30; size=18;\n"
    "interval=1; //seconds\n"
    "i = floor(i*interval); // 'i' is the image index\n"
    'setFont("SansSerif", size, "antialiased");\n'
    'setColor("white");\n'
    's = ""+pad(floor(i/3600))+":"+pad(floor((i/60)%60))+":"+pad(i%60);\n'
    "drawString(s, x, y);\n"
    "function pad(n) {\n"
    "  str = toString(n);\n"
    '  if (lengthOf(str)==1) str="0"+str;\n'
    "  return str;\n"
    "}\n\n"
)

#: Embedded jar macro resources resolved by `open_macro_from_jar`.
JAR_MACROS = {
    "TimeStamp.ijm": TIME_STAMP_MACRO,
}

#: `:313-340` — the thirteen inline macro snippets `item_state_changed` inserts (`"Timestamp"`
#: loads `TimeStamp.ijm` via `open_macro_from_jar`, `CODE[0]` maps to `None`).
CODE_SNIPPETS = {
    "Convert to RGB": 'run("RGB Color");\n',                                            # :314
    "Measure": 'run("Measure");\n',                                                     # :316
    "Resize": 'run("Size...", "width=512 height=512 interpolation=Bicubic");\n',        # :318
    "Scale": (                                                                          # :320
        "scale=1.5;\nw=getWidth*scale; h=getHeight*scale;\n"
        'run("Size...", "width=w height=h interpolation=Bilinear");\n'
    ),
    "Label": (                                                                          # :322
        'setFont("SansSerif", 18, "antialiased");\nsetColor("red");\n'
        'drawString("Hello", 20, 30);\n'
    ),
    "Crop": (                                                                           # :326
        "makeRectangle(getWidth/4, getHeight/4, getWidth/2, getHeight/2);\n"
        'run("Crop");\n'
    ),
    "Add Border": (                                                                     # :328
        "border=25;\nw=getWidth+border*2; h=getHeight+border*2;\n"
        'run("Canvas Size...", "width=w height=h position=Center zero");\n'
    ),
    "Invert": 'run("Invert");\n',                                                       # :330
    "Gaussian Blur": 'run("Gaussian Blur...", "sigma=2");\n',                           # :332
    "Unsharp Mask": 'run("Unsharp Mask...", "radius=1 mask=0.60");\n',                  # :334
    "Show File Info": (                                                                 # :336
        "path=File.directory+File.name;\ndate=File.dateLastModified(path);\n"
        'size=File.length(path);\nprint(i+", "+getTitle+", "+date+", "+size);\n'
    ),
    "Max Dimension": (                                                                  # :338
        "max=2048;\nw=getWidth; h=getHeight;\nsize=maxOf(w,h);\nif (size>max) {\n"
        '  scale = max/size;\n  w*=scale; h*=scale;\n'
        '  run("Size...", "width=w height=h interpolation=Bicubic average");\n}'
    ),
    "Print Index and Title": (                                                          # :340
        'if (i==0) print("\\\\Clear"); print(IJ.pad(i,4)+": "+getTitle());\n'
    ),
}


def open_macro_from_jar(name):
    """openMacroFromJar(String), BatchProcessor.java:348-367."""
    from pyfiji.ij1.macro_runner import MACROS_DIR

    path = os.path.join(MACROS_DIR, name)
    if os.path.exists(path):                                  # :353-362
        try:
            with open(path, encoding="latin-1", newline="") as handle:
                return handle.read()
        except OSError:
            return None
    return JAR_MACROS.get(name)                               # :354

#: `:380-382` — the *Test* button's thread, and **the one PyFiji divergence this row
#: ships with.**
#:
#:     thread = new Thread(this, "BatchTest");
#:     thread.setPriority(Math.max(thread.getPriority()-2, Thread.MIN_PRIORITY));
#:     thread.start();
#:
#: ij1 runs the test two priorities below the caller so the non-blocking dialog stays
#: live while one image is opened and processed. `action_performed`'s *Test* arm calls
#: `run_test` **directly** instead, which is a divergence rather than an absence and is
#: declared here rather than raised.
#:
#: **What makes it unobservable is the guard one statement into `run_test`.** The only
#: arm a reader can reach without the interpreter is `:416-419`, the empty-macro test,
#: which logs and returns without touching an image — there is nothing for a dialog to
#: stay live *during*. Every arm where the thread would be visible is below `:432`'s
#: `runMacro`, which is `PROCESSING_ABSENT`. So the thread is owed on the day the
#: interpreter lands and costs nothing until then, and `ui/command_thread.py` is where
#: the marshalling for it already is.
TEST_THREAD_DIVERGENCE = (
    "BatchProcessor.java:380-382 starts the Test button's work on a background thread "
    "named BatchTest at two priorities below the caller; action_performed calls run_test "
    "directly.")


#: `:133`. Named because `TEXT_AREA_ROWS` above is otherwise a number with no provenance.
#:
#: **The last clause of the old sentence expired at
#: [#599](https://github.com/aseeber/PyFiji/issues/599)** and is replaced rather than
#: trimmed. It read *"the reading would have to arrive through a listener as the work area's
#: does"*, which is now a description of a listener that exists: `gui.screen_bounds` is the
#: un-shrunk rectangle, built for `ScreenGrabber.java:49`. What is still absent is two things
#: and neither is a toolkit read — the method on `IJ`, and the fact that `:2449` calls the
#: **no-argument** overload, which answers for the default screen device where this port's
#: seam answers for the main window's. On a one-monitor desktop those agree and on this one
#: they need not: `ij1/gui.py` records a second monitor at x=2560.
SCREEN_SIZE_ABSENT = (
    "IJ.getScreenSize() (IJ.java:2448-2451), which returns GUI.getScreenBounds()'s width and "
    "height -- the physical display rather than the work area gui.get_max_window_bounds "
    "answers for. PyFiji has held that rectangle since #599 for the main window's screen and "
    "this call takes the no-argument overload, which is the *default* screen device, so what "
    "is absent is the method and the component it does not pass. No row needs it: the one "
    "caller in this tree is :134's ternary, below a refusal")


def macro_path():
    """`IJ.getDirectory("macros")+MACRO_FILE_NAME`, `:73` — **including Java's null.**

    `IJ.getDirectory("macros")` is `Menus.getMacrosPath()` (`IJ.java:1870-1871`) and returns
    `null` for an installation with no macros tree, which `ij1/ij.py`'s `get_directory`
    transcribes as `None`. Java's `+` on a null reference does not throw: it appends the four
    characters `null`, so ij1 asks `openAsString` for `"nullBatchMacro.ijm"`, is told
    `"Error: file not found"`, shows that on the status bar and carries on with an empty
    macro. Python's `+` raises instead, so the concatenation is spelled out here rather than
    written inline — a transcription that let it raise would turn one of ij1's status lines
    into a traceback, which is `list_virtual_stack.file_exists`' finding on a different
    operator.
    """
    directory = get_directory("macros")                       # :73
    if directory is None:
        return "null" + MACRO_FILE_NAME                       # Java's String + null
    return directory + MACRO_FILE_NAME


def add_separator(path):
    """addSeparator(String), BatchProcessor.java:255-260.

        if (path.equals("")) return path;
        if (!(path.endsWith("/")||path.endsWith("\\\\")))
            path = path + File.separator;
        return path;

    **The empty string is returned untouched, and that is load-bearing for one of the two
    cells.** `Virtual Stack...` reaches `:95` with an empty output path; if this method added
    a separator, `:97`'s first conjunct would be true and the row's log line would be about a
    folder instead of about a macro. `ij.add_separator` is `IJ`'s own version of the same idea
    and differs (`IJ.java:1915-1922` returns `null` for `null` and appends `/`), so this is a
    second transcription rather than a call to that one — ij1 has two.
    """
    if path == "":                                            # :256
        return path
    if not (path.endswith("/") or path.endswith("\\")):       # :257-258
        return path + FILE_SEPARATOR                          # :258
    return path                                               # :259


def validate_format(format_name):
    """validateFormat(), BatchProcessor.java:262-271 — a membership test with a fallback.

        for (int i=0; i<formats.length; i++)
            if (format.equals(formats[i])) { validFormat = true; break; }
        if (!validFormat) format = formats[0];

    ij1's is a void that rewrites a static; this returns the value, because the static it
    rewrites is `Prefs.get("batch.format", formats[0])` (`:18`) and PyFiji reads no such
    preference — see `batch_converter.FORMAT_KEY`. The arm that matters is the fallback: a
    preferences file naming a format this build dropped selects `TIFF` rather than failing.
    """
    return format_name if format_name in FORMATS else FORMATS[0]   # :263-270


class BatchProcessor:
    """BatchProcessor, BatchProcessor.java:15-482. `PlugIn`, `ActionListener`, `ItemListener`
    and `Runnable` — four interfaces, and the last is the `Test` button's thread (`:413`).

    ~~*"The two `TextField`s are plain strings here"*~~ — as of
    [#561](https://github.com/aseeber/PyFiji/issues/561) they are `Cell`s,
    `batch_converter.BatchConverter`'s shape for its reason: `inputDir` and `outputDir`
    (`:56`) are the widgets `addPanels` builds, and `run` reads them with `getText()` at
    `:82` and `:94`. The two names are kept as the **seeds** `Prefs.get("batch.input", "")`
    supplies. Nothing in this class *reads* them back yet, because `showDialog` refuses nine
    statements further down — so the panels are built and no click gets past them, which is
    the difference between this row and `Convert...`.

    `virtual_stack` is `None` for `Macro... ` and the front image for `Virtual Stack...`;
    every one of `run`'s four branches is a test on it, which is how one class answers two
    rows without either label appearing in its body.
    """

    save_output = True                                        # :63

    def __init__(self):
        self.macro = ""                                       # :53
        self.test_image = 0                                   # :54
        self.virtual_stack = None                             # :59
        self.output_image = None                              # :60
        self.error_displayed = False                          # :61
        self.input_dir = ""                                   # :56, seeded from batch.input
        self.output_dir = ""                                  # :56, seeded from batch.output
        #: The `Cell`s `add_panels` builds, which in AWT are the widgets themselves
        #: (`:55-56`). `input`/`input_field` stay `None` for `Virtual Stack...`, because
        #: `:276` skips the first panel for a non-null `virtualStack` — the conditional that
        #: used to make this class's two refusals differ.
        self.input = self.output = None                       # :55
        #: `addButtons`' three, as of #605. The two whose ij1 name collides with a method
        #: of this class carry the suffix — `_save_cell`'s docstring is the rule.
        self.test = self.open_button = self.save_button = None            # :55
        self.input_field = self.output_field = None           # :56
        #: `:57` — the dialog, kept because four methods below `showDialog` read it back:
        #: `:117`, `:398`, `:403` and `:413`. It is `None` until `:124`, and every one of
        #: those four is reached from a widget that does not exist until then.
        self.gd = None                                        # :57
        self.format = validate_format(FORMATS[0])             # :18, :123
        self.filter = None                                    # :62

    def run(self, arg):
        """run(String), BatchProcessor.java:65-120 — the head of it, down to the dialog.

            if (arg.equals("stack")) {
                virtualStack = IJ.getImage();
                if (virtualStack.getStackSize()==1) { error(...); return; }
            }
            String macroPath = IJ.getDirectory("macros")+MACRO_FILE_NAME;
            macro = IJ.openAsString(macroPath);
            if (macro==null || macro.startsWith("Error: ")) { IJ.showStatus(...); macro = ""; }
            if (!showDialog()) return;

        **Everything above the dialog is transcribed and runs**, which is worth saying
        plainly because the row refuses: `IJ.getImage`, `ImagePlus.getStackSize`, `IJ.error`,
        the `macros` arm of `IJ.getDirectory`, `IJ.openAsString` and `IJ.showStatus` are all
        built, so a click reaches `:79` having already done four of ij1's nine statements and
        stops on the fifth.

        **`IJ.getImage()`'s no-image arm is a declared divergence and this is a caller of
        it.** ij1 aborts inside `getImage` and never returns (`IJ.java:1806-1816`); PyFiji
        returns `None` and leaves the test to the caller, which is the `return` below. The
        observable is the same either way — `noImage()` has already logged and set the abort
        flag.

        `IJ.openAsString` lives in `ij1/results_table.py` because `ResultsTable.open` was its
        first caller. This is its second, and the one shape that module transcribed — a path
        that is not empty — is the shape this one asks for.

        `ImagePlus.getStackSize` is `stack_size()` here, a method rather than ij1's getter
        name, which is this project's convention for a reader with no field behind it.
        """
        if arg == STACK_ARG:                                  # :66
            self.virtual_stack = IJ.get_image()               # :67
            if self.virtual_stack is None:
                return                                        # ij1 aborts inside getImage
            if self.virtual_stack.stack_size() == 1:          # :68
                self.error(NOT_A_STACK)                       # :69
                return                                        # :70
        path = macro_path()                                   # :73
        self.macro = open_as_string(path)                     # :74
        if self.macro is None or self.macro.startswith(ERROR_PREFIX):     # :75
            IJ.show_status(self.macro[len(ERROR_PREFIX):] + ": " + path)  # :76
            self.macro = ""                                   # :77
        if not self.show_dialog():                            # :79
            return
        # `:82` and `:94` read the two `TextField`s, and the dialog has now been shown,
        # so the field is what a reader typed or what a chooser wrote into it. The seeds
        # in `input_dir`/`output_dir` are what the widgets were *built* from and are not
        # read here — ij1 does not keep them at all. `input_field` is `None` on the stack
        # row, where `:81` keeps `:82` from running.
        self.process(                                         # :80-120
            self.input_field.text if self.input_field is not None else "",
            self.output_field.text)

    def show_dialog(self):
        """showDialog(), BatchProcessor.java:122-148.

            validateFormat();
            gd = GUI.newNonBlockingDialog("Batch Process");
            addPanels(gd);
            ...
            gd.addTextAreas(macro, null, screen.width<=600?10:15, 60);
            addButtons(gd);
            gd.setOKLabel("Process");

        ~~*"nine run and the tenth refuses … `addButtons` (`:135`) is where a click
        stops"*~~ — **all twenty-six statements run**, as of
        [#605](https://github.com/aseeber/PyFiji/issues/605), and four tickets of wall
        here end at once.

        **A wall that moves every ticket is a wall measured from the wrong side**, this
        method's own sentence from #562, and the last reading is what it was warning
        about: the obstacle at `:135` was never a widget, a panel or a binding. It was
        `generic_dialog.new_button`'s rule read one notch too strong — *may not be
        `None`* taken as *must have a door* — against a listener that had a door the
        whole time and a door nobody had looked at. See `add_buttons`.

        **`:131`'s `addStringField` is the one statement of this method the two rows take
        differently**, and it is below the panels rather than inside them. `:139-140`'s
        `addHelp` is the second and it is the other way round: the stack row gets the
        help button and the macro row does not, which is the only widget `Virtual
        Stack...`'s dialog has that `Macro... `'s has not.

        **`:137-138` is an index and not a reference.** `gd.getChoices()` hands back the
        vector `addChoice` appended to and `elementAt(1)` is *Add macro code:* — the
        second of the two this method built two statements apart and threw both return
        values away. `generic_dialog.get_choices` is the accessor and its docstring is
        why the saved reference is not used instead.

        **The read-backs at `:143-146` are in construction order and the middle one is
        conditional**, which is `GenericDialog`'s counter protocol: `getNextChoice` is
        called once for two choices, so *Add macro code:* is never read back at all — it
        reaches this class only through the listener. Skipping `getNextString` on the
        stack row is not an optimisation; the field is not there, and reading it would
        take the next row's value under the macro arm.
        """
        self.format = validate_format(self.format)            # :123
        self.gd = gd = gui.new_non_blocking_dialog_without_image(DIALOG_TITLE)   # :124
        self.add_panels(gd)                                   # :125
        gd.set_insets(15, 0, 5)                               # :126
        gd.add_choice("Output_format:", list(FORMATS), self.format)       # :127
        gd.set_insets(0, 0, 5)                                # :128
        gd.add_choice("Add macro code:", list(CODE), CODE[0])             # :129
        if self.virtual_stack is None:                        # :130
            gd.add_string_field("File name contains:", "", 10)            # :131
        gd.set_insets(15, 10, 0)                              # :132
        # `:133`'s `IJ.getScreenSize()` is `SCREEN_SIZE_ABSENT`; `TEXT_AREA_ROWS` is the
        # arm of `:134`'s ternary every display wider than 600 px takes.
        gd.add_text_areas(self.macro, None,                   # :134
                          TEXT_AREA_ROWS, TEXT_AREA_COLUMNS)
        self.add_buttons(gd)                                  # :135
        gd.set_ok_label(PROCESS_LABEL)                        # :136
        choices = gd.get_choices()                            # :137
        choice = choices[1]                                   # :138
        if self.virtual_stack is not None:                    # :139
            gd.add_help(HELP)                                 # :140
        choice.item_listener = self.item_state_changed        # :141
        gd.show_dialog()                                      # :142
        self.format = gd.get_next_choice()                    # :143
        if self.virtual_stack is None:                        # :144
            self.filter = gd.get_next_string()                # :145
        self.macro = gd.get_next_text()                       # :146
        # `was_canceled` is a **property** here and `wasCanceled()` is a method in ij1 —
        # the trap #598 found in `distribution.py:72`, where the parentheses had stood
        # since #301 above a refusal that kept anything from executing the line. It cost
        # one `TypeError` here too, on the first drive after the wall came down, which is
        # that finding a second time: a row that refuses past a defect is a row whose
        # statements above the refusal are unchecked, and this method had eleven of them.
        return not gd.was_canceled                            # :147

    def add_panels(self, gd):
        """addPanels(GenericDialog), BatchProcessor.java:273-292 — **built, and conditional.**

        Two panels where `BatchConverter.addPanels` has two unconditionally: `:276-283` builds
        the input row **only** when `virtualStack==null`, so `Macro... ` reaches `gd.addPanel`
        at `:282` and `Virtual Stack...` reaches it first at `:291`.

        ~~*"The conditional is what makes the two rows' sentences differ and it is now one
        statement away from mattering"*~~ — it mattered for exactly one ticket. With the wall
        at `:134`, nine statements past the last line `virtualStack` decides, both rows stop
        at the same statement and the two sentences collapse into one object. What the
        conditional still decides is **the dialog's shape**: the stack row's Batch Process
        has one folder row where the macro row's has two, and that is now a laid-out
        difference rather than a difference between two refusal strings.

        `p` is reassigned at `:284` in ij1 whether or not the first panel was built, so the
        output panel is always a fresh `Panel` — transcribed as two separate `new_panel`
        calls, which is what a reassignment in a language without references looks like.
        """
        if self.virtual_stack is None:                        # :276
            gd.add_panel(generic_dialog.new_panel(            # :274-275, :279, :281
                [self._input_cell(), self._input_field()],
                align=generic_dialog.CENTER,
                hgap=PANEL_HGAP, vgap=0))                     # :282
        gd.add_panel(generic_dialog.new_panel(                # :284-285, :288, :290
            [self._output_cell(), self._output_field()],
            align=generic_dialog.CENTER,
            hgap=PANEL_HGAP, vgap=0))                         # :291

    def _input_cell(self):
        """`:277-278` — the button and its listener. `BatchConverter._input_cell`'s shape."""
        self.input = generic_dialog.new_button(               # :277-278
            INPUT_LABEL, lambda: self.action_performed(INPUT_WORD))
        return self.input

    def _input_field(self):
        """`:280` — `new TextField(Prefs.get("batch.input", ""), 45)`."""
        self.input_field = generic_dialog.new_text_field(     # :280
            self.input_dir, FOLDER_FIELD_COLUMNS)
        return self.input_field

    def _output_cell(self):
        """`:286-287` — the second button, the second listener."""
        self.output = generic_dialog.new_button(              # :286-287
            OUTPUT_LABEL, lambda: self.action_performed(OUTPUT_WORD))
        return self.output

    def _output_field(self):
        """`:289` — `new TextField(Prefs.get("batch.output", ""), 45)`."""
        self.output_field = generic_dialog.new_text_field(    # :289
            self.output_dir, FOLDER_FIELD_COLUMNS)
        return self.output_field

    #: `:297`, `:300`, `:303` — the three button labels `addButtons` builds, and the three
    #: words `actionPerformed:379-386` dispatches on. `OPEN_LABEL` and `SAVE_LABEL` are
    #: `Convolver`'s and `Calibrator`'s strings again, re-declared here for
    #: `batch_converter.INPUT_WORD`'s reason — two literals in ij1 stay two here — and
    #: `tests/test_batch_rows.py` holds the three spellings against those modules'.
    TEST_LABEL = "Test"
    OPEN_LABEL = "Open..."
    SAVE_LABEL = "Save..."

    #: The three words `action_performed` dispatches on, where ij1 compares the event's
    #: source against three `Button` fields (`:379`, `:383`, `:385`). `INPUT_WORD` and
    #: `OUTPUT_WORD` come from `batch_converter`; these three are this class's.
    TEST_WORD = "test"
    OPEN_WORD = "open"
    SAVE_WORD = "save"

    def add_buttons(self, gd):
        """addButtons(GenericDialog), BatchProcessor.java:294-307 — **built.**

            Panel p = new Panel();
            p.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
            test = new Button("Test");   test.addActionListener(this);   p.add(test);
            open = new Button("Open..."); open.addActionListener(this);  p.add(open);
            save = new Button("Save..."); save.addActionListener(this);  p.add(save);
            gd.addPanel(p);

        Fourteen statements, the same shape as `add_panels`' two panels, and for four
        tickets it was a refusal. **The reason was a misreading, and the misreading was
        of this port rather than of ij1.**

        ~~*"The `Test` button does not [have a door]. `:379-382` … re-enters `run` and
        therefore `process`, so its listener's whole body is `PROCESSING_ABSENT`."*~~

        **`:380`'s thread does not run `process`. It runs `BatchProcessor.run()` — the
        `Runnable`, `:412-447` — which is a different method from `run(String)` whose
        tail `process` is.** Java tells the two apart by arity and Python cannot, which
        is how one name came to stand for both here; `run_test` below is the second one,
        named off `:380`'s own `"BatchTest"`. And the two were easy to confuse for a
        second reason that is ij1's: `:417` and `:102` call `error` with the **same
        string**, `NO_MACRO_CODE`, so the one observable the port had of either method
        was identical.

        What `run_test` does first (`:415-419`) is read the text area and return on an
        empty macro. On the state both committed cells describe — no `BatchMacro.ijm`,
        so `macro` is `""` — that is the *whole* of a *Test* click, and it reaches
        nothing. `runBatchMacro` sits below it at `:432` exactly as it sits below
        `process` at `:105`: behind guards, not in front of them.

        **So the button had a door, and the rule that was quoted against it says
        something else.** `generic_dialog.new_button` requires `action` not to be `None`,
        because a button that draws and does nothing is worse than a refusal (ADR 0018
        §2). A callable that raises `NotTranscribed` by name *is* the refusal that rule
        prefers. Reading *no `None`* as *no refusal* cost this submenu two running rows,
        and `Cell.action`'s docstring and `_caller_action`'s now say so from the other
        end — along with the thing that made the strong reading look prudent, which was
        real: `ui/generic_dialog._caller_action` had no handler, so a refusing listener
        would have unwound into Qt's event loop. AWT's `EventDispatchThread` catches
        exactly that, and now so does this port.

        All three buttons therefore bind, and each reaches its own first absence rather
        than the panel's: *Test* to `PROCESSING_ABSENT` under two guards, *Open...* to
        `OPEN_TEXT_FILE_ABSENT` at its first statement, *Save...* to
        `SAVE_STRING_ABSENT` at its last. Three buttons, three sentences, where one
        sentence used to stand for the dialog.
        """
        gd.add_panel(generic_dialog.new_panel(                # :295-296, :299, :302, :305
            [self._test_cell(), self._open_cell(), self._save_cell()],
            align=generic_dialog.CENTER,
            hgap=PANEL_HGAP, vgap=0))                         # :306

    def _test_cell(self):
        """`:297-298` — the button and its listener. `_input_cell`'s shape.

        The binding is `action_performed`, not `run_test`, because ij1's `:379-382` is an
        arm of `actionPerformed` and the thread it starts is a statement of that arm. A
        binding straight to `run_test` would have put `TEST_THREAD_DIVERGENCE` somewhere
        no reader of `actionPerformed` would find it.
        """
        self.test = generic_dialog.new_button(                # :297-298
            self.TEST_LABEL, lambda: self.action_performed(self.TEST_WORD))
        return self.test

    def _open_cell(self):
        """`:300-301` — the second button, the second listener. See `_test_cell`."""
        self.open_button = generic_dialog.new_button(         # :300-301
            self.OPEN_LABEL, lambda: self.action_performed(self.OPEN_WORD))
        return self.open_button

    def _save_cell(self):
        """`:303-304` — the third. **The field is `open_button`/`save_button` and the
        method is `open`/`save`**, which is #597's rule a fifth time and the second kind
        of collision it has had to settle: ij1's `open` and `save` are a `Button` field
        (`:55`) *and* a method (`:389`, `:402`) and Python has one namespace for both. As
        everywhere else in this tree the method keeps ij1's name and the field is
        renamed — here with a suffix rather than an underscore, because these two are not
        private and `_test_cell` above hands them out.
        """
        self.save_button = generic_dialog.new_button(         # :303-304
            self.SAVE_LABEL, lambda: self.action_performed(self.SAVE_WORD))
        return self.save_button

    def action_performed(self, which):
        """actionPerformed(ActionEvent), BatchProcessor.java:369-387 — **the two folder arms.**

            if (source==input) { String path = IJ.getDirectory("Input Folder"); ... }
            else if (source==output) { String path = IJ.getDirectory("Output Folder"); ... }
            else if (source==test) { thread = new Thread(this, "BatchTest"); ... }
            else if (source==open) open();
            else if (source==save) save();

        ~~*"Five arms and two are built"*~~ — **five and five**, as of
        [#605](https://github.com/aseeber/PyFiji/issues/605). The other three are
        `addButtons`' buttons, which that method now builds; each of the three reaches
        its own absence rather than this method's, so `action_performed` itself is
        complete and nothing in it raises.

        ij1's five-way `if` chain on `e.getSource()` is a closure per button here, for
        `generic_dialog.new_button`'s stated reason. The title is still built at click time
        from the word, so `IJ.getDirectory("Input Folder")` and `("Output Folder")` — both
        outside `IJ.java:1867-1903`'s fourteen, so both open the chooser.

        **The `else` on the first two arms is now an `elif`**, which it had to be the
        moment a third word existed: with two buttons the `else` could not be reached by
        anything but *Output...*, and with five it would have swallowed *Test*. That is
        the shape a two-arm transcription of a five-arm chain leaves behind, and it is
        worth naming because the arms were added by the same ticket that found the
        chain's reading wrong — a closure-per-button design makes an unreachable `else`
        look safe, right up to the point where somebody binds a third closure.

        **The *Test* arm is `TEST_THREAD_DIVERGENCE`**: ij1's three statements are a
        thread and this is a call. See that constant for why nothing observable turns on
        it today.

        **Unlike `BatchConverter`'s, this listener writes the field and nothing else**: there
        is no `s` to derive, because ij1 spells the two titles as **literals** here (`:372`,
        `:376`) where the converter concatenates `s + " Folder"` (`:145-146`). Two classes,
        one gesture, two spellings of the same two strings — and `INPUT_FOLDER_TITLE` below
        is the pair that would stop agreeing first, which is why
        `tests/test_batch_rows.py` asserts the two spellings against each other rather than
        against a literal of its own.
        """
        if which == INPUT_WORD:                               # :371
            path = get_directory(INPUT_FOLDER_TITLE)          # :372
            if path is None:                                  # :373
                return
            self.input_dir = path                             # :374
            self.input_field.text = path
        elif which == OUTPUT_WORD:                            # :375
            path = get_directory(OUTPUT_FOLDER_TITLE)         # :376
            if path is None:                                  # :377
                return
            self.output_dir = path                            # :378
            self.output_field.text = path
        elif which == self.TEST_WORD:                         # :379
            self.run_test()                                   # :380-382
        elif which == self.OPEN_WORD:                         # :383
            self.open()                                       # :384
        else:                                                 # :385
            self.save()                                       # :386

    def open(self):
        """open(), BatchProcessor.java:389-400 — **its first statement is the absence.**

            String text = IJ.openAsString("");
            if (text==null) return;
            if (text.startsWith("Error: ")) error(text.substring(7));
            else {
                if (text.length()>30000) error("File is too large");
                else gd.getTextArea1().setText(text);
            }

        Everything from `:391` down is transcribable with what this tree has — the null
        test is the reader cancelling the chooser, `ERROR_PREFIX` and its slice at 7 are
        already a constant of this module, and `gd.get_text_area1().text = text` is the
        write `Convolver.open` and `Calibrator.open` make. What is not here is `:390`'s
        **empty path**, which is the one branch of `IJ.openAsString` that opens a chooser
        instead of reading a file.

        **`IJ.open_as_string` refuses it by name and this method does not restate it**,
        which is the whole reason the call is written out rather than replaced by a
        raiser of this module's own: the absence is one method's, it already has one
        sentence (`ij1/ij.py`, named at #604), and a second spelling here would be two
        objects for one gap. The one thing this landing changes about it is reach —
        #604 wrote *"no caller in this tree reaches it"* and this button is that caller,
        so the clause was corrected in `ij.py` rather than left to go stale.

        Nothing below `:390` is written, because nothing below it can run without a
        `text`: four branches under a value that cannot be obtained are four branches no
        test could drive.
        """
        text = IJ.open_as_string("")                          # :390
        if text is None:                                      # :391
            return
        if text.startswith(ERROR_PREFIX):                     # :392
            self.error(text[len(ERROR_PREFIX):])              # :393
        elif len(text) > MAX_MACRO_LENGTH:                    # :394-395
            self.error(FILE_TOO_LARGE)                        # :396
        else:
            self.gd.get_text_area1().text = text              # :398

    def save(self):
        """save(), BatchProcessor.java:402-406.

            macro = gd.getTextArea1().getText();
            if (!macro.equals("")) IJ.saveString(macro, "");

        **Two statements and the first one runs**, which is the difference between this
        and `open` above: the read is `get_text_area1().text` and it lands in the field,
        so a *Save...* on an empty text area is a complete round trip that writes nothing
        and refuses nothing — ij1's own guard, transcribed, doing ij1's own work.

        It is also a **side effect the refusal does not undo**: `:403` assigns `macro`
        before `:404` tests it, so a reader who edits the text area, presses *Save...*
        and dismisses the resulting refusal has moved this object's `macro` field. ij1
        does the same thing, and it matters here because `process` reads that field at
        `:101`.
        """
        self.macro = self.gd.get_text_area1().text            # :403
        if self.macro != "":                                  # :404
            IJ.save_string(self.macro, "")                    # :405

    def item_state_changed(self, event=None):
        """itemStateChanged(ItemEvent), BatchProcessor.java:309-346."""
        choice = generic_dialog.event_source(event)           # :310
        if choice is None or not hasattr(choice, "items"):
            choice = self.gd.get_choices()[1]                 # :137-138
        item = choice.items[choice.selected]                  # :311
        if item == "Timestamp":                               # :323-324
            code = open_macro_from_jar("TimeStamp.ijm")
        else:
            code = CODE_SNIPPETS.get(item)                    # :312-340
        if code is not None:                                  # :341
            ta = self.gd.get_text_area1()                     # :342
            ta.insert(code, ta.get_caret_position())          # :343

    def run_test(self):
        """run(), BatchProcessor.java:412-447 — **the `Runnable`, and not `run(String)`.**"""
        ta = self.gd.get_text_area1()                         # :413
        macro_text = ta.text                                  # :415
        if macro_text == "":                                  # :416
            self.error(NO_MACRO_CODE)                         # :417
            return                                            # :418
        self.error_displayed = False
        IJ.redirect_error_messages(True)                      # :421
        try:
            if self.virtual_stack is not None:                # :422
                imp = self.get_virtual_stack_image()          # :423
            else:                                             # :424
                imp = self.get_folder_image()                 # :425
        finally:
            IJ.redirect_error_messages(False)                 # :426
        if imp is None:                                       # :427
            if not self.error_displayed:                      # :428
                IJ.log(NULL_IMAGE_LOG)                        # :429
            return                                            # :430
        self.run_macro("i=0;" + macro_text, imp)              # :432
        if self.test_image != 0:                              # :434
            imp2 = WindowManager.get_image(self.test_image)   # :435
            if imp2 is not None:                              # :436
                imp2.changes = False                          # :439
                imp2.close()                                  # :440
        imp.show()                                            # :443
        self.test_image = imp.id                              # :446

    def get_virtual_stack_image(self):
        """getVirtualStackImage(), BatchProcessor.java:449-453."""
        imp = self.virtual_stack.create_image_plus()          # :450
        ip = self.virtual_stack.processor()                   # :451
        imp.set_processor("", np.array(ip.pixels, copy=True), ip.image_type)
        return imp                                            # :452

    def get_folder_image(self):
        """getFolderImage(), BatchProcessor.java:455-470."""
        input_path = (self.input_field.text
                      if self.input_field is not None else self.input_dir)  # :456
        input_path = add_separator(input_path)                # :457
        if not is_directory(input_path):                      # :458-459
            self.error(BAD_INPUT_FOLDER + input_path)         # :460
            self.error_displayed = True                       # :461
            return None                                       # :462
        listing = file_list(input_path)                       # :464
        if not listing:
            return None
        name = listing[0]                                     # :465
        if name.startswith(".") and len(listing) > 1:         # :466
            name = listing[1]
        path = os.path.join(input_path, name)                 # :467
        self.set_dir_and_name(path)                           # :468
        return IJ.open_image(path)                            # :469

    def set_dir_and_name(self, path):
        """setDirAndName(String), BatchProcessor.java:472-476."""
        parent = os.path.dirname(os.path.abspath(path))
        open_dialog.set_last_directory(add_separator(parent)) # :474
        open_dialog.set_last_name(os.path.basename(path))     # :475

    @staticmethod
    def save_output_option(b):
        """saveOutput(boolean), BatchProcessor.java:478-480."""
        BatchProcessor.save_output = bool(b)

    def error(self, msg):
        """error(String), BatchProcessor.java:408-410 — `IJ.error("Batch Processor", msg)`.

        A one-line private wrapper, transcribed as a method rather than inlined because all
        five of this class's error arms go through it and the title is therefore stated once.
        `errorDisplayed` (`:61`) is set by `get_folder_image` (`:461`).
        """
        IJ.error(ERROR_TITLE, msg)                            # :409

    @staticmethod
    def pad(n):
        """pad(int), BatchProcessor.java:180-185."""
        s = str(n)                                            # :181
        while len(s) < 5:                                     # :182
            s = "0" + s                                       # :183
        return s                                              # :184

    def process_virtual_stack(self, output_path):
        """processVirtualStack(String), BatchProcessor.java:150-178."""
        stack = image_stack.stack_of(self.virtual_stack)      # :151
        n = stack.size()                                      # :152
        index = 0                                             # :153
        for i in range(1, n + 1):                             # :154
            if IJ.escape_pressed():                           # :155
                break
            IJ.show_progress_index(i, n)                      # :156
            ip = stack.get_processor(i)                       # :157
            if ip is None:                                    # :158
                return
            imp = ImagePlus(f"{i}/{stack.size()}", ip.pixels, ip.image_type)  # :159
            if self.macro != "":                              # :160
                idx = index
                index += 1
                if not self.run_macro(f"i={idx};n={n};{self.macro}", imp):  # :161
                    break                                     # :162
            if BatchProcessor.save_output and output_path != "":  # :164
                if self.format == "8-bit TIFF" or self.format == "GIF":  # :165
                    if imp.bit_depth() == 24:                 # :166
                        IJ.run(imp, "8-bit Color", "number=256")  # :167
                    else:                                     # :168
                        IJ.run(imp, "8-bit", "")              # :169
                IJ.save_as(imp, self.format,
                           os.path.join(output_path, self.pad(i)))  # :171
            BatchProcessor.save_output = True                 # :173
            imp.close()                                       # :174
        if output_path is not None and output_path != "":     # :176
            IJ.run("Image Sequence...", f"open=[{output_path}] use")  # :177

    def process_folder(self, input_path, output_path):
        """processFolder(String, String), BatchProcessor.java:188-236."""
        listing = file_list(input_path)                       # :189
        listing = folder_opener.get_filtered_list(            # :190
            listing, self.filter, "Batch Processor")
        if listing is None:                                   # :191
            return                                            # :192
        folder_opener.sort(listing)                           # :193
        index = 0                                             # :194
        starting_count = WindowManager.get_image_count()      # :195
        for i, name in enumerate(listing):                    # :196
            if IJ.escape_pressed():                           # :197
                break
            path = os.path.join(input_path, name)             # :198
            if is_directory(path):                            # :200
                continue                                      # :201
            if (name.startswith(".") or name.endswith(".avi")
                    or name.endswith(".AVI") or name == "Thumbs.db"):  # :202
                continue                                      # :203
            IJ.show_progress_index(i + 1, len(listing))       # :204
            IJ.redirect_error_messages(True)                  # :205
            try:
                imp = IJ.open_image(path)                     # :206
            finally:
                IJ.redirect_error_messages(False)             # :207
            if imp is None and WindowManager.get_image_count() > starting_count:  # :208
                imp = WindowManager.current_image             # :209
            if imp is None:                                   # :212
                IJ.log(f"openImage() and openUsingBioFormats() returned null: {path}")
                continue                                      # :214
            if self.macro != "":                              # :216
                self.output_image = None                      # :217
                idx = index
                index += 1
                if not self.run_macro(f"i={idx};{self.macro}", imp):  # :218
                    break                                     # :219
            if BatchProcessor.save_output and output_path != "":  # :221
                if self.format == "8-bit TIFF" or self.format == "GIF":  # :222
                    if imp.bit_depth() == 24:                 # :223
                        IJ.run(imp, "8-bit Color", "number=256")  # :224
                    else:                                     # :225
                        IJ.run(imp, "8-bit", "")              # :226
                if self.output_image is not None and self.output_image is not imp:  # :228
                    IJ.save_as(self.output_image, self.format,
                               os.path.join(output_path, name))  # :229
                else:                                         # :230
                    IJ.save_as(imp, self.format,
                               os.path.join(output_path, name))  # :231
            BatchProcessor.save_output = True                 # :233
            imp.close()                                       # :234

    def run_macro(self, macro_text, imp):
        """runMacro(String, ImagePlus), BatchProcessor.java:238-253."""
        WindowManager.set_temp_current_image(imp)             # :239
        interp = Interpreter()                                # :240
        try:                                                  # :241
            self.output_image = interp.run_batch_macro(macro_text, imp)  # :242
        except NotTranscribed:
            raise
        except Exception as exc:                              # :243
            interp.abort_macro()                              # :244
            msg = str(exc)                                    # :245
            if not (isinstance(exc, RuntimeError) and msg == macro.MACRO_CANCELED):  # :246
                IJ.handle_exception(exc)                      # :247
            return False                                      # :248
        finally:                                              # :249
            WindowManager.set_temp_current_image(None)        # :250
        return True                                           # :252

    def process(self, input_path, output_path):
        """run's tail, BatchProcessor.java:80-120 — validation arms and batch dispatch.

        Reached with the two strings the dialog's fields would have held, as
        `batch_converter.BatchConverter.convert` is and for the same reason. Both of this
        class's committed cells are arms of this method and `tests/test_batch_rows.py` §3
        grades both.

        **`:97`'s `!outputPath.equals("")` is live here and dead in the sibling class**, which
        is this ticket's finding and is argued in the module docstring: an empty output folder
        is legal for a batch macro — `processFolder` (`:188-236`) simply saves nothing — and
        is not legal for a batch convert, whose whole purpose is the write.
        """
        if self.virtual_stack is None:                        # :81
            # `:82`'s `inputPath = inputDir.getText()` is this method's parameter — see the
            # class docstring on the two `TextField`s.
            if input_path == "":                              # :83
                self.error(NO_INPUT_FOLDER)                   # :84
                return                                        # :85
            input_path = add_separator(input_path)            # :87
            if not is_directory(input_path):                  # :88-89
                self.error(BAD_INPUT_FOLDER + input_path)     # :90
                return                                        # :91
        output_path = add_separator(output_path)              # :94-95
        if output_path != "" and not is_directory(output_path):   # :97
            self.error(BAD_OUTPUT_FOLDER + output_path)       # :98
            return                                            # :99
        if self.macro == "":                                  # :101
            self.error(NO_MACRO_CODE)                         # :102
            return                                            # :103
        IJ.reset_escape()                                     # :107
        if self.virtual_stack is not None:                    # :108
            self.process_virtual_stack(output_path)           # :109
        else:                                                 # :110
            self.process_folder(input_path, output_path)      # :111
        IJ.show_progress(1.0)                                 # :112
        if self.gd is not None:                               # :117
            self.macro = self.gd.get_text_area1().text
        if self.macro != "":                                  # :118
            macros_dir = get_directory("macros")
            if macros_dir is not None:
                IJ.save_string(self.macro, macros_dir + MACRO_FILE_NAME)  # :119


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The two labels this class answers. **`Macro... ` carries a trailing space** — `IJ_Props.txt`'s
#: `batch03` has one and `batch04` has none, and the key `executer.COMMANDS` holds is ij1's
#: own spelling.
#:
#: ~~*"the two values are now the **same object**, and it is `GenericDialog`'s own rather
#: than this module's"*~~ — the object came home with
#: [#562](https://github.com/aseeber/PyFiji/issues/562). It is `PROCESSING_ABSENT`, declared
#: two hundred lines up for a method no click could reach, and the two rows now reach it
#: **through** `add_buttons` rather than past it.
#:
#: **So the submenu's vocabulary has gone three names, two, one, zero, back to a name it
#: already owned — and to zero again, this time with all four rows running.**
#:
#: `MENU_GAPS` is **empty** as of [#605](https://github.com/aseeber/PyFiji/issues/605),
#: and it is kept as an empty table rather than deleted so that
#: `executer.ROW_DECLARATIONS` still names this module and a future re-file has somewhere
#: to land. `Process ▸ Batch`'s four rows have now been filed under
#: `GenericDialog.addPanel`, `ij.io.DirectoryChooser`, `GenericDialog.addTextAreas` and
#: `ij.macro.Interpreter` in turn, and **not one of those four names was what stopped the
#: last two**. What stopped them was a sentence in this file that said the *Test* button's
#: listener ran `process`; it runs `run_test`, and the distance between those two readings
#: is the distance between a row that refuses and a row that runs.
#:
#: The queue could not have caught it. `claim_audit` reads a refusal sentence for a name
#: that turns out to be built, and `runBatchMacro` is not built; `silent_arms` reads the
#: named call and not the clause beside it. The false clause was *which method calls it*,
#: and the only instrument for that is reading `BatchProcessor.java` twice.
MENU_GAPS = {}

#: The two labels this class answers, and their arguments — `IJ_Props.txt`'s `batch03`
#: and `batch04`. **`Macro... ` carries a trailing space** and `batch04` carries the only
#: argument of the submenu's four rows; `run`'s first statement is the test on it (`:66`),
#: and `tests/test_batch_rows.py` pins both spellings against the measured inventory
#: rather than against a literal of its own.
MENU_ROWS = {
    "Macro... ": "",                                          # IJ_Props.txt batch03
    "Virtual Stack...": STACK_ARG,                            # batch04
}

#: The class those labels run.
MENU_COMMAND = BatchProcessor

#: Both labels, which is every label this class is registered under — the declaration
#: [#141](https://github.com/aseeber/PyFiji/issues/141) requires of a multi-label module,
#: because `is_built` asks the **class** and `run`'s first statement is a test on the
#: argument (`:66`). A class name cannot say which arm a row takes.
#:
#: **It is the full set on arrival**, which is `ij1/animator.py`'s own caveat and worth
#: repeating here for a sharper reason: this module's two arms are not told apart by a
#: refusal anywhere, and the four refusals it *does* carry are all behind widgets rather
#: than behind either arm. So the complement this declaration creates is empty, and what
#: grades the two rows is `tests/test_batch_rows.py` against two measured cells — which
#: is the only thing that was ever going to, since both arms of `:66` land in one
#: `showDialog` and differ by two conditionals inside it.
BUILT_LABELS = tuple(MENU_ROWS)
