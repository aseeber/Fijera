"""TRANSCRIPTION — ij/Executer.java, running a command by its menu label.

**The label is the key.** ij1 looks a command up in `Menus.getCommands()`, a
`Hashtable<String,String>` whose key is the exact menu text and whose value is a
class name with the argument in parentheses — `"ij.plugin.Converter(\\"8-bit\\")"` —
which `IJ.runPlugIn` then parses and reflects on (`Executer.java:126-152`,
`IJ.java:210-260`). Two consequences PyFiji inherits and neither is incidental:

  * **A label's trailing space is load-bearing**, because it is part of a primary
    key. `ij1/menus.py`'s docstring already carries this as trap #11; here is where
    it would bite.
  * **One class serves many labels.** `Converter` is registered nine times with
    nine different arguments, which is why `Converter.run(arg)` dispatches on a
    string rather than there being nine classes.

So the registry below maps label to `(factory, arg)`, and reflection over a class
name becomes a callable — the one departure, and it is Python having no reason to
parse a class name out of a string.

**This is the home for every later command.** A new menu row becomes an entry
here; nothing in `ui/` should ever hold a command's identity.


TWO ENTRY POINTS WITH OPPOSITE THREADING
========================================

`Executer` **is not a `Thread`** — it `implements Runnable` (`:17`), and an earlier
version of this docstring cited `:22` for the claim, which is a `Vector` of command
listeners. What is true is stranger and is #32's finding: **the threading is per
entry point, not per command.** Two constructors:

  * `Executer(cmd)` (`:29-31`), whose javadoc says *"in this thread"* — no thread,
    and no `resetEscape()`. `IJ.run(cmd, options)` uses this one and calls
    `e.run()` directly (`IJ.java:325-326`), which is why its own javadoc can
    promise it *"does not return until the command has finished executing"*.
  * `Executer(cmd, imp)` (`:36-52`) — spawns a `Thread`, at lowered priority, after
    `IJ.resetEscape()` and after keying the temp current image **to that thread**.
    Every menu click and every keyboard shortcut arrives here
    (`ImageJ.java:331, 383`).

So the *same* command threads when clicked and does not when scripted. PyFiji
reproduces the split rather than picking one (ADR 0009): `run` below is the
synchronous entry point and `do_command` the threaded one, and the UI calls
`do_command`. That the two exist is also why #29's evidence still means what it
said — `tools/convert_reference.js` drives `IJ.run`, so it measured Fiji's
synchronous path, and so does the test suite.

Python has no equivalent of `thread.setPriority(getPriority()-2)` (`:48`): the
interpreter exposes no portable thread priority at all. **Declared divergence** —
a PyFiji command competes with the UI on equal terms where ij1's yields to it.
What makes that tolerable is that numpy releases the GIL for the array work, so
the Qt thread is not starved of the interpreter for the duration.

NOT TRANSCRIBED, and each would be a lie if stubbed: the `CommandListener` chain
(`:57-63`), the `Recorder` bracket (`:65-69`), `IJ.setKeyUp(ALL_KEYS)` on success
(`:71-73`, and PyFiji tracks no modifier keys to set up), the whole `runCommand`
fallback ladder — macros, LUT files, Open Recent, Help examples (`:153-184`) — and
`Prefs.nonBlockingFilterDialogs`'s locked-image whitelist (`:138-147`, `:202-208`),
which is **off on the team's own install**: their `prefs.options2` is ij1's own
default of 2, which leaves `NON_BLOCKING_DIALOGS` (`1<<12`) clear, so ij1 never runs
that check for them. Every live bit of both words is at ij1's default there —
`docs/wayfinder/ij-prefs-audit.md`, and `ij1/prefs.py` reads the three PyFiji cites
rather than restating the number.
"""
from __future__ import annotations

import threading
import traceback

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

#: label -> (factory, argument). Populated by `register`; see `_register_builtins`.
COMMANDS: dict[str, tuple] = {}


def register(label, factory, arg=""):
    """Add a command. `factory()` must return an object with `run(arg)`."""
    COMMANDS[label] = (factory, arg)


