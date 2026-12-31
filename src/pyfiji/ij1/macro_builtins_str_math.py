"""TRANSCRIPTION — `ij/macro/Functions.java`'s string, math, list, wait, time, and IJ built-ins.

Batch 6 (`B6-1`) + Batch 15 (`B15-3`) extraction from `Functions.java` so `ij1/functions.py`
stays small at the dispatchers. Covers the sixteen built-in ids (`WAIT`, `MATH`, `GET_TIME`,
`LENGTH_OF`, `LAST_INDEX_OF`, `CHAR_CODE_AT`, `PARSE_FLOAT`, `MATCHES`, `TO_HEX`,
`TO_BINARY`, `FROM_CHAR_CODE`, `TO_STRING`, `REPLACE`, `STRING`, `LIST`, `IJ_CALL`),
delegating `matches` and `replace` back to `Functions.matches` / `Functions.replace` which
already served string members.
"""
from __future__ import annotations

import decimal
import hashlib
import math
import os
import re
import time
from pathlib import Path

from pyfiji.ij1 import java_math, macro_constants as mc
from pyfiji.ij1.variable import Variable


def _jsin(v: float) -> float:
    return math.sin(v) if math.isfinite(v) else math.nan


def _jcos(v: float) -> float:
    return math.cos(v) if math.isfinite(v) else math.nan


def _jtan(v: float) -> float:
    return math.tan(v) if math.isfinite(v) else math.nan


def _jfloor(v: float) -> float:
    """`Math.floor` preserves negative zero, which Python's integer result loses."""
    if v == 0.0 or not math.isfinite(v):
        return float(v)
    return float(math.floor(v))


def _jceil(v: float) -> float:
    """Preserve the input sign when the ceiling is zero, including integer loop counters."""
    return math.copysign(math.ceil(v), v) if math.isfinite(v) else v


def _jpow(a: float, b: float) -> float:
    """`Math.pow` — total where Python's `math.pow` raises."""
    if math.isnan(b) or (math.isinf(b) and abs(a) == 1.0):
        return math.nan
    try:
        return math.pow(a, b)
    except (ValueError, OverflowError):
        if a < 0.0 and math.isfinite(b) and not float(b).is_integer():
            return math.nan
        # Both overflow and a zero base raised to a negative exponent can
        # produce an infinity. Only odd integer powers preserve the sign.
        is_odd_int = math.isfinite(b) and float(b).is_integer() and (abs(b) % 2.0 == 1.0)
        return math.copysign(math.inf, a) if is_odd_int else math.inf


def _jmin(a: float, b: float) -> float:
    """`Math.min` — propagates NaN regardless of argument order."""
    if math.isnan(a) or math.isnan(b):
        return float("nan")
    if a == b == 0.0:
        return -0.0 if math.copysign(1.0, a) < 0.0 else float(b)
    return float(min(a, b))


def _jmax(a: float, b: float) -> float:
    """`Math.max` — propagates NaN regardless of argument order."""
    if math.isnan(a) or math.isnan(b):
        return float("nan")
    if a == b == 0.0:
        return float(b) if math.copysign(1.0, a) < 0.0 else 0.0
    return float(max(a, b))


def _jpow_array(a, b):
    import numpy as np

    invalid = np.isnan(b) | (np.isinf(b) & (np.abs(a) == 1.0))
    return np.where(invalid, np.nan, np.power(a, b))


def _jmin_array(a, b):
    import numpy as np

    # NumPy's minimum/maximum can select either sign on ties.
    return np.where((a == 0.0) & (b == 0.0), np.where(np.signbit(a), a, b), np.minimum(a, b))


def _jmax_array(a, b):
    import numpy as np

    return np.where((a == 0.0) & (b == 0.0), np.where(np.signbit(a), b, a), np.maximum(a, b))


_LONG_MIN = -9223372036854775808
_LONG_MAX = 9223372036854775807


def _jmath_round(a: float) -> float:
    """`java.lang.Math.round(double)` (`Functions.java:381`) — returns `long` widened to `double`.

    Unlike `Functions.math`'s `round()` (`Math.floor(arg + 0.5)` at `:415`), `Math.round`
    answers `0` for `NaN` and saturates infinities/overflows to `Long.MIN_VALUE`/`Long.MAX_VALUE`.
    """
    if math.isnan(a):
        return 0.0
    if a >= _LONG_MAX:
        return float(_LONG_MAX)
    if a <= _LONG_MIN:
        return float(_LONG_MIN)
    # Adding 0.5 first can round twice, even changing an integer above 2**52.
    lower = math.floor(a)
    return float(lower + (a - lower >= 0.5))


# `ij/util/IJMath.java:5-28` constants for `IJMath.erf`.
_ERF_A = 0.05857895078654250866288
_ERF_B = -0.00626245895772819579
_ERF_C = -0.00299946450696036814
_ERF_D = 0.289389696496082416
_ERF_E = 0.0539962589851632982
_ERF_F = 0.00508516909930653109
_ERF_G = 0.000215969713046142876
_ERF_H = -0.000225663858340491571
_ERF_I = -3.06833213472529049e-7


def _ij_erf(x: float) -> float:
    """`IJMath.erf(double)`, `ij/util/IJMath.java:18-28`."""
    if math.isnan(x):
        return float("nan")
    x2 = x * x                                                    # :19
    if x2 < 1e-8:                                                 # :20-21
        return (2.0 / math.sqrt(math.pi)) * x * (1.0 + x2 * (-1.0 / 3.0 + x2 * (1.0 / 10.0)))
    if x2 > 36.0:                                                 # :22
        erf = 1.0
    else:                                                         # :23-26
        inner = x * (
            (2.0 / math.sqrt(math.pi) - _ERF_A)
            + _ERF_A
            * (1.0 + x2 * x2 * (_ERF_B + x2 * (_ERF_C + x2 * (_ERF_H + x2 * _ERF_I))))
            / (1.0 + x2 * (_ERF_D + x2 * (_ERF_E + x2 * (_ERF_F + x2 * _ERF_G))))
        )
        erf = math.sqrt(1.0 - math.exp(-(inner * inner)))
    return erf if x > 0.0 else -erf                               # :27


