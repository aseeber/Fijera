"""TRANSCRIPTION — ij/plugin/Compiler.java, the two menu rows of a compiler that never compiles.

`ij.plugin.Compiler` backs **three** rows of the props file and PyFiji owes exactly two of
them, because the third is not this class on the measured install:

| props | path | argument | the arm |
| --- | --- | --- | --- |
| `options04` | `Edit ▸ Options ▸ Compiler...` | `options` | `showDialog` (`:268-282`) |
| `macros03` | `Plugins ▸ Macros ▸ Edit...` | `edit` | `edit` (`:44-49`) |
| `plug-in05` | `Plugins ▸ Compile and Run...` | — | `compileAndRun` (`:51-74`) |

`IJ_Props.txt`'s `plug-in05` reads `"Compile and Run...",ij.plugin.Compiler`, and
`docs/wayfinder/command-inventory.tsv:777` records what the **install** resolves that label to:
`sc.fiji.compat.Compile_and_Run`, out of `fiji-2.14.0.jar`. PyFiji builds its menu from the
props file, so the row it draws really is this class's and registers `NotBuilt` on it — and it
is still not work, because `command_survey.backlog_rows`' scope floor
([#151](https://github.com/aseeber/PyFiji/issues/151)) reads the *inventory* and drops it by
name: a row the install answers from `sc.fiji.compat` is
[ADR 0020](../../../docs/adr/0020-python-plugin-contract.md)'s plugin arm rather than map
#140's. So no ticket owns it, and
[#356](https://github.com/aseeber/PyFiji/issues/356)'s two rows are the whole of what this
class owes — the two arms of a compiler that do no compiling: one shows a dialog about `javac`
and one opens a file chooser for a text editor.

So this module names `javac` once, in a refusal no row of this install can reach.

THE TWO CELLS ARE 5 ms AND 1,639 ms, AND THE RATIO IS THE FINDING
================================================================
`docs/wayfinder/command-effects.tsv:130` and `:377`, both specimens:

    Compiler...   OK      5 ms / 5 ms         after = prefs=(+.javac.target=8)
    Edit...       THREW   1,639 / 2,120 ms    threw = java.lang.RuntimeException: Macro canceled

One row completes in five milliseconds and moves exactly one preference key. The other spends
between one and a half and two seconds doing nothing at all, because it stops at
`Compiler.java:219` — a `java.awt.FileDialog` that went on screen and waited for the sweep's
dismisser to close it.

**`:219` is one of only two three-argument `new OpenDialog(` sites in the whole of ij1**, and
[#320](https://github.com/aseeber/PyFiji/issues/320) found the other
(`MacroInstaller.java:387`) while measuring `Plugins ▸ Macros ▸ Install...`.
`docs/wayfinder/macros-rows.md` §3 derives the split — 13 of the family's 15 sites take the
**two**-argument constructor, whose `:41` reads `path=` out of the macro options, and 2 take
the three-argument one, which is title-keyed only and so has nothing to fall back on. That
ticket's finding was that `macro_fork.FAMILIES`' `open-dialog` ruling describes the minority
arm and is quoted on the majority; this row is the other member of the minority, and its cell
is the matching half of the pair:

* `Install...` (3-arg) threw `Macro canceled` after the dismisser cancelled a real dialog;
* `Run...` (2-arg) came back `OK` with nothing moved, because `path=` skipped the dialog.

**And the four cells together correct a reading the durations invite.** `Run...` is the
*two*-argument row and it is the **slowest** of the three chooser rows at 2,360 ms, because
`path=` skipped its dialog and it then read a TIFF and handed it to the interpreter:

    Install...    3-arg      THREW    2,099 / 3,594
    Edit...       3-arg      THREW    1,639 / 2,120
    Run...        2-arg      OK       2,360 / 2,379
    Compiler...   no dialog  OK           5 /     5

So the arity decides the *outcome* and the clock says nothing about it. What the clock does
separate is the last row from the other three, and that comparison is this ticket's own:
`Compiler...` and `Edit...` are one class, one harness and one pair of specimens apart, and
the only difference between their arms is that one of them opens a chooser. The factor is
**328** on one specimen and **424** on the other. `tests/test_compiler_rows.py` asserts all
four rows and reads
the arity split back off `tests/test_macros_rows.py`'s derivation rather than re-deriving it.

~~`Compiler...` IS TRANSCRIBED WHOLE AND STILL REFUSES, ON A LAYOUT RULE~~
=========================================================================
**IT RUNS, AS OF [#507](https://github.com/aseeber/PyFiji/issues/507), AND THE HEADING IS
STRUCK RATHER THAN DELETED BECAUSE THE ARGUMENT UNDER IT WAS THE OVERTURNED ONE.**

`show_dialog` is real — every widget, both `validateTarget` calls and the preference write.
The row sat in `MENU_GAPS` from #356 to #507 because **its only interactive path raises**,
which was `ij1/fft.py`'s ruling for `Process ▸ FFT ▸ FFT Options...`
([#324](https://github.com/aseeber/PyFiji/issues/324)), quoted here rather than re-argued:
*"a row whose only interactive path raises is not a row that runs, and calling it built would
put a black label on a menu row that cannot answer."*

[#502](https://github.com/aseeber/PyFiji/issues/502) **overturned that rule**, on this
class's own evidence read one mechanism over. `tools/command_effects.js:2334` drives every
row through `IJ.run(label, options)`, `GenericDialog.showDialog` under macro options is
`dispose(); return;` (`GenericDialog.java:1509-1512`), and so no cell in
`command-effects.tsv` was ever taken on a path that calls `pack()`. The queue's published
meaning is *one label here is one label that runs the day that mechanism lands*, and for this
row the widget buys a **click** and the cell is not the click's.
`docs/wayfinder/column-growth-rows.md` is that ruling and `docs/wayfinder/multi-line-label-rows.md`
is #507 applying it to the four labels `ij.gui.MultiLineLabel` held. `FFT Options...` — the
row #324's sentence was written for — had already run out of the same ruling one ticket
earlier, so the rule and its first customer were retired together.

What did **not** change is the dialog: a click still cannot draw it, and the two absences
below are still there in the same order. What changed is that neither of them is this row's,
because neither is on the arm anything measured.

**Two absences stand on the interactive arm, in the order a click meets them, and both are
measured** (`tests/test_compiler_rows.py`):

1. **`ij.gui.MultiLineLabel`.** `info` has newlines in it, and `GenericDialog.addMessage`
   builds a `MultiLineLabel` rather than a `Label` for such a string
   (`GenericDialog.java:794-795`) — a `Canvas` that measures its own lines, so its height is
   not a peer's. `ij1/generic_dialog.py` has named it since
   [#167](https://github.com/aseeber/PyFiji/issues/167) and refuses in `layout` rather than in
   `add_message`, which is why the macro arm is unaffected. ~~**This row is the first in the
   backlog to wait on it**, so `command_survey.MECHANISM_NAMES` declares it from today~~ — and
   #507 retired that entry, because *"the macro arm is unaffected"* and *"one label here is
   one label that runs the day that mechanism lands"* cannot both be true of the same row.
   The widget is still absent and is still named here; what it no longer has is a label.
2. **`GridBagLayout`'s column-growth pass**, behind it. Take the newlines out and the dialog
   still refuses: the checkbox spans two columns and needs **262 px** where they give
   **101 px**.

The second one is worth a sentence of its own, because it says something `FFT Options...`
could not. That dialog has no `addNumericField` at all, so *both* its columns are 0 px wide
and its own docstring reads the refusal as *"only a label/field pair gives a column a width,
and this dialog has no addNumericField, addStringField or addChoice"*. This one **has** the
pair — `Target: ` and its field are exactly the 101 px — and overflows anyway, because a
checkbox's label is longer than a numeric field's. So the growth pass is not a rule about
dialogs with no fields; it is a rule about any dialog whose widest spanning widget is wider
than its narrow first row, and the 101 is the measurement that separates the two readings.

~~**The refusal costs the preference write the reference measured, and that costs nothing.**~~
**It cost it on the click and never on the measured arm, and #507 is what separated the two.**
`docs/wayfinder/command-effects.tsv:130`'s whole `after` column is `+.javac.target=8`; ADR
0011 already rules out the file half of it, and the session half has exactly one reader in the
whole of ij1 — `getTargetAsString`, which `compile:120` hands to `javac`. So the value this
row would have stored is read only below a refusal, and a click that stops here loses nothing
any other PyFiji path could observe. Said out loud because the general rule runs the other
way: a row whose cell moved something is usually a row a `MENU_GAPS` filing would cost.

One thing about the dialog that is not a refusal at all: **its title is `Compile and Run`, not
`Compiler`** (`:270`). The row labelled `Compiler...` opens a window named after the *third*
row, the one Fiji takes away.

NOT TRANSCRIBED, and every item is below one of the two rows or below no row at all
===================================================================================
The block `tools/silent_arms.py` counts as this class's exposure.

* ~~**`ij.plugin.frame.Editor`**~~ — `edit:46-47` and `showErrors:201-208`, and **both are
  built as of [#495](https://github.com/aseeber/PyFiji/issues/495)**. `Edit...` was this
  entry's whole `MENU_GAPS` claim and it leaves the mechanism queue with the window; the error
  window is still unreachable, because `compile` above it refuses on `javac` and that is the
  sentence it now answers with. The item is struck rather than deleted so that a reader of
  #356, which put `Edit...` here, finds what happened to it.
* ~~**`Editor.setDefaultDirectory(dir)`**~~ (`:251`), likewise: the static is
  `ij1/editor.set_default_directory` and `open` calls it on **every** successful pick, exactly
  where ij1 does. It was the one line of `open` that was not transcribed and there is no longer
  one.
* **`javac`, in all three of its shapes** — `CompilerTool.getDefault` (`:432-440`) and its two
  subclasses, `javax.tools.JavaCompiler` and `com.sun.tools.javac.Main`. `isJavac` (`:106-110`)
  is the predicate `compileAndRun:58` branches on and PyFiji's answer is *no compiler at all* rather
  than *no compiler found*, which is ADR 0018 §1's distinction: reproducing ij1's own
  javac-not-found path would file a shortfall as an ij1 outcome and send the reader to
  `Macro_Runner.downloadJar`.
* **`getClassPath` (`:165-176`)** reads `System.getProperty("java.class.path")`, which
  `ij1/system_properties.py` answers `None` for: R1 renames that key to `python.path` and
  **never answers a Python value under a Java name**, and the rename is the right one for a
  property *dump* and the wrong one for a **compiler classpath** — `sys.path` is where this
  process looks for modules, not a list of directories any javac would read. `add_jars` below
  is the half of it that needs no JVM and is transcribed.
* **`runPlugin` / `PlugInExecuter` (`:263-266`, `:305-370`)** — a thread, a class loader and
  `loader.loadClass(name).newInstance()`. There is no `.class` file for PyFiji to load and no
  loader to load it with.
* **`checkForUpdate` (`:76-104`)** downloads `Compiler.jar` from imagej.net over an
  `IJ.getClassLoader()` reflection call. A network fetch of a jar, which is
  `Update ImageJ...`'s shape without its ruling — it is below `compileAndRun`, so no row
  reaches it and no ruling is owed.

WHAT `IJ.javaVersion()` IS HERE, AND WHY IT IS DECLARED LOCALLY
===============================================================
`validateTarget:289-290` clamps the target to the running JVM's version, and PyFiji has no
JVM. `ij1/java_properties.py` already ruled the shape — *"a JVM fact is a divergence and an
unbuilt PyFiji arm is a gap"* ([#321](https://github.com/aseeber/PyFiji/issues/321)) — and
what is new here is that the fact has to produce a **number** for a row that gets as far as
arithmetic, where every earlier site could name the property and stop.

`JAVA_VERSION` below is that number, `8`, and it is not typed from memory: it is
`java_version_of` — `IJ.java:95-111`, transcribed — applied to the `java.version` the
reference's own JVM reported, `1.8.0_322` (`docs/wayfinder/command-effects-env.tsv:3`).
`tests/test_compiler_rows.py` re-derives it from that file, so the constant cannot drift from
the install it is a fact about.

**Declared here and not as an `ij.java_version()`**, which is a smaller claim than it looks.
`IJ.javaVersion()` has four other call sites in ij1 — `ImageJ.java:208` and `:230` (window
layout and drag-and-drop), `ImageInfo.java:43` (`Image ▸ Show Info...`) and
`JavaProperties.java:75` (a row that already refuses on the property table) — and giving
`ij.py` a version would answer all of them at once, from a two-row ticket. `new_plugin`'s
`set_extension` is the precedent for hosting a foreign static where its one live caller is;
when a second caller arrives, this moves and this paragraph goes with it.

**The divergence is unreachable on the measured desktop and reachable in principle**, which is
worth stating precisely because it is the kind that hides. The clamp bites only when the
stored `.javac.target` exceeds the running JVM: `docs/wayfinder/ij-prefs-fixture.txt` has no
`javac` line at all — which is why the reference's `after` column reads `+.javac.target=8`,
the key **arriving** — so on this install the target is 8, the clamp compares 8 against 8, and
PyFiji and ij1 agree. A user on a Java 17 desktop whose file says 17 would get 17 from ij1 and
8 from here.
"""
from __future__ import annotations

