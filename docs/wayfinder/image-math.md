# `Process ▸ Math ▸ Multiply...`, one class behind nineteen rows, and a mask that hangs on `(short)255`

What [#95](https://github.com/aseeber/PyFiji/issues/95) found building
`ij.plugin.filter.ImageMath`'s `mul` arm and the `ImageProcessor` methods under it. The
reference is [`image-math-reference.tsv`](image-math-reference.tsv) — 423 rows measured from
`ij-1.54p.jar` by [`tools/image_math_reference.js`](../../tools/image_math_reference.js) with
**no Fiji running and no file opened** — and [`image-math-env.tsv`](image-math-env.tsv) records
the run's own conditions. [`tools/image_math_survey.py`](../../tools/image_math_survey.py)
`--compare` diffs PyFiji against every cell;
[`tests/test_image_math.py`](../../tests/test_image_math.py) defends the same claims off the
committed file.

| | before | after |
| --- | --- | --- |
| `ImageProcessor` methods that write pixels | 0 | **2** — `multiply(double)`, `threshold(int)` |
| reference rows | — | **423**, every one answered |
| cells agreeing with ij1 | — | **all 2538** |
| rows refused by name in `--compare` | — | **0** |
| `ij/plugin/filter` classes transcribed | 3 | **4** |
| rows refusing at `PlugInFilterRunner` | 3 | **5** |
| mutants over the new arithmetic | — | **31, 28 killed** |

## 1. The ticket asked for one row and two fell out of three lines

`ImageMath.java:61-67`:

```java
} else if (arg.equals("mul")) {
    ip.multiply(mulValue);
} else if (arg.equals("div")) {
    if (mulValue==0.0&&imp.getBitDepth()!=32)
        return;
    else
        ip.multiply(1.0/mulValue);
```

`div` is `mul` behind one guard. Refusing it while `multiply` was built would have been the
shape [ADR 0018](../adr/0018-refusal-classes.md) calls a lie about a class PyFiji has: a
`NotTranscribed` naming arithmetic that is present. So both arms are built and both labels are
registered — flagged here rather than taken silently, because the ticket named one row.

**The other seventeen arms refuse by name, and each names an `ImageProcessor` method rather
than this class.** `image_math.NOT_TRANSCRIBED` is that table, and
`test_every_arm_of_the_menu_row_is_built_or_named` asserts it partitions
`command-inventory.tsv`'s nineteen args with `BUILT` — a count no prose can keep true.

> **The ticket says the class backs 14 rows; the inventory says 19.** `math01` to `math19` in
> `IJ_Props.txt`, all with `klass` = `ij.plugin.filter.ImageMath`. Not a scope change either way
> — the leverage argument holds harder at 19 than at 14 — but it is the number the test reads, so
> it is written down here rather than left as a discrepancy between a ticket and a table.

## 2. `MECHANISM_GAPS`' unit had to narrow from the class to the arm

> **The first paragraph is superseded by
> [#145](https://github.com/aseeber/PyFiji/issues/145); the rest of the section is not.**
> `GUI.newNonBlockingDialog`'s **else-arm** returns the plain `GenericDialog` PyFiji has, and
> `Prefs.nonBlockingFilterDialogs` is clear here and by ij1's default — so both rows run, and
> what they refuse is `IJ.setupDialog` with a stack in front. The *narrowing* argument below is
> what made that legal: `MENU_ROWS` is per label, so two of nineteen arms could be lifted and
> seventeen kept refusing by class. See `docs/wayfinder/non-blocking-dialogs.md`.

`ImageMath implements ExtendedPlugInFilter`, so a click needs `PlugInFilterRunner` and, behind
it, a non-blocking `GenericDialog` with a preview checkbox — the same two-mechanisms-in-one
`Gaussian Blur...` waits on. `Multiply...` and `Divide...` are `executer.MECHANISM_GAPS`'
fourth and fifth entries, and all five name one mechanism.

But that table's stated discipline was *"a label lands here when its ij1 class is
transcribed"*, and this is the first class that backs **more than one row** — nineteen of them.
Taken literally it would have put all nineteen `Process ▸ Math` labels in the table on the
strength of `ij1/image_math.py` existing, when seventeen of them are `NotTranscribed` inside
that file. Seventeen inert entries that look like coverage is `CONTEXT.md`'s fifteenth caution.

So the unit is the **arm**: a label lands there when its own arm is built and the runner is the
only thing left. The other seventeen keep answering `NotBuilt` with
`ij.plugin.filter.ImageMath`, which is true of them — the class is where their work would go
and it has not been done.

## 3. `(short)255`, and the mask the plugin builds out of it

`ShortProcessor.threshold(int)` (`ShortProcessor.java:1202-1210`) writes **`(short)255`**, not
`65535`. That is the reason this ticket exists: `smFRETAnalyzer.createOverlapMask` follows
`imp.threshold(190)` with `imp.multiply(1.0/255.0)` and then compares the result against `0`
and `1`. With 255 the division gives exactly those two integers; with 65535 the next line would
have produced 257 and every comparison would have failed.

Measured, in the `pair` group — the two lines on all seven specimens:

| type | after `threshold(190)` then `multiply(1/255)` | a mask? |
| --- | --- | --- |
| 8-bit | 0 and 1 | **yes** |
| 16-bit | 0 and 1 | **yes** |
| 32-bit | every pixel scaled by 1/255 | **no** |
| RGB | per-channel LUT, alpha forced to 255 | no |

**Two of the four `threshold(int)` implementations are empty bodies** —
`FloatProcessor.java:1105` and `ColorProcessor.java:1416` are literally
`public void threshold(int level) {}`. So the plugin is **one image type away from a silent
no-op**: had `overlapSumImage` come back 32-bit rather than 16-bit, `threshold(190)` would have
done nothing, the multiply would have scaled the whole plane, and every mask would have been
uniform with no error anywhere. It comes back 16-bit because `transformImagePlus` ends in
`imp.convertToShort(false)`.

> **And 8-bit works too, which is a correction to this project's own earlier reasoning.**
> [#95's own ticket body](https://github.com/aseeber/PyFiji/issues/95) and
> [`smfret-calls.md`](smfret-calls.md) both explained the mask by way of `ShortProcessor`'s
> arm, as though 16-bit were what made it come out right. The `pair` group says an 8-bit
> image gives 0 and 1 as well: `round(0/255)` is 0, `round(255/255)` is 1, and the 256-entry
> LUT has no opinion about which type produced the 255. The fact that mattered was
> `threshold`'s **255**; the pixel type mattered only in that two of the four types do not
> threshold at all. The narrower claim is the true one, and the hazard is unchanged.
>
> **Do not read that as "an 8-bit mask would have been fine"**
> ([#84](https://github.com/aseeber/PyFiji/issues/84),
> [`affine-fit.md`](affine-fit.md) §6). These two lines are type-blind, and the line *above*
> them is not: `ImageCalculator.run(t, s, "add create")` with an 8-bit destination sends its
> 16-bit source through `convertToByte(doScaling=true)`, so the sum saturates at 255 where the
> 16-bit arm reaches 217. Measured end to end, an 8-bit `createOverlapMask` produces a mask
> that is still two-valued, still 0 and 1, and **wrong on 1998 pixels** — which is the shape
> this warning has all along: the failure is quiet and the correct-looking arm is the one the
> plugin happens to take. The claim above is about `threshold` and `multiply`, and it stops
> there.

`threshold(int)` has **no menu row and can never have one**: it is abstract at
`ImageProcessor.java:2285`, and across the whole of 1.54p's `ij/` tree the only `.threshold(`
call site is `Binary.java:172`, which uses the *two*-argument form. It is plugin-only API, which
is why it arrives here through a plugin's source rather than through the command inventory.
Re-verified for this ticket rather than inherited: `grep -rn "\.threshold("` over the pinned tag
finds three hits, and the other two are in ij1's own `tests/` tree
(`ByteProcessorTest.java:1214` and `ShortProcessorTest.java:839`), which is not in the shipped
jar. Worth the extra clause, because *"exactly one"* and *"exactly one that ships"* are different
claims and only the second is what the sentence needs.

## 4. Three ways `multiply` is not multiplication

**The 256-entry LUT, on two of the four processors.** `ImageProcessor.process(int,double)` is
`private`, so it is not overridable: `multiply` reaches it unless the subclass *redeclares
`multiply` itself*. `ShortProcessor:603` and `FloatProcessor:531` do; `ByteProcessor` and
`ColorProcessor` do not. The consequence is a **clamp at 255** on the two that inherit it, and
one ramp in two pixel types shows it — `multiply(100)` sends every 8-bit pixel above 2 to 255
and reaches 25500 on 16-bit. `ramp8`'s output row *is* ij1's table, because that specimen holds
0..255 in order and `applyTable` maps it to `lut[0..255]` in order; no reflection into a
`private` method was needed to read it.

**`(int)Math.round(...)` is two narrowings and both bite.** `Math.round(double)` returns a
`long` and the assignment truncates it to `int`, so:

| argument | 8-bit and 16-bit result | why |
| --- | --- | --- |
| `+Infinity` | **every pixel 0** | `Long.MAX_VALUE`, low 32 bits `-1`, clamped up to 0 |
| `-Infinity` | every pixel 0 | `Long.MIN_VALUE`, low 32 bits 0 |
| `NaN` | every pixel 0 | `Math.round(NaN)` is 0 |
| `1e6` on 1000 | 65535 | `1e9` fits an `int`, clamps high |
| `1e6` on 32768 | **0** | `3.2768e10` wraps to `-1591738368`, clamps low |

The floor, not the ceiling — which is the opposite of what the expression suggests, and the
last two rows are what separate the narrowing from a blanket "non-finite goes to zero" rule.
A 32-bit image keeps its infinities, because its arm has no round and no clamp at all.

**The signed offset cancels for ADD and does not for MULT.** `process` brackets its switch with
`v1 = pixel - offset` and `v2 += offset`, where `offset` is 32768 when `isSigned16Bit()`. #93
proved by mutation that for ADD the two lines are the identity and dropped `short_processor.
add`'s parameter accordingly. For MULT the multiplication happens *between* them, so the product
is taken about 32768 instead of about 0: `multiply(0)` writes all-zeros on an unsigned plane and
all-**32768** on a signed one. That is `CONTEXT.md`'s fortieth caution satisfied rather than
dodged — `multiply`'s `signed_16_bit` parameter earns its place because a reference row separates
its branches, where `add`'s could not.

`isSigned16Bit()` is also a **third spelling of "signed"**: `ShortProcessor.java:1264-1266`
tests `cTable[0]==-32768f && cTable[1]==-32767f` — two entries of the calibration *table* —
where `Calibration.isSigned16Bit` (`Calibration.java:489-492`) tests the calibration
*function* and its coefficients. Two predicates over two different fields for one concept.

## 5. The display range moves differently on every pixel type

`ShortProcessor.process` reads `getMin()`/`getMax()` at `:481-484` **before** the switch, for
every op including MULT, which MULT's own arithmetic never uses. `FloatProcessor.process` reads
them only inside `if (op==INVERT)`. So:

| type | display range after `multiply(0)` | mechanism |
| --- | --- | --- |
| 16-bit | the **pre**-multiply range | `process` cached a `findMinAndMax` it did not need |
| 32-bit | the **post**-multiply range | `minMaxSet` untouched, so the next read rescans |
| 8-bit / RGB | `0/255` | field initialisers, no scan behind them |

`multiply(0)` is the argument that separates the first two, because the post-multiply range is
`0/0` on both types and the pre-multiply one is not. A range that was *set* is carried verbatim
on all four, because `ShortProcessor.findMinAndMax` returns early when `fixedScale` is true.

`threshold` has its own asymmetry: `ShortProcessor.threshold` ends in `findMinAndMax()` at
`:1209` and `ByteProcessor.threshold` does not, so a 16-bit threshold moves the range and an
8-bit one cannot — and the same `fixedScale` early return means it moves it only when no range
was set. **That last clause survived a mutant** until the `range` group grew twelve threshold
rows; see §7.

> **The two together are two bytes of a real file**, measured at
> [#133](https://github.com/aseeber/PyFiji/issues/133). smFRETanalyzer's `createOverlapMask`
> calls `threshold(190)` and `multiply(1.0/255.0)` on consecutive lines of a 16-bit plane, so
> the first sets the range to 0..255 and the second rewrites every pixel to 0 or 1 **without
> touching it**. That mask is `images[0]` of a `Concatenator` call, so the range reaches the
> result, and `FileSaver` writes it into `ImageDescription`: `_spotf_masks.tif` says
> `max=255.0` for a mask that maxes at 1. It was the *whole* difference between the port's
> file and ij1's on the first probe run — both 262 144-byte slices matched. The table above
> reads like a curiosity about `multiply(0)`; it is the reason a digest moves.

## 6. `multiply` walks the roi and `threshold` ignores it, which is why one has no parameter

ij1's `process` loops `roiX/roiY/roiWidth/roiHeight`. `ByteProcessor.threshold` and
`ShortProcessor.threshold` loop `i<width*height`. Two methods on one class, one respecting a
selection and one not — the kind of thing a transcription assumes rather than measures, so the
`roi` group sets the same rectangle on the same specimen and calls both. The three thresholded
digests are identical whatever the rectangle was.

`image_processor.multiply` therefore takes **no roi parameter**: for MULT the LUT is built from
the value alone and every arm is a per-pixel expression, so a roi is purely the loop's bounds
and `out[y0:y1, x0:x1] = multiply(pixels[y0:y1, x0:x1], value)` is exact. `pyfiji_row` drives
the `roi` rows that way against ij1's own. It would **not** be exact for `INVERT`, `GAMMA`,
`LOG` or `EXP`, whose 16-bit arms read the whole plane's range, so the claim is about MULT and
stops there.

**One group is deliberately narrower than the others.** `rgb` is absent from `range`:
`ColorProcessor.setMinAndMax` does not store a range and stop — it builds a 256-entry table and
rewrites all three samples of every pixel (`ColorProcessor.java:181-185`) — so an rgb row there
would measure #55's method composed with this one, and `process` never reads a range on the RGB
path anyway. Excluded rather than driven, and asserted absent in
`test_the_references_own_shape_is_asserted_and_not_only_its_cells` so a later reader does not
read the gap as an oversight.

## 7. The mutation pass: 31 mutants, 28 killed, and the three survivors are proofs

Round one ran 29 mutants (one skipped for an ambiguous pattern) and left four survivors. One was
a real gap and three are equivalent by construction. `build/` is git-ignored and no ticket has
committed a mutation harness, so the verdicts are here — #93's lesson, that a pass whose evidence
lives only in an ignored log is a claim rather than a measurement.

| mutant | verdict |
| --- | --- |
| lut: round becomes truncate | killed |
| lut: table is 255 entries | killed |
| lut: clamp high becomes 256 | killed |
| lut: no low clamp | killed |
| short: offset unconditionally 32768 | killed |
| short: offset unconditionally 0 | killed |
| short: offset not added back | killed |
| short: clamp high 32767 | killed |
| short: no low clamp | killed |
| short: scalar round instead of the array rule | killed |
| float: argument kept as a double | **survived — equivalent, §7a** |
| float: product in float64 | **survived — equivalent, §7a** |
| colour: table not widened | killed |
| byte threshold: no +1 | killed |
| byte threshold: upper bound 256 | **survived — unreachable, §7b** |
| byte threshold: strict comparisons | killed |
| short threshold: writes 65535 | killed |
| short threshold: strict `<` | killed |
| threshold: float arm is not the identity | killed |
| threshold: 16-bit range always carried | survived round one, **killed by twelve new rows** |
| multiply: 16-bit range not carried | killed |
| multiply: 32-bit range carried like the 16-bit one | killed |
| signed: predicate reads only entry 0 | killed (by the suite; `--compare` could not) |
| row: canceled not read first | killed |
| row: div guard ignores the bit depth | killed |
| row: div guard tests 24 instead of 32 | killed |
| row: the default multiplier is 2.0 | killed — by the 423rd row, see below |
| row: div multiplies instead of dividing | killed |
| round array: no NaN arm | killed |
| round array: saturates to 0 instead of LONG_MAX | killed |
| round array: no int32 wrap | killed |

**The one real gap.** *"threshold: 16-bit range always carried"* replaced
`if plane.dmin is not None:` with `if False:`, so the post-threshold scan was applied whether or
not a range had been set. It survived because the `range` group was multiply-only: 410 rows and
not one of them thresholded a processor whose range was fixed. Twelve rows later — the four
`range` specimens x three ranges, at `threshold(190)` — it is dead. That is the shape a mutation
pass is for: the survivor named a missing *specimen*, not a missing test.

**A 423rd row came out of the code review rather than the pass**, and it is the same lesson from
the other side. `image_math.DEFAULT_MUL_VALUE` was `1.25` copied out of `ImageMath.java:22` — and
`:38`'s `private double mulValue = defaultMulValue` makes it *reachable*, so it was a constant
that could have been checked and was not. Its row leaves `mulValue` alone and records what ij1
then does to `ramp8`; the answer is byte-identical to the explicit `1.25` row on the same
specimen, and a mutant moving the literal now dies. The review also deleted five sibling
constants — `defaultAddValue`, `defaultMinValue`, `defaultMaxValue`, `defaultAndValue` and
`defaultGammaValue`, plus five `showDialog` titles — because their arms refuse and *no* reference
can reach them, which is #87's caution: a constant a reference cannot check has no business being
written down. One of seven was checkable; it is now checked, and the other six are named without
being valued.

### 7a. Two spellings of `(float)value` that cannot differ

`float_processor.multiply` writes `c = java_float(value)` and then multiplies in float32. Both
mutants of that line survived all 423 rows, and neither is luck:

* **`c = float(value)`.** A Python float is a *weak* scalar under NEP 50, so multiplying a
  `float32` array by one narrows it first — numpy implements `(float)value` for free.
* **computing the product in float64 and narrowing afterwards.** Bit-identical, provably: a
  float32 x float32 product needs at most 24+24 = 48 significand bits, so the float64 multiply
  is *exact* and the narrowing rounds exactly once — the same single rounding IEEE float32
  multiplication does.

`test_the_two_spellings_of_the_float_cast_are_provably_one_answer` sweeps 200,000 pseudo-random
values scaled to the top of the float32 range plus the subnormal, overflow and NaN/infinity
cases, because *"48 <= 53"* is an argument about the normal range and the specials are where
such arguments fail.

So the explicit cast buys a **statement**, not an answer — and the docstring now says that,
where its first draft claimed a float64 product *"would differ on the last bit of most
pixels"*. It would not. The claim that survives is narrower and true: multiplying by the
**un-narrowed double** is a real divergence, and that is what the test asserts.

### 7b. An upper bound no input can reach

`threshold(level)` forwards `(level+1, 255)`, and `v > level2` is tested against a value that
came out of a `uint8` — so 255 and any larger literal give the same answer for every possible
input. Raising it to 256 survives. Killing it would mean asserting the *argument* of an internal
call rather than an answer, which is #68's rule declining. Named as redundant in
`byte_processor.threshold_two`'s docstring, with the part that *is* assertable asserted:
`threshold_two`'s upper bound does discriminate below 255, for the levels ij1's own
`Binary.java:172` would pass.

## 8. `ImageMath`'s static initialiser reads a preference, which is #89's hazard at its sharpest

Line 27 of the class is

```java
private static String defaultMacro = Prefs.get(MACRO_KEY, "v=v+50*sin(d/10)");
```

a **static field initialiser that calls `Prefs.get`**. So `Java.type("...ImageMath")` cannot be
moved earlier in the reference without having consulted this machine's preferences first. The
env table reads `ijPrefs.size()` three times — before the type resolves, straight after, and at
the end of the sweep — so a load could be attributed to the class rather than to the run. All
three are 0, which is what licenses `MACRO_KEY`'s default being the literal in the source rather
than a guess.

## 9. Two bugs the reference found in three lines of PyFiji

Both were in `ImageMath.run`'s `div` guard, and both were found by a single reference row —
`row f32 ImageMath.run(div) val=0`:

* **`ImagePlus.bit_depth` is a method, not a property.** `self.imp.bit_depth != 32` compares a
  bound method to an integer, which is always true, so a 32-bit divide-by-zero took the *return*
  branch instead of falling through.
* **Java's `1.0/0.0` is `+Infinity`; Python's raises.** JLS §15.17.2. The guard lets
  `mulValue == 0` through on exactly the 32-bit path, so the only way to reach `:67` with a zero
  divisor is the way ij1 intends — and `ZeroDivisionError` there would be Python's answer rather
  than ij1's. Written with numpy so the IEEE result comes out.

Three lines, two mistakes, one row. Which is the argument for a reference over a reading, on a
guard whose short-circuit and whose exceptional arithmetic are both invisible in the source.