def do_wait(func) -> None:
    """`Functions.doFunction`'s `WAIT` arm (`Functions.java:101`): `IJ.wait((int)getArg())`."""
    from pyfiji.ij1.ij import IJ

    IJ.wait(java_math.cast_int(func.get_arg()))                   # :101


def get_time(func) -> float:
    """`Functions.getFunctionValue`'s `GET_TIME` arm (`Functions.java:206`)."""
    func.interp.get_parens()                                      # :206
    return float(time.time_ns() // 1_000_000)                     # :206


def length_of(func) -> float:
    """`Functions.lengthOf()`, `Functions.java:1836-1869`."""
    length = 0                                                    # :1837
    func.interp.get_left_paren()                                  # :1838
    nxt = func.interp.next_token()                                # :1839
    if nxt in (mc.STRING_CONSTANT, mc.STRING_FUNCTION, mc.USER_FUNCTION):  # :1840-1844
        length = len(func.get_string())
    elif nxt == mc.WORD:                                          # :1845
        if func.pgm.code[func.interp.pc + 2] == ord('['):         # :1846-1849
            length = len(func.get_string())
        else:
            func.interp.get_token()                               # :1850
            v = func.interp.lookup_variable()                     # :1851
            if v is None:                                         # :1852
                return 0.0
            s = v.get_string()                                    # :1853
            if s is not None:                                     # :1854-1855
                length = len(s)
            else:
                array = v.get_array()                             # :1857
                if array is not None:                             # :1858-1859
                    length = v.get_array_size()
                else:
                    func.interp.error("String or array expected")  # :1861
    else:
        func.interp.error("String or array expected")             # :1865
    func.interp.get_right_paren()                                 # :1867
    return float(length)                                          # :1868


def char_code_at(func) -> float:
    """`Functions.charCodeAt()`, `Functions.java:6646-6651`."""
    s = func.get_first_string()                                   # :6647
    index = java_math.cast_int(func.get_last_arg())               # :6648
    func.check_index(index, 0, len(s) - 1)                        # :6649
    return float(ord(s[index]))                                   # :6650


def _java_last_index_of(s: str, sub: str, from_index: int | None = None) -> int:
    """`java.lang.String.lastIndexOf(String)` and `lastIndexOf(String, int)`."""
    if from_index is None:
        return s.rfind(sub)
    if from_index < 0:
        return -1
    right_index = len(s) - len(sub)
    if from_index > right_index:
        from_index = right_index
    if from_index < 0:
        return -1
    if not sub:
        return from_index
    return s.rfind(sub, 0, from_index + len(sub))


def last_index_of(func, s1: str | None = None) -> float:
    """`Functions.getFunctionValue` `LAST_INDEX_OF` arm (`Functions.java:222`).

    ImageJ 1.54p's `Functions.java:222` parses two string arguments
    (`getFirstString().lastIndexOf(getLastString())`). This transcription also
    accepts an optional third numeric `fromIndex` argument matching exact
    `java.lang.String.lastIndexOf(String, int)` semantics (including `-1` when
    absent or `fromIndex < 0`, empty substring, and oversized `fromIndex`).
    When called as a string member (`s.lastIndexOf(sub[, fromIndex])`,
    `Interpreter.java:1755, 1985`), `s1` is passed in by the interpreter.
    """
    s1 = func._get_string_function_arg(s1)                        # :222 (mirrors indexOf:2789)
    s2 = func.get_string()                                        # :222
    if func.interp.next_token() == ord(','):
        from_index = java_math.cast_int(func.get_last_arg())
        return float(_java_last_index_of(s1, s2, from_index))
    func.interp.get_right_paren()                                 # :222
    return float(_java_last_index_of(s1, s2))                     # :222


def to_base_string(func, base: int) -> str:
    """`Functions.toString(int base)`, `Functions.java:1443-1449` (`toBinary`/`toHex`)."""
    arg = java_math.cast_int(func.get_arg()) & 0xFFFFFFFF         # :1444
    if base == 2:                                                 # :1445
        return format(arg, "b")                                   # :1446
    return format(arg, "x")                                       # :1448


def from_char_code(func) -> str:
    """`Functions.fromCharCode()`, `Functions.java:1617-1631`."""
    chars = []                                                    # :1618-1619
    func.interp.get_left_paren()                                  # :1620
    while func.interp.next_token() != ord(')'):                   # :1621
        value = java_math.cast_int(func.interp.get_expression())  # :1622
        if value < 0 or value > 65535:                            # :1623
            func.interp.error(f"Value ({value}) out of 0-65535 range")  # :1624
        chars.append(chr(value))                                  # :1625
        if func.interp.next_token() == ord(','):                  # :1626
            func.interp.get_token()                               # :1627
    func.interp.get_right_paren()                                 # :1629
    return "".join(chars)                                         # :1630


def do_to_string(func) -> str:
    """`Functions.doToString()`, `Functions.java:5642-5658`."""
    from pyfiji.ij1 import ij as ij_module
    from pyfiji.ij1.histogram import parse_double as tools_parse_double

    func.interp.get_left_paren()                                  # :5643
    if func.interp.next_next_token() == ord(','):                 # :5644
        n = func.interp.get_expression()                          # :5645
        digits = java_math.cast_int(func.get_last_arg())          # :5646
        return ij_module.d2s(n, digits)                           # :5647
    s = func.get_string()                                         # :5649
    func.interp.get_token()                                       # :5650
    if func.interp.token == ord(','):                             # :5651
        value = tools_parse_double(s)                             # :5652
        s = ij_module.d2s(                                        # :5653
            value, java_math.cast_int(func.interp.get_expression()))
        func.interp.get_token()                                   # :5654
    if func.interp.token != ord(')'):                             # :5656
        func.interp.error("')' expected")
    return s                                                      # :5657


def do_math(func) -> float:
    """`Functions.doMath()`, `Functions.java:339-405`."""
    func.interp.get_token()                                       # :340
    if func.interp.token != ord('.'):                             # :341
        func.interp.error("'.' expected")                         # :342
    func.interp.get_token()                                       # :343
    if func.interp.token not in (mc.WORD, mc.NUMERIC_FUNCTION):   # :344
        func.interp.error("Function name expected: ")             # :345
    name = func.interp.tokenString                                # :346
    if name == "min":                                             # :347-348
        return _jmin(func.get_first_arg(), func.get_last_arg())
    if name == "max":                                             # :349-350
        return _jmax(func.get_first_arg(), func.get_last_arg())
    if name == "pow":                                             # :351-352
        return _jpow(func.get_first_arg(), func.get_last_arg())
    if name == "atan2":                                           # :353-354
        return math.atan2(func.get_first_arg(), func.get_last_arg())
    if name == "constrain":                                       # :355-356
        a = func.get_first_arg()
        lo = func.get_next_arg()
        hi = func.get_last_arg()
        return _jmin(_jmax(a, lo), hi)
    if name == "map":                                             # :357-364
        value = func.get_first_arg()
        from_low = func.get_next_arg()
        from_high = func.get_next_arg()
        to_low = func.get_next_arg()
        to_high = func.get_last_arg()
        return java_math.divide(
            (value - from_low) * (to_high - to_low),
            from_high - from_low,
        ) + to_low

    arg = func.get_arg()                                          # :365
    if name == "ceil":                                            # :366-367
        return _jceil(arg)
    if name == "abs":                                             # :368-369
        return abs(arg)
    if name == "cos":                                             # :370-371
        return _jcos(arg)
    if name == "exp":                                             # :372-373
        try:
            return math.exp(arg)
        except OverflowError:
            return math.inf
    if name == "floor":                                           # :374-375
        return _jfloor(arg)
    if name == "log":                                             # :376-377
        if math.isnan(arg) or arg < 0.0:
            return float("nan")
        if arg == 0.0:
            return -math.inf
        return math.log(arg)
    if name == "log10":                                           # :378-379
        if math.isnan(arg) or arg < 0.0:
            return float("nan")
        if arg == 0.0:
            return -math.inf
        return math.log10(arg)
    if name == "round":                                           # :380-381
        return _jmath_round(arg)
    if name == "sin":                                             # :382-383
        return _jsin(arg)
    if name == "sqr":                                             # :384-385
        return arg * arg
    if name == "sqrt":                                            # :386-387
        if math.isnan(arg) or arg < 0.0:
            return float("nan")
        return math.sqrt(arg)
    if name == "tan":                                             # :388-389
        return _jtan(arg)
    if name == "atan":                                            # :390-391
        return math.atan(arg)
    if name == "asin":                                            # :392-393
        return math.asin(arg) if -1.0 <= arg <= 1.0 else float("nan")
    if name == "acos":                                            # :394-395
        return math.acos(arg) if -1.0 <= arg <= 1.0 else float("nan")
    if name == "erf":                                             # :396-397
        return _ij_erf(arg)
    if name == "toRadians":                                       # :398-399
        return math.radians(arg)
    if name == "toDegrees":                                       # :400-401
        return math.degrees(arg)
    func.interp.error("Unrecognized function name")               # :403
    return float("nan")                                           # :404


# -- `String.*`, `Functions.java:4957-5098` ----------------------------------------------

_FORMAT_SPEC_RE = re.compile(
    r"%(?:(\d+)\$|<)?([-+# 0,(]*)(\d+)?(?:\.(\d+))?([a-zA-Z%])"
)


def _pad_width(text: str, width: int | None, left_align: bool, pad_char: str = " ") -> str:
    if width is None or len(text) >= width:
        return text
    if left_align:
        return text.ljust(width, pad_char)
    return text.rjust(width, pad_char)


def _format_float_java(val: float, flags: str, width: int | None, prec: int | None, conv: str) -> str:
    """Format a Java `Double` under `java.util.Formatter` for `f`/`e`/`E`/`g`/`G`/`a`/`A`."""
    left_align = "-" in flags
    if math.isnan(val):
        return _pad_width("NaN", width, left_align)
    if math.isinf(val):
        s = "-Infinity" if val < 0 else ("+Infinity" if "+" in flags else (" Infinity" if " " in flags else "Infinity"))
        if "(" in flags and val < 0:
            s = "(Infinity)"
        return _pad_width(s, width, left_align)

    p = 6 if prec is None else prec
    neg = math.copysign(1.0, val) < 0.0
    mag = abs(val)
    use_parens = "(" in flags and neg
    comma = "," in flags
    alt = "#" in flags
    zero_pad = "0" in flags and not left_align

    if conv in ("a", "A"):
        raw = float.hex(mag)
        # Java trims trailing zeroes in the fractional part (keeping at least one digit if '.' present, or 0)
        # e.g. 1.5 -> 0x1.8p0 instead of Python's 0x1.8000000000000p+0
        mant, _, exp = raw.partition("p")
        if "." in mant:
            head, frac = mant.split(".", 1)
            frac = frac.rstrip("0") or "0"
            mant = f"{head}.{frac}"
        exp_val = int(exp)
        body = f"{mant}p{exp_val}"
        if conv == "A":
            body = body.upper()
    elif conv == "f":
        d_rounded = decimal.Decimal(str(mag)).quantize(
            decimal.Decimal(10) ** (-p), rounding=decimal.ROUND_HALF_UP
        )
        body = f"{d_rounded:,f}" if comma else f"{d_rounded:f}"
        if alt and "." not in body:
            body += "."
    elif conv in ("e", "E"):
        d = decimal.Decimal(str(mag))
        if d == 0:
            exp_val = 0
            mant_d = decimal.Decimal(0).quantize(
                decimal.Decimal(10) ** (-p), rounding=decimal.ROUND_HALF_UP
            )
        else:
            exp_val = d.adjusted()
            scaled = d.scaleb(-exp_val).quantize(
                decimal.Decimal(10) ** (-p), rounding=decimal.ROUND_HALF_UP
            )
            if scaled >= 10:
                scaled /= 10
                exp_val += 1
            mant_d = scaled
        mant_str = f"{mant_d:f}"
        if alt and "." not in mant_str:
            mant_str += "."
        body = f"{mant_str}{conv}{exp_val:+03d}"
    else:  # 'g' or 'G'
        p_eff = 1 if p == 0 else p
        d = decimal.Decimal(str(mag))
        if d == 0:
            exp_val = 0
            rounded_scaled = decimal.Decimal(0)
        else:
            exp_val = d.adjusted()
            rounded_scaled = d.scaleb(-exp_val).quantize(
                decimal.Decimal(10) ** (-(p_eff - 1)), rounding=decimal.ROUND_HALF_UP
            )
            if rounded_scaled >= 10:
                rounded_scaled /= 10
                exp_val += 1
        if exp_val < -4 or exp_val >= p_eff:
            frac_digits = p_eff - 1
            mant_str = f"{rounded_scaled.quantize(decimal.Decimal(10) ** (-frac_digits)):f}"
            if alt and "." not in mant_str:
                mant_str += "."
            e_ch = "e" if conv == "g" else "E"
            body = f"{mant_str}{e_ch}{exp_val:+03d}"
        else:
            frac_digits = p_eff - 1 - exp_val
            val_fixed = rounded_scaled.scaleb(exp_val).quantize(
                decimal.Decimal(10) ** (-frac_digits)
            )
            body = f"{val_fixed:f}"
            if alt and "." not in body:
                body += "."

    if use_parens:
        sign_prefix = "("
        suffix = ")"
    elif neg:
        sign_prefix = "-"
        suffix = ""
    elif "+" in flags:
        sign_prefix = "+"
        suffix = ""
    elif " " in flags:
        sign_prefix = " "
        suffix = ""
    else:
        sign_prefix = ""
        suffix = ""

    if zero_pad and width is not None:
        fill_len = width - len(sign_prefix) - len(body) - len(suffix)
        if fill_len > 0:
            return sign_prefix + ("0" * fill_len) + body + suffix
    return _pad_width(sign_prefix + body + suffix, width, left_align)


def _java_format(fmt: str, params: list[float]) -> str:
    """`String.format(command, params.toArray())` (`Functions.java:5004`) where `params` are `Double`s."""
    out = []
    pos = 0
    auto_idx = 0
    last_idx = -1
    n = len(fmt)
    while pos < n:
        pct = fmt.find("%", pos)
        if pct == -1:
            out.append(fmt[pos:])
            break
        out.append(fmt[pos:pct])
        m = _FORMAT_SPEC_RE.match(fmt, pct)
        if m is None:
            raise ValueError(f"UnknownFormatConversionException: Conversion = '{fmt[pct:pct+2]}'")
        pos = m.end()
        arg_idx_str, flags, width_str, prec_str, conv = m.groups()
        width = int(width_str) if width_str is not None else None
        prec = int(prec_str) if prec_str is not None else None

        if conv == "%":
            out.append("%")
            continue
        if conv == "n":
            out.append(os.linesep)
            continue

        spec_slice = m.group(0)
        if "<" in spec_slice and arg_idx_str is None:
            if last_idx < 0:
                raise ValueError("MissingFormatArgumentException: Format specifier '<'")
            idx = last_idx
        elif arg_idx_str is not None:
            idx = int(arg_idx_str) - 1
        else:
            idx = auto_idx
            auto_idx += 1
        last_idx = idx
        if idx < 0 or idx >= len(params):
            raise ValueError(f"MissingFormatArgumentException: Format specifier '{spec_slice}'")
        val = params[idx]

        left_align = "-" in flags
        if conv in ("f", "e", "E", "g", "G", "a", "A"):
            out.append(_format_float_java(val, flags, width, prec, conv))
        elif conv in ("s", "S"):
            s = java_math.double_string(val)
            if conv == "S":
                s = s.upper()
            if prec is not None:
                s = s[:prec]
            out.append(_pad_width(s, width, left_align))
        elif conv in ("b", "B"):
            s = "TRUE" if conv == "B" else "true"
            if prec is not None:
                s = s[:prec]
            out.append(_pad_width(s, width, left_align))
        elif conv in ("h", "H"):
            s = format(hash(val) & 0xFFFFFFFF, "x")
            if conv == "H":
                s = s.upper()
            if prec is not None:
                s = s[:prec]
            out.append(_pad_width(s, width, left_align))
        else:
            raise ValueError(
                f"IllegalFormatConversionException: {conv} != java.lang.Double"
            )
    return "".join(out)


def _pad(func) -> str:
    """`Functions.pad()`, `Functions.java:6718-6731` (`IJ.pad` and `String.pad`)."""
    int_arg = 0                                                   # :6719
    string_arg = None                                             # :6720
    func.interp.get_left_paren()                                  # :6721
    if func.is_string_arg():                                      # :6722
        string_arg = func.get_string()                            # :6723
    else:
        int_arg = java_math.cast_int(func.interp.get_expression())  # :6725
    digits = java_math.cast_int(func.get_last_arg())              # :6726
    s = str(string_arg) if string_arg is not None else str(int_arg)  # IJ.java:1054,1062
    while len(s) < digits:                                        # IJ.java:1055,1063
        s = "0" + s
    return s


def _string_join(func) -> str:
    """`Functions.join()` and `joinArray()`, `Functions.java:5011-5038`."""
    from pyfiji.ij1 import ij as ij_module, results_table

    func.interp.get_left_paren()                                  # :5012
    delimiter = ", "                                              # :5013
    arr = func.get_array()                                        # :5014
    if func.interp.next_token() == ord(','):                      # :5015
        delimiter = func.get_next_string()                        # :5016
    func.interp.get_right_paren()                                 # :5017
    parts = []
    for elem in arr:                                              # :5024-5036
        s = elem.get_string()                                     # :5025
        if s is None:                                             # :5026
            v = elem.get_value()                                  # :5027
            if java_math.cast_int(v) == v:                        # :5028
                s = ij_module.d2s(v, 0)                           # :5029
            else:
                s = results_table.d2s(v, 4)                       # :5031
        parts.append(s)                                           # :5033
    return delimiter.join(parts)                                  # :5018


def do_string(func) -> str | None:
    """`Functions.doString()`, `Functions.java:4957-5098`."""
    from pyfiji.ij1 import analyzer
    from pyfiji.ij1.interpreter import _java_trim

    func.interp.get_token()                                       # :4958
    if func.interp.token != ord('.'):                             # :4959
        func.interp.error("'.' expected")                         # :4960
    func.interp.get_token()                                       # :4961
    if func.interp.token not in (mc.WORD, mc.STRING_FUNCTION):    # :4962
        func.interp.error("Function name expected: ")             # :4963
    name = func.interp.tokenString                                # :4964
    if name == "append":                                          # :4965-4966, :5051-5057
        text = func.get_string_arg()
        if func.buffer is None:
            func.buffer = []
        func.buffer.append(text)
        return None
    if name == "getResultsHeadings":                              # :4971-4972, :5045-5049
        func.interp.get_parens()
        return analyzer.get_results_table().get_column_headings()
    if name == "resetBuffer":                                     # :4975-4976, :5087-5091
        func.interp.get_parens()
        func.buffer = []
        return None
    if name == "buffer":                                          # :4977-4978, :5093-5098
        func.interp.get_parens()
        if func.buffer is None:
            func.buffer = []
        return "".join(func.buffer)
    if name == "join":                                            # :4981-4982
        return _string_join(func)
    if name == "trim":                                            # :4983-4984
        return _java_trim(func.get_string_arg())
    if name == "pad":                                             # :4985-4986
        return _pad(func)
    if name == "format":                                          # :4987-4988, :4997-5009
        command = func.get_first_string()                         # :4999
        params = []                                               # :5000
        while func.interp.next_token() == ord(','):               # :5001
            params.append(func.get_next_arg())                    # :5002
        func.interp.get_right_paren()                             # :5003
        try:
            return _java_format(command, params)                  # :5004
        except ValueError as e:                                   # :5005
            func.interp.error(str(e))                             # :5006
            return None
    if name == "show":                                            # :4979-4980
        show_string(func)
        return None
    if name == "setFontSize":                                     # :4989-4991
        set_font_size(func)
        return None
    if name == "copy":                                            # :4967-4968, :5059-5065
        from pyfiji.ij1 import clipboard

        text = func.get_string_arg()                              # :5060
        clipboard.copy_text("" if text is None else str(text))    # :5061-5063
        return None                                               # :5064
    if name == "paste":                                           # :4973-4974, :5067-5075
        from pyfiji.ij1 import clipboard

        func.interp.get_parens()                                  # :5068
        return clipboard.paste_text()                             # :5072-5074
    if name == "copyResults":                                     # :4969-4970, :5077-5085
        from pyfiji.ij1.ij import IJ

        func.interp.get_parens()                                  # :5078
        if not IJ.is_results_window():                            # :5079
            func.interp.error("No results")                       # :5080
        tp = IJ.get_text_panel()                                  # :5081
        if tp is not None:                                        # :5082
            _copy_text_panel_selection(tp)                        # :5083
        return None                                               # :5084
    func.interp.error("Unrecognized String function")             # :4993
    return None


def _copy_text_panel_selection(tp) -> int:
    """`TextPanel.copySelection`, TextPanel.java:768-822 (and `copyAll`, `:814-822`)."""
    from pyfiji.ij1 import analyzer, clipboard, options, prefs
    from pyfiji.ij1.ij import IJ

    def _copy_selected() -> str:
        rt2 = tp.get_results_table()                              # :774
        has_row_numbers = rt2 is not None and rt2.show_row_numbers()  # :775
        copy_headers = bool(prefs.get(prefs.OPTIONS) & options.COPY_HEADERS_MASK)
        no_row_numbers = bool(prefs.get(prefs.OPTIONS) & options.NO_ROW_NUMBERS_MASK)
        parts: list[str] = []
        if (copy_headers and tp.labels is not None                # :776
                and tp.labels != "" and tp.sel_start == 0
                and tp.sel_end == tp.row_count - 1):
            hdr = tp.labels
            if has_row_numbers and no_row_numbers:                # :777-782
                idx = hdr.find("\t")
                if idx != -1:
                    hdr = hdr[idx + 1:]
            parts.append(hdr)
            parts.append("\n")                                    # :785
        rows = tp.rows or []
        for i in range(tp.sel_start, tp.sel_end + 1):             # :787
            s = rows[i] if i < len(rows) else ""                  # :788-789
            if s.endswith("\t"):                                  # :790-791
                s = s[:-1]
            if (has_row_numbers and no_row_numbers                # :792-796
                    and tp.labels is not None and tp.labels != ""):
                idx = s.find("\t")
                if idx != -1:
                    s = s[idx + 1:]
            parts.append(s)
            if i < tp.sel_end or tp.sel_end > tp.sel_start:       # :799
                parts.append("\n")
        return "".join(parts)

    if tp.sel_start == -1 or tp.sel_end == -1:                    # :771-772, :814-822
        tp.select_all()                                           # :815
        count = tp.sel_end - tp.sel_start + 1                     # :816
        if count > 0 and tp.sel_start != -1 and tp.sel_end != -1:  # :817
            text = _copy_selected()                               # :818
            clipboard.copy_text(text)                             # :805
            if len(text) > 0:                                     # :806-809
                IJ.show_status(f"{tp.sel_end - tp.sel_start + 1} lines copied to clipboard")
        tp.reset_selection()                                      # :819
        tp.unsaved_lines = False                                  # :820
        return count                                              # :821
    text = _copy_selected()                                       # :773-801
    clipboard.copy_text(text)                                     # :805
    if len(text) > 0:                                             # :806-809
        IJ.show_status(f"{tp.sel_end - tp.sel_start + 1} lines copied to clipboard")
        if tp.parent is IJ:
            analyzer.set_unsaved_measurements(False)
    return len(text)                                              # :811


def show_text(func) -> None:
    """`Functions.showText()`, `Functions.java:4809-4835`."""
    from pyfiji.ij1 import editor
    from pyfiji.ij1.window_manager import WindowManager

    title = func.get_first_string()                               # :4810
    text = None                                                   # :4811
    if func.interp.next_token() == ord(','):                      # :4812
        text = func.get_last_string()                             # :4813
    else:
        func.interp.get_right_paren()                             # :4815
    if text is None:                                              # :4816
        text = title                                              # :4817
        title = "Untitled"                                        # :4818
    frame = WindowManager.get_frame(title)                        # :4820
    use_existing = (                                              # :4822
        frame is not None and callable(getattr(frame, "get_text_area", None))
    )
    if use_existing:                                              # :4823
        ta = frame.get_text_area()                                # :4825
        if hasattr(ta, "setPlainText"):                           # :4826-4827
            ta.setPlainText(text)
        elif hasattr(ta, "replaceRange"):
            ta.selectAll()
            ta.replaceRange(text, ta.getSelectionStart(), ta.getSelectionEnd())
    else:                                                         # :4828
        ed = editor.open_editor()                                 # :4829
        ed.set_size(350, 300)                                     # :4830
        ed.create(title, text)                                    # :4831
    if title == "Untitled" and "Test Action Tool" in text:        # :4833
        from pyfiji.ij1.macro_installer import MacroInstaller

        MacroInstaller().install_single_tool(text)                # :4834


def show_string(func) -> None:
    """`Functions.showString()`, `Functions.java:5040-5043`."""
    show_text(func)                                               # :5041


def set_font_size(func) -> None:
    """`Functions.doString` `setFontSize` + `ImageProcessor.setFontSize`, `Functions.java:4989-4991`, `ImageProcessor.java:1581-1583`."""
    func.get_image()                                              # :4990, getProcessor() -> getImage()
    size = java_math.cast_int(func.get_arg())                     # :4990
    family, style, _ = func.font if func.font is not None else ("SansSerif", 0, 12)
    func.font = (family, style, size)                             # ImageProcessor.java:1582


# -- `List.*`, `Functions.java:5710-5847` ------------------------------------------------

_PROP_ESCAPES = {"t": "\t", "n": "\n", "r": "\r", "f": "\f"}


def _unescape_prop(s: str) -> str:
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n:
            nxt = s[i + 1]
            if nxt in _PROP_ESCAPES:
                out.append(_PROP_ESCAPES[nxt])
                i += 2
                continue
            if nxt == "u" and i + 5 < n:
                try:
                    out.append(chr(int(s[i + 2:i + 6], 16)))
                    i += 6
                    continue
                except ValueError:
                    pass
            out.append(nxt)
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _set_properties_from_string(func, props: dict[str, str]) -> None:
    """`Functions.setPropertiesFromString`, `Functions.java:8284-8293`."""
    text = func.get_string_arg()                                  # :8285
    props.clear()                                                 # :8286
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i].lstrip(" \t\f")
        i += 1
        if not raw or raw[0] in ("#", "!"):
            continue
        while raw.endswith("\\") and (len(raw) - len(raw.rstrip("\\"))) % 2 == 1 and i < len(lines):
            raw = raw[:-1] + lines[i].lstrip(" \t\f")
            i += 1
        # Split on first unescaped '=', ':', or whitespace
        sep_idx = None
        j = 0
        while j < len(raw):
            ch = raw[j]
            if ch == "\\":
                j += 2
                continue
            if ch in ("=", ":", " ", "\t", "\f"):
                sep_idx = j
                break
            j += 1
        if sep_idx is None:
            props[_unescape_prop(raw)] = ""
            continue
        key = _unescape_prop(raw[:sep_idx])
        rest = raw[sep_idx:].lstrip(" \t\f")
        if rest.startswith(("=", ":")):
            rest = rest[1:].lstrip(" \t\f")
        props[key] = _unescape_prop(rest)


