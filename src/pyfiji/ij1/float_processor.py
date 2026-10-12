"""TRANSCRIPTION — ij/process/FloatProcessor.java, 32-bit float pixels to screen.

**A fourth formula for the display range, and it is not the 16-bit one with a wider
type.** `ShortProcessor` scales by `256.0/(max-min+1)`; this scales by
`255.0/(max-min)`. Both then add `0.5` and clamp at 255, so the two look alike and
disagree on nearly every pixel — at `float.tif`'s own 0.5..60.25 window the scales are
`256/60.75 = 4.21399` and `255/59.75 = 4.26778`, **1.26%** apart, which walks a pixel's
grey level further apart as the value climbs: 1 level at 10.0, 2 at 30.0 and 3 at the top
of the window. Small enough that neither is obviously wrong on a screenshot, which is why
`test_the_float_range_is_applied_and_could_not_be_the_data_s_extent` asserts the 16-bit
spelling differs on more than half of the 4096 pixels rather than trusting the reasoning.
Four processors, four rules:

    8-bit    index = (int)(256.0*(i-min)/(max-min))        ByteProcessor.java:461
    16-bit   value = (int)((v-min)*256.0/(max-min+1)+0.5)  ShortProcessor.java:132,140
    32-bit   value = (int)((v-min)*255.0/(max-min)+0.5)    FloatProcessor.java:198,203
    RGB      lut[i] = (int)(256.0*(i-(int)min)/(max-min))  ColorProcessor.java:174

**And this one is the only one that has to reproduce Java's casts rather than merely
its arithmetic.** A float plane can hold NaN and both infinities, ij1 guards for
neither, and what `(int)` then does is behaviour a Python transcription gets wrong by
default — `numpy`'s `astype(int32)` of a NaN is not 0. Every case is measured in
`docs/wayfinder/canvas-pixels-sweep.tsv` rather than reasoned about; see `java_int`.

Two more things the source says and a first reading does not:

* **There is no lower clamp.** `if (ivalue>maxValue)` is the only bound, and the store
  is `pixels8[i] = (byte)ivalue` — so a negative `ivalue` **wraps** into 0..255 rather
  than clamping to 0. Unreachable on a sane range, because `value` is clamped at 0
  before scaling and a positive `scale` keeps the product positive; reachable the moment
  `max < min`, which `FloatProcessor.setMinAndMax` does not guard where
  `ByteProcessor.java:434-435` does. Measured at the inverted range `(10, 5)`: value
  255.0 draws **50**, not 0.
* **The stored range is `float`, not `double`.** `setMinAndMax` is
  `min = (float)minimum` (`:128-129`), so a 32-bit image quantises its display range on
  the way in exactly as `ShortProcessor` rounds its and `ColorProcessor` truncates its.
  `docs/wayfinder/canvas-pixels-cast.tsv` is the measurement: `1.0E40` comes back as
  `Infinity` and `16777217` as `16777216`. `ImagePlus._store_range` carries it, beside
  the other two, so no caller can skip it.

NOT TRANSCRIBED, and each is a branch nothing here reaches:

* **The no-argument `create8BitImage()` override** (`:211-212`), which is
  `create8BitImage(false)` under a different name and a different caller. It is
  `TypeConverter`'s door (`TypeConverter.java:78,97`), reached by
  `Image ▸ Type ▸ 8-bit` and not by the canvas — #63's first acceptance criterion asks
  for the method the canvas does *not* reach to be refused by name, and this is it. What
  the canvas reaches is the **private `create8BitImage(boolean)`** at `:190-207`, through
  `createImage` (`:157-186`). `to_display` below is that one; `image_converter` owns the
  conversion path and does not call it.
* **The thresholding arm.** `createImage` passes `thresholding && lutUpdateMode==RED_LUT`
  into `create8BitImage` (`:164`), which caps at **254** rather than 255 to leave the top
  index for the threshold colour, and then `:167-184` overwrites the in-range pixels with
  255 outright. PyFiji has no thresholds — `Image ▸ Adjust ▸ Threshold` is not built — so
  `to_display` takes the `thresholding=False` shape and says so rather than carrying a
  flag no caller can set.
* **`pixels8` and `image` caching** (`:158-164`, `:215-227`). `createImage` recomputes
  whenever `firstTime || !lutAnimation`, and `createBufferedImage` sets `lutAnimation`
  false on its way out, so on every path a file takes the cache is a cache and not a
  behaviour. `ui.canvas.Canvas._rebuild` is the analogue and rebuilds unconditionally.
* **`fixedScale`** (`:93-94`). `findMinAndMax` returns early under it and `setMinAndMax`
  sets it, which is ij1's way of remembering that a range was set explicitly.
  `lut.Lut.is_set` is PyFiji's, and it is the same bit read from the other side.
"""
from __future__ import annotations

import numpy as np

#: `Integer.MIN_VALUE`/`MAX_VALUE`, which is what a Java `(int)` cast saturates to.
INT_MIN = -(2 ** 31)
INT_MAX = 2 ** 31 - 1

#: `create8BitImage(boolean)`'s cap, `FloatProcessor.java:199` — 254 under thresholding,
#: 255 otherwise, and only the second is reachable here. See the module docstring.
MAX_VALUE = 255


def java_float(a):
    """A Java `(float)` cast, which numpy's is except for the warning.

    The other half of JLS §5.1.3, and it appears at three citations for one operation:
    `FloatProcessor.pixels` is a `float[]` (so both entry points below narrow whatever
    they are handed), and `setMinAndMax` stores `min = (float)minimum`
    (`FloatProcessor.java:123-132`, whose cast is `:128-129`, and which
    `ImagePlus._store_range` calls this for).

    **A value too large for float32 becomes an infinity, not an error.** Java's narrowing
    conversion says so; numpy computes the same answer and emits a `RuntimeWarning` on the
    way, so the warning is suppressed rather than the value special-cased.
    `docs/wayfinder/canvas-pixels-cast.tsv` measures it: `1.0E40` comes back as
    `Infinity` and `16777217` as `16777216`.
    """
    with np.errstate(over="ignore"):
        return np.asarray(a, dtype=np.float32)


