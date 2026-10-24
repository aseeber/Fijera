"""`Analyze ▸ Distribution...` — the row, its committed cell, and the fork that draws it.

[#598](https://github.com/aseeber/PyFiji/issues/598). `docs/wayfinder/command-effects.tsv:350`
is this row driven by a **running** Fiji on both ADR 0014 specimens, months before any of
the classes under it existed; §1 is that cell coming back out of this port's arithmetic.

The row is `ij.plugin.Distribution` and everything above `Distribution.java:117` has been
transcribed since [#301](https://github.com/aseeber/PyFiji/issues/301) —
`tests/test_analyze_rows.py` is where the dialog, the four moments and Scott's rule are
graded, and this file does not repeat any of it. What #598 built is the twenty statements
below that line plus `ij.gui.HistogramWindow`'s second constructor and the drawing it
reaches, and what this file asserts is that picture.

§2 is the ruling's evidence. ij1 keeps **two** copies of the histogram drawing, and the
account every document in this repository carried until #598 was that they *"differ in
three statements"*. That is true of `drawHistogram` and false of what it calls: the two
tests there draw the same statistics through both copies and measure the difference, which
is a blue frame, a shifted caption block and a two-caption row that only one of them has.
A port that had shared the code behind the three named flags would have produced the plot's
picture for this row, and the cell says it is not that picture.
"""
import csv
import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import surface_plotter_survey as sp  # noqa: E402

from pyfiji.ij1 import (analyzer, distribution, executer,  # noqa: E402
                        histogram_plot, histogram_window, image_plus, macro,
                        window_manager)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.results_table import ResultsTable  # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
D_JAVA = IJ1 / "plugin" / "Distribution.java"
HW_JAVA = IJ1 / "gui" / "HistogramWindow.java"
HP_JAVA = IJ1 / "gui" / "HistogramPlot.java"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"

#: `Menus.java:213` — and the trailing ellipsis is three full stops, not U+2026.
LABEL = "Distribution..."

#: `tools/command_effects.js:482-497` — the one options string every row of
#: `command-effects.tsv` was driven with, and `tests/test_histogram.py` carries the whole
#: reading of it. It names no key this dialog reads, so `getNextChoice` answers the
#: widget's own selection (`X`, the table's first column), `getNextBoolean` answers
#: **false** for *Automatic binning* (`GenericDialog.java:1340-1354`) and `getNextNumber`
#: and `getNextString` answer their own text — `10` and `0-0`.
#:
#: **That is what sends this row down the `!autoBinning` arm**, which is the arm with ten
#: bins in it: ten bins over the column `1, 3` is a bin width of 0.2, and every term of the
#: cell that is not the bars follows from that one number.
HARNESS_OPTIONS = "path=F:/PyFiji/build/cef/w/o.tif"


def java(path, first, last):
    """A 1-based inclusive line slice of an ij1 source file."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[first - 1:last])


def effects_row():
    """`docs/wayfinder/command-effects.tsv`'s row for this label, as a dict."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["label"] == LABEL:
                return row
    raise AssertionError(f"{LABEL} is not in command-effects.tsv")


def terms(cell):
    """One of the reference's `after_*` cells, split into its `key=value` terms."""
    return {k.strip(): v.strip()
            for k, v in (p.split("=", 1) for p in cell.split(";") if "=" in p)}


def digest(imp):
    """`stackDigest` (`command_effects.js:1212-1218`) for a one-slice image.

    SHA-256 over the pixel bytes, first four as hex, and **big-endian**, because the
    oracle's `bytesOf` goes through a `ByteBuffer` and Java's is.
    """
    return hashlib.sha256(
        np.asarray(imp.processor().pixels, dtype=">u4").tobytes()).hexdigest()[:8]


