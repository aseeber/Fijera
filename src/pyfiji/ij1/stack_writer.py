"""TRANSCRIPTION — ij/plugin/StackWriter.java, `File > Save As > Image Sequence... `.

**A 251-line class that writes a stack one file at a time, and the row stops on the third
statement of its dialog — inside an argument.** `showDialog` opens with

    String options = Macro.getOptions();                                         :186
    if (options!=null && options.contains("save="))                              :187
        Macro.setOptions(options.replaceAll("save=", "dir="));                   :188
    directory = Prefs.get(DIR_KEY, IJ.getDir("downloads")+"stack2/");            :189

and **Java evaluates that second argument before it calls `Prefs.get`**, so
`IJ.getDir("downloads")` runs on every click whether `save.sequence.dir` is in the
preferences file or not. `IJ.getDir` is an alias that forwards (`IJ.java:1927-1930`) to
`IJ.getDirectory` (`IJ.java:1865-1913`); `ij1/ij.py` builds four of that method's fourteen
arms and names the other ten, and `downloads` is one of the ten.

THE ARM IS NEVER ASKED FOR DIRECTLY, IN ALL OF 1.54p
=====================================================
That statement shape is `ij1/avi_reader.py`'s finding at `AVI_Reader.showDialog:513`
([#331](https://github.com/aseeber/PyFiji/issues/331)), and it is not a coincidence between
two rows. `IJ.getDir("downloads")` has **four** call sites in the whole pinned tree and every
one of them is the second argument of a `Prefs.get`:

    AVI_Reader.java:513     Prefs.get(PATH_KEY,       IJ.getDir("downloads")+"movie.avi")
    FolderOpener.java:569   Prefs.get(DIR_KEY,        IJ.getDir("downloads")+"stack/")
    RoiManager.java:1344    Prefs.get(MULTI_CROP_DIR, IJ.getDir("downloads")+"stack/")
    StackWriter.java:189    Prefs.get(DIR_KEY,        IJ.getDir("downloads")+"stack2/")

So the arm is asked for **exactly where the preference it backs makes it irrelevant**: on a
machine that has used any of these four rows before, the stored value wins and the default is
computed anyway. That is a property of the tree rather than of this row, and
`tests/test_save_as_rows.py` re-derives the population from `build/ij1src` rather than
trusting this paragraph — a count in prose about ij1 is `CONTEXT.md`'s hundred-and-first
caution, and this one has an oracle because it is a grep.

The three siblings are three different answers, which is why this module names the arm rather
than closing it:

* **`File ▸ Import ▸ Image Sequence...`** is *built*. `ij1/folder_opener.py` transcribes the
  reader and declares the default a divergence — `prefs.IMPORT_SEQUENCE_DIR` is `""` where
  ij1's is `IJ.getDir("downloads")+"stack/"` — because the row behind the dialog works.
* **`File ▸ Import ▸ AVI...`** refuses on the arm, because the 1,634-line demuxer behind it
  is out of reach and the arm is honestly the first absence.
* **`RoiManager.multiCrop` (`:1338`)** is not a menu row at all — it is a button inside the
  ROI Manager window, so it is reached only once that window exists and no row in the survey
  waits on it. Three rows and one button, which is why this arm has never had a ticket of
  its own.

This row is `AVI_Reader`'s shape and not `FolderOpener`'s, for a measured reason: what is
behind the dialog is `IJ.saveAs(imp2, format, path)` once per slice (`:178`), and `IJ.saveAs`
has **no Python side at all** — `ij1/file_saver.py` builds `FileSaver`'s TIFF arm and refuses
every other writing method of it by name, while this class's *Format:* choice offers ten. So
taking the `downloads` arm here would move the row one statement and not make it run.

THE CELL, AND WHY ITS ONLY OBSERVABLE IS THE ANSWER TO THE QUESTION PyFiji CANNOT ASK
======================================================================================
`docs/wayfinder/command-effects.tsv:76`, both specimens, 63 ms and 59 ms:

    outcome=THREW   wins=Results>Results|Log
    log=none>File>Save As>Image Sequence: Directory not found: <home>/...
    prefs=96:8c932e80>97:3883a016(+.save.sequence.dir=<home>/...)

`showDialog` returns **true** on the reference's arm and the row still fails. The macro arm
of `gd.showDialog()` shows nothing, `wasCanceled()` is false, `:207`'s `getNextString` finds
no `dir=` in the options and hands back the default, `:208` runs it through `IJ.addSeparator`
— a no-op on this path, because `:189`'s own literal already ends in one — and `:209`
writes it back with `Prefs.set(DIR_KEY, directory)`. Only then does `run` reach `:78-82`,
where `new File(directory).isDirectory()` is false — the measuring machine has no such
folder — and the row errors out.

**The row's entire recorded effect is therefore one preference key whose value is the default
it was about to fail on**, which is the same statement PyFiji cannot execute, arriving back
at the preferences file. Unlike `File ▸ Import ▸ AVI...`, whose cell carries two JVM stack
frames and is unanswerable in principle, every term of this cell is a string ij1 composes.

**Two calls in `showDialog` have no Python side and only one of them is the wall.** The other
is `gd.setSmartRecording(true)` at `:210`, and it is reached *after* `:209` has already
written the key: `smartRecording` is a private flag read at `GenericDialog.java:1205`, `:1330`
and `:1428`, and all three sites gate `Recorder` output. #597 built that module and this
class makes none of its calls, so the whole
subsystem, so that absence cannot change what this cell records. Every one of the seven
widgets `showDialog` asks for — `addDirectoryField`, `addMessage` with a font and a colour,
`addChoice`, `addStringField`, two `addNumericField`s and `addCheckbox`, plus both
`setInsets` — is already in `ij1/generic_dialog.py`. **The dialog is not what stops this
row.**

WHY THE ARM IS NOT TAKEN HERE
==============================
`ij.get_directory`'s standing rule is that *an arm taken for free is how a scope grows a rung
nobody measured*, and each of the four arms it builds arrived with a ticket that owned it
([#46](https://github.com/aseeber/PyFiji/issues/46),
[#70](https://github.com/aseeber/PyFiji/issues/70),
[#75](https://github.com/aseeber/PyFiji/issues/75)). Taking `downloads` from inside this
module would move four rows at once and three of them are not this ticket's; it would also
not make this one run, for the `IJ.saveAs` reason above. The cheap gap in front is what keeps
the refusal honest — `avi_reader`'s sentence, and the reason both rows name the same arm.

WHAT `macro-fork.tsv:76` NAMES, AND THE STATEMENT BETWEEN THE TWO IT DOES NOT
=============================================================================
The reference files this row as `checkbox+get-options`, sited at `StackWriter.showDialog:203`
and `:186`. `:189` sits between them and is not a fork site, because **both arms reach it**:
it is the statement that stops PyFiji and the statement whose write at `:209` is the whole of
the measured cell.

The one checkbox is *Use slice labels as file names* (`:203`), reading `useLabels` — an
**instance** field declared with no initialiser (`:23`) on a class ij1 constructs afresh for
every click. So it is `false` at dialog time on every invocation, and the reference's *all
unticked* arm and a click's *shipped defaults* arm agree here by construction rather than by
luck: `docs/wayfinder/the-macro-fork.md` §3's blind spot does not bite this row. The one
field that *does* outlive a click is `staticFileType` (`:20`), written at `:214` under
`if (!IJ.isMacro())` — so the *Format:* choice is remembered across clicks and the checkbox
beside it is not, and the reference's macro arm skipped the write.

WHAT IS NOT HERE
================
Everything but the refusal. The write loop (`:112-179`), `getDigits`' two arms (`:242-265`),
the overlay flattening (`:116-118`, `:165-177`) and the `Overwrite files?` prompt (`:153`)
are all read in `docs/wayfinder/save-as-rows.md` and none of them is transcribed, because
none of them is reachable from this row and ADR 0012's rule is that a transcription with no
specimen is a guess wearing a citation.
"""
from __future__ import annotations

