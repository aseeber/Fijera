# The stale count: six claims, three kinds, and why only two of them can have a check — #152

[Six committed claims the frontier survey found
wrong](https://github.com/aseeber/PyFiji/issues/152) collected six numbers in prose that a live
value contradicted, and then asked the harder thing: *"close the hole that let them stand. No tool
audits a count claim in prose. Add one, or state plainly why it cannot be mechanical."*

This is the working. The short version, in three lines:

* The six are **not one defect**. They fall into three kinds, and the kind decides whether an
  instrument is even possible.
* The general check **cannot** exist, and the number is the argument: the tightest honest rule
  finds **710 disagreements of which 2 are real**.
* What can exist is narrower and now does: an offline census of ij1's class hierarchy
  (`tools/class_census.py`), because two of the six are claims about **ij1** and nothing inside
  this repository could ever have checked them.

## 1. What measuring changed before anything was fixed

Every figure in the ticket body was re-measured first. Four of the six had moved.

| # | the ticket's claim | measured |
| --- | --- | --- |
| 1 | ij1 has 11 `Roi` subclasses, not ~40; **four** documents say ~40 | 11 confirmed exactly. **Eight** sites said ~40 or "forty" — the ticket undercounted the spread by half |
| 2 | `is_built`'s docstring says it overstates *"for one class, by seven rows"* | **already corrected**; it says eleven, across two classes, and eleven is the live measurement (`Animator` 4 + `Converter` 7) |
| 3 | `executer.py:969` says "sixteen" where `OPEN_SAMPLES_BUILT` holds 36 | live, at `:1077` — and **three lines below it** the same comment block says *"together they are all 36"*. Plus a **second site** at `:127`, written by #151 one ticket earlier |
| 4 | `executer.py:1287-1288` says *"the eleven rows … the 25 in `OPEN_SAMPLES_GAPS`"* | that text is gone; the same defect is live at `:830-831` — *"18 now"*, where `len()` is **0**, and it stood through the **29 commits to that file** after #60 emptied the table |
| 5 | 77, 79, 81 and 82 all in use; measured 82; publish the breakdown | 82 confirmed exactly (65 `OK` + 12 `NO INSTRUMENT` + 4 `NOT RUN` + 1 `CONTROL`). **77 and 79 are out of circulation** and #148 already published the breakdown in three places. One residue: `empty_cells.py`'s own docstring computed 80 and contradicted itself |
| 6 | `iface` does not identify a frame row; 6 `PlugInDialog` rows file as `PlugIn`; read `super` not `iface` | 6 confirmed exactly. **The prescribed fix is wrong** — see §5 |

Two things follow that are worth more than the corrections.

**A ticket about stale numbers went stale.** Claims 2 and 5 were fixed by #141 and #148 while
#152 sat on the frontier, and claim 4's text was rewritten by #143 — so half the ticket's
citations pointed at prose that no longer existed. Both line references in claims 3 and 4 had
moved. This is not an argument against the ticket; it is the ticket's own subject arriving one
level up, and it is why the resolution measured before grilling.

**The map's Notes restate all six**, which means the map carried the stale versions too. Fixed
there in the same pass.

## 2. Three kinds of count claim, and only one of them had an oracle

The six do not share a mechanism. Sorting them is what made the answer decidable:

**Kind A — a count written beside a live Python value** (claims 2, 3, 4). `len()` is the oracle
and it is one import away. These are the ones that *look* mechanically checkable. §3 is about why
they are not.

**Kind B — a count that is a property of the fidelity target** (claims 1, 6). *"ij1 has ~40 `Roi`
subclasses"* and *"`PlugInDialog` is a second frame base class"* are facts about
`ij-1.54p.jar`. **No expression in this repository evaluates to 11.** `CONTEXT.md` already
records this asymmetry, for refusals rather than counts:

> Nothing catches a gap that names a branch ij1 never takes, because the claim is about the
> fidelity target and not about this repository.

Which is exactly why claim 1 survived eight sites and a year: there was nothing it could have
been red against. This is the kind that got an instrument.

**Kind C — a count that is a query over a committed reference** (claim 5). The instrument already
existed: `empty_cells.py --check` asserts the population in both directions, and it is why 77 and
79 fell out of use without anybody sweeping for them. Kind C is solved and the solution is
generalisable: **a count over a committed TSV should be a `--check`, not a sentence.**

## 3. Why the general check cannot exist, measured

Kind A is the tempting one. `len()` is right there. So the rule was built and run.

**The rule under test.** A number — digits or an English number-word — inside the `#:` comment
block that **owns** a module-level sized collection, compared against that collection's live
`len()`. No proximity across files. No curated list of names. This is the tightest form available:
the comment block that owns a binding is as close as prose gets to a machine-readable link to it.

**The result, over `src/` and `tools/`:**

| | |
| --- | --- |
| module-level sized collections found by import | 176 |
| owning `#:` blocks over them | 132 |
| numbers in those blocks disagreeing with `len()` | **710** |
| real defects among them | **2** |

0.3% signal. The 708 are not near-misses; they are numbers that count nothing:

* **colour components** — `BAND_BACKGROUND`'s block names `(237,237,237)` and `(0,120,215)`;
* **pixel geometry** — `FRAME_SIZE`'s block explains 609 px and 8 px insets;
* **document numbers** — `ADR 0001`, `#109`, `Roi.java:79`;
* **ordinary English** — *"Spelled as one tuple"*, *"so one pass answers all three"*, *"the four
  labels with a descender"*.

`claim_audit.py` predicted this in prose and #152 makes it a measurement:

> a check that flags them all reports thousands of findings and gets switched off, which is
> worse than no check.

**And one of the 710 shows the rule cannot be tightened into correctness rather than merely being
noisy.** `fiji_hooks.py:137` says *"`MenuRefresher.overrideCommands`' three label-to-class
pairs"*. The block below it binds `PLUG_IN_INSTALLER` (one pair) **and** `OVERRIDES` (two). The
count is right, it is the count of their **union**, and no `len()` in the file equals it. So a
rule sharp enough to keep that one has stopped being about `len()` at all — it has to read which
noun the number counts, across an arbitrary number of bindings. That is the whole problem, not an
edge of it.

**Every escape from this ends in the same place.** A curated list of "names whose counts matter",
or a per-site allowlist, or a magic comment marking real counts — each is an authored table
saying *"this number means that value"*, which is restating the claim in a second place. That is
`claim_audit.py`'s shape 2, refused there for the same recursion: *"the cache would need its own
freshness ratchet."*

**So: no general check, and the habit that replaces it.** Two sentences, both of which the tree
already demonstrates:

> **Do not write a count next to a value that can be read.** Say *"read the count off `len()`"*
> and stop. `OPEN_SAMPLES_GAPS`' own comment does this, in capitals, and names the five times the
> number had already drifted — and then the parenthesis three paragraphs up said *"18 now"* for
> 29 commits. Disclaiming a number is not the same as not writing one down.

> **Where a number must be written, make it the output of something.** A count in a `--check`
> report is re-derived every run. A count in a docstring is re-derived never.

## 4. What was built instead, and why this shape survives the measurement

Kind B is where an instrument was missing and possible. `tools/class_census.py` reads
`ij-1.54p.jar` and commits **469 classes** with their `super_class` and `interfaces` —
`docs/wayfinder/ij1-1.54p-classes.tsv`.

**Pure Python, no JVM, ~50 lines of parsing.** A class file's `super_class` and `interfaces` are
two `u2` arrays sitting behind the constant pool. `command_inventory.js` answers the same kind of
question with `Class.isAssignableFrom` and needs a running Fiji to do it — one of the 29
instruments `fiji_locks.py --census` books a session for. This one runs in a pre-commit hook.

**Neither the source nor a grep would have done.** Five of `Roi`'s eleven subclasses reach it
*indirectly*, through `PolygonRoi` or `Line`; a grep for `extends Roi` finds six and would have
replaced one wrong number with another.

**The check's two tiers, and which one catches staleness.** With `--ijpath`, the census is rebuilt
from a real install and compared byte for byte — that is *provenance*, `jar_plugins.py`'s split.
Offline, `--check` asserts the `CLAIMS` table, and that is the tier that catches a stale count,
because **a count goes stale when the claim moves, not when the jar does.**

### The rule that makes the site check work

> **Do not scan prose for numbers. Pin the number, and check the sites you authored for it.**

`CLAIMS` holds, per number: the expression over the census that answers it, its value, and every
site that quotes it. `--check` recomputes the expression, compares it to the pinned value, then
asserts each site still matches the claim's pattern. No scanning, no heuristic, no false
positives — the population is the sites an author wrote down. It is the authored-membership shape
ADR 0018 §2 took for `executer.NO_FAITHFUL_FORM`, for the same reason: when no property decides
membership, the table is written and both directions are asserted.

**The pattern requires the number beside the noun it counts, and that was learned the hard way on
the first run.** A bare search for `11` passes on `docs/adr/0007-image-data-model.md` — the file
cites a line `:117` — while the sentence a reader meets still said *"~40"*. So the pattern is
`(eleven|11)\s+(\`?[\w.]+\`?\s+)?subclass`: it names a **class of sentence** rather than one
wording, which is `redaction_sweep.py`'s rule. It survives a copy-edit and does not survive the
claim changing.

**What it costs, stated where a reader meets it:** quoting one of these numbers in a ninth place
without adding a line to `CLAIMS` leaves the ninth place unchecked. That is a real limitation and
it is the price of having no false positives.

## 5. Claim 6's prescribed fix was wrong, and the right one is a different line

The ticket said *"anything counting frame rows must read `super`, not `iface`."* Both halves of
that are mistaken, and the census is what shows it.

**`iface` is already transitive.** `classify` takes the first `isAssignableFrom` match over a
five-name list (`IFACE_NAMES`), so it walks the whole hierarchy — `Sync Measure 3D`, two levels
below `PlugInFrame`, reads `PlugInFrame` correctly.

**`super` is one level.** It is `getSuperclass()`, no walk. `Sync Measure 3D` and
`Sync Measure 3D...` have `super` of `Sync_Windows`, so a rule "count frame rows by `super`" files
those two as neither and trades six wrong rows for two.

**The actual defect is the list's contents.** `ij.plugin.frame.PlugInDialog` is not in it. It and
`PlugInFrame` are twins — identical interface lists (`PlugIn`, `WindowListener`,
`FocusListener`), differing only in extending `java.awt.Dialog` versus `java.awt.Frame` — so
`PlugInDialog`'s subclasses are honestly assignable to `PlugIn` and the list's fourth entry
catches them.

**And the list has a second defect, found by a test written to assert it did not.**
`test_the_five_names_are_most_specific_first` was written to pin the property the order depends
on, and it went red: `ij.plugin.tool.PlugInTool` sits **after** `ij.plugin.PlugIn`, which every
tool implements, so the fifth entry is **unreachable** — no row of the 1274 has ever read
`PlugInTool`, and the column's vocabulary is four names wide rather than five. It is latent
rather than live: ij1's six tool classes (`ArrowTool`, `BrushTool`, `MacroToolRunner`,
`OverlayBrushTool`, `PixelInspectionTool`, `RoiRotationTool`) install on the **toolbar** and back
**no menu row**, so nothing is currently misfiled by it. Recorded rather than fixed, for the same
reason as the `PlugInDialog` line. The correct order is `ExtendedPlugInFilter, PlugInFilter,
PlugInFrame, PlugInDialog, PlugInTool, PlugIn`.