def seed_table():
    """`command_effects.js:2234-2237` — the two-row `Results` both preconditions carry.

        rt.incrementCounter(); rt.addValue("X", 1); rt.addValue("Y", 2);
        rt.incrementCounter(); rt.addValue("X", 3); rt.addValue("Y", 4);
        Analyzer.setResultsTable(rt);

    `rt=2` in `pre_a` and `pre_b` is this, and it is the **whole** of what this row reads:
    `Distribution.run(String):28` asks `ResultsTable.getResultsTable()` and never looks at
    an image. So the two columns are `X` and `Y`, the dialog opens on `X` because *Area* is
    not among them (`getIndex:135` returns 0 on no match), and the title is `X Distribution`.
    """
    rt = ResultsTable()
    rt.increment_counter()
    rt.add_value("X", 1)
    rt.add_value("Y", 2)
    rt.increment_counter()
    rt.add_value("X", 3)
    rt.add_value("Y", 4)
    analyzer.set_results_table(rt)
    return rt


def specimen(name):
    """ADR 0014's specimen — **and this row cannot tell the two apart.**

    `tests/test_histogram.py:198` builds the same two with three preconditions on them,
    because its row measures the image. This one does not: every precondition except
    `rt=2` is invisible here, which is the finding `docs/wayfinder/analyze-rows.md` §3
    records and which §1 below asserts by driving both and comparing. So the pixels are
    `surface_plotter_survey.specimen_pixels`' and nothing is done to them.
    """
    planes = sp.specimen_pixels(name)
    n, h, w = planes.shape
    image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
    return image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)


def drive(name):
    """One click on the row, through the registry, and the window it leaves in front."""
    seed_table()
    imp = specimen(name)
    window_manager.WindowManager.add_image(imp)
    window_manager.WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    return window_manager.WindowManager.temp_current_image


@pytest.fixture(autouse=True)
def _clean():
    """Every static this row writes, put back, plus the ambient ones a drive borrows.

    `distribution.reset` is the module's own door and is new with #598 — the four statics
    at `Distribution.java:19-22` were write-only defaults in this port until the row ran,
    because nothing could reach the assignments at `:75-86`.

    **`show_listener` is set to None for the duration and that is an assertion**, not a
    tidy-up: `histogram_window._show` reads an unset listener as ij1's
    `IJ.getInstance()==null` and takes `ImageWindow.java:146`'s exemption, which is the arm
    every test here drives. Another suite that builds a `MainWindow` installs a real one
    process-wide, and without this line these tests would pass alone and take the Qt path
    in a combined run — `tests/test_histogram.py`'s fixture carries the same line for the
    same reason and §4 is where this file drives the other arm on purpose.
    """
    running = IJ.macro_running()
    table = analyzer.get_results_table()
    listener = image_plus.show_listener
    window_listener = histogram_window.show_listener
    histogram_window.show_listener = None
    kept = list(window_manager.WindowManager.images)
    yield
    distribution.reset()
    macro.set_options(None)
    IJ.set_macro_running(running)
    analyzer.set_results_table(table)
    image_plus.show_listener = listener
    histogram_window.show_listener = window_listener
    window_manager.WindowManager.set_temp_current_image(None)
    for imp in list(window_manager.WindowManager.images):
        if imp not in kept:
            window_manager.WindowManager.remove_image(imp)


# ===========================================================================
# 1. The committed cell, out of this port's arithmetic
# ===========================================================================

@pytest.mark.parametrize("name,column", [("a", "after_a"), ("b", "after_b")])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(name, column):
    """**The headline.** `command-effects.tsv:350` recorded `img.px` for this row on a
    running Fiji; this port computes it, on both specimens, from the table alone.

    Nothing about that reading can be fitted to: it was taken on a machine driving a real
    menu, and the two-row `Results` table it was taken over is four `addValue` calls in
    `command_effects.js`.

    Six terms of the cell are asserted and each says a different thing. `img.px` is the
    whole 300x246 canvas — bars, frame, colour bar and eleven captions. `img.w`/`img.h` are
    `HistogramPlot.WIN_WIDTH`/`WIN_HEIGHT`, which `HistogramWindow:19-26` takes by
    assignment rather than by a second spelling. `img.bd=24` is `NewImage.createRGBImage`.
    `img.title` is the constructor's argument, `parameter+" Distribution"`, and it is the
    one term that says the *choice* widget answered `X`. `img.labels` is the slice-label
    digest of a one-slice stack with no label. `img.prop` is the two macro properties
    `Distribution.java:125-126` hangs on the window's own image.
    """
    plot = drive(name)
    driven = terms(effects_row()[column])
    assert driven["img.px"] == digest(plot) == "b274536f"
    assert (plot.width, plot.height) == (int(driven["img.w"]), int(driven["img.h"]))
    assert (plot.width, plot.height) == (300, 246)
    assert plot.bit_depth() == 24 and driven["img.bd"] == "24"
    assert plot.title == driven["img.title"] == "X Distribution"


