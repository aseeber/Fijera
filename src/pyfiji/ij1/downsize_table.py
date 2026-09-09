"""TRANSCRIPTION — ij/process/DownsizeTable.java, whole.

130 lines, no menu row of its own: it is the kernel table
`ImageProcessor.resize(w, h, useAveraging)` builds when it is asked to *shrink* an image,
and `Image ▸ Adjust ▸ Size...` is the row that asks ([#377]). Michael Schmid's, per the
`@author` on the method that uses it.

WHAT IT IS
==========
One-dimensional downscaling by **convolution**, expressed as a scatter rather than a
gather. `FloatProcessor.downsize1D` walks the *source* points once and adds each one into
every destination point its kernel touches:

    for (int srcPoint=dt.srcStart, ...; srcPoint<=dt.srcEnd; srcPoint++)
        for (int i=0; i<dt.kernelSize; i++, tablePointer++)
            pixels2[... dt.indices[tablePointer] ...] += v * dt.weights[tablePointer];

so `indices` and `weights` are read in one flat pass, `kernelSize` entries per source
point, and this class's whole job is to fill those two arrays. The kernel is the
interpolation method's: **1 wide for NONE, 2 for BILINEAR, 4 for BICUBIC** (`:38`), which
is why an averaging downsize by `None` is a box filter and not a subsample.

THE CONVENTION, WHICH IS NOT THE ONE `resize` USES
==================================================
ij1's own comment at `:6-8`: *"The left edges of the first pixel are the same for source
and destination"* — so downsizing by two makes destination pixel 0 cover source pixels 0
and 1. `srcIndex` (`:110-112`) is that convention written out, `srcOrigin-0.5 +
(dstIndex+0.5)*scale`, and it is **half a pixel away** from the centre-based mapping
`ImageProcessor.resize`'s interpolating loop uses (`(x-dstCenterX)/xScale + srcCenterX`,
with its own `xScale/4` nudge). Two mappings in one method, and which one a pixel gets
depends on whether it is being shrunk with averaging or resampled without it.

FOUR PLACES A CAREFUL READER WOULD WRITE SOMETHING ELSE
=======================================================
* **`1e-8` on both ends of every ceil/floor** (`:61`, `:63`, `:73`, `:74`), and the sign
  differs: `ceil(1e-8+…)` widens the range and `floor(-1e-8+…)` narrows it. They are not
  symmetric rounding — they are there so that a boundary landing exactly on an integer
  falls the same way on both sides of the loop, which is what keeps `weights` normalisable.
* **Out of bounds is the edge pixel, not zero** (`:76-78`). A source index off either end
  is *replaced by* the edge sample, so the edge value is added more than once and the
  destination pixel is still a weighted mean of real samples. That is what makes the first
  and last output pixels darker than a zero-padded convolution would leave them.
* **The `while` at `:81-82` is a slot search, not a bug.** A source point can contribute to
  two destination points, and its `kernelSize` slots are claimed in the order the
  destination loop reaches them; the loop steps past a slot already claimed for a
  *different* destination. With a kernel wider than the reciprocal scale it can walk off
  the end of that point's block — ij1's own commented-out `IJ.log("too long")` at `:83` is
  where the author checked for it.
* **Unused slots point at pixel 0** (`:100-102`), with weight 0, so the scatter loop needs
  no guard. A reader who left them at `-1` would index out of bounds.

`FloatPolygon`-style, this class has no method a caller drives: everything is computed in
the constructor and read off the four public fields.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import image_processor

#: `kernelSizes`, `:38` — *"Kernel sizes corresponding to the interpolation methods NONE,
#: BILINEAR, BICUBIC"*, indexed by the method constant itself.
KERNEL_SIZES = (1, 2, 4)

#: `UNUSED`, `:42` — *"marks unused entries in `indices`"*, and `:100-102` overwrites every
#: one of them with 0 before the table is handed out. So it is never observable from
#: outside; it is here because the slot search at `:81` tests against it.
UNUSED = -1


class DownsizeTable:
    """`new DownsizeTable(srcSize, srcOrigin, srcLength, dstSize, interpolationMethod)`.

    Package-private in ij1 (`:55`) with one caller, `FloatProcessor.downsize1D`, which
    builds one per direction — so a 2-D downsize builds two, and the y one is built over
    the *already shrunk* width (`FloatProcessor.java:965`).

    `src_origin`/`src_length` are the ROI's origin and extent along this axis, which is how
    a downsize of a selection reads only the selection's pixels while indexing the full
    row (`srcSize` is the whole width). `image_processor.resize` passes the rectangle
    through for that reason.
    """

    def __init__(self, src_size: int, src_origin: int, src_length: int,
                 dst_size: int, interpolation_method: int):
        self.src_origin = int(src_origin)                       # :56
        self.src_length = int(src_length)                       # :57
        self.interpolation_method = int(interpolation_method)    # :58
        #: `scale`, `:59` — *"source/destination pixel numbers"*, and a `double`.
        self.scale = self.src_length / float(dst_size)          # :59
        self.kernel_size = KERNEL_SIZES[self.interpolation_method]           # :60
        # :61-62. `srcStartUncorr` may be negative and is then clamped to 0, which is the
        # first half of the out-of-bounds policy: the table never *reads* off the array.
        src_start_uncorr = int(math.ceil(1e-8 + self._src_index(-0.5 * self.kernel_size)))
        self.src_start = 0 if src_start_uncorr < 0 else src_start_uncorr
        src_end_uncorr = int(math.floor(                        # :63
            1e-8 + self._src_index(dst_size - 1 + 0.5 * self.kernel_size)))
        self.src_end = src_size - 1 if src_end_uncorr >= src_size else src_end_uncorr
        array_size = (self.src_end - self.src_start + 1) * self.kernel_size  # :65
        indices = [UNUSED] * array_size                         # :66, :68
        weights = np.zeros(array_size, np.float32)               # :67, `float[]`

        for dst in range(dst_size):                             # :71
            total = 0.0                                         # :72, a `double`
            lowest_s = int(math.ceil(                           # :73
                1e-8 + self._src_index(dst - 0.5 * self.kernel_size)))
            highest_s = int(math.floor(                         # :74
                -1e-8 + self._src_index(dst + 0.5 * self.kernel_size)))
            for src in range(lowest_s, highest_s + 1):          # :75
                # :76-78 — *"out of bounds policy is 'use value of edge pixel'"*, applied
                # by moving the index rather than by skipping the term.
                s = 0 if src < 0 else (src_size - 1 if src >= src_size else src)
                p = (s - self.src_start) * self.kernel_size     # :79
                while indices[p] != UNUSED and indices[p] != dst:                # :81-82
                    p += 1
                indices[p] = dst                                # :84
                # `kernel(dst - dstIndex(src))` — the **unclamped** `src`, so an
                # out-of-bounds term is weighted by its true distance and added to the
                # edge pixel's value.
                weight = self._kernel(dst - self._dst_index(src))                # :85
                total += float(weight)                          # :86, into the double
                weights[p] = np.float32(weights[p] + weight)    # :87, float32 `+=`
            # :91-98 — normalise the terms of *this* destination pixel only, over the slot
            # window its sources could have claimed. `iStart`/`iStop` are clipped exactly
            # as ij1 clips them, and the `if (indices[i]==dst)` is what keeps another
            # destination's weight in the same block out of the division.
            i_start = (lowest_s - self.src_start) * self.kernel_size             # :91
            if i_start < 0:                                     # :92
                i_start = 0
            i_stop = (highest_s - self.src_start) * self.kernel_size + (self.kernel_size - 1)
            if i_stop >= len(indices):                          # :94
                i_stop = len(indices) - 1
            for i in range(i_start, i_stop + 1):                # :96
                if indices[i] == dst:                           # :97
                    weights[i] = np.float32(float(weights[i]) / total)           # :98
        for i in range(len(indices)):                           # :100
            if indices[i] == UNUSED:                            # :101
                indices[i] = 0                                  # :102
        #: `indices`, `:33` — flat, `kernel_size` entries per source point from `src_start`.
        self.indices = np.array(indices, np.int64)
        #: `weights`, `:36`, in the same order.
        self.weights = weights

    def _src_index(self, dst_index: float) -> float:
        """`srcIndex(double)`, `:110-112` — a destination coordinate as a source one.

            return srcOrigin-0.5 + (dstIndex+0.5)*scale;

        *"All coordinates refer to the centers of the pixel"*, and fractional inputs are
        legal — the constructor passes `dst ± 0.5*kernelSize` to find the reach of a
        kernel. No bounds check, by ij1's own comment at `:109`.
        """
        return self.src_origin - 0.5 + (dst_index + 0.5) * self.scale

    def _dst_index(self, src_index: int) -> float:
        """`dstIndex(int)`, `:114-116` — the inverse, and it is not `srcIndex`'s inverse
        rounded: it stays fractional so `kernel` can be given a sub-pixel offset."""
        return (src_index - self.src_origin + 0.5) / self.scale - 0.5

    def _kernel(self, x: float) -> np.float32:
        """`kernel(double)`, `:118-128` — *"Only valid within +/- 0.5*kernelSize"*.

            NONE      1f
            BILINEAR  1f - (float)Math.abs(x)
            BICUBIC   (float)ImageProcessor.cubic(x)

        Three methods and the `return Float.NaN` at `:127` is unreachable: the constructor
        has already indexed `kernelSizes[interpolationMethod]`, which throws for anything
        outside 0..2.

        **The NONE kernel is a constant 1**, so *"no interpolation"* with averaging on is a
        box average over whatever source pixels the destination pixel covers — the weights
        are equal and the normalisation makes them a mean. That is a real filter, not a
        pass-through, and it is the arm a reader who took `NONE` to mean *nearest
        neighbour* would get wrong.
        """
        if self.interpolation_method == image_processor.NONE:                    # :120-121
            return np.float32(1.0)
        if self.interpolation_method == image_processor.BILINEAR:                # :122-123
            return np.float32(1.0) - np.float32(abs(x))
        if self.interpolation_method == image_processor.BICUBIC:                 # :124-125
            return np.float32(image_processor.cubic(x))
        return np.float32("nan")                                # :127
