# `ij.plugin.filter.Rotator`, one row, and the door underneath a widget nobody can draw

[#431](https://github.com/aseeber/PyFiji/issues/431) — two hundred and three lines of ij1,
eight methods, and **a row that stops at its second statement over a class that cost this port
four `rotate` overrides, a bicubic gather and a correction to `IJ.d2s`.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Rotate... ` | specimen-dependent | `(none)` | `ip.rotate(15.0)` at `BILINEAR`, `Rotator.java:69-74` | **`NeedsMechanism`** on `GenericDialog.addSlider` |

The module is [`src/pyfiji/ij1/rotator.py`](../../src/pyfiji/ij1/rotator.py), the door is
`image_processor.rotate`, and the tests are
[`tests/test_rotator.py`](../../tests/test_rotator.py). The reference is
`rotator-reference.tsv` — **1,516 cells over 460 cases**, measured under `jjs` with no Fiji
running by `tools/rotator_reference.js` and diffed by `tools/rotator_survey.py --compare`:
1,212 compared, 1,203 agreeing, 9 differing only through `Math.sin`'s last bit (§7), and
**304 gated on the mechanism**.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, and `docs/wayfinder/fiji-locks.md` §3 records what that classification
cost here — a twelfth consecutive entry, and the first whose subject is a row that stays in
the backlog.

## 1. The row stops at a scrollbar, and the decision was to let it

`showDialog:149` is

    gd.addSlider("Angle:", -90, 90, angle, 0.1);

and it is the **first** widget the method adds. `java.awt.Scrollbar` is in no row of
`awt-peer-metrics.tsv` — which holds `Button`, `Checkbox`, `Choice`, `Label`, `Panel` and
`TextField` and has never held a seventh — and `:1002-1016` nests the bar beside its text
field inside a `java.awt.Panel` with its own `GridBagLayout` at `ipadx 85`, which
`generic_dialog.arrange_grid` has no cell kind for. Either half alone would be enough.

So `Rotate... ` is a `NeedsMechanism` row on `GenericDialog.addSlider` — the **second** label
on that mechanism. [#307](https://github.com/aseeber/PyFiji/issues/307) declared the mechanism
with `Process ▸ Math ▸ Gamma...` behind it and wrote down why `addNumericField` is not a
substitute: it is the arm ij1 takes when the install **is** headless, so building it would be
transcribing the branch this machine does not take.

**The ticket's own acceptance criteria authorise that answer and forbid the other one** —
*"a row that names its mechanism stays in the backlog … but it is not this ticket's to
build"*. What was left, and what this ticket did, is everything underneath the dialog.

Three earlier calls could have been the refusal and are not, which is why the mechanism is
named by *driving* rather than by reading (`convolver.py`'s rule): `new GenericDialog("Rotate")`
at `:148` is built, and the options rewriting at `:140-147` runs to completion before it.

## 2. The macro and the click rotate with different interpolation, and the class does it on purpose

`showDialog:140-147`:

    if (macroOptions.indexOf(" interpolate")!=-1)
        macroOptions = macroOptions.replaceAll(" interpolate", " interpolation=Bilinear");
    else if (macroOptions.indexOf(" interpolation=")==-1)
        macroOptions = macroOptions+" interpolation=None";

The static default is `BILINEAR` (`:24`), so **a click rotates bilinearly and a macro that
says nothing about interpolation rotates with nearest neighbour.** Three facts the reference's
`row` group measured rather than read:

* **The searches are for a leading space.** `run("Rotate... ", "interpolate angle=12")` — the
  word at the head of the string — matches neither branch and gets ` interpolation=None`
  appended, so it lands beside the word `interpolate` that nothing will look at. Measured:
  `interpolate angle=12` → `interpolate angle=12  interpolation=None `.
* **The double space is `Macro.setOptions`'.** It stores the string with a trailing space, so
  `macroOptions+" interpolation=None"` concatenates onto one. Every `row` cell carries it.
* **`replaceAll` takes a regex**, and ` interpolate` has no metacharacter — so it is a literal
  replacement, and it replaces *every* occurrence where the `indexOf` above found the first.

## 3. `ImageProcessor.rotate` is four overrides and six of them disagree

Sixty lines are the same in all four. What is not:

| statement | Byte | Short | Float | Color |
| --- | --- | --- | --- | --- |
| `if (angle%360==0) return;` | yes `:1055` | **no** | **no** | yes `:1038` |
| `ip2.setBackgroundValue(getBackgroundValue())` on the bicubic copy | yes `:1061` | **no** | yes `:684` | n/a |
| the bicubic arm | inline | inline | inline | **`filterRGB(RGB_ROTATE)`** |
| the background written outside | `(byte)bgColor` | `bgValue+32768` if signed | `bgValue` | `bgColor` |
| the bicubic cast | `(int)(v+0.5)`, **clamped** | same, clamped | `(float)v` | n/a |
| the bilinear cast | `(byte)(v+0.5)`, **masked** | `(short)(v+0.5)` | `(float)v` | packed |

Two of those are worth reading twice.

**A full turn is not the identity on half the types.** `Math.sin(-2*PI)` is `2.449e-16`, so a
16-bit or 32-bit image rotated by 360° comes back *resampled* about a centre it misses by a
ten-thousandth of a pixel, where an 8-bit or RGB one returns untouched at `:1055`. Putting the
guard on all four moves **12 cells**.

**The integer arms clamp here and mask in `resize`.** `resize`'s byte arm is
`(byte)((int)(v+0.5)&255)` and `rotate`'s is two `if`s. A bicubic kernel overshoots — `cubic`
is negative over part of its support — so the difference is reachable rather than academic:
replacing the clamp with `resize`'s mask moves **53 cells**.

## 4. One `ImageJ` method is duplicated to change three characters, and reading only the base is a catastrophe

`ImageProcessor.getBicubicInterpolatedPixel:2032-2047` sums `ip2.get(u,v) * cubic(...)`. And
`FloatProcessor.get(x,y)` is

    return Float.floatToIntBits(pixels[y*width+x]);

so the inherited gather would convolve the kernel over **IEEE-754 bit patterns** — a `1.0f`
pixel entering the sum as `1065353216`. ij1's answer is `FloatProcessor.java:1001-1016`: the
base method copied character for character with `get` replaced by `getf`.

The first transcription here read `ImageProcessor.java` alone and shipped the bit patterns.
What caught it was the reference — `gather` at `(6.5, 6.5)` on the float specimen came back
`1065353216` against ij1's `1.0` — and the reason the reading was wrong is worth recording:
the grep that found the gather's call sites was **truncated by `head`**, and `:1001` was the
eleventh line of output. `tests/test_rotator.py::test_the_float_processor_has_its_own_copy_of_
the_bicubic_gather` now asserts the two slices are identical modulo that one token, so an
upgrade that edits one and not the other fails rather than going quiet. The mutant is worth
**33 cells**.

`ColorProcessor` never reaches the gather at all, and that is the same problem solved a third
way: `ip2.get` on a `ColorProcessor` would hand back a packed `0xAARRGGBB` and the kernel would
sum colours as magnitudes, so `:1040-1043` leaves into `filterRGB(RGB_ROTATE)` instead.

## 5. Two statements six lines apart give one image two different backgrounds

`ByteProcessor.rotate`:

    :1060-1062   if (interpolationMethod==BICUBIC) { ip2 = ...; ip2.setBackgroundValue(getBackgroundValue()); }
    :1066        if (!bgColorSet && isInvertedLut()) bgColor = 0;

The bicubic copy is taken **before** the inverted-LUT adjustment. So an 8-bit image with an
inverting LUT that nobody has set a background on comes out of a **bicubic** rotation with
`255` in its corners and out of a nearest or bilinear one with `0` — one click, one image, and
the difference is the order of two statements. The reference's `inv8` rows carry both. Moving
the copy below the adjustment moves **2 cells**, which is the smallest non-zero mutant here and
the one most likely to be "tidied" by a reader.

`ShortProcessor.rotate:744-745` is the same family's other asymmetry: it builds its `ip2` and
**never** calls `setBackgroundValue` on it, so a 16-bit bicubic rotation's outermost ring falls
back on a fresh `ShortProcessor`'s `bgValue` — zero — whatever the caller set two statements
later. Giving it the caller's background moves **6 cells**.

And `Rotator` cannot reach the inverted-LUT line at all: `run:70-73` sets a background on every
click, *including* the `0` it already was, and setting it to zero still sets `bgColorSet`.

## 6. The RGB bicubic arm rewrites the alpha byte of every pixel in the image

`filterRGB(RGB_ROTATE)` splits into three `ByteProcessor`s, gives each the matching byte of
`bgColor` (`:713-715`), rotates each, and repacks with `setRGB:578`:

    pixels[i] = 0xff000000 | ((R[i]&0xff)<<16) | ((G[i]&0xff)<<8) | B[i]&0xff;

Two consequences the `rgb` specimen's alpha-0 pixel measures. The bicubic arm returns an
**opaque** background where the bilinear and nearest arms write `bgColor` raw — which at
`Rotator`'s own `setBackgroundValue(0)` is `0x00000000`. And `setRGB` walks the **whole**
array rather than the ROI, so a bicubic rotation *inside a selection* rewrites the alpha of
pixels it never rotated. Dropping the forced alpha moves **22 cells**.

## 7. One ulp of `Math.sin` moves three pixels, and the survey proves it is the only cause

`Math.sin` and `Math.cos` are 1-ulp methods by the JLS and are not required to be
`StrictMath`'s. The reference's `trig` group is 50 cells of raw 64-bit patterns over every
angle in the sweep, and what it found is:

* `Math.*` and `StrictMath.*` agree on **all ten angles** — this JVM's intrinsic answers
  fdlibm's value;
* Python's `math.cos` agrees on all ten;
* Python's `math.sin` disagrees on **exactly one**: `sin(-π/4)`, `0.7071067811865475` against
  `0.7071067811865476`.

At 45° on the 24×18 specimen that makes `xs` exactly `11.5` here and `11.499999999999998`
there, so `(int)(xs+0.5)` is 12 on one side and 11 on the other for **three destination pixels
of 432** — all three on the specimen's hard vertical edge, the only place a one-column shift is
visible. Seven `rotate` cells and the two `trig` cells move with them.

**This is declared, not tolerated.** `--compare` re-drives every disagreeing pixel cell with
the pair the `trig` group measured and requires it to agree **exactly**; a second defect in the
same case would survive that substitution and be reported. The two `trig` cells themselves are
bounded at one ulp, which is the specification's own allowance rather than what happens to
pass. `ij1/strict_math.py`'s docstring wrote the rule this obeys — *"if a `Math.log` ever
decides a committed pixel, the fix is a measurement of `Math.log`, not a substitution of
this"* — and this is the first time one has.

## 8. `GenericDialog` asks what the row called its field

`GenericDialog.java:890-891`, inside `addSlider`:

    int digits = digits(stepSize);
    if (digits==1 && "Angle:".equals(label))
        digits = 2;

**A string comparison against the caller's label**, with exactly one customer in ij1's tree and
it is this row. So the angle field reads `15.00` where any other tenth-stepped slider reads
`15.0` — and because `getNextNumber`'s macro arm is `Macro.getValue(options, label, defaultText)`,
that string is also what a macro naming no `angle` key inherits.

`generic_dialog.slider_parameters` is the whole of `addSlider` except the widgets, and the
`slider` group's 68 cells are what grade it: twelve calls through a real `GenericDialog` whose
`defaultText`, `sliderScales` and `sliderDigits` are read straight off the instance, plus ten
direct calls to the private `digits(double)`. Three near-miss labels are in the sweep —
`Angle`, `angle:`, `Value:` — so the special case is measured as a *comparison* rather than as
a constant. The day a `Scrollbar` is measured, the arithmetic is already here.

## 9. A negative cell found a defect in `IJ.d2s`, which this ticket was not about

One `slider` cell disagreed for a reason that had nothing to do with rotation:
`addSlider("Width:", 0, 10, 2.5)` gives a `defaultText` of `"3"` in ij1 and `"2"` here.

`ij.d2s`'s docstring said, with a citation:

> `df[0]` is `new DecimalFormat("0", dfs)` with **no `setRoundingMode` call**
> (`IJ.java:113-117`), so it takes Java's default of **HALF_EVEN**

`IJ.java:124` is `df[0].setRoundingMode(RoundingMode.HALF_UP);` — seven lines past the end of
the range the docstring cited. **A citation whose range stops early reads as checked**, and
this one had read as checked since the function was written. The rule is per index and only
`df[0]` gets the call, so `d2s(n, 0)` is HALF_UP and `d2s(n, 1..9)` keeps HALF_EVEN;
`tests/test_rotator.py::test_only_the_zero_decimal_format_is_half_up` asserts the ij1 block
holds exactly one `setRoundingMode` so a future edit cannot restore the old reading quietly.

## § What each design decision is worth

Read off the derivation in `tests/test_rotator.py`, not estimated. One decision deleted per
row, and the count is reference cells that move.

| deleted decision | cells |
| --- | --: |
| the rotation centre is the grid's `(roiWidth-1)/2.0` and not `resize`'s `roiWidth/2.0` | 282 |
| the bicubic arm clamps rather than masking | 53 |
| `FloatProcessor`'s own gather reads `getf` and not `get` | 33 |
| the signed-16-bit background is shifted by 32768 | 32 |
| the bicubic edge test is `u0<=0` and not `u0<0` | 60 |
| the RGB bicubic repack forces `0xff000000` | 22 |
| the full-turn guard is on two classes and not four | 12 |
| the byte background's clamp to 0..255 | 10 |
| `ShortProcessor`'s bicubic copy gets **no** background | 6 |
| the byte bicubic copy is taken **before** the inverted-LUT line | 2 |
| the bilinear cast masks rather than clamping | **0** |

**The last row is reported and not excused.** A bilinear interpolation of in-range samples
cannot leave the range, so ij1's mask and the clamp a reader would write agree on every cell
this table has — which is exactly why `image_processor._rotate_bilinear_cast` is written as
the cast ij1 wrote and not as the clamp that would have been safe. The first row is the
largest in this port so far, and it is half a pixel: `rotate` and `resize` centre on two
different points and a transcription that shared one expression between them moves 282 cells.

## 10. What is named rather than built

* ~~**`drawGridLines` (`:113-136`)** needs `ij.gui.ShapeRoi` over a
  `java.awt.geom.GeneralPath`, which ADR 0007 declines.~~ **Built by
  [#548](https://github.com/aseeber/PyFiji/issues/548)**, which landed `ij.gui.ShapeRoi` for
  `Analyze ▸ Tools ▸ Grid...`. The sentence above named the only thing that was missing and
  the other twenty-three lines of the method never were, so it is transcribed rather than
  re-worded — *a refusal whose stated obstacle has gone is a false red*. `run:76` still
  reaches it only when the dialog has **not** been OKed, a preview pass, so no completed
  click does, and `docs/wayfinder/rotator-reference.tsv` has no cell for the path it builds:
  what grades it is `Rotator.java:113-136` and `tests/test_rotator.py` reading that file,
  which is the one figure in this document that is not a measurement.
* **`enlargeCanvas` (`:96-111`)** is four `IJ.run` calls into three other menu rows, two of
  them unbuilt (`ij.plugin.Selection`). Its second call is `IJ.run(imp, "Rotate...", ...)` —
  the *selection* rotator, a different class at the same visible label, which `IJ_Props.txt`
  tells apart from this row by a **trailing space** nobody can see.
* **`Overlay.rotate` (`Overlay.java:356-368`)** needs `ij.plugin.RoiRotator`. `run:78` reaches
  it on every pass and it is a no-op on any specimen without an overlay, because `setup:49-50`
  supplies an empty one and `:79` tests its size — so the row runs *through* the refusal
  rather than into it.
And one that looked like a fourth and is not: **`IJ.showMessageWithCancel` (`setup:38`)** is
a `GenericDialog`, not a `MessageDialog`, and `ij.show_message_with_cancel` has been the whole
four lines of it since [#167](https://github.com/aseeber/PyFiji/issues/167). The first draft
here refused it anyway, naming *"a modal message box"*, and
`tests/test_plugin_filter_runner.py::test_no_live_refusal_still_names_a_call_pyfiji_has_
transcribed` is what said so — a standing ratchet over every `raise` string in the port,
holding the exact line #167 had already drawn between the two classes. The call is made now,
and it is reachable only with a selection *and* an overlay *and* no macro options at once.

## 11. What `wasOKed` costs, and why it is a property now

`GenericDialog.wasOKed()` is `return wasOKed || macro;` (`:1183-1185`) — **a macro-driven
dialog always reports OK.** PyFiji held it as a plain field until this ticket, which is the
method missing its `|| macro`, and `Rotator` is what made the difference reachable: `run:56`
enlarges only `if (enlarge && gd.wasOKed())` and `:75` draws the preview grid only
`if (!gd.wasOKed())`, so under a macro both take the *click-through* arm. A field would have
made a macro behave like a live preview.