import pathlib

from pyfiji.ij1 import generic_dialog, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import FONT10, IJ, add_separator
from pyfiji.ij1.shortfall import NotTranscribed

#: `private static final String DIR_KEY`, `:18` — the preference this row remembers its
#: output folder in, and the key whose *default* refused until
#: [#500](https://github.com/aseeber/PyFiji/issues/500).
#:
#: **Derived from `prefs.SAVE_SEQUENCE_DIR` rather than spelled**, which is the inverse of
#: what this constant used to be. It was a bare module string with a comment saying why it
#: was *not* a `prefs.Key`: *"nothing here reads or writes it, because `:189` cannot be
#: executed, and a declared key with no reader would be a claim about this port's
#: preference model"*. Both halves went false in one ticket — `:189` runs and `:209` writes
#: — so the key moved into the registry and this is the spelling `ij1` uses, which is the
#: registry's name without the leading dot `ijPrefs` stores dotted keys under.
DIR_KEY = prefs.SAVE_SEQUENCE_DIR.name.lstrip(".")

#: `:189`'s folder name, appended to the directory the `downloads` arm answers.
#: `"stack2"` and not `"stack"`, which is `FolderOpener.java:569`'s — the reading row and
#: the writing row default to two different folders under the same parent.
#: `prefs.IMPORT_SEQUENCE_DEFAULT_DIR` is where the sibling's is composed.
DEFAULT_FOLDER_NAME = "stack2/"