def _list_set_measurements(func) -> None:
    """`Functions.setMeasurements()`, `Functions.java:5823-5847`."""
    from pyfiji.ij1 import measurements
    from pyfiji.ij1.analyzer import Analyzer
    from pyfiji.ij1.interpreter import _to_lower_us
    from pyfiji.ij1.results_table import ResultsTable

    arg = ""                                                      # :5824
    if func.interp.next_token() == ord('('):                      # :5825
        func.interp.get_left_paren()                              # :5826
        if func.interp.next_token() != ord(')'):                  # :5827
            arg = _to_lower_us(func.get_string())                 # :5828
        func.interp.get_right_paren()                             # :5829
    func.props.clear()                                            # :5831
    imp = func.get_image()                                        # :5832
    m = measurements.ALL_STATS + measurements.SLICE               # :5833
    if "limit" in arg:                                            # :5834
        m += measurements.LIMIT                                   # :5835
    stats = imp.get_statistics(m)                                 # :5836
    rt = ResultsTable()                                           # :5837
    an = Analyzer(imp, m, rt)                                     # :5838
    an.save_results(stats, imp.roi)                               # :5839
    for col in range(rt.get_last_column() + 1):                   # :5840
        if rt.column_exists(col):                                 # :5841
            name = rt.get_column_heading(col)                     # :5842
            val = java_math.double_string(rt.get_value_as_double(col, 0))  # :5843
            func.props[name] = val                                # :5844


