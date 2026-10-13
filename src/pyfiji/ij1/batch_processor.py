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
* `GenericDialog.addTextAreas` (`:134`) — the 60-column macro editor, which is also this
  dialog's only way to *hold* a macro. `frame_commands.py:65` declares the same call absent,
  on `ij.plugin.frame.Recorder`'s `Edit` dialog.
* `BatchProcessor.actionPerformed` (`:369-387`) and the `ij.io.DirectoryChooser` behind its
  first two arms — the mechanism both rows wait on.
  ~~*"`GenericDialog.addPanel` (`:282`, `:291`, `:306`) — three panels, two of folder fields
  and one of the `Test`/`Open...`/`Save...` buttons"*~~, until
  [#553](https://github.com/aseeber/PyFiji/issues/553) paid that name. The third panel's
  three buttons are the same shape and two of them are *not* the chooser —
  `open()`/`save()` at `:389-412` are an `ij.io.OpenDialog` and an `IJ.saveString`, which
  would be the next absence if the first two were ever built.
* `GenericDialog.setOKLabel` (`:136`) — the `Process` button.
* `GenericDialog.getNextText` (`:146`) and `getTextArea1` (`:117`) — the two readers that take
  the macro back out, neither of which can exist before the text area does.
* `IJ.getScreenSize` (`:133`) — the read that chooses ten rows of text area or fifteen.
  `ij1/plot_window.py` declares the same absence.
* `IJ.saveString` (`:119`) — the write-back of the macro to `BatchMacro.ijm`.
"""
from __future__ import annotations

from pyfiji.ij1.batch_converter import is_directory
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

#: The mechanism both rows wait on, as two sentences, because they reach it for two different
#: images: `Macro... ` has whatever is in front and `Virtual Stack...` has the stack its own
#: guard checked. One `MECHANISM_NAMES` entry matches each, which is
#: `tests/test_command_registry.py`'s disjointness rule; the reading about the widgets behind
#: it is in this module's docstring and never inside the refusal.
#:
#: **Re-aimed by [#553](https://github.com/aseeber/PyFiji/issues/553)**, which built the
#: container. `_FACTORY` read:
#:
#:     "GenericDialog.addPanel, which BatchProcessor.addPanels calls twice (:282, :291) to
#:      put a java.awt.Panel of a Button and a 45-column TextField into the Batch Process
#:      dialog -- showDialog reaches it as its third statement (:125), one past the dialog
#:      that statement builds, so what stops this row is the first widget of the first panel
#:      and not the object either panel goes into; addButtons (:306) is a third call of the
#:      same method and this module's docstring lists what is further down than a refusal
#:      may be placed"
#:
#: Its last clause is the one that survives and the one that was already right: *the first
#: widget of the first panel*. What it named was the method the panel goes into, and what
#: stops the widget is `:278`/`:287`'s `addActionListener(this)` and the chooser
#: `actionPerformed:372` opens. Both rows therefore re-file on `ij.io.DirectoryChooser`
#: beside `Convert...` and `Measure...` — **three of this submenu's four rows on one
#: mechanism**, where #340 found four rows and three mechanisms and said *"no two of them
#: stop at the same statement"*. They still do not; they stop at three depths on one class.
_FACTORY = (
    "ij.io.DirectoryChooser, which the Buttons of this dialog's panels open: "
    "BatchProcessor.addPanels builds Input... and Output... with addActionListener(this) at "
    ":278 and :287, and actionPerformed:372 and :376 are IJ.getDirectory(\"Input Folder\") "
    "and IJ.getDirectory(\"Output Folder\") -- titles outside IJ.java:1867-1903's fourteen, "
    "so the chooser arm, which ij1/batch_measure.py prices as a ticket's worth of decisions "
    "rather than a 133-line class. A Button cell in this port carries its listener "
    "(generic_dialog.Cell.action) and one built without it would draw and do nothing, so "
    "addPanels stops at the Button; addButtons (:294-307) builds three more on the same "
    "rule and this module's docstring lists what is further down than a refusal may be "
    "placed")
NOT_TRANSCRIBED_SENTENCES = {
    "Macro... ": _FACTORY + ", and the folder this row would batch is typed into the field "
                            "of the first of the two panels",
    "Virtual Stack...": _FACTORY + ", and this row builds neither of them for its input: "
                                   "virtualStack is non-null, so addPanels:276 skips the "
                                   "first panel and the stack it would batch is already in "
                                   "hand",
}


def _refuse(label):
    """One raiser per label, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract, taking a key for `commands._refuse`'s reason: two
    labels share this class and `MENU_GAPS` hands each its own value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCES[label]} yet")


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

    **The two `TextField`s are plain strings here**, `batch_converter.BatchConverter`'s
    declared divergence for its reason: `inputDir` and `outputDir` (`:56`) are the widgets
    `addPanels` builds, and `run` reads them with `getText()` at `:82` and `:94`.

    `virtual_stack` is `None` for `Macro... ` and the front image for `Virtual Stack...`;
    every one of `run`'s four branches is a test on it, which is how one class answers two
    rows without either label appearing in its body.
    """

    def __init__(self):
        self.macro = ""                                       # :53
        self.virtual_stack = None                             # :59
        self.input_dir = ""                                   # :56, seeded from batch.input
        self.output_dir = ""                                  # :56, seeded from batch.output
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

        `validateFormat` is transcribed above and runs; the next statement is the refusal. The
        five calls after it that `ij1/generic_dialog.py` does build — `set_insets`,
        `add_choice` twice, `add_string_field` on the folder arm, `add_help` on the stack arm
        — are recorded here rather than written, because a method whose second statement
        cannot execute has no place to put its ninth.
        """
        self.format = validate_format(self.format)            # :123
        self._label_refuse()                                  # :124

    def _label_refuse(self):
        """Which of the two sentences this instance owes, decided by `virtual_stack`.

        The two rows differ by one argument and by nothing else at this line, so the refusal
        is keyed off the state that argument set rather than off a label the class never sees.
        """
        _refuse("Virtual Stack..." if self.virtual_stack is not None else "Macro... ")

    def add_panels(self, gd):
        """addPanels(GenericDialog), BatchProcessor.java:273-292.

        Two panels where `BatchConverter.addPanels` has two unconditionally: `:276-283` builds
        the input row **only** when `virtualStack==null`, so `Macro... ` reaches `gd.addPanel`
        at `:282` and `Virtual Stack...` reaches it first at `:291`. Both lines are
        reachable as of [#553](https://github.com/aseeber/PyFiji/issues/553) and neither is
        reached: see `batch_converter.BatchConverter.add_panels` for which six of the eight
        statements became transcribable and which two did not. Both are recorded because the
        *pair* is what makes this class two rows rather than one.

        **The conditional is what makes the two rows' sentences differ and it is now one
        statement away from mattering**: `Virtual Stack...` skips the Input button entirely,
        so its refusal is the Output one at `:287` where `Macro... `'s is the Input one at
        `:278`. Same mechanism, different button, which is why `_label_refuse` keys off
        `virtual_stack` rather than off a label.
        """
        self._label_refuse()                                  # :277-278, :286-287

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
        self._label_refuse()                                  # :105-120


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The two labels this class answers. **`Macro... ` carries a trailing space** — `IJ_Props.txt`'s
#: `batch03` has one and `batch04` has none, and the key `executer.COMMANDS` holds is ij1's
#: own spelling. The values are indirected through `NOT_TRANSCRIBED_SENTENCES` so the two
#: doors and the two rows cannot drift, which is `commands.MENU_GAPS`' arrangement.
MENU_GAPS = {
    "Macro... ": NOT_TRANSCRIBED_SENTENCES["Macro... "],      # IJ_Props.txt batch03
    "Virtual Stack...": NOT_TRANSCRIBED_SENTENCES["Virtual Stack..."],   # batch04
}
