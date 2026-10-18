# `Image ▸ Stacks ▸ Plot Z-axis Profile` — one row, and the thing that stops it is a table it throws away

[#409](https://github.com/aseeber/PyFiji/issues/409). One row, `ij.plugin.ZAxisProfiler`, 271
lines. The ticket was taken because `tests/test_zproject.py` had picked this row as its
`NotBuilt` specimen *on purpose*, on the reading that `ij.gui.Plot` — 4,440 lines constructed at
`:105` — put it further from arriving than any other row in the submenu. Reading the class found
two absences above the plot and the nearer one is three methods up.

Everything below is measured. `docs/wayfinder/z-axis-profile-reference.tsv` is ~~348~~ **384**
cells taken by driving ij1 under `jjs` with no Fiji running;
`tools/z_axis_profiler_survey.py --compare` diffs PyFiji against them cell by cell;
`tests/test_z_axis_profiler.py` runs the same diff plus five mutants and the width of the gate.

**THE ROW RUNS AS OF [#587](https://github.com/aseeber/PyFiji/issues/587)**, and §12 below is
that landing. The three absences §8 lists are down to one, the 26 cells this file's §2 called
*"what paying it would buy"* are ungated and agree, and the table has a fourth group — `cell`,
ADR 0014's two specimens driven through the whole click under `Interpreter.batchMode`.

## 1. The row stops on a `ResultsTable` it discards, not on the plot

`run:46` sets `isPlotMaker = true` before it asks for the plot. Both profile methods read that
field into one local:

    showResults = !isPlotMaker && measurements!=0 && measurements!=LIMIT      :180, :224

so **`showResults` is false on every click this row can receive.** The `ResultsTable` built at
`:177`/`:221` is a local, `rt.show("Results")` at `:205`/`:256` is behind that false flag, and
nothing outside the method ever holds a reference to it. Its entire product is thrown away.

And it is still what stops the row, because `:252` is unconditional:

    stats = ImageStatistics.getStatistics(ip, measurements, cal);     :251
    analyzer.saveResults(stats, roi);                                 :252
    values[i-1] = (float)stats.mean;                                  :253

`saveResults`' first statement is `if (rt.getColumnHeading(ResultsTable.LAST_HEADING)==null)
reset()` (`Analyzer.java:545-546`), `reset` is `rt.setDefaultHeadings()` (`:302-309`), and
`LAST_HEADING` is 37 (`ResultsTable.java:41`). **Every table PyFiji can build has fewer than 38
columns**, so `getColumnHeading(37)` is `None` on the first call and the branch is not an edge
case — it is the only branch. `ij1/results_table.py:646-666` is where that was already written
down, by [#327](https://github.com/aseeber/PyFiji/issues/327), for a different caller.

So the row refuses on slice 1, **one statement after the statistics this port computes and one
statement before the mean the row exists to plot.**

The mechanism queue gains a row from a submenu nobody would file under *measurement*, and the
ranking was wrong until it did: `ResultsTable.setDefaultHeadings` goes from one label to two.
`tests/test_command_registry.py`'s queue pin moves 125 → 126.

### 1a. Why the sentence names the write and not `Analyzer`

[#290](https://github.com/aseeber/PyFiji/issues/290)'s rule: a row is filed under **what it
waits on**, and *the class the method lives in* is not that when PyFiji builds a great deal of
the class. `ij1/analyzer.py` is 780 lines — every static, three of the four constructors,
`reset_counter`, `increment_counter`, `summarize`. What is absent is one line of
`ij.measure.ResultsTable`.

The sentence cites **both** files, `ZAxisProfiler.java:252` and `Analyzer.java:545-546`, because
the distance between them is the ruling. One citing only the caller would have filed the row
under `Analyzer`; one citing only the callee would have lost that the row reaches it once per
slice with the table discarded.

## 2. Paying it would buy twenty-six of the twenty-eight measured profiles, bit for bit

The mechanism queue's promise is *green the day it lands*, and `ij1/profiler.py` is the file
that recorded that promise being **false** for a row: `Edit ▸ Options ▸ Plots...` names
`GenericDialog.addCheckboxGroup`, and sixteen `gd.` calls above it build a dialog
`generic_dialog.arrange_grid` cannot lay out under any measurer. So a row filing under a
mechanism owes the other reading too.

Here it is the good one.
`tests/test_z_axis_profiler.py::test_the_gate_is_one_statement_wide_on_twenty_six_of_the_twenty_eight_cases`
runs `getZAxisProfile`'s loop with its fifth statement left out — the shape decision, the stack
index, the roi rectangle and mask, and `image_statistics.get_statistics`, all of them
`ij1/z_axis_profiler.py`'s own code path — and compares the result against the oracle's
`y.bits`, which are raw `Float.floatToRawIntBits` and not a tolerance.

**26 of 28 come out exactly ij1's.** The two that do not are the row's other two absences:

| case | what it waits on instead | where |
| --- | --- | --- |
| `z8` with a line selection | `ij.gui.ProfilePlot` | `:265`, one statement earlier |
| `z8` with a density calibration | `ij.measure.Calibration`'s cTable | `:251`, one statement earlier |

Three absences on one row, in the order a click meets them. `--compare` reports them as three
gate reasons over 112 cells — 104, 4 and 4 — rather than as one `gated` total, which is what a
counter keyed on the sentence buys.

That function lives in the **test** and not in `src/`, deliberately. `ij1/z_axis_profiler.py`
raises where ij1 calls `saveResults`, because that is where the click stops and a transcription
that stepped over the statement would be claiming an arm the port does not have. What a test may
do is run the other four statements and ask how much of the answer they already are — which is
the difference between *"the row refuses"* and *"the row refuses on bookkeeping it throws
away"*, and only the second is a finding.

## 3. The calibration guard was wider than its absence, and this row is the first caller that could tell

`image_statistics.ImageStatistics._setup` read

    if cal is not None:
        _refuse("calibration")

— every statistics call handed a `Calibration` at all. ij1's four constructors do not branch on
the object:

    float[] cTable = cal!=null?cal.getCTable():null;      ByteStatistics.java:33
    if (cTable!=null) getCalibratedStatistics(...);       :34-35
    else              getRawStatistics(...);              :36-37

and `makeCTable` (`Calibration.java:362-385`) returns **null** for every uncalibrated image, for
every image whose function is `NONE`, and for every 24- or 32-bit one whatever its function. So
the object being non-null decides nothing. The absence is *density* calibration — the table and
the `getCalibratedStatistics`/`getCalibratedMinAndMax` pair that indexes it.

**Nothing in this tree had asked.** Every earlier caller passes `None` for `cal`
(`contrast_enhancer.py:455`, `:461`, `:823`, `fft.py:585`, `:685`, `montage_maker.py:210`),
because ij1 passes `null` at each of those sites too. `ZAxisProfiler.java:200`/`:251` is the
first caller in the port that hands over a real calibration, and it hands over one whose table
is null — so a refusal that had never been reached became the whole row.

The guard is `cal.c_table() is not None` now, and `setup:173-184`'s four statements that were
missing underneath it are there: `pw`/`ph` off the calibration, and `roiX`/`roiY`/`roiWidth`/
`roiHeight` scaled by them. Seven of the reference's eight calibration recipes hand the
statistics a real `Calibration` and are answered; the eighth is `dense`, and it is the only one
that refuses.

This is `channel_splitter.split`'s relation from [#374](https://github.com/aseeber/PyFiji/issues/374)
a second time on a different axis: there the guard stood above an absent **call**, here above an
absent **table**. `tools/port_barrier.py`'s three pins do not move on its account, for the reason
that entry gives — a refusal that was too wide is authored in exactly as many places after it is
narrowed as before.

## 4. `origin` starts at −1, so a one-based axis is the default and a calibrated one is the exception

`getPlot:73` is `double origin = -1` and `:96` is `x[i] = (i-origin)*calFactor`. So an
uncalibrated stack's x axis is `1, 2, 3 …` — the slice numbers — and a calibrated z axis is
`(i - cal.zOrigin) * cal.pixelDepth`, which starts wherever the origin puts it. The two are not
the same series scaled: the unscaled one is *shifted* and the scaled one is not. Only a non-zero
spacing moves `origin`, at `:81` and `:90`.

Deleting the `-1` moves **16** of the 224 `plot` cells.

## 5. Two words over three images, and `:74` overwrites the ternary on every scaled one

`:70` opens with

    xAxisLabel = showingDialog && choice.equals("time") ? "Frame" : "Slice";

and `:74`'s `if (cal.scaled())` then overwrites it — and *both* of its arms overwrite it again
with `"Slice"` or `"Frame"` when the spacing they need is zero (`:82`, `:91`). So the label says
`Slice` for an uncalibrated stack, for a calibrated one whose `pixelDepth` is 0, and — as
`Frame` — for a frame profile of a calibrated image with no frame interval. Three different
images, two words, and the reference drives all of them (`raw`, `zdep0`, `fr0`).

The `:70` ternary survives on exactly **one** case of the twenty-eight: `hyper`
**uncalibrated**, answered *time*. `:74` is false there, so nothing overwrites it. One corner of
four, and the table has it because that case was written for the *size* it changes rather than
for the label.

## 6. A `(float)` cast in the middle of a `double` expression, three times

`:76` and `:85` are `calFactor = (float) cal.frameInterval` / `(float) cal.pixelDepth` assigned
into a `double`, and `:96` narrows the product again. So the series is built from the float32
*neighbour* of the spacing and not from the spacing.

At a round number the two roundings agree on every element and the cast is invisible — which is
why the reference's `depth` recipe is `1.3` and its `frame` recipe is `0.3` rather than `2.0`
and `0.1`. Deleting the narrowings moves **6** cells; at `0.1` and `2.0` it moved **0**, and the
first draft of this table could not see the decision at all.

## 7. One conjunct of `:215` is dead, and it is dead by the caller's fork

`getZAxisProfile:215` is `timeProfile = slices==1 && frames>1`. Deleting `slices==1` moves
nothing, and that is not a hole in the table.

In 1.54p `isHyperStack()` is `getNDimensions()>3` (`ImagePlus.java:1296-1297`) over a count that
adds one for each of `nChannels`, `nSlices`, `nFrames` above 1. So **an image with two axes
above one is a hyperstack**, and `getPlot:62-63` sends it to `getHyperstackProfile` instead.
Anything reaching `getZAxisProfile` with `frames>1` therefore has `slices==1` already. The
conjunct is implied by the fork above it.

Transcribed anyway, because ij1 writes it; the mutant is the measurement that it changes no
cell, and `ImagePlus.java:1296-1297` is the reason it cannot.

## 8. What this row waits on, and there are ~~three~~ **one**

    :251   ij.measure.Calibration's cTable    a density calibration only    image_statistics
    :252   ~~ResultsTable.setDefaultHeadings~~  built by #508
    :265   ij.gui.Line.getPixels              a line selection only         profile_plot's
    :105   ~~ij.gui.Plot~~                      built by #570, #579 and #587

`MENU_GAPS` carries only the second. `tests/test_command_registry.py`'s
`test_the_patterns_are_disjoint_over_every_live_refusal` requires *exactly one* entry of
`command_survey.MECHANISM_NAMES` to match each live sentence, so a row door naming two
mechanisms is red whichever one `mechanism_named` picks — #324 and #325 both put the second
absence in a module header for this reason, and `ij1/z_axis_profiler.py`'s header has these.

The sentence also had to avoid the *other* results-table name. `a displayed ResultsTable`
(`displayed ResultsTable|system ResultsTable`, #290) was **earlier** in the tuple than
`ResultsTable.setDefaultHeadings` (#327), and `mechanism_named` is first-match-wins, so a
sentence carrying either of the first name's two phrases would have been filed under the window
rather than under the write. `tests/test_z_axis_profiler.py` asserts the sentence matches
exactly one.

**That hazard is gone and the assertion is worth more than it was.**
[#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show` and retired the
earlier entry, so nothing now precedes `ResultsTable.setDefaultHeadings` that could swallow this
sentence — and the ordering constraint this paragraph was written to record is discharged rather
than satisfied. The assertion stays because the disjointness rule is not about one pair: the
tuple gained four names on the same commit, and a sentence that matched exactly one yesterday
is not a sentence that matches exactly one today.

No name is added to `MECHANISM_NAMES`. `ij.gui.Plot` is named in prose, which is `ij1/fft.py`'s
arrangement for the same reason: a mechanism nothing declares is one the ranking cannot see, and
a name with no live refusal is dead vocabulary `test_no_declared_mechanism_is_dead_vocabulary`
would reject.

**#508 then declared `ij.gui.Plot` and #587 retired it**, so the name spent three tickets in
that tuple and the whole of its life there had this row as a member. The rule above is what
ended it: with the row running, nothing declares the name, and an entry nothing declares is the
dead vocabulary this paragraph was written to avoid creating.

## 9. Two statements that would have put a window on this desktop

`run:51` is `plot.show()`, and `ij.gui.PlotWindow` is an `ImageWindow` subclass — a real
`java.awt.Frame` — with **no macro arm**. `ImagePlus.show()` has one (`:1123-1131`'s
`setTempCurrentImage` under `IJ.macroRunning()`), which is what every earlier oracle in this
tree reaches for, and a `Plot` does not. So `run` is not driven at all: the oracle's door is
`getPlot()`, which is public and returns the object without showing it, and the `stackSize<2`
guard at `:42-45` is asserted in the suite instead of measured.

`getHyperstackProfile:161`'s `GenericDialog` is the other. Its guard is `options==null &&
slices>1 && frames>1 && (!isPlotMaker || firstTime)`, which is exactly a click, so **every
four-dimensional hyperstack asks**. The thread is renamed `Run$_zaxis` and `Macro.setOptions` is
set, which sends `showDialog()` to `dispose(); return;` (`GenericDialog.java:1509-1512`) and no
peer is ever realised — `tools/montage_reference.js:102`'s precondition, and here the difference
between a measured arm and a hung oracle.

`docs/wayfinder/fiji-locks.md` §3's `neither` count moves 50 → 51, a twenty-second consecutive
one.

**[#587](https://github.com/aseeber/PyFiji/issues/587) added the `cell` group and `run` *is*
driven now — and the file stays in `neither`.** `Interpreter.batchMode = true` sends
`Plot.show:1641` to `setTempCurrentImage` instead of `new PlotWindow`, so the third statement
constructs nothing. The reading above is unchanged about `PlotWindow` having no macro arm of
its own; what it did not say is that `Plot.show` has a **batch** arm one line higher, which is
a different door and the one `tools/plot_reference.js` had already walked through.

## 10. `prefs.loaded` decides an option word here

Every `neither` oracle records `prefs.loaded` and most read it as hygiene. On this row it
decides every cell of the `profile` group: `Analyzer.getMeasurements()` is
`Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)` (`Analyzer.java:40`, `:212`), and
`getZAxisProfile:223` hands that word to every `ImageStatistics` call on the path. A JVM that
had loaded this machine's `IJ_Prefs.txt` would have measured the team's *Set Measurements*
dialog.

`analyzer.measurements` is in the env table at **19**, which is `AREA+MEAN+MIN_MAX` said out
loud — the value the `prefs.loaded=false` cell claims, written down so the claim is usable.
#374's entry in `fiji-locks.md` needed that cell for two toolbar colours in a pixel digest and
#368's needed `prefs.written` for a key its row writes; this is the third reading of the same
cell and the first where the thing at stake is a *word of flags*.

## 11. Verification

    .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --write-synth
    .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --measure
    .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --compare
    .venv/Scripts/python.exe -m pytest tests/test_z_axis_profiler.py tests/test_zproject.py
    .venv/Scripts/python.exe .claude/ralph/destination_check.py 409

`--compare` ~~is~~ **was, at #409**

    348 reference cells over 28 cases: 236 compared, 236 agree, 0 disagree, 112 gated
        gated on ResultsTable.setDefaultHeadings: 104 cell(s)
        gated on ij.gui.ProfilePlot: 4 cell(s)
        gated on ij.measure.Calibration's cTable: 4 cell(s)
        plot        224 cells, 0 disagree
        profile     112 cells, 0 disagree, 112 gated
        statics      12 cells, 0 disagree

and **is**, at #587

    384 reference cells over 32 cases: 376 compared, 376 agree, 0 disagree, 8 gated
        gated on ij.gui.ProfilePlot: 4 cell(s)
        gated on ij.measure.Calibration's cTable: 4 cell(s)
        cell         36 cells, 0 disagree
        plot        224 cells, 0 disagree
        profile     112 cells, 0 disagree, 8 gated
        statics      12 cells, 0 disagree

## 12. #587: the row runs, and what the last word of a style string cost

`ZAxisProfiler.java:108` is `plot.setStyle(0, "black, gray, 1, connected")`, guarded by
`:106-107`'s `x.length<=60`. Both committed specimens are inside it — 17 slices and 16 — so
every click this port can receive takes that arm.

**What the four words do, one at a time.** `setPlotObjectStyle:1419-1437` splits on commas
and reads them positionally: `black` is `Colors.decode(items[0], plotObject.color)`, `gray`
is `Colors.decode(items[1], null)`, `1` is `Float.parseFloat(items[2])`, and `connected`
goes to `toShape:790-823`, whose chain tests `"connected"` *above* `"circle"` so that the
answer is `CONNECTED_CIRCLES` and not `CIRCLE`. The second item is the one easiest to lose:
`PlotObject.hasFilledMarker:4348` has `color2 != null` as a **term**, so dropping `gray`
would draw the same seventeen markers hollow with a black line through them.

`nItems` at `:1421` is computed, decremented inside the `hidden` test, and then never read.
A reader who assumes it guards the three accesses below would be wrong about what a one-item
string does: `items[1]` on `"red"` throws out of a public method, and `"red,"` does not,
because `split` keeps the empty field. The colour pair is mandatory; the width and the shape
are optional.

**`CONNECTED_CIRCLES` is the one shape that is a marker *and* a curve**, so
`drawPlotObject:3047-3074` makes three passes over the same points where a line plot makes
one — fill in `color2`, polyline in `color2` (`:3059-3060` falls back to **black**, not to
`color`), outlines in `color`. The order is what keeps a filled marker from covering its own
connecting line.

What those passes actually reach is small. `getMarkerSize:4354-4361` answers **5** for any
line width of 1 or less, `sc(5) < 5.01` selects `drawShape`'s `default:` label — ij1's own
*"5x5 oval approximated by 5x5 square without corners"*, four `drawLine` calls — and
`fillShape`'s `r = sc(size/2)-1` is **1**, so `rsquare` is 4 and every offset in the box
passes: a 3x3 block of `drawDot`. About fifteen statements out of the ~230 #579 priced the
row at. `docs/wayfinder/plot-rows.md` §7 has the three-way comparison.

`fillShape`'s pixel-at-a-time loop is not naivety. ij1's own comment says *"ip.fill,
ip.fillOval etc. can't be used here: they do not care about the clip rectangle"* — so this
is the only fill in `ImageProcessor` that respects `setClipRect`, which is why
`image_processor.draw_dot` grew a `clip` argument on this landing and why `drawDot`'s own
two arms (`:1374`) matter: the rectangle decides which of two rasterisers draws the circle
as well as where it is cut.

### What the landing measured

`command-effects.tsv:189`'s `img.px` is reproduced on both specimens — `09358e6e` and
`108fdcd0` — along with the size, the bit depth, the title, both calibration scales and the
one property. That digest came off a running Fiji long before any of these classes existed
here. Beside it, the reference's new `cell` group is ij1 under `jjs` driving
`new ZAxisProfiler().run("")` under `Interpreter.batchMode` at both values of
`PlotWindow.noTicks`, so the shipped-default control is ij1's answer rather than this port's
opinion of its own output. The two instruments hash the same pixels differently — SHA-256
over the raw `int[]` in `command_effects.js:685-694`, MD5 over the same bytes in
`z_axis_profiler_reference.js` — so neither is derived from the other.

**`IJ.run` is not the door, and that is the one place this `cell` group parts company with
`tools/plot_reference.js`'s.** `IJ.run` goes through `Menus.getCommands()`, which loads this
machine's whole `IJ_Prefs.txt` — 196 keys, measured, the team's *Set Measurements* word among
them. §10 is the reason that matters on this row. The drive is the plugin's own `run("")`
and `prefs.keysAfter` stays 0.

**The 26 cells that ungated were a prediction.** `firstTime.after` was recorded for 26 cases
by #409's drive, gated on `ij.gui.Plot` ever since, and every one of them agreed on the
first comparison after the landing. It is one boolean per case, but a boolean that is true
only if `getPlot` reached `:141` — the cheapest possible assertion that a method finished,
and the only one that was already in the table.

### What is still absent

`getLineStatistics:262-269` for a *line*, *polyline* or *freehand* selection, which `:231`'s
`roi.isLine()` routes to and which reaches `ProfilePlot`'s line arms through
`ij.gui.Line.getPixels`. So `ij1/z_axis_profiler.py` has a `MENU_ROWS` entry with a reachable
`NotTranscribed` under it, which is #141's rule exactly. The density calibration's cTable
guard at `:251` is the other, and it is `image_statistics`'.

`ij.gui.Plot`'s other seven marker shapes, its bar charts, filled curves, error bars and
`drawOval` arm are named in `plot.NOT_TRANSCRIBED` and raise by number.