#: The arm of `IJ.getDirectory` `:189` reaches. `IJ.getDir` is an alias
#: (`IJ.java:1927-1930`), and the title is lower-cased before dispatch (`IJ.java:1867`), so
#: this is the spelling `ij.NAMED_DIRECTORY_TITLES` carries.
DIRECTORY_ARM = "downloads"

#: `choices`, `:19` — the ten formats the *Format:* choice offers, in ij1's own order.
#: Here because the count is the argument in `NOT_TRANSCRIBED_SENTENCE`: `ij1/file_saver.py`
#: builds one arm and this row offers ten.
CHOICES = ("BMP", "FITS", "GIF", "JPEG", "PGM", "PNG", "Raw", "Text", "TIFF", "ZIP")

#: `staticFileType`, `:20` — the only field of this class that outlives a click, written at
#: `:214` under `if (!IJ.isMacro())`. `fileType` (`:21`) is the per-instance copy `__init__`
#: seeds from it, which is ij1's `:192`.
STATIC_FILE_TYPE = "TIFF"

#: `IJ.error`'s title at `:80`, which is a menu path rather than a class name — the row
#: spells where it lives and `:49`'s guard spells the class. Two titles in one method, and
#: the reference measured the first.
ERROR_TITLE = "File>Save As>Image Sequence"

#: `:80`'s message, up to the directory it interpolates.
ERROR_PREFIX = "Directory not found: "

