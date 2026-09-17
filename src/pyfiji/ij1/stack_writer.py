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
and `:1428`, and all three sites gate `Recorder` output. `ij1/recorder.py` refuses the whole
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

from pyfiji.ij1.ij import unbuilt_directory_arm
from pyfiji.ij1.shortfall import NotTranscribed

#: `private static final String DIR_KEY`, `:18` — the preference this row remembers its
#: output folder in, and the key whose *default* is what refuses. A module constant and not
#: a `prefs.Key`: nothing here reads or writes it, because `:189` cannot be executed, and a
#: declared key with no reader would be a claim about this port's preference model that
#: `prefs.IMPORT_SEQUENCE_DIR` — the sibling key, for the row one submenu over — actually
#: earns.
DIR_KEY = "save.sequence.dir"

#: `:189`'s folder name, appended to the directory the arm above would have answered.
#: `"stack2"` and not `"stack"`, which is `FolderOpener.java:569`'s — the reading row and
#: the writing row default to two different folders under the same parent.
DEFAULT_FOLDER_NAME = "stack2/"

#: The arm of `IJ.getDirectory` this row needs, `:189`. `IJ.getDir` is an alias
#: (`IJ.java:1927-1930`), and the title is lower-cased before dispatch (`IJ.java:1867`), so
#: this is the spelling `ij.unbuilt_directory_arm` keys on.
DIRECTORY_ARM = "downloads"

#: `choices`, `:19` — the ten formats the *Format:* choice offers, in ij1's own order.
#: Here because the count is the argument in the module docstring's `IJ.saveAs` paragraph:
#: `ij1/file_saver.py` builds one arm and this row offers ten.
CHOICES = ("BMP", "FITS", "GIF", "JPEG", "PGM", "PNG", "Raw", "Text", "TIFF", "ZIP")

#: `staticFileType`, `:20` — the only field of this class that outlives a click, written at
#: `:214`. `fileType` (`:21`) is the per-instance copy it seeds at `:192`.
STATIC_FILE_TYPE = "TIFF"

#: `IJ.error`'s title at `:80`, which is a menu path rather than a class name — the row
#: spells where it lives and `:49`'s guard spells the class. Two titles in one method, and
#: the reference measured the first.
ERROR_TITLE = "File>Save As>Image Sequence"

#: `:80`'s message, up to the directory it interpolates.
ERROR_PREFIX = "Directory not found: "

#: `:49` — the guard before the dialog, whose title is the class's own name. Not reached on
#: either reference specimen: both are stacks, so `getStackSize()<2` is false.
STACK_REQUIRED_TITLE = "Stack Writer"
STACK_REQUIRED_MESSAGE = "This command requires a stack."

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the reading about
#: `IJ.saveAs` and about the recorder flag stays in this module's docstring and never inside
#: the refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule. The arm's own clause
#: comes from `ij.unbuilt_directory_arm`, which is the one place that says what an arm needs.
NOT_TRANSCRIBED_SENTENCE = (
    f"IJ.getDirectory({DIRECTORY_ARM!r}), which needs "
    f"{unbuilt_directory_arm(DIRECTORY_ARM)} (IJ.java:1865-1913) -- "
    "StackWriter.showDialog:189 defaults its directory field to "
    f"Prefs.get({DIR_KEY!r}, IJ.getDir({DIRECTORY_ARM!r})+{DEFAULT_FOLDER_NAME!r}), and "
    "Java evaluates that argument before the call, so the arm is reached on every click "
    "whether the preference exists or not and the writer below it never is")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `avi_reader._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`, which
    wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method body is how
    the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def default_directory():
    """`:189` — the directory field's default, or the raise the `downloads` arm owes.

    A function because the eager argument is the whole finding: there is no branch here in
    which `IJ.getDir("downloads")` is skipped, so a caller cannot get a stored preference out
    of this statement without also asking for the arm. `Prefs.get` is never reached.
    """
    _refuse()                                                 # :189


class StackWriter:
    """StackWriter, StackWriter.java:17-267. `PlugIn`.

    **`run`'s argument decides whether the dialog is asked for at all**, and the menu row's
    is empty: `IJ_Props.txt`'s `save07` is `"Image Sequence... ",ij.plugin.StackWriter` with
    no parenthesised argument, so `:72`'s `arg!=null && arg.length()>0` is false and `:75`
    calls `showDialog`. The other door is the public static `save(ImagePlus, String, String)`
    (`:34-42`), which sets `directory` from its parameter and reaches the write loop without
    ever asking — that is the entry point the recorder writes at `:237`, and no menu row
    takes it.
    """

    def run(self, arg):
        """run(String), StackWriter.java:45-183.

            if (imp==null) imp = WindowManager.getCurrentImage();                 :46-47
            if (imp==null || (imp!=null && imp.getStackSize()<2&&!IJ.isMacro()))  :48
                IJ.error("Stack Writer", "This command requires a stack."); return;  :49-50
            ...
            if (arg!=null && arg.length()>0) directory = arg;                     :72-73
            else { if (!showDialog(imp)) return; }                                :74-77

        Nine statements between the guard and the dialog are name, dimension and LUT
        bookkeeping (`:52-71`); none of them is an absence. The refusal is `showDialog`'s
        third statement and this method reaches it on every click of the row.
        """
        _refuse()                                             # :189


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. **The trailing space is ij1's** — `IJ_Props.txt`'s
#: `save07` has it and `import01`'s `Image Sequence...` does not, which is the only thing
#: keeping the two rows' labels apart in a registry that allows one owner per label.
MENU_GAPS = {
    "Image Sequence... ": NOT_TRANSCRIBED_SENTENCE,           # IJ_Props.txt save07
}
