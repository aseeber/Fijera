"""TRANSCRIPTION — ij/measure/CurveFitter.java: the evaluator, and the one fit with no minimizer.

`CurveFitter` is a 1,500-line least-squares fitter over a `Minimizer`. What a *calibrated
image* needs from it is one static method — `CurveFitter.f(fitType, params, x)` — because
`Calibration.makeCTable` builds its lookup table by calling it once per pixel value
(`Calibration.java:376`, `:389`) and `Calibration.getCValue` calls it directly for a
coefficient-backed function (`:411`, `:431`).

So this module began as `f` and the fourteen constants that bound the range `Calibration`
accepts, and its header said in as many words: *"**The fitting is not here and is not owed**:
nothing in PyFiji fits a curve, and `Analyze ▸ Calibrate...` — the one command that would — is
not built. When it is, the fitter goes in this file beside `f`."*

THE FITTER ARRIVED FOR A DIFFERENT ROW, AND IT COST NO `Minimizer`
=================================================================

[#428](https://github.com/aseeber/PyFiji/issues/428) is what came first, and not
`Calibrate...`: `FractalBoxCounter.plot:194-196` is

    CurveFitter cf = new CurveFitter(Tools.toDouble(sizes), Tools.toDouble(boxCountSums));
    cf.doFit(CurveFitter.STRAIGHT_LINE);
    double[] p = cf.getParams();

and `doFit`'s **first branch has no minimizer in it at all** (`:214-218`):

    if (this.fitType == STRAIGHT_LINE) {    // no minimizer needed
        finalParams = new double[] {0, 0, 0};
        doRegression(finalParams);
        linearRegressionUsed = true;
    } else { ... minimizer.minimize(...) ... }

`STRAIGHT_LINE` is the one fit type of twenty-five whose parameters are *both* regression
parameters — `getOffsetAndFactorParams:1189-1194` gives it `offsetParam=0`, `factorParam=1`
and `hasSlopeParam=true`, so `numRegressionParams` is 2 of 2 and `doRegression` computes the
whole answer in one pass over the data. So the class's simplex, its 25-way
`makeInitialParamsAndVariations`, and `ij.measure.Minimizer` are all **still absent and still
named** (`CurveFitter.do_fit` raises for every other fit type), and this row is answered
anyway. A fitter arriving without its minimizer is the shape the old header did not predict.

**What `Analyze ▸ Calibrate...` would still need is everything else**, so nothing here should
be read as that row moving: `Calibrator` offers **fourteen** fit types
(`calibrator.function_list`, `Calibrator.java:336-349`), thirteen of which end in
`minimizer.minimize`.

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

import math
import os
import time

import numpy as np

from pyfiji.ij1 import minimizer as minimizer_mod
from pyfiji.ij1.macro_builtins_str_math import (
    _jceil as _cf_ceil,
    _jcos as _cf_cos,
    _jfloor as _cf_floor,
    _jmath_round as _cf_math_round,
    _jmax as _cf_max,
    _jmax_array as _cf_np_max,
    _jmin as _cf_min,
    _jmin_array as _cf_np_min,
    _jpow as _cf_pow,
    _jpow_array as _cf_np_pow,
    _jsin as _cf_sin,
    _jtan as _cf_tan,
)

# CurveFitter.java:51-56, :121-123.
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
INV_RODBARD = 14
EXP_REGRESSION = 15
POWER_REGRESSION = 16
POLY5 = 17
POLY6 = 18
POLY7 = 19
POLY8 = 20
GAUSSIAN_NOOFFSET = 21
EXP_RECOVERY_NOOFFSET = 22
CHAPMAN = 23
ERF = 24

CUSTOM = 100                                                  # :121
GAUSSIAN_INTERNAL = 101                                       # :122
RODBARD_INTERNAL = 102                                        # :123

#: `CurveFitter.fitList`, `:71-79` — the **display names** of all twenty-five fits, in
#: `fitType` order, verbatim.
#:
#: The twenty-five constants above stop at `EXP_RECOVERY` and say why; this list does not,
#: and the difference is not an inconsistency. A constant names an arm of `f`, so declaring
#: one above `Calibration`'s gate would claim an evaluator this module does not have. A
#: *name* is a string in a `Choice`, and `Analyze ▸ Calibrate...` reads **fourteen** of these
#: — `Calibrator.getFunctionList:336-349` copies `fitList[0..nFits-1]` where
#: `nFits = Calibration.EXP_RECOVERY+1`, and `showDialog:84` reads `fitList[function]` for
#: a calibration already in force. Slicing a list PyFiji holds whole is what makes the
#: fourteen exactly ij1's fourteen rather than fourteen strings retyped at the call site.
#:
#: **This sentence said *eleven* from #92 until
#: [#428](https://github.com/aseeber/PyFiji/issues/428)**, while `calibrator.function_list`'s
#: own docstring said *"fourteen fit names"* and `calibrator.N_FITS` sliced correctly.
#: `EXP_RECOVERY+1` is 14 and always was. Nothing could tell: the figure was prose about a list
#: the code slices by a constant, so it had no reader — `CONTEXT.md`'s rule about a number with
#: no oracle, found by reading the paragraph rather than by any ratchet.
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

#: `CurveFitter.sortedTypes`, `:59-68` — ij1's own comment is *"Nicer sequence of the
#: built-in function types"*, and it is a **permutation of all twenty-five** rather than a
#: subset: every index 0..24 appears exactly once, which `tests/test_fitter.py` §2 derives
#: from the pinned file rather than trusting this tuple.
#:
#: It exists here for one reader, `Fitter.java:47-48`'s `Choice` loop, which walks
#: `fitList[sortedTypes[i]]` and so offers the polynomials together, the two power fits
#: together and the two Rodbards together where `FIT_LIST`'s own order interleaves them.
#: `ij1/fitter.py`'s header drew exactly this line in #329 and drew it the other way —
#: *"a `Choice`'s item order is a fact about the widget this module does not build"* — and
#: [#588](https://github.com/aseeber/PyFiji/issues/588) is the ticket that builds the widget,
#: so the constant moves here with its reader rather than being retyped beside it.
SORTED_TYPES = (
    0, 1, 2, 3,                                                   # :59, STRAIGHT_LINE..POLY4
    17, 18, 19, 20,                                               # :60, POLY5..POLY8
    5, 16,                                                        # :61, POWER, POWER_REGRESSION
    4, 15, 11,                                    # :62, EXPONENTIAL, EXP_REGRESSION, EXP_WITH_OFFSET
    13, 22,                                       # :63, EXP_RECOVERY, EXP_RECOVERY_NOOFFSET
    6, 9,                                                         # :64, LOG, LOG2
    12, 21, 24,                                   # :65, GAUSSIAN, GAUSSIAN_NOOFFSET, ERF
    7, 10, 14,                                    # :66, RODBARD, RODBARD2, INV_RODBARD
    8, 23,                                                        # :67, GAMMA_VARIATE, CHAPMAN
)

#: `CurveFitter.fList`, `:82-97` — the **equations**, one per fit type, in `fitType` order.
#: `getFormula()` indexes this and `getResultString()`'s first line prints it, so a fit's
#: formula is a lookup and not a derivation. `RODBARD2`'s entry is the one that carries two
#: equations in one string, ij1's own bracketed note about which way round it solves.
F_LIST = (
    "y = a+bx", "y = a+bx+cx^2",                                  # :83
    "y = a+bx+cx^2+dx^3", "y = a+bx+cx^2+dx^3+ex^4",              # :84
    "y = a*exp(bx)", "y = a*x^b", "y = a*ln(bx)",                 # :85
    "y = d+(a-d)/(1+(x/c)^b)", "y = b*(x-a)^c*exp(-(x-a)/d)",     # :86
    "y = a+b*ln(x-c)", "x = d+(a-d)/(1+(y/c)^b) [y = c*((x-a)/(d-x))^(1/b)]",   # :87
    "y = a*exp(-bx) + c", "y = a + (b-a)*exp(-(x-c)*(x-c)/(2*d*d))",            # :88
    "y = a*(1-exp(-b*x)) + c", "y = c*((x-a)/(d-x))^(1/b)",       # :89
    "y = a*exp(bx)", "y = a*x^b",                                 # :90
    "y = a+bx+cx^2+dx^3+ex^4+fx^5", "y = a+bx+cx^2+dx^3+ex^4+fx^5+gx^6",        # :91
    "y = a+bx+cx^2+dx^3+ex^4+fx^5+gx^6+hx^7",                     # :92
    "y = a+bx+cx^2+dx^3+ex^4+fx^5+gx^6+hx^7+ix^8",                # :92
    "y = a*exp(-(x-b)*(x-b)/(2*c*c))",                            # :93
    "y = a*(1-exp(-b*x))",                                        # :94
    "y = a*(1-exp(-b*x))^c",                                      # :95
    "y = a+b*erf((x-c)/d)",                                       # :96
)

#: `CurveFitter.fMacro`, `:100-115` — the same twenty-five functions written as **macro
#: language**, which `getMacroCode()` answers and `getResultString()`'s second line prints.
#: Two entries of this table and of `F_LIST` disagree about more than syntax: ij1's own
#: javadoc at `:767-771` warns that the macro code *"is not neccessarily the equation acutally
#: used for the fit"* for the linear-regression types and `RODBARD2`, whose `F_LIST` entry is
#: solved for `x` and whose macro code is solved for `y`.
F_MACRO = (
    "y = a+x*b", "y = a+x*(b+x*c)",                               # :101
    "y = a+x*(b+x*(c+x*d))", "y = a+x*(b+x*(c+x*(d+x*e)))",       # :102
    "y = a*Math.exp(b*x)", "y = a*Math.pow(x,b)", "y = a*Math.log(b*x)",        # :103
    "y = d+(a-d)/(1+Math.pow(x/c,b))", "y = b*Math.pow(x-a,c)*Math.exp(-(x-a)/d)",   # :104
    "y = a+b*Math.log(x-c)", "y = c*Math.pow((x-a)/(d-x),1/b)",   # :105
    "y = a*Math.exp(-b*x)+c", "y = a+(b-a)*Math.exp(-(x-c)*(x-c)/(2*d*d))",     # :106
    "y = a*(1-Math.exp(-b*x))+c", "y = c*Math.pow((x-a)/(d-x),1/b)",            # :107
    "y = a*Math.exp(b*x)", "y = a*Math.pow(x,b)",                 # :108
    "y = a+x*(b+x*(c+x*(d+x*(e+x*f))))",                          # :109
    "y = a+x*(b+x*(c+x*(d+x*(e+x*(f+x*g)))))",                    # :109
    "y = a+x*(b+x*(c+x*(d+x*(e+x*(f+x*(g+x*h))))))",              # :110
    "y = a+x*(b+x*(c+x*(d+x*(e+x*(f+x*(g+x*(h+x*i)))))))",        # :110
    "y = a*Math.exp(-(x-b)*(x-b)/(2*c*c))",                       # :111
    "y = a*(1-Math.exp(-b*x))",                                   # :112
    "y = a*Math.pow(1-Math.exp(-b*x),c)",                         # :113
    "y = a+b*Math.erf((x-c)/d)",                                  # :114
)

#: `Minimizer.SUCCESS` / `Minimizer.INITIALIZATION_FAILURE`, `Minimizer.java:69, :74`.
MINIMIZER_SUCCESS = minimizer_mod.SUCCESS
MINIMIZER_INITIALIZATION_FAILURE = minimizer_mod.INITIALIZATION_FAILURE

#: `Minimizer.STATUS_STRING`, `Minimizer.java:86-91`.
MINIMIZER_STATUS_STRING = minimizer_mod.STATUS_STRING


def get_sorted_fit_list() -> tuple[str, ...]:
    """`CurveFitter.getSortedFitList()`, `CurveFitter.java:783-791`."""
    return tuple(FIT_LIST[SORTED_TYPES[i]] for i in range(len(FIT_LIST)))  # :786-787


def get_num_params(fit_type: int | str) -> int:
    """`CurveFitter.getNumParams(int)` / `getNumParams(String)`, `CurveFitter.java:396-439`."""
    if isinstance(fit_type, str):                             # :427-439
        from pyfiji.ij1.tokenizer import Tokenizer

        pgm = Tokenizer().tokenize(fit_type)                  # :428
        if not pgm.has_word("y") or not pgm.has_word("x"):    # :429
            return 0                                          # :430
        count = 0                                             # :432
        for name in ("a", "b", "c", "d", "e", "f"):           # :431, :433
            if pgm.has_word(name):                            # :434
                count += 1                                    # :435
        return count                                          # :438
    if fit_type == STRAIGHT_LINE:                             # :398
        return 2
    if fit_type == POLY2:                                     # :399
        return 3
    if fit_type == POLY3:                                     # :400
        return 4
    if fit_type == POLY4:                                     # :401
        return 5
    if fit_type == POLY5:                                     # :402
        return 6
    if fit_type == POLY6:                                     # :403
        return 7
    if fit_type == POLY7:                                     # :404
        return 8
    if fit_type == POLY8:                                     # :405
        return 9
    if fit_type in (EXPONENTIAL, EXP_REGRESSION):             # :406
        return 2
    if fit_type in (POWER, POWER_REGRESSION):                 # :407
        return 2
    if fit_type == EXP_RECOVERY_NOOFFSET:                     # :408
        return 2
    if fit_type == LOG:                                       # :409
        return 2
    if fit_type == LOG2:                                      # :410
        return 3
    if fit_type == GAUSSIAN_NOOFFSET:                         # :411
        return 3
    if fit_type == EXP_RECOVERY:                              # :412
        return 3
    if fit_type == CHAPMAN:                                   # :413
        return 3
    if fit_type == EXP_WITH_OFFSET:                           # :414
        return 3
    if fit_type in (RODBARD, RODBARD2, INV_RODBARD, RODBARD_INTERNAL):  # :415
        return 4
    if fit_type == GAMMA_VARIATE:                             # :416
        return 4
    if fit_type in (GAUSSIAN, GAUSSIAN_INTERNAL):             # :417
        return 4
    if fit_type == ERF:                                       # :418
        return 4
    return 0                                                  # :420


def get_max(array) -> int:
    """`CurveFitter.getMax(double[])`, `CurveFitter.java:1379-1389`."""
    maximum = float(array[0])                                 # :1380
    index = 0                                                 # :1381
    for i in range(1, len(array)):                            # :1382
        val = float(array[i])
        if maximum < val:                                     # :1383
            maximum = val                                     # :1384
            index = i                                         # :1385
    return index                                              # :1388


def get_fit_code(fit_name: str) -> int:
    """`CurveFitter.getFitCode(String)`, `:794-803` — a name back to its `fitType`, or `-1`.

    ij1 memoises the inverse of `fitList` into a `Hashtable` on first use (`:795-800`); a
    `tuple.index` over twenty-five strings is the same answer without the static, and the
    static is one this port cannot observe — `namesTable` has no reader but this method.

    **`-1` is not an error here, it is `Fitter`'s `*User-defined*` arm.**
    `Fitter.java:248` is `CurveFitter.getFitCode(fit.getSelectedItem())` over a `Choice` whose
    last item is a literal that is in no fit list, and `-1` is `Fitter.USER_DEFINED` (`:39`) —
    so the one caller in the tree depends on the miss, which is why this returns rather than
    raising. `FIT_LIST` has no duplicate entries, so the first index is the only one.
    """
    try:
        return FIT_LIST.index(fit_name)                           # :801-802
    except ValueError:
        return -1                                                 # :802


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


def _ij_erf_array(x: np.ndarray) -> np.ndarray:
    """`IJMath.erf(double)`, `ij/util/IJMath.java:18-32`, vectorized over `x`."""
    a = 0.05857895078654250866288                           # IJMath.java:5
    b = -0.00626245895772819579                               # IJMath.java:6
    c = -0.00299946450696036814                               # IJMath.java:7
    d = 0.289389696496082416                                  # IJMath.java:8
    e = 0.0539962589851632982                                 # IJMath.java:9
    f_c = 0.00508516909930653109                              # IJMath.java:10
    g = 0.000215969713046142876                               # IJMath.java:11
    h = -0.000225663858340491571                              # IJMath.java:12
    i = -3.06833213472529049e-7                               # IJMath.java:13
    two_over_sqrt_pi = 2.0 / math.sqrt(math.pi)
    x2 = x * x                                                # IJMath.java:19
    small = x2 < 1e-8                                         # IJMath.java:20
    taylor = two_over_sqrt_pi * x * (1.0 + x2 * (-1.0 / 3.0 + x2 * (1.0 / 10.0)))  # IJMath.java:21
    safe_x2 = np.where(x2 > 36.0, 0.0, x2)
    safe_x = np.where(x2 > 36.0, 0.0, x)
    inner = safe_x * (
        (two_over_sqrt_pi - a) + a
        * (1.0 + safe_x2 * safe_x2 * (b + safe_x2 * (c + safe_x2 * (h + safe_x2 * i))))
        / (1.0 + safe_x2 * (d + safe_x2 * (e + safe_x2 * (f_c + safe_x2 * g))))
    )
    approx = np.where(x2 > 36.0, 1.0, np.sqrt(1.0 - np.exp(-(inner * inner))))  # IJMath.java:22-26
    signed = np.where(x > 0.0, approx, -approx)               # IJMath.java:27
    return np.where(np.isnan(x), np.nan, np.where(small, taylor, signed))


def _f_array(fit_type, p, x):
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        if fit_type == STRAIGHT_LINE:                         # :474-475
            return p[0] + x * p[1]
        if fit_type == POLY2:                                 # :476-477
            return p[0] + x * (p[1] + x * p[2])
        if fit_type == POLY3:                                 # :478-479
            return p[0] + x * (p[1] + x * (p[2] + x * p[3]))
        if fit_type == POLY4:                                 # :480-481
            return p[0] + x * (p[1] + x * (p[2] + x * (p[3] + x * p[4])))
        if fit_type == POLY5:                                 # :482-483
            return p[0] + x * (p[1] + x * (p[2] + x * (p[3] + x * (p[4] + x * p[5]))))
        if fit_type == POLY6:                                 # :484-485
            return p[0] + x * (p[1] + x * (p[2] + x * (p[3] + x * (p[4] + x * (p[5] + x * p[6])))))
        if fit_type == POLY7:                                 # :486-487
            return p[0] + x * (
                p[1] + x * (p[2] + x * (p[3] + x * (p[4] + x * (p[5] + x * (p[6] + x * p[7])))))
            )
        if fit_type == POLY8:                                 # :488-489
            return p[0] + x * (
                p[1] + x * (p[2] + x * (p[3] + x * (p[4] + x * (p[5] + x * (p[6] + x * (p[7] + x * p[8]))))))
            )
        if fit_type in (EXPONENTIAL, EXP_REGRESSION):         # :490-492
            return p[0] * np.exp(p[1] * x)
        if fit_type == EXP_WITH_OFFSET:                       # :493-494
            return p[0] * np.exp(-p[1] * x) + p[2]
        if fit_type == EXP_RECOVERY:                          # :495-496
            return p[0] * (1.0 - np.exp(-p[1] * x)) + p[2]
        if fit_type == EXP_RECOVERY_NOOFFSET:                 # :497-498
            return p[0] * (1.0 - np.exp(-p[1] * x))
        if fit_type == CHAPMAN:                               # :499-502
            return p[0] * np.power(1.0 - np.exp(-p[1] * x), p[2])
        if fit_type == GAUSSIAN:                              # :503-504
            return p[0] + (p[1] - p[0]) * np.exp(
                -(x - p[2]) * (x - p[2]) / (2.0 * p[3] * p[3]))
        if fit_type == GAUSSIAN_INTERNAL:                     # :505-506
            return p[0] + p[1] * np.exp(
                -(x - p[2]) * (x - p[2]) / (2.0 * p[3] * p[3]))
        if fit_type == GAUSSIAN_NOOFFSET:                     # :507-508
            return p[0] * np.exp(
                -(x - p[1]) * (x - p[1]) / (2.0 * p[2] * p[2]))
        if fit_type in (POWER, POWER_REGRESSION):             # :509-511
            return p[0] * np.power(x, p[1])
        if fit_type == LOG:                                   # :512-515
            # **`x == 0` is `-1000*p[0]` and not an infinity**, which is a sentinel rather than
            # arithmetic — and it is the value a calibration table's entry 0 gets.
            return np.where(x == 0.0, -1000.0 * p[0],
                            p[0] * np.log(p[1] * np.where(x == 0.0, 1.0, x)))
        if fit_type == RODBARD:                               # :516-518
            ex = np.power(x / p[2], p[1])
            return p[3] + (p[0] - p[3]) / (1.0 + ex)
        if fit_type == RODBARD_INTERNAL:                      # :519-521
            ex = np.power(x / p[2], p[1])
            return p[3] + p[0] / (1.0 + ex)
        if fit_type == GAMMA_VARIATE:                         # :522-530
            if p[1] <= 0 or p[2] <= 0 or p[3] <= 0:
                # :524-526 — **the parameter tests come after the `p[0] >= x` return**, so a
                # bad parameter set still answers 0.0 below the offset and NaN above it.
                return np.where(p[0] >= x, 0.0, np.nan)
            pw = np.power(x - p[0], p[2])
            e = np.exp(-(x - p[0]) / p[3])
            return np.where(p[0] >= x, 0.0, p[1] * pw * e)
        if fit_type == LOG2:                                  # :531-536
            tmp = x - p[2]
            return np.where(tmp <= 0, np.nan,
                            p[0] + p[1] * np.log(np.where(tmp <= 0, 1.0, tmp)))
        if fit_type in (INV_RODBARD, RODBARD2):               # :537-547
            bad = (p[3] - x < 2 * JAVA_DOUBLE_MIN_VALUE) | (x < p[0])
            safe = np.where(bad, 1.0, (x - p[0]) / np.where(bad, 1.0, p[3] - x))
            fallback = np.nan if fit_type == INV_RODBARD else 0.0
            return np.where(bad, fallback, np.power(safe, _jdiv(1.0, float(p[1]))) * p[2])
        if fit_type == ERF:                                   # :547-548
            return p[0] + p[1] * _ij_erf_array((x - p[2]) / p[3])
        # :549-550 — `default: return 0.0`.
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


def _jdiv(a: float, b: float) -> float:
    """`a/b` as Java's `double` division: `±Infinity` or `NaN` for a zero divisor.

    Python raises `ZeroDivisionError` where Java answers, and **both zero divisors below are
    reachable from real data**: `sumX2 - sumX*sumX/sumWeights` is exactly zero whenever every
    `x` is the same — `count(size)` at one box size is a one-point fit — and `sumWeights` is
    zero for an empty fit, which `CurveFitter(new double[0], new double[0])` makes. ij1 then
    falls into `doRegression:918-919`'s `isNaN || isInfinite` guard and answers a slope of 0;
    a transcription that raised would never reach that guard, so the guard would read as
    unreachable code and the row would abort where ij1 fits a flat line.

    Written as `numpy` rather than as a branch on `b == 0` so that the sign of a zero divisor
    decides the sign of the infinity, which is IEEE 754's rule and Java's: `1.0/-0.0` is
    `-Infinity`. Nothing in this class's callers makes a negative zero today; a branch that
    got it wrong would be a rule nothing could fail on.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.float64(a) / np.float64(b))


