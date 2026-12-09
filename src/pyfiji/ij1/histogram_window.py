"""TRANSCRIPTION — ij/gui/HistogramWindow.java, the frame `HistogramPlot` is shown in.

727 lines, *"an extended ImageWindow that displays histograms"*, and it has **two** doors
with a caller in the 1.54p tree. `Analyze ▸ Histogram` takes `:57-72`, which draws nothing
because the plot has already drawn itself; `Analyze ▸ Distribution...` takes `:103-107`,
which makes its own white canvas and redraws the whole picture. For
[#569](https://github.com/aseeber/PyFiji/issues/569) and
[#598](https://github.com/aseeber/PyFiji/issues/598); findings in
`docs/wayfinder/histogram-rows.md`.

    of_plot(plot, srcImp)           the eleven fields it copies, then setup        :57-72
    of_stats(title, imp, stats)     the canvas, yMax, and the whole drawing        :103-107
    of_image(imp) / of_bins(...)    the four constructors with no caller           :75-100
    show_histogram(srcImp, stats)   the statistics overload, which draws           :155-191
    setup(imp)                      five buttons, two labels, pack                 :193-227
    draw_histogram(...)             the window's own copy of the drawing           :252-500
    get_results_table()             the column heading the macro language reads    :502-524
    copy_to_clipboard()             tab-separated bins to system clipboard          :531-547
    live_mode() / enable_live_mode() / toggle_live_mode()  live source tracking     :600-725
    open_window / open_stats_window the seam `ij1/` reaches the screen through     not ij1's

**THE CLASS IS A SECOND COPY OF THE PLOT, NOT A VIEW ONTO IT.** `:60-69` copies eleven of
`HistogramPlot`'s fields into fields of its own, and `:252-500` is
`HistogramPlot.java:113-353` written again.

THE FORK IS THREE STATEMENTS AT `drawHistogram` AND FOUR MORE BELOW IT
======================================================================
Every account of this class written before #598 — this docstring, `ij1/distribution.py`'s,
`docs/wayfinder/histogram-rows.md`'s and the ticket that commissioned the row — said the
two copies *"differ in three statements"*. **That is true of `drawHistogram` and false of
the drawing**, and the difference is the committed cell: a port that shared the code and
parameterised only the three named statements draws `Analyze ▸ Distribution...` with a
**blue** frame and **no Value/Count row**, and `command-effects.tsv:350`'s `img.px` is
`b274536f` for the picture that has a black frame and has one.

`drawHistogram:252-284` against `HistogramPlot.java:113-146` — line for line at a constant
offset of 138, and three statements apart:

    :114    setTitle("Histogram of "+imp.getShortTitle())   the plot's; the window has none
    :271    logScale || IJ.shiftKeyDown() && !liveMode()    the plot tests logScale alone
    :282    drawText(ip, x, y, fixedRange)                  the plot's drawText takes two

Below it the two classes share `drawLogPlot` and `drawAlignedColorBar` **byte for byte**,
and fork again in two of the remaining four methods:

    drawPlot    :346   the frame is drawn FIRST, in the inherited black
                       (HistogramPlot.java:240-242 draws it LAST, in frameColor 30,60,120)
    drawText    :445   showBins = binWidth!=1.0 || !fixedRange   (the plot: binWidth!=1.0)
    drawText    :456-461  the multi-modal `*` loop has no `break`  — inert, both only ask >1
    drawText    :474   drawValueAndCount(ip, NaN, -1)             the plot has no such row

Three of those four move pixels. The first is the one a reader is least likely to predict,
because neither method mentions a colour: the window's frame is black only because
`drawHistogram:257` set the pen black and `drawPlot` never changes it, while the plot's is
blue because `HistogramPlot.drawPlot:240` sets `frameColor` for one statement and puts it
back. **So the two bodies are transcribed twice here, as ij1 has them**, rather than shared
behind a flag — see `docs/wayfinder/histogram-rows.md` §11 for the ruling and what would
overturn it.

THE SIX OTHER CONSTRUCTORS, AND **TWO** OF THE SEVEN HAVE A CALLER
===================================================================
`:75`, `:82`, `:90`, `:96` and `:103` each build their own white canvas with
`NewImage.createRGBImage` and then call `showHistogram`, which is `HistogramPlot.draw` one
class over. `grep -rn "new HistogramWindow" ij/` answers **two lines in the whole 1.54p
tree** — `HistogramPlot.java:371` and `Distribution.java:117` — so `:75`, `:82`, `:90` and
`:96` have no caller at all. This docstring said until #598 that
*"`ij.plugin.frame.ContrastAdjuster` takes another"*, and that was false: `ContrastAdjuster`
never names this class. The four are built anyway, because they are one statement each on
top of `showHistogram(imp, bins, histMin, histMax)` and a constructor nobody calls is a
cheaper thing to have than a refusal nobody can check.

`list==null` AT `:70` IS A CONSTRUCTOR GUARD THAT CAN NEVER BE FALSE
====================================================================
`list` is a `protected Button` field with no initialiser, so it is null on every freshly
constructed window and `setup(srcImp)` always runs. It reads as a re-entrancy guard and it
is in a constructor; the only path that could have made it non-null is `setup()` itself.
**`showHistogram:159` is the same guard and there it *can* be false** — `changeChannel:618`
calls `showHistogram(imp, 256)` on a window that has already been set up — so the two reads
are kept as one (`self.labels is None`) rather than inlined.

THE BUTTON ROW IS DECIDED BY THE **SOURCE** IMAGE, NOT BY THE PLOT
==================================================================
`setup:194` is `imp.isRGB()` on the image the histogram was taken *of*, and `:208` and
`:213` gate `Live` and `RGB` on `!stackHistogram`. So the window under a histogram of an
RGB image has five buttons and a 1-pixel gap where a grey one has four and a 5-pixel gap
(`:196`), and a *stack* histogram of anything has three — there is nothing to follow live
and no channel to switch to. `Analyze ▸ Distribution...` is always the three-button row,
because `Distribution.java:110` measures through `StackStatistics` and `:158` reads
`stats.stackStatistics` off it. `button_labels` below is that derivation and it is the only
part of `setup` that is arithmetic; the widgets are `ui/histogram_window.py`'s.
"""
from __future__ import annotations

import math
import threading
from typing import TYPE_CHECKING

from pyfiji.ij1 import image_processor
from pyfiji.ij1.histogram_plot import (BAR_HEIGHT, BLACK, BLUE, FONT_SIZE, FONT_STYLE,
                                       GREEN, HIST_HEIGHT, HIST_WIDTH, INTENSITY1,
                                       INTENSITY2, RED, RGB, SCALE, WHITE, WIN_HEIGHT,
                                       WIN_WIDTH, XMARGIN, YMARGIN,
                                       _rgb_histogram, draw_unscaled_color_bar,
                                       long_histogram)
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, ImagePlus,
                                   NO_THRESHOLD, add_image_listener, java_int_cast,
                                   remove_image_listener)
from pyfiji.ij1.measurements import AREA, LIMIT, MEAN, MIN_MAX, MODE
from pyfiji.ij1.roi import add_roi_listener, remove_roi_listener

if TYPE_CHECKING:  # pragma: no cover - annotation only, keeps the runtime graph as is
    from pyfiji.ij1.results_table import ResultsTable

#: `:19-26` — every geometry constant is `HistogramPlot`'s, by assignment and not by a
#: second spelling (`static final int HIST_WIDTH = HistogramPlot.HIST_WIDTH;`). Imported
#: above for the same reason: one declaration, two classes.
#:
#: `:28` is the one constant block this class declares for itself, and it is the same six
#: `rgbMode` values `HistogramPlot.java:19` declares — two spellings of one list in ij1,
#: one here, because a port that wrote them twice could disagree with itself.
GRAY = (128, 128, 128)                                        # :390, Color.gray