class Executer:
    """Executer, Executer.java:17-185. Construct, then either `run` or `start`."""

    def __init__(self, command):
        """Executer(String), Executer.java:29-31 — *"in this thread"*.

        The same-thread constructor. `start` below is the other one's body; ij1
        distinguishes them by overload, which Python cannot, so the distinction
        moves from the constructor to the call that follows it. Nothing else moves:
        `run` is the same method both reach.
        """
        self.command = command
        self.thread = None      # :24 — non-null only on the threaded path

    def start(self, imp=None):
        """Executer(String, ImagePlus), Executer.java:36-52 — the threaded one.

        Three things happen before the thread starts, and the order is the point:

        1. **`IJ.resetEscape()`** (`:46`) — so Escape means *this* command, not one
           the user cancelled a minute ago. The synchronous path does not do this,
           which is an asymmetry reproduced rather than tidied.
        2. The thread is created (`:47`).
        3. **The temp current image is keyed to the new thread** (`:49-51`), before
           it runs. That is why `WindowManager.setTempCurrentImage` takes a thread:
           the image has to be in the table before the thread can look itself up.

        `imp=None` is ij1's `Executer(cmd, null)`, which is what `IJ.doCommand` and
        every menu click use — still threaded, just with no image pinned, so the
        command reads whatever window is current.

        Daemon, where ij1's is not: a Java non-daemon thread keeps the JVM alive and
        ij1 relies on that to finish a save; PyFiji's Qt loop exiting should not wait
        on a half-run command it cannot show the user anyway. Declared, and it is the
        second divergence on this path.
        """
        IJ.reset_escape()
        self.thread = threading.Thread(target=self._run_reporting,
                                       name=self.command, daemon=True)
        if imp is not None:
            WindowManager.set_temp_current_image(imp, self.thread)
        self.thread.start()
        return self.thread

    def _run_reporting(self):
        """`run`, plus the one thing a thread cannot leave to its caller.

        Not ij1's — ij1 has no `NotTranscribed`. `run` deliberately lets it escape,
        so a test and a scripted call both see it; but on a thread there is no caller
        left to catch it and Python's default hook prints to stderr, where a teammate
        will never look. So the threaded path reports it in the same words the UI used
        to, through `IJ` and therefore through the same listeners as everything else.

        Everything ij1 *does* catch is still handled inside `run`, where ij1 handles
        it; this wrapper adds one branch and does not duplicate the recovery.
        """
        from pyfiji.ij1.image_converter import NotTranscribed

        try:
            return self.run()
        except NotTranscribed as e:
            IJ.show_status(f"Not built yet: {self.command}")
            IJ.log(f"<<PyFiji: {self.command} is not transcribed — {e}>>")
            return None

    def run(self):
        """Executer.run, Executer.java:54-123 — the lookup, the call, the recovery.

        **The recovery is the part worth having.** ij1 wraps every command in
        `catch (Throwable)` (`:74-118`) and does four things before reporting:
        clears the status, forces the progress bar to full, **unlocks the current
        image**, and shows the traceback. So a command that dies with the lock held
        does not wedge the image — ij1's guarantee lives here, one level *above*
        `Converter`, which is worth knowing because ADR 0008 recorded PyFiji's
        `try/finally` unlock in `Converter.run` as a divergence. It is nearer the
        same guarantee by a different route than that said, and both now exist.

        The `finally` (`:119-122`) clears the temp current image **only when this is
        the threaded path** (`if (thread!=null)`) — the synchronous caller set it and
        the synchronous caller restores it (`IJ.java:413-417`).

        An **unknown label is silently ignored**, as ij1's is: `runPlugIn` with no
        table entry returns null and nothing happens. That matters because
        `ij1/menus.py` is a hand-written table with rows no command backs — clicking
        one has to be a no-op rather than a traceback.

        `NotTranscribed` is deliberately **not** caught here. It is not a command
        failing, it is PyFiji not having built one, and the UI says so in words
        (`ui/main_window.py`); routing it through this handler would file PyFiji's
        own shortfall as an ij1 exception report.
        """
        from pyfiji.ij1.image_converter import NotTranscribed

        entry = COMMANDS.get(self.command)
        if entry is None:
            return None
        factory, arg = entry
        plugin = factory()
        try:
            plugin.run(arg)
        except NotTranscribed:
            raise
        except Exception:                                   # :74 — catch(Throwable)
            IJ.show_status("")                              # :75
            IJ.show_progress(1.0)                           # :76 — showProgress(1,1)
            imp = WindowManager.current_image               # :77
            if imp is not None:
                imp.unlock()                                # :78
            # :85-117 opens a TextWindow("Exception", ..., 500, 340). PyFiji has no
            # text window, so the trace goes to IJ.log, which the UI sinks. Not
            # swallowed and not re-raised: re-raising from a worker thread prints to
            # stderr and dies where nobody looks, which is the failure this handler
            # exists to prevent.
            IJ.log("Exception\n \n" + traceback.format_exc())
            return plugin
        finally:
            if self.thread is not None:                     # :119-122
                WindowManager.set_temp_current_image(None, self.thread)
        return plugin


