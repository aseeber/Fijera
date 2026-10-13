"""TRANSCRIPTION — ij/plugin/BatchMeasure.java, `Process > Batch > Measure...`.

32 lines, one row, and ~~*"the first statement is the whole refusal"*~~ — it is the whole
**row** now, as of [#561](https://github.com/aseeber/PyFiji/issues/561): `run`'s opening
line asks `IJ.getDirectory("Choose a Folder")` and every other line of the class is inside
the loop that answer feeds (`:12`, `:17-29`). There is no dialog of this class's own — the
three siblings in this submenu each build a `GenericDialog` first and this one does not,
which is why it was the only one of the four whose refusal was not the same as theirs and
why it is the one that reaches the chooser in a single statement.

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

WHY THE CHOOSER WAS NOT BUILT HERE, AND WHICH HALF OF THAT PRICE WAS RIGHT
===========================================================================
This section argued from #340 to #561 that the chooser was *"a mechanism with a ticket's
worth of decisions in it"* rather than 133 lines, and it named two reasons. **One of them
is discharged and the other is not**, which is the sharpest thing #561 measured, and both
halves are kept because a reader arriving at `ui/directory_chooser.py` needs to know which
is which.

The first reason **stands and is now a declared divergence on a row that runs**.
`DirectoryChooser` is the one arm of `IJ.getDirectory` that is a *dialog* rather than a path
expression, and ij1's is *"Swing's `JFileChooser` under `Java2.setSystemLookAndFeel()` ... a
Java widget wearing the Windows theme, not the shell's own folder picker"* where Qt's is the
shell's — **and nothing measured settles the difference**, which is as true today as when
`ui/generic_dialog._browse` first wrote it. `ui/open_dialog.py` is the control that makes
this a result rather than a worry: there the two toolkits provably converge on one `#32770`
window because neither draws it, and here ij1 names the Swing arm explicitly in its own
source. `command-effects.tsv:341`'s `dlg=JDialog[Choose a Folder]` is a *title on a modal
window*, which is what this port reproduces; the window itself is a different one.

The second reason is **discharged in full**, and the three pieces of state it named are the
three `ij1/directory_chooser.py` carries: the macro arm with no `path=` fallback (`:21-24` —
unlike `SaveDialog`, which is why a harness driving this row by `IJ.run` got a real dialog
and twenty times the milliseconds of its three siblings), the `setDefaultDirectory`
save-and-restore `IJ.getDirectory` wraps it in (`:1905`, `:1908`), and `Recorder.recordPath`
on the way out (`:122`). The warning was that *"a chooser built to make one row green would
skip all three"*; none is skipped, and the save-and-restore in particular turned out to be
the one a test can see from outside, because the chooser **writes** the static that
`IJ.getDirectory` puts back one frame up.

So the price was right about the decisions and wrong about which of them a ticket could
pay: the state was transcribable and the window was not.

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

WHAT IS BEHIND THE CHOOSER, AND THE ONE STATEMENT THAT IS STILL NOT
====================================================================
Two of the four calls in the loop were already here before #561 and are now reached:
`Analyzer.setMeasurement(LABELS, true)` (`:16`) is `analyzer.set_measurement` and
`IJ.openImage(path)` (`:22`) is `IJ.open_image`. What is not here is **the measurement
itself** — `IJ.run(imp, "Measure", "")` at `:25`, the three-argument static that runs one
command against a named image, which this port has no door for at all.

`MEASURE_ABSENT` is where that is declared, and it is **not** a `MENU_GAPS` entry: the row
runs, and a name in `command_survey.MECHANISM_NAMES` with no refusing row behind it is dead
vocabulary (`batch_converter.CONVERSION_ABSENT`'s rule). What it is instead is an *exposed*
arm in `tools/silent_arms.py`'s sense — a click that picks a folder with a readable image in
it reaches a raise — and that tool's `ROW_EXPOSURE` is the count that moves for it. Stated
plainly rather than hidden, because the honest description of this row today is *the chooser
works, the walk works, and measuring the image it found does not*.

**It is one statement and not a shortfall of this class.** `Analyze ▸ Measure` is a row of
its own with a mechanism of its own (`ij1/analyzer.py`'s header), so what would discharge
`MEASURE_ABSENT` is that row landing plus `IJ.run`'s three-argument door, and neither is
this module's.

NOT TRANSCRIBED
===============
* `IJ.redirectErrorMessages` (`:21`, `:23`) — the flag that sends an opener's error to the
  Log instead of to a dialog. `ij1/ij.py`'s `IJ.error` declares the same absence from the
  reading end: no PyFiji command sets it. **It is reached on every iteration now**, and the
  next bullet is why that is not harmless.
* **`:28`'s log line is unreachable on this port, and the reason is one method down.** ij1's
  `IJ.openImage` returns `null` for anything it cannot read, which is what `:24`'s
  `imp!=null` test is for; `ij1/opener.py` transcribes five of `Opener.openImage`'s twenty
  types (`Opener.java:333-386`) and **raises** for the other fifteen, by name. So a folder
  holding one `.txt` gives ij1 a log line and gives this row an `opener.NotTranscribed`
  naming the type. `NULL_IMAGE_LOG_PREFIX` is kept as the declaration of what ij1 writes
  there; nothing in this port can produce it.

  That is the row's **second** exposed arm and it is not this module's absence — it belongs
  to `ij1/opener.py` and would clear the day that module's switch grows the other fifteen.
  `tests/test_batch_rows.py` §8 drives it, so the exposure is measured rather than described.
* **`:22` and `:27`'s `!path.endsWith("/")` are dead on ij1's own side**, which is worth
  recording because the method reads as though a subdirectory were handled specially.
  `File.list()` returns *bare names* — no trailing separator — so `dir + list[i]` can never
  end in `/`, both tests are always true, and ij1 therefore asks `openImage` for the
  subdirectory, gets null, and logs it like any unreadable file. `CONTEXT.md`'s twelfth
  caution, and the statements are transcribed with their tests intact because they are ij1's.
* `IJ.run(ImagePlus, String, String)` (`:25`) — `MEASURE_ABSENT`.
"""
from __future__ import annotations

