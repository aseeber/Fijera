---
status: accepted
date: 2026-07-30
deciders: aseeber
supersedes:
superseded-by:
---

# 18. Three refusal classes, keyed off the row's target rather than off what generated it

## Context

[Decide what a click says on a row PyFiji will never
build](https://github.com/aseeber/PyFiji/issues/67) asked how many honest answers a
click has on a row PyFiji does not run, and drew five row kinds off
[#65](https://github.com/aseeber/PyFiji/issues/65)'s `generator` column. Every build
ticket on [map #64](https://github.com/aseeber/PyFiji/issues/64) emits these sentences,
so deciding it after the first one would mean rewriting the rest.

`executer` has two refusal classes today. `NotBuilt` names the ij1 class a row would
have reached; `NeedsMechanism` names what **PyFiji** lacks once it has that class. Both
raise `NotTranscribed`, which `Executer.run` re-raises by identity so PyFiji's own
shortfall is never filed as an ij1 exception report.

Three measured facts constrain the answer, and two of them contradict the ticket.

**`generator` is the wrong axis, and the inventory says so in both directions.** It
records where the row's *title* came from, not what its click would reach, and 15 leaves
disagree:

- **6 `jar` rows name `ij.*` classes** — five `ij.plugin.URLOpener` out of
  `Samples_-2.0.3.jar` and one `ij.plugin.BrowserLauncher` — and PyFiji already *runs*
  four of them.
- **7 `ij1-source` rows name third-party classes**: `org.janelia…N5Importer`, three
  TrackMate entry points, `wrmtrck.wrMTrck_`, `fiji.util.Recent_Commands`,
  `sc.fiji.compat.PlugInInstaller`. `ij1-source` is the **residue** generator — what is
  left when nothing else claims a row — so it is the weakest of the seven to key anything
  off, which #65 said when it published the column.
- **2 `props` rows name `sc.fiji.compat.*`** — `Memory & Threads...` and
  `Compile and Run...`, where Fiji overrides ij1's own props value.

Regrouped by the **target** — the command-table entry — the 1065 leaves are:

| rows | target | naming data |
| --- | --- | --- |
| 436 | an `ij.*` class | class + argument |
| 386 | a third-party class | class; a jar on 377, none on 9 |
| 79 | a `Help ▸ Examples` filename, no table entry | the filename |
| 56 | `script:File/…​.ijm` | a path inside the install |
| 49 | `command:org.scijava…` | a name, no class at all |
| 44 | no table entry — 36 LUTs, 4 macros, `Repeat Command`, a checkbox, 2 popup | nothing |
| 15 | `File ▸ Open Recent` | nothing |

**ij1 has two missing-target sentences, not one, and the second is reached by exactly
PyFiji's situation.** #65 found `IJ.error("Unrecognized command: \"" + cmd + "\"")` at
the end of `Executer.runCommand`'s ladder (`Executer.java:179-180`) — a row with *no*
table entry that every rung declined. The other is for a row that has one and whose
class will not load, which is what a missing jar looks like, and `IJ.runPlugIn` splits it
on `className.startsWith("ij.")` (`IJ.java:209`):

- an `ij.*` class → `IJ.log("Plugin or class not found: \"<class>\"\n(<exception>)")`
  (`:219-221`) — the log, not a dialog
- anything else → `runUserPlugIn`, which reports the same string through **`IJ.error`**
  (`:248-252`) — a modal dialog — but only `if (className.contains("_"))`, and otherwise
  **says nothing at all**

Measured against the 386: **336 contain `_` and 50 do not** — all four Bio-Formats
importers (`loci.plugins.LociImporter`), all five `mpicbg.ij.plugin.*`,
`bdv.ij.BigWarpImagePlusPlugIn`, `fiji.ffmpeg.Importer`, `sc.fiji.compat.Memory`. So on
50 rows ij1's own answer to a missing jar is silence.

**A label-keyed refusal table is safe.** 1023 distinct labels across the 1065 leaves, 32
duplicated over 42 rows, and **not one duplicate disagrees on its table entry** — so
`COMMANDS`' existing label key cannot point two rows at different targets. Checked
because the alternative would have forced a path key on the whole registry.

> **This checked the wrong pair, and the conclusion survives anyway — see the #169 addendum.**
> A label has one table entry by construction, because the entry *is*
> `Menus.getCommands().get(label)`. The pair that can disagree is the label and the row's
> **action command**, and 22 of the 32 do.

## Decision

**Three refusal classes, keyed off the command-table entry.** The axis is the *promise
the sentence makes*, not the shape of the row:

| class | rows | the promise |
| --- | --- | --- |
| `NotBuilt` | 436 | ij1 source exists; a later ticket transcribes it |
| `NotIj1` | 435 | a real, named target this project does not build |
| `NeedsMechanism` | 194 | no class to name; a mechanism is owed |

436 + 435 + 194 = 1065, and the partition is the assertion — see 5 below.

### 1. The target decides, not the generator

A refusal reads the entry `Menus` put in the command table and branches on its shape: an
`ij.*` class, any other class, a `command:`/`script:` name, or no entry at all. The
`generator` column stays what #65 built it for — evidence about how the row got on
screen — and is not consulted by a refusal, because on 15 rows it would name the wrong
promise while naming the right class.

### 2. `NotIj1`, and the name is a fact rather than a ruling

The 386 third-party classes and the 49 `command:` names. It is called `NotIj1` because
that is a property of the target PyFiji can check at run time — the namespace is not
`ij.`, or there is no class at all — and [ADR 0008](0008-command-layer.md) makes the
consequence follow without the class asserting it. *Out of scope* would have been the
promise stated directly, but its owner is a map that will close, and the class outlives
the map.

### 3. It cites ij1's sentence and diverges from it deliberately

`IJ.java:219-252` is cited beside PyFiji's own words, and the words are not reused. Two
reasons:

- **`Plugin or class not found` describes an accident.** In ij1 it means a jar is absent
  from an install that should have it, and the reader is meant to go and fix that.
  PyFiji's is a **ruling** — permanent, by this map's own decision — and a sentence that
  sends a reader looking for a jar PyFiji will never load is a refusal naming the wrong
  gap, which `CONTEXT.md` argues is worse than a vague one.
- **The underscore gate would silence 50 rows**, and
  [#15](https://github.com/aseeber/PyFiji/issues/15) and
  [#39](https://github.com/aseeber/PyFiji/issues/39) both refused that shape — a row
  enabled, clickable and completely silent is worse than a row that is not there.

Taking ij1's words *without* the gate was the third option and is also a divergence,
just an unlabelled one. This one is labelled.

### 4. The sentence names the class and the jar's file name

*"PyFiji does not build `ini.trakem2.New_Project`, which Fiji answers this row from
`TrakEM2_-1.3.8.jar`"*. Both come out of the same live `plugins.config` scan
[ADR 0017](0017-menu-row-sources.md) decided on, so the version cannot disagree with the
install — which retires #67's own worry that the jar and version *"may go stale silently
when the updater runs"*. That was true of a vendored snapshot and is not true of a live
read.

**The file name and not the path.** A refusal gets pasted into issues, and after
`--ijpath` the install sits wherever the launch says. The 9 rows with no jar and the 49
SciJava names name the target alone.

### 5. What turns `--check` red: a ratchet, tree-wide

`File ▸ Open Samples`' partition assertion generalises to all 1065 — every leaf is
built, or refuses through one of the three classes, or is silent — and the **silent count
becomes one number in `tools/command_survey.py` that `--check` fails on exceeding**. It
is 155 today; each build ticket lowers it and the Destination is zero.

Asserting zero now would leave `--check` red until every build ticket lands, which is
[ADR 0014](0014-evidence-tiers.md)'s fifteenth caution — an assertion that is red for
known reasons has stopped being a signal. An allow-list of silent labels would rot. A
single falling ceiling makes a new silent row impossible to add without making the
interim red.

### 6. `NeedsMechanism` is unchanged; one premise in its docstring is corrected

It absorbs 194 rows that have **no class at all** — the 36 LUTs, the 15 `Open Recent`
rows, and the 139 whose target is a macro or script file. Its docstring says *"PyFiji is
going to have it and still cannot open the row"*, which described the only rows using it
when [#47](https://github.com/aseeber/PyFiji/issues/47) coined it rather than a condition
the class enforces: what it does is name what **PyFiji** lacks, and `loadLut` and
`openRecent` are mechanisms by ADR 0014's own definition — paid once, beneath a command,
several rows waiting.

This is the `NeedsDecoder` → `NeedsMechanism` conclusion reapplied. That rename happened
because the word had stopped being true; here the word is true and the sentence beside it
is not, so the sentence moves and no vocabulary is added.

## Consequences

**The three sentences are three different reader actions**, which is the test the class
count was chosen against: wait for a ticket, stop waiting, or wait for a mechanism. Five
classes — one per measured row shape — would have given the reader no fourth or fifth
action, and two more tables to keep true.

**The 139 script-backed rows all say the same thing**, and ADR 0017 already committed to
it for four of them: they refuse by naming the missing macro interpreter. `Help ▸
Examples`' filenames, the 56 `script:` paths and `StartupMacros.fiji.ijm`'s four popup
rows are one gap wearing three generators.

**`NotIj1` will answer more rows than `NotBuilt` does not.** 435 against 436 — the tree
is almost exactly half a project PyFiji is porting and half projects it is not, which is
worth knowing before reading the survey's numbers as progress.

> **The 194 mechanism rows have their sentences, as of
> [#70](https://github.com/aseeber/PyFiji/issues/70)**, and the question this section left
> open is answered: they name their **source** rather than sharing one sentence.
> `Executer.runCommand`'s `else` branch is a ladder of four (`Executer.java:154-168`) and
> each rung gets its own gap in `executer.LADDER_GAPS` — a LUT loader, a macro interpreter,
> `IJ.open` for an arbitrary path, a script editor. Three of the four are *"an interpreter or
> an editor"* underneath, so one sentence would have been defensible; what decided it is that
> the rungs are tried **in order** and a reader who clicks a row wants to know which rung
> claimed it.
>
> The rungs are written as **predicates** rather than actions, which is what lets
> `tools/command_survey.py` ask `executer.answers` — the table *or* a rung — instead of
> `label in COMMANDS`. Without that the 137 new rows would each have read as silent and the
> ratchet would have failed at 98.
>
> One shape this ADR's three classes do **not** cover turned up:
> `Help ▸ Examples ▸ Autorun Examples` is answered by neither a command nor a refusal, because
> `ImageJ.itemStateChanged` (`ImageJ.java:346-347`) sets a preference and returns. It is not a
> fourth refusal class — it is a row that is not a command at all, and the survey asks
> `imagej.is_item_state_only` beside `answers` for exactly that one row.

**What this did not decide, and #70 has.** Whether the 194 mechanism rows' *sentences*
name one mechanism each or share one per source was left to the tickets that build them.
[#70](https://github.com/aseeber/PyFiji/issues/70) chose **one per rung** — see the note
above — and [#72](https://github.com/aseeber/PyFiji/issues/72) still owns the popup, which
has
no surface yet either way.


## Addendum, #69: `NotIj1` has rows

[#69](https://github.com/aseeber/PyFiji/issues/69) landed the 383 plugin-jar rows and with
them the third class this ADR named. Three things about it are now measured rather than
predicted:

- **The axis is the entry's namespace, not the generator.** Six of the 383 name an `ij.*`
  class — five `ij.plugin.URLOpener` out of `Samples_-2.0.3.jar` and one
  `ij.plugin.BrowserLauncher` — and PyFiji **runs** four of them. So `executer` branches on
  `not ij1_class.startswith("ij.")` and not on *"a jar installed this row"*, which is §2's
  rule holding under its first real load.
- **The sentence names the class and the jar's file name, never the path.** Both come out of
  the same live `plugins.config` scan through
  `menus.get_jar_file_for_menu_entry` — `Menus.getJarFileForMenuEntry`, the same oracle
  `command-inventory.tsv`'s `jar` column was measured through — so the version in a refusal
  cannot disagree with the install it was read from. The path is excluded because a refusal
  gets pasted into an issue and `--ijpath` can put the install under a home directory.
- **`REFUSALS` gains its third entry now and not earlier**, for the reason §4 gave: while no
  row reached the class, a third entry would have been inert, and inert coverage is ADR 0014's
  fifteenth caution.

§3's divergence stands as written and is now load-bearing for 50 rows: `IJ.runUserPlugIn`
reports a missing class only `if (className.contains("_"))`, and 50 of the 383 have none.

## Addendum, #71: both classes now answer the rows this ADR predicted for them

[#71](https://github.com/aseeber/PyFiji/issues/71) landed the 103 bridge rows, and §"Regrouped
by the target" assigned both shapes before either had a row. Both assignments hold, and three
details are now measured rather than anticipated.

**`NotIj1` names the target alone on all 49, and §4 said it would.** *"the 9 rows with no jar
and the 49 SciJava names name the target alone"* — the branch is live, and the premise under
it is measured: `Menus.getJarFileForMenuEntry` returns null for every one of the 49, because
none came through a `plugins.config`. A message ending *"which Fiji answers this row from
None"* is what the mutation pass checked for.

**`NeedsMechanism` names the language, which is #70's rule applied to seven gaps rather than
four rungs.** The 54 `script:` rows span `.py`, `.bsh`, `.ijm`, `.clj`, `.js`, `.rb` and
`.java`, so *"a macro interpreter"* — this ADR's own §Consequences phrasing, and the right
answer when the shape was four popup rows — would name the wrong gap on 45 of them. `.ijm`
deliberately reuses `LADDER_GAPS["macro"]`'s wording, because one interpreter serves both and
two spellings of one mechanism read as two gaps. The whole relative path goes in the message,
which §4 forbids for a **jar** and permits here for the reason §4 gives: a `script:` entry is
already relative to the install, so it carries no home directory into an issue.

**And §1's rule — the target decides, not the generator — gets its sharpest case.**
`Plugins ▸ wrmtrck ▸ Stack Deflicker` is a row **ij1 generates** (`installUserPlugin`, out of
a loose `.class` file) whose **target is the bridge's** (`script:wrmtrck/Stack_Deflicker.java`,
the sibling source). Keyed off the generator it would be `NotIj1` naming a class; keyed off the
target it is `NeedsMechanism` naming a Java compiler, which is what Fiji would actually do with
it. One row, and it is the one the two axes disagree about most cleanly.

**The ratchet did not move.** 103 rows added, 0 silent — but only after a mutant found that
`ui/main_window`'s menu build installed the rows without registering them, which would have
made all 102 labelled, enabled and silent. §5 argues the ratchet makes a new silent row
impossible to add without noticing; that is true of the *count*, and what caught this was
mutating the **call site**. See `CONTEXT.md`'s forty-second caution.

## Addendum, #81: a non-`ij.` target that runs, and there is still no fourth class

[How PyFiji finds, registers and invokes a `.py` under
`plugins/`](https://github.com/aseeber/PyFiji/issues/81) produced the case §2 could not
have: a target that is **not `ij.`** and **does run**, so *"the namespace is not `ij.`"*
stops implying *stop waiting*. [ADR 0020](0020-python-plugin-contract.md) is the decision
and it costs this ADR less than #81 predicted.

- **§1 survives intact.** The target still decides. What grows is the set of entry shapes:
  a third-party Python plugin's rows carry their own shape, the first one that means
  *runs* rather than *refuses*.
- **No fourth refusal class.** A registered command is not a refusal, and
  `register_menu_rows` registers **only into gaps** (`executer.py:892`) — so the guard
  written to make a second call safe is what keeps every branch here away from a plugin's
  rows. A class with no refusal behind it is the inert coverage §4 and the #69 addendum
  both declined.
- **§2's justification narrows rather than breaks.** The namespace test was always
  evaluated after `label in COMMANDS`; it is now a **residue** rather than a derivation,
  and that guard carries real weight instead of only shielding built ij1 commands.
- **One new sentence is owed and it is not a refusal.** A declared module that will not
  import is an **accident** — ij1's own `Plugin or class not found` situation — so §3's
  reason for diverging from ij1's wording, *"PyFiji's is a ruling — permanent"*, does not
  apply to it. Its home is the plugin arm, not `REFUSALS`.
- **And a near miss worth recording**: `NotIj1` requires `jar is not None`
  (`executer.py:915`), so a plugin row that reached this ladder would fall through to
  `NotBuilt` and say *"ij1 answers this row with …"* — naming ij1 for a row ij1 has never
  heard of. The rows this ADR's three classes answer are unchanged; what ADR 0020 §5 does
  is keep that path unreachable.

## Addendum, #74: §5 is landed, and the partition has eight buckets rather than three

[Close the tree: assert all 1065 rows, in both
directions](https://github.com/aseeber/PyFiji/issues/74) implements §5. Both halves stand and
one number in it does not.

- **The silent ratchet is unchanged and is now one of two.** `SILENT_ROW_RATCHET` is still 1
  and still checked in both directions; `MISSING_ROW_RATCHET` joins it at 7, for the direction
  §5 did not name — *"every row Fiji shows, PyFiji shows"*. The argument for a falling ceiling
  over an assertion of zero applies unchanged to it, and for the same reason: the residue is a
  build ticket's, so zero would be red for known reasons until that ticket lands.
- **The three outcomes are eight**, and the five extra are three later tickets rather than a
  loosening. §5 said *"every leaf is built, or refuses through one of the three classes, or is
  silent"* while the only rows in the tree were props rows and imperative ones. Since then
  [#70](https://github.com/aseeber/PyFiji/issues/70) built `Executer.runCommand`'s ladder, so
  **140 rows answer with no command-table entry at all** and would read as silent against the
  three; the same ticket built the one checkbox `ImageJ.itemStateChanged` answers by itself,
  which is neither a command nor a refusal; and [#72](https://github.com/aseeber/PyFiji/issues/72)
  built the popup, whose 12 rows answer through `MacroInstaller` whatever the table says. The
  ADR's shape holds — *what a click reaches, partitioned* — and what moved is how many ways
  there are for a click to be answered without being a command.
- **The partition is what makes the refusal classes load-bearing rather than descriptive.** It
  is `command_survey.PARTITION` and `classify_row`, and it is an assertion at both tiers: 1059
  rows on the team's install and 519 at the vendored floor, each summing exactly, with `silent`
  as the fallthrough so the total being right says every row reached a branch.
- **And it earned its keep on the first run.** The tier-3 form of it is what a mutation of the
  command table's keying could not survive: stripping a jar row's label before keying takes
  `TurboReg ` out of `pluginsTable`, leaves the row on screen and makes it silent — invisible to
  every row-for-row comparison, because the tree is byte-identical. §5's *"each build ticket
  lowers it"* was written about the count; what the count does in practice is notice a row that
  stopped answering. `docs/wayfinder/tree-closed.md` §6.

## Addendum, #76: the axis was the namespace and the code said the jar

[The seven rows that are neither ij1's nor the bridge's](https://github.com/aseeber/PyFiji/issues/76)
found `executer.register_menu_rows` branching on

    jar = menus.get_jar_file_for_menu_entry(label)
    if jar is not None and not entry.startswith("ij."):

where §3 and `docs/wayfinder/jar-plugins.md` both say the branch is on the **entry's
namespace** and that the jar is only how the sentence names a place. The conjunct was
harmless when #69 wrote it, because a `plugins.config` was then the only way a non-`ij.` class
reached the command table. #76 made it wrong three times over — `IJ1Helper.addCommand`
installs five rows without writing `menuEntry2jarFile`, `MenuRefresher` puts two Fiji classes
in by hand, and one row had been wrong all along: **`Plugins ▸ wrmtrck ▸ wrMTrck `**, out of a
loose `plugins/wrmtrck/wrMTrck_.class`, was refusing as `NotBuilt` and so promising a ticket
that will never come.

The conjunct is gone and the sentence names the jar only when there is one. §2's own words are
what decide it: `NotBuilt` is *"wait for a ticket"* and `NotIj1` is *"stop waiting"*, and
nothing here is going to transcribe `fiji.plugin.trackmate.TrackMateRunner`.

**The partition is 1066 rows and eight buckets on the team's install**, where #74 measured
1059: `57 runs / 366 NotBuilt / 54 NeedsMechanism / 435 NotIj1 / 140 ladder / 1
item-state-only / 12 popup / 1 silent`. Two of the seven new rows changed a *class* rather
than adding one, because `MenuRefresher.overrideCommands` retargets `Compile and Run...` and
`Memory & Threads...` at `sc.fiji.compat` — measured in `command-inventory.tsv` since #65 and
unconnected to a mechanism until now. (**That sentence was true of the menu tree and false of
the registry for fifty-odd tickets** — both rows went on refusing in ij1's name because the
retarget happened after `register_menu_rows` had read the entry. The #151 addendum below has the
measurement and the fix.) And **one of the seven runs**:
`Tracks for TrackMate (807K)` is `ij.plugin.URLOpener("…")`, so the run count went 56 → 57 for
a row nobody had to build.

## The silent ratchet reaches zero, and the reason it could not was never true

[The one silent row left: make Process ▸ Repeat Command
answer](https://github.com/aseeber/PyFiji/issues/113). `SILENT_ROW_RATCHET` is **0**, so §5's
falling ceiling has landed and the count it guards can now only be asserted at zero — which is
what §5 said it was for, and the first time this project has been able to say it.

**The floor was 1 for forty-six tickets on a reason that was a misreading**, and the reason is
worth recording here because §5's argument depends on the ceiling being falsifiable. The
literal said the row was answered by `Executer.runCommand`'s `repeatingCommand` rung and so
needed a macro interpreter; it is answered by the **click constructor** (`Executer.java:37-44`),
before any command-table lookup, and needed one module-level name.
`docs/wayfinder/repeat-command.md` has the measurement, and `CONTEXT.md`'s seventy-fourth
caution has the general form: a comment saying why a number cannot improve gets quoted rather
than checked.

**The eight buckets are nine**, and the ninth is *the repeat slot* — not a kind of table hit,
because it is asked **before** the table. That order is the finding rather than a formality:
`Plugins ▸ Utilities ▸ Repeat a Recent Command` has a command-table entry
(`fiji.util.Recent_Commands`, so it filed under `NotIj1`) and a click never reaches it, because
`startsWith("Repeat")` is a prefix and captures that row too. The partition is
`69 runs / 359 NotBuilt / 57 NeedsMechanism / 434 NotIj1 / 2 the repeat slot / 140 ladder /
1 item-state-only / 12 popup / 0 silent` over 1074 rows on the team's install.

The entry stays registered, and §2's vocabulary is why that is right rather than untidy: ij1
keeps it too, and `IJ.run("Repeat a Recent Command")` reaches the class on both. What the row
promises through the macro door is still *"stop waiting"*; what it does through the click door
is repeat. **A refusal class describes a target, not a surface** — so a row can carry an honest
`NotIj1` that one of its two doors never consults.

## Addendum, #151: a fourth class, and it is the first whose membership is authored

[The scope floor, and the refusal class two ij1 rows
need](https://github.com/aseeber/PyFiji/issues/151) adds `NoFaithfulForm` — the class §4 and
the #69 and #81 addenda each declined to add early, arriving under the same rule they set: it
joins with its row already behind it, so `is_built`'s first test is never inert.

**The ticket's own premise was false, and measuring inverted it.** #151 asked for the class for
`Edit ▸ Options ▸ Compiler...` and `Plugins ▸ Macros ▸ Edit...`, on the grounds that both want
`javax.tools` at run time. `ij.plugin.Compiler.run` has **three** arms (`Compiler.java:31-41`)
and only the third reaches javac: `arg=="options"` is a `GenericDialog` and two statics — its
cell is already committed at the invariant tier, observable `+.javac.target=8` — and
`arg=="edit"` is an `OpenDialog` PyFiji has, then the Script Editor, which is `NeedsMechanism`.
The arm that compiles belongs to `Plugins ▸ Compile and Run...`, and on the team's install that
row is not ij1's at all. So neither named row is ruled; both are re-scoped.

**The row that has no faithful form is `Help ▸ Update ImageJ...`, and it was in no ticket.** A
scan of the whole of `ij/` for `javax.tools|javax.script|ScriptEngine|PrinterJob` and of
`ij/plugin/` for `System.exit|halt|.exec(` gives six classes; tracing each to its menu rows
leaves one that is ij1's, reached on the click arm, and impossible rather than awkward.
`ij.plugin.ImageJ_Updater("")` locates the running jar through
`getClass().getResource("/ij/IJ.class")` (`ImageJ_Updater.java:23`), reads `jars/list.txt` off
`wsr.imagej.net`, and saves the chosen build over it (`:77-78`). **PyFiji has no `ij.jar` and
the whole project is the transcription that replaces it**, so there is nothing for a faithful
form of this row to overwrite. `NotIj1` would be false — the class is ij1's — and `NotBuilt`
would promise a ticket nobody can write, which is the #76 addendum's defect shape.

`Help ▸ Refresh Menus` is the **same class** at `arg="menus"` and stays `NotBuilt`: it calls
`Menus.updateImageJMenus()` and touches no jar. That pair is why the ruling is per **row**.

### §2's naming rule bends here, and the bend is the decision

§2 says `NotIj1` *"is called `NotIj1` because that is a property of the target PyFiji can check
at run time"*. **No run-time-checkable property distinguishes this row from the other 435** —
*"PyFiji is not a JVM"* is true of every one of them. So membership is a table an author writes
(`executer.NO_FAITHFUL_FORM`), which is the shape #148 chose for `kind`, and the name says
**ruling** rather than property because a ruling is what is being written down. §2's argument
against *Out of scope* still holds and is why this is not called that: the class outlives the map.

An authored set can grow by accident, so it is the one refusal class this project asserts the
**population** of, in both directions — `command_survey.report_ruled_rows` fails if a row reaches
the class with no ruling **or** if a ruling classifies no row (ADR 0014's fifteenth caution). The
other three need no such guard because no author decides them.

**And it is the first refusal that leaves the backlog.** #147's precedent is that a refused row
changes bucket *inside* the backlog — true of the two refusals that are still **waiting** for
something. `PARTITION` keeps this one, `BACKLOG` does not, and the Destination therefore reads
**435 to build, 436 to answer**. `report_shortfall` gains the matching pair of sentences: every
other refusal says *"Not built yet"* in the status bar, which would contradict this class in four
words — #99's own finding, applied to *yet* rather than to *which*.

### The #76 addendum's claim was true of the tree and false of the registry

That addendum says two of its seven rows *"changed a class rather than adding one"*, because
`MenuRefresher.overrideCommands` retargets `Compile and Run...` and `Memory & Threads...` at
`sc.fiji.compat`. It retargets the **command table**; PyFiji's registry never heard. The
vendored props table is not empty at import — it holds ij1's own **416** entries — so all 416
are refused before `ui/main_window._build_menus` runs a single mechanism, and
`register_menu_rows`' guard was `label in COMMANDS` alone, which asks *"has anything registered
this label"* and cannot notice that the entry it read has since changed. Measured with
`--ijpath`: both rows answered `NotBuilt` naming `ij.plugin.Compiler` and `ij.plugin.Memory`.

`executer.REFUSED_FROM` closes it — the entry each refusal was read from, keyed only by the
labels *that loop* refused, so a built row is absent from the record and still untouchable. The
guard becomes `label in COMMANDS and REFUSED_FROM.get(label, entry) == entry`, and the registry
is a function of the table rather than of when it was read.

**It corrects three rows, not two, and the third was in nobody's ticket.**
`Plugins ▸ wrmtrck ▸ Stack Deflicker` enters the table as `wrmtrck.Stack_Deflicker` — ij1's
`installUserPlugin` reading a loose file — and Fiji's script service then replaces the entry with
`script:wrmtrck/Stack_Deflicker.java`. It had been answering `NotIj1` naming a class the running
Fiji does not use for that row; it now answers `NeedsMechanism` naming the Java compiler, which
is what `command-inventory.tsv` measured (`generator=scijava`, `origin=NO_CLASS`). Its sibling
`wrMTrck ` — the row *this* addendum's #76 entry is about — really is a loose class and is
unchanged. That a two-row fix corrected a third row nobody had looked at is the argument for
fixing the guard rather than the two `put`s.

**Both sentences name the target alone**, because `overrideCommands` is a bare `put` and
`Menus.getJarFileForMenuEntry` returns null for both — the `jar is None` shape §4 anticipated
for the 49 SciJava names.

### The scope floor, which is #151's other half

Two rows sat in `--pane backlog` that map #140 had already delegated to the plugin arm. The
query asked PyFiji's registry what a click reaches and never asked the inventory **whose row it
is**: `pane_origin` has counted both as `Fiji plugin class` since #72. The floor is now
`kind_of`'s answer, asked only of a row the inventory *has* — the three `<roipopup>` rows have no
inventory entry at all, which is #165's label-join defect and not a scope ruling.

**A consequence worth stating rather than hiding: the backlog is no longer a strict slice of the
partition.** At the vendored floor `BACKLOG` buckets hold 362 rows and the backlog is 360,
because the partition asks PyFiji's **own** tree — where these two rows are ij1's `Compiler` and
`Memory` — and the inventory asks the running Fiji, which answers both from `sc.fiji.compat`.
That disagreement *is* the finding, so `tests/test_menus.py` asserts the difference as a **set**
rather than the sum: a difference of two would also be produced by `BACKLOG` and `PARTITION`
drifting apart on any other pair of rows.

`NotIj1` stays in `BACKLOG` and the floor is what keeps its rows out. Two axes kept separate: the
tuple says which *classifications* count as unbuilt work, the floor says which *rows* are this
map's at all.

**The partition is eleven buckets.** On the team's install:
`68 runs / 329 NotBuilt / 75 NeedsMechanism / 435 NotIj1 / 1 NoFaithfulForm / 11 an unbuilt arm /
2 the repeat slot / 140 ladder / 1 item-state-only / 12 popup / 0 silent` over 1074 rows. At the
vendored floor the backlog is **360 rows in 73 groups**, down from 363 in 76 — the first time
rows have left it without being built, and the largest group move yet, because each of the three
was the only member of its group.

`docs/wayfinder/the-scope-floor.md` has the measurements: the six classes the two greps found and
why five of them are not ruled, the fuzzy boundary (`JavaProperties` and `ThreadLister` print JVM
state, which is a fidelity question rather than an impossibility), and the attribution for every
figure that moved. **Read it before adding an entry to `NO_FAITHFUL_FORM`** — this ADR says what
the class means, that doc says how the one row in it was found and what was ruled out on the way.
## Addendum, #169: the pair §72 checked, and the four rows it let through

**§72's check is a tautology and its conclusion is still right.** *"Not one duplicate disagrees
on its table entry"* cannot fail: `command-inventory.tsv`'s `entry` column is
`Menus.getCommands().get(label)`, so a label has exactly one entry however many rows carry it.
The pair that can disagree is the label and the **action command** — `MenuItem.getActionCommand()`,
which `ImageJ.actionPerformed` builds its `Executer` from (`ImageJ.java:358`, `:383`) and which
`Menus.addExample` alone sets, to the script's *filename* (`:406-411`). **22 of the 32 duplicated
labels disagree on it**, measured.

The conclusion survives because the disagreement never collides: nothing registers
`My_Plugin.java`, so a label-keyed `COMMANDS` still cannot point two rows at different targets.
What it does mean is that a row carrying an action command **does not speak for its label**, and
two things had been reading it as though it did.

**Six rows wear another row's entry.** Their `entry` cell is a lookup under a label some other
row owns:

| row | it sends | its `entry` cell |
| --- | --- | --- |
| `Help ▸ Examples ▸ Java ▸ Plugin` | `My_Plugin.java` | `ij.plugin.NewPlugin("plugin")` |
| `Help ▸ Examples ▸ Java ▸ Plugin Filter` | `Filter_Plugin.java` | `ij.plugin.NewPlugin("filter")` |
| `Help ▸ Examples ▸ Java ▸ Plugin Frame` | `Plugin_Frame.java` | `ij.plugin.NewPlugin("frame")` |
| `Help ▸ Examples ▸ Java ▸ Plugin Tool` | `Prototype_Tool.java` | `ij.plugin.NewPlugin("plugin-tool")` |
| `Help ▸ Examples ▸ JavaScript ▸ Plasma Cloud` | `Plasma_Cloud.js` | `script:Examples/Plasma_Cloud.rb` |
| `Help ▸ Examples ▸ Java ▸ Plasma Cloud` | `Plasma_Cloud.java` | `script:Examples/Plasma_Cloud.rb` |

**The four `NewPlugin` rows are the ones that matter, and not the two the ticket named.** A
`script:` entry is the plugin arm's (ADR 0020) and refuses either way; `ij.plugin.NewPlugin` is a
class this project intends to build, so the day it lands, four rows ij1 answers with an editor
would have run the new-plugin template instead. That is a wrong *action*, not a wrong sentence.

**One predicate, `tools/command_survey.sends`, and it is a derivation rather than a column.**
`action` and `label` are both measured and already in the inventory, so `action or label` is
computed where it is read; storing it would be a stored derivation of two columns beside it, and
would cost a Fiji session to regenerate a 250K asset. `kind_of` answers *"no command-table
entry"* for any row whose `sends` is not its label — the same answer the other 79
`Help ▸ Examples` rows already got — so the tree is one population of 85 instead of 79 of one
kind and 6 of another, and `ij.plugin.NewPlugin` is credited with the **9** rows
`Plugins ▸ New` and `File ▸ New` own.

**§77's table moves by four and the Destination's arithmetic with it: 436 → 432, 435 → 431.**
Nothing leaves the surface — all 85 are answered by `Editor.openExample` off
`Executer.runCommand`'s fourth rung, which `LADDER_GAPS["example"]` names and no `klass` column
does. Read the live figure off `tools/command_survey.py --pane origin`, which owns it; the three
figures in §77 above are this ADR's own date and are not being retyped.

**And `NeedsMechanism` needs no change.** `script_gap` reads the entry it was registered from
and can see no action command — `register_menu_rows` walks a label→entry dict — but nothing is
owed there: `Plugins ▸ Examples ▸ Plasma Cloud` sends `Plasma Cloud`, so its Ruby sentence is
true of the file it names, and the two `Help ▸ Examples` siblings send their own filenames and
take the example rung. The wrong-language sentence the ticket predicted is unreachable from any
click.

## Addendum, #648: R1 — a runtime fact is reported about *this* process, and a fact with no analogue is dropped

[ImageJ Properties: JavaProperties under R1](https://github.com/aseeber/PyFiji/issues/648)
writes [#646](https://github.com/aseeber/PyFiji/issues/646)'s **R1** into the tree. The owner
delegated the ruling on 2026-11-05; the campaign operator made it, and this is where it lives.

### The ruling

> - A row whose content is a fact about the running JVM **runs**, and reports the same kind of
>   fact about the running PyFiji process, in ij1's order, spacing and window.
> - Where a key means the same fact on both runtimes (an OS name, a home directory, a
>   separator), it keeps ij1's **name**.
> - Where the fact is the runtime's own identity (a Java version, a VM vendor), it takes the
>   Python analogue under a name that says **Python**. This follows `imagej.version`'s rename
>   ([#15](https://github.com/aseeber/PyFiji/issues/15)). It is never a Python value under a
>   Java name.
> - A field or structure with no analogue (`Thread.getPriority`, the `ThreadGroup` tree) is
>   **dropped from the output**, as `thread_lister`'s formatters already drop `priority`. It is
>   not filled with a number nobody measured, and it does not make the row refuse.
> - Every row that applies R1 carries a table of what was renamed and what was dropped, graded
>   by a test from both ends, so the divergence is countable.

Rejected, and recorded because the rejections are what the rule means: `NoFaithfulForm` for the
four rows, which would leave a release user four dead rows whose ij1 purpose — telling you about
your runtime — has a true answer here; and printing Python values under Java names, which is the
fabrication the refusals these rows carried were right to forbid.

### It is not a new refusal class and it does not touch §1

R1 decides what a **built** row prints. The axis stays the command-table entry, the three
classes and `NoFaithfulForm` are unchanged, and nothing here is asked at run time. What R1 does
is retire four `NeedsMechanism` sentences by making their rows buildable — `ImageJ Properties`
(#648), `Threads` ([#652](https://github.com/aseeber/PyFiji/issues/652)), `Monitor Memory...`
([#657](https://github.com/aseeber/PyFiji/issues/657)) and the runtime lines of `Show Info...`
([#653](https://github.com/aseeber/PyFiji/issues/653)).

It extends the ruling `ij1/thread_lister.py` has stated since
[#321](https://github.com/aseeber/PyFiji/issues/321) — *a JVM fact is a divergence and an
unbuilt PyFiji arm is a gap, and a row is filed under the gap* — with the half that sentence
could not reach, which is what to do with a field that has **no** analogue.
`docs/wayfinder/the-scope-floor.md` §2's *"fuzzy boundary, named rather than ruled"* is closed
by the pair.

### What #648 measured, which the ruling did not predict

**The refusal that stood on `ImageJ Properties` was right about the fabrication and wrong about
where it was**, and that is a ninth distinct way this tree has recorded for a mechanism filing to
be wrong (after #637's granularity). The sentence named `doFullDump`'s enumeration
(`JavaProperties.java:181-189`) and argued that printing a hand-chosen table under ij1's
*All Java Properties* heading *"would be a fabricated table wearing a measured one's name"*.
Every clause of that is true. The conclusion — that the row cannot run — followed only from
holding the **heading** fixed, and R1 changes it: `All Python Properties`, the table underneath
labelled as what it is, and nothing claiming to be the JVM's. The impossibility was four
characters of presentation, and no site-set instrument could have seen it, because the sites were
real and the sentence was accurate.

**The eighteen keys classify 11 / 4 / 3**, and two of the splits are readings rather than
mechanics. `java.io.tmpdir`, `file.separator` and `path.separator` **keep** their names while
`java.home` and `java.class.path` do not: the `java.` prefix on a temporary directory is a
spelling accident of the JVM's property namespace, where on a home directory and a class path it
is the claim. And `IJ.isJava18()` is **dropped** rather than renamed — it is a capability gate,
`javaVersion >= 8`, whose purpose is to ask whether a Java API is present, and PyFiji branches on
no Python version boundary, so a renamed line would have had to invent the question before it
could answer it.

**One key's analogue exists and its accessor is being withdrawn.** `user.country` is kept, read
through `locale.getdefaultlocale()`, deprecated in 3.11 and scheduled for removal; the
non-deprecated `locale.getlocale()` answers a platform locale name with no territory component
(measured: `English_United States`, which `locale.normalize` leaves unchanged). R1's drop clause
is for a fact with **no analogue**, not for one that is awkward to read, so the fact is kept and
`system_properties._user_country` answers `None` the day the accessor goes — which is
`System.getProperty`'s own null and makes the line disappear exactly as it does for a property a
JVM has not got.

**The classification is graded from both ends and that is the clause with teeth.** Forward: every
one of `run`'s eighteen keys is in exactly one of `system_properties.KEPT`, `RENAMED` and
`DROPPED`. Backward: no class holds a name `run` does not show. That is this ADR's
`NO_FAITHFUL_FORM` both-directions rule (§#151) applied to a classification instead of to a
refusal population, and for its reason — an authored set grows by accident, and a ruling about
nothing is as bad as a row ruled by code.

### What #652 measured, which is R1's *drop* clause rather than its rename clause

**`ThreadLister` is the row the drop clause was written against, and applying it found an empty
middle class.** The classification is **3 kept / 0 renamed / 4 dropped**
(`ij1/thread_lister.py`'s `KEPT`, `RENAMED_IS_EMPTY` and `DROPPED`), graded from both ends by
`tests/test_utilities_rows.py` in the same shape as #648's. The empty set is declared rather than
omitted, and it is a **structural** reading rather than an accident: R1's rename clause exists for
facts the runtime states about *itself*, and nothing `ThreadLister` prints is one — a thread's
name, daemon flag and liveness are the same fact in CPython and in the JVM, under the same name.
So a row can apply R1 and populate only two of its three classes, and the one it leaves empty is
decided by whether the row prints anything about the runtime at all.

**The drop costs more than fields: it costs the output's structure.** Dropping
`java.lang.ThreadGroup` drops the group header lines, the four-space-per-level indentation that
counted enclosing groups, and ij1's group-major ordering — so a PyFiji `Threads` window is a flat
list where ij1's is a tree. That is visible to a user and is the furthest R1's drop clause has had
to reach; the alternative readings (invent a single root group, or indent everything by four
spaces to look like ij1) are both the fabrication the clause exists to forbid, because neither
corresponds to anything this runtime has.

**And the enumeration is not the structure renamed.** `threading.enumerate()` replaces
`ThreadGroup.enumerate` as the source of threads, and the two answer different questions in
opposite directions: ij1 climbs to the root group and reports every thread the JVM has, where
`threading.enumerate()` reports only threads `threading` knows about — a thread started by a C
extension through `PyThread_start_new_thread` is absent until it acquires a dummy. R1's `DROPPED`
entry says so, because a reader who takes the enumeration for a rename would take the window for
a complete list and it is not.

**The row's mechanism had been built for it and had not freed it**, which is the finding #652
carries into the queue rather than into this ADR: #483 built `ij.text.TextWindow` — the class
`Threads`' refusal named, at the line it named — and the row went on refusing on the second
absence the same sentence named. A refusal naming two absences is right to and cannot be graded
on the second, which is `tools/command_survey.py`'s own standing reading; what R1 adds is that
the second absence was never payable, so the row was waiting on a decision from the day it was
filed. See `docs/wayfinder/utilities-rows.md` §9.

### What is now committed to R1

`ij1/system_properties.py` is the table; `ij1/java_properties.py` is the first row to apply it;
`ij1/thread_lister.py` **is the second and the one the drop clause names** — it stated the half
that came first (`priority` dropped since #321) and now carries the whole classification. The
figures that move if R1 is overturned
are `UTILITIES_ROWS_321`'s split in `tests/test_menus.py`, the mechanism queue and vocabulary in
`tools/command_survey.py`, and `mechanism_reach.SITES`' `the JVM's own property table` entry,
which leaves with the row. **R1 is reversible by a comment on #646**, and what would overturn it
is a reading that `All Python Properties` is itself a fabrication — that a user reading this
window wants the JVM's table or nothing. #648 rules that it is not: the heading names the runtime
the table came from, which is the whole of what the old refusal said was missing.

**#652 adds a second set of figures and a second thing that would overturn the ruling.** They are
`thread_lister.KEPT`/`DROPPED` and the test that grades them, the mechanism queue's 13 -> 12, and
`UTILITIES_ROWS_321`'s split again. What would overturn R1's **drop** clause specifically is a
reading that a flat thread list is a different *command* rather than the same command with a
structure dropped — that a user clicking `Threads` is asking for a tree and a list is not an
answer. #652 rules that it is not: the per-thread lines are the whole of what `ThreadLister`
prints that a reader uses, the tree exists to organise them, and ij1's own output has exactly one
group a reader cares about on a desktop JVM. That ruling is the one to revisit if anyone ever
builds a PyFiji thread-grouping concept, because it would then have an analogue and the drop
clause would stop applying.

