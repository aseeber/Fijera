"""TRANSCRIPTION — ij/plugin/Macro_Runner.java, `Plugins ▸ Macros ▸ Run...`.

354 lines, one row, and **the refusal is not at statement one** — which makes it the odd one
out of [#320](https://github.com/aseeber/PyFiji/issues/320)'s three. The row's whole path is
built until its last statement: the thread rename is a divergence `ij1/macro.py` ruled on in
#32, the file dialog is `ij1/open_dialog.py` and has been since #43, and `resolve_path` below
is the ladder that turns what the dialog returned into a file. What is missing is the thing
that *reads* the file — `ij.macro.Interpreter`, five labels deep in the mechanism queue before
this one joined it. Findings: `docs/wayfinder/macros-rows.md`.

    Plugins ▸ Macros ▸ Run...    ij.plugin.Macro_Runner    IJ_Props.txt:386, macros02

`IJ_Props.txt:386` is a **bare class name**, so `Executer` hands `run` the empty string and
only the first of its four arms is reachable from this row (`:33-47`). The other three are
reached by `IJ.runMacroFile`, by `Executer`'s macro-file rows and by the `Tool.ijm` suffix,
none of which PyFiji has a caller for.

THE REFERENCE ARM FOR THIS ROW IS NOT THE ONE `macro-fork.tsv` NAMES
====================================================================
`macro-fork.tsv:376` files this row under the `open-dialog` family, whose ruling reads
*"OpenDialog.java:64-77 checks only a **title**-keyed option and has no `path=` fallback, so
the dialog showed and the dismisser cancelled it"*, and records `reference_arm =
open-dialog=cancelled`. **That sentence is about the three-argument constructor and this row
takes the two-argument one.** `:34` is `new OpenDialog("Run Macro or Script...", path)` with
`path` still null, which is `OpenDialog.java:36-62`, and `:41` there is
`Macro.getValue(macroOptions, "path", path)` — the exact key the sweep's one options string
carries. So no dialog was shown, the reference opened the harness's own `w/o.tif`, and
`runMacroFile` handed a TIFF's bytes to the interpreter.

**The pair of committed cells is what proves it, and the two are this ticket's own.**
`command-effects.tsv:375` (`Install...`, the three-argument constructor at
`MacroInstaller.java:387`) is `THREW java.lang.RuntimeException: Macro canceled`;
`command-effects.tsv:376` (this row) is `OK` with `after=-` on both specimens. Had both
dialogs been cancelled, both cells would read `THREW`: `OpenDialog.open:185` calls
`Macro.abort()`, which on a thread not named `…Macro$` only sets `Macro.abort`
(`Macro.java:71-77`), and `IJ.run` ends with `testAbort()` → `IJ.abort()` →
`throw new RuntimeException("Macro canceled")` (`IJ.java:428-431`, `:2477-2480`) whenever an
`ImageJ` instance is up and no interpreter is driving. One threw and one did not, so exactly
one of the two reached a dialog — and the source says which.

**It generalises, and that is why it is written here rather than left as this row's oddity.**
Of the 15 distinct `new OpenDialog(` sites `macro-fork.tsv` records, **13 are the
two-argument constructor and 2 are the three-argument one** — `Compiler.java:219` and
`MacroInstaller.java:387`, and the family's ruling is true of those two alone.
`tests/test_macros_rows.py` derives the split from the tsv and ij1's source rather than
quoting it. Correcting the family is `tools/macro_fork.py`'s work and a ticket of its own:
the `reference_arm` column is a per-family constant, so telling the truth about it means
splitting one family into two and re-deriving every row that carries it.

WHAT THE THREAD RENAME IS FOR, AND WHY IT IS NOT HERE
=====================================================
`:24-31` renames the calling thread — `…_Script_Macro$` for a `.js`, `.bsh` or `.py` name and
`…_Macro$` for anything else. It looks like bookkeeping and it is a switch: `Macro.abort()`
throws in place on a thread whose name ends `Macro$` and merely sets a flag on any other
(`Macro.java:71-77`), and `Macro.getOptions()` answers only for a thread whose name *starts*
`Run$_` (`:86-94`). So this one statement decides whether a cancelled dialog unwinds here or
at `IJ.run`'s `testAbort`.

`ij1/macro.py:33-39` already ruled the gate out of the port, in as many words: PyFiji names a
command thread after its command (`executer.start`), so no thread here can match either test,
and transcribing the gate *"would make the whole mechanism dead code with a comment claiming
otherwise"*. The rename would therefore change the name of a thread nothing reads.
`THREAD_SUFFIX` and `SCRIPT_THREAD_SUFFIX` below are declared as the data they are, so a
reader finding them absent would not have to guess whether that was a reading or an oversight
— `sync_windows.CONTROL_CHECKBOXES`' rule.

WHAT IS NOT TRANSCRIBED
=======================
* **`runMacro` (`:161-177`) and everything under it.** `new Interpreter()` at `:162` is the
  refusal, and `:163`'s `interp.run(macro, arg)` is the whole of what this row exists to do.
  The `catch` around it is worth reading even so: a `RuntimeException` whose message is
  `Macro canceled` returns the string `"[aborted]"` (`:173`) and reports nothing, so an
  interpreter error that has already shown itself does not show twice.
* **The four other engines.** `runJavaScript` (`:245-265`), `runBeanShell` (`:293-306`) and
  `runPython` (`:315-328`) each look for a plugin by name and, failing that, offer to
  download a jar (`downloadJar`, `:330-343`). `runScript` (`:267-285`) dispatches through
  `PlugInInterpreter` or, failing that, by reflection. ADR 0020 is where a Python plugin
  contract lives; none of this is it.
* **`runMacroFromJar` (`:186-210`) and `runMacroFromIJJar` (`:212-240`)** — the same read
  against a class loader's resources. `runMacroFromIJJar`'s fallback is `runMacroFile(name,
  arg)` on the bare name, which is what makes `resolve_path`'s no-extension rungs reachable
  from a caller that passed no path at all.
* **`installTool` (`:52-54`'s arm)**, which hands a `Tool.ijm` or `Menu.ijm` to
  `MacroInstaller.installTool` and so to the toolbar's macro-tool slots —
  `ij1/macro_installer.install`'s `is_tool` branch, and a mechanism
  `command_survey.MECHANISM_NAMES` already declares.
* **`filePath` (`:15`, `:129`)**, a static holding the last file loaded, with a public
  getter (`:346-348`) and setter (`:350-352`). Nothing in `ij/` reads it; it is the macro
  language's `getDirectory("file")` answer, so it arrives with the interpreter.
* **`OpenDialog.setLastDirectory` and `setLastName` (`:137-138`)** — the two statics
  `ij1/open_dialog.py` already has, written from the *resolved* file rather than from the
  dialog. So in ij1 running a macro found under `user.dir` moves the application's idea of
  where the user is, and `resolve_path` returning a value rather than acting is what leaves
  that assignment to a caller that does not exist yet.

THE CHARSET IS NOT THE ONE THE OTHER DOOR USES
===============================================
`:135` reads the file as `new String(buffer, 0, size, "ISO8859_1")` — an explicit charset —
where `MacroInstaller.open:404` reads the *same kind of file* through a `FileReader`, which
is the JVM's default charset. Two doors onto one macro file and two decodings, which is ij1's
and not a transcription artefact. `ij1/macro_installer.open_file` carries the other half of
this note; the two agree on ASCII and are unmeasured elsewhere, because no committed cell in
this repo has a non-ASCII macro file in it.
"""
from __future__ import annotations