class NotBuilt:
    """NOT a transcription — what a menu row answers with when PyFiji has no command.

    #39 needed 26 of `Image ▸ Stacks`'s 27 rows to answer *something*. Three shapes
    were available and this is the third:

      * **Nothing registered.** `Executer.run` silently ignores an unknown label, so
        the row would be enabled, clickable and completely silent —
        [#15](https://github.com/aseeber/PyFiji/issues/15) called that worse than a
        row that is not there, and it is the shape it refused for the command finder.
      * **One `ij1/` module per named class**, which is `Animator`'s precedent
        (`ij1/__init__.py`'s one-module-per-file rule) — ten new modules for
        `StackEditor`, `MontageMaker`, `Slicer`, `Orthogonal_Views`, `Projector`,
        `ZAxisProfiler`, `SimpleCommands`, `StackLabeler`, `Stack_Statistics` and
        `ImagesToStack`, each transcribing nothing. A file named after an ij1 source
        file that contains no transcription of it is a worse lie than an honest
        absence.
      * **This.** One object, and the ij1 class name comes from the **props row
        itself** — `IJ_Props.txt` already says `ij.plugin.StackEditor("add")`, so a
        click can name what would have answered it with nothing hand-copied and no
        module per class.

    `Executer._run_reporting` supplies the label, so the message only has to supply
    the class: *"Not built yet: Add Slice"* in the status bar and
    *"<<PyFiji: Add Slice is not transcribed — ij1 answers this row with
    ij.plugin.StackEditor("add")>>"* in the log.

    It is deliberately **not** available for a row `Menus` does not name a class for.
    Fiji's own eight `Image ▸ Stacks` rows have no props value, so they stay silent —
    naming a class for them would mean inventing one.
    """

    def run(self, arg):
        # Imported here, as everything else in this module imports it: the *same*
        # class `Executer.run` re-raises by identity, so the UI reports PyFiji's own
        # shortfall in words instead of filing it as an ij1 exception report.
        from pyfiji.ij1.image_converter import NotTranscribed

        raise NotTranscribed(f"ij1 answers this row with {arg}")


