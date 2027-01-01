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

import math
import os
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from pyfiji.ij1 import image_plus, shortfall
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None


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

    def like(self, pixels, image_type=None, **kw) -> Plane:
        """This plane's metadata over new pixels — `dataclasses.replace` with a name.

        Used by every conversion below, so that a converted plane keeps the colour model
        ij1's `TypeConverter` passes into each constructor and loses the range and the
        calibration table its constructors do not take.
        """
        return replace(self, pixels=pixels,
                       image_type=self.image_type if image_type is None else image_type,
                       **kw)

    def create_processor(self, width: int, height: int) -> Plane:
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
        interpolation *field*, so it is absent rather than stubbed — and **that line is
        the one a reader of `resize` gets wrong**
        ([#407](https://github.com/aseeber/PyFiji/issues/407)). It carries the flag from
        the source processor into the resized copy, so a caller who set
        `setInterpolate(true)` before a `resize` is still interpolating after it. ADR 0007
        puts that fact on the *caller* rather than on the plane: `get_line` takes it as a
        parameter, and `surface_plotter.make_surface_plot` is the first caller that has
        to know.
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
# ImageProcessor.java:844-882 and the four `crop()` overrides — the rectangle
# `Duplicator` cuts every one of its outputs out of ([#94]).
# ---------------------------------------------------------------------------

def set_roi(plane: Plane, rect) -> tuple[int, int, int, int]:
    """`setRoi(Rectangle)` and `setRoi(int,int,int,int)`, ImageProcessor.java:844-882.

    Returns the rectangle the processor would then report, as `(x, y, w, h)`. PyFiji's
    `Plane` is frozen and has no ROI field (its docstring says so), so the ROI is a
    *parameter* here where ij1 stores it — which is the same arrangement `blitter` already
    has for the modes.

    **It intersects rather than refusing, and that is the whole finding.**

        if (x<0 || y<0 || x+rwidth>width || y+rheight>height) {
            Rectangle r2 = new Rectangle(x,y,rwidth,rheight)
                               .intersection(new Rectangle(0,0,width,height));
            if (r2.width<=0 || r2.height<=0) { roiX=0; roiY=0; roiWidth=0; roiHeight=0; ...
                return; }

    So a rectangle hanging off the edge is silently clipped and one **wholly** outside
    becomes `0,0,0,0` — a crop of nothing, which `Duplicator.run(imp,first,last)` turns into
    a **0×0 image** where the two doors that go through `cropRoi` throw
    `IllegalArgumentException("Selection is outside the image")` instead. Same input, two
    answers, decided by which door was used (`docs/wayfinder/duplicate.md` §3).

    `rect=None` is `resetRoi()` (`:846`), which is the whole plane.

    **This is one half of `setRoi(int,int,int,int)`; `set_roi_mask` below is the other.**
    ij1 stores the rectangle and the mask on the same object and clips them in the same
    method, so the two are split here only because a frozen `Plane` holds neither. A caller
    with a mask must call both — see `set_roi_mask`'s docstring for what happens if it
    does not.
    """
    if rect is None:                                        # :845-846
        return 0, 0, plane.width, plane.height
    x, y, w, h = (int(v) for v in rect)
    if x < 0 or y < 0 or x + w > plane.width or y + h > plane.height:   # :856
        # `java.awt.Rectangle.intersection` — max of the origins, min of the corners.
        x2, y2 = max(x, 0), max(y, 0)                        # :858-859
        w2 = min(x + w, plane.width) - x2
        h2 = min(y + h, plane.height) - y2
        if w2 <= 0 or h2 <= 0:                              # :860-865
            return 0, 0, 0, 0
        return x2, y2, w2, h2
    return x, y, w, h


def set_roi_mask(plane: Plane, rect, mask):
    """The mask half of `setRoi(int,int,int,int)`, `:866-879` — clip it, or drop it.

    `ip.setRoi(Roi)` (`:909-910`) sets the mask from `roi.getMask()`, which is the size of
    the roi's **own** bounds, and then sets the rectangle, which `set_roi` above intersects
    with the image. ij1 reconciles the two inside the same method and in two steps:

        if (mask!=null && mask.getWidth()==rwidth && mask.getHeight()==rheight) {
            Rectangle r3 = new Rectangle(0, 0, r2.width, r2.height);
            if (x<0) r3.x = -x;
            if (y<0) r3.y = -y;
            mask.setRoi(r3);
            if (mask!=null) mask = mask.crop();
        }
        ...
        if (mask!=null && (mask.getWidth()!=roiWidth||mask.getHeight()!=roiHeight))
            mask = null;

    So a selection hanging off an edge keeps **the part of its mask that is still on the
    image**, aligned to the clipped rectangle; one wholly outside loses the mask entirely
    (`:864`), and so does one whose mask never matched the *unclipped* box in the first
    place (`:878-879`). A filter therefore never sees a mask that disagrees with the
    rectangle it was handed — which is the invariant every `reset(ImageProcessor)` override
    then asserts, and why that assertion is unreachable through this door.

    That last `mask = null` is the line worth not collapsing: it is why `ip.reset(mask)`
    on such a selection quietly restores **nothing** rather than throwing. The refusal to
    guess is ij1's, and dropping the mask silently is a real behaviour rather than a
    defensive check.

    Returns the mask the processor would then report, or `None`. `mask=None` is `:866`'s
    own first term and returns `None` unchanged.
    """
    if mask is None or rect is None:
        return mask
    x, y, w, h = (int(v) for v in rect)
    if not (x < 0 or y < 0 or x + w > plane.width or y + h > plane.height):   # :856
        return mask                                          # `:874-875`, nothing to do
    _rx, _ry, rw, rh = set_roi(plane, rect)
    if rw <= 0 or rh <= 0:                                   # :860-865
        return None
    mask = np.asarray(mask)
    if mask.shape == (h, w):                                 # :866
        x3 = -x if x < 0 else 0                              # :868-869
        y3 = -y if y < 0 else 0
        mask = mask[y3:y3 + rh, x3:x3 + rw]                  # :870-872, setRoi then crop
    if mask.shape != (rh, rw):                               # :878-879
        return None
    return mask


def crop(plane: Plane, rect=None) -> Plane:
    """`crop()`, one override per subclass — **and the metadata is `createProcessor`'s.**

        ByteProcessor.java:145-155    ip2 = createProcessor(roiWidth, roiHeight); copy rows
        ShortProcessor.java:966-976   the same, word for word
        FloatProcessor.java:758-768   the same again
        ColorProcessor.java:898-908   `new ColorProcessor(w,h,pixels2)` — **not**
                                      `createProcessor`, so no colour model and no range

    Three identical bodies and one that is spelled differently for the same effect, which
    is why this is one function over `Plane.create_processor` rather than four.

    **What travels is decided next door.** `create_processor` carries the display range
    unconditionally for 16- and 32-bit, **only when a colour model has been installed** for
    8-bit (`ByteProcessor.java:139-140`'s `baseCM!=null`, which `setMinAndMax` itself sets
    at `:441`), and never for RGB. So a cropped 8-bit image's display range depends on
    whether anything ever called `setMinAndMax` or `setColorModel` on the source — a
    dependency nothing in `Duplicator` mentions and which the `procrop` group of
    `docs/wayfinder/duplicator-reference.tsv` measures on both sides of.

    A `0×0` rectangle gives a `0×0` plane rather than an error, because that is what the
    loop over `roiY..roiY+roiHeight` does when the height is zero.
    """
    x, y, w, h = set_roi(plane, rect)
    out = plane.create_processor(w, h)
    return replace(out, pixels=plane.pixels[y:y + h, x:x + w].copy())


# ---------------------------------------------------------------------------
# ImageProcessor.java:57,989-1015,2290-2343 — resizing, and the interpolation
# method it reads. `ij.plugin.Resizer` is the row that asks
# ([#377](https://github.com/aseeber/PyFiji/issues/377)); `Image ▸ Crop` asks
# through the same method with `NONE`.
# ---------------------------------------------------------------------------

#: `:57` — `NEAREST_NEIGHBOR=0, NONE=0, BILINEAR=1, BICUBIC=2`. **Two names for zero**, and
#: they are not interchangeable in prose: `resize` treats 0 as *subsample by truncation* and
#: `downsize_table` treats the same 0 as a **box kernel one pixel wide**, so "no
#: interpolation" means nearest neighbour when gathering and a plain average when shrinking.
#: `Resizer.java:74` sets it to this value for `Image ▸ Crop`, where neither reading matters
#: because the destination is the selection's own size.
NEAREST_NEIGHBOR = NONE = 0
BILINEAR = 1
BICUBIC = 2

#: `getInterpolationMethods()`, `:1012-1016` — the choice's items, built lazily into a
#: static and in this order, so `INTERPOLATION_METHODS[method]` is any method's label and
#: `Resizer.java:100` offers exactly these three.
INTERPOLATION_METHODS = ("None", "Bilinear", "Bicubic")

#: `a`, `:2061` — *"Catmull-Rom interpolation"*, and ij1's is **+0.5** where the usual
#: Catmull-Rom coefficient is written -0.5. The sign lives inside `cubic` below (`-a+2.0`),
#: so the pair is self-consistent; a reader who substituted -0.5 for `a` would get a
#: different kernel with the same name.
CUBIC_A = 0.5


def set_interpolation_method(method: int) -> int:
    """`setInterpolationMethod(int)`, `:1000-1005` — **the validation, which is the whole
    method** on a `Plane` that has no field to set.

        if (method<NONE || method>BICUBIC)
            throw new IllegalArgumentException("Invalid interpolation method");
        interpolationMethod = method;
        interpolate = method!=NONE?true:false;

    ADR 0007's `Plane` carries no interpolation method (its docstring says so), so every
    function below takes it as a parameter — the same arrangement `set_roi` has for the ROI.
    What is left of the setter is the range check, and it is not decoration: it is the only
    thing standing between `Resizer`'s static `interpolationMethod` and an
    `IndexOutOfBoundsException` inside `downsize_table.KERNEL_SIZES`.

    Returns the method, so a caller can write `method = set_interpolation_method(m)`.
    """
    if method < NONE or method > BICUBIC:                       # :1001-1002
        raise ValueError("Invalid interpolation method")
    return method


def cubic(x: float) -> float:
    """`cubic(double)`, `:2062-2070` — the Catmull-Rom kernel, `a = 0.5`.

        if (x < 0.0) x = -x;
        double z = 0.0;
        if (x < 1.0) z = x*x*(x*(-a+2.0) + (a-3.0)) + 1.0;
        else if (x < 2.0) z = -a*x*x*x + 5.0*a*x*x - 8.0*a*x + 4.0*a;
        return z;

    **Zero outside ±2 by falling through**, not by a clamp, so `z` keeps its initialiser —
    which is what makes it safe to call over a 4-wide window whose ends are out of reach.

    Three readers now. `downsize_table` calls it for a `BICUBIC` averaging downsize;
    `_cubic_array` below is this function over an array, which is what
    `get_bicubic_interpolated_pixel` convolves; and the gather is **no longer an absence** —
    [#431](https://github.com/aseeber/PyFiji/issues/431) built it, because `rotate`'s caller
    sets the background the edge arm reads where `resize`'s has nowhere to take one from.
    `resize` and `scale` still refuse, and their own docstrings now say which half of the
    old absence each one still is. Written in ij1's own grouping rather than as a factored
    polynomial, because the two branches are the two halves of the kernel and the factoring
    hides where they meet.
    """
    a = CUBIC_A
    if x < 0.0:                                                 # :2063
        x = -x
    z = 0.0                                                     # :2064
    if x < 1.0:                                                 # :2065-2066
        z = x * x * (x * (-a + 2.0) + (a - 3.0)) + 1.0
    elif x < 2.0:                                               # :2067-2068
        z = -a * x * x * x + 5.0 * a * x * x - 8.0 * a * x + 4.0 * a
    return z


#: `ImageProcessor.java:58` — `filter(int)`'s six types, and **the declaration is one line
#: whose six names reach four different switches that do not agree about how many of them
#: exist**. `ByteProcessor.filter` has all six plus `ERODE` and `DILATE` (which are
#: `ByteProcessor`'s own, not on this line); `ShortProcessor.filter3x3` and
#: `FloatProcessor.filter3x3` have three each — `BLUR_MORE`, `FIND_EDGES`, `CONVOLVE` — and
#: silently do nothing for the rest; `ColorProcessor.filter` is an `if`-chain over four of
#: them with `blurMore()` as its **`else`**, so a `ColorProcessor` asked for
#: `CONVOLVE` by this door gets a 3x3 mean.
#:
#: They lived in `byte_processor` until [#427](https://github.com/aseeber/PyFiji/issues/427)
#: gave the other three classes an arm, and that module re-exports them.
BLUR_MORE, FIND_EDGES, MEDIAN_FILTER, MIN, MAX, CONVOLVE = 0, 1, 2, 3, 4, 5


def neighbourhood_3x3(pixels: np.ndarray, roi=None):
    """The `p3`/`p6`/`p9` pointer walk three `convolve3x3` overrides share, as nine views.

    Returns `(window, (x, y, w, h))`, where `window` is `v1 … v9` in ij1's own layout —

        v1 v2 v3
        v4 v5 v6
        v7 v8 v9

    — each a `(h, w)` view over the roi rectangle, and the rectangle is what the caller
    writes. `roi=None` is `resetRoi()`, the whole plane.

    **The lines this stands for are identical in three files**: `ByteProcessor.java:528-541`,
    `ShortProcessor.java:674-685` with `:718`, and `FloatProcessor.java:603-614` with `:645`.
    The two `filter3x3` classes split them because their column step lives inside each arm of
    a switch, where `ByteProcessor` has no switch and keeps it in the same block. They are
    written as three pointers that stop advancing at an edge:

        int p6 = p - (roiX>0 ? 1 : 0);              // v4 v5 v6's row, one column back
        int p3 = p6 - (y>0 ? width : 0);            // the row above, or this one
        int p9 = p6 + (y<height-1 ? width : 0);     // the row below, or this one
        ...
        if (x<width-1) { p3++; p6++; p9++; }

    and the reason they are one function here rather than three is that reading them three
    times is how the fourth reader gets the clamp wrong. **What they compute is edge
    replication in both axes** — columns `max(x-1,0), x, min(x+1,w-1)` and rows
    `max(y-1,0), y, min(y+1,h-1)` — which is not obvious from the pointers and is the whole
    of their behaviour. Two consequences a reader should have in hand:

    * **The window reads outside the roi.** With `roiX > 0` the `v1/v4/v7` column is
      `roiX-1`, a column the filter will not write. A roi is where the answer lands, not
      what the answer is computed from.
    * **A one-pixel-wide or one-pixel-tall image collapses the window rather than failing.**
      `x<width-1` is false throughout a 1-wide image, so all three columns are column 0 and
      every coefficient of the kernel multiplies the same three pixels;
      `shadows-reference.tsv`'s `column8` and `row8` specimens are that case measured.

    **`ColorProcessor.convolve3x3` does not share it** (`:1105-1189`): it walks
    `yMin..yMax` and `xMin..xMax`, the *interior* the `setRoi` clamp computes, and reads
    its neighbours with no bound test at all — so on an RGB image the border ring is left
    untouched where the three grey arms write it from a replicated edge. That is a real
    difference between the types and not a simplification of one of them.
    """
    pixels = np.asarray(pixels)
    height, width = pixels.shape
    if roi is None:                                          # :845-846, resetRoi
        x, y, w, h = 0, 0, width, height
    else:
        x, y, w, h = (int(v) for v in roi)
    if w <= 0 or h <= 0:
        empty = np.empty((0, 0), dtype=pixels.dtype)
        return (empty,) * 9, (x, y, w, h)
    xs = np.arange(x, x + w)
    ys = np.arange(y, y + h)
    columns = (np.clip(xs - 1, 0, width - 1), xs, np.clip(xs + 1, 0, width - 1))
    rows = (np.clip(ys - 1, 0, height - 1), ys, np.clip(ys + 1, 0, height - 1))
    window = tuple(pixels[np.ix_(r, c)] for r in rows for c in columns)
    return window, (x, y, w, h)


def convolve3x3(plane: Plane, kernel, roi=None) -> Plane:
    """`convolve3x3(int[])`, ImageProcessor.java:2259 — **abstract, and four overrides that
    disagree about everything except the window.**

        ByteProcessor.java:514-557    int sum; (sum+scale/2)/scale; clamp 0..255
        ShortProcessor.java:643-645   -> filter3x3(CONVOLVE, kernel), :716-732, clamp 0..65535
        FloatProcessor.java:570-572   -> filter3x3(CONVOLVE, kernel), :643-657, no clamp,
                                         and the divide is a float32 reciprocal
        ColorProcessor.java:1105-1189 three channels, `rsum /= scale` with no rounding
                                         term, and only the interior is written

    So the pixel type decides the rounding, the clamp *and* which pixels move. This is the
    one door `ij.plugin.filter.Shadows` uses — all eight of its directions are two lines, a
    kernel and a call to this ([#433](https://github.com/aseeber/PyFiji/issues/433)) — and
    `ij.plugin.filter.Filters`' `Convolve` row is the other.

    `roi` is `(x, y, w, h)` or `None`; it is put through `set_roi` here because ij1's
    processor holds a clipped rectangle and this transcription is handed a raw one.
    """
    from pyfiji.ij1 import byte_processor, color_processor, float_processor, short_processor

    rect = set_roi(plane, roi)
    if plane.image_type == COLOR_RGB:                        # ColorProcessor.java:1105
        return plane.like(color_processor.convolve3x3(plane.pixels, kernel, rect))
    if plane.image_type == GRAY32:                           # FloatProcessor.java:570
        return plane.like(float_processor.convolve3x3(plane.pixels, kernel, rect))
    if plane.image_type == GRAY16:                           # ShortProcessor.java:643
        return plane.like(short_processor.convolve3x3(plane.pixels, kernel, rect))
    return plane.like(byte_processor.convolve3x3(plane.pixels, kernel, rect))


def filter_(plane: Plane, filter_type: int, roi=None, pixels2=None) -> Plane:
    """`filter(int)`, ImageProcessor.java:2263 — **abstract, and the four overrides do not
    even agree on how many types there are.**

        ByteProcessor.java:568-682      seven, plus a separate filterEdge for the border
        ShortProcessor.java:647-649     three, through filter3x3; the rest do nothing
        FloatProcessor.java:576-578     three, the same way
        ColorProcessor.java:1194-1205   an if-chain over four, whose else is blurMore()

    So `filter(MEDIAN_FILTER)` is a median on 8-bit, **nothing** on 16- and 32-bit, and a
    median again on RGB; `filter(CONVOLVE)` is a convolution with a null kernel — a
    `NullPointerException` — on the two `filter3x3` classes and a 3x3 **mean** on RGB. Each
    module says what its own class does; this is the one place the four are side by side.

    `pixels2` is `getPixelsCopy`'s snapshot arm and only `ByteProcessor.filter_` takes one;
    `byte_processor.filter_`'s docstring is why, and the other three classes' docstrings say
    why it is unobservable for them.

    Reached by `smooth` and `find_edges` below, and by nothing else in PyFiji.
    """
    from pyfiji.ij1 import byte_processor, color_processor, float_processor, short_processor

    rect = set_roi(plane, roi)
    if plane.image_type == COLOR_RGB:                        # ColorProcessor.java:1194
        return plane.like(color_processor.filter_(plane.pixels, filter_type, rect))
    if plane.image_type == GRAY32:                           # FloatProcessor.java:576
        return plane.like(float_processor.filter_(plane.pixels, filter_type, rect))
    if plane.image_type == GRAY16:                           # ShortProcessor.java:647
        return plane.like(short_processor.filter_(plane.pixels, filter_type, rect))
    return plane.like(byte_processor.filter_(plane.pixels, filter_type, rect,
                                             pixels2=pixels2))


def smooth(plane: Plane, roi=None, pixels2=None) -> Plane:
    """`smooth()`, ImageProcessor.java:1633-1637 — `if (width>1) filter(BLUR_MORE);`

    **Not overridden by any subclass**, so the width guard is on all four paths — including
    RGB, where it is the difference between this row and `find_edges` below.

    `width` is the **image's**, not the selection's, so a one-column selection on a wide
    image smooths and a one-column image does not. The guard is what stops
    `ByteProcessor.filter`'s own `width==1` arm at `:571-574` from running `filterEdge` over
    the column — that arm is reachable only from a caller without a guard, and inside
    `ij.plugin.filter.Filters` there is none.
    """
    if plane.width > 1:                                      # :1634
        return filter_(plane, BLUR_MORE, roi, pixels2)       # :1635
    return plane


#: `ImageProcessor.java:1641-1643` — `sharpen()`'s kernel, and **it sums to 4**, which is
#: what makes this the first menu row in PyFiji to reach `convolve3x3`'s `scale != 1`
#: arithmetic. `Process ▸ Shadows`' eight kernels all sum to 1
#: ([#433](https://github.com/aseeber/PyFiji/issues/433)), so the `(sum + scale/2)/scale`
#: rounding term and Java's truncating division were dead on every row that had reached this
#: door before [#427](https://github.com/aseeber/PyFiji/issues/427). Here `scale/2` is 2 and
#: every 8-bit and 16-bit pixel is rounded rather than truncated.
SHARPEN_KERNEL = (-1, -1, -1,
                  -1, 12, -1,
                  -1, -1, -1)


def sharpen(plane: Plane, roi=None) -> Plane:
    """`sharpen()`, ImageProcessor.java:1639-1646 — the kernel above and `convolve3x3`.

    **It is not a `filter` type**, which is the whole reason `Process ▸ Sharpen` behaves
    unlike its two neighbours in the menu. `smooth` and `find_edges` go through
    `filter(int)`, where the 8-bit class hands its border ring to `filterEdge` and the RGB
    class either splits into three planes or writes the packed word directly; this goes
    through `convolve3x3`, where the 8-bit class has no edge pass at all and the RGB class
    writes **only the interior**. So on an RGB image `Sharpen` leaves the border untouched
    and `Smooth` does not, and that is one override's difference rather than a rule about
    sharpening.

    Not overridden anywhere, so the `width>1` guard holds on all four types.
    """
    if plane.width > 1:                                      # :1640
        return convolve3x3(plane, SHARPEN_KERNEL, roi)       # :1644
    return plane


def find_edges(plane: Plane, roi=None, pixels2=None) -> Plane:
    """`findEdges()`, ImageProcessor.java:1648-1652 — `if (width>1) filter(FIND_EDGES);`

    **`ColorProcessor` overrides it and drops the guard** (`ColorProcessor.java:820-822` is
    a bare `filterRGB(RGB_FIND_EDGES, 0.0)`) — **and the guard comes back one level down**,
    because that arm calls `r.findEdges()` on three `ByteProcessor`s and those inherit *this*
    method. So a one-pixel-wide image of every type is returned unfiltered, and the override
    changes nothing a caller can see.

    That is a correction rather than an observation: the transcription read the override as
    an exemption and `filters-reference.tsv`'s `columnRGB` row said otherwise, which is the
    whole argument for measuring a row instead of reading it.
    `color_processor.filter_rgb`'s docstring has the sharp form — `RGB_MIN` and `RGB_MEDIAN`
    call `filter` directly and really are unguarded, so `RGB_FIND_EDGES` is the one arm of
    the twelve whose per-plane call is wrapped.
    """
    if plane.image_type == COLOR_RGB:                        # ColorProcessor.java:820
        from pyfiji.ij1 import color_processor

        rect = set_roi(plane, roi)
        return plane.like(color_processor.find_edges(plane.pixels, rect))
    if plane.width > 1:                                      # :1649
        return filter_(plane, FIND_EDGES, roi, pixels2)      # :1650
    return plane


def invert(plane: Plane, roi=None) -> Plane:
    """`invert()`, ImageProcessor.java:2164 — `process(INVERT, 0.0)`, **and two overrides.**

        ImageProcessor.java:2164     process(INVERT, 0.0) — the private 256-entry LUT
        ShortProcessor.java:582-598  its own, about a range it resets first
        FloatProcessor.java:524-526  process(INVERT, 0.0) — its own process, in float32

    `ByteProcessor` and `ColorProcessor` declare no `invert`, so both take
    `ImageProcessor`'s — and that method calls `ImageProcessor.process`, which is
    **`private`** (`:1028`) and therefore not the one `ShortProcessor` and `FloatProcessor`
    declare. That is why those two had to redeclare `invert` at all, and it is the same
    mechanism `byte_processor.multiply`'s docstring records for `Process ▸ Math`.

    So the four answers are:

    * **8-bit and 8-bit colour**: `lut[i] = 255 - i` over the roi. The display range is a
      field initialiser with nothing behind it, so nothing moves.
    * **RGB**: the same 256-entry table applied to each of the three samples
      (`ColorProcessor.java:629-642`), which leaves the **alpha byte** alone —
      `applyTable` writes `0xff000000 + (r<<16) + (g<<8) + b`, so an inverted RGB image is
      opaque. Unlike `find_edges` it does not go through `getRGB`/`setRGB`; it arrives at
      the same opacity by a different line.
    * **16-bit**: `short_processor.invert`, which resets the range, inverts about it and
      puts the old range back — or, under `Prefs.fullRange16bitInversions`, inverts about a
      power of two and rescans.
    * **32-bit**: `max - (v - min)` in float32, about the range as read, with no reset on
      either side.

    Returns a `Plane` whose `dmin`/`dmax` are what each override leaves behind, because on
    the 16-bit arm that pair *is* half the answer.
    """
    from pyfiji.ij1 import byte_processor, color_processor, float_processor, prefs, short_processor

    rect = set_roi(plane, roi)
    if plane.image_type == GRAY16:                           # ShortProcessor.java:582
        pixels, (lo, hi) = short_processor.invert(
            plane.pixels, *plane.range(), signed_16_bit=is_signed_16_bit(plane), roi=rect,
            full_range=prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS),
            # `ImagePlus.getDefault16bitRange()` (`ImagePlus.java:3199-3201`), which is a
            # read of the `static int` `prefs.DEFAULT_16BIT_RANGE` already models — the
            # same door `ImagePlus.reset_display_range` uses for the same field. A second
            # accessor beside it would be two spellings of one session value.
            default_range=prefs.get(prefs.DEFAULT_16BIT_RANGE))
        return plane.like(pixels, dmin=lo, dmax=hi)
    if plane.image_type == GRAY32:                           # FloatProcessor.java:524
        lo, hi = plane.range()                               # :450-451, and no write back
        x, y, w, h = rect
        pixels = np.array(plane.pixels, dtype=np.float32, copy=True)
        pixels[y:y + h, x:x + w] = float_processor.process(
            pixels[y:y + h, x:x + w], INVERT, 0.0, lo, hi)
        return plane.like(pixels)
    # The two classes that inherit `ImageProcessor.invert` — so the 256-entry LUT of
    # `:1028-1100`, built once and applied to one sample per pixel or to three.
    # `<class>.process` rather than `apply_table` directly, because each of the two owns a
    # detail of the pair: the byte one is the table and the lookup written once (its
    # docstring says why), and the RGB one has to widen the table to `uint32` before
    # `apply_table` ORs `0xff000000` into it.
    x, y, w, h = rect
    module = color_processor if plane.image_type == COLOR_RGB else byte_processor
    pixels = np.array(plane.pixels, copy=True)
    pixels[y:y + h, x:x + w] = module.process(pixels[y:y + h, x:x + w], INVERT, 0.0)
    return plane.like(pixels)


def noise(plane: Plane, standard_deviation: float, roi=None) -> Plane:
    """`noise(double)`, ImageProcessor.java:2270 — abstract, four overrides, **one stream.**

        ByteProcessor.java:872-893    rejection loop, bound 255, no resetMinAndMax
        ShortProcessor.java:1178-1200 rejection loop, bound 65535, resetMinAndMax
        FloatProcessor.java:741-756   one draw per pixel, unbounded, resetMinAndMax
        ColorProcessor.java:812-814   filterRGB(RGB_NOISE) — the byte loop three times

    **The generator behind all four is one `protected static Random`**
    (`ImageProcessor.java:117`) and the seed that arms it is `static` too, so this function
    is the door to session-wide state and not to a pure computation.
    `image_processor.set_random_seed` and `_reseed` below are that state;
    `java_random`'s module docstring is the account of it.

    The three bounded arms all advance the stream by a **data-dependent** number of draws —
    the rejection loop redraws until the sum fits — so the number of gaussians a click
    consumes is a property of the pixels it was given. The RGB arm consumes three such
    walks for one click, seeded once.
    """
    from pyfiji.ij1 import byte_processor, color_processor, float_processor, short_processor

    rect = set_roi(plane, roi)
    if plane.image_type == COLOR_RGB:                        # ColorProcessor.java:812
        return plane.like(color_processor.noise(plane.pixels, standard_deviation, rect))
    if plane.image_type == GRAY32:                           # FloatProcessor.java:741
        pixels, (lo, hi) = float_processor.noise(plane.pixels, standard_deviation, rect)
        return plane.like(pixels, dmin=lo, dmax=hi)          # :755, resetMinAndMax
    if plane.image_type == GRAY16:                           # ShortProcessor.java:1178
        pixels, (lo, hi) = short_processor.noise(plane.pixels, standard_deviation, rect)
        return plane.like(pixels, dmin=lo, dmax=hi)          # :1199, resetMinAndMax
    # No `resetMinAndMax` on the byte arm, so the range is carried unchanged — the
    # asymmetry `byte_processor.noise` records rather than an omission here.
    return plane.like(byte_processor.noise(plane.pixels, standard_deviation, rect))


def _interpolated_pixels(plane: Plane, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """The four `private getInterpolatedPixel(double,double,<array>)` overloads, gathered.

        ByteProcessor.java:972-985     `&255`, plain double arithmetic
        ShortProcessor.java:893-904    `&0xffff`, the same three lines
        FloatProcessor.java:847-877    **six NaN branches**, and a commented-out copy of
                                       the plain version above it at `:879-894`
        ColorProcessor.java:930-970    three channels, each rounded `+0.5`, then packed
                                       under a **forced `0xff000000`**

    Called with `xs`/`ys` already clamped by `resize` to `width-1.001`/`height-1.001`, which
    is what makes `offset+width+1` an in-bounds read; ij1 indexes the flat array and would
    wrap a row on the right edge without that clamp, so the 2-D indexing here is equivalent
    only because the clamp is the caller's.

    **The float arm's NaN rules are asymmetric and they decide a pixel.** A NaN corner is
    dropped in favour of its neighbour only when the fraction is on the *other* side of the
    midpoint (`>=0.5` for a missing left, `<0.5` for a missing right), so a NaN can still
    poison an interpolation from the near side. That is ij1's answer for a 32-bit image with
    holes in it, and the commented-out version beside it is the one that would not have been.

    **The RGB arm rounds and the grey arms do not.** Each channel gets `+0.5` *inside* this
    method and comes back an int, where the byte and short arms return a double their
    callers round. Same rounding in the end, one method earlier — and the packing then
    forces the alpha byte to 255, so a bilinear resize of an RGB image with a transparent
    pixel produces an opaque one. `Binner`'s RGB arm leaves alpha at **zero** through
    `createProcessor`, so the two commands disagree about the same byte.
    """
    return _interpolated_pixels_at(plane, xs[None, :], ys[:, None])


def _interpolated_pixels_at(plane: Plane, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """The same four overloads over **paired** coordinates, which is what a rotation has.

    `_interpolated_pixels` above gathers an outer product — `resize` and `scale` walk a
    destination row with one `xs` per column and one `ys` per row, so their coordinates
    separate. `rotate` does not: its `xs` and `ys` are both functions of both axes
    (`ByteProcessor.java:1085-1086`), so every destination pixel has its own pair.

    One arithmetic in two callers rather than two, because a second transcription of the
    float arm's six NaN branches is exactly the copy that drifts. The separable form is the
    broadcast of this one and `tests/test_rotator.py` asserts the two agree on a grid.
    """
    xbase = xs.astype(np.int64)                                 # `(int)x`
    ybase = ys.astype(np.int64)
    x_fraction = xs - xbase
    y_fraction = ys - ybase
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:930
        packed = plane.pixels.astype(np.int64)
        lower_left = packed[ybase, xbase]
        lower_right = packed[ybase, xbase + 1]
        upper_right = packed[ybase + 1, xbase + 1]
        upper_left = packed[ybase + 1, xbase]
        xf = x_fraction
        yf = y_fraction
        out = np.full(np.broadcast(xf, yf).shape, 0xFF000000, np.int64)   # :969
        for shift in (16, 8, 0):                                # r, g, b — :938-967
            mask = 0xFF << shift
            ul = ((upper_left & mask) >> shift).astype(np.float64)
            ur = ((upper_right & mask) >> shift).astype(np.float64)
            ll = ((lower_left & mask) >> shift).astype(np.float64)
            lr = ((lower_right & mask) >> shift).astype(np.float64)
            upper_average = ul + xf * (ur - ul)
            lower_average = ll + xf * (lr - ll)
            value = lower_average + yf * (upper_average - lower_average) + 0.5
            out |= (np.trunc(value).astype(np.int64) & 0xFF) << shift
        return out
    pixels = plane.pixels.astype(np.float64)
    ll = pixels[ybase, xbase]
    lr = pixels[ybase, xbase + 1]
    ur = pixels[ybase + 1, xbase + 1]
    ul = pixels[ybase + 1, xbase]
    xf = x_fraction
    yf = y_fraction
    if plane.image_type != GRAY32:                              # the two integer arms
        upper = ul + xf * (ur - ul)                             # ByteProcessor.java:982
        lower = ll + xf * (lr - ll)                             # :983
        return lower + yf * (upper - lower)                     # :984
    # FloatProcessor.java:857-876, in ij1's own branch order.
    #
    # **`errstate` and not a guard**: `np.where` evaluates both arms, so the arm ij1 skips is
    # still computed here — and `inf - inf` over a specimen that carries both infinities is
    # an `invalid value` warning about an answer nothing reads. Java computes the same
    # expression and signals nothing, so the warning is numpy's and not ij1's.
    with np.errstate(invalid="ignore"):
        upper_average = np.where(np.isnan(ul) & (xf >= 0.5), ur,                # :858-859
                                 np.where(np.isnan(ur) & (xf < 0.5), ul,        # :860-861
                                          ul + xf * (ur - ul)))                # :863
        lower_average = np.where(np.isnan(ll) & (xf >= 0.5), lr,                # :865-866
                                 np.where(np.isnan(lr) & (xf < 0.5), ll,        # :867-868
                                          ll + xf * (lr - ll)))                # :870
        return np.where(np.isnan(lower_average) & (yf >= 0.5), upper_average,   # :871-872
                        np.where(np.isnan(upper_average) & (yf < 0.5), lower_average,   # :873
                                 lower_average + yf * (upper_average - lower_average)))


def get_interpolated_pixel(plane: Plane, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """The **public** `getInterpolatedPixel(double,double)`, non-`BICUBIC` arm, four overrides.

        ByteProcessor.java:286-296     clamp, then the private bilinear on `byte[]`
        ShortProcessor.java:329-339    clamp, then the same on `short[]`
        FloatProcessor.java:357-367    clamp, then the same on `float[]`
        ColorProcessor.java:359-367    **not bilinear at all** — `(int)(x+0.5)`, clamped
                                        to the edges, then `getPixelValue(ix,iy)`

    The clamp is the whole of what the public method adds to `_interpolated_pixels_at`, and
    it is asymmetric on purpose: `x<0 -> 0` and `x>=width-1 -> width-1.001`, so the gather's
    `xbase+1` is in bounds at the right edge and the fraction there is 0.999 rather than 0.
    ij1 indexes one flat array and would read the first pixel of the *next row* without it.

    **The colour arm is a different method with the same name**, and this is the one place in
    the class where that matters: `ColorProcessor` overrides the public method with nearest
    neighbour and keeps its bilinear behind `getInterpolatedRGBPixel` below. A caller that
    wanted bilinear RGB and reached for this name would get rounding — which is exactly what
    `Slicer.getLine:626-628` avoids by asking the other method by name for its `rgb` arm, and
    what `getIrregularProfile:559-561` avoids in the same three lines.

    `xs`/`ys` broadcast against each other, as `_interpolated_pixels_at`'s do.
    """
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:360-366
        ix = np.clip((xs + 0.5).astype(np.int64), 0, plane.width - 1)
        iy = np.clip((ys + 0.5).astype(np.int64), 0, plane.height - 1)
        ix, iy = np.broadcast_arrays(ix, iy)
        return color_pixel_value(plane, ix, iy)
    x = np.clip(np.asarray(xs, dtype=np.float64), 0.0, plane.width - 1.001)
    y = np.clip(np.asarray(ys, dtype=np.float64), 0.0, plane.height - 1.001)
    return _interpolated_pixels_at(plane, x, y)


def color_pixel_value(plane: Plane, xs, ys) -> np.ndarray:
    """`ColorProcessor.getPixelValue(int,int)`, ColorProcessor.java:402-413 — **a brightness**.

        int c = pixels[y*width+x];
        int r = (c&0xff0000)>>16, g = (c&0xff00)>>8, b = c&0xff;
        if (weights!=null) return (float)(r*weights[0] + g*weights[1] + b*weights[2]);
        else return (float)(r*rWeight + g*gWeight + b*bWeight);

    **The javadoc above it says `g=(r+g+b)/3` and the statement does not.** `rWeight`,
    `gWeight` and `bWeight` are three `1d/3d` statics (`:26`), so the arithmetic is
    `r/3 + g/3 + b/3` — three divisions and two additions where the comment promises one
    division. The two are not the same `double`: (85, 86, 86) is 85.66666666666667 written
    ij1's way and 85.66666666666666 written the comment's, and the `(float)` narrowing that
    follows does **not** hide it for every triple. Transcribed as the statement.

    The weighted arm is the *Weighted RGB Conversions* option; `weights` is the per-instance
    override `setWeights` writes and nothing in this tree calls it, so the statics are the
    live path and their value is the one above. Split out of the caller because
    `get_interpolated_pixel`'s colour arm is the only thing in this module that reads a packed
    pixel as one number.
    """
    third = 1.0 / 3.0                                           # ColorProcessor.java:26
    packed = plane.pixels.astype(np.int64)[ys, xs]
    r = ((packed & 0xFF0000) >> 16).astype(np.float64)
    g = ((packed & 0xFF00) >> 8).astype(np.float64)
    b = (packed & 0xFF).astype(np.float64)
    return np.float32(r * third + g * third + b * third).astype(np.float64)


def get_interpolated_rgb_pixel(plane: Plane, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """`ColorProcessor.getInterpolatedRGBPixel`, ColorProcessor.java:918-927 — packed bilinear.

        if (width==1||height==1) return getPixel((int)x, (int)y);
        if (x<0.0) x = 0.0;  if (x>=width-1.0) x = width-1.001;
        if (y<0.0) y = 0.0;  if (y>=height-1.0) y = height-1.001;
        return getInterpolatedPixel(x, y, pixels);

    **The one-pixel guard is a different function and not a fast path.** `getPixel(int,int)`
    returns **0** outside the image (`ColorProcessor.java:186-190`) where the clamped arm
    below never leaves it, so a 1-wide image sampled at x = -0.4 answers 0 and a 2-wide one
    answers its first column. Only `Slicer` reaches this method in the pinned tree, and only
    on an RGB stack.

    Returns the packed `0xAARRGGBB` ints, alpha forced to `0xff` by `_interpolated_pixels_at`'s
    colour arm exactly as `:969` forces it.
    """
    x = np.asarray(xs, dtype=np.float64)
    y = np.asarray(ys, dtype=np.float64)
    if plane.width == 1 or plane.height == 1:                   # :919-920
        ix, iy = np.broadcast_arrays(x.astype(np.int64), y.astype(np.int64))
        inside = ((ix >= 0) & (ix < plane.width)
                  & (iy >= 0) & (iy < plane.height))            # ColorProcessor.java:186-190
        packed = plane.pixels.astype(np.int64)[np.clip(iy, 0, plane.height - 1),
                                               np.clip(ix, 0, plane.width - 1)]
        return np.where(inside, packed, 0)
    x = np.clip(x, 0.0, plane.width - 1.001)                    # :921-925
    y = np.clip(y, 0.0, plane.height - 1.001)
    return _interpolated_pixels_at(plane, x, y)


def get_interpolated_value(plane: Plane, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """`getInterpolatedValue(double,double)`, ImageProcessor.java:2005-2027 — **`final`**.

    One method for every pixel type, where `get_interpolated_pixel` above is four, and the
    three differences are the whole reason both exist:

    * it samples `getPixelValue`, so a **calibrated** 8- or 16-bit image is interpolated in
      its calibrated units and an RGB one in its brightness — where the other method reads
      the stored number;
    * it returns **0.0** outside the image instead of clamping (`:2009-2013`), and a band one
      pixel wide around the edge goes through `getInterpolatedEdgeValue` (`:2072-2084`), whose
      `getEdgeValue` clamps the *index* rather than the coordinate;
    * the `BICUBIC` fork is `useBicubic` (`:2006`), a `private static` (`:75`) whose **only**
      writer is `ImageProcessor.setUseBicubic` (`:2853`) and which nothing in the pinned tree
      calls — so it is Java's `false` on every path that reaches here, and absent rather than
      refused. Stated as the threshold rather than as *"cannot fire"*: the input that would
      kill a mutant deleting the fork is a caller of that setter, and there is none.

    The fraction floor at `:2018-2019` (`if (xFraction<0.0) xFraction = 0.0`) is reachable
    only from the edge arm's caller: `(int)x` truncates toward zero, so `x = -0.4` gives
    `xbase = 0` and a fraction of **-0.4**, and the floor is what keeps a sample outside the
    left edge from extrapolating backwards off the first two columns.

    `Slicer.getLine:631` is the only caller in this tree, on 32-bit stacks alone.
    """
    x = np.asarray(xs, dtype=np.float64)
    y = np.asarray(ys, dtype=np.float64)
    x, y = np.broadcast_arrays(x, y)
    edge = ((x < 0.0) | (x >= plane.width - 1.0)
            | (y < 0.0) | (y >= plane.height - 1.0))            # :2009
    outside = ((x < -1.0) | (x >= plane.width)
               | (y < -1.0) | (y >= plane.height))              # :2010-2011
    xbase = x.astype(np.int64)                                  # :2014-2015
    ybase = y.astype(np.int64)
    x_fraction = np.maximum(x - xbase, 0.0)                     # :2016-2019
    y_fraction = np.maximum(y - ybase, 0.0)

    # **Both arms are evaluated and ij1 takes one**, which is `np.where`'s cost and is safe
    # here for a reason worth writing down rather than assuming: the interior arm's corners
    # are in bounds wherever `edge` is false, and the clamped arm's are in bounds everywhere,
    # so neither gather can reach `getPixelValue`'s out-of-bounds answer. That answer is
    # `Float.NaN` for three of the four processors (`ByteProcessor.java:319-320`) and **not**
    # the 0.0 a reader expects from the javadoc — so a version of this that guarded instead of
    # clamping would have had a NaN to decide about. Clamping is what ij1 does; the NaN is
    # unreachable from this method and is named so the next caller knows it is there.
    clamped_x = np.clip(xbase, 0, plane.width - 1)              # getEdgeValue, :2086-2093
    clamped_x1 = np.clip(xbase + 1, 0, plane.width - 1)
    clamped_y = np.clip(ybase, 0, plane.height - 1)
    clamped_y1 = np.clip(ybase + 1, 0, plane.height - 1)
    interior_x = np.clip(xbase, 0, plane.width - 2)
    interior_y = np.clip(ybase, 0, plane.height - 2)

    def bilinear(gx, gx1, gy, gy1):
        lower_left = _pixel_value(plane, gx, gy)                # :2020-2023
        lower_right = _pixel_value(plane, gx1, gy)
        upper_right = _pixel_value(plane, gx1, gy1)
        upper_left = _pixel_value(plane, gx, gy1)
        upper = upper_left + x_fraction * (upper_right - upper_left)      # :2024
        lower = lower_left + x_fraction * (lower_right - lower_left)      # :2025
        return lower + y_fraction * (upper - lower)             # :2026

    return np.where(outside, 0.0,                               # :2011
                    np.where(edge,
                             bilinear(clamped_x, clamped_x1, clamped_y, clamped_y1),
                             bilinear(interior_x, interior_x + 1,
                                      interior_y, interior_y + 1)))


def _pixel_value(plane: Plane, xs, ys) -> np.ndarray:
    """`getPixelValue(int,int)`, in bounds — the four overrides `getInterpolatedValue` samples.

        ByteProcessor.java:313-321     `cTable==null ? value&0xff : cTable[value&0xff]`
        ShortProcessor.java:396-404    the same over `&0xffff`
        FloatProcessor.java:395-400    the float itself
        ColorProcessor.java:402-413    the brightness — `color_pixel_value` above

    The bounds test is the caller's, for the reason `get_interpolated_value` writes down: the
    only two gathers in this tree are already inside the image. `c_table` is `Plane`'s field
    for `setCalibrationTable`, so a density-calibrated 8- or 16-bit image is interpolated in
    its own units — which is the difference between this and `_interpolated_pixels_at` that
    decides a *value* rather than a rounding.
    """
    if plane.image_type == COLOR_RGB:
        return color_pixel_value(plane, xs, ys)
    raw = plane.pixels[ys, xs]
    if plane.image_type == GRAY32:
        return raw.astype(np.float64)
    if plane.c_table is None:
        return raw.astype(np.float64)
    return np.asarray(plane.c_table, dtype=np.float64)[raw.astype(np.int64)]


def pixel_values(plane: Plane) -> np.ndarray:
    """`getPixelValue(x, y)` over the **whole** plane, in float32 — the same four overrides.

    `_pixel_value` above is the gather `get_interpolated_value`'s two callers want; this is
    the array, for a loop that visits every pixel exactly once and would otherwise build a
    `w*h` index array to do the same work. Three modules had spelled the array form
    separately before [#494](https://github.com/aseeber/PyFiji/issues/494) —
    `xy_coordinates.pixel_values`, `line_graph_analyzer.pixel_values` and
    `maximum_finder._pixel_values`, the third of which omits the `c_table` arm its own row
    cannot reach — and `ij1/text_encoder.py` would have been the fourth. The first two now
    delegate here and keep their names, because `tests/test_xy_coordinates.py`'s mutation
    fixture rebinds the row module's global and that is the seam it is aimed at.

    **float32 is the load-bearing narrowing.** ij1's method returns a `float` and every
    caller widens it back — to compare against a background (`XYWriter:116`), to compare
    against a threshold (`LineGraphAnalyzer:65`), or to hand to `IJ.d2s`
    (`TextEncoder:43`). A float64 array would carry a value ij1 never held, and the third of
    those is the one where it reaches a *file*: `r/3+g/3+b/3` on an RGB pixel is computed in
    double and cast to float before `d2s` sees it.
    """
    # Imported here and not at the head for the reason every other `float_processor` call in
    # this module is (`:115`, `:476`, `:509`): `float_processor` imports `image_processor`.
    from pyfiji.ij1.float_processor import java_float

    if plane.image_type == COLOR_RGB:
        height, width = plane.pixels.shape
        xs, ys = np.meshgrid(np.arange(width), np.arange(height))
        return java_float(color_pixel_value(plane, xs, ys))      # ColorProcessor.java:402-413
    if plane.image_type == GRAY32:                               # FloatProcessor.java:395-400
        return java_float(plane.pixels)
    if plane.c_table is None:                                    # ByteProcessor.java:313-321
        return java_float(plane.pixels)                          # ShortProcessor.java:396-404
    table = np.asarray(plane.c_table, dtype=np.float64)
    return java_float(table[np.asarray(plane.pixels, dtype=np.int64)])


def get_line(plane: Plane, x1: float, y1: float, x2: float, y2: float,
             interpolate: bool = False) -> np.ndarray:
    """`getLine(double,double,double,double)`, ImageProcessor.java:1116-1139.

        int n = (int)Math.round(Math.sqrt(dx*dx + dy*dy));
        double xinc = n>0?dx/n:0;
        double yinc = n>0?dy/n:0;
        double[] data = new double[n+1];

    **`n+1` samples, not `n`**, so a line from `(0,row)` to `(width-1,row)` returns
    `width` values and `xinc` is exactly 1.0 — the whole row, once, with no resampling.
    That is `SurfacePlotter.makeSurfacePlot:216`'s call and it is why the plot's silhouette
    is the resized selection's own pixels rather than an interpolation of them.

    **`interpolate` is a processor field and it DOES survive a resize**, which is the one
    thing about this method a reading gets wrong. `ByteProcessor.createProcessor:141` is
    `ip2.setInterpolationMethod(interpolationMethod)` and `setInterpolationMethod:1004`
    sets `interpolate` with it, so `SurfacePlotter:144`'s `setInterpolate(!oneToOne)`
    reaches the processor `:145` returns and `:216` takes the **interpolated** arm at
    `:1126-1130` on the shipped default. Measured rather than read:
    `docs/wayfinder/surface-plotter-reference.tsv`'s `line` group records both arms on one
    processor, and `resize_flag` records `true` on both sides of a resize.

    **And the two arms agree on every axis-aligned line**, which is why the mistake is
    invisible in the pixels: `(0,row)` to `(width-1,row)` makes `xinc` exactly 1.0 and
    `yinc` exactly 0, so every sample lands on an integer coordinate where the bilinear
    gather is the pixel itself. The reference's `row0`, `row3` and `point` cases are
    identical cell for cell and its `diag` case is not.

    ADR 0007's `Plane` has no such field, so this is a parameter and the caller supplies
    what `setInterpolate` last put on the processor.

    Returns a `float64` array, which is ij1's `double[]`.
    """
    dx = float(x2) - float(x1)                                   # :1117
    dy = float(y2) - float(y1)                                   # :1118
    n = image_plus.java_round_to_int(math.sqrt(dx * dx + dy * dy))   # :1119
    x_inc = dx / n if n > 0 else 0.0                             # :1120
    y_inc = dy / n if n > 0 else 0.0                             # :1121
    # **Whole-pixel steps inside the image** — `SurfacePlotter:216`'s row, `xinc` exactly 1.0
    # and `yinc` exactly 0. Every sample is an integer coordinate, so the running sum is the
    # integers themselves, both fractions of `getInterpolatedValue:2016-2019` are 0.0 and
    # `lower_left + 0.0*(...)` is `lower_left`: the interpolated arm is the plain gather.
    # Held to integer pixels and a finite `c_table`, where `0.0*NaN` could not be a 0.
    if (interpolate and plane.pixels.dtype.kind in "iu"
            and x_inc in (-1.0, 0.0, 1.0) and y_inc in (-1.0, 0.0, 1.0)
            and float(x1).is_integer() and float(y1).is_integer()
            and 0.0 <= min(x1, x1 + n * x_inc) and max(x1, x1 + n * x_inc) <= plane.width - 1
            and 0.0 <= min(y1, y1 + n * y_inc) and max(y1, y1 + n * y_inc) <= plane.height - 1
            and (plane.c_table is None or np.isfinite(plane.c_table).all())):
        steps = np.arange(n + 1, dtype=np.int64)
        return np.asarray(_pixel_value(plane, int(x1) + int(x_inc) * steps,
                                       int(y1) + int(y_inc) * steps),
                          dtype=np.float64) + 0.0          # `+ 0.0`: a -0.0 would come back 0.0
    # **`rx += xinc` is a running sum and not `x1 + i*xinc`** (`:1128-1129`,
    # `:1134-1135`), and the two part company in the last bits: the reference's `diag`
    # case is `128.24489795918385` accumulated and `128.2448979591838` multiplied, and its
    # last sample is `45.99999999999994` rather than `46.0`. `np.cumsum` over
    # `[x1, xinc, xinc, …]` is the same sequence of additions in the same order.
    rx = np.cumsum(np.concatenate(([float(x1)],                  # :1123, :1128
                                   np.full(n, x_inc, dtype=np.float64))))
    ry = np.cumsum(np.concatenate(([float(y1)],                  # :1124, :1129
                                   np.full(n, y_inc, dtype=np.float64))))
    if interpolate:                                              # :1125-1130
        return np.asarray(get_interpolated_value(plane, rx, ry), dtype=np.float64)
    # `getPixelValue((int)Math.round(rx), (int)Math.round(ry))`, :1133 — `Math.round` of a
    # double is a floor of `x+0.5`, which `image_plus.java_round_to_int` is.
    xs = image_plus.java_round_to_int_array(rx).astype(np.int64)
    ys = image_plus.java_round_to_int_array(ry).astype(np.int64)
    # **`getPixelValue` answers 0 outside the image** — the `else return 0f` all four
    # overrides carry (`ByteProcessor.java:313-321` and its three twins) — where
    # `_pixel_value` below leaves the bounds test to its caller. Unreachable from
    # `SurfacePlotter:216`, whose endpoints are the processor's own corners; transcribed
    # because a diagonal `getLine` from any other caller would round off the edge.
    inside = (xs >= 0) & (xs < plane.width) & (ys >= 0) & (ys < plane.height)
    values = np.zeros(xs.shape, dtype=np.float64)
    if inside.any():
        values[inside] = np.asarray(_pixel_value(plane, xs[inside], ys[inside]),
                                    dtype=np.float64)
    return values


def put_column(plane: Plane, x: int, y: int, data, length: int) -> Plane:
    """`putColumn(int,int,int[],int)`, ImageProcessor.java:1187-1190 — `putPixel` down a
    column, `length` times.

        for (int i=0; i<length; i++)
            putPixel(x, y++, data[i]);

    So the **guard and the clamp are `putPixel`'s**, per type, and neither is in this
    method: `ByteProcessor.putPixel:375-381` drops a write outside the image and clamps the
    value to 0..255, `ShortProcessor.putPixel:360-366` to 0..65535. A column that starts
    above the top or runs past the bottom is therefore silently trimmed rather than
    throwing, which `SurfacePlotter.makeSurfacePlot:193` relies on for neither end — its
    `base-(int)(yinc2*col+0.5)` is 1..91 on a 346-row strip — but which is the reason this
    is `putPixel` in a loop and not a slice assignment.

    The `float[]` overload (`:1194-1197`) goes through `setf` instead and is not here: no
    caller passes floats.

    Mutates in place and returns the plane, which is `copy_bits`' contract.
    """
    values = np.asarray(data)
    rows = int(length)
    top = max(0, -int(y))                                        # the dropped prefix
    bottom = min(rows, plane.height - int(y))                    # and the dropped suffix
    if bottom <= top:
        return plane
    column = values[top:bottom]
    if plane.image_type in (GRAY8, COLOR_256):                   # ByteProcessor.java:378
        column = np.clip(column, 0, 255)
    elif plane.image_type == GRAY16:                             # ShortProcessor.java:363
        column = np.clip(column, 0, 65535)
    if 0 <= int(x) < plane.width:                                # `putPixel`'s x guard
        plane.pixels[int(y) + top:int(y) + bottom, int(x)] = column.astype(
            plane.pixels.dtype)
    return plane


def resize_linearly(plane: Plane, dst_width: int, dst_height: int) -> Plane:
    """`ImageProcessor.resizeLinearly(int,int)`, `ImageProcessor.java:2346-2382` — and
    `ColorProcessor.resize:978-985`'s three-channel delegation.

    Resizes a one-pixel-wide or one-pixel-high image with linear interpolation by rotating
    a 1×N column left (`rotateLeft`), converting to float32, linearly resampling row 0 to
    `width2` and replicating it across `height2` rows, converting back (`convertToByte(false)`
    or `convertToShort(false)`), and rotating right (`rotateRight`) if rotated.

    **Ignores `roi`**, matching ij1 (`:2348-2363` reads `width1 = ip1.getWidth()` and row 0
    across the whole plane). For `COLOR_RGB`, `ColorProcessor.resize:978-985` splits channels
    1..3, calls `resizeLinearly` on each `ByteProcessor`, and installs them via `setChannel`
    into a fresh `ColorProcessor` whose alpha byte stays 0.
    """
    from pyfiji.ij1 import color_processor, float_processor

    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:978-985
        out = np.zeros((dst_height, dst_width), dtype=np.uint32)
        for ch in (1, 2, 3):
            ch_plane = Plane(color_processor.get_channel(plane, ch), GRAY8)
            resized = resize_linearly(ch_plane, dst_width, dst_height)
            out = color_processor.set_channel(out, ch, resized.pixels)
        return Plane(out, COLOR_RGB)

    bit_depth = plane.bit_depth                                 # :2347
    ip1 = plane                                                 # :2348
    rotate_flag = plane.width == 1                              # :2349
    w2, h2 = dst_width, dst_height
    if rotate_flag:                                             # :2350-2355
        ip1 = ip1.like(np.ascontiguousarray(np.rot90(ip1.pixels, k=1)))
        w2, h2 = h2, w2
    ip1 = convert_to_float(ip1)                                 # :2356
    width1 = ip1.width                                          # :2357
    ip2 = ip1.create_processor(w2, h2)                          # :2359
    row1 = ip1.pixels[0, :].astype(np.float64)                  # :2363
    with np.errstate(divide="ignore", invalid="ignore"):
        scale_f = np.float64(width1 - 1) / np.float64(w2 - 1)   # :2360
        xs = np.arange(w2, dtype=np.float64)
        prod = xs * scale_f
        x1 = float_processor.java_int(prod)                     # :2366
        x2 = np.where(x1 + 1 == width1, width1 - 1, x1 + 1)     # :2367-2368
        fraction = prod - x1                                    # :2369
        data2 = float_processor.java_float(                     # :2371
            (1.0 - fraction) * row1[x1] + fraction * row1[x2])
    ip2.pixels[:, :] = data2[None, :]                           # :2373-2374
    if bit_depth == 8:                                          # :2375-2376
        ip2 = convert_to_byte(ip2, False)
    elif bit_depth == 16:                                       # :2377-2378
        ip2 = convert_to_short(ip2, False)
    if rotate_flag:                                             # :2379-2380
        ip2 = ip2.like(np.ascontiguousarray(np.rot90(ip2.pixels, k=-1)))
    return ip2


def resize(plane: Plane, dst_width: int, dst_height: int, rect=None,
           method: int = NONE, background: float | None = None) -> Plane:
    """`resize(int,int)`, the abstract declared at `:2300` and **four overrides**.

        ByteProcessor.java:990-1049    `(byte)((int)(v+0.5)&255)` on bilinear, clamped 0..255 on bicubic
        ShortProcessor.java:907-965    `(short)(v+0.5)` on bilinear, clamped 0..65535 on bicubic
        FloatProcessor.java:897-952    `(float)v`
        ColorProcessor.java:975-1027   `filterRGB(RGB_RESIZE)` on bicubic, `resizeLinearly` per channel on 1×N/N×1

    One function over `Plane` rather than four, on `crop`'s reason: three of the bodies are
    the same eleven lines with a different cast at the end, and the fourth is spelled
    differently for the same coordinates. What genuinely differs is transcribed below.

    THE CENTRE NUDGE, WHICH IS A QUARTER OF A DESTINATION PIXEL
    ==========================================================
        if (interpolationMethod!=NONE) {
            if (dstWidth!=width) dstCenterX+=xScale/4.0;
            if (dstHeight!=height) dstCenterY+=yScale/4.0;
        }

    `xScale` is destination-over-source, so `xScale/4` is a quarter of a *destination* pixel
    expressed in destination units — and the guard is against the **image** width, not the
    ROI's. So resizing a 16-wide selection of a 64-wide image to 16 px still takes the
    nudge, because `dstWidth != width`; resizing the *whole* 16-wide image to 16 px does
    not. Same numbers, different answer, decided by a term that is not in the arithmetic.

    **`ColorProcessor` tests `==BILINEAR` where the other three test `!=NONE`** (`:996`),
    and delegates `BICUBIC` to `filterRGB(RGB_RESIZE)` (`:986-987`), which runs three
    `ByteProcessor.resize` calls and repacks with forced `0xff000000` alpha (`:779-782`).
    """
    x, y, roi_width, roi_height = set_roi(plane, rect)
    if roi_width == dst_width and roi_height == dst_height:     # :898-899 and its three twins
        return crop(plane, rect)
    if (plane.width == 1 or plane.height == 1) and method != NONE:              # :900-901
        return resize_linearly(plane, dst_width, dst_height)
    if plane.image_type == COLOR_RGB and method == BICUBIC:     # ColorProcessor.java:986-987
        from pyfiji.ij1 import color_processor
        packed = color_processor.filter_rgb(
            plane.pixels, color_processor.RGB_RESIZE, dst_width,
            roi=(x, y, roi_width, roi_height), arg2=dst_height,
            method=BICUBIC, background=background)
        return Plane(packed, COLOR_RGB)
    src_center_x = x + roi_width / 2.0                          # :902-903
    src_center_y = y + roi_height / 2.0
    dst_center_x = dst_width / 2.0                              # :904-905
    dst_center_y = dst_height / 2.0
    x_scale = dst_width / roi_width                             # :906-907
    y_scale = dst_height / roi_height
    # :908-911, and `:996` for the RGB spelling of the same test.
    nudged = (method == BILINEAR if plane.image_type == COLOR_RGB   # ColorProcessor.java:996
              else method != NONE)                                 # :908 in the other three
    if nudged:
        if dst_width != plane.width:
            dst_center_x += x_scale / 4.0
        if dst_height != plane.height:
            dst_center_y += y_scale / 4.0
    out = plane.create_processor(dst_width, dst_height)          # :913
    xs = (np.arange(dst_width, dtype=np.float64) - dst_center_x) / x_scale + src_center_x
    ys = (np.arange(dst_height, dtype=np.float64) - dst_center_y) / y_scale + src_center_y
    if method == BICUBIC:                                       # ByteProcessor:1010-1023
        values = get_bicubic_interpolated_pixel(
            plane, xs[None, :], ys[:, None], background_value(plane, background))
        out.pixels[:, :] = _rotate_bicubic_cast(plane, values).astype(out.pixels.dtype)
        return out
    if method == BILINEAR:                                      # :933-943
        x_limit, x_limit2 = plane.width - 1.0, plane.width - 1.001
        y_limit, y_limit2 = plane.height - 1.0, plane.height - 1.001
        xs = np.where(xs < 0.0, 0.0, np.where(xs >= x_limit, x_limit2, xs))
        ys = np.where(ys < 0.0, 0.0, np.where(ys >= y_limit, y_limit2, ys))
        values = _interpolated_pixels(plane, xs, ys)
        if plane.image_type == COLOR_RGB:
            out.pixels[:, :] = values.astype(np.uint32)          # :1017
        elif plane.image_type == GRAY32:
            out.pixels[:, :] = values.astype(np.float32)         # :944
        elif plane.image_type == GRAY16:
            # `(short)(v+0.5)` — truncation toward zero and then the low 16 bits, with no
            # clamp. Unreachable from a bilinear interpolation of in-range samples, and
            # transcribed as the cast rather than as the clamp a reader would add (`:958`).
            out.pixels[:, :] = (np.trunc(values + 0.5).astype(np.int64)
                                & 0xFFFF).astype(np.uint16)
        else:
            # `(byte)((int)(v+0.5)&255)` — **the mask is ij1's and the clamp is only on the
            # bicubic arm** (`:1017-1019` clamps, `:1042` masks). Same reasoning: an
            # interpolation of 0..255 samples cannot leave the range, so the two spellings
            # never disagree here and the one in the source is the one written down.
            out.pixels[:, :] = (np.trunc(values + 0.5).astype(np.int64)
                                & 0xFF).astype(np.uint8)
        return out
    # `pixels2[index2++] = pixels[index1+(int)xs]` (`:946`, `:1044`, `:963`, `:1019`) — the
    # nearest sample by **truncation**, with no clamp on either axis. ij1 reads the flat
    # array, so a coordinate off the right edge would wrap into the next row; with the ROI
    # inside the image, `xs` runs `[roiX, roiX+roiWidth)` and cannot, which is why the 2-D
    # read here is the same statement.
    out.pixels[:, :] = plane.pixels[ys.astype(np.int64)[:, None],
                                    xs.astype(np.int64)[None, :]]
    return out


def resize_averaging(plane: Plane, dst_width: int, dst_height: int,
                     use_averaging: bool, rect=None, method: int = NONE) -> Plane:
    """`resize(int,int,boolean)`, `:2318-2343` — *Author: Michael Schmid*.

        Rectangle r = getRoi();
        if ((dstWidth>=r.width && dstHeight>=r.height) || !useAverging)
            return resize(dstWidth, dstHeight);   //upsizing or downsizing without averaging
        else {
            ImageProcessor ip2 = createProcessor(dstWidth, dstHeight);
            for (int channelNumber=0; channelNumber<getNChannels(); channelNumber++) {
                fp = toFloat(channelNumber, fp);
                fp.setInterpolationMethod(interpolationMethod);
                fp.setRoi(getRoi());
                FloatProcessor fp2 = fp.downsize(dstWidth, dstHeight, msg);
                ip2.setPixels(channelNumber, fp2);
            }
            return ip2;
        }

    **The guard is `>=` on both axes at once**, so an image that shrinks in x and grows in y
    takes the averaging arm and `FloatProcessor.downsize` then does the growing half with an
    ordinary `resize`. And it is the ROI's dimensions on the left of the comparison and the
    *image's* inside `resize`'s centre nudge — the same asymmetry `resize` above records.

    **Everything goes through float, one channel at a time, and the display range travels
    with it.** `to_float` fixes the float copy's range at the source's, `create_processor`
    carries that range into every intermediate, and `set_pixels` puts it back — so a 16-bit
    averaging downsize comes out with the *source's* display range and not a rescan of the
    result, and an RGB one comes out with no range set at all because
    `ColorProcessor.setPixels` has no `setMinAndMax`. Nothing here spells any of that: it is
    what those three transcriptions already do, and `tests/test_resizer.py` pins it.

    `showStatus`/`showProgress` (`:2328-2340`) are the progress bar, which is `IJ` here and
    is left to the caller — `StackProcessor.resize` is the one that reports.
    """
    from pyfiji.ij1 import float_processor

    x, y, roi_width, roi_height = set_roi(plane, rect)
    if (dst_width >= roi_width and dst_height >= roi_height) or not use_averaging:   # :2322
        return resize(plane, dst_width, dst_height, rect, method)                    # :2323
    out = plane.create_processor(dst_width, dst_height)          # :2325
    fp = None
    for channel in range(get_n_channels(plane)):                # :2331
        fp = to_float(plane, channel, fp)                       # :2332
        fp2 = float_processor.downsize(fp, dst_width, dst_height,                     # :2336
                                       (x, y, roi_width, roi_height), method)
        out = set_pixels(out, channel, fp2)                     # :2337
    return out


#: `ByteProcessor.java:18` and `ColorProcessor.java:17` — `bgColor`'s two field
#: initialisers, *"white"* in both files and a different number in each. Read by
#: `scale` below as the value an untouched processor fills an unreachable pixel with,
#: and by nothing else here; the short and float arms have no such field and use their
#: **display-range minimum** instead, which is the whole of that function's third
#: paragraph.
BYTE_BACKGROUND = 255
RGB_BACKGROUND = 0xFFFFFFFF


def scale(plane: Plane, x_scale: float, y_scale: float, rect=None,
          method: int = NONE, background: float | None = None) -> Plane:
    """`scale(double,double)`, the abstract declared at `:2295` and **four overrides**.

        ByteProcessor.java:899-969     `(byte)((int)(v+0.5)&255)`, fills with `bgColor`
        ShortProcessor.java:823-888    `(short)(v+0.5)`,           fills with `getMin()`
        FloatProcessor.java:781-844    `(float)v`,                 fills with `getMin()`
        ColorProcessor.java:840-896    the packed interpolation,   fills with `bgColor`

    **This is not `resize`, and `Image ▸ Scale...` reaches this one.** `resize` gathers a
    source rectangle into a *new* processor of the destination's size; this writes back
    into the processor it was given, at the same size, over the rectangle the selection
    names — so a scale of 0.5 leaves a half-size picture sitting in the old selection with
    the rest of that rectangle filled in. Which of the two a click takes is decided by the
    `Create new window` checkbox and by nothing else (`Scaler.java:172`,
    [#379](https://github.com/aseeber/PyFiji/issues/379)), and under macro options that
    checkbox reads **false** — so the arm `docs/wayfinder/command-effects.tsv:216`
    recorded is this function and the arm a click takes is `resize`.

    THE FILL IS THE ONE LINE THE FOUR FILES DO NOT SHARE
    ====================================================
    Twenty lines are common to all four. The pixel that the source cannot supply is not:

        ByteProcessor.java:957     pixels[index1++] = (byte)bgColor;
        ColorProcessor.java:882    pixels[index1++] = bgColor;
        ShortProcessor.java:876    pixels[index1++] = min2;      // (short)getMin()
        FloatProcessor.java:832    pixels[index1++] = (float)getMin();

    So a shrink of an 8-bit selection pads with a **background colour** — 255 until
    something sets it — and a shrink of a 16-bit or 32-bit one pads with **the bottom of
    the display range**, which is not a background at all and is not even a property of
    the pixels: it is what the contrast slider is showing. Two of the four types answer a
    question the other two were never asked.

    **`bgColorSet` is the byte arm's fifth field and `Image ▸ Scale...` can never leave it
    false.** `:903` is `if (!bgColorSet && isInvertedLut()) bgColor = 0;` — an inverted
    LUT pads with black rather than white — and `Scaler.java:55` calls
    `ip.setBackgroundValue(bgValue)` on *every* run, including the runs where `bgValue` is
    the `0.0` that `fillWithBackground` being unticked produces. Setting it to zero still
    sets it, so the inverted-LUT rule is dead from this row and reachable only from a
    script. `background=None` here is the unset field; passing a number is the setter.

    THE BICUBIC ARM
    ===============
    `BICUBIC` runs `getBicubicInterpolatedPixel` (`:2032-2048`) over every destination pixel
    in `[xmin..xmax, ymin..ymax]` without the `checkCoordinates` background shortcut; pixels
    outside `[-1, width) × [-1, height)` fall through `getBilinearInterpolatedPixel`
    (`:2050-2059`) to `ip2.getBackgroundValue()`. Only `ByteProcessor.scale:925` sets
    `ip2.setBackgroundValue(getBackgroundValue())` — `ShortProcessor.scale:846` and
    `FloatProcessor.scale:805` leave `ip2`'s edge background at `0.0`. `ColorProcessor`
    takes `filterRGB(RGB_SCALE)` (`:841-844`, `:760-767`), which delegates to three
    `ByteProcessor`s and repacks with forced `0xff000000` alpha.

    WHAT THE LOOP DOES THAT ITS STATEMENTS DO NOT SAY
    =================================================
    **1. The destination rectangle grows only when *both* factors exceed 1** (`:905`).
    `1.5 x 0.5` takes the `else` and writes inside the selection; `1.5 x 1.5` re-centres a
    larger box on the selection's centre and clamps it to the image. So the command that
    enlarges a selection in one axis writes fewer pixels than the one that enlarges it in
    two, and the test is a conjunction rather than a per-axis choice.

    **2. `ys` is clamped and `ysi` is not, two statements apart** (`:947-952`). `ysi` is
    the truncation taken *before* the clamp and it is what the `checkCoordinates` test
    reads; `index2` is `width*(int)ys` taken *after* it. A row whose source lies above the
    image therefore tests as out of range and, had it not been caught, would have read the
    clamped row instead. The x axis is the mirror image and worse: `xsi` is never clamped
    at all outside the `BILINEAR` branch, so the nearest-neighbour read is
    `pixels2[width*ysi_clamped + xsi]` — a **flat** index, transcribed flat here, which is
    why a coordinate off the right edge wraps into the next row rather than failing.
    Nothing this command can produce reaches that (see `checkCoordinates` below), and the
    spelling is ij1's rather than a 2-D read that would quietly disagree if it ever did.

    **3. `checkCoordinates` is `(xScale<1.0) || (yScale<1.0)`** (`:927`), so an
    enlargement never fills anything and a shrink in either axis guards both. That is what
    keeps the unclamped `xsi` in bounds: the only factors that can drive a source
    coordinate outside the selection are the ones that turn the guard on.

    **4. The source is a copy and `Scaler` hands it the snapshot.** `getPixelsCopy()`
    (`ByteProcessor.java:401-410`) returns the **snapshot array itself**, and clears
    `snapshotCopyMode` as it goes, when one has been taken and the flag is set — which is
    exactly the three lines `Scaler.scale` wraps this call in (`:204-208`). It saves an
    allocation and changes no pixel, because the snapshot was taken on the statement
    before. `Plane` is frozen, so the copy here is the returned array and the source is
    the plane that came in.
    """
    from pyfiji.ij1 import color_processor, float_processor, rank_filters

    x, y, roi_width, roi_height = set_roi(plane, rect)
    if plane.image_type == COLOR_RGB and method == BICUBIC:     # ColorProcessor.java:841
        return color_processor.scale_rgb_bicubic(
            plane, x_scale, y_scale, (x, y, roi_width, roi_height), background)
    x_center = x + roi_width / 2.0                              # :900
    y_center = y + roi_height / 2.0                             # :901
    bg_color = background
    if plane.image_type in (GRAY8, COLOR_256):                  # ByteProcessor.java:903
        if bg_color is None and rank_filters.is_inverted_lut(plane):
            bg_color = 0
    if x_scale > 1.0 and y_scale > 1.0:                         # :905
        xmin = int(float_processor.java_int(x_center - (x_center - x) * x_scale))   # :907
        if xmin < 0:                                            # :908
            xmin = 0
        xmax = xmin + int(float_processor.java_int(roi_width * x_scale)) - 1        # :909
        if xmax >= plane.width:                                 # :910
            xmax = plane.width - 1
        ymin = int(float_processor.java_int(y_center - (y_center - y) * y_scale))   # :911
        if ymin < 0:                                            # :912
            ymin = 0
        ymax = ymin + int(float_processor.java_int(roi_height * y_scale)) - 1       # :913
        if ymax >= plane.height:                                # :914
            ymax = plane.height - 1
    else:                                                       # :915-920
        xmin, xmax = x, x + roi_width - 1
        ymin, ymax = y, y + roi_height - 1
    out_pixels = plane.pixels.copy()             # `pixels`, which ij1 writes in place
    if xmax < xmin or ymax < ymin:
        # A selection wholly outside the image is `0,0,0,0` (`set_roi`), so `xmax` is
        # `-1` and ij1's `for (x=xmin; x<=xmax; x++)` never enters. Written out because
        # the vectorised form below would otherwise index an empty rectangle.
        return plane.like(out_pixels)
    ys = (np.arange(ymin, ymax + 1, dtype=np.float64) - y_center) / y_scale + y_center
    xs = (np.arange(xmin, xmax + 1, dtype=np.float64) - x_center) / x_scale + x_center
    if method == BICUBIC:                                       # :930-942
        edge_bg = (float(BYTE_BACKGROUND if bg_color is None else bg_color)
                   if plane.image_type in (GRAY8, COLOR_256) else 0.0)
        values = get_bicubic_interpolated_pixel(plane, xs[None, :], ys[:, None], edge_bg)
        out_pixels[ymin:ymax + 1, xmin:xmax + 1] = _rotate_bicubic_cast(
            plane, values).astype(out_pixels.dtype)
        return plane.like(out_pixels)
    ysi = np.trunc(ys).astype(np.int64)                         # :948, before the clamp
    xsi = np.trunc(xs).astype(np.int64)                         # :955, never clamped
    x_limit, x_limit2 = plane.width - 1.0, plane.width - 1.001         # :944
    y_limit, y_limit2 = plane.height - 1.0, plane.height - 1.001       # :945
    ys = np.where(ys < 0.0, 0.0, np.where(ys >= y_limit, y_limit2, ys))   # :949-950
    # **`checkCoordinates` decides what is *read*, not only what is written** (`:956`), and
    # that is why this is computed before the gather rather than applied after it. ij1's
    # test is the `if` and the read is its `else`, so a destination pixel whose source lies
    # outside the selection is never fetched — and for a shrink it cannot be, because `xsi`
    # is the unclamped truncation and runs off both ends of the array. Masking a gather that
    # had already happened would be an `IndexError` where ij1 has a background pixel.
    check_coordinates = x_scale < 1.0 or y_scale < 1.0          # :927
    outside = (((xsi < xmin) | (xsi > xmax))[None, :]           # :956
               | ((ysi < ymin) | (ysi > ymax))[:, None]) if check_coordinates else None
    if outside is not None and outside.all():
        # **Every destination pixel is background and ij1 never interpolates anything.**
        # Written out because it is the only way a one-pixel-high image survives a
        # `BILINEAR` scale: the gather below reads `pixels[offset+width+1]` off the end of
        # a 1xN array and ij1 throws `ArrayIndexOutOfBoundsException` for it — measured, on
        # every `THREW` row of `docs/wayfinder/scaler-reference.tsv`, which
        # `tests/test_scaler.py` counts off that file rather than restating here. A shrink
        # small enough to put
        # every source coordinate outside the selection takes ij1's `if` on every pixel and
        # so never reaches the read at all, and a vectorised gather that ran anyway would
        # raise where ij1 answers.
        out_pixels[ymin:ymax + 1, xmin:xmax + 1] = _scale_background(plane, bg_color)
        return plane.like(out_pixels)
    if method == BILINEAR:                                      # :959
        xs_clamped = np.where(xs < 0.0, 0.0, np.where(xs >= x_limit, x_limit2, xs))
        values = _interpolated_pixels(plane, xs_clamped, ys)    # :962
        if plane.image_type == COLOR_RGB:                       # ColorProcessor.java:887
            values = values.astype(np.int64)
        elif plane.image_type == GRAY32:                        # FloatProcessor.java:837
            values = values.astype(np.float32).astype(np.float64)
        elif plane.image_type == GRAY16:                        # ShortProcessor.java:881
            values = np.trunc(values + 0.5).astype(np.int64) & 0xFFFF
        else:                                                   # ByteProcessor.java:962
            values = np.trunc(values + 0.5).astype(np.int64) & 0xFF
    else:
        # `pixels2[index2+xsi]` with `index2 = width*(int)ys` — the flat read of note 2.
        flat = plane.pixels.reshape(-1)
        index2 = plane.width * np.trunc(ys).astype(np.int64)    # :952
        index = index2[:, None] + xsi[None, :]                  # :964
        if outside is not None:
            # Where ij1 never evaluates this expression, read pixel 0 and throw the answer
            # away on the next statement. Every index ij1 *does* evaluate is in bounds, so
            # this substitution cannot reach a written pixel.
            index = np.where(outside, 0, index)
        values = flat[index]
    if outside is not None:
        values = np.where(outside, _scale_background(plane, bg_color), values)   # :957
    out_pixels[ymin:ymax + 1, xmin:xmax + 1] = values.astype(out_pixels.dtype)
    return plane.like(out_pixels)


def _scale_background(plane: Plane, bg_color):
    """The one statement `scale`'s four overrides spell four ways — see its third section.

    Returns the number written into a destination pixel whose source coordinate falls
    outside the selection, already narrowed the way the arm that writes it narrows:
    `(byte)bgColor`, `bgColor`, `(short)getMin()` and `(float)getMin()`.

    **`getMin()` is `Plane.range()[0]`, which scans when the range has never been set** —
    so a 16-bit shrink of a processor nobody has set a display range on pads with the
    image's own darkest pixel, and the same shrink after a `setMinAndMax` pads with
    whatever the slider was left at. `Plane.range`'s docstring is the four-method account
    of that; what is new here is that the value reaches the *pixels*.
    """
    if plane.image_type == COLOR_RGB:                       # ColorProcessor.java:882
        value = RGB_BACKGROUND if bg_color is None else int(bg_color)
        return np.int64(value) & 0xFFFFFFFF
    if plane.image_type in (GRAY8, COLOR_256):              # ByteProcessor.java:957
        value = BYTE_BACKGROUND if bg_color is None else int(bg_color)
        return np.int64(value) & 0xFF
    minimum = plane.range()[0]                              # getMin(), :848 / :832
    if plane.image_type == GRAY32:                          # FloatProcessor.java:832
        return np.float64(np.float32(minimum))
    return np.int64(np.trunc(minimum)) & 0xFFFF             # ShortProcessor.java:848


# ---------------------------------------------------------------------------
# The background, `rotate`, and the bicubic gather `resize` and `scale` name —
# ImageProcessor.java:2032-2059 and the four `rotate` overrides ([#431]).
# ---------------------------------------------------------------------------

#: The classes whose `rotate` opens with `if (angle%360==0) return;` —
#: `ByteProcessor.java:1055-1056` and `ColorProcessor.java:1038-1039`, and **not**
#: `ShortProcessor` or `FloatProcessor`. Named rather than inlined because the membership is
#: the finding: the two classes without it resample a 360-degree turn about a centre
#: `Math.sin(-2*PI)` misses by 2.4e-16, and `tests/test_rotator.py`'s
#: `full_turn_guard_on_all_four` mutant is worth 16 cells.
_ROTATE_GUARDED = (GRAY8, COLOR_256, COLOR_RGB)

#: The `-1` in `centerX = roiX + (roiWidth-1)/2.0` (`ByteProcessor.java:1063`), which is what
#: makes a rotation turn about the centre of the **pixel grid** where `resize`'s
#: `srcCenterX = roiX + roiWidth/2.0` is the centre of the **rectangle**. Half a pixel, and
#: the two doors are three hundred lines apart; the mutant that shares one expression between
#: them moves 460 cells.
_ROTATE_CENTRE_OFFSET = 1

#: The `0` in `if (u0<=0 || u0>=width-2 ...)` (`ImageProcessor.java:2035`). Column zero is
#: **outside** the bicubic gather, because the four-wide window would need column -1 — so a
#: bicubic rotation's outermost ring is bilinear and the seam is one pixel in from the edge
#: rather than at it. `edge_test_is_strictly_less_than_zero` is worth 22 cells.
_BICUBIC_EDGE_LOW = 0

#: `ColorProcessor.setRGB:578`'s `0xff000000 |`, which is why the RGB **bicubic** arm returns
#: an opaque background where the other two write `bgColor` raw. One `|`, 54 cells.
_RGB_BICUBIC_ALPHA = 0xFF000000


def set_background_value(plane: Plane, value: float) -> float:
    """`setBackgroundValue(double)`, the abstract at `:450` and **four overrides that do not
    agree about what a background is.**

        ByteProcessor.java:347-352    `(int)value`, clamped to 0..255, and sets `bgColorSet`
        ShortProcessor.java:1021-1025 `(int)value`, clamped to 0..65535
        FloatProcessor.java:1049-1051 `(float)value` — **no clamp at all**
        ColorProcessor.java:139-141   `(int)value` as a packed RGB — no clamp either

    Returns the number the field would hold, which is what `rotate` below takes as its
    `background` parameter. `Plane` carries no background (ADR 0007's list), so the field is
    a parameter at every door that reads one — the same arrangement `set_roi` has for the ROI
    and `set_interpolation_method` has for the method.

    **Only the byte arm has a second field, and `rotate` reads it.** `bgColorSet` (`:19`,
    written here at `:351`) is what makes `ByteProcessor.rotate:1066`'s
    `if (!bgColorSet && isInvertedLut()) bgColor = 0` dead to any caller that has set a
    background *at all*, including one that set it to the zero it already was. `rotate`
    below spells that as `background is None`, which is the unset field — `scale`'s
    convention, for `scale`'s reason.

    `(int)value` is a Java narrowing cast and truncates toward zero, so a background of
    `-0.5` is `0` before the clamp rather than after it. The two agree here because the clamp
    follows; they disagree at `255.7`, which truncates to `255` and is not clamped.
    """
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:140
        # `bgColor = (int)value`, and `getBackgroundValue()` hands the **signed** int back as
        # a double — so a white background reads `-1.0` and not `4294967295.0`. Measured:
        # `rotator-reference.tsv`'s `background` group, where the first transcription masked
        # to 32 unsigned bits and five cells said so.
        return float(np.int32(np.int64(float_int(value)) & 0xFFFFFFFF))
    if plane.image_type == GRAY32:                              # FloatProcessor.java:1050
        return float(np.float32(value))
    clamped = float_int(value)                                  # :348 / :1022
    ceiling = 255 if plane.image_type in (GRAY8, COLOR_256) else 65535
    if clamped < 0:                                             # :349 / :1023
        clamped = 0
    if clamped > ceiling:                                       # :350 / :1024
        clamped = ceiling
    return float(clamped)


def set_background_color(plane: Plane, color) -> float:
    """`setBackgroundColor(Color)`, **four overrides and three different arithmetics.**

        ByteProcessor.java:330-332    setBackgroundValue(getBestIndex(color))
        ShortProcessor.java:1003-1007 (int)(getMin() + (getMax()-getMin())*(bestIndex/255.0))
        FloatProcessor.java:1033-1037 the same expression **without** the `(int)`
        ColorProcessor.java:119-121   setBackgroundValue(color.getRGB())

    `Rotator.run:71` is the only caller this port has, and it reaches it only with
    *Fill with background color* ticked — a checkbox whose static default is `false`
    (`Rotator.java:14`), so the recorded arm is `setBackgroundValue(0)` two lines below and
    this is the other one.

    **The two grey arms map a colour through the display range and the byte arm does not.**
    `getBestIndex` is `best_index` above, the LUT lookup; the byte arm writes that index
    straight into `bgColor`, and the 16- and 32-bit arms take it as a *fraction of 255* and
    stretch it across `getMin()..getMax()`. So the same white background is `255` on an 8-bit
    plane, `getMax()` on a 16-bit one — whatever the contrast slider was left at — and a
    `(float)`-rounded version of the same on a 32-bit one. The byte arm's number is a pixel
    value; the other two are a *display* value that happens to be written into pixels.

    The 16-bit arm's `(int)` is inside the expression and the 32-bit arm's is absent, which
    is the whole of the difference between `ShortProcessor.java:1005` and
    `FloatProcessor.java:1035`: the same line, one cast apart.
    """
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:120
        # `color.getRGB()`, which is the packed `0xAARRGGBB` **with the alpha byte forced
        # opaque by `java.awt.Color` itself** — and not a LUT index. The one arm that does
        # not go through `getBestIndex` at all.
        r, g, b = (int(v) for v in color)
        # `color.getRGB()` is a Java **int**, so the opaque alpha makes it negative — and it
        # has to be signed before `setBackgroundValue`'s `(int)value`, because `float_int`
        # is that cast and a Java cast of `4.294967295E9` **saturates** to `Integer.MAX_VALUE`
        # rather than wrapping. Four measured cells of the `background` group said so.
        packed = int(np.int32(np.int64(0xFF000000 | (r << 16) | (g << 8) | b) & 0xFFFFFFFF))
        return set_background_value(plane, float(packed))
    index = _best_index_here(plane, color)                      # getBestIndex(color)
    if plane.image_type in (GRAY8, COLOR_256):                  # ByteProcessor.java:331
        return set_background_value(plane, index)
    lo, hi = plane.range()                                      # getMin(), getMax()
    value = lo + (hi - lo) * (index / 255.0)                    # :1005 / :1035
    if plane.image_type == GRAY16:                              # the `(int)` is :1005's
        value = float_int(value)
    return set_background_value(plane, value)


def _best_index_here(plane: Plane, color) -> int:
    """`getBestIndex(Color)`, with `ColorProcessor.java:1404-1406`'s override in front of it.

        public int getBestIndex(Color c) {
            return 0;
        }

    *"Does nothing since RGB images do not use LUTs"* is ij1's comment on the method beside
    it, and this one is the same idea spelled as a constant — the base at
    `ImageProcessor.java:248-259` casts `cm` to an `IndexColorModel` and an RGB processor's
    is a `DirectColorModel`, so the override is standing in front of a `ClassCastException`
    rather than in front of a wrong answer.

    `best_index` below is the base method. This wrapper exists because the RGB arm of
    `set_background_color` does not call it — `ColorProcessor.setBackgroundColor:120` is
    `color.getRGB()` — but the reference records `getBestIndex` on every type, and a reader
    who found `best_index` answering 255 for white on an RGB plane would have no way to know
    ij1 answers 0.
    """
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:1405
        return 0
    return best_index(plane, color)


def float_int(value: float) -> int:
    """`(int)` over a double — Java's narrowing cast, which saturates where Python truncates.

    `float_processor.java_int` is the transcription and this is a local name for it, so the
    background arithmetic above does not import a module for one call per branch.
    """
    from pyfiji.ij1 import float_processor

    return int(float_processor.java_int(value))


def _cubic_array(x: np.ndarray) -> np.ndarray:
    """`cubic(double)` over an array — the same four statements, branchless.

    `cubic` above is the scalar transcription and is what `downsize_table` calls; this is the
    gather's, and the two are asserted equal over a sweep by
    `tests/test_rotator.py::test_the_array_kernel_is_the_scalar_kernel`. Written twice rather
    than vectorising the scalar one, because `np.where` evaluates **both** arms and the
    scalar form's `elif` is what keeps the `x < 1.0` polynomial away from `x` of 3.
    """
    a = CUBIC_A
    x = np.abs(x)                                               # :2063
    z = np.where(x < 1.0,                                       # :2065-2066
                 x * x * (x * (-a + 2.0) + (a - 3.0)) + 1.0,
                 np.where(x < 2.0,                              # :2067-2068
                          -a * x * x * x + 5.0 * a * x * x - 8.0 * a * x + 4.0 * a,
                          0.0))                                 # :2064's initialiser
    return z


def _gather_samples(plane: Plane) -> np.ndarray:
    """What the gather multiplies by the kernel — **and it takes two methods to be one thing.**

        ImageProcessor.java:2043   p = p + ip2.get(u,v)  * cubic(x0 - u)
        FloatProcessor.java:1012   p = p + ip2.getf(u,v) * cubic(x0 - u)

    **`FloatProcessor` overrides `getBicubicInterpolatedPixel` (`:1001-1016`) and the override
    is the base method character for character with `get` replaced by `getf`.** Sixteen lines
    copied to change three characters, and the three characters are the whole point:
    `FloatProcessor.get(x,y)` is `Float.floatToIntBits(pixels[y*width+x])` (`:309-311`), so
    the inherited gather would have convolved the kernel over IEEE-754 **bit patterns** — a
    1.0f pixel entering the sum as 1065353216.

    That is what this function is for, and it is the one place in this port where a
    duplicated ij1 method had to be noticed rather than read past. It was noticed by being
    **measured**: the first transcription here read `ImageProcessor.java` alone, produced
    1065353216 where ij1 answers 1.0, and `docs/wayfinder/rotator-reference.tsv`'s `gather`
    group said so on six cells. The `get` column of those same rows still records the bit
    pattern, so the table holds both halves of the distinction.

    The two integer arms need no such care: `ByteProcessor.get` is `&0xff` and
    `ShortProcessor.get` is `&0xffff`, which are the pixel values. **RGB never reaches here
    at all** — `ColorProcessor.rotate:1040-1043` leaves into `filterRGB(RGB_ROTATE)` and
    `ColorProcessor` has no override of the gather, so a packed `0xAARRGGBB` would have been
    summed as a magnitude if any route had arrived.
    """
    return plane.pixels.astype(np.float64)


_ORIG_GATHER_SAMPLES = _gather_samples


def get_bilinear_interpolated_pixel(plane: Plane, xs: np.ndarray, ys: np.ndarray,
                                    background: float) -> np.ndarray:
    """`getBilinearInterpolatedPixel(double,double)`, ImageProcessor.java:2050-2059.

        if (x>=-1 && x<width && y>=-1 && y<height) {
            int method = interpolationMethod;
            interpolationMethod = BILINEAR;
            double value = getInterpolatedPixel(x, y);
            interpolationMethod = method;
            return value;
        } else
            return getBackgroundValue();

    **The method is swapped out and back**, which is ij1 borrowing a field to make a call
    mean something else for one statement — and it is why this is not simply
    `getInterpolatedPixel`: called on a processor whose method is `BICUBIC`, that one would
    recurse straight back into the gather. `final` in ij1 for the same reason.

    The `>=-1` on both axes is a **wider** window than the clamp underneath it, so a
    coordinate at -0.4 is inside this test and then clamped to 0 by
    `ByteProcessor.java:289-292`. The background is only reached a whole pixel outside the
    image, which is what makes the gather's edge arm so rarely visible.

    `background` is `getBackgroundValue()` as a parameter, because `Plane` has no such field.
    `set_background_value` above is where the number comes from.
    """
    xs = np.asarray(xs, dtype=np.float64)
    ys = np.asarray(ys, dtype=np.float64)
    inside = (xs >= -1) & (xs < plane.width) & (ys >= -1) & (ys < plane.height)   # :2051
    if not inside.any():
        return np.full(np.broadcast(xs, ys).shape, float(background), dtype=np.float64)
    # `getInterpolatedPixel(x,y)`'s else arm — `ByteProcessor.java:289-292` and its three
    # twins, the same four clamps `resize` applies. Applied to every coordinate and then
    # masked, because the read below must be in bounds even where ij1 never evaluates it.
    x_limit, x_limit2 = plane.width - 1.0, plane.width - 1.001
    y_limit, y_limit2 = plane.height - 1.0, plane.height - 1.001
    # The positive tests also route NaN to a safe index before the masked gather.
    xc = np.where(xs >= 0.0, np.where(xs >= x_limit, x_limit2, xs), 0.0)
    yc = np.where(ys >= 0.0, np.where(ys >= y_limit, y_limit2, ys), 0.0)
    values = _interpolated_pixels_at(plane, xc, yc)             # :2054
    return np.where(inside, values, background)                 # :2058


_NP_ADD_NAN_LAST: bool | None = None


def _numpy_add_nan_last() -> bool:
    """Probe whether the active NumPy float64 add keeps the second NaN on dual-NaN ties."""
    global _NP_ADD_NAN_LAST
    if _NP_ADD_NAN_LAST is None:
        n1 = float(np.frombuffer(np.uint32(0x7FC0DEAD).tobytes(), dtype=np.float32)[0])
        with np.errstate(invalid="ignore"):
            n2 = float(np.inf) * 0.0
        a = np.full(8, n1, dtype=np.float64)
        b = np.full(8, n2, dtype=np.float64)
        res = a + b
        _NP_ADD_NAN_LAST = bool(res.view(np.uint64)[0] == b.view(np.uint64)[0])
    return _NP_ADD_NAN_LAST


def get_bicubic_interpolated_pixel(plane: Plane, xs: np.ndarray, ys: np.ndarray,
                                   background: float) -> np.ndarray:
    """`getBicubicInterpolatedPixel(double,double,ImageProcessor)`, `:2032-2048` — *"from
    Chapter 16 of Digital Image Processing … by Burger and Burge"*.

        int u0 = (int) Math.floor(x0);
        int v0 = (int) Math.floor(y0);
        if (u0<=0 || u0>=width-2 || v0<=0 || v0>=height-2)
            return ip2.getBilinearInterpolatedPixel(x0, y0);
        double q = 0;
        for (int j = 0; j <= 3; j++) {
            int v = v0 - 1 + j;
            double p = 0;
            for (int i = 0; i <= 3; i++) {
                int u = u0 - 1 + i;
                p = p + ip2.get(u,v) * cubic(x0 - u);
            }
            q = q + p * cubic(y0 - v);
        }
        return q;

    **`resize`, `scale` and `rotate` all reach this gather**, supplying `background`
    explicitly (`background_value(plane, background)` for `resize`; `BYTE_BACKGROUND` /
    `bgColor` for 8-bit `scale` and `0.0` for 16-bit/32-bit `scale`).

    **`Math.floor`, not a cast**, and the comment at `:2033` says why — *"use floor to handle
    negative coordinates too"*. A rotation puts source coordinates outside the image on every
    corner, and `(int)(-0.5)` is `0` where `floor(-0.5)` is `-1`; the two disagree about which
    side of the edge test a coordinate is on.

    **The edge test is `u0<=0`, not `u0<0`.** Column 0 is *outside* the gather, because the
    4-wide window would need column -1. So a bicubic rotation's outermost ring of pixels is
    bilinear, and the seam is one pixel in from each edge rather than at it.

    **There are two of this method and `_gather_samples` is the difference.**
    `FloatProcessor.java:1001-1016` overrides it to read `getf` where the base reads `get`,
    which is the only reason a 32-bit bicubic answer is a pixel value and not a bit pattern.

    `background` is the edge arm's, and the three grey `rotate` arms do not all set it — see
    `rotate`'s third section, which is the one asymmetry between them.
    """
    # Both implementations use IJ1 double coordinates, including the 1.001 edge clamp.
    xs = np.asarray(xs, dtype=np.float64)
    ys = np.asarray(ys, dtype=np.float64)
    out_shape = np.broadcast(xs, ys).shape
    low = _BICUBIC_EDGE_LOW
    if (
        _fijera_accel is not None
        and getattr(_fijera_accel, "API_VERSION", 1) >= 2  # 0.1.0 lacks nan_last
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and low == 0
        and plane.width >= 4
        and plane.height >= 4
        and plane.image_type != COLOR_RGB
        # Keep float32 bicubic on NumPy when NaN/Inf can create competing NaN payloads
        # (NumPy 2.2 AVX2 vs scalar tail can differ in dual-NaN tie-breaking).
        and (plane.image_type != GRAY32 or bool(np.isfinite(plane.pixels).all()))
    ):
        separable = (
            xs.ndim == 2 and ys.ndim == 2 and xs.shape[0] == 1 and ys.shape[1] == 1
        )
        if separable or xs.shape == ys.shape:
            src_c = np.ascontiguousarray(_gather_samples(plane), dtype=np.float64)
            raw_c = (
                None if _gather_samples is _ORIG_GATHER_SAMPLES
                else np.ascontiguousarray(plane.pixels, dtype=np.float64)
            )
            out_arr = np.empty(out_shape, dtype=np.float64)
            _fijera_accel.bicubic_resample(
                src_c, raw_c, plane.image_type == GRAY32,
                np.ascontiguousarray(xs.ravel() if separable else xs),
                np.ascontiguousarray(ys.ravel() if separable else ys),
                out_arr, float(background), float(CUBIC_A), separable,
                _numpy_add_nan_last(),
            )
            return out_arr
    # Keep floors in double until the bounds tests exclude NaN, infinities and
    # finite coordinates outside the integer range.
    u0 = np.floor(xs)                                           # :2033
    v0 = np.floor(ys)                                           # :2034
    edge = ~((u0 > low) & (u0 < plane.width - 2)                # :2035
             & (v0 > low) & (v0 < plane.height - 2))
    if plane.width < 4 or plane.height < 4 or edge.all():
        return get_bilinear_interpolated_pixel(plane, xs, ys, background)
    values = _gather_samples(plane)
    if low == 0 and xs.shape == ys.shape:
        # Branch-specialized direct-distance evaluation ONLY on interior (`~edge`) pixels.
        # Uses exact direct differences `xs - (u0 - 1)`, `xs - u0`, `(u0 + 1) - xs`,
        # `(u0 + 2) - xs` (0 IEEE-754 bit diffs vs `_cubic_array(xs - u)`).
        interior = ~edge
        xs_i = xs[interior]
        ys_i = ys[interior]
        u0_i = u0[interior].astype(np.int64)
        v0_i = v0[interior].astype(np.int64)
        a = CUBIC_A
        c1a = -a + 2.0
        c1b = a - 3.0
        a5 = 5.0 * a
        a8 = 8.0 * a
        a4 = 4.0 * a
        with np.errstate(invalid="ignore"):
            # x cubic weights: d0, d3 in [1, 2]; d1, d2 in [0, 1]
            d0 = xs_i - (u0_i - 1)
            d1 = xs_i - u0_i
            d2 = (u0_i + 1) - xs_i
            d3 = (u0_i + 2) - xs_i
            cx0 = -a * d0 * d0 * d0 + a5 * d0 * d0 - a8 * d0 + a4
            cx1 = d1 * d1 * (d1 * c1a + c1b) + 1.0
            cx2 = d2 * d2 * (d2 * c1a + c1b) + 1.0
            cx3 = -a * d3 * d3 * d3 + a5 * d3 * d3 - a8 * d3 + a4
            # y cubic weights: dy0, dy3 in [1, 2]; dy1, dy2 in [0, 1]
            dy0 = ys_i - (v0_i - 1)
            dy1 = ys_i - v0_i
            dy2 = (v0_i + 1) - ys_i
            dy3 = (v0_i + 2) - ys_i
            cy = (
                -a * dy0 * dy0 * dy0 + a5 * dy0 * dy0 - a8 * dy0 + a4,
                dy1 * dy1 * (dy1 * c1a + c1b) + 1.0,
                dy2 * dy2 * (dy2 * c1a + c1b) + 1.0,
                -a * dy3 * dy3 * dy3 + a5 * dy3 * dy3 - a8 * dy3 + a4,
            )
            u_m1 = u0_i - 1
            u_p1 = u0_i + 1
            u_p2 = u0_i + 2
            q_i = np.zeros_like(xs_i, dtype=np.float64)
            p_buf = np.empty_like(q_i)
            t_buf = np.empty_like(q_i)
            for j in range(4):
                v = v0_i - 1 + j
                np.multiply(values[v, u_m1], cx0, out=p_buf)
                np.multiply(values[v, u0_i], cx1, out=t_buf)
                p_buf += t_buf
                np.multiply(values[v, u_p1], cx2, out=t_buf)
                p_buf += t_buf
                np.multiply(values[v, u_p2], cx3, out=t_buf)
                p_buf += t_buf
                p_buf *= cy[j]
                q_i += p_buf
        if not edge.any():
            return q_i.reshape(out_shape)
        res = np.empty(out_shape, dtype=np.float64)
        res[interior] = q_i
        res[edge] = get_bilinear_interpolated_pixel(plane, xs[edge], ys[edge], background)
        return res

    # Where `edge` is true ij1 has already returned and these indices are never formed; the
    # substitute index keeps each axis in bounds without expanding a separable grid.
    u0_safe = np.where((u0 >= 1) & (u0 < plane.width - 2), u0, 1).astype(np.int64)
    v0_safe = np.where((v0 >= 1) & (v0 < plane.height - 2), v0, 1).astype(np.int64)
    q = np.zeros(out_shape, dtype=np.float64)                   # :2037
    us = [u0_safe - 1 + i for i in range(4)]                    # :2042
    with np.errstate(invalid="ignore", over="ignore"):
        cx = [_cubic_array(xs - u) for u in us]                 # :2043
        for j in range(4):                                      # :2038
            v = v0_safe - 1 + j                                 # :2039
            p = np.zeros_like(q)                                # :2040
            for i in range(4):                                  # :2041
                p = p + values[v, us[i]] * cx[i]                # :2043
            q = q + p * _cubic_array(ys - v)                    # :2045
    return np.where(edge, get_bilinear_interpolated_pixel(plane, xs, ys, background), q)


def rotate(plane: Plane, angle: float, rect=None, method: int = NONE,
           background: float | None = None) -> Plane:
    """`rotate(double)`, the abstract at `:2306` and **four overrides**, clockwise degrees.

        ByteProcessor.java:1054-1120   `(byte)value`, clamped 0..255 on the bicubic arm
        ShortProcessor.java:741-804    `(short)value`, clamped 0..65535, and a signed shift
        FloatProcessor.java:666-724    `(float)`, no clamp on either arm
        ColorProcessor.java:1037-1088  no bicubic of its own — `filterRGB(RGB_ROTATE)`

    One function over `Plane` on `resize`'s reason: sixty of the lines are the same in all
    four and what differs is transcribed below. `Rotator.run:74` is the row's call and
    `image_processor.set_interpolation_method` validates the method for it.

    1. THE `angle%360` GUARD IS ON TWO OF THE FOUR
    ==============================================
    `ByteProcessor.java:1055-1056` and `ColorProcessor.java:1038-1039` return early for a
    multiple of 360; `ShortProcessor` and `FloatProcessor` have no such line and run the
    whole loop. **That is not an optimisation the other two are missing** — it is a
    difference a user can see, because `sin(-2π)` is `2.449e-16` rather than zero, so a
    16-bit or 32-bit image rotated by 360° comes back resampled about a centre it misses by
    a ten-thousandth of a pixel. Measured: the reference's `full-turn` group is one case per
    type, and two of the four digests move.

    Java's `%` keeps the sign of the dividend, which Python's does not, so this is
    `math.fmod` — `-360.0` must take the guard and `-360 % 360` is `0` in Java and `0.0`
    in Python only by coincidence of this operand. `fmod` is the operator, written as the
    operator.

    2. THE CENTRE IS THE SELECTION'S, AND IT IS OFF BY HALF A PIXEL ON PURPOSE
    =========================================================================
    `centerX = roiX + (roiWidth-1)/2.0`, so a 4-wide selection turns about 1.5 and not about
    2.0 — the centre of the *pixel grid*, where `resize`'s `srcCenterX = roiX + roiWidth/2.0`
    is the centre of the *rectangle*. The two doors are half a pixel apart and neither is
    wrong; a transcription that shared one expression between them would be.

    3. THE BICUBIC ARM'S BACKGROUND IS SET ON THREE OF THE FOUR AND NOT ON THE FOURTH
    ================================================================================
    The bicubic gather needs a background for its edge arm, and each class hands it one by
    building a second processor over the copied pixels:

        ByteProcessor.java:1060-1062   ip2.setBackgroundValue(getBackgroundValue())
        FloatProcessor.java:683-684    ip2.setBackgroundValue(getBackgroundValue())
        ShortProcessor.java:744-745    **no such call**

    So a 16-bit bicubic rotation's outermost ring falls back on a `ShortProcessor` whose
    `bgValue` is its field initialiser — `0` — whatever the caller set on the processor being
    rotated. The non-bicubic arm of the very same method reads `bgValue` two statements
    later. `background_for_edges` below is that one line, and the reference's `bicubic-bg`
    group is four cases that separate it from the copy that would have been correct.

    4. THE NON-BICUBIC ARM'S BACKGROUND IS FOUR VALUES AND ONE OF THEM IS SHIFTED
    =============================================================================
        ByteProcessor.java:1116    (byte)bgColor
        ShortProcessor.java:800    (short)background, where background is
                                   `isSigned16Bit() ? bgValue+32768 : bgValue`  (`:761`)
        FloatProcessor.java:721    bgValue
        ColorProcessor.java:1082   bgColor

    The 16-bit shift is the calibrated-signed convention (`is_signed_16_bit` above): a signed
    image stores `value + 32768`, so a background of `0` is written as `32768` and looks like
    mid-grey to anything reading the raw array. Nothing else in `rotate` knows about the
    calibration.

    5. WHAT AN UNSET BACKGROUND IS, PER TYPE
    ========================================
    `background=None` is the field nobody has written, which is `scale`'s convention.
    ij1's initialisers: `ByteProcessor.java:18` is `255`, `ColorProcessor.java:17` is
    `0xffffffff`, and the two `bgValue` fields are `0`. The byte arm then has
    `if (!bgColorSet && isInvertedLut()) bgColor = 0` at `:1066` — reachable only from a
    caller that never set one, which `Rotator` is not: `run:70-73` sets a background on
    every click, including the `0` it already was.

    6. RGB BICUBIC IS THREE BYTE ROTATIONS AND IT REWRITES THE ALPHA OF EVERY PIXEL
    ==============================================================================
    `ColorProcessor.rotate:1040-1043` hands `filterRGB(RGB_ROTATE, angle)` the job, which
    splits into three `ByteProcessor`s, gives each the matching byte of `bgColor`
    (`:713-715`), rotates each, and repacks with `setRGB` — and `setRGB:578` is
    `0xff000000 | …`. So the bicubic arm returns an **opaque** background where the bilinear
    and nearest arms write `bgColor` raw, which at `Rotator`'s own `setBackgroundValue(0)`
    is `0x00000000`. Same row, same click, two interpolation choices, and the alpha byte of
    every corner pixel differs. `setRGB` also walks the **whole** array rather than the ROI,
    so a bicubic rotation inside a selection rewrites the alpha of pixels it never rotated.

    7. AND ONE ULP OF `Math.sin` MOVES THREE PIXELS
    ===============================================
    `rotate_trig` below is `:1068-1070`, and its docstring is the account: Python's libm and
    fdlibm disagree in the last bit of `sin(-π/4)`, which is a one-column shift on three
    destination pixels of the 45° case. Declared, measured, and proved to be the only cause
    by `tools/rotator_survey.py --compare`.

    THE PLANE COMES BACK NEW, as everywhere else in this module; ij1 writes into `pixels`
    and reads from `pixels2`, the copy `getPixelsCopy()` made.
    """
    x, y, roi_width, roi_height = set_roi(plane, rect)
    guarded = plane.image_type in _ROTATE_GUARDED                    # :1055 / :1038
    if guarded and math.fmod(angle, 360) == 0:
        return plane.like(plane.pixels.copy())
    if plane.image_type == COLOR_RGB and method == BICUBIC:          # :1040-1043
        return _rotate_rgb_bicubic(plane, angle, (x, y, roi_width, roi_height), background)
    bg = _rotate_fill(plane, rotate_background_value(plane, background))
    if plane.image_type == COLOR_RGB:
        bg = float(np.int64(int(bg)) & 0xFFFFFFFF)          # back to the unsigned pixel
    out_pixels = plane.pixels.copy()                                 # ij1 writes in place
    if roi_width <= 0 or roi_height <= 0:
        # A selection wholly outside the image is `0,0,0,0` (`set_roi`), so ij1's
        # `for (y=roiY; y<roiY+roiHeight; y++)` never enters and no pixel moves.
        return plane.like(out_pixels)
    center_x = x + (roi_width - _ROTATE_CENTRE_OFFSET) / 2.0         # :1063
    center_y = y + (roi_height - _ROTATE_CENTRE_OFFSET) / 2.0        # :1064
    ca, sa = rotate_trig(angle)                                      # :1068-1070
    tmp1 = center_y * sa - center_x * ca                             # :1071
    tmp2 = -center_x * sa - center_y * ca                            # :1072
    rows = np.arange(y, y + roi_height, dtype=np.float64)
    cols = np.arange(x, x + roi_width, dtype=np.float64)
    tmp3 = tmp1 - rows * sa + center_x                               # :1082
    tmp4 = tmp2 + rows * ca + center_y                               # :1083
    xs = cols[None, :] * ca + tmp3[:, None]                          # :1085
    ys = cols[None, :] * sa + tmp4[:, None]                          # :1086
    if method == BICUBIC:
        values = get_bicubic_interpolated_pixel(
            plane, xs, ys, _rotate_background_for_edges(plane, background))    # :1087
        values = _rotate_bicubic_cast(plane, values)
    else:
        dwidth, dheight = float(plane.width), float(plane.height)    # :1075
        inside = ((xs >= -0.01) & (xs < dwidth)                      # :1101
                  & (ys >= -0.01) & (ys < dheight))
        if method == BILINEAR:                                       # :1102
            x_limit, x_limit2 = plane.width - 1.0, plane.width - 1.001        # :1076
            y_limit, y_limit2 = plane.height - 1.0, plane.height - 1.001      # :1077
            xc = np.where(xs < 0.0, 0.0, np.where(xs >= x_limit, x_limit2, xs))   # :1103-1104
            yc = np.where(ys < 0.0, 0.0, np.where(ys >= y_limit, y_limit2, ys))   # :1105-1106
            values = _interpolated_pixels_at(plane, xc, yc)          # :1107
            values = _rotate_bilinear_cast(plane, values)
        else:                                                        # :1109-1113
            ixs = np.trunc(xs + 0.5).astype(np.int64)                # :1109
            iys = np.trunc(ys + 0.5).astype(np.int64)                # :1110
            ixs = np.where(ixs >= plane.width, plane.width - 1, ixs)  # :1111
            iys = np.where(iys >= plane.height, plane.height - 1, iys)   # :1112
            # Only the *upper* bound is clamped in ij1. A negative index would read
            # backwards through the flat array, and `inside` is what stops it: `xs >= -0.01`
            # makes `(int)(xs+0.5)` at least 0 on every coordinate ij1 evaluates this on.
            ixs = np.where(inside, ixs, 0)
            iys = np.where(inside, iys, 0)
            values = plane.pixels[iys, ixs].astype(np.float64)       # :1113
        values = np.where(inside, values, bg)                        # :1116 and its twins
    out_pixels[y:y + roi_height, x:x + roi_width] = values.astype(out_pixels.dtype)
    return plane.like(out_pixels)


def rotate_trig(angle: float) -> tuple[float, float]:
    """`rotate`'s three lines of trigonometry — **and the one place this port is not exact.**

        double angleRadians = -angle/(180.0/Math.PI);          // :1068
        double ca = Math.cos(angleRadians);                    // :1069
        double sa = Math.sin(angleRadians);                    // :1070

    Identical in all four overrides. A function rather than three inline statements because
    it is the seam `tools/rotator_survey.py --compare` substitutes ij1's own answer at, and
    because what follows needs somewhere to be written down.

    **`Math.sin` and `Math.cos` are not required to be exact, and one of them is not.**
    The JLS allows both 1 ulp of error and does not require them to be `StrictMath`'s;
    Python's are whatever the platform's libm does. The reference's `trig` group is 50 cells
    measuring `Math.cos`, `Math.sin`, `StrictMath.cos` and `StrictMath.sin` as raw 64-bit
    patterns over every angle in the sweep, and what it found is:

    * `Math.*` and `StrictMath.*` agree on **all ten angles**, so this JVM's intrinsic is
      answering fdlibm's value;
    * Python's `math.cos` agrees on all ten;
    * Python's `math.sin` disagrees on **exactly one** — `sin(-π/4)`, where fdlibm gives
      `0.7071067811865475` and this machine's libm gives `0.7071067811865476`, one ulp apart.

    **The consequence is three pixels.** At 45° on the 24x18 `b8` specimen, `xs` comes out
    exactly `11.5` here and `11.499999999999998` in ij1, so `(int)(xs+0.5)` is 12 on one side
    and 11 on the other for three destination pixels out of 432 — and those three sit on the
    specimen's hard vertical edge, which is the only place a one-column shift is visible.
    Seven of the reference's 1,466 cells move with them.

    **This is a declared divergence and `--compare` proves it is the only cause**, rather
    than tolerating it: every cell that disagrees is re-driven with this function patched to
    return the `trig` group's measured pair, and must then agree **exactly**. A second defect
    hiding behind the first would survive that substitution and be reported.

    Closing it means transcribing fdlibm's `sin` — `__ieee754_rem_pio2` plus
    `__kernel_sin`, argument reduction and all — which is `ij1/strict_math.py`'s subject and
    not this ticket's. That module's docstring wrote the rule this paragraph is obeying:
    *"if a `Math.log` ever decides a committed pixel, the fix is a measurement of `Math.log`,
    not a substitution of this."* This is the first time one has, and the measurement is the
    `trig` group.
    """
    angle_radians = -angle / (180.0 / math.pi)                  # :1068
    return math.cos(angle_radians), math.sin(angle_radians)     # :1069-1070


def background_value(plane: Plane, background: float | None) -> float:
    """`getBackgroundValue()` — the field, or its class's initialiser when nobody set one.

        ByteProcessor.java:18     `int bgColor = 255`
        ColorProcessor.java:17    `int bgColor = 0xffffffff`, reported **signed** as `-1.0`
        ShortProcessor / FloatProcessor  `bgValue`, which is `0`

    `background is None` is the unset field, `scale`'s convention. Split out of
    `rotate_background_value` below by [#447](https://github.com/aseeber/PyFiji/issues/447),
    which needed the same reading for a door that does **not** mutate it: `translate` writes
    the background only on its own duplicate, so what a processor reports afterwards is
    exactly what it reported before, inverted LUT or not.

    That split is the shape of the difference and not a tidy-up. `rotate` has one line that
    this does not, and putting the two readings in two functions is what lets a test assert
    they disagree on exactly one specimen.
    """
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:17
        return float(np.int32(np.int64(RGB_BACKGROUND if background is None
                                       else int(background)) & 0xFFFFFFFF))
    if plane.image_type in (GRAY8, COLOR_256):                  # ByteProcessor.java:18
        return float(BYTE_BACKGROUND if background is None else background)
    return 0.0 if background is None else float(background)     # the two `bgValue` fields


def rotate_background_value(plane: Plane, background: float | None) -> float:
    """What `getBackgroundValue()` reports **after** `rotate` has run — the field, not the fill.

    Three of the four classes leave the field alone; `ByteProcessor.rotate:1066` does not:

        if (!bgColorSet && isInvertedLut()) bgColor = 0;

    so rotating an inverted-LUT 8-bit image that nobody has set a background on *changes the
    processor's background* as a side effect, and it stays changed. That is the only mutation
    `rotate` makes outside the pixels, and the reference's `bgValue` cell is what records it.

    **This is `background_value` above plus that one line**, and the pair is what says
    `translate` has no such line: `docs/wayfinder/translator-reference.tsv`'s `inv8` rows at
    an unset background report `255`, where `rotator-reference.tsv`'s report `0`. Same
    specimen, same absent call, two doors, and the difference is `:1066`.

    Public because `tools/rotator_survey.py` needs the same answer the oracle reads off the
    processor, and re-deriving the rule there would be two spellings of one statement.
    """
    from pyfiji.ij1 import rank_filters

    if (plane.image_type in (GRAY8, COLOR_256) and background is None
            and rank_filters.is_inverted_lut(plane)):
        return 0.0                                              # :1066
    return background_value(plane, background)


def _rotate_fill(plane: Plane, bg_color: float) -> float:
    """The number `rotate`'s non-bicubic arm writes outside the source — its fourth section.

    Four statements, and the 16-bit one is `ShortProcessor.java:761`'s `background` **local**
    rather than `bgValue` itself: a signed 16-bit image stores `value + 32768`, so a
    background of `0` is written as mid-grey and `getBackgroundValue()` still says `0`.
    """
    if plane.image_type == GRAY16 and is_signed_16_bit(plane):  # ShortProcessor.java:761
        return bg_color + 32768
    return bg_color                     # :1116, :721, :1082 — the field, unadjusted


def _rotate_background_for_edges(plane: Plane, background: float | None) -> float:
    """What the **bicubic** arm's edge interpolator sees — `rotate`'s third section.

    Two statements decide it and they are in two classes:

    * `ShortProcessor.rotate:744-745` builds its `ip2` and **does not** call
      `setBackgroundValue` on it, where `ByteProcessor.java:1060-1062` and
      `FloatProcessor.java:683-684` do. So a 16-bit bicubic rotation's outermost ring falls
      back on a fresh `ShortProcessor`'s `bgValue` — zero — whatever the caller set.
    * `ByteProcessor`'s copy happens at `:1060-1062`, which is **six lines above** the
      inverted-LUT adjustment at `:1066`. So the bicubic arm's edges see the background the
      caller left (255 when unset) and the nearest/bilinear arms see the 0 that line writes.
      One image, one click, two interpolation choices, two backgrounds — and the reason is
      the order of two statements. Measured: `inv8`'s `Bicubic` rows have `255` in the corner
      probes where its `None` and `Bilinear` rows have `0`.
    """
    if plane.image_type == GRAY16:                              # ShortProcessor.java:744-745
        return 0.0
    if plane.image_type in (GRAY8, COLOR_256):                  # :1060-1062, before :1066
        return float(BYTE_BACKGROUND if background is None else background)
    return rotate_background_value(plane, background)


def _rotate_bicubic_cast(plane: Plane, values: np.ndarray) -> np.ndarray:
    """`(int)(gather+0.5)` clamped, or `(float)gather` — `rotate`'s bicubic tail.

        ByteProcessor.java:1087-1090   (int)(v+0.5), clamped 0..255, then (byte)
        ShortProcessor.java:771-774    (int)(v+0.5), clamped 0..65535, then (short)
        FloatProcessor.java:692        (float)v — **neither rounded nor clamped**

    **This is the one place in the family where the integer arms clamp rather than mask.**
    `resize`'s byte arm is `(byte)((int)(v+0.5)&255)` (its own docstring says the mask is
    ij1's), and here it is two `if`s. A bicubic kernel overshoots — `cubic` is negative over
    part of its support — so the difference is reachable rather than academic: a ramp's edge
    masks to a dark pixel through `resize` and clamps to a bright one through `rotate`.
    """
    if plane.image_type == GRAY32:                              # FloatProcessor.java:692
        return values.astype(np.float32).astype(np.float64)
    ceiling = 255 if plane.image_type in (GRAY8, COLOR_256) else 65535
    value = np.trunc(values + 0.5).astype(np.int64)             # :1087 / :771
    return np.clip(value, 0, ceiling)                           # :1088-1089 / :772-773


def _rotate_bilinear_cast(plane: Plane, values: np.ndarray) -> np.ndarray:
    """`(byte)(v+0.5)`, `(short)(v+0.5)`, `(float)v`, or the packed int — the other tail.

        ByteProcessor.java:1107    (byte)(getInterpolatedPixel(..)+0.5)
        ShortProcessor.java:791    (short)(getInterpolatedPixel(..)+0.5)
        FloatProcessor.java:712    (float)getInterpolatedPixel(..)
        ColorProcessor.java:1073   getInterpolatedPixel(..), already packed and rounded

    **No clamp and no mask spelled here at all** — ij1 writes `(byte)` straight over a
    double, which is a narrowing cast that saturates to `-128..127` and then reinterprets.
    For every value a bilinear interpolation of in-range samples can produce the three
    spellings agree, which is why this is written as the cast rather than as the `&0xff`
    `resize` uses two hundred lines away for the same quantity.
    """
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:1073
        return values.astype(np.int64)
    if plane.image_type == GRAY32:                              # FloatProcessor.java:712
        return values.astype(np.float32).astype(np.float64)
    ceiling = 0xFF if plane.image_type in (GRAY8, COLOR_256) else 0xFFFF
    return np.trunc(values + 0.5).astype(np.int64) & ceiling


def _rotate_rgb_bicubic(plane: Plane, angle: float, rect, background: float | None) -> Plane:
    """`filterRGB(RGB_ROTATE, angle)`, ColorProcessor.java:697-810 — `rotate`'s sixth section.

        getRGB(R, G, B);                            :704
        ByteProcessor r = new ByteProcessor(width, height, R, null); r.setRoi(roi);
        r.setBackgroundValue((bgColor&0xff0000)>>16);      :713-715
        r.setInterpolationMethod(interpolationMethod);     :716-718
        case RGB_ROTATE: r.rotate(arg); g.rotate(arg); b.rotate(arg);   :752-759
        setRGB(R, G, B);                            :807

    Three byte rotations with three backgrounds, and `setRGB:578` forces `0xff000000` over
    the **whole** array. The three channels each take `ByteProcessor.rotate`'s own
    `angle%360` guard, so a 360° bicubic RGB rotation is the identity on the colours and
    still opaque afterwards.

    `getRGB` masks the alpha byte away and `setRGB` invents it, which is why this is the one
    arm of `rotate` that cannot preserve a transparent pixel.
    """
    x, y, roi_width, roi_height = rect
    bg_color = int(rotate_background_value(plane, background)) & 0xFFFFFFFF
    packed = plane.pixels.astype(np.int64)
    out = np.zeros(plane.pixels.shape, dtype=np.int64)
    for shift in (16, 8, 0):                                    # r, g, b — :707-715
        channel = Plane(((packed >> shift) & 0xFF).astype(np.uint8), GRAY8)      # :527-537
        rotated = rotate(channel, angle, (x, y, roi_width, roi_height),
                         method=BICUBIC, background=float((bg_color >> shift) & 0xFF))
        out |= (rotated.pixels.astype(np.int64) & 0xFF) << shift  # :578
    out |= np.int64(_RGB_BICUBIC_ALPHA)                         # :578, the forced alpha
    return plane.like(out.astype(plane.pixels.dtype))


# ---------------------------------------------------------------------------
# ImageProcessor.java:2001,2395-2427 — `translate`, and the public interpolator
# it is the only caller of. `ij.plugin.filter.Translator` is the row that asks
# ([#447](https://github.com/aseeber/PyFiji/issues/447)).
# ---------------------------------------------------------------------------

#: The literal in `ip2.setBackgroundValue(0.0)` (`ImageProcessor.java:2402`) — **the one
#: statement in `translate` that looks dead and is not.** The duplicate is only ever read
#: from, so no arm of `getPixel` and no arm of `getPixelInterpolated` *but the bicubic one*
#: consults it; that one reaches `getBicubicInterpolatedPixel`'s edge arm, which is
#: `ip2.getBilinearInterpolatedPixel` (`:2044`), which returns `getBackgroundValue()` a whole
#: pixel outside the image (`:2058`). So this literal is the whole reason a bicubic
#: translate's far edge is 0, and it is why `Translator.run` has **no** background statement
#: where `Rotator.run:70-73` has two: the method hard-codes one and the row cannot choose.
_TRANSLATE_DUP_BACKGROUND = 0.0

#: The `-1` in `getPixelInterpolated`'s bilinear bounds test — `x>=width-1` (`:299`, `:342`,
#: `:371`), where `getBilinearInterpolatedPixel`'s forty lines away is `x<width` with a clamp
#: behind it. One `-1`, and it decides whether the last column of a sub-pixel translate is the
#: edge pixel or a zero. Named because the two doors are one class apart and a transcription
#: that shared a test between them would be wrong in one of the two.
_INTERP_EDGE_MARGIN = 1

#: The image types `translate:2411` sends into `filterRGB` for a bicubic offset — which is
#: `ColorProcessor` and only because `ColorProcessor.getPixelInterpolated:370-375` has **no
#: bicubic arm to send it to**. `_ROTATE_GUARDED`'s idiom: the membership is the finding, and
#: emptying it turns an RGB bicubic translate into a bilinear one silently.
_TRANSLATE_RGB_DETOUR = (COLOR_RGB,)


def get_pixel_interpolated(plane: Plane, xs, ys, method: int,
                           background: float) -> np.ndarray:
    """`getPixelInterpolated(double,double)`, the abstract at `:2001` and **four overrides.**

        ByteProcessor.java:298-315     BILINEAR (int)Math.round, BICUBIC (int)(v+0.5) clamped
                                       0..255, NONE getPixel((int)(x+.5),(int)(y+.5))
        ShortProcessor.java:341-358    the same three arms with a 65535 ceiling
        FloatProcessor.java:369-379    BILINEAR and BICUBIC through `floatToIntBits`, no clamp
        ColorProcessor.java:370-375    **no method test at all** — always bilinear

    **The RGB override is the reason `translate` has a detour and `rotate` does not have
    this one.** `ColorProcessor.getPixelInterpolated` (`:370-375`) never reads
    `interpolationMethod`, so there is nowhere for a bicubic RGB answer to come from — which
    is exactly the hole `translate:2411-2412`'s `interpolationMethod==BICUBIC && (this
    instanceof ColorProcessor)` guard steps around, by leaving into `filterRGB`. Delete the
    guard and an RGB bicubic translate silently becomes a bilinear one.

    **The out-of-range answer is a hard `0` and not the background**, on three of the four
    (`:299-300`, `:342-343`, `:371-372`, `:371`). The background is reached only from
    *inside* the bicubic gather's edge arm, which is why `_TRANSLATE_DUP_BACKGROUND` above is
    a live statement rather than a dead one and why the float arm — alone — has no
    out-of-range test on its bicubic branch at all.

    **This port answers in pixel values where ij1 answers in `int`s**, and for the three grey
    types that is the same number. For `GRAY32` it is not: `FloatProcessor`'s arms return
    `Float.floatToIntBits(...)` and its `putPixel(x,y,int)` (`:383-386`) reverses it, so
    ij1's currency through this method is the IEEE-754 **bit pattern**. The round trip is
    total and exact, and `0` — the out-of-range answer — is `intBitsToFloat(0) == 0.0f`, so
    working in values is faithful. That is the opposite of `_gather_samples`' finding one
    method away: there `get` versus `getf` forced a duplicated override, and here `getPixel`
    rather than `get` is what makes an override unnecessary.

    `background` is `getBackgroundValue()` as a parameter, `get_bilinear_interpolated_pixel`'s
    arrangement; `translate` below passes the duplicate's, which is always zero.
    """
    xs, ys = np.broadcast_arrays(np.asarray(xs, dtype=np.float64),
                                 np.asarray(ys, dtype=np.float64))
    if plane.image_type == COLOR_RGB:                           # ColorProcessor.java:370-375
        return _interpolated_or_zero(plane, xs, ys, rgb=True)
    if method == BICUBIC:                                       # :303-308 / :346-351 / :375
        values = get_bicubic_interpolated_pixel(plane, xs, ys, background)
        if plane.image_type == GRAY32:                          # FloatProcessor.java:376
            # `floatToIntBits((float)q)`, then `putPixel`'s `intBitsToFloat` — the `(float)`
            # narrowing and a NaN normalisation, and **no clamp** where the two integer arms
            # have two. `_translate_float_bits` is the round trip and why it is not free.
            return _translate_float_bits(values)
        ceiling = 255 if plane.image_type in (GRAY8, COLOR_256) else 65535
        value = np.trunc(values + 0.5).astype(np.int64)          # :304 / :347 — `(int)`, not
        return np.clip(value, 0, ceiling).astype(np.float64)     # Math.round; :305-306
    if method == BILINEAR:                                      # :299-302 / :342-345 / :371
        return _interpolated_or_zero(plane, xs, ys, rgb=False)
    # NONE — `getPixel((int)(x+0.5), (int)(y+0.5))` (`:314` and its three twins). A Java
    # `(int)` truncates toward zero, so a source coordinate of `-0.4` becomes `0` and reads a
    # pixel where `Math.floor` would have gone outside and read the zero.
    return _translate_get_pixel(plane,
                                np.trunc(xs + 0.5).astype(np.int64),
                                np.trunc(ys + 0.5).astype(np.int64))


def _interpolated_or_zero(plane: Plane, xs: np.ndarray, ys: np.ndarray,
                          rgb: bool) -> np.ndarray:
    """The bilinear arm the four overrides share — **and the `-1` that is missing from it.**

        if (x<0.0 || y<0.0 || x>=width-1 || y>=height-1)
            return 0;
        else
            return (int)Math.round(getInterpolatedPixel(x, y, pixels));

    `get_bilinear_interpolated_pixel` above is the *other* bilinear door and its test is
    `x>=-1 && x<width`, a whole pixel wider on both sides, with a clamp behind it. This one
    has no clamp and no margin: the last column and the last row are **outside**, because
    the bilinear stencil reads `x+1`. So a translate by a fraction of a pixel zeroes the far
    edge of the image rather than clamping it, and a rotation by the same fraction does not.
    Two methods in one class, forty lines apart, and the reference's `interp` group is what
    separates them.

    `rgb` is `ColorProcessor`'s arm, which takes no rounding here — `:938-967` adds the
    `+0.5` per channel inside the interpolation and packs under a forced `0xff000000`, so a
    bilinear translate of an RGB image returns an **opaque** pixel wherever it is inside and
    a fully transparent `0x00000000` wherever it is not.
    """
    margin = _INTERP_EDGE_MARGIN
    inside = ((xs >= 0.0) & (ys >= 0.0)                          # :299 / :342 / :371
              & (xs < plane.width - margin) & (ys < plane.height - margin))
    # Where `inside` is false ij1 has already returned; the substitution keeps the stencil's
    # `xbase+1` read in bounds so the whole grid can be gathered at once and masked after.
    xc = np.where(inside, xs, 0.0)
    yc = np.where(inside, ys, 0.0)
    values = _interpolated_pixels_at(plane, xc, yc)
    if rgb:
        return np.where(inside, values, 0).astype(np.int64)      # :372's `0`, alpha included
    if plane.image_type == GRAY32:                               # FloatProcessor.java:373
        values = _translate_float_bits(values)
    else:                                                        # :301 / :344
        values = image_plus.java_round_to_int_array(values).astype(np.float64)
    return np.where(inside, values, 0.0)


def _translate_get_pixel(plane: Plane, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """`getPixel(int,int)` over a grid — in bounds the pixel, outside it **zero**.

        ByteProcessor.java:243-248    `pixels[y*width+x]&0xff`, else 0
        ShortProcessor.java:288-293   `&0xffff`, else 0
        FloatProcessor.java:302-307   `Float.floatToIntBits(...)`, else 0
        ColorProcessor.java:295-300   the packed int, else 0

    **Four overrides and the same `else return 0`**, which is what makes the band a
    translation vacates black on every type — not the processor's background, and not the
    toolbar's. Reading `translate` alone would suggest `ip2.setBackgroundValue(0.0)` two
    lines above is what fills it; it is not, and on a *signed* 16-bit image the difference is
    visible: `rotate` writes `bgValue+32768` through `ShortProcessor.java:761`, so its
    vacated corners are calibrated **zero**, while this returns a raw `0` that a signed image
    reads as **-32768**. Same submenu, two rows, one grey and one black.

    The float arm's `0` is a *bit pattern* and `putPixel` turns it back into `0.0f`, so in
    values this is one rule for all four.
    """
    inside = ((xs >= 0) & (xs < plane.width)                     # :243 / :288 / :302 / :295
              & (ys >= 0) & (ys < plane.height))
    xc = np.where(inside, xs, 0)
    yc = np.where(inside, ys, 0)
    values = plane.pixels[yc, xc]
    if plane.image_type == COLOR_RGB:
        return np.where(inside, values.astype(np.int64), 0)
    if plane.image_type == GRAY32:                               # FloatProcessor.java:304
        return np.where(inside, _translate_float_bits(values), 0.0)
    return np.where(inside, values.astype(np.float64), 0.0)


def _translate_float_bits(values: np.ndarray) -> np.ndarray:
    """`Float.floatToIntBits(v)` then `putPixel`'s `Float.intBitsToFloat` — **and it is not the
    identity.**

        FloatProcessor.java:304   return Float.floatToIntBits(pixels[y*width+x]);
        FloatProcessor.java:385   pixels[y*width + x] = Float.intBitsToFloat(value);

    `floatToIntBits`' contract is *"If the argument is NaN, the result is 0x7fc00000"* —
    `floatToRawIntBits` is the one that keeps a payload. So the round trip every arm of
    `translate` performs on a 32-bit image **normalises every NaN to the canonical quiet
    one**, and a translation by `(0, 0)` — which copies each pixel to itself through
    `getPixel`/`putPixel` — is therefore *not* a no-op on a specimen carrying a payload NaN.

    **This was found by a cell and not by reading.** The first transcription returned the
    pixel unchanged and `docs/wayfinder/translator-reference.tsv`'s `f32` rows disagreed on
    **29** of 1,487 compared cells, the plainest of them `None @0.0,0.0`, where PyFiji's
    digest was the *input's* and ij1's was not. `f32`'s `0x7FC0DEAD` is in the recipe for
    exactly this reason — a specimen with only canonical NaNs would have agreed and said
    nothing.

    Infinities and the negative zero survive, which is why the recipe carries all three: only
    the NaN payload is lost, so this is one bit pattern's worth of behaviour and not a
    wholesale requantisation.
    """
    narrowed = values.astype(np.float32)
    return np.where(np.isnan(narrowed),
                    np.float32(np.nan), narrowed).astype(np.float64)


def _translate_put(plane: Plane, values: np.ndarray) -> np.ndarray:
    """`putPixel(int,int,int)`, **four overrides and only two of them clip.**

        ByteProcessor.java:225-231     clipped to 0..255, then `(byte)`
        ShortProcessor.java:360-366    clipped to 0..65535, then `(short)`
        FloatProcessor.java:383-386    `Float.intBitsToFloat(value)` — no clip, a bit cast
        ColorProcessor.java:377-380    the int, stored raw

    Transcribed although **no arm of `translate` can reach either clip**: the bicubic arms
    clamp inside `getPixelInterpolated`, the bilinear arms round a convex combination of
    in-range samples, and the integer arm copies a pixel. That is a reading and not an
    assumption — the reference's `translate` group sweeps `65535`, `255` and a 32-bit
    specimen carrying `±inf` and `NaN`, and the clip moves no cell. Written as the clip
    anyway, because a later caller with a wider source is what it is there for.
    """
    if plane.image_type == COLOR_RGB:                            # ColorProcessor.java:379
        return values.astype(np.int64).astype(plane.pixels.dtype)
    if plane.image_type == GRAY32:                               # FloatProcessor.java:385
        return values.astype(np.float32)
    ceiling = 255 if plane.image_type in (GRAY8, COLOR_256) else 65535
    return np.clip(values, 0, ceiling).astype(plane.pixels.dtype)


def translate_cast(value: float) -> int:
    """The `(int)` in `ip2.getPixel(x-(int)xOffset, ...)`, ImageProcessor.java:2407.

    `float_int` with a name of its own, so the one decision — *Java's narrowing cast, which
    saturates, and not Python's `int`, which does not* — is a single seam the mutant harness
    can delete. `tests/test_translator.py::MUTANTS_WORTH`'s
    `java_cast_is_pythons_int` is what it is worth.
    """
    return float_int(value)                                      # :2407


def translate_integer_offsets(x_offset: float, y_offset: float) -> bool:
    """`xOffset==(int)xOffset && yOffset==(int)yOffset`, ImageProcessor.java:2403.

    **The cast saturates and the comparison is what notices.** `translate_cast` is Java's
    `(int)`, so an offset of `3e9` casts to `Integer.MAX_VALUE`, fails the equality, and sends
    a *whole-number* offset down the **interpolated** arm — where `x-xOffset` is then a double
    and the nearest-neighbour path is not taken. Python's `int()` would have agreed with itself
    and taken the other branch.

    Public because the reference reads the same predicate off ij1 and re-deriving it in
    `tools/translator_survey.py` would be two spellings of one statement — and because
    `translator.translator_offsets_are_whole` is `Translator.showDialog:45`'s dead local
    written against it.
    """
    return (x_offset == translate_cast(x_offset)                 # :2403
            and y_offset == translate_cast(y_offset))


def _translate_dup_background(plane: Plane) -> float:
    """`ip2.setBackgroundValue(0.0)`, ImageProcessor.java:2402 — as its own statement.

    A seam rather than an expression inline, because *deleting* it is a thing a reader could
    do and the reference can price: without the call the duplicate keeps the background
    `createProcessor` gave it, which is `background_value(plane, None)` — `255` on a
    `ByteProcessor` (`ByteProcessor.java:18`) and `-1` on a `ColorProcessor`. That is the
    mutant `tests/test_translator.py` calls `dup_keeps_its_class_background`.
    """
    return set_background_value(plane, _TRANSLATE_DUP_BACKGROUND)


def translate(plane: Plane, x_offset: float, y_offset: float, rect=None,
              method: int = NONE) -> Plane:
    """`translate(double,double)`, ImageProcessor.java:2400-2421 — **one method, no override.**

        ImageProcessor ip2 = this.duplicate();
        ip2.setBackgroundValue(0.0);
        boolean integerOffsets = xOffset==(int)xOffset && yOffset==(int)yOffset;
        if (integerOffsets || interpolationMethod==NONE) {
            for (int y=roiY; y<(roiY + roiHeight); y++)
                for (int x=roiX; x<(roiX + roiWidth); x++)
                    putPixel(x, y, ip2.getPixel(x-(int)xOffset, y-(int)yOffset));
        } else {
            if (interpolationMethod==BICUBIC && (this instanceof ColorProcessor))
                ((ColorProcessor)this).filterRGB(ColorProcessor.RGB_TRANSLATE, xOffset, yOffset);
            else
                for (...) putPixel(x, y, ip2.getPixelInterpolated(x-xOffset, y-yOffset));
        }

    1. IT IS THE ONLY GEOMETRY DOOR IN THIS CLASS THAT IS NOT ABSTRACT
    ==================================================================
    `rotate` (`:2393`), `resize` (`:2300`) and `scale` (`:2343`) are all `abstract` with four
    overrides apiece — sixty near-identical lines per class and a per-type cast at the end of
    each. This one is **concrete and overridden nowhere**, and the reason is the currency:
    it moves pixels through `getPixel`/`putPixel`/`getPixelInterpolated`, which are the `int`
    accessors every subclass already types for itself, so there is nothing left for a
    subclass to say. `image_processor.rotate` is four overrides behind one function because
    they differ; this is one function because ij1 has one.

    2. THE ARM TEST IS A DISJUNCTION, SO `NONE` REACHES THE INTEGER LOOP WITH A FRACTION
    ===================================================================================
    `integerOffsets || interpolationMethod==NONE` (`:2404`) means a *nearest-neighbour*
    translate by 3.7 takes the **integer** loop, where `(int)3.7` truncates to 3 — and not
    `getPixelInterpolated`'s `NONE` arm, which would have rounded `x-3.7` to the nearest
    pixel and shifted by 4. The two disagree by a whole pixel over the 0.5..1.0 fraction, and
    the branch nobody would predict is the one ij1 takes. `Translator`'s static
    `interpolationMethod` is `NONE` (`Translator.java:17`) and `showDialog:46-47` forces it
    to `NONE` for **every macro**, so this is the arm the row is graded on.

    3. AND THE OFFSETS ARE SUBTRACTED, WHICH PUTS THE DETOUR ONE BRANCH DEEPER THAN IT READS
    ========================================================================================
    The RGB-bicubic detour at `:2411-2412` sits inside the `else`, so it is unreachable for
    any whole-number offset — a bicubic RGB translate by 15 is three `getPixel` copies and
    never touches `filterRGB`. `Rotator` has no such asymmetry: its detour is at the top of
    `ColorProcessor.rotate`.

    4. THE SELECTION BOUNDS THE WRITE AND NOT THE READ
    ==================================================
    Both loops run over the ROI, and `ip2` is a duplicate of the **whole** image, so a
    translate inside a selection pulls pixels in from outside it. Only the vacated part of
    the selection that maps off the *image* goes to zero.

    `method` is a parameter on `set_interpolation_method`'s reason — `Plane` carries no
    interpolation field (ADR 0007). The plane comes back new, as everywhere else here.
    """
    x, y, roi_width, roi_height = set_roi(plane, rect)
    # `ip2 = this.duplicate(); ip2.setBackgroundValue(0.0)` (`:2401-2402`). The duplicate is
    # `plane` itself, because nothing below writes to it — ij1 needs the copy only because it
    # writes into `pixels` while reading, and `out_pixels` below is that copy from the other
    # side.
    dup_background = _translate_dup_background(plane)
    integer_offsets = translate_integer_offsets(x_offset, y_offset)          # :2403
    out_pixels = plane.pixels.copy()
    if roi_width <= 0 or roi_height <= 0:
        # `set_roi` makes a rectangle wholly outside the image `0,0,0,0`, and ij1's
        # `for (y=roiY; y<roiY+roiHeight; ...)` never enters.
        return plane.like(out_pixels)
    rows = np.arange(y, y + roi_height, dtype=np.float64)
    cols = np.arange(x, x + roi_width, dtype=np.float64)
    if integer_offsets or method == NONE:                                    # :2404
        dx = translate_cast(x_offset)                                        # :2407's `(int)`
        dy = translate_cast(y_offset)
        values = _translate_get_pixel(plane,
                                      (cols[None, :] - dx).astype(np.int64),
                                      (rows[:, None] - dy).astype(np.int64))
    elif plane.image_type in _TRANSLATE_RGB_DETOUR and method == BICUBIC:    # :2411-2412
        return _translate_rgb_bicubic(plane, x_offset, y_offset,
                                      (x, y, roi_width, roi_height))
    else:                                                                    # :2415
        values = get_pixel_interpolated(plane, cols[None, :] - x_offset,
                                        rows[:, None] - y_offset, method, dup_background)
    out_pixels[y:y + roi_height, x:x + roi_width] = _translate_put(plane, values)
    return plane.like(out_pixels)


def _translate_rgb_bicubic(plane: Plane, x_offset: float, y_offset: float,
                           rect) -> Plane:
    """`filterRGB(RGB_TRANSLATE, xOffset, yOffset)`, ColorProcessor.java:701-810.

        r.setBackgroundValue((bgColor&0xff0000)>>16);      :713-715
        r.setInterpolationMethod(interpolationMethod);     :716-718
        case RGB_TRANSLATE: r.translate(arg, arg2); g...; b...;   :783-789
        setRGB(R, G, B);                                   :807

    **`filterRGB`'s three `setBackgroundValue` calls are dead for this arm**, and that is the
    finding: each channel's own `translate` immediately duplicates itself and sets *that*
    copy's background to `0.0` (`ImageProcessor.java:2402`), which is the only background any
    read consults. So the split-channel path cannot see `bgColor` either, and the whole of
    `translate` has exactly one background on every type and every arm — zero.

    The three `setInterpolationMethod` calls at `:716-718` are **not** dead: without them the
    channels would arrive with `NONE`, take the integer loop, and truncate the offset. That
    asymmetry between two adjacent triples of statements is why this is a function rather
    than three inline lines.

    `setRGB:578` is `0xff000000 | …` over the **whole** array, so this arm rewrites the alpha
    byte of pixels the selection never covered — `rotate`'s sixth section, from the other
    door, and the same one statement.
    """
    x, y, roi_width, roi_height = rect
    packed = plane.pixels.astype(np.int64)
    out = np.zeros(plane.pixels.shape, dtype=np.int64)
    for shift in (16, 8, 0):                                    # r, g, b — :707-712
        channel = Plane(((packed >> shift) & 0xFF).astype(np.uint8), GRAY8)      # :527-537
        moved = translate(channel, x_offset, y_offset,
                          (x, y, roi_width, roi_height), method=BICUBIC)
        out |= (moved.pixels.astype(np.int64) & 0xFF) << shift   # :578
    out |= np.int64(_RGB_BICUBIC_ALPHA)                         # :578, the forced alpha
    return plane.like(out.astype(plane.pixels.dtype))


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
    from pyfiji.ij1 import byte_processor, color_processor, float_processor, short_processor

    if dst.image_type in (GRAY8, COLOR_256):
        return byte_processor.copy_bits(dst, src, xloc, yloc, mode)
    if dst.image_type == GRAY16:
        return short_processor.copy_bits(dst, src, xloc, yloc, mode)
    if dst.image_type == GRAY32:
        return float_processor.copy_bits(dst, src, xloc, yloc, mode)
    return color_processor.copy_bits(dst, src, xloc, yloc, mode)


def is_signed_16_bit(plane: Plane) -> bool:
    """`isSigned16Bit()`, ShortProcessor.java:1264-1266 — **a third spelling of "signed"**.

        return cTable!=null && cTable[0]==-32768f && cTable[1]==-32767f;

    `false` at `ImageProcessor.java:2847-2849` and overridden only on `ShortProcessor`, so
    every other pixel type answers no by inheritance rather than by argument.

    This is **not** `Calibration.isSigned16Bit`, which PyFiji already has: that one reads the
    calibration *function* and its coefficients (`Calibration.java:489-492`), this one reads
    two entries of the resulting *table*. Two predicates over two different fields for one
    concept, and they can disagree — a calibration whose coefficients are `(-32768, 1)` gives
    both `true`, but a table installed directly with `setCalibrationTable` gives only this one,
    and a 16-bit image whose function is `NONE` gives only `Calibration`'s a `false` it would
    have given anyway. Named here rather than delegated so that a reader following
    `ShortProcessor.process`'s `offset` lands on the test ij1 actually makes.

    A `Plane` carries `c_table` for `convert_to_float`'s sake (see the class docstring), so
    the field this reads is already there and nothing had to be added to hold it.
    """
    table = plane.c_table
    if table is None:
        return False
    return (len(table) >= 2
            and float(table[0]) == -32768.0 and float(table[1]) == -32767.0)


def multiply(plane: Plane, value: float) -> Plane:
    """`multiply(double)`, ImageProcessor.java:2178 and three overrides — **and the range**.

    Java gets this dispatch from the vtable and takes one of *two* routes, because `process`
    is `private`:

        ByteProcessor    no override -> ImageProcessor.process, the 256-entry LUT
        ColorProcessor   no override -> the same LUT, over all three samples
        ShortProcessor   :603        -> its own process, per pixel, offset and clamped
        FloatProcessor   :531        -> its own process, per pixel, float32 and unclamped

    **The display range is what this function adds over the four arms**, and it is a different
    rule per type rather than a detail:

    * `ShortProcessor.process` reads `getMin()`/`getMax()` at `:481-484` **before** the switch,
      for every op including MULT. On a processor whose range was unset that is a
      `findMinAndMax` over the **pre**-multiply pixels, cached — so a 16-bit multiply leaves a
      range describing pixels that no longer exist. Read here, before delegating, because
      `short_processor.multiply` is handed pixels and cannot know whether the range was set.
    * `FloatProcessor.process` reads them only inside `if (op==INVERT)`, so `minMaxSet` is
      untouched and the *next* `getMin()` rescans the new pixels. `Plane.range()` does exactly
      that when `dmin` is `None`, so this arm carries nothing forward.
    * `ByteProcessor` and `ColorProcessor` hold `min`/`max` as field initialisers with no scan
      behind them, so there is nothing to read and nothing to move.

    Measured on one specimen and one argument: #95's `mult ramp16` row at `value=0` comes back
    with `dmin/dmax` of `0/255` — the ramp's own range — while `mult f32` at `value=0` comes
    back `0/0`, the range of the zeros it just wrote.

    **There is no `roi` parameter, and the reason is arithmetic rather than convenience.** ij1
    walks `roiX/roiY/roiWidth/roiHeight`; every MULT arm is a per-pixel expression over a table
    or a scalar, so a roi is purely the loop's bounds and slicing the caller's array is exact.
    `tools/image_math_survey.py`'s `roi` group drives it that way against ij1's own rows. It
    would *not* be exact for `INVERT`, `GAMMA`, `LOG` or `EXP`, whose 16-bit arms read the
    whole plane's range inside the loop — so the claim is about MULT and stops there.
    """
    return process(plane, MULT, value)


def process(plane: Plane, op: int, value: float, roi=None) -> Plane:
    """`process(op, value)` across all four processors — **and the display range is the seam**.

    Java gets this dispatch from the vtable and takes one of *two* routes, because
    `ImageProcessor.process` is `private`:

        ByteProcessor    no override -> ImageProcessor.process, the 256-entry LUT
        ColorProcessor   no override -> the same LUT, over all three samples
        ShortProcessor   :479        -> its own process, per pixel, offset and clamped
        FloatProcessor   :446        -> its own process, per pixel, float32 and unclamped

    `multiply` above is this function at `MULT` and keeps its own docstring because #95's
    findings are recorded there. What this adds over the four arms is the same thing
    `multiply` always added — **the range, whose rule is per type rather than a detail**:

    * `ShortProcessor.process` reads `getMin()`/`getMax()` at `:481-485` **before** the
      switch, for every op. On a processor whose range was unset that is a `findMinAndMax`
      over the **pre**-op pixels, cached — so a 16-bit `Process ▸ Math` row leaves a range
      describing pixels that no longer exist. Read here, before delegating, because
      `short_processor.process` is handed pixels and cannot know whether the range was set.
      It is also read *for* the arms: `LOG` and `EXP` scale by `max2`, so on 16-bit the
      **display range is an input to the arithmetic** and not only to the drawing.
    * `FloatProcessor.process` reads them only inside `if (op==INVERT)`, so `minMaxSet` is
      untouched and the *next* `getMin()` rescans the new pixels.
    * `ByteProcessor` and `ColorProcessor` hold `min`/`max` as field initialisers with no
      scan behind them, so there is nothing to read and nothing to move.

    **`roi` is a parameter here where `multiply` refuses one, and the difference is the
    16-bit arms.** ij1 walks `roiX/roiY/roiWidth/roiHeight` inside the loop but reads the
    range *outside* it, so a roi decides which pixels are written and nothing else — which
    is why slicing is exact even for `LOG` on a `ShortProcessor`, whose scale came from the
    whole plane. `multiply`'s docstring says a roi *would not* be safe to slice for
    `INVERT`/`GAMMA`/`LOG`/`EXP`; that sentence was about slicing without carrying the
    range, and this function carries it. The two claims agree and the second is the general
    one.
    """
    from pyfiji.ij1 import byte_processor, color_processor, float_processor, short_processor

    if roi is not None:
        x, y, w, h = roi
        # **The range is resolved on the whole plane and handed to the window**, and it has
        # to be spelled rather than left to `plane.like`: a plane whose range was never set
        # carries `dmin=None`, and a window built from it would scan *its own* pixels for
        # `max2` where ij1 scanned the plane's. The bug that would cause is silent — a `LOG`
        # inside a selection scaled by the selection's brightest pixel — and it shows up
        # only on the arms that read the range, which is why it is written here rather than
        # in the arm.
        lo, hi = plane.range()                                  # :481-485, on the plane
        window = plane.like(plane.pixels[y:y + h, x:x + w], dmin=lo, dmax=hi)
        done = process(window, op, value)
        pixels = plane.pixels.copy()
        pixels[y:y + h, x:x + w] = done.pixels
        return process(plane, op, value).like(pixels)

    if plane.image_type in (GRAY8, COLOR_256):
        return plane.like(byte_processor.process(plane.pixels, op, value))
    if plane.image_type == COLOR_RGB:
        if op == SET:
            # `ColorProcessor.set(double)` is an override, not an arm of the table — see
            # `color_processor.set_value` for the three things that follow from it.
            return plane.like(color_processor.set_value(plane.pixels, value))
        return plane.like(color_processor.process(plane.pixels, op, value))
    if plane.image_type == GRAY16:
        lo, hi = plane.range()                                  # :481-485
        pixels = short_processor.process(plane.pixels, op, value,
                                         is_signed_16_bit(plane), lo, hi)
        return plane.like(pixels, dmin=lo, dmax=hi)
    return plane.like(float_processor.process(plane.pixels, op, value))


def threshold(plane: Plane, level: int) -> Plane:
    """`threshold(int)`, abstract at ImageProcessor.java:2285 — **and two of four are `{}`**.

        ByteProcessor.java:1187-1189    threshold(level+1, 255)
        ShortProcessor.java:1202-1210   0 or (short)255, then findMinAndMax()
        FloatProcessor.java:1105        public void threshold(int level) {}
        ColorProcessor.java:1416        public void threshold(int level) {}

    The two empty bodies are the finding, not the omission. `docs/wayfinder/smfret-calls.md`
    records that smFRETanalyzer's `createOverlapMask` calls `imp.threshold(190)` and then
    depends on the result being 0 or 255 — so **the plugin is one image type away from a
    silent no-op**: had `overlapSumImage` come back 32-bit rather than 16-bit, this call would
    have done nothing, `multiply(1.0/255.0)` would have scaled the whole plane, and every mask
    would have been uniform with no error anywhere. #95's `pair` group is that pair of lines on
    all four types, and the 32-bit row is the one that shows it.

    Transcribed as the identity rather than as a refusal, because an empty body is what ij1
    does and a `NotTranscribed` here would report a PyFiji gap where there is none.

    **No `roi`.** Unlike `multiply` above this is not a choice: both implemented arms loop
    `i<width*height` and ignore the processor's roi outright. Asserted, not assumed — #95's
    `roi` group calls both methods at the same rectangle and the three thresholded digests are
    identical.

    `findMinAndMax` is the other asymmetry: `ShortProcessor` calls it at `:1209` and
    `ByteProcessor` does not, so a 16-bit threshold moves the display range and an 8-bit one
    cannot. The scan returns early when `fixedScale` is set (`ShortProcessor.java:71-72`),
    which is exactly when `dmin` is not `None` here, so the carried range is conditional.
    """
    from pyfiji.ij1 import byte_processor, short_processor

    if plane.image_type in (GRAY8, COLOR_256):
        return plane.like(byte_processor.threshold(plane.pixels, level))
    if plane.image_type == GRAY16:
        pixels, scanned = short_processor.threshold(plane.pixels, level)
        if plane.dmin is not None:
            # `findMinAndMax` returned early: `setMinAndMax` set `fixedScale`, and the scan
            # at `:1209` is the only thing that would have moved the range.
            return plane.like(pixels)
        return plane.like(pixels, dmin=scanned[0], dmax=scanned[1])
    return plane                                # FloatProcessor:1105 / ColorProcessor:1416


# ---------------------------------------------------------------------------
# `setColor(Color)` and the index lookup under it, arrived with
# [#304](https://github.com/aseeber/PyFiji/issues/304) because `Edit > Cut` clears the
# selection to `Toolbar.getBackgroundColor()` and nothing here could turn a colour into
# a value. `setValue(double)` below is the *other* door onto the same field and was the
# only one PyFiji had.
# ---------------------------------------------------------------------------

def best_index(plane: Plane, color) -> int:
    """`getBestIndex(Color)`, ImageProcessor.java:248-292 — the nearest LUT entry.

    `color` is an `(r, g, b)` triple, which is what `toolbar.FOREGROUND_COLOR` and
    `BACKGROUND_COLOR` already are (`prefs.FCOLOR`/`BCOLOR` parse to one).

    Squared Euclidean distance over the palette, **first** minimum wins (`:284`'s strict
    `<`) and the loop breaks on an exact hit (`:288-289`). A `Plane` with no palette is
    `cm==null`, so `:250-251`'s `makeDefaultColorModel()` supplies the grey ramp — which is
    why this takes the plane rather than a palette: *no palette* is a value here, not a
    missing argument.

    **The weighting branch at `:273-278` fires on a non-grey colour only, and only against
    the default model.** It scales the *query* by three times `ColorProcessor`'s luminance
    weights, so a saturated red is compared as though it were its own grey level. Both
    toolbar colours on the team's install are grey — white `(255,255,255)` and black
    `(0,0,0)` — so the branch is transcribed and fires on neither; a user who has set a
    coloured background reaches it. `ColorProcessor.getWeightingFactors` is
    `color_processor.weighting_factors()` — **live, not the default tuple**, because
    `Edit > Options > Conversions`' weighted checkbox moves it, so the index a coloured
    background maps to depends on a preference. The `icm==defaultColorModel` half is the reference
    *identity* test in ij1: a palette that happens to equal the ramp but was installed by
    somebody is a different object and does **not** take this branch. PyFiji spells that as
    `palette is None`, which is the same distinction stored the other way up.

    NOT TRANSCRIBED: the threshold dance at `:252-257`, which resets and restores a
    threshold so the *unthresholded* LUT is read. `Plane` has no threshold — `ImagePlus`
    owns it (`image_plus.set_threshold`) and never pushes it into the palette here, so
    there is no thresholded LUT for this to have to see past.
    """
    from pyfiji.ij1 import awt_image, color_processor

    palette = plane.palette
    default = palette is None                                  # `:250-251`, `cm==null`
    if default:
        palette = awt_image.grey_ramp_palette()                # `:2668-2681`
    palette = np.asarray(palette, dtype=np.int64)
    r1, g1, b1 = (int(v) for v in color)
    if not (r1 == g1 and g1 == b1) and default:                # `:273`
        w = color_processor.weighting_factors()                # `:274`
        r1 = image_plus.java_round(3 * r1 * w[0])              # `:275-277`
        g1 = image_plus.java_round(3 * g1 * w[1])
        b1 = image_plus.java_round(3 * b1 * w[2])
    # `:280-290` — argmin over the map, ties to the lowest index, which is numpy's
    # `argmin` and is ij1's strict `<` written the short way.
    d = ((palette[:, 0] - r1) ** 2 + (palette[:, 1] - g1) ** 2
         + (palette[:, 2] - b1) ** 2)
    return int(np.argmin(d))


def color_value(plane: Plane, color):
    """`setColor(Color)`, four overrides — **and only two of them are `getBestIndex`**.

        ByteProcessor.java:324-327   `fgColor = getBestIndex(color)`
        ColorProcessor.java:113-116  `fgColor = color.getRGB()` — no index at all
        ShortProcessor.java:987-1000 three arms around the index
        FloatProcessor.java:1020-1030 the same three, `fillColor` instead of `fgColor`

    Returns the *value* a subsequent `fill` writes, in the plane's own dtype — the same
    contract `fill_value` has, so the two are interchangeable at a `fill` call site. Which
    is the whole reason it is a function returning a value rather than a setter: ij1 keeps
    `fgColor` on the processor and a frozen `Plane` cannot (ADR 0007).

    **The 16- and 32-bit rescale is the finding, and `Edit > Cut` is where it shows.**
    `:999`'s `fgColor = (int)(getMin() + (getMax()-getMin())*(bestIndex/255.0))` maps the
    palette index back through the *display range*, so filling a 16-bit image with black is
    not filling it with zero unless the range starts at zero. The middle arm at `:993-997`
    is what rescues that for black specifically: index 0, a display minimum above zero and
    a colour whose RGB is exactly 0 gives a literal 0 (or 32768 when signed), **not**
    `getMin()`. Specimen b of the effect reference is exactly this input — 16-bit, display
    60000..65535, background black — and the arm is why its `Cut` writes 0 rather than
    60000. Take that arm away and `docs/wayfinder/command-effects.b.tsv:92`'s
    `img.px=95e1f19c>79ddcc9d` does not reproduce.

    **The first arm (`:990-992`) is `getMin()==0 && getMax()==0` and NOT "the range was
    never set", and [#571](https://github.com/aseeber/PyFiji/issues/571) corrected it.** It
    used to read `plane.dmin is None and plane.dmax is None`, on the reading that `range()`
    answers a scan for 16- and 32-bit so the literal test had to be on the fields — which is
    true of where the number comes from and false of what the number is. ij1's `getMin()`
    *is* that scan (`ShortProcessor.java:248-250`, `FloatProcessor.java:145-147`, both
    `if (!minMaxSet) findMinAndMax()`), so the arm is taken when the image **is all zeros**,
    not when nobody has set a range; and `Plane.range()` is the same four methods. The old
    test was wrong in both directions — it refused a 16-bit image with pixels and no
    explicit range, where ij1 takes the `else` arm, and it would have taken the `else` arm
    for a plane whose range was deliberately set to `(0, 0)`, where ij1 takes this one.
    `StackLabeler.drawLabel:245` is the caller that found it: `command-effects.tsv:191`'s
    specimen b is 16-bit, carries no display range, and draws a white label.

    The arm also calls `setMinAndMax(0,255)` in ij1 (`ShortProcessor.java:990-992`,
    `FloatProcessor.java:1023-1025`) before returning `bestIndex`; since the plane is
    frozen, this returns `fill_value(plane, index)` directly.

    `isSigned16Bit` is `image_processor.is_signed_16_bit`, the calibration test, so the
    32768 arm is reachable and is not an ij1 quirk about the dtype.
    """
    if plane.image_type == COLOR_RGB:                          # ColorProcessor.java:114
        r, g, b = (int(v) for v in color)
        return np.uint32(0xFF000000 | (r << 16) | (g << 8) | b)
    index = best_index(plane, color)
    if plane.image_type in (GRAY8, COLOR_256):                 # ByteProcessor.java:326
        return fill_value(plane, index)
    # The three arms `ShortProcessor` and `FloatProcessor` share.
    lo, hi = plane.range()                                     # `getMin()`, `getMax()`
    if index > 0 and lo == 0.0 and hi == 0.0:                  # ShortProcessor.java:990
        return fill_value(plane, index)                        # :991 / :1024
    rgb = (int(color[0]) << 16) | (int(color[1]) << 8) | int(color[2])
    if index == 0 and lo > 0.0 and rgb == 0:                   # `:993`, `:1026`
        if plane.image_type == GRAY16 and is_signed_16_bit(plane):
            return fill_value(plane, 32768)                    # `:995`
        return fill_value(plane, 0.0)                          # `:997`, `:1027`
    # `:999` casts `(int)` and `:1029` casts `(float)`; `fill_value` is already that
    # dispatch, so the raw double goes in and the per-type cast happens once.
    return fill_value(plane, lo + (hi - lo) * (index / 255.0))        # `:999`, `:1029`


def global_background_value(plane: Plane):
    """`setGlobalBackgroundColor()`, ImageProcessor.java:473-479 — **two toolbar statics,
    and only one of them is ever written.**

        double value = Toolbar.getBackgroundValue();
        if (Double.isNaN(value))
            setColor(Toolbar.getBackgroundColor());
        else
            setValue(value);

    Returns the value a subsequent `fill` writes, which is `color_value`'s contract and
    `fill_value`'s, so all three are interchangeable at a `fill` call site.

    **The NaN arm is the live one on every session PyFiji can start.**
    `Toolbar.backgroundValue` is `Double.NaN` at its declaration (`Toolbar.java:105`) and
    its only writer is `setBackgroundValue` (`:997-999`), which the macro function
    `setBackgroundColor(r,g,b)` calls and nothing else does — `Toolbar.setBackgroundColor`
    resets it back to NaN (`:964`). `ij1/toolbar.py` has no writer at all, which is why
    `toolbar.BACKGROUND_VALUE` is a constant there rather than a variable here. So a caller
    always reaches `setColor(Toolbar.getBackgroundColor())`, and the two-line indirection is
    transcribed rather than collapsed because the *other* arm is what a macro selects.

    The distinction is not academic for 16- and 32-bit planes: `setValue(value)` is the raw
    number and `setColor(Color)` runs it through `getBestIndex` and back out through the
    display range (`color_value`'s own docstring), so the same black background is `0` one
    way and `getMin()` the other.
    """
    from pyfiji.ij1 import toolbar

    value = toolbar.BACKGROUND_VALUE                      # :474
    if value != value:                                    # :475, Double.isNaN
        return color_value(plane, toolbar.BACKGROUND_COLOR)           # :476
    return fill_value(plane, value)                       # :478


def fill_value(plane: Plane, value: float):
    """`setValue(double)`, one override per subclass — **and the clamp is per type**.

        ByteProcessor.java:335-339      `(int)value`, clamped to 0..255
        ShortProcessor.java:1010-1014   `(int)value`, clamped to 0..65535
        FloatProcessor.java:1040-1042   `(float)value` — neither clamped nor truncated
        ColorProcessor.java:129-131     `(int)value`, and **no clamp at all**

    ij1 keeps this on the processor as `fgColor` (or `fillColor` on the float one) and the
    drawing methods read it later, so `setColor(int)` at `:429-431` is `setValue` and
    nothing else. A frozen `Plane` has no such field — ADR 0007 — so the two fills below
    take the value as an argument and this function is the whole of what the setter did.

    **The truncation is not a rounding.** `(int)100.9` is 100 and `(int)-1.5` is -1, both
    toward zero, which is Python's `int()` and not `round()`. smFRETanalyzer fills with
    `100`, `1` and `0` and would not notice; a caller filling with a computed value would.
    """
    if plane.image_type == GRAY32:                      # FloatProcessor.java:1041
        return np.float32(value)
    v = int(value)                                      # `(int)value`, toward zero
    if plane.image_type in (GRAY8, COLOR_256):          # ByteProcessor.java:336-338
        return np.uint8(min(max(v, 0), 255))
    if plane.image_type == GRAY16:                      # ShortProcessor.java:1011-1013
        return np.uint16(min(max(v, 0), 65535))
    return np.uint32(v & 0xFFFFFFFF)                    # ColorProcessor.java:130


def fill(plane: Plane, rect, value: float, mask=None) -> Plane:
    """`fill()` (`:1718-1720`) and the four `fill(ImageProcessor)` overrides, in one.

    `fill()` is `process(FILL, 0.0)` over the roi **rectangle**; `fill(mask)` is the same
    rectangle with the mask's non-zero pixels only. Both are per-subclass in ij1 and none of
    the four differ in anything but the field they read, which `fill_value` above already
    holds — so the four are one function here and the dispatch is in the value.

    **The size guard is transcribed and is unreachable through the two callers below.** Every
    override refuses when the mask is not the roi's size (`ByteProcessor.java:226-230` retries
    through `getMask()` first, and the other three just return), but `set_roi_mask` has
    already reconciled the two — that is `:878-879`'s job. Kept because this function is
    reachable directly and a caller passing an unclipped mask should get ij1's answer, which
    is silence rather than an exception.

    Returns a new `Plane`; ij1 draws in place and PyFiji's is frozen, the same arrangement
    `multiply` and `threshold` above have.
    """
    x, y, w, h = set_roi(plane, rect)                   # `:1324`, and its intersection
    if w <= 0 or h <= 0:                                # `:860-865`, an empty roi
        return plane
    pixels = plane.pixels.copy()
    region = pixels[y:y + h, x:x + w]                   # a view, so this writes through
    if mask is None:
        region[...] = fill_value(plane, value)
    else:
        mask = np.asarray(mask)
        if mask.shape != (h, w):                        # ByteProcessor.java:226-230
            return plane
        region[mask != 0] = fill_value(plane, value)
    return plane.like(pixels)


def fill_rect(plane: Plane, x: int, y: int, width: int, height: int, value: float) -> Plane:
    """`fillRect`, ImageProcessor.java:1323-1327 — `setRoi`, `fill`, `resetRoi`.

    So the whole of it is `set_roi`'s intersection: a rectangle hanging off an edge is
    silently clipped and one wholly outside paints nothing, neither of which raises.
    smFRETanalyzer's `createOverlapMask` draws its two allowed regions with this and its
    rectangles are inside the image, so the clip is transcribed rather than measured there.
    """
    return fill(plane, (x, y, width, height), value)


def _oval_polygon(x: int, y: int, width: int, height: int) -> tuple[list[int], list[int]]:
    """`new OvalRoi(x, y, w, h).getPolygon()`, OvalRoi.java:317-334."""
    from pyfiji.ij1 import oval_mask
    from pyfiji.ij1.wand import Wand

    # `new OvalRoi(x, y, w, h)` clamps both up to 1 (`Roi.java:147-148`), so a degenerate box
    # paints one pixel rather than nothing — and `oval_mask.get_mask` cannot do it, because a
    # zero there is a direct caller's and its own docstring says so. smFRETanalyzer passes
    # `2r+1` with `r >= 1` and never reaches this; it is here so the two answers agree.
    width, height = max(int(width), 1), max(int(height), 1)
    wand = Wand(oval_mask.get_mask(width, height))              # OvalRoi.java:325-326
    wand.auto_outline(width // 2, height // 2, 255, 255)        # OvalRoi.java:327
    xs = [px + x for px in wand.xpoints[:wand.npoints]]         # OvalRoi.java:328-332
    ys = [py + y for py in wand.ypoints[:wand.npoints]]
    return xs, ys


def draw_oval(plane: Plane, x: int, y: int, width: int, height: int, value,
              line_width: int = 1, clip=None) -> Plane:
    """`drawOval`, ImageProcessor.java:1330-1335 — `OvalRoi.getPolygon()` then `drawPolygon`."""
    x, y, width, height = int(x), int(y), int(width), int(height)
    if width * height > 4 * plane.width * plane.height:         # `:1331-1332`
        return plane
    xs, ys = _oval_polygon(x, y, width, height)                 # `:1333`
    return draw_polygon(plane, xs, ys, value, line_width, clip=clip)  # `:1334`


def fill_oval(plane: Plane, x: int, y: int, width: int, height: int, value: float) -> Plane:
    """`fillOval`, ImageProcessor.java:1338-1343 — and it is four modules composed.

        fillOval          new OvalRoi(x,y,w,h).getPolygon(), then fillPolygon
        OvalRoi:324-334   getMask(), then `Wand.autoOutline(w/2, h/2, 255, 255)`,
                          then the vertices shifted into image coordinates
        fillPolygon       `:1354-1358` — setRoi(Polygon); fill(getMask()); resetRoi()
        setRoi(Polygon)   `:932-949` — PolygonFiller over the polygon's own bounds

    **The round trip is a measured fixed point and not an assumed one.**
    `docs/wayfinder/plugin-mechanisms.md` §1 compared `ByteProcessor.fillOval` against
    `OvalRoi.getMask()` pixel for pixel over 153 boxes and found them identical, so the trace
    and the refill give the mask back. It is spelled out anyway rather than short-cut to
    `oval_mask.get_mask`, because the fixed point is a property of *those two modules* — both
    of which PyFiji has, from #107 — and a rewrite of either should fail here.

    **The clip keeps the part of the mask still on the image.** `setRoi(Polygon)` builds the
    mask at the unclipped bounds and `setRoi(int,int,int,int)` then crops rectangle and mask
    together (`:866-873`), which `set_roi_mask` is. That arm is reached in anger:
    [#132](https://github.com/aseeber/PyFiji/issues/132) found 6 of the smFRET reference's 804
    maxima within 4 px of an edge, and its two smoothed planes are byte-identical to the Java
    plugin's — which they could not be if a clipped oval painted nothing, or painted shifted.

    `:1339-1340` returns before drawing when the box is more than four times the image, a
    guard that belongs to this method and that `oval_mask.get_mask` does not have.

    `setLineWidth(0)` is what smFRETanalyzer calls just before each of its fills and it is
    **not here**, because it does nothing to a fill: `:1210-1213` clamps the width up to 1 and
    only `lineTo` and `drawDot` read it.
    """
    from pyfiji.ij1.polygon_filler import traced_polygon_mask

    x, y, width, height = int(x), int(y), int(width), int(height)
    if width * height > 4 * plane.width * plane.height:         # `:1339-1340`
        return plane
    xs, ys = _oval_polygon(x, y, width, height)
    x0, y0, polygon_mask = traced_polygon_mask(xs, ys, len(xs))  # `:935-942`, absolute
    rect = (x0, y0, polygon_mask.shape[1], polygon_mask.shape[0])
    return fill(plane, rect, value, set_roi_mask(plane, rect, polygon_mask))


def global_foreground_value(plane: Plane):
    """`setGlobalForegroundColor()`, ImageProcessor.java:460-466 — `global_background_value`'s
    twin, and the two differ in exactly one word.

        double value = Toolbar.getForegroundValue();
        if (Double.isNaN(value))
            setColor(Toolbar.getForegroundColor());
        else
            setValue(value);

    Returns the value a subsequent `fill` or `draw_*` writes, which is `color_value`'s
    contract and `fill_value`'s, so all four are interchangeable at a `fill` call site.

    **The NaN arm is the live one on every session PyFiji can start**, for the reason
    `global_background_value` gives about its own field: `Toolbar.foregroundValue` is
    `Double.NaN` at its declaration (`Toolbar.java:104`), its only writer is
    `setForegroundValue` (`:982-984`) reached from the macro function
    `setForegroundColor(r,g,b)`, and `Toolbar.setForegroundColor` puts it back to NaN
    (`:941`). PyFiji has no macro interpreter, so nothing here writes it.

    `docs/wayfinder/filler-env.tsv` records the two toolbar colours ij1 itself starts with —
    `Prefs.getColor(Prefs.FCOLOR, Color.white)` and `(Prefs.BCOLOR, Color.black)`
    (`Toolbar.java:102-103`) — so the `values` rows of `filler-reference.tsv` grade this
    against white and black rather than against whatever this desktop has saved.
    """
    from pyfiji.ij1 import toolbar

    value = toolbar.FOREGROUND_VALUE                      # :461
    if value != value:                                    # :462, Double.isNaN
        return color_value(plane, toolbar.FOREGROUND_COLOR)           # :463
    return fill_value(plane, value)                       # :465


def foreground_value(plane: Plane) -> float:
    """`getForegroundValue()`, one abstract method and four overrides — and here it is the
    **field's declared default**, because nothing in PyFiji can have written it.

        ByteProcessor.java:342-344    `return fgColor`,   `ImageProcessor.fgColor` = 0
        ShortProcessor.java:1017-1019 `return fgColor`,   the same field
        ColorProcessor.java:134-136   `return fgColor`,   set to 0xff000000 at `:39`, `:55`
        FloatProcessor.java:1045-1047 `return fillColor`, `Float.MAX_VALUE` at `:44`

    ij1 keeps the value on the processor and every setter writes it; a frozen `Plane` has no
    such field (ADR 0007), so the four setters are `fill_value`, `color_value` and the two
    `global_*_value` functions above — each returning what ij1 would have stored — and this
    is the *unset* answer, which is the only one a stateless caller can ask for.

    **It has exactly one reader in this tree and that reader throws its answer away.**
    `Filler.clearOutside:215-218` reads it, sets the background colour, fills outside the
    selection and calls `setValue(fgValue)` to put it back. Three of those four statements
    are bookkeeping around one that draws, and a port that passes the value as an argument
    has nothing to save and nothing to restore — so `filler.Filler._clear_outside` is one
    statement where ij1 is four. The function exists anyway, because the `values` group of
    `filler-reference.tsv` grades all four defaults and a reading taken from the field
    declarations and never measured is the kind #195 found four of in one docstring.
    """
    if plane.image_type == GRAY32:                        # FloatProcessor.java:44, :1046
        return float(np.finfo(np.float32).max)
    if plane.image_type == COLOR_RGB:                     # ColorProcessor.java:39, :135
        return float(np.int32(np.uint32(0xFF000000)))
    return 0.0                                            # ImageProcessor.java:82, fgColor


def fill_value_set(plane: Plane) -> bool:
    """`fillValueSet()`, ImageProcessor.java:444-447 — `return fillColorSet`.

    **False here, always, and it is the same absence that makes `IJ.isMacro()` false.**
    `fillColorSet` has one writer outside the toolbar — `ij/macro/Functions.java:772`, `:790`
    and `:816`, the macro functions `setColor`, `setForegroundColor` and `setValue` — and
    `Toolbar.setForegroundColor` clears it again (`Toolbar.java:954`). PyFiji has no macro
    interpreter, so nothing can set it.

    That matters because of where the one reader is. `Filler.fill:98` is
    `if (!IJ.isMacro() || !ip.fillValueSet()) ip.setGlobalForegroundColor();` — **two
    disjuncts and PyFiji lacks the same mechanism behind both**, so the arm that skips the
    toolbar colour is unreachable here for one reason rather than two. The oracle cannot
    reach it either (`tools/filler_reference.js`'s header says why), so this is transcribed
    from source and graded only as the `false` cell of the `values` group.
    """
    return False


def roi_mask(plane: Plane, roi):
    """`Roi.getMask()` for a `fill`/`reset` pair — `roi.get_mask`, with the area test.

    Returned at the **selection's bounding box**, which is ij1's size and not the plane's:
    `ip.fill(ip.getMask())` pairs the mask with the roi rectangle `setRoi` put on the
    processor, and `fill` above takes that pair as two arguments. `set_roi_mask` is what
    clips the pair together when the box hangs off an edge.

    A selection that is not an area returns `None`, and so does a plain rectangle — which is
    `Roi.getMask()` returning null rather than an all-255 array, and is what every caller
    here reads as *"the bounding rectangle, whole"*.

    **THE DISPATCH USED TO BE HERE AND WAS ONE OF THREE SPELLINGS OF IT**, collapsed by
    [#638](https://github.com/aseeber/PyFiji/issues/638) onto `roi.get_mask`, which is where
    ij1 puts the method. The other two were `plugin_filter_runner.mask_of`, which **refused**
    the polygon family and the composite, and `tools/command_survey.py`'s `roi_string`, which
    answered all four and is graded against three committed cells. Three transcriptions of
    one statement, agreeing on nothing but the rectangle.

    Two of the three differences were real and neither was findable from one file:

      * this one had no `COMPOSITE` arm at all and raised on type 9, where `roi_string` has
        had `shape_roi.get_mask` since [#621](https://github.com/aseeber/PyFiji/issues/621);
      * and it sized the polygon mask from `traced_polygon_mask`'s own vertex extent rather
        than from `width`/`height`, which is `PolygonRoi.getMask:1248`'s argument. The two
        boxes coincide for every selection this tree builds and part for one
        `shape_roi.create_roi:579` names by hand — a vertex list whose rounded extent is not
        the recorded box.

    The parameter is kept and still unread: ij1's mask is a property of the selection and
    not of the processor, and three of this module's callers pass the plane they are about
    to fill. Dropping it would make every call site re-read as *the mask of nothing*.
    """
    from pyfiji.ij1 import roi as roi_module

    if roi is None or not roi.is_area():                  # `Roi.isArea`
        return None
    mask = roi_module.get_mask(roi)
    return None if mask is None else np.asarray(mask, dtype=np.uint8)


def fill_outside(plane: Plane, roi, value: float) -> Plane:
    """`fillOutside(Roi)`, ImageProcessor.java:1756-1770 — **a set difference written as an
    exclusive-or of two rasterised shapes.**

        if (roi==null || !roi.isArea()) return;
        ImageProcessor m = getMask();
        Rectangle r = getRoi();
        ShapeRoi s1 = roi instanceof ShapeRoi ? (ShapeRoi)roi : new ShapeRoi(roi);
        ShapeRoi s2 = new ShapeRoi(new Roi(0,0, width, height));
        setRoi(s2.xor(s1));
        fill(getMask());
        setMask(m);
        setRoi(r);

    **THE `ShapeRoi` DETOUR NEEDS NO MECHANISM PyFiji LACKS, AND READING THE SOURCE IS WHAT
    SAYS SO.** The obvious fear about those two constructors is `java.awt.geom.Area` and a
    `Graphics2D` — the rasterisation [#335](https://github.com/aseeber/PyFiji/issues/335)
    named and `ij1/lut_viewer.py` refuses on — which would make this row unbuildable.
    `ShapeRoi.getMask` (`ShapeRoi.java:1034-1060`) **used** to work that way and does not:
    the `BufferedImage`/`Graphics2D` block is still in the file, commented out, above a note
    dated January 2018 saying *"very inaccurate ... deviation can be >0.8 pixels in x"*. What
    runs instead is `new PolygonFiller(fpoly.xpoints, fpoly.ypoints, ...)` over a flattened
    polygon — `ij1/polygon_filler.py`, which PyFiji has both arms of.

    So the question is only whether the round trip preserves the pixel set, and
    `filler-reference.tsv`'s `mask` group sweeps twelve boxes to answer it. **Eleven give an
    array identical to `OvalRoi.getMask()` and the twelfth gives a different array marking
    the same pixels**: `OvalRoi(0,0,2,9).getMask()` is 2x9 with rows 0 and 8 empty, and the
    polygon traced off it spans rows 1..7, so `ShapeRoi` builds its mask at a height of 8
    instead of 9. Same pixels, one row less of array — which is why the group's graded cell
    is each mask **placed into a common canvas** rather than the array itself, and why
    `ovalthin` is a selection in its own right: the `door`/`fillOutside` rows drive this
    function over exactly that oval on all five specimens, where the answer is pixels and
    the intermediate cannot hide.

    So the transcription is the set difference the XOR computes and not the two
    rasterisations it computes it with, and the four lines of mask and roi bookkeeping around
    it have nothing to save — ADR 0007 again.
    """
    if roi is None or not roi.is_area():                  # :1757
        return plane
    x, y, w, h = set_roi(plane, roi.bounds_rect())        # the box, clipped to the plane
    inside = np.zeros((plane.height, plane.width), dtype=bool)
    mask = roi_mask(plane, roi)
    if w > 0 and h > 0:
        if mask is None:                                  # a rectangle *is* its own box
            inside[y:y + h, x:x + w] = True
        else:
            inside[y:y + h, x:x + w] = set_roi_mask(
                plane, roi.bounds_rect(), mask) != 0
    pixels = plane.pixels.copy()
    pixels[~inside] = fill_value(plane, value)            # `:1767`, fill(getMask())
    return plane.like(pixels)


def fill_polygon(plane: Plane, xs, ys, value: float) -> Plane:
    """`fillPolygon(Polygon)`, ImageProcessor.java:1354-1358 — three statements and a mask.

        setRoi(p);
        fill(getMask());
        resetRoi();

    `setRoi(Polygon)` (`:932-949`) runs a `PolygonFiller` over the polygon's own bounds and
    `setRoi(int,int,int,int)` then crops rectangle and mask together, which is exactly what
    `fill_oval` above already composes — so this is that composition with the tracing step
    taken out, because the caller already has the vertices.

    `resetRoi()` is the third statement and has nothing to reset here: the roi lives on the
    processor in ij1 and in the argument list here.
    """
    from pyfiji.ij1.polygon_filler import traced_polygon_mask

    x0, y0, mask = traced_polygon_mask(list(xs), list(ys), len(xs))
    rect = (x0, y0, mask.shape[1], mask.shape[0])
    return fill(plane, rect, value, set_roi_mask(plane, rect, mask))


class _Pen:
    """`moveTo`/`lineTo`/`drawDot`'s shared state, for the length of one drawing call.

    **The one place ADR 0007's stateless rule cannot reach, and it is ij1's own design that
    says so.** `lineTo` is defined as *"from the current drawing location"*: `drawRect` is
    five calls that share `cx`/`cy`, `drawPolygon` is `npoints+2` of them, and a version
    taking the start point per call would not be `lineTo`. So the state exists for the
    duration of a `draw_*` call and never outlives it — which is the difference between a
    pen and a processor field, and is why nothing in `Plane` grew one.

    `value` is already what `fill_value`/`color_value` returned, so every write is a store
    and the per-type clamp has happened once, at the call site. That is the same collapse
    `fill` made of four `fill(ImageProcessor)` overrides, and here it collapses four
    `drawPixel` overrides that differ in nothing but the array's dtype
    (`ByteProcessor.java:384-387`, `ShortProcessor.java:387-390`,
    `FloatProcessor.java:403-406`, `ColorProcessor.java:419-422`).

    The clip rectangle is the **whole plane** on every path a menu row can produce:
    `clipXMin`..`clipYMax` are set to the image by `resetRoi()` (`:956`) and moved only by
    `setClipRect` (`:2636-2648`), which nothing in `Filler`, `Roi` or any of their callees
    reaches. It is a field here rather than four literals so that a future `setClipRect`
    caller has somewhere to put its rectangle.
    """

    def __init__(self, plane: Plane, value, line_width: int = 1, clip=None):
        self.pixels = plane.pixels.copy()
        self.height, self.width = self.pixels.shape
        self.value = value
        self.line_width = max(int(line_width), 1)         # `:1210-1213`, the clamp
        self.cx = 0
        self.cy = 0
        self.clip_x_min = 0                               # `:956`, `resetRoi`
        self.clip_x_max = self.width - 1
        self.clip_y_min = 0
        self.clip_y_max = self.height - 1
        if clip is not None:                              # `:2636-2647`
            cx, cy, cw, ch = (int(v) for v in clip)
            self.clip_x_min = max(cx, 0)
            self.clip_x_max = min(cx + cw - 1, self.width - 1)
            self.clip_y_min = max(cy, 0)
            self.clip_y_max = min(cy + ch - 1, self.height - 1)
        self._dot_mask = None                             # `:1393`, `private ImageProcessor`

    def move_to(self, x: int, y: int) -> None:
        """`moveTo`, ImageProcessor.java:1204-1207 — two assignments and no drawing."""
        self.cx = int(x)
        self.cy = int(y)

    def set_line_width(self, width: int) -> None:
        """`setLineWidth`, ImageProcessor.java:1210-1213 — assign, then clamp **up** to 1.

        So `setLineWidth(0)` is `setLineWidth(1)`, which is why `fill_oval`'s docstring can
        say smFRETanalyzer's `setLineWidth(0)` does nothing to a fill: only `lineTo` and
        `drawDot` read the field and both see 1 either way.
        """
        self.line_width = max(int(width), 1)

    def draw_pixel(self, x: int, y: int) -> None:
        """`drawPixel`, the four overrides — **the clip test, then a store.**

        `ByteProcessor.java:384-387` writes `(byte)fgColor` into the array;
        `ShortProcessor`, `FloatProcessor` and `ColorProcessor` differ in the cast and in
        nothing else. The cast happened at the call site, in `fill_value`.
        """
        if (self.clip_x_min <= x <= self.clip_x_max
                and self.clip_y_min <= y <= self.clip_y_max):
            self.pixels[y, x] = self.value

    def draw_dot2(self, x: int, y: int) -> None:
        """`drawDot2`, ImageProcessor.java:1361-1366 — four pixels, and it is `@deprecated`.

        Reached anyway, and only from one place: `lineTo`'s `lineWidth==2` arm (`:1287`).
        So a two-pixel-wide line is a 2x2 block per step with its *origin* at the rounded
        point, where a three-wide line is `drawDot`'s circle centred on it — which is why a
        width of 2 is not halfway between 1 and 3 and the `drawLine` sweep has all three.
        """
        self.draw_pixel(x, y)
        self.draw_pixel(x - 1, y)
        self.draw_pixel(x, y - 1)
        self.draw_pixel(x - 1, y - 1)

    def draw_dot(self, xcenter: int, ycenter: int) -> None:
        """`drawDot`, ImageProcessor.java:1369-1392 — **two arms that disagree about the
        same circle**, chosen by whether the dot's box fits inside the clip rectangle.

            double r = lineWidth/2.0;
            int xmin=(int)(xcenter-r+0.5), ymin=(int)(ycenter-r+0.5);
            int xmax=xmin+lineWidth, ymax=ymin+lineWidth;
            if (xmin<clipXMin || ymin<clipYMin || xmax>clipXMax || ymax>clipYMax) {
                ... x*x+y*y<=r2 over the box, drawPixel each ...
            } else {
                ... dotMask = new OvalRoi(0,0,lineWidth,lineWidth).getMask();
                    setRoi(xmin,ymin,lineWidth,lineWidth); fill(dotMask); ...
            }

        The edge arm evaluates the circle equation itself; the interior arm asks `OvalRoi`
        for a mask. **Those are two different rasterisers for one shape**, and nothing in
        ij1 makes them agree — so a dot near a border can be a different set of pixels from
        the same dot in the middle. The `drawDot` rows of `filler-reference.tsv` drive four
        widths at a fixed centre and `tiny8` is 5x3, so both arms are graded.

        The `else` arm ends by setting the roi back to the whole image and the mask to null
        (`:1388-1390`), which is bookkeeping ij1 needs because `fill` read them off the
        processor. Nothing here has them to reset.

        `(int)` truncates toward zero, which is `int()` and not `floor` — the two differ for
        a dot whose box starts left of the origin, and that is exactly the arm above.
        """
        from pyfiji.ij1 import oval_mask

        r = self.line_width / 2.0                         # `:1370`
        xmin = int(xcenter - r + 0.5)                     # `:1371`
        ymin = int(ycenter - r + 0.5)
        xmax = xmin + self.line_width                     # `:1372`
        ymax = ymin + self.line_width
        if (xmin < self.clip_x_min or ymin < self.clip_y_min       # `:1374`
                or xmax > self.clip_x_max or ymax > self.clip_y_max):
            r2 = r * r                                    # `:1376`
            r -= 0.5                                      # `:1377`
            xoffset, yoffset = xmin + r, ymin + r          # `:1378`
            for y in range(ymin, ymax):                    # `:1380-1386`
                for x in range(xmin, xmax):
                    xx, yy = x - xoffset, y - yoffset
                    if xx * xx + yy * yy <= r2:
                        self.draw_pixel(x, y)
            return
        if self._dot_mask is None or self.line_width != self._dot_mask.shape[1]:
            self._dot_mask = np.asarray(                   # `:1388-1389`
                oval_mask.get_mask(self.line_width, self.line_width), dtype=np.uint8)
        mask = self._dot_mask
        for y in range(mask.shape[0]):                     # `:1390-1391`, fill(dotMask)
            for x in range(mask.shape[1]):
                if mask[y, x]:
                    self.draw_pixel(xmin + x, ymin + y)

    def line_to(self, x2: int, y2: int) -> None:
        """`lineTo`, ImageProcessor.java:1221-1271 — **a stepped line, not Bresenham**, and
        the first half of it is a clip that decides which steps are worth taking.

        `n` is the longer of the two spans and the increments are `dx/n`, `dy/n` as
        `double`s, so the walk takes `n+1` steps and rounds each one. `i1` and `i2` are
        where that walk enters and leaves a rectangle one half-width bigger than the clip,
        computed by dividing rather than by testing each point — which is why the arms are
        written per sign of `dx` and `dy`, and why a purely vertical or horizontal line
        outside the range returns instead.

        **`Math.round` is `floor(x+0.5)` and not Python's `round`.** Java rounds a `.5`
        up and Python rounds it to even, so `round(2.5)` is 3 there and 2 here — one pixel
        per step, on exactly the diagonals a menu row draws most.

        The four `(int)` casts truncate toward zero, which is `int()`.

        `cx`/`cy` become the endpoint *before* the walk (`:1240`), so a `lineTo` that
        returns early at `:1247` or `:1252` still moves the pen — which is what makes
        `drawPolygon` over a polygon partly off the image continue from the right place.
        """
        x2, y2 = int(x2), int(y2)
        dx, dy = x2 - self.cx, y2 - self.cy               # `:1226-1227`
        n = max(abs(dy), abs(dx))                         # `:1230-1231`
        xinc = dx / n if dx != 0 else 0.0                 # `:1232`
        yinc = dy / n if dy != 0 else 0.0                 # `:1233`
        x, y = float(self.cx), float(self.cy)             # `:1234-1235`
        # **Both ends inside the clip rectangle itself** (the `:1222-1225` box is one
        # pixel bigger each way at width 1): then `i1` is 0, because `(x_min-x)/xinc` is
        # at most -1 and `max(0, ...)` takes the 0, and `i2` is `n`, because
        # `(x_max-x)/xinc` is at least `n+1`, a margin no rounding of the quotient eats.
        # Every step also rounds to a pixel between the two integer ends, so the clip test
        # inside `drawPixel` cannot fire and is not run. Wide strokes and anything with an
        # end outside the clip take the arms below.
        if (self.line_width == 1
                and self.clip_x_min <= self.cx <= self.clip_x_max
                and self.clip_x_min <= x2 <= self.clip_x_max
                and self.clip_y_min <= self.cy <= self.clip_y_max
                and self.clip_y_min <= y2 <= self.clip_y_max):
            self.cx, self.cy = x2, y2                     # `:1236`
            pixels, value, floor = self.pixels, self.value, math.floor
            # `n` is `|dx|` or `|dy|`, and on that axis the increment is exactly +-1.0 (or
            # the line is one point), so the running sum is whole numbers and its
            # `Math.round` is itself: only the other axis needs the floor.
            if abs(dx) == n:
                step = 1 if dx > 0 else -1 if dx < 0 else 0
                px = int(x)
                for _ in range(n + 1):                    # `:1261-1270`
                    pixels[floor(y + 0.5), px] = value
                    px += step
                    y += yinc
            else:
                step = 1 if dy > 0 else -1
                py = int(y)
                for _ in range(n + 1):
                    pixels[py, floor(x + 0.5)] = value
                    py += step
                    x += xinc
            return
        half = self.line_width // 2
        x_min = self.clip_x_min - half - 1                # `:1222-1225`
        x_max = self.clip_x_max + half + 1
        y_min = self.clip_y_min - half - 1
        y_max = self.clip_y_max + half + 1
        self.cx, self.cy = x2, y2                         # `:1236`
        i1 = 0                                            # `:1237`
        if dx > 0:                                        # `:1238-1239`
            i1 = max(i1, int((x_min - x) / xinc))
        elif dx < 0:                                      # `:1240-1241`
            i1 = max(i1, int((x_max - x) / xinc))
        elif x < x_min or x > x_max:                      # `:1242-1243`
            return
        if dy > 0:                                        # `:1244-1245`
            i1 = max(i1, int((y_min - y) / yinc))
        elif dy < 0:                                      # `:1246-1247`
            i1 = max(i1, int((y_max - y) / yinc))
        elif y < y_min or y > y_max:                      # `:1248-1249`
            return
        i2 = n                                            # `:1250`
        if dx > 0:                                        # `:1251-1252`
            i2 = min(i2, int((x_max - x) / xinc))
        elif dx < 0:                                      # `:1253-1254`
            i2 = min(i2, int((x_min - x) / xinc))
        if dy > 0:                                        # `:1255-1256`
            i2 = min(i2, int((y_max - y) / yinc))
        elif dy < 0:                                      # `:1257-1258`
            i2 = min(i2, int((y_min - y) / yinc))
        x += i1 * xinc                                    # `:1259-1260`
        y += i1 * yinc
        for _ in range(i1, i2 + 1):                       # `:1261-1270`
            px, py = math.floor(x + 0.5), math.floor(y + 0.5)     # `Math.round`
            if self.line_width == 1:
                self.draw_pixel(px, py)
            elif self.line_width == 2:
                self.draw_dot2(px, py)
            else:
                self.draw_dot(px, py)
            x += xinc
            y += yinc


def draw_line(plane: Plane, x1: int, y1: int, x2: int, y2: int, value,
              line_width: int = 1, clip=None) -> Plane:
    """`drawLine`, ImageProcessor.java:1273-1276 — `moveTo(x1,y1); lineTo(x2,y2)`.

    `clip` is `setClipRect`'s rectangle (`:2636-2648`) as `(x, y, width, height)`, or `None`
    for the whole plane, which is what `resetRoi` leaves (`:956`). It is a per-call argument
    where ij1's is a field for ADR 0007's reason — there is no processor to leave it on —
    and `ij.gui.Plot` is the first caller to need one: `drawPlotObject:3029` clips every
    curve to the drawing frame and `:3076` resets it, so a data point outside the current
    range is **not drawn** rather than drawn outside the axes. `_Pen`'s own docstring named
    this as the extension it was shaped for.

    ij1 clamps the rectangle to the image and clears the clip for a null argument; both are
    `:2637-2647` and both are here, because a plot zoomed past its own frame hands in a
    rectangle that does not fit.
    """
    pen = _Pen(plane, fill_value(plane, value), line_width, clip=clip)
    pen.move_to(int(x1), int(y1))                         # `:1274`
    pen.line_to(int(x2), int(y2))                         # `:1275`
    return plane.like(pen.pixels)


def draw_rect(plane: Plane, x: int, y: int, width: int, height: int, value,
              line_width: int = 1) -> Plane:
    """`drawRect`, ImageProcessor.java:1304-1319 — **two rectangles, and the wide one is one
    pixel bigger in each axis.**

        if (width<1 || height<1) return;
        if (lineWidth==1) { moveTo(x,y); lineTo(x+width-1,y); lineTo(x+width-1,y+height-1);
                            lineTo(x,y+height-1); lineTo(x,y); }
        else              { moveTo(x,y); lineTo(x+width,y);   lineTo(x+width,y+height);
                            lineTo(x,y+height);   lineTo(x,y); }

    A one-pixel outline is drawn *inside* the box — the last column is `x+width-1` — and a
    wider one is drawn on the box's own edges, `x+width`. So the same rectangle at width 1
    and width 2 is not the same shape scaled, and the `drawRect` rows of the reference drive
    both.

    The guard returns for an empty box rather than drawing a point.
    """
    if width < 1 or height < 1:                           # `:1305-1306`
        return plane
    pen = _Pen(plane, fill_value(plane, value), line_width)
    x, y = int(x), int(y)
    if pen.line_width == 1:                               # `:1307`
        x1, y1 = x + width - 1, y + height - 1            # `:1308-1313`
    else:
        x1, y1 = x + width, y + height                    # `:1314-1319`
    pen.move_to(x, y)
    pen.line_to(x1, y)
    pen.line_to(x1, y1)
    pen.line_to(x, y1)
    pen.line_to(x, y)
    return plane.like(pen.pixels)


def draw_polygon(plane: Plane, xs, ys, value, line_width: int = 1, clip=None) -> Plane:
    """`drawPolygon`, ImageProcessor.java:1346-1351 — **`npoints+2` calls for `npoints`
    vertices**, and the first one is a step that goes nowhere.

        moveTo(p.xpoints[0], p.ypoints[0]);
        for (int i=0; i<p.npoints; i++) lineTo(p.xpoints[i], p.ypoints[i]);
        lineTo(p.xpoints[0], p.ypoints[0]);

    The loop starts at `i=0`, so the pen is moved to the first vertex and then drawn to it —
    a degenerate `lineTo` where `dx`, `dy` and `n` are all zero, which `lineTo`'s
    `if dx != 0` guards are written to survive and which paints that one vertex. Take the
    zero-step case away and an `npoints==1` polygon (`PointRoi` is one) stops painting
    anything, which the `draw`/`point` row of the reference is the check on.
    """
    pen = _Pen(plane, fill_value(plane, value), line_width, clip=clip)
    xs, ys = list(xs), list(ys)
    pen.move_to(xs[0], ys[0])                             # `:1347`
    for i in range(len(xs)):                              # `:1348-1349`
        pen.line_to(xs[i], ys[i])
    pen.line_to(xs[0], ys[0])                             # `:1350`
    return plane.like(pen.pixels)


def draw_polyline(plane: Plane, xs, ys, value, line_width: int = 1,
                  close: bool = False) -> Plane:
    """`PolygonRoi.drawPixels`' own walk, PolygonRoi.java:308-336 — **not `drawPolygon`.**

        ip.moveTo(x+xp[0], y+yp[0]);
        for (int i=1; i<nPoints; i++) ip.lineTo(x+xp[i], y+yp[i]);
        if (type==POLYGON || type==FREEROI || type==TRACED_ROI)
            ip.lineTo(x+xp[0], y+yp[0]);

    Two differences from `draw_polygon` above, and both are visible in a mask:

      * **the loop starts at 1**, so a one-vertex selection draws nothing at all where
        `drawPolygon`'s `i=0` step would paint that vertex;
      * **closing is conditional** on the type, so a polyline is left open.

    Same shape, two call sites, opposite defaults — which is why this is a second function
    and not a flag on the first. `roi.draw_pixels` is the only caller.
    """
    pen = _Pen(plane, fill_value(plane, value), line_width)
    xs, ys = list(xs), list(ys)
    pen.move_to(xs[0], ys[0])                             # `:331`
    for i in range(1, len(xs)):                           # `:332-333`
        pen.line_to(xs[i], ys[i])
    if close:                                             # `:334-335`
        pen.line_to(xs[0], ys[0])
    return plane.like(pen.pixels)


def draw_points(plane: Plane, xs, ys, value, line_width: int = 1) -> Plane:
    """`PointRoi.drawPixels`, PointRoi.java:331-340 — a `moveTo` and a `lineTo` **to the
    same coordinate**, once per point.

        ip.setLineWidth(Analyzer.markWidth);
        for (int i=0; i<nPoints; i++) {
            ip.moveTo(round(x0+xpf[i]), round(y0+ypf[i]));
            ip.lineTo(round(x0+xpf[i]), round(y0+ypf[i]));
        }

    A zero-length `lineTo` is the degenerate walk `_Pen.line_to`'s `if dx != 0` guards are
    written for: `n` is 0, both increments are 0, and the loop runs once — so each point is
    one `drawPixel` at width 1, one `drawDot2` at width 2 and one `drawDot` above that.

    **`Analyzer.markWidth` is the width and it is 0 on every session PyFiji can start**, so
    `setLineWidth`'s clamp makes it 1. `analyzer.mark_width`'s note says the field is never
    loaded from preferences and its `prefs.put` is commented out at `Analyzer.java:989`;
    this is its second reader, where that note said `savePoints` was the only one.
    """
    pen = _Pen(plane, fill_value(plane, value), line_width)
    xs, ys = list(xs), list(ys)
    for i in range(len(xs)):                              # `:335-338`
        pen.move_to(xs[i], ys[i])
        pen.line_to(xs[i], ys[i])
    return plane.like(pen.pixels)


def draw_dot(plane: Plane, x: int, y: int, value, line_width: int = 1, clip=None) -> Plane:
    """`drawDot`, ImageProcessor.java:1369-1392 — see `_Pen.draw_dot` for the two arms.

    Public because the reference drives it directly: inside `lineTo` it is reached only at a
    rounded coordinate on a walk, so a sweep of the widths through a line would grade the
    walk and the dot together and tell you nothing about either.

    `clip` is `draw_line`'s argument and arrives for the same caller: `Plot.fillShape:3394`
    is a nest of `drawDot` calls and its own comment says why they are there — *"ip.fill,
    ip.fillOval etc. can't be used here: they do not care about the clip rectangle"*. So on
    this one method the rectangle is not bookkeeping a port can skip: it is the reason ij1
    fills a marker a pixel at a time instead of calling `fillOval`, and `drawDot`'s **first**
    arm is selected by the dot's box not fitting inside it, which makes the rectangle decide
    which of two rasterisers draws the circle as well as where it is cut.
    """
    pen = _Pen(plane, fill_value(plane, value), line_width, clip=clip)
    pen.draw_dot(int(x), int(y))
    return plane.like(pen.pixels)


def insert(dst: Plane, src: Plane, xloc: int, yloc: int) -> Plane:
    """`insert`, ImageProcessor.java:1703-1705 — `copyBits(ip, xloc, yloc, COPY)`.

    A method rather than a call site because `ImageCalculator.createNewImage:286` reads
    as a paste and is a blit, coercion and all: inserting a 16-bit plane into a
    `ByteProcessor` **scales** it.
    """
    from pyfiji.ij1 import blitter
    return copy_bits(dst, src, xloc, yloc, blitter.COPY)


def flip_vertical(plane: Plane, rect=None) -> Plane:
    """`flipVertical()` — **abstract in `ImageProcessor` and four identical overrides**.

    `ImageProcessor.java:1656` declares it and `ByteProcessor.java:1122`,
    `ShortProcessor.java:806`, `FloatProcessor.java:727` and `ColorProcessor.java:1090`
    each write the same fourteen lines: two indices walking the ROI's top and bottom rows
    toward each other, a temporary, and a swap. The **only** difference between the four is
    the declared type of that temporary (`byte`, `short`, `float`, `int`), which is what
    makes them four methods in Java and one here.

    `roiHeight/2` is integer division, so an odd-height ROI keeps its middle row exactly
    where it was — the same arithmetic `fft.swap_quadrants` documents for an odd width.

    Mutates in place and returns the plane, as ij1's does (`void`, on the processor's own
    array). The ROI is a parameter because a `Plane` has none; `set_roi`'s docstring is where
    that arrangement is argued.
    """
    x, y, w, h = set_roi(plane, rect)
    view = plane.pixels[y:y + h, x:x + w]
    view[:] = view[::-1]
    return plane


def flip_horizontal(plane: Plane, rect=None) -> Plane:
    """`flipHorizontal()`, ImageProcessor.java:1659-1668 — **one concrete method, and it
    goes through `int`**.

        int[] col1 = new int[roiHeight];
        int[] col2 = new int[roiHeight];
        for (int x=0; x<roiWidth/2; x++) {
            getColumn(roiX+x, roiY, col1, roiHeight);
            getColumn(roiX+roiWidth-x-1, roiY, col2, roiHeight);
            putColumn(roiX+x, roiY, col2, roiHeight);
            putColumn(roiX+roiWidth-x-1, roiY, col1, roiHeight);
        }

    Where `flipVertical` above is four overrides that move the pixel array's own type, this
    one is a single method in the base class that moves every pixel through `getPixel`/
    `putPixel` — an `int` (`:1157-1160`, `:1187-1190`). For three of the four pixel types the
    detour is exactly lossless: `ByteProcessor.putPixel` clamps to 0..255 and
    `ShortProcessor.putPixel` to 0..65535, which cannot bite a value that came out of the
    same array, and `ColorProcessor`'s pair is a raw `int` copy that keeps the alpha byte.

    **The fourth is not, and it is the one finding here.** `FloatProcessor.getPixel` returns
    `Float.floatToIntBits(...)` (`:302-307`) and `putPixel` writes
    `Float.intBitsToFloat(...)` (`:383-386`), and `floatToIntBits` **collapses every NaN to
    the canonical `0x7fc00000`** — so flipping a 32-bit image horizontally rewrites a
    negative or signalling NaN and flipping it *vertically* does not. Reproduced rather than
    smoothed over, and it applies only to the columns actually swapped: an odd-width ROI
    leaves its middle column, and its NaNs, alone.

    Mutates in place and returns the plane. First caller: `ij1/fft_filter.tile_mirror`
    ([#352](https://github.com/aseeber/PyFiji/issues/352)).
    """
    x, y, w, h = set_roi(plane, rect)
    half = w // 2                                           # :1661
    if half == 0:
        return plane
    view = plane.pixels[y:y + h, x:x + w]
    left = view[:, :half].copy()                            # `col1`
    right = view[:, w - half:].copy()                       # `col2`
    if plane.image_type == GRAY32:
        # `Float.floatToIntBits`, :304 — one canonical NaN out of every NaN in.
        left = np.where(np.isnan(left), np.float32(np.nan), left)
        right = np.where(np.isnan(right), np.float32(np.nan), right)
    view[:, :half] = right[:, ::-1]                         # :1664
    view[:, w - half:] = left[:, ::-1]                      # :1665
    return plane


def _through_int(plane: Plane, pixels: np.ndarray) -> np.ndarray:
    """What a pixel comes back as after a `getPixel`/`putPixel` round trip.

    The identity for three of the four types and **not** for `GRAY32`, which is
    `flip_horizontal`'s finding lifted out so the two rotations below can share it:
    `FloatProcessor.getPixel:302-307` is `Float.floatToIntBits` and `putPixel:383-386`
    is `Float.intBitsToFloat`, and `floatToIntBits` collapses every NaN to the canonical
    `0x7fc00000`. `ByteProcessor.putPixel:375-381` clamps to 0..255 and
    `ShortProcessor.putPixel:360-366` to 0..65535, neither of which can bite a value that
    came out of the same array; `ColorProcessor`'s pair (`:295-300`, `:378-381`) is a raw
    `int` copy that keeps the alpha byte.
    """
    if plane.image_type != GRAY32:
        return pixels
    # `Float.floatToIntBits`, FloatProcessor.java:304 — one canonical NaN out of every
    # NaN in, whatever its sign or payload was.
    return np.where(np.isnan(pixels), np.float32(np.nan), pixels)


def rotate_right(plane: Plane) -> Plane:
    """`rotateRight()`, ImageProcessor.java:1670-1682 — **one concrete method, through `int`.**

        int width2 = height, height2 = width;
        ImageProcessor ip2 = createProcessor(width2, height2);
        int[] arow = new int[width];
        for (int row=0; row<height; row++) {
            getRow(0, row, arow, width);
            ip2.putColumn(width2-row-1, 0, arow, height2);
        }
        return ip2;

    Concrete in the base class with no override anywhere, like `flipHorizontal` and unlike
    `flipVertical` — so the whole of a 90-degree rotation is `getRow` (`:1142-1145`, a loop
    of `getPixel`) and `putColumn` (`:1187-1190`, a loop of `putPixel`). `_through_int`
    above is that detour, and **it applies to every pixel here where `flip_horizontal`'s
    applies only to the columns it swaps**: a rotation moves all of them, so a 32-bit image
    rotated 90 degrees comes back with every negative or signalling NaN rewritten to
    `0x7fc00000`, and an odd-width one has no middle column to keep its own.

    **The ROI is ignored.** `:1673-1674` read `width` and `height`, not `roiWidth` and
    `roiHeight`, and no line of either method mentions the rectangle — so `Flip Horizontally`
    on a selection flips the selection and `Rotate 90 Degrees Right` on the same selection
    turns the whole image. That is why this takes no `rect` where `flip_horizontal` does.

    **The output's display range and colour model are `createProcessor`'s three rules, not
    this method's.** `Plane.create_processor` is the transcription: 16- and 32-bit carry
    `setMinAndMax(getMin(), getMax())` unconditionally — so rotating a `GRAY32` image
    **scans it** and freezes the range, the same way #411 found `snapshot()` does — 8-bit
    carries one only when a range had been set, and RGB carries neither the range nor the
    colour model because `ColorProcessor.createProcessor:99` is a bare
    `new ColorProcessor(w,h)`.

    Callers: `StackProcessor.rotate_90_degrees`, which is the only one in ij1's own tree
    besides `resizeLinearly` ([#446](https://github.com/aseeber/PyFiji/issues/446)).
    """
    out = plane.create_processor(plane.height, plane.width)  # :1673-1675
    px = _through_int(plane, plane.pixels)
    # `arow` is source row `row`; it becomes column `height-row-1` of the output, top
    # down (`:1678-1679`). Which is the transpose with the columns reversed.
    return out.like(np.ascontiguousarray(px.T[:, ::-1]))


def rotate_left(plane: Plane) -> Plane:
    """`rotateLeft()`, ImageProcessor.java:1684-1700 — `rotateRight` with one more loop.

        for (int row=0; row<height; row++) {
            getRow(0, row, arow, width);
            for (int i=0; i<width; i++)
                arow2[i] = arow[width-i-1];
            ip2.putColumn(row, 0, arow2, height2);
        }

    The extra `arow2` reverses each row before it becomes a column, where `rotateRight`
    reverses the *order of the columns* instead. Same pixels, same int detour, same
    `createProcessor` rules — see `rotate_right` above for all three, which is where they
    are argued.

    **Neither of these is `rotate(180)`, and ij1 has no such method**: `Image ▸ Transform`
    offers left, right and `Rotate... `'s free angle, so a half turn is two clicks of one
    of these and not one click of `ImageProcessor.rotate`. Worth saying because
    `rotate(180.0)` exists in this module and resamples, where these two only move pixels.
    """
    out = plane.create_processor(plane.height, plane.width)  # :1687-1689
    px = _through_int(plane, plane.pixels)
    # Row `row` reversed becomes column `row` (`:1694-1697`) — the transpose with the
    # rows reversed, which is the other diagonal from `rotate_right`.
    return out.like(np.ascontiguousarray(px.T[::-1, :]))


# ---------------------------------------------------------------------------
# The float round trip — `toFloat`/`setPixels(int, FloatProcessor)`, four
# overrides each. #87 is what needed them: `GaussianBlur` filters a
# `FloatProcessor` and nothing else, so every pixel type reaches the blur
# through these two methods and comes back through them.
#
# The pair is not symmetric, and the asymmetry is observable. See `set_pixels`.
# ---------------------------------------------------------------------------

def get_n_channels(plane: Plane) -> int:
    """`getNChannels`, ImageProcessor.java:2510 (1) and ColorProcessor.java:1419 (3).

    The number of times `GaussianBlur.blurGaussian` runs its whole two-direction filter:
    once for a grey image, **three** times for RGB — and `setNPasses` multiplies by it
    too, so an RGB slice reports six passes.
    """
    return 3 if plane.image_type == COLOR_RGB else 1


def _reuse(fp: Plane | None, pixels: np.ndarray) -> np.ndarray:
    """ij1's `fp` reuse, in the one place all four `toFloat` arms need it.

    *"Here a FloatProcessor can be supplied, or null. The FloatProcessor is overwritten by
    this method (re-using its pixels array improves performance)"* — and only when the
    dimensions match, which is the `fp.getWidth()!=width` test every arm repeats. It
    changes no value; without it the RGB path would allocate three arrays where ij1
    allocates one, and the docstring's claim about the caller passing one object would be
    true of the signature and false of the body.
    """
    if fp is not None and fp.pixels.shape == pixels.shape:
        fp.pixels[:] = pixels
        return fp.pixels
    return pixels


def to_float(plane: Plane, channel: int = 0, fp: Plane | None = None) -> Plane:
    """`toFloat(int channelNumber, FloatProcessor fp)`, one override per subclass.

        ByteProcessor.java:1249-1261    pixels[i]&0xff,   setMinAndMax(min, max)
        ShortProcessor.java:1222-1234   pixels[i]&0xffff, setMinAndMax(getMin(), getMax())
        FloatProcessor.java:1120-1122   **return this**
        ColorProcessor.java:1431-1447   one channel,      setMinAndMax(0, 255)

    **The float arm returns the processor itself**, and that is the line the whole
    display-range asymmetry hangs off: a 32-bit blur happens *in* the image, so when
    `set_pixels` asks the FloatProcessor for its range it is asking the blurred pixels;
    an 8- or 16-bit blur happens in a copy whose range was fixed *before* the filter ran.

    `fp` is ij1's reuse argument — *"re-using its pixels array improves performance"* —
    and it is reused only when the dimensions match. Accepted here because the RGB path
    calls this three times with the same object and ij1's own comment is that the array
    survives between them. It changes no value.

    The two integer arms mask rather than convert: `&0xff` and `&0xffff` are ij1 saying
    its `byte[]`/`short[]` are unsigned, which `Plane`'s `uint8`/`uint16` already are.

    **`setMinAndMax` on the new FloatProcessor, not an assignment** — which matters when
    the source's range is (0, 0), because `FloatProcessor.setMinAndMax(0,0)` is a
    `resetMinAndMax()` (`:120-123`) and rescans the *converted* pixels.
    """
    from pyfiji.ij1 import float_processor

    if plane.image_type == GRAY32:                      # FloatProcessor.java:1121
        return plane
    if plane.image_type == COLOR_RGB:                   # ColorProcessor.java:1437-1443
        shift = 16 - 8 * channel
        pixels = _reuse(fp, ((plane.pixels >> shift) & 255).astype(np.float32))
        return set_min_and_max(Plane(pixels, GRAY32), 0, 255)
    pixels = _reuse(fp, float_processor.java_float(plane.pixels))
    lo, hi = plane.range()                              # :1257 / :1230
    return set_min_and_max(Plane(pixels, GRAY32), lo, hi)


def is_binary(plane: Plane) -> bool:
    """`isBinary()`, ImageProcessor.java:2841-2844 and **one override**.

        /** Returns 'true' if this is a binary image (8-bit-image with only 0 and 255). */
        public boolean isBinary() {
            return false;
        }

    `ByteProcessor.java:1281-1288` is the only class that overrides it — verified by
    counting the declarations in the pinned tree, which `test_edm` asserts rather than
    asks a reader to trust. So a 16-bit, 32-bit or RGB processor answers `false` **without
    a pixel being read**, and a thresholded 16-bit specimen whose samples happen to be 0
    and 255 is still not binary.

    `COLOR_256` is `ByteProcessor` with an index palette, so it takes the override too:
    ij1's `ImagePlus.getProcessor` hands back a `ByteProcessor` for both `GRAY8` and
    `COLOR_256` (`image_plus.DTYPE`'s two `uint8` types), and the class is what decides.

    **Two callers, and they use the same answer for opposite ends of a row.**
    `EDM.setup:130` (`edm.EDM.setup`) is a refusal — the four `Process ▸ Binary` rows this
    project shows all stop here on both reference specimens — and
    `FractalBoxCounter.run:73` (`fractal_box_counter.FractalBoxCounter.run`) is a guard
    *inside* a row that runs, raising the identical message one statement after it has
    already deleted the image's selection
    ([#428](https://github.com/aseeber/PyFiji/issues/428)). `tests/test_edm.py:301-337`
    is what holds the two spellings of that message to one string.
    """
    from pyfiji.ij1 import byte_processor

    if plane.image_type not in (GRAY8, COLOR_256):
        return False
    return byte_processor.is_binary(plane.pixels)


def set_pixels(plane: Plane, channel: int, fp: Plane) -> Plane:
    """`setPixels(int channelNumber, FloatProcessor fp)`, one override per subclass.

        ByteProcessor.java:1268-1280    +0.5f, clamp 0..255,   setMinAndMax(fp's)
        ShortProcessor.java:1241-1253   +0.5f, clamp 0..65535, setMinAndMax(fp's)
        FloatProcessor.java:1129-1133   the array if it differs, then likewise
        ColorProcessor.java:1450-1464   one channel through a resetMask, **no range**

    **Three of the four set the display range from the FloatProcessor and RGB does not.**
    So an RGB blur leaves `min`/`max` at `ColorProcessor`'s `int min=0, max=255` field
    initialisers, and the reference records 0/255 for every `rgb` row whatever the pixels
    did.

    And the range those three take is the FloatProcessor's *current* one, which is where
    the asymmetry lands:

        8-bit   `toFloat` fixed the fp at the ByteProcessor's own 0..255 — nothing moves
        16-bit  `toFloat` fixed the fp at the **pre-blur** scan of the source
        32-bit  `toFloat` returned the source, whose range was never fixed, so `getMin()`
                scans **after** the blur

    Two spellings of the same two lines, and they give a 16-bit image its old range and a
    32-bit image its new one. Measured across the `sweep` and `range` groups rather than
    deduced: `f32` comes back at 20902..969887 where its input ran -1000..1e6.

    **`ColorProcessor`'s resetMask preserves the alpha byte** (`:1459-1460`), so a pixel
    with alpha 0 keeps it — `rgb`'s specimen carries one for exactly that.

    Mutates `plane.pixels` in place, as ij1 does; the return value carries the range,
    which is the same split `copy_bits` above has and for the same reason.
    """
    from pyfiji.ij1 import byte_processor, float_processor, short_processor

    if plane.image_type in (GRAY8, COLOR_256):
        plane.pixels[:] = byte_processor.set_pixels_from_float(fp.pixels)
    elif plane.image_type == GRAY16:
        plane.pixels[:] = short_processor.set_pixels_from_float(fp.pixels)
    elif plane.image_type == GRAY32:
        # `if (fp.getPixels() != getPixels()) setPixels(fp.getPixels());` — ij1 replaces
        # the *reference*. A `Plane` shares the array with `to_float`'s `return this`, so
        # this is the branch ij1 also skips; written out for a caller that hands in a
        # different float plane.
        if fp.pixels is not plane.pixels:
            plane.pixels[:] = float_processor.java_float(fp.pixels)
    else:                                               # ColorProcessor.java:1450-1464
        shift = 16 - 8 * channel
        reset_mask = 0xFFFFFFFF ^ (255 << shift)
        value = float_processor.java_float(fp.pixels) + np.float32(0.5)      # :1457
        value = np.where(value < np.float32(0), np.float32(0), value)        # :1458
        value = np.where(value > np.float32(255), np.float32(255), value)    # :1459
        byte = (float_processor.java_int(value) & 0xFF).astype(np.uint32)
        plane.pixels[:] = (plane.pixels & reset_mask) | (byte << shift)      # :1460
        return plane                                    # and no setMinAndMax at all
    return set_min_and_max(plane, *fp.range())


def set_min_and_max(plane: Plane, minimum: float, maximum: float) -> Plane:
    """`setMinAndMax`, four overrides — and no two of them agree.

        ByteProcessor.java:433-437   `if (max<min) return;` then (int)Math.round both
        ShortProcessor.java:267-277  `if (0,0) resetMinAndMax();` then (int)Math.round
        FloatProcessor.java:119-131  `if (0,0) resetMinAndMax();` then (float) both
        ColorProcessor.java:160-181  a different method entirely — see `color_processor`

    Two asymmetries, both load-bearing on this path:

      * **Only `ByteProcessor` and `ColorProcessor` have the `max<min` guard**, and
        neither has a zero case (`ColorProcessor` delegates to `color_processor.set_min_and_max`).
      * **Only `ShortProcessor` and `FloatProcessor` treat (0, 0) as a request to
        rescan**, which is not a range at all. `zero32` is the specimen: an all-zero
        float image blurs to all zeros, `getMin()`/`getMax()` are both 0, and
        `setMinAndMax(0,0)` therefore takes the reset arm — the same two numbers arrived
        at by a different route, with `fixedScale` left **false**.

    `image_plus.INTEGER_RANGE_TYPES`/`FLOAT32_RANGE_TYPES` describe the same quantisation
    from `ImagePlus`'s side; this is the processor's, and `java_round_to_int` is shared
    because #86 made an infinite range reachable.
    """
    from pyfiji.ij1 import image_plus

    if plane.image_type in (GRAY8, COLOR_256):
        if maximum < minimum:                           # ByteProcessor.java:434-435
            return plane
        return plane.like(plane.pixels,
                          dmin=float(image_plus.java_round_to_int(minimum)),
                          dmax=float(image_plus.java_round_to_int(maximum)))
    if plane.image_type == COLOR_RGB:                   # ColorProcessor.java:161-186
        from pyfiji.ij1 import color_processor
        return color_processor.set_min_and_max(plane, minimum, maximum)
    if minimum == 0.0 and maximum == 0.0:               # :268-270 / :120-123
        return reset_min_and_max(plane)
    if plane.image_type == GRAY16:
        return plane.like(plane.pixels,
                          dmin=float(image_plus.java_round_to_int(minimum)),
                          dmax=float(image_plus.java_round_to_int(maximum)))
    from pyfiji.ij1 import float_processor
    lo, hi = (float(v) for v in float_processor.java_float([minimum, maximum]))
    return plane.like(plane.pixels, dmin=lo, dmax=hi)


def max_value(image_type: int) -> float:
    """`maxValue()`, one base and two overrides — *the maximum possible value*.

        ImageProcessor.java:2724   255.0     (ByteProcessor and ColorProcessor inherit it)
        ShortProcessor.java:1255   65535.0
        FloatProcessor.java:1141   Float.MAX_VALUE

    **The float arm raises rather than returning `Float.MAX_VALUE`**, because no
    transcribed reader can reach it and returning it would let a caller quietly scale a
    float image by 3.4e38. Three readers so far, all guarded on the type one way or
    another: `RankFilters`' variance ceiling (`:419`, where the float arm is `NaN`
    instead) and its top-hat offset (`:299`, guarded by
    `!(ip instanceof FloatProcessor)`), and `ContrastEnhancer.run`'s post-normalisation
    range (`ContrastEnhancer.java:38`, whose float arm is the literal `1.0`).

    Lived in `rank_filters._max_value` until [#358](https://github.com/aseeber/PyFiji/issues/358)
    gave it a second module's reader; that name is now an alias, so there is one spelling
    of the rule and it is in the class that declares the method.
    """
    if image_type == GRAY16:
        return 65535.0
    if image_type in (GRAY8, COLOR_256, COLOR_RGB):
        return 255.0
    raise ValueError(f"maxValue() is unreachable for image type {image_type}")


def reset_min_and_max(plane: Plane) -> Plane:
    """`resetMinAndMax`, and `image_plus.ImagePlus.reset_min_and_max` is its sibling.

        ByteProcessor.java:476-478    setMinAndMax(0, 255) — **no scan**
        ShortProcessor.java:282-286   findMinAndMax()
        FloatProcessor.java:138-142   findMinAndMax(), skipping NaN
        ColorProcessor                inherits the base, a no-op

    The `ImagePlus`-level twin already says of itself that it is *"not
    `resetDisplayRange`"*; this is the processor-level one, reachable here only through
    `set_min_and_max`'s (0, 0) arm.
    """
    from pyfiji.ij1 import float_processor

    if plane.image_type in (GRAY8, COLOR_256):
        return plane.like(plane.pixels, dmin=0.0, dmax=255.0)
    if plane.image_type == GRAY16:
        return plane.like(plane.pixels, dmin=float(plane.pixels.min()),
                          dmax=float(plane.pixels.max()))
    if plane.image_type == GRAY32:
        lo, hi = float_processor.find_min_and_max(plane.pixels)
        return plane.like(plane.pixels, dmin=lo, dmax=hi)
    return plane


def snapshot(plane: Plane) -> tuple[Plane, np.ndarray]:
    """`snapshot()`, four overrides — and **two of them are not read-only**.

        ByteProcessor.java:166-173   copy the pixels
        ColorProcessor.java:188-195  copy the pixels, clear `caSnapshot`
        ShortProcessor.java:190-198  `snapshotMin=(int)getMin(); snapshotMax=(int)getMax();`
        FloatProcessor.java:243-251  `snapshotMin=(float)getMin(); ...`

    Those two `getMin()` calls are the whole finding. On `ShortProcessor` and
    `FloatProcessor` `getMin()` is *"scan if `minMaxSet` is false, and set it"*, so
    **taking a snapshot fixes the display range** — and it fixes it at the values the
    pixels have *now*. Byte and Colour have nothing to fix: their `min`/`max` are plain
    field initialisers.

    Reached here because `GaussianBlur.blurGaussian` snapshots whenever there is a roi
    (`:177-178`), so *whether a blur reports its pre-blur or its post-blur range depends
    on whether there was a selection*. Five rows of the reference's `roi` group are that,
    and they are what found it: `f32` blurred with a roi comes back reporting
    -1000..1000000 where the same blur without one reports 20975..969814.

    `snapshotMin`/`snapshotMax` themselves are only read by `reset()`, which is undo and
    is not on this path — so the returned pixels are the snapshot and the returned
    `Plane` carries the side effect, which is the part that reaches an observable.
    """
    if plane.image_type in (GRAY16, GRAY32):
        plane = plane.like(plane.pixels, dmin=plane.range()[0],
                           dmax=plane.range()[1])
    return plane, np.array(plane.pixels, copy=True)


def blur_gaussian(plane: Plane, sigma: float) -> Plane:
    """`blurGaussian(double)`, ImageProcessor.java:2882-2888 — four lines.

        resetRoi();
        GaussianBlur gb = new GaussianBlur();
        gb.showProgress(false);
        gb.blurGaussian(this, sigma);

    **This is the method smFRETanalyzer calls seven times** (#78), and all four lines are
    visible from outside: the `resetRoi()` means a plugin's blur never has a roi however
    the user left the selection, `showProgress(false)` means it reports nothing, and the
    two-argument `blurGaussian` is what computes the accuracy from the processor's class.

    So a caller who wants a roi'd blur has to go through `GaussianBlur` directly — this
    door cannot express one, which is why `roi` is not a parameter here.
    """
    from pyfiji.ij1 import gaussian_blur

    gb = gaussian_blur.GaussianBlur()
    gb.show_progress(False)                             # :2885
    return gb.blur_gaussian(plane, sigma)               # :2886


# ---------------------------------------------------------------------------
# The shared random state, and the LUT-building `process` every 8-bit arithmetic
# operation goes through. Both are `ImageProcessor`'s own, and both are **static**, which
# is the part that matters ([#93](https://github.com/aseeber/PyFiji/issues/93)).
# ---------------------------------------------------------------------------

#: `ImageProcessor.rnd`, `:117` — `protected static Random rnd`, created lazily by whichever
#: `noise` runs first and **shared by every processor in the process**. `java_random.Random()`
#: with no argument is ij1's `new Random()`: unseeded, so a fill nobody seeded is not
#: reproducible — which #93's reference proves with a two-row control rather than asserting.
_RND = None

#: `ImageProcessor.seed`, a `static double` initialised to NaN and read by all four `noise`
#: implementations. **One-shot**: each sets it back to NaN after using it, so a seed governs
#: the next `noise` call and no other.
_SEED = float("nan")


def set_random_seed(random_seed: float) -> None:
    """`setRandomSeed(double)`, ImageProcessor.java:2948-2950 — `seed = randomSeed`.

    Two lines of ij1, and three facts that only show up in a caller.

    * **The value is a `double` here and an `int` at the other end.** `noise` does
      `rnd.setSeed((int)seed)` (`ByteProcessor.java:876`), so a seed of 2**40 is narrowed
      to a Java int before it reaches the generator. The cast lives in `_reseed` below, at
      the line that performs it, and not here.
    * **It is process-wide.** `Process ▸ Noise ▸ Add Specified Noise...`, `Filters3D`'s
      random arms and `File ▸ New ▸ Image...`'s `Noise` fill all draw from `_RND`, so a
      seed set for one is consumed by whichever runs next.
    * **NaN means *no seed***, and `Double.isNaN` is the test — so this function can only
      ever arm the flag, never disarm it. `_reseed` is the only writer of the NaN.
    """
    global _SEED
    _SEED = float(random_seed)


def _reseed():
    """The three lines at the top of every `noise`, and the generator they hand back.

        if (rnd==null) rnd = new Random();               ByteProcessor.java:873-874
        if (!Double.isNaN(seed)) rnd.setSeed((int)seed);              :875-876
        seed = Double.NaN;                                           :877

    `(int)seed` is a **Java** narrowing cast, which saturates rather than wrapping — a double
    outside the int range becomes `Integer.MIN_VALUE`/`MAX_VALUE` and a NaN becomes 0 — where
    Python's `int()` truncates toward zero and raises on NaN. So the cast is
    `float_processor.java_int`, which is where that rule already lives.

    One helper rather than four copies, because it is the same three lines in all four
    subclasses and #86's habit is that a transcription's shape should make a divergence
    between two implementations structural. Here there is none: the four `noise` methods
    differ in what they do with the draws, not in how they get them.
    """
    global _RND, _SEED
    from pyfiji.ij1 import float_processor, java_random

    if _RND is None:                                     # :873-874
        _RND = java_random.Random()
    if not np.isnan(_SEED):                              # :875
        # `java_int` is array-shaped because every other caller hands it a plane; a seed is a
        # scalar, so the 0-d result is unwrapped here rather than a second cast being written.
        _RND.set_seed(int(float_processor.java_int(_SEED)))   # :876
    _SEED = float("nan")                                 # :877
    return _RND


#: `ImageProcessor`'s operation codes, `:60-61` — sixteen names on two lines, and **the
#: order is not alphabetical, not the switch's, and not the one a reader would guess**:
#:
#:     INVERT=0, FILL=1, ADD=2, MULT=3, AND=4, OR=5, XOR=6, GAMMA=7,
#:     LOG=8, MINIMUM=9, MAXIMUM=10, SQR=11, SQRT=12, EXP=13, ABS=14, SET=15
#:
#: **Six of these were wrong here until [#307](https://github.com/aseeber/PyFiji/issues/307),
#: and the reason they could be is the reason they no longer can.** The line read
#: `GAMMA, LOG, EXP, SQR, SQRT, ABS, MINIMUM, MAXIMUM = 7 … 14` — the names in the order the
#: `process` *switch* writes its cases rather than the order the declaration assigns them —
#: so `EXP` was 9 where ij1 says 13, `MINIMUM` was 13 where ij1 says 9, and `SET` was missing
#: altogether. Nothing could catch it: `ADD` and `MULT` are 2 and 3 in both spellings and
#: they were the only two with a caller, so every one of the wrong six was a constant no
#: test could reach. That is #87's caution arriving from the direction it is usually stated
#: from — *a value nothing derives is a value nothing checks* — and the fix is not a better
#: reading of the source but the twelve callers this ticket gives them, each of which
#: dispatches on the number and disagrees with 472 measured cells if it is wrong.
#:
#: The citation moved too: `:57-59` named `NEAREST_NEIGHBOR`, `BLUR_MORE` and `RED_LUT`, three
#: unrelated groups one line above.
INVERT, FILL, ADD, MULT, AND, OR, XOR, GAMMA = 0, 1, 2, 3, 4, 5, 6, 7
LOG, MINIMUM, MAXIMUM, SQR, SQRT, EXP, ABS, SET = 8, 9, 10, 11, 12, 13, 14, 15

#: `ImageProcessor.process`'s first line, `:1029` — `255.0/Math.log(255.0)`, and it is the
#: **8-bit** scale in both directions: `LOG` multiplies by it and `EXP` divides by it, so
#: the pair round-trips a byte through its own range. `ShortProcessor.process` computes the
#: same shape from `max2` instead (`:527`, `:530`), which is why a 16-bit log is not this
#: number, and `FloatProcessor.process` has no scale at all (`:481`, `:484`).
SCALE = 255.0 / np.log(255.0)

#: The arms of `process(op, value)` **that a PyFiji row reaches**, and therefore the arms
#: `process_table` builds. Written as a set rather than left implicit in an `if`/`elif`
#: chain because it is the thing the refusal message counts, and because #87's caution is
#: that a table for an op with no caller is a constant no reference can check.
#:
#: One of the sixteen is missing and two more are absent for reasons that are not
#: omissions. `FILL` has no row here — `Edit > Fill` is not built. `ABS` is the second:
#: `ImageProcessor.abs()` is an **empty body** (`:2212`), so an 8-bit or RGB `abs` never
#: reaches `process` at all and the switch's `default: v = i` is unreachable from it.
#:
#: ~~`GAMMA` has one row, `Process > Math > Gamma...`, and it is `NeedsMechanism` on
#: `GenericDialog.addSlider` ([#307](https://github.com/aseeber/PyFiji/issues/307)), so its
#: table would be three expressions nothing drives.~~ —
#: [#545](https://github.com/aseeber/PyFiji/issues/545) built the slider and found that
#: clause had been the wrong half of the sentence all along, and
#: [#556](https://github.com/aseeber/PyFiji/issues/556) built the arm. **It is the third
#: member of this set admitted by the same rule and the only one admitted by its own
#: row**: `INVERT` arrived on a caller nobody had looked for (`Binary.outline`), `ABS`
#: never arrives at all, and `GAMMA` arrived when the one row that was always its caller
#: stopped refusing. The rule — *a table nothing drives is a constant no reference can
#: check* (#87) — is unchanged, and all three readings of it are now in this comment.
#:
#: **`INVERT` joined the set on [#412](https://github.com/aseeber/PyFiji/issues/412), and
#: the condition it joined on is the one this comment had already written down.** It was
#: refused because *"`Edit > Invert` is not built"*, which is still true; what changed is
#: that `Edit > Invert` was never its only caller. `Binary.outline:163-167` inverts the
#: pixels either side of `BinaryProcessor.process` — twice per click, or not at all — because
#: that method hard-codes *white is background* and `Prefs.blackBackground` has no other way
#: in. So `Process > Binary > Outline` drives this arm, and the rule the comment states is
#: satisfied rather than bent: the table now has a caller and a reference row behind it.
TABLE_OPS = frozenset({INVERT, FILL, SET, ADD, MULT, AND, OR, XOR, GAMMA, LOG, EXP,
                       SQR, SQRT, MINIMUM, MAXIMUM})

#: `setThreshold`'s fourth argument, `:59` — and **the order is not the obvious one**:
#: `NO_LUT_UPDATE` is 2 rather than the last, so a reader who assumed a sentinel at the end
#: would get `OVER_UNDER_LUT`'s value for *no update at all*.
#:
#: They are here rather than on the `ImagePlus` because `ImageProcessor.java` is where ij1
#: declares them, even though ADR 0007 put the threshold itself on the image — see
#: `image_plus.ImagePlus.set_threshold`, which is the only reader of three of the four and
#: refuses them by name. **`RED_LUT` being 0 is load-bearing**: `lutUpdateMode` is an
#: uninitialised Java `int` (`:107`), so every processor ij1 ever built starts in `RED_LUT`
#: and `resetBinaryThreshold` therefore does nothing to one nobody has thresholded.
RED_LUT, BLACK_AND_WHITE_LUT, NO_LUT_UPDATE, OVER_UNDER_LUT = 0, 1, 2, 3


def process_table(op: int, value: float, fg_color: int = 0) -> np.ndarray:
    """`ImageProcessor.process(int,double)`, :1028-1100 — **256 entries and a clamp**.

        int[] lut = new int[256];
        for (int i=0; i<256; i++) {
            switch(op) { … case ADD: v = i + (int)value; break; … }
            if (v < 0) v = 0;
            if (v > 255) v = 255;
            lut[i] = v;
        }
        applyTable(lut);

    **The method is `private`, and that is a fact with consequences rather than a detail.**
    A private method is not inherited, so `ImageProcessor.add(int)` (`:2167`) always calls
    *this* one — the 8-bit LUT path — whatever the runtime class is. `ShortProcessor` and
    `FloatProcessor` therefore **redeclare `add`** (`:600-601` and `:528-529`) so their own
    `process` is reached; `ByteProcessor` and `ColorProcessor` do not, and get this. Nothing
    in the source says so, and a reader who assumes `process` is overridden concludes that
    `ip.add(32767)` on a 16-bit image clamps to 255.

    **`MULT`'s arm is `(int)Math.round(i * value)`, and both narrowings are live** —
    `Math.round` returns a `long` and the assignment truncates it to `int`. So multiplying an
    8-bit image by `+Infinity` does not saturate: `Math.round(+Infinity)` is `Long.MAX_VALUE`,
    whose low 32 bits are `-1`, which the clamp two lines down lifts to **0**. Measured on
    #95's `ramp8` rows, which come back all-zero for `inf`, `-inf` and `nan` alike — the last
    because `Math.round(NaN)` is 0 and `0 * Infinity` is NaN, so index 0 gets there twice.
    `image_plus.java_round_to_int` is that whole expression and is not re-derived here.

    All sixteen switch cases (`INVERT`, `FILL`, the thirteen math ops, and `default: v = i`
    at `:1089-1090`) are transcribed. `ImageProcessor.abs()` is `{}` (`:2212`), while calling
    `process_table(ABS, ...)` falls through `default:` to the identity table as ij1 does.

    **The `SQRT` and `LOG` arms are why the clamp is not decoration.** `sqrt(255)` is 15, so
    a square root darkens a byte image to a sixteenth of its range, while `SQR` sends
    everything above 15 to 255 — the two are not inverses on this path and the reference's
    `ramp8` rows are the pair that says so.

    **`ramp8` is why the table is asserted rather than inspected.** A 16x16 `ByteProcessor`
    holding 0,1,...,255 in order comes back from `multiply(v)` holding `lut[0..255]` in order,
    so ij1's own table is one reference row per argument and no reflection into a `private`
    method is needed to read it.
    """
    from pyfiji.ij1 import float_processor

    i = np.arange(256, dtype=np.int64)
    # `(int)value`, and **not** Python's `int()`, which raises on the NaN and the infinity
    # `Process > Math`'s dialog accepts. `java_int` is the JLS §5.1.3 narrowing: NaN to 0,
    # out of range saturating to `Integer.MAX_VALUE`, truncation toward zero. The `arms`
    # group drives every numeric arm at `nan` and at `inf`, so the difference between the
    # two spellings is a measured cell rather than a defensive cast.
    int_value = int(float_processor.java_int(float(value)))

    if op == INVERT:                                       # :1035-1036
        # `v = 255 - i`, and the whole arm is that one expression. **It ignores the display
        # range**, where `ImageProcessor.invert()`'s siblings do not: `ShortProcessor.invert`
        # reflects about `(min+max)/2` of the *actual* data (`:585-594`) and
        # `FloatProcessor.invert` refuses outright (`:521-522`). So an 8-bit invert is a
        # complement of the storage and not of the visible window — the two coincide only
        # because a `ByteProcessor`'s range is the flat `0..255` of `ByteProcessor.java:20`.
        # Neither clamp below can bite: `255 - i` for `i` in `0..255` is already in range.
        table = 255 - i
    elif op == FILL:                                       # :1038-1039
        table = np.full(256, int(fg_color), dtype=np.int64)
    elif op == SET:                                        # :1041
        table = np.full(256, int_value, dtype=np.int64)
    elif op == ADD:                                        # :1045
        # `i + (int)value` is **`int` arithmetic and it wraps** — see
        # `float_processor.java_int_sum`, and the `arms` group's five `add` rows at `inf`,
        # which come back black with one white pixel rather than white.
        table = float_processor.java_int_sum(i + int_value)
    elif op == MULT:
        # A Python loop over 256 entries, not a vectorised round: this *is* ij1's loop, the
        # cost is 256 iterations however many pixels follow, and `java_round_to_int` is the
        # rule already written down. `short_processor.multiply` is the one that needs the
        # array form, and it uses `java_round_to_int_array` for the same rule.
        table = np.array([image_plus.java_round_to_int(i0 * float(value))   # :1046
                          for i0 in range(256)], dtype=np.int64)
    elif op == AND:                                        # :1053
        table = i & int_value
    elif op == OR:                                         # :1056
        table = i | int_value
    elif op == XOR:                                        # :1059
        table = i ^ int_value
    elif op == GAMMA:                                      # :1059-1060
        # `v = (int)(Math.exp(Math.log(i/255.0)*value)*255.0)`, and **the only guard is the
        # clamp**. Index 0 is `log(0.0)` = `-Infinity`; multiplied by a positive gamma that
        # stays `-Infinity`, `exp` of it is `0.0`, and `(int)0.0` is 0 — so the black end
        # comes out black by arithmetic and not by a branch, which is the opposite of the
        # `LOG` arm three cases down and of `FloatProcessor`'s own `v1<=0f` test. At
        # `value == 0` the product is `-Infinity * 0` = NaN, whose `(int)` is 0 under JLS
        # §5.1.3, so entry 0 is 0 and every other entry is `exp(0)*255 = 255`: a gamma of
        # zero is a white image with one black pixel. `ImageMath.java:98` keeps a click
        # away from that by refusing anything below 0.05, and an API caller is not.
        with np.errstate(divide="ignore", invalid="ignore"):
            table = float_processor.java_int(
                np.exp(np.log(i / 255.0) * float(value)) * 255.0)
    elif op == LOG:                                        # :1063-1068
        # `if (i==0) v = 0; else v = (int)(Math.log(i) * SCALE)`. The zero is a *branch*
        # and not a limit: `Math.log(0)` is `-Infinity`, whose `(int)` is
        # `Integer.MIN_VALUE`, which the clamp would lift to 0 anyway — so the two
        # spellings agree on every pixel and the branch is transcribed because it is what
        # ij1 wrote, not because a specimen separates them.
        with np.errstate(divide="ignore"):
            table = np.where(i == 0, 0, float_processor.java_int(np.log(i) * SCALE))
    elif op == EXP:                                        # :1071
        table = float_processor.java_int(np.exp(i / SCALE))
    elif op == SQR:                                        # :1073-1075
        # `v = i*i` in `int` arithmetic, so 255*255 is 65025 and the clamp two lines down
        # is what makes every byte above 15 come back 255. No wrap is possible — the table
        # is indexed 0..255 and the largest product is four orders below `Integer.MAX_VALUE`
        # — so `java_int_sum` is absent here rather than applied defensively.
        table = i * i
    elif op == SQRT:                                       # :1077
        table = float_processor.java_int(np.sqrt(i.astype(np.float64)))
    elif op == MINIMUM:                                    # :1079-1083
        # **The comparison is against the `double` and the assignment is the `(int)`**, so
        # `min(0.5)` sends pixel 0 to 0 and leaves pixel 1 alone: `0 < 0.5` is true and
        # `(int)0.5` is 0. A transcription that compared against `int_value` would agree on
        # every integral argument and disagree on the four fractional ones the `arms` group
        # drives. `i < nan` is false on every entry, which is Java's rule and numpy's.
        table = np.where(i < float(value), int_value, i)
    elif op == MAXIMUM:                                    # :1085-1089
        table = np.where(i > float(value), int_value, i)
    else:                                                  # :1089-1090, `default:`
        table = i

    return np.clip(table, 0, 255).astype(np.int32)         # :1091-1094


def set_color_model(imp, new_lut):
    """`setColorModel(ColorModel)`, ImageProcessor.java:187-197 — five statements.

        if (cm!=null && !(cm instanceof IndexColorModel)) throw ...;
        if (cm!=null && cm instanceof LUT) cm = ((LUT)cm).getColorModel();
        this.cm = cm;
        baseCM = null;
        rLUT1 = rLUT2 = null;
        inversionTested = false;
        minThreshold = NO_THRESHOLD;

    **The fifth statement is the one a reader forgets, and thirteen committed cells are
    it.** Every `Image ▸ Lookup Tables` row's cell is two terms — the palette digest and
    `img.thr=none` — and the threshold is cleared *here*, by installing a colour model,
    not by anything the row itself does (#372). `imp.reset_threshold` is
    `ImageProcessor.resetThreshold` and clears both fields where this line clears the
    minimum alone; the difference is unobservable for the reason that method's docstring
    gives, and it is the reason this calls it rather than assigning.

    **It takes an `ImagePlus` because ADR 0007 gave the palette two stores.** ij1 writes
    one field on the processor and derives `getLuts()` from it; PyFiji materialises the
    per-channel `Lut` objects, so both have to move or `is_inverted_lut` and the TIFF
    writer read a palette the canvas is not drawing through — the pair `thresholder`
    and `new_image` already write by hand, here in one place.

    **The display range rides across, and that is a *divergence* in service of the
    line ij1 does not have.** `:135` of `LutLoader.showLut` is a commented-out
    `ip.setMinAndMax(ip.getMin(), ip.getMax())` — commented out because a processor's
    range lives in fields of its own that a new colour model does not touch. PyFiji keeps
    the range **on** the `Lut`, so a bare install would reset it; carrying it makes the
    two agree, and specimen b of `command-effects.tsv:250-261` is the measurement that
    says so — a 16-bit image at `img.dmin=60000, img.dmax=65535` whose cells carry
    neither term after the palette changed.

    ~~`baseCM`, `rLUT1`/`rLUT2` and `inversionTested` are caches with no counterpart:
    the first two are the threshold *painting* layer `ImagePlus.set_threshold` refuses,
    and the third is `Lut.is_inverted`'s answer computed on demand.~~

    > **[#555](https://github.com/aseeber/PyFiji/issues/555) built the painting layer and
    > broke this function within the hour, which is #554's finding repeated one method
    > along.** `baseCM` and `rLUT1` now exist (`ImagePlus.base_color_model`, `_lut1`), and
    > `:193-194` clears them where this body was calling `imp.reset_threshold()` as a
    > stand-in for `:196`'s one statement. `resetThreshold` **restores** `cm = baseCM`, so
    > a `setColorModel` on a 16-bit image — whose `NO_LUT_UPDATE` threshold forks `baseCM`
    > at `ShortProcessor.java:1148` — installed the new palette and then put the old one
    > straight back. Thirteen cells of `tests/test_lut_loader.py` said so, all of them
    > specimen b and none of them specimen a, which is the partition `baseCM`'s nullity
    > makes and the proof it was that and not the palette.
    >
    > So the five statements are spelled out here rather than delegated. The rule the
    > original note was applying — *the difference is unobservable* — was true of a method
    > that cleared two fields and false the moment it cleared four.

    `inversionTested` is the one cache still without a counterpart: it is `Lut.is_inverted`'s
    answer computed on demand.

    The channels written are `_store_range`'s targets — the current one for a composite,
    all of them otherwise — because for a non-composite image every channel is drawn
    through the one front processor and that function's own rule says so.
    """
    from pyfiji.ij1 import lut as lut_module

    if new_lut is None:                                      # :188's `cm!=null` guards
        imp.color_model = None
        _clear_threshold_caches(imp)                         # :193-196
        return
    targets = ([imp.position[0] - 1] if imp.composite
               else range(imp.n_channels))
    for i in targets:
        existing = imp.luts[i]
        imp.luts[i] = lut_module.Lut(new_lut.palette, existing.min, existing.max)
    imp.color_model = lut_module.Lut(                        # :192, `this.cm = cm`
        new_lut.palette, imp.lut.min, imp.lut.max)
    _clear_threshold_caches(imp)                             # :193-196


def _clear_threshold_caches(imp):
    """`setColorModel`'s last four statements, ImageProcessor.java:193-196.

        baseCM = null;
        rLUT1 = rLUT2 = null;
        inversionTested = false;
        minThreshold = NO_THRESHOLD;

    **Not `resetThreshold`**, which is a different method three hundred lines away and whose
    `:778-781` puts `cm = baseCM` *back*. The two were interchangeable while `baseCM` had no
    counterpart here and stopped being so at #555; `set_color_model`'s docstring is the
    account.

    **`maxThreshold` is cleared too, where ij1's `:196` clears the minimum alone**, which is
    `ImagePlus.reset_threshold`'s divergence kept rather than a new one: that method's
    docstring is the argument (*"leaving a live maximum behind a dead minimum would be a
    state PyFiji has no `getMaxThreshold` caller to justify"*), and
    `tests/test_lut_loader.py::test_installing_a_colour_model_is_what_clears_the_threshold`
    has asserted both halves since #372. #555 gave the port its first real `getMaxThreshold`
    callers — `ThresholdAdjuster.setup:451`, `updateLabels:650` and `doSet:751` — and none of
    them can observe it: `:451` reads the maximum and `:452` immediately tests the minimum,
    and `scaleAndSetThreshold:754`'s `lower!=NO_THRESHOLD` skips the whole scaling block, so
    a stale maximum is passed straight back into a `setThreshold` that resets.
    """
    from pyfiji.ij1.image_plus import NO_THRESHOLD

    imp.base_color_model = None                              # :193
    imp._lut1 = None                                         # :194
    imp.min_threshold = NO_THRESHOLD                         # :196
    imp.max_threshold = NO_THRESHOLD                         # see the docstring


def invert_lut(channel_lut):
    """`invertLut()`, ImageProcessor.java:224-247 — reverse the palette, keep the range.

        icm.getReds(reds); … for (i) reds2[i] = reds[mapSize-i-1]; …
        ColorModel cm = new IndexColorModel(8, mapSize, reds2, greens2, blues2);
        double min=getMin(), max=getMax();
        setColorModel(cm);
        setMinAndMax(min, max);

    **This is what *white* means for a 16- or 32-bit new image, and it is not a pixel
    value.** `createShortImage:298-299` and `createFloatImage:346-347` leave the pixels at
    **zero** under `FILL_WHITE` and call this instead, so the image reads white on screen and
    holds nothing — measured: every `bd=16 fill=WHITE` row of #93's reference has
    `invlut=true`, a palette running `255,255,255->0,0,0`, and a stack digest identical to the
    `BLACK` row's.

    The last two lines are why this returns a new `Lut` rather than mutating one. ij1 reads the
    range *before* installing the model and puts it back *after*, because `setColorModel`
    clears `baseCM`, `rLUT1`/`rLUT2` and the threshold and would otherwise lose it. PyFiji
    keeps the range on the `Lut` beside the palette (ADR 0007), so carrying it across is one
    argument — but the *reason* is ij1's, and without it a reader would take those two lines
    for decoration.

    `mapSize` is the palette's own length and not 256: `lut.Lut` accepts 1..256 because a
    two-entry indexed PNG exists (#57), and the reversal is over whatever is there.
    """
    from pyfiji.ij1 import lut as lut_module

    reversed_palette = np.ascontiguousarray(channel_lut.palette[::-1])   # :237-239
    return lut_module.Lut(reversed_palette,                              # :242
                          channel_lut.min, channel_lut.max)              # :245-246


# --------------------------------------------------------------------------
# The text-measuring half of drawString, which is reachable without drawString (#378)
# --------------------------------------------------------------------------
# `drawString` itself is a `BufferedImage` and a `Graphics2D` and is refused by name in
# three modules already (`hyper_stack_maker`, `montage_maker`, `filler`). **Measuring** a
# string is a different question and a reachable one: `ij.plugin.ScaleBar` never draws a
# label without an overlay, and it lays every element of the bar out from
# `getStringWidth` -- so the row needs the ruler and not the pen.


def antialiased_text(plane: Plane, size: int, requested: bool | None = None) -> bool:
    """The `antialiasedText` flag a string is then measured under. **Three methods.**

        setFont            if (font.getSize()>=14 || isMacOSX())     ImageProcessor.java:1572-1573
                               antialiasedText = true;
        setAntialiasedText if (want && ((this instanceof ByteProcessor              :1592-1595
                               && getMin()==0.0 && getMax()==255.0)
                               || this instanceof ColorProcessor))
                               this.antialiasedText = want; else = false;
        setupFontMetrics   if (this instanceof ShortProcessor                       :1406-1407
                               || this instanceof FloatProcessor)
                               antialiasedText = false;

    `requested` is `None` for a caller that only set a font, and a bool for one that then
    called `setAntialiasedText` -- `ScaleBar.updateFont:419` passes `True`, and passing it
    is not the same as getting it.

    **The flag is not a property of the font, and that is the finding.** It is read off the
    *pixel type and the display range of the image behind the text*, so the same label in
    the same font measures one width on a plain 8-bit image and another on a 16-bit one --
    measured at one pixel for `50 um` at the default size, and the reference's `bytype`
    group is that comparison over every label. An 8-bit image whose display range has been
    moved off 0..255 measures as the 16-bit one does, because `setAntialiasedText`'s gate
    reads `getMin()`/`getMax()` and not the depth.

    The macOS disjunct at `:1572` and the `IJ.font12` arm at `:1404-1405` are both ADR
    0001's other platform and are named rather than transcribed: this port's target is
    Windows, where `IJ.isMacOSX()` is false at both sites.
    """
    flag = size >= 14                                              # :1572-1573
    if requested is not None:                                      # :1591-1596
        lo, hi = plane.range()
        flag = bool(requested) and (
            (plane.image_type in (GRAY8, COLOR_256) and lo == 0.0 and hi == 255.0)
            or plane.image_type == COLOR_RGB)
    if plane.image_type in (GRAY16, GRAY32):                       # :1406-1407
        flag = False
    return flag


def get_string_bounds(plane: Plane, text: str, size: int, style: str = "PLAIN",
                      antialiased: bool | None = None,
                      family: str = "SansSerif") -> tuple[int, int]:
    """`getStringBounds`'s x and right edge, ImageProcessor.java:1612-1619.

        GlyphVector gv = font.createGlyphVector(fmGraphics.getFontRenderContext(), s);
        Rectangle2D rect = gv.getPixelBounds(null, 0.f, -fontMetrics.getDescent());
        return new Rectangle((int)rect.getX(), ..., (int)rect.getWidth(), ...);

    `fonts.string_pixel_bounds` is the measured table this comes out of and the argument
    for a table is there. `antialiased` defaults to `antialiased_text(plane, size)` --
    a caller that set only a font -- and `ScaleBar` passes the resolved flag instead.

    Raises rather than returning `None` for an unmeasured (style, size) or a code point
    outside the table, because every caller here is laying out pixels and has nothing to
    do with a missing number. `fonts` returns `None` and the caller decides, which is that
    module's own rule for why the measurer is not the refuser.
    """
    from pyfiji.ij1 import fonts

    if antialiased is None:
        antialiased = antialiased_text(plane, size)
    pair = fonts.string_pixel_bounds(text, size, style, antialiased, family)
    if pair is None:
        raise shortfall.NotTranscribed(
            f"no measured glyph ink for {family} {style} {size}px antialiased={antialiased}, "
            f"or a code point outside it in {text!r} -- src/pyfiji/ij1/glyph_ink.txt carries "
            f"SansSerif (and glyph_serif.txt carries Serif aa=False), and extending either "
            f"means running tools/glyph_ink_reference.js rather than interpolating")
    return pair


def get_string_rect(plane: Plane, text: str, size: int, style: str = "PLAIN",
                    antialiased: bool | None = None,
                    family: str = "SansSerif") -> tuple[int, int, int, int]:
    """`getStringBounds` whole — the `Rectangle`, ImageProcessor.java:1612-1619.

    `get_string_bounds` above answers the two numbers `getStringWidth` reads and has done
    since [#378](https://github.com/aseeber/PyFiji/issues/378); this answers all four,
    because `ij.gui.Plot` reads the other two. Both go through the same measured asset and
    neither is derived from the other, so there is one table and two readings of it rather
    than a wider return that would have made every existing call site unpack a pair it did
    not ask for.

    The pair of them is also where the two readings of the *same* font differ: a y-axis
    number is positioned off `rect.y` and `rect.height` of the literal `"0169"`
    (`Plot.java:2622-2623`) while its horizontal place comes from `getStringWidth` of the
    number itself, so a plot whose numbers are a pixel low and correctly spaced is this
    function being wrong and the other one right.
    """
    from pyfiji.ij1 import fonts

    if antialiased is None:
        antialiased = antialiased_text(plane, size)
    rect = fonts.string_pixel_rect(text, size, style, antialiased, family)
    if rect is None:
        raise shortfall.NotTranscribed(
            f"no measured glyph ink for {style} {size}px antialiased={antialiased}, or a "
            f"code point outside it in {text!r} -- src/pyfiji/ij1/glyph_ink.txt carries the "
            f"sizes font_advances.txt carries, and extending either means running "
            f"tools/glyph_ink_reference.js rather than interpolating")
    return rect


def get_string_width(plane: Plane, text: str, size: int, style: str = "PLAIN",
                     antialiased: bool | None = None,
                     family: str = "SansSerif") -> int:
    """`getStringWidth`, ImageProcessor.java:1602-1609 -- **the larger of two rulers.**

        Rectangle2D rect = getStringBounds(s);
        return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
                             rect.getX() + rect.getWidth());

    ij1's own comment above it is the reason there are two: the advance box "often
    underestimates the width" and the rasterized box "does not include the full character
    width of e.g. the '1' character", so neither alone is right and the max is the answer.

    **Taking the advance term alone would be wrong about half the time.** Over the 144
    (size, style, label) combinations `ij.plugin.ScaleBar` can reach, the ink term is the
    larger on **71** -- by one pixel, and by two for a bold `WWW` and for the Angstrom
    sign. `tests/test_scale_bar.py` derives that 71; do not retype it from here.
    Every horizontal coordinate of a scale bar is derived from this number, so a port that
    shipped the cheaper ruler would put the bar's text one pixel off on a quarter of its
    inputs and be exact on the rest, which is the shape of defect a whole-image digest
    finds and a spot check does not.

    The cast is Java's `(int)` -- truncation toward zero -- and both terms are non-negative
    here, so `int()` is faithful. `fonts.java_string_bounds_width` is the advance term and
    is the *unrounded* sum on purpose: rounding it before the max would round a loser.
    """
    from pyfiji.ij1 import fonts

    if antialiased is None:
        antialiased = antialiased_text(plane, size)
    advance = fonts.java_string_bounds_width(text, size, style, family)
    if advance is None:
        raise shortfall.NotTranscribed(
            f"no measured advances for {family} {style} {size}px, or a code point outside "
            f"them in {text!r} -- src/pyfiji/ij1/font_advances.txt, and #18's rule that a "
            f"missing row is not the nearest one")
    _left, right = get_string_bounds(plane, text, size, style, antialiased, family)
    return int(max(advance, right))


# --------------------------------------------------------------------------
# The drawing half, over the measured glyph atlas (#563)
# --------------------------------------------------------------------------
# `drawString` was refused by name in six modules and had no implementation anywhere, on a
# standing reading that Java2D's antialiased coverage is a rasterizer's output and so not a
# thing to reimplement. That reading was right about the *arithmetic* and wrong about the
# *obligation*: the coverage does not have to be computed, it has to be **measured**, which
# is exactly what `font_advances.txt` and `glyph_ink.txt` already did for the two other
# halves of a string. `src/pyfiji/ij1/glyph_pixels.txt` is the third table and
# `src/pyfiji/ij1/text_blend.txt` is the compositing it feeds.
#
# **The claim that makes a per-character table enough is that Java2D composites glyphs
# independently at integer origins**, and it is measured rather than assumed — whole strings
# drawn both ways and diffed per pixel, 0 differing out of 2,400
# (`docs/wayfinder/glyph-pixels-env.tsv`). It was not safe to assume: the antialiased arm is
# `VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:26`) and an LCD filter kernel spans its
# neighbours, so the pixels could have bled where `glyph_ink.txt`'s boxes did not.
#
# **The two arms are two different mechanisms and only one of them blends.** `drawString2`'s
# non-antialiased arm (`:1477-1495`) builds a white box, draws black text into it, converts
# it to a byte mask, inverts it and hands it to `fill` — so it is a *binary stencil* painted
# in the processor's own fill value, measured at exactly 2 coverage levels, and it works for
# any ink colour. The antialiased arm (`:1455-1474`) composites the glyph over the **cropped
# destination**, so it needs the blend as well as the coverage, and the blend is measured for
# black ink alone because black is what every row on the pinned target draws.

LEFT_JUSTIFY = 0            # ImageProcessor.java:76-78
CENTER_JUSTIFY = 1
RIGHT_JUSTIFY = 2


def _glyph_level_block(glyph) -> np.ndarray:
    """A glyph's coverage as `(h, w, 3)` level indices, greyscale rows broadcast to three.

    The asset stores one level per *pixel* when a glyph's three channels agree and three per
    pixel when they do not, which is what keeps the whole antialiasing-off grid to a third of
    its size. Both come back the same shape here, because the compositing below is per
    subpixel either way and an `if` per pixel is the thing to avoid.
    """
    _x, _y, w, h, grey, levels = glyph
    block = np.frombuffer(levels, dtype=np.uint8)
    if grey:
        return np.repeat(block.reshape(h, w, 1), 3, axis=2)
    return block.reshape(h, w, 3)


def _text_glyphs(text: str, size: int, style: str, antialiased: bool,
                 family: str = "SansSerif"):
    """`(pen_x, glyph)` for each inked glyph of `text`, and the pen's total advance.

    The pen walks **every** character whether or not it has ink, which is
    `string_pixel_bounds`' rule and for its reason: a character skipped rather than advanced
    past is a wrong answer wearing a right one. `None` when the (style, size, antialiased)
    row is unmeasured or the text reaches a code point outside it — the caller raises.

    **The space is ink-less here and is not ink-less in `glyph_ink.txt`**, which is a
    measurement and a surprise. `GlyphVector.getPixelBounds(" ")` comes back `(-1, 2)` on
    this face (`fonts.glyph_ink`'s docstring records 0 empty boxes over 17,024 code points),
    and the rasterized space puts down **no pixel at all**. Both are true: a pixel *bounds*
    is the glyph vector's idea of its box and this table is what `drawString` actually inks.
    So a trailing space widens `getStringWidth` and draws nothing, and the two tables
    disagreeing is the finding rather than a defect in either.
    """
    from pyfiji.ij1 import fonts
    pixels = fonts.glyph_pixels(size, style, antialiased, family)
    adv = fonts.advances(size, style, family)
    if pixels is None or adv is None:
        return None
    first, glyphs = pixels
    adv_first, table = adv
    pen = 0
    out = []
    for ch in text:
        i, j = ord(ch) - first, ord(ch) - adv_first
        if not (0 <= i < len(glyphs) and 0 <= j < len(table)):
            return None
        if glyphs[i] is not None:
            out.append((pen, glyphs[i]))
        pen += table[j]
    return out, pen


def _composite(channels: np.ndarray, placed, baseline: int, blend) -> None:
    """Blend each glyph over `channels` **in order**, in place. `channels` is `(h, w, 3)`.

    In order, and not as one merged coverage map, because that is what Java2D does and the
    two part company wherever glyph boxes overlap: a later glyph composites over the earlier
    one's result rather than replacing it, and on a face with a negative left side bearing
    the boxes do overlap. The decomposition measurement drove the sequential form, so this is
    the shape that was graded.

    Level 0 is no coverage and its blend row is the identity, so those subpixels are left
    alone rather than passed through the table — which is the difference between touching
    every pixel of a glyph's bounding box and touching only its ink.
    """
    bh, bw = channels.shape[0], channels.shape[1]
    for pen, glyph in placed:
        gx, gy = glyph[0], glyph[1]
        gw, gh = glyph[2], glyph[3]
        x0, y0 = pen + gx, baseline + gy
        # the glyph's box clipped to the buffer, and the matching window of its levels
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(bw, x0 + gw), min(bh, y0 + gh)
        if dx1 <= dx0 or dy1 <= dy0:
            continue
        levels = _glyph_level_block(glyph)[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
        target = channels[dy0:dy1, dx0:dx1]
        if blend.ndim == 3:
            for ch in range(3):
                lvl = levels[:, :, ch]
                inked = lvl != 0
                if inked.any():
                    ch_target = target[:, :, ch]
                    ch_target[inked] = blend[ch, lvl[inked], ch_target[inked]]
            continue
        inked = levels != 0
        if not inked.any():
            continue
        target[inked] = blend[levels[inked], target[inked]]


def _stencil(width: int, height: int, placed, baseline: int) -> np.ndarray:
    """The non-antialiased arm's binary mask — where any glyph put ink down.

    `drawString2:1488-1490` converts the rendered box to a byte mask and **inverts** it, so
    the mask is non-zero exactly where the text is. With antialiasing off the rasterizer
    emits two coverage levels and nothing between, so `level != 0` is that mask exactly and
    an OR over the glyphs is the same answer as compositing them: level 0 is the identity, so
    a later glyph's blank subpixel cannot rub out an earlier glyph's ink.
    """
    mask = np.zeros((height, width), dtype=bool)
    for pen, glyph in placed:
        gx, gy, gw, gh = glyph[0], glyph[1], glyph[2], glyph[3]
        x0, y0 = pen + gx, baseline + gy
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(width, x0 + gw), min(height, y0 + gh)
        if dx1 <= dx0 or dy1 <= dy0:
            continue
        levels = _glyph_level_block(glyph)[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)]
        mask[dy0:dy1, dx0:dx1] |= (levels != 0).any(axis=2)
    return mask


def draw_string(plane: Plane, text: str, x: int, y: int, size: int, style: str = "PLAIN",
                antialiased: bool | None = None, color=(0, 0, 0),
                justification: int = LEFT_JUSTIFY,
                family: str = "SansSerif",
                background=None,
                raw_value: float | None = None) -> tuple[Plane, int]:
    """`drawString(String)` after a `moveTo(x, y)` — ImageProcessor.java:1425-1435.

        if (s==null || s.equals("")) return;
        setupFontMetrics();
        if (s.indexOf("\\n")==-1) drawString2(s);
        else { String[] s2 = Tools.split(s, "\\n");
               for (int i=0; i<s2.length; i++) drawString2(s2[i]); }

    `x` is the left, centre or right end of the string by `justification`; `y` is the
    **bottommost** position including the descent, and it is the first line's for a
    multi-line string. Returns `(plane, cy)` — the plane because PyFiji's is frozen where
    ij1 draws in place, and `cy` because `drawString2` advances it by one line height per
    line and a caller that draws a second string relative to the first needs the number ij1
    would have left on the processor (ADR 0007: there is no processor to leave it on).

    `antialiased=None` asks `antialiased_text`, which is the flag `setFont` and
    `setAntialiasedText` would have left — and is **not** simply "large font": it is read off
    the pixel type and the display range of the image behind the text.

    The empty string returns before `setupFontMetrics`, so a caller gets the plane back
    untouched and `cy` unmoved — which matters on this port rather than in the abstract,
    because `SurfacePlotter.drawAxis:349` passes `""` for every uncalibrated image and ij1's
    own early return is what makes that silence rather than an empty box.

    **`family` reaches the box and not the glyphs.** `drawString2` sizes its rendering box
    from `fontMetrics.getHeight()` and puts the baseline at `h - getDescent()` (`:1451-1452`,
    `:1464`), and those two numbers are the composite logical font's where `SansSerif` is
    asked for and the physical face's where `Arial` is — 19 and 4 against 17 and 3 at 14 px.
    The *glyphs* are the same, which is ADR 0003 and is why there is one atlas; the box they
    sit in is not, which is why there is an argument. `ij.gui.Plot` is the only caller that
    passes one ([#570](https://github.com/aseeber/PyFiji/issues/570)); it is the only class
    in the pinned tree that names a physical family for text it rasterizes itself.
    """
    if not text:                                                   # :1426
        return plane, int(y)
    if antialiased is None:
        antialiased = antialiased_text(plane, size)
    cy = int(y)
    lines = text.split("\n") if "\n" in text else [text]           # :1428-1433
    if background is not None:                                     # :1530-1558
        from pyfiji.ij1 import fonts

        ascent, descent, _leading, line_h = fonts.java_font_metrics(size, family)
        h = ascent + descent                                       # :1534
        y2 = cy                                                    # :1535
        if len(lines) > 1 or "\n" in text:                         # :1536-1544
            w = max((get_string_width(plane, ln, size, style, antialiased, family)
                     for ln in lines), default=0)
            y2 += line_h * (len(lines) - 1)
            h += line_h * (len(lines) - 1)
        else:                                                      # :1546
            w = get_string_width(plane, text, size, style, antialiased, family)
        x2 = int(x)                                                # :1547
        if justification == CENTER_JUSTIFY:                        # :1548-1549
            x2 -= w // 2
        elif justification == RIGHT_JUSTIFY:                       # :1550-1551
            x2 -= w
        if w > 0 and h > 0:
            bg_rect = set_roi(plane, (x2, y2 - h, w, h))           # :1553
            plane = fill(plane, bg_rect, color_value(plane, background))  # :1552, :1554
    for line in lines:
        plane, cy = _draw_string2(plane, line, int(x), cy, size, style, antialiased,
                                  color, justification, family, raw_value=raw_value)
    return plane, cy


def _draw_string2(plane: Plane, text: str, cx: int, cy: int, size: int, style: str,
                  antialiased: bool, color, justification: int,
                  family: str = "SansSerif",
                  raw_value: float | None = None) -> tuple[Plane, int]:
    """One line of it — ImageProcessor.java:1439-1498, both arms.

    The arms are chosen by `antialiasedText && cxx>=0 && cy-h>=0` (`:1455`), so a string
    whose box hangs off the **top or left** silently takes the binary arm however the flag is
    set — and a string hanging off the right or bottom does not, which is an asymmetry worth
    keeping rather than tidying: `insert` and `fill` both clip, and the two arms clip
    differently.
    """
    from pyfiji.ij1 import fonts, rank_filters

    w = get_string_width(plane, text, size, style, antialiased, family)     # :1440
    cxx = cx
    if justification == CENTER_JUSTIFY:                             # :1442-1445
        cxx -= w // 2
    elif justification == RIGHT_JUSTIFY:
        cxx -= w
    _ascent, descent, _leading, h = fonts.java_font_metrics(size, family)  # :1446, :1451-1452
    if w <= 0 or h <= 0:                                            # :1447
        return plane, cy
    # **The two arms do not read the same atlas, and the width does not follow the arm.**
    # `w` comes from `getStringWidth`, which measures through the processor's own
    # `fontMetrics` and so moves with `antialiasedText`. The *rendering* does not: the
    # fallback arm builds its own `Graphics2D` and sets `Java2.setAntialiasedText(g, false)`
    # at `:1477` whatever the flag says, so a string that lands there draws
    # non-antialiased glyphs inside a box measured with the antialiased metrics. Reading
    # one atlas for both was wrong on every right-justified string whose box starts left of
    # the origin -- 116 rows of `drawstring-reference.tsv`, and none of the left-justified
    # ones, because that is exactly the set `:1455`'s `cxx>=0` sends down here.
    arm_a = antialiased and cxx >= 0 and cy - h >= 0                # :1455
    placed = _text_glyphs(text, size, style, arm_a, family)
    if placed is None:
        raise shortfall.NotTranscribed(
            f"no measured glyph coverage for {family} {style} {size}px antialiased={arm_a}, "
            f"or a code point outside it in {text!r} -- src/pyfiji/ij1/glyph_pixels.txt "
            f"carries SansSerif sizes 9, 12, 14, 15, 18 and 24 (and glyph_serif.txt carries "
            f"Serif aa=False), which is narrower than font_advances.txt on purpose "
            f"(a glyph's pixels are three orders of magnitude more than its box); extending "
            f"it means running tools/glyph_pixels_reference.js rather than interpolating")
    glyphs, _advance = placed
    baseline = h - descent                                          # :1464, :1482

    if arm_a:
        blend = fonts.text_blend(True, color_value_for_blend(plane, color))
        if blend is not None:
            table = np.frombuffer(b"".join(blend), dtype=np.uint8).reshape(len(blend), 256)
        else:
            rgb_vals = tuple(int(v) for v in color)
            if len(rgb_vals) != 3:
                raise shortfall.NotTranscribed(
                    f"no measured text blend for ink {color!r} -- expected a 3-channel RGB "
                    f"triple for ImageProcessor.drawString2 (:1458-1464)")
            table = np.stack([
                np.frombuffer(b"".join(fonts.text_blend_channel(True, v)),
                              dtype=np.uint8).reshape(8, 256)
                for v in rgb_vals
            ])
        rx, ry, rw, rh = set_roi(plane, (cxx, cy - h, w, h))        # :1457
        if rw == 0 or rh == 0:                                      # :1460-1461
            return plane, cy
        # `new BufferedImage(w, h, TYPE_INT_RGB)` is black, and `drawImage` paints the crop
        # at 0,0 — so when the roi clipped, the rest of the box stays BLACK and is inserted.
        buf = np.zeros((h, w, 3), dtype=np.uint8)                   # :1448
        packed = convert_to_rgb(crop(plane, (rx, ry, rw, rh))).pixels   # :1462
        buf[:rh, :rw, 0] = (packed >> 16) & 0xFF
        buf[:rh, :rw, 1] = (packed >> 8) & 0xFF
        buf[:rh, :rw, 2] = packed & 0xFF
        _composite(buf, glyphs, baseline, table)                # :1463-1464
        # `new ColorProcessor(bi)` grabs an INT_RGB image, whose pixels carry an opaque
        # alpha -- so the high byte is 0xFF and not 0, which `insert` then writes through
        # to an RGB destination. Dropping it is invisible on a ByteProcessor, where
        # `convertToByte` reads the low three bytes, and wrong on every pixel of a
        # ColorProcessor.
        rgb = (np.uint32(0xFF000000)                                # :1466
               | (buf[:, :, 0].astype(np.uint32) << 16)
               | (buf[:, :, 1].astype(np.uint32) << 8)
               | buf[:, :, 2].astype(np.uint32))
        text_plane = Plane(rgb, COLOR_RGB, None, None, None)
        if plane.image_type in (GRAY8, COLOR_256):                  # :1467-1470
            text_plane = convert_to_byte(text_plane, False)
            if rank_filters.is_inverted_lut(plane):
                text_plane = invert(text_plane)
        return insert(plane, text_plane, cxx, cy - h), cy + h        # :1472-1473

    mask = _stencil(w, h, glyphs, baseline)                          # :1477-1490
    if cxx < plane.width and cy - h < plane.height:                  # :1491
        rect = set_roi(plane, (cxx, cy - h, w, h))                   # :1493
        clipped = set_roi_mask(plane, (cxx, cy - h, w, h), mask.astype(np.uint8))
        ink = (fill_value(plane, raw_value)
               if raw_value is not None else color_value(plane, color))
        plane = fill(plane, rect, ink, clipped)                      # :1492-1494
    return plane, cy + h                                             # :1497


def color_value_for_blend(plane: Plane, color) -> int:
    """The ink the antialiased arm hands to `Graphics2D.setColor`, as a packed RGB.

    The argument is an `(r, g, b)` triple, which is `color_value`'s own contract so the two
    are given the same thing at a call site.

    `:1463` is `g.setColor(drawingColor)` — the `java.awt.Color` `setColor` was given, and
    **not** `fgColor`, which is the palette index or rescaled value `color_value` returns.
    The two differ on every non-RGB processor, and the difference is the whole reason this
    is a separate function from `color_value` rather than a second use of it: a 16-bit
    processor whose display range starts above zero fills black as `getMin()` and still
    *draws text* in literal black.
    """
    r, g, b = (int(v) for v in color)
    return ((r & 0xFF) << 16) | ((g & 0xFF) << 8) | (b & 0xFF)


def reset(plane: Plane, snapshot_pixels: np.ndarray) -> Plane:
    """`reset()`, ImageProcessor's four overrides -- the pixels, and nothing else.

        ByteProcessor.java:175-179    System.arraycopy(snapshotPixels, 0, pixels, ...)
        ColorProcessor.java:197-202   the same, plus `caSnapshot = null`
        ShortProcessor.java:200-206   the same, plus `findMinAndMax()`
        FloatProcessor.java:253-258   the same, and **no** range recalculation

    `snapshot` above is what produces the array, and the asymmetry between the two 16-bit
    lines is the thing to keep: `ShortProcessor.reset` calls `findMinAndMax()`, so undoing
    a filter on a 16-bit image **recomputes the display range from the restored pixels**,
    while the float one leaves whatever range the snapshot fixed. Both are transcribed
    rather than unified.

    Reached here because `ij.plugin.ScaleBar` snapshots the front image before it does
    anything (`ScaleBar.java:57`) and `removeScalebar:87` resets it before every redraw --
    which is how the dialog's live preview does not accumulate bars on the pixels.

    **In place, because ij1's is.** Every override is a `System.arraycopy` into the live
    `pixels` array, so an `ImagePlus` holding a view of it sees the restore without being
    told. A `Plane` is frozen and its `pixels` is not, which is the one place in this module
    that asymmetry is load-bearing rather than incidental. The returned `Plane` carries the
    16-bit range recomputation; the array is the same object that went in.
    """
    np.copyto(plane.pixels, snapshot_pixels)
    if plane.image_type == GRAY16:                                 # ShortProcessor.java:204
        return plane.like(plane.pixels,
                          dmin=float(plane.pixels.min()),
                          dmax=float(plane.pixels.max()))
    return plane
