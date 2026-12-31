"""TRANSCRIPTION — ij/process/ImageStatistics.java and four of its five subclasses.

`ByteStatistics`, `ShortStatistics`, `FloatStatistics`, `ColorStatistics` and
`StackStatistics`, restricted to **the measurement options `MIN_MAX`, `MODE` and `CENTROID`
reach** plus everything the four constructors do unconditionally. Findings:
`docs/wayfinder/contrast-enhancer-rows.md`
([#358](https://github.com/aseeber/PyFiji/issues/358)) and
`docs/wayfinder/measure-overlay.md`
([#518](https://github.com/aseeber/PyFiji/issues/518)).

THIS CLASS WAS NAMED BY FIVE MODULES BEFORE IT WAS WRITTEN, AND NONE OF THEM COULD BUILD IT
===========================================================================================

`ij.process.ImageStatistics` is the second gate behind `Analyze ▸ Measure`
(`analyzer.py:52-54`), the statistics half of `Remove Outliers...`'s slider bound
(`rank_filters.py:169-171`), the `MEAN` that `ij.plugin.FFT`'s `pad` fills with
(`fft.py:85-95`), the `ip.getStatistics()` that is *"nowhere on this path"* for a byte
processor (`byte_processor.py:143`), and the *"not a transcription of `StackStatistics` and
not a stand-in for one"* that `image_converter._stack_extremes` says of itself
(`image_converter.py:287-330`). Each of those five is a reading of what the class would
cost, taken from a caller.

**What the class actually costs depends entirely on the option word**, and the word this
ticket needs is one bit. `ContrastEnhancer` calls
`ImageStatistics.getStatistics(ip, MIN_MAX, null)` twice (`ContrastEnhancer.java:112`,
`:119`) and reads exactly seven fields off the result — `histogram`, `histogram16`,
`pixelCount`, `histMin`, `histMax`, `binSize` and `nBins` — plus `min`/`max` through
`ip.getStats()` in `equalize` (`:284`). Everything behind `ELLIPSE`,
`SHAPE_DESCRIPTORS`, `CENTROID`, `CENTER_OF_MASS`, `SKEWNESS`, `KURTOSIS`, `MEDIAN` and
`AREA_FRACTION` is a separate method per subclass and none of it is on this
path, so it is **named below rather than stubbed**. That is the difference between the
class and the option word, and it is why five readings from callers all over-priced it.

**`CENTROID` has since been bought on its own and that is the reading arriving a second
time** ([#518](https://github.com/aseeber/PyFiji/issues/518)). A sixth caller wanted exactly
one of those eight bits — `OverlayCommands.measure:81` is
`ImageStatistics.getStatistics(ip, Measurements.CENTROID, null)` — and what the bit cost was
four overrides of one method whose arithmetic is a coordinate sum, against the seven that
still wait on the headings. The option word is the price and the class never was; the
difference is now measured twice rather than argued once.

`LIMIT` was in that list and is no longer, on one of the two paths.
[#392](https://github.com/aseeber/PyFiji/issues/392) built `Image ▸ Stacks ▸ Statistics`,
whose plugin sets the bit itself (`Stack_Statistics.java:15`), and found that the three
`StackStatistics` methods are handed an `ImagePlus` where the four subclass constructors are
handed a processor — so the stack path can read `ip.isThreshold()` and the plane path cannot.
`_limit_to_threshold` is the seam, and `NOT_TRANSCRIBED["limit"]` is now a sentence about
`Plane` rather than about the bit.

THE FOUR SUBCLASSES AGREE ABOUT ALMOST NOTHING
==============================================

There is no shared histogram and no shared binning. Reading them as one method with four
pixel types is the way to get every field wrong at once:

    ByteStatistics      256 bins, one per grey level. `histMin`/`histMax` are pinned at
    (`:16-56`)          **0 and 255** by `getRawStatistics` (`ImageStatistics.java:140-141`)
                        whatever the pixels are, `binSize` stays at its field default of
                        1.0, and `histogram16` is null. `mode` and `dmode` both come out
                        of the same scan.
    ShortStatistics     **two** histograms. `histogram16` is the raw one — and it is
    (`:18-64`)          `getHistogram2()`'s `max+1` array rather than 65536 whenever the
                        roi is under 250000 pixels (`:36-37`), so its *length* is a
                        function of the brightest pixel. `histogram` is 256 bins over
                        `histMin..histMax`, which are the data's own extremes, and
                        `binSize` is `(histMax-histMin+1)/nBins`.
    FloatStatistics     256 bins, and `binSize` is `(histMax-histMin)/nBins` — **no
    (`:18-47`)          `+1`**, which is the one place the four formulas differ by a term
                        rather than by a constant. Three float values are outside the
                        scan altogether: NaN fails `v>=minThreshold` and both infinities
                        fail `v<=maxThreshold` (`:69`, `:101`).
    ColorStatistics     256 bins of `ColorProcessor.getHistogram()`, which is a histogram
    (`:17-36`)          of the **weighted brightness** `(int)(r*rw+g*gw+b*bw+0.5)`
                        (`ColorProcessor.java:1272`) and not of any one channel. Then
                        `getRawStatistics(0,255)`, so it is Byte's arithmetic over a
                        derived quantity.

`docs/wayfinder/contrast-enhancer-rows.md` §2 has the measured table, twelve specimens
against ij1's own answer for all of it.

`mode` IS 0 ON A 16-BIT IMAGE AND `dmode` IS NOT, AND THAT IS ij1'S OWN SHADOWING
=================================================================================

`ShortStatistics.getStatistics` declares `int maxCount = 0;` at `:99`, which **shadows the
inherited field**, and then writes `dmode = i` inside the loop guarded on that local
(`:103-106`). So on the `MIN_MAX` path, where `getMode()` is never called (`:46-47` needs
the `MODE` bit):

  * `this.maxCount` stays 0,
  * `mode` stays 0 — it is an `int` field nothing on this path assigns,
  * `dmode` holds the **raw pixel value** of the modal bin, not a bin index.

Measured on `narrow16`: `mode=0`, `dmode=60040`. The same image through
`StackStatistics` comes back `mode=249`, `dmode=60039.87890625`, because
`get16BitStatistics` (`StackStatistics.java:294-326`) calls `getMode(null)` and *that* one
returns `histMin+mode*binSize`. Two spellings of the mode over one image, differing by a
whole bin's worth, and a transcription that unified them would be wrong in both places.

WHAT IS PARAMETERISED BECAUSE `Plane` HAS NO ROI
================================================

ADR 0007's `Plane` carries no roi, no mask and no threshold (`image_processor.py:14-18`),
and every method here reads all three off the processor. So `rect` and `mask` are
**arguments** — `image_processor.set_roi`'s arrangement, and `set_roi`/`set_roi_mask` are
what clip them. `ip.getMinThreshold()` has no parameter at all: it is only read under the
`LIMIT` bit, which is one of the named absences below.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **Every option but `MIN_MAX`, `MODE` and `CENTROID`.** `fitEllipse`,
    `calculateMoments`, `calculateMedian`, `calculateAreaFraction` and
    `saveThreshold`/`getCalibratedStatistics`/`getCalibratedMinAndMax` are a method per
    subclass and are what `Analyze ▸ Measure` will need; `NOT_TRANSCRIBED` below names
    them as one mechanism, because they arrive together with the results table that reads
    them (`analyzer.py`'s `NOT_TRANSCRIBED["measure"]` is the floor under that).
    `getCentroid` was the eighth name in that sentence until #518 built it, and its four
    overrides are the section above `stack_statistics`.
  * ~~**`ij.measure.Calibration`'s `cTable`.**~~ Transcribed across `ByteStatistics`,
    `ShortStatistics`, `ImageStatistics`, and `StackStatistics` (`NOT_TRANSCRIBED` is
    empty).
  * **`IntProcessor`.** `ColorStatistics` has a whole second arm for it
    (`ColorStatistics.java:19-22`), and PyFiji has no `IntProcessor`: `image_plus.DTYPE`
    has no 32-bit-integer image type, so there is no plane that could reach it.
  * **`longHistogram`'s two public readers**, `ImageStatistics.histogram()` (`:296`,
    returning `double[]`) and `ImageStatistics.getHistogram()` (`:308`, returning
    `long[]`). Nothing here calls either, and the second one's name is worth being exact
    about: it is **not** the method this module transcribes as `get_histogram` below —
    that is `ImageProcessor.getHistogram()`, four different overrides on the processor
    (`ByteProcessor.java:1136` and its three siblings). Two classes, one method name,
    different return types and different jobs. The `long[]` accumulator itself *is*
    transcribed, because `StackStatistics` needs it and `copyHistogram`'s
    `Integer.MAX_VALUE` clamp is a real behaviour on a large stack.

    ij1's own field comment at `:8` says *"Use the hIstogram() method"* and no such method
    exists — the reader is `histogram()`. A stale name in a javadoc, left as found.
  * ~~**`histYMax`**~~ is carried as of
    [#569](https://github.com/aseeber/PyFiji/issues/569), which built
    `ij.gui.HistogramPlot`; **`stackStatistics`'s readers, `xstart`/`ystart`** are still
    fields for `ij.plugin.filter.ParticleAnalyzer`'s *Record starts*, which PyFiji does
    not reach. `stack_statistics` sets its own flag because `StackStatistics.java:21`
    does and a reader would otherwise have to guess.
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1 import shortfall
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, NO_THRESHOLD
from pyfiji.ij1.measurements import (
    AREA_FRACTION,
    CENTER_OF_MASS,
    CENTROID,
    ELLIPSE,
    KURTOSIS,
    LIMIT,
    MEDIAN,
    MIN_MAX,
    MODE,
    SHAPE_DESCRIPTORS,
    SKEWNESS,
)

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: **The base class and not a subclass of it** — `rank_filters`' ruling, for its reason:
#: `tests/test_refusal_hierarchy.py` keeps a closed list of the modules that narrow the
#: sentence, and nothing catches a statistics refusal specifically.
NotTranscribed = shortfall.NotTranscribed

#: `Float.MAX_VALUE`, which is `FloatStatistics`' unlimited threshold pair
#: (`FloatStatistics.java:26-27`) and is what excludes both infinities and NaN from the
#: scan. Spelled as the float32 maximum rather than as `inf`, because that is the whole
#: mechanism: `+inf <= 3.4028235e38` is false.
FLOAT_MAX = float(np.finfo(np.float32).max)

#: The options this module implements. Everything else is one named mechanism, because the
#: methods behind those bits arrive together with the results table that reads them.
#:
#: **`CENTROID` joined them with
#: [#518](https://github.com/aseeber/PyFiji/issues/518)** and it is the first of the eight
#: shape and moment bits to be paid. It is paid alone rather than with the other seven
#: because it is the only one of the eight a row waits on: `OverlayCommands.measure:81` asks
#: for `Measurements.CENTROID` and nothing else, and `:83` spends the answer on a
#: containment test that decides whether `Image ▸ Overlay ▸ Measure Overlay` measures a given
#: element at all. The seven that stay are still one sentence (`NOT_TRANSCRIBED["options"]`),
#: because they still arrive together with the headings that name their columns.
IMPLEMENTED = (
    MIN_MAX | MODE | CENTROID | ELLIPSE | SHAPE_DESCRIPTORS
    | CENTER_OF_MASS | SKEWNESS | KURTOSIS | MEDIAN | AREA_FRACTION
    | LIMIT
)

NOT_TRANSCRIBED = {}


def _div(numerator: float, denominator: float) -> float:
    """Java's `double` division, which does not raise on a zero divisor.

    Reachable with an empty roi: `mean = sum/longPixelCount` (`ImageStatistics.java:136`)
    runs whether or not the scan counted a pixel, and `0.0/0.0` is `NaN` in Java where it
    is a `ZeroDivisionError` here. `calculateStdDev`'s `stdDev/(n-1.0)` (`:148`) is the
    same hazard at `n == 1`, which is reachable from a one-pixel selection.
    """
    if denominator == 0.0:
        if numerator == 0.0 or numerator != numerator:
            return math.nan
        return math.inf if numerator > 0 else -math.inf
    return numerator / denominator


class ImageStatistics:
    """The fields of `ij.process.ImageStatistics` that the four paths here fill.

    Mutable and built by a constructor, as ij1's is — the four `_*_statistics` functions
    below are those constructors and this is the object they write into. The field names
    are ij1's, snake-cased, and the two that are *not* renamed are `min` and `max`,
    because `smin`/`smax` in the reference table is a column name and not this class's
    vocabulary.

    `histogram16` is `None` for every type but 16-bit, and `nBins`/`binSize` keep the
    **field defaults** 256 and 1.0 on the byte and colour paths — nothing there assigns
    them, which is why an 8-bit image's `binSize` is 1.0 rather than a computed value.
    """

    def __init__(self, plane, cal=None, rect=None):
        #: `:9`, the binned histogram. 256 entries on every path here.
        self.histogram: np.ndarray | None = None
        #: `:43`, *"Bin width 1 histogram of 16-bit images"* — and `None` otherwise.
        self.histogram16: np.ndarray | None = None
        #: `:45`, the `long[]` accumulator `StackStatistics` sums into.
        self.long_histogram: np.ndarray | None = None
        self.pixel_count = 0                            # :12
        self.long_pixel_count = 0                       # :14
        self.mode = 0                                   # :19
        self.dmode = 0.0                                # :17
        self.area = 0.0                                 # :21
        self.min = 0.0                                  # :22
        self.max = 0.0                                  # :23
        self.mean = 0.0                                 # :24
        self.median = 0.0                               # :25
        self.std_dev = 0.0                              # :26
        self.umean = 0.0                                # :35
        #: `:32-33`, ij1's *"Initial values of the wand"* — written by
        #: `ParticleAnalyzer.analyzeParticle:933` and read by its `saveResults:973-974`,
        #: which is the `Record starts` checkbox. No constructor here fills them, exactly
        #: as none of ij1's four does: they are a channel from the scan to the table and
        #: not a statistic. [#564](https://github.com/aseeber/PyFiji/issues/564).
        self.xstart = 0                                 # :32
        self.ystart = 0                                 # :33
        #: `:29-30`, and the one pair of fields outside `MIN_MAX|MODE` this module fills.
        #: `getCentroid` is the only writer here; `fitEllipse` writes them too (`:248-249`)
        #: and is one of the seven options still named below.
        self.x_centroid = 0.0                           # :29
        self.y_centroid = 0.0                           # :30
        self.x_center_of_mass = 0.0                     # :31
        self.y_center_of_mass = 0.0                     # :32
        self.skewness = 0.0                             # :47
        self.kurtosis = 0.0                             # :48
        self.major = 0.0                                # :39
        self.minor = 0.0                                # :40
        self.angle = 0.0                                # :41
        self.area_fraction = 0.0                        # :50
        self.ef = None                                  # :67
        self.lower_threshold = math.nan                 # :52
        self.upper_threshold = math.nan                 # :54
        self.hist_min = 0.0                             # :55
        self.hist_max = 0.0                             # :56
        self.max_count = 0                              # :58
        self.n_bins = 256                               # :59, a field default
        self.bin_size = 1.0                             # :60, a field default
        #: `:50`, *"Used by HistogramWindow"* — set by `StackStatistics` and by nothing
        #: else, so it is how a caller tells the two apart.
        self.stack_statistics = False
        #: `:52`, *"Maximum of the histogram"* — and **no constructor in ij1 writes it.**
        #: `Histogram.run:76` and `ParticleAnalyzer.analyzeParticle` assign it from
        #: outside, and `HistogramPlot.draw:94` reads it straight back into the plot's own
        #: `yMax`, so the field is a channel from a dialog field to a y-axis and never a
        #: measurement. [#569](https://github.com/aseeber/PyFiji/issues/569); the header's
        #: *"fields for ij.gui.HistogramWindow … which PyFiji has"* list is one shorter.
        self.hist_y_max = 0                             # :52
        self.width = 0
        self.height = 0
        self.roi_x = 0.0
        self.roi_y = 0.0
        self.roi_width = 0.0
        self.roi_height = 0.0
        #: `pw`/`ph`, the pixel dimensions `area` is in. 1.0 with no calibration.
        self.pw = 1.0
        self.ph = 1.0
        #: `:158`'s `this.cal = cal` — the field the shape and moment options read back
        #: through, and `None` for every caller that passes none.
        self.cal = None
        if plane is not None:
            self._setup(plane, cal, rect)

    def _setup(self, plane, cal, rect):
        """`setup(ImageProcessor, Calibration)`, `ImageStatistics.java:155-185`.

        `rect` stands in for `ip.getRoi()`, which on a `Plane` is a parameter. ij1's `roi`
        is never null there — `ImageProcessor.getRoi()` returns the whole image when none
        was set — so the `else` arm at `:166-171` is the `rect=None` case here rather than
        a separate absence.

        **THE REFUSAL HERE WAS WIDER THAN ITS ABSENCE, AND
        [#409](https://github.com/aseeber/PyFiji/issues/409) IS THE FIRST CALLER THAT COULD
        TELL.** It read `if cal is not None: _refuse("calibration")`, which refuses every
        statistics call that is handed a `Calibration` at all — and ij1's four constructors
        do not branch on the object, they branch on `cal.getCTable()`:

            float[] cTable = cal!=null?cal.getCTable():null;      ByteStatistics.java:33
            if (cTable!=null) getCalibratedStatistics(...);       :34-35
            else              getRawStatistics(...);              :36-37

        `makeCTable` (`Calibration.java:362-385`) returns **null** for every uncalibrated
        image and for every 24- or 32-bit one whatever its function, so the object being
        non-null decides nothing. The absence is *density* calibration — the table, and the
        `getCalibratedStatistics`/`getCalibratedMinAndMax` pair that indexes it — and this
        now refuses on exactly that.

        Nothing in this tree had asked: every earlier caller passes `None` for `cal`
        (`contrast_enhancer.py:455`, `:461`, `:823`, `fft.py:585`, `:685`,
        `montage_maker.py:210`), because ij1 passes `null` at each of those sites too. The
        first caller that hands over a real calibration is
        `ZAxisProfiler.java:200`/`:251`, and it hands over one whose table is null — so a
        refusal that was never reached became the whole row. Read the guard above the call
        before you believe the arm.

        **The refusal stays here rather than moving into the four constructors**, which is
        one statement earlier than ij1's test, because `_refuse` is authored once
        (`#306`'s convention) and because `setup` is the only method all four share. The
        outcome is the same: a table that exists refuses before any arithmetic, and a table
        that does not never reaches the branch.
        """
        from pyfiji.ij1 import image_processor

        self.width = plane.width                                 # :156
        self.height = plane.height                               # :157
        self.cal = cal                                           # :158
        # `:159-171` — `rx/ry/rw/rh`, the *raw* rectangle. ij1 scales it into the four
        # `roi*` fields at `:181-184`, which is why these are locals here and were the
        # fields before this ticket: with `cal` refused there was no scaling to do.
        rx, ry, rw, rh = image_processor.set_roi(plane, rect)
        if cal is not None:                                      # :173-178
            self.pw = cal.pixel_width
            self.ph = cal.pixel_height
        # `:181-182` take the **two-argument** `getY`, which is the one that consults
        # `invertY` and the global *Invert Y Coordinates* bit — `calibration.get_y` here is
        # the one-argument overload and `get_y_with_height` is this one.
        self.roi_x = float(cal.get_x(rx) if cal is not None else rx)          # :181
        self.roi_y = float(cal.get_y_with_height(ry, self.height)
                           if cal is not None else ry)                        # :182
        self.roi_width = float(rw) * self.pw                     # :183
        self.roi_height = float(rh) * self.ph                    # :184

    def _rect(self, plane, rect) -> tuple[int, int, int, int]:
        from pyfiji.ij1 import image_processor

        return image_processor.set_roi(plane, rect)

    # -- ImageStatistics.java:106-153, the three the byte and colour paths share ------
    def _get_raw_min_and_max(self, min_threshold: int, max_threshold: int) -> None:
        """`getRawMinAndMax`, `:106-115` — walk in from both ends of the 256-bin histogram.

        **The two guards are not symmetric and the asymmetry is ij1's:** the upward walk
        stops at `min<255` and the downward one at `max>0`, both hard-coded rather than
        derived from the histogram's length. On an all-empty histogram the pair therefore
        comes out `(255, 0)`, which is `max < min` — and that is exactly the state
        `ContrastEnhancer`'s `if (hmax>hmin)` is there to survive.
        """
        h = self.histogram
        lo = min_threshold
        while h[lo] == 0 and lo < 255:                  # :108-109
            lo += 1
        self.min = float(lo)
        hi = max_threshold
        while h[hi] == 0 and hi > 0:                    # :112-113
            hi -= 1
        self.max = float(hi)

    def _get_raw_statistics(self, min_threshold: int, max_threshold: int) -> None:
        """`getRawStatistics`, `:117-142` — one sequential pass over the 256 bins.

        **The loop is sequential in Python for the same reason it is in Java**: `sum` and
        `sum2` are `double` accumulators and the order of the additions decides the last
        bit. 256 iterations is cheap enough that there is no reason to reach for a
        vectorised sum whose pairwise order would disagree.

        `histMin = 0.0; histMax = 255.0` at `:140-141` is the tail of this method and not
        of a caller, so an 8-bit or RGB image's histogram range is those two numbers
        whatever its pixels are.
        """
        h = self.histogram
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            total, acc, acc2, _i_acc, max_count, mode_bin = (
                _fijera_accel.stats_histogram_ordered(
                    np.ascontiguousarray(h, dtype=np.int64),
                    int(min_threshold), int(max_threshold),
                    None, None, 0.0, 0, False,
                )
            )
            if max_count > 0:
                self.mode = mode_bin
        else:
            total = 0
            acc = 0.0
            acc2 = 0.0
            max_count = 0
            for i in range(min_threshold, max_threshold + 1):
                count = int(h[i])
                total += count
                acc += float(i) * count                     # :126
                acc2 += (float(i) * float(i)) * count       # :128
                if count > max_count:                       # :129-132
                    max_count = count
                    self.mode = i
        self.long_pixel_count = total
        self.max_count = max_count
        self.pixel_count = total                        # :134
        self.area = total * self.pw * self.ph           # :135
        self.mean = _div(acc, float(total))             # :136
        self.umean = self.mean
        self.dmode = float(self.mode)                   # :138
        self._calculate_std_dev(float(total), acc, acc2)
        self.hist_min = 0.0                             # :140
        self.hist_max = 255.0                           # :141

    def _get_calibrated_statistics(self, min_threshold: int, max_threshold: int,
                                   c_table) -> None:
        """`ByteStatistics.getCalibratedStatistics`, `ByteStatistics.java:58-86`."""
        h = self.histogram
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            ct_arr = np.ascontiguousarray(c_table)
            if ct_arr.dtype not in (np.float32, np.float64):
                ct_arr = ct_arr.astype(np.float64)
            total, acc, acc2, i_acc, max_count, mode_bin = (
                _fijera_accel.stats_histogram_ordered(
                    np.ascontiguousarray(h, dtype=np.int64),
                    int(min_threshold), int(max_threshold),
                    ct_arr, None, 0.0, 0, True,
                )
            )
            if max_count > 0:
                self.mode = mode_bin
        else:
            total = 0
            acc = 0.0
            acc2 = 0.0
            i_acc = 0.0
            max_count = 0
            for i in range(min_threshold, max_threshold + 1):  # :65
                count = int(h[i])                              # :66
                value = float(c_table[i])                      # :67
                if count > 0 and not math.isnan(value):        # :68
                    total += count                             # :69
                    acc += value * count                       # :70
                    i_acc += float(i) * count                  # :71
                    acc2 += (value * value) * count            # :72
                    if count > max_count:                      # :73-76
                        max_count = count
                        self.mode = i
        self.pixel_count = total
        self.long_pixel_count = total
        self.max_count = max_count
        self.area = total * self.pw * self.ph              # :79
        self.mean = _div(acc, float(total))                # :80
        self.umean = _div(i_acc, float(total))             # :81
        self.dmode = float(c_table[self.mode])             # :82
        self._calculate_std_dev(float(total), acc, acc2)   # :83
        self.hist_min = 0.0                                # :84
        self.hist_max = 255.0                              # :85

    def _get_calibrated_min_and_max(self, min_threshold: int, max_threshold: int,
                                    c_table) -> None:
        """`ByteStatistics.getCalibratedMinAndMax`, `ByteStatistics.java:161-176`."""
        if self.pixel_count == 0:                          # :162-163
            self.min = 0.0
            self.max = 0.0
            return
        h = self.histogram
        lo = float(np.finfo(np.float64).max)               # :164
        hi = -float(np.finfo(np.float64).max)              # :165
        for i in range(min_threshold, max_threshold + 1):  # :167
            if h[i] > 0:                                   # :168
                v = float(c_table[i])                      # :169
                if v < lo:                                 # :170-171
                    lo = v
                if v > hi:                                 # :172-173
                    hi = v
        self.min = lo
        self.max = hi

    def _calculate_std_dev(self, n: float, acc: float, acc2: float) -> None:
        """`calculateStdDev`, `:144-153`.

        The naive one-pass form and the **sample** divisor: `(n*sum2-sum*sum)/n`, then
        `sqrt(.../(n-1))`. `n == 1` reaches a division by zero and does not take it,
        because a single pixel makes the numerator exactly 0 and the `>0.0` test false.
        """
        if n > 0.0:
            value = (n * acc2 - acc * acc) / n          # :146
            self.std_dev = math.sqrt(_div(value, n - 1.0)) if value > 0.0 else 0.0
        else:
            self.std_dev = 0.0

    def _save_threshold(self, min_threshold: float, max_threshold: float, cal) -> None:
        """`saveThreshold(double, double, Calibration)`, `ImageStatistics.java:320-327`."""
        if cal is not None:                             # :321-324
            min_threshold = cal.get_c_value(min_threshold)
            max_threshold = cal.get_c_value(max_threshold)
        self.lower_threshold = float(min_threshold)     # :325
        self.upper_threshold = float(max_threshold)     # :326


# ---------------------------------------------------------------------------
# ImageProcessor.getHistogram(), four overrides. The one method whose answer is a
# different *length* per pixel type, which is why nothing here takes a histogram as an
# argument without also saying which of the four it is.
# ---------------------------------------------------------------------------

def get_histogram(plane, rect=None, mask=None) -> np.ndarray:
    """`ImageProcessor.getHistogram()`, one override per subclass.

        ByteProcessor.java:1136-1148    256 bins of `pixels[i] & 0xff`
        ShortProcessor.java:1031-1045   **65536** bins of `pixels[i] & 0xffff`
        ColorProcessor.java:1257-1277   256 bins of the weighted brightness
        FloatProcessor.java:1099-1102   `getStatistics().histogram` — 256 bins, and the
                                        only one of the four that is a whole statistics
                                        pass rather than a count

    The float arm is why this function is defined after `ImageStatistics` and calls back
    into it: ij1's is a one-line delegation to `ImageProcessor.getStatistics()`, whose
    option word is `AREA+MEAN+STD_DEV+MODE+MIN_MAX+RECT` (`ImageStatistics.java:80`), so
    a float histogram costs a scan and depends on the *data's* extremes. `equalize(ip)`
    (`ContrastEnhancer.java:300-302`) is the caller that makes the difference visible.

    `mask` is `ip.getMask()`: a `(rh, rw)` array whose zero entries are skipped
    (`ByteProcessor.java:1161`). ij1 dispatches to the masked overload on `mask!=null`
    rather than on the roi's shape, so a rectangular selection — whose mask is null —
    takes the unmasked loop.
    """
    from pyfiji.ij1 import color_processor, image_processor

    x, y, w, h = image_processor.set_roi(plane, rect)
    t = plane.image_type
    if t == GRAY32:
        return get_statistics(plane, _FLOAT_HISTOGRAM_OPTIONS, None, rect, mask).histogram
    box = plane.pixels[y:y + h, x:x + w]
    if mask is not None:
        keep = np.asarray(image_processor.set_roi_mask(plane, rect, mask))
        box = box[keep != 0] if keep.shape == box.shape else box
    if t in (GRAY8, COLOR_256):
        return np.bincount(np.asarray(box).reshape(-1).astype(np.int64),
                           minlength=256).astype(np.int64)
    if t == GRAY16:
        return np.bincount(np.asarray(box).reshape(-1).astype(np.int64),
                           minlength=65536).astype(np.int64)
    if t == COLOR_RGB:
        return np.bincount(_brightness(box, color_processor.weighting_factors()),
                           minlength=256).astype(np.int64)
    raise ValueError(f"no getHistogram for image type {t}")


def _brightness(box, weights) -> np.ndarray:
    """`(int)(r*rw + g*gw + b*bw + 0.5)`, `ColorProcessor.java:1272`.

    The `+0.5` is a round-half-up and not a `Math.round`, so it rounds a negative value
    the other way — unreachable here, because all three channels are masked to 0..255 and
    ij1's own weights are non-negative, but the cast is `java_int`'s and not `np.rint`'s
    for the reason `float_processor.java_int` gives.
    """
    from pyfiji.ij1 import float_processor

    px = np.asarray(box, dtype=np.uint32)
    r = ((px & 0xFF0000) >> 16).astype(np.float64)
    g = ((px & 0xFF00) >> 8).astype(np.float64)
    b = (px & 0xFF).astype(np.float64)
    rw, gw, bw = weights
    return float_processor.java_int(r * rw + g * gw + b * bw + 0.5).reshape(-1)


def get_histogram2(plane, rect=None, mask=None) -> np.ndarray:
    """`ShortProcessor.getHistogram2()`, `:1066-1105` — `max(max+1, 256)` bins, not 65536.

        Creates a histogram of length maxof(max+1,256). For small images or selections,
        computations using these histograms are faster compared to 65536 element
        histograms.

    **The length is a function of the brightest pixel in the roi**, which makes it
    observable: `ShortStatistics` stores this array as `histogram16` (`:40`) and
    `ContrastEnhancer.getMinAndMax` reads `histogram.length` off it as `hsize` (`:179`).
    So a 16-bit image whose maximum is 60040 has a 60041-entry `histogram16` and a
    `maxindex` of 60040, where the same image measured through `StackStatistics` has
    65536 and 65535 — and `narrow16` in the reference is the specimen that says so.

    It cannot change `hmin`/`hmax`, because every bin the shorter array drops is empty by
    construction. It changes what `hsize` *is*, and that is a cell of the reference.
    """
    from pyfiji.ij1 import image_processor

    x, y, w, h = image_processor.set_roi(plane, rect)
    box = plane.pixels[y:y + h, x:x + w]
    if mask is not None:
        keep = np.asarray(image_processor.set_roi_mask(plane, rect, mask))
        if keep.shape == box.shape:
            box = box[keep != 0]
    flat = np.asarray(box).reshape(-1).astype(np.int64)
    top = int(flat.max()) if flat.size else 0           # :1074-1083
    size = top + 1                                      # :1084
    if size < 256:                                       # :1085
        size = 256
    return np.bincount(flat, minlength=size).astype(np.int64)


# ---------------------------------------------------------------------------
# The dispatch, ImageStatistics.java:92-104 — on the *pixel array type* and not on the
# image type, which is why an 8-bit colour image takes the byte arm.
# ---------------------------------------------------------------------------

#: `ImageStatistics.java:80`'s word, which `FloatProcessor.getHistogram` reaches through
#: `ImageProcessor.getStatistics()`. `AREA+MEAN+STD_DEV+MODE+MIN_MAX+RECT` — and `RECT`
#: is inert here, because it selects columns in a results table.
_FLOAT_HISTOGRAM_OPTIONS = MIN_MAX | MODE


def get_statistics(plane, m_options: int = MIN_MAX, cal=None, rect=None,
                   mask=None, hist_size: int = 256, hist_min: float = 0.0,
                   hist_max: float = 0.0,
                   threshold: tuple[float, float] | None = None) -> ImageStatistics:
    """`ImageStatistics.getStatistics(ip, mOptions, cal)`, `:92-104`.

        Object pixels = ip.getPixels();
        if (pixels instanceof byte[])       return new ByteStatistics(ip, mOptions, cal);
        else if (pixels instanceof short[]) return new ShortStatistics(ip, mOptions, cal);
        else if (pixels instanceof int[])   return new ColorStatistics(ip, mOptions, cal);
        else if (pixels instanceof float[]) return new FloatStatistics(ip, mOptions, cal);
        else throw new IllegalArgumentException("Pixels are not byte, short, int or float");

    **The dispatch is on the array, so `COLOR_256` goes to the byte arm** — an 8-bit
    colour image is a `ByteProcessor` with an `IndexColorModel` and its `getBitDepth()` is
    8, which is what `ByteStatistics`' own guard at `:17-18` tests.

    **`hist_size`/`hist_min`/`hist_max` and `threshold` are processor state in ij1 and
    parameters here.** `ShortStatistics:81-83`, `FloatStatistics:52-54` and the `LIMIT`
    threshold guards (`ByteStatistics.java:21-32`, `ShortStatistics.java:23-34`,
    `FloatStatistics.java:22-33`) read them off the processor, which a `Plane` does not
    carry (ADR 0007) — the same move `rect` and `mask` already make for `ip.getRoi()` and
    `ip.getMaskArray()`.
    """
    t = plane.image_type
    if t in (GRAY8, COLOR_256):
        return _byte_statistics(plane, m_options, cal, rect, mask, threshold)
    if t == GRAY16:
        return _short_statistics(plane, m_options, cal, rect, mask,
                                 hist_size, hist_min, hist_max, threshold)
    if t == COLOR_RGB:
        return _color_statistics(plane, m_options, cal, rect, mask, threshold)
    if t == GRAY32:
        return _float_statistics(plane, m_options, cal, rect, mask,
                                 hist_size, hist_min, hist_max, threshold)
    raise ValueError("Pixels are not byte, short, int or float")


def _byte_statistics(plane, m_options, cal, rect, mask,
                     threshold=None) -> ImageStatistics:
    """`ByteStatistics(ip, mOptions, cal)`, ByteStatistics.java:16-56.

    The histogram comes first and `setup` second (`:19-20`), which matters only because
    `getHistogram` reads the roi and `setup` records it — two readings of one rectangle,
    and they must be the same rectangle.

    `getRawStatistics` runs **unconditionally**, so mean, standard deviation, mode and
    area are filled whatever the option word says; `MIN_MAX` adds only the two-ended walk.
    The `pixelCount==0` arm (`:39-40`) puts NaN in both, and it is reachable from a
    selection that clips to nothing or a threshold band with no pixels.
    """
    st = ImageStatistics(plane, cal, rect)
    st.histogram = get_histogram(plane, rect, mask)      # :19
    limit_to_threshold = bool(m_options & LIMIT)         # :23
    if (not limit_to_threshold or threshold is None      # :24-30
            or threshold[0] == NO_THRESHOLD):
        min_threshold, max_threshold = 0, 255
    else:
        min_threshold = max(0, min(255, int(threshold[0])))
        max_threshold = max(0, min(255, int(threshold[1])))
    if limit_to_threshold:                               # :31-32
        st._save_threshold(min_threshold, max_threshold, cal)
    c_table = cal.c_table() if cal is not None else None     # :33
    if c_table is not None:                                  # :34-35
        st._get_calibrated_statistics(min_threshold, max_threshold, c_table)
    else:                                                    # :36-37
        st._get_raw_statistics(min_threshold, max_threshold)
    if m_options & MIN_MAX:                                  # :38
        if st.pixel_count == 0:                              # :39-40
            st.min = math.nan
            st.max = math.nan
        elif c_table is not None:                            # :41-42
            st._get_calibrated_min_and_max(min_threshold, max_threshold, c_table)
        else:                                                # :43-44
            st._get_raw_min_and_max(min_threshold, max_threshold)
    if m_options & (ELLIPSE | SHAPE_DESCRIPTORS):        # :46-47
        _fit_ellipse(st, plane, m_options, rect, mask, cal, threshold)
    elif m_options & CENTROID:                           # :48-49
        _get_centroid_byte(st, plane, rect, mask, cal, min_threshold, max_threshold)
    if m_options & (CENTER_OF_MASS | SKEWNESS | KURTOSIS):  # :50-51
        _calculate_moments_byte(st, plane, rect, mask, cal,
                                min_threshold, max_threshold, c_table)
    if m_options & MEDIAN:                               # :52-53
        _calculate_median(st, st.histogram, min_threshold, max_threshold, cal)
    if m_options & AREA_FRACTION:                        # :54-55
        _calculate_area_fraction(st, plane, st.histogram, threshold)
    return st


def _color_statistics(plane, m_options, cal, rect, mask,
                      threshold=None) -> ImageStatistics:
    """`ColorStatistics(ip, mOptions, cal)`, ColorStatistics.java:17-36.

    Byte's arithmetic over a derived quantity: the histogram is
    `ColorProcessor.getHistogram()`'s weighted brightness, and then `getRawStatistics` and
    `getRawMinAndMax` are the inherited ones. So an RGB image's `min`/`max` are brightness
    levels in 0..255 and never channel values, and `histMin`/`histMax` are 0 and 255.

    **There is no `pixelCount==0` arm here**, unlike Byte's — `:25-27` calls
    `getRawStatistics` and then `getRawMinAndMax` with no guard between them, so an empty
    selection on an RGB image comes back `min=255, max=0` where the same selection on an
    8-bit image comes back NaN. Transcribed as the asymmetry it is.
    """
    st = ImageStatistics(plane, cal, rect)
    st.histogram = get_histogram(plane, rect, mask)      # :24
    st._get_raw_statistics(0, 255)                       # :25
    if m_options & MIN_MAX:                              # :26
        st._get_raw_min_and_max(0, 255)                  # :27
    # `:28-31` — and this is the one of the four that calls the **base** `getCentroid`, with
    # no threshold pair at all (`ImageStatistics.java:187`).
    if m_options & (ELLIPSE | SHAPE_DESCRIPTORS):            # :28-29
        _fit_ellipse(st, plane, m_options, rect, mask, cal, threshold)
    elif m_options & CENTROID:                           # :30-31
        _get_centroid(st, plane, rect, mask, cal)
    if m_options & (CENTER_OF_MASS | SKEWNESS | KURTOSIS):  # :32-33
        _calculate_moments_color(st, plane, rect, mask, cal)
    if m_options & MEDIAN:                               # :34-35
        _calculate_median(st, st.histogram, 0, 255, cal)
    return st


def _short_statistics(plane, m_options, cal, rect, mask, hist_size=256,
                      hist_min=0.0, hist_max=0.0,
                      threshold=None) -> ImageStatistics:
    """`ShortStatistics(ip, mOptions, cal)`, ShortStatistics.java:18-64.

    Two histograms and two mins. `histogram16` is the raw array — `getHistogram2()`'s
    `max+1` one whenever the roi is under 250000 pixels (`:36-37`) — and `histogram` is
    256 bins over the data's own extremes. `min`/`max` are the raw extremes from
    `getRawMinAndMax(hist, ...)` (`:66-77`), whose upward guard is `min<hist.length-1`
    rather than Byte's hard-coded 255, because the array's length is not 256.

    `histMin`/`histMax` are assigned **twice** — at `:43-44` from the raw extremes and
    again inside `getStatistics` at `:85-93` from `ip.getHistogramMin()`/`Max()`.
    ~~*"Those two accessors return a field pair that only `setHistogramRange` writes and
    nothing in PyFiji does, so both are 0.0 and the second assignment restores the
    first."*~~ — **false as of [#569](https://github.com/aseeber/PyFiji/issues/569)**:
    `ImagePlus.getStatistics:1157` calls `setHistogramRange` on every
    `HistogramPlot.draw:69`, and a 16-bit click on `Analyze ▸ Histogram` arrives here with
    `hist_min`/`hist_max` at the image's display range. The *else* arm is live, the clamp
    of `min`/`max` into the fixed range happens, and `bin_size` stops being 1.0 — which is
    the term `HistogramWindow.getResultsTable:508` reads to name its column, so a port
    that kept ignoring the pair would have silently given a 16-bit histogram two macro
    properties ij1 does not set.
    """
    from pyfiji.ij1 import float_processor, image_processor

    st = ImageStatistics(plane, cal, rect)
    st.n_bins = 256                                      # :22
    limit_to_threshold = bool(m_options & LIMIT)         # :25
    if (not limit_to_threshold or threshold is None      # :26-32
            or threshold[0] == NO_THRESHOLD):
        min_threshold, max_threshold = 0, 65535
    else:
        min_threshold = max(0, min(65535, int(threshold[0])))
        max_threshold = max(0, min(65535, int(threshold[1])))
    if limit_to_threshold:                               # :33-34
        st._save_threshold(min_threshold, max_threshold, cal)
    _x, _y, w, h = image_processor.set_roi(plane, rect)
    small_roi = w * h < 250000                           # :36
    hist = get_histogram2(plane, rect, mask) if small_roi else get_histogram(
        plane, rect, mask)                               # :37
    if max_threshold > len(hist) - 1:                    # :38-39
        max_threshold = len(hist) - 1
    st.histogram16 = hist                                # :40
    c_table = cal.c_table() if cal is not None else None # :41

    lo = min_threshold                                   # :66-77
    if lo < len(hist):
        while hist[lo] == 0 and lo < len(hist) - 1:
            lo += 1
    st.min = float(lo)
    hi = max_threshold
    while hist[hi] == 0 and hi > 0:
        hi -= 1
    st.max = float(hi)
    st.hist_min = st.min                                 # :43
    st.hist_max = st.max                                 # :44

    # `getStatistics(ip, hist, (int)min, (int)max, cTable)`, `:79-122`.
    raw_min_i, raw_max_i = int(st.min), int(st.max)
    lo_i, hi_i = raw_min_i, raw_max_i
    st.n_bins = int(hist_size)                           # :84, ip.getHistogramSize()
    st.hist_min = float(hist_min)                        # :85, ip.getHistogramMin()
    st.hist_max = float(hist_max)                        # :86
    if st.hist_min == 0.0 and st.hist_max == 0.0:        # :87-89
        st.hist_min = float(lo_i)
        st.hist_max = float(hi_i)
    else:
        lo_i = max(lo_i, int(st.hist_min))               # :91-92
        hi_i = min(hi_i, int(st.hist_max))
    st.bin_size = (st.hist_max - st.hist_min + 1) / st.n_bins        # :94
    scale = 1.0 / st.bin_size                            # :95
    h_min = int(st.hist_min)                             # :96
    st.histogram = np.zeros(st.n_bins, dtype=np.int64)   # :97

    total = 0
    acc = 0.0
    acc2 = 0.0
    # **`int maxCount = 0` at `:99` shadows the field**, so `this.maxCount` and `mode` are
    # left at 0 on this path and `dmode` carries the raw modal *value*. The module header
    # has the measurement; this is the line it comes from.
    local_max_count = 0
    # The `:101-115` loop, visiting only the bins that can change anything. A zero-count
    # bin adds `value * 0 == 0.0` to both sums (an exact additive identity while `value`
    # is finite), never beats `local_max_count`, and adds 0 to its histogram bin — so
    # with `c_table` absent (value = the bin number) or finite over the range, skipping
    # it is bit-identical. A non-finite calibrated value makes `value * 0` NaN, which
    # poisons `acc`, so that rare table keeps every bin. The bin indices (`:111`) are
    # computed in one vectorised cast instead of one `java_int` call per bin: with
    # 65,536 bins that call was ~93% of a ContrastEnhancer pass.
    if hi_i >= lo_i:
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            ct_arr = None
            if c_table is not None:
                ct_arr = np.ascontiguousarray(c_table)
                if ct_arr.dtype not in (np.float32, np.float64):
                    ct_arr = ct_arr.astype(np.float64)
            total, acc, acc2, _i_acc, local_max_count, mode_bin = (
                _fijera_accel.stats_histogram_ordered(
                    np.ascontiguousarray(hist, dtype=np.int64),
                    int(lo_i), int(hi_i), ct_arr,
                    st.histogram, float(scale), int(h_min), False,
                )
            )
            if local_max_count > 0:
                st.dmode = float(mode_bin)
        else:
            sub = np.asarray(hist)[lo_i:hi_i + 1]
            if c_table is None or np.all(np.isfinite(np.asarray(c_table[lo_i:hi_i + 1],
                                                                 dtype=np.float64))):
                visit = np.flatnonzero(sub)
            else:
                visit = np.arange(sub.size)
            bins = visit + lo_i
            with np.errstate(invalid="ignore", over="ignore"):
                indices = float_processor.java_int(scale * (bins - h_min))    # :111
            indices = np.where(indices >= st.n_bins, st.n_bins - 1, indices)  # :112-113
            counts = sub[visit]
            np.add.at(st.histogram, indices, counts)                          # :114
            used_exact_int = False
            if c_table is None and counts.size > 0:
                total_i = int(counts.sum())
                if total_i < (1 << 31):
                    bins_i64 = bins.astype(np.int64, copy=False)
                    cnt_i64 = counts.astype(np.int64, copy=False)
                    max_b = int(bins_i64[-1])
                    if max_b * max_b * total_i < (1 << 53):
                        acc_i = int(np.dot(bins_i64, cnt_i64))
                        acc2_i = int(np.dot(bins_i64 * bins_i64, cnt_i64))
                        if acc2_i < (1 << 53):
                            best_pos = int(np.argmax(counts))
                            local_max_count = int(counts[best_pos])
                            st.dmode = float(int(bins[best_pos]))
                            total = total_i
                            acc = float(acc_i)
                            acc2 = float(acc2_i)
                            used_exact_int = True
            if not used_exact_int:
                for i, count in zip(bins, counts, strict=True):
                    i = int(i)
                    count = int(count)
                    if count > local_max_count:                  # :103-106
                        local_max_count = count
                        st.dmode = float(i)
                    total += count
                    value = float(i) if c_table is None else float(c_table[i])    # :108
                    acc += value * count                                          # :109
                    acc2 += (value * value) * count                               # :110
    st.pixel_count = total
    st.long_pixel_count = total
    st.area = total * st.pw * st.ph                      # :116
    st.mean = _div(acc, float(total))                    # :117
    st.umean = st.mean                                   # :118
    st._calculate_std_dev(float(total), acc, acc2)       # :119
    if c_table is not None:                              # :120-121
        st.dmode = float(c_table[int(st.dmode)])
    if m_options & MODE:                                 # :46-47
        _get_mode_from_bins(st)                          # :124-134
    # `:48-51` — and `max_threshold` here is the **clamped** one, which is what makes this
    # path's `limit` flag true. See `_get_centroid_short`.
    if m_options & (ELLIPSE | SHAPE_DESCRIPTORS):            # :48-49
        _fit_ellipse(st, plane, m_options, rect, mask, cal, threshold)
    elif m_options & CENTROID:                           # :50-51
        _get_centroid_short(st, plane, rect, mask, cal, min_threshold, max_threshold)
    if m_options & (CENTER_OF_MASS | SKEWNESS | KURTOSIS):  # :52-53
        _calculate_moments_short(st, plane, rect, mask, cal, min_threshold, max_threshold,
                                 c_table)
    if (m_options & MIN_MAX) and c_table is not None:    # :54-55
        _get_calibrated_min_and_max_short(st, hist, raw_min_i, raw_max_i, c_table)
    if m_options & MEDIAN:                               # :56-61
        if st.pixel_count > 0:
            _calculate_median(st, st.histogram16, min_threshold, max_threshold, cal)
        else:
            st.median = math.nan
    if m_options & AREA_FRACTION:                        # :62-63
        _calculate_area_fraction(st, plane, st.histogram16, threshold)
    return st


def _get_calibrated_min_and_max_short(st: ImageStatistics, hist, min_value: int,
                                      max_value: int, c_table) -> None:
    """`ShortStatistics.getCalibratedMinAndMax`, `ShortStatistics.java:209-222`."""
    lo = float(np.finfo(np.float64).max)                 # :210
    hi = -float(np.finfo(np.float64).max)                # :211
    for i in range(min_value, max_value + 1):            # :213
        if hist[i] > 0:                                  # :214
            v = float(c_table[i])                        # :215
            if v < lo:                                   # :216-217
                lo = v
            if v > hi:                                   # :218-219
                hi = v
    st.min = lo
    st.max = hi


def _get_mode_from_bins(st: ImageStatistics) -> None:
    """`ShortStatistics.getMode`, `:124-134` — argmax over the 256 *bins*.

    Reached only under the `MODE` bit, which `ContrastEnhancer` does not set. It writes
    `mode` (a bin index) and `maxCount`, and leaves `dmode` alone — so after it runs the
    two disagree by design: `mode` is an index into `histogram` and `dmode` is a raw pixel
    value out of the loop above.
    """
    st.max_count = 0
    for i in range(st.n_bins):
        count = int(st.histogram[i])
        if count > st.max_count:
            st.max_count = count
            st.mode = i


def _float_statistics(plane, m_options, cal, rect, mask, hist_size=256,
                      hist_min=0.0, hist_max=0.0,
                      threshold=None) -> ImageStatistics:
    """`FloatStatistics(ip, mOptions, cal)`, FloatStatistics.java:18-47 and `:49-118`.

    Two passes over the roi: one for the extremes and one for the histogram, and the
    second is guarded on `v>=histMin && v<=histMax` as well as on the thresholds
    (`:101`) — which is not redundant, because `histMin`/`histMax` can be a *narrower*
    fixed range than the data when `setHistogramRange` has been called.

    **`binSize` is `(histMax-histMin)/nBins` with no `+1`** (`:89`), where every integer
    type adds one. That is the one term by which the four formulas differ, and `f32` in
    the reference is the specimen that pins it: 256 bins over -1000.75..1000000.5 is
    3910.1611328125 and not 3910.16503906.

    `scale` is `nBins/(histMax-histMin)`, which is `+inf` on a single-valued roi — and
    `(int)(inf*0.0)` is `(int)NaN`, which is **0** in Java (`float_processor.java_int`).
    So a one-pixel selection puts its pixel in bin 0 with a `binSize` of 0, which is what
    the reference records rather than a division error.
    """
    from pyfiji.ij1 import float_processor, image_processor

    st = ImageStatistics(plane, cal, rect)
    limit_to_threshold = bool(m_options & LIMIT)                     # :24
    if (not limit_to_threshold or threshold is None                  # :25-31
            or threshold[0] == NO_THRESHOLD):
        min_threshold, max_threshold = -FLOAT_MAX, FLOAT_MAX
    else:
        min_threshold = float(threshold[0])
        max_threshold = float(threshold[1])
    if limit_to_threshold:                                           # :32-33
        st._save_threshold(min_threshold, max_threshold, cal)
    x, y, w, h = image_processor.set_roi(plane, rect)
    box = np.asarray(plane.pixels[y:y + h, x:x + w], dtype=np.float64)
    if mask is not None:
        keep = np.asarray(image_processor.set_roi_mask(plane, rect, mask))
        box = box[keep != 0] if keep.shape == box.shape else box
    flat = box.reshape(-1)

    st.n_bins = int(hist_size)                                       # :52
    st.hist_min = float(hist_min)                                    # :53
    st.hist_max = float(hist_max)                                    # :54
    st.histogram = np.zeros(st.n_bins, dtype=np.int64)               # :55

    # `roiMin`/`roiMax` start at +/-Double.MAX_VALUE and a value outside the thresholds
    # never touches them, so an all-NaN roi leaves them there — which is a `min` above
    # `max` and, unlike the integer paths, is not a state any later line here repairs.
    # Fast path when unthresholded, default histogram range, and all pixels finite:
    # skips allocating two boolean masks and two full-array fancy-index copies.
    unthresholded = (min_threshold == -FLOAT_MAX and max_threshold == FLOAT_MAX)
    if (
        unthresholded
        and st.hist_min == 0.0
        and st.hist_max == 0.0
        and flat.size > 0
        and bool(np.isfinite(flat).all())
    ):
        st.min = float(flat.min())
        st.max = float(flat.max())
        st.hist_min = st.min
        st.hist_max = st.max
        st.bin_size = (st.hist_max - st.hist_min) / st.n_bins            # :89
        scale = _div(float(st.n_bins), st.hist_max - st.hist_min)        # :92
        kept = flat
    else:
        inside = (flat >= min_threshold) & (flat <= max_threshold)       # :69
        if inside.any():
            st.min = float(flat[inside].min())                           # :79
            st.max = float(flat[inside].max())
        else:
            st.min = float(np.finfo(np.float64).max)                     # :61-62
            st.max = -float(np.finfo(np.float64).max)
        if st.hist_min == 0.0 and st.hist_max == 0.0:                    # :80-83
            st.hist_min = st.min
            st.hist_max = st.max
        else:
            st.min = max(st.min, st.hist_min)                            # :84-87
            st.max = min(st.max, st.hist_max)
        st.bin_size = (st.hist_max - st.hist_min) / st.n_bins            # :89
        scale = _div(float(st.n_bins), st.hist_max - st.hist_min)        # :92
        counted = inside & (flat >= st.hist_min) & (flat <= st.hist_max)  # :101
        kept = flat[counted]
    st.pixel_count = int(kept.size)                                  # :102
    st.long_pixel_count = st.pixel_count
    acc = float(kept.sum())                                          # :103
    acc2 = float(np.dot(kept, kept))                                 # :104
    if kept.size:
        # `scale` is `+inf` on a single-valued roi and `kept - histMin` is then 0, so this
        # is `inf*0.0` — `NaN`, which `java_int` turns into 0. numpy warns where Java is
        # silent, so the warning is suppressed rather than the arithmetic changed.
        with np.errstate(invalid="ignore"):
            index = float_processor.java_int(scale * (kept - st.hist_min))    # :105
        index = np.where(index >= st.n_bins, st.n_bins - 1, index)   # :106-107
        st.histogram += np.bincount(index.astype(np.int64),
                                    minlength=st.n_bins).astype(np.int64)
    st.area = st.pixel_count * st.pw * st.ph                         # :114
    st.mean = _div(acc, float(st.pixel_count))                       # :115
    st.umean = st.mean
    st._calculate_std_dev(float(st.pixel_count), acc, acc2)          # :117
    if m_options & MODE:                                             # :35-36
        _get_float_mode(st)                                          # :120-133
    if m_options & (ELLIPSE | SHAPE_DESCRIPTORS):                    # :37-38
        _fit_ellipse(st, plane, m_options, rect, mask, cal, threshold)
    elif m_options & CENTROID:                                       # :39-40
        _get_centroid_float(st, plane, rect, mask, cal,
                            min_threshold, max_threshold)
    if m_options & (CENTER_OF_MASS | SKEWNESS | KURTOSIS):          # :41-42
        _calculate_moments_float(st, plane, rect, mask, cal,
                                 min_threshold, max_threshold)
    if m_options & MEDIAN:                                           # :43-44
        _get_float_median(st, plane, rect, mask,
                          min_threshold, max_threshold)
    if m_options & AREA_FRACTION:                                    # :45-46
        _calculate_float_area_fraction(st, plane, rect, mask, threshold)
    return st


def _get_float_mode(st: ImageStatistics) -> None:
    """`FloatStatistics.getMode`, `:120-133` — and its `dmode` is a **bin centre**.

        dmode = histMin+mode*binSize;
        if (binSize!=1.0) dmode += binSize/2.0;

    The half-bin shift is the one line that separates this `getMode` from
    `ShortStatistics`', and it fires whenever the bins are not one unit wide — which on a
    float image is almost always. Reached only under the `MODE` bit, which
    `ContrastEnhancer` does not set.
    """
    st.max_count = 0
    for i in range(st.n_bins):
        count = int(st.histogram[i])
        if count > st.max_count:
            st.max_count = count
            st.mode = i
    st.dmode = st.hist_min + st.mode * st.bin_size
    if st.bin_size != 1.0:
        st.dmode += st.bin_size / 2.0


# ---------------------------------------------------------------------------
# Shape and moment options (EllipseFitter, calculateMoments, calculateMedian,
# calculateAreaFraction) across Byte, Short, Float and Color statistics.
# ---------------------------------------------------------------------------

_DOUBLE_MIN_VALUE = float(np.ldexp(1.0, -1074))


def _fit_ellipse(st: ImageStatistics, plane, m_options: int, rect, mask, cal,
                 threshold=None) -> None:
    """`ImageStatistics.fitEllipse`, `ImageStatistics.java:209-254`."""
    from pyfiji.ij1.ellipse_fitter import EllipseFitter

    fit_mask = mask
    if (m_options & LIMIT) and threshold is not None and threshold[0] != NO_THRESHOLD:
        from pyfiji.ij1 import image_processor

        rx, ry, rw, rh = image_processor.set_roi(plane, rect)
        if mask is None:
            m_arr = np.full((rh, rw), 255, dtype=np.uint8)
        else:
            m_arr = np.array(
                image_processor.set_roi_mask(plane, rect, mask),
                dtype=np.uint8,
                copy=True,
            )
            if m_arr.shape != (rh, rw):
                m_arr = np.full((rh, rw), 255, dtype=np.uint8)
        t1, t2 = threshold
        pv = image_processor.pixel_values(plane)[ry:ry + rh, rx:rx + rw]
        m_arr[(pv < t1) | (pv > t2)] = 0
        fit_mask = m_arr
    ef = st.ef if st.ef is not None else EllipseFitter()
    ef.fit(plane, st, rect=rect, mask=fit_mask)
    st.ef = ef
    psize = st.pw if (st.pw != 0.0 and abs(st.pw - st.ph) / st.pw < 0.01) else 0.0
    st.major = ef.major * psize
    st.minor = ef.minor * psize
    st.angle = ef.angle
    st.x_centroid = ef.x_center
    st.y_centroid = ef.y_center
    if cal is not None:
        st.x_centroid = cal.get_x(st.x_centroid)
        st.y_centroid = cal.get_y_with_height(st.y_centroid, st.height)


def _finish_moments(st: ImageStatistics, sum1: float, sum2: float, sum3: float,
                    sum4: float, xsum: float, ysum: float, cal) -> None:
    mean = st.mean
    mean2 = mean * mean
    n = float(st.pixel_count)
    variance = _div(sum2, n) - mean2
    s_deviation = math.sqrt(variance) if variance >= 0.0 else math.nan
    st.skewness = _div(
        _div(sum3 - 3.0 * mean * sum2, n) + 2.0 * mean * mean2,
        variance * s_deviation,
    )
    st.kurtosis = (
        _div(
            _div(sum4 - 4.0 * mean * sum3 + 6.0 * mean2 * sum2, n)
            - 3.0 * mean2 * mean2,
            variance * variance,
        )
        - 3.0
    )
    st.x_center_of_mass = _div(xsum, sum1) + 0.5
    st.y_center_of_mass = _div(ysum, sum1) + 0.5
    if cal is not None:
        st.x_center_of_mass = cal.get_x(st.x_center_of_mass)
        st.y_center_of_mass = cal.get_y_with_height(st.y_center_of_mass, st.height)


def _accumulate_moments(st: ImageStatistics, vals: np.ndarray,
                        xs: np.ndarray, ys: np.ndarray, in_band: np.ndarray, cal) -> None:
    dv = vals[in_band]
    dv2 = dv * dv
    sum1 = float(dv.sum())
    sum2 = float(dv2.sum())
    sum3 = float((dv * dv2).sum())
    sum4 = float((dv2 * dv2).sum())
    xsum = float((xs[in_band].astype(np.float64) * dv).sum())
    ysum = float((ys[in_band].astype(np.float64) * dv).sum())
    _finish_moments(st, sum1, sum2, sum3, sum4, xsum, ysum, cal)


def _calculate_moments_byte(st: ImageStatistics, plane, rect, mask, cal,
                            min_threshold: int, max_threshold: int, c_table) -> None:
    """`ByteStatistics.calculateMoments`, `ByteStatistics.java:123-159`."""
    from pyfiji.ij1 import image_processor

    x, y, w, h = image_processor.set_roi(plane, rect)
    if mask is None and min_threshold <= 0 and max_threshold >= 255 and w > 0 and h > 0:
        box = np.asarray(plane.pixels[y:y + h, x:x + w], dtype=np.uint8)
        hist = np.bincount(box.ravel(), minlength=256).astype(np.float64)
        lut = (
            np.asarray(c_table, dtype=np.float64)[:256]
            if c_table is not None
            else np.arange(256, dtype=np.float64)
        ) + _DOUBLE_MIN_VALUE
        values = lut
        if c_table is not None:
            # ByteStatistics.java:135 samples only occupied bins. Zero times NaN or
            # infinity would contaminate the sums, while a sampled NaN must propagate.
            occupied = hist > 0
            hist = hist[occupied]
            values = lut[occupied]
        values2 = values * values
        sum1 = float(np.dot(hist, values))
        sum2 = float(np.dot(hist, values2))
        sum3 = float(np.dot(hist, values * values2))
        sum4 = float(np.dot(hist, values2 * values2))
        xs_1d = np.arange(x, x + w, dtype=np.float64)
        ys_1d = np.arange(y, y + h, dtype=np.float64)
        if c_table is None:
            col_int = box.sum(axis=0, dtype=np.int64).astype(np.float64)
            row_int = box.sum(axis=1, dtype=np.int64).astype(np.float64)
            xsum = float(np.dot(xs_1d, col_int + (h * _DOUBLE_MIN_VALUE)))
            ysum = float(np.dot(ys_1d, row_int + (w * _DOUBLE_MIN_VALUE)))
        else:
            mapped = lut[box]
            xsum = float(np.dot(xs_1d, mapped.sum(axis=0)))
            ysum = float(np.dot(ys_1d, mapped.sum(axis=1)))
        _finish_moments(st, sum1, sum2, sum3, sum4, xsum, ysum, cal)
        return
    xs, ys, keep = _centroid_grid(plane, rect, mask)
    raw = np.asarray(plane.pixels[ys, xs], dtype=np.int64) & 0xFF
    in_band = keep & (raw >= min_threshold) & (raw <= max_threshold)
    vals = (
        np.asarray(c_table, dtype=np.float64)[raw]
        if c_table is not None
        else raw.astype(np.float64)
    ) + _DOUBLE_MIN_VALUE
    _accumulate_moments(st, vals, xs, ys, in_band, cal)


def _calculate_moments_short(st: ImageStatistics, plane, rect, mask, cal,
                             min_threshold: int, max_threshold: int, c_table) -> None:
    """`ShortStatistics.calculateMoments`, `ShortStatistics.java:171-207`."""
    xs, ys, keep = _centroid_grid(plane, rect, mask)
    iv = np.asarray(plane.pixels[ys, xs], dtype=np.int64) & 0xFFFF
    in_band = keep & (iv >= min_threshold) & (iv <= max_threshold)
    vals = (
        np.asarray(c_table, dtype=np.float64)[iv]
        if c_table is not None
        else iv.astype(np.float64)
    )
    _accumulate_moments(st, vals, xs, ys, in_band, cal)


def _calculate_moments_float(st: ImageStatistics, plane, rect, mask, cal,
                             min_threshold: float, max_threshold: float) -> None:
    """`FloatStatistics.calculateMoments`, `FloatStatistics.java:135-170`."""
    xs, ys, keep = _centroid_grid(plane, rect, mask)
    vals = np.asarray(plane.pixels[ys, xs], dtype=np.float64) + _DOUBLE_MIN_VALUE
    in_band = keep & (vals >= min_threshold) & (vals <= max_threshold)
    _accumulate_moments(st, vals, xs, ys, in_band, cal)


def _calculate_moments_color(st: ImageStatistics, plane, rect, mask, cal) -> None:
    """`ColorStatistics.calculateMoments`, `ColorStatistics.java:38-70`."""
    from pyfiji.ij1 import image_processor

    xs, ys, keep = _centroid_grid(plane, rect, mask)
    pv = image_processor.pixel_values(plane)
    vals = np.asarray(pv[ys, xs], dtype=np.float64)
    _accumulate_moments(st, vals, xs, ys, keep, cal)


def _calculate_median(st: ImageStatistics, hist, first: int, last: int, cal) -> None:
    """`ImageStatistics.calculateMedian`, `ImageStatistics.java:261-274`."""
    if st.pixel_count == 0 or first < 0 or last > len(hist):
        st.median = math.nan
        return
    total = 0.0
    i = first - 1
    half = st.pixel_count / 2.0
    while True:
        i += 1
        total += float(hist[i])
        if not (total <= half and i < last):
            break
    st.median = float(cal.get_c_value_int(i)) if cal is not None else float(i)


def _get_float_median(st: ImageStatistics, plane, rect, mask,
                      min_threshold: float, max_threshold: float) -> None:
    """`FloatStatistics.getMedian`, `FloatStatistics.java:228-262`."""
    if st.pixel_count == 0:
        st.median = math.nan
        return
    from pyfiji.ij1 import image_processor

    x, y, w, h = image_processor.set_roi(plane, rect)
    box = np.asarray(plane.pixels[y:y + h, x:x + w], dtype=np.float32)
    if mask is not None:
        keep = np.asarray(image_processor.set_roi_mask(plane, rect, mask))
        if keep.shape == box.shape:
            box = box[keep != 0]
    flat = box.reshape(-1)
    valid = flat[(flat >= min_threshold) & (flat <= max_threshold)]
    if valid.size != st.pixel_count:
        st.median = math.nan
        return
    sorted_vals = np.sort(valid)
    middle = len(sorted_vals) // 2
    if (len(sorted_vals) & 1) == 0:
        st.median = float(
            np.float32((sorted_vals[middle - 1] + sorted_vals[middle]) / np.float32(2.0))
        )
    else:
        st.median = float(sorted_vals[middle])


def _calculate_area_fraction(st: ImageStatistics, plane, hist,
                             threshold=None) -> None:
    """`ImageStatistics.calculateAreaFraction`, `ImageStatistics.java:276-293`."""
    if threshold is not None and threshold[0] != NO_THRESHOLD:
        t1 = int(round(threshold[0]))
        t2 = int(round(threshold[1]))
    else:
        t1 = int(round(getattr(plane, "min_threshold", NO_THRESHOLD)))
        t2 = int(round(getattr(plane, "max_threshold", NO_THRESHOLD)))
    hist_arr = np.asarray(hist, dtype=np.int64)
    total = int(hist_arr.sum())
    if t1 == int(NO_THRESHOLD):
        nonzero = total - int(hist_arr[0]) if hist_arr.size else 0
    else:
        lo = max(0, t1)
        hi = min(len(hist_arr) - 1, t2)
        nonzero = int(hist_arr[lo:hi + 1].sum()) if hi >= lo else 0
    st.area_fraction = _div(nonzero * 100.0, float(total))


def _calculate_float_area_fraction(st: ImageStatistics, plane, rect, mask,
                                   threshold=None) -> None:
    """`FloatStatistics.calculateAreaFraction`, `FloatStatistics.java:200-226`."""
    from pyfiji.ij1 import image_processor

    if threshold is not None and threshold[0] != NO_THRESHOLD:
        t1 = np.float32(threshold[0])
        t2 = np.float32(threshold[1])
    else:
        t1 = np.float32(getattr(plane, "min_threshold", NO_THRESHOLD))
        t2 = np.float32(getattr(plane, "max_threshold", NO_THRESHOLD))
    no_thresh = bool(t1 == np.float32(NO_THRESHOLD))
    x, y, w, h = image_processor.set_roi(plane, rect)
    box = np.asarray(plane.pixels[y:y + h, x:x + w], dtype=np.float32)
    if mask is not None:
        keep = np.asarray(image_processor.set_roi_mask(plane, rect, mask))
        if keep.shape == box.shape:
            box = box[keep != 0]
    flat = box.reshape(-1)
    total = int(flat.size)
    if no_thresh:
        count = int((flat != np.float32(0.0)).sum())
    else:
        count = int(((flat >= t1) & (flat <= t2)).sum())
    st.area_fraction = _div(count * 100.0, float(total))


# ---------------------------------------------------------------------------
# ImageStatistics.getCentroid, four overrides ([#518](https://github.com/aseeber/PyFiji/
# issues/518)) — the FIRST of the eight shape and moment options this module fills, and the
# only one of the eight that reads no pixel on three of its four paths.
#
# **The four differ in one term and the term is the threshold test.** The base
# (`ImageStatistics.java:187-207`, which `ColorStatistics` calls at `:31`) has none at all;
# `Byte` and `Short` compute a `limit` flag and skip the test when it is false; `Float` has
# no flag and tests every pixel unconditionally. Everything else — the absolute `x`/`y`
# accumulation, the `+0.5`, the calibration pair — is the same four statements in all four.
#
# So on the option word this port reaches them with (no `LIMIT`, so `minThreshold`/
# `maxThreshold` are the type's full range), **three of the four never look at a pixel**: the
# byte path's `limit` is `0>0 || 255<255`, false; the base path has no test; and the float
# path's `-Float.MAX_VALUE <= v <= Float.MAX_VALUE` excludes NaN and both infinities and
# nothing else. The 16-bit path is the exception and it is not an obvious one — see
# `_get_centroid_short`.
# ---------------------------------------------------------------------------

def _centroid_grid(plane, rect, mask):
    """`ry/rh/rx/rw` and the mask, as the four loops read them.

    ij1 walks `y` from `ry` to `ry+rh` and `x` from `rx` to `rx+rw` and accumulates the
    **absolute** coordinates, so the sums are of image coordinates and not of offsets into
    the box. `mi = my*rw` indexes the mask row-major over that same rectangle, which is
    `image_processor.set_roi_mask`'s `(rh, rw)` shape — the one `get_histogram` above takes.

    Returns `(xs, ys, keep)`, all `(rh, rw)`. `keep` is the mask with its zero entries
    dropped, or all-true where there is none: `mask==null` is the whole box, which is the
    state `ImagePlus.getProcessor` leaves a fresh read in (`ImagePlus.java:972-975` sets the
    *rectangle* and nothing else, and `ImageProcessor.setRoi(int,int,int,int)` keeps a mask
    only while the sizes still match, `ImageProcessor.java:878-879`). So a **non-rectangular** overlay element measured
    through `OverlayCommands.measure` has its bounding box's centroid and not its shape's —
    ij1's own behaviour on that path, kept.
    """
    from pyfiji.ij1 import image_processor

    rx, ry, rw, rh = image_processor.set_roi(plane, rect)
    ys, xs = np.mgrid[ry:ry + rh, rx:rx + rw]
    if mask is None:
        keep = np.ones((rh, rw), dtype=bool)
    else:
        box = np.asarray(image_processor.set_roi_mask(plane, rect, mask))
        keep = (box != 0) if box.shape == (rh, rw) else np.ones((rh, rw), dtype=bool)
    return xs, ys, keep


def _finish_centroid(st: ImageStatistics, xs, ys, keep, cal) -> None:
    """The four statements every override ends with — `ImageStatistics.java:201-206` and the
    same four at `ByteStatistics.java:115-120`, `ShortStatistics.java:163-168` and
    `FloatStatistics.java:192-197`.

        xCentroid = xsum/count+0.5;
        yCentroid = ysum/count+0.5;
        if (cal!=null) { xCentroid = cal.getX(xCentroid); yCentroid = cal.getY(yCentroid, height); }

    **`count` is 0 on an empty selection and the division is not guarded**, so both come out
    `NaN` — `_div`'s case, and the one this module already carries for `mean`. Nothing above
    repairs it and `OverlayCommands.measure` then asks `roi0.contains((int)NaN, (int)NaN)`,
    which is `contains(0, 0)` in Java because `(int)NaN` is 0.

    **The sums are taken with `int64` and then widened**, not accumulated one `double` add at
    a time as Java does. That is exact rather than close: every term is a non-negative
    integer coordinate, so the running total is an integer throughout and a `double` holds it
    without loss up to 2**53 — a 64-bit sum of image coordinates cannot reach that. The
    reason `_get_raw_statistics` above *does* loop is that its terms are `i*count` and
    `i*i*count` in `double`, where the order decides the last bit; here there is no such
    term.

    `cal.getY` is the **two-argument** overload, as every one of the four writes it, so the
    *Invert Y Coordinates* bit is consulted — `get_y_with_height`, which `_setup` takes for
    `roi_y` one method up and for the same reason.
    """
    count = int(keep.sum())
    xsum = float(np.asarray(xs, dtype=np.int64)[keep].sum())
    ysum = float(np.asarray(ys, dtype=np.int64)[keep].sum())
    st.x_centroid = _div(xsum, float(count)) + 0.5
    st.y_centroid = _div(ysum, float(count)) + 0.5
    if cal is not None:
        st.x_centroid = cal.get_x(st.x_centroid)
        st.y_centroid = cal.get_y_with_height(st.y_centroid, st.height)


def _get_centroid(st: ImageStatistics, plane, rect, mask, cal) -> None:
    """`ImageStatistics.getCentroid(ImageProcessor)`, `:187-207` — the base, and the one
    `ColorStatistics` calls (`ColorStatistics.java:31`).

    **It reads `ip.getMaskArray()` and nothing else**, so an RGB image's centroid is the
    centroid of the *selection's shape*, with no reference to any pixel value. That is why
    there is no threshold pair in the signature: the three subclasses that take one take it
    to implement the `LIMIT` bit, and the base never had one to implement.
    """
    xs, ys, keep = _centroid_grid(plane, rect, mask)              # :188-200
    _finish_centroid(st, xs, ys, keep, cal)                      # :201-206


def _get_centroid_byte(st: ImageStatistics, plane, rect, mask, cal,
                       min_threshold: int, max_threshold: int) -> None:
    """`ByteStatistics.getCentroid(ip, minThreshold, maxThreshold)`, `:88-121`.

        boolean limit = minThreshold>0 || maxThreshold<255;

    **The flag is computed from the pair and not from the `LIMIT` bit**, which is a
    distinction with no difference on the byte path: the pair is `(0, 255)` whenever `LIMIT`
    is clear (`ByteStatistics.java:24-26`) and `(0, 255)` makes both disjuncts false. So the
    `else` arm at `:106-110` — count the mask and nothing else — is the only one this port
    reaches, and it is the base method's loop spelled a second time.

    The thresholded arm is transcribed rather than dropped because the pair is a parameter
    here: `get_statistics` refuses the `LIMIT` bit by name on a `Plane`, but
    `_limit_to_threshold`'s three `StackStatistics` callers are handed an `ImagePlus` and do
    read a threshold, and a fourth caller on that side would arrive here with a real pair.
    """
    xs, ys, keep = _centroid_grid(plane, rect, mask)              # :89-98
    limit = min_threshold > 0 or max_threshold < 255              # :91
    if limit:                                                     # :99-105
        box = np.asarray(plane.pixels, dtype=np.int64)
        v = box[ys, xs] & 255                                     # :100
        keep = keep & (v >= min_threshold) & (v <= max_threshold)  # :101
    _finish_centroid(st, xs, ys, keep, cal)                      # :115-120


def _get_centroid_short(st: ImageStatistics, plane, rect, mask, cal,
                        min_threshold: int, max_threshold: int) -> None:
    """`ShortStatistics.getCentroid(ip, minThreshold, maxThreshold)`, `:136-169`.

        boolean limit = minThreshold>0 || maxThreshold<65535;

    **This is the one of the four whose `limit` is true on the option word this port uses,
    and the reason is the histogram's length rather than any threshold.** `ShortStatistics`'
    constructor sets `maxThreshold=65535` with `LIMIT` clear (`:26-28`) and then clamps it at
    `:38-39`:

        if (maxThreshold>hist.length-1) maxThreshold = hist.length-1;

    `hist` is `getHistogram2()`'s `max(brightest+1, 256)` array on any roi under 250000
    pixels, so `maxThreshold` comes out as the **brightest pixel in the selection** (or 255),
    which is below 65535 for every real 16-bit image. The flag is therefore true, the
    thresholded arm runs, and `v>=0 && v<=brightest` admits every pixel in the box by
    construction — so the answer is the base method's and the path is not.

    That matters for a reader rather than for a number, and it is why the arm is spelled out:
    a transcription that read `limit` as *"the LIMIT bit was set"* would take the other
    branch here and still agree on every specimen.
    """
    xs, ys, keep = _centroid_grid(plane, rect, mask)              # :137-146
    limit = min_threshold > 0 or max_threshold < 65535            # :139
    if limit:                                                     # :147-153
        box = np.asarray(plane.pixels, dtype=np.int64)
        v = box[ys, xs] & 0xFFFF                                  # :148
        keep = keep & (v >= min_threshold) & (v <= max_threshold)  # :149
    _finish_centroid(st, xs, ys, keep, cal)                      # :163-168


def _get_centroid_float(st: ImageStatistics, plane, rect, mask, cal,
                        min_threshold: float, max_threshold: float) -> None:
    """`FloatStatistics.getCentroid(ip, minThreshold, maxThreshold)`, `:172-198`.

    **No `limit` flag.** The float override tests `v>=minThreshold && v<=maxThreshold` on
    every pixel whatever the pair is, and with the pair at `±Float.MAX_VALUE` that test is
    still not vacuous: `NaN` fails the first comparison and `±Infinity` fails one of the two,
    exactly as `_float_statistics`' own scan does (`FLOAT_MAX`'s note). So a float selection
    full of NaN has `count==0` and a `NaN` centroid, where the same selection on an 8-bit
    image has the box's centre.
    """
    xs, ys, keep = _centroid_grid(plane, rect, mask)              # :173-181
    v = np.asarray(plane.pixels, dtype=np.float64)[ys, xs]        # :182
    keep = keep & (v >= min_threshold) & (v <= max_threshold)     # :183
    _finish_centroid(st, xs, ys, keep, cal)                      # :192-197


# ---------------------------------------------------------------------------
# StackStatistics.java — one constructor, three whole methods behind it.
# ---------------------------------------------------------------------------

def stack_statistics(imp, n_bins: int = 256, x_min: float = 0.0,
                     x_max: float | None = None) -> ImageStatistics:
    """`StackStatistics(ImagePlus)` and `(ImagePlus, int, double, double)`, `:13-28`.

        if ((bits==8||bits==24) && nBins==256 && xMin==0.0 && xMax==256.0)
            sum8BitHistograms(imp);
        else if (bits==16 && nBins==256 && xMin==0.0 && xMax==0.0
                 && !imp.getCalibration().calibrated())
            sum16BitHistograms(imp);
        else
            doCalculations(imp, nBins, xMin, xMax);

    **Three methods, not three branches of one.** `ContrastEnhancer` reaches this through
    the one-argument constructor only (`ContrastEnhancer.java:103`, `:260`), whose `xMax`
    is `256.0` for 8-bit and RGB and `0.0` for everything else (`:14`) — so the depth
    alone picks the method, and all three are transcribed because all three are reachable
    from the `Use stack histogram` checkbox.

    `x_max=None` is that expression rather than a Python default, because the default
    depends on the image.
    """
    bits = imp.bit_depth()
    if x_max is None:                                    # :14
        x_max = 256.0 if bits in (8, 24) else 0.0
    st = ImageStatistics(None)
    st.stack_statistics = True                           # :21
    if bits in (8, 24) and n_bins == 256 and x_min == 0.0 and x_max == 256.0:
        _sum_8_bit_histograms(imp, st)                   # :23
    elif (bits == 16 and n_bins == 256 and x_min == 0.0 and x_max == 0.0
          and not _calibrated(imp)):
        _sum_16_bit_histograms(imp, st)                  # :25
    else:
        _do_calculations(imp, st, n_bins, x_min, x_max)  # :27
    return st


def _calibrated(imp) -> bool:
    """`imp.getCalibration().calibrated()`, the term that sends a *calibrated* 16-bit
    stack to `doCalculations` instead of to the histogram summer (`:24`).

    PyFiji's `Calibration` carries the function and the coefficients, so this routes
    calibrated 16-bit stacks through `_do_calculations` (`cal.get_raw_value` and
    `pixel_values` with `c_table`).
    """
    cal = getattr(imp, "calibration", None)
    return bool(cal is not None and getattr(cal, "calibrated", lambda: False)())


def _limit_to_threshold(imp) -> bool:
    """**The conjunction, not the bit** — `StackStatistics.java:32`+`:36`, `:164`+`:168`,
    `:246`+`:250`.

    All three methods read `(Analyzer.getMeasurements()&LIMIT)!=0` into a local and then spend
    it on a second term:

        if (limitToThreshold && ip.isThreshold())                                :36, :168
        if (limitToThreshold && ip.getMinThreshold()!=ImageProcessor.NO_THRESHOLD)      :250

    and `ImageProcessor.java:804-806` is `getMinThreshold()!=NO_THRESHOLD`, so the two
    spellings are one test. **A set bit over an unthresholded image changes nothing**, and
    that is measured rather than read: `docs/wayfinder/stack-statistics-reference.tsv`'s
    `limit` group drives all four corners on seven specimens, and the three corners without
    both halves are cell for cell identical.

    It took [#392](https://github.com/aseeber/PyFiji/issues/392) to find, because the one ij1
    caller that turns the bit on by itself is `ij.plugin.Stack_Statistics` — `:15` ORs it in
    and `:17` takes it back out, for the duration of one constructor. While that row was
    unbuilt, refusing here on the bit alone refused nothing anybody could reach; the moment it
    was built, refusing on the bit would have refused **the whole row**, on every image,
    including the two `docs/wayfinder/command-effects.tsv:192` recorded a click against — and
    both of those carry a threshold (`thr=51-199` and `thr=61259-62009`), so the band is not
    an edge case on this path. It is what the row is for.

    The threshold is read off the `ImagePlus` rather than off a `Plane`, and that asymmetry is
    ADR 0007's seam rather than a shortcut: `get_statistics` above still refuses the `LIMIT`
    bit by name, because its subject is a `Plane` and a `Plane` carries no threshold
    (`image_processor.py:15-17`). These three methods are handed the whole image, so they have
    what ij1 reads.

    ij1's own default word is `AREA+MEAN+MIN_MAX` = 19 (`Analyzer.java:40`), which the
    reference records as a measured cell (`analyzer.measurements` in the env table) rather
    than as an assumption. `analyzer.get_measurements()` is the same word here.
    """
    from pyfiji.ij1 import analyzer

    return bool(analyzer.get_measurements() & LIMIT) and bool(imp.is_threshold())


def _roi_mask(imp):
    """`ip.setRoi(imp.getRoi())`'s mask half — `ImageProcessor.java:909`, `roi.getMask()`.

    The two histogram summers call `ip.setRoi(roi)` inside the slice loop (`:179`, `:262`) and
    `doCalculations` takes `ip.getMaskArray()` once (`:45-46`); all three therefore count
    **inside the shape** and not inside its bounding box. The reference's `roi` group is the
    measurement — an `OvalRoi(2,1,4,5)` masks 16 of its 20 box pixels — and the `stats`
    group's oval rows count 272 where its rect rows count 340.

    `plugin_filter_runner.mask_of` is ij1's `ImagePlus.getMask()` with the rectangle's `None`
    and the oval's array built and the polygon family refusing by name — the same door
    `PlugInFilterRunner` uses, so a mask has one spelling in this port rather than two. A
    **line** selection answers `None` there and keeps its bounding box, which is ij1's answer
    too: `Roi.getMask()` is null for an open line, and the `roi` group records it.
    """
    from pyfiji.ij1 import plugin_filter_runner

    return plugin_filter_runner.mask_of(imp)


def _stack_planes(imp):
    """Every slice as a `Plane`, with the image's roi already applied as a rectangle.

    `sum8BitHistograms` does `if (roi!=null) ip.setRoi(roi)` **inside** the slice loop
    (`:179`) while `doCalculations` takes the mask once from slice 1 (`:45-46`). The
    difference is invisible with a rectangular selection and is not with a mask, so the
    two are spelled separately below rather than shared through this helper, which returns
    the planes and nothing else.
    """
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    return [stack.get_processor(i) for i in range(1, stack.size() + 1)]


def _copy_histogram(st: ImageStatistics, n_bins: int) -> None:
    """`copyHistogram`, `:193-202` — the `long[]` down to an `int[]`, clamped.

        if (count<=Integer.MAX_VALUE) histogram[i] = (int)count;
        else histogram[i] = Integer.MAX_VALUE;

    Unreachable on any specimen here — a bin would need 2^31 pixels in it — and
    transcribed because it is the one line that makes `histogram` a lossy view of
    `longHistogram` on a stack big enough, and a reader comparing the two fields needs to
    know which is which.
    """
    st.histogram = np.minimum(st.long_histogram[:n_bins], 2 ** 31 - 1).astype(np.int64)


def _sum_8_bit_histograms(imp, st: ImageStatistics) -> None:
    """`sum8BitHistograms`, StackStatistics.java:162-191.

    256 `long` bins summed over every slice, then the inherited byte arithmetic over the
    `long[]` — `getRawStatistics(long[], ...)` (`:204-231`) and
    `getRawMinAndMax(long[], ...)` (`:233-242`), which are re-declarations rather than
    overrides and differ from the `int[]` pair only in the accumulator's type.

    `median` is computed **unconditionally** here (`:188`), with no `MEDIAN` bit in sight,
    so it is transcribed with the rest — the one statistic outside `MIN_MAX|MODE` that
    this module fills, and it is filled because ij1 fills it and not because an option
    asked.
    """
    min_threshold, max_threshold = 0, 255                # :165-166
    if _limit_to_threshold(imp):                         # :168-171
        min_threshold = int(imp.min_threshold)
        max_threshold = int(imp.max_threshold)
    rect = imp.roi and imp.roi.bounds_rect()
    mask = _roi_mask(imp)
    st.long_histogram = np.zeros(256, dtype=np.int64)    # :174
    for plane in _stack_planes(imp):                     # :176-183
        st.long_histogram += get_histogram(plane, rect, mask)
    cal = getattr(imp, "calibration", None)              # :163
    st.pw, st.ph = 1.0, 1.0                              # :184
    _raw_statistics_long(st, min_threshold, max_threshold)           # :185
    _raw_min_and_max_long(st, min_threshold, max_threshold)          # :186
    _copy_histogram(st, 256)                             # :187
    st.median = _median_long(st, min_threshold, max_threshold, cal)  # :188


def _raw_statistics_long(st: ImageStatistics, min_threshold: int,
                         max_threshold: int) -> None:
    """`getRawStatistics(long[], int, int)`, `:204-231` — 256 sequential bins again.

    `maxCount` is a `long` here and is narrowed to the `int` field at `:222`, and
    `histMin`/`histMax` are pinned at 0 and 255 at `:229-230` exactly as the `int[]`
    twin does.
    """
    h = st.long_histogram
    if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
        total, acc, acc2, _i_acc, max_count, mode_bin = (
            _fijera_accel.stats_histogram_ordered(
                np.ascontiguousarray(h, dtype=np.int64),
                int(min_threshold), int(max_threshold),
                None, None, 0.0, 0, False,
            )
        )
        if max_count > 0:
            st.mode = mode_bin
    else:
        total = 0
        acc = 0.0
        acc2 = 0.0
        max_count = 0
        for i in range(min_threshold, max_threshold + 1):
            count = int(h[i])
            total += count
            acc += float(i) * count
            acc2 += (float(i) * float(i)) * count
            if count > max_count:                            # :217-220
                max_count = count
                st.mode = i
    st.max_count = max_count
    st.long_pixel_count = total
    st.pixel_count = total
    st.area = total * st.pw * st.ph
    st.mean = _div(acc, float(total))
    st.umean = st.mean
    st.dmode = float(st.mode)
    st._calculate_std_dev(float(total), acc, acc2)
    st.hist_min = 0.0                                    # :229
    st.hist_max = 255.0                                  # :230


def _raw_min_and_max_long(st: ImageStatistics, min_threshold: int,
                          max_threshold: int) -> None:
    """`getRawMinAndMax(long[], int, int)`, `:233-242` — the same two asymmetric guards."""
    h = st.long_histogram
    lo = min_threshold
    while h[lo] == 0 and lo < 255:
        lo += 1
    st.min = float(lo)
    hi = max_threshold
    while h[hi] == 0 and hi > 0:
        hi -= 1
    st.max = float(hi)


def _sum_16_bit_histograms(imp, st: ImageStatistics) -> None:
    """`sum16BitHistograms`, StackStatistics.java:244-281.

    A 65536-entry `long[]` summed over every slice — **always the full array**, because
    the summer calls `ip.getHistogram()` and not `getHistogram2()`, which is why the same
    16-bit image has a 60041-entry `histogram16` through `ShortStatistics` and a
    65536-entry one through here.

    Then `get16BitStatistics` (`:294-326`) bins those 65536 counts down to 256 with
    `binSize = (histMax-histMin+1)/nBins` over the **stack's** extremes, and finishes with
    `dmode = getMode(null)` — which is `histMin+mode*binSize` and not a raw value. That
    is the second of the two spellings of the mode this module's header is about.
    """
    min_threshold, max_threshold = 0, 65535              # :247-248
    if _limit_to_threshold(imp):                         # :250-253
        min_threshold = int(imp.min_threshold)
        max_threshold = int(imp.max_threshold)
    hist16 = np.zeros(65536, dtype=np.int64)             # :256
    rect = imp.roi and imp.roi.bounds_rect()
    mask = _roi_mask(imp)
    for plane in _stack_planes(imp):                     # :258-266
        hist16 += get_histogram(plane, rect, mask)
    st.pw, st.ph = 1.0, 1.0                              # :267

    lo = min_threshold                                   # :283-292
    if 0 <= lo < 65536:
        nz_lo = np.flatnonzero(hist16[lo:65536])
        lo = int(lo + nz_lo[0]) if nz_lo.size else 65535
    while hist16[lo] == 0 and lo < 65535:
        lo += 1
    st.min = float(lo)
    hi = max_threshold
    if 0 <= hi < 65536:
        nz_hi = np.flatnonzero(hist16[:hi + 1])
        hi = int(nz_hi[-1]) if nz_hi.size else 0
    while hist16[hi] == 0 and hi > 0:
        hi -= 1
    st.max = float(hi)

    # `get16BitStatistics(hist, (int)min, (int)max)`, `:294-326`.
    lo_i, hi_i = int(st.min), int(st.max)
    st.n_bins = 256                                      # :299
    st.hist_min = float(lo_i)                            # :300
    st.hist_max = float(hi_i)                            # :301
    st.bin_size = (st.hist_max - st.hist_min + 1) / st.n_bins        # :302
    scale = 1.0 / st.bin_size                            # :303
    h_min = int(st.hist_min)                             # :304
    st.long_histogram = np.zeros(st.n_bins, dtype=np.int64)          # :305
    total = 0
    acc = 0.0
    acc2 = 0.0
    st.max_count = 0                                     # :307
    if lo_i <= hi_i:
        if _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1":
            total, acc, acc2, _i_acc, _mc, _mb = _fijera_accel.stats_histogram_ordered(
                np.ascontiguousarray(hist16, dtype=np.int64),
                int(lo_i), int(hi_i), None,
                st.long_histogram, float(scale), int(h_min), False,
            )
        else:
            span = hist16[lo_i:hi_i + 1]
            nz = np.flatnonzero(span)
            if nz.size:                                          # :308-318
                counts = span[nz]                                # zero bins add +0.0 / +0: skipped
                counts_f = counts.astype(np.float64)
                vals = (nz + lo_i).astype(np.float64)
                total = int(counts.sum())
                # sequential left-to-right float64 sums, as Java's loop (np.sum is pairwise)
                acc = float(np.add.accumulate(vals * counts_f)[-1])
                acc2 = float(np.add.accumulate((vals * vals) * counts_f)[-1])
                idx = np.minimum((scale * (vals - h_min)).astype(np.int64), st.n_bins - 1)
                np.add.at(st.long_histogram, idx, counts)
    _copy_histogram(st, st.n_bins)                       # :319
    st.pixel_count = total                               # :320
    st.long_pixel_count = total
    st.area = total * st.pw * st.ph                      # :321
    st.mean = _div(acc, float(total))                    # :322
    st.umean = st.mean
    cal = getattr(imp, "calibration", None)              # :245
    st.dmode = _mode_long(st)                            # :324
    st._calculate_std_dev(float(total), acc, acc2)       # :325
    st.median = _median_long_array(st, hist16, min_threshold, max_threshold, cal)  # :270
    st.histogram16 = np.minimum(hist16, 2 ** 31 - 1).astype(np.int64)          # :271-278


def _mode_long(st: ImageStatistics, cal=None) -> float:
    """`StackStatistics.getMode(Calibration)`, `:328-345`.

        double tmode = histMin+mode*binSize;
        if (cal!=null) tmode = cal.getCValue(tmode);

    **No half-bin shift**, unlike `FloatStatistics.getMode`, and it writes `mode` — so a
    stack's `mode` is a bin index and its `dmode` is that index scaled back into pixel
    values. `narrow16` measures both spellings on one image: 0/60040 through
    `ShortStatistics` and 249/60039.87890625 through here.
    """
    h = st.long_histogram
    long_max_count = 0
    for i in range(st.n_bins):
        count = int(h[i])
        if count > long_max_count:
            long_max_count = count
            st.mode = i
    st.max_count = min(long_max_count, 2 ** 31 - 1)
    tmode = st.hist_min + st.mode * st.bin_size          # :342
    if cal is not None:                                  # :343
        tmode = float(cal.get_c_value(tmode))
    return tmode                                         # :344


def _median_long(st: ImageStatistics, first: int, last: int, cal=None) -> float:
    return _median_long_array(st, st.long_histogram, first, last, cal)


def _median_long_array(st: ImageStatistics, hist, first: int, last: int, cal=None) -> float:
    """`getMedian(long[], int, int, Calibration)`, `:347-358`.

        double sum = 0;
        int i = first-1;
        double halfCount = pixelCount/2.0;
        do { sum += hist[++i]; } while (sum<=halfCount && i<last);
        return cal!=null?cal.getCValue(i):i;

    A **do/while**, so `hist[first]` is always read even when the half-count is already
    met, and the walk stops on `sum>halfCount` rather than on `>=`. `pixelCount==0` or a
    `last` past the array returns NaN (`:349-350`).
    """
    if st.pixel_count == 0 or first < 0 or last > len(hist):
        return math.nan
    total = 0.0
    i = first - 1
    half = st.pixel_count / 2.0
    end = min(last + 1, len(hist))
    if first < end:                       # exact: integer counts < 2**53 sum without rounding
        csum = np.cumsum(np.asarray(hist[first:end], dtype=np.float64))
        k = int(np.searchsorted(csum, half, side="right"))
        if k < csum.size or end - 1 >= last:
            i = first + min(k, csum.size - 1)
            return float(cal.get_c_value_int(i)) if cal is not None else float(i)  # :357
    while True:
        i += 1
        total += float(hist[i])
        if not (total <= half and i < last):
            break
    return float(cal.get_c_value_int(i)) if cal is not None else float(i)  # :357


def _do_calculations(imp, st: ImageStatistics, n_bins: int, hist_min: float,
                     hist_max: float) -> None:
    """`doCalculations`, StackStatistics.java:30-160 — the third method, and the widest.

    Reached from the one-argument constructor by **32-bit stacks and calibrated 16-bit
    stacks**, because 8-bit and RGB take `sum8BitHistograms` and uncalibrated 16-bit takes
    `sum16BitHistograms`. Two passes over every pixel of every slice: one for the extremes,
    one for the histogram.

    Three things here differ from both summers:

      * **`binSize` has the `+1` for every depth except 32-bit** (`:149-151`), which is
        the same asymmetry `FloatStatistics` has and is spelled a second time here rather
        than shared.
      * **The mask is taken once**, from slice 1's processor after `ip.setRoi(imp.getRoi())`
        (`:45-46`), and then applied to every slice — so a stack whose slices could have
        had different masks does not.
      * `histMin==0 && histMax==0` is `fixedRange` false (`:77`), and then the *data's*
        extremes become the range (`:110-111`); a fixed range clamps `min`/`max` into it
        instead (`:107-108`).
    """
    from pyfiji.ij1 import float_processor, image_processor

    cal = getattr(imp, "calibration", None)                          # :35
    c_table = cal.c_table() if cal is not None else None             # :47
    min_threshold, max_threshold = -FLOAT_MAX, FLOAT_MAX             # :33-34
    if _limit_to_threshold(imp):                                     # :36-39
        min_threshold = float(cal.get_c_value(imp.min_threshold)
                              if cal is not None else imp.min_threshold)
        max_threshold = float(cal.get_c_value(imp.max_threshold)
                              if cal is not None else imp.max_threshold)
    st.n_bins = n_bins                                               # :40
    st.hist_min = hist_min                                           # :41
    st.hist_max = hist_max                                           # :42
    planes = _stack_planes(imp)
    rect = imp.roi and imp.roi.bounds_rect()
    mask = _roi_mask(imp)                                            # :46
    x, y, w, h = image_processor.set_roi(planes[0], rect)
    st.long_histogram = np.zeros(st.n_bins, dtype=np.int64)          # :48
    st.pw, st.ph = 1.0, 1.0                                          # :71-72
    st.roi_x, st.roi_y = float(x), float(y)                          # :73-74
    st.roi_width, st.roi_height = float(w), float(h)                 # :75-76
    st.width, st.height = planes[0].width, planes[0].height
    fixed_range = st.hist_min != 0 or st.hist_max != 0.0             # :77

    # **The mask is taken once and applied to every slice** (`:46`, `:91`, `:127`), which is
    # the difference between this method and the two summers: they re-ask the roi per slice.
    # Invisible with a rectangle, and not with a shape.
    keep = None
    if mask is not None:
        keep = np.asarray(image_processor.set_roi_mask(planes[0], rect, mask))
    boxes = []
    for p in planes:
        if c_table is not None and p.image_type in (GRAY8, COLOR_256, GRAY16):
            p = image_processor.Plane(
                p.pixels, p.image_type, p.dmin, p.dmax, p.palette, c_table)  # :122
        # `v = ip.getPixelValue(x,y)` (`:92`, `:131`) — **four overrides**, which is why
        # this is `pixel_values` and not `p.pixels`: on an RGB stack the raw array is a
        # packed `0xAARRGGBB` and the value ij1 bins is `ColorProcessor.java:402-413`'s
        # grey. ij1 reads the `float` into a `double`, so the widen here is the cast.
        box = np.asarray(image_processor.pixel_values(p)[y:y + h, x:x + w],
                         dtype=np.float64)
        boxes.append(box[keep != 0].reshape(-1) if keep is not None
                     and keep.shape == box.shape else box.reshape(-1))
    roi_min = float(np.finfo(np.float64).max)                        # :80
    roi_max = -float(np.finfo(np.float64).max)                       # :81
    for flat in boxes:                                               # :82-103
        inside = (flat >= min_threshold) & (flat <= max_threshold)
        if inside.any():
            roi_min = min(roi_min, float(flat[inside].min()))
            roi_max = max(roi_max, float(flat[inside].max()))
    st.min = roi_min                                                 # :104
    st.max = roi_max                                                 # :105
    if fixed_range:                                                  # :106-109
        st.min = max(st.min, st.hist_min)
        st.max = min(st.max, st.hist_max)
    else:
        st.hist_min = st.min                                         # :110-111
        st.hist_max = st.max

    scale = _div(float(st.n_bins), st.hist_max - st.hist_min)        # :115
    total = 0
    acc = 0.0
    acc2 = 0.0
    for flat in boxes:                                               # :119-142
        counted = ((flat >= min_threshold) & (flat <= max_threshold)
                   & (flat >= st.hist_min) & (flat <= st.hist_max))
        kept = flat[counted]
        total += int(kept.size)
        acc += float(kept.sum())
        acc2 += float((kept * kept).sum())
        if kept.size:
            # `scale` is `+inf` over a single-valued range and `kept - histMin` is then 0,
            # so this is `inf*0.0` — `NaN`, which `java_int` turns into 0, exactly as
            # `_float_statistics` records one class up. numpy warns where Java is silent.
            with np.errstate(invalid="ignore"):
                index = float_processor.java_int(scale * (kept - st.hist_min))
            index = np.where(index >= st.n_bins, st.n_bins - 1, index)
            st.long_histogram += np.bincount(index.astype(np.int64),
                                             minlength=st.n_bins).astype(np.int64)
    st.long_pixel_count = total                                      # :143
    st.pixel_count = total
    st.area = total * st.pw * st.ph                                  # :144
    st.mean = _div(acc, float(total))                                # :145
    st._calculate_std_dev(float(total), acc, acc2)                   # :146
    if cal is not None:                                              # :147-148
        st.hist_min = float(cal.get_raw_value(st.hist_min))
        st.hist_max = float(cal.get_raw_value(st.hist_max))
    st.bin_size = (st.hist_max - st.hist_min + 1) / st.n_bins        # :149
    if imp.bit_depth() == 32:                                        # :150-151
        st.bin_size = (st.hist_max - st.hist_min) / st.n_bins
    # `:152-154` — the one line that is about a *number* rather than a depth:
    #
    #     if (histMin==0.0 && histMax==256.0 && (bits==8||bits==24)) histMax = 255.0;
    #
    # `256.0` is the *Stack histogram* range `Histogram.run:57` writes, and `binSize` two
    # lines up has already been computed from it — so this undoes the extra unit for the
    # axis without touching the bins. Reaching it needs **both** boxes: tick
    # *Stack histogram* and type a bin count other than 256, because `nBins==256` with
    # that range is `:22`'s first arm and goes to `sum8BitHistograms` instead. Neither
    # specimen of `command-effects.tsv:356` reaches it (a click leaves the checkbox
    # false, so `run:60` writes `useImageMinAndMax` and the range is the display range).
    if st.hist_min == 0.0 and st.hist_max == 256.0 and imp.bit_depth() in (8, 24):
        st.hist_max = 255.0                                          # :153
    st.dmode = _mode_long(st, cal)                                   # :155
    _copy_histogram(st, st.n_bins)                                   # :156
    # `:157` is `getMedian(longHistogram, (int)minThreshold, (int)maxThreshold, cal)`, and
    # `minThreshold` here is `-Float.MAX_VALUE` — whose `(int)` cast **saturates** to
    # `Integer.MIN_VALUE` rather than wrapping. So `first<0` at `:349` is true and this
    # method always returns NaN through this door, where both histogram summers pass 0 and
    # get a real median. Transcribed as the NaN it is rather than as the median it looks
    # like it should be.
    st.median = _median_long(st, int(float_processor.java_int(min_threshold)),
                             int(float_processor.java_int(max_threshold)), cal)  # :157
