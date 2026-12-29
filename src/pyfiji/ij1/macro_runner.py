"""TRANSCRIPTION — ij/plugin/Macro_Runner.java, `Plugins ▸ Macros ▸ Run...`.

354 lines, one row, and **the refusal was not at statement one** — which made it the odd one
out of [#320](https://github.com/aseeber/PyFiji/issues/320)'s three. The row's whole path was
built except its last statement: the thread rename is a divergence `ij1/macro.py` ruled on in
#32, the file dialog is `ij1/open_dialog.py` and has been since #43, and `resolve_path` below
is the ladder that turns what the dialog returned into a file. What was missing was the thing
that *reads* the file, and [#586](https://github.com/aseeber/PyFiji/issues/586) built it —
see the section below, which is also the account of how a refusal can be paid by a commit
that opens neither the module it lives in nor the module it names. Findings:
`docs/wayfinder/macros-rows.md`.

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
* **The three other engines.** `runJavaScript` (`:245-265`) and `runBeanShell`
  (`:293-306`) each look for a plugin by name and, failing that, offer to download a
  jar (`downloadJar`, `:330-343`). `runScript` (`:267-285`) dispatches through
  `PlugInInterpreter` or, failing that, by reflection. `run_macro_file` raises by
  suffix on `.js` and `.bsh`, while ~~`runPython` (`:315-328`)~~ is transcribed as
  `Macro_Runner.run_python` to execute native Python 3 in-process (ADR 0020's Jython
  refusal still governs undeclared `.py` files discovered under `plugins/`).
* ~~**`runMacroFromJar` (`:186-210`)**~~ — built via `zipfile` resource lookup
  across `plugins/` / `macros/` JARs and explicit `jar_path!resource` syntax.
* ~~**`installTool` (`:52-54`'s arm)**~~ — **built at
  [#615](https://github.com/aseeber/PyFiji/issues/615)**, which transcribed the toolbar's
  macro-tool slots and retired that name from `command_survey.MECHANISM_NAMES`. The arm
  now calls `macro_installer.MacroInstaller.install_tool` and stops four frames later at
  `Toolbar.setPrefs`, the `toolbar.tool0N` write that is the **single**-tool overload's
  last statement (`Toolbar.java:1879-1880`). A `Tool.ijm` gets its slot, its icon and its
  popup, and then the session cannot remember it — which is a sharper sentence than the
  one this entry carried for 545 tickets, and a preference write rather than a mechanism.
* **`getFilePath`/`setFilePath` (`:346-352`)**, the public pair over `file_path` below. The
  field is written; the accessors have no caller, here or in `ij/`.

WHAT [#586](https://github.com/aseeber/PyFiji/issues/586) BUILT, AND WHY IT IS A LANDING
=========================================================================================
`runMacro` (`:161-177`), `runMacroFromIJJar` (`:212-240`) and `runMacroFile` (`:70-158`),
which between them turn `arg` into text and text into an interpreter. The row above them
had carried the macro engine's name in `MECHANISM_GAPS` since #70, and #578 transcribed
that engine — so from that commit until this one **this module's refusal named a class the
tree already had**, and no instrument here could notice, because `claim_audit` resolves
which class a sentence names and has no opinion on whether it is still missing. That is
also why the two sentences above are phrased the way they are: the sweep reads a form and
not a tense, so a paragraph *about* a retired wait is a finding if it spells one.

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
import zipfile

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

#: `:139-142`, the two remaining script extensions keyed to the method each refusal has
#: to cite (`:143-144`'s `.py` dispatches directly to `run_python` ahead of the refusal
#: loop). Kept as a mapping rather than reconstructing the method name from the suffix,
#: matching ij1's explicit `else if`s.
SCRIPT_ENGINES = {".js": "runJavaScript", ".bsh": "runBeanShell"}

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

#: Where this port keeps the macros ij1 keeps **inside its jar**.
#:
#: `runMacroFromIJJar:218` is `c.getResourceAsStream("/macros/"+name+".txt")`, a class-loader
#: resource and not a file: there is no `macros/` directory in an ImageJ install that holds
#: these, only the jar. So the port's equivalent is package data beside this module, and
#: `docs/wayfinder/macro-reference.tsv`'s `jar` group records each one's sha256 so the copy
#: is checkable rather than assumed. `.gitattributes` keeps the bytes out of git's
#: line-ending machinery for the same reason `IJ_Props.txt` is kept out.
#:
#: **Five names and five files**, because this port commits a macro when a row runs it and
#: every row that runs one now does. `InvertAllLuts` is `Image ▸ Color ▸ Invert LUTs`,
#: `MeasureStack` is `Image ▸ Stacks ▸ Measure Stack...`, `Search` is
#: `Plugins ▸ Utilities ▸ Search...` and `ShowAllLuts` is `Image ▸ Color ▸ Display LUTs`;
#: `MagicMontageTools` is here through the **other** door,
#: `MacroInstaller.openFromIJJar`, and is a macro *set* rather than a macro.
#:
#: The sentence this replaces said *"four names and one file ... `ShowAllLuts`,
#: `MeasureStack` and `Search` are the three labels still queued behind their built-ins"*
#: and was stale in both directions for four tickets: #596 and #604 committed two of the
#: three and #615 added a fifth name the sentence had never heard of. **It is a count of
#: a directory written beside the directory**, which is the shape `CLAUDE.md`'s own
#: `--check` sentence has spent its history being wrong in — and the oracle was already
#: there, `tests/test_macro_language.py` deriving the set from `JAR_MACROS` and
#: `INSTALLED_SETS` on every run. A prose count beside a derived one does not get
#: checked by the derivation; it gets contradicted by it, silently.
#: ([#586](https://github.com/aseeber/PyFiji/issues/586),
#: [#612](https://github.com/aseeber/PyFiji/issues/612)).
MACROS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "macros")

#: `:221`'s `new InputStreamReader(is)` is the **platform default charset**, which on the
#: fidelity target is `Cp1252` — and `macros/InvertAllLuts.txt` is stored in the jar as
#: UTF-8, so ij1 decodes its one non-ASCII character (a contributor's name on line 6) as two
#: wrong ones. `macro-reference.tsv`'s `jar:InvertAllLuts` carries both digests:
#: `sha8=266c77ef` over the raw bytes and `utf8sha8=c8ca615b` over ij1's characters
#: re-encoded, and they differ for exactly that reason while the other three macros' agree.
#:
#: **This port decodes UTF-8 and keeps the bytes**, which is the opposite choice from ij1's
#: and is invisible: the two characters are inside a `//` comment, so `Tokenizer` discards
#: them before the first token. Spelled as a constant because an encoding that is never
#: named is an encoding nobody can disagree with.
MACRO_CHARSET = "utf-8"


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


def _abort_cleanup():
    """Clear status/progress and unlock the current image after `MacroCanceled` (`:167-170`)."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    IJ.show_status("")                                           # :167
    IJ.show_progress(1.0)                                        # :168
    imp = WindowManager.current_image                            # :169
    if imp is not None:
        imp.unlock()                                             # :170
    return "[aborted]"                                           # :173


