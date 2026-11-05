# `Analyze ▸ Analyze Particles...` — the scan runs, and the term that decides its cell is not in the column

[#564](https://github.com/aseeber/PyFiji/issues/564). No Fiji was launched, no lock was
taken, **no `jjs` was run and no reference was taken** — §7 is what that costs and why it
was not a choice. Every figure below comes off `docs/wayfinder/command-effects.tsv`,
`docs/wayfinder/ij-prefs-fixture.txt`, the pinned 1.54p tree under `build/ij1src/`, or a
drive of PyFiji recorded in `tests/test_particle_analyzer.py`.

The module is `src/pyfiji/ij1/particle_analyzer.py` (1244 lines of Java); the two it
finished on the way are `ij1/flood_filler.py` and `ij1/image_statistics.py`.

| | before | after |
| --- | --- | --- |
| `Analyze Particles...` | `an unbuilt arm` (#502) | **runs** |
| its mechanism entry | none — not in `MECHANISM_NAMES` since #502 | none |
| options this class offers | 9 checkboxes + 8 `Show:` values, none served | **4** checkboxes served (*Exclude on edges*, *Clear results*, *Include holes*, *Record starts*) and `Show: Nothing`; **10 named arms** for the rest |
| purpose-built references taken | — | **0**, and §7 says what that costs |

---

## 0. The ruling, in one paragraph

The row runs on the arm its cell was measured on, and the whole analysis behind it is
transcribed: `setThresholdLevels`, `eraseOutsideRoi`, the scan loop, `ij.gui.Wand` through
`analyzeParticle`, `ij.process.PolygonFiller`, `ij.process.FloodFiller.particleAnalyzerFill`,
the size filter and `ij.plugin.filter.Analyzer.saveResults` into a `ResultsTable`. What is
left is **ten arms, one per option**, every one of them inside a row that runs and none of
them a `command_survey.MECHANISM_NAMES` name. The cell is reproduced on both specimens.

---

## 1. The committed cell is nearly silent because of a **window**, and the window is not in the column

`command-effects.tsv:348` is `OK` on both specimens, 11 ms and 12 ms, and the whole
observable is `img.roi=0:32,32,16,16>none`. Two statements explain the term that moves —
`analyze:650`'s unconditional `imp.deleteRoi()` and `run:282`'s `slice==getStackSize()`
guard, which is false on slice 1 of a 17- and a 16-slice stack — and that reading is #301's
and is unchanged.

**What #301 could not see, because the row refused above it, is why `rt` does *not* move.**
`analyze:566-577`:

    if (rt==null) {
        Frame table = WindowManager.getFrame("Results");
        if (!showResults && table!=null) {
            rt = new ResultsTable();
            if (resetCounter && table instanceof TextWindow) { ... }
        } else
            rt = Analyzer.getResultsTable();
    }

With *Display results* clear **and a Results window open**, every measurement goes into a
`ResultsTable` nobody can see and the displayed accumulator is untouched. With no such
window, the same run measures into `Analyzer.getResultsTable()` — and `Analyzer.saveResults`
then *resets* that table, because its `:545-546` wipes any table that does not already carry
the default headings. So the two arms differ by far more than a row count: one leaves the
reference's two-row `X`/`Y` table alone and the other replaces it with one row.

The reference's precondition opens that window (`tools/command_effects.js:2238`,
`rt.show("Results")`, which is the `rt=2` term of the `pre` column), so the measured arm is
the first. **This is the sharpest thing the ticket found**, because of what it does to a
test: PyFiji reproduces `img.roi=none` on *both* arms, and a suite that staged the two-row
table without staging its window would have gone green while disagreeing with the reference
on a term `obs_a` does not carry at all. `IJ.getTextPanel`'s own seam
(`text_window.show_listener`, #493) is what the test installs, and
`tests/test_particle_analyzer.py::seed_results_window` is where.

Generalised: **a cell records what changed, so an arm selected by something that did not
change is invisible in it.** The `rt=2` in `pre_a` is the only trace, and it reads as a
quantity where it is in fact a *window*.

---

## 2. `ip.snapshot()` / `ip.reset()` is a working copy, and the cell is the oracle for that

`analyze:502` snapshots, the method fills the image outside the selection and then fills
every particle it measures with a colour outside the threshold, and `:652` puts every pixel
back. ADR 0007 gives PyFiji no processor to write through, so the whole of that is one numpy
copy taken at `:502` and dropped at `:652`; `run` returns `None`, `NO_CHANGES` is in the flag
word, and `PlugInFilterRunner._write_back` is never called.

The two are the same observable **because `reset()` restores everything the method wrote**,
and that is a claim with an oracle rather than an assurance: the cell carries no `img.px`
term on either specimen, and `tests/test_particle_analyzer.py` asserts the plane is
byte-identical after the drive.

**The scan reads the working copy and not the image**, exactly as ij1's does (`:585-587`
grabs the live `byte[]`, `:627` reads it). That is the algorithm and not an optimisation:
each particle's fill has to be visible to the pixels the loop has not reached yet, or every
particle is re-traced once per pixel of it.

---

## 3. Ten named arms, and three of them are ticked on this desktop

> **The table below is the set as [#638](https://github.com/aseeber/PyFiji/issues/638) left
> it, and the count has been ten twice for different reasons.** #564 wrote ten, #621 paid
> `composite` and left nine, and #638 paid *Show: Overlay* and split what was left of `show`
> in two — so ten again, with a different membership. The count is the number of **sentences**
> and not the number of unbuilt arms: `show` had been saying *seven output images and also a
> LUT file*, and only the first half is an output image.

`ParticleAnalyzer.NOT_TRANSCRIBED` has one entry per option that nothing here can serve:

| arm | what it wants | the door |
| --- | --- | --- |
| `show` | the five raster output images — the outlines `ImageStack`, the count-mask `ShortProcessor`, `makeCustomLut`, `drawOutline`'s raster arm with `ImageProcessor.drawString`, `drawEllipse`, `drawRoiFilledParticle` | *Outlines*, *Bare Outlines*, *Ellipses*, *Masks*, *Count Masks* |
| `glasbey` | one colour per particle out of the install's `Glasbey.lut`, which `getMaskColor:1080-1096` reads — declined for `roi.get_group_color`'s reason, not for a missing method ([#638](https://github.com/aseeber/PyFiji/issues/638)) | *Show: Overlay Masks* |
| `manager` | `ij.plugin.frame.RoiManager.add(ImagePlus,Roi,int)` | *Add to Manager* |
| `summary` | `ResultsTable.getColumn(int)` and `getDefaultHeading(int)`, then `updateSliceSummary`/`addMeans` | *Summarize* |
| `composite` | `ij.plugin.filter.ThresholdToSelection.convert` and the `ShapeRoi` ADR 0007 §6 leaves out | *Composite ROIs* |
| `circularity` | `ij.gui.PolygonRoi.getLength` | a *Circularity* other than `0.0-1.0` |
| `redirect` | `Analyzer.getRedirectImage` | *Set Measurements...*' `Redirect to:` |
| `rgb` | the `"Mask"`/`"OriginalImage"` properties only `ColorThresholder` writes | an RGB image |
| `display` | `ResultsTable.addResults`/`updateResults`, the `TextPanel` append | *Display results* |
| `insitu` | `IN_SITU_SHOW`, the macro-only `in_situ` keyword | a macro |
| `four` | `Wand.FOUR_CONNECTED`, the mode `ij1/wand.py` has no parameter for | a macro |

**None of the ten is a mechanism name**, and `tests/test_particle_analyzer.py` asserts that
by running `command_survey.mechanism_named` over all ten: a queue entry means a *label*
waiting on a mechanism, and no label waits on a checkbox. Six of the ten are driven
**through the row** rather than through `_refuse`, by the macro keyword that reaches them,
and the four that are not are listed beside the table in that file with the reason each one
needs more than a checkbox.

**Two of the ten are on the ticket's own *what it owes* list and are refused rather than
built**, which is worth stating rather than leaving to be noticed. The ticket asked for *the
size and circularity filters … and the summary*, and the qualifier it asked them under is
*the options the default and the reference use*: the reference's arm clears all nine boxes
and leaves the `Circularity` field at `0.0-1.0`, and this desktop's `ap.options` ticks
neither. So both fall under the same body's *leave options nothing reaches refused by name*,
and each refuses on a **named primitive** rather than on the method that would use it —
`PolygonRoi.getLength` for the filter, and `ResultsTable`'s two **indexed** doors for the
summary (`getColumn(int)` and `getDefaultHeading(int)`, which #508's sparse model left
closed because `Analyzer.saveResults` writes by slot and never reads one back).

**Three of the ten are ticked by this desktop's own preferences.**
`ij-prefs-fixture.txt:151` is `ap.options=264257` = `OVERLAY|ADD_TO_MANAGER|CLEAR_WORKSHEET|
SHOW_RESULTS`, so a user of this machine opens the dialog with *Display results*, *Clear
results*, *Overlay* and *Add to Manager* ticked — and three of those four are `display`,
`show` and `manager`. Said plainly: **on this desktop, a click that got past the layout and
pressed OK would refuse.** It cannot get past the layout (§5), and the arm the cell measures
clears all nine boxes, so neither the committed cell nor `classify_row` sees it — but the
honest statement of what this landing bought a *user* of this preference file is *the macro
arm and nothing else*.

---

## 4. Three statements that would each have been a defect, and none is about particles

**`measurements &= ~LIMIT` (`:565`)** is ij1's *"ignore 'Limit to Threshold'"*, and its
reason there is that every particle is inside the threshold by construction so the bit is a
no-op. Here it is load-bearing: `image_statistics.get_statistics` refuses `LIMIT` **by
name**, so without that statement a desktop with that box ticked would turn a running row
into a refusal. The fixture's `measurements=19` does not carry the bit, which is exactly what
makes the statement worth writing down rather than relying on.

**`Tools.split(s, " -")` is a delimiter *set*** (`Tools.java:98-110`, a `StringTokenizer`
that collapses runs), so neither of the two range fields can carry a negative number at all:
`-0.5-0.8` tokenises to `0.5`, `0.8`. That makes `showDialog:390`'s
`if (minCircularity<0.0)` **unreachable from the dialog**, and it is the same fact
`size_strings` is built around — a size bound that printed as `1.0E-4` would come back as two
bounds, which is why ij1 adds decimal places until the minus goes away.

**The five circularity repairs (`:390-394`) are not a clamp.** Two of the five *widen* the
filter: `1.5-1` and `1-1` both come back as `0.0-1.0`, on the reading that a range matching
only perfect circles was a mistake. A sort-and-clamp would reject every particle where ij1
accepts all of them. Driven case by case rather than described.

---

## 5. The row runs and its picture does not — the eleventh dialog

The 5×2 grid at `:360` spans both columns and needs more width than the label/field pairs
above it give them, so a **click** reaches `generic_dialog.arrange_grid`'s column-growth
raise: **240 px against 196** on ij1's own advances, 268 against 238 at seven pixels a
character, 44 against 42 under the zero-width measurer. All three are re-derived in
`tests/test_particle_analyzer.py` by reading the figures out of the raise's own message, so
the prose cannot drift from the layout.

#502 is the ruling that makes that compatible with *the row runs*: `GenericDialog.showDialog`
returns at `GenericDialog.java:1509-1512` before `pack()`, so the arm `:348` was measured on
lays nothing out. `generic_dialog.arrange_grid`'s own docstring is the list of dialogs that
reach the raise and this is its **eleventh**; `column-growth-rows.md` is #502's ruling, and
this row crosses from that document's §5 (*the three that stay*) to the list in §6's sense
while still reaching the raise, which none of its seven had done.

**The grid is handed ten slots and nine labels**, which is ij1's own `new String[10]` and not
a convenience: `addCheckboxGroup:656` breaks on the **column-major** index, so a 5×2 grid
handed nine entries stops on a different cell than one handed ten. The tenth is a spacer that
consumes a default value and adds no checkbox, so `getNextBoolean` still sees exactly nine.

---

## 6. `particleAnalyzerFill` is a **third** connectivity, and one statement is the whole of it

`ij1/flood_filler.py` had two fills and named the third absent, with a deferral that reads
well in hindsight: *"how a second processor and its bounds arrive is a question about
`ParticleAnalyzer`'s own transcription, and answering it before that ticket reads its
reference would be deciding an interface from the wrong end."* The answer, now that the
caller exists, is a 2-D `uint8` array and an `(x, y, w, h)` tuple — both of which fall out
of `polygon_filler.traced_polygon_mask`'s `(x, y, mask)` with no new type at all, because
ADR 0007 leaves `ParticleAnalyzer` no processor to hang either on.

What the method is, though, is not *the 4-connected fill with two outputs*. `:162` is

    boolean inScanLine = false;
    if (x1>0) x1--; if (x2<width-1) x2++;

— the span is **widened by one at each end before the rows above and below are scanned**,
which `fill` (`:49-62`) does not do. So a diagonal neighbour is reached: a pair of pixels
touching only at a corner comes out as **one** particle of two pixels, not as two of one.
That is the smallest input that tells `particleAnalyzerFill` from `fill`, it agrees with the
wand's 8-connected trace, and `tests/test_particle_analyzer.py` drives it. A transcription
that had delegated to `fill` would have split every diagonal particle in the tree.

`isFloat` arrived with it, and it is the field that module's own header said it had no reader
for — `inParticle` is the reader, and on this port it is read off the array's dtype rather
than off a processor's class.

---

## 7. No ij1 reference was taken, and it was not a choice

The ticket asks for the counts to be graded *"against particle counts and measurements taken
from ij1 under `jjs` on the same specimens"*. That instrument was unavailable: `jjs` lives in
the bundled JRE under `C:\Utility\Fiji.app`, which is outside the directories this session
may read, and no `java` is on its path at all. So the grading is three weaker things, and the
weakness is named rather than papered over:

1. **The committed cell**, driven on both specimens — a real reference, and the only one.
2. **A closure property**: with no size, circularity or edge filter, the measured `Area`
   column must sum to the number of in-threshold pixels the selection contains. It does, on
   both specimens and on a hand-built board. This would survive a wand and a filler that were
   wrong *together*.
3. **A board countable by eye** — a solid 3×3, a 5×5 with one hole punched out, a single
   pixel and a diagonal pair — which is where the options that change a count are graded.

The residual risk is a *shared* error across `Wand`, `PolygonFiller` and `FloodFiller`, and
it is **not uniform across the three**:

* `Wand` and `polygon_filler.traced_polygon_mask` are graded against ij1 already —
  `tests/test_find_maxima.py::test_the_wand_traces_a_real_boundary_and_not_a_bounding_box`
  counts the vertices of three traced particles (4, 208, 8) and the surviving pixels (993)
  against `find-maxima-reference.tsv`, which was taken under `jjs`;
* `FloodFiller.fill` is graded by `Process ▸ Binary ▸ Fill Holes`'s own cells;
* **`FloodFiller.particleAnalyzerFill` is graded by nothing of ij1's.** It is new here, its
  one call site is this class, and §6's finding — the span widening at `:162` — is a reading
  of the Java rather than a measurement of it. That is the single sharpest thing a
  `particle-reference.tsv` would settle.

`Analyzer.saveResults` is graded against `command-effects.tsv:347` in
`tests/test_analyzer.py`. **A later ticket with the desktop should take
`particle-reference.tsv`**: a sweep of `ParticleAnalyzer(options, measurements, rt, min, max)`
over the two specimens and the board above, which needs nothing but `jjs -cp ij-1.54p.jar`
and would settle `FloodFiller.particleAnalyzerFill`, the one above that is "graded by nothing
of ij1's", first.

---

## 8. What `Benchmark` reaches now, measured

`Plugins ▸ Utilities ▸ Benchmark` has carried the `IJ.setAutoThreshold` queue entry since
#324, and `threshold-adjuster-rows.md` §6 recorded that #555 built that mechanism and the
row did not move: it goes from `Benchmark.analyzeParticles:98` to `:101`, which is
`IJ.run(imp, "Analyze Particles...", "clear overlay composite")`.

Driving exactly that string through `executer.run_with_options` on a thresholded 16-bit image
stops at `ParticleAnalyzer.analyzeParticle:917`'s `ij.plugin.filter.ThresholdToSelection` —
`NOT_TRANSCRIBED["composite"]`. Three words, three bits
(`CLEAR_WORKSHEET|OVERLAY|COMPOSITE_ROIS`), and the first wall is the third of them.

**So the entry stays, for a third distinct reason, and the re-filing #555 priced has become
impossible rather than merely expensive.** That ticket's comment on the entry said the honest
successor was `ParticleAnalyzer.analyze` and that `mechanism_reach --check` refused it because
a command string is not an edge. `ParticleAnalyzer.analyze` no longer exists as an absence at
all; what is behind `Benchmark` now is an **arm inside a row that runs**, which no mechanism
entry may name. Building a mechanism in full can therefore make a queue entry *less*
re-pointable than leaving it alone, which is a shape `report_mechanism_queue` has no column
for.

### 8a. And the whole of §8 was about the wrong pass

[#638](https://github.com/aseeber/PyFiji/issues/638) built the `show` arm this string
reaches, and `"clear overlay composite"` now **completes**: four elements on the four-particle
board, cyan, measurable one by one. The row still refuses, and not here.

`Benchmark.run:45-46` calls `analyzeParticles` three times. The first call runs all
twenty-one of its statements. The second stops on `:97`'s `imp.paste()`, because `:99` and
`:101` are themselves `IJ.run(ImagePlus,String,String)` and that method clears
`macroRunning` in its own last three statements (`IJ.java:325-329`) — so the flag the
driver set is gone, `ImagePlus.paste:2970` forks the other way, and the row lands on
`Roi.startPaste`, which is where [#321](https://github.com/aseeber/PyFiji/issues/321) filed
it before #527 moved it off.

**Four tickets re-filed this row and every one of them read the first pass.** The queue's
entry goes back to `a floating paste selection` — the only name `MECHANISM_NAMES` has ever
taken back — and `IJ.setAutoThreshold` leaves it with no label. What is worth carrying out
of §8 is not its conclusion but its method: every one of those four re-filings was a
*reading* of the statement under the one that had just landed, and none of them re-drove
the row afterwards. The row is three lines of Python to drive at `size = 8` and takes
0.08 s.

**[#642](https://github.com/aseeber/PyFiji/issues/642) drove it, and the method above is why
there is now nothing left to re-file by reading.** That ticket built the floating paste,
re-drove `Benchmark.run` at `size = 8`, and found it completing every one of `:30`'s 62
operations and stopping at `:90`'s `rt.sort("Time")` — five statements further on than any
of the four re-filings had looked. `a floating paste selection` leaves `MECHANISM_NAMES` a
second time, this one because the mechanism is **built**, and the row's new name
(`ij.measure.ResultsTable.sort`) is the first it has carried that was produced by a drive
rather than by a reading: `counter == OPS == 62` is two independently derived numbers
agreeing, where every earlier filing was a reading of ij1's source.

---

## 9. Smaller things, each with its citation

* **The row writes a preference back.** `:425` is `staticOptions = options`, so the measured
  arm leaves the static at **0** where it found `264257`, and `savePreferences:1241` would
  put that in the file at quit. No committed cell carries it, because `command_effects.js`
  records no preference; `tests/test_particle_analyzer.py` asserts it and restores it, for
  `circular_roi_maker.save_radius`'s reason.
* **`Clear results` with the window open is the one arm of §1's fork with an observable of
  its own, and writing its test found two live defects.** `:570-573` runs `Clear Results`
  as a *command*, **closes the Results window**, and then throws the private table away and
  measures into the accumulator after all — so the arm the window selected is abandoned when
  the other box is ticked. Reaching it needs both conditions staged at once, which no other
  test here does, and the first draft of it was wrong twice: `:571` was spelled
  `IJ.run("Clear Results")` and `ij1/ij.py`'s `IJ` has no `run` (the port's `IJ.run(String)`
  is `executer.run`), and `:570`'s `instanceof TextWindow` was spelled as an `isinstance`
  against `ij1.text_window.TextWindow` — which is **False for the window the application
  opens**, because `ij1/` does not import `ui/` (ADR 0009) and the registry holds whatever
  `text_window.show_listener` built. `text_window.is_text_window` exists for exactly that and
  says so in its own docstring. The first is `scale_dialog.run:60`'s `NameError` one module
  over; the second is a reading of a *name* that a type test cannot make here at all.
* **A 1×N particle is measured over its whole box, and the missing `else` is correct.**
  `:884` sets the mask only for a box with both sides above 1, and `ip2.setRoi(r)` at `:890`
  drops any mask whose size differs from the new rectangle
  (`ImageProcessor.java:877-878`) — so the stale-mask reuse that rule exists to prevent is
  unreachable, because every mask ever set is at least 2×2.
* **`:634`'s `done` and `particleAnalyzerFill:140` are one pair of conditions read twice.**
  An 8-bit image with a 0-255 threshold is one particle covering everything; ij1 fills the
  whole plane rather than walking it, and suppresses every later seed for the rest of the
  scan.
* **The no-threshold arm guesses only for a binary image.** `:822`'s guard is
  `histogram[0]+histogram[255]!=pixelCount`; anything else is the error dialog and a
  cancelled run. With `Prefs.blackBackground` set — which it is here — the guess is `255-255`
  with a fill colour of 64 and `:842`'s Log line does **not** fire.
* **`ImageStatistics.xstart`/`ystart` are a channel and not a statistic.** No constructor
  fills them in ij1 either; `analyzeParticle:933` writes them and `saveResults:973-974` reads
  them, which is the whole of *Record starts* — the seed a macro's `doWand(x,y)` would need.
* **`setup:262`'s `imp.startTiming()` has no reader here.** `PlugInFilterRunner` takes its own
  clock (`:96`), so ij1's field would be a second one; named rather than stubbed, which is
  `benchmark.run`'s ruling on its `:40`.
