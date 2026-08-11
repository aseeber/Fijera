# The five 3D filters, and the parameter that sizes the box without filling it

`Process ▸ Filters ▸ Mean 3D...`, `Median 3D...`, `Minimum 3D...`, `Maximum 3D...` and
`Variance 3D...` — one class at five arguments, transcribed whole
([#88](https://github.com/aseeber/PyFiji/issues/88)). The reference is
[`filters3d-reference.tsv`](filters3d-reference.tsv): **734 rows** measured from
`ij-1.54p.jar` with no Fiji running and no file opened, and **all 13946 cells agree**.

The one call site is `smFRETAnalyzer.backGroundEstimation`'s
`Filters3D.filter(image.getStack(), Filters3D.MEAN, 1, 1, backgroundAverageNFrames)`, and
the five menu rows are the same static behind a three-field dialog. Both doors are built.

| | before | after |
| --- | --- | --- |
| `Process ▸ Filters` rows a click can run | 0 | **5** |
| filters PyFiji can run at all | 2 | **7** |
| reference rows | — | **734** |
| cells agreeing with ij1 | — | **all 13946** |
| rows refusing at `PlugInFilterRunner` | 3 | 3 (unchanged) |

## 1. The row runs, and it is the first `Process ▸ Filters` row that does

`Filters3D implements PlugIn`. Its `run(String arg)` is `IJ.getImage()`, a `GenericDialog`
with three numeric fields, and a call — so ADR 0008's protocol fits and no
`PlugInFilterRunner` is owed. That is the whole difference from the three filters whose
arithmetic is also transcribed and whose rows all still refuse: `Find Maxima...` (#85),
`Save As ▸ Tiff...` (#89) and `Gaussian Blur...` (#87) are `PlugInFilter`s, and this one is
not. The contrast is about an interface and not about the pixels, and
`executer.MECHANISM_GAPS` stays at three entries. (It is **one** entry as of
[#145](https://github.com/aseeber/PyFiji/issues/145), which found that
`GUI.newNonBlockingDialog`'s else-arm was the dialog PyFiji already had and lifted the three
`PlugInFilter` rows. The contrast this paragraph draws — an interface, not the pixels — is
unchanged; what moved is which of the two sides is still waiting.)

A click on a **multi-channel hyperstack** still refuses, by name — but for **one** class
rather than two. This page used to say `filterHyperstack`'s multi-channel arm needs
`ChannelSplitter.split` *and* `RGBStackMerge.mergeHyperstacks`;
[#90](https://github.com/aseeber/PyFiji/issues/90) built the second, so what is left is the
splitter, whose non-RGB branch runs a `HyperStackReducer` per channel. See
[`rgb-stack-merge.md`](rgb-stack-merge.md) §1. The two decisions that arm *can* make are
transcribed: five dimensions is an error, and a single-channel hyperstack is `filter` on the
whole stack.

## 2. One radius, two decisions — the plugin's own FIXME answered

`createKernelEllipsoid` (`StackProcessor.java:220-263`) sizes the kernel's box with
`vx = ceil(radx)` and then fills it with `i²/radx² + j²/rady² + k²/radz² <= 1`. Those are
two different uses of one parameter, and the plugin's `FIXME` asks about exactly the gap
between them. Measured, in the `kernel` group's 22 rows:

| radius | box | cells set | what it is |
| --- | --- | --- | --- |
| 0 | 1×1×1 | 1 | the identity, via the `r2 != 0` guard |
| 0.1, 0.5, 0.9 | 3×3×3 | **1** | **also the identity** — 27 tests to decide nothing |
| 1 | 3×3×3 | 7 | the six-neighbour plus |
| 1.2 | 5×5×5 | **7** | radius 1's filter, in a 125-cell box |
| (1, 1, 30) | 3×3×61 | **65** | smFRETanalyzer's call |
| (0, 0, 30) | 1×1×61 | 61 | a z-only mean — **a different filter** |

So a radius under 1 does nothing at all, which is the answer to *"should the x/y radius be
0.5?"*: it would turn the smFRET call into a pure z filter and cost 27 bounds tests per
voxel to do it. And **the ticket's own description was loose**: it called
`Filters3D.filter(stack, MEAN, 1, 1, n)` *"a z-only mean with x/y radius 1"*. At n=30 the
kernel is the 61-voxel z line **plus** the four in-plane arms at the centre slice only,
because `1 - k²/900 < 1` for every k but 0. 65 cells, not 61 and not 549. A z-only mean is
`(0, 0, 30)`, and both are reference rows.

**`radx*radx` is a `float` multiply** (`:227-229`), which the mutation pass had to ask for
two extra rows to make observable — every radius in the sweep has a float32 square exact
enough that a float64 one agrees:

- **sqrt(3)**: the float32 *product* of the float32 radius rounds **up** to exactly 3.0,
  where the exact product of the same float32 value is just below it. So `dist` at the
  inner cube's corners is exactly 1 and they are admitted: **27 cells where the wide square
  gives 19**.
- **1e-30**: its float32 square **underflows to zero**, so the `r2 != 0` guard fires on a
  radius that is not zero and `dist` loses that axis entirely — while `ceil(1e-30)` is
  still 1. An infinitesimal radius gives a 3×3×3 kernel with **all 27 cells set**, a wider
  filter than radius 1.

The guard itself is load-bearing in ij1 for a reason a Python port does not share: without
it `1.0/0.0` is `Infinity`, `0 * Infinity` is NaN, `NaN <= 1.0` is false, and the kernel
would be **empty**. In Python the same line prevents a `ZeroDivisionError`. Its *value* in
the zero arm is unobservable, because `i*i` is 0 wherever `vx` is.

## 3. The edge rule shrinks the divisor, so `scipy.ndimage` is not a substitute

`getNeighborhood` (`:344-367`) appends a voxel only when it is inside the stack, and
`setSize(index)` follows. `ArrayUtil.getMean` then divides by that `size`
(`ArrayUtil.java:57`). So ij1 does not pad, mirror or extend — it **shrinks the
neighbourhood**, and the first and last frames of a movie are averaged over fewer frames
than the middle.

That is the FIXME's second question, and it settles the substitution question for the one
call site: every `scipy.ndimage.uniform_filter` mode keeps the divisor and changes the
samples (`nearest` repeats the edge frame, `reflect` mirrors it, `constant` pulls toward
zero), where ij1 keeps the samples and changes the divisor. `two8` is the specimen that
makes it visible — a two-slice stack in which *every* voxel is a z-edge voxel.

## 4. Four precision regimes in one 150-line file, and one of them makes a variance negative

`ArrayUtil` is 150 lines and holds four different arithmetic regimes. Getting any of them
"sensibly" wrong changes pixels.

    getMean       `double total` accumulating **float** samples (`:55-57`), then `/size`.
                  Each sample is exact in float64, so only the running sum rounds — in
                  the kernel's k/j/i scan order.
    getVariance   `total` the same, but `total2 += values[i]*values[i]` is a **float32**
                  multiply before it reaches the float64 accumulator (`:135`).
    medianSort    sorts **float32** in Java's total order and, for an even count, returns
                  `0.5f * (a + b)` — a float32 add and a float32 multiply, widened only on
                  the way out (`:69`).
    getMinimum    `double min = values[0]` and then `values[i] < min` (`:104-110`).
    getMaximum

**The variance's float32 square is this ticket's sharpest finding.** At 1e7 a float32 square
is wrong by about 1e7 while `total*total/size` is computed exactly in double, so the
difference of the two is dominated by that error. `wide32` — three voxels at 1e7 with one at
1e7+1, whose true variance is 1/3 — comes back **-1046224**: negative, and six orders of
magnitude out. `VAR`'s output stack is 32-bit and `setVoxel`'s 32-bit arm has no clamp, so
that number reaches a pixel unchanged. A transcription that squared in float64 would be
*more accurate* and measurably wrong, which is why `wide32` exists.

**And the extrema are positional about NaN.** `min` is seeded from `values[0]` and updated
with `<`, which NaN always fails — so a NaN at index 0 is never replaced and a NaN anywhere
else never replaces anything. `nanfirst` and `nanmid` are one specimen apart and answer
differently. `isMaximum` is the same shape one step on: it walks while `values[i] <= val`
and returns whether it reached the end, so it is `all(v <= val)` and a NaN anywhere makes it
false.

**`size` is not `len(values)`, and that is the class's one structural idea.**
`getNeighborhood` allocates `new ArrayUtil(nbval)` for the whole kernel and shrinks `size`
to the in-bounds count, so *every* edge voxel arrives with a tail of uninitialised zeros
that must not be counted. `sort()` takes a different branch when `size < values.length`
(`:76-83`) — copy the head out, sort it, copy it back — which leaves the tail where it was.
Nothing in ij1 observes that, because `filter3D` calls one statistic per voxel and drops the
`ArrayUtil`; it is transcribed because the branch is there.

`Arrays.sort(float[])` is a **total** order rather than a `<` order: `-0.0` before `0.0`,
and every NaN last whatever its sign or payload. The `zeros` row is a median of
`[-0.0, 0.0, -0.0]` that comes back **-0.0**, and it is the only thing that separates the
two orderings.

> **#90 moved two of this arm's collaborators to their own classes.**
> `ColorProcessor.getRGB`/`setRGB` are now in `color_processor` and
> `RGBStackMerge.mergeStacks`/`getPixels` in `rgb_stack_merge`, which is where ij1 has them
> — they lived in `filters3d` because #88 needed all four and neither owning class was built.
> Nothing about the arithmetic changed, and both references re-run agreeing cell for cell is
> what says so. `ChannelSplitter.splitRGB` stays, because it is the only piece of that class
> anything uses.

## 5. The RGB arm empties its argument, and loses the alpha byte the blur keeps

`Filters3D.filter` dispatches a 24-bit stack to `filterRGB` (`:140-146`), which splits into
three byte stacks, filters each through the same `filter`, and merges. Two consequences a
reading of those four lines does not predict, both measured in the `rgb` group:

- **It empties the stack it was given.** `splitRGB(rgb_in, false)` sets `inc = 0`, so
  `slice` stays at 1 and `deleteSlice(1)` runs once per slice
  (`ChannelSplitter.java:131, 141-142`). A public static that looks like a pure function
  consumes its argument, and `insize` is a column of **every** stack row for that reason
  rather than only of the rows where it is 0.
- **The alpha byte does not survive.** `ColorProcessor.setRGB` writes
  `0xff000000 | r<<16 | g<<8 | b` (`ColorProcessor.java:578`), unconditionally. So a
  `Mean 3D...` of an RGB stack makes every voxel opaque — where `Gaussian Blur...` keeps an
  alpha of 0, because `ColorProcessor.setPixels` writes one channel at a time through
  `resetMask`. **Two RGB filters in the same menu, two answers about the same byte**, and
  #87's suite asserts the other half.

A `VAR` of an RGB stack filters each channel to **32-bit** and then merges three float
stacks back through `RGBStackMerge.getPixels`' `convertToByte(scaleWhenConverting)` arm
(`:432-434`), where `scaleWhenConverting` is the field initialiser `true`. So each channel is
rescaled to *that slice's own* range on the way back. That is ij1's, and it is why the
`rgb` group sweeps all five filters rather than only the mean.

`RGBStackMerge.invert` (`:442-448`) is worth reading and is inert on this path — the three
`isInvertedLut()` tests are false, because `splitRGB`'s stacks carry the default grey ramp.
It also *looks* wrong and is not: `(byte)(255-pixels2[i]&255)` is `(255 - signed) & 255`, and
`511 - v` is congruent to `255 - v` modulo 256.

## 6. `ImageStack.create` is not `new ImageStack`, and it has two asymmetries

`ImageStack.create` (`:653-660`) goes through `IJ.createImage` → `NewImage.createImage` with
`FILL_BLACK`, and `NewImage.createStack` fills **slice 1 from the processor it built** while
every other slice gets a fresh zeroed array — copying the first slice's pixels forward only
`if (fill==FILL_WHITE||fill==FILL_RAMP)` (`NewImage.java:104-105`).

For 8, 16 and 32 bits black *is* zero and the asymmetry is invisible. For RGB it is not:
`createRGBImage`'s black is `0xff000000`, so **slice 1 of a new RGB stack is opaque and every
other slice is transparent**. Measured — a 4×3×2 RGB stack's probe reads
`ff000000|ff000000|00000000|00000000`, and the same stack at depth 1 reads `ff000000`
throughout.

The second asymmetry is the two display numbers. `ImagePlus.getStack` calls `update(ip)`
(`ImagePlus.java:1796`), which copies the processor's range, so an 8- or 24-bit stack arrives
with `0`/`255` from a field initialiser — never scanned. `create` then overwrites both with
`Double.MAX_VALUE`/`0.0` **only for 16- and 32-bit** (`:655-658`). One method, two answers.

`setVoxel` (`:427-457`) is the whole output coercion of all six filters and has three edges
worth stating, all in the `voxel` group's 104 rows:

- **NaN takes neither clamp**, because `NaN>255.0` and `NaN<0.0` are both false. So the 8-
  and 16-bit arms reach `(byte)(NaN+0.5)`, and a Java narrowing cast of NaN to an integral
  type is **0**. A `np.clip` would propagate the NaN; a `nan_to_num` then clip would give
  255.
- **`+0.5` then truncate is not `numpy.rint`.** 254.5 goes to 255 and 127.5 to 128, where
  `rint` gives 254 and 128.
- **The clamp happens before the round**, so 255.5 into an 8-bit stack is 255 while 255.5
  into a 16-bit stack is **256**. One input, two arms, two answers.

There is a second, *different* coercion in the same file — the bulk `setVoxels`
(`:459-581`), whose rule is `(byte)(value+0.5f)` against a `float` clamp. `filter3D` does
not use it. Named rather than merely omitted, because two spellings of one coercion in one
class is how a later ticket picks the wrong one.

## 7. The thread count is the chunk divisor and reaches no voxel — measured, not argued

`filter` reads `Prefs.getThreads()` into `n_cpus` (`:99`) and computes
`dec = ceil(depth / n_cpus)` (`:102`); thread `k` filters slices `[dec*k, dec*(k+1))`
(`:109`) and the loop runs `k < n_cpus` (`:108`). So the chunk boundaries move with a
preference — which is a sharper hazard than #87's, where the same preference only chose how
many threads did identical work.

Three things make a single-threaded transcription safe, and only the first is an argument:

- `dec * n_cpus >= depth` by construction, so the chunks always cover the stack. Checked over
  every depth to 40 and every thread count to 32.
- Every thread reads only the **input** and writes only its own slices of the **output**.
- **The `threads` group measures it**: the same filter at 1, 2, 3, 5, 9 and 24 threads comes
  back byte-identical, on three specimens and three statistics. `deep8`'s nine slices give
  `dec` = 9, 5, 3, 2, 1 — five different partitions of one stack, and the suite asserts that
  the six thread counts really do give six different partitions, so the byte identity is a
  measurement rather than a tautology.

`prefs.THREADS` is now in the registry, and it is the first key there whose default is not a
value but a **machine property**: `getThreads()` turns a stored 0, a stored 99 on an 8-core
box, and no key at all all into `Runtime.availableProcessors()`. The team's file has no
`threads` line, and the absence is structural — `savePreferences` writes it only
`if (threads>1)`, and the static stays at 0 until something calls `getThreads()`.

**What the thread count *does* reach is the progress bar.** `filter3D` reports progress only
from the chunk whose `zmin` is 0, and against that chunk's own `zmax`
(`StackProcessor.java:289`). So a 24-thread filter of a 240-slice stack fills the bar after
ten slices and then sits there for the rest of the run. Reproduced, because that is what a
user sees.

## 8. Nothing is opened, and the env table says so rather than promising it

`filters3d-env.tsv` records `ijPrefs` **empty before and after** the whole sweep, and
`threads.fieldInit` as 0 — the static's initialiser, read before anything could cache a value
into it. Two reasons, one of which is new:

- `Prefs.getThreads()` is the chunk divisor, so a run that had loaded the team's
  `IJ_Prefs.txt` would have chunked their way silently. #89's correction to `measuring.md`
  §3 is that resolving `ij.io.Opener` loads that file.
- **`ImageStack.create` has its own preference reach.** It goes through
  `NewImage.createImage`, and `NewImage`'s five static field initialisers are `Prefs.getInt`
  calls (`NewImage.java:26-30`). Measured: resolving all eight classes the script names
  leaves `Prefs.ijPrefs` at size 0.

So both sides build the specimens from the same `(z0, z1, y0, y1, x0, x1, value)` fill
recipe, `in_md5` is the join, and the reference's specimen builder goes in through
`ImageStack.setVoxel` — the same coercion the filter's output comes out through, which makes
`in_md5` a measurement of the instrument and not only of the recipe. `IJ_Prefs.txt` is
byte-identical (`7156fe2837fcb0b651db96e59072aa59`) across all four launches.

**The one thing that caught the reference's own bug was that join.** `setVoxel`'s 24-bit arm
is a bare `(int)value` and a Java narrowing cast **saturates**, so an unsigned `0xFF0A14C8`
handed in as a JS number (4279240904.0) came out `Integer.MAX_VALUE` — every RGB voxel
identical, and `in_md5` red on the first `--compare`. `| 0` is JS's ToInt32 and the signed
pattern a Java caller would have written.

## 9. The residues

Three, all named rather than left implied.

**The sort's NaN ties.** Java's `DualPivotQuicksort.sort(float[])` moves NaNs to the end by
*swapping* them with the last non-NaN element, so the relative order of two NaNs is the swap
loop's rather than their original order. PyFiji's sort is stable, which is a *choice* where
ij1 has a mechanism. It is unobservable unless one voxel's neighbourhood holds **two** NaNs
*and* the median index lands among them, and no reference row reaches that —
`test_what_the_sorts_nan_ties_cannot_say` asserts the absence, so a specimen that does
arrive later turns this from unmeasured into a question.

**`filterHyperstack`'s multi-channel arm**, which refuses by name at #90's
`RGBStackMerge.mergeHyperstacks`.

**The bulk `setVoxels`/`getVoxels` pair**, §6 above — present in the class, unused on this
path, and rounding differently.

## 10. The mutation pass asked for two more reference rows

**48 mutants, 45 killed, 3 survivors**, all three **provably** inert:

- `for i in range(1, n)` → `range(0, n)` in the extrema. Iteration 0 compares
  `values[0] < values[0]`, which is false for every value including NaN, so the extra
  iteration cannot update the seed.
- `values > ceiling` → `values >= ceiling` in the coercion. At exactly the ceiling the
  assignment writes the value the cell already holds.
- `n_channels == 1` → `<= 1` in the hyperstack shortcut. An `ImagePlus` never has zero
  channels.

The pass earned its place with the two rows §2 describes: without a radius whose float32
square rounds up (sqrt(3)) and one whose float32 square underflows (1e-30), the `float`
multiply at `StackProcessor.java:227-229` could have been float64 and every one of the other
732 rows would still have agreed. Three more survivors became tests rather than paragraphs —
the composite refusal's exact condition, the dialog's narrowing to float32, and the sort's
total order. And one became a *change*: `ImageStack.create` now reaches its 8- and 24-bit
range through `update(Plane(...))` — the mechanism `ImagePlus.getStack` uses — rather than
assigning `0.0, 255.0`, so `Plane.range()` stays the one home for the four processors' four
answers and a mutant that stops reading it dies.

## 11. Verification

`python -m pytest` **2522 passed**. `tools/filters3d_survey.py --compare` at **734 rows /
13946 cells, all agreeing, 0 not answerable**. All eleven check tools exit 0.
`build/mutate88.py --verify` reports `clean`. `IJ_Prefs.txt` is byte-identical
(`7156fe2837fcb0b651db96e59072aa59`) across all four launches.
