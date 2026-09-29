"""TRANSCRIPTION — ij/measure/SplineFitter.java, the int-array door.

221 lines, one caller in the whole of PyFiji's backlog: `LUT_Editor`'s `Spline Fitting`
scale method (`LUT_Editor.java:392-401`), which is `Image ▸ Color ▸ Edit LUT...`'s `Set...`
button. `ij1/lut_editor.py` is the only importer.

WHY THE FLOAT DOOR IS NOT HERE
==============================
The class has three constructors and three `evalSpline` overloads over two element types. Only
`SplineFitter(int[], int[], int)` (`:23-25`) and `evalSpline(int[], int[], int, double)`
(`:175-196`) are reachable from a menu row today; the `float[]` pair (`:30-36`, `:198-219`) and
the `closed` periodic continuation (`:93-115`) belong to `ij.gui.PolygonRoi.fitSpline`, which
`ij1/roi_decoder.py:667` already refuses by name. The two arms are the **same arithmetic** at a
different element type — `initSpline`'s body is duplicated in the source, line for line, with
`int[]` swapped for `float[]` — so the absent half is a door and not a gap, and
`test_lut_editor.py` pins that reading against the source rather than asserting it.

`evalSpline(double)` (`:167-172`) is the instance dispatcher that picks between the two stores.
It has no caller here: `LUT_Editor` passes its knots back in on every call.

DIVISION BY ZERO IS A REACHABLE STATE OF THIS CLASS, AND JAVA'S ANSWER IS NOT PYTHON'S
======================================================================================
`:188` is `ba = x[rs]-x[ls]` and `:195` divides by it. Nothing in the class requires the knots
to be distinct — the javadoc *asks* for it (`:6`) and no constructor checks — and
`LUT_Editor.scaleUsingSplineFitting` builds colliding knots the moment `newSize<mapSize`
(`:389`'s `(int)(i*(double)newSize/(mapSize-1))`). Java answers `NaN` for `0.0/0.0` and carries
on; Python raises `ZeroDivisionError`. `_jdiv` below is the bridge, and it is a **divergence in
service of fidelity**: without it the port would raise where ij1 returns a palette of zeros,
which `docs/wayfinder/lut-editor-reference.tsv`'s `scale/SplineFitting/256->128` rows measure
in all three channels.

That arm is unreachable through `scale` (`LUT_Editor.java:326-333` sends every shrink to
replication) and is measured anyway, because a method that cannot be called from one caller is
still a method — `docs/wayfinder/lut-editor-rows.md` §6.
"""
from __future__ import annotations

import math


def _jdiv(numerator: float, denominator: float) -> float:
    """Java's `double / double`, which does not raise.

    `0.0/0.0` is `NaN`, `x/0.0` is a signed infinity, and everything else is Python's own
    division. Four lines rather than a `try` at each of the two sites, so the two cannot drift.
    """
    if denominator != 0.0:
        return numerator / denominator
    if numerator == 0.0 or numerator != numerator:
        return math.nan
    return math.inf if numerator > 0.0 else -math.inf


class SplineFitter:
    """SplineFitter, SplineFitter.java:15-221 — natural cubic splines, zero end curvature.

    Constructed from knots `x` (increasing) and values `y`; `eval_spline` answers anywhere
    inside the knot range, and outside it too — the binary search clamps to the end interval
    and the cubic is then extrapolated, which is what `LUT_Editor`'s `i` loop relies on at
    `i == newSize-1` when the last knot sits below it.
    """

    def __init__(self, x, y, n: int):
        """SplineFitter(int[], int[], int), SplineFitter.java:23-25 → initSpline:41-90.

        Thomas's algorithm over the tridiagonal system, in the source's own two passes.
        `y2[0]` and `y2[n-1]` are pinned to zero (`:51-54`) — that pinning *is* the "natural"
        boundary condition, and it is why the forward pass starts at `j=1`.
        """
        self.y2 = [0.0] * n                                   # :46
        c_p = [0.0] * n                                       # :47
        # `:51-54`. Both ends, and `c_p[n-1]`/`y2[n-1]` are written before the loop that
        # would otherwise reach them.
        c_p[0] = 0.0
        self.y2[0] = 0.0
        c_p[n - 1] = 0.0
        self.y2[n - 1] = 0.0

        new_x = float(x[1])                                   # :57
        new_y = float(y[1])                                   # :58
        cj = float(x[1] - x[0])                               # :59
        new_dj = _jdiv(float(y[1] - y[0]), cj)                # :60

        j = 1                                                 # :63
        while j < n - 1:                                      # :64
            old_x = new_x                                     # :65
            old_y = new_y                                     # :66
            aj = cj                                           # :67
            old_dj = new_dj                                   # :68
            new_x = float(x[j + 1])                           # :70
            new_y = float(y[j + 1])                           # :71
            cj = new_x - old_x                                # :72
            new_dj = _jdiv(new_y - old_y, cj)                 # :73
            bj = 2.0 * (cj + aj)                              # :74
            inv_denom = _jdiv(1.0, bj - aj * c_p[j - 1])      # :75
            dj = 6.0 * (new_dj - old_dj)                      # :76
            self.y2[j] = (dj - aj * self.y2[j - 1]) * inv_denom   # :77
            c_p[j] = cj * inv_denom                           # :78
            j += 1                                            # :79

        while j > 0:                                          # :83
            j -= 1                                            # :84
            self.y2[j] = self.y2[j] - c_p[j] * self.y2[j + 1]  # :85

        self.ixpoints = list(x)                               # :87
        self.iypoints = list(y)                               # :88
        self.npoints = n                                      # :89

    def eval_spline(self, x, y, n: int, xp: float) -> float:
        """evalSpline(int[], int[], int, double), SplineFitter.java:175-196.

        The binary search narrows to an interval `[ls, rs]` **one wide at most** and never
        checks that `xp` is inside it, so a point outside the knots extrapolates off the end
        cubic rather than clamping. The evaluation is Hornbeck's form — the two cubic terms
        `C` and `D` are computed against `ba2` and divided by `6*ba` at the end — which is
        why the whole method is four multiplications and one division and not a Horner loop.
        """
        ls = 0                                                # :180
        rs = n - 1                                            # :181
        while rs > 1 + ls:                                    # :182
            m = int(math.floor(0.5 * (ls + rs)))              # :183
            if x[m] < xp:                                     # :184-185
                ls = m
            else:                                             # :186
                rs = m
        ba = float(x[rs] - x[ls])                             # :188
        xa = xp - x[ls]                                       # :189
        bx = float(x[rs]) - xp                                # :190
        ba2 = ba * ba                                         # :191
        lower = xa * y[rs] + bx * y[ls]                       # :192
        c = (xa * xa - ba2) * xa * self.y2[rs]                # :193
        d = (bx * bx - ba2) * bx * self.y2[ls]                # :194
        return _jdiv(lower + _jdiv(c + d, 6.0), ba)           # :195
