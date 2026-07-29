# 16-bit to 8-bit, measured against the team's own Fiji

What `Image ▸ Type ▸ 8-bit` does, and what PyFiji had to get right to produce the
same bytes. Resolved in [Make 16-bit to 8-bit conversion run, matching ij1's pixels
exactly](https://github.com/aseeber/PyFiji/issues/29), which is **milestone 1**
([`first-milestones.md`](first-milestones.md)).

Source citations are against the pinned **ij1 1.54p** tree, matching ADR 0005.
Where this doc disagrees with a running Fiji, Fiji wins — correct it here.

Two commands regenerate everything:

```bash
python tools/convert_survey.py --write-synth && "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple --run tools/convert_reference.js && python tools/convert_survey.py --compare
```

## The answer

**It runs, and every byte matches.** 23 plane digests — the fixture under five
display-range setups on both of `Converter`'s branches, plus three purpose-built
specimens — are identical to what the team's Fiji produces, and so are the probe
pixels, the post-conversion display range, the `changes` flag and both status
strings. Fiji's own output is committed as
[`convert-reference.tsv`](convert-reference.tsv), verified byte-identical across
two runs.

| | |
| --- | --- |
| Reference rows | 23, from 15 cases (12 fixture, 3 synthetic) |
| Plane digests matching Fiji | **23 / 23** |
| Tests | 476 (was 424), 52 new |
| Mutations of the load-bearing rules | **14 / 14 caught** by a named test |

`python -m pyfiji --open <file>.tif` then `Image ▸ Type ▸ 8-bit` is the click path,
and the status bar reads `0.11 seconds, 38.5 million pixels/second` afterwards, as
Fiji's does.

## The arithmetic, and the five ways to get it wrong

`TypeConverter.convertShortToByte`, `TypeConverter.java:53-63`:

```java
int value, min=(int)ip.getMin(), max=(int)ip.getMax();
double scale = 256.0/(max-min+1);
for (int i=0; i<size; i++) {
    value = (pixels16[i]&0xffff)-min;
    if (value<0) value = 0;
    value = (int)(value*scale+0.5);
    if (value>255) value = 255;
    pixels8[i] = (byte)value;
}
```

1. **`256.0/(max-min+1)`, not `255.0/(max-min)`.** On the fixture's own 0..10870
   range the two disagree on **5284 of 10871** values. A test that sampled three
   values instead of sweeping the range passed under both — which is how it was
   first written here.
2. **`min`/`max` are the display range**, so where Brightness/Contrast was left
   decides the exported bytes. The single most consequential fact about milestone 1.
3. **There are two roundings and they go opposite ways.** The `+0.5`-then-truncate
   in the loop is round-half-up. But the display range was *already* rounded on the
   way in, by `ShortProcessor.setMinAndMax`'s `(int)Math.round` (`:272-273`) — also
   half-up — while `IJ.d2s`, four lines away in PyFiji, goes through a
   `DecimalFormat` built with no `setRoundingMode` and therefore takes Java's
   **HALF_EVEN** default (`IJ.java:113-117`). Asking for a display range of
   10.4..200.6 gives **10..201**, so a float range would scale by 256/191 where
   ij1 scales by 256/192.
4. **The clamps sit on opposite sides of the multiply** — and this earns its place
   on exactly one path. Collapsing them into a single `clip(0, 255)` changes
   *nothing* while `scale > 0`, and changes 4000 of 4001 pixels once `max < min`
   makes the scale negative. That is reachable: `ShortProcessor.setMinAndMax` has
   **no `max<min` guard**, where `ByteProcessor`'s returns early without storing
   anything (`ByteProcessor.java:434-435`).
5. **A zero-width range is not an error.** `256.0/(7-7+1)` is 256, so everything
   above the minimum saturates — and this is reachable, not hypothetical: the
   `p1blank` specimen opens at exactly `7..7`.

**The same seven lines appear twice in ij1.** `ShortProcessor.create8BitImage`
(`ShortProcessor.java:125-145`) is character-for-character the same scaling, so
**converting to 8-bit exports exactly the bytes that were already on screen.** The
suite asserts the two agree, so upstream drift in either says which.

There is a **third** formula in that method, and `Converter` guarantees it is never
the one used: with a threshold set and a red LUT, `create8BitImage` scales by
`255.0/(max-min+1)` and clamps to **254** (`ShortProcessor.java:133-135`).
`Converter.convert` resets the threshold first (`:51-52`).

## The fixture takes the branch the spec named wrongly

`Converter.convert` splits on `imp.getStackSize()>1` (`Converter.java:44-45`), and
the milestone fixture is a **two-slice stack** (#28). So a click on it reaches
`StackConverter.convertToGray8` — and `ImageConverter.convertToGray8` *returns* at
`:25-28` before its own body ever runs:

```java
if (imp.getStackSize()>1) {
    new StackConverter(imp).convertToGray8();
    return;
}
```

`first-milestones.md` said the fixture "takes `ImageConverter`'s stack branch",
which reads as though the body ran. It does not, and one thing turns on that: the
`Prefs.useInvertingLut` postlude at `:51-54` — the only *persisted* preference known
to reach milestone 1's pixel values — is **after** the return. **Converting a stack
does not apply the inverting LUT; converting a single image does.** Corrected in
`first-milestones.md`; asserted here.

### One range for the whole stack, read once, before the loop

`StackConverter.java:29, 55-56, 70`: `ip = imp.getProcessor()` is the **current**
slice's, `min`/`max` are read from it once, and `ip.setMinAndMax(min, max)` is
applied to every slice in turn. So plane 2 of the fixture — whose own extent is
`0..992` — is scaled by plane 1's `0..10870`, losing most of its range.

That is not a defect to route around. It is exactly the broadcast semantics
[ADR 0007](../adr/0007-image-data-model.md) chose, and it is now **asserted rather
than described**: `stack_open` plane 2 and `plane2_reset` have the same input digest,
different scale ranges, and different output digests. Same pixels in, different
pixels out, because of where the range came from.

## The rule the fixture could not settle

An opened stack's display range is **slice 1's extent**, from
`Opener.openTiffStack`, `Opener.java:905-911`:

```java
if (fi.fileType==FileInfo.GRAY16_UNSIGNED||...) {
    ImageProcessor ip = stack.getProcessor(1);
    ip.resetMinAndMax();
    stack.update(ip);
}
```

**Reading `FileOpener` instead gives a different rule, and the fixture cannot tell
them apart.** `FileOpener.openStack` (`FileOpener.java:301-303`) has:

```java
if (ip.getMin()==ip.getMax())  // find stack min and max if first slice is blank
    setStackDisplayRange(imp);
```

— slice 1's extent, falling back to the **whole stack's** when slice 1 is uniform.
That path is for a *contiguous* stack, one `FileInfo` with `nImages>1`
(`Opener.java:821-822`); a multi-IFD file gets one `FileInfo` per page and never
reaches it. On the fixture the two rules agree, because plane 1 happens to hold
both the global minimum *and* the global maximum — so a transcription reading "the
whole stack's extent" passes on the team's own data.

Three 64×64 specimens, written by `tools/convert_survey.py --write-synth` with no
ImageJ header, separate them:

| specimen | plane 1 | plane 2 | slice-1 rule | whole-stack rule | **Fiji** |
| --- | --- | --- | --- | --- | --- |
| `p2max` | 0..500 | 0..4000 | 0..500 | 0..4000 | **0..500** |
| `p1blank` | 7 everywhere | 0..4000 | 7..7 | 0..4000 | **7..7** |
| `p1min` | 100..500 | 0..4000 | 100..500 | 0..4000 | **100..500** |

`p2max` refutes the whole-stack rule. `p1blank` refutes the *fallback* — a uniform
first slice opens at `7..7`, so `setStackDisplayRange` demonstrably does not run,
and no amount of reading `FileOpener` would have shown that. Both rules are real
ij1 code; **which one applies is a property of the file's layout**, and only a
specimen says which.

The specimens carry no ImageJ header on purpose: a TIFF ij1 saved stores `min=` and
`max=` in its `ImageDescription`, and `FileOpener.java:458-461` *restores* that
range rather than autoscaling. Saving them from Fiji would have measured the wrong
branch.

## What the command does besides converting

Every one of these is observable, which is why none is dropped
(`Converter.java:14-36`, `:41-55`, `:141-145`):

| | |
| --- | --- |
| `imp.lock()` | fails if already locked, logs `<<Converter: image is locked (...)>>`, converts nothing |
| `imp.setTitle(imp.getTitle())` | the same string back; its own comment says why — *"updates size in Window menu"* (`:31`) |
| `deleteRoi` then `setRoi` | a selection survives the type change |
| threshold reset | otherwise the *thresholding* formula above would be the one used |
| `imp.changes = true` | so closing prompts to save — and it is **restored** on both failure paths (`:124`, `:136`), so a rejected click leaves a pristine image pristine |
| `IJ.showStatus` | `Converting to 8-bit...` before, `IJ.showTime`'s rate line after |
| `Menus.updateMenus()` | moves the check mark in `Image ▸ Type` to the new type |

Two user-visible strings differ by one letter and both are reproduced verbatim:
`Converter.convert:46` builds **`Converting to 8-bit...`** while
`StackConverter:74` shows **`Converting to 8-bits: i/n`**.

**The post-conversion range is 0..255, and in ij1 that is not a call at all.**
`ByteProcessor` declares `private int min=0, max=255` (`ByteProcessor.java:20`) and
its constructor never touches them, so a freshly built one simply *has* the full
range. PyFiji keeps the range on the `Lut` rather than on the plane (ADR 0007), so
it must set 0..255 explicitly — reproducing a field initialiser.

## Two ij1 behaviours corrected in PyFiji on the way

**`reset_display_range`'s third branch is per pixel type.**
`ByteProcessor.resetMinAndMax` is `setMinAndMax(0, 255)` (`:476-478`) — it never
looks at the data — where `ShortProcessor`'s and `FloatProcessor`'s call
`findMinAndMax`. PyFiji treated the branch as one rule, so resetting a converted
image's range gave the plane's own `3..247` instead of `0..255`. All 17 fixture
rows of the reference say 255.

**8-bit and 16-bit display ranges use different formulas.** For 8-bit the range is
a **LUT remap** and never a pixel change: `index = (int)(256.0*(i-min)/(max-min))`
(`ByteProcessor.java:461`) — no `+1` in the denominator and no `+0.5`. So
`short_processor.to_display` was never reusable for the converted image, and
`ij1/byte_processor.py` exists.

## Evidence discipline

- **476 tests pass** (424 before), 52 new, in four tiers that fail differently:
  against the committed reference (needs nothing), against the real fixture (skips
  loudly — it is a private specimen folder), against the synthetic specimens (any
  machine can rebuild them), and against arithmetic built in the test.
- **14 mutations, all caught** by a named test — the two divisor errors, banker's
  rounding in each of the two places, the clamp order, the unrounded range, the
  per-slice range instead of the broadcast, the 8-bit reset, the surviving 16-bit
  range, both open-time range rules, the extra progress call, `d2s`'s mode, and the
  digest's axis order.
- **Three mutations survived the first pass and two of them were the code's fault
  in the sense that mattered** — the tests were asserting the right things about the
  wrong path. Pinning a test to the reference's `scale_min`/`scale_max` asks PyFiji
  to round *nothing*, because the reference records the range **after** `Math.round`;
  and a private `md5` in the test file left the tool's own digest unchecked. Both
  fixed by changing the tests, and one comment of mine was overstated and is
  corrected in place: the clamp order is a no-op for every range a user would
  normally set.
- `convert-reference.tsv` re-ran **byte-identical**, so the reference is
  deterministic rather than a snapshot.
- `IJ_Prefs.txt` byte-identical before and after every one of the five Fiji runs;
  Fiji exited via `halt(0)`.

## What this does not cover

**`Undo`.** `Converter.convert` calls `Undo.setup(Undo.TYPE_CONVERSION, imp)` on
the single-image path (`:96`) and `ij/Undo.java` does not exist in PyFiji, so a
converted image is undoable in Fiji and is not here. `Edit ▸ Undo` is not wired to
anything either, so nothing can currently observe it — recorded rather than stubbed
with a no-op that would make the call site look finished.

**The other eight `Image ▸ Type` rows.** All nine labels are registered, and the
eight unbuilt ones raise with the ij1 method named rather than doing nothing
silently. Notably `8-bit` on an already-8-bit image is **not** a no-op in ij1: it
routes through a `ColorProcessor` built from the *displayed* image
(`ImageConverter.java:40-49`), so a display range of 50..200 gets baked into the
pixels.

**The slice scrollbar is scaffolding.** ij1 uses a different class for a stack —
`ij.gui.StackWindow` — and none of its geometry has been measured. What is there
shows both slices and the `1/2` in the subtitle rather than presenting a two-slice
file as one image; `first-milestones.md` assigns the fidelity work to **milestone 2**.

**The canvas still has no reference pixels of either kind**, which #29 asked to have
named. Everything above is asserted on *exported pixel values*, which is a stronger
target than the canvas and a different one: nothing here says the converted image is
*drawn* correctly. That gap is unchanged and still sits in the map's fidelity-method
fog.

**Which reader package ships** is [#31](https://github.com/aseeber/PyFiji/issues/31)'s.
`ij1/opener.py` uses `tifffile` because it is already present and #28 measured it
byte-exact on this file; it is the only module that imports it, and
`tifffile.imread()` is deliberately not used — it returns series 0 alone, one plane
of the fixture's two.