import os

from pyfiji.ij1 import analyzer
from pyfiji.ij1.ij import IJ, get_directory
from pyfiji.ij1.shortfall import NotTranscribed

#: `IJ.getDirectory`'s argument at `:12`, and therefore the `DirectoryChooser`'s title — the
#: string the reference's own cell records as `dlg=JDialog[Choose a Folder]`. Declared because
#: it is the term that selects the arm: `IJ.java:1867-1903` names fourteen titles and this is
#: not one of them, so it is the `else` at `:1904-1910`.
CHOOSER_TITLE = "Choose a Folder"

#: `Measurements.LABELS`, the one bit `:16` sets before the loop. `measurements.LABELS` is the
#: same 1024 and `analyzer.set_measurement` is the setter.
#:
#: ~~*"recorded here rather than built: it is behind the chooser, and a module that ran one
#: statement of a method it cannot enter would be writing system state for nobody"*~~ — **the
#: statement runs as of [#561](https://github.com/aseeber/PyFiji/issues/561)**, and the
#: sentence that justified not running it is the one that says why it matters now: it is a
#: *static*, so a row that goes no further than the walk still changes what the next
#: `Analyze ▸ Measure` reports. It is below both of `run`'s returns, so a **cancelled**
#: chooser writes nothing — which is the only reason the measured cell's invariant terms hold.
LABELS_OPTION = 1024                                          # measurements.LABELS

#: `:28`'s log line, for a directory entry the opener returned `null` for. ij1 writes it once
#: per unreadable file.
#:
#: ~~*"the reference's cell has none of them because the loop is never entered"*~~ — true of
#: the cell and no longer the reason. **Nothing in this port can produce this string at all**:
#: its guard is `imp is None`, and `IJ.open_image` raises for a type `ij1/opener.py` does not
#: transcribe where ij1 returns null. See the module docstring's second NOT TRANSCRIBED
#: bullet; `tests/test_batch_rows.py` §8 asserts the absence rather than describing it, which
#: is what keeps this a declaration instead of a claim.
NULL_IMAGE_LOG_PREFIX = "IJ.openImage() returned null: "

#: ~~`NOT_TRANSCRIBED_SENTENCE`~~ — **struck by
#: [#561](https://github.com/aseeber/PyFiji/issues/561), which built the mechanism.** It read:
#:
#:     "ij.io.DirectoryChooser, the 133-line Swing JFileChooser IJ.getDirectory opens for a
#:      title outside its table of fourteen (IJ.java:1904-1910) -- 'Choose a Folder' is
#:      BatchMeasure.run:12's and the other twenty lines of the class are the loop over what
#:      it returns, so no part of this row is reachable without it; the chooser is
#:      DIRECTORIES_ONLY under Java2.setSystemLookAndFeel with its approve button relabelled
#:      Select (DirectoryChooser.java:45, :55, :75, :85), its macro arm reads
#:      Macro.getValue(options, title, null) with no path= fallback (:22-24), and a null
#:      answer aborts the caller one frame up at IJ.java:1909"
#:
#: Every clause of it is still true of ij1 and two of them are now the part this port
#: **diverges** on rather than the part it lacks — `Java2.setSystemLookAndFeel` and the
#: approve button's word, both named in `ui/directory_chooser.py`. The constant is deleted
#: rather than kept, because `tests/test_command_registry.py`'s dead-vocabulary rule reads
#: live refusal sentences and a constant nothing raises is exactly what it is for
#: (`scale_dialog`'s note on its own, #553).

