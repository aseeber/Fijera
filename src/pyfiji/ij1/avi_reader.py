"""TRANSCRIPTION — ij/plugin/AVI_Reader.java, `File > Import > AVI...`.

**1,634 lines — the largest class of the seven this submenu's ticket touched — and the
dialog in front of them is 56 of them.** From
[#331](https://github.com/aseeber/PyFiji/issues/331) to
[#500](https://github.com/aseeber/PyFiji/issues/500) the row did not reach the demuxer
*or* the dialog, because the dialog's second statement asked for a directory PyFiji could
not name:

    if (path==null || path.length()==0)                                            :512
        path = Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi");            :513

`path` is `arg` (`:303`), and every menu row's argument is `""` — the props entry
(`import11`) is a bare class name. **Java evaluates that second argument before it calls
`Prefs.get`**, so `IJ.getDir("downloads")` runs on every invocation of this row whether
the `avi.reader.path` preference exists or not.

#500 built that arm, and **this module's own prediction of what would happen next was
exact**: *"Build it and the next absence is the demuxer."* `show_dialog` is transcribed
whole below and needed nothing PyFiji lacks but the `Recorder` flag every dialog in this
tree already names, so the refusal travelled all 56 lines and landed on `run`'s `:307`.
What the prediction did not say — and what is worth keeping — is that *a mechanism in
front of a dialog hides whether the dialog is buildable*: this row looked like a 1,634-line
wall with a one-line gate, and it is a 56-line dialog, a one-line gate and a 1,578-line
wall. Nothing in the tree could have told the two apart while the gate was shut, which is
`docs/wayfinder/empty-cells.tsv`'s argument arriving at a refusal rather than at a cell.

THE CELL, AND WHY EVEN THE ERROR PATH HAS NO FAITHFUL FORM
==========================================================
`docs/wayfinder/command-effects.tsv:58`, both specimens:

    outcome=OK   wins=Results>Results|Log
    log=none>AVI Reader: An error occurred reading the AVI file.
        java.io.FileNotFoundException: <home>/...
        java.io.RandomAccessFile.open0(Native Method)
        java.io.RandomAccessFile.open(RandomAccessFile.java:316)

The reference's `path=` key is `open=`/`avi=` here (`:507-510` rewrites it) and never
matched, so the run used whatever `avi.reader.path` held on the measuring machine — a
`<home>` path the redaction pass collapsed (`docs/wayfinder/command-effects.md:595-596`) —
`openAndReadHeader` threw `FileNotFoundException` at `new RandomAccessFile` (`:633`), and
`exceptionMessage` (`:1479-1486`) built the message as

    e + "\\n" + e.getStackTrace()[0] + "\\n" + e.getStackTrace()[1]

**Those last two lines are JVM stack frames of the JDK's own native file open, and nothing
transcribed in Python can produce them.** `open0(Native Method)` is not a fact about ij1 at
all. So this cell is *unanswerable* in the sense `tests/test_gel_analyzer.py` counts, and
that reading survives #500 unchanged: paying the `downloads` arm moved the row 56
statements and did not make its recorded observable reproducible.

**It also explains why that cell has no `prefs=` term where `File ▸ Save As ▸ Image
Sequence... `'s has one.** Both rows write a preference in their dialog — `:534` here,
`StackWriter:209` there — and both writes ran. The difference is that the measuring
machine already held `avi.reader.path`, so `Prefs.set` wrote back what was there and the
snapshot saw nothing move; it held no `save.sequence.dir`, so that one shows as `+`.
A preference write is invisible to this instrument exactly when the preference already
agrees, which is a property of the machine and not of the row.

WHAT A FAITHFUL FORM WOULD NEED
================================
The demuxer: a RIFF chunk walk, `BITMAPINFOHEADER`, the AVI-2 `indx`/`ix00` indices, eight
uncompressed pixel layouts and four YUV subsamplings, MJPG with Huffman tables synthesised
(`:1488-1560`), and **no AVI file anywhere in this repository's evidence** — no
`command-effects.tsv` cell reads one, no `File ▸ Open Samples` row is one. ADR 0012's rule
is that a transcription with no specimen is a guess wearing a citation, so that work needs
a purpose-built reference before it needs a transcriber. `docs/wayfinder/import-rows.md`
§5 is the reading.

The half a *click* wants needs one more thing than the half the reference took, and it is
named rather than counted twice: `staticIsVirtual` is `true` (`:204`), so the
*Use Virtual Stack* box is ticked by default and the reader behind it is
`ij.VirtualStack` as well as the demuxer. `docs/wayfinder/macro-fork.tsv:58`'s
*one arm of two* on the `checkbox` family.
"""
from __future__ import annotations

