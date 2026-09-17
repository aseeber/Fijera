# `ij.plugin.Compiler`'s two rows — a compiler whose two menu rows are the two arms that do not compile

[#356](https://github.com/aseeber/PyFiji/issues/356). The class backs three rows of
`IJ_Props.txt` and PyFiji owes two of them: `Edit ▸ Options ▸ Compiler...` (`options04`) and
`Plugins ▸ Macros ▸ Edit...` (`macros03`). Both refuse, on two different mechanisms, and
neither of them is the arm the class is named for. **No Fiji was launched, no `jjs` was run
and no reference was taken**: every figure below comes off `docs/wayfinder/command-effects.tsv`,
`command-effects-env.tsv`, `command-inventory.tsv`, `ij-prefs-fixture.txt` and the pinned
1.54p tree under `build/ij1src/`.

The module is `src/pyfiji/ij1/compiler.py`; the preference is `prefs.JAVAC_TARGET`; the
evidence is `tests/test_compiler_rows.py`.

| | before | after |
| --- | --- | --- |
| rows of this class that are answered | 0 of 2 | **2 of 2** — 0 run, 2 `NeedsMechanism` |
| new mechanism names | — | **1** — `ij.gui.MultiLineLabel` |
| purpose-built references taken | — | **0** |
| committed cells asserted | 0 | **4** — two rows × two specimens |
| backlog rows | 228 | **228** |
| rows still somebody's to build | 132 | **130** |
| tickets | 80 | **80** — the group survives on the two refusals |
| mechanism queue, labels | 94 | **96**; `a non-image top-level window` 24 → **25**, `ij.gui.MultiLineLabel` 0 → **1** |
| `command_survey.MECHANISM_NAMES` | 34 | **35** |
| `mechanism_reach` calibration | 34 × 6 | **35 × 6** |

## 1. Three rows, and the compiling one is out of scope by a rule that predates this ticket

`Compiler.run` is a three-way dispatch (`:31-42`) and the props file sends it three labels:

    options04   Edit > Options > Compiler...     "options"   showDialog
    macros03    Plugins > Macros > Edit...       "edit"      edit
    plug-in05   Plugins > Compile and Run...     (none)      compileAndRun

`command-inventory.tsv:777` records what the **install** resolves the third one to:
`sc.fiji.compat.Compile_and_Run`, out of `fiji-2.14.0.jar`. So Fiji replaces the class on the
one row that would have reached the compiler.

**PyFiji still draws that row as this class's**, and that is worth stating rather than
glossing: PyFiji builds its menu from `IJ_Props.txt` and the retarget is the install's, so
`executer.COMMANDS["Compile and Run..."]` is `(NotBuilt, "ij.plugin.Compiler")` and always
was. What keeps it out of this ticket is one level up —
`command_survey.backlog_rows`' **scope floor**, which
[#151](https://github.com/aseeber/PyFiji/issues/151) added and whose docstring names this
exact row:

> `IJ_Props.txt` gives `Plugins ▸ Compile and Run...` and `Edit ▸ Options ▸ Memory &
> Threads...` `ij.plugin.*` classes and the install retargets both to `sc.fiji.compat`

So the row is not another ticket's and not this one's: it is ADR 0020's plugin arm, and no
ticket will ever own it. `tests/test_compiler_rows.py` asserts all three halves — the props
value, the resolved class, and the row's absence from `backlog_rows` — so a floor that stopped
dropping it would fail here rather than quietly make a third row this class's.

**The consequence for the module is the whole of its shape.** `compileAndRun`, `compile`,
`getClassPath`, `runPlugin`, `PlugInExecuter` and both `CompilerTool` subclasses are below a
row nobody owns, so the word `javac` appears in exactly one refusal sentence and that sentence
answers no label.

## 2. Five milliseconds against 1,639, and the second three-argument `OpenDialog`

`command-effects.tsv:130` and `:377`, both specimens:

| row | outcome | ms (a / b) | after |
| --- | --- | --- | --- |
| `Compiler...` | `OK` | 5 / 5 | `prefs=(+.javac.target=8)` |
| `Edit...` | `THREW` | 1,639 / 2,120 | `threw=java.lang.RuntimeException: Macro canceled` |

One class, one harness, one pair of specimens, and the only difference between the two arms is
that one of them opens a file chooser. **The factor is 328 on one specimen and 424 on the
other**, and that is what a `java.awt.FileDialog` plus the sweep's 120 ms dismisser poll costs. It is the
one comparison in the whole effect reference that holds class, specimen and harness fixed and
varies only the chooser.

`Edit...` stops at `Compiler.java:219`, and that line is one of only **two** three-argument
`new OpenDialog(` sites in the whole of ij1. [#320](https://github.com/aseeber/PyFiji/issues/320)
found the other (`MacroInstaller.java:387`) and derived the split —
`tests/test_macros_rows.py` re-derives it every run, 13 sites at the two-argument
constructor and 2 at the three-argument one — and its finding was that
`macro_fork.FAMILIES`' `open-dialog` ruling describes the minority arm and is quoted on the
majority. This row is the other member of the minority.

**What this ticket's cells add to that reading is that duration says nothing.** #320's pair
was `Install...` (3-arg, `THREW`, 2,099 ms) against `Run...` (2-arg, `OK`, 2,360 ms) — and the
*two*-argument row is the slower of the two, because `path=` skipped its dialog and it then
read a TIFF and handed it to the interpreter. So a reader who took the timing as the tell
would have got the arity backwards. Across all four cells:

    Install...    3-arg    THREW    2,099 / 3,594
    Edit...       3-arg    THREW    1,639 / 2,120
    Run...        2-arg    OK       2,360 / 2,379
    Compiler...   no dialog  OK         5 /     5

The outcome column separates the constructors and the clock does not. Asserted in
`tests/test_compiler_rows.py` §2 against all four rows.

## 3. `Compiler...` is transcribed whole and still refuses, and the 101 px is the finding

`show_dialog` is real — five widgets, both `validateTarget` calls, the preference write — and
the row is `MENU_GAPS` anyway, because its only interactive path raises.
[#324](https://github.com/aseeber/PyFiji/issues/324) ruled that case for
`Process ▸ FFT ▸ FFT Options...` and the ruling is quoted rather than re-argued: *"a row whose
only interactive path raises is not a row that runs, and calling it built would put a black
label on a menu row that cannot answer."*

**Two absences stand on the arm, in the order a click meets them, and both are measured.**

1. **`ij.gui.MultiLineLabel`.** `Compiler.info` (`:18-22`) is four lines, and
   `GenericDialog.addMessage` builds a `MultiLineLabel` rather than a `Label` for a string
   with a newline in it (`GenericDialog.java:794-795`) — a `Canvas` that measures its own
   lines, so no peer metric answers for it. `ij1/generic_dialog.py` has carried the absence
   since [#167](https://github.com/aseeber/PyFiji/issues/167) and refuses in `layout` rather
   than in `add_message`, which is exactly why the macro arm is unaffected: a dialog built and
   disposed without being measured is not refused for a geometry nobody asks for.

   **This row is the first in the backlog to wait on it**, so
   `command_survey.MECHANISM_NAMES` declares it from today and `mechanism_reach.SITES` gives
   it `("ij.gui.MultiLineLabel", "<init>")`. That site is the growth pass's opposite: the
   entry one line above it in both tables is the one whose mechanism *"has no node in ij1's
   class graph at all"* and had to take a substitute, and this one is a real 108-line `Canvas`
   in `ij/gui/`.

2. **`GridBagLayout`'s column-growth pass**, behind it. Take the newlines out of `info` and
   the dialog still refuses: the checkbox spans two columns and needs **262 px** where they
   give **101 px**.

**The second measurement is what this ticket adds to #324's**, and it changes the reading of
that rule. `FFT Options...` has no `addNumericField` at all, so both its columns are 0 px wide
and `ij1/fft.py` reads the refusal as *"only a label/field pair gives a column a width, and
this dialog has no addNumericField, addStringField or addChoice."* This dialog **has** the
pair — `Target: ` and its field are the 101 — and overflows anyway, because a checkbox's label
is longer than a numeric field's. So the growth pass is not a rule about dialogs with no
fields; it is a rule about any dialog whose widest spanning widget is wider than its narrow
first row, and 101 rather than 0 is the number that tells the two readings apart.

`tests/test_compiler_rows.py` §4 measures both, and measures the third case too — take the
message away entirely and the checkbox alone still refuses.

## 4. The refusal costs a preference, and the preference costs nothing

This is the one place where `FFT Options...`' precedent does not transfer for free. That row's
committed cell is **empty**, so filing it under `MENU_GAPS` gave up nothing measurable. This
row's cell moved something: `+.javac.target=8`, the team's file going 96 entries to 97.

Three readings make the trade sound, and they are separate:

* **The file half was never available.** ADR 0011 rules out writing `IJ_Prefs.txt`, so the
  `96 → 97` the cell records is a divergence PyFiji already declares for every preference
  there is.
* **The session half has one reader in the whole of ij1**, and it is below the compiler:
  `getTargetAsString` (`:294-301`), whose only caller is `compile`'s `-source`/`-target`
  options at `:119-122`. So the value this row would have stored is read only below a refusal
  on a row nobody owns.
* **`tests/test_compiler_rows.py` produces it anyway.** The macro arm runs the whole of
  `showDialog` end to end and the test reads `.javac.target` back out of the session, so the
  half PyFiji *can* reproduce is reproduced and asserted against the reference's own `after`
  string — it is a click that cannot reach it, not the code.

The general rule runs the other way — a row whose cell moved something is usually a row a
`MENU_GAPS` filing would cost — which is why the exception is written down here rather than
left as a silence.

**The `+` is derived, not read.** `prefs.JAVAC_TARGET`'s default is 8 because
`Compiler.java:29` is `(int)Prefs.get(TARGET_KEY, 8)` and
`docs/wayfinder/ij-prefs-fixture.txt` has no `javac` line at all — asserted, so a fixture
gaining one is a failure rather than a silent change of meaning. That is `BINARY_COUNT`'s
shape exactly, one class over.

### A third read timing, which the two constants cannot say

`BINARY_COUNT`'s note says a `CLASS_LOAD` key reaches its row *"only on a fresh JVM"*. That is
right about the second click and wrong about the first: `ij.plugin.Compiler`'s static
initialiser runs when `IJ.runPlugIn` first loads the class, which happens after boot. So the
preference is read at the first click of either row, once, and every later click sees what the
first one left.

`compiler._target` is `None` until something asks, which reproduces both halves — and it
**has** to be lazy for a second reason: `executer.command_modules` imports every module of the
package at boot to read its row declarations, and `prefs.load` raises `PrefsLoadedTooLate`
once a key has been served. A module-level `prefs.get` here would move ij1's class-load read
to before the file is read. `tests/test_compiler_rows.py` §3 asserts the read has not happened
before the first ask and does not happen twice.

## 5. `IJ.javaVersion()` — one number, four other call sites, and why it is declared locally

`validateTarget:284-292` clamps the target to the running JVM and PyFiji has no JVM.
`ij1/java_properties.py` already ruled the shape in [#321](https://github.com/aseeber/PyFiji/issues/321)
— *"a JVM fact is a divergence and an unbuilt PyFiji arm is a gap, and a row is filed under
the gap"* — and what is new here is that the fact has to produce a **number** for a row that
gets as far as arithmetic, where every earlier site could name the property and stop.

`compiler.JAVA_VERSION` is that number and it is not typed from memory. `java_version_of` is
`IJ.java:95-111` transcribed whole, and the constant is that function applied to the
`java.version` the reference's own JVM reported — `1.8.0_322`,
`docs/wayfinder/command-effects-env.tsv:3`. The test re-derives it from that file, so the
number cannot part company with the install it is a fact about.

**Declared in `compiler.py` and not as an `ij.java_version()`**, and the price of the
alternative is derived rather than estimated: `IJ.javaVersion()` has **four** call sites in
ij1 outside this class — `ImageJ.java:208` and `:230` (window layout and drag-and-drop),
`ImageInfo.java:43` and `JavaProperties.java:75` — and a version on `ij.py` would answer all
of them from a two-row ticket. `new_plugin.set_extension` is the precedent for hosting a
foreign static where its one live caller is. The test counts the call sites off the tree, so
the price is re-read every run rather than quoted.

**The divergence is unreachable on this desktop and reachable in principle.** The clamp bites
only when the stored target exceeds the running JVM; the team's file has no `javac` line, so
the target is 8, the clamp compares 8 against 8, and ij1 and PyFiji agree. A user on a Java 17
desktop whose file says 17 would get 17 from ij1 and 8 from here. `validate_target` takes the
version as an argument so that both arms are assertable, and the test asserts both.

## 6. Six smaller readings, all asserted

* **The dialog's title is `Compile and Run`** (`:270`), not `Compiler`. The row labelled
  `Compiler...` opens a window named after the third row — the one Fiji takes away.
* **`getTargetAsString` collides at 6 and 7** (`:294-301`): both come back `"1.6"`, so a target
  `validateTarget` can produce turns into a 1.6 compile. Named rather than corrected.
* **ij1's own error message is one extension short of its own gate.** `:230` tests six
  suffixes — `.java`, `.txt`, `.ijm`, `.js`, `.py`, `.bsh` — and `:231` lists five of them and
  omits `.bsh`. Derived from the source rather than quoted.
* **The message decides which gate applies** (`:225`). `msg.startsWith("Compile")` is the only
  thing separating `.class` from `.ijm`, so the string that *titles* the chooser is also the
  rule — and `edit`'s gate is chosen by the absence of a word rather than by the argument
  `run` dispatched on.
* **`run`'s guard excludes a branch `compileAndRun` still carries.** `:37` refuses any
  argument that does not end `.java`, so `:54-55`'s `.class` arm is unreachable through `run`
  and only `IJ.runPlugIn` can get there. The pair is also ij1's one off-by-design worth
  keeping: `:55` drops one character and `runPlugin:263-266` drops five, so `Foo.class`
  becomes `Foo.clas` and then `Foo`.
* **`addJars`' underscore rule** (`:179-197`). A jar whose name contains an underscore is
  skipped unless its folder ends `jars` or `lib` — ij1 keeping plugin jars, which are named
  with underscores so `Menus` picks them up as commands, off the compiler's classpath.
  `isJarsFolder` is computed per directory and **not** inherited by a recursed subdirectory,
  which the test exercises with a `plugins/jars/sub`.

## 7. Work left

* **`Editor.setDefaultDirectory(dir)` (`:251`) is the one line of `open` not transcribed**, a
  static on the absent window class, called on every successful pick. No committed cell
  reaches it — `Edit...`'s cancels — and it arrives with the editor.
* **`ij.plugin.frame.Editor` is now named by four modules** — `new_plugin`, `commands`,
  `simple_commands` and this one — and the nine labels between them are the largest group
  inside the queue's largest entry, which `a non-image top-level window` puts back at 25
  with this ticket's one arrival. `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` derives
  the split; `docs/wayfinder/macros-rows.md` §2 has the reading about what the window's own
  half is worth against the `record` call in three dozen files.
* **`ij.gui.MultiLineLabel` gates more than this row and the queue counts one.** The mechanism
  queue's unit is *labels that turn green the day it lands*, and this is the only one; the
  component is also `a modal message box`'s first internal step
  (`tests/test_plugin_filter_runner.py:986-994` reaches it), so a reader who took the 1 as the
  size of the gap would be reading ADR 0014's #150 addendum backwards.
* **`src/pyfiji/ij1/__init__.py`'s prose census names fewer than half the package.** Derived
  with the one-liner `docs/wayfinder/import-rows.md`'s §8 records; `compiler.py` is among the
  unnamed. [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per
  ticket hides the lapse rather than fixing it; the number is the only thing that moves.
