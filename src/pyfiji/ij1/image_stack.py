"""TRANSCRIPTION — ij/ImageStack.java, the part a three-dimensional filter touches.

WHY THERE IS AN OBJECT HERE AT ALL
==================================

[ADR 0007](../../../docs/adr/0007-no-image-processor.md) ruled out an `ImageProcessor`
object and [#86](https://github.com/aseeber/PyFiji/issues/86) introduced `Plane` as the
narrow exception: a **parameter object** carrying exactly the fields a coercion reads off
one processor. `Stack` is the same move one dimension up, and it earns its place for a
reason `Plane`'s docstring cannot supply — **`Filters3D`'s RGB arm mutates the stack it
was given**. `ChannelSplitter.splitRGB(stack, false)` calls `stack.deleteSlice(1)` once
per slice (`ChannelSplitter.java:141-142`), so a public static that looks like a pure
function empties its argument, and a value object of pixels could not express that.

So `Stack` is mutable, like ij1's, and holds a **list of 2-D slices** rather than one 3-D
array. `addSlice` and `deleteSlice` are then what they are in ij1 rather than array
surgery, and `volume()` is the 3-D view a filter wants.

WHAT IS HERE

    create              `:653-660`, and it is not `new ImageStack(w,h)` — it goes through
                        `IJ.createImage` -> `NewImage.createImage`, which is why an RGB
                        stack comes back with **slice 1 opaque and every other slice
                        transparent** (see `create`).
    get_voxel/set_voxel `:406-457`, the whole output coercion of all six 3D filters:
                        two clamps, a `+0.5` in **double**, a truncating narrowing cast,
                        and a 32-bit arm with no clamp at all.
    get_pixels          `:214-218`, one-based.
    get_processor       `:307-335`, as a `Plane` — what `RGBStackMerge` reads, and it
                        carries the palette and the display range (see there).
    add_slice           `:143-...`, the `(String, Object)` overload — raw pixels, no
                        conversion. `ChannelSplitter.splitRGB` uses this one.
    add_slice_processor `:104-120`, the `(String, ImageProcessor)` overload — and it is
                        **not** the same method. It runs `convertType` first, so a slice
                        of another bit depth is silently rescaled into the stack's (see
                        `add_slice_processor`). Both of `RGBStackMerge`'s stack builders
                        use this one.
    delete_slice        `:169-...`
    bit_depth           `:635-639`, **derived from slice 1's dtype when unset**, which is
                        how `splitRGB`'s three byte stacks come back as 8-bit without
                        anyone saying so.
    stack_of/set_stack  `ImagePlus.getStack`/`setStack` across ADR 0007's boundary, and
                        `stack_of` **caches on the image** because `:1783` does.
    is_rgb/is_hsb/      `:359-377`, the four pseudo-type predicates — **all decided by
    is_hsb32/is_lab     slice 1's label**, not by the pixels. Added by
                        [#365](https://github.com/aseeber/PyFiji/issues/365), because
                        `Converter.convert:60-71` dispatches on them and
                        `Menus.updateMenus:1249-1259` reads them for the check mark.
    is_virtual          `:381-383`, ij1's own base-class `false`. See below.

`min`/`max` (`:20-21`) are the two private doubles `ImagePlus.getStack` fills from the
processor (`:204-211`) and `create` then overwrites for 16- and 32-bit. They are carried
because `create`'s asymmetry is a reference row, and because `addSlice`'s processor
overload copies them off the **first** slice (`:115-119`).

WHAT IS NOT HERE

No `cTable`, no roi, no `viewers`, no virtual-stack door, no `getVoxels`/`setVoxels` bulk
pair. (`cm` **was** on that list until #90, which needed it — see `palette` and
`get_processor` — and **labels until #91**, see below. `VirtualStack` left that list at
[#581](https://github.com/aseeber/PyFiji/issues/581), and the door did not: `ij1/virtual_stack.py` is that subclass and it is a
`PlaneSource`, not a `Stack`, so a `Stack` is still always resident and `stack_of` still
materialises.) *The door* is what is missing on the
virtual side rather than the predicate: `is_virtual` is here and returns `false`, which is
`ImageStack`'s own answer; `VirtualStack` is the subclass that overrides it and there is no
subclass. The bulk pair is worth naming
rather than merely omitting: it exists (`:459-581`), `filter3D` does not use it, and **its
rounding rule is different** — `(byte)(value+0.5f)` against a `float` clamp where
`setVoxel` uses `+0.5` against a `double` one. Two spellings of one coercion in one file,
and only one of them is on this path.

THE LABELS ARE HERE, AND #90 IS WHY THEY WERE NOT
=================================================

`RGBStackMerge.mergeHyperstacks` copies `stacks[c].getSliceLabel(...)` onto every slice of
the merged stack (`RGBStackMerge.java:302-305`) — the first caller in the tree that reads
one — and #90 named the absence at that loop rather than building a store, because nothing
in its reference read a label back and the labels it would have copied were all null.

#91's does. `Concatenator.concat` reads a label off the source stack and writes it onto the
concatenated one (`Concatenator.java:213`, `:224`), `concatenateHyperstacks` does the same
(`:283`, `:289`), and `concatenator-reference.tsv`'s `labels` column carries the answers —
`one|two|three|alpha|beta|gamma` for a pair of labelled stacks. So the store is here now
(`labels`, `get_slice_label`, `set_slice_label`), parallel to `slices` and kept in step by
every mutator.

**ADR 0007 still keeps the canonical labels on the `ImagePlus`** (`slice_labels`), because
that is where the TIFF writer and the window subtitle read them; `stack_of` and `set_stack`
are the bridge, so a label survives a round trip through either direction.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import image_plus, image_processor
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.image_processor import Plane

#: `Double.MAX_VALUE`, which is `min`'s field initialiser (`ImageStack.java:20`) and what
#: `create` writes back into it for 16- and 32-bit stacks (`:656`).
DOUBLE_MAX = 1.7976931348623157e308

#: `getBitDepth()`'s four answers against the numpy dtype each one stores. 24 is RGB,
#: which occupies 32 bits — packed `0xAARRGGBB` in a `uint32`, as `Plane` does.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

IMAGE_TYPE = {8: GRAY8, 16: GRAY16, 32: GRAY32, 24: COLOR_RGB}


def _bit_depth(image_type: int | None) -> int:
    """`getBitDepth` for a `Plane`'s image type — `COLOR_256` is an 8-bit stack.

    `None` is ij1's `bitDepth == 0`: a `new ImageStack(w, h)` that has had no slice added
    yet, whose depth the **first** `addSlice(String, ImageProcessor)` decides
    (`ImageStack.java:130-132`). `RGBStackMerge` builds both of its stacks that way.
    """
    if image_type is None:
        return 0
    if image_type == COLOR_256:
        return 8
    return image_plus.BIT_DEPTH[image_type]


def coerce(values, bit_depth: int) -> np.ndarray:
    """`setVoxel`'s arithmetic, ImageStack.java:426-455, over a whole array.

    **One home for four rules**, because this is the only thing that decides what any of
    the six filters writes and because the eight/sixteen pair differ by one literal:

        8-bit   `if (value>255.0) value=255.0; else if (value<0.0) value=0.0;`
                then `(byte)(value+0.5)`
        16-bit  the same against `65535.0`, then `(short)(value+0.5)`
        32-bit  `(float)value` — **no clamp at all**, so a negative variance reaches a
                pixel unchanged and a NaN keeps its payload
        24-bit  `(int)value`, which truncates toward zero

    Three things a reading gets wrong, all of them measured in the reference's `voxel`
    group:

    * **NaN takes neither clamp**, because `NaN>255.0` and `NaN<0.0` are both false. So
      the 8- and 16-bit arms reach `(byte)(NaN+0.5)`, and a Java narrowing cast of NaN to
      an integral type is **0**. A `np.clip` would have propagated the NaN and a `np.nan_to_num`
      would have given 255.
    * **`+0.5` then truncate is not round-half-even and not `numpy.rint`.** 254.5 goes to
      255 and 127.5 goes to 128, where `rint` gives 254 and 128.
    * **The 8-bit clamp happens first**, so 255.5 becomes 255 and not 256 — while the
      16-bit arm at the same input gives 256, because 255.5 is nowhere near *its* clamp.
      One input, two arms, two answers, and the reference has the pair.
    """
    values = np.asarray(values, dtype=np.float64)
    if bit_depth == 32:                                     # :447-449
        return values.astype(np.float32)
    if bit_depth == 24:                                     # :451-453
        return _to_int(values).astype(np.uint32)
    ceiling = 255.0 if bit_depth == 8 else 65535.0          # :430-432 / :441-443
    clamped = np.where(values > ceiling, ceiling,
                       np.where(values < 0.0, 0.0, values))
    return _to_int(clamped + 0.5).astype(DTYPE[bit_depth])  # :434 / :445


def _to_int(values: np.ndarray) -> np.ndarray:
    """Java's narrowing cast from `double` to `int`: truncate toward zero, NaN to 0.

    The saturation at `Integer.MIN_VALUE`/`MAX_VALUE` is only reachable through the
    24-bit arm, which has no clamp in front of it — `voxel`'s `+Infinity` row comes back
    `7fffffff` and its `-Infinity` row `80000000`.
    """
    with np.errstate(invalid="ignore"):
        out = np.trunc(np.nan_to_num(values, nan=0.0, posinf=2 ** 31 - 1,
                                     neginf=-2 ** 31))
    return np.clip(out, -2 ** 31, 2 ** 31 - 1).astype(np.int64)


def _merge_channel(old, colour, channel: int | None) -> int:
    """`setVoxels`' channel merge, ImageStack.java:598-602, as a **signed** 32-bit result.

    Three masks and three shifts, and the `switch` has no `default` — a channel outside
    0..2 leaves the pixel it read, so the write puts the same value back. Signed because
    `Stack.set_voxel` coerces through `_to_int`, which saturates at `Integer.MAX_VALUE`
    and would flatten an unsigned `0xFF0A14C8`.
    """
    old = int(old) & 0xFFFFFFFF
    byte = int(colour) & 0xFF
    if channel == 0:
        value = (old & 0xFF00FFFF) | (byte << 16)
    elif channel == 1:
        value = (old & 0xFFFF00FF) | (byte << 8)
    elif channel == 2:
        value = (old & 0xFFFFFF00) | byte
    else:
        value = old
    return value - (1 << 32) if value >= (1 << 31) else value


class Stack:
    """An `ImageStack`: a list of 2-D slices, a pixel type, and two display numbers.

    `image_type=None` is ij1's `bitDepth == 0` — see `_bit_depth`. Every method that needs
    a dtype raises rather than guessing, and `add_slice_processor` is what fills it.
    """

    def __init__(self, width: int, height: int, image_type: int | None,
                 slices=None, dmin: float = DOUBLE_MAX, dmax: float = 0.0,
                 palette=None):
        self.width = int(width)
        self.height = int(height)
        self.image_type = None if image_type is None else int(image_type)
        self.slices: list[np.ndarray] = [] if slices is None else list(slices)
        self.dmin = dmin
        self.dmax = dmax
        #: `ImageStack.java:22`'s `ColorModel cm`, which `getProcessor` installs on every
        #: processor it builds (`:316-325`) and which the **first** `addSlice(String,
        #: ImageProcessor)` copies off its argument (`:116`). `None` is the default grey
        #: ramp, the same convention `Plane.palette` uses.
        #:
        #: It exists because `RGBStackMerge.mergeStacks` asks each source stack's slice 1
        #: `isInvertedLut()` (`:374-376`) — the one caller in the tree that reads a stack's
        #: palette, and the reason #88's `get_processor` could leave it out.
        self.palette = palette
        #: `ImageStack.java:19`'s `private String[] label`, one entry per slice — **added by
        #: #91**, and the module docstring below used to say it was absent.
        #:
        #: `Concatenator.concat` is the first caller in the tree that both reads and writes
        #: one: it takes `stack1.getSliceLabel(slice)` and hands it to
        #: `stack3.addSlice(label, ip2)` (`Concatenator.java:213`, `:224`), and it reads the
        #: label **before** it swaps a smaller processor for a padded one — so a padded
        #: slice keeps the label of what went into it. #90 named the absence at
        #: `mergeHyperstacks`' loop because nothing there read one back; here two reference
        #: columns do.
        #:
        #: Kept the same length as `slices` by every mutator, so a label can only ever be
        #: missing as an explicit `None` — which is what an unlabelled ij1 slice is.
        self.labels: list[str | None] = [None] * len(self.slices)
        #: `ImageStack.java:29`'s `private boolean signedInt`, written only by
        #: `setOptions("32-bit int")` and read by `getProcessor` to decide between an
        #: `IntProcessor` and a `ColorProcessor` for the same packed `int[]` — added by #93.
        #:
        #: Its one writer in the tree is `NewImage.createStack:73-74`, under
        #: `type==RGB && signedInt`, which is reached only for `slices>1`. So the flag is a
        #: property of *stacks* and a single-plane signed-int image has none — see
        #: `set_options`, and the reference's `signedint` column, which is `false` on every
        #: `slices=1` row of the `signed` group.
        self.signed_int = False

    # ---------------------------------------------------------------- construction

    @classmethod
    def of(cls, volume, image_type: int) -> Stack:
        """A stack over a `(depth, height, width)` array, one slice per plane.

        Not an ij1 method — the two-line equivalent of `new ImageStack(w,h)` followed by
        one `addSlice` per plane, which is what `splitRGB` and `mergeStacks` do. **The
        slices are views into `volume`**, so a `set_voxel` on the stack writes through;
        callers that need independence pass a copy, which is what
        `tools/filters3d_survey.py` does per row.
        """
        volume = np.asarray(volume)
        depth, height, width = volume.shape
        return cls(width, height, image_type, [volume[z] for z in range(depth)])

    def duplicate(self) -> Stack:
        """A copy nobody shares a slice with. Not ij1's `duplicate()`, which is `crop`."""
        out = Stack(self.width, self.height, self.image_type,
                    [np.array(s, copy=True) for s in self.slices],
                    self.dmin, self.dmax, self.palette)
        out.labels = list(self.labels)
        return out

    # ---------------------------------------------------------------- queries

    def size(self) -> int:
        """`size()` / the deprecated `getSize()` — ij1 has both and they are one line."""
        return len(self.slices)

    @property
    def bit_depth(self) -> int:
        """getBitDepth, ImageStack.java:635-639.

        ij1 derives it from slice 1's array class when the field is still 0, which is how
        `splitRGB`'s three `new ImageStack(w,h)` results come back as 8-bit. PyFiji keeps
        the image type on the stack, so this is a lookup — and the two agree because
        `add_slice` refuses a dtype the type does not name.
        """
        return _bit_depth(self.image_type)

    def volume(self) -> np.ndarray:
        """The slices as one `(depth, height, width)` array.

        Not an ij1 method. A **copy** when there is more than one slice, because ij1's
        slices are separate arrays and nothing may assume they are contiguous; a caller
        that means to write goes through `set_voxel` or `set_slice`.
        """
        if not self.slices:
            # An untyped empty stack (`bitDepth == 0`) has no dtype to report, so the
            # empty volume takes `uint8` — the shape is what a caller can use and the
            # dtype is what it cannot.
            dtype = DTYPE.get(self.bit_depth, np.uint8)
            return np.zeros((0, self.height, self.width), dtype=dtype)
        return np.stack(self.slices)

    def get_pixels(self, n: int) -> np.ndarray:
        """`getPixels(n)`, ImageStack.java:214-218 — **one-based**, and it raises."""
        if n < 1 or n > self.size():
            raise IndexError(f"Stack argument out of range: {n}")
        return self.slices[n - 1]

    def get_processor(self, n: int) -> Plane:
        """getProcessor, ImageStack.java:307-335 — as a `Plane`, and it carries two fields.

        ij1 builds a real processor and hands it the slice's own array, so a write through
        the processor lands in the stack; `Plane` holds the same array for the same reason.
        Two of the four things `getProcessor` then transfers are here:

            ip = new ByteProcessor(width, height, null, cm);          // :316-325
            ...
            if (min!=Double.MAX_VALUE && !(ip instanceof ColorProcessor))
                ip.setMinAndMax(min, max);                            // :329-330

        * **`cm`** — #88 left it out on the grounds that nothing on that path read it;
          `RGBStackMerge.mergeStacks` reads it, through `isInvertedLut()` on slice 1
          (`:374-376`), so it is here now. A `ColorProcessor` is given `null` rather than
          `cm` (`:323`), which is why the RGB case passes no palette.
        * **the display range**, guarded on `min != Double.MAX_VALUE` — so a stack from
          `create` at 16 or 32 bits passes nothing and the processor scans, while an 8-bit
          one passes the 0/255 `update` copied off a field initialiser. And a
          `ColorProcessor` is excluded again, for the reason `color_processor`'s docstring
          gives: an RGB range is not a window.

        `cTable` (`:331-332`) and `setSliceNumber` (`:333`) are the other two, and nothing
        here reads either.
        """
        pixels = self.get_pixels(n)
        is_color = self.image_type == COLOR_RGB
        palette = None if is_color else self.palette                  # :316-325
        if self.dmin != DOUBLE_MAX and not is_color:                  # :329-330
            return Plane(pixels, self.image_type, dmin=self.dmin, dmax=self.dmax,
                         palette=palette)
        return Plane(pixels, self.image_type, palette=palette)

    def get_voxel(self, x: int, y: int, z: int) -> float:
        """getVoxel, ImageStack.java:406-425 — a `double`, and it raises out of bounds.

        The 8-, 16- and 24-bit arms mask with `&0xff`/`&0xffff`/`&0xffffffff`, so an ij1
        stack's voxels are **unsigned** even though its arrays are signed. PyFiji stores
        them unsigned already, which is why there is no masking here.
        """
        if not (0 <= x < self.width and 0 <= y < self.height and 0 <= z < self.size()):
            raise IndexError()                              # :424
        return float(self.slices[z][y, x])

    def get_voxels(self, x0: int, y0: int, z0: int, w: int, h: int, d: int,
                   voxels: np.ndarray | None = None,
                   channel: int | None = None) -> np.ndarray:
        """getVoxels, ImageStack.java:459-524 — **both overloads, and it refills its argument**.

        `channel is None` is the seven-argument method at `:459`; an integer is the
        eight-argument one at `:502`, whose first line delegates straight back to the
        seven when `bitDepth!=24`. So the channel is read on an RGB stack and nowhere
        else, and the pair is one method here because ij1's pair is one method after its
        first line.

        Three things a reading gets wrong, and every one of them is in the reference's
        `voxels` group:

        * **The array comes back refilled, not replaced.** `:461-462` allocates only when
          the argument is null or the wrong length, so a caller that keeps a view onto it
          keeps a live view. `GaussianBlur3D.blurZ` is built on exactly that — it wraps the
          first call's array in one `FloatProcessor` and never rebuilds it — so a
          transcription that returned a fresh array each call would leave every row but
          the first unblurred. Measured: `same` is `true` at the matching length and
          `false` one element off.
        * **`inBounds` is decided for the whole slab** (`:460`), not per voxel, so a slab
          that leaves the stack anywhere takes the `getVoxel` arm *everywhere* — and
          `getVoxel:424` throws. A partly out-of-range slab therefore raises rather than
          padding, which is the opposite of `setVoxels`' silence.
        * **On a 24-bit stack the seven-argument form packs the whole pixel into a float**
          (`:485-488`): `ints[i]&0xffffffff` is still a signed `int`, so `0xFF0A14C8`
          arrives as `-1.6247608E7`. The eight-argument form with a channel shifts out one
          byte instead (`:514-519`), and a channel outside 0..2 falls past the `switch` and
          keeps the packed value.
        """
        in_bounds = (x0 >= 0 and x0 + w <= self.width                  # :460 / :505
                     and y0 >= 0 and y0 + h <= self.height
                     and z0 >= 0 and z0 + d <= self.size())
        size = w * h * d
        if voxels is None or voxels.size != size:                     # :461-462 / :506-507
            voxels = np.zeros(size, dtype=np.float32)
        if not in_bounds:                                             # :493-496 / :513
            i = 0
            for z in range(z0, z0 + d):
                for y in range(y0, y0 + h):
                    for x in range(x0, x0 + w):
                        # The fill up to the first out-of-range coordinate is ij1's too:
                        # `getVoxel` raises on that one and leaves the rest as it was.
                        voxels[i] = self.get_voxel(x, y, z)
                        i += 1
            return voxels
        block = np.stack([self.slices[z][y0:y0 + h, x0:x0 + w]
                          for z in range(z0, z0 + d)])
        if self.bit_depth == 24:
            if channel in (0, 1, 2):                                  # :514-519
                block = (block >> (16 - 8 * channel)) & 255
            else:                                                     # :485-488
                block = block.view(np.int32)
        voxels[:] = block.reshape(size).astype(np.float32)
        return voxels

    # ---------------------------------------------------------------- mutation

    def set_pixels(self, pixels, n: int) -> None:
        """`setPixels(Object, int)`, ImageStack.java:220-227 — **and it can type the stack**.

            /** Assigns a pixel array to the specified slice, where 1<=n<=nslices. */
            public void setPixels(Object pixels, int n) {
                if (n<1 || n>nSlices)
                    throw new IllegalArgumentException(outOfRange+n);
                stack[n-1] = pixels;
                if (this.bitDepth==0)
                    setBitDepth(pixels);
            }

        The counterpart of `get_pixels`, and the one writer that puts a **whole array** into
        a slot rather than computing into the one already there. `set_voxel` and `set_rows`
        write through the slice; this one replaces it, which is what makes an untyped stack
        (`image_type is None`, ij1's `bitDepth==0`) legal to construct and then fill — the
        three-argument `new ImageStack(w, h, size)` at `:36-42` allocates `size` **null**
        slots and names no depth, and nothing but this decides one.

        **`:225-226` is a one-shot and PyFiji's is the same one-shot spelled over the image
        type.** ij1's private `setBitDepth(Object)` (`:76-87`) is a four-way `instanceof` over
        the array class, so it cannot tell an indexed 8-bit stack from a grey one;
        `image_plus.type_for_dtype` loses the same pair in the same direction and says so in
        its own docstring. A stack that already has a type keeps it, so a caller that hands
        `float[]` to a `GRAY8` stack is left with the contradiction rather than silently
        re-typed — which is ij1's behaviour too, `bitDepth` being written only from 0.

        `ij.plugin.StackReverser.flipStack:33` is the one caller in this tree
        ([#391](https://github.com/aseeber/PyFiji/issues/391)), and it fills every slot of an
        `n`-slot stack exactly once, so no reader of `stack2` ever meets a `None`.
        """
        if n < 1 or n > self.size():                            # :222-223
            raise IndexError(f"Stack argument out of range: {n}")
        self.slices[n - 1] = pixels                             # :224
        if self.image_type is None:                             # :225
            self.image_type = image_plus.type_for_dtype(        # :226, `setBitDepth`
                np.asarray(pixels).dtype)

    def set_voxel(self, x: int, y: int, z: int, value: float) -> None:
        """setVoxel, ImageStack.java:427-457 — coerced by `coerce`, silent out of bounds.

        **The bounds test is a guard and not a raise**, unlike `getVoxel`'s: a write
        outside the stack is dropped. `filter3D` never makes one; `mergeStacks` does,
        through `setVoxels`' `inBounds` fallback.
        """
        if not (0 <= x < self.width and 0 <= y < self.height and 0 <= z < self.size()):
            return                                          # :428, no else clause
        bits = self.bit_depth
        if bits not in (8, 16, 24, 32):
            self.slices[z][y, x] = coerce(value, bits)
            return
        # One scalar through `coerce`'s four rules in plain Python: numpy's per-call overhead
        # (`asarray`, `where`, `errstate`, `nan_to_num`, `clip`) was 88% of `test_duplicator`.
        # Bit-for-bit what `coerce` gives; `tests/test_image_stack_coerce.py` pins the pair.
        v = float(value)
        if bits == 32:                                      # :447-449, `(float)value`
            self.slices[z][y, x] = np.float32(v)
        elif bits == 24:                                    # :451-453, `(int)value`
            if math.isnan(v):
                iv = 0
            elif v >= 2147483647.0:
                iv = 2147483647
            elif v <= -2147483648.0:
                iv = -2147483648
            else:
                iv = int(v)
            self.slices[z][y, x] = iv & 0xFFFFFFFF
        else:                                               # :430-434 / :441-445
            ceiling = 255.0 if bits == 8 else 65535.0
            if math.isnan(v):
                iv = 0
            else:
                if v > ceiling:
                    v = ceiling
                elif v < 0.0:
                    v = 0.0
                iv = int(v + 0.5)
            self.slices[z][y, x] = iv

    def set_voxels(self, x0: int, y0: int, z0: int, w: int, h: int, d: int,
                   voxels, channel: int | None = None) -> None:
        """setVoxels, ImageStack.java:527-610 — **and the arithmetic is not `setVoxel`'s**.

        `channel is None` is the seven-argument method at `:527`; an integer is the
        eight-argument one at `:583`, which delegates back for everything but 24-bit.
        The pairing is `get_voxels`', and so is the `inBounds` decision at `:528`/`:588`.

        **The clamp and the rounding happen in `float`, where `setVoxel`'s happen in
        `double`.** `:540-546` is

            value = voxels[i++];              // a float
            if (value>255f) value = 255f; else if (value<0f) value = 0f;
            bytes[y*width+x] = (byte)(value+0.5f);

        so the addition is a float32 addition and the cast a narrowing one. `coerce` above
        is the double spelling and is deliberately *not* reused: the two agree on every
        value a blur can produce and this method is not only called by a blur, so the
        arithmetic is written where ij1 writes it. The 32-bit arm (`:559-564`) has **no
        clamp at all** and the plain 24-bit arm (`:566-571`) is a bare `(int)value`.

        **The 24-bit channel arm reads `stack[z]` outside the bounds test** (`:593`), so an
        out-of-range `z` raises there before a single voxel is considered — while the
        plain arm's out-of-bounds fallback is `setVoxel`, whose guard has no `else` and
        therefore *drops* the write. One method, two answers to the same mistake, and both
        are in the reference: `rgb` raises where every other specimen comes back
        untouched.

        (ij1's `if (voxels==null || voxels.length!=w*h*d) ;` at `:529-530` and `:589-590`
        is an empty statement — a length check whose body somebody deleted. Nothing to
        transcribe, and numpy's own reshape raises where ij1 would have run off the end.)
        """
        from pyfiji.ij1 import float_processor

        values = np.asarray(voxels, dtype=np.float32).reshape(-1)
        bits = self.bit_depth
        in_bounds = (x0 >= 0 and x0 + w <= self.width                  # :528 / :588
                     and y0 >= 0 and y0 + h <= self.height
                     and z0 >= 0 and z0 + d <= self.size())
        rgb_channel = bits == 24 and channel is not None

        if not in_bounds:
            i = 0
            for z in range(z0, z0 + d):
                if rgb_channel and not 0 <= z < self.size():
                    raise IndexError(z)                                # :593, `stack[z]`
                for y in range(y0, y0 + h):
                    for x in range(x0, x0 + w):
                        if rgb_channel:
                            # `:596` reads the old pixel through `getVoxel`, which raises.
                            old = int(self.get_voxel(x, y, z))
                            self.set_voxel(x, y, z, _merge_channel(
                                old, float_processor.java_int(values[i]), channel))
                        else:
                            self.set_voxel(x, y, z, float(values[i]))  # :575-576
                        i += 1
            return

        block = values.reshape(d, h, w)
        # The conversion is elementwise, so it runs once over the whole `(d, h, w)` block
        # and the loop below only lands each plane.
        if rgb_channel:                                                # :597-604
            colours = (float_processor.java_int(block) & 0xFF).astype(np.uint32)
            shift = 16 - 8 * channel if channel in (0, 1, 2) else 0
            mask = np.uint32(0xFFFFFFFF ^ (255 << shift))
        elif bits == 24:                                               # :566-571
            converted = (float_processor.java_int(block)
                         & 0xFFFFFFFF).astype(np.uint32)
        elif bits != 32:                                               # :537-557
            ceiling = np.float32(255.0 if bits == 8 else 65535.0)
            clamped = np.where(block > ceiling, ceiling,
                               np.where(block < np.float32(0.0),
                                        np.float32(0.0), block))
            rounded = float_processor.java_int(clamped + np.float32(0.5))
            converted = rounded.astype(DTYPE[bits])
        for zi, z in enumerate(range(z0, z0 + d)):
            target = self.slices[z][y0:y0 + h, x0:x0 + w]
            if rgb_channel:
                if channel in (0, 1, 2):
                    target[...] = (target & mask) | (colours[zi] << shift)
                # A channel outside 0..2 falls past the `switch` and rewrites the pixel
                # it just read, which is a write of the same value.
            elif bits == 32:                                           # :559-564
                target[...] = block[zi]
            else:
                target[...] = converted[zi]

    def set_rows(self, z: int, y0: int, y1: int, values) -> None:
        """Rows `[y0, y1)` of one slice through `coerce`, which is `setVoxel` over a band.

        Not an ij1 method: ij1's threads write voxel by voxel and PyFiji's `filter3D`
        computes a row band at a time, so this is where the band lands. The coercion is
        the same function `set_voxel` calls, so the two cannot round differently — which
        is the whole reason this exists rather than `filter3D` writing into `slices`.
        """
        self.slices[z][y0:y1, :] = coerce(values, self.bit_depth)

    def get_slice_label(self, n: int) -> str | None:
        """`getSliceLabel(n)`, ImageStack.java:262-267 — one-based, and it **returns `null`**.

            public String getSliceLabel(int n) {
                if (n<1 || n>nSlices)
                    return null;
                else
                    return label[n-1];
            }

        ij1's array is allocated at the stack's `INITIAL_SIZE` and grown, so an unlabelled
        slice reads back `null` rather than being out of range. `Concatenator.concat` is the
        one caller here (`:213`).

        **THIS RAISED UNTIL [#388](https://github.com/aseeber/PyFiji/issues/388), AND THE
        DOCSTRING QUOTED A `throw` THE PINNED TREE DOES NOT HAVE.** The old body was
        `raise IndexError` over a quoted `throw new IllegalArgumentException(outOfRange+n)`,
        and `tests/test_concatenator.py` pinned it as *"`:254` guards where `:264` throws"* —
        one bounds check spelled two ways in one file, with **both spellings on the wrong
        method**. Three methods here really do throw `outOfRange`:
        `addSlice(String, ImageProcessor, int)` at `:148-149`, `deleteSlice` at `:164-165`
        and **`setSliceLabel` at `:297-299`** — the setter, which PyFiji answers silently.
        This one does not, and never did in 1.54p: the `null` is what its javadoc at
        `:257-261` promises (*"or 'n' is out of range"*) and it is what `getShortSliceLabel`
        at `:282-283` is written against, that method's whole null test being this method's
        out-of-range answer. So the raise made `get_short_slice_label` below unwritable
        without a second bounds check, which is how it was found; `set_slice_label` is the
        other half of the inversion and is still standing, with the reason in its own
        docstring.
        """
        if n < 1 or n > self.size():                            # :263-264
            return None
        return self.labels[n - 1]                               # :266

    def get_short_slice_label(self, n: int, max_chars: int = 60) -> str | None:
        """`getShortSliceLabel(n, max)`, ImageStack.java:281-294 — **the same rule twice**.

        `ImagePlus.short_slice_label` is the other door on it: ADR 0007 keeps the canonical
        label store on the image, so that one reads `slice_labels` and this one reads the
        adapter's own list, and both then apply `image_plus.shorten_slice_label`. One rule,
        two stores — which is what `stack_of`/`set_stack` already are for the labels
        themselves, and why the shortening is a module function rather than a method copied
        into both.

        ij1 has the pair for the same reason and spells it the other way round: its
        `ImagePlus` has no such method at all and every caller reaches
        `getStack().getShortSliceLabel(n)`. `ij.plugin.StackEditor.convertStackToImages`
        (`StackEditor.java:266`) is the caller that made this door necessary here, because it
        holds a `Stack` and not an `ImagePlus` at the line that asks.

        **The bounds are `getSliceLabel`'s own and there is no second test here**: `:282` is
        `String shortLabel = getSliceLabel(n); if (shortLabel==null) return null;`, so an
        out-of-range `n` and an unlabelled slice take the same exit. That only works because
        the getter answers `null` rather than throwing — see `get_slice_label`, which is
        where #388 corrected it.
        """
        return image_plus.shorten_slice_label(self.get_slice_label(n), max_chars)  # :282-293

    def set_slice_label(self, label: str | None, n: int) -> None:
        """`setSliceLabel(String, int)`, ImageStack.java:296-300 — **and ij1 throws here**.

            /** Sets the label of the specified slice, where 1<=n<=nslices. */
            public void setSliceLabel(String label, int n) {
                if (n<1 || n>nSlices)
                    throw new IllegalArgumentException(outOfRange+n);
                this.label[n-1] = label;
            }

        **A DECLARED DIVERGENCE, FOUND BY [#388](https://github.com/aseeber/PyFiji/issues/388)
        AND LEFT STANDING.** This body is silent where ij1's raises, and the docstring it
        replaces had the pair the other way round entirely: it quoted
        `if (n>=1 && n<=nSlices) label[n-1] = sliceLabel;` against `ImageStack.java:253-256`,
        which is `getSliceLabels()`'s body's neighbourhood and not this method at all, and
        said the *getter* was the one that throws. Both halves were inverted —
        `getSliceLabel` returns `null` out of range (`:262-267`, corrected above) and this one
        throws.

        Not corrected here because the behaviour has three pinned readers and none of them is
        this ticket's: `tests/test_simple_commands.py:301-302` writes past the end of a
        one-slice image and requires silence, `tests/test_new_image.py:1011-1012` does the
        same, and `ImagePlus.set_slice_label` is a second door on the same store with the same
        body. `ij.plugin.SimpleCommands`' `Remove Slice Labels` is the row whose evidence
        would have to move with it, and it is on its own class's ticket. Every caller in the
        tree writes in range, so nothing observes the difference today — which is exactly why
        it survived, and why it is written down here rather than left to be rediscovered.
        """
        if 1 <= n <= self.size():                               # NOT :297-299 — see above
            self.labels[n - 1] = label

    # ------------------------------------------------- the four label predicates
    #
    # `ImageStack.java:359-377`, and **all four are decided by slice 1's label** rather
    # than by anything about the pixels:
    #
    #     isRGB()   -> nSlices==3 && byte[] && "Red".equals(getSliceLabel(1))
    #     isHSB()   -> nSlices==3 && bitDepth==8  && "Hue".equals(getSliceLabel(1))
    #     isHSB32() -> nSlices==3 && bitDepth==32 && "Hue".equals(getSliceLabel(1))
    #     isLab()   -> nSlices==3 && "L*".equals(getSliceLabel(1))
    #
    # Which is why `ImageConverter.convertToRGBStack` writes the labels `"Red"`,
    # `"Green"`, `"Blue"` (`:226-228`) and `getHSBStack` writes `"Hue"`,
    # `"Saturation"`, `"Brightness"` (`:486-488`): a three-slice stack is *told apart
    # from any other three-slice stack by a string*, and a converter that produced the
    # right pixels under no label would make `Converter.run`'s first four stack branches
    # (`Converter.java:60-71`) unreachable for the image it had just built.
    #
    # `Converter.convert` reads all four before its own type dispatch, so they are here
    # as of [#365](https://github.com/aseeber/PyFiji/issues/365); until then nothing in
    # the tree asked a stack what kind of three slices it held. `isLab` has **no bit
    # depth in it** where the two HSB predicates do, so a 3-slice 8-bit stack labelled
    # `L*` answers true — ij1's asymmetry, transcribed rather than regularised.

    def is_rgb(self) -> bool:
        """isRGB, ImageStack.java:360-362 — 3 slices, `byte[]`, slice 1 labelled `Red`.

        The array test is `stack[0] instanceof byte[]`, which is the **slice** and not
        the field: an 8-bit stack answers on its dtype here, where `isHSB` below asks
        `bitDepth` for the same thing. `COLOR_256` shares the dtype, so an indexed
        3-slice stack labelled `Red` answers true in ij1 too.
        """
        return (self.size() == 3 and self.image_type in (GRAY8, COLOR_256)
                and self.get_slice_label(1) == "Red")

    def is_hsb(self) -> bool:
        """isHSB, ImageStack.java:365-367 — 3 slices, `bitDepth==8`, slice 1 `Hue`."""
        return (self.size() == 3 and self.bit_depth == 8
                and self.get_slice_label(1) == "Hue")

    def is_hsb32(self) -> bool:
        """isHSB32, ImageStack.java:370-372 — 3 slices, `bitDepth==32`, slice 1 `Hue`."""
        return (self.size() == 3 and self.bit_depth == 32
                and self.get_slice_label(1) == "Hue")

    def is_lab(self) -> bool:
        """isLab, ImageStack.java:375-377 — 3 slices and slice 1 labelled `L*`.

        **No bit-depth test**, unlike the two above. `ColorSpaceConverter.RGBToLab`
        builds a 32-bit stack, so the depth would be redundant on every stack ij1 makes
        — but the predicate is what `Converter.convert` dispatches on, and it will
        answer true for an 8-bit one somebody labelled by hand.
        """
        return self.size() == 3 and self.get_slice_label(1) == "L*"

    def is_virtual(self) -> bool:
        """isVirtual, ImageStack.java:381-383 — `return false`, and it is **overridden**.

        `VirtualStack` is the subclass that answers true, and this module's docstring
        already names *"no virtual-stack door"* among what is not here. So this is ij1's
        own base-class answer rather than a stand-in: every `Stack` in PyFiji is
        resident, and `Converter.convert:57` reads it into `wasVirtual` for the
        `setTitle` at `:93`. That line is therefore unreachable here for the same reason
        it is unreachable in ij1 for any resident stack — recorded rather than dropped,
        because a `FolderOpener` *Use virtual stack* checkbox (`image_plus.py:376`,
        milestone 2's) is what would make it live.
        """
        return False

    def add_slice(self, pixels: np.ndarray, label: str | None = None) -> None:
        """`addSlice(String, Object)`, ImageStack.java:143-... — the **pixels** overload.

        No conversion: the array goes in as it is. `ChannelSplitter.splitRGB` uses this
        one (`addSlice(null, r)` with a `byte[]`), and so does the processor overload
        below, on its last line.

        The dtype check is PyFiji's, not ij1's: ij1 would take the array and let
        `getBitDepth` disagree with the caller later, which is a class of bug a port can
        simply not have.
        """
        pixels = np.asarray(pixels)
        if self.image_type is None:
            raise ValueError("addSlice(Object) on a stack with no bit depth — ij1 stores "
                             "the array and derives getBitDepth() from it, which this "
                             "does not; use add_slice_processor")
        want = DTYPE[self.bit_depth]
        if pixels.dtype != want or pixels.shape != (self.height, self.width):
            raise ValueError(
                f"slice must be {self.height}x{self.width} {np.dtype(want).name}, "
                f"got {pixels.shape} {pixels.dtype}")
        self.slices.append(pixels)
        self.labels.append(label)

    def add_slice_processor(self, plane: Plane, label: str | None = None) -> None:
        """`addSlice(String, ImageProcessor)`, ImageStack.java:104-120 — a different rule.

        Three things happen before the pixels land, and the first is the one a reading
        misses:

            public void addSlice(String sliceLabel, ImageProcessor ip) {
                ip = convertType(ip);                                    // :105
                if (ip.getWidth()!=this.width || ...) { ... }            // :106-113
                if (nSlices==0) { cm = ...; min = ip.getMin(); max = ip.getMax(); }
                addSlice(sliceLabel, ip.getPixels());                    // :120
            }

        **`convertType` rescales a slice of the wrong bit depth into the stack's**
        (`:129-141`), and it scales — `convertToByte(true)`, `convertToShort(true)`. So
        the **first** slice added decides the stack's type and every later slice is
        converted to it, silently. That is what makes `RGBStackMerge.mergeChannels` of an
        8-bit and a 16-bit image produce an **8-bit** two-channel stack whose second
        channel has been squeezed through its own display range: measured, a 16-bit 1000
        against a 0..65535 range arrives as **4**. Swapping the two arguments swaps which
        channel is destroyed, and the row's own dialog refuses the pair outright
        (`RGBStackMerge.java:153-156`) while the static accepts it.

        **`min`/`max` come off the first slice only** (`:115-119`), and #90's mutation pass
        is what settled where that reaches: **nowhere it drives**. A mutant letting every
        slice overwrite the pair left all 109 reference rows agreeing, because a merged
        image's display range is read off its **channel-1 LUT** (`set_channel_lut` at
        `RGBStackMerge.java:338`, then `ImagePlus.display_range`) and not off the stack.
        Transcribed as the line ij1 has, with the reach named rather than asserted —
        `CONTEXT.md`'s thirty-ninth caution.

        The `cm` copy on that same line does have a reader (`get_processor`), and the
        width/height mismatch arm at `:106-113` is transcribed because `mergeStacks`'
        `w`/`h` come from red alone and nothing checks the others.
        """
        plane = self._convert_type(plane)                       # :105
        if plane.width != self.width or plane.height != self.height:    # :106-113
            if self.width == 0 and self.height == 0:            # :107-108, `init`
                self.width, self.height = plane.width, plane.height
            else:
                # `ip.createProcessor(w,h)` then `insert(ip, 0, 0)` — a zero-filled plane
                # of the stack's size with the slice pasted at the origin, so a smaller
                # slice is padded and a larger one is cropped.
                plane = image_processor.insert(
                    plane.create_processor(self.width, self.height), plane, 0, 0)
        if not self.slices:                                     # :115-119
            self.palette = plane.palette                        # :116, `cm`
            self.dmin, self.dmax = plane.range()
        self.add_slice(plane.pixels, label)                     # :120

    def insert_slice_processor(self, plane: Plane, label: str | None, n: int) -> None:
        """`addSlice(String, ImageProcessor, int)`, ImageStack.java:147-160 — **append,
        then rotate**.

            if (n<0 || n>nSlices)
                throw new IllegalArgumentException(outOfRange+n);
            addSlice(sliceLabel, ip);                      // :150
            Object tempSlice = stack[nSlices-1];           // :151
            String tempLabel = label[nSlices-1];
            int first = n>0?n:1;                           // :153
            for (int i=nSlices-1; i>=first; i--) {         // :154-157
                stack[i] = stack[i-1];
                label[i] = label[i-1];
            }
            stack[n] = tempSlice;                          // :158-159
            label[n] = tempLabel;

        **`n` is a zero-based array index and every other index in this class is
        one-based**, which is the whole of what a reader has to get right. ij1's own
        javadoc says *"Adds the image in 'ip' to the end of the stack"* and then inserts it
        at `stack[n]`, so the new slice becomes **slice `n+1`** — and the caller that makes
        this legible is `StackEditor.addSlice`, which passes `imp.getCurrentSlice()` and
        then calls `imp.setSlice(n+1)` to land on what it just made (`StackEditor.java:44-46`).
        Passing the one-based slice number therefore inserts *after* that slice, and passing
        `n-1` under `IJ.altKeyDown()` (`:43`) inserts in front of it. That is the Alt-click
        behaviour, spelled entirely by an off-by-one.

        **`n==0` and `n==1` insert in the same place and the `first` local is why**
        (`:153`). The rotation runs down to index `first`, so `n=0` shifts everything from
        index 1 up and then writes index 0, and `n=1` shifts from index 1 up and writes
        index 1 — the `n>0?n:1` exists only so that the loop's lower bound is never 0, and
        a slice inserted at `n=0` still lands ahead of the old slice 1 because `stack[0]` is
        written after the shift.

        A separate name rather than a third default argument on `add_slice_processor`,
        because the two differ in more than an index: this one **raises** on a bad `n` where
        the two-argument form has no `n` to check, and the check is `n>nSlices` against the
        size *before* the append.

        Python's `list.insert` would be four lines shorter and is not what is written here:
        ij1 appends first, so `convertType`, the width/height padding and the `nSlices==0`
        colour-model capture at `:115-119` all run against the incoming processor before
        anything moves, and an insert that bypassed `addSlice` would skip all three.
        """
        if n < 0 or n > self.size():                            # :148-149
            raise IndexError(f"Stack argument out of range: {n}")
        self.add_slice_processor(plane, label)                  # :150
        pixels = self.slices.pop()                              # :151, and :154-157's shift
        moved = self.labels.pop()                               # :152
        self.slices.insert(n, pixels)                           # :158
        self.labels.insert(n, moved)                            # :159

    def _convert_type(self, plane: Plane) -> Plane:
        """convertType, ImageStack.java:129-141 — the private the overload above opens with.

            int newBitDepth = ip.getBitDepth();
            if (this.bitDepth==0) this.bitDepth = newBitDepth;
            if (this.bitDepth!=newBitDepth) switch (this.bitDepth) { ... }

        The `bitDepth==0` assignment is why an `ImageStack(w, h)` has no type until its
        first slice, and the `switch` has no `default:` — but its four cases are the only
        four `getBitDepth()` can return, so the silence is unreachable rather than a gap.
        """
        new_depth = plane.bit_depth
        if self.image_type is None:                             # :131-132
            self.image_type = plane.image_type
            return plane
        if self.bit_depth == new_depth:                         # :133
            return plane
        if self.bit_depth == 8:                                 # :135
            return image_processor.convert_to_byte(plane, True)
        if self.bit_depth == 16:                                # :136
            return image_processor.convert_to_short(plane, True)
        if self.bit_depth == 24:                                # :137
            return image_processor.convert_to_rgb(plane)
        return image_processor.convert_to_float(plane)           # :138

    def delete_slice(self, n: int) -> None:
        """`deleteSlice(n)`, ImageStack.java:169-... — **one-based**, and it raises.

        The method `splitRGB` and `mergeStacks` call `size()` times with `n = 1` when
        `keepSource` is false, which is how `Filters3D.filter` empties an RGB stack it
        was handed.
        """
        if n < 1 or n > self.size():
            raise IndexError(f"Stack argument out of range: {n}")
        del self.slices[n - 1]
        del self.labels[n - 1]

    def delete_last_slice(self) -> None:
        """`deleteLastSlice()`, ImageStack.java:187-... — and it is **silent when empty**.

        `if (nSlices>0) deleteSlice(nSlices)`, so unlike `delete_slice` this one has no way to
        raise. `trim` below is the only caller here, and the guard is what lets it delete more
        slices than the stack has.
        """
        if self.size() > 0:
            self.delete_slice(self.size())

    def trim(self) -> None:
        """`trim()`, ImageStack.java:386-392 — *"frees memory by deleting a few slices"*.

            int n = (int)Math.round(Math.log(nSlices)+1.0);
            for (int i=0; i<n; i++) {
                deleteLastSlice();
                System.gc();
            }

        **A natural log**, which is the whole finding: 1000 slices lose **8** and not 3, 40
        lose 5, and a one-slice stack loses its only slice. Measured over twelve counts in
        `docs/wayfinder/new-image-oom.tsv`'s `trim` group, because a reader who assumes
        `log10` gets a plausible answer for every count and the wrong one for all of them.

        It can empty a stack outright — `1 -> 0` and `2 -> 0` are both in that table — which
        matters to its one caller: `NewImage.createStack` catches `OutOfMemoryError`, calls
        this, and then does `if (stack.size()>1) imp.setStack(null, stack)` (`:121-122`), so a
        stack trimmed to one slice or none leaves the `ImagePlus` single-plane and the method
        still **returns true**. There is nothing to free here — Python has no `System.gc()`
        worth calling and no heap ceiling to free it under — so `trim` is a slice deletion and
        `new_image.py`'s docstring is where that divergence is declared.
        """
        # `Math.log` and not `strict_math.log`: this is a *count*, and one ulp of a logarithm
        # cannot move `Math.round` of it for any integer above zero. `log(0)` is `-inf` and
        # `round(-inf)` is `Long.MIN_VALUE`, whose `(int)` cast is 0 — so an empty stack
        # deletes nothing, which `java_round_to_int` gives without a special case.
        n = image_plus.java_round_to_int(math.log(self.size()) + 1.0
                                        if self.size() > 0 else float("-inf"))
        for _ in range(n):                                      # :387-391
            self.delete_last_slice()                            # :388

    def set_options(self, options: str | None) -> None:
        """`setOptions(String)`, ImageStack.java:718-721 — **three lines and one substring**.

            if (options==null) return;
            signedInt = options.contains("32-bit int");

        The only writer of `signedInt` in the class, and `NewImage.createStack` is the only
        caller in the tree: `if (type==RGB && signedInt) stack.setOptions("32-bit int")`
        (`:73-74`). Two things follow that the line does not say.

        **A single-plane signed-int image never reaches it**, because `createStack` runs only
        for `slices>1` — so `NewImage.createImage(t, w, h, 1, 24, RAMP|SIGNED_INT)` produces
        an `IntProcessor` on a stack whose `signedInt` is **false**, and the two-slice version
        of the same call produces one whose flag is true. Measured: the reference's `signedint`
        column is `false` on every `slices=1` row of the `signed` group and `true` above it.

        **The test is a bare `contains`**, so any options string with those nine characters
        anywhere sets the flag — the same shape as `measuring.md`'s warning about
        `FolderOpener`'s `contains("use")`, and harmless only because one call site passes one
        literal.
        """
        if options is None:                                     # :719
            return
        self.signed_int = "32-bit int" in options               # :720

    def update(self, plane: Plane) -> None:
        """update, ImageStack.java:204-211 — `min`/`max` copied off a processor.

        Called by `ImagePlus.getStack` (`ImagePlus.java:1796`), which is how a stack
        built by `create` gets `0`/`255` for 8- and 24-bit: those come from
        `ByteProcessor`'s and `ColorProcessor`'s field initialisers, not from a scan.
        """
        self.dmin, self.dmax = plane.range()


