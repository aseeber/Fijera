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
    nextGaussian()  Marsaglia polar, caching the pair's second value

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

    __slots__ = ("_seed", "_next_gaussian", "_have_next_gaussian")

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
        self._seed = (self._seed * MULTIPLIER + ADDEND) & MASK
        return _to_signed32(self._seed >> (48 - bits))

    def next_int(self) -> int:
        """`nextInt()` — `next(32)`, so the answer spans the whole signed range."""
        return self.next(32)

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
        return ((self.next(26) << 27) + self.next(27)) * DOUBLE_UNIT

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
