"""TRANSCRIPTION — ij/measure/CurveFitter.java, the **evaluator** and nothing else.

`CurveFitter` is a 1,500-line least-squares fitter over a `Minimizer`. What a *calibrated
image* needs from it is one static method — `CurveFitter.f(fitType, params, x)` — because
`Calibration.makeCTable` builds its lookup table by calling it once per pixel value
(`Calibration.java:376`, `:389`) and `Calibration.getCValue` calls it directly for a
coefficient-backed function (`:411`, `:431`).

So this module is `f` and the fourteen constants that bound the range
`Calibration` accepts. **The fitting is not here and is not owed**: nothing in PyFiji fits a
curve, and `Analyze ▸ Calibrate...` — the one command that would — is not built. When it is,
the fitter goes in this file beside `f`.

WHY ALL FOURTEEN AND NOT JUST THE ONE
=====================================

`Calibration`'s gate is a **range**, not a set:

    if (function>=STRAIGHT_LINE && function<=EXP_RECOVERY && coefficients!=null)

(`:410`, `:430`, `:388`). `STRAIGHT_LINE` is 0 and `EXP_RECOVERY` is 13, so fourteen of
`CurveFitter`'s twenty-five fit types are inside it — and a transcription that implemented
only `STRAIGHT_LINE` would have to raise for the other thirteen at a gate ij1 lets them
through. #86 took that trade for `Calibration.c_table` and #92 is the ticket that pays it
off, because `Image ▸ Type ▸ 32-bit` puts **any** calibration through the table.

The eleven **outside** the range are absent on purpose: `Calibration` cannot reach them, so
transcribing them would be arithmetic with no caller and no evidence. `f`'s own `default`
arm answers `0.0` for them (`:548`), and that is reproduced rather than raised — because it
is what a `Calibration` carrying an out-of-range function would get if the gate ever moved.

THREE ARMS RETURN NaN AND ONE RETURNS ZERO, AND THAT IS THE POINT OF HAVING THEM
===============================================================================

`GAMMA_VARIATE` answers `0.0` when `p[0] >= x` and `NaN` for any non-positive parameter
(`:522-526`); `LOG2` answers `NaN` below its offset (`:532-534`); `RODBARD2` answers `0.0`
where `INV_RODBARD` answers `NaN` for the same singularity (`:539-540`) — the *only*
difference between two arms that share a case label. A table built from any of them
therefore contains NaN, and `Calibration.make16BitCTable` narrows it to `float32` without
looking (`:391`). None of that survives a "just use the polynomial" simplification.
"""
from __future__ import annotations

import numpy as np

# CurveFitter.java:51-56. Named through `EXP_RECOVERY` because that is the top of
# `Calibration`'s range; the eleven above it are listed as a comment rather than as
# constants, so nothing here can be mistaken for a supported calibration function.
STRAIGHT_LINE = 0
POLY2 = 1
POLY3 = 2
POLY4 = 3
EXPONENTIAL = 4
POWER = 5
LOG = 6
RODBARD = 7
GAMMA_VARIATE = 8
LOG2 = 9
RODBARD2 = 10
EXP_WITH_OFFSET = 11
GAUSSIAN = 12
EXP_RECOVERY = 13
# :54-56 — INV_RODBARD=14, EXP_REGRESSION=15, POWER_REGRESSION=16, POLY5..POLY8=17..20,
# GAUSSIAN_NOOFFSET=21, EXP_RECOVERY_NOOFFSET=22, CHAPMAN=23, ERF=24. All outside
# `Calibration`'s gate, so all unreachable from an image — and `ERF` is the one whose body
# would need a second function (`IJMath.erf`, a rational approximation), which is the
# clearest statement of why the line is drawn at the gate rather than at the switch.

