# `Plugins ▸ Macros`' three remaining rows — three classes, three stopping places, and the one that runs is the one nobody had to read

[#320](https://github.com/aseeber/PyFiji/issues/320). The three rows this submenu had left at
the invariant tier are `Install...`, `Run...` and `Record...` (`IJ_Props.txt:385`, `:386`,
`:390` — `macros01`, `macros02`, `macros06`). One runs and two refuse, and no two of them stop
in the same place. **No Fiji was launched, no `jjs` was run and no reference was taken**: every
figure below comes off `docs/wayfinder/command-effects.tsv`, `docs/wayfinder/macro-fork.tsv`,
`docs/wayfinder/command-inventory.tsv`, `docs/wayfinder/command-effects-env.tsv` and the pinned
1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/macro_installer.py` (extended), `ij1/macro_runner.py` and
`ij1/recorder.py`; the evidence is `tests/test_macros_rows.py`.

| | before | after |
| --- | --- | --- |
| rows of this submenu that are answered | 0 of 3 | **3 of 3** — 1 runs, 2 `NeedsMechanism` |
| new mechanism names | — | **0** — both refusals join entries the queue already had |
| purpose-built references taken | — | **0** |
| committed cells asserted | 0 | **6** — three rows × two specimens |
| backlog rows | 239 | **238** |
| rows still somebody's to build | 144 | **141** |
| tickets | 82 | **82** — the group survives on the two refusals |
| mechanism queue, labels | 93 | **95**; `a non-image top-level window` 24 → **25**, `ij.macro.Interpreter` 5 → **6** |
| `port_barrier` pins | 180 / 212 / 60 | **182 / 215 / 62** |
| `silent_arms.ROW_EXPOSURE` | 102 | **103** |
| `range_citations.CITATION_DEBT` entries | 29 | **28** — one paid, the table's first |

## 1. Three rows, three classes, and the cheapest one has the most code behind it

`ij.plugin.MacroInstaller` is 586 lines, `ij.plugin.Macro_Runner` 354 and
`ij.plugin.frame.Recorder` **1,029**. The row that ends up running is the first; the row that
costs a `super(title)` and nothing else is the third; the row that costs the whole macro
language is the middle one.

[#301](https://github.com/aseeber/PyFiji/issues/301) found that *pricing a row by its class's
size gets the answer upside down*, and [#329](https://github.com/aseeber/PyFiji/issues/329)
took that to its limit with the tree's largest row-backing class costing one already-declared
mechanism name. This submenu reads the same finding from a third angle, because here the three
sizes are shuffled against three *different* outcomes rather than against one:

    Install...   MacroInstaller.java    586 lines    runs
    Run...       Macro_Runner.java      354 lines    ij.macro.Interpreter
    Record...    Recorder.java        1,029 lines    a non-image top-level window

**And the reason `Install...` runs is not that its class is small — it is that its class was
already here.** `ij1/macro_installer.py` has transcribed `install`, `install_popup_menu`,
`add_shortcut`, `reset_menu`, `macro_names` and `is_tool` since
[#65](https://github.com/aseeber/PyFiji/issues/65), for one caller:
`menus.install_startup_macro_set`, which ij1 runs from `ImageJ.java:193` at boot to put Fiji's
five `StartupMacros.fiji.ijm` items in this very submenu. So for four tickets the class sat in
the tree with no row registered, and what this ticket wrote is three methods — `run`
(`:52-68`), `show_dialog` (`:385-398`) and `open_file` (`:400-419`) — on top of a hundred and
fifty lines that were already tested.

That is the finding a submenu term cannot usually show. `tests/test_menus.py`'s ten submenu
terms are each a sum of `len()`s over files their own ticket wrote; `MACROS_ROWS_320` is the
first whose running row is a `MENU_ROWS` declaration added to a file the tree already had.

## 2. `Record...` — the most-named absent class in the port, and then the class

**[#597](https://github.com/aseeber/PyFiji/issues/597) built it**, so §2 below is the reading
as #320 left it and this preamble is what the build found. Three things in it were wrong and
each was wrong in a way the tree could not see:

* **The price.** #320 wrote *"one window, and the window is the smaller half — what a built
  `Recorder` would want is a `record` call in each of three dozen modules."* The window was
  right and the rest was the wrong **shape**. ij1 does not record menu commands in the
  plugins: it records them in `Executer.java:65-69` and in `GenericDialog`'s six `getNext*`
  readers, and those two sites write **55 of the 75** labels of
  `docs/wayfinder/recorded-macros.tsv` that this port runs, exactly. Three dozen files is the
  price of recording everything ij1 records; two files is the price of recording a click.
* **The two buttons.** #320 argued at length for keeping *Create* and *Run* out of the
  mechanism sentence because each reaches an absence behind the window. Both absences had
  **expired** — `ui/editor.Editor.create_macro` since #495 and
  `ij1/interpreter.Interpreter.run_with_argument` since #578 — and the sentence survived four
  tickets because nothing had a door through which to press either button. What is left is
  one language (`Java`, which wants the Script Editor) and three script engines, and the
  argument for keeping them out of the row's sentence stands.
* **`claim_audit` could not have caught either**, which is the part worth keeping. Both were
  claims about controls that did not exist yet; a refusal nobody can reach is a claim nobody
  can check, and this project's sweeps check reachable ones.

The one thing #320 got exactly right is the one it was least sure of: filing the row under
*a non-image top-level window* and not under the interpreter or the editor. A click on
`Record...` builds the window and stops, and that is what `classify_row` asks.

### 2a. The reading as #320 left it

`ij.plugin.frame.Recorder` stops at `Recorder.java:50`, `super("Recorder")`, which is
`ij.plugin.frame.PlugInFrame` and so `java.awt.Frame` (`PlugInFrame.java:8,12-24`). It is the
25th label on that entry and one of the **nine** whose sentence cites a constructor's `super(`
— derived in `tests/test_macros_rows.py`, because *how many rows stop at that statement* is a
different question from *how many wait on that mechanism* and the queue can only answer the
second. No new vocabulary, and the whole class is below the statement.

What makes it worth more than one line is the *other* direction. `ij1/macro.py`'s docstring has
named two absences side by side since [#32](https://github.com/aseeber/PyFiji/issues/32) — *"the
interpreter that would write this string and the `Recorder` that would record one. Neither is
stubbed."* — and of the two it is the `Recorder` the tree has had to mention more often.
Derived rather than counted (`tests/test_macros_rows.py`):

| | modules under `src/pyfiji` that spell it |
| --- | --- |
| `Recorder` | **50** of 245 |
| `Interpreter` | **35** of 245 |

Subtract this ticket's own three modules **and every module added since** and the pair is
**40 to 30**, which is the gap as it stood the moment before the row was answered.

The first pair is the live tree and moves with every landing; the second is a counterfactual and
does not, which is why `tests/test_macros_rows.py` pins them separately and keeps a `LATER_MODULES`
list for the subtraction. The live pair stood at **36 of 182** when
[#320](https://github.com/aseeber/PyFiji/issues/320) wrote this table and was still written that
way four tickets later —
[#337](https://github.com/aseeber/PyFiji/issues/337) is where it was re-read off the test rather
than off this paragraph. Read it off `tests/test_macros_rows.py`, not off the numbers above.

Every one of those mentions is a *call site ij1 has and PyFiji does not make*:
`Recorder.record(...)` at the end of a command, `Recorder.recordOption` inside a dialog reader,
`Recorder.recordPath` inside `OpenDialog.getFileName` (`:212-213`, named there since
[#43](https://github.com/aseeber/PyFiji/issues/43)). So the mechanism queue entry this row
joins is priced at **one window**, and the window is the smaller half of what a working
recorder wants — the larger half is a `record` call in three dozen modules, which is a
transcription question in three dozen files rather than a mechanism in one. That difference is
exactly what ADR 0014's [#150](https://github.com/aseeber/PyFiji/issues/150) addendum means
when it separates *labels a mechanism turns green* from *rows a mechanism gates*, and this is
the sharpest instance the queue has: one label, three dozen files.

**The window's title is the class's own name**, which costs `claim_audit`'s prose-residue set
an entry (`Recorder` joins it, 46 → 47). That is `Channels`' shape from
[#335](https://github.com/aseeber/PyFiji/issues/335) — a refusal whose stopping statement is
`super(title)` has to quote the title — and it is the first member of that set to arrive on the
same commit that made its class transcribed, where every earlier arrival of the shape was
another module's ruling joining later.

## 3. `Run...` — the reference arm `macro-fork.tsv` records for this row is not the arm it took

`macro-fork.tsv:376` files `Run...` under the `open-dialog` family, whose ruling reads

> `OpenDialog.java:64-77` checks only a **title**-keyed option and has no `path=` fallback, so
> the dialog showed and the dismisser cancelled it; a click picks a file

and records `reference_arm = open-dialog=cancelled`. **That sentence is about
`OpenDialog`'s three-argument constructor and this row takes the two-argument one.**
`Macro_Runner.java:34` is `new OpenDialog("Run Macro or Script...", path)` with `path` still
null, which is `OpenDialog.java:36-62`; `:41` there is
`Macro.getValue(macroOptions, "path", path)`, and `path=` is the *only* key
`tools/command_effects.js:517`'s one options string carries. So the dialog never showed, the
reference opened the harness's own `w/o.tif`, and `runMacroFile` handed a TIFF's bytes to the
interpreter for 2,360 ms and 2,379 ms.

**This ticket's own two cells are what prove it, and they are a matched pair.**

| cell | constructor | outcome |
| --- | --- | --- |
| `command-effects.tsv:375` `Install...` | 3-arg, `MacroInstaller.java:387` | `THREW java.lang.RuntimeException: Macro canceled` |
| `command-effects.tsv:376` `Run...` | 2-arg, `Macro_Runner.java:34` | `OK`, `after=-` on both specimens |

Had both dialogs been cancelled, both cells would read `THREW`. `OpenDialog.open:185` calls
`Macro.abort()`; on a thread whose name does not end `Macro$` that only sets the static flag
(`Macro.java:71-77`); and `IJ.run` ends with `testAbort()` → `IJ.abort()` →
`throw new RuntimeException("Macro canceled")` whenever an `ImageJ` instance is up and no
interpreter is driving (`IJ.java:428-431`, `:2477-2480`). One threw and one did not, so exactly
one of the two reached a dialog, and the source says which.

### The pair reaches a second instrument, and there it is a record

`tests/test_gel_analyzer.py`'s census of *built rows with an unanswerable key in their cell*
goes 36 → 37, and the arriving row is `Install...` — **the shortest cell that list has ever
held**: `("threw",)`, one key, where the previous record was `Find Commands...`' single
`("wins",)` and the list's dominant shape carries three.

It is blind for a **fourth** reason, and the fourth one is the sweep's *dismisser* rather than
its suppression. #393's two rows were the macro fork's reference arm feeding a parser a field
ij1 ships empty; this one never reaches a parser. A real `java.awt.FileDialog` went on screen
because the three-argument constructor had no `path=` to take, the dismisser cancelled it, and
`IJ.run`'s `testAbort` turned the abort into a throw on the way out. So the whole cell is an
artefact of the instrument having to answer a question only a person can — *which file?* — and
the row's own work is ungraded by any cell, which is why `tests/test_macros_rows.py` grades
`Install...` end to end against a `tmp_path` macro file instead.

### It generalises, and correcting it is somebody else's ticket

Over the 15 distinct `new OpenDialog(` sites `macro-fork.tsv` records, the arity splits

| constructor | sites | the family's ruling is |
| --- | --- | --- |
| two-argument (`OpenDialog.java:36-62`) | **13** | wrong — `:41` reads `path=` |
| three-argument (`OpenDialog.java:66-81`) | **2** | right — `Compiler.java:219`, `MacroInstaller.java:387` |

`tests/test_macros_rows.py` derives that split from the tsv and the pinned tree rather than
quoting it, so the figures cannot rot in place.

**Not corrected here.** `macro_fork.FAMILIES`' `reference_arm` is a per-family constant, so
telling the truth about it means splitting one family into two and re-deriving every row that
carries it — including `Image ▸ Lookup Tables`' fourteen, which `LutLoader.java:58` and `:313`
reach. That is a tool ticket and this is a three-row one. What this ticket does is write the
disagreement down with an oracle under it.

### What the row itself refuses

`Macro_Runner.run` is entered at the empty string, opens the dialog, resolves the path and
hands the text to `runMacro:162`'s `new Interpreter()`. The first three of those four are
built: `ij1/open_dialog.py` since #43, and `macro_runner.resolve_path` in this ticket — ij1's
`:74-128` ladder, which probes the macros directory, then `.txt`, then `.ijm`, then the bare
path again, then all three under `user.dir`. It is returned as a value rather than acted on
(`frame_commands.reset_list`'s seam) because it is the one part of the class that can be
asserted with no interpreter and no file chooser.

Two readings fell out of transcribing it:

* **`f==null` at `:125` is dead in both directions.** `f` is `new File(...)` at `:82` and
  reassigned at every rung, and `new File` cannot return null. Named rather than written out,
  `CONTEXT.md`'s twelfth caution.
* **ij1 reports the *last candidate*, not the name it was given.** `:126`'s
  `IJ.error("RunMacro", "Macro or script not found:\n \n"+path)` quotes `path`, which by then
  is the macros-directory join — so a user who typed `Foo` is told `…/macros/Foo` is missing
  and a user whose `user.dir` probe was the last to fail is told about the macros directory
  anyway. That distinction is only visible if the ladder returns a candidate rather than a
  boolean, which is why it does.

**The thread rename at `:24-31` is not transcribed**, and the ruling is not this ticket's:
`ij1/macro.py:33-39` declared in #32 that PyFiji names a command thread after its command, so
no thread here can satisfy either of `Macro.getOptions`' or `Macro.abort`'s name tests, and
transcribing the gate *"would make the whole mechanism dead code with a comment claiming
otherwise"*. `THREAD_SUFFIX` and `SCRIPT_THREAD_SUFFIX` are declared as the data they are.

## 4. `Install...` — what a row costs when its class is already transcribed

`run` is seven statements (`:52-68`) and reaches three things PyFiji has: `show_dialog`,
`open_file` and `install`. Its committed cell is `THREW java.lang.RuntimeException: Macro
canceled` with **no log term**, which §3 reads as the three-argument constructor's dialog being
cancelled by the dismisser and `IJ.run`'s `testAbort` throwing on the way out.

Four things the transcription had to decide:

1. **`Interpreter.getAdditionalFunctions` (`:59`) is always null here, and that is a proof
   rather than a guess.** Its one writer in the whole of `ij/` is
   `MacroInstaller.installLibrary:269`, which this module has recorded as absent since #65 — so
   the concatenation at `:60-65` cannot be entered by any PyFiji path.
2. **`openingStartupMacrosInEditor` (`:56`) is not carried**, and it is dead for this row twice
   over: its one reader is `install:112`'s `AutoRun` guard, PyFiji's `install` does not run an
   `AutoRun` macro at all, and there is no editor for the field to be about.
3. ~~**The bad-extension arm refuses in place rather than in `MENU_GAPS`.**~~ **It is
   transcribed as of [#509](https://github.com/aseeber/PyFiji/issues/509)**, and the clause
   that put it here is the one that landed it: *"a `MENU_GAPS` entry would price the whole row
   at a dialog it needs only when somebody picks the wrong file"* — so when the mechanism was
   paid there was no declaration to move. `showDialog:391-393` is `IJ.showMessage("Macro
   Installer", …)` on a file whose name ends in neither `.txt` nor `.ijm`, and what was wrong
   was the sentence beside it: `ij.py`'s standing ruling is about `ij.gui.MessageDialog`, and
   `IJ.showMessage` has an `ij==null` arm that class cannot have (`IJ.java:816-817`). The
   `IJ.error` half stands and is why the arm could not simply be redirected.
4. **`:390`'s `getDirectory()` is read below `:388`'s `getFileName()` and the order is
   load-bearing** — `OpenDialog.getDirectory` writes the static `lastDir` on *every* call
   including one that returns null, where `getFileName` writes `lastName` only on success
   (`ij1/open_dialog.py:408-436`). ij1 returns before the directory read on a cancel, so a
   cancelled install does not move the application's idea of where the user is.

### The row's exposure, and it is a mistake rather than a specimen

`silent_arms.ROW_EXPOSURE` goes 102 → 103 and the one row is this one. Every item under the
module's new marker is on the row's own path and none of them is reachable from
`install_startup_macro_set`, which is why the marker arrives with the row rather than with the
class: the modal message box above, a second one at `install:188-190` for a keyboard shortcut
already in use, the toolbar block at `:166-183`, the status line at `:207-209`, the
anonymous-name fallback at `:191-206`, and the `instance` static at `:184-187`.

> **[#509](https://github.com/aseeber/PyFiji/issues/509) took the first of those six and
> found the second was never about the box.** `showDialog:392` is transcribed. `install:188-190`
> is still a named absence and the reason is different from the one it was filed under: the
> notice is guarded on `shortcutsInUse != null`, and `shortcutsInUse` is a string
> `:373-380` accumulates when a shortcut loses to an existing entry — which
> `macro_installer.py` **returns** on without collecting. So that arm is absent because
> nothing here builds its argument, not because nothing here can show it, and the two sites
> had been filed under one cause for eight tickets because they shared a call.

The last of those is the one worth reading. ij1 keeps the macro names on the *installer object*
and `IJ.runPlugIn` builds a fresh one per click, so installing a second file replaces the set
`isMacroCommand` answers from — and, when the new file declares nothing, deliberately does not,
because `:184` is guarded on `nMacros>0`. PyFiji merged the object's list and the static into
one module-level list (`menus.macro_names`) long before this row existed, so a second
`Install...` **appends** where ij1 replaces. Named rather than repaired: the statement that
decides it lives in `install`'s body, and PyFiji has no second structure for it to write.

#316's `Color Threshold...` is the nearest thing this pin has counted to a user — every RGB
image walks into it first try. This one is nearer in one way and further in another: a click
reaches it by choosing, from a chooser this row opened *for macro files*, a file that is not
one. No image can select it and no specimen can be blamed. One pin, and it still cannot say
which.

The ticket's three modules also add **eight** block-marker sites, which forces
`silent_arms.POPULATION_FLOOR` 250 → 300 for the fifth time in that bound's history. It is a
corpus bound and not a defect count, and the derivation says so sharply here: take the eight
away and the marker population is 249, **one short** of the old floor — so the corpus had been
a single item from forcing this bound before the ticket that forced it arrived, and not one of
the eight is a finding.

## 5. Two stale citations, one of them paid off a ratchet and one of them invisible to every ratchet there is

`ij1/macro_installer.is_macro_command` opened with

> `MacroInstaller.runMacroCommand`'s lookup, `MacroInstaller.java:505-517`, without the run.

Both halves were wrong and they were wrong independently.

* **The span.** `runMacroCommand` is `:466-479`; `:505-518` is `runMacro`'s two overloads.
  `range_citations.CITATION_DEBT` has measured that since
  [#235](https://github.com/aseeber/PyFiji/issues/235) — *"39 lines from the cited start"* —
  over one site, and this ticket found a second in `ij1/executer.py:479` when the entry was
  removed. Both are corrected and the entry is gone: the **first** of that table's entries to
  be paid, 29 → 28.

  That table's own prose said *"one of the thirty is not a wrong citation"* and the table held
  29, which is a running total in prose going stale exactly the way `CLAUDE.md`'s tool-count
  sentence has. The word is gone rather than corrected — the count belongs to `len()`, and the
  entry count and the site count were never the same number anyway.
* **The method.** ij1 declares the lookup-without-the-run itself, three lines below
  `runMacroCommand`, as `isMacroCommand` (`:482-492`) — which is the name the PyFiji function
  already had. So the transcription was right, its citation pointed at the wrong lines, and its
  *sentence* described reinventing a method ij1 ships.

**No oracle in this repo could see the second half**, and that is the reading worth keeping.
`range_citations`' `METHOD` clause asks whether a range points into the method written beside
it; it can say *this span is wrong* and has nothing to say about *a better method is one screen
away*. `line_citations` is silent because these citations carry no value. A debt entry is a
measurement of a disagreement, not a diagnosis of it — which is why paying one is a reading and
not a renumber.

A third citation in the same docstring, `instance` at `:29`, was 14 lines off (`:43`) — a
different slip from the same file, so this module was not transcribed against one wrong
listing.

## 6. Two doors onto one macro file, two charsets, and PyFiji had copied the wrong one

`Macro_Runner.runMacroFile:135` reads a macro with
`new String(buffer, 0, size, "ISO8859_1")` — an explicit charset. `MacroInstaller.open:404`
reads the same kind of file through `new BufferedReader(new FileReader(path))`, and
`FileReader` takes no charset argument: it decodes with the JVM's default, which on the target
install — Java `1.8.0_322` on Windows, `docs/wayfinder/command-effects-env.tsv:3` — is the
machine's ANSI code page and not ISO-8859-1. The two disagree on 0x80–0x9F, which is where the
smart quotes and the em dash a macro file's comments carry actually live.

`menus.install_startup_macro_set` read its file as `latin-1` and cited `MacroInstaller:246`
for it. `:246` is `installFile`'s call to `open`, and `open` specifies nothing — so the charset
had been lifted from the *other* door. The citation is corrected in place and
`macro_installer.open_file` carries the whole note.

**PyFiji still reads `latin-1` at both doors, deliberately.** A decoder chosen by the desktop's
locale would make a transcription's answer a property of whoever ran it, which is the one thing
it may not be. The two agree on ASCII, nothing in this repo measures them anywhere else — no
committed cell has a non-ASCII macro file in it — and the divergence is declared rather than
hidden, which is `CONTEXT.md`'s rule.

## 7. Work left

* **`macro_fork`'s `open-dialog` family is one family where it should be two** (§3). 13 of its
  15 sites take a constructor whose `path=` fallback the family's ruling says does not exist.
  Correcting it re-derives `reference_arm` for every row carrying the family, `LutLoader`'s
  fourteen included, and wants its own ticket.
* **`ij.plugin.MacroRunner`** — a different class one underscore from `Macro_Runner`, the
  `Thread` that `MacroInstaller.actionPerformed` starts. Named in
  `macro_installer.popup_action_performed` and still unread; it arrives with the interpreter.
* **`install`'s anonymous-name fallback is one argument away** (§4). `show_dialog` now carries
  the file name ij1 passes it; what the arm also wants is `toolCount`, which `install`'s loop
  discards.
* **`Menus.nMacros` and `Plugins ▸ Macros`' row count still disagree and neither is wrong**
  (`install`'s docstring, #65). Nothing in this ticket touched that; the row it built is the
  one that would make a *second* disagreement observable, because `reset_menu` trims and the
  global name list does not.
* **`src/pyfiji/ij1/__init__.py`'s prose census names fewer than half the package.** Derived
  with the one-liner `docs/wayfinder/import-rows.md:288-290` records, it answered **154
  modules, 92 unnamed** on the commit that landed this ticket, both of this ticket's new files
  among the 92. [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line
  per ticket hides the lapse rather than fixing it; the number is the only thing that moves.

## 8. `Run...` runs, and the ticket that freed it was about a LUT

[#586](https://github.com/aseeber/PyFiji/issues/586). This row refused on
`ij.macro.Interpreter` from #70, §3 of this file read its whole path as *built except the
last statement*, and the statement was `new Interpreter()`. #578 built the interpreter and
that ticket's own re-read did not come back here — so between that commit and #586 **this
row's refusal named a class the tree had**, and nothing in the repository could notice.
`claim_audit` resolves which class a sentence names and never whether it is still missing,
`command_survey` reads the gap table rather than the sentence, and this row's cell is `-` on
both specimens, so even a drive would have come back clean.

What #586 added was the two methods between the dialog and the engine —
`Macro_Runner.runMacroFile:70-158`, whose first fork is the `ij.jar:` prefix, and
`runMacro:161-177`, whose `catch` is the whole error contract (a `RuntimeException` carrying
`Macro canceled` returns the string `"[aborted]"` and reports nothing). Its landing row was
`Image ▸ Color ▸ Invert LUTs`, three submenus away, which stops at the same statement.

**So the price §1 put on this row was right and unusable.** That section said the middling
class of the three *"costs the whole macro language"*, and it did; what it could not say is
who would pay, because a mechanism is paid once and every other row behind it is then a
re-read rather than a build. A queue ranked by labels per mechanism cannot express that, and
neither can a ticket that budgets for one row.

The dialog argument in §3 is unchanged and is now load-bearing in the other direction. The
old body refused **before** the chooser, and said so in as many words: showing a chooser and
then raising *"is a row that has taken something from the user and given nothing back"*.
That is still the rule. What changed is that there is now something to give back.

Three of the four arms of `run` are still refusals, each by its own name: a `JAR:` prefix
(`runMacroFromJar`, which wants a plugins folder), a `Tool.ijm` suffix
(`MacroInstaller.installTool`, a mechanism the queue already declares) and a `.js`/`.bsh`/
`.py` extension (the script engines, which ADR 0020 is about). So this class stopped being a
whole-body refusal and became a transcription that refuses on three branches — which is why
`port_barrier`'s two pins moved in **opposite** directions on the landing.
