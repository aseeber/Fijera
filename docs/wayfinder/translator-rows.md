# `ij.plugin.filter.Translator`, one row, and the one geometry door ij1 never overrode

[#447](https://github.com/aseeber/PyFiji/issues/447) — eighty-two lines of ij1, five methods,
and **a row that stops at its fifth statement over a method that has no subclass anywhere and
one statement in it that looks dead and is not.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Translate...` | specimen-dependent | `(none)` | `ip.translate(15.0, 15.0)` at `NONE`, `Translator.java:33-35` | **`NeedsMechanism`** on `GenericDialog.addSlider` |

The module is `src/pyfiji/ij1/translator.py`; the door is `image_processor.translate`,
`get_pixel_interpolated` and `overlay.translate_double`; the tests are
`tests/test_translator.py`. The reference is **1,994 cells over 670 cases**, measured under
`jjs` with no Fiji running by `tools/translator_reference.js` and diffed by
`tools/translator_survey.py --compare`: 1,487 compared, **1,487 agreeing**, and **507 gated** —
488 on the scrollbar and 19 on `Roi.setLocation(double,double)`.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, and `docs/wayfinder/fiji-locks.md` §3 records what that classification
cost here — including the Nashorn overload hazard that cost a `THREW` row to find.

**There is no declared divergence.** `rotator-reference.tsv` excuses seven cells to
`Math.sin`'s last bit; this door has no trigonometry and nothing analogous, so every compared
cell agrees exactly and there is no exemption machinery in `translator_survey` to read past.

## 1. The row stops at the same scrollbar, and the two counts of that mechanism are different

    gd = new GenericDialog("Translate");                                     :48
    gd.addSlider("X offset:", -100, 100, xOffset, 0.1);                      :49

`:49` is the first widget the method adds, exactly as `Rotator.showDialog:149` is. So the row
is a `NeedsMechanism` on `GenericDialog.addSlider`, and this is the one row in the tree that
waits on a mechanism **twice** — `:50` is the same call again.

**`GenericDialog.addSlider` now has four labels and two sentences, and #431 reported the
smaller count as the larger.** `generic_dialog.GenericDialog.SLIDER_ABSENT` is shared by
`Rotate... ` and `Translate...`; `Process ▸ Math ▸ Gamma...` and
`Process ▸ Noise ▸ Remove Outliers...` name `addSlider` in sentences of their own. #431's
comment said *"`Rotate... ` is the second label"* when `command_survey --pane mechanism`
already said three. The correction is in `generic_dialog.py` and the oracle is
`test_the_row_refuses_by_naming_the_mechanism`, which asserts both **sets** rather than either
ordinal — an ordinal is what went stale, because it is a claim about a total nothing derives.

Read the mechanism's count off `command_survey --pane mechanism` and the sentence's off
`MECHANISM_GAPS`, and say which of the two any number is.

## 2. `ImageProcessor.translate` is the only geometry door in its class that is not abstract

    ImageProcessor.java:2300   public abstract ImageProcessor resize(int, int)
    ImageProcessor.java:2343   public abstract void scale(double, double)
    ImageProcessor.java:2393   public abstract void rotate(double)
    ImageProcessor.java:2400   public void translate(double, double)     <- concrete

`rotate`, `resize` and `scale` are four overrides apiece — sixty near-identical lines per
class and a per-type cast at the end of each; `image_processor.rotate` is one function behind
four overrides that *differ*. `translate` is overridden **nowhere**, and grep over the four
`.java` files is what says so rather than the javadoc.

**The reason is the currency.** It moves pixels through `getPixel`, `putPixel` and
`getPixelInterpolated` — the `int` accessors every subclass already types for itself — so
there is nothing left for a subclass to say. That is the exact inverse of `_gather_samples`'
finding one method away, where `FloatProcessor` had to duplicate sixteen lines of
`getBicubicInterpolatedPixel` to change `get` into `getf`. Reading `getPixel` instead of `get`
is what makes an override unnecessary here and what made one mandatory there.

## 3. The arm test is a disjunction, so `NONE` reaches the integer loop with a fraction

    boolean integerOffsets = xOffset==(int)xOffset && yOffset==(int)yOffset;     :2403
    if (integerOffsets || interpolationMethod==NONE) {                           :2404
        ... putPixel(x, y, ip2.getPixel(x-(int)xOffset, y-(int)yOffset));        :2407

**A nearest-neighbour translate by 3.7 truncates to 3 and does not round to 4.** The `||`
sends it down the integer loop, where `(int)3.7` is 3 — not down
`getPixelInterpolated`'s own `NONE` arm, which is
`getPixel((int)(x+0.5), (int)(y+0.5))` and would have shifted by 4. The two disagree by a
whole pixel over the whole 0.5..1.0 fraction, and the branch nobody would predict is the one
ij1 takes.

It is also the arm this row is graded on: `Translator.java:17`'s static is `NONE`, and
`showDialog:46-47` forces `NONE` for every macro.

**And `(int)` saturates, which the equality notices.** An offset of `3e9` is a whole number
whose cast is `Integer.MAX_VALUE`, so `:2403` is *false* and a whole-number offset goes down
the **interpolated** arm. Python's `int()` agrees with itself and would have taken the other
branch; `image_processor.translate_cast` is the one seam that difference lives in.

The RGB detour at `:2411-2412` sits inside the `else`, so it is unreachable for any
whole-number offset — a bicubic RGB translate by 15 is three `getPixel` copies and never
touches `filterRGB`. `ColorProcessor.rotate`'s equivalent detour is at the top of the method,
so the two doors put the same decision at two different depths. Asserted by **index**, because
the claim is the order of two statements.

## 4. The statement that looks dead is the only reason a bicubic translate's edge is 0

    ImageProcessor ip2 = this.duplicate();       :2401
    ip2.setBackgroundValue(0.0);                 :2402

The duplicate is only ever read from, so `:2402` reads like a line a tidy-up would delete.
It is not, and it takes two groups of the reference to prove it:

* **`interp` sets a background of 77 on the processor it drives**, and at `-1.5,3.0` the three
  methods answer `0`, `0` and **`77`** — so the bicubic arm's edge reaches
  `getBicubicInterpolatedPixel`'s `:2044`, which is `getBilinearInterpolatedPixel`, which
  returns `getBackgroundValue()` a whole pixel outside the image (`:2058`). The sensitivity
  exists.
* **`translate` sweeps `bg` over `unset`, `0` and `200`** at a fractional offset, and each of
  **eighteen** triples is one digest. So inside `translate` the caller's background cannot
  reach the answer.

Together: the background is zero on every type and every arm, and `:2402` is what makes it so.
`duplicate()` goes through `createProcessor`, which copies no background, so without that line
the duplicate would keep its class initialiser — `255` on a `ByteProcessor`
(`ByteProcessor.java:18`), `0xffffffff` on a `ColorProcessor`. Deleting it moves **42** cells.

**That is why `Translator.run` has no background statement where `Rotator.run:70-73` has
two.** The method hard-codes one and the row is not offered the choice — and that is a reading
about the *row*, arrived at from a statement in a class three files away.

## 5. Two specimens are here to prove negatives, and one of them separates the submenu

`inv8` and `sig16` are `rotator-reference.tsv`'s decorated specimens, and in that table each
of them changes an answer. Here neither does:

| claim | cases | result |
| --- | --: | --- |
| `b8` and `inv8` agree on every `translate` digest | 42 | identical |
| `s16` and `sig16` agree on every `translate` digest | 42 | identical |

**So `translate` has no inverted-LUT arm and no signed-16-bit arm, and `rotate` has both.**
The consequence is visible on one image:

    ByteProcessor.rotate:1066   if (!bgColorSet && isInvertedLut()) bgColor = 0;
    ShortProcessor.rotate:761   background = isSigned16Bit()?bgValue+32768:bgValue;

An inverted-LUT 8-bit image rotated with no background set reports `0` afterwards and
translated reports `255`, because that first line *mutates the field* and `translate` writes it
on nothing. And a **signed** 16-bit image's vacated band is calibrated zero through
`Rotate... ` — `bgValue+32768`, mid-grey in the raw array — and calibrated **-32768** through
`Translate...`, because there the band is whatever `getPixel` returns outside the array, which
is a raw `0`. Same submenu, two rows, one band grey and one black.

That pair is why `image_processor.background_value` was split out of
`rotate_background_value` here: the second is the first plus one line, and two functions is
what lets a test assert they disagree on exactly one specimen and agree on every other.

## 6. A zero offset is not the identity on a 32-bit image, and a cell is what found it

    FloatProcessor.java:304   return Float.floatToIntBits(pixels[y*width+x]);
    FloatProcessor.java:385   pixels[y*width + x] = Float.intBitsToFloat(value);

`floatToIntBits`' contract is *"If the argument is NaN, the result is 0x7fc00000"* —
`floatToRawIntBits` is the one that keeps a payload. So the round trip every arm of `translate`
performs on a 32-bit image **normalises every NaN to the canonical quiet one**, and
`translate(0, 0)` — which copies each pixel to itself — is not a no-op.

**This was found by a cell and not by reading.** The first transcription returned the pixel
unchanged, and `--compare` came back with 29 disagreements, every one of them `f32`, the
plainest being `None @0.0,0.0` where PyFiji's digest was the *input's* and ij1's was not. The
five probes are unchanged in that row, so the difference is the NaN block and nothing else; the
8-bit specimen's zero offset *is* the identity, so the finding is the float accessor's and not
the loop's. `f32`'s `0x7FC0DEAD` is in the recipe for exactly this, and a specimen carrying
only canonical NaNs would have agreed and said nothing.

Infinities and the negative zero survive, so this is one bit pattern's worth of behaviour
rather than a requantisation. `image_processor._translate_float_bits` is the round trip, and
deleting it moves **29** cells.

## 7. `ColorProcessor` has no interpolation method at all, and three arms leave three alphas

`ColorProcessor.getPixelInterpolated:370-375` never mentions `interpolationMethod`. Measured
rather than read: of 16 coordinates, **16** answer the same on all three methods for `rgb` and
only **10** do for `b8`. That is the hole `translate:2411-2412`'s detour steps around — there
is nowhere for a bicubic RGB answer to come from — and emptying
`image_processor._TRANSLATE_RGB_DETOUR` moves **21** cells by silently making a bicubic RGB
translate a bilinear one.

The three arms then disagree about the alpha byte of a vacated corner, and the `rgb` specimen's
alpha-0 pixel is what puts it in the table:

| arm | corner pixel | why |
| --- | --- | --- |
| integer (`NONE`, or any whole offset) | `0x00000000` | `getPixel` off the edge returns `0`, alpha included |
| bilinear | `0x00000000` | `getPixelInterpolated`'s out-of-range `0` |
| bicubic | `0xFF000000` | `setRGB:578` ors `0xff000000` over the **whole** array |

So the same click at the same offset leaves a transparent corner or an opaque one depending on
a choice in a `Choice` widget, and the bicubic arm rewrites the alpha of pixels the selection
never covered. That is `rotate`'s sixth section from the other door and the same one statement;
`_RGB_BICUBIC_ALPHA` is shared between them and zeroing it moves **22** cells here.

## 8. The second slider is initialised from the first one's static, and no cell can see it

    gd.addSlider("X offset:", -100, 100, xOffset, 0.1);     :49
    gd.addSlider("Y offset:", -100, 100, xOffset, 0.1);     :50

`:50`'s default is **`xOffset`**. It is a defect in ij1 1.54p and it is transcribed, because
ADR 0001's target is a running Fiji and not a corrected one.

Its consequence: the `yOffset` static at `:13` is **never a widget's default**.
`dialogItemChanged:68` is its only writer and the Y field its only source, so a user who sets
X to 30 and Y to 5 is offered `30` in both fields next time and the remembered Y is gone.

**No reference cell can see it**, and that is why this needs stating rather than measuring. The
two statics start equal — `15` at both `:12` and `:13` — the harness drives the row with no
`x=`/`y=` key, and `getNextNumber` therefore returns each field's default: two fifteens either
way. `docs/wayfinder/command-effects.tsv:223` records the overlay moving `4,4` to `19,19`,
which is `+15,+15` and is what both readings predict. What the `slider` group measures instead
is the two calls' **parameters**, where the shared `xOffset` is a value rather than a diff —
and the third case is the same call with a `5`, so the table holds what `:50` *would* read if
it passed the static it names.

**And the offsets read one decimal where the angle reads two.** `GenericDialog.java:890-891` is
`if (digits==1 && "Angle:".equals(label)) digits = 2` — a string comparison against the
caller's label with exactly one customer in ij1's tree. Same static value, same step, and the
measured `defaultText` is `15.0` for `X offset:` against `15.00` for `Angle:`. #431's finding,
confirmed from the far side by the row that does *not* trigger it.

## 9. `PARALLELIZE_STACKS` makes one word of one statement load-bearing

    private int flags = DOES_ALL|PARALLELIZE_STACKS;              :11
    ...
    if (origOverlay!=null) {
        Overlay overlay = origOverlay.duplicate();                :37
        overlay.translate(xOffset, yOffset);                      :38
        imp.setOverlay(overlay);                                  :39
    }

`Rotator` does not have that flag and this class does, so the runner may call `run` once per
slice on several threads at once, against one shared `ImagePlus` — and `:39` writes that shared
object on every pass.

**It is idempotent by construction.** `:37` duplicates `origOverlay` — the overlay as it was
before the dialog opened — so `n` slices each compute the same `+15,+15` and each write an
equal overlay: `n` redundant writes and one correct answer. Had `:37` read `imp.getOverlay()`
instead, or had `:38` moved `origOverlay` in place, a 17-slice stack would have shifted its
overlay by 255 pixels and the amount would have depended on how many threads the runner used.
`test_run_is_idempotent_across_slices_which_is_what_parallelize_stacks_needs` drives seventeen
passes and asserts the one answer.

## § What each design decision is worth

Deleting one decision and counting the reference cells that move. Read off
`tests/test_translator.py::MUTANTS_WORTH`'s own derivation, not estimated.

| deleted decision | cells |
| --- | --: |
| the bilinear reading is the *other* bilinear door's | 74 |
| `ip2.setBackgroundValue(0.0)` was never written | 42 |
| `floatToIntBits`' NaN clause is the identity | 29 |
| `setRGB`'s forced alpha is not forced | 22 |
| the RGB bicubic detour is deleted | 21 |
| Java's `(int)` is Python's `int` | 2 |
| `getPixelInterpolated`'s bicubic rounds half up | 0 |
| `putPixel` does not clip | 0 |

Not ordered by size. **The two zeros are reported and not excused**, and they are two
different kinds of nothing:

* `putPixel` cannot see its own clip through this door — the bicubic arms clamp inside
  `getPixelInterpolated`, the bilinear arms round a convex combination of in-range samples, and
  the integer arm copies a pixel. `_translate_put` is written as the clip anyway, because that
  is what the method is and a later caller with a wider source is what it is there for.
* `(int)(v+0.5)` and `Math.round(v)` differ only for a negative argument, and the bicubic
  clamp at `:305-306` maps every negative to `0` before the difference can be seen. The
  distinction is real in `getPixelInterpolated` and invisible in its output.

**And one mutant is absent rather than worth zero.** `_INTERP_EDGE_MARGIN = 0` is the direct
way to price the `-1` in `x>=width-1`, and it cannot be run: widening the test without adding
the clamp sends the bilinear stencil's `xbase+1` off the end of the array and the mutant raises
an `IndexError` instead of answering a cell. ij1 would not have crashed there — it indexes a
flat array and reads the next row — so what is unmodelled is a branch this port cannot reach.
The door swap above prices the same `-1` along with the clamp, which is the pair a transcription
would actually get wrong.

## 10. What is named rather than built

* **`Roi.setLocation(double,double)` (`Roi.java:272-291`)**, which `Roi.translate:295-298`
  reaches for a subpixel selection or any fractional offset. It recomputes `width` and `height`
  by `Math.ceil` of the float bounds' far corner, installs a `bounds` rectangle where there was
  none, and sets `subPixel` — four effects `roi.set_location` has no field for. **Nineteen
  cells of the reference are gated on it**, and `translator_survey.compare` counts them
  separately from the scrollbar's 488 precisely so that neither absence hides inside the
  other's number.

* **The dialog**, at `:49`. The `row` and `setup` groups are recorded and not compared; 488
  cells turn green the day a `Scrollbar` peer is measured.

And one that was named and should not have been. `Overlay.translate(double,double)` was on
`ij1/overlay.py`'s *what is not here* list, and what that list had really been naming was
`Roi.setLocation(double,double)` one class down. `overlay.translate_double` is the overload
now; the float arm of a *selection* is what is still absent.

## 11. Four stale citations and one wrong body, found by reading a neighbour

This ticket was not about any of them. It found them because `Translator.run:38` is the only
caller of `Overlay.translate(double,double)` in ij1's tree, so the ticket had to read two
classes it did not own.

| where (line as it now stands) | said | is |
| --- | --- | --- |
| `overlay.py:59` | `Overlay.java:196-203` for `duplicate()` | `:333-340` — `:196` is `translate(double,double)` |
| `overlay.py:81` | `Overlay.java:452-460` for `translate(int,int)` | `:188-191` — `:452` is inside `fill` |
| `roi.py:891` | `Roi.java:1017-1035` for `setLocation(int,int)` | `:255-270` — `:1017` is inside `getMask` |
| `rotator.py:576` | `IJ_Props.txt:84` for `selection16` | `:85` |

**And one of them was not only a number.** `overlay.translate`'s docstring said ij1 *"calls
`roi.setLocation(r.x+dx, r.y+dy)` per ROI"*, and the body did exactly that. ij1 calls
`get(i).translate(dx,dy)`, which *chooses* between two `setLocation` overloads on
`subPixelResolution() || !intArgs` — so for a subpixel selection PyFiji was answering the wrong
branch **silently**, on `Overlay.crop`'s path through `ij.plugin.Duplicator`. It is now a named
absence, which is strictly better than a wrong picture.

Every ROI in this tree's references has `sub_pixel` false, which is why nothing caught it: the
two branches agree on every input anybody had measured.

`tests/test_translator.py::test_the_overlay_and_roi_citations_name_the_methods_they_quote` is
now the oracle for all four, and the general form of the lesson is the same one #431's §9 drew
about `IJ.d2s`: **a line number with no test is a claim with no oracle.** The two neighbouring
docstrings citing each other's ranges is what that looks like after a while.

## 12. The trailing space is on the other row of the pair, and it is the inverse of `Rotate`

    IJ_Props.txt:85    selection16="Rotate...",ij.plugin.Selection("rotate")
    IJ_Props.txt:197   transform06="Rotate... ",ij.plugin.filter.Rotator
    IJ_Props.txt:86    selection17="Translate... ",ij.plugin.Selection("translate")
    IJ_Props.txt:198   transform07="Translate...",ij.plugin.filter.Translator

`Rotate` puts the invisible character on the **Transform** row; `Translate` puts it on the
**Selection** row. Two pairs of homonyms in one submenu, disambiguated in opposite directions.

A `MENU_GAPS` key copied from `rotator.py`'s shape would have claimed
`Edit ▸ Selection ▸ Translate... ` instead — a label `executer._claim` does not own, so nothing
would have collided and the wrong row would have gone quiet. `tests/test_translator.py` asserts
both spellings against the props file, and `docs/wayfinder/imagej1-ui-inventory.md`'s
must-preserve list is where the convention lives.
