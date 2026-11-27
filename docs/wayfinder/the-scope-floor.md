# The scope floor, and the one row that has no faithful form

[#151](https://github.com/aseeber/PyFiji/issues/151)'s findings. The ticket asked for a fourth
refusal class for two named rows and for a floor under the backlog. It got the class and the
floor — for a **different** row and by a derived predicate — because every load-bearing claim in
its body turned out to be wrong or stale. The measurements are here; the ruling is
[ADR 0018](../adr/0018-refusal-classes.md)'s #151 addendum.

Read this before quoting a row as unbuildable, and before adding an entry to
`executer.NO_FAITHFUL_FORM`.

## 1. Three arms, and the ticket named the two that are buildable

`ij.plugin.Compiler.run` (`Compiler.java:31-41`) dispatches on the argument, and **only the third
arm reaches `javax.tools`**:

| row | arm | what it needs | verdict |
|---|---|---|---|
| `Edit ▸ Options ▸ Compiler...` | `arg=="options"` → `showDialog()` (`:268-282`) | a `GenericDialog`, `addNumericField`, `addCheckbox`, `addHelp`, `addMessage`; then `validateTarget()` (`:285-292`), which clamps to `6..IJ.javaVersion()` and writes one preference key | an ordinary **invariant-tier build**. Its cell is already committed and its whole observable is that one key: `prefs=96:03b579ff>97:14cc5f37(+.javac.target=8)`, identical on both specimens |
| `Plugins ▸ Macros ▸ Edit...` | `arg=="edit"` → `edit()` (`:43-48`) | an `OpenDialog` — **built**, `ij1/open_dialog.py` and `ui/open_dialog.py` — then `IJ.runPlugIn("ij.plugin.frame.Editor")` | **`NotBuilt` today and correctly so**, waiting on the Script Editor. `MECHANISM_GAPS`' own rule is why the answer does not move yet: a label lands there *when its own arm is built and a mechanism is the only thing left*, and this arm is not transcribed — there is no `ij1/compiler.py`. So *"ij1 answers this row with `ij.plugin.Compiler("edit")`"* is true of it, and whoever builds the arm re-points it |
| `Plugins ▸ Compile and Run...` | else → `compileAndRun` (`:50-72`) | `javax.tools` | **not one of the 436.** On the team's install this row is retargeted to `sc.fiji.compat.Compile_and_Run` (`origin=fiji-2.14.0.jar`), so it has no row in `command-effects.tsv` at all — it is the scope floor, §4 |

So the ticket's population was two rows and the right answer for both is *build it* or *name a
mechanism*. **Neither is ruled.**

## 2. The row that cannot be built was in no ticket

Bounding *"no faithful form"* by scanning ij1 rather than by trusting a list. Two greps over the
whole of `ij/`:

* `javax.tools|javax.script|ScriptEngine|java.awt.print|PrinterJob` → **three** classes:
  `Compiler`, `JavaScriptEvaluator`, `filter/Printer`.
* `ij/plugin/` for `System.exit|halt|.exec(` → **three** more: `BrowserLauncher`,
  `ImageJ_Updater`, `SimpleCommands`.

Tracing each to its menu rows leaves exactly one row that is ij1's, reached on the **click** arm,
and impossible rather than merely awkward:

**`Help ▸ Update ImageJ...` = `ij.plugin.ImageJ_Updater("")`.** It locates the running jar
through `getClass().getResource("/ij/IJ.class")` (`ImageJ_Updater.java:23`), reads
`jars/list.txt` off `wsr.imagej.net`, and then calls `Prefs.savePreferences()` and
`saveJar(file, jar)` over that file (`:77-78`). PyFiji has no `ij.jar`, and the whole project *is*
the transcription that would replace it, so there is nothing for a faithful form of this row to
overwrite.

The six candidates that are **not** ruled, and why — this is the part a future ticket needs:

* **`JavaScriptEvaluator` backs no menu row.** It is the macro language's `eval`. A class-shaped
  scan finds it; a row-shaped one does not.
* **`filter/Printer` (`File ▸ Print...`) is buildable.** `QPrinter` exists. It is one of
  ADR 0014's four rows that are irreducible *for the instrument*, which is a different notion
  entirely — see §5.
* **`BrowserLauncher`'s five rows need a mechanism, not a ruling**, and part of it is already
  built: `ui/generic_dialog._help_clicked` calls `QDesktopServices.openUrl(QUrl(url))`. **Four of
  the five run as of [#158](https://github.com/aseeber/PyFiji/issues/158)**, and that stand-in is
  gone with them — the Help button now calls the class ij1 calls. The fifth row is a jar's and
  needs a registry rule ([#181](https://github.com/aseeber/PyFiji/issues/181)), not a mechanism.
* **`SimpleCommands`' `.exec(` arms** are the seven `showdir*` rows — a detached-process launcher,
  which is [#158](https://github.com/aseeber/PyFiji/issues/158)'s mechanism. **And the scan is
  right about the class and wrong about the row**: that `.exec(` is `SimpleCommands.java:249`,
  inside `if (IJ.isLinux())`, so these seven leave through `Desktop.open` and spawn nothing here.
  A class-shaped scan finds the door the class *contains*; which door a row *takes* is an arm
  ruling. `docs/wayfinder/two-doors.md` §2.
* **`Help ▸ Refresh Menus` is `ImageJ_Updater` at `arg="menus"`** → `Menus.updateImageJMenus()`,
  touching no jar. **Buildable, and the reason the ruling is per row.**
* **The fuzzy boundary, named rather than ruled**: `ij.plugin.JavaProperties`
  (`Help ▸ ImageJ Properties`) and `ij.plugin.ThreadLister` (`Threads`) print JVM state. Python
  has an analogue with different values, so that is a **fidelity** question — how faithful must a
  printed property list be — not an impossibility. Whoever takes those rows decides it; they are
  not `NoFaithfulForm`'s.

  > **Taken and ruled by [#321](https://github.com/aseeber/PyFiji/issues/321), and two things
  > in this bullet are wrong.** The row is `Plugins ▸ Utilities ▸ ImageJ Properties` — there is
  > no `Help` row of that name; `IJ_Props.txt` `utilities12` is the only entry naming the class
  > and `command-inventory.tsv:754` has it at one path. And **neither row reaches the fidelity
  > question**: `JavaProperties` stops on its *first* statement, `show("java.version")`, which
  > asks `System.getProperty` — the absence `IJ.getDirectory`'s `home`, `cwd` and `temp` arms
  > are already declared for in this very document's `_UNBUILT_ARMS` — and `ThreadLister` stops
  > at its `TextWindow`. Both are ordinary mechanism refusals on mechanisms already declared,
  > and this bullet's *"an analogue with different values"* does not describe the harder half:
  > `Thread.getPriority` and `java.lang.ThreadGroup` have no Python counterpart **at all**.
  > The ruling made anyway, because the next reader asks: *a JVM fact is a divergence and an
  > unbuilt PyFiji arm is a gap, and a row is filed under the gap* — which is
  > `imagej.version()`'s decision (#15) rather than new vocabulary.
  > `docs/wayfinder/utilities-rows.md` §2.

  > **And the fidelity question is answered as of
  > [#648](https://github.com/aseeber/PyFiji/issues/648)**, which writes
  > [#646](https://github.com/aseeber/PyFiji/issues/646)'s **R1** into
  > [ADR 0018](../adr/0018-refusal-classes.md): a row whose content is a fact about the
  > running JVM **runs** and reports the same kind of fact about the running PyFiji process;
  > a key meaning the same fact on both runtimes keeps ij1's name; a runtime-identity fact
  > takes the Python analogue under a Python name; a fact with no analogue is dropped. So
  > *"how faithful must a printed property list be"* has a ruling, and this bullet's own
  > verdict — **not `NoFaithfulForm`'s** — is what it confirms. `JavaProperties` runs
  > (`utilities-rows.md` §8, eighteen keys classified 11 kept / 4 renamed / 3 dropped);
  > `ThreadLister` is [#652](https://github.com/aseeber/PyFiji/issues/652) under the same
  > ruling.
  >
  > The bullet above says neither row *reached* the question, and that stayed true until the
  > ruling arrived: what unblocked `JavaProperties` was not a mechanism but permission to
  > rename four keys and drop three, and the refusal in front of it turns out to have been
  > about the four characters `Java` in `doFullDump`'s heading (`JavaProperties.java:183`).
  > **A fidelity question named and left open for 327 tickets was, in the end, the only thing
  > holding the row** — which is the opposite of what measuring it twice had suggested.

  > **And `ThreadLister` ran at [#652](https://github.com/aseeber/PyFiji/issues/652) under the
  > same ruling, which closes this bullet.** Both rows this bullet named are built, both under
  > R1, and the second one is the ruling's **drop** clause rather than its rename clause —
  > ADR 0018's #648 addendum names `Thread.getPriority` and the `ThreadGroup` tree in as many
  > words, which are the two absences the #321 note above says this bullet failed to describe.
  > So the harder half the note identified is the half R1 was written against, and it is
  > dropped from the output rather than refused: `thread_lister.KEPT` and `DROPPED` are the
  > table, **3 kept / 0 renamed / 4 dropped**, graded from both ends.
  > `docs/wayfinder/utilities-rows.md` §9.
  >
  > **The empty middle class is the reading this bullet could not have had.** R1's rename
  > clause exists for facts the runtime states about *itself*, and `ThreadLister` states none
  > — a thread's name, daemon flag and liveness are the same fact in both runtimes. So *"an
  > analogue with different values"*, which the #321 note calls an inadequate description of
  > this row, turns out to be an inadequate description in the other direction too: three of
  > the four fields have an analogue with the **same** value, and only the fourth has none.
  > What the bullet called a fidelity question was two questions, and the two rows it named
  > answer one each.

## 3. Why the class needed a name and could not have a derived one

The three existing refusals are decided by a property something can be asked at run time, which
is ADR 0018 §2's rule: *"`NotIj1` … is called `NotIj1` because that is a property of the target
PyFiji can check at run time"*. **Nothing PyFiji can check separates this row from the other
435.** *"PyFiji is not a JVM"* is true of all 436.

So membership is authored — the shape [#148](https://github.com/aseeber/PyFiji/issues/148) chose
for `kind` — and an authored set grows by accident. That is why `NO_FAITHFUL_FORM` is the one
refusal population `command_survey --check` asserts, in **both** directions: a row reaching the
class with no ruling is a row ruled by code, and a ruling classifying no row is a ruling about
nothing.

`NotIj1` was the near miss worth recording: its *promise* — stop waiting — is already exactly
right for this row, and only its **name** is false, because `ImageJ_Updater` is ij1's own class.
Widening it would have made the name assert something untrue about the target, which is precisely
what §2 chose the name to avoid.

## 4. The floor is `kind_of`'s answer, and it was already in the tool

Two rows sat in `--pane backlog` that map #140 had already delegated to the plugin arm:

| row | `IJ_Props.txt` | the install's table | `kind_of` |
|---|---|---|---|
| `Plugins ▸ Compile and Run...` | `ij.plugin.Compiler` | `sc.fiji.compat.Compile_and_Run` | `Fiji plugin class` |
| `Edit ▸ Options ▸ Memory & Threads...` | `ij.plugin.Memory` | `sc.fiji.compat.Memory` | `Fiji plugin class` |

`pane_origin` has answered *"is there ij1 source behind this row"* since #72 and has counted both
as Fiji's the whole time. `backlog_rows` never asked it — it asked PyFiji's **registry** what a
click reaches. One number in one tool contradicting another.

**The predicate is asked only of a row the inventory has**, and that distinction is three live
rows: the `<roipopup>` rows join on label, a popup item's label is not its command's, so
`inventory.get` returns `None` for all three. That is
[#165](https://github.com/aseeber/PyFiji/issues/165)'s defect, not a scope ruling — a floor
spelled *"keep only what the inventory calls ij1's"* would swallow them silently.

### The backlog is no longer a strict slice of the partition

Worth stating rather than hiding. At the vendored floor the `BACKLOG` buckets hold **362** rows
and the backlog is **360**. The partition asks PyFiji's *own* tree, where at the bare floor these
two rows are ij1's `Compiler` and `Memory`; the inventory asks the running Fiji, which answers
both from `sc.fiji.compat`. **That disagreement is the finding**, so `tests/test_menus.py`
asserts the difference as a *set* — a difference of two would also be produced by `BACKLOG` and
`PARTITION` drifting apart on any other pair of rows.

`NotIj1` stays in `BACKLOG`; the floor keeps its rows out. Two axes, kept apart: the tuple says
which *classifications* count as unbuilt work, the floor says which *rows* are this map's at all.

## 5. Irreducible for the instrument is not the same as unbuildable

The overlap is one row and the distinction is easy to lose. ADR 0014:185-225 names four rows the
effect reference cannot drive — `Quit`, `Update ImageJ...`, `Print...`, `Reset... `. Only
`Update ImageJ...` is also unbuildable; `Print...` has `QPrinter` and `Reset... ` is
[#148](https://github.com/aseeber/PyFiji/issues/148)'s 263-row click arm.

That the instrument declined this row **independently** is corroboration rather than the
argument: `command-effects.tsv` marks it `NOT RUN` — *"excluded: rewrites IJ_Prefs.txt, overwrites
the running ij-1.54p.jar, then System.exit(0)"*. So the row has two unrelated reasons it can never
be evidenced, and either one alone would have been enough to notice it.

## 6. The registry followed the clock, not the table

**The finding that made the floor assertable**, and it corrected a third row nobody had looked at.

`MenuRefresher.overrideCommands` writes `menus.get_commands()` for its two retargets, and
`tests/test_fiji_hooks.py` has asserted that since #76. PyFiji's registry never heard, because:

* the vendored props table is **not empty at import** — it holds ij1's own **416** entries, so all
  416 are refused by `register_menu_rows` before `ui/main_window._build_menus` runs any mechanism;
* the guard was `label in COMMANDS` alone, which asks *"has anything registered this label"* and
  cannot notice that the entry it read has since **changed**.

Measured with `--ijpath C:/Utility/Fiji.app`, both rows answered `NotBuilt` naming
`ij.plugin.Compiler` and `ij.plugin.Memory` — promising a ticket for two rows this project had
delegated away. `_build_menus`' own comment says the registration is needed because *"the command
table was empty at import"*; that is true of what an **install** adds and false of ij1's 416.

`executer.REFUSED_FROM` records the entry each refusal was read from, keyed only by the labels
*that loop* refused — so a built row is absent and still untouchable, and the guard becomes
`label in COMMANDS and REFUSED_FROM.get(label, entry) == entry`. It is restored beside
`COMMANDS` by `conftest._fresh_menu_bar`, because the two are one piece of process-wide state.

**Three entries change, not two:**

| row | entry at import | entry after the mechanisms | before | after |
|---|---|---|---|---|
| `Plugins ▸ Compile and Run...` | `ij.plugin.Compiler` | `sc.fiji.compat.Compile_and_Run` | `NotBuilt`, ij1's class | `NotIj1` |
| `Edit ▸ Options ▸ Memory & Threads...` | `ij.plugin.Memory` | `sc.fiji.compat.Memory` | `NotBuilt`, ij1's class | `NotIj1` |
| `Plugins ▸ wrmtrck ▸ Stack Deflicker` | `wrmtrck.Stack_Deflicker` | `script:wrmtrck/Stack_Deflicker.java` | `NotIj1`, a loose class | `NeedsMechanism`, Java compiler |

The third is ij1's `installUserPlugin` reading a loose file, then Fiji's script service claiming
the `.java` source — and the **inventory agrees with the new answer**: `Stack Deflicker` has
`entry=script:wrmtrck/Stack_Deflicker.java`, `generator=scijava`, `origin=NO_CLASS`. PyFiji had
been naming a class the running Fiji does not use for that row. Its sibling `wrMTrck ` — the row
ADR 0018's #76 addendum is about — really is `wrmtrck.wrMTrck_` (`ij1-source`, `NOT_LOADED`) and
is unchanged.

**That is the argument for fixing the guard rather than the two `put`s.** A two-row patch would
have left the third row wrong, and nothing in the repo was looking at it.

Both `NotIj1` sentences name the target **alone**: `overrideCommands` is a bare `put`, so
`Menus.getJarFileForMenuEntry` returns null — the `jar is None` shape ADR 0018 §4 anticipated for
the 49 SciJava names.

## 7. The arithmetic, and where to read it live

Do not quote these; read them off `tools/command_survey.py`. They are here so the *moves* are
attributable.

| reading | before #151 | after |
|---|---|---|
| backlog rows (vendored floor) | 363 | **360** |
| backlog groups | 76 | **73** |
| ticket queue | 104 | **101** (76 class, 25 submenu×tier) |
| partition buckets | 10 | **11** |
| `NotBuilt` (vendored floor) | 331 | **330** |

**Each of the three groups that vanished held exactly one of the three removed rows** —
`Edit > Options @ (no reference row)`, `Plugins @ (no reference row)`, `Help @ (not measured)`.
That is why the group count moved by three, the largest move it has made: #147 took 24 rows out
and moved it by **zero**.

**The ticket queue lost a class ticket as well as two submenu ones**: `ij.plugin.Compiler` stops
earning one, because only one of its rows is still the map's. And #142's own comparison test moved
further for the *rival* unit (94 → 90) than for the chosen one (76 → 73), because two of the three
rows belong to classes that span — so removing a row can both delete a key and stop a class
spanning. The axis the decision turned on, residual shared-class pairs, did not move at all: the
chosen rule is still 0 and the rivals are still 122 and 21.

## 8. The mutation pass: 20 mutants, 20 killed, and one of them only by the full suite

Twenty substitutions over the new code — the ruling's sentence, `REFUSALS`, the population table,
the branch's place in the loop, the guard's three degrees of freedom, `report_shortfall`'s second
pair of sentences, the partition and backlog tuples, the floor's three, the ratchet's two
directions, and the fixture's pairing.

**One mutant was a real gap when the pass started.** Deleting `report_shortfall`'s
`NoFaithfulForm` branch left every other assertion green, so a ruled row could have been told
*"Not built yet"* in the status bar with nothing noticing — the promise being the entire reason the
class exists rather than `NotBuilt`. `test_the_two_sentences_a_user_reads_make_this_classs_promise_and_not_the_others`
exists because of that mutant, with a control that pins `Refresh Menus` to the *other* sentence:
without the control, a `report_shortfall` that said *"No faithful form"* about everything would
pass.

**One is killed only by the whole suite**, and that is worth stating rather than fixing.
Deleting `conftest`'s `REFUSED_FROM` restore survives every relevant module run together as a
subset and fails in the full run, because the leak needs a module that builds a window against an
install to go first. Same shape as #71's and #74's three resets, and the same lesson: a
process-wide record's coverage is a **suite-order** property, so the fast gate cannot own it.

## 9. Two corrections made in passing

* **A stale count in a sentence written to prevent stale counts.**
  `test_both_clauses_of_the_ticket_rule_are_load_bearing` said the gap between the two ticket
  answers was *29* through two tickets. It is **31** and always was: 106/75, 104/73, 101/70.
* **`tools/import_survey.py --check` is red on `main`, and not because of this work** — verified
  by running it against `git archive HEAD src`, which gives byte-identical output. `pane_menu`
  hand-rolls the built/refused split as `COMMANDS[label][0] is not NotBuilt`, so #147's two
  `SimpleCommands` rows (`Results... `, `Table... `) count as **built** while they refuse, and
  `URL...` — genuinely built — was never added to the expectation. That is
  [#141](https://github.com/aseeber/PyFiji/issues/141)'s finding recurring in a second tool:
  `command_survey.is_built` is the predicate that answers this, and this tool does not call it.
  Filed separately, and **resolved by [#168](https://github.com/aseeber/PyFiji/issues/168),
  which found this diagnosis right about two of the three mismatches and wrong about the
  third**: `row count` compared PyFiji's live menu against Fiji's 53 rows and had been red
  since **#68**, three weeks earlier, when `add_menu_bar` began building the vendored floor
  instead of reading a hand-listed table of all 53. Two failures, two causes, and the older
  one had been red long enough to read as normal. `CONTEXT.md`'s hundred-and-fourteenth
  caution.
