# `ImageProcessor.drawString`, and the row it freed

[#563](https://github.com/aseeber/PyFiji/issues/563). Everything here was measured under
`jjs` with `ij-1.54p.jar` on the classpath — technique 3 in `docs/agents/measuring.md`, no
Fiji running, no window shown, no preference read.

## 0. The one-sentence finding

**Java2D's glyph coverage does not have to be computed, it has to be measured** — and once
it is, `drawString` reproduces ij1 exactly: 1,536 of 1,536 rows of
`drawstring-reference.tsv`, and 2,380 of 2,380 cells of `surface-plotter-reference.tsv`
including the three the gate had been holding since #407.

That reading was available at #335 and nobody took it. The standing refusal —
*"Java2D's antialiased coverage is 32 distinct colours per glyph edge, so this is a
measured-reference problem, not a formula"* (`raster_painter.py:67-77`) — was **right about
the arithmetic and wrong about the obligation**. It is the same sentence
`font_advances.txt`'s header had already written for advances three hundred tickets
earlier: *a table and not a formula, and that is the finding*.

## 1. Three tables, and the third is this one

| | what it is | rows | ticket |
|---|---|---|---|
| `src/pyfiji/ij1/font_advances.txt` | how far the pen moves | 38 | #18 |
| `src/pyfiji/ij1/glyph_ink.txt` | the box the ink lands in | 76 | #378 |
| **`src/pyfiji/ij1/glyph_pixels.txt`** | **which pixels inside that box are inked, and by how much** | **20** | **#563**, #571 |
| `src/pyfiji/ij1/text_blend.txt` | how a coverage level and a background make a pixel | 20 | #563 |

**The domain is narrower than its two siblings and that is deliberate.** A box is four
integers; a glyph's pixels are up to three coverage levels per pixel of that box, so the
asset is three orders of magnitude larger and the grid is the sizes the rows that actually
*rasterise* text reach: 12 (`HistogramPlot.java:34`), 14 (`SurfacePlotter.java:15`), 18
(`StackLabeler`'s shipped default), 9 (the overlay size) — and **15**, added by
[#571](https://github.com/aseeber/PyFiji/issues/571).
`fonts.glyph_pixels` answers `None` outside it and the caller raises, which is #18's rule —
a missing row is not the nearest one. It is the **one** place in `fonts.py` where the three
tables do not answer together, and `tests/test_drawstring.py` asserts the edge in both
directions, using sizes 10, 13 and 24 as the probe because the two older tables have them.

**The fifth size is a correction to how the first four were chosen, and it is the one
reading in this section worth carrying forward.** Four of the five came off a *field
declaration* — `StackLabeler.java:19` is `private static int fontSize = 18`, so 18 went in
the grid. But `showDialog:50-55` reseeds `x`, `y` and `fontSize` off
`imp.getProcessor().getRoi()` whenever the selection is smaller than the image, and
`command-effects.tsv:191` — the only committed evidence of what that row puts on a pixel —
sets `roi=32,32,16,16` on both specimens. `(int)((16 - 1.10526)/0.934211)` is **15**. So the
grid covered every size that row can be configured to draw at except the one its own
reference drives, and the atlas was one row short of a landing that looked like wiring.
A size belongs in this table when a **committed cell** draws at it, not when a field
initialiser mentions it.

Re-running the oracle with the fifth size added also re-wrote the four that were already
there, **byte for byte** — checked by running `--measure` once with the grid unchanged
before editing it, and finding `git diff` empty. `text_blend.txt` did not move either: 15 px
introduces no coverage level the other four had not already found, which is the level set
being the rasterizer's rather than a size's.

## 2. The assumption the ticket said to test first, and it holds

> *"If Java2D at integer origins composites glyphs independently, as it should with
> fractional metrics off, then a glyph atlas plus the advances reproduces any string.
> **Test that assumption first.**"*

Tested, twice, and it was not safe to assume. `glyph_ink.txt` had measured it for the
**boxes**; this is the stronger claim about **pixels**, and the antialiased arm resolves to
`VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:26`) — an LCD filter kernel spans its
neighbours, so adjacent glyphs could have bled where the boxes did not.

- A scratch probe over 4 fonts × 2 antialiasing settings × 13 strings: **0 differing
  pixels in 104 cases**, and `getStringWidth == sum(charWidth)` in all 104.
- The shipped `decompose` group, 2,400 random strings over the whole grid: **0 differing**
  (`glyph-pixels-env.tsv`).
- And specifically on the strings the port first failed — `Wj`, `AVWAWA`, `Bin Width: 1`
  at size 9, where glyph boxes overlap — **0 differing**. That mattered: it ruled out
  "Java2D merges overlapping coverage before blending" and sent the search somewhere else.

## 3. What the coverage actually is: eight levels, and one of them is invisible

Java2D hands out no coverage, so it is recovered from what a glyph draws. Rendering one
glyph over all 256 backgrounds gives every subpixel a 256-long curve, and the number of
**distinct curves** is the number of levels the rasteriser can emit:

    antialiasing off :  2 levels          — a hard binary stencil
    antialiasing on  :  8 levels          — 3 bits, not 8

Two is itself a finding: it is why `drawString2`'s non-antialiased arm can be reproduced as
an **OR** over glyph masks rather than a composite, since level 0 is the identity and a
later glyph's blank subpixel cannot rub out an earlier glyph's ink.

### The faintest level composites over white to white

**This cost a run and it is the sharpest thing in the ticket.** The obvious key for the
atlas is *what the glyph draws over a white background*, and it is wrong: the faintest
non-zero level leaves 255 over 255 — exactly what no coverage does — so a white key
silently merges it into level 0 and the atlas loses it.

It is not invisible everywhere. Over a background of 200 that same level leaves **199**.

Which is how it was caught, and only because the grading staged a **two-tone** background:
`drawString` reproduced every pixel of every string drawn on white and was out by one on
the single row of each box that crossed onto the grey band. A white-only grading set would
have gone green and shipped an atlas missing a level.

**The evidence was on the bench and unread.** The scratch probe that preceded the shipped
script counted *eight* levels, by keying on the whole 256-long curve. The first version of
the shipped script keyed on white and counted *seven*. The missing one is exactly this, and
**the disagreement between the two counts was the finding** — sitting in two console dumps
twenty minutes apart, unremarked.

So the script now classifies subpixels at nine backgrounds, **searches** for a separating
background rather than assuming one, and writes it into the asset:

    keyBackground   254  antialiased
                    255  not

`fonts.text_blend_key_background` is the readable end, and the two differ by exactly the
level white cannot see.

### The blend is a table, and no power law fits it

`drawString2`'s antialiased arm composites the glyph over the **cropped destination**
(`:1458-1462`), so reproducing it needs the arithmetic as well as the coverage. Java2D
gamma-corrects LCD text, so the blend is not linear in the background: a sweep of gamma from
1.0 to 2.2 left a worst residual of **4** at every gamma tried. `text_blend.txt` ships
values.

Two properties make the table small enough to ship:

- **Two foregrounds are the whole domain**, because two are what the rows draw: black
  (`HistogramPlot.java:242`, `SurfacePlotter.java:266`, `:394`) and white
  (`SurfacePlotter.java:268`, the *Fill Plot Background with Black* arm). A grey is
  unmeasured and `fonts.text_blend` answers `None` for it.
- **The blend is per-channel independent** — measured, 0 of 23,040 subpixels differ when a
  table built from grey backgrounds is used to predict eight coloured ones. So one 256-entry
  row per level serves a destination of any colour, which is what lets the Surface Plot's
  text land on a pseudo-coloured plot.

## 4. `drawString`'s two arms are two different mechanisms

| | `:1455-1474` antialiased | `:1477-1495` otherwise |
|---|---|---|
| taken when | `antialiasedText && cxx>=0 && cy-h>=0` | otherwise |
| what it is | composites coverage over the cropped destination | a **binary stencil** handed to `fill` |
| ink | the `java.awt.Color` (`drawingColor`), black or white here | the processor's own fill value, any colour |
| needs the blend | yes | no |

**The width does not follow the arm, and that is the subtlety that cost 116 rows.** `w`
comes from `getStringWidth`, which measures through the processor's `fontMetrics` and so
moves with `antialiasedText`. The rendering does not: the fallback arm builds its own
`Graphics2D` and calls `Java2.setAntialiasedText(g, false)` at `:1477` **whatever the flag
says**. So a string that lands there draws non-antialiased glyphs inside a box measured with
the antialiased metrics.

Reading one atlas for both was wrong on every right-justified string whose box starts left
of the origin — 116 rows of the reference, and **none** of the left-justified ones, because
that is exactly the set `:1455`'s `cxx>=0` sends down there. A grading set without right
justification would have shipped it.

## 5. The space inks nothing here and has a box in the sibling table

`glyph_ink.txt`'s docstring records **0** empty boxes over 17,024 code points —
`GlyphVector.getPixelBounds(" ")` comes back `(-1, 2)` at BOLD 14 antialiased. The
rasterised space puts down **no pixel at all**.

Both are true and neither is a defect. A pixel *bounds* is the glyph vector's idea of its
box; this atlas is what `drawString` actually inks. The consequence a caller sees is that a
trailing space widens `getStringWidth` and draws nothing.

## 6. The landing row, and why it is not the one the ticket named

The ticket nominated `Histogram`. It was not the cheapest of the five and the gap was not
close: beyond `drawString`, that row needed the two histogram classes transcribed (1,110
Java lines), a Qt window subclass, `IJ.d2s(n, dp, sigDigits)`,
`ImagePlus.getStatistics` honouring its bin arguments, and `ImageStatistics.histYMax` —
**2,300 to 3,200 new lines**, measured against this repo's own Java-to-Python ratio.

**[#569](https://github.com/aseeber/PyFiji/issues/569) paid it and the estimate was
high**, which is worth recording beside the one #571 found was *low*: the landing is about
1,500 new lines, because only **one** of `HistogramWindow`'s seven constructors is on the
row's path — `HistogramPlot.show:371` hands over a plot that has already drawn itself, so
the window copies eleven fields and draws nothing. The ~~250 lines~~ of its own duplicate of
the drawing are what `Analyze ▸ Distribution...` ~~still waits on~~ — built at
[#598](https://github.com/aseeber/PyFiji/issues/598), where the duplicate turned out to be
`:252-500` rather than `:252-434` and to fork from the original in **seven** sites rather
than three (`histogram-rows.md` §11). A cost taken off a class's
**line count** was wrong in the same way `#571` found a cost taken off a refusal's
**statement number** was: neither says which of the class's doors the row opens.

The one thing in that paragraph that held exactly: the row still stops on any stack of
more than one slice (`ij.gui.YesNoCancelDialog`) **when it is clicked by hand** — a
*refusal* until [#620](https://github.com/aseeber/PyFiji/issues/620) built the box and a
**question with three answers** since, one of which (`DONE`) stops the row at the same
statement. A driven
click carries a macro options string and takes `setupDialog:164` instead, which is the arm
`command-effects.tsv:356` recorded and the arm `classify_row` grades.

`Surface Plot...` was **one statement** from running, with every other arm already
reproducing both committed digests. So it is the landing row, and the ticket's acceptance
criterion is *at least one label named above*.

### The five labels are not one mechanism

This is worth more than the row. The queue entry
`java.awt.Graphics2D's own rasterisation` had three labels and keeps two, and the two it
keeps want **different work**:

| label | reaches | antialiasing |
|---|---|---|
| `Surface Plot...` | `ImageProcessor.drawString` | `LCD_HRGB` — **paid** |
| `Label...` | `ImageProcessor.drawString` | `LCD_HRGB` — **paid at #571**, and it was *not* one statement |
| `Show LUT` | a raw `Graphics2D` from `IJ.getInstance().createImage(...)` | `VALUE_TEXT_ANTIALIAS_ON` — **greyscale** |

`ij.plugin.filter.LutViewer` never calls `ImageProcessor.drawString`. `:36` takes a `Graphics2D`
off an AWT `Image` the ImageJ frame made, `:50` sets `KEY_TEXT_ANTIALIASING` to the
**greyscale** value, and `:116-118` draws its three strings straight onto it — with `drawRect`,
768 `drawLine`s and a colour bar in between. So it
needs a live ImageJ frame, a different antialiasing mode, and a `Graphics2D` surface this
port reaches through `pyfiji/raster_painter.py` rather than through a `Plane`.

The name is still right — #335 named the *rasterisation* and not a class, deliberately — and
a queue keyed by a name cannot say that the labels under it want different work. After #571
the entry keeps **one** label, `Show LUT`, and it is the one that wants the greyscale mode.

> **The entry is gone as of [#622](https://github.com/aseeber/PyFiji/issues/622), and this
> table is why it could go.** The row above the line — *`Show LUT` reaches a raw
> `Graphics2D` and wants `VALUE_TEXT_ANTIALIAS_ON`* — was right and was read as a statement
> about the *surface*. It is also a statement about the **hints**, and the second reading
> is the one that pays: a `Graphics2D` on which only `KEY_TEXT_ANTIALIASING` is set keeps
> `VALUE_ANTIALIAS_OFF` for its shapes, and `flatten-reference.tsv`'s un-antialiased column
> is two colours for all eleven primitives. So the `drawRect`, the 768 `drawLine`s and the
> colour bar in between were never the obstacle; `ij1/lut_viewer.py` draws them through
> `pyfiji/raster_painter.py` and stops at `:116`. The row re-files onto
> `Java2D's antialiased coverage`, whose own labels resolve their hints the opposite way
> round and land on the same greyscale rasteriser. A live ImageJ frame is not needed
> either: `:48`'s `createImage` is a raster, and what it starts as is read off the JDK in
> `lut_viewer.CREATED_IMAGE_PIXEL`.

**And *one statement away* was wrong about `Label...`, which is the useful half of this
table.** The column was reading what the row *stops at*, and a refusal's statement number is
not a price: #571 paid four more things — a fifth atlas size (above), `drawLabel:202-219`'s
contrast-and-frame block, a defect in `image_processor.color_value`'s transcription of
`ShortProcessor.setColor:990`, and `ImagePlus.convertIndexToPosition`. What a queue can see
is where a row stops; what it costs is everything between there and the end of the method,
and `drawLabel` had fifty lines left.

`Histogram` and `Distribution...` sit on `ij.gui.HistogramWindow`, a different entry, and
both go through `ImageProcessor.drawString` at SansSerif PLAIN 12 with
`setAntialiasedText(true)` on a `ColorProcessor` (`HistogramPlot.java:285-287`) — so the
atlas covers them and the window is what is left.

## 7. Four defects the landing found, three of them older than it

**`FontMetrics.stringWidth` is not `ImageProcessor.getStringWidth`.** `SurfacePlotter` asks
`ip.getFontMetrics().stringWidth(s)` at all six of its width sites; `getStringWidth` takes
the larger of the advance sum and the ink box. Building the class on the wrong one put all
four captions **one pixel left** of ij1's, on every row of the axis reference, because
`:303` and `:306` place the label at `p1x - 18 - w`. Three of the six sites assign a local
nothing reads, and they are called anyway: a width that cannot be measured has to raise where
ij1 would have measured it.

**`ColorBlitter`'s copy block listed two of ij1's three copy modes.**
`ColorBlitter.java:56` is `COPY || COPY_TRANSPARENT || COPY_ZERO_TRANSPARENT`; PyFiji's
branch had two, which was consistent while `COLOR_REFUSED` declined the third and became a
**silent wrong answer** the moment it did not — the mode fell past the block, matched none of
the arithmetic arms, and left through the trailing `return` having drawn nothing. No
exception, no refusal, a blit that did not happen. *Taking a mode out of a `*_REFUSED` tuple
is two edits, and the second is in a branch that reads as unrelated.*

**`ColorBlitter.copyBits:38-47`'s `ByteProcessor` arm was documented unreachable.**
`ColorProcessor.copyBits` converts its source before building a blitter (`:623`), so no path
*through a processor* hands this one a `ByteProcessor` — and `SurfacePlotter.drawAxis:349-362`
builds the blitter itself and hands it the scratch processor its own `drawString` drew into,
which is a `ByteProcessor` whatever the destination is. It maps through the colour model
**without** scaling by the display range, which is what separates it from `convertToRGB` —
and **no committed cell distinguishes the two**, because the scratch processor this row
hands over is `0..255` by construction, so the arm is transcribed from `:38-47` rather than
chosen and that is recorded rather than implied.

**The survey's digest helper was little-endian.**
`surface_plotter_reference.js`'s `bytesOf` puts an `int[]` through
`ByteBuffer.asIntBuffer()`, which is big-endian; numpy's `tobytes()` is this machine's order.
`makeSurfacePlot` converts any non-`ByteProcessor` source to 8-bit at `:132-135`, so the
**only** plot with a multi-byte pixel is the one `:252-253` converts to RGB — and
`:252-253` sits inside `if(showAxis)`, which is exactly the arm the gate covered. A helper
that agreed on 1,842 cells was wrong on the only case that could have said so, and that case
could not run. **That is the gate's cost as well as its value**: it held a measurement in
escrow and it hid a defect in the thing that would eventually read it.

## 7b. The fifth table, and the second rasteriser ([#629](https://github.com/aseeber/PyFiji/issues/629))

| | what it is | rows | ticket |
|---|---|---|---|
| **`src/pyfiji/ij1/glyph_pixels_grey.txt`** | **the same coverage under `VALUE_TEXT_ANTIALIAS_ON`** | **10** | **#629** |

`glyph_pixels.txt` is `VALUE_TEXT_ANTIALIAS_LCD_HRGB`, which is what
`ij.util.Java2.setAntialiasedText` sets (`Java2.java:26`) and therefore what every caller of
`ImageProcessor.drawString` gets. Two rows reach Java2D's text through a `Graphics2D`
instead and never touch that helper — `LutViewer.java:50` names the greyscale value, and
`ImagePlus.flatten:3233` sets `KEY_ANTIALIASING` ON and leaves the text hint deferring to
it. **Measured, those two settings give 0 differing pixels of 1,658,880**, so they are one
rasteriser and this is one table.

Four things came out of that round, and only the first was asked for.

**1. Coverage is a byte, not a level index.** The LCD rasteriser emits 8 distinct coverage
curves, so one base-36 digit indexes a row of `text_blend.txt`. The greyscale one emits 253
distinct values over the probe set, which no single character can index — so this asset
carries two hex digits per pixel and has no blend table at all.

**2. The blend is a formula, which is `text_blend.txt`'s own finding inverted.** That header
says *a table and not a formula* because Java2D gamma-corrects LCD text and no power law
fits. Greyscale does not gamma-correct, and the rule is libawt's `MultiplyAlpha` applied
twice and summed — `SrcOver` over premultiplied operands:

    MUL8(x, y) = (x*y + 127) / 255      integer
    out        = MUL8(fg, a) + MUL8(bg, 255 - a)

It is **not** a rounded interpolation. Four candidates were evaluated over 35,389,440
(coverage, background, channel) cells at four inks and every background 0..255, and
`round(bg + (fg-bg)*a/255)`, Python's half-to-even on the same expression, the truncating
integer form and the `>> 8` approximation are each out by **one** somewhere — at coverage 19
over a background of 1 with a mid-grey ink, which is a cell a glyph's edge is made of.

**3. The decoding background is black and the ink is white, which is not the obvious way
round.** `glyph_pixels.txt` decodes over 254 because its faintest level composites over 255
to 255 and is lost. Here a glyph drawn white on black leaves `255*a/255` under every
candidate above — an exact integer with nothing to round — so the coverage comes back
whatever the compositing rule turns out to be. The first draft of
`tools/glyph_grey_reference.js` recovered black-on-white and **every blend candidate came
back with a residual of 1**, not because the blend is non-linear but because the coverage it
was fed had rounded. The asset records `blend.coverRoundTrip` at 0 over 11,520 probe pixels
so that the two recoveries agreeing is a measurement rather than a paragraph.

**4. The LCD hint is only LCD on an opaque surface.** `SurfaceData.canRenderLCDText`
requires `Transparency.OPAQUE`, so on a `TYPE_INT_ARGB` image `SunGraphics2D.getTextPipe`
falls back to the greyscale renderer without saying so: measured, `VALUE_TEXT_ANTIALIAS_LCD_HRGB`
differs from `VALUE_TEXT_ANTIALIAS_ON` in **0** pixels there and **47,230** on a
`TYPE_INT_RGB`, 39,420 of those with their three channels disagreeing.
`ImagePlus.flatten:3231` makes exactly a `TYPE_INT_ARGB` — so **no overlay element drawn
through `flatten` can be sub-pixel text whatever hint its own drawing code sets**, and
`glyph_pixels.txt` is unreachable from there however the call gets made. The first draft of
the reference measured the LCD arm on `TYPE_INT_ARGB` only, reported 0 differing pixels, and
that reads as *the two rasterisers agree*. It is the opposite, and it is the kind of
agreement a measurement can manufacture by asking on the wrong surface.

## 8. Declared and not paid

- ~~**`Show LUT`** — a different rasteriser and a different antialiasing mode; §6.~~
  **It runs** ([#629](https://github.com/aseeber/PyFiji/issues/629)), through the fifth
  table in §7b: three strings at SansSerif PLAIN 12 black on white, drawn by
  `pyfiji/raster_painter.py` and graded by `command-effects.tsv:173`'s whole-picture digest
  on both specimens.
- **`Calibration Bar...`** — the same rasteriser, and it is no longer what that row waits
  on. `ImageCanvas.java:418-419` forks a `TextRoi` out of the overlay walk into
  `TextRoi.drawText`, and ADR 0007 §6's one-Roi-with-a-subtype leaves nowhere to put the
  override; `ij.gui.TextRoi.drawText` is the queue entry.
- ~~**`Histogram`, `Distribution...`** — `ij.gui.HistogramWindow`, a different queue entry;
  the cost is in §6.~~ **Both run** ([#569](https://github.com/aseeber/PyFiji/issues/569),
  [#598](https://github.com/aseeber/PyFiji/issues/598)), and the atlas covered them: eleven
  captions at SansSerif PLAIN 12 on the second row, drawn out of `glyph_pixels.txt` and
  graded by `command-effects.tsv:350`'s whole-canvas digest. The queue entry is retired.
- **Sizes outside 9, 12, 14, 15 and 18**, and **styles outside PLAIN and BOLD**, and **families
  outside SansSerif**, and **ink colours outside black and white**. Each answers `None` and
  raises by name; `tools/glyph_pixels_reference.js` is what would widen any of them.
- **`SurfacePlotter`'s stack arm** — `NOT_TRANSCRIBED["stacks"]`, `ij.gui.YesNoCancelDialog`
  through `ij1/ij.py`'s own refusal, unchanged by this ticket.
- **The `gui.scale` axis.** Every size here is `Prefs.getGuiScale() == 1.0`, which ADR 0001
  pins. A scaled Fiji asks for sizes this atlas has no row for, and would get a refusal
  naming the asset rather than a wrong glyph.

No launch, no desktop lock, no capture. Five `jjs` rounds: the atlas, the axis reference,
the per-channel blend probe, and #629's two — the greyscale atlas
(`tools/glyph_grey_reference.js`) and `Show LUT`'s whole picture
(`tools/lut_picture_reference.js`).