def do_list(func) -> str | None:
    """`Functions.doList()`, `Functions.java:5710-5797`."""
    from pyfiji.ij1 import menus

    func.interp.get_token()                                       # :5711
    if func.interp.token != ord('.'):                             # :5712
        func.interp.error("'.' expected")                         # :5713
    func.interp.get_token()                                       # :5714
    if func.interp.token not in (mc.WORD, mc.ARRAY_FUNCTION, mc.NUMERIC_FUNCTION):  # :5715
        func.interp.error("Function name expected: ")             # :5716
    if func.props is None:                                        # :5717
        func.props = {}                                           # :5718
    value = None                                                  # :5719
    name = func.interp.tokenString                                # :5720
    if name == "get":                                             # :5721
        value = func.props.get(func.get_string_arg())             # :5722
        value = value if value is not None else ""                # :5723
    elif name == "getValue":                                      # :5724
        value = func.props.get(func.get_string_arg())             # :5725
        if value is None:                                         # :5726
            func.interp.error("Value not found")
    elif name in ("set", "add", "put"):                           # :5727
        key = func.get_first_string()                             # :5728
        val = func.get_last_string()
        func.props[key] = val
    elif name in ("clear", "reset"):                              # :5729
        func.interp.get_parens()                                  # :5730
        func.props.clear()                                        # :5731
    elif name == "setList":                                       # :5732
        _set_properties_from_string(func, func.props)             # :5733
    elif name == "getList":                                       # :5734
        value = func._properties_as_string(func.props)            # :5735
    elif name in ("size", "getSize"):                             # :5736
        func.interp.get_parens()                                  # :5737
        value = str(len(func.props))                              # :5738
    elif name == "setMeasurements":                               # :5739
        _list_set_measurements(func)                              # :5740
    elif name == "setCommands":                                   # :5741
        func.interp.get_parens()                                  # :5814
        commands = menus.get_commands()                           # :5815
        func.props = dict(commands)                               # :5816-5820
    elif name == "indexOf":                                       # :5743
        key = func.get_string_arg()                               # :5745
        sorted_keys = sorted(func.props)                          # :5749
        idx = sorted_keys.index(key) if key in func.props else -1  # :5750-5755
        value = str(idx)                                          # :5756
    elif name == "fromArrays":                                    # :5757
        func.interp.get_left_paren()                              # :5758
        keys = func.get_string_array()                            # :5759
        func.interp.get_comma()                                   # :5760
        values = func.get_string_array()                          # :5761
        if len(values) != len(keys):                              # :5762
            func.interp.error("Arrays must have same length")     # :5763
        func.props.clear()                                        # :5765
        for k, v in zip(keys, values, strict=False):                            # :5766
            if k == "":                                           # :5767
                func.interp.error("Key cannot be an empty string")  # :5768
            func.props[k] = v                                     # :5770
        func.interp.get_right_paren()                             # :5772
    elif name == "toArrays":                                      # :5773
        keys_var = func.get_first_array_variable()                # :5774
        values_var = func.get_last_array_variable()               # :5775
        sorted_keys = sorted(func.props)                          # :5781
        keys_var.set_array([Variable(0, 0.0, k) for k in sorted_keys])
        values_var.set_array([Variable(0, 0.0, func.props[k]) for k in sorted_keys])
    else:
        func.interp.error("Unrecognized List function")           # :5794
    return value                                                  # :5796