def test_the_two_specimens_differ_in_everything_but_this_rows_answer():
    """§3 of `docs/wayfinder/analyze-rows.md`, driven rather than read off the table.

    `tests/test_analyze_rows.py::test_the_plot_is_the_same_image_on_two_different_specimens`
    asserts that the *reference's* two cells agree. This asserts that the **port** agrees
    with itself for the same reason — a 64x64x17 8-bit image and a 96x64x16 16-bit one go
    in and one digest comes out — which is a different claim and the stronger one, because
    a port that read the front image somewhere would fail here and not there.
    """
    assert specimen("a").bit_depth() != specimen("b").bit_depth()
    assert digest(drive("a")) == digest(drive("b")) == "b274536f"


def test_the_two_macro_properties_are_on_the_window_and_the_cells_digest_says_so():
    """`img.prop=2:03bf2225`, and **the digest is a function of the two keys alone.**

    `command_effects.js:1763-1774` walks `imp.getProperties()`, sorts the names and digests
    `name + "=" + p.getProperty(name) + "\\n"` per key. `Properties.getProperty` returns
    **null** for a value that is not a `String`, and these two are `float[]` — so what the
    oracle hashed was the literal

        XValues=null\\nYValues=null\\n

    which is `03bf2225`. Reconstructed here rather than asserted as an opaque eight hex
    digits, because a digest nobody can derive is a digest that cannot be wrong in an
    informative way: this one says the two keys are present and says **nothing whatever**
    about the arrays behind them, and a reader owed that distinction gets it here.

    The arrays themselves are asserted next door, off `getResultsTable`.
    """
    plot = drive("a")
    driven = terms(effects_row()["after_a"])
    held = [k for k in ("XValues", "YValues") if plot.get_property(k) is not None]
    count, told = driven["img.prop"].split(":")
    assert len(held) == int(count) == 2
    body = "".join(f"{k}=null\n" for k in sorted(held))
    assert hashlib.sha256(body.encode("utf-8")).hexdigest()[:8] == told == "03bf2225"


def test_the_slice_label_digest_is_an_unlabelled_one_slice_stack():
    """`img.labels=35b210c7`, which is `labelsDigest` (`command_effects.js:1219-1225`) over
    `"|" + getSliceLabel(1)` for a one-slice stack — and `getSliceLabel` answers `null`.

    So the committed value is the digest of the five characters `|null`, which is a claim
    about the canvas's *shape* and not about anything drawn on it. Derived here for
    `img.prop`'s reason.
    """
    plot = drive("a")
    driven = terms(effects_row()["after_a"])
    assert plot.stack_size() == 1
    assert hashlib.sha256(b"|null").hexdigest()[:8] == driven["img.labels"] == "35b210c7"


def test_the_properties_are_the_bin_starts_and_the_counts_the_window_measured():
    """`Distribution.java:118-127` — the `try` that reads the window's own table back out.

    **It asks for `"bin start"` where `HistogramPlot.show:374` asks for `"value"`**, and
    `getResultsTable:508` is the single statement that decides which name the column has:
    `binSize==1.0` gives `value` and anything else gives `bin start`. So the same line
    hands the two rows of this class opposite outcomes — a unit-width histogram gives
    `Analyze ▸ Histogram` both properties and this row neither, and a non-unit one does the
    reverse — and both committed cells happen to read `2:03bf2225` for opposite reasons.

    Ten bins over `{1, 3}` is a bin width of 0.2, so this row takes the `bin start` arm,
    and the ten x-values are `1.0, 1.2, … 2.8`.
    """
    plot = drive("a")
    xvalues = plot.get_property("XValues")
    yvalues = plot.get_property("YValues")
    assert len(xvalues) == len(yvalues) == 10
    assert xvalues == pytest.approx([1.0 + 0.2 * i for i in range(10)])
    # The two data points land in the first and last bins, and `StackStatistics` puts the
    # upper edge in the last one rather than giving it a bin of its own.
    assert sum(yvalues) == 2.0 and yvalues[0] == 1.0 and yvalues[-1] == 1.0
    assert "bin start" in java(D_JAVA, 120, 120)