def create(width: int, height: int, depth: int, bit_depth: int) -> Stack:
    """create, ImageStack.java:652-659 — **two lines, and the first one is a whole class**.

        ImageStack stack = IJ.createImage("", width, height, depth, bitdepth).getStack();
        if (bitdepth==16 || bitdepth==32) { stack.min = Double.MAX_VALUE; stack.max = 0.0; }
        return stack;

    So this is `NewImage.createImage(…, FILL_BLACK)` (`IJ.java:2289-2290`) plus a display-range
    overwrite, and until [#93](https://github.com/aseeber/PyFiji/issues/93) it was **the same
    rule written twice**: #88 needed a black stack, `NewImage` was not built, and this function
    reproduced its *answer* — the zeros, the opaque first RGB slice, the two ranges — from the
    other end. Both spellings were right, which is exactly how two spellings of one rule come to
    disagree, so the duplicate is gone and `ij.IJ.create_image`'s four-argument door is what
    runs. The findings the old body carried are `new_image`'s to state now:

    * **Slice 1 is the only one filled.** `createStack` copies the first processor's pixels
      forward only under `FILL_WHITE` or `FILL_RAMP` (`NewImage.java:108-109`), and `FILL_BLACK`
      is neither — so a new RGB stack is `0xff000000` on slice 1 and **transparent** on every
      other one, where three of the four bit depths cannot show the difference because black is
      zero. Measured over 420 rows of `new-image-reference.tsv`'s `create` group.
    * **Two display numbers, two provenances.** `ImagePlus.getStack` calls `update(ip)`
      (`ImagePlus.java:1796`), which copies the processor's range — a field initialiser for byte
      and colour, a scan of zeros for short and float — and then the line below overwrites it
      with the sentinel pair for 16- and 32-bit only. So the 8- and 24-bit arms report a range
      nothing scanned and the other two report `Double.MAX_VALUE`/`0.0`.

    The import is inside the call because `new_image` imports this module for `stack_of`.
    """
    from pyfiji.ij1.ij import IJ

    stack = stack_of(IJ.create_image("", width, height, depth, bit_depth))   # :653
    if bit_depth in (16, 32):                               # :654
        stack.dmin, stack.dmax = DOUBLE_MAX, 0.0            # :655-656
    return stack                                            # :658