class NeedsMechanism:
    """NOT a transcription — what a row answers when the ij1 class is the wrong
    thing to name, because **PyFiji is going to have it** and still cannot open the
    row.

    `NotBuilt` above says *"ij1 answers this row with `<class>`"*, which is the right
    message while PyFiji has no transcription of that class. `File ▸ Open Samples`
    is the first submenu where it would be a lie (#47): all 36 image rows are
    `ij.plugin.URLOpener`, one 25-line arm that #45's later tickets transcribe, and
    what is actually missing for 18 of them is a **mechanism** several levels below it.
    A user told *"ij1 answers this row with ij.plugin.URLOpener"* learns nothing
    about which ticket they are waiting on.

    (25 when #47 coined this, 18 now — `OPEN_SAMPLES_GAPS` is the count and this sentence
    is not, so read it there. The number moving is the whole subject of the paragraph
    below.)

    So the argument is what **PyFiji** lacks rather than what ij1 uses, and every
    future gap-naming ticket reuses it. `Executer._run_reporting` supplies the label, so
    the message only has to supply the gap: *"Not built yet: Blobs"* in the status bar
    and *"<<PyFiji: Blobs is not transcribed — PyFiji has no GIF decoder yet>>"* in
    the log.

    **This class was `NeedsDecoder` until [#58](https://github.com/aseeber/PyFiji/issues/58),
    and the word had stopped being true.** #51 noticed the strain and declined to act on
    it: three of the seven gaps then named through it were not file-format decoders
    (`CompositeImage` is a display class, the ROI decoder reads a selection out of a TIFF
    tag, `CT (16-bit DICOM)`'s was two fields of an ImageJ description), and the argument
    for keeping one word was that widening it would mean two vocabularies for one seam.
    That argument was sound and its premise expired. Two things settled it:

    - **The count moved the other way.** #52, #54 and #55 closed four of the seven, so the
      table now holds five distinct gaps rather than seven — and the docstring here went
      on saying "seven … three of which are not decoders" through all three tickets, which
      is precisely the drift a stale count causes.
    - **[#57](https://github.com/aseeber/PyFiji/issues/57) empties the decoder half
      entirely.** It builds the sixteen JDK-decoded rows, which are every remaining entry
      whose gap *is* a decoder. What is left is `HeLa Cells (48-bit RGB)` and
      `Image with Overlay`, both waiting on AWT font metrics. A class called
      `NeedsDecoder` would then name nothing but non-decoders.

    So the rename is not a widening — it is the word catching up with what the seam has
    always meant, which ADR 0014 already calls a **mechanism**: a thing paid once,
    beneath the command, that several rows wait on. One vocabulary still, and now a true
    one. `CONTEXT.md` carries the term; the parametrisation in `test_open_samples.py`
    renamed with it, because a test name is where a reader meets a word first.
    """

    def run(self, arg):
        # Imported here for the reason `NotBuilt.run` gives above: `Executer.run`
        # re-raises this class by identity.
        from pyfiji.ij1.image_converter import NotTranscribed

        raise NotTranscribed(f"PyFiji has no {arg} yet")


