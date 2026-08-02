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
    get_processor       `:281-...`, as a `Plane` — what `RGBStackMerge` reads.
    add_slice           `:130-...`
    delete_slice        `:169-...`
    bit_depth           `:635-639`, **derived from slice 1's dtype when unset**, which is
                        how `splitRGB`'s three byte stacks come back as 8-bit without
                        anyone saying so.

`min`/`max` (`:20-21`) are the two private doubles `ImagePlus.getStack` fills from the
processor (`:204-211`) and `create` then overwrites for 16- and 32-bit. They are carried
because `create`'s asymmetry is a reference row, and read by nothing else here.

WHAT IS NOT HERE

No labels, no `ColorModel`, no `cTable`, no roi, no `viewers`, no virtual-stack door, no
`getVoxels`/`setVoxels` bulk pair. The bulk pair is worth naming rather than merely
omitting: it exists (`:459-581`), `filter3D` does not use it, and **its rounding rule is
different** — `(byte)(value+0.5f)` against a `float` clamp where `setVoxel` uses `+0.5`
against a `double` one. Two spellings of one coercion in one file, and only one of them
is on this path.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_plus
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.image_processor import Plane

#: `Double.MAX_VALUE`, which is `min`'s field initialiser (`ImageStack.java:20`) and what
#: `create` writes back into it for 16- and 32-bit stacks (`:656`).
DOUBLE_MAX = 1.7976931348623157e308

#: `getBitDepth()`'s four answers against the numpy dtype each one stores. 24 is RGB,
#: which occupies 32 bits — packed `0xAARRGGBB` in a `uint32`, as `Plane` does.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

IMAGE_TYPE = {8: GRAY8, 16: GRAY16, 32: GRAY32, 24: COLOR_RGB}


def _bit_depth(image_type: int) -> int:
    """`getBitDepth` for a `Plane`'s image type — `COLOR_256` is an 8-bit stack."""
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
    """An `ImageStack`: a list of 2-D slices, a pixel type, and two display numbers."""

    def __init__(self, width: int, height: int, image_type: int,
                 slices=None, dmin: float = DOUBLE_MAX, dmax: float = 0.0):
        self.width = int(width)
        self.height = int(height)
        self.image_type = int(image_type)
        self.slices: list[np.ndarray] = [] if slices is None else list(slices)
        self.dmin = dmin
        self.dmax = dmax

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
        return Stack(self.width, self.height, self.image_type,
                     [np.array(s, copy=True) for s in self.slices],
                     self.dmin, self.dmax)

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
            return np.zeros((0, self.height, self.width), dtype=DTYPE[self.bit_depth])
        return np.stack(self.slices)

    def get_pixels(self, n: int) -> np.ndarray:
        """`getPixels(n)`, ImageStack.java:214-218 — **one-based**, and it raises."""
        if n < 1 or n > self.size():
            raise IndexError(f"Stack argument out of range: {n}")
        return self.slices[n - 1]

    def get_processor(self, n: int) -> Plane:
        """`getProcessor(n)` as a `Plane`.

        ij1 builds a real processor and hands it the slice's own array, so a write
        through the processor lands in the stack; `Plane` holds the same array for the
        same reason. The colour model and the calibration table `getProcessor` also
        transfers are absent here — nothing on this path reads them, and
        `RGBStackMerge`'s `isInvertedLut()` check is the one caller that would (see
        `filters3d.merge_stacks`).
        """
        return Plane(self.get_pixels(n), self.image_type)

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

    def add_slice(self, pixels: np.ndarray) -> None:
        """`addSlice(String, Object)`, ImageStack.java:130-... — the two-argument form.

        The label is absent (see the module docstring). The dtype check is PyFiji's, not
        ij1's: ij1 would take the array and let `getBitDepth` disagree with the caller
        later, which is a class of bug a port can simply not have.
        """
        pixels = np.asarray(pixels)
        want = DTYPE[self.bit_depth]
        if pixels.dtype != want or pixels.shape != (self.height, self.width):
            raise ValueError(
                f"slice must be {self.height}x{self.width} {np.dtype(want).name}, "
                f"got {pixels.shape} {pixels.dtype}")
        self.slices.append(pixels)

    def delete_slice(self, n: int) -> None:
        """`deleteSlice(n)`, ImageStack.java:169-... — **one-based**, and it raises.

        The method `splitRGB` and `mergeStacks` call `size()` times with `n = 1` when
        `keepSource` is false, which is how `Filters3D.filter` empties an RGB stack it
        was handed.
        """
        if n < 1 or n > self.size():
            raise IndexError(f"Stack argument out of range: {n}")
        del self.slices[n - 1]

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
