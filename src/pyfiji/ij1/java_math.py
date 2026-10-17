"""TRANSCRIPTION — the JLS arithmetic `ij.macro.Interpreter` performs and Python does not.

Not an ij1 class. This is `java_color.py`/`java_random.py`'s shelf: a JDK behaviour PyFiji
has to reproduce exactly, named for the runtime it belongs to so nobody looks for it in
ImageJ's source.

`Interpreter.getTerm:1606-1613` and `getFactor:1731` put **six** `(int)` casts and five
32-bit integer operators into the middle of a language whose only numeric type is `double`:

    case '&': getToken(); value = (int)value&(int)getFactor(); break;
    case SHIFT_LEFT: getToken(); value = (int)value<<(int)getFactor(); break;
    ...
    case '~': value = ~(int)getFactor(); break;

Every one of those differs from the Python spelling, and the differences are not edge cases
a macro has to be contrived to reach:

  * **`(int)` on a `double` saturates and never raises** (JLS 5.1.3). `int(1e18)` in Python
    is 1000000000000000000; in Java it is `Integer.MAX_VALUE`. The oracle's `cast_saturate`
    row is `v=1e18&-1`, and ij1 answers 2147483647.
  * **`(int)NaN` is 0**, where `int(float("nan"))` raises `ValueError`. `cast_nan` is
    `v=(0/0)&255` and ij1 answers 0, so a macro can reach this with no infinity in sight.
  * **Java's `<<` and `>>` mask the shift distance to its low 5 bits** (JLS 15.19), so
    `1<<33` is 2 and not 8589934592. `shift_wrap` is that row.
  * **The result wraps at 32 bits**: `1<<31` is -2147483648, which Python spells as a
    positive 2147483648 and keeps growing.
  * **`>>` is arithmetic**, so `-1>>1` is -1 rather than Python's -1 by accident and
    `java.lang.Integer`'s by rule — the two agree here and would not for `>>>`, which this
    language has no token for.
  * **`%` on doubles is `IEEEremainder`'s sign-of-the-dividend sibling**, not Python's
    sign-of-the-divisor `%`: ij1 answers -1 for `-10%3` and 1 for `10%-3`, where Python
    answers 2 and -2. `10%0` is NaN rather than a `ZeroDivisionError`.

Each bullet is a committed row of `docs/wayfinder/macro-reference.tsv`'s `expr` group, so
none of them is read off this docstring — `tools/macro_survey.py --compare` drives all six
through the port and against what ij1 answered.

[#578](https://github.com/aseeber/PyFiji/issues/578).
"""
from __future__ import annotations

import math

#: `java.lang.Integer.MIN_VALUE` / `MAX_VALUE`, which `(int)` saturates to.
INT_MIN = -2147483648
INT_MAX = 2147483647


def cast_int(value: float) -> int:
    """Java's `(int)` on a `double` — JLS 5.1.3, in its three cases.

    NaN is zero; anything at or past a bound is that bound; everything else is rounded
    toward zero. Python's `int()` is only the third of the three and raises on the first
    two.
    """
    if math.isnan(value):
        return 0
    if value >= INT_MAX:
        return INT_MAX
    if value <= INT_MIN:
        return INT_MIN
    return int(value)


def int32(value: int) -> int:
    """Wrap a Python int into Java's 32-bit two's-complement `int`.

    Every operator below ends here, because Java's arithmetic on `int` discards the
    overflow where Python's widens. `1<<31` is the shortest row that tells them apart.
    """
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def band(a: float, b: float) -> float:
    """`(int)a & (int)b`, as the `double` `getTerm` leaves on the stack."""
    return float(int32(cast_int(a) & cast_int(b)))


def bor(a: float, b: float) -> float:
    """`(int)a | (int)b`."""
    return float(int32(cast_int(a) | cast_int(b)))


def bxor(a: float, b: float) -> float:
    """`(int)a ^ (int)b`."""
    return float(int32(cast_int(a) ^ cast_int(b)))


def bnot(a: float) -> float:
    """`~(int)a`, `getFactor:1731`."""
    return float(int32(~cast_int(a)))


def shift_left(a: float, b: float) -> float:
    """`(int)a << (int)b`, with JLS 15.19's five-bit mask on the distance."""
    return float(int32(int32(cast_int(a)) << (cast_int(b) & 31)))


