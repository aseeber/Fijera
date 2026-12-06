"""TRANSCRIPTION — ij/io/OpenDialog.java, the four statics a **drop** writes.

**The dialog is not here.** `OpenDialog` is two things in one file: a modal file
chooser that forks on `Prefs.useJFileChooser` (`:48-51`, into `jOpen` at `:94-102` or
`open` at `:159-188`), and four
`private static` fields that remember where the user last was. #62 needs only the
second, because `DragAndDrop.openFile` sets three of them on every successful drop
(`DragAndDrop.java:196-198`) — so a drag onto the toolbar moves where
`File ▸ Open...` will next point, before that dialog exists at all.

The chooser is [#61](https://github.com/aseeber/PyFiji/issues/61), and which of its
two arms Fiji shows is a measurement that ticket has to make first. Both are refused
by name below, so a caller reaching for the dialog gets told which ticket it is
waiting on rather than finding a module that half-exists.

WHY THREE SETTERS AND NOT ONE
=============================
They are not redundant, and the difference is visible in the values. `setLastDirectory`
and `setLastName` store verbatim (`:257-259`, `:269-271`); `setDefaultDirectory` runs
its argument through `IJ.addSeparator` first (`:244-247`) and sets a second flag,
`defaultDirectorySet`, that changes what the *getter* does. `DragAndDrop` passes
`f.getParent()+File.separator` to the first and a bare `f.getParent()` to the third,
so the stored strings would differ even without the normalisation — and the drop is
the one caller that writes all three in a row.

`defaultDirectorySet` exists for a case PyFiji cannot reach: `getDefaultDirectory`
returns the *working* directory instead of the stored one when a command-line macro is
running and nothing has been set (`:234-235`). PyFiji has no macro interpreter, so the
flag is kept and the branch it guards is refused by name — an inert field is a smaller
lie than a branch that silently takes the wrong arm the day a macro layer lands.

THE TWO ARMS ARE `jOpen` AND `open`, AND GETTING THAT WRONG WAS A REVIEW FINDING
===============================================================================
This module first called them `jOpenDialog` and `openDialog` — names that are not
methods of this class at all. A plausible pair, never checked, repeated in four places
including the sentence a caller sees when the refusal fires. The real Swing arm is
`jOpen` (`:94-102`), which forks *again* on `EventQueue.isDispatchThread()` into
`jOpenDispatchThread` (`:106-126`) or `jOpenInvokeAndWait` (`:129-156`); the AWT arm is
plainly `open` (`:159-188`). So the fork [#61](https://github.com/aseeber/PyFiji/issues/61)
has to measure is **three** deep and not two, and its Swing half depends on which thread
the click arrives on — which is the same question ADR 0009 answers for commands.

WHY THESE ARE NOT PREFERENCES
=============================
`getDefaultDirectory` falls back to `Prefs.getDefaultDirectory()` (`:236-237`), which
reads `dir.image` out of `IJ_Prefs.txt`. **ADR 0011 keeps every preference write inside
the session**, so this module reads that fallback and never writes it back: a teammate
who drops a file from a scratch folder must not find their committed `dir.image`
rewritten. ij1 writes it at `Prefs.savePreferences` time, which is the call PyFiji does
not make and the same reason every measuring script exits through `halt(0)`.
"""
from __future__ import annotations

from pyfiji.ij1 import ij as ij_module
from pyfiji.ij1 import macro, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `private static String defaultDirectory` (`:20`), `lastDir, lastName` (`:23`) and
#: `defaultDirectorySet` (`:24`). Module-level because ij1's are `static`: one slot per
#: application, not per dialog, which is what lets a drop and a dialog see each other's
#: answer.
_default_directory: str | None = None
_last_dir: str | None = None
_last_name: str | None = None
_default_directory_set: bool = False


def get_last_directory() -> str | None:
    """OpenDialog.getLastDirectory, OpenDialog.java:252-254.

    *"the directory that contains the last file opened or saved, or null if a file
    has not been opened or saved"* — verbatim from ij1's javadoc, and the `null` is
    the initial state rather than an error.
    """
    return _last_dir


