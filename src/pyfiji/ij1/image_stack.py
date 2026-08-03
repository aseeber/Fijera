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

`min`/`max` (`:20-21`) are the two private doubles `ImagePlus.getStack` fills from the
processor (`:204-211`) and `create` then overwrites for 16- and 32-bit. They are carried
because `create`'s asymmetry is a reference row, and because `addSlice`'s processor
overload copies them off the **first** slice (`:115-119`).

WHAT IS NOT HERE

No `cTable`, no roi, no `viewers`, no virtual-stack door, no `getVoxels`/`setVoxels` bulk
pair. (`cm` **was** on that list until #90, which needed it — see `palette` and
`get_processor` — and **labels until #91**, see below.) The bulk pair is worth naming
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

    # ---------------------------------------------------------------- construction

    @classmethod
    def of(cls, volume, image_type: int) -> "Stack":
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

    def duplicate(self) -> "Stack":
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

    # ---------------------------------------------------------------- mutation

    def set_voxel(self, x: int, y: int, z: int, value: float) -> None:
        """setVoxel, ImageStack.java:427-457 — coerced by `coerce`, silent out of bounds.

        **The bounds test is a guard and not a raise**, unlike `getVoxel`'s: a write
        outside the stack is dropped. `filter3D` never makes one; `mergeStacks` does,
        through `setVoxels`' `inBounds` fallback.
        """
        if not (0 <= x < self.width and 0 <= y < self.height and 0 <= z < self.size()):
            return                                          # :428, no else clause
        self.slices[z][y, x] = coerce(value, self.bit_depth)

    def set_rows(self, z: int, y0: int, y1: int, values) -> None:
        """Rows `[y0, y1)` of one slice through `coerce`, which is `setVoxel` over a band.

        Not an ij1 method: ij1's threads write voxel by voxel and PyFiji's `filter3D`
        computes a row band at a time, so this is where the band lands. The coercion is
        the same function `set_voxel` calls, so the two cannot round differently — which
        is the whole reason this exists rather than `filter3D` writing into `slices`.
        """
        self.slices[z][y0:y1, :] = coerce(values, self.bit_depth)

    def get_slice_label(self, n: int) -> str | None:
        """`getSliceLabel(n)`, ImageStack.java:263-268 — one-based, and it raises.

            if (n<1 || n>nSlices) throw new IllegalArgumentException("...");
            return label[n-1];

        ij1's array is allocated at the stack's `INITIAL_SIZE` and grown, so an unlabelled
        slice reads back `null` rather than being out of range. `Concatenator.concat` is the
        one caller here (`:213`).
        """
        if n < 1 or n > self.size():
            raise IndexError(f"Stack argument out of range: {n}")
        return self.labels[n - 1]

    def set_slice_label(self, label: str | None, n: int) -> None:
        """`setSliceLabel(String, int)`, ImageStack.java:253-256 — and it is **silent**.

            if (n>=1 && n<=nSlices) label[n-1] = sliceLabel;

        A guard, not a raise, unlike `getSliceLabel`'s. Two spellings of one bounds check in
        one file, and the pair is worth keeping straight because a caller that writes past
        the end gets no complaint and a caller that reads past it gets an exception.
        """
        if 1 <= n <= self.size():                               # :254
            self.labels[n - 1] = label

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

    def update(self, plane: Plane) -> None:
        """update, ImageStack.java:204-211 — `min`/`max` copied off a processor.

        Called by `ImagePlus.getStack` (`ImagePlus.java:1796`), which is how a stack
        built by `create` gets `0`/`255` for 8- and 24-bit: those come from
        `ByteProcessor`'s and `ColorProcessor`'s field initialisers, not from a scan.
        """
        self.dmin, self.dmax = plane.range()


def create(width: int, height: int, depth: int, bit_depth: int) -> Stack:
    """create, ImageStack.java:653-660 — and it is a longer route than it looks.

    `IJ.createImage("", w, h, d, bitdepth)` is `NewImage.createImage(..., FILL_BLACK)`
    (`IJ.java:2289-2290`), and `NewImage.createStack` (`NewImage.java:39-...`) fills
    **slice 1 from the processor it built** and every other slice from a fresh zeroed
    array, copying the first slice's pixels across only
    `if (fill==FILL_WHITE||fill==FILL_RAMP)` (`:104-105`). `FILL_BLACK` is neither.

    For three of the four bit depths that is invisible, because black *is* zero. For RGB
    it is not: `createRGBImage`'s black is `0xff000000`, so **slice 1 of a new RGB stack
    is opaque and every other slice is transparent**. Measured, in the `create` group:
    a 4x3x2 RGB stack's probe reads `ff000000|ff000000|00000000|00000000`, and the same
    stack at depth 1 reads `ff000000` throughout.

    The two display numbers are the second asymmetry. `ImagePlus.getStack` calls
    `update(ip)`, which copies the processor's range, so an 8- or 24-bit stack arrives
    with `0`/`255` from a field initialiser; `create` then overwrites both with
    `Double.MAX_VALUE`/`0.0` **only for 16- and 32-bit** (`:655-658`). So the 8- and
    24-bit arms report a range they never scanned and the other two report a sentinel.
    """
    dtype = DTYPE[bit_depth]
    slices = [np.zeros((height, width), dtype=dtype) for _ in range(depth)]
    if bit_depth == 24 and slices:
        # `createRGBImage`'s FILL_BLACK processor, on slice 1 alone.
        slices[0][:, :] = 0xFF000000
    stack = Stack(width, height, IMAGE_TYPE[bit_depth], slices)
    # Both steps, in ij1's order. `ImagePlus.getStack` copies the processor's range
    # (`ImagePlus.java:1796`), which for byte and colour is a field initialiser and for
    # short and float is a scan of zeros; `create` then overwrites the second pair.
    # Going through `update` rather than assigning `0.0, 255.0` here keeps the rule in
    # `Plane.range()`, which is where the four processors' four answers already live.
    stack.update(Plane(slices[0] if slices else
                       np.zeros((height, width), dtype=dtype), IMAGE_TYPE[bit_depth]))
    if bit_depth in (16, 32):
        stack.dmin, stack.dmax = DOUBLE_MAX, 0.0            # :656-657
    return stack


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


def set_stack(imp, stack: Stack) -> None:
    """`imp.setStack(stack)` with a `Stack` on the other side of the adapter.

    The dimensions are the image's own, reshaped from the flat slice list — so a filtered
    hyperstack keeps its channel/slice/frame split, which is what `setStack` does by
    keeping `nChannels` and friends.

    **The cache is cleared by `ImagePlus.set_stack`**, not here, because that is where ij1
    assigns the field (`ImagePlus.java:838`). A first draft cleared it in both places and
    #90's mutation pass found the redundancy: a mutant removing the line here changed
    nothing, which is exactly what a second copy of one rule looks like.
    """
    volume = stack.volume()
    nC, nZ, nT = imp.n_channels, imp.n_slices, imp.n_frames
    imp.set_stack(None, volume.reshape(nT, nZ, nC, stack.height, stack.width),
                  stack.image_type)
    # The other half of `stack_of`'s bridge (#91). All-null labels are left as **absent**
    # rather than stored as a list of `None`, because `ImagePlus.slice_labels` being None is
    # what `slice_label` and `short_slice_label` read as "this image has no labels" — a
    # list of nulls would be the same answer spelled a second way.
    imp.slice_labels = (list(stack.labels)
                        if any(label is not None for label in stack.labels) else None)