import math
import pathlib

from pyfiji.ij1 import generic_dialog, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FONT10, IJ, add_separator
from pyfiji.ij1.shortfall import NotTranscribed

#: `private static final String PATH_KEY`, `:207` — the preference this row remembers its
#: last file in, and the key whose *default* refused until
#: [#500](https://github.com/aseeber/PyFiji/issues/500).
#:
#: Derived from `prefs.AVI_READER_PATH` rather than spelled, which is
#: `stack_writer.DIR_KEY`'s shape and arrived for the same reason in the same ticket: the
#: key is in the registry now, and the registry's name carries the leading dot `ijPrefs`
#: stores dotted keys under.
PATH_KEY = prefs.AVI_READER_PATH.name.lstrip(".")

#: `:513`'s file name, appended to the directory the `downloads` arm answers.
#: `prefs.AVI_READER_PATH` is where the two are composed.
DEFAULT_FILE_NAME = "movie.avi"

#: The arm of `IJ.getDirectory` `:513` reaches. `IJ.getDir` is an alias
#: (`IJ.java:1927-1930`), and the title is lower-cased before dispatch (`:1867`), so this
#: is the spelling `ij.NAMED_DIRECTORY_TITLES` carries.
DIRECTORY_ARM = "downloads"

#: `GenericDialog("AVI Reader")`, `:514`'s dialog title, and `error`'s title at `:1476`.
DIALOG_TITLE = "AVI Reader"

#: `exceptionMessage`'s leading sentence, `:1485`. The two lines after it are
#: `e.getStackTrace()[0]` and `[1]` — see the module docstring on why that makes this row's
#: recorded cell unanswerable rather than merely unbuilt.
ERROR_PREFIX = "An error occurred reading the AVI file.\n \n"


#: `staticIsVirtual`, `staticConvertToGray`, `staticFlipVertical` (`:202-204`) — the three
#: dialog parameters that outlive a click, read at `:503-505` and written at `:549-551`,
#: both behind `if (!IJ.isMacro())`. **`staticIsVirtual` is the one with an initialiser**,
#: so a click's *Use Virtual Stack* box is ticked by default and the reference's macro arm
#: read it unticked — `docs/wayfinder/macro-fork.tsv:58`'s *one arm of two*.
STATIC_IS_VIRTUAL = True
STATIC_CONVERT_TO_GRAY = False
STATIC_FLIP_VERTICAL = False

#: `:517`'s message, under the file field. `IJ.font10` and `Color.darkGray` are its other
#: two arguments, the same three-argument `addMessage` `FolderOpener` and `StackWriter` use.
DRAG_AND_DROP_MESSAGE = "drag and drop target"

#: `:528`'s message, under the *Last:* field. Two lines, and the second is indented by
#: three spaces in ij1's literal — which makes it a `MultiLineLabel` rather than a `Label`
#: (`GenericDialog.java:794-795`), so the dialog's height is not a peer's.
LAST_FRAME_NOTE = ("* Leave empty or set to 0 for reading to the end.\n"
                   "   Also accepts e.g. -5 to skip last 5 frames.")

