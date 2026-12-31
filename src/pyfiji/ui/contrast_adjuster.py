"""SCAFFOLDING — the B&C / W&L / Color window, Qt over `ij1/contrast_adjuster.py`.

Scaffolding rather than measured, `ui/line_width_adjuster.py`'s distinction word for word:
everything that decides *content* is transcribed and lives next door — every slider's
arithmetic, the histogram walk behind *Auto*, the table behind *Apply*, which of eight
actions a widget event becomes. What is here is Qt assembling those into a window, and
**the window's own pixels have no reference**. ij1's is an AWT `Dialog` holding a
`GridBagLayout` of between six and eight rows (`ContrastAdjuster.java:92-239`) and
`pack()`ed; nothing has captured what that comes out as at scale 1.0 on Windows, and a
window's pixels against Fiji's are [#201](https://github.com/aseeber/PyFiji/issues/201)'s
shape rather than [#406](https://github.com/aseeber/PyFiji/issues/406)'s.

The `Insets` below are therefore transcribed constants that nothing yet grades, and they
are constants rather than literals for `ui/line_width_adjuster.INSETS`' reason: the day
somebody drives this window and captures it, those numbers are what the capture is compared
against, and a measurement that has to start by finding them inside a layout call is one
nobody takes.

ONE CLASS, THREE WINDOWS, AND THE ONLY SEAM WHOSE ARGUMENT PICKS THE ROW
=========================================================================
`__init__` takes `arg`, which `ui/command_finder.CommandFinderWindow` also does and which
means something different here: there the argument is the one row's initial query, and here
it is which of three rows was clicked. `ij1/contrast_adjuster.py`'s docstring carries the
pairing that separates them. What the argument decides is
exactly three `if`s — `:112`/`:131`/`:146` drop the minimum and maximum half for `W&L`,
`:177` drops the contrast slider for `Color`, `:195` adds the `Choice` for `Color` — so the
three windows are six, five and six widgets out of a possible eight, and `_build` below is
one method with those three tests rather than three constructors.

WHERE THE WORKER THREAD IS, AND WHAT CROSSES BACK
==================================================
`ContrastAdjuster implements Runnable` and `run()` (`:1089-1097`) is a `wait()`/`notify()`
loop on the window's own monitor, started at `:248-250`. ij1's stated reason is at the top
of the file: *"It is multi-threaded to provide a more responsive user interface"* — a
slider dragged across 256 values would otherwise run 256 `setMinAndMax`es on the event
thread, each of which repaints an image.

So the loop is here, as `ui/line_width_adjuster.py`'s is, and for the same reason: both of
its wakers are widget events and the thing it wakes for is `doUpdate`, which reads four
widget values and writes three widgets back. What is **not** here is any arithmetic —
`_do_update`'s eight arms are eight calls into `ij1/contrast_adjuster.py`.

**Three signals cross back and they carry data, not widgets.** Qt forbids touching a
`QScrollBar` or a `QLabel` from a worker at all where AWT merely tolerated it (ADR 0009), so
`_sliders_changed`, `_labels_changed` and `_plot_changed` are emitted from the worker and
applied on the GUI thread. They are three rather than one because ij1's own call order
interleaves them — `adjustMin` ends in `updateScrollBars` and `doUpdate` ends in
`updatePlot` then `updateLabels` — and collapsing them into one end-of-pass repaint would
reorder statements that a reader of `ContrastAdjuster.java` can see the order of.

**The `ContrastPlot`'s own fields are written from the worker and that is ij1's**, not an
oversight: `:368-369` assigns `plot.defaultMin`/`plot.defaultMax` and `:422-423`
`plot.min`/`plot.max`, all from the same thread this one runs on, and only `repaint()` is
marshalled. The race is AWT's and is reproduced rather than fixed, because fixing it would
mean a fourth seam for a value the paint already re-reads every frame.

**The thread is a daemon and ij1's is not**, `ui/line_width_adjuster.py`'s ruling: AWT's
ends because `System.exit` ends it, and a Python worker parked on `Condition.wait()` would
keep the interpreter alive after the last window closed. `close()` below sets `done` and
notifies, so the normal path still joins in ij1's own order.
"""
import threading

