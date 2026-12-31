"""TRANSCRIPTION — `java.lang.StrictMath.log`, which is fdlibm's `__ieee754_log`.

Copyright (C) 1993 by Sun Microsystems, Inc. All rights reserved.

Developed at SunSoft, a Sun Microsystems, Inc. business.
Permission to use, copy, modify, and distribute this
software is freely granted, provided that this notice
is preserved.

The third module here whose target is another implementation rather than ij1 —
[ADR 0015](../../../docs/adr/0015-evidence-for-another-implementation.md) — and the only one
of the three whose target is a **published algorithm** rather than a black box. That
distinction is the whole reason this file exists instead of a declared divergence.

WHY IT EXISTS: FOUR BIT PATTERNS OUT OF 132
===========================================

`java_random.next_gaussian` ends in `StrictMath.sqrt(-2 * StrictMath.log(s) / s)`. `sqrt` is
required by IEEE 754 to be correctly rounded, so Python's agrees by construction. `log` is not:
`StrictMath`'s contract is that its results must match **fdlibm**, and Python's `math.log` is
whatever the platform's libm does.

A first draft used `math.log`, and #93's reference caught it: of the 132 gaussian bit patterns
in `docs/wayfinder/new-image-reference.tsv`'s `random` group, **128 agreed and 4 did not** —
seed 0's ninth and tenth, seed 42's first and second. Both disagreements are a *pair*, which is
the tell: `next_gaussian` computes two values from one `multiplier`, so a wrong `log` moves both
and a wrong `v1`/`v2` would move one. One was off by **2** ulps, so a one-ulp tolerance would
not have covered it either — and a tolerance is the wrong instrument regardless, because
`ByteProcessor.noise` rounds the gaussian to an integer and a rounded value is either right or
wrong.

So the choice was a divergence excused by a rule over four rows, or fdlibm. fdlibm is *specified*
— `StrictMath`'s javadoc requires exactly these algorithms — so transcribing it is following a
specification and not modelling a library, which is the line
[CONTEXT.md](../../../CONTEXT.md)'s ninth caution draws. It also removes the platform from the
answer: with this in place, a machine whose libm disagrees changes nothing.

WHY IT REPRODUCES EXACTLY
=========================

Every operation below is a `+`, `-`, `*` or `/` on IEEE doubles, and both languages round those
correctly per IEEE 754 — so a faithful transcription of the *sequence* is bit-exact by
construction rather than by luck. The two things that could break that, and do not:

* **No compiler is allowed to reassociate.** fdlibm's parenthesisation is load-bearing
  (`dk*ln2_hi-((hfsq-(s*(hfsq+R)+dk*ln2_lo))-f)` is not `dk*ln2_hi-hfsq+…`), and it is
  preserved here character for character.
* **No extended precision.** Python has no x87 80-bit intermediates to worry about; every
  Python float is a double and every result is stored as one.

`test_new_image.py` asserts all 132 patterns, so the claim is checked rather than argued.

WHAT IS HERE AND WHAT IS NOT
============================

`log` only. `sqrt` is IEEE-exact so `math.sqrt` *is* `StrictMath.sqrt`, and nothing else in
PyFiji reaches `StrictMath` yet — `ij1`'s other transcriptions use `Math.*`, which the JLS
permits to be within 1 ulp of the true result and which HotSpot answers with intrinsics rather
than fdlibm. **Those are a different question and this module is not the answer to it**: if a
`Math.log` ever decides a committed pixel, the fix is a measurement of `Math.log`, not a
substitution of this. Written down here because the names are one word apart and the trap is
obvious in hindsight only.
"""
from __future__ import annotations

import struct

# fdlibm `e_log.c`'s own constants, with its own hex comments so each can be checked against
# the source at a glance. `ln2_hi + ln2_lo` is ln 2 to about 107 bits.
_LN2_HI = 6.93147180369123816490e-01   # 3fe62e42 fee00000
_LN2_LO = 1.90821492927058770002e-10   # 3dea39ef 35793c76
_TWO54 = 1.80143985094819840000e+16    # 43500000 00000000
_LG1 = 6.666666666666735130e-01        # 3FE55555 55555593
_LG2 = 3.999999999940941908e-01        # 3FD99999 9997FA04
_LG3 = 2.857142874366239149e-01        # 3FD24924 94229359
_LG4 = 2.222219843214978396e-01        # 3FCC71C5 1D8E78AF
_LG5 = 1.818357216161805012e-01        # 3FC74664 96CB03DE
_LG6 = 1.531383769920937332e-01        # 3FC39A09 D078C69F
_LG7 = 1.479819860511658591e-01        # 3FC2F112 DF3E5244