def java_int(a):
    """A Java `(int)` cast of a `double` array, which `astype(np.int32)` is not.

    The JLS §5.1.3 narrowing conversion, and all three arms are load-bearing on a float
    plane:

      * **NaN becomes 0.** `astype` on a NaN is undefined in C and gives `INT_MIN` on
        this platform. Measured: every NaN row of `canvas-pixels-sweep.tsv` draws 0, at
        all seven ranges.

        > **And through `to_display` alone that arm is inert**, which a mutation found and
        > is worth writing down rather than papering over: `INT_MIN` is `-2**31`, whose
        > low byte is **0**, and `to_display` ends in `& 0xFF` — so the two spellings agree
        > on every pixel of every image. It is `java_int`'s own contract that separates
        > them, so that is what
        > `test_java_int_is_the_Java_cast_and_not_numpys` asserts. The arm stays because
        > this function claims to be Java's cast and the next caller (a float `Z Project`,
        > `getValueAsString`) will not end in a byte mask.
      * **Out of range saturates**, rather than wrapping or being undefined. `1.0E30`
        through a positive scale gives `INT_MAX`, which the caller's `>255` bound then
        pulls to 255; through the inverted range it gives `INT_MIN`, whose low byte is
        **0**. Both are in the sweep.
      * **Truncation is toward zero**, not toward negative infinity, so `-12494.5`
        becomes `-12494` and its low byte is 50. `np.trunc` and not `np.floor`.
    """
    a = np.asarray(a, dtype=np.float64)
    out = np.trunc(a)                        # toward zero, +/-inf preserved
    out = np.where(np.isnan(a), 0.0, out)    # NaN -> 0
    return np.clip(out, INT_MIN, INT_MAX).astype(np.int64)


def java_int_sum(a):
    """Java `int` arithmetic, which **wraps** where numpy's `int64` would simply be bigger.

    JLS §15.18.2: *"if an integer addition overflows, then the result is the low-order bits
    of the mathematical sum"* — no exception, no saturation. Every `int` expression in ij1's
    four `process` implementations is subject to it, and one of them is reachable from a
    menu row: `ImageProcessor.process`'s `case ADD: v = i + (int)value` (`:1044-1046`) with
    `value` infinite, where `(int)value` is `Integer.MAX_VALUE` and the sum turns negative
    for every `i` above zero.

    **The clamp two lines down then reads that negative as *dark*, so `Process ▸ Math ▸
    Add...` with `Infinity` produces a black image with one white pixel** — index 0, whose
    sum is `Integer.MAX_VALUE` exactly and clamps to 255. Measured on five specimens in the
    `arms` group, which is what caught it: a first transcription computed in `int64`, never
    overflowed, and turned every pixel 255. The two answers are opposites, so nothing about
    the arm's shape would have suggested the question.

    Named for the operation rather than for the width because the *saturating* cast is
    `java_int` above and the two are easy to reach for interchangeably: `(int)` of a
    `double` saturates, `int + int` wraps, and the ADD arm does one of each in one line.
    """
    a = np.asarray(a, dtype=np.int64)
    return ((a + 2 ** 31) % 2 ** 32 - 2 ** 31).astype(np.int64)


def java_int_div(a, b):
    """Java's `/` on two `int`s, which **truncates toward zero** where numpy's `//` floors.

    JLS §15.17.2: *"the quotient is rounded toward zero"* — so `-7/2` is `-3` in Java and
    `-4` in Python, and the two disagree on exactly the values a signed convolution
    produces. Two of `convolve3x3`'s three int arms divide twice per pixel and both
    divisions are signed:

        sum = (sum+scale/2)/scale;    ByteProcessor.java:551, ShortProcessor.java:728
        rsum /= scale;                ColorProcessor.java:1151, :1164, :1177

    `scale` is the kernel sum, so a kernel summing to `-4` makes `scale/2` **-2** rather
    than -3, and a reimplementation that wrote `round(sum/scale)` or `sum//scale` is wrong
    by one on half the pixels of such an image. `shadows-reference.tsv`'s `neg4` and
    `negsum` kernels exist to measure it; `Shadows`' own eight all sum to 1, where the
    whole expression collapses and nothing about the divide is observable.

    Here rather than in a module of its own for `java_int_sum`'s reason: this file is
    already where Java's integer semantics live for this tree, and splitting the pair is
    how a caller reaches for the saturating cast when it wanted the wrapping add.

    **`b` is a scalar, and zero is the caller's error rather than a case here.** Every call
    site has already run ij1's own `if (scale==0) scale = 1`.
    """
    a = np.asarray(a, dtype=np.int64)
    quotient = np.abs(a) // abs(int(b))
    return np.where((a < 0) != (b < 0), -quotient, quotient)


