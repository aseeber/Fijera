"""Cross-platform HiDPI and DevicePixelRatio tests for Canvas and ImageWindow (B17-4).

All tests run completely headless with ZERO ``.show()`` calls, covering Windows
125%/150%/200% scaling, macOS Retina 2.0x, and Linux HiDPI / Liberation Sans
font metrics across DPRs ``(1.0, 1.25, 1.5, 2.0)``.
"""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QBuffer, QEvent, QIODevice, QPoint, QPointF, QRect, Qt  # noqa: E402
from PySide6.QtGui import (                                       # noqa: E402
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QMouseEvent,
)

from pyfiji.ij1 import about_box, fonts, image_plus, roi          # noqa: E402
from pyfiji.ij1 import image_window as ij_iw                      # noqa: E402
from pyfiji.ij1 import toolbar as ij1_toolbar                     # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                       # noqa: E402
from pyfiji.ij1.window_manager import WindowManager               # noqa: E402
from pyfiji.ui import command_thread                              # noqa: E402
from pyfiji.ui.canvas import Canvas, effective_dpr                # noqa: E402
from pyfiji.ui.fonts import ij_font                               # noqa: E402
from pyfiji.ui.image_window import ImageWindow                    # noqa: E402
from pyfiji.ui.main_window import MainWindow                      # noqa: E402

DPRS = (1.0, 1.25, 1.5, 2.0)


@pytest.fixture
def hidpi_workspace(app, monkeypatch):
    """Build an unshown MainWindow and clean up IJ1 state after each test."""
    command_thread._marshal = None
    main_win = MainWindow()

    def _open(arr: np.ndarray, title: str = "hidpi.tif", image_type: int | None = None):
        if image_type is None:
            imp = ImagePlus(title, arr)
        else:
            imp = ImagePlus(title, arr, image_type)
        win = main_win.open_image(imp, show=False)
        return win, win.canvas, imp

    yield main_win, _open

    WindowManager.reset()
    ij1_toolbar.reset_slots()
    ij_iw.take_center_on_screen()
    command_thread._marshal = None


def _make_about_image(width: int = 600, height: int = 426) -> ImagePlus:
    """Build a synthetic About ImageJ ImagePlus without touching Fiji."""
    rng = np.random.default_rng(17)
    pixels = (
        rng.integers(0, 0xFFFFFF, size=(height, width), dtype=np.uint32)
        | np.uint32(0xFF000000)
    )
    imp = ImagePlus("About ImageJ", pixels, image_plus.COLOR_RGB)
    boxes = tuple(
        (i, (10 + i * 20, 14 + i * 25, 120, 22))
        for i in range(about_box.LINES)
    )
    imp.set_overlay(about_box.overlay_rois(boxes))
    return imp


def _buffer_rgb(img: QImage) -> np.ndarray:
    """Return a copy of a Format_RGB32 QImage's 24-bit RGB pixels as (H, W) uint32.

    Reads via Qt's lossless BMP serialization into a ``QBuffer`` instead of
    ``QImage.constBits()`` so no raw Shiboken memoryview pointer is ever created
    over C++ image memory (avoids CPython 3.10 + PySide6 6.12 Linux offscreen
    teardown corruption).
    """
    import io
    from PIL import Image as PilImage

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    assert img.save(buf, "BMP"), "QImage.save(BMP) failed"
    raw_bytes = bytes(buf.data())
    buf.close()
    with PilImage.open(io.BytesIO(raw_bytes)) as pil:
        rgb = np.asarray(pil.convert("RGB"), dtype=np.uint32)
    return (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]


# ---------------------------------------------------------------------------
# 1. effective_dpr helper
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dpr", DPRS)
def test_effective_dpr_reads_qimage_and_mock_widget_ratios(app, dpr):
    img = QImage(round(32 * dpr), round(32 * dpr), QImage.Format_RGB32)
    img.setDevicePixelRatio(dpr)
    assert effective_dpr(img) == pytest.approx(dpr)

    class _FakeWidget:
        def devicePixelRatioF(self):
            return dpr

    assert effective_dpr(_FakeWidget()) == pytest.approx(dpr)


@pytest.mark.parametrize("bad_value", [0.0, -1.0, 0.5, float("nan"), float("inf"), "bad"])
def test_effective_dpr_clamps_invalid_and_headless_values_to_one(bad_value):
    class _BrokenWidget:
        def devicePixelRatioF(self):
            return bad_value

    assert effective_dpr(None) == 1.0
    assert effective_dpr(object()) == 1.0
    assert effective_dpr(_BrokenWidget()) == 1.0


