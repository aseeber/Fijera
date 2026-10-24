"""TRANSCRIPTION — ij/plugin/Distribution.java, `Analyze ▸ Distribution...`.

191 lines, one row, and **the only one of this menu's four whose measured click produced
anything at all**. For [#301](https://github.com/aseeber/PyFiji/issues/301); findings in
`docs/wayfinder/analyze-rows.md`.

    Analyze ▸ Distribution...    ij.plugin.Distribution    Menus.java:213

Not an `IJ_Props.txt` row — see `ij1/scale_dialog.py`'s docstring for why the `Analyze`
menu's own items cite `Menus.addPlugInItem` instead.

THE CELL IS A WHOLE NEW IMAGE AND IT IS THE SAME ONE ON BOTH SPECIMENS
======================================================================
`docs/wayfinder/command-effects.tsv:350` is the largest `obs` term in this ticket by a wide
margin — 103 ms and 99 ms, against 8 to 12 for the other three — and the two specimens
agree **to the digest**:

    nimg=2>3; titles=...|X Distribution; front=s.tif>X Distribution
    img.w=300; img.h=246; img.bd=24; img.px=b274536f; img.labels=35b210c7
    img.prop=none>2:03bf2225; img.win=1576,153,326,334

`img.px` is `b274536f` on a 64×64×17 8-bit specimen **and** on a 96×64×16 16-bit one, and
so is every other term of the new image. That is not a coincidence to be noted in passing:
`run(String)` reads `ResultsTable.getResultsTable()` and nothing else, so **this row's
entire output is a function of the Results table and not of the image at all**. The two
specimens differ in width, height, depth, bit depth, LUT, threshold and overlay, and the
plot is byte-identical because the harness seeded both with the same two-row table
(`rt=2` in each precondition).

It is the only row of the four whose cell is a *reading of application state that is not
the front image*, and the two silent rows either side of it are the contrast: their cells
are empty because they wrote back what they read, and this one's is full because it read
somewhere else.

**`front=s.tif>X Distribution` is the second half of the same fact.** The new window takes
the front, so any row measured after this one on the same desktop would have been measured
against a plot. That is the harness's per-row reset's job and not this class's, but it is
what a 103 ms cell costs the rows around it.

WHERE THE CLICK USED TO STOP, AND IT WAS THE LAST STATEMENT BUT ONE
===================================================================
**The row runs as of [#598](https://github.com/aseeber/PyFiji/issues/598)**, which built
`HistogramWindow`'s second constructor and the drawing behind it. This section is kept
because what it got wrong is the whole of that ticket's finding.

`run(ResultsTable):117` is `new HistogramWindow(parameter+" Distribution", imp, stats)`.
`ij.gui.HistogramWindow` was the **thirty-fourth** mechanism name, and it was named rather
than worked around because *everything below `:107` exists to construct its three
arguments*: the `FloatProcessor`, the `ImagePlus` wrapped round it, the `StackStatistics`
binned to `nBins`, and `:116`'s `stats.histYMax = maxCount`. `:119-127` then reads the
window's own `ResultsTable` back out to hang `XValues` and `YValues` on the plot for the
macro language. No other statement consumes any of them — `plot` below is those twenty
lines and nothing else.

`ij1/image_statistics.py` had already declared the field: *"`histYMax`, …  Fields for
`ij.gui.HistogramWindow` and `ij.plugin.filter.ParticleAnalyzer`, neither of which PyFiji
has."* So the absence was written down one class over before any row asked for it, and this
row is what turned it into a queue entry.

~~WHAT #569 LEFT, AND IT IS THE *OTHER* COPY OF THE DRAWING~~
==============================================================
`Analyze ▸ Histogram` runs. It reaches `ij.gui.HistogramWindow` through the **one**
constructor of seven that draws nothing: `HistogramPlot.show:371` hands over a plot that
has already drawn itself, and the window copies eleven fields out of it (`:60-69`). This
row takes `:103`'s constructor instead, which builds **its own** white canvas with
`NewImage.createRGBImage` and then calls `showHistogram(imp, stats)`.

What the struck heading's section then said was ~~*"a second copy of
`HistogramPlot.java:113-342` that differs from it in three statements"*~~, and **that
sentence is true of one method and false of the drawing**. `drawHistogram:252-284` really
is `HistogramPlot.java:113-146` three statements apart. Everything it calls is not:
`drawPlot` draws the frame first and in **black** where the plot draws it last and in
`(30,60,120)`, `drawText` widens `showBins` with `|| !fixedRange`, and `drawText` ends with
a `drawValueAndCount` the plot has no counterpart for. Three more pixel-moving differences,
in the two methods nobody had diffed, and **this row takes all three**: its source is a
`FloatProcessor`, so `fixedRange` is false on every click. A port that had shared the code
and parameterised the three named statements would have drawn a blue frame and no
*Value:*/*Count:* row and would never have produced `b274536f`.
`ij1/histogram_window.py`'s docstring is where the seven-site fork is set out.

**Everything above `:117` was already transcribed and running**, which is the unusual half
and is why this row was one constructor short of its cell rather than one dialog short of
starting — the opposite end of the same menu from `Analyze ▸ Analyze Particles...`. The
statistics, the binning and the column lookup are all here and all graded: `stats` below
reproduces ij1's four-moment pass, `bin_count` reproduces Scott's rule, and
`stack_statistics` is `ij1/image_statistics.py`'s.

THE TWO TEXT LISTENERS ARE REGISTRATIONS PyFiji CANNOT DELIVER TO
=================================================================
`:60-69` takes the *or specify bins* field and the *and range* field out of the dialog and
hangs `this` on each as a `TextListener`; `textValueChanged` (`:138-143`) unticks
*Automatic binning* the moment either is edited. `generic_dialog.notify_listeners` is
transcribed and **nothing in `ui/` calls it** — the finding `ij1/specify_roi.py:46` and
`ij1/resizer.py:88` already carry — so no PyFiji dialog delivers a text event to anything,
and a `TextListener` registry on a `Cell` would be a subscription with no publisher.

The registration is therefore transcribed as the two field references it needs and the
event is named where it is missing. `text_value_changed` below is the listener's body,
graded as a function, which is the only true thing this repository can say about a
callback nobody can fire.

`GenericDialog.getStringFields` is new with this row (`generic_dialog.py`), and it is
`getNumericFields`' four-line twin rather than anything this row invented.

NOT TRANSCRIBED: **nothing of this class.** The two `TextListener` registrations are
transcribed as the field references they are and the event is named where it is missing;
everything else from `:27` to `:189` runs. The `XValues` and `YValues` properties are
written at `:125-126` and are read by `ij.gui.Plot`'s macro functions, which is a different
class's absence and not a hole in this one.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import analyzer
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.results_table import COLUMN_NOT_FOUND

#: `Distribution.java:19-22` — four statics, remembered between clicks and written to no
#: preference file, so a JVM restart puts all four back. `parameter` defaults to `"Area"`,
#: which is the column `Analyze ▸ Measure` always writes, so the dialog opens on a heading
#: that exists on almost every table anyone has.
_parameter = "Area"                                               # :19
_auto_binning = True                                              # :20
_n_bins = 10                                                      # :21
_range = "0-0"                                                    # :22


def reset() -> None:
    """Put all four statics back where class load leaves them.

    Not ij1's — `histogram.reset`'s contract and its reason: a class loaded once has no
    reset, and a test suite that drives this row twice is measuring a *second* click
    unless something undoes the write-backs at `:75-86` and `:104`. The reference's two
    passes are the same distinction on the other side (`recorded-defaults.md:266-268`).
    """
    global _parameter, _auto_binning, _n_bins, _range
    _parameter = "Area"
    _auto_binning = True
    _n_bins = 10
    _range = "0-0"

def parse_range(text: str) -> tuple[float, float, str]:
    """`run(ResultsTable):81-87` — the *and range* field, as two numbers.

        String[] minAndMax = range.replaceAll("([0-9.])[\\t ]*-", "$1,").split(",");
        nMin = Tools.parseDouble(minAndMax[0]);
        nMax = minAndMax.length==2?Tools.parseDouble(minAndMax[1]):Double.NaN;
        if (Double.isNaN(nMin) || Double.isNaN(nMax)) {nMin=0.0; nMax=0.0; range="0-0";}

    Returns `(n_min, n_max, range)` — the third because ij1 rewrites the field's own text
    on failure and the next click opens with `"0-0"` rather than with what the user typed.

    **The regular expression is what makes `-3--1` legible.** A bare `split("-")` would cut
    a negative lower bound in half; ij1 replaces only a hyphen that *follows a digit or a
    point* (with optional tabs and spaces between) with a comma, so the minus sign in front
    of a number survives and the separator does not. Transcribed as the same substitution
    rather than as a smarter parse, because the failure modes are the behaviour: `"1-2-3"`
    splits into three and takes the NaN arm through the `length==2` test.

    `Tools.parseDouble` is NaN rather than an exception (`Tools.java:78-85`), which is what
    makes an unparseable field a silent reset to zero instead of a stack trace. The two
    zeroes are then handed to `StackStatistics`, where `xMin==xMax==0` means *use the data's
    own range* — so the reset is not an error path, it is how *Automatic* range is spelled.
    """
    import re

    replaced = re.sub(r"([0-9.])[\t ]*-", r"\1,", text)           # :82
    parts = replaced.split(",")
    n_min = _parse_double(parts[0])                               # :83
    n_max = _parse_double(parts[1]) if len(parts) == 2 else float("nan")   # :84
    if math.isnan(n_min) or math.isnan(n_max):                    # :85
        return 0.0, 0.0, "0-0"                                    # :86
    return n_min, n_max, text


def stats(data) -> list[float]:
    """`Distribution.stats`, `:145-189` — four moments in two passes, ij1's arithmetic.

    Returns an 11-long list indexed the way ij1 indexes it, `pars[0]` unused:

        1 count   2 total   3 min   4 max   5 mean
        6 average deviation   7 sd   8 variance   9 skew   10 kurtosis

    Only `pars[3]`, `pars[4]` and `pars[7]` are ever read — by `bin_count` below, for
    Scott's rule — and the other seven are computed on every click and discarded. Kept whole
    because the arithmetic is what it is and a trimmed version would be a different
    function with the same name.

    **Everything is `float` in Java**, not `double`: `s`, `min`, `max`, `totl`, `ave`,
    `adev`, `sdev`, `var`, `skew`, `kurt` and `p` are all declared at `:148`, and `data`
    itself is a `float[]` off the `ResultsTable`. So the sum at `:151` accumulates in single
    precision and a long column drifts from the double-precision answer. Not corrected here:
    the number this feeds is a **bin count** that gets floored, so the drift is visible only
    where it moves `nBins` by one, and a port that silently improved it would disagree with
    the reference on exactly those tables.

    `var /= nc-1` is the sample variance (`:171`) while `adev /= nc` is the population mean
    deviation (`:170`) — two different denominators three lines apart, ij1's.

    **The skew and kurtosis guard is `var > 0`** (`:174`), so a constant column leaves both
    at the raw sums, which are zero anyway. `kurt` carries the `-3` excess convention.
    """
    nc = len(data)
    pars = [0.0] * 11
    totl = 0.0
    minimum = math.inf
    maximum = -math.inf
    for value in data:                                            # :150-155
        totl += value
        if value < minimum:
            minimum = value
        if value > maximum:
            maximum = value
    ave = totl / nc                                               # :157
    adev = var = skew = kurt = 0.0
    for value in data:                                            # :159-168
        s = value - ave
        adev += abs(s)
        p = s * s
        var += p
        p *= s
        skew += p
        p *= s
        kurt += p
    adev /= nc                                                    # :170
    var /= nc - 1                                                 # :171
    sdev = math.sqrt(var)                                         # :172
    if var > 0:                                                   # :174
        skew = skew / (nc * sdev ** 3)                            # :175
        kurt = kurt / (nc * var ** 2) - 3                         # :176
    pars[1] = float(nc)                                           # :178
    pars[2] = totl
    pars[3] = minimum
    pars[4] = maximum
    pars[5] = ave
    pars[6] = adev
    pars[7] = sdev
    pars[8] = var
    pars[9] = skew
    pars[10] = kurt
    return pars


def bin_count(count: int, pars) -> int:
    """`run(ResultsTable):100-106` — Scott's rule, with ij1's own citation.

        // use Scott's method (1979 Biometrika, 66:605-610) for optimal binning: 3.49*sd*N^-1/3
        float binWidth = (float)(3.49 * pars[7]*(float)Math.pow((float)count, -1.0/3.0));
        nBins = (int)Math.floor(((pars[4]-pars[3])/binWidth)+.5);
        if (nBins<2) nBins = 2;

    **`floor(x + 0.5)` is round-half-up and not Java's `Math.round`** for a negative
    argument, which cannot arise here — `binWidth` and the range are both non-negative — so
    the two agree on every reachable input and the `floor` is transcribed because it is what
    is written.

    **A constant column divides by zero.** `pars[7]` is the standard deviation, so a table
    whose chosen column holds one repeated value gives `binWidth == 0` and
    `(max-min)/0 == 0/0`, which is NaN in Java and `(int)NaN` is **0** — caught by the
    `nBins<2` floor on the next line. Python raises on `0/0`, so the guard is written
    explicitly and the two answers are the same 2.

    The two `(float)` casts are ij1's and they matter here for the same reason `stats`'
    single precision does: the bin count is floored, so the narrowing shows up only at the
    boundaries.
    """
    sd = pars[7]
    spread = pars[4] - pars[3]
    if sd == 0.0:
        # `binWidth == 0` in ij1, so the division is 0/0 = NaN and `(int)NaN` is 0, which
        # the floor below turns into 2. Written out because Python raises here.
        return 2
    bin_width = 3.49 * sd * count ** (-1.0 / 3.0)                 # :103
    n = int(math.floor((spread / bin_width) + 0.5))               # :104
    if n < 2:                                                     # :105
        n = 2                                                     # :105
    return n


def text_value_changed(n_bins_text: str, range_text: str,
                       default_n_bins: str, default_range: str) -> bool:
    """`Distribution.textValueChanged`, `:138-143` — whether *Automatic binning* stays on.

        if (!defaultNBins.equals(nBinsField.getText())) checkbox.setState(false);
        if (!defaultRange.equals(rangeField.getText())) checkbox.setState(false);

    Returns the state the checkbox would be left in: `False` if either field has been
    edited away from what the dialog opened with, `True` otherwise. **It only ever clears**
    — neither arm sets the box, so typing a value and then typing the original back leaves
    *Automatic binning* off, which is ij1's and is why the two `default*` strings are
    captured at `:50-51` before the fields are built rather than read from them later.

    A function and not a method, because no PyFiji dialog can call it: see the module
    docstring. Graded here so that the rule is written down somewhere a test can reach.
    """
    if default_n_bins != n_bins_text:                             # :139
        return False                                              # :140
    if default_range != range_text:                               # :141
        return False                                              # :142
    return True


def _parse_double(s):
    """`Tools.parseDouble(String)` — NaN rather than an exception (`Tools.java:78-85`).

    `particle_analyzer._parse_double`'s twin, and kept apart for the reason given there:
    `ij.util.Tools` has no module in this package and creating one to hold three lines
    would put a file in the registration walk for every row.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return float("nan")


