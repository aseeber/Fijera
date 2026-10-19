# `ResultsTable`'s fixed slots, and the three rows behind them

[#508](https://github.com/aseeber/PyFiji/issues/508). One mechanism —
`ResultsTable.setDefaultHeadings` — three labels, and the three left it three different
ways. This is the reading behind the sparse model in `src/pyfiji/ij1/results_table.py` and
the measuring half of `src/pyfiji/ij1/analyzer.py`; the modules' own headers carry the
transcription notes and this file carries what does not belong in a docstring.

Line numbers are `build/ij1src/ImageJ-1.54p/ij/` unless they say otherwise. **No Fiji
launch and no desktop lock**: every figure below is derived from committed references —
`command-effects.tsv`, `z-axis-profile-reference.tsv` and `results-table.tsv`.

## 1. Four lines of ij1, and the model under them

`setDefaultHeadings` is four lines (`measure/ResultsTable.java:858-863`):

    public void setDefaultHeadings() {
        for(int i=0; i<defaultHeadings.length; i++)
                headings[i] = defaultHeadings[i];
        showRowNumbers(true);
    }

It writes the thirty-eight strings of `defaultHeadings` (`:35-39`) into `headings[0..37]`
by direct array write. It calls neither `setHeading` nor `getFreeColumn`, so **no column is
made**: `lastColumn` stays -1, `getHeadings()` stays empty, and `getColumnHeadings()` is
still just the row-number field. Everything observable about the call happens later.

PyFiji's table was **dense** — `_headings` parallel to `_columns`, every door appending —
and its header had named the day that would end:

> `addValue(int,double)` and `setHeading`, the two doors that can leave a column *hole*.
> … The day a caller needs the indexed write, this is where the sparse model goes.

That day is this one. The four arrays are `maxColumns` wide now, `_last_column` is the
highest written slot rather than a count, and `_add_columns` doubles them (`:161-178`).
Three behaviours come back with the shape and none of them is reachable in a dense model:

* `getColumnIndex` **stops at the first null heading** (`:431-439`). After
  `setDefaultHeadings` that is slot 38, so a heading written into slot 40 by hand cannot be
  found at all. That is ij1's and it is the sharpest available answer to *why `setHeading`
  is deprecated*.
* `getColumnHeading(int)` reads the **heading** array, so a named slot with no column
  answers its name while `columnExists(int)` answers false. The pair is the whole of
  `Analyzer.measure`'s first statement.
* both rendering loops run `i<=lastColumn` **with a `columns[i]!=null` gate** (`:658-666`,
  `:719-732`), which is why a six-slot table renders four fields.

### The one quirk the slot model can produce, measured rather than reasoned about

`getColumnHeadings`' `headingSet` block (`:645-651`) repairs a `setHeading` duplicate by
**deleting** the offending column — and it does not move `lastColumn`. Both loops then run
to a slot that is null, so the heading line *and* every row end in a trailing delimiter.
They trail it alike, so the table stays self-consistent and what it has is one empty column
at the end. `tests/test_results_table_reference.py` asserts both halves, because *"the
repair is harmless"* and *"the repair is harmless because it is symmetric"* are different
claims and only the second is true.

## 2. `Analyze ▸ Measure` runs, and the second gate cost nothing

`measure()`'s first statement is `rt.getColumnHeading(ResultsTable.LAST_HEADING)`
(`plugin/filter/Analyzer.java:259`), null on any table that has not been given the default
headings, which sends `:260` into `reset()`, whose second line is the heading write.
Below that is `imp.getStatistics(measurements)` — the `ij.process.ImageStatistics` that
#288, #289, #290 and `rank_filters.py:169` all name as what stands between PyFiji and a
measurement.

**It asked for nothing new.** `systemMeasurements` defaults to `AREA+MEAN+MIN_MAX`
(`:40`), which is 19, and `ImageStatistics.getRawStatistics` computes area, mean, standard
deviation and mode *unconditionally* on every path — `MIN_MAX` adds only the two-ended
walk, which `image_statistics.py` has had since [#358](https://github.com/aseeber/PyFiji/issues/358).
So the row's entire remaining cost was the four-line heading write and the indexed value
door beside it, and the statistics engine three tickets had priced it at was already here.

What `saveResults` still declines is eleven measurement bits, and the guard is on the
**word** rather than on the method — `image_statistics.get_statistics`' shape one class
down. Nine of the eleven are declined by that function already; the two this class is the
first floor for are `PERIMETER` and `FERET`, which want `Roi.getLength`,
`Roi.getConvexHull` and `Roi.getFeretValues` and are not about statistics at all.

### The measured cell, reproduced

`command-effects.tsv:347`, both specimens, every term:

| term | specimen A (64x64x17, 8-bit) | specimen B (96x64x16, 16-bit) |
| --- | --- | --- |
| `rtn` | `2>1` | `2>1` |
| `rthead` | `,X,Y` → ` ,Area,Mean,Min,Max` | the same |
| `rt` | `768f60f7>02d4ac43` | `768f60f7>8a3b4e8a` |

The `rt` term is the SHA-256 prefix of every row rendered through `getRowAsString`, so it
grades the **format** as well as the numbers: specimen A's single row is
`1\tArea=256\tMean=180.500\tMin=0\tMax=254`, with `256` bare and `180.500` at three places
in the same row because only the second arrived non-integral in its column's first
twenty-four values. That is `results-table.tsv`'s `pin` group reaching a menu row for the
first time.

`rthead` is where the slot model is visible from outside. Three bits fill slots 0, 1, 4 and
5; `StdDev` and `Mode` are named and empty; `lastColumn` is 5 and four headings render.

### Two named absences became live callers

`IJ.write`'s and `IJ.setColumnHeadings`' `else` arms are `System.out.println`
(`IJ.java:545`, `:635`). `ij.py` said in as many words that the second *"has no caller"*,
because `ResultsTable.show`'s `"Results"` arm returns above it when the panel is null.
`Analyzer.displayResults` is **not** guarded on the panel (`Analyzer.java:849`, `:862`), so
a headless PyFiji prints the heading line and the row to stdout — which is what a headless
ij1 does, and is the only way `Measure` can be a row that *shows* anything here. A named
absence that a new caller makes live is a different thing from one that was wrong, and
this is the first of them in `ij.py`.

## 3. The other two labels, and neither left the way the entry predicted

### `Plot Z-axis Profile` → `ij.gui.Plot`

[#409](https://github.com/aseeber/PyFiji/issues/409) went looking for `ij.gui.Plot` and
found a nearer absence three methods above it: `ZAxisProfiler.java:252` is
`analyzer.saveResults(stats, roi)`, called unconditionally inside the per-slice loop, one
statement below the statistics PyFiji could compute and one above the mean the row exists
for. Building it moves the refusal 147 lines down the file and **no distance at all**
towards a plotted row: the click now lands on `:105`'s `new Plot(...)`, 4,440 lines, which
is where #409 started.

That is the honest shape of a row whose nearer gate was one statement and whose far one is
a class, and the detour was right about the order. What it bought is measurable:
`z-axis-profile-reference.tsv` had **112 gated cells of 348**; it has 34, and the 78 that
moved are the per-slice means, bit for bit against ij1's `float[]`, over 26 cases of
calibration, selection and macro option. 314 of 348 cells now compare and none disagrees.

It also forced the gate to be read **per field** for the first time. `firstTime.after` is
written at `getPlot:141`, thirty-six statements below the constructor the row now stops at,
so one group of four fields has two verdicts — three measured answers and one gate.
`z_axis_profiler_survey.is_gated` is that predicate and `compare()` and the test share it,
because a group-shaped gate in one and a field-shaped gate in the other is two different
coverage figures for one run.

**[#587](https://github.com/aseeber/PyFiji/issues/587) built the plot's last piece and the
row runs**, so the 26 `firstTime.after` cells this paragraph singles out are ungated and all
26 agreed on the first comparison. Eight cells are still gated — four on a line selection,
four on the cTable — and the per-field predicate is what the surviving gate is still read
through. The reading above stands with one correction: the far gate was a class, and what
the row wanted out of it was `setStyle` plus about fifteen statements of circle drawing.

### `Measure Overlay` → `ImageStatistics.getCentroid`

This row never reached `Measure` at all, and its own cell had been saying so for four
tickets. `OverlayCommands.java:76-89`:

* `roi=32,32,16,16` is a rectangle, so `isArea()` holds and `roi0` survives `:66-67`;
* the single overlay element is `4,4,8,8`, so `:81` asks for its centroid — ≈(8,8);
* `:83` is `roi0.contains((int)stats.xCentroid,(int)stats.yCentroid)`, and the two
  rectangles are **disjoint by construction**, so it is false;
* `:85-86` are skipped and `IJ.run(imp, "Measure", "")` is never called.

So the cell's `-` on both specimens — *nothing moved* — is a fact about the guard and not
about the table. `empty_cells.py:1094` had the disjoint-rectangle reading committed; the
registry had the other one. A mechanism can be right about why a row refuses and wrong
about which statement it refuses at, and only driving it tells the two apart.

The row waits on the guard's **input**, which is `ImageStatistics.getCentroid` — four
overrides behind the `CENTROID` bit, declined by name by `image_statistics.get_statistics`
today. Named for the method rather than for `ij.process.ImageStatistics`, which this port
builds for two option bits already: `ResultsTable.setDefaultHeadings`' own rule, applied to
the class one door down.

**Siting it in `mechanism_reach` took two attempts and the first is worth recording.** The
call is `getCentroid(ip, minThreshold, maxThreshold)` inside each subclass constructor —
*unqualified* — so the graph resolves it to the class that owns the body. A seed on
`("ij.process.ImageStatistics", "getCentroid")` alone is reached by **no row of the 422**,
and `second-reading` ruled the row out. Three of the four constructors own an override;
`ColorStatistics` calls the base class's one-argument form and declares none, which the
tool itself settled by failing on a site whose class has no such method.

## 4. What did not move, and why that is the expected answer

`port_barrier`'s three numbers are unchanged at 262/295/97. Its own ledger predicted half
of that: `analyzer.set_default_headings` was *"a public static whose entire body is
`_refuse("measure")` … invisible to both pins because it declines by **calling** the
helper"*, and it is still invisible now that its body writes. The other half is arithmetic
— the refusals this ticket deleted (`measure`'s body, `set_default_headings`' body, two
`_refuse("profile")` sites) are matched by the ones it added inside `measure`,
`save_results`, `_save_stack_position` and `run`, each naming an absence the method
actually reaches.

A mechanism landing that moves no barrier count is not a mechanism that cost nothing. It is
a mechanism whose cost was a **model** rather than a method, and the sparse table is the
model: 913 measured `results-table.tsv` cells pass unchanged through it, which is the
evidence that the change was shape and not behaviour.