# ---------------------------------------------------------------------------
# ADR 0007's boundary. ij1's `ImagePlus` **holds** an `ImageStack`; PyFiji's holds a
# `PlaneSource`, so these two are the adapter. They live here rather than on `ImagePlus`
# because the thing they adapt to is `Stack`, and because `image_plus` cannot import this
# module — this one imports it.
# ---------------------------------------------------------------------------

def stack_of(imp) -> Stack:
    """`imp.getStack()`, ImagePlus.java:1769-1803 — **and it caches, which is the point**.

        if (stack==null) {
            s = createEmptyStack();
            ...
            s.addSlice(label, ip2);
            s.update(ip2);
            this.stack = s;                                      // :1783
            ip = ip2;
            oneSliceStack = true;                                // :1785
        } else
            s = stack;

    A first draft rebuilt the `Stack` on every call, which is the obvious thing for an
    adapter to do and is wrong here — because **`RGBStackMerge.mergeChannels(images,
    false)` deletes slice 1 of each source's stack once per plane**, and with a fresh
    `Stack` each time that destruction would land on a throwaway and be invisible. ij1
    caches, so the damage sticks to the image; measured, in the reference's `srcsizes`
    column: after a two-channel merge with `keep=false` both sources report
    `getStack().size() == 0`.

    Two of ij1's own consequences follow, and both are transcribed rather than tidied:

    * **The size getters then lie.** `getStackSize()` returns 1 when `oneSliceStack` or
      when `stack.size()<=0` (`:1238-1246`), and `getImageStackSize()` the same at
      `size()==0` (`:1249-1257`). So a three-slice source whose slices a merge has just
      eaten reports a stack size of **1** — measured, `stk8` goes 3 -> 1, and
      `ImagePlus.stack_size` is where that clamp lives.
    * **The pixels are shared, not copied.** The slices are views into the plane source,
      so a write through the `Stack` reaches the image — which is what ij1's
      `s.addSlice(label, ip2)` does with the processor's own array.

    The order is `getStackIndex`'s — channel fastest, then z, then t — which is what
    `ImagePlus.position_from_index` inverts.
    """
    cached = getattr(imp, "_stack", None)
    if cached is not None:
        return cached
    # `imp.n_channels * n_slices * n_frames`, not `stack_size()`: the two agree here
    # because the cache is absent, and the shape is what is meant.
    count = imp.n_channels * imp.n_slices * imp.n_frames
    planes = [imp.plane(*imp.position_from_index(n)) for n in range(1, count + 1)]
    # `s.addSlice(label, ip2)` (`:1781`) copies the processor's colour model onto the
    # stack and `s.update(ip2)` (`:1782`) its display range, so both ride across — which
    # is what makes `mergeStacks`' `isInvertedLut()` test see the image's own palette.
    # **The *processor's* range and not the image's**, because `addSlice`'s is
    # `min = ip.getMin()` (`ImageStack.java:117-118`). The two are one store here for every
    # image but a composite, where `getDisplayRangeMin()` reads `lut[c].min` and the processor
    # keeps its own — see `ImagePlus.processor`, and #94's seven `cmp8`/`cmpgs` rows where a
    # duplicate came back 0/0 instead of the ByteProcessor's 0/255.
    lo, hi = imp.processor().range()
    # `imp.color_model` is `None` only where something has assigned one — `Duplicator.crop`'s
    # GRAYSCALE arm is the first caller to (`Duplicator.java:322-323`). ij1 cannot see the
    # difference at this line, because `addSlice` reads `ip.getColorModel()` and *that*
    # materialises the grey ramp on demand (`ImageProcessor.java:159-166`, and
    # `duplicator_survey._palette` is where the two spellings meet).
    cm = imp.color_model
    stack = Stack(imp.width, imp.height, imp.image_type, planes, lo, hi,
                  None if cm is None else cm.palette)
    # `s.addSlice(label, ip2)` (`:1781`) — the label rides across too, and ADR 0007 keeps
    # the canonical copy on the image (`slice_labels`). One entry per plane so the two
    # stores cannot disagree on length; #91 is where a caller first reads one back.
    #
    # **Through `slice_label(n)` and not off `slice_labels` directly**, because ij1's
    # `stack==null` arm *invents* the label of the one-slice stack it builds — a `Slice_Label`
    # prop, or the title and `Info` joined by a newline (`:1776-1780`). Reading the raw store
    # skipped both, so a duplicate of a single image came back with no label at all where ij1
    # had one; #94's `labels` column is 80 cells of exactly that. `slice_label` holds the three
    # arms in their order, so this loop is one call per plane and no second copy of the rule.
    for i in range(len(planes)):
        stack.labels[i] = imp.slice_label(i + 1)
    imp._stack = stack                                          # :1783
    return stack


