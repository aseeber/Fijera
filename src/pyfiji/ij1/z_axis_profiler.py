"""TRANSCRIPTION — ij/plugin/ZAxisProfiler.java, the whole class, ~~and the row it cannot
finish~~ **and the row runs**.

271 lines, one menu row, and ~~**the mechanism it waits on is not the plot.**~~ — it was the
plot again, and the detour is the finding.
[#409](https://github.com/aseeber/PyFiji/issues/409) went looking for `ij.gui.Plot` — 4,440
lines this tree had no module for, and the class `tests/test_zproject.py` had picked this row
as its specimen *because* of — and found a nearer absence three methods above it:

    :105   new Plot(title, xAxisLabel, "Mean", x, y)      ~~ij.gui.Plot~~       #570
    :108   plot.setStyle(0, "black, gray, 1, connected")  ~~ij.gui.Plot~~       #587
    :252   analyzer.saveResults(stats, roi)               ~~ResultsTable.setDefaultHeadings~~
    :265   new ProfilePlot(imp)                           ij.gui.Line.getPixels (line rois only)

`:252` ran on **slice 1**, so the plot at `:105` was not a statement a click could reach.
`saveResults`' first line is `if (rt.getColumnHeading(ResultsTable.LAST_HEADING)==null)
reset()` (`Analyzer.java:545-546`), `reset` is `rt.setDefaultHeadings()` (`:302-309`), and
`ResultsTable.setDefaultHeadings` was the sparse heading write `analyzer.NOT_TRANSCRIBED`
named from [#327](https://github.com/aseeber/PyFiji/issues/327) until
[#508](https://github.com/aseeber/PyFiji/issues/508) built it.

**#508 BUILT IT AND THE ROW MOVED ONE STATEMENT.** Both loops run to the end: every
slice's statistics are computed, `saveResults` writes them into the local table, and
`values[i-1]` gets the mean the row exists for. What the click then met was `:105` — the plot
#409 set out to find. So the four-ticket detour was correct about the *order* of the two
absences and the queue was back where it started, which is the honest shape of a row whose
nearer gate was one statement and whose far one is a class.

**AND THE FAR ONE WAS PAID IN THREE PIECES OF WILDLY DIFFERENT SIZE.**
[#570](https://github.com/aseeber/PyFiji/issues/570) built the constructor, the range
arithmetic, the axes and one polyline — 1,565 lines, for a different row;
[#579](https://github.com/aseeber/PyFiji/issues/579) found that `Plot XY Profile` wanted four
more statements; and [#587](https://github.com/aseeber/PyFiji/issues/587) found that this row
wanted the **fourth word of a string**. `setStyle(0, "black, gray, 1, connected")` hands
`connected` to `toShape`, which turns the constructor's curve from `LINE` into
`CONNECTED_CIRCLES` — one shape that is a marker *and* a curve, so `drawPlotObject` makes
three passes where a line plot makes one.

About **fifty** statements of `ij.gui.Plot` all told — `setStyle`, `setPlotObjectStyle`,
`toShape`, the two setters, `drawLine`, the `LINE` object arm, `hasFilledMarker` and
`getMarkerSize` — of which the *drawing* #579 priced at 230 is about **fifteen**: four
`drawLine` calls and a 3x3 block of `drawDot`. Both numbers are hand counts of transcribed
statements and neither has an instrument; what is measured is the pixels.

THE CELL IS A 696x405 RGB PLOT AND ONE PIXEL OF IT IS WHY
==========================================================
`command-effects.tsv:189` records `img.bd=24` where `Analyze ▸ Plot Profile`'s `:357` records
8, and the predicate is `Plot.isColored():1898-1912` — *any* object carrying a triple whose
three channels are not equal. The only such object on this plot is `:138`'s blue line, and
`:135-136` sets that line's x to `NaN` so it is **never drawn** (`drawPlotObject:3206`
returns on the test). ij1's own comment says why the object exists at all: *"don't draw the
line for the first time, create an (invisible) PlotObject (otherwise, the number of
PlotObjects would change, breaking the Plot.COPY_EXTRA_OBJECTS)"*.

So this row's whole pixel type is decided by a line nobody can see, and the first landing to
write an RGB plot canvas found a one-byte divergence that had been unobservable since #570:
`getBlankProcessor:2001` is `Arrays.fill((int[])(ip.getPixels()), 0xffffff)` — the **literal**,
alpha zero — where this port had written `0xFF000000 | 0xFFFFFF`. The background is
transparent white and the drawn pixels are opaque, in the same array, and
`command_effects.js:685-694` digests all four bytes. `ij1/plot.py`'s `get_blank_processor`
has the correction and the reason it could not be caught earlier.

THE FINDING THAT SURVIVES: THE ROW STOPPED ON A TABLE IT THROWS AWAY
====================================================================
`run` sets `isPlotMaker = true` at `:46` before it asks for the plot, and both profile
methods read that field into

    showResults = !isPlotMaker && measurements!=0 && measurements!=LIMIT      :180, :224

so **`showResults` is false on every click this row can receive**. The `ResultsTable` at
`:177`/`:221` is a local, `rt.show("Results")` at `:205`/`:256` is behind that false flag,
and nothing outside the method ever holds a reference to the table. Its whole product is
discarded — and it was still what stopped the row, because `saveResults` is called
unconditionally inside the loop, one statement below the `stats` PyFiji can compute and one
statement above the `values[i-1] = stats.mean` that is the row's actual answer. A port that
had stubbed that call to a no-op would have reached the plot four tickets earlier and learnt
nothing; the sparse table it needed is now under `Analyze ▸ Measure`, which runs.

A row is filed under **what it waits on**. That is
[#290](https://github.com/aseeber/PyFiji/issues/290)'s rule, and it is why this module
named a method of `ResultsTable` rather than
`ij.plugin.filter.Analyzer`, a class this port builds a great deal of
(`ij1/analyzer.py`, every static and all four constructors). The same rule is what moves the
entry now, and the `Analyzer` half of it is no longer a refusal at all.

WHAT IS TRANSCRIBED ANYWAY, AND WHY IT IS NOT DECORATION
=========================================================
~~Everything except the accumulator loop's fifth statement.~~ **Everything.** `getPlot`'s
x-axis arithmetic (`:68-96`), its title (`:98-103`) and both profile methods' shape decisions
(`:157-174`, `:212-218`) are pure functions of the image, and they *were* below the refusal in
a click but callable beside it — which is `profiler.plot_defaults_dialog`'s seam and its
reason: *"a geometry inside a method that raises two statements later cannot be measured.
Splitting it is what makes the claim testable."* The seam outlives the refusal and the
functions stay split: the reference grades them one at a time, which a method that returns
only a `Plot` could not be asked to do.

`docs/wayfinder/z-axis-profile-reference.tsv` grades them against ij1's own answer over a
matrix of calibrations. ~~the profile values themselves are in the same table as **gated**
cells — the measured statement of what this mechanism costs~~: **26 of the 34 gated cells
ungated on the landing that built the plot, and every one of them agreed on the first
comparison.** They had been measured three tickets before anything here could answer them, so
the agreement is a prediction and not a fit — #579's `stack_plotter` entry is the precedent
and this is the smaller, sharper version of it. What is still gated is four cells behind a
line selection and four behind `Calibration`'s narrowed cTable.

The table also grew a fourth group on that landing. `cell` is ADR 0014's two specimens driven
through the **whole row** under `Interpreter.batchMode`, at both values of `PlotWindow.noTicks`
— so `command-effects.tsv:189`'s two `img.px` digests have an independent ij1 measurement
beside them and the shipped-default control is ij1's answer rather than this port's opinion of
its own output. `docs/wayfinder/z-axis-profile-rows.md` has the findings.

THE THRESHOLD PAIR IS ADR 0007's SEAM, NOT AN ABSENCE
======================================================
`:58-59` reads `ip.getMinThreshold()` / `getMaxThreshold()` off the **processor**, and
PyFiji's `Plane` carries no threshold — that is the `a processor-level threshold` mechanism
ADR 0007 created. It is not this row's refusal, for the reason
`image_statistics._limit_to_threshold` gives one class down: a method handed the whole
`ImagePlus` has what ij1 reads, and `imp.min_threshold` / `imp.max_threshold` are the same
two numbers. `#392` built that half for `StackStatistics` and this is the second caller on
the same seam.

**And the `ip.setThreshold` inside each loop (`:198`, `:245`) has no PyFiji counterpart at
all.** `ImageStack.getProcessor` hands back a *new* processor per call, so ij1 is putting the
pair onto a temporary whose only reader is the `ImageStatistics` constructor two lines below
— for the `LIMIT` bit, which `image_statistics.get_statistics` refuses by name and which
`Analyzer`'s default word does not carry. PyFiji's statistics read the threshold from the
image, so the statement is named here rather than reproduced. It is below the refusal either
way.

WHAT `getHyperstackProfile` ASKS FOR THAT `getZAxisProfile` DOES NOT
====================================================================
One `GenericDialog` with one `addChoice`, at `:161-163`, and it is reached only when
`options==null && slices>1 && frames>1 && (!isPlotMaker || firstTime)`. A click always
arrives with `options==null` and `firstTime==true`, so **every four-dimensional hyperstack
asks**, and a three-dimensional one never does. The widget is one `generic_dialog` already
has; it is transcribed, and ~~it is above the refusal, so it is the one arm of this row where
a click gets to answer a question before it is told no~~ **it is the one question this row
asks a human**, which is now a question with a plot after it rather than a refusal.

WHAT A CLICK CAN STILL MEET
===========================
One thing, and the selection decides it. `:231`'s `roi.isLine()` sends a *line*, *polyline* or
*freehand* selection to `getLineStatistics:262-269`, whose third statement is
`new ProfilePlot(imp)` — and `ProfilePlot`'s **line** arms are absent
(`profile_plot.NOT_TRANSCRIBED["line"]`, reached through `ij.gui.Line.getPixels`). An area
selection, or none, goes to `image_statistics.get_statistics` and the row finishes. So this
module has a `MENU_ROWS` entry with a reachable `NotTranscribed` under it, which is #141's
rule exactly: the measured arm runs and the unmeasured one raises by name.

This module's header carried a sentence about `Profiler` being *the other half* of the same
absence from [#409](https://github.com/aseeber/PyFiji/issues/409) until
[#587](https://github.com/aseeber/PyFiji/issues/587). Both halves are paid:
`Analyze ▸ Plot Profile` has run since #570, which retired that mechanism's own
`MECHANISM_NAMES` entry, and `ij1/profiler.py` no longer carries the two `Plot` constants
either — they came home to `ij1/plot.py` when that module arrived. The sentence is deleted
rather than struck through, because `tools/claim_audit.py` reads the *form* of a claim and
not its tense: a struck-through restatement of a paid absence is read as a live one, which
[#579](https://github.com/aseeber/PyFiji/issues/579) found from the other side when a
*corrected* refusal very nearly entered its residue set. Nothing here declares a third.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (image_stack, image_statistics, plugin_filter_runner, profile_plot,
                        roi_defaults_dialog)
from pyfiji.ij1.analyzer import Analyzer, get_measurements
from pyfiji.ij1.float_processor import java_float
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.measurements import LABELS, LIMIT, MEAN, SLICE
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.shortfall import NotTranscribed

#: `ZAxisProfiler.choices`, `:15` — the two items of the hyperstack dialog's only widget, in
#: ij1's order. `choices[0]` is both the initial `choice` and the word `:70` and `:167` test
#: against, so the order is load-bearing twice over and is not alphabetical.
CHOICES = ("time", "z-axis")

#: `ZAxisProfiler.choice`, `:16` — `private static`, so it is the *session's* last answer and
#: not an instance's. Module-level for `grouped_z_projector.METHOD`'s reason: ij1's statics
#: are this port's module globals, and a test that drives two cases has to put it back.
choice = CHOICES[0]

#: `getPlot:105`'s third constructor argument — the y-axis label, a literal with no field
#: behind it and the one thing about the `Plot` this row builds that does not need the class.
#:
#: Declared below the refusal for `profiler.MIN_FRAMEWIDTH`'s reason: a later reader finding
#: it absent would have to guess whether that was a reading or an oversight. It is a measured
#: cell — `docs/wayfinder/z-axis-profile-reference.tsv`'s `plot` group reads it back off the
#: `Plot` through `getLabel('y')`, which is the only way to tell a literal in a constructor
#: call from a literal somebody transcribed wrong.
Y_AXIS_LABEL = "Mean"

#: `:108`'s style string, the four words that are the whole difference between this row's
#: plot and `Analyze ▸ Plot Profile`'s. `Plot.set_plot_object_style` reads them positionally:
#: primary colour, secondary colour, line width, shape. The fourth is the one
#: [#587](https://github.com/aseeber/PyFiji/issues/587) was about and the *second* is the one
#: that is easy to miss — `gray` is what makes `PlotObject.has_filled_marker` true, so
#: dropping it would draw the same seventeen circles hollow with a black line through them.
CONNECTED_STYLE = "black, gray, 1, connected"

#: `Color.black` and `Color.blue`, `:109`/`:137`/`:139`. Read out of
#: `roi_defaults_dialog.AWT_COLORS` rather than spelled, which is that table's own contract:
#: it is `java.awt.Color`'s thirteen statics and the one home this port gives them.
#:
#: **`BLUE` is the one statement that decides this row's bit depth.** `Plot.is_colored`
#: walks every object for a triple whose channels are not all equal; the only such triple on
#: this plot is the blue of a line whose x is NaN, so `command-effects.tsv:189`'s
#: `img.bd=24` is an invisible object's colour and nothing else.
BLACK = roi_defaults_dialog.AWT_COLORS[roi_defaults_dialog.COLOR_NAMES.index("black")]
BLUE = roi_defaults_dialog.AWT_COLORS[roi_defaults_dialog.COLOR_NAMES.index("blue")]

#: The mechanism each door waits on. `options.NOT_TRANSCRIBED`'s shape, and `MENU_GAPS` below
#: is derived from it so the class door and the row door cannot say different sentences.
#:
#: ~~**Three keys and one of them is the row's.**~~ ~~**two keys as of #508, and the row's
#: is now `plot`**~~ — **one key as of
#: [#587](https://github.com/aseeber/PyFiji/issues/587), and it is not the row's.** `plot`
#: named `Plot.setStyle` and the circle drawing behind it; that ticket built both, and the
#: row runs. What is left is `line`, which a *line* selection reaches at `:265` and neither
#: committed specimen carries.
#:
#: The three-ticket arc is worth one sentence because each step cost a different thing:
#: `profile` named **one statement** of the loop body (`ResultsTable.setDefaultHeadings`,
#: #508); `plot` named a class of **4,440 lines** and wanted about fifty of them, five for
#: the constructor (#570, #579) and the rest for one shape. A row can move a long way down
#: its own method and no distance at all towards running, and it can also finish on a
#: mechanism whose name was right and whose size was never knowable from the name.
#:
#: `line` is named because the statements are transcribed down to it and a reader finding a
#: bare `return None` there would have to guess whether that was a reading or an oversight
#: (`profile_plot.MIN_WIDTH`'s rule). **`MENU_GAPS` is now empty** and derived, which is
#: `profiler.py`'s arrangement: `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires *exactly one* entry of
#: `command_survey.MECHANISM_NAMES` to match each live sentence, and a row door naming a
#: mechanism the row no longer waits on is the other way that goes wrong.
NOT_TRANSCRIBED = {
    "line": (
        "ij.gui.Line.getPixels, which ProfilePlot.getStraightLineProfile:187 reads to turn "
        "the line selection getLineStatistics builds at ZAxisProfiler.java:265 into the "
        "one-row FloatProcessor its statistics are taken from. ~~The same constructor "
        "Analyze > Plot Profile stopped at~~: #570 built ij.gui.ProfilePlot's constructor "
        "and its two area arms, and this is the arm below it that a LINE roi takes \u2014 "
        "named in profile_plot.NOT_TRANSCRIBED['line'] and raised from there"),
}


def _refuse(key: str):
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value to
    `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside a method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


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

    **The second private copy of this static in the tree**, and the first is
    `fractal_box_counter._min_max`, whose docstring has the account of why the `else if` is
    correct and why `numpy.nanmin` is not a drop-in. It is copied rather than imported for
    the reason `roi_defaults_dialog.py:193` gives about the class next door: `ij.util.Tools`
    gets no module of its own here, so its statics live with their callers — and importing
    one plugin's private helper into another plugin would make `ij.plugin.FractalBoxCounter`
    a dependency of `Image ▸ Stacks ▸ Plot Z-axis Profile`, which is a worse sentence than
    two eight-line copies.

    `:113` and `:118` are the **float** overload, not the `double[]` one at `:59-83`: `x`
    and `y` are both `float[]` in `getPlot` (`:60`, `:68`), so the running minimum is a
    `float` and the widening at `:104-105` happens once at the end.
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


def _thresholds(imp) -> tuple[float, float]:
    """`:58-59` — `ip.getMinThreshold()` and `ip.getMaxThreshold()`, read off the image.

    ADR 0007's seam and not an absence; the module header has the reading and
    `image_statistics._limit_to_threshold` is the precedent one class down. The pair is
    `NO_THRESHOLD`/`NO_THRESHOLD` on an image nobody thresholded, which is the value
    `:197`/`:244`'s guard tests against.
    """
    return float(imp.min_threshold), float(imp.max_threshold)


def plot_title(imp) -> str:
    """`getPlot:98-103` — the plot's title, which is the image's plus the selection's origin.

    A function of its own where ij1 has five statements inside `getPlot`, for
    `profiler.plot_defaults_dialog`'s reason: everything in `getPlot` below `:65` is
    unreachable from a click, and a string built inside a method that raises cannot be
    graded. `docs/wayfinder/z-axis-profile-reference.tsv`'s `plot` group is the grading.

    **`r.x` and `r.y` are the bounds' origin, not the selection's**, so a line from
    (9, 2) to (3, 7) titles the plot `-3-2` and not `-9-2`. ij1 writes
    `imp.getTitle()+"-"+r.x+"-"+r.y` with no separator discipline, so an image whose own
    title ends in a digit produces a title no reader can split back apart; that is ij1's
    and is reproduced.
    """
    roi = getattr(imp, "roi", None)
    if roi is not None:                                      # :99-102
        rx, ry, _rw, _rh = roi.bounds_rect()
        return f"{imp.title}-{rx}-{ry}"
    return f"{imp.title}-0-0"                                # :103


class ZAxisProfiler:
    """`ij.plugin.ZAxisProfiler`, `ZAxisProfiler.java:14-271`. A `PlugIn` and a `PlotMaker`.

    ij1's own doc: *"Implements the Image/Stacks/Plot Z-axis Profile command, which plots
    the selection mean gray value versus slice number."*

    Six instance fields, and `firstTime` is the one that decides three separate things —
    `timeProfile`'s default (`:157`, `:212`), whether the hyperstack dialog opens (`:159`)
    and whether the blue position line is drawn (`:135`). `Executer` builds a new instance
    per click, so it is true on every click a menu can make; the `PlotMaker` half, where
    `PlotWindow`'s live thread calls `getPlot()` again on the same object, is the only
    caller that ever sees it false.
    """

    def __init__(self):
        #: `:17`, and the only field `getPlot` reads that no profile method writes on the
        #: three-dimensional arm — so `xAxisLabel`'s first form at `:70` is `"Slice"` for
        #: every plain stack whatever `choice` holds.
        self.showing_dialog = False
        self.imp = None                                      # :18
        self.is_plot_maker = False                           # :19
        self.time_profile = False                            # :20
        self.first_time = True                               # :21
        self.options = None                                  # :22

    # ------------------------------------------------------------------ the row
    def run(self, arg: str = ""):
        """`run(String)`, `:40-53` — the click.

        `arg` is never read: `IJ_Props.txt`'s `stacks14` is a bare class name, so the
        argument is `""` and nothing in the class mentions the parameter again.

        **Four statements and the third refuses.** `:47`'s `getPlot()` runs both loops to
        the end as of [#508](https://github.com/aseeber/PyFiji/issues/508) and stops at
        `:105`'s constructor; `:49-51`'s `setPlotMaker` and `show` are the same class's and
        are named in the header rather than reached. The refusal moved 147 lines down the
        file and no distance at all towards a plotted row.
        """
        self.imp = IJ.get_image()                            # :41
        if self.imp.stack_size() < 2:                        # :42-45
            IJ.error("ZAxisProfiler", "This command requires a stack.")
            return None
        self.is_plot_maker = True                            # :46
        plot = self.get_plot()                               # :47
        if plot is not None:                                 # :48-52
            # `:49` is `if (isPlotMaker)` over a field `:46` set true four statements
            # earlier and that nothing between them writes — so the test is constant on
            # every click, and it is transcribed rather than folded away because the field
            # is also what `getPlot:180`/`:224` read to decide `showResults`. One flag,
            # two readers, and only this one is dead.
            if self.is_plot_maker:                           # :49
                plot.set_plot_maker(self)                    # :50
            plot.show()                                      # :51
        return plot

    def get_source_image(self):
        """`getSourceImage()`, `:145-147` — `PlotMaker`'s one accessor."""
        return self.imp

    # ------------------------------------------------------------------ the plot
    def get_plot(self):
        """`getPlot()`, `:55-143` — the whole of the row, and ~~it does not finish~~ **it
        finishes**.

        `:63`/`:65` call the profile; `:105` is the constructor
        [#570](https://github.com/aseeber/PyFiji/issues/570) built, `:108`'s `setStyle` is
        what [#587](https://github.com/aseeber/PyFiji/issues/587) built, and `:141` is the
        last statement. The one absence a click can still meet on this method is a *line*
        selection, four methods down at `get_line_statistics`.

        **`useConnectedCircles` is the term this whole tail is written around and it is one
        comparison.** `x.length<=60` decides the markers at `:107-108` *and* the blue
        line's x at `:129-134`: a stack of sixty slices or fewer gets filled circles and an
        unshifted position line, and a stack of sixty-one gets a plain line plot whose
        position marker is nudged a fraction of a `calFactor` inward at the two ends so the
        frame cannot hide it. Both committed specimens are on the first side, 17 slices and
        16, so `:130-133` is the arm this port can state and not show.
        """
        from pyfiji.ij1.plot import Plot

        imp = self.imp
        min_threshold, max_threshold = _thresholds(imp)      # :58-59
        hyperstack = imp.is_hyperstack()                     # :61
        if hyperstack:                                       # :62-63
            y = self.get_hyperstack_profile(imp, min_threshold, max_threshold)
        else:                                                # :64-65
            y = self.get_z_axis_profile(imp, min_threshold, max_threshold)
        if y is None:                                        # :66-67
            return None
        # `:68-103`, both callable on their own and both graded — see their docstrings.
        x, x_axis_label, cal_factor, origin = self.x_axis(imp, len(y))
        title = plot_title(imp)
        plot = Plot(title, x_axis_label, Y_AXIS_LABEL, x, y)              # :105
        use_connected_circles = len(x) <= 60                 # :106
        if use_connected_circles:                            # :107-108
            plot.set_style(0, CONNECTED_STYLE)
        plot.set_color(BLACK)                                # :109
        y_min = profile_plot.get_fixed_min()                 # :110
        y_max = profile_plot.get_fixed_max()                 # :111
        if not (y_min == 0.0 and y_max == 0.0):              # :112-117
            # The *Fixed y-axis scale* pair of `Edit ▸ Options ▸ Plots...`. Both committed
            # specimens leave it at 0,0 — `command-effects.tsv:137` writes `minimum=0`
            # and `maximum=0` — so this arm is the one a click takes only after somebody
            # has typed a range into that dialog.
            x_min, x_max = _min_max(x)                       # :113-114
            plot.set_limits(x_min, x_max, y_min, y_max)      # :115
        else:                                                # :118-120
            y_min, y_max = _min_max(y)                       # :118-119
        # `:121-127` — the current position, read off whichever axis is being profiled.
        pos = imp.current_slice                              # :121
        if hyperstack:                                       # :122-127
            pos = imp.position[2] if self.time_profile else imp.position[1]
        xx = (pos - 1 - origin) * cal_factor                 # :128
        if not use_connected_circles:                        # :129-134
            # ij1's own comment: *"For a line plot, the frame starts and ends at the first
            # and last point"*, so a position marker at either end would sit under the
            # frame line; `:131` and `:133` shift it inward by the smaller of 0.4 and
            # `x.length*0.7` over the drawing frame's width, in `calFactor` units.
            #
            # **And `:135` throws the answer away on every click.** `firstTime` is true for
            # every instance `Executer` builds, so these three statements are reached, run,
            # and overwritten by the NaN two lines below — they matter only on the
            # `PlotMaker` path, where `PlotWindow`'s live thread calls `getPlot()` a second
            # time on the same object. Built rather than refused for exactly that reason:
            # the arm is dead by the *code* and not by anything about this tree, and
            # [#580](https://github.com/aseeber/PyFiji/issues/580) is the ticket that paid
            # for a refusal whose reason was the second kind.
            frame_width = plot.get_drawing_frame()[2]        # :131, :133
            shift = cal_factor * min(0.4, len(x) * 0.7 / float(frame_width))
            if pos == 1:                                     # :130-131
                xx += shift
            elif pos == len(x):                              # :132-133
                xx -= shift
        if self.first_time:                                  # :135-136
            # ij1's own comment: *"don't draw the line for the first time, create an
            # (invisible) PlotObject (otherwise, the number of PlotObjects would change,
            # breaking the Plot.COPY_EXTRA_OBJECTS)"*. So the one statement that makes this
            # row's plot 24-bit is a line nobody can see: `drawPlotObject:3206` returns on
            # the NaN, and what survives is `setColor(Color.blue)` putting an unequal triple
            # where `Plot.is_colored:1898-1912` walks.
            xx = float("nan")
        plot.set_color(BLUE)                                 # :137
        plot.draw_line(xx, y_min - 10 * (y_max - y_min),     # :138
                       xx, y_max + 10 * (y_max - y_min))
        plot.set_color(BLACK)                                # :139
        plot.set_line_width(1)                               # :140
        self.first_time = False                              # :141
        return plot                                          # :142

    def x_axis(self, imp, length: int) -> tuple[list[float], str, float, float]:
        """`getPlot:68-96` — the x values, their label, and the two numbers behind both.

        Returns `(x, x_axis_label, cal_factor, origin)`. A function of its own where ij1 has
        twenty-nine statements inside `getPlot`, for the reason `plot_title` gives.

        **Three ways to get `"Slice"` and only one of them is the unscaled image.** `:70`
        opens with `showingDialog && choice.equals("time") ? "Frame" : "Slice"`, and
        `showingDialog` is only ever true on the hyperstack arm's dialog — so a plain stack
        starts at `"Slice"` whatever the session's last answer was. `:74`'s
        `if (cal.scaled())` then overwrites it, and *both* of its arms overwrite it again
        with `"Slice"` or `"Frame"` when the spacing they need is zero. So the label says
        `Slice` for an uncalibrated stack, for a calibrated one whose `pixelDepth` is 0, and
        for a frame profile of a calibrated image with no frame interval — three different
        images, one word.

        **So the ternary at `:70` survives on one corner of four**, measured rather than
        argued: `tests/test_z_axis_profiler.py`'s mutant deletes its `showingDialog` term and
        moves exactly **one** of 224 graded cells — an *uncalibrated* hyperstack whose dialog
        was answered *time*, where `:74` is false and nothing overwrites `"Frame"`. Every
        scaled image loses the ternary's answer two statements later, and every plain stack
        starts at `"Slice"` anyway.

        **`origin` starts at -1 and only a non-zero spacing moves it.** `:73` is
        `double origin = -1`, and `:96` is `x[i] = (i-origin)*calFactor` — so the default
        x-axis is `1, 2, 3 ...`, one-based, and a calibrated z-axis is
        `(i - cal.zOrigin) * cal.pixelDepth`, which starts at whatever the origin makes it.
        The two are not the same series scaled; the unscaled one is shifted and the scaled
        one is not.

        **`calFactor` is a `double` assigned from a `(float)` cast** (`:76`, `:85`), and
        `:96` narrows the product again. The series is therefore built from the float32
        *neighbour* of the spacing and not from the spacing — and at a round number the two
        roundings agree on every element, which is why the reference spells its two
        calibrations `1.3` and `0.3` rather than `2.0` and `0.1`. Deleting the three
        narrowings moves **6** of 224 cells at those values and **0** at the round ones. All
        three go through `float_processor.java_float`.
        """
        from pyfiji.ij1 import float_processor

        # `:70` — read before `cal.scaled()` and overwritten by both of its arms.
        x_axis_label = ("Frame" if (self.showing_dialog and choice == CHOICES[0])
                        else "Slice")
        cal = imp.calibration                                # :71
        cal_factor = 1.0                                     # :72
        origin = -1.0                                        # :73
        if cal.scaled():                                     # :74
            if self.time_profile:                            # :75-83
                cal_factor = float(float_processor.java_float(cal.frame_interval))
                zero_interval = cal_factor == 0              # :77
                if zero_interval:                            # :78-79
                    cal_factor = 1
                else:                                        # :80-81
                    origin = 0
                time_unit = "Frame" if zero_interval else f"[{cal.get_time_unit()}]"
                x_axis_label = time_unit                     # :83
            else:                                            # :84-93
                cal_factor = float(float_processor.java_float(cal.pixel_depth))
                zero_depth = cal_factor == 0                 # :86
                if zero_depth:                               # :87-88
                    cal_factor = 1
                else:                                        # :89-90
                    origin = cal.z_origin
                depth_unit = "Slice" if zero_depth else f"[{cal.get_z_unit()}]"
                x_axis_label = depth_unit                    # :92
        # `:95-96`. The value is a `float[]` in ij1 and the cast is where a calibrated
        # series loses its tail, so the narrowing is reproduced rather than left in double.
        x = [float(float_processor.java_float((i - origin) * cal_factor))
             for i in range(length)]
        return x, x_axis_label, cal_factor, origin

    # ------------------------------------------------------------------ the profiles
    def hyperstack_profile_shape(self, imp) -> tuple[bool, int] | None:
        """`getHyperstackProfile:151-174` — the dialog, `timeProfile` and the loop's length.

        Returns `(time_profile, size)`. Split out of the accumulator for the reason
        `plot_title` gives, and it is the half of that method a click can finish.

        **The dialog is the only question this row ever gets to ask.** `:159`'s guard is
        `options==null && slices>1 && frames>1 && (!isPlotMaker || firstTime)`, and a click
        arrives with `options` null and `firstTime` true — so every four-dimensional
        hyperstack opens it and every three-dimensional one takes the default. `:157-158`
        sets that default to `slices==1 && frames>1`, which on a stack with both axes above
        one is **false**, so the dialog's `choices[0]` (*time*) is not the value it would
        have had without the dialog.

        **`choice` is a static and `gd.wasCanceled()` returns None**, `:164-165`, which is
        the one place this method answers `None` and sends `getPlot` to its `:66-67` exit.
        """
        global choice
        slices = imp.n_slices                                # :151
        frames = imp.n_frames                                # :152
        if self.first_time:                                  # :157-158
            self.time_profile = slices == 1 and frames > 1
        if (self.options is None and slices > 1 and frames > 1
                and (not self.is_plot_maker or self.first_time)):   # :159
            self.showing_dialog = True                       # :160
            gd = GenericDialog("Profiler")                   # :161
            gd.add_choice("Profile", list(CHOICES), choice)  # :162
            gd.show_dialog()                                 # :163
            if gd.was_canceled:                              # :164-165
                return None
            choice = gd.get_next_choice()                    # :166
            self.time_profile = choice == CHOICES[0]         # :167
        if self.options is not None:                         # :169-170
            self.time_profile = frames > 1 and "z" not in self.options
        size = frames if self.time_profile else slices       # :171-174
        return self.time_profile, size

    def get_hyperstack_profile(self, imp, min_threshold: float, max_threshold: float):
        """`getHyperstackProfile`, `:149-207` — the four-dimensional arm.

        ~~Refuses at `:201`.~~ **Runs whole** as of
        [#508](https://github.com/aseeber/PyFiji/issues/508), which built the `saveResults`
        at `:201`; everything above it is `hyperstack_profile_shape` plus the six statements
        below, and what the loop's first turn used to compute and discard is now the first
        entry of the array this returns.

        **`getStackIndex(c, z, i)` against `getStackIndex(c, i, t)`** (`:192-195`) is the
        whole of what makes this a *time* or a *z* profile: the channel is pinned to the
        image's current one either way, and so is the axis that is not being walked. A
        two-channel hyperstack therefore profiles one channel, silently, and which one is
        whatever the window was showing.
        """
        roi = getattr(imp, "roi", None)                      # :150
        shape = self.hyperstack_profile_shape(imp)
        if shape is None:
            return None
        _time_profile, size = shape
        c, z, t = imp.position                               # :153-155
        values = [0.0] * size                                # :175
        cal = imp.calibration                                # :176
        rt = ResultsTable()                                  # :177
        analyzer = Analyzer(imp, rt=rt)                      # :178
        ms = get_measurements()                              # :179
        show_results = (not self.is_plot_maker and ms != 0 and ms != LIMIT)   # :180
        ms |= MEAN                                           # :181
        if show_results:                                     # :182-185
            # `Analyzer.resetCounter()` — transcribed, and false only from a prompt this
            # port cannot show. Unreachable from a click for `showResults`' reason.
            from pyfiji.ij1 import analyzer as analyzer_module
            if not analyzer_module.reset_counter():
                return None
        stack = image_stack.stack_of(imp)                    # :186
        # `:187` — `showProgress` is `size>400 || stack.isVirtual()`, and `:189-190`'s
        # `IJ.showProgress` is display. Read and not acted on, the way every other module in
        # this port treats the progress bar.
        for i in range(1, size + 1):                         # :188
            index = imp.stack_index(c, z, i) if self.time_profile \
                else imp.stack_index(c, i, t)                # :191-195
            plane = stack.get_processor(index)               # :196
            # `:197-198` — `ip.setThreshold(minThreshold, maxThreshold, NO_LUT_UPDATE)` onto
            # the temporary the line above just made. Named in the header: its only reader
            # is the `LIMIT` bit, and PyFiji's statistics read the threshold off the image,
            # which is why `min_threshold` and `max_threshold` arrive here and are not used.
            stats = image_statistics.get_statistics(         # :199-200
                plane, ms, cal, _roi_rect(roi), _roi_mask(imp))
            analyzer.save_results(stats, roi)                # :201
            values[i - 1] = float(java_float(stats.mean))    # :202
        # `:204-205` — `rt.show("Results")`, behind `showResults`. False on a click.
        return values

    def z_axis_profile_shape(self, imp) -> int:
        """`getZAxisProfile:212-217` — `timeProfile` and the loop's length.

        Returns `size`. **The length is the *stack* size and not the slice count**, `:217`,
        which is the whole difference between this arm and the one above: a three-dimensional
        image whose dimensions say `1 x 1 x n` is walked by flat index and comes out `n`
        long either way, so the `timeProfile` this method sets decides the x-axis label and
        nothing else.

        **`:215`'s first conjunct is dead, and it is dead by the caller's fork rather than by
        accident.** `timeProfile = slices==1 && frames>1`, and in 1.54p `isHyperStack()` is
        `getNDimensions()>3` (`ImagePlus.java:1296-1297`) over a count that adds one for each
        of `nChannels`, `nSlices`, `nFrames` above 1 — so an image with two axes above one is
        a hyperstack and `getPlot:62-63` sends it to the *other* method. Anything that
        reaches here with `frames>1` therefore has `slices==1` already. The conjunct is
        transcribed because ij1 writes it; `tests/test_z_axis_profiler.py`'s mutant is the
        measurement that it changes no cell, and the reason it cannot.
        """
        stack = image_stack.stack_of(imp)                     # :211
        if self.first_time:                                  # :212-216
            self.time_profile = imp.n_slices == 1 and imp.n_frames > 1
        return stack.size()                                  # :217

    def get_z_axis_profile(self, imp, min_threshold: float, max_threshold: float):
        """`getZAxisProfile`, `:209-260` — the three-dimensional arm, and the click's.

        ~~Refuses at `:252`, on slice 1, with `stats` already computed.~~ **Runs whole for
        an area selection and refuses at `:249` for a line**, which is the split
        [#508](https://github.com/aseeber/PyFiji/issues/508) made visible by building the
        call below it: `:252`'s `saveResults` was unguarded, so it stopped every selection
        alike, and now `:248`'s test decides. The module header has the reading; `:224`'s
        `showResults` is still false because `run` set `isPlotMaker`, so the table this
        fills is still discarded.

        **`showingLabels` is the one thing `firstTime` buys this arm** (`:225`): with
        `LABELS` or `SLICE` in the measurement word *and* results being shown, the loop
        calls `imp.setSlice(i)` on every turn and puts the slice back at `:258` — so a
        profile of a displayed stack would walk the window through every slice and return
        it. Both of its terms are false on a click, for `showResults`' reason.
        """
        roi = getattr(imp, "roi", None)                      # :210
        stack = image_stack.stack_of(imp)                    # :211
        size = self.z_axis_profile_shape(imp)                # :212-217
        values = [0.0] * size                                # :219
        cal = imp.calibration                                # :220
        rt = ResultsTable()                                  # :221
        analyzer = Analyzer(imp, rt=rt)                      # :222
        ms = get_measurements()                              # :223
        show_results = (not self.is_plot_maker and ms != 0 and ms != LIMIT)   # :224
        showing_labels = bool(self.first_time and show_results
                              and ((ms & LABELS) != 0 or (ms & SLICE) != 0))  # :225
        ms |= MEAN                                           # :226
        if show_results:                                     # :227-230
            from pyfiji.ij1 import analyzer as analyzer_module
            if not analyzer_module.reset_counter():
                return None
        is_line = roi is not None and roi.is_line()          # :231
        current = imp.current_slice                          # :232
        for i in range(1, size + 1):                         # :233
            if showing_labels:                               # :236-237
                imp.set_slice(i)
            plane = stack.get_processor(i)                   # :238
            # `:239-243` — the `ip==null` guard and its `IJ.log`. `ImageStack.get_processor`
            # raises rather than answering None here, so the arm is a Fiji `Import > Movie`
            # workaround with no PyFiji counterpart; named rather than stubbed.
            # `:244-245` — `ip.setThreshold` onto the temporary. See the header, and the
            # same reason the two thresholds arrive here and are not used.
            if is_line:                                      # :248-249
                stats = self.get_line_statistics(roi, plane, ms, cal)
            else:                                            # :250-251
                stats = image_statistics.get_statistics(
                    plane, ms, cal, _roi_rect(roi), _roi_mask(imp))
            analyzer.save_results(stats, roi)                # :252
            values[i - 1] = float(java_float(stats.mean))    # :253
        # `:255-256` — `rt.show("Results")`, behind `showResults`. `:257-258` puts the slice
        # back at `current`, behind `showingLabels`. Both flags are false on a click.
        if showing_labels:                                   # :257-258
            imp.set_slice(current)
        return values

    def get_line_statistics(self, roi, plane, ms: int, cal):
        """`getLineStatistics`, `:262-269` — the line-selection arm.

        Four statements and the third is `new ProfilePlot(imp)`. Refuses there: the
        constructor and `getProfile` are the two members `mechanism_reach.SITES` points at
        for `ij.gui.ProfilePlot`, and `ij1/profile_plot.py` is the class's two static fields
        and neither of them.

        ~~**Unreachable from a click today**, because `:252` refuses first whatever the
        selection is — `:248`'s test is one statement above the call that stops the row.~~
        **Reachable as of [#508](https://github.com/aseeber/PyFiji/issues/508)**: the call
        below it runs now, so a *line* selection stops here and an area selection goes on to
        the plot. The two refusals this module can raise are finally told apart by the
        selection, which is what `:248` was always for.
        """
        _refuse("line")


def _roi_rect(roi):
    """`ip.setRoi(roi)`'s rectangle half — the bounds, or the whole plane for no selection.

    `image_statistics.get_statistics` takes the rectangle and the mask as arguments where
    ij1 sets them on the processor; `_roi_mask` below is the other half and
    `image_statistics._roi_mask` is the same pair one class down.
    """
    if roi is None:
        return None
    return roi.bounds_rect()


def _roi_mask(imp):
    """`ip.setRoi(roi)`'s mask half, through the one door this port has for it.

    `plugin_filter_runner.mask_of` is ij1's `ImagePlus.getMask()`, so a mask has one
    spelling here rather than two — `image_statistics._roi_mask`'s reason, and its
    docstring has the account of what a line selection answers.
    """
    if getattr(imp, "roi", None) is None:
        return None
    return plugin_filter_runner.mask_of(imp)


#: The row. ~~and the mechanism it waits on. One label, so no `BUILT_LABELS` — and no
#: `MENU_ROWS`/`MENU_COMMAND` either, because the click does not finish~~ — one of each as
#: of [#587](https://github.com/aseeber/PyFiji/issues/587), and **no `MENU_GAPS` at all**,
#: which is `stack_plotter.py`'s arrangement from one landing earlier rather than
#: `profiler.py:476-479`'s empty derivation: that module keeps a comprehension because it
#: has four labels and three of them are still gaps, and a single-label module whose one
#: label runs has nothing to derive from.
#:
#: There is still no `BUILT_LABELS`: that set is `tests/test_command_registry.py`'s rule for
#: a *multi-label* module and this one has a single row.
#:
#: #141's rule is what moved — *a label in `MENU_ROWS` with a reachable `NotTranscribed` is
#: a row whose measured arm runs* — and this row has one: `get_line_statistics` raises for a
#: line, polyline or freehand selection, which `:231`'s `roi.isLine()` is the test for and
#: which neither committed specimen carries.
MENU_ROWS = {
    # IJ_Props.txt:168, stacks14
    "Plot Z-axis Profile": "",
}

MENU_COMMAND = ZAxisProfiler