# -- `IJ.*`, `Functions.java:6667-6750` --------------------------------------------------

def _get_tool_name() -> str:
    """`IJ.getToolName` (`IJ.java:1698-1700`) -> `Toolbar.getToolName` (`Toolbar.java:813-848`)."""
    from pyfiji.ij1 import toolbar

    current = toolbar._current
    _builtin_names = {
        toolbar.RECTANGLE: "rectangle",
        toolbar.OVAL: "oval",
        toolbar.POLYGON: "polygon",
        toolbar.FREEROI: "freehand",
        toolbar.LINE: "line",
        toolbar.POLYLINE: "polyline",
        toolbar.FREELINE: "freeline",
        toolbar.ANGLE: "angle",
        toolbar.POINT: "multipoint" if toolbar.MULTI_POINT_MODE else "point",
        toolbar.WAND: "wand",
        toolbar.TEXT: "text",
        toolbar.HAND: "hand",
        toolbar.MAGNIFIER: "zoom",
        toolbar.DROPPER: "dropper",
    }
    name = _builtin_names.get(current)                            # Toolbar.java:814, :821-848
    if (toolbar.UNUSED <= current < toolbar.get_num_tools()
            and toolbar.names[current] is not None):              # Toolbar.java:815
        name = toolbar.names[current]                             # Toolbar.java:816
    return name if name is not None else ""                       # Toolbar.java:817


