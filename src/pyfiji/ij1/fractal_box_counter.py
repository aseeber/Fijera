"""TRANSCRIPTION — ij/plugin/filter/FractalBoxCounter.java, and `Analyze ▸ Tools ▸ Fractal Box Count...`.

Two hundred and forty lines, seven methods, and the row is a **measurement**: it covers a
one-pixel-wide binary border with boxes of nine sizes, counts the boxes that caught anything,
fits a straight line through the logs and reports the negative slope as a fractal dimension.
`ij.measure.CurveFitter` is the only class it reaches that this port did not already have, and
[#428](https://github.com/aseeber/PyFiji/issues/428) is why `curve_fitter.CurveFitter` exists.

| ij1 | here |
| --- | --- |
| `setup(arg, imp)` `:43-46` | `FractalBoxCounter.setup` |
| `run(ip)` `:48-86` | `FractalBoxCounter.run` |
| `s2ints(s)` `:90-99` | `FractalBoxCounter.s2ints` |
| `FindMargins(ip)` `:101-146` | `FractalBoxCounter.find_margins` |
| `count(size, ip)` `:148-187` | `FractalBoxCounter.count` |
| `plot()` `:189-222` | `fit_line` + `plot_curve`, then `FractalBoxCounter.plot` |
| `doBoxCounts(ip)` `:224-239` | `FractalBoxCounter.do_box_counts` |
| `sizes`, `blackBackground` `:33-34` | `SIZES_S`, `BLACK_BACKGROUND_S` |

WHERE THE ROW STOPS, AND WHY NEITHER MEASURED SPECIMEN REACHES IT
================================================================

`:216` is `new Plot("Plot", "log (box size)", "log (count)", px, py)` and `:220` shows it.
`ij.gui.Plot` is 4,440 lines and PyFiji has none of it — `ij1/profiler.py:103-116` hosts the
only two members of it this tree holds, and says why there is no `plot.py`. So `plot` below
transcribes `:190-215` and raises at `:216`, which is the first statement that needs the class.

**What that costs is nothing the measured cell can see**, and that is the unusual part.
`docs/wayfinder/command-effects.tsv:367` is `THREW` on *both* specimens and neither of them
reaches `doBoxCounts` at all:

  * **specimen A** is 8-bit and **not binary**, so `:73`'s `ip.isBinary()` is false and the row
    stops at `:74`'s `IJ.error("8-bit binary image (0 and 255) required.")` — after `:72`'s
    `imp.deleteRoi()`, which is why the cell carries `img.roi=0:32,32,16,16>none`. A row that
    refuses is not a row that changed nothing; `tests/test_edm.py:301-337` wrote that down
    before this file existed, because `ij.plugin.filter.EDM` raises the same string from the
    same test and does **not** delete the roi first.
  * **specimen B** is 16-bit, so `PlugInFilterRunner`'s type check answers first with
    `"Fractal Box Count..." requires an image of type: \\n \\n 8-bit grayscale`
    (`plugin_filter_runner.wrong_type`) and `run` is never called.

So the row **runs** — both cells are reproduced end to end — and a click on a genuinely binary
image reaches a named absence four methods down. `ij1/z_projector.py` is the precedent for a
built row with a cited arm it has not got; `command_survey.classify_row` files this one under
`runs` because `is_built` is a predicate on the class and the label, and the arm is inside.

THE THREE WAYS THIS ROW ENDS BADLY, AND ONLY TWO OF THEM ARE EXCEPTIONS
======================================================================

The box-size field is a free-text `String` and `s2ints` puts no bound on what comes out of it,
so three of its answers reach `count` and behave differently:

1. **A negative size throws.** `maxBoxSize` is `Math.max(0, size)` over the list (`:69-70`), so
   `-2` leaves it at **0** and `counts` is `new int[1]` (`:71`); `count` then clears
   `counts[1..size*size]` at `:159-160` and dies on the first index. ij1 raises
   `ArrayIndexOutOfBoundsException`, this raises `IndexError`, and the reference's `count`
   group records both.
2. **A size of zero hangs, and this is not measured because measuring it would hang.** `x+=size`
   at `:166` never advances, `x+size>=right` is never true for a roi of positive width, and
   `done` is never set — an infinite loop inside a menu click with no escape poll in it. It is
   named here and asserted as a *predicate* in `tests/test_fractal_box_counter.py` rather than
   run: the test checks that the loop's own advance condition is false at the first turn, which
   is the statement that hangs, without taking the turn. `tools/fractal_box_counter_reference.js`
   does not measure it either and says so in its header.
3. **An unparsable size is not an exception at all.** `:96` catches `NumberFormatException`,
   logs `"" + e` and returns `null`, and `:65-66` returns quietly — a click that reports
   success, writes one line to the Log and changes nothing.

`IJ.log("" + e)` is a **Java exception's `toString`** reaching a window whose text
`command-effects.tsv` records, so `_number_format_message` below spells Java 8's wording rather
than Python's. The reference's `s2ints` group is where that string is measured instead of
guessed; the JRE this project measures against is `zulu8`, and a later JDK appends
`" under radix 10"` to the same message.

WHAT `FindMargins` DOES THAT ITS FOUR LOOPS DO NOT SAY
=====================================================

**Only the first loop can fail.** `left` is bounded at `:112-115` and answers
`No non-backround pixels found.` — ij1's spelling, typo included — for an image with no
foreground at all. The other three have no bound and need none: once a foreground pixel is
known to be in column `left`, the `top` scan of rows from `left` rightward must hit it, and the
`right` and `bottom` scans walk inward from beyond the edge over a region that contains it. So
the absence of three guards is a consequence of the first one, not an oversight — and the
`margins` group of the reference drives every specimen through both foregrounds to say so.

**It reads the image's dimensions and the processor's pixels**, which is the one place the two
can disagree: `:104-105` is `imp.getWidth()`/`getHeight()` where every `setRoi` below is on
`ip`. They are the same numbers for every click, because `PlugInFilterRunner` hands a filter
its own image's processor — noted because `setup` is what stores `imp`, and a `run` reached
without a `setup` would fail here and nowhere else.

WHAT THE ROW WRITES, AND WHERE
==============================

`doBoxCounts` appends to the **system** `ResultsTable` (`ResultsTable.getResultsTable()`,
`:227`), one row per click, labelled with `imp.getShortTitle()`. The column names are
`"C" + boxSize`, so two clicks with different box-size lists leave a table whose columns are the
*union* of the two — **and the cells a click did not measure read `0`, not blank.** So the second
row of a two-click table reports a box count of zero for a box size nobody counted, under a
header that says `C3` either way. That is `ResultsTable`'s behaviour rather than this row's, and
the reference's `rt` group clicks three times with two different lists to record it.

**The `D` column and `rt.show("Results")` are below the refusal** (`:236-237`), because `plot()`
returns `D` and `plot()` is where `ij.gui.Plot` is. That is ij1's own statement order and not a
choice made here: `:235` calls `plot()` before `:236` reads its result.

NOT TRANSCRIBED, and each is named rather than approximated
===========================================================

* `:216-220`, the four `ij.gui.Plot` statements — the subject of the second section above.
* `:84`, `IJ.register(FractalBoxCounter.class)` — garbage-collection protection for the two
  statics on 1.1 JVMs. Module state outlives the process here; `image_math.ImageMath.setup`
  gives the reason and `ij.IJ.register`'s own docstring is the ruling.
* `:102`, `if (IJ.debugMode) IJ.log("FindMargins")`. `IJ.debugMode` is a public static this port
  has no counterpart for at all, set by `Edit ▸ Options ▸ Misc...`' *Debug mode* checkbox — so
  the guard is false in every PyFiji session and the log line is unreachable rather than
  omitted. Named because a reader finding neither the field nor the line could not tell which.

AND ONE THING THAT LOOKS LIKE AN OMISSION AND IS A TRANSCRIPTION
================================================================

`:38`'s `counts` is an **instance** field that `count` *clears* per call rather than allocating
one per call, and this file keeps both halves of that. `:71` sizes it from `maxBoxSize` and
`:159-160` clears only `1..size*size`, so a smaller box size after a larger one runs over an
array whose tail still holds the larger run's values — and `boxSum` sums only `1..maxCount`, so
it cannot see them. Reproduced as ij1 wrote it rather than replaced by a fresh array per call,
which would agree with every cell of the reference and would quietly fix a defect this project's
ADR 0005 says to keep.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import curve_fitter, image_processor, image_statistics, plugin_filter
from pyfiji.ij1.shortfall import NotTranscribed

#: `:33` — `static String sizes = "2,3,4,6,8,12,16,32,64"`, the nine box widths the class
#: javadoc describes as *"boxes that are 2 to 64 pixels wide"*.
#:
#: **Static, so the second click of a session gets whatever the first one typed** (`:68`
#: assigns it back after a successful parse) — and unlike `unsharp_mask.SIGMA_S` there is no
#: `Macro.getOptions()` guard anywhere near the assignment, so a macro moves it too.
SIZES_S = "2,3,4,6,8,12,16,32,64"

#: `:34` — `static boolean blackBackground`, at its field initialiser of `false`. Assigned
#: unconditionally at `:60` from the checkbox, so it is the same kind of remembered default.
#:
#: **It is not `Prefs.blackBackground`**, which is the tree-wide preference `ij1/prefs.py`
#: holds and which `Process ▸ Binary` reads. This class declares its own field of the same
#: name and nothing copies one into the other, so the row's idea of which phase is the object
#: is independent of the one every other binary command uses.
BLACK_BACKGROUND_S = False

#: `:45` — `DOES_8G+NO_CHANGES`, and **no `IJ.setupDialog`**: a stack in front of this row
#: raises no *Process all N images?* question at all, where `salt_and_pepper.setup` reaches one.
#: `DOES_STACKS` is absent too, so the runner filters the current slice and only that.
#:
#: `NO_CHANGES` is what makes `run` returning nothing legal — `plugin_filter_runner._call`'s
#: contract — and it is right: this row measures and writes a table, and the only pixel-side
#: effect it has is `:72`'s `deleteRoi`, which is on the `ImagePlus` and not on the plane.
SETUP_FLAGS = plugin_filter.DOES_8G + plugin_filter.NO_CHANGES

#: `:50` — the dialog's title, which is **not the row's label**: the menu says
#: `Fractal Box Count...` and the window says `Fractal Box Counter`. Both spellings are in the
#: file and only one is in `IJ_Props.txt`.
DIALOG_TITLE = "Fractal Box Counter"

#: `:51-52` — the two widgets, with the column count `addStringField` is given.
BOX_SIZES_LABEL = "Box Sizes:"
BOX_SIZES_COLUMNS = 20
BLACK_BACKGROUND_LABEL = "Black Background"

#: `:91` — `new StringTokenizer(s, ", \t")`, the three delimiter characters. A
#: `StringTokenizer` skips runs of them and yields no empty token, which is why `"2,,3"` is two
#: sizes and not a parse failure, and why `s2ints` can only fail on a token that is not a number.
DELIMITERS = ", \t"

#: `:74` — the message, verbatim. **Shared, character for character, with
#: `ij/plugin/filter/EDM.java:200`**, which `ij1/edm.py` already raises; the two rows differ in
#: what they do before it, and `tests/test_edm.py:301-337` is the assertion that keeps the
#: string one string.
NOT_BINARY_MESSAGE = "8-bit binary image (0 and 255) required."

#: `:113` — and the typo is ij1's. `backround` for `background`, in a message a user sees.
#: Transcribed rather than corrected (ADR 0005), and named here so that nobody fixes it.
NO_FOREGROUND_MESSAGE = "No non-backround pixels found."

#: `:216-220` — the whole of what this row waits on, as one sentence.
#:
#: **Not a `MENU_GAPS` value**: the row is registered and runs, and this string is raised from
#: inside `plot` rather than from the registry. `command_survey.MECHANISM_NAMES` is the
#: vocabulary for a row that refuses at the door and this one does not — see the module
#: docstring's second section, and `ij1/z_projector.py` for the same shape three arms wide.
PLOT_ABSENT = (
    "ij.gui.Plot.addLabel, which FractalBoxCounter.plot:219 puts the 'D=' caption on at "
    "fractional frame coordinates, and the CIRCLE markers :218 overlays the fitted line "
    "with. ~~4,440 lines of Java whose only members in this tree are the two frame minima "
    "ij1/profiler.py:103-116 hosts~~: #570 built the class and a default line plot, so "
    ":216's constructor and :217's setLimits both run and the refusal is two statements "
    "lower than it was. plot_curve above has already computed every number those four "
    "statements would draw, so what is missing is still the drawing and not the arithmetic")

#: `:198` — `"D="+IJ.d2s(D,4)`, the label's prefix and its decimal places.
LABEL_PREFIX = "D="
LABEL_DECIMALS = 4

#: `:199-200` — `new float[100]`, the number of points ij1 draws the fitted line with. The
#: increment at `:205` is `(xmax-xmin)/99.0`, so the hundredth point is *not* `xmax`: it is
#: `xmin + 99*inc` accumulated by repeated addition at `:209`, which is a different number.
PLOT_POINTS = 100


def _number_format_message(token: str) -> str:
    """`"" + e` for the `NumberFormatException` `:96` logs, as Java 8 spells it.

        java.lang.NumberFormatException: For input string: "abc"

    `Integer.parseInt` builds this in `NumberFormatException.forInputString` and the **quotes
    are part of the message**. A JDK newer than 8 appends `" under radix 10"`; this project
    measures against `zulu8.60.0.21` (`docs/agents/measuring.md` §3), the reference's `s2ints`
    group records the exact bytes, and `tests/test_fractal_box_counter.py` compares this
    function against them rather than against this docstring.

    Spelled out rather than taken from Python's own `ValueError`, whose message is
    `invalid literal for int() with base 10: 'abc'` — a different string in a window whose
    contents `docs/wayfinder/command-effects.tsv` grades.
    """
    return f'java.lang.NumberFormatException: For input string: "{token}"'


def fit_line(box_sizes, box_count_sums):
    """`plot`'s first seven statements, FractalBoxCounter.java:190-198 — the fit and its label.

        int n = boxSizes.length;
        float[] sizes = new float[boxSizes.length];
        for (int i=0; i<n; i++) sizes[i] = (float)Math.log(boxSizes[i]);
        CurveFitter cf = new CurveFitter(Tools.toDouble(sizes), Tools.toDouble(boxCountSums));
        cf.doFit(CurveFitter.STRAIGHT_LINE);
        double[] p = cf.getParams();
        double D = -p[1];
        String label = "D="+IJ.d2s(D,4);

    **A function of its own where ij1 has the top of a method**, and it is
    `profiler.plot_defaults_dialog`'s seam for that function's reason: the arithmetic is the
    part a reference can grade and it sits above a statement that raises, so splitting it is
    what makes the claim testable. Returns `(x_log, params, d, label)` — `x_log` because
    `:218` draws those same values as points and would otherwise recompute them.

    **The logs are `float`, and that is two roundings rather than one.** `sizes` is a `float[]`
    (`:191`) and `boxCountSums` is a `float[]` filled at `:233` with `(float)Math.log(boxSum)`,
    and `Tools.toDouble` then widens both back (`Tools.java:110-116`). So every number the
    fitter sees is a `double` holding a `float`'s worth of a logarithm, and a transcription
    that fitted `float64` logs would answer a slightly different slope on every specimen. The
    `fit` group of the reference is the evidence, and the difference is in the seventh digit —
    which is inside `IJ.d2s(D,4)`'s window on some specimens and outside it on others.

    **`CurveFitter`'s `numPoints` is the length after NaN pairs are dropped**, and no caller
    here can produce one: `log` of a positive `int` is finite and `boxSum` is at least 1 for a
    roi `find_margins` returned. `curve_fitter.CurveFitter.__init__` has the account of what
    would be dropped if one arrived.
    """
    from pyfiji.ij1.ij import d2s

    # `:190-193`. `n` is `:190`'s loop bound and is the array's own length here; `np.log` in
    # float64 and then a **single** narrowing is what `(float)Math.log(x)` is — Java evaluates
    # the `double` logarithm and casts once, where a `float32` `np.log` would round twice.
    x_log = np.log(np.asarray(box_sizes, dtype=np.float64)).astype(np.float32)   # :191-193
    cf = curve_fitter.CurveFitter(np.asarray(x_log, dtype=np.float64),
                                  np.asarray(box_count_sums, dtype=np.float64))  # :194
    cf.do_fit(curve_fitter.STRAIGHT_LINE)                         # :195
    p = cf.get_params()                                           # :196
    d = -p[1]                                                     # :197
    label = LABEL_PREFIX + d2s(d, LABEL_DECIMALS)                 # :198
    return x_log, p, float(d), label


def plot_curve(x_log, params, box_count_sums, fit_type=curve_fitter.STRAIGHT_LINE):
    """`plot`'s next seventeen statements, FractalBoxCounter.java:199-215 — the drawn line.

        float[] px = new float[100];  float[] py = new float[100];
        double[] a = Tools.getMinMax(sizes);
        double xmin=a[0], xmax=a[1];
        a = Tools.getMinMax(boxCountSums);
        double ymin=a[0], ymax=a[1];
        double inc = (xmax-xmin)/99.0;
        double tmp = xmin;
        for (int i=0; i<100; i++) { px[i]=(float)tmp; tmp += inc; }
        for (int i=0; i<100; i++) py[i] = (float)cf.f(p, px[i]);
        a = Tools.getMinMax(py);
        ymin = Math.min(ymin, a[0]);  ymax = Math.max(ymax, a[1]);

    Returns `(px, py, xmin, xmax, ymin, ymax)` — every number `:217`'s `setLimits` and `:216`'s
    constructor would have been given, which is the whole point of the split: the refusal below
    is the *drawing* and this is the arithmetic, and the arithmetic is graded.

    **`tmp += inc` is an accumulation and not a multiplication** (`:208-209`), so `px[99]` is
    `xmin` plus ninety-nine additions of `(xmax-xmin)/99.0` in `double`, narrowed to `float` on
    the way into the array. It is not `xmax`, and it is not `xmin + 99*inc` either. A
    transcription that wrote `np.linspace(xmin, xmax, 100)` agrees to about seven digits and
    disagrees in the last bits of most points — the reference records the digest of all 100.

    **`px` is narrowed to `float` and then widened again by `cf.f`**, whose parameter is a
    `double` (`:212`). So the fitted line is evaluated at the `float` grid and not at the
    `double` one, and `py` is narrowed once more on the way back.

    **The y-range is taken twice and combined with `Math.min`/`Math.max`** (`:213-215`): first
    over the measured counts and then over the fitted line, so the frame always contains both.
    `Tools.getMinMax`'s own NaN rule — skip leading NaNs, then `if (v<min) ... else if (v>max)`
    — is reproduced in `_min_max` below rather than replaced by `numpy.nanmin`, because the
    two disagree for an array that is **all** NaN: ij1 answers `NaN, NaN` and `numpy` warns and
    answers `NaN` too, but by a different route and with a `RuntimeWarning` a test would have
    to silence.
    """
    x_min, x_max = _min_max(x_log)                                # :201-202
    y_min, y_max = _min_max(np.asarray(box_count_sums, dtype=np.float32))   # :203-204
    inc = (x_max - x_min) / 99.0                                  # :205
    tmp = x_min                                                   # :206
    px = np.empty(PLOT_POINTS, dtype=np.float32)
    for i in range(PLOT_POINTS):                                  # :207-210
        px[i] = np.float32(tmp)                                   # :208
        tmp += inc                                                # :209
    # `:211-212`. `cf.f(p, px[i])` widens each `float` to a `double`, evaluates, and the
    # assignment narrows the answer back — one `astype` either side of a float64 evaluation.
    py = curve_fitter.f(fit_type, params,
                        np.asarray(px, dtype=np.float64)).astype(np.float32)   # :212
    a_min, a_max = _min_max(py)                                   # :213
    y_min = min(y_min, a_min)                                     # :214
    y_max = max(y_max, a_max)                                     # :215
    return px, py, x_min, x_max, y_min, y_max


def _min_max(a) -> tuple[float, float]:
    """`Tools.getMinMax(float[])`, Tools.java:85-107 — skip leading NaNs, then one pass.

        float min = Float.NaN, max = Float.NaN;
        int i=0;
        for (; i<a.length; i++) if (!Float.isNaN(a[i])) break;
        if (i<a.length) { min = a[i]; max = a[i]; }
        for (; i<a.length; i++) {
            float value = a[i];
            if (value<min) min = value; else if (value>max) max = value;
        }

    **The `else if` is correct and looks wrong**, which is why it is written out: a value cannot
    be both below the running minimum and above the running maximum while `min <= max`, and the
    two start equal at the first non-NaN element. A NaN *after* that element fails both
    comparisons and is skipped, so the answer is over the non-NaN values — the same result
    `numpy.nanmin` gives, by a rule that also handles the all-NaN array without a warning.

    The floats are widened to `double` on the way into `minAndMax` (`:104-105`), which is exact.
    `ij1/background_subtracter.py:989` names this same method as the one statement in *that*
    class with no effect at all; here both of its outputs are read.
    """
    values = np.asarray(a, dtype=np.float32).ravel()
    minimum = maximum = np.float32("nan")
    i = 0
    while i < values.size and np.isnan(values[i]):                # :88-91
        i += 1
    if i < values.size:                                           # :92-95
        minimum = maximum = values[i]
    while i < values.size:                                        # :96-102
        value = values[i]
        if value < minimum:                                       # :98-99
            minimum = value
        elif value > maximum:                                     # :100-101
            maximum = value
        i += 1
    return float(minimum), float(maximum)                         # :104-105


class FractalBoxCounter:
    """`FractalBoxCounter implements PlugInFilter`, with **seven fields and two of them static**.

    `boxSizes`, `boxCountSums`, `maxBoxSize`, `counts`, `roi` and `foreground` are per-instance
    and `PlugInFilterRunner` builds one instance per click, so none of them survives a click —
    which is what makes `sizes` and `blackBackground` being `static` (`:33-34`) the only memory
    the row has. `imp` is the seventh and `setup` is what fills it.

    **`maxBoxSize` accumulates and is never reset** (`:69-70` is `Math.max` against the current
    value, not an assignment), so a second `run` on one instance would keep the larger of the two
    lists' maxima and reallocate `counts` from it. **No click can make that happen and nothing
    measures it**: `PlugInFilterRunner` builds one instance per click, and both the reference and
    `fractal_box_counter_survey._primed` prime a fresh instance per row. Transcribed as ij1 wrote
    it and named here as unmeasured, rather than tidied into an assignment that would agree with
    every cell there is.
    """

    def __init__(self):
        self.imp = None                                           # :41
        self.box_sizes = None                                     # :35
        self.box_count_sums = None                                # :36
        #: `:37` — an `int` at its default of 0, which is what makes a list of negative sizes
        #: allocate `counts` of length 1. The module docstring's first failure mode.
        self.max_box_size = 0
        self.counts = None                                        # :38
        self.roi = None                                           # :39
        self.foreground = 0                                       # :40

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, FractalBoxCounter.java:43-46 — two statements.

            this.imp = imp;
            return DOES_8G+NO_CHANGES;

        `arg` is unread, and the flag word is a literal sum with no branch — measured over nine
        arguments and three image states by the reference's `flags` group rather than read off
        `:45`, which is the same shape `unsharp_mask.setup` uses and for the same reason.

        **The `imp` stored here is not an ADR 0007 seam**, unlike `unsharp_mask.setup`'s: ij1
        has this field and this assignment, because `find_margins` reads `imp.getWidth()` and
        `do_box_counts` reads `imp.getShortTitle()`. A `run` reached without a `setup` fails in
        `find_margins`.
        """
        self.imp = imp                                            # :44
        return SETUP_FLAGS                                        # :45

    def run(self, plane, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, FractalBoxCounter.java:48-86 — the dialog, the guards, the row.

        Nine statements of dialog, four of parsing, two of allocation, and then three guards in
        an order that matters: `:72`'s `imp.deleteRoi()` is **above** `:73`'s `isBinary` test, so
        a click on a non-binary image clears the selection and then refuses.
        `docs/wayfinder/command-effects.tsv:367`'s `img.roi=0:32,32,16,16>none` on specimen A is
        that statement and nothing else, and `tests/test_edm.py` had already written down that
        this row differs from `ij.plugin.filter.EDM`'s identical message in exactly this way.

        **`roi`, `mask` and `snapshot` are `plugin_filter_runner`'s keywords and all three are
        unread.** The runner's rectangle is irrelevant because every `setRoi` below is computed
        from the *image's* dimensions; there is no mask because `SUPPORTS_MASKING` is not in the
        flag word; and there is no snapshot because `NO_CHANGES` is. Accepted rather than
        omitted for `gaussian_blur.run`'s reason — a filter that refused the keyword could not
        be clicked.

        **It returns `None`**, which `NO_CHANGES` makes legal (`plugin_filter_runner._call`).

        `:62`'s `s.equals("")` and `:65`'s two-part null-or-empty test are three separate quiet
        returns, and the module docstring's third failure mode is the middle one: a click that
        typed `"abc"` writes one line to the Log and reports success.
        """
        from pyfiji.ij1 import generic_dialog
        from pyfiji.ij1.ij import IJ

        global SIZES_S, BLACK_BACKGROUND_S

        gd = generic_dialog.GenericDialog(DIALOG_TITLE)           # :50
        gd.add_string_field(BOX_SIZES_LABEL, SIZES_S, BOX_SIZES_COLUMNS)    # :51
        gd.add_checkbox(BLACK_BACKGROUND_LABEL, BLACK_BACKGROUND_S)         # :52
        gd.show_dialog()                                          # :54
        if gd.was_canceled:                                       # :55
            return None                                           # :56
        s = gd.get_next_string()                                  # :58
        BLACK_BACKGROUND_S = gd.get_next_boolean()                # :60
        if s == "":                                               # :62
            return None                                           # :63
        self.box_sizes = self.s2ints(s)                           # :64
        if self.box_sizes is None or len(self.box_sizes) < 1:     # :65
            return None                                           # :66
        self.box_count_sums = np.zeros(len(self.box_sizes), dtype=np.float32)   # :67
        SIZES_S = s                                               # :68
        for size in self.box_sizes:                               # :69
            self.max_box_size = max(self.max_box_size, size)      # :70
        self.counts = np.zeros(self.max_box_size * self.max_box_size + 1,
                               dtype=np.int32)                    # :71
        self.imp.delete_roi()                                     # :72
        if not image_processor.is_binary(plane):                  # :73
            IJ.error(NOT_BINARY_MESSAGE)                          # :74
            return None                                           # :75
        if BLACK_BACKGROUND_S:                                    # :77
            self.foreground = 255                                 # :78
        else:
            self.foreground = 0                                   # :80
        if self.imp.is_inverted_lut():                            # :81
            self.foreground = 255 - self.foreground               # :82
        self.do_box_counts(plane)                                 # :83
        # `:84`, `IJ.register(FractalBoxCounter.class)` — named in the module docstring.
        return None                                               # :85

    def s2ints(self, s: str):
        """`s2ints(String)`, FractalBoxCounter.java:90-99 — the box-size field, parsed.

            StringTokenizer st = new StringTokenizer(s, ", \\t");
            int nInts = st.countTokens();
            int[] ints = new int[nInts];
            for (int i=0; i<nInts; i++) {
                try {ints[i] = Integer.parseInt(st.nextToken());}
                catch (NumberFormatException e) {IJ.log(""+e); return null;}
            }
            return ints;

        **`public`, and it is the only public method of the class besides `setup` and `run`** —
        which makes it the door the reference's `s2ints` group grades directly, the way
        `salt_and_pepper.rand` is graded.

        Three properties of `StringTokenizer` that `str.split(",")` does not have, and each
        changes an answer:

          * **runs of delimiters yield no empty token**, so `"2,,3"` is two sizes and
            `", 2 ,"` is one, where `"2,,3".split(",")` is three fields and the middle one
            fails to parse;
          * **the three delimiters are interchangeable**, so `"2 3\\t4"` is the same list as
            `"2,3,4"`;
          * `countTokens()` is computed **before** any token is taken, which is why `ints` is
            allocated at full length and a failure halfway through discards a partly-filled
            array rather than returning a short one.

        `Integer.parseInt` accepts a leading `+` or `-` and nothing else — no whitespace (the
        tokenizer has already removed it), no underscores, no radix prefix — and overflows the
        `int` range with a `NumberFormatException` rather than saturating, so `"99999999999"`
        logs and returns `None`. `_java_parse_int` below is that rule.

        **The `return null` is a return and not a raise**, so `run` treats an unparsable field
        as an empty one: `:65`'s `boxSizes==null` and `boxSizes.length<1` are the same quiet
        exit.
        """
        from pyfiji.ij1.ij import IJ

        tokens = _tokenize(s)                                     # :91-92
        ints = [0] * len(tokens)                                  # :93
        for i, token in enumerate(tokens):                        # :94
            try:
                ints[i] = _java_parse_int(token)                  # :95
            except ValueError:                                    # :96
                IJ.log(_number_format_message(token))
                return None
        return ints                                               # :98

    def find_margins(self, plane) -> bool:
        """`FindMargins(ImageProcessor)`, FractalBoxCounter.java:101-146 — the bounding box.

        Four scans, each a `setRoi` of a one-pixel-wide strip and a `getHistogram` read, looking
        for the first strip whose `histogram[foreground]` is non-zero. The result is
        `new Rectangle(left, top, right-left, bottom-top)` (`:144`), which is the tightest
        rectangle containing a foreground pixel — **and it is what every box in `count` is
        tiled over**, so the dimension the row reports is measured on the object's own bounds
        rather than on the image's.

        The four strips are not symmetrical, and the asymmetry is the finding:

            left:   ip.setRoi(left, 0, 1, height)                 # :116, full-height column
            top:    ip.setRoi(left, top, width-left, 1)           # :124, row from `left` right
            right:  ip.setRoi(right-1, top, 1, height-top)        # :132, column from `top` down
            bottom: ip.setRoi(left, bottom-1, right-left, 1)      # :140, row inside `left..right`

        Each scan narrows the region the next one searches, so the three unguarded loops cannot
        run off the image — the module docstring has that argument, and the `margins` group of
        `docs/wayfinder/fractal-box-count-reference.tsv` is where it is measured instead of
        reasoned.

        **Only `left` is bounded** (`:112-115`), and it answers `No non-backround pixels found.`
        and `False`. `run` does not look at the return value — `do_box_counts:225-226` does, and
        returns without touching the `ResultsTable`.

        `:103`'s `int[] histogram = new int[256]` is dead: every branch assigns over it before
        reading. Not transcribed as an allocation, because a `numpy` array assigned in the next
        statement is the same dead store with a different cost, and there is no observable.

        **`IJ.error` here aborts a running macro** exactly as `:74`'s does — it is the
        one-argument overload, so `IJ.java:823-829` calls `Macro.abort()` on the way out
        (`ij.IJ.error`'s docstring has the whole of that rule).
        """
        from pyfiji.ij1.ij import IJ

        # `:102` — `if (IJ.debugMode) IJ.log("FindMargins")`. Named in the module docstring.
        width = self.imp.width                                    # :104
        height = self.imp.height                                  # :105

        left = -1                                                 # :109
        while True:                                               # :110-118
            left += 1                                             # :111
            if left >= width:                                     # :112
                IJ.error(NO_FOREGROUND_MESSAGE)                   # :113
                return False                                      # :114
            histogram = self._histogram(plane, (left, 0, 1, height))    # :116-117
            if histogram[self.foreground] != 0:                   # :118
                break

        top = -1                                                  # :121
        while True:                                               # :122-126
            top += 1                                              # :123
            histogram = self._histogram(plane, (left, top, width - left, 1))   # :124-125
            if histogram[self.foreground] != 0:                   # :126
                break

        right = width + 1                                         # :129
        while True:                                               # :130-134
            right -= 1                                            # :131
            histogram = self._histogram(plane, (right - 1, top, 1, height - top))   # :132-133
            if histogram[self.foreground] != 0:                   # :134
                break

        bottom = height + 1                                       # :137
        while True:                                               # :138-142
            bottom -= 1                                           # :139
            histogram = self._histogram(
                plane, (left, bottom - 1, right - left, 1))       # :140-141
            if histogram[self.foreground] != 0:                   # :142
                break

        self.roi = (left, top, right - left, bottom - top)        # :144
        return True                                               # :145

    @staticmethod
    def _histogram(plane, rect):
        """`ip.setRoi(x,y,w,h); histogram = ip.getHistogram();` — the pair, every time.

        ij1 keeps the rectangle on the processor and this port passes it (ADR 0007), so the two
        statements become one call. `image_processor.set_roi` first, because its clipping is
        what the two doors above rely on: `right-1` starts at `width` and `bottom-1` at
        `height`, both one past the last pixel, and the first turn of each of those loops reads
        a strip ij1 has already intersected down to nothing.
        """
        return image_statistics.get_histogram(plane, image_processor.set_roi(plane, rect))

    def count(self, size: int, plane) -> int:
        """`count(int, ImageProcessor)`, FractalBoxCounter.java:148-187 — boxes of one size.

            int x = roi.x;  int y = roi.y;
            int w = (size<=roi.width)?size:roi.width;
            int h = (size<=roi.height)?size:roi.height;
            int right = roi.x+roi.width;  int bottom = roi.y+roi.height;
            int maxCount = size*size;
            for (int i=1; i<=maxCount; i++) counts[i] = 0;
            boolean done = false;
            do {
                ip.setRoi(x, y, w, h);
                histogram = ip.getHistogram();
                counts[histogram[foreground]]++;
                x+=size;
                if (x+size>=right) {
                    w = right-x;
                    if (x>=right) {
                        w = size;  x = roi.x;  y += size;
                        if (y+size>=bottom) h = bottom-y;
                        done = y>=bottom;
                    }
                }
            } while (!done);
            int boxSum = 0;
            for (int i=1; i<=maxCount; i++) { nBoxes = counts[i]; if (nBoxes!=0) boxSum += nBoxes; }
            return boxSum;

        **The answer is the number of boxes that caught at least one foreground pixel**, and
        `counts` is a histogram *of a histogram*: `counts[k]` is how many boxes held exactly `k`
        foreground pixels, and the sum from 1 upward discards `counts[0]`. The `if (nBoxes!=0)`
        at `:183` is a no-op — adding zero — and is transcribed because removing it is the kind
        of tidying that makes a later reader wonder what it guarded.

        **`w` and `h` are the partial box at the right and bottom edges**, and the bookkeeping
        is done *after* the box is measured rather than before, which is why the two edges
        behave differently:

          * `w = right-x` narrows the last column of a row, and can go **negative** for one
            turn when `x` has just passed `right` — it is overwritten by `w = size` in the same
            `if` before any `setRoi` sees it;
          * `h = bottom-y` narrows the last row, and is set only when the *next* row would
            overhang, so it survives to the end of the walk;
          * `w = size` on the row wrap restores the full width even when `size > roi.width`, so
            a box wider than the object relies on `setRoi`'s clipping rather than on this
            arithmetic. `image_processor.set_roi` reproduces that clip.

        **Two ways this method ends badly and one of them is not an exception** — see the module
        docstring: a negative `size` indexes `counts` out of range at `:160`, and a `size` of
        zero never advances `x` and loops for ever. Both are reachable from the dialog's text
        field, and the reference measures the first and refuses to measure the second.
        """
        x, y = self.roi[0], self.roi[1]                           # :151-152
        w = size if size <= self.roi[2] else self.roi[2]          # :153
        h = size if size <= self.roi[3] else self.roi[3]          # :154
        right = self.roi[0] + self.roi[2]                         # :155
        bottom = self.roi[1] + self.roi[3]                        # :156
        max_count = size * size                                   # :157

        for i in range(1, max_count + 1):                         # :159-160
            # `counts[i] = 0` — an `IndexError` here for a negative `size`, where ij1 raises
            # `ArrayIndexOutOfBoundsException`, because `max_box_size` stayed at `:37`'s zero.
            if i >= self.counts.size:
                raise IndexError(
                    f"FractalBoxCounter.count:160 clears counts[{i}] of an array "
                    f"ij1 sized {self.counts.size} from maxBoxSize={self.max_box_size} "
                    f"(:71) — ArrayIndexOutOfBoundsException in ij1")
            self.counts[i] = 0
        done = False                                              # :161
        while True:                                               # :162-178
            histogram = self._histogram(plane, (x, y, w, h))      # :163-164
            self.counts[histogram[self.foreground]] += 1          # :165
            x += size                                             # :166
            if x + size >= right:                                 # :167
                w = right - x                                     # :168
                if x >= right:                                    # :169
                    w = size                                      # :170
                    x = self.roi[0]                               # :171
                    y += size                                     # :172
                    if y + size >= bottom:                        # :173
                        h = bottom - y                            # :174
                    done = y >= bottom                            # :175
            if done:                                              # :178
                break
        box_sum = 0                                               # :179
        for i in range(1, max_count + 1):                         # :181-185
            n_boxes = int(self.counts[i])                         # :182
            if n_boxes != 0:                                      # :183
                box_sum += n_boxes                                # :184
        return box_sum                                            # :186

    def plot(self) -> float:
        """`plot()`, FractalBoxCounter.java:189-222 — and it stops at `:216`.

        `fit_line` and `plot_curve` above are `:190-198` and `:199-215`, split out so that the
        arithmetic below a refusal can be graded. What is left in this method is the four
        statements below, of which the first two run as of
        [#570](https://github.com/aseeber/PyFiji/issues/570) and the last three need
        `ij.gui.Plot.addLabel` and the marker shapes `drawShape` draws:

            Plot plot = new Plot("Plot", "log (box size)", "log (count)", px, py);   # :216
            plot.setLimits(xmin,xmax,ymin,ymax);                                     # :217
            plot.addPoints(sizes, boxCountSums, PlotWindow.CIRCLE);                  # :218
            plot.addLabel(0.8, 0.2, label);                                          # :219
            plot.show();                                                             # :220
            return D;                                                                # :221

        **The return is below the window**, which is why `do_box_counts` cannot go on: `:235`
        calls this method and `:236` writes its answer into the table. So a click on a binary
        image leaves a `ResultsTable` holding the `C<size>` columns and no `D`, and never shows
        it — ij1's own statement order, stopped one statement early.

        `PlotWindow.CIRCLE` at `:218` is the shape constant; `ij1/plot_window.py` holds that
        class's ten static preferences and none of its drawing, which is the same boundary.
        """
        _x_log, _params, _d, _label = fit_line(self.box_sizes, self.box_count_sums)
        _px, _py, _xmin, _xmax, _ymin, _ymax = plot_curve(
            _x_log, _params, self.box_count_sums)
        raise NotTranscribed(f"PyFiji has no {PLOT_ABSENT} yet")

    def do_box_counts(self, plane) -> None:
        """`doBoxCounts(ImageProcessor)`, FractalBoxCounter.java:224-239 — the row's own table.

            if (!FindMargins(ip)) return;
            ResultsTable rt=ResultsTable.getResultsTable();
            rt.incrementCounter();
            rt.setLabel(imp.getShortTitle(), rt.size()-1);
            for (int i=0; i<boxSizes.length; i++) {
                int boxSum = count(boxSizes[i], ip);
                rt.addValue("C"+boxSizes[i], boxSum);
                boxCountSums[i] = (float)Math.log(boxSum);
            }
            double D = plot();
            rt.addValue("D", D);
            rt.show("Results");
            imp.deleteRoi();

        **The table is the system one** and the row is appended, so this method's whole
        observable outlives the click: a second `Fractal Box Count...` adds a second row, and
        `Analyze ▸ Clear Results` is what empties it. `rt.setLabel(..., rt.size()-1)` labels the
        row `incrementCounter` has just made, which is why the index is computed rather than
        remembered.

        **`(float)Math.log(boxSum)` is the narrowing `fit_line` inherits** — see that function
        on why fitting `float64` logs answers a different slope.

        **`:237`'s `rt.show("Results")` is not this row's absence.** `results_table.show`
        transcribes the model half of that method and declines the `TextPanel` append; it is
        below `plot()` here, so no click reaches it either way, and it is named rather than
        refused because the class it needs is one PyFiji has.

        `:238`'s second `imp.deleteRoi()` is below the refusal too, and it is the *second* one
        — `run:72` has already cleared the selection before the binary test, so this one has
        nothing to clear on any path that reaches it.
        """
        from pyfiji.ij1 import analyzer

        if not self.find_margins(plane):                          # :225-226
            return
        rt = analyzer.get_results_table()                         # :227
        rt.increment_counter()                                    # :228
        rt.set_label(self.imp.short_title(), rt.size() - 1)        # :229
        for i, size in enumerate(self.box_sizes):                 # :230
            box_sum = self.count(size, plane)                     # :231
            rt.add_value("C" + str(size), box_sum)                # :232
            self.box_count_sums[i] = np.float32(np.log(float(box_sum)))    # :233
        d = self.plot()                                           # :235
        rt.add_value("D", d)                                      # :236
        rt.show("Results")                                        # :237
        self.imp.delete_roi()                                     # :238


def _tokenize(s: str) -> list[str]:
    """`new StringTokenizer(s, ", \\t")` walked to exhaustion — `s2ints`' `:91-92` and `:95`.

    A `StringTokenizer` treats every delimiter character as a separator, collapses runs of them
    and never yields an empty token, which `str.split` does none of: `"2,,3".split(",")` is
    three fields and the middle one fails to parse. Splitting on the character class and
    dropping the empties is the same rule in one expression, and the class is built from
    `DELIMITERS` rather than spelled again, so the tokenizer and the constant cannot disagree.

    `countTokens()` is this list's length and is taken before any token is consumed — `s2ints`
    explains why that matters.
    """
    import re

    return [t for t in re.split(f"[{re.escape(DELIMITERS)}]", s) if t]


def _java_parse_int(token: str) -> int:
    """`Integer.parseInt(String)` — stricter than Python's `int` twice, and **not** stricter once.

    Java's loop is: an optional leading `+` or `-`, then at least one character for which
    `Character.digit(c, 10)` is non-negative, accumulated with an overflow check against
    `Integer.MIN_VALUE`. The two differences from Python that reject a token Python accepts:

      * **underscores.** `int("1_0")` is 10 in Python and a `NumberFormatException` in Java, so
        a box size typed `1_0` is a list of sizes in a naive transcription and one line in the
        Log in ij1.
      * **the 32-bit range.** `int` has none, so `"99999999999"` is a `count` call that would
        allocate a 10^22-element `counts` array where ij1 logs and returns null.

    And the one that goes the other way, which this function got **wrong until the reference
    was read**: `Character.digit` accepts every Unicode decimal digit, not only ASCII. So
    `Integer.parseInt("\\u0667")` — Arabic-Indic seven — is **7** in Java, and it is 7 in Python
    too, for the same reason. An ASCII-only test written from the obvious reading of *"digits"*
    refused a token ij1 accepts, and `docs/wayfinder/fractal-box-count-reference.tsv`'s
    `s2ints` group is what said so. `unicodedata.decimal` is `Character.digit(c, 10)`'s rule
    spelled once; `str.isdigit` is **not** it (it also admits superscripts, which Java does not).

    Whitespace cannot reach here — `_tokenize` removed it — and is therefore not tested for.

    Raises `ValueError`, which is what `s2ints` catches, because that is the exception Python's
    own `int` raises for the same inputs and the caller's `except` should not have to know which
    of the two rules rejected the token.
    """
    import unicodedata

    if not token:
        raise ValueError(token)
    body = token[1:] if token[0] in "+-" else token
    if not body or any(unicodedata.decimal(c, -1) < 0 for c in body):
        raise ValueError(token)
    value = int(token)
    if not (-2 ** 31 <= value <= 2 ** 31 - 1):
        raise ValueError(token)
    return value


#: `Analyze ▸ Tools ▸ Fractal Box Count...`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:359` is
#: `tools02="Fractal Box Count...",ij.plugin.filter.FractalBoxCounter`, so the label reaches the
#: menu through the props table `menus.py` already reads and this file adds no item to it.
#:
#: **No `BUILT_LABELS`**, and it is one label so there is nothing to disambiguate —
#: `salt_and_pepper.MENU_ROWS` states the rule and `tests/test_command_registry.py`'s
#: `_multi_label_modules` is what enforces it.
#:
#: **And no `MENU_GAPS`**, which is the decision this file is about: the row runs, both of its
#: measured cells are reproduced, and the arm that needs `ij.gui.Plot.addLabel` raises from
#: inside `plot` with the citation `PLOT_ABSENT` carries. A `MENU_GAPS` entry would refuse the
#: click at the door and make `command-effects.tsv:367`'s two cells unreachable.
MENU_ROWS = {
    "Fractal Box Count...": "",                        # IJ_Props.txt:359 tools02
}
MENU_COMMAND = FractalBoxCounter
