# `Analyze ▸ Surface Plot...`, and the arm its own reference describes

[#407](https://github.com/aseeber/PyFiji/issues/407). `ij.plugin.SurfacePlotter`, 468
lines, one row, and it is a `NeedsMechanism` row on
`java.awt.Graphics2D's own rasterisation` whose committed ADR 0014 cell PyFiji reproduces
byte for byte.

The transcription is `src/pyfiji/ij1/surface_plotter.py`; the reference is
`docs/wayfinder/surface-plotter-reference.tsv` and `surface-plotter-env.tsv`, built by
`tools/surface_plotter_reference.js` and diffed by `tools/surface_plotter_survey.py
--compare`; the assertions are `tests/test_surface_plotter.py`.

**1,795 reference cells compared, 1,795 agreeing, 587 gated** — three whole dialog arms and
one pair of fields, all named in `surface_plotter_survey.GATED` and `GATED_FIELDS`.

---

## 1. Three instruments, one digest

`docs/wayfinder/command-effects.tsv:358` is this row driven by a **running** Fiji on ADR
0014's two specimens, months before this ticket. Both cells carry `img.px`, a SHA-256 of
the new window's pixels, and `img.w`/`img.h`:

| specimen | source | selection | plot | `img.px` |
| --- | --- | --- | --: | --- |
| a | 64x64x17, 8-bit | `32,32,16,16` | 530x585 | `2763e139` |
| b | 96x64x16, 16-bit | `32,32,16,16` | 530x585 | `a5482858` |

`tools/surface_plotter_reference.js` rebuilds both specimens from `command_effects.js`'
own arithmetic (`:1922-1955`), drives `makeSurfacePlot` under `jjs` with no Fiji running,
and writes **the same eight characters**. `src/pyfiji/ij1/surface_plotter.py` computes them
a third time, from `numpy`, and
`tests/test_surface_plotter.py::test_the_running_fijis_own_digest_comes_back_out_of_this_port`
holds all three together.

**Nothing about the first of the three can be fitted to.** It was taken on a machine
driving a real menu, before any of this existed, and the specimen it was taken on is a
formula rather than a file — `ip.set(x, y, (x*4 + y*7 + z*11) % 256)` and its 16-bit
sibling. That is what makes the agreement evidence rather than a tautology.

## 2. The arm the cell describes is the arm nobody clicks

`docs/wayfinder/recorded-defaults.md:117` files this row under **`diverges`** — one of
twelve where *"the committed cell describes a behaviour a click does not produce"* — and
names the tokens a click adds: `polygon=100 shade draw_axis smooth`.

The cause is one method. `GenericDialog.getNextBoolean` (`:1340-1354`) reads the widget's
state and **discards it**, answering `isMatch(options, key+" ")`, and
`tools/command_effects.js` drives every row with a single options string that carries none
of this dialog's keys. So all seven checkboxes read **false**, and `IJ.setupDialog`'s
`macroOptions!=null` arm (`IJ.java:1262-1267`) took one plane of the stack rather than all
seventeen.

That arm is the one this port reaches end to end:

| | the reference's arm | a click |
| --- | --- | --- |
| `Polygon Multiplier` | 100 | 100 |
| `Draw_Wireframe` | clear | clear |
| `Shade` | clear | **ticked** |
| `Draw_Axis` | clear | **ticked** |
| `Source Background is Lighter` | clear | clear |
| `Fill Plot Background with Black` | clear | clear |
| `One Polygon Per Line` | clear | clear |
| `Smooth` | clear | **ticked** |
| the stack | one plane | all of it, or one |

With `Draw_Axis` clear there is no `drawString` anywhere in the method, and the plot is a
resize, a profile strip and 87 transparent blits. With it ticked, `drawAndLabelAxis:303` is
`ip2.drawString(s, …)` and the row stops.

**So the row refuses a click and reproduces its own reference.** Every other
`NeedsMechanism` row in this tree refuses a row whose reference it also cannot produce;
this is the first where the two come apart, and the reason is a property of the harness's
options string rather than of the class.

## 3. `Blitter.COPY_TRANSPARENT` had no caller and now has one

`ij1/blitter.py` has refused `COPY_INVERTED` and `COPY_TRANSPARENT` on all four blitters
since [#86](https://github.com/aseeber/PyFiji/issues/86), on a stated reason:
`ImageCalculator.getBlitterMode` (`:290-308`) returns thirteen of the fifteen constants and
never those two, the four blitters answer them four different ways, and *"`blit` raises for
both rather than guessing which of the four a future caller wants; `Edit ▸ Paste`,
`ImageMath` and `Toolbar`'s brush are the callers that would settle it."*

`SurfacePlotter.makeSurfacePlot:221` is a caller, it is none of those three, and it is not
an edge:

    ip2.copyBits(ipProfile, ixstart, iystart-ybase, Blitter.COPY_TRANSPARENT);

once per row of the resized selection — 87 times at the shipped multiplier — on **every**
arm of the method. `ip2` is a `ByteProcessor` throughout that loop, so the arm it settles is
`ByteBlitter`'s and only `ByteBlitter`'s: `blitter.BYTE_REFUSED` is now `COPY_INVERTED`
alone and the other three blitters still refuse both. Seven of the eight cells stay
unevidenced.

**`Edit ▸ Paste Control...` was already a door to the *constant* and is not a caller of the
*arm*.** `paste_controller.TRANSFER_MODES` item 3 selects `COPY_TRANSPARENT` into
`Roi.pasteMode`, and the blit that would consume it was `ImagePlus.paste`, which refused
under `a floating paste selection`. A mode a row can select and no row can execute is not
evidence about the arithmetic — which is why that row's comment did not retire this
refusal and `:221` does.

**[#527](https://github.com/aseeber/PyFiji/issues/527) built that consumer and the seven
cells are still unevidenced**, which is this paragraph's rule holding where it is hardest.
`ImagePlus.paste`'s macro arm reads `Roi.getCurrentPasteMode()` at `ImagePlus.java:2972` and
hands it to `copyBits` at `:2979`, so *Transparent-white* plus a 16-bit, 32-bit or RGB image
now meets `SHORT_REFUSED`, `FLOAT_REFUSED` or `COLOR_REFUSED` at run time rather than in a
sentence. What it still does not meet is a **measurement**: no committed cell drives
`Edit ▸ Paste` with a mode other than `Blitter.COPY`, so a row can now select *and execute*
one of these and the thing it would execute is PyFiji's refusal. *An arm is built when a row
reaches it* needs *reaches* to mean a row whose answer somebody wrote down.

**And the arm is the whole of how the plot occludes itself.** There is no depth test
anywhere in this class. `clearAboveProfile` writes 255 above each column's profile value,
255 is `ByteBlitter`'s default `transparent` (`ByteBlitter.java:10`), and the blit leaves
the destination alone wherever the strip is white. `:196-197`'s unshaded fill is **254**
and not 255 for exactly that reason: a flat-255 strip would copy nothing and the plot would
come out blank.

## 4. The plot's size is a fact about the dialog and not about the image

    polygons     = (int)(plotWidth*(polygonMultiplier/100.0)/4)
    xinc         = 0.8*plotWidth*sin(angle)/polygons
    windowWidth  = (int)(plotWidth + polygons*|xinc| + 20.0)

`polygons` cancels. So `windowWidth` is `plotWidth + 0.8*plotWidth*|sin 35°| + 20` whatever
the multiplier is, whatever the selection is, and whatever `One Polygon Per Line` does to
`polygons` — and `windowHeight` is the same shape. Measured over the reference's `geometry`
group: **45 cells, one value each.**

| | no axis | with axis |
| --- | --: | --: |
| width | 530 | 610 |
| height | 585 | 605 |

That is why ADR 0014's 64x64 and 96x64 specimens produced the same `img.w` and `img.h` on a
running Fiji. The selection decides the *content*, through `:145`'s resize to
`plotWidth x polygons`, and nothing else. `plotWidth` is the one input that would move it
and it has no widget: `:98-99` are two commented-out `addNumericField` calls.

## 5. The flag `:145` does not drop, and why it costs nothing

`:144` is `ip.setInterpolate(!oneToOne)` and `:145` replaces `ip` with `ip.resize(...)`,
which reads like the flag is thrown away one statement after it is set. **It is not.**
`ByteProcessor.createProcessor:141` is `ip2.setInterpolationMethod(interpolationMethod)`
and `setInterpolationMethod:1004` assigns `interpolate` with it, so `:216`'s `getLine`
takes `ImageProcessor.java:1126-1130`'s interpolated arm on the shipped default.

This was written the wrong way round first, and the reference is what corrected it: the
`line` group's `resize_flag` case records `true` on both sides of a resize.

**It cannot tell.** `getLine(0, row, width-1, row)` makes `n` exactly `width-1` and `xinc`
exactly 1.0, so every sample lands on an integer coordinate where the bilinear gather is
the pixel itself. Measured two ways: the reference's `row0`, `row3` and `point` cases are
identical cell for cell between the two arms and its `diag` case is not, and
`tests/test_surface_plotter.py` drives all 87 rows of the harness arm's own resized
selection through both and gets the same numbers.

`image_processor.get_line` carries the flag as a parameter, because ADR 0007's `Plane` has
no field for it — and `Plane.create_processor`'s docstring, which used to end *"PyFiji has
no interpolation, so it is absent rather than stubbed"*, now says which line of ij1 that
absence is about.

**One more thing the same case fixed.** `rx += xinc` is a running sum and not `x1 + i*xinc`
(`:1128-1129`), and the two part company in the last bits: the reference's `diag` case ends
`45.99999999999994` where the multiplied form gives `46.0`. `get_line` accumulates.

## 6. Two font metrics in four lines, and one is the wrong processor's

`:264` sets `SansSerif PLAIN 14` on **`ip2`**, the plot. Four lines later:

    w =  ip.getFontMetrics().stringWidth(s);      // :301 -- ip, the resized selection
    h =  ip.getFontMetrics().getHeight();         // :302
    ip2.drawString(s, (int) p1x-18-w, …);          // :303 -- the maximum label
    s = …;
    w =  ip2.getFontMetrics().stringWidth(s);     // :305 -- ip2, the plot

`ip` never had a font, so its `getFontMetrics` answers `ImageProcessor.font`'s default,
`IJ.font12`. Measured in the `metrics` group: `255.0` is **31 px** at 12 and **36 px** at
14, so the maximum and minimum labels are left-aligned five pixels apart on a default 8-bit
click. `:302`'s height is read from the same wrong processor and used for **both** labels.

Recorded rather than repaired. A transcription that tidied `:301` would have to decide
about `:302` as well, and neither is this port's decision to take. Both statements are below
the refusal, so nothing here reaches the pixels.

## 7. Why `MENU_GAPS` names the rasteriser and not the message box

**Decision.** The row's refusal is `ImageProcessor.drawString` —
`java.awt.Graphics2D's own rasterisation` — reached at `drawAndLabelAxis:303`.

**The alternative, and it is real.** `run:57` is `IJ.setupDialog(img, 0)`, and
`ij1/ij.py`'s `setup_dialog` already refuses that by name when a **stack** is in front:
*"a click with a N-slice stack in front reaches `IJ.setupDialog`'s `YesNoCancelDialog`
(`IJ.java:1271-1272`) … a modal three-button message box PyFiji has no host for."* On that
input the message box is met **first**, thirty statements above the axis.
([#620](https://github.com/aseeber/PyFiji/issues/620) built the box, so the quoted
refusal is gone and the click gets ij1's question instead; what it meets first is now an
*answer*, and `NOT_TRANSCRIBED["stacks"]` is re-filed onto `run:63-82`, one statement
later. The reading below about *which* input the reference cell was taken on is
unchanged.) Both ADR 0014
specimens are stacks, so the row's own reference cell was taken on exactly the input where
the other answer would be right.

**Why the rasteriser wins.** `MENU_GAPS` carries one sentence and
`tests/test_command_registry.py::test_the_patterns_are_disjoint_over_every_live_refusal`
requires it to match exactly one `MECHANISM_NAMES` entry, so the choice is forced. The
rasteriser is owed on **every** input a click can present; the message box is owed on some.
A single-plane image takes `IJ.java:1293`'s return and goes straight on to the axis, and
`Draw_Axis` is ticked in the shipped defaults, so there is no front image that reaches the
plot and not the label. `surface_plotter.NOT_TRANSCRIBED["stacks"]` names the other site
and points at `ij1/ij.py`'s sentence rather than restating it, which is why it matches no
`MECHANISM_NAMES` entry of its own.

**What would overturn it.** If `ij1/ij.py`'s `setup_dialog` refusal were paid — a modal
message box lands — this row's sentence does not change, because the rasteriser is still
between the click and the plot. If instead the **rasteriser** lands first, this row's
`MENU_GAPS` entry has to become the message box's, because a stack in front would then be
the only thing stopping it. So the order the two mechanisms are paid in decides whether
this entry moves, and a reader can check which is next off
`tools/command_survey.py --pane mechanism`.

**What is committed to it.** `surface_plotter.MENU_GAPS`, the three-key
`NOT_TRANSCRIBED`, `surface_plotter_survey.GATED`'s three cases,
`tests/test_command_registry.py`'s refusal queue at 133, `tests/test_menus.py`'s
`- len(surface_plotter.MENU_GAPS)` term, and `mechanism_reach`'s label count for
`java.awt.Graphics2D's own rasterisation`, which goes from two to three.

## 8. The first `drawString` this class executes is the one that does nothing

`drawAndLabelAxis` draws the **z axis** first (`:279`), and its caption is
`cal.getValueUnit()` — `Gray Value` on an uncalibrated image, which `:276-277` rewrites to
the empty string. `drawAxis` hands that to the `drawString` helper at `:349`, which builds a
scratch processor at `:390` and calls `ipText.drawString("", …)` at `:396`. And
`ImageProcessor.drawString(String)` is

    if (s==null || s.equals("")) return;                       ImageProcessor.java:1426

a guard **above** `setupFontMetrics`. Nothing is rasterised and nothing is owed.

The degeneracy goes further than the guard. For an empty string `w` is 0, so `r` is `h/2`,
`aBaseR` is `acos(0)`, and `ipH` — twice `|r·sin(0)|` — is **0**: a zero-row
`ByteProcessor`, which `:362`'s blit then declines through `Rectangle.intersects`. So
`draw_axis` and `_label_box` are transcribed in full rather than named, because the row
executes both, once, before it stops.

That ordering is also why `drawAxis`'s own `setTransparentColor` is transcribed: `:358`
picks the **opposite** colour to the ink and `ByteBlitter.setTransparentColor:20-22` runs
it through `ip.getBestIndex(c)`, which is `image_processor.best_index`. It is the one site
in the class that does not take `blitter.DEFAULT_TRANSPARENT`.

## 9. `trimPlot` measures a crop and throws it away

`:420-434`, reached only when `img.getStackSize()==1` (`:257`) — so neither ADR 0014
specimen reaches it, which is what makes 585 the untrimmed height and the two cells
comparable at all.

Two details decide it, and the reference's `trim` group drives both:

* the labelled break leaves `trim` at **`y-5`**, five rows *above* the first non-background
  pixel, and the loop's fall-through value is `maxTrim-5`;
* the guard is **`if (trim>10)`**, not `if (trim>0)`.

So a plot whose top band is entirely background is cropped by `ybase-5`; one with ink in
row 0 computes `-5` and is not cropped; and one with ink in row 12 computes **7**, which the
guard discards. A plot can therefore carry up to ten rows of blank band this method found
and declined to remove.

## 10. What the `static-writers` census does not carry

`docs/wayfinder/static-writers.tsv:25-27` records three of this class's ten statics moving
under the harness's arm — `showAxis`, `showGrayscale` and `smooth`, each `true -> false` —
and calls all three *"confined to its own row"*, which is right: nothing else in ij1 reads a
`SurfacePlotter` static.

**`firstTime` is not in that census and is a fourth writer.** `:49-52` is a latch that reads
the image and writes a static: on the very first click of a session an inverted LUT sets
`whiteBackground` true, and every click after it keeps whatever the last dialog left. The
census does not carry it because the harness's arm writes `false` into a static that starts
`true` before the sweep's first row — so the write is real, it outlives the row, and it is
invisible to a census keyed on *what this row changed*.

## 11. Verification

```
.venv/Scripts/python.exe tools/surface_plotter_survey.py --measure    # jjs, neither lock
.venv/Scripts/python.exe tools/surface_plotter_survey.py --compare
.venv/Scripts/python.exe -m pytest tests/test_surface_plotter.py
.venv/Scripts/python.exe .claude/ralph/destination_check.py 407
```

`--measure` takes about four seconds and launches no Fiji;
`docs/wayfinder/fiji-locks.md` §3 classifies its oracle as **neither** and says why.
Read the test count off `pytest`, not off this document.