import os

from pyfiji.ij1 import editor, generic_dialog, prefs
from pyfiji.ij1.ij import FONT10, IJ, URL2, add_separator, get_directory
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.shortfall import NotTranscribed

#: `Compiler.TARGET_KEY`, `:23` — `"javac.target"`, which `Prefs.get`/`Prefs.set` store under
#: `KEY_PREFIX + key`. The registry entry carries the dot; see `prefs.JAVAC_TARGET`.
TARGET_KEY = prefs.JAVAC_TARGET

#: `Compiler.info`, `:18-22` — the four-line message `showDialog` puts under its checkbox,
#: character for character including the `" \n"` blank line ij1 writes to get vertical space
#: out of one component. That middle line is why the message is one string and not four
#: `addMessage` calls — and it is also what makes the component an `ij.gui.MultiLineLabel`
#: rather than a `java.awt.Label`, which is the whole of this row's refusal.
INFO = ("Library JAR files (e.g., imagescience.jar) should\n"
        "be located in either plugins/jars or plugins/lib.\n \n"
        "The javac command line will be displayed in\n"
        "the Log window if ImageJ is in debug mode.")

#: `Compiler.java:274`'s help URL, spelled out because `addHelp` stores it and nothing else
#: in this module reads it.
HELP_URL = URL2 + "/docs/menus/edit.html#compiler"