def _sqr(v: float) -> float:
    """`CurveFitter.sqr(double)`, `:1178` — `x*x`, and it is a real method rather than an idiom.

    Kept as a function because `doRegression:923-929` calls it four times across two
    expressions that have to associate the same way in both languages, and `v ** 2` in Python
    is not spelled the same as a multiply for every value (it is for these, and that is a fact
    about doubles rather than about the source).
    """
    return v * v


def _min_max(values) -> tuple[float, float]:
    """`Tools.getMinMax(double[])` / `Tools.getMinMax(float[])`, Tools.java:59-107."""
    lo = hi = float("nan")                                    # :60-61, :86-87
    it = iter(values)
    for v in it:                                              # :63-68, :88-95
        vf = float(v)
        if not np.isnan(vf):
            lo = hi = vf
            break
    for v in it:                                              # :70-76, :96-102
        vf = float(v)
        if vf < lo:
            lo = vf
        elif vf > hi:
            hi = vf
    return lo, hi


class CurveFitter:
    """`ij.measure.CurveFitter`, `CurveFitter.java:49-1462`."""

    def __init__(self, x_data, y_data):
        """`CurveFitter(double[], double[])`, `:159-183` — and it **drops NaN pairs**."""
        xs = np.asarray(x_data, dtype=np.float64).ravel()
        ys = np.asarray(y_data, dtype=np.float64).ravel()
        with np.errstate(invalid="ignore"):
            keep = ~np.isnan(xs + ys)                     # :162, :173
        #: `:166-167` / `:179-180`.
        self.x_data = np.array(xs[keep], dtype=np.float64)
        self.y_data = np.array(ys[keep], dtype=np.float64)
        self.x_data_save = None                           # :128
        self.y_data_save = None                           # :128
        #: `:182` — the length **after** the filter.
        self.num_points = int(self.x_data.size)
        #: `:125`, `-1` for *no fit has been asked for*.
        self.fit_type = -1
        self.y_sign = 0.0                                 # :130
        #: `:131-132` — `Double.NaN`, not zero.
        self.sum_y = float("nan")
        self.sum_y2 = float("nan")
        self.sum_weights = float("nan")
        #: `:127` — no weights.
        self.weights = None
        self.num_params = 0                               # :133
        self.initial_params = None                        # :134
        self.initial_param_variations = None              # :135
        self.minimizer_initial_params = None              # :136
        self.minimizer_initial_param_variations = None    # :137
        self.max_rel_error = 1e-10                        # :138
        self.time = 0                                     # :139
        self.custom_param_count = 0                       # :140
        self.custom_formula = None                        # :141
        self._user_function = None                        # :142
        self.macro = None                                 # :143
        self.macro_start_program_counter = 0              # :144
        self._compiled_custom_scalar = None
        self._compiled_custom_vec = None
        self._compiled_context = None
        self.num_regression_params = 0                    # :145
        self.offset_param = -1                            # :146
        self.factor_param = -1                            # :147
        self.has_slope_param = False                      # :148
        self.final_params = None                          # :149
        self.linear_regression_used = False               # :150
        self.restrict_power = False                       # :151
        self.minimizer = minimizer_mod.Minimizer()        # :152
        self.minimizer_status = MINIMIZER_INITIALIZATION_FAILURE  # :153
        self.error_string = None                          # :154

    def do_fit(self, fit_type: int, show_settings: bool = False) -> None:
        """`doFit(int)` / `doFit(int, boolean)`, `CurveFitter.java:190-262`."""
        if not (STRAIGHT_LINE <= fit_type < len(FIT_LIST) or fit_type == CUSTOM):  # :201
            raise ValueError("Invalid fit type")              # :202
        if fit_type == CUSTOM and self.macro is None and self._user_function is None:  # :203
            raise ValueError("No custom formula!")            # :204
        self.fit_type = fit_type                              # :205
        self.linear_regression_used = False
        self.error_string = None
        if self._is_modified_fit_type(fit_type):              # :206
            if not self._prepare_modified_fit_type(fit_type):  # :207
                return
        self.num_params = self.get_num_params()               # :208
        if fit_type != CUSTOM:                                # :209
            self._get_offset_and_factor_params()              # :210
        self._calculate_sum_y_and_y2()                        # :212
        start_time = time.time()                              # :213
        if self.fit_type == STRAIGHT_LINE:                    # :214
            self.final_params = np.zeros(3, dtype=np.float64)  # :215
            self._do_regression(self.final_params)            # :216
            self.linear_regression_used = True                # :217
        else:                                                 # :218
            self.minimizer.set_function(                      # :219
                self, self.num_params - self.num_regression_params)
            self.minimizer.set_extra_array_elements(self.num_regression_params)  # :220
            if self.macro is not None:                        # :221
                self.minimizer.set_maximum_threads(1)
            if not self._make_initial_params_and_variations(fit_type):  # :222
                return                                        # :223
            if show_settings:                                 # :224
                self._settings_dialog()
            if self.num_regression_params > 0:                # :225
                self._modify_initial_params_and_variations()  # :226
            else:                                             # :227
                self.minimizer_initial_params = self.initial_params  # :228
                self.minimizer_initial_param_variations = self.initial_param_variations  # :229
            start_time = time.time()                          # :231
            max_abs_error = min(1e-6, self.max_rel_error) * math.sqrt(self.sum_y2)  # :236
            self.minimizer.set_max_error(self.max_rel_error, max_abs_error)  # :237
            self.minimizer_status = self.minimizer.minimize(  # :242
                self.minimizer_initial_params, self.minimizer_initial_param_variations)
            self.final_params = self.minimizer.get_params()   # :243
            if self.num_regression_params > 0:                # :244
                self._minimizer_params_to_full_params(self.final_params, False)  # :245
        if self._is_modified_fit_type(fit_type):              # :247
            self._post_process_modified_fit_type(fit_type)    # :248
        if fit_type == ERF:                                   # :249
            if self.final_params[3] < 0:                      # :250
                self.final_params[1] = -self.final_params[1]  # :251
                self.final_params[3] = -self.final_params[3]  # :252
        if fit_type == GAUSSIAN:                              # :256
            self.final_params[3] = abs(float(self.final_params[3]))  # :257
        elif fit_type == GAUSSIAN_NOOFFSET:                   # :258
            self.final_params[2] = abs(float(self.final_params[2]))  # :259
        self.time = int((time.time() - start_time) * 1000)    # :261

    def do_custom_fit(
        self, equation: str, initial_params=None, show_settings: bool = False
    ) -> int:
        """`doCustomFit(String, double[], boolean)`, `CurveFitter.java:276-299`."""
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, _jit_signature

        self.custom_formula = None                            # :277
        self.macro = None
        self._user_function = None
        self._compiled_custom_scalar = None
        self._compiled_custom_vec = None
        self._compiled_context = None
        self.custom_param_count = get_num_params(equation)    # :278
        if self.custom_param_count == 0:                      # :279
            return 0                                          # :280
        self.custom_formula = equation                        # :281
        code = (                                              # :282-285
            "var x, a, b, c, d, e, f;\n"
            + "function dummy() {}\n"
            + equation + ";\n"
        )
        self.macro_start_program_counter = 21                 # :286
        self.macro = Interpreter()                            # :287
        try:                                                  # :288
            self.macro.run_with_argument(code, None)          # :289
        except MacroCanceled:                                 # :290-291
            pass
        except Exception as exc:                              # :290-292
            IJ.log(str(exc))
            self.macro = None
            return 0
        if self.macro.was_error():                            # :294
            return 0                                          # :295
        if os.environ.get("FIJERA_NO_MACRO_JIT") != "1":
            try:
                compiled = _compile_custom_equation(
                    self.macro,
                    self.macro_start_program_counter,
                    self.custom_param_count,
                )
            except (SyntaxError, RecursionError):
                # A valid flat IJ1 expression may exceed Python's nesting limits.
                compiled = None
            if compiled is not None:
                self._compiled_custom_scalar, self._compiled_custom_vec = compiled
                pgm = self.macro.pgm
                start_pc = self.macro_start_program_counter
                signature = _jit_signature(pgm, start_pc, pgm.pc - 1)
                self._compiled_context = (self.macro, pgm, start_pc, signature)
        self.initial_params = initial_params                  # :296
        self.do_fit(CUSTOM, show_settings)                    # :297
        return self.custom_param_count                        # :298

    def do_custom_fit_function(
        self, user_function, num_params: int, formula: str | None = None,
        initial_params=None, initial_param_variations=None, show_settings: bool = False,
    ) -> None:
        """`doCustomFit(UserFunction, int, String, double[], double[], boolean)`, `CurveFitter.java:327-335`."""
        self.macro = None
        self._compiled_custom_scalar = None
        self._compiled_custom_vec = None
        self._compiled_context = None
        self._user_function = user_function                   # :329
        self.custom_param_count = int(num_params)             # :330
        self.initial_params = initial_params                  # :331
        self.initial_param_variations = initial_param_variations  # :332
        self.custom_formula = "(defined in plugin)" if formula is None else formula  # :333
        self.do_fit(CUSTOM, show_settings)                    # :334

    def set_initial_parameters(self, initial_params) -> None:
        """`setInitialParameters(double[])`, `CurveFitter.java:338-340`."""
        self.initial_params = (                               # :339
            None if initial_params is None
            else [float(v) for v in initial_params]
        )

    def set_weights(self, weights) -> None:
        """`setWeights(double[])`, `CurveFitter.java:346-348`."""
        self.weights = (                                      # :347
            None if weights is None
            else np.asarray(weights, dtype=np.float64).ravel()
        )

    def get_minimizer(self) -> minimizer_mod.Minimizer:
        """`getMinimizer()`, `CurveFitter.java:353-355`."""
        return self.minimizer                                 # :354

    def set_offset_multiply_slope_params(
        self, offset_param: int, multiply_param: int, slope_param: int
    ) -> None:
        """`setOffsetMultiplySlopeParams(int, int, int)`, `CurveFitter.java:372-383`."""
        if multiply_param >= 0 and slope_param >= 0:          # :373
            raise ValueError(                                 # :374
                "CurveFitter: only one of multiplyParam and slopeParam may be given (i.e., >=0)")
        self.offset_param = int(offset_param)                 # :375
        self.has_slope_param = slope_param >= 0               # :376
        self.factor_param = int(slope_param) if self.has_slope_param else int(multiply_param)  # :377
        self.num_regression_params = 0                        # :378
        if self.factor_param >= 0 and self.factor_param == self.offset_param:  # :379
            raise ValueError(                                 # :380
                "CurveFitter: offsetParam and slopeParam/factorParam must be different")
        if self.offset_param >= 0:                            # :381
            self.num_regression_params += 1
        if self.factor_param >= 0:                            # :382
            self.num_regression_params += 1

    def get_num_params(self) -> int:
        """`getNumParams()`, `CurveFitter.java:387-392`."""
        if self.fit_type == CUSTOM:                           # :388
            return self.custom_param_count                    # :389
        return get_num_params(self.fit_type)                  # :391

    def get_params(self):
        """`getParams()`, `CurveFitter.java:560-562`."""
        return self.minimizer.get_params() if self.final_params is None else self.final_params  # :561

    def _can_use_compiled_equation(self) -> bool:
        from pyfiji.ij1.interpreter import _jit_signature

        if self._compiled_context is None:
            return False
        macro, pgm, start_pc, signature = self._compiled_context
        return (
            self.macro is macro
            and macro.pgm is pgm
            and self.macro_start_program_counter == start_pc
            and os.environ.get("FIJERA_NO_MACRO_JIT") != "1"
            and _jit_signature(pgm, start_pc, pgm.pc - 1) == signature
        )

    def f(self, p_or_x, x=None):
        """`f(double)` / `f(double[], double)`, `CurveFitter.java:443-469`."""
        if x is None:                                         # :443-447
            if self.final_params is None:                     # :444
                self.final_params = self.minimizer.get_params()  # :445
            return self.f(self.final_params, p_or_x)          # :446
        p = p_or_x
        if self.fit_type != CUSTOM:                           # :452
            return f(self.fit_type, p, x)                     # :453
        if self._compiled_custom_scalar is not None and self._can_use_compiled_equation():
            if isinstance(x, (int, float, np.floating, np.integer)):
                return float(self._compiled_custom_scalar(p, float(x)))
            xa = np.asarray(x, dtype=np.float64)
            if xa.ndim == 0:
                return float(self._compiled_custom_scalar(p, float(xa)))
            if xa.ndim == 1:
                if self._compiled_custom_vec is None:
                    return np.array([self._compiled_custom_scalar(p, float(xi)) for xi in xa])
                with np.errstate(all="ignore"):
                    return self._compiled_custom_vec(p, xa)
        xa = np.asarray(x, dtype=np.float64)
        scalar = xa.ndim == 0
        xs = np.atleast_1d(xa)
        if self.macro is None:                                # :455
            fn = self._user_function
            call = (
                fn.user_function if hasattr(fn, "user_function")
                else (fn.userFunction if hasattr(fn, "userFunction") else fn)
            )
            out = np.array([float(call(p, float(xi))) for xi in xs], dtype=np.float64)  # :456
        else:                                                 # :457-467
            out = np.empty(xs.size, dtype=np.float64)
            for idx, xi in enumerate(xs):
                self.macro.set_variable("x", float(xi))       # :458
                self.macro.set_variable("a", float(p[0]))     # :459
                if self.custom_param_count > 1:               # :460
                    self.macro.set_variable("b", float(p[1]))
                if self.custom_param_count > 2:               # :461
                    self.macro.set_variable("c", float(p[2]))
                if self.custom_param_count > 3:               # :462
                    self.macro.set_variable("d", float(p[3]))
                if self.custom_param_count > 4:               # :463
                    self.macro.set_variable("e", float(p[4]))
                if self.custom_param_count > 5:               # :464
                    self.macro.set_variable("f", float(p[5]))
                self.macro.run(self.macro_start_program_counter)  # :465
                out[idx] = float(self.macro.get_variable("y"))    # :466
        return float(out[0]) if scalar else out

    def get_sum_y(self) -> float:
        """`getSumY()` — the field `calculateSumYandY2` writes, `NaN` until it runs.

        Present so that `:212`'s statement has an observable at all (see `do_fit` on why its
        result is unread by this fit), and so the `NaN` initialiser is a measurable fact rather
        than a comment.
        """
        return self.sum_y

    def get_sum_y2(self) -> float:
        """`getSumY2()`. See `get_sum_y`."""
        return self.sum_y2

    # ------------------------------------------------- what the fit reports, :560-803
    #
    # Every method below is reached from `getResultString:656-677`, which is the one thing
    # `Fitter.doFit:119` does with a finished fit that is not a plot. They arrived with
    # [#588](https://github.com/aseeber/PyFiji/issues/588) and the module's old header rule
    # still holds over them: *a method transcribed with no caller and no reference row is
    # arithmetic nothing grades*. These have a caller now.

    def get_x_points(self):
        """`getXPoints()`, `:731-733` — `xData`, which is the array **after** the NaN filter.

        ij1 hands back the field by reference and a caller could write through it; this hands
        back the same array object for the same reason `__init__` copies the caller's — the
        aliasing ij1 has is between the fitter and its *caller*, not between two fitters.
        """
        return self.x_data

    def get_y_points(self):
        """`getYPoints()`, `:736-738`. See `get_x_points`."""
        return self.y_data

    def get_fit(self) -> int:
        """`getFit()`, `:741-743` — the `fitType` of the fit that was performed, or `-1`."""
        return self.fit_type

    def get_name(self) -> str:
        """`getName()`, `:746-754` — `fitList[fitType]`, the fit's display name."""
        if self.fit_type == CUSTOM:                           # :747
            return "User-defined"                             # :748
        if self.fit_type == GAUSSIAN_INTERNAL:                # :749
            self.fit_type = GAUSSIAN                          # :750
        elif self.fit_type == RODBARD_INTERNAL:               # :751
            self.fit_type = RODBARD                           # :752
        return FIT_LIST[self.fit_type]                        # :753

    def get_formula(self) -> str:
        """`getFormula()`, `:757-765` — `fList[fitType]`, the equation."""
        if self.fit_type == CUSTOM:                           # :758
            return self.custom_formula                        # :759
        if self.fit_type == GAUSSIAN_INTERNAL:                # :760
            self.fit_type = GAUSSIAN                          # :761
        elif self.fit_type == RODBARD_INTERNAL:               # :762
            self.fit_type = RODBARD                           # :763
        return F_LIST[self.fit_type]                          # :764

    def get_macro_code(self) -> str:
        """`getMacroCode()`, `:772-780` — `fMacro[fitType]`."""
        if self.fit_type == CUSTOM:                           # :773
            return self.custom_formula                        # :774
        if self.fit_type == GAUSSIAN_INTERNAL:                # :775
            self.fit_type = GAUSSIAN                          # :776
        elif self.fit_type == RODBARD_INTERNAL:               # :777
            self.fit_type = RODBARD                           # :778
        return F_MACRO[self.fit_type]                         # :779

    def get_iterations(self) -> int:
        """`getIterations()`, `:704-706`."""
        if self.linear_regression_used:                       # :705
            return 1
        return self.minimizer.get_iterations()                # :705

    def get_max_iterations(self) -> int:
        """`getMaxIterations()`, `:709-711`."""
        return self.minimizer.get_max_iterations()            # :710

    def set_max_iterations(self, max_iter: int) -> None:
        """`setMaxIterations(int)`, `:714-716`."""
        self.minimizer.set_max_iterations(max_iter)           # :715

    def set_restarts(self, max_restarts: int) -> None:
        """`setRestarts(int)`, `:680-682`."""
        self.minimizer.set_max_restarts(max_restarts)         # :681

    def get_restarts(self) -> int:
        """`getRestarts()`, `:719-721`."""
        return self.minimizer.get_max_restarts()              # :720

    def set_max_error(self, max_rel_error: float) -> None:
        """`setMaxError(double)`, `:686-691`."""
        if math.isnan(max_rel_error):                         # :687
            return
        if max_rel_error > 0.1:                               # :688
            max_rel_error = 0.1
        if max_rel_error < 1e-16:                             # :689
            max_rel_error = 1e-16
        self.max_rel_error = float(max_rel_error)             # :690

    def get_status(self) -> int:
        """`getStatus()`, `:641-643`.

            return linearRegressionUsed ? Minimizer.SUCCESS : minimizerStatus;

        **A straight-line fit is `SUCCESS` by construction and not by inspection**: ij1 never
        looks at the residual, the parameters or the data before answering, so a regression
        over one repeated `x` value — whose slope `doRegression:918-919` sets to zero because
        the denominator was zero — reports success exactly as a good fit does. That is why
        `Fitter.doFit:109-113` tests `Double.isNaN(getSumResidualsSqr())` separately: the
        status cannot carry that news on this arm.
        """
        if self.linear_regression_used:                       # :642
            return MINIMIZER_SUCCESS
        return self.minimizer_status                          # :642

    def get_status_string(self) -> str:
        """`getStatusString()`, `:649-651`.

            return errorString != null ? errorString : minimizer.STATUS_STRING[getStatus()];
        """
        if self.error_string is not None:                     # :650
            return self.error_string
        return MINIMIZER_STATUS_STRING[self.get_status()]     # :650

    def get_residuals(self):
        """`getResiduals()`, `:569-575` — `yData[i] - f(params, xData[i])`, per point.

        ij1's loop is over `xData.length` and not `numPoints`; the two are equal here because
        the constructor's filter makes them so, and the length is kept as ij1 wrote it. The
        docstring at `:564-568` is the part worth transcribing: the residuals are against the
        **real** data even for fit types that transform it first, which is why they and
        `getSumResidualsSqr` can disagree for a power fit and cannot for this one.
        """
        params = self.get_params()                            # :570
        return np.asarray(self.y_data, dtype=np.float64) - self.f(  # :573
            params, np.asarray(self.x_data, dtype=np.float64))

    def get_sum_residuals_sqr(self) -> float:
        """`getSumResidualsSqr()`, `:582-584`."""
        return float(self.get_params()[self.num_params])      # :583

    def get_sd(self) -> float:
        """`getSD()`, `:593-603` — the root-mean-square of the residuals times `sqrt(n/(n-1))`."""
        residuals = self.get_residuals()                      # :594
        n = int(residuals.size)                               # :595
        total = 0.0                                           # :596
        total2 = 0.0
        for value in residuals:                               # :597
            total += float(value)                             # :598
            total2 += float(value) * float(value)             # :599
        std_dev = total2 - _jdiv(total * total, float(n))     # :601
        return float(np.sqrt(_jdiv(std_dev, n - 1.0)))        # :602

    def get_r_squared(self) -> float:
        """`getRSquared()`, `:615-622`."""
        if np.isnan(self.sum_y):                              # :616
            self._calculate_sum_y_and_y2()
        sum_mean_diff_sqr = self.sum_y2 - _jdiv(              # :617
            self.sum_y * self.sum_y, self.sum_weights)
        r_squared = 0.0                                       # :618
        if sum_mean_diff_sqr > 0.0:                           # :619
            r_squared = 1.0 - _jdiv(                          # :620
                self.get_sum_residuals_sqr(), sum_mean_diff_sqr)
        return r_squared                                      # :621

    def get_fit_goodness(self) -> float:
        """`getFitGoodness()`, `:630-639`."""
        if np.isnan(self.sum_y):                              # :631
            self._calculate_sum_y_and_y2()
        sum_mean_diff_sqr = self.sum_y2 - _jdiv(              # :632
            self.sum_y * self.sum_y, self.sum_weights)
        fit_goodness = 0.0                                    # :633
        degrees_of_freedom = self.num_points - self.get_num_params()  # :634
        if sum_mean_diff_sqr > 0.0 and degrees_of_freedom > 0:  # :635
            fit_goodness = 1.0 - (                            # :636
                _jdiv(self.get_sum_residuals_sqr(), sum_mean_diff_sqr)
                * self.num_points / float(degrees_of_freedom)
            )
        return fit_goodness                                   # :638

    def get_result_string(self) -> str:
        """`getResultString()`, `:656-677` — the block `Fitter.doFit:119` writes to the Log."""
        from pyfiji.ij1.ij import d2s

        result = ("\nFormula: " + self.get_formula()          # :657
                  + "\nMacro code: " + self.get_macro_code()  # :658
                  + "\nStatus: " + self.get_status_string())  # :659
        if self.get_status() == MINIMIZER_INITIALIZATION_FAILURE:  # :660
            return result                                     # :661
        if not self.linear_regression_used:                   # :662
            result += (
                "\nNumber of completed minimizations: "
                + str(self.minimizer.get_completed_minimizations())
            )
        result += "\nNumber of iterations: " + str(self.get_iterations())  # :663
        if not self.linear_regression_used:                   # :664
            result += " (max: " + str(self.minimizer.get_max_iterations()) + ")"
        result += ("\nTime: " + str(self.time) + " ms"        # :665
                   + "\nSum of residuals squared: "           # :666
                   + d2s(self.get_sum_residuals_sqr(), 5, 9)
                   + "\nStandard deviation: " + d2s(self.get_sd(), 5, 9)       # :667
                   + "\nR^2: " + d2s(self.get_r_squared(), 5)                  # :668
                   + "\nParameters:")                                          # :669
        p_char = ord("a")                                     # :670
        p_val = self.get_params()                             # :671
        for i in range(self.num_params):                      # :672
            result += "\n\t" + chr(p_char) + " = " + d2s(float(p_val[i]), 5, 9)   # :673
            p_char += 1                                       # :674
        return result                                         # :676

    def set_status_and_esc(self, ij_status_string, check_escape: bool) -> None:
        """`setStatusAndEsc(String, boolean)`, `:699-701`."""
        self.minimizer.set_status_and_esc(ij_status_string, check_escape)  # :700

    def user_function(self, params, dummy: float = 0.0) -> float:
        """`userFunction(double[], double)`, `:812-829`."""
        sum_residuals_sqr = 0.0                               # :813
        if self.num_regression_params == 0:                   # :814
            if (
                self.fit_type == CUSTOM
                and self._compiled_custom_vec is not None
                and (self.weights is None or len(self.weights) >= self.num_points)
                and self._can_use_compiled_equation()
            ):
                n = self.num_points
                if n == 0:
                    return 0.0
                with np.errstate(all="ignore"):
                    fv = self._compiled_custom_vec(params, self.x_data[:n])
                    diff = fv - self.y_data[:n]
                    sq = diff * diff
                    if self.weights is not None:
                        sq = sq * self.weights[:n]
                return float(sum(sq.tolist(), 0.0))
            for i in range(self.num_points):                  # :815
                f_value = float(self.f(params, float(self.x_data[i])))  # :816
                res_sqr = _sqr(f_value - float(self.y_data[i]))  # :817
                if self.weights is not None:                  # :818
                    res_sqr *= float(self.weights[i])
                sum_residuals_sqr += res_sqr                  # :819
        else:                                                 # :822
            self._minimizer_params_to_full_params(params, True)  # :824
            self._do_regression(params)                       # :825
            sum_residuals_sqr = self._full_params_to_minimizer_params(params)  # :826
        return sum_residuals_sqr                              # :828

    def get_plot(self, points: int = 100):
        """`getPlot()` / `getPlot(int)`, `:1391-1460` — build a `Plot` of the fit and data."""
        from pyfiji.ij1 import plot as plot_mod
        from pyfiji.ij1.ij import d2s

        plot_width, plot_height = 600, 350                    # :1396
        red = (255, 0, 0)
        blue = (0, 0, 255)
        x = self.get_x_points()                               # :1397
        y = self.get_y_points()                               # :1398
        if self.get_status() == MINIMIZER_INITIALIZATION_FAILURE:  # :1399
            p_plot = plot_mod.Plot(self.get_formula(), "X", "Y")   # :1400
            p_plot.set_color(red, red)                        # :1401
            p_plot.add_points(x, y, None, plot_mod.CIRCLE)    # :1402
            p_plot.set_color(blue)                            # :1403
            p_plot.set_frame_size(plot_width, plot_height)    # :1404
            p_plot.add_label(0.02, 0.1, self.get_name())      # :1405
            p_plot.add_label(0.02, 0.2, self.get_status_string())  # :1406
            return p_plot                                     # :1407
        npoints = int(points)                                 # :1409
        if npoints < len(x):                                  # :1410-1411
            npoints = len(x)
        if npoints > 1000:                                    # :1412-1413
            npoints = 1000
        xmin, xmax = _min_max(x)                              # :1414-1415
        if points == 256:                                     # :1416-1420
            npoints = points
            xmin = 0.0
            xmax = 255.0
        ymin, ymax = _min_max(y)                              # :1421-1422
        px = np.empty(npoints, dtype=np.float32)              # :1423
        py = np.empty(npoints, dtype=np.float32)              # :1424
        inc = _jdiv(xmax - xmin, npoints - 1)                 # :1425
        tmp = xmin                                            # :1426
        for i in range(npoints):                              # :1427-1430
            px[i] = np.float32(tmp)
            tmp += inc
        params = self.get_params()                            # :1431
        for i in range(npoints):                              # :1432-1433
            py[i] = np.float32(self.f(params, float(px[i])))
        py_min, py_max = _min_max(py)                         # :1434
        data_range = ymax - ymin                              # :1435
        ymin = max(ymin - data_range, min(ymin, py_min))      # :1436
        ymax = min(ymax + data_range, max(ymax, py_max))      # :1437
        p_plot = plot_mod.Plot(self.get_formula(), "X", "Y", px, py)  # :1438
        p_plot.set_label(0, "fit")                            # :1439
        p_plot.set_limits(xmin, xmax, ymin, ymax)             # :1440
        p_plot.set_frame_size(plot_width, plot_height)        # :1441
        p_plot.set_color(red, red)                            # :1442
        p_plot.add_points(x, y, None, plot_mod.CIRCLE)        # :1443
        p_plot.set_label(1, "data")                           # :1444
        p_plot.set_color(blue)                                # :1445
        legend = [self.get_name(), self.get_formula()]        # :1446-1448
        p = self.get_params()                                 # :1449
        n = self.get_num_params()                             # :1450
        p_char = ord("a")                                     # :1451
        for i in range(n):                                    # :1452-1455
            legend.append(f"{chr(p_char)} = {d2s(float(p[i]), 5, 9)}")
            p_char += 1
        legend.append(f"R^2 = {d2s(self.get_r_squared(), 4)}")     # :1456
        p_plot.add_label(0.02, 0.1, "\n".join(legend) + "\n")      # :1457
        p_plot.set_color(blue)                                # :1458
        return p_plot                                         # :1459

    # ------------------------------------------------------------------ the regression
    def _get_offset_and_factor_params(self) -> None:
        """`getOffsetAndFactorParams()`, `:1184-1244`."""
        self.offset_param = -1                                # :1185
        self.factor_param = -1                                # :1186
        self.has_slope_param = False                          # :1187
        if self.fit_type in (                                 # :1189-1194
            STRAIGHT_LINE, POLY2, POLY3, POLY4, POLY5, POLY6, POLY7, POLY8
        ):
            self.offset_param = 0                             # :1191
            self.factor_param = 1                             # :1192
            self.has_slope_param = True                       # :1193
        elif self.fit_type == EXPONENTIAL:                    # :1195-1197
            self.factor_param = 0
        elif self.fit_type in (EXP_WITH_OFFSET, EXP_RECOVERY):  # :1198-1202
            self.offset_param = 2
            self.factor_param = 0
        elif self.fit_type == EXP_RECOVERY_NOOFFSET:          # :1203-1205
            self.factor_param = 0
        elif self.fit_type == CHAPMAN:                        # :1206-1208
            self.factor_param = 0
        elif self.fit_type == POWER:                          # :1209-1211
            self.factor_param = 0
        elif self.fit_type == LOG:                            # :1212-1214
            self.factor_param = 0
        elif self.fit_type == LOG2:                           # :1215-1218
            self.offset_param = 0
            self.factor_param = 1
        elif self.fit_type == RODBARD_INTERNAL:               # :1219-1222
            self.offset_param = 3
            self.factor_param = 0
        elif self.fit_type == INV_RODBARD:                    # :1223-1225
            self.factor_param = 2
        elif self.fit_type == GAMMA_VARIATE:                  # :1226-1228
            self.factor_param = 1
        elif self.fit_type == GAUSSIAN_INTERNAL:              # :1229-1232
            self.offset_param = 0
            self.factor_param = 1
        elif self.fit_type == GAUSSIAN_NOOFFSET:              # :1233-1235
            self.factor_param = 0
        elif self.fit_type == ERF:                            # :1236-1239
            self.offset_param = 0
            self.factor_param = 1
        self.num_regression_params = 0                        # :1241
        if self.offset_param >= 0:                            # :1242
            self.num_regression_params += 1
        if self.factor_param >= 0:                            # :1243
            self.num_regression_params += 1

    def _calculate_sum_y_and_y2(self) -> None:
        """`calculateSumYandY2()`, `:1248-1258` — `sum(y*w)`, `sum(y*y*w)` and `sum(w)`.

            sumY = 0.0; sumY2 = 0.0; sumWeights = 0.0;
            double w = 1.0;
            for (int i=0; i<numPoints; i++) {
                double y = yData[i];
                if (weights != null) w = weights[i];
                sumY += y*w; sumY2 += y*y*w; sumWeights += w;
            }

        **The loop is `numPoints` and not `yData.length`**, which are the same number here
        because the constructor sets one from the other — kept as ij1 wrote it because a
        `doFit` on modified data (`prepareModifiedFitType`) changes one and not the other.

        Summed in ij1's order, left to right, in `float64`: a `numpy.sum` is free to pair the
        terms differently and the last bits of a sum of logarithms are what the `fit` group of
        `docs/wayfinder/fractal-box-count-reference.tsv` compares.
        """
        self.sum_y = 0.0                                      # :1249
        self.sum_y2 = 0.0
        self.sum_weights = 0.0
        w = 1.0                                               # :1250
        for i in range(self.num_points):                      # :1251
            y = float(self.y_data[i])                         # :1252
            if self.weights is not None:                      # :1253
                w = float(self.weights[i])
            self.sum_y += y * w                               # :1254
            self.sum_y2 += y * y * w                          # :1255
            self.sum_weights += w                             # :1256

    def _do_regression(self, params) -> None:
        """`doRegression(double[])`, `:871-935` — the whole of the straight-line fit.

        ij1's method serves every fit that has an offset or a factor, and which of its four
        shapes runs is decided by the pair `(offsetParam, factorParam)`. `STRAIGHT_LINE` takes
        the `hasSlopeParam` accumulation (`:884-891`) and the `offsetParam>=0`-with-a-factor
        arm (`:913-931`), which together are an ordinary least-squares line:

            double fValue = fitType == STRAIGHT_LINE ? 0 : f(params, xData[i]);   # :876
            ...
            double x = xData[i];  double y = yData[i] - fValue;                  # :885-886
            sumX += x*w; sumX2 += x*x*w; sumXY += x*y*w; sumY2 += y*y*w; sumY += y*w;
            ...
            factor = (sumXY-sumX*sumY/sumWeights)/(sumX2-sumX*sumX/sumWeights);  # :915
            if (restrictPower & factor<=0) factor = 1e-100;                      # :916-917
            else if (Double.isNaN(factor) || Double.isInfinite(factor)) factor = 0;
            double offset = (sumY-factor*sumX)/sumWeights;                       # :921
            params[offsetParam] = offset;                                        # :922
            sumResidualsSqr = sqr(factor)*sumX2 + sumWeights*sqr(offset) + sumY2 +
                    2*factor*offset*sumX - 2*factor*sumXY - 2*offset*sumY;       # :923-924
            if (sumResidualsSqr < 2e-15*(sqr(factor)*sumX2 + sumWeights*sqr(offset) + sumY2))
                sumResidualsSqr = 2e-15*(...);                                   # :928-929
            params[numParams] = sumResidualsSqr;                                 # :932
            if (factorParam >= 0) params[factorParam] = factor;                  # :933-934

        **`:876`'s ternary is why `STRAIGHT_LINE` is self-contained.** Every other fit type
        evaluates `f(params, x)` here with the parameters the *minimizer* is currently trying;
        this one substitutes a literal zero, so `y` is the raw datum and the regression closes
        over the data alone. It is also why the `isNaN(fValue)` early return at `:877-880`
        cannot fire on this path — a zero is never NaN — and it is transcribed rather than
        dropped, because it is the statement that decides `params[numParams]` is `NaN` for
        every other caller.

        **Three divisions, and two of them have reachable zero divisors.** `_jdiv`'s docstring
        has the whole account: one `x` value repeated makes the denominator at `:915` exactly
        zero and ij1's own `:918-919` guard answers a slope of 0, and an empty fit makes
        `sumWeights` zero. `1e-100` at `:917` is unreachable here because `restrict_power` is
        only set by a path this class refuses, and the `&` is ij1's *non*-short-circuiting
        operator on two booleans — so `factor <= 0` is evaluated whatever `restrictPower` is,
        which changes nothing and is why the line reads as it does.

        **The clamp at `:928-929` is not a rounding guard on the answer**, it is a floor under
        the *residual*: six terms of alternating sign, each of which can be large when the
        answer is near zero, so ij1 refuses to report a residual smaller than 2e-15 of the
        terms that built it. A perfect fit therefore reports a small positive residual rather
        than zero, which the reference's `fit` group records for `border` and `solid`.
        """
        sum_x = sum_x2 = sum_xy = 0.0                         # :872
        sum_y = sum_y2 = 0.0                                  # :873
        sum_weights = 0.0                                     # :874
        for i in range(self.num_points):                      # :875
            f_value = 0.0 if self.fit_type == STRAIGHT_LINE else self.f(
                params, float(self.x_data[i]))                # :876
            if np.isnan(f_value):                             # :877
                params[self.num_params] = float("nan")        # :878
                return                                        # :879
            w = 1.0 if self.weights is None else float(self.weights[i])   # :881
            sum_weights += w                                  # :882
            if self.has_slope_param:                          # :884
                x = float(self.x_data[i])                     # :885
                y = float(self.y_data[i]) - f_value            # :886
                sum_x += x * w                                # :887
                sum_x2 += x * x * w                           # :888
                sum_xy += x * y * w                           # :889
                sum_y2 += y * y * w                           # :890
                sum_y += y * w                                # :891
            else:                                             # :892-898
                sum_x += f_value * w                          # :895
                sum_x2 += f_value * f_value * w               # :896
                sum_xy += f_value * float(self.y_data[i]) * w  # :897
        if not self.has_slope_param:                          # :900-903
            sum_y = self.sum_y
            sum_y2 = self.sum_y2
        factor = 0.0                                          # :904
        sum_residuals_sqr = 0.0                               # :905
        if self.offset_param < 0:                             # :906-912
            factor = _jdiv(sum_xy, sum_x2)                    # :907
            if np.isnan(factor) or np.isinf(factor):          # :908
                factor = 0.0                                  # :909
            sum_residuals_sqr = sum_y2 + factor * (factor * sum_x2 - 2 * sum_xy)   # :910
            if sum_residuals_sqr < 2e-15 * sum_y2:            # :911
                sum_residuals_sqr = 2e-15 * sum_y2            # :912
        else:                                                 # :913-931
            if self.factor_param >= 0:                        # :914
                factor = _jdiv(sum_xy - _jdiv(sum_x * sum_y, sum_weights),
                               sum_x2 - _jdiv(sum_x * sum_x, sum_weights))    # :915
                if self.restrict_power and factor <= 0:       # :916-917
                    factor = 1e-100
                elif np.isnan(factor) or np.isinf(factor):    # :918-919
                    factor = 0.0
            offset = _jdiv(sum_y - factor * sum_x, sum_weights)   # :921
            params[self.offset_param] = offset                # :922
            terms = _sqr(factor) * sum_x2 + sum_weights * _sqr(offset) + sum_y2
            sum_residuals_sqr = (terms + 2 * factor * offset * sum_x
                                 - 2 * factor * sum_xy - 2 * offset * sum_y)   # :923-924
            if sum_residuals_sqr < 2e-15 * terms:             # :928
                sum_residuals_sqr = 2e-15 * terms             # :929
        params[self.num_params] = sum_residuals_sqr           # :932
        if self.factor_param >= 0:                            # :933
            params[self.factor_param] = factor                # :934

    def _minimizer_params_to_full_params(self, params, for_regression: bool) -> None:
        """`minimizerParamsToFullParams(double[], boolean)`, `:839-865`."""
        offset = 0.0                                          # :841
        factor = 0.0 if self.has_slope_param else 1.0         # :842
        sum_residuals_sqr = 0.0                               # :843
        if not for_regression:                                # :844
            idx = len(params) - 1                             # :845
            if self.factor_param >= 0:                        # :846
                factor = float(params[idx])                   # :847
                idx -= 1
            if self.offset_param >= 0:                        # :848
                offset = float(params[idx])                   # :849
            sum_residuals_sqr = float(                        # :850
                params[self.num_params - self.num_regression_params])
            params[self.num_params] = sum_residuals_sqr       # :851
        i_m = self.num_params - self.num_regression_params - 1
        for i in range(self.num_params - 1, -1, -1):          # :854
            if i == self.offset_param:                        # :855
                params[i] = offset                            # :856
            elif i == self.factor_param:                      # :857
                params[i] = factor                            # :858
            elif i_m >= 0:                                    # :859
                params[i] = params[i_m]                       # :860
                i_m -= 1
            else:                                             # :861
                params[i] = float("nan")                      # :862
        params[self.num_params] = sum_residuals_sqr           # :864

    def _full_params_to_minimizer_params(self, params) -> float:
        """`fullParamsToMinimizerParams(double[])`, `:939-954`."""
        offset = float(params[self.offset_param]) if self.offset_param >= 0 else 0.0  # :940
        factor = float(params[self.factor_param]) if self.factor_param >= 0 else 0.0  # :941
        sum_residuals_sqr = float(params[self.num_params])    # :942
        i_new = 0
        for i in range(self.num_params):                      # :944
            if i != self.factor_param and i != self.offset_param:  # :945
                params[i_new] = params[i]                     # :946
                i_new += 1
        idx = len(params) - 1                                 # :947
        if self.factor_param >= 0:                            # :948
            params[idx] = factor                              # :949
            idx -= 1
        if self.offset_param >= 0:                            # :950
            params[idx] = offset                              # :951
            idx -= 1
        params[idx] = sum_residuals_sqr                       # :952
        return sum_residuals_sqr                              # :953

    def _modify_initial_params_and_variations(self) -> None:
        """`modifyInitialParamsAndVariations()`, `:959-969`."""
        self.minimizer_initial_params = np.array(self.initial_params, dtype=np.float64)  # :960
        self.minimizer_initial_param_variations = np.array(
            self.initial_param_variations, dtype=np.float64)  # :961
        if self.num_regression_params > 0:                    # :962
            i_new = 0
            for i in range(self.num_params):                  # :963
                if i != self.factor_param and i != self.offset_param:  # :964
                    self.minimizer_initial_params[i_new] = self.minimizer_initial_params[i]  # :965
                    self.minimizer_initial_param_variations[i_new] = (
                        self.minimizer_initial_param_variations[i]
                    )                                         # :966
                    i_new += 1                                # :967

    def _make_initial_params_and_variations(self, fit_type: int) -> bool:
        """`makeInitialParamsAndVariations(int)`, `:977-1179`."""
        if self.num_points == 0:                              # :978
            self.error_string = "No data to fit"              # :979
            return False                                      # :980
        has_initial_params = self.initial_params is not None  # :982
        has_initial_param_variations = self.initial_param_variations is not None  # :983
        if not has_initial_params:                            # :984
            self.initial_params = np.zeros(self.num_params, dtype=np.float64)  # :985
            if fit_type == CUSTOM:                            # :986
                self.initial_params.fill(1.0)                 # :987-988
        else:
            self.initial_params = np.asarray(self.initial_params, dtype=np.float64).copy()
        if not has_initial_param_variations:                  # :991
            self.initial_param_variations = np.zeros(self.num_params, dtype=np.float64)  # :992
        else:
            self.initial_param_variations = np.asarray(
                self.initial_param_variations, dtype=np.float64).copy()
        if fit_type == CUSTOM:                                # :993
            for i in range(self.num_params):                  # :994
                self.initial_param_variations[i] = 0.1 * self.initial_params[i]  # :995
                if self.initial_param_variations[i] == 0:     # :996
                    self.initial_param_variations[i] = 0.01
            return True                                       # :998

        firstx = float(self.x_data[0])                        # :1002
        firsty = float(self.y_data[0])                        # :1003
        lastx = float(self.x_data[self.num_points - 1])       # :1004
        lasty = float(self.y_data[self.num_points - 1])       # :1005
        x_min = x_max = firstx                                # :1006
        y_min = y_max = firsty                                # :1007
        x_mean = firstx                                       # :1008
        y_mean = firsty                                       # :1008
        x_of_max = firstx                                     # :1009
        for i in range(1, self.num_points):                   # :1010
            xi = float(self.x_data[i])
            yi = float(self.y_data[i])
            x_mean += xi                                      # :1011
            y_mean += yi                                      # :1012
            if xi > x_max:                                    # :1013
                x_max = xi
            if xi < x_min:                                    # :1014
                x_min = xi
            if yi > y_max:                                    # :1015
                y_max = yi
                x_of_max = xi
            if yi < y_min:                                    # :1016
                y_min = yi
        x_mean /= self.num_points                             # :1018
        y_mean /= self.num_points                             # :1019

        slope = _jdiv(lasty - firsty, lastx - firstx)         # :1021
        if math.isnan(slope) or math.isinf(slope):            # :1022
            slope = 0.0

        if x_min < 0 and fit_type in (POWER, CHAPMAN):        # :1026
            self.error_string = f"Cannot fit {FIT_LIST[fit_type]} when x<0"  # :1027
            return False                                      # :1028
        elif x_min < 0 and x_max > 0 and fit_type == RODBARD:  # :1029
            self.error_string = (                             # :1030
                f"Cannot fit {FIT_LIST[fit_type]} to mixture of x<0 and x>0"
            )
            return False                                      # :1031
        elif x_min <= 0 and fit_type == LOG:                  # :1032
            self.error_string = f"Cannot fit {FIT_LIST[fit_type]} when x<=0"  # :1033
            return False                                      # :1034

        def _signum(v: float) -> float:
            if math.isnan(v) or v == 0.0:
                return v
            return 1.0 if v > 0.0 else -1.0

        if not has_initial_params:                            # :1037
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                if fit_type == EXPONENTIAL:                   # :1043
                    self.initial_params[1] = (                # :1044
                        _jdiv(1.0, x_max - x_min + 1e-100)
                        * _signum(y_mean) * _signum(slope)
                    )
                    self.initial_params[0] = _jdiv(           # :1045
                        y_mean, float(np.exp(self.initial_params[1] * x_mean)))
                elif fit_type in (EXP_WITH_OFFSET, EXP_RECOVERY):  # :1047-1048
                    self.initial_params[1] = _jdiv(1.0, x_max - x_min + 1e-100)  # :1049
                    expr = (                                  # :1050-1051
                        _jdiv(
                            y_max - y_min + 1e-100,
                            float(np.exp(self.initial_params[1] * x_mean)),
                        ) * _signum(slope) * fit_type
                    )
                    self.initial_params[0] = 1.0 if expr == EXP_RECOVERY else -1.0
                    self.initial_params[2] = 0.5 * y_mean     # :1052
                elif fit_type == EXP_RECOVERY_NOOFFSET:       # :1054
                    self.initial_params[1] = (                # :1055
                        _jdiv(1.0, x_max - x_min + 1e-100)
                        * _signum(y_mean) * _signum(slope)
                    )
                    self.initial_params[0] = _jdiv(           # :1056
                        y_mean, float(np.exp(self.initial_params[1] * x_mean)))
                elif fit_type == POWER:                       # :1058
                    self.initial_params[0] = _jdiv(y_mean, abs(x_mean + 1e-100))  # :1059
                    self.initial_params[1] = 1.0              # :1060
                elif fit_type == LOG:                         # :1062
                    self.initial_params[0] = y_mean           # :1063
                    self.initial_params[1] = _jdiv(math.e, x_max + 1e-100)  # :1064
                elif fit_type == LOG2:                        # :1066
                    self.initial_params[0] = y_mean           # :1067
                    self.initial_params[1] = _jdiv(           # :1068
                        y_max - y_min + 1e-100, x_max - x_min + 1e-100)
                    self.initial_params[2] = min(0.0, -x_min - 0.1 * (x_max - x_min) - 1e-100)  # :1069
                elif fit_type == RODBARD:                     # :1071
                    self.initial_params[0] = firsty           # :1072
                    self.initial_params[1] = 1.0              # :1073
                    self.initial_params[2] = x_min if x_min < 0 else x_max  # :1074
                    self.initial_params[3] = lasty            # :1075
                elif fit_type in (INV_RODBARD, RODBARD2):     # :1077
                    self.initial_params[0] = x_min - 0.1 * (x_max - x_min)  # :1078
                    self.initial_params[1] = 1.0 if slope >= 0 else -1.0  # :1079
                    self.initial_params[2] = y_max            # :1080
                    self.initial_params[3] = x_max + (x_max - x_min)  # :1081
                elif fit_type == GAMMA_VARIATE:               # :1083
                    self.initial_params[0] = x_min            # :1089
                    cd = x_of_max - x_min                     # :1090
                    if cd < 0.1 * (x_max - x_min):            # :1091
                        cd = 0.1 * (x_max - x_min)
                    self.initial_params[2] = math.sqrt(cd)    # :1092
                    self.initial_params[3] = math.sqrt(cd)    # :1093
                    self.initial_params[1] = _jdiv(           # :1094
                        y_max,
                        float(np.power(cd, self.initial_params[2])
                              * np.exp(_jdiv(-cd, self.initial_params[3]))),
                    )
                elif fit_type == GAUSSIAN:                    # :1096
                    self.initial_params[0] = y_min            # :1097
                    self.initial_params[1] = y_max            # :1098
                    self.initial_params[2] = x_of_max         # :1099
                    self.initial_params[3] = (                # :1100
                        0.39894 * (x_max - x_min)
                        * _jdiv(y_mean - y_min, y_max - y_min + 1e-100)
                    )
                elif fit_type == GAUSSIAN_NOOFFSET:           # :1102
                    self.initial_params[0] = y_max            # :1103
                    self.initial_params[1] = x_of_max         # :1104
                    self.initial_params[2] = (                # :1105
                        0.39894 * (x_max - x_min) * _jdiv(y_mean, y_max + 1e-100)
                    )
                elif fit_type == CHAPMAN:                     # :1107
                    self.initial_params[0] = y_max            # :1108
                    self.initial_params[2] = 1.5              # :1109
                    for i in range(1, self.num_points):       # :1110
                        if float(self.y_data[i]) > 0.5 * y_max:  # :1111
                            self.initial_params[1] = _jdiv(1.0, float(self.x_data[i]))  # :1112
                            break                             # :1113
                    if (
                        math.isnan(self.initial_params[1])
                        or self.initial_params[1] > _jdiv(1000.0, x_max)
                    ):                                        # :1115
                        self.initial_params[1] = _jdiv(10.0, x_max)  # :1116
                elif fit_type == ERF:                         # :1118
                    self.initial_params[0] = 0.5 * (y_max + y_min)  # :1119
                    self.initial_params[1] = (                # :1120
                        0.5 * (y_max - y_min + 1e-100) * (1.0 if lasty > firsty else -1.0)
                    )
                    self.initial_params[2] = x_min + (x_max - x_min) * _jdiv(  # :1121
                        (y_max - y_mean) if lasty > firsty else (y_mean - y_min),
                        y_max - y_min + 1e-100,
                    )
                    self.initial_params[3] = 0.1 * (x_max - x_min + 1e-100)  # :1122

        if not has_initial_param_variations:                  # :1127
            for i in range(self.num_params):                  # :1128
                self.initial_param_variations[i] = 0.1 * self.initial_params[i]  # :1129
            if fit_type in (POLY2, POLY3, POLY4, POLY5, POLY6, POLY7, POLY8):  # :1131
                x_factor = 0.5 * max(abs(x_max + x_min), (x_max - x_min))  # :1132
                self.initial_param_variations[self.num_params - 1] = _jdiv(  # :1133
                    y_max - y_min,
                    math.pow(0.5 * (x_max - x_min), self.num_params - 1) + 1e-100,
                )
                for i in range(self.num_params - 2, -1, -1):  # :1134
                    self.initial_param_variations[i] = (
                        self.initial_param_variations[i + 1] * x_factor
                    )                                         # :1135
            elif fit_type in (EXPONENTIAL, EXP_WITH_OFFSET, EXP_RECOVERY):  # :1137-1139
                self.initial_param_variations[1] = _jdiv(0.1, x_max - x_min + 1e-100)  # :1140
            elif fit_type == RODBARD:                         # :1146
                self.initial_param_variations[2] = 0.5 * max((x_max - x_min), abs(x_mean))  # :1147
                self.initial_param_variations[3] = 0.5 * max(y_max - y_min, abs(y_max))  # :1148
            elif fit_type == INV_RODBARD:                     # :1150
                self.initial_param_variations[0] = 0.01 * max(x_max - x_min, abs(x_max))  # :1151
                self.initial_param_variations[2] = 0.1 * max(y_max - y_min, abs(y_max))  # :1152
                self.initial_param_variations[3] = 0.1 * max((x_max - x_min), abs(x_mean))  # :1153
            elif fit_type == GAMMA_VARIATE:                   # :1155
                self.initial_param_variations[0] = 0.1 * max(y_max - y_min, abs(y_max))  # :1161
                ab = x_of_max - firstx + 0.1 * (x_max - x_min + 1e-100)  # :1162
                self.initial_param_variations[2] = 0.1 * math.sqrt(ab)  # :1163
                self.initial_param_variations[3] = 0.1 * math.sqrt(ab)  # :1164
            elif fit_type == GAUSSIAN:                        # :1166
                self.initial_param_variations[2] = 0.2 * self.initial_params[3]  # :1167
            elif fit_type == GAUSSIAN_NOOFFSET:               # :1169
                self.initial_param_variations[1] = 0.2 * self.initial_params[2]  # :1170
            elif fit_type == ERF:                             # :1172
                self.initial_param_variations[2] = 0.1 * (x_max - x_min + 1e-100)  # :1173
                self.initial_param_variations[3] = 0.5 * self.initial_params[3]  # :1174
        return True                                           # :1178

    def _is_modified_fit_type(self, fit_type: int) -> bool:
        """`isModifiedFitType(int)`, `:1261-1264`."""
        return fit_type in (
            POWER_REGRESSION, EXP_REGRESSION, RODBARD, RODBARD2, GAUSSIAN
        )

    def _prepare_modified_fit_type(self, fit_type: int) -> bool:
        """`prepareModifiedFitType(int)`, `:1270-1317`."""
        self.x_data_save = None
        self.y_data_save = None
        if fit_type == GAUSSIAN:                              # :1271
            self.fit_type = GAUSSIAN_INTERNAL                 # :1272
            return True                                       # :1273
        elif fit_type == RODBARD:                             # :1274
            self.fit_type = RODBARD_INTERNAL                  # :1275
            return True                                       # :1276
        elif fit_type in (POWER_REGRESSION, EXP_REGRESSION):  # :1277
            if fit_type == POWER_REGRESSION:                  # :1278
                self.x_data_save = self.x_data                # :1279
                self.x_data = np.zeros(self.num_points, dtype=np.float64)  # :1280
            self.y_data_save = self.y_data                    # :1282
            self.y_data = np.zeros(self.num_points, dtype=np.float64)  # :1283
            self.y_sign = 0.0                                 # :1284
            self.num_points = 0                               # :1285
            for i in range(len(self.x_data)):                 # :1286
                y = float(self.y_data_save[i])                # :1287
                if fit_type == POWER_REGRESSION:              # :1288
                    x = float(self.x_data_save[i])            # :1289
                    if x == 0.0 and y == 0.0:                 # :1290
                        self.restrict_power = True            # :1291
                        continue                              # :1292
                    if x <= 0.0:                              # :1294
                        self.error_string = "Cannot fit x<=0"  # :1295
                        return False                          # :1296
                    self.x_data[self.num_points] = math.log(x)  # :1298
                if self.y_sign == 0.0:                        # :1300
                    self.y_sign = 0.0 if y == 0.0 else (1.0 if y > 0.0 else -1.0)
                if y * self.y_sign <= 0.0:                    # :1301
                    self.error_string = "Cannot fit y=0 or mixture of y>0, y<0"  # :1302
                    return False                              # :1303
                self.y_data[self.num_points] = math.log(y * self.y_sign)  # :1305
                self.num_points += 1                          # :1306
            self.fit_type = STRAIGHT_LINE                     # :1308
        elif fit_type == RODBARD2:                            # :1309
            self.x_data_save = self.x_data                    # :1310
            self.y_data_save = self.y_data                    # :1311
            self.x_data = self.y_data_save                    # :1312
            self.y_data = self.x_data_save                    # :1313
            self.fit_type = RODBARD_INTERNAL                  # :1314
        return True                                           # :1316

    def _post_process_modified_fit_type(self, fit_type: int) -> None:
        """`postProcessModifiedFitType(int)`, `:1320-1334`."""
        if fit_type in (POWER_REGRESSION, EXP_REGRESSION):    # :1321
            self.final_params[0] = self.y_sign * math.exp(float(self.final_params[0]))  # :1322
        if fit_type == GAUSSIAN:                              # :1323
            self.final_params[1] += self.final_params[0]      # :1324
        elif fit_type in (RODBARD, RODBARD2):                 # :1325
            self.final_params[0] += self.final_params[3]      # :1326
        if self.x_data_save is not None:                      # :1328
            self.x_data = self.x_data_save                    # :1329
            self.num_points = len(self.x_data)                # :1330
        if self.y_data_save is not None:                      # :1332
            self.y_data = self.y_data_save
        self.fit_type = fit_type                              # :1333

    def _settings_dialog(self) -> None:
        """`settingsDialog()`, `:1340-1371`."""
        from pyfiji.ij1.generic_dialog import GenericDialog

        if self.initial_param_variations is None:             # :1341
            self.initial_param_variations = np.zeros(self.num_params, dtype=np.float64)  # :1342
        gd = GenericDialog("Simplex Fitting Options")         # :1343
        gd.add_message(                                       # :1344-1345
            "Function name: " + self.get_name() + "\n"
            + "Formula: " + self.get_formula()
        )
        p_char = ord("a")                                     # :1346
        for i in range(self.num_params):                      # :1347
            gd.add_numeric_field(
                f"Initial_{chr(p_char + i)}:", float(self.initial_params[i]), 2
            )                                                 # :1348
        gd.add_numeric_field(                                 # :1349
            "Maximum iterations:", float(self.minimizer.get_max_iterations()), 0)
        gd.add_numeric_field(                                 # :1350
            "Number of restarts:", float(self.minimizer.get_max_restarts()), 0)
        gd.add_numeric_field(                                 # :1351
            "Error tolerance [1*10^(-x)]:",
            -(math.log(self.max_rel_error) / math.log(10.0)), 0,
        )
        gd.show_dialog()                                      # :1352
        if gd.was_canceled:                                   # :1353
            return                                            # :1354
        for i in range(self.num_params):                      # :1356
            p = gd.get_next_number()                          # :1357
            if not math.isnan(p):                             # :1358
                self.initial_params[i] = p                    # :1359
                self.initial_param_variations[i] = max(       # :1360
                    0.01 * p, 0.001 * float(self.initial_param_variations[i]))
        n = gd.get_next_number()                              # :1363
        if n > 0:                                             # :1364
            self.minimizer.set_max_iterations(int(n))         # :1365
        n = gd.get_next_number()                              # :1366
        if n >= 0:                                            # :1367
            self.minimizer.set_max_restarts(int(n))           # :1368
        n = gd.get_next_number()                              # :1369
        self.set_max_error(math.pow(10.0, -n))                # :1370


