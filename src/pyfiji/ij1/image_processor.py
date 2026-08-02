"""TRANSCRIPTION — ij/process/ImageProcessor.java, the part four subclasses share.

ADR 0007 ruled out an `ImageProcessor` object: PyFiji stores planes as numpy arrays on
an `ImagePlus` and the four processor modules are free functions over them. That holds
for **drawing**, where a plane is all a caller needs. It stops holding for
`Image Calculator`, and [#86](https://github.com/aseeber/PyFiji/issues/86) is where it
stopped: `ByteProcessor.copyBits` converts its source with `convertToByte(true)`, whose
answer depends on the source's **display range**, its **colour model** and its
**calibration table** — three fields of the processor that neither the pixels nor the
`ImagePlus` behind them can supply, because ij1's are per-*processor* and a stack has
one per slice.

So `Plane` below is a value object standing in for exactly the part of an
`ImageProcessor` that a `copyBits` reads. Not a resurrection of the class ADR 0007
declined: it has no ROI, no mask, no snapshot, no threshold, no interpolation, no
drawing and no mutation of its own metadata. It is a **parameter object**, and the
alternative was passing `(pixels, image_type, dmin, dmax, palette, c_table)` through
four coercion paths and two blitter layers.

WHAT IS HERE AND WHAT IS NEXT DOOR
==================================

    convert_to_byte/short/float/rgb   `:2480-2502` — four one-line delegations into
                                      `TypeConverter`, and **the `doScaling` each
                                      caller passes is the finding**: `convertToByte`
                                      takes it as an argument, `convertToFloat` hard-codes
                                      `false` and `convertToRGB` hard-codes `true`
    convert_to_float_processor        `:2546-2552`, the `duplicate()`-or-convert door
                                      `ByteProcessor.copyBits` uses for `temporaryFloat`
    copy_bits                         abstract here; the four overrides are in
                                      `byte_processor`, `short_processor`,
                                      `float_processor` and `color_processor`, and this
                                      is the dispatch Java gets from the vtable
    insert                            `:1703-1705`, which is `copyBits(.., COPY)`

The arithmetic of every conversion is `type_converter`'s, and the arithmetic of every
mode is `blitter`'s. This module holds the two lines in between, and they are the two
lines `docs/wayfinder/image-calculator.md` §1 is about.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from pyfiji.ij1 import image_plus
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32


@dataclass(frozen=True)
class Plane:
    """One `ImageProcessor`'s pixels and the four fields a coercion reads off it.

    `pixels` is 2-D and its dtype is `image_plus.DTYPE[image_type]`: `uint8` for
    `GRAY8`/`COLOR_256`, `uint16`, `float32`, and `uint32` packed `0xAARRGGBB` for
    `COLOR_RGB`.

    **`dmin`/`dmax` are `None` when the range has never been set**, which is ij1's
    `minMaxSet == false` and not a missing value: `range()` below is what
    `getMin()`/`getMax()` do about it, and the answer is per pixel type. This matters
    more here than anywhere else in PyFiji, because `convertToFloat` hands back a
    processor whose range is unset and `convertToByte(true)` then reads it — so a
    transcription that carried the *old* range forward would scale by the wrong window.

    `palette` is `getColorModel()`'s 256x3 table, or `None` for
    `ImageProcessor.getDefaultColorModel`'s grey ramp (`:2668-2681`). Only
    `convert_to_rgb` reads it, and only because `new ColorProcessor(ip.createImage())`
    goes through the *drawn* image.

    `c_table` is `setCalibrationTable`'s array (`:2966` and `ImagePlus.java:983`), or
    `None` for an uncalibrated image. Only `convert_to_float` reads it, and it is the
    whole reason a signed-16-bit image's Image Calculator result starts at -32768.
    """
    pixels: np.ndarray
    image_type: int
    dmin: float | None = None
    dmax: float | None = None
    palette: Any = None
    c_table: np.ndarray | None = None

    @property
    def width(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def height(self) -> int:
        return int(self.pixels.shape[0])

    @property
    def bit_depth(self) -> int:
        """`getBitDepth`, and 24 for RGB rather than the 32 bits it occupies."""
        return image_plus.BIT_DEPTH[self.image_type]

    def range(self) -> tuple[float, float]:
        """`getMin()`/`getMax()`, which is **four different methods** in ij1.

        `ShortProcessor.getMin` scans when unset (`ShortProcessor.java:248-256`);
        `FloatProcessor.getMin` scans too, through a `findMinAndMax` that **skips NaN**;
        `ByteProcessor.java:20` and `ColorProcessor.java:18` are plain
        `int min=0, max=255` field initialisers with no scan behind them, so an 8-bit or
        RGB processor's range is 0..255 whatever its pixels are.

        The same rule as `image_plus.ImagePlus.display_range`, read off the processor
        rather than off the per-channel LUT store — and
        `test_a_planes_range_is_the_images_range` pins that the two agree, because two
        spellings of one rule is how they drift.
        """
        if self.dmin is not None and self.dmax is not None:
            return float(self.dmin), float(self.dmax)
        if self.image_type in (GRAY8, COLOR_256, COLOR_RGB):
            return 0.0, 255.0
        if self.image_type == GRAY32:
            from pyfiji.ij1 import float_processor
            return float_processor.find_min_and_max(self.pixels)
        return float(self.pixels.min()), float(self.pixels.max())

    def like(self, pixels, image_type=None, **kw) -> "Plane":
        """This plane's metadata over new pixels — `dataclasses.replace` with a name.

        Used by every conversion below, so that a converted plane keeps the colour model
        ij1's `TypeConverter` passes into each constructor and loses the range and the
        calibration table its constructors do not take.
        """
        return replace(self, pixels=pixels,
                       image_type=self.image_type if image_type is None else image_type,
                       **kw)

    def create_processor(self, width: int, height: int) -> "Plane":
        """`createProcessor(int,int)`, one override per subclass — **and two rules**.

            ByteProcessor.java:136-143    zeros, same colour model, and
                                          `if (baseCM!=null) setMinAndMax(min,max)` —
                                          so the range carries over only if one had
                                          been set explicitly
            ShortProcessor.java:183-188   zeros, same colour model, and
            FloatProcessor.java:236-241   `setMinAndMax(getMin(), getMax())`
                                          **unconditionally**
            ColorProcessor.java:98-102    `new ColorProcessor(w,h)` — no colour model
                                          and no range

        `ImageCalculator.createNewImage` is the only caller here, and it always follows
        with an `insert` and a `resetMinAndMax`, so the range this carries reaches no
        pixel today. Transcribed as the three different rules anyway, because the byte
        one is a conditional that a reader would otherwise assume matched its siblings.

        `setInterpolationMethod` is the fourth line of each and PyFiji has no
        interpolation, so it is absent rather than stubbed.
        """
        zeros = np.zeros((height, width), dtype=image_plus.DTYPE[self.image_type])
        if self.image_type == COLOR_RGB:                    # ColorProcessor.java:99
            return Plane(zeros, self.image_type)
        if self.image_type in (GRAY8, COLOR_256):           # ByteProcessor.java:138-140
            # `baseCM` is non-null only after a `setMinAndMax`, which is exactly when
            # `dmin`/`dmax` are set here.
            carried = (self.dmin, self.dmax) if self.dmin is not None else (None, None)
            return Plane(zeros, self.image_type, carried[0], carried[1], self.palette)
        lo, hi = self.range()                               # :185 / :238
        return Plane(zeros, self.image_type, lo, hi, self.palette)


# ---------------------------------------------------------------------------
# ImageProcessor.java:2478-2552 — the conversion doors. Each is one line into
# `TypeConverter`, and the `doScaling` each one passes is not the same.
# ---------------------------------------------------------------------------

def convert_to_byte(plane: Plane, do_scaling: bool) -> Plane:
    """`convertToByte(boolean)`, ImageProcessor.java:2479-2483.

    `ByteProcessor.copyBits` passes **true** (`ByteProcessor.java:497`), so an
    Image Calculator whose destination is 8-bit scales its source by that source's
    display range — a value no argument of the command mentions.
    """
    from pyfiji.ij1 import type_converter
    return type_converter.convert_to_byte(plane, do_scaling)


def convert_to_short(plane: Plane, do_scaling: bool) -> Plane:
    """`convertToShort(boolean)`, ImageProcessor.java:2485-2489.

    `ShortProcessor.copyBits` passes **false** (`ShortProcessor.java:458`), so a 16-bit
    destination does *not* scale. One word apart from the line above, in a different
    file, with no comment on either — see `docs/wayfinder/image-calculator.md` §1.
    """
    from pyfiji.ij1 import type_converter
    return type_converter.convert_to_short(plane, do_scaling)


def convert_to_float(plane: Plane) -> Plane:
    """`convertToFloat()`, ImageProcessor.java:2491-2497 — `doScaling` is **false**.

        TypeConverter tc = new TypeConverter(this, false);
        return tc.convertToFloat(cTable);

    Two things fixed here rather than by the caller: the `false`, which is why a
    float destination takes the source's raw values, and the `cTable`, which is why a
    signed-16-bit source arrives at -32768.
    """
    from pyfiji.ij1 import type_converter
    return type_converter.convert_to_float(plane, plane.c_table)


def convert_to_rgb(plane: Plane) -> Plane:
    """`convertToRGB()`, ImageProcessor.java:2499-2502 — `doScaling` is **true**.

    So an RGB destination scales its source by the source's display range, exactly as
    an 8-bit one does, and `ColorProcessor.copyBits` is the caller
    (`ColorProcessor.java:623`).
    """
    from pyfiji.ij1 import type_converter
    return type_converter.convert_to_rgb(plane)


def convert_to_float_processor(plane: Plane) -> Plane:
    """`convertToFloatProcessor()`, ImageProcessor.java:2544-2552.

        if (this instanceof FloatProcessor) fp = (FloatProcessor)this.duplicate();
        else                                fp = (FloatProcessor)this.convertToFloat();

    **The `duplicate()` is what separates it from `convertToFloat`**, and on this path
    it is load-bearing: `ByteProcessor.copyBits`'s `temporaryFloat` arm converts *itself*
    and then blits into the copy, so a shared array would write the destination twice.
    `convertToFloat` returns `ip` itself for a float processor (`TypeConverter.java:199`),
    which would be that shared array.
    """
    if plane.image_type == GRAY32:
        return plane.like(np.array(plane.pixels, copy=True))
    return convert_to_float(plane)


def copy_bits(dst: Plane, src: Plane, xloc: int, yloc: int, mode: int) -> Plane:
    """`copyBits`, abstract at ImageProcessor.java and overridden four times.

    **Every arm mutates `dst.pixels` in place**, as ij1's `pixels` array is the
    processor's own — including the two that go via a temporary float, because
    `setPixels(1, ipFloat)` writes back into that same array. What the return value
    carries that the argument cannot is the **display range**: `setPixels` ends in
    `setMinAndMax(fp.getMin(), fp.getMax())` and `Plane` is frozen, so those two arms
    hand back a new `Plane` over the same pixels. A caller that ignores the return value
    gets the right pixels and loses the range.

    Java gets this dispatch from the vtable. Python needs the four modules and each of
    them needs this one's `Plane`, so the imports are inside the call — the same shape
    `image_plus.display_range` uses for `float_processor`, and Java's own
    mutually-referencing classes are what force it.
    """
    from pyfiji.ij1 import (byte_processor, color_processor, float_processor,
                            short_processor)

    if dst.image_type in (GRAY8, COLOR_256):
        return byte_processor.copy_bits(dst, src, xloc, yloc, mode)
    if dst.image_type == GRAY16:
        return short_processor.copy_bits(dst, src, xloc, yloc, mode)
    if dst.image_type == GRAY32:
        return float_processor.copy_bits(dst, src, xloc, yloc, mode)
    return color_processor.copy_bits(dst, src, xloc, yloc, mode)


def insert(dst: Plane, src: Plane, xloc: int, yloc: int) -> Plane:
    """`insert`, ImageProcessor.java:1703-1705 — `copyBits(ip, xloc, yloc, COPY)`.

    A method rather than a call site because `ImageCalculator.createNewImage:286` reads
    as a paste and is a blit, coercion and all: inserting a 16-bit plane into a
    `ByteProcessor` **scales** it.
    """
    from pyfiji.ij1 import blitter
    return copy_bits(dst, src, xloc, yloc, blitter.COPY)