#: `:44` — `public static int nBins = 256`, **declared here and read nowhere in this
#: file's own 727 lines.** Its only reader and its only writer in the 1.54p tree are
#: `Histogram.java:85` and `:143`.
#:
#: It lived in `ij1/histogram.py` from [#369](https://github.com/aseeber/PyFiji/issues/369)
#: until this module existed, under an argument that was explicitly about the absence:
#: *"the row's remembered bin count is parked on the class PyFiji has ruled absent"*. That
#: reason retired with the class, so the field comes home to its declaration site and
#: `histogram.window_n_bins()` is now a read of this name. **The coupling the old placement
#: reproduced is unchanged** — one plugin class, one static, one reader, one writer — and
#: it is now visible as a cross-module reference rather than hidden as a local.
n_bins: int = 256                                             # :44

#: `ij1/text_window.show_listener`'s contract: `(window) -> ui.HistogramWindow`,
#: installed by `ui/main_window.MainWindow.__init__`. `ij1/` may not import Qt (ADR 0002)
#: and `Executer` runs a row on a thread Qt forbids building widgets on (ADR 0009).
#:
#: **The argument is the finished `ij1` window and not the plot**, which is #598's change
#: and is forced by this class having two constructors: `Analyze ▸ Histogram` hands over a
#: `HistogramPlot` and `Analyze ▸ Distribution...` hands over a title, a source image and
#: an `ImageStatistics`, and the only thing the two paths have in common is the object they
#: end up with. So `ij1/` runs the constructor — which is where the drawing is — and `ui/`
#: wraps whatever came out. The `ImagePlus` the frame shows is `window.imp`.
#:
#: **A listener of its own rather than `image_plus.show_listener`**, and the reason is
#: ij1's: `HistogramPlot.show:369-381` overrides `ImagePlus.show()` and never calls it, so
#: no part of `ImagePlus.show`'s machinery runs on this path. Routing the plot through the
#: generic seam would have run it, and `ui/main_window.open_image`'s window-class fork
#: would then have had to learn an `ij1` class name to undo it.
show_listener = None

#: Callback `(text: str) -> None` installed by `ui/histogram_window` to copy
#: tab-separated histogram bins to the system clipboard. Headless runs leave it `None`
#: and inspect `window.last_copied_text`.
copy_text_listener = None


def reset() -> None:
    """Put `nBins` and clipboard listener state back where class load leaves them.

    Not ij1's — `histogram.reset`'s contract, and the same reason: a class loaded once has
    no reset and a test suite needs one. `histogram.reset` calls this rather than writing
    the name itself, so there is one writer outside `showDialog`.
    """
    global n_bins, copy_text_listener
    n_bins = 256
    copy_text_listener = None


def _deferred():
    """`analyzer`, `color_processor`, `lut` and `new_image`, imported at call time.

    `histogram_plot._deferred`'s reason word for word: `ij1/prefs.py:830` raises
    `PrefsLoadedTooLate` when a preference is served from its default before `prefs.load()`
    runs, all four of these read one at import, and `tools/command_survey.pyfiji_tree`
    loads the preferences **after** importing `executer`, which reaches this module through
    `ij1/distribution.py`. The four are bundled into one function so the reason is written
    once per module rather than once per name.
    """
    from pyfiji.ij1 import analyzer, color_processor, new_image
    from pyfiji.ij1 import lut as lut_module
    return analyzer, color_processor, lut_module, new_image


def button_labels(src_is_rgb: bool, stack_histogram: bool) -> list[str]:
    """`setup:199-217` — which buttons the row gets, in the order it adds them.

        list, copy, log              always
        live                         if (!stackHistogram)
        rgb                          if (imp!=null && isRGB && !stackHistogram)

    `imp!=null` is `setup()`'s no-argument form at `:229-231`, which nothing on this row
    takes: `:70` passes the source image. So the first conjunct is live only for a caller
    that has lost the image the histogram came from, and `isRGB` is the one that decides it
    here.
    """
    labels = ["List", "Copy", "Log"]                          # :199-207
    if not stack_histogram:                                   # :208
        labels.append("Live")
    if src_is_rgb and not stack_histogram:                    # :213
        labels.append("RGB")
    return labels


def button_gap(src_is_rgb: bool) -> int:
    """`setup:196` — `IJ.isMacOSX()||isRGB ? 1 : 5`, the `FlowLayout` hgap.

    ADR 0001 pins the platform at Windows, so the first disjunct is false here and the
    whole of it is the RGB test: a five-button row is packed tighter than a four-button
    one, which is a layout decision taken from the image's type.
    """
    return 1 if src_is_rgb else 5                             # :196


def scale_down(plane, threshold: float) -> int:
    """`scaleDown(ImageProcessor,double)`, `:334-341` — a threshold level as a bin index.

        double min = ip.getMin();  double max = ip.getMax();
        if (max>min) return (int)(((threshold-min)/(max-min))*255.0);
        else return 0;

    The **display** range and not the data's, so the index this answers moves when the
    contrast does. Its one caller is `showHistogram:168-171`, which uses it to blank the
    bins outside a visible threshold, and that caller is behind the `LIMIT` measurement bit
    that `ij-prefs-fixture.txt:160` records as clear.
    """
    minimum, maximum = plane.range()                          # :335-336
    if maximum > minimum:                                     # :337
        return java_int_cast(((threshold - minimum) / (maximum - minimum)) * 255.0)
    return 0                                                  # :340