#: PyFiji's OWN JUDGEMENT — a fourth kind of table beside `menus.py`'s transcriptions
#: and scaffolding, and the only one here that is neither. Which decoder a row is
#: waiting on is a statement about **PyFiji's** gaps, so no ij1 source and no
#: measurement can be cited for the mapping itself; what is cited below is the ij1
#: call each gap would have to reproduce. Read it as a plan, not as evidence.
#:
#: 25 rows, and `HeLa Cells (48-bit RGB)` needs two things so 11 + 4 + 1 + 2 + 6 + 2
#: counts to 26. Out of #45's scope permanently: it builds the eleven rows that resolve
#: through `openTiff` and need nothing beyond ADR 0012's readers.
#:
#: **A list and not a derivation, and that is the interesting part.** Sixteen of these
#: — the JPEGs, the GIFs and the PNG — could be read off the argument's final
#: extension, and doing so would cite the wrong dispatch: `Opener.openURL`'s
#: extension chain (`Opener.java:455-473`) is the **cold** path, and #45's finding is
#: that every measured row came back from `openCachedImage` before a socket opened. On
#: that path ij1 sniffs the file's first bytes instead (`Opener.getFileType`, `:1304`)
#: and the only extension it tests is `.gif` (`:536`).
#:
#: The other nine rows have no derivation to be wrong about. A final-extension test
#: puts the two `.dcm.zip` rows in with the **nine** `.zip` rows #45 builds, and nothing
#: about the extension separates the six `CompositeImage` rows from those nine either.
#:
#: **And on one of those two rows the extension test would have been right, which is
#: the sharpest version of this warning** (#51). Opened rather than read by name,
#: `ct.dcm.zip` holds one entry — `ct.dcm.tif`, first four bytes `MM\0*`, a big-endian
#: TIFF — while `cardio.dcm.zip` holds `Cardio.dcm` with `DICM` at offset 128. So
#: `CT (16-bit DICOM)` resolves through `openZip` → `openTiff` like the nine, and calling
#: its gap a DICOM decoder was a false statement about the file: its cell already matches
#: on 21 of 23 keys, and the two that miss are the description's calibration-function
#: block (`cf=`/`c0=`/`c1=`) and its slice label. `test_open_samples_rows.py` §9 pins both
#: ends. The lesson is not that extensions are unreliable — it is that **the derivation
#: and the name were both guesses, and only the bytes settle it.**
#:
#: That gate has **two** arms
#: (`URLOpener.java:42-51`) and the six rows do not all take the same one: `:42-43` is
#: `fi.fileType==FileInfo.RGB48`, which is how `HeLa Cells (48-bit RGB)` reaches it,
#: and `:44` is `getNChannels()>1` **and** a description containing `mode=`, which is
#: where #50's "on the description, not the count" belongs — the count is a conjunct
#: there, not the discriminator. #50 detects both at run time.
#:
#: `.gif` is the one worth reading twice. ij1 sends it to `openJpegOrGif` — the JPEG
#: path, through `Toolkit.createImage` (`:700`) — and **not** to its own `GIF_Reader`,
#: because that reader *"does not correctly handle inverting LUTs"* (`:536`, verbatim).
#: So the GIF ticket starts from `com.sun.imageio`'s decoder and not from ij1's.
OPEN_SAMPLES_GAPS = {
    # eleven JPEGs, all reaching `Toolkit.createImage` (`Opener.java:700`) — and that
    # citation is the **warm** path's, since `openCachedImage:537` sends a non-`.gif`
    # to `IJ.openImage` and `getFileType` routes a JPEG to `openJpegOrGif` (`:353`).
    "AuPbSn 40": "JPEG decoder",
    "Cell Colony": "JPEG decoder",
    "Clown": "JPEG decoder",
    "Dot Blot": "JPEG decoder",
    "Embryos": "JPEG decoder",
    "Leaf": "JPEG decoder",
    "Line Graph": "JPEG decoder",
    "Nile Bend": "JPEG decoder",
    "TEM Filter": "JPEG decoder",
    "Tree Rings": "JPEG decoder",
    "Centipede Drawing (45KB)": "JPEG decoder",
    # four GIFs, reaching the same `Toolkit.createImage` — see above
    "Blobs": "GIF decoder",
    "Boats": "GIF decoder",
    "Gel": "GIF decoder",
    "Particles": "GIF decoder",
    # one PNG, reaching `ImageIO.read` instead of the toolkit — and by a different
    # route on each path, which is why the warm one is cited: warm is
    # `getFileType` -> `case PNG` (`:359`) -> `openUsingImageIO` (`:749`, the read at
    # `:754`); cold is `openPngUsingURL` (`:685`), which nothing measured reaches.
    "Centipede Mivart (43KB)": "PNG decoder",
    # **Both DICOM rows are gone, and #55 is why.** `Cardio (RGB DICOM)` — the only one of
    # the two that is a DICOM at all — opens through `ij1/dicom.py`, and
    # `CT (16-bit DICOM)`'s last two keys were reader work: `FileOpener.setCalibration`'s
    # `cf=`/`c0=`/`c1=` block, and a one-slice stack's label, which turned out to be
    # *derived* rather than stored. Neither was a 6118-line class, and 5140 of those 6118
    # are the tag dictionary's class rather than logic (`DICOM.java:979-6118`).
    # **The five that said "CompositeImage" are gone, and #52 is why.** It is built
    # (`composite_image`), and the divergence #51 handed on — four rows leaving `img.lut`
    # at the grayscale ramp while two moved it to red — turned out not to be
    # `CompositeImage`'s doing at all: both red rows are red in their own bytes, one
    # through a ColorMap tag and one through `mode=color`. All five open and both of
    # their cells match in full.
    #
    # **`HeLa Cells (48-bit RGB)`'s reason moved rather than going away**, and it no
    # longer names RGB48: #52 built that read too (`opener.rgb48_channels`), so the row
    # gets as far as its overlay and stops there. Every ROI whose bounds Fiji recomputes
    # *after* decoding is refused by name (#54), and this row's single overlay ROI is a
    # `TextRoi` — it reports runtime type `0` because `TextRoi extends Roi`, so the cell's
    # `0:370,490,271,21` reads as a rectangle and is not one. Its width is 300 in the file
    # and 271 there, because `TextRoi.updateBounds` re-measures it through
    # `g.getFontMetrics`. `Image with Overlay` holds four more plus four `Arrow`s, whose
    # bounds are the arrowhead polygon's envelope. `docs/wayfinder/awt-peer-metrics.tsv`
    # is the surface that would answer both, measured for dialogs rather than for ROIs.
    #
    # So #52 took this submenu from 11 rows open to 16 and 25 refusing to 20 — not the
    # 17-and-19 its own criterion predicted, because that criterion was written before
    # #54 made a refused overlay subtype fail the whole open.
    "HeLa Cells (48-bit RGB)": "TextRoi bounds from font metrics",
    # **This one does not say "ROI decoder" either, and #54 is why.** The decoder is built
    # and decodes every stored type; five of this row's thirteen overlay ROIs already
    # match, and the eight that do not are four `TextRoi` and four `Arrow`.
    "Image with Overlay": "TextRoi bounds from font metrics, and Arrow geometry",
}

