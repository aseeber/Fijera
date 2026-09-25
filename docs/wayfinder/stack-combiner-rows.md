# `Image ▸ Stacks ▸ Tools  ▸ Combine...` — the row runs, and the fill its own class comment promises is guarded on the dimension a depth mismatch does not move

[#387](https://github.com/aseeber/PyFiji/issues/387). `ij.plugin.StackCombiner`, 174 lines,
one row, and the first of the three classes left in `Image ▸ Stacks ▸ Tools ` at the
specimen-dependent tier. It runs: **844 reference cells over 68 calls, 844 agree, 0 disagree,
nothing gated**.

Everything below is measured. `tools/stack_combiner_reference.js` is ij1 measuring itself
under `jjs -cp ij-1.54p.jar` with no Fiji running and no preferences loaded;
`docs/wayfinder/stack-combiner-reference.tsv` and `-env.tsv` are what it wrote;
`tools/stack_combiner_survey.py --compare` diffs PyFiji against it cell by cell, and
`tests/test_stack_combiner.py` is the suite. `src/pyfiji/ij1/stack_combiner.py` is the module.

The finding is a **defect in ij1 that a faithful port has to reproduce**, and it is
transcribed rather than repaired.

## 1. The class comment promises a background fill that one of the two mismatches never gets

`StackCombiner.java:14`, ij1's own words:

> Unused areas in the combined stack are filled with the background color.

There are two ways to leave an unused area in a combined stack and the fill is guarded on one
of them.

```java
// combineHorizontally
int w3 = w1 + w2;                                   // :77
int h3 = Math.max(h1, h2);                          // :78
...
if (h1!=h2) { ip3.setColor(background); ip3.fill(); }            // :86-89
if  (i<=d1) { ip3.insert(stack1.getProcessor(1),0,0);  ... }     // :90-94
if  (i<=d2) { ip3.insert(stack2.getProcessor(1),w1,0); ... }     // :95-98
```

`combineVertically:121` is the same statement with `w1!=w2`. Each guard tests the dimension
**perpendicular** to the join — the one that makes a slice ragged — and neither tests `d1!=d2`.
A depth mismatch does not make a slice ragged; it leaves whole slices half unwritten, because
`:90` and `:95` simply stop inserting once a stack runs out and what stays is
`ip.createProcessor(w3,h3)`'s zero-filled array.

Two pairs, one dimension apart, with the background planted white. The far corner of the last
slice, from `docs/wayfinder/stack-combiner-reference.tsv`'s `probes` column:

| pair | shapes | what differs | `3,9,3` | |
| --- | --- | --- | --- | --- |
| `a8/t8` | 5×4×3 and 5×2×3 | the heights | **255** | the fill fired |
| `a8/one8` | 5×4×3 and 5×4×1 | the depths | **0** | it did not |
| `a16/t16` | 5×4×3 and 5×2×3 | the heights | **526** | the display maximum |
| `a16/o16` | 5×4×3 and 5×4×1 | the depths | **0** | below the range entirely |

The 16-bit pair is the sharper of the two: `0` is not merely the wrong colour, it is a value
*outside* the display window the same combine installed (`dmin=50`), so the unfilled half is
clipped black on a stack whose own minimum is 50.

`a8/d8` is the same thing from the other side — 5×4×3 against 5×4×5, so slices 4 and 5 have a
zeroed **left** half where `stack1` ran out.

## 2. On the desktop's own background the fill cannot be told from its own absence — except under an inverting LUT

`Toolbar.backgroundColor` is `Prefs.getColor(Prefs.BCOLOR, Color.black)`
(`Toolbar.java:103`). No preferences are loaded under `jjs`, and this machine's `IJ_Prefs.txt`
saves `#000000` as well (`prefs.BCOLOR`'s note), so the background is black either way. On a
grey ramp `getBestIndex(black)` is index 0 — which is exactly what `createProcessor` has
already written. **The guard and its absence produce identical pixels on the default.**

That is why every pair in the reference is swept twice, once on the JVM's black and once with
`Toolbar.backgroundColor` planted white by reflection. It is also why one pair matters more
than the rest: with a **descending** palette `getBestIndex(black)` is 255, so the default
background is the only one that shows.

| pair | background | `1,9,3` |
| --- | --- | --- |
| `inv8/t8` | black (the JVM's own) | **255** |
| `inv8/t8` | white (planted) | **0** |

Every other pair in the table is the other way round. A click on this desktop takes the first
row.

## 3. What `setColor` writes is not the colour, and it is four different numbers

`ip3.setColor(Color)` is `getBestIndex` on the processor's own palette followed by a per-type
rescale — four overrides, transcribed in `image_processor.color_value`. White, as measured:

| type | rule | pair | cell |
| --- | --- | --- | --- |
| 8-bit, grey ramp | index 255 | `a8/t8` | `1,9,3=255` |
| 8-bit, inverting LUT | index **0** | `inv8/t8` | `1,9,3=0` |
| 16-bit | `min + (max-min)*255/255` | `a16/t16` | `1,9,3=526` |
| 32-bit | the same | `f32/t32` | `1,9,3=8` |
| RGB | `color.getRGB()`, no index | `rgb/trgb` | `1,9,3=16777215` |

## 4. The result's display range is slice 1 of `stack1`'s, and it clips what the combine itself produced

`:80` reads `stack1.getProcessor(1)` **once**, before the loop, and every output slice is
`ip.createProcessor(w3,h3)` — which carries the range for 16- and 32-bit unconditionally
(`ShortProcessor.java:185`, `FloatProcessor.java:238`) and for 8-bit when a colour model has
been installed (`ByteProcessor.java:139-140`). `ImageStack.addSlice`'s `if (nSlices==0)` then
copies it onto the new stack (`ImageStack.java:115-119`).

So `a16/t16` comes back `dmin=50 dmax=526`, slice 1's extremes, while slice 3 of the **result**
holds 1439. Nothing in the class looks at `stack2` or at any slice past the first when
deciding how the combination will be shown.

## 5. Both arguments come back empty, and one line is the whole self-combine case

`:93` and `:97` are `deleteSlice(1)` — the front of each source, once per output slice. Every
one of the 60 reference rows that ran with two distinct stacks records `after1=0 after2=0`.
A caller that means to keep its stacks must copy them first; `run` gets away with it by
closing both images on the next line (`:50-53`).

`:92`'s `if (stack2!=stack1)` is reference identity and is the only thing that makes a
self-combine work: handed one stack twice, the loop deletes from it once per turn instead of
twice, so both halves of every output slice are the same plane. The reference's `self:a8` rows
drive exactly that and record `after2=same-object`.

`showDialog` has no guard against choosing one image twice —
`Concatenator.showDialog:412-415` has exactly that guard one row down the same submenu — so a
click can reach this arm.

## 6. `:80` is the first statement of both methods and nothing guards it

`ImageProcessor ip = stack1.getProcessor(1)` runs before the loop and before any test of
either size, though `:70` has just read `stack1.getSize()`. An empty first stack raises
`java.lang.IllegalArgumentException: Argument out of range: 1` out of a public method, with
`stack2` untouched — the reference's four `mt8/a8` rows, `after2=3`. PyFiji's
`Stack.get_pixels` raises `IndexError` with ij1's own message text.

## 7. Three declared locals nothing reads, and one flag assigned and never tested

| line | text | |
| --- | --- | --- |
| `:81` | `ImageProcessor ip1, ip2, ip3;` | `ip1` and `ip2` are never assigned |
| `:116` | `ImageProcessor ip1, ip2, ip3;` | the same line in the other copy |
| `:158` | `int[] index = new int[3];` | three lines above `index1` and `index2`, which are not it |
| `:37` | `boolean isHyperStack2 = ...` | `:56` tests `isHyperStack1` alone |

The fourth is the one with a consequence: a plain first image beside a hyperstack loses the
second image's shape, silently, because the only `setDimensions` is behind the first image's
flag.

## What the reference does not reach, and why

**The dialog.** `showDialog:140` opens on `WindowManager.getIDList()`, which is fed by
`WindowManager.addWindow(Window)` and therefore by a real `ImageWindow` with a peer. There is
no macro-options door round it the way `Projector`'s numeric dialog has one, so a headless JVM
cannot put two entries in that list. `combineHorizontally` and `combineVertically` are
`public` and are the whole of the pixel work; `run:49` is one ternary over them.

Everything this document says about `run`, `showDialog` and `error` is therefore **reading**,
asserted against PyFiji's own `WindowManager` and `GenericDialog` in
`tests/test_stack_combiner.py`'s fourth tier, and against the pinned Java source in its third.
The click itself is exercised there end to end: two images in, `Combined Stacks` out, both
sources closed.

**The mixed-depth pair is a door no click has.** `run:24-27` refuses two images of different
bit depths, and the public methods do not — so `a8/a16` in the reference is an 8-bit result
whose right half is a 16-bit stack pushed through `TypeConverter` by `insert`. It is measured
because the method is public and a scripted caller can reach it, and it is flagged here
because no reading of the menu row would predict it.

## What the mutation pass settled

Seven of eight mutants of the port die against the table; one survives, and it is the one ij1
already told us about.

| mutant | cells disagreeing |
| --- | --- |
| `:86`'s guard tests `d1!=d2` instead of `h1!=h2` | 19 |
| `stack2` inserted at `0` instead of `w1` | 64 |
| the `stack2!=stack1` guard removed | 22 |
| `:121`'s guard never fires | 4 |
| the slice label is a string instead of `None` | 32 |
| `ip` captured from `stack2` instead of `stack1` | 62 |
| the fill value taken from the foreground | 14 |
| **the palette dropped from `new Stack(...)`** | **0** |

The survivor is `new ImageStack(w3, h3, stack1.getColorModel())`'s third argument, and it is
dead in ij1 for the reason `Concatenator.createHypervol` records: `addSlice(String,
ImageProcessor)`'s `if (nSlices==0) cm = ip.getColorModel()` (`ImageStack.java:116`) overwrites
it on the first slice, and here the two are the same palette anyway because `ip3` came from
`stack1`'s own processor. It is passed through as ij1 passes it, with the reach named rather
than asserted.

The pass also asked for two pairs the first table did not have: `n8/a8`, because `:121`'s
guard had one pair driving it, and `inv8/t8`, because nothing in the table reached
`getBestIndex` on a descending palette at all — which is how §2 came to exist.

## What this row cost the tree

One new module, one new predicate, and nothing repaired. `LUT.LutsDiffer`
(`LUT.java:112-136`) is new in `ij1/lut.py` and its only caller in the whole 1.54p tree is
`StackCombiner.run:30`; everything else the row needed —
`ImageStack.addSlice`, `ImageProcessor.createProcessor`, `insert`, `color_value`, `fill`,
`duplicator.create_image_plus`, `composite_image.wrap` — was already built and already right.

`LutsDiffer`'s own first three lines are worth knowing: it answers **false** unless *both*
images are composites, so the pair most likely to have two different palettes — a composite
beside a plain image — is the pair the predicate cannot see, and `run` then combines them
channel by channel rather than converting to RGB.
