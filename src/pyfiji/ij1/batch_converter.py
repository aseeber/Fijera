"""TRANSCRIPTION — ij/plugin/BatchConverter.java, `Process > Batch > Convert...`.

154 lines, one row, and **the row is a dialog with two folder fields in it.** `run`'s first
statement is `showDialog()` (`:26`), and `showDialog`'s second is `addPanels(gd)` (`:103`),
which builds a `java.awt.Panel` of a `Button` and a 45-column `TextField` and hands it to
`gd.addPanel(p)` (`:132`, `:140`).

~~*"That call is the absence"*~~ (#340), then ~~*"what this method cannot build is the
**`Button`**"*~~ (#553) — **both are paid and this row runs**, as of
[#561](https://github.com/aseeber/PyFiji/issues/561). The three walls it had, in the order
they fell: `GenericDialog.addPanel` (the container, #553), `Cell.action` (the binding, #553),
and `ij.io.DirectoryChooser` (what the binding calls, #561). Plus one statement nobody had
counted — `GenericDialog.setOKLabel` at `:111`, *Convert*, which is a single assignment and
would have left the row dead if this ticket had stopped at the chooser.

**The wall moved outward twice without the row moving**, which is the clearest instance this
tree has of #549's rule: a refusal whose stated obstacle has been removed is a false red, and
the cure is to state the obstacle that is left. From `addPanel` to `IJ.getDirectory` is two
statements of ij1 and three tickets of this port.

WHAT THE COMMITTED CELL DID, AND IT IS A CELL OF THE ARM *AFTER* THE DIALOG
==========================================================================
`docs/wayfinder/command-effects.tsv:342`, both specimens agreeing:

    outcome=THREW   wins=Results>Results|Log
    log=Batch Converter: Please choose an input folder \\n
    threw=java.lang.RuntimeException: Macro canceled

So the reference's arm **accepted this dialog** — `ms_a=53`, twenty times faster than
`Measure...`'s chooser two rows up — and what it measured is `run`'s *third* statement:
`inputDir.getText()` answered `""`, because `Prefs.get("batch.input", "")` had nothing, and
`:30` reported it. `IJ.error` with a title aborts (`IJ.java:852-853`), which is the throw.

~~*"That arm is transcribed here and this module's `run` cannot reach it"*~~ — `run` reaches
it now, and the whole cell is one gesture: open the dialog, press *Convert* with both fields
empty, and `:30` fires. `tests/test_batch_rows.py` §3 drove `convert("", "")` directly from
#340 to #561 and still does for the other three arms; what #561 adds beside it is the click
path, from `Executer` through the laid-out dialog to the same log line.

**One term of that cell this port answers differently, and it is `macro.abort`'s and not this
row's**: `IJ.error` with a title calls `Macro.abort()` (`IJ.java:852-853`), which throws only
on a thread whose name ends `Macro$`. The reference harness drove the row from one, so the
cell records `threw=java.lang.RuntimeException: Macro canceled`; a user clicking this row
gets the log line and the abort flag and no traceback. `ij1/macro.py`'s `abort` is the ruling
and `ij1/batch_measure.py`'s `run` is where the same divergence appears one row up — on
*that* row it is the whole outcome, and here it is one term beside a log line that matches to
the byte. `docs/wayfinder/batch-rows.md` §3.

WHAT THE THREE PREFERENCES ARE, AND WHY THEY ARE NAMES HERE RATHER THAN KEYS
============================================================================
`addPanels` seeds both fields from `Prefs.get("batch.input", "")` and
`Prefs.get("batch.output", "")` (`:130`, `:138`); `ij.plugin.BatchProcessor` reads the same
two and a third, `batch.format` (`BatchProcessor.java:18`). `ij1/prefs.py` is a registry of
declared `Key` objects rather than a string map — a read is typed and its default is part of
the declaration — and none of the three has an entry there. They are recorded below as the
names ij1 spells, because the empty default is what makes the measured cell's error fire and
a later reader finding them absent could not tell a reading from an oversight.

NOT TRANSCRIBED
===============
* `Prefs.set("batch.input"/"batch.output", …)` (`:97-98`) — the two writes at the very end of
  the loop, forbidden by [ADR 0011](../../../docs/adr/0011-preferences.md): every preference
  write stays inside the session here, so the folders a user picks are not remembered across
  a run. The read side (`:130`, `:138`) is what the next section is about and is equally
  absent, so the pair is symmetric rather than half-built.
* `GenericDialog.setOKLabel` (`:111`) — ~~*"`gel_analyzer.py:283` declares the same call
  absent … and `image_plus.py:2169` declares it a third time"*~~. **Built by #561**, one
  statement; those two modules' declarations are stale as of this commit and are corrected
  with it.
"""
from __future__ import annotations

