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

import time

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

#: `Minimizer.SUCCESS` / `Minimizer.INITIALIZATION_FAILURE`, `Minimizer.java:72, :74`.
MINIMIZER_SUCCESS = 0
MINIMIZER_INITIALIZATION_FAILURE = 1

#: `Minimizer.STATUS_STRING`, `Minimizer.java:86-91`. All six, because `getStatusString:650`
#: indexes the array with whatever `getStatus()` answers and a table missing five of its rows
#: would turn a later minimizer's result into an `IndexError` rather than into a sentence.
#: Only index 0 is reachable from here; `tests/test_fitter.py` §3 says so against this tuple.
MINIMIZER_STATUS_STRING = (
    "Success",                                                    # :86
    "Initialization failure; no result",                          # :87
    "Aborted",                                                    # :88
    "Re-initialization failure (inaccurate result?)",             # :89
    "Max. no. of iterations reached (inaccurate result?)",        # :90
    "Max. no. of restarts reached (inaccurate result?)",          # :91
)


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
    """`ij.measure.CurveFitter`, **the `STRAIGHT_LINE` fit and the three methods it reaches**.

    The module docstring has the whole argument for why one fit type of twenty-five is a
    coherent thing to build. In short: `doFit:214-218` branches on `fitType == STRAIGHT_LINE`
    before it touches `minimizer`, and that branch's body is four statements.

    **The fields are ij1's, at ij1's initialisers**, and three of them are the fit's whole
    memory: `finalParams`, `numParams` and the `offsetParam`/`factorParam`/`hasSlopeParam`
    triple `getOffsetAndFactorParams` writes. `sumY`/`sumY2`/`sumWeights` start at
    `Double.NaN` (`:131-132`) rather than at zero, which is observable through
    `get_sum_y`/`get_sum_y2` on an unfitted instance and is the only way to tell *not fitted
    yet* from *fitted an empty table*.

    **What is absent is named on the method that would have needed it** — `do_fit` for every
    fit type but one, and `get_r_squared`/`get_residuals`/`get_status` not at all, because
    `FractalBoxCounter` calls none of them and a method transcribed with no caller and no
    reference row is arithmetic nothing grades.
    """

    def __init__(self, x_data, y_data):
        """`CurveFitter(double[], double[])`, `:159-183` — and it **drops NaN pairs**.

            for (int jj=0; jj<xData.length; jj++)
                if (!Double.isNaN(xData[jj] + yData[jj])) cleanPoints++;

        The test is on the **sum**, so a NaN in either array removes the pair, and `numPoints`
        is the length of what survives rather than of what was passed. The arrays are shared
        by reference when nothing was dropped and copied when something was (`:165-181`),
        which this reproduces as a copy either way: `Plane`-style aliasing of a caller's array
        is a hazard ADR 0007 spent a document on, and no reference cell can see the
        difference because nothing here writes to the data.

        **An infinity is not a NaN and stays**, which matters to the one caller there is:
        `FractalBoxCounter.doBoxCounts:233` is `(float)Math.log(boxSum)` and `boxSum` is 0 for
        no box at all — so a `-Infinity` reaches this constructor rather than being filtered
        out. `+Inf + -Inf` is the only pair of infinities that is dropped.
        """
        xs = np.asarray(x_data, dtype=np.float64).ravel()
        ys = np.asarray(y_data, dtype=np.float64).ravel()
        with np.errstate(invalid="ignore"):
            keep = ~np.isnan(xs + ys)                     # :162, :173
        #: `:166-167` / `:179-180`. The copy is unconditional here; see the docstring.
        self.x_data = np.array(xs[keep], dtype=np.float64)
        self.y_data = np.array(ys[keep], dtype=np.float64)
        #: `:182` — the length **after** the filter.
        self.num_points = int(self.x_data.size)
        #: `:125`, `-1` for *no fit has been asked for*.
        self.fit_type = -1
        #: `:131-132` — `Double.NaN`, not zero. See the class docstring.
        self.sum_y = float("nan")
        self.sum_y2 = float("nan")
        self.sum_weights = float("nan")
        #: `:127` — no weights. `doRegression` reads `weights==null` per point.
        self.weights = None
        self.num_params = 0                              # :133
        self.num_regression_params = 0                   # :145
        self.offset_param = -1                           # :146
        self.factor_param = -1                           # :147
        self.has_slope_param = False                     # :148
        self.final_params = None                         # :149
        self.linear_regression_used = False              # :150
        #: `:139`, `private long time` — the elapsed milliseconds `getResultString:665`
        #: prints. **ij1 measures it from `:213`, above the branch**, so a straight-line fit
        #: times the regression and a minimized one times the simplex *plus* the initial
        #: parameter estimate (`:231` re-reads the clock inside the else-arm, so the else-arm
        #: excludes it and this arm does not). Zero until `do_fit` runs.
        self.time = 0                                    # :139
        #: `:153`, and ij1's initialiser is **not** `SUCCESS` — a `CurveFitter` that was never
        #: fitted reports `INITIALIZATION_FAILURE` if anything asks the minimizer. `get_status`
        #: below never reads this field on the one path this class has, because
        #: `linearRegressionUsed` short-circuits it; it is declared so that the field a reader
        #: looks for is where ij1 put it and carries ij1's value.
        self.minimizer_status = 1                        # :153, Minimizer.INITIALIZATION_FAILURE
        #: `:154`, `private String errorString` — set by `makeInitialParamsAndVariations`
        #: (`:979`, `:1027-1033`) and `prepareModifiedFitType` (`:1295`, `:1302`), which are
        #: both inside the minimizer arm `do_fit` refuses. So it is `None` for every fit this
        #: class can perform, and `get_status_string` takes its other branch every time.
        self.error_string = None                         # :154
        #: `:151` — set only by `prepareModifiedFitType` for a power-law fit through the
        #: origin, which is a `POWER_REGRESSION` path this class does not reach. Declared
        #: because `doRegression:916` reads it and a reader finding it absent could not tell
        #: whether the branch was dropped or is unreachable.
        self.restrict_power = False

    def do_fit(self, fit_type: int, show_settings: bool = False) -> None:
        """`doFit(int)`, `:190-192` into `doFit(int, boolean)`, `:200-262`.

        `doFit(fitType)` is `doFit(fitType, false)` and nothing else, so the default is ij1's
        one-argument overload rather than a convenience.

        **`show_settings` is accepted and cannot be read on this path**, which is a
        transcription and not a shortfall: `:224`'s `if (showSettings) settingsDialog()` is
        inside the *else* of `:214`'s `this.fitType == STRAIGHT_LINE`, so ij1 ignores the flag
        for a straight-line fit too. [#588](https://github.com/aseeber/PyFiji/issues/588)
        added the parameter because `Fitter.java:102` is `cf.doFit(fitType,
        settings.getState())` and a port whose only door was the one-argument form would have
        had to drop the *Show settings* checkbox or lie about where its value went.

        The statements, in ij1's order:

            if (!(fitType>=STRAIGHT_LINE && fitType<fitList.length || fitType==CUSTOM))
                throw new IllegalArgumentException("Invalid fit type");      # :201-202
            this.fitType = fitType;                                          # :205
            if (isModifiedFitType(fitType)) ...                              # :206-207
            numParams = getNumParams();                                      # :208
            if (fitType != CUSTOM) getOffsetAndFactorParams();               # :209-210
            calculateSumYandY2();                                            # :212
            if (this.fitType == STRAIGHT_LINE) { ... doRegression ... }       # :214-218

        **`:201`'s range check comes before the fit-type refusal below**, and the order is
        kept: `do_fit(99)` is ij1's `IllegalArgumentException` (a `ValueError` here, since
        ij1's is a *rejected argument* and not a shortfall of this port), where `do_fit(POLY2)`
        is a `NotTranscribed`. A transcription that refused first would report a legal fit type
        and an illegal one with the same exception.

        **`calculateSumYandY2` runs and its result is unread on this path**, which is worth a
        sentence rather than an omission: `doRegression:872-873` declares its *own* `sumY`,
        `sumY2` and `sumWeights` locals and only falls back to the fields when
        `!hasSlopeParam` (`:900-903`) — and `STRAIGHT_LINE` has a slope. So the fields this
        line writes are read by `getSumResidualsSqr`'s neighbours and by the minimizer's
        `maxAbsError` (`:236`), neither of which is on this path. Kept because the fields are
        public state a caller can read, and dropping it would make `get_sum_y` answer `NaN`
        after a fit that ij1 leaves it set by.
        """
        from pyfiji.ij1.shortfall import NotTranscribed

        if not (STRAIGHT_LINE <= fit_type < len(FIT_LIST)):   # :201-202
            # `fitType==CUSTOM` is the second disjunct and is a macro-defined equation
            # (`:203-204` then requires a formula); `doFit(String)` is the only door that sets
            # it and this class has no `Interpreter`, so `CUSTOM` is out of range here on
            # purpose and lands in this message exactly as `-1` or `99` do.
            raise ValueError("Invalid fit type")
        if fit_type != STRAIGHT_LINE:
            raise NotTranscribed(
                f"CurveFitter.doFit({FIT_LIST[fit_type]!r}) minimizes squared residuals with "
                f"ij.measure.Minimizer's simplex (CurveFitter.java:219-245) over initial "
                f"parameters makeInitialParamsAndVariations estimates per fit type "
                f"(:1000-1176); STRAIGHT_LINE is the one arm that takes :214-218's "
                f"regression instead and needs no minimizer at all")
        self.fit_type = fit_type                              # :205
        # `:206-207`'s `isModifiedFitType` is POWER_REGRESSION, EXP_REGRESSION, RODBARD,
        # RODBARD2 and GAUSSIAN (`:1261-1264`) — all refused above.
        self.num_params = self.get_num_params()               # :208
        self._get_offset_and_factor_params()                  # :210
        self._calculate_sum_y_and_y2()                        # :212
        # `:215` — **`{0, 0, 0}` and not `new double[numParams+1]`**, and ij1's comment says
        # why in four words: *"(does not work with 0 initial slope)"*. It is a red herring on
        # this arm — `doRegression` overwrites both parameters from the data and never reads
        # the incoming slope — and it is transcribed as the literal because the comment is
        # about the *other* callers of `doRegression`, which arrive from the minimizer with a
        # slope that is being searched for.
        start_time = time.time()                              # :213
        self.final_params = np.zeros(3, dtype=np.float64)     # :215
        self._do_regression(self.final_params)                # :216
        self.linear_regression_used = True                    # :217
        # `:261`. `System.currentTimeMillis()` is a whole number of milliseconds and
        # `time.time()` is a float of seconds, so the subtraction is done in seconds and
        # truncated the way Java's already is — a straight-line fit over six points is 0 ms on
        # both, which is what `get_result_string`'s *"Time: 0 ms"* line reports and what makes
        # that line reproducible at all. `time.time()` rather than `perf_counter` because ij1
        # reads a wall clock and a wall clock is what can go backwards across an NTP step.
        self.time = int((time.time() - start_time) * 1000)    # :261

    def get_num_params(self) -> int:
        """`getNumParams()`, `:387-392` — `getNumParams(fitType)` for a non-custom fit.

        `:398` is `case STRAIGHT_LINE: return 2`, which is the whole of what this door can
        answer here. The static overload's other twenty-four arms are not transcribed for
        `do_fit`'s reason: a parameter count for a fit that cannot run grades nothing.
        """
        if self.fit_type == STRAIGHT_LINE:                    # :398
            return 2
        raise ValueError(f"getNumParams: fit type {self.fit_type} is not STRAIGHT_LINE")

    def get_params(self):
        """`getParams()`, `:556-562`.

            return finalParams==null ? minimizer.getParams() : finalParams;

        **The array is `numParams+1` long and the last element is the sum of squared
        residuals**, not a parameter — `doRegression:932` writes `params[numParams]`. So
        `get_params()[2]` on a straight-line fit is a residual, and `FractalBoxCounter.plot`
        reads `p[1]` for the slope and never asks how long the array is.

        The `finalParams == null` arm is the minimizer's all-NaN result for a fit that never
        started, which `do_fit` cannot leave behind: it either raises or assigns.
        """
        if self.final_params is None:
            raise ValueError(
                "getParams before a successful doFit reads Minimizer.getParams (:561), which "
                "is the all-NaN array of a fit that did not start — this class has no "
                "Minimizer, so no call can reach that arm")
        return self.final_params

    def f(self, p, x):
        """`f(double[], double)`, `:466-469` — the instance door onto the static evaluator.

            public final double f(double[] p, double x) { return f(fitType, p, x); }

        `FractalBoxCounter.plot:212` calls exactly this, once per point of the drawn line, and
        it is the reason `f` above is vectorised: the loop is 100 points in ij1 and one array
        here.
        """
        return f(self.fit_type, p, x)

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
        """`getName()`, `:746-754` — `fitList[fitType]`, the fit's display name.

        ij1's two guards above the lookup are `CUSTOM` (`:747-748`) and the two *internal*
        fit types `GAUSSIAN_INTERNAL`/`RODBARD_INTERNAL` (`:749-752`), which are 100, 101 and
        102 — all three outside `FIT_LIST`'s range, and all three set only by paths `do_fit`
        refuses. The two internal arms **assign to `fitType`**, so they are not guards at all
        but repairs ij1 makes lazily in a getter; transcribing them would mean writing the
        field from a method whose name says it reads.
        """
        return FIT_LIST[self.fit_type]                        # :753

    def get_formula(self) -> str:
        """`getFormula()`, `:757-765` — `fList[fitType]`, the equation.

        Same three arms as `get_name` and the same reason they are absent. This is the first
        line `get_result_string` prints and the title `CurveFitter.getPlot:1438` gives the
        plot window, which is why a straight-line fit's plot is called `y = a+bx`.
        """
        return F_LIST[self.fit_type]                          # :764

    def get_macro_code(self) -> str:
        """`getMacroCode()`, `:772-780` — `fMacro[fitType]`.

        ij1's javadoc (`:767-771`) is the finding and it is not about syntax: the macro code
        *"is not neccessarily the equation acutally used for the fit"*. For `STRAIGHT_LINE`
        the two agree term for term (`y = a+bx` against `y = a+x*b`), so the one fit this
        class performs is the one where the caveat costs nothing.
        """
        return F_MACRO[self.fit_type]                         # :779

    def get_iterations(self) -> int:
        """`getIterations()`, `:704-706`.

            return linearRegressionUsed ? 1 : minimizer.getIterations();

        **One, always, here** — ij1's own javadoc says *"Returns 1 in case the fit was done by
        linear regression only"* — and the else-arm is the minimizer `do_fit` refuses. The `1`
        is a literal in ij1 rather than a count of anything: `doRegression` makes one pass.
        """
        if self.linear_regression_used:                       # :705
            return 1
        raise NotImplementedError(                            # :705, minimizer.getIterations()
            "getIterations off a minimized fit reads Minimizer.getIterations; this class has "
            "no Minimizer and do_fit refuses every fit type that would need one")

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

        `error_string` is `None` for every fit this class can perform (see `__init__`), so
        this is always the table lookup and always `"Success"`. The field is read rather than
        dropped because it is ij1's own answer to *"why did the fit not start"* and a later
        minimizer landing inherits the branch already written.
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

        Vectorised, because `f` is — `_f_array`'s whole design — and because the result feeds
        two sums in `get_sd` rather than a per-point report.
        """
        params = self.get_params()                            # :570
        return np.asarray(self.y_data, dtype=np.float64) - f(  # :573
            self.fit_type, params, np.asarray(self.x_data, dtype=np.float64))

    def get_sum_residuals_sqr(self) -> float:
        """`getSumResidualsSqr()`, `:582-584`.

            return getParams()[numParams];  // value is stored as last element by the minimizer

        **Not a sum computed here** — it is the slot `doRegression:932` wrote, which is why
        `get_params` warns that `get_params()[2]` on a straight-line fit is a residual rather
        than a parameter. The clamp at `:928-929` means a perfect fit reports a small positive
        number, and `_do_regression`'s docstring has the account.
        """
        return float(self.get_params()[self.num_params])      # :583

    def get_sd(self) -> float:
        """`getSD()`, `:593-603` — the root-mean-square of the residuals times `sqrt(n/(n-1))`.

            double stdDev = (sum2-sum*sum/n);   // sum of squared residuals
            return Math.sqrt(stdDev/(n-1.0));

        ij1's comment on `stdDev` is wrong in the way that matters least: the line subtracts
        the mean, so it is the sum of squared residuals **about their own mean**, not the sum
        of squared residuals — and `getSumResidualsSqr` above is the other quantity. The two
        differ by `sum*sum/n` whenever the residuals do not average to zero, which for a
        straight-line fit through its own regression they very nearly do.

        **`n` is the residual count and `n-1` can be zero.** Two points are the fewest
        `Fitter.getData:153` admits, so `n-1` is at least 1 from that door; a caller handing
        this class one point reaches Java's `0.0/0.0` and gets `NaN`, which `_jdiv` is this
        module's established way of spelling rather than a `ZeroDivisionError`.

        Summed left to right in ij1's order, `_calculate_sum_y_and_y2`'s reason.
        """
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
        """`getRSquared()`, `:615-622`.

            if (Double.isNaN(sumY)) calculateSumYandY2();
            double sumMeanDiffSqr = sumY2 - sumY*sumY/sumWeights;
            double rSquared = 0.0;
            if (sumMeanDiffSqr > 0.0) rSquared = 1.0 - getSumResidualsSqr()/sumMeanDiffSqr;
            return rSquared;

        **The lazy `calculateSumYandY2` is reachable here and nowhere else in this class**:
        `do_fit` runs it at `:212` for every fit, so the guard is for a caller that asks a
        fitter which has not been fitted — and that caller gets a `ValueError` out of
        `get_sum_residuals_sqr` two lines later rather than a number. Transcribed because the
        `NaN` initialiser `__init__` documents is what this line tests, and it is the only
        reader that test has.

        `sumMeanDiffSqr <= 0.0` answers a flat `0.0` rather than a `NaN` or a division: every
        `y` equal means every residual is zero too, and ij1 prefers *no correlation* to
        *undefined*. A single point reaches it as well, with `sumWeights` of 1.
        """
        if np.isnan(self.sum_y):                              # :616
            self._calculate_sum_y_and_y2()
        sum_mean_diff_sqr = self.sum_y2 - _jdiv(              # :617
            self.sum_y * self.sum_y, self.sum_weights)
        r_squared = 0.0                                       # :618
        if sum_mean_diff_sqr > 0.0:                           # :619
            r_squared = 1.0 - _jdiv(                          # :620
                self.get_sum_residuals_sqr(), sum_mean_diff_sqr)
        return r_squared                                      # :621

    def get_result_string(self) -> str:
        """`getResultString()`, `:656-677` — the block `Fitter.doFit:119` writes to the Log.

        Eleven lines for a straight-line fit, and the two `!linearRegressionUsed` arms
        (`:662`, `:664`) are **both** skipped — the completed-minimization count and the
        `(max: n)` beside the iteration count — so this port's output is ij1's output for this
        fit type rather than a subset of some other one. The `INITIALIZATION_FAILURE` early
        return at `:660-661` cannot fire either: `get_status` answers `SUCCESS` by
        construction for a regression.

        **It opens with a newline** (`:657`), so the Log gets a blank line above every fit —
        `ij1/ij.py`'s `log` writes the string as one entry and the leading `\\n` is ij1's own
        separator rather than an artefact of the join.

        **The parameter names are generated, not stored**: `char pChar = 'a'` incremented per
        parameter (`:670-675`), which is why a nine-parameter polynomial would be labelled
        `a`..`i` and why `fList`'s equations use those letters. Two here, `a` and `b`.

        `IJ.d2s(v, 5, 9)` is the three-argument form — five decimals unless that needs more
        than nine characters, in which case scientific notation — and `IJ.d2s(v, 5)` for
        `R^2`, which is the two-argument form and never switches. Both are `ij1/ij.py`'s one
        `d2s`, told apart by whether `max_digits` is given.
        """
        from pyfiji.ij1.ij import d2s

        result = ("\nFormula: " + self.get_formula()          # :657
                  + "\nMacro code: " + self.get_macro_code()  # :658
                  + "\nStatus: " + self.get_status_string())  # :659
        if self.get_status() == 1:                            # :660, INITIALIZATION_FAILURE
            return result                                     # :661
        if not self.linear_regression_used:                   # :662
            raise NotImplementedError(
                "getResultString's :662 line reports minimizer.getCompletedMinimizations(); "
                "this class has no Minimizer and do_fit refuses every fit that needs one")
        result += "\nNumber of iterations: " + str(self.get_iterations())      # :663
        # `:664`'s `" (max: " + minimizer.getMaxIterations() + ")"` is the other half of the
        # same `!linearRegressionUsed` guard and is skipped for the same reason.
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
        """`setStatusAndEsc(String, boolean)`, `:699-701` — **one statement, to the minimizer.**

            minimizer.setStatusAndEsc(ijStatusString, checkEscape);

        `Fitter.doFit:90` calls it before every fit and this class has no `Minimizer`, so the
        call has nowhere to land. It is **not** a refusal: the whole of what the statement
        does is arrange for the simplex to post an iteration count to the status bar and to
        watch for ESC, and a regression that makes one pass can do neither — ij1's own
        javadoc ends *"checking for ESC does not work in the Event Queue thread"*, which is
        why `Fitter.java:249-257` runs the fit on a thread of its own in the first place.

        So the arguments are stored and nothing reads them, which is exactly as observable as
        ij1's behaviour on this path: a straight-line fit in Fiji posts no iteration status
        either, because the minimizer it was handed to is never started.
        """
        self.ij_status_string = ij_status_string              # :700
        self.check_escape = bool(check_escape)                # :700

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
        """`getOffsetAndFactorParams()`, `:1184-1244` — the `STRAIGHT_LINE` case alone.

            case STRAIGHT_LINE:
            case POLY2: ... case POLY8:
                offsetParam = 0;
                factorParam = 1;
                hasSlopeParam = true;
                break;
            ...
            numRegressionParams = 0;
            if (offsetParam >= 0) numRegressionParams++;
            if (factorParam >= 0) numRegressionParams++;

        **`numRegressionParams == numParams` is what makes this fit need no minimizer**, and
        it is true of `STRAIGHT_LINE` and of nothing else in the switch: the polynomials share
        the case label and have three to nine parameters, so two of theirs come from regression
        and the rest from the simplex. The `2` below is therefore not a constant of this
        method — it is `offsetParam >= 0` plus `factorParam >= 0`, counted the way ij1 counts
        it, so a later fit type added here cannot inherit a wrong total.

        The three assignments are reset to ij1's `-1`/`-1`/`false` first (`:1185-1187`), which
        matters only for a second `doFit` on one instance — a call this class allows and
        `FractalBoxCounter` never makes.
        """
        self.offset_param = -1                                # :1185
        self.factor_param = -1                                # :1186
        self.has_slope_param = False                          # :1187
        if self.fit_type == STRAIGHT_LINE:                    # :1189
            self.offset_param = 0                             # :1191
            self.factor_param = 1                             # :1192
            self.has_slope_param = True                       # :1193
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