#: `:25`'s one statement, and the only part of this class a click can reach and not execute.
#: **Not a `MENU_GAPS` entry**: the row runs, and a `command_survey.MECHANISM_NAMES` name
#: with no refusing row behind it is dead vocabulary. What counts it is
#: `tools/silent_arms.py`'s `ROW_EXPOSURE`, and the module docstring argues why that is the
#: honest place for it.
MEASURE_ABSENT = (
    "IJ.run(ImagePlus,String,String) (:25), the three-argument static that runs one command "
    "against a named image rather than against whichever is in front. ij1/ij.py has no "
    "overload of it at all -- the two-argument IJ.run(String,String) is not this door with a "
    "default, because this one sets the image as the temp current one and restores it "
    "(IJ.java:313-327) -- and the command it would run is Analyze > Measure, a row with a "
    "mechanism of its own (ij1/analyzer.py). So this loop opens every image in the folder "
    "and stops one statement before measuring it")


def _refuse_measure():
    """The loop's raiser. See `MEASURE_ABSENT`."""
    raise NotTranscribed(f"PyFiji has no {MEASURE_ABSENT} yet")


def file_list(directory):
    """`(new File(dir)).list()`, `:14` — **including Java's null, which `:15` tests for.**

    `File.list()` returns null *"if this abstract pathname does not denote a directory, or
    if an I/O error occurs"*, and ij1 tests for exactly that one line later. Python's
    `os.listdir` raises for both cases instead, so the null is restored here rather than let
    the raise through — `batch_processor.macro_path`'s finding on a different operator, and
    `batch_converter.is_directory`'s on the same class.

    The order is the filesystem's on both sides: `File.list()` makes no promise about it and
    neither does `os.listdir`, so a port that sorted would be inventing a guarantee ij1 does
    not have. The `startsWith(".")` skip at `:18` is what makes the order not matter for the
    one thing this row does with it.
    """
    try:
        return os.listdir(directory)                          # :14
    except OSError:
        return None                                           # :15's null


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
        method's body never names it.

        **The cancel is two returns and no throw here, where the committed cell records a
        throw**, and that is `ij1/macro.py`'s ruling rather than this row's: `IJ.getDirectory`
        calls `Macro.abort()` when the chooser comes back null (`IJ.java:1909`), which throws
        `RuntimeException(MACRO_CANCELED)` **only on a thread whose name ends `Macro$`**. The
        reference harness drove this row from one; PyFiji names a command thread after its
        command, so the flag is set and `:13` returns quietly. `command-effects.tsv:341`'s
        `threw=` term is therefore the one half of that cell this port answers differently on
        purpose, and `macro.aborted()` is what a test reads instead.

        **`Analyzer.setMeasurement(LABELS, true)` at `:16` is below both returns**, so a
        cancelled chooser leaves it untouched — which matters because it is a *static* and
        the next row to measure anything sees it. The one piece of application state this row
        writes before it can fail, and it writes it only on the path where a folder was
        actually picked.

        `:22`'s `!path.endsWith("/")` and `:27`'s are **the same test twice and both are
        always true** — see the module docstring's fourth NOT TRANSCRIBED bullet. They read as
        a silent skip for subdirectories and are nothing of the kind, because `File.list()`
        returns bare names. Transcribed with their tests intact, because they are ij1's
        statements and a port that dropped them would be asserting the opposite reading.
        """
        dir_ = get_directory(CHOOSER_TITLE)                   # :12
        if dir_ is None:                                      # :13
            return
        listing = file_list(dir_)                             # :14
        if listing is None:                                   # :15
            return
        analyzer.set_measurement(LABELS_OPTION, True)         # :16
        for i in range(len(listing)):                         # :17
            if listing[i].startswith("."):                    # :18
                continue
            path = dir_ + listing[i]                          # :19
            IJ.show_progress_index(i + 1, len(listing))       # :20
            # `:21` and `:23`'s `IJ.redirectErrorMessages` bracket the open and have no
            # counterpart — see the module docstring's NOT TRANSCRIBED.
            imp = IJ.open_image(path) if not path.endswith("/") else None    # :22
            if imp is not None:                               # :24
                # `:26`'s `imp.close()` sits below the refusal and so cannot be written as
                # a statement — `CONTEXT.md`'s twelfth caution. Nothing leaks by its
                # absence: `IJ.openImage` returns an `ImagePlus` that was never shown
                # (`ij1/ij.py`'s `open_image`), so there is no window and no
                # `WindowManager` entry to close, and the object is dropped with the frame.
                _refuse_measure()                             # :25
            elif not path.endswith("/"):                      # :27
                IJ.log(NULL_IMAGE_LOG_PREFIX + path)          # :28


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `batch01` has none,
#: where `batch03` (`ij1/batch_processor.py`) has one. The value is `batch01`'s argument,
#: which is nothing: a bare class name in the props file is `run("")`.
MENU_ROWS = {
    "Measure...": "",                                         # IJ_Props.txt batch01
}

#: The class those labels run.
MENU_COMMAND = BatchMeasure