def convolve3x3(pixels, kernel, roi=None):
    """`filter3x3(CONVOLVE, kernel)`, FloatProcessor.java:581-661 — **the only arm of the
    four that neither rounds nor clamps, and the only one that divides by a reciprocal.**

        if (type==CONVOLVE) { ... for (i) scale += kernel[i];
                              if (scale==0) scale = 1f;
                              scale = 1f/scale; }              :589-597
        float sum = k1*v1 + ... + k9*v9;                       :652-654
        sum *= scale;                                          :655
        pixels[p] = sum;                                       :656

    Three things a reader gets wrong from the shape:

    * **`scale` is a float32 reciprocal, not a divisor** (`:596`, whose comment is
      *"multiply is faster than divide"*). `1f/9f` is not exactly a ninth, so a
      transcription that wrote `sum/9` agrees with ij1 on most pixels and not on all of
      them — the same class of error `rank_filters`' running sums are documented for.
    * **The accumulation is float32 and left to right.** Nine products and eight adds, each
      rounded to single precision before the next, so a float64 accumulator is a different
      number. `numpy` reproduces it only if every operand is already `float32`, which is
      what `java_float` below is for.
    * **There is no clamp.** `ByteProcessor` and `ShortProcessor` bound their sums at
      `:552-553` and `:729-730`; this arm writes whatever came out, infinities included.

    `kernel` is the nine coefficients in ij1's `p1 p2 p3 / p4 p5 p6 / p7 p8 p9` order. The
    window is `image_processor.neighbourhood_3x3`, which is the `p3`/`p6`/`p9` pointer
    arithmetic at `:603-614` and `:645` — the same fourteen lines this class shares
    verbatim with `ByteProcessor` and `ShortProcessor`.

    The other two arms of this switch are `filter_` below, added by
    [#427](https://github.com/aseeber/PyFiji/issues/427) for `Process ▸ Smooth` and
    `Process ▸ Find Edges`. `MEDIAN_FILTER`, `MIN` and `MAX` are not arms of *this* class's
    switch at all — `FloatProcessor.filter3x3` has three cases and `ByteProcessor.filter`
    has seven, so a 32-bit `Despeckle` reaches `filter3x3` and falls out of it having
    written nothing.
    """
    from pyfiji.ij1 import image_processor

    k = [int(v) for v in kernel]
    if len(k) != 9:
        raise ValueError(f"convolve3x3 wants nine coefficients, got {len(k)}")
    scale = np.float32(sum(k))                               # :593-594
    if scale == 0:                                           # :595
        scale = np.float32(1.0)
    scale = np.float32(1.0) / scale                          # :596
    src = java_float(pixels)
    out = np.array(src, dtype=np.float32, copy=True)
    window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
    if rw <= 0 or rh <= 0:
        return out
    total = np.float32(k[0]) * window[0]                     # :652
    for coefficient, values in zip(k[1:], window[1:]):
        total = java_float(total + np.float32(coefficient) * values)
    out[ry:ry + rh, rx:rx + rw] = java_float(total * scale)  # :655-656
    return out


#: `FloatProcessor.java:627` — the literal `0.11111111f`, with ij1's comment
#: *"0.111... = 1/9"*.
#:
#: **Eight ones is already enough**: the float32 nearest to the decimal `0.11111111` is the
#: float32 nearest to a ninth, bit for bit — `np.float32(0.11111111)` and
#: `np.float32(1)/np.float32(9)` are the same 0x3DE38E39 — so the truncated decimal ij1 typed
#: costs nothing. That is worth stating because it is the opposite of what the shape of the
#: literal suggests, and because `convolve3x3`'s `scale = 1f/scale` twenty lines away is a
#: reciprocal whose value *does* depend on being computed rather than typed.
#:
#: **What is load-bearing is the multiply**, not the constant. The 8-bit and 16-bit arms of
#: this same operation divide by 9 in `int`; this one multiplies a float32 sum by a float32
#: reciprocal, and `x * (1/9)` is not `x / 9` in single precision — the two round differently
#: by a unit in the last place on some inputs. `tests/test_filters.py` runs that as an
#: experiment over the committed reference rather than asserting it.
BLUR_MORE_SCALE = np.float32(0.11111111)


def filter_(pixels, filter_type, roi=None):
    """`filter(int)` -> `filter3x3(type, null)`, FloatProcessor.java:576-578 and :616-641.

        case BLUR_MORE:                                                   :616-628
            pixels[p] = (v1+v2+v3+v4+v5+v6+v7+v8+v9)*0.11111111f;         :627
        case FIND_EDGES:                                                  :629-641
            float sum1 = v1 + 2*v2 + v3 - v7 - 2*v8 - v9;                 :638
            float sum2 = v1 + 2*v4 + v7 - v3 - 2*v6 - v9;                 :639
            pixels[p] = (float)Math.sqrt(sum1*sum1 + sum2*sum2);          :640

    **Both arms are float32 left to right and neither is clamped**, which is two divergences
    from the integer classes in three lines:

    * `BLUR_MORE` **multiplies by a literal** where `ByteProcessor.java:600` and
      `ShortProcessor.java:698` write `(sum+4)/9` in `int`. `BLUR_MORE_SCALE` above is why
      that is not a rewriting of the same arithmetic. The eight adds are rounded to single
      precision one at a time, so the accumulation order is part of the answer.
    * `FIND_EDGES` has **no `if (result>...)` line**. The byte arm clamps at 255 and the
      short arm at 65535; this one writes an infinity if the sums produce one. The `sqrt`
      itself is Java's `Math.sqrt(double)`, so the float32 sum of squares is widened, the
      root taken at double precision and the answer narrowed once — `2 * v2` is an `int`
      times a `float` and stays `float`, which is why the widening happens exactly at the
      call and not before it.

    There is no `filterEdge` here and no `width==1` short circuit, for the reasons
    `short_processor.filter_` gives: `filter3x3`'s window clamps at the plane's edge and
    `ImageProcessor.smooth`/`findEdges` hold the width test one level up.
    """
    from pyfiji.ij1 import image_processor, shortfall

    if filter_type not in (image_processor.BLUR_MORE, image_processor.FIND_EDGES):
        raise shortfall.NotTranscribed(
            f"FloatProcessor.filter3x3 (:585-661) has three cases and PyFiji reaches "
            f"CONVOLVE through convolve3x3; filter type {filter_type} is not one of "
            f"BLUR_MORE or FIND_EDGES and this class has no arm for it")
    src = java_float(pixels)
    out = np.array(src, dtype=np.float32, copy=True)
    window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
    if rw <= 0 or rh <= 0:
        return out
    v = list(window)
    if filter_type == image_processor.BLUR_MORE:
        total = v[0]
        for term in v[1:]:                                   # :627, left to right
            total = java_float(total + term)
        result = java_float(total * BLUR_MORE_SCALE)
    else:
        # Every operand is already `float32` and Python's `+`/`-` associate left exactly as
        # Java's do, so each intermediate is rounded to single precision where ij1 rounds it
        # and no `java_float` is needed between the terms. `2 * v` is an `int` times a
        # `float` on both sides and stays single.
        sum1 = v[0] + 2 * v[1] + v[2] - v[6] - 2 * v[7] - v[8]            # :638
        sum2 = v[0] + 2 * v[3] + v[6] - v[2] - 2 * v[5] - v[8]            # :639
        squares = sum1 * sum1 + sum2 * sum2
        with np.errstate(over="ignore", invalid="ignore"):
            result = java_float(np.sqrt(squares.astype(np.float64)))      # :640
    out[ry:ry + rh, rx:rx + rw] = result
    return out