import os
import time

from pyfiji.ij1 import generic_dialog, image_processor, opener
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, d2s, get_directory
from pyfiji.ij1.image_processor import BILINEAR, INTERPOLATION_METHODS

#: `BatchConverter.formats`, `:14` — the eleven `Output_format:` choices, in the order the
#: `Choice` shows them. `ij.plugin.BatchProcessor` declares the identical list at
#: `BatchProcessor.java:17`; they are two literals in ij1 and stay two here, because a shared
#: name would claim a relationship the source does not have.
FORMATS = (
    "TIFF", "8-bit TIFF", "JPEG", "GIF", "PNG", "PGM", "BMP", "FITS", "Text Image", "ZIP",
    "Raw",
)

#: `:102` — the dialog's title, which is also the key `Macro.getOptions` matches on.
DIALOG_TITLE = "Batch Convert"

#: `IJ.error`'s title on every one of this class's four arms, `:30`, `:35`, `:40`, `:45`. It
#: is **not** the dialog title one line above: `Batch Converter` with the *er*, which is what
#: the committed cell's log line begins with.
ERROR_TITLE = "Batch Converter"

#: `:30` and `:35` — the two messages the reference's own arm can reach. The first is the one
#: `command-effects.tsv:342` records.
NO_INPUT_FOLDER = "Please choose an input folder"
NO_OUTPUT_FOLDER = "Please choose an output folder"

#: `:40` and `:45`. ij1 builds these by concatenation — `"...\\n \\n"+inputPath` — so the
#: path is on a third line under a blank one, which is `GenericDialog`'s own two-line idiom
#: seen from the message end.
BAD_INPUT_FOLDER = "Input does not exist or is not a folder\n \n"
BAD_OUTPUT_FOLDER = "Output does not exist or is not a folder\n \n"

#: The three `IJ_Prefs.txt` keys this submenu reads, `:130`, `:138` and
#: `BatchProcessor.java:18`, against the default ij1 passes with each. None of the three has a
#: `prefs.Key`; see the module docstring for why they are names here. The empty default is
#: the term that decides the committed cell.
INPUT_KEY = "batch.input"
OUTPUT_KEY = "batch.output"
FORMAT_KEY = "batch.format"
FOLDER_DEFAULT = ""