# ---------------------------------------------------------------------------
# Compiled Numeric Custom-Equation Evaluator for `CurveFitter.do_custom_fit`
# ---------------------------------------------------------------------------

_CF_NAN = float("nan")
_CF_INF = float("inf")
_CF_NINF = float("-inf")
_CF_LONG_MIN = -9223372036854775808
_CF_LONG_MAX = 9223372036854775807
_CF_IS_NAN = 1037
_CF_PARAM_NAMES = ("a", "b", "c", "d", "e", "f")
_CF_ALLOWED_VARS = frozenset(("x", "a", "b", "c", "d", "e", "f"))
_CF_MATH1_NAMES = frozenset((
    "ceil", "abs", "cos", "exp", "floor", "log", "log10", "round",
    "sin", "sqr", "sqrt", "tan", "atan", "asin", "acos", "erf",
    "toRadians", "toDegrees",
))
_CF_MATH2_NAMES = frozenset(("min", "max", "pow", "atan2"))


class _CfCompileBailout(Exception):
    """Internal compile-time signal to fall back to `self.macro`."""


def _cf_exp(v: float) -> float:
    try:
        return math.exp(v)
    except OverflowError:
        return _CF_INF


def _cf_log(v: float) -> float:
    if v > 0.0:
        return math.log(v)
    if v == 0.0:
        return _CF_NINF
    return _CF_NAN