def _ij_delete_rows(func) -> None:
    """`Functions.doIJ`'s `deleteRows` (`Functions.java:6677-6678`, `IJ.java:679-687`)."""
    from pyfiji.ij1 import analyzer
    from pyfiji.ij1.window_manager import WindowManager

    row1 = java_math.cast_int(func.get_first_arg())
    row2 = java_math.cast_int(func.get_last_arg())
    rt = analyzer.get_results_table()                             # IJ.java:680
    table_size = rt.size()                                        # IJ.java:681
    start = 0 if row1 < 0 else row1                               # ResultsTable.java:992
    count = row2 - start + 1                                      # ResultsTable.java:993
    for _ in range(count):                                        # ResultsTable.java:994
        rt.delete_row(start)                                      # ResultsTable.java:995
    imp = WindowManager.current_image                             # IJ.java:683
    if imp is not None and imp.overlay is not None:               # Overlay.updateTableOverlay:497-525
        ov = imp.overlay
        if len(ov) == table_size and table_size > 0:
            first = max(0, row1)
            last = min(table_size - 1, row2)
            if first <= last and ov[0].name == "1" and ov[-1].name == str(table_size):
                del_count = last - first + 1
                del ov[first:first + del_count]
                for i in range(first, len(ov)):
                    ov[i].name = str(i + 1)
                imp.update_and_draw()
    rt.show("Results")                                            # IJ.java:686


