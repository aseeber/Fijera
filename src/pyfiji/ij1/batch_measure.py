"""TRANSCRIPTION — ij/plugin/BatchMeasure.java, `Process > Batch > Measure...`.

32 lines, one row, and **the first statement is the whole refusal**: `run`'s opening line
asks `IJ.getDirectory("Choose a Folder")` and every other line of the class is inside the
loop that answer feeds (`:12`, `:17-29`). There is no dialog of this class's own — the three
siblings in this submenu each build a `GenericDialog` first and this one does not, which is
why it is the only one of the four whose refusal is not the same as theirs.

**THE MECHANISM IT NAMES IS THE CHOOSER NOW, AND #500 IS WHY.** This row refused on
`IJ.getDirectory`'s unbuilt arms from #321 to
[#500](https://github.com/aseeber/PyFiji/issues/500), alongside six others, and it was the
only one of the seven that was **not** waiting on an arm: all ten unbuilt arms were path
expressions and this title is not in the table at all, so it is the `else` at
`IJ.java:1904-1910`. #500 built the ten and the name retired; this row's wall was never
part of it and is unchanged. So the re-filing moves no work and corrects a classification
that was wrong from the day it was made — *a mechanism is named for what a row waits on*
(#290), and a row waiting on a dialog filed under a group of path expressions is the same
defect `command_survey.MECHANISM_NAMES`' `ResultsTable` tightening found in #327, arriving
from the dispatch side rather than from the regex side.

WHY THE CHOOSER IS NOT BUILT HERE, WITH THE WIDGET SITTING IN THE TREE
=======================================================================
`ui/generic_dialog._browse`'s `dir` arm is `QFileDialog.getExistingDirectory`, so PyFiji
*has* a folder picker and a 133-line class is not a lot of lines. It is still not built,
for two reasons that are both about ownership rather than cost.

The first is that `DirectoryChooser` is the one arm of `IJ.getDirectory` that is a
**dialog** rather than a path expression, and `_browse`'s own docstring has the fidelity
question standing open against it: ij1's is *"Swing's `JFileChooser` under
`Java2.setSystemLookAndFeel()` ... a Java widget wearing the Windows theme, not the
shell's own folder picker"*, where Qt's is Qt's, **and nothing measured settles the
difference**. That is a declared divergence on a Browse button today and would become a
row's whole recorded behaviour here — `command-effects.tsv:341`'s `dlg=JDialog[Choose a
Folder]` is the only term that row has besides the throw.

The second is that the class has state of its own that no `_browse` call exercises: a
macro arm with no `path=` fallback (`:21-24` — unlike `SaveDialog`, which is why a
harness driving this row by `IJ.run` got a real dialog and twenty times the milliseconds
of its three siblings), the `setDefaultDirectory` save-and-restore `IJ.getDirectory`
wraps it in (`:1905`, `:1908`), and `Recorder.recordPath` on the way out (`:122`). A
chooser built to make one row green would skip all three.

So it is a mechanism with a ticket's worth of decisions in it, and this module names it.

WHAT THE COMMITTED CELL DID, AND IT IS THE ONLY ONE OF THE FOUR THAT PUT A WINDOW ON SCREEN
==========================================================================================
`docs/wayfinder/command-effects.tsv:341`, both specimens agreeing:

    outcome=THREW
    threw=java.lang.RuntimeException: Macro canceled; dlg=JDialog[Choose a Folder]

and **no `log=` term at all**, where the submenu's other three rows each record one. The
`dlg=` term is the `DirectoryChooser` this row opened, and the throw is `IJ.getDirectory`'s
own: `IJ.java:1909` is `if (dir==null) Macro.abort()`, so a chooser the harness cancelled
aborts one frame below this class rather than inside it.

**The reference measured the difference in milliseconds and it is the loudest term in the
row.** `ms_a=1208` and `ms_b=1193` here, against `53`/`60`, `52`/`54` and `60`/`58` for
`Convert...`, `Macro... ` and `Virtual Stack...` — twenty times the others, on a harness arm
that does the same thing to every row. A Swing `JFileChooser` reached the screen and was
dismissed; the other three were answered by the dialog-accepting arm in a single frame.
`docs/wayfinder/batch-rows.md` §2.

WHAT IS BEHIND THE CHOOSER, AND WHY NONE OF IT IS THE FIRST ABSENCE
===================================================================
Two of the four calls in the loop are already here, which is worth recording because it
would otherwise read as though the class were deep: `Analyzer.setMeasurement(LABELS, true)`
(`:16`) is `analyzer.set_measurement` and `IJ.openImage(path)` (`:22`) is
`opener.open_image`. What is not here is the measurement itself — `IJ.run(imp, "Measure",
"")` at `:25` is the `Analyze ▸ Measure` row, which refuses on a mechanism of its own
(`ij1/analyzer.py`'s header) — and that is two statements *below* the chooser on a path no
click of this row reaches. A refusal is placed where the click stops, so it is placed at
`:12`.

NOT TRANSCRIBED
===============
* `IJ.redirectErrorMessages` (`:21`, `:23`) — the flag that sends an opener's error to the
  Log instead of to a dialog. `ij1/ij.py`'s `IJ.error` declares the same absence from the
  reading end: no PyFiji command sets it.
* `IJ.run` (`:25`) — the three-argument static that runs one command against a named image.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `IJ.getDirectory`'s argument at `:12`, and therefore the `DirectoryChooser`'s title — the
#: string the reference's own cell records as `dlg=JDialog[Choose a Folder]`. Declared because
#: it is the term that selects the arm: `IJ.java:1867-1903` names fourteen titles and this is
#: not one of them, so it is the `else` at `:1904-1910`.
CHOOSER_TITLE = "Choose a Folder"

#: `Measurements.LABELS`, the one bit `:16` sets before the loop. `measurements.LABELS` is the
#: same 1024 and `analyzer.set_measurement` is the setter, so this line is transcribable and
#: is recorded here rather than built: it is behind the chooser, and a module that ran one
#: statement of a method it cannot enter would be writing system state for nobody.
LABELS_OPTION = 1024                                          # measurements.LABELS

#: `:28`'s log line, for a directory entry the opener returned `null` for. ij1 writes it once
#: per unreadable file; the reference's cell has none of them because the loop is never
#: entered. `thread_lister.WINDOW_TITLE`'s reason for declaring a string nothing yet prints.
NULL_IMAGE_LOG_PREFIX = "IJ.openImage() returned null: "

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `command_survey.MECHANISM_NAMES` entry to match a live refusal — so
#: the reading about what is behind the chooser stays in this module's docstring and never
#: inside the refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.io.DirectoryChooser, the 133-line Swing JFileChooser IJ.getDirectory opens for a "
    f"title outside its table of fourteen (IJ.java:1904-1910) -- {CHOOSER_TITLE!r} is "
    "BatchMeasure.run:12's and the other twenty lines of the class are the loop over what "
    "it returns, so no part of this row is reachable without it; the chooser is "
    "DIRECTORIES_ONLY under Java2.setSystemLookAndFeel with its approve button relabelled "
    "Select (DirectoryChooser.java:45, :55, :75, :85), its macro arm reads "
    "Macro.getValue(options, title, null) with no path= fallback (:22-24), and a null "
    "answer aborts the caller one frame up at IJ.java:1909")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class BatchMeasure:
    """BatchMeasure, BatchMeasure.java:9-32. `PlugIn`, one row, no fields and no dialog."""

    def run(self, arg):
        """run(String), BatchMeasure.java:11-30. **`arg` is read by nothing.**

            String dir = IJ.getDirectory("Choose a Folder");
            if (dir==null) return;
            String[] list = (new File(dir)).list();
            if (list==null) return;
            Analyzer.setMeasurement(Measurements.LABELS, true);
            for (int i=0; i<list.length; i++) { ... }

        `IJ_Props.txt`'s `batch01` carries no argument, so this row's `arg` is `""`, and the
        method's body never names it. The refusal is at the first statement because the
        first statement is where the click stops.
        """
        _refuse()                                             # :12


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `batch01` has none,
#: where `batch03` (`ij1/batch_processor.py`) has one.
MENU_GAPS = {
    "Measure...": NOT_TRANSCRIBED_SENTENCE,                   # IJ_Props.txt batch01
}
