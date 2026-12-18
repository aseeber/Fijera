"""Headless-safe tests for dark-theme canvas contrast (`ThresholdPlot`, `ColorPanelWidget`)
and `RoiManagerWindow` keyboard/status polish (w113-1).

Runs standalone under `--noconftest`, `w58_7_blockio`, `-W error::RuntimeWarning`,
both `QT_QPA_PLATFORM=offscreen` and native `QApplication`, with no real desktop window.
"""
from __future__ import annotations

import gc

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QImage, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import lut_editor, prefs, roi_manager, yes_no_cancel_dialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.lut_editor import ColorPanelWidget
from pyfiji.ui.roi_manager import RoiManagerWindow
from pyfiji.ui.threshold_adjuster import ThresholdPlot


def _grab_rgb_array(widget) -> np.ndarray:
    img = widget.grab().toImage().convertToFormat(QImage.Format_RGB32)
    return np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()


def _grab_rgb32_bytes(widget) -> bytes:
    img = widget.grab().toImage().convertToFormat(QImage.Format_RGB32)
    return bytes(img.constBits())


def _px(arr: np.ndarray, x: int, y: int) -> tuple[int, int, int]:
    r, g, b = arr[y, x]
    return (int(r), int(g), int(b))


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _reset_ui_state(qapp):
    WindowManager.reset()
    roi_manager.reset_statics()
    roi_manager.show_listener = None
    IJ.statuses.clear()
    IJ.messages.clear()
    IJ.get_error_message()
    theme.reset_theme(qapp, clear_snapshot=True)
    prefs.reset()
    yield
    manager = roi_manager.instance
    if manager is not None and manager.window is not None:
        manager.show_all_state = False
        manager.window.close()
    roi_manager.show_listener = None
    roi_manager.reset_statics()
    WindowManager.reset()
    IJ.statuses.clear()
    IJ.messages.clear()
    IJ.get_error_message()
    theme.reset_theme(qapp, clear_snapshot=True)
    prefs.reset()
    qapp.processEvents()
    gc.collect()


# ---------------------------------------------------------------------------
# 1. ThresholdPlot: dark-mode bar contrast, chromatic lifting, Light exactness
# ---------------------------------------------------------------------------
def test_threshold_plot_dark_grayscale_contrast_and_light_exactness(qapp):
    arr = np.tile(np.array([15, 30, 200], dtype=np.uint8), (20, 10))
    imp = ImagePlus("thresh-bins.tif", arr)
    plot = ThresholdPlot(1.0)
    try:
        plot.set_histogram(imp, False, False)

        # Light mode preserves exact damped LUT bar colors.
        light_arr = _grab_rgb_array(plot)
        light_bytes = _grab_rgb32_bytes(plot)
        assert _px(light_arr, 16, 24) == (15, 15, 15)
        assert _px(light_arr, 31, 24) == (30, 30, 30)
        assert _px(light_arr, 201, 24) == (189, 189, 189)

        # Live switch to Dark mode repaints automatically via theme.subscribe.
        theme.apply_theme("dark", qapp)
        dark_arr = _grab_rgb_array(plot)
        bg = theme.DARK_THEME.hist_plot_bg
        assert _px(dark_arr, 1, 24) == bg
        for x in (16, 31, 201):
            bar_rgb = _px(dark_arr, x, 24)
            assert bar_rgb == theme.DARK_THEME.hist_plot_bar
            assert theme.contrast_ratio(bar_rgb, bg) >= 4.5

        # Switching back to Light restores identical bytes.
        theme.apply_theme("light", qapp)
        assert _grab_rgb32_bytes(plot) == light_bytes
    finally:
        plot.deleteLater()
        qapp.processEvents()


def test_threshold_plot_dark_chromatic_lut_lifts_low_contrast_bars(qapp):
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[15] = (0, 0, 255)      # pure blue: contrast ~1.93 < 3.0 on dark bg
    palette[30] = (10, 0, 60)      # dark indigo: contrast ~1.07 < 3.0 on dark bg
    palette[200] = (0, 200, 0)     # bright green: already >= 3.0 (damped slightly by ij1)

    arr = np.tile(np.array([15, 30, 200], dtype=np.uint8), (20, 10))
    imp = ImagePlus("thresh-chroma.tif", arr)
    imp.color_model = Lut(palette=palette)

    plot = ThresholdPlot(1.0)
    try:
        plot.set_histogram(imp, False, False)
        theme.apply_theme("dark", qapp)
        dark_arr = _grab_rgb_array(plot)
        bg = theme.DARK_THEME.hist_plot_bg

        for x in (16, 31, 201):
            bar_rgb = _px(dark_arr, x, 24)
            assert theme.contrast_ratio(bar_rgb, bg) >= 3.0, (x, bar_rgb)
        # Pure blue was lifted symmetrically (r == g > 0, b == 255).
        blue_lifted = _px(dark_arr, 16, 24)
        assert blue_lifted[0] == blue_lifted[1] > 0 and blue_lifted[2] == 255
    finally:
        plot.deleteLater()
        qapp.processEvents()


def test_threshold_plot_survives_delete_later_before_theme_switch(qapp):
    plot = ThresholdPlot(1.0)
    plot.deleteLater()
    qapp.processEvents()
    gc.collect()
    theme.apply_theme("dark", qapp)
    theme.apply_theme("light", qapp)