That is the seventh wrong claim this ticket produced, and the fourth found by an instrument built
for the other six rather than by the ticket body — which is the argument for building instruments
even when the six could have been hand-fixed in an hour.

So the column is **not lying**, which is what made it dangerous: it answers a five-name question
truthfully, and a reader took a vocabulary for a taxonomy. `command-inventory.md` now documents
what the column answers, both frame base classes, and the six rows; the one-line generator change
(`PlugInDialog` ahead of `PlugIn`) is named there and not made, because it needs a Fiji session to
regenerate 1274 rows and this ticket has no business moving that reference.

> **Made by [#170](https://github.com/aseeber/PyFiji/issues/170), and the prescription above is
> half of what it took.** The list is six names now and the reference is regenerated: exactly six
> `iface` cells moved, all four `PlugInDialog` subclasses file as `PlugInDialog`, and the
> `PlugInTool` entry is reachable. **What #170 added that this section did not ask for is an
> oracle.** The vocabulary is *derivable* — a base type is a jar type under one of ij1's two
> contract roots that something else in the jar is assignable to, which over `ij-1.54p.jar`
> answers exactly **six names** and nothing else — so `class_census --check` now asserts the
> generator's list against `derive_bases` in membership and in order. Both of claim 6's halves
> are a red exit from that check, where both had been found by a person: one by reading the jar,
> one by a test written to assert the property already held. That is the difference between
> recording a defect and making it findable, and it is the same shape as §4's `CLAIMS` table one
> level up.

## 6. Two findings the ticket did not have

Both came out of the probe whose false-positive rate condemned it, which is worth stating plainly:
**the rule is unusable as a gate and was productive as a one-off sweep.** Those are different
jobs, and a sweep is allowed a human reading 710 lines once.

* **`fiji_hooks.py:260`** said *"so one pass answers all three"* where `WANTED_CLASSES` holds
  **four**. Exactly claim 3's shape, in a file no claim named.
* **`executer.py:127`** — the *second* stale "sixteen", written by #151 one ticket before this
  one, in a comment about why a mechanism must not re-derive built rows. Deleted rather than
  corrected: that sentence never needed a count. `CONTEXT.md`'s eighty-sixth caution.

## 7. What this does not settle

* **The other 174 sized collections have no `CLAIMS` entries and are unchecked.** That is the
  design, not an omission — see §3. Kind A's answer is a habit, and a habit has no exit code.
* **`CONTEXT.md`'s own caution numbers are a different instrument**, asked for by
  [#159](https://github.com/aseeber/PyFiji/issues/159) and deliberately not built here: that file
  numbers its entries, so its numbers are *parseable*, which is a property none of these six had.
* **Nothing sweeps for a *new* copy of a corrected claim.** If a ninth document writes *"~40 `Roi`
  subclasses"* tomorrow, `class_census --check` stays green — it checks the eight it knows. A
  forbidden-spelling sweep in `redaction_sweep.py`'s shape would catch it and was weighed and not
  taken here, because a pattern broad enough to catch the ninth is a pattern that fires on quoted
  history.
* **The corrected split reconciles, and getting there caught one of its own.** 313 plain `PlugIn`
  + 105 filters + 18 windows = 436, and `command_survey.kind_of` over
  `command-inventory.tsv` returned exactly 436. (**309 + 105 + 18 = 432 since
  [#169](https://github.com/aseeber/PyFiji/issues/169)**, which made `kind_of` read the key a
  click sends rather than the row's label; the four rows between the two figures are
  `Help > Examples > Java` rows carrying `ij.plugin.NewPlugin`'s entry off a shared label. The
  reconciliation is the claim here and it still holds — read the figure off
  `command_survey --pane origin`, which owns it.) It read 427 on the first pass here because the
  query said `kind == "item"` and dropped the nine `checkbox:*` leaves — a denominator that looked
  like a disagreement between a document and a tool and was a bug in the question. Worth one line
  because it is the sixth kind of wrong number this ticket produced and the only one that was
  never committed: **a count is also a claim about the population it counted over**, and that half
  is the half nobody writes down.

  The census's own **469** is the same shape, caught by the mutation pass: it is 468 classes plus
  `module-info.class`, a module descriptor rather than a class, and the only entry in the jar with
  `super_class == 0`. So the claim's `says` names the population and a test pins that entry's
  `None` — because the round-trip test could not reach it, the shape having exactly one instance.