def _cf_log10(v: float) -> float:
    if v > 0.0:
        return math.log10(v)
    if v == 0.0:
        return _CF_NINF
    return _CF_NAN


def _cf_sqrt(v: float) -> float:
    return math.sqrt(v) if v >= 0.0 else _CF_NAN


def _cf_asin(v: float) -> float:
    return math.asin(v) if -1.0 <= v <= 1.0 else _CF_NAN


def _cf_acos(v: float) -> float:
    return math.acos(v) if -1.0 <= v <= 1.0 else _CF_NAN


def _cf_round(v: float) -> float:
    return _cf_floor(v + 0.5)


def _cf_isnan(v: float) -> float:
    return 1.0 if math.isnan(v) else 0.0


def _cf_erf_scalar(v: float) -> float:
    from pyfiji.ij1.macro_builtins_str_math import _ij_erf

    return _ij_erf(v)


def _cf_constrain(a: float, lo: float, hi: float) -> float:
    return _cf_min(_cf_max(a, lo), hi)


def _cf_map(value: float, fl: float, fh: float, tl: float, th: float) -> float:
    from pyfiji.ij1 import java_math

    return java_math.divide((value - fl) * (th - tl), fh - fl) + tl


def _cf_np_cast_i32(val) -> np.ndarray:
    a = np.asarray(val, dtype=np.float64)
    return np.clip(
        np.trunc(np.where(np.isnan(a), 0.0, a)),
        -2147483648.0,
        2147483647.0,
    ).astype(np.int32)