# ---------------------------------------------------------------------------
# 2. ColorPanelWidget: live lut_empty_bg, dark cell borders, Light exactness
# ---------------------------------------------------------------------------
def test_color_panel_widget_dark_borders_empty_bg_and_light_exactness(qapp):
    imp = ImagePlus("lut-test.tif", np.zeros((8, 8), dtype=np.uint8))
    panel = lut_editor.ColorPanel(imp)
    panel.map_size = 240  # expose empty slots in the bottom row
    widget = ColorPanelWidget(panel)
    try:
        light_arr = _grab_rgb_array(widget)
        light_bytes = _grab_rgb32_bytes(widget)
        empty_x = 5
        empty_y = 15 * lut_editor.ENTRY_HEIGHT + 5

        assert _px(light_arr, empty_x, empty_y) == theme.LIGHT_THEME.lut_empty_bg
        # Cell 0 is (0, 0, 0): Light mode draws black top/left border and white 3D highlight.
        assert _px(light_arr, 1, 0) == (0, 0, 0)
        assert _px(light_arr, 0, 1) == (0, 0, 0)
        assert _px(light_arr, 11, 11) == (255, 255, 255)
        assert _px(light_arr, 5, 5) == (0, 0, 0)

        # Live switch to Dark mode repaints empty background and dark-entry borders.
        theme.apply_theme("dark", qapp)
        dark_arr = _grab_rgb_array(widget)
        assert _px(dark_arr, empty_x, empty_y) == theme.DARK_THEME.lut_empty_bg
        top_border = _px(dark_arr, 1, 0)
        left_border = _px(dark_arr, 0, 1)
        assert top_border == theme.DARK_THEME.image_border
        assert left_border == theme.DARK_THEME.image_border
        assert theme.contrast_ratio(top_border, (0, 0, 0)) >= 2.5
        assert _px(dark_arr, 11, 11) == theme.DARK_THEME.palette_light
        assert _px(dark_arr, 5, 5) == (0, 0, 0)

        # Switching back to Light restores identical bytes.
        theme.apply_theme("light", qapp)
        assert _grab_rgb32_bytes(widget) == light_bytes
    finally:
        widget.deleteLater()
        qapp.processEvents()


def test_color_panel_widget_survives_delete_later_before_theme_switch(qapp):
    imp = ImagePlus("lut-gc.tif", np.zeros((8, 8), dtype=np.uint8))
    widget = ColorPanelWidget(lut_editor.ColorPanel(imp))
    widget.deleteLater()
    qapp.processEvents()
    gc.collect()
    theme.apply_theme("dark", qapp)
    theme.apply_theme("light", qapp)


# ---------------------------------------------------------------------------
# 3. RoiManagerWindow: Key_Delete/Backspace, multi-selection status, lifecycle
# ---------------------------------------------------------------------------
def _make_roi_manager_window():
    mgr = roi_manager.RoiManager()
    roi_manager.instance = mgr
    win = RoiManagerWindow(mgr)
    mgr.window = win
    return mgr, win


def test_roi_manager_key_delete_and_backspace_and_empty_noop(qapp, monkeypatch):
    def _no_modal(*_args, **_kwargs):
        raise AssertionError("YesNoCancelDialog must not be invoked on empty Delete/Backspace")

    monkeypatch.setattr(yes_no_cancel_dialog, "YesNoCancelDialog", _no_modal)

    mgr, win = _make_roi_manager_window()
    try:
        # Empty list: both Delete and Backspace are silent no-ops.
        for key in (Qt.Key_Delete, Qt.Key_Backspace):
            QApplication.sendEvent(win.list, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))
            QTest.keyClick(win.list, key)
        assert mgr.get_count() == 0
        assert IJ.messages == []
        assert IJ.get_error_message() is None

        # Populated list with empty selection: still a silent no-op.
        for i in range(3):
            mgr.add_at(None, Roi(i * 10, i * 10, 4, 4), -1)
        win.list.clearSelection()
        for key in (Qt.Key_Delete, Qt.Key_Backspace):
            QApplication.sendEvent(win.list, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))
            QTest.keyClick(win.list, key)
        assert mgr.get_count() == 3
        assert IJ.messages == []
        assert IJ.get_error_message() is None

        # Selected ROI deleted via Key_Delete.
        win.list.item(1).setSelected(True)
        QTest.keyClick(win.list, Qt.Key_Delete)
        assert mgr.get_count() == 2
        assert [mgr.get_roi(i).bounds_rect() for i in range(2)] == [(0, 0, 4, 4), (20, 20, 4, 4)]

        # Selected ROI deleted via Key_Backspace.
        win.list.item(0).setSelected(True)
        QApplication.sendEvent(win.list, QKeyEvent(QEvent.KeyPress, Qt.Key_Backspace, Qt.NoModifier))
        assert mgr.get_count() == 1
        assert mgr.get_roi(0).bounds_rect() == (20, 20, 4, 4)
    finally:
        win.close()
        win.deleteLater()
        qapp.processEvents()


def test_roi_manager_multi_selection_reports_status(qapp):
    mgr, win = _make_roi_manager_window()
    try:
        for i in range(3):
            mgr.add_at(None, Roi(i * 5, i * 5, 3, 3), -1)
        IJ.statuses.clear()

        win.list.item(0).setSelected(True)
        assert IJ.statuses == []

        win.list.item(1).setSelected(True)
        assert IJ.statuses[-1] == "2/3 ROIs selected"

        win.list.item(2).setSelected(True)
        assert IJ.statuses[-1] == "3/3 ROIs selected"
    finally:
        win.close()
        win.deleteLater()
        qapp.processEvents()


def test_roi_manager_survives_delete_later_after_apply_theme(qapp):
    _mgr, win = _make_roi_manager_window()
    theme.apply_theme("dark", qapp)
    win.close()
    win.deleteLater()
    qapp.processEvents()
    gc.collect()
    theme.apply_theme("light", qapp)
