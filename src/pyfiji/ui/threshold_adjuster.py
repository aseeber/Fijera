"""SCAFFOLDING — the Threshold window, Qt over `ij1/threshold_adjuster.py`.

`ij1/threshold_adjuster.py` is the arithmetic, the four statics and the door; this is
everything from `ThresholdAdjuster.java:95`. The split is `ui/contrast_adjuster.py`'s, and so
are the three paragraphs below — what is new here is in the fourth and fifth.

SCAFFOLDING, AND WHAT IT IS GRADED AGAINST
===========================================
Nothing in `docs/wayfinder/` measures this window's pixels. `command-effects.tsv:158` records
that a window called `Threshold` exists and what the image's threshold is afterwards, and
`docs/wayfinder/awt-peer-metrics.tsv` has the `Scrollbar` peer [#545](https://github.com/aseeber/PyFiji/issues/545)
drove — so the sliders have a measured height and the `GridBagConstraints.insets` below are
transcribed constants with nothing to check them. ADR 0001 rates that perceptual rather than
behavioural; #201's shape, and declared rather than implied.

WHERE THE WORKER THREAD IS, AND WHAT CROSSES BACK
==================================================
`ThresholdAdjuster implements Runnable` and `:873-883` is the loop; every widget listener sets
a flag and calls `notify()`. ADR 0009 puts a command on its own thread and Qt widgets on the
GUI thread, so the loop is here and the four things it writes back cross on signals:

    _sliders_changed    the two Scrollbars' values
    _labels_changed     the two TextFields' text
    _percentiles_changed the one Label under the plot
    _plot_changed       a repaint of the histogram canvas

Four rather than `ContrastAdjuster`'s three, because this window has a percentile label and
that one does not. Each carries **data and not widgets**, which is the rule that makes the
worker's body readable as ij1's.

THE THREAD IS A DAEMON AND ij1's IS NOT
========================================
`:281`'s `new Thread(this, "ThresholdAdjuster")` is a user thread; `close()` sets `done` and
notifies, and the loop makes one more pass before the `while` sees it (`:874`, which does not
re-test inside the block). A daemon here covers the interpreter exiting with a window still
open, which is the one state a test suite can produce and a user cannot.

AND THE FIVE PREFERENCES ARE NAMED ABSENCES WHOSE DEFAULTS *ARE* THE MEASURED INSTALL
=====================================================================================
`:97`, `:211`, `:220`, `:221` and `:229` read five keys, and `close()` (`:937-942`) writes six.
`ij1/prefs.py` has no `Key` for any of them and ADR 0011 forbids writing `IJ_Prefs.txt`, so
this window reads ij1's **defaults** and saves nothing. That is a divergence, and it costs the
committed cell nothing for a reason that is measured rather than assumed:

    key                 ij1's default            ij-prefs-fixture.txt
    .threshold.dark     Prefs.blackBackground    true     <- and black_background() is True
    .threshold.mode     RED (0)                  0
    .threshold.no-reset true                     true
    .threshold.raw      false                    false
    .threshold.16-bit   false                    absent

Five keys, five agreements, so the window this port opens is in the same state as the one the
reference measured — and `"Default dark no-reset"` is the option string both compose.
`tests/test_threshold_adjuster.py` asserts that table against the fixture rather than
restating it, which is what makes the divergence *checked* instead of merely declared: the day
somebody's `IJ_Prefs.txt` disagrees, the test says so and the cell is the thing that moved.

`.threshold.loc` is the sixth and is `contrast_adjuster.LOC_KEY`'s absence exactly — no
geometry, and a cell with no `wpos` term for a non-image window.
"""
from __future__ import annotations

import threading

import shiboken6
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import (
    analyzer,
    generic_dialog,
    gui,
    image_statistics,
    imagej,
    prefs,
    results_table,
    threshold_adjuster,
    thresholder,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    NO_THRESHOLD,
    java_int_cast,
    java_round_to_int,
)
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_dialog import PlugInDialog

#: `:115`, `:122`, `:135`, `:147`, `:164`, `:176`, `:203`, `:240` and `:267` — the nine
#: distinct `GridBagConstraints.insets` of this build, keyed by the widget they precede.
#: `Insets(top, left, bottom, right)`. The two sliders and the two text fields each get their
#: own, because `:135` and `:164` differ by one pixel of top inset and `:147` and `:176` by
#: three — asymmetries that exist so the second row sits tighter under the first.
INSETS = {
    "plot": (10, 10, 0, 10),            # :115
    "percentiles": (1, 10, 0, 10),      # :122
    "min-slider": (1, 10, 0, 0),        # :135
    "min-label": (5, 0, 0, 10),         # :147
    "max-slider": (2, 10, 0, 0),        # :164
    "max-label": (2, 0, 0, 10),         # :176
    "choices": (8, 5, 0, 5),            # :203
    "checkboxes": (2, 5, 5, 0),         # :240
    "buttons": (0, 5, 10, 5),           # :267
}

#: `ThresholdPlot`'s `width`/`height`, `:1042-1043` — `256*scale` by `48*scale`, and the
#: canvas is `setSize(width+2, height+2)` (`:1062`) because `:1196`'s
#: `drawRect(0, 0, width+1, height+1)` is inclusive of both ends in AWT. Two pixels where
#: `ContrastPlot` takes one, which is the only geometric difference between the two canvases.
PLOT_WIDTH, PLOT_HEIGHT = 256, 48

#: `:149`, `int columns = 4` and `:148`'s `String text = "000000"` — a four-column
#: `TextField` seeded with **six** characters. The seed is never displayed: `setup`'s
#: `updateLabels` overwrites it before the window is shown. Declared because the mismatch is
#: the reason `d2s` exists, and because a reader who sees four columns and six zeros should
#: find the two numbers written down rather than have to count them.
LABEL_COLUMNS = 4
LABEL_SEED = "000000"


def _dark_bar_color(rgb: tuple[int, int, int], spec: theme.ThemeSpec) -> QColor:
    """Lift chromatic histogram bars until they clear WCAG AA (4.5:1) on dark bg."""
    return QColor(*theme.ensure_contrast(rgb, spec.hist_plot_bg, theme.TEXT_CONTRAST))