# ===========================================================================
# 2. The fork — why the drawing is transcribed twice and not shared
# ===========================================================================

def _both_copies():
    """The same `ImageStatistics` drawn through both of ij1's copies of the drawing.

    `HistogramWindow.of_stats` is `Distribution.java:117`'s constructor and
    `HistogramPlot.draw_stats` is `Histogram.run:77`'s; the two take the same arguments and
    produce two 300x246 canvases, which is what makes the comparison a measurement rather
    than a reading.
    """
    data = [1.0, 3.0]
    plane = np.asarray(data, dtype=np.float32).reshape(1, 2)
    imp = image_plus.ImagePlus("", plane, image_plus.GRAY32)
    from pyfiji.ij1 import image_statistics
    st = image_statistics.stack_statistics(imp, 10, 0.0, 0.0)
    st.hist_y_max = max(int(v) for v in st.histogram)
    window = histogram_window.HistogramWindow.of_stats("X Distribution", imp, st)
    plot = histogram_plot.HistogramPlot()
    plot.draw_stats(imp, st)
    return window.imp, plot


def test_the_two_copies_of_the_drawing_do_not_agree_and_the_cell_is_the_windows():
    """**The ruling's evidence**, and the sentence it refutes is in this repository's own
    prose: *"a second copy of `HistogramPlot.java:113-342` that differs from it in three
    statements"*, written at [#569](https://github.com/aseeber/PyFiji/issues/569) and
    repeated by three documents and by #598's own ticket body.

    `drawHistogram:252-284` really is three statements from `HistogramPlot.java:113-146`.
    What it *calls* is not, and the difference is a different picture — asserted here the
    only way a claim about two copies of a drawing can be: draw the same statistics through
    both and compare the canvases.

    The committed cell is the window's.
    """
    canvas, plot = _both_copies()
    assert digest(canvas) == "b274536f"
    assert digest(plot) != digest(canvas)


def test_the_frame_is_black_in_one_copy_and_blue_in_the_other():
    """`drawPlot:346` against `HistogramPlot.java:240-242` — **the difference neither
    method mentions a colour for.**

    The window draws the frame rectangle *first*, in whatever colour the pen already has,
    and `drawHistogram:257` set that black. The plot draws it *last*, after switching to
    `frameColor = new Color(30,60,120)` for one statement and switching back. So one
    histogram has a black frame and the other a blue one, and the only way to see it from
    the Java is to notice that one method's `drawRect` has no `setColor` above it.

    Read at the frame's own top-left corner, `(XMARGIN-1, YMARGIN)`.
    """
    canvas, plot = _both_copies()
    x, y = histogram_plot.XMARGIN - 1, histogram_plot.YMARGIN
    blue = (30 << 16) | (60 << 8) | 120
    assert int(np.asarray(canvas.processor().pixels)[y, x]) & 0xFFFFFF == 0
    assert int(np.asarray(plot.processor().pixels)[y, x]) & 0xFFFFFF == blue
    assert histogram_plot.FRAME_COLOR == (30, 60, 120)
    assert "setColor(frameColor)" in java(HP_JAVA, 240, 242)
    assert "setColor" not in java(HW_JAVA, 346, 346)


def test_the_window_draws_a_value_and_count_row_the_plot_has_no_counterpart_for():
    """`drawText:474`'s `drawValueAndCount(ip, Double.NaN, -1)`, `:477-488`.

    Two more captions, and a white band from `row4` to the bottom of the canvas drawn
    **before** them — which paints out the last pixel row of *Bins:* and *Bin Width:*,
    whose baselines are at `row4` exactly. Both halves are ij1's and both are in the cell.

    Asserted as ink: the plot's bottom band is blank white and the window's is not.
    """
    canvas, plot = _both_copies()
    mine = np.asarray(canvas.processor().pixels)
    theirs = np.asarray(plot.processor().pixels)
    band = slice(histogram_plot.WIN_HEIGHT - 16, histogram_plot.WIN_HEIGHT)
    assert (theirs[band] & 0xFFFFFF == 0xFFFFFF).all(), "the plot leaves it white"
    assert (mine[band] & 0xFFFFFF != 0xFFFFFF).any(), "the window writes Value: and Count:"
    assert "drawValueAndCount(ip, Double.NaN, -1)" in java(HW_JAVA, 474, 474)
    assert "drawValueAndCount" not in java(HP_JAVA, 285, 342)