#: The mechanism **a click** on this row waits on, and it is nine lines short of the reader.
#:
#: **Not the `MENU_GAPS` value since [#507](https://github.com/aseeber/PyFiji/issues/507)** —
#: see that declaration for why, and `DEMUXER_SENTENCE` below for what replaced it. Kept,
#: because a click really does stop here and the two-arm reading is the finding; it is just
#: not the reading the queue counts.
#:
#: One sentence, because `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires exactly one
#: `MECHANISM_NAMES` entry to match a live refusal. **It no longer matches one at all**,
#: because #507 retired `ij.gui.MultiLineLabel` from that table, so this string is now prose
#: rather than vocabulary and `mechanism_named` would answer `None` for it.
#:
#: **[#500](https://github.com/aseeber/PyFiji/issues/500) re-aimed this and the prediction
#: it was re-aimed on turned out to be half right.** This module had written down what
#: would happen when `IJ.getDir("downloads")` was built — *"Build it and the next absence
#: is the demuxer"* — and the demuxer is what the **macro** arm reaches, `DEMUXER_SENTENCE`
#: below. A *click* does not get that far: `:529`'s `addMessage` is a two-line string, so
#: `GenericDialog.addMessage` builds an `ij.gui.MultiLineLabel` rather than a `Label`
#: (`GenericDialog.java:794-795`) and `ij1/generic_dialog.py` cannot lay the dialog out.
#:
#: So the prediction was right about the statement and wrong about the arm, and the reason
#: is one this repository has written down twice before from the other side: **a dialog
#: that a macro builds and disposes is not a dialog that has been laid out.** #144's
#: finding, arriving at a *refusal* rather than at a cell — the measured outcome and the
#: clicked outcome differ, and `NeedsMechanism` is what a click gets.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.gui.MultiLineLabel, which GenericDialog.addMessage builds instead of a Label when "
    "the message has a newline in it (GenericDialog.java:794-795) and AVI_Reader.showDialog"
    ":529 passes a two-line note about the Last: field. It is a Canvas that measures its "
    "own lines, so its height is not a peer's and ij1/generic_dialog.py has no form for it "
    "-- the one widget of eight this dialog asks for that this port cannot place. A macro "
    "builds and disposes the dialog without laying it out, which is why the committed cell "
    "for this row reached nine statements further down")

#: What `run:307` raises when the dialog **was** laid out — the macro arm, and the one the
#: reference took.
#:
#: ~~**Not a live refusal**: no label carries it, so `command_survey` does not count it and
#: `test_the_patterns_are_disjoint_over_every_live_refusal` never sees it.~~ **It is the live
#: refusal as of [#507](https://github.com/aseeber/PyFiji/issues/507)**: `MENU_GAPS` carries
#: it, `command_survey` counts it, and `AVI_Reader's RIFF demuxer` is declared in
#: `MECHANISM_NAMES` and sited in `mechanism_reach.SITES`. That name was declared once before
#: and taken out again inside one ticket (#500, whose comment in that table tells the story);
#: this is its second declaration and the first that a measurement rather than a prediction
#: put there.
#:
#: It was always here for `stack_writer.NOT_TRANSCRIBED_SENTENCE`'s reason — a raise with no
#: sentence is the thing this module spent two tickets arguing against — and because it is
#: the answer to *what does paying `ij.gui.MultiLineLabel` buy this row*, which is a question
#: the queue's largest-first ordering invites and cannot answer. **The answer turned out to
#: be `nothing`, and that is what moved the filing**: #502's rule reads the question the
#: other way round, so a sentence written to say what the queue could not see became the
#: evidence that the queue was looking at the wrong arm.
DEMUXER_SENTENCE = (
    "AVI_Reader's RIFF demuxer, which run:307 enters at openAndReadHeader and PyFiji has "
    "not one line of -- a RIFF chunk walk, BITMAPINFOHEADER, the AVI-2 indx/ix00 indices, "
    "eight uncompressed pixel layouts and four YUV subsamplings, and MJPG with Huffman "
    "tables synthesised (AVI_Reader.java:1488-1560). No AVI file exists anywhere in this "
    "repository's evidence, so ADR 0012's rule applies before a transcriber does: the "
    "1,634 lines need a purpose-built reference first")

