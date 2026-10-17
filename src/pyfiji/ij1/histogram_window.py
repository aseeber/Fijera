"""TRANSCRIPTION — ij/gui/HistogramWindow.java, the frame `HistogramPlot` is shown in.

727 lines, *"an extended ImageWindow that displays histograms"*, and the half this port
needs is small: `Analyze ▸ Histogram` reaches it through **one** of its seven constructors
(`:57-71`), and that one draws nothing — the plot has already drawn itself. For
[#569](https://github.com/aseeber/PyFiji/issues/569); findings in
`docs/wayfinder/histogram-rows.md`.

    HistogramWindow(plot, srcImp)   the eleven fields it copies, then setup        :57-71
    setup(imp)                      five buttons, two labels, pack                 :193-227
    get_results_table()             the column heading the macro language reads    :502-524
    open_window(plot, srcImp)       the seam `ij1/` reaches the screen through     not ij1's

**THE CLASS IS A SECOND COPY OF THE PLOT, NOT A VIEW ONTO IT.** `:60-69` copies eleven of
`HistogramPlot`'s fields into fields of its own, and `:248-284`'s `drawHistogram` is
`HistogramPlot.java:113-146` written again. The two bodies agree everywhere but three
statements — `:271`'s `IJ.shiftKeyDown() && !liveMode()` disjunct on the log arm, `:282`'s
`drawText(ip, x, y, fixedRange)` taking the parameter the plot's own version declares and
ignores, and the `digits` the window computes for itself. So a *redraw* (the `Live` button,
a `Log` toggle, a new slice) is a different method from the first draw, and the port needs
only the first until a button is wired.

THE SIX OTHER CONSTRUCTORS ARE WHERE THE DRAWING WOULD HAVE BEEN
================================================================
`:75`, `:82`, `:90`, `:96` and `:103` each build their own white canvas with
`NewImage.createRGBImage` and then call `showHistogram`, which is `HistogramPlot.draw` one
class over. They are the **public API** — `ij.plugin.Distribution:117` takes `:103`'s and
`ij.plugin.frame.ContrastAdjuster` takes another — and `Analyze ▸ Histogram` takes none of
them, because `HistogramPlot.show:371` hands over a plot that is already drawn. Named in
`NOT_TRANSCRIBED["show_histogram"]` rather than built, because the second row this class
gates (`Analyze ▸ Distribution...`) is what will need them and it needs
`ij.plugin.Distribution`'s own tail first.

`list==null` AT `:70` IS A CONSTRUCTOR GUARD THAT CAN NEVER BE FALSE
====================================================================
`list` is a `protected Button` field with no initialiser, so it is null on every freshly
constructed window and `setup(srcImp)` always runs. It reads as a re-entrancy guard and it
is in a constructor; the only path that could have made it non-null is `setup()` itself.
Transcribed as the unconditional call it is, with the test named here instead — because a
reader who finds `if (list==null)` in the source and no `if` here is owed the reason.

THE BUTTON ROW IS DECIDED BY THE **SOURCE** IMAGE, NOT BY THE PLOT
==================================================================
`setup:194` is `imp.isRGB()` on the image the histogram was taken *of*, and `:208` and
`:213` gate `Live` and `RGB` on `!stackHistogram`. So the window under a histogram of an
RGB image has five buttons and a 1-pixel gap where a grey one has four and a 5-pixel gap
(`:196`), and a *stack* histogram of anything has three — there is nothing to follow live
and no channel to switch to. `button_labels` below is that derivation and it is the only
part of `setup` that is arithmetic; the widgets are `ui/histogram_window.py`'s.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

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

#: `ij1/text_window.show_listener`'s contract: `(plot, src_imp) -> HistogramWindow`,
#: installed by `ui/main_window.MainWindow.__init__`. `ij1/` may not import Qt (ADR 0002)
#: and `Executer` runs a row on a thread Qt forbids building widgets on (ADR 0009).
#:
#: **A listener of its own rather than `image_plus.show_listener`**, and the reason is
#: ij1's: `HistogramPlot.show:369-381` overrides `ImagePlus.show()` and never calls it, so
#: no part of `ImagePlus.show`'s machinery runs on this path. Routing the plot through the
#: generic seam would have run it, and `ui/main_window.open_image`'s window-class fork
#: would then have had to learn an `ij1` class name to undo it.
show_listener = None


def reset() -> None:
    """Put `nBins` back where class load leaves it.

    Not ij1's — `histogram.reset`'s contract, and the same reason: a class loaded once has
    no reset and a test suite needs one. `histogram.reset` calls this rather than writing
    the name itself, so there is one writer outside `showDialog`.
    """
    global n_bins
    n_bins = 256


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


class HistogramWindow:
    """HistogramWindow, HistogramWindow.java:17-727 — *"extends ImageWindow"*.

    **The frame is not here.** `ij1/image_window.py` carries ij1's `ImageWindow` geometry
    and `ui/image_window.py` is the window a user sees; this class is the eleven fields
    `:60-69` copies and the two methods above them that a port of `Analyze ▸ Histogram`
    reaches. `ui/histogram_window.HistogramWindow` is the Qt subclass and holds a reference
    to one of these, which is the split ADR 0002 forces and `ij1/text_window.py` already
    has for a window that *is* a frame in ij1.
    """

    def __init__(self, plot, src_imp):
        """`HistogramWindow(HistogramPlot, ImagePlus)`, `:57-71`.

        `super(plot)` is `ImageWindow(ImagePlus)` and is what puts the plot on the screen —
        here that is the caller's job (`open_window`), because the frame is Qt's.

        **`srcImp` can be null and `:58` does not guard it.** `HistogramPlot.show:371`
        passes `WindowManager.getImage(srcImageID)`, which answers null for a source image
        the user has closed between the draw and the show; ij1 then throws inside the
        constructor and the plot is never shown. Reproduced rather than repaired —
        `src_image_id` is read off whatever is handed over and `None` raises the same way.
        """
        self.imp = plot                                       # super(plot)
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
        #: **`digits` is not copied** (`:36`'s field default of 0 survives the
        #: constructor), which is the one divergence from the plot that a committed cell
        #: records: `get_results_table:504` tests `digits==0` and sets it from the
        #: precision, so the table's own precision is decided here and not by the plot's
        #: `drawHistogram:122`. Two fields, one name, two values.
        self.digits = 0                                       # :36
        self.stack_histogram = bool(plot.stack_histogram)
        self.labels = button_labels(_is_rgb(src_imp), self.stack_histogram)      # :70
        self.gap = button_gap(_is_rgb(src_imp))

    def get_results_table(self) -> ResultsTable:
        """`getResultsTable()`, `:502-524` — and `:508` is the whole of its consequence.

            String vheading = stats.binSize==1.0?"value":"bin start";

        `HistogramPlot.show:374` asks for `"value"` and nothing else, so **a histogram
        whose bins are not exactly one unit wide gives the macro language neither
        `XValues` nor `YValues`** and logs nothing. A 16-bit image is the common case:
        256 bins over a 5,536-wide display range is 21.625 per bin.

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
        `Histogram of s`.
        """
        rt = self.get_results_table()                         # :527
        rt.show(self.imp.title)                               # :528

    def action_performed(self, label: str):
        """`actionPerformed(ActionEvent)`, `:436-466` — five buttons, one of them wired.

        `List` runs. The other four raise by their own names rather than the panel's,
        because they are four different absences: `Copy` wants the **system** clipboard,
        `Log` is one field and a redraw through the window's duplicate of the drawing,
        `Live` is a background thread, and `RGB` is `rgbMode` cycling through four modes
        this port does not draw.
        """
        if label == "List":                                   # :438-439
            return self.show_list()
        _refuse({"Copy": "copy", "Log": "log",
                 "Live": "live", "RGB": "rgb"}.get(label, "copy"))


def _is_rgb(imp) -> bool:
    """`imp.isRGB()` on a possibly-null source, `setup:194`.

    ij1 would throw on null one statement earlier (`:58`); this is the same read made
    defensively only so the message a caller gets names the constructor's line.
    """
    from pyfiji.ij1 import histogram
    return histogram.is_rgb(imp)


def open_window(plot, src_imp):
    """`new HistogramWindow(plot, srcImp)` — the seam `HistogramPlot.show:371` reaches,
    **and `ImageWindow.java:146` is why it does not raise when the seam is unset.**

        if (Interpreter.isBatchMode() || (IJ.getInstance()==null && this instanceof HistogramWindow))
            { WindowManager.setTempCurrentImage(imp); Interpreter.addBatchModeImage(imp); }
        else { … show(); }

    That is a branch in `ImageWindow`'s constructor **naming this one class**: a
    `HistogramWindow` built with no ImageJ instance goes to the batch table instead of on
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
        window = HistogramWindow(plot, src_imp)               # :57-71
        WindowManager.set_temp_current_image(plot)            # ImageWindow.java:147
        # `Interpreter.addBatchModeImage(imp)` at `:148` is `ij1/macro.py`'s absence;
        # nothing in this port keeps a batch-mode image list.
        return window
    return show_listener(plot, src_imp)                       # :371


