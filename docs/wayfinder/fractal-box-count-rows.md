# `ij.plugin.filter.FractalBoxCounter` — one row, and neither of its measured cells reaches the part that is missing

[#428](https://github.com/aseeber/PyFiji/issues/428). Measured by
`tools/fractal_box_counter_reference.js` under `jjs -cp ij-1.54p.jar`, **no Fiji running, no
file opened, no dialog constructed and no window shown** — 337 rows in
`fractal-box-count-reference.tsv`, provenance in `fractal-box-count-env.tsv`, compared cell for
cell by `.venv/Scripts/python.exe tools/fractal_box_counter_survey.py --compare` (4,381 cells)
and by `tests/test_fractal_box_counter.py`.

The row is `Analyze ▸ Tools ▸ Fractal Box Count...`, specimen-dependent, and its committed cell
is `docs/wayfinder/command-effects.tsv:367`: **`THREW` on both specimens**, with `wins`, `log`
and `threw` moving on each and `img.roi=0:32,32,16,16>none` on the first.

Every figure below is derived rather than transcribed — the two counts in the first row off
`command_survey.leaves()` and `executer.COMMANDS`, the rest off the tool or the pin named beside
them.

| | before | after |
| --- | --: | --: |
| rows of `Analyze ▸ Tools` answered, of 11 leaves | 3 | 4 |
| new mechanism names | — | **0** |
| purpose-built references taken | — | 1 (337 rows, 4,381 graded cells) |
| committed cells asserted | — | 1 (`command-effects.tsv:367`, both passes) |
| backlog rows | 192 | 191 |
| tickets | 68 | 67 |
| mechanism queue, labels | 125 | 125 |
| `port_barrier` pins | 222 / 266 / 85 | 223 / 268 / 85 |
| `fiji-locks.md` *neither* | 46 | 47 |

---

## 1. The row runs, and what is missing sits below every measured statement

`FractalBoxCounter.plot:216` is `new Plot("Plot", "log (box size)", "log (count)", px, py)` and
`:220` shows it. `ij.gui.Plot` is 4,440 lines of Java and PyFiji has two constants out of it
(`ij1/profiler.py:103-116`, which says why there is no `plot.py`). So the transcription raises
`NotTranscribed` at `:216` and everything above it is built.

> **CORRECTION ([#570](https://github.com/aseeber/PyFiji/issues/570)).** `ij1/plot.py` exists
> and draws a default line plot, so `:216`'s constructor and `:217`'s `setLimits` both run
> now. The refusal moved down two statements, to `:218`'s `PlotWindow.CIRCLE` markers and
> `:219`'s `ij.gui.Plot.addLabel`, and `PLOT_ABSENT` names them. The paragraph below is
> unchanged in its reasoning and its *"waits on"* is re-pointed with it: what the row waits
> on is a member, not the class.

That would ordinarily make the row a `MENU_GAPS` entry — *this row waits on
`ij.gui.Plot.addLabel`* —
and it is not one. The reason is in the measured cell, and it is the whole of this ticket's
decision:

* **pass a** is 8-bit and *not binary*, so `:73`'s `ip.isBinary()` is false and the row stops at
  `:74`'s `IJ.error("8-bit binary image (0 and 255) required.")`. It stops **after** `:72`'s
  `imp.deleteRoi()`, which is why the cell carries `img.roi=0:32,32,16,16>none`: a row that
  refuses is not a row that changed nothing.
* **pass b** is 16-bit, so `PlugInFilterRunner`'s type check answers first with `"Fractal Box
  Count..." requires an image of type: 8-bit grayscale` and `run` is never called at all.

So a `MENU_GAPS` entry would have refused the click at the door and made **both** cells
unreachable. The row is registered in `MENU_ROWS`, `command_survey.classify_row` files it under
`runs`, and the raise sits inside — which is `ij1/z_projector.py`'s shape (four cited arms under
a row that runs) arriving on a class whose cell happens never to reach its own.

`tests/test_edm.py:301-337` had written the first half of this down before the module existed:
`ij/plugin/filter/EDM.java:200` raises the identical string from the identical `isBinary` test,
and *"`FractalBoxCounter` calls `imp.deleteRoi()` **before** the guard, so it refuses and
changes the image"*. That reading is now a transcription and a test.

---

## 2. The default box-size list cannot measure the dimension it exists to measure

The class javadoc says the routine *"counts the number of boxes of a given size needed to cover
a one pixel wide, binary (black on white) border"* and that the slope's negative is the fractal
dimension. The reference includes a **Sierpinski carpet** at three levels, 27×27, whose
dimension has a closed form: `log 8 / log 3 = 1.8928`.

The box counts are exactly `8**k` at every box size that is a power of three:

| box size | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 12 | 16 | 32 | 64 |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| boxes | **512** | 172 | **64** | 48 | 35 | 24 | 16 | 9 | 4 | 1 | 1 |

Fit the two exact points and the answer is `1.892789` — the closed form to six digits, which is
`test_the_carpet_does_not_recover_its_own_closed_form_and_the_box_list_is_why` asserting that
the whole pipeline is correct. Fit the list `:33` remembers —
`2,3,4,6,8,12,16,32,64`, which holds **one** power of three — and the answer is **1.5757**. The
two largest boxes cover the whole 27-pixel object and count 1 apiece, so two of the nine points
sit at `log 1 = 0` and drag the line flat.

ij1 fits all nine and reports the number without a word. `solid` in the same table is a filled
16×12 rectangle, which has dimension 2, and it comes back as **1.2044** for the same reason.

**This is not a defect in the transcription and not one in ij1.** It is what *"boxes that are 2
to 64 pixels wide"* means on an image smaller than 64 pixels, and the reason it is recorded here
is that the row offers no warning: a user with a 256-pixel specimen gets a sensible number and a
user with a 27-pixel one gets 1.58 in the same column with the same formatting.

---

## 3. Three ways the box-size field ends badly, and only two of them are exceptions

`s2ints:90-99` is the whole of the validation, and it puts no bound on what comes out:

* **A negative size throws.** `maxBoxSize` is `Math.max(0, size)` over the list (`:69-70`), so
  `-2` leaves it at `:37`'s **0** and `counts` is `new int[1]` (`:71`). `count:159-160` then
  clears `counts[1..size*size]` and dies on the first index —
  `ArrayIndexOutOfBoundsException`, measured, in the reference's `count` group.
* **A size of zero hangs.** `:166` is `x+=size` and `:167` tests `x+size>=right`; for `size==0`
  over a roi of positive width neither ever changes, `done` is never assigned, and the
  `do/while` at `:162-178` runs for ever. Typing `0` into the dialog's text field is a menu click
  that never returns. **The reference refuses to measure it**, because measuring it would hang
  the instrument; `tests/test_fractal_box_counter.py` asserts the two expressions that cause it
  instead of taking the turn, and `tools/fractal_box_counter_reference.js`'s header says so.
* **An unparsable size is not an exception at all.** `:96` catches `NumberFormatException`, logs
  `"" + e` and returns `null`; `:65-66` then returns quietly. A click that typed `abc` writes one
  line to the Log, reports success and changes nothing.

### 3a. `Integer.parseInt` is stricter than Python's `int` twice and looser once

The two that reject what Python accepts are underscores (`1_0` is 10 in Python and a log line in
ij1) and the 32-bit range (`99999999999` is a log line in ij1 and, in a naive transcription, a
`counts` array of 10^22 elements).

The one that goes the other way is the one this port **got wrong until the reference was read**.
`Character.digit(c, 10)` accepts every Unicode decimal digit, so `Integer.parseInt("٧")` —
Arabic-Indic seven — is **7**, and an ASCII-only test written from the obvious reading of
*"digits"* refused a token ij1 accepts. `unicodedata.decimal` is that rule spelled once;
`str.isdigit` is not it, because it also admits superscripts.

---

## 4. `FindMargins`' three unguarded loops are safe, and `count`'s two edge narrowings are dead

`FindMargins:101-146` scans four one-pixel strips for the first that holds a foreground pixel.
Only the first is bounded (`:112-115`, `No non-backround pixels found.` — ij1's typo, kept). The
other three have no bound and need none: once a foreground pixel is known to be in column
`left`, the `top` scan of rows from `left` rightward must hit it, and `right` and `bottom` walk
inward over a region that contains it. The `margins` group drives every specimen through both
foreground phases and **one row of eighteen answers `false`**, which is the empty specimen.

The same fact kills three mutants. `FindMargins` returns the *tightest* rectangle containing a
foreground pixel, so by construction nothing outside it is foreground — and
`ImageProcessor.setRoi` clips at the image edge. Therefore:

* `count:168`'s `w = right-x` can only ever widen a box over background, which cannot change
  `histogram[foreground]` and so cannot change which bin of `counts` is incremented;
* `:173-174`'s `h = bottom-y` is the same widening one axis over;
* `:124`'s `width-left` origin can only ever skip columns already known to hold none.

All three are **optimisations wearing the shape of decisions**, and no specimen can be built that
would grade them. `tests/test_fractal_box_counter.py`'s `EQUIVALENT` table holds them at zero
cells with the argument beside each, rather than leaving them as coverage holes somebody will try
to fill.

The other six statements of `count` and `FindMargins` are graded hard: the mutants that change
them move 388, 318, 127 and 16 cells of 4,381.

---

## 5. A fitter arrived, and it brought no minimizer

`plot:194-196` is

    CurveFitter cf = new CurveFitter(Tools.toDouble(sizes), Tools.toDouble(boxCountSums));
    cf.doFit(CurveFitter.STRAIGHT_LINE);
    double[] p = cf.getParams();

and `ij1/curve_fitter.py`'s header had said since [#86](https://github.com/aseeber/PyFiji/issues/86)
that *"the fitting is not here and is not owed: nothing in PyFiji fits a curve, and `Analyze ▸
Calibrate...` — the one command that would — is not built."*

`doFit:214-218` is why that sentence could be true and this row could still land:

    if (this.fitType == STRAIGHT_LINE) {    // no minimizer needed
        finalParams = new double[] {0, 0, 0};
        doRegression(finalParams);
        linearRegressionUsed = true;
    } else { ... minimizer.minimize(...) ... }

`STRAIGHT_LINE` is the one fit type of twenty-five whose parameters are *both* regression
parameters (`getOffsetAndFactorParams:1189-1194` gives it `offsetParam=0`, `factorParam=1`,
`hasSlopeParam=true`), so `numRegressionParams == numParams` and `doRegression` computes the
whole answer in one pass. `ij.measure.Minimizer`, the simplex, and the 25-way
`makeInitialParamsAndVariations` are all still absent and still named — `CurveFitter.do_fit`
raises for every other fit type — and `Analyze ▸ Calibrate...` is no closer, because thirteen of
the **fourteen** fits it offers end in `minimizer.minimize`.

*(That number was `eleven` in `ij1/curve_fitter.py`'s `FIT_LIST` comment from #92 until this
ticket, while `calibrator.function_list`'s own docstring said "fourteen fit names" and
`N_FITS` sliced correctly. `EXP_RECOVERY+1` is 14 and always was. Nothing could tell, because
the figure was prose about a list the code slices by a constant — a number with no reader, found
by reading the paragraph.)*

### 5a. Three things `doRegression` does that its six lines do not say

* **The divisors can be zero and ij1 answers rather than throwing.** `sumX2 - sumX*sumX/sumWeights`
  is exactly zero when every `x` is the same — a one-point fit is one — and `sumWeights` is zero
  for an empty table. Java gives `NaN`, `:918-919` catches it and answers a slope of **0**.
  `curve_fitter._jdiv` is why a Python transcription reaches that guard instead of raising above
  it.
* **The residual is floored, not reported.** `:928-929` refuses to report a sum of squared
  residuals below `2e-15` of the terms that built it, because the six terms alternate sign and
  each is large when the answer is near zero. A perfect fit through four exact points reports
  `4.8e-13` and not `0`.
* **The constructor drops NaN pairs and keeps infinities.** `:162` tests
  `isNaN(xData[jj] + yData[jj])`, so a NaN in either array removes the pair — and a `-Infinity`,
  which is exactly what `(float)Math.log(0)` would produce, stays and poisons the offset to
  `-Infinity` with a `NaN` residual. No specimen can make one (`count` returns at least 1 for a
  roi `FindMargins` found), so the `fit` group reaches it directly.

### 5b. The logs are `float` and the fit is `double`, and the narrowing is load-bearing

`sizes` is a `float[]` (`:191`) and `boxCountSums` is a `float[]` filled at `:233` with
`(float)Math.log(boxSum)`; `Tools.toDouble` then widens both back. So every number the fitter
sees is a `double` holding a `float`'s worth of a logarithm. A transcription that fitted `float64`
logs — the obvious simplification, since `numpy` has no reason to narrow — answers a different
slope on every specimen and moves **53** cells of this reference.

---

## 6. One pixel fits a slope of negative zero

The `dot` specimen is one foreground pixel. Every box at every size holds it, so every box count
is 1 and every log-count is exactly `0`. `doRegression:915` then divides a zero numerator by a
positive denominator, `factor` is `+0.0`, and `D = -p[1]` is **negative zero** — which
`IJ.d2s(D,4)` prints as `D=-0.0000`.

A transcription that wrote `D = 0.0 - p[1]` would print `D=0.0000` and agree with ij1 on every
other specimen in the table. It is one label cell of 4,381, and it is the reason `d` is recorded
as a `double`'s **bit pattern** rather than as a decimal.

---

## 7. The table is the system one, and the columns are a union

`doBoxCounts:227` is `ResultsTable.getResultsTable()` — the accumulator every `Analyze` row
shares — and `:228-229` append one labelled row per click. The column names are `"C" + boxSize`,
so two clicks with different lists leave a table whose columns are the union of the two:

    click 1  border   C2 C4 C8              1  border  44  20   8
    click 2  carpet   C2 C4 C8 C3 C9        2  carpet   0   0   0  64   8
    click 3  border   C2 C4 C8 C3 C9        3  border  44  20   8   0   0

**The cells a click did not measure read `0`, not blank.** So the second row of a two-click table
reports a box count of zero for a box size nobody counted, and the third reports two of them.
That is `ResultsTable`'s own behaviour rather than this row's, and it is worth recording because
the column header says `C3` either way.

`:236`'s `rt.addValue("D", D)` and `:237`'s `rt.show("Results")` are **below** `plot()`, so on a
binary image PyFiji leaves a real, labelled row with its `C<size>` columns and no `D`, and never
shows it. That is ij1's own statement order with one statement missing, and it is the whole of
what `ij.gui.Plot` costs this row.

---

## 8. What this ticket did not add, and one thing it did not chase

* **No mechanism name.** The refusal is inside a row that runs, so it is not a `MENU_GAPS` value
  and `command_survey.MECHANISM_NAMES` holds at 37. §1 is the argument.
* **No `--check` tool.** `tools/fractal_box_counter_survey.py` has `--write-synth`, `--measure`
  and `--compare`, the same three `unsharp_mask_survey` has, so `check_sweep`'s population is
  unmoved at 60 and `CLAUDE.md`'s running total needed no correction.
* **No `ij.gui.Plot` and no `ij.measure.Minimizer`.** Both are named at the statement that would
  have needed them. The first is 4,440 lines, and **fourteen** classes of the pinned 1.54p tree
  construct one — derived by grepping `new Plot\s*\(` over `build/ij1src`, not counted by hand.
  Three of the fourteen are behind menu rows this project still owes:
  `ij.plugin.ZAxisProfiler` ([#409](https://github.com/aseeber/PyFiji/issues/409)),
  `ij.plugin.filter.LineGraphAnalyzer` ([#429](https://github.com/aseeber/PyFiji/issues/429))
  and `ij.plugin.filter.Calibrator`, which is `Analyze ▸ Calibrate...` — the row
  `ij1/curve_fitter.py`'s header has named since #86 as the one that would pay for a fitter, and
  which §5 says is no closer. Two more —
  `ij.gui.ProfilePlot` and `ij.plugin.frame.RoiManager` — are already mechanism names of their
  own. That is the argument for building the class as a mechanism ticket rather than as a fifth
  of this row.
* **The `0` that hangs was not reported upstream**, and this is the one thing left undone that a
  reader might expect. It is a defect in ImageJ 1.54p reachable from a menu with one keystroke;
  PyFiji's policy is to reproduce ij1 including its defects (ADR 0005) and this repo has no
  channel for telling ij1 about one. Recorded here, in the module docstring and in a test, so
  that whoever opens that channel has the three line numbers ready.
