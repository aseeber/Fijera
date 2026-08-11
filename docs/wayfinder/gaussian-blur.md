# `Process ▸ Filters ▸ Gaussian Blur...`, and the seven calls it is also the implementation of

What [#87](https://github.com/aseeber/PyFiji/issues/87) found building
`ij.plugin.filter.GaussianBlur`. The reference is
[`gaussian-blur-reference.tsv`](gaussian-blur-reference.tsv) — 546 rows measured from
`ij-1.54p.jar` by [`tools/gaussian_blur_reference.js`](../../tools/gaussian_blur_reference.js)
with **no Fiji running and no file opened** — and
[`gaussian-blur-env.tsv`](gaussian-blur-env.tsv) records the run's own conditions.
[`tools/gaussian_blur_survey.py`](../../tools/gaussian_blur_survey.py) `--compare` diffs
PyFiji against every answerable cell; [`tests/test_gaussian_blur.py`](../../tests/test_gaussian_blur.py)
defends the same claims off the committed file.

| | before | after |
| --- | --- | --- |
| filters PyFiji can run | 1 (`Find Maxima...`'s maxima) | **2** |
| reference rows | — | **546** |
| cells agreeing with ij1 | — | **all 6504 answerable** |
| `ij/plugin/filter` classes transcribed | 2 | **3** |
| rows refusing at `PlugInFilterRunner` | 2 | **3** |
| `PlugInFilter` flag values written down | 2, one of them wrong | **20, cited one by one** |

## 1. There is no substitution question here, and the `door` group is why

`ImageProcessor.blurGaussian(sigma)` (`ImageProcessor.java:2882-2888`) is `resetRoi()`,
`showProgress(false)`, then `GaussianBlur.blurGaussian(this, sigma)`, which computes

```java
double accuracy = (ip instanceof ByteProcessor||ip instanceof ColorProcessor)?0.002:0.0002;
```

and calls the four-argument `blurGaussian`. The menu row's `run(ImageProcessor)` at
`:132-137` computes that same expression, character for character, and calls the same
method. [#78](https://github.com/aseeber/PyFiji/issues/78) claimed the pair from a source
read; the reference's `door` group drives **five** entry points on the same pixels —
`ip.blurGaussian`, the two- and four-argument `blurGaussian`, the menu row's `run(ip)` and
`blurFloat` — and all four of the first ones return the same digest at every sigma and
every pixel type.

So the seven `ip.blurGaussian(sigma)` calls smFRETanalyzer makes are *this row's build*,
and `scipy.ndimage.gaussian_filter` is not a candidate for them: its kernel is not this
kernel (ij1's has a polynomial edge correction and an analytic normalisation arm), its
out-of-image rule is not this rule (ij1 extends the nearest edge pixel, weighted by a
running sum), and it does not accumulate in float32. That retires most of what
[#83](https://github.com/aseeber/PyFiji/issues/83) worries about for the blur: the numbers
can be Fiji's.

**The deprecated door is not part of that set.** `blur(ip, radius)` is
`blurGaussian(ip, 0.4*radius, 0.4*radius, 0.01)` — the pre-1.38r radius convention *and* an
accuracy ten times coarser than anything the modern doors compute. Two differences at
once, and the `deprec` group records both.

## 2. The row refuses, and all three gaps are now one mechanism — **superseded by #145**

> **This section is history.** The row **runs** as of
> [#145](https://github.com/aseeber/PyFiji/issues/145). `GUI.newNonBlockingDialog(title, imp)`
> is a two-line factory and this page, like the ticket that wrote it, stopped at the first
> line: its **else-arm** (`GUI.java:291-292`) returns the plain `GenericDialog` PyFiji has
> built since #86, and `Prefs.nonBlockingFilterDialogs` is bit 12 of `options2` — clear in
> ij1's own `defaultOptions` and clear in the team's `prefs.options2=2`. So the mechanism
> below was never owed by this row. What *is* owed is `IJ.setupDialog`'s *Process all N
> images?* box, and only with a stack in front (`ij.setup_dialog`). Kept as written because
> the reasoning it records is the reasoning #145 corrected, and
> `docs/wayfinder/non-blocking-dialogs.md` is the correction.

`GaussianBlur implements ExtendedPlugInFilter`, so a click needs `PlugInFilterRunner` and,
behind it, `GUI.newNonBlockingDialog` with a preview checkbox wired back to the runner.
`executer.MECHANISM_GAPS` gains its **third** entry, and the three now read as a
measurement rather than a backlog: `Find Maxima...` (#85), `Save As ▸ Tiff...` (#89) and
`Gaussian Blur...` all name `PlugInFilterRunner`, which is what
[ADR 0014](../adr/0014-evidence-tiers.md) predicted when it called that mechanism the
single largest unbuilt one at 105 rows across 33 classes. `tests/test_menus.py` asserts
both the count and that the three values are one string.

## 3. `snapshot()` is not read-only, and that decides a user-visible number

Two spellings of the same two lines give a 16-bit image its **pre-blur** display range and
a 32-bit image its **post-blur** one:

```
ByteProcessor.toFloat:1249    a copy, then fp.setMinAndMax(min, max)      — 0..255, fixed
ShortProcessor.toFloat:1222   a copy, then fp.setMinAndMax(getMin(), getMax())
FloatProcessor.toFloat:1121   return this
```

`setPixels(i, fp)` then takes *the FloatProcessor's* range. For 8- and 16-bit that range
was fixed before the filter ran; for float, `fp` **is** the image, its range was never
fixed, so `getMin()` scans the blurred pixels. `f32` goes in at -1000..1e6 and comes back
at 20975.9..969814.6.

Then the roi rows disagreed with that, and the cause is the third finding of this ticket:
**`FloatProcessor.snapshot()` calls `getMin()`/`getMax()`** (`:245-246`), and
`ShortProcessor.snapshot()` does too (`:192-193`). On those two processors `getMin()` means
*"scan if `minMaxSet` is false, and set it"* — so taking a snapshot **fixes the display
range**, at the values the pixels have at that moment. `ByteProcessor` and `ColorProcessor`
have nothing to fix; their `min`/`max` are plain field initialisers.

`GaussianBlur.blurGaussian` snapshots whenever there is a roi (`:177-178`). So *whether a
blurred 32-bit image reports its pre-blur or its post-blur range depends on whether the
user had a selection*. Five rows of the `roi` group are that, and they are what found it —
the same image and the same sigma, reporting -1000..1000000 with a roi and 20975..969814
without one.

**And `ColorProcessor.setPixels` is the one override with no `setMinAndMax` at all**, so an
RGB blur leaves 0..255 whatever the pixels did, and its `resetMask` (`:1459-1460`) writes
one channel at a time — the alpha byte survives untouched, which `rgb`'s alpha-0 pixel is
in the specimen set to check.

## 4. `NO_CHANGES` is 128, and #89 wrote 0x20

Found by reaching for the same flag table twice. `writer.py` carried

```python
DOES_ALL = 0x1F
NO_CHANGES = 0x20              # PlugInFilter.java:57 says 128
SETUP_FLAGS = DOES_ALL + NO_CHANGES
```

and `tests/test_file_saver.py` asserted the sum as `0x3F`. The value is **159**. #89
transcribed the bit's *position in the list* rather than its value, and nothing read it,
because `PlugInFilterRunner` is the only consumer of a setup flag and that row is waiting
on exactly that mechanism — so the error was invisible until a second filter needed the
same table.

[`ij1/plugin_filter.py`](../../src/pyfiji/ij1/plugin_filter.py) is now the one place the
twenty bits are written down, one citation each, and both filters derive their sum from it.
The general form is worth keeping: **a constant no code reads is a constant no test
defends**, and the fix is not a better test but a single home, because the third filter was
one ticket away from producing a fourth answer.

## 5. Six things a source read gets wrong

- **`COLOR_256` goes with `GRAY8`, not with RGB.** The accuracy test is on the *class*, and
  an 8-bit image with a colour palette is still a `ByteProcessor` — so it takes the coarse
  0.002. A reader thinking in PyFiji's `image_type` constants puts it with `COLOR_RGB` for
  the wrong reason and gets the right answer, or with `GRAY16` for a plausible one and gets
  it wrong.
- **`hasRoi` asks about the height and never the width** (`:176`). A full-height column
  selection is not a roi as far as the snapshot and `resetOutOfRoi` are concerned — and
  `blur1Direction` still restricts what it *writes* to the roi's columns. Both halves are
  measured; the third roi shape is what measures them.
- **`setup` adds `SNAPSHOT` conditionally**, on the same height test (`:66-68`), so the
  filter and the runner agree about when a snapshot is owed.
- **The x pass is told about the *y* sigma.** `blurFloat:207` passes
  `extraLines = ceil(5*sigmaY)` to the x direction and `0` to the y direction, because the
  extra rows exist for the *next* pass. So a roi'd blur is asymmetric in the axes even at
  equal sigmas, and swapping the two calls changes the answer.
- **`maxRadius` is raised to 50 before it is used** (`:520`), with ij1's own reason in the
  source: *"too small maxRadius would result in inaccurate sum"*. A five-pixel line still
  gets a fifty-radius budget, which is why `tiny8` blurs at all.
- **A clamped kernel is normalised analytically, not by its own sum** (`:538-544`). Where
  the radius hit `maxRadius`, ij1 divides by `sigma*sqrt(2*PI)` — so the computed part sums
  to *less* than one on purpose and the running sum makes up the difference at the edges. A
  reimplementation that always summed would be self-consistent, wrong at every large sigma,
  and right on a flat image.

## 6. `Rectangle roi = ip.getRoi();` at `:135` is dead

Assigned and never read, in the menu row's own `run`. Absent here rather than kept as a
comment-shaped stub; the roi that matters is the one `blurGaussian` reads back off the
processor.

## 7. Three residues

- **The NaN payload cannot be reproduced, and ij1 is what proves it.** Which of two NaNs
  survives `a + b` is the only part of Java's float arithmetic the JLS leaves open, and on
  x86 the answer is whichever operand was in the destination register. On the `nanline`
  case of the `lines` group, `result += kern[k]*v` with `result` holding `0xffc00000` and
  the term holding `0x7fc0dead` comes out `0x7fc0dead` at output index 6 and `0xffc00000`
  at index 9 — one method, one line of source, one run. So the payload is the JIT's
  register allocation, and two attempts to reproduce it (swapping the numpy operands;
  applying *"the first operand's NaN wins"* explicitly) each fixed one index and broke the
  other.

  `--compare` therefore excuses the four columns that carry a NaN's bits from exactly the
  rows whose *own* output holds more than one payload — a rule, not a list, so a later
  specimen is covered by it. **Twelve rows of 546**, all `nan32` or `nanline`, and they are
  still asserted on the NaN count, on the display range, and on a digest with the payloads
  canonicalised, which together pin every finite pixel and every NaN's position. #89's
  `0.0/0.0` finding is the same shape one level down.
- **The progress bar's 110 ms sampling is not transcribed.** `blur1Direction` checks
  `System.currentTimeMillis()` every 32 lines (`:290-297`), so *which* fractions get
  reported is a property of how fast the machine is. The `(pass + percent)/nPasses`
  arithmetic around it is deterministic and is transcribed and asserted; the sampling is
  named and left out.
- **The mask is the runner's, entirely.** `setup` returns `SUPPORTS_MASKING` and
  `GaussianBlur` never looks at a mask — `blur1Direction` reads only `getRoi()`. So there is
  no mask parameter here, and a future `PlugInFilterRunner` will have to do all of that
  work itself. Asserted, because "there is no mask argument" is easy to mistake for an
  omission.

## 8. Vectorising across lines, and the control that licenses it

Every pixel comes out of a float32 accumulation whose order is ij1's, so the transcription
vectorises the **outer** loop of each of the three line kernels — over rows for the x pass
and columns for the y pass, which a numpy transposed view expresses exactly — and leaves
the loops *inside* a line as loops. Where a within-line loop is uniform in `i`
(`convolveLine`'s middle region, `upscaleLine`) that loop is vectorised too, which is safe
for the same reason: the per-element operation order is unchanged.

Lines are independent, which is why ij1 hands them to `Prefs.getThreads()` workers, and the
`threads` group is the **control** for that claim rather than an argument for it: the same
blur at 1, 2, 3 and 8 threads comes back byte-identical, so a single-threaded transcription
is measuring the same function.

`wide32` is the specimen that says the accumulator must stay narrow — not because float32
cannot hold `1e7 + 1` (it can; the ulp there is exactly 1.0) but because it cannot hold
`1e7 + 0.2`, and a *weighted* term is a fraction of a count. A float64 accumulation of this
kernel is a different number and the more accurate one.

## 9. The run is preference-free, and the env table says so rather than promising it

`GaussianBlur` reads exactly one preference — `Prefs.getThreads()` at `:277` — so #89's
correction to `measuring.md` §3 applies directly: a reference that resolved `ij.io.Opener`
would have loaded the team's `IJ_Prefs.txt` and measured their thread count silently. **So
nothing is opened.** Both sides build the specimens from the same fill recipe, `in_md5` is
the join, `Prefs.threads` is read at the top of the script before anything can cache it,
and `gaussian-blur-env.tsv` records `ijPrefs` as **empty before and after the whole sweep**.

That is a better shape than #89's measured pair: instead of recording both readings of an
ambient value, this run avoids acquiring one, and proves it did.

The recipe join also removes a hazard the file route carries: a TIFF arrives with a display
range, and the display range is one of the things under test (§3).

## 10. The mutation pass, which asked for three more reference rows and proved nine lines inert

**47 mutants, 36 killed, 11 survivors** — and the pass's value here was mostly the three
gaps it found, each of which became reference rows rather than a paragraph:

- **No downscaled roi row.** `kRadius = gaussKernel[0].length * reduceBy` (`:260`) only
  reaches a pixel where `writeTo + kRadius` falls *inside* the line, so it needs a roi that
  is both downscaled and narrow. Two rows at sigma 8.6 with a roi ending at x=4.
- **No anisotropic roi row.** `extraLines = ceil(5*sigmaY)` is indistinguishable from
  `ceil(5*sigmaX)` whenever the two sigmas are equal, and every earlier roi row had them
  equal. Four rows.
- **No `setMinAndMax(0, 0)` on a plane that is not all zeros**, and no equal-pair byte
  range. Two tests rather than rows, because both are about the setter and not about the
  filter.

The eleven survivors each have a written reason, and nine of them are **provably** inert
rather than unexamined:

- `first_part = k_radius if k_radius < length else length` — at `k_radius == length` the two
  branches return the same number, so `<` and `<=` cannot differ.
- `total += float(np.float32(2) * kernel[i])` versus a double multiplication — multiplying
  by two is exact in binary floating point, so the two spellings agree on every value that
  does not overflow.
- **Four region-boundary mutants** in `convolveLine` (`>` versus `>=` at the far edge, the
  near-edge term's reach, the easy region's end). All four turn on the value of
  `kernSum[kRadius-1]`, which is the running sum *beyond the last kernel entry* and is
  therefore zero to float32 — which is exactly what the normalisation at `:545-550`
  guarantees. The boundaries are real and their difference is not observable, which is a
  property of the kernel rather than a hole in the reference.
- The slope search's `<` versus `<=`, which needs an exact tie between two float slopes.
- `cache[xout+1] = sum2` becoming `+=`. Inert **by this transcription's design**: the cache
  is a fresh zeroed array per call, where ij1 reuses one per thread across every line. In
  ij1 the assignment is load-bearing; here it cannot be. Worth writing down, because a
  future edit that reused the buffer would silently make it matter again.
- `toFloat` returning a copy of a float plane instead of the plane itself — inert because
  `set_pixels` copies back and derives the range either way. It is ij1's `return this` that
  makes the identity load-bearing *there*, through `setPixels` replacing an array reference.
- `snapshot()` no longer fixing a **16-bit** range: unobservable through this filter,
  because `toFloat` scans the same values whether or not the snapshot fixed them first. The
  line stays because `snapshot()` is shared and the float arm is measured.

The last survivor is a `--compare`-only mutation whose property `test_the_recipes_still_...`
asserts directly.

## 11. Verification

`python -m pytest` **2475 passed**. `tools/gaussian_blur_survey.py --compare`: **546 rows,
6504 cells, all agreeing**, with the twelve NaN-payload rows' four bit-carrying columns
excused by rule and counted in the output. All seven check tools exit 0.
`build/mutate87.py --verify` reports `clean`. `IJ_Prefs.txt` is byte-identical
(`7156fe2837fcb0b651db96e59072aa59`) across all nine launches.
