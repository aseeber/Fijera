"""Offscreen regression tests for Wave 2 Track 3 (`desktop-tools-w2`).

Covers:
1. Interactive `Canvas` tools: `POLYLINE`, `FREELINE`, `ANGLE`, `TEXT`, `DROPPER`,
   `POINT` (`MULTI_POINT_MODE`, `Shift+click`, `Alt+click`), rounded-rect & arrow
   sub-modes, and active tool-id fidelity across slot 4 (`LINE`/`POLYLINE`/`FREELINE`).
2. `Toolbar` right-click / Alt+click sub-mode popup menus, double-click options
   dispatch, and `MORE_TOOLS_INDEX` (`>>`) popup menu.
3. `ColorPicker` `ColorCanvas` mouse press/drag/hover/leave interaction, FG/BG
   mode toggle, Alt+click BG, flipper, reset, swatch repaint, and hex readout.
4. Interactive Macro `Recorder` coverage across `ThresholdAdjusterWindow`,
   `ContrastAdjusterWindow`, `ChannelsWindow`, `Canvas` ROI creation, and `RoiManager`.
5. Non-intrusive Layer-B exports (`Export Fijera Python`, `Export Pipeline YAML`) in
   `RecorderWindow` without altering IJ1 `Record:` combobox entries or primary buttons.

Pure offline and modal-free: never calls `.show()` or `.exec()`, safe under
`QT_QPA_PLATFORM=offscreen` with `-W error`.
"""
from __future__ import annotations