# ---------------------------------------------------------------------------
# 2. Canvas HiDPI rendering (image + rectangular ROI + oval overlay)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dpr", DPRS)
def test_canvas_renders_image_rect_roi_and_oval_overlay_crisply_at_all_dprs(
    hidpi_workspace, dpr
):
    """Render Canvas onto backing QImage targets at DPR 1.0, 1.25, 1.5, 2.0."""
    _mw, open_arr = hidpi_workspace
    arr = np.full((64, 64), 80, dtype=np.uint8)
    _win, canvas, imp = open_arr(arr, title="cell.tif")
    canvas.fit(64, 64)

    # Active rectangular ROI (yellow #FFFF00) + non-destructive oval overlay (cyan #00FFFF)
    imp.set_roi(roi.Roi(x=6, y=8, width=22, height=18, type=roi.RECTANGLE),
                update_display=False)
    imp.set_overlay([
        roi.Roi(x=34, y=14, width=22, height=28, type=roi.OVAL,
                stroke_color=(0, 255, 255)),
    ])

    pw, ph = round(64 * dpr), round(64 * dpr)
    target = QImage(pw, ph, QImage.Format_RGB32)
    target.setDevicePixelRatio(dpr)
    target.fill(QColor(255, 0, 255))  # magenta sentinel: must be fully overwritten

    canvas.render(target)

    assert (target.width(), target.height()) == (pw, ph)
    assert target.devicePixelRatio() == pytest.approx(dpr)
    assert effective_dpr(target) == pytest.approx(dpr)

    rgb = _buffer_rgb(target)
    assert not np.any(rgb == 0xFF00FF), "unpainted sentinel pixel survived paintEvent"
    assert np.any(rgb == 0x505050), "base image pixels missing from rendered buffer"
    assert np.any(rgb == 0xFFFF00), "rectangular ROI outline missing at DPR"
    assert np.any(rgb == 0x00FFFF), "oval overlay outline missing at DPR"


@pytest.mark.parametrize("dpr", DPRS)
def test_canvas_snapshot_helpers_preserve_exact_dpr_and_physical_dimensions(
    hidpi_workspace, dpr
):
    """Canvas.render_to_image and render_to_pixmap produce exact HiDPI backing buffers."""
    _mw, open_arr = hidpi_workspace
    arr = np.full((48, 60), 120, dtype=np.uint8)
    _win, canvas, imp = open_arr(arr, title="snap.tif")
    canvas.fit(60, 48)
    imp.set_roi(roi.Roi(x=8, y=8, width=20, height=16, type=roi.RECTANGLE),
                update_display=False)
    imp.set_overlay([
        roi.Roi(x=32, y=10, width=18, height=24, type=roi.OVAL,
                stroke_color=(0, 255, 0)),
    ])

    img = canvas.render_to_image(dpr=dpr)
    pix = canvas.render_to_pixmap(dpr=dpr)

    expected_w, expected_h = round(60 * dpr), round(48 * dpr)
    assert (img.width(), img.height()) == (expected_w, expected_h)
    assert img.devicePixelRatio() == pytest.approx(dpr)
    assert (pix.width(), pix.height()) == (expected_w, expected_h)
    assert pix.devicePixelRatio() == pytest.approx(dpr)

    rgb = _buffer_rgb(img)
    assert np.any(rgb == 0x787878)
    assert np.any(rgb == 0xFFFF00)
    assert np.any(rgb == 0x00FF00)


@pytest.mark.parametrize("dpr", DPRS)
def test_zoomed_in_microscopy_pixels_stay_nearest_neighbor_crisp_across_dprs(
    hidpi_workspace, dpr
):
    """At mag >= 1.0, SmoothPixmapTransform is off so binary checkerboard stays 2-color."""
    _mw, open_arr = hidpi_workspace
    checker = ((np.indices((32, 32)).sum(axis=0) % 2) * 255).astype(np.uint8)
    _win, canvas, _imp = open_arr(checker, title="checker.tif")
    canvas.mag = 2.0
    canvas.fit(64, 64)

    img = canvas.render_to_image(dpr=dpr)
    assert img.devicePixelRatio() == pytest.approx(dpr)
    uniq = sorted(int(v) for v in np.unique(_buffer_rgb(img)))
    assert uniq == [0x000000, 0xFFFFFF], f"unexpected blended colors at DPR {dpr}: {uniq}"