def set_last_directory(directory: str | None) -> None:
    """OpenDialog.setLastDirectory, OpenDialog.java:257-259 — stored verbatim.

    No `addSeparator`, deliberately: `DragAndDrop` appends `File.separator` itself
    (`DragAndDrop.java:196`) and `Opener.openImage` appends `Prefs.separator`
    (`Opener.java:328`), so the trailing separator is the *caller's* doing here and
    normalising it in this function would hide which caller supplied it.
    """
    global _last_dir
    _last_dir = directory


def get_last_name() -> str | None:
    """OpenDialog.getLastName, OpenDialog.java:264-266."""
    return _last_name


def set_last_name(name: str | None) -> None:
    """OpenDialog.setLastName, OpenDialog.java:269-271 — stored verbatim."""
    global _last_name
    _last_name = name


def get_default_directory() -> str | None:
    """OpenDialog.getDefaultDirectory, OpenDialog.java:233-239 — three arms, two built.

    **`:236-237` is built as of [#649](https://github.com/aseeber/PyFiji/issues/649)**,
    and the sentence it replaces had been wrong in two independent ways since #61:

        if (defaultDirectory==null)
            defaultDirectory = Prefs.getDefaultDirectory();

    It read *"`ij1/prefs.py` does not carry that key yet — it reads the three ADR 0011
    named"*, and `dir.image` joined the registry at
    [#61](https://github.com/aseeber/PyFiji/issues/61), 588 tickets before this one. It
    was also wrong about which door the arm uses: `Prefs.getDefaultDirectory`
    (`Prefs.java:451-456`) is `getString(DIR_IMAGE)`, the **chained** lookup over
    `IJ_Props.txt` and then the user's file, which is `prefs.get_string` here and never
    needed the registry at all. So the arm was one statement from the day the sentence
    was written. Found by [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md)'s own
    work, because this function is `Prefs.savePreferences:496`'s first statement and a
    `dir.image` nothing produces is a key PyFiji's file silently drops.

    The memoisation into `defaultDirectory` is ij1's and is reproduced: the field is
    assigned here, so a second call does not re-read the file and a `prefs.reset` between
    them is invisible — which is the behaviour `set_default_directory`'s
    `defaultDirectorySet` is the other half of.

    The arm that is still not built:

      * **`:234-235`**, the command-line-macro arm, returns `IJ.getDir("cwd")` when
        nothing has been set. PyFiji has no macro interpreter, so
        `Prefs.commandLineMacro()` is permanently false and the arm is unreachable
        rather than unbuilt. Named here because the day a macro layer lands it is a
        branch and not a constant.
    """
    global _default_directory
    if _default_directory is None:                             # :236
        _default_directory = prefs.get_string(prefs.DIR_IMAGE.name)   # :237
    return _default_directory


def set_default_directory(directory: str | None) -> None:
    """OpenDialog.setDefaultDirectory, OpenDialog.java:244-247.

    **Three statements, and the first is the one that surprises**: the argument goes
    through `IJ.addSeparator` before it is stored, so what comes back out of
    `get_default_directory` is not what went in. `DragAndDrop` passes a bare
    `f.getParent()` (`DragAndDrop.java:198`) while giving `setLastDirectory` the same
    string *with* a separator already on it (`:196`) — so after one drop the two
    getters return the same value by two different routes, which is the sort of
    coincidence a test should pin rather than rely on.

    `defaultDirectorySet` is set true and never cleared, matching ij1.
    """
    global _default_directory, _default_directory_set
    _default_directory = ij_module.add_separator(directory)     # :245
    _default_directory_set = True                               # :247


def default_directory_set() -> bool:
    """Whether `set_default_directory` has ever run — `defaultDirectorySet` (`:24`).

    Read by nothing in PyFiji, for the reason `get_default_directory` gives: the one
    branch that consults it needs a macro interpreter. Exposed rather than hidden so
    that branch is one call away instead of one rediscovery away.
    """
    return _default_directory_set


