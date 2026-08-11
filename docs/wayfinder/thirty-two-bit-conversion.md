# `Image ▸ Type ▸ 32-bit` — what the calibration does on the way through

Findings for [#92](https://github.com/aseeber/PyFiji/issues/92). The reference is
[`convert32-reference.tsv`](convert32-reference.tsv): **174 rows** measured from
`ij-1.54p.jar` with **no Fiji running and no file opened**, seven groups over 26 specimens,
and every cell agrees except the two named in §9. The environment is
[`convert32-env.tsv`](convert32-env.tsv).

The sibling arm, `8-bit`, is [`eight-bit-conversion.md`](eight-bit-conversion.md) (#59) — and
it was measured against a **running Fiji**, because #85's `jjs` instrument did not exist yet.
That difference is worth carrying: this reference was re-run **five times** while its
specimens were sharpened, and each run is five seconds with nothing that could touch
`IJ_Prefs.txt`.

## 1. The pixels are the easy half

`ImageConverter.convertToGray32` is twenty lines and the arithmetic is already transcribed —
`TypeConverter.convertToFloat`'s four arms landed with #86. What #92 is about is the
**display range**, because the method brackets the conversion with two calibration mappings:

```java
Calibration cal = imp.getCalibration();
double min = cal.getCValue(imp.getDisplayRangeMin());     // :177
double max = cal.getCValue(imp.getDisplayRangeMax());     // :178
...
imp.setProcessor(null, ip.convertToFloat());              // :186
imp.setCalibration(cal);                                  // :187
IJ.setMinAndMax(imp, min, max);                           // :188
```

and `IJ.setMinAndMax`'s private four-argument form begins `min = cal.getRawValue(min)`
(`IJ.java:1405-1408`). Read as a pair those are inverses, so the obvious conclusion is that
the two lines cancel and one of them could go.

**They do not cancel, because the calibration is destroyed in between.**
`ImagePlus.setProcessor` reaches `setType`, which calls
`getLocalCalibration().setImage(this)` whenever the type actually changed
(`ImagePlus.java:1414-1418`), and `Calibration.setImage` **disables the density calibration
for a 32-bit image** (`Calibration.java:290-294`). So `getRawValue` is asked of a
`function == NONE` calibration and is the identity — and the stored range is the
**calibrated** one, which is what the calibrated pixels need.

A transcription that kept the calibration would take a signed 16-bit image's pixels to
-32768..32767 and put its display range back at 0..65535. The `s16` and `s16r` rows are the
measurement: `-32768/32767` and `-22768/17232`.

## 2. The same expression, asked twice, answers differently

`cal` is the **live** object — `ImagePlus.getCalibration` returns the field, not a copy, when
there is no global calibration (`:2731-2739`) — so nothing has to *assign* to it for its
answer to change. `StackConverter.convertToGray32` asks twice, twenty-three lines apart:

| line | what it asks | answer | what it decides |
| --- | --- | --- | --- |
| `:197` | `cal.calibrated()` | **true** | drops the channel LUTs |
| `:220` | `!cal.calibrated()` | **true** (so: not calibrated) | restores the display range |

and between them sits `:212`'s `imp.setStack(null, stack2)`.

The `live` group is two rows for exactly that, and the specimen it needs is `stcal8`: a
calibrated 8-bit stack, which comes out of `StackConverter` at `0..255` over pixels that are
now `102.5..227.5`, and out of `ImageConverter` at `100..227.5`. That is the difference §3 is
about.

**The control is in the same group**: an image whose type does *not* change takes `setType`'s
early return, and its calibration survives.

## 3. `32-bit` is the one row of the submenu whose stack path is not `StackConverter`'s

`Converter.convert`'s stack branch sends `8-bit`, `16-bit`, `RGB Color`, `RGB Stack`,
`HSB Stack`, `HSB (32-bit)`, `Lab Stack` and `8-bit Color` straight to `StackConverter`
(`:72-91`). `32-bit` goes to `ImageConverter` (`:76-77`), which delegates onward at `:180` —
and adds two things on the way:

* its own **type guard** (`:174-175`), so a stack of the wrong type refuses here rather than
  inside `StackConverter`; and
* the **`IJ.setMinAndMax`** at `:181`, which is what corrects §2's leftover.

Measured as the `ic`/`sc` pair on `sts16`: `0/7232` through `ImageConverter` and
`32768/40000` through `StackConverter` direct.

## 4. A `ClassCastException` a click can reach, after the conversion has landed

`StackConverter.convertToGray32` ends:

```java
if (imp.isHyperStack() && luts!=null)
    ((CompositeImage)imp).setLuts(luts);        // :218-219
else if (!cal.calibrated())
    imp.setDisplayRange(min, max);              // :220-221
```

`isHyperStack()` is `getNDimensions()>3` with **no window in it**
(`ImagePlus.java:1296-1297`), and `ImagePlus.getLuts()` on a non-composite returns a
**one-element** array (`:410-420`) — which equals `getNChannels()` for a one-channel image.
So a 1-channel, 3-slice, 2-frame 8-bit hyperstack satisfies both tests and is not a
`CompositeImage`.

ij1 throws, and three things about *how* are the finding:

* the **conversion has already happened** — `setStack` ran at `:212`, so the row records
  `bits=32`, `outdepth=6` and a display range of `1/1`;
* `Converter.convert` catches `IllegalArgumentException` (`:132`), so this escapes it: no
  *Supported Conversions* dialog, no `Macro.abort`, and it reaches `Executer`'s Throwable
  catch instead;
* `Converter.run` unlocks on the **success path only** (`:28-31`), so ij1 leaves the image
  **permanently locked**.

PyFiji reproduces the throw at the same point (ADR 0005) and releases the lock, because
ADR 0008 chose a `try`/`finally` and that decision predates this ticket. §9 records it as a
declared divergence rather than leaving it to be rediscovered.

## 5. The cTable's length is the whole of whether a conversion is calibrated

`Calibration.makeCTable` dispatches on `bitDepth` **before** it looks at the function:

```java
if (bitDepth==16) {make16BitCTable(); return;}     // :363-364
if (bitDepth==UNKNOWN) bitDepth = 8;               // :365-366
if (bitDepth!=8) return;                           // :367-368
```

so an 8-bit calibration's table is **256** entries, a 16-bit one's is **65,536**, and a 24-
or 32-bit one's is **null**. `TypeConverter.convertByteToFloat` and `convertShortToFloat`
then test the *length* rather than trusting the caller (`:216`, `:235`) — so a table of the
wrong size is **not an error but a silent fall through to the uncalibrated arm**.

> **This is the latent divergence #92 found.** `Calibration.c_table` was built by #86 for
> signed 16-bit only and returned 65,536 entries whatever the bit depth. Nothing before this
> ticket converted a calibrated **8-bit** image, so nothing had asked — and the answer would
> have been raw pixel values where Fiji has calibrated ones, on every one of them. The
> `inctab` column is the measurement: 256 for `a8cal`, 65536 for `cal16`.

Three more things in the same method that a "just build the table" reading gets wrong:

* **`bitDepth == UNKNOWN` is *assigned* 8** — a mutation inside what looks like a getter, so
  the first read fixes the length for every later one.
* **`zeroClip` clamps the 8-bit table and not the 16-bit one.** `:377-380` against `:389-391`,
  which has no clamp at all. Two arms of one concept with different behaviour.
* **`UNCALIBRATED_OD` has an 8-bit arm and no 16-bit one.** So the same function gives a
  256-entry logarithmic table on an 8-bit image and **nothing** on a 16-bit one — where
  `getCValue`'s range test then answers the raw value itself.

And `od`'s constant is `0.434294481`, `log10(e)` **truncated to nine digits**, so the arm is
not `log10(255/v)`. An `a8od` image's restored range comes back **inverted** —
`2.7075700759887695/0` — because `od` is decreasing and `FloatProcessor.setMinAndMax` has no
`max<min` guard.

## 6. `getCValue` is two methods and `getRawValue` is not their inverse

`getCValue(int)` (`:407-423`) and `getCValue(double)` (`:426-439`) are different methods:

* For a **coefficient-backed** function the `double` form evaluates `CurveFitter.f` at the
  exact argument and the `int` form indexes a **float32** table. So `getCValue(12.7)` on
  `{100, 0.5}` is `106.35` and `getCValue(12)` is `106.0` — arithmetic against a lookup, not
  a rounding apart.
* For a function **without** coefficients the `double` form re-enters the `int` form through a
  cast (`:437`), and the two agree.

`getRawValue` (`:442-462`) has three arms and only two are an inverse:

| arm | answer |
| --- | --- |
| `function == NONE` | the value. **The arm the conversion always lands on.** |
| `STRAIGHT_LINE`, two coefficients, non-zero slope | closed form, and **unbounded** — a signed calibration asked about 65535 answers 98303 |
| anything else | a **nearest-neighbour scan of the whole table, returning an index** |

The scan is in **float32** (`:449`) and its comparison is strict, so ties go to the lowest
index and a table of constants answers **0** for every input. A zero slope is enough to reach
it, because the closed form's guard is `coefficients[1]!=0.0`.

Which overload `:177-178` uses therefore **cannot matter**, and that is worth stating rather
than relying on: only 8- and 16-bit images can carry a density calibration, and both quantise
a display range on the way in — so the value read is always integral.

## 7. The `(0, 0)` reset sentinel belongs to two processors, not to the method

`ImagePlus.setDisplayRange` is one line with no test in it (`:3117-3120`). The sentinel lives
inside `ShortProcessor.setMinAndMax` (`:268-271`) and `FloatProcessor`'s. Measured per
processor:

| processor | `setMinAndMax(0, 0)` | pixels |
| --- | --- | --- |
| `ByteProcessor` | stores `0/0` | untouched |
| `ShortProcessor` | resets to the data range | untouched |
| `FloatProcessor` | resets to the data range | untouched |
| `ColorProcessor` | stores `0/0` | **front pixel rewritten to `0xffffffff`** |

> **PyFiji applied the reset for every type until #92**, which silently turned a deliberate
> 0..0 range on an 8-bit or RGB image into "the data range". Reachable here:
> `StackConverter:221` calls `setDisplayRange(0, 0)` for a calibrated composite whose
> channel-1 LUT is unranged — and an unranged colour LUT answers `0/0`, which is #91's
> finding about `LUT.min`/`max` being plain doubles with no flag.

**And `CompositeImage` bypasses the sentinel entirely.** Its override calls the processor and
then assigns `lut[c].min/max` unconditionally (`:683-690`), so a composite's *stored* range is
0/0 even where the processor reset. ADR 0007 keeps PyFiji's range on the LUT, so the sentinel
has to be **skipped** for a composite rather than applied to it.

The RGB row's pixel effect is the wider gap #91 named at `color_processor.set_min_and_max` and
deliberately deferred; §9 records it, now with a measured row behind it rather than prose.

## 8. Two dead lines in `StackConverter`, and one that is only dead here

* **`:215`'s `imp.resetDisplayRange()` for an RGB source is dead in ij1.** `:220-221` always
  overwrites it, because an RGB image can never be calibrated (`setImage` disables for
  `COLOR_RGB`) and can never have `luts!=null` here (`ColorProcessor.getLut()` is null, so
  `getLuts()` is zero-length and `length!=channels`). Both `sc`/`strgb` and `ic`/`strgb` come
  back at `0/255`, which is the range read *before* the loop.
* **`:220`'s `!cal.calibrated()` is dead in PyFiji's world and live in ij1's.** `cal` is the
  object `setType` just disabled — unless a **global** calibration is in force, where
  `getCalibration()` returns a copy (`ImagePlus.java:2731-2734`). ADR 0007 moved that static
  to application state, and nothing sets it yet. The distinction is the honest statement: a
  line dead for a reason about the reachable world, not about the transcription.
* **`new ImageStack(w, h)`'s `min`/`max` come from the first `addSlice`** and are applied to
  every processor the stack hands back (`ImageStack.java:115-118`, `:329-330`). Which is why
  the first probe of `sc/stcal8` read `0/255` and reasoning about it was wrong twice: the
  answer came from `:221`, not from the stack.

## 9. Two cells diverge by decision, and both name the decision

`tools/convert32_survey.py`'s `KNOWN_DIVERGENCES` — asserted by key, size and reason, so a
third cannot appear silently and neither of these can quietly stop diverging.

| row | cell | why |
| --- | --- | --- |
| `cmd`/`hyp8` | `locked` | **ADR 0008.** `Converter.run` unlocks in a `finally`; ij1 unlocks on the success path only, so §4's exception leaves the image permanently locked. |
| `sentinel`/`ColorProcessor` | `answer` | `ImagePlus.setDisplayRange` on an RGB image reaches `ColorProcessor.setMinAndMax`, which applies a 256-entry table to the **pixels** where PyFiji only stores the range. #91's deferral, now with a row. |

A divergence that is merely tolerated becomes a divergence nobody remembers; one that has to
be listed to pass is one a later ticket can find.

## 10. What the shared layer gained, and why each piece was owed

| module | added | the cell that demanded it |
| --- | --- | --- |
| `curve_fitter` (new) | `f` for all fourteen fit types inside `Calibration`'s gate, plus `od` | every `ctabvals` cell of a non-straight-line calibration |
| `calibration` | `set_image`, `copy`, `get_c_value`, `get_c_value_int`, `get_raw_value`, a bit-depth-aware `c_table` | the whole `cal`, `ctab` and `setimg` groups |
| `image_plus` | `set_calibration`, `trim_processor`, the sentinel narrowing, `setType`'s conditional | `calfunc`, `calunit`, `range` |
| `composite_image` | `set_luts`, `reset_display_ranges`, `complete_reset` | `luts` on `cmp8` against `cmp8cal` |
| `ij` | `set_min_and_max`, `get_error_message`, `error`'s abort and store | `range`, `error`, `abort` |
| `macro` | `abort`, `aborted`, `reset_abort`, `MACRO_CANCELED` | `abort` |

Two were **corrections** rather than additions, and both had a docstring asserting the wrong
thing beside the wrong code — which is the drift a second spelling invites:

* `Calibration.disable_density_calibration` did not reset `valueUnit`, where ij1 does
  (`:302`). That reset is what makes `setImage`'s save-and-restore mean anything: a **32-bit**
  image keeps its unit because `setImage` puts it back and an **RGB** one loses it because
  nothing does.
* `IJ.noImage` passed one argument, so it had no title — and the title is what makes a "there
  are no images open" notice **abort the macro** (`IJ.java:843`, `:852-853`). It also carried a
  full stop ij1's does not.

And `Converter.convert`'s failure path was missing `Macro.abort()` at `:138`. It looked free
because `IJ.error` has already aborted; the two writers are independent, and a future
`redirectErrorMessages(true)` takes the `IJ.error` arm that does **not** abort for a title
containing "Open" or "Reader".

## 11. `command_survey`'s `runs` bucket overstates by seven, and it is counted now

> **Superseded by [#141](https://github.com/aseeber/PyFiji/issues/141), and the paragraph
> below is why it took four tickets.** The overstatement was seven here and eleven by the time
> anybody looked, because `ij.plugin.Animator` arrived after this was written and did the same
> thing under six more labels. `is_built` now takes the label as well as the class and asks the
> owning module's `BUILT_LABELS`; the eleven rows are the survey's own `an unbuilt arm` bucket
> and `--pane backlog` prints them. Kept rather than rewritten because the reasoning below is
> the reasoning that was corrected — *"counted where the output is consumed"* is the right rule
> and the wrong application of it, and the difference is worth being able to read.

`is_built` asks the **class**, because a refusal is registered exactly like a command (ADR
0008). `ij.plugin.Converter` is registered under all nine `Image ▸ Type` labels and dispatches
on the argument, so `runs` counts nine where a click reaches the pixels on **two** — `8-bit`
(#59) and `32-bit` (#92).

A class-level test cannot see that, and widening it would mean every registration declaring
which arguments it honours. So the overstatement is counted where the output is *consumed*:
`converter.BUILT_LABELS` names the two, and
`test_every_type_row_is_registered_even_where_it_is_not_transcribed` asserts that every other
label raises. `measuring.md`'s rule about a walk that drops something, and about giving any
claim that is an **absence** an asset that could have shown the presence.

**Where that went wrong**: nothing *read* the tuple. Counting an absence beside the claim only
works if the count is in the path the reader takes, and this one was in a docstring pointing at
a test in another file. #141's version is that every multi-label module declares the tuple and
`is_built` itself asks — *"widening it would mean every registration declaring which arguments
it honours"* turned out to be the answer rather than the objection, and it costs six
declarations.

## 12. What the mutation pass asked for

`build/mutate92.py` (gitignored), four runs: **59/40/19**, then **60/49/11**, **62/51/11**, and
**62 mutants, 54 killed, 8 survived** — all eight with an assertion behind the proof rather
than prose. It earned **ten reference rows**, one of them a value that had to be *computed*
(`2.0049975514411926`, the only one on which `getRawValue`'s float32 narrowing changes the
index), **three columns brought into the comparison** (`intype`, `inrange`, `inctab` were
written and never diffed), and **twelve tests**.

And one fact about the instrument, which generalises past this ticket: **a bare `float(value)`
is inert in the table scan**, because numpy's value-based casting keeps a Python float scalar
against a `float32` array in float32 and narrows it for us. A transcription that dropped ij1's
cast would have agreed by accident. Wherever a Java narrowing is reproduced, numpy may already
be doing it — silently, and for a reason that is not the transcription's.

## 13. Verification

`python -m pytest` — **2671 passed**. `tools/convert32_survey.py --compare` at **174 rows /
5576 cells, 172 rows agree, 0 disagree, 2 diverge by decision, 0 not answerable**. The seven
neighbouring references (#86, #87, #88, #89, #90, #91 and #59's) re-run and still agree cell
for cell. All twelve check tools exit 0. `IJ_Prefs.txt` byte-identical
(`7156fe2837fcb0b651db96e59072aa59`) across all five `jjs` launches and identical to
`build/IJ_Prefs.92.bak`; `convert32-env.tsv` records `ijPrefs` empty **three** times — before
any `Java.type`, after every class the script names is resolved, and after the sweep.
