"""TRANSCRIPTION — ij/plugin/BatchConverter.java, `Process > Batch > Convert...`.

154 lines, one row, and **the row is a dialog with two folder fields in it.** `run`'s first
statement is `showDialog()` (`:26`), and `showDialog`'s second is `addPanels(gd)` (`:103`),
which builds a `java.awt.Panel` of a `Button` and a 45-column `TextField` and hands it to
`gd.addPanel(p)` (`:132`, `:140`).

~~*"That call is the absence: PyFiji's `GenericDialog` makes every widget it shows inside
the `add*` method that names it, so there is no door for a component the dialog did not
build."*~~ — the door was built by
[#553](https://github.com/aseeber/PyFiji/issues/553) and this row did not move, which is
that ticket's finding arriving here. `generic_dialog.add_panel` is nine statements and
`generic_dialog.new_panel` is the component a caller makes; what this method cannot build
is the **`Button`**, because a `Button` cell carries its own listener here and these two
open a folder chooser PyFiji has not got. `NOT_TRANSCRIBED_SENTENCE` is where the row now
waits and `ij1/batch_measure.py` is where that chooser is priced — one submenu, **all four
of its rows**, one mechanism, reached at two different depths: `Measure...` calls the chooser
itself (`BatchMeasure.java:12`) and the other three reach it through a Button.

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

**That arm is transcribed here and this module's `run` cannot reach it**, which is the one
thing about this file a reader has to hold: the dialog is the gap, the four `IJ.error`
returns behind it are not, and `convert` is where they live so that the committed cell can
grade them. `tests/test_batch_rows.py` §3 drives `convert("", "")` and asserts the log line
above to the byte. `docs/wayfinder/batch-rows.md` §3.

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
* `BatchConverter.actionPerformed` (`:143-151`) and the `ij.io.DirectoryChooser` behind it —
  the mechanism this row waits on. ~~*"`GenericDialog.addPanel` (`:132`, `:140`) … declared
  in `command_survey.MECHANISM_NAMES` as of
  [#340](https://github.com/aseeber/PyFiji/issues/340)"*~~, until
  [#553](https://github.com/aseeber/PyFiji/issues/553) paid that name and retired it.
* `GenericDialog.setOKLabel` (`:111`) — the `Convert` button. `gel_analyzer.py:283` declares
  the same call absent under its own `NOT_TRANSCRIBED["ok-label"]`, and `image_plus.py:2169`
  declares it a third time.
* `IJ.saveAs` (`:91`) — the write at the end of the conversion loop, and the reason `convert`
  stops where it does rather than at the opener.
* `IJ.redirectErrorMessages` (`:65`, `:70`) — the flag that sends an opener's error to the
  Log instead of to a dialog.
"""
from __future__ import annotations

import os

from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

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

#: The mechanism this row waits on. One sentence, for
#: `tests/test_command_registry.py`'s disjointness rule — the reading about the widgets above
#: it and the arms below it is in this module's docstring, never inside the refusal.
#:
#: **Re-aimed by [#553](https://github.com/aseeber/PyFiji/issues/553)**, which built the
#: container this used to name. It read:
#:
#:     "GenericDialog.addPanel, which BatchConverter.addPanels calls twice (:132, :140) to
#:      put a java.awt.Panel of a Button and a 45-column TextField into the Batch Convert
#:      dialog -- showDialog reaches it as its second statement (:103), before the two
#:      addChoices, the addNumericField and the addCheckbox that ij1/generic_dialog.py does
#:      build, so the row stops on the one widget call of this dialog that has no
#:      counterpart rather than on any of the four it shares with every other dialog here"
#:
#: and every clause of it was true until the day the counterpart existed. What is left is
#: the **listener**, which that sentence never mentioned: `:128` and `:136` are
#: `input.addActionListener(this)` and `output.addActionListener(this)`, and
#: `actionPerformed:143-151` is one call to the folder chooser. #549's rule — a refusal
#: whose stated obstacle has been removed is a false red, and the cure is to state the
#: obstacle that is left.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.io.DirectoryChooser, which both Buttons of this dialog open: BatchConverter."
    "addPanels builds Input... and Output... with addActionListener(this) at :128 and :136, "
    "and actionPerformed:146 is IJ.getDirectory(s+\" Folder\") -- a title outside IJ.java:"
    "1867-1903's fourteen, so it is the chooser arm, the same one Measure... waits on and "
    "the one ij1/batch_measure.py prices as a ticket's worth of decisions rather than a "
    "133-line class. A Button cell in this port carries its listener (generic_dialog."
    "Cell.action) and one built without it would draw and do nothing, which is worse than a "
    "refusal under ADR 0018 section 2, so this method stops at the Button and not at the "
    "Panel around it")