#: The mechanism the **write loop** waits on, which is not the mechanism this row waits on.
#:
#: One sentence, because `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires exactly one
#: `MECHANISM_NAMES` entry to match a live refusal — but note that this one is **not a live
#: refusal**: `Image Sequence... ` is in `MENU_ROWS` since
#: [#500](https://github.com/aseeber/PyFiji/issues/500), so no label carries this string and
#: the disjointness test never sees it. It is here because `run` reaches `:83` on a machine
#: whose `<downloads>/stack2/` exists, and a raise with no sentence would be the thing this
#: module spent a ticket arguing against.
#:
#: `IJ.saveAs(imp2, format, path)` at `:178` is the statement, and the ten formats the
#: *Format:* choice offers are what makes it a mechanism rather than a call:
#: `ij1/file_saver.py` builds `FileSaver`'s TIFF arm and names the rest.
#: **Re-aimed by [#517](https://github.com/aseeber/PyFiji/issues/517), which built the
#: statement this sentence used to lead with.** It opened *"IJ.saveAs(ImagePlus, String,
#: String), the static StackWriter's write loop calls once per slice"* and closed *"so the
#: loop is one transcribed statement away from nine encoders"* — and the statement is here
#: now, all sixteen arms of it, so leading with it would be `ij.io.ImageWriter`'s defect in a
#: dead sentence: a refusal naming a file with nothing missing in it.
#:
#: **The arithmetic in the old clause also stopped being true two tickets earlier.** Nine
#: encoders were missing when #333 wrote it; #494 built six of them and #517 left four, and
#: ~~three of those four are not encoders~~ — #517 read `GIF`, `JPEG` and `PNG` as stopping
#: on `ImagePlus.flatten`, and
#: [#526](https://github.com/aseeber/PyFiji/issues/526) built that and moved two of the three
#: back onto an encoder after all: `PNG_Writer.java:60` and `JpegWriter.java:62-76` are both
#: `javax.imageio`, which is now the mechanism those two rows name. `GIF` keeps ij1's own
#: `AnimatedGifEncoder2`. So the loop is **zero** statements away from six of the ten formats
#: and four refusals away from the rest, each by `file_saver`'s own sentence rather than by
#: this module's — and the four are now *three encoders and a container* where #517 made
#: them *one paint and a container*.
#:
#: **Re-counted at [#572](https://github.com/aseeber/PyFiji/issues/572), which found the
#: arithmetic stale by TWO tickets and only one of them its own.** `ZIP` has written since
#: [#546](https://github.com/aseeber/PyFiji/issues/546) and `PNG` since #572, so *six write
#: and four refuse* was wrong before this ticket touched anything, and the sentence had gone
#: three tickets saying it. Eight of the ten write now and the two that refuse are `JPEG` and
#: `GIF`.
#:
#: **That is this sentence's own hazard arriving, and it is worth naming because the usual
#: guard does not cover it.** `claim_audit` exempts a claim whose row is in `MECHANISM_GAPS`
#: and `silent_arms` reads refusal *sentences*, but this string is carried by **no label at
#: all** (`MENU_GAPS` has been empty here since #500) — so `live_refusals` cannot see it,
#: the disjointness test never reaches it, and the only thing that has ever caught a figure
#: in it is a ticket that happened to read the file. The count is a hand count of
#: `file_saver`'s arms against `CHOICES` above, it will go stale again the day `Jpeg...` or
#: `Gif...` lands, and saying so is cheaper than pretending it has an oracle.
NOT_TRANSCRIBED_SENTENCE = (
    "an ImageIO encoder and one absence beside it, which the static StackWriter's "
    "write loop reaches through IJ.saveAs once per slice (StackWriter.java:178) -- the "
    f"Format: choice offers ten ({', '.join(CHOICES)}), ij1/ij.py builds the dispatcher and "
    "ij1/file_saver.py builds eight of the ten arms, so eight formats write and two refuse: "
    "JPEG reaches javax.imageio one statement past the flatten #526 built and GIF "
    "takes ij1's own AnimatedGifEncoder2 on the stack arm both specimens drive -- "
    "two names over two arms since #572, where #517 left all three of the first group "
    "on one, so this sentence spells the one just ONE of the two stops at. No "
    "committed cell reaches either of them: the "
    "reference's folder does not exist, so :80's IJ.error returns three statements earlier")