def _cf_np_math_round(a):
    arr = np.asarray(a, dtype=np.float64)
    lower = np.floor(arr)
    out = lower + (arr - lower >= 0.5)
    out = np.where(arr >= _CF_LONG_MAX, float(_CF_LONG_MAX), out)
    out = np.where(arr <= _CF_LONG_MIN, float(_CF_LONG_MIN), out)
    return np.where(np.isnan(arr), 0.0, out)


def _cf_np_shl(a, b):
    sh = (_cf_np_cast_i32(b) & np.int32(31)).astype(np.uint32)
    return (_cf_np_cast_i32(a).view(np.uint32) << sh).view(np.int32).astype(np.float64)


def _cf_np_shr(a, b):
    sh = _cf_np_cast_i32(b) & np.int32(31)
    return (_cf_np_cast_i32(a) >> sh).astype(np.float64)


def _cf_np_bnot(a):
    return (~_cf_np_cast_i32(a)).astype(np.float64)


def _cf_np_band(a, b):
    return (_cf_np_cast_i32(a) & _cf_np_cast_i32(b)).astype(np.float64)


def _cf_np_bor(a, b):
    return (_cf_np_cast_i32(a) | _cf_np_cast_i32(b)).astype(np.float64)


def _cf_np_bxor(a, b):
    return (_cf_np_cast_i32(a) ^ _cf_np_cast_i32(b)).astype(np.float64)