#: The conversion loop's own gap, `:48-99`. **Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name**: no click of this row reaches it, because the
#: dialog above refuses first, and a second name in the queue with no row behind it is dead
#: vocabulary. `channel_arranger.PANEL_ABSENT`'s rule, from the other side — there the row
#: runs and the named arm is unreachable, here the row refuses earlier.
CONVERSION_ABSENT = (
    "IJ.saveAs(ImagePlus,String,String) (:91), the write this loop exists for -- "
    "ij1/file_saver.py saves a TIFF and ij1/writer.py is ij.plugin.filter.Writer, but the "
    "static that dispatches eleven format names onto them is not here")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def _refuse_conversion():
    """The loop's raiser, which no row reaches. See `CONVERSION_ABSENT`."""
    raise NotTranscribed(f"PyFiji has no {CONVERSION_ABSENT} yet")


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

    **The two `TextField`s are plain strings here**, and that is a declared divergence rather
    than a shortcut: `inputDir` and `outputDir` (`:22`) are the widgets `addPanels` builds,
    and `run` reads them with `getText()` at `:28` and `:33`. With no way to build the panel
    there is no widget to read, so the field holds the text the widget would have held — the
    value `Prefs.get("batch.input", "")` would have seeded it with, which is `""`.

    The five statics at `:15-19` are ij1's dialog memory and are **per-JVM**, not
    per-instance: `format`, `scale`, `useBioFormats`, `interpolationMethod` and
    `averageWhenDownSizing` survive a cancelled dialog and the next click sees them. They are
    the answers `showDialog` reads back at `:115-119` and are declared here as instance state
    seeded from ij1's own initialisers, because nothing can write them without the dialog.
    """

    def __init__(self):
        self.input_dir = FOLDER_DEFAULT                       # :22, :130
        self.output_dir = FOLDER_DEFAULT                      # :22, :138
        self.format = FORMATS[0]                              # :15
        self.scale = 1.0                                      # :16
        self.use_bio_formats = False                          # :17
        self.interpolation_method = 1                         # :18, ImageProcessor.BILINEAR
        self.average_when_down_sizing = False                 # :19

    def run(self, arg):
        """run(String), BatchConverter.java:25-99. **`arg` is read by nothing.**

            if (!showDialog())
                return;
            String inputPath = inputDir.getText();
            ...

        `IJ_Props.txt`'s `batch02` carries no argument. The guard is ij1's own seam between
        the dialog and the work, and it is the seam this module refuses on: `show_dialog`
        raises rather than returning a boolean, so the tail below it is reachable only
        through `convert`.
        """
        if not self.show_dialog():                            # :26-27
            return
        self.convert(self.input_dir, self.output_dir)         # :28-99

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

        **Every call here but two is built.** `GenericDialog(title)`, `set_insets`,
        `add_choice`, `add_numeric_field`, `add_checkbox`, `show_dialog`, `was_canceled`,
        `get_next_choice`, `get_next_choice_index`, `get_next_number` and `get_next_boolean`
        are all in `ij1/generic_dialog.py`. The two that are not are `addPanel`, reached
        first, and `setOKLabel`, which would be reached nine lines later — so this dialog
        would refuse twice over, and the refusal is placed at the earlier one.

        `:107`, `:110` and `:117`/`:120` are commented out in ij1 — a `Height (pixels):`
        string field and a `Read images using Bio-Formats` checkbox, with `useBioFormats`
        left a static nothing can now set. `:66-67`'s Bio-Formats arm is therefore dead on
        ij1's own side, which is `CONTEXT.md`'s twelfth caution and is recorded rather than
        transcribed.
        """
        gd = GenericDialog(DIALOG_TITLE)                      # :102
        self.add_panels(gd)                                   # :103

    def add_panels(self, gd):
        """addPanels(GenericDialog), BatchConverter.java:124-141.

            Panel p = new Panel();
            p.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
            input = new Button("Input...");
            input.addActionListener(this);
            p.add(input);
            inputDir = new TextField(Prefs.get("batch.input", ""), 45);
            p.add(inputDir);
            gd.addPanel(p);

        ~~*"**Not one statement of this method is transcribable, and `addPanel` is why.** The
        `Panel`, the `Button` and the `TextField` are `java.awt` classes PyFiji has no
        counterpart for … what has no counterpart is the seam that would let a *caller* put
        one there."*~~ — [#553](https://github.com/aseeber/PyFiji/issues/553) built that seam
        and **six of this method's eight statements are transcribable now**: `new Panel()`
        with its `FlowLayout` is `generic_dialog.new_panel`, the 45-column `TextField` is a
        `Cell`, and `gd.addPanel(p)` is a method. The two that are not are `:128` and `:136`,
        `addActionListener(this)`, and they are the two the row waits on — which is the
        exact inversion of what the struck sentence predicted: the container was cheap and
        the binding is the ticket.

        It is placed here, at the `Button`, rather than at the `addPanel` below it, for
        `ij1/lut_editor.py`'s reason (*"the refusal is placed where the widget would be
        built, not where ij1 calls `addPanel`"*) and for one this ticket adds:
        `generic_dialog.new_button` raises on an absent action, so a refusal written any
        lower would be a second spelling of a guard the constructor already makes.
        """
        _refuse()                                             # :127-128, :135-136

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
        _refuse_conversion()                                  # :48-99


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `batch02` has none.
MENU_GAPS = {
    "Convert...": NOT_TRANSCRIBED_SENTENCE,                   # IJ_Props.txt batch02
}