def multiply(pixels, value):
    """`multiply(double)` -> `process(MULT, value)`, FloatProcessor.java:531 and :446-511.

        float c = (float)value;
        v1 = pixels[i];
        case MULT: v2 = v1 * c;
        pixels[i++] = v2;

    Four lines and three of them matter.

    **The argument is narrowed to `float` once, before the loop** (`:448`). So the smFRET call
    site's `multiply(1.0/255.0)` does not multiply by the `double` 0.00392156862745098 — it
    multiplies by `java_float` of it, `0x3B808081`. Multiplying by the un-narrowed double is a
    real divergence and #95's `f32` digests would catch it.

    > **But the cast's *spelling* is not observable, and #95's mutation pass proved it rather
    > than assuming either way.** Two mutants survived all 422 reference rows and both are
    > equivalent by construction, not by a gap in the specimens:
    >
    > * `c = float(value)` instead of `java_float(value)`. A Python float is a *weak* scalar
    >   under NEP 50, so multiplying a `float32` array by one already narrows it — numpy
    >   implements `(float)value` for free. The explicit cast stays because it states the rule
    >   where a promotion rule states nothing, and because that promotion has changed between
    >   numpy majors.
    > * computing the product in `float64` and narrowing afterwards. **This is bit-identical,
    >   provably:** a float32 x float32 product needs at most 24+24 = 48 significand bits, so
    >   the float64 multiply is *exact* and the narrowing rounds exactly once — the same single
    >   rounding IEEE float32 multiplication does. Verified over 200,000 random values plus the
    >   subnormal, overflow and NaN/infinity cases in
    >   `test_the_two_spellings_of_the_float_cast_are_provably_one_answer`.
    >
    > So what `:448` buys is a statement, not an answer. Named as redundant rather than left
    > looking tested, which is #68's rule.

    **There is no clamp and no rounding.** The three integer arms end in `if (v2<0) v2=0` and
    a cast; this one stores whatever float32 multiplication produced, so infinities and NaN
    pass straight through and `multiply(1e6)` overflows to `+Infinity` rather than saturating
    at a maximum. `0 * Infinity` is the one that is easy to miss: it is NaN, and on x86 the
    NaN it produces is the hardware's `0xffc00000` rather than `Float.NaN`'s `0x7fc00000` —
    which numpy reproduces because it is the same instruction, and which #95's `inf` row on the
    `f32` specimen records as a probe rather than as an assumption.

    **`process` never reads the display range for MULT** — `min2`/`max2` are set inside
    `if (op==INVERT)` (`:450-451`) — where `ShortProcessor.process` reads it for every op. So a
    32-bit multiply leaves `minMaxSet` alone and the *next* `getMin()` rescans the new pixels,
    while a 16-bit one leaves a range describing the old ones. `image_processor.multiply` is
    where that difference is expressed; here it is the absence of a line.
    """
    # `errstate` and not a special case, for `java_float`'s reason above: an overflow to
    # infinity and an invalid `0*inf` are both Java's answers, and only the warning is
    # unwanted. This changes no value.
    with np.errstate(over="ignore", invalid="ignore"):
        c = java_float(value)                                   # :448
        return java_float(np.asarray(pixels, dtype=np.float32) * c)   # :470


