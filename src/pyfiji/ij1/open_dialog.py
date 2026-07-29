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
from pyfiji.ij1.image_converter import NotTranscribed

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
    """OpenDialog.getDefaultDirectory, OpenDialog.java:233-239 — three arms, one built.

    The two that are not:

      * **`:234-235`**, the command-line-macro arm, returns `IJ.getDir("cwd")` when
        nothing has been set. PyFiji has no macro interpreter, so
        `Prefs.commandLineMacro()` is permanently false and the arm is unreachable
        rather than unbuilt. Named here because the day a macro layer lands it is a
        branch and not a constant.
      * **`:236-237`**, the preference fallback, reads `dir.image` from
        `IJ_Prefs.txt`. `ij1/prefs.py` does not carry that key yet — it reads the
        three ADR 0011 named — so a first call with nothing set returns `None` where
        ij1 would return the stored folder. A declared shortfall, and the reason it
        is a shortfall rather than a refusal is that raising here would break every
        *successful* drop: `DragAndDrop` writes this value and never reads it.
    """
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


def show_dialog(title: str, default_dir: str | None = None,
                default_name: str | None = None):
    """OpenDialog's constructors and the fork they reach — **not built**, by name.

    `OpenDialog(title, path)` (`:36-62`) forks at `:48-51` into one of two
    package-private methods, and which one is a *measurement* rather than a reading:

      * **`jOpen`** (`:94-102`), the Swing `JFileChooser` arm — which forks again on
        `EventQueue.isDispatchThread()` into `jOpenDispatchThread` (`:106-126`) or
        `jOpenInvokeAndWait` (`:129-156`), so the Swing half is thread-dependent;
      * **`open`** (`:159-188`), an AWT `FileDialog`, which on Windows is the native
        shell dialog.

    `Prefs.useJFileChooser` picks between them, and `ImageJ.java:208-214` overrides
    that preference to `true` on Windows at startup — yet the running Fiji measures it
    **false** with every conjunct of the override satisfied.
    [#61](https://github.com/aseeber/PyFiji/issues/61) is where that gets measured
    through the click path, and until it does, building either arm would be building
    the wrong one half the time.
    """
    raise NotTranscribed(
        f"OpenDialog({title!r}) — the chooser forks at OpenDialog.java:48-51 on "
        "Prefs.useJFileChooser, between jOpen (:94-102, Swing, itself forking on "
        "EventQueue.isDispatchThread) and open (:159-188, native AWT), and which "
        "arm Fiji takes is issue #61's measurement rather than a source reading")