#: `FilenameFilter.accept`'s three extensions, `:259`. `ij.plugin.Compiler` implements
#: `java.io.FilenameFilter` and **nothing in ij1 ever passes it to a `list()` call** — the
#: comment above it (`:256-257`) says *"only show files with names ending in `.java`"* and then
#: *"doesn't work with Windows"*, which is `java.awt.FileDialog.setFilenameFilter` being a
#: no-op on Win32. Transcribed as the dead interface it is, because a reader of `open` will
#: otherwise wonder why the chooser shows every file.
ACCEPTED_EXTENSIONS = (".java", ".macro", ".txt")

#: `open`'s two extension gates, `:226` and `:230`, keyed by which message `open` was called
#: with. `msg.startsWith("Compile")` is the test ij1 writes (`:225`), so the *message string*
#: decides which list applies — the same string that titles the chooser. Held as a table so
#: that `open` reads the rule rather than restating it, and so a test can ask for either gate
#: without going through a file dialog.
COMPILE_EXTENSIONS = (".java", ".class")
EDIT_EXTENSIONS = (".java", ".txt", ".ijm", ".js", ".py", ".bsh")

#: `IJ.java:95-111`'s answer for the JVM the reference ran on. Derived rather than typed: see
#: the module docstring's last section for why the number is here and not in `ij.py`.
MEASURED_JAVA_VERSION = "1.8.0_322"


