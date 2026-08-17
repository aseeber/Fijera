"""TRANSCRIPTION — ij/process/StackProcessor.java's 3D filter, the arithmetic behind
`Process ▸ Filters ▸ Mean 3D...` and its four siblings.

`Filters3D` decides *which* statistic and hands the work to threads; each thread makes a
`StackProcessor` and calls `filter3D` once per chunk of slices (`Filters3D.java:107-110`).
Everything that decides a pixel is in this file and in `array_util`.

THE KERNEL IS AN ELLIPSOID, AND ITS BOX IS SIZED BY A DIFFERENT NUMBER
=====================================================================

`createKernelEllipsoid` (`:220-263`) sizes the box with `vx = ceil(radx)` and fills it
with `i²/radx² + j²/rady² + k²/radz² <= 1`. Those are two different decisions, and the
gap between them is the plugin's own FIXME —

    radius 0.5   box 3x3x3, **one** cell set. `rx2 = 1/0.25 = 4`, so `dist = 4(i²+j²+k²)`
                 and only the centre is inside. A 0.5 radius is the **identity**, and so
                 is 0.1, and so is 0.9.
    radius 1.2   box 5x5x5 — 125 cells — with the same **7** set as radius 1. So 1.2 is
                 radius 1's filter that tests 118 cells it can never accept.
    radius 0     `rx2` is set to 0 rather than `1/0` (`:231-235`), so `dist` is 0
                 everywhere in a 1-cell box: also the identity, by a different route.

All three are measured in the reference's `kernel` group rather than reasoned about.

**smFRETanalyzer's call is `(1, 1, n)`**, and at n=30 that is a 3x3x61 box with **65**
cells set: the 61-voxel z line, plus the four in-plane arms at k=0 only, because
`1 - k²/900 < 1` for every other k. The ticket called it *"a z-only mean with x/y radius
1"*; a z-only mean is `(0, 0, 30)`, which is 61 cells, and the two are different filters.
Both are reference rows.

THE EDGE RULE IS NOT A PADDING MODE
===================================

`getNeighborhood` (`:344-367`) appends a voxel only when it is inside the stack and
`setSize(index)` down to how many that was. So ij1 **shrinks the neighbourhood** and
`array_util.get_mean` divides by the smaller count — no padding, no mirroring, no edge
extension. That is the answer to the FIXME's second question, and it is why
`scipy.ndimage.uniform_filter` is not a substitute at any `mode=`: every mode keeps the
divisor and changes the samples, where ij1 keeps the samples and changes the divisor.

VECTORISED OVER THE PIXELS, NEVER OVER THE ACCUMULATION
=======================================================

ij1's loops are `z`, `y`, `x` on the outside and the kernel's `k`, `j`, `i` on the inside
(`:288-311` and `:354-364`). This file keeps **the kernel loop as a loop** — that is the
loop whose order the float accumulators depend on — and vectorises the `y`/`x` pair, which
is the loop over independent pixels. So per voxel the sequence of float operations is
ij1's exactly, which is what `array_util`'s module docstring is about.

`neighborhood` is therefore the vectorised counterpart of `getNeighborhood`: it packs a
whole row band's samples into `(nb, rows, width)` in the kernel's scan order and returns
the per-pixel `size` beside them. **Packing rather than accumulating** because `medianSort`
needs every sample and `getMinimum` needs *the first valid one*, and one gather that serves
all six is one home rather than six.

The band exists for memory alone. `nb x height x width x 4` bytes is 68 MB for the smFRET
kernel on a 512x512 frame and 3.2 TB on the 4302x2862 fixture `z_projector` mentions, so
the rows are processed in bands sized by `BAND_BYTES`. Bands are independent — each pixel's
answer is computed from the *input* stack — so the split cannot move a number, which is the
same argument `Filters3D`'s own z-chunking rests on and the `threads` group measures.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import array_util, image_stack
from pyfiji.ij1.ij import IJ

#: `Filters3D`'s six constants, re-exported the way `StackProcessor.java:13-14` does it —
#: `FILTER_MEAN=Filters3D.MEAN` and so on, so the two files cannot drift.
FILTER_MEAN, FILTER_MEDIAN, FILTER_MIN = 10, 11, 12
FILTER_MAX, FILTER_VAR, FILTER_MAXLOCAL = 13, 14, 15

#: The six arms of `filter3D`'s `switch` (`:293-311`), as the set the absent `default:`
#: makes meaningful: a filter constant outside this set takes every loop and writes
#: nothing. `Filters3D.filter`'s own `if` at `:90` admits a **different** five — these six
#: minus `MAXLOCAL` — which is why `Filters3D.filter(stack, MAXLOCAL, ...)` returns null
#: while `filter3D(out, ..., MAXLOCAL)` computes.
STATISTICS = frozenset({FILTER_MEAN, FILTER_MEDIAN, FILTER_MIN, FILTER_MAX, FILTER_VAR,
                        FILTER_MAXLOCAL})

#: How much of a row band's packed neighbourhood may be resident at once. Not an ij1
#: number: ij1 allocates one `ArrayUtil` per voxel and lets the collector deal with it,
#: which is the shape a Python loop cannot afford. See the module docstring.
BAND_BYTES = 64 << 20


def create_kernel_ellipsoid(radx, rady, radz) -> np.ndarray:
    """createKernelEllipsoid, StackProcessor.java:220-263 — private, and by reflection in
    the reference.

    Returned as a `(2vz+1, 2vy+1, 2vx+1)` array of 0s and 1s, whose C order is ij1's flat
    `int[]` order (`k` outermost, `i` innermost), so `ravel()` is what ij1 returns and
    `sum()` is the `nb` its caller computes at `:278-280`.

    The casts are where ij1 puts them. `radx*radx` is a **float** multiply because `radx`
    is a `float` parameter, and only then does it widen into the `double rx2`; the
    reciprocal and `dist` are double. A transcription that squared in float64 gets a
    different kernel at fractional radii.
    """
    radx, rady, radz = np.float32(radx), np.float32(rady), np.float32(radz)
    vx, vy, vz = (int(math.ceil(float(r))) for r in (radx, rady, radz))  # :221-223

    def inverse_square(r) -> float:
        """`r2 = r*r` in float32, then `1.0/r2` — or **0** when `r` is zero (`:231-245`).

        The zero arm is what makes a radius of 0 the identity rather than a division by
        zero: `dist` then has no contribution from that axis at all, and since the box is
        one cell deep on that axis there is nothing to reject.
        """
        r2 = float(np.float32(r) * np.float32(r))            # :227-229, float32
        return 1.0 / r2 if r2 != 0 else 0.0

    rx2, ry2, rz2 = (inverse_square(r) for r in (radx, rady, radz))
    k = np.arange(-vz, vz + 1, dtype=np.int64).reshape(-1, 1, 1)
    j = np.arange(-vy, vy + 1, dtype=np.int64).reshape(1, -1, 1)
    i = np.arange(-vx, vx + 1, dtype=np.int64).reshape(1, 1, -1)
    dist = (i * i) * rx2 + (j * j) * ry2 + (k * k) * rz2     # :251
    return (dist <= 1.0).astype(np.int32)                    # :252-256


def kernel_offsets(kernel: np.ndarray) -> np.ndarray:
    """The set cells of a kernel as `(dk, dj, di)` triples, **in ij1's scan order**.

    `getNeighborhood` walks `k`, then `j`, then `i` and appends a sample whenever
    `ker[c]>0` (`:354-360`), so this order is the order every accumulator in `array_util`
    sees its samples in. `np.argwhere` on a C-ordered array returns exactly that.
    """
    vz, vy, vx = (n // 2 for n in kernel.shape)
    return np.argwhere(kernel > 0) - np.array([vz, vy, vx])


def neighborhood(volume: np.ndarray, offsets: np.ndarray, z: int,
                 y0: int, y1: int) -> tuple[np.ndarray, np.ndarray]:
    """The vectorised `getNeighborhood`, for rows `[y0, y1)` of slice `z`.

    Returns `(values, size)` where `values` is `(len(offsets), y1-y0, width)` with each
    pixel's in-bounds samples **packed from index 0 in ij1's scan order**, and `size` is
    how many that was — the `ArrayUtil(nbval)` plus `setSize(index)` pair of
    `:345` and `:365`, for a whole row band at once.

    Everything past `size` is left at zero, which is `new float[nbval]`'s state and the
    tail every statistic in `array_util` ignores.
    """
    depth, height, width = volume.shape
    rows = y1 - y0
    values = np.zeros((len(offsets), rows, width), dtype=np.float32)
    size = np.zeros((rows, width), dtype=np.int64)
    grid_y, grid_x = np.mgrid[0:rows, 0:width]
    for dk, dj, di in offsets:
        zz = z + dk
        if not 0 <= zz < depth:                              # :357, `k>=0 && k<sizez`
            continue
        # The rows and columns whose shifted neighbour is inside the plane — `:357`'s
        # `i>=0 && j>=0 && i<sizex && j<sizey`, as two slices rather than four tests.
        ys, ye = max(y0, -dj), min(y1, height - dj)
        xs, xe = max(0, -di), min(width, width - di)
        if ys >= ye or xs >= xe:
            continue
        rs, re = ys - y0, ye - y0
        patch = volume[zz, ys + dj:ye + dj, xs + di:xe + di]
        # `pix.putValue(index, ...)` then `index++` — so the destination depth is the
        # count of samples this pixel has already taken, which differs across the band.
        values[size[rs:re, xs:xe], grid_y[rs:re, xs:xe], grid_x[rs:re, xs:xe]] = patch
        size[rs:re, xs:xe] += 1
    return values, size


class StackProcessor:
    """`new StackProcessor(stack, ip)`, StackProcessor.java:30-38 — **both forms, two methods**.

    `Filters3D` builds one per thread and passes no processor (`Filters3D.java:107`), which
    is ij1's one-argument constructor delegating with `null`. `Thresholder.applyThreshold:241`
    passes one, and `applyTable` is why: `process` reads the caller's processor for its roi
    and its interpolation setting before touching a slice.

    Still two methods of ij1's twelve. `crop`, `scale`, `rotate`, `flip` and `invert` are
    absent rather than stubbed; `process` exists only as much as `apply_table` needs it.
    """

    def __init__(self, stack: image_stack.Stack, ip=None):
        self.stack = stack
        #: `:33`, and it is a `Plane` here — see `apply_table` for the two lines of `process`
        #: that read it and why neither survives ADR 0007's value object.
        self.ip = ip
        self.n_slices = stack.size()                         # :35
        # `:36-37`'s `ip.setProgressBar(null)` under `nSlices>1 && ip!=null` is a named
        # absence: PyFiji's progress bar is `IJ.show_progress` and a `Plane` has none to
        # silence. Its effect in ij1 is that the *processor's* own per-slice progress does
        # not fight the stack's, which is a thing only a bar can do.
        self._volume_cache = None

    @property
    def _volume(self) -> np.ndarray:
        """The input as one 3-D array, once per processor.

        ij1 reads the live stack per voxel through `getVoxel`; nothing writes the input
        during a filter, so one snapshot is the same data. Cached because `Filters3D.filter`
        calls `filter3D` once per chunk — `Prefs.getThreads()` times — and rebuilding it each
        time would copy the whole movie on every chunk.

        **Built on first ask rather than in the constructor**, which is #154's one change to
        this class and is not a performance tidy-up: `Stack.volume()` *copies* a multi-slice
        stack, and `apply_table` has to write through to the image's own planes. A snapshot
        taken before it ran would be a second copy of the pixels it is about to change, paid
        for on a path that never reads it. Nothing writes the stack between construction and
        the first `filter3D`, so the snapshot is the same one either way.
        """
        if self._volume_cache is None:
            self._volume_cache = self.stack.volume()
        return self._volume_cache

    def apply_table(self, table) -> None:
        """applyTable, `:85-88` into `process(APPLY_TABLE)`, `:41-70` — every slice, in place.

            ip2 = stack.getProcessor(1);
            …
            for (int i=1; i<=nSlices; i++) {
                showStatus(s,i,nSlices);
                ip2.setPixels(stack.getPixels(i));
                case APPLY_TABLE: ip2.applyTable(table); break;
                IJ.showProgress((double)i/nSlices);
            }
            IJ.showProgress(1.0);

        **One processor for the whole stack, with the pixel array swapped underneath it.**
        That is what makes the loop cheap in ij1 and it is also what makes `ip2`'s *state*
        — its roi, its palette, its display range — slice 1's for every slice. Nothing here
        depends on that, because the two fields `process` sets on `ip2` before the loop are
        both absent:

        * `ip2.setRoi(this.ip.getRoi())` (`:53`) — PyFiji has no processor-level roi
          (`image_plus.processor`'s own note), and `applyTable` is the one operation that
          would see it. Its caller `Thresholder.applyThreshold` calls `imp.deleteRoi()`
          nine lines earlier (`:152`), so ij1's own roi here is the full plane and the
          absence costs the transcription nothing **on this path**. Named rather than
          waved past: a future caller that thresholds inside a selection would need it.
        * `ip2.setInterpolate(this.ip.getInterpolate())` (`:54`) — `scale` and `rotate`
          read it and neither is here.

        `self.ip` is therefore recorded and not read, which is the honest shape: the
        argument exists in ij1's signature and decides nothing PyFiji can currently see.

        **8-bit only, and the other three processors are a different table.**
        `ByteProcessor.applyTable` indexes 256 entries by `pixels[i]&0xff`;
        `ShortProcessor`'s takes 65536 and `ColorProcessor`'s applies one table to three
        channels. `Thresholder` reaches this method only on its GRAY8 arm, so the rest
        refuse by name.
        """
        from pyfiji.ij1.image_plus import COLOR_256, GRAY8
        from pyfiji.ij1.shortfall import NotTranscribed
        from pyfiji.ij1 import byte_processor

        if self.stack.image_type not in (GRAY8, COLOR_256):
            raise NotTranscribed(
                f"StackProcessor.applyTable over a {self.stack.bit_depth}-bit stack — "
                f"ij1 dispatches to the slice processor's own applyTable, and "
                f"ShortProcessor's (65536 entries) and ColorProcessor's (one table over "
                f"three channels) are different methods from ByteProcessor's :504-512. "
                f"Thresholder reaches this only on its GRAY8 arm.")
        for i in range(1, self.n_slices + 1):                # :55
            IJ.show_status(f"Apply: {i}/{self.n_slices}")     # :56, showStatus(:208-210)
            # `ip2.setPixels(stack.getPixels(i))` then the table. `get_pixels` hands back
            # the slice's own array — a view into the image's plane source when the stack
            # came through `image_stack.stack_of` — so the write lands in the image exactly
            # as ij1's does through the shared `byte[]`.
            pixels = self.stack.get_pixels(i)                # :57
            pixels[...] = byte_processor.apply_table(pixels, table)      # :63
            IJ.show_progress(i / self.n_slices)              # :66
        IJ.show_progress(1.0)                                # :68

    def filter3D(self, out: image_stack.Stack, radx, rady, radz,
                 zmin: int, zmax: int, which: int) -> None:
        """filter3D, StackProcessor.java:276-315 — one chunk of slices, in place into `out`.

        Reads only from `self.stack` and writes only to `out`, which is what makes
        `Filters3D`'s z-chunking safe at any thread count: the chunks partition `zmax`'s
        range and no chunk can see another's output. The `threads` group measures that
        rather than assuming it.

        The two clips at `:281-284` are asymmetric and both are reference rows: `zmin<0`
        becomes 0 and `zmax>size` becomes `size`, so a chunk beyond the stack is empty and
        a chunk before it is not shifted. `Filters3D` only ever passes `zmin>=0`, and the
        `chunk` group drives the arm it cannot reach.

        **`showProgress` runs only in the chunk that starts at 0** (`:289`), and against
        that chunk's own `zmax` rather than the stack's. So a 24-thread filter of a
        240-slice stack reports 100% after ten slices. Reproduced, because a progress bar
        that finishes early is what a user sees.
        """
        kernel = create_kernel_ellipsoid(radx, rady, radz)    # :277
        offsets = kernel_offsets(kernel)                      # `nb` is len(offsets)
        zmin = max(zmin, 0)                                   # :281-282
        zmax = min(zmax, self.stack.size())                   # :283-284
        volume = self._volume
        width, height = self.stack.width, self.stack.height   # :285-286
        band = max(1, BAND_BYTES // max(1, len(offsets) * width * 4))

        for z in range(zmin, zmax):                           # :288
            if zmin == 0:                                     # :289
                IJ.show_progress_index(z + 1, zmax)
            if which not in STATISTICS:
                # **ij1's `switch` has no `default:`**, so an unrecognised filter takes
                # every loop and writes nothing: the output slice keeps whatever
                # `ImageStack.create` put in it. The silence is the transcription. It is
                # unreachable from `Filters3D.filter`, whose own `if` at `:90` admits
                # five of the six constants, but `filter3D` is public.
                continue
            for y0 in range(0, height, band):
                y1 = min(y0 + band, height)
                values, size = neighborhood(volume, offsets, z, y0, y1)
                answer = statistic(which, values, size, volume[z, y0:y1])
                # `out.setVoxel(x, y, z, value)` per voxel (`:295-309`), through the one
                # coercion `set_voxel` uses.
                out.set_rows(z, y0, y1, answer)


def statistic(which: int, values, size, plane) -> np.ndarray:
    """The `switch` at StackProcessor.java:293-311, one arm per filter.

    `plane` is the chunk's own slice of the **input**, which only `MAXLOCAL` reads:
    `value = stack.getVoxel(x, y, z)` at `:305`, before the predicate and again as the
    thing written.
    """
    if which == FILTER_MEAN:                              # :294-295
        return array_util.get_mean(values, size)
    if which == FILTER_MEDIAN:                            # :296-297
        return array_util.median_sort(values, size)
    if which == FILTER_MIN:                               # :298-299
        return array_util.get_minimum(values, size)
    if which == FILTER_MAX:                               # :300-301
        return array_util.get_maximum(values, size)
    if which == FILTER_VAR:                               # :302-303
        return array_util.get_variance(values, size)
    # :304-310. `value = stack.getVoxel(x, y, z)` is read **before** the predicate
    # and written again as the answer, so a local maximum keeps its own value rather
    # than the neighbourhood's.
    centre = np.asarray(plane, dtype=np.float64)          # :305
    keep = array_util.is_maximum(values, size, centre)    # :306
    return np.where(keep, centre, 0.0)                    # :307-309