def reset() -> None:
    """NOT ij1's — there is no way to clear these in ij1, because a JVM is one session.

    The tests need it: four module-level slots that survive between tests are four
    ways for one test to decide another's outcome, and this is the same shape
    `ij1/undo.py` and `WindowManager` already carry for the same reason.
    """
    global _default_directory, _last_dir, _last_name, _default_directory_set
    _default_directory = None
    _last_dir = None
    _last_name = None
    _default_directory_set = False


#: `ui/open_dialog.install` points this at the function that puts a real file dialog on
#: screen. `None` in a test and in a headless run, and `open` below then says so by name
#: rather than failing inside Qt — the same seam shape `generic_dialog.show_listener` has.
show_listener = None

#: `ui/open_dialog.install` points this at the function that puts a multi-select file
#: dialog on screen (`Opener.openMultiple`, `Opener.java:181-222`). `None` in headless
#: runs, in which case `open_multiple` returns `[]` without raising.
open_multiple_listener = None


def j_open(title, path, file_name):
    """OpenDialog.jOpen, OpenDialog.java:94-102 — **not built**, and measured unreachable.

    The Swing arm, and #61 measured that Fiji does not take it: `Prefs.useJFileChooser`
    reads **false** at the moment `Commands.run` tests it, so `:48-51` goes to `open`
    below. Forced true in the same launch, the command put a `javax.swing.JDialog` on
    screen holding a **multi-select** `JFileChooser` — so the arm that would run is not
    even this one but `Opener.openMultiple` (`Opener.java:181-222`), because
    `Commands.java:24`'s second conjunct `!IJ.macroRunning()` holds for a click.
    `docs/wayfinder/open-dialog-arm.tsv` is both rows.

    Three methods deep, and each fork is real:

      * `jOpen` (`:94-102`) saves the look and feel, calls `Java2.setSystemLookAndFeel`,
        and forks on `EventQueue.isDispatchThread()`;
      * `jOpenDispatchThread` (`:106-126`) builds the `JFileChooser` in place;
      * `jOpenInvokeAndWait` (`:129-156`) posts the same body through
        `EventQueue.invokeAndWait` and, uniquely, aborts the **interpreter** rather than
        the macro when the user cancels (`:146-150`).

    Refused rather than approximated: a Swing `JFileChooser` is Java drawing its own
    widgets, so reproducing it is a whole surface in the class of the native menu bar,
    and PyFiji would be showing a *third* dialog rather than either of ij1's two.
    """
    raise NotTranscribed(
        f"OpenDialog.jOpen({title!r}) — the Swing arm (OpenDialog.java:94-102, forking "
        "again at :97-100 into jOpenDispatchThread :106-126 or jOpenInvokeAndWait "
        ":129-156). #61 measured that Fiji does not reach it: Prefs.useJFileChooser is "
        "false at the fork (docs/wayfinder/open-dialog-env.tsv), and forced true the "
        "command reaches Opener.openMultiple's multi-select chooser rather than this "
        "one. Reproducing JFileChooser's own widgets is a surface, not a branch")


def _split_path(path: str) -> tuple[str, str]:
    """Split a path at its last `/` or `\\`, preserving the trailing separator on directory."""
    i = max(path.rfind("/"), path.rfind("\\"))
    if i >= 0:
        return path[:i + 1], path[i + 1:]
    return "", path


def open_multiple(default_dir: str | None = None, title: str = "Open...") -> list:
    """Opener.openMultiple, Opener.java:181-222 — multi-select open via `open_multiple_listener`.

    `Commands.run`'s `"open"` takes this when `Prefs.useJFileChooser && !IJ.macroRunning()`
    (`Commands.java:24-25`). Obtains selected file paths from
    `open_multiple_listener(title, default_dir or get_default_directory())`; when
    `open_multiple_listener` is `None` (headless runs without UI installed) or returns an
    empty/None selection (canceled), returns `[]` without raising `NotTranscribed`.

    For each selected path, updates `_default_directory` (when the path carries a
    directory), `_last_dir`, and `_last_name`, opens the file via `opener.open(path)`, and
    returns the list of opened objects.
    """
    if open_multiple_listener is None:
        return []
    paths = open_multiple_listener(title, default_dir or get_default_directory())
    if not paths:
        return []
    from pyfiji.ij1 import opener

    opened: list = []
    for raw_path in paths:
        if not raw_path:
            continue
        path_str = str(raw_path)
        directory, name = _split_path(path_str)
        if directory:
            set_default_directory(directory)                      # :212
        set_last_directory(directory)
        set_last_name(name)
        imp = opener.open(path_str)                               # :215
        if imp is not None:
            opened.append(imp)
    return opened