class ThresholdPlot(QWidget):
    """`ThresholdPlot`, ThresholdAdjuster.java:1040-1225 — a histogram with a band drawn on it.

    A `java.awt.Canvas` in ij1, built as a **field initialiser** at `:41`, so it exists before
    the constructor's first statement — which is why `:437`'s `plot.stackMin` can be read by a
    `setup` that runs before any histogram has been set.

    `implements MouseListener` with five empty bodies (`:1219-1223`): AWT's interface tax,
    whose counterpart is not overriding a Qt handler.
    """

    def __init__(self, scale, parent=None):
        """`ThresholdPlot()`, ThresholdAdjuster.java:1060-1063, over the fields at `:1041-1058`.

            double scale = Prefs.getGuiScale();
            int width = (int)Math.round(256*scale);
            int height= (int)Math.round(48*scale);
            int lowerThreshold = -1;
            int upperThreshold = (int)Math.round(170*scale);

        **`Math.round` here and `(int)` in `ContrastPlot`** (`ContrastAdjuster.java:1242`) —
        the two canvases of one submenu scale their sizes by different rules, and at
        `GUI_SCALE == 1.0` neither is observable. ij1's.

        `upperThreshold` starts at 170 and `lowerThreshold` at -1, so the first `paint` before
        any `setThreshold` draws no band at all: `:1197-1198` returns on the -1.
        """
        super().__init__(parent)
        self.scale = scale                                         # :1041
        self.width_px = java_round_to_int(PLOT_WIDTH * scale)      # :1042
        self.height_px = java_round_to_int(PLOT_HEIGHT * scale)    # :1043
        self.lower_threshold = -1                                  # :1044
        self.upper_threshold = java_round_to_int(170 * scale)      # :1045
        self.setFixedSize(self.width_px + 2, self.height_px + 2)   # :1062, :1067-1069
        #: `:1047-1058` — the eleven fields `paint` and `setHistogram` share.
        self.stats = None
        self.histogram = None
        self.colors = None
        self.hmax = 0
        self.mode = threshold_adjuster.RED
        self.original_mode_count = 0
        self.stack_min = 0.0
        self.stack_max = 0.0
        self.image_id2 = 0
        self.entire_stack2 = False
        self.mean2 = 0.0
        theme.subscribe(self.apply_theme)

    def apply_theme(self, _spec=None) -> None:
        """Repaint histogram bars when the application theme changes."""
        if not shiboken6.isValid(self):
            return
        self.update()

    def set_histogram(self, imp, entire_stack, raw_values):
        """`setHistogram(ImagePlus, boolean, boolean)`, ThresholdAdjuster.java:1071-1160.

        Four jobs in one method, and they are worth separating because only the first two are
        about drawing:

        1. a **memo** on the stack arm (`:1073-1077`), keyed on image id, the flag and the
           mean — so ticking *Stack histogram* and dragging a slider does not recompute a
           `StackStatistics` per frame;
        2. for a non-byte image, **writing the display range** (`:1090-1101`) — the stack arm
           sets it to the stack's extremes and the single-slice arm *resets* it if the
           previous call was a stack one. This method is the only place in the class that
           moves a display range as a side effect of drawing;
        3. the histogram itself, from a `convertToByte(true)` of anything that is not 8-bit
           (`:1114-1115`), with the roi applied and non-area rois dropped (`:1117-1119`);
        4. the bar colours (`:1134-1156`), from `ip.getColorModel()` — `baseCM` and not the
           painted one, so the bars keep the image's own LUT while the band is red.

        **It returns `null` on two paths and both stop `setup`** (`:463-464`):
        a colour model that is not indexed and a palette that is not 256 entries. PyFiji's
        `Lut` is always a 256-entry indexed palette, so both are unreachable here and are
        transcribed as the guards they are rather than dropped.

        `:1106-1112`'s three `IJ.showStatus` lines report the display range in the status bar
        and are the only output of this method a user reads in words.
        """
        imp_stats = None
        mean = (imp.get_statistics().mean if entire_stack else 0.0)   # :1073
        if (entire_stack and self.stats is not None and imp.id == self.image_id2    # :1074-1075
                and entire_stack == self.entire_stack2 and mean == self.mean2):
            return self.stats                                      # :1076
        self.mean2 = mean                                          # :1077
        plane = imp.processor()                                    # :1078
        cm = imp.get_color_model()                                 # :1079
        self.stats = None                                          # :1080
        if entire_stack:                                           # :1081
            from pyfiji.ij1 import channel_splitter, image_stack
            if imp.is_hyperstack():                                # :1082
                stack = channel_splitter.get_channel(              # :1083
                    imp, imp.position[0])
                imp_stats = image_statistics.stack_statistics(     # :1084
                    image_stack.image_of("", stack))
            else:                                                  # :1085
                imp_stats = image_statistics.stack_statistics(imp)  # :1086
        if imp.image_type not in (GRAY8, COLOR_256):               # :1088
            if entire_stack:                                       # :1089
                if imp.get_local_calibration().is_signed_16bit():   # :1090
                    imp_stats.min += 32768                         # :1091
                    imp_stats.max += 32768
                self.stack_min = imp_stats.min                     # :1092
                self.stack_max = imp_stats.max                     # :1093
                imp.set_display_range(self.stack_min, self.stack_max)  # :1094
                imp.update_and_draw()                              # :1095
            else:                                                  # :1096
                self.stack_min = self.stack_max = 0.0              # :1097
                if self.entire_stack2:                             # :1098-1101
                    imp.reset_min_and_max()
                    imp.update_and_draw()
            self._show_range(imp, raw_values)                      # :1103-1113
            from pyfiji.ij1.image_processor import convert_to_byte
            plane = convert_to_byte(imp.processor(), True)         # :1114
            # `:1115`'s `ip.setColorModel(ip.getDefaultColorModel())` is on the **converted**
            # processor, which this port throws away after the statistics; the palette the
            # bars are drawn in comes from `cm` above, read before the conversion.
        rect = None                                                # :1117-1119
        roi = imp.roi
        if roi is not None and roi.is_area():
            rect = roi.bounds_rect()
        if imp_stats is None:                                      # :1120-1121
            from pyfiji.ij1 import plugin_filter_runner
            from pyfiji.ij1.measurements import AREA, MEAN, MIN_MAX, MODE, STD_DEV
            imp_stats = image_statistics.get_statistics(
                plane, AREA + MEAN + MODE + STD_DEV + MIN_MAX, None, rect,
                plugin_filter_runner.mask_of(imp))
        self.stats = imp_stats
        self.histogram = [int(v) for v in imp_stats.histogram]     # :1124
        self.hmax, self.original_mode_count = threshold_adjuster.plot_hmax(imp_stats)
        # `:1132`'s `os = null` drops the cached offscreen image; Qt repaints from
        # `paintEvent` every time, so the cache has no counterpart.
        if len(cm.palette) != 256:                                 # :1137-1139
            return None
        self.colors = threshold_adjuster.damped_colors(cm.palette)  # :1140-1156
        self.image_id2 = imp.id                                    # :1157
        self.entire_stack2 = entire_stack                          # :1158
        return imp_stats                                           # :1159

    def _show_range(self, imp, raw_values):
        """`:1103-1113` — the status line, which is the only *words* this method produces.

            if (ip instanceof FloatProcessor) {
                int digits = Math.max(Analyzer.getPrecision(), 2);
                IJ.showStatus("min="+IJ.d2s(ip.getMin(),digits)+", max="+...);
            } else {
                int digits = calibrated && !cal.isSigned16Bit() ? 2 : 0;
                double cmin = calibrated?cal.getCValue(ip.getMin()):ip.getMin();
                IJ.showStatus("min="+IJ.d2s(cal.getCValue(cmin), digits)+", ...");
            }

        **`cal.getCValue` is applied twice in the non-float arm** (`:1110` then `:1112`), so a
        calibrated 16-bit image's status line reports the calibration of the calibration. ij1's
        defect, reproduced: `cmin` is already a calibrated value and is handed to `getCValue`
        again. On an uncalibrated image `getCValue` is the identity and the two agree, which is
        why nobody has noticed.
        """
        from pyfiji.ij1 import ij as ij_module

        dmin, dmax = imp.display_range()
        cal = imp.calibration
        if imp.image_type == GRAY32:                               # :1105
            digits = max(analyzer.get_precision(), 2)              # :1106
            IJ.show_status(f"min={ij_module.d2s(dmin, digits)}, "  # :1107
                           f"max={ij_module.d2s(dmax, digits)}")
            return
        calibrated = cal.calibrated() and not raw_values           # :1104
        digits = 2 if calibrated and not cal.is_signed_16bit() else 0   # :1109
        cmin = cal.get_c_value(dmin) if calibrated else dmin       # :1110
        cmax = cal.get_c_value(dmax) if calibrated else dmax       # :1111
        IJ.show_status(f"min={ij_module.d2s(cal.get_c_value(cmin), digits)}, "   # :1112
                       f"max={ij_module.d2s(cal.get_c_value(cmax), digits)}")

    def set_threshold(self, minimum, maximum):
        """`setThreshold(int,int)`, ThresholdAdjuster.java:1214-1217 — scale the band."""
        self.lower_threshold = java_round_to_int(minimum * self.scale)   # :1215
        self.upper_threshold = java_round_to_int(maximum * self.scale)   # :1216

    def paintEvent(self, event):
        """`paint(Graphics)`, ThresholdAdjuster.java:1166-1212 — bars, frame, band.

        Three modes draw three different rectangles and `OVER_UNDER` draws **two**, one at
        each end, in blue and green (`:1199-1206`) — which is the only place in this port
        where `ImageProcessor`'s `overColor`/`underColor` statics have a visible counterpart.

        `barWidth` is 1, 2 or 3 by `scale` (`:1178-1180`) and the bars are drawn as that many
        adjacent one-pixel lines rather than as a thick line, because `scale2` can put two
        bins on one x and the loop would then overdraw.

        `height - ((int)(height*histogram[i]+hmax-1)/hmax)` (`:1185`) is a **ceiling**
        division written as `(a + b - 1) / b`, so a bin with one pixel in it still draws one
        row of bar. The `(int)` cast binds to the product and not to the quotient, which is
        why the expression is transcribed with its parentheses rather than simplified.
        """
        width, height = self.width_px, self.height_px
        painter = QPainter(self)
        spec = theme.current_theme()
        bg = QColor(*spec.hist_plot_bg)
        if self.histogram is not None:                             # :1168
            painter.fillRect(1, 1, width, height, bg)              # :1174-1175
            if self.hmax > 0:                                      # :1169
                scale2 = width / 256.0                             # :1177
                bar_width = 1                                      # :1178
                if self.scale > 1:                                 # :1179
                    bar_width = 2
                if self.scale > 2:                                 # :1180
                    bar_width = 3
                for i in range(256):                               # :1181-1186
                    if self.colors is not None:                    # :1182
                        if spec.name == "dark":
                            r, g, b = (int(v) for v in self.colors[i])
                            if r == g == b:
                                painter.setPen(QColor(*spec.hist_plot_bar))
                            else:
                                painter.setPen(_dark_bar_color((r, g, b), spec))
                        else:
                            painter.setPen(QColor(*(int(v) for v in self.colors[i])))
                    else:
                        painter.setPen(QColor(*spec.hist_plot_bar))   # :1176, Color.gray
                    x = java_int_cast(i * scale2)                  # :1183
                    top = height - (java_int_cast(height * self.histogram[i] + self.hmax - 1)
                                    // self.hmax)                  # :1185
                    for j in range(bar_width):                     # :1184
                        painter.drawLine(x + j + 1, height + 1, x + j + 1, top + 1)
        else:
            painter.fillRect(1, 1, width, height, bg)              # :1192-1193
        painter.setPen(QColor(*spec.hist_plot_fg))                 # :1195
        painter.drawRect(0, 0, width + 1, height + 1)              # :1196
        if self.lower_threshold == -1:                             # :1197-1198
            painter.end()
            return
        if self.mode == threshold_adjuster.OVER_UNDER:             # :1199
            painter.setPen(QColor(*spec.hist_plot_under))          # :1200, Color.blue
            painter.drawRect(0, 0, self.lower_threshold, height + 1)   # :1201
            painter.drawRect(0, 1, self.lower_threshold, 1)        # :1202
            painter.setPen(QColor(*spec.hist_plot_over))           # :1203, Color.green
            painter.drawRect(self.upper_threshold + 2, 0,          # :1204
                             width - self.upper_threshold - 1, height + 1)
            painter.drawLine(self.upper_threshold + 2, 1, width + 1, 1)   # :1205
            painter.end()
            return                                                 # :1206
        if self.mode == threshold_adjuster.RED:                    # :1208-1209
            painter.setPen(QColor(*spec.hist_plot_red))
        painter.drawRect(self.lower_threshold + 1, 0,              # :1210
                         self.upper_threshold - self.lower_threshold, height + 1)
        painter.drawLine(self.lower_threshold + 1, 1,              # :1211
                         self.upper_threshold + 1, 1)
        painter.end()


class ThresholdAdjusterWindow(PlugInDialog):
    """`Image > Adjust > Threshold...`, and the **fourth** `ui/plug_in_dialog.PlugInDialog`.

    `ui/color_picker.ColorPickerWindow` was the first ([#499](https://github.com/aseeber/PyFiji/issues/499)),
    `ui/channels.ChannelsWindow` the second and `ui/contrast_adjuster.ContrastAdjusterWindow`
    the third; this is the first with `Checkbox`es, the first with editable `TextField`s, and
    the last label that entry of `MECHANISM_NAMES` had on this class.
    """

    #: The four seams the worker crosses back on, and all four carry plain data.
    _sliders_changed = Signal(object)
    _labels_changed = Signal(str, str)
    _percentiles_changed = Signal(str)
    _plot_changed = Signal()

    def __init__(self, parent=None):
        """The constructor from `:95`, ThresholdAdjuster.java:95-289.

        `:100`'s `IJ.register(PasteController.class)` is the one statement of this constructor
        that is about another class entirely: it keeps `PasteController` from being
        garbage-collected, which `ij1/ij.register` records. `ContrastAdjuster.java:88`
        registers the same class, so this is the second of three sites and
        `tests/test_paste_controller.py` derives the census rather than listing it.
        """
        super().__init__(threshold_adjuster.WINDOW_TITLE, parent)  # :74
        from pyfiji.ij1 import paste_controller

        WindowManager.add_window(self)                             # :95
        threshold_adjuster.instance = self                         # :96
        # `:97-98` — `mode = (int)Prefs.get(MODE_KEY, RED)` with a range guard. No Key; see
        # the module docstring's fifth section on why the default is the measured value.
        if threshold_adjuster.mode < threshold_adjuster.RED:       # :98
            threshold_adjuster.mode = threshold_adjuster.RED
        if threshold_adjuster.mode > threshold_adjuster.OVER_UNDER:
            threshold_adjuster.mode = threshold_adjuster.RED
        self.lut_color = threshold_adjuster.lut_color(threshold_adjuster.mode)   # :99
        IJ.register(paste_controller.PasteController)              # :100

        #: `:44-47` — `doUpdate`'s whole input. `-1` is *"this slider did not move"*, which is
        #: why `:897`'s test is `>=0` and not `!=0`.
        self.min_value = -1                                        # :44
        self.max_value = -1                                        # :45
        self.slider_range = threshold_adjuster.SLIDER_RANGE        # :46
        self.do_auto_adjust = False                                # :47
        self.do_reset = False
        self.do_apply_lut = False
        self.do_state_change = False
        self.do_set = False

        #: `:51-58` and `:66-71` — the model `setup` and the eight actions share.
        self.previous_image_id = 0                                 # :51
        self.previous_image_type = None                            # :52
        self.previous_roi_hash_code = 0                            # :53
        self.previous_min = 0.0                                    # :54
        self.previous_max = 0.0
        self.previous_slice = 0                                    # :55
        self.image_was_updated = False                             # :56
        self.min_threshold = 0.0                                   # :58
        self.max_threshold = 0.0
        self.first_activation = True                               # :66
        self.set_button_pressed = False                            # :67
        self.enter_pressed = False                                 # :70
        self.window_activated_flag = False                         # :71

        scale = prefs.get(prefs.GUI_SCALE)                         # :1041
        self.plot = ThresholdPlot(scale, self)                     # :41
        self.plot.setAccessibleName("Threshold histogram")
        self._build(scale)                                         # :104-268
        self.adjustSize()                                          # :272, pack()
        self._place()                                              # :273-277
        # `:278`'s `if (IJ.isMacOSX()) setResizable(false)` is not taken — ADR 0001 pins the
        # target at Windows, where this window is resizable. `contrast_adjuster`'s sibling
        # comment is the whole argument; this one differs by not calling `setFixedSize`, so
        # the divergence that window declares is one this window does not have.

        # -- the Runnable half, :281-283 and :873-883 ----------------------
        self._done = False                                         # :62
        self._wake = threading.Condition()
        #: Set by the worker after each pass, so a test can wait for one rather than sleep.
        self.worker_idle = threading.Event()
        self._sliders_changed.connect(self._apply_slider_values)
        self._labels_changed.connect(self._apply_label_text)
        self._percentiles_changed.connect(self._apply_percentiles)
        self._plot_changed.connect(self.plot.update)
        self._thread = threading.Thread(target=self._worker,
                                        name="ThresholdAdjuster", daemon=True)   # :281
        self._thread.start()                                       # :283
        # `:285`'s `ImagePlus.addImageListener(this)` feeds `imageUpdated` (`:360-363`), whose
        # whole body is `imageWasUpdated = true` for the front image when the change came from
        # another thread. Registered so that an `Apply` from a macro re-reads the histogram.
        from pyfiji.ij1 import image_plus as image_plus_module
        image_plus_module.add_image_listener(self)                 # :285
        imp = WindowManager.current_image                          # :284
        if imp is not None:                                        # :286
            self.setup_image(imp, True)                            # :287
            self.update_scroll_bars()                              # :288

    # -- the build, :104-268 ------------------------------------------------
    def _build(self, scale):
        """`:104-268` — nine rows of a `GridBagLayout`, two of them two columns wide.

        Unlike `ContrastAdjuster`'s, this layout is **not** `gridx = 0` throughout: the two
        slider rows put the scrollbar at `gridx 0` and its `TextField` at `gridx 1`
        (`:130-182`), with `weightx` 100 against 0 so the scrollbar takes every spare pixel.
        A `QHBoxLayout` per row with a stretch factor on the scrollbar is that shape.

        `c.weightx = IJ.isMacintosh()?90:100` (`:133`) and the matching `?10:0` (`:146`) are
        the mac arms ADR 0001 does not take, so both are the Windows number.
        """
        font = ij_font(java_int_cast(imagej.UI_FONT_SIZE * scale))   # :103, IJ.font10

        outer = QVBoxLayout(self)
        outer.setSpacing(0)
        outer.setContentsMargins(0, 0, 0, 0)

        outer.addLayout(self._row("plot", self.plot, centred=True))   # :110-116

        self.percentiles = QLabel("")                              # :123
        self.percentiles.setFont(font)                             # :124
        outer.addLayout(self._row("percentiles", self.percentiles,  # :125
                                  centred=True))

        self.min_slider, self.min_label = self._add_slider_row(
            "min", self.slider_range // 3, font)                   # :128-155
        self.max_slider, self.max_label = self._add_slider_row(
            "max", self.slider_range * 2 // 3, font)               # :158-182

        choices = QHBoxLayout()                                    # :185
        self.method_choice = QComboBox()                           # :186
        self.method_choice.setFont(font)
        self.method_choice.setAccessibleName("Threshold method")
        self.method_choice.addItems(list(threshold_adjuster.METHOD_NAMES))   # :187-188
        self.method_choice.setCurrentText(threshold_adjuster.method)         # :189
        self.method_choice.currentIndexChanged.connect(            # :190
            lambda _index: self._item_state_changed("method"))
        choices.addStretch(1)
        choices.addWidget(self.method_choice)                      # :192
        self.mode_choice = QComboBox()                             # :193
        self.mode_choice.setFont(font)
        self.mode_choice.setAccessibleName("Threshold display mode")
        self.mode_choice.addItems(list(threshold_adjuster.MODES))  # :194-195
        self.mode_choice.setCurrentIndex(threshold_adjuster.mode)  # :196
        self.mode_choice.currentIndexChanged.connect(              # :197
            lambda _index: self._item_state_changed("mode"))
        choices.addWidget(self.mode_choice)                        # :199
        choices.addStretch(1)
        outer.addLayout(self._wrap("choices", choices))            # :206

        grid = QGridLayout()                                       # :209-210, GridLayout(3,2)
        grid.setSpacing(0)
        self.checkboxes = {}
        for index, (name, caption) in enumerate(threshold_adjuster.CHECKBOXES):
            box = QCheckBox(caption)
            box.setFont(font)
            box.stateChanged.connect(lambda _state, n=name: self._item_state_changed(n))
            grid.addWidget(box, index // 2, index % 2)
            self.checkboxes[name] = box
            setattr(self, name, box)
        # `:211-213`, `:220-225` and `:229-233` — the five initial states. See the module
        # docstring: no `Key`, so each is ij1's default and each default is the fixture's.
        #
        # **`blockSignals` is load-bearing and not defensive.** AWT's `Checkbox.setState`
        # does **not** post an `ItemEvent` (`Checkbox.java`'s own javadoc says so), where
        # Qt's `setChecked` emits `stateChanged` — so without this the five seeds would each
        # run `_item_state_changed` from inside `_build`, before the monitor the handler
        # locks exists. The same argument as `_apply_slider_values`', found the same way.
        for name, state in (("dark_background", prefs.black_background()),   # :211-213
                            ("stack_histogram", False),            # :217-218
                            ("no_reset", True),                    # :220, :225
                            ("raw_values", False),                 # :229
                            ("sixteen_bit", False)):               # :221, :233
            box = self.checkboxes[name]
            blocked = box.blockSignals(True)
            box.setChecked(state)
            box.blockSignals(blocked)
        outer.addLayout(self._wrap("checkboxes", grid))            # :241

        self.buttons = {}
        row = QHBoxLayout()                                        # :245-247
        row.setSpacing(5)                                          # :246, hgap
        row.addStretch(1)                                          # FlowLayout.RIGHT
        for name in threshold_adjuster.BUTTONS:                    # :248-263
            button = QPushButton(name)
            button.setFont(font)
            button.clicked.connect(
                lambda _checked=False, n=name: self._action_performed(n))
            row.addWidget(button)
            self.buttons[name] = button
        outer.addLayout(self._wrap("buttons", row))                # :268

    def _row(self, inset, widget, centred=False):
        """One full-width `GridBagLayout` cell, with its `Insets` as the margin."""
        top, left, bottom, right = INSETS[inset]
        row = QHBoxLayout()
        row.setContentsMargins(left, top, right, bottom)
        if centred:
            row.addStretch(1)
        row.addWidget(widget)
        if centred:
            row.addStretch(1)
        return row

    def _wrap(self, inset, layout):
        """The same, for a cell that already holds a layout of its own."""
        top, left, bottom, right = INSETS[inset]
        outer = QHBoxLayout()
        outer.setContentsMargins(left, top, right, bottom)
        outer.addLayout(layout)
        return outer

    def _add_slider_row(self, which, initial, font):
        """`:128-155` and `:158-182` — one `Scrollbar` and its `TextField`, twice.

            minSlider = new Scrollbar(Scrollbar.HORIZONTAL, sliderRange/3, 1, 0, sliderRange);
            GUI.fixScrollbar(minSlider);
            ... minSlider.addAdjustmentListener(this); addMouseWheelListener(this);
            minSlider.setUnitIncrement(1); minSlider.setFocusable(false);
            minLabel = new TextField("000000", 4);
            ... addFocusListener(this); addMouseWheelListener(this); addKeyListener(this);

        **The two sliders start a third and two thirds of the way along** (`:128`, `:158`),
        which is the only initial state this window has that `setup` does not immediately
        overwrite — a window opened with no image shows a band from 85 to 170 and an empty
        plot.

        `GUI.fixScrollbar` (`:129`) is a Windows-8 AWT workaround `ij1/gui.py` already names
        as not transcribed. `setFocusable(false)` (`:141`) is ij1's *"prevents blinking on
        Windows"* and is Qt's default for a `QScrollBar`, which `ui/stack_window` measured.

        **The `TextField`s are focusable and the `Scrollbar`s are not**, which is this
        window's own shape: `focusLost` (`:317-320`) sets `doSet`, so clicking away from a
        typed number commits it — a third route into `doSet` beside Enter and the `Set`
        button, and the one a user takes without meaning to.
        """
        slider = QScrollBar(Qt.Horizontal)                         # :128, :158
        slider.setAccessibleName(f"{which.capitalize()} threshold slider")
        slider.setRange(0, self.slider_range - 1)
        slider.setPageStep(1)                                      # visibleAmount = 1
        slider.setValue(initial)
        slider.setSingleStep(1)                                    # :140, :169
        slider.setFocusPolicy(Qt.NoFocus)                          # :141, :170
        slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)   # :133, weightx=100
        slider.valueChanged.connect(                               # :137, :166
            lambda value, w=which: self._adjustment_value_changed(w, value))

        label = QLineEdit(LABEL_SEED)                              # :150, :177
        label.setAccessibleName(f"{which.capitalize()} threshold value")
        label.setFont(font)                                        # :151, :178
        metrics = label.fontMetrics()
        label.setFixedWidth(metrics.horizontalAdvance("0") * LABEL_COLUMNS
                            + metrics.horizontalAdvance("  "))     # :149, columns = 4
        label.editingFinished.connect(self._focus_lost)            # :153, :180
        label.returnPressed.connect(lambda: self._enter_pressed())  # :155, :182 keyPressed

        row = QHBoxLayout()
        top, left, bottom, right = INSETS[f"{which}-slider"]       # :135, :164
        row.setContentsMargins(left, top, right, bottom)
        row.addWidget(slider, 1)                                   # :136, :165
        inner = QHBoxLayout()
        top, left, bottom, right = INSETS[f"{which}-label"]        # :147, :176
        inner.setContentsMargins(left, top, right, bottom)
        inner.addWidget(label)                                     # :152, :179
        row.addLayout(inner)
        self.layout().addLayout(row)
        return slider, label

    def _place(self):
        """`:273-277` — the remembered location, or centred on ImageJ's screen.

        This port always takes the else-arm; `ui/contrast_adjuster._place` carries the same
        absence and the same evidence that it costs the committed cell nothing, the cell
        having no `wpos` term for a non-image window. The reason used to be that
        `ij1/prefs.py` had no location family, and
        [#657](https://github.com/aseeber/PyFiji/issues/657) built one: what is absent now
        is this window's own call, on ADR 0022's clause that each geometry key arrives with
        the window that writes it.

        **And this window centres in both arms where `Channels` centres in one**, which is
        `docs/wayfinder/analyze-tools-rows.md` §5's distinction: `:276-277`'s `else` is a
        `GUI.centerOnImageJScreen`, and `SyncWindows.java:105-108` has no centring at all.
        Three two-arm statics, three different behaviours.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)                                        # :277

    # -- the listeners that feed the loop, :292-418 -------------------------
    def _adjustment_value_changed(self, which, value):
        """`adjustmentValueChanged(AdjustmentEvent)`, ThresholdAdjuster.java:292-299.

            if (e.getSource()==minSlider) minValue = minSlider.getValue();
            else maxValue = maxSlider.getValue();
            enterPressed = false;
            notify();

        **`enterPressed = false` is here and nowhere else in the listeners**, so moving a
        slider is what *unlatches* a typed number: `updateLabels` returns early while
        `enterPressed` is true (`:647`), which keeps a half-typed entry from being overwritten
        — until the user touches a slider.
        """
        with self._wake:
            if which == "min":                                     # :293-294
                self.min_value = value
            else:                                                  # :295-296
                self.max_value = value
            self.enter_pressed = False                             # :297
            self._wake.notify()                                    # :298

    def _action_performed(self, name):
        """`actionPerformed(ActionEvent)`, ThresholdAdjuster.java:301-315 — one flag per button.

        `setButtonPressed` is set *beside* `doSet` on the `Set` arm alone (`:310-313`), and it
        is what `doSet` reads to decide between a `GenericDialog` and the two `TextField`s —
        so the same action serves three gestures and the flag says which.
        """
        with self._wake:
            if name == "Reset":                                    # :304-305
                self.do_reset = True
            elif name == "Auto":                                   # :306-307
                self.do_auto_adjust = True
            elif name == "Apply":                                  # :308-309
                self.do_apply_lut = True
            elif name == "Set":                                    # :310-313
                self.do_set = True
                self.set_button_pressed = True
            self._wake.notify()                                    # :314

    def _focus_lost(self):
        """`focusLost(FocusEvent)`, ThresholdAdjuster.java:317-320 — `doSet = true; notify();`

        Two statements, and the argument is never read: leaving **either** `TextField` commits
        both. Qt's `editingFinished` fires on focus loss and on Enter, which is a superset of
        AWT's `focusLost`; the Enter half is harmless because `keyPressed` sets the same flag.
        """
        with self._wake:
            self.do_set = True                                     # :318
            self._wake.notify()                                    # :319

    def _enter_pressed(self):
        """`keyPressed`'s `VK_ENTER` arm, ThresholdAdjuster.java:334-336.

            if (e.getKeyCode() == KeyEvent.VK_ENTER) { doSet = true; enterPressed = true; }

        `enterPressed` is the latch `updateLabels` reads: a number typed and entered is **not**
        written back over by the update that follows, so the field keeps what the user typed
        even when `doSet` has rounded it. The `VK_UP`/`VK_DOWN` arms (`:337-352`) nudge the
        matching slider by one and are not wired: Qt delivers arrow keys to the focused
        `QLineEdit` as cursor movement, and intercepting them would need an event filter whose
        behaviour nothing here measures.
        """
        with self._wake:
            self.do_set = True                                     # :335
            self.enter_pressed = True                              # :336
            self._wake.notify()                                    # :354

    def _item_state_changed(self, source):
        """`itemStateChanged(ItemEvent)`, ThresholdAdjuster.java:382-418 — six sources, and
        **four of them do nothing unless the image is already thresholded**.

            boolean conditionalAutoAdjust = false;
            ... darkBackgroundCheckbox / noResetCheckbox / sixteenBitCheckbox / stackCheckbox
                set conditionalAutoAdjust = true ...
            if (conditionalAutoAdjust && imp!=null && imp.isThreshold()) doAutoAdjust = true;

        So ticking *Dark background* on an un-thresholded image changes nothing visible, and
        ticking it on a thresholded one re-runs the whole auto-threshold. The method `Choice`
        is **not** conditional (`:385-387`) — picking a method always thresholds — and
        *Raw values* is neither: it calls `ThresholdAdjuster.update()`, which re-reads and
        re-labels without touching the threshold.

        **`sixteenBit` forces `noReset`** (`:407-408`) and the checkbox it forces is not
        updated, so the window can show *Don't reset range* unticked while the field is true.
        ij1's; reproduced by writing the field and not the box.
        """
        with self._wake:
            conditional = False                                    # :384
            if source == "method":                                 # :385
                threshold_adjuster.method = self.method_choice.currentText()   # :386
                self.do_auto_adjust = True                         # :387
            elif source == "mode":                                 # :388
                threshold_adjuster.mode = self.mode_choice.currentIndex()      # :389
                self.lut_color = threshold_adjuster.lut_color(threshold_adjuster.mode)
                self.do_state_change = True                        # :391
                if IJ.recording():                                 # :392-397
                    from pyfiji.ij1 import recorder

                    mode_name = threshold_adjuster.MODES[threshold_adjuster.mode]
                    if recorder.script_mode():
                        recorder.record_call(f'ThresholdAdjuster.setMode("{mode_name}");')
                    else:
                        recorder.record_string(
                            f'call("ij.plugin.frame.ThresholdAdjuster.setMode", "{mode_name}");\n'
                        )
            elif source == "raw_values":                           # :403-404
                threshold_adjuster.update()
            elif source == "sixteen_bit":                          # :405-409
                if self.sixteen_bit.isChecked():                   # :407
                    self.no_reset_field = True                     # :408
                conditional = True
            else:                                                  # :398-402, :410-411
                conditional = True
            imp = WindowManager.current_image                      # :414
            if conditional and imp is not None and imp.is_threshold():   # :415-416
                self.do_auto_adjust = True
            self._wake.notify()                                    # :417

    def image_updated(self, imp):
        """`imageUpdated(ImagePlus)`, ThresholdAdjuster.java:360-363.

            if (imp.getID()==previousImageID && Thread.currentThread()!=thread)
                imageWasUpdated = true;

        **The thread test is what stops the window chasing its own tail**: every action ends in
        `imp.updateAndDraw()`, which fires this, and without the test `setup`'s staleness term
        would be true on every pass. `threading.current_thread()` is the counterpart.
        """
        if imp.id == self.previous_image_id and threading.current_thread() is not self._thread:
            self.image_was_updated = True                          # :362

    def image_opened(self, imp):
        """`imageOpened`, ThresholdAdjuster.java:365 — empty."""

    def image_closed(self, imp):
        """`imageClosed`, ThresholdAdjuster.java:366 — empty."""

    # -- setup, :424-501 ----------------------------------------------------
    def setup_image(self, imp, enable_auto_threshold):
        """`setup(ImagePlus, boolean)`, ThresholdAdjuster.java:424-487 — *"called before each
        user interface action"*.

        The staleness test at `:448-449` is five terms and the body runs when **any** of them
        moved: the display range (on 16- and 32-bit only, `:436-445`), the image id, the type,
        `imageWasUpdated`, or the roi's hash code. The five trailing assignments at `:481-485`
        happen whether the body ran or not, which is what makes a second call with nothing
        changed free.

        **The body is where `command-effects.tsv:158` is decided**, at `:452-453` and
        `:465-473` — see `ij1/threshold_adjuster`'s module docstring, which is the whole
        account. The two halves meet again at `:474`'s `scaleUpAndSet`, so both specimens leave
        through one statement.

        `:430-431` returns `null` for an RGB image and for a **composite in COMPOSITE mode**,
        and `doUpdate` turns that into one of two status messages (`:910-913`). The RGB half is
        unreachable from a click because `run` turns a 24-bit image away at `:76`; the
        composite half is not, which is why both are built.
        """
        if imp is None:                                            # :426-427
            return None
        image_type = imp.image_type                                # :429
        # `:430-431` — **two** conditions and neither of them is `COLOR_256`: an 8-bit
        # colour image is a `ByteProcessor` with a palette and ij1 thresholds it like any
        # other. The RGB half is unreachable from a click (`run` turns 24-bit away at `:76`);
        # the composite half is not.
        if image_type == COLOR_RGB or _is_composite_mode(imp):     # :430-431
            return None
        plane = imp.processor()                                    # :432
        min_max_change = False                                     # :433
        not_8_bits = image_type in (GRAY16, GRAY32)                # :434
        current = imp.current_slice                              # :435
        dmin, dmax = imp.display_range()
        if not_8_bits:                                             # :436
            if (dmin == self.plot.stack_min and dmax == self.plot.stack_max   # :437-438
                    and not self.image_was_updated):
                min_max_change = False
            elif (dmin != self.previous_min or dmax != self.previous_max      # :439-442
                    or self.image_was_updated):
                min_max_change = True
                self.previous_min = dmin
                self.previous_max = dmax
            elif current != self.previous_slice:                   # :443-444
                min_max_change = True
        image_id = imp.id                                          # :446
        roi_hash_code = threshold_adjuster.roi_hash_code(imp.roi)  # :447
        if (min_max_change or image_id != self.previous_image_id   # :448-449
                or image_type != self.previous_image_type
                or self.image_was_updated
                or roi_hash_code != self.previous_roi_hash_code):
            self.min_threshold = imp.min_threshold                 # :450
            self.max_threshold = imp.max_threshold                 # :451
            is_threshold = threshold_adjuster.is_threshold(        # :452-453
                self.min_threshold, imp.current_color_model(), imp.get_color_model())
            if (not_8_bits and min_max_change                      # :454
                    and (not self._no_reset()
                         or threshold_adjuster.mode == threshold_adjuster.OVER_UNDER)):
                max1 = imp.display_range()[1]                      # :455
                if not self.window_activated_flag:                 # :456-457
                    self._reset_min_and_max(imp)
                self.window_activated_flag = False                 # :458
                if self.max_threshold == max1:                     # :459-460
                    self.max_threshold = imp.display_range()[1]
            stats = self.plot.set_histogram(imp, self.entire_stack(imp),   # :462
                                            self.raw_values.isChecked())
            if stats is None:                                      # :463-464
                return None
            if is_threshold:                                       # :465
                self.min_threshold = self._scale_down(imp, self.min_threshold)   # :466
                self.max_threshold = self._scale_down(imp, self.max_threshold)   # :467
            else:                                                  # :468
                if enable_auto_threshold and not is_threshold:     # :469-470
                    self._auto_set_levels(imp)
                else:                                              # :471-472
                    self.min_threshold = NO_THRESHOLD
            self._scale_up_and_set(imp, self.min_threshold, self.max_threshold)   # :474
            self._update_labels(imp)                               # :475
            self._update_percentiles(imp)                          # :476
            self._update_plot(imp)                                 # :477
            imp.update_and_draw()                                  # :478
            self.image_was_updated = False                         # :479
        self.previous_image_id = image_id                          # :481
        self.previous_image_type = image_type                      # :482
        self.previous_roi_hash_code = roi_hash_code                # :483
        self.previous_slice = current                              # :484
        self.first_activation = False                              # :485
        return plane                                               # :486

    def _no_reset(self):
        """`noReset`, the **field**, ThresholdAdjuster.java:68 — not the checkbox.

        `:220-223` seeds it from the preference and then `:407-408` can force it true without
        ticking the box, so the two can disagree. Every reader in ij1 reads the field except
        `close()` (`:940`), which saves the box — so the forced `true` is never written out.
        `no_reset_field` is set only by `_item_state_changed`'s `sixteen_bit` arm, which is why
        the attribute does not exist until then.
        """
        if getattr(self, "no_reset_field", None):                  # :408
            return True
        return self.no_reset.isChecked()                           # :401, :225

    def _reset_min_and_max(self, imp):
        """`resetMinAndMax(ImageProcessor)`, ThresholdAdjuster.java:489-497 — **and it guards
        twice on the same condition the caller already checked**.

            if (ip.getBitDepth()!=8 && (!noReset || mode==OVER_UNDER)) {
                ImageStatistics stats = ip.getStats();
                if (ip.getMin()!=stats.min || ip.getMax()!=stats.max) {
                    ip.resetMinAndMax();
                    ContrastAdjuster.update();
                }
            }

        `setup:454` has already tested `!noReset || mode==OVER_UNDER` before calling, and
        `doSet:786` has not — so the guard is live on one of its two call sites and dead on the
        other. The inner test is the one that matters: the reset is skipped when the range is
        already the data's, which is what keeps `ContrastAdjuster.update()` from firing on
        every slider drag.
        """
        from pyfiji.ij1 import contrast_adjuster

        if imp.bit_depth() == 8:                                   # :490
            return
        if self._no_reset() and threshold_adjuster.mode != threshold_adjuster.OVER_UNDER:
            return
        stats = imp.get_raw_statistics()                           # :491
        dmin, dmax = imp.display_range()
        if dmin != stats.min or dmax != stats.max:                 # :492
            imp.reset_min_and_max()                                # :493
            contrast_adjuster.update()                             # :494

    def entire_stack(self, imp):
        """`entireStack(ImagePlus)`, ThresholdAdjuster.java:499-501.

            return stackCheckbox!=null && stackCheckbox.getState() && imp.getStackSize()>1;

        **Three conjuncts and the third is the one that matters**: ticking *Stack histogram* on
        a single-image window does nothing at all, which is why the checkbox has no visible
        effect until a stack is in front.
        """
        return (self.stack_histogram is not None                   # :500
                and self.stack_histogram.isChecked()
                and imp.stack_size() > 1)

    def _auto_set_levels(self, imp):
        """`autoSetLevels(ImagePlus)`, ThresholdAdjuster.java:503-550 — **the statement the
        8-bit half of `command-effects.tsv:158` measures.**

            String methodAndOptions = method+(darkb?" dark":"")+...;
            imp.setAutoThreshold(methodAndOptions);
            ImageProcessor ip = imp.getProcessor();
            double level1 = ip.getMinThreshold(), level2 = ip.getMaxThreshold();
            ip.setThreshold(level1, level2, lutColor);
            imp.updateAndDraw();
            minThreshold = scaleDown(ip, level1);
            maxThreshold = scaleDown(ip, level2);
            updateScrollBars();

        **`setThreshold` is called a second time on levels `setAutoThreshold` just wrote**,
        with this window's `lutColor` instead of whatever the option string implied — which is
        the statement that puts the red on. Without it an auto-threshold under a `b&w` option
        word would leave the band painted black and white while the mode choice said `Red`.

        `:519-529`'s recording arm is ADR 0008's absence. `:531-549` is nineteen commented-out
        lines of the arithmetic `setAutoThreshold` replaced, including the only reader
        `ThresholdPlot.originalModeCount` has; both are transcribed as comments in
        `ij1/threshold_adjuster.plot_hmax` rather than as code.
        """
        bit_depth = imp.bit_depth()                                # :504
        dark = self.dark_background is not None and self.dark_background.isChecked()   # :505
        stack = self.entire_stack(imp)                             # :506
        hist16 = self.sixteen_bit.isChecked() and bit_depth != 32  # :507
        options = threshold_adjuster.method_and_options(           # :508
            dark, hist16, stack, self._no_reset())
        imp.set_auto_threshold(options)                            # :509
        level1 = imp.min_threshold                                 # :511
        level2 = imp.max_threshold                                 # :512
        imp.set_threshold(level1, level2, self.lut_color)          # :513
        imp.update_and_draw()                                      # :514
        self.min_threshold = self._scale_down(imp, level1)         # :515
        self.max_threshold = self._scale_down(imp, level2)         # :516
        self.update_scroll_bars()                                  # :518
        if IJ.recording():                                         # :519-529
            from pyfiji.ij1 import recorder

            if self._no_reset() and bit_depth != 8:                # :520
                stats2 = imp.get_raw_statistics()                  # :521
                dmin, dmax = imp.display_range()
                if dmin > stats2.min or dmax < stats2.max:         # :522
                    from pyfiji.ui.contrast_adjuster import record_set_min_and_max

                    record_set_min_and_max(dmin, dmax)             # :523
            if recorder.script_mode():                             # :525
                recorder.record_call(f'imp.setAutoThreshold("{options}");')   # :526
            else:
                recorder.record("setAutoThreshold", options)       # :528

    def _scale_up_and_set(self, imp, lower, upper):
        """`scaleUpAndSet`, ThresholdAdjuster.java:563-565 — one statement.

            ip.scaleAndSetThreshold(lower, upper, lutColor);

        A one-line method that exists so that the `lutColor` argument is written once; every
        one of its six callers would otherwise have to remember it.
        """
        imp.scale_and_set_threshold(lower, upper, self.lut_color)  # :564

    def _scale_down(self, imp, threshold):
        """`scaleDown(ImageProcessor, double)`, ThresholdAdjuster.java:568-580 — the arithmetic
        is `threshold_adjuster.scale_down`; this is the `instanceof ByteProcessor` test."""
        dmin, dmax = imp.display_range()
        return threshold_adjuster.scale_down(threshold, dmin, dmax,
                                             imp.image_type in (GRAY8, COLOR_256))

    # -- the four things the worker writes back, :592-684 -------------------
    def _update_plot(self, imp):
        """`updatePlot(ImageProcessor)`, ThresholdAdjuster.java:592-604.

        Three clamps and one sentinel: a rounded threshold outside 0..255 is pulled in, and an
        image with **no** threshold sends the lower bound to `-1`, which is `paint`'s *draw no
        band* (`:1197`). The upper bound has no such sentinel and keeps whatever it rounded to,
        so a plot with no band still has an `upperThreshold` the next band starts from.
        """
        minimum = java_round_to_int(self.min_threshold)            # :593
        if minimum < 0:                                            # :594
            minimum = 0
        if minimum > 255:                                          # :595
            minimum = 255
        if imp.min_threshold == NO_THRESHOLD:                      # :596-597
            minimum = -1
        maximum = java_round_to_int(self.max_threshold)            # :598
        if maximum < 0:                                            # :599
            maximum = 0
        if maximum > 255:                                          # :600
            maximum = 255
        self.plot.set_threshold(minimum, maximum)                  # :601
        self.plot.mode = threshold_adjuster.mode                   # :602
        self._plot_changed.emit()                                  # :603

    def _update_percentiles(self, imp):
        """`updatePercentiles(ImagePlus, ImageProcessor)`, ThresholdAdjuster.java:606-644.

        Counts the pixels below, inside and above the band and reports the fraction — one
        number in `Red` and `B&W` mode and two in `Over/Under` (`:638-641`).

        **The 16-bit arm throws the plot's own histogram away and takes a fresh one**
        (`:621-629`), *"16-bit histogram for better accuracy"*: the plot's is 256 bins of a
        byte conversion, so a band three grey levels wide would read as one bin. That arm is
        skipped when *Stack histogram* is ticked, because then the plot's histogram is the
        stack's and a one-slice re-read would answer a different question.

        `total` is the three counts added, which is **not** the pixel count when the band's
        ends are clamped — so the percentage is of what was counted. ij1's.
        """
        if self.percentiles is None:                               # :607-608
            return
        stats = self.plot.stats                                    # :609
        min_int = _clamp_0_255(java_round_to_int(self.min_threshold))   # :610-612
        max_int = _clamp_0_255(java_round_to_int(self.max_threshold))   # :613-615
        if (stats is None or stats.histogram is None               # :616-617
                or len(stats.histogram) != 256
                or imp.min_threshold == NO_THRESHOLD):
            self._percentiles_changed.emit("")                     # :643
            return
        histogram = [int(v) for v in stats.histogram]              # :618
        min_value, max_value = 0, 255                              # :620
        if imp.bit_depth() == 16 and not self.entire_stack(imp):   # :621
            rect = None                                            # :622
            roi = imp.roi
            if roi is not None and roi.is_area():
                rect = roi.bounds_rect()
            from pyfiji.ij1 import plugin_filter_runner
            histogram = [int(v) for v in image_statistics.get_histogram(   # :623
                imp.processor(), rect, plugin_filter_runner.mask_of(imp))]
            min_int = java_round_to_int(imp.min_threshold)         # :624
            if min_int < 0:                                        # :625
                min_int = 0
            max_int = java_round_to_int(imp.max_threshold)         # :626
            if max_int > 65535:                                    # :627
                max_int = 65535
            min_value, max_value = 0, len(histogram) - 1           # :628
        below = sum(histogram[min_value:min_int])                  # :630-631
        inside = sum(histogram[min_int:max_int + 1])               # :632-633
        above = sum(histogram[max_int + 1:max_value + 1])          # :634-635
        total = below + inside + above                             # :636
        if total == 0:
            self._percentiles_changed.emit("")
            return
        from pyfiji.ij1 import ij as ij_module
        if threshold_adjuster.mode == threshold_adjuster.OVER_UNDER:   # :638
            text = (f"below: {ij_module.d2s(100.0 * below / total)} %,  "   # :639
                    f"above: {ij_module.d2s(100.0 * above / total)} %")
        else:                                                      # :640-641
            text = f"{ij_module.d2s(100.0 * inside / total)} %"
        self._percentiles_changed.emit(text)

    def _apply_percentiles(self, text):
        """The GUI-thread end of `_update_percentiles`."""
        self.percentiles.setText(text)

    def _update_labels(self, imp):
        """`updateLabels(ImagePlus, ImageProcessor)`, ThresholdAdjuster.java:646-670.

            if (minLabel==null || maxLabel==null || enterPressed) return;
            ...
            if ((((int)min==min && (int)max==max && Math.abs(min)<1e6 && Math.abs(max)<1e6)) ||
                    (ip instanceof ShortProcessor && (cal.isSigned16Bit() || !calibrated)))
                minLabel.setText(ResultsTable.d2s(min,0));
            else
                minLabel.setText(min==-1e30 ? "-1e30" : d2s(min));

        **Two spellings of a number and a four-term test to choose between them**: whole
        numbers under a million print with no decimals, and so does every uncalibrated 16-bit
        value whatever its size — the second disjunct, which exists because a 16-bit pixel is
        an integer by construction and the first disjunct's `<1e6` would have been enough
        anyway. `-1e30` and `1e30` are the sentinels `scaleAndSetThreshold` writes for a float
        image's full range and are spelled out rather than formatted.

        `enterPressed` is the latch: a number the user typed and entered is not overwritten.
        """
        if self.min_label is None or self.max_label is None or self.enter_pressed:   # :647-648
            return
        minimum = imp.min_threshold                                # :649
        maximum = imp.max_threshold                                # :650
        if minimum == NO_THRESHOLD:                                # :651
            self._labels_changed.emit("", "")                      # :652-653
            return
        cal = imp.calibration                                      # :655
        calibrated = cal.calibrated() and not self.raw_values.isChecked()   # :656
        if calibrated:                                             # :657
            minimum = cal.get_c_value(java_int_cast(minimum))      # :658
            maximum = cal.get_c_value(java_int_cast(maximum))      # :659
        plain = ((java_int_cast(minimum) == minimum and java_int_cast(maximum) == maximum
                  and abs(minimum) < 1e6 and abs(maximum) < 1e6)   # :661
                 or (imp.image_type == GRAY16                      # :662
                     and (cal.is_signed_16bit() or not calibrated)))
        if plain:                                                  # :663-664
            self._labels_changed.emit(results_table.d2s(minimum, 0),
                                      results_table.d2s(maximum, 0))
        else:                                                      # :666-667
            self._labels_changed.emit(
                "-1e30" if minimum == -1e30 else threshold_adjuster.d2s(minimum),
                "1e30" if maximum == 1e30 else threshold_adjuster.d2s(maximum))

    def _apply_label_text(self, first, second):
        """The GUI-thread end of `_update_labels`."""
        self.min_label.setText(first)                              # :652, :663, :666
        self.max_label.setText(second)                             # :653, :664, :667

    def update_scroll_bars(self):
        """`updateScrollBars()`, ThresholdAdjuster.java:681-684 — **both, unconditionally**.

            minSlider.setValue((int)minThreshold);
            maxSlider.setValue((int)maxThreshold);

        Two statements and no `sb` argument, where `ContrastAdjuster.updateScrollBars` takes
        the slider the user is holding and skips it. So dragging this window's thumb *does*
        write back into the thumb being dragged — harmless because the value written is the
        one just read, and visible only when `adjustMinThreshold` pushes the other slider.
        """
        self._sliders_changed.emit([(self.min_slider, java_int_cast(self.min_threshold)),
                                    (self.max_slider, java_int_cast(self.max_threshold))])

    def _apply_slider_values(self, values):
        """The GUI-thread end of `update_scroll_bars`.

        `blockSignals` around the write is what AWT's `setValue` gives for free: it does not
        fire an `AdjustmentEvent` for a programmatic change, where Qt's `setValue` emits
        `valueChanged` and would wake the worker for a move the worker just made. Load-bearing
        rather than defensive — without it `setup` would loop.
        """
        for slider, value in values:
            blocked = slider.blockSignals(True)
            slider.setValue(max(0, min(self.slider_range - 1, value)))
            slider.blockSignals(blocked)

    def select_method(self, name):
        """`:1009`'s `instance.methodChoice.select(method)` — a static writing into a widget."""
        blocked = self.method_choice.blockSignals(True)
        self.method_choice.setCurrentText(name)
        self.method_choice.blockSignals(blocked)

    def set_mode_from_static(self, new_mode):
        """`:1030-1033` — `setMode`'s tail, the four statements inside `synchronized`."""
        with self._wake:
            self.lut_color = threshold_adjuster.lut_color(new_mode)   # :1030
            self.do_state_change = True                            # :1031
            blocked = self.mode_choice.blockSignals(True)
            self.mode_choice.setCurrentIndex(new_mode)             # :1032
            self.mode_choice.blockSignals(blocked)
            self._wake.notify()                                    # :1033

    # -- the seven actions, :693-868 ----------------------------------------
    def _adjust_min_threshold(self, imp, value):
        """`adjustMinThreshold(ImagePlus, ImageProcessor, double)`, ThresholdAdjuster.java:693-714.

        Two behaviours in one method and a modifier key chooses: with **Alt or Shift** held the
        band keeps its width and slides (`:694-707`), otherwise the lower bound moves and drags
        the upper one with it if it would cross (`:708-713`). `ij1/ij.py` has no key-state
        table — `IJ.altKeyDown()` has no counterpart — so the width-preserving arm is
        unreachable here and is transcribed behind a predicate that is always false.

        `width<1.0 -> 1.0` (`:696-697`) and the 255 clamp (`:699-703`) are that arm's; the
        reachable arm has neither, which is why dragging the lower slider to the top collapses
        the band instead of pushing it off the end.
        """
        if _modifier_down():                                       # :694
            width = self.max_threshold - self.min_threshold        # :695
            if width < 1.0:                                        # :696-697
                width = 1.0
            self.min_threshold = value                             # :697
            self.max_threshold = self.min_threshold + width        # :698
            if (self.min_threshold + width) > 255:                 # :699
                self.min_threshold = 255 - width                   # :700
                self.max_threshold = self.min_threshold + width    # :701
            self.update_scroll_bars()                              # :702-704
            self._scale_up_and_set(imp, self.min_threshold, self.max_threshold)   # :705
            return                                                 # :706
        self.min_threshold = value                                 # :708
        if self.max_threshold < self.min_threshold:                # :709
            self.max_threshold = self.min_threshold                # :710
            self.update_scroll_bars()                              # :711
        self._scale_up_and_set(imp, self.min_threshold, self.max_threshold)   # :713

    def _adjust_max_threshold(self, imp, value):
        """`adjustMaxThreshold(ImagePlus, ImageProcessor, int)`, ThresholdAdjuster.java:716-729.

        **The asymmetric half of the pair**: this one has no modifier arm, and it has a clamp
        the other does not — `if (minThreshold < 0) minThreshold = 0` with ij1's own comment
        *"remove NO_THRESHOLD"* (`:722-725`). That is the only statement in the class that
        turns the sentinel back into a number, so dragging the **upper** slider is how a user
        re-thresholds an image `Reset` has just cleared, and dragging the lower one is not.

        `:727-728`'s `IJ.setKeyUp(VK_ALT)`/`VK_SHIFT` clear the modifier state the *other*
        method reads, which is ij1's way of making the width-preserving drag one gesture.
        """
        self.max_threshold = value                                 # :717
        if self.min_threshold > self.max_threshold:                # :718
            self.min_threshold = self.max_threshold                # :719
            self.update_scroll_bars()                              # :720
        if self.min_threshold < 0:                                 # :722
            self.min_threshold = 0                                 # :723
            self.update_scroll_bars()                              # :724
        self._scale_up_and_set(imp, self.min_threshold, self.max_threshold)   # :726
        # `:727-728` — `IJ.setKeyUp`; no key-state table, see `_adjust_min_threshold`.

    def _reset(self, imp):
        """`reset(ImagePlus, ImageProcessor)`, ThresholdAdjuster.java:731-746.

            ip.resetThreshold();
            if (!noReset) resetMinAndMax(ip);
            ImageStatistics stats = plot.setHistogram(imp, entireStack(imp), rawValues...);
            if (ip.getBitDepth()!=8 && entireStack(imp)) ip.setMinAndMax(stats.min, stats.max);
            updateScrollBars();

        **`!noReset` here and `!noReset || mode==OVER_UNDER` in `setup`** — the `Reset` button
        honours *Don't reset range* where the automatic path overrides it for `Over/Under`. So
        the one gesture a user would expect to put the display range back is the one that does
        not, when that checkbox is ticked.
        """
        imp.reset_threshold()                                      # :733
        if not self._no_reset():                                   # :734-735
            self._reset_min_and_max(imp)
        stats = self.plot.set_histogram(imp, self.entire_stack(imp),   # :736
                                        self.raw_values.isChecked())
        if imp.bit_depth() != 8 and self.entire_stack(imp):        # :737-738
            imp.set_display_range(stats.min, stats.max)
        self.update_scroll_bars()                                  # :739
        if IJ.recording():                                         # :740-745
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                             # :741
                recorder.record_call("IJ.resetThreshold(imp);")    # :742
            else:
                recorder.record("resetThreshold")                  # :744

    def _do_set(self, imp):
        """`doSet(ImagePlus, ImageProcessor)`, ThresholdAdjuster.java:749-823 — *"numeric input
        via 'Set' dialog or minLabel, maxLabel TextFields"*.

        One method for two gestures, chosen by `setButtonPressed` (`:762`): the button opens a
        `GenericDialog` and the fields are read directly. Both then take the same ten
        statements, and three of them are worth naming:

        * `IJ.wait(500)` (`:793`) — **a half-second sleep on the worker thread, with no
          comment**, between the clamps and the `setThreshold`. It is not a debounce of
          anything in this method; the only reading that fits is that it gives a `focusLost`
          raised by the dialog closing time to land first. Transcribed, because a user who
          types a number waits half a second for it in ij1 and would not here.
        * `ip.setSnapshotPixels(null)` (`:795`) — *"disable undo"*. `ij1/undo.py` has no
          per-processor snapshot slot (ADR 0007), and `Undo.reset()` is not the same thing:
          this clears the *processor's*, leaving `Undo`'s record of what was done intact.
          Named rather than approximated.
        * `previousImageID = 0` then `setup(imp, false)` (`:796-797`) — the invalidation, so
          the typed threshold is read back through the same path a click would take.

        `level2<level1 -> level2 = level1` (`:784-785`) is the whole validation, and the
        single-image clamp at `:789-792` is **not applied to a stack**: typing a level outside
        the display range works on a stack and is clamped on one image.
        """
        level1 = imp.min_threshold                                 # :750
        level2 = imp.max_threshold                                 # :751
        cal = imp.calibration                                      # :752
        dmin, dmax = imp.display_range()
        if level1 == NO_THRESHOLD:                                 # :753
            level1 = threshold_adjuster.scale_up(                  # :754
                threshold_adjuster.DEFAULT_MIN_THRESHOLD, dmin, dmax)
            level2 = threshold_adjuster.scale_up(                  # :755
                threshold_adjuster.DEFAULT_MAX_THRESHOLD, dmin, dmax)
        calibrated = cal.calibrated() and not self.raw_values.isChecked()   # :757
        if calibrated:                                             # :758
            level1 = cal.get_c_value(level1)                       # :759
            level2 = cal.get_c_value(level2)                       # :760
        if self.set_button_pressed:                                # :762
            digits = (max(analyzer.get_precision(), 4)             # :763
                      if imp.image_type == GRAY32
                      or (calibrated and not cal.is_signed_16bit()) else 0)
            gd = generic_dialog.GenericDialog("Set Threshold Levels")   # :764
            gd.add_numeric_field("Lower threshold level: ", level1,      # :765
                                 digits if abs(level1) < 1e7 else -4, 10, "")
            gd.add_numeric_field("Upper threshold level: ", level2,      # :766
                                 digits if abs(level2) < 1e7 else -4, 10, "")
            gd.show_dialog()                                       # :767
            if gd.was_canceled:                                    # :768
                self.set_button_pressed = False                    # :769
                return                                             # :770
            level1 = gd.get_next_number()                          # :772
            level2 = gd.get_next_number()                          # :773
            self.set_button_pressed = False                        # :774
        else:                                                      # :775
            level1 = _parse_double(self.min_label.text(), level1)  # :776
            level2 = _parse_double(self.max_label.text(), level2)  # :777
        self.enter_pressed = False                                 # :779
        if calibrated:                                             # :780
            level1 = cal.get_raw_value(level1)                     # :781
            level2 = cal.get_raw_value(level2)                     # :782
        if level2 < level1:                                        # :784-785
            level2 = level1
        self._reset_min_and_max(imp)                               # :786
        min_value, max_value = imp.display_range()                 # :787-788
        if imp.stack_size() == 1:                                  # :789
            if level1 < min_value:                                 # :790
                level1 = min_value
            if level2 > max_value:                                 # :791
                level2 = max_value
        IJ.wait(500)                                               # :793
        imp.set_threshold(level1, level2, self.lut_color)          # :794
        # `:795` — `ip.setSnapshotPixels(null)`, *"disable undo"*. No per-processor snapshot
        # slot here; ADR 0007, and `undo.reset()` is a different thing.
        self.previous_image_id = 0                                 # :796
        self.setup_image(imp, False)                               # :797
        self.update_scroll_bars()                                  # :798
        if IJ.recording():                                         # :799-822
            from pyfiji.ij1 import ij as ij_module, recorder

            if imp.bit_depth() == 32:                              # :800
                if recorder.script_mode():                         # :801
                    recorder.record_call(
                        f"IJ.setThreshold(imp, {ij_module.d2s(imp.min_threshold, 4)}, "
                        f"{ij_module.d2s(imp.max_threshold, 4)});"
                    )                                              # :802
                else:
                    recorder.record(
                        "setThreshold",
                        float(imp.min_threshold),
                        float(imp.max_threshold),
                    )                                              # :804
            else:                                                  # :805
                min_i = java_int_cast(imp.min_threshold)           # :806
                max_i = java_int_cast(imp.max_threshold)           # :807
                if cal.is_signed_16bit() and calibrated:           # :808
                    min_i = java_int_cast(cal.get_c_value(level1)) # :809
                    max_i = java_int_cast(cal.get_c_value(level2)) # :810
                    if recorder.script_mode():                     # :811
                        recorder.record_call(f"IJ.setThreshold(imp, {min_i}, {max_i});")
                    else:
                        recorder.record("setThreshold", min_i, max_i)   # :814
                else:                                              # :815
                    if recorder.script_mode():                     # :816
                        recorder.record_call(f"IJ.setRawThreshold(imp, {min_i}, {max_i});")
                    else:
                        recorder.record("setThreshold", min_i, max_i, "raw")  # :819

    def _change_state(self, imp):
        """`changeState(ImagePlus, ImageProcessor)`, ThresholdAdjuster.java:825-828 — two
        statements, and the point is the `lutColor` the first one carries.

        The mode `Choice` is the only thing that raises this action, and the only thing that
        changed is `lutColor` — so re-setting the same two levels repaints the band in the new
        mode's colours.
        """
        self._scale_up_and_set(imp, self.min_threshold, self.max_threshold)   # :826
        self.update_scroll_bars()                                  # :827

    def _auto_threshold(self, imp):
        """`autoThreshold(ImagePlus, ImageProcessor)`, ThresholdAdjuster.java:830-835.

            ip.resetThreshold();
            previousImageID = 0;
            setup(imp, true);
            updateScrollBars();

        The `Auto` button, and it is **a reset followed by a setup with auto enabled** rather
        than a call to `autoSetLevels` — which matters because the reset is what makes
        `:452`'s `isThreshold` false, so the `else` arm is reached. Calling `autoSetLevels`
        directly would skip the histogram rebuild and the roi staleness test.
        """
        imp.reset_threshold()                                      # :831
        self.previous_image_id = 0                                 # :832
        self.setup_image(imp, True)                                # :833
        self.update_scroll_bars()                                  # :834

    def _apply(self, imp):
        """`apply(ImagePlus)`, ThresholdAdjuster.java:837-857.

            if (imp.getProcessor().getMinThreshold()==NO_THRESHOLD) {
                IJ.error("Thresholder", "Threshold is not set"); return; }
            try {
                if (imp.getBitDepth()==32) { ...YesNoCancelDialog... }
                runThresholdCommand();
            } catch (Exception e) {}

        **The `catch` is empty**, so every failure of `Convert to Mask` from this button is
        silent — a `Thresholder` that refuses leaves the image untouched and says nothing. That
        is reproduced for everything except `NotTranscribed`, which is re-raised:
        `ij.set_auto_threshold`'s docstring is the argument, and it is ADR 0018's — a refusal a
        `try` turns into silence is a false green.
        """
        if imp.min_threshold == NO_THRESHOLD:                      # :838
            IJ.error("Thresholder", "Threshold is not set")        # :839
            return                                                 # :840
        from pyfiji.ij1 import recorder, yes_no_cancel_dialog
        from pyfiji.ij1.shortfall import NotTranscribed
        try:                                                       # :842
            if imp.bit_depth() == 32:                              # :843
                d = yes_no_cancel_dialog.YesNoCancelDialog(        # :844-845
                    None, "Thresholder",
                    "Convert to 8-bit mask or set background pixels to NaN?",
                    "Convert to Mask", "Set to NaN")
                if d.cancel_pressed:                               # :846
                    return                                         # :847
                elif not d.yes_pressed:                            # :848
                    recorder.record_in_macros = True               # :849
                    try:
                        IJ.run("NaN Background")                   # :850
                    finally:
                        recorder.record_in_macros = False          # :851
                    return                                         # :852
            self._run_threshold_command()                          # :855
        except NotTranscribed:
            raise
        except Exception:                                          # :856
            pass

    def _run_threshold_command(self):
        """`runThresholdCommand()`, ThresholdAdjuster.java:859-868.

            Thresholder.setMethod(method);
            Thresholder.setBackground(darkBackgroundCheckbox.getState()?"Dark":"Light");
            ... (new Thresholder()).run("mask");

        **Two statics written into another class and then a fresh object**, which is how this
        window hands its two choices to `Convert to Mask` — `ij1/thresholder.py` reads both at
        `:111` and `:117` and this is their only caller in the port. The recording bracket at
        `:862-866` is ADR 0008's absence and the `else` arm is what runs.
        """
        thresholder.set_method(threshold_adjuster.method)          # :860
        thresholder.set_background(                                # :861
            "Dark" if self.dark_background.isChecked() else "Light")
        if IJ.recording():                                         # :862-866
            from pyfiji.ij1 import recorder

            recorder.set_command("Convert to Mask")                # :863
            thresholder.Thresholder().run("mask")                  # :864
            recorder.save_command()                                # :865
        else:
            thresholder.Thresholder().run("mask")                  # :867

    # -- the loop, :873-930 -------------------------------------------------
    def _worker(self):
        """`run()`, ThresholdAdjuster.java:873-883 — `Runnable`'s, not `PlugIn`'s.

            while (!done) {
                synchronized(this) {
                    if (!doAutoAdjust && !doReset && ... && minValue<0 && maxValue<0) {
                        try {wait();} catch(InterruptedException e) {}
                    }
                }
                doUpdate();
            }

        **The `wait` is conditional here and unconditional in `ContrastAdjuster`**
        (`ContrastAdjuster.java:1091-1093`), which is the one structural difference between
        the two loops: a flag set between the last `doUpdate` and this `wait` is not lost,
        where the sibling would sleep through it. Transcribed, and it is the reason this
        window needs no `worker_idle` handshake to be correct — the `Event` is for tests.
        """
        while not self._done:                                      # :874
            with self._wake:                                       # :875
                if (not self.do_auto_adjust and not self.do_reset  # :876
                        and not self.do_apply_lut and not self.do_state_change
                        and not self.do_set
                        and self.min_value < 0 and self.max_value < 0):
                    self._wake.wait()                              # :877
            if self._done:
                return
            self._do_update()                                      # :881
            self.worker_idle.set()

    def _do_update(self):
        """`doUpdate()`, ThresholdAdjuster.java:886-930 — one pass, one action.

        The two slider values are copied **before** the ladder clears them (`:890-891` against
        `:897-898`), so a thumb that moves while this is running is not lost. The priority
        order puts `RESET` first and the two sliders last, and `:899`'s bare `return` is the
        all-quiet arm.

        `:907-915`'s `ip==null` arm is `setup` refusing an RGB or a COMPOSITE image, and it
        **unlocks the image** (`:908`) before beeping — the one statement in this class that
        touches the lock, and it unlocks something this class never locked.

        `:928`'s `ip.setLutAnimation(true)` has no counterpart: `ShortProcessor.setLutAnimation`
        and `FloatProcessor`'s both assign **false** whatever they are passed
        (`ShortProcessor.java:1125-1127`), so on three of the four processors the statement is
        a no-op ij1 wrote twice.
        """
        minimum = self.min_value                                   # :890
        maximum = self.max_value                                   # :891
        with self._wake:
            if self.do_reset:                                      # :892
                action = threshold_adjuster.RESET
                self.do_reset = False
            elif self.do_auto_adjust:                              # :893
                action = threshold_adjuster.AUTO
                self.do_auto_adjust = False
            elif self.do_apply_lut:                                # :894
                action = threshold_adjuster.APPLY
                self.do_apply_lut = False
            elif self.do_state_change:                             # :895
                action = threshold_adjuster.STATE_CHANGE
                self.do_state_change = False
            elif self.do_set:                                      # :896
                action = threshold_adjuster.SET
                self.do_set = False
            elif self.min_value >= 0:                              # :897
                action = threshold_adjuster.MIN_THRESHOLD
                self.min_value = -1
            elif self.max_value >= 0:                              # :898
                action = threshold_adjuster.MAX_THRESHOLD
                self.max_value = -1
            else:                                                  # :899
                return
        imp = WindowManager.current_image                          # :900
        if imp is None:                                            # :901
            IJ.beep()                                              # :902
            IJ.show_status("No image")                             # :903
            return                                                 # :904
        plane = self.setup_image(imp, False)                       # :906
        if plane is None:                                          # :907
            imp.unlock()                                           # :908
            IJ.beep()                                              # :909
            if imp.composite:                                      # :910-911
                IJ.show_status("\"Composite\" mode images cannot be thresholded")
            else:                                                  # :912-913
                IJ.show_status("RGB images cannot be thresholded")
            return                                                 # :914
        if action == threshold_adjuster.RESET:                     # :917
            self._reset(imp)
        elif action == threshold_adjuster.AUTO:                    # :918
            self._auto_threshold(imp)
        elif action == threshold_adjuster.APPLY:                   # :919
            self._apply(imp)
        elif action == threshold_adjuster.STATE_CHANGE:            # :920
            self._change_state(imp)
        elif action == threshold_adjuster.SET:                     # :921
            self._do_set(imp)
        elif action == threshold_adjuster.MIN_THRESHOLD:           # :922
            self._adjust_min_threshold(imp, minimum)
        elif action == threshold_adjuster.MAX_THRESHOLD:           # :923
            self._adjust_max_threshold(imp, maximum)
        self._update_plot(imp)                                     # :925
        self._update_labels(imp)                                   # :926
        self._update_percentiles(imp)                              # :927
        # `:928` — `ip.setLutAnimation(true)`; see the docstring.
        imp.update_and_draw()                                      # :929

    # -- the window's own two overrides, :933-957 ---------------------------
    def close(self):
        """`close()`, ThresholdAdjuster.java:933-946 — **and it saves six preferences**.

            super.close();
            instance = null;
            done = true;
            Prefs.saveLocation(LOC_KEY, getLocation());
            Prefs.set(MODE_KEY, mode);  ... four more ...
            synchronized(this) { notify(); }

        `ContrastAdjuster.close` writes one preference and this writes six, which is the
        clearest difference between the two windows' housekeeping. ADR 0011 forbids writing
        `IJ_Prefs.txt`, so all six are named absences — and the module docstring's table is why
        that costs the row nothing: the five values this window would save are the five it
        started from.

        `ij1/threshold_adjuster.closed()` is the `instance = null` half, there rather than here
        because `instance` is that module's global.

        The `notify` is what gets the worker out of its `wait`; the daemon flag covers the
        interpreter exiting first.
        """
        from pyfiji.ij1 import image_plus as image_plus_module

        super().close()                                            # :934
        threshold_adjuster.closed()                                # :935
        image_plus_module.remove_image_listener(self)              # the pair to `:285`
        with self._wake:
            self._done = True                                      # :936
            self._wake.notify()                                    # :944

    def window_activated(self):
        """`windowActivated(WindowEvent)`, ThresholdAdjuster.java:948-957.

            super.windowActivated(e);
            plot.requestFocus();
            ImagePlus imp = WindowManager.getCurrentImage();
            if (!firstActivation && imp!=null) {
                windowActivated = true; setup(imp, false); updateScrollBars();
            }

        **`firstActivation` is the guard and it is armed from two places** — the field
        initialiser (`:66`) and `run`'s singleton arm (`:88`) — so neither the activation that
        follows `show()` nor the one that follows `toFront()` re-reads the image. Every later
        one does.

        `windowActivated` the *field* (`:71`, `:953`) is read by `setup:456` and suppresses the
        display-range reset for exactly one pass, which is how coming back to the window does
        not move the contrast of a 16-bit image under the user.
        """
        super().window_activated()                                 # :949
        self.plot.setFocus()                                       # :950
        imp = WindowManager.current_image                          # :951
        if not self.first_activation and imp is not None:          # :952
            self.window_activated_flag = True                      # :953
            self.setup_image(imp, False)                           # :954
            self.update_scroll_bars()                              # :955


def _clamp_0_255(value: int) -> int:
    """`:610-615` and `:613-615`, the same three lines twice."""
    if value < 0:
        return 0
    if value > 255:
        return 255
    return value


def _modifier_down() -> bool:
    """`IJ.altKeyDown() || IJ.shiftKeyDown()`, ThresholdAdjuster.java:694.

    `ij1/ij.py` has no key-state table — ij1's is a pair of statics `ImageJ.keyPressed` writes
    for the whole application — so this is always false and
    `_adjust_min_threshold`'s width-preserving arm is unreachable. Named rather than inlined so
    that the absence has one address and `claim_audit` sees one claim.
    """
    return False


def _parse_double(text, default_value):
    """`ij.util.Tools.parseDouble(String, double)`, ThresholdAdjuster.java:776-777.

    `ij1/histogram.parse_double` is the same two lines — `Double.parseDouble` in a `try` with
    the default on failure — and is reused rather than respelled, which is `join_keys`' rule.
    An empty `TextField` therefore leaves the level where it was rather than zeroing it.
    """
    from pyfiji.ij1 import histogram

    return histogram.parse_double(text, default_value)


def _is_composite_mode(imp) -> bool:
    """`imp.isComposite() && ((CompositeImage)imp).getMode()==IJ.COMPOSITE`, `:430`.

    The second of `setup`'s two `null` returns, and the one a click can reach: a composite in
    COMPOSITE mode has no single plane to threshold, so `doUpdate:910-911` beeps and says so.
    """
    from pyfiji.ij1.composite_image import COMPOSITE

    return bool(imp.composite) and imp.display_mode == COMPOSITE
