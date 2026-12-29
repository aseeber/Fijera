"""SCAFFOLDING — the Color Thresholder window and panel, Qt over `ij1/color_thresholder.py`.

Headless-safe Qt presentation of `ij.plugin.frame.ColorThresholder` (`ColorThresholder.java:89-472`
and `BandPlot`, `:1415-1566`). Construction never shows a window on screen; `MainWindow` or a
caller calls `show()` when displaying interactively.
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import color_thresholder, gui, imagej
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame


class BandPlot(QWidget):
    """`ColorThresholder.BandPlot`, ColorThresholder.java:1415-1566."""

    WIDTH = color_thresholder.BandPlotModel.WIDTH
    HEIGHT = color_thresholder.BandPlotModel.HEIGHT

    def __init__(self, model: color_thresholder.BandPlotModel, parent=None):
        super().__init__(parent)
        self.model = model
        self.setFixedSize(self.WIDTH + 1, self.HEIGHT + 1)      # :1428, :1434
        theme.subscribe(self.apply_theme)

    def apply_theme(self, _spec=None) -> None:
        """Repaint the band plot when the live theme changes."""
        try:
            if not shiboken6.isValid(self):
                return
            self.update()
        except RuntimeError:
            pass

    def paintEvent(self, event) -> None:                         # :1532-1559
        del event
        painter = QPainter(self)
        spec = theme.current_theme()
        is_dark = spec.name == "dark"
        hist = self.model.histogram
        active = hist is not None and self.model.hmax > 0
        if active:
            bg = QColor(*spec.hist_plot_bg) if is_dark else QColor(140, 152, 144)
            cap = QColor(*spec.hist_plot_fg) if is_dark else QColor(0, 0, 0)
            painter.fillRect(0, 0, self.WIDTH, self.HEIGHT, bg)  # :1539-1540
            h_colors = self.model.h_colors
            hmax = self.model.hmax
            for i in range(self.WIDTH):                          # :1541-1547
                if h_colors is not None:
                    r, g, b = h_colors[i]
                    if is_dark:
                        r, g, b = theme.ensure_contrast(
                            (r, g, b), spec.hist_plot_bg, theme.TEXT_CONTRAST
                        )
                    painter.setPen(QColor(r, g, b))
                h_hist = self.HEIGHT - int(self.HEIGHT * int(hist[i]) / hmax) - 6
                painter.drawLine(i, self.HEIGHT, i, h_hist)
                painter.setPen(cap)
                painter.drawLine(i, h_hist, i, h_hist)
        else:
            painter.fillRect(0, 0, self.WIDTH, self.HEIGHT,
                             QColor(*spec.hist_plot_bg))         # :1552-1553
        # In Light mode, active keeps IJ1's mid grey-green backdrop + black ink;
        # in Dark mode both active and empty use the dark plot surface + light ink.
        outline = (QColor(*spec.hist_plot_fg) if (not active or is_dark)
                   else QColor(0, 0, 0))                         # :1555-1558
        painter.setPen(outline)
        painter.drawLine(0, self.HEIGHT - 6, 256, self.HEIGHT - 6)
        painter.drawRect(0, 0, self.WIDTH, self.HEIGHT)
        painter.drawRect(
            int(self.model.min_hue),
            1,
            int(self.model.max_hue - self.model.min_hue),
            self.HEIGHT - 7,
        )
        painter.end()


class ColorThresholderPanel(QWidget):
    """Composable Qt panel for `ColorThresholder` controls and `BandPlot`s."""

    def __init__(self, model: color_thresholder.ColorThresholder | None = None, parent=None):
        super().__init__(parent)
        self.model = model if model is not None else color_thresholder.ColorThresholder()
        font10 = ij_font(10)
        font12 = ij_font(imagej.UI_FONT_SIZE)

        root = QVBoxLayout(self)
        root.setContentsMargins(5, 5, 5, 10)
        root.setSpacing(4)

        self.plot = BandPlot(self.model.plot, self)
        self.plot.setAccessibleName("Hue histogram")
        self.splot = BandPlot(self.model.splot, self)
        self.splot.setAccessibleName("Saturation histogram")
        self.bplot = BandPlot(self.model.bplot, self)
        self.bplot.setAccessibleName("Brightness histogram")

        self.labelh = QLabel("Hue", self)
        self.labelh.setAlignment(Qt.AlignCenter)
        self.labels = QLabel("Saturation", self)
        self.labels.setAlignment(Qt.AlignCenter)
        self.labelb = QLabel("Brightness", self)
        self.labelb.setAlignment(Qt.AlignCenter)

        self.band_pass_h = QCheckBox("Pass", self)
        self.band_pass_h.setAccessibleName("Pass Hue band")
        self.band_pass_s = QCheckBox("Pass", self)
        self.band_pass_s.setAccessibleName("Pass Saturation band")
        self.band_pass_b = QCheckBox("Pass", self)
        self.band_pass_b.setAccessibleName("Pass Brightness band")
        for cb in (self.band_pass_h, self.band_pass_s, self.band_pass_b):
            cb.setChecked(True)
            cb.setFont(font12)

        self.min_slider = self._make_slider()
        self.min_slider.setAccessibleName("Hue minimum")
        self.max_slider = self._make_slider()
        self.max_slider.setAccessibleName("Hue maximum")
        self.min_slider2 = self._make_slider()
        self.min_slider2.setAccessibleName("Saturation minimum")
        self.max_slider2 = self._make_slider()
        self.max_slider2.setAccessibleName("Saturation maximum")
        self.min_slider3 = self._make_slider()
        self.min_slider3.setAccessibleName("Brightness minimum")
        self.max_slider3 = self._make_slider()
        self.max_slider3.setAccessibleName("Brightness maximum")

        self.label1 = self._make_value_label(font10)
        self.label2 = self._make_value_label(font10)
        self.label3 = self._make_value_label(font10)
        self.label4 = self._make_value_label(font10)
        self.label5 = self._make_value_label(font10)
        self.label6 = self._make_value_label(font10)

        bands_grid = QGridLayout()
        bands_grid.setSpacing(4)
        bands = (
            (self.labelh, self.plot, self.band_pass_h,
             self.min_slider, self.label1, self.max_slider, self.label2),
            (self.labels, self.splot, self.band_pass_s,
             self.min_slider2, self.label3, self.max_slider2, self.label4),
            (self.labelb, self.bplot, self.band_pass_b,
             self.min_slider3, self.label5, self.max_slider3, self.label6),
        )
        row = 0
        for name_lbl, plot_w, pass_cb, lo_s, lo_l, hi_s, hi_l in bands:
            bands_grid.addWidget(name_lbl, row, 0)
            row += 1
            bands_grid.addWidget(plot_w, row, 0)
            bands_grid.addWidget(pass_cb, row, 1)
            row += 1
            bands_grid.addWidget(lo_s, row, 0)
            bands_grid.addWidget(lo_l, row, 1)
            row += 1
            bands_grid.addWidget(hi_s, row, 0)
            bands_grid.addWidget(hi_l, row, 1)
            row += 1
        root.addLayout(bands_grid)

        choices_grid = QGridLayout()
        choices_grid.addWidget(QLabel("Thresholding method:", self), 0, 0, Qt.AlignRight)
        self.method_choice = QComboBox(self)
        self.method_choice.setAccessibleName("Thresholding method")
        self.method_choice.addItems(list(color_thresholder.METHOD_NAMES))
        self.method_choice.setCurrentText(color_thresholder.method)
        choices_grid.addWidget(self.method_choice, 0, 1)

        choices_grid.addWidget(QLabel("Threshold color:", self), 1, 0, Qt.AlignRight)
        self.mode_choice = QComboBox(self)
        self.mode_choice.setAccessibleName("Threshold color")
        self.mode_choice.addItems(list(color_thresholder.MODES))
        self.mode_choice.setCurrentIndex(color_thresholder.mode)
        choices_grid.addWidget(self.mode_choice, 1, 1)

        choices_grid.addWidget(QLabel("Color space:", self), 2, 0, Qt.AlignRight)
        self.color_space_choice = QComboBox(self)
        self.color_space_choice.setAccessibleName("Color space")
        self.color_space_choice.addItems(list(color_thresholder.COLOR_SPACES))
        self.color_space_choice.setCurrentIndex(self.model.color_space)
        choices_grid.addWidget(self.color_space_choice, 2, 1)
        root.addLayout(choices_grid)

        dark_row = QHBoxLayout()
        dark_row.addStretch(1)
        self.dark_background = QCheckBox("Dark background", self)
        self.dark_background.setChecked(self.model.dark_background)
        dark_row.addWidget(self.dark_background)
        dark_row.addStretch(1)
        root.addLayout(dark_row)

        btn_grid = QGridLayout()
        btn_grid.setSpacing(2)
        self.original_button = QPushButton("Original", self)
        self.filtered_button = QPushButton("Filtered", self)
        self.filtered_button.setEnabled(False)
        self.select_button = QPushButton("Select", self)
        self.sample_button = QPushButton("Sample", self)
        self.stack_button = QPushButton("Stack", self)
        self.macro_button = QPushButton("Macro", self)
        self.help_button = QPushButton("Help", self)
        buttons = (
            self.original_button,
            self.filtered_button,
            self.select_button,
            self.sample_button,
            self.stack_button,
            self.macro_button,
            self.help_button,
        )
        for idx, btn in enumerate(buttons):
            btn_grid.addWidget(btn, idx // 4, idx % 4)
        root.addLayout(btn_grid)

        self._wire_signals()
        self.sync_from_model()
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())

    def apply_theme(self, _spec=None) -> None:
        """Repaint plots and controls when the application theme switches."""
        try:
            if not shiboken6.isValid(self):
                return
            for plot_w in (self.plot, self.splot, self.bplot):
                if shiboken6.isValid(plot_w):
                    plot_w.update()
            self.update()
        except RuntimeError:
            pass

    def _make_slider(self) -> QSlider:
        slider = QSlider(Qt.Horizontal, self)
        slider.setRange(0, color_thresholder.SLIDER_RANGE - 1)
        return slider

    def _make_value_label(self, font) -> QLabel:
        lbl = QLabel("       ", self)
        lbl.setFont(font)
        lbl.setMinimumWidth(32)
        return lbl

    def _wire_signals(self) -> None:
        self.min_slider.valueChanged.connect(lambda v: self._on_slider("min_hue", v))
        self.max_slider.valueChanged.connect(lambda v: self._on_slider("max_hue", v))
        self.min_slider2.valueChanged.connect(lambda v: self._on_slider("min_sat", v))
        self.max_slider2.valueChanged.connect(lambda v: self._on_slider("max_sat", v))
        self.min_slider3.valueChanged.connect(lambda v: self._on_slider("min_bri", v))
        self.max_slider3.valueChanged.connect(lambda v: self._on_slider("max_bri", v))

        self.band_pass_h.toggled.connect(lambda checked: self._on_pass(0, checked))
        self.band_pass_s.toggled.connect(lambda checked: self._on_pass(1, checked))
        self.band_pass_b.toggled.connect(lambda checked: self._on_pass(2, checked))
        self.dark_background.toggled.connect(self._on_dark)

        self.method_choice.currentTextChanged.connect(self._on_method)
        self.mode_choice.currentIndexChanged.connect(self._on_mode)
        self.color_space_choice.currentIndexChanged.connect(self._on_color_space)

        self.original_button.clicked.connect(self._on_original)
        self.filtered_button.clicked.connect(self._on_filtered)
        self.select_button.clicked.connect(self._on_select)
        self.sample_button.clicked.connect(self._on_sample)
        self.stack_button.clicked.connect(self._on_stack)
        self.macro_button.clicked.connect(self.model.generate_macro)
        self.help_button.clicked.connect(self.model.show_help)

    def _on_slider(self, which: str, value: int) -> None:
        if not self.model.check_image():
            return
        getattr(self.model, f"adjust_{which}")(value)
        imp = WindowManager.current_image
        if imp is not None:
            self.model.reset(imp)
            self.model.apply(imp)
            imp.update_and_draw()
        self.model.update_plot()
        self.sync_from_model()

    def _on_pass(self, index: int, checked: bool) -> None:
        self.model.set_band_pass(index, checked, apply_now=True)
        self.sync_from_model()

    def _on_dark(self, checked: bool) -> None:
        self.model.set_dark_background(checked, apply_now=True)
        self.sync_from_model()

    def _on_method(self, text: str) -> None:
        self.model.set_method(text, apply_now=True)
        self.sync_from_model()

    def _on_mode(self, index: int) -> None:
        self.model.set_mode(index, apply_now=True)
        self.sync_from_model()

    def _on_color_space(self, index: int) -> None:
        self.model.set_color_space(index, apply_now=True)
        self.sync_from_model()

    def _on_original(self) -> None:
        if not self.model.check_image():
            IJ.beep()
            IJ.show_status("No Image")
            return
        self.model.show_original()
        self.sync_from_model()

    def _on_filtered(self) -> None:
        if not self.model.check_image():
            IJ.beep()
            IJ.show_status("No Image")
            return
        self.model.show_filtered()
        self.sync_from_model()

    def _on_select(self) -> None:
        if not self.model.check_image():
            IJ.beep()
            IJ.show_status("No Image")
            return
        self.model.create_selection()
        self.sync_from_model()

    def _on_sample(self) -> None:
        imp = WindowManager.current_image
        if imp is None:
            IJ.beep()
            IJ.show_status("No Image")
            return
        self.model.sample(imp)
        self.model.apply(imp)
        imp.update_and_draw()
        self.sync_from_model()

    def _on_stack(self) -> None:
        if not self.model.check_image():
            IJ.beep()
            IJ.show_status("No Image")
            return
        self.model.apply_stack()
        imp = WindowManager.current_image
        if imp is not None:
            imp.update_and_draw()
        self.sync_from_model()

    def sync_from_model(self) -> None:
        """Synchronize widgets from `self.model` without re-triggering listeners."""
        m = self.model
        names = m.update_names()
        self.labelh.setText(names[0])
        self.labels.setText(names[1])
        self.labelb.setText(names[2])

        for w, val in (
            (self.min_slider, m.min_hue),
            (self.max_slider, m.max_hue),
            (self.min_slider2, m.min_sat),
            (self.max_slider2, m.max_sat),
            (self.min_slider3, m.min_bri),
            (self.max_slider3, m.max_bri),
        ):
            blocked = w.blockSignals(True)
            try:
                w.setValue(int(val))
            finally:
                w.blockSignals(blocked)

        self.label1.setText(str(int(m.min_hue)))
        self.label2.setText(str(int(m.max_hue)))
        self.label3.setText(str(int(m.min_sat)))
        self.label4.setText(str(int(m.max_sat)))
        self.label5.setText(str(int(m.min_bri)))
        self.label6.setText(str(int(m.max_bri)))

        for cb, state in (
            (self.band_pass_h, m.band_pass_h),
            (self.band_pass_s, m.band_pass_s),
            (self.band_pass_b, m.band_pass_b),
            (self.dark_background, m.dark_background),
        ):
            blocked = cb.blockSignals(True)
            try:
                cb.setChecked(bool(state))
            finally:
                cb.blockSignals(blocked)

        blocked = self.color_space_choice.blockSignals(True)
        try:
            self.color_space_choice.setCurrentIndex(int(m.color_space))
        finally:
            self.color_space_choice.blockSignals(blocked)

        self.filtered_button.setEnabled(bool(m.filtered_enabled))
        self.plot.update()
        self.splot.update()
        self.bplot.update()


class ColorThresholderWindow(PlugInFrame):
    """`Image ▸ Adjust ▸ Color Threshold...`, `PlugInFrame` window over `ColorThresholder`."""

    def __init__(self, model: color_thresholder.ColorThresholder | None = None, parent=None):
        super().__init__(color_thresholder.WINDOW_TITLE, parent)
        self.model = model if model is not None else color_thresholder.ColorThresholder()
        WindowManager.add_window(self)
        self.panel = ColorThresholderPanel(self.model, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.panel)
        self.adjustSize()
        self._center()
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())
        if self.model.check_image():
            imp = WindowManager.current_image
            if imp is not None:
                self.model.reset(imp)
                self.model.apply(imp)
                imp.update_and_draw()
            self.panel.sync_from_model()

    def _center(self) -> None:
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center(
            (self.frameGeometry().width(), self.frameGeometry().height()),
            (area.x(), area.y(), area.width(), area.height()),
        )
        if loc is not None:
            self.move(*loc)

    def window_activated(self) -> None:
        super().window_activated()
        imp = WindowManager.current_image
        if imp is None or imp.bit_depth() != color_thresholder.RGB_BIT_DEPTH:
            IJ.beep()
            IJ.show_status("No RGB image")
        else:
            self.model.setup_image(imp)
            self.model.filtered_enabled = True
            self.panel.sync_from_model()

    def apply_theme(self, spec=None) -> None:
        """Repaint window and nested `BandPlot`s on live theme switch."""
        try:
            if not shiboken6.isValid(self):
                return
            active = theme.current_theme() if spec is None else spec
            if shiboken6.isValid(self.panel):
                self.panel.apply_theme(active)
            self.update()
        except RuntimeError:
            pass

    def close(self) -> None:
        theme.unsubscribe(self.apply_theme)
        if shiboken6.isValid(self.panel):
            theme.unsubscribe(self.panel.apply_theme)
            for plot_w in (self.panel.plot, self.panel.splot, self.panel.bplot):
                if shiboken6.isValid(plot_w):
                    theme.unsubscribe(plot_w.apply_theme)
        super().close()
        self.model.close()


def install_show_listener():
    """Install the headless-safe `ColorThresholder` Qt window seam."""
    color_thresholder.show_listener = lambda model=None: ColorThresholderWindow(model)
    return color_thresholder.show_listener