#: Optional Layer-B hook `(script, arg, filename) -> str | None` installed by
#: `pyfiji.ext.scripting.install()` (ADR 0023) so `Macro_Runner.run_python` runs
#: with canonical `ij` bindings pre-injected (Recorder Python mode, Editor `.py`,
#: `Plugins > Macros > Run...`) without `pyfiji.ij1` importing `pyfiji.ext`.
python_runner_listener = None

#: Optional Layer-B hook `(macro_text, arg) -> str` installed by
#: `pyfiji.ext.scripting.install()` (ADR 0023) so `.ijm` macros with SciJava `#@`
#: parameter headers are stripped, prompted interactively when appropriate, and
#: bound before execution without `pyfiji.ij1` importing `pyfiji.ext`.
macro_preprocessor_listener = None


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

    #: `:15` — `private static String filePath`, written by `runMacroFile:129`. Nothing in
    #: `ij/` reads it: it is the macro language's `getDirectory("file")` answer, and that
    #: built-in is still refused. Written rather than named absent because the statement
    #: that writes it is now transcribed, and a field assigned by a built body is a
    #: different thing from a field nobody assigns.
    file_path: str | None = None

    def run_macro(self, macro, arg):
        """`runMacro(String, String)`, `:161-177` — build an interpreter and hand it the
        text.

        **The `catch` is the whole of the error contract and it has two arms.** A
        `RuntimeException` whose message is `Macro canceled` returns the string
        `"[aborted]"` and reports nothing, because the thing that raised it has already
        shown itself; anything else goes to `IJ.handleException`. So a macro that stops at
        `Interpreter.error` leaves no trace here beyond the return value, which is why
        `command-effects.tsv:169` is `OK` for a click whose macro could have aborted and
        the cell could not have told.

        `interp.abortMacro()`, `IJ.showProgress(1.0)` and the `imp.unlock()` at `:168-171`
        are the cleanup. The unlock is the one worth reading: a macro that locked an image
        and then died would leave every later command refused, and this is where that is
        undone — off `WindowManager.getCurrentImage()`, so a *temp* current image is not
        covered.
        """
        from pyfiji.ij1.interpreter import Interpreter, MacroCanceled

        interp = Interpreter()                                   # :162
        try:
            if macro_preprocessor_listener is not None and "#@" in macro:
                macro = macro_preprocessor_listener(macro, arg)
            return interp.run_with_argument(macro, arg)          # :163
        except MacroCanceled:
            # `MacroCanceled` is ij1's `RuntimeException(Macro.MACRO_CANCELED)` and
            # `MacroError` is a subclass of it, so this one `except` is `:172-175`'s one
            # `catch`: an `Interpreter.error`, an `exit()` and a cancelled `Dialog.show()`
            # all land here. [#596](https://github.com/aseeber/PyFiji/issues/596) widened
            # it when `exit` arrived — before that the error was the only way to get here.
            interp.done = True                                   # :165, abortMacro
            return _abort_cleanup()

    @staticmethod
    def run_python(script, arg=None):
        """`runPython(String, String)`, `:308-328` — execute a Python 3 script in-process.

        ij1 looks up a `Jython` plugin (`:318`) and offers to download `Jython.jar`
        (`:319-323`); PyFiji runs Python 3 directly instead, compiling and executing
        `script` with `getArgument()` returning `arg` (`:309`) and returning
        `str(result)` when `result` is assigned a non-`None` value (`:309-311`), else
        `None`.

        `NotTranscribed` re-raises unconditionally so shortfalls are never swallowed;
        `MacroCanceled` clears status/progress and unlocks the current image before
        returning `"[aborted]"`, matching `run_macro`; ordinary Python exceptions
        propagate out so `Executer.run` logs and unlocks on menu clicks.
        """
        from pyfiji.ij1.interpreter import MacroCanceled

        if arg is None:                                           # :316-317
            arg = ""
        filename = Macro_Runner.file_path or "<fijera-script>"
        if python_runner_listener is not None:
            try:
                return python_runner_listener(script, arg, filename)
            except NotTranscribed:
                raise
            except MacroCanceled:
                return _abort_cleanup()
        ns = {
            "__name__": "__main__",
            "__file__": filename,
            "getArgument": lambda: arg,                           # :309
        }
        try:
            code = compile(script, filename, "exec")
            exec(code, ns)
        except NotTranscribed:
            raise
        except MacroCanceled:
            return _abort_cleanup()
        result = ns.get("result")                                 # :309-311
        return str(result) if result is not None else None

    @staticmethod
    def _decode_macro_bytes(raw: bytes) -> str:
        """Decode bytes from a JAR entry using `MACRO_CHARSET` with `latin-1` fallback."""
        try:
            return raw.decode(MACRO_CHARSET)
        except UnicodeDecodeError:
            return raw.decode("latin-1")

    @staticmethod
    def _read_jar_resource(jar_path: str, resource: str) -> str | None:
        """Read `resource` from ZIP/JAR archive `jar_path`, or return `None` if absent."""
        rel = resource.lstrip("/")
        candidates = [rel]
        if not rel.startswith("macros/"):
            candidates.append(f"macros/{rel}")
        if not rel.startswith("plugins/"):
            candidates.append(f"plugins/{rel}")
        with zipfile.ZipFile(jar_path, "r") as zf:
            names = set(zf.namelist())
            for cand in candidates:
                if cand in names:
                    with zf.open(cand, "r") as entry:
                        return Macro_Runner._decode_macro_bytes(entry.read())
        return None

    @staticmethod
    def _iter_jar_archives() -> list[str]:
        """Collect `.jar`/`.zip` archives under `plugins/` and `macros/`."""
        roots: list[str] = []
        for root in (menus.plugins_path(), menus.macros_path(), MACROS_DIR):
            if root and os.path.isdir(root):
                norm = os.path.abspath(root)
                if norm not in roots:
                    roots.append(norm)
        archives: list[str] = []
        for root in roots:
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames.sort()
                for fname in sorted(filenames):
                    if fname.lower().endswith((".jar", ".zip")):
                        archives.append(os.path.join(dirpath, fname))
        return archives

    @staticmethod
    def run_macro_from_jar(name, arg=None):
        """`runMacroFromJar(String, String)`, `:186-210` — run macro resource from a JAR.

        Supports:
          * Explicit `jar_path!resource` syntax (resolved directly or under `plugins/` / `macros/`).
          * Bare resource names searched across `.jar`/`.zip` archives under `plugins/` and `macros/`.
          * Optional leading `JAR:` prefix (stripped if passed directly).
        """
        from pyfiji.ij1 import editor
        from pyfiji.ij1.ij import IJ

        if name.startswith(JAR_PREFIX):
            name = name[len(JAR_PREFIX):]
        macro = None
        base_dir = None
        try:
            if "!" in name:
                jar_spec, resource = name.split("!", 1)
                jar_candidates = []
                if is_full_path(jar_spec) or os.path.isabs(jar_spec) or os.path.exists(jar_spec):
                    jar_candidates.append(jar_spec)
                for folder in (menus.plugins_path(), menus.macros_path()):
                    if folder:
                        jar_candidates.append(os.path.join(folder, jar_spec))
                for jar_path in jar_candidates:
                    if os.path.isfile(jar_path):
                        macro = Macro_Runner._read_jar_resource(jar_path, resource)
                        if macro is not None:
                            base_dir = os.path.dirname(os.path.abspath(jar_path))
                            break
            else:
                for jar_path in Macro_Runner._iter_jar_archives():
                    macro = Macro_Runner._read_jar_resource(jar_path, name)
                    if macro is not None:
                        base_dir = os.path.dirname(os.path.abspath(jar_path))
                        break
        except (OSError, zipfile.BadZipFile) as exc:            # :203-205
            IJ.error("Macro Runner", str(exc))
            return None

        if macro is None:                                         # :191-194
            IJ.error("Macro Runner", f'Unable to load "{name}" from jar file')
            return None
        if "#include " in macro or "// include " in macro:
            macro = editor.do_include(macro, base_dir=base_dir)
        return Macro_Runner().run_macro(macro, "" if arg is None else arg)  # :206-207

    def run_macro_from_ij_jar(self, name, arg):
        """`runMacroFromIJJar(String, String)`, `:212-240`.

        `name.substring(7)` takes the `ij.jar:` off, and what is left names a resource
        rather than a path. **The fallback at `:219-220` is the interesting statement**: a
        name the jar does not hold falls through to `runMacroFile(name, arg)` *on the bare
        name*, which is what makes `resolve_path`'s no-extension rungs reachable from a
        caller that passed no directory at all — `ij.jar:Foo` looks for `macros/Foo.txt`
        and then for `Foo`, `Foo.txt` and `Foo.ijm` under the macros folder and `user.dir`.

        `IJ.getInstance()` at `:213-215` picks the class whose loader is asked, and the
        `ij==null` arm uses `new ImageStack()` — an object made only to have a class. There
        is one class loader here, so the choice has no counterpart and is not transcribed.
        """
        name = name[len(IJ_JAR_PREFIX):]                          # :217
        path = os.path.join(MACROS_DIR, name + ".txt")            # :218
        if not os.path.exists(path):                              # :219
            return self.run_macro_file(name, arg)                 # :220
        with open(path, encoding=MACRO_CHARSET, newline="") as fh:   # :221-226
            macro = fh.read()
        return self.run_macro(macro, arg)                         # :237

    def run_macro_file(self, name, arg):
        """`runMacroFile(String, String)`, `:70-158` — the ladder, the read and the engine.

        `:71`'s `if (arg==null) arg = ""` is why a macro's `getArgument()` answers the empty
        string rather than nothing for every caller in `ij/` that passes null, and `:72-73`
        is what makes `ij.jar:` a *prefix on the name* rather than a separate method on the
        caller's side.

        The ladder is `resolve_path` above and the read is `:131-135`'s explicit
        `ISO8859_1`. **The read here is `MACRO_CHARSET` and not that**, deliberately: a
        file on disk is this port's to decode and the only file a row of this port reaches
        is one it wrote. `ij1/macro_installer.open_file` carries the other half of that
        note, and the two doors still disagree in ij1 as they always did.

        `Editor.doInclude` at `:146` is wired; the two remaining script engines at `:139-142`
        are named absent in the module docstring.
        """
        from pyfiji.ij1 import editor, open_dialog

        if arg is None:                                           # :71
            arg = ""
        if name.startswith(IJ_JAR_PREFIX):                        # :72-73
            return self.run_macro_from_ij_jar(name, arg)
        path = resolve_path(name)                                 # :74-128
        if path is None:                                          # :125-128
            from pyfiji.ij1.ij import IJ

            IJ.error("RunMacro", f"Macro or script not found:\n \n{name}")
            return None
        Macro_Runner.file_path = path                             # :129
        with open(path, encoding=MACRO_CHARSET, newline="") as fh:   # :131-135
            macro = fh.read()
        open_dialog.set_last_directory(os.path.dirname(path) + os.sep)  # :137
        open_dialog.set_last_name(os.path.basename(path))         # :138
        if name.endswith(".py"):                                  # :143-144
            return self.run_python(macro, arg)
        for suffix, engine in SCRIPT_ENGINES.items():             # :139-142
            if name.endswith(suffix):
                raise NotTranscribed(
                    f"a {suffix} file reaches Macro_Runner.{engine} "
                    f"(Macro_Runner.java:139-149), one of the four script engines ADR 0020 "
                    f"is where a Python plugin contract would live and none of which this "
                    f"port has")
        macro = editor.do_include(macro, base_dir=os.path.dirname(path))  # :146
        return self.run_macro(macro, arg)                         # :147, :150-151

    def run(self, arg):
        """Macro_Runner.run(String), Macro_Runner.java:21-62 — the empty-argument arm.

        `IJ_Props.txt:386` binds this row to a bare class name, so `arg` is `""` and the arm
        entered is `:33-47`: rename the thread, open the dialog, and hand what it returns to
        `runMacroFile`. `THREAD_SUFFIX`'s note says why the first is not applied;
        `ij1/open_dialog.OpenDialog` is the second and `run_macro_file` above the third.

        **THIS BODY WAS A REFUSAL UNTIL
        [#586](https://github.com/aseeber/PyFiji/issues/586), AND NOTHING IN THIS REPO
        COULD HAVE SAID IT HAD STOPPED BEING ONE.** The sentence it raised named
        `ij.macro.Interpreter` *"which `Macro_Runner.runMacro:162` constructs and `:163`
        hands the file to"*, and that ticket built `runMacro`. So the refusal's reason
        became false in a module this row's ticket had no reason to open — #580's finding
        with the sign reversed: there an *unreachable* arm went live, and here a *reachable*
        refusal was paid by a landing one directory over. `claim_audit` reads which class a
        sentence names and cannot tell a class that is absent from one that has just
        arrived, so the only instrument was the ticket's own re-read of every label on the
        name it was emptying.

        The old body's argument against showing the dialog is kept here because it is the
        reason this is a *landing* and not a loosening: it said that showing a chooser and
        then raising *"is a row that has taken something from the user and given nothing
        back"*, and that `command_survey.is_built` could not tell the difference. Both are
        still true. What changed is that there is now something to give back.

        `:40-46`'s `Recorder` block is named in `ij1/recorder.py`, not here.
        """
        from pyfiji.ij1.open_dialog import OpenDialog

        path = None                                               # :32
        if arg == "":                                             # :33
            od = OpenDialog(DIALOG_TITLE, path)                   # :34
            directory = od.get_directory()                        # :35
            name = od.get_file_name()                             # :36
            if name is not None:                                  # :37
                self.run_macro_file(directory + name, None)       # :38-39
            return None
        if arg.startswith(JAR_PREFIX):                            # :48-49
            return Macro_Runner.run_macro_from_jar(arg[len(JAR_PREFIX):], None)
        if arg.startswith(IJ_JAR_PREFIX):                         # :50-51
            return self.run_macro_from_ij_jar(arg, None)
        for suffix in TOOL_SUFFIXES:                              # :52-54
            # `:54` — `(new MacroInstaller()).installTool(path)`. **Built at
            # [#615](https://github.com/aseeber/PyFiji/issues/615)**, which paid the
            # toolbar's macro-tool slots this arm had named since #70. It is a *single*
            # tool, so it takes `Toolbar.addMacroTool(name, installer)` and stops at that
            # overload's last statement, `setPrefs` — a preference write and not a slot.
            if arg.endswith(suffix):
                from pyfiji.ij1 import macro_installer

                return macro_installer.MacroInstaller().install_tool(arg)   # :54
        return self.run_macro_file(                               # :56-61
            arg if is_full_path(arg) else menus.plugins_path() + arg, None)


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:386`'s `macros02`, and the one row of
#: `Plugins ▸ Macros`' three that `command_survey --pane tickets` called **silent**: its cell
#: *"moved nothing on either specimen"*. The pane's own caution applies and the reading above
#: is what it asked for — the row moved nothing because it ran a TIFF through an interpreter
#: that had nothing to say about it, not because the row does nothing.
#:
#: **It left `MENU_GAPS` for `MENU_ROWS` at
#: [#586](https://github.com/aseeber/PyFiji/issues/586)**, on a ticket whose landing row was
#: in another module: `run`'s docstring has the account of how a refusal's reason can be
#: paid by a commit that never opens the file it is written in.
MENU_ROWS = {
    "Run...": "",                                        # IJ_Props.txt:386 macros02
}
MENU_COMMAND = Macro_Runner
