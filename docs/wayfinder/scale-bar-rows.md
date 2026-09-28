# `Analyze ▸ Tools ▸ Scale Bar...`

[#378](https://github.com/aseeber/PyFiji/issues/378). One row, backed by
`ij.plugin.ScaleBar`, specimen-dependent tier.

Every line number is `build/ij1src/ImageJ-1.54p/ij/plugin/ScaleBar.java` unless it says
otherwise. The measurements are `docs/wayfinder/scale-bar-reference.tsv` — 4,985 cells over
294 cases, taken by ij1 itself under `jjs -cp ij-1.54p.jar` with no Fiji running, no window
shown and no preference read — and `docs/wayfinder/glyph-ink-env.tsv`.
`tools/scale_bar_survey.py --compare` is the instrument; `tests/test_scale_bar.py` is the
ratchet, and it runs on a box with no Fiji because the reference is committed.

**PyFiji agrees with ij1 on all 4,985.**

---

## 1. Two defects, and measuring inverts which one costs anything

The class has two. The one a reader notices first is free; the one nobody notices throws a
field away on every click.

### 1.1 `"SanSerif"` — a family Java does not have, at both of its sites

    :296   String face = config.serifFont?"Serif":"SanSerif";     createScaleBarOverlay
    :424   String font = config.serifFont?"Serif":"SanSerif";     updateFont

One `s` short. `new Font("SanSerif", …).getFamily()` answers **`Dialog`**, because
`java.awt.Font` sends an unrecognised name to the default family — so every non-serif scale
bar ImageJ has ever drawn was laid out in the default font rather than in the sans one.

**Measured, it costs nothing on the pinned target.** The `typo` group asks
`ImageProcessor.getStringWidth` under both spellings over 144 (size, style, label)
combinations — every size `src/pyfiji/ij1/font_advances.txt` carries, both styles, twelve
labels — and the answer is **0 differing cells**. `dialog.plain.alphabetic` and
`sansserif.plain.alphabetic` are both `Arial` in the JDK's own Windows font configuration
(ADR 0003, `ij1/fonts.py`), so the two logical fonts have the same alphabetic face and the
same metrics.

That is measured through the *width* rather than through the font configuration on purpose.
The configuration says which face draws the glyphs; what lays a scale bar out is the number
`getStringWidth` returns, and those are two questions that could have parted company.

`ij1/scale_bar.py` spells the typo. A transcription that silently fixed it would be asserting
the measurement rather than recording it, and `fonts.resolve_family` is where the rule that
makes the fix unnecessary lives.

### 1.2 `updateFrom` writes a constant where its fifteen neighbours read the model

`ScaleBarConfiguration.updateFrom` (`:797-814`) is sixteen assignments, one per field:

    :798   this.showHorizontal = model.showHorizontal;
    …
    :804   this.barThicknessInPixels = model.barThicknessInPixels;
    :805   this.location = locations[LOWER_RIGHT];          ← not model.location
    :806   this.color = model.color;
    …
    :813   this.labelAll = model.labelAll;

**Location is the one field of the Scale Bar dialog that cannot persist.** Choose
`Upper Left`, press OK, open the dialog again: it says `Lower Right`. Width, height,
thickness, font size, colour, background, all six checkboxes and `Label all slices` all come
back.

The method is reached from three places and the defect fires at all three:

| door | `:` | what it does | measured |
| --- | --- | --- | --- |
| the copy constructor | `:793-795` | `this.updateFrom(model)` | 15 kept, 1 lost |
| the field initialiser | `:27` | `config = new ScaleBarConfiguration(sConfig)` | `location` is `Lower Right` before `run` reads anything |
| `persistConfiguration` | `:262-264` | `sConfig.updateFrom(config)` | 15 kept, 1 lost |

The `config` and `persist` groups move **every** field of a model off its default and read
**every** field back, so what is measured is *fifteen of sixteen are kept and one is not* —
a table that would also catch a second field going the same way. `tests/test_scale_bar.py`
asserts the field is *lost*, which is the only form of assertion a later tidy-up cannot
satisfy by accident.

---

## 2. Where every horizontal coordinate comes from, and the table it needed

`getHBoxWidthInPixels:365` and `setElementsPositions:534` both call
`ip.getStringWidth(getHLabel())`, and that method is not the advance sum:

    ImageProcessor.java:1608   Rectangle2D rect = getStringBounds(s);
    ImageProcessor.java:1609   return (int)Math.max(
                                   fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
                                   rect.getX()+rect.getWidth());

ij1's own comment above it says why there are two rulers: the advance box *"often
underestimates the width"* and the pixel box *"does not include the full character width of
e.g. the '1' character"*. The second term is `font.createGlyphVector(…).getPixelBounds(…)`
(`:1617`) — the box the glyphs' **rasterized pixels** occupy.

**The ink term is the larger on 71 of the 144 combinations this row can reach.** So a port
that shipped the advance sum alone — which is what `font_advances.txt` has carried since
[#18](https://github.com/aseeber/PyFiji/issues/18) — would put the label one pixel off about
half the time and be exact on the rest. `tests/test_scale_bar.py` derives that 71; this
sentence does not.

> An earlier draft of every sentence carrying that number said **33**, taken from a scratch
> probe that had called `setFont` without then calling `setAntialiasedText` — so it measured
> sizes 9 and 12 in the non-antialiased half of a table the row never reads there.
> [#195](https://github.com/aseeber/PyFiji/issues/195)'s lesson a third time: a number is only
> as fresh as the thing that last produced it, and a probe is never that thing.

### 2.1 What makes it shippable rather than a refusal: it decomposes

A pixel box is a rasterizer's output, and #18 declined to reimplement the hinting engine for
exactly that reason. It does not have to be. The ink box of a **string** is the union of the
boxes of its **glyphs** placed at integer advances:

    inkRight(s) = max over i of (sum of advances before i) + inkRight(char i)
    inkLeft(s)  = min over i of (sum of advances before i) + inkLeft(char i)

That is a claim about this face and this rasterizer rather than a theorem, so
`tools/glyph_ink_reference.js` measures it: it rebuilds both edges from its own
per-character table for 400 random strings per row, and rebuilds the whole of
`getStringWidth` beside them.

**0 disagreements out of 30,400, on both.**

So `src/pyfiji/ij1/glyph_ink.txt` ships — the second run-time font asset in this package,
in the shape `font_advances.txt` takes and for its reason. 76 rows, one per
(style, size, antialiased), 224 code points each.

### 2.2 Antialiasing is a key of this table and of no other font table here

The glyph vector is built from `fmGraphics.getFontRenderContext()` (`:1615`), and
`setupFontMetrics` puts the antialiasing hint into that context
(`ImageProcessor.java:1411`). So the rasterized box moves with the flag where the advance
does not — measured, **all 224 code points** move at every size from 14 up.

### 2.3 A glyph with no ink at all: the branch exists and nothing reaches it

`string_pixel_bounds` skips a glyph whose box is empty, and **no entry of this table is
empty** — 0 out of 17,024, the space included. `getPixelBounds(" ")` is `(-1, 2)` at BOLD 14
antialiased and `(0, 1)` without it, so the space has ink where the letterform has none.

That inverts a claim the first draft of `fonts.glyph_ink` made in as many words. A *trailing*
space is a pixel of ink rather than none — `"12 "` is 18 px where `"12"` is 17 — which
matters here rather than in the abstract: `getHLabel:348` is
`d2s(hBarWidth, hDigits) + " " + getHUnit()`, so an image whose unit string is empty produces
exactly that trailing space. The branch stays, because it is the rasterizer's answer shape
rather than this face's, and `CONTEXT.md`'s twelfth caution is why it is written down as
unreached rather than left to be inferred.

---

## 3. The width is not a property of the font — it is a property of the image under it

`updateFont:422-428` is `setFont` then `setAntialiasedText(true)`, and the second call is the
one that decides. Three methods between them:

    setFont            if (font.getSize()>=14 || isMacOSX())      ImageProcessor.java:1572
                           antialiasedText = true;
    setAntialiasedText granted only to a ByteProcessor at getMin()==0 && getMax()==255,   :1592
                       or to a ColorProcessor; otherwise forced false
    setupFontMetrics   forced false for ShortProcessor and FloatProcessor                 :1406

So the same label in the same font measures differently depending on what is behind it. The
`bytype` group, at BOLD 14:

| processor | antialiased | `50 µm` | `WWW` | `1.5 mm` |
| --- | --- | --- | --- | --- |
| 8-bit, range 0..255 | true | 41 | 41 | 49 |
| RGB | true | 41 | 41 | 49 |
| 16-bit | false | 40 | 39 | 48 |
| 32-bit | false | 40 | 39 | 48 |
| **8-bit, range 10..200** | **false** | **40** | **39** | **48** |

The last row is the one a reading would miss. `setAntialiasedText`'s gate reads
`getMin()`/`getMax()` and not the depth, so **an 8-bit image whose contrast has been adjusted
measures as a 16-bit one does** — and the bar moves with it, because `hText.x` is centred on
that width (`:535`).

---

## 4. The geometry, and the operator that decided 202 cells

Six rectangles — `hBackground`, `hBar`, `hText`, `vBackground`, `vBar`, `vText` — over four
corner arms plus `At Selection`, measured on 8 specimens × 16 option cases.

Three details carry most of the arithmetic.

**The centring divisions are Java's `/`, which truncates toward zero.** Python's `//` floors,
and the two disagree by one on a negative numerator. `(hBoxWidth - hText.width)/2` (`:535`)
and `(vBoxHeight - vText.height)/2` (`:546`) both go negative whenever the **label is wider
than the bar it labels** — the ordinary case for a short bar on a long unit string. The first
draft of `ij1/scale_bar.py` used `//` throughout and `--compare` came back with **202
differing cells of 4,985**, every one a coordinate one pixel out. `scale_bar._jdiv` is the
operator and its docstring is the account.

**The label's height is the font *size*, not a measured height.** `getHBoxHeightInPixels:375`
is `config.fontSize` and `:376` multiplies by a bare `1.25` truncated to an int, so a label
with no descenders wastes the same space as one with them.

**The vertical label's height is a string *width*.** `getVBoxHeightInPixels:387` calls
`ip.getStringWidth(getVLabel())` and `:544` makes `vText.width` the font size — the axes are
swapped, because the label is drawn rotated.

Two smaller ones worth recording:

- `getOuterMarginSizeInPixels:406-410` is `(width + height) / 100`, a **sum**. A 1000×100
  image gets the same 11 px margin as a 100×1000 one. Under 50 px in either dimension it is
  0 and the bar touches the edge.
- `getInnerMarginSizeInPixels:416-420` pairs a horizontal box **width** with a vertical box
  **height** (`:417`) and then discards the whole computation when `bcolor` is `None`, which
  is the default — so the default bar's background box is exactly the bar.

---

## 5. What the default click does, which is not draw

`useOverlay` is **true** in the default configuration (`:785`), so an accepted dialog adds
`Roi`s to the image's overlay and touches no pixel. Measured on `cal8` with the dialog's
defaults: two ROIs, a filled white rectangle for the bar and a `TextRoi` reading `20 µm`,
both tagged `|SB|`, and the pixels byte-identical to before the click.

That is what makes the row reachable at all. The other arm,
`drawOverlayOnProcessor:614-655`, goes through `processor.drawOverlay` → `drawRoi` →
`ImageProcessor.drawString`, which is a `BufferedImage` and a `Graphics2D`
(`ImageProcessor.java:1439-1467`) and is a named absence in three modules already. It is
refused by name, and it is reached by unticking `Overlay` — or by a macro, because
`askUserConfiguration:233` forces `useOverlay` false for one.

Its 16- and 32-bit half is named separately rather than folded into that refusal, because it
is more than a dispatch: it draws into a throwaway 8-bit buffer, remaps every non-zero pixel
through the target's display range (`:648`), and — because it detects a drawn pixel by testing
`> 0` — rewrites a black fill as `Color(1,1,1)` first (`:635-637`) so that black is drawable
at all. On a 32-bit target it then writes `Float.floatToIntBits` of an **int** (`:650-651`),
so a scale bar on a float image lands on whole numbers only. All of that is arithmetic this
port could do; none of it is reachable without the rasterizer above.

---

## 6. What the row needed built beside it

Five mechanisms, and four of them outlive this row.

| mechanism | where | who else wants it |
| --- | --- | --- |
| `ImageProcessor.getStringWidth`/`getStringBounds` | `ij1/image_processor.py` | `Calibration Bar...`, `Stacks ▸ Label...` |
| `glyph_ink.txt` + `fonts.string_pixel_bounds` | `ij1/fonts.py` | the same |
| `fonts.resolve_family` | `ij1/fonts.py` | anything asking for a family ij1 misspells |
| `GenericDialog.addCheckboxGroup` | `ij1/generic_dialog.py` | any dialog with a checkbox grid |
| `GenericDialog.enableYesNoCancel` | `ij1/generic_dialog.py` | any three-answer dialog |

Two smaller ones are corrections rather than additions. `Calibration.getXUnits`/`getYUnits`
are the **plural** forms (`Calibration.java:178-185`), and `get_units` had carried
`pluralForm`'s three branches inline since #38 because it was the only caller; a scale bar
labels its horizontal bar from the first and its vertical bar from the second, so an image
with a Y unit of its own carries two different units on one bar. And `TextRoi.getText`
(`TextRoi.java:631-638`) rejoins the split array with a newline after **every** line — it is
not the string that was stored, which is 152 cells of the reference and is why
`roi.Roi.text` and `text_roi.get_text` are two different things.

`ij.gui.Roi` gains `text`, `text_font` and `angle`, for `corner_diameter`'s reason
([#123](https://github.com/aseeber/PyFiji/issues/123)): `subtype` said a decoded ROI *was*
text and nothing said what it said, which was enough while every text ROI arrived from a
`.roi` blob and was refused on the way out. This row **builds** one.

The rotation itself is not transcribed. `:336` is `vTextRoi.setAngle(90.0)`, the angle is
carried on the ROI, and `text_roi` does not transform a rotated text box — so a vertical
bar's *bar* is exact and its label's box is the unrotated one.

### 6.1 Building two widgets retired two mechanism names, and four rows moved with them

`GenericDialog.addCheckboxGroup` and `GenericDialog.enableYesNoCancel` were **declared
mechanisms** — names in `command_survey.MECHANISM_NAMES` with live refusals behind them — and
building this row's dialog built both. Four rows named them:

| row | named | what stops it now, measured |
| --- | --- | --- |
| `Analyze ▸ Set Measurements...` | `addCheckboxGroup` | 272 px of spanning cell against 190 |
| `Analyze ▸ Analyze Particles...` | `addCheckboxGroup` | 240 against 196 |
| `Edit ▸ Options ▸ Plots...` | `addCheckboxGroup` | already said so since #325 |
| `File ▸ Page Setup...` | `enableYesNoCancel` | already said so since #308 |

All four are `GridBagLayout`'s column-growth pass, which goes from **three** live refusals to
**seven**. Not one row changed bucket: each fell through to the gap its own sentence had been
pointing at underneath, and two of the four had said in as many words that *paying the widget
will not make this row work*. The other two were measured when the widget landed — the
numbers above are that measurement, taken under ij1's own advances.

**The two names then had no live refusal, which is a ratchet rather than a tidiness
question.** `tests/test_command_registry.py::test_no_declared_mechanism_is_dead_vocabulary`
failed, and so did `mechanism_reach`'s orphaned-site check: a declared name nothing reaches is
ADR 0014's fifteenth caution. Both names and both sites are retired — **the first two this
project has removed because the mechanism arrived** rather than because it was renamed or
re-scoped — and `len(MECHANISM_NAMES)` went **down on its own row's account for the first
time**, 46 → 44, derived by `mechanism_reach --write` rather than counted by hand. (#482 had
already taken the count down once, but as arithmetic: that landing retired one name and
declared nine, so the net was a gain of eight.)

That is the half of this ticket nobody asked for and it is not scope creep: the rows were not
touched, their tickets were not taken, and the alternative was four refusal sentences claiming
PyFiji lacks a widget it now has.

---

## 7. The dialog, and the wall it does not hit

`GridBagLayout`'s column-growth pass is a named mechanism absence
([#324](https://github.com/aseeber/PyFiji/issues/324)) and five rows refuse on it. This one
does not, measured under all three of the measurers `tests/test_profiler.py` established:

| measurer | verdict |
| --- | --- |
| ij1's own advances at Dialog 12 | lays out, 219×277 |
| 7 px per character | lays out, 273×277 |
| 0 px for every string | refuses — a `Panel` spanning 2 columns needs 69 px where they give 42 |

The zero-width measurer is a stand-in, and the application installs `QFontMetrics`
(ADR 0002), so the row runs. That verdict is the **inverse** of `File ▸ Page Setup...`'s
([#308](https://github.com/aseeber/PyFiji/issues/308)), where the zero measurer is the one
that lays the dialog out — which is worth recording beside it, because "measurer-independent"
has now failed in both directions.

Two details of the dialog are ij1's and are transcribed rather than tidied:

- **The digit clamp is a write, not a read.** `:661-662` is `if (config.hDigits>7)
  config.hDigits=4`, so opening the dialog on a bar whose width needed eight decimals
  silently rewrites the configuration to four.
- **The third button is conditional.** `enableYesNoCancel("OK", "Remove Scale Bar")` fires
  only when this plugin already lifted a bar out of the overlay (`:683-684`), so the same row
  builds a two-button dialog the first time and a three-button one thereafter. It is also
  the first measured dialog in this project with a `No` button, which `_add_buttons` had
  carried as a named absence — *"no measured dialog has one, and it would sit between OK and
  Cancel"* — and the position that sentence predicted is ij1's own.

And `addCheckboxGroup` has a dead local worth naming: `:655` computes a **column-major**
index `i2 = col*rows+row` into an array nothing reads again, while the components go into the
panel in label order (`:678`, `:680`). The array is not entirely inert — `:656`'s
`if (i2>=labels.length) break` tests that column-major index, so a grid with more cells than
labels stops on a different cell than a row-major reading predicts. Unreachable from the one
live caller, which passes a full 3×2 grid for six labels.

---

## 8. Two inputs ij1 answers and Python raises on

`Utils.round` (`:855-860`) is `pow(10, floor(log10(x)+1e-8))` and then three comparisons.

| x | Java | why |
| --- | --- | --- |
| `0.0` | `0.0` | `log10(0)` is `-Infinity`, `pow(10,-inf)` is 0, no comparison is true |
| `-1.0` | `NaN` | `log10` of a negative is `NaN`, no comparison is true |

Both are reachable — a zero-size image and a negative calibration — and Python raises on
both, so `scale_bar.round_bar` guards them. Those two guards are the one place in that module
where a line has no ij1 line number, and they are marked as such: they transcribe Java's
*arithmetic*, not ij1's source.

`Utils.getDigits(double)` (`:820-825`) formats to nine places and re-parses, which is why
`getDigits(1.9999)` is **4** and `getDigits(4.999)` is **3** on values a slider produced. And
`getDigits(0.0)` is **-1**: `|0| < 1e-4` takes the scientific branch, which sees one total
digit and returns `-(1-1) = 0`, which `:848` turns into -1. A negative digit count is
`IJ.d2s`'s request for scientific notation, so a bar of width 0 asks to be labelled `0E0`.

---

## 9. What is left

Nothing of this row. The two arms that are not transcribed are named above — the rasterizer
behind `drawOverlayOnProcessor`, and the rotation of the vertical label — and neither is on
the path a default click takes.

Two things the next ticket in this submenu inherits:

- **`Calibration Bar...` and `Grid...` are the siblings** ([#354](https://github.com/aseeber/PyFiji/issues/354),
  [#367](https://github.com/aseeber/PyFiji/issues/367)), and the first of them draws a LUT
  ramp with numeric labels — so it wants §2's tables and §3's rule and neither has to be
  measured again. `Image ▸ Stacks ▸ Label...` ([#445](https://github.com/aseeber/PyFiji/issues/445))
  wants them too, and will hit §5's wall rather than §2's: it draws into pixels by default.
- **The ink table's domain is `font_advances.txt`'s**, deliberately, so the two say
  "unmeasured" together. Extending either to a new size or a second face means running
  `tools/glyph_ink_reference.js`, not interpolating — which is #18's rule and the reason both
  tables exist.