def _refuse():
    """One raiser, so the write loop says one sentence.

    `avi_reader._refuse`'s contract, with one difference worth naming: that module's
    sentence is a *live* refusal and this one is not. `MENU_GAPS` is empty here since
    [#500](https://github.com/aseeber/PyFiji/issues/500), so nothing hands this string to
    `NeedsMechanism` and nothing in `command_survey` counts it — it is reached only by a
    click on a machine where the folder exists.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


#: `IJ.error`'s title at `:49`, which is the class's own name where `:80`'s is a menu path.
#: Not reached on either reference specimen: both are stacks, so `getStackSize()<2` is false.
STACK_REQUIRED_TITLE = "Stack Writer"
STACK_REQUIRED_MESSAGE = "This command requires a stack."

#: `GenericDialog`'s title at `:190`.
DIALOG_TITLE = "Save Image Sequence"

#: `:195`'s message, under the directory field. `IJ.font10` and `Color.darkGray` are its
#: other two arguments, which is the three-argument `addMessage` overload.
DRAG_AND_DROP_MESSAGE = "drag and drop target"


class StackWriter:
    """StackWriter, StackWriter.java:17-267. `PlugIn`.

    **`run`'s argument decides whether the dialog is asked for at all**, and the menu row's
    is empty: `IJ_Props.txt`'s `save07` is `"Image Sequence... ",ij.plugin.StackWriter` with
    no parenthesised argument, so `:72`'s `arg!=null && arg.length()>0` is false and `:75`
    calls `showDialog`. The other door is the public static `save(ImagePlus, String, String)`
    (`:34-42`), which sets `directory` from its parameter and reaches the write loop without
    ever asking — that is the entry point the recorder writes at `:237`, and no menu row
    takes it. Not transcribed: it is the write loop's door and the write loop is the
    refusal.

    **The fields are instance fields in ij1 and are instance fields here**, which is the
    half of `the-macro-fork.md` §3 this class turns on: `useLabels` (`:23`) and `ndigits`
    (`:22`) are per-click where `staticFileType` (`:20`) is not, so the Format: choice is
    remembered across clicks and the checkbox beside it is not. `firstTime` (`:24`) is the
    odd one — an instance field read as if it were static, on the hyperstack arm only, so
    the `ndigits=3` it guards fires on *every* hyperstack click rather than on the first.
    ij1's defect, transcribed (ADR 0005).
    """

    @staticmethod
    def save(imp, directory_path, options):
        """save(ImagePlus, String, String), StackWriter.java:34-42.
        Saves the specified image as a sequence of images.
        """
        from pyfiji.ij1 import macro
        sw = StackWriter()
        sw.imp = imp
        format_val = macro.get_value(options, "format", None)
        if format_val is not None:
            sw.format = format_val.lower()
            sw.file_type = format_val
        name_val = macro.get_value(options, "name", None)
        if name_val is not None:
            sw.name = name_val
        digits_val = macro.get_value(options, "digits", None)
        if digits_val is not None:
            try:
                sw.ndigits = int(float(digits_val))
            except ValueError:
                pass
        start_val = macro.get_value(options, "start", None)
        if start_val is not None:
            try:
                sw.start_at = int(float(start_val))
            except ValueError:
                pass
        sw.use_labels = " use" in options or options.startswith("use ") or options == "use"
        sw.run(directory_path)

    def __init__(self):
        self.imp = None                                       # :28
        self.file_type = STATIC_FILE_TYPE                     # :21
        self.ndigits = 4                                      # :22
        self.use_labels = False                               # :23
        self.first_time = True                                # :24
        self.start_at = 0                                     # :25
        self.hyperstack = False                               # :26
        self.dim = None                                       # :27
        self.directory = None                                 # :29
        self.format = "tiff"                                  # :30
        self.name = None                                      # :31

    def run(self, arg):
        """run(String), StackWriter.java:45-183 — **down to `:82`, which is where the
        reference cell ends.**

        Nine statements between the guard and the dialog are name, dimension and LUT
        bookkeeping (`:52-71`) and none of them is an absence on a plain stack. Then
        `:78-82` tests the folder and errors, and **that error is the whole of what
        `command-effects.tsv:76` recorded** — see the module docstring. The write loop
        below it (`:83-183`) refuses, by a name that is not this method's.

        **This method refused at `showDialog`'s third statement until
        [#500](https://github.com/aseeber/PyFiji/issues/500)** built the
        `IJ.getDir("downloads")` arm that statement is composed from. What the module
        docstring predicted would happen next was *"taking the `downloads` arm here would
        move the row one statement and not make it run"*, on the grounds that
        `IJ.saveAs` has no Python side. **That was wrong about this row and right about a
        click**, and the distinction is the measured one: the reference's folder does not
        exist, so `:81`'s `IJ.error` returns before `:83` and `IJ.saveAs` is never
        reached. The prediction was reasoning about the *method* where the cell is about
        an *arm*, which is #144's finding in its usual direction.

        So the row runs and reproduces its cell, and a click on a machine where
        `<downloads>/stack2/` happens to exist refuses in the write loop instead — the
        shape `ij1/folder_opener.py` already has for a folder holding a JPEG, and the
        shape `simple_commands.show_directory` has for a folder that is not there. **Which
        of the two a click gets is a property of the machine**, and ADR 0017's reading of
        that applies here as it does there.
        """
        from pyfiji.ij1 import window_manager

        if self.imp is None:                                  # :46
            self.imp = window_manager.WindowManager.current_image   # :47
        imp = self.imp
        # `:48` — `imp==null || (imp!=null && getStackSize()<2 && !IJ.isMacro())`. The
        # second `imp!=null` is dead in ij1 (the first disjunct short-circuits) and is
        # transcribed as the `and` Python needs anyway.
        if imp is None or (imp.stack_size() < 2 and not IJ.is_macro()):
            IJ.error(STACK_REQUIRED_TITLE, STACK_REQUIRED_MESSAGE)   # :49
            return                                            # :50
        if self.name is None:                                 # :52
            self.name = imp.title                             # :53
            dot_index = self.name.rfind(".")                  # :54
            if dot_index >= 0:                                # :55
                self.name = self.name[:dot_index]             # :56
        self.hyperstack = imp.is_hyperstack()                 # :58
        luts = None                                           # :60
        lut_index = 0                                         # :61
        n_channels = imp.n_channels                           # :62
        if self.hyperstack:                                   # :62
            self.dim = imp.dimensions()                       # :63
            if imp.composite:                                 # :64
                # `:65` is `luts = ((CompositeImage)imp).getLuts()`.
                luts = imp.get_luts()                         # :65
            if self.first_time and self.ndigits == 4:         # :67
                self.ndigits = 3                              # :68
                self.first_time = False                       # :69
        if arg is not None and len(arg) > 0:                  # :72
            self.directory = add_separator(arg)               # :73
        elif not self.show_dialog(imp):                       # :74-76
            return
        # `:78` — `new File(directory)`. ij1's `d==null` disjunct at `:79` cannot be true
        # (`new File` never returns null) and is not written.
        if not pathlib.Path(self.directory).is_dir():         # :79
            IJ.error(ERROR_TITLE, ERROR_PREFIX + self.directory)     # :80
            return                                            # :81
        number = 0                                            # :83
        if self.ndigits < 1:                                  # :84
            self.ndigits = 1
        if self.ndigits > 8:                                  # :85
            self.ndigits = 8
        max_images = int(10 ** self.ndigits)                  # :86
        stack_size = imp.stack_size()                         # :52
        if (stack_size > max_images and not self.use_labels   # :87
                and not self.hyperstack):
            IJ.error(STACK_REQUIRED_TITLE,                    # :88
                     f"More than {self.ndigits} digits are required to generate \n"
                     f"unique file names for {stack_size} images.")  # :89
            return                                            # :90
        format_ = self.format.lower()
        if format_ == "fits":                                 # :92
            from pyfiji.ij1.file_saver import ok_for_fits
            if not ok_for_fits(imp):                          # :92
                return                                        # :93
        if format_ == "text":                                 # :94
            format_ = "text image"                            # :95
        extension = "." + format_                             # :96
        if format_ == "tiff":                                 # :97
            extension = ".tif"                                # :98
        elif format_ == "text image":                         # :99
            extension = ".txt"                                # :100
        overlay = imp.overlay                                 # :101
        is_overlay = overlay is not None and not imp.hide_overlay  # :102
        if format_ not in ("jpeg", "png"):                    # :103
            is_overlay = False                                # :104
        from pyfiji.ij1.image_stack import stack_of
        stack = stack_of(imp)                                 # :105
        imp2 = imp.create_image_plus()                        # :106
        imp2.title = imp.title                                # :107
        cal = imp.calibration                                 # :108
        n_slices = stack.size()                               # :109
        path = None                                           # :110
        label = None
        imp.lock()                                            # :111
        try:
            for i in range(1, n_slices + 1):                  # :112
                IJ.show_status(f"writing: {i}/{n_slices}")     # :113
                IJ.show_progress_index(i, n_slices)           # :114
                ip = stack.get_processor(i)                   # :115
                if is_overlay:                                # :116
                    imp.set_slice(i)                          # :117
                    ip = imp.flatten().processor()            # :118
                elif luts is not None and n_channels > 1 and self.hyperstack:  # :119
                    # `:120` is `ip.setColorModel(luts[lutIndex++])`. A named absence rather
                    # than a refusal: PyFiji has no `setColorModel` on Plane, and the LUT is
                    # installed on `imp2.luts` instead.
                    lut = luts[lut_index]                     # :120
                    lut_index += 1
                    if lut_index >= len(luts):                # :121
                        lut_index = 0
                    imp2.luts = [lut]
                imp2.set_processor(None, ip.pixels, image_type=ip.image_type)  # :123
                if ip.dmin is not None and ip.dmax is not None:
                    imp2.set_display_range(ip.dmin, ip.dmax)
                label2 = stack.get_slice_label(i)             # :124
                imp2.set_prop("Slice_Label", None)            # :125
                if label2 is not None:                        # :126
                    if "\n" in label2:                        # :127
                        imp2.set_property("Info", label2)     # :128
                    else:
                        imp2.set_prop("Slice_Label", label2)  # :130
                else:                                         # :131
                    props = imp2.get_properties()             # :132
                    if props is not None:                     # :133
                        props.pop("Info", None)
                imp2.set_calibration(cal)                     # :135
                digits = self.get_digits(number)              # :136
                number += 1
                if self.use_labels:                           # :137
                    label = stack.get_short_slice_label(i, 111)  # :138
                    if label == "":                           # :139
                        label = None
                    if label is not None:                     # :140
                        label = label.replace("/", "-")
                if label is None:                             # :142
                    path = self.directory + self.name + digits + extension  # :143
                else:                                         # :144
                    if label.lower().endswith(".tiff") and extension == ".tif":  # :145
                        path = self.directory + label         # :146
                    else:                                     # :147
                        path = self.directory + label + extension  # :148
                if i == 1:                                    # :150
                    f = pathlib.Path(path)                    # :151
                    if f.exists():                            # :152
                        if not IJ.is_macro() and not IJ.show_message_with_cancel(  # :153
                            "Overwrite files?",
                            "One or more files will be overwritten if you click \"OK\".\n \n" + path,  # :154
                        ):
                            IJ.show_status("")                # :156
                            IJ.show_progress(1.0)             # :157
                            return                            # :158
                if IJ.recording():                            # :162
                    from pyfiji.ij1.recorder import disable_path_recording
                    disable_path_recording()                  # :163
                imp2.overlay = None                           # :164
                if overlay is not None and format_ == "tiff": # :165
                    from pyfiji.ij1 import overlay as ovl_mod
                    overlay2 = ovl_mod.duplicate(overlay)     # :166
                    ovl_mod.crop_slices(overlay2, i, i)       # :167
                    if len(overlay2) > 0:                     # :168
                        for roi in overlay2:                  # :169-170
                            pos = roi.position                # :171
                            if pos == 1:                      # :172
                                roi.set_position(i)           # :173
                        imp2.overlay = overlay2               # :175
                IJ.save_as(imp2, format_, path)               # :178
        finally:
            imp.unlock()                                      # :180
        if is_overlay:                                        # :181
            imp.set_slice(1)
        IJ.show_status("")                                    # :182

    def get_digits(self, n: int) -> str:
        """getDigits(int), StackWriter.java:242-265."""
        if self.hyperstack:                                   # :243
            c = (n % self.dim[2]) + 1                         # :244
            z = ((n // self.dim[2]) % self.dim[3]) + 1        # :245
            t = ((n // (self.dim[2] * self.dim[3])) % self.dim[4]) + 1  # :246
            cs, zs, ts = "", "", ""                           # :247
            if self.dim[2] > 1:                               # :248
                cs = "00000000" + str(c)                      # :249
                cs = "_c" + cs[-self.ndigits:]                # :250
            if self.dim[3] > 1:                               # :251
                zs = "00000000" + str(z)                      # :252
                zs = "_z" + zs[-self.ndigits:]                # :253
            if self.dim[4] > 1:                               # :254
                ts = "00000000" + str(t)                      # :255
                ts = "_t" + ts[-self.ndigits:]                # :256
            return ts + zs + cs                               # :260
        else:
            digits = "00000000" + str(self.start_at + n)      # :262
            return digits[-self.ndigits:]                     # :263

    def show_dialog(self, imp):
        """showDialog(ImagePlus), StackWriter.java:185-240 — **seven widgets and four
        statements of state, and every one of them is here.**

        The module docstring's *"The dialog is not what stops this row"* was written while
        `:189` refused; it is now the method that proves it. Two calls still have no Python
        side and both are the `Recorder`, which `ij1/recorder.py` refuses whole:

        * `gd.setSmartRecording(true)` (`:210`) — a private `GenericDialog` flag read at
          `GenericDialog.java:1205`, `:1330` and `:1428`, all three gating `Recorder`
          output. Named, not stubbed.
        * `IJ.recording()` (`:228`) and the `Recorder.recordCall` block under it
          (`:229-238`). ij1's `Recorder.record` is false in every session that is not
          recording, so the block is skipped on the reference run and on any click without
          the Recorder window open.

        **Neither can change what `command-effects.tsv:76` holds**, and the reason is the
        statement order rather than the flags: `:209`'s `Prefs.set(DIR_KEY, directory)` is
        the cell's only `prefs=` term and it is *above* `:210`.

        **`:187-188` rewrites the options string and is the one statement here that is not
        a widget.** A macro saying `save=<path>` has it turned into `dir=<path>` so that
        `:194`'s `addDirectoryField("Dir:", ...)` can find it — ij1 renamed the parameter
        and kept the old spelling working. `tools/command_effects.js` drives this row with
        no `save=` and no `dir=`, so the rewrite is a no-op on the reference and `:207`'s
        `getNextString` hands back the default `:189` computed.

        `:191-192`'s `if (!IJ.isMacro()) fileType = staticFileType` and `:213-214`'s write
        back are the static the *Format:* choice is remembered in, and both are behind the
        macro guard — so the reference's arm neither read nor wrote it, and a click does
        both. `docs/wayfinder/the-macro-fork.md` §3 is the reading; `macro-fork.tsv:76`
        sites this row at `:203` and `:186` and **not** at `:189`, because both arms reach
        `:189` and it is a fork site for neither.
        """
        global STATIC_FILE_TYPE
        from pyfiji.ij1 import macro, prefs

        options = macro.get_options()                         # :186
        if options is not None and "save=" in options:        # :187
            macro.set_options(options.replace("save=", "dir="))      # :188
        self.directory = prefs.get(prefs.SAVE_SEQUENCE_DIR)   # :189
        gd = GenericDialog(DIALOG_TITLE)       # :190
        if not IJ.is_macro():                                 # :191
            self.file_type = STATIC_FILE_TYPE                 # :192
        gd.set_insets(5, 0, 0)                                # :193
        gd.add_directory_field("Dir:", self.directory)        # :194
        gd.set_insets(2, 110, 5)                              # :195
        gd.add_message(DRAG_AND_DROP_MESSAGE, FONT10,
                       generic_dialog.DARK_GRAY)
        gd.add_choice("Format:", list(CHOICES), self.file_type)      # :197
        gd.add_string_field("Name:", self.name, 12)           # :198
        if not self.hyperstack:                               # :199
            gd.add_numeric_field("Start At:", self.start_at, 0)      # :200
        gd.add_numeric_field("Digits (1-8):", self.ndigits, 0)       # :201
        if not self.hyperstack:                               # :202
            gd.add_checkbox("Use slice labels as file names", self.use_labels)   # :203
        gd.show_dialog()                                      # :205
        if gd.was_canceled:                                   # :206
            return False
        self.directory = gd.get_next_string()                 # :207
        self.directory = add_separator(self.directory)        # :208
        prefs.set(prefs.SAVE_SEQUENCE_DIR, self.directory)    # :209
        # `:210` — `gd.setSmartRecording(true)`, the first of the two Recorder absences.
        self.file_type = gd.get_next_choice()                 # :211
        self.format = self.file_type.lower()                  # :212
        if not IJ.is_macro():                                 # :213
            # `:214` — `staticFileType = fileType`. A module-level global here for the
            # reason `CHOICES` gives: ij1's statics outlive the command object.
            STATIC_FILE_TYPE = self.file_type
        name2 = gd.get_next_string()                          # :215
        # `:216`'s `nameChanged` and `:221`'s `ndigitsChanged` are read only by the
        # Recorder block at `:230` and `:232`, so they are computed and dropped — written
        # out rather than omitted so that a reader can see both reads happen in ij1's
        # order, which is what decides which `getNext*` answers which field.
        self.name = name2                                     # :217
        if not self.hyperstack:                               # :218
            self.start_at = int(gd.get_next_number())         # :219
        if self.start_at < 0:                                 # :220
            self.start_at = 0
        self.ndigits = int(gd.get_next_number())              # :221-223
        if not self.hyperstack:                               # :224
            self.use_labels = gd.get_next_boolean()           # :225
        else:
            self.use_labels = False                           # :227
        # `:228-238` — `if (IJ.recording())`, the second Recorder absence.
        return True                                           # :239


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, and it **runs** as of
#: [#500](https://github.com/aseeber/PyFiji/issues/500). **The trailing space is ij1's** —
#: `IJ_Props.txt`'s `save07` has it and `import01`'s `Image Sequence...` does not, which is
#: the only thing keeping the two rows' labels apart in a registry that allows one owner
#: per label.
#:
#: `MENU_GAPS` is gone rather than emptied: this class had one entry and it left.
MENU_ROWS = {
    "Image Sequence... ": "",                                # IJ_Props.txt save07
}

MENU_COMMAND = StackWriter

#: The one row, which is `MENU_ROWS` whole. Declared anyway, because
#: `executer.ROW_DECLARATIONS` asks every module that registers a row to say which subset
#: a click runs, and a module with one row is the case where the two can silently diverge
#: without anybody noticing.
BUILT_LABELS = ("Image Sequence... ",)
