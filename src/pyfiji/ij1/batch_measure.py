"""TRANSCRIPTION — ij/plugin/BatchMeasure.java, `Process > Batch > Measure...`.

32 lines, one row, and **the first statement is the whole refusal**: `run`'s opening line
asks `IJ.getDirectory("Choose a Folder")` and every other line of the class is inside the
loop that answer feeds (`:12`, `:17-29`). There is no dialog of this class's own — the three
siblings in this submenu each build a `GenericDialog` first and this one does not, which is
why it is the only one of the four whose refusal is not the same as theirs.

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
    f"IJ.getDirectory({CHOOSER_TITLE!r}), the else arm at IJ.java:1904-1910 that opens a "
    "DirectoryChooser and aborts the caller when it is cancelled (:1909) -- "
    "BatchMeasure.run:12 asks for it as its first statement and the other twenty lines of "
    "the class are the loop over what it returns, so no part of this row is reachable "
    "without it; ij1/ij.py builds four of the fourteen titles this method answers by name "
    "and a title outside that table is a dialog rather than a typo")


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