import ast

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from pyfiji.ext import pipeline, scripting
from pyfiji.ij1 import (
    channels as ij1_channels,
    color_picker as ij1_color_picker,
    composite_image,
    contrast_adjuster as ij1_contrast_adjuster,
    editor as ij1_editor,
    executer,
    generic_dialog,
    image_plus,
    macro,
    open_dialog,
    prefs,
    recorder,
    rect_tool_options,
    roi,
    roi_decoder,
    roi_manager,
    save_dialog,
    text_roi,
    threshold_adjuster as ij1_threshold_adjuster,
    toolbar as ij1_toolbar,
    wand_tool_options,
    yes_no_cancel_dialog,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.channels import ChannelsWindow
from pyfiji.ui.color_picker import (
    BACKGROUND1_RECT,
    FLIPPER_RECT,
    FOREGROUND1_RECT,
    RESET_RECT,
    ColorPickerWindow,
)
from pyfiji.ui.contrast_adjuster import ContrastAdjusterWindow
from pyfiji.ui.editor import Editor
from pyfiji.ui.image_window import ImageWindow
from pyfiji.ui.main_window import MainWindow
from pyfiji.ui.recorder import (
    EXPORT_FIJERA_PYTHON,
    EXPORT_PIPELINE_YAML,
    RecorderWindow,
)
from pyfiji.ui.threshold_adjuster import ThresholdAdjusterWindow
from pyfiji.ui.toolbar import Toolbar


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance()
    return inst if inst is not None else QApplication([])


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Reset all IJ1 singletons, toolbar slots, recorder, and windows around each test."""
    saved_editor_listener = ij1_editor.show_listener
    saved_recorder_listener = recorder.show_listener
    saved_channels_listener = ij1_channels.show_listener
    saved_rm_listener = roi_manager.show_listener

    WindowManager.reset()
    ij1_toolbar.reset_slots()
    ij1_toolbar.set_foreground_color((255, 255, 255))
    ij1_toolbar.set_background_color((0, 0, 0))
    ij1_toolbar.set_multi_point_mode(False)
    rect_tool_options._default_stroke_width = 0.0
    rect_tool_options._arc_size = None
    wand_tool_options.reset_statics() if hasattr(wand_tool_options, "reset_statics") else None
    recorder.reset_statics()
    ij1_editor.reset()
    ij1_channels.closed()
    ij1_channels.close_position(None)
    ij1_color_picker.closed()
    ij1_contrast_adjuster.closed()
    ij1_threshold_adjuster.closed()
    roi_manager.reset_statics()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.last_error_message = None
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        if recorder.instance is not None:
            recorder.instance.close()
        ij1_editor.show_listener = saved_editor_listener
        recorder.show_listener = saved_recorder_listener
        ij1_channels.show_listener = saved_channels_listener
        roi_manager.show_listener = saved_rm_listener
        WindowManager.reset()
        ij1_toolbar.reset_slots()
        ij1_toolbar.set_foreground_color((255, 255, 255))
        ij1_toolbar.set_background_color((0, 0, 0))
        ij1_toolbar.set_multi_point_mode(False)
        recorder.reset_statics()
        ij1_editor.reset()
        ij1_channels.closed()
        ij1_color_picker.closed()
        ij1_contrast_adjuster.closed()
        ij1_threshold_adjuster.closed()
        roi_manager.reset_statics()
        macro.reset()
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.last_error_message = None


def _mouse(event_type, x, y, button=Qt.LeftButton, buttons=None, modifiers=Qt.NoModifier):
    if buttons is None:
        buttons = button if event_type != QEvent.MouseButtonRelease else Qt.NoButton
    pt = QPointF(float(x), float(y))
    return QMouseEvent(event_type, pt, pt, button, buttons, modifiers)


def _press(widget, x, y, button=Qt.LeftButton, modifiers=Qt.NoModifier):
    widget.mousePressEvent(_mouse(QEvent.MouseButtonPress, x, y, button, button, modifiers))


def _move(widget, x, y, buttons=Qt.LeftButton, modifiers=Qt.NoModifier):
    widget.mouseMoveEvent(_mouse(QEvent.MouseMove, x, y, Qt.NoButton, buttons, modifiers))


def _release(widget, x, y, button=Qt.LeftButton, modifiers=Qt.NoModifier):
    widget.mouseReleaseEvent(_mouse(QEvent.MouseButtonRelease, x, y, button, Qt.NoButton, modifiers))


def _dblclick(widget, x, y, button=Qt.LeftButton, modifiers=Qt.NoModifier):
    widget.mouseDoubleClickEvent(_mouse(QEvent.MouseButtonDblClick, x, y, button, button, modifiers))


def _make_canvas(app, data=None, *, image_type=None, title="test.tif"):
    """Build a hidden `ImageWindow` + `Canvas` backed by `MainWindow` without showing any window."""
    if data is None:
        data = np.arange(64 * 64, dtype=np.uint8).reshape(64, 64)
    if image_type is not None:
        imp = ImagePlus.from_array(title, data, image_type=image_type)
    else:
        imp = ImagePlus.from_array(title, data)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    mw = MainWindow()
    win = ImageWindow(mw, imp)
    imp.win = win
    return mw, imp, win.canvas


def _slot_x(slot_index: int) -> float:
    return float(ij1_toolbar.button_x(slot_index) + ij1_toolbar.BUTTON_WIDTH // 2)


# ===========================================================================
# 1. Interactive Canvas toolbar tools
# ===========================================================================

def test_canvas_active_tool_id_does_not_clobber_polyline_or_freeline(app):
    """Slot 4 hosts LINE (4), POLYLINE (5), and FREELINE (6); active ID must stay exact."""
    mw, _imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.set_tool(ij1_toolbar.POLYLINE)
        assert mw.toolbar.current == ij1_toolbar.LINE
        assert mw.toolbar.current_tool_id == ij1_toolbar.POLYLINE
        assert canvas._active_tool_id() == ij1_toolbar.POLYLINE

        ij1_toolbar.set_tool(ij1_toolbar.FREELINE)
        assert mw.toolbar.current == ij1_toolbar.LINE
        assert mw.toolbar.current_tool_id == ij1_toolbar.FREELINE
        assert canvas._active_tool_id() == ij1_toolbar.FREELINE

        ij1_toolbar.set_tool(ij1_toolbar.LINE)
        assert canvas._active_tool_id() == ij1_toolbar.LINE
    finally:
        mw.close()


def test_canvas_polyline_double_click_right_click_near_start_and_short_cancel(app):
    """POLYLINE supports multi-click vertices and finalizes via dblclick / right-click / near-start."""
    mw, imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.set_tool(ij1_toolbar.POLYLINE)

        # (a) Double-click finalization (drops duplicated trailing click)
        _press(canvas, 5, 5)
        _press(canvas, 25, 10)
        _press(canvas, 40, 30)
        assert imp.roi is not None and imp.roi.state == roi.CONSTRUCTING
        assert imp.roi.type == roi.POLYLINE
        _press(canvas, 40, 30)
        _dblclick(canvas, 40, 30)
        assert imp.roi is not None
        assert imp.roi.type == roi.POLYLINE
        assert imp.roi.state == roi.NORMAL
        assert (imp.roi.xs, imp.roi.ys) == ((5, 25, 40), (5, 10, 30))

        # (b) Right-click finalization
        imp.delete_roi()
        _press(canvas, 10, 10)
        _press(canvas, 30, 20)
        _press(canvas, 30, 20, button=Qt.RightButton)
        assert imp.roi is not None and imp.roi.type == roi.POLYLINE
        assert imp.roi.state == roi.NORMAL
        assert len(imp.roi.xs) == 2

        # (c) Near-start finalization (within 6 screen px once >= 2 vertices exist)
        imp.delete_roi()
        _press(canvas, 12, 12)
        _press(canvas, 35, 15)
        _press(canvas, 14, 13)
        assert imp.roi is not None and imp.roi.type == roi.POLYLINE
        assert imp.roi.state == roi.NORMAL
        assert len(imp.roi.xs) == 2

        # (d) Finalizing with < 2 vertices cancels/deletes ROI
        imp.delete_roi()
        _press(canvas, 20, 20)
        _press(canvas, 20, 20, button=Qt.RightButton)
        assert imp.roi is None
    finally:
        mw.close()


def test_canvas_freeline_drag_and_single_click_cancel(app):
    """FREELINE builds a freehand line on drag and deletes on single-point click."""
    mw, imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.set_tool(ij1_toolbar.FREELINE)
        _press(canvas, 4, 8)
        _move(canvas, 10, 12, buttons=Qt.LeftButton)
        _move(canvas, 20, 18, buttons=Qt.LeftButton)
        _move(canvas, 30, 25, buttons=Qt.LeftButton)
        _release(canvas, 30, 25)
        assert imp.roi is not None
        assert imp.roi.type == roi.FREELINE
        assert imp.roi.state == roi.NORMAL
        assert len(imp.roi.xs) >= 3

        # Click without moving leaves < 2 points -> deletes ROI
        imp.delete_roi()
        _press(canvas, 15, 15)
        _release(canvas, 15, 15)
        assert imp.roi is None
    finally:
        mw.close()


def test_canvas_angle_tool_three_clicks_and_early_right_click_cancel(app):
    """ANGLE creates a 3-point angle ROI on the 3rd click and cancels on early right-click."""
    mw, imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.set_tool(ij1_toolbar.ANGLE)
        _press(canvas, 20, 10)
        assert imp.roi.state == roi.CONSTRUCTING and len(imp.roi.xs) == 1
        _press(canvas, 20, 30)
        assert imp.roi.state == roi.CONSTRUCTING and len(imp.roi.xs) == 2
        _press(canvas, 40, 30)
        assert imp.roi is not None
        assert imp.roi.type == roi.ANGLE
        assert imp.roi.state == roi.NORMAL
        assert (imp.roi.xs, imp.roi.ys) == ((20, 20, 40), (10, 30, 30))
        x0, x1, x2 = imp.roi.xs
        y0, y1, y2 = imp.roi.ys
        dot = (x0 - x1) * (x2 - x1) + (y0 - y1) * (y2 - y1)
        assert dot == 0

        # Right-click after only 2 points deletes incomplete angle
        imp.delete_roi()
        _press(canvas, 5, 5)
        _press(canvas, 15, 15)
        _press(canvas, 15, 15, button=Qt.RightButton)
        assert imp.roi is None
    finally:
        mw.close()


def test_canvas_text_tool_places_text_roi_and_handles_unmeasured_font(app, monkeypatch):
    """TEXT tool places a `SUBTYPE_TEXT` ROI on click and falls back cleanly on unmeasured fonts."""
    mw, imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.set_tool(ij1_toolbar.TEXT)
        ij1_toolbar.set_foreground_color((10, 200, 30))
        _press(canvas, 14, 22)
        assert imp.roi is not None
        assert imp.roi.type == roi.RECTANGLE
        assert imp.roi.subtype == roi_decoder.SUBTYPE_TEXT
        assert (imp.roi.x, imp.roi.y) == (14, 22)
        assert imp.roi.stroke_color == (10, 200, 30)
        assert imp.roi.text == "Enter text..."

        # Fallback path when `text_roi.create` raises `NotTranscribed`
        def _boom(*_a, **_kw):
            raise text_roi.NotTranscribed("unmeasured font")

        monkeypatch.setattr(text_roi, "create", _boom)
        _press(canvas, 8, 9)
        assert imp.roi is not None
        assert imp.roi.subtype == roi_decoder.SUBTYPE_TEXT
        assert (imp.roi.x, imp.roi.y) == (8, 9)
        assert imp.roi.width > 0 and imp.roi.height > 0
    finally:
        mw.close()


def test_canvas_dropper_samples_fg_bg_across_types_and_updates_status(app):
    """DROPPER samples RGB, 8-bit, 16-bit, and 32-bit images into FG (left) / BG (Alt)."""
    rgb_arr = np.zeros((32, 32), dtype=np.uint32)
    rgb_arr[10, 12] = (0xFF << 24) | (12 << 16) | (34 << 8) | 56
    rgb_arr[20, 15] = (0xFF << 24) | (200 << 16) | (100 << 8) | 50
    mw, _imp, canvas = _make_canvas(app, rgb_arr, image_type=image_plus.COLOR_RGB)
    rw = RecorderWindow()
    try:
        ij1_toolbar.set_tool(ij1_toolbar.DROPPER)
        _press(canvas, 12, 10)
        assert ij1_toolbar.get_foreground_color() == (12, 34, 56)
        assert "(12, 34, 56)" in IJ.statuses[-1]
        assert mw.status.text() == "(12, 34, 56)"

        _press(canvas, 15, 20, modifiers=Qt.AltModifier)
        assert ij1_toolbar.get_background_color() == (200, 100, 50)
        assert "(200, 100, 50)" in IJ.statuses[-1]
        assert "setForegroundColor(12, 34, 56);" in recorder.get_text()
        assert "setBackgroundColor(200, 100, 50);" in recorder.get_text()
    finally:
        rw.close()
        mw.close()

    # 8-bit, 16-bit, 32-bit intensity sampling
    arr16 = np.zeros((16, 16), dtype=np.uint16)
    arr16[4, 4] = 500
    arr16[8, 8] = 1000
    mw16, imp16, c16 = _make_canvas(app, arr16, title="u16.tif")
    try:
        imp16.set_display_range(0.0, 1000.0)
        ij1_toolbar.set_tool(ij1_toolbar.DROPPER)
        _press(c16, 4, 4)
        assert ij1_toolbar.get_foreground_color() == (127, 127, 127)
    finally:
        mw16.close()

    arr32 = np.zeros((16, 16), dtype=np.float32)
    arr32[3, 5] = 0.5
    arr32[9, 9] = 1.0
    mw32, imp32, c32 = _make_canvas(app, arr32, title="f32.tif")
    try:
        imp32.set_display_range(0.0, 1.0)
        ij1_toolbar.set_tool(ij1_toolbar.DROPPER)
        _press(c32, 5, 3, modifiers=Qt.AltModifier)
        assert ij1_toolbar.get_background_color() == (127, 127, 127)
    finally:
        mw32.close()


def test_canvas_point_tool_single_multi_shift_append_and_alt_remove(app):
    """POINT honors MULTI_POINT_MODE, Shift+click append, and Alt+click deletion."""
    mw, imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.set_tool(ij1_toolbar.POINT)

        # Single-point mode replaces existing point
        ij1_toolbar.set_multi_point_mode(False)
        _press(canvas, 10, 12)
        assert (imp.roi.xs, imp.roi.ys) == ((10,), (12,))
        _press(canvas, 30, 32)
        assert (imp.roi.xs, imp.roi.ys) == ((30,), (32,))

        # Shift+click appends in single-point mode
        _press(canvas, 45, 20, modifiers=Qt.ShiftModifier)
        assert (imp.roi.xs, imp.roi.ys) == ((30, 45), (32, 20))

        # MULTI_POINT_MODE appends without Shift
        ij1_toolbar.set_multi_point_mode(True)
        _press(canvas, 15, 40)
        assert (imp.roi.xs, imp.roi.ys) == ((30, 45, 15), (32, 20, 40))

        # Alt+click near (45, 20) removes that point only
        _press(canvas, 46, 21, modifiers=Qt.AltModifier)
        assert (imp.roi.xs, imp.roi.ys) == ((30, 15), (32, 40))

        # Removing remaining points deletes the ROI
        _press(canvas, 30, 32, modifiers=Qt.AltModifier)
        assert (imp.roi.xs, imp.roi.ys) == ((15,), (40,))
        _press(canvas, 15, 40, modifiers=Qt.AltModifier)
        assert imp.roi is None
    finally:
        mw.close()


def test_canvas_rounded_rect_and_arrow_submodes(app):
    """Rounded Rect creates `corner_diameter > 0`; Arrow sub-mode creates `SUBTYPE_ARROW`."""
    mw, imp, canvas = _make_canvas(app)
    try:
        ij1_toolbar.apply_submode_choice(0, "Rounded Rectangle")
        rect_tool_options._arc_size = 12
        _press(canvas, 5, 6)
        _move(canvas, 30, 26)
        _release(canvas, 30, 26)
        assert imp.roi is not None and imp.roi.type == roi.RECTANGLE
        assert imp.roi.corner_diameter == 12

        imp.delete_roi()
        ij1_toolbar.apply_submode_choice(4, "Arrow tool")
        _press(canvas, 4, 4)
        _move(canvas, 28, 20)
        _release(canvas, 28, 20)
        assert imp.roi is not None and imp.roi.type == roi.LINE
        assert imp.roi.subtype == roi_decoder.SUBTYPE_ARROW
    finally:
        mw.close()


# ===========================================================================
# 2. Toolbar sub-mode menus, double-click options, and `>>` More Tools menu
# ===========================================================================

def test_toolbar_right_click_and_alt_click_submode_menus(app):
    """Right-click and Alt+click on multi-mode slots populate menus and switch sub-modes."""
    mw = MainWindow()
    tb: Toolbar = mw.toolbar
    try:
        # Line slot right-click -> Segmented Line (POLYLINE), Freehand Line (FREELINE), Arrow
        _press(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.LINE)), 12, button=Qt.RightButton)
        assert tb.active_popup is not None
        labels = [a.text() for a in tb.active_popup.actions()]
        assert labels == list(ij1_toolbar.LINE_POPUP_ITEMS)

        tb.active_popup.actions()[1].trigger()  # Segmented Line
        assert ij1_toolbar.get_tool_id() == ij1_toolbar.POLYLINE
        assert ij1_toolbar.tool_id(ij1_toolbar.LINE) == ij1_toolbar.POLYLINE
        assert "*segmented*" in mw.status.text()

        tb.active_popup.actions()[2].trigger()  # Freehand Line
        assert ij1_toolbar.get_tool_id() == ij1_toolbar.FREELINE
        assert "*freehand*" in mw.status.text()

        tb.active_popup.actions()[3].trigger()  # Arrow tool
        assert ij1_toolbar.get_tool_id() == ij1_toolbar.LINE
        assert ij1_toolbar.arrow_mode is True
        assert "*arrows*" in mw.status.text()

        # Oval slot Alt+click -> Elliptical / Brush
        _press(
            tb,
            _slot_x(ij1_toolbar.tool_index(ij1_toolbar.OVAL)),
            12,
            button=Qt.LeftButton,
            modifiers=Qt.AltModifier,
        )
        assert tb.active_popup is not None
        assert [a.text() for a in tb.active_popup.actions()] == list(ij1_toolbar.OVAL_POPUP_ITEMS)
        tb.active_popup.actions()[2].trigger()  # Selection Brush Tool
        assert ij1_toolbar.oval_type == ij1_toolbar.BRUSH_ROI
        assert ij1_toolbar.get_tool_name() == "brush"

        # Rect slot -> Rounded / Rotated
        _press(
            tb,
            _slot_x(ij1_toolbar.tool_index(ij1_toolbar.RECTANGLE)),
            12,
            button=Qt.RightButton,
        )
        assert [a.text() for a in tb.active_popup.actions()] == list(ij1_toolbar.RECT_POPUP_ITEMS)
        tb.active_popup.actions()[1].trigger()
        assert ij1_toolbar.rect_type == ij1_toolbar.ROUNDED_RECT_ROI
        tb.active_popup.actions()[2].trigger()
        assert ij1_toolbar.rect_type == ij1_toolbar.ROTATED_RECT_ROI

        # Point slot -> Multi-point Tool toggles MULTI_POINT_MODE + prefs bit
        _press(
            tb,
            _slot_x(ij1_toolbar.tool_index(ij1_toolbar.POINT)),
            12,
            button=Qt.RightButton,
        )
        assert [a.text() for a in tb.active_popup.actions()] == list(ij1_toolbar.POINT_POPUP_ITEMS)
        tb.active_popup.actions()[1].trigger()
        assert ij1_toolbar.get_multi_point_mode() is True
        assert prefs.bit(prefs.MULTI_POINT_MODE_BIT) is True
        tb.active_popup.actions()[0].trigger()
        assert ij1_toolbar.get_multi_point_mode() is False
        assert prefs.bit(prefs.MULTI_POINT_MODE_BIT) is False
    finally:
        mw.close()


def test_toolbar_double_click_dispatches_options_commands_and_unzoom(app, monkeypatch):
    """Double-clicking tool slots dispatches their IJ1 options commands and magnifier unzoom."""
    dispatched: list[str] = []
    monkeypatch.setattr(executer, "do_command", lambda cmd, imp=None: dispatched.append(cmd))

    mw, imp, canvas = _make_canvas(app)
    tb = mw.toolbar
    try:
        # Straight line -> Line Width...
        ij1_toolbar.set_tool(ij1_toolbar.LINE)
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.LINE)), 12)
        assert dispatched[-1] == "Line Width..."

        # Arrow sub-mode -> Arrow Tool...
        ij1_toolbar.apply_submode_choice(4, "Arrow tool")
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.LINE)), 12)
        assert dispatched[-1] == "Arrow Tool..."

        # Rounded Rect -> Rounded Rect Tool...
        ij1_toolbar.apply_submode_choice(0, "Rounded Rectangle")
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.RECTANGLE)), 12)
        assert dispatched[-1] == "Rounded Rect Tool..."

        # Point, Wand, Text, Dropper
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.POINT)), 12)
        assert dispatched[-1] == "Point Tool..."
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.WAND)), 12)
        assert dispatched[-1] == "Wand Tool..."
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.TEXT)), 12)
        assert dispatched[-1] == "Fonts..."

        ij1_toolbar.set_tool(ij1_toolbar.OVAL)
        ij1_toolbar.set_tool(ij1_toolbar.DROPPER)
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.DROPPER)), 12)
        assert dispatched[-1] == "Color Picker..."
        assert ij1_toolbar.get_tool_id() == ij1_toolbar.OVAL

        # Magnifier double-click calls unzoom on active canvas
        canvas.zoom(True, 32, 32)
        assert imp.get_canvas().get_magnification() > 1.0
        _dblclick(tb, _slot_x(ij1_toolbar.tool_index(ij1_toolbar.MAGNIFIER)), 12)
        assert imp.get_canvas().get_magnification() == 1.0
    finally:
        mw.close()


def test_toolbar_more_tools_popup_menu(app):
    """Clicking `>>` (`MORE_TOOLS_INDEX`) builds and executes the More Tools menu."""
    mw = MainWindow()
    tb = mw.toolbar
    try:
        more_slot = ij1_toolbar.MORE_TOOLS_INDEX + ij1_toolbar.n_extra_tools
        _press(tb, _slot_x(more_slot), 12, button=Qt.LeftButton)
        assert tb.active_popup is not None
        texts = [a.text() for a in tb.active_popup.actions() if not a.isSeparator()]
        assert "Arrow" in texts
        assert "Remove Custom Tools" in texts
        assert "Restore Startup Tools" in texts

        # Trigger Arrow installation from More Tools menu
        arrow_act = next(a for a in tb.active_popup.actions() if a.text() == "Arrow")
        arrow_act.trigger()
        assert any(n and "Arrow" in n for n in ij1_toolbar.names[ij1_toolbar.CUSTOM1:])

        # Trigger Remove Custom Tools
        rm_act = next(a for a in tb.active_popup.actions() if a.text() == "Remove Custom Tools")
        rm_act.trigger()
        assert all(n is None for n in ij1_toolbar.names[ij1_toolbar.CUSTOM1:ij1_toolbar.get_num_tools() - 1])

        # Trigger Restore Startup Tools
        restore_act = next(a for a in tb.active_popup.actions() if a.text() == "Restore Startup Tools")
        restore_act.trigger()
        assert ij1_toolbar.names[ij1_toolbar.CUSTOM1] is not None
    finally:
        mw.close()


# ===========================================================================
# 3. ColorPicker ColorCanvas mouse interaction
# ===========================================================================

def test_color_picker_canvas_click_drag_bg_flip_reset_and_record(app):
    """Clicking/dragging `ColorCanvas` picks FG/BG colors, updates swatches/hex, and records."""
    rw = RecorderWindow()
    cp = ColorPickerWindow()
    try:
        cc = cp.canvas
        # Pick a chromatic pixel from the hue ramp (not over any control)
        px, py = 20, 40
        expected_fg = cc._pixel_rgb(px, py)
        _press(cc, px, py)
        assert ij1_toolbar.get_foreground_color() == expected_fg
        assert cp.field.text() == ij1_color_picker.color_to_string(expected_fg)
        assert (
            f"setForegroundColor({expected_fg[0]}, {expected_fg[1]}, {expected_fg[2]});"
            in recorder.get_text()
        )
        # Verify FG swatch pixel in buffer reflects the chosen color
        sw_x = 15
        sw_y = ij1_color_picker.YBASE + 275
        packed = int(cc._buffer[sw_y, sw_x])
        assert ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF) == expected_fg

        # Live drag updates FG color without waiting for release
        drag_x, drag_y = 65, 110
        expected_drag = cc._pixel_rgb(drag_x, drag_y)
        _move(cc, drag_x, drag_y, buttons=Qt.LeftButton)
        assert ij1_toolbar.get_foreground_color() == expected_drag
        assert cp.field.text() == ij1_color_picker.color_to_string(expected_drag)

        # Switch to background selection mode by clicking BG swatch
        bg_btn_x = BACKGROUND1_RECT[0] + 5
        bg_btn_y = BACKGROUND1_RECT[1] + 5
        _press(cc, bg_btn_x, bg_btn_y)
        assert cc.background is True

        bg_px, bg_py = 80, 150
        expected_bg = cc._pixel_rgb(bg_px, bg_py)
        _press(cc, bg_px, bg_py)
        assert ij1_toolbar.get_background_color() == expected_bg
        assert cp.field.text() == ij1_color_picker.color_to_string(expected_bg)
        assert (
            f"setBackgroundColor({expected_bg[0]}, {expected_bg[1]}, {expected_bg[2]});"
            in recorder.get_text()
        )

        # Switch back to foreground mode
        _press(cc, FOREGROUND1_RECT[0] + 5, FOREGROUND1_RECT[1] + 5)
        assert cc.background is False

        # Alt+click sets background while remaining in foreground mode
        alt_px, alt_py = 40, 200
        expected_alt = cc._pixel_rgb(alt_px, alt_py)
        _press(cc, alt_px, alt_py, modifiers=Qt.AltModifier)
        assert cc.background is False
        assert ij1_toolbar.get_background_color() == expected_alt

        # Flipper swaps FG and BG
        fg_before = ij1_toolbar.get_foreground_color()
        bg_before = ij1_toolbar.get_background_color()
        _press(cc, FLIPPER_RECT[0] + 5, FLIPPER_RECT[1] + 5)
        assert ij1_toolbar.get_foreground_color() == bg_before
        assert ij1_toolbar.get_background_color() == fg_before

        # Reset restores white FG / black BG
        _press(cc, RESET_RECT[0] + 5, RESET_RECT[1] + 5)
        assert ij1_toolbar.get_foreground_color() == (255, 255, 255)
        assert ij1_toolbar.get_background_color() == (0, 0, 0)

        # Hover status and leaveEvent
        _move(cc, FLIPPER_RECT[0] + 5, FLIPPER_RECT[1] + 5, buttons=Qt.NoButton)
        assert "flip" in IJ.statuses[-1].lower()
        cc.leaveEvent(QEvent(QEvent.Leave))
        assert IJ.statuses[-1] == ""
    finally:
        cp.close()
        rw.close()


# ===========================================================================
# 4. Interactive Macro Recorder coverage
# ===========================================================================

def test_recorder_threshold_adjuster_actions(app, monkeypatch):
    """`ThresholdAdjusterWindow` records Auto, Reset, Set, Apply/Convert to Mask, and Mode."""
    arr = np.tile(np.linspace(0, 255, 32, dtype=np.uint8), (32, 1))
    imp = ImagePlus.from_array("thr.tif", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    monkeypatch.setattr(IJ, "wait", staticmethod(lambda _ms: None))
    rw = RecorderWindow()
    ta = ThresholdAdjusterWindow()
    try:
        # Initial setup auto-thresholded
        assert 'setAutoThreshold("Default dark no-reset");' in recorder.get_text()

        # Mode switch -> call("ij.plugin.frame.ThresholdAdjuster.setMode", "B&W");
        ta.worker_idle.clear()
        ta.mode_choice.setCurrentIndex(ij1_threshold_adjuster.BLACK_AND_WHITE)
        assert ta.worker_idle.wait(2.0)
        app.processEvents()
        assert 'call("ij.plugin.frame.ThresholdAdjuster.setMode", "B&W");' in recorder.get_text()

        # Reset -> resetThreshold;
        ta._reset(imp)
        assert "resetThreshold;" in recorder.get_text()

        # Auto -> setAutoThreshold(...)
        rw.text_area.clear()
        ta._auto_threshold(imp)
        assert 'setAutoThreshold("Default dark no-reset");' in recorder.get_text()

        # Set via text fields -> setThreshold(20, 200, "raw");
        rw.text_area.clear()
        ta.min_label.setText("20")
        ta.max_label.setText("200")
        ta.set_button_pressed = False
        ta._do_set(imp)
        assert 'setThreshold(20, 200, "raw");' in recorder.get_text()

        # Apply -> Convert to Mask
        rw.text_area.clear()
        ta._apply(imp)
        assert 'run("Convert to Mask");' in recorder.get_text()
    finally:
        ta.close()
        rw.close()


def test_recorder_contrast_adjuster_actions(app, monkeypatch):
    """`ContrastAdjusterWindow` records Auto, Reset, Set, and Apply."""
    arr = np.tile(np.linspace(20, 220, 32, dtype=np.uint8), (32, 1))
    imp = ImagePlus.from_array("bc.tif", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    rw = RecorderWindow()
    ca = ContrastAdjusterWindow("")
    try:
        # Auto -> run("Enhance Contrast", "saturated=0.35");
        rw.text_area.clear()
        ca._auto_adjust(imp)
        assert 'run("Enhance Contrast", "saturated=0.35");' in recorder.get_text()

        # Reset via _do_update RESET arm -> resetMinAndMax;
        rw.text_area.clear()
        ca.do_reset = True
        ca._do_update()
        assert "resetMinAndMax;" in recorder.get_text()

        # Set via mocked GenericDialog -> setMinAndMax(15, 210);
        rw.text_area.clear()

        class _FakeGD:
            def __init__(self, _title):
                self.was_canceled = False
                self._nums = iter([15.0, 210.0])
                self._bools = iter([False, False])

            def add_numeric_field(self, *_a, **_kw):
                pass

            def add_choice(self, *_a, **_kw):
                pass

            def add_checkbox(self, *_a, **_kw):
                pass

            def show_dialog(self):
                pass

            def get_next_number(self):
                return next(self._nums)

            def get_next_choice_index(self):
                return 0

            def get_next_boolean(self):
                return next(self._bools)

        monkeypatch.setattr(generic_dialog, "GenericDialog", _FakeGD)
        ca._set_display_range(imp)
        assert "setMinAndMax(15, 210);" in recorder.get_text()

        # Apply -> run("Apply LUT");
        rw.text_area.clear()
        monkeypatch.setattr(IJ, "show_message_with_cancel", staticmethod(lambda _t, _m: True))
        ca._apply(imp)
        assert 'run("Apply LUT");' in recorder.get_text()
    finally:
        ca.close()
        rw.close()


def test_recorder_channels_window_mode_and_active_toggles(app):
    """`ChannelsWindow` records mode switches and active channel toggles."""
    data = np.zeros((3, 16, 16), dtype=np.uint8)
    imp = ImagePlus.from_array("comp.tif", data)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    rw = RecorderWindow()
    cw = ChannelsWindow()
    try:
        # Toggle channel 1 off in COMPOSITE mode -> Stack.setActiveChannels("011");
        rw.text_area.clear()
        cw._checkbox_toggled(0, False)
        assert 'Stack.setActiveChannels("011");' in recorder.get_text()

        # Mode switch to Max -> Property.set + Stack.setDisplayMode("composite")
        rw.text_area.clear()
        cw._choice_selected(ij1_channels.MAX)
        txt = recorder.get_text()
        assert 'Property.set("CompositeProjection", "Max");' in txt
        assert 'Stack.setDisplayMode("composite");' in txt

        # Mode switch to Color -> Stack.setDisplayMode("color");
        rw.text_area.clear()
        cw._choice_selected(ij1_channels.COLOR)
        assert 'Stack.setDisplayMode("color");' in recorder.get_text()

        # Checkbox click in COLOR mode -> Stack.setChannel(2);
        rw.text_area.clear()
        cw._checkbox_toggled(1, True)
        assert "Stack.setChannel(2);" in recorder.get_text()
    finally:
        cw.close()
        rw.close()


def test_recorder_canvas_roi_creation(app):
    """Canvas interactive ROI creation records makeRectangle, makeOval, makeLine, makePolygon, makePoint."""
    mw, imp, canvas = _make_canvas(app)
    rw = RecorderWindow()
    try:
        # Rectangle
        ij1_toolbar.set_tool(ij1_toolbar.RECTANGLE)
        _press(canvas, 4, 5)
        _move(canvas, 24, 25)
        _release(canvas, 24, 25)
        assert "makeRectangle(4, 5, 20, 20);" in recorder.get_text()

        # Oval
        rw.text_area.clear()
        imp.delete_roi()
        ij1_toolbar.set_tool(ij1_toolbar.OVAL)
        _press(canvas, 6, 8)
        _move(canvas, 26, 28)
        _release(canvas, 26, 28)
        assert "makeOval(6, 8, 20, 20);" in recorder.get_text()

        # Straight Line
        rw.text_area.clear()
        imp.delete_roi()
        ij1_toolbar.set_tool(ij1_toolbar.LINE)
        _press(canvas, 2, 3)
        _move(canvas, 22, 33)
        _release(canvas, 22, 33)
        assert "makeLine(2, 3, 22, 33);" in recorder.get_text()

        # Polygon
        rw.text_area.clear()
        imp.delete_roi()
        ij1_toolbar.set_tool(ij1_toolbar.POLYGON)
        _press(canvas, 5, 5)
        _press(canvas, 25, 5)
        _press(canvas, 15, 25)
        _press(canvas, 15, 25, button=Qt.RightButton)
        assert "makePolygon(5,5,25,5,15,25);" in recorder.get_text()

        # Angle
        rw.text_area.clear()
        imp.delete_roi()
        ij1_toolbar.set_tool(ij1_toolbar.ANGLE)
        _press(canvas, 10, 10)
        _press(canvas, 10, 30)
        _press(canvas, 30, 30)
        assert 'makeSelection("angle",newArray(10,10,30),newArray(10,30,30));' in recorder.get_text()

        # Point (single + multi)
        rw.text_area.clear()
        imp.delete_roi()
        ij1_toolbar.set_tool(ij1_toolbar.POINT)
        ij1_toolbar.set_multi_point_mode(False)
        _press(canvas, 12, 18)
        assert "makePoint(12, 18);" in recorder.get_text()
        _press(canvas, 22, 28, modifiers=Qt.ShiftModifier)
        assert "makePoint(12,18,22,28);" in recorder.get_text()
    finally:
        rw.close()
        mw.close()


def test_recorder_roi_manager_core_buttons(app, tmp_path, monkeypatch):
    """`RoiManager` records Add, Update, Delete, Measure, Deselect, Rename, Sort, Open, Save."""
    arr = np.full((32, 32), 100, dtype=np.uint8)
    imp = ImagePlus.from_array("rm.tif", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    rw = RecorderWindow()
    rm = roi_manager.RoiManager()
    try:
        # Programmatic `run_command("add")` without `action_performed` does NOT record
        imp.set_roi(roi.Roi(1, 1, 5, 5, type=roi.RECTANGLE), update_display=False)
        rm.run_command("add")
        assert recorder.get_text() == ""

        # Interactive Add [t]
        imp.set_roi(roi.Roi(8, 8, 10, 10, type=roi.RECTANGLE), update_display=False)
        rm.action_performed("Add [t]")
        assert 'roiManager("Add");' in recorder.get_text()

        # Interactive Update
        rw.text_area.clear()
        rm.set_selected_indexes([0])
        imp.set_roi(roi.Roi(2, 2, 12, 12, type=roi.RECTANGLE), update_display=False)
        rm.action_performed("Update")
        assert 'roiManager("Update");' in recorder.get_text()

        # Interactive Rename...
        rw.text_area.clear()
        monkeypatch.setattr(rm, "prompt_for_name", lambda _name: "z_roi")
        rm.set_selected_indexes([0])
        rm.action_performed("Rename...")
        assert 'roiManager("Rename", "z_roi");' in recorder.get_text()

        # Interactive Sort
        rw.text_area.clear()
        rm.action_performed("Sort")
        assert 'roiManager("Sort");' in recorder.get_text()

        # Interactive Measure
        rw.text_area.clear()
        rm.action_performed("Measure")
        assert 'roiManager("Measure");' in recorder.get_text()

        # Interactive Deselect
        rw.text_area.clear()
        rm.action_performed("Deselect")
        assert 'roiManager("Deselect");' in recorder.get_text()

        # Interactive Save... (zip for multiple ROIs) & Open...
        roi_zip = tmp_path / "RoiSet.zip"

        class _FakeSaveDialog:
            def __init__(self, *_a, **_kw):
                pass

            def get_directory(self):
                return str(tmp_path) + "/"

            def get_file_name(self):
                return "RoiSet.zip"

        class _FakeOpenDialog:
            def __init__(self, *_a, **_kw):
                pass

            def get_directory(self):
                return str(tmp_path) + "/"

            def get_file_name(self):
                return "RoiSet.zip"

        monkeypatch.setattr(save_dialog, "SaveDialog", _FakeSaveDialog)
        monkeypatch.setattr(open_dialog, "OpenDialog", _FakeOpenDialog)

        rw.text_area.clear()
        rm.action_performed("Save...")
        assert roi_zip.exists()
        assert 'roiManager("Save",' in recorder.get_text()
        assert "RoiSet.zip" in recorder.get_text()

        rw.text_area.clear()
        rm.action_performed("Open...")
        assert 'roiManager("Open",' in recorder.get_text()
        assert "RoiSet.zip" in recorder.get_text()

        # Interactive Delete (selected)
        rw.text_area.clear()
        rm.set_selected_indexes([0])
        rm.action_performed("Delete")
        assert 'roiManager("Delete");' in recorder.get_text()

        # Interactive Delete all (YesNoCancelDialog confirmed)
        class _FakeYNC:
            def __init__(self, *_a, **_kw):
                self.cancel_pressed = False
                self.yes_pressed = True

        monkeypatch.setattr(yes_no_cancel_dialog, "YesNoCancelDialog", _FakeYNC)
        rw.text_area.clear()
        rm.deselect()
        rm.action_performed("Delete")
        assert 'roiManager("Delete");' in recorder.get_text()
        assert rm.get_count() == 0

        # Show All / Show None checkboxes
        rw.text_area.clear()
        rm.item_state_changed("show all", True)
        rm.item_state_changed("show all", False)
        txt = recorder.get_text()
        assert 'roiManager("Show All");' in txt
        assert 'roiManager("Show None");' in txt
    finally:
        rw.close()


# ===========================================================================
# 5. RecorderWindow Layer-B exports (`fijera.api` Python & `--pipeline` YAML)
# ===========================================================================

def test_recorder_window_preserves_ij1_modes_and_exports_fijera_python_and_yaml(app, tmp_path, monkeypatch):
    """`RecorderWindow` keeps IJ1 `mode`/`buttons` intact and supports Python + YAML export."""
    opened_editors: list[Editor] = []

    def _open_editor(rows=24, columns=80, font_size=0, options=0):
        ed = Editor(rows, columns, font_size, options)
        opened_editors.append(ed)
        return ed

    ij1_editor.show_listener = _open_editor
    rw = RecorderWindow()
    try:
        # IJ1 combobox and primary buttons must remain unaltered
        modes = [rw.mode.itemText(i) for i in range(rw.mode.count())]
        assert modes == list(recorder.MODES)
        assert list(rw.buttons.keys()) == list(recorder.BUTTONS)
        assert EXPORT_FIJERA_PYTHON in rw.export_buttons
        assert EXPORT_PIPELINE_YAML in rw.export_buttons

        # Empty export triggers IJ.error cleanly
        assert rw.export_fijera_python() is None
        assert IJ.last_error_message == recorder.NOTHING_RECORDED
        IJ.last_error_message = None
        assert rw.export_pipeline_yaml() is None
        assert IJ.last_error_message == recorder.NOTHING_RECORDED

        sample_macro = (
            'open("input.tif");\n'
            'run("Gaussian Blur...", "sigma=2");\n'
            'setAutoThreshold("Otsu dark");\n'
            'run("Convert to Mask");\n'
            'saveAs("Tiff", "output.tif");\n'
        )
        rw.text_area.setPlainText(sample_macro)

        # Export Fijera Python
        rw.action_performed(EXPORT_FIJERA_PYTHON)
        assert rw.last_exported is not None
        py_name, py_code = rw.last_exported
        assert py_name == "Macro.py"
        assert "from fijera import api" in py_code
        ast.parse(py_code)
        assert rw.last_export_editor is not None
        assert rw.last_export_editor.get_title() == "Macro.py"
        assert rw.last_export_editor.get_text() == py_code

        # Export Pipeline YAML (fallback path when `macro_to_pipeline_yaml` is absent)
        monkeypatch.delattr(scripting, "macro_to_pipeline_yaml", raising=False)
        rw.action_performed(EXPORT_PIPELINE_YAML)
        assert rw.last_exported is not None
        yaml_name, yaml_text = rw.last_exported
        assert yaml_name == "Macro.yaml"
        yaml_path = tmp_path / "exported.yaml"
        yaml_path.write_text(yaml_text, encoding="utf-8")
        spec = pipeline.load_pipeline(yaml_path)
        assert pipeline.validate_pipeline(spec) == []
        ops = [s["op"] for s in spec["steps"]]
        assert ops == ["open", "ij.run", "ij.macro", "ij.run", "save"]

        # Export Pipeline YAML (delegates to Track 1's `scripting.macro_to_pipeline_yaml` when present)
        seen_macro: list[str] = []

        def _fake_macro_to_yaml(code: str) -> str:
            seen_macro.append(code)
            return "name: custom_track1\nsteps:\n  - id: s1\n    op: ij.run\n    params:\n      command: Crop\n"

        monkeypatch.setattr(scripting, "macro_to_pipeline_yaml", _fake_macro_to_yaml, raising=False)
        out_name, out_yaml = rw.export_pipeline_yaml()
        assert out_name == "Macro.yaml"
        assert seen_macro == [sample_macro]
        assert "custom_track1" in out_yaml
    finally:
        for ed in opened_editors:
            ed.close()
        rw.close()


def test_cross_track_recorder_window_live_macro_to_pipeline_yaml(app, tmp_path):
    """Tracks 1+3 live: `RecorderWindow.to_pipeline_yaml()` delegates unmocked to `ext/scripting`."""
    assert callable(getattr(scripting, "macro_to_pipeline_yaml", None))

    mw, _imp, canvas = _make_canvas(app)
    rw = RecorderWindow()
    try:
        # Record a real interactive canvas ROI + macro statements in the live RecorderWindow
        ij1_toolbar.set_tool(ij1_toolbar.RECTANGLE)
        _press(canvas, 4, 6)
        _move(canvas, 24, 26)
        _release(canvas, 24, 26)
        recorded_roi = recorder.get_text().strip()
        assert "makeRectangle(4, 6, 20, 20);" in recorded_roi

        full_macro = (
            'open("cells.tif");\n'
            f"{recorded_roi}\n"
            'run("Gaussian Blur...", "sigma=1.5");\n'
            'setAutoThreshold("Otsu dark");\n'
            'run("Convert to Mask");\n'
            'saveAs("Tiff", "mask.tif");\n'
        )
        rw.text_area.setPlainText(full_macro)

        yaml_text = rw.to_pipeline_yaml()
        assert yaml_text == scripting.macro_to_pipeline_yaml(full_macro)
        assert "version: 1\n" in yaml_text

        yaml_path = tmp_path / "live_recorded.yaml"
        yaml_path.write_text(yaml_text, encoding="utf-8")
        spec = pipeline.load_pipeline(yaml_path)
        assert spec["version"] == 1
        assert pipeline.validate_pipeline(spec) == []
        ops = [step["op"] for step in spec["steps"]]
        assert ops[0] == "open"
        assert "ij.run" in ops
        assert "ij.macro" in ops
        assert ops[-1] == "save"
    finally:
        rw.close()
        mw.close()


def test_offscreen_paint_smoke_for_submode_icons_new_rois_and_color_picker(app):
    """Offscreen `grab()` paints every toolbar sub-mode icon, new ROI type, and ColorCanvas."""
    mw, imp, canvas = _make_canvas(app)
    tb = mw.toolbar
    cp = ColorPickerWindow()
    try:
        for slot, label in (
            (0, "Rounded Rectangle"),
            (0, "Rotated Rectangle"),
            (1, "Elliptical selections"),
            (1, "Selection Brush Tool"),
            (4, "Segmented Line"),
            (4, "Freehand Line"),
            (4, "Arrow tool"),
            (6, "Point Tool"),
            (6, "Multi-point Tool"),
        ):
            ij1_toolbar.apply_submode_choice(slot, label)
            pm = tb.grab()
            assert not pm.isNull()

        for sel in (
            roi.polygon_roi_from_points((4, 20, 35), (4, 12, 30), roi.POLYLINE),
            roi.polygon_roi_from_points((2, 8, 16, 28), (5, 9, 14, 20), roi.FREELINE),
            roi.polygon_roi_from_points((10, 10, 30), (10, 30, 30), roi.ANGLE),
            roi.polygon_roi_from_points((8, 18, 28), (8, 18, 28), roi.POINT),
            roi.Roi(5, 5, 30, 14, type=roi.RECTANGLE, subtype=roi_decoder.SUBTYPE_TEXT, text="Hi"),
        ):
            imp.set_roi(sel, update_display=False)
            pm = canvas.grab()
            assert not pm.isNull()

        _press(cp.canvas, 25, 55)
        assert not cp.canvas.grab().isNull()
    finally:
        cp.close()
        mw.close()


def test_adr0023_ij1_modules_do_not_import_layer_b_or_qt():
    """ADR 0023: Layer-A `ij1/` modules never import `pyfiji.ext`, `pyfiji.api`, or `PySide6`."""
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
    for rel in ("toolbar.py", "recorder.py", "roi_manager.py"):
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(("pyfiji.ext", "pyfiji.api", "PySide6")), rel
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(("pyfiji.ext", "pyfiji.api", "PySide6")), rel
