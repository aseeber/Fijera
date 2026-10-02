---
status: accepted
date: 2026-07-28
deciders: aseeber
supersedes:
superseded-by:
---

# 14. A command's evidence tier is measured, not assigned — does its observable vary across two specimens?

## Context

[The command inventory](../wayfinder/command-inventory.md) turned an aggregate into a
structure: **436** of Fiji's 1065 menu leaves are backed by an `ij.*` class and so have
source to transcribe, sitting on **155** classes, with 329 of those rows on a class that
backs more than one. (**432 as of
[#169](https://github.com/aseeber/PyFiji/issues/169)** — `command_survey.kind_of` reads the
key a click sends rather than the row's label, and four `Help ▸ Examples ▸ Java` rows had been
credited to `ij.plugin.NewPlugin` off a shared label. Read it off `--pane origin`, which owns
it; the projection below is unaffected, since those four are answered by
`Editor.openExample` off the ladder and were never anybody's transcription ticket.) That is the first thing here able to order work. It is also the first
thing able to price it, and the price was the problem.

**The arithmetic that started this was wrong, and correcting it is half the decision.**
"436 rows at ~4 tickets each" projects ~1,700 tickets. It double-counts the thing the
inventory measured. Of the 42 closed issues, 13 did delivery work and only **five
transcribed a command** — [#29](https://github.com/aseeber/PyFiji/issues/29) `Converter`,
[#33](https://github.com/aseeber/PyFiji/issues/33) `Commands`,
[#38](https://github.com/aseeber/PyFiji/issues/38) `Animator`,
[#39](https://github.com/aseeber/PyFiji/issues/39) `ZProjector`,
[#41](https://github.com/aseeber/PyFiji/issues/41) `FolderOpener`. The other eight built
**mechanisms**: prefs, readers, threading, `GenericDialog`, its field kinds, its placement,
the stack chrome, the reference apparatus. A mechanism is paid once. So the observed rate is
**~1 ticket per class**, and the real projection is nearer 200 than 1,700.

Still too many at the current bar, which six command tickets ran identically: correct the
ticket's premises → measure it in a running Fiji → commit the reference plus a `--check`
survey tool → transcribe with per-line citations → wire it → assert byte-for-byte → mutation-test
the arithmetic → write a findings doc → correct every doc the work invalidates.

That bar is right for `ij.plugin.filter.RankFilters`. It is absurd for
`ij.plugin.URLOpener`, whose 38 rows append a filename to a base URL. But **`ij.plugin.Commands`
is why the class cannot be the unit**: its 11 rows span `Undo` (which took
[ADR 0010](0010-undo.md) and found the stack path has no `setup` at all), `Save`/`Revert`
(byte-exactness, on the output file), `Close`/`Close All`/`Quit` (lifecycle) and
`Put Behind [tab]` (window ordering). One class, four bars.

## Decision

**Provenance is never weakened. Artifacts and coverage are.** Three levers were available —
fewer artifacts, weaker provenance, narrower coverage — and the middle one is refused
outright. The majority of `CONTEXT.md`'s cautions are a source read that was confident and
wrong: `Opener.java`'s `types` array off by one behind a comment telling you to check it;
`Edit ▸ Options ▸ Conversions` with a bit constant, a public field, a public setter and a live
macro call site, and no persistence because the load and save are commented out;
`getFilteredList`'s regex arm, where every specimen anyone would choose agrees with the wrong
reading. Measuring is the only instrument that has ever disagreed with us, so it is the last
thing cut. Narrower coverage is already house style — `NotTranscribed` and named refusals —
and becomes a licence rather than an apology.

**The tier keys on the observable, with the interface as a measured floor.** What a row
changes decides both how much apparatus it owes and *what the reference must record* —
and only the second is unanswerable any other way.
[#29](https://github.com/aseeber/PyFiji/issues/29) is why: a reference that stored the display
range **after** `ShortProcessor.setMinAndMax`'s `Math.round` asserted the arithmetic
beautifully and asked PyFiji to round nothing, so a mutation deleting the rounding survived 23
byte-for-byte digest comparisons. `iface` from the inventory is a floor that can **promote but
never demote**, because it is measured rather than judged: 105 rows are `PlugInFilter` or
`ExtendedPlugInFilter` and write pixels by contract whatever a ticket thinks.

**The tier is measured by an effect reference, not assigned in a ticket.** A tier assigned by
reading is exactly the shape of `CONTEXT.md`'s caution on
[#18](https://github.com/aseeber/PyFiji/issues/18),
[#22](https://github.com/aseeber/PyFiji/issues/22) and
[#27](https://github.com/aseeber/PyFiji/issues/27) — three tickets that stated their own
mechanism, were each wrong in a way no care *inside* the plan would have caught, and each fell
to one runtime check. `tools/command_effects.js` runs every command in a real Fiji and records
what moved. Its dialogs are suppressed the way ij1's own macro layer suppresses them: under
macro options `GenericDialog.show` calls `dispose()` and every `getNext*` reads out of the
options string ([`generic_dialog.py:1070`](../../src/pyfiji/ij1/generic_dialog.py),
citing `GenericDialog.java:1509-1512`).

> **CORRECTED by [#144](https://github.com/aseeber/PyFiji/issues/144): "reads out of the options
> string" is true of all seven readers and lossless for only six of them.** Six pass the widget's
> own text as `Macro.getValue`'s default, so an absent key yields what a click on OK would have
> found. `getNextBoolean` (`GenericDialog.java:1340-1354`) reads `cb.getState()` and then
> **discards it**, answering `isMatch(macroOptions, key+" ")` instead — and no key of
> `path=<tmp>/o.tif` can match, so **every checkbox of every dialog in the run read false**. The
> sentence above describes the suppression as if it were free; it is free for the values and not
> for the booleans. See the #144 addendum below, and `docs/wayfinder/the-macro-fork.md`.

**Two specimens, chosen to disagree.** One specimen cannot separate a fact from a value, and
`CONTEXT.md`'s sixteenth caution has **eight instances** of exactly that: `ZProjector`'s
round-half-up is invisible on 17 slices, `StandardDeviation`'s double-widening below 2²⁴,
`GUI.center`'s `/4` reproduced exactly by three impostors at one window height. So the
reference runs each command against an **8-bit stack, odd slice count, square** and a **16-bit
stack, even count, non-square, slice 1 neither uniform nor holding the global extremes, values
near the ceiling** — four rules with somewhere to show. An observable identical on both is
**invariant**; one that differs is specimen-dependent.

**One fixed rich precondition, reset before every row, recorded as a control column.**
`Edit ▸ Selection ▸ Select None` on a freshly-opened image is null → null, and "nothing moved"
then reads as *this row does nothing* — the fifteenth caution's shape, except the null is
**false**, which is worse than a missing measurement because it arrives with evidence
attached. `Selection`'s 20 rows, `OverlayCommands`' 13, `Clipboard`'s 6 and `GelAnalyzer`'s 7
have nothing to move without a ROI or a clipboard: 46 rows in four classes before counting
`Undo`, `Revert`, `Save` or `Stop Animation`. So the state is set fresh before each row — a
stack window frontmost at a known magnification and slice, a rectangular ROI, an overlay, a
threshold, an undoable edit, a file backing, a `ResultsTable` with rows, and a second window —
and the precondition is **printed beside the observable**, because the fifteenth caution's own
prescription is that inertness needs a control. "Nothing moved" with `roi=none` is
uninformative; with `roi=32,32,16,16` it is a finding.

**Every row, not one per code path.** 435 of 436; only `Quit` is irreducible. `Close All`,
`Revert` and `Save` are sequencing problems, the preference writers are covered by the
backup-and-verify that already runs on every launch, and the file writers are the *most*
probe-able rows in the tree because the output file's bytes are the observable. One per branch
was the appealing answer and [#18](https://github.com/aseeber/PyFiji/issues/18)'s corollary
refuses it: *reach is the easiest thing to get wrong from a reading* — enumerate it, then check
each site by rendering it.

**Five outcomes per row, all published and counted:** `OK`, `THREW`, `TIMED OUT`, `NOT RUN`
(no specimen of the right kind), and **`NO INSTRUMENT`** — an effect the reference cannot see.
`SimpleCommands`' seven `showdir*` rows open a Windows file browser and `BrowserLauncher`'s 5
open a browser; those return "nothing moved" *with a full precondition*, indistinguishable from
a true no-op. `NO INSTRUMENT` is the one place a tier is still assigned by reading, so it is
counted where a reader sees it — the same treatment `<recent N>` and `NO SPECIMEN` got, because
a gap that removes rows reads as a shorter menu.

**An invariant row drops the findings doc and the per-row mutation pass. It keeps everything
else.** Citations, wiring, and an exhaustive assertion are not negotiable — a findings doc
carries a measurement's provenance and a row that added no measurement has none to carry. The
mutation pass is dropped on a narrower argument than "no arithmetic," which is backwards:
most of what mutation testing has found here was *not* arithmetic — a Qt event-filter guard
that could never be false, `setFocusPolicy` and `setEnabled` no-ops (one with a test comment
asserting the opposite in prose), `TiffHeader.white_is_zero` set and never read. It is dropped
because a table compared cell-by-cell against a measured reference **discriminates on every
cell by construction**, which is the property a mutation pass exists to check for. What that
does not cover is the code *around* the table, where all four of those findings lived — so a
periodic sweep over the shared plumbing stays, per batch rather than per row.
[#41](https://github.com/aseeber/PyFiji/issues/41) also priced it: a subset run scores
mutations wrongly and the same set must be run twice before either number is believed.

**The tier is both recorded and asserted, and the assertion is absolute.** A column in the
reference and a line in the module docstring beside the existing provenance line; plus a test.
The obvious form of that test is vacuous — "the observable is identical across both specimens"
is a property of *PyFiji*, and an unbuilt row satisfies it trivially, which is the
twenty-ninth caution's shape of an expectation that moves with its subject. So the assertion is
against **Fiji's recorded cells**: PyFiji's observable on specimen A equals the reference's
value for A, and likewise B. Cross-specimen identity is Fiji's property, established once and
never re-derived from PyFiji. Which settles the escape hatch for free — PyFiji drifting turns
the suite red, and a re-probe recording two cells where it recorded one turns `--check` red and
demands promotion. No reviewer has to remember.

**A ticket is one submenu at one tier.** The 436 rows sit in **44 submenu paths**, median 9,
only one above 25. At the specimen-dependent tier submenu and class nearly coincide
(`Process ▸ Math` 19 rows / 1 class, `Process ▸ Shadows` 9 / 1, `Image ▸ Type` 9 / 1); at the
invariant tier the class is scattered and the submenu is the only coherent unit
(`SimpleCommands`' 26 rows lie in 13 submenus). Splitting by tier keeps a ticket off the
critical path of a mechanism it does not use — `Select All` need not wait behind `Fit Ellipse`.
And the ticket's scope is then a **query against the reference** rather than a list somebody
typed, which is the direct answer to a ticket carrying the assumptions of the session that
wrote it.

**The tiers are deliberately not named.** Say "an invariant row's evidence is the effect
reference; a specimen-dependent row owes a purpose-built reference whose specimens separate
candidate rules." A named tier is a thing a ticket can claim; a derived one is not — the same
reason `prefs.Key.persisted` is *computed* from a live load and a live save both existing
([ADR 0011](0011-preferences.md)) rather than being a field a key can set.

## Consequences

**The projection is ~60 command tickets plus ~20 mechanisms**, to make all 436 ij1-backed rows
either work or refuse by name — against the 1,700 this started from, with every term measured
rather than estimated. `PlugInFilterRunner` remains the single largest mechanism at 105 rows
across 33 classes. (Built by [#106](https://github.com/aseeber/PyFiji/issues/106); what that
moved, including why 105 rows did not become 105 working rows, is in *What building the largest
mechanism moved* below.)

**The effect reference is the most complex Fiji-side script yet, and it must fail per row.**
435 commands in sequence, any of which can throw, hang, or leave state that breaks the next.
The existing 600 s daemon watchdog halts the JVM and would take the whole run down with one
hang, and `CONTEXT.md` records twice that a hang looks exactly like a slow test. So: a
**per-command timeout**, flush per row, and the precondition re-established between rows.

**Two disciplines carry over unchanged and one gets harder.** `IJ_Prefs.txt` is backed up and
verified byte-for-byte; every script exits through `Runtime.getRuntime().halt(0)`. The harder
one is redaction — this reference runs commands that touch the filesystem, so its output can
carry paths the way `File ▸ Open Recent` did, and the sweep before committing is not optional.

**`command_survey.py` grows a tier pane**, and the asymmetric check it already carries extends:
every invariant row PyFiji claims must match both of Fiji's recorded cells.

## What running it moved

[#43](https://github.com/aseeber/PyFiji/issues/43) built the effect reference and drove all
422 labels. The decision above stands; four of the facts it rests on did not. Recorded here
rather than edited into the Decision, because a decision record should show what it was
decided on. Full detail in
[`command-effects.md`](../wayfinder/command-effects.md).

- **436 rows are 422 commands.** `Menus.getCommands()` is keyed by label, so two paths
  sharing a label are one command. 14 labels sit at two paths.
- **Four rows are irreducible, not one.** `Quit`, plus `Help ▸ Update ImageJ...` (overwrites
  the running `ij-1.54p.jar` and rewrites the preferences), `File ▸ Print...` (the macro
  door bypasses the print dialog, so it prints without the confirmation a click gets), and
  `Edit ▸ Options ▸ Reset... ` — which **deleted `~/.imagej/IJ_Prefs.txt`** while recording
  an observable of `-`. That last one is this ADR's own fifteenth-caution argument arriving
  in the worst possible place, and it is why `NO INSTRUMENT` being *published* matters.
- **The interface floor is wrong for 3 of the 105** — and #106 found a fourth shape; see
  below. "`PlugInFilter` … write pixels by
  contract whatever a ticket thinks" is not what the interface means: `setup()`'s returned
  **capability flags** are. `Printer.setup("setup")` returns `DONE` (`:23`) and
  `LutViewer.setup` returns `DOES_ALL+NO_UNDO+NO_CHANGES` (`:20`). The floor is now the
  interface minus a cited, auditable exemption list in `command_survey.py`, so a *new*
  invariant pixel-writer still fails the check. The check the ticket asked for is what
  found this.
- **"An observable identical on both" needed one refinement to discriminate at all.** The
  tier compares the observable's **after-side**, over the union of the fields either
  specimen moved. Comparing whole observables made every one of the first twelve rows
  specimen-dependent, `Edit ▸ Undo` included, because a before-value belongs to the
  precondition and the precondition differs by construction.

## What building the largest mechanism moved

[#106](https://github.com/aseeber/PyFiji/issues/106) built `PlugInFilterRunner`, which the
Consequences above name as *"the single largest mechanism at 105 rows across 33 classes"*.
Full detail in [`plugin-filter-runner.md`](../wayfinder/plugin-filter-runner.md); three of
this record's terms move.

- **105 rows became 1 working and 104 to go, and the queue did not empty.**
  `executer.MECHANISM_GAPS` held five rows all naming this mechanism. One left;
  the other four **re-formed behind two further mechanisms** — `ij.io.SaveDialog` for
  `Tiff...`, and `GUI.newNonBlockingDialog` for the three `ExtendedPlugInFilter` rows, whose
  `showDialog`s refuse one step *earlier* than a plain filter's `run`. So the honest
  arithmetic of paying a mechanism is that the queue re-forms one class deeper. The
  projection of *"~20 mechanisms"* is not thereby wrong, but a mechanism's row count is an
  upper bound on what building it makes work, not an estimate of it.
- **Which row a mechanism first serves is decided by the rows' *dialogs*, not their
  arithmetic.** All four transcribed `ij/plugin/filter` classes had their arithmetic asserted
  against thousands of reference cells before the runner existed. Only `MaximumFinder` could
  be wired, because its `showDialog` builds an ordinary blocking `GenericDialog`
  (`MaximumFinder.java:129`) where the other three build `GUI.newNonBlockingDialog`. Nothing
  in the inventory or in this ADR's tiering could have predicted that: it is a property of one
  method in each class.

  **AND THE SECOND HALF OF BOTH BULLETS WAS WRONG, WHICH
  [#145](https://github.com/aseeber/PyFiji/issues/145) MEASURED.** The three
  `ExtendedPlugInFilter` rows did not re-form behind a further mechanism: they re-formed
  behind **nothing**. `GUI.newNonBlockingDialog(title, imp)` is a two-line factory whose
  else-arm (`GUI.java:291-292`) returns `new GenericDialog(title)` — the dialog PyFiji has
  built since #86 — and its first conjunct is `Prefs.nonBlockingFilterDialogs`, bit 12 of
  `options2`, which ij1's own `defaultOptions` leaves clear (`Prefs.java:584` sets bit 1
  alone) and the team's `prefs.options2=2` leaves clear. So `Gaussian Blur...`,
  `Multiply...` and `Divide...` all run, the queue went 4 → 1 with **no mechanism built**,
  and the arithmetic of paying a mechanism has a third case beside *works* and *re-forms*:
  **the queue can contain rows that were never blocked.** A row's `MENU_GAPS` sentence is a
  claim, and until a ticket tries to lift the row nothing tests it — which is why
  `tools/claim_audit.py` can only catch a gap naming something already built, not a gap
  naming a branch that is never taken.

  What survives of the *which row a mechanism first serves* bullet is its **shape**: which row
  goes first is decided by the rows' dialogs. `MaximumFinder` really is the only one of the four whose `showDialog`
  returns `flags` directly rather than `IJ.setupDialog(imp, flags)` (`:154`), so it is still
  the only one a click can run with a **stack** in front. Full detail in
  [`non-blocking-dialogs.md`](../wayfinder/non-blocking-dialogs.md).
- **The interface floor's exemption list has a third kind of entry.** This record already
  narrowed *"105 rows write pixels by contract"* to the interface minus a cited exemption
  list, on the strength of `Printer.setup` returning `DONE` and `LutViewer.setup` returning
  `NO_CHANGES`. #106 measured a third shape: `MaximumFinder` returns
  `DOES_ALL|NO_CHANGES|NO_UNDO` and **writes no pixels at all** — its output is a *new*
  `ImagePlus`. So a `PlugInFilter` row can be specimen-dependent, write nothing, and still be
  the row a whole mechanism was built for.

**And the measurement discipline gained a technique rather than an artifact.** The runner's
behaviour is decided by what its collaborator declares, so no set of transcribed filters could
reach its routing. `tools/pfr_reference.js` writes a `PlugInFilter` **in JavaScript** under
Nashorn, sweeps the flag word, and records what the real runner asked it for; the survey writes
the same filter in Python. `docs/agents/measuring.md` carries it as the sixth technique. The
effect-reference model this ADR chose — run the real thing, record what moved — does not
extend to a class with no observable of its own, and this is what does.

## What a measured-but-unasserted cell is worth

[#107](https://github.com/aseeber/PyFiji/issues/107) built `MaximumFinder`'s watershed half.
Full detail in [`watershed.md`](../wayfinder/watershed.md); what it adds to *this* record is
an answer to a question the Decision above leaves open.

**A reference cell that is measured and not asserted is normally a liability**, and this record
says why at length: the tier keys on the observable, and an observable nobody checks is the
fifteenth caution's shape with evidence attached.
[#85](https://github.com/aseeber/PyFiji/issues/85) created 320 of them on purpose —
every `SEGMENTED` row of `find-maxima-reference.tsv`, measured by a sweep it was already
running, against a code path that refused. It defended them with a test that pinned the
*count* and a findings entry naming the ticket that would spend them.

**That is a good trade, and the conditions are narrow enough to state as a rule:**

1. **The measurement is free** — the same instrument, the same run, no new specimen. #85's
   `jjs` sweep recorded all six output types in five seconds whether or not PyFiji could answer
   three of them. Had the cells cost a launch, or a specimen chosen for them, they would have
   been speculative apparatus.
2. **The refusal is named and asserted**, so nothing reads the gap as agreement. `--compare`
   printed `320 REFUSED: MaximumFinder's watershed half is not built` beside the agreement
   count for two tickets.
3. **The count is pinned by a test**, so the cells cannot quietly disappear — a shrunk sweep
   and an arrived transcription both want a reader, and the test named the second in its own
   title.
4. **The ticket that will assert them exists.** Not "later": #85's findings doc listed the ten
   methods and the extra class, and #107 is that ticket.

Without (1) the cells are waste; without (2) they are a false clean sweep; without (3) they
rot; without (4) they are a plan, not a decision. All four held, and the result is that #107
paid for **code only** — 320 rows went from refused to agreeing with no measuring work at all,
which is the cheapest ticket of this size in the repo.

**The same discipline caught its own trap from the other side.** #85's mutation pass listed two
mutants as *"inert only because PyFiji's surface is smaller than ij1's"*, each naming what would
make it observable — and both were the watershed. #107 killed both. So the pattern generalises
past reference cells: **an inert mutant is tolerable only when the reason it is inert names
something that will change.** An inert mutant with no such name is an untested line wearing a
justification.

## What this does not decide

- **Where the invariant/specimen-dependent line actually falls.** The floor is known — 105 rows
  are specimen-dependent by interface, 43 are network dispatch — and the other **288** are what
  the reference is for. Any number quoted for the split before it runs is an estimate.
- **Whether the 629 non-ij1 rows belong in PyFiji at all.** Unchanged from the inventory: a
  scope question, and deliberately not answered here.
- **The instrument for an external effect.** `NO INSTRUMENT` names the gap and counts it; it
  does not close it. Capturing a spawned process or a browser launch is possible and is not
  attempted.
- **The periodic sweep's period.** "Per batch" is the shape; which batch is the first ticket
  that has plumbing worth sweeping.

## What the promise at line 147 cost, and the query that keeps it (#141)

*"The ticket's scope is then a **query against the reference** rather than a list somebody
typed"* was written in July and was not built until
[#141](https://github.com/aseeber/PyFiji/issues/141). It reads as a description of the ticket
unit and it is a claim about a **tool**, and the difference showed the moment map #140 was
charted: four independent reconstructions of the same backlog from the same two TSVs came back
**72, 74, 75 and 78 groups**. #141's own body predicted 75. The measured answer is **77**, so
nobody was going to get it right by reading — which is the argument for the query rather than a
complaint about the readers.

`tools/command_survey.py --pane backlog` is that query. It emits every row PyFiji shows that
does not do its job, keyed by `(parent submenu, measured tier)` — this ADR's unit, with the tier
read off `command-effects.tsv`'s own column rather than from a list in the tool — and `--check`
asserts the groups partition the backlog. Measured on the vendored floor: **370 rows in 77
groups**, 210 invariant, 151 specimen-dependent, 5 with no reference row and 4 the sweep drove
and could not tier. 78 of the 370 moved nothing the reference can see on either specimen.

**Two things the query says that this ADR did not.**

**A count claim has no auditor.** `tools/claim_audit.py` checks 390 files for a row claiming to
wait on a mechanism PyFiji has built. Nothing checks a *count*, so `command_survey.is_built`
counted eleven rows as running that raise `NotTranscribed` when clicked, through four tickets,
while its own docstring said the overstatement was *"for one class, by seven rows"* and pointed
at a tuple nothing read. The class was the whole test and two ij1 classes dispatch on the
argument — `Converter` under nine `Image ▸ Type` labels and `Animator` under six
`Image ▸ Stacks` ones. So the fifteenth caution's *inert entry that looks like coverage* has a
sibling: **a count beside a claim is only coverage if something reads the count.** The fix is
that every command module registered under more than one label declares `BUILT_LABELS` and
`is_built` asks it — which this ADR's predecessor rejected as *"every registration declaring
which arguments it honours"*, and it costs six declarations.

**The backlog has two shapes, and folding them hides the cheaper one.** `an unbuilt arm` is the
survey's tenth partition bucket and deliberately not a refusal class at all (the fourth of *those*
arrived with [#151](https://github.com/aseeber/PyFiji/issues/151), and is `NoFaithfulForm`): a `NotBuilt` row
needs a class nobody has read, and one of these needs one more branch of a class that is already
here with its tests and its measured cells. Same user-visible refusal, different work.

**And the third candidate ticket unit is now computable.** Line 144 says `SimpleCommands`' 26
rows lie in 13 submenus, which the inventory confirms; of those, **24 are backlog rows in 12
submenus and 14 groups**, and no class is close to it — the next spans 5. So the largest group in
the queue is 21 rows and the largest *class* in the queue is scattered across fourteen of them,
which is [#147](https://github.com/aseeber/PyFiji/issues/147)'s justification arriving as data.
The pane prints, for every group, which other groups hold one of its classes;
[#142](https://github.com/aseeber/PyFiji/issues/142) is where the unit is decided, and it now has
a computed table to decide against instead of a reading.

## What an invariant cell proves, and what it does not (#144)

[#144](https://github.com/aseeber/PyFiji/issues/144) asked whether the effect reference records
**the arm a user actually reaches**. It records one arm of a fork in ij1's own code, because
`IJ.run` renames the thread `Run$_*` and sets an options entry while `Executer` names its thread
after the command (`Executer.java:47`) and `Macro.getOptions` gates on that name
(`Macro.java:86-95`). The ruling, and the line a ticket author needs:

> **An invariant cell proves the row's behaviour under a click that accepts every dialog default,
> leaves every checkbox as the macro layer reads it — which is *unticked*, not defaulted — and
> answers "No" to "Process Stack?". It proves nothing about the other arm of any of those three.**

**This does not move a single tier, and saying why is the point.** A tier is a property of the
observable across two specimens, and both specimens were driven through the *same* arm — so a row
whose cell is one of two is still correctly tiered. What the fork changes is what the **cell**
covers, which is a different claim from what the **tier** asserts, and the two had been read as one.

**The `flags` arm is not a macro artefact.** Three conditions reach it and all three `return
flags`, the same statement: options present without `stack `, `IJ.hideProcessStackDialog` true, and
a user clicking **No** (`IJ.java:1268-1285`, and `Options.java:38,74` for the preference the user
owns). So the reference's cells are not half a behaviour — they are the No answer, exactly. That is
why #144 produced a ruling rather than a re-measurement, and it is the single most load-bearing
correction in it.

**The per-arm pass moved the number this ADR's own arithmetic rests on.** #144's body says 90 rows
sit on a class holding an `IJ.setupDialog` site, and says in the same breath that 90 is a
file-level bound. Per arm it is **76**: twelve of the fourteen that drop out are all
`ij.plugin.OverlayCommands`, whose site is in `flatten()` and whose other twelve arguments never
call it, and the other two are `ij.plugin.filter.Transformer`'s `Rotate 90 Degrees Right` and
`Left`, whose site is in `setup` — a method every row of the class reaches — inside a branch the two
of them fail ([#179](https://github.com/aseeber/PyFiji/issues/179); the figure read 78 until then).
All twelve of the first kind are invariant and both of the second are specimen-dependent, so the
invariant count is **14** and not 26, and it did not move when 78 did. And of those 14,
**seven** both ran and are invariant — the whole population whose evidence the `DOES_STACKS`
question can put in doubt, named row by row in `docs/wayfinder/the-macro-fork.md` §6 and
owed to
[#155](https://github.com/aseeber/PyFiji/issues/155). #144 feared 204 rows moving back behind
several Fiji launches. Seven.

**So the scheduling assumption this ADR's projection depends on holds.** The invariant tier still
fans out to agents with no Fiji access, because 158 of the 424 rows record one arm of two and the
arm they record is a real click's — and the exceptions are a named list of seven plus a checkbox
family whose *rows* are already listed by a query.

This figure read 174 until [#164](https://github.com/aseeber/PyFiji/issues/164) — and 174 was
already stale by one, because #185's re-take moved a row to `TIMED OUT` and nothing here followed.
The live count is 158, owned by `VERDICT_ROWS`. **The movement strengthens this paragraph rather than
weakening it.** Of the 15 rows that left, six reach **no fork site at all**, so their cell proves a
click outright instead of one arm of two; the other nine landed in `needs a reading`, which is the
instrument declining to speak for a site it had been charging to every row of a class. The
exceptions are still a named list of seven plus a query, and neither moved. `the-macro-fork.md` §12.

**And the generalisable rule is about the shape of the instrument, not about macros.** A harness
that suppresses a prompt has taken the prompt's answer on the user's behalf. Ask, once, **which
answer** — and write it beside the reference, because the next reader will assume the suppression
was free. It was free for six of `GenericDialog`'s seven readers and not for the seventh, and
nothing in the reference said which.

`tools/macro_fork.py --check` is the instrument; `docs/wayfinder/macro-fork.tsv` is the per-row
table with the reachability **basis** printed per site, so the file-level bound is a column rather
than a caveat.

## What the ticket unit cost, measured against the backlog it was chosen for (#142)

*Added by [#142](https://github.com/aseeber/PyFiji/issues/142). **The decision at :141-149 above
stands as the record of what was argued and why, and it is not edited.** Its own prescription is
what overturned part of it: line 148 says the ticket's scope should be a query rather than a list
somebody typed, and once #141 built that query the unit could be scored instead of reasoned about.
Three of the four candidate answers turned out to have counts nobody had.*

**The argument at :141-149 was right about the mechanism critical path and had not been checked
against the file.** *"`Select All` need not wait behind `Fit Ellipse`"* is true, and it is a claim
about which mechanism a ticket waits on. What it does not address is that
`src/pyfiji/ij1/__init__.py:3-4` puts one module per ij1 source file, so a class appearing in two
groups is two tickets editing one file. Measured on the live backlog: **61 of 77 groups share an
ij1 class with another, 30 classes span more than one group, and they generate 147 distinct group
pairs** — 91 of them `ij.plugin.SimpleCommands` alone, which backs 24 rows across 12 submenu paths.

**#142's own recommended answer was the one option that makes it worse.** It proposed class × tier
for the spanning classes, and the `× tier` is the error: **20 of the 30 spanning classes hold rows
at more than one tier**, so splitting by tier re-fragments the class it was meant to keep whole.
Scored on tickets and residual pairs:

| unit | tickets | largest | median | residual pairs |
| --- | --- | --- | --- | --- |
| one submenu at one tier, as decided at :141 | 77 | 21 | 4 | **147** |
| class × tier for spanning classes (#142's recommendation) | **96** | 21 | 3 | 22 |
| pure class × tier | 169 | 21 | 1 | 22 |
| **the rule adopted, below** | **106** | 24 | 2 | **0** |

**The rule.** A **class** gets one ticket, covering all its rows at every tier, when either holds;
everything else is one submenu at one tier.

* it appears in more than one `(submenu, tier)` group — 30 classes, and between them the source of
  every one of the 147 pairs;
* **any of its rows is specimen-dependent** — because :141 already conceded *"at the
  specimen-dependent tier a reference is per class"*, and that concession turned out to be the
  clause that sizes the queue. Without it, eleven tickets owe between two and eight purpose-built
  references while reading as a handful of rows: `Image ▸ Stacks @ specimen-dependent` is **10 rows
  and 8 references**, against the one-class-one-reference shape every reference ticket that has
  actually landed (#86–#95) had, each of them a full session of 6–9 sub-tasks.

**A ticket's size is the evidence it owes, not the rows it names.** That is the finding, and it is
what moved the answer from 75 tickets to 106. The row count said the coarser unit was fine and the
reference count said eleven of its tickets were up to eight sessions each. 51 of the 106 are a
single row, which is not fragmentation — it is what one purpose-built reference costs.

**Two evidence bars in one ticket is not a problem, because the bar was never per ticket.** :144-145's
assertion is per row — *"PyFiji's observable on specimen A equals the reference's value for A, and
likewise B"* — and the tier is a **measured property of a row**, so a class ticket holds each of its
rows to that row's own tier. What differs between the tiers is which reference a row is asserted
against and whether a findings doc and mutation pass are owed (:124), both per row as well. The
ticket says which by printing the tier per row, which the query already does.

**A class ticket refuses by name against a mechanism ticket; it does not build one.** This ADR's
own projection already separates them — *"~60 command tickets plus ~20 mechanisms"* — and
`MECHANISM_GAPS` is the mechanism, down to one entry since #145. So the 106 above are command
tickets and mechanism tickets are counted separately.

**Three things the hand-off graph settled, since #146 raised it and left it here.** The class the
*menu* names is not always the class that does the work, so "the class that does the work" was a
third candidate unit. It is not a unit: **70 of the 370 backlog rows hand off, reaching 31 distinct
classes, and only three of those are wanted by more than one ticket** — `ij.plugin.frame.Editor`,
`ij.plugin.BrowserLauncher` and `ij.plugin.frame.RoiManager`. All three are *mechanisms* this map
already tracks. Resolving the label-named half of the graph (`IJ.run("Select None")` names a menu
label, not a class, and resolves through the command table) added exactly one of the three.

**And a shared file is not a shared line, which is worth stating because the fear was the other
way.** 606 cross-group row pairs sit on a shared class; **42** of them reach a common
argument-gated method. It rises to 312 once rows whose whole body is unguarded are counted, which
is the honest number — but `SimpleCommands`, the worst tangle in the graph, is **entirely
disjoint**: 251 cross-group pairs, none sharing a method, because each row is its own `else if`
branch calling its own helper. Separately, shared-module editing is already this repo's norm and
has never conflicted: `executer.py` has been touched by 23 tickets, `image_plus.py` by 12,
`url_opener.py` by 11. #143 fixed the one case that was a genuine conflict, and it was a shared
*line*.

`tools/command_survey.py --pane tickets` is the instrument, and `--check` asserts the two
invariants the unit was chosen for: no ij1 class split across two tickets, and no ticket owing more
than one purpose-built reference. `docs/wayfinder/the-ticket-unit.md` holds the full census.

## What the first class ticket cost, measured (#147)

**The decision above stands and is not edited.** This records what happened when the largest ticket
the unit produced was actually worked, because two of the projections in this ADR turn out to be
sized on the wrong axis.

[SimpleCommands as one owned module](https://github.com/aseeber/PyFiji/issues/147) was the extreme
case of the unit's first clause: **24 rows, twelve submenu paths, both tiers, 91 of the 147
shared-class group pairs.** Outcome: **four rows run, twenty refuse by naming a mechanism.**

**A class ticket's cost is the number of subsystems its arms reach.** Not its rows, and not its
lines: the class is 276 lines, its longest arm is 44 and most are under ten. The twenty rows that
did not land stop the moment they leave the class, at **eight** different mechanisms — a
detached-process launcher, `ij.macro.Interpreter`, a live `ResultsTable`, a non-image top-level
window, a modal message box, `ij.plugin.ControlPanel`, the toolbar's macro-tool slots, and the
Script Editor. The four that landed are exactly the four whose whole behaviour stays inside an
`ImagePlus`. So the predictor is **whether the arm's last call is still in the class**, which is
readable in ten minutes from an `else if` chain and invisible from `--pane tickets`.

This is a **third axis** beside the two :141-149 settled. Rows are inputs, purpose-built references
are output, and *reach* is how far out of the module the work must go before it can finish. Any one
of the three can be right while the other two are off by a factor of five. `--pane tickets` prints
`rows` and `ref`; reach is not a column and probably cannot be one — the hand-off table
(`command-inventory.tsv`'s hand-off column) names the class an arm reaches, not whether PyFiji has
what that class needs.

**A refused row stays in the backlog, so "owned" and "out of the queue" are different
deliverables.** `command_survey.is_built` is `False` for all three of ADR 0018's refusal classes, so
a row lifted from `NotBuilt` to `NeedsMechanism` changes bucket *inside* `BACKLOG`. #147's own
acceptance criteria asked for the class's queue line to disappear and its 91 pairs to go, which
cannot happen while the same ticket says — correctly — that mechanisms are refused and never built.
Measured: the line went 24 rows to 20, the class's pairs 91 to 66, the whole graph's 147 to 123, and
the group count did not move at all. **What a class ticket should be asked for is that no row
answers with the class name**, which #147 delivered for all 24. Map #140's Destination is the
reason the survey is right to keep the twenty: *"refuses with a named, cited ruling that says why no
faithful form exists"* is not what `NeedsMechanism` says.

**And the #106 addendum's finding reproduces inside one class.** Paying the largest mechanism here —
[#158](https://github.com/aseeber/PyFiji/issues/158), which serves seven of the twenty — would leave
**thirteen** rows exactly where they are, on six other mechanisms. (#158 landed: thirteen stayed and
only **four** of the seven left, because three were behind two mechanisms at once and a table keyed
by label counts a row once. So rows-gated is an **upper** bound on what paying a mechanism frees —
the same direction of error this paragraph is about, one level in.) `PlugInFilterRunner` unblocked
105 rows across the map and produced one working row; this is the same shape at 1/5th the scale, and
it is the argument for ranking a mechanism by the rows it *finishes* rather than the rows it touches
([#150](https://github.com/aseeber/PyFiji/issues/150)).

`docs/wayfinder/simple-commands.md` holds the per-row table, the five distinct reasons an empty cell
is empty, and two claims that only measuring settled.

## What the discount is worth, measured on a row whose cells were recorded (#154)

The Decision's fan-out argument is that *"an invariant row needs no new measurement at all; its
evidence is already committed"*, and the discount that follows is a whole reference not owed.
[#146](https://github.com/aseeber/PyFiji/issues/146) was the ticket meant to price it and could not:
its subject turned out to be another class, so any number it produced would have been a class
ticket's wearing a one-row ticket's label. It moved the question to
[#154](https://github.com/aseeber/PyFiji/issues/154), which is three rows and six committed cells.

**38 mutants. The six cells alone kill 25. The whole test file kills 35. Three survive.**

So a measured-but-already-committed cell is worth about **two thirds** of a mutation pass, and the
third it does not reach is not random. Every one of the 13 the cells missed is a **click-path or
mechanism** behaviour, which is exactly the population the #144 addendum describes: an invariant cell
records one arm of two, and the arm it records is the one that accepts every dialog default. In this
class that arm and the user's arm differ by more than a default — `Thresholder`'s
`Calculate threshold for each image` checkbox is *ticked* by default for a click and forced false for
every macro, so the arm a user reaches is one PyFiji **refuses**.

Three consequences for a ticket author quoting the discount:

* **The discount is real and it is not a whole bar.** Two thirds is a good trade for a reference not
  taken; it is not the same as an assertion. A row whose ticket rests on it should expect to write
  tests for the mechanism layer and the click fork regardless, and to budget for them.
* **Two of the 13 were tests that could not fail**, and the pass is what found them:
  `reset_binary_threshold`'s mode term was asserted on an image whose threshold pair was already
  `NO_THRESHOLD`, so resetting and not resetting looked identical; and an argument written by one
  module was asserted by calling another. Both are the twenty-ninth caution's shape — an expectation
  that moves with its subject — and neither is visible without mutating.
* **A cell comparison can also be the thing that finds dead code.** One mutant survived because an
  explicit display-range reset was a second spelling of `ByteProcessor`'s own field initialiser; the
  fix was to delete the line, not to test it.

The three survivors are named in `docs/wayfinder/thresholder.md` §6 rather than chased. Each is
unobservable by construction on every path PyFiji can reach — a dialog default that
`getNextBoolean` discards, a `resetThreshold` four lines above an unconditional `setThreshold`, and a
nested single-threaded unlock. *A mutant no test can reach is a gap to write down, not a test to
invent.*

## What the other arm cost, and the tier that turned out not to be about the specimens (#155)

[#155](https://github.com/aseeber/PyFiji/issues/155) is the re-measurement the #144 addendum owed:
92 named rows, two launches, and ij1's own `Recorder` as the instrument. With a `Recorder` open and
`recordInMacros` set, `GenericDialog.getNextBoolean` writes down `cb.getState()` *before* discarding
it for the macro answer (`GenericDialog.java:1343-1345`), so the recorded `run("Label", "...")` line
carries **the default the plugin passed to `addCheckbox`**. Re-drive with it and the difference from
the committed cell is the fork, measured.

**The scheduling answer holds and gets a number.** 41 of the 92 record arguments the reference's own
options string does not carry; **28 rows' cells cover the click arm and 12 do not**, with 3 more where
the click's options *are* the harness's. So the invariant tier still fans out — and a ticket author
quoting a cell for one of the 12 is quoting a behaviour a click does not produce. The 12 are named in
`docs/wayfinder/recorded-defaults.md` §2, each with the key it is attributed to; three of them are one
finding, because `Make Binary`, `Convert to Mask` and `Apply LUT` all lose their `img.lut` term once a
click supplies `black`.

**The instrument's own limits are the durable part, and there are three.** `IJ.setupDialog`'s two
recording sites sit below its `macroOptions!=null` return, so the Recorder is silent about *Process
Stack?* — and nothing could answer it, because a `YesNoCancelDialog` has no default to accept. It has
a *focused* button, and it is **Yes** (`YesNoCancelDialog.java:63,122-128`), so the arm the reference
does not hold is the one a keyboard dismissal reaches; #155 measured it for the seven by appending
`stack`, and five of the seven differ from the No arm. A filter that reads its dialog only in the
`finalizeRecording` pass records nothing, because `dispose()` runs that pass before `showDialog`
assigns `recorderOn` — though one that re-invokes its own listener afterwards records anyway. And a
row can clear its own default before the widget is built, which is what `Thresholder:69` does to the
sharpest fork in #144's population. **The rule worth carrying: an instrument that reads a default by
running the code that consumes it can only see defaults that code has not already overwritten. Ask
where the default is assigned, relative to where the widget is built and where the value is read.**

**AND A TIER THIS ADR RELIES ON TURNS OUT NOT TO BE ABOUT THE SPECIMENS, FOR TEN ROWS.**
This is the finding #155 did not go looking for, and it is the more consequential one. A tier is
supposed to be a property of the observable *across two specimens*. The re-drive's own control — rows
driven with the reference's own options string, which must therefore land on the reference's own cell
— refused the instrument's first shape and, once the shape was fixed, still missed on eight rows. Add
the four rows where driving **the same specimen twice** moves the observable, and **10 distinct rows
of `command-effects.tsv` carry a cell that depends on run history the precondition does not reset**:
a preference key created only on a first invocation, a singleton window already open, a plugin's own
statics, a window list in a different order.

Four of those ten are tiered **`specimen-dependent` because of it** — `Point Tool...`,
`Brightness/Contrast...`, `Window/Level...`, `Color Balance...` — and the proof is one pass: their
`again` cell reproduces the reference's own pass-b *shape* on the same specimen. Under this ADR a
`specimen-dependent` row owes a purpose-built reference, so those four are being charged evidence
they may not owe.

**What follows for this ADR is a caveat on the tier, not a change to it.** The tiering *rule* stands:
both specimens are driven through the same arm, and the observable is compared after-side to
after-side. What #155 shows is that the rule's input can be contaminated by run order, and that the
contamination is invisible from the table — there is no column for *is this row's cell a function of
its neighbours*. Fixing it means resetting a plugin's statics and its singleton windows in
`reset()`, and `reset()` is the function that produced all 424 cells, so it cannot change without
re-running them. That is a ticket rather than an addendum, and it is filed.

`tools/recorded_defaults.py --check` is the gate: the scope is a query over `macro-fork.tsv`, every
recorded options string is re-derived offline from the committed macro lines (a second
implementation of the extraction the JVM performed), and it fails on any control miss not named with
what differs. `tools/macro_fork.py --rows` carries the measurement in a `redriven` column beside the
source-derived verdict — the `one arm of two` count deliberately does not move, because that column
is what #155's own scope query reads and folding a measurement into it would make the query circular.

## What an empty cell closes on, and the flag that was short by two (#148)

*Added by [#148](https://github.com/aseeber/PyFiji/issues/148). The Decision above stands; what it
leaves open is the case where the evidence it points at **does not exist**.*

:152-155 says an invariant row's evidence *is* the effect reference. For **81 of the 424 rows**
there is no cell to be evidence: the observable is empty on both specimens. `CONTEXT.md`'s
fifteenth caution is that an empty cell is absence of evidence rather than evidence of inertness,
and this reference has already been caught by that shape once. The ruling:

> **A row whose reference cell is empty closes on a per-row `kind` naming *why* it is empty, drawn
> from a closed vocabulary in precedence order, because the discharge differs by kind — and the
> kind is authored from ij1's source, never derived from the cell.**

**The measured split is the part that changes what this ADR can assume.** 39 of the 81 are
`instrument gap` — ij1 did real work no watched key can see — against **29** `identity arm`, 5
`run-order artefact`, 4 `the fork's other arm`, 4 `never measured`, and **0** `true no-op`. So the
cheap option the ticket offered, *a citation plus an asserted-inert argument*, would have closed 39
rows on nothing, and there is no row in the population that does nothing on every input. An
invariant row with an empty cell is **more** likely to be an unmeasured effect than an inert one.

**`NO INSTRUMENT` is short by two, and this is the correction.** :117-123 above calls it *"the one
place a tier is still assigned by reading"* and reads it onto 12 rows. Measured against the same
standard, 14 rows are `outside the JVM`: `Edit ▸ Copy to System` writes the **OS** clipboard
(`Clipboard.java:106` — the watched `clip` key is ij1's internal one) and
`File ▸ Open Samples ▸ Cache Sample Images ` downloads every sample and writes it to disk
(`URLOpener.java:152-183`, 5870 ms and 5270 ms), and both are flagged `OK`. The generalisable half
is the same shape as #144's, one level up: **a flag assigned by reading is short by however many
rows the reader did not think of** — so the flag needs a query beside it, not a re-read.

**And the enforcement is deliberately partial, in the direction that keeps it honest.**
`tools/empty_cells.py --check` asserts presence, vocabulary and population — every row carries a
kind with a citation and a discharge, every kind and sub is in the closed vocabulary, the
population is a derived query with a free control on it, and the asset re-derives. It **cannot**
assert a kind is right, and it prints that on every run. #147 measured why: `Fonts...` and
`Rename...` have identical cells and different kinds, and separating them took reading
`SimpleCommands:65-68` against `:109`. A green check that read as a verified ruling would be the
fifteenth caution committed inside the tool written to enforce it.

`docs/wayfinder/the-empty-cell.md` is the findings doc; `docs/wayfinder/empty-cells.tsv` is the
per-row table with the citation and the discharge in it, so a ticket author meets the kind where
they meet the row.

## What a mechanism's row count is worth, and the landing rule (#150)

[#150](https://github.com/aseeber/PyFiji/issues/150) asked which of map
[#140](https://github.com/aseeber/PyFiji/issues/140)'s 38 mechanisms is paid first, and answered
**`ij.io.SaveDialog`**. Two of this record's terms move, and one of its own earlier addenda gets
its generalisation.

**The ~20-mechanism projection is not the number that was wrong; the *row counts beside each
mechanism* were.** The #106 addendum above already says *"a mechanism's row count is an upper
bound on what building it makes work, not an estimate of it."* #150 measured how loose that bound
is, and found **three separate ways** a per-class name scan miscounts — in different directions,
so they do not cancel:

* **It is blind through a helper.** `Writer.java` contains no mention of `SaveDialog`; its eleven
  `File ▸ Save As` rows reach it at `FileSaver.java:73`. The mechanism gating map #140's own
  *"no image can be saved"* was invisible to a scan for its name.
* **A mention is not a gate.** 276 backlog rows name the modal-message family and **250** name
  only `IJ.error`/`IJ.showMessage` — a notice on a *failure* arm, which `ij.Ij.error` already
  answers by storing `lastErrorMessage` and logging.
* **A class over-counts the arm.** `Options` backs seven rows and one reaches its
  `showMessageWithCancel`; `ContrastAdjuster` backs three and none do.

So the table's largest entry, **263 rows**, is one unconditional click arm — `Edit ▸ Options ▸
Reset... `, the row #148 caught recording an empty cell while arming `Prefs.resetPreferences()` —
and six conditional ones. The 38-row table is therefore ruled a **sketch**: a mechanism's row
count is measured inside that mechanism's own ticket before it is quoted anywhere, and
[#166](https://github.com/aseeber/PyFiji/issues/166) owns the derived table that would make it a
query. `IJ.setupDialog` comes off the list entirely — `ij.setup_dialog` is already transcribed and
**does** set `DOES_STACKS`; its residue is the `YesNoCancelDialog`, so its 85 rows are the modal
box's customers and not a mechanism of their own.

**THE LANDING RULE, and it is an acceptance criterion rather than advice.** *A mechanism ticket
is not done until at least one row that refused before it now runs, with its cell asserted.* The
#106 addendum is the evidence: `PlugInFilterRunner` landed alone, reported 105 rows unblocked and
produced **one** working row, and the other 104 read as done in the queue. One green row is the
cheapest requirement that a mechanism ticket cannot satisfy by overstating itself. Where the
mechanism genuinely unblocks no row today, that is a finding to state in the ticket, not a reason
to drop the criterion.

**What ranks the queue instead.** `tools/command_survey.py --pane mechanism` prints the
**mechanism queue** — mechanisms ranked by the rows that are transcribed and refuse *today*, read
off `executer.MECHANISM_GAPS` rather than scanned out of ij1, because a row that refuses by name
has already had its arm read once by whoever transcribed it. Seven mechanisms over 21 rows, with a
**closed vocabulary** that goes red on a refusal naming a mechanism nobody declared: the mechanism
a refusal names is free text, and a regex-only ranking would drop a newly-named one *silently*.
The queue cannot see the 331 `NotBuilt` rows, and that hole is #166's, not the reading's.

`docs/wayfinder/the-mechanism-queue.md` is the findings doc. It also carries the one **silent**
divergence the sweep found — `maximum_finder.py` clears `use_min_threshold` where ij1 first asks,
and ij1's `thresholdWarningShown` static is untranscribed, so PyFiji always behaves as ij1 does
*after* the first warning ([#167](https://github.com/aseeber/PyFiji/issues/167)). Every other gap
in the 27 rows #150 read is a refusal that names its mechanism; a silent divergence is invisible
to `claim_audit` and to every refusal ratchet, because there is no refusal to audit.

## What an effect outside the JVM closes on, and the flag that was short by three (#156)

[#156](https://github.com/aseeber/PyFiji/issues/156) asked whether the 12 `NO INSTRUMENT` rows can
be measured at all and what the instrument costs. **The instrument every discharge in
`empty-cells.tsv` asked for — sample the process table, or shim `ProcessBuilder`/`Desktop`, and
publish the child's argument vector — cannot be built, and the reason is the JDK's own API rather
than this machine's toolchain.**

A real `SecurityManager` *is* buildable without a `javac`: Javassist generates and loads one, so
:477's "the bundled JDK is a JRE" is not the obstacle it looks like. Armed over the two calls these
rows make, it records this:

```
checkExec(cmd=rundll32)
checkPermission(java.awt.AWTPermission | name=showWindowWithoutWarningBanner)
checkPermission(java.awt.AWTPermission | name=accessClipboard)
```

**The URL is absent and so is the folder.** `Runtime.exec(String)` hands `checkExec` only
`cmdarray[0]`, and `Desktop.open` throws on an AWT permission naming no file — it does not even
reach the `FilePermission("<<ALL FILES>>","execute")` check. **The JVM's only hook is a detector,
not an identifier: it sees that the process left, never where it went.** A process census cannot
beat it either — `rundll32` lives ~150 ms with `process.waitFor()` blocking the JVM through it
(`BrowserLauncher.java:95-100`), and `Desktop.open` on a folder Explorer already shows **focuses
the existing window and spawns nothing at all**, so the row with the census's best case is also the
row it silently misses.

**And recording the resolved argument as a cell would be worse than a rule.** `IJ.getDir("plugins")`,
`"luts"` and `"imagej"` are constants of *this install* and `"temp"`/`"home"` of *this machine*
(`IJ.java:1868-1892`). A committed cell holding them is `menu-geometry.tsv`'s drift hazard again: it
expires when the install moves and blames PyFiji for it. So the ruling is:

> **A row whose effect leaves the JVM closes on the argument it hands the boundary, resolved at
> build time from the accessor the row itself calls, plus a citation for the handoff call. The
> reference records that the row crossed and by which door; it does not record where to, because
> the JVM cannot see where to and the answer would be a property of this machine. The vector is
> asserted on PyFiji's side, under [#158](https://github.com/aseeber/PyFiji/issues/158).**

**#158 built it, and the ruling above needs one word changed: *door*, singular, is two.** The seven
`Show Folder` rows leave through `java.awt.Desktop.open` and the five `BrowserLauncher` rows through
`Runtime.exec` — and the second **waits**, `BrowserLauncher.java:98-100`, ~150 ms, which is what
those five cells record as `ms_b`. `empty-cells.tsv`'s discharge for them asked PyFiji to assert
*"the no-wait property"* while the evidence column of the same cell said it blocks; the discharges
are corrected and `docs/wayfinder/two-doors.md` §2 is the working. The rest of the ruling holds
exactly as written: `ij1/outside.py` records door, resolved argument vector, ij1's own wait
discipline and the line that asks, and asserts them without launching anything.

**The tier column moves, and not on any of the 12.** `showdirImage` is `invariant` only because
both specimens were saved to the same `<tmp>/s.tif` — `IJ.getDir("image")` reads the front image's
`FileInfo.directory` (`IJ.java:1893-1898`), so the row's argument is state-dependent and its two
other arms (`IJ.noImage()`, `IJ.error("No file is associated with front image")`) are unmeasured.
The other eleven resolve to install constants and stay invariant.

**The flag is short by three, and the third one is the finding.** :675 above corrected 12 to 14.
The third is `File ▸ New ▸ System Clipboard`, which **reads the operating system's clipboard**
(`Clipboard.java:99,112-133`) while `Edit ▸ Copy to System` writes it (`:102-110`), and `reset()`
clears only ij1's *internal* clipboard (`ImagePlus.resetClipboard()`). Both cells record
`img.px=…>ef51ed10`, a digest appearing nowhere else in the 424 rows. Reproducing
`getTransferData` (`:157-173`) through `showSystemClipboard`'s `TYPE_INT_RGB` path (`:126-133`)
and the harness's own `stackDigest`, touching no clipboard: specimen A's crop gives `3cbc0a77`,
specimen B's at display range 60000..65535 gives **`ef51ed10` exactly**. **Specimen A's cell holds
specimen B's pixels**, and B's reading reproduces bit for bit, which is the control that makes A's
`3cbc0a77` a reading rather than a guess. The row is `invariant` *because of* the contamination;
corrected it is **specimen-dependent**, and `invariant` is precisely the tier that says no new
measurement is needed. A correct PyFiji would fail it.

**Both existing audits were blind to it, and for the same reason.** `empty_cells.py`'s population
is rows with an *empty* cell and this cell is **full**; `noInstrument` names two classes by hand
and `Clipboard` is not one. **A populated cell is what an audit trusts**, so this is the fifteenth
caution's sharpest instance the reference has produced — one level past :675's, which was about a
cell that was empty.

**The query :675 demanded exists, and the useful finding is that it disagrees with the reading in
both directions.** `tools/outside_jvm.py --check` derives the candidate population by reading
**ij1** rather than the rows — four device doors and the network, each one named API — and narrows
it with a recorded per-arm ruling: **93 candidate rows over 9 classes to 16, of which 2 are
`excluded()`, leaving 14.** Against `empty-cells.tsv`'s authored 14:

| | the query | the reading |
| --- | --- | --- |
| `File ▸ New ▸ System Clipboard` | **has it** | never flagged |
| `Cache Sample Images ` | cannot see it | **has it** |

The second is not a defect in either: that row's door is a **write outside the working directory**,
and a filesystem destination is a runtime value, so every writer in ij1 greps alike. The fifth door
is therefore declared out of reach and its instance named, rather than left implied. `--check` pins
both disagreements, so a third one goes red. **A flag needs a query beside it and the query needs
the flag beside it** — which is the honest form of :675's lesson, and stronger than it.

**And two of this record's own line citations were stale, one of them in four places.**
The paragraph above used to open *":180-183 above calls it…"* and :180-183 is **blank** —
`NO INSTRUMENT` is defined at :117-123. And *"ADR 0014:135's bar"* pointed at the periodic
plumbing sweep; the bar — *"PyFiji's observable on specimen A equals the reference's value
for A"* — is at **:144-145**. That second one was quoted from :473, from
`tools/command_survey.py`, from `tests/test_simple_commands.py`, from
`docs/wayfinder/the-ticket-unit.md` and from #156's own body: **five sites, one wrong
number**, which is #152's `Roi` finding in a self-citation. All are corrected, and the
:117-123 swap was chosen to be the same width as what it replaced so that nothing below it
moved — because this addendum cites :675 by number, and a correction that shifts the line it
is quoted by is the defect it is fixing.

`docs/wayfinder/outside-the-jvm.tsv` is the per-row table,
`docs/wayfinder/the-door-and-the-argument.md` the findings doc, and `CONTEXT.md`'s
hundred-and-third caution the general form.

## What makes a tier a reading of the specimens, and the arm not taken (#163)

*Added by [#163](https://github.com/aseeber/PyFiji/issues/163). The Decision above stands unchanged;
what changes is what a **measurement** of it requires. The #155 addendum said the four contaminated
tiers were a caveat and not a change to this ADR. Measured, that is half right: the rule needs no
change and the harness does, and the harness's defect is smaller and its blast radius larger than
#155 priced.*

**The ruling, in one line: a tier is a reading of the specimens only if the two passes differ in
nothing but the specimen, and the reference's two passes differ in two things.** Pass a is a row's
first invocation in the JVM and pass b is its second, so a row with any first-time-only effect —
a singleton dialog opened, a preference key created, a static cache populated — is tiered on the
invocation count. That sentence reads as a tautology and was not being done, which is the whole of
this addendum.

**The population is bigger than four, and finding it needs no launch.** #155's number was the size
of its own re-drive plan (92 rows of 424). `tools/run_order_tiers.py` screens the committed reference
offline: a differing term is a first-invocation one when it names a window, a preference key or a
dialog (none of which can hold a pixel, a dimension or a range) **and** sits on the a side, and a
tier is unlicensed when nothing else the two passes disagree about was moved by a pass that moved
anything at all. Its `KNOWN` census is the population and no count is written here — read it off the
tool, or off `command_survey.py --pane tier`, where it now prints beside the tier it is about.
`pane_tier` already carried a **floor** (a row that rewrote the same image's pixels cannot be
invariant, so the check may promote a row and never demote one); this is the **ceiling** on the same
axis, and it may say a `specimen-dependent` tier is unlicensed and never that an `invariant` one is
wrong.

**One row's corrected tier is already measured and was sitting unread.** `New Hyperstack...` is
`specimen-dependent` in `command-effects.tsv` and `invariant` in `recorded-defaults.tsv` — the same
row, two launches, two tiers, and the specimens never changed. #155 recorded its `wins=` term as a
control miss and did not notice the tier had moved with it.

**And the `again` control proves the cause without supplying the tier.** The axes are the specimen and
the invocation count; `after_a` is (a, first), `after_b` is (b, second), `again_after` is (a, second).
The cell a tier needs is **(b, first)** and no launch has taken it. So the four are *unlicensed*, not
*known to be invariant*, and any correction that writes `invariant` into the table without that cell
is an assignment — which is precisely what this ADR was written to stop.

### The two mechanisms, and only one of them is what #155 described

1. **The singleton dialog — one missing branch.** `closeEverything` tests
   `w instanceof PlugInFrame` (`tools/command_effects.js:1311`), and `ContrastAdjuster`,
   `ThresholdAdjuster`, `Channels` and `ColorPicker` all extend **`PlugInDialog extends
   java.awt.Dialog`** (`ij/plugin/frame/PlugInDialog.java:9`). They take the `else` branch and are
   `dispose()`d, which never runs ij1's own `close()` — `PlugInDialog.windowClosed` is empty (`:56`)
   and only `windowClosing` calls `close()` (`:32-38`), which `dispose()` does not fire. The class's
   `close()` is the only writer of `instance = null` (`ContrastAdjuster.java:1160-1162`,
   `Channels.java:303-305`), so the singleton survives the precondition and the next invocation takes
   `instance.toFront(); return;` (`:83-84`) and moves nothing. **So it is not true that re-tiering
   needs the precondition to know a plugin's statics**: calling the class's own `close()` clears them,
   and one branch does it for every `PlugInDialog` there will ever be. Two details fall out of the
   same source and both are visible in the table: the three `ContrastAdjuster` rows are three *modes*
   of one singleton, each opening only because the `!instance.getTitle().equals(getTitle())` arm
   closes the stale one first (`:78-82`); and `Channels` reappears across rows because ij1 itself
   tears it down when the channel count changes (`Channels.java:132-143`).
2. **The static preference cache — no bounded fix exists.** `restorePrefs` removes every key the
   startup snapshot lacks and rewrites the ones it has, so the preference *map* is restored and ij1's
   static copies of those values are not — which `command-effects-env.tsv` already said out loud.
   `Point Tool...` writes `.point.size` and `.point.type` on its first invocation and on its second
   finds its own statics already holding what the dialog would set. There is no general way to reset
   every plugin's cached copy of a preference, and `Image Calculator...` is the same family: four of
   its five decision variables are private statics rewritten on every run
   (`ij/plugin/ImageCalculator.java:23-27`).

A third cause is in the census and is not run order at all: the dismisser sweeps every 120 ms, so
`Measure...`'s folder chooser was caught on one pass and not the other. Named separately, because a
census that merged the three would price the repair wrong.

### The decision: one specimen per JVM, and what the arms cost

**Ruled: the confound is structural, and the harness changes to match.** Each specimen gets its own
launch with an identical row order. Every pass is then its row's first invocation *by construction*,
so no branch and no list of statics is needed for the general case; cross-row contamination lands
identically on both passes and cancels in the comparison; and the two rows no bounded reset can reach
are fixed by the same stroke. The `PlugInDialog` branch goes in anyway — it is a defect on its own
terms, and it keeps a single launch honest for anyone re-driving a subset. The `again` pass becomes
unnecessary. The tier moves **out of `command_effects.js` and into a Python reader** joining the two
tables, which makes it a second implementation of nothing rather than the only implementation of
something — the shape `recorded_defaults.recorded_options` already has.

**What it costs, said plainly: all 424 cells are re-measured.** Two launches, and
`docs/wayfinder/command-effects.tsv` is replaced rather than amended. That is the price and it buys
something the census cannot: **the diff against the current table is itself the measurement of the
population at risk**, over all 424 rows and not the 92 or the 10, which is the only honest answer to
*"are these all of them"*. [#185](https://github.com/aseeber/PyFiji/issues/185) owns it.

**The arms not taken, and what each would have cost.**

* **The branch alone, one launch.** Smallest possible change and a citable bug fix. It leaves
  `Point Tool...` and `Image Calculator...` contaminated with no bounded repair available, and it
  leaves `command-effects.tsv` with two provenances — most rows measured under the old precondition
  and a handful under the new — which is the condition every ratchet in this repo exists to prevent.
* **No change at all.** No launch, no re-take, and the ceiling instrument alone. The cost is that the
  table keeps tiers that are measured wrong and every other row on which this control has never
  been run, and that every ticket author must read a caveat before quoting a tier — the arrangement
  [#141](https://github.com/aseeber/PyFiji/issues/141) ruled against, because a caveat nothing reads
  drifts. The instrument is kept in either case; it is the arm that stops being enough.

### The limit this cannot see, and it is the other direction

The screen and the table share one blind spot: a row whose first-invocation effect an **earlier** row
had already spent shows nothing on either pass, so its two cells agree and the tier reads
`invariant`. That is a cell which *understates* the effect a click produces, and it is invisible from
one invocation order however carefully the order is read. `recorded_defaults.CONTROL_MISSES` holds
four measured instances of exactly that shape — the `GelAnalyzer` rows, whose cells are empty in the
reference and carry a `MessageDialog` in a JVM where a different set of rows ran first. One
invocation order is one reading, and #185's two launches do not fix this either: they make the
contamination *symmetric*, which is what a tier needs, and leave the cell as understated as it was.

`docs/wayfinder/the-tier-and-the-second-invocation.md` is the findings doc,
`python tools/run_order_tiers.py --check` the gate, and `CONTEXT.md`'s hundred-and-eighth caution the
general form.

## What the re-take moved, and the confound it installed in exchange (#185)

#163 ruled the confound structural and left the re-take to
[#185](https://github.com/aseeber/PyFiji/issues/185). Two launches, 424 rows each, and the diff
against the old table is the finding — which is what that ruling said it would buy.

### The shape, and the one decision #163 left open

`command_effects.js` takes `PYFIJI_CEF_SPECIMEN=a|b` and drives **one specimen per launch**, so
every pass is its row's first invocation by construction. It records one half of each row and
derives nothing; `tools/command_effects_join.py` reads the two halves and writes
`docs/wayfinder/command-effects.tsv` with the **same 17 columns in the same order and the same
encoding** the instrument used to write itself. That is not tidiness — it is what makes the diff a
diff of measurements, and it left every reader in this repo untouched.

Three columns per half carry the measurement: `obs`, `changed`, and `after_all` — the after-value of
**every** field. `after_all` is not optional: `afterSide`'s union is a function of both launches and
neither knows the other's half, and taking an unchanged field's after-value to be the precondition
would be unsound in exactly the direction that matters, because the precondition is what a
first-invocation-only effect drifts.

**#163 left open whether the JS keeps a copy of the tier logic as a cross-check. Ruled: it does
not.** The two would compute different strings, since the JS cannot see the union any more. The
cross-check is a better shape instead — those three columns are three independent readings of one
snapshot pair, and the joiner refuses on any disagreement, per row per pass. The same idea runs
across the launches: identical labels in identical order, and agreement on `paths`, `klass`, `arg`
and `note`, all of which come from the menu walk — so a disagreement means the two JVMs did not see
the same menu bar, which is a failure a single-launch reference could not have had.
`command_effects_join.py --check` re-derives all 424 rows from the two committed halves offline, so
the derived table cannot drift from its evidence. The reference did not have that property when the
tier was computed inside a JVM and the inputs were discarded with the run.

The `again` pass is spent rather than deleted — it is the measurement that licensed this ruling, and
#163's own finding was that a control isolating a cause cannot supply the corrected reading, so it
is not re-derivable from the new reference either. `stack` is untouched. The two controls stay two
rows and are strictly stronger: each half now comes from a different JVM, which makes them the
cheapest check that the two launches agreed about the precondition. Both agree.

### The sweep was taken twice, and the second run is the reference

The first run lost three rows to a transient `imagej.net` outage — `Cache Sample Images `, `URL...`
and `ZIP...` recorded connect failures instead of fetches, and `URL...` is the **one cold network
cell in the whole reference**, load-bearing for `tests/test_import_url.py`. The network came back, so
the sweep was taken again and the second run is what is committed. All three rows are `OK` in it.

That was worth doing on its own terms, and it also bought the one comparison the headline diff cannot
make. **Comparing the new reference to the old moves the design and the run at once** — which is
#163's confound one level up. Two runs of one design holds the design fixed, so `tools/cell_reproducibility.py`
now reports what a *run* alone moves: **406 of 424 rows reproduce their observable across two full
sweeps of specimen a in separate JVMs, and 18 do not.** Each of the 18 carries a class, and the
classes are properties of what the row reaches rather than readings of its code: the network, a file
the row wrote, a channel outside the JVM, unseeded pseudo-randomness, the desktop, a modal the
dismisser may not see, a race in the harness, and one row that does not terminate.

**Subtracting that census is what makes the headline diff attributable.** 26 rows moved between the
old reference and the new; 11 of them are in the irreproducibility census, so the design moved **15**.
Without the second run those 11 would have read as consequences of one specimen per launch, and three
of them — the noise rows, the screen captures — would have been *believed*.

### What moved, and 398 of 424 rows did not

| | rows |
| --- | --- |
| identical in tier, both cells and both outcomes | **398** |
| tier moved | 12 |
| cell moved, tier held | 14 |
| a per-pass outcome moved | 1 |
| of the 26 that moved, attributable to the **design** | **15** |

Every one of the 26 is attributed, and the 15 are what this ticket did.

**#163's census: nine of the ten rows settled, and the tenth is the interesting one.**
`Point Tool...`, `Brightness/Contrast...`, `Window/Level...`, `New Hyperstack...`, `Measure...`,
`Threshold...`, `Channels Tool...` and `Color Picker...` all read `invariant` now, and
`Make Composite`'s tier stood with its cell cleaned — which is exactly what #163 predicted for it.
`Point Tool...` is worth singling out: #163 priced its mechanism, a plugin's private static copy of
a preference, as having **no bounded fix**, and one specimen per launch fixed it without knowing
anything about `PointToolOptions`.

**The tenth did not settle, and it could not have: `Color Balance...` corrected on the first run and
not on the second, with nothing changed in between.** Its two launches disagree on `dlg` alone, and
whether a 120 ms sweep catches a dialog is a coin. That is a stronger result than either verdict
would have been, and it is why #163's refusal to state the corrected tier was right: a module that
had guessed would have been wrong about this row in *both* directions. The refusal is now a rule in
`run_order_tiers`' docstring rather than a phase of one ticket.

Two rows were also **re-attributed** on the way: #163 read `Channels Tool...` and `Color Picker...`
as the singleton dialog, the first re-take run measured them as the dismisser's poll, and the second
licensed both. A census corrected by driving it rather than by re-reading it.

`New Hyperstack...` is the strongest single check available and it cost nothing to run.
`docs/wayfinder/recorded-defaults.tsv` had already re-tiered it `invariant` — a different
instrument, a different day, a JVM where nothing had opened the Channels tool — and #163 noted that
nobody had read the cell. The re-taken reference now agrees. Neither was changed to make them.

**Two cells that were wrong are now right, and neither was on the census.** `File ▸ New ▸ System
Clipboard`'s cell was full and held pixels the row did not produce; `Edit ▸ Copy to System`'s was
empty *because the OS clipboard already held what it was about to write*. Both are #156's rows, and
#156 derived both digests from source before either was measured — `3cbc0a77` for specimen a and
`ef51ed10` for b. The re-take measures both. `outside_jvm.py`'s ratchet was written to go red at
exactly this moment and did; the correction is retired into a `LANDED` record that still checks.

### The confound it installed, and this is the price

**Giving each arm its own process removes every confound the process holds and none that the machine
holds.** The two launches run in sequence on one desktop and nothing re-establishes the precondition
between them — `reset()` runs between rows, not between launches — so any channel that outlives a
JVM carries launch a's leavings into launch b, **one way only**, because a can never see b.

Measured: launch b's `System Clipboard` opened the image launch **a's** `Copy to System` had just
left. The row now reads `specimen-dependent` for a reason that is neither specimen, where the old
reference read `invariant` because both passes saw the same stale image. One wrong tier traded for
another in the opposite direction. `run_order_tiers.CAUSES` names it `a channel outside the JVM`,
the fix is that the precondition must *normalise* what it cannot clear, and that costs another
re-take — so it is a ticket.
**BOTH HALVES OF THAT SENTENCE ARE WRONG AND THE #186 SECTION BELOW MEASURES IT.** A normalisation
does not survive to the row (#178) and there is no re-take to pay for: the population
of channels that can move a cell is **one**, and it is this one.

### What it does not fix, said before anyone quotes the new table

The direction #163 named is untouched, and was never going to be closed by this. A row whose
first-invocation effect an *earlier* row had already spent does nothing on either launch: its cells
agree, its tier is honest, and its cell understates what a click does. Two symmetric launches make
that contamination cancel *in the tier*, which is what a tier needs, and leave the cell exactly as
understated.

The four `GelAnalyzer` rows are the measured instances, and what happened to them is the clearest
thing the two runs produced. On the first run **all four stopped returning** — blocking for the full
300 s per-command timeout on a modal `IJ.showMessage` the dismisser cannot see, with cells identical
to the old reference's, empty. On the second run only `Select Next Lane` did. So the row's *outcome*
is a coin while its cell is not, and `TIMED OUT` with an empty cell is a **better-labelled unknown
rather than a fix**: `OK` claimed the command did nothing, `TIMED OUT` says the instrument could not
measure it. `cell_reproducibility.CENSUS` holds the three flaky siblings under `a modal the
dismisser may not see`, `empty_cells.OUTCOMES` carries a `TIMED OUT` bucket for the one that landed
there, and `recorded_defaults.SCOPE_LEFT` names it as the row the scope query stopped asking for.

`Insert...` is the fifth instance and the one that makes the mechanism legible rather than
conjectural: its old cell records `dlg=MessageDialog[Stack Inserter]`, so the dismisser *saw and
dismissed* that dialog once. The same dialog, once caught and once not.

**And the honest general statement is that a cell can be irreproducible for eight different
reasons**, all of them properties of the row rather than of this change:
`tools/cell_reproducibility.py` names them and holds 18 rows. A build ticket asserting one of those
cells is asserting a coin flip, and the instrument is what says which cells those are.

## What outlives a JVM, enumerated, and the fix is not a reset (#186)

[#186](https://github.com/aseeber/PyFiji/issues/186) is the ticket the section above hands off to,
and it answers a narrower question than the one it was given. The prescription there — *the
precondition must normalise what it cannot clear, and that costs another re-take* — is **wrong on
both halves**, and the second half is wrong for a reason that has nothing to do with the first.
[#178](https://github.com/aseeber/PyFiji/issues/178) had already refuted the normalisation for the
clipboard by measuring what four launches did to one key. What #186 adds is the population, and it
is smaller than the prescription assumed.

### The floor is the reference itself, and it costs no launch

Each launch's control row — `<no command>`, row 1 — records its whole precondition **before any
command ran**. So the two halves already contain both preconditions and diffing them is the
measurement:

| | |
| --- | --- |
| witnessed fields per control row | 45 |
| fields on which the two launches disagree | **13** |
| explained by the specimen | 12 |
| explained by a channel | **1**, `sysclip` |

Five of the twelve are not asserted to be the specimen, they are **predicted** from the env table's
one line about it: `specimen a  64x64x17 8-bit  sha256/8=249b9eb4` alone fixes `img.w`, `img.n`,
`img.bd`, `img.dims` and `img.dmax`, and two more partially — the 16×16 crop carries the specimen's
bit depth, and `files` carries the specimen file's own digest because `reset()` copies
`SPEC[which].file` to `W/s.tif`. `img.h` is the control that makes those predictions worth having:
predicted the same way, agreed on by both specimens, and therefore **absent from the diff**. The
remaining five are digests and statistics of the specimen's own pixels and each carries the line of
`buildSpecimenA`/`B` that produces it.

So within the witness the leak population is **one**, and it is the key #178 already ruled.

### The predicate is short by two clauses

The ticket states it as *"survives a JVM and a row can write it"*. Measured against the six
channels this desktop has, that selects three things which cannot move a cell. Four conjuncts:

    survives   the value is still there when the next JVM starts
    named      the NEXT launch can name it — a stable path, a singleton, a well-known key
    written    a ROW of the walk writes it, rather than the harness or the launcher
    differed   the two launches actually saw different values

`named` is the one nobody writes down, and it is what keeps `javax.imageio`'s temp files out: each
is a fresh `File.createTempFile` name, so **even a survivor could not be read**. `differed` is the
one that decides a *tier*, because a channel both launches inherit unchanged from before either
started is symmetric and cancels in the comparison.

| channel | survives | named | written | differed | |
| --- | --- | --- | --- | --- | --- |
| the OS clipboard | yes | yes | yes | **yes** | the hazard; #178 owns it |
| the sample cache | yes | yes | yes | no | at a fixed point |
| `java.io.tmpdir` | no | **no** | yes | — | not a channel, twice over |
| the instance stub | yes | yes | **no** | no | the launcher's, and symmetric |
| `IJ_Prefs.txt` | yes | yes | **no** | no | closed at the writer |
| the shared run directory | yes | yes | **no** | no | the harness's, and recorded |

`tools/interlaunch.py` derives that table and `docs/wayfinder/interlaunch.tsv` is it. Three of the
verdicts are worth stating here because each one is a measurement rather than an argument:

- **The sample cache has a fixed point and the row's own write is the normalisation.**
  `docs/wayfinder/samples-cache.tsv` snapshots the directory three times and all three are
  identical across 36 files and 66,067,704 bytes — and the first is taken *before the walk*. So
  `Cache Sample Images `'s empty observable and its `invariant` tier are readings of a **warm
  cache**, not of a download. It rewrites all 36 files anyway, so the channel is idempotent in
  content and not in metadata: a survival test by timestamp would call this a leak and be wrong.
  The launch at risk is the first one on a cold machine, and it is named rather than prevented.
- **`IJ_Prefs.txt` is closed at the writer, which is stronger than any witness.**
  `Prefs.savePreferences()` has exactly two call sites in the whole 1.54p tree and
  `Prefs.resetPreferences()` one; every row reaching them — `Quit`, `Update ImageJ...`, `Reset... `
  — is already `excluded()`, and the exit is `Runtime.getRuntime().halt(0)`, which no quit path
  survives. `interlaunch.findings()` derives the call sites from the tree and asserts each one's row
  is excluded, so **un-excluding a row opens the channel and goes red in the same commit**.
- **The harness's own inter-launch channel is the specimen, and it is the model for the rest.** The
  two halves shared one run directory, so `writeSpecimens()` skipped both specimen files and
  digested what the other launch had left. That channel carries the variable under test and is
  harmless for exactly one reason: **the value it carries is recorded**, in both env tables, and
  they agree.

### Two remedies, and a reset is neither

    closed at the writer     nothing the walk drives can write it
    recorded at the reader   the value is in the table, so a difference is a finding

**And where the record lives follows the channel's grain.** A channel a *row* can write is recorded
per row — `sysclip`, in `after_all`, which is what let #178 read the whole trajectory afterwards. A
channel only a *launch* can leave is recorded once per launch, in the env table, which
`command_effects_join.join_env` already renders as `a: X | b: Y` when the halves disagree. Putting a
launch-level value in `reset()` would run it 424 times to learn one fact.

That gap was real and it was one line wide. The env table recorded `196 keys snapshotted at startup`
— a **count**, which two different files of the same size satisfy equally — so #186's whole change
to the harness is `prefsDigest`, a digest of the baseline beside that count. The generalisation is
`CONTEXT.md`'s hundred-and-thirty-eighth caution: *a witness that records a change cannot witness
the state it changed from*, and `prefs` is the instance — it reports what moved since the snapshot,
so it reads `-` at both control rows however far apart the two files were.

**The caution's weaker shape — a witness that records a size — has an escape the delta does not,
and [#219](https://github.com/aseeber/PyFiji/issues/219) took it rather than buying a second
digest.** `props=378` is blind to a replacement only if something can replace an entry, so the
answerable question is which rows can, and over the pinned tree none can: `ij.Prefs.props` is
written at three sites, all three `IJ_Props.txt` arriving through `Properties.load`, and no call
site of `Prefs.load` sits behind a row. So that column keeps its size and pays a citation instead,
`interlaunch.py`'s ten `props-*` clauses hold the emptiness, and the rule for the next one is
**derive the population that could move the thing before building the instrument that would watch
it** — the digest here would have been apparatus in front of evidence.

### No third re-take, and one acceptance criterion cannot be met

**No.** The only thing #186 changed in the harness is one env row's text, and no cell reads the env
table, so the committed halves stand. The digest fills itself on the next drive, which is
[#209](https://github.com/aseeber/PyFiji/issues/209)'s and was already owed.

And #186 asked for something that cannot be had: that `System Clipboard` and `Copy to System` both
carry a cell that is *a reading of the specimens*. `Copy to System`'s already is — `3cbc0a77` and
`ef51ed10`, both predicted from source by #156 before either was measured. `System Clipboard`'s
cannot be, because the row has no input the harness chose and the only way to give it one is to
write a known value to the operator's clipboard, which #156 put to the human and the human refused.
So the cell stays a reading of the desktop, the tier stays `specimen-dependent`, and
`run_order_tiers.KNOWN` is where a reader meets that — with `UNCONTROLLED` now a **derived**
population of one rather than an authored one, asserted equal to `interlaunch.HAZARD_KEYS` so
neither can drift alone. What a build ticket should assert on the four rows carrying the key is
[#188](https://github.com/aseeber/PyFiji/issues/188).

## The derived reach table does not exist, and the ranking question is closed (#166)

The #150 addendum above ruled the 38-mechanism table a **sketch** and left
[#166](https://github.com/aseeber/PyFiji/issues/166) owning *"the derived table that would make the
ranking a query"*. #166 built six readings of that question and the answer is that **there is no
such table**: reachability over ij1 is a *constant function*.

**The measurement, in three numbers over the same 422 rows and the same seven mechanisms.** A
transitive class-level closure rules out **zero** rows for every one of the seven. A per-method call
graph rules out **one**. The same graph with per-statement guards on the row's own argument rules out
**two**. The cause is one fact about ij1: 352 classes hold a single strongly-connected component of
**288** with `ij.IJ` inside it, so the closure of almost any class is almost the whole tree.

**And the reading that appears to discriminate is measuring itself.** An earlier draft of the same
walk — before it grew constructor spans, one-line method bodies and inherited entry methods — ruled
out up to 55 rows of 422 and looked like a working instrument. Adding those three took it to two. So:

> **A static walk's apparent discrimination is a measure of its own incompleteness, not of the
> program's structure.** A reachability table that *does* separate the mechanisms is evidence about
> the tool.

That is kept as a column (`partial`) rather than a sentence, and asserted as an inequality, so it
cannot go stale into a claim nobody re-derives. `CONTEXT.md`'s hundred-and-twelfth caution.

**What replaces the table, and it is this record's own existing rule.** The landing rule and *"a
mechanism's row count is measured inside that mechanism's own ticket before it is quoted anywhere"*
already say where the gating answer lives. #166 adds only that the answer is **authored** there and
cannot be derived anywhere — and that its *citation* can be: the `guarded` walk reproduces four of
#150's five hand-written per-arm citations from source alone, `FileSaver.java:73` among them,
character for character, on a row whose class names `SaveDialog` nowhere.

**The fifth is why the verdict stays authored.** #150 read `ij.plugin.frame.ContrastAdjuster`'s three
rows as reaching **zero** modal questions, because both sites are `case APPLY` — a button inside a
window that has to exist first. Every reading reports a path at three hops, and `Edit ▸ Options ▸
Reset... `, which genuinely is gated, sits at two. No depth cap separates them, because the site is
guarded by **state** and a call graph cannot see state. `tools/mechanism_reach.py --check` asserts
that disagreement, so a future walk that reproduces the zero turns the check red instead of quietly
looking like progress.

**So the ranking question is closed rather than answered, and the ticket queue is unaffected.** ADR
0014's ticket unit was never the mechanism; `--pane mechanism`'s queue — mechanisms ranked by the
rows that are transcribed and refuse *today* — remains the only ranking, its blind spot over the
`NotBuilt` rows is **not** closable by derivation, and a mechanism ticket still pays for exactly one
mechanism and still owes one green row. `docs/wayfinder/the-mechanism-reach.md`;
`tools/mechanism_reach.py --witness "<label>"` is where a mechanism ticket's author starts.

One question graduated rather than closed: the only reading that discriminates is the one that stops
at PyFiji's own transcription boundary, and it is wrong because a transcribed method can still need
the mechanism one call further down — `FileSaver.saveAsTiff` is transcribed and
`FileSaver.getPath` is where `ij.io.SaveDialog` is met.
[#193](https://github.com/aseeber/PyFiji/issues/193) owns that, and it is a question about the port
rather than about ij1.

## One mechanism name, two mechanisms — and the one the queue cannot see (#167)

The #150 addendum above set the **landing rule**: a mechanism's row count is the rows that run
the day it lands, and the gate is authored inside the mechanism's own ticket. #166 then closed
the ranking question by measuring that no query can derive the gate. Both took the queue's
*names* for granted. [#167](https://github.com/aseeber/PyFiji/issues/167) is about the names.

**`--pane mechanism`'s *"a modal message box"* covers two classes, and only one of them is a
mechanism.** `ij.gui.MessageDialog` — a raw modal `java.awt.Dialog` reached through
`IJ.showMessage`, with no macro escape — is genuinely absent, and is the single row the queue
counts.

> **AMENDED BY [#509](https://github.com/aseeber/PyFiji/issues/509), 2026-10-02 — and it is a
> *third* direction the input was wrong in.** The clause *"reached through `IJ.showMessage`"*
> is where the error lived for six tickets: the class is absent, and the method that would
> build it has an `ij==null` arm (`IJ.java:816-817`, javadoc `:803`) that a headless PyFiji
> takes. So the queue was also over-counting by **six rows** across two names — four under
> this one and two more under `ij.gui.ProfilePlot`, reached through the same `GelAnalyzer.show`
> — and every one of them ran with no dialog built. The single row the queue counts today is
> `Open Next`, through `ij.gui.YesNoCancelDialog`, whose constructor has no such arm. The
> landing rule is still unchanged; what #509 adds to #167's lesson is that **a mechanism name
> can be wrong about the boundary between a class and the method that reaches it**, and the
> queue cannot tell, because a `MENU_GAPS` value is free text. `the-headless-message-box.md`. `IJ.showMessageWithCancel` is four lines over a `GenericDialog` PyFiji has had since
#86 (`IJ.java:876-881`), and was **never in the queue at all**: it lived in three modules'
docstrings as prose. Measured off ij1 under `jjs`, it answers **OK** under macro options with
nothing shown — `docs/wayfinder/message-box.tsv`.

So the landing rule is unchanged and its input was wrong in two directions at once. The queue
under-counted by 29 rows' worth of exposure (rows on the 20 classes that call this one) and
over-counted the mechanism's difficulty to zero minus one `java.awt.Canvas`.

**The evidence-tier consequence is about what counts as a claim.** ADR 0014 has tiers for
what a *cell* is evidence of, and #145's caution says a refusal is a claim nothing tests until
a ticket pays it. #167 adds the tier below: **a prose absence is not a claim at all.** `claim_audit` reads every module and audits gaps that name something built; a gap that
was never entered has nothing to audit, and the row runs. `Find Maxima...` took one arm of an
unasked question for two tickets while every ratchet read green, and it was found by a hand
sweep.

Two rules follow, and neither needs a new tier:

* **A mechanism name in `MECHANISM_NAMES` is a claim about a *class*, and a name that spans
  two classes cannot be ranked.** `tools/mechanism_reach.py`'s `QUESTION_SITES` already holds
  both sites separately, which is the vocabulary; whether the queue's name splits is
  [#194](https://github.com/aseeber/PyFiji/issues/194).
* **Where a refusal fires is a decision of the same kind as what it names.** `add_message`
  refused a multi-line message at build time for a *height* that, under macro options, is
  never computed — so the absence was correctly named and incorrectly placed, and it refused
  all three of ij1's multi-line messages on the arm where ij1 shows nothing. Moved to
  `layout`, above the measurer.

The population question — how many other rows take an arm of an unasked question in silence —
is [#195](https://github.com/aseeber/PyFiji/issues/195), and it is the first half of
`CONTEXT.md`'s hundred-and-thirteenth caution.

## What replaces a cell that is a sample, and the unit is the term (#188)

[#186](https://github.com/aseeber/PyFiji/issues/186) closed the question of what one launch hands
the next. [#188](https://github.com/aseeber/PyFiji/issues/188) is the question one level in: of the
424 cells this reference carries, **18 cannot be measured twice** —
[#185](https://github.com/aseeber/PyFiji/issues/185) drove specimen a's full sweep twice in
separate JVMs and `tools/cell_reproducibility.py` diffed them — and a build ticket transcribing one
of them is transcribing one draw, while a ticket that skips the cell has no evidence at all. The
ruling is `tools/sampled_cells.py` and `docs/wayfinder/sampled-cells.tsv`.

### The row is the wrong unit, and that is most of the answer

The census answers one question per row: *did this row's observable reproduce?* A row's observable
is a dozen terms. Told only *this row is a sample*, a build ticket asserts nothing; told *the term
`files` is a sample and the other five are states*, it asserts five sixths of the cell.

Naming the terms cost no launch and no new artifact. The census commits `run_one_obs` in full for
every differing row, `command-effects.a.tsv` holds the second run, and both are the `k=before>after`
encoding `command_effects_join.parse_terms` already reads — anchored on a key list and proved by
re-encoding the decomposition twice, cutting at the earliest marker and at the latest. The census's
`fields` column reads *"same fields, different values"* for **12 of the 18** because it compares the
`changed` name sets; all 12 have their terms named now, and no cell refused a parse.

### Which side of the term moved, and four of the eighteen reproduce their effect

A term is `before>after`, so a moved term has four shapes and they do not mean the same thing:

| side | what it means |
| --- | --- |
| `after` | both runs hold the term and the after-values differ — **the row's effect is a draw** |
| `precondition` | the after-values are identical and the befores differ — **the effect reproduces** |
| `appeared` / `vanished` | one run holds the term and the other does not |

**Four of the eighteen reproduce their effect exactly**, and each is a witness of the wrong kind
rather than a row that cannot be measured:

* `Copy to System` puts the same `image:16x16:3cbc0a77` on the clipboard on both runs. It is in the
  census because its *before* moved from `text:df8a414f` to `text:404dd7b1` — the previous launch's
  clipboard, which is exactly what #186 ruled **recorded rather than reset**. So this is
  `CONTEXT.md`'s hundred-and-thirty-eighth caution one level up: the census compared a delta where
  the value was what it wanted.
* the three `GelAnalyzer` rows — `Plot Lanes`, `Re-plot Lanes`, `Label Peaks` — have a
  byte-identical observable across the two runs. It is empty both times. What moved is the
  **outcome**: `TIMED OUT` on run one, `OK` on run two. `cell_reproducibility.fingerprint` is a
  digest of `outcome + obs`, so a moved fingerprint cannot say which member moved, which is the
  hundred-and-fortieth caution.

Run one's outcome is not committed as a string. It did not need to be: the digest is over
`outcome + "\x00" + obs`, `obs` **is** committed for a differing row, and the outcome vocabulary has
six members — so the digest inverts, and it inverts uniquely for all 18. That is how the census's
own prose about three rows timing out and returning became a derived column, and how
`Cache Sample Images `'s run-one `TIMED OUT` — 308 s of connect timeouts — got named at all.

### Ten tiers are a coin, seven survive, and one is already withheld

ADR 0014 charges evidence against the tier, and `command_effects_join.join` computes the tier from
the **after** side: `invariant` iff the two specimens' `after` cells agree over the union of their
changed names. So a tier is a coin two ways, and both are derivable rather than argued:

1. **A drawn term decides it.** Drop the terms whose after side is a draw and ask whether anything
   is left that made the two halves disagree.
2. **The outcome crosses the tier gate.** `TIERED` gates on the outcome, so a row that read
   `TIMED OUT` on one run and `OK` on the other would have had **no tier at all** had the other draw
   landed. Four rows crossed: `Cache Sample Images ` and the three `GelAnalyzer` rows.

| | count |
| --- | --- |
| tiers a draw could have flipped | **10** |
| tiers that survive the row's own irreproducibility | **7** |
| tiers the reference already withholds | 1 |

The discriminating pair is `ZIP...` against `Jpeg...`: same class, same drawn term (`files`), and
only one is a coin — `ZIP...` is decided by `files` alone while `Jpeg...` differs on five further
terms and none of them is a draw. A verdict keyed on the class, or on the term's name, would give
those two the same answer and be wrong about one of them. `Copy to System` is in the seven, and
**only because the tier reads the after side**: on the whole term it looks at risk and is not.

### The tier is recorded, not withheld

#188 offered withholding the tier for a row in this census and called it the sharpest option and the
most disruptive. **Refused, on the measurement.** It would erase a tier that survives for 7 of the
18 and put a third value in a column every reader in this repo branches on, to say something a
column beside it says better. The reference already withholds a tier — six rows carry the empty
string, and the rule is the *outcome* rather than the reproducibility — so the third value exists
and its meaning is taken.

This is #186's remedy at one more level. A channel that cannot be closed is **recorded at the
reader**; so is a tier that cannot be trusted.

### Five discharges for eight classes

#188 asked how many answers the eight classes need and said finding out was most of the work. It is
**five**, and the split is not by class — it is by **whose sample it is**. The class names the
channel the difference came through and is silent on whether the row drew or the instrument did,
and the discharge follows the owner.

| discharge | rows | what a build ticket asserts |
| --- | --- | --- |
| `the argument at the boundary` | 9 | the call and its parameters plus the citation, never the value — #156's ruling, reused verbatim |
| `the row's other terms` | 3 | every other term of the cell, excluding the named one **by name** |
| `the after-value` | 1 | the after side, because it reproduces; the census flagged the precondition |
| `nothing until a mechanism lands` | 4 | nothing, and the mechanism ticket is named |
| `the cell, and it is already corroborated` | 1 | the whole cell as committed, and the test that reproduces it |

`a channel outside the JVM` is the class that proves the split is needed: it holds `Copy to System`,
whose effect reproduces, and `Home`, which **never touches the clipboard at all** — the *harness's*
probe of it threw `IllegalStateException` on one of the two runs. Same class, same term, opposite
discharges.

The corroborated row is `URL...`, and it is the surprise. The network decides *whether* that row
runs — run one opened nothing, so 21 terms appeared or vanished at once — and not what it produces.
`img.px=f4413661` and `img.lut=256:fbb5900f` were computed inside a running Fiji from its own
download, and `tests/test_import_url.py` reproduces both from the bytes: a second computation of a
deterministic function, not a second reading of one draw. What a ticket may not assert about that
row is that it succeeds.

### Seeding is refused because ij1 already seeds where it wants to

#188 named three candidates for making a row reproducible instead of ruling on it. Two are answered
from the pinned tree with no launch.

**Seed the `Random`: no, and a port that did would be unfaithful.**
`ImageProcessor.setRandomSeed` has two callers in the 1.54p tree — `ij/macro/Functions.java`, inside
`random("seed", n)`, and `ij/plugin/Benchmark.java:41-43`, which seeds `12345`, creates its 16-bit
noise image, and clears the seed again. **`Benchmark` is a row of this reference, it reads
`invariant`, and it is absent from the census**: a row whose pixels are pseudo-random and whose cell
reproduces, because ij1 seeded it. ij1 does not seed the three `Noise` rows. `noise()` also clears
the seed after one use, so it could not cover a stack even through the macro fork — which is the arm
ADR 0014's #144 addendum ruled the reference does not measure — and `SaltAndPepper` has no seed path
at all, its `Random` being a field initialiser. So the irreproducibility is ij1's own design and the
discharge is the faithful answer rather than a workaround. (A bare grep for `setRandomSeed` reads a
third file: `ij/measure/Minimizer.java` declares a method of its own by that name. The derivation
asks for the qualified call and the false positive is named rather than silently dropped.)

**Normalise the clipboard: already refused twice, and now measured unnecessary.** #156 put it to the
human and the human refused; #178 measured it unreliable. And `Copy to System`'s after side
reproduces while `Home`'s difference is the probe, so there is nothing left for a normalisation to
buy.

The third — draining the window-focus race before the snapshot — is a harness change nothing here
can measure offline. It is left open and it is not on the critical path: `Orthogonal Views`' tier
survives, on `titles`.

### The ratchet is a literal grep, and the whole design is which literals

A cell's value is a literal — an 8-hex digest — so the check that fires when a build ticket asserts
one is a grep. Every drawn value is 32 literals and grepping for them hits 957 lines, because
`249b9eb4` is the specimen, `ff14f723` is `o.tif` and `e3b0c442` is the digest of the empty string.
Subtracting every value that is somewhere a state leaves 19 and **two live hits** — and both are
`URL...`'s, in the two files that corroborate it. A check that flagged the best assertion in its own
subject matter is a check that gets switched off, which `claim_audit`'s docstring already priced.

So the population is the drawn values of the rows discharged `the argument at the boundary`
**only**: **15 literals, 0 hits today**. It caught one file on its first run —
`tests/test_sampled_cells.py`, which had spelled a digest to prove the population was
right. The fix was to derive the value from the census rather than type it, and the
exemption nobody added is the point.

### What this does not do

Bound the census from above. Two runs bound it from below, and the
obvious tightening is **refused by measurement**: 116 of the 158 specimen-dependent rows have a tier
decided only by terms this census proves are a draw *on some other row*, because `img.px` moving
under `Add Noise` says nothing about `img.px` moving under `Smooth`. The risk is carried by the
cause and a cause is a property of the arm, not of the term — so a per-term watchlist would flag 73%
of the table and mean nothing.

### Something bounds it from above, and the ceiling is four rows (#220)

[#220](https://github.com/aseeber/PyFiji/issues/220) took the paragraph above at its word.
A per-*term* watchlist is refused there because the risk is carried by the **cause** and a cause
is a property of the arm; so the ceiling is eight per-cause screens, one for each of
`cell_reproducibility.CLASSES`. `tools/cause_bounds.py` and `docs/wayfinder/cause-bounds.tsv`:
each cause's candidate population derived from a committed table or from the pinned tree, a
predicate narrowing it to the rows that can reach the cause, and what that leaves once the
census's 18 are subtracted.

**Three of the eight predicates keep exactly the rows two runs already caught and nothing more.**
Read the figures off the tool; what a ticket needs from this section is the shape. The whole
in-scope answer to *what two runs missed* is **four rows** -- `Capture Image`, `Stack to Images`,
`Select Next Lane` and `Neuron (5 channels)` -- and **two of the four needed no measurement at
all**: `docs/wayfinder/unreset-channel.tsv` has held `Neuron (5 channels)` since #178, in half
**b**, which is where a census comparing two runs of specimen *a* cannot look, and
`Select Next Lane` is this reference's own second `TIMED OUT` row. The gap between the floor and
the ceiling was never mostly unknown rows. It was one unmade join.

**`Capture Image` is the fourth and it is a correction rather than a finding.** The first version
of `cause_bounds` dropped it, on the reading that `ScreenGrabber`'s `image` arm goes to
`captureImage()`, *"which reads `IJ.getImage()` and constructs no Robot"*. `captureImage()` spans
`ScreenGrabber.java:57-87` and constructs one at `:78`, over the screen rectangle the active image
window's canvas occupies. The reading stopped at `:60` and generalised from where it stopped. Two
things follow for anybody writing the next one of these: a scan that counts **classes**
(`robot_classes()` was right) cannot see a wrong split **inside** one, and the module's own control
clause could not catch it either -- `keeps` scores a predicate against rows the census already
caught, and this was a row it never caught. `ADR 0014`'s own standing lesson applies to the tool
that enforces it: prefer measuring to reading, and read to the end of the method.

**Two of the four tables #220 named measure something the cause only shares a word with**, and
that is the transferable finding. `the desktop` in the census is
`java.awt.Robot.createScreenCapture` and in `outside-the-jvm.tsv` it is `java.awt.Desktop.open` --
starting a file browser. Neither row the census caught under that cause appears among the 24 rows
the ticket sized it at. `a channel outside the JVM` is the mirror: the seven `door=clipboard` rows
are the rows that can *write* the channel, and the rows at risk *from* it are every row the
harness probes, because `sysclip` is in the snapshot map. Sizing a cause off a column that shares
its noun is how a population comes out two orders of magnitude wrong in **both** directions at
once.

**And the narrowing that was already committed scores both known answers `no`.**
`outside-the-jvm.tsv`'s `reaches` column is the obvious step-2 predicate for `the network`, and
both rows the census measured under that cause read `reaches=no`. Neither reading is wrong:
`outside_jvm` greps five named APIs *inside the row's own class*, and `URLOpener`'s network exit
is one call out, in `ij.io.Opener.openURL`. So the column is sound about the door it names and is
not that question's predicate. This is #223's finding on an unrelated census and an unrelated
table, hours later the same day, which makes it the general shape rather than one tool's slip: **before shipping
a bound, run it against the answers you already have.** Both tickets found theirs that way, and
in both the bound would have looked derived and been false.

The real predicate for that cause is one call out and one table over: `Opener.openURL` calls
`openCachedImage` *before* it opens a URL, and `docs/wayfinder/samples-cache.tsv` reads that cache
back complete before the walk began. Every sample row short-circuits; the two that cannot are
`Cache Sample Images `, which downloads with no cache check, and `URL...`, whose dialog default is
`clown.gif` while the cache holds `clown.jpg`. Those are the two.

**One predicate is weak and the module says so before anybody quotes it.** The writer screen was
found *from* its three known rows rather than checked against them, and it returns exactly those
three. #220's own looser predicate keeps 18 of the same 19 candidates, so what is actually known
there is a bracket -- 0 to 15 -- and the tool publishes the tight end while printing the loose one
under `--loose`. A predicate fitted to its control is worth less than one that survived it.

**`DISCHARGES` was NOT extended, and that was the decision #220 held.** Giving each surviving
candidate a discharge was the middle of the three options the ticket costed. It is refused: a
discharge says *what to assert instead*, and all five are grounded in something the two runs
measured about that row. An unwitnessed row has no such thing, so a sixth value would be a reading
wearing a measurement's column. The rows are named in `cause-bounds.tsv`'s `missed_labels`
instead, and a build ticket transcribing one is told the cell is **unwitnessed** rather than that
it is a sample. A third sweep was refused too, and by the arithmetic above: it would re-measure a
population the predicates have already excluded.

## What a static a row writes does to a later row's cell, and it is not a column (#189)

`docs/agents/measuring.md` had carried the rule since #163, written before any instance existed: *a
reference row whose plugin keeps its decision in a private static needs that static as a column, per
pass.* This ADR already named `ij.plugin.ImageCalculator`'s four (`title1`, `title2`, `operator`,
`createWindow`) as the case it was written for. #185's re-take produced the first *measured*
one, and measuring it **refuses the rule's remedy**. `tools/static_writers.py` and
`docs/wayfinder/static-writers.tsv`.

### The measurement, and it reproduces from the bytes

`Image ▸ Type ▸ 8-bit` on the 16-bit specimen:

| | `img.px` | `img.dmin` | `img.dmax` | input |
| --- | --- | --- | --- | --- |
| the replaced reference | `95e1f19c>e7290977` | `60000>0` | `65535>255` | `95e1f19c` |
| the committed reference | `95e1f19c>1bffa7ef` | `60000>0` | `65535>255` | `95e1f19c` |

Same input, same display range on both sides of the conversion, different output. Every step
between the two is arithmetic — `buildSpecimenB` is 16 stated formulas, `reset()` edits one pixel,
`stackDigest` is sha256 over the slices' bytes, and `StackConverter.convertToGray8` reads the
display range **once** and calls `TypeConverter.convertShortToByte` per slice — so **which value
of the flag produced which digest is answerable with no Fiji**. `ImageConverter.doScaling` (`:15`,
`private static`, initialised `true`) is the flag, and the model lands on both committed values:

    doScaling=true   ->  e7290977     the replaced reference
    doScaling=false  ->  1bffa7ef     the committed one

It lands on the committed *input* digest too, which is the control that licenses the other two: a
model wrong in a way that cancels reproduces neither. And the committed cell is a **blank white
stack** — the unscaled arm clamps every value over 255, specimen b has none under 60000, and
`1bffa7ef` is the digest of 98 304 bytes of `0xFF`.

### The write and the read were in different JVMs

`Edit ▸ Options ▸ Conversions...` is table row 130 and `8-bit` is 145, so the obvious reading is
*fifteen rows earlier in the same sweep*. It is wrong. The replaced reference's env table records
**132 rows already recorded before this launch** — the two controls plus 130 labels — so the launch
that measured `8-bit` began at table row 133, skipped `Conversions...` as done, and carried the JVM
default. Both halves of the current reference record **0** there, which is what makes their cells
one JVM's.

So the value a cell records can depend on where a multi-launch sweep happened to break, which is not
a property of the row, the specimen, or the run order. `CONTEXT.md`'s hundred-and-forty-second
caution.

### The exposure is one row, and the subtraction is a committed table

That boundary is a natural experiment nobody designed: 292 rows measured under two values of every
static written before it, same specimen, same precondition, same order. Ten pixel cells moved
between the references. Nine are already named by `cell_reproducibility`'s census of cells that do
not reproduce across two sweeps of one specimen — three to ij1's unseeded `Random` (#188), two to
a desktop capture, the rest likewise. **Residue: one.** None of the nine had to be argued away by
hand, and the residue's attribution is by construction rather than by elimination, because the
arithmetic names the flag.

### The population, and why it needs no reachability

#189 asked whether to wait on #164 and #179, which are open against `arg_reach`'s soundness. It does
not have to: the reference's own `klass` column names the class each row sends to, so the write side
is a scan of *named* files. Three narrowings, each a count:

| | |
| --- | --- |
| checkbox writes to a `static boolean`, over 38 row classes | 111 |
| of those, the **identity** — the target already defaults to false | 85 |
| writes that change something | 26 |
| writes that outlive the row that made them | 11 |
| covered by the natural experiment | 2 |

**Two of those numbers went DOWN with [#223](https://github.com/aseeber/PyFiji/issues/223), and
the two rows that left were never writes.** `Thresholder.java:183-184` assigns to method-*locals*
declared at `:166-167`, which shadow the private statics of the same name; the compiled class
carries one `putstatic` in `<clinit>` and no `getstatic` at all. Both had been among the eleven the
census called `unmeasured`, so a sixth of that population was an artefact of the scan rather than a
gap in the evidence — and a census is least likely to notice a count that falls. `static_writers`
now runs a shadow check and pins the two sites it removes.

**Three of those numbers moved, and this table carried the third wrong for two tickets.** #223
corrected the two rows it had moved and left the row *above* them reading `113`: the two shadowed
sites come out of the total as well, so the top row has been `111` since that commit. Nothing could
see it. The other four figures were pinned in `static_writers.PINS`; the total was printed by
`report()` and pinned nowhere, so this table was the only place it was written down and this table
is prose. [#233](https://github.com/aseeber/PyFiji/issues/233) corrected it, added `writes` to
`PINS`, and made the table itself the oracle: `adr_figures()` reads all five rows back out of this
file and `findings()`'s `adr` clause compares them to the scan, so the next figure to move here
cannot move quietly.

A `getNextBoolean` under macro options reads `false` for every box (`GenericDialog.java:1340-1354`),
and every other `GenericDialog` reader returns the widget's own text — so **checkbox-only is an
argument and not an omission**. What the scan cannot see is named in the module: one level deep, the
click arm, Fiji's jars, and a write with no checkbox (`HAND_WRITES`).

### `unmeasured` was a verdict about the evidence, not about the write (#223)

Eleven of the escaping writes carried that one word. #223 asked what each owes, and the answer
split it four ways rather than tightening it:

- **two were not writes** (the shadowing above);
- **three were already measured, in the writer's own cell** — `GelAnalyzer.java:160-162` folds its
  three flags into one integer and `:165` does `Prefs.set("gel.options", options)`, which the
  reference records: row 363's own cell reads `prefs=(+.gel.options=0)`, and that `0` *is* the
  three flags;
- **six are ruled by hand**, in `static_writers.AUTHORED`, because the obvious derivation is
  refuted below;
- and every verdict now carries a second axis, `holds`, saying whether it is a property of the
  application or only of this sweep.

**The derivation #223 proposed is refused by this census's own control**, which is the finding
worth carrying out of that ticket. The bounded question was *which later rows' classes name the
field, one level deep*. It returns **zero** for `ImageConverter.doScaling` — the write proved above
to have moved a cell 292 rows downstream — and zero for `Printer.center`. `doScaling` is a
`private static` read through `getDoScaling()`, so no file names it and no scan for the name can
find a reader. A bound that scores both known answers as unreachable is not a bound, and shipping
it would have traded `unmeasured` for something worse: a derived-*looking* claim that is false.
The `named_by` column keeps the reading visible, including its zero.

**And nine of the eleven verdicts, reviewed adversarially, stated a property of the application
where only a property of this sweep had been shown.** One is closed under any row set
(`HyperStackConverter.splitRGB`, whose only reader is a re-invocation of the writer's own command);
the rest turn on menu order or on the sweep's single specimen. That is why `holds` is a column and
not more verdict values — it applies to the fifteen `confined to its own row` rows too, whose scope
is decided by how many labels their class happens to have *in this reference*.

### Three refusals

**A column per static: refused.** It costs a third re-take, because a new snapshot key restates
`after_all` on all 424 rows, and it buys a value a build ticket must not build against. Recording
`doScaling=false` beside a blank white stack makes the cell legible and leaves it unusable: a
transcription reproduces what a **click** does, and a click has `true`. This applies to
`ImageCalculator`'s four as much as to this one — the paragraph above that named them wanted the
wrong instrument.

**Withholding the cell: refused, for the same reason #188 refused withholding a tier.** The row's
evidence is not this cell. ADR 0014's own rule is that a `specimen-dependent` row owes a
purpose-built reference, and `Image ▸ Type ▸ 8-bit` has one: `docs/wayfinder/convert-reference.tsv`,
23 plane digests from milestone 1, taken at the flag's startup value.

**"Unbounded" was a description of not having counted.** #163 priced resetting the statics as
unbounded, and that is true of *every plugin's cached copy of a preference*. The set that matters
is the statics a **driven row** changes, `reset()` already restores one class's by reflection
(`resetWindowCascade` over `ImageWindow`'s `xbase/count/xloc/yloc`), and the table above is the
size. So the fix is a reset at the precondition, and it costs a re-take.

**And it must not ride #209's.** The first draft of this paragraph said to bundle the owed
precondition changes into one drive, which is wrong for this one: #209's re-take *is the
measurement of what the dismisser fix changed*, and a drive carrying two precondition changes
cannot attribute a moved cell to either. A reset landing beside it destroys the control it exists
to be. So it is a drive of its own, after that one, and the cost is stated rather than optimised
into somebody else's measurement.

### And two rows the ticket named are refuted

#189 read `Plot Profile` and `Analyze Line Graph` as having "moved the same way". They did not
move at all: both sit in the tail, so the two references measured them under different values of
the flag, and their cells are byte-identical across it. Neither reads it. The refutation is the
experiment rather than a reading of the plot code, and it is checked.

## Addendum, #211: what the two clipboard rows assert, and one thing in the census was over-general

[ij1's clipboard image is a lazy reference and dies with its
window](https://github.com/aseeber/PyFiji/issues/211) rules that PyFiji's system clipboard is
**eager**: `Edit > Copy to System` renders the crop-and-flatten once, at copy time, and publishes
fixed bytes. `tools/clipboard_fidelity.py` is the ruling and
`docs/wayfinder/clipboard-fidelity.tsv` is the table; what belongs here is what a build ticket
asserts, because that is what the #188 addendum above opened for the population these two rows sit
in.

**The writer row already had its discharge and the ticket contradicted it.** #188 rules
`Copy to System` as `the after-value` -- *"assert the after-value -- `image:16x16:3cbc0a77`,
identical on both runs -- and never the term"* -- because the row's effect reproduces and only its
precondition moved. #211's body says of **both** clipboard rows that *"their committed cells are
not assertion targets"*, and gives one justification: *"the reader row's input is the operator's
clipboard"*. That is true of `File > New > System Clipboard` and false of `Edit > Copy to System`,
whose after side is a state and is corroborated -- #156 predicted both of its digests from source
before either was measured. The discharge stands unchanged; what is corrected is the
generalisation, and the correction is checked rather than asserted
(`tests/test_clipboard_fidelity.py::test_the_writers_discharge_is_the_one_188_already_ruled` reads
`sampled_cells.RULINGS` instead of restating it).

**The reader row's cell is not a target in either half, and for a different reason from #188's.**
Its *input* is the desktop, so what is unassertable is not one drawn term but the whole cell --
both arms of it, since which arm runs depends on what the clipboard held. The test sets its own
clipboard and asserts three arms against what it set. That is #156's *the argument at the boundary*
worn by a **reader** rather than a writer, and the vocabulary needs no new entry for it: what the
test supplies is the argument.

**One assertion the ruling adds that no cell of this reference can carry.** In ij1 the row that
reads the clipboard and the row that wrote it can disagree -- the reference measures exactly that,
329 readings of `image:null` in half a after `Copy to System` published a real digest, and the next
launch reading that digest back. Under this ruling they cannot. *The read equals the write* is
therefore an assertion about PyFiji that is **false of the original**, which is the first one this
map has committed to, and it is why the divergence is named (`render-once`, `roi-at-copy`) and
tabled rather than left to the build ticket's prose.

## Addendum, #204: the sixth door is priced rather than built, and what replaces it is a table

[A sixth door: the native window manager, and the rows whose whole effect is a
raise](https://github.com/aseeber/PyFiji/issues/204) rules that `tools/outside_jvm.py` gains **no**
`toFront` entry. The ruling is a count and it is committed:
`docs/wayfinder/the-sixth-door.tsv` is the population the door would have admitted, one row per
candidate with the verdict on each, and `python tools/outside_jvm.py --raises` prints the price.

**What it admits, counted.** 26 of ij1's 352 classes contain `w.toFront()` and 13 of those back a
reference row, so the upper bound is **41 rows** -- against the five doors' 93. Ten of the 41 have
a cell empty on both arms. **One** of the ten is empty because of the raise, and it is
`Window > Main Window [enter]`, which `empty-cells.tsv` already files under `outside the JVM` on
#172's measurement. The other nine are empty for causes the same table already names.

**What it costs, counted.** `RAISE_ARMS` is the narrowing the door would ship with, authored from
ij1 exactly as `ARMS` is, and it is written out rather than described so the door is priced at its
best case: seven of the 41 reach a raise on the arm the reference drives. Six of the seven have
**full** cells. So landing the door moves both of this module's published lists at once --
`READING_ONLY` 2 -> 1, `QUERY_FOUND` 3 -> 9 -- and the six arrivals are rows the query would be
claiming had left the JVM while the reference reads their work back. `raise_trade()` derives both
pairs and `check()` pins them.

**Why the vocabulary is not the problem and the spelling is.** The ticket asked whether five doors
that each hand work to something with its own lifetime survive a sixth that hands a request to a
window manager and gets nothing back. They do; the word `raise` sits in `DOORS` as comfortably as
`printer`. What does not survive is the assumption underneath the vocabulary, that *the class
contains the API* is an upper bound worth narrowing. Each of the five doors is one named API. A
raise is at least four, and across the three a scan can spell the candidate set moves 41 -> 49 ->
52 while the useful set stays at **one**. `ij.plugin.Commands` is the instance and it fails in both
directions at once: the narrow spelling admits the class for `Commands.java:38-40`, whose arm is
`"ij"` and which no reference row carries, and cannot see the `tab` arm's raise through
`WindowManager.putBehind()` at :592.

**What is built instead, and it is a build ticket rather than a term.** A native z-order reading is
the only thing that turns these cells into a measurement, and it is cheaper than the ticket
assumed: `EnumWindows`' own order is a z-order and this repo already reads it. It goes beside the
reference as a **second table**, which is #176's shape -- `Cache Sample Images ` keeps its empty
cell and `docs/wayfinder/samples-cache.tsv` carries the measurement -- and not as a 43rd key,
because a z-order term promoted into `KEYS` would tier all 424 rows on the desktop's state and
would pay #202's three launches on top of the `desktop` lock. One launch reaches
`Main Window [enter]`, `Show All`, `Cascade` and `Tile` together, and all four cells stay as they
are when it lands.

**The refusal has a ratchet under it**, which is the part that makes it reversible: fourteen
clauses hold the count, and `raise-useful` pins the bought set as a tuple of names rather than as
a size. A re-drive that leaves a second `Window` row empty for the same cause turns it red, and
the ruling is then taken again at two rows rather than one.