#: `CurveFitter.fitList`, `:71-79` — the **display names** of all twenty-five fits, in
#: `fitType` order, verbatim.
#:
#: The twenty-five constants above stop at `EXP_RECOVERY` and say why; this list does not,
#: and the difference is not an inconsistency. A constant names an arm of `f`, so declaring
#: one above `Calibration`'s gate would claim an evaluator this module does not have. A
#: *name* is a string in a `Choice`, and `Analyze ▸ Calibrate...` reads eleven of these
#: — `Calibrator.getFunctionList:336-349` copies `fitList[0..nFits-1]` where
#: `nFits = Calibration.EXP_RECOVERY+1`, and `showDialog:84` reads `fitList[function]` for
#: a calibration already in force. Slicing a list PyFiji holds whole is what makes the
#: eleven exactly ij1's eleven rather than eleven strings retyped at the call site.
#:
#: **The indices are the constants and nothing asserts that twice**: `fitList[LOG2]` is
#: `"y = a+b*ln(x-c)"`, which is the one entry whose text is an equation rather than a
#: name, because ij1 never gave `LOG2` a name. `calibrator.function_list` is the only
#: caller.
FIT_LIST = (
    "Straight Line", "2nd Degree Polynomial",                     # :71
    "3rd Degree Polynomial", "4th Degree Polynomial", "Exponential", "Power",
    "Log", "Rodbard", "Gamma Variate", "y = a+b*ln(x-c)", "Rodbard (NIH Image)",
    "Exponential with Offset", "Gaussian", "Exponential Recovery",
    "Inverse Rodbard", "Exponential (linear regression)", "Power (linear regression)",
    "5th Degree Polynomial", "6th Degree Polynomial", "7th Degree Polynomial",
    "8th Degree Polynomial",
    "Gaussian (no offset)", "Exponential Recovery (no offset)",
    "Chapman-Richards", "Error Function",                         # :78
)

#: `Double.MIN_VALUE` — Java's *smallest positive subnormal*, not Python's `sys.float_info.min`
#: (which is the smallest positive **normal**). `RODBARD2`'s singularity guard is
#: `p[3]-x < 2*Double.MIN_VALUE` (`:539`), so the constant has to be the subnormal or the
#: guard fires a factor of 2^52 too early.
JAVA_DOUBLE_MIN_VALUE = 4.9e-324


def f(fit_type: int, p, x):
    """CurveFitter.f, CurveFitter.java:472-550 — the static evaluator.

    Vectorised over `x`, because its only callers walk 256 or 65,536 values
    (`Calibration.makeCTable`) and a Python loop over 65,536 is the difference between a
    calibrated 16-bit conversion being instant and being noticeable. `x` may be a scalar or
    an array; the return matches.

    **`p` is indexed, not unpacked**, and short-parameter arrays are ij1's problem rather
    than this function's: `f` would raise `ArrayIndexOutOfBoundsException` and here it
    raises `IndexError`. `Calibration.setFunction` is what refuses a null coefficient array
    (`:270-271`) and it does not check the length, so a two-element array handed to `POLY4`
    fails in both languages — at the same place, for the same reason.
    """
    xa = np.asarray(x, dtype=np.float64)
    scalar = xa.ndim == 0

    out = _f_array(fit_type, p, np.atleast_1d(xa))
    return float(out[0]) if scalar else out