def java_version_of(version):
    """`IJ.java:95-111` — `System.getProperty("java.version")` to ij1's integer, whole.

    The chain is transcribed in ij1's order because the order decides two of the answers:
    `"1.8..."` is caught by the first test and never reaches the fourth, and `"9.0.1"` falls
    past three tests to the one that spells `startsWith("9")`.

    **The second and third tests read two characters and add**, which is how `"17.0.2"`
    becomes 17 and `"21.0.1"` becomes 21 — and it is also the limit of the arithmetic, named
    rather than left to be discovered: a `"30.x"` JVM matches neither, falls to the final
    `else`, and is reported as **8**. Nothing in this repo runs a JVM at all, so that is a
    reading of ij1 and not a defect PyFiji can meet.
    """
    if version is None or len(version) < 2:                     # :96
        version = "1.8"                                         # :97
    if version.startswith("1.8"):                               # :98
        return 8                                                # :99
    if version[0] == "1" and version[1].isdigit():              # :100
        return 10 + (ord(version[1]) - ord("0"))                # :101
    if version[0] == "2" and version[1].isdigit():              # :102
        return 20 + (ord(version[1]) - ord("0"))                # :103
    if version.startswith("1.6"):                               # :104
        return 6                                                # :105
    if version.startswith("1.9") or version.startswith("9"):    # :106
        return 9                                                # :107
    if version.startswith("1.7"):                               # :108
        return 7                                                # :109
    return 8                                                    # :111


#: `IJ.javaVersion()` as this module answers it. One expression, so the constant and its
#: derivation cannot part company; `tests/test_compiler_rows.py` re-derives the argument from
#: `docs/wayfinder/command-effects-env.tsv`.
JAVA_VERSION = java_version_of(MEASURED_JAVA_VERSION)

#: `Compiler.target`, `:29` — `(int)Prefs.get(TARGET_KEY, 8)`, a **static initialiser**, so
#: ij1 reads the file once when the class is first loaded and every later click sees whatever
#: the last one left. `IJ.runPlugIn` loads the class on the first click of either row, so the
#: read happens after boot rather than at start-up.
#:
#: `None` until something asks, which reproduces both halves of that: the read happens on the
#: first use rather than at import, and it happens once. It **has** to be lazy — `executer`
#: imports every module of this package at boot to find its row declarations, and `prefs.load`
#: raises `PrefsLoadedTooLate` once a key has been served (`prefs.py:113-119`), so a
#: module-level `prefs.get` here would move ij1's class-load read to before the file is read.
_target: int | None = None

#: `Compiler.generateDebuggingInfo`, `:27` — a plain static, `false` on a fresh JVM, written
#: only by this dialog's checkbox. Never persisted: ij1 has no `Prefs` line for it, so the
#: `javac -g` choice lives exactly as long as the JVM does.
_generate_debugging_info = False

#: `Compiler.dir` and `Compiler.name`, `:25` — the chooser's memory, statics for the same
#: reason. `dir` is seeded from `IJ.getDirectory("plugins")` the first time `open` is asked
#: with no path (`:218`) and both are written on every successful pick (`:249-250`).
_dir: str | None = None
_name: str | None = None


def reset():
    """Not ij1's — four statics have no reset in a JVM that restarts, and tests need one.

    `new_plugin.reset`'s shape and its argument, with one addition: `_target` back to `None`
    is *not* the same as `_target = 8`. `None` is the class not yet loaded, so the next read
    goes to the preference file; `8` would be the class loaded on a machine whose file says
    nothing. A test that wants to assert the preference is read at all needs the first.
    """
    global _target, _generate_debugging_info, _dir, _name
    _target = None
    _generate_debugging_info = False                            # :27
    _dir = None                                                 # :25
    _name = None                                                # :25


def target():
    """`Compiler.target` — the static, read from the preference on first touch.

    The cast is ij1's: `Prefs.get(String,double)` is the overload `:29` calls, so the file's
    value arrives as a double and `(int)` truncates towards zero. A hand-edited `8.9` is 8
    here exactly as it is there.
    """
    global _target
    if _target is None:
        _target = int(prefs.get(TARGET_KEY))                    # :29
    return _target


def generate_debugging_info():
    """`Compiler.generateDebuggingInfo` — read by nothing else here, since `compile` refuses."""
    return _generate_debugging_info


