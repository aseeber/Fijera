"""TRANSCRIPTION — `java.util.Random`, which is **not an ij1 class**.

The second module here whose target is another implementation rather than ij1, after
`ij1/awt_image.py` — so [ADR 0015](../../../docs/adr/0015-evidence-for-another-implementation.md)
governs it, and its evidence bar is the same: the answer has to come out of the *other*
implementation and be diffed, never modelled. `docs/wayfinder/new-image-reference.tsv`'s
`random` group is that diff, and it records the stream as raw IEEE **bit patterns** rather than
as printed doubles, because the question this module exists to answer is whether the last bit
agrees.

WHY ij1 NEEDS IT
================

`NewImage`'s `Noise` fill is `ImageProcessor.noise(sd)`, and every one of the four
implementations is

    if (rnd==null) rnd = new Random();          ByteProcessor.java:873-874
    if (!Double.isNaN(seed)) rnd.setSeed((int)seed);              :875-876
    seed = Double.NaN;                                           :877

over a **static** `Random` (`ImageProcessor.java:117`) and a **static** `seed`
(`setRandomSeed`, `:2948-2950`). So `Process ▸ Noise ▸ Add Specified Noise...`, `Filters3D`'s
random arms and `File ▸ New ▸ Image...`'s `Noise` fill all draw from one stream, and one
`setRandomSeed` makes the next `noise` call — and only the next — reproducible.

That is what lets #93's reference compare a noisy image **pixel for pixel** instead of
statistically. The price is this module: without it the noise fills would have to be excused by
a rule over their own data, and a fill nobody can diff is a fill nobody can transcribe.

THE SEED IS ONE-SHOT AND SHARED, WHICH IS TWO FACTS
===================================================

`seed = Double.NaN` on the line after the reseed means a second `noise` call **continues** the
stream rather than repeating it — measured, in the reference's `noise` group: an 8-bit
three-slice `FILL_NOISE` stack at seed 1234 has slice 1 identical to the one-slice case's and
slices 2 and 3 different from it and from each other. And `rnd` being static means a call from
anywhere else moves it, so the seed is a property of the *session* rather than of a call.
`ImageProcessor.set_random_seed` in `image_processor` is the door; the state lives here.

WHAT IS TRANSCRIBED, AND WHERE THE SPECIFICATION IS
===================================================

`java.util.Random`'s arithmetic is **specified** in its own javadoc rather than being an
implementation detail — the 48-bit LCG, `next(int)`, `nextDouble`'s two draws and
`nextGaussian`'s polar method are all written down as the algorithms an implementation must
use. That is a much better position than `awt_image`'s, where the JDK's decoders specify
nothing; it means a disagreement here is a bug in this file and not a difference of opinion
between two libraries.

    next(bits)      seed = (seed * 0x5DEECE66D + 0xB) & ((1<<48)-1)
                    return (int)(seed >>> (48 - bits))
    nextDouble()    (((long)next(26) << 27) + next(27)) * 2**-53
    nextInt()       next(32)
    nextInt(bound)  one arm for a power of two, one modulo arm with a retry loop
    nextGaussian()  Marsaglia polar, caching the pair's second value

**`nextInt(int)` arrived with [#432](https://github.com/aseeber/PyFiji/issues/432)** and it is
the first method here with a branch in it. `Process ▸ Noise ▸ Salt and Pepper` is the row that
needed it (`salt_and_pepper.SaltAndPepper.rand`), and the bound it passes is a *selection's
width or height* — so which of the two arms runs is decided by whether the user's rectangle
happens to be a power of two wide. The reference's `nextint` group is fourteen bounds across
five seeds, which is what makes that a measurement rather than a reading of the javadoc.

**One term is not `Random`'s at all and it is the one that cost a module.** `nextGaussian` ends
in `StrictMath.sqrt(-2 * StrictMath.log(s) / s)`. `sqrt` is required by IEEE 754 to be correctly
rounded, so Python's agrees by construction; `StrictMath.log` is **fdlibm**, and Python's
`math.log` is the platform libm. The reference dumps 12 gaussians for each of eleven seeds as
raw bit patterns, and against `math.log` **128 of the 132 agreed** — the four that did not being
two *pairs*, one of them off by 2 ulps. So `strict_math.log` transcribes fdlibm's own algorithm,
which `StrictMath`'s contract specifies, and all 132 agree. See that module for why the
transcription is bit-exact by construction rather than by luck.

`setSeed` **clears the cached second gaussian**, which is the fact a transcription is most
likely to drop: `haveNextNextGaussian = false` is in `setSeed`'s body, so a reseed between two
`nextGaussian` calls discards the pair's partner. The reference has a row for exactly that
(`door=setSeed clears the pair`), because every other row agrees whether or not the flag is
cleared.

NOT A DROP-IN FOR `random.Random`
=================================

Python's own `random` module is a Mersenne Twister and its `gauss` is a different algorithm; it
cannot be configured into this. `numpy.random` cannot either. There is no knob to look for —
this is the shape #38's caution warns about from the other side, where the library really has
no setting and the reimplementation is the only route.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import strict_math

#: `java.util.Random`'s three constants (`Random.java`'s `multiplier`, `addend`, `mask`). The
#: mask is 48 bits, which is why the state is not a full long.
MULTIPLIER = 0x5DEECE66D
ADDEND = 0xB
MASK = (1 << 48) - 1

#: `1.0 / (1L << 53)`, `nextDouble`'s scale. Exact in binary, so the multiply is exact.
DOUBLE_UNIT = 2.0 ** -53

#: `java.util.Random.BadBound` — the message `nextInt(int)` refuses with. Transcribed as the
#: string rather than paraphrased, because it is a **cell** of
#: `docs/wayfinder/salt-and-pepper-reference.tsv`: the reference records the exception ij1's
#: JDK threw, and a reworded message would disagree with it for no reason anybody could read.
BAD_BOUND = "bound must be positive"


def _to_signed32(value: int) -> int:
    """A Java `int` out of the unsigned bits `next` shifts down.

    `next(32)` returns `(int)(seed >>> 16)`, and Java's `int` is signed — so the top bit is a
    sign and not a magnitude. Only `nextInt` and the callers that want 32 bits can see this;
    `nextDouble`'s 26 and 27 bit draws are always non-negative.
    """
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value >= (1 << 31) else value


class Random:
    """`java.util.Random`, seedable and re-seedable.

    Constructed **without** a seed the state is arbitrary, exactly as
    `new Random()` is — and `noise` relies on that: an unseeded fill is not reproducible, which
    the reference proves with a two-row control (`note=unseeded control`). PyFiji's arbitrary
    state comes from `os.urandom` rather than from ij1's `seedUniquifier ^ nanoTime`, because
    the *only* thing either has to be is unpredictable, and reproducing a scrambler nothing can
    observe would be a transcription of noise.
    """

    __slots__ = ("_have_next_gaussian", "_next_gaussian", "_seed")

    def __init__(self, seed: int | None = None) -> None:
        if seed is None:
            import os
            seed = int.from_bytes(os.urandom(8), "big", signed=True)
        self.set_seed(seed)

    def set_seed(self, seed: int) -> None:
        """`setSeed(long)` — scramble, mask, **and clear the cached gaussian**.

            this.seed = (seed ^ multiplier) & mask;
            haveNextNextGaussian = false;

        The third line is the one worth a test of its own: with it, a reseed between two
        `nextGaussian` calls throws the pair's second value away, and without it the second call
        returns a number computed from the *old* seed. Every row of the reference's `random`
        group agrees either way, because each starts from a fresh reseed; the
        `setSeed clears the pair` row is the one that does not.

        `noise` reaches this as `rnd.setSeed((int)seed)` (`ByteProcessor.java:876`), so the
        value is narrowed to a Java `int` **by the caller** — see
        `image_processor.set_random_seed`, which is where that cast lives.
        """
        # Java's `^` is over a 64-bit signed long; masking to 48 bits afterwards makes the
        # sign irrelevant, but the xor itself has to see the two's-complement pattern.
        self._seed = ((seed & 0xFFFFFFFFFFFFFFFF) ^ MULTIPLIER) & MASK
        self._next_gaussian = 0.0
        self._have_next_gaussian = False

    def next(self, bits: int) -> int:
        """`next(int bits)`, the LCG step every other method is built on.

            seed = (seed * multiplier + addend) & mask;
            return (int)(seed >>> (48 - bits));
        """
        seed = self._seed = (self._seed * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF
        val = seed >> (48 - bits)
        # `_to_signed32` inlined: bits <= 32 so val < 2**32 and only the sign fold remains.
        return val - 0x100000000 if val >= 0x80000000 else val

    def next_int(self) -> int:
        """`nextInt()` — `next(32)`, so the answer spans the whole signed range."""
        # `next(32)` inlined (same LCG step, 32-bit sign fold); bypasses a `next` override.
        seed = self._seed = (self._seed * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF
        val = seed >> 16
        return val - 0x100000000 if val >= 0x80000000 else val

    def next_int_bound(self, bound: int) -> int:
        """`nextInt(int bound)` — **two arms and a retry loop**, and the bound picks the arm.

            if (bound <= 0) throw new IllegalArgumentException("bound must be positive");
            int r = next(31);
            int m = bound - 1;
            if ((bound & m) == 0)                       // a power of two
                r = (int)((bound * (long)r) >> 31);
            else
                for (int u = r; u - (r = u % bound) + m < 0; u = next(31))
                    ;
            return r;

        A second name rather than a default argument, because Java has two *methods* here and
        `byte_processor.threshold`/`threshold_two` is this tree's precedent for that shape:
        one overload per function, named by what distinguishes it, so a citation resolves to
        one body.

        Three things are load-bearing and only one of them shows in a typical answer.

        * **The power-of-two arm is not `% bound`.** `(bound * (long)r) >> 31` takes the
          *high* bits of the draw where the modulo takes the low ones, so the two arms give
          different numbers from the same stream — `nextInt(16)` and `nextInt(17)` on one
          seed disagree about far more than the range. The `(int)` cast is an identity here
          and provably so: `(bound & (bound-1)) == 0` with `bound > 0` bounds it at `2**30`,
          the product at `2**61`, and the shifted result below `2**30`.
        * **The retry loop is an overflow test, and Python has no overflow.** `u - r + m` is
          evaluated as a signed 32-bit `int`; it goes negative exactly when `u` fell in the
          incomplete final block of `[0, 2**31)`, which is `2**31 % bound` values wide. Write
          it without `_to_signed32` and the loop never runs, the draw count silently changes,
          and every bound small enough to matter still agrees — which is why the reference
          carries `1073741825` (`2**30 + 1`, about half its draws rejected) beside
          `2147483647` (exactly one value in the region, so the loop is unreachable).
        * **A rejected draw still consumed one.** The stream advances whether or not the
          value is handed back, so a transcription that skipped the retry desynchronises
          everything after it. `salt-and-pepper-reference.tsv`'s `rng` column is the 48 bits
          that catch that.

        The refusal is `ValueError`, which is this tree's stand-in for Java's
        `IllegalArgumentException` (`tools/duplicator_survey._java_name`), and the message is
        ij1's JDK's own string so the two sides' `note` cells compare directly.
        """
        if bound <= 0:
            raise ValueError(BAD_BOUND)
        # Hot path (salt-and-pepper): the LCG step of `next(31)` is inlined, with the same
        # multiplier/addend/mask as `MULTIPLIER`/`ADDEND`/`MASK`. This bypasses a subclass
        # overriding `next`; none exists in `src/`. `next(31)` is always < 2**31, so no sign fold.
        seed = (self._seed * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF
        u = seed >> 17
        m = bound - 1
        if (bound & m) == 0:                      # a power of two
            self._seed = seed
            return (bound * u) >> 31
        while True:
            r = u % bound
            # `u - r + m` lies in [0, 2**32), so `< 0` as a Java int is bit 31 being set.
            if not ((u - r + m) & 0x80000000):
                self._seed = seed
                return r
            seed = (seed * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF
            u = seed >> 17

    def next_double(self) -> float:
        """`nextDouble()` — **two** draws, 26 bits then 27.

            return (((long)next(26) << 27) + next(27)) * DOUBLE_UNIT;

        Both draws are non-negative (26 and 27 bits of a 48-bit state), so the shift and the add
        are exact in Python's arbitrary-precision int and the single multiply by `2**-53` is the
        only rounding — and it is exact too, because the numerator is a 53-bit integer.

        The *pair* of draws is the part a transcription gets wrong: one draw of 53 bits would
        give a plausible uniform double from the same stream and desynchronise everything after
        it.
        """
        # Both `next` steps inlined: 26 then 27 bits, always non-negative so no sign fold.
        seed = (self._seed * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF
        hi = seed >> 22
        seed = self._seed = (seed * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF
        return ((hi << 27) + (seed >> 21)) * DOUBLE_UNIT

    def next_gaussian(self) -> float:
        """`nextGaussian()` — Marsaglia's polar method, and it hands out **two at a time**.

            if (haveNextNextGaussian) {
                haveNextNextGaussian = false;
                return nextNextGaussian;
            } else {
                double v1, v2, s;
                do {
                    v1 = 2 * nextDouble() - 1;
                    v2 = 2 * nextDouble() - 1;
                    s = v1 * v1 + v2 * v2;
                } while (s >= 1 || s == 0);
                double multiplier = StrictMath.sqrt(-2 * StrictMath.log(s)/s);
                nextNextGaussian = v2 * multiplier;
                haveNextNextGaussian = true;
                return v1 * multiplier;
            }

        Three things are load-bearing and none of them shows in a single value.

        * **The rejection loop consumes a variable number of draws.** `s >= 1` rejects about
          21% of pairs, so the number of `nextDouble` calls behind the *n*th gaussian is data
          dependent — which is why the reference dumps twelve per seed rather than one.
        * **The cache means the odd and even calls take different paths.** Call 1 computes a
          pair and returns `v1`; call 2 returns the stored `v2` and draws nothing. A
          transcription that recomputed every time would agree on every odd call.
        * **`StrictMath.log` is fdlibm and Python's `math.log` is not.** `strict_math.log` is
          why this agrees on all 132 of the reference's patterns where `math.log` agreed on 128;
          see the module docstring. `math.sqrt` needs no such treatment — IEEE 754 requires
          `sqrt` to be correctly rounded, so there is only one right answer and both give it.
        """
        if self._have_next_gaussian:
            self._have_next_gaussian = False
            return self._next_gaussian
        while True:
            v1 = 2 * self.next_double() - 1
            v2 = 2 * self.next_double() - 1
            s = v1 * v1 + v2 * v2
            if s < 1 and s != 0:
                break
        multiplier = math.sqrt(-2 * strict_math.log(s) / s)
        self._next_gaussian = v2 * multiplier
        self._have_next_gaussian = True
        return v1 * multiplier


def raw_state(rnd: Random) -> int:
    """`Random.seed`'s 48 bits, which `java.util.Random` exposes through nothing at all.

    A named door rather than a reach into `_seed`, because this **is** a measured observable:
    ij1's field is a `private final AtomicLong` and `tools/salt_and_pepper_reference.js` reads
    it by reflection into the `rng` column of every row it takes. The number says how many
    times the generator stepped, which is the one thing a picture cannot show — a pixel
    written twice looks like a pixel written once, and `nextInt`'s retry loop consumes a draw
    whose only trace is here.

    It is the state *after* the scramble `set_seed` applies, so it is not the seed a caller
    passed; comparing it across two implementations is comparing their positions in one
    stream.
    """
    return rnd._seed