def test_show_bins_is_widened_by_a_disjunct_this_row_takes_on_every_click():
    """`drawText:445` — `showBins = binWidth!=1.0 || !fixedRange`, against the plot's
    `showBins = binWidth!=1.0`.

    `fixedRange` is `type==GRAY8 || type==COLOR_256 || isRGB` on the **source**, and this
    row's source is the one-row `FloatProcessor` `Distribution.java:108` makes — so it is
    false on every click and the disjunct is live on every click. The consequence is
    `:449`: the six statistics captions move up `8*SCALE` to make room for *Bins:* and
    *Bin Width:*.

    Asserted on a histogram whose bins **are** unit-width, which is the only input that can
    tell the two spellings apart: the plot would hide the bins row and the window shows it.
    """
    from pyfiji.ij1 import image_statistics

    plane = np.asarray([0.0, 1.0, 2.0, 3.0], dtype=np.float32).reshape(1, 4)
    imp = image_plus.ImagePlus("", plane, image_plus.GRAY32)
    st = image_statistics.stack_statistics(imp, 4, 0.0, 4.0)
    assert st.bin_size == 1.0, "the one case the two spellings disagree on"
    window = histogram_window.HistogramWindow.of_stats("t", imp, st)
    plot = histogram_plot.HistogramPlot()
    plot.draw_stats(imp, st)
    assert window.show_bins is True and plot.show_bins is False
    assert window.row1 == plot.row1 - 8


def test_draw_histogram_itself_really_is_three_statements_from_the_plots():
    """The half of the old sentence that was true, pinned so the correction cannot drift.

    `HistogramWindow.java:252-284` and `HistogramPlot.java:113-146` are the same body at a
    constant offset of 138, and three statements apart: the plot's `setTitle`, the window's
    wider `logScale` test, and the window's four-argument `drawText`. Every other line of
    the two methods is identical once the offset is applied.
    """
    window = java(HW_JAVA, 252, 284).splitlines()
    plot = java(HP_JAVA, 113, 146).splitlines()
    # The plot has one line more: `setTitle`, which has no counterpart at all.
    assert len(plot) == len(window) + 1
    assert plot[1].strip().startswith('setTitle("Histogram of "')
    differ = [(a.strip(), b.strip())
              for a, b in zip(window[1:], plot[2:]) if a.strip() != b.strip()]
    assert differ == [
        ("if (logScale || IJ.shiftKeyDown() && !liveMode())", "if (logScale)"),
        ("drawText(ip, x, y, fixedRange);", "drawText(ip, x, y);"),
    ]


def test_the_two_methods_the_fork_left_alone_are_byte_identical():
    """`drawLogPlot` and `drawAlignedColorBar`, the control for §2.

    A claim that two copies differ is only worth as much as the measurement that says where
    they do **not**. These two are the same 39 and 46 lines in both classes with no
    difference at all, which is why this port's two transcriptions of them carry the same
    arithmetic and why `drawLogPlot`'s frame is black on both sides while `drawPlot`'s is
    not.
    """
    def body(lines):
        return [ln.strip() for ln in lines.splitlines()[1:]]

    assert body(java(HW_JAVA, 381, 419)) == body(java(HP_JAVA, 245, 283))
    assert body(java(HW_JAVA, 286, 331)) == body(java(HP_JAVA, 148, 193))


# ===========================================================================
# 3. The twenty statements below `Distribution.java:117`
# ===========================================================================