def validate_target(value, java_version=None):
    """validateTarget, Compiler.java:284-292 — three clamps and the preference write.

    Returns the clamped value rather than assigning the static, so the arithmetic can be
    asserted at every rung without a dialog; `show_dialog` is what writes it back. The
    `Prefs.set` is ij1's own and stays inside, because it is the whole of what the measured
    cell moved and a caller that skipped it would make the row's one observable optional.

    **The first clamp is commented `//Java 8 or 9` in ij1 and tests for 4 and 5.** Both halves
    are odd and both are transcribed as written: the values are the old `-source 1.4`/`1.5`
    spellings, and the comment appears to be about what they are rewritten *to*. What makes it
    a clamp of its own rather than dead code under `:287` is the **destination**: without it, 4
    and 5 would be floored to 6 a line later, and with it they land on 8. Two ways in, and
    neither is this dialog's default — a preference file that already says 4 or 5, or a user
    typing one into the *Target:* field. The macro arm can produce neither, because
    `getNextNumber` gives back the default it was shown.

    **`Prefs.set` is session-scoped here** (ADR 0011), so PyFiji does not carry the target into
    `IJ_Prefs.txt` on quit where ij1 does. The reference's `after` column records the key
    *arriving* in the file, which is the half PyFiji declines; the value in force for the rest
    of the session is the same one.
    """
    java_version = JAVA_VERSION if java_version is None else java_version
    if value == 4 or value == 5:                                # :285
        value = 8                                               # :286
    if value < 6:                                               # :287
        value = 6                                               # :288
    if value > java_version:                                    # :289
        value = java_version                                    # :290
    prefs.set(TARGET_KEY, value)                                # :291
    return value


def target_as_string(value):
    """getTargetAsString, Compiler.java:294-301 — the `-source`/`-target` spelling.

    Below `compile`'s refusal and transcribed anyway, because it is the one place the
    integer's meaning is written down: 6 and 7 both come back `"1.6"`, which is a **collision**
    — `validate_target` can produce 7 and this turns it into a 1.6 compile. Named rather than
    corrected; ij1 has shipped it that way and a transcription that fixed it would be
    answering a question nobody asked of this row.
    """
    if value < 8:                                               # :295
        return "1.6"                                            # :296
    if value == 8:                                              # :297
        return "1.8"                                            # :298
    return str(value)                                           # :300


def accept(directory, name):
    """accept(File,String), Compiler.java:258-260 — `java.io.FilenameFilter`, and dead.

    Transcribed because the class **implements** the interface and a reader who sees that in
    the signature is owed the body; `ACCEPTED_EXTENSIONS` carries the reason it never runs.
    `directory` is ij1's unused parameter and is kept for the same reason the interface is.
    """
    return name.endswith(ACCEPTED_EXTENSIONS)                   # :259


def add_jars(path, parts):
    """addJars, Compiler.java:179-197 — the recursive `.jar` sweep, appending to `parts`.

    `sb` is a `StringBuffer` in ij1 and a list here, because the separator handling is the one
    thing a naive join would get wrong: ij1 appends `File.pathSeparator + path + name` per jar,
    so every entry is *preceded* by a separator and the caller's accumulated string is never
    empty. A list plus an explicit join at the call site says that without making the caller
    remember it.

    **The underscore rule is the whole of this method** (`:192`): a jar whose name contains an
    underscore is skipped *unless* the folder it sits in ends `jars` or `lib`. That is ij1's
    way of keeping plugin jars — which are named with underscores so `Menus` picks them up as
    commands — off the compiler's classpath, while letting a library that happens to have one
    through when it is filed as a library. `isJarsFolder` is computed from the directory
    **before** the separator is appended (`:186-187`) and is *not* recomputed for a recursed
    subdirectory, so a `lib/` inside a plugin folder gets its own reading and a
    `plugins/jars/sub/` does not inherit its parent's.

    Below `getClassPath`'s refusal — it needs `java.class.path` and this does not — so this is
    reachable only from a test and from a caller that has its own classpath. Transcribed for
    `new_plugin.plugin_source`'s reason: a computation that ends in a refusal is invisible
    unless something can call it without the refusal.
    """
    listing = None                                              # :180
    if os.path.isdir(path):                                     # :182
        listing = sorted(os.listdir(path))                      # :183
    if listing is None:                                         # :184
        return parts                                            # :185
    is_jars_folder = path.endswith("jars") or path.endswith("lib")   # :186
    path = add_separator(path)                                  # :187
    for name in listing:                                        # :188
        child = path + name                                     # :189
        if os.path.isdir(child):                                # :190
            add_jars(child, parts)                              # :191
        elif name.endswith(".jar") and ("_" not in name or is_jars_folder):   # :192
            parts.append(child)                                 # :193
    return parts


