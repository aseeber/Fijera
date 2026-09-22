# `Image ▸ Stacks ▸ Make Montage...` — one row, twenty statements of pixel work, and a histogram that picks the paint

[#374](https://github.com/aseeber/PyFiji/issues/374). The row runs.

`ij.plugin.MontageMaker` is 288 lines and its pixel loop is twenty of them (`:207-227`). Every
statement in that loop is a call to something `ij1/image_processor.py` already had:

```java
aSlice = stack.getProcessor(slice);                             // :208
aSlice = aSlice.resize(width, height, averageWhenDownSizing);   // :212
montage.insert(aSlice, x, y);                                   // :214
```

So the interesting part of this class is not the arithmetic. It is the three decisions the
loop is wrapped in — the grid and its `break`, the two colours the fills use, and the
calibration — and the second of those is a **measurement of the input**, not a constant.

## 1. The ground is chosen by a `MODE` histogram of twelve rows that may not exist

```java
if ((ip instanceof ByteProcessor) || (ip instanceof ColorProcessor)) {
    ip.setRoi(0, stackHeight-12, stackWidth, 12);                       // :179
    ImageStatistics stats = ImageStatistics.getStatistics(ip, Measurements.MODE, null);
    ip.resetRoi();
    whiteBackground = stats.mode>=200;                                  // :182
    if (imp.isInvertedLut())
        whiteBackground = !whiteBackground;                             // :183-184
}
```

Three facts, and none of them is obvious from the menu label.

**It reads the current slice and nothing else.** `ip` is `imp.getProcessor()` (`:166`), so the
ground of a seventeen-slice montage is decided by the bottom of slice 1.

**There is no guard on `stackHeight-12`.** A stack less than twelve rows high asks for a
rectangle with a negative origin, and `ImageProcessor.setRoi` *intersects* rather than refusing
(`:856-865`): the specimen `s17` is nine rows high, so `(0, -3, 12, 12)` clips to
`(0, 0, 12, 9)` and the histogram silently reads the whole slice. `image_processor.set_roi` has
recorded that clipping since #94; this is the first caller in the tree that reaches it by
*arithmetic* rather than by a selection somebody dragged.

**A 16-bit or 32-bit stack never enters the branch at all.** The guard is on the processor
class, so `COLOR_256` — an 8-bit image with an `IndexColorModel`, still a `ByteProcessor` — is
inside it and a 16-bit image is outside it however bright its corner. `s16`'s montage is white
on black whatever it contains.

## 2. The inverting-LUT flip changes no pixel, and it changes the picture

`:183-184` turns `whiteBackground` **off** for an inverted palette, so the chosen `Color` is
black where it would have been white. Then `ByteProcessor.setColor` is `getBestIndex(color)` —
and on a descending ramp `getBestIndex(black)` is **255**, which is exactly what
`getBestIndex(white)` answers on an ascending one.

The reference measures both: `tall8` and `inv8` carry identical pixels and differ only in the
LUT, and their montages agree down to `out_md5`. The flip is real and it lives entirely in the
palette the montage carries out with it — `tall8`'s renders white-grounded and `inv8`'s
black-grounded from the same bytes. A test that compared pixels alone would report the two
statements as dead.

## 3. The border bars are drawn in the *foreground* colour

```java
if (Double.isNaN(Toolbar.getBackgroundValue())) montage.setColor(bgColor);
else montage.setGlobalBackgroundColor();
montage.fill();                                                        // :195
if (Double.isNaN(Toolbar.getForegroundValue())) montage.setColor(fgColor);
else montage.setGlobalForegroundColor();                               // :196-199
```

Background chosen, whole montage filled, **then** foreground chosen — and that is the last
`setColor` before `:228-237`, which fills the bars between the cells. So a montage with a white
ground has black bars and one with a black ground has white bars, which is the opposite of what
the code reads like at a glance.

On a 16-bit montage the value written is not 65535 either. `ShortProcessor.setColor` maps the
palette index back through the **display range** (`ShortProcessor.java:999`), so `s16`'s bars
come out at **6383** — the maximum of slice 1, which is what `createProcessor` carried onto the
montage. The reference's `probe` column records it.

## 4. The toolbar is an input to a pixel digest, which is why `prefs.loaded` matters here

`Toolbar.foregroundColor` is `Prefs.getColor(Prefs.FCOLOR, Color.white)` at its **declaration**
(`Toolbar.java:102-103`). Every other `neither`-bucket oracle in this tree reads `prefs.loaded`
as hygiene — nothing of this machine got in — and for this one it decides 1,080 pixel digests:
a JVM that had loaded `IJ_Prefs.txt` would have filled every montage with the team's toolbar and
called it ij1's. `montage-env.tsv` records `toolbar.foreground` and `toolbar.background` beside
the `prefs.keysBefore` of 0, so the claim is a cell rather than an assurance.

The two `double`s beside them are not preference reads: `foregroundValue` and `backgroundValue`
are `Double.NaN` literals (`:104-105`) whose only writers are macro functions. The `toolbar`
column of the reference plants them anyway, because `:191-194`'s `isNaN` test is the one arm a
session can never reach and a transcription that skipped it would be untested.

## 5. The grid is a square root, the remainder goes to the columns, and the `break` is silent

`:75-78` is `columns = rows = (int)sqrt(n)` and then the leftover spread over the **columns**
alone, so seventeen slices come out `5 x 4` — twenty cells for seventeen slices — and never
`4 x 5`. `docs/wayfinder/recorded-defaults.tsv:30` recorded exactly that from a real click.

`:219-224` then stops the walk the moment `y` passes the bottom. A `2 x 2` grid over seventeen
slices montages **four** of them, logs nothing, and returns an image with no field that records
the loss. Asserted as silence in `tests/test_montage_maker.py`, because that is the finding.

## 6. Two truncations, one per axis

`:162-163` is `(int)(stackWidth*scale)` and `(int)(stackHeight*scale)` separately, so a 12x9
slice at half scale gives 6x4 and not 6x4.5 — every cell has lost half a row, and the montage
is 30x16 rather than 30x18. The montage's own size is exact arithmetic over those two truncated
numbers, so it is not `(int)(montageSize*scale)` either.

The downsize itself is `resize(width, height, averageWhenDownSizing)` with
`averageWhenDownSizing = width<200` (`:211`) — so a montage cell narrower than 200 px averages
and a wider one does not, and the threshold is on the **cell** rather than on the montage.

## 7. A montage of one slice divides by zero, and Java does not mind

```java
IJ.showProgress((double)(slice-first)/(last-first));                   // :225
```

The cast is on the **numerator**, so the whole expression is a `double` division: `0.0/0` is
`NaN` in Java and `IJ.showProgress` takes it without complaint. Python's `/` raises
`ZeroDivisionError` for the same two integers.

And the zero denominator is reachable from the dialog. `:124-127` clamps `first<1`,
`last>nSlices` and `first>last` — three guards, and `first==last` passes all three. So
`run("Make Montage...", "first=3 last=3")` is a montage of one slice, which ij1 completes and
PyFiji threw out of until this ticket measured it. `_java_ratio` is the transcription and the
reference carries the click twice, once through `makeMontage2` and once through the dialog.

**It was found by reading the loop and not by the table**, which is worth saying because the
table had 81 cases at the time and none of them touched it. A reference is a floor.

## 8. The calibration is divided on a copy

`:169`'s `setCalibration` installs a clone (`ImagePlus.java:2747`), so `:239-243`'s
`cal.pixelWidth /= scale` lands on the montage's own object and the input's pixel size does not
move. `cal.scaled()` is the *spatial* test, which is true of one specimen in ten — `cal8` exists
so that those two statements are not dead. At half scale a 0.5 µm pixel becomes 1.0 µm, and
`pixelDepth` is untouched: a montage has no z axis to have one of.

## 9. What this row waits on, and it is one mechanism

`drawLabel` (`:267-280`) is `getStringWidth` and `drawString` and no third thing. That is
`java.awt.Graphics2D`'s own rasterisation — the mechanism
[#335](https://github.com/aseeber/PyFiji/issues/335) named — and this is the **eighth** refusal
in the tree to end at it. 52 of the reference's 1,908 cells are gated on it and no others.

It is refused whole rather than computed to the last statement. `ij1/fonts.advances` would
answer a width for `SansSerif` 12, so the truncation loop at `:268-272` and the centring at
`:275-278` are arithmetic PyFiji *could* do — and a label whose position was computed and whose
ink was refused would be a half-drawn montage rather than a refusal. ADR 0018 wants the row to
say what it cannot do.

The second absence is `run`'s composite arm (`:37-59`), which reads each channel back through
`ImagePlus.getImage()` — a `java.awt.Image` the canvas renders — and wraps it in a
`ColorProcessor`. Neither absence is on the path of a shipped default: `label` is unticked at
`:15` and forced false under a macro at `:91`, and the composite arm needs a `CompositeImage` in
front.

## 10. The row found a PyFiji refusal that was wider than its absence

`makeHyperstackMontage:250` is `ChannelSplitter.split(imp)`, and `ij1/channel_splitter.py` had
refused that method's whole hyperstack arm since #55. The call ij1 cannot make is `:89`'s
three-argument `IJ.run(imp2, "Grays", "")` — and it sits under `:88`'s guard,
`imp.isComposite() && ((CompositeImage)imp).getMode()==IJ.GRAYSCALE`. An ordinary multi-channel
hyperstack is not composite, so ij1 never reaches the call at all, and PyFiji was answering
`NotTranscribed` for images whose split needs nothing that is missing.

`SPLIT_GREYS_ABSENT`'s own note says why #317 left it alone after transcribing
`HyperStackReducer`: *"the four rows behind it belong to other tickets and none of them has a
committed cell that reaches `split` at all, so there would be nothing to grade the build
against."* `montage-reference.tsv`'s `hyper` group is that cell. The arm is now thirty lines of
transcription with the raise where ij1 makes the call, and a `2 x 3 x 1` image montages into a
`2 x 1 x 1` one: the channel axis survives and the z axis becomes the grid.

**The correction is invisible in every count this repo keeps.** `port_barrier`'s `REFUSING_DEFS`
counts places a refusal is *authored*, and a refusal that was too wide is authored in exactly as
many places after it is narrowed as before.

## 11. Verification

```
.venv/Scripts/python.exe tools/montage_survey.py --write-synth
.venv/Scripts/python.exe tools/montage_survey.py --measure
.venv/Scripts/python.exe tools/montage_survey.py --compare
.venv/Scripts/python.exe -m pytest tests/test_montage_maker.py tests/test_hyperstack_rows.py
.venv/Scripts/python.exe .claude/ralph/destination_check.py 374
```

`--compare` is 1,908 cells over 83 cases, 1,856 compared, 0 disagree, 52 gated. The destination
check reports the row discharged. Read every figure in this document off those commands rather
than off this document: each one is a number a run produces, and a sentence is never the thing
that last produced it.