def _checksum(func) -> str:
    """`Functions.checksum()`, `Functions.java:6702-6716` & `Tools.getHash`, `Tools.java:477-512`."""
    method = func.get_first_string().upper()                      # :6703, :6705
    src = func.get_last_string()                                  # :6704
    if "FILE" in method and "MD5" in method:                      # :6706
        return _get_hash("md5", True, src)
    if "STRING" in method and "MD5" in method:                    # :6708
        return _get_hash("md5", False, src)
    if "FILE" in method and "SHA-256" in method:                  # :6710
        return _get_hash("sha256", True, src)
    if "STRING" in method and "SHA-256" in method:                # :6712
        return _get_hash("sha256", False, src)
    func.interp.error("must contain 'file' or 'string' and 'MD5' or 'SHA-256'")  # :6714
    return "0"                                                    # :6715


def _get_hash(alg: str, from_file: bool, path_or_string: str) -> str:
    try:
        h = hashlib.new(alg)
        data = Path(path_or_string).read_bytes() if from_file else path_or_string.encode("utf-8")
        h.update(data)
        return h.hexdigest()
    except OSError:
        return "0"


def _ij_redirect_error_messages(func) -> None:
    """`Functions.doIJ` `redirectErrorMessages` arm (`Functions.java:6689-6690`).

    `interp.getParens(); IJ.redirectErrorMessages();` — 1.54p takes **no** argument, so
    `IJ.redirectErrorMessages(false)` fails in `getRightParen` with `')' expected`
    (`Interpreter.java:1340-1345`), and there is no macro-level way to switch it back off.
    """
    from pyfiji.ij1.ij import IJ

    func.interp.get_parens()                                      # :6690
    IJ.redirect_error_messages()                                  # IJ.java:2400-2409


