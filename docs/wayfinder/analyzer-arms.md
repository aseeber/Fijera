# `ij.plugin.filter.Analyzer`, arm by arm

[#327](https://github.com/aseeber/PyFiji/issues/327). Five backlog rows, one class, four
arguments. This is the reading behind `src/pyfiji/ij1/analyzer.py`; the module's own header
carries the findings, and this file carries the two comparisons that do not belong in a
docstring — the arm table with its floors, and what the effect reference could and could
not see.

Every line number is `build/ij1src/ImageJ-1.54p/ij/plugin/filter/Analyzer.java` unless it
says otherwise. Nothing here needed a Fiji launch: the two rows that run are asserted
against cells `docs/wayfinder/command-effects.tsv` already held.

## 1. Five rows, four arguments, four floors

| row | path | arg | ij1 entry | floor | outcome |
| --- | --- | --- | --- | --- | --- |
| `Measure` | `Analyze` | *(none)* | `:110` `run(ip)` | ~~`ResultsTable.setDefaultHeadings`~~ | **runs** ([#508](https://github.com/aseeber/PyFiji/issues/508)) |
| `Measure` | `<roipopup>` | *(none)* | the same registry entry | the same | **runs** |
| `Summarize` | `Analyze` | `sum` | `:888` `summarize()` | — | **runs** |
| `Clear Results` | `Analyze` | `clear` | `:938` `resetCounter()` | — | **runs** |
| `Set Measurements...` | `Analyze` | `set` | `:149` `doSetDialog()` | `doSetDialog` itself ([#502](https://github.com/aseeber/PyFiji/issues/502)) | refuses |

**Four of the five run as of #508**, and what §2 below priced as the second gate turned
out to cost nothing: the default measurement word is `AREA+MEAN+MIN_MAX` and
`ij.process.ImageStatistics` computes all three unconditionally in `getRawStatistics`.
The arm's whole remaining cost was the heading write §2 named. `docs/wayfinder/
measure-slots.md` is that ticket's reading.

`Measure` is **one label at two paths**. `image_canvas.ROI_POPUP_ROWS` gives the ROI popup
a `Measure` item with no command of its own, so `popup_item_command` falls back to the
label and the click reaches the same `COMMANDS["Measure"]` entry the menu bar does. Two
backlog rows, one `MENU_GAPS` entry, and the popup one acts on the **front** image rather
than on the canvas that was right-clicked — `docs/wayfinder/roi-popup-witness.tsv`, #104.

**The four floors are four different subsystems and none of them is the table.** That is
the ticket's finding and it is the opposite of what the queue's own summary suggested:
`ij.plugin.filter.Analyzer` sits in the backlog next to classes whose whole gap is one
absent collaborator, and this one has two rows with no gap at all.

## 2. Why `Measure`'s floor is not `ij.process.ImageStatistics`

Three tickets before this one name `ij.process.ImageStatistics` as what stands between
PyFiji and a measurement — #288, #289 and #290 all do, and `rank_filters.py:169` says it
again for `Remove Outliers...`. Reading `Analyzer.java` from the top agrees with them:
`measure()` at `:277-282` is `stats = imp.getStatistics(measurements)` and everything
after it is arithmetic over that object.

Running it does not agree. In statement order:

```
:259    String lastHdr = rt.getColumnHeading(ResultsTable.LAST_HEADING);
:260    if (lastHdr==null || lastHdr.charAt(0)!='M') {
:261        if (!reset()) return;
...
:302    boolean reset() {
:304        if (rt.size()>0 && !disableReset) ok = resetCounter();
:306        if (ok && rt.getColumnHeading(ResultsTable.LAST_HEADING)==null)
:307            rt.setDefaultHeadings();
```

`LAST_HEADING` is 37 (`ResultsTable.java:41`) and `setDefaultHeadings` writes headings 0
through 37 (`:859-862`) into a table that has no columns at all. Then `saveResults` writes
the numbers through the **indexed** door, `rt.addValue(ResultsTable.AREA, stats.area)` and
twenty-three more of the same shape (`:556-704`).

`ij1/results_table.py` is dense by decision: `_headings` is parallel to `_columns`, every
door appends, and a heading with no column cannot exist. Its header defends that at length
and ends the defence with a prediction:

> **`addValue(int,double)` and `setHeading`, the two doors that can leave a column *hole*.**
> … The day a caller needs the indexed write, this is where the sparse model goes.

This is that caller, and it arrives two methods above the statistics. So the mechanism
`command_survey.MECHANISM_NAMES` gained is `ResultsTable.setDefaultHeadings` and not the
engine — a name in that table with no live refusal is dead vocabulary by its own rule, and
`ImageStatistics` has no row refusing on it until the sparse model exists.

**Read this as a reading rather than as a ranking.** The engine is still the larger of the
two absences by a very long way; what the source says is only that it is not the one a
click meets first.

## 3. What the effect reference saw, and the arm it could not reach

`command-effects.tsv` has a cell for all four arguments. The pre-state seeds the system
table with two rows and the columns `X` and `Y` (`tools/command_effects.js:2234-2239`) and
records three observables off `Analyzer.getResultsTable()`: `rtn` its size, `rthead` its
heading line, `rt` a digest of every row's `getRowAsString`.

| arg | `rtn` | `rthead` | `rt` |
| --- | --- | --- | --- |
| — (pre) | `2` | `" ,X,Y"` | `768f60f7` |
| `sum` | `6` | `" ,Label,X,Y"` | `88a55eb0` |
| `clear` | `0` | `" ,"` | `e3b0c442` |
| *(none)* | `1` | `" ,Area,Mean,Min,Max"` | `02d4ac43` / `8a3b4e8a` |
| `set` | — | — | — |

`tests/test_analyzer.py` reproduces the first three from PyFiji, digest included, by
seeding the same table the same way. All three matched on the first run.

The fourth row is the one PyFiji cannot produce, and its `rthead` is the finding restated:
`" ,Area,Mean,Min,Max"` is four columns from three bits of `prefs.MEASUREMENTS`' default
19 (`AREA+MEAN+MIN_MAX`, `:40`), and they arrive through `setDefaultHeadings` and the
indexed door. The two digests differ between specimens, which is the `specimen-dependent`
tier doing its job — the numbers are the 8-bit and 16-bit images'.

The fifth is empty on both specimens, and `tools/empty_cells.py` already carries the
ruling for it.

### The `clear` cell measured an arm a click does not take

`resetCounter`'s save prompt is six conjuncts on one line:

```
:945    if (counter>0 && lineCount>0 && unsavedMeasurements && !macro && ij!=null && !ij.quitting()) {
:946        YesNoCancelDialog d = new YesNoCancelDialog(ij, "ImageJ", "Save "+counter+" measurements?");
```

The harness falsified `!macro`. `command_effects.js:2345` runs each command on a thread
named `Run$_cef` and calls `IJ.run(label, options)` with a non-empty options string, so
`IJ.macroRunning()` is true — which fires `setup`'s own `unsavedMeasurements = false` at
`:102-103` **as well as** `resetCounter`'s `macro` term at `:943`. Two of the six, from one
fact about the driver.

The prompt is armed by ordinary use: `rt.show("Results")` calls
`Analyzer.setUnsavedMeasurements(true)` for any non-empty table
(`ResultsTable.java:1095-1096`), and the harness's own setup calls it. So on the real
desktop this row asks *"Save 2 measurements?"* and **can be cancelled** — the only one of
this class's five rows that can fail — and no cell in the reference can show that.

PyFiji reaches the recorded outcome by a third route: `lineCount` reads a `TextPanel` that
does not exist here, so it is 0, and `IJ.getInstance()!=null` is false for the reason
`ij1/commands.py` gives about `File > Quit`. Three routes, one outcome, and only one of the
three is PyFiji's shortfall — which is why the row ships built with the prompt named rather
than stubbed. `docs/agents/measuring.md:281` is the other half of this: `YesNoCancelDialog`
has no macro escape, so a harness that had *not* falsified `!macro` would have hung rather
than recorded a cell.

This is #305's `File > Save` note one class further on — *the reference measured the arm a
menu click reaches least* — and it is the second time in three tickets. The pattern worth
carrying: **a cell recorded through `IJ.run` on a `Run$_` thread has taken every
`macroRunning()` branch in the class**, and those branches have to be listed before the
cell is read as *what the row does*.

## 4. What `Set Measurements...` is, and why one widget is the whole of it

`doSetDialog` is 83 lines and every one of them is dialog. In call order, against
`ij1/generic_dialog.py`:

| call | site | PyFiji |
| --- | --- | --- |
| `WindowManager.getIDList` | `:152` | built here (#327) |
| `WindowManager.getImage(int)` | `:160`, `:164` | built here (#327) |
| `Macro.getOptions` / `setOptions` | `:166-170` | built |
| `new GenericDialog(String)` | `:172` | built |
| `gd.setInsets` | `:193`, `:203`, `:205` | built |
| **`gd.addCheckboxGroup(10, 2, …)`** | `:194` | **absent** |
| **`gd.addCheckboxGroup(3, 2, …)`** | `:204` | **absent** |
| `gd.addChoice` | `:206` | built |
| `gd.addNumericField` | `:208` | built |
| `gd.addHelp` | `:209` | built |
| `gd.showDialog` / `wasCanceled` | `:210-212` | built |
| `gd.getNextBoolean` ×24 | `:239` | built |
| `gd.getNextChoiceIndex` | `:215` | built |
| `gd.getNextNumber` | `:221` | built |

Two of fourteen. That is `GenericDialog.addSlider`'s shape exactly — #307's `Process >
Math > Gamma...`, whose arithmetic was already here and which could not ask for its number
— and it is why the mechanism is named for the widget rather than for the dialog or the
class.

The two `getIDList`/`getImage` rows are the ticket's own contribution to that table: they
were absent when the ticket started, which would have made the row stop at a list rather
than at a widget, and a refusal that names the wrong floor is worth less than no refusal at
all. They are twenty-five lines and they belong to `ij.WindowManager` regardless of this
row.

## 5. Two claims retired, and how each of them had survived

Both were true when written and both were about `Analyzer`'s absence, which is the class of
claim nothing in `tools/` sweeps: `claim_audit` reads claims that PyFiji *waits* on
something, and these were claims that PyFiji *has* no caller for something.

**`ResultsTable.showRowNumbers(false)` beeps for the system table** (`:888-892`).
`results_table.py` transcribed the setter without the guard and said *"PyFiji has neither
that table nor a status bar on this path"*. The status bar has been there since #64; only
the table was missing. Written now, and its asymmetry is worth the line — only `False` is
refused, which is how `Analyzer`'s static block turns numbering **on** at `:55`.

**`prefs.PRECISION` said *"PyFiji has no `Analyzer` — so this key IS that initialiser"***.
It is the initialiser's input now, and the difference is observable: `Analyzer.setPrecision`
moves the field at run time, so a preference could decide only the *first* table of a
session where the field decides every one after it. Its sibling four lines up in the same
class — `measurements`, `Analyzer.java:40` — had no registry entry at all until this
ticket, which is the failure mode a registry of *cited* keys has: the one you have makes
the one you lack look accounted for.

A third, smaller: `results_table.py` grouped `show`, `setIsResultsTable` and the static
`getResultsTable()` under *"the window, and everything that reaches it"*. One of the three
is a window method. `show`'s first thirteen lines are `title`, `showRowNumbers`,
`isResultsTable` and `Analyzer.setUnsavedMeasurements` — four model writes priced at a
`TextWindow` nobody was going to build, and the reason the leading `" ,"` column in every
`rthead` above had no explanation on the PyFiji side.

## 6. What is still owed, and what it would cost

* **`ij.process.ImageStatistics`** and its four subclasses — 1,139 lines of Java over
  `ImageStatistics`, `ByteStatistics`, `ShortStatistics`, `FloatStatistics`,
  `ColorStatistics`. With `prefs.MEASUREMENTS`' default of 19 a `Measure` needs only area,
  mean, min and max, so the first useful subset is much smaller than the class.
* **The sparse column model** — `ResultsTable.setDefaultHeadings` plus
  `addValue(int,double)` plus `setHeading`. This is a change to the representation
  `results_table.py` chose, not an addition to it, and `getColumnIndex`'s
  stop-at-the-first-null is the behaviour that comes with it.
* **`ij.text.TextPanel`** — `displayResults` ends at `IJ.write`, which *creates* the
  Results window rather than refreshing it (`IJ.java:539-546`). Every other window call in
  this class is guarded by a null test and so is skippable; this one is not, and it is why
  `Measure` could not have shipped as a row that quietly fills a table nobody can see.
* **`GenericDialog.addCheckboxGroup`** — two grids, and the second-cheapest of the four.
* `Roi.getLength`, `Roi.getFeretValues`, `Roi.getConvexHull`, `ij.process.EllipseFitter`
  and `ij.gui.ProfilePlot`, for the measurement bits above the default 19.