class OpenDialog:
    """OpenDialog's two public constructors and the four readers — the AWT arm built.

    ij1's object holds the answer in two instance fields, `dir` and `name` (`:17-18`),
    both null until the dialog fills them. That is the whole state, and it is why a
    cancel needs no flag: `name` stays null.

    **WHICH ARM, AND HOW IT WAS SETTLED.** `:48-51` forks on `Prefs.useJFileChooser`.
    ij1 overrides that preference to `true` on Windows at startup (`ImageJ.java:208-214`)
    and every conjunct of the override's condition holds on the target desktop — so a
    source reading says Swing. #61 drove `IJ.doCommand("Open...")`, which is the
    **identical** `Executer(cmd, imp)` constructor a menu click uses (`IJ.java:287-289`
    against `ImageJ.java:383`), and got a `java.awt.FileDialog`. Windows agreed from the
    other side: class `#32770` with a `SHELLDLL_DefView` child, the shell's own common
    dialog. Forced the other way in the same launch it gave `SunAwtDialog` with **no
    child window at all**, which is Swing painting itself.

    So the built arm is `open` (`:159-188`) and `j_open` refuses. The stored
    `JFILE_CHOOSER` bit is clear (`prefs.JFILE_CHOOSER_BIT`), which is where the value
    comes from; the override's failure to fire is a Fiji-versus-ij1 finding rather than a
    rule of ij1, and `docs/wayfinder/open-dialog.md` §3 carries it.

    **THE MACRO ARM IS LIVE AND IS WHAT #43 MEASURED.** `:37-45` reads `path=` out of the
    macro options before showing anything, so `command-effects.tsv`'s row for
    `File ▸ Open...` is this class with **no dialog** — the only reason a 419-row sweep
    could include a row whose whole job is to ask a person. Both arms are transcribed and
    the tests drive both.
    """

    def __init__(self, title, path=None):
        """OpenDialog(title, path), OpenDialog.java:36-62 — the two-argument constructor.

        ij1 has three and Python has one name, so the third gets a method of its own —
        `with_default_dir` below — rather than a fourth parameter here. That is the choice
        `executer.py` made for `Executer`'s two constructors, and the reason is the same:
        the overloads are **not** one method with a default. `OpenDialog(title)` (`:28-30`)
        *is* `this(title, null)` and needs nothing; `OpenDialog(title, defaultDir,
        defaultName)` (`:66-81`) reads a different macro option and skips
        `setDefaultDirectory`, so folding it in would hide two differences behind an
        argument's presence.

        The order in this body is worth reading rather than summarising:

            IJ.showStatus(title);              # :47 — the title goes on the status bar
            jOpen(...) or open(...)            # :48-51
            IJ.showStatus("");                 # :52 — cleared whichever way it went
            if (name!=null) setDefaultDirectory(dir);   # :53-54 — only on success
            recordPath = true;                 # :56

        `:52` is **not** in a `finally`, so a dialog that threw would leave the title on
        the status bar — the same shape `opener.open_url` has at `:477` and transcribed
        the same way, because both are ij1's.
        """
        self.dir = None                                   # :17
        self.name = None                                  # :18
        self.title = None                                 # :22
        self.record_path = False                          # :19
        macro_options = macro.get_options()               # :37
        if macro_options is not None and (path is None or path == ""):   # :38
            path = macro.get_value(macro_options, title, path)           # :39
            if path is None or path == "":                               # :40
                path = macro.get_value(macro_options, "path", path)      # :41
            if (path is None or path == "") and title == "Open As String":  # :42
                path = macro.get_value(macro_options, "OpenAsString", path)  # :43
            path = lookup_path_variable(path)                            # :44
        if path is None or path == "":                    # :46
            IJ.show_status(title)                         # :47
            if prefs.bit(prefs.JFILE_CHOOSER_BIT):        # :48
                j_open(title, get_default_directory(), None)             # :49
            else:
                self._open(title, get_default_directory(), None)         # :51
            IJ.show_status("")                            # :52 — NOT a finally
            if self.name is not None:                     # :53
                set_default_directory(self.dir)           # :54
            self.title = title                            # :55
            self.record_path = True                       # :56
        else:
            self.decode_path(path)                        # :58
            self.record_path = IJ.macro_running()         # :59

    @classmethod
    def with_default_dir(cls, title, default_dir, default_name):
        """OpenDialog(title, defaultDir, defaultName), OpenDialog.java:66-81.

        **A different method, not the constructor above with two more arguments**, and the
        two differences are the kind a summary loses: the macro lookup is **title-keyed
        only** (`:70`, no `path=` fallback and no `lookupPathVariable`), and there is **no
        `setDefaultDirectory`** afterwards — so a caller who supplies the directory does
        not move the application's idea of where the user is.

        A `classmethod` rather than a fourth parameter because `measuring.md` records the
        first difference as the reason a dialog-dismissing daemon has to cover this
        constructor — macro options cannot — and a difference that decides whether a
        harness hangs should not be reachable by passing an extra keyword.
        """
        self = cls.__new__(cls)
        self.dir = None                                   # :17
        self.name = None                                  # :18
        self.title = None                                 # :22
        self.record_path = False                          # :19
        path = None                                       # :67
        macro_options = macro.get_options()               # :68
        if macro_options is not None:                     # :69
            path = macro.get_value(macro_options, title, path)           # :70
        if path is not None:                              # :71
            self.decode_path(path)                        # :72
        elif prefs.bit(prefs.JFILE_CHOOSER_BIT):          # :74
            j_open(title, default_dir, default_name)      # :75
        else:
            self._open(title, default_dir, default_name)  # :77
            self.title = title                            # :78
            self.record_path = True                       # :79
        return self

    def _open(self, title, path, file_name):
        """OpenDialog.open, OpenDialog.java:159-188 — the AWT arm, **the built one**.

            FileDialog fd = new FileDialog(parent, title);
            if (path!=null) {
                if (IJ.isWindows() && path.contains("/"))
                    path = path.replaceAll("/","\\\\");   # :174-175
                fd.setDirectory(path);
            }
            if (fileName!=null) fd.setFile(fileName);
            fd.show();
            name = fd.getFile();
            if (name==null) { ...; Macro.abort(); } else dir = fd.getDirectory();

        **`:174-175` is a bug workaround with a comment**, and it is transcribed rather
        than tidied: `FileDialog.setDirectory` on Windows mishandles forward slashes, so
        ij1 rewrites them. PyFiji's dialog is Qt's and takes either — but the *stored*
        directory the next caller reads has been through this, and
        `set_last_directory`'s docstring already turns on which caller supplied which
        separator. Reproducing it keeps those two agreeing.

        `:160-171` picks the dialog's owner: `IJ.getInstance()`, a lazily made shared
        `Frame` when there is none, and a macOS-and-Java-8 special case. The owner is
        `ui/`'s business — Qt needs a parent for stacking (`ui/generic_dialog._parent`
        says why) — so the choice is not made here, and the macOS arm is unreachable on
        the target platform either way.

        **`Macro.abort()` on a cancel (`:185`) is not transcribed.** Its consumers are
        `IJ.run`'s `testAbort` and the macro interpreter, and PyFiji has neither; the
        cancel is `name` staying `None`, which is what `Opener.open`'s `:71` tests and
        the only thing that reaches PyFiji. Named because a macro layer will need it.
        """
        if show_listener is None:
            raise NotTranscribed(
                f"OpenDialog({title!r}) reached the AWT arm (OpenDialog.java:159-188) "
                "with no dialog installed — ui/open_dialog.install has not run, so "
                "there is nothing to put on screen. A test wanting no window should "
                "substitute the listener rather than reach this")
        if path is not None and IJ.is_windows() and "/" in path:   # :174
            path = path.replace("/", "\\")                         # :175
        picked = show_listener(title, path, file_name)              # :176-180
        if picked is None:                                # :182 — getFile() was null
            self.name = None                              # :181
        else:
            directory, self.name = picked                  # :181, :187
            self.dir = directory

    def decode_path(self, path):
        """OpenDialog.decodePath, OpenDialog.java:190-201 — split at the last separator.

        `'/'` first, `'\\'` only if there was no `'/'` (`:191-193`), so a mixed path is
        split at its **forward** slash however far left that is: `C:\\a/b\\c.tif` gives
        the directory `C:\\a/` and the name `b\\c.tif`. Reproduced rather than repaired,
        because the macro arm above is the only caller and what a macro passed is what it
        passed.

        **`i>0` and not `i>=0`** (`:194`): a path beginning with a separator and holding
        no other — `/f.tif` — takes the else and comes back as directory `""`, name
        `/f.tif`. One character of difference and it is the only input that separates the
        two spellings.
        """
        i = path.rfind("/")                               # :191
        if i == -1:                                       # :192
            i = path.rfind("\\")                          # :193
        if i > 0:                                         # :194
            self.dir = path[:i + 1]                       # :195
            self.name = path[i + 1:]                      # :196
        else:
            self.dir = ""                                 # :198
            self.name = path                              # :199

    def get_directory(self):
        """OpenDialog.getDirectory, OpenDialog.java:204-207 — **and it writes**.

        The getter sets the static `lastDir` on every call (`:205`), including a call
        that returns `None`. So `Opener.open()`'s `od.getDirectory()` at `:69` is what
        moves `getLastDirectory` for the whole application, and reading the directory
        twice is not free. Transcribed as the assignment it is.
        """
        global _last_dir
        _last_dir = self.dir                              # :205
        return self.dir                                   # :206

    def get_file_name(self):
        """OpenDialog.getFileName, OpenDialog.java:210-217 — likewise, and guarded.

        `lastName` is set **only when `name` is non-null** (`:211`, `:214`), where
        `getDirectory` sets `lastDir` unconditionally. So after a cancelled dialog
        `getLastDirectory()` has been overwritten with null and `getLastName()` still
        holds the previous file — an asymmetry in adjacent methods, and the sort of thing
        a summary flattens.

        `:212-213`'s `Recorder.recordPath` is not transcribed: PyFiji has no macro
        recorder, and `record_path` is kept as the field it is so the day one lands the
        guard is already right.
        """
        global _last_name
        if self.name is not None:                         # :211
            _last_name = self.name                        # :214
        return self.name                                  # :216

    def get_path(self):
        """OpenDialog.getPath, OpenDialog.java:220-225 — *"or null if canceled"*.

        Calls `getFileName()` **then** `getDirectory()` (`:221`, `:224`), so both statics
        move, and in that order. It reads `getFileName()` twice on the success path
        because ij1's expression does.
        """
        if self.get_file_name() is None:                  # :221
            return None                                   # :222
        return self.get_directory() + self.get_file_name()  # :224


def lookup_path_variable(path):
    """OpenDialog.lookupPathVariable, OpenDialog.java:83-91 — **inert here**, by proof.

        if (path!=null && path.indexOf(".")==-1 && !((new File(path)).exists())) {
            if (path.startsWith("&")) path=path.substring(1);
            Interpreter interp = Interpreter.getInstance();
            String path2 = interp!=null?interp.getStringVariable(path):null;
            if (path2!=null) path = path2;
        }

    The body's only effect is to replace the argument with a **macro variable's** value,
    and `Interpreter.getInstance()` is null with no interpreter running. PyFiji has no
    macro interpreter at all, so the inner branch cannot fire and this returns its
    argument for every input.

    Transcribed as the identity with the proof attached, in the shape `CONTEXT.md`'s
    twelfth caution asks for, rather than deleted: the `&` strip at `:85` is the part a
    later macro layer will have to get right, and a deleted line is one nobody will look
    for.
    """
    return path