import os

from pyfiji.ij1 import menus
from pyfiji.ij1.shortfall import NotTranscribed

#: `:30` and `:28`, the two names `run` gives the calling thread. Declared and not applied —
#: see this module's docstring for `ij1/macro.py`'s ruling, which is what makes applying them
#: a change to a string nothing reads.
THREAD_SUFFIX = "_Macro$"
SCRIPT_THREAD_SUFFIX = "_Script_Macro$"

#: `:27` and `:139-144`, the three extensions that mean *not the macro language*. One tuple
#: because ij1 tests the same three in both places; the consequences differ — the first
#: chooses a thread name and the second chooses an engine — and the set does not.
SCRIPT_EXTENSIONS = (".js", ".bsh", ".py")

#: `:34`'s `new OpenDialog("Run Macro or Script...", path)` — the title, which is also the
#: key `OpenDialog`'s two-argument constructor tries **before** `path=`
#: (`OpenDialog.java:39`). Nothing in the sweep's options string matches it, which is why the
#: fallback at `OpenDialog.java:41` is what this row's reference arm actually took.
DIALOG_TITLE = "Run Macro or Script..."

#: `:48`, `:50` and `:52-53` — the two prefixes and the four suffixes `run` dispatches on
#: before its fall-through. Declared as data because the fall-through is the arm this row
#: cannot reach and these are what select the others.
JAR_PREFIX = "JAR:"
IJ_JAR_PREFIX = "ij.jar:"
TOOL_SUFFIXES = ("Tool.ijm", "Tool.txt", "Menu.ijm", "Menu.txt")