def process(pixels, op, value, dmin=0.0, dmax=0.0):
    """`process(int,double)`, FloatProcessor.java:446-514 — **float32, and no clamp at all**.

        float c = (float)value;
        v1 = pixels[i];
        switch(op) { … }
        pixels[i++] = v2;

    The three integer implementations end in `if (v2<0) v2=0` and a narrowing cast; this one
    stores whatever the float arithmetic produced, so an infinity or a NaN reaches the pixels
    unchanged. `multiply` above is this method's `MULT` arm and keeps its own docstring
    because #95's mutation pass is recorded there; it delegates here so there is one loop.

    **`min2`/`max2` are set inside `if (op==INVERT)`** (`:450-451`) and nowhere else, which is
    the whole of why a 32-bit `Process ▸ Math` row leaves the display range alone where a
    16-bit one caches a pre-op range: on every other arm this method never reads `getMin()`,
    so `minMaxSet` is untouched and the next `getMin()` rescans the new pixels.

    **`dmin`/`dmax` arrived with [#427](https://github.com/aseeber/PyFiji/issues/427)**,
    when `Edit ▸ Invert` gave `INVERT` its first caller. They default to 0.0 and every other
    arm ignores them, which is `:449`'s `float min2=0f, max2=0f` written as a signature —
    and the reason they are parameters rather than a scan here is `short_processor.process`':
    `getMin()` on a `FloatProcessor` **scans and caches** when the range is unset
    (`FloatProcessor.java:135-146`, through a `findMinAndMax` that skips NaN), and only the
    caller knows whether one was set. `image_processor.process` resolves them off
    `Plane.range()`.

    **Until that ticket `INVERT` reached the `else` of this chain, which is `MAXIMUM`.** The
    guard below tests `TABLE_OPS`, and #412 put `INVERT` in that set for the *8-bit* table's
    sake — so a 32-bit invert passed the door and computed the wrong arm in silence. Nothing
    called it, so no row was ever wrong; it is recorded because *"no caller"* is what the
    old docstring said and it was load-bearing without saying so.

    **Every transcendental is computed in `double` and narrowed once.** `Math.log`,
    `Math.exp`, `Math.sqrt` and `Math.abs` all take and return a `double` in Java, so `v1` is
    widened, the function runs at double precision and `(float)` narrows the answer — where
    `np.log` on a `float32` array would compute *in* float32 and round differently. The
    widening is written out rather than left to numpy's promotion, because the promotion rule
    is exactly what would silently make it wrong.

    **`SQR` is the one that is genuinely a float multiply** — `v2 = v1*v1` (`:485-487`), both
    operands `float` — so it is computed in float32 and not widened. Two neighbouring arms of
    one switch with two different precisions, which is the kind of thing a transcription
    assumes; here it is read off the Java types.

    **`SQRT` and `GAMMA` guard at zero and `LOG` does not** (`:492-495` against `:484`), so
    `sqrt(-1)` is 0 while `log(-1)` is NaN and `log(0)` is `-Infinity`. `f32` carries -1.0,
    -1000.5 and a zero fill, so all three are measured rather than reasoned about.

    `MINIMUM` and `MAXIMUM` compare `v1` against the **`double`** `value` and store
    `(float)value` (`:499-508`), so the comparison happens at double precision and the store
    at single — one line, two widths, and the same shape the other three implementations use.
    """
    # Local, because `image_processor` reaches *this* module from four of its own functions
    # and a module-scope import here would close the cycle. `shortfall` imports nothing
    # (#118) and could be at the top; it is beside its partner so the pair reads as one.
    from pyfiji.ij1 import image_processor, shortfall

    if op not in image_processor.TABLE_OPS and op != image_processor.ABS:
        raise shortfall.NotTranscribed(
            f"FloatProcessor.process's op {op} (:446-514): FILL (:459-461) has no caller "
            f"in PyFiji. GAMMA (:472-477) was named beside it until #556, which built it "
            f"for Process > Math > Gamma...")

    # `errstate` and not a special case, for `java_float`'s reason: an overflow to infinity,
    # an invalid `0*inf` and a `log(0)` are all Java's answers, and only the warning is
    # unwanted. This changes no value.
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        c = java_float(value)                                   # :448
        v1 = np.asarray(pixels, dtype=np.float32)
        wide = v1.astype(np.float64)                            # the Java `double` widening

        if op == image_processor.INVERT:                        # :456-458
            # `:450-451` — `(float)getMin()` and `(float)getMax()`, so the window the
            # inversion is taken about is narrowed to float32 before the subtraction. Both
            # terms and the result are float32: `max2 - (v1 - min2)`, two roundings and not
            # one, which is why the expression is written with the inner parenthesis ij1
            # wrote rather than folded to `max2 + min2 - v1`.
            min2 = java_float(dmin)                             # :450
            max2 = java_float(dmax)                             # :451
            v2 = java_float(max2 - java_float(v1 - min2))       # :457
        elif op == image_processor.SET:                         # :465
            v2 = np.full(v1.shape, c, dtype=np.float32)
        elif op == image_processor.ADD:                         # :467
            v2 = v1 + c
        elif op == image_processor.MULT:                        # :470
            v2 = v1 * c
        elif op in (image_processor.AND, image_processor.OR, image_processor.XOR):
            # **`and`, `or` and `xor` are empty bodies on this class** (`:532-534`), so they
            # never reach `process` at all and a 32-bit `Process ▸ Math ▸ AND...` is a
            # no-op with no message. Transcribed as the identity rather than as a refusal,
            # because an empty body is what ij1 has — the same ruling
            # `image_processor.threshold` records for the two `threshold(int)` stubs.
            v2 = v1
        elif op == image_processor.GAMMA:                       # :472-477
            # `if (v1<=0f) v2 = 0f; else v2 = (float)Math.exp(c*Math.log(v1))`, and **the
            # display range is not in it** — this is `v1 ** value` and nothing else, where
            # `ShortProcessor`'s same-named arm normalises by `getMax()-getMin()` and the
            # 8-bit table normalises by a hard 255. Three implementations of one menu row
            # and three different notions of *full scale*; `image-math.md` §7 is the
            # reading and `docs/wayfinder/image-math-reference.tsv`'s `gamma` group is the
            # measurement, taken on all seven specimens at eighteen arguments.
            #
            # `c` is a **`float`** widened back to `double` for the multiply (`:448`,
            # `:476`), so a gamma of 0.1 is `float32(0.1)`'s exact value and not 0.1 —
            # which is visible at the fourth digit on a large pixel and is why the join is
            # `vbits`. The `v1<=0f` guard is the one `ImageProcessor`'s table does not
            # have: here `gamma(0.5)` leaves a negative pixel at **0**, and on an 8-bit
            # image index 0 arrives at 0 through `exp(-inf)` instead.
            v2 = np.where(v1 <= np.float32(0), np.float32(0),
                          java_float(np.exp(np.float64(c) * np.log(wide))))
        elif op == image_processor.LOG:                         # :481
            v2 = java_float(np.log(wide))
        elif op == image_processor.EXP:                         # :484
            v2 = java_float(np.exp(wide))
        elif op == image_processor.SQR:                         # :486-488
            v2 = v1 * v1
        elif op == image_processor.SQRT:                        # :489-492
            v2 = np.where(v1 <= np.float32(0), np.float32(0),
                          java_float(np.sqrt(np.maximum(wide, 0.0))))
        elif op == image_processor.ABS:                         # :494-496
            v2 = java_float(np.abs(wide))
        elif op == image_processor.MINIMUM:                     # :498-502
            v2 = np.where(v1 < float(value), c, v1)
        else:                                                   # MAXIMUM, :503-508
            v2 = np.where(v1 > float(value), c, v1)

        return java_float(v2)                                   # :510