def test_the_plugin_switches_the_mode_clipping_heuristic_off_and_the_window_obeys():
    """`:111-116` — `stats.histYMax = maxCount`, and `drawHistogram:273` prefers it.

    `drawPlot` is normally given `newMaxCount`, which `:269-270` reduces to `1.5 *` the
    **runner-up** when the mode is more than twice it — so a spiky histogram is drawn
    clipped. This plugin walks the histogram for its true maximum first and assigns it to
    `histYMax`, which `HistogramWindow:105` copies into `yMax`, which `:273` takes in
    preference. So this row is never drawn clipped, and `ij.plugin.Histogram` reaches the
    same field on one of its two arms and leaves it 0 on the other.

    Asserted as the two numbers disagreeing, which is the only state in which the
    preference is observable.
    """
    drive("a")
    plot = window_manager.WindowManager.temp_current_image
    del plot
    # Built directly so both numbers can be read off one object.
    from pyfiji.ij1 import image_statistics

    plane = np.asarray([0.0] * 9 + [5.0], dtype=np.float32).reshape(1, 10)
    imp = image_plus.ImagePlus("", plane, image_plus.GRAY32)
    st = image_statistics.stack_statistics(imp, 10, 0.0, 0.0)
    st.hist_y_max = max(int(v) for v in st.histogram)
    window = histogram_window.HistogramWindow.of_stats("t", imp, st)
    assert window.y_max == 9
    assert window.new_max_count == 1, ":270, the clip that did not get used"
    assert window.y_max > window.new_max_count


def test_the_window_is_the_three_button_row_because_the_statistics_are_a_stacks():
    """`showHistogram:158` reads `stats.stackStatistics`, and `StackStatistics:21` sets it.

    `Distribution.java:110` measures through `StackStatistics` whatever the image is, so
    this row's window always loses *Live* and *RGB* — `setup:208` and `:213` are both
    `!stackHistogram`. `Analyze ▸ Histogram` gets three, four or five depending on its own
    checkbox and its source image; this one gets three, always.
    """
    canvas, _plot = _both_copies()
    del canvas
    data = [1.0, 3.0]
    plane = np.asarray(data, dtype=np.float32).reshape(1, 2)
    imp = image_plus.ImagePlus("", plane, image_plus.GRAY32)
    from pyfiji.ij1 import image_statistics

    st = image_statistics.stack_statistics(imp, 10, 0.0, 0.0)
    window = histogram_window.HistogramWindow.of_stats("t", imp, st)
    assert st.stack_statistics is True
    assert window.stack_histogram is True
    assert window.labels == ["List", "Copy", "Log"]
    assert window.gap == 5


def test_get_image_plus_is_why_the_properties_land_on_the_canvas():
    """`Distribution.java:124` is `hw.getImagePlus()` and not `imp`.

    The plugin has two `ImagePlus`es in scope at that point — the one-row `FloatProcessor`
    carrier it measured and the window's 300x246 canvas — and it hangs `XValues` and
    `YValues` on the second. That is what makes the properties visible to
    `Plot.getValues()`, which reads whatever image is in front, and it is why `img.prop` in
    the cell is a term of the *new* window rather than of an image nobody sees.
    """
    plot = drive("a")
    assert plot.get_property("XValues") is not None
    assert "hw.getImagePlus()" in java(D_JAVA, 124, 124)
    assert plot is window_manager.WindowManager.temp_current_image


def test_the_four_statics_are_written_back_and_reset_puts_them_all_back():
    """`:75-86` and `:104`, which this port did not transcribe until #598.

    All four of `:19-22`'s fields are assigned inside `run(ResultsTable)`, and the one that
    matters most is `nBins` at `:104`: a click with *Automatic binning* ticked leaves the
    *or specify bins:* field showing the count **Scott's rule** chose, which is the only one
    of the four whose remembered value the user never typed.

    The harness options take the `!autoBinning` arm, so the drive below moves `parameter`
    (to `X`) and leaves `nBins` at the field's own 10.
    """
    assert (distribution._parameter, distribution._auto_binning) == ("Area", True)
    drive("a")
    assert distribution._parameter == "X"
    assert distribution._auto_binning is False
    assert distribution._n_bins == 10
    distribution.reset()
    assert (distribution._parameter, distribution._auto_binning,
            distribution._n_bins, distribution._range) == ("Area", True, 10, "0-0")


