"""Headless Qt event harness and tests for interactive canvas tools (B8-5, B9-4).

Exercises toolbar selection, mouse/key event dispatch on unshown ``MainWindow`` /
``ImageWindow`` / ``Canvas`` widgets, ROI creation (Rectangle, Oval, Line, Point,
Polygon, Freehand, Wand), selection move and handle resize, navigation (Magnifier,
Hand, Space-bar pan), ``Analyzer.measure`` integration, and off-screen
``Canvas.render``.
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


def drag_path_canvas(
    canvas,
    points,
    button=Qt.LeftButton,
    modifiers=Qt.NoModifier,
) -> None:
    """Deliver a synthetic press -> multi-point moves -> release drag on ``canvas``."""
    pts = list(points)
    assert len(pts) >= 1
    x0, y0 = pts[0]
    p0 = QPointF(x0, y0)
    g0 = QPointF(canvas.mapToGlobal(QPoint(int(x0), int(y0))))
    canvas.mousePressEvent(QMouseEvent(
        QEvent.Type.MouseButtonPress, p0, g0,
        button, button, modifiers,
    ))
    for mx, my in pts[1:]:
        pm = QPointF(mx, my)
        gm = QPointF(canvas.mapToGlobal(QPoint(int(mx), int(my))))
        canvas.mouseMoveEvent(QMouseEvent(
            QEvent.Type.MouseMove, pm, gm,
            Qt.NoButton, button, modifiers,
        ))
    x1, y1 = pts[-1]
    p1 = QPointF(x1, y1)
    g1 = QPointF(canvas.mapToGlobal(QPoint(int(x1), int(y1))))
    canvas.mouseReleaseEvent(QMouseEvent(
        QEvent.Type.MouseButtonRelease, p1, g1,
        button, Qt.NoButton, modifiers,
    ))


def double_click_canvas(
    canvas,
    sx: float,
    sy: float,
    button=Qt.LeftButton,
    modifiers=Qt.NoModifier,
) -> None:
    """Deliver a synthetic double-click sequence to ``canvas`` at ``(sx, sy)``."""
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
    canvas.mouseDoubleClickEvent(QMouseEvent(
        QEvent.Type.MouseButtonDblClick, local, at,
        button, button, modifiers,
    ))
    canvas.mouseReleaseEvent(QMouseEvent(
        QEvent.Type.MouseButtonRelease, local, at,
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

    # Reverse drag produces identical bounding box (clear existing ROI first so
    # (30, 27) does not grab its SE resize handle)
    imp.delete_roi()
    drag_canvas(canvas, 30, 27, 10, 12)
    assert imp.roi.bounds_rect() == (10, 12, 20, 15)

    # Zero-area drags outside the existing ROI delete the ROI on release
    drag_canvas(canvas, 4, 4, 4, 4)
    assert imp.roi is None
    drag_canvas(canvas, 4, 4, 4, 30)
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

    # Zero-area oval drag outside the existing ROI deletes ROI
    drag_canvas(canvas, 4, 4, 4, 4)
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
    assert imp.roi.type == roi.RECTANGLE
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Oval
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.OVAL)
    drag_canvas(canvas, 12, 12, 44, 36)
    assert imp.roi.type == roi.OVAL
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Line
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.LINE)
    drag_canvas(canvas, 8, 8, 50, 45)
    assert imp.roi.type == roi.LINE
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Point
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.POINT)
    click_canvas(canvas, 30, 30)
    assert imp.roi.type == roi.POINT
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Polygon (clicked out and closed)
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.POLYGON)
    click_canvas(canvas, 10, 10)
    click_canvas(canvas, 40, 10)
    click_canvas(canvas, 25, 40)
    click_canvas(canvas, 10, 10)
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.NORMAL
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Freehand ROI
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.FREEROI)
    drag_path_canvas(canvas, [(12, 12), (42, 12), (42, 38), (12, 38), (12, 12)])
    assert imp.roi.type == roi.FREEROI
    assert imp.roi.state == roi.NORMAL
    assert np.any((_render_bytes() & 0xFFFFFF) == 0xFFFF00)

    # Traced ROI (Wand on a bright square)
    bright = np.zeros((64, 64), dtype=np.uint8)
    bright[16:40, 16:40] = 200
    _w2, c2, imp2 = open_arr(bright, title="wand_render.tif")
    c2.fit(64, 64)
    select_tool(main_win, ij1_toolbar.WAND)
    click_canvas(c2, 24, 24)
    assert imp2.roi is not None
    assert imp2.roi.type == roi.TRACED_ROI
    assert imp2.roi.state == roi.NORMAL
    img2 = QImage(64, 64, QImage.Format_RGB32)
    img2.fill(0)
    c2.render(img2)
    buf2 = np.frombuffer(img2.constBits(), dtype=np.uint32, count=64 * 64).copy()
    assert np.any((buf2 & 0xFFFFFF) == 0xFFFF00)


# ---------------------------------------------------------------------------
# 9. Polygon click-out (click vertex 0, double-click, right-click, < 3 delete)
# ---------------------------------------------------------------------------

def test_polygon_click_vertex_zero_closes_and_measures_area(workspace):
    main_win, open_arr = workspace
    arr = np.full((64, 64), 100, dtype=np.uint8)
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.POLYGON)
    # Axis-aligned 20x15 rectangle polygon -> exact analytical area = 300.0
    click_canvas(canvas, 10, 12)
    assert imp.roi is not None
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.CONSTRUCTING
    click_canvas(canvas, 30, 12)
    click_canvas(canvas, 30, 27)
    click_canvas(canvas, 10, 27)
    assert imp.roi.state == roi.CONSTRUCTING
    # Click within 6 screen px of vertex 0 (10, 12) to close
    click_canvas(canvas, 12, 13)

    assert imp.roi is not None
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.xs == (10, 30, 30, 10)
    assert imp.roi.ys == (12, 12, 27, 27)

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    row = rt.size() - 1
    assert rt.get_value("Area", row) == pytest.approx(300.0)
    assert rt.get_value("Mean", row) == pytest.approx(100.0)


def test_polygon_double_click_and_right_click_close_and_short_polygon_deletes(workspace):
    main_win, open_arr = workspace
    arr = np.full((64, 64), 50, dtype=np.uint8)
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.POLYGON)
    # Right triangle (10,10)-(30,10)-(10,30): PolygonFiller's integer scanline
    # convention covers (20 - k) pixels on row k=0..19 -> sum = 20*21/2 = 210.0.
    click_canvas(canvas, 10, 10)
    click_canvas(canvas, 30, 10)
    double_click_canvas(canvas, 10, 30)

    assert imp.roi is not None
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.xs == (10, 30, 10)
    assert imp.roi.ys == (10, 10, 30)

    analyzer.set_measurements(measurements.AREA)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    assert rt.get_value("Area", rt.size() - 1) == pytest.approx(210.0)

    # Double-clicking on an already-placed 3rd vertex drops trailing duplicate
    imp.delete_roi()
    click_canvas(canvas, 10, 10)
    click_canvas(canvas, 30, 10)
    click_canvas(canvas, 10, 30)
    double_click_canvas(canvas, 10, 30)
    assert imp.roi is not None
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.xs == (10, 30, 10)
    assert imp.roi.ys == (10, 10, 30)

    # Right-click finalizes an in-progress polygon instead of raising popup
    imp.delete_roi()
    click_canvas(canvas, 5, 5)
    click_canvas(canvas, 25, 5)
    click_canvas(canvas, 25, 25)
    click_canvas(canvas, 40, 40, button=Qt.RightButton)
    assert imp.roi is not None
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.xs == (5, 25, 25)
    assert imp.roi.ys == (5, 5, 25)

    # Finalizing with fewer than 3 vertices deletes the ROI
    imp.delete_roi()
    click_canvas(canvas, 10, 10)
    click_canvas(canvas, 20, 10)
    click_canvas(canvas, 40, 40, button=Qt.RightButton)
    assert imp.roi is None


# ---------------------------------------------------------------------------
# 10. Freehand selection (FREEROI)
# ---------------------------------------------------------------------------

def test_freehand_drag_creates_freeroi_and_measures_area(workspace):
    main_win, open_arr = workspace
    arr = np.full((64, 64), 80, dtype=np.uint8)
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.FREEROI)
    # Trace a 20x16 square perimeter -> exact area = 320.0
    pts = (
        [(x, 12) for x in range(12, 33, 4)]
        + [(32, y) for y in range(16, 29, 4)]
        + [(x, 28) for x in range(28, 11, -4)]
        + [(12, y) for y in range(24, 11, -4)]
    )
    drag_path_canvas(canvas, pts)

    assert imp.roi is not None
    assert imp.roi.type == roi.FREEROI
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (12, 12, 20, 16)

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    row = rt.size() - 1
    assert rt.get_value("Area", row) == pytest.approx(320.0)
    assert rt.get_value("Mean", row) == pytest.approx(80.0)

    # A degenerate 2-point drag outside the ROI deletes the ROI
    drag_path_canvas(canvas, [(4, 4), (5, 4)])
    assert imp.roi is None


# ---------------------------------------------------------------------------
# 11. Wand tool (WAND -> IJ.do_wand -> TRACED_ROI)
# ---------------------------------------------------------------------------

def test_wand_click_traces_bright_square_and_measures_exact_area(workspace):
    main_win, open_arr = workspace
    arr = np.zeros((64, 64), dtype=np.uint8)
    arr[20:40, 15:35] = 200  # 20x20 square -> exact area = 400.0
    _win, canvas, imp = open_arr(arr)

    select_tool(main_win, ij1_toolbar.WAND)
    click_canvas(canvas, 25, 30)

    assert imp.roi is not None
    assert imp.roi.type == roi.TRACED_ROI
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (15, 20, 20, 20)

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    row = rt.size() - 1
    assert rt.get_value("Area", row) == pytest.approx(400.0)
    assert rt.get_value("Mean", row) == pytest.approx(200.0)


# ---------------------------------------------------------------------------
# 12. Moving existing selections (RECTANGLE, OVAL, POLYGON)
# ---------------------------------------------------------------------------

def test_dragging_inside_existing_rectangle_oval_and_polygon_moves_by_exact_delta(workspace):
    main_win, open_arr = workspace
    _win, canvas, imp = open_arr(np.zeros((80, 80), dtype=np.uint8))

    # Move RECTANGLE by (+11, +7)
    select_tool(main_win, ij1_toolbar.RECTANGLE)
    drag_canvas(canvas, 10, 10, 34, 30)
    assert imp.roi.bounds_rect() == (10, 10, 24, 20)
    drag_canvas(canvas, 22, 20, 33, 27)
    assert imp.roi.type == roi.RECTANGLE
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (21, 17, 24, 20)

    # Move OVAL by (-6, +9)
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.OVAL)
    drag_canvas(canvas, 20, 14, 52, 38)
    assert imp.roi.bounds_rect() == (20, 14, 32, 24)
    drag_canvas(canvas, 36, 26, 30, 35)
    assert imp.roi.type == roi.OVAL
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (14, 23, 32, 24)

    # Move POLYGON by (+8, -5)
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.POLYGON)
    click_canvas(canvas, 15, 20)
    click_canvas(canvas, 45, 20)
    click_canvas(canvas, 45, 44)
    click_canvas(canvas, 15, 44)
    click_canvas(canvas, 15, 20)
    assert imp.roi.bounds_rect() == (15, 20, 30, 24)
    drag_canvas(canvas, 30, 32, 38, 27)
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (23, 15, 30, 24)
    assert imp.roi.xs == (23, 53, 53, 23)
    assert imp.roi.ys == (15, 15, 39, 39)


# ---------------------------------------------------------------------------
# 13. Handle resize (RECTANGLE SE, OVAL E, LINE end, POLYGON vertex) + Measure
# ---------------------------------------------------------------------------

def test_dragging_handles_resizes_rectangle_oval_line_and_polygon(workspace):
    main_win, open_arr = workspace
    arr = np.full((80, 80), 120, dtype=np.uint8)
    _win, canvas, imp = open_arr(arr)
    analyzer.set_measurements(measurements.AREA | measurements.MEAN)

    # RECTANGLE: drag SE handle (index 4) from (30, 25) to (45, 35) -> 35x25 = 875
    select_tool(main_win, ij1_toolbar.RECTANGLE)
    drag_canvas(canvas, 10, 10, 30, 25)
    rect_handles = roi.handle_positions(imp.roi, canvas.src[0], canvas.src[1], canvas.mag)
    se_x, se_y = rect_handles[4]
    drag_canvas(canvas, se_x, se_y, 45, 35)
    assert imp.roi.type == roi.RECTANGLE
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (10, 10, 35, 25)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    assert rt.get_value("Area", rt.size() - 1) == pytest.approx(875.0)

    # OVAL: drag E handle (index 3) from (40, 22) to (52, 22) -> 40x24 oval
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.OVAL)
    drag_canvas(canvas, 12, 10, 40, 34)
    oval_handles = roi.handle_positions(imp.roi, canvas.src[0], canvas.src[1], canvas.mag)
    e_x, e_y = oval_handles[3]
    drag_canvas(canvas, e_x, e_y, 52, e_y)
    assert imp.roi.type == roi.OVAL
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (12, 10, 40, 24)
    expected_oval_area = float(np.count_nonzero(oval_mask.get_mask(40, 24)))
    executer.run("Measure")
    rt = analyzer.get_results_table()
    assert rt.get_value("Area", rt.size() - 1) == pytest.approx(expected_oval_area)

    # LINE: drag end handle (index 1) from (30, 10) to (40, 34) -> length = hypot(30, 24)
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.LINE)
    drag_canvas(canvas, 10, 10, 30, 10)
    line_handles = roi.handle_positions(imp.roi, canvas.src[0], canvas.src[1], canvas.mag)
    end_x, end_y = line_handles[1]
    drag_canvas(canvas, end_x, end_y, 40, 34)
    assert imp.roi.type == roi.LINE
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds == (10.0, 10.0, 40.0, 34.0)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    assert rt.get_value("Length", rt.size() - 1) == pytest.approx(math.hypot(30, 24))

    # POLYGON: drag vertex 2 of right triangle from (10, 30) to (10, 50)
    # -> base 20, height 40 -> area = 400.0
    imp.delete_roi()
    select_tool(main_win, ij1_toolbar.POLYGON)
    click_canvas(canvas, 10, 10)
    click_canvas(canvas, 30, 10)
    double_click_canvas(canvas, 10, 30)
    poly_handles = roi.handle_positions(imp.roi, canvas.src[0], canvas.src[1], canvas.mag)
    v2_x, v2_y = poly_handles[2]
    drag_canvas(canvas, v2_x, v2_y, 10, 50)
    assert imp.roi.type == roi.POLYGON
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.xs == (10, 30, 10)
    assert imp.roi.ys == (10, 10, 50)
    assert imp.roi.bounds_rect() == (10, 10, 20, 40)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    assert rt.get_value("Area", rt.size() - 1) == pytest.approx(400.0)