def _cf_np_isnan(a):
    return np.where(np.isnan(a), 1.0, 0.0)


def _cf_np_constrain(a, lo, hi):
    return _cf_np_min(_cf_np_max(a, lo), hi)


def _cf_np_map(value, fl, fh, tl, th):
    return np.true_divide((value - fl) * (th - tl), fh - fl) + tl


def _cf_np_erf(a):
    return _ij_erf_array(np.asarray(a, dtype=np.float64))


def _cf_num_lit(val: float) -> str:
    if math.isnan(val):
        return "_NAN"
    if math.isinf(val):
        return "_INF" if val > 0.0 else "_NINF"
    return repr(val)


def _compile_custom_equation(macro, start_pc: int, num_params: int):
    """Compile a numeric equation to a scalar and optional vector function, or return `None`."""
    from pyfiji.ij1 import java_math, macro_constants as mc

    pgm = macro.pgm
    if pgm is None:
        return None
    code = pgm.code
    table = pgm.table
    pos = start_pc

    tok_mask = mc.TOK_MASK
    tok_shift = mc.TOK_SHIFT
    lparen = ord("(")
    rparen = ord(")")
    semi = ord(";")
    comma = ord(",")
    dot = ord(".")
    assign = ord("=")
    plus = ord("+")
    minus = ord("-")
    star = ord("*")
    slash = ord("/")
    percent = ord("%")
    amp = ord("&")
    pipe = ord("|")
    caret = ord("^")
    bang = ord("!")
    tilde = ord("~")

    term_map = {
        star: "*",
        slash: "/",
        percent: "%",
        amp: "&",
        pipe: "|",
        caret: "^",
        mc.SHIFT_LEFT: "<<",
        mc.SHIFT_RIGHT: ">>",
    }
    cmp_map = {
        mc.EQ: "==",
        mc.NEQ: "!=",
        mc.GT: ">",
        mc.GTE: ">=",
        mc.LT: "<",
        mc.LTE: "<=",
    }
    fn1_ids = {
        mc.ABS: "abs",
        mc.COS: "cos",
        mc.EXP: "exp",
        mc.FLOOR: "floor",
        mc.LOG: "log",
        mc.ROUND: "round",
        mc.SIN: "sin",
        mc.SQRT: "sqrt",
        mc.TAN: "tan",
        mc.ATAN: "atan",
        mc.ASIN: "asin",
        mc.ACOS: "acos",
        _CF_IS_NAN: "isNaN",
    }
    fn2_ids = {
        mc.MAX_OF: "maxOf",
        mc.MIN_OF: "minOf",
        mc.POW: "pow",
        mc.ATAN2: "atan2",
    }

    def peek() -> int:
        return code[pos] & tok_mask

    def expect(tok: int) -> None:
        nonlocal pos
        if (code[pos] & tok_mask) != tok:
            raise _CfCompileBailout
        pos += 1

    def is_bool_node(n) -> bool:
        return n[0] in ("bool_lit", "cmp", "logic") or (n[0] == "unop" and n[1] == "!")

    def parse_factor():
        nonlocal pos
        raw = code[pos]
        tok = raw & tok_mask
        addr = raw >> tok_shift
        if tok == mc.NUMBER:
            pos += 1
            return ("num", float(table[addr].value))
        if tok == mc.PI:
            pos += 1
            return ("num", math.pi)
        if tok == mc.NaN:
            pos += 1
            return ("num", _CF_NAN)
        if tok == mc.TRUE:
            pos += 1
            return ("bool_lit", 1.0)
        if tok == mc.FALSE:
            pos += 1
            return ("bool_lit", 0.0)
        if tok == lparen:
            pos += 1
            e = parse_logical()
            expect(rparen)
            return e
        if tok == minus:
            pos += 1
            return ("unop", "-", parse_factor())
        if tok == tilde:
            pos += 1
            return ("unop", "~", parse_factor())
        if tok == bang:
            pos += 1
            sub = parse_factor()
            if not is_bool_node(sub):
                raise _CfCompileBailout
            return ("unop", "!", sub)
        if tok == mc.WORD:
            name = table[addr].str
            if name not in _CF_ALLOWED_VARS:
                raise _CfCompileBailout
            pos += 1
            if peek() in (mc.PLUS_PLUS, mc.MINUS_MINUS, ord("["), dot):
                raise _CfCompileBailout
            return ("var", name)
        if tok == mc.NUMERIC_FUNCTION:
            ftype = table[addr].type
            pos += 1
            if ftype in fn1_ids:
                expect(lparen)
                a1 = parse_expr()
                expect(rparen)
                return ("call1", fn1_ids[ftype], a1)
            if ftype in fn2_ids:
                expect(lparen)
                a1 = parse_expr()
                expect(comma)
                a2 = parse_expr()
                expect(rparen)
                return ("call2", fn2_ids[ftype], a1, a2)
            if ftype == mc.MATH:
                expect(dot)
                if peek() not in (mc.WORD, mc.NUMERIC_FUNCTION):
                    raise _CfCompileBailout
                mname = table[code[pos] >> tok_shift].str
                pos += 1
                if mname in _CF_MATH1_NAMES:
                    expect(lparen)
                    a1 = parse_expr()
                    expect(rparen)
                    return ("call1", "math_" + mname, a1)
                if mname in _CF_MATH2_NAMES:
                    expect(lparen)
                    a1 = parse_expr()
                    expect(comma)
                    a2 = parse_expr()
                    expect(rparen)
                    return ("call2", "math_" + mname, a1, a2)
                if mname == "constrain":
                    expect(lparen)
                    a1 = parse_expr()
                    expect(comma)
                    a2 = parse_expr()
                    expect(comma)
                    a3 = parse_expr()
                    expect(rparen)
                    return ("call_n", "constrain", (a1, a2, a3))
                if mname == "map":
                    expect(lparen)
                    args = [parse_expr()]
                    for _ in range(4):
                        expect(comma)
                        args.append(parse_expr())
                    expect(rparen)
                    return ("call_n", "map", tuple(args))
                raise _CfCompileBailout
            raise _CfCompileBailout
        raise _CfCompileBailout

    def parse_term():
        nonlocal pos
        left = parse_factor()
        while True:
            op = term_map.get(peek())
            if op is None:
                return left
            pos += 1
            left = ("binop", op, left, parse_factor())

    def parse_expr():
        nonlocal pos
        left = parse_term()
        while True:
            nxt = peek()
            if nxt == plus:
                pos += 1
                left = ("binop", "+", left, parse_term())
            elif nxt == minus:
                pos += 1
                left = ("binop", "-", left, parse_term())
            else:
                return left

    def parse_boolean():
        nonlocal pos
        left = parse_expr()
        op = cmp_map.get(peek())
        if op is not None:
            pos += 1
            return ("cmp", op, left, parse_expr())
        return left

    def parse_logical():
        nonlocal pos
        left = parse_boolean()
        nxt = peek()
        if nxt != mc.LOGICAL_AND and nxt != mc.LOGICAL_OR:
            return left
        if not is_bool_node(left):
            raise _CfCompileBailout
        op = "&&" if nxt == mc.LOGICAL_AND else "||"
        pos += 1
        right = parse_logical()
        if not is_bool_node(right):
            raise _CfCompileBailout
        return ("logic", op, left, right)

    try:
        while peek() == semi:
            pos += 1
        if peek() != mc.WORD:
            raise _CfCompileBailout
        lhs_name = table[code[pos] >> tok_shift].str
        if lhs_name != "y":
            raise _CfCompileBailout
        pos += 1
        expect(assign)
        rhs = parse_logical()
        while peek() == semi:
            pos += 1
        if peek() != mc.EOF:
            raise _CfCompileBailout
    except (_CfCompileBailout, IndexError):
        return None

    used_params: set[str] = set()
    operations: set[str] = set()
    domain_ops = {
        "sqrt", "log", "log10", "acos", "asin", "atan2", "pow", "/",
        "map", "constrain", "min", "max", "minOf", "maxOf",
    }
    power_in_domain = False

    def collect_usage(n, domain_sensitive=False) -> None:
        nonlocal power_in_domain
        tag = n[0]
        if tag in ("call1", "call2", "call_n", "unop", "binop"):
            op = n[1].removeprefix("math_")
            operations.add(op)
            if op == "pow" and domain_sensitive:
                power_in_domain = True
            domain_sensitive = domain_sensitive or op in domain_ops
        elif tag in ("cmp", "logic"):
            operations.add(tag)
        if tag == "var" and n[1] != "x":
            used_params.add(n[1])
        elif tag in ("unop", "call1"):
            collect_usage(n[2], domain_sensitive)
        elif tag in ("binop", "cmp", "logic", "call2"):
            collect_usage(n[2], domain_sensitive)
            collect_usage(n[3], domain_sensitive)
        elif tag == "call_n":
            for a in n[2]:
                collect_usage(a, domain_sensitive)

    collect_usage(rhs)
    # A one-ulp difference in a NumPy ufunc can cross a comparison, branch cut
    # or domain boundary. Track nesting so an unrelated log term stays vectorized.
    discontinuous = {
        "atan2", "floor", "ceil", "round", "isNaN", "cmp", "logic", "!", "~", "&", "|", "^", "<<", ">>", "%",
    }
    sensitive = {
        "pow", "sqrt", "sin", "cos", "tan", "atan", "atan2", "asin", "acos",
        "exp", "log", "log10", "erf", "toRadians", "toDegrees",
    }
    scalar_only = power_in_domain or (
        not operations.isdisjoint(discontinuous) and not operations.isdisjoint(sensitive)
    )

    def emit_scalar(n) -> str:
        tag = n[0]
        if tag == "num":
            return _cf_num_lit(n[1])
        if tag == "bool_lit":
            return repr(n[1])
        if tag == "var":
            return n[1]
        if tag == "unop":
            sc = emit_scalar(n[2])
            if n[1] == "-":
                return f"(-({sc}))"
            if n[1] == "~":
                return f"_bnot({sc})"
            return f"(1.0 if ({sc}) == 0.0 else 0.0)"
        if tag == "binop":
            op, lc, rc = n[1], emit_scalar(n[2]), emit_scalar(n[3])
            if op == "+":
                return f"({lc} + {rc})"
            if op == "-":
                return f"({lc} - {rc})"
            if op == "*":
                return f"({lc} * {rc})"
            if op == "/":
                if n[3][0] == "num" and n[3][1] != 0.0 and not math.isnan(n[3][1]) and not math.isinf(n[3][1]):
                    return f"({lc} / {rc})"
                return f"_div({lc}, {rc})"
            if op == "%":
                return f"_rem({lc}, {rc})"
            if op == "&":
                return f"_band({lc}, {rc})"
            if op == "|":
                return f"_bor({lc}, {rc})"
            if op == "^":
                return f"_bxor({lc}, {rc})"
            if op == "<<":
                return f"_shl({lc}, {rc})"
            return f"_shr({lc}, {rc})"
        if tag == "cmp":
            return f"(1.0 if ({emit_scalar(n[2])} {n[1]} {emit_scalar(n[3])}) else 0.0)"
        if tag == "logic":
            lc, rc = emit_scalar(n[2]), emit_scalar(n[3])
            if n[1] == "&&":
                return f"(1.0 if (({lc}) != 0.0 and ({rc}) != 0.0) else 0.0)"
            return f"(1.0 if (({lc}) != 0.0 or ({rc}) != 0.0) else 0.0)"
        if tag == "call1":
            fn, c1 = n[1], emit_scalar(n[2])
            if fn in ("abs", "math_abs"):
                return f"abs({c1})"
            if fn in ("sin", "math_sin"):
                return f"_sin({c1})"
            if fn in ("cos", "math_cos"):
                return f"_cos({c1})"
            if fn in ("tan", "math_tan"):
                return f"_tan({c1})"
            if fn in ("atan", "math_atan"):
                return f"_atan({c1})"
            if fn in ("asin", "math_asin"):
                return f"_asin({c1})"
            if fn in ("acos", "math_acos"):
                return f"_acos({c1})"
            if fn in ("exp", "math_exp"):
                return f"_exp({c1})"
            if fn in ("log", "math_log"):
                return f"_log({c1})"
            if fn == "math_log10":
                return f"_log10({c1})"
            if fn in ("sqrt", "math_sqrt"):
                return f"_sqrt({c1})"
            if fn in ("floor", "math_floor"):
                return f"_floor({c1})"
            if fn == "math_ceil":
                return f"_ceil({c1})"
            if fn == "round":
                return f"_round({c1})"
            if fn == "math_round":
                return f"_mround({c1})"
            if fn == "isNaN":
                return f"_isnan({c1})"
            if fn == "math_sqr":
                return f"_sqr({c1})"
            if fn == "math_erf":
                return f"_erf({c1})"
            if fn == "math_toRadians":
                return f"_rad({c1})"
            if fn == "math_toDegrees":
                return f"_deg({c1})"
        if tag == "call2":
            fn, c1, c2 = n[1], emit_scalar(n[2]), emit_scalar(n[3])
            if fn in ("pow", "math_pow"):
                return f"_pow({c1}, {c2})"
            if fn in ("atan2", "math_atan2"):
                return f"_atan2({c1}, {c2})"
            if fn in ("minOf", "math_min"):
                return f"_min({c1}, {c2})"
            if fn in ("maxOf", "math_max"):
                return f"_max({c1}, {c2})"
        if tag == "call_n":
            cs = [emit_scalar(a) for a in n[2]]
            if n[1] == "constrain":
                return f"_constrain({cs[0]}, {cs[1]}, {cs[2]})"
            return f"_map({', '.join(cs)})"
        raise _CfCompileBailout

    def emit_vec(n) -> str:
        tag = n[0]
        if tag == "num":
            return _cf_num_lit(n[1])
        if tag == "bool_lit":
            return repr(n[1])
        if tag == "var":
            return n[1]
        if tag == "unop":
            vc = emit_vec(n[2])
            if n[1] == "-":
                return f"(-({vc}))"
            if n[1] == "~":
                return f"_bnot({vc})"
            return f"np.where(({vc}) == 0.0, 1.0, 0.0)"
        if tag == "binop":
            op, lc, rc = n[1], emit_vec(n[2]), emit_vec(n[3])
            if op == "+":
                return f"({lc} + {rc})"
            if op == "-":
                return f"({lc} - {rc})"
            if op == "*":
                return f"({lc} * {rc})"
            if op == "/":
                return f"np.true_divide({lc}, {rc})"
            if op == "%":
                return f"np.fmod({lc}, {rc})"
            if op == "&":
                return f"_band({lc}, {rc})"
            if op == "|":
                return f"_bor({lc}, {rc})"
            if op == "^":
                return f"_bxor({lc}, {rc})"
            if op == "<<":
                return f"_shl({lc}, {rc})"
            return f"_shr({lc}, {rc})"
        if tag == "cmp":
            return f"np.where(({emit_vec(n[2])} {n[1]} {emit_vec(n[3])}), 1.0, 0.0)"
        if tag == "logic":
            lc, rc = emit_vec(n[2]), emit_vec(n[3])
            if n[1] == "&&":
                return f"np.where((({lc}) != 0.0) & (({rc}) != 0.0), 1.0, 0.0)"
            return f"np.where((({lc}) != 0.0) | (({rc}) != 0.0), 1.0, 0.0)"
        if tag == "call1":
            fn, c1 = n[1], emit_vec(n[2])
            if fn in ("abs", "math_abs"):
                return f"np.abs({c1})"
            if fn in ("sin", "math_sin"):
                return f"np.sin({c1})"
            if fn in ("cos", "math_cos"):
                return f"np.cos({c1})"
            if fn in ("tan", "math_tan"):
                return f"np.tan({c1})"
            if fn in ("atan", "math_atan"):
                return f"np.arctan({c1})"
            if fn in ("asin", "math_asin"):
                return f"np.arcsin({c1})"
            if fn in ("acos", "math_acos"):
                return f"np.arccos({c1})"
            if fn in ("exp", "math_exp"):
                return f"np.exp({c1})"
            if fn in ("log", "math_log"):
                return f"np.log({c1})"
            if fn == "math_log10":
                return f"np.log10({c1})"
            if fn in ("sqrt", "math_sqrt"):
                return f"np.sqrt({c1})"
            if fn in ("floor", "math_floor"):
                return f"np.floor({c1})"
            if fn == "math_ceil":
                return f"np.ceil({c1})"
            if fn == "round":
                return f"(np.floor(({c1}) + 0.5) + 0.0)"
            if fn == "math_round":
                return f"_mround({c1})"
            if fn == "isNaN":
                return f"_isnan({c1})"
            if fn == "math_sqr":
                return f"np.square({c1})"
            if fn == "math_erf":
                return f"_erf({c1})"
            if fn == "math_toRadians":
                return f"np.deg2rad({c1})"
            if fn == "math_toDegrees":
                return f"np.rad2deg({c1})"
        if tag == "call2":
            fn, c1, c2 = n[1], emit_vec(n[2]), emit_vec(n[3])
            if fn in ("pow", "math_pow"):
                return f"_pow({c1}, {c2})"
            if fn in ("atan2", "math_atan2"):
                return f"np.arctan2({c1}, {c2})"
            if fn in ("minOf", "math_min"):
                return f"_min({c1}, {c2})"
            if fn in ("maxOf", "math_max"):
                return f"_max({c1}, {c2})"
        if tag == "call_n":
            cs = [emit_vec(a) for a in n[2]]
            if n[1] == "constrain":
                return f"_constrain({cs[0]}, {cs[1]}, {cs[2]})"
            return f"_map({', '.join(cs)})"
        raise _CfCompileBailout

    try:
        sc_expr = emit_scalar(rhs)
    except _CfCompileBailout:
        return None

    bind_lines = []
    for idx, pname in enumerate(_CF_PARAM_NAMES):
        if pname in used_params:
            if idx < num_params:
                bind_lines.append(f"    {pname} = float(p[{idx}])")
            else:
                # IJ1 assigns only the first num_params slots, even for y=a+c*x.
                bind_lines.append(f"    {pname} = float(_get_variable({pname!r}))")
    binds = "\n".join(bind_lines)

    sc_src = f"def _cf_scalar(p, x):\n{binds}\n    return float({sc_expr})\n"

    sc_ns = {
        "__builtins__": {"abs": abs, "float": float},
        "_get_variable": macro.get_variable,
        "_NAN": _CF_NAN,
        "_INF": _CF_INF,
        "_NINF": _CF_NINF,
        "_sin": _cf_sin,
        "_cos": _cf_cos,
        "_tan": _cf_tan,
        "_atan": math.atan,
        "_atan2": math.atan2,
        "_asin": _cf_asin,
        "_acos": _cf_acos,
        "_exp": _cf_exp,
        "_log": _cf_log,
        "_log10": _cf_log10,
        "_sqrt": _cf_sqrt,
        "_floor": _cf_floor,
        "_ceil": _cf_ceil,
        "_round": _cf_round,
        "_mround": _cf_math_round,
        "_pow": _cf_pow,
        "_min": _cf_min,
        "_max": _cf_max,
        "_isnan": _cf_isnan,
        "_sqr": _sqr,
        "_erf": _cf_erf_scalar,
        "_rad": math.radians,
        "_deg": math.degrees,
        "_constrain": _cf_constrain,
        "_map": _cf_map,
        "_div": java_math.divide,
        "_rem": java_math.remainder,
        "_band": java_math.band,
        "_bor": java_math.bor,
        "_bxor": java_math.bxor,
        "_bnot": java_math.bnot,
        "_shl": java_math.shift_left,
        "_shr": java_math.shift_right,
    }
    exec(compile(sc_src, "<cf-custom-scalar>", "exec"), sc_ns)
    if scalar_only:
        return sc_ns["_cf_scalar"], None

    try:
        vc_expr = emit_vec(rhs)
    except _CfCompileBailout:
        return sc_ns["_cf_scalar"], None
    vc_src = (
        f"def _cf_vec(p, x):\n{binds}\n"
        f"    _r = {vc_expr}\n"
        f"    if not isinstance(_r, np.ndarray) or _r.shape != x.shape:\n"
        f"        return np.broadcast_to(np.asarray(_r, dtype=np.float64), x.shape).copy()\n"
        f"    if _r.dtype != np.float64:\n"
        f"        return _r.astype(np.float64)\n"
        f"    return _r\n"
    )
    vc_ns = {
        "__builtins__": {"float": float, "isinstance": isinstance},
        "_get_variable": macro.get_variable,
        "np": np,
        "_NAN": _CF_NAN,
        "_INF": _CF_INF,
        "_NINF": _CF_NINF,
        "_pow": _cf_np_pow,
        "_min": _cf_np_min,
        "_max": _cf_np_max,
        "_mround": _cf_np_math_round,
        "_isnan": _cf_np_isnan,
        "_erf": _cf_np_erf,
        "_constrain": _cf_np_constrain,
        "_map": _cf_np_map,
        "_band": _cf_np_band,
        "_bor": _cf_np_bor,
        "_bxor": _cf_np_bxor,
        "_bnot": _cf_np_bnot,
        "_shl": _cf_np_shl,
        "_shr": _cf_np_shr,
    }
    exec(compile(vc_src, "<cf-custom-vec>", "exec"), vc_ns)
    return sc_ns["_cf_scalar"], vc_ns["_cf_vec"]