class Distribution:
    """Distribution, Distribution.java:18-191 — a `PlugIn` and a `TextListener`.

    ij1's class comment credits G. Landini and says what it does in one line: *"It reads
    the data from the ResultsTable and plots a frequency histogram."* Both halves are load
    bearing — the first is why this row's cell is the same on two different images, and the
    second is why it stops at a window.
    """

    def __init__(self):
        #: What `run(ResultsTable)` had computed when it reached `:116`. Not ij1's; see
        #: `scale_dialog.ScaleDialog.pending` for the arrangement and its reason.
        self.pending = None

    def run(self, arg):
        """Distribution.run(String), Distribution.java:27-34 — the guard and the delegate.

            ResultsTable rt=ResultsTable.getResultsTable();
            if (rt.size()==0) { IJ.error("Distribution", "The \\"Results\\" table is empty"); return; }
            run(rt);

        `ResultsTable.getResultsTable()` is a one-line delegate to `Analyzer` in ij1
        (`ResultsTable.java:98-100`), which `ij1/analyzer.py:316` says in as many words, so
        the system accumulator is what this reads and `analyzer.get_results_table()` is the
        spelling here.

        **The empty-table arm is an `IJ.error` with a title, so it aborts a macro as well
        as logging** — `ij1/ij.py`'s `abortMacro = title!=null` and `Macro.abort()` at
        `IJ.java:852`, which `ij1/straightener.py` reads the same way one menu over. It is
        not the arm the reference took: both preconditions carry `rt=2`.
        """
        rt = analyzer.get_results_table()                         # :28
        if rt.size() == 0:                                        # :29
            IJ.error("Distribution", 'The "Results" table is empty')          # :30
            return                                                # :31
        self.run_table(rt)                                        # :33

    def run_table(self, rt):
        """Distribution.run(ResultsTable), Distribution.java:36-128 — **stops at `:116`.**

        Named `run_table` because Python has no overloading and `run(String)` is the door
        the registry uses; ij1's two `run`s are told apart by their parameter.

        **`:43-48` is a token walk with a comment admitting it is unsure**: the headings
        line starts with the row-number column, whose heading is empty, so ij1 counts the
        tokens, subtracts one, writes `strings[0]` from the first token, and then
        *overwrites it* in the loop. The stray assignment at `:46` is dead — the loop's
        first iteration writes the same slot — and ij1's own comment beside it is
        `// first token is empty?`. Transcribed as the loop alone, with the dead line
        recorded here: a `StringTokenizer` skips empty tokens, so the first token is the
        first real heading and the count is right for the wrong stated reason.
        """
        # **`:75-86` and `:104` write all four of `:19-22`'s statics and this port wrote
        # none of them until [#598](https://github.com/aseeber/PyFiji/issues/598).** Every
        # assignment in this method is to the field and not to a local — which is what makes
        # the dialog open on the last column a user chose. The old transcription read all
        # four at `:50-58` and assigned to locals, so they were write-only defaults and a
        # second click opened on *Area* whatever the first had done. It was invisible
        # because the row refused thirty statements further down. The declaration is here
        # rather than beside the writes because `:56` and `:57` **read** two of the four.
        global _parameter, _auto_binning, _n_bins, _range

        if rt is None:                                            # :37
            return                                                # :38
        count = rt.size()                                         # :39
        head = rt.get_column_headings()                           # :40
        # `:43-48` — a `StringTokenizer` over tabs, which skips empty tokens, so the
        # leading row-number column contributes none. See the docstring for the dead
        # `strings[0]` assignment at `:46`.
        strings = [token for token in head.split("\t") if token != ""]
        default_n_bins = str(_n_bins)                             # :50
        default_range = _range                                    # :51
        gd = GenericDialog("Distribution")                        # :52
        gd.add_choice("Parameter: ", strings, strings[self.index_of(strings)])   # :53
        gd.set_insets(0, 40, 0)                                   # :54
        gd.add_message(f"{count} data points", None, (64, 64, 64))            # :55
        gd.add_checkbox("Automatic binning", _auto_binning)       # :56
        gd.add_numeric_field("or specify bins:", _n_bins, 0)      # :57
        gd.add_string_field("and range:", _range)                 # :58
        # `:60-69` — the two `addTextListener` registrations. The fields are taken out of
        # the dialog exactly as ij1 takes them; the subscription is what PyFiji cannot
        # deliver to, and the module docstring is where that is accounted for.
        numeric_fields = gd.get_numeric_fields()                  # :60
        n_bins_field = numeric_fields[0] if numeric_fields else None          # :62
        string_fields = gd.get_string_fields()                    # :65
        range_field = string_fields[0] if string_fields else None             # :67
        checkbox = gd.get_checkboxes()[0]                         # :70
        gd.show_dialog()                                          # :71
        # **A property and not a method**, and reading it is what aborts an enclosing
        # macro (`GenericDialog.java:1175-1180`). This line was `gd.was_canceled()` from
        # #301 until [#598](https://github.com/aseeber/PyFiji/issues/598) and raised
        # `TypeError: 'bool' object is not callable` the first time anything drove the row
        # — the refusal below it had stood between this statement and every test.
        if gd.was_canceled:                                       # :72
            return                                                # :73
        _parameter = parameter = gd.get_next_choice()             # :75
        _auto_binning = auto_binning = gd.get_next_boolean()      # :76
        n_min, n_max = 0.0, 0.0                                   # :77
        n_bins = _n_bins
        if not auto_binning:                                      # :78
            _n_bins = n_bins = int(gd.get_next_number())          # :79
            n_min, n_max, _range = parse_range(gd.get_next_string())          # :80-87
        index = rt.get_column_index(parameter)                    # :90
        data = None
        if index != COLUMN_NOT_FOUND:                             # :91
            # `:92` is `rt.getColumn(index)`, the int overload; `ij1/results_table.py`
            # builds the `String` one and resolves the heading through the same
            # `getColumnIndex` tested on the line above, so the two are one lookup apart
            # and cannot disagree about which column this is.
            data = rt.get_column(parameter)                       # :92
        if data is None:                                          # :93
            IJ.error("Distribution", f'No available results: "{parameter}"')  # :94
            return                                                # :95
        pars = stats(data)                                        # :99
        if auto_binning:                                          # :100
            # `:104` assigns the **static** too, so a click on *Automatic binning* leaves
            # the next dialog's *or specify bins:* field showing the count Scott's rule
            # chose. That is the only one of the four write-backs whose value the user
            # never typed.
            _n_bins = n_bins = bin_count(count, pars)             # :103-105
        self.pending = (parameter, auto_binning, n_bins, n_min, n_max,
                        pars, n_bins_field, range_field, checkbox,
                        default_n_bins, default_range)
        return self.plot(parameter, data, count, n_bins, n_min, n_max)            # :108-127

    @staticmethod
    def plot(parameter, data, count, n_bins, n_min, n_max):
        """`run(ResultsTable):108-127` — the window, and the two properties hung off it.

            ImageProcessor ip = new FloatProcessor(count, 1, data, null);
            ImagePlus imp = new ImagePlus("", ip);
            ImageStatistics stats = new StackStatistics(imp, nBins, nMin, nMax);
            …
            stats.histYMax = maxCount;
            HistogramWindow hw = new HistogramWindow(parameter+" Distribution", imp, stats);

        **The image this row measures is one pixel high and `count` wide**, and it is never
        shown — `new ImagePlus("", ip)` is a carrier for `StackStatistics`, which takes an
        `ImagePlus` and not a processor. So every term of this row's cell except the colour
        bar is a function of the *column*, which is why `command-effects.tsv:350` is
        byte-identical on a 64x64x17 8-bit specimen and a 96x64x16 16-bit one.

        **`:111-116` is the statement that switches the mode-clipping heuristic off.**
        `drawHistogram:269-270` redraws a histogram whose tallest bin is more than twice
        the runner-up at 1.5x the *runner-up*, and `:273` takes `yMax` in preference to it —
        so by walking the histogram for its true maximum and assigning it to `histYMax`,
        this plugin guarantees the clip never happens. `ij.plugin.Histogram` reaches the
        same field on one of its two arms and leaves it 0 on the other, which is why the
        two rows of this class are drawn by two different scales.

        Split off `run_table` because Python has no `new` and the reading above belongs to
        these six statements rather than to the forty above them; `scale_dialog.pending` is
        the arrangement that used to hold them.
        """
        import numpy as np

        from pyfiji.ij1 import histogram_window, image_statistics
        from pyfiji.ij1.image_plus import GRAY32, ImagePlus

        plane = np.asarray(data, dtype=np.float32).reshape(1, int(count))         # :108
        imp = ImagePlus("", plane, GRAY32)                        # :109
        st = image_statistics.stack_statistics(imp, n_bins, n_min, n_max)         # :110
        max_count = 0                                             # :111
        for value in st.histogram:                                # :112-115
            if int(value) > max_count:
                max_count = int(value)
        st.hist_y_max = max_count                                 # :116
        hw = histogram_window.open_stats_window(                  # :117
            parameter + " Distribution", imp, st)
        try:                                                      # :118
            rt2 = hw.get_results_table()                          # :119
            col = rt2.get_column_index("bin start")               # :120
            xvalues = rt2.get_column(col)                         # :121
            col = rt2.get_column_index("count")                   # :122
            yvalues = rt2.get_column(col)                         # :123
            img = hw.get_image_plus()                             # :124
            img.set_property("XValues", xvalues)                  # :125
            img.set_property("YValues", yvalues)                  # :126
        except Exception:                                         # :127
            pass
        return hw

    @staticmethod
    def index_of(strings) -> int:
        """getIndex, Distribution.java:130-136 — where the remembered column sits now.

            for (int i=0; i<strings.length; i++)
                if (strings[i].equals(parameter)) return i;
            return 0;

        **Zero on no match, which is a heading and not a sentinel**: a table that has never
        held an *Area* column opens the choice on whatever its first column is, and
        `parameter` is then overwritten by `getNextChoice` at `:75`. So the static
        remembers a *name* and the dialog resolves it to a position every time, which is
        what makes it survive a table whose columns were reordered.
        """
        for i, s in enumerate(strings):                           # :131
            if s == _parameter:                                   # :132
                return i                                          # :133
        return 0                                                  # :135


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and it **runs** as of
#: [#598](https://github.com/aseeber/PyFiji/issues/598).
#:
#: ~~*"No `MENU_ROWS` and no `MENU_COMMAND`: `_register_module` reads that as a module which
#: registers a refusal and no command"*~~ — it registers a command now, and `MENU_GAPS` and
#: `NOT_TRANSCRIBED_SENTENCE` are gone with it. The struck sentence is kept because it is
#: the shape every module in this port takes on the way here, and because this one spent
#: four tickets in it: #301 wrote the refusal, #569 built the class it named, and #598
#: discovered the sentence had been naming the wrong half of the fork the whole time.
#:
#: **Not an `IJ_Props.txt` row.** `Menus.java:213` is a hard-coded `addPlugInItem`, so the
#: argument is the empty string by the call and not by a parse — `ij1/scale_dialog.py`'s
#: docstring is where the `Analyze` menu's own items are accounted for.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough, for a module
#: that registers one label.
MENU_ROWS = {
    "Distribution...": "",                            # Menus.java:213
}

MENU_COMMAND = Distribution