class HistogramWindow:
    """HistogramWindow, HistogramWindow.java:17-727 — *"extends ImageWindow"*.

    **The frame is not here.** `ij1/image_window.py` carries ij1's `ImageWindow` geometry
    and `ui/image_window.py` is the window a user sees; this class is the fields, the two
    constructors with callers and the drawing they reach. `ui/histogram_window.HistogramWindow`
    is the Qt subclass and holds a reference to one of these, which is the split ADR 0002
    forces and `ij1/text_window.py` already has for a window that *is* a frame in ij1.

    **`__init__` is `super(…)` and nothing else**, because that is the one statement all
    seven of ij1's constructors share and Python has no overloading: the two with callers
    are `of_plot` and `of_stats` below, named for their parameters the way
    `distribution.Distribution.run_table` is.
    """

    def __init__(self, imp):
        """`super(imp)` — `ImageWindow(ImagePlus)`, the first statement of all seven.

        The field block is `:30-56`'s declarations at their Java defaults, written out
        because a Python object has no field list and every one of them is read before it
        is assigned on at least one of the two paths.
        """
        #: `ImageWindow.java:49` — the image the frame shows. For `of_plot` it **is** the
        #: `HistogramPlot`; for `of_stats` it is a fresh white canvas.
        self.imp = imp
        self.stats = None                                     # :30
        self.histogram = None                                 # :31
        #: `:32` — `LookUpTable lut`, read by the `imp==null` arm of `drawHistogram` only.
        self.lut = None
        #: `:33` — `java.awt.Rectangle`, and `mouseMoved:237` reads it to turn a pointer
        #: position into a bin. Kept as `(x, y, w, h)`.
        self.frame = None
        self.decimal_places = 0                               # :36
        self.digits = 0                                       # :37
        self.new_max_count = 0                                # :38
        self.log_scale = False                                # :40
        self.cal = None                                       # :41
        self.y_max = 0                                        # :42
        self.src_image_id = 0                                 # :46
        self.src_imp = None                                   # :47
        self.rgb_mode = -1                                    # :50
        self.stack_histogram = False                          # :52
        self.show_bins = False                                # :54
        self.col1 = self.col2 = 0                             # :55
        self.row1 = self.row2 = self.row3 = self.row4 = self.row5 = 0             # :55
        #: `:34`'s `protected Button list, …` stands in for the whole panel here: the
        #: labels and the gap are what `setup` computes and `ui/` builds. `None` is
        #: `list==null`, which `:70` and `:159` both test.
        self.labels = None
        self.gap = 0
        self.last_copied_text: str | None = None
        self.live_state_listener = None
        self._live_active = False
        self._bg_thread: threading.Thread | None = None
        self._do_update = False
        self._stop_event = threading.Event()
        self._live_cond = threading.Condition()

    # -- the two constructors with a caller ----------------------------------
    @classmethod
    def of_plot(cls, plot, src_imp) -> HistogramWindow:
        """`HistogramWindow(HistogramPlot, ImagePlus)`, `:57-72`.

        `super(plot)` is `ImageWindow(ImagePlus)` and is what puts the plot on the screen —
        here that is the caller's job (`open_window`), because the frame is Qt's.

        **`srcImp` can be null and `:58` does not guard it.** `HistogramPlot.show:371`
        passes `WindowManager.getImage(srcImageID)`, which answers null for a source image
        the user has closed between the draw and the show; ij1 then throws inside the
        constructor and the plot is never shown. Reproduced rather than repaired —
        `src_image_id` is read off whatever is handed over and `None` raises the same way.

        **This is the one constructor of the seven that draws nothing.** Everything it has
        is copied out of a plot that has already run `drawHistogram` one class over, which
        is why the eleven assignments below are the whole body.
        """
        self = cls(plot)                                      # super(plot)
        self.src_image_id = src_imp.id                        # :58
        self.src_imp = src_imp
        self.frame = plot.frame                               # :59
        self.histogram = plot.histogram                       # :60
        self.cal = plot.cal                                   # :61
        self.stats = plot.stats                               # :62
        self.y_max = plot.y_max                               # :63
        self.new_max_count = plot.new_max_count               # :64
        self.show_bins = plot.show_bins                       # :65
        self.rgb_mode = plot.rgb_mode                         # :66
        self.col1, self.col2 = plot.col1, plot.col2           # :67
        self.row1, self.row2 = plot.row1, plot.row2           # :67
        self.row3, self.row4, self.row5 = plot.row3, plot.row4, plot.row5   # :68
        # **`digits` is not copied** — `__init__`'s field default of 0 survives this
        # constructor, which is the one divergence from the plot that a committed cell
        # records: `get_results_table:504` tests `digits==0` and sets it from the
        # precision, so the table's own precision is decided here and not by the plot's
        # `drawHistogram:122`. Two fields, one name, two values.
        self.stack_histogram = bool(plot.stack_histogram)
        if self.labels is None:                               # :70, list==null
            self.setup(src_imp)                               # :71
        return self

    @classmethod
    def of_stats(cls, title, src_imp, stats) -> HistogramWindow:
        """`HistogramWindow(String, ImagePlus, ImageStatistics)`, `:102-107`.

            super(NewImage.createRGBImage(title, WIN_WIDTH, WIN_HEIGHT, 1, FILL_WHITE));
            this.yMax = stats.histYMax;
            showHistogram(imp, stats);

        **`ij.plugin.Distribution:117` is its only caller in the 1.54p tree**, and the
        three arguments are everything that plugin computes below `:107`: a title made of
        the chosen column's name, an `ImagePlus` wrapped round a one-row `FloatProcessor`
        of the column's values, and a `StackStatistics` binned to `nBins`.

        **`yMax` is read here and ignored one class over.** `HistogramPlot.draw:94` assigns
        `stats.histYMax` to the same field, but nothing ever puts a number in it on that
        path (`Histogram.run:76` is the one writer and it is inside the stack arm), so the
        plot is always drawn at `newMaxCount`. `Distribution.java:111-116` walks the
        histogram for its true maximum and writes it, which means **this row never takes
        the mode-clipping heuristic**: `drawHistogram:273` is given a `yMax>0` and the
        `1.5 * runner-up` branch at `:269-270` has no effect on the picture.
        """
        new_image = _deferred()[3]
        source = new_image.create_rgb_image(title, WIN_WIDTH, WIN_HEIGHT, 1,
                                            new_image.FILL_WHITE)                 # :104
        self = cls(source)                                    # super(…)
        self.y_max = int(stats.hist_y_max)                    # :105
        self.show_histogram(src_imp, stats)                   # :106
        return self

    # -- the four constructors with none --------------------------------------
    @classmethod
    def of_image(cls, imp) -> HistogramWindow:
        """`HistogramWindow(ImagePlus)`, `:74-78` — *"Histogram of ImageName"*.

        No caller in the 1.54p tree; see the module docstring. The title is built here and
        not in `showHistogram`, which is the difference between this door and
        `HistogramPlot`'s — `drawHistogram:114` names the plot off `imp.getShortTitle()`
        whatever the caller asked for, and this names the canvas once and never again.
        """
        new_image = _deferred()[3]
        source = new_image.create_rgb_image("Histogram of " + imp.short_title(),  # :76
                                            WIN_WIDTH, WIN_HEIGHT, 1,
                                            new_image.FILL_WHITE)
        self = cls(source)
        self.show_histogram_bins(imp, 256, 0.0, 0.0)          # :77
        return self

    @classmethod
    def of_bins(cls, title, imp, bins: int, hist_min: float = 0.0,
                hist_max: float = 0.0, y_max: int = 0) -> HistogramWindow:
        """`:81-100` — the three constructors that take a title and a bin count, as one.

            HistogramWindow(String, ImagePlus, int)                             :82-85
            HistogramWindow(String, ImagePlus, int, double, double)             :90-93
            HistogramWindow(String, ImagePlus, int, double, double, int)        :96-100

        Collapsed because the three differ only in which trailing arguments they default:
        `:82` passes `0.0, 0.0` to the same `showHistogram`, and `:96`'s `this.yMax = yMax`
        is a write of the field's own initial value when `yMax` is 0. **Not the same
        collapse `histogram_plot.draw` makes** — that one keeps a parameter *nothing* reads,
        and this one keeps a parameter `drawHistogram:272-273` does.

        None of the three has a caller in the 1.54p tree.
        """
        new_image = _deferred()[3]
        source = new_image.create_rgb_image(title, WIN_WIDTH, WIN_HEIGHT, 1,
                                            new_image.FILL_WHITE)
        self = cls(source)
        self.y_max = int(y_max)                               # :98
        self.show_histogram_bins(imp, bins, hist_min, hist_max)                   # :99
        return self

    # -- the two showHistogram overloads --------------------------------------
    def _compute_stats_for_bins(self, imp, bins: int, hist_min: float = 0.0,
                                hist_max: float = 0.0):
        """`showHistogram(ImagePlus,int,double,double)`'s stats selection, `:119-135`."""
        analyzer, color_processor, _lut, _new = _deferred()
        limit_to_threshold = (analyzer.get_measurements() & LIMIT) != 0           # :119
        if (_is_threshold(imp)                                                    # :121
                and imp.lut_update_mode == image_processor.NO_LUT_UPDATE):
            limit_to_threshold = False                                            # :122
        if _is_rgb(imp) and self.rgb_mode < INTENSITY1:                           # :123-124
            self.rgb_mode = INTENSITY1
        if self.rgb_mode in (RED, GREEN, BLUE):                                   # :125-131
            channel = self.rgb_mode - 2                                           # :126
            ch_pixels = color_processor.get_channel(imp.processor(), channel)     # :128
            imp2 = ImagePlus("", ch_pixels.reshape(1, 1, 1, imp.height, imp.width),
                             GRAY8)                                               # :129
            imp2.roi = imp.roi                                                    # :130
            return imp2.get_statistics(                                           # :131
                AREA + MEAN + MODE + MIN_MAX, bins, hist_min, hist_max)
        if self.rgb_mode == RGB:                                                  # :132-133
            return _rgb_histogram(imp, bins, hist_min, hist_max)
        return imp.get_statistics(                                                # :135
            AREA + MEAN + MODE + MIN_MAX + (LIMIT if limit_to_threshold else 0),
            bins, hist_min, hist_max)

    def show_histogram_bins(self, imp, bins: int, hist_min: float = 0.0,
                            hist_max: float = 0.0) -> None:
        """`showHistogram(ImagePlus,int,double,double)`, `:118-137` — the statistics call."""
        self.stats = self._compute_stats_for_bins(imp, bins, hist_min, hist_max)  # :119-135
        self.show_histogram(imp, self.stats)                                      # :136

    def show_histogram(self, src_imp, stats) -> None:
        """`showHistogram(ImagePlus,ImageStatistics)`, `:155-191` — **the drawing entry.**

        `HistogramPlot.draw_stats:89-107` is the same method one class over and the two
        agree except where ij1 made them disagree: `:159`'s `setup` call has no counterpart
        (the plot has no buttons), `:166-176` blanks the bins outside a visible threshold
        and the plot does not, and `:190`'s `updateAndDraw` is a window's and not a plot's.

        **`:164` is `srcImp.getMask();` with the result discarded**, and it is not dead:
        `ImagePlus.getMask` installs the roi's mask on the processor as a side effect, and
        whoever computed `stats` has already needed it. `:188`'s `srcIP` *is* dead — it is
        assigned the processor the line above asked for again — and both are transcribed as
        the statements they are, which is `histogram_plot.draw_stats`' arrangement.
        """
        analyzer, _color, lut_module, _new_image = _deferred()
        if _is_rgb(src_imp) and self.rgb_mode < INTENSITY1:   # :156-157
            self.rgb_mode = INTENSITY1
        self.stack_histogram = bool(stats.stack_statistics)   # :158
        if self.labels is None:                               # :159
            self.setup(src_imp)                               # :160
        self.stats = stats                                    # :161
        self.cal = src_imp.calibration                        # :162
        limit_to_threshold = (analyzer.get_measurements() & LIMIT) != 0           # :163
        # `:164` — `srcImp.getMask()`, for the side effect on the processor's mask.
        self.histogram = long_histogram(stats)                # :165
        if limit_to_threshold and len(self.histogram) == 256:                     # :166
            plane = src_imp.processor()                       # :167
            if _is_threshold(src_imp):                        # :168
                lower = scale_down(plane, src_imp.min_threshold)                  # :169
                upper = scale_down(plane, src_imp.max_threshold)                  # :170
                for i in range(lower):                        # :171-172
                    self.histogram[i] = 0
                for i in range(upper + 1, 256):               # :173-174
                    self.histogram[i] = 0
        self.lut = lut_module.create_lut(src_imp)             # :177
        image_type = src_imp.image_type                       # :178
        fixed_range = image_type in (GRAY8, COLOR_256) or _is_rgb(src_imp)        # :179
        if self.imp is None:                                  # :180-183
            IJ.show_status("imp==null")
            return
        # `:184-187` — getProcessor, setColor(white), resetRoi, fill. The canvas is already
        # white from `NewImage.FILL_WHITE`, so this repaints it; a second `showHistogram`
        # on the same window is what it is for, and the `Live` button is the caller that
        # makes one.
        ip = image_processor.fill(self.imp.processor(), None,
                                  image_processor.color_value(self.imp.processor(), WHITE))
        # `:188` — `ImageProcessor srcIP = srcImp.getProcessor();`, assigned and never read.
        ip = self.draw_histogram(src_imp, ip, fixed_range,    # :189
                                 stats.hist_min, stats.hist_max)
        self.imp.set_processor(None, ip.pixels, COLOR_RGB)
        self.imp.update_and_draw()                            # :190

    def setup(self, imp) -> None:
        """`setup(ImagePlus)`, `:193-227` — the arithmetic half of the button panel.

        Everything in those 35 lines is a widget except two numbers, and those two are
        `button_gap` and `button_labels` above. `ui/histogram_window._add_buttons` is the
        rest of it.
        """
        self.labels = button_labels(_is_rgb(imp), self.stack_histogram)           # :199-217
        self.gap = button_gap(_is_rgb(imp))                   # :196

    def get_image_plus(self):
        """`ImageWindow.getImagePlus()`, `ImageWindow.java:468-470` — `return imp`.

        Inherited rather than this class's, and transcribed here because this class is where
        the port's `imp` field lives. **`Distribution.java:124` is its one caller on this
        path** and the reason the two macro properties land on the *canvas* and not on the
        one-row `FloatProcessor` image the plugin measured: `XValues` and `YValues` are read
        back by `Plot.getValues()` off whatever image is in front, and the image in front is
        this window's.
        """
        return self.imp                                       # ImageWindow.java:469

    # -- the window's own copy of the drawing ---------------------------------
    def draw_histogram(self, imp, ip, fixed_range: bool, x_min: float, x_max: float):
        """`drawHistogram(ImagePlus,ImageProcessor,boolean,double,double)`, `:252-284`.

        `HistogramPlot.java:113-146` at an offset of 138 and three statements apart; the
        module docstring is where the three are named and where the four below them are.

        `:248-250`'s protected two-argument overload is `drawHistogram(null, ip, fixedRange,
        0, 0)` and nothing in the 1.54p tree calls it. It is not reproduced: its only effect
        is to reach the `imp==null` arm at `:277`, which is
        `histogram_plot.NOT_TRANSCRIBED["unscaled"]` and which this method refuses by the
        same name rather than by one of its own.
        """
        analyzer = _deferred()[0]
        # `:257-258` are `ip.setColor(Color.black)` and `ip.setLineWidth(1)`, two writes to
        # processor state that `drawPlot` and `drawText` read back. A `Plane` carries
        # neither (ADR 0007), so each method below computes its own colour at the draw and
        # the line width is the `draw_line` default. **`drawPlot` is where that matters
        # here and not in `HistogramPlot`**: the frame rectangle at `:346` is drawn in
        # whatever colour is current, which is the black this statement set.
        self.decimal_places = analyzer.get_precision()        # :259
        self.digits = (self.decimal_places                    # :260
                       if self.cal.calibrated() or self.stats.bin_size != 1.0 else 0)
        hist = self.histogram
        mode = int(self.stats.mode)
        save_modal_count = int(hist[mode])                    # :261
        max_count2 = 0                                        # :254
        for i in range(len(hist)):                            # :262-267
            if int(hist[i]) > max_count2 and i != mode:
                max_count2 = int(hist[i])
        self.new_max_count = int(hist[mode])                  # :268
        if self.new_max_count > max_count2 * 2 and max_count2 != 0:               # :269
            self.new_max_count = int(max_count2 * 1.5)        # :270
        if self.log_scale or (IJ.shift_key_down() and not self.live_mode()):      # :271
            ip = self.draw_log_plot(self.y_max if self.y_max > 0                  # :272
                                    else self.new_max_count, ip)
        ip = self.draw_plot(self.y_max if self.y_max > 0 else self.new_max_count, ip)
        hist[mode] = save_modal_count                         # :274
        x = XMARGIN + 1                                       # :275
        y = YMARGIN + HIST_HEIGHT + 2                         # :276
        if imp is None:                                       # :277-278
            ip = draw_unscaled_color_bar(self.lut, ip, x - 1, y, HIST_WIDTH, BAR_HEIGHT)
        else:
            ip = self.draw_aligned_color_bar(imp, x_min, x_max, ip, x - 1, y,     # :280
                                             HIST_WIDTH, BAR_HEIGHT)
        y += BAR_HEIGHT + int(15 * SCALE)                     # :281
        ip = self.draw_text(ip, x, y, fixed_range)            # :282
        if imp is not None:
            self.src_image_id = imp.id                        # :283
            self.src_imp = imp
        return ip

    def draw_plot(self, max_count: int, ip):
        """`drawPlot(long,ImageProcessor)`, `:343-379` — **and the frame comes first.**

        `HistogramPlot.drawPlot:205-243` is the same three arms over the same arithmetic and
        it ends with

            ip.setColor(frameColor);  ip.drawRect(…);  ip.setColor(Color.black);

        where this one *opens* with a bare `ip.drawRect(…)` at `:346` and never touches the
        colour. Two consequences, and the committed cell records both: the frame round
        `Analyze ▸ Distribution...`'s bars is **black** where `Analyze ▸ Histogram`'s is
        `(30,60,120)`, and it is painted **under** the bars rather than over them — which is
        invisible, because the bars are black too and the only overlap is the baseline.

        The three arms are `histogram_plot._draw_plot`'s word for word:
        `histogram.length==256` draws one line per bin, `<=HIST_WIDTH` one per column, and
        the rest one per bin and only where the count is positive. `barWidth` is 1 at this
        scale: `:349-351` widen it only for `SCALE>1`, which ADR 0001 forbids.
        """
        if max_count == 0:                                    # :344
            max_count = 1
        self.frame = (XMARGIN, YMARGIN, HIST_WIDTH, HIST_HEIGHT)                  # :345
        black = image_processor.color_value(ip, BLACK)
        ip = image_processor.draw_rect(ip, self.frame[0] - 1, self.frame[1],      # :346
                                       self.frame[2] + 2, self.frame[3] + 1, black)
        hist = self.histogram
        bar_width = 1                                         # :349-351
        if len(hist) == 256:                                  # :347
            scale2 = HIST_WIDTH / 256.0                       # :348
            for i in range(256):                              # :352-358
                x = int(i * scale2)
                y = int((float(HIST_HEIGHT) * float(hist[i])) / max_count)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                for j in range(bar_width):
                    ip = image_processor.draw_line(
                        ip, x + j + XMARGIN, YMARGIN + HIST_HEIGHT,
                        x + j + XMARGIN, YMARGIN + HIST_HEIGHT - y, black)
        elif len(hist) <= HIST_WIDTH:                         # :359-366
            for i in range(HIST_WIDTH):
                index = int(i * float(len(hist)) / HIST_WIDTH)
                y = int((float(HIST_HEIGHT) * float(hist[index])) / max_count)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                ip = image_processor.draw_line(ip, i + XMARGIN, YMARGIN + HIST_HEIGHT,
                                               i + XMARGIN, YMARGIN + HIST_HEIGHT - y,
                                               black)
        else:                                                 # :367-377
            xscale = float(HIST_WIDTH) / len(hist)
            for i in range(len(hist)):
                value = int(hist[i])
                if value > 0:
                    y = int((float(HIST_HEIGHT) * float(value)) / max_count)
                    if y > HIST_HEIGHT:
                        y = HIST_HEIGHT
                    x = int(i * xscale) + XMARGIN
                    ip = image_processor.draw_line(ip, x, YMARGIN + HIST_HEIGHT,
                                                   x, YMARGIN + HIST_HEIGHT - y, black)
        return ip

    def draw_log_plot(self, max_count: int, ip):
        """`drawLogPlot(long,ImageProcessor)`, `:381-419` — **byte-identical to the plot's.**

        `HistogramPlot.java:245-283` is the same 39 lines with no difference at all, which
        is worth saying because it is the only one of the five drawing methods that is: the
        frame is drawn first here *and* there, in whatever colour is current, and `:386`
        switches to grey for the bars and `:418` switches back. So a log plot's frame is
        black in both classes and a linear plot's is blue in one of them.

        **Dead on both of this port's paths.** `log_scale` has one writer in ij1 — the
        `Log` button at `:579-580`, `NOT_TRANSCRIBED["log"]` — and `IJ.shiftKeyDown()` is
        constantly false here (`ij1/ij.py`). Transcribed because `drawHistogram:271-272`
        calls it and a method named at a call site that is not there is a worse absence
        than a method with no caller.
        """
        self.frame = (XMARGIN, YMARGIN, HIST_WIDTH, HIST_HEIGHT)                  # :382
        ip = image_processor.draw_rect(ip, self.frame[0] - 1, self.frame[1],      # :383
                                       self.frame[2] + 2, self.frame[3] + 1,
                                       image_processor.color_value(ip, BLACK))
        maximum = math.log(max_count)                         # :384
        grey = image_processor.color_value(ip, GRAY)          # :385
        hist = self.histogram
        if len(hist) == 256:                                  # :386-397
            scale2 = HIST_WIDTH / 256.0
            for i in range(256):
                x = int(i * scale2)
                y = 0 if int(hist[i]) == 0 else int(HIST_HEIGHT * math.log(int(hist[i]))
                                                    / maximum)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                ip = image_processor.draw_line(ip, x + XMARGIN, YMARGIN + HIST_HEIGHT,
                                               x + XMARGIN, YMARGIN + HIST_HEIGHT - y,
                                               grey)
        elif len(hist) <= HIST_WIDTH:                         # :398-405
            for i in range(HIST_WIDTH):
                index = int(i * float(len(hist)) / HIST_WIDTH)
                y = 0 if int(hist[index]) == 0 else int(
                    HIST_HEIGHT * math.log(int(hist[index])) / maximum)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                ip = image_processor.draw_line(ip, i + XMARGIN, YMARGIN + HIST_HEIGHT,
                                               i + XMARGIN, YMARGIN + HIST_HEIGHT - y,
                                               grey)
        else:                                                 # :406-417
            xscale = float(HIST_WIDTH) / len(hist)
            for i in range(len(hist)):
                value = int(hist[i])
                if value > 0:
                    y = int(HIST_HEIGHT * math.log(value) / maximum)
                    if y > HIST_HEIGHT:
                        y = HIST_HEIGHT
                    x = int(i * xscale) + XMARGIN
                    ip = image_processor.draw_line(ip, x, YMARGIN + HIST_HEIGHT,
                                                   x, YMARGIN + HIST_HEIGHT - y, grey)
        # `:418` — `ip.setColor(Color.black)`, the state `drawPlot` would otherwise inherit.
        return ip

    def draw_aligned_color_bar(self, imp, x_min: float, x_max: float, ip,
                               x: int, y: int, width: int, height: int):
        """`drawAlignedColorBar`, `:286-331` — **byte-identical to `HistogramPlot:148-193`.**

        The second of the two methods the fork left alone, and the reading is
        `histogram_plot._draw_aligned_color_bar`'s: `xMin`/`xMax` are the **histogram's**
        range and `min`/`max` are the **image's** display range, so the ramp's values come
        from the first and its contrast from the second.

        For `Analyze ▸ Distribution...` the source is the one-row `FloatProcessor`
        `Distribution.java:108` wraps the column in, so the strip under the bars is a grey
        ramp over the column's own range — the only part of this picture that is a function
        of the *image* rather than of the numbers, and the image here is made of the
        numbers.
        """
        import numpy as np

        from pyfiji.ij1.image_plus import GRAY32
        from pyfiji.ij1.image_processor import Plane

        plane_source = imp.processor()                        # :287
        ramp_palette = None
        if self.rgb_mode >= INTENSITY1:                       # :290
            from pyfiji.ij1 import composite_image
            if self.rgb_mode == RED:                          # :292-293
                ramp_palette = composite_image.lut_from_color((255, 0, 0)).palette
            elif self.rgb_mode == GREEN:                      # :294-295
                ramp_palette = composite_image.lut_from_color((0, 255, 0)).palette
            elif self.rgb_mode == BLUE:                       # :296-297
                ramp_palette = composite_image.lut_from_color((0, 0, 255)).palette
        ramp = np.empty((height, width), dtype=np.float32)    # :300
        for i in range(width):                                # :301-304
            ramp[:, i] = np.float32(x_min + i * (x_max - x_min) / (width - 1))
        minimum, maximum = plane_source.range()               # :305-306
        if image_processor.get_n_channels(plane_source) == 1:                     # :307
            if imp.composite:                                 # :309
                from pyfiji.ij1 import composite_image
                if (self.stats is not None
                        and self.stats.pixel_count > (plane_source.width
                                                      * plane_source.height)):    # :310
                    cm = composite_image.lut_from_color(WHITE)                    # :311
                    minimum = self.stats.min                                      # :312
                    maximum = self.stats.max                                      # :313
                else:                                                             # :314
                    cm = composite_image.get_channel_lut(imp)                     # :315
            elif not _is_threshold(imp):                      # :316
                cm = imp.get_color_model()                    # :317
            else:                                             # :318
                cm = imp.current_color_model()                # :319
            ramp_plane = Plane(ramp, GRAY32, palette=cm.palette)                  # :320
        else:
            ramp_plane = Plane(ramp, GRAY32, palette=ramp_palette)                # :291-298
        ramp_plane = image_processor.set_min_and_max(ramp_plane, minimum, maximum)   # :322
        # `:324-327` — `ip instanceof ColorProcessor`, and this canvas always is.
        bar = image_processor.convert_to_rgb(ramp_plane)      # :325
        ip = image_processor.insert(ip, bar, x, y)            # :328
        return image_processor.draw_rect(ip, x - 1, y, width + 2, height,         # :330
                                         image_processor.color_value(ip, BLACK))

    def draw_text(self, ip, x: int, y: int, fixed_range: bool):
        """`drawText(ImageProcessor,int,int,boolean)`, `:421-475` — **and the fourth
        argument is read twice over.**

        `HistogramPlot.drawText:285-342` takes three and the fork is `:445`:

            showBins = binWidth!=1.0 || !fixedRange;     the window
            showBins = binWidth!=1.0;                    the plot

        so a window whose source is **not** 8-bit, 256-colour or RGB always shows the
        *Bins:* and *Bin Width:* captions, and always shifts the six statistics up by
        `8*SCALE` to make room (`:449`). `Analyze ▸ Distribution...` measures a
        `FloatProcessor`, so `fixedRange` is false on every click and this disjunct is live
        on every click — the first of the four differences below `drawHistogram` that a
        committed cell can see.

        The second is `:474`'s `drawValueAndCount`, which the plot has no counterpart for.
        The third is inert and is the multi-modal `*` loop at `:456-461`, which has no
        `break` where `HistogramPlot.java:325-329` has one — both only ever ask whether the
        count exceeded 1, so the two answer the same for every histogram and differ only in
        how long they take to say so. Written out as ij1 writes it.

        **The right-hand range label is placed off its own measured width** (`:426`):
        `x + HIST_WIDTH - getWidth(hmax, ip) + 10`, where `getWidth` is
        `ip.getStringWidth(d2s(hmax))` — the larger of Java2D's two rulers. So the one
        number on this canvas that depends on the glyph tables rather than on the arithmetic
        is the x of `histMax`.

        **The mode's count is dropped when it is long** (`:462`): `" (" + maxCount + ")"`
        is twelve characters at four digits and thirteen at five, so a column with more than
        9,999 values in its modal bin shows `Mode: 2` with no count at all.
        """
        black = BLACK
        h_min = self.cal.get_c_value(self.stats.hist_min)     # :424
        h_max = self.cal.get_c_value(self.stats.hist_max)     # :425
        ip, _ = image_processor.draw_string(ip, self._d2s(h_min), x - 4, y,        # :426
                                            FONT_SIZE, FONT_STYLE, True, black)
        ip, _ = image_processor.draw_string(                  # :427
            ip, self._d2s(h_max), x + HIST_WIDTH - self._get_width(h_max, ip) + 10, y,
            FONT_SIZE, FONT_STYLE, True, black)
        if self.rgb_mode >= INTENSITY1:                       # :428-442
            # `:429-430` assign into the method's own parameters and `y` is read again at
            # `:448`, so an RGB histogram's six statistics captions all sit one pixel lower
            # than a grey one's. `x` is not read again.
            x += HIST_WIDTH // 2                              # :429
            y += 1                                            # :430
            cx, cy = x, y
            # `:432` is `((ColorProcessor)ip).weightedHistogram()` — a cast of the
            # **window's own canvas**, not of the source image, so the answer is the global
            # conversion weights and not anything about the image being measured.
            weighted = _deferred()[1].weighted()              # :432
            if self.rgb_mode == INTENSITY1:                   # :434
                label = "Intensity (weighted)" if weighted else "Intensity (unweighted)"
            elif self.rgb_mode == INTENSITY2:                 # :435
                label = "Intensity (unweighted)" if weighted else "Intensity (weighted)"
            elif self.rgb_mode == RGB:                        # :436
                label = "R+G+B"
            elif self.rgb_mode == RED:                        # :437
                label = "Red"
            elif self.rgb_mode == GREEN:                      # :438
                label = "Green"
            else:                                             # :439
                label = "Blue"
            ip, _ = image_processor.draw_string(
                ip, label, cx, cy, FONT_SIZE, FONT_STYLE, True, black,
                image_processor.CENTER_JUSTIFY)
        bin_width = abs(self.stats.bin_size)                  # :443-444
        self.show_bins = bin_width != 1.0 or not fixed_range  # :445
        self.col1 = XMARGIN + 5                               # :446
        self.col2 = XMARGIN + HIST_WIDTH // 2                 # :447
        self.row1 = y + int(25 * SCALE)                       # :448
        if self.show_bins:                                    # :449
            self.row1 -= int(8 * SCALE)
        self.row2 = self.row1 + int(15 * SCALE)               # :450
        self.row3 = self.row2 + int(15 * SCALE)               # :451
        self.row4 = self.row3 + int(15 * SCALE)               # :452
        self.row5 = self.row4 + int(15 * SCALE)               # :453
        count = (self.stats.long_pixel_count if self.stats.long_pixel_count > 0   # :454
                 else self.stats.pixel_count)
        mode_count = " (" + str(int(self.stats.max_count)) + ")"                  # :455
        if self.histogram is not None:                        # :456-461
            mcount = 0
            for i in range(len(self.histogram)):
                if int(self.histogram[i]) == int(self.stats.max_count):
                    mcount += 1
            if mcount > 1:
                mode_count += "*"
        if len(mode_count) > 12:                              # :462
            mode_count = ""
        captions = [                                          # :464-469
            ("N: " + str(int(count)), self.col1, self.row1),
            ("Min: " + self._d2s(self.stats.min), self.col2, self.row1),
            ("Mean: " + self._d2s(self.stats.mean), self.col1, self.row2),
            ("Max: " + self._d2s(self.stats.max), self.col2, self.row2),
            ("StdDev: " + self._d2s(self.stats.std_dev), self.col1, self.row3),
            ("Mode: " + self._d2s(self.stats.dmode) + mode_count, self.col2, self.row3),
        ]
        if self.show_bins:                                    # :470-473
            captions.append(("Bins: " + self._d2s(self.stats.n_bins),
                             self.col1, self.row4))
            captions.append(("Bin Width: " + self._d2s(bin_width),
                             self.col2, self.row4))
        for text, cx, cy in captions:
            ip, _ = image_processor.draw_string(ip, text, cx, cy, FONT_SIZE,
                                                FONT_STYLE, True, black)
        return self.draw_value_and_count(ip, float("nan"), -1)                    # :474

    def draw_value_and_count(self, ip, value: float, count: int):
        """`drawValueAndCount(ImageProcessor,double,long)`, `:477-488` — the readout row.

        **The method `HistogramPlot` does not have**, and it does two things to the picture:
        it blanks the band from `row4` (or `row3`) to the bottom of the canvas, and it draws
        `Value:` and `Count:` on the row below the last caption.

        The blanking is not harmless. `drawText` has just drawn *Bins:* and *Bin Width:*
        with their baselines **at** `row4`, and this fills from `row4` inclusive — so the
        bottom row of those two captions is painted out, descenders and all, every time the
        window is drawn. That is ij1's and it is in the committed cell.

        `mouseMoved:233-246` is the live caller and passes a real value and count; the one
        call from `drawText:474` passes `NaN` and `-1`, which is how the two dashes get
        there. Reached from this port only through that call: there is no pointer here.
        """
        y = self.row4 if self.show_bins else self.row3        # :478
        # `:479-481` — setRoi, setColor(white), fill. The roi is **not** reset afterwards,
        # which is ij1's; nothing below reads it, because `draw_string` takes coordinates.
        ip = image_processor.fill(ip, (0, y, WIN_WIDTH, WIN_HEIGHT - y),
                                  image_processor.color_value(ip, WHITE))
        # `:482` — `ip.setColor(Color.black)`.
        s_value = "---" if math.isnan(value) else self._d2s(value)                # :483
        s_count = "---" if count == -1 else str(int(count))                       # :484
        row = self.row5 if self.show_bins else self.row4                          # :485
        ip, _ = image_processor.draw_string(ip, "Value: " + s_value, self.col1, row,
                                            FONT_SIZE, FONT_STYLE, True, BLACK)   # :486
        ip, _ = image_processor.draw_string(ip, "Count: " + s_count, self.col2, row,
                                            FONT_SIZE, FONT_STYLE, True, BLACK)   # :487
        return ip

    def live_mode(self) -> bool:
        """`liveMode()`, `:629-631` — whether the Live control is active."""
        return (self.labels is not None
                and "Live" in self.labels
                and self._live_active)

    # -- the two number formatters -------------------------------------------
    def _d2s(self, d: float) -> str:
        """`d2s(double)`, `:490-495` — **this class's own, and not `HistogramPlot`'s.**

            if ((int)d==d) return IJ.d2s(d, 0);
            else           return IJ.d2s(d, 3, 8);

        ij1 declares the same six lines twice, once private to each class, and so does this
        port: under #598's ruling the window's copy of the drawing is transcribed as a copy,
        and `d2s` and `getWidth` are inside it.

        The test is `(int)d==d`, a **truncating** cast, so it is false for every non-integer
        and true for every integer inside `int` range — and for a value past
        `Integer.MAX_VALUE` the cast saturates and the test is false, which sends a very
        large count down the significant-digits arm. `image_plus.java_int_cast` is that
        cast; `histogram_plot._java_int` is a fourth private spelling of it in this tree and
        this module declines to add a fifth.
        """
        if java_int_cast(d) == d:                             # :491
            return d2s(d, 0)                                  # :492
        return d2s(d, 3, 8)                                   # :494

    def _get_width(self, d: float, ip) -> int:
        """`getWidth(double,ImageProcessor)`, `:497-500` — `ip.getStringWidth(d2s(d))`.

        `antialiased=True` because `drawText:423` has already set the flag and
        `getStringWidth` reads it through `setupFontMetrics` — the measurement and the
        drawing use the same ruler here, which is **not** true of every caller of
        `drawString`.
        """
        return image_processor.get_string_width(ip, self._d2s(d), FONT_SIZE,
                                                FONT_STYLE, True)

    # -- the reader the macro language gets ----------------------------------
    def get_results_table(self) -> "ResultsTable":
        """`getResultsTable()`, `:502-524` — and `:508` is the whole of its consequence.

            String vheading = stats.binSize==1.0?"value":"bin start";

        `HistogramPlot.show:374` asks for `"value"` and `Distribution.java:120` asks for
        `"bin start"`, so **the same statement decides whether each of the two rows gets its
        macro properties, and it decides the two of them opposite ways**: a histogram whose
        bins are exactly one unit wide gives `Analyze ▸ Histogram` both arrays and
        `Analyze ▸ Distribution...` neither, and one whose bins are any other width does the
        reverse. `command-effects.tsv:350` and `:356` are the two cells, and both read
        `img.prop=2:03bf2225` — the 8-bit specimen's histogram is unit-width and the
        distribution's ten bins over two data points are not.

        **Two loops, and the calibrated one adds a `level` column where the other adds an
        `index`** (`:511` against `:518`) — different names for the same bin number, and
        the uncalibrated one only writes it when the bins are not unit-width. So a
        calibrated image's table has three columns always and an uncalibrated one has two
        or three.

        `cal.isSigned16Bit()` at `:509` sends a signed 16-bit image down the *uncalibrated*
        loop even though it is calibrated, because its calibration is the sign offset and
        `getCValue` has already been applied to `histMin`.
        """
        # Imported here for `histogram_plot._deferred`'s reason: both read a preference
        # at import and `tools/command_survey.pyfiji_tree` loads the file after importing
        # `executer`, which reaches this module.
        from pyfiji.ij1 import analyzer
        from pyfiji.ij1.results_table import ResultsTable

        decimal_places = analyzer.get_precision()             # :503
        if self.digits == 0 and self.stats.bin_size != 1.0:   # :504-505
            self.digits = decimal_places
        rt = ResultsTable()                                   # :506
        rt.set_precision(self.digits)                         # :507
        vheading = "value" if self.stats.bin_size == 1.0 else "bin start"         # :508
        n = int(self.stats.n_bins)
        if self.cal.calibrated() and not self.cal.is_signed_16bit():              # :509
            for i in range(n):                                # :510-514
                rt.set_value("level", i, i)
                rt.set_value(vheading, i,
                             self.cal.get_c_value(self.stats.hist_min
                                                  + i * self.stats.bin_size))
                rt.set_value("count", i, float(self.histogram[i]))
        else:
            for i in range(n):                                # :516-521
                if self.stats.bin_size != 1.0:                # :517-518
                    rt.set_value("index", i, i)
                rt.set_value(vheading, i,
                             self.cal.get_c_value(self.stats.hist_min
                                                  + i * self.stats.bin_size))
                rt.set_value("count", i, float(self.histogram[i]))
        return rt                                             # :523

    # -- the live controls ---------------------------------------------------
    def show_list(self):
        """`showList()`, `:526-529` — two statements, and **both of them already existed**.

            ResultsTable rt = getResultsTable();
            rt.show(getTitle());

        The *List* button is the one control of the five that cost nothing:
        `get_results_table` is above and `ResultsTable.show` is
        [#493](https://github.com/aseeber/PyFiji/issues/493)'s, model and window. It is
        built rather than refused because a refusal naming `ij.text.TextWindow` would have
        been **false** — `claim_audit --check` said so, in as many words, on the first run
        after this module was written.

        `getTitle()` is `ImageWindow.getTitle()`, which is the *image's* title
        (`ImageWindow.java:742`), so the table's window is named after the histogram:
        `Histogram of s` for one row of this class and `X Distribution` for the other.
        """
        rt = self.get_results_table()                         # :527
        rt.show(self.imp.title)                               # :528

    def replot(self):
        """`replot()`, HistogramWindow.java:549-564 — redraw linear/log bars inside frame."""
        ip = self.imp.processor()                             # :550
        self.frame = (XMARGIN, YMARGIN, HIST_WIDTH, HIST_HEIGHT)                  # :551
        ip = image_processor.fill(                            # :552-555
            ip, (self.frame[0] - 1, self.frame[1], self.frame[2] + 2, self.frame[3]),
            image_processor.color_value(ip, WHITE))
        max_count = self.y_max if self.y_max > 0 else self.new_max_count
        if self.log_scale:                                    # :558
            ip = self.draw_log_plot(max_count, ip)            # :559
            ip = self.draw_plot(max_count, ip)                # :560
        else:                                                 # :561
            ip = self.draw_plot(max_count, ip)                # :562
        self.imp.set_processor(None, ip.pixels, COLOR_RGB)
        self.imp.update_and_draw()                            # :563

    def change_channel(self):
        """`changeChannel()`, HistogramWindow.java:607-627 — cycle RGB histogram mode."""
        from pyfiji.ij1.window_manager import WindowManager

        color_processor = _deferred()[1]
        imp = WindowManager.get_image(self.src_image_id) or self.src_imp          # :608
        if imp is None or not _is_rgb(imp):                   # :609
            return                                            # :610
        self.rgb_mode += 1                                    # :612
        if self.rgb_mode > BLUE:                              # :613
            self.rgb_mode = INTENSITY1
        weighted = color_processor.weighted()                 # :615
        if self.rgb_mode == INTENSITY2:                       # :616
            saved_weights = color_processor.weighting_factors()                   # :617
            if weighted:                                      # :618
                color_processor.set_weighting_factors(        # :619
                    *color_processor.DEFAULT_WEIGHTS)
            else:                                             # :620
                color_processor.set_weighting_factors(        # :621
                    *color_processor.WEIGHTED_WEIGHTS)
            try:
                self.stats = self._compute_stats_for_bins(imp, 256, 0.0, 0.0)     # :622
            finally:
                color_processor.set_weighting_factors(*saved_weights)             # :623
            self.show_histogram(imp, self.stats)
        else:                                                 # :624
            self.show_histogram_bins(imp, 256)                # :625

    def copy_to_clipboard(self) -> str:
        """`copyToClipboard()`, `HistogramWindow.java:531-547`."""
        from pyfiji.ij1 import clipboard, results_table

        IJ.show_status("Copying histogram values...")               # :537
        n = int(self.stats.n_bins)                                  # :540
        lines = []
        for i in range(n):                                          # :540-541
            val = self.cal.get_c_value(
                self.stats.hist_min + i * self.stats.bin_size)
            lines.append(
                f"{results_table.d2s(val, self.digits)}\t{int(self.histogram[i])}\n")
        text = "".join(lines)                                       # :542
        self.last_copied_text = text
        if clipboard.system_clipboard is not None:
            clipboard.copy_text(text)                               # :544-545
        if copy_text_listener is not None:                          # :545
            copy_text_listener(text)
        IJ.show_status(f"{len(text)} characters copied to Clipboard")  # :546
        return text

    def toggle_live_mode(self) -> None:
        """`toggleLiveMode()`, `HistogramWindow.java:600-605`."""
        if self.live_mode():                                        # :601
            self.remove_listeners()                                 # :602
        else:
            self.enable_live_mode()                                 # :604

    def enable_live_mode(self) -> None:
        """`enableLiveMode()`, `HistogramWindow.java:633-645`."""
        from pyfiji.ij1.window_manager import WindowManager

        if self._bg_thread is None:                                 # :634
            self.src_imp = (WindowManager.get_image(self.src_image_id)
                            or self.src_imp)                        # :635
            if self.src_imp is None:                                # :636
                return
            self._stop_event.clear()
            self._bg_thread = threading.Thread(                     # :637
                target=self._run_live, name="Live Histogram", daemon=True)
            self._bg_thread.start()                                 # :639
            self.image_updated(self.src_imp)                        # :640
        self.create_listeners()                                     # :642
        if self.src_imp is not None:                                # :643
            self.image_updated(self.src_imp)                        # :644

    def image_opened(self, imp) -> None:
        """`imageOpened(ImagePlus)`, `HistogramWindow.java:648-649` — unused."""

    def image_updated(self, imp) -> None:
        """`imageUpdated(ImagePlus)`, `HistogramWindow.java:652-657`."""
        with self._live_cond:
            if imp is self.src_imp:                                 # :653
                self._do_update = True                              # :654
                self._live_cond.notify_all()                        # :655

    def roi_modified(self, img, event_id: int) -> None:
        """`roiModified(ImagePlus, int)`, `HistogramWindow.java:659-664`."""
        with self._live_cond:
            if img is self.src_imp:                                 # :660
                self._do_update = True                              # :661
                self._live_cond.notify_all()                        # :662

    def image_closed(self, imp) -> None:
        """`imageClosed(ImagePlus)`, `HistogramWindow.java:667-675`."""
        if imp is self.src_imp or imp is self.imp:                  # :668
            self.stop_live_mode(clear_source=True)                  # :669-674

    def stop_live_mode(self, clear_source: bool = False) -> None:
        """Stop the live histogram worker thread and remove listeners cleanly."""
        self.remove_listeners()
        if clear_source:
            self.src_imp = None

    def close(self) -> None:
        """Close the histogram window and clean up any active live thread/listeners."""
        self.stop_live_mode(clear_source=True)

    def _run_live(self) -> None:
        """`run()`, `HistogramWindow.java:678-701` — background thread for live plotting."""
        from pyfiji.ij1 import histogram

        while not self._stop_event.is_set():
            with self._live_cond:
                do_update = self._do_update
                if do_update:
                    self._do_update = False
            src = self.src_imp
            if do_update and src is not None and not self._stop_event.is_set():  # :680
                if src.roi is not None:                             # :681
                    self._stop_event.wait(0.05)                     # :682, IJ.wait(50)
                src = self.src_imp
                if src is not None and not self._stop_event.is_set():  # :683
                    range16 = histogram.default_16bit_range()
                    if src.bit_depth() == 16 and range16 != 0:      # :684
                        self.show_histogram_bins(                   # :685
                            src, 256, 0.0, float(2 ** range16 - 1))
                    else:
                        self.show_histogram_bins(src, 256)          # :687
                continue
            with self._live_cond:
                if self._stop_event.is_set():
                    break
                if not self._do_update:
                    self._live_cond.wait()                          # :694

    def create_listeners(self) -> None:
        """`createListeners()`, `HistogramWindow.java:703-713`."""
        if self.src_imp is None:                                    # :704
            return
        add_image_listener(self)                                    # :706
        add_roi_listener(self)                                      # :707
        self._live_active = True                                    # :710-711
        if self.live_state_listener is not None:
            self.live_state_listener(True)

    def remove_listeners(self) -> None:
        """`removeListeners()`, `HistogramWindow.java:715-725`."""
        remove_image_listener(self)                                 # :718
        remove_roi_listener(self)                                   # :719
        self._live_active = False                                   # :722-723
        self._stop_event.set()
        with self._live_cond:
            self._do_update = False
            self._live_cond.notify_all()
        thread = self._bg_thread
        self._bg_thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        if self.live_state_listener is not None:
            self.live_state_listener(False)

    def action_performed(self, label: str):
        """`actionPerformed(ActionEvent)`, `:566-582` — all five buttons wired."""
        if label == "Live":                                         # :568-569
            return self.toggle_live_mode()
        if label == "RGB":                                          # :570-571
            return self.change_channel()
        if label == "List":                                         # :572-573
            return self.show_list()
        if label == "Copy":                                         # :576-577
            return self.copy_to_clipboard()
        if label == "Log":                                          # :578-581
            self.log_scale = not self.log_scale
            return self.replot()