def find_min_and_max(plane):
    """`FloatProcessor.findMinAndMax`, FloatProcessor.java:92-115 — **NaN is skipped**.

    Verbatim, `:93-115`, indentation flattened and nothing else::

        if (fixedScale)
            return;
        float min = Float.NaN;
        float max = Float.NaN;
        int len = width*height;
        int i=0;
        for (; i<len; i++)
            if (!Float.isNaN(pixels[i]))
                break;
        if (i<len) {
            min = pixels[i];
            max = pixels[i];
        }
        for (; i<len; i++) {
            float value = pixels[i];
            if (value<min)
                min = value;
            else if (value>max)
                max = value;
        }
        this.min = min;
        this.max = max;
        minMaxSet = true;

    The `else if` looks like a bug and is not: `min <= max` holds after the seed, so a
    value below `min` cannot also be above `max`.

    **Both comparisons are strict, so a tie keeps the value that was met first — and with
    signed zeros that is observable.** `+0.0 > -0.0` is false in Java, so a scan that meets
    `-0.0` before `+0.0` ends with `max = -0.0`, and the sign survives into the display
    range. `finite.max()` does not have that rule; `finite[argmax]` does, because numpy
    returns the **first** index attaining the maximum and reaches it by the same `>`. Found
    by [#414](https://github.com/aseeber/PyFiji/issues/414)'s `bank` group, where a filter
    bank multiplied a mixed-sign array by zero and ij1 answered `-0.0` on all four transform
    sizes; `docs/wayfinder/fft-filter-reference.tsv`'s four `tol100` rows are the evidence
    and `tests/test_fft_filter.py` drives the pair directly. Neither NaN nor an infinity
    reaches this: NaN is filtered above and `Float.isInfinite` is not tested here at all.

    `fixedScale` is `lut.Lut.is_set` read from the other side, so the early return is the
    caller's `if lut.is_set` in `ImagePlus.display_range` and not a line here.

    **This is the one place a plain `plane.min()` gives a different answer**, and the
    difference is not small — one NaN anywhere makes numpy's answer NaN, the scale NaN
    and every drawn pixel 0, so a float image with a single bad pixel would come up
    black. `docs/wayfinder/canvas-pixels-nan.tsv` has it at four NaN positions.

    An **all**-NaN plane leaves both at NaN, which is ij1's answer and not an error: the
    first loop never breaks, the seed never runs, and `create8BitImage` then draws 0
    everywhere through `java_int`'s NaN arm. Returned as NaN rather than raising, because
    a raise here would be PyFiji's rule and not ij1's.
    """
    # `java_float` and not the caller's dtype, here and in `to_display`: ij1's `pixels` is
    # a `float[]`, so both of these model a 32-bit array whatever they are handed. Inert on
    # every real plane — `image_plus.DTYPE[GRAY32]` is `np.float32`, so no caller in the
    # tree can reach it — and kept rather than dropped because it is the one line that
    # says GRAY32 is 32 bits. Driven directly in
    # `test_the_two_float_entry_points_model_a_float_array_and_not_a_double_one`, where a
    # `1e300` handed in as float64 comes back as the infinity Java would store.
    a = java_float(plane)
    finite = a[~np.isnan(a)]
    if finite.size == 0:
        return float("nan"), float("nan")
    # `finite[argmin]`/`finite[argmax]` and not `finite.min()`/`finite.max()` — the strict
    # comparison and its signed-zero consequence are in the docstring.
    return float(finite[np.argmin(finite)]), float(finite[np.argmax(finite)])


def to_display(plane, dmin, dmax):
    """`FloatProcessor.create8BitImage(false)`, FloatProcessor.java:190-207, verbatim:

        double scale = 255.0/(max2-min2);
        int maxValue = thresholding?254:255;
        for (int i=0; i<size; i++) {
            value = pixels[i]-min2;
            if (value<0.0) value=0.0;
            ivalue = (int)(value*scale+0.5);
            if (ivalue>maxValue) ivalue = maxValue;
            pixels8[i] = (byte)ivalue;
        }

    Every step in ij1's order, because two of them commute the wrong way round:

      * the **clamp at zero happens before the scaling**, so under an inverted range a
        value below `min` draws 0 rather than wrapping;
      * `value < 0.0` is **false for NaN**, so a NaN passes the clamp untouched and it is
        `java_int` that decides what it draws — 0.

    `scale` divides by zero when `max == min`, which Java answers with an infinity rather
    than an error. `0.0 * Infinity` is NaN, so a pixel *at* the collapsed range draws 0
    while one above it draws 255: measured at `(5, 5)` in the sweep, where 3.125 gives 0
    and 10.0 gives 255. Reproduced with the same arithmetic under
    `np.errstate(invalid="ignore", divide="ignore")` rather than special-cased, so the
    answer comes from IEEE-754 here as it does there.
    """
    # float32 in, float64 out — the widening `value = pixels[i]-min2` does, where `value`
    # is a `double`. See `find_min_and_max` on why the narrowing is here at all.
    a = java_float(plane).astype(np.float64)
    # `np.float64` and not Python's float: `255.0 / 0.0` raises in Python where Java
    # answers `Infinity`, and the collapsed range is a case ij1 reaches.
    dmin, dmax = np.float64(dmin), np.float64(dmax)
    with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
        scale = np.float64(255.0) / (dmax - dmin)        # :198
        value = a - dmin                                 # :201
        value = np.where(value < 0.0, 0.0, value)        # :202 — false for NaN
        ivalue = java_int(value * scale + 0.5)           # :203
    ivalue = np.where(ivalue > MAX_VALUE, MAX_VALUE, ivalue)   # :204 — no lower bound
    return (ivalue & 0xFF).astype(np.uint8)              # :205 — `(byte)`, so it wraps


