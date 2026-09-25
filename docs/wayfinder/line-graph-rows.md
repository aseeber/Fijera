# `ij.plugin.filter.LineGraphAnalyzer` — one row, 120 lines of curve tracing, and a window at the end of them

[#429](https://github.com/aseeber/PyFiji/issues/429). `Analyze ▸ Tools ▸ Analyze Line Graph`
is `IJ_Props.txt:360` — `tools03="Analyze Line Graph",ij.plugin.filter.LineGraphAnalyzer` — and
the class behind it digitises a line graph: it walks the image column by column, decides which
run of foreground pixels continues which curve, and plots every curve it separated. Michael
Schmid rewrote it on 2022-07-19 to *"follow the curves"*, and that rewrite is the row.

The instrument is `tools/line_graph_reference.js` under `jjs -cp ij-1.54p.jar`, with no Fiji
running, no file opened and no window shown:

    .venv/Scripts/python.exe tools/line_graph_survey.py --write-synth
    .venv/Scripts/python.exe tools/line_graph_survey.py --measure
    .venv/Scripts/python.exe tools/line_graph_survey.py --compare

**20 specimens, 63 rows, 315 graded cells, nothing gated, and every one agrees.** The
reference is `docs/wayfinder/line-graph-reference.tsv` and the environment it was taken in is
`docs/wayfinder/line-graph-env.tsv`; the port is `src/pyfiji/ij1/line_graph_analyzer.py` and
the evidence is `tests/test_line_graph_analyzer.py`, 114 tests.

| | before | after |
| --- | --- | --- |
| this row's bucket | `NotBuilt` | **`runs`** |
| purpose-built references taken | — | **1**, 20 specimens |
| committed cells asserted | 0 | **315**, 0 gated, all agreeing first run |
| backlog rows | 185 | **184** |
| rows still somebody's to build | 54 | **53** |
| tickets | 61 | **60**; `_BY_CLASS` 40 → 39, `_BY_SUBMENU` held at 21 |
| `port_barrier` pins | 232 / 280 / 91 | **233 / 281 / 92** |
| `join_keys` sites / groups / files | 121 / 96 / 57 | **122 / 97 / 58**; `accumulators` held at 25 |
| `fiji_locks` *neither* | 55 | **56** |

## 1. The row runs, and the only thing it cannot do is draw

`run(ImageProcessor ip)` is one statement — `analyze(imp)` (`:31`) — and `analyze` spends
`:37-161` on arithmetic and `:162-180` on `ij.gui.Plot`:

    162   String xLabel = "X ("+cal.getUnits()+")";
    163   String yLabel = "Y ("+cal.getYUnit()+")";
    164   Plot plot = new Plot(WindowManager.getUniqueName("Line Graph"), xLabel, yLabel);
    ...
    177     plot.addPoints(xArray, yArray, null, Plot.LINE, "y"+(ranks.length-i));
    179   plot.setLimitsToFit(false);
    180   plot.show();

`ij.gui.Plot` is 4,440 lines and this tree has two constants of it, hosted at their reader in
`ij1/profiler.py:103-116`, which says why there is no `plot.py`. So `plot_data` transcribes
`:37-178` — *including* the three arguments `:164` evaluates before the constructor is entered
— and `analyze` raises `PLOT_ABSENT` there.

**That makes this a `MENU_ROWS` row and not a `MENU_GAPS` one**, which is the ticket's
decision. `ij1/fractal_box_counter.py:190-193` is the ruling and states it in general:
`command_survey.MECHANISM_NAMES` is the vocabulary for a row that refuses **at the door**, and
a row whose absence is four methods down does not. The counter-case is one submenu over:
`ij1/z_axis_profiler.py` *did* take the door, because `ZAxisProfiler.java:252` reaches
`ResultsTable.setDefaultHeadings` in the **middle** of the arithmetic and nothing downstream of
it is reachable. Here the only absence is the drawing.

### 1a. And the two measured cells are not reproduced, which is the price

`docs/wayfinder/command-effects.tsv:368` is `OK` on both specimens, with
`titles=second|s.tif>second|s.tif|Line Graph-1` — ij1 put a plot window up on both, and PyFiji
raises instead. That is stated here rather than left to be noticed.

It is not an argument for the door. A `MENU_GAPS` entry would not have reproduced those two
cells either — it would have refused one statement into `run` — and it would additionally have
made the tracer unreachable from a click and the 315 cells below unreachable from anything.
The cells were out of reach the moment `ij.gui.Plot` was; what the decision chose was whether
anything else went with them.

## 2. The oracle has no seam, so it takes the class's own no-window arm

Every other plot row this tree has measured had somewhere to stop. #409 drove
`ZAxisProfiler.getPlot()`, which is public and returns the object without showing it; #428's
`FractalBoxCounter` never reaches its plot on either measured specimen. `analyze` has no such
door: it is one method, `plot.show()` is inside it, and it is the row.

What makes it measurable is that `ij.gui.Plot` has a no-window arm of its own —

    Plot.java:1641   if ((IJ.macroRunning() && IJ.getInstance()==null) || Interpreter.isBatchMode()) {

— which builds the plot's `ImagePlus`, parks it in `WindowManager.setTempCurrentImage` and
returns null. **And the fork every other reference in this tree uses does not reach it.**
`IJ.macroRunning()` (`IJ.java:434-436`) returns a **private static field** that only `IJ.run`,
`IJ.open` and `IJ.newImage` write; renaming the thread `Run$_…` and calling `Macro.setOptions`
moves `Macro.getOptions()`, which is a different question. So the oracle sets the field by
reflection — #447's move one class over, for the same reason and against a different accessor
— and records `ij.macroRunning` and `ij.instance` in the env table as the arm's two conjuncts.

**The second guard is what happens if that reading is wrong.** `java.awt.headless` is set
before any AWT class loads, so a `new PlotWindow(...)` that should never run throws
`HeadlessException` instead of opening a window on somebody's desktop. `frames.up` and
`windows.open` are recorded and `--measure` refuses a run where either is non-zero.
`docs/agents/measuring.md` says a hazard you have written down is not a hazard you have
prevented; `docs/wayfinder/fiji-locks.md`'s twenty-seventh *neither* entry is where this pair
is filed.

**Headless cannot move a graded number**, and that is worth saying because it is the obvious
objection. Every cell below is read out of the `PlotObject`s `:177` hands `addPoints`, and
those are computed by `:37-178`, which reaches no AWT class at all. What `getImagePlus()`
renders afterwards is not read.

## 3. The two axis labels spell the same unit two different ways

`:162` asks `cal.getUnits()` and `:163` asks `cal.getYUnit()`, one line apart, and they are not
the same call. `Calibration.getUnits` pluralises three units by name
(`Calibration.java:161-168` — `pixel`→`pixels`, `micron`→`microns`, `inch`→`inches`) and
`getYUnit` returns the field. Measured on three specimens:

| specimen | `xlabel` | `ylabel` |
| --- | --- | --- |
| `single` and fifteen others | `X (pixels)` | `Y (pixel)` |
| `cal` | `X (microns)` | `Y (micron)` |
| `caldense` | `X (mm)` | `Y (mm)` |

So every plot this row draws on an uncalibrated image is labelled `X (pixels)` against
`Y (pixel)`, and the third row is the control that says the difference is the pluralisation
table and not the two getters: `mm` is not in it, so the two agree.

## 4. Calibrating the image turns the graph upside down

`:171-176` is the whole of it:

    for (int j=0; j<yArray.length; j++) {
        if (cal.scaled())
            yArray[j] = (float)cal.getY(yArray[j], height);
        else
            yArray[j] = height - 1 - yArray[j];
    }

The `else` arm flips: a pixel row near the top of the image becomes a large y. The `if` arm
**does not**. `Calibration.getY(double,int)` (`Calibration.java:217-226`) flips only when
`invertY` is set or when `Analyzer.getMeasurements()&INVERT_Y` is non-zero, and ij1's default
measurement word is 19 — `AREA+MEAN+MIN_MAX`, recorded as `analyzer.measurements` in the env
table — which does not contain that bit. So the else branch of *that* method runs and the
answer is `(y-yOrigin)*pixelHeight`, the pixel row scaled and not reflected.

The `cal` and `single` specimens are the same shape of line and the reference records them
running in opposite directions:

| | first plotted y | last plotted y |
| --- | --- | --- |
| `single`, uncalibrated, line from row 3 to row 22 | 25.5 | 6.5 |
| `cal`, `pixelHeight=0.5`, line from row 6 to row 31 | 3.25 | 15.75 |

**One `Image ▸ Properties...` away from each other, and the plot is mirrored.** It is not a
rounding difference or a units difference: the curve descends in one and ascends in the other.
Transcribed rather than corrected (ADR 0005), and named here so that nobody fixes it — and
because the switch that reconciles the two arms is *Set Measurements ▸ Invert Y Coordinates*,
a preference in a dialog this row does not open and has no field for.

## 5. The plot is never called `Line Graph`

`WindowManager.getUniqueName` (`WindowManager.java:376-380`) starts its loop at `i=1` and
returns the first name that is not a duplicate, so the bare name is not a candidate. On an
empty desktop the answer is `Line Graph-1`, and it is `Line Graph-1` on the next click too,
because a batch-mode plot never becomes a window for the following call to collide with. All
nineteen plotted specimens carry the same title and `unique.name` in the env table is the
independent reading of it.

`command-effects.tsv:368` agrees from the other side: the driven cell reads
`titles=…|Line Graph-1` after a click on a Fiji with two images open, which is the same `-1`
arrived at a different way.

## 6. The score is not a distance, and the two terms pull different ways

`:102-109` is how a run of foreground pixels is matched to a curve:

    double distance = Math.abs(yExtrapolated - yValue);
    double tolerance = yValuesHi.get(j) - yValuesLo.get(j) + 1;
    distance = Math.sqrt(distance*distance + tolerance*tolerance) - tolerance;
    ...
    if (overlap >= -1) distance *= 0.2;

`tolerance` is the run's own height plus one. For a one-pixel run the score is `sqrt(d²+1)-1`;
for the seven-pixel run of the `band` specimen it is `sqrt(d²+49)-7`, which is **0.07** at
`d=1` where the thin one is 0.41, and 1.06 at `d=4` where the thin one is 3.12. A
thick run forgives a far extrapolation and a thin one does not, which is what ij1's own comment
— *"better score if in or near (yLo-yHi) range"* — means arithmetically. `:109` then divides by
five again when the run overlaps the curve's previous range, on a score that is already small.

### 6a. Which is why `MAX_Y_JUMP` took a specimen built for it

`:111` is `distance < minDistance && (distance <= MAX_Y_JUMP || overlap > -1)`, and the right
disjunct is true for any curve that is 8-connected from one column to the next — which is every
continuous line. **The first eighteen specimens moved 0 cells when `MAX_Y_JUMP` was halved**:
a constant the class is named around, unobservable across a matrix that already held a
crossing, a fourteen-column gap and a seventeen-pixel jump. The seventeen-pixel jump is too
big — it fails both disjuncts at 10 and at 5 alike — and everything else is too connected.

`hop` was added for it — a flat line that steps eight pixels with no overlap, so its score is
6.2 and lands between the two values. Halving the constant now moves four cells and invents one
curve, and `hop` is the only specimen that sees it. **A constant is not graded by a matrix that
merely contains hard cases; it is graded by a case chosen to straddle it.**

## 7. What the reference is

Two row shapes, keyed by the `series` column:

* `*` — one summary row per specimen: `outcome`, `ncurves`, and the plot's `title`, `xlabel`
  and `ylabel`. Five cells.
* `x`, `y1`, `y2`, … — one row per array `:177` was handed, in the order it was handed them.
  `x` is the shared, truncated x array (`:165-167`) and `yN` is a curve, labelled by ij1 at
  `:177` so that `y1` has the most points. Five cells: `n`, `nans`, `first`, `last`, `md5`.

**Values are graded as raw IEEE-754 bits**, eight hex digits, and `md5` is over every element
as big-endian four-byte floats. `Float.toString` and `numpy.float32.__repr__` are two
shortest-representation algorithms over the same 32 bits; they agree on these specimens and
there is no reason to bet a reference on that, so a disagreement here is about the curve and
never about the printing.

**Nothing is gated**, which is the opposite of `avi-writer-rows.md`'s twenty-three gated calls
and of `z-axis-profile-rows.md`'s whole `profile` group. There is nothing here to excuse: the
row's only absence is below every number the reference records.

### 7a. The specimens

| name | what it is for |
| --- | --- |
| `single` | one curve, the base case, and the uncalibrated y flip |
| `cross` | two lines that occlude each other for four columns — the extrapolator's reason to exist, and `y2`'s four NaNs are the occlusion |
| `parallel` | two curves that never meet, so the matching is unambiguous |
| `dashed` | three-column gaps: the NaN fill, and a gap inside `MAX_EXTRAPOLATE` |
| `bigap` | a fourteen-column gap, outside it, so a second curve is born |
| `jump` | a seventeen-pixel step: neither disjunct of `:111` holds and the curve ends |
| `hop` | an eight-pixel step with no overlap — §6a, the only specimen `MAX_Y_JUMP` decides |
| `band` | a seven-pixel-thick line: the `tolerance` term, and the midpoint |
| `edge` | a line that runs off the bottom — `:78-79`'s unmatched `yValuesLo`, and `:166`'s truncation of the x array to 32 of 40 |
| `noise` | a curve plus four isolated dots, which reach `:121`'s fallback |
| `empty` | no foreground at all: `:144-145` returns, and no plot is named |
| `short16` | `ShortProcessor.getMin/getMax` scan, so the midpoint is the data's |
| `float32` | `FloatProcessor`, and a negative ink value |
| `rgb` | `getPixelValue` is the brightness — `0x102030` is 32, and the threshold is 127.5 |
| `invlut` | an inverting `IndexColorModel`: `:48-49` swaps which end of the range is foreground |
| `thresh` | `ip.setThreshold(100,200)`, so `:46`'s guard is false and two inks are separated |
| `roi` | a 30×25 selection in a 60×40 image: the bounds bound the walk and `height` stays 40 |
| `cal` | `pixelWidth=0.25`, `pixelHeight=0.5`, `micron` — §4 and §3 |
| `caldense` | `0.1`, `0.3`, `mm` — a unit the pluralisation table does not hold |
| `calfun` | a `STRAIGHT_LINE` density function, so `getPixelValue` and `:47`'s midpoint are both calibrated |

### 7b. And the specimens are mirrored, not shared

Both sides build from a drawing recipe — `[x0, y0, x1, y1, thick, value]` strokes painted
column by column with `floor(t + 0.5)` — so they have to agree about integer arithmetic and
about nothing else. A stroke landing one row down on one side would read as a disagreement
about curve tracing, so the oracle digests each processor's own pixel array into
`pixels.<name>` and `--compare` diffs it against the numpy array's digest before it grades a
single cell. All twenty agree, and `test_both_sides_built_the_same_pixels` is the assertion.

## 8. The mutation pass, and the two mutants that survive

`tests/test_line_graph_analyzer.py::MUTANTS_WORTH`. Each figure is read off the shipped
comparison and not off a probe — #195's rule, and #338's restatement of it.

| mutant | cells moved, of 315 | curves invented |
| --- | --- | --- |
| the extrapolator's one-point slope left NaN | 96 | 238 |
| every extrapolation refused | 96 | 238 |
| missing columns appended rather than filled with NaN | 35 | 2 |
| curves ranked descending | 34 | 2 |
| pixel values read raw | 18 | 0 |
| the extrapolation window halved | 8 | 1 |
| the threshold taken before the inverted LUT | 4 | 1 |
| the y jump halved | 4 | 1 |
| float values kept at double width | **0** | 0 |
| `Math.min` replaced by Python's | **0** | 0 |

**The two largest are the same pair of numbers because they are the same failure**, reached
from opposite ends. A curve that cannot be extrapolated is never offered a continuation, so
`:116`'s test fails on every column and `:133` starts a fresh curve for every run of every
column — 238 curves ij1 did not draw. Dropping `:257`'s `slope=0` gets there differently: it
makes the **first** extrapolation of every curve NaN, and a curve that is never continued never
gets a second point to regress over. One statement of four words is the difference between a
tracer and a column counter.

**`Math.min` replaced by Python's moves nothing, and that is a reachability finding.** `:107`
is handed a NaN whenever `:118` has already blanked the run — but the score built on that run
is NaN too, so all three of `:111`'s tests fail whatever `overlap` says. The statement is
transcribed faithfully and no specimen can grade it; `test_math_min_propagates_nan…` checks it
instead, and it found something the naive spelling hides: Python's `min` agrees with Java on
**one argument order and not the other** (`min(nan, 3.0)` is `nan`, `min(3.0, nan)` is `3.0`).
A port that had written `min` and then swapped two subtractions would have changed an answer
without touching an operator.

**`float values kept at double width` moves nothing because of the reference's encoding**, not
because the cast is idle. The table records `Float.floatToIntBits` and an md5 over big-endian
`float32`, so the survey narrows on the way out whatever the module did on the way in. The only
route by which the cast could show is a *tracing decision* changed by a rounding —
`extrapolated`'s return feeds `:102`'s distance — and none of these twenty specimens has
arithmetic inexact enough at float32 to cross one of `:111`'s comparisons. Left in the table
rather than removed from it, with the reading that explains it.

## 9. Three statements that needed reading rather than transcribing

**`:212`'s guard is reachable only through a `continue`.**

    for (int i=0, ix=x-1; ix>=0; ix--) {
        if (ix >= arr.size()) continue;
        double y = arr.get(ix);
        if (Double.isNaN(y) && ix < x-MAX_EXTRAPOLATE && i==0) return Float.NaN;
        if (ix < x-MAX_EXTRAPOLATE) break;

`i` counts points already fed to the extrapolator, so `i==0` means none has been — but the
`break` on the very next line fires for the same `ix` condition. The only way to arrive at the
guard with `ix` already below the bound is to have skipped that `break` for every index in
between, which `ix >= arr.size()` does, for a curve that stopped short. So the guard fires for
*a curve whose last ten columns are past the end of its own array* and refuses to regress over
what is older. The `break` below would have answered NaN too, through `counter<=0`; what the
guard adds is the case where an older point exists.

**`Extrapolator.extrapolate` divides by zero on the first column of every curve.** With one
point the variance is exactly 0 and so is the covariance, so the slope is `0.0/0.0`, and
`:257`'s `Double.isNaN(slope) && Math.abs(x-firstX) <= 3` is written for precisely that. Java
answers NaN and Python raises `ZeroDivisionError`, so the port has a `_java_div`; and the `3`
is the only 3 in the class, names nothing, and is not `MAX_EXTRAPOLATE`. A curve seen once is
extrapolated flat for three columns and refused on the fourth.

**`run(ImageProcessor ip)` throws its argument away.** `setup` returns
`DOES_ALL|NO_CHANGES` — the framework negotiates a processor of any of five types — and the
body then re-reads the image through `imp.getProcessor()` at `:41` and never mentions `ip`
again. So the five type bits buy the row the right to be clicked and nothing else, and the
filter is a `PlugIn` wearing a `PlugInFilter`'s interface. `ij1/fractal_box_counter.py` is the
same shape with the opposite outcome: it reads `ip` on every line.

## 10. What is deliberately not here

* **A non-rectangular selection.** `:63` asks `roi.contains(x,y)` inside a loop `:59` already
  bounded by the roi's **bounds**, so for a rectangle the two say the same thing and for
  anything else the box is the loop and the shape is the filter. `ij1/roi.py`'s `contains` is
  `Roi.java:1525-1532`, the bounding box, and PyFiji has one `Roi` class carrying a `type`
  where ij1 has overrides on `OvalRoi`, `PolygonRoi` and `ShapeRoi`. The `roi` specimen is a
  rectangle and an oval one is a named absence rather than a measured cell — this is the first
  row where that override would decide a *pixel*.
* **`IJ.showProgress`.** There is no call to it anywhere in the class, which is unusual for a
  filter that visits every pixel of the image. Named rather than added, and
  `test_nothing_in_the_class_reports_progress` is what keeps the sentence true.
* **A `tools.py`.** `Tools.rank(double[])` and `ij.util.FloatArray` are both hosted at their
  one reader — the first as ten lines in `line_graph_analyzer.py`, the second as a Python
  `list` — which is `file_saver.py:117`'s rule and `folder_opener.rank`'s precedent for the
  same method's other overload.
* **`ij.gui.Plot` in `command_survey.MECHANISM_NAMES`.** §1's decision means this row does not
  refuse at the door, so it declares no mechanism and the queue's vocabulary does not grow.
  `fractal_box_counter.PLOT_ABSENT` already names the same class from inside a method for the
  same reason.
