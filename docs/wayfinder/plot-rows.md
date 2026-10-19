# A default line plot, and a committed cell that is downstream of another row's static

`ij.gui.Plot` is 4,440 lines and `ij.gui.ProfilePlot` is 340, and
[#570](https://github.com/aseeber/PyFiji/issues/570) built the spine of the first and the
area half of the second. `Analyze ▸ Plot Profile` runs, `command-effects.tsv:357` reproduces
on both specimens, and the two other labels the ticket named are re-read below.

No Fiji launch, no desktop lock, no capture. Five `jjs` rounds, one of them the
unchanged-oracle control.

## 1. What landed

| module | what |
| --- | --- |
| `ij1/plot.py` | the constructor three classes reach, the range and tick arithmetic, the axes, the numbers, both axis labels and one polyline |
| `ij1/profile_plot.py` | the constructor, `getColumnAverageProfile`, `getRowAverageProfile`, `getPlot`, `getShortTitle`, `getMin`/`getMax` |
| `ij1/plot_window.py` | the window half — `PlotWindow(Plot)`, the button census, the seam |
| `ij1/profiler.py` | `run:24-28` and `getPlot:38-39`, which is the whole of what was refused |
| `src/pyfiji/ij1/glyph_ink.txt` | a sixth column, `inkv` — §5 |
| `tools/plot_reference.js`, `tools/plot_survey.py` | 2,516 cells over 112 plots and the committed cell both ways, graded |

`--compare` is **2,516 compared, 2,516 agree, 0 differ, 0 gated**.

## 2. The committed cell, and the four numbers that pinned it before any pixel did

`command-effects.tsv:357` records a 696x405 8-bit image titled `Plot of s` with
`img.cal=0.025,0.11941176470588234,…` on specimen a and `…,0.22058823529411764,…` on
specimen b. Three of those are derivations of the plot's own arithmetic and they settle the
whole range calculation without looking at a pixel:

* **696x405** is `600 + 75 + 21` by `340 + 17 + 48`. `makeMarginValues:2022` is
  `0.1 + 0.9*size/12`, which is `1.15` at the declared font size of 14, and the four
  constants `65/18/15/40` scale to `75/21/17/48`. At 13 px the image is 689x398 — so the
  cell's *dimensions* pin `PlotWindow.fontsize` as tightly as its digest pins the pixels.
* **0.025** is `15 / 600`: sixteen samples at an x increment of 1, so `xMax-xMin` is exactly
  15 and no enlargement happens, because both extremes are at the ends of the array.
* **0.11941176470588234** is `40.6 / 340`, and the `.6` is the whole of `enlargeRange`.
  Specimen a's profile peaks at index 10 of 16 — **interior** — so `:2287`'s
  `(i>0 && i<data.length-1)` upgrades the suggestion to `USUALLY_ENLARGE` and the top gains
  `0.015 * 40`. The bottom is at index 0 and gains nothing. One branch, one decimal, and it
  is visible in a calibration field rather than in a plot.

## 3. THE FINDING: THE CELL IS DOWNSTREAM OF A STATIC `Edit ▸ Options ▸ Plots...` LEFT BEHIND

The port reproduced the size, the type, the title, the calibration and the property count on
the first run and missed **every pixel**. The cause is not in this row at all.

`Plot.getDefaultFlags:705-712` builds the axis flags by *subtracting*: `PlotWindow.noGridLines`
removes the grid and the numbers, `PlotWindow.noTicks` removes the major and minor ticks. Both
are declared `false`. And `command-effects.tsv:137` — `Edit ▸ Options ▸ Plots...`, **two
hundred and twenty rows above this one in the same file and the same JVM** —
sets `PlotWindow.noTicks` from false to **true** on every macro-driven click, because
`Profiler.java:86`'s `getNextBoolean` discards its checkbox's default under macro options
([#144](https://github.com/aseeber/PyFiji/issues/144)).

Measured under `jjs`, driving ij1's own `Profiler` through `IJ.run` in batch mode on both
specimens rebuilt from their arithmetic recipe — the reference's `cell` group, which also
records each specimen's **own** digest and gets `d3ad2131` and `95e1f19c`, the two `pre`
cells of `command-effects.tsv:357`. So the rebuild is checked before the plot is:

| `PlotWindow.noTicks` | specimen a | specimen b |
| --- | --- | --- |
| `false` — the shipped default | `bab45698` | `e2d9982e` |
| `true` — what row 137 leaves behind | **`0859363a`** | **`490a24b8`** |

The second row is `command-effects.tsv:357`. So the reference's plot has no tick marks on its
axes, and a port that drew the documented default would be exactly right about `ij.gui.Plot`
and wrong about the cell. `tests/test_plot.py` §1 asserts both digests, and the control is
ij1's own answer rather than this port's.

### And `static-writers.tsv` has the sibling write and not this one

That table exists to catch precisely this. Its one `Plots...` row is
`PlotWindow.interpolate`, verdict *no later reader*, with an `instead` column that correctly
reasons about why `Plot Profile`'s rectangle never reads it:

> row 355 Plot Profile reaches `ProfilePlot.java:185`'s `ip.setInterpolate(PlotWindow.interpolate)`
> at depth 2, and it would move `img.px` — but only for a LINE roi, and the sweep's single
> precondition carries a rectangle.

That reading is right. **`PlotWindow.noTicks` has no row in that table at all**, and it moves
`img.px` on three committed cells — `:189`, `:203` and `:357`. Both writes were recorded
together by `tools/empty_cells.py:679`, against a *different* row's empty cell; one of them
reached the static-writers sweep and the other did not.

The general form is worth more than the incident: **a sweep that ranks a static by whether a
later row *reads* it will rank the harmless write above the harmful one whenever the harmful
one is read through a defaulting getter.** `interpolate` is read by name at a cited line;
`noTicks` is read inside `getDefaultFlags`, a static method on a third class, which is not
where a reader of `StackPlotter` or `ZAxisProfiler` would look. Re-measuring
`static-writers.tsv` needs a drive this loop refuses, so the absence is **asserted** instead:
`tests/test_plot.py` §4 ties the table's one row and its one missing row together, and goes
red the day somebody with the desktop lock re-drives that sweep and the second row
arrives.

## 4. The font is Arial, and every other text in this port is SansSerif

`Plot.java:189` is `FontUtil.getFont("Arial", Font.PLAIN, dsize)` — a **physical** face.
`HistogramPlot`, `StackLabeler`, `ScaleBar` and `SurfacePlotter` all name the logical
`SansSerif`, and ADR 0003 says the two resolve to the same face on the pinned target.

They do, for the glyphs. They do not for `FontMetrics`, and the reference measures both
spellings through `getStringBounds`, `getStringWidth` and `FontMetrics` at all five atlas
sizes:

| size | Arial asc/desc/height | SansSerif asc/desc/height |
| --- | --- | --- |
| 9 | 9 / 2 / 12 | 9 / 2 / 12 |
| 12 | 11 / 3 / 14 | 13 / 3 / 16 |
| **14** | **13 / 3 / 17** | **15 / 4 / 19** |
| 15 | 14 / 4 / 18 | 16 / 4 / 20 |
| 18 | 17 / 4 / 22 | 19 / 4 / 24 |

A logical family's ascent and descent are `StrikeMetrics.merge`'s **maximum** over its
alphabetic, dingbat and symbol slots (`ij1/fonts.metrics_em` has the per-2048 triples), so
`SansSerif` carries Symbol's 2059/450 where `Arial` carries its own 1854/434.
`drawString2:1451-1464` sizes its rendering box from `getHeight()` and puts the baseline at
`h - getDescent()`, so a plot drawn under the wrong family has every string **two rows low**
and every box two rows tall. `image_processor.draw_string` and `get_string_rect` grew a
`family` argument for that one caller.

**The divergence is size-dependent and 9 px is where they agree**, which is the sort of thing
a spot check gets wrong in whichever direction it happens to sample. `tests/test_plot.py` §3
asserts the partition — `[9]` agree, `[12, 14, 15, 18]` differ — rather than one example.

Every glyph's ink box and every advance **are** the same under both spellings, re-measured
here through `getStringBounds` itself over 12 strings at 5 sizes: identical `w`, `h` and
`stringWidth` in all 60, and a `y` that differs by exactly the descents' difference. That is
ADR 0003 arriving a third time, from a third instrument.

## 5. `getStringBounds` is a `Rectangle` and #378 kept two of its four numbers

`glyph_ink.txt` has carried `left:right` per code point since
[#378](https://github.com/aseeber/PyFiji/issues/378), because `getStringWidth` reads
`getX()+getWidth()` and was the only reader that table had. `ij.gui.Plot` reads the other two
at **both** of its text sites:

    drawAxesTicksGridNumbers:2622-2623   yNumberOffset = -rect.y - rect.height/2
                                         off the bounds of the literal "0169"
    stringToPixels:2873-2876             ww = rect.width*2, hh = rect.height*3,
                                         y0 = rect.height*2, and :2902 crops by the whole box

So a port with the horizontal half alone can **measure** a plot's text and cannot **place**
it. The oracle that wrote the first pair wrote the second pair in the same pass — three lines
of `tools/glyph_ink_reference.js` — and graded the vertical decomposition over the same 400
random strings per row: **0 disagreements out of 30,400**, beside the horizontal half's 0.

The origin is `getPixelBounds(null, 0f, -fontMetrics.getDescent())`, so the family enters the
rectangle at exactly one place: the translation. `fonts.string_pixel_rect` takes a `family`
and applies that one shift, which is an identity rather than a second table — and
`plot-reference.tsv`'s `bounds` group is what grades it under both spellings.

**The reproducibility control came first.** `--measure-ink` was run with the oracle
**unchanged** before the column was added, and `git diff --numstat` came back empty on both
the asset and its env table; only then was the script edited. That is #571's rule a third
time, and it is what makes the rewritten 76 rows a reproduction rather than a replacement.

## 6. What a default plot does not do, and it is most of the class

Named in `plot.NOT_TRANSCRIBED` and raising by name: the ten marker shapes and the bar,
filled and custom curves (`drawShape`, `fillShape`, `drawBarChart` — about 230 statements);
the legend; logarithmic axes and `drawExpString`'s scientific notation; category axes;
`stringToPixels`' `^^`/`!!` superscript arm; the high-resolution `scale != 1` axis;
`PlotVirtualStack`; and the frozen state. `profile_plot.NOT_TRANSCRIBED` names the three line
arms (`ij.gui.Line.getPixels` and `ij.plugin.Straightener`), `RotatedRectRoi`, and
`getPlotSize`'s `GUI.getMaxWindowBounds`.

**The `scFontMedium` arm is refused under the `log` key and that is a judgement worth
flagging.** `:2507` derives a font at ten twelfths of the number font's size — 11.67 px at
the default — and uses it when the axis numbers do not fit. The measured atlas has no
fractional row, so the arm raises rather than drawing at the wrong size. None of the 112
reference plots reaches it.

**`PlotWindow`'s frame is `ImageWindow`'s and the five buttons are a census rather than
widgets.** `ImageWindow.java:146`'s batch exemption names `HistogramWindow` **by class**, so a
`PlotWindow` always shows — this port reaches the screen through `image_plus.show_listener`,
which `ImagePlus.show` is already written against. The cost is named: `img.win` is short by
the bottom panel's height, where the reference records `722x493` for a 696x405 image.
`plot_window.BUTTON_LABELS` is what is missing, and it is five buttons for a profile plot and
four for a macro's, because `:249-253` gates `Live` on the plot having a `PlotMaker`.

## 7. The other two labels, re-read

| label | before | after |
| --- | --- | --- |
| `Analyze ▸ Plot Profile` | `ij.gui.ProfilePlot` | **runs** |
| `Image ▸ Stacks ▸ Tools  ▸ Plot XY Profile` | `ij.gui.ProfilePlot` | ~~still refuses, **on `ij.gui.Plot`**~~ **runs** (#579) |
| `Image ▸ Stacks ▸ Plot Z-axis Profile` | `ij.gui.Plot` | ~~still refuses, on `ij.gui.Plot`~~ **runs** ([#587](https://github.com/aseeber/PyFiji/issues/587)) |

`Plot XY Profile`'s refusal used to be *"the constructor inside the loop at `:57`"* — the
clause that made the sentence this row's own rather than a copy of `Plot Profile`'s. That
loop now runs to its end on both specimens, and what stopped the row was
`StackPlotter.run:77`'s `plot.getSize()`, one statement past it.
~~The `setPosition` clause survives because it is still true and still the thing a reader
needs: the row has moved the user's image before anything raises.~~
[#579](https://github.com/aseeber/PyFiji/issues/579) built `getSize` — `Plot.java:457-461`,
**five lines** — and the row runs, so the `setPosition` divergence closed by the row reaching
`:87`. `docs/wayfinder/stack-plotter-rows.md` §2 and §10 are the account, and the figure
worth carrying back here is that this class's remaining debt to that row was four statements.

`Plot Z-axis Profile` keeps its name and gets a smaller refusal: `:105`'s constructor and
`:131`'s `getDrawingFrame` both run, and what is left is ~~`Plot.setStyle` and the
`DOTTED_LINE` object `drawLine:1109-1115` adds for the blue position marker~~ —

**two corrections, both made at #579 and neither visible to any instrument here.**
`drawLine:1109-1111` adds a `PlotObject.LINE` with a step of 0; `drawDottedLine:1122-1124`
is the `DOTTED_LINE` door and `ZAxisProfiler` never calls it. And the line is invisible on
every click anyway — `:135-136` sets its x to `NaN` so the `PlotObject` count stays put, and
`:3207` breaks on the NaN — so its one effect is that `setColor(Color.blue)` at `:137` makes
`isColored()` true and the canvas 24-bit, which is `command-effects.tsv:189`'s `img.bd=24`.

What is actually left is **`setStyle`'s fourth word**. `:108` is
`plot.setStyle(0, "black, gray, 1, connected")` whenever the stack is 60 slices or shorter
(`:106-107`, and both committed specimens are — 17 and 16), `setPlotObjectStyle:1419-1437`
hands `connected` to `toShape`, and the constructor's curve becomes `CONNECTED_CIRCLES`.
That makes `hasFilledMarker` (`:4348`) and `hasMarker` (`:4341`) true, so
`drawPlotObject:3047` and `:3064` reach `fillShape:3394` and `drawShape:3301` — §6's
`NOT_TRANSCRIBED["shapes"]`, about 230 statements. ~~So of the two rows this section lists,
the one #579's body called *"probably the cheapest landing row"* is the expensive one.~~

**And that last sentence is the third wrong price this one class has drawn out of three
tickets, which is the finding [#587](https://github.com/aseeber/PyFiji/issues/587) is
really about.** `drawShape` and `fillShape` are about 230 statements *in total*; the arms a
`CONNECTED_CIRCLES` marker of size 5 reaches are `drawShape`'s `default:` label — four
`drawLine` calls, because `sc(5) < 5.01` selects ij1's own *"5x5 oval approximated by 5x5
square without corners"* — and `fillShape`'s `CIRCLE: case CONNECTED_CIRCLES:` label, which
at `r = sc(size/2)-1 = 1` is a 3x3 block of `drawDot`. About **fifteen** statements. The
other seven shapes are still named.

So the three estimates this class has attracted are: #570 priced the whole class at 4,440
lines, #579 priced `Plot XY Profile` at `getSize` and found four statements, and #579 priced
this row at 230 and found fifteen. The queue entry's *name* was right all three times. What
a `MECHANISM_NAMES` row cannot carry is **how much**, and a reader who reaches for the
nearest number in the sentence — a class's line count, a method's statement count — gets an
upper bound with no relation to the answer.

### `ij.gui.ProfilePlot` retires, and it is the first entry to leave with a row still refusing

The other nine retirements in `command_survey.MECHANISM_NAMES` went out empty: every label
they carried ran or moved on the same commit *because the name was paid in full*. This one
was paid in **half** — the constructor and the two area arms are built and the three line
arms are not — and both of its labels left anyway, for two different reasons.

So the queue's unit says *no row waits on this mechanism any more*, which is true, and says
nothing about the half of the class that is still absent. That half is carried by
`profile_plot.NOT_TRANSCRIBED["line"]` and cited once, from `ij1/z_axis_profiler.py`'s `line`
key. **A name can be paid enough to retire without being paid**, and nothing in a table that
ranks by rows could have said so: a half-built class frees whichever rows happened to need the
built half.

## 8. Three small things the transcription kept rather than tidied

* **`scaleYtoPxl:1830` tests `y == xMin`** where every other line of the pair tests `yMin`.
  Reachable only for a plot whose y range is zero; transcribed as written, because correcting
  it would be inventing a branch ij1 does not have.
* **`ProfilePlot.minAndMaxCalculated` is never set true.** Declared at `:16`, read at `:155`
  and `:162`, assigned nowhere, so every `getMin()` rescans. Kept, with the note.
* **`PlotProperties.getAllPlotObjects:4142` returns `xLabel` twice and never `yLabel`.**
  `isColored()` walks that array, so a y-axis label given a non-grey colour would **not** make
  the plot 24-bit. Transcribed with the duplicate, because a plot's pixel type is decided by
  that array.

Five numeric helpers exist because Java's arithmetic is total where Python's raises:
`_java_div` (a zero divisor is an infinity), `_java_cast_int` (NaN is 0, an infinity
saturates), `_jceil`/`_jfloor` (which return doubles), and `_java_round_nan`. Every one of
them is reached by the `flat` series, whose y range is exactly zero — which is not a
degenerate case ij1 skips but the case `:2667`'s `step==0 ? yMin : i*step` is written for.

## 9. The RGB canvas was wrong for two tickets and no committed cell could see it

Added by [#587](https://github.com/aseeber/PyFiji/issues/587), which drew the first plot
this port has ever rendered on a `ColorProcessor`.

`getBlankProcessor:2000-2003` clears the canvas with

    if (ip instanceof ColorProcessor)
        Arrays.fill((int[])(ip.getPixels()), 0xffffff);
    else
        Arrays.fill((byte[])(ip.getPixels()), invertedLut ? (byte)0 : (byte)0xff);

**The RGB arm writes the literal, with no alpha byte.** It does not go through
`setColor(Color.white)`, which would be `Color.white.getRGB()` = `0xffffffff` — and that is
exactly what every *drawn* pixel carries, because `ColorProcessor.setColor:113-116` is
`fgColor = color.getRGB()`. So a plot's background is `0x00ffffff` and its frame is
`0xff000000`, in the same array, and the two differ in a byte no human eye and no colour
comparison would show.

`ij1/plot.py` had written `0xFF000000 | 0xFFFFFF` since #570 and nothing could catch it:
`isColored()` is false for every plot `Analyze ▸ Plot Profile` and `Plot XY Profile` draw,
so the arm had never written a pixel any committed cell could read. The first row to set a
colour — `Plot Z-axis Profile`, whose `setColor(Color.blue)` at `ZAxisProfiler.java:137`
colours a line that is never drawn — made 270,722 pixels of `command-effects.tsv:189`
disagree in their top byte and in nothing else.

Two things make it findable at all. `command_effects.js:685-694`'s `bytesOf` sends an
`int[]` through `ByteBuffer.asIntBuffer()`, so the digest covers **all four** bytes of every
pixel; and `tools/z_axis_profiler_reference.js`'s `cell` group hands back ij1's own array
for the same specimen, so the first diff was a count of differing pixels and their two
values rather than a digest that said *different* and stopped.

The general shape is #577's rule read from the pixel side: a divergence in an arm no
committed cell reaches is not a latent defect, it is an **unmeasured** one, and it goes live
on the commit that first reaches the arm — with no warning, because every instrument that
could have spoken was green.

## 10. `Plot Z-axis Profile`'s cell, and what one invisible line decides

`command-effects.tsv:189` is a 696x405 **24-bit** plot where `:357`'s is 8-bit, and the
whole difference is `Plot.isColored():1898-1912` finding one object whose three channels are
not equal. That object is `:138`'s blue line, whose x `:135-136` sets to `NaN` so that
`drawPlotObject:3206` returns before drawing it. ij1's own comment is the reason it exists:

    if (firstTime)               //don't draw the line for the first time, create an
        xx = Double.NaN;         //(invisible) PlotObject (otherwise, the number of
                                 //PlotObjects would change, breaking Plot.COPY_EXTRA_OBJECTS)

So the row's pixel *type* is decided by a line nobody sees, and the row's pixel *content* is
decided by one word of a style string. `tests/test_z_axis_profiler.py` drives both as
controls: colouring that line black makes the same data draw on a `ByteProcessor`.

**And `:129-134` is dead on every click for the same reason.** For a stack of more than
sixty slices ij1 nudges the position marker inward by
`calFactor*Math.min(0.4, x.length*0.7/getDrawingFrame().width)` so the frame line cannot
hide it — three statements, computed, and then overwritten by the NaN two lines below,
because `firstTime` is true for every instance `Executer` builds. It matters only on the
`PlotMaker` path, where `PlotWindow`'s live thread calls `getPlot()` a second time on the
same object. It is **built** rather than refused: everything it needs exists, and #580 is
the ticket that paid for a refusal whose reason was a fact about the tree rather than about
the code.