#: **THE COMMITTED CELL FOR THIS ROW NEVER ENTERS THE DEMUXER, AND NO PORT CAN EVER
#: REPRODUCE IT.** Read for [#623](https://github.com/aseeber/PyFiji/issues/623), which was
#: raised to account for this label and leaves it refusing on the sentence above — the
#: sentence is right about the row and this is what it does not say about the *cell*.
#:
#: `command-effects.tsv:58` is two keys, identical on both specimens:
#: `wins=Results|Log` and a `log=` beginning *"AVI Reader: An error occurred reading the AVI
#: file."*. That is the error arm. `run:307` calls `openAndReadHeader`, whose fourth statement
#: — and first that can throw — is `new RandomAccessFile(file, "r")` (`:633`, three lines in);
#: the dismisser supplied a path that does not exist, the constructor threw
#: `FileNotFoundException`, and `:308-311` caught it, called `exceptionMessage` and returned —
#: so `outcome` is `OK` and **not one line of the RIFF walk ran**. The 1,634 lines this entry
#: is priced at would change nothing about either key.
#:
#: What stands between this port and that cell is three things, and the demuxer is none of
#: them:
#:
#: 1. **`exceptionMessage:1479-1486` is `e + "\\n" + e.getStackTrace()[0] + "\\n" +
#:    e.getStackTrace()[1]`** — `Throwable.toString()` and two `StackTraceElement`s. The cell
#:    therefore contains `java.io.FileNotFoundException`, `java.io.RandomAccessFile.open0(
#:    Native Method)` and `java.io.RandomAccessFile.open(RandomAccessFile.java:316)`: a class
#:    name Python has no equivalent of and a **line number inside a JDK build**. The one
#:    precedent for this territory (`tests/test_cache_samples.py:525-546`, over
#:    `CacheSamples.java:183`'s `""+e`) reproduces the *shape* — class name, colon, message —
#:    and declares the divergence. Two frames of someone else's stack have no shape to
#:    reproduce.
#: 2. **`log` is outside `command_survey.PRODUCED`** (`:4914`) and so is `wins` (`:4908-4913`),
#:    the second by a standing ruling rather than a gap. So even an exact message could not be
#:    compared by the instrument that owns the cell.
#: 3. The click arm stops **nine statements earlier**, in `GenericDialog`'s column-growth
#:    pass, which `NOT_TRANSCRIBED_SENTENCE` above already names and which `classify_row`
#:    asks about rather than the macro arm.
#:
#: So the honest filing is: the entry's name is right for what a *successful* `File ▸ Import
#: ▸ AVI...` needs and the committed cell is not evidence for it. Not re-filed, because the
#: queue ranks what a row needs and this row does need the demuxer; recorded here, because
#: the one artefact anybody would check the entry against cannot grade it either way.
CELL_IS_THE_ERROR_ARM = (
    "command-effects.tsv:58 records AVI_Reader.run's catch at :308-311, not its demuxer: "
    "openAndReadHeader's first throwing statement is new RandomAccessFile(file, \"r\") "
    "(:633) and it threw FileNotFoundException on a path the dismisser supplied. "
    "exceptionMessage:1484 "
    "then spells Throwable.toString() and two StackTraceElements, so the cell names "
    "java.io.RandomAccessFile.open(RandomAccessFile.java:316) -- a frame inside a JDK build. "
    "No transcription produces that, and command_survey keeps both of the cell's keys "
    "(log, wins) outside PRODUCED besides")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {DEMUXER_SENTENCE} yet")


