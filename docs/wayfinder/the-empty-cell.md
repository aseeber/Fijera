# The empty cell: 81 rows, five reasons, and only 29 of them inert — #148

**[The 65 rows the reference recorded as moving nothing](https://github.com/aseeber/PyFiji/issues/148).**
ADR 0014:152-155 says an invariant row's evidence **is** the effect reference. For 81 rows of
`docs/wayfinder/command-effects.tsv` there is no cell to be evidence: the 41-key snapshot taken
before the row and the one taken after it are identical, on **both** specimens, so the cell reads
`-`.

`CONTEXT.md`'s fifteenth caution is why that matters — **an empty cell is not evidence of
inertness, it is absence of evidence** — and this reference has already been caught by exactly
that shape: `Edit ▸ Options ▸ Reset... ` recorded `-` while arming `Prefs.resetPreferences()`.

Read `tools/empty_cells.py` and `docs/wayfinder/empty-cells.tsv`; this is the part that belongs
in neither.

## 1. The rule

> **A row whose reference cell is empty closes on a per-row `kind` naming *why* it is empty,
> drawn from a closed vocabulary, because the discharge differs by kind — and the kind is
> authored from ij1's source, never derived from the cell.**

Six kinds in **precedence order**, because more than one can describe a row and only one names
the thing a build ticket must act on: `never measured`, `run-order artefact`,
`the fork's other arm`, `instrument gap`, `identity arm`, `true no-op`. The clause that decides
real rows: if ij1's substantive work was *itself* a no-op given the input, the kind is
`identity arm` even though some unwatched channel like the status bar was written — `instrument
gap` is for a row that did **real work** the keys cannot see.

## 2. The result, and it is not what the ticket assumed

| kind | rows | discharge |
| --- | --- | --- |
| `instrument gap` | **39** | build the instrument — [#156](https://github.com/aseeber/PyFiji/issues/156), [#158](https://github.com/aseeber/PyFiji/issues/158) |
| `identity arm` | **29** | assert the *other* arm against ij1's source |
| `run-order artefact` | 5 | [#163](https://github.com/aseeber/PyFiji/issues/163) |
| `the fork's other arm` | 4 | the other arm's measured cell (#144/#155) |
| `never measured` | 4 | a measurement, not an argument |
| `true no-op` | **0** | — |

**Nearly half the population is a row where ij1 did real work no watched key can see**, and that
is the answer to the ticket's option (a): *"a citation plus a transcribed-and-asserted-inert
argument closes the row"* would have closed all 39 of them on an absence of evidence. Only 29 of
the 81 are inert at all, and **not one of the 81 is a `true no-op`** — there is no row here that
does nothing on every input. The ticket's estimate of the tail was that most of these rows are
genuinely no-ops. Measured, most of them are not.

The sub-causes, which is where the discharge actually lives:

| sub-cause | rows |
| --- | --- |
| `identity arm / wrote back what was there` | 17 |
| `instrument gap / outside the JVM` | 14 |
| `instrument gap / unwatched subsystem` | 12 |
| `identity arm / the guarded write was skipped` | 9 |
| `instrument gap / unwatched channel` | 9 |
| `instrument gap / sampling race` | 4 |

**These four are #148's, and three of them moved with
[#172](https://github.com/aseeber/PyFiji/issues/172)** — read them off `python
tools/empty_cells.py`, which owns them. `unwatched channel` lost `Control Panel...` to `unwatched
subsystem` and `Main Window [enter]` to `outside the JVM`, and `unwatched subsystem` lost `Macro
Tool` out of `instrument gap` altogether. 8 below.
| `never measured / deliberately excluded` | 4 |
| `identity arm / nothing of the kind to act on` | 3 |
| `the fork's other arm / a checkbox read false` · `a dialog default accepted` | 2 · 2 |
| `run-order artefact / a static the class keeps` · `a first invocation differs from a later one` · `another run of the same instrument recorded a cell` | 2 · 2 · 1 |

## 3. `NO INSTRUMENT` is short by two, and that is a correction to ADR 0014

ADR 0014 names `NO INSTRUMENT` *"the one place a tier is still assigned by reading"* and reads it
onto 12 rows: `SimpleCommands`' seven `showdir*` and `BrowserLauncher`'s five. Measured against
the same standard, **14 rows are `outside the JVM`.** The two the reading missed are both flagged
`OK`:

* **`Edit ▸ Copy to System`** — `Clipboard.java:106` is `clipboard.setContents(this, null)`. The
  OS clipboard's owner and rendered contents change, and no watched key spans the system
  clipboard (`clip` is ij1's *internal* one, which the precondition already fills).
* **`File ▸ Open Samples ▸ Cache Sample Images `** — `URLOpener.java:152-183` downloads every
  `Open Samples` entry and writes each under `IJ.getDirectory("imagej")+"samples"`. **5870 ms and
  5270 ms** of real network and disk work. `files` is the only key that could have shown it and
  it lists the harness's own working directory.

So [#156](https://github.com/aseeber/PyFiji/issues/156)'s population is **14, not 12**, and the
instrument it prices has two more customers than its ticket says. The generalisable half:
**a flag assigned by reading is short by however many rows the reader did not think of**, which
is the same shape as #144's own finding one level up.

## 4. Deriving the population cost three corrections, and the query is now the asset

The ticket said 65 rows and named a reconciliation to 82. Both hold. What did not hold is the
*edge* of the population:

* **The three `<roipopup>` rows `command_survey --pane backlog` reports under
  `(no reference row)` all have a reference row.** `backlog_rows` joins the reference on
  **label**, and a popup item's label is not its command's: `roi-popup.tsv`'s own `at_path`
  column resolves all eight items. `Add to Overlay` is `OverlayCommands("add")`, whose row is
  `Add Selection...` and whose cell is **not empty**; `Add to ROI Manager` is
  `Selection("add")`, row `Add to Manager`, also not empty; `ROI Properties... ` is
  `Selection("properties")`, row `Properties... `, and its cell is one of the 81 already. Filed
  as [#165](https://github.com/aseeber/PyFiji/issues/165), and **resolved there**: both
  references are joined on the path now and the popup redirects through `at_path`, so that tier
  is empty over the whole backlog. This paragraph's arithmetic did not move — which is the part
  worth noting, because `unmeasured()` had the join right while the pane beside it printed the
  wrong table, and the two agreed on the answer for two tickets without either saying so.
* **The other two `(no reference row)` rows are install-contributed and already delegated out** —
  `Memory & Threads...` and `Compile and Run...`, both `sc.fiji.compat`, which
  [#151](https://github.com/aseeber/PyFiji/issues/151) rules out of scope by name.
* **So the genuinely unmeasured ij1 population is empty**, and that is asserted rather than
  assumed: `unmeasured()` joins 396 ij1-backed inventory leaves on label and all eight popup
  items on their `at_path` leaf, and `--check` goes red on a non-empty answer.

**And the population came with a free control.** The reference carries the observable twice —
`obs_*` is the `pre>post` pair, `after_*` the post-state — written by different code. Both
predicates select the same 82 rows (81 plus the harness's own `<no command>` control). That is
not a tautology: **`Min...` and `Max...` carry an empty `obs_a` beside a populated `after_a`**,
because `after_*` prints the post-state of every key the row touches rather than the keys that
moved. Two columns, one population, and `--check` asserts the agreement.

## 5. Two rows one keystroke apart, and the merge that got it wrong

ij1 ships **`Reset...`** (`SimpleCommands`, `Plugins ▸ Utilities`) beside **`Reset... `**
(`Options`, `Edit ▸ Options`), and **`Properties...`** (`ImageProperties`) beside
**`Properties... `** (`Selection`). All four are in the population; the pairs differ by one
trailing space. #148's first merge keyed rulings by label alone and gave `SimpleCommands`' row
the `Options` row's `never measured / deliberately excluded`. `RULINGS` is still keyed by label —
that is sound, because no two rows share one — and `tests/test_empty_cells.py` asserts exactly
that, so the keying rests on a checked fact rather than on nobody having noticed.

## 6. Every ruling was put to a skeptic, and a third of them did not survive

Each of the 81 rulings was handed to an independent reader instructed to **refute** it on two
lenses — *a watched key would have moved* and *the precedence is wrong* — and told to default to
refuted when uncertain. **26 refutations, 13 of them changing the kind.** The ones worth naming:

* **`Show Overlay` and `Toggle Overlay` are different kinds, and the field is the same field.**
  `OverlayCommands` calls `setHideOverlay(false)` for Show and `setHideOverlay(!hideOverlay)` for
  Toggle. The precondition's `imp.setOverlay(ov)` already forced `hideOverlay` false
  (`ImagePlus.java:3381`), so Show's write is **inert** — `identity arm` — and Toggle's is a
  genuine false→true flip that **nothing in the 41 keys reads** — `instrument gap`. Two skeptic
  runs disagreed about Show, and the second is right.
* **`Overlay Options...` is the fork's other arm, not an instrument gap.** `RoiProperties.java:237`
  reads an `Apply` checkbox that returns false under any options string not naming it, and the
  other arm moves the watched `undo` through `Undo.setup(Undo.OVERLAY, imp)`. The first ruling
  handed over the evidence against itself.
* **`Startup...` did not write the file the first ruling rested on.** The refuter checked
  `C:/Utility/Fiji.app/macros/RunAtStartup.ijm` — 0 bytes — so `Startup.java:51`'s `IJ.saveString`
  never ran, and the row is an `identity arm`.

**The refutation pass also found evidence this repo already owned and had never diffed.**
`build/cef/` holds the effect reference's own earlier runs. `About This Submenu...` reads
`dlg=MessageDialog["About Plugins" Submenu]` in **both** `smoke2.tsv` and `smoke3.tsv`, at
202/104 ms and 169/189 ms, where the committed cell is empty at 2155/1083 ms; `Fonts...` reads
`wins=Results>Results|Fonts` in `run2-prefsdrift.tsv` on pass **b only**. Both are therefore
`run-order artefact`, measured — and both retire a worry #148 raised mid-flight, that the
dismisser's `dlg=` term had six false negatives and `macro_fork.py`'s dismisser argument was
weakened. **It is not weakened: the term demonstrably records this row.** The rule worth keeping:
*before concluding an instrument is blind, look for a run of it that was not blind* — the
evidence was three earlier tables deep in `build/` and nothing had joined them to the committed
one.

## 7. What `--check` asserts, and what no query can

**Presence, vocabulary, population** — every row of the population carries a kind with a citation
and a discharge; no ruling names a row outside it; every kind is in `KINDS` and every sub in
**its own kind's** `SUBS`; the population, the outcome split and the ij1 leaf count are pinned;
the asset re-derives and its digest matches.

**It cannot assert a kind is right, and it says so on every run.** #147 measured why: `Fonts...`
and `Rename...` have *identical* cells and different kinds, and telling them apart took reading
`SimpleCommands:65-68` against `:109`. A green check that read as a verified ruling would be
worse than no check — the fifteenth caution turned on the tool that enforces it.

The one cross-check available — asserting the derivable kinds against `recorded-defaults.tsv`, so
a row ruled `run-order artefact` must appear in `recorded_defaults.CONTROL_MISSES` — was **weighed
for #148 and not taken**, on the grounds that a partial mechanical check over the 26 rows #155
re-drove reads as coverage of all 81. Those 26 cite the measurement in their `why` instead.

> **NARROWED BY [#172](https://github.com/aseeber/PyFiji/issues/172): the 12 `unwatched subsystem`
> gaps and the 9 `unwatched channel` ones are not two specifications, and one of the 39 was never
> an instrument gap.** That ticket built the term six of them wait on —
> `java.awt.Window.getWindows()` filtered on `isShowing()`, with `WindowManager` used only to
> exclude — and measuring it moved three rows across this table's own vocabulary. `Control
> Panel...` went from `unwatched channel` to `unwatched subsystem`, because its cause is a window
> no key watches and that is `Text Window`'s cause. `Main Window [enter]` went to `outside the
> JVM`: its whole effect is `ij.toFront()`, and every in-JVM focus and ordering term reads
> identically before and after it, so the channel the sub promised does not exist. `Macro Tool`
> left `instrument gap` for `run-order artefact` — with the term live it is *still* empty, because
> `Macro` runs one row earlier and leaves the shared Script Editor's tab titled the same thing. So
> closing an instrument gap can reveal which cause was really holding a cell rather than filling
> it. `docs/wayfinder/the-window-census.md`, `CONTEXT.md`'s hundred-and-eighteenth caution.

## 8. What is owed

* **The 39 instrument gaps are #156's and #158's**, and their sub-causes are the specification:
  4 need a snapshot that waits on a spawned thread, 12 a key for a subsystem outside the 41, 9 a
  key for a channel inside the JVM but off the list, 14 a witness for a child process.
* **The 29 identity arms owe the other arm, asserted against ij1's source**, which is the only
  evidence that exists for it — no cell does. `tests/test_simple_commands.py` already does this
  for three of them, which is what makes it the pattern rather than a proposal.
* **The 5 run-order artefacts are [#163](https://github.com/aseeber/PyFiji/issues/163)'s**, and
  three of them now arrive with a second measured cell from `build/cef/`.
* **No claim that this is the whole population of the reference.** 81 of 424 rows have an empty
  cell; the other 343 have a cell, and what *that* cell covers was settled by
  [#144](https://github.com/aseeber/PyFiji/issues/144) and measured by
  [#155](https://github.com/aseeber/PyFiji/issues/155), not here.

## 9. Verification

```
python tools/empty_cells.py --check
python -m pytest tests/test_empty_cells.py
```

34 tests at three tiers; **30 mutants, 30 killed**. The first pass left 8 survivors and 5 were
one class — **a planted `--check` case that asserts only an exit code a *second* guard also
produces**, so the test passes while the guard it exercises is deleted. #155 paid for that lesson
on two cases; this file had five, and each now names the sentence it expects. The other 3 were
genuinely inert against the committed data (`empty_by_after`'s two halves, `popup_join`'s
separator filter) and are killed by synthetic rows plus a test that pins *why* they were inert.

`command-effects.tsv` is untouched: this ticket measured nothing and re-derived its asset from
what was already committed.