#: `:87`/`:93` and `:106`/`:112`, the two extensions the ladder probes when a name carries
#: none. `.txt` first, so a directory holding both `X.txt` and `X.ijm` answers `X` with the
#: `.txt` — which is the order `Menus.installStartupMacroSet` uses for `StartupMacros` as
#: well (`Menus.java:1600-1605`), so the two agree. Worth checking rather than assuming,
#: because the *other* ladder in this tree — `Executer.loadLut` — probes five spellings and
#: none of them is either of these.
FALLBACK_EXTENSIONS = (".txt", ".ijm")

#: The mechanism this row waits on. One sentence naming one mechanism —
#: `sync_windows.NOT_TRANSCRIBED_SENTENCE`'s rule, and the reason it can be kept here is that
#: everything above the interpreter in this row's path is built: the dialog, the ladder and
#: the read. `command_survey.MECHANISM_NAMES` has declared this name since #70.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.macro.Interpreter, which Macro_Runner.runMacro:162 constructs and :163 hands the "
    "file to — the whole of what this row does once its dialog has chosen a file "
    "(Macro_Runner.java:33-39). The dialog, the path ladder and the read are built; nothing "
    "reads the text")


def is_full_path(name):
    """`:56`, and again at `:74` — ij1's own predicate, written out twice.

        boolean fullPath = name.startsWith("/") || name.startsWith("\\\\")
            || name.indexOf(":\\\\")==1 || name.indexOf(":/")==1;

    Four rules, and the last two are **`indexOf(...)==1`** rather than a `charAt(1)==':'`
    test, so they are true only when the colon is at index 1 — a drive letter, and a
    single-character one. `CC:\\x` is not a full path by this rule and `C:\\x` is.

    A function here because ij1 spells it twice and the two spellings are identical: an
    expression duplicated character for character is the kind that drifts on the next edit,
    and the repo's rule is that a transcription may name what ij1 repeats without repeating
    it. Both call sites below cite their own line.
    """
    return (name.startswith("/") or name.startswith("\\")            # :56, :74
            or name.find(":\\") == 1 or name.find(":/") == 1)


def has_extension(path):
    """`:83`'s `f.getName().contains(".")` — a dot **anywhere in the last segment**.

    Not a suffix test: `my.macro` has an extension by this rule and so does `.hidden`. It is
    computed once, above every fallback, and never recomputed — which is what makes the
    `.txt`/`.ijm` probes below reachable only for a name with no dot at all.
    """
    return "." in os.path.basename(path)


def resolve_path(name, macros_dir=None, working_dir=None):
    """`runMacroFile`'s path ladder, `Macro_Runner.java:74-128` — the half of that method
    that decides *which file*, with the read and the interpreter left to the caller.

    Returns the path ij1 would have opened, or `None` when `:125-128`'s
    `IJ.error("RunMacro", "Macro or script not found:\\n \\n"+path)` is where it ends. The
    error itself is the caller's, because ij1's message quotes `path` — the ladder's *last*
    candidate rather than the name it was given — and that distinction is only visible if the
    ladder returns a candidate rather than a boolean.

    Returned rather than acted on, `frame_commands.reset_list`'s seam: this is the one part
    of the class that can be asserted with no interpreter and no file dialog, so it is the one
    part written as a value.

    The rungs, in ij1's order:

    1. **`:77-81`** — a name that is not a full path is joined to `Menus.getMacrosPath()`,
       *if there is one*. A null macros directory leaves `path` as the bare name, which is
       what makes rung 4 the one that finds a relative file on an install with no `macros/`.
    2. **`:82-85`** — `exists` is tested **only when the name has a dot**. A name without one
       is not probed as itself here at all.
    3. **`:86-98`** — `.txt` then `.ijm`, and only for a name with no dot and no full path.
    4. **`:99-102`** — `path` re-tested. Reached when rung 2 was skipped or rung 3 failed, and
       it is the rung that finds an extension-less *file*: `macros/Foo` with no dot and no
       `Foo.txt` beside it.
    5. **`:103-123`** — the same three probes again under `System.getProperty("user.dir")`,
       and again only when the name is not a full path. `user.dir` is the JVM's working
       directory, which for a launched Fiji is the install root.

    **`f==null` at `:125` is dead in both directions**, and it is transcribed as this
    sentence rather than as a branch: `f` is assigned `new File(...)` at `:82` and reassigned
    at every rung, and `new File` cannot return null. `ij1/duplicator.py`'s `dup` note is the
    same reading one class over, and `CONTEXT.md`'s twelfth caution is why a test that cannot
    fail is written down instead of written out.
    """
    if macros_dir is None:
        macros_dir = menus.macros_path()                             # :78
    if working_dir is None:
        working_dir = os.getcwd()                                    # :104, user.dir
    full_path = is_full_path(name)                                   # :74
    path = name                                                      # :75
    exists = False                                                   # :76
    if not full_path and macros_dir is not None:                     # :77-79
        path = macros_dir + name                                     # :80
    extension = has_extension(path)                                  # :82-83
    if extension:                                                    # :84
        exists = os.path.exists(path)                                # :85
    if not exists and not full_path and not extension:               # :86
        for suffix in FALLBACK_EXTENSIONS:                           # :87-97
            candidate = path + suffix
            if os.path.exists(candidate):
                path, exists = candidate, True
                break
    if not exists:                                                   # :99
        exists = os.path.exists(path)                                # :100-101
    if not exists and not full_path:                                 # :103
        base = working_dir + os.sep + name                           # :104
        if not extension:                                            # :105
            for suffix in FALLBACK_EXTENSIONS:                       # :106-116
                candidate = base + suffix
                if os.path.exists(candidate):
                    path, exists = candidate, True
                    break
        if not exists:                                               # :118-122
            if os.path.exists(base):
                path, exists = base, True
    return path if exists else None                                  # :125-128


