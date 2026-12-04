"""TRANSCRIPTION — ij/gui/HistogramPlot.java, the picture `Analyze ▸ Histogram` makes.

383 lines, an `ImagePlus` subclass, and **the whole of what it produces is a 300x246 RGB
canvas it draws into itself.** For [#569](https://github.com/aseeber/PyFiji/issues/569);
findings in `docs/wayfinder/histogram-rows.md`.

    HistogramPlot()                 the canvas, from NewImage.createRGBImage      :39-41
    draw(imp, bins, lo, hi, yMax)   the statistics call, and one dead parameter   :45-71
    draw_stats(imp, stats)          the fields, the fill and the one real entry   :89-107
    _draw_histogram(...)            the layout: bars, bar, captions               :113-146
    _draw_aligned_color_bar(...)    a FloatProcessor ramp through the image's LUT :148-193
    _draw_plot(maxCount, ip)        256 vertical lines and a frame                :205-243
    _draw_log_plot(maxCount, ip)    the same three arms with Math.log             :245-283
    _draw_text(ip, x, y)            six captions at SansSerif PLAIN 12            :285-342
    get_histogram() / get_x_values()  the two public readers                      :355-367
    show()                          one statement, and it is the window           :369-381

**Why this class could not land before #563.** Six of its captions go through
`ImageProcessor.drawString` and the seventh element is a colour bar; until a measured
glyph atlas existed the method had no arithmetic at all. `glyph_pixels.txt`'s own header
names *"12 (HistogramPlot.java:34)"* as one of the four sizes it was measured for, so the
table was built for this row a hundred and eighty tickets before the row used it.

THE `yMax` PARAMETER OF `draw(ImagePlus,int,double,double,int)` IS NEVER READ
============================================================================
`:52` declares it and `:53-70` never mentions it. The only thing that reaches `this.yMax`
is `:94`'s `this.yMax = stats.histYMax`, and `ImageStatistics.histYMax` is written by
exactly one statement on this row — `Histogram.run:76`, which is **inside** the
`stackHistogram || customHistogram` arm:

    stats = new StackStatistics(imp2, nBins, xMin, xMax);
    stats.histYMax = iyMax;                                    // :76
    plot.draw(imp, stats);                                     // :77
    } else
    plot.draw(imp, nBins, xMin, xMax, iyMax);                  // :79

So **the dialog's *Y_max:* field is honoured on one arm of `run:71` and silently dropped
on the other**, and which arm a click takes is decided by `customHistogram` — a predicate
about the *range*, not about the y-axis. Typing `Y_max: 50` on a 16-bit image with
*Use pixel value range* ticked changes nothing and logs nothing; the same number on an
8-bit image clamps the bars. Measured rather than read: `histogram-reference.tsv`'s
`plot` group drives `draw(imp, 256, 0.0, 0.0, 0)` on nine specimens and every one comes
back with `newMaxCount` the modal count, never a y-axis the caller chose.

THE SECOND MODE OF THE HISTOGRAM IS WHAT THE BARS ARE SCALED BY, NOT THE FIRST
=============================================================================
`:124-132` walks the histogram for the largest count **that is not the mode's**, and then

    newMaxCount = histogram[stats.mode];
    if ((newMaxCount>(maxCount2 * 2)) && (maxCount2 != 0))
        newMaxCount = (int)(maxCount2 * 1.5);

— so a histogram with one spike twice as tall as everything else is drawn at 1.5x the
*runner-up* and the spike is clipped by `:216`'s `if (y>HIST_HEIGHT) y = HIST_HEIGHT`.
A flat-field image (one bin holding every pixel, `maxCount2==0`) keeps the real maximum,
because the guard's second conjunct is what stops a divide by a zero that would otherwise
be the scale.

`:136` then puts `histogram[stats.mode]` back, which matters because `getHistogram()`
(`:355-360`) and `HistogramWindow`'s own copy read the same array afterwards —
`drawPlot` does not modify it, so the save/restore pair is the method protecting itself
against a path it no longer takes.

THE COLOUR BAR IS THE IMAGE'S OWN LUT, SAMPLED OVER THE HISTOGRAM'S RANGE
========================================================================
`drawAlignedColorBar:148-193` builds a `FloatProcessor` whose rows are
`xMin + i*(xMax-xMin)/(width-1)`, hands it **the source processor's colour model**, sets
its display range to the source's own `getMin()`/`getMax()` — *not* to the histogram's —
and converts it to RGB. So the strip under the bars is what the image's LUT would paint
for each bin's value at the image's current contrast, and the two ranges can disagree:
`HistogramPlot.draw:69` can be given a narrower histogram range than the display range,
and then the strip shows only part of the ramp.

`:187`'s `ipRamp.convertToRGB()` is `doScaling=true` (`ImageProcessor.java:2500`), so the
conversion is the display range's and the mapping goes through the palette — which is why
`type_converter.convert_to_rgb`'s round trip through the colour model is load-bearing
here and is the identity only on a grey ramp.

All arms of `HistogramPlot` (`rgb`, `limit`, `unscaled`, and `composite`) are transcribed.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import image_processor
from pyfiji.ij1.ij import d2s
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY32, NO_THRESHOLD,
                                   ImagePlus)
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.measurements import AREA, LIMIT, MEAN, MIN_MAX, MODE

#: `:11` — `Prefs.getGuiScale()`, which **ADR 0001 pins at 1.0** and `prefs.load` refuses
#: a profile that sets anything else. Spelled as a float rather than read, because every
#: constant below is `(int)(k*SCALE)` and a reader who sees `20` needs to know which.
SCALE = 1.0                                                   # :11

HIST_WIDTH = int(SCALE * 256)                                 # :12
HIST_HEIGHT = int(SCALE * 128)                                # :13
XMARGIN = int(20 * SCALE)                                     # :14
YMARGIN = int(10 * SCALE)                                     # :15
WIN_WIDTH = HIST_WIDTH + int(44 * SCALE)                      # :16
WIN_HEIGHT = HIST_HEIGHT + int(118 * SCALE)                   # :17
BAR_HEIGHT = int(SCALE * 12)                                  # :18

#: `:19` — the six `rgbMode` values. `-1` is the field's own initial value (`:22`) and is
#: not one of them, which is what `rgbMode<INTENSITY1` at `:57` and `:90` tests.
INTENSITY1, INTENSITY2, RGB, RED, GREEN, BLUE = 0, 1, 2, 3, 4, 5

#: `:20` — `new Color(30,60,120)`, the frame around the bars and the one colour on the
#: canvas that is neither black nor the image's LUT.
FRAME_COLOR = (30, 60, 120)

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

#: `:35` — `new Font("SansSerif", Font.PLAIN, (int)(12*SCALE))`.
FONT_SIZE = int(12 * SCALE)
FONT_STYLE = "PLAIN"


def _deferred():
    """`analyzer`, `color_processor`, `lut` and `new_image`, imported at call time.

    **Not a cycle and not a style**: `ij1/prefs.py:830` raises `PrefsLoadedTooLate` when a
    preference is served from its default before `prefs.load()` runs, and all four of these
    read one at import. `ij1/histogram.py` imports this module, `executer` imports that,
    and `tools/command_survey.pyfiji_tree:2851` loads the preferences **after** importing
    `executer` — so a module-level import here would turn an ordering guarantee
    (`ImageJ.java:160`) into a red instrument two files away. The four are bundled into one
    function so the reason is written once.
    """
    from pyfiji.ij1 import analyzer, color_processor, new_image
    from pyfiji.ij1 import lut as lut_module
    return analyzer, color_processor, lut_module, new_image


class HistogramPlot(ImagePlus):
    """HistogramPlot, HistogramPlot.java:10-383 — *"extends ImagePlus"*, and literally so.

    The object **is** the picture: `:40` gives it a white 300x246 RGB canvas in the
    constructor and every method below draws on that canvas. `Histogram.run:70` builds one,
    `:77` or `:79` draws it and `:80` shows it, which is the whole of the row's tail.

    A subclass here as in ij1, rather than a factory returning an `ImagePlus`: `:371` is
    `new HistogramWindow(this, …)` and the window reads eleven of this object's fields
    back out (`HistogramWindow.java:60-69`), so the identity is part of the interface.
    """

    def __init__(self):
        """`:39-41` — `setImage(NewImage.createRGBImage("Histogram", 300, 246, 1, FILL_WHITE))`.

        ij1 builds a bare `ImagePlus` and then *replaces* it with the new image through
        `setImage`, which copies fourteen fields across (`ImagePlus.java:701-742`). Here the
        new image's planes are handed to `ImagePlus.__init__` instead, because the thing
        being replaced has never been anything: `HistogramPlot()` takes no arguments and the
        no-argument `ImagePlus` constructor leaves every one of those fourteen at its
        default. The observable difference is the image **id** — ij1's object keeps the one
        its own constructor took and PyFiji's keeps the one `create_rgb_image` took — and
        nothing reads this plot's id: `:145` stores the **source** image's.
        """
        new_image = _deferred()[3]
        source = new_image.create_rgb_image("Histogram", WIN_WIDTH, WIN_HEIGHT, 1,
                                            new_image.FILL_WHITE)                 # :40
        super().__init__(source.title, source.planes, source.image_type)
        #: `:22` — and `-1` is not one of the six `INTENSITY1..BLUE`.
        self.rgb_mode = -1                                    # :22
        self.stats = None                                     # :23
        self.stack_histogram = False                          # :24
        self.cal = None                                       # :25
        self.histogram = None                                 # :26
        #: `:27` — `LookUpTable lut`, and the name is `plot_lut` here because
        #: `ImagePlus.lut` is already a property on the base class (`luts[0]`, a
        #: `ij.process.LUT`) and ij1's two fields are different classes with the same
        #: name on the same object. Read by the `imp==null` arm of `drawHistogram` only,
        #: which is `NOT_TRANSCRIBED["unscaled"]`.
        self.plot_lut = None                                  # :27
        self.decimal_places = 0                               # :28
        self.digits = 0                                       # :29
        self.new_max_count = 0                                # :30
        #: `:31` — **never written by this class.** `HistogramWindow`'s *Log* button is the
        #: only writer in the tree, so `drawLogPlot` below is dead on every path that
        #: reaches it from here and is transcribed for the window that will.
        self.log_scale = False                                # :31
        self.y_max = 0                                        # :32
        self.src_image_id = 0                                 # :33
        #: `:34` — `java.awt.Rectangle`, and `HistogramWindow.mouseMoved:237` reads it to
        #: turn a pointer position into a bin. Kept as `(x, y, w, h)`.
        self.frame = None                                     # :34
        self.show_bins = False                                # :36
        self.col1 = self.col2 = 0                             # :37
        self.row1 = self.row2 = self.row3 = self.row4 = self.row5 = 0             # :37

    # -- the two entry points ------------------------------------------------
    def draw(self, imp=None, bins: int = 256, hist_min: float = 0.0,
             hist_max: float = 0.0, y_max: int = 0) -> None:
        """`draw(ImagePlus,int,double,double,int)`, `:52-71` — the statistics call.

        When called with no arguments (from `ImagePlus.update_and_draw()` -> `self.draw()`
        when a `HistogramWindow` wraps a `HistogramPlot`), delegates to `ImagePlus.draw()`.

        **`y_max` is declared and never read.** See the module docstring; it is kept in the
        signature because `Histogram.run:79` passes it and a parameter dropped here would
        make the call site read as if it had been written differently.

        `draw(String,ImagePlus,int)` at `:45-47` is the other overload and is a one-line
        forwarder that **drops its `title`** — `drawHistogram:114` names the plot off
        `imp.getShortTitle()` whatever the caller asked for. Nothing in the tree calls it;
        it is not reproduced, because a method whose first parameter is ignored is a trap
        and ij1's own callers avoid it.
        """
        if imp is None:
            return super().draw()
        analyzer = _deferred()[0]
        limit_to_threshold = (analyzer.get_measurements() & LIMIT) != 0            # :53
        if (_is_threshold(imp)                                # :55
                and imp.lut_update_mode == image_processor.NO_LUT_UPDATE):
            limit_to_threshold = False                        # :56, ignore invisible thresholds
        if _is_rgb(imp) and self.rgb_mode < INTENSITY1:       # :57-58
            self.rgb_mode = INTENSITY1
        if self.rgb_mode in (RED, GREEN, BLUE):               # :59-65
            channel = self.rgb_mode - 2                       # :60
            color_processor = _deferred()[1]
            ch_pixels = color_processor.get_channel(imp.processor(), channel)     # :62
            imp2 = ImagePlus("", ch_pixels.reshape(1, 1, 1, imp.height, imp.width),
                             GRAY8)                           # :63
            imp2.roi = imp.roi                                # :64
            self.stats = imp2.get_statistics(                 # :65
                AREA + MEAN + MODE + MIN_MAX, bins, hist_min, hist_max)
        elif self.rgb_mode == RGB:                            # :66-67
            self.stats = _rgb_histogram(imp, bins, hist_min, hist_max)
        else:
            self.stats = imp.get_statistics(                  # :69
                AREA + MEAN + MODE + MIN_MAX + (LIMIT if limit_to_threshold else 0),
                bins, hist_min, hist_max)
        self.draw_stats(imp, self.stats)                      # :70

    def draw_stats(self, imp, stats) -> None:
        """`draw(ImagePlus,ImageStatistics)`, `:89-107` — the fields, and the fill.

        Named apart from `draw` because Python has no overloading and the two take
        different third arguments; `Histogram.run:77` is the call site, and it is the arm
        that reaches `ImageStatistics.histYMax` with a number in it.

        **`:96` and `:105` are two locals nothing reads.** `limitToThreshold` is recomputed
        and discarded, and `srcIP` is assigned the processor the next line asks for again.
        Both are transcribed as the statements they are — `:97`'s `imp.getMask()` is the
        same shape and is *not* dead, because `ImagePlus.getMask` installs the roi's mask on
        the processor as a side effect and `getStatistics` above has already needed it.
        """
        if _is_rgb(imp) and self.rgb_mode < INTENSITY1:       # :90-91
            self.rgb_mode = INTENSITY1
        self.stack_histogram = bool(stats.stack_statistics)   # :92
        self.stats = stats                                    # :93
        self.y_max = int(stats.hist_y_max)                    # :94
        if imp is not None:
            self.cal = imp.calibration                        # :95
        else:
            from pyfiji.ij1 import calibration
            self.cal = calibration.Calibration()
        # `:96` — `boolean limitToThreshold = …`, assigned and never read.
        # `:97` — `imp.getMask()`, for the side effect on the processor's mask.
        self.histogram = long_histogram(stats)                # :98
        if imp is not None:
            self.plot_lut = _deferred()[2].create_lut(imp)    # :99
            image_type = imp.image_type                       # :100
            fixed_range = image_type in (GRAY8, COLOR_256) or _is_rgb(imp)   # :101
        else:
            fixed_range = True
        # `:102-104` — setColor(white), resetRoi(), fill(). The canvas is already white
        # from `NewImage.FILL_WHITE`, so this repaints it; a second `draw` on the same plot
        # is what it is for, and `HistogramWindow`'s *Live* mode is the caller that makes
        # one.
        ip = image_processor.fill(self.processor(), None,
                                  image_processor.color_value(self.processor(), WHITE))
        # `:105` — `ImageProcessor srcIP = imp.getProcessor();`, assigned and never read.
        self._draw_histogram(imp, ip, fixed_range, stats.hist_min, stats.hist_max)   # :106

    # -- the layout ----------------------------------------------------------
    def _draw_histogram(self, imp, ip: Plane, unused: bool, x_min: float,
                        x_max: float) -> None:
        """`drawHistogram(ImagePlus,ImageProcessor,boolean,double,double)`, `:113-146`.

        The third parameter is `fixedRange` at the call site and `unused` in the signature,
        which is ij1's own name for it — `HistogramWindow.drawHistogram:252` takes the same
        argument and *does* read it (`drawText:445`). One method, forked between two
        classes, and the fork is a parameter one of them forgot.

        **`setTitle` at `:114` is the first of the three statements that fork the two
        bodies**, and it is the one that has no counterpart at all: `HistogramWindow` takes
        its title from the canvas `NewImage.createRGBImage` is given, which is why
        `Analyze ▸ Distribution...` can be called `X Distribution` and this is always
        `Histogram of <short title>`. The other two are `:133`'s `logScale` test, which the
        window widens with `IJ.shiftKeyDown() && !liveMode()`, and `:144`'s two-argument
        `drawText`. `ij1/histogram_window.py`'s own docstring is where the rest of the fork —
        which is **below** this method and is four more sites — is set out.
        """
        if imp is not None:
            self.set_title("Histogram of " + imp.short_title())   # :114
        # `:119-120` are `ip.setColor(Color.black)` and `ip.setLineWidth(1)`, two writes
        # to processor state that `drawPlot` and `drawText` read back. A `Plane` carries
        # neither (ADR 0007), so each method below computes its own colour at the draw and
        # the line width is the `draw_line` default — which is why the two statements have
        # no transcription of their own and are named here instead.
        self.decimal_places = _deferred()[0].get_precision()  # :121
        self.digits = (self.decimal_places                    # :122
                       if self.cal.calibrated() or self.stats.bin_size != 1.0 else 0)
        hist = self.histogram
        mode = int(self.stats.mode)
        save_modal_count = int(hist[mode])                    # :123
        max_count2 = 0                                        # :116
        for i in range(len(hist)):                            # :124-129
            if int(hist[i]) > max_count2 and i != mode:
                max_count2 = int(hist[i])
        self.new_max_count = int(hist[mode])                  # :130
        if self.new_max_count > max_count2 * 2 and max_count2 != 0:               # :131
            self.new_max_count = int(max_count2 * 1.5)        # :132
        if self.log_scale:                                    # :133
            ip = self._draw_log_plot(self.y_max if self.y_max > 0            # :134
                                     else self.new_max_count, ip)
        ip = self._draw_plot(self.y_max if self.y_max > 0 else self.new_max_count, ip)
        hist[mode] = save_modal_count                         # :136
        x = XMARGIN + 1                                       # :137
        y = YMARGIN + HIST_HEIGHT + 2                         # :138
        if imp is None:                                       # :139-140
            ip = draw_unscaled_color_bar(self.plot_lut, ip, x - 1, y,
                                         HIST_WIDTH, BAR_HEIGHT)
        else:
            ip = self._draw_aligned_color_bar(imp, x_min, x_max, ip, x - 1, y,    # :142
                                              HIST_WIDTH, BAR_HEIGHT)
        y += BAR_HEIGHT + int(15 * SCALE)                     # :143
        ip = self._draw_text(ip, x, y)                        # :144
        if imp is not None:
            self.src_image_id = imp.id                        # :145
        self.set_processor(None, ip.pixels, COLOR_RGB)

    def _draw_plot(self, max_count: int, ip: Plane) -> Plane:
        """`drawPlot(long,ImageProcessor)`, `:205-243` — **three arms, and only one of them
        draws every bin.**

            histogram.length==256        one line per bin, at `(int)(i*HIST_WIDTH/256.0)`
            histogram.length<=HIST_WIDTH one line per *column*, sampling the bins
            otherwise                    one line per bin, and only when the count is > 0

        At `SCALE==1.0` the first two are the same picture for a 256-bin histogram — the
        scale is exactly 1.0 and the sampling is the identity — and the third is what a
        32-bit image with more bins than columns takes. The `value>0L` guard on the third is
        the only one of the three that can leave a column unpainted, which is why a wide
        histogram has gaps where a narrow one has a zero-height line.

        `barWidth` is 1 at this scale: `:211-212` widen it only for `SCALE>1`, which ADR
        0001 forbids.
        """
        if max_count == 0:                                    # :206
            max_count = 1
        self.frame = (XMARGIN, YMARGIN, HIST_WIDTH, HIST_HEIGHT)                  # :207
        black = image_processor.color_value(ip, BLACK)
        hist = self.histogram
        bar_width = 1                                         # :210-212
        if len(hist) == 256:                                  # :208
            scale2 = HIST_WIDTH / 256.0                       # :209
            for i in range(256):                              # :213-219
                x = int(i * scale2)
                y = int((float(HIST_HEIGHT) * float(hist[i])) / max_count)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                for j in range(bar_width):
                    ip = image_processor.draw_line(
                        ip, x + j + XMARGIN, YMARGIN + HIST_HEIGHT,
                        x + j + XMARGIN, YMARGIN + HIST_HEIGHT - y, black)
        elif len(hist) <= HIST_WIDTH:                         # :220-227
            for i in range(HIST_WIDTH):
                index = int(i * float(len(hist)) / HIST_WIDTH)
                y = int((float(HIST_HEIGHT) * float(hist[index])) / max_count)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                ip = image_processor.draw_line(ip, i + XMARGIN, YMARGIN + HIST_HEIGHT,
                                               i + XMARGIN, YMARGIN + HIST_HEIGHT - y,
                                               black)
        else:                                                 # :228-239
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
        ip = image_processor.draw_rect(ip, self.frame[0] - 1, self.frame[1],      # :241
                                       self.frame[2] + 2, self.frame[3] + 1,
                                       image_processor.color_value(ip, FRAME_COLOR))
        # `:242` — `ip.setColor(Color.black)`, the state `drawText` would otherwise inherit.
        return ip

    def _draw_log_plot(self, max_count: int, ip: Plane) -> Plane:
        """`drawLogPlot(long,ImageProcessor)`, `:245-283` — the same three arms in grey.

        **Dead from this class** (`log_scale` has no writer here) and transcribed because
        `HistogramWindow`'s *Log* button is the writer that is coming, and because the one
        structural difference is worth having written down: `:247` draws the frame
        **first**, in whatever colour is current, and `:249` then switches to grey — so a
        log plot's frame is black and its bars are grey, where `drawPlot` paints black bars
        and a blue frame. The two are drawn one after the other when the flag is set
        (`:133-135`), so the log bars are overpainted by the linear ones and only the grey
        that stands above them survives.
        """
        self.frame = (XMARGIN, YMARGIN, HIST_WIDTH, HIST_HEIGHT)                  # :246
        ip = image_processor.draw_rect(ip, self.frame[0] - 1, self.frame[1],      # :247
                                       self.frame[2] + 2, self.frame[3] + 1,
                                       image_processor.color_value(ip, BLACK))
        maximum = math.log(max_count)                         # :248
        grey = image_processor.color_value(ip, (128, 128, 128))                   # :249
        hist = self.histogram
        if len(hist) == 256:                                  # :250-261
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
        elif len(hist) <= HIST_WIDTH:                         # :262-269
            for i in range(HIST_WIDTH):
                index = int(i * float(len(hist)) / HIST_WIDTH)
                y = 0 if int(hist[index]) == 0 else int(
                    HIST_HEIGHT * math.log(int(hist[index])) / maximum)
                if y > HIST_HEIGHT:
                    y = HIST_HEIGHT
                ip = image_processor.draw_line(ip, i + XMARGIN, YMARGIN + HIST_HEIGHT,
                                               i + XMARGIN, YMARGIN + HIST_HEIGHT - y,
                                               grey)
        else:                                                 # :270-281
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
        return ip

    def _draw_aligned_color_bar(self, imp, x_min: float, x_max: float, ip: Plane,
                                x: int, y: int, width: int, height: int) -> Plane:
        """`drawAlignedColorBar`, `:148-193` — the LUT strip under the bars.

        `xMin`/`xMax` are the **histogram's** range and `min`/`max` are the **image's**
        display range, and the method uses both: the ramp's values come from the first and
        its contrast from the second. See the module docstring.

        `:169`'s `getNChannels()==1` is what keeps an RGB source out of the colour-model
        arm — its ramp was already built with a `FloatProcessor(width,height)` at `:153`
        and carries the default grey — so the `null` `ipRamp` the `else` at `:161` would
        leave is unreachable.
        """
        plane_source = imp.processor()                        # :149
        ramp_palette = None
        if self.rgb_mode >= INTENSITY1:                       # :152
            from pyfiji.ij1 import composite_image
            if self.rgb_mode == RED:                          # :154-155
                ramp_palette = composite_image.lut_from_color((255, 0, 0)).palette
            elif self.rgb_mode == GREEN:                      # :156-157
                ramp_palette = composite_image.lut_from_color((0, 255, 0)).palette
            elif self.rgb_mode == BLUE:                       # :158-159
                ramp_palette = composite_image.lut_from_color((0, 0, 255)).palette
        ramp = np.empty((height, width), dtype=np.float32)    # :162
        for i in range(width):                                # :163-166
            ramp[:, i] = np.float32(x_min + i * (x_max - x_min) / (width - 1))
        minimum, maximum = plane_source.range()               # :167-168
        if image_processor.get_n_channels(plane_source) == 1:                     # :169
            if imp.composite:                                 # :171
                from pyfiji.ij1 import composite_image
                if (self.stats is not None
                        and self.stats.pixel_count > (plane_source.width
                                                      * plane_source.height)):    # :172
                    cm = composite_image.lut_from_color(WHITE)                    # :173
                    minimum = self.stats.min                                      # :174
                    maximum = self.stats.max                                      # :175
                else:                                                             # :176
                    cm = composite_image.get_channel_lut(imp)                     # :177
            elif not _is_threshold(imp):                      # :178
                cm = imp.get_color_model()                    # :179
            else:                                             # :180
                cm = imp.current_color_model()                # :181
            ramp_plane = Plane(ramp, GRAY32, palette=cm.palette)                  # :182
        else:
            ramp_plane = Plane(ramp, GRAY32, palette=ramp_palette)                # :153-159
        ramp_plane = image_processor.set_min_and_max(ramp_plane, minimum, maximum)   # :184
        # `:186-189` — `ip instanceof ColorProcessor`, and this canvas always is.
        bar = image_processor.convert_to_rgb(ramp_plane)      # :187
        ip = image_processor.insert(ip, bar, x, y)            # :190
        return image_processor.draw_rect(ip, x - 1, y, width + 2, height,         # :192
                                         image_processor.color_value(ip, BLACK))

    def _draw_text(self, ip: Plane, x: int, y: int) -> Plane:
        """`drawText(ImageProcessor,int,int)`, `:285-342` — eight strings at most, six here.

        **The right-hand range label is placed off its own measured width** (`:291`):
        `x + HIST_WIDTH - getWidth(hmax, ip) + 10`, where `getWidth` is
        `ip.getStringWidth(d2s(hmax))` — the larger of Java2D's two rulers
        (`image_processor.get_string_width`). So the one number on this canvas that depends
        on the glyph tables rather than on the arithmetic is the x of `histMax`, and a port
        with the cheaper ruler would put it one pixel off on about half its inputs.

        `:287` is `setAntialiasedText(true)`, which is why these are drawn antialiased at a
        size `ImageProcessor.setFont:1572-1573` would have left binary — that rule is
        `size>=14` and this font is 12.

        **The mode's count is dropped when it is long** (`:331`): `" (" + maxCount + ")"`
        is twelve characters at four digits and thirteen at five, so an image with more
        than 9,999 pixels in its modal bin shows `Mode: 2` with no count at all. The
        multi-modal `*` (`:323-330`) is appended *before* that test, so it can be what
        pushes the string over.
        """
        black = BLACK
        h_min = self.cal.get_c_value(self.stats.hist_min)     # :288
        h_max = self.cal.get_c_value(self.stats.hist_max)     # :289
        ip, _ = image_processor.draw_string(ip, self._d2s(h_min), x - 4, y,        # :290
                                            FONT_SIZE, FONT_STYLE, True, black)
        ip, _ = image_processor.draw_string(                  # :291
            ip, self._d2s(h_max), x + HIST_WIDTH - self._get_width(h_max, ip) + 10, y,
            FONT_SIZE, FONT_STYLE, True, black)
        if self.rgb_mode >= INTENSITY1:                       # :292-306
            # **The seventh caption, and it is centred.** `:293-294` move the pen to the
            # middle of the histogram and one pixel down, `:295` switches the
            # justification and `:305` switches it back — the only `CENTER_JUSTIFY` on
            # this canvas, and the reason `drawString`'s right-of-origin arm matters here
            # (`image_processor.draw_string` carries #563's reading of `:1455` and
            # `:1477`).
            # **`:293-294` assign into the method's own parameters**, and `y` is read
            # again at `:315` — so an RGB histogram's six statistics captions all sit one
            # pixel lower than a grey one's. `x` is not read again, which is why only one
            # of the two assignments is visible in the layout.
            x += HIST_WIDTH // 2                              # :293
            y += 1                                            # :294
            cx, cy = x, y
            # `:296` is `((ColorProcessor)ip).weightedHistogram()` — a cast of the
            # **plot's own canvas**, not of the source image, so the answer is the global
            # conversion weights and not anything about the image being measured.
            # `ColorProcessor.weightedHistogram:1307-1313` also reads a per-instance
            # `weights` array that `setWeightingFactors` writes and nothing on this path
            # sets, which is why `color_processor.weighted()` is the whole of it.
            weighted = _deferred()[1].weighted()              # :296
            if self.rgb_mode == INTENSITY1:                   # :298
                label = "Intensity (weighted)" if weighted else "Intensity (unweighted)"
            elif self.rgb_mode == INTENSITY2:                 # :299
                label = "Intensity (unweighted)" if weighted else "Intensity (weighted)"
            elif self.rgb_mode == RGB:                        # :300
                label = "R+G+B"
            elif self.rgb_mode == RED:                        # :301
                label = "Red"
            elif self.rgb_mode == GREEN:                      # :302
                label = "Green"
            else:                                             # :303
                label = "Blue"
            ip, _ = image_processor.draw_string(
                ip, label, cx, cy, FONT_SIZE, FONT_STYLE, True, black,
                image_processor.CENTER_JUSTIFY)
        bin_width = abs(self.stats.bin_size)                  # :310-311
        self.show_bins = bin_width != 1.0                     # :312
        self.col1 = XMARGIN + 5                               # :313
        self.col2 = XMARGIN + HIST_WIDTH // 2                 # :314
        self.row1 = y + int(25 * SCALE)                       # :315
        if self.show_bins:                                    # :316
            self.row1 -= int(8 * SCALE)
        self.row2 = self.row1 + int(15 * SCALE)               # :317
        self.row3 = self.row2 + int(15 * SCALE)               # :318
        self.row4 = self.row3 + int(15 * SCALE)               # :319
        self.row5 = self.row4 + int(15 * SCALE)               # :320
        count = (self.stats.long_pixel_count if self.stats.long_pixel_count > 0   # :321
                 else self.stats.pixel_count)
        mode_count = " (" + str(int(self.stats.max_count)) + ")"                  # :322
        if self.histogram is not None:                        # :323-330
            mcount = 0
            for i in range(len(self.histogram)):
                if int(self.histogram[i]) == int(self.stats.max_count):
                    mcount += 1
                if mcount > 1:
                    break
            if mcount > 1:
                mode_count += "*"
        if len(mode_count) > 12:                              # :331
            mode_count = ""
        captions = [                                          # :332-337
            ("N: " + str(int(count)), self.col1, self.row1),
            ("Min: " + self._d2s(self.stats.min), self.col2, self.row1),
            ("Mean: " + self._d2s(self.stats.mean), self.col1, self.row2),
            ("Max: " + self._d2s(self.stats.max), self.col2, self.row2),
            ("StdDev: " + self._d2s(self.stats.std_dev), self.col1, self.row3),
            ("Mode: " + self._d2s(self.stats.dmode) + mode_count, self.col2, self.row3),
        ]
        if self.show_bins:                                    # :338-341
            captions.append(("Bins: " + self._d2s(self.stats.n_bins),
                             self.col1, self.row4))
            captions.append(("Bin Width: " + self._d2s(bin_width),
                             self.col2, self.row4))
        for text, cx, cy in captions:
            ip, _ = image_processor.draw_string(ip, text, cx, cy, FONT_SIZE,
                                                FONT_STYLE, True, black)
        return ip

    # -- the two number formatters -------------------------------------------
    def _d2s(self, d: float) -> str:
        """`d2s(double)`, `:344-349` — **this class's own, and not `IJ.d2s`.**

            if ((int)d==d) return IJ.d2s(d, 0);
            else           return IJ.d2s(d, 3, 8);

        Two different methods behind one name, picked by whether the value is integral.
        The test is `(int)d==d`, a **truncating** cast, so it is false for every
        non-integer and true for every integer inside `int` range — and for a value past
        `Integer.MAX_VALUE` the cast saturates and the test is false, which sends a very
        large count down the significant-digits arm.

        The second arm is `IJ.d2s(double,int,int)`, whose zero case is exponential
        (`"0.000E0"`); the first arm is what keeps that out of a caption, because `0.0` is
        integral and goes to `IJ.d2s(0.0, 0)`.
        """
        if _java_int(d) == d:                                 # :345
            return d2s(d, 0)                                  # :346
        return d2s(d, 3, 8)                                   # :348

    def _get_width(self, d: float, ip: Plane) -> int:
        """`getWidth(double,ImageProcessor)`, `:351-353` — `ip.getStringWidth(d2s(d))`.

        `antialiased=True` because `drawText:287` has already set the flag and
        `getStringWidth` reads it through `setupFontMetrics` — the measurement and the
        drawing use the same ruler here, which is **not** true of every caller of
        `drawString` (see `image_processor.draw_string`'s own account of `:1477`).
        """
        return image_processor.get_string_width(ip, self._d2s(d), FONT_SIZE,
                                                FONT_STYLE, True)

    # -- the two public readers ----------------------------------------------
    def get_histogram(self):
        """`getHistogram()`, `:355-360` — the `long[]` narrowed to `int[]`, per entry.

        A plain `(int)` cast with no clamp, where `StackStatistics.copyHistogram` saturates
        at `Integer.MAX_VALUE`. So a bin holding more than 2^31 pixels comes out of
        `stats.getHistogram()` clamped and out of **this** method wrapped, which are two
        different wrong answers to the same question in one class.
        """
        return np.asarray(self.histogram, dtype=np.int64).astype(np.int32)

    def get_x_values(self):
        """`getXValues()`, `:362-367` — `cal.getCValue(histMin + i*binSize)` per bin.

        The x of each bin's **left edge**, calibrated — not its centre, which is what
        `FloatStatistics.getMode:120-133` adds half a bin for. `HistogramPlot.show:378`
        puts this array on the plot as the `XValues` property, which is where the macro
        language's `Plot.getValues()` reads it.
        """
        return np.array([self.cal.get_c_value(self.stats.hist_min
                                              + i * self.stats.bin_size)
                         for i in range(int(self.stats.n_bins))], dtype=np.float64)

    # -- the window ----------------------------------------------------------
    def show(self):
        """`show()`, `:369-381` — an override that shows nothing of its own.

            HistogramWindow hw = new HistogramWindow(this, WindowManager.getImage(srcImageID));
            try {
                ResultsTable rt = hw.getResultsTable();
                int col = rt.getColumnIndex("value");
                float[] xvalues = rt.getColumn(col);
                col = rt.getColumnIndex("count");
                float[] yvalues = rt.getColumn(col);
                setProperty("XValues", xvalues);
                setProperty("YValues", yvalues);
            } catch (Exception e) {}

        **`ImagePlus.show()` is not called**, so none of its machinery runs: the window's
        own constructor is what registers the image, which is `ImageWindow.java:146` — the
        line that names this class by name and keeps it off the screen when there is no
        ImageJ instance.

        **The `catch` is the whole of the bin-width story.** `getResultsTable:508` names
        the column `"bin start"` whenever `binSize!=1.0`, `getColumnIndex` then answers
        `-1`, `getColumn(-1)` throws, and this swallows it — the plot is shown with neither
        property and nothing is logged. `command-effects.tsv:356` recorded it from the
        outside months before the class was read: `img.prop=2:03bf2225` on the 8-bit
        specimen and `img.prop=0:e3b0c442` on the 16-bit one.
        """
        from pyfiji.ij1 import histogram_window
        from pyfiji.ij1.window_manager import WindowManager

        hw = histogram_window.open_window(                    # :371
            self, WindowManager.get_image(self.src_image_id))
        try:                                                  # :372
            rt = hw.get_results_table()                       # :373
            col = rt.get_column_index("value")                # :374
            xvalues = rt.get_column(col)                      # :375
            col = rt.get_column_index("count")                # :376
            yvalues = rt.get_column(col)                      # :377
            self.set_property("XValues", xvalues)             # :378
            self.set_property("YValues", yvalues)             # :379
        except Exception:                                     # :380
            pass
        return hw


def _java_int(d: float) -> int:
    """Java's `(int)` cast of a double — truncation toward zero, saturating at the ends.

    `_d2s` is the only caller and `(int)d==d` is the only use, so the saturation matters
    for one thing: a count past `Integer.MAX_VALUE` is never *equal* to its cast and takes
    the significant-digits arm.
    """
    if d != d or d in (float("inf"), float("-inf")):
        return 0 if d != d else (2147483647 if d > 0 else -2147483648)
    truncated = math.trunc(d)
    if truncated > 2147483647:
        return 2147483647
    if truncated < -2147483648:
        return -2147483648
    return int(truncated)


def _is_rgb(imp) -> bool:
    """`ImagePlus.isRGB()` (`ImagePlus.java:3535-3537`) — `ij1/histogram.py`'s function.

    Imported inside the call because `ij1/histogram.py` imports this module at load: the
    plugin owns the reading (its docstring is where the `ip!=null` conjunct is argued) and
    this class is one of its two callers, so the cycle is real and the deferral is the
    repo's usual answer to one.
    """
    if imp is None:
        return False
    from pyfiji.ij1 import histogram
    return histogram.is_rgb(imp)


def _rgb_histogram(imp, bins: int, hist_min: float, hist_max: float):
    """`RGBHistogram(ImagePlus,int,double,double)`, `HistogramPlot.java:73-86`."""
    color_processor = _deferred()[1]
    plane = imp.processor()                                   # :74
    rect = imp.roi.bounds_rect() if imp.roi is not None else None
    cropped = image_processor.crop(plane, rect)               # :75
    r, g, b = color_processor.get_rgb(cropped)                # :80-82
    ip2_pixels = np.concatenate([r, g, b], axis=1)            # :78-83
    h, w3 = ip2_pixels.shape
    imp2 = ImagePlus("imp2", ip2_pixels.reshape(1, 1, 1, h, w3), GRAY8)           # :84
    return imp2.get_statistics(AREA + MEAN + MODE + MIN_MAX,  # :85
                               bins, hist_min, hist_max)


def draw_unscaled_color_bar(plot_lut, ip: Plane, x: int, y: int,
                            width: int, height: int) -> Plane:
    """`LookUpTable.drawUnscaledColorBar`, `LookUpTable.java:96-116`."""
    if ip.image_type == COLOR_RGB:                            # :98-99
        bar_pixels = np.zeros((height, width), dtype=np.uint32)
        if plot_lut is None or len(plot_lut.palette) == 0:    # :102-106
            n = min(256, width)
            cols = np.arange(n, dtype=np.uint32)
            bar_pixels[:, :n] = (np.uint32(0xFF000000)
                                 | (cols << 16) | (cols << 8) | cols)
        else:                                                 # :107-112
            pal = plot_lut.palette
            n = min(len(pal), width)
            cols = (np.uint32(0xFF000000)
                    | (pal[:n, 0].astype(np.uint32) << 16)
                    | (pal[:n, 1].astype(np.uint32) << 8)
                    | pal[:n, 2].astype(np.uint32))
            bar_pixels[:, :n] = cols
        bar = Plane(bar_pixels, COLOR_RGB)
    else:                                                     # :100-101
        bar_pixels = np.zeros((height, width), dtype=np.uint8)
        n = min(256 if plot_lut is None or len(plot_lut.palette) == 0
                else len(plot_lut.palette), width)
        bar_pixels[:, :n] = np.arange(n, dtype=np.uint8)
        bar = Plane(bar_pixels, GRAY8)
    ip = image_processor.insert(ip, bar, x + 1, y)            # :113
    return image_processor.draw_rect(ip, x, y, width + 2, height,                 # :114-115
                                     image_processor.color_value(ip, BLACK))


def _is_threshold(imp) -> bool:
    """`ImageProcessor.isThreshold()` read off the `ImagePlus`, because a `Plane` has none."""
    return getattr(imp, "min_threshold", NO_THRESHOLD) != NO_THRESHOLD


def long_histogram(stats):
    """`ImageStatistics.getHistogram()`, `ImageStatistics.java:308-317`.

        if (longHistogram!=null) return longHistogram;
        else { long[] hist = new long[histogram.length]; … return hist; }

    **Which array it is decides which `length` every arm of `drawPlot` branches on**, and
    the two can differ: `StackStatistics` fills `longHistogram` with `nBins` entries and
    `ShortStatistics` fills `histogram` with `nBins` while leaving `histogram16` at 65536.
    A copy, because `drawHistogram:123` writes into it and `:136` writes back.

    **Public, and with two callers in two modules as of
    [#598](https://github.com/aseeber/PyFiji/issues/598)**: `HistogramWindow.showHistogram:165`
    makes the same call for the same reason, and ij1 shares `ImageStatistics.getHistogram`
    between the two classes rather than duplicating it the way it duplicates everything below
    `drawHistogram`. Named here rather than moved to `ij1/image_statistics.py` because that
    module already has a `get_histogram(plane, …)` which is `ImageProcessor`'s and not
    `ImageStatistics`', and two functions of that name one file apart would be the trap this
    one is written to avoid.
    """
    if stats.long_histogram is not None:
        return np.array(stats.long_histogram, dtype=np.int64)
    return np.array(stats.histogram, dtype=np.int64)


# ---------------------------------------------------------------------------
# Refusals
# ---------------------------------------------------------------------------

#: All arms of `HistogramPlot` are built; `NOT_TRANSCRIBED` is empty.
NOT_TRANSCRIBED: dict[str, str] = {}