def _refuse(key: str):
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


# ---------------------------------------------------------------------------
# Refusals
# ---------------------------------------------------------------------------

#: Five sites, and **no `MENU_ROWS`**: this module backs no menu row. `ij1/histogram.py`'s
#: row runs, so none of these may name a mechanism — `tests/test_surface_plotter.py`'s rule
#: for a named absence inside a running row.
#:
#: **There were six, and `claim_audit --check` deleted one on its first run over this
#: file.** The `List` button's sentence said it wanted `ij.text.TextWindow` through
#: `ResultsTable.show`; `ij1/text_window.py` transcribes that class and
#: [#493](https://github.com/aseeber/PyFiji/issues/493) built that method, so the sentence
#: was false the moment it was written. `show_list` above is the two statements it was
#: standing in front of. The rule the tool enforces — *a row cannot be waiting on a
#: mechanism PyFiji has already built* — caught a refusal that had never been true, which
#: is the cheapest moment a wrong sentence can be caught.
NOT_TRANSCRIBED: dict[str, str] = {
    "show_histogram": (
        "the six public constructors and showHistogram (HistogramWindow.java:75-191), "
        "which build their own canvas with NewImage.createRGBImage and then draw into it. "
        "Analyze > Histogram takes none of them -- HistogramPlot.show:371 hands over a "
        "plot that has already drawn itself -- and the caller that does is "
        "ij.plugin.Distribution:117, whose own tail is ij1/distribution.py's refusal"),
    "copy": (
        "the Copy button (HistogramWindow.java:440-441), which is copyToClipboard:531-547: "
        "a tab-separated value/count pair per bin onto the SYSTEM clipboard through "
        "getToolkit().getSystemClipboard(), not ij1's internal one. ij1/clipboard.py "
        "carries the distinction"),
    "log": (
        "the Log button (HistogramWindow.java:442-445), which flips logScale and redraws "
        "through drawHistogram:248-284 -- the window's own second copy of "
        "HistogramPlot.drawHistogram, three statements different from it"),
    "live": (
        "the Live button (HistogramWindow.java:446-447), which is enableLiveMode:646-661 "
        "and a background Thread (:35) that re-measures the source image whenever it "
        "changes. It is the one control that makes this window an ImageListener and a "
        "RoiListener (:17-18), and ADR 0009 is where a thread that outlives a row belongs"),
    "rgb": (
        "the RGB button (HistogramWindow.java:448-449), which cycles rgbMode through "
        "INTENSITY1, INTENSITY2, RGB, RED, GREEN and BLUE and redraws. "
        "histogram_plot.NOT_TRANSCRIBED['rgb'] is the drawing half; this is the control "
        "that reaches it"),
}