def test_canvas_at_dpr_one_remains_byte_identical_to_display_image(hidpi_workspace):
    """Compatibility contract: at DPR 1.0, plain canvas render matches display_image."""
    _mw, open_arr = hidpi_workspace
    rng = np.random.default_rng(7)
    arr = rng.integers(0, 256, size=(40, 40), dtype=np.uint8)
    _win, canvas, imp = open_arr(arr, title="exact1x.tif")
    canvas.fit(40, 40)

    rendered = canvas.render_to_image(dpr=1.0)
    assert rendered.devicePixelRatio() == 1.0
    assert (rendered.width(), rendered.height()) == (40, 40)

    got = _buffer_rgb(rendered)
    want_gray, _ = imp.display_image()
    want = want_gray.astype(np.uint32) * 0x010101
    assert np.array_equal(got, want)


# ---------------------------------------------------------------------------
# 3. Mouse-to-image coordinate round-trips across DPR 1.0, 1.25, 1.5, 2.0
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dpr", DPRS)
@pytest.mark.parametrize("mag,src_origin", [
    (1.0, (0, 0)),
    (2.0, (0, 0)),
    (2.0, (12, 9)),
    (4.0, (16, 14)),
])
def test_mouse_to_image_coordinate_roundtrip_is_exact_across_dprs(
    hidpi_workspace, monkeypatch, dpr, mag, src_origin
):
    """Logical Qt6 QPointF events map to exact image pixels without DPR double-scaling."""
    _mw, open_arr = hidpi_workspace
    arr = np.arange(64 * 64, dtype=np.uint8).reshape(64, 64)
    _win, canvas, _imp = open_arr(arr, title="coords.tif")
    canvas.fit(64, 64)
    canvas.mag = mag
    src_x, src_y = src_origin
    canvas.src[0] = src_x
    canvas.src[1] = src_y
    canvas.src[2] = int(64 / mag)
    canvas.src[3] = int(64 / mag)

    # Simulate the widget living on a HiDPI screen at `dpr` via effective_dpr (without
    # mutating C++ QWidget.devicePixelRatioF on the live Shiboken instance).
    import pyfiji.ui.canvas as ui_canvas

    monkeypatch.setattr(ui_canvas, "effective_dpr", lambda _w: dpr)
    assert ui_canvas.effective_dpr(canvas) == pytest.approx(dpr)

    test_points = [
        (src_x, src_y),
        (src_x + 3, src_y + 5),
        (src_x + 7, src_y + 11),
        (src_x + int(64 / mag) - 1, src_y + int(64 / mag) - 1),
    ]
    for ox, oy in test_points:
        sx, sy = canvas.image_to_logical(ox, oy)
        # Round-trip through physical backing-store coordinates and back to Qt6 logical QPointF.
        sx_rt = (sx * dpr) / dpr
        sy_rt = (sy * dpr) / dpr
        assert canvas.logical_to_image(sx_rt, sy_rt) == (ox, oy)

        local = QPointF(sx_rt, sy_rt)
        global_pt = QPointF(canvas.mapToGlobal(QPoint(int(sx_rt), int(sy_rt))))
        move_evt = QMouseEvent(
            QEvent.Type.MouseMove, local, global_pt,
            Qt.NoButton, Qt.NoButton, Qt.NoModifier,
        )
        assert Canvas.event_logical_pos(move_evt) == (sx_rt, sy_rt)
        canvas.mouseMoveEvent(move_evt)
        assert canvas.state.get_cursor_loc() == (ox, oy)