def test_was_canceled_is_a_property_and_reading_it_is_the_abort():
    """`:72`, and this is a regression pin rather than a reading.

    `gd.was_canceled()` — with the parentheses — stood at that line from #301 until #598
    and raised `TypeError: 'bool' object is not callable` the first time anything drove the
    row. It could not be caught before, because the refusal thirty statements below it was
    reached only after this line and every test stopped at the refusal's message. A row
    that refuses *past* a defect is a row whose statements above the refusal are unchecked,
    which is the general form.
    """
    from pyfiji.ij1.generic_dialog import GenericDialog

    assert isinstance(type(GenericDialog("t")).was_canceled, property)
    # **Spelled in halves so this file cannot be its own hit.** The module below quotes the
    # defect in a comment three lines above the corrected statement, and a literal needle
    # would match that comment as well as a relapse — `tools/redaction_sweep.py`'s idiom,
    # for the same reason and at the smallest possible scale.
    needle = "gd.was_canceled" + "()"
    source = (ROOT / "src" / "pyfiji" / "ij1" / "distribution.py").read_text(
        encoding="utf-8")
    code = [ln for ln in source.splitlines() if not ln.lstrip().startswith("#")]
    assert not any(needle in ln for ln in code)
    assert any(ln.strip().startswith("if gd.was_canceled:") for ln in code)


# ===========================================================================
# 4. The seam, and the registry
# ===========================================================================

def test_the_row_registers_a_command_and_its_mechanism_is_retired():
    """#150's landing rule, from both sides.

    `MENU_GAPS` is gone, `MENU_ROWS` and `MENU_COMMAND` are there, and
    `ij.gui.HistogramWindow` — which carried this label and `Histogram` and nothing else —
    has left `command_survey.MECHANISM_NAMES`. A module that kept a gap while also
    registering a command would have the registry answer one thing and the survey another,
    which `executer.register_menu_rows` cannot see; both are asserted here.
    """
    import command_survey as cs

    assert not hasattr(distribution, "MENU_GAPS")
    assert not hasattr(distribution, "NOT_TRANSCRIBED_SENTENCE")
    assert distribution.MENU_ROWS == {LABEL: ""}
    assert distribution.MENU_COMMAND is distribution.Distribution
    assert LABEL not in executer.MECHANISM_GAPS
    assert executer.COMMANDS[LABEL][0] is distribution.Distribution
    assert executer.is_built(executer.COMMANDS[LABEL][0], LABEL) is True
    assert "ij.gui.HistogramWindow" not in dict(cs.MECHANISM_NAMES)
    assert cs.mechanism_named("ij.gui.HistogramWindow") is None


def test_the_seam_is_handed_the_finished_window_and_both_doors_use_it():
    """`histogram_window.show_listener`, whose argument became the window at #598.

    The class has two constructors with callers and only one of them has a plot, so the
    listener takes the one thing both produce. Driven here with a listener installed, which
    is the arm the autouse fixture turns off everywhere else in this file — and the
    assertion is that the object handed over is the window whose `imp` is the canvas, not
    the canvas and not the source.
    """
    seen = []
    histogram_window.show_listener = lambda window: seen.append(window) or window
    drive("a")
    assert len(seen) == 1
    window = seen[0]
    assert isinstance(window, histogram_window.HistogramWindow)
    # **The temp current image is not set on this arm**, which is the other half of
    # `ImageWindow.java:146`: a listener is an ImageJ instance, so the window shows and
    # `setTempCurrentImage` never runs. A test that read the canvas off `temp_current_image`
    # would find `None` here and the window there, and that difference is the seam.
    assert window_manager.WindowManager.temp_current_image is None
    assert window.imp is window.get_image_plus()
    assert window.imp.title == "X Distribution"
    assert digest(window.imp) == "b274536f"
    assert window.get_results_table().get_column_headings() == "index\tbin start\tcount"


def test_the_batch_arm_is_ij1s_own_exemption_and_not_this_ports_convenience():
    """`ImageWindow.java:146` names `HistogramWindow` by class, which is why `_show` may
    return a window with no frame instead of raising the way every other seam here does.

    Asserted as the source line, because the whole of the argument is that ij1 wrote the
    exemption and this port did not invent it.
    """
    source = java(IJ1 / "gui" / "ImageWindow.java", 146, 146)
    assert "Interpreter.isBatchMode()" in source
    assert "this instanceof HistogramWindow" in source
    assert histogram_window.show_listener is None
    assert drive("a") is window_manager.WindowManager.temp_current_image