#: ~~`NOT_TRANSCRIBED_SENTENCE`~~ — **re-aimed by
#: [#553](https://github.com/aseeber/PyFiji/issues/553) and then struck by
#: [#561](https://github.com/aseeber/PyFiji/issues/561), which built the mechanism it had
#: been re-aimed at.** The #553 spelling read:
#:
#:     "ij.io.DirectoryChooser, which both Buttons of this dialog open: BatchConverter.
#:      addPanels builds Input... and Output... with addActionListener(this) at :128 and
#:      :136, and actionPerformed:146 is IJ.getDirectory(s+" Folder") ... A Button cell in
#:      this port carries its listener (generic_dialog.Cell.action) and one built without it
#:      would draw and do nothing, which is worse than a refusal under ADR 0018 section 2,
#:      so this method stops at the Button and not at the Panel around it"
#:
#: and the one before it named `GenericDialog.addPanel`. **Three sentences, two mechanisms,
#: one row, and each was right on the day it was written** — which is #549's rule running to
#: completion for the first time in this tree: a refusal whose stated obstacle has been
#: removed is a false red, the cure is to state the obstacle that is left, and the end of
#: that process is no sentence at all. The constant is deleted rather than kept, for
#: `tests/test_command_registry.py`'s dead-vocabulary rule.
#:
#: What the two re-aimings measured is that this row's wall moved **outward** each time
#: without the row moving: container, then binding, then the thing the binding calls. The
#: distance from `addPanel` to `IJ.getDirectory` is two statements of ij1 and three tickets
#: of this port.


#: `:14`'s eleven formats as a `Choice`, and the field count of the two panels, are the
#: dialog's shape; this is its one remaining *number* that came off ij1's source rather than
#: off a peer metric. `new TextField(Prefs.get("batch.input", ""), 45)` (`:130`, `:138`) —
#: and `BatchProcessor.java:280`, `:289` write the same 45, which is why both modules spell
#: it and neither imports the other's (see `FORMATS`' note on two literals staying two).
FOLDER_FIELD_COLUMNS = 45

#: `:126` and `:134`'s `new FlowLayout(FlowLayout.CENTER, 5, 0)`, which
#: `BatchProcessor.java:275` and `:285` write identically. **The gap seven of ij1's nine
#: `Button` panels use** — `generic_dialog.new_panel` deliberately defaults to zero instead,
#: because the only built caller before #561 was `ScaleDialog`'s `(CENTER, 0, 0)`. So these
#: four panels are the first in this port to lay out with a non-zero hgap, and `panel_size`
#: puts it at both ends as well as between: each panel is 15 px wider than its two children.
PANEL_HGAP = 5

#: `:127` and `:135` — the two `Button` labels, which are also the two halves of
#: `actionPerformed`'s `s` at `:145` with `" Folder"` on the end. Declared because the
#: *chooser title* is derived from them at click time (`IJ.getDirectory(s+" Folder")`), so
#: these strings decide which arm of `IJ.getDirectory` is taken: `"Input Folder"` and
#: `"Output Folder"` are both outside `IJ.java:1867-1903`'s fourteen named titles.
INPUT_LABEL = "Input..."
OUTPUT_LABEL = "Output..."

#: `:145`'s three literals — `source==input?"Input":"Output"` and the suffix the title is
#: built from. ij1 derives the word at click time from which `Button` fired, which is the
#: whole reason the two buttons need only one listener in Java; here the word **is** the
#: binding (`generic_dialog.new_button`'s ruling), so it is passed in and the concatenation
#: still happens at click time.
INPUT_WORD = "Input"
OUTPUT_WORD = "Output"
FOLDER_TITLE_SUFFIX = " Folder"


def is_directory(path):
    """`new File(path).exists() && ... .isDirectory()`, `:39` and `:44`, as one predicate.

    `list_virtual_stack.file_exists`' reason, one method over: `File.isDirectory()` answers
    **false** for a name the filesystem cannot hold, where `os.path.isdir` raises
    `ValueError: embedded null byte`. Both of ij1's tests here are reached with whatever a
    user typed into a `TextField`, so the string is not under this code's control.
    """
    try:
        return os.path.isdir(path)                            # :39, :44
    except ValueError:
        return False


