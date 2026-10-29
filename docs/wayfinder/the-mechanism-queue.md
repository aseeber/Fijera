# The mechanism queue: SaveDialog first, and three ways to miscount a mechanism — #150

**[Which of the 38 mechanisms is paid first](https://github.com/aseeber/PyFiji/issues/150).**
Map [#140](https://github.com/aseeber/PyFiji/issues/140)'s frontier sweep found 34 mechanisms
beyond the four already known and ranked them by **rows gated** — a scan of ij1's source for
each mechanism's name, per class. Three candidates carried an argument for going first.

The answer is **`ij.io.SaveDialog`**. Getting there cost the ranking metric, one of the three
candidates, and the table's top entry.

## 1. The decision

> **`ij.io.SaveDialog` first, then the detached-process launcher, then the non-image window
> stack — and a mechanism ticket is not done until at least one row that refused before it
> now runs, with its cell asserted.**

`SaveDialog` because it is the mechanism whose cost is *known*: `SaveDialog.java` is 269 lines
against `OpenDialog.java`'s 273, and PyFiji already built that twin in 470 + 215 lines
(`ij1/open_dialog.py`, `ui/open_dialog.py`), down to the same `Prefs.useJFileChooser` fork.
Because its group — `File ▸ Save As @ specimen-dependent`, 15 rows, 5 classes — has **zero
shared-class edges**, so no other ticket edits its modules. And because one row landing there
turns map #140's own first sizing fact, *"no image can be saved"*, into *"images save as
TIFF"*: `Tiff...` reaches `new FileSaver(imp).saveAsTiff()`, whose byte-exact encoder
[#89](https://github.com/aseeber/PyFiji/issues/89) already built, and its one remaining
unbuilt step is `ij.io.SaveDialog` — which `executer.MECHANISM_GAPS` names for that row, and
which a click meets at `FileSaver.getPath` (`FileSaver.java:71-81`).

It is **not** the mechanism that lights up the most rows on the day it lands. That is the
detached-process launcher, at 7 — and it is already
[#158](https://github.com/aseeber/PyFiji/issues/158), open and unclaimed on the frontier. A
decision whose answer is *"do the thing anybody could already grab"* has decided nothing, so
#158 is second rather than first: it needs no ruling to be takeable.

> **#158 landed, and it lit up 4 of the 7 plus 4 more on another class.** Its name here is wrong
> twice over: it is not one launcher and not a detached process — the seven `Show Folder` rows
> leave through `Desktop.open` and the five `BrowserLauncher` rows *wait* on their child. Three of
> the seven were behind two mechanisms and changed queue rather than leaving, which makes the
> `rows` column below an **upper bound** on what paying a mechanism frees.
> `docs/wayfinder/two-doors.md`.

## 2. The metric changed, because the old one could not be trusted

`tools/command_survey.py --pane mechanism` now prints **the mechanism queue**: mechanisms
ranked by the rows that are transcribed and **refuse today**, read off `executer.MECHANISM_GAPS`
rather than scanned out of ij1.

| rows | mechanism | discharge |
| --: | --- | --- |
| ~~7~~ | ~~a detached-process launcher~~ | **paid** — [#158](https://github.com/aseeber/PyFiji/issues/158) |
| 4 | `ij.macro.Interpreter` | — |
| 4 | a displayed `ResultsTable` | — |
| 3 | `IJ.getDirectory`'s unbuilt arms | — (#158's own leftover: three rows, two mechanisms) |
| 3 | a non-image top-level window | — |
| 1 | a modal message box | — |
| 1 | the toolbar's macro-tool slots | — |
| 1 | `ij.io.SaveDialog` | **this map's next mechanism** |

Read the live table off `--pane mechanism`, never off this one: the vocabulary is closed and
enforced, so a mechanism paid and a mechanism created both go red on the commit that does it, and
#158's commit did both.

> **The vocabulary reached 25 with [#324](https://github.com/aseeber/PyFiji/issues/324)**, and
> its second name is the first entry in it that is **not an ij1 class or method at all**:
> `GridBagLayout's column-growth pass`. Every widget of `Process ▸ FFT ▸ FFT Options...` is
> transcribed and every answer it reads back is a `getNextBoolean` `ij1/generic_dialog.py` has;
> what it cannot do is place them, because ij1 gives a checkbox and a message `gridwidth = 2`
> and only a label/field pair makes a single-column cell — so a dialog with no field has two
> zero-width columns and `arrange_grid` refuses on the first spanning cell.
>
> That matters to §3's own subject, which is how a mechanism gets *sited*: this one has no
> node in ij1's class graph, so `mechanism_reach.SITES` names `GenericDialog.addCheckbox` as
> an **admitted substitute** and says so at length. #290 met the same situation and answered
> it by leaving the gap in prose; that was available there because the row named a second
> mechanism with a real site, and here the layout is the row's *only* refusal — a `MENU_GAPS`
> sentence naming nothing the table declares fails `command_survey --check`. So the choice was
> a site that over-reports or a row left `NotBuilt` with its reading unwritten.
>
> The other of #324's two, `ij.process.FHT`, **left this queue with
> [#352](https://github.com/aseeber/PyFiji/issues/352) and is the first name here retired for
> being paid** — 25 names to 24 at the time, 35 to 34 in `MECHANISM_NAMES` as a whole. What it
> left behind is the warning it was carrying, which came true for the wrong reason: *its row
> will not run the day the mechanism lands, and its sentence says so out
> loud.* Whether an earlier entry is in the same position is not claimed here — nothing
> derives it, and the pane's own closing line already says this queue counts rows that *run*
> and not rows that are gated.
> `pad` reads `ImageStatistics.getStatistics(ip, MEAN, null)` for a padded border's
> fill value (`FFT.java:348`) and `doForwardTransform` reads `ps.getStats().mean` two
> statements after the window is shown (`:289`), so `ij.process.ImageStatistics` gates
> `Process ▸ FFT ▸ FFT` from behind the transform. The queue's *one row here is one row that
> runs the day that mechanism lands* is a floor and not a promise, and this row is where that
> was written down rather than left to be discovered.

> **And the unit in that sentence was wrong, which
> [#302](https://github.com/aseeber/PyFiji/issues/302) found and the pane now says.**
> `live_refusals` is keyed by **label**, so the queue's total counts labels; two of them
> answer two menu paths each — `Measure` (`Analyze ▸ Measure` and the ROI popup) and
> `Roi Defaults...` (`Edit ▸ Options` and the same popup) — which makes the total *smaller*
> than `report_partition`'s `NeedsMechanism` bucket by two. The pane's closing note reads
> *one label here is one label that runs* now and names the gap; the earlier wording is left
> standing in the paragraph above rather than edited out of it, per
> `docs/wayfinder/the-drifting-citation.md`.
>
> So the floor above has a second way of being one, and the two pull opposite ways: a
> mechanism can free **fewer** rows than its entry suggests (`FHT`, `addCheckboxGroup` — the
> row still refuses afterwards) and it can free **more** (a label at two paths). Neither is
> derived, both are named per row, and `tests/test_roi_defaults.py` pins which labels are
> the second kind so a third cannot arrive silently.

> **The vocabulary reached 27 with [#308](https://github.com/aseeber/PyFiji/issues/308)**, whose
> two names are `GenericDialog.enableYesNoCancel` and `java.awt.print.PrinterJob`, one for each
> of `ij.plugin.filter.Printer`'s two rows. Two names for two rows is the worst ratio this queue
> has been handed — #328 paid one for ten, #324 two for five, #325 and #302 none for two apiece —
> and the reason is that **neither name had a row to be declared for before**. `java.awt.print`
> is named by exactly one class in the pinned tree and it is this one; `enableYesNoCancel` has
> seven call sites in five files and only this one is in the population.
>
> The second is the **second** entry here that is not an ij1 class or method, after
> `GridBagLayout's column-growth pass` above, and `mechanism_reach.SITES` sites it the other way
> round: there the substitute is a *call* that over-reports across every dialog, here it is the
> ij1 method whose own body is the subsystem (`Printer.print`), reached by this class's two rows
> and nothing else. It is the fourth member of that tool's `NARROW` and the first to arrive as
> two *arms* rather than one branch — the case `NARROW_REACH`'s note said raising the constant
> might one day admit — and it does not owe `partial > guarded`, which the calibration measures.
>
> **And the *"will not run the day the mechanism lands"* warning now has a third name and its
> plainest instance.** `File ▸ Page Setup...` refuses at `enableYesNoCancel`
> (`Printer.java:48`) with an image open and, with none open, never reaches that call and
> refuses in `arrange_grid` one statement later instead. So the row demonstrates the warning on
> its own second arm rather than through a separate construction — and paying the widget makes
> the geometry *worse*, because the three-button row it adds measures 149 px against the
> dialog's 107 px of columns where PyFiji's two-button row measures 111.
>
> Which arm the row is filed under is a reading of the reference and not a preference:
> `command-effects.tsv:88` records both specimens with an image open, so the arm that reaches
> the widget is the arm that was measured. `tests/test_printer.py` asserts both arms, so the
> filing can be re-argued against something rather than re-decided.

**Why this and not rows-gated: a row that refuses by name has already had its arm read**, once,
by whoever transcribed it, and the mechanism it waits on is recorded where the row lives. So the
ranking needs no scan and no judgement. Rows-gated needs both, and ADR 0014's #106 addendum is
what it costs to get them wrong — `PlugInFilterRunner` was *"the single largest mechanism at 105
rows"* and landing it produced **one** working row.

The queue's vocabulary is **closed and enforced**: a refusal whose sentence names a mechanism
`MECHANISM_NAMES` does not declare makes the pane red. The mechanism a refusal names is free
text written by whoever wrote the refusal, so a ranking that matched it by regex alone would
drop a newly-named mechanism out of the queue *silently* — the row would go on refusing and the
queue would simply stop saying why.

## 3. Three ways the rows-gated table miscounts, each measured

The 38-row table is ruled a **sketch** (ADR 0014's #150 addendum). Not because it is careless —
because a per-class scan cannot answer the question it is being asked, and the three failures
pull in different directions.

**It is blind through a helper.** `Writer.java` contains **zero** mentions of `SaveDialog`. Its
eleven `File ▸ Save As` rows — BMP, FITS, Gif, Jpeg, LUT, PGM, PNG, Raw Data, Text Image, Tiff,
ZIP — reach it one hop away at `FileSaver.java:73`. So the mechanism that gates map #140's own
headline gap was invisible to a scan of the mechanism's name, and the table's SaveDialog entry
counted 15 by naming a *group* instead.

**A mention is not a gate.** 276 backlog rows name the modal-message family live. **250 of them
name only `IJ.error`/`IJ.showMessage`** — a notice on a *failure* arm — and `ij.Ij.error`
(`ij.py:744`) is transcribed: it stores `lastErrorMessage` and logs, which is the channel
`convert32-reference.tsv`'s `error` column reads. Those rows are not gated at all.

**A class over-counts the arm.** Of the 26 rows that name a modal *question*
(`showMessageWithCancel` or `MessageDialog`), the per-arm reading is:

| class | rows | reach it | why |
| --- | --: | --: | --- |
| `Options` | 7 | **1** | only `reset()`, `arg=="reset"` — and unconditionally |
| `Hotkeys` | 7 | 1 | `removeHotkey`, and only if *Remove all* is ticked |
| `ContrastAdjuster` | 3 | **0** | both sites are `case APPLY`, a button inside a window |
| `StackEditor` | 3 | 1 | `convertStackToImages`, above 30 slices |
| `StackWriter` · `ChannelArranger` · `Projector` · `Rotator` | 1 each | 1 each | all conditional |
| `Commands` | 1 | 0 | a `PlugInFrame`; the question is inside the window |

**So the table's largest entry, 263 rows, is one unconditional click arm and six conditional
ones.** The one is `Edit ▸ Options ▸ Reset... ` — the row
[#148](https://github.com/aseeber/PyFiji/issues/148) caught recording an empty cell while arming
`Prefs.resetPreferences()`, because the harness dismissed the box. The three sites that quoted
263 (`lut_applier.py` twice, `thresholder.md` once) are corrected in place.

## 4. `IJ.setupDialog` is not a mechanism, and the ticket's argument for it was backwards

#150's second candidate was *"the only one that makes already-transcribed filters work:
`PlugInFilterRunner` is built and **reads** `DOES_STACKS`, nothing **sets** it, so every
transcribed filter is dead on a stack."*

`ij.setup_dialog` (`ij.py:393-470`) is the whole of `IJ.java:1250-1295`, and it **does** set
`DOES_STACKS` — on the composite arm (`:1258-1261`) and on the `"stack "` macro-options arm
(`:1262-1265`). Four of the method's five ways out are transcribed. What is left is the
`YesNoCancelDialog` at `:1271-1292`, which is **a modal box**.

So `setupDialog`'s 85 backlog rows are not waiting on their own mechanism; they are the modal
box's largest single customer, and the argument for paying `setupDialog` second was an argument
for paying the modal box. It comes off the list of 38.

> **THE MODAL BOX WAS PAID AT [#620](https://github.com/aseeber/PyFiji/issues/620),
> 2026-10-29, AND THIS READING CAME OUT RIGHT.** `ij.gui.YesNoCancelDialog` landed for
> **one** label, `File ▸ Open Next` — and the same commit wired `IJ.setupDialog`'s
> `:1268-1293` whole, so the 85 rows this section counted stopped meeting a refusal on a
> hand click and started meeting ij1's own question. The queue moved by one label and the
> reach moved by eighty-five, which is this page's whole point measured: *one label here
> is one label that runs*, and what a mechanism **gates** is a different quantity.
> One caution from the landing: the entry's `mechanism_reach` site set was inflated the
> whole time by a node that built a `GenericDialog` — `the-message-box.md` §10.

## 5. What is still an upper bound, and where the honest number comes from

The candidates' own figures, measured live against the ticket's:

| | the ticket | live |
| --- | --- | --- |
| backlog | 363 rows / **72** groups | 363 rows / **76** groups |
| `SaveDialog` | 15 rows, one group | the *group* is 15; the *mechanism* reaches 18 backlog rows in 8 groups one-hop, plus 11 more through `FileSaver` |
| `IJ.setupDialog` | 89 rows | 85 backlog rows / 90 ij1-backed leaves — and already transcribed |
| the window stack | 84-85 rows in 33 of 72 groups | **15** backlog rows extend `PlugInFrame`/`PlugInDialog` (9 + 6); the 84 is a mention-reading, and a slightly wider regex gives 242 in 59 of 76 |

That last row is the one to keep: **84 and 242 are the same method with two regexes.** A
mention-reading is not a measurement of anything, which is why the derived reach table was made
[its own ticket](https://github.com/aseeber/PyFiji/issues/166) rather than a paragraph here.

> **#166 answered it, and the answer is that there is no transitive half.** Reachability over ij1
> is a *constant function* — a class-level closure rules out **0** of 422 rows for every one of
> the seven mechanisms, a per-method graph rules out 1, and per-statement argument guards rule out
> 2 — because ij1's 352 classes hold one strongly-connected component of **288** with `ij.IJ`
> inside it. This row's own 84-against-242 came back on a different mechanism and with better
> instruments: **18 against 420** for `ij.io.SaveDialog`. What *is* derivable is the **citation**
> rather than the verdict, and it reproduces four of §3's five hand-written per-arm readings
> from source alone — `FileSaver.java:73` included, on a row whose class names `SaveDialog`
> nowhere. `ContrastAdjuster`'s authored **zero** is the fifth and no reading can produce it,
> because its sites are guarded by *state*. `tools/mechanism_reach.py`,
> `docs/wayfinder/the-mechanism-reach.md`, ADR 0014's #166 addendum.

## 6. One silent divergence, found on the way

Every other gap this sweep touched is a refusal. `MaximumFinder` is not.

`MaximumFinder.java:171-183` guards *"Above Lower Threshold"* against a light background or an
inverting LUT: it shows `IJ.showMessageWithCancel`, and if the user cancels while **not**
previewing, `dialogItemChanged` returns `false` — which vetoes OK. `maximum_finder.py:604-616`
drops the box and goes straight to clearing `use_min_threshold`, on the ground that this is
ij1's own outcome *once the warning has been shown* (`thresholdWarningShown`).

**PyFiji does not transcribe `thresholdWarningShown` at all**, so it always behaves as ij1 does
*after* the first warning. The divergence is therefore bounded and real: the first time in a
session a user ticks that box on such an image and presses Cancel, ij1 stops and PyFiji
proceeds. It is one arm of one row, and it is **silent rather than refusing**, which is the part
that earns it [its own ticket](https://github.com/aseeber/PyFiji/issues/167) rather than a line
on the modal box's.

## 7. What the queue does not say

* **It is not a count of what a mechanism is worth.** Seven folder-opening rows outrank one
  `Tiff...`, and #150 chose the `Tiff...`. The queue ranks; the destination decides.
* **It cannot see a row nobody has transcribed**, and [#166](
  https://github.com/aseeber/PyFiji/issues/166) measured that **nothing can**. 331 of the 363
  backlog rows are `NotBuilt`, so their arms have never been read and no table records what they
  wait on. Every one of them is invisible here, which is exactly why the rows-gated table existed
  — and #166's answer is that the hole is not a missing query but a per-row judgement: the
  fraction of it closable by derivation is **none**. What the tool it built contributes is a
  *candidate citation* per row (`--witness`), so the judgement is cheap where it is made —
  inside the mechanism's own ticket, which is where this record's landing rule already puts it.
* **It cannot check that a mechanism ticket honoured the landing rule.** The rule is that one
  row leaves `MECHANISM_GAPS` running; nothing offline can tell a row that left because it
  works from a row that left because its declaration was deleted. The row's own cell assertion
  is what carries that, per ticket.

## 8. Verification

```
python tools/command_survey.py --pane mechanism
python -m pytest tests/test_command_registry.py
```

Seven tests over the queue; **9 mutants, 9 killed**, plus one declared-*equivalent* mutant that
survives on purpose — reordering two vocabulary entries whose patterns provably do not compete,
which is `test_the_patterns_are_disjoint_over_every_live_refusal` holding rather than a gap. The
mutation script re-checks that equivalence every run and says so if it stops being true.

**One bug shipped and `--check` caught it.** The first draft imported
`pyfiji.ij1.executer` from `pane_mechanism`, which serves preference defaults at import — so
`pane_pyfiji`, running later under `--check`, died in `prefs.load()` with
`PrefsLoadedTooLate`. `live_refusals` now calls the memoised `pyfiji_rows()` first. The reason
it was caught rather than shipped is that the pane order was baselined against `HEAD` before
the failure was read as anything else.