def shift_right(a: float, b: float) -> float:
    """`(int)a >> (int)b` — arithmetic, and masked the same way.

    Python's `>>` on a negative int is already arithmetic and already floors, so the only
    thing this adds to the bare operator is the mask and the wrap.
    """
    return float(int32(int32(cast_int(a)) >> (cast_int(b) & 31)))


def remainder(a: float, b: float) -> float:
    """Java's `%` on two `double`s — JLS 15.17.3, which is C's `fmod` and not Python's `%`.

    The sign follows the **dividend**, and a zero divisor is NaN rather than an error.
    `math.fmod` is the same operation; the guards are for the cases it raises on.
    """
    if math.isnan(a) or math.isnan(b) or math.isinf(a) or b == 0.0:
        return float("nan")
    if math.isinf(b):
        return a
    return math.fmod(a, b)


def double_string(d: float) -> str:
    """`Double.toString(double)` / Java's `"" + aDouble`, which is **not** Python's `repr`.

    Three callers make this load-bearing rather than cosmetic, and the first is the one
    that would be silently wrong:

      * **`Tokenizer.tryScientificNotation:218`** builds `"" + tokenValue` and hands the
        concatenation to `Double.parseDouble` (`:237`). So `1e3` is parsed as the *string*
        `"1.0" + "e3"`. A Python `repr` of `1.0` is also `"1.0"`, but a `repr` of `1e7` is
        `"10000000.0"` where Java writes `"1.0E7"` — and `:235`'s trailing-`.0` strip is
        written for Java's spelling.
      * **`Interpreter.toString:1567`** returns `"" + x` while evaluating, and
        **`getStringTerm:1534`/`:1547`** do the same for a non-integral function result.
      * `Symbol.toString` and `Variable.toString`, which the `tok` group's `s` cells carry.

    Java's rule (`Double.toString`'s contract): the shortest decimal that round-trips,
    written plainly when `1e-3 <= |d| < 1e7` and in `d.dddEn` form otherwise, always with
    at least one digit on each side of the point. Python's `repr` picks the same *digits*
    — both are shortest-round-trip — and a different *layout*, switching to exponent form
    at `1e16` and writing `1e+20` rather than `1.0E20`. So the digits come from `repr` and
    the layout is rebuilt here.
    """
    if math.isnan(d):
        return "NaN"
    if math.isinf(d):
        return "Infinity" if d > 0 else "-Infinity"
    sign = "-" if math.copysign(1.0, d) < 0 else ""
    a = abs(d)
    if a == 0.0:
        return sign + "0.0"
    digits, point = _shortest_digits(a)
    if 1e-3 <= a < 1e7:
        if point <= 0:
            return sign + "0." + "0" * (-point) + digits
        if point >= len(digits):
            return sign + digits + "0" * (point - len(digits)) + ".0"
        return sign + digits[:point] + "." + digits[point:]
    mantissa = digits[0] + "." + (digits[1:] or "0")
    return f"{sign}{mantissa}E{point - 1}"


def _shortest_digits(a: float) -> tuple[str, int]:
    """`a`'s shortest round-trip digits and where its decimal point sits.

    Returns `(digits, point)` with `a == 0.<digits> * 10**point` and no trailing zero in
    `digits`, which is what both of `double_string`'s layouts are written against. The
    strip is the part that matters: `Decimal(repr(1e10))` keeps eleven zeros, and
    `"1.00000000000E10"` is not what Java writes.
    """
    from decimal import Decimal

    _, raw, exponent = Decimal(repr(a)).as_tuple()
    digits = list(raw)
    while len(digits) > 1 and digits[-1] == 0:
        digits.pop()
        exponent += 1
    return "".join(str(n) for n in digits), len(digits) + exponent


def divide(a: float, b: float) -> float:
    """Java's `/` on two `double`s — JLS 15.17.2, where a zero divisor is a signed infinity.

    `0.0/0.0` is NaN. Python raises `ZeroDivisionError` for all three, and `div_zero`,
    `div_negzero` and `div_zerozero` are the rows that would catch it.
    """
    if b != 0.0:
        return a / b
    if a == 0.0 or math.isnan(a):
        return float("nan")
    return math.copysign(float("inf"), a) * math.copysign(1.0, b)
