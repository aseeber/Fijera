# What an invariant cell proves: the macro-options fork, measured

[#144](https://github.com/aseeber/PyFiji/issues/144). The claim 36 invariant tickets rest on is
that `docs/wayfinder/command-effects.tsv` records **the arm a user actually reaches**. It records
one arm of a fork, and this says which one, per row, and what that costs.

The instruments are `tools/macro_fork.py` (a derived table over all 424 rows,
`docs/wayfinder/macro-fork.tsv`) and `tools/macro_fork_arms.js` (`IJ.setupDialog`'s every arm,
measured under `jjs` in seconds, `docs/wayfinder/macro-fork-arms.tsv`).

## 1. The ruling

> **An invariant cell proves the row's behaviour under a click that accepts every dialog default,
> leaves every checkbox as the macro layer reads it — which is _unticked_, not defaulted — and
> answers "No" to "Process Stack?". It proves nothing about the other arm of any of those three.**

The three clauses are not equally severe and separating them is the whole of the work. The first
is free: six of `GenericDialog`'s seven readers pass the widget's own text as the default, so an
absent key **is** a click on OK. The second is not free and applies to nearly every dialog. The
third applies to 76 rows and puts **seven** of them in doubt.

## 2. Why the fork exists at all

`tools/command_effects.js:245` drives every row as `IJ.run(label, "path=<tmp>/o.tif")`. Under
`IJ.run` the thread is renamed `Run$_*` and an options entry is set (`IJ.java:325-338`), so
`Macro.getOptions()` returns a string. Under a click, `Executer` names its thread after the command
(`Executer.java:47`, `new Thread(this, cmd)`) and `Macro.getOptions` returns **null**, because it
gates on the thread's name (`Macro.java:86-95`).

So the harness makes two deviations from a click, not one: `Macro.getOptions()` non-null, and
`IJ.macroRunning()` true. Both are published as families below; only the first is ruled on.

## 3. Six readers of seven are not a fork, and this is the load-bearing half

`GenericDialog` latches `macro = Macro.getOptions()!=null` in its constructor (`:120-121`) and
`showDialog()` then calls `dispose()` instead of `setVisible(true)` (`:1509-1512`). But **how**
each `getNext*` reads decides whether there is a fork:

| reader | line | under macro options | forks? |
| --- | --- | --- | --- |
| `getNextNumber` | :1197 | `Macro.getValue(opts, label, tf.getText())` | no |
| `getNextString` | :1316 | `Macro.getValue(opts, label, tf.getText())` | no |
| `getNextChoice` | :1391 | `Macro.getValue(opts, label, item)` | no |
| `getNextChoiceIndex` | :1411 | `Macro.getValue(opts, label, oldItem)` | no |
| `getNextRadioButton` | :1450 | `Macro.getValue(opts, label, item)` | no |
| `getNextText` | :1482,1486 | `Macro.getValue(opts, "text1"/"text2", text)` | no |
| **`getNextBoolean`** | **:1340-1354** | **`isMatch(opts, key+" ")`** | **yes** |

Six pass the widget's own text as `Macro.getValue`'s default, so an absent key yields the value a
click would have found in the field. `getNextBoolean` reads `cb.getState()` and then **throws it
away**:

```java
boolean state = cb.getState();            // the click's answer
if (macro) {
    String key = Macro.trimKey(label);
    state = isMatch(macroOptions, key+" ");   // false unless the key is PRESENT
}
```

And `isMatch` (`:1357-1372`) skips any position whose preceding character is `=`, so no key of
`path=<tmp>/o.tif` can match. **Every checkbox of every dialog in the whole run read false.**

That is the general form of one of the two instances #144 already knew about — `Set Measurements...`
recording all 24 checkboxes false — found once and never generalised. The tree has **261**
`addCheckbox` sites and **8** `addCheckboxGroup`; 16 of the 261 pass a literal `false` and are not a
fork; **8** pass a literal `true`; the remaining **226** pass an expression, mostly a `Prefs.*` or a
field, so *whether* a given row's cell diverges depends on the install's own preferences. A static
reading cannot settle those, which is §8's follow-up.

## 4. `IJ.setupDialog`, measured

`IJ.java:1247-1285` forks before it can reach its `YesNoCancelDialog`, and `PlugInFilterRunner:95`
consumes the result as `doStack = slices>1 && (flags&DOES_STACKS)!=0`. Ten arms driven under `jjs`,
each **predicted before it was run**, zero disagreements, `ijPrefs` empty before and after:

| case | options | returned | `DOES_STACKS` |
| --- | --- | --- | --- |
| null image | `path=<tmp>/o.tif` | 15 | false |
| single slice | `path=<tmp>/o.tif` | 15 | false |
| **17-slice stack** | **`path=<tmp>/o.tif`** | **15** | **false — the reference's arm** |
| 17-slice stack | `path=… stack` | 47 | **true** |
| 17-slice stack | `path=… slice` | 15 | false |
| 17-slice stack, `hideProcessStackDialog` | *(null)* | 15 | false |
| **composite, COMPOSITE mode** | **`path=<tmp>/o.tif`** | **47** | **true** |
| composite, COMPOSITE mode | `path=… slice` | 15 | false |
| composite, COMPOSITE mode | `path=… stack` | 47 | true |
| single slice | *(null)* | 15 | false |

Four things a reading of the five quoted lines gets wrong, and each changes what the ruling can
say.

**The `flags` arm is not a macro artefact — it is the "No" answer, exactly.** Three conditions
reach it and all three `return flags`, the same statement: options present without `stack `,
`IJ.hideProcessStackDialog` true, and a user clicking **No**. So the reference's cells are not
*"half a behaviour"*. They are one of the two answers a click has, and ij1 itself takes that
answer under a preference the user owns (`Options.java:38,74`, Edit ▸ Options ▸ Misc...). This is
why #144's answer is a **ruling** and not a re-measurement.

**`hideProcessStackDialog` therefore does not buy the missing arm.** #144 asked whether it
*"removes the launch entirely"*. Measured: it removes the *dialog* and lands on the arm the
reference already has. It is a control, not an instrument.

**The fork is three-way, and the third arm goes the other way.** For a **composite** image in
`COMPOSITE` mode the harness's own options string returns `flags|DOES_STACKS` — the composite test
sits *above* the `macroOptions!=null` test and asks for `"slice"`, which this string has no more
than it has `"stack "`. Neither specimen is composite, so the reference recorded the non-composite
reading of a fork with three arms.

**The Yes arm needs no dialog.** `setupDialog` records a Yes answer as
`Recorder.recordOption("stack")` (`:1280-1281`), so `stack` in the options string **is** the Yes
arm by ij1's own construction — and it matches `indexOf("stack ")` because `Macro.getOptions`
appends a trailing space (`Macro.java:93`), measured as `[stack ]:indexOf('stack ')=0`. That is
what makes a re-measurement of the missing arm one options-string change rather than a new
instrument.

## 5. The class-level bound against the per-arm answer

#144's own body names the defect it was filed to fix: *"file-level upper bound — the class names
the facility, the row's arm may not reach it; the per-arm pass is the missing instrument."*

| | rows |
| --- | --- |
| rows on a class holding an `IJ.setupDialog` site | **90** |
| rows whose **own argument** reaches one | **76** |

The fourteen are two different exclusions, and the difference is the whole of §13. **Twelve are
`ij.plugin.OverlayCommands`** and all twelve are **invariant**: its site is in `flatten()` (`:327`),
reached only by `arg=flatten`, and `Hide Overlay`, `Show Overlay`, `From ROI Manager`,
`To ROI Manager`, `Remove Overlay`, `Toggle Overlay`, `List Elements`, `Measure Overlay`,
`Overlay Options...`, `Add Selection...`, `Add Image...` and `Image to Selection...` never call it —
a **method** no other argument reaches. **Two are `ij.plugin.filter.Transformer`**,
`Rotate 90 Degrees Right` and `Left`, whose site is in `setup`, which every row of the class
reaches, inside a **branch** the two of them fail. So the invariant `setup-dialog` count is **14**,
not 26, and it did not move when the figure above did — both Transformer rows are
`specimen-dependent`.

`tools/macro_fork.py`'s `arg_reach` is what draws that line: ij1 dispatches a command's argument as
a chain of `else if (arg.equals("x")) doThing();`, so the connection between an argument and the
code that runs is the **helper name in that branch**. It attributes each self-call to the guard
above it, closes over self-calls so a helper's helper inherits the gate, and keeps the entry
methods' unguarded edges separate — `PlugInFilterRunner` calls `setup` (`:48`) and, for an
`ExtendedPlugInFilter`, `showDialog` (`:61-63`) unconditionally, which is why 20 of the 24 sites are
reached by every row their class backs.

**That sentence's `for an ExtendedPlugInFilter` was prose and not code until #164** — see §12 —
**and `in that branch` was prose and not code until #179** — see §13. #164 could not touch any of
these figures, because every one of the 24 sites really is in a method the framework calls; #179
moved the second of them from 78, because two of those sites are in a *branch* of such a method.
90, 14 and seven held through both.

## 6. Seven rows, named

Of the 76, the rows that are **invariant and ran** are the entire population whose evidence the
`DOES_STACKS` question can put in doubt:

| row | class | does a single-slice specimen settle it? |
| --- | --- | --- |
| `Remove Outliers...` | `RankFilters` | no — also reads a checkbox |
| `Options...` | `Binary` | no — also reads a checkbox |
| `Reciprocal` | `ImageMath` | **yes** |
| `Abs` | `ImageMath` | **yes** |
| `Show Circular Masks...` | `RankFilters` | no — also reads a checkbox |
| `Image Calculator...` | `ImageCalculator` | no — also reads a checkbox |
| `Analyze Particles...` | `ParticleAnalyzer` | no — checkbox and checkbox group |

**Seven.** #144 feared *"204 rows move back behind several Fiji launches on the one serialised
resource — inverting the schedule everything else depends on."* The schedule is not inverted. The
other 62 of the 76 are already specimen-dependent, so they owe a purpose-built reference either
way and ADR 0014 never let them lean on the effect reference alone; 16 refused, so they are not
evidence about any arm.

## 7. The witness the reference already held, and the control that made it evidence

`command_effects.js` runs an always-on dismisser that writes every showing `Dialog` into the
observable as `dlg=<class>[<title>]`. **Nine of the 424 rows carry one, and not one is a "Process
Stack?" dialog.**

By itself that is an absence, and `docs/agents/measuring.md` is explicit that a claim which is an
absence needs an asset that could have shown the presence. One row carries that load: `Open Next`
recorded `dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]`, because `NextImageOpener`'s
`YesNoCancelDialog` has no macro escape at all. So the dismisser demonstrably sees a
`YesNoCancelDialog` when one appears, and it saw none for the 76. **The committed reference already
contained the measurement that every one of them took the macro arm; what it lacked was the control
beside it.**

A second unread column does the same job for a family the source scan cannot see. `Save As ▸ Tiff...`
is `ij.plugin.filter.Writer`, which constructs no `SaveDialog` — `FileSaver` does, one ordinary Java
call away — so the scan finds no site and **the observable names `<tmp>/o.tif`**. `SaveDialog.isMacro()`
takes the `path=` key (`SaveDialog.java:63`), so a row that wrote there took an arm a click cannot.
**24 rows** are witnessed that way, which is #144's other already-known instance, generalised, and
cheaper than widening the scan to every call between two ij1 classes.

## 8. The census, and the bound printed as a column

Ten families, each ruled once with a citation rather than per row:

| family | sites | rows | arms |
| --- | --- | --- | --- |
| `setup-dialog` | 24 | 75 | differ |
| `checkbox` | 245 | 139 | differ |
| `checkbox-group` | 8 | 15 | differ |
| `preview-checkbox` | 14 | 39 | coincide (`addCheckbox(label, false, true)`) |
| `save-dialog` | 25 | 20 | differ |
| `open-dialog` | 33 | 26 | differ |
| `directory-chooser` | 1 | 0 | differ |
| `yes-no-cancel` | 11 | 22 | differ |
| `get-options` | 74 | 88 | **unruled** |
| `macro-running` | 43 | 29 | **unruled** |

| verdict | rows |
| --- | --- |
| **one arm of two** | **155** |
| needs a reading | 46 |
| no fork site | 149 |
| arms coincide | 0 |
| refused | 54 |
| not measured | 20 |
| | **424** |

**A row that moves from `one arm of two` to `no fork site` has better evidence than before, not
worse**, and #164 moved six that way — `FFT`, `Select First Lane`, `Plot Lanes`, `Re-plot Lanes`,
`Reset` and `Label Peaks` — with #179 adding `Rotate 90 Degrees Right` and `Left`, which is the
only verdict movement that ticket had at all, and #225 adding `Label`. `no fork site` reads like an
absence and is a
*decided* answer: the row
reaches no fork at all, so its invariant cell proves a click outright instead of one arm of a
choice. The nine that went to `needs a reading` are the other direction — the tool declining to
speak for a site it had been charging to every row of a class — and neither movement is a row losing
a measurement. §12 has them one at a time.

**The owner of that table is `tests/test_macro_fork.py`'s `VERDICT_ROWS`, and this copy was wrong
for two tickets.** It read 174/37/140/0/54/19 until #164 — #185's re-take moved five rows to
`TIMED OUT` and one to an empty tier and this table did not follow, so it was a third copy of an
asserted number with nothing asserting it. Read it off `python tools/macro_fork.py`; that is
`CONTEXT.md`'s hundred-and-first caution and this paragraph is what it costs when ignored.

`arms coincide` is legitimately zero — the one coinciding family is `preview-checkbox` and every
row that has one also builds an ordinary checkbox — and a zero that is explained is evidence, while
the same zero unexplained is what hid a bug in `arg_reach` for one draft.

**The bound is a column, not a caveat.** Every site carries the basis on which this row reaches it:

| basis | sites | what it means |
| --- | --- | --- |
| `structural` | 452 | in a method the framework calls, on a line no test on the argument gates |
| `arg` | 105 | under a guard that admits this row's argument |
| `class-level` | 28 | in the class, reachability unresolved |
| `via` | 125 | behind one hop of `IJ.runPlugIn`/`run`/`doCommand` |

Owned by `macro_fork.BASIS_COUNTS`, which `--check` asserts — 585/81 before #157, 575/82 before
#164, 504/94 before #179 and 461/102 before #190. `via` is the only one of the four that no ticket
moved: a hand-off's own arg-gate is unresolved either way, so a fix to the entry set has to leave
it exactly alone, and `test_the_unresolved_bound_is_counted_rather_than_implied` says so.

**#190 is the only one of those four that moved no row's verdict at all**, so the verdict table
above is unchanged by it and this basis table is the whole of its trace. That is not a small
finding about a small fix: it is what the basis table is *for*. A census of rows cannot see a site
whose evidence got stronger while its bucket stayed put, and 537 spurious edges came out of the
walk to move exactly two attributions.

`one arm of two` is claimed only on `structural`, `arg` or an observable witness. A `class-level` or
`via` site is a **lead**, and a lead lands in `needs a reading`. That distinction is the difference
between this table and the bound it replaces: the first draft attributed one `SimpleCommands` branch's
checkbox to all 24 of its rows, which is precisely the failure #144 was filed about, reproduced by
the tool written to fix it.

## 9. What was owed, and what the re-measurement found (#155)

**The re-measurement is done, and its scope was the row list this section named.** 92 rows — the
`checkbox` and `checkbox-group` families at `verdict=one arm of two, outcome=OK`, plus §6's seven —
re-driven with ij1's own `Recorder` open, so `getNextBoolean` writes down the checkbox state it is
about to discard (`GenericDialog.java:1343-1345`). Then each row is driven with `OPTIONS` plus those
arguments — one variable moved — and the observable diffed against the committed cell.
`docs/wayfinder/recorded-defaults.md`, `recorded-defaults.tsv`, `recorded-macros.tsv`,
`tools/recorded_defaults.py`.

| verdict | rows |
| --- | --- |
| `covers the click arm` | **28** |
| `diverges` | **12** |
| `no fork after all` | 3 |
| `the Recorder is silent` | **44** |
| `recorded another shape` | 4 |
| `not measured` | 1 |

**So 31 of the 92 are settled in the reference's favour and 12 against it**, and the twelve are named
in `recorded-defaults.md` §2 with the key each is attributed to. Three of them are one finding:
`Make Binary`, `Convert to Mask` and `Apply LUT` all lose their `img.lut` term, because a click
supplies `black` and `Thresholder:246`'s guard then fails on both disjuncts — the reference records a
LUT inversion a click does not perform on this install.

**And the ruling in §1 needs one correction, on the clause about `setupDialog`.** This section used
to say it records `stack` or `slice` *"so the recorded option string is the arguments a
default-accepting click supplies, per row"*. Both recording sites sit **below** the
`macroOptions!=null` early return, so under the door the reference uses neither can run: the Recorder
is silent about that fork by construction. Nor could anything have answered it — a
`YesNoCancelDialog` has no default to accept. What it has is a focused button, and it is **Yes**
(`YesNoCancelDialog.java:63,122-128`; `VK_ENTER` falls through to `yesPressed` at `:91-101`), so the
arm this reference does not hold is the one a keyboard dismissal reaches. #155 measured it for the
seven by appending `stack`; **five of the seven differ from the No arm and two do not**, and
`Options...` and `Show Circular Masks...` being the same either way is worth as much as the five that
move — for those two the `DOES_STACKS` question turns out not to matter.

**Three further limits, all facts about ij1's recording order rather than about any row**, and each
one narrows what an instrument of this shape can ever see. A filter that reads its dialog only in the
`finalizeRecording` pass records nothing, because `dispose()` runs that pass before `showDialog`
assigns `recorderOn` — but a filter that re-invokes its own listener *afterwards* records anyway
(`MaximumFinder:147,151`, `Binary:71,77`, both measured). A row can clear its own default before the
widget is built, which is what `Thresholder:69` does to the very checkbox #144 calls the sharpest
case. And what the Recorder writes is the **`addCheckbox` default**, not a click: on the macro arm the
dialog is disposed unshown, so no click occurs. All three are in `recorded-defaults.md` §3 with
citations.

**The `one arm of two` count in §8 does not move, and that is the right answer rather than a
shortfall against #155's own criterion.** That column is a *source* fact — what a cell is evidence
*for* — derived from the scan and consumed by the scope query #155 itself runs on. Folding a
measurement into it would make the asset a hybrid of reading and measurement and would make the scope
query circular. The figure a ticket author wants is the one above, and
`tools/macro_fork.py --rows` now prints it per row beside the verdict, read from
`recorded-defaults.tsv` when that file is present.

**Two families are still published unruled on purpose.** 74 `Macro.getOptions()` sites and 43
`IJ.macroRunning()` sites, each its own reading. Folding them into either verdict would claim a
completeness this pass has not earned — `CONTEXT.md`'s caution that a count beside a claim is only
coverage if something reads the count, which [#141](https://github.com/aseeber/PyFiji/issues/141)
wrote and this ticket is downstream of.

**What this does not decide.** Which unit a long-tail ticket takes — that is
[#142](https://github.com/aseeber/PyFiji/issues/142). Whether the hand-off targets behind the 125
`via` sites really are reached — that needs the arg gate of the *edge* as well as of the site, and is
#142's hand-off resolution. And nothing here changes ADR 0014's tiering **as a rule** — a tier is a
property of the observable across two specimens, and both specimens were driven through the same arm.
What #155 did find is that for **10 rows the observable is not a property of the specimens at all**
but of run order, which is a different objection to the same column and has its own ticket.

## 10. The dispatch variable has eight names, and one of them is not a parameter (#157)

[#157](https://github.com/aseeber/PyFiji/issues/157) was filed *off* this tool by
[#142](https://github.com/aseeber/PyFiji/issues/142), which used `arg_reach` for a coupling
question and found `ij.plugin.Commands` reading as ungated. The gate was
`re.compile(r'\barg\s*\.\s*(equals|…)')` — the dispatch variable's **name**, hardcoded.

**ij1 does not agree with itself about the name.** Over the 155 classes backing a row:

| spelling | classes |
| --- | --- |
| `run(String arg)` | 102 |
| `setup(String arg, ImagePlus imp)` | 33 |
| `run(String path)` | 2 |
| `run(String cmd)` · `theURL` · `args` · `name` · `urlOrName` · `initialSearch` · `operation` | 1 each |

`Commands.java:17` is `run(String cmd)`, so a hardcoded `arg` found **no gate at all** there: eight
methods `structural`, an **empty** per-arg map, every one of the class's ten rows reaching every one
of its sites.

**The fix is two rules, not one, and the second is the load-bearing half.** Reading the name off the
signature being scanned is the obvious rule and on its own it is a *regression*:
`ij.plugin.filter.ImageMath` takes the argument in `setup(String arg, ImagePlus imp)`, stores it with
`this.arg = arg` (`:45-46`), and dispatches on the **field** in `showDialog` (`:436-458`). Signature
only, and that gate disappears and nineteen rows widen — the opposite of this ticket's direction.
So a `String` **field** the parameter is assigned to counts as a dispatch name too. A **local** of
the same shape does not, and the asymmetry has a reason: a spurious gate *narrows* reach, and
narrowing is the direction that can hide a fork.

`showDialog` stays an entry point and contributes **no** dispatch name.
`ExtendedPlugInFilter.showDialog(imp, command, pfr)` is handed the command **label** — a separate
constructor parameter from `arg` in `PlugInFilterRunner` (`:44-46`), passed at `:63`. A gate read
off `command` would test a menu label against the `arg` column and admit nothing.

**The blast radius, measured before the asset was touched, because #157's own body asked for that.**
**10 `(class, row)` pairs**, all `ij.plugin.Commands`, over **one** site: `IJ.macroRunning()` at
`Commands.java:103`, inside `closeAll()`. It becomes `arg:` for `Close All` and drops from the other
nine. Nothing else in the tree moves — the field rule is why. Every pinned count that could have
moved did not: the verdict partition is identical row for row, `SETUP_DIALOG_ROWS` is still **78**
*at this point* (§13 takes it to 76), the bound above it still **90**, and the population at risk
still the same **seven** labels, so
[#155](https://github.com/aseeber/PyFiji/issues/155)'s named row list is untouched — and it is
untouched by §13 too, for the same reason: all three rows that moved there are
`specimen-dependent`.

### And that is the finding: nothing this check asserted could see it

Ten rows changed basis and **not one verdict changed**. The six-bucket partition `--check` asserts
is over *rows*; the defect lives in a column those rows carry. The only clause that noticed was the
asset digest, and a digest says that *something* moved, never what. So the reachability basis is now
pinned per attribution:

```
structural  575 sites      (585 before)
arg          82 sites      ( 81 before)
class-level  27 sites
via         125 sites
```

`BASIS_COUNTS` in the tool and `test_the_unresolved_bound_is_counted_rather_than_implied` read the
same dict, so the two cannot drift. **The granularity of a ratchet has to match the granularity of
the claim** — `CONTEXT.md`'s hundred-and-fourth caution.

### The mutation pass, and it moved five of the ten tests

18 mutants over the new code, first run **11 killed**. The seven survivors are the reason this
section exists rather than a green tick:

* **Three were the parameter parser**, which nothing exercised directly. Accepting the *last*
  parameter instead of the first dies against the tree; accepting one of *any type*, or failing to
  strip a leading `final`, changes no committed cell today — 33 classes declare
  `run(ImageProcessor ip)` and `ip.equals("…")` never appears — so both survived a full suite.
* **One was `showDialog`'s exclusion from `_DISPATCH_ENTRIES`**, and the reason is worth having:
  every `ExtendedPlugInFilter.showDialog` takes `ImagePlus` first, so the first-parameter rule
  already excludes that form and the exclusion looked redundant. It is not — `ij.plugin.Filters3D`
  declares `showDialog(String name)` (`:51`). The test now plants that shape.
* **One was the `\b` in the gate**, so `myarg.equals("a")` would have read as a gate on `arg`.
* **One was `--check`'s new clause deleted outright**, and it survived because the suite asserts the
  same four numbers *off the asset*. That proves the numbers and not that `--check` would ever say
  so — [#156](https://github.com/aseeber/PyFiji/issues/156)'s finding arriving one ticket later.
  The clause now has a test that perturbs `BASIS_COUNTS` and reads the finding's text back.
* **One is equivalent and was recorded as such rather than killed.** Reversing the alternation's
  order cannot change an answer, because `re` backtracks out of a short alternative when the tail
  fails — the docstring had claimed the ordering stopped `arg` shadowing an `argument`, and that
  claim was simply wrong. So is the second equivalent: giving *every* method a guard pattern
  instead of only the entry methods, since the walk discards a guard computed anywhere else.

Second run: **18 mutants, 16 killed, 2 equivalent.**

### What was still over-wide when #157 landed — fixed by #179, §13

`_basis` decided per **method**, so a site written directly in the entry method's own guarded branch
was `structural` for every row of the class. **36 `(row, site)` attributions over 7 sites in 5
classes** were wrong that way, and it was not cosmetic — four of the seven are `setup-dialog`. The
table below is that reading, and §13 is the fix; the two disagree by exactly one row, because
`Transformer:22`'s guard has a second literal that a per-line basis alone would still have dropped:

| site | family | attributions |
| --- | --- | --- |
| `Filler:39,41,48` | setup-dialog | 12 |
| `Commands:24` | macro-running | 9 |
| `NewPlugin:55` | get-options | 9 |
| `Analyzer:102` | macro-running | 3 |
| `Transformer:22` | setup-dialog | 3 |

A statement-level basis would take `SETUP_DIALOG_ROWS` from 78 to **76**: `Rotate 90 Degrees Right`
and `Left` never reach `IJ.setupDialog`, because `Transformer.setup:21-22` gates it on
`arg.equals("fliph") || arg.equals("flipv")`. That same line carries the **second** defect, and it
is why the naive figure is 75 rather than 76: a guard line holding a *disjunction* of literals keeps
only the first, so `Flip Vertically` reads as excluded when ij1 admits it. The two have to be fixed
together, which is why they are one ticket
([#179](https://github.com/aseeber/PyFiji/issues/179)) and not this one. `AT_RISK` does not move
either way — all three candidates are `specimen-dependent`. **All of that held**: §13 is the
measurement, and 76 is the figure.

## 11. Verification

* `python tools/macro_fork.py --check` → 0 findings. Offline: shape, row identity with
  `command-effects.tsv`, the verdict partition, the asset digest, the seven pinned arms and the
  probe's own env row. Where a source tree is present it also re-derives and diffs, and pins the
  per-family site counts so an ij1 version that grew a caller fails loudly rather than widening
  the table in silence.
* `tests/test_macro_fork.py` — **46** tests at three tiers: the assets agree with themselves, the
  instrument discriminates (the arg gate, the basis ladder and the family ruling each fired at a
  planted case), and the unresolved bound is counted. #157 added **ten**, four of them named by the
  mutation pass above: the dispatch chain planted under two parameter names, the `ImageMath` field
  shape, a local that must **not** become a gate, `showDialog`'s label parameter, two entry methods
  spelling it differently, `Commands` read off the real tree, the parameter parser per shape,
  `showDialog(String name)`, the word boundary, and `--check`'s basis clause fired at a fault only
  it catches. 23 was this line's previous figure and it was right — the count is *collected*, not
  `def`-counted. #179 added **ten**: a fork site planted in a guarded branch of a real entry
  signature, a guard line with two literals, the four shapes that are not a branch condition at
  all, `Transformer` read off the tree, the guard map's one-writer-per-line precondition measured
  over 155 classes with the five overlapping spans counted so the zero is not vacuous, the
  separator's safety over the whole tree, the two entry points agreeing, and `--check`'s
  `GUARD_SHAPES` clause fired at a fault only it catches, plus the statement-head rule and
  the order the negation and the statement readings run in. Read it off the collection
  either way.
* `IJ_Prefs.txt` byte-identical across the probe (`build/IJ_Prefs.144.bak`, md5
  `6b4b5abc…`), and the probe reports `ijPrefs` empty before and after, so the arms are ij1's and
  not this install's.

## 12. The framework calls a signature, not a name (#164)

`_ENTRY_METHODS` was `{"run", "setup", "showDialog"}`, matched by method **name**, and named the
methods reached with none of a row's own logic in the way. §5 above already carried the qualifier —
*"and, for an `ExtendedPlugInFilter`, `showDialog`"* — as prose beside code that did not have it.
`PlugInFilterRunner:48` calls `setup(arg, imp)` on a `PlugInFilter` and `:61-63` calls
`showDialog(imp, command, this)` behind an `instanceof ExtendedPlugInFilter`. For a plain `PlugIn`
whose `showDialog()` is a private helper under an argument guard, the name match made every fork
site inside it structural — reached by every row of the class — which is #144's own complaint
reproduced by the tool written to answer it.

**`ij.plugin.NewPlugin` is the worked case and it is not marginal.** `run(arg)` calls `showDialog()`
once, at `:66-67`, under `arg.equals("text+dialog") || type==TABLE`, and `showDialog` builds
`addCheckbox("Menu Bar", true)` at `:158` — the only literal `true` among the tree's eight that a
reference row reaches. Eight of the class's nine rows cannot get there. And `arg_reach` **found the
guard**: it returned `equals:text+dialog -> {showDialog}` the whole time. `_basis` tests
`structural` first and `structural` is decided per `(class, method)` without consulting the
argument, so it won.

### Why the fix is a signature and not a per-class interface test

Both readings were measured against each other before one was chosen: over the 155 row-backing
classes with a source file, asking `implements ExtendedPlugInFilter` transitively and asking for the
interface's parameter list disagree on **0** classes — for `showDialog` and for `setup` alike, and
`showDialog` is never overloaded in the tree. So the pick is on grounds other than the answer:

* It is **per method**, so it needs no tree-wide `extends` closure. A closure with a missing link
  would drop a genuine entry point, which *narrows* reach — the direction that lets a fork hide.
* The interface is a **proxy** for the signature, not the other way round: a class implementing
  `ExtendedPlugInFilter` with some other `showDialog` does not compile.
* It works on a **snippet**. `tests/test_macro_fork.py` plants a bare `showDialog(ImagePlus, String,
  PlugInFilterRunner)` with no class declaration at all, and the interface test can say nothing
  about it. That test predates #164 and asserted the right answer for the wrong reason.
* A per-class `ExtendedPlugInFilter` check would have fixed **one name**. The same collision holds
  for `setup` on **6 classes over 13 rows** — `ij.plugin.Clipboard` implements `PlugIn` and declares
  `setup()` as a helper — and `ij.plugin.frame.ThresholdAdjuster` had a **24-method** closure read as
  structural on it.

`test_the_signature_gate_agrees_with_the_interface_over_the_whole_tree` keeps the proxy checked, and
`_GUARD_OWNERS` is the half of the change that is *not* the fix: dropping `showDialog` from the
framework set must not drop it from the guard set, or `ij.plugin.filter.ImageMath` — which is an
`ExtendedPlugInFilter`, takes the argument in `setup`, stores it with `this.arg = arg` (`:45-46`) and
dispatches on the field in `showDialog` (`:436-458`) — loses the gate that keeps nineteen rows
narrow.

### The 23 rows that moved, and none of them gained a claim

| from | to | rows | what it means |
| --- | --- | --- | --- |
| `one arm of two` | `needs a reading` | 9 | the tool cannot resolve a site it used to attribute |
| `one arm of two` | `no fork site` | 6 | **stronger**: no fork at all, so the cell is unconditional |
| `one arm of two` | `one arm of two` | 3 | basis corrected `structural` to `arg`, evidence unchanged |
| `refused` | `refused` | 4 | sites dropped; the row never reached its own body either way |
| `not measured` | `not measured` | 1 | `Select Next Lane`, `TIMED OUT` |

Nine `NewPlugin`, seven `GelAnalyzer`, five `FFT`, one `MacroInstaller` and one `ThresholdAdjuster` —
the last being the `setup` half, which the ticket's own query could not see. The six that reached
`no fork site` are the ones worth naming, because **a row leaving `one arm of two` for
`no fork site` has better evidence than before, not worse**: `FFT`, `Select First Lane`,
`Plot Lanes`, `Re-plot Lanes`, `Reset` and `Label Peaks` reach no fork site at all now, so their
invariant cell proves a click outright rather than one arm of a choice.

**Three rows did not move and each is a different answer.** `ij.plugin.Concatenator`'s `showDialog`
stays structural and is **right** to: `run(String arg)` calls it unguarded at `:46`, and the
`equals:` beside it comes from `macro = !arg.equals("")` — an assignment the guard pattern reads as
a test. `ij.plugin.Compiler`'s two rows stayed structural and were **wrong** to, for a second
defect
with its own ticket: its `run(String arg)` and `run()` overloads collapse into one span covering
`:31-322`, and inside it the line `public void showDialog() {` matches `_SELF_CALL` — a
**declaration** read as an unguarded call. Measured at 537 such edges over 29 classes, moving 2 rows,
and confirmed by suppressing it: `Compiler`'s `showDialog` leaves the structural set,
`Concatenator`'s does not. **Closed by #190** — the suppression is `_self_calls` and §15 has it.

### The residue is now a reading, because the asset cannot show it

`structural` is decided per `(class, method)` and does not consult the argument, so every row of a
class agrees on it and **a site is never structural for one row and gated for another**. The overlap
read off `macro-fork.tsv` alone is **0 attributions, before the fix and after**. That is the whole of
why this was silent rather than wrong-looking, and it is why `structural_overlap()` takes the tree
and is printed beside the basis counts:

```
reached both ways: 4 attributions over 2 sites in 2 classes {'macro-running': 2, 'open-dialog': 2}
```

94 over 24 in 9 before #164's fix, 24 over 12 in 5 after it, three sites after #179 and **two
after
#190** — small enough that every one is named in `OVERLAP`'s own comment, which is the point of
shrinking it. This line reads `reached both ways` rather than `the residue` since #179, because
that is now all it is: `ij.plugin.filter.Printer.print` is genuinely called both unguarded from
`run(ImageProcessor)` and from `setup`'s `equals:setup` branch, and `ij.plugin.Compiler.open` is a
*pair* of open defects that mask each other ([#225](https://github.com/aseeber/PyFiji/issues/225),
§15). The `checkbox` attribution that used to sit beside them was #190's and is gone. This
replaces a
figure quoted from #157 — *36 attributions over 7 sites in 5 classes, four of them setup-dialog*.
Four readings of that sentence were tried against the pre-fix table and none reproduces it, the
nearest being 94/24/9 and 90/22/8 and neither with a `setup-dialog` attribution in it. It is a count
measured against a table since re-taken twice, which is `the-stale-count.md`'s own failure in this
file. A reading cannot go stale that way.

### #155 had already measured the answer, and nothing joined the two

All fourteen rows that left `recorded_defaults.scope()` come back **`differs=nothing recorded`** in
`recorded-defaults.tsv` — the Recorder saw no checkbox at all — against 39 `both`, 2 `a only` and 3
`neither` among the 77 that stay. The discrimination is *inside one class*: `NewPlugin`'s ninth row,
`Text Window...`, is the one whose argument reaches `:158`, and it is the one that reads `both`.

That table was committed by #155 and sat three feet from the prediction it refutes for two tickets.
Worse, the wrong row was in `recorded_defaults.SMOKE` — the four-row plan *chosen* so one cheap
launch exercises every branch — with a comment naming `NewPlugin:158` by line. `Text Window` and
`Text Window...` are one ellipsis apart on the menu and opposite sides of a guard, and the smoke plan
picked the one that cannot reach the site it was picked to exercise. `SCOPE_UNFORKED` now holds every
entry to the scan *and* that column, so the two cannot disagree quietly again. `CONTEXT.md`'s
hundred-and-tenth caution is the general form.

### What #164 did not fix

* **`Table... ` reaches `NewPlugin:158` and no basis here can see it.** `type==TABLE` is set by
  `arg.equals("table")`, no `NewPlugin` row carries `table`, and the menu row that does is filed
  under `ij.plugin.SimpleCommands` in the reference — it reaches `NewPlugin` through
  `Executer.java:174`'s label-keyed `IJ.runPlugIn`, which `scan_handoffs` cannot resolve because it
  keeps only fully-qualified targets and `Executer` is not a row's class. #142's hand-off resolution.
* ~~**`ij.plugin.frame.ThresholdAdjuster` now has an empty structural set**, because it has no
  framework entry method at all: it is a `PlugInFrame` subclass whose `run(String arg)` is inherited
  and empty. Its unconditional path is the **constructor**, and `_SIGNATURE` cannot match one — a
  constructor has no return type. So the row moved from a claim to an admission (`one arm of two` to
  `needs a reading`), which is the safe direction and not an answer.~~
  **Ruled by [#191](https://github.com/aseeber/PyFiji/issues/191), §16, and two clauses of that are
  wrong.** `_SIGNATURE` matches a constructor already — 309 of them, in 138 of the tree's 352 files
  — because the modifier group is optional and `public` reads as the return type; and the class is
  one of **twelve** rather than one, over **two** superclasses rather than one. The constructor
  stays out of the structural seed: seeding there moves `class-level` 28 to 14 and every one of the
  fourteen is false, on the one row `ROI Manager...`. `needs a reading` is the resting state and
  `CTOR_SEED_PRICE` is the pin that says when it stops being.
* **The declaration-as-self-call edge**, above: 537 edges, 29 classes, 2 rows. Closed by
  #190; §15 records what it moved and what it did not.

## 13. A site's line, not its method (#179)

[#179](https://github.com/aseeber/PyFiji/issues/179): the framework calls a **method**, and ij1
writes fork sites into the branches *inside* it. `ij.plugin.filter.Transformer.setup:22` is
`return IJ.setupDialog(imp, DOES_ALL+NO_UNDO)` under
`if (arg.equals("fliph") || arg.equals("flipv"))`. The class backs four rows and the framework calls
`setup` for all four, so `_basis` called the site `structural` and charged it to all four —
`Rotate 90 Degrees Right` and `Left` included, which cannot reach the line.

`_basis` now asks two questions where it asked one: what reaches the **method** (`_method_basis`,
unchanged) and what the guard at the site's own **line** admits (`Reach.guard_at`, from the same
walk). A guard can only take reach away, and it lands two ways:

| | attributions |
| --- | --- |
| the argument fails the guard, so the row does not reach the **statement** | **35** |
| the argument satisfies it, so the basis is `arg` and not `structural` | **8** |
| a false guard opened, so a site the walk used to drop is now reached | **0** |

The second line is the half a partition of rows cannot see: the site is reached *because of* the
argument, so calling it `structural` was a true answer to the wrong question.

Per class, which is #157's criterion kept:

| class | dropped | reclassified |
| --- | --- | --- |
| `ij.plugin.filter.Filler` | 12 | 3 |
| `ij.plugin.Commands` | 9 | 1 |
| `ij.plugin.NewPlugin` | 9 | 0 |
| `ij.plugin.filter.Analyzer` | 3 | 1 |
| `ij.plugin.filter.Transformer` | 2 | 2 |
| `ij.plugin.Macro_Runner` | 0 | 1 |

**Two rows changed verdict and both moved to the stronger answer.** `Rotate 90 Degrees Right` and
`Left` left `one arm of two` for `no fork site`: `Transformer:22` was the only fork site either
reached, so their invariant cells are *unconditional* rather than one arm of two. 33 rows had an
attribution move and 31 kept their verdict, which is exactly what `BASIS_COUNTS` exists to catch —
`structural` 504 → **461**, `arg` 94 → **102**.

`Filler` is the case that shows the claim `structural` still makes. Its `setup` holds **four**
`IJ.setupDialog` sites: `:39` under `equals:clear`, `:41` under `equals:draw`, `:48` under
`equals:outside`, and `:53` — the last `else` of the chain — under nothing. Every row of the class
keeps `:53`; each of three rows keeps one more. No row lost the family.

### Why the disjunction is the same ticket

`pattern.search(line)` kept the **first** literal, so `arg.equals("fliph") || arg.equals("flipv")`
read as `equals:fliph` alone. While reach came from the method that was invisible: a guard only ever
widened a *helper's* reach, and every helper here is reached by some arm. The moment a guard decides
a statement it becomes a false **exclusion**, and `Flip Vertically` would have read as unable to
reach a line ij1 admits it to — `SETUP_DIALOG_ROWS` 75 instead of 76. `_guard_tests` returns every
test on the line and `_admits` takes any of them.

**A conjunction is treated the same way, and in this tree that is exact rather than merely safe.**
Nine lines hold two tests. The two that also hold an `&&` parenthesise the pair —
`if (isTextRoi && (arg.equals("draw") || arg.equals("fill")) && ((TextRoi)roi).getAngle()!=0.0)`,
`Filler:24` and `:59` — so admitting either is what ij1 does. No line in the tree joins two tests
with a top-level `&&`, which is the one shape that would want admits-**all**; `GUARD_SHAPES`
pins that population at two so the decision is re-read if it stops being free. Union either way,
because a guard that admits too few **drops** a site, and a dropped site is a fork nobody can see.

### Four shapes that are not a branch condition, and none of them moves a cell

A statement-level basis makes a mis-read guard **decisive**. Each of these was harmless while reach
came from the method, and each becomes a wrong exclusion the moment it comes from the line, so the
guard reader drops all four rather than believing them:

| shape | lines | the specimen |
| --- | --- | --- |
| negated | 4 | `URLOpener:27`, `if (!urlOrName.equals(""))` |
| an assignment's right-hand side | 8 | `Resizer:26`, `boolean crop = arg.equals("crop");` |
| passed as an argument | 1 | `LutLoader:64`, `showLut(fi, arg.equals(""));` |
| inside a comment | 1 | `ImageMath:49` |

`URLOpener`'s is the sharpest: its guard read as admitting the empty argument **alone**, where ij1
admits every argument but it. `Resizer`'s branch is the `if (crop)` further down, on a local this
walk does not follow, so the assignment gates nothing at all. `LutLoader`'s call is unconditional
and takes the test as a *flag*, so reading it as a gate charged `showLut` to the one row whose
argument is empty and dropped it from every other.

**The accept rule is asked of the line's first test and not of each one**, which is the difference
between reading a statement and reading a neighbour. `Macro_Runner:56` is why:
`boolean fullPath = name.startsWith("/") || name.startsWith("\\") || …` is an assignment, and its
second term sits behind a `||` exactly like a conjunct of a real condition — so per test, that line
yields a guard from a statement that gates nothing. Prefix negation comes off before the question is
asked, which is what puts `Concatenator:45`'s `macro = !arg.equals("")` in the census as an
assignment and `Animator:31`'s `… && !arg.equals("options")` as a negation.

Negation is read on a **stack of open parentheses**, not on the character next door, because
`ij.plugin.Selection:36` spells it `if (!(IJ.isMacro()&&arg.equals("none")))` — a `!` on a group two
terms wide. The comment test is the whole line and **not** a strip at the first `//`, because 17
lines of this tree carry `//` inside a test's own literal, `Editor.java:524`'s
`code.startsWith("// include ")` among them.

The rule for what a test may sit behind is an **allowlist** — an `if`'s open parenthesis, a `&&` or
a `||` — and that direction is the argument for it: a shape nobody has read reads as *no guard*, and
no guard leaves the branch open. Widening cannot hide a fork; narrowing can.

**None of these four moves a committed cell**, which is the `0` in the table above. They are in
because the population that matters is the lines a fork site could land on, and `GUARD_SHAPES`
counts fourteen tests over thirteen of those. One consequence is visible elsewhere:
`Concatenator`'s entry in the `reached both ways` residue came from `macro = !arg.equals("")`,
a negated test on an assignment, and it is gone.

### What this leaves open

`GUARD_SHAPES` is the census, and its last key is the residue:

```
tests=287, guards=265, dropped_negated=4, dropped_assignment=8, dropped_argument=1,
dropped_comment=1, two_tests_and=2, outside_owner=23
```

**23 dispatch tests sit in methods that are not guard owners.** The walk computes guards inside
`run`, `setup` and `showDialog`, where ij1 dispatches; a test on the stored argument anywhere else —
`ij.plugin.filter.ImageMath.dialogItemChanged:485` is the worked case, three literals on one line —
gates statements this file still reads as reached by the whole method. That is the same shape #179
fixed, one level further in, and it is a *reading* rather than a defect with a row behind it: no
committed cell is known to move.

> **The 23 is two numbers and this paragraph could not see it.** #212 derived the population
> instead of counting it: 12 are the class's stored field and 11 are a variable that merely shares
> a name with an entry method's parameter. §18 is the whole account, and the census above is what
> the split moved. This block is left as it was written, because it is the reading #212 refuted
> and not a sentence to correct.

Also unchanged: a hand-off's own arg-gate (`via`, 125 sites, #142), still open. The
declaration-as-self-call edge ([#190](https://github.com/aseeber/PyFiji/issues/190)) was the
second item here and is closed — §15 — and what it left behind is one site reached by two
*other* defects that each measure zero alone ([#225](https://github.com/aseeber/PyFiji/issues/225)).

## 14. The fork is not row-local, and one unticked box moved another row's cell (#189)

Everything above prices the fork **per row**: `macro-fork.tsv` says which arm each of the 424 cells
records, and the cost of driving through `IJ.run(label, options)` is that 174 rows are evidence
about one arm of two. That framing has a hole in it, and #189 measured the hole.

`getNextBoolean` reads the checkbox's state and discards it, answering `isMatch(options, key + "
")` (`GenericDialog.java:1340-1354`), and no key of `command_effects.js`'s one options string can
match — so **every checkbox of every dialog in the reference read `false`.** For most rows that is
exactly the click-on-OK arm this document defends. For a checkbox whose value goes into a
**static**, it is not: the write outlives the row.

`Edit ▸ Options ▸ Conversions...` is the measured instance. Accepted with every box unticked, it
runs

    ImageConverter.setDoScaling(gd.getNextBoolean());     // Options.java:186
    Prefs.calibrateConversions = gd.getNextBoolean();     // :187

and `doScaling` is a `private static` initialised `true` that nothing persists and nothing resets.
So one row's fork changed **another** row's cell: `Image ▸ Type ▸ 8-bit` on the 16-bit specimen
records the *unscaled* conversion — a blank white stack — where a click on a fresh Fiji produces
the scaled one. Both digests are reproducible from the specimen's bytes with no launch, which is
what makes this a measurement rather than a reading; `tools/static_writers.py` is the census and
ADR 0014's #189 section the ruling.

**The general form.** The fork's cost is row-local only where the dialog's answer dies with the
dialog. Where a widget writes a static, the fork's cost is *every row after it in the walk*, and
`macro-fork.tsv` has no column for that because it is not a property of the row it happens to. The
population is small and counted — 113 checkbox writes to a static, 85 of them the identity because
the target already defaults to false, 28 that change something, 13 that outlive their row — and the
exposure was measured at one cell over a 292-row window. But "one arm of two" understates the fork
for those 13, and this section is the correction.

## 15. A declaration is not a call, and two defects that mask each other (#190)

[#190](https://github.com/aseeber/PyFiji/issues/190). `_SELF_CALL` is
`(?<![\w.])(?P<name>[a-z]\w*)\s*\(` and cannot tell `showDialog();` from `public void showDialog()
{` — in both the name is preceded by a space rather than a dot. Where that line falls inside some
*other* method's span, the declaration reads as an unguarded call from that method, and an
unguarded edge is what puts a gated site back into the structural set. That is the one direction
the looseness was argued to be safe in.

### The looseness rule was about a body and was written as if it were about a line

`_SELF_CALL`'s own comment made the case for being over-wide: an extra edge makes an argument's
reach *larger*, which widens `one arm of two` rather than shrinking it, so the error cannot hide a
fork. **That argument is sound and it is about a method body.** Applied to a signature line the
same looseness runs backwards: the spurious edge is `free` rather than `guarded`, and a `free`
edge is how a site the row cannot reach becomes a site charged to every row of the class. The rule
is restated rather than dropped, and `_self_calls` is where the restatement lives.

### The defect has exactly one shape, and that is why the fix is one predicate

| | |
| --- | --- |
| declaration edges over the 155 row-backing classes | **537** in **29** classes |
| of those, the name the line itself declares | **537** |
| signature lines in the whole tree | 7477 |
| holding a second lowercase name | **0** |

Every one is a declaration read as a call *to itself*. Not one is another method's name arriving
in a parameter list or a `throws` clause, in the row-backing classes or anywhere else in ij1. So
the predicate can skip the whole line instead of subtracting a name, and skipping is safe on
grounds Java gives rather than on a count: a method signature cannot contain a call, and
`_signature` requires the line to *end* in `{` and hold no `;`.

The 7477/0 row does more than confirm the 537. A narrower fix — drop only the declared name, keep
the rest of the line — is behaviourally identical over the whole tree, so a mutation pass names it
as a survivor. It survives because the language says so, which is why it is recorded as an
equivalent mutant rather than chased.

**The residue this does not clear, named because it is not zero.** A method whose whole body is on
its signature line is not a `_signature` match at all (that pattern needs the line to *end* in
`{`), so `void f() { g(); }` keeps both edges — `g`, which is real, and `f`, which is the same
mistake one line smaller. `tools/mechanism_reach.py` counts 258 such declarations in the tree, 62
of them calling out, and `macro_fork` has no span for any of them, so none reaches a fork site.

### What it moved, which is two cells and no row

| | before | after |
| --- | --- | --- |
| `structural` attributions | 461 | **459** |
| `arg` attributions | 102 | **103** |
| `OVERLAP` | 6 over 3 sites | **4 over 2 sites** |
| rows changing verdict | — | **0** |

Both cells are `ij.plugin.Compiler`, whose `run(String arg)` at `:31` and `run()` at `:318`
collapse into one span covering `:31-322`, with `public void showDialog() {` at `:268` inside it:

* `Compiler...` (`arg=options`) had `structural:checkbox@Compiler.showDialog:273` and now has
  `arg:checkbox@…` — **the same site on stronger evidence**, because `equals:options` is what
  reaches it.
* `Edit...` (`arg=edit`) **loses the site outright**. It never reached `showDialog`.

`ij.plugin.Concatenator` is the control and it must not move: its `run(String arg)` calls
`showDialog()` unguarded at `:46`, so `showDialog` is genuinely structural there. A suppression
that took both would be narrowing, and narrowing is the direction that hides a fork.
`test_the_pair_that_discriminates_the_declaration_edge` is the pair, against the real tree.

**537 edges came out of the walk and 535 changed nothing**, because a spurious edge only shows
where it lands on a fork site. `BASIS_COUNTS` is the only ratchet in the repo that saw this fix at
all — `VERDICT_ROWS`, `SITE_COUNTS` and `GUARD_SHAPES` are all unmoved — which is the case for
counting attributions and not just rows, made once more by a ticket that could not have been seen
any other way.

### Not collapsing overloads is a real defect and it is not this one

The ticket asked whether the fix is to skip signature lines, to stop collapsing overloads, or
both, and told the answer to price the second first. Priced:

| model | `structural` | `arg` | `class-level` | rows moved |
| --- | --- | --- | --- | --- |
| as committed before #190 | 461 | 102 | 28 | — |
| skip signature lines | **459** | **103** | 28 | 2 |
| one span per signature, collapse kept out | **459** | **103** | 28 | 2 |
| both | **459** | **103** | 28 | 2 |

**All three land on the same table.** They differ only in the size of the closures underneath it:
summed over the 155 classes, `|structural|` is 862 as committed, 812 skipping declarations, 803
per signature and 802 with both — so not collapsing removes 59 method-memberships where skipping
declarations removes 50, and **not one of the extra nine reaches a fork site**. `guard_at` is
identical at 800 in all four, which is worth saying plainly: the collapse does not corrupt the
statement-level answer, because a guard closes on brace depth before the union span leaves the
method that set it. #179's mechanism is what protects #190's.

So the collapse stays, for now, and the reason is that it is 544 swallowed methods and 11 814
lines of extra span with no measured consequence — a fix wanting its own reading, not a drive-by.
It has one, and it is [#225](https://github.com/aseeber/PyFiji/issues/225), for a reason that is
more interesting than the collapse.

### Two defects that mask each other, and what that does to one-defect-per-commit

`OVERLAP` is two entries after this. `ij.plugin.filter.Printer.print` is genuinely called both
ways and is right. `ij.plugin.Compiler.open` is not, and it survives on **two** unguarded paths at
once:

* the **terminal `else`** of the argument chain — `run:36` falls through to `compileAndRun`, which
  calls `open` at `:52`, and the branch is guarded by the negation of `edit` and `options`, which
  no guard in this file can spell;
* the **collapse** — `edit()`'s body sits inside `run`'s union span, and it calls `open` at `:45`.

| model | `structural` | `arg` | `OVERLAP` |
| --- | --- | --- | --- |
| as committed | 459 | 103 | 4 / 2 sites |
| no collapse | 459 | 103 | 4 / 2 |
| no terminal-`else` edge | 459 | 103 | 4 / 2 |
| **both** | **457** | **104** | **2 / 1 site** |

**Each alone measures exactly zero.** That is not a fact about `Compiler`; it is a hole in the
discipline #163, #185 and #190 all rest on. Removing one defect per commit is right because it
keeps a moved cell attributable to one cause — but where two defects reach the same site by
different paths, measuring them one at a time returns zero for both, and a programme that prices a
defect by what removing it moves would rule each of them harmless in turn. **A zero from a
one-at-a-time measurement is not evidence that a defect is harmless.** `CONTEXT.md`'s
hundred-and-forty-fourth caution, and #225 owns the pair.

The probe that found this over-counted first, and the correction belongs here. Letting an `else`
inherit the literals of any argument test above it in the method gave 11 edges over 10 classes and
moved 20 attributions — 19 of them `ij.plugin.filter.ImageMath`'s `else` at `:464`, which attaches
to `if (gd!=null && gd.wasCanceled())` and has nothing to do with the argument. Requiring the
`else` to attach to the arg-test `if` gives **9 regions, 6 calling out, over 6 classes**. The
first reading was mine and it was wrong in the direction that flatters the finding, which is the
reading to distrust.

**And then it under-counted, which §17 measures.** Two of the four figures in the table above are
this probe's and are wrong: it modelled the terminal `else` as an **edge** in the call graph, so a
region whose body reaches a fork site *directly* was invisible to it. The `else` alone moves five
attributions rather than none, and both together move seven rather than two. The claim that
survives is the **collapse** row, and it is what `CONTEXT.md`'s hundred-and-forty-fourth caution
rests on: that defect really does measure exactly zero alone, and would have been discharged on
that basis.

## 16. A constructor is already a span, and the closure is what makes it a bad seed (#191)

[#191](https://github.com/aseeber/PyFiji/issues/191): twelve of the 155 row-backing classes
declare no framework entry method at all, so `entry_methods` comes back empty and the whole
structural set is empty with it. Every one is an `ij.plugin.frame` class whose `run(String arg)` is
inherited and empty, and the framework's unconditional call for them is the **constructor**. The
ticket asked whether the constructor becomes an entry point. It does not — and each of the three
findings that decide it corrects something the ticket, or this file, believed.

### The premise was wrong: `_SIGNATURE` already matches a constructor

The ticket costed the change as *"`_SIGNATURE` needs a second alternative (name equal to the
class's simple name, no return type)"*, on the ground that a constructor has no return type. The
modifier group in `_SIGNATURE` is **optional**, so the engine reads `public` as the return type and
the class name as the method name, and `public RoiManager() {` matches today.

| | |
| --- | --- |
| constructor spans `_SIGNATURE` already matches, whole tree | **309** in 138 of 352 files |
| of those, in row-backing classes | 32 in 20 classes |
| constructors it does miss, having no access modifier at all | 17 in 12 files |
| of those, in the twelve | **0** |
| sites the committed asset attributes to a constructor (`Class.Class:line`) | **0** |

So the change is one line in `entry_methods`, not a regex alternative, and the cost the ticket
priced — `_enclosing` attributing a site to a constructor, moving the `sites` column's method names
— is **already paid**: `_enclosing` names constructors now, and no site in this tree is in one.
Being a *span* and being an *entry point* are separate decisions, and only the second was ever open.

### The twelve are derived, and there are two superclasses rather than one

`no_entry_classes()` is the query — a row-backing class for which `entry_methods()` is empty — so a
thirteenth arrives as a failing check rather than as a silent omission from a table. Reading it
rather than listing it immediately corrected the ticket's own sentence, which named one superclass:

| superclass | classes | its `run(String)` | body |
| --- | --- | --- | --- |
| `PlugInFrame` | 9 | `:27` | empty |
| `PlugInDialog` | 3 | `:29` | empty |

`ij.plugin.frame.Channels`, `ColorPicker` and `ThresholdAdjuster` extend `PlugInDialog`, not
`PlugInFrame`. And the emptiness is a **reading** now (`empty_inherited_runs`) rather than an
assertion: twelve rows' verdicts rest on it, which `docs/agents/measuring.md` says makes it the kind
of claim to make the output of something. Both bodies are empty today and the reading is what will
notice when a bumped tree gives either one a statement.

### The price, measured across the whole table

| | `structural` | `arg` | `class-level` | rows whose verdict moves |
| --- | --- | --- | --- | --- |
| as committed | 459 | 103 | 28 | — |
| constructor as an entry point | **473** | 103 | **14** | **1** |

Every one of the fourteen is on one row, `ROI Manager...`, and every one is false: `delete`, `open`,
`saveOne`, `saveMultiple`, `multiMeasure`, `multiCrop`, `removePositions` and `scale` are button
handlers, and the row clicks a menu item and gets a window. The other eleven classes gain nothing at
all, and no class that already *has* a framework entry method gains anything either — the
constructor's closure is inside the structural set already or adds nothing to it.

Note the direction. `class-level` falling from 28 to 14 makes the tool read as **more resolved**
while being less correct, which is the one move this table exists to refuse: `class-level` is an
admission, and trading an admission for a false claim is exactly what #164 fixed in the other
direction. `ctor_seed_price()` is that figure and `CTOR_SEED_PRICE` pins it.

### The cause is one edge, and cutting the other two moves nothing

`ij.plugin.frame.RoiManager.runCommand(String cmd)` is a **second dispatcher** with
`run(String arg)`'s exact shape — `if (cmd.equals("add"))`, `else if (cmd.equals("add & draw"))`,
on down the class's whole macro API. `setOverlay:2913` calls it with the literal `"show all"`, and
`_GUARD_OWNERS` is `{run, setup, showDialog}`, so no guard is computed inside `runCommand` and every
branch's helper is a **free** edge. Three candidate causes sit on that funnel and only one carries
it:

| what is cut | fork-site methods the constructor reaches |
| --- | --- |
| nothing, as committed | **8** |
| the inherited-name collision at `showWindow:132` | 8 |
| the overload collapse, [#225](https://github.com/aseeber/PyFiji/issues/225) | 6 |
| `runCommand`'s outgoing edges | **0** |

The middle two are the two edges of the shortest path. `add("Center", scrollPane)` is
`java.awt.Container.add(String, Component)` and not this class's `add(Roi, int)` — a name
collision with an inherited method, which `_self_calls` cannot see. And `add`'s union span
swallows `addRoi:424`, where the `updateShowAll()` on that path actually lives, which is the
collapse #225 owns.

**The collision alone measures zero**, because the shortest path is not the only path: cut
`showWindow -> add` and `showWindow -> addPopupMenu -> add` carries it instead. That is
`CONTEXT.md`'s hundred-and-forty-fourth caution reproduced in a second class and a second pair, one
ticket after it was written on a single specimen — and it was not looked for. The caution's
population was one; it is two.

So the constructor seed is takeable the day `ctor_seed_price()` reaches zero, and
[#226](https://github.com/aseeber/PyFiji/issues/226) owns getting it there. The pin is the point:
#191 declined a change **on a number**, and a decision not to change something is only as durable
as the reason for it, so the number is a ratchet rather than a paragraph — `CONTEXT.md`'s
hundred-and-forty-fifth caution.

### What the four rows claim meanwhile, and why there is no fifth basis

Four of the twelve hold a fork site — `RoiManager`, `ThresholdAdjuster`, `Recorder`, `Fitter` —
carrying **21 `class-level` attributions and 3 `via`**, and no `structural` or `arg` at all. All
four rows are `needs a reading`; seven of the remaining eight are `no fork site` and
`ij.plugin.frame.ColorThresholder` is `refused`. **`needs a reading` is the resting state, decided
rather than left over**, and it is deliberately weaker than the truth: for these four the true
answer is *reaches no site at all*, and proving that needs the same sound closure the constructor
seed is waiting on. An admission that is weaker than the truth is the safe direction; a claim that
is stronger is not.

The ticket also asked whether an AWT listener wants a **fifth basis** — *reached only by a later
user action*. It does not, for two reasons and the first is measured. Each of the twelve classes
backs **exactly one row**, so a per-method answer uniform across a class's rows carries no per-row
information whatever, which is #164's own finding about what a table cannot show. And computing it
would need the closure to be sound: a `listener` basis derived from this walk would encode
`runCommand`'s free edges as an answer, and the point of `class-level` is that it does not.

## 17. `else` is a guard, and the two defects that hid each other are gone (#225)

[#225](https://github.com/aseeber/PyFiji/issues/225) is §15's last paragraph taken up. Both halves
landed in one commit, which the one-defect-per-commit discipline forbids and this pair licenses,
and the accounting the exception owes is the four-model table below rather than a commit message.

### The negation is one prefix, because De Morgan says it can be

The ticket asked whether the terminal `else` wants a third guard shape or whether `_admits` grows a
sense of the chain. It is a shape, `_NEGATION`, and it is a **prefix on a whole guard** rather than
a mark on each alternative:

    not:equals:edit||equals:options

The `else` of `if (arg.equals("edit")) … else if (arg.equals("options")) … else …` admits every
argument that no literal above it admits, and `!(a || b)` is `!a && !b`. So `_guard_tests` is
untouched, `_admits` grows one line, and the one guard in this file whose sense is **all** gets
there by negating an **any**. It is unambiguous by construction: a guard always begins with one of
the four test kinds, so nothing un-negated can begin with the prefix.

`terminal_else_regions()` names all **12** places it fires, over 11 classes, and `TERMINAL_ELSE`
pins the count. `python tools/macro_fork.py --else` prints them with the complement spelled out,
because this is the one reading here that **takes reach away**: everything else in this file widens
when it is wrong, and a widening cannot hide a fork. A wrong negation can.

### The reading that flatters the finding, found for the second time on the same ticket

§15 records the probe over-counting by letting an `else` inherit any test above it. The tightened
reading has its own version of the same failure, and `ij.plugin.filter.Filler.setup` is where it
surfaced:

```java
// ij/plugin/filter/Filler.java:49-53
} else if (roi!=null && roi.getType()==Roi.POINT && arg.equals("fill")) {
        IJ.error("Fill", "Area selection required");
        return DONE;
} else
    return IJ.setupDialog(imp,baseCapabilities+SUPPORTS_MASKING);
```

`_guard_tests` reads `equals:fill` off `:49` like any other link, and the union-for-a-conjunction
reading it does that under is documented as safe on the ground that *"a guard admitting too few
drops a site"*. That is true positively and **false under negation**: spending `fill` into the
chain puts it in the `else`'s complement, and `Fill` stops reaching `:53` — which ij1 runs for
exactly that row whenever the selection is not a point. Negating a guard that admits too many
refuses too many.

So `_sole_test` refuses a link whose condition holds anything besides argument tests, leaving its
literal admitted by the `else`. **17 of the 265 guards are refused this way** and the figure is in
`GUARD_SHAPES`, because a looseness with a number is a decision and a looseness without one is a
shrug. Filler's `else` therefore negates four literals and not five, `Fill` keeps `:53` with its
basis moved `structural` to `arg`, and `Label` — whose branch returns at `:44` — loses it.

### The four models, re-measured

§15's table has two wrong rows and the correction is the point of this section. Its probe modelled
the terminal `else` as an **edge in the call graph**, so it could only see a region that calls a
method of the class. Four of the twelve do. The other eight reach a fork site *directly*, on the
statement `_basis` has read since #179, and `Filler.setup:52` — body `return IJ.setupDialog(imp, …)`,
no call at all — is one of them.

| model | `structural` | `arg` | `OVERLAP` | summed \|structural\| |
| --- | --- | --- | --- | --- |
| as committed before #225 | 459 | 103 | 4 / 2 sites / 2 classes | 812 |
| collapse removed, `else` left ungated | 459 | 103 | 4 / 2 / 2 | 802 |
| `else` guarded, collapse left in | 454 | 104 | 4 / 2 / 2 | 807 |
| **both** | **452** | **105** | **2 / 1 / 1** | **786** |

**One of the two still measures exactly zero alone, and that is the caution's specimen.** The
collapse moves nothing on its own — 459/103, `OVERLAP` untouched — and a programme pricing it by
what its removal moves would discharge it, twice, as #190 nearly did. The `else` moves five, all of
them `Filler.setup:53`. Together they move seven, and the last two are `Compiler.open:219`, which
is reached down both paths and so is masked by either. So the hole in one-defect-per-commit is
narrower than §15 stated and it is still a hole: it takes only **one** of a masking pair to score
zero for the pair to be discharged.

**#190's own counterfactual is now checked rather than quoted.** It priced the per-signature walk
at 802 summed `|structural|`, and putting the union back — with the `else` left ungated, so the
per-signature walk is the only difference — lands on exactly 802.
`test_every_declaration_edge_in_the_tree_is_the_line_s_own_name` restores each defect in turn and
asserts all four figures, which is what makes them a measurement rather than a memory.

### What it cost elsewhere, all of it in the direction that says more

* **One row's verdict.** `Label` left `one arm of two` for `no fork site`, which is the *stronger*
  reading — it reaches no fork at all, so its invariant cell is unconditional. `SETUP_DIALOG_ROWS`
  is 75, having gone 78 → 76 → 75, and every step was a narrowing justified line by line.
* **`OVERLAP` is one entry and stops shrinking.** What is left is `Printer.print`, genuinely called
  both ways. Every other entry this comment ever carried has been explained and removed, and the
  standard the shrinking was for — *small enough to name* — is now *nothing left to name*.
* **`CTOR_SEED_PRICE` fell from 14 to 11 without anybody re-costing it.** #191 declined the
  constructor seed on a measured price and predicted that undoing the overload collapse would take
  the constructor's reach from 8 fork-site methods to 6. #225 undid it for unrelated reasons and
  the ratchet caught the consequence: `multiCrop:1352,1353` and `scale:2411` left, all three of
  them false claims. That is `CONTEXT.md`'s hundred-and-forty-fifth caution paying for itself,
  which nothing in this repo had yet observed happening.
* **`GUARD_SHAPES["outside_owner"]` did not move, and it could have.** A helper swallowed by a
  union `run` span read as being inside a guard owner and now reads as its own non-owner method,
  so #212's population was at risk of growing by an artefact. None of the 544 swallowings holds a
  dispatch test, so the 23 is the same 23.

### What is left

`SPAN_UNION` pins the road back — 544 swallowings of 376 methods in 28 classes, 11 814 lines of
excess span — so the day ij1 stops declaring a method between two overloads the check says the
union would now be free, instead of a comment going on saying it is not. The 544 is #190's figure
and the 376 is its correction: 544 counts `(union span, method it swallows)` **pairs**.

Two residues, both measured rather than hypothesised.

`ij.plugin.Projector:569` writes `} else` with its `if` on the *next* line, which `_branch_opener`
reads as a terminal `else`. It fires on nothing today — no chain is live there — and if it ever did
it would negate one branch early, which widens the `else`'s guard rather than narrowing it. That is
the safe direction, which is why it is a note and not a fix.

**A guard is replaced by a branch, never stacked, and a sibling branch that sets no guard of its
own therefore inherits the previous one's.** That is a narrowing and so the shape worth looking
for, and it was looked for: 14 `else`/`else if` lines in the row-backing classes carry a live
guard they did not set, of which 2 sit at the depth of the `if` that set it — and reading all of
them, **every one is a nested `else` genuinely inside the guarded branch**, so the inherited guard
is the right answer. `ij.plugin.filter.Filler.setup:38` is the pattern: an `else` inside
`if (arg.equals("clear"))`, whose `IJ.setupDialog` at `:39` really is `Clear`'s alone. None of the
fourteen is a fork-site line. So the shape exists, does no harm here, and would want its own
ticket if a re-fetched tree gave it one — not a negation but a **stack**, which is a different
change from this one.

## 18. The limit was 23 and it was two limits (#212)

[#212](https://github.com/aseeber/PyFiji/issues/212) took up §13's *What this leaves open*: 23
dispatch tests sat in methods that are not guard owners, where the statement walk computed no guard
at all, so a fork site in one of their branches read as reached by every row of the class. The
ticket asked for the population to be **derived rather than quoted**, and deriving it is what found
the defect.

### Only 12 of the 23 are the row's argument

`guard_shapes` reads every line of a class against the **class-wide** pattern — the union of every
entry method's parameter name with every field the argument is stored in. That is deliberate inside
a guard owner and it is what makes the census a census of lines. Outside one it cannot tell a scope
from a spelling, so a helper's own `String arg` parameter counted as a dispatch test on the row's
argument. `python tools/macro_fork.py --outside` prints all 23 with the ruling on each:

| where | tests | what the name is |
| --- | --- | --- |
| `ij.plugin.filter.ImageMath.dialogItemChanged:480-495` | 12 | the **field** `setup` stored at `:45` |
| `ij.plugin.Colors.getColors:271` | 1 | the loop variable of `for (String arg: moreColors)` |
| `ij.plugin.Hotkeys.installHotkey:32` | 1 | the row's argument, in an assignment |
| `ij.plugin.MacroInstaller.installFile:248` | 1 | `installStartupMacros`'s local, in an assignment |
| `ij.plugin.MacroInstaller.installFromIJJar:294` | 1 | `installFromJar`'s parameter, on a new instance |
| `ij.plugin.Macro_Runner.runMacroFile:72,74` | 3 | `run`'s **local** `path`, passed in |
| `ij.plugin.MeasurementsWriter.save:38` | 1 | the row's argument, whole |
| `ij.plugin.SimpleCommands.showDirectory:224,238` | 2 | the argument with `showdir` struck out, then lower-cased |
| `ij.plugin.ZProjector.run2:179` | 1 | the row's argument, in a condition that is not only about it |

A **field** is one variable in every method of its class. There is no call site to resolve, so the
walk reads it wherever it finds it: `reach` now computes `guard_at` in every method and reads a
non-owner one against `_outside_pattern`, which is the stored field and nothing else. `_GUARD_OWNERS`
still decides the **call graph** — `calls`, `guarded` and `free` are written for an owner alone, so
`structural` and `per_arg` are bit-identical and the change can only ever take a *statement* away.

A **parameter** is not, and the eleven that remain are ruled method by method in
`NAME_SCOPE_RULINGS` rather than left as a count. `--check` goes red both ways: an unruled residue
method is a reading nobody has done, and a ruling naming a method that has left the residue is a
ruling about a line nobody can find.

### It moves zero attributions, and that is not the same as decoration

`BASIS_COUNTS` does not move: 452 / 105 / 28 / 125, unchanged, and the asset re-derives
byte-identically. No fork site in this tree is in `ImageMath.dialogItemChanged` — the seven guarded
lines hold `gd.getNextNumber()` and `gd.getNextString()`, which are the five readers §3 rules are
*not* a fork.

The ticket warned about exactly this: *a widening that moves nothing is still worth having; a
narrowing that moves nothing is not*. What makes this one worth having is the size of the region it
covers rather than the size of what it moved. `OUTSIDE_SHARE` is derived and pinned:

**222 of the 478 fork sites are in a method that is not a guard owner, carrying 200 of the 585
decided attributions.** A third of this table sat in a region where no guard was computed, and what
kept it correct was a fact about where ij1 happens to put its dispatch tests — not a property of the
walk. `docs/agents/measuring.md`'s rule is *count how many of your specimens exercise the branch,
and if the answer is zero the branch is decoration*; the branch here has 200 specimens and it is the
**test** that has none.

### The road not taken, and it is right once and wrong twice

Reading a helper's own parameter as the row's argument is interprocedural, and `PASS_THROUGH_PRICE`
is what it would buy — **one attribution, over one row, in one class**, and it is a *correct* one.
`ij.plugin.MeasurementsWriter.run(String path)` calls `save(path)` unchanged from its only call site
(`:13`), `save:38` tests `if (path.equals(""))`, and the class's single fork site — `new SaveDialog`
at `:39` — is inside that branch. The class's one row has argument `""`, so `save-dialog@save:39`
would go `structural` to `arg`: the same claim on better evidence.

What it rests on is already false twice in the same tree, and both cost nothing only because those
classes hold no fork site:

* `ij.plugin.SimpleCommands.run:56` calls `showDirectory(arg.replace("showdir", ""))` and the callee
  reassigns the parameter at `:221`, so `arg.equals("image")` at `:224` tests a third value. Under
  the pass-through reading all 24 of the class's rows would be refused from any site in that branch.
* `ij.plugin.Colors.getColors:271`'s `arg` is a loop variable of a static varargs helper, and is not
  the row's argument under any reading at all.

Narrowing is the direction that hides a fork, so the road is priced and not taken — `CTOR_SEED_PRICE`'s
idiom, `CONTEXT.md`'s hundred-and-forty-fifth caution. **Reaching zero does not make it takeable**,
which is the one way this pin differs from that one: zero here would mean the single right answer had
gone too.

### The other half of *a field is one variable*

`ij.plugin.AVI_Reader` stores the row's argument in a field called `path` (`run:303`) and then takes a
`String path` **parameter** in five other methods — `openVirtual:354`, both `open` overloads,
`readAVI:558` and `openAndReadHeader:628`. In those five the field is hidden and the name is a third
variable again, so `_shadows` keeps the walk out of them and `SHADOWED_FIELDS` pins the population at
5 spans in 1 class. None of the five holds a dispatch test today, which is why the split above reads
11 and not 16 — but the branch has real inputs, which is the test #233 applied before deleting a
defence nothing could exercise.

### What §13's residue leaves open now

`GUARD_SHAPES`, after:

```
tests=299, guards=272, dropped_negated=4, dropped_assignment=8, dropped_argument=1,
dropped_comment=1, two_tests_and=2, outside_field=12, outside_owner=11, refused_negation=17
```

`tests` and `guards` move with the twelve the walk now reads; nothing else in the dict does, and
`refused_negation` staying at 17 says all seven of the new guard lines are nothing but argument
tests. The six union-span sites #212 also named — `Compiler:219,273`, `ScaleDialog:73,98`,
`ContrastAdjuster:689,884` — are gone as a class, taken by #225's `_walk_spans`; that half of the
ticket came free, exactly as it predicted it might.

Still open: the eleven, ruled but unread by the walk, and a hand-off's own arg-gate (`via`, 125
sites, #142).
## 19. The guard model is recursive, and three causes in series (#226)

[#226](https://github.com/aseeber/PyFiji/issues/226) asked one question — *is the guard model
recursive, or is `_GUARD_OWNERS` simply the wrong shape?* — and the answer is the first.
`_GUARD_OWNERS` names the methods a chain on **the row's** argument can live in, and it is the right
answer to that question. What the walk had no second question for is ij1's **other** kind of
dispatcher: a method that dispatches on a string of its own, handed to it as a literal by some other
method of the class. `ij.plugin.frame.RoiManager.runCommand(String cmd)` is `run(String arg)`'s exact
shape, and `setOverlay:2913` calls it with `"show all"`.

So a dispatcher is now **any method that tests its own first `String` parameter**
(`_dispatch_methods`), and a literal at a call site gates its branches exactly as the row's argument
gates `run`'s. That is the reading `arg_reach` already computed one level up, applied one level down.

### The population, and it reproduces the ticket member for member

**10 edges over 5** of the 155 row-backing classes (`dispatch_literals()`, `DISPATCH_LITERALS`).
The ticket's own figure, and the membership agrees as well as the total — which is worth checking
rather than assuming, because [#227](https://github.com/aseeber/PyFiji/issues/227) found a ticket
whose total agreed with its own table while the members did not.

The ten split 8 / 2 and **the two halves move reach in opposite directions**, which is the fact a
bare count hides and the reason `owner` is pinned beside `edges`:

| | where the literal lands | what the rule does |
| --- | --- | --- |
| **8** | a method `_GUARD_OWNERS` does not hold — `RoiManager.runCommand` ×4, `Recorder.record` ×2, `RoiManager.multiMeasure`, `Compiler.open` | **narrows**: the walk followed every branch's helper |
| **2** | `run` itself — `Commands.closeImage:144` `run("Close")`, `Selection.invert:677` `run("all")` | **widens**: `edges()` already held a guard owner to its *free* edges, so the branch the literal names was missing |

Narrowing is the direction that hides a fork, so the rule fires only where the literal is
**spelled**. `RoiManager.runCommand:2341`'s `open(Opener.makeFullPath(name))` passes an expression
and keeps every edge it had.

### The alternative the ticket asked to be priced, and it buys nothing

*"Whether `_GUARD_OWNERS` is a **set of names** at all, or whether any method with a `String`
parameter it tests is an owner."* Measured rather than argued, by widening `_GUARD_OWNERS` to every
dispatcher the tree holds — **29 names against 3**:

| | shipped | merged |
| --- | --- | --- |
| `GUARD_SHAPES.tests` / `.guards` | 299 / 272 | **306 / 277** |
| `GUARD_SHAPES.dropped_assignment` | 8 | **10** |
| `GUARD_SHAPES.outside_owner` | 11 | **4** |
| `GUARD_SHAPES.refused_negation` | 17 | **19** |
| `OUTSIDE_SHARE` | 222 / 200 | **205 / 172** |
| `ctor_seed_price()` | 0 | 0 |
| the asset | — | **byte-identical** |

**It does not do the gating**, which is the load-bearing half. With `_GUARD_OWNERS` widened, `reach`
reads a dispatcher against `dispatch_names`' pattern — built from `run`/`setup`'s parameters and the
stored field, *not* from the dispatcher's own — so `_arg_test` returns `None` for `runCommand`,
every one of its lines is unguarded, and every call is a free edge exactly as before. The gating
comes from `_dispatch_methods` either way, because the two ask about **different variables**.

What it does do is move five of `GUARD_SHAPES`' ten figures and cut `outside_owner` from 11 to 4 —
retiring **seven** of the eleven `NAME_SCOPE_RULINGS`, each of which is a reading somebody did of a
particular method's scope (§18). Every one of #179's four shape decisions was taken on those
populations. So the merge costs readings, moves no cell, and leaves the ticket's own number where it
already is. `_GUARD_OWNERS` keeps its shape.

### Three causes, in series on one path — and the ticket predicted they were independent

`CTOR_SEED_PRICE` was 14 before #225 and 11 after it. Getting it to 0 took three fixes, and the
finding is that they are not three independent contributions to one number. They are three links in
a single chain:

```
RoiManager()  -:102->  showWindow
              -:132->  add("Center", scrollPane)      <- (b) java.awt.Container.add, not this class's
              -:352->  addRoi  -:424-> updateShowAll  -:2026-> setOverlay
              -:2913-> runCommand("show all")         <- (a) every branch a free edge
                       -> delete, open, saveOne, saveMultiple, multiMeasure, removePositions
```

Priced one at a time, over the fork-site methods the constructor's closure reaches:

| fixes in force | fork-site methods reached |
| --- | --- |
| none (the committed reading) | **6** |
| the collision alone | 6 |
| the guard closing alone | 6 |
| the dispatcher literal alone | **2** |
| dispatcher literal **+** guard closing | **0** |

**The collision measures zero in every pair.** Two other paths out of `showWindow` — `addButton` and
`addPopupMenu` — reach the same place, so cutting the first link alone moves nothing. By
`CONTEXT.md`'s hundred-and-forty-fourth caution that is a *latent cause*, not a discharge, and it is
taken on its own evidence rather than on this number.

**The literal alone leaves 2 rather than the ticket's predicted 0**, and reading why is what found
the third cause. `saveOne` and `saveMultiple` arrive through `runCommand(String cmd, String name)`'s
`else if (cmd.equals("save"))` branch, which is **braced** — and `_guard_walk` was losing a braced
guard on the branch body's second line. That is the same masking shape as
`ij.plugin.Compiler.open` in §17, one level up: each of the pair measures zero without the other.

### A guard closed at the wrong depth, and it is one word

`_guard_walk` closes a guard when the brace depth falls back to `guard_depth`, and it set
`guard_depth` to the depth the **line** is entered with. On `} else if (cond) {` — the commonest
branch shape in ij1 — the leading `}` closes the previous link and the trailing `{` opens this one,
so `line.count("{") - line.count("}")` is zero, `after == depth`, and the guard was cleared on the
body's **second** line. The first survived only because `opened` is true on the branch line itself.

`_line_depth` already computes the depth the line's own statement sits at, and the chain bookkeeping
has used it since #225; the guard did not. `RoiManager.runCommand:2287-2291` is the specimen:

```java
} else if (cmd.equals("show all with labels")) {
    labelsCheckbox.setState(true);      // guarded by `equals:show all with labels`
    showAll(LABELS);                    // gated by NOTHING
    showAllCheckbox.setState(true);     // gated by nothing
```

**71 lines over 11 of the 155 classes, and zero attributions** (`braced_else_guards()`,
`BRACED_ELSE_GUARDS`). That is §18's shape exactly, and the same argument for taking it: a lost
guard reads as an unguarded line, so the region was **widening** and could not hide a fork. What it
could do, and did, is stop the recursive guard from resolving a braced dispatch chain. The two
readings are `GUARD_CLOSINGS`, kept so a test can restore the old one.

It surfaced in two other censuses at once, both correctly:

* **`OVERLAP` 2 → 10.** The eight arrivals are `ij.plugin.filter.Analyzer.resetCounter`, called from
  `setup:104` under `} else if (arg.equals("clear")) {` and from `reset:305` under nothing. Its
  guarded call is the *new* reading, so the method is now known to be reached both ways rather than
  only one. `structural` is still the true answer, so the per-arg entry is redundant rather than
  wrong — `Printer.print`'s position exactly. This is the one commit where this dict growing is not
  the defect its own docstring warns about, and the check that says so is that **no attribution
  moved**.
* **`TERMINAL_ELSE.calling_out` 4 → 5.** `ij.plugin.filter.Transformer.run:56` is a braced
  `} else {` whose call is on the body's second line, so the census reported a region that calls
  nothing where ij1 writes `rotateOverlay(-90)` into it. The negation is sound: `:47`'s
  `arg.equals("right")` under `:44`'s `right || left` makes the `else` exactly
  `Rotate 90 Degrees Left`. The region *count* did not move, which is what says no new negation was
  invented.

### The collision, measured before the rule was chosen — and it was two populations

The ticket's fourth criterion was to measure the inherited-name collision *before* choosing a rule
for it, and measuring is what found that the obvious oracle covers two different defects.

`_self_calls` matches a **name** and nothing else, so `add("Center", scrollPane)` at
`RoiManager.showWindow:132` — `java.awt.Container.add(String, Component)` — read as a call to this
class's `add`. Arity does not discriminate it: two of the three declared overloads take two
arguments, as the call does. The cheapest sound oracle is the argument's *type* where it is a
literal, because a string literal's type is spelled rather than inferred: if no declared overload
can accept a `String` first, Java is not calling this class's method.

By that oracle the population is **3 edges over 2 classes** — and reading them by eye, which is the
point of measuring first, shows the third is not a collision at all.
`ij.plugin.frame.ContrastAdjuster:1081` is:

```java
Recorder.recordString("setMinAndMax("+ResultsTable.d2s(min,2)+", "+ …);
```

The name is **inside a string literal**. `_SELF_CALL` refuses a preceding word character or a dot,
and a quote is neither. That is a different defect with a different fix, and it is **seven times
larger**: **21 edges over 8 classes** (`in_string_calls()`, `IN_STRING_CALLS`), most of them `run`,
written by `ij.plugin.BatchProcessor.itemStateChanged` (7) and
`ij.plugin.frame.ColorThresholder.generateMacro` (8), both assembling macro source as text.

So there are two rules and two pins:

* `_self_calls` masks string literals. A name in a string is not a call at all, so no reading of the
  callee's parameters is involved and no class has to be confirmed by eye.
* `_inherited_call` refuses a literal-first call no declared overload can accept, and declines to
  fire on a `_STRING_COMPATIBLE` or varargs first parameter — those are widening conversions and the
  rule would be guessing. With the string rule in front of it, what is left is **2 edges over 1
  class**, both `RoiManager.showWindow`'s.

`NAME_COLLISIONS` growing is the direction to read, because this rule *removes* an edge.

### The seed is taken, and the pin is kept

#191 declined the constructor seed and wrote that reaching zero would make it takeable. It reached
zero, so it is taken: `reach`'s default seed is `entry_methods(lines) | constructor_seed(lines)`.
The framework instantiates a plugin and *then* calls `run(arg)` — `IJ.runPlugIn` does
`newInstance()` before the cast at `IJ.java:216,244` — so the constructor is executed
unconditionally for every row of every class, not only for the twelve `no_entry_classes` names.
`no_entry_classes` keeps the framework-signature reading, which is what it is a census of.

Across all 155 classes the seed adds **87** method names to the summed structural closure (781 →
868) and moves **no attribution at all**. That is the whole argument for taking it: none of the 87
holds a fork site any row can reach.

`ctor_seed_price()` is **not** retired with the decision. Retiring a pin because the road was taken
is caution 145 read from the other side — a decision is only as durable as the number it was taken
on, and that is as true afterwards as before. It now compares the two seed *readings* rather than
the shipped one against a counterfactual, so it stays 0, stays derivable, and goes red on exactly
the event the argument turns on: ij1 growing an edge from a constructor to a fork site. The clause's
fault-planting test inverted with it — while the seed was out, the interesting direction was the
price falling to zero; now it is the price coming back up.

### What the twelve rows claim afterwards

**Nothing moved, and that is the answer to the ticket's fourth question rather than a failure to
reach it.** The asset is byte-identical: `BASIS_COUNTS` is unchanged at
`structural=452, arg=105, class-level=28, via=125`, and every one of `ROI Manager...`'s 18 sites is
`class-level` before and after.

The ticket expected `no fork site` — *the row shows a window* — and that verdict is **not** taken,
because it is not what the tool now knows. `class-level` says *this class holds sites and nothing
here decides whether this row reaches them*; `no fork site` is a positive claim that it reaches
none. Those twelve rows have no framework entry method, so the only path the walk can see is the
constructor's, and a `RoiManager` whose window a user then clicks reaches every button handler by a
route no static walk of this class follows. Reading the closure as exhaustive is what would license
the stronger verdict, and it is not exhaustive. #191's *"`needs a reading` is the resting state for
these four"* still holds; what changed is that the bound is now honest rather than accidentally
correct.

### What is left open

* The **eleven** of §18, ruled in `NAME_SCOPE_RULINGS` and still unread by the walk.
* A hand-off's own arg-gate (`via`, 125 sites, #142).
* `_dispatch_methods` is keyed on a **name**, with parameter names unioned across a dispatcher's
  overloads. Every dispatcher in this tree spells its parameter the same way in each overload
  (`runCommand` is `cmd` in all three), so the union is exact here; a tree that spelled two
  overloads differently would widen the test pattern, find more guards, and narrow the reach out of
  that dispatcher. `DISPATCH_LITERALS` is what would show it arriving.
* The recursive guard resolves a literal **one call deep at each site**, recursively through the
  closure. It cannot resolve a literal assigned to a local and then passed, which is the
  interprocedural reading §18 priced and declined for the row's own argument.

## 20. `no fork site` is a positive claim about one class, and `Edit ▸ Paste` refutes it (#304)

§7 already knows the bound this section is about and rescues one family from it. What it does not
have is a guard for the **verdict**, and transcribing `ij.plugin.Clipboard`
([#304](https://github.com/aseeber/PyFiji/issues/304)) walked into the gap that leaves.

**The claim.** `docs/wayfinder/macro-fork.tsv:95` records `Edit ▸ Paste` as `no fork site`, and §8
says what that means: not an absence but *"a **decided** answer: the row reaches no fork at all, so
its invariant cell proves a click outright instead of one arm of a choice"*. That is the strongest
verdict in the vocabulary — it is the one that promises a cell needs no arm-reading at all.

**The refutation, in two lines of ij1.** `Clipboard.paste` (`Clipboard.java:83-95`) ends in
`imp.paste()`, and `ImagePlus.paste` forks at `:2970`:

    if (IJ.isMacro()) { ... ip.copyBits(clipboard.getProcessor(), r.x+xoffset, r.y+yoffset, pasteMode); ... }
    else if (roi!=null) { roi.startPaste(clipboard); Undo.setup(Undo.PASTE, this); }

The two arms are not a detail of one call: a script gets the pixels blitted in place and a click
gets a **floating selection** it has to commit. They are the whole difference between a row PyFiji
could transcribe today and the mechanism gap `clipboard.MENU_GAPS` now names.

**Why the tool cannot see it, stated exactly.** `reach`'s own docstring is *"what one class's
source says"*, and `Clipboard.java` holds no `IJ.isMacro()`. The fork is one ordinary Java call
below the row's class. §7 measured that bound for the **dialog** families and priced widening the
scan — *"cheaper than widening the scan to every call between two ij1 classes"* — and that pricing
stands. What it also did, and did not say it was doing, was leave `macro-running` without the
second column the dialog families got: `Save As ▸ Tiff...` is rescued because its observable names
a path only the macro arm can write, and 24 rows are witnessed that way. `Paste`'s observable is
empty, so no column can rescue it and the verdict stands unchallenged in the asset.

**Two committed assets disagree, and the other one was right the whole time.**
`docs/wayfinder/empty-cells.tsv:14`'s discharge for this row names both arms:

> Assert the other arm from source — a clipboard whose crop differs in content moves img.px, and
> one differing in size takes :2956's true arm and moves img.roi (`setRoi(xCenter-w/2, ...)` at
> :2967). Then record the residue this cell cannot reach: the clicked arm at :2987-2990 does
> `roi.startPaste(clipboard)` + …

So the tree already held the reading `macro-fork.tsv` contradicts, in a different file, written by
a different ticket, about the same row. **Neither asset is wrong about what it measured** — one
walked a class and one read a cell — and nothing joined them until a build ticket had to answer
the row and read both.

**Not corrected here, and the reason is the pricing above.** Widening the walk to cross a class
boundary moves `no fork site` for an unknown number of the 149 rows that carry it, which moves
`BASIS_COUNTS`, the verdict table in §8 and every downstream attribution — a ticket in its own
right, and one that should start by counting how many rows are in `Paste`'s position rather than
by changing the scan. `tests/test_clipboard.py::test_the_macro_fork_verdict_for_paste_is_contradi
cted_by_the_source` pins the disagreement instead: it asserts the asset's verdict, asserts
`Clipboard.java` has no `IJ.isMacro()`, asserts `ImagePlus.java:2970` does, and asserts
`empty-cells.tsv` names the arm. Whichever of the four moves first is a finding, and a correction
that lands has to come here and delete the pin.

**The generalisable half is about the vocabulary rather than about this row.** A verdict phrased
as a *positive* claim inherits the scope of whatever derived it, and nothing in the asset carries
that scope — the row says `no fork site`, not `no fork site in ij.plugin.Clipboard`. §8's
paragraph arguing the verdict is *stronger* evidence than `one arm of two` is true only inside the
bound, and this is the first row measured to sit outside it.
## 21. `needs a reading` was a real request, and this is one taken (#288)

§20 refuted a verdict. This section does the other thing the vocabulary allows and nothing had
done yet: it **answers** one. Transcribing `ij.plugin.OverlayCommands`
([#288](https://github.com/aseeber/PyFiji/issues/288)) had to, because the row carrying the
verdict is one of the five that ticket built.

**The row and the request.** `docs/wayfinder/macro-fork.tsv:236` records
`Image ▸ Overlay ▸ Add Selection...` as `needs a reading`, with four sites and both arm columns
`unread`:

    arg:get-options@OverlayCommands.addSelection:101
    arg:macro-running@OverlayCommands.addSelection:102
    arg:get-options@OverlayCommands.addSelection:137
    arg:macro-running@OverlayCommands.addSelection:137

Two families, two lines, and it is the only one of the class's thirteen rows not resting at
`no fork site` or `one arm of two`. §16's rule names what that verdict is: *"the resting state,
decided by nothing"* — the tool declining to speak. Four sites over two lines is the shape it
declines on, because `get-options` and `macro-running` appear **conjoined** at both and the walk
attributes each family separately.

**The reading.** The two lines are two different forks and only one of them is about the arm a
cell records.

* **`:102` decides whether the row *removes* the overlay.**
  `macroOptions!=null && IJ.macroRunning() && macroOptions.indexOf("remove")!=-1` — three
  conjuncts, and the third is a keyword no gesture can supply. So the arm exists for a macro and
  for nothing else, and a click can never reach it.
* **`:137` decides whether `ij.gui.RoiProperties` opens.** `IJ.altKeyDown() || (IJ.macroRunning()
  && Macro.getOptions()!=null)` — so **every** macro-driven call of this row opens that dialog,
  reads it back, and writes three fields of the class's `defaultRoi` static (`:141-145`). A plain
  click opens nothing.

**So the reference recorded the macro arm, and its cell is the same either way.** That is the
part worth having in this document, because it is a bound on what the effect reference can settle
rather than a fact about this row. `command_effects.ovlStr`
(`tools/command_effects.js:1237-1245`) serialises an overlay as its size and then `getType()` and
the bounds of each element:

    s += ";" + ov.get(i).getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;

and every field `RoiProperties` can move on the ROI being added is a stroke colour, a fill colour,
a stroke width or a position. **None is watched.** The recorded cell
`img.ovl=1;0:4,4,8,8 > 2;0:4,4,8,8;0:32,32,16,16` and `undo=1>7` are therefore what both arms
produce, which is why the tier reads `invariant` and why no re-take could have filled the arm
columns in.

**The verdict was right and the instrument was right, and neither could finish.** `needs a
reading` is not `unmeasured` — it says a human has to look, and here what the human finds is that
the sites are real, the arms differ in ij1, and the reference is blind to the difference. That
combination has a name in §8's terms it did not have a row for: a fork whose arms are
**observably identical under the watched keys**. It is not `arms coincide`, which is 0 and means
the arms are the same *code*; the arms here are different code with the same footprint.

**The residue, and it is one key away.** `:102`'s arm and the dialog's *yes* at `:115-116` both
clear the overlay, and they differ in the **undo slot**: the macro arm is a bare `setOverlay
(null)` and the dialog's sets `Undo.OVERLAY` first. `undo` *is* a watched key, so the fork would
have been visible — to a reference that drove this row with no selection. The sweep's
precondition always has one, so the arm that discriminates is the arm nothing drove.
`tests/test_overlay_commands.py::test_the_macro_only_remove_arm_is_reachable_and_leaves_no_undo`
drives it through the port instead, on both doors, which is the cheapest form of the re-take and
needs no launch.

**Not corrected in the asset**, for §20's reason: `needs a reading` describes what the *walk*
could resolve, and the walk's answer has not changed. What has changed is that somebody has now
read it, and the place a reading lives is here.

## 22. `no fork site` upheld once, and `one arm of two` where the second arm never returns (#303)

§20 refuted a `no fork site`. Transcribing `ij.plugin.Animator`'s four remaining rows
([#303](https://github.com/aseeber/PyFiji/issues/303)) puts three more of them under the same
pressure and **all three hold** — which is worth a section only because of *why* they hold, since
one of the three shows a dialog and the refuted row did not.

**`Set Slice...` shows a `GenericDialog` and is still `no fork site`, and the reason is the widget
kind.** `macro-fork.tsv:181` says `no fork site` for a row whose whole body is
`gd.addNumericField("Slice (1-"+nSlices+"):", slice, 0)` and `imp.setSlice((int)gd.getNextNumber())`
(`Animator.java:383-388`). That looks like §7's dialog families and is not one:
`getNextNumber` passes **the widget's own text** as `Macro.getValue`'s default
(`GenericDialog.java:1195-1197`), so a key the options string does not carry is answered by the
field, and a click that presses OK without typing reaches the identical value. Six of
`GenericDialog`'s seven readers behave this way and `getNextBoolean` is the one that does not —
it reads `cb.getState()` and **discards it** (`:1340-1354`). So the fork is not *"a dialog"*, it is
*"a reader that throws its widget away"*, and this row has none.

Reproduced through the shipped transcription rather than argued: `tests/test_stack_window.py`
drives the row with the field untouched and gets `command-effects.tsv:181`'s empty cell, then types
a 7 into the field — the one thing `:1203`'s `text == original` test separates — and the slice
moves. Same code, two answers, no `IJ.isMacro()` anywhere in the path.

**`Animation Options...` is `one arm of two` and both arms are already measured, in two assets
that have never been read together.** `macro-fork.tsv:195` names the two `checkbox` sites at
`doOptions:239-240` and stops there, as §8's vocabulary asks it to. What the tree also holds:

| asset | arm | what it recorded |
| --- | --- | --- |
| `command-effects.tsv:195` | checkboxes all clear | `img.cal` fps `0 > 60`, `OK`, **3 ms** |
| `recorded-defaults.tsv:35` | the click's own recorded arguments, `speed=60 first=1 last=17 start` | `img.slice=1>4`, `stopped=animation`, **TIMED OUT at 300033 ms** |

**That is the largest arm-gap anywhere in this reference and the fork asset's verdict does not
carry it.** `one arm of two` is a true statement about a row whose unmeasured arm writes one number
and about a row whose unmeasured arm **never returns**, and the two are not the same risk to a
port. `Animation Options...` is the second: *Start Animation* is drawn ticked (`:226`,
`swin!=null && !swin.getAnimate()`), the macro arm reads it clear because no key can match, and the
click arm reaches `startAnimation` at `:262-263`, whose loop exits only when another thread clears
the flag. So the difference between the arms is not a value — it is whether the row terminates.

**Not a correction to the asset, for §20's reason.** The verdict describes what the walk resolved
and the walk is right. What is missing is a *severity*, and the vocabulary has no column for one;
the honest form of that finding is this table, joined by a build ticket that had to answer the row
and therefore had to read both files. `#155`'s recorded-defaults mode is the instrument that took
the second row, and this is the first time its `TIMED OUT` has been read as evidence about a fork
rather than as an instrument's own failure.