def copy_bits(dst, src, xloc, yloc, mode):
    """`FloatProcessor.copyBits`, FloatProcessor.java:437-442 — **two lines and no branch**.

        ip = ip.convertToFloat();
        new FloatBlitter(this).copyBits(ip, xloc, yloc, mode);

    No `temporaryFloat`: the destination is already float, so MULTIPLY and DIVIDE take the
    same route as the other thirteen modes. The two integer processors need that branch
    precisely because they do not.

    **`convertToFloat()` is the unscaled conversion** (`ImageProcessor.java:2494-2497`
    passes `doScaling=false`) *and* the calibrated one — it is the only `convertTo*` that
    takes the calibration table. So a 32-bit destination reads its source's raw values,
    and a signed-16-bit source arrives shifted by -32768.

    The imports are inside the call because ij1's classes reference each other in a cycle
    Python's module graph cannot: `blitter` needs this module's `java_int` and
    `java_float`, and `type_converter` — which `image_processor` reaches — needs its
    `to_display`. The same shape `image_plus.display_range` uses for this module.
    """
    from pyfiji.ij1 import blitter, image_processor

    # `image_processor.convert_to_float` and not `type_converter`'s: `convertToFloat()`
    # is `ImageProcessor`'s method (`ImageProcessor.java:2491-2497`) and it is what fixes
    # both the `doScaling=false` and the `cTable` this conversion is given.
    converted = image_processor.convert_to_float(src)                        # :440
    blitter.float_blit(dst.pixels, converted.pixels, xloc, yloc, mode)       # :441
    return dst


def noise(pixels, standard_deviation, roi=None):
    """noise, FloatProcessor.java:741-756 — **no rejection loop, because nothing is out of
    range**.

        float RandomBrightness = (float)(rnd.nextGaussian()*standardDeviation);
        pixels[i] = pixels[i] + RandomBrightness;
        …
        resetMinAndMax();

    The byte and short versions redraw until the sum fits; a float has no bound, so this is
    one draw per pixel and the answer can be anything. Two consequences worth naming.

    * **The stream advances exactly `width*height` times**, where the byte version's advance
      is data dependent. So the same seed feeding an 8-bit and a 32-bit fill of the same size
      leaves the shared generator in *different* places, and a reference that seeded once and
      swept both would compare the second against a state it never predicted. #93's reference
      seeds every row for this reason.
    * **The cast is to `float` before the add, and the add is float32.**
      `(float)(gaussian*sd)` rounds the double product to single precision and *then* adds it
      to a float pixel, which is a different answer from adding in double and rounding once —
      #88's caution about reading the type of every subexpression, in its smallest form.
      `java_float` is that narrowing.

    `resetMinAndMax()` at `:755` is the reason `createFloatImage` guards its own
    `setMinAndMax(0.0, 1.0)` with `if (fill!=FILL_NOISE)` (`:353-354`): a noise fill keeps the
    range it just scanned, and every other fill is pinned to 0..1. So this returned range is
    the one case where a float new image reports its own pixels — measured, the reference's
    `bd=32 fill=NOISE` rows carry ranges like `-2.0202746391296387/2.2163100242614746` where
    every other 32-bit row is `0/1`.

    **`roi` arrived with [#427](https://github.com/aseeber/PyFiji/issues/427)**, and on this
    class it does something the other two cannot: because the draw count is exactly one per
    pixel here, a rectangle changes the stream's advance by a number the *caller* can
    predict — `w*h` — where an 8-bit rectangle's advance still depends on its pixels.
    """
    # The import is inside the call for the reason `copy_bits`' is: `image_processor` reaches
    # `type_converter`, which imports this module for `to_display`.
    from pyfiji.ij1 import image_processor

    rnd = image_processor._reseed()                       # :742-746
    out = np.array(pixels, dtype=np.float32, copy=True)
    height, width = out.shape
    x, y, w, h = ((0, 0, width, height) if roi is None
                  else tuple(int(v) for v in roi))
    for row in range(y, y + h):                           # :747
        for column in range(x, x + w):                    # :749
            brightness = java_float(rnd.next_gaussian() * standard_deviation)   # :750
            out[row, column] = java_float(out[row, column] + brightness)        # :751
    # `find_min_and_max` takes the pixels rather than a `Plane` — see its own signature — so
    # `resetMinAndMax`'s scan is that function and not a second one beside it.
    return out, find_min_and_max(out)                     # :755