#: The sixteen rows of `File ▸ Open Samples` that **open an image** — #45's whole scope,
#: landed by #49 (the first), #50 (the next ten) and #52 (the five composites). Every one
#: is `ij.plugin.URLOpener` at a sample name or an absolute URL, and every one's full
#: observable is asserted against both of Fiji's recorded cells in `tests/`.
#:
#: A set of labels and not of arguments, deliberately: the argument comes out of the
#: command table where the refusals' class name does, so this decides only *which* rows
#: are built and cannot get one of them pointed at the wrong file.
#:
#: **Disjoint from `OPEN_SAMPLES_GAPS`, and together they are all 36** — asserted in
#: `tests/test_open_samples_rows.py` and by `tools/command_survey.py --check`, because the
#: two dictionaries are the only thing standing between a row and a silent no-op.
#:
#: What each of the ten adds over the first is in #50's table: four plain 8-bit stacks at
#: four sizes, one single image (no stack band, so a `+60` frame rather than `+82`), two
#: that jump to the middle slice, two 24-bit RGB, one whose zip entry is renamed, and one
#: whose fifty planes are *frames* rather than slices.
OPEN_SAMPLES_BUILT = frozenset({
    "Bat Cochlea Volume",           # #49 — the tracer bullet
    "Bat Cochlea Renderings",
    "MRI Stack",
    "T1 Head (16-bits)",
    "T1 Head Renderings",
    "Fly Brain",
    "M51 Galaxy (16-bits)",
    "Malaria Sporozoites (9.2MB)",
    "First-instar brain (6.3MB)",
    "Sintered Alumina (2.6MB)",
    "Tracks for TrackMate (807K)",
    # #52's five — every one a `CompositeImage`, and between them the first images here
    # with more than one channel. Three are hyperstacks and so are the first with more
    # than one slider: `Mitosis (5D stack)` has three, `Confocal Series` and
    # `Organ of Corti (4D stack)` two, and the frame is 22 px taller per extra bar.
    "Confocal Series",
    "Mitosis (5D stack)",
    "Organ of Corti (4D stack)",
    "Fluorescent Cells",
    "Neuron (5 channels)",
    # #55's two, and only one of them is a DICOM. `Cardio (RGB DICOM)` is the whole of the
    # submenu's DICOM surface and the first row here whose pixels come from
    # `ij1/dicom.py`; `CT (16-bit DICOM)` was already opening through `openTiff` on 21 of
    # its 23 keys, and its last two were `FileOpener.setCalibration`'s density-calibration
    # block and a one-slice stack's derived label.
    "Cardio (RGB DICOM)",
    "CT (16-bit DICOM)",
})