class BatchConverter:
    """BatchConverter, BatchConverter.java:13-154. `PlugIn` and `ActionListener`.

    ~~*"The two `TextField`s are plain strings here, and that is a declared divergence"*~~ —
    as of [#561](https://github.com/aseeber/PyFiji/issues/561) they are `Cell`s, which is
    this port's field object, and `run` reads them with `getText()` at `:28` and `:33`
    exactly as ij1 does. What the struck sentence described was a class with no way to build
    its panel; the two names it used (`input_dir`, `output_dir`) are kept as **the seeds**
    `Prefs.get("batch.input", "")` supplies at `:130` and `:138`, because that is the one
    thing they were accurately holding and because `__init__` is the only place a value can
    enter a field before a widget exists.

    The five statics at `:15-19` are ij1's dialog memory and are **per-JVM**, not
    per-instance: `format`, `scale`, `useBioFormats`, `interpolationMethod` and
    `averageWhenDownSizing` survive a cancelled dialog and the next click sees them. They are
    the answers `showDialog` reads back at `:115-119` and are declared here as instance state
    seeded from ij1's own initialisers — **a declared divergence that outlived the other
    one**: a user who cancels this dialog, reopens it and finds *Scale factor* back at 1.0
    is seeing PyFiji's per-click object where ij1 keeps a static. The same shape
    `ij1/rank_filters.py` and a dozen other dialogs carry, and not this row's to fix.
    """

    def __init__(self):
        self.input_dir = FOLDER_DEFAULT                       # :22, :130
        self.output_dir = FOLDER_DEFAULT                      # :22, :138
        #: The `Cell`s `add_panels` builds — `inputDir`/`outputDir` and `input`/`output`
        #: (`:21-22`), which in AWT are the widgets themselves. `None` until the panels are
        #: made, which is what `run`'s read below has to be safe against.
        self.input = self.output = None                       # :21
        self.input_field = self.output_field = None           # :22
        self.format = FORMATS[0]                              # :15
        self.scale = 1.0                                      # :16
        self.use_bio_formats = False                          # :17
        self.interpolation_method = BILINEAR                  # :18
        self.average_when_down_sizing = False                 # :19

    def run(self, arg):
        """run(String), BatchConverter.java:25-99. **`arg` is read by nothing.**

            if (!showDialog())
                return;
            String inputPath = inputDir.getText();
            String outputPath = outputDir.getText();
            ...

        `IJ_Props.txt`'s `batch02` carries no argument. The guard at `:26-27` is ij1's own
        seam between the dialog and the work.

        **`getText()` is read off the `Cell` and not off the seed**, which is the one place
        the three-step shape of `ui/generic_dialog._caller_action` becomes observable from
        `ij1/`: a user may type a folder *or* pick one with the button, and only the `Cell`
        has seen both. `_read_back` folds the widget into the cell before OK is processed and
        `action_performed` writes the cell directly, so this read answers either gesture.
        """
        if not self.show_dialog():                            # :26-27
            return
        self.convert(self.input_field.text,                   # :28, :33
                     self.output_field.text)                  # :29-99

    def show_dialog(self):
        """showDialog(), BatchConverter.java:101-122.

            gd = new GenericDialog("Batch Convert");
            addPanels(gd);
            gd.setInsets(15, 0, 5);
            gd.addChoice("Output_format:", formats, format);
            gd.addChoice("Interpolation:", methods, methods[interpolationMethod]);
            gd.addNumericField("Scale factor:", scale, 2);
            gd.addCheckbox("Average when downsizing", averageWhenDownSizing);
            gd.setOKLabel("Convert");
            gd.showDialog();

        **Every call here is built as of #561.** `GenericDialog(title)`, `set_insets`,
        `add_choice`, `add_numeric_field`, `add_checkbox`, `show_dialog`, `was_canceled`,
        `get_next_choice`, `get_next_choice_index`, `get_next_number` and `get_next_boolean`
        were already in `ij1/generic_dialog.py`; `addPanel` arrived with #553 and
        **`setOKLabel` with this ticket**, one statement of `GenericDialog.java:1101-1103`.
        ~~*"this dialog would refuse twice over, and the refusal is placed at the earlier
        one"*~~ — the later one turned out to be a single assignment, which is the smallest
        thing this landing had to build and the one that would have left the row dead if it
        had been skipped.

        `:107`, `:110` and `:117`/`:120` are commented out in ij1 — a `Height (pixels):`
        string field and a `Read images using Bio-Formats` checkbox, with `useBioFormats`
        left a static nothing can now set. `:66-67`'s Bio-Formats arm is therefore dead on
        ij1's own side, which is `CONTEXT.md`'s twelfth caution and is recorded rather than
        transcribed.

        **The two `getNext*` reads at `:115-116` are a pair and the second is not a repeat**:
        `getNextChoice()` returns the *format* string and `getNextChoiceIndex()` the
        *interpolation* index, so they walk the two `Choice`s in order and read different
        kinds. A port that called one of them twice would get the right answer for the first
        field and a string where an index belongs.
        """
        gd = GenericDialog(DIALOG_TITLE)                      # :102
        self.add_panels(gd)                                   # :103
        gd.set_insets(15, 0, 5)                               # :104
        gd.add_choice("Output_format:", list(FORMATS), self.format)       # :105
        gd.add_choice("Interpolation:", list(INTERPOLATION_METHODS),      # :106
                      INTERPOLATION_METHODS[self.interpolation_method])
        gd.add_numeric_field("Scale factor:", self.scale, 2)  # :108
        gd.add_checkbox("Average when downsizing",            # :109
                        self.average_when_down_sizing)
        gd.set_ok_label("Convert")                            # :111
        gd.show_dialog()                                      # :112
        # `was_canceled` is a property here and a method in ij1 (`:1176-1179`) — the one
        # spelling difference `ij1/generic_dialog.py` takes, argued in its own docstring.
        if gd.was_canceled:                                   # :113
            return False                                      # :114
        self.format = gd.get_next_choice()                    # :115
        self.interpolation_method = gd.get_next_choice_index()            # :116
        self.scale = gd.get_next_number()                     # :118
        self.average_when_down_sizing = gd.get_next_boolean()             # :119
        return True                                           # :121

    def add_panels(self, gd):
        """addPanels(GenericDialog), BatchConverter.java:124-141 — **built, and whole.**

            Panel p = new Panel();
            p.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
            input = new Button("Input...");
            input.addActionListener(this);
            p.add(input);
            inputDir = new TextField(Prefs.get("batch.input", ""), 45);
            p.add(inputDir);
            gd.addPanel(p);

        ~~*"Not one statement of this method is transcribable, and `addPanel` is why"*~~
        (#340), then ~~*"six of this method's eight statements are transcribable now … the two
        that are not are `:128` and `:136`"*~~ (#553). Eight of eight, as of #561: the
        listener is `generic_dialog.new_button`'s required second argument and what it calls
        is `action_performed` below.

        **`FlowLayout(CENTER, 5, 0)`**, the gap seven of ij1's nine `Button` panels use and
        the one `generic_dialog.new_panel` deliberately does not default to — `ScaleDialog`'s
        is `(CENTER, 0, 0)` and it was the only built caller until now, so this is the first
        panel in this port to exercise a non-zero hgap. `panel_size` puts the gap at both
        ends as well as between, so each of these two panels is 15 px wider than its button
        and field together.

        **Two panels and not one row of four widgets.** ij1 builds `p` twice, and the second
        `new Panel()` at `:133` is what puts *Output...* on its own line; a port that added
        all four to one panel would have produced a dialog of the right widgets and the
        wrong height.

        The fields are seeded with `self.input_dir`/`self.output_dir`, which `__init__` holds
        at `Prefs.get("batch.input", "")`'s value — see the class docstring for why the
        preference is a name here rather than a key.
        """
        p = generic_dialog.new_panel(                         # :125-126, :129, :131
            [self._input_cell(), self._input_field()],
            align=generic_dialog.CENTER, hgap=PANEL_HGAP, vgap=0)
        gd.add_panel(p)                                       # :132
        p = generic_dialog.new_panel(                         # :133-134, :137, :139
            [self._output_cell(), self._output_field()],
            align=generic_dialog.CENTER, hgap=PANEL_HGAP, vgap=0)
        gd.add_panel(p)                                       # :140

    def _input_cell(self):
        """`:127-128` — the button and its listener, which ij1 writes as two statements.

        Separate from `add_panels` for `scale_dialog.ScaleDialog._unscale_cell`'s reason: the
        assignment into the field (`input = …`) and the binding
        (`input.addActionListener(this)`) stay one expression, because
        `generic_dialog.new_button` will not build a button without an action and the two ij1
        statements therefore cannot come apart even by accident.

        **The binding is a closure over which button this is**, where ij1's is one listener
        for both and a `source==input` test at `:145`. `generic_dialog.new_button`'s docstring
        is the ruling: *"a callable per button has already answered that question, so passing
        the source back would be passing in what the binding was made of"*. `action_performed`
        below keeps ij1's `s` as its argument, so the one expression ij1 derives at click time
        is still derived at click time.
        """
        self.input = generic_dialog.new_button(               # :127-128
            INPUT_LABEL, lambda: self.action_performed(INPUT_WORD))    # :145
        return self.input

    def _input_field(self):
        """`:130` — `new TextField(Prefs.get("batch.input", ""), 45)`."""
        self.input_field = generic_dialog.new_text_field(     # :130
            self.input_dir, FOLDER_FIELD_COLUMNS)
        return self.input_field

    def _output_cell(self):
        """`:135-136` — the second button, the second listener. See `_input_cell`."""
        self.output = generic_dialog.new_button(              # :135-136
            OUTPUT_LABEL, lambda: self.action_performed(OUTPUT_WORD))  # :145
        return self.output

    def _output_field(self):
        """`:138` — `new TextField(Prefs.get("batch.output", ""), 45)`."""
        self.output_field = generic_dialog.new_text_field(    # :138
            self.output_dir, FOLDER_FIELD_COLUMNS)
        return self.output_field

    def action_performed(self, which):
        """actionPerformed(ActionEvent), BatchConverter.java:143-151.

            Object source = e.getSource();
            String s = source==input?"Input":"Output";
            String path = IJ.getDirectory(s+" Folder");
            if (path==null) return;
            if (source==input) inputDir.setText(path);
            else outputDir.setText(path);

        **`s` is the whole of ij1's branch and it is read twice**: once to build the chooser's
        title and once to decide which field to write. The argument here is that `s` — `:144`
        and `:145`'s source comparison is the binding `_input_cell` made — so the two reads
        stay the two reads and the title is still `s + " Folder"` built at click time.

        **The title decides which arm of `IJ.getDirectory` runs**, and both of these miss all
        fourteen named titles (`IJ.java:1867-1903`), so both open the chooser. That is not an
        accident of naming: a button labelled *Input...* whose title happened to be `"image"`
        would silently return the current image's folder and never show a dialog.

        **The null return at `:147` is the cancel**, and it is also where `Macro.abort()`'s
        flag has already been set one frame down (`IJ.java:1909`) — so a user who opens this
        chooser and cancels it leaves the dialog standing with its field unchanged *and* the
        abort flag set, which the next `IJ.run` would see. ij1 does the same; the flag is
        cleared per command by `executer`.

        `setText` on a `Cell` is an assignment, and `ui/generic_dialog._write_back` is what
        carries it to the widget after this returns — the three-step shape `_caller_action`
        documents, and the reason a user who typed into the *other* field keeps what they
        typed.
        """
        path = get_directory(which + FOLDER_TITLE_SUFFIX)     # :145-146
        if path is None:                                      # :147
            return
        if which == INPUT_WORD:                               # :148
            self.input_dir = path                             # :149
            self.input_field.text = path
        else:                                                 # :150
            self.output_dir = path                            # :151
            self.output_field.text = path

    def convert(self, input_path, output_path):
        """run's tail, BatchConverter.java:28-99 — the four `IJ.error` arms and the loop.

        Reached with the two strings the dialog's fields would have held. The reference's own
        cell is the first arm and `tests/test_batch_rows.py` §3 grades it; the other three are
        transcribed beside it because they are the same statement four times and leaving three
        out would make the one that is measured look like the whole method.

        **`:44`'s first conjunct is dead on ij1's own side.** `!outputPath.equals("")` cannot
        be false there: `:34-37` has already returned for an empty output path. Transcribed as
        the comment below rather than as a branch, for `ij.get_directory`'s reason — a line
        credited with a mechanism it does not implement is `CONTEXT.md`'s twelfth caution.
        """
        if input_path == "":                                  # :29
            IJ.error(ERROR_TITLE, NO_INPUT_FOLDER)            # :30
            return                                            # :31
        if output_path == "":                                 # :34
            IJ.error(ERROR_TITLE, NO_OUTPUT_FOLDER)           # :35
            return                                            # :36
        if not is_directory(input_path):                      # :38-39
            IJ.error(ERROR_TITLE, BAD_INPUT_FOLDER + input_path)   # :40
            return                                            # :41
        # `:44`'s `!outputPath.equals("")` is unreachable — see the docstring.
        if not is_directory(output_path):                     # :43-44
            IJ.error(ERROR_TITLE, BAD_OUTPUT_FOLDER + output_path)  # :45
            return                                            # :46
        listing = os.listdir(input_path)                      # :48
        IJ.reset_escape()                                     # :49
        t0 = time.monotonic()                                 # :52
        for i, name in enumerate(listing):                    # :53
            if IJ.escape_pressed():                           # :54
                break                                         # :55
            path = os.path.join(input_path, name)             # :57
            if is_directory(path):                            # :58
                continue                                      # :59
            if (name.startswith(".") or name.endswith(".avi")
                    or name.endswith(".AVI")):                # :60
                continue                                      # :61
            IJ.show_status(f"{i}/{len(listing)}")             # :62
            IJ.show_progress_index(i + 1, len(listing))       # :63
            IJ.redirect_error_messages(True)                  # :65
            try:
                imp = opener.open_image(path, silent_mode=True)  # :69
            finally:
                IJ.redirect_error_messages(False)             # :70
            if imp is None:                                   # :71
                reader = ("Bio-Formats not found or"
                          if self.use_bio_formats else "IJ.openImage()")  # :72
                IJ.log(f"{reader} returned null: {path}")     # :73
                continue                                      # :74
            if self.scale != 1.0:                             # :76
                width = int(self.scale * imp.width)           # :77
                height = int(self.scale * imp.height)         # :78
                ip = imp.processor()                          # :79
                method = image_processor.set_interpolation_method(
                    self.interpolation_method)                # :80
                resized = image_processor.resize_averaging(   # :82
                    ip, width, height,
                    self.average_when_down_sizing,
                    method=method)
                imp.set_processor(None, resized.pixels, resized.image_type)
            if self.format == "8-bit TIFF" or self.format == "GIF":  # :85
                if imp.bit_depth() == 24:                     # :86
                    IJ.run(imp, "8-bit Color", "number=256")  # :87
                else:                                         # :88
                    IJ.run(imp, "8-bit", "")                  # :89
            IJ.save_as(imp, self.format,
                       os.path.join(output_path, name))       # :91
            imp.close()                                       # :92
        elapsed = time.monotonic() - t0                       # :95
        IJ.show_status(
            f"{len(listing)} files converted in {d2s(elapsed, 2)} seconds")
        IJ.show_progress(1.0)                                 # :96


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `batch02` has none.
MENU_ROWS = {
    "Convert...": "",                                         # IJ_Props.txt batch02
}

#: The class those labels run.
MENU_COMMAND = BatchConverter