class Macro_Runner:
    """Macro_Runner, Macro_Runner.java:14-354 — *"runs macros and scripts installed in the
    Plugins menu as well as macros and scripts opened using the Plugins/Macros/Run command"*.

    **The class name keeps ij1's underscore**, which no other module in this package has had
    to decide. ij1 uses it because `Menus` treats an underscore in a class name as *this is a
    plugin* (`Menus.java`'s plugins-folder scan), and the file it names is
    `Macro_Runner.java`; a transcription that tidied it to `MacroRunner` would make the one
    citation a reader follows — the file name — the one thing the class does not say.
    `ij.plugin.MacroRunner` is a **different class** in the same package, the `Thread` that
    `MacroInstaller.actionPerformed` starts, and it is named in
    `ij1/macro_installer.popup_action_performed`. Two classes one underscore apart, and only
    one of them backs a row.
    """

    def run(self, arg):
        """Macro_Runner.run(String), Macro_Runner.java:21-62 — the empty-argument arm.

        `IJ_Props.txt:386` binds this row to a bare class name, so `arg` is `""` and the arm
        entered is `:33-47`: rename the thread, open the dialog, and hand what it returns to
        `runMacroFile`. Three of those four statements are built here — `THREAD_SUFFIX`'s
        note says why the first is not applied, `ij1/open_dialog.OpenDialog` is the second,
        and `resolve_path` above is the third's ladder — and the fourth is the refusal.

        **The raise is here and there is no `_refuse` helper**, which is
        [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied:
        `claim_audit.refusing_functions` grades a whole `def`, so a `run` whose body is a
        *call* reads as a transcription and `mechanism_reach`'s `sealed` walk seals on it.

        **It refuses before the dialog rather than after it**, and that is a choice with a
        cost. A click on this row in ij1 puts a file chooser on screen and only then does
        nothing useful; PyFiji says so without the chooser. The alternative — show the
        dialog, resolve the path, then raise — would make the row `runs` by
        `command_survey.is_built`'s reading, because that predicate asks the class and the
        module's `BUILT_LABELS` and cannot see how far a body got. A row that opens a dialog
        and then refuses is a row that has taken something from the user and given nothing
        back, and ADR 0018's whole point is that a refusal is an answer said *first*.

        `:40-46`'s `Recorder` block is below the same line and is named in
        `ij1/recorder.py`, not here: it records `runMacro(path)` after the file has been run,
        so it is not reachable until the interpreter is.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")   # :34-39


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:386`'s `macros02`, and the one row of
#: `Plugins ▸ Macros`' three that `command_survey --pane tickets` called **silent**: its cell
#: *"moved nothing on either specimen"*. The pane's own caution applies and the reading above
#: is what it asked for — the row moved nothing because it ran a TIFF through an interpreter
#: that had nothing to say about it, not because the row does nothing.
#:
#: **No `MENU_ROWS` and no `MENU_COMMAND`**: `executer._register_module` reads that as a
#: module which registers a refusal and no command.
MENU_GAPS = {
    "Run...": NOT_TRANSCRIBED_SENTENCE,                  # IJ_Props.txt:386 macros02
}
