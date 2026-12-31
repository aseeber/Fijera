"""TRANSCRIPTION — ij/process/FHT.java, whole.

The Fast Hartley Transform, and the engine
[#324](https://github.com/aseeber/PyFiji/issues/324) named as what
`Process ▸ FFT ▸ FFT` waits on. It arrives here because
[#352](https://github.com/aseeber/PyFiji/issues/352)'s two rows cannot be answered without
it: `FD Math...` is `ij.plugin.FFTMath`, whose whole body is two forward transforms, a
frequency-domain product and either an inverse transform or a power spectrum, and
`Custom Filter...` is `ij.plugin.filter.FFTCustomFilter`, which transforms, multiplies by a
filter image and transforms back. Findings: `docs/wayfinder/fft-invariant-rows.md`.

A CLASS THAT IS A PROCESSOR, IN A PORT THAT HAS NO PROCESSOR CLASS
==================================================================

`FHT extends FloatProcessor` (`:15`), so in ij1 an `FHT` *is* an image: it is handed to
`new ImagePlus(title, fht)`, stored as an `ImagePlus` property, cropped, and read back as a
`float[]`. PyFiji has no `FloatProcessor` class at all — ADR 0007 made a processor a frozen
`image_processor.Plane` and put the behaviour in free functions (`ij1/float_processor.py` is
a module of them and not a type). So this class **holds** a `Plane` where ij1 **is** one,
and `fht.plane` is what a caller hands to `ImagePlus`.

The one place that costs something is stated rather than hidden. ij1's
`FloatProcessor(w,h,pixels,cm)` constructor ends in `findMinAndMax()`, so an `FHT` carries a
range that goes **stale** the moment `transform()` rewrites its pixels in place, and stays
stale until somebody calls `resetMinAndMax()`. A `Plane` with `dmin`/`dmax` unset rescans on
every read (`Plane.range`), so PyFiji's answer is the *fresh* one. No measured click can see
the difference: both callers of a transform in this port —
`fft_math.FFTMath.do_math:142` and `fft_custom_filter.FFTCustomFilter.do_inverse_transform`
— call `resetMinAndMax` before anything reads the range, which is ij1's own admission that
the stale value is not to be trusted either.

THE PIXELS ARE A FLAT VIEW AND THAT IS NOT A CONVENIENCE
========================================================

Every index in this file is `row*maxN + col` over a `float[]`, and `rc2DFHT` transposes the
array in place between its two passes. A `Plane`'s pixels are 2-D and C-contiguous, so
`pixels.ravel()` **is** ij1's array: same order, same aliasing, writes through. Nothing here
copies the plane to work on it, which is why `transform()` mutates and returns nothing,
exactly as ij1's does.

ONE ALGORITHM, TWO SPELLINGS, AND THE TEST HOLDS THEM TOGETHER
==============================================================

`dfht3` is a decimation-in-time butterfly network. ij1 writes it as three nested scalar
loops over `gpNum`, `bfNum` and — through `rc2DFHT` — over every row of the image, which is
`maxN * maxN * log2(maxN)` Python iterations if transcribed literally: about 4.6 million for
a 512×512 transform, which is minutes rather than milliseconds.

So the shipped form is **batched**: the butterflies of one stage are disjoint across groups
*and* across rows (each group owns `2*gpSize` consecutive samples and each row its own
`maxN`), so one `reshape` turns `gpNum` and the row index into array axes and only `bfNum`
stays a loop. That leaves about `maxN` vector operations per two-dimensional pass instead of
`maxN²·log2 maxN` scalar ones.

**A vectorisation is a second algorithm until something proves it is not**, which is
`binary_processor`'s ruling and the reason `tests/test_fft_invariant_rows.py` §2 carries
`_dfht3_scalar` — `:278-350` written out as the three loops, sharing no expression with the
code below, and compared element for element. The same file's §3 compares the whole
two-dimensional transform against **numpy's FFT** through the Hartley identity
`H = Re(F) - Im(F)`, which is an oracle that does not depend on this reading of the Java at
all.

WHAT THIS TRANSCRIPTION CANNOT CHECK, NAMED RATHER THAN GLOSSED
===============================================================

`makeSinCosTables` accumulates `theta += dTheta` in `double` and narrows each `Math.cos` and
`Math.sin` to `float` (`:217-220`). Python's `math.cos` and Java's `Math.cos` are both
required to be within one ulp of the true result and are **not required to agree**, so a
table entry can differ in the last double bit before the narrowing. After the cast to
`float` that difference disappears for every angle tested here, and §2 of
`tests/test_fft_invariant_rows.py` says so over all four table sizes it builds — but "tested
here" is the honest scope: no purpose-built reference ran ij1's own `makeSinCosTables`, because this
session was denied out-of-tree execution and `jjs -cp ij-1.54p.jar` is where that reading
lives. `docs/wayfinder/fft-invariant-rows.md` §7 spells the command.

`Float.MIN_VALUE` IS THE SMALLEST *POSITIVE* FLOAT, AND A WHOLE ROW TURNS ON IT
==============================================================================

`getPowerSpectrum` seeds its search with `float max = Float.MIN_VALUE` (`:407`), which is
1.4E-45 and not the most negative float. On a spectrum that is everywhere zero — which is
what `FD Math...`' measured click produces, because the image its dialog defaults to is a
blank 16×16 — `min` becomes 0 and `max` stays 1.4E-45, so `Math.log(max)` is -103.28,
`Math.log(min)` is -Infinity, `max-min` is +Infinity, the `max-min>50` guard fires, and
every pixel ends up at `(byte)(0f+1f)` — **1, not 0**. That is the difference between
`img.px=8a0d2bb0` and a digest of 1024 zero bytes, and it is the whole of what
`FD Math...`' cell grades. `docs/wayfinder/fft-invariant-rows.md` §4.
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1 import float_processor, image_processor, image_stack
from pyfiji.ij1.image_plus import GRAY8, GRAY32

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: `NO_WINDOW`, `HAMMING`, `HANN`, `FLATTOP` — `:76`, the `fourier1D` window types.
#: Declared `public static int` and not `final`, so ij1 lets a caller reassign them; nothing
#: in the pinned tree does.
NO_WINDOW = 0
HAMMING = 1
HANN = 2
FLATTOP = 3


def is_power_of_2(n: int) -> bool:
    """`isPowerOf2`, :651-655 — **and it answers `True` for 1 and for 2**.

        int i=2;
        while(i<n) i *= 2;
        return i==n;

    The loop starts at 2 and never runs for `n<=2`, so `n==2` is true by the comparison and
    `n==1` is false. Both `0` and any negative answer false the same way. ij1 uses it in two
    places that matter to this port: `FFTMath.showDialog:36` marks every open image that is
    not square-and-power-of-two as unchoosable, and `transform1D` guards an array length.
    """
    i = 2
    while i < n:
        i *= 2
    return i == n


def _log2(x: int) -> int:
    """`log2`, :367-372 — the index of the highest set bit, counted **down from 31**.

        int count = 31;
        while (!btst(x, count)) count--;
        return count;

    There is no guard: `log2(0)` walks `count` to -1 and then shifts by a negative amount,
    which in Java masks the shift distance to five bits and tests bit 31 forever. Nothing
    calls it with zero — `initializeTables` is the only path and `transform` has already
    required a power-of-two width.
    """
    count = 31
    while not (x & (1 << count)):
        count -= 1
    return count


def _bit_rev_x(x: int, bitlen: int) -> int:
    """`bitRevX`, :386-392 — **and its last iteration is unreachable, deliberately so**.

        for (int i=0; i<=bitlen; i++)
            if ((x & (1<<i)) !=0)
                temp |= (1<<(bitlen-i-1));

    The bound is `<=`, so `i` reaches `bitlen` and the shift distance becomes `-1`. Java
    masks a shift by 31, so `1<<-1` is `Integer.MIN_VALUE` and a set bit `bitlen` would
    write the sign bit into a table of array indices. It never happens: `makeBitReverseTable`
    calls this for `i` in `0..maxN-1` with `bitlen = log2(maxN)`, so bit `bitlen` of the
    argument is always clear. Transcribed with the same bound rather than with `range(bitlen)`
    so the two spellings cannot drift, and Python's shift raises rather than wrapping if it
    ever did fire.
    """
    temp = 0
    for i in range(bitlen + 1):
        if x & (1 << i):
            temp |= 1 << (bitlen - i - 1)
    return temp


def _sqr(x):
    """`sqr`, :533-535 — `float*float`, so the square rounds to float before it is added."""
    return x * x


class FHT:
    """`ij.process.FHT`, FHT.java:15-662.

    Holds the `image_processor.Plane` that ij1's `FloatProcessor` superclass *is*; see the
    header for what that costs. Every public name below is one of ij1's, spelled in this
    port's case convention.
    """

    def __init__(self, plane, is_frequency_domain: bool = False):
        """`FHT(ImageProcessor)` and `FHT(ImageProcessor, boolean)`, :42-51.

            super(ip.getWidth(), ip.getHeight(),
                  (float[])((ip instanceof FloatProcessor)
                      ? ip.duplicate().getPixels()
                      : ip.convertToFloat().getPixels()),
                  null);
            this.isFrequencyDomain = isFrequencyDomain;
            maxN = getWidth();
            resetRoi();

        **Both arms copy**, which is easy to miss because only one says `duplicate`:
        `convertToFloat` allocates a new `float[]` for a byte, short or RGB processor, so an
        `FHT` never shares pixels with the processor it was built from. `transform()` then
        mutates in place and the caller's image is untouched — which is what lets
        `FFTMath.doMath` transform `imp1`'s processor without changing the window.

        The colour model is passed as `null`, so the plane carries no palette. `resetRoi` has
        nothing to reset (ADR 0007), the same collapse `fft.swap_quadrants` documents.

        `FHT()` — ij1's third constructor, `:53-55`, a dummy 8×8 — is absent: its only caller
        in the pinned tree is `FFT.swapQuadrants(ImageStack)`'s dead first line, which
        `fft.swap_quadrants_stack` already omits with a citation.
        """
        if plane.image_type == GRAY32:                          # :47, `instanceof`
            pixels = plane.pixels.astype(np.float32).copy()     # `duplicate().getPixels()`
        else:
            pixels = image_processor.convert_to_float(plane).pixels.copy()
        #: The plane this FHT is. `palette=None` is ij1's `null` colour model; `dmin`/`dmax`
        #: unset is the header's one named divergence.
        self.plane = image_processor.Plane(np.ascontiguousarray(pixels), GRAY32)
        #: `:16`. Written by `transform`, read by the three spectrum methods.
        self.is_frequency_domain = is_frequency_domain           # :48
        #: `:17`. Seeded from the width and re-read by `transform`, which is why an FHT built
        #: from a non-square processor still has a `maxN` — it just never transforms.
        self.max_n = self.plane.width                            # :49
        #: `:18-21`, the tables. `None` until `initialize_tables`, which is what every entry
        #: point tests rather than a flag.
        self.C = None
        self.S = None
        self.bitrev = None
        self.temp_arr = None
        #: `:22`. `setShowProgress` writes it and `progress()` reads it; PyFiji's progress
        #: bar is `ij1/progress_bar.py` and `IJ.show_progress` is what ij1 calls, so this is
        #: kept as the flag it is and `progress` below is where it lands.
        self.show_progress = False
        #: `:26-38` — the six public fields `ij.plugin.FFT` and `FFTCustomFilter` write on an
        #: FHT and read back off the `"FHT"` property of an image.
        self.quadrant_swap_needed = False
        self.rgb = None
        self.original_width = 0
        self.original_height = 0
        self.original_bit_depth = 0
        self.original_color_model = None
        self.power_spectrum_mean = 0.0

    # -- the FloatProcessor surface callers use ----------------------------

    @property
    def width(self) -> int:
        return self.plane.width

    @property
    def height(self) -> int:
        return self.plane.height

    @property
    def pixels(self) -> np.ndarray:
        """`getPixels()` — the flat `float[]`, as a **view**.

        `ravel` on a C-contiguous 2-D array returns a view, so `fht.pixels[i] = v` writes the
        plane. `FFTCustomFilter.customFilter` depends on exactly that: it takes the array and
        multiplies it in place.
        """
        return self.plane.pixels.ravel()

    def duplicate(self):
        """`FloatProcessor.duplicate()`, which `FFTMath.doMath:114` calls through `FHT`.

        Returns a `Plane`, not an `FHT`, because that is what ij1's returns — an
        `ImageProcessor`. `new FHT(h1.duplicate())` is then a second copy, and the two-copy
        shape is ij1's, not an artefact here.
        """
        return self.plane.like(self.plane.pixels.copy())

    def reset_min_and_max(self) -> None:
        """`FloatProcessor.resetMinAndMax()`, called by both of this port's FHT callers.

        A `Plane` whose `dmin`/`dmax` are `None` rescans on every read, so clearing them is
        the whole of what `fixedScale=false; findMinAndMax()` does here.
        """
        self.plane = image_processor.Plane(self.plane.pixels, GRAY32)

    def power_of_2_size(self) -> bool:
        """`powerOf2Size`, :58-61 — width a power of two **and** square.

            int i=2;
            while(i<width) i *= 2;
            return i==width && width==height;

        Not `isPowerOf2(width) && width==height`, though it computes the same answer: ij1
        wrote the loop out a second time. Spelled here as the shared helper because the two
        cannot disagree, and `tests/test_fft_invariant_rows.py` §2 asserts they do not over
        every width up to 1024.
        """
        return is_power_of_2(self.width) and self.width == self.height

    # -- the transforms -----------------------------------------------------

    def transform(self) -> None:
        """`transform()`, :66-68 — forward, in place."""
        self._transform(False)

    def inverse_transform(self) -> None:
        """`inverseTransform()`, :72-74 — inverse, in place."""
        self._transform(True)

    def _transform(self, inverse: bool) -> None:
        """`transform(boolean)`, :191-201.

            if (!powerOf2Size())
                throw new IllegalArgumentException("Image not power of 2 size or not square: "...);
            setShowProgress(true);
            maxN = width;
            if (S==null) initializeTables(maxN);
            float[] fht = (float[])getPixels();
            rc2DFHT(fht, inverse, maxN);
            isFrequencyDomain = !inverse;

        **`setShowProgress(true)` is ij1's, and it is the reason a transform draws the
        progress bar whatever the caller asked for** — `FFT.doForwardTransform` never sets the
        flag and still gets one. Transcribed, because `progress()` below is the only reader
        and it is the row's status line.

        The guard is an `IllegalArgumentException`, which this port raises as `ValueError` —
        `image_statistics.get_statistics`' mapping, for the same reason: both are the
        caller-passed-nonsense exception of their language.
        """
        if not self.power_of_2_size():                          # :192-193
            raise ValueError("Image not power of 2 size or not square: "
                             f"{self.width}x{self.height}")
        self.set_show_progress(True)                            # :194
        self.max_n = self.width                                 # :195
        if self.S is None:                                      # :196-197
            self.initialize_tables(self.max_n)
        self.rc_2d_fht(self.pixels, inverse, self.max_n)        # :198-199
        self.is_frequency_domain = not inverse                  # :200

    def transform_1d(self, x: np.ndarray) -> None:
        """`transform1D(float[])`, :170-178 — one array, forward, in place.

        The table guard is `S==null || n!=maxN`, so an FHT whose tables were built for a
        different length rebuilds them and **leaves `maxN` pointing at the new one** through
        `initializeTables`. That is why `fourier1D` can be called on an object whose image is
        a different size, and why the docstring at `:161-168` insists the amplitudes come back
        multiplied by the array length.
        """
        n = int(x.size)
        if self.S is None or n != self.max_n:                   # :172-176
            if not is_power_of_2(n):
                raise ValueError("Not power of 2 length: " + str(n))
            self.initialize_tables(n)
        self.dfht3(x, 0, False, n)                              # :177

    def inverse_transform_1d(self, fht: np.ndarray) -> None:
        """`inverseTransform1D(float[])`, :181-189 — the same, inverse."""
        n = int(fht.size)
        if self.S is None or n != self.max_n:                   # :183-187
            if not is_power_of_2(n):
                raise ValueError("Not power of 2 length: " + str(n))
            self.initialize_tables(n)
        self.dfht3(fht, 0, True, n)                             # :188

    def fourier_1d(self, data, window_type: int) -> np.ndarray:
        """`fourier1D(float[], int)`, :125-157 — RMS Fourier amplitudes of one array.

        Pads to the next power of two **at or above** `n` (`size` starts at 2 and doubles
        `while (size<n)`, so a length that is already a power of two is not doubled), applies
        one of three windows, normalises by the window's sum — or by `n` when there is no
        window — transforms, and folds each pair `(x[k], x[size-k])` into a magnitude.

        `result[0] = sqrt(y[0]*y[0])`, which is `|y[0]|` written the long way: ij1 takes the
        DC term through the same square-root so that a negative mean comes back positive.

        **It has exactly one caller in the pinned tree and it is not a menu row.**
        `ij/macro/Functions.java:6226` is `new FHT().fourier1D(data, windowType)` — the macro
        language's `Array.fourier` — so the only way to reach it in ij1 is through
        `ij.macro.Interpreter`, which is one of the mechanism queue's own entries. Transcribed
        as public API rather than as a row's dependency.
        """
        data = np.asarray(data, dtype=np.float32)
        n = int(data.size)
        size = 2                                                # :127-128
        while size < n:
            size *= 2
        y = np.zeros(size, dtype=np.float32)                    # :129-130
        y[:n] = data
        if window_type != NO_WINDOW:                            # :132-146
            total = 0.0
            for x in range(n):
                z = (x + 0.5) * (2 * math.pi / n)
                if window_type == HAMMING:
                    w = 0.54 - 0.46 * math.cos(z)
                elif window_type == HANN:
                    w = 1.0 - math.cos(z)
                elif window_type == FLATTOP:
                    w = (1.0 - 1.90796 * math.cos(z) + 1.07349 * math.cos(2 * z)
                         - 0.18199 * math.cos(3 * z))
                else:
                    raise ValueError("Invalid Fourier Window Type")
                # `y[x] *= w` is float *= double, which in Java is a compound assignment:
                # the product is computed in double and narrowed back to float.
                y[x] = float_processor.java_float(np.float64(y[x]) * w)
                total += w
        else:
            total = float(n)                                    # :148
        for x in range(n):                                      # :149-150
            y[x] = float_processor.java_float(np.float64(y[x]) * (1.0 / total))
        self.transform_1d(y)                                    # :151
        result = np.empty(size // 2, dtype=np.float32)           # :152
        # `(float)Math.sqrt(y[0]*y[0])` — the square is a **float** multiply and only the
        # square root widens, so the product rounds to float before `Math.sqrt` sees it.
        result[0] = float_processor.java_float(math.sqrt(float(y[0] * y[0])))    # :153
        for x in range(1, size // 2):                           # :154-155
            s = y[x] * y[x] + y[size - x] * y[size - x]
            result[x] = float_processor.java_float(math.sqrt(float(s)))
        return result

    # -- the tables ---------------------------------------------------------

    def initialize_tables(self, max_n: int) -> None:
        """`initializeTables`, :203-209 — and the 2^30 guard.

        `tempArr` is `BitRevRArr`'s scratch array; the batched `_dfht3_rows` below has no use
        for it (numpy's fancy indexing allocates its own) and it is kept anyway, because
        ij1 sizes it here and a reader comparing the two files would otherwise ask where it
        went.
        """
        if max_n > 0x40000000:                                  # :204-205
            raise ValueError("Too large for FHT:  " + str(max_n) + " >2^30")
        self.make_sin_cos_tables(max_n)                         # :206
        self.make_bit_reverse_table(max_n)                      # :207
        self.temp_arr = np.zeros(max_n, dtype=np.float32)       # :208
        self.max_n = max_n

    def make_sin_cos_tables(self, max_n: int) -> None:
        """`makeSinCosTables`, :211-222 — a quarter turn, accumulated.

            double theta = 0.0;
            double dTheta = 2.0 * Math.PI/maxN;
            for (int i=0; i<n; i++) { C[i]=(float)Math.cos(theta); S[i]=(float)Math.sin(theta);
                                      theta += dTheta; }

        **Accumulated and not multiplied**, which is a real difference: `i*dTheta` and a
        running sum disagree in the last double bits for large `i`, and this transcription
        keeps the sum. The `(float)` narrowing then throws most of that away, which is why the
        header calls the `Math.cos` agreement a tested fact rather than a guaranteed one.

        The tables are a quarter of `maxN` long because `dfht3` only ever indexes them with
        `bfNum*numGps`, which is bounded by `maxN/4`.
        """
        n = max_n // 4                                          # :212
        self.C = np.empty(n, dtype=np.float32)                  # :213
        self.S = np.empty(n, dtype=np.float32)                  # :214
        theta = 0.0                                             # :215
        d_theta = 2.0 * math.pi / max_n                         # :216
        for i in range(n):                                      # :217-221
            self.C[i] = float_processor.java_float(math.cos(theta))
            self.S[i] = float_processor.java_float(math.sin(theta))
            theta += d_theta

    def make_bit_reverse_table(self, max_n: int) -> None:
        """`makeBitReverseTable`, :224-229."""
        n_log2 = _log2(max_n)                                   # :226
        self.bitrev = np.array([_bit_rev_x(i, n_log2) for i in range(max_n)],  # :227-228
                               dtype=np.intp)

    # -- the two-dimensional transform --------------------------------------

    def rc_2d_fht(self, x: np.ndarray, inverse: bool, max_n: int) -> None:
        """`rc2DFHT`, :232-263 — rows, transpose, rows, transpose, then the correction.

        The first four steps give the **separable** transform, which is the 1-D Hartley
        transform applied down the rows and then down the columns. That is not the
        two-dimensional Hartley transform, and `:247-261` is the difference: Bracewell's
        correction, which folds each `(row, col)` against its three mirror partners.

            A = x[row][col];  B = x[mRow][col];  C = x[row][mCol];  D = x[mRow][mCol];
            E = ((A + D) - (B + C)) / 2;
            x[row][col] = A - E;   x[mRow][col] = B + E;
            x[row][mCol] = C + E;  x[mRow][mCol] = D - E;

        **The correction's quadruples partition the image**, which is what makes it safe to
        compute every `A,B,C,D` before writing any of them: the loop runs `row` and `col` over
        `0..maxN/2` inclusive, and each unordered quadruple `{(r,c),(N-r,c),(r,N-c),(N-r,N-c)}`
        is reached exactly once. The degenerate rows — `row` or `col` equal to 0 or `maxN/2`,
        where a partner is the cell itself — are not special-cased in ij1 and need none: `E`
        comes out 0 there and all four writes store what they read.

        `progress` is called at five points and `IJ.showProgress` is what it reaches.
        """
        if self.S is None:                                      # :233
            self.initialize_tables(max_n)
        grid = x.reshape(max_n, max_n)
        self._dfht3_rows(grid, inverse, max_n)                  # :234-235
        self.progress(0.4)                                      # :236
        self._transpose_r(grid, max_n)                          # :237
        self.progress(0.5)                                      # :238
        self._dfht3_rows(grid, inverse, max_n)                  # :239-240
        self.progress(0.7)                                      # :241
        self._transpose_r(grid, max_n)                          # :242
        self.progress(0.8)                                      # :243

        half = max_n // 2
        rows = np.arange(half + 1)                              # :247
        cols = np.arange(half + 1)                              # :248
        m_rows = (max_n - rows) % max_n                         # :249
        m_cols = (max_n - cols) % max_n                         # :250
        r_ix, c_ix = np.meshgrid(rows, cols, indexing="ij")
        mr_ix, mc_ix = np.meshgrid(m_rows, m_cols, indexing="ij")
        a = grid[r_ix, c_ix]                                    # :251
        b = grid[mr_ix, c_ix]                                   # :252
        c = grid[r_ix, mc_ix]                                   # :253
        d = grid[mr_ix, mc_ix]                                  # :254
        e = ((a + d) - (b + c)) / np.float32(2)                 # :255
        grid[r_ix, c_ix] = a - e                                # :256
        grid[mr_ix, c_ix] = b + e                               # :257
        grid[r_ix, mc_ix] = c + e                               # :258
        grid[mr_ix, mc_ix] = d - e                              # :259
        self.progress(0.95)                                     # :262

    def progress(self, percent: float) -> None:
        """`progress`, :265-268 — `IJ.showProgress` behind the flag `_transform` sets."""
        if self.show_progress:                                  # :266
            from pyfiji.ij1.ij import IJ
            IJ.show_progress(percent)                           # :267

    def set_show_progress(self, show_progress: bool) -> None:
        """`setShowProgress`, :632-634."""
        self.show_progress = show_progress

    @staticmethod
    def _transpose_r(grid: np.ndarray, max_n: int) -> None:
        """`transposeR`, :352-365 — a square transpose, in place.

        ij1 swaps the upper triangle with the lower one element by element and skips the
        diagonal. `grid[:] = grid.T.copy()` is the same permutation; the `copy` is what makes
        it one, because assigning a transposed *view* into its own base would read cells the
        same statement had already written.
        """
        grid[:] = grid.T.copy()

    def dfht3(self, x: np.ndarray, base: int, inverse: bool, max_n: int) -> None:
        """`dfht3(float[], int, boolean, int)`, :278-350 — one row of `x`, in place.

        ij1's own entry point, kept at ij1's signature because `transform1D` and
        `inverseTransform1D` are public and call it with `base=0`. The body is
        `_dfht3_rows` over a single row: a 1-D contiguous slice reshapes to `(1, maxN)`
        without copying, so the batched form writes through to `x`.
        """
        if self.S is None:                                      # :284
            self.initialize_tables(max_n)
        self._dfht3_rows(x[base:base + max_n].reshape(1, max_n), inverse, max_n)

    def _dfht3_rows(self, rows: np.ndarray, inverse: bool, max_n: int) -> None:
        """`dfht3`'s body over every row of a 2-D array at once. See the header.

        Not ij1's shape and deliberately so; the loop structure it replaces is
        `tests/test_fft_invariant_rows.py` §2's `_dfht3_scalar`, which is the transcription
        this one is graded against.

        The stages, in ij1's own terms:

        * `:286` bit-reverse the input — `x[i] = old[bitrev[i]]`, a gather.
        * `:287-302` first and second stages together, as one radix-4 butterfly per group of
          four samples. `Ad1..Ad4` are `0,1,2,3` inside the group.
        * `:304-344` third stage onward. Each group owns `2*gpSize` samples; the first
          butterfly of a group needs no multiply and the rest pair `bfNum` with
          `gpSize-bfNum`, reading the sine and cosine tables at `bfNum*numGps`.
        * `:346-349` the inverse scaling, one division by `maxN`.
        """
        if (
            _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and rows.dtype == np.float32
            and rows.flags.c_contiguous
            and rows.ndim == 2
            and max_n >= 4
            # Use one butterfly implementation when distinct NaNs can meet.
            and not np.isnan(rows).any()
            and not np.isnan(self.C).any()
            and not np.isnan(self.S).any()
        ):
            _fijera_accel.fht_dfht3_rows(
                rows,
                np.ascontiguousarray(self.bitrev),
                np.ascontiguousarray(self.C, dtype=np.float32),
                np.ascontiguousarray(self.S, dtype=np.float32),
                bool(inverse),
            )
            return
        n_log2 = _log2(max_n)                                   # :285
        n_rows = rows.shape[0]
        tile_rows = 32 if n_rows > 32 else n_rows
        for r0 in range(0, n_rows, tile_rows):
            sub = rows[r0 : r0 + tile_rows]
            sub[:] = sub[:, self.bitrev]                        # :286, BitRevRArr :379-384

            num_gps = max_n // 4                                # :288
            quad = sub.reshape(-1, num_gps, 4)                  # gpSize = 2, :287
            a1 = quad[:, :, 0].copy()                           # :290, x[Ad1]
            a2 = quad[:, :, 1].copy()                           # :291, x[Ad2]
            a3 = quad[:, :, 2].copy()                           # :292, x[Ad3]
            a4 = quad[:, :, 3].copy()                           # :293, x[Ad4]
            rt1 = a1 + a2                                       # :294
            rt2 = a1 - a2                                       # :295
            rt3 = a3 + a4                                       # :296
            rt4 = a3 - a4                                       # :297
            quad[:, :, 0] = rt1 + rt3                           # :298
            quad[:, :, 1] = rt2 + rt4                           # :299
            quad[:, :, 2] = rt1 - rt3                           # :300
            quad[:, :, 3] = rt2 - rt4                           # :301

            if n_log2 > 2:                                      # :304
                gp_size = 4                                     # :306
                num_bfs = 2                                     # :307
                num_gps = num_gps // 2                          # :308
                for _stage in range(2, n_log2):                 # :309
                    blk = sub.reshape(-1, num_gps, 2 * gp_size) # :311, Ad0 = gpNum*gpSize*2
                    half = gp_size // 2
                    # :312-321, the first butterfly of every group: Ad1=0, Ad2=gpSize,
                    # Ad3=gpSize/2, Ad4=Ad3+gpSize, and no table read.
                    t = blk[:, :, 0].copy()                     # :316
                    blk[:, :, 0] = t + blk[:, :, gp_size]       # :317
                    blk[:, :, gp_size] = t - blk[:, :, gp_size] # :318
                    t = blk[:, :, half].copy()                  # :319
                    blk[:, :, half] = t + blk[:, :, half + gp_size]        # :320
                    blk[:, :, half + gp_size] = t - blk[:, :, half + gp_size]  # :321
                    if num_bfs > 1:                             # :322 (vectorized over bf_num)
                        cs_slice = slice(num_gps, num_bfs * num_gps, num_gps)
                        cc = self.C[cs_slice]                   # :329
                        ss = self.S[cs_slice]
                        x2 = blk[:, :, gp_size + 1 : gp_size + num_bfs]
                        x4 = blk[:, :, 2 * gp_size - 1 : 2 * gp_size - num_bfs : -1]
                        rt1_b = x2 * cc + x4 * ss               # :330
                        rt2_b = x4 * cc - x2 * ss               # :331
                        x1 = blk[:, :, 1:num_bfs].copy()
                        x3 = blk[:, :, gp_size - 1 : gp_size - num_bfs : -1].copy()
                        blk[:, :, gp_size + 1 : gp_size + num_bfs] = x1 - rt1_b   # :333
                        blk[:, :, 1:num_bfs] = x1 + rt1_b                         # :334
                        blk[:, :, 2 * gp_size - 1 : 2 * gp_size - num_bfs : -1] = x3 + rt2_b  # :335
                        blk[:, :, gp_size - 1 : gp_size - num_bfs : -1] = x3 - rt2_b          # :336
                    gp_size *= 2                                # :340
                    num_bfs *= 2                                # :341
                    num_gps = num_gps // 2                      # :342

        if inverse:                                             # :346-349
            rows /= np.float32(max_n)

    # -- the spectra --------------------------------------------------------

    def get_power_spectrum(self):
        """`getPowerSpectrum`, :401-446 — the 8-bit log-scaled spectrum, 1..254.

        Four steps and the third is the one that matters:

        1. `fht2ps` fills a float spectrum, `(H(u,v)² + H(-u,-v)²)/2`.
        2. a min/max scan seeded with `Float.MAX_VALUE` and **`Float.MIN_VALUE`** — the
           smallest *positive* float, 1.4E-45, not the most negative one.
        3. `max=log(max)`, `min=log(min)`, then `if (Float.isNaN(min) || max-min>50)
           min = max-50`, then `scale = 253.999/(max-min)`.
        4. `r = (log(r)-min)*scale`, `if (Float.isNaN(r) || r<0) r = 0`, and
           `ps[i] = (byte)(r+1f)` — so the floor of the output is **1** and not 0.

        On an all-zero spectrum every one of those degeneracies fires at once: `min` is 0 and
        `max` is 1.4E-45, so `log(min)` is -Infinity and `max-min` is +Infinity, the `>50`
        guard replaces `min`, `scale` becomes exactly `253.999/50`, and every pixel's
        `log(0)-min` is -Infinity, which is not NaN but is `<0`. The answer is a uniform 1.
        `FD Math...`' measured cell is that image and nothing else; see the header.

        `(byte)(r+1f)` is a Java float-to-byte narrowing: truncate toward zero to an `int`,
        then keep the low eight bits. `float_processor.java_int` is the first half and the
        mask is the second.
        """
        if not self.is_frequency_domain:                        # :402-403
            raise ValueError("Frequency domain image required")
        max_n = self.max_n
        fht = self.pixels                                       # :410
        fps = np.empty(max_n * max_n, dtype=np.float32)         # :408
        for row in range(max_n):                                # :412-413
            self._fht2ps(row, max_n, fht, fps)
        # `:406-407` and the scan at `:416-420`. `r<min` and `r>max` are both false for a
        # NaN, so a NaN never becomes either bound and the seeds survive an all-NaN
        # spectrum — which is why the seeds are carried into the reduction rather than
        # replaced by `fps.min()`/`fps.max()`.
        finite = fps[~np.isnan(fps)]
        minimum = np.float32(np.finfo(np.float32).max)          # :406
        # `Float.MIN_VALUE`, :407 — the smallest positive float, 1.4E-45, so a spectrum with
        # no entry above it leaves `max` there rather than at its own maximum.
        maximum = np.nextafter(np.float32(0), np.float32(1))
        if finite.size:
            minimum = np.float32(min(float(minimum), float(finite.min())))
            maximum = np.float32(max(float(maximum), float(finite.max())))
        with np.errstate(divide="ignore", invalid="ignore"):
            log_max = float_processor.java_float(np.log(np.float64(maximum)))   # :424
            log_min = float_processor.java_float(np.log(np.float64(minimum)))   # :425
            if np.isnan(log_min) or (log_max - log_min) > 50:    # :426-427
                log_min = float_processor.java_float(log_max - np.float32(50))
            scale = float_processor.java_float(253.999 / (np.float64(log_max)
                                                          - np.float64(log_min)))  # :428
            r = (float_processor.java_float(np.log(fps.astype(np.float64)))
                 - log_min) * scale                              # :435
            r = np.where(np.isnan(r) | (r < 0), np.float32(0), r)  # :436-437
            ps = (float_processor.java_int((r + np.float32(1)).astype(np.float64))
                  & 0xFF).astype(np.uint8)                       # :438
        ip = image_processor.Plane(ps.reshape(max_n, max_n), GRAY8)   # :443
        ip = self.swap_quadrants(ip)                             # :444
        return ip                                                # :445

    def get_raw_power_spectrum(self):
        """`getRawPowerSpectrum`, :449-457 — the unscaled 32-bit spectrum, unswapped.

        `FFT.doForwardTransform:252` swaps it separately, which is why this one does not.
        """
        if not self.is_frequency_domain:                        # :450-451
            raise ValueError("Frequency domain image required")
        max_n = self.max_n
        fps = np.empty(max_n * max_n, dtype=np.float32)         # :452
        fht = self.pixels                                       # :453
        for row in range(max_n):                                # :454-455
            self._fht2ps(row, max_n, fht, fps)
        return image_processor.Plane(fps.reshape(max_n, max_n), GRAY32)   # :456

    @staticmethod
    def _fht2ps(row: int, max_n: int, fht: np.ndarray, ps: np.ndarray) -> None:
        """`fht2ps`, :460-467 — one row of the power spectrum.

            l = ((maxN-row)%maxN) * maxN + (maxN-c)%maxN;
            ps[base+c] = (sqr(fht[base+c]) + sqr(fht[l]))/2f;

        The partner index is the point reflection through the origin, wrapped — which is
        `H(-u,-v)`, and the mean of the two squares is `|F(u,v)|²` for a real input.
        """
        base = row * max_n                                      # :461
        cols = np.arange(max_n)
        l = ((max_n - row) % max_n) * max_n + (max_n - cols) % max_n   # :464
        ps[base:base + max_n] = (_sqr(fht[base:base + max_n]) + _sqr(fht[l])) / np.float32(2)

    def get_complex_transform(self):
        """`getComplexTransform`, :472-488 — the real and imaginary parts, as a two-slice stack.

            for (int i=0; i<maxN; i++) { FHTreal(i, maxN, fht, re); FHTimag(i, maxN, fht, im); }
            swapQuadrants(new FloatProcessor(maxN, maxN, re));
            swapQuadrants(new FloatProcessor(maxN, maxN, im));

        **Both `swapQuadrants` calls are on throwaway processors and both matter**, because
        `FFT.swapQuadrants` mutates the array it is given and those two `FloatProcessor`s wrap
        `re` and `im` rather than copying them. Written here as a swap of the arrays
        themselves, which is the same operation with the wrapper removed.
        """
        if not self.is_frequency_domain:                        # :473-474
            raise ValueError("Frequency domain image required")
        max_n = self.max_n
        fht = self.pixels                                       # :475
        re = np.empty(max_n * max_n, dtype=np.float32)          # :476
        im = np.empty(max_n * max_n, dtype=np.float32)          # :477
        for i in range(max_n):                                  # :478-481
            self._fht_real(i, max_n, fht, re)
            self._fht_imag(i, max_n, fht, im)
        re_plane = image_processor.Plane(re.reshape(max_n, max_n), GRAY32)   # :482
        im_plane = image_processor.Plane(im.reshape(max_n, max_n), GRAY32)   # :483
        re_plane = self.swap_quadrants(re_plane)
        im_plane = self.swap_quadrants(im_plane)
        stack = image_stack.Stack(max_n, max_n, GRAY32)         # :484
        stack.add_slice(re_plane.pixels, "Real")                # :485
        stack.add_slice(im_plane.pixels, "Imaginary")           # :486
        return stack                                            # :487

    @staticmethod
    def _fht_real(row: int, max_n: int, fht: np.ndarray, real: np.ndarray) -> None:
        """`FHTreal`, :493-499 — `(H(u,v) + H(-u,-v))/2`, the even part."""
        base = row * max_n                                      # :494
        offs = ((max_n - row) % max_n) * max_n                  # :495
        cols = np.arange(max_n)
        real[base:base + max_n] = ((fht[base:base + max_n]
                                    + fht[offs + (max_n - cols) % max_n])
                                   * np.float32(0.5))           # :497

    @staticmethod
    def _fht_imag(row: int, max_n: int, fht: np.ndarray, imag: np.ndarray) -> None:
        """`FHTimag`, :505-511 — `(-H(u,v) + H(-u,-v))/2`, the odd part negated."""
        base = row * max_n                                      # :506
        offs = ((max_n - row) % max_n) * max_n                  # :507
        cols = np.arange(max_n)
        imag[base:base + max_n] = ((-fht[base:base + max_n]
                                    + fht[offs + (max_n - cols) % max_n])
                                   * np.float32(0.5))           # :509

    def calculate_amplitude(self, fht: np.ndarray, max_n: int):
        """`calculateAmplitude`, :513-521 — `sqrt(H(u,v)² + H(-u,-v)²)`, swapped.

        Package-private in ij1 and called by nothing in the pinned tree — `grep -rn
        "calculateAmplitude" ij/` finds the declaration alone, which is the genuine no-caller
        case beside `fourier1D`'s one-macro-caller one. Transcribed rather than
        omitted, because it is the one method here whose result is not `getRawPowerSpectrum`
        divided by anything: the square root is taken of the *sum*, not of the mean.
        """
        amp = np.empty(max_n * max_n, dtype=np.float32)         # :514
        for row in range(max_n):                                # :515-517
            self._amplitude(row, max_n, fht, amp)
        ip = image_processor.Plane(amp.reshape(max_n, max_n), GRAY32)   # :518
        return self.swap_quadrants(ip)                          # :519-520

    @staticmethod
    def _amplitude(row: int, max_n: int, fht: np.ndarray, amplitude: np.ndarray) -> None:
        """`amplitude`, :524-531."""
        base = row * max_n                                      # :525
        cols = np.arange(max_n)
        l = ((max_n - row) % max_n) * max_n + (max_n - cols) % max_n   # :528
        amplitude[base:base + max_n] = float_processor.java_float(
            np.sqrt((_sqr(fht[base:base + max_n]) + _sqr(fht[l])).astype(np.float64)))  # :529

    # -- the quadrant swap --------------------------------------------------

    def swap_quadrants(self, ip=None):
        """`swapQuadrants(ImageProcessor)` and `swapQuadrants()`, :544-552.

        ij1's is one line — `FFT.swapQuadrants(ip)` — and `ij1/fft.py` already holds that
        permutation, so this is the delegation and nothing else. The no-argument form swaps
        this FHT's own plane.

        Returns the plane it swapped, because `fft.swap_quadrants` mutates in place and
        returns nothing and every caller here wants the object back.
        """
        from pyfiji.ij1 import fft
        if ip is None:                                          # :550-552
            fft.swap_quadrants(self.plane)
            return self.plane
        fft.swap_quadrants(ip)                                  # :545
        return ip

    @staticmethod
    def change_values(plane, v1: int, v2: int, v3: int):
        """`changeValues`, :554-562 — every 8-bit value in `v1..v2` becomes `v3`.

        Package-private and, like `calculateAmplitude`, called by nothing in the pinned tree
        — `ij/macro/Functions.java`'s `changeValues` and `FFT.changeValuesAndSymmetrize` are
        different methods that share a prefix, which is why this says so rather than leaving a
        grep to a reader. `pixels[i]&255` is the unsigned read PyFiji gets for free from
        `uint8`.
        """
        pixels = plane.pixels
        pixels[(pixels >= v1) & (pixels <= v2)] = np.uint8(v3)  # :557-561
        return plane

    # -- the frequency-domain arithmetic ------------------------------------

    def multiply(self, fht: FHT, conjugate: bool = False) -> FHT:
        """`multiply(FHT)` / `conjugateMultiply(FHT)` / `multiply(FHT,boolean)`, :568-601.

            h2e = (h2[r][c] + h2[-r][-c]) / 2;      // the even part of the second transform
            h2o = (h2[r][c] - h2[-r][-c]) / 2;      // the odd part
            tmp = h1[r][c]*h2e  ±  h1[-r][-c]*h2o;  // minus conjugates, plus does not

        Hartley-domain multiplication is not pointwise, because the Hartley transform of a
        real signal mixes the real and imaginary halves of its Fourier transform into one
        array; the even/odd split above is what separates them again.

        **The arithmetic widens and the transcription has to widen with it.** `h2e` and `h2o`
        are declared `double` but computed entirely in `float` — `float+float` then `float/2`
        — so they are exact float values held in a double. The products `h1[..]*h2e` are then
        `float*double`, which Java evaluates in `double`, and only the final assignment
        narrows. So the sum of two products rounds **once**, not twice, and a float32
        expression would round twice and disagree in the last bit.

        Returns a new `FHT` with `isFrequencyDomain` set, and — as in ij1 — it carries none
        of the original's `originalWidth`, `originalBitDepth` or colour model.
        """
        max_n = self.max_n
        h1 = self.pixels.reshape(max_n, max_n)                  # :583
        h2 = fht.pixels.reshape(max_n, max_n)                   # :584
        rows = np.arange(max_n)
        row_mod = (max_n - rows) % max_n                        # :587
        col_mod = (max_n - rows) % max_n                        # :589
        mirror = np.ix_(row_mod, col_mod)
        h2_mirror = h2[mirror]
        h2e = (h2 + h2_mirror) / np.float32(2)                  # :590
        h2o = (h2 - h2_mirror) / np.float32(2)                  # :591
        h1_mirror = h1[mirror]
        if conjugate:                                           # :592-593
            tmp = (h1.astype(np.float64) * h2e.astype(np.float64)
                   - h1_mirror.astype(np.float64) * h2o.astype(np.float64))
        else:                                                   # :594-595
            tmp = (h1.astype(np.float64) * h2e.astype(np.float64)
                   + h1_mirror.astype(np.float64) * h2o.astype(np.float64))
        out = FHT(image_processor.Plane(float_processor.java_float(tmp), GRAY32))  # :598
        out.is_frequency_domain = True                          # :599
        return out                                              # :600

    def conjugate_multiply(self, fht: FHT) -> FHT:
        """`conjugateMultiply(FHT)`, :576-578 — correlation in the space domain."""
        return self.multiply(fht, True)

    def divide(self, fht: FHT) -> FHT:
        """`divide(FHT)`, :607-629 — deconvolution, and **the halves are missing on purpose**.

            mag = h2[r][c]*h2[r][c] + h2[-r][-c]*h2[-r][-c];
            if (mag<1e-20) mag = 1e-20;
            h2e = (h2[r][c] + h2[-r][-c]);          // no /2 here
            h2o = (h2[r][c] - h2[-r][-c]);          // nor here
            out[r][c] = (float)((h1[r][c]*h2e - h1[-r][-c]*h2o) / mag);

        `multiply` divides both parts by two and this one does not, because `mag` is
        `|H2|²` **without** the same factor: the two halves cancel and ij1 dropped them from
        both sides rather than writing them twice. A transcription that "fixed" the
        asymmetry by adding the `/2` back would halve every output.

        `mag` is `float*float + float*float`, so it is a float value in a double — the same
        widening `multiply`'s docstring sets out — and the `1e-20` floor is a double
        comparison against it. The floor is what keeps a zero in the denominator from
        producing an infinity, and it is a floor rather than a guard: a magnitude just above
        it is divided by normally.
        """
        max_n = self.max_n
        h1 = self.pixels.reshape(max_n, max_n)                  # :610
        h2 = fht.pixels.reshape(max_n, max_n)                   # :611
        rows = np.arange(max_n)
        mirror = np.ix_((max_n - rows) % max_n, (max_n - rows) % max_n)   # :614, :616
        h2_mirror = h2[mirror]
        mag = (h2 * h2 + h2_mirror * h2_mirror).astype(np.float64)        # :617
        mag = np.where(mag < 1e-20, 1e-20, mag)                 # :618-619
        h2e = (h2 + h2_mirror).astype(np.float64)               # :620
        h2o = (h2 - h2_mirror).astype(np.float64)               # :621
        tmp = (h1.astype(np.float64) * h2e
               - h1[mirror].astype(np.float64) * h2o)           # :622
        out = FHT(image_processor.Plane(
            float_processor.java_float(tmp / mag), GRAY32))     # :623, :626
        out.is_frequency_domain = True                          # :627
        return out                                              # :628

    # -- the copy -----------------------------------------------------------

    def get_copy(self) -> FHT:
        """`getCopy`, :637-649 — a duplicate plus all seven public fields.

        `FFT`'s `doFHTInverseTransform` is the only caller in the pinned tree and it is on an
        arm `ij1/fft.py` does not reach; transcribed because the field list is the closed
        statement of what an `FHT` carries besides its pixels, and a reader comparing this
        class to ij1's would otherwise have to rebuild it from the declarations.
        """
        fht = FHT(self.duplicate())                             # :638-639
        fht.is_frequency_domain = self.is_frequency_domain      # :640
        fht.quadrant_swap_needed = self.quadrant_swap_needed    # :641
        fht.rgb = self.rgb                                      # :642
        fht.original_width = self.original_width                # :643
        fht.original_height = self.original_height              # :644
        fht.original_bit_depth = self.original_bit_depth        # :645
        fht.original_color_model = self.original_color_model    # :646
        fht.power_spectrum_mean = self.power_spectrum_mean      # :647
        return fht                                              # :648

    def __str__(self) -> str:
        """`toString`, :658-660."""
        return (f"FHT, {self.width}x{self.height}, "
                f"fd={'true' if self.is_frequency_domain else 'false'}")