def image_of(title: str, stack: Stack):
    """`new ImagePlus(String, ImageStack)`, ImagePlus.java:126-136 — a `Stack` to an image.

    The volume is a z-stack of `stack.size()` planes, which is what that constructor
    produces: `nChannels = nFrames = 1` until a `setDimensions` re-cuts it. The stack's
    `min`/`max` ride across, because the constructor takes them off the stack (`:129-135`,
    into `setStack`) — and for a stack built by `addSlice(String, ImageProcessor)` those are
    the **first slice's**, copied by `add_slice_processor`.

    It lived in `rgb_stack_merge` as a private until #91, when `Concatenator` needed the
    same three lines: two modules needing one rule is when the borrowed home stops being
    cheaper. Here is where it belongs anyway — the other direction of `stack_of`.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    volume = stack.volume()
    imp = ImagePlus(title, volume.reshape(1, stack.size(), 1, stack.height, stack.width),
                    stack.image_type)
    if stack.dmin != DOUBLE_MAX or stack.dmax != 0.0:
        imp.set_display_range(stack.dmin, stack.dmax)
    # **And the stack's `cm`**, because the constructor's `ip = stack.getProcessor(1)` carries
    # it (`ImageStack.java:316-325`) and `getProcessor().getColorModel()` is the readable end.
    # `Concatenator.createHypervol` is what made this observable: it builds its stack with
    # `new ImageStack(w, h, cm)` off the **first** image's processor (`:165`), so a
    # concatenation of inverting-LUT planes keeps the inversion — measured, and the only
    # column an `inv8` source moves. A `ColorProcessor` is given `null` regardless (`:323`),
    # which `Stack.palette` already reflects.
    if stack.palette is not None:
        from pyfiji.ij1.lut import Lut
        imp.color_model = Lut(stack.palette)
    # The stack's labels ride across, because ij1's `ImagePlus` *is* holding that stack and
    # `getStack().getSliceLabel(n)` reads them straight back. ADR 0007 keeps the canonical
    # copy on the image, so this is where the two stores meet (#91).
    if any(label is not None for label in stack.labels):
        imp.slice_labels = list(stack.labels)
    # **`stack!=null` from the constructor, whatever the size** (`:129-135`), which is what
    # `hasImageStack()` answers and what stops `getStack()` inventing a label for it. PyFiji
    # seeds that flag from `stack_size() > 1`, a proxy that is wrong for exactly this door: a
    # **one-slice** `ImageStack` handed to the constructor is still a stack, so the image has
    # no `Info`-derived label and never will. #94 found it from the other side — `stack_of`
    # started deriving labels the way `:1776-1780` does, and `Concatenator`'s reference said a
    # one-plane source with an `Info` carries **no** label, because ij1 never took that arm.
    imp.set_has_stack()
    return imp


def verify_dimensions(n_channels: int, n_slices: int, n_frames: int, stack_size: int):
    """`ImagePlus.verifyDimensions`, ImagePlus.java:1351-1364 — the repair, as a function.

        int stackSize = getImageStackSize();
        if (nSlices==1) {
            if (nChannels>1 && nFrames==1) nChannels = stackSize;
            else if (nFrames>1 && nChannels==1) nFrames = stackSize;
        }
        if (nChannels*nSlices*nFrames!=stackSize) {
            nSlices = stackSize; nChannels = 1; nFrames = 1;
        }

    Returns the repaired `(nC, nZ, nT)`. **ij1 calls this from every dimension getter** —
    `getNChannels`, `getNSlices`, `getNFrames` and `getDimensions` all open with it
    (`:1281`, `:1291`, `:1301`, `:1340`) — so in ij1 the fields are allowed to contradict
    the stack and are quietly corrected on the way out. ADR 0007 has no such fields:
    `ImagePlus.dimensions` is the plane source's own shape, and its docstring says *"there
    is nothing to repair here"*, which is true of every caller it has.

    **It stopped being true of every caller with
    [#388](https://github.com/aseeber/PyFiji/issues/388).** `ij.plugin.StackEditor` adds and
    deletes slices from a resident stack and then hands it back through
    `setStack(null, stack)` — a call that changes the stack size and sets **no** dimensions
    — so the only thing that makes a 17-slice image a 18-slice image is this repair firing
    on the next `getNSlices()`. `Add Slice`'s recorded cell is `img.dims=1,17,1 > 1,18,1`
    (`docs/wayfinder/command-effects.tsv:177`) and there is no `setDimensions` anywhere on
    the route; the repair is the whole of where the 18 comes from.

    So it lives here, next to the adapter that needs it, rather than on `ImagePlus`: the
    getters there stay derived-by-construction and this is the one door that can hand them a
    count they did not choose. **The first arm is not dead** — a composite whose slices are
    all channels (`nZ==1`, `nC>1`, `nT==1`) keeps being a channel stack when a channel is
    added or removed, which is `deleteHyperstackChannelSliceOrFrame`'s `delete=channel` arm;
    without it a five-channel image losing a channel would come back as a four-slice z-stack.
    """
    if n_slices == 1:                                           # :1353
        if n_channels > 1 and n_frames == 1:                    # :1354-1355
            n_channels = stack_size
        elif n_frames > 1 and n_channels == 1:                  # :1356-1357
            n_frames = stack_size
    if n_channels * n_slices * n_frames != stack_size:          # :1359
        n_slices, n_channels, n_frames = stack_size, 1, 1       # :1360-1362
    return n_channels, n_slices, n_frames


def set_stack(imp, stack: Stack) -> None:
    """`imp.setStack(stack)` with a `Stack` on the other side of the adapter.

    The dimensions are the image's own, reshaped from the flat slice list — so a filtered
    hyperstack keeps its channel/slice/frame split, which is what `setStack` does by
    keeping `nChannels` and friends. **Unless the stack has changed size**, in which case
    they are ij1's repaired ones: see `verify_dimensions` above, which is where a stack
    that gained or lost a slice gets its new `img.dims`.

    **The cache is cleared by `ImagePlus.set_stack`**, not here, because that is where ij1
    assigns the field (`ImagePlus.java:838`). A first draft cleared it in both places and
    #90's mutation pass found the redundancy: a mutant removing the line here changed
    nothing, which is exactly what a second copy of one rule looks like.
    """
    volume = stack.volume()
    fields = (imp.n_channels, imp.n_slices, imp.n_frames)
    nC, nZ, nT = verify_dimensions(*fields, stack.size())
    imp.set_stack(None, volume.reshape(nT, nZ, nC, stack.height, stack.width),
                  stack.image_type)
    # **The repair is eager here and lazy in ij1, and one caller can tell.** `setStack(String,
    # ImageStack)` sets no dimensions at all (`ImagePlus.java:824-891`), so ij1's three fields
    # keep the counts above until a getter repairs them — and `setCurrentSlice` reads those
    # fields rather than the getters. PyFiji cannot be lazy: the reshape needs the repaired
    # triple to exist before the planes do. So the interval ij1 has is handed to the image
    # instead, and `ImagePlus._stale_dimensions` is where the whole account is. **After**
    # `set_stack`, because that call reaches `set_position`, which is one of the four routes
    # that ends the interval.
    if (nC, nZ, nT) != fields:
        imp._stale_dimensions = fields
    # The other half of `stack_of`'s bridge (#91). All-null labels are left as **absent**
    # rather than stored as a list of `None`, because `ImagePlus.slice_labels` being None is
    # what `slice_label` and `short_slice_label` read as "this image has no labels" — a
    # list of nulls would be the same answer spelled a second way.
    imp.slice_labels = (list(stack.labels)
                        if any(label is not None for label in stack.labels) else None)


def set_stack_dimensions(imp, stack: Stack, channels: int, slices: int,
                         frames: int) -> None:
    """`imp.setStack(stack, channels, slices, frames)`, ImagePlus.java:893-902.

        if (newStack==null || channels*slices*frames!=newStack.getSize())
            throw new IllegalArgumentException("channels*slices*frames!=stackSize");
        compositeChanges = channels!=this.nChannels;        // :897
        this.nChannels = channels;
        this.nSlices = slices;
        this.nFrames = frames;
        setStack(null, newStack);                           // :901

    The four-argument overload, and it is `set_stack` above with the dimensions **given**
    rather than repaired: the three assignments at `:898-900` are what make
    `verifyDimensions` a no-op on the way back out, so nothing here calls it.

    `ij.plugin.StackEditor`'s two hyperstack arms are the callers
    (`StackEditor.java:139`, `:213`) and both of them need it for the same reason: they add
    or delete a whole **channel** or **frame** and the repair alone would flatten the result
    into a z-stack, because `verifyDimensions` has no way to know which axis grew.

    **`compositeChanges` is a field in ij1 and is split across two functions here.** It is
    written at `:897` and read by `setStack(String, ImageStack)` at `:855-860`, which is one
    call later:

        if (bitDepth1!=0 && bitDepth1!=getBitDepth()) compositeChanges = true;   // :854-855
        if (compositeChanges && (this instanceof CompositeImage)) {              // :856
            this.compositeImage = getStackSize()!=getNSlices();                  // :857
            ((CompositeImage)this).completeReset();                             // :858
            if (bitDepth1!=0 && bitDepth1!=getBitDepth())
                ((CompositeImage)this).resetDisplayRanges();                     // :860
        }
        compositeChanges = false;                                                // :862

    `ImagePlus.set_stack` transcribes the **bit-depth** half of that test — the only one its
    own caller can trigger — so the `channels!=this.nChannels` half is here, where the
    channel count is what changed. The consequence is the one that matters:
    `complete_reset` re-derives the per-channel LUT array at the **new** count, so a
    composite that gained a channel has a slot for it before anything writes one.
    `StackEditor.addHyperstackChannelSliceOrFrame:141-152` writes into exactly that slot,
    and without the rebuild `set_channel_lut` would refuse the new channel as out of range.
    `resetDisplayRanges` is **not** reached from here: `:860` re-tests the bit depth, which
    no caller of this function moves.

    **`:857` is a named absence and it is a conflation, not an omission.** ij1 has *two*
    booleans — the `compositeImage` field and `this instanceof CompositeImage` — and
    `isComposite()` is their conjunction (`ImagePlus.java:1264-1266`); `:857` writes the
    first and leaves the second alone, so an image whose stack stops being all-channels
    stops answering `isComposite()` while remaining a `CompositeImage` that
    `completeReset()` can still be called on. PyFiji has **one** flag,
    `ImagePlus.composite`, standing for the conjunction — so writing `:857` into it would
    turn off the class test as well, and the very next line of ij1 calls a
    `CompositeImage` method. Left unwritten rather than approximated: the flag it would
    clear is read by `ImagePlus.set_slice`, `color_model` and `display_range`, and no row
    PyFiji has reaches a `setStack(stack, c, z, t)` that makes the stack size and the slice
    count agree — `StackEditor`'s four arms all keep at least two axes non-degenerate.
    """
    if channels * slices * frames != stack.size():              # :894
        raise ValueError("channels*slices*frames!=stackSize")   # :895
    composite_changes = channels != imp.n_channels              # :897
    volume = stack.volume()
    imp.set_stack(None, volume.reshape(frames, slices, channels,    # :898-901
                                       stack.height, stack.width),
                  stack.image_type)
    imp.slice_labels = (list(stack.labels)
                        if any(label is not None for label in stack.labels) else None)
    if composite_changes and imp.composite:                     # :856
        from pyfiji.ij1 import composite_image

        composite_image.complete_reset(imp)                     # :858
