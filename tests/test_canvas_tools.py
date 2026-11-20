"""Headless Qt event harness and tests for core canvas tools (B8-5).

Exercises toolbar selection, mouse/key event dispatch on unshown ``MainWindow`` /
``ImageWindow`` / ``Canvas`` widgets, ROI creation, navigation (Magnifier, Hand,
Space-bar pan), ``Analyzer.measure`` integration, and off-screen ``Canvas.render``.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt        # noqa: E402
from PySide6.QtGui import QImage, QKeyEvent, QMouseEvent      # noqa: E402

from pyfiji.ij1 import analyzer, executer, measurements       # noqa: E402
from pyfiji.ij1 import oval_mask, roi, text_window            # noqa: E402
from pyfiji.ij1 import toolbar as ij1_toolbar                 # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                   # noqa: E402
from pyfiji.ij1.window_manager import WindowManager           # noqa: E402
from pyfiji.ui.main_window import MainWindow                  # noqa: E402


# ---------------------------------------------------------------------------
# Reusable headless Qt event harness (never calls .show())
# ---------------------------------------------------------------------------

def select_tool(main_win: MainWindow, tool_id: int) -> None:
    """Click the toolbar slot corresponding to ``tool_id`` without showing."""
    tb = main_win.toolbar
    idx = ij1_toolbar.tool_index(tool_id)
    sx = float(ij1_toolbar.button_x(idx) + 5)
    sy = float(ij1_toolbar.BUTTON_HEIGHT // 2)
    local = QPointF(sx, sy)
    at = QPointF(tb.mapToGlobal(QPoint(int(sx), int(sy))))
    tb.mousePressEvent(QMouseEvent(
        QEvent.Type.MouseButtonPress, local, at,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    tb.mouseReleaseEvent(QMouseEvent(
        QEvent.Type.MouseButtonRelease, local, at,
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    ))


def click_canvas(
    canvas,
    sx: float,
    sy: float,
    button=Qt.LeftButton,
    modifiers=Qt.NoModifier,
) -> None:
    """Deliver a synthetic press + release to ``canvas`` at screen ``(sx, sy)``."""
    local = QPointF(sx, sy)
    at = QPointF(canvas.mapToGlobal(QPoint(int(sx), int(sy))))
    canvas.mousePressEvent(QMouseEvent(
        QEvent.Type.MouseButtonPress, local, at,
        button, button, modifiers,
    ))
    canvas.mouseReleaseEvent(QMouseEvent(
        QEvent.Type.MouseButtonRelease, local, at,
        button, Qt.NoButton, modifiers,
    ))


def drag_canvas(
    canvas,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    steps: int = 4,
    button=Qt.LeftButton,
    modifiers=Qt.NoModifier,
) -> None:
    """Deliver a synthetic press -> moves -> release drag on ``canvas``."""
    p0 = QPointF(x0, y0)
    g0 = QPointF(canvas.mapToGlobal(QPoint(int(x0), int(y0))))
    canvas.mousePressEvent(QMouseEvent(
        QEvent.Type.MouseButtonPress, p0, g0,
        button, button, modifiers,
    ))
    for i in range(1, max(1, steps) + 1):
        t = i / max(1, steps)
        mx = x0 + (x1 - x0) * t
        my = y0 + (y1 - y0) * t
        pm = QPointF(mx, my)
        gm = QPointF(canvas.mapToGlobal(QPoint(int(mx), int(my))))
        canvas.mouseMoveEvent(QMouseEvent(
            QEvent.Type.MouseMove, pm, gm,
            Qt.NoButton, button, modifiers,
        ))
    p1 = QPointF(x1, y1)
    g1 = QPointF(canvas.mapToGlobal(QPoint(int(x1), int(y1))))
    canvas.mouseReleaseEvent(QMouseEvent(
        QEvent.Type.MouseButtonRelease, p1, g1,
        button, Qt.NoButton, modifiers,
    ))


def key_press(win, key, text: str = "", modifiers=Qt.NoModifier) -> None:
    """Deliver a synthetic ``KeyPress`` event to ``win``."""
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key, modifiers, text))


def key_release(win, key, text: str = "", modifiers=Qt.NoModifier) -> None:
    """Deliver a synthetic ``KeyRelease`` event to ``win``."""
    win.keyReleaseEvent(QKeyEvent(QEvent.Type.KeyRelease, key, modifiers, text))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def workspace(app, monkeypatch):
    """Build an unshown ``MainWindow`` and clean up IJ1 global state after."""
    saved_meas = analyzer.get_measurements()
    monkeypatch.setattr(text_window, "show_listener", None)
    main_win = MainWindow()

    def _open(arr: np.ndarray, title: str = "test.tif"):
        imp = ImagePlus(title, arr)
        img_win = main_win.open_image(imp, show=False)
        return img_win, img_win.canvas, imp

    yield main_win, _open

    analyzer.set_measurements(saved_meas)
    analyzer.set_results_table(None)
    WindowManager.reset()
    ij1_toolbar.reset_slots()


# ---------------------------------------------------------------------------
# 1. Toolbar slot selection
# ---------------------------------------------------------------------------

def test_clicking_all_12_builtin_toolbar_slots_selects_matching_tool_id(workspace):
    main_win, _ = workspace
    tb = main_win.toolbar
    for index in range(12):
        sx = float(ij1_toolbar.button_x(index))
        sy = float(ij1_toolbar.BUTTON_HEIGHT // 2)
        local = QPointF(sx, sy)
        at = QPointF(tb.mapToGlobal(QPoint(int(sx), int(sy))))
        tb.mousePressEvent(QMouseEvent(
            QEvent.Type.MouseButtonPress, local, at,
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
        ))
        expected = ij1_toolbar.tool_id(index)
        assert ij1_toolbar.get_tool_id() == expected
        assert tb.current == index


# ---------------------------------------------------------------------------
# 2. Rectangle tool & Measure
# ---------------------------------------------------------------------------

def test_rectangle_drag_creates_roi_measures_and_deletes_zero_area(workspace):
    main_win, open_arr = workspace
    arr = np.arange(64 * 64, dtype=np.uint8).reshape(64, 64)
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.RECTANGLE)
    drag_canvas(canvas, 10, 12, 30, 27)

    assert imp.roi is not None
    assert imp.roi.type == roi.RECTANGLE
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (10, 12, 20, 15)
    assert canvas.roi == (10, 12, 20, 15)
    assert canvas.selection() is imp.roi

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    row = rt.size() - 1
    assert rt.get_value("Area", row) == pytest.approx(300.0)
    assert rt.get_value("Mean", row) == pytest.approx(float(arr[12:27, 10:30].mean()))

    # Reverse drag produces identical bounding box
    drag_canvas(canvas, 30, 27, 10, 12)
    assert imp.roi.bounds_rect() == (10, 12, 20, 15)

    # Zero-area drags delete the ROI on release
    drag_canvas(canvas, 15, 15, 15, 15)
    assert imp.roi is None
    drag_canvas(canvas, 15, 15, 15, 30)
    assert imp.roi is None


# ---------------------------------------------------------------------------
# 3. Oval tool & Measure
# ---------------------------------------------------------------------------

def test_oval_drag_creates_roi_and_measures_exact_oval_area(workspace):
    main_win, open_arr = workspace
    arr = np.arange(64 * 64, dtype=np.uint8).reshape(64, 64)
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.OVAL)
    drag_canvas(canvas, 16, 12, 48, 36)

    assert imp.roi is not None
    assert imp.roi.type == roi.OVAL
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (16, 12, 32, 24)

    mask = oval_mask.get_mask(32, 24)
    expected_area = float(np.count_nonzero(mask))
    expected_mean = float(arr[12:36, 16:48][mask != 0].mean())

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    row = rt.size() - 1
    assert rt.get_value("Area", row) == pytest.approx(expected_area)
    assert rt.get_value("Mean", row) == pytest.approx(expected_mean)

    # Zero-area oval drag deletes ROI
    drag_canvas(canvas, 20, 20, 20, 20)
    assert imp.roi is None


# ---------------------------------------------------------------------------
# 4. Straight line tool & Measure
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("coords", [
    (5, 7, 17, 12),    # diagonal
    (4, 20, 34, 20),   # horizontal (height == 0 must NOT be deleted)
    (25, 3, 25, 43),   # vertical (width == 0 must NOT be deleted)
    (28, 30, 16, 14),  # reverse diagonal
])
def test_line_drag_creates_roi_and_measures_exact_length(workspace, coords):
    main_win, open_arr = workspace
    x0, y0, x1, y1 = coords
    arr = np.zeros((64, 64), dtype=np.uint8)
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.LINE)
    drag_canvas(canvas, x0, y0, x1, y1)

    assert imp.roi is not None
    assert imp.roi.type == roi.LINE
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds == (float(x0), float(y0), float(x1), float(y1))
    assert imp.roi.bounds_rect() == (
        min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)
    )

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    row = rt.size() - 1
    assert rt.get_value("Length", row) == pytest.approx(math.hypot(x1 - x0, y1 - y0))


# ---------------------------------------------------------------------------
# 5. Point tool
# ---------------------------------------------------------------------------

def test_point_click_sets_point_roi(workspace):
    main_win, open_arr = workspace
    _win, canvas, imp = open_arr(np.zeros((64, 64), dtype=np.uint8))

    select_tool(main_win, ij1_toolbar.POINT)
    click_canvas(canvas, 22, 31)

    assert imp.roi is not None
    assert imp.roi.type == roi.POINT
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.xs == (22,)
    assert imp.roi.ys == (31,)
    assert imp.roi.bounds_rect() == (22, 31, 1, 1)


# ---------------------------------------------------------------------------
# 6. Magnifier tool
# ---------------------------------------------------------------------------

def test_magnifier_left_right_and_alt_clicks_zoom_in_and_out(workspace):
    main_win, open_arr = workspace
    _win, canvas, _imp = open_arr(np.zeros((64, 64), dtype=np.uint8))
    assert canvas.mag == 1.0

    select_tool(main_win, ij1_toolbar.MAGNIFIER)

    click_canvas(canvas, 32, 32, button=Qt.LeftButton)
    assert canvas.mag > 1.0
    zoomed = canvas.mag

    click_canvas(canvas, 32, 32, button=Qt.RightButton)
    assert canvas.mag < zoomed
    assert canvas.mag == 1.0

    click_canvas(canvas, 32, 32, button=Qt.LeftButton, modifiers=Qt.AltModifier)
    assert canvas.mag < 1.0


# ---------------------------------------------------------------------------
# 7. Hand tool & Space-bar pan
# ---------------------------------------------------------------------------

def test_hand_tool_and_space_pan_when_zoomed_in(workspace):
    main_win, open_arr = workspace
    win, canvas, imp = open_arr(np.zeros((256, 256), dtype=np.uint8))

    # Zoom in so the source rectangle is strictly smaller than the image
    canvas.state.set_size(64, 64)
    canvas.fit(64, 64)
    canvas.state.adjust_source_rect(4.0, 128, 128)
    assert canvas.src[2] < imp.width and canvas.src[3] < imp.height
    x_start, y_start = canvas.src[0], canvas.src[1]

    # Hand tool drag pans src_rect
    select_tool(main_win, ij1_toolbar.HAND)
    drag_canvas(canvas, 40, 40, 20, 28)
    assert canvas.src[0] == x_start + int((40 - 20) / 4.0)
    assert canvas.src[1] == y_start + int((40 - 28) / 4.0)
    assert imp.roi is None

    # Space-bar + drag pans even when Rectangle tool is active
    select_tool(main_win, ij1_toolbar.RECTANGLE)
    x_mid, y_mid = canvas.src[0], canvas.src[1]
    key_press(win, Qt.Key_Space, " ")
    drag_canvas(canvas, 20, 20, 40, 32)
    assert canvas.src[0] == x_mid + int((20 - 40) / 4.0)
    assert canvas.src[1] == y_mid + int((20 - 32) / 4.0)
    assert imp.roi is None

    # After Space release, dragging draws a RECTANGLE ROI again
    key_release(win, Qt.Key_Space, " ")
    drag_canvas(canvas, 8, 8, 24, 24)
    assert imp.roi is not None
    assert imp.roi.type == roi.RECTANGLE
    assert imp.roi.state == roi.NORMAL


def test_key_release_dispatches_to_awt_listeners(workspace):
    main_win, open_arr = workspace
    win, canvas, _imp = open_arr(np.zeros((64, 64), dtype=np.uint8))
    seen = []

    class _KeySpy:
        def key_pressed(self, e):
            seen.append(("pressed", e.key_code))

        def key_released(self, e):
            seen.append(("released", e.key_code))

    canvas.state.add_key_listener(_KeySpy())
    key_press(win, Qt.Key_Space, " ")
    assert canvas._space_down is True
    key_release(win, Qt.Key_Space, " ")
    assert canvas._space_down is False
    assert seen == [("pressed", int(Qt.Key_Space)), ("released", int(Qt.Key_Space))]


# ---------------------------------------------------------------------------
# 8. Off-screen Canvas.render for all ROI types
# ---------------------------------------------------------------------------

def test_canvas_render_paints_rectangle_oval_line_point_and_polygon(workspace):
    main_win, open_arr = workspace
    _win, canvas, imp = open_arr(np.zeros((64, 64), dtype=np.uint8))
    canvas.fit(64, 64)

    def _render_bytes() -> np.ndarray:
        img = QImage(64, 64, QImage.Format_RGB32)
        img.fill(0)
        canvas.render(img)
        ptr = img.constBits()
        return np.frombuffer(ptr, dtype=np.uint32, count=64 * 64).copy()

    # Rectangle
    select_tool(main_win, ij1_toolbar.RECTANGLE)
    drag_canvas(canvas, 10, 10, 40, 40)
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Oval
    select_tool(main_win, ij1_toolbar.OVAL)
    drag_canvas(canvas, 12, 12, 44, 36)
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Line
    select_tool(main_win, ij1_toolbar.LINE)
    drag_canvas(canvas, 8, 8, 50, 45)
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Point
    select_tool(main_win, ij1_toolbar.POINT)
    click_canvas(canvas, 30, 30)
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Polygon (direct ROI object painted without raising)
    imp.set_roi(
        roi.Roi(x=10, y=10, width=30, height=30, type=roi.POLYGON,
                xs=(10, 40, 25), ys=(10, 10, 40), state=roi.NORMAL),
        update_display=False,
    )
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)