def _ij_rename_results(func) -> None:
    """`Functions.renameResults()`, `Functions.java:6733-6750`."""
    from pyfiji.ij1 import analyzer
    from pyfiji.ij1.ij import IJ

    arg1 = func.get_first_string()                                # :6734
    arg2 = None                                                   # :6735
    if func.interp.next_token() == ord(')'):                      # :6736-6739
        func.interp.get_right_paren()
    else:
        arg2 = func.get_last_string()
    if func.resultsPending:                                       # :6740-6745
        rt = analyzer.get_results_table()
        if rt is not None and rt.size() > 0:
            rt.show("Results")
        func.resultsPending = False
    if arg2 is not None:                                          # :6746-6747
        IJ.rename_results(arg1, arg2)
    else:                                                         # :6748-6749
        IJ.rename_results(arg1)


def do_ij(func) -> str | None:
    """`Functions.doIJ()`, `Functions.java:6667-6700`."""
    from pyfiji.ij1 import ij as ij_module
    from pyfiji.ij1.ij import IJ

    func.interp.get_token()                                       # :6668
    if func.interp.token != ord('.'):                             # :6669
        func.interp.error("'.' expected")                         # :6670
    func.interp.get_token()                                       # :6671
    if func.interp.token not in (mc.WORD, mc.NUMERIC_FUNCTION):   # :6672
        func.interp.error("Function name expected: ")             # :6673
    name = func.interp.tokenString                                # :6674
    if name == "pad":                                             # :6675-6676
        return _pad(func)
    if name == "deleteRows":                                      # :6677-6678
        _ij_delete_rows(func)
        return None
    if name == "log":                                             # :6679-6680
        IJ.log(func.get_string_arg())
        return None
    if name == "freeMemory":                                      # :6681-6682
        func.interp.get_parens()
        return ij_module.free_memory()
    if name == "currentMemory":                                   # :6683-6684
        func.interp.get_parens()
        return str(ij_module.current_memory())
    if name == "maxMemory":                                       # :6685-6686
        func.interp.get_parens()
        return str(ij_module.max_memory())
    if name == "getToolName":                                     # :6687-6688
        func.interp.get_parens()
        return _get_tool_name()
    if name == "redirectErrorMessages":                           # :6689-6690
        _ij_redirect_error_messages(func)
        return None
    if name == "renameResults":                                   # :6691-6692
        _ij_rename_results(func)
        return None
    if name == "getFullVersion":                                  # :6693-6694
        func.interp.get_parens()
        return str(ij_module.get_full_version())
    if name == "checksum":                                        # :6695-6696
        return _checksum(func)
    func.interp.error("Unrecognized IJ function name")            # :6698
    return None


# -- Batch 26 (`B26-3`): `random`, `trim`, `charAt`, `getVersion`, `getDateAndTime` ----

def _cast_long(value: float) -> int:
    """Java `(long)double` narrowing conversion (JLS 5.1.3)."""
    if math.isnan(value):
        return 0
    if value >= _LONG_MAX:
        return _LONG_MAX
    if value <= _LONG_MIN:
        return _LONG_MIN
    return int(value)


def random_(func) -> float:
    """`Functions.random()`, `Functions.java:1187-1218`."""
    from pyfiji.ij1 import image_processor, java_random
    from pyfiji.ij1.interpreter import _to_lower_us

    dseed = float("nan")                                          # :1188
    gaussian = False                                              # :1189
    if func.interp.next_token() == ord('('):                      # :1190
        func.interp.get_left_paren()                              # :1191
        if func.is_string_arg():                                  # :1192
            arg = _to_lower_us(func.get_string())                 # :1193
            if arg == "seed":                                     # :1194
                func.interp.get_comma()                           # :1195
                dseed = func.interp.get_expression()              # :1196
                seed = _cast_long(dseed)                          # :1197
                if seed != dseed:                                 # :1198
                    func.interp.error("Seed not integer")         # :1199
                func.ran = java_random.Random(seed)               # :1200
                image_processor.set_random_seed(float(seed))      # :1201
            elif arg == "gaussian":                               # :1202
                gaussian = True                                   # :1203
            else:
                func.interp.error("'seed' or ''gaussian' expected")  # :1205
        func.interp.get_right_paren()                             # :1207
        if not math.isnan(dseed):                                 # :1208
            return float("nan")
    image_processor.set_random_seed(float("nan"))                 # :1210
    func.interp.get_parens()                                      # :1211
    if func.ran is None:                                          # :1212
        func.ran = java_random.Random()                           # :1213
    if gaussian:                                                  # :1214
        return func.ran.next_gaussian()                           # :1215
    return func.ran.next_double()                                 # :1217


def trim_(func) -> str:
    """`Functions.trim()`, `Functions.java:3932-3936`."""
    from pyfiji.ij1.interpreter import _java_trim

    if func.interp.next_token() == ord('='):                      # :3933
        func.interp.error("'trim' is a reserved word")            # :3934
    return _java_trim(func.get_string_arg())                      # :3935


def get_version(func) -> str:
    """`Functions.getStringFunction` `GET_VERSION` arm (`Functions.java:275`)."""
    from pyfiji.ij1 import ij as ij_module

    func.interp.get_parens()                                      # :275
    return ij_module.get_version()                                # :275


def get_date_and_time(func) -> None:
    """`Functions.getDateAndTime()`, `Functions.java:4208-4226`."""
    import datetime

    year = func.get_first_variable()                              # :4209
    month = func.get_next_variable()                              # :4210
    day_of_week = func.get_next_variable()                        # :4211
    day_of_month = func.get_next_variable()                       # :4212
    hour = func.get_next_variable()                               # :4213
    minute = func.get_next_variable()                             # :4214
    second = func.get_next_variable()                             # :4215
    millisecond = func.get_last_variable()                        # :4216
    now = datetime.datetime.now()                                 # :4217
    year.set_value(float(now.year))                               # :4218
    month.set_value(float(now.month - 1))                         # :4219
    day_of_week.set_value(float((now.weekday() + 1) % 7))         # :4220
    day_of_month.set_value(float(now.day))                        # :4221
    hour.set_value(float(now.hour))                               # :4222
    minute.set_value(float(now.minute))                           # :4223
    second.set_value(float(now.second))                           # :4224
    millisecond.set_value(float(now.microsecond // 1000))         # :4225