def _is_rgb(imp) -> bool:
    """`imp.isRGB()` on a possibly-null source, `setup:194`.

    ij1 would throw on null one statement earlier (`:58`); this is the same read made
    defensively only so the message a caller gets names the constructor's line.
    """
    from pyfiji.ij1 import histogram
    return histogram.is_rgb(imp)


def _is_threshold(imp) -> bool:
    """`ImageProcessor.isThreshold()` read off the `ImagePlus`, because a `Plane` has none."""
    return getattr(imp, "min_threshold", NO_THRESHOLD) != NO_THRESHOLD


def open_window(plot, src_imp):
    """`new HistogramWindow(plot, srcImp)` — the seam `HistogramPlot.show:371` reaches.

    See `_show` below for `ImageWindow.java:146`, which is the whole of why this function
    may return a window nobody can see.
    """
    return _show(HistogramWindow.of_plot(plot, src_imp))      # :57-72


def open_stats_window(title, src_imp, stats):
    """`new HistogramWindow(title, imp, stats)` — the seam `Distribution.java:117` reaches.

    **The drawing happens inside the constructor**, so by the time `_show` is asked whether
    there is a screen the picture is finished. That is ij1's order too and it is the reason
    `ImageWindow.java:146`'s exemption costs this class nothing: `super(…)` runs the batch
    test *first*, returns without showing, and the subclass body draws anyway.
    """
    return _show(HistogramWindow.of_stats(title, src_imp, stats))                 # :103-107