def _hi_lo(x: float) -> tuple[int, int]:
    """fdlibm's `__HI(x)` and `__LO(x)` — the two 32-bit halves of a double.

    `__HI` is **signed**, because `e_log.c` tests `hx < 0x00100000` and `hx < 0` on it and both
    of those are int comparisons. `__LO` is unsigned (`unsigned lx`).
    """
    bits = struct.unpack("<Q", struct.pack("<d", x))[0]
    hi = bits >> 32
    return (hi - (1 << 32) if hi >= (1 << 31) else hi), bits & 0xFFFFFFFF


def _with_hi(x: float, hi: int) -> float:
    """fdlibm's `__HI(x) = …` assignment — a store into the high word, low word untouched."""
    bits = struct.unpack("<Q", struct.pack("<d", x))[0]
    return struct.unpack("<d", struct.pack("<Q", ((hi & 0xFFFFFFFF) << 32)
                                                | (bits & 0xFFFFFFFF)))[0]


def log(x: float) -> float:
    """`StrictMath.log(double)` — fdlibm `__ieee754_log`, transcribed line for line.

    The method: write `x = 2**k * (1+f)` with `f` in `[sqrt(2)/2-1, sqrt(2)-1]`, then use

        log(1+f) = k*ln2 + s*(2 + R(z))    where s = f/(2+f), z = s*s

    with `R` a degree-14 minimax polynomial in `z`. Two branches beyond that: `|f| < 2**-20`
    takes a short series, and `i>0` versus `i<=0` picks between two algebraically equal
    groupings that differ in their rounding — which is why both are transcribed rather than
    collapsed. `i` and `j` are the two ends of the interval test, `or`-ed together so one sign
    test answers both.

    The special cases are ij1-unreachable here — `noise` only ever asks for `log(s)` with
    `0 < s < 1` — but they are three lines and a caller with a bad `s` should get Java's answer
    rather than Python's exception. `log(0)` is `-inf`, `log(-x)` is NaN, and a NaN or infinity
    passes straight through `x+x`.
    """
    hx, lx = _hi_lo(x)
    k = 0
    if hx < 0x00100000:                              # x < 2**-1022
        if ((hx & 0x7FFFFFFF) | lx) == 0:
            return float("-inf")                     # log(+-0) = -two54/zero
        if hx < 0:
            return float("nan")                      # log(-#) = (x-x)/zero
        k -= 54                                      # subnormal: scale up and pay for it in k
        x = x * _TWO54
        hx, lx = _hi_lo(x)
    if hx >= 0x7FF00000:
        return x + x                                 # +inf and NaN pass through
    k += (hx >> 20) - 1023
    hx &= 0x000FFFFF
    # `+0x95f64` is `sqrt(2)/2`'s mantissa rounded — the test for which side of sqrt(2) the
    # mantissa falls on, done on the exponent bit it produces.
    i = (hx + 0x95F64) & 0x100000
    x = _with_hi(x, hx | (i ^ 0x3FF00000))           # normalise x or x/2
    k += i >> 20
    f = x - 1.0
    if (0x000FFFFF & (2 + hx)) < 3:                  # |f| < 2**-20
        if f == 0.0:
            if k == 0:
                return 0.0
            dk = float(k)
            return dk * _LN2_HI + dk * _LN2_LO
        r = f * f * (0.5 - 0.33333333333333333 * f)
        if k == 0:
            return f - r
        dk = float(k)
        return dk * _LN2_HI - ((r - dk * _LN2_LO) - f)
    s = f / (2.0 + f)
    dk = float(k)
    z = s * s
    i = hx - 0x6147A
    w = z * z
    j = 0x6B851 - hx
    t1 = w * (_LG2 + w * (_LG4 + w * _LG6))
    t2 = z * (_LG1 + w * (_LG3 + w * (_LG5 + w * _LG7)))
    i |= j
    r = t2 + t1
    if i > 0:
        hfsq = 0.5 * f * f
        if k == 0:
            return f - (hfsq - s * (hfsq + r))
        return dk * _LN2_HI - ((hfsq - (s * (hfsq + r) + dk * _LN2_LO)) - f)
    if k == 0:
        return f - s * (f - r)
    return dk * _LN2_HI - ((s * (f - r) - dk * _LN2_LO) - f)