def _register_builtins():
    """The commands PyFiji has. One line per menu row, which is the point.

    `Converter` is registered under all nine of its labels even though only
    `8-bit` is transcribed: the other eight raise `NotTranscribed` naming the ij1
    method, which is a better answer to a click than a menu row that does nothing
    and gives no reason.

    `Edit ▸ Undo` is `ij.plugin.Commands("undo")` — `Menus.java:140` is where ij1
    says so. Registered under only that one of `Commands`' **eleven** arguments, for
    the same reason: an argument with no branch raises rather than pretending. (The
    count read 31 here until #15 counted the `cmd.equals` chain; `ij1/commands.py`
    holds the correction and the two others beside it.)
    """
    from pyfiji.ij1 import menus, url_opener
    from pyfiji.ij1.animator import Animator
    from pyfiji.ij1.commands import Commands
    from pyfiji.ij1.converter import LABELS, Converter
    from pyfiji.ij1.folder_opener import FolderOpener
    from pyfiji.ij1.url_opener import URLOpener
    from pyfiji.ij1.z_projector import ZProjector

    for label in LABELS:
        register(label, Converter, label)
    register("Undo", Commands, "undo")               # Menus.java:140
    # `Animator`'s six rows, in the order `IJ_Props.txt` declares them. Two are
    # built. The other four are registered anyway, for the reason `Converter`'s
    # eight are: a click that says *"Not built yet: Set Slice..."* in the status bar
    # beats a menu row that does nothing and gives no reason. Labels taken from the
    # props file rather than typed — `animation_01`'s `[\\]` is a Java Properties
    # escape, so the label on screen is `Start Animation [\]` with one backslash.
    register("Next Slice [>]", Animator, "next")           # stacks03
    register("Previous Slice [<]", Animator, "previous")   # stacks04
    register("Set Slice...", Animator, "set")              # stacks05
    register("Start Animation [\\]", Animator, "start")    # animation_01
    register("Stop Animation", Animator, "stop")           # animation_02
    register("Animation Options...", Animator, "options")  # animation_03
    # `stacks12`, and `IJ_Props.txt` gives it **no argument** — the one row of the
    # seventeen whose props value is a bare class name with nothing in parentheses.
    # So `run("")` is the live path and `arg == ""` is what gates the `show`
    # (`ZProjector.java:179`); a non-empty argument means a caller wants the
    # projection without a window.
    register("Z Project...", ZProjector)                   # stacks12
    # `import01`, and the second command whose props value is a bare class name. Its
    # dialog is built and answered; `run` then refuses at the opening (#40), which is
    # `FolderOpener.run`'s own boundary and what #41 replaces.
    #
    # **And it is in the menu as of #41**, which measured the submenu #40 had to
    # leave empty: `File ▸ Import` has **53** rows in Fiji, ij1's twelve and
    # forty-one of Fiji's own (`docs/wayfinder/import-menu.tsv`). So this row is now
    # reachable by click as well as by `IJ.run` and Ctrl+L, and it is the only one of
    # the fifty-three that does anything.
    register("Image Sequence...", FolderOpener)            # import01
    # `Menus.java:116`, and the third command whose props value carries an argument
    # rather than a bare class name. It is the one row of `File ▸ Open Samples` that
    # opens no image at all: it fills the sample cache, and #48's whole difficulty is
    # that this makes its observable empty — see `url_opener`'s docstring.
    #
    # Registered here rather than falling into the refusal loop below, which is what it
    # did after #47: the loop only fills gaps, so this line is what takes the row out of
    # `NotBuilt`'s hands. The other three arms of `URLOpener.run` still raise by name.
    register("Cache Sample Images ", URLOpener, "cache")   # Menus.java:116

    # Every remaining row of the `Image ▸ Stacks` tree and of `File ▸ Import` that
    # ij1 names a class for, refused **by that name** — see `NotBuilt` for why this
    # rather than ten modules or thirty silent rows. Registered **last and only into
    # gaps**, so the six `Animator` rows, `Z Project...` and `Image Sequence...`
    # above keep their own registrations: theirs name the unbuilt *branch*
    # (`Animator.run`'s `set` arm) where this can only name the class, which is the
    # more useful of the two messages.
    #
    # `Import` joins the three `Menus.java:176-178` names for a reason worth stating:
    # it is read by the same `addSubMenu` loop but reached through
    # `getMenu("File>Import", true)` at `:118` — see `menus.CODE_SUBMENUS`. Its
    # forty-one Fiji rows get **no** registration at all, because no props value
    # names their classes; they are labelled, enabled and silent, which is exactly
    # what #39 found `Edit ▸ Undo` had been and is why the sweep test exists.
    for name in ("Import", "Stacks", "Animation_", "Tools_"):
        for label, ij1_class in menus.props_commands(name).items():
            if label not in COMMANDS:
                register(label, NotBuilt, ij1_class)

    # `File ▸ Open Samples` — 37 of its 42 leaves, and the submenu that needed a
    # second refusal (#47). Every one of the 37 is `ij.plugin.URLOpener` at a
    # different argument, and **after #50 this one loop decides all three outcomes**:
    # the eleven rows of `OPEN_SAMPLES_BUILT` open an image, the 25 in
    # `OPEN_SAMPLES_GAPS` name PyFiji's own missing decoder, and nothing is left over.
    # `NotBuilt` is now unreachable *through this submenu*, which is #45's whole shape —
    # it stays in the loop because the loop is what says so, and because a row Fiji adds
    # tomorrow would land there rather than silently opening nothing.
    #
    # Two sources, because the submenu has two: thirty rows from the props loop and
    # seven more from `menus.extra_commands` — `Cache Sample Images ` transcribed
    # from `Menus.java:116`, and six absolute-URL rows measured off the running Fiji.
    # The five `.ijm` macro rows are in **neither**: their command-table entry names
    # a macro file rather than a class, so they are labelled, enabled and silent,
    # exactly as `File ▸ Import`'s forty-one Fiji rows are.
    #
    # The argument comes out of the command table through `sample_name`, not out of a
    # list written here. That is the point of doing it in the loop: the eleven arguments
    # would otherwise be transcribed twice, and a typo in the second copy would open a
    # *different sample* under the right label — the one kind of drift no test of the
    # registration itself could see.
    open_samples = dict(menus.props_commands("Open Samples"))
    open_samples.update(menus.extra_commands("Open Samples>"))
    for label, ij1_class in open_samples.items():
        if label in COMMANDS:
            continue
        if label in OPEN_SAMPLES_BUILT:
            register(label, URLOpener, url_opener.sample_name(ij1_class))
            continue
        gap = OPEN_SAMPLES_GAPS.get(label)
        if gap is None:
            register(label, NotBuilt, ij1_class)
        else:
            register(label, NeedsMechanism, gap)


_register_builtins()


def run(label):
    """IJ.run(String command) reduced to its Executer call, IJ.java:325-326.

    **Synchronous, and that is the transcription** — ij1's javadoc promises the
    command has finished when this returns. Catches nothing: a `NotTranscribed`
    reaching the UI is the intended behaviour, since the alternative is a click that
    appears to work.

    An earlier version cleared the status bar first. ij1 does not, and a status
    message in ij1 really is sticky until something replaces it, so the line is
    gone.
    """
    return Executer(label).run()


def do_command(label, imp=None):
    """IJ.doCommand / ImageJ.doCommand — *"Starts executing a menu command in a
    separate thread"* (`IJ.java:287-293`, `ImageJ.java:330-332`).

    Returns the thread, immediately, having run nothing. This is the path a menu
    click and a keyboard shortcut take, and the *only* reason both exist is that a
    command which takes seconds must not freeze the window — so what makes this
    entry point correct is not what it does but what it does not wait for.
    """
    return Executer(label).start(imp)