#: What each unbuilt arm of this class waits on. **`MENU_GAPS` reads none of these as of
#: [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the one entry left is below no
#: row at all — so the table is now what its first sentence always said it was, a per-arm
#: record, rather than also the module's queue declaration.
#:
#: **One sentence for one class, and it is nobody's row.** `javac` is the compiler itself,
#: which no row of this install reaches. `options` (`Edit ▸ Options ▸ Compiler...`) left at
#: #507 because the row runs; `edit` (`Plugins ▸ Macros ▸ Edit...`) left at #495 because its
#: window was built; `errors` left with it. Four sentences became one over three tickets and
#: each departure had a different cause, which is why `tests/test_compiler_rows.py` walks the
#: table rather than counting it.
#:
#: **What `options` said and why it is gone.** It named `ij.gui.MultiLineLabel` —
#: `Compiler.info` is four lines, `GenericDialog.addMessage` builds a `MultiLineLabel` for
#: such a string (`GenericDialog.java:794-795`), and `ij1/generic_dialog.py` has refused that
#: in `layout` rather than in `add_message` since #167. The sentence then said, correctly,
#: *"which is why the macro arm this row's measured cell was taken on runs the whole dialog
#: and writes .javac.target"* — and that clause is the one that retired it. A mechanism whose
#: own refusal sentence records that the measured arm runs past it is a mechanism this row was
#: never queued behind. #502 ruled the general case and #507 applied it here. The second absence it
#: named behind the first — the column-growth pass, 262 px against 101 — is still there and is
#: still a **click**'s wall, which is exactly why it was never this row's either.
NOT_TRANSCRIBED = {
    # **`edit` and `errors` went with
    # [#495](https://github.com/aseeber/PyFiji/issues/495)**, which built
    # `ij.plugin.frame.Editor`. `edit` was this module's `MENU_GAPS` entry for
    # `Plugins ▸ Macros ▸ Edit...` and the row runs now; `errors` named the window
    # `showErrors:201` opens for javac's diagnostics, and what stops that arm is `javac`
    # below it, which is the sentence it would have had to become. Two entries out of one
    # table on one landing, and only one of them was a row.
    # `:58`, `:106-110`, `:372-453`. The class's own name, and the arm the menu cannot reach.
    "javac": ("a Java compiler: CompilerTool.getDefault (Compiler.java:432-440) tries "
              "javax.tools.JavaCompiler and then com.sun.tools.javac.Main, and PyFiji has "
              "neither, no class loader to run the output with (PlugInExecuter:324-368) and "
              "no .class file for one to load. Below no row anybody owns: IJ_Props.txt's "
              "plug-in05 names this class for Plugins > Compile and Run..., Fiji answers "
              "that label from sc.fiji.compat.Compile_and_Run (command-inventory.tsv:777), "
              "and command_survey's scope floor drops the row for exactly that reason"),
}