def _f_array(fit_type, p, x):
    if fit_type == STRAIGHT_LINE:                       # :474-475
        return p[0] + x * p[1]
    if fit_type == POLY2:                               # :476-477
        return p[0] + x * (p[1] + x * p[2])
    if fit_type == POLY3:                               # :478-479
        return p[0] + x * (p[1] + x * (p[2] + x * p[3]))
    if fit_type == POLY4:                               # :480-481
        return p[0] + x * (p[1] + x * (p[2] + x * (p[3] + x * p[4])))
    if fit_type == EXPONENTIAL:                         # :490-492, shared with EXP_REGRESSION
        return p[0] * np.exp(p[1] * x)
    if fit_type == POWER:                               # :509-511, shared with POWER_REGRESSION
        return p[0] * np.power(x, p[1])
    if fit_type == LOG:                                 # :512-515
        # **`x == 0` is `-1000*p[0]` and not an infinity**, which is a sentinel rather than
        # arithmetic — and it is the value a calibration table's entry 0 gets.
        return np.where(x == 0.0, -1000.0 * p[0],
                        p[0] * np.log(p[1] * np.where(x == 0.0, 1.0, x)))
    if fit_type == RODBARD:                             # :516-518
        ex = np.power(x / p[2], p[1])
        return p[3] + (p[0] - p[3]) / (1.0 + ex)
    if fit_type == GAMMA_VARIATE:                       # :522-530
        if p[1] <= 0 or p[2] <= 0 or p[3] <= 0:
            # :524-526 — **the parameter tests come after the `p[0] >= x` return**, so a
            # bad parameter set still answers 0.0 below the offset and NaN above it.
            return np.where(p[0] >= x, 0.0, np.nan)
        pw = np.power(x - p[0], p[2])
        e = np.exp(-(x - p[0]) / p[3])
        return np.where(p[0] >= x, 0.0, p[1] * pw * e)
    if fit_type == LOG2:                                # :531-536
        tmp = x - p[2]
        return np.where(tmp <= 0, np.nan,
                        p[0] + p[1] * np.log(np.where(tmp <= 0, 1.0, tmp)))
    if fit_type == RODBARD2:                            # :537-547, the RODBARD2 half
        # `INV_RODBARD` shares the case and differs **only** in the singularity value —
        # NaN there, 0.0 here (`:540`). It is outside `Calibration`'s range, so only this
        # half is reachable and the other is named rather than written.
        bad = (p[3] - x < 2 * JAVA_DOUBLE_MIN_VALUE) | (x < p[0])
        safe = np.where(bad, 1.0, (x - p[0]) / np.where(bad, 1.0, p[3] - x))
        return np.where(bad, 0.0, np.power(safe, 1.0 / p[1]) * p[2])
    if fit_type == EXP_WITH_OFFSET:                     # :493-494
        return p[0] * np.exp(-p[1] * x) + p[2]
    if fit_type == GAUSSIAN:                            # :503-504
        return p[0] + (p[1] - p[0]) * np.exp(
            -(x - p[2]) * (x - p[2]) / (2.0 * p[3] * p[3]))
    if fit_type == EXP_RECOVERY:                        # :495-496
        return p[0] * (1 - np.exp(-p[1] * x)) + p[2]
    # :548-549 — `default: return 0.0`. Reproduced rather than raised: the eleven fit types
    # above `EXP_RECOVERY` cannot reach a `Calibration`, and if one ever did this is the
    # answer ij1 would give it.
    return np.zeros_like(x)


def od(v, inverted_lut=False):
    """Calibration.od, Calibration.java:397-405 — `UNCALIBRATED_OD`'s formula.

        if (invertedLut) {
            if (v==255.0) v = 254.5;
            return 0.434294481*Math.log(255.0/(255.0-v));
        } else {
            if (v==0.0) v = 0.5;
            return 0.434294481*Math.log(255.0/v);
        }

    Not a `CurveFitter` arm at all — `UNCALIBRATED_OD` is 21, outside the range `f` serves —
    and it lives here rather than in `calibration` because it is the same kind of thing:
    one value in, one value out, no state. `0.434294481` is `log10(e)` **truncated to nine
    digits**, so the result is not `math.log10(255/v)`; it is off by about 4e-10 relative,
    which survives a `float32` narrowing in the fifth significant digit and so is invisible
    in a table and visible in `getCValue`. Transcribed as the literal ij1 wrote.

    The `v==255.0` / `v==0.0` guards are **half-step substitutions**, not clamps: they
    replace the singular endpoint with a value half a level inside it, so entry 0 of an
    8-bit OD table is `log10(510)` and not an infinity.
    """
    a = np.asarray(v, dtype=np.float64)
    scalar = a.ndim == 0
    a = np.atleast_1d(a)
    if inverted_lut:
        a = np.where(a == 255.0, 254.5, a)               # :398-399
        out = 0.434294481 * np.log(255.0 / (255.0 - a))  # :400
    else:
        a = np.where(a == 0.0, 0.5, a)                   # :402-403
        out = 0.434294481 * np.log(255.0 / a)            # :404
    return float(out[0]) if scalar else out


