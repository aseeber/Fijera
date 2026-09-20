# `ij.plugin.GaussianBlur3D`, one row, and the two `ImageStack` methods underneath it

[#366](https://github.com/aseeber/PyFiji/issues/366) — a hundred and nineteen lines of ij1,
six methods, and **the first row in this port whose answer turns on whether a method hands
back the array it was given.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Gaussian Blur 3D...` | specimen-dependent | `(none)` | `blur(imp, 2, 2, 2)`, `GaussianBlur3D.java:38` | **runs** |

The module is [`src/pyfiji/ij1/gaussian_blur_3d.py`](../../src/pyfiji/ij1/gaussian_blur_3d.py)
and the tests are
[`tests/test_gaussian_blur_3d.py`](../../tests/test_gaussian_blur_3d.py). The reference is
`gaussian-blur-3d-reference.tsv` — **1,455 cells over 240 cases**, measured under `jjs` with
no Fiji running by `tools/gaussian_blur_3d_reference.js` and diffed by
`tools/gaussian_blur_3d_survey.py --compare`: all agreeing.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, and `docs/wayfinder/fiji-locks.md` §3 records what that classification
cost here — an eleventh consecutive entry, and the first whose largest group is about a class
the row is not named after.

## 1. Two halves, two doors, and only one of them was here

`blur` (`:38-58`) is a disjunction and a test, and they reach different classes:

    if (sigmaX>0.0 || sigmaY>0.0)   ->  stack.getProcessor(i), GaussianBlur.blurGaussian
    if (sigmaZ>0.0)                 ->  blurZ, which never asks for a processor at all

The first half is `ij.plugin.filter.GaussianBlur`, which this port has had since
[#87](https://github.com/aseeber/PyFiji/issues/87) and which is graded against its own
reference. This ticket added none of it: the write-back is the aliasing
`ImageStack.getProcessor` already has — ij1 builds a fresh processor over the slice's array
(`ImageStack.java:316-325`), lets `blurGaussian` write into it, and throws the processor away.

The second half pulls a `w × 1 × d` slab of **floats** out of the stack with
`ImageStack.getVoxels`, wraps it in one `FloatProcessor`, blurs along that processor's `y`
axis and pushes it back with `setVoxels`. **The port had neither method**, and the row could
not be built without them — which is what makes this row's cost a gap in `ij.ImageStack`
rather than a gap in `ij.plugin`.

## 2. `setVoxels` is not `setVoxel`, and the difference is one letter three times

`ImageStack` has a singular and a plural, and they do not round the same way. `:433-437`:

    if (value>255.0) value = 255.0; else if (value<0.0) value = 0.0;
    bytes[y*width+x] = (byte)(value+0.5);           // a double add

and `:540-546`:

    if (value>255f) value = 255f; else if (value<0f) value = 0f;
    bytes[y*width+x] = (byte)(value+0.5f);          // a float add

`image_stack.coerce` is the double spelling and `image_stack.set_voxels` keeps its own float
one rather than reusing it. The two agree on every value a blur can produce; they are written
separately because ij1 writes them separately and because this method's other two arms are
**not** the singular's at all:

  * the **32-bit** arm (`:559-564`) is a bare `floats[i] = value` with no clamp, so an
    infinity that entered the kernel comes back out;
  * the **24-bit channel** arm (`:597-602`) is `(int)voxels[i] & 0xff` merged into the pixel
    it just read, with no clamp anywhere — and it preserves the alpha byte, because it
    rebuilds the packed int from the old one rather than from the three channels.

The reference's `voxels` group drives all four arms on eight specimens across twenty-four
crafted values, both overloads of both methods: **530 of the 1,455 cells**, which is the
largest group in the table.

## 3. One raises, the other drops, and it is a fact about where a line sits

`getVoxels` decides `inBounds` for the whole slab at `:460`, not per voxel, so a slab that
leaves the stack anywhere takes the `getVoxel` arm *everywhere* — and `getVoxel:424` throws.
`setVoxels` takes the `setVoxel` arm the same way, and `setVoxel:429`'s guard has **no else**,
so the out-of-range voxels are dropped and the in-range ones are written. One partial write
against one exception, from two methods that open with the same expression.

Except on a 24-bit stack with a channel, where it is a third answer. `:592-593` is

    for (int z=z0; z<z0+d; z++) {
        int[] ints = (int[])stack[z];

and that read is **outside** the bounds test, where the plain overload's equivalent (`:538`)
is two statements inside it. So an out-of-range `z` throws an
`ArrayIndexOutOfBoundsException` from the array index itself, where every other specimen comes
back having written what it could. Measured, not read: the reference's `oob` rows are seven
`OK`s and one `RAISED`, and the exception classes differ.

`image_stack.set_voxels` reproduces all three. The exception *class* does not survive the
crossing — Python has one `IndexError` where Java has two — so the comparison asks the
question that is answerable: **PyFiji raises where ij1 raises and drops where ij1 drops.**
`tests/test_gaussian_blur_3d.py::test_the_two_arms_that_raise_are_the_only_two` pins the two
arms so that reach is a measurement rather than a promise.

## 4. The processor is built once, and that is not the decision that matters

`blurZ`'s loop (`:69-79`) is four statements:

    zpixels = stack.getVoxels(0, y, 0, w, 1, d, zpixels, channel);   # :72
    if (fp==null) fp = new FloatProcessor(w, d, zpixels);            # :73-74
    gb.blur1Direction(fp, sigmaZ, accuracy, false, 0);               # :76
    stack.setVoxels(0, y, 0, w, 1, d, zpixels, channel);             # :77

`fp` is built on the first row and never rebuilt, so it stays aliased to the array the first
`getVoxels` returned. Every row after the first is blurred **only because `getVoxels` refills
its argument in place** — `:461-462` reallocates on a null or a wrong length, and `w*1*d`
never changes inside this loop.

That reads like the `if (fp==null)` is the load-bearing line. It is not, and the pair of
mutants in `tests/test_gaussian_blur_3d.py` is what says so:

| mutant | cells moved |
| --- | --: |
| `get_voxels` allocates a new array every call | **169** |
| the `FloatProcessor` is rebuilt on every row | **0** |

Rebuilding the processor changes nothing, because the array it would be rebuilt over is the
same array. Making `get_voxels` allocate leaves the processor on row 0's buffer, so
`blur1Direction` re-blurs row 0 for ever and `setVoxels` writes back the slab it had just
fetched — every row but the first comes out untouched. **A reference-identity argument is
holding up the pixels, not the speed**, and a transcription that treated `getVoxels`'
`voxels` parameter as an optimisation would have been silently wrong on all but one row of
every image.

The zero is deliberate and it is not a hole: it is a measurement of which of two statements
carries the answer, which is why it is a test of its own rather than a line in
`MUTANTS_WORTH`.

## 5. What each design decision is worth

Nine decisions, each deleted in turn against the committed table. Read off the derivation in
`tests/test_gaussian_blur_3d.py`, not estimated:

| decision deleted | cells moved |
| --- | --: |
| `blur_z` blurs along x | 171 |
| `get_voxels` allocates instead of refilling | 169 |
| `get_voxels` pads out of bounds instead of raising | 20 |
| `blur_z` treats every stack as one channel | 20 |
| `set_voxels` rounds with `rint` instead of `+0.5` | 16 |
| `get_voxels` reads a 24-bit pixel unsigned | 12 |
| `blur` keeps the selection | 7 |
| `blur`'s accuracy is always 0.0002 | 3 |
| `set_voxels` drops out of bounds on the RGB arm too | 1 |

The smallest two are worth reading together. **The accuracy is worth three cells** — ij1 asks
`imp.getBitDepth()` and takes `0.002` for 8-bit and RGB against `0.0002` for everything else
(`:47`, `:62`), and over these specimens that choice changes three digests and no more.
**The RGB out-of-bounds arm is worth one**, and it is the one row in the whole table where a
transcription that had read `setVoxels` as *one* method with a channel parameter would
disagree. Neither is a decision a reader would defend from prose; both are decisions the table
can see.

## 6. A macro that names no key is a click, and the one that names a bad value is a zero

`showDialog` (`:24-36`) reads three numbers back and **never tests `gd.invalidNumber`**. That
is safe for a reason worth measuring rather than assuming: under macro options
`getNextNumber` answers `Macro.getValue(macroOptions, label, defaultText)`, and the default
text is the number `addNumericField` was given — which is the static. So

  * `wontmatch=1` leaves all three sigmas at 2.0 and is cell for cell the same as
    `x=2 y=2 z=2`;
  * `x=3` moves one and leaves the other two;
  * `x=abc y=2 z=2` is the only string in the group that reaches a `NaN`.

And a `NaN` sigma is **a zero sigma**, not an abort: `NaN>0.0` is false everywhere this class
tests a sigma, so that click skips the x direction and runs the other two. The reference
carries `blur(imp, 0, 2, 2)` as a triple for no other reason than to be the digest the
`badvalue` row has to land on — and it does.

## 7. The sub-volume is a second index, not a copy

`getVolume` (`:102-117`) builds a new `ImageStack` out of `stack1.getProcessor(n)`, and
`addSlice(String, ImageProcessor)` stores that processor's own array (`:120`). So a volume
shares its pixels with the image, `blurZ` writes through it, and `blurHyperStackZ` has no
write-back statement because there is nothing to write back. The reference records
`volume.same` against the parent stack's slice on every case and it is `true` every time.

Two of ij1's own loose ends are transcribed rather than tidied: `nVolumes` at `:87` is
assigned and never read, and the `nSlices==1` arm **rebinds its own `t` parameter** (`:106`),
so `blurHyperStackZ`'s `getVolume(imp, c, 1)` collects that channel's *frames* and the `1` it
was passed is ignored. A one-slice hyperstack therefore blurs along time, which is the only
thing a z blur can mean when there is no z.

## 8. One cell of 1,455 disagreed, and it was PyFiji's

The first full `--compare` came back 1,400 of 1,401 — and the one that moved was not this
row's at all. `GenericDialog.getNextNumber`'s macro-error message indents its three lines with
a **tab and a space** (`GenericDialog.java:1223-1225`), and
`src/pyfiji/ij1/generic_dialog.py` had written three spaces. That message is the whole of what
`IJ.getErrorMessage()` hands back, so the difference is a readable cell rather than whitespace
nobody sees; it is fixed in the same commit.

It is worth recording where it came from. Nothing in this ticket set out to grade
`GenericDialog`: the cell exists because the `row` group records `IJ.getErrorMessage()` after
every click, and it records that because a click that *had* errored would otherwise have
looked like a click that worked. A negative cell nobody expects to fire is how a table finds
a defect in a class it was not about.
