"""TRANSCRIPTION — ij/plugin/AVI_Reader.java, `File > Import > AVI...`.

**1,634 lines — the largest class of the seven this submenu's ticket touched — and not one
of them is what stops this row.** The demuxer is unreachable from any click here, because
the dialog's *second* statement asks for a directory PyFiji does not name:

    if (path==null || path.length()==0)                                            :512
        path = Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi");            :513

`path` is `arg` (`:303`), and every menu row's argument is `""` — the props entry
(`import11`) is a bare class name. **Java evaluates that second argument before it calls
`Prefs.get`**, so `IJ.getDir("downloads")` runs on every invocation of this row whether the
`avi.reader.path` preference exists or not, and `IJ.getDir` is an alias that forwards
(`IJ.java:1927-1930`) to `IJ.getDirectory` (`:1865-1913`). `ij1/ij.py` builds four of that method's
fourteen arms and names the other ten; `downloads` is one of the ten
([#158](https://github.com/aseeber/PyFiji/issues/158)'s door, four rows already waiting).

So the row costs no new mechanism name, and the class it is filed under is not its own.

THE CELL, AND WHY EVEN THE ERROR PATH HAS NO FAITHFUL FORM
==========================================================
`docs/wayfinder/command-effects.tsv:58`, both specimens:

    outcome=OK   wins=Results>Results|Log
    log=none>AVI Reader: An error occurred reading the AVI file.
        java.io.FileNotFoundException: <home>/...
        java.io.RandomAccessFile.open0(Native Method)
        java.io.RandomAccessFile.open(RandomAccessFile.java:316)

The reference's `path=` key is `open=`/`avi=` here (`:506-508` rewrites it) and never
matched, so the run used whatever `avi.reader.path` held on the measuring machine — a
`<home>` path the redaction pass collapsed (`docs/wayfinder/command-effects.md:595-596`) —
`openAndReadHeader` threw `FileNotFoundException` at `new RandomAccessFile` (`:633`), and
`exceptionMessage` (`:1479-1486`) built the message as

    e + "\\n" + e.getStackTrace()[0] + "\\n" + e.getStackTrace()[1]

**Those last two lines are JVM stack frames of the JDK's own native file open, and nothing
transcribed in Python can produce them.** `open0(Native Method)` is not a fact about ij1 at
all. So this cell is *unanswerable* in the sense `tests/test_gel_analyzer.py` counts: paying
the `downloads` arm would move the row one statement, not make its recorded observable
reproducible, and the honest reading of that cell is that it grades the JVM.

WHAT A FAITHFUL FORM WOULD NEED, STATED BECAUSE THE REFUSAL DOES NOT SAY IT
===========================================================================
The `downloads` arm is one line of `System.getProperty("user.home")` and this module could
not take it: `ij1/ij.py`'s standing rule is that *an arm taken for free is how a scope grows
a rung nobody measured*, and the four arms it does build each arrived with a ticket that
owned them. The consequence is worth stating plainly rather than leaving to be discovered —
**the cheap gap in front is what keeps this row's refusal honest.** Build it and the next
absence is the demuxer: a RIFF chunk walk, `BITMAPINFOHEADER`, the AVI-2 `indx`/`ix00`
indices, eight uncompressed pixel layouts and four YUV subsamplings, MJPG with Huffman
tables synthesised (`:1488-1560`), and **no AVI file anywhere in this repository's
evidence** — no `command-effects.tsv` cell reads one, no `File ▸ Open Samples` row is one.
ADR 0012's rule is that a transcription with no specimen is a guess wearing a citation, so
that work needs a purpose-built reference before it needs a transcriber.
`docs/wayfinder/import-rows.md` §5 is the reading.
"""
from __future__ import annotations

from pyfiji.ij1.ij import unbuilt_directory_arm
from pyfiji.ij1.shortfall import NotTranscribed

#: `private static final String PATH_KEY`, `:207` — the preference this row remembers its
#: last file in, and the key whose *default* is what refuses.
PATH_KEY = "avi.reader.path"

#: `:513`'s file name, appended to the directory the arm above would have answered.
DEFAULT_FILE_NAME = "movie.avi"

#: The arm of `IJ.getDirectory` this row needs, `:513`. `IJ.getDir` is an alias
#: (`IJ.java:1927-1930`), and the title is lower-cased before dispatch
#: (`:1867`), so this is the spelling `ij.unbuilt_directory_arm` keys on.
DIRECTORY_ARM = "downloads"

#: `GenericDialog("AVI Reader")`, `:512`'s dialog title, and `error`'s title at `:1476`.
DIALOG_TITLE = "AVI Reader"

#: `exceptionMessage`'s leading sentence, `:1485`. The two lines after it are
#: `e.getStackTrace()[0]` and `[1]` — see the module docstring on why that makes this row's
#: recorded cell unanswerable rather than merely unbuilt.
ERROR_PREFIX = "An error occurred reading the AVI file.\n \n"

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the ruling
#: about the demuxer and about the stack frames is in this module's docstring and never
#: inside the refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule. The arm's
#: own clause comes from `ij.unbuilt_directory_arm`, which is the one place that says what
#: an arm needs (`simple_commands.DIRECTORY_ARM_GAPS` is the other reader).
NOT_TRANSCRIBED_SENTENCE = (
    f"IJ.getDirectory({DIRECTORY_ARM!r}), which needs "
    f"{unbuilt_directory_arm(DIRECTORY_ARM)} (IJ.java:1865-1913) -- "
    "AVI_Reader.showDialog:513 defaults its file field to "
    f"Prefs.get({PATH_KEY!r}, IJ.getDir({DIRECTORY_ARM!r})+{DEFAULT_FILE_NAME!r}), and "
    "Java evaluates that argument before the call, so the arm is reached on every click "
    "whether the preference exists or not and the 1,634-line reader below it never is")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def default_path():
    """`:512-513` — the file field's default, or the raise the `downloads` arm owes.

    A function because the eager argument is the whole finding: there is no branch here in
    which `IJ.getDir("downloads")` is skipped, so a caller cannot get a stored preference
    out of this method without also asking for the arm. `Prefs.get` is never reached.
    """
    _refuse()                                                 # :513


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
    """

    def run(self, arg):
        """run(String), AVI_Reader.java:299-330.

            String options = IJ.isMacro()?Macro.getOptions():null;                :300
            if (options!=null && options.contains("select=") && ...)              :301-302
            path = arg;                                                           :303
            if (displayDialog && !showDialog()) return;                           :304-305

        The first two statements are `Macro`'s and are built (`ij1/macro.py`); the third is
        an assignment. `displayDialog` is `true` on every path but the public
        `displayDialog(boolean)` setter (`:1625-1627`), which no menu row calls — so a click
        always reaches `showDialog`, and `showDialog` reaches the arm below at its second
        statement.
        """
        _refuse()                                             # :513


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `import11` has
#: none.
MENU_GAPS = {
    "AVI...": NOT_TRANSCRIBED_SENTENCE,                       # IJ_Props.txt import11
}
