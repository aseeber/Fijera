"""TRANSCRIPTION — ij/gui/ProfilePlot.java: the class, as far as a rectangle goes.

~~**This is not the class, and the class is a declared mechanism.**~~
[#570](https://github.com/aseeber/PyFiji/issues/570) built the constructor, the two
area-selection profile arms and `getPlot`, so the paragraphs below about *what is here is
the pair of statics* are the module's own history and are kept struck through rather than
deleted — they are the argument for where the statics live, and that argument is unchanged.

    ProfilePlot(imp, vertical)      :45-87     the guard, the units and all four arms
    get_straight_line_profile       :184-200   a straight line (1px or wide via Straightener)
    get_irregular_profile           :249-295   a polyline/freeline walked at 0.01-pixel steps
    get_wide_line_profile           :297-321   a wide line/polyline/freeline via Straightener
    get_column_average_profile      :223-240   a rectangle, averaged down its columns
    get_row_average_profile         :202-221   the same rectangle, averaged across its rows
    get_plot()                      :117-138   the labels, the x values and the Plot
    get_profile() / get_min/max     :149-165, :323-337
    get_plot_size()                 :93-108    window sizing via GUI.getMaxWindowBounds

The wide-line arm (`getWideLineProfile:297-321`) and `Straightener` were wired in B27-4,
retiring `NOT_TRANSCRIBED["line"]`. Both specimens of `command-effects.tsv:357` carry a
rectangular selection, so what the committed cell measures is the `else` at `:80-81`.

~~**This is not the class, and the class is a declared mechanism.**~~
`command_survey.MECHANISM_NAMES` has carried `ij.gui.ProfilePlot` since
[#290](https://github.com/aseeber/PyFiji/issues/290), where `Analyze ▸ Gels`' plot rows named
it, and `mechanism_reach.SITES` points at the two members those rows reach —
`ProfilePlot.<init>` (`:37,46`) and `getProfile` (`:149-151`).
[#325](https://github.com/aseeber/PyFiji/issues/325) adds a fourth row on the same name,
`Analyze ▸ Plot Profile` — ~~*a fourth*~~ **a second since
[#509](https://github.com/aseeber/PyFiji/issues/509)**, which found that the three rows #290
named it for reach neither of those two sites: `GelAnalyzer.java:124-127` returns on the
no-first-lane guard above every arm that constructs a `ProfilePlot`, so `mechanism_reach.SITES`
was pointing at members no Gels row arrives at. The name is still carried and is still owed —
`Plot Profile` and `Plot XY Profile` are behind it — but it has been owed by two labels rather
than five for as long as the guard has been there. And **neither site is transcribed here**:
what is here is the pair of
`private static double`s the class keeps for its y-axis, because a *different* row writes them
from a *different* submenu and that row can be read without the plotter.

    fixedMin   :18   set by ProfilePlot.setMinAndMax  (:168-172)
    fixedMax   :19   read by getFixedMin/getFixedMax  (:175-182)

`Edit ▸ Options ▸ Plots...` — `Profiler.doOptions` — reads both at `:47-48` to fill *Minimum Y*
and *Maximum Y*, and writes both back at `:108`. That is the whole of this module's reason to
exist, and it is `plot_window.py`'s reason one class over: the setting and its reader are
different rows' work, so the state goes where ij1 declares it and the mechanism keeps its name.

WHAT (0, 0) MEANS, AND WHY IT IS NOT A DEFAULT
==============================================
`getFixedMin`'s javadoc says *"Auto-scaling is used if min=max=0"*, so the pair is a **sentinel
and not a range**: zero-to-zero is off, anything else is a fixed axis. `Profiler.doOptions`
carries that convention in three statements a reader would otherwise take for arithmetic —
`:49` derives *Fixed y-axis scale*'s tick from `ymin!=0.0 || ymax!=0.0` rather than storing it,
`:98` turns the box back on when the user typed a limit without ticking it, and `:100-102`
zeroes both when it is off. There is no fourth field; the checkbox is the two numbers.

**No preference site in either direction.** Both are plain statics with no load line and no
save line, so every launch of ij1 starts auto-scaled — which is worth stating because
`PlotWindow.savePreferences` looks like it persists them: `:779-780` reads both into locals
named `min` and `max` and then never mentions either again (the word it builds at `:784-786`
has one bit in it and it is `INTERPOLATE`). Two dead locals are the whole residue of whatever
used to write them. `prefs.PLOT_OPTIONS`' note has the rest of that key's arithmetic.

`IJ.register(ProfilePlot.class)` at `:171` is not transcribed: it is ij1's class-unloading
guard (`IJ.java`'s `classes` vector, so a plugin class that owns statics is not garbage
collected between runs), and Python module state has no equivalent problem to guard against.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_processor

#: `ProfilePlot.MIN_WIDTH` / `ASPECT_RATIO`, `ProfilePlot.java:14-15` — package-private, and
#: read by `getPlotSize` (`:93-108`).
MIN_WIDTH = 350
ASPECT_RATIO = 0.5

NOT_TRANSCRIBED: dict[str, str] = {}

#: `ProfilePlot.fixedMin` / `fixedMax`, `:18-19`. `private static double`, declared — so
#: `0.0`, which is `getFixedMin`'s documented *auto-scale* sentinel and not a limit.
#:
#: Module-level rather than lazy, unlike `plot_window`'s four: there is no preference behind
#: them, so nothing here can be served too early and `prefs.PrefsLoadedTooLate` has nothing
#: to say about it.
_fixed_min: float = 0.0
_fixed_max: float = 0.0


def set_min_and_max(min_value: float, max_value: float) -> None:
    """`ProfilePlot.setMinAndMax`, ProfilePlot.java:168-172.

        public static void setMinAndMax(double min, double max) {
            fixedMin = min;
            fixedMax = max;
            IJ.register(ProfilePlot.class);
        }

    **No validation of any kind** — not a `min<=max` test, not a NaN test. The ordering is
    imposed by the *caller*: `Profiler.doOptions:103-107` swaps them when `ymin>ymax`, so a
    macro or plugin reaching this method directly can leave the pair inverted and nothing
    here will say so. Transcribed as the plain pair of assignments it is; `IJ.register` is
    the module docstring's named absence.
    """
    global _fixed_min, _fixed_max
    _fixed_min = min_value                                      # :169
    _fixed_max = max_value                                      # :170


def get_fixed_min() -> float:
    """`ProfilePlot.getFixedMin`, ProfilePlot.java:175-177."""
    return _fixed_min


def get_fixed_max() -> float:
    """`ProfilePlot.getFixedMax`, ProfilePlot.java:180-182."""
    return _fixed_max


def reset() -> None:
    """Not ij1's — `plot_window.reset`'s contract: a class loaded once has no reset and
    tests need one, and these two outlive the row that wrote them exactly the way
    [#222](https://github.com/aseeber/PyFiji/issues/222) is about — a test that drove
    `Plots...` would hand the next one a fixed axis.

    **A cancel is not one of the ways that happens**, and it is worth saying because
    `setMinAndMax` looks like a late write — `:108` is the last assignment in the method,
    thirty-five lines past `showDialog` — but `wasCanceled` returns at `:74-75`, so *every*
    write in `doOptions` is behind that guard and a cancelled row leaves nothing at all.
    """
    global _fixed_min, _fixed_max
    _fixed_min = 0.0
    _fixed_max = 0.0


# ---------------------------------------------------------------------------
# The class (#570)
# ---------------------------------------------------------------------------

def get_column_average_profile(rect, plane) -> np.ndarray:
    """`:223-240` — **`public static`, and it is the one arm `Plot Profile` measures.**

        for (int y=rect.y; y<rect.y+rect.height; y++) {
            aLine = ip.getLine(rect.x, y, rect.x+rect.width-1, y);
            for (int i=0; i<aLine.length; i++)
                if (!Double.isNaN(aLine[i])) { profile[i] += aLine[i]; counts[i]++; }
        }

    The NaN test and the per-column `counts` are not decoration: a float image with NaNs
    averages each column over the rows that *have* a value, so a column of all-NaN divides
    by zero and comes back NaN rather than 0. Kept rather than collapsed to a mean, because
    the collapse agrees on every integer image and on no float one.

    `ip.setInterpolate(false)` at `:227` is why this arm never resamples: the row is read
    at `n+1` samples with `xinc` exactly 1 (`image_processor.get_line`'s own note).
    """
    x, y, w, h = (int(v) for v in rect)
    profile = np.zeros(w, dtype=np.float64)                     # :224
    counts = np.zeros(w, dtype=np.int64)                        # :225
    for row in range(y, y + h):                                 # :228-236
        a_line = image_processor.get_line(plane, x, row, x + w - 1, row, False)
        finite = ~np.isnan(a_line)
        profile[:w] += np.where(finite[:w], a_line[:w], 0.0)
        counts[:w] += finite[:w]
    with np.errstate(invalid="ignore", divide="ignore"):
        return profile / counts                                 # :237-238


def get_row_average_profile(rect, cal, plane) -> tuple[np.ndarray, float]:
    """`:202-221` — the vertical plot, and it is the **only** profile arm that rewrites
    `xInc`.

    `:218-219` sets the x increment to `cal.pixelHeight` because the profile now runs down
    the selection rather than across it, so a calibrated image's vertical profile is in the
    *other* axis' units. Returns the pair rather than mutating, which is this port's way of
    carrying an out-parameter.

    Reached when `Prefs.verticalProfile` is on or Alt is held (`Profiler.java:19`); neither
    is true of any committed cell, so this arm is built and ungraded by a digest.
    """
    x, y, w, h = (int(v) for v in rect)
    profile = np.zeros(h, dtype=np.float64)                     # :203
    counts = np.zeros(h, dtype=np.int64)                        # :204
    for col in range(x, x + w):                                 # :207-215
        a_line = image_processor.get_line(plane, col, y, col, y + h - 1, False)
        finite = ~np.isnan(a_line)
        profile[:h] += np.where(finite[:h], a_line[:h], 0.0)
        counts[:h] += finite[:h]
    with np.errstate(invalid="ignore", divide="ignore"):
        values = profile / counts                               # :216-217
    return values, (cal.pixel_height if cal is not None else 1.0)    # :218-219


def get_wide_line_profile(imp, roi_or_width=None) -> np.ndarray | None:
    """`ProfilePlot.getWideLineProfile(ImagePlus, int)`, `ProfilePlot.java:297-321`.

    Accepts either `(imp, line_width)` (the Java signature) or `(imp, roi)`.
    """
    from pyfiji.ij1 import image_plus, roi as roi_module
    from pyfiji.ij1.straightener import Straightener

    if isinstance(roi_or_width, roi_module.Roi):
        roi = roi_or_width
        line_width = image_plus.java_round_to_int(roi.stroke_width)
    else:
        roi = imp.roi                                             # :298
        if roi is None:                                           # :299
            return None
        line_width = (
            int(roi_or_width)
            if roi_or_width is not None
            else image_plus.java_round_to_int(roi.stroke_width)
        )
    if roi is None:                                               # :299
        return None
    if roi.type in (
        roi_module.POLYGON,
        roi_module.FREEROI,
        roi_module.TRACED_ROI,
        roi_module.POLYLINE,
        roi_module.FREELINE,
        roi_module.ANGLE,
    ) and roi.state == roi_module.CONSTRUCTING:                   # :300-301
        return None
    if roi is imp.roi:
        ip2 = Straightener().straighten_line(imp, line_width)     # :303
    else:
        saved_roi = imp.roi
        imp.roi = roi
        try:
            ip2 = Straightener().straighten_line(imp, line_width)
        finally:
            imp.roi = saved_roi
    if ip2 is None:                                               # :304-305
        return None
    return get_column_average_profile((0, 0, ip2.width, ip2.height), ip2)  # :306-309


class ProfilePlot:
    """`ij.gui.ProfilePlot`, line and area selection profile plots.

    `Analyze ▸ Plot Profile`, `Image ▸ Stacks ▸ Plot XY Profile` and
    `ZAxisProfiler.getLineStatistics:265` all construct one.
    """

    def __init__(self, imp, vertical_plot: bool = False):
        """`:45-87` — **the guard, then one of four arms, and the calibration in between.**

        `average_horizontally = verticalPlot` at `:47` is ij1's own renaming of the
        argument and is kept: the flag means *average across the rows* on the way in and
        *draw the profile vertically* on the way out, and a reader of either name alone
        gets the axis backwards.

        The error arms at `:50-52` and `:56-58` leave `profile` null and **return without
        raising**, which is what `Profiler.getPlot:39` then turns into a `null` Plot. They
        are reachable only from a caller that did not check, because `Profiler.getPlot:33`
        tests the same predicate first.
        """
        from pyfiji.ij1 import ij as ij_module
        from pyfiji.ij1 import image_plus
        from pyfiji.ij1 import roi as roi_module
        from pyfiji.ij1 import roi_decoder

        self.imp = imp                                          # :46
        self.profile = None                                     # :22
        self.magnification = 1.0                                # :23
        self.x_inc = 1.0                                        # :24
        self.units = ""                                         # :25
        self.y_label = ""                                       # :26
        self.x_values = None                                    # :27
        self._min = 0.0                                         # :15
        self._max = 0.0
        self._min_and_max_calculated = False                    # :16
        average_horizontally = vertical_plot                    # :47
        roi = imp.roi                                           # :48
        if roi is None:                                         # :49-53
            ij_module.IJ.error("Profile Plot", "Selection required.")
            return
        roi_type = roi.type                                     # :54
        rotated_rect = (
            roi_type == roi_module.POLYGON
            and getattr(roi, "subtype", 0) == roi_decoder.SUBTYPE_ROTATED_RECT
        )                                                       # :55
        if not (roi.is_line() or roi_type == roi_module.RECTANGLE or rotated_rect):   # :56-59
            ij_module.IJ.error("Line or rectangular selection required.")
            return
        if rotated_rect:                                        # :60-66
            p0, p1, p2, p3, p4 = roi_module.get_rotated_rect_params(roi)  # RotatedRectRoi.java:211-219
            ix = int(p0 + 0.5)                                  # Line.java:34
            iy = int(p1 + 0.5)
            ix2 = int(p2 + 0.5)
            iy2 = int(p3 + 0.5)
            roi = roi_module.Roi(
                min(ix, ix2), min(iy, iy2),
                abs(ix2 - ix), abs(iy2 - iy),
                type=roi_module.LINE,
                bounds=(p0, p1, p2, p3),
                stroke_width=p4,
            )                                                   # :62-64
            roi_type = roi_module.LINE                          # :65
        cal = imp.calibration                                   # :67
        self.x_inc = cal.pixel_width                            # :68
        self.units = cal.get_units()                            # :69
        self.y_label = cal.value_unit                           # :70
        plane = imp.processor()                                 # :71
        if roi_type == roi_module.LINE:                         # :72-73
            self.profile = self._get_straight_line_profile(roi, cal, plane)
        elif roi_type in (roi_module.POLYLINE, roi_module.FREELINE):  # :74-79
            line_width = image_plus.java_round_to_int(roi.stroke_width)  # :75
            if line_width <= 1:                                          # :76
                self.profile = self.get_irregular_profile(cal, roi, plane)  # :77
            else:
                self.profile = get_wide_line_profile(imp, line_width)    # :78-79
        elif average_horizontally:                              # :80-81
            self.profile, self.x_inc = get_row_average_profile(
                roi.bounds_rect(), cal, plane)
        else:                                                   # :82-83
            self.profile = get_column_average_profile(roi.bounds_rect(), plane)
        ic = imp.get_canvas()                                   # :85
        self.magnification = ic.get_magnification() if ic is not None else 1.0  # :86-89

    def _get_straight_line_profile(self, roi, cal, plane):
        """`getStraightLineProfile`, ProfilePlot.java:184-200."""
        from pyfiji.ij1 import plot_window
        values = roi.get_pixels(plane, interpolate=plot_window.interpolate)
        if cal is not None and cal.pixel_width != cal.pixel_height:
            pixel_length = roi.get_raw_length()
            if pixel_length != 0.0:
                calibrated_length = roi.get_length(cal)
                self.x_inc = calibrated_length * 1.0 / pixel_length
        return values
        # `:82`'s `ip.setCalibrationTable(null)` clears a field a `Plane` does not carry
        # across calls; `:83-87` reads the canvas magnification, which only `get_plot_size`
        # uses and which is 1.0 for a window-less image either way.

    def get_wide_line_profile(self, imp, roi_or_width=None) -> np.ndarray | None:
        """`ProfilePlot.getWideLineProfile(ImagePlus, int)`, `ProfilePlot.java:297-321`."""
        return get_wide_line_profile(imp, roi_or_width)

    def get_irregular_profile(self, cal, roi, plane) -> np.ndarray:
        """`getIrregularProfile(Roi, ImageProcessor, Calibration)`, `ProfilePlot.java:249-295`.

        Walks a single-pixel-wide `POLYLINE` or `FREELINE` at 0.01-pixel increments and
        emits a sample whenever Euclidean distance from `(lastx, lasty)` reaches
        `1.0 - inc / 2.0` (`0.995`).
        """
        import math
        from pyfiji.ij1 import image_plus, plot_window

        interpolate = plot_window.interpolate                   # :250
        _ = cal is not None and cal.pixel_width != cal.pixel_height  # :251
        xpoints, ypoints = roi.float_polygon()                  # :252
        n = len(xpoints)                                        # :253
        if n < 2:
            return np.empty(0, dtype=np.float64)
        inc = 0.01                                              # :258
        lastx = 0.0                                             # :260
        lasty = 0.0
        x2 = float(xpoints[0])
        y2 = float(ypoints[0])
        sample_x: list[float] = []
        sample_y: list[float] = []
        for i in range(1, n):                                   # :262
            x1 = x2                                             # :263
            y1 = y2
            x = x1                                              # :264
            y = y1
            x2 = float(xpoints[i])                              # :265
            y2 = float(ypoints[i])
            dx = x2 - x1                                        # :266
            dy = y2 - y1                                        # :267
            distance = math.sqrt(dx * dx + dy * dy)             # :268
            if distance != 0.0:
                xinc = dx * inc / distance                      # :269
                yinc = dy * inc / distance                      # :270
            else:
                xinc = float("nan")
                yinc = float("nan")
            n2 = int(distance / inc)                            # :272
            if n == 2:                                          # :273
                n2 += 1
            while True:                                         # :274-289
                dx2 = x - lastx                                 # :275
                dy2 = y - lasty                                 # :276
                distance2 = math.sqrt(dx2 * dx2 + dy2 * dy2)    # :277
                if distance2 >= 1.0 - inc / 2.0:                # :279
                    sample_x.append(x)                          # :280-285
                    sample_y.append(y)
                    lastx = x
                    lasty = y
                x += xinc                                       # :287
                y += yinc                                       # :288
                n2 -= 1                                         # :289
                if n2 <= 0:
                    break
        if not sample_x:
            return np.empty(0, dtype=np.float64)
        sx = np.asarray(sample_x, dtype=np.float64)
        sy = np.asarray(sample_y, dtype=np.float64)
        if interpolate:                                         # :280-281
            return np.asarray(
                image_processor.get_interpolated_value(plane, sx, sy),
                dtype=np.float64,
            )
        ix = image_plus.java_round_to_int_array(sx).astype(np.int64)  # :283
        iy = image_plus.java_round_to_int_array(sy).astype(np.int64)
        inside = (ix >= 0) & (ix < plane.width) & (iy >= 0) & (iy < plane.height)
        values = np.full(ix.shape, np.nan, dtype=np.float64)
        if inside.any():
            values[inside] = np.asarray(
                image_processor._pixel_value(plane, ix[inside], iy[inside]),
                dtype=np.float64,
            )
        return values

    def get_plot_size(self) -> tuple[int, int] | None:
        """`ProfilePlot.getPlotSize()`, `ProfilePlot.java:93-108`."""
        from pyfiji.ij1 import gui

        if self.profile is None:                                # :94
            return None
        width = int(len(self.profile) * self.magnification)     # :95
        height = int(width * ASPECT_RATIO)                      # :96
        if width < MIN_WIDTH:                                   # :97
            width = MIN_WIDTH                                   # :98
            height = int(width * ASPECT_RATIO)                  # :99
        win = self.imp.win if self.imp is not None else None    # :101
        screen = None
        if win is not None and hasattr(win, "max_window_bounds"):
            screen = win.max_window_bounds()
        if screen is None:
            if gui.max_window_bounds_listener is not None:
                screen = gui.max_window_bounds()
            elif gui.screen_bounds_listener is not None:
                screen = gui.screen_bounds()
        if screen is not None:
            max_width = min(screen[2] - 200, 1000)              # :102
            if max_width > 0 and width > max_width:             # :103
                width = max_width                               # :104
                height = int(width * ASPECT_RATIO)              # :105
        return (width, height)                                  # :107

    def create_window(self):
        """`:111-115` — `getPlot()` then `plot.show()`, and `null` shows nothing."""
        plot = self.get_plot()
        if plot is not None:
            plot.show()

    def get_plot(self):
        """`:117-138` — the labels, the x values and the `Plot`.

        `xLabel` is `"Distance ("+units+")"` where `units` is `Calibration.getUnits()`, the
        **plural** form — so an uncalibrated image's axis reads *Distance (pixels)* and not
        *(pixel)*. `yLabel` is `getValueUnit()`, *Gray Value* by default. Both strings reach
        `string_to_pixels` and both are in the committed digest, which is why they are read
        off the calibration here rather than spelled anywhere.

        `fixedYScale` is the two statics' sentinel (module docstring), and the `setLimits`
        at `:135` takes the x limits from the data and the y limits from the dialog.
        """
        from pyfiji.ij1 import plot as plot_module

        if self.profile is None:                                # :118-119
            return None
        x_label = "Distance (" + self.units + ")"               # :121
        n = len(self.profile)                                   # :122
        if self.x_values is None:                               # :123-127
            self.x_values = np.asarray(
                [np.float32(i * self.x_inc) for i in range(n)], dtype=np.float32)
        y_values = np.asarray(self.profile, dtype=np.float32)   # :128-130
        fixed_y_scale = _fixed_min != 0.0 or _fixed_max != 0.0  # :131
        plot = plot_module.Plot("Plot of " + self.get_short_title(self.imp),
                                x_label, self.y_label, self.x_values, y_values)   # :132
        if fixed_y_scale:                                       # :133-136
            lo = float(self.x_values.min()) if n else 0.0
            hi = float(self.x_values.max()) if n else 0.0
            plot.set_limits(lo, hi, _fixed_min, _fixed_max)
        return plot                                             # :137

    @staticmethod
    def get_short_title(imp) -> str:
        """`:140-146` — **the extension comes off only if it is four characters or fewer.**

        `(title.length()-index)<=5` counts the dot, so `s.tif` becomes `s` and a title
        ending in `.something-longer` keeps it. `command-effects.tsv:357` is
        `img.title=Plot of s` and that is this rule firing on `s.tif`.
        """
        title = imp.title
        index = title.rfind(".")
        if index > 0 and (len(title) - index) <= 5:
            title = title[:index]
        return title

    def get_profile(self):                                      # :149-151
        return self.profile

    def get_min(self) -> float:                                 # :154-158
        if not self._min_and_max_calculated:
            self._find_min_and_max()
        return self._min

    def get_max(self) -> float:                                 # :161-165
        if not self._min_and_max_calculated:
            self._find_min_and_max()
        return self._max

    def _find_min_and_max(self) -> None:
        """`:323-337` — and `minAndMaxCalculated` is **never set true**.

        The field is declared at `:16`, read at `:155` and `:162`, and assigned nowhere in
        the file, so every `getMin()` rescans. Transcribed as written: a port that set it
        would be fixing a bug that changes nothing observable and would make the next reader
        of ij1's source think PyFiji had the flag backwards.
        """
        if self.profile is None:                                # :324
            return
        self._min = float(self.profile[0])                      # :325-326
        self._max = float(self.profile[0])
        for i in range(1, len(self.profile)):                   # :328-334
            value = float(self.profile[i])
            if value < self._min:
                self._min = value
            elif value > self._max:
                self._max = value
