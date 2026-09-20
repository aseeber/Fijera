# `ij.plugin.Scaler`, the one row, in Image

[#379](https://github.com/aseeber/PyFiji/issues/379) — four hundred and seventy-two lines of
ij1 behind a single menu label, and **the label is two different commands: one checkbox
decides whether `Image ▸ Scale...` makes a new image or writes into the one in front of it,
and the two go through different methods of `ImageProcessor` with different arithmetic.**

| row | tier | arg | measured arms | answer |
| --- | --- | --- | --- | --- |
| `Image ▸ Scale...` | specimen-dependent | `(none)` | `Scaler.scale:207` → `ImageProcessor.scale`, and `Scaler.createNewStack:127` → `ImageProcessor.resize` | **runs** |

The module is [`src/pyfiji/ij1/scaler.py`](../../src/pyfiji/ij1/scaler.py) and the tests are
[`tests/test_scaler.py`](../../tests/test_scaler.py). The reference is
`scaler-reference.tsv` — **420 rows** measured under `jjs` with no Fiji running, by
`tools/scaler_reference.js`, and diffed by `tools/scaler_survey.py --compare`: 1,356 cells,
all agreeing, 81 refused.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, which is where `docs/agents/measuring.md` §3 says a question about
`ij/process` and `ij/plugin` belongs. Sixteen `GenericDialog`s are constructed and none is
shown, on [#413](https://github.com/aseeber/PyFiji/issues/413)'s finding that the line which
puts a window on the desktop is `setVisible`, not `new`.

## 1. One label, two commands, and `create` is the whole fork

`Scaler.run` (`:38-72`) ends in one of two calls:

    if (newWindow && imp.getStackSize()>1 && processStack)
        createNewStack(...)        // a NEW image, built by ImageProcessor.resize
    else
        scale(imp);                // which forks again, on newWindow

`resize` (`ImageProcessor.java:2300`, four overrides) gathers the selection into a processor
of the destination's size. `scale` (`:2295`, four overrides) writes a scaled copy back into
the selection it came from, at the original size, and **fills the destination pixels the
source cannot reach**. They are not two spellings of one operation; they are two pictures.

Measured, on the same specimen at the same factors — `row/single` against `newstack/half` in
the reference:

| door | answer for `plain8` at 0.5 × 0.5 |
| --- | --- |
| `Scaler.scale`, `Create new window` unticked | a **24×16** image with a 12×8 picture centred in it and the rest filled |
| `Scaler.resize`, the static door into `createNewStack` | a **12×8** image |

`docs/wayfinder/command-effects.tsv:216` recorded the first —
`img.px=d3ad2131>61397cc0; img.roi=0:32,32,16,16>none` — because
`GenericDialog.getNextBoolean` reads every absent checkbox false under macro options
(`docs/wayfinder/the-macro-fork.md`). `docs/wayfinder/recorded-defaults.md:108` recorded the
second: a click at ij1's own defaults emits `... average process create`, and the `create` is
the checkbox. That document already called this row *"the largest"* of its twelve
divergences; this is the class underneath that sentence.

## 2. The options string is rewritten before the dialog is built, and a macro gets a different interpolation from a click

`showDialog`'s first eighteen lines (`:230-247`) are the only place in this port where a
plugin **edits `Macro.getOptions()` on the way in**:

    if (options.contains(" interpolate"))
        options = options.replaceAll(" interpolate", " interpolation=Bilinear");
    else if (!options.contains(" interpolation="))
        options = options+" interpolation=None";

So a macro that says nothing about interpolation is given **None**. A human sees a choice
whose selected item is `staticInterpolationMethod`, which is `ImageProcessor.BILINEAR` at
`:23` and is put back on the instance field at `:246` — two lines after the token that will
override it. Measured, in the reference's `dialog/empty` row:

    interpolationMethod=0 | staticInterpolationMethod=1

The widget's default and the value read out of it disagree, by construction, and nothing in
the dialog's twelve `add*` calls says so.

Three consequences worth having:

* **`interpolate`, ij1's own older macro spelling, is rewritten rather than ignored** —
  `dialog/interpolate` comes back with `interpolationMethod=1`.
* **An explicit `interpolation=` key is honoured**, so the injection is a default and not an
  override: `dialog/bicubic` comes back with `2`.
* **`staticInterpolationMethod` never moves under a macro** (`:390-391` is
  `if (!isMacro)`), so a scripted run cannot change what the next human sees.

## 3. The fill value is the one statement the four `scale` overrides do not share

Twenty lines are common to `ByteProcessor.scale`, `ShortProcessor.scale`,
`FloatProcessor.scale` and `ColorProcessor.scale`. The pixel the source cannot supply is not:

    ByteProcessor.java:957     pixels[index1++] = (byte)bgColor;        // 255 until set
    ColorProcessor.java:882    pixels[index1++] = bgColor;              // 0xffffffff
    ShortProcessor.java:876    pixels[index1++] = min2;                 // (short)getMin()
    FloatProcessor.java:832    pixels[index1++] = (float)getMin();

So a shrink of an 8-bit or RGB selection pads with a **background colour**, and a shrink of a
16-bit or 32-bit one pads with **the bottom of the display range** — which is not a
background, is not a property of the pixels, and is whatever the contrast slider was left at.
The reference's `bg` group moves `setBackgroundValue` over all four types and finds it inert
on two of them; its last two rows move `setMinAndMax` instead and find *that* inert on the
other two. `tests/test_scaler.py`'s
`test_the_fill_value_forks_by_pixel_type_and_neither_single_answer_survives` installs each
single answer over the whole table and counts the cells it moves.

**And `Image ▸ Scale...` can never reach `ByteProcessor.scale:903`.** That line is
`if (!bgColorSet && isInvertedLut()) bgColor = 0;` — an inverted LUT pads with black rather
than white — and `Scaler.java:55` calls `ip.setBackgroundValue(bgValue)` on *every* run,
including the runs where `fillWithBackground` being unticked makes `bgValue` the `0.0` it
would have chosen anyway. Setting it to zero still sets it. The `lut` group is the
conjunction run both ways: one of its four rows moves.

## 4. `Scaler.run:51-54` is a crash guard, and 36 rows of the reference are the crash

    if ((ip.getWidth()>1 && ip.getHeight()>1) || newWindow)
        ip.setInterpolationMethod(interpolationMethod);
    else
        ip.setInterpolationMethod(ImageProcessor.NONE);

It reads like a quality decision. It is not. `ImageProcessor.resize` has `resizeLinearly`
(`:2346-2382`) for a one-pixel-wide or one-pixel-high image; `ImageProcessor.scale` has
**nothing** — it computes `offset+width+1` into a 1×N array and ij1 answers
`ArrayIndexOutOfBoundsException`. Measured on 36 rows: every `row8` and `col8` row of the
`scale` group whose method is `Bilinear` or `Bicubic`, except the one factor small enough
(`0.25`) to put every source coordinate outside the selection, where `checkCoordinates` fills
the whole rectangle and the gather never runs.

The guard is a disjunction and the `newWindow` half wins, which is the part a reader would
get backwards: a 1×N image **in a new window** keeps the chosen method, because the door it
is going through is the one that can take it.

## 5. A half scale cannot see the interpolation choice at all, and the recorded cell is a half scale

    xs = (x - xCenter)/xScale + xCenter

With `xScale = 0.5` that is `2x - xCenter`, and `xCenter` is `roiX + roiWidth/2.0` — an
integer whenever the selection's width is even. Both bilinear fractions are then zero and
`getInterpolatedPixel` returns the corner the nearest-neighbour read was standing on.

`docs/wayfinder/command-effects.tsv:216`'s selection is `32,32,16,16` and its factors are
`0.5, 0.5`. **So the recorded cell is silent about the interpolation field for two
independent reasons**: §2's rewrite had already forced it to `None`, and even if it had not,
the arithmetic could not have shown the difference. Only one of the two is in `Scaler.java`.

That is also what the reference's factor list is for. Its first eight pairs are all
reciprocal integers or enlargements; `0.4 × 0.4` and `0.6 × 1.25` were added after
`test_the_references_own_shape_is_asserted_and_not_only_its_cells` went red saying no shrink
in the table had a fractional reciprocal — 48 rows that exist because a shape assertion
noticed the table could not grade the thing it was about.

**One specimen disagrees at `0.5` anyway, and not because of interpolation.** `rgb` carries a
`0x00FFFFFF` pixel, and `ColorProcessor`'s bilinear arm packs its result under a forced
`0xff000000` (`:969`) while the nearest arm copies the packed int alpha and all. A
transparent pixel comes back opaque from one arm and not the other — `_interpolated_pixels`'
own recorded finding, arriving through a second door.

## 6. Scaling a stack in place downgrades Bicubic to Bilinear and does not say so

`Scaler.scale:202` is the only caller of `StackProcessor.scale(double,double,double)` in the
pinned tree, and `process` (`:41-70`) prepares the shared processor with

    ip2.setRoi(this.ip.getRoi());
    ip2.setInterpolate(this.ip.getInterpolate());

`getInterpolate` returns the **boolean** `interpolate`, which `setInterpolationMethod` sets to
`method!=NONE` (`ImageProcessor.java:1000-1005`). `setInterpolate(true)` then assigns
`useBicubic?BICUBIC:BILINEAR` (`:990-996`), and `useBicubic` has exactly one writer in the
whole tree — `Functions.java:4757`, the macro function `setOption("useBicubic")`. So the
round trip is lossy in one direction only:

| chosen | `getInterpolate()` | after `setInterpolate` |
| --- | --- | --- |
| None | false | None |
| Bilinear | true | Bilinear |
| **Bicubic** | true | **Bilinear** |

A user who chooses *Bicubic*, unticks *Create new window* and leaves *Process entire stack*
ticked gets a bilinear scale. The same choice with *Create new window* ticked gets the
bicubic one, because `createNewStack` passes the method itself. The `interp` group measures
the round trip and the `stackscale` group measures the pixels: on a selection at `2.0`, the
`Bicubic` and `Bilinear` rows carry the same digest and `None` carries a different one.

**And the fill value for a stack is installed on slice 1's processor** (`:48`,
`case SCALE_WITH_FILL: ip2.setBackgroundValue(fillValue);`) — the one processor the loop
swaps pixel arrays underneath — so it is read by every slice. The distinction between
`SCALE` and `SCALE_WITH_FILL` is that single statement, and the plain `SCALE` overload has no
caller anywhere in the tree.

## 7. What is refused, and it is one absence at a second door

81 of the reference's 420 rows are ij1 answering where PyFiji does not.

**80 are `BICUBIC` on `ImageProcessor.scale`**, which needs `getBicubicInterpolatedPixel`
(`:2032-2048`) and, for RGB, `filterRGB(RGB_SCALE)` (`ColorProcessor.java:760`) — a third
loop over three `ByteProcessor` channels. `image_processor.resize` already refused the same
gather by the same citation, so this ticket adds a second call site and 80 rows of committed
evidence rather than a new gap. What *does* run is a bicubic **downsize**:
`Scaler.resize(imp, w, h, d, "bicubic")` goes through
`ImageProcessor.resize(w,h,averageWhenDownsizing)` with the static
`averageWhenDownsizing` still `true`, so it reaches `FloatProcessor.downsize` and
`image_processor.cubic`, both of which are here. The reference's `newstack/bicubic` row is
that, answering and agreeing. **It is the upsizing gather that is missing.**

**The eighty-first is `dialog/rgbfill`**, and it corrects a sentence this repo has repeated:
*"every checkbox reads false under macro options"* is about an **absent** key.
`getNextBoolean` discards the widget's state and answers
`isMatch(macroOptions, key+" ")` (`GenericDialog.java:1340-1354`), so a checkbox whose macro
key *is* in the string reads **true**. This box's key is `fill`, and one reference case sends
it: ij1 comes back with `fillWithBackground=true`, and PyFiji refuses on
`Toolbar.getBackgroundColor():957-959` and `ImageProcessor.getBestIndex(Color):248-293` — a
nearest-entry search over the `IndexColorModel`. Fifteen of the sixteen dialog cases are the arm that does
not ask, and one is not, which is what makes the refusal measured rather than assumed.

## 8. What the ticket left behind

* **The nine statics are the dialog's memory and two of them are a pixel count.**
  `newWidth`/`newHeight` are `static` (`:18`) and `:258-259` reads `newWidth` back as the
  dialog's opening width. Nothing resets them and no preference holds them, so the opening
  size of this dialog is a property of the session. The oracle resets all nine by reflection
  between cases and `scaler._reset_statics` is the Python side; without both, the `dialog`
  group would have measured the order the cases happen to run in.
* **`width=10 height=0` does not reach `IJ.error("Scaler", "Width or height is 0")`.**
  `:340-341` has already replaced the zero with `round(10 * r.height/r.width)`, so the
  reference's `zeroheight` case returns `true` with `newHeight=7` and `IJ.getErrorMessage()`
  says nothing. The error at `:345` needs both fields zero, or the survivor to be.
* **`textValueChanged` (`:395-460`) is five `TextField`s keeping each other in step**, and it
  is the second named absence: `GenericDialog.get_string_fields` exists here and nothing
  delivers an AWT `TextEvent`. Its whole output is other fields' text.
* **`ImageProcessor.scale`'s `ysi` is the truncation taken *before* the clamp and `index2` is
  taken after it** (`:947-952`), two statements apart, and `xsi` is never clamped at all
  outside the `BILINEAR` branch. `checkCoordinates` is what keeps the unclamped index in
  bounds — it is on for any factor below 1, which is the only way a source coordinate leaves
  the selection — so the guard decides what is **read** and not only what is written. A
  vectorised gather that masked afterwards raises where ij1 answers, which is how the
  transcription found it.