import numpy as np
import shiboken6
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import (
    color_processor,
    composite_image,
    contrast_adjuster,
    generic_dialog,
    gui,
    image_processor,
    imagej,
    plugin_filter_runner,
    prefs,
    undo,
    yes_no_cancel_dialog,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.command_thread import marshal_thread_is_current, run_on_gui_thread
from pyfiji.ui.fonts import ij_font, mono_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_dialog import PlugInDialog

#: `:106`, `:115`, `:135`, `:164`, `:197`, `:234` and `:270` — the seven distinct
#: `GridBagConstraints.insets` this build uses, keyed by the widget they precede.
#: `Insets(top, left, bottom, right)`; the mac arms of `:214`, `:266` and `:269` are not
#: taken, ADR 0001's ruling, so `bottomInset` is 0 and `trim` is 0 everywhere below.
INSETS = {
    "plot": (10, 10, 0, 10),            # :106
    "labels": (0, 10, 0, 10),           # :115
    "slider": (2, 10, 0, 10),           # :135, :150, :181
    "brightness-wl": (12, 10, 0, 10),   # :164, the windowLevel arm of the same line
    "choice": (5, 10, 0, 10),           # :197
    "buttons": (8, 5, 10, 5),           # :234
    "caption": (0, 10, 0, 0),           # :270, inside addLabel
}

#: `ContrastPlot.WIDTH`/`HEIGHT`, `:1225`, and `:1245`'s `setSize(width+1, height+1)` — the
#: canvas is one pixel wider and taller than the rectangle it draws, because `:1334`'s
#: `drawRect(0, 0, width, height)` is inclusive of both ends in AWT.
PLOT_WIDTH, PLOT_HEIGHT = 128, 64

#: `:1346`, `TrimmedLabel`'s `int trim = IJ.isMacOSX()?0:6` — six pixels taken off the
#: *minimum* height of every caption and of the two W&L value labels. Declared because it is
#: the one measurable thing the two inner classes do and the only reason `TrimmedLabel`
#: exists; Qt's `QLabel` has no AWT height to trim, so this is a named constant with no
#: reader rather than a silently dropped statement.
TRIMMED_LABEL_TRIM = 6


def record_set_min_and_max(minimum: float, maximum: float) -> None:
    """`ContrastAdjuster.recordSetMinAndMax(double, double)`, ContrastAdjuster.java:1068-1083."""
    from pyfiji.ij1 import recorder, results_table

    if not IJ.recording():
        return
    if int(minimum) == minimum and int(maximum) == maximum:        # :1069
        imin, imax = int(minimum), int(maximum)                    # :1070
        if recorder.script_mode():                                 # :1071
            recorder.record_call(f"imp.setDisplayRange({imin}, {imax});")  # :1072
            recorder.record_call("imp.updateAndDraw();")           # :1073
        else:
            recorder.record("setMinAndMax", imin, imax)            # :1075
    else:                                                          # :1076
        lo_s = results_table.d2s(minimum, 2)
        hi_s = results_table.d2s(maximum, 2)
        if recorder.script_mode():                                 # :1077
            recorder.record_call(f"imp.setDisplayRange({lo_s}, {hi_s});")  # :1078
            recorder.record_call("imp.updateAndDraw();")           # :1079
        else:
            recorder.record_string(f"setMinAndMax({lo_s}, {hi_s});\n")     # :1081


class ContrastPlot(QWidget):
    """`ContrastPlot`, ContrastAdjuster.java:1223-1343 — the transfer function over a histogram.

    A `java.awt.Canvas` in ij1, built as a **field initialiser** at `:27`, which is why
    `ij1/contrast_adjuster.py`'s header can say the window exists before `run` is entered.
    """

    def __init__(self, scale, parent=None):
        """`ContrastPlot()`, ContrastAdjuster.java:1239-1246.

            addMouseListener(this);
            if (scale>1.0) {width = (int)(width*scale); height = (int)(height*scale);}
            setSize(width+1, height+1);

        `addMouseListener(this)` registers five **empty** handlers (`:1337-1341`), which is
        AWT's interface tax and has no counterpart — not overriding a Qt handler is the
        empty body. The scale arm is `Prefs.getGuiScale()`, which `ij1/prefs.GUI_SCALE`
        carries; it defaults to 1.0 so the two casts are identities on this desktop and are
        transcribed anyway, because a user who has set it reaches them.
        """
        super().__init__(parent)
        self.width_px = PLOT_WIDTH                                 # :1236
        self.height_px = PLOT_HEIGHT                               # :1237
        if scale > 1.0:                                            # :1241
            self.width_px = contrast_adjuster.to_int(self.width_px * scale)    # :1242
            self.height_px = contrast_adjuster.to_int(self.height_px * scale)  # :1243
        self.setFixedSize(self.width_px + 1, self.height_px + 1)   # :1245, :1250-1252
        #: `:1226-1234` — the seven fields `paint` reads, at ij1's own initialisers.
        self.default_min = 0.0
        self.default_max = 255.0
        self.min = 0.0
        self.max = 255.0
        self.histogram = None
        self.hmax = 0
        self.color = QColor(128, 128, 128)                         # :1234, Color.gray

    def set_histogram(self, stats, color):
        """`setHistogram(ImageStatistics, Color)`, ContrastAdjuster.java:1254-1280.

            if (histogram.length!=256) {histogram=null; return;}
            ... find the mode and the second-highest count ...
            hmax = stats.maxCount;
            if ((hmax>(maxCount2*2)) && (maxCount2!=0)) {
                hmax = (int)(maxCount2*1.5);
                histogram[mode] = hmax;
            }

        **The mode is clipped and the histogram is clipped *in place*.** `:1277` writes back
        into `stats.histogram`, so a caller that handed this its own array gets it modified
        — and the clip is what stops a saturated background from flattening every other bin
        to nothing. `1.5` rather than `2.0` is ij1's: a mode more than twice the runner-up is
        pulled down to one and a half times it, not to twice it.

        The array is copied here where ij1 mutates the caller's, because `stats` arrives from
        `imp.get_statistics()` and this port hands out the real histogram; mutating it would
        make the *second* `Auto` press see a clipped count. ij1 gets away with it because
        `ImageStatistics` is rebuilt per call, and that is a lifetime difference rather than
        an arithmetic one.
        """
        self.color = color                                         # :1255
        histogram = stats.histogram                                # :1256
        if histogram is None or len(histogram) != 256:             # :1257
            self.histogram = None                                  # :1258
            return                                                 # :1259
        histogram = list(histogram)
        max_count = 0                                              # :1261
        mode = 0                                                   # :1262
        for i in range(256):                                       # :1263-1268
            if histogram[i] > max_count:
                max_count = histogram[i]
                mode = i
        max_count2 = 0                                             # :1269
        for i in range(256):                                       # :1270-1273
            if histogram[i] > max_count2 and i != mode:
                max_count2 = histogram[i]
        hmax = stats.max_count                                     # :1274
        if hmax > max_count2 * 2 and max_count2 != 0:              # :1275
            hmax = contrast_adjuster.to_int(max_count2 * 1.5)      # :1276
            histogram[mode] = hmax                                 # :1277
        self.histogram = histogram
        self.hmax = hmax
        # `:1279`'s `os = null` drops the cached offscreen image. Qt repaints from
        # `paintEvent` every time, so the cache has no counterpart and dropping it is
        # the default.

    def paintEvent(self, event):
        """`paint(Graphics)`, ContrastAdjuster.java:1286-1335 — the bars, then the line.

        Four statements of geometry and two branches, and the branches are what make the
        *brightness* slider legible: when the display range runs outside the data's, the
        transfer line is clipped to the box and its endpoint slides up the edge instead of
        off it (`:1292-1311`). `adjust_brightness` is the one arm with no clamp, so this is
        the only drawing in the class that can be asked for an off-box line.

        `drawLine(x2, height-5, x2, height)` (`:1333`) is the five-pixel tick under the
        upper endpoint, which is the only mark that says where the maximum is once the line
        has left the box.
        """
        width, height = self.width_px, self.height_px
        scale = contrast_adjuster.divide(float(width),
                                         self.default_max - self.default_min)   # :1288
        slope = 0.0                                                # :1289
        if self.max != self.min:                                   # :1290
            slope = height / (self.max - self.min)                 # :1291
        if self.min >= self.default_min:                           # :1292
            x1 = contrast_adjuster.to_int(scale * (self.min - self.default_min))   # :1293
            y1 = height                                            # :1294
        else:
            x1 = 0                                                 # :1296
            if self.max > self.min:                                # :1297
                y1 = height - contrast_adjuster.to_int(
                    (self.default_min - self.min) * slope)         # :1298
            else:
                y1 = height                                        # :1300
        if self.max <= self.default_max:                           # :1302
            x2 = contrast_adjuster.to_int(scale * (self.max - self.default_min))   # :1303
            y2 = 0                                                 # :1304
        else:
            x2 = width                                             # :1306
            if self.max > self.min:                                # :1307
                y2 = height - contrast_adjuster.to_int(
                    (self.default_max - self.min) * slope)         # :1308
            else:
                y2 = 0                                             # :1310
        painter = QPainter(self)
        spec = theme.current_theme()
        bg = QColor(*spec.hist_plot_bg)
        if self.histogram is not None:                             # :1312
            painter.fillRect(0, 0, width, height, bg)              # :1316-1317
            if self.hmax != 0:                                     # :1313
                if self.color == QColor(128, 128, 128):
                    pen_color = QColor(*spec.hist_plot_bar)
                elif spec.name == "dark":
                    c = self.color
                    pen_color = QColor(*theme.ensure_contrast(
                        (c.red(), c.green(), c.blue()),
                        spec.hist_plot_bg,
                        theme.TEXT_CONTRAST,
                    ))
                else:
                    pen_color = self.color
                painter.setPen(pen_color)                          # :1318
                scale2 = width / 256.0                             # :1319
                for i in range(256):                               # :1320-1323
                    x = contrast_adjuster.to_int(i * scale2)
                    painter.drawLine(x, height,
                                     x, height - (height * self.histogram[i]) // self.hmax)
        else:
            painter.fillRect(0, 0, width, height, bg)              # :1328-1329
        painter.setPen(QColor(*spec.hist_plot_fg))                 # :1331
        cx1 = max(-4096, min(4096, x1))
        cy1 = max(-4096, min(4096, y1))
        cx2 = max(-4096, min(4096, x2))
        cy2 = max(-4096, min(4096, y2))
        painter.drawLine(cx1, cy1, cx2, cy2)                       # :1332
        painter.drawLine(cx2, height - 5, cx2, height)             # :1333
        painter.drawRect(0, 0, width, height)                      # :1334
        painter.end()


class ContrastAdjusterWindow(PlugInDialog):
    """`Image > Adjust`'s three rows, and the **third** `ui/plug_in_dialog.PlugInDialog`.

    `ui/color_picker.ColorPickerWindow` was the first ([#499](https://github.com/aseeber/PyFiji/issues/499))
    and `ui/channels.ChannelsWindow` the second; this is the first that is three menu rows
    of one window class, and therefore the first whose constructor takes the row's argument.
    """

    #: The three seams the worker crosses back on, and all three carry plain data. See the
    #: module docstring for why there are three rather than one.
    _sliders_changed = Signal(object)
    _labels_changed = Signal(str, str)
    _plot_changed = Signal()

    def __init__(self, arg, parent=None):
        """`ContrastAdjuster()` + `run(String)`, ContrastAdjuster.java:63-252.

        `super("B&C")` at `:64` is `PlugInDialog.__init__`, and the title is then overwritten
        by `:71` or `:73` — here the three are one lookup, because `ij1/contrast_adjuster.run`
        has already had to know the title to compare it against the live instance's.

        `:91`'s `ij = IJ.getInstance()` is only ever used as the `addKeyListener` argument
        (`:109`, `:139`, `:154`, `:169`, `:185`, `:219`, `:238` and `:238` again) — ImageJ's
        main window handling every keystroke that lands on a widget of this dialog. PyFiji
        routes shortcuts through `ui/main_window`'s own `QAction`s, so those eight
        registrations have no counterpart and are one absence rather than eight.
        """
        super().__init__(contrast_adjuster.WINDOW_TITLES[arg], parent)   # :64, :71, :73
        self.arg = arg
        self.window_level = arg == "wl"                            # :68
        self.balance = arg == "balance"                            # :69
        #: `:56` and `:74` — seven unless this is the `Color` arm, which starts on Red.
        self.channels = (contrast_adjuster.RED_CHANNEL if self.balance
                         else contrast_adjuster.ALL_CHANNELS)      # :74, :56

        IJ.register(contrast_adjuster.ContrastAdjuster)            # :88
        WindowManager.add_window(self)                             # :89

        #: `:31`, `minSliderValue=-1, maxSliderValue=-1, brightnessValue=-1, contrastValue=-1`
        #: and `:33`'s four booleans — `doUpdate`'s whole input, and `-1` is *"this slider
        #: did not move"*, which is why `:1111`'s test is `>=0` and not `!=0`.
        self.min_slider_value = -1
        self.max_slider_value = -1
        self.brightness_value = -1
        self.contrast_value = -1
        self.do_reset = False
        self.do_auto_adjust = False
        self.do_set = False
        self.do_apply_lut = False

        #: `:37-39`, `:41-44`, `:49` — the model `setup` and the eight actions share.
        self.previous_image_id = 0
        self.previous_type = None
        self.previous_slice = 1
        self.min = 0.0
        self.max = 0.0
        self.default_min = 0.0
        self.default_max = 255.0
        self.slider_range = contrast_adjuster.SLIDER_RANGE         # :32
        self.auto_threshold = 0                                    # :49
        self.digits = 0                                            # :61
        self.rgb_image = False                                     # :45
        self.blank_label_8 = contrast_adjuster.BLANK_LABEL_8       # :58

        scale = prefs.get(prefs.GUI_SCALE)                         # :60
        self.plot = ContrastPlot(scale, self)                      # :27
        self._build(scale)                                         # :92-239
        self.adjustSize()                                          # :239, pack()
        self._place()                                              # :240-244
        self.setFixedSize(self.size())                             # :245 on mac; see _place

        # -- the Runnable half, :248-250 and :1089-1097 ---------------------
        self._done = False                                         # :48
        self._wake = threading.Condition()
        #: Set by the worker after each pass, so a test can wait for one rather than sleep.
        #: `ui/line_width_adjuster.worker_idle`'s precedent: the application never waits.
        self.worker_idle = threading.Event()
        self._sliders_changed.connect(self._apply_slider_values)
        self._labels_changed.connect(self._apply_label_text)
        self._plot_changed.connect(self._apply_plot_update)
        theme.subscribe(self.apply_theme)
        self._thread = threading.Thread(target=self._worker,
                                        name="ContrastAdjuster", daemon=True)   # :248
        self._thread.start()                                       # :250
        self.setup()                                               # :251

    # -- the build, :92-239 -------------------------------------------------
    def _build(self, scale):
        """`run`'s layout half, ContrastAdjuster.java:92-239 — six, five or six rows.

        ij1's is one `GridBagLayout` with `c.gridx = 0` throughout and `y++` per row
        (`:101-103`), so every widget is its own full-width row and the `Insets` are the
        whole of the spacing. A `QVBoxLayout` of rows is that shape; the captions
        `addLabel` adds (`:265-282`) are a `FlowLayout` inside the cell, centred when there
        is one label and left-aligned when there are two, which is the `QHBoxLayout` below.

        `:206-213`'s font derivation applies `scale` to the *dialog's* font and so to every
        button, and `:95-98`'s applies it to the two fonts the labels use. Both are
        identities at `GUI_SCALE == 1.0`.
        """
        font = ij_font(contrast_adjuster.to_int(imagej.UI_FONT_SIZE * scale))   # :55, :96
        monospaced = mono_font(contrast_adjuster.to_int(11 * scale))            # :54, :97

        outer = QVBoxLayout(self)
        outer.setSpacing(0)
        top, left, bottom, right = INSETS["plot"]
        outer.setContentsMargins(left, top, right, bottom)

        outer.addWidget(self.plot, 0, Qt.AlignHCenter)             # :107-108

        self.min_label = None
        self.max_label = None
        if not self.window_level:                                  # :112
            self.min_label = QLabel(self.blank_label_8)            # :118
            self.min_label.setFont(monospaced)                     # :119
            self.max_label = QLabel(self.blank_label_8)            # :122
            self.max_label.setFont(monospaced)                     # :123
            self.max_label.setAlignment(Qt.AlignRight)             # :122, Label.RIGHT
            row = QHBoxLayout()                                    # :113, :117 BorderLayout
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(self.min_label)                          # :121, "West"
            row.addStretch(1)
            row.addWidget(self.max_label)                          # :125, "East"
            outer.addLayout(row)                                   # :126
            # `:127` — the eight dashes are replaced by eight spaces once the labels exist,
            # so every later `update_labels` pads with blanks and the dashes are only ever
            # the window's first frame.
            self.blank_label_8 = contrast_adjuster.BLANK_LABEL_8_AFTER

        self.min_slider = None
        self.max_slider = None
        if not self.window_level:                                  # :131
            self.min_slider = self._add_slider(outer, "Minimum", None, font, monospaced)
            self.max_slider = self._add_slider(outer, "Maximum", None, font, monospaced)

        self.level_label = None
        self.window_label = None
        if self.window_level:                                      # :171-172
            self.level_label = QLabel(contrast_adjuster.BLANK_LABEL_12)
            self.brightness_slider = self._add_slider(
                outer, "Level: ", self.level_label, font, monospaced)
        else:                                                      # :174
            self.brightness_slider = self._add_slider(
                outer, "Brightness", None, font, monospaced)

        self.contrast_slider = None
        if not self.balance:                                       # :177
            if self.window_level:                                  # :188-189
                self.window_label = QLabel(contrast_adjuster.BLANK_LABEL_12)
                self.contrast_slider = self._add_slider(
                    outer, "Window: ", self.window_label, font, monospaced)
            else:                                                  # :191
                self.contrast_slider = self._add_slider(
                    outer, "Contrast", None, font, monospaced)

        self.choice = None
        if self.balance:                                           # :195
            self.choice = QComboBox()                              # :198
            self.choice.setFont(font)
            self.choice.setAccessibleName("Color balance channel")
            self._add_balance_choices()                            # :199
            self.choice.currentIndexChanged.connect(self._item_state_changed)   # :201
            top, left, bottom, right = INSETS["choice"]            # :197
            wrapper = QHBoxLayout()
            wrapper.setContentsMargins(left, top, right, bottom)
            wrapper.addWidget(self.choice)
            outer.addLayout(wrapper)                               # :202

        self.buttons = {}
        grid = QGridLayout()                                       # :216, GridLayout(0,2,0,0)
        grid.setSpacing(0)
        top, left, bottom, right = INSETS["buttons"]               # :234
        grid.setContentsMargins(left, top, right, bottom)
        for index, name in enumerate(contrast_adjuster.BUTTONS):   # :217-232
            button = QPushButton(name)
            button.setFont(font)
            button.setAccessibleName(name)
            button.clicked.connect(lambda _checked=False, n=name: self._action_performed(n))
            grid.addWidget(button, index // 2, index % 2)
            self.buttons[name] = button
        outer.addLayout(grid)                                      # :236

    def _add_slider(self, outer, caption, value_label, font, monospaced):
        """One scrollbar and its caption — `:131-143` four times over, plus `addLabel`.

        ij1 writes the same eight statements for each of the four sliders and then calls
        `addLabel(text, label2)` (`:265-282`) for the caption. The eight are identical
        except for the `Insets` of the brightness one on the `W&L` arm (`:164`), which is
        the one place the three windows differ in spacing rather than in membership.

        `GUI.fixScrollbar` (`:133`) is a Windows-8 AWT workaround `ij1/gui.py` already names
        as not transcribed; `setFocusable(false)` (`:141`) is ij1's own *"prevents blinking
        on Windows"* and Qt's default for a `QScrollBar` is already `NoFocus`, which
        `ui/stack_window.ScrollbarWithLabel` measured.

        `new Scrollbar(HORIZONTAL, sliderRange/2, 1, 0, sliderRange)` — value, visible
        amount, minimum, **maximum** — so the reachable values are `0..sliderRange-1`, which
        is `scale_down`'s `sliderRange-1.0` arriving from the widget's end.
        """
        slider = QScrollBar(Qt.Horizontal)                         # :132
        slider.setAccessibleName(caption.rstrip(": "))
        slider.setRange(0, self.slider_range - 1)
        slider.setPageStep(1)                                      # visibleAmount = 1
        slider.setValue(self.slider_range // 2)
        slider.setSingleStep(1)                                    # :140, setUnitIncrement
        slider.setFocusPolicy(Qt.NoFocus)                          # :141
        slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        slider.valueChanged.connect(
            lambda value, sb=slider: self._adjustment_value_changed(sb, value))   # :138

        is_brightness_wl = self.window_level and value_label is self.level_label
        top, left, bottom, right = INSETS["brightness-wl" if is_brightness_wl
                                          else "slider"]           # :135, :164
        wrapper = QHBoxLayout()
        wrapper.setContentsMargins(left, top, right, bottom)
        wrapper.addWidget(slider)
        outer.addLayout(wrapper)                                   # :137

        row = QHBoxLayout()                                        # :267, :272
        top, left, bottom, right = INSETS["caption"]               # :270
        row.setContentsMargins(left, top, right, bottom)
        row.setSpacing(0)                                          # FlowLayout(..., 0, 0)
        label = QLabel(caption)                                    # :273, TrimmedLabel
        label.setFont(font)                                        # :274
        if value_label is None:
            row.addStretch(1)                                      # :272, FlowLayout.CENTER
            row.addWidget(label)
            row.addStretch(1)
        else:
            row.addWidget(label)                                   # :272, FlowLayout.LEFT
            value_label.setFont(monospaced)                        # :277
            value_label.setAlignment(Qt.AlignLeft)                 # :278
            row.addWidget(value_label)                             # :279
            row.addStretch(1)
        outer.addLayout(row)                                       # :281
        return slider

    def _add_balance_choices(self):
        """`addBalanceChoices()`, ContrastAdjuster.java:254-263 — the seven words.

        Which seven is `contrast_adjuster.channel_labels_for`; what is here is putting them
        in the widget, which is the half `:394-395` and `:399-400` re-run when the front
        image's compositeness changes under an open window.
        """
        imp = WindowManager.current_image                          # :255
        self.choice.blockSignals(True)
        self.choice.clear()
        for label in contrast_adjuster.channel_labels_for(imp):    # :257-261
            self.choice.addItem(label)
        self.choice.blockSignals(False)

    def _place(self):
        """`:240-244` — the remembered location, or centred on ImageJ's screen.

            Point loc = Prefs.getLocation(LOC_KEY);
            if (loc!=null) setLocation(loc); else GUI.centerOnImageJScreen(this);

        This port always takes the else-arm — `ui/line_width_adjuster._center` carries the
        same absence and the same evidence that it costs the committed cell nothing, the
        cell having no `wpos` term for a non-image window. The reason used to be that
        `ij1/prefs.py` had no location family, and
        [#657](https://github.com/aseeber/PyFiji/issues/657) built one: what is absent now
        is this window's own call, on ADR 0022's clause that each geometry key arrives with
        the window that writes it.

        `:245`'s `if (IJ.isMacOSX()) setResizable(false)` is **not** taken: ADR 0001 pins the
        target at Windows, where ij1's B&C window *is* resizable. The `setFixedSize` in
        `__init__` is therefore a divergence and is declared as one — `pack()` on a
        `GridBagLayout` whose only growable widget is a scrollbar produces a window a user
        can widen in ij1 and cannot here, which is chrome ADR 0001 rates perceptual and
        nothing in `docs/wayfinder/` has measured.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)                                        # :244

    # -- the three listeners that feed the loop, :296-321 and :1188-1204 ----
    def _adjustment_value_changed(self, source, value):
        """`adjustmentValueChanged(AdjustmentEvent)`, ContrastAdjuster.java:296-307.

            if (source==minSlider) minSliderValue = minSlider.getValue();
            else if (source==maxSlider) maxSliderValue = ...;
            else if (source==contrastSlider) contrastValue = ...;
            else brightnessValue = brightnessSlider.getValue();
            notify();

        **The last arm is an `else` and not an `else if`**, so a fifth scrollbar would be
        read as the brightness one. There is no fifth; it is worth a line because it makes
        the brightness slider the *default*, which is why `:1113`'s switch tests it before
        contrast and the four `-1`s are reset together at `:1116`.

        `synchronized` on the method plus `notify()` on the instance is one monitor; the
        `Condition` here is that monitor, and holding it across all the statements is what
        `synchronized` did.
        """
        with self._wake:
            if source is self.min_slider:                          # :298-299
                self.min_slider_value = value
            elif source is self.max_slider:                        # :300-301
                self.max_slider_value = value
            elif source is self.contrast_slider:                   # :302-303
                self.contrast_value = value
            else:                                                  # :304-305
                self.brightness_value = value
            self._wake.notify()                                    # :306

    def _action_performed(self, name):
        """`actionPerformed(ActionEvent)`, ContrastAdjuster.java:309-321 — four flags.

            if (b==resetB) doReset = true;
            else if (b==autoB) doAutoAdjust = true;
            else if (b==setB) doSet = true;
            else if (b==applyB) doApplyLut = true;
            notify();

        **`if (b==null) return` at `:311` is unreachable**: `e.getSource()` on an
        `ActionEvent` from a `Button` is that button. ij1 writes the guard anyway and the
        cast above it (`:310`) is what would throw first if a non-button ever arrived, so
        the guard protects against the one thing the line before it has already ruled out.
        Named rather than transcribed, because Qt hands this method a name and not a source.
        """
        with self._wake:
            if name == "Reset":                                    # :312-313
                self.do_reset = True
            elif name == "Auto":                                   # :314-315
                self.do_auto_adjust = True
            elif name == "Set":                                    # :316-317
                self.do_set = True
            elif name == "Apply":                                  # :318-319
                self.do_apply_lut = True
            self._wake.notify()                                    # :320

    def _item_state_changed(self, index):
        """`itemStateChanged(ItemEvent)`, ContrastAdjuster.java:1188-1204 — the channel Choice.

            channels = channelConstants[index];
            if (imp!=null && imp.isComposite()) {
                if (index+1<=imp.getNChannels())
                    imp.setPosition(index+1, imp.getSlice(), imp.getFrame());
                else {choice.select(channelLabels.length-1); channels = 7;}
            } else {
                imp.getProcessor().snapshot();
                doReset = true;
            }
            notify();

        **The else-arm dereferences `imp` without the null test the if-arm just made**, so
        ij1 throws a `NullPointerException` here when the Choice is changed with no image
        open. Reproduced as the `AttributeError` it is rather than guarded: a guard would be
        PyFiji being kinder than ij1 on a row whose cell says nothing about it, which is the
        divergence `ij1/circular_roi_maker.py` was corrected for in the other direction.

        `ip.snapshot()` (`:1200`) is taken and **discarded** — ij1 stores it on the
        processor and `doReset` then throws the range away rather than the pixels, so the
        snapshot is only ever read by an `undo` this class does not reach. ADR 0007 gives a
        `Plane` no snapshot slot, so here the call is the one statement with no observable
        and it is named rather than faked.
        """
        with self._wake:
            self.channels = contrast_adjuster.CHANNEL_CONSTANTS[index]       # :1190
            imp = WindowManager.current_image                      # :1191
            if imp is not None and imp.composite:                  # :1192
                if index + 1 <= imp.n_channels:                    # :1193
                    # `imp.getSlice()`/`getFrame()` are `position`'s second and third
                    # members here; ADR 0007 keeps the triple rather than three getters.
                    _, z, t = imp.position                         # :1194
                    imp.set_position(index + 1, z, t)              # :1194
                else:                                              # :1195-1198
                    self.choice.setCurrentIndex(len(contrast_adjuster.CHANNEL_LABELS) - 1)
                    self.channels = contrast_adjuster.ALL_CHANNELS
            else:                                                  # :1199-1202
                if imp.image_type == COLOR_RGB:                    # :1200
                    color_processor.snapshot(imp)
                self.do_reset = True                               # :1201
            self._wake.notify()                                    # :1203

    # -- setup, :284-294 and :323-409 ---------------------------------------
    def setup(self):
        """`setup()`, ContrastAdjuster.java:284-294 — **the statement after `show()`**.

            ImagePlus imp = WindowManager.getCurrentImage();
            if (imp!=null) {
                if (imp.getType()==COLOR_RGB && imp.isLocked()) return;
                setup(imp); updatePlot(); updateLabels(imp); imp.updateAndDraw();
            }

        This is the whole of what `command-effects.tsv:155-157`'s `undo=1>0` and
        `img.thr=51-199>none` are: `setup(imp)` reaches `setupNewImage`, which is
        `Undo.reset()` at `:339` and `setMinAndMax` at `:365`. With no image open it does
        nothing at all, which is why a click with an empty desktop still moves `wins` and
        `dlg` and neither of the other two.
        """
        imp = WindowManager.current_image                          # :285
        if imp is None:                                            # :286
            return
        if imp.image_type == COLOR_RGB and imp.locked:             # :287-288
            return
        self._setup_image(imp)                                     # :289
        self._update_plot()                                        # :290
        self._update_labels(imp)                                   # :291
        imp.update_and_draw()                                      # :292

    def _setup_image(self, imp):
        """`setup(ImagePlus)`, ContrastAdjuster.java:323-336 — the three-way staleness test.

            Roi roi = imp.getRoi(); if (roi!=null) roi.endPaste();
            ImageProcessor ip = imp.getProcessor();
            ... RGBImage = type==COLOR_RGB;
            if (imp.getID()!=previousImageID || type!=previousType || slice!=previousSlice)
                setupNewImage(imp, ip);

        **Three fields and any one of them re-reads the image**, which is why bringing the
        window forward after changing slice rescales the sliders and bringing it forward
        after a filter does not. `windowActivated` below defeats the test deliberately by
        zeroing `previousImageID` first (`:1183`), with ij1's own comment: *"user may have
        modified image"*.

        `roi.endPaste()` (`:325`) is `ij.gui.Roi`'s paste commit; `ij1/roi.py` has no paste
        state, which `ui/paste_controller.py` is the module that would own, so it is a named
        absence rather than a call.
        """
        self.rgb_image = imp.image_type == COLOR_RGB               # :329
        if (imp.id != self.previous_image_id                       # :330
                or imp.image_type != self.previous_type
                or imp.current_slice != self.previous_slice):
            self._setup_new_image(imp)                             # :331
        self.previous_image_id = imp.id                            # :332
        self.previous_type = imp.image_type                        # :333
        self.previous_slice = imp.current_slice                    # :334

    def _setup_new_image(self, imp):
        """`setupNewImage(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:338-409.

        The method the cell is made of. `Undo.reset()` is `:339` and the first statement;
        `setMinAndMax(imp, min2, max2)` is `:365` and is what clears the threshold.

        `:342-346` takes a `ColorProcessor` snapshot and sets `caSnapshot = true` on the
        first open of an RGB image so slider drags remap from the original pixels.

        `:354-360`'s `getRawStatistics` is the 16- and 32-bit arm and it is the whole reason
        `auto_range` could be made exact this ticket — see that function. The roi is deleted
        around the call (`:356`, `:360`) so the defaults are the **plane's** range and not
        the selection's, where `autoAdjust`'s own call at `:818` keeps the selection; one
        method apart, two different populations, and both ij1's.
        """
        undo.Undo.reset()                                          # :339
        self.previous_min = self.min                               # :340
        self.previous_max = self.max                               # :341
        new_rgb_image = self.rgb_image and not color_processor.ca_snapshot(imp)  # :342
        if new_rgb_image:                                          # :343
            color_processor.snapshot(imp)                          # :344
            color_processor.ca_snapshot(imp, True)                 # :345
        min2, max2 = imp.display_range()                           # :347-348
        if new_rgb_image:                                          # :349
            min2 = 0.0                                             # :350
            max2 = 255.0                                           # :351
        raw_stats = None
        if imp.bit_depth() in (16, 32):                            # :354
            roi = imp.roi                                          # :355
            imp.roi = None                                         # :356, deleteRoi
            try:
                stats = imp.get_raw_statistics()                   # :357
                self.default_min = stats.min                       # :358
                self.default_max = stats.max                       # :359
                if (roi is None or not roi.is_area()) and not imp.calibration.calibrated() and not imp.is_threshold():
                    raw_stats = stats
            finally:
                imp.roi = roi                                      # :360
        else:                                                      # :361
            self.default_min = 0                                   # :362
            self.default_max = 255                                 # :363
        self._set_min_and_max(imp, min2, max2)                     # :365
        self.min, self.max = imp.display_range()                   # :366-367
        self.plot.default_min = self.default_min                   # :368
        self.plot.default_max = self.default_max                   # :369
        new_range = contrast_adjuster.slider_range_for(            # :370-380
            self.default_min, self.default_max, self.min, self.max)
        if new_range != self.slider_range:                         # :381
            self.slider_range = new_range                          # :382
            self._update_scroll_bars(None, True)                   # :383
        else:
            self._update_scroll_bars(None, False)                  # :385
        if self.balance:                                           # :386
            self._setup_balance_choice(imp)
        if not self.do_reset:                                      # :404
            self._plot_histogram(imp, precomputed_stats=raw_stats)  # :405
        self.auto_threshold = 0                                    # :406
        # `:407-408`'s `IJ.setKeyUp(KeyEvent.VK_SHIFT)` clears a modifier ij1 polls at
        # `:1151`; `ij1/ij.py` has no key-state table, which is the same absence
        # `doUpdate` below names for the read.

    def _setup_balance_choice(self, imp):
        """`setupNewImage`'s balance arm, ContrastAdjuster.java:386-403.

        The one place in the class a widget is **rebuilt** rather than updated: if the front
        image's compositeness disagrees with what the first item says, the whole `Choice` is
        emptied and refilled (`:393-395`, `:398-401`). ij1 tests the *item text* rather than
        keeping a flag, which is why `channel_labels_for`'s two tuples have to start with
        two different words and why `All` being shared between them is safe.
        """
        if not marshal_thread_is_current():
            run_on_gui_thread(lambda i=imp: shiboken6.isValid(self) and self._setup_balance_choice(i))
            return
        if not shiboken6.isValid(self) or self.choice is None or not shiboken6.isValid(self.choice):
            return
        if imp.composite:                                          # :387
            channel = imp.position[0]                              # :388
            if channel <= 4:                                       # :389
                blocked = self.choice.blockSignals(True)
                try:
                    self.choice.setCurrentIndex(channel - 1)       # :390
                finally:
                    self.choice.blockSignals(blocked)
                self.channels = contrast_adjuster.CHANNEL_CONSTANTS[channel - 1]   # :391
            if self.choice.itemText(0) == "Red":                   # :393
                self._add_balance_choices()                        # :394-395
        else:                                                      # :397
            if self.choice.itemText(0) == "Channel 1":             # :398
                self._add_balance_choices()                        # :399-400

    def _set_min_and_max(self, imp, minimum, maximum):
        """`setMinAndMax(ImagePlus, double, double)`, ContrastAdjuster.java:411-419.

            boolean rgb = imp.getType()==ImagePlus.COLOR_RGB;
            if (channels!=7 && rgb) imp.setDisplayRange(min, max, channels);
            else imp.setDisplayRange(min, max);
            if (rgb) plotHistogram(imp);

        **This is the statement the fourth watched term is**: `ImagePlus.setDisplayRange`
        delegates to `ip.setMinAndMax`, which clears the threshold on Byte, Short and Float
        and not on Colour. On RGB, `color_processor.set_min_and_max` bakes the per-channel
        or all-channel table from the `caSnapshot` into the front plane and replots.
        """
        rgb = imp.image_type == COLOR_RGB                          # :412
        if rgb:
            roi_rect = imp.roi.bounds_rect() if imp.roi is not None else None
            ch = (self.channels
                  if self.channels != contrast_adjuster.ALL_CHANNELS else 7)  # :413-416
            color_processor.set_min_and_max(
                imp, minimum, maximum, channels=ch, roi=roi_rect)
            self._plot_histogram(imp)                              # :417-418
        else:
            imp.set_display_range(minimum, maximum)                # :416

    def _plot_histogram(self, imp, precomputed_stats=None):
        """`plotHistogram(ImagePlus)`, ContrastAdjuster.java:607-637 — what the bars are."""
        from pyfiji.ij1 import image_statistics
        from pyfiji.ij1.image_plus import ImagePlus

        if (self.balance and self.channels in (4, 2, 1)
                and imp.image_type == COLOR_RGB):                  # :609
            r, g, b = color_processor.get_rgb(imp.processor())     # :615
            ch_pixels = {4: r, 2: g, 1: b}[self.channels]          # :617-622
            ch_plane = image_processor.Plane(ch_pixels, GRAY8)     # :623
            stats = image_statistics.get_statistics(
                ch_plane, 0, imp.calibration)                      # :624
        else:
            value_range = (contrast_adjuster.default_16bit_range()
                           if imp.image_type == GRAY16 else 0)     # :626
            stats = None
            if (value_range != 0                                   # :627
                    and imp.display_range()[1] == 2.0 ** value_range - 1
                    and not imp.calibration.is_signed_16bit()):
                temp = ImagePlus.from_array("Temp", imp.processor().pixels)   # :628
                stats = image_statistics.stack_statistics(           # :629
                    temp, 256, 0.0, 2.0 ** value_range)
            if stats is None:                                      # :630-631
                if precomputed_stats is not None:
                    stats = precomputed_stats
                else:
                    stats = imp.get_statistics()
        self.plot.set_histogram(stats, QColor(128, 128, 128))      # :633, :636

    def apply_theme(self, spec):
        """`theme.subscribe`'s callback — repaint the histogram plot for the new palette."""
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.plot):
            return
        self.plot.update()

    def _apply_plot_update(self):
        """The GUI-thread end of `_update_plot`."""
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.plot):
            return
        self.plot.update()

    # -- the three widget writes, each from either thread --------------------
    def _update_plot(self):
        """`updatePlot()`, ContrastAdjuster.java:421-425 — two fields and a repaint.

        The two fields are written here, on whichever thread called, which is ij1's (`:422`
        and `:423` run on the worker); only `repaint()` crosses the seam. See the module
        docstring.
        """
        if not shiboken6.isValid(self):
            return
        self.plot.min = self.min                                   # :422
        self.plot.max = self.max                                   # :423
        try:
            self._plot_changed.emit()                              # :424
        except RuntimeError:
            return

    def _update_labels(self, imp):
        """`updateLabels(ImagePlus)`, ContrastAdjuster.java:427-462.

        The values, the digits and the two strings are
        `contrast_adjuster.label_values`, `.window_level_label_text` and
        `.min_max_label_text`; what is here is which pair of widgets gets them and the
        `setText` that has to cross the seam.

        `digits` is stored on the window (`:438` writes the field) because the *Set* dialog
        reads it back at `:874-875` to decide how many decimals its two numeric fields show
        — so the last label the window drew decides the next dialog's precision, which is a
        coupling worth naming because nothing about `setMinAndMax`'s signature suggests it.
        """
        minimum, maximum = imp.display_range()                     # :428-429
        minimum, maximum, self.digits = contrast_adjuster.label_values(
            minimum, maximum, imp.image_type == GRAY32, imp.calibration)   # :430-449
        if self.window_level:                                      # :450
            window, level = contrast_adjuster.window_level_label_text(
                minimum, maximum, self.digits)                     # :451-454
            if shiboken6.isValid(self):
                try:
                    self._labels_changed.emit(window, level)
                except RuntimeError:
                    return
        else:                                                      # :455
            low, high = contrast_adjuster.min_max_label_text(
                minimum, maximum, self.digits, self.blank_label_8)  # :456-460
            if shiboken6.isValid(self):
                try:
                    self._labels_changed.emit(low, high)
                except RuntimeError:
                    return

    def _apply_label_text(self, first, second):
        """The GUI-thread end of `_update_labels`. `W&L` gets window and level in ij1's own
        creation order (`:453-454`); the other two arms get the minimum and the maximum."""
        if not shiboken6.isValid(self):
            return
        if self.window_level:
            if shiboken6.isValid(self.window_label):
                self.window_label.setText(first)                   # :453
            if shiboken6.isValid(self.level_label):
                self.level_label.setText(second)                   # :454
        else:
            if shiboken6.isValid(self.min_label):
                self.min_label.setText(first)                      # :457
            if shiboken6.isValid(self.max_label):
                self.max_label.setText(second)                     # :460

    def _update_scroll_bars(self, source, new_range):
        """`updateScrollBars(Scrollbar, boolean)`, ContrastAdjuster.java:464-499.

            if (sb==null || sb!=contrastSlider) {... contrast ...}
            if (sb==null || sb!=brightnessSlider) {... brightness ...}
            if (minSlider!=null && (sb==null || sb!=minSlider)) {...}
            if (maxSlider!=null && (sb==null || sb!=maxSlider)) {...}

        **`sb` is the slider the user is holding and it is the one that is not written**,
        which is the whole of why dragging one thumb does not fight the handler: every other
        thumb follows and the dragged one is left where the mouse put it. `null` means *all
        four*, which is what `setup`, `reset` and `autoAdjust` pass.

        **The first two guards have no null test and the last two do**, which is ij1's and
        is not symmetric: `brightnessSlider` exists on all three arms and `contrastSlider`
        does not — `:471`'s `if (contrastSlider!=null)` is *inside* the block instead, so the
        contrast arm computes `contrast` even on the `Color` window that has no contrast
        slider to put it in. Transcribed with the test in the same place.

        `newRange` is `setValues(value, 1, 0, sliderRange)` against `setValue(value)`: the
        first re-ranges the widget and the second only moves the thumb.
        """
        values = []
        if source is None or source is not self.contrast_slider:   # :465
            contrast = contrast_adjuster.contrast_slider_value(    # :466-470
                self.default_min, self.default_max, self.min, self.max, self.slider_range)
            if self.contrast_slider is not None:                   # :471
                values.append((self.contrast_slider, contrast, new_range))   # :472-475
        if source is None or source is not self.brightness_slider:  # :478
            brightness = contrast_adjuster.brightness_slider_value(  # :479-481
                self.default_min, self.default_max, self.min, self.max, self.slider_range)
            values.append((self.brightness_slider, brightness, new_range))   # :482-485
        if self.min_slider is not None and (source is None
                                            or source is not self.min_slider):   # :487
            values.append((self.min_slider,                        # :488-491
                           contrast_adjuster.scale_down(self.min, self.default_min,
                                                        self.default_max,
                                                        self.slider_range), new_range))
        if self.max_slider is not None and (source is None
                                            or source is not self.max_slider):   # :493
            values.append((self.max_slider,                        # :494-497
                           contrast_adjuster.scale_down(self.max, self.default_min,
                                                        self.default_max,
                                                        self.slider_range), new_range))
        if shiboken6.isValid(self):
            try:
                self._sliders_changed.emit(values)
            except RuntimeError:
                return

    def _apply_slider_values(self, values):
        """The GUI-thread end of `_update_scroll_bars`.

        `blockSignals` around the write is what AWT's `setValue` gives for free: it does not
        fire an `AdjustmentEvent` for a programmatic change, where Qt's `setValue` emits
        `valueChanged` and would wake the worker for a move the worker just made. That is
        the same guard `ui/line_width_adjuster._item_state_changed` argues for a checkbox,
        and here it is load-bearing rather than defensive — without it `setup` would loop.
        """
        if not shiboken6.isValid(self):
            return
        for slider, value, new_range in values:
            if not shiboken6.isValid(slider):
                continue
            blocked = slider.blockSignals(True)
            if new_range:
                slider.setRange(0, self.slider_range - 1)          # :473, setValues
            slider.setValue(value)                                 # :475
            slider.blockSignals(blocked)

    # -- the eight actions, :1089-1157 --------------------------------------
    def _worker(self):
        """`run()`, ContrastAdjuster.java:1089-1097 — the loop, on its own thread.

            while (!done) {
                synchronized(this) {try {wait();} catch(InterruptedException e) {}}
                doUpdate();
            }

        **`done` is not re-tested inside the block**, unlike `LineWidthAdjuster.java:112`'s
        `if (done) return` — so a `close()` that notifies this thread sends it through one
        more `doUpdate` before the `while` sees the flag. That pass finds all four flags
        false and all four slider values `-1` and returns at `:1115`, so it is harmless and
        it is ij1's; the daemon flag covers the interpreter never getting there at all.
        """
        while not self._done:                                      # :1090
            with self._wake:                                       # :1091
                self._wake.wait()                                  # :1092
            if self._done:
                return
            try:
                self._do_update()                                  # :1095
            except Exception as exc:
                IJ.log(f"ContrastAdjuster: {exc}")
            finally:
                self.worker_idle.set()

    def _do_update(self):
        """`doUpdate()`, ContrastAdjuster.java:1099-1157 — one pass, one action.

        The four slider values are copied **before** the flags are cleared (`:1103-1106`
        against `:1116`), so a thumb that moves while this is running is not lost: it sets
        the field again and the next `notify` runs another pass. The priority order
        (`:1107-1114`) puts the buttons above the sliders and `RESET` above all of them.

        `:1123-1127`'s calibration-bar guard reads `imp.getOverlay().isCalibrationBar()`;
        `ij1/overlay.py` has no calibration-bar flag on an overlay, which
        `ij1/calibration_bar.py` owns, so the guard is `False` here — an image with a
        calibration bar is adjusted where ij1 beeps. Declared rather than built: the flag is
        set by a row that has never run, so the arm is unreachable from any click this port
        can make.

        `:1151`'s `IJ.shiftKeyDown()` has no key-state table here either, so the composite
        branch is taken only through `balance && channels==7`, which is the half a click can
        reach.
        """
        min_value = self.min_slider_value                          # :1103
        max_value = self.max_slider_value                          # :1104
        b_value = self.brightness_value                            # :1105
        c_value = self.contrast_value                              # :1106
        if self.do_reset:                                          # :1107
            action = contrast_adjuster.RESET
        elif self.do_auto_adjust:                                  # :1108
            action = contrast_adjuster.AUTO
        elif self.do_set:                                          # :1109
            action = contrast_adjuster.SET
        elif self.do_apply_lut:                                    # :1110
            action = contrast_adjuster.APPLY
        elif self.min_slider_value >= 0:                           # :1111
            action = contrast_adjuster.MIN
        elif self.max_slider_value >= 0:                           # :1112
            action = contrast_adjuster.MAX
        elif self.brightness_value >= 0:                           # :1113
            action = contrast_adjuster.BRIGHTNESS
        elif self.contrast_value >= 0:                             # :1114
            action = contrast_adjuster.CONTRAST
        else:                                                      # :1115
            return
        self.min_slider_value = self.max_slider_value = -1         # :1116
        self.brightness_value = self.contrast_value = -1
        self.do_reset = self.do_auto_adjust = False                # :1117
        self.do_set = self.do_apply_lut = False
        imp = WindowManager.current_image                          # :1118
        if imp is None:                                            # :1119
            IJ.beep()                                              # :1120
            IJ.show_status("No image")                             # :1121
            return                                                 # :1122
        if self.rgb_image and not imp.lock():                      # :1129
            return                                                 # :1130
        try:
            if action == contrast_adjuster.RESET:                  # :1132-1139
                self._reset(imp)
                if IJ.recording():                                 # :1134
                    from pyfiji.ij1 import recorder

                    if recorder.script_mode():                     # :1135
                        recorder.record_call("IJ.resetMinAndMax(imp);")    # :1136
                    else:
                        recorder.record("resetMinAndMax")          # :1138
            elif action == contrast_adjuster.AUTO:                 # :1141
                self._auto_adjust(imp)
            elif action == contrast_adjuster.SET:                  # :1142
                if self.window_level:
                    self._set_window_level(imp)
                else:
                    self._set_display_range(imp)
            elif action == contrast_adjuster.APPLY:                # :1143
                self._apply(imp)
            elif action == contrast_adjuster.MIN:                  # :1144
                self._adjust(imp, contrast_adjuster.adjust_min, min_value, self.min_slider)
            elif action == contrast_adjuster.MAX:                  # :1145
                self._adjust(imp, contrast_adjuster.adjust_max, max_value, self.max_slider)
            elif action == contrast_adjuster.BRIGHTNESS:           # :1146
                self._adjust(imp, contrast_adjuster.adjust_brightness, b_value,
                             self.brightness_slider)
            elif action == contrast_adjuster.CONTRAST:             # :1147
                self._adjust(imp, contrast_adjuster.adjust_contrast, c_value,
                             self.contrast_slider)
            self._update_plot()                                    # :1149
            self._update_labels(imp)                               # :1150
            imp.update_and_draw()                                  # :1154
        finally:
            if self.rgb_image:                                     # :1155
                imp.unlock()                                       # :1156

    def _reset_rgb(self, imp):
        """`resetRGB(ImageProcessor)`, ContrastAdjuster.java:549-556."""
        if imp.image_type != COLOR_RGB:                            # :550-551
            return
        dmin, dmax = imp.display_range()
        if dmin == 0 and dmax == 255 and not color_processor.ca_snapshot(imp):  # :552
            color_processor.snapshot(imp)                          # :553
            color_processor.ca_snapshot(imp, True)                 # :554

    def _do_masking(self, imp):
        """`doMasking(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:508-518."""
        mask = plugin_filter_runner.mask_of(imp)                   # :509
        if mask is not None and imp.roi is not None:               # :510
            rect = imp.roi.bounds_rect()                           # :511
            plane = imp.processor()
            clipped = image_processor.set_roi_mask(plane, rect, mask)  # :512-515
            roi_rect = image_processor.set_roi(plane, rect)
            if clipped is not None:
                color_processor.reset(imp, mask=clipped, roi=roi_rect)  # :516

    def _adjust(self, imp, arithmetic, value, source):
        """The four slider arms, ContrastAdjuster.java:520-586 — one shape four times.

            resetRGB(ip); ... the arithmetic ...
            setMinAndMax(imp, min, max);
            if (min==max) setThreshold(ip);          // not on adjustContrast
            if (RGBImage) doMasking(imp, ip);
            updateScrollBars(<this slider>, false);
        """
        if arithmetic in (contrast_adjuster.adjust_min, contrast_adjuster.adjust_max):
            self._reset_rgb(imp)                                   # :521, :535
        self.min, self.max = arithmetic(self.min, self.max, value,
                                        self.default_min, self.default_max,
                                        self.slider_range)
        self._set_min_and_max(imp, self.min, self.max)             # :527
        if self.min == self.max and arithmetic is not contrast_adjuster.adjust_contrast:
            self._set_threshold(imp)                               # :528-529
        if self.rgb_image:                                         # :530, :545, :566, :584
            self._do_masking(imp)
        self._update_scroll_bars(source, False)                    # :531

    def _set_threshold(self, imp):
        """`setThreshold(ImageProcessor)`, ContrastAdjuster.java:806-813.

            if (!(ip instanceof ByteProcessor)) return;
            if (((ByteProcessor)ip).isInvertedLut()) ip.setThreshold(max, 255, NO_LUT_UPDATE);
            else ip.setThreshold(0, max, NO_LUT_UPDATE);

        **8-bit only**, and the inverted-LUT arm thresholds the *upper* half where the plain
        one thresholds the lower — because an inverted LUT draws high values dark, so
        "everything at or below the collapsed window" is the same set of pixels spelled from
        the other end.
        """
        from pyfiji.ij1.image_processor import NO_LUT_UPDATE

        if imp.image_type not in (GRAY8, COLOR_256):               # :807-808
            return
        if imp.is_inverted_lut():                                  # :809
            imp.set_threshold(self.max, 255, NO_LUT_UPDATE)        # :810
        else:                                                      # :811
            imp.set_threshold(0, self.max, NO_LUT_UPDATE)          # :812

    def _reset(self, imp):
        """`reset(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:588-605.

            if (RGBImage) ip.reset();
            if (bitDepth==16 || bitDepth==32) {
                imp.resetDisplayRange();
                defaultMin = imp.getDisplayRangeMin(); defaultMax = ...;
                plot.defaultMin = defaultMin; plot.defaultMax = defaultMax;
            }
            min = defaultMin; max = defaultMax;
            setMinAndMax(imp, min, max); updateScrollBars(null, false);
            plotHistogram(imp); autoThreshold = 0;

        **An 8-bit image's `Reset` does not re-scan anything**: the `bitDepth` test skips
        the whole block, so `defaultMin`/`defaultMax` keep whatever `setupNewImage:362-363`
        put there, which is a hard 0..255. That is why `Reset` on an 8-bit image is
        instantaneous and on a 16-bit one is a full `resetDisplayRange`.
        """
        if self.rgb_image:                                         # :589-590
            color_processor.reset(imp)
        if imp.bit_depth() in (16, 32):                            # :591-592
            imp.reset_display_range()                              # :593
            self.default_min, self.default_max = imp.display_range()   # :594-595
            self.plot.default_min = self.default_min               # :596
            self.plot.default_max = self.default_max               # :597
        self.min = self.default_min                                # :599
        self.max = self.default_max                                # :600
        self._set_min_and_max(imp, self.min, self.max)             # :601
        self._update_scroll_bars(None, False)                      # :602
        self._plot_histogram(imp)                                  # :603
        self.auto_threshold = 0                                    # :604

    def _auto_adjust(self, imp):
        """`autoAdjust(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:815-864.

        The histogram walk and the halving ladder are
        `contrast_adjuster.auto_range` and `.next_auto_threshold`; what is here is the
        statistics call, the `None` arm and the two `Roi` statements around the RGB one.

        **The roi is kept**, which `setupNewImage`'s is not: `:818`'s `getRawStatistics()`
        measures the *selection* where `:357`'s measures the plane, so `Auto` with a
        selection stretches to that selection's content and `Reset` goes back to the whole
        plane's. Two calls to the same method eleven lines apart with opposite roi handling,
        and it is the thing about this button a user actually notices.
        """
        if self.rgb_image:                                         # :816-817
            color_processor.reset(imp)
        self.auto_threshold = contrast_adjuster.next_auto_threshold(
            self.auto_threshold)                                   # :821-824
        stats = imp.get_raw_statistics()                           # :818
        found = contrast_adjuster.auto_range(stats, self.auto_threshold)   # :819-850
        roi = imp.roi                                              # :844
        if found is None:                                          # :853-855
            self._reset(imp)
            return
        if self.rgb_image:                                         # :846
            imp.delete_roi()
        self.min, self.max = found                                 # :847-850
        self._set_min_and_max(imp, self.min, self.max)             # :851
        if self.rgb_image and roi is not None:                     # :852
            imp.roi = roi
        self._update_scroll_bars(None, False)                      # :857
        if IJ.recording():                                         # :858-863
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                             # :859
                recorder.record_call(
                    'IJ.run(imp, "Enhance Contrast", "saturated=0.35");'
                )                                                  # :860
            else:
                recorder.record("run", "Enhance Contrast", "saturated=0.35")   # :862

    def _set_display_range(self, imp):
        """`setMinAndMax(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:866-942 — *Set*.

        A `GenericDialog` with two numeric fields at `digits` decimals, the
        `sixteenBitRanges` `Choice`, and one or two checkboxes — the second only on a
        composite with more than one channel (`:881-885`), which is why the reads at
        `:901-903` are conditional and a port that always read three would be one field out
        on every ordinary image.

        **`:896-900` re-reads the range after the 16-bit choice moves it**: changing the
        preference on a GRAY16 image calls `reset` and then takes the *reset* values rather
        than the typed ones, so typing 10..200 and switching to 12-bit in the same dialog
        discards what was typed. ij1's, and it is the one place in this dialog where two
        fields fight.

        `maxValue>=minValue` (`:904`) is the whole validation: an inverted pair is silently
        ignored rather than refused.
        """
        self.min, self.max = imp.display_range()                   # :867-868
        cal = imp.calibration                                      # :869
        min_value = cal.get_c_value(self.min)                      # :870
        max_value = cal.get_c_value(self.max)                      # :871
        channels = imp.n_channels                                  # :872
        gd = generic_dialog.GenericDialog("Set Display Range")     # :873
        gd.add_numeric_field("Minimum displayed value: ", min_value, self.digits, 9, "")
        gd.add_numeric_field("Maximum displayed value: ", max_value, self.digits, 9, "")
        gd.add_choice("Unsigned 16-bit range:", list(contrast_adjuster.SIXTEEN_BIT_RANGES),
                      contrast_adjuster.SIXTEEN_BIT_RANGES[
                          contrast_adjuster.get_16bit_range_index(
                              contrast_adjuster.default_16bit_range())])   # :876
        label = "Propagate to all other "                          # :877
        label += (f"{channels} channel images" if imp.composite
                  else "open images")                              # :878
        gd.add_checkbox(label, False)                              # :879
        all_channels = False                                       # :880
        two_boxes = imp.composite and channels > 1                 # :881
        if two_boxes:                                              # :882-884
            label = "Propagate to the other "
            label += ("channel of this image" if channels == 2
                      else f"{channels - 1} channels of this image")
            gd.add_checkbox(label, all_channels)                   # :884
        gd.show_dialog()                                           # :886
        if gd.was_canceled:                                        # :887-888
            return
        min_value = gd.get_next_number()                           # :889
        max_value = gd.get_next_number()                           # :890
        min_value = cal.get_raw_value(min_value)                   # :891
        max_value = cal.get_raw_value(max_value)                   # :892
        range_index = gd.get_next_choice_index()                   # :893
        range1 = contrast_adjuster.default_16bit_range()           # :894
        range2 = contrast_adjuster.set_16bit_range(range_index)    # :895
        if (range1 != range2 and imp.image_type == GRAY16          # :896
                and not cal.is_signed_16bit()):
            self._reset(imp)                                       # :897
            min_value = imp.display_range()[0]                     # :898
            max_value = imp.display_range()[1]                     # :899
        propagate_all = gd.get_next_boolean()                      # :901
        if two_boxes:                                              # :902-903
            all_channels = gd.get_next_boolean()
        if max_value >= min_value:                                 # :904
            self.min = min_value                                   # :905
            self.max = max_value                                   # :906
            self._set_min_and_max(imp, self.min, self.max)         # :907
            self._update_scroll_bars(None, False)                  # :908
            if self.rgb_image:                                     # :909
                self._do_masking(imp)
            if all_channels:                                       # :910
                channel, slice_n, frame = imp.position             # :911
                for c in range(1, channels + 1):                   # :912
                    imp.set_position(c, slice_n, frame)            # :913
                    imp.set_display_range(self.min, self.max)      # :914
                if len(imp.luts) < channels:                       # :917
                    composite_image.reset(imp)
                elif (channels > composite_image.MAX_CHANNELS
                      and imp.display_mode == composite_image.COMPOSITE):
                    composite_image.set_mode(imp, composite_image.COLOR)
                imp.set_position(channel, slice_n, frame)          # :918
            if propagate_all:                                      # :920
                contrast_adjuster.propagate(imp)                   # :921
            if IJ.recording():                                     # :922-940
                from pyfiji.ij1 import recorder

                if imp.bit_depth() == 32:                          # :923
                    record_set_min_and_max(self.min, self.max)     # :924
                else:                                              # :925
                    imin = contrast_adjuster.to_int(self.min)      # :926
                    imax = contrast_adjuster.to_int(self.max)      # :927
                    if cal.is_signed_16bit():                      # :928
                        imin = contrast_adjuster.to_int(cal.get_c_value(imin))  # :929
                        imax = contrast_adjuster.to_int(cal.get_c_value(imax))  # :930
                    record_set_min_and_max(imin, imax)             # :932
                if range2 > 0:                                     # :934
                    if recorder.script_mode():                     # :935
                        recorder.record_call(
                            f"ImagePlus.setDefault16bitRange({range2});"
                        )                                          # :936
                    else:
                        recorder.record_string(
                            f'call("ij.ImagePlus.setDefault16bitRange", {range2});\n'
                        )                                          # :938

    def _set_window_level(self, imp):
        """`setWindowLevel(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:1021-1066.

        The `W&L` arm's *Set*: **centre and width** rather than minimum and maximum, which
        is the whole of what this window is for — a medical-imaging convention where the
        same two numbers are called level and window. Three fields where the other dialog
        has five, no 16-bit choice, and one checkbox.

        `levelValue-(windowValue/2.0)` and `+` are the inverse of `window_level_label_text`'s
        pair, so the dialog opens showing exactly what the two labels show.
        """
        self.min, self.max = imp.display_range()                   # :1022-1023
        cal = imp.calibration                                      # :1024
        min_value = cal.get_c_value(self.min)                      # :1025
        max_value = cal.get_c_value(self.max)                      # :1026
        window_value = max_value - min_value                       # :1028
        level_value = min_value + window_value / 2.0               # :1029
        gd = generic_dialog.GenericDialog("Set W&L")               # :1030
        gd.add_numeric_field("Window Center (Level): ", level_value, self.digits, 9, "")
        gd.add_numeric_field("Window Width: ", window_value, self.digits, 9, "")
        gd.add_checkbox("Propagate to all open images", False)     # :1033
        gd.show_dialog()                                           # :1034
        if gd.was_canceled:                                        # :1035-1036
            return
        level_value = gd.get_next_number()                         # :1037
        window_value = gd.get_next_number()                        # :1038
        min_value = level_value - window_value / 2.0               # :1039
        max_value = level_value + window_value / 2.0               # :1040
        min_value = cal.get_raw_value(min_value)                   # :1041
        max_value = cal.get_raw_value(max_value)                   # :1042
        propagate_all = gd.get_next_boolean()                      # :1043
        if max_value >= min_value:                                 # :1044
            self.min = min_value                                   # :1045
            self.max = max_value                                   # :1046
            self._set_min_and_max(imp, min_value, max_value)       # :1047
            self._update_scroll_bars(None, False)                  # :1048
            if self.rgb_image:                                     # :1049
                self._do_masking(imp)
            if propagate_all:                                      # :1050
                contrast_adjuster.propagate(imp)                   # :1051
            if IJ.recording():                                     # :1052-1064
                if imp.bit_depth() == 32:                          # :1053
                    record_set_min_and_max(self.min, self.max)     # :1054
                else:                                              # :1055
                    imin = contrast_adjuster.to_int(self.min)      # :1056
                    imax = contrast_adjuster.to_int(self.max)      # :1057
                    if cal.is_signed_16bit():                      # :1058
                        imin = contrast_adjuster.to_int(cal.get_c_value(imin))  # :1059
                        imax = contrast_adjuster.to_int(cal.get_c_value(imax))  # :1060
                    record_set_min_and_max(imin, imax)             # :1062

    def _apply_table_to_slice(self, imp, bit_depth, table, roi_rect, mask):
        """Apply LUT table to the current slice, restoring pixels outside `mask`."""
        from pyfiji.ij1 import byte_processor, short_processor

        plane = imp.processor()
        snap = None
        if mask is not None or imp.stack_size() == 1 or imp.composite:
            plane, snap = image_processor.snapshot(plane)          # :704, :711, :717
        rect = image_processor.set_roi(plane, roi_rect) if roi_rect is not None else None
        if bit_depth == 8:
            if rect is None:
                plane.pixels[:] = byte_processor.apply_table(plane.pixels, table)  # :705, :718
            else:
                rx, ry, rw, rh = rect
                if rw > 0 and rh > 0:
                    plane.pixels[ry:ry + rh, rx:rx + rw] = byte_processor.apply_table(
                        plane.pixels[ry:ry + rh, rx:rx + rw], table)
        else:
            pixels, (low, high) = short_processor.apply_table(
                plane.pixels, table, rect=rect)                    # :705, :718
            plane.pixels[:] = pixels
            imp.set_display_range(low, high)
        if mask is not None and snap is not None and roi_rect is not None:  # :706, :713, :719
            clipped = image_processor.set_roi_mask(plane, roi_rect, mask)
            if clipped is not None and rect is not None:
                rx, ry, rw, rh = rect
                box_pix = plane.pixels[ry:ry + rh, rx:rx + rw]
                box_snap = snap[ry:ry + rh, rx:rx + rw]
                outside = np.asarray(clipped) == 0
                box_pix[outside] = box_snap[outside]

    def _apply_rgb(self, imp):
        """`applyRGB(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:737-763."""
        dmin, dmax = imp.display_range()
        record_set_min_and_max(dmin, dmax)                         # :738
        color_processor.snapshot(imp)                              # :739
        color_processor.set_min_and_max(imp, 0, 255)               # :740
        self._reset(imp)                                           # :741

    def _apply_rgb_stack(self, imp):
        """`applyRGBStack(ImagePlus)`, ContrastAdjuster.java:765-804."""
        minimum, maximum = imp.display_range()                     # :766-767
        current = imp.current_slice                                # :769
        n = imp.stack_size()                                       # :770
        if not IJ.show_message_with_cancel(                        # :771-774
                "Update Entire Stack?",
                f"Apply brightness and contrast settings\n"
                f"to all {n} slices in the stack?\n \n"
                "NOTE: There is no Undo for this operation."):
            return                                                 # :775
        mask = plugin_filter_runner.mask_of(imp)                   # :776
        roi_rect = imp.roi.bounds_rect() if imp.roi is not None else None  # :777
        ch = (self.channels
              if self.channels != contrast_adjuster.ALL_CHANNELS else 7)
        for i in range(1, n + 1):                                  # :779
            IJ.show_progress_index(i, n)                           # :780
            IJ.show_status(f"{i}/{n}")                             # :781
            if i != current:                                       # :782
                c, z, t = imp.position_from_index(i)
                arr = imp.plane(c, z, t)                           # :783
                snap = np.array(arr, copy=True) if mask is not None else None  # :785
                plane = image_processor.Plane(arr, COLOR_RGB)
                updated = color_processor.set_min_and_max(
                    plane, minimum, maximum, channels=ch, roi=roi_rect)  # :786-789
                arr[...] = updated.pixels
                if mask is not None and roi_rect is not None:      # :790
                    clipped = image_processor.set_roi_mask(plane, roi_rect, mask)
                    clipped_rect = image_processor.set_roi(plane, roi_rect)
                    if clipped is not None:
                        rx, ry, rw, rh = clipped_rect
                        box_pix = arr[ry:ry + rh, rx:rx + rw]
                        box_snap = snap[ry:ry + rh, rx:rx + rw]
                        outside = np.asarray(clipped) == 0
                        box_pix[outside] = box_snap[outside]
        imp.set_slice(current)                                     # :794
        imp.changes = True                                         # :795
        self.previous_image_id = 0                                 # :796
        self.setup()                                               # :797
        if IJ.recording():                                         # :798-803
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                             # :799
                recorder.record_call('IJ.run(imp, "Apply LUT", "stack");')  # :800
            else:
                recorder.record("run", "Apply LUT", "stack")       # :802

    def _apply(self, imp):
        """`apply(ImagePlus, ImageProcessor)`, ContrastAdjuster.java:639-735 — the pixels."""
        if self.balance and imp.composite:                         # :640-641
            return
        bit_depth = imp.bit_depth()                                # :642
        if bit_depth in (8, 16):                                   # :643
            if not IJ.show_message_with_cancel(                    # :645-646
                    contrast_adjuster.APPLY_WARNING_TITLE,
                    contrast_adjuster.APPLY_WARNING):
                return
        already_locked = imp.locked
        if self.rgb_image and already_locked:                      # :649-650
            imp.unlock()
        if not imp.lock():                                         # :651-652
            return
        option = None
        applied = False
        try:
            if self.rgb_image:                                     # :653
                if imp.stack_size() > 1:                           # :654
                    self._apply_rgb_stack(imp)                     # :655
                else:                                              # :656
                    self._apply_rgb(imp)                           # :657
                return                                             # :658
            if bit_depth == 32:                                    # :660
                IJ.beep()                                          # :661
                IJ.error(contrast_adjuster.APPLY_32BIT_ERROR)      # :662
                return
            minimum, maximum = imp.display_range()
            table = contrast_adjuster.apply_table_values(          # :666-685
                bit_depth, minimum, maximum,
                contrast_adjuster.default_16bit_range())
            roi_rect = imp.roi.bounds_rect() if imp.roi is not None else None  # :686
            mask = plugin_filter_runner.mask_of(imp)               # :700
            if imp.stack_size() > 1 and not imp.composite:         # :687
                d = yes_no_cancel_dialog.YesNoCancelDialog(        # :689-690
                    None, "Entire Stack?",
                    f"Apply LUT to all {imp.stack_size()} stack slices?")
                if d.cancel_pressed:                               # :691
                    return                                         # :692
                if d.yes_pressed:                                  # :693
                    if imp.planes.is_virtual():                    # :694
                        IJ.error(                                  # :696
                            "\"Apply\" does not work with virtual stacks. Use\n"
                            "Image>Duplicate to convert to a normal stack.")
                        return                                     # :697
                    current = imp.current_slice                    # :699
                    for i in range(1, imp.stack_size() + 1):       # :701
                        imp.set_slice(i)                           # :702
                        self._apply_table_to_slice(
                            imp, bit_depth, table, roi_rect, mask) # :704-706
                    imp.set_slice(current)                         # :708
                    option = "stack"                               # :709
                else:                                              # :710
                    self._apply_table_to_slice(
                        imp, bit_depth, table, roi_rect, mask)     # :711-713
                    option = "slice"                               # :714
            else:                                                  # :716
                self._apply_table_to_slice(
                    imp, bit_depth, table, roi_rect, mask)         # :717-719
            self._reset(imp)                                       # :721
            imp.changes = True                                     # :722
            applied = True
        finally:
            if not (self.rgb_image and already_locked):
                imp.unlock()                                       # :723
        if applied and IJ.recording():                             # :724-734
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                             # :725
                opt = "" if option is None else option             # :726
                recorder.record_call(f'IJ.run(imp, "Apply LUT", "{opt}");')  # :727
            elif option is not None:                               # :729
                recorder.record("run", "Apply LUT", option)        # :730
            else:
                recorder.record("run", "Apply LUT")                # :732

    # -- close and activation, :1159-1186 -----------------------------------
    def close(self):
        """`close()`, ContrastAdjuster.java:1160-1168 — ij1's own *"Overrides close() in
        PlugInDialog."*

        `super.close()` first (`:1161`) — hide plus `WindowManager.removeWindow` — then the
        statics, then the thread. `contrast_adjuster.closed` is the statics half and it is
        the one statement that outlives the window; `done` and `notify` are the two here,
        and they are what lets the worker fall out of `:1090` instead of parking forever.

        `Prefs.saveLocation` (`:1164`) is the ij1 module's named absence, and it is the one
        ij1 reaches on *two* paths here where other classes reach it on one — `run:80` saves
        the location of a window it is about to replace, which is the three-row door.
        """
        super().close()                                            # :1161
        contrast_adjuster.closed()                                 # :1162
        with self._wake:
            self._done = True                                      # :1163
            self._wake.notify()                                    # :1166

    def window_activated(self):
        """`windowActivated(WindowEvent)`, ContrastAdjuster.java:1170-1186.

            super.windowActivated(e);
            Window owin = e.getOppositeWindow();
            if (owin==null || !(owin instanceof ImageWindow)) return;
            ... if (IJ.isMacro() && bitDepth==24) return; ...
            previousImageID = 0; // user may have modified image
            setup();
            WindowManager.setWindow(this);

        **The guard is on the window being left, not on this one.** `getOppositeWindow()` is
        the window that lost focus, so this re-reads the image only when the user came here
        *from an image window* — bringing B&C forward from the toolbar leaves the sliders
        where they were. Qt's `QEvent.ActivationChange` carries no opposite window, so this
        port cannot ask; it re-reads on every activation, which is ij1's behaviour for the
        commonest path and a divergence for the others. Stated here because the difference
        is visible: a user who adjusts, clicks the Log window and comes back sees the
        sliders re-derived here and unchanged in ij1.

        `previousImageID = 0` is what defeats `_setup_image`'s three-way staleness test, and
        ij1's comment says why: the user may have modified the image without changing its
        identity, slice or type.
        """
        super().window_activated()                                 # :1171
        self.previous_image_id = 0                                 # :1183
        self.setup()                                               # :1184
        WindowManager.set_window(self)                             # :1185

    def update_and_draw(self):
        """`updateAndDraw()`, ContrastAdjuster.java:1207-1210 — ij1's own *"Resets this
        ContrastAdjuster and brings it to the front."*

            previousImageID = 0;
            toFront();

        **No caller in ij1's whole tree**: `grep -rn "updateAndDraw()" ij/` finds this
        declaration and `ImagePlus`'s unrelated method of the same name, and nothing calls
        *this* one — it is public API for a plugin nobody wrote, which is the same shape
        `ij1/sync_windows.py`'s three caller-less methods have. Transcribed for that reason
        and pinned by a test that re-greps rather than restating.
        """
        self.previous_image_id = 0                                 # :1208
        self.to_front()                                            # :1209
