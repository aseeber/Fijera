# Image Calculator's coercion is on the processor, not on the blitter

Findings from [Process ▸ Image Calculator..., three option strings and five call
sites](https://github.com/aseeber/PyFiji/issues/86). **The row is built and every one of
1170 measured cells agrees with ij1 1.54p** — `docs/wayfinder/image-calculator-reference.tsv`,
and `tools/image_calculator_survey.py --compare` is the diff.

The reference came first and this document was its handover; the sections below are what it
settled, corrected where the transcription found the handover itself incomplete. Read it
before changing `ij1/blitter.py`, `ij1/image_processor.py`, the four processor modules'
`copy_bits`, or `ij1/image_calculator.py`.

## The instrument, and the four pairs appended after it was called complete

```bash
python tools/image_calculator_survey.py --write-synth
"$JRE/bin/jjs.exe" -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/image_calculator_reference.js
python tools/image_calculator_survey.py --compare
```

The middle step is ij1 measuring itself with **no Fiji running**, the instrument #85
established: `ImageCalculator.run(img1, img2, options)` (`:95-98`) reaches
`calculate(.., apiCall=true)`, which returns before the recorder block and never calls
`show()`; `WindowManager` is touched only through `img1.getWindow()`, null for an image that
was never displayed. 1170 rows in 4.7 seconds, no window, no `IJ_Prefs.txt` reachable.

18 pairs × 13 operators × 5 modifier combinations. Every row records the returned image's
digest **and `img1`'s digest afterwards**, because without `create` the result is written
into `img1` — and `calculate:157-158` then returns `img1` itself, so the return value alone
cannot tell "operated in place" from "did nothing". 715 rows return a new image and **455
return `img1`**, so the in-place path is 39% of the surface.

**Four of the eighteen pairs were appended after the reference was called complete, and
that is the reusable part.** The first fourteen answered every question the research pass
thought to ask. Then:

* **The transcription pass** found three arms with no row —
  `TypeConverter.convertFloatToShort`, `convertToShort`'s RGB branch and
  `ShortProcessor.copyBits`' `temporaryFloat` — all three a 16-bit **destination** against a
  source of another type, which none of the fourteen was. `a16 / a32`, `a16 / rgb`.
* **The mutation pass** found two more, and neither could have been guessed.
  **`rgb / rgb` is the only pair with a non-grey RGB source**: `ColorProcessor.copyBits`
  converts with `convertToRGB`, which for any non-RGB source ends in
  `new ColorProcessor(byteImage)` through the grey ramp — so `r==g==b`, and swapping the red
  and blue extractions in `ColorBlitter`'s per-sample loop changed nothing across 1040 rows
  of digests. And **`a8 / stack8` is a single image against a stack**, the *second* disjunct
  of `processStack && (size1>1||size2>1)`, which `stack8 / a8` and `stack8 / stack8` both
  satisfy through the first.

Four pairs, two four-second re-runs, 910 → 1040 → 1170 rows, and the prefix came back
byte-identical each time. **Not one of the four found a bug** — the transcription was already
right — which is the point: what they bought is the *evidence*, and the mutation pass is what
turned "we cannot think of another question" into a specific list of four.

Against a live Fiji that trade is two launches and two chances to lose the prefs file, and
the gap usually wins the argument. `docs/agents/measuring.md` carries the rule and its two
conditions: **append, never insert**, and **assert the reference's own shape** so a reference
that has quietly lost a column cannot report *"every cell agrees"*.

## 1. The type coercion is on `<X>Processor.copyBits`, and the blitters' own type branches are dead

The finding that most shaped the code. `ImageCalculator` ends at
`ip1.copyBits(ip2, 0, 0, mode)` (`:260`), and it is easy to read the four `Blitter`
implementations as the whole of the arithmetic. They are not: each `copyBits` **converts the
source first**, and each converts differently.

| destination | what it does to the source | citation |
| --- | --- | --- |
| `ByteProcessor` | `ip.convertToByte(true)` — **scaled** by the display range | `ByteProcessor.java:497` |
| `ShortProcessor` | `ip.convertToShort(false)` — **not** scaled | `ShortProcessor.java:458` |
| `FloatProcessor` | `ip.convertToFloat()` — unscaled, and the only one that applies the calibration table | `FloatProcessor.java:440` |
| `ColorProcessor` | `ip.convertToRGB()` — scaled, then drawn through the source's colour model | `ColorProcessor.java:623` |

So an 8-bit destination's result depends on the **display range of `img2`**, which is not an
argument to anything and appears nowhere in `ImageCalculator.java`. A 16-bit destination's
does not. That asymmetry is one word in each of two files and there is no comment on either
— which is why the transcription puts each `copy_bits` in the module of the processor it
belongs to: `byte_processor.copy_bits` and `short_processor.copy_bits` differ by that word,
and a reader diffing two modules sees it where a reader of one shared function would not.

**And it makes `ByteBlitter`'s `ColorProcessor` branch unreachable through this path.**
`ByteBlitter.java:38-47` has a whole arm for an RGB source, taking `pixels32[i] & 255` — the
**blue** byte, with an inverted-LUT variant. Measured against it:

```
ByteProcessor.copyBits(ColorProcessor, COPY)  ->  16, 49     the unweighted RGB mean
new ByteBlitter(bp).copyBits(cp, COPY)        ->   5, 15     the blue byte
```

The command takes the first, so that arm is live only for a caller who constructs a
`ByteBlitter` directly. Transcribing it as part of Image Calculator would be building a
branch this command cannot reach — with a plausible wrong answer waiting in it.
`FloatBlitter`'s `if (!(ip instanceof FloatProcessor)) ip = ip.convertToFloat()` (`:38-39`)
is dead the same way and harmlessly so, and `ColorBlitter`'s `ByteProcessor` arm (`:38-47`)
is the third of the three — it agrees with what `ColorProcessor.copyBits` does and is still
unreachable, because `convertToRGB` ran first. All three are named absences in
`ij1/blitter.py`'s docstring.

**This was found by disbelieving a probe.** The reference's RGB-into-8-bit row read
`1,0:16` where the source's blue byte is 5. Reasoning from `ByteBlitter` predicted 5 three
times over; measuring the two call paths side by side settled it in one run.

**Two modes of the fifteen are refused rather than built.** `getBlitterMode` (`:290-308`)
maps thirteen operators onto thirteen constants, and the four blitters answer the two left
over — `COPY_INVERTED` and `COPY_TRANSPARENT` — **four different ways**: `ByteBlitter`
inverts and honours a `transparent` field, `ShortBlitter` and `FloatBlitter` fall through to
a plain copy (`case COPY: case COPY_INVERTED: case COPY_TRANSPARENT:` share one arm), and
`ColorBlitter` reaches the arithmetic loop where the case is a bare `break`, so the pixel is
re-packed with alpha forced opaque. Nothing in the reference covers them, so picking one of
the four would be an unevidenced answer wearing a transcription's clothes. `Edit ▸ Paste`,
`ImageMath` and the brush tool are the callers that would settle it.

## 2. `MULTIPLY` and `DIVIDE` with a 32-bit source route through float, and nothing else does

Both integer processors open with the same three lines:

```java
boolean temporaryFloat = ip.getBitDepth()==32 && (mode==Blitter.MULTIPLY || mode==Blitter.DIVIDE);
if (temporaryFloat) {
    FloatProcessor ipFloat = this.convertToFloatProcessor();
    new FloatBlitter(ipFloat).copyBits(ip, xloc, yloc, mode);
    setPixels(1, ipFloat);
}
```

(`ByteProcessor.java:491-496`, `ShortProcessor.java:452-457`.) So multiplying an 8-bit image
by a 32-bit one is computed in float and converted back, while **adding** them is computed
in bytes with the source scaled to 0..255 first. Two of fifteen modes take a different route
through the whole method, on a condition about the *source's* bit depth. A transcription with
one coercion per destination type is wrong on exactly those two modes and right on the other
thirteen, which is the kind of wrong that passes a spot check.

Three details the transcription needed and the source states quietly:

* **`convertToFloatProcessor` is not `convertToFloat`.** It `duplicate()`s a float processor
  where `convertToFloat` returns `ip` itself (`TypeConverter.java:198-199`), and the copy is
  load-bearing: the arm converts the *destination* and then blits into the copy, so a shared
  array would write the destination twice.
* **The blitter is constructed directly**, bypassing `FloatProcessor.copyBits` — and `ip` is
  already a `FloatProcessor` because `temporaryFloat` said so, which is the second reason
  `FloatBlitter.java:38-39` is dead.
* **`setPixels(int, FloatProcessor)` is a *third* way for a float to become an integer**,
  beside `create8BitImage` and `convertFloatToShort`. It scales by nothing at all: `+ 0.5f`
  in **float32**, then two clamps, then the narrowing cast. Its last line is
  `setMinAndMax(fp.getMin(), fp.getMax())`, and on a byte destination that range survives
  because `doOperation:268-269` skips `resetMinAndMax` for a `ByteProcessor` alone.

That last line has a consequence nobody would predict from reading it. A float DIVIDE
produces infinities where the divisor is zero, so `getMin()`/`getMax()` can be `±Infinity`,
and `(int)Math.round(double)` is **two** narrowings: `Math.round(+Infinity)` is
`Long.MAX_VALUE` and `(int)` of that is **-1**. `if (max<min) return` runs *before* the
rounding, and `+Infinity < -Infinity` is false, so the guard does not catch it. `a8 / a32`
Divide is a row of the reference and it stores the display range `(-1, -1)`;
`image_plus.java_round_to_int` is the transcription, and a plain `java_round` raises
`OverflowError` there — Python's answer, not ij1's.

## 3. `ShortBlitter`'s MULTIPLY overflows int32, so two bright images go black

`(srcPixels[i]&0xffff) * (pixels[j]&0xffff)` is an **int** multiply, and 65535² is
4,294,836,225 — which does not fit. It wraps negative, and the guard immediately after is
`if (dst<0) dst = 0`, so the clamp that looks like it protects the bottom of the range is what
turns saturation into **zero**:

```
a16 * b16, both 65535 at (6,0)   ->  0        (Add at the same pixel -> 65535)
a16 * b16, 300 * 2               ->  600
32767 * 65535 = 2,147,418,113    ->  65535    just under 2^31, so it clamps normally
```

Measured, and it is in the reference's `probes` column at `6,0` for every 16-bit row so it
cannot be lost. `ByteBlitter`'s MULTIPLY cannot overflow (255² = 65025), so the two integer
blitters are **not** one implementation with a width substituted — `blitter._wrap_int32` is
the difference and it is called from one arm of one of them.

Four more places the four blitters refuse to be one loop:

* **Integer DIVIDE's zero arm is the type's maximum**: 255 on 8-bit, 65535 on 16-bit, 255
  **per sample** on RGB. Not 0, and with no preference near it — the float blitter is the
  only one with a choice.
* **`ShortBlitter` carries both clamps on ADD, SUBTRACT and DIFFERENCE where `ByteBlitter`
  carries one each**, and two of the six are unreachable: a sum of two unsigned shorts cannot
  be negative and an absolute difference cannot exceed 65535. Transcribed because they are
  ij1's lines and inert either way.
* **`ColorBlitter` re-imposes the alpha byte** — `0xff000000 +`, an addition — on every mode
  that reaches the arithmetic loop, and preserves it on the three copy modes, which assign
  the packed int whole.
* **`FloatBlitter`'s MIN and MAX are comparisons, not `np.minimum`.** `if (src<dst) dst = src`
  is false for NaN on either side, so a NaN destination stays and a NaN source is ignored;
  `np.minimum` propagates and disagrees in both directions. And its AND/OR/XOR go through
  Java's `(int)` cast — `float_processor.java_int`, so NaN is 0 and out of range saturates.

## 4. Three things decide the output type, and the option string is only one

`calculate:146-149`:

```java
if (img1.getCalibration().isSigned16Bit() || img2.getCalibration().isSigned16Bit())
    floatResult = true;
if (floatResult && !(img1.getBitDepth()==32 && img2.getBitDepth()==32))
    createWindow = true;
```

Measured consequences, all in the reference:

- **`32-bit` without `create` still returns a new image.** `returned=new`, `bits=32`. The
  second clause promotes it, because the inputs are not both already 32-bit. So the five
  modifier strings are four behaviours, and "in place" is available only when `32-bit` is
  absent — or when both inputs already are.
- **A signed 16-bit calibration forces 32-bit for every option string**, the bare one
  included — `bits=32` on all five. So a transcription that read the type off the options
  would be wrong on any image `Image ▸ Properties` has marked signed. And it is a **table**
  and not the coefficients that does it: `ImagePlus.getProcessor:982-985` installs
  `cal.getCTable()` and `convertShortToFloat:235` indexes it, so `calibration.c_table`
  builds the 65,536 entries `make16BitCTable` builds and `cTable[0]` is `-32768.0`. Without
  it those 65 rows come back at 0 — every one wrong in the same direction, which is the kind
  of agreement that reads as correct.
- **`stack` on single-plane images is inert**, and stays in place: `processStack &&
  (size1>1||size2>1)` (`:153`) is false, so it falls through to `doOperation`.
- **`rgb` is about `ip2` and nothing else** (`:256`), so `floatResult` converts the *source*
  when the source is not RGB and converts the **result** when it is (`:266-267`). Hence
  `a8 / rgb` with `32-bit` gives a 32-bit answer and `rgb / a8` with `32-bit` gives a 24-bit
  one. The in-place half of `:266-267` is **unreachable and provably so**: `floatResult && rgb`
  means `img2` is 24-bit, so `:148-149` already forced `createWindow`. Which is fortunate —
  ij1 would rebind `ip1` to a new processor and then `updateAndDraw` the old one, losing the
  conversion.
- **`floatResult` tests `"32"`, not `"32-bit"`** (`:106`), so `"add 320"` asks for a float
  result. And the three modifier tests are on the **original-case** string where
  `getOperator` lowercases a local copy, so `"Add Create"` does not create a window.

## 5. The preference that reaches the pixels

`FloatBlitter.divideByZeroValue` is `(float)Prefs.getDouble(Prefs.DIV_BY_ZERO_VALUE,
Float.POSITIVE_INFINITY)` (`FloatBlitter.java:15`), settable from
`Edit ▸ Options ▸ Misc...`, and `DIVIDE` branches on it:

```java
boolean useDBZValue = !Float.isInfinite(divideByZeroValue);
...
if (useDBZValue && src==0.0) pixels[dstIndex] = divideByZeroValue;
else                         pixels[dstIndex] = pixels[dstIndex]/src;
```

So **the default disables the feature the key names.** Beside it,
`if (divideByZeroValue==Float.MAX_VALUE) divideByZeroValue = Float.POSITIVE_INFINITY`
(`:16-17`), which quietly rewrites one specific stored value into the sentinel — `3.4028235E38`
and `Infinity` cannot be told apart from the pixels.

[ADR 0011](../adr/0011-preferences.md) required a new command to register its key with the
ij1 site that reads it, and `prefs.DIV_BY_ZERO_VALUE` is that entry — **the first in the
registry whose value changes pixel data** rather than a size, a colour, a dialog default or a
folder, and the first whose load site is a `static {}` block. The ADR's amendment records the
third thing: ij1 reads this key **once per JVM** and never re-reads it, so PyFiji's
session-scoped `set` is not a divergence here at all.

The team's own file has `div-by-zero=Infinity` — ij1's default — so at their setting the
branch is off and float division runs IEEE-style, giving `-Infinity`, `Infinity` and `NaN`
(measured at `0,0`, `6,0` and `3,0` of the `a32/b32` rows). The reference records the value in
a `dbz` column so that claim is checkable rather than asserted.

Integer `DIVIDE` has no such preference and no such arm: `src==0` gives **255** on 8-bit and
**65535** on 16-bit, unconditionally.

## 6. Where the code went, and why not in one module

    ij1/blitter.py           Blitter.java + the four implementations. Five files in one
                             module, for the reason `image_window.py` holds four: an
                             interface of 15 constants and one method, four times over.
    ij1/image_processor.py   ImageProcessor.java — the `Plane` value object, the four
                             `convertTo*` doors and the `copyBits` dispatch.
    ij1/type_converter.py    all eight per-pair conversions and all four dispatchers,
                             where it held one conversion before.
    ij1/{byte,short,float,color}_processor.py    one `copy_bits` each, plus
                             `setPixels(int,FloatProcessor)` on the two integer ones.
    ij1/image_calculator.py  the command.
    ij1/calibration.py       `getCTable`'s 16-bit arm and `calibrated()`.
    ij1/image_plus.py        `processor()`, `reset_min_and_max()`, `java_round_to_int()`.

**`Plane` is not the `ImageProcessor` ADR 0007 declined.** That decision was about the
*drawing* path, where a plane is all a caller needs, and it holds there. It stops holding
here: `convertToByte(true)` reads the source's display range, colour model and calibration
table, none of which the pixels or the `ImagePlus` behind them can supply — ij1's are per
*processor* and a stack has one per slice. So `Plane` is a frozen parameter object with no
ROI, no mask, no snapshot, no threshold, no interpolation, no drawing and no mutation of its
own metadata. The alternative was a six-element clump threaded through four coercion paths
and two blitter layers.

**One equivalence is asserted rather than assumed.** `ImageProcessor.resetMinAndMax` is four
overrides — `setMinAndMax(0,255)` for byte, `findMinAndMax` for short and float, nothing for
RGB — and in PyFiji "range unset" already derives exactly those four answers. So
`image_plus.reset_min_and_max` is one line rather than four branches, and
`test_reset_min_and_max_is_the_processors_method_and_not_resetDisplayRange` pins the
equivalence: two spellings of one rule is how they drift. It is also **not**
`ImagePlus.resetDisplayRange`, which carries a `defaultMin`/`defaultMax` pair and the
`Appearance` pane's 16-bit range — so a 16-bit calculator result gets the data range even on
an install whose Appearance says 0..4095.

Three Python-level deferred imports, each standing where ij1 has a genuine cycle between
classes: `image_processor.copy_bits` (Java's vtable), `float_processor.copy_bits` and
`color_processor.copy_bits`. Named at each site rather than worked around.

## 7. The mutation pass, which is where four of the eighteen pairs came from

**103 mutants, 20 survivors, and the survivors are the whole value of the pass.** A 1040-row
digest match kills arithmetic mutants in one or two seconds each — every clamp, every
overflow, every coercion, both stack rules, the operator scan, all four type-promotion
clauses. What it cannot see is a branch no specimen reaches, and that is what survived.

**One survivor was a real divergence.** `ImageProcessor.resetMinAndMax()` is an *empty body*
at `:500` and `ColorProcessor` **does not override it** — so an RGB processor's display range
is left alone, where PyFiji's one-line `reset_min_and_max` cleared it and answered 0..255.
`image_plus.reset_min_and_max`'s own docstring listed the empty body correctly and the code
cleared anyway, which is exactly the drift a second spelling of a rule invites. Reachable and
observable: `Cardio (RGB DICOM)` opens at 0..254 because `DICOM.run` applies its window tags,
and an in-place calculation on it must not quietly widen that to 255. Fixed, and all four arms
of the method are now driven.

**Two survivors asked for reference rows** rather than tests — `rgb / rgb` and `a8 / stack8`,
above. **Six asked for tests** of arms the reference cannot reach: a non-zero blit offset (the
command always passes (0,0), so the two subtractions in `srcIndex` are the identity there),
`DIFFERENCE` on a negative zero, `MAX`'s NaN comparison where only `MIN`'s was driven, the
`img1.getWindow()==null` conjunct at `:157-158` where the reference's images never have
windows, `convertFloatToShort`'s scaling arm, and the stack path's `getType()!=GRAY8` where
`doOperation` asks `!(ip1 instanceof ByteProcessor)` — two tests that disagree on exactly
`COLOR_256`.

**Three were the instrument testing itself**, and this is the second time the repo has needed
that: deleting `after1_md5`, `probes` and the input-digest check from `--compare` all survived,
because a comparison PyFiji passes cannot fail by asking *fewer* questions. #104 found the same
shape in a reference's unread columns. `test_the_comparison_reads_every_result_column_the_reference_records`
now accounts for every column of the header and drives each compared one with a corrupted row.

**And seven cannot change an answer**, named rather than asserted per `CONTEXT.md`'s
thirty-ninth caution, with `test_the_inert_survivors_are_named_rather_than_asserted` pinning
the *reasons*: an empty intersection writes nothing either way; halving is exact in binary and
numpy does not upcast a float32 array by a Python scalar; the destination array's dtype is the
narrowing that `java_float` looks like it performs; `setPixels`' `+0.5f` and its clamp ordering
agree on every value because the bounds are exactly representable and truncation is monotonic;
`make16BitCTable`'s `(float)` cast cannot lose a bit of `i - 32768`; and
`getProcessor`'s `cal.calibrated()` guard excludes exactly the calibrations `makeCTable`'s own
`else` already returns null for.

One survivor turned out to be a **correction to this document**: the `(max-min)==0` guard in
`convertFloatToShort` is inert on a *derived* collapsed range, because every pixel then equals
the window and `0.0 * Infinity` is a NaN whose `(short)` cast is the same 0 the guard produces.
It is live only for an explicitly *set* collapsed range, where the two spellings give 2 and
65535.

## 8. What is refused, and what is left

Every refusal is narrow and names the door:

* **`IJ.setupDialog(img1, PlugInFilter.NO_CHANGES)`** (`:163`) — the *Process all N slices?*
  box, reached only from the **menu** with a stack in front. It belongs to `PlugInFilter`'s
  protocol ([#106](https://github.com/aseeber/PyFiji/issues/106)) and not to this command, so
  a click with a single image works and a click with a stack says which dialog is missing.
  `ImageCalculator.run(img1, img2, "... stack")` reaches `doStackOperation` without it.
* **`duplicateStack`** (`:310-347`), which `doStackOperation` needs when `createWindow` is
  true — reachable through `"add create stack"` and through no menu path, and the reference
  sweeps no option string that reaches it. It drags in `CompositeImage` cloning, hyperstack
  dimensions and `createEmptyStack`.
* **The `Recorder` block** (`:176-189`) and **`Undo.reset()`** in `doStackOperation` (`:216`)
  — the second named rather than called, so the day `duplicate_stack` arrives the omission is
  visible.
* **The batch-mode window selection** (`:214-215`, `:251-252`), which needs
  `Interpreter.isBatchMode()`: the condition cannot be true rather than the branch being
  skipped.

Three gaps in the **evidence**, named here rather than discovered later:

1. **The display range is not swept.** The reference opens each specimen and takes whatever
   range `Opener` left, and an 8-bit destination coerces its source with
   `convertToByte(true)` — so the range is an input to those rows and it has one value per
   specimen. This is the largest known gap, and it is the same shape as #85's: the unit test
   `test_the_display_range_of_the_source_is_an_input_nothing_names` drives it directly, so
   the *rule* is asserted even though ij1's own bytes are not.
2. **`div-by-zero`'s finite arm is unmeasured**, because no `IJ_Prefs.txt` in this repo
   carries one. Asserted from unit tests against the source rather than against ij1.
3. **`TypeConverter.convertFloatToByte`'s non-scaling branch** and
   `convert_short_to_byte`'s, both of which need `ImageConverter.setDoScaling(false)` — public
   API that macros call and nothing here does. Transcribed, unasserted by the reference.

And the row's own residue, which is not this ticket's: `Process ▸ Image Calculator...` has no
photograph. Its dialog is three `Choice`s and two `Checkbox`es over `GenericDialog`, whose
layout is measured against Fiji's own for
[#37](https://github.com/aseeber/PyFiji/issues/37)'s ZProjection box and asserted coordinate
by coordinate — so confirming this one is a HITL sitting with #73's harness rather than a gap
in a rule.