@pytest.mark.parametrize("dpr", DPRS)
def test_rectangle_drag_produces_identical_image_roi_at_every_dpr(
    hidpi_workspace, monkeypatch, dpr
):
    """Interactive ROI drag in Qt6 logical coordinates is invariant to widget DPR."""
    main_win, open_arr = hidpi_workspace
    arr = np.zeros((64, 64), dtype=np.uint8)
    _win, canvas, imp = open_arr(arr, title="drag_dpr.tif")
    canvas.fit(64, 64)
    import pyfiji.ui.canvas as ui_canvas

    monkeypatch.setattr(ui_canvas, "effective_dpr", lambda _w: dpr)

    main_win.toolbar.current = ij1_toolbar.tool_index(ij1_toolbar.RECTANGLE)
    p0 = QPointF(10.0, 12.0)
    p1 = QPointF(34.0, 30.0)
    g0 = QPointF(canvas.mapToGlobal(QPoint(10, 12)))
    g1 = QPointF(canvas.mapToGlobal(QPoint(34, 30)))

    canvas.mousePressEvent(QMouseEvent(
        QEvent.Type.MouseButtonPress, p0, g0,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    canvas.mouseMoveEvent(QMouseEvent(
        QEvent.Type.MouseMove, p1, g1,
        Qt.NoButton, Qt.LeftButton, Qt.NoModifier,
    ))
    canvas.mouseReleaseEvent(QMouseEvent(
        QEvent.Type.MouseButtonRelease, p1, g1,
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    ))

    assert imp.roi is not None
    assert imp.roi.type == roi.RECTANGLE
    assert imp.roi.state == roi.NORMAL
    assert imp.roi.bounds_rect() == (10, 12, 24, 18)


# ---------------------------------------------------------------------------
# 4. ImageWindow hidpi_metrics, info-line metrics, and About ImageJ footer
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dpr", DPRS)
def test_image_window_hidpi_metrics_and_info_line_fit_across_dprs(
    app, monkeypatch, dpr
):
    """ImageWindow layout and hidpi_metrics stay consistent and unclipped at all DPRs."""
    command_thread._marshal = None
    try:
        import pyfiji.ui.image_window as ui_iw

        imp = ImagePlus("plain.tif", np.full((64, 80), 64, dtype=np.uint8))
        win = ImageWindow(app, imp)
        monkeypatch.setattr(ui_iw, "effective_dpr", lambda _w: dpr)

        metrics = win.hidpi_metrics()
        assert metrics["dpr"] == pytest.approx(dpr)
        assert metrics["logical_size"] == (win.width(), win.height())
        assert metrics["physical_size"] == (
            round(win.width() * dpr),
            round(win.height() * dpr),
        )
        assert metrics["canvas_size"] == (win.canvas.width(), win.canvas.height())
        assert metrics["canvas_physical_size"] == (
            round(win.canvas.width() * dpr),
            round(win.canvas.height() * dpr),
        )
        assert metrics["info_line_height"] == win.text_gap >= ij_iw.TEXT_GAP
        assert metrics["about_notice_height"] == 0
        assert win.bounds()[2:] == (win.width(), win.height())

        # Info line font ascent/descent fit cleanly between y=0 and canvas border.
        fm = QFontMetrics(ij_font(fonts.INFO_LINE_FONT_SIZE))
        assert win._info_baseline >= fm.ascent()
        assert win._info_baseline + fm.descent() <= win.canvas.y() - 1

        # Render full ImageWindow into a HiDPI QImage target without .show().
        pw, ph = metrics["physical_size"]
        target = QImage(pw, ph, QImage.Format_RGB32)
        target.setDevicePixelRatio(dpr)
        target.fill(QColor(255, 0, 255))
        win.render(target)
        assert target.devicePixelRatio() == pytest.approx(dpr)
        assert not np.any(_buffer_rgb(target) == 0xFF00FF)
    finally:
        command_thread._marshal = None


def test_image_window_info_line_expands_for_taller_crossplat_font_metrics(
    app, monkeypatch
):
    """If a Linux fallback face has taller ascent/descent, info-line band expands safely."""
    import pyfiji.ui.image_window as ui_iw

    class _TallFontMetrics:
        def __init__(self, font):
            self._real = QFontMetrics(font)

        def ascent(self) -> int:
            return 13

        def descent(self) -> int:
            return 5

        def __getattr__(self, name):
            return getattr(self._real, name)

    command_thread._marshal = None
    try:
        monkeypatch.setattr(ui_iw, "QFontMetrics", _TallFontMetrics)

        imp = ImagePlus("linux_font.tif", np.zeros((48, 64), dtype=np.uint8))
        win = ImageWindow(app, imp)

        assert win._info_baseline == 13
        assert win.text_gap == 14
        # Ascenders fit at y >= 0; descenders fit above the 1 px border at canvas.y() - 1.
        assert win._info_baseline - 13 >= 0
        assert win._info_baseline + 5 <= win.canvas.y() - 1
        assert win.bounds()[3] == win.height()
    finally:
        command_thread._marshal = None


@pytest.mark.parametrize("dpr", DPRS)
@pytest.mark.parametrize("canvas_w", [600, 320, 128])
def test_about_imagej_lgpl_footer_never_clips_across_dprs_and_widths(
    app, monkeypatch, dpr, canvas_w
):
    """About ImageJ LGPLv3 footer height and hidpi_metrics never clip at 1.0x-2.0x."""
    command_thread._marshal = None
    ij_iw.center_next_image()
    try:
        import pyfiji.ui.image_window as ui_iw

        imp = _make_about_image(width=canvas_w, height=200)
        win = ImageWindow(app, imp)
        monkeypatch.setattr(ui_iw, "effective_dpr", lambda _w: dpr)

        assert win.about_notice is not None
        # Pixel-sized cross-platform font via ij_font (never point-sized).
        assert win.about_notice.font().pixelSize() == ImageWindow._ABOUT_NOTICE_FONT_PX

        # Verify logical QFontMetrics wrapped height fits inside about_notice.height().
        footer = win.about_notice
        fm = QFontMetrics(footer.font())
        margins = footer.contentsMargins()
        content_w = max(
            1,
            footer.width() - ImageWindow._ABOUT_NOTICE_HPAD - margins.left() - margins.right(),
        )
        wrapped = fm.boundingRect(
            QRect(0, 0, content_w, 100_000),
            Qt.TextWordWrap,
            footer.text(),
        )
        required_h = (
            wrapped.height()
            + ImageWindow._ABOUT_NOTICE_VPAD
            + margins.top()
            + margins.bottom()
        )
        assert footer.height() >= required_h
        assert footer.y() >= win.canvas.y() + win.canvas.height()
        assert win.height() >= footer.y() + footer.height()
        assert win.width() >= footer.x() + footer.width()
        assert win.bounds()[2:] == (win.width(), win.height())

        metrics = win.hidpi_metrics()
        assert metrics["dpr"] == pytest.approx(dpr)
        assert metrics["logical_size"] == (win.width(), win.height())
        assert metrics["physical_size"] == (
            round(win.width() * dpr),
            round(win.height() * dpr),
        )
        assert metrics["canvas_size"] == (win.canvas.width(), win.canvas.height())
        assert metrics["about_notice_height"] == footer.height() > 0

        # Render About ImageJ window at native DPR into a QImage target (only at 600px to keep fast).
        if canvas_w == 600:
            pw, ph = metrics["physical_size"]
            target = QImage(pw, ph, QImage.Format_RGB32)
            target.setDevicePixelRatio(dpr)
            target.fill(QColor(255, 0, 255))
            win.render(target)
            assert target.devicePixelRatio() == pytest.approx(dpr)
            assert not np.any(_buffer_rgb(target) == 0xFF00FF)
    finally:
        ij_iw.take_center_on_screen()
        command_thread._marshal = None


def test_about_notice_height_accounts_for_liberation_sans_metrics(app):
    """Switching the About footer font to Liberation Sans recomputes height without clipping."""
    command_thread._marshal = None
    ij_iw.center_next_image()
    try:
        imp = _make_about_image(width=420, height=200)
        win = ImageWindow(app, imp)
        assert win.about_notice is not None

        lib_font = QFont("Liberation Sans")
        lib_font.setPixelSize(ImageWindow._ABOUT_NOTICE_FONT_PX)
        lib_font.setKerning(False)
        win.about_notice.setFont(lib_font)
        win._place()

        fm = QFontMetrics(win.about_notice.font())
        margins = win.about_notice.contentsMargins()
        content_w = max(
            1,
            win.about_notice.width()
            - ImageWindow._ABOUT_NOTICE_HPAD
            - margins.left()
            - margins.right(),
        )
        wrapped = fm.boundingRect(
            QRect(0, 0, content_w, 100_000),
            Qt.TextWordWrap,
            win.about_notice.text(),
        )
        required_h = (
            wrapped.height()
            + ImageWindow._ABOUT_NOTICE_VPAD
            + margins.top()
            + margins.bottom()
        )
        assert win.about_notice.height() >= required_h
        assert win.height() >= win.about_notice.y() + win.about_notice.height()
        assert win.bounds()[3] == win.height()
    finally:
        ij_iw.take_center_on_screen()
        command_thread._marshal = None
