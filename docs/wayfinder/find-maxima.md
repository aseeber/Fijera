# Find Maxima's arithmetic, measured without launching Fiji at all

Findings from [Process ▸ Find Maxima..., the one call smFRETanalyzer's spot detection rests
on](https://github.com/aseeber/PyFiji/issues/85). What was built:
`src/pyfiji/ij1/maximum_finder.py`, the **maxima half** of
`ij/plugin/filter/MaximumFinder.java` — the first class from `ij/plugin/filter` transcribed
here. Reference: `docs/wayfinder/find-maxima-reference.tsv`, 1472 rows.

**The menu row still refuses**, and now says the right thing: *"PyFiji has no
PlugInFilterRunner yet"* rather than naming a class PyFiji has. What a click needs and this
ticket did not build is at the end.

> **Superseded in part by [#106](https://github.com/aseeber/PyFiji/issues/106).** The runner is
> built and `Process ▸ Find Maxima...` runs — it is the first `PlugInFilter` row a click can
> reach. Four of the six output types still refuse by name, and one of them is the dialog's
> **default**; see [`plugin-filter-runner.md`](plugin-filter-runner.md). Everything below about
> the maxima *arithmetic* stands unchanged, including the reference and its 1472 rows.
>
> **And in part by [#107](https://github.com/aseeber/PyFiji/issues/107).** The watershed half
> is built, so `Segmented Particles` is the third output type that answers and the 320
> `SEGMENTED` rows this reference measured are **asserted rather than merely recorded**:
> `--compare` reports 1464 agree, 0 disagree. Two of the inert lines listed below are inert no
> longer, and the section titled *"What is not built"* has had its first entry spent. See
> [`watershed.md`](watershed.md).

## The instrument, which is the most reusable thing here

`docs/agents/measuring.md`'s third technique is the bundled JRE's `jjs`, introduced for
questions about **Java2D's** own behaviour: *"it knows nothing about ij1's configuration."*
Put `ij-1.54p.jar` on its classpath and that sentence stops being a limit:

```bash
"C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
    -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/find_maxima_reference.js
```

`ij.io.Opener` reads the specimens, `MaximumFinder` runs every output type including the
watershed, and 1472 rows are recorded in **five seconds**. What that buys is worth stating
plainly, because every earlier reference in `tools/` paid for it:

- **`IJ_Prefs.txt` is not backed up, it is unreachable.** No JVM here can write it. The
  backup-and-verify discipline still ran and reported 6840 bytes before and after, but it
  had nothing to defend against.
- **No window, so no always-on-top hazard, no `pack()` trap, no capture timing.**
- **No 600 s watchdog to lose a whole run to**, and no per-command timeout, because there is
  no session to wedge. The reference was re-run four times while the specimens were being
  sharpened; against a live Fiji that is four launches.

The rule this generalises to, for `measuring.md`: **`jjs` serves any question about ij1 code
that does not touch ij1's *session*.** `MaximumFinder.findMaxima` qualifies because its only
outside calls are `IJ.showStatus`, `IJ.showProgress` and `Thread.isInterrupted`, all inert
with no `ImageJ` instance, and it reads no preference — `Prefs.blackBackground` is one level
up in `run()`. That test is mechanical: grep the method's transitive calls for `Prefs`,
`WindowManager` and `ImageJ`, and if none appear, no launch is owed.

## Two doors, and the ticket was right that they differ

[#78](https://github.com/aseeber/PyFiji/issues/78) filed this row with a pair check: the
row's class is the plugin's class, but *"same class, different door"*. Both doors are
measured here (the reference's `door` group), and the check holds — with one consequence #78
could not have seen.

`getMaxima(ip, tolerance, excludeOnEdges)` is one line: `getMaxima(ip, tolerance,
excludeOnEdges, excludeOnEdges)` (`:264`). **One flag does both jobs**, so a plugin using
the three-argument overload cannot ask for edge exclusion without also turning strict mode
on. That is not cosmetic: `strict` decides at `:507` whether the global maximum survives
when the whole image spans less than the tolerance, so on `edm32` (range 14) with tolerance
25, `getMaxima(ip, 25, True)` returns **nothing** and `getMaxima(ip, 25, False, True)`
returns one point. smFRETanalyzer passes `True`.

## The dialog's checkbox leaks into a plugin's answer

`excludeOnEdges` is `private static` (`:70`) — the dialog's state. `findMaxima` takes a
parameter of the same name that shadows it, and every edge test inside uses the parameter.
Except one: `analyzeAndMarkMaxima:761` filters the coordinate list on
`this.excludeOnEdges`, the **static**.

Measured, by forcing the private field with reflection (the reference's `leak` group), on
`peaks8` through `getMaxima(ip, tol, False)`:

| tolerance | static false | static true |
| --- | --- | --- |
| 0 | 11 maxima | 9 |
| 5 | 10 | 8 |
| 25 | 10 | 8 |
| 100 | 9 | 7 |

And the 9 are the same 9, digest for digest, that `excludeOnEdges=True` returns. So a
plugin's `getMaxima` is a function of whether a *user* ticked a box in a menu dialog earlier
in the session — and the two spellings of "exclude edge maxima" happen to coincide on this
specimen rather than being equivalent in general, since the argument also removes edge
pixels from the candidate scan at `:588`.

`maximum_finder.EXCLUDE_ON_EDGES` is module state for exactly this reason, per
[ADR 0008](../adr/0008-command-layer.md)'s rule that a command reaches its world through
statics. Nothing in PyFiji writes it, so the leak is unreachable here until the dialog
exists — asserted anyway, so the session that builds the dialog is told it has changed
something observable.

**smFRETanalyzer is immune**, and only by luck: it passes `excludeOnEdges=True`, and with the
argument true the edge maxima are gone before `:761` looks.

## `imp.getRoi()`'s filter bites only for a non-rectangular selection

`analyzeAndMarkMaxima:764` adds a maximum to the list only `if (roi==null ||
roi.contains(x,y))`, where `roi` is `imp.getRoi()` — the *image's* selection, not the
processor's rectangle. The reference's `setup` group isolates it by calling `setup("", imp)`,
which is the only difference between the row's door and a plugin's (a plugin never calls
`setup`, so `imp` is null and the filter is skipped entirely).

With a **rectangular** selection the filter changes nothing: the processor's roi has already
restricted the scan to the same rectangle. With an **oval** of the same bounds, one
coordinate disappears — `(9,31)`, which is inside the bounding box (`r² = 1.35`) and outside
the ellipse. That is the whole of the difference, and it is why those 8 rows are the
reference's only `NOT RUN`: `Roi.contains` is a **bounding-box** test in ij1's base class
(`Roi.java:1525-1527`) and `OvalRoi` overrides it, so PyFiji — which has the base class and
none of the eleven subclasses — cannot build the row's precondition, let alone answer it.

`Roi.contains` is new in `ij1/roi.py` for this, with `cornerDiameter`'s rounded-rectangle
refinement named as absent.

## What the mutation pass found, and it was not about the code

Every one of the answerable cells agreed with ij1 on the **first** comparison. Then the
mutation pass ran: **42 mutations of the transcription, 19 killed and 23 survived** —
including `if types[offset0] & PROCESSED: continue` deleted outright.

The transcription was not the problem. The **specimens** were, in four separate ways, and
the sequence matters because a check that was already green missed all four:

`test_the_sweep_still_covers_every_factor_it_was_built_to_separate` asks whether changing
each swept input moves **ij1's** recorded answer. It passed for all seven factors. That is a
weaker property than it looks, and the gap between the two is the lesson:

> **A factor-sensitivity check is not a discrimination check.** "Varying `tol` changes the
> output somewhere in the sweep" says nothing about whether any *line* of the
> implementation is load-bearing on these pixels. The first tells you the sweep is not
> constant; only mutation tells you it is *diagnostic*.

The four defects, each fixed by editing the specimen rather than the code:

1. **`sortingError` never fired once in 1024 rows** — the retry loop at `:702-709`, the
   most intricate thing in the method, was entirely unexercised. Reaching it needs four
   conditions at once, and the first two attempts had none of them:
   - two *separate* local maxima, not two adjacent pixels (adjacent pixels of different
     value give exactly one maximum — the lower fails `:599`);
   - a tie in the quantised sort key, so `Arrays.sort` falls back to the pixel offset;
   - the **lower** value at the **higher** offset, because ties sort by offset ascending
     and `:659` walks backwards, so the larger offset is processed first;
   - a saddle inside a swept tolerance — on a range of 1e6, tolerances of 0..100 span
     nothing, so the flood never leaves its own pixel.

   With those in place `wide32` drops from 6 maxima to 4 at tolerance 100, and a control
   pair 3e-4 apart (just over one quantum) sorts correctly, so a transcription that
   *always* retried fails too.
2. **The threshold never sat on a pixel value.** It was `lo + 0.75*(hi-lo)`, which no pixel
   equalled — so `v<threshold` and `v<=threshold` behaved identically everywhere, and so did
   deleting `:511`'s `threshold -= (globalMax-globalMin)*1e-6`, whose entire purpose is to
   survive a threshold that lands exactly on a value. The reference now snaps to the nearest
   value the image actually holds.
3. **`edm32` was quantised to a half-integer lattice**, on a wrong belief about ij1's EDM:
   `ij.plugin.filter.EDM` writes true Euclidean distances, which are mostly irrational. On a
   coarse lattice `trueEdmHeight`'s interpolated ridge height equals the stored value almost
   everywhere and the function has nothing to do — which is why four separate mutations of
   it survived.
4. **No specimen's range came near a swept tolerance**, so `:507`'s
   `globalMax-globalMin <= tolerance` could not be told from `<`. `bail25` is a seventh
   specimen whose range is exactly 25.

### And the second pass killed one more mutant, not fourteen

**20 killed, 22 survived.** The specimen work is what killed `three-arg getMaxima passes
strict=False`, `trueEdmHeight keeps the maximum rather than the minimum`, `maxima walked
lowest-first` and `output mask keeps MAX_AREA for SINGLE_POINTS` — and it did **not** kill the
float32 group, the threshold pair, or the four `trueEdmHeight` internals, which is not what
was expected and is the more useful result. Every surviving mutant reports the baseline
numbers exactly: `1144 agree, 0 disagree`.

The survivors are two different things, and conflating them would be the mistake:

**Provably inert — the line cannot change any observable, in ij1 either.** These stay
transcribed and unasserted, which is `CONTEXT.md`'s standing resolution: name the redundancy,
never assert the redundant line.

| mutation | why it cannot matter |
| --- | --- |
| `PROCESSED` not consulted before flooding (`:663`) | a maximum already inside a previous flood is surrounded by `PROCESSED` pixels, so the first neighbour examined sets `maxPossible=false` and the pass adds no mark and no coordinate. A **performance** guard. |
| `resetMask` never clears `EQUAL` (`:736`) | `:745` applies the mask and `:749` reads `EQUAL` in the same iteration — but only inside `if (maxPossible)`, and the two mask spellings differ only when `maxPossible` is false. |
| roi clipping dropped (`:550-557`) | the candidate scan never leaves the roi, so for a rectangular roi with no mask there is nothing outside it to clear. |

**Inert only because PyFiji's surface is smaller than ij1's** — these become observable when a
named absence is built, and the follow-up ticket inherits them. **Both were collected by
[#107](https://github.com/aseeber/PyFiji/issues/107)**, and the prediction held in each case:

| mutation | what makes it observable | outcome |
| --- | --- | --- |
| `excludeEdgesNow` ignores `SEGMENTED` (`:513`) | the watershed. Every `SEGMENTED` row refuses today. | killed by #107, both directions |
| `nMax==0` fills `MAX_AREA` without `PROCESSED` (`:772`) | the watershed — `make8bit` and `cleanupMaxima` are the only readers of that bit. | both readers built; the bit is read |

That is the one case in this repo where "inert, and here is the ticket that will make it
testable" was written down and then honoured, so it is worth naming as the pattern: an inert
mutant is only tolerable if the *reason* it is inert names something that will change.

**Unclosed specimen gaps — 17 of them, and each one names the input it wants.** This is the
honest state of the evidence rather than a clean sweep, and it is recorded here because a
reader who sees "1144 cells agree" would otherwise assume more than was shown:

- **The float32 group** (`vFactor` in float64, `java_int` → numpy truncation, `tolerance` not
  narrowed, and three `maxSortingError` mutations). The keys genuinely differ —
  `test_the_sort_key_is_float32_and_a_float64_vFactor_reorders_maxima` asserts that directly,
  against nothing but the arithmetic — but no *pair* of maxima crosses a bucket boundary when
  the boundaries shift, and where the retry does fire, the retry and the give-up path
  (`maxPossible=false`, then the higher maximum processed on its own turn) land on the **same
  coordinate**. Wanted: three or more maxima in one bucket, so that discarding one is not the
  same as re-entering from it.
- **The threshold pair** (`<` versus `<=`, and `:511`'s `1e-6` fudge). Snapping the threshold
  to a value the image holds was necessary and not sufficient: the pixel at that value must
  also *be a local maximum*, or the skip at `:589` has nothing to skip differently.
- **The `trueEdmHeight` four** (the `ridgeOrMax` reset, the `0.5*SQRT2` ceiling, the ridge
  test's `>=`, the zero exemption) and the two halves of the neighbour test at `:599`.
  Unrounding the EDM killed one mutation of that function and not these. Wanted: an EDM from
  `ij.plugin.filter.EDM` itself rather than a hand-built distance transform — which `jjs` can
  produce, since `EDM` is in the same jar.
- **Global extremes over the whole plane rather than the roi.** `peaks8`'s roi happens to
  contain both the global minimum and the global maximum, so the two readings agree. Wanted: a
  roi whose interior extremes differ from the plane's — one line in the reference.
- **A `PROCESSED` neighbour not vetoing** (`:691`).

None of these is a defect in the transcription: each is a line whose correctness rests on the
citation rather than on a measurement, and the list is what a later ticket should shorten.
The cost of closing them is another `jjs` run — five seconds — plus the specimen thinking,
which is the expensive part and is why it is written down rather than deferred silently.

## What is not built, and what each one is waiting on

- ~~**The watershed half**~~ — **built by [#107](https://github.com/aseeber/PyFiji/issues/107)**,
  so this entry is history. All ten methods, plus `ij/gui/Wand.java` **and**
  `ij/process/PolygonFiller.java`, which this entry did not foresee: `deleteEdgeParticles`
  traces each edge particle and then fills the traced *polygon*, so the eleventh transcription
  was two. The prediction that "the next ticket pays only for code" held exactly — no new
  specimen, no new instrument, no launch. See [`watershed.md`](watershed.md).
- **`PlugInFilterRunner`**, which is what a *click* needs — **built by #106**, so this entry
  is history rather than a gap. [ADR 0014](../adr/0014-evidence-tiers.md) measured it as the
  largest unbuilt mechanism at 105 rows across 33 classes; the row, the dialog, its preview
  checkbox and `setNPasses` all now hang from it. What #106 found is that the other four rows
  named against that mechanism did **not** start working with it: they re-formed behind
  `ij.io.SaveDialog` and `GUI.newNonBlockingDialog`. This row was the one that could be wired
  because its dialog is an ordinary blocking `GenericDialog`.
  **And #145 is the other half of that finding**: three of the four had re-formed behind a
  mechanism that already existed — `GUI.newNonBlockingDialog`'s else-arm returns the dialog
  this row uses — so the queue went 4 → 1 with nothing built. The difference that made this
  row first was real; the two tickets it bought the other three was not.
- **A `ResultsTable`** for the `List` and `Count` output types, and a **`PointRoi`** for
  `Point Selection` — still absent after #106, and the `PointRoi` is now the sharpest of the
  gaps here rather than the mildest: `dialogOutputType` starts at `POINT_SELECTION` (`:65`), so
  a **first click with the dialog untouched asks for the one output the row cannot draw**, and
  a preview asks for it too (`:161` forces it). Neither costs any *arithmetic*: `analyzeAndMarkMaxima` groups all three
  as `displayOrCount` (`:653`) and builds the same coordinate list, differing only in where
  it is shown. That is why the reference sweeps `POINT_SELECTION` alone and why PyFiji's
  missing `ResultsTable` costs no measured cell — checked in the source rather than assumed.

  > **The `ResultsTable` half of this landed with
  > [#122](https://github.com/aseeber/PyFiji/issues/122)**, and the gap it leaves is
  > smaller and better named. `results_table.py` is the format; `List` and `Count` refuse
  > on `Analyzer.getResultsTable()` — one process-wide table that must already be
  > *displayed* — and on `rt.show("Results")`, plus `Analyzer.getMeasurements()`'s
  > `LABELS` bit for `Count`'s slice label. So both rows now wait on the same host surface
  > the Log window does rather than on a class, and the `PointRoi` is unchanged.
- **`getPixelValue`'s calibrated arm.** All three processors return `cTable[sample]` when a
  calibration table exists, and PyFiji's `Calibration` carries the coefficients without ever
  building a table. So `findMaxima:492-494`'s threshold conversion is unreachable, and the
  specimens are plain TIFFs carrying no calibration function — the gap costs no unasserted
  cell rather than leaving one.

## Two things the ticket and one other doc got wrong

- **The ticket says "a dialog and five output types".** There are **six**:
  `outputTypeNames` at `:67-68` is `Single Points`, `Maxima Within Tolerance`,
  `Segmented Particles`, `Point Selection`, `List`, `Count`. Immaterial to the work; recorded
  because the count appears in the ticket body.
- **`command_survey.py --pane tier` files `Find Maxima...` under *"ran and moved nothing — a
  GenericDialog OK'd with its own defaults writes back what was already there, or the
  operation is a genuine no-op on this data"*, and that explanation looks wrong for this
  row.** Driven through the macro door with empty options, `GenericDialog.getNextNumber`
  falls back to the field's own default rather than to NaN, so the filter should run with
  prominence 10 and `dialogOutputType`'s default `POINT_SELECTION` — which reaches
  `imp.setRoi(points)` at `:785` and would replace the precondition's `roi=32,32,16,16` with
  a point selection. On a real 8-bit image this transcription finds 10 maxima at prominence
  10, so "a genuine no-op on this data" is not what happened.

  **Not concluded here.** Settling it means re-reading `tools/command_effects.js` and
  probably re-running it, which is a Fiji launch and outside this ticket. What is certain is
  narrower and still useful: the row's `invariant` tier in `command-effects.tsv` rests on an
  observable of `-` on both specimens, and this ticket's reference shows the underlying
  command is anything but specimen-independent.
