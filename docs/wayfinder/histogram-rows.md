# The row waits on one class twice, and the first time it is not a window

[#369](https://github.com/aseeber/PyFiji/issues/369) and
[#569](https://github.com/aseeber/PyFiji/issues/569), `Analyze ▸ Histogram`,
`ij.plugin.Histogram`. The code is `src/pyfiji/ij1/histogram.py`,
`ij1/histogram_plot.py`, `ij1/histogram_window.py` and `ui/histogram_window.py`; the
evidence is `docs/wayfinder/histogram-reference.tsv` (4,093 cells over 363 cases, built by
`tools/histogram_reference.js` under `jjs` with no Fiji running and diffed by
`tools/histogram_survey.py --compare`) and `docs/wayfinder/command-effects.tsv:356`, which a
**running** Fiji recorded months before either ticket; the assertions are
`tests/test_histogram.py`.

~~*"The row is a **`NeedsMechanism`** row on `ij.gui.HistogramWindow`"*~~ — **the row runs
as of #569**, which built `ij.gui.HistogramPlot`, the one `HistogramWindow` constructor it
uses, and the Qt window under it, over #563's measured glyph atlas. `ij.gui.HistogramWindow`
is still a live mechanism name: `Analyze ▸ Distribution...` takes a *different* constructor
and §10 is what that costs. Read the number of labels on that sentence off
`command_survey --pane mechanism` and never off a comment here.

The name was [#301](https://github.com/aseeber/PyFiji/issues/301)'s, created for
`Analyze ▸ Distribution...`, and its entry in `command_survey.MECHANISM_NAMES` predicted
this row in as many words: *"`Analyze > Histogram` (#369) is the second row on the same name
and is not #301's to build."*

---

## 1. The remembered bin count is parked on the absent class, by a class that could have kept it

`showDialog:85` is

```java
nBins = HistogramWindow.nBins;
```

and `:143` is `HistogramWindow.nBins = nBins`. **Those two lines are the only reader and the
only writer of that field in the whole 1.54p tree.** `grep -rn "HistogramWindow" ij/
--include=*.java` outside `HistogramWindow.java` itself answers thirteen lines, and exactly
two of them touch `nBins` — both here. `HistogramWindow.java:44` declares
`public static int nBins = 256` and its own 727 lines never read it: every other `nBins` in
that file is `stats.nBins`, a field of the statistics object the window is handed.

So the class PyFiji has ruled absent is holding this row's memory, and the class that wanted
the memory could have held it itself. `src/pyfiji/ij1/histogram.py`'s `_window_n_bins` is
that field, and it lives in the plugin's module rather than in an `ij1/histogram_window.py`
for a reason that is a measurement and not a convenience: **ij1's own coupling is exactly one
plugin class to one static**, so hosting it there reproduces the tree's reader set and writer
set to the line. `ij1/image_statistics.py:127` set the precedent from the other side, where
it lists `histYMax` among the fields it does not carry — *"Fields for `ij.gui.HistogramWindow`
and `ij.plugin.filter.ParticleAnalyzer`, neither of which PyFiji has"*.

### And the whole of it is behind `!IJ.isMacro()`

`:84` guards the read and `:141` guards the write, and `IJ.run` sets `macroRunning` for the
duration (`IJ.java:324-327`). So **a click moves the static and the identical options string
through `IJ.run` does not.** The `seed` group walks `mr=0` and `mr=1` over the same eight
option strings on all nine specimens — 144 cases — and `windowNBins` after `bins=64 ` is

| | `mr=0` (a click) | `mr=1` (through `IJ.run`) |
| --- | --: | --: |
| `HistogramWindow.nBins` | 64 | 256 |
| `staticXMax` on the 8-bit specimen | 255.0 | 0.0 |
| `staticYMax` | `[Auto]` | `[Auto]` |

`nBins` on the *instance* is 64 in both — the dialog was read either way. Only the memory
forks.

---

## 2. A bin width that is not exactly 1 costs the plot both its macro properties, silently

`HistogramPlot.show()` (`HistogramPlot.java:369-381`) is an override that shows nothing of
its own:

```java
public void show() {
    HistogramWindow hw = new HistogramWindow(this, WindowManager.getImage(srcImageID));
    try {
        ResultsTable rt = hw.getResultsTable();
        int col = rt.getColumnIndex("value");
        ...
    } catch (Exception e) {}
}
```

and `HistogramWindow.getResultsTable():508` is

```java
String vheading = stats.binSize==1.0?"value":"bin start";
```

So on any image whose bin width is not exactly `1.0` the column is called something else,
`getColumnIndex` answers `COLUMN_NOT_FOUND` (`ResultsTable.java:28`, `-1`), `getColumn(-1)`
throws `IllegalArgumentException` (`:336-337`), and `:380`'s `catch (Exception e) {}` eats it.
The plot is shown with neither `XValues` nor `YValues` set, `Plot.getValues()` in the macro
language finds nothing, and **nothing is logged**.

**Measured twice, by two instruments, on two machines' worth of assumptions.** The `table`
group carries `binSize` per specimen, read off the real `HistogramPlot` after a real
`plot.draw`:

| specimen | `binSize` | heading | `XValues`/`YValues` |
| --- | --: | --- | --- |
| 8-bit, RGB, calibrated 8-bit, both 3-slice | `1.0` | `value` | set |
| 16-bit (60000–64999) | `19.53125` | `bin start` | **not set** |
| 32-bit float | `0.9990234375` | `bin start` | **not set** |

A float image loses them for being a *thousandth* off. And `command-effects.tsv:356` recorded
the same thing on a running Fiji before the ticket existed:

```
obs_a   img.prop=none>2:03bf2225      # the 64x64x17 8-bit specimen
obs_b   img.prop=none>0:e3b0c442      # the 96x64x16 16-bit one
```

where `e3b0c442` is the first eight hex digits of the sha-256 of the empty string. **Two
properties on one, none on the other**, from a click nobody instrumented for this.

The same row of that table says `img.w=64>300`, `img.h=64>246` and `img.bd=8>24`, which is
the third independent reading of the 300x246 RGB canvas the `plot` group digests.

---

## 3. The private copy of `IJ.setupDialog` has drifted in seven ways, and one of them is why the copy exists

`setupDialog:160-183` is 24 lines; `IJ.setupDialog` (`IJ.java:1250-1293`) is 44. They ask the
same question — *does this row process the whole stack?* — and this class answers it itself.

| `IJ.setupDialog` | the copy | verdict |
| --- | --- | --- |
| `:1251-1254` `imp==null \|\| ij.hotkey` escape | absent | inert, and measurably so |
| `:1258-1261` a composite arm | absent | **live**, not measured here |
| `:1268-1269` `if (hideProcessStackDialog) return flags` | absent | **live**, and a user can tick it |
| `:1270` the ` There is\nno Undo…` note | absent | the question's text |
| `:1272` `"Process Stack?"` / `"Process all N images?"` | `:170-171` `"Histogram"` / `"Include all N images?"` | the question's text |
| `:1276-1285` the virtual-stack refusal | absent | **live**, and it is the reason |
| `:1260`/`:1264`/`:1287` `flags \| DOES_STACKS` | `:166`/`:177` `flags + DOES_STACKS` | inert |

**The sixth is why the copy is there at all.** `IJ.setupDialog:1276-1285` refuses a virtual
stack — *"Use the Process>Batch>Virtual Stack command to process a virtual stack…"* — and
returns `DONE`, guarded on `(flags&NO_CHANGES)==0`. Both of this class's call sites pass
`flags=0`, so the guard would fire, and the shared helper would stop `Analyze ▸ Histogram` on
a virtual stack with an error about a command for *processing* one. Counting pixels changes
no pixel. The copy is this class opting out of a refusal written for rows that write, and the
six other differences are what a fork costs once it has been taken.

**The third is the one a user can see.** `Edit ▸ Options ▸ Misc...` draws a checkbox labelled
*Hide "Process Stack?" dialog* (`Options.java:38`) whose only effect is
`IJ.hideProcessStackDialog = gd.getNextBoolean()` (`:74`), and `IJ.java:1268` is its only
reader in the tree. Tick it and every `PlugInFilter` row stops asking; this one keeps asking.
The `setuparm` group drives both methods on the same inputs and carries an `agrees` cell for
each — `true` on all 54 — plus one `hide=1` case on `IJ.setupDialog` alone, which is the only
cell in the table that is a source reading rather than a drive and is labelled `GATED` for it.

**The first is inert, and the reason is a count rather than a reading.** `ij.hotkey` is
written `true` at exactly two sites in the tree — `ImageJ.java:521` for `Clear` and `:570`
for `Fill` and `Draw` — so no invocation of this row can set it. Its own `H` accelerator
reaches `doCommand` at `:574` and touches the field not at all. And `imp` cannot be null,
because `run:32` is `IJ.getImage()`. The seventh is inert too: `+` and `|` agree whenever the
left operand has the bit clear, and both call sites pass `0`. Both are recorded because a
reader cannot tell an inert difference from an absent one without being told which.

**The second is live and is not measured**, which is said here rather than left to be
inferred from a gate count: no specimen in the reference is a `CompositeImage`.

---

## 4. `restack ` processes the whole stack, and that one is *not* drift

`:165` is `macroOptions.indexOf("stack ")>=0` — a substring test with a **trailing space** in
the needle — and `Macro.getOptions():91` appends a space to whatever `setOptions` stored. The
`setuparm` group walks six strings against that pair on all nine specimens, and the answer is
not the one the strings look like:

| written | what `:163` reads | `DOES_STACKS`? |
| --- | --- | --- |
| `stack ` | `stack  ` | yes |
| `stack` | `stack ` | yes — the appended space is what matches |
| `stack=1` | `stack=1 ` | no — `stack=` is not `stack ` |
| `slice` | `slice ` | no |
| `use stack ` | `use stack  ` | yes |
| `restack ` | `restack  ` | **yes** — `restack ` contains `stack ` |

Four of six, on each of the four multi-slice specimens: 16 of the 54 cases answer `32` and 38
answer `0`. `IJ.setupDialog` answers identically in all 54, so this is the one place the copy
did **not** drift — and it means a macro that writes `restack` for any reason at all makes
`Analyze ▸ Histogram` include every slice.

The mapping from what a caller writes to what `:163` sees is therefore not the identity, and
the reference enforces that rather than assuming it: the oracle checks `Macro.getOptions()`
per case, because `Macro.setOptions` *removes* the thread's entry for `null` **or** `""`
(`Macro.java:99-100`), and an empty string in that list would have fallen through to `:170`'s
modal. It was written that way once and the run hung on a `YesNoCancelDialog` with no owner
until it was killed. `tools/histogram_survey.py` mirrors the same discipline from the other
side: `_drive_setuparm` reads the string back out of `macro.get_options()` rather than
echoing the list entry, and the first `--compare` of this ticket reported all 54 of these
cells as disagreements about ij1 when it did not.

---

## 5. The bins guard protects the memory and not the run

`:142` is `if (nBins>=2 && nBins<=1000) HistogramWindow.nBins = nBins;` — and it guards only
the write-back. `:135`'s `nBins = (int)gd.getNextNumber()` is unguarded, and `run:71-79` hands
whatever came out of it to `StackStatistics` or to `HistogramPlot.draw`. The `seed` group
drives both ends of the range on a click:

| options | the instance's `nBins` | `HistogramWindow.nBins` afterwards |
| --- | --: | --: |
| `bins=1 ` | 1 | 256 |
| `bins=1001 ` | 1001 | 256 |
| `bins=64 ` | 64 | 64 |

So a one-bin histogram is drawn and a 1001-bin histogram is drawn; what the guard refuses is
to *remember* either. The next click on the same image gets 256 back and no indication that
anything was rejected.

---

## 6. The calibration is applied to the seed and not to the data

`:100-101` pushes `xMin` and `xMax` through `cal.getCValue` before they are shown, and
`:137-138` reads the two fields straight back as the histogram's raw range. On the calibrated
8-bit specimen — a `STRAIGHT_LINE` function with coefficients `(0.0, 2.0)` — the reference
records `defaultMax [510.00]`, `xMax 510.0` and `staticXMax 510.0` against raw pixel values
that never exceed 199. The two numeric fields speak calibrated units and are read as raw
ones. That asymmetry is ij1's and is transcribed rather than corrected.

---

## 7. A three-slice stack is exempted from the stack question by a string

`run:40-46`:

```java
boolean noDialog = stackSize==1;
if (stackSize==3) {
    String label1 = stack.getSliceLabel(1);
    if ("Hue".equals(label1)) noDialog = true;
}
```

The three-slice arm is ij1's HSB stack, which `ImageConverter.convertToHSB` labels
`Hue`/`Saturation`/`Brightness` — so the row special-cases a colour space by reading the
**first slice's label** and comparing it against a literal. `"Hue".equals(label1)` is
null-safe and case-sensitive in that order: a null label is false, and a stack labelled `hue`
is asked the question a stack labelled `Hue` is not. Nothing else about the image is
consulted, which is why the `nodialog` group carries two three-slice specimens that differ
only in their labels — `hsb` (`Hue`/`Saturation`/`Brightness`) answers `noDialog true` and
`nothue` (`Red`/`Green`/`Blue`) answers `false` — and they are otherwise the same 64x64x3
bytes.

---

## 8. `ImagePlus.isRGB` is not a type test, and the citation is how that was found

`run:69`'s `customHistogram` predicate and `:55`'s range arm both ask `imp.isRGB()`, and the
first draft of `ij1/histogram.py` transcribed it as `imp.image_type == COLOR_RGB` with the
citation `ImagePlus.java:1096-1098` beside it. The method is at `:3535-3537` and its body is

```java
return ip!=null && ip.getNChannels()==3;
```

`tools/range_citations.py` ([#235](https://github.com/aseeber/PyFiji/issues/235)) refused it,
and its finding sentence — *"Either the citation is wrong or the sentence beside it is"* —
arrived with both of them wrong at once, which is the first time that tool has fired on a
pair rather than on a number. The two readings agree on every image that has a processor,
because `getNChannels` is `1` at `ImageProcessor.java:2510` and `3` at
`ColorProcessor.java:1419` and nowhere else; the `ip!=null` conjunct is the whole of the
difference. The transcription goes through `image_processor.get_n_channels` now, which is the
function that already carried both of those citations.

---

## 9. What the reference could not drive, and what `--compare` costs

**Nothing is gated for being unbuilt any more.** Of 4,093 cells, **3,422 are compared,
3,422 agree, 0 disagree**, and 671 are gated for six reasons — where #369 left 1,013:

| cells | reason | kind |
| --: | --- | --- |
| 576 | `ImagePlus.getDefault16bitRange` has no writer here (`ij1/prefs.py:2053`) | a state gate |
| 54 | `IJ.alt_key_down` is a constant `False` (`ij1/ij.py:1264-1277`) | a state gate |
| 33 | a function calibration in a statistics call (`image_statistics.NOT_TRANSCRIBED["calibration"]`) | **a case gate** |
| 5 | the same refusal, one statement earlier | **a case gate** |
| 2 | `IJ.hideProcessStackDialog` has no reader here | a state gate |
| 1 | `histogramHasTheBranch` is a source reading, not a drive | asserted in the tests |

**The escrow paid out and nothing had to be re-measured.** `GATED` held two whole groups —
`plot`, the 300x246 canvas with its six rasterised captions, and `table`, the column heading
inside `HistogramWindow` — 342 cells and 18 of the 363 cases, measured at #369 and withheld
for two hundred tickets. #569 built the classes, wrote the two drivers, and **304 of the 342
came back equal on the first comparison**. That is the argument for a gated case over a
dropped one, at nineteen times the size `tests/test_surface_plotter.py` made it at.

The 38 that did not pay are one specimen of nine, `cal8`, on an absence that is not this
row's: a *function* calibration makes `ImagePlus.getStatistics` refuse before
`HistogramPlot.draw:70` is reached. It is keyed `group.specimen`, a **fourth** gate level in
this file and the narrowest shape that can say *"eight specimens agree and the ninth asks for
something else"*.

`GATED` is kept and emptied rather than deleted, because `compare` prints both censuses and a
gate that is not printed is a gate nobody re-examines —
[#571](https://github.com/aseeber/PyFiji/issues/571)'s rule, from the other side of the same
trade.

### The window is still never constructed by the oracle, and the port takes ij1's own exemption

`docs/wayfinder/fiji-locks.md` §3's entry for this instrument is why: `ImageWindow.java:146`
has a branch naming `HistogramWindow` by class, which under `jjs` with no ImageJ instance
would *probably* have kept the frame off the screen — and probably is not a lock an
unattended instrument may spend.

**PyFiji takes that branch rather than reading it.** `histogram_window.open_window` treats
`show_listener is None` as `IJ.getInstance()==null`, because `ij1/` reaches the screen only
through an installed listener and a tree with none installed is a tree with no instance.
Every other `open_window` in this port raises a `RuntimeError` there; this one may not,
because ij1 wrote the exemption for this class by name. The consequence is ij1's: a histogram
drawn with no window to put it in is still drawn, is still
`WindowManager.setTempCurrentImage`, and still answers `getResultsTable`.

That is also why `_drive_table` can answer a question the oracle could not. `:766-770`
derives `xValuesSet` and `yValuesSet` from `binSize` because reaching the window would have
meant building a frame; the port drives `HistogramPlot.show()` and reads the properties back
off the plot. The two agreeing is the derivation confirmed from the other side.

---

## 10. What #569 found, and the two that are about instruments rather than about ij1

**The `Y_max:` field is obeyed on one arm of `run:71` and silently dropped on the other.**
`HistogramPlot.draw(ImagePlus,int,double,double,int)` declares `yMax` at `:52` and `:53-70`
never mentions it. The only thing that reaches `this.yMax` is `:94`'s
`this.yMax = stats.histYMax`, and `Histogram.run:76` is the one statement in the tree that
writes that field — inside the `stackHistogram || customHistogram` arm. So typing a y-axis
maximum on a 16-bit image with *Use pixel value range* ticked changes nothing and logs
nothing, and the same number on an 8-bit image clamps the bars. Which arm a click takes is
decided by `customHistogram`, a predicate about the pixel *range*.

**A reference cell a script computes is not a cell the oracle answered.** `capMode` is the
`Mode: 2 (21)*` caption, and its `*` says the modal count is not unique. The oracle's own
`modeCount` helper compared a Java `long[]` element against an `int` with `===` under
Nashorn and found *unique* on all nine specimens — while the `pixels` digest two cells over,
drawn by ij1's own `drawText`, carried the star. **The reference disagreed with itself**, and
the port that reproduced the pixels failed the caption. The helper is fixed, `--measure` was
re-run, and exactly nine cells moved: all `capMode`, all gaining a `*`, nothing else in 4,093.
The control is that `--measure` was run **unchanged first** and `git diff --numstat` came
back empty, which is what makes the second run a correction rather than a replacement
(#571's rule).

**The committed cell needed a precondition nobody had read as one.** Reproducing
`command-effects.tsv:356`'s `bef32944` took the selection, the threshold **and one edited
pixel**: `command_effects.js:2224-2227` changes `(0,1)` from 18 to 19 so that `Undo` has
something to restore. `Histogram.run:74` wraps the current slice in
`new ImagePlus("Temp", …)`, which has no selection, so specimen a's histogram is taken over
the whole 64x64 plane and one pixel moves two bins, the mean, the standard deviation and six
captions. Specimen b is the control: its histogram *is* taken over the 16x16 selection, the
same edit is outside it, and `d8a6fb31` comes back either way. A port that reproduced one
cell and not the other would look like an arithmetic defect and would be a missing
precondition — and an ij1 probe under `jjs` is what told the two apart, answering `f485194b`
for the unedited plane and `bef32944` for the edited one.

**Two silent defects fell out of the layers underneath.**
`ImagePlus.getStatistics(mOptions, nBins, histMin, histMax)` accepted all three arguments and
**discarded** the last three, answering a 256-bin default-range histogram with no warning; its
own docstring said *"they are both zero at every site"*, which was true of the tree and false
of the next row to land. And `StackStatistics.doCalculations` refused every depth but 32-bit
under the reasoning *"nothing in PyFiji can reach this door"* — `Histogram.run:75` reaches it
on every 8-bit click, because `xMax` is `255.0` and `:22`'s first arm wants `256.0`. Lifting
it was one line of what the pixel box is read through: `image_processor.pixel_values` is all
four `getPixelValue` overrides, so the scan is depth-independent.

### What is still owed

~~`Analyze ▸ Distribution...`, which takes `HistogramWindow`'s `:103` constructor rather than
`:57-71`'s, and therefore wants the window's **own copy** of the drawing
(`:252-434`, about 250 lines) plus `getImagePlus()`.~~ — **built at
[#598](https://github.com/aseeber/PyFiji/issues/598)**; §11 is that landing and the two
numbers in the struck sentence are both wrong there. The five live controls — `List`, `Copy`,
`Log`, `Live`, `RGB` — are built and not wired, each refusing by its own name; `List` runs.
The four single-channel RGB histogram modes are the *RGB* button's and nothing else reaches
them. `cal8`'s calibration arm is `image_statistics`'s and is older than this row.

## 11. The second copy of the drawing is seven sites apart from the first, not three

[#598](https://github.com/aseeber/PyFiji/issues/598). `Analyze ▸ Distribution...` runs and
`command-effects.tsv:350`'s `img.px=b274536f` comes back out of this port on both ADR 0014
specimens, with `img.w=300`, `img.h=246`, `img.bd=24`, `img.title=X Distribution`,
`img.labels=35b210c7` and `img.prop=2:03bf2225`. `tests/test_distribution.py` §1 is the
grading.

**The row is one of two on one class, and the two take different constructors.**
`HistogramPlot.show:371` takes `:57-72`, which draws nothing; `Distribution.java:117` takes
`:103-107`, which makes its own white canvas and redraws everything. So `ij.gui.HistogramWindow`
is the only mechanism this project has retired by two tickets twenty-nine apart, each paying
for a door the other did not need — and it leaves `MECHANISM_NAMES` here, the tenth entry
retired for being paid in full.

### What every account of this fork said, and what it is

§10's *What is still owed* above, `ij1/histogram_window.py`'s docstring,
`ij1/distribution.py`'s, `docs/wayfinder/analyze-rows.md` §3a and #598's own ticket body all
said the second copy *"differs from it in three statements"*. **That is true of one method
and false of the drawing.** `drawHistogram:252-284` is `HistogramPlot.java:113-146` at a
constant offset of 138 and three statements apart:

| | `HistogramWindow` | `HistogramPlot` |
|---|---|---|
| `:114` | — | `setTitle("Histogram of "+imp.getShortTitle())` |
| `:271` / `:133` | `logScale \|\| IJ.shiftKeyDown() && !liveMode()` | `logScale` |
| `:282` / `:144` | `drawText(ip, x, y, fixedRange)` | `drawText(ip, x, y)` |

Below it, two of the four methods it calls are **byte-identical** — `drawLogPlot`
(`:381-419` against `:245-283`) and `drawAlignedColorBar` (`:286-331` against `:148-193`) —
and the other two fork again, in four more places:

| Site | `HistogramWindow` | `HistogramPlot` | Moves pixels |
|---|---|---|---|
| `drawPlot:346` / `:240-242` | frame drawn **first**, in the inherited black | frame drawn **last**, in `frameColor` `(30,60,120)` | yes |
| `drawText:445` / `:312` | `showBins = binWidth!=1.0 \|\| !fixedRange` | `showBins = binWidth!=1.0` | yes |
| `drawText:456-461` / `:323-330` | the multi-modal `*` loop has no `break` | it has one | no |
| `drawText:474` | `drawValueAndCount(ip, NaN, -1)` | — | yes |

**Three more differences that move pixels, in the two methods nobody had diffed, and this
row takes all three.** `Distribution.java:108` measures a one-row `FloatProcessor`, so
`fixedRange` is false on every click and the `showBins` disjunct is live on every click. A
port that had shared the code and parameterised only the three named statements would have
drawn this row with a **blue** frame, the six statistics captions eight pixels lower and no
*Value:*/*Count:* row, and `b274536f` would not have come out of it.
`tests/test_distribution.py` §2 measures all of that by drawing the same `ImageStatistics`
through both copies and comparing the canvases — which is the only form a claim about two
copies of a drawing can take.

The frame is the one a reader is least likely to predict, because **neither method mentions a
colour**. The window's is black only because `drawHistogram:257` set the pen black and
`drawPlot` never changes it; the plot's is blue because `HistogramPlot.drawPlot:240` sets
`frameColor` for one statement and puts it back.

### The ruling: transcribed twice, as ij1 has it

Two copies of the drawing in `ij1/`, not one behind flags.

- **Against**: ~250 lines of near-duplicate, and ij1's own duplication is a defect rather
  than a design.
- **For**, and it is what decided it: the fork is **seven sites across five methods**, not
  three in one, and a shared body would need four parameters threaded through three methods
  — of which ij1 itself passes exactly one (`fixedRange`). Every line citation in a shared
  body would have to name two line numbers or neither, and both copies would stop being
  readable against their own source. The repo's standing arrangement is a transcription that
  reads against ij1 line for line; a shared body is a different artifact with a worse
  property, and the two bodies have **already drifted** in ij1 — `drawValueAndCount` is a
  live readout one class has and the other does not, and it was added to one of them.
- ij1 duplicates `d2s` and `getWidth` between the two classes as well, and those are
  transcribed twice here for the same reason.

**What would overturn it**: a measurement showing the two bodies agree everywhere that
matters — i.e. the four callee differences above coming back empty on a re-diff of a later
ij1. `tests/test_distribution.py::test_draw_histogram_itself_really_is_three_statements_from_the_plots`
and `::test_the_two_methods_the_fork_left_alone_are_byte_identical` are where that would be
read: both diff the pinned source directly, so a version bump that merged the copies turns
them red rather than leaving the ruling standing on a stale reading.

### Two things the landing found that no sweep could have

**`gd.was_canceled()` had parentheses on it since #301.** `GenericDialog.was_canceled` is a
property, and `distribution.py:72` called it — a `TypeError` that nothing could reach,
because the refusal thirty statements below it was the only thing any test drove. *A row that
refuses past a defect is a row whose statements above the refusal are unchecked*, and this is
the sharpest instance this project has: the module's own docstring said *"everything above
`:117` is transcribed and runs"*, and the second statement after the dialog raised.

**The four statics at `Distribution.java:19-22` were write-only.** `:75`, `:76`, `:79`, `:86`
and `:104` all assign the **fields**, and the port assigned locals — so the dialog opened on
*Area* however many times it had been used, and `nBins` never remembered what Scott's rule
chose. `distribution.reset()` is new with the fix, for `histogram.reset`'s reason.

### Four citations in `NOT_TRANSCRIBED` were 130 lines wrong

`actionPerformed` is at `:566-582`, not `:436-466` — which is the middle of `drawText`. Every
one of the four button sentences and both docstrings that named it carried a line number
inside the wrong method, from the day the file was written. Corrected here, and the
replacements are each read off the pinned source rather than off each other.