def default_path():
    """`:512-513` — the file field's default.

        if (path==null || path.length()==0)
            path = Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi");

    **A function because the eager argument was the whole finding, and it still is.**
    There is no branch here in which `IJ.getDir("downloads")` is skipped: Java evaluates
    the second argument before it calls `Prefs.get`, so the arm is asked for on every
    click whether `avi.reader.path` exists or not. That was this row's refusal from
    [#331](https://github.com/aseeber/PyFiji/issues/331) to
    [#500](https://github.com/aseeber/PyFiji/issues/500), and the same eagerness is now
    the reason this function exists rather than being inlined: it is the one statement in
    the class where ij1's evaluation order is observable, and a reader should find it
    named.

    `prefs.get` is lazy here where `Prefs.get` is eager, which changes nothing a caller
    can see — `prefs.AVI_READER_PATH.default` was computed at `ij1/prefs.py`'s import,
    which is earlier than ij1 computes it, not later.
    """
    from pyfiji.ij1 import prefs

    return prefs.get(prefs.AVI_READER_PATH)                   # :513


class AVI_Reader:                                             # noqa: N801 — ij1's own name
    """AVI_Reader, AVI_Reader.java:139-1634. `PlugIn` **and** `VirtualStack`.

    The class name keeps ij1's underscore because that is what `IJ_Props.txt` names
    (`import11`) and what a citation has to be greppable as.

    `staticIsVirtual` is `true` in ij1 (`:204`) where `staticConvertToGray` and
    `staticFlipVertical` are false — so **a click's `Use Virtual Stack` box is ticked by
    default** and the reference's macro arm read it unticked, which is what
    `docs/wayfinder/macro-fork.tsv:58` means by *one arm of two* on the `checkbox` family.
    Recorded here because it decides which half of the reader a click would have wanted, and
    the half a click wants is the one that needs `ij.VirtualStack` as well.

    **Only the dialog is here.** `:299-305` and `:499-554` are transcribed; everything
    below `run`'s `:307` is the demuxer and is named rather than written.
    """

    def __init__(self):
        self.path = None                                      # :209
        self.file_name = None                                 # :210
        self.file_dir = None                                  # :211
        self.first_frame = 1                                  # :212
        self.last_frame = 0                                   # :213
        self.convert_to_gray = False                          # :214
        self.flip_vertical = False                            # :215
        self.is_virtual = False                               # :216
        #: `:250` — `private boolean displayDialog = true`, written only by the public
        #: `displayDialog(boolean)` setter at `:1625-1627`, which no menu row calls.
        self.display_dialog = True
        #: `:258` — filled by the AVI-2 index, so zero until the demuxer has run. The
        #: dialog reads it at `:500-501` and gets the zero on every click of this row.
        self.dw_total_frames = 0

    def run(self, arg):
        """run(String), AVI_Reader.java:299-330 — **down to `:307`, which is the demuxer.**

            String options = IJ.isMacro()?Macro.getOptions():null;                :300
            if (options!=null && options.contains("select=") && ...)              :301-302
            path = arg;                                                           :303
            if (displayDialog && !showDialog()) return;                           :304-305
            try { openAndReadHeader(path); }                                      :306-307

        **The refusal moved here from `showDialog`'s second statement with
        [#500](https://github.com/aseeber/PyFiji/issues/500)**, which built
        `IJ.getDir("downloads")`. This module had predicted that in as many words — *"Build
        it and the next absence is the demuxer"* — and what the prediction left open was
        how far the refusal would travel: past all 56 lines of `showDialog`, which turned
        out to need nothing PyFiji lacks but the Recorder flag.

        **`:306`'s `try` is deliberately not written.** ij1 wraps `openAndReadHeader` in
        `catch (Exception e) { error(exceptionMessage(e)); return; }`, and a transcribed
        `try` here would **swallow the `NotTranscribed`** and turn a refusal into a logged
        error that looks like ij1's own — the exact shape of a false green, and one a
        reader of this file would have to run the row to notice. The `finally
        { closeFile(raFile); }` at `:311-313` goes with it: there is no open file to close.
        """
        from pyfiji.ij1 import macro

        options = macro.get_options() if IJ.is_macro() else None   # :300
        if (options is not None and "select=" in options            # :301
                and "open=" not in options):
            macro.set_options(options.replace("select=", "open="))  # :302
        self.path = arg                                       # :303
        if self.display_dialog and not self.show_dialog():    # :304-305
            return
        _refuse()                                             # :307

    def show_dialog(self):
        """showDialog(), AVI_Reader.java:499-554 — **the parameters dialog, whole.**

        Eight widgets and six statements of state. The one call with no Python side is
        `gd.setSmartRecording(true)` (`:538`), a private `GenericDialog` flag read at
        `GenericDialog.java:1205`, `:1330` and `:1428`, all three gating `Recorder` output
        — #597 built that subsystem and this class still makes none of its calls, so it is
        named and not stubbed. Same
        absence `ij1/stack_writer.py` names at its own `:210`.

        **`:500-501` reads a field the demuxer fills**, which is why the dialog is
        reachable at all with no reader behind it: `lastFrame!=-1` is true (the field is
        `0` at `:213`) and `dwTotalFrames` is `0` until `openAndReadHeader` has run, so a
        click sets `lastFrame = 0` — *read to the end* — and `:526-527` then blanks the
        field it was just put in. Two statements undoing each other on the first click,
        and they do something different on the second, when the same instance has read a
        file. ij1 constructs a fresh `AVI_Reader` per click, so the second case belongs to
        the `makeStack` door and not to this row.

        **`:524` is the five-argument `addNumericField` and its third argument is
        `lastFrame`**, not a digit count that happens to be zero: ij1 passes the *value*
        where the overload wants `decimalPlaces` (`GenericDialog.java:143-145`). With
        `lastFrame` zero on every click of this row the two readings agree, and they would
        not on an instance that had read a 500-frame file. Transcribed as ij1 writes it.

        `:526-527` reaches into the dialog's own widget list —
        `(TextField)(gd.getNumericFields().lastElement())` — and `get_numeric_fields`
        returns the `Cell`s whose `.text` `getNextNumber` reads, so the write is seen by
        `:546` exactly as in ij1.

        `:548-551` and `:503-506` are the three statics, both behind `if (!IJ.isMacro())`,
        so the reference's macro arm neither read nor wrote them.
        """
        from pyfiji.ij1 import macro, prefs

        global STATIC_CONVERT_TO_GRAY, STATIC_FLIP_VERTICAL, STATIC_IS_VIRTUAL

        if self.last_frame != -1:                             # :500
            self.last_frame = self.dw_total_frames            # :501
        if not IJ.is_macro():                                 # :502
            self.convert_to_gray = STATIC_CONVERT_TO_GRAY     # :503
            self.flip_vertical = STATIC_FLIP_VERTICAL         # :504
            self.is_virtual = STATIC_IS_VIRTUAL               # :505
        options = macro.get_options()                         # :507
        if options is not None:                               # :508
            if "open=" in options:                            # :509
                macro.set_options(options.replace("open=", "avi="))   # :510
        if self.path is None or len(self.path) == 0:          # :512
            self.path = default_path()                        # :513
        gd = GenericDialog(DIALOG_TITLE)                      # :514
        gd.set_insets(5, 0, 0)                                # :515
        gd.add_file_field("AVI:", self.path, 29)              # :516
        gd.set_insets(2, 40, 5)                               # :517
        gd.add_message(DRAG_AND_DROP_MESSAGE, FONT10, generic_dialog.DARK_GRAY)
        gd.add_checkbox("Use Virtual Stack", self.is_virtual)         # :519
        gd.add_checkbox("Convert to Grayscale", self.convert_to_gray)  # :520
        gd.add_checkbox("Flip Vertical", self.flip_vertical)  # :521
        gd.set_insets(15, 0, 3)                               # :522
        gd.add_numeric_field("First:", self.first_frame, 0)   # :523
        gd.add_numeric_field("Last:", self.last_frame, self.last_frame, 6, "*")  # :524
        last_field = gd.get_numeric_fields()[-1]              # :525
        if self.last_frame == 0:                              # :526
            last_field.text = ""                              # :527
        gd.set_insets(0, 40, 5)                               # :528
        gd.add_message(LAST_FRAME_NOTE, FONT10, generic_dialog.DARK_GRAY)  # :529
        gd.show_dialog()                                      # :530
        if gd.was_canceled:                                   # :531
            return False                                      # :532
        self.path = gd.get_next_string()                      # :533
        prefs.set(prefs.AVI_READER_PATH, self.path)           # :534
        f = pathlib.Path(self.path)                           # :535
        self.file_name = f.name                               # :536
        # `:537` — `IJ.addSeparator(f.getParent())`. `Path.parent` of a bare name is `.`
        # where Java's `getParent()` is **null**, and `IJ.addSeparator(null)` is null — so
        # the guard is here rather than in `add_separator`, which already has ij1's.
        parent = str(f.parent) if f.parent != pathlib.Path(".") else None
        self.file_dir = add_separator(parent)                 # :537
        # `:538` — `gd.setSmartRecording(true)`, the one Recorder absence.
        self.is_virtual = gd.get_next_boolean()               # :539
        self.convert_to_gray = gd.get_next_boolean()          # :540
        self.flip_vertical = gd.get_next_boolean()            # :541
        first = gd.get_next_number()                          # :542
        if not math.isnan(first):                             # :543
            self.first_frame = int(first)
        if len(last_field.text) == 0:                         # :544
            last_field.text = "0"                             # :545
        last = gd.get_next_number()                           # :546
        if not math.isnan(last):                              # :547
            self.last_frame = int(last)
        if not IJ.is_macro():                                 # :548
            STATIC_CONVERT_TO_GRAY = self.convert_to_gray     # :549
            STATIC_FLIP_VERTICAL = self.flip_vertical         # :550
            STATIC_IS_VIRTUAL = self.is_virtual               # :551
        IJ.register(type(self))                               # :553
        return True                                           # :554


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import11` has
#: none.
#:
#: **The value is `DEMUXER_SENTENCE` as of
#: [#507](https://github.com/aseeber/PyFiji/issues/507), and was `NOT_TRANSCRIBED_SENTENCE`
#: from #331 to #507.** Both sentences are still here and both are still true of the arm they
#: describe; what moved is which arm the queue is entitled to count.
#: [#502](https://github.com/aseeber/PyFiji/issues/502) settled that: the queue's published
#: meaning is *one label here is one label that runs the day that mechanism lands*, and
#: `DEMUXER_SENTENCE`'s own comment below had already answered the question that rule asks —
#: *what does paying `ij.gui.MultiLineLabel` buy this row* — with **nothing**. A label whose
#: own module records that the named mechanism buys it nothing is a label filed under the
#: wrong name, and this one had been saying so in its own prose for two tickets.
#:
#: Measured rather than reasoned, which is #507's whole method: `executer.run("AVI...")` on a
#: `Run$_` thread with `command_effects.js`'s own options string and either ADR 0014 specimen
#: staged stops at `_refuse()` below, nine statements past the widget. The registry's declared
#: reason and the code's own raise had disagreed since the day the two sentences were written,
#: and nothing in the tree compares them — `tools/claim_audit.py` reads prose against
#: `MECHANISM_GAPS` and `MECHANISM_GAPS` against nothing.
MENU_GAPS = {
    "AVI...": DEMUXER_SENTENCE,                               # IJ_Props.txt import11
}