def _show(window):
    """`ImageWindow.java:146` — **a branch in `ImageWindow`'s constructor naming one class.**

        if (Interpreter.isBatchMode() || (IJ.getInstance()==null && this instanceof HistogramWindow))
            { WindowManager.setTempCurrentImage(imp); Interpreter.addBatchModeImage(imp); }
        else { … show(); }

    A `HistogramWindow` built with no ImageJ instance goes to the batch table instead of on
    screen. `docs/wayfinder/fiji-locks.md` §66→67 is the account of it — the row's own
    `jjs` reference declined to construct the frame even though the guard says it would
    have been invisible, *"because a reading of somebody else's guard is not a measurement
    of what it does on this desktop"*.

    **`show_listener is None` is this port's `IJ.getInstance()==null`**, and that is a
    ruling rather than a convenience: `ij1/` reaches the screen only through an installed
    listener, so a tree with none installed is a tree with no instance. Every other
    `open_window` in this port raises a `RuntimeError` there (`text_window.open_window`'s
    sentence), and this one may not, because ij1 wrote the exemption for this class by
    name. The consequence is the one ij1 has: a histogram drawn with no window to put it
    in is still **drawn**, is still the temp current image, and still answers
    `getResultsTable`.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    if macro.is_batch_mode() or show_listener is None:        # ImageWindow.java:146
        WindowManager.set_temp_current_image(window.imp)      # ImageWindow.java:147
        # `Interpreter.addBatchModeImage(imp)` at `:148` is `ij1/macro.py`'s absence;
        # nothing in this port keeps a batch-mode image list.
        return window
    return show_listener(window)


NOT_TRANSCRIBED: dict[str, str] = {}
