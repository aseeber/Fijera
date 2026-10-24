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
* `addButtons` (`:135`, `:293-307`) — **where both rows stop now**, and the reason is the
  *Test* button rather than the panel: `generic_dialog.new_button` will not build a button
  whose listener has no door, and `:379-382`'s listener starts a thread that runs
  `process`, which is `PROCESSING_ABSENT`. So the obstacle is `ij.macro.Interpreter` one
  frame down, and `MENU_GAPS` names it. `Open...` and `Save...` beside it *do* have doors
  (`IJ.openAsString`, `IJ.saveString`) and are built in `open`/`save` below; the panel
  cannot be assembled around two of three.
* `BatchProcessor.actionPerformed` (`:369-387`) and the `ij.io.DirectoryChooser` behind its
  first two arms — the mechanism both rows wait on.
  ~~*"`GenericDialog.addPanel` (`:282`, `:291`, `:306`) — three panels, two of folder fields
  and one of the `Test`/`Open...`/`Save...` buttons"*~~, until
  [#553](https://github.com/aseeber/PyFiji/issues/553) paid that name. The third panel's
  three buttons are the same shape and two of them are *not* the chooser —
  `open()`/`save()` at `:389-412` are an `ij.io.OpenDialog` and an `IJ.saveString`, which
  would be the next absence if the first two were ever built.
* ~~`GenericDialog.setOKLabel` (`:136`) — the `Process` button.~~ — built by
  [#561](https://github.com/aseeber/PyFiji/issues/561), one statement below the wall.
* ~~`GenericDialog.getNextText` (`:146`) and `getTextArea1` (`:117`)~~ — both built by
  #562 with the widget they read. `:117` is `itemStateChanged`'s, which is still
  unreachable for its own reason: the listener is registered at `:137-141`, two statements
  past `addButtons`.
* `IJ.getScreenSize` (`:133`) — the read that chooses ten rows of text area or fifteen.
  `ij1/plot_window.py` declares the same absence.
* `IJ.saveString` (`:119`) — the write-back of the macro to `BatchMacro.ijm`.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, gui
from pyfiji.ij1.batch_converter import (
    FOLDER_FIELD_COLUMNS, INPUT_LABEL, INPUT_WORD, OUTPUT_LABEL, OUTPUT_WORD, PANEL_HGAP,
    is_directory)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FILE_SEPARATOR, IJ, get_directory
from pyfiji.ij1.results_table import open_as_string
from pyfiji.ij1.shortfall import NotTranscribed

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

#: `:409` — `IJ.error`'s title on every one of this class's five arms. The dialog title one
#: line up is `Batch Process`; this is `Batch Processor`, which is what both committed log
#: lines begin with.
ERROR_TITLE = "Batch Processor"

#: The five messages `error` is called with: `:69`, `:84`, `:90`, `:98`, `:102`. The second
#: and the fifth are the two the reference recorded.
NOT_A_STACK = "This command requires a stack or virtual stack."
NO_INPUT_FOLDER = "Please choose an input folder"
BAD_INPUT_FOLDER = "Input does not exist or is not a folder\n \n"
BAD_OUTPUT_FOLDER = "Output does not exist or is not a folder\n \n"
NO_MACRO_CODE = "There is no macro code in the text area"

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

#: `run`'s tail, `:105-120` — the batch itself, and **the `MENU_GAPS` entry for both rows as
#: of [#562](https://github.com/aseeber/PyFiji/issues/562).**
#:
#: ~~*"Not a `MENU_GAPS` entry and therefore not a `command_survey.MECHANISM_NAMES` name: no
#: click reaches it, because `show_dialog` refuses fifteen statements earlier, and a second
#: name in the queue with no row behind it is dead vocabulary."*~~ — that was true and the
#: distance it measured was the wrong one. A click reaches it **through the dialog**, not
#: past it: `addButtons` (`:135`) binds a *Test* button whose listener is a thread that runs
#: `process`, so the sentence fifteen statements below the wall is also the sentence one
#: statement above it. Both readings are of the same `_refuse_processing`, and what changed
#: is that something can now get to the first one.
#:
#: **So this is the one refusal in the submenu that did not move when its wall fell** —
#: `batch_converter.CONVERSION_ABSENT` is the sibling and names `IJ.saveAs` where this names
#: the interpreter, and the pair is why they are two sentences and not one.
#: **Re-pointed at [#586](https://github.com/aseeber/PyFiji/issues/586) from *the macro
#: engine* to one method of it.** #578 built the engine and #586 built `Macro_Runner.runMacro`
#: on top of it, so *"ij1/macro.py carries … none of the interpreter itself"* stopped being
#: true of this tree while staying true of `ij1/macro.py`. What `runMacro:238-253` actually
#: calls is `Interpreter.runBatchMacro(macro, imp)` (`Interpreter.java:195-205`), which is a
#: **different entry point** from the three this port has: it sets `batchMacro`, which makes
#: `finishUp:2065-2066` capture `WindowManager.getCurrentImage()` into `batchMacroImage` and
#: return it as the macro's output image, and `:2069`'s `!calledMacro || batchMacro` then
#: clears the temp current image where `runMacro`'s own `calledMacro` would have kept it.
#: Two statements, and they are the whole of what a batch is: each image goes in as the temp
#: current image and whatever the macro left current comes back out.
PROCESSING_ABSENT = (
    "ij.macro.Interpreter.runBatchMacro (Interpreter.java:195-205), which "
    "BatchProcessor.runMacro:238-253 calls for each image processFolder:188-236 and "
    "processVirtualStack:150-186 open -- the batchMacro flag, finishUp's batchMacroImage "
    "capture and the image it returns. Macro_Runner.runMacro and the built-ins under it are "
    "built; this entry point and its output image are not, and :106's "
    "ProgressBar.setBatchMode and :117-119's save of the edited macro back to "
    "BatchMacro.ijm go with it")


def _refuse_processing():
    """The batch's raiser, which no click reaches. See `PROCESSING_ABSENT`."""
    raise NotTranscribed(f"PyFiji has no {PROCESSING_ABSENT} yet")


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

    def __init__(self):
        self.macro = ""                                       # :53
        self.virtual_stack = None                             # :59
        self.input_dir = ""                                   # :56, seeded from batch.input
        self.output_dir = ""                                  # :56, seeded from batch.output
        #: The `Cell`s `add_panels` builds, which in AWT are the widgets themselves
        #: (`:55-56`). `input`/`input_field` stay `None` for `Virtual Stack...`, because
        #: `:276` skips the first panel for a non-null `virtualStack` — the conditional that
        #: used to make this class's two refusals differ.
        self.input = self.output = None                       # :55
        self.input_field = self.output_field = None           # :56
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
        self.process(self.input_dir, self.output_dir)         # :80-120

    def show_dialog(self):
        """showDialog(), BatchProcessor.java:122-148.

            validateFormat();
            gd = GUI.newNonBlockingDialog("Batch Process");
            addPanels(gd);
            ...
            gd.addTextAreas(macro, null, screen.width<=600?10:15, 60);
            addButtons(gd);
            gd.setOKLabel("Process");

        ~~*"eight statements run now and the ninth refuses … `:134`'s `gd.addTextAreas`
        is where a click stops"*~~ — **nine run and the tenth refuses**, as of
        [#562](https://github.com/aseeber/PyFiji/issues/562). The text area is built and
        `addButtons` (`:135`) is where a click stops, for a reason that is not a widget at
        all: one of its three buttons has no listener to bind. This is the **third**
        consecutive ticket to move this method's wall down by one or two statements and the
        third different kind of obstacle behind it — a panel (#553), a widget (#562's
        half), and now a *binding* whose door is fifteen statements lower in the same class.
        A wall that moves every ticket is a wall measured from the wrong side.

        **`:131`'s `addStringField` is the one statement of this method the two rows take
        differently**, and it is below the panels rather than inside them — which is why the
        refusal is the same object for both labels now. `addButtons` (`:135`) and
        `setOKLabel` (`:136`) are one and two statements past the wall; `gd.addHelp(help)`
        at `:140` is the stack row's and is three past it.

        **`getChoices().elementAt(1).addItemListener(this)` (`:137-141`) is not reachable and
        would not be buildable if it were**: `itemStateChanged` (`:309-346`) inserts a canned
        macro snippet into the text area, so the listener's whole body is behind the same
        absence as the widget it writes to.
        """
        self.format = validate_format(self.format)            # :123
        gd = gui.new_non_blocking_dialog_without_image(DIALOG_TITLE)      # :124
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
        self.add_buttons(gd)                                  # :135 — the refusal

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

    #: `:296`, `:299`, `:302` — the three button labels `addButtons` builds, and the three
    #: words `actionPerformed:379-386` dispatches on. `OPEN_LABEL` and `SAVE_LABEL` are
    #: `Convolver`'s and `Calibrator`'s strings again; `TEST_LABEL` is this class's own.
    TEST_LABEL = "Test"

    def add_buttons(self, gd):
        """addButtons(GenericDialog), BatchProcessor.java:293-307 — **a refusal, not a stub.**

            Panel p = new Panel();
            p.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
            test = new Button("Test");   test.addActionListener(this);   p.add(test);
            open = new Button("Open..."); open.addActionListener(this);  p.add(open);
            save = new Button("Save..."); save.addActionListener(this);  p.add(save);
            gd.addPanel(p);

        **Fifteen statements and the panel is not what is missing**, which is this module's
        third reading of that and the first where the missing thing is one *third* of a
        widget: `add_panels` above builds two panels of exactly this shape, and the two
        buttons `:299-304` adds have doors — `open()` is `IJ.openAsString` and `save()` is
        `IJ.saveString`, both below. The *Test* button does not. `:379-382` is

            thread = new Thread(this, "BatchTest");
            thread.setPriority(...);
            thread.start();

        which re-enters `run` and therefore `process`, so its listener's whole body is
        `PROCESSING_ABSENT`. `generic_dialog.new_button` refuses to build a button without an
        action and `Cell.action`'s docstring is the rule — *"a Button cell whose `action` is
        `None` draws and does nothing when clicked, which is a worse answer than a refusal
        under ADR 0018 §2"* — so a panel of three cannot be assembled around two.

        **The thread itself is a second absence and a smaller one.** ij1 runs the test on a
        background thread at two priorities below the caller's so the dialog stays live while
        a folder is processed; PyFiji's `ui/command_thread.py` has the marshalling for that
        and nothing has asked it for a *preview* thread. Named here rather than in the
        sentence because a thread around a refusal is still a refusal.
        """
        _refuse_processing()                                  # :296-298 -> :379-382 -> :105

    def action_performed(self, which):
        """actionPerformed(ActionEvent), BatchProcessor.java:369-387 — **the two folder arms.**

            if (source==input) { String path = IJ.getDirectory("Input Folder"); ... }
            else if (source==output) { String path = IJ.getDirectory("Output Folder"); ... }
            else if (source==test) { thread = new Thread(this, "BatchTest"); ... }
            else if (source==open) open();
            else if (source==save) save();

        **Five arms and two are built**, which is the one place this class differs from
        `BatchConverter.action_performed`: the other three belong to `addButtons`' *Test*,
        *Open...* and *Save...*, which sit one statement below the wall at `:134` and are
        therefore unbuilt buttons with unbuilt listeners. A `which` outside the two raises
        `KeyError`-shaped nothing, because no caller can produce one: the binding is a
        closure per button and only two buttons exist.

        ij1's five-way `if` chain on `e.getSource()` is a closure per button here, for
        `generic_dialog.new_button`'s stated reason. The title is still built at click time
        from the word, so `IJ.getDirectory("Input Folder")` and `("Output Folder")` — both
        outside `IJ.java:1867-1903`'s fourteen, so both open the chooser.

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
        else:                                                 # :375
            path = get_directory(OUTPUT_FOLDER_TITLE)         # :376
            if path is None:                                  # :377
                return
            self.output_dir = path                            # :378
            self.output_field.text = path

    def error(self, msg):
        """error(String), BatchProcessor.java:408-410 — `IJ.error("Batch Processor", msg)`.

        A one-line private wrapper, transcribed as a method rather than inlined because all
        five of this class's error arms go through it and the title is therefore stated once.
        `errorDisplayed` (`:61`) is set by `runMacro` (`:246-250`) and never by this method.
        """
        IJ.error(ERROR_TITLE, msg)                            # :409

    def process(self, input_path, output_path):
        """run's tail, BatchProcessor.java:80-120 — the four validation arms.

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
        _refuse_processing()                                  # :105-120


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
#: **So the submenu's vocabulary has gone three names, two, one, zero and back to a name it
#: already owned.** #561's write-up read the fall to zero as *the submenu that converged on
#: a mechanism of its own has left it entirely*; what the next ticket found is that it had
#: converged on a mechanism of its own all along and the queue could not see it, because the
#: sentence sat on a tail no walk could get to. A refusal is only in the queue if something
#: can execute it.
MENU_GAPS = {
    "Macro... ": PROCESSING_ABSENT,                           # IJ_Props.txt batch03
    "Virtual Stack...": PROCESSING_ABSENT,                    # batch04
}