class Compiler:
    """Compiler, Compiler.java:16-303. A `PlugIn` and a `FilenameFilter`.

    Two labels and neither of them runs, so nothing here is reached by a click — `MENU_GAPS`
    below answers both rows and this class is what a test, and `IJ.runPlugIn` from outside the
    menu, can still call.

    Held as a class with the statics outside it because that is ij1's arrangement:
    `IJ.runPlugIn` builds a fresh `Compiler` per click and every field the two rows touch is
    `static`, so a second click on either row sees the first one's answers.
    """

    def run(self, arg):
        """run(String), Compiler.java:31-42 — three arms, and the third has no row.

        **The `else` is not a fall-through for an unrecognised argument**, which is the one
        thing about this dispatch worth reading twice: anything that is not `edit` or `options`
        is treated as a *path*, and the guard at `:37` is a message rather than a refusal —
        `IJ.error("Compiler", ...)` on a name that does not end `.java`, and `compileAndRun`
        on everything else, the empty string included. So `IJ.runPlugIn("ij.plugin.Compiler",
        "")` is a compile-and-run with an empty path, which is what `Plugins ▸ Compile and
        Run...` would have been if Fiji had not replaced the class.
        """
        if arg == "edit":                                       # :32
            self.edit()                                         # :33
        elif arg == "options":                                  # :34
            self.show_dialog()                                  # :35
        else:                                                   # :36
            if arg is not None and len(arg) > 0 and not arg.endswith(".java"):   # :37
                IJ.error("Compiler", 'File name must end with ".java"')          # :38
            else:
                self.compile_and_run(arg)                       # :40

    def edit(self):
        """edit, Compiler.java:44-49 — the chooser, then the window that is not here.

        `open` runs for real: `Edit...`'s whole difference from `Install...` is which of the
        two three-argument `OpenDialog` sites it is. `:46` was this row's whole refusal until
        [#495](https://github.com/aseeber/PyFiji/issues/495) built
        `ij.plugin.frame.Editor`, and it is two statements now.

        **A cancelled chooser returns without needing an editor at all** (`:45`'s `if`), and
        that is the arm every committed cell of this row took — so the two statements below are
        reached by a *successful* pick, which no reference in this repo has ever made on this
        row. The committed cell therefore grades the chooser and not the window, which is worth
        saying out loud beside a landing: this label leaves the mechanism queue on the strength
        of an arm its own reference never entered, and the arm is asserted by
        `tests/test_editor.py` §5 driving `open` with a path instead.

        **`ed.open` is handed the two statics and not two locals** (`:47`), because `open`
        writes them at `:249-250` and ij1 reads them back here. A version that threaded the
        pair through would agree today and would stop agreeing the first time `open`'s `else`
        branch — the one that parses a path by hand — disagreed with `OpenDialog`'s split.

        Returns the editor, which ij1 does not: its `edit` is `void` and drops the local. Kept
        so that a test can assert the window's title without going through `WindowManager`,
        which is `new_plugin.get_editor`'s reason one class over.
        """
        if self.open("", "Open macro or plugin"):               # :45
            ed = editor.open_editor()                           # :46
            ed.open(_dir, _name)                                # :47
            return ed

    def compile_and_run(self, path):
        """compileAndRun, Compiler.java:51-74 — down to the compiler, which is not here.

        No row of the measured install reaches this (see the module docstring), and it is
        transcribed as far as it goes for ADR 0008's reason: a class read only as far as its
        menu rows go is a class whose next reader has to start again. Everything above the
        refusal is real — the chooser, the two-extension gate, and the `.class` test at `:54`.

        **`:55`'s `substring(0, length-1)` drops one character and not five.** The name ends
        `.class` and what `runPlugin` is handed is `Foo.clas`, because `runPlugin:264` then
        drops *five* (`"remove \\".java\\" or \\".clas\\""`). Two methods sharing one
        off-by-design, transcribed as the pair it is rather than simplified to `Foo`.
        """
        if not self.open(path, "Compile and Run Plugin..."):    # :52
            return                                              # :53
        if _name.endswith(".class"):                            # :54
            self.run_plugin(_name[:len(_name) - 1])             # :55
            return                                              # :56
        # `:58` — `if (!isJavac())`, and PyFiji's answer is *no compiler at all*. The three
        # lines under it (`:59-70`) are ij1's own recovery: log, check for an update, look for
        # a `Compiler` plugin, download `Compiler.jar`. Named in the module docstring.
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED['javac']} yet")

    def run_plugin(self, name):
        """runPlugin, Compiler.java:263-266 — `new PlugInExecuter(name)`.

        One statement above the thread, and the statement is the five-character truncation
        `compile_and_run` documents. Raises rather than returning, because a class loader is
        the mechanism and a name with no loader behind it is not a partial answer.
        """
        name = name[:len(name) - 5]                             # :264
        # `:265` — `new PlugInExecuter(name)`: a thread at `Thread.MIN_PRIORITY+2` that resets
        # the escape flag, runs `ij.plugin.ClassChecker` and then loads the class.
        raise NotTranscribed(
            f"PyFiji has no {NOT_TRANSCRIBED['javac']} yet (the plugin it would load is "
            f"{name!r})")

    def open(self, path, msg):
        """open, Compiler.java:214-254 — the chooser and the extension gate, whole but one line.

        Writes the two statics and returns ij1's `okay`. Three readings the transcription had
        to make:

        1. **The message decides the gate** (`:225`). `msg.startsWith("Compile")` is the only
           thing separating `.class` from `.ijm`, so the string that titles the chooser is also
           the rule — which means `edit`'s gate is chosen by the *absence* of the word rather
           than by the argument `run` dispatched on.
        2. **`toLowerCase(Locale.US)`** (`:223`), not the default locale. ij1 spells the locale
           out here where it does not elsewhere, and the reason is the Turkish dotless i:
           `"FOO.JAVA".toLowerCase()` under `tr_TR` gives `foo.java` with a dotless i and the
           `.java` test fails. Python's `str.lower()` is locale-independent, so the two agree
           by construction rather than by care.
        3. **The `else` branch parses the path by hand** (`:236-246`) rather than through
           `OpenDialog.decodePath`, and it differs: it looks for `/` first and only then `\\`,
           and it requires the index to be `> 0` — so a path beginning `/foo.java` is filed as
           directory `""` and name `/foo.java`. Transcribed as written.

        `:251`'s `Editor.setDefaultDirectory(dir)` was the one line missing and is here from
        [#495](https://github.com/aseeber/PyFiji/issues/495). It is fired on every successful
        pick including the `else` branch's, which is ij1's placement and not the obvious one:
        a caller that passed a path never saw a chooser and still moves the editor's memory of
        where files come from.
        """
        global _dir, _name
        if path == "":                                          # :217
            if _dir is None:                                    # :218
                _dir = get_directory("plugins")                 # :218
            od = OpenDialog.with_default_dir(msg, _dir, _name)  # :219
            directory = od.get_directory()                      # :220
            file_name = od.get_file_name()                      # :221
            okay = file_name is not None                        # :222
            lc_name = file_name.lower() if okay else None       # :223
            if okay:                                            # :224
                if msg.startswith("Compile"):                   # :225
                    if not lc_name.endswith(COMPILE_EXTENSIONS):        # :226
                        IJ.error('File name must end with ".java" or ".class".')   # :227
                        okay = False                            # :228
                elif not lc_name.endswith(EDIT_EXTENSIONS):     # :230
                    IJ.error('File name must end with ".java", ".txt", ".ijm", '
                             '".js" or ".py"')                  # :231
                    okay = False                                # :232
        else:
            i = path.rfind("/")                                 # :236
            if i == -1:                                         # :237
                i = path.rfind("\\")                            # :238
            if i > 0:                                           # :239
                directory = path[:i + 1]                        # :240
                file_name = path[i + 1:]                        # :241
            else:
                directory = ""                                  # :243
                file_name = path                                # :244
            okay = True                                         # :246
        if okay:                                                # :248
            _name = file_name                                   # :249
            _dir = directory                                    # :250
            editor.set_default_directory(directory)             # :251
        return okay                                             # :253

    def show_dialog(self):
        """showDialog, Compiler.java:268-282 — transcribed whole, and it runs under macro options.

        Five widgets and two `validateTarget` calls around them. The order of the two is what
        makes the measured cell what it is: the first (`:269`) writes the preference **before**
        the dialog is shown, so a cancelled dialog has still written the key — and the measured
        arm does not cancel, so the cell cannot tell the two writes apart. Said here because a
        reader looking at `after = prefs=(+.javac.target=8)` would otherwise credit it to `:281`.

        **`gd.addNumericField("Target: ", target, 0, 3, "")`** (`:271`) — the trailing space in
        the label is ij1's and is kept, and the empty units string is *not* an empty units
        panel: `GenericDialog.java:210-211` treats `""` as no units at all, which
        `generic_dialog.add_numeric_field:1017` transcribes. So the dialog has one column of
        label and one of field, which is what the message below it overflows.

        **`getNextBoolean` under macro options answers presence, not value**
        ([#144](https://github.com/aseeber/PyFiji/issues/144)), so the invariant arm's
        *"every checkbox unticked"* is not a choice the harness made — it is what an options
        string with no `generate` key means. `docs/wayfinder/macro-fork.tsv:130` records this
        row's family as `checkbox` with `arg:checkbox@Compiler.showDialog:273`.
        """
        global _target, _generate_debugging_info
        _target = validate_target(target())                     # :269
        gd = generic_dialog.GenericDialog("Compile and Run")     # :270
        gd.add_numeric_field("Target: ", _target, 0, 3, "")     # :271
        gd.set_insets(15, 5, 0)                                 # :272
        gd.add_checkbox("Generate debugging info (javac -g)",
                        _generate_debugging_info)               # :273
        gd.add_help(HELP_URL)                                   # :274
        gd.add_message(INFO, FONT10)                            # :275-276
        gd.show_dialog()                                        # :277
        if gd.was_canceled:                                     # :278
            return                                              # :278
        _target = int(gd.get_next_number())                     # :279
        _generate_debugging_info = gd.get_next_boolean()        # :280
        _target = validate_target(_target)                      # :281

    def get_class_path(self, path):
        """getClassPath, Compiler.java:165-176 — refused at statement two.

        `:168` is `System.getProperty("java.class.path")`, the table
        `ij1/java_properties.py` ruled absent, and it is the **first** thing appended — so
        there is no prefix for the rest of the method to hang off. The two halves that need no
        JVM are reachable without it: the plugin's own directory is `os.path.dirname(path)`
        (`:169-171`) and `Menus.getPlugInsPath()` (`:172`) is `menus.plugins_path`, which
        `add_jars` above takes.
        """
        # `:168` — `sb.append(System.getProperty("java.class.path"))`.
        raise NotTranscribed(
            "PyFiji has no java.class.path: Compiler.getClassPath:168 opens the classpath "
            "with the JVM's own, which is the property table ij1/java_properties.py names "
            "as absent. The two halves below it need no JVM and are built — the directory "
            f"holding {path!r} is :169-171 and compiler.add_jars(menus.plugins_path()) "
            "is :172-174")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **Empty, and [#507](https://github.com/aseeber/PyFiji/issues/507) emptied it.**
#:
#: It held `Compiler...` on `ij.gui.MultiLineLabel` from #356 to #507, and what retired the
#: entry is not a widget arriving — it is
#: [#502](https://github.com/aseeber/PyFiji/issues/502)'s ruling applied one mechanism over.
#: `generic_dialog.layout` is where the multi-line label is refused (#167) and
#: `GenericDialog.showDialog` under macro options disposes without packing
#: (`GenericDialog.java:1509-1512`), so the arm `command-effects.tsv:130` was taken on never
#: asks for a layout. `report_mechanism_queue`'s published meaning is *one label here is one
#: label that runs the day that mechanism lands*, and for this row that number was zero: the
#: widget buys the **click** and the cell is not the click's.
#:
#: The name is kept as an empty dict rather than deleted because `executer._register_module`
#: reads `MENU_GAPS` with `getattr(..., None) or {}` either way, and a module that spells it
#: empty says *this class owes the queue nothing* where a module with no name at all says
#: only *nobody wrote one*. `ij1/stack_editor.py` dropped the name entirely at #501 and
#: `silent_arms`' exposure could not tell that from an oversight.
MENU_GAPS: dict[str, str] = {}

#: Both of this class's rows a click **runs**, `label -> argument`. `IJ_Props.txt`'s
#: `options04` is `"Compiler...",ij.plugin.Compiler("options")` and its `macros03` is
#: `"Edit...",ij.plugin.Compiler("edit")`; its `plug-in05` names this class for
#: `Plugins ▸ Compile and Run...` and the install answers that label from Fiji's own
#: `sc.fiji.compat.Compile_and_Run` instead, so this class owes two rows and not three.
#:
#: **`Compiler...` joined this table at #507 and `Edit...` at #495**, and the two arrived by
#: two different routes: `Edit...` was waiting on a window somebody had to build, and this
#: one was waiting on nothing the reference ever reached.
MENU_ROWS = {
    "Compiler...": "options",                            # IJ_Props.txt options04
    "Edit...": "edit",                                   # IJ_Props.txt macros03
}

MENU_COMMAND = Compiler

#: Both, as of #507. Required rather than optional now — `executer.ROW_DECLARATIONS`' *"more
#: than one label"* clause bites from the moment `MENU_ROWS` holds two, and
#: `command_survey.is_built` would otherwise answer `True` for a label this module had said
#: nothing about, which is #141's eleven rows.
BUILT_LABELS = ("Compiler...", "Edit...")