def downsize(fp, dst_width: int, dst_height: int, rect=None, method: int = 0):
    """`downsize(int,int,String)`, FloatProcessor.java:954-969 — package-private, one caller.

        FloatProcessor ip2 = this;
        if (dstWidth<roiWidth) {                                //downsizing in x
            ip2 = ip2.downsize1D(dstWidth, roiHeight, true);
            ip2.setRoi(0, 0, dstWidth, roiHeight);              //prepare roi for resizing in y
        }
        if (dstHeight<roiHeight)                                //downsizing in y
            ip2 = ip2.downsize1D(ip2.getRoi().width, dstHeight, false);
        if (ip2.getWidth()!=dstWidth || ip2.getHeight()!=dstHeight)
            ip2 = (FloatProcessor)ip2.resize(dstWidth, dstHeight);  //do any upsizing if required
        return ip2;

    **Two independent tests and a third that cleans up after them**, which is how one method
    handles shrink-in-x-grow-in-y: neither `if` fires for the growing axis and the final
    `resize` does that half with the ordinary interpolating gather. So a downsize can end in
    a `resize`, and with `BICUBIC` that is the one arm `image_processor.resize` refuses.

    **`ip2 = this` means the no-op case returns the caller's own processor**, not a copy —
    reachable only when neither axis shrinks, which `resize_averaging`'s guard has already
    excluded. Left as ij1 has it: a caller that got its own array back would see writes.

    `msg` is the status string (`:956-963`), which is `IJ.show_status` here and is the
    caller's; nothing else in the method reads it.

    The ROI travels as a parameter because `Plane` has none — `image_processor.set_roi`'s
    arrangement — so the `setRoi(0,0,dstWidth,roiHeight)` at `:960` is an assignment to the
    local `rect` below rather than to the intermediate processor.
    """
    from pyfiji.ij1 import image_processor

    x, y, roi_width, roi_height = image_processor.set_roi(fp, rect)
    ip2 = fp
    if dst_width < roi_width:                                   # :958
        ip2 = _downsize_1d(ip2, dst_width, roi_height, True, (x, y, roi_width, roi_height),
                           method)
        x, y, roi_width, roi_height = 0, 0, dst_width, roi_height                # :960
    if dst_height < roi_height:                                 # :964-965
        ip2 = _downsize_1d(ip2, roi_width, dst_height, False,
                           (x, y, roi_width, roi_height), method)
        x, y, roi_width, roi_height = 0, 0, roi_width, dst_height
    if ip2.width != dst_width or ip2.height != dst_height:      # :966
        ip2 = image_processor.resize(ip2, dst_width, dst_height,                 # :967
                                     (x, y, roi_width, roi_height), method)
    return ip2


def _downsize_1d(fp, dst_width: int, dst_height: int, x_direction: bool, rect, method: int):
    """`downsize1D(int,int,boolean)`, FloatProcessor.java:972-996 — the scatter.

        for (int srcLine=srcLine0, dstLine=0; dstLine<dstLines; srcLine++,dstLine++) {
            int dstLineOffset = dstLine * dstLineInc;
            int tablePointer = 0;
            for (int srcPoint=dt.srcStart, p=srcPoint*srcPointInc+srcLine*srcLineInc;
                 srcPoint<=dt.srcEnd; srcPoint++, p+=srcPointInc) {
                float v = pixels[p];
                for (int i=0; i<dt.kernelSize; i++, tablePointer++)
                    pixels2[dstLineOffset+dt.indices[tablePointer]*dstPointInc]
                        += v * dt.weights[tablePointer];
            }
        }

    **One method for both axes, by swapping four increments** (`:973-978`), which is why the
    y pass needs no transpose and no second table. Written here as one loop over the flat
    table with the *lines* vectorised, so the additions a given output pixel sees arrive in
    ij1's own order — increasing source point, then increasing kernel slot. That order is
    the arithmetic and not a detail: **the accumulator is a `float`**, so summing the four
    bicubic terms in another order gives another answer, and `binner._accumulate` is where
    this project last had to say so.

    `pixels2` starts at zero from `createProcessor` and every term is added into it, which is
    what makes this a scatter rather than a gather and what makes the unused table slots
    (weight 0, index 0) harmless.

    **`srcLine0` is the ROI's origin along the *other* axis** (`:977`), so a downsize of a
    selection reads the selection's rows and writes them from row 0 of the output.
    """
    from pyfiji.ij1 import downsize_table, image_processor

    x, y, roi_width, roi_height = rect
    if x_direction:                                             # :979-981
        table = downsize_table.DownsizeTable(fp.width, x, roi_width, dst_width, method)
    else:
        table = downsize_table.DownsizeTable(fp.height, y, roi_height, dst_height, method)
    out = fp.create_processor(dst_width, dst_height)             # :982
    source = fp.pixels
    destination = out.pixels
    src_line0 = y if x_direction else x                          # :977
    dst_lines = dst_height if x_direction else dst_width         # :978
    lines = slice(src_line0, src_line0 + dst_lines)
    # **`errstate` and not a guard**, the same arrangement `image_processor._interpolated_pixels`
    # has. A downsize kernel has weights of exactly zero at its ends, so an infinity in the
    # source makes `inf * 0.0` — NaN in Java too, and computed there in silence. numpy's warning
    # is about an answer ij1 also produces, so the warning is numpy's and not ij1's.
    # `montage-reference.tsv`'s `f6` specimen is the first input in this tree to carry an
    # infinity into this loop ([#374](https://github.com/aseeber/PyFiji/issues/374)).
    with np.errstate(invalid="ignore"):
        for pointer in range(len(table.indices)):
            src_point = table.src_start + pointer // table.kernel_size
            index = int(table.indices[pointer])
            weight = table.weights[pointer]
            if x_direction:
                destination[:, index] += source[lines, src_point] * weight
            else:
                destination[index, :] += source[src_point, lines] * weight
    return out
