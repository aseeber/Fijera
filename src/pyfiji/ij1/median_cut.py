"""TRANSCRIPTION — ij/process/MedianCut.java, the whole class, 527 lines.

Heckbert's median cut over a 32x32x32 histogram, with Michael Schmid's 2023-11-26
refinement on top of it. `ImageConverter.convertRGBtoIndexedColor` is its only caller in
1.54p (`ImageConverter.java:377-378`), and the two rows that reach *that* are
`Image ▸ Type ▸ 8-bit Color` and — the one this ticket is about —
`GifWriter.java:91`'s per-slice `new ImageConverter(tmp).convertRGBtoIndexedColor(256)`.
Findings: `docs/wayfinder/save-as-writers.md` §8
([#606](https://github.com/aseeber/PyFiji/issues/606)).

THE HISTOGRAM IS 15-BIT AND THE COLOURS ARE NOT
===============================================
`hist` is indexed by `bgr15(r,g,b)` — five bits per channel, so each bin is an 8x8x8 box of
the 24-bit cube. The thing that makes this class *not* a plain 5-bit quantiser is the three
arrays beside it (`:28`, `:55-57`)::

    sumOffsetR[bgr15] += r - ((r>>3)<<3);

the running sum of each pixel's offset *inside* its box. Every colour this class emits is
`red(bin) + sumOffsetR[bin]/hist[bin]` — the exact mean of the pixels that fell in the box,
not the box's origin. Schmid's header says so in as many words: *"the color in the output is
the exact average of the pixel colors (not the weighted average of the bin origins)"*.

**THE TWO PLACES THAT DIVIDE BY `hist` DIVIDE DIFFERENTLY, AND IT IS NOT A STYLE CHOICE.**

    :314   double rBin = red(i) + sumOffsetR[i]/hist[i];                 // long / int
    :388   rLUT[k] = (byte)Math.round(red(h) + sumOffsetR[h]*(1./hist[h]));

`:314`'s divisor is an `int` and its dividend a `long`, so Java does **integer** division and
truncates toward zero *before* the sum is promoted to `double`; `:388` multiplies by a
`double` reciprocal and keeps the fraction. The same quantity, computed two ways, three lines
of each other's code — a bin whose mean red is 4.75 above its origin contributes `+4` to the
distance search and `+4.75` to the colour it would be given. Transcribed as written: the
first uses `//` on non-negative longs, the second stays in floating point. Nothing in PyFiji
could have inferred this from the comments, and nothing in ij1 marks it.

`Math.round(double)` is **not** Python's `round`: it is `floor(x + 0.5)`, so it rounds halves
*up* where Python rounds them to even. `_round_half_up` is that, and it is used at every one
of the five sites that narrow a mean to a byte (`:284-286`, `:357-359`, `:388-390`).

THE SORT IS GOSLING'S QUICKSORT AND THE KEYS ARE UNIQUE
=======================================================
`quickSort:453-480` is the SortDemo applet's, recursive, with a middle pivot. It sorts
`histPtr[lower..upper]`, whose entries are **distinct** 15-bit codes — `:138-143` writes each
`i` with `hist[i]!=0` exactly once, and `reorderColors` is a bijection on 15-bit words. A
correct sort of distinct keys has one answer, so the recursion's shape is unobservable; what
is observable is that it runs at all, and `_quick_sort` keeps ij1's partition and swaps with
the recursion unrolled onto an explicit stack, because `HSIZE` is 32768 and CPython's frame
limit is three orders of magnitude below a quicksort's worst case.

WHAT THE REFINEMENT DOES WHEN IT ORPHANS A COLOUR
=================================================
`improveInverseMap:306-384` reassigns every occupied bin to its nearest LUT entry, then
recomputes the centroids of the entries that changed. An entry that ends up with no bin is
`unused[k]`, and `:367-381` gives it the bin with the worst `distanceSqr[i]*hist[i]` —
"badness", the squared error weighted by how many pixels suffer it. `distanceSqr` is the
distance from **before** the recomputation, so the replacement is chosen against the previous
round's colours. Up to five rounds, stopping early when a round changes nothing (`:257-260`).

NOT TRANSCRIBED, each a named absence rather than a silence:

* **`convert(int)` at `:117-120`**, which wraps `convertToByte` in `ip.createImage()`. No
  caller in 1.54p — `grep -n "\\.convert(" ij/` finds none — and PyFiji has no AWT `Image`.
* **`getColorCount` (`:65-70`) and `getModalColor` (`:72-81`)**, package-private and
  called by nothing in the pinned tree. Both are three lines over `hist`; they are left out
  because an untested reading of a private helper is worth less than the sentence saying it
  is not here.
* **`Cube.toString` (`:517-524`)**, a debug string with no reader.
* **`IJ.showProgress`/`showStatus`** at `:42-43`, `:133`, `:205-206`, `:212`, `:214`,
  `:255`, `:490`, `:497`. `image_converter` already declines the pair for the same reason:
  the row that reaches this one is `Gif...`, whose own progress calls are at
  `GifWriter.java:81-82`, and neither appears in a committed cell.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1.lut import Lut

#: MedianCut.java:23 — maximum number of output colours, and the length of `list`.
MAXCOLORS = 256

#: MedianCut.java:24 — the histogram is 2**15 bins, five bits per channel.
HSIZE = 32768


def bgr15(r: int, g: int, b: int) -> int:
    """MedianCut.java:85-88, the three-argument form.

    The docstring ij1 put on it is a warning this port cannot reproduce and must not drop:
    *"Do NOT call with byte arguments, these would be converted to negative ints for values
    >=128."* Every caller here already masks with `0xff`.
    """
    return ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3)


def bgr15_packed(c: int) -> int:
    """MedianCut.java:91-96, the one-argument form — a packed 24-bit colour to a bin.

    Not `bgr15(red(c), green(c), blue(c))` with the shifts spelled out: ij1 does it in three
    masked shifts that never materialise the 8-bit channels, and the alpha byte is dropped by
    the masks rather than by a cast.
    """
    return (((c & 0xF80000) >> 19)          # r5
            | ((c & 0xF800) >> 6)           # g5 << 5
            | ((c & 0xF8) << 7))            # b5 << 10


def red(x: int) -> int:
    """MedianCut.java:99-101 — the red origin of bin `x`, 0..248 in steps of 8."""
    return (x & 31) << 3


def green(x: int) -> int:
    """MedianCut.java:104-106."""
    return (x >> 2) & 0xF8


def blue(x: int) -> int:
    """MedianCut.java:109-111."""
    return (x >> 7) & 0xF8


def get_distance_sqr(r1, g1, b1, r2, g2, b2) -> float:
    """MedianCut.java:394-396 — squared Euclidean distance in RGB, `static`."""
    return (r2 - r1) * (r2 - r1) + (g2 - g1) * (g2 - g1) + (b2 - b1) * (b2 - b1)


def _round_half_up(x: float) -> int:
    """`java.lang.Math.round(double)` — `floor(x + 0.5)`, and Python's `round` is not it.

    Every value narrowed here is a non-negative mean of channel values, so the difference
    from `round` shows at exactly the halves: ij1 sends 0.5 to 1 and Python sends it to 0.
    """
    return int(np.floor(x + 0.5))


class Cube:
    """MedianCut.java:504-526 — one box in the colour space, plus its slice of `histPtr`.

    `lower`/`upper` are **indices into `histPtr`**, not colours, which is what lets a split
    be a pair of array bounds; `rmin..bmax` are the 8-bit origins `Shrink` tightened onto.
    """

    __slots__ = (
        "bmax",
        "bmin",
        "count",
        "gmax",
        "gmin",
        "level",
        "lower",
        "rmax",
        "rmin",
        "upper",
    )

    def __init__(self):
        self.lower = 0
        self.upper = 0
        self.count = 0                                        # :514
        self.level = 0
        self.rmin = self.rmax = 0
        self.gmin = self.gmax = 0
        self.bmin = self.bmax = 0


class MedianCut:
    """MedianCut.java:21-501.

    `pixels` is the packed-RGB plane `ColorProcessor.getPixels()` hands over; alpha is
    ignored, as `:30` says. Constructed once per image and then asked for one quantisation.
    """

    def __init__(self, pixels, width: int, height: int):
        """MedianCut.java:34-59 — builds the histogram and the three offset sums.

        ij1 walks `width*height` pixels one at a time; the four accumulations are sums over
        a set and therefore order-free, so they are done with `np.bincount` here. That is a
        change of *order*, not of arithmetic: every term is the same integer.

        `ColorProcessor`'s second constructor (`:61-63`) is the same body reached through
        `ip.getPixels()`; PyFiji has no processor object, so it is this one signature.
        """
        self.pixels32 = np.asarray(pixels, dtype=np.uint32).reshape(-1)   # :37
        self.width = int(width)                                           # :38
        self.height = int(height)                                         # :39
        n = self.width * self.height
        flat = self.pixels32[:n]
        r = ((flat >> 16) & 0xFF).astype(np.int64)                        # :50
        g = ((flat >> 8) & 0xFF).astype(np.int64)                         # :51
        b = (flat & 0xFF).astype(np.int64)                                # :52
        bins = ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3)              # :53
        self.hist = np.bincount(bins, minlength=HSIZE).astype(np.int64)   # :54
        self.sum_offset_r = np.bincount(bins, weights=r - ((r >> 3) << 3),  # :55
                                        minlength=HSIZE).astype(np.int64)
        self.sum_offset_g = np.bincount(bins, weights=g - ((g >> 3) << 3),  # :56
                                        minlength=HSIZE).astype(np.int64)
        self.sum_offset_b = np.bincount(bins, weights=b - ((b >> 3) << 3),  # :57
                                        minlength=HSIZE).astype(np.int64)
        self.hist_ptr = None                                              # :26
        self.inverse_map = None                                           # :27
        self.list = None                                                  # :29
        self.cm = None                                                    # :32

    # ------------------------------------------------------------------ the main entry
    def convert_to_byte(self, maxcubes: int):
        """MedianCut.java:123-216 — the median cut itself.

        Returns `(pixels8, cm)` where `pixels8` is a `height x width` `uint8` plane and `cm`
        is the `Lut` standing in for `IndexColorModel`. ij1 returns a `ByteProcessor` carrying
        both (`:496`); ADR 0007 keeps the palette on the image, so the pair is explicit.
        """
        self.list = [None] * MAXCOLORS                        # :134
        self.hist_ptr = np.zeros(HSIZE, dtype=np.int64)       # :135
        ncubes = 0                                            # :136
        cube = Cube()                                         # :137
        color = 0
        occupied = np.nonzero(self.hist)[0]                   # :138-143
        self.hist_ptr[:len(occupied)] = occupied
        color = len(occupied)
        cube.count = int(self.hist[occupied].sum())
        cube.lower = 0                                        # :144
        cube.upper = color - 1
        cube.level = 0                                        # :145
        self._shrink(cube)                                    # :146
        self.list[ncubes] = cube                              # :147
        ncubes += 1

        longdim = 0                                           # :129
        while ncubes < maxcubes:                              # :150
            # :152-161 — the next cube to split is the lowest-level splittable one, and
            # `list[k].lower == list[k].upper` is a cube holding a single colour.
            level = 255
            splitpos = -1
            for k in range(ncubes):
                if self.list[k].lower == self.list[k].upper:
                    pass                                      # :155-156, ij1's empty arm
                elif self.list[k].level < level:
                    level = self.list[k].level
                    splitpos = k
            if splitpos == -1:                                # :162-163
                break

            cube = self.list[splitpos]                        # :166
            lr = cube.rmax - cube.rmin                        # :167
            lg = cube.gmax - cube.gmin
            lb = cube.bmax - cube.bmin
            # :170-172 — three *independent* `if`s, not a chain, so a tie goes to the last
            # one that matches: lr==lg==lb picks blue, and lr==lg>lb picks green.
            if lr >= lg and lr >= lb:
                longdim = 0
            if lg >= lr and lg >= lb:
                longdim = 1
            if lb >= lr and lb >= lg:
                longdim = 2

            self._reorder_colors(cube.lower, cube.upper, longdim)     # :175
            self._quick_sort(cube.lower, cube.upper)                  # :176
            self._restore_color_order(cube.lower, cube.upper, longdim)  # :177

            # :180-186 — the median is the first index at which the running count has
            # reached half the cube's. `i` escapes the loop in Java, so an exhausted loop
            # leaves it at `cube.upper`, which is the value `median` then takes.
            count = 0
            i = cube.upper
            for i in range(cube.lower, cube.upper):
                if count >= cube.count // 2:
                    break
                count = count + int(self.hist[int(self.hist_ptr[i])])
            else:
                i = cube.upper
            median = i                                        # :186

            cube_a = Cube()                                   # :190
            cube_a.lower = cube.lower                         # :191
            cube_a.upper = median - 1                         # :192
            cube_a.count = count                              # :193
            cube_a.level = cube.level + 1                     # :194
            self._shrink(cube_a)                              # :195
            self.list[splitpos] = cube_a                      # :196

            cube_b = Cube()                                   # :198
            cube_b.lower = median                             # :199
            cube_b.upper = cube.upper                         # :200
            cube_b.count = cube.count - count                 # :201
            cube_b.level = cube.level + 1                     # :202
            self._shrink(cube_b)                              # :203
            self.list[ncubes] = cube_b                        # :204
            ncubes += 1

        self._make_inverse_map(ncubes)                        # :213
        return self._make_image()                             # :215

    # ------------------------------------------------------------------ the helpers
    def _shrink(self, cube):
        """MedianCut.java:218-244 — the tight 8-bit box around the cube's colours.

        An **empty** cube (`upper < lower`) leaves ij1's sentinels in place: `rmin=255`,
        `rmax=0`. That is reachable — `cubeA.upper = median-1` is `cube.lower-1` whenever the
        median lands on the first index — and `convertToByte` then reads `rmax-rmin` as `-255`
        for all three channels, which makes every `>=` comparison at `:170-172` true and
        picks blue. Transcribed rather than guarded.
        """
        rmin, rmax = 255, 0                                   # :226
        gmin, gmax = 255, 0                                   # :227
        bmin, bmax = 255, 0                                   # :228
        for i in range(cube.lower, cube.upper + 1):           # :229
            color = int(self.hist_ptr[i])                     # :230
            r, g, b = red(color), green(color), blue(color)   # :231-233
            if r > rmax:
                rmax = r
            if r < rmin:
                rmin = r
            if g > gmax:
                gmax = g
            if g < gmin:
                gmin = g
            if b > bmax:
                bmax = b
            if b < bmin:
                bmin = b
        cube.rmin, cube.rmax = rmin, rmax                     # :241-243
        cube.gmin, cube.gmax = gmin, gmax
        cube.bmin, cube.bmax = bmin, bmax

    def _reorder_colors(self, lo, hi, long_dim):
        """MedianCut.java:398-423 — rotate the 15-bit word so `long_dim` is the high field.

        Sorting a `(b5,g5,r5)` word ascending sorts on blue first, which is why `case 2` is
        empty: blue is already the most significant field.
        """
        a = self.hist_ptr
        if long_dim == 0:                                     # :404-410
            for i in range(lo, hi + 1):
                c = int(a[i])
                r = c & 31
                a[i] = (r << 10) | (c >> 5)
        elif long_dim == 1:                                   # :411-418
            for i in range(lo, hi + 1):
                c = int(a[i])
                r = c & 31
                g = (c >> 5) & 31
                b = c >> 10
                a[i] = (g << 10) | (b << 5) | r

    def _restore_color_order(self, lo, hi, long_dim):
        """MedianCut.java:426-450 — the inverse of `_reorder_colors`."""
        a = self.hist_ptr
        if long_dim == 0:                                     # :431-437
            for i in range(lo, hi + 1):
                c = int(a[i])
                r = c >> 10
                a[i] = ((c & 1023) << 5) | r
        elif long_dim == 1:                                   # :438-445
            for i in range(lo, hi + 1):
                c = int(a[i])
                r = c & 31
                g = c >> 10
                b = (c >> 5) & 31
                a[i] = (b << 10) | (g << 5) | r

    def _quick_sort(self, lo0, hi0):
        """MedianCut.java:453-480 — Gosling's quicksort, recursion on an explicit stack.

        The partition, the pivot (`a[(lo0+hi0)/2]`, taken **by value** before any swap) and
        the two swap-and-step guards are ij1's statement for statement. The two recursive
        calls at `:475-478` become two pushes, so the sub-ranges are visited in the other
        order — which cannot be observed, because they are disjoint and the keys are
        distinct. See the module docstring for why the keys are distinct.
        """
        a = self.hist_ptr
        stack = [(lo0, hi0)]
        while stack:
            lo0, hi0 = stack.pop()
            if hi0 > lo0:                                     # :460
                lo, hi = lo0, hi0                             # :456-457
                mid = int(a[(lo0 + hi0) // 2])                # :461
                while lo <= hi:                               # :462
                    while lo < hi0 and a[lo] < mid:           # :463-464
                        lo += 1
                    while hi > lo0 and a[hi] > mid:           # :465-466
                        hi -= 1
                    if lo <= hi:                              # :467
                        a[lo], a[hi] = a[hi], a[lo]           # :468-470
                        lo += 1
                        hi -= 1
                if lo0 < hi:                                  # :475-476
                    stack.append((lo0, hi))
                if lo < hi0:                                  # :477-478
                    stack.append((lo, hi0))

    def _make_inverse_map(self, ncubes):
        """MedianCut.java:246-262 — the colour map, then up to five refinement rounds."""
        r_lut = [0] * 256                                     # :251
        g_lut = [0] * 256                                     # :252
        b_lut = [0] * 256                                     # :253
        self.inverse_map = np.zeros(HSIZE, dtype=np.uint8)    # :254
        self._create_inverse_map(ncubes, r_lut, g_lut, b_lut)  # :256
        for _ in range(5):                                    # :257-260
            if not self._improve_inverse_map(ncubes, r_lut, g_lut, b_lut):
                break
        # :261 — `new IndexColorModel(8, ncubes, rLUT, gLUT, bLUT)`. The map size is
        # **ncubes**, not 256: a quantisation that ran out of cubes to split hands back a
        # palette shorter than the full table, and `GifWriter`'s `Process8bitCLT` reads
        # exactly that length off `getMapSize()` (`GifWriter.java:423`).
        self.cm = Lut(np.array([[r_lut[k], g_lut[k], b_lut[k]] for k in range(ncubes)],
                               dtype=np.uint8))

    def _create_inverse_map(self, ncubes, r_lut, g_lut, b_lut):
        """MedianCut.java:268-298 — each cube's centroid into the LUT, each bin into the map.

        The centroid is `sum(origin*count + offsets) / cube.count`, which is the mean of the
        actual pixel colours; `cube.count` is the number of *pixels*, carried down through
        every split at `:193` and `:201`.
        """
        for k in range(ncubes):                               # :269
            rsum = gsum = bsum = 0                            # :270
            cube = self.list[k]                               # :271
            for i in range(cube.lower, cube.upper + 1):       # :273
                color15 = int(self.hist_ptr[i])               # :274
                count = int(self.hist[color15])
                rsum += red(color15) * count + int(self.sum_offset_r[color15])     # :276
                gsum += green(color15) * count + int(self.sum_offset_g[color15])   # :278
                bsum += blue(color15) * count + int(self.sum_offset_b[color15])    # :280
            r_lut[k] = _round_half_up(rsum / cube.count) & 0xFF   # :284
            g_lut[k] = _round_half_up(gsum / cube.count) & 0xFF   # :285
            b_lut[k] = _round_half_up(bsum / cube.count) & 0xFF   # :286
        for k in range(ncubes):                               # :291
            cube = self.list[k]                               # :292
            for i in range(cube.lower, cube.upper + 1):       # :293
                self.inverse_map[int(self.hist_ptr[i])] = k   # :295

    def _improve_inverse_map(self, ncubes, r_lut, g_lut, b_lut) -> bool:
        """MedianCut.java:306-384 — Schmid's refinement. True when anything moved.

        Three passes: reassign every occupied bin to its nearest LUT entry (`:310-338`),
        recompute the centroids of the entries that gained or lost a bin (`:345-366`), and
        re-seat any entry left with no bins at all (`:367-381`).

        `:318`'s early exit is not an optimisation — a bin that *is* one of the LUT colours
        is pinned to that entry whatever a later entry's distance says, and the `break` is
        what makes "colors that occur very often are exactly perserved" true.
        """
        changes = False                                       # :307
        color_changed = [False] * ncubes                      # :308
        distance_sqr = np.zeros(HSIZE, dtype=np.float64)      # :309
        lut_bins = [bgr15(r_lut[k], g_lut[k], b_lut[k]) for k in range(ncubes)]
        for i in np.nonzero(self.hist)[0]:                    # :310-311
            i = int(i)
            count = int(self.hist[i])
            nearest_color = -1                                # :312
            min_distance_sqr = float("inf")                   # :313, Double.MAX_VALUE
            # **Integer division, and `:388` does the same arithmetic in floating point.**
            # See the module docstring; both are transcribed as ij1 wrote them.
            r_bin = red(i) + int(self.sum_offset_r[i]) // count      # :314
            g_bin = green(i) + int(self.sum_offset_g[i]) // count    # :315
            b_bin = blue(i) + int(self.sum_offset_b[i]) // count     # :316
            for k in range(ncubes):                           # :317
                if i == lut_bins[k]:                          # :318
                    min_distance_sqr = 0                      # :319
                    nearest_color = k                         # :320
                    self.inverse_map[i] = k                   # :321
                    break                                     # :322
                d_sqr = get_distance_sqr(r_lut[k], g_lut[k], b_lut[k],
                                         r_bin, g_bin, b_bin)         # :324
                if d_sqr < min_distance_sqr:                  # :325
                    min_distance_sqr = d_sqr
                    nearest_color = k
            distance_sqr[i] = min_distance_sqr                # :330
            if nearest_color != int(self.inverse_map[i]):     # :331
                changes = True                                # :332
                color_changed[nearest_color] = True           # :333
                color_changed[int(self.inverse_map[i])] = True  # :334
                self.inverse_map[i] = nearest_color           # :335
        if changes:                                           # :339
            unused = [False] * ncubes                         # :340
            rsum = [0] * ncubes                               # :341
            gsum = [0] * ncubes
            bsum = [0] * ncubes
            n_pxl = [0] * ncubes                              # :344
            # `:345` walks **all** of `hist`, empty bins included, and an empty bin
            # contributes `red(i)*0 + 0` to the sums and `0` to `nPxl` — so the arm is inert
            # for them and the loop is restricted to the occupied bins here.
            for i in np.nonzero(self.hist)[0]:                # :345
                i = int(i)
                k = int(self.inverse_map[i])                  # :346
                if color_changed[k]:                          # :347
                    count = int(self.hist[i])
                    rsum[k] += red(i) * count + int(self.sum_offset_r[i])      # :348
                    gsum[k] += green(i) * count + int(self.sum_offset_g[i])    # :349
                    bsum[k] += blue(i) * count + int(self.sum_offset_b[i])     # :350
                    n_pxl[k] += count                         # :351
            for k in range(ncubes):                           # :354
                if color_changed[k]:                          # :355
                    if n_pxl[k] > 0:                          # :356
                        r_lut[k] = _round_half_up(rsum[k] / n_pxl[k]) & 0xFF   # :357
                        g_lut[k] = _round_half_up(gsum[k] / n_pxl[k]) & 0xFF   # :358
                        b_lut[k] = _round_half_up(bsum[k] / n_pxl[k]) & 0xFF   # :359
                    else:
                        unused[k] = True                      # :364
            for k in range(ncubes):                           # :367
                if unused[k]:                                 # :368
                    worst = 0.0                               # :369
                    i_of_worst = -1                           # :370
                    for i in range(HSIZE):                    # :371
                        badness = distance_sqr[i] * int(self.hist[i])          # :372
                        if badness > worst:                   # :373
                            worst = badness
                            i_of_worst = i
                    self._set_color_to_bin_centroid(i_of_worst, r_lut, g_lut, b_lut, k)  # :378
                    self.inverse_map[i_of_worst] = k          # :379
        return changes                                        # :383

    def _set_color_to_bin_centroid(self, hist_index, r_lut, g_lut, b_lut, lut_index):
        """MedianCut.java:387-391 — bin `hist_index`'s exact mean colour into entry `lut_index`.

        `sumOffsetR[h]*(1./hist[h])` keeps the fraction, where `:314` three dozen lines above
        throws it away. The module docstring has the whole of that.
        """
        h = hist_index
        count = int(self.hist[h])
        r_lut[lut_index] = _round_half_up(
            red(h) + int(self.sum_offset_r[h]) * (1.0 / count)) & 0xFF         # :388
        g_lut[lut_index] = _round_half_up(
            green(h) + int(self.sum_offset_g[h]) * (1.0 / count)) & 0xFF       # :389
        b_lut[lut_index] = _round_half_up(
            blue(h) + int(self.sum_offset_b[h]) * (1.0 / count)) & 0xFF        # :390

    def _make_image(self):
        """MedianCut.java:483-499 — every pixel through `bgr15` and then through `inverseMap`.

        `new ByteProcessor(width, height, pixels8, cm)` is the return; here it is the plane
        and the `Lut`, because ADR 0007 has no processor to carry the pair.
        """
        n = self.width * self.height
        color16 = ((self.pixels32[:n] & 0xF80000) >> 19) \
            | ((self.pixels32[:n] & 0xF800) >> 6) \
            | ((self.pixels32[:n] & 0xF8) << 7)                # :493
        pixels8 = self.inverse_map[color16.astype(np.intp)]    # :494
        return pixels8.reshape(self.height, self.width).copy(), self.cm   # :496
