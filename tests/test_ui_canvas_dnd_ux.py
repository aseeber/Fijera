"""Headless-safe tests for Canvas hover readout, DragAndDrop edge cases,
and StatusBar tooltip mirroring (w122-3).

Runs standalone under both ``QT_QPA_PLATFORM=offscreen`` and native Windows QPA
with ``-W error::RuntimeWarning`` and no interactive GUI windows.
"""
from __future__ import annotations

import gc
import pathlib
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QByteArray, QEvent, QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from pyfiji import fiji_status_bar as fsb
from pyfiji.ij1 import drag_and_drop as ij_dnd, image_plus, imagej, prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import drag_and_drop as ui_dnd, theme
from pyfiji.ui.canvas import Canvas
from pyfiji.ui.status_bar import StatusBar


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _reset_ui_state(qapp):
    WindowManager.reset()
    IJ.statuses.clear()
    IJ.messages.clear()
    IJ.get_error_message()
    prefs.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    yield
    WindowManager.reset()
    IJ.statuses.clear()
    IJ.messages.clear()
    IJ.get_error_message()
    prefs.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    qapp.processEvents()
    gc.collect()


def _make_stub_win(statuses: list[str]):
    app = SimpleNamespace(set_status=statuses.append)
    return SimpleNamespace(app=app)


def _move_event(x: float, y: float) -> QMouseEvent:
    pt = QPointF(x, y)
    return QMouseEvent(
        QEvent.MouseMove, pt, pt, Qt.NoButton, Qt.NoButton, Qt.NoModifier,
    )


# ---------------------------------------------------------------------------
# 1. Canvas hover readout
# ---------------------------------------------------------------------------
def test_canvas_hover_uncalibrated_grayscale(qapp):
    arr = np.arange(16, dtype=np.uint8).reshape(4, 4)
    imp = ImagePlus("gray8.tif", arr)
    statuses: list[str] = []
    canvas = Canvas(_make_stub_win(statuses), imp)
    try:
        canvas._moved(_move_event(2.0, 3.0))
        assert statuses[-1] == "x=2, y=3, value=14"
    finally:
        canvas.deleteLater()
        qapp.processEvents()


def test_canvas_hover_calibrated_coordinates_and_origins(qapp):
    arr = np.full((6, 12), 42, dtype=np.uint16)
    imp = ImagePlus("cal.tif", arr)
    imp.calibration = Calibration(
        pixel_width=0.25, pixel_height=0.5, unit="µm",
    )
    assert Canvas._format_hover_status(imp, 10, 4) == (
        "x=10 (2.50 µm), y=4 (2.00 µm), value=42"
    )

    imp.calibration = Calibration(
        pixel_width=0.25, pixel_height=0.5, unit="µm",
        x_origin=2.0, y_origin=1.0, y_unit="mm",
    )
    assert Canvas._format_hover_status(imp, 10, 4) == (
        "x=10 (2.00 µm), y=4 (1.50 mm), value=42"
    )

    # Unit == "pixel" keeps uncalibrated format even if pixel_width != 1.0.
    imp.calibration = Calibration(pixel_width=2.0, pixel_height=2.0, unit="pixel")
    assert Canvas._format_hover_status(imp, 10, 4) == "x=10, y=4, value=42"

    # Zero, negative, or non-finite spacing falls back cleanly without warning.
    for bad_pw, bad_ph in [(0.0, 0.5), (-1.0, 0.5), (float("nan"), 0.5), (0.5, float("inf"))]:
        imp.calibration = Calibration(pixel_width=bad_pw, pixel_height=bad_ph, unit="µm")
        assert Canvas._format_hover_status(imp, 10, 4) == "x=10, y=4, value=42"


def test_canvas_hover_stacks_and_hyperstacks(qapp):
    # Z-stack: shape (nT=1, nZ=5, nC=1, H=4, W=4)
    z_arr = np.zeros((5, 4, 4), dtype=np.uint8)
    z_arr[2, 1, 3] = 77
    z_imp = ImagePlus("zstack.tif", z_arr)
    z_imp.set_dimensions(1, 5, 1)
    z_imp.set_position(1, 3, 1)
    assert Canvas._format_hover_status(z_imp, 3, 1) == "x=3, y=1, z=3/5, value=77"

    # Multi-channel: (1, 1, 3, 4, 4)
    c_arr = np.zeros((3, 4, 4), dtype=np.uint8)
    c_arr[1, 0, 2] = 99
    c_imp = ImagePlus("cstack.tif", c_arr)
    c_imp.set_dimensions(3, 1, 1)
    c_imp.set_position(2, 1, 1)
    assert Canvas._format_hover_status(c_imp, 2, 0) == "x=2, y=0, c=2/3, value=99"

    # Hyperstack: (nT=2, nZ=4, nC=3, H=4, W=4) -> 24 planes
    h_arr = np.zeros((24, 4, 4), dtype=np.uint8)
    h_imp = ImagePlus("hyper.tif", h_arr)
    h_imp.set_dimensions(3, 4, 2)
    h_imp.set_position(2, 3, 1)
    h_imp.plane()[2, 1] = 123
    h_imp.calibration = Calibration(pixel_width=0.5, pixel_height=0.5, unit="µm")
    assert Canvas._format_hover_status(h_imp, 1, 2) == (
        "x=1 (0.50 µm), y=2 (1.00 µm), c=2/3, z=3/4, t=1/2, value=123"
    )


def test_canvas_hover_float32_nan_and_inf(qapp):
    arr = np.array(
        [[np.nan, np.inf], [-np.inf, 1.5]],
        dtype=np.float32,
    )
    imp = ImagePlus("float.tif", arr)
    assert Canvas._format_hover_status(imp, 0, 0) == "x=0, y=0, value=NaN"
    assert Canvas._format_hover_status(imp, 1, 0) == "x=1, y=0, value=Inf"
    assert Canvas._format_hover_status(imp, 0, 1) == "x=0, y=1, value=-Inf"
    assert Canvas._format_hover_status(imp, 1, 1) == "x=1, y=1, value=1.5"


def test_canvas_hover_rgb_unpacking(qapp):
    packed = np.array([[0xFF112233, 0xFF0080FF]], dtype=np.uint32)
    imp = ImagePlus("rgb.tif", packed, image_type=image_plus.COLOR_RGB)
    statuses: list[str] = []
    canvas = Canvas(_make_stub_win(statuses), imp)
    try:
        canvas._moved(_move_event(0.0, 0.0))
        assert statuses[-1] == "x=0, y=0, value=(17,34,51)"
        canvas._moved(_move_event(1.0, 0.0))
        assert statuses[-1] == "x=1, y=0, value=(0,128,255)"
    finally:
        canvas.deleteLater()
        qapp.processEvents()


# ---------------------------------------------------------------------------
# 2. Drag-and-drop edge cases and error routing
# ---------------------------------------------------------------------------
def test_decode_qurl_and_uri_list_malformed_entries():
    assert ui_dnd.decode_qurl(None) is None
    assert ui_dnd.decode_qurl(QUrl()) is None
    assert ui_dnd.decode_qurl(QUrl("   ")) is None
    assert ui_dnd.decode_qurl(QUrl("https://example.com/a.tif")) is None
    assert ui_dnd.decode_qurl(QUrl("file://localhost/%20%20")) is None
    assert ui_dnd.decode_qurl(QUrl("file:///C:/data/a%20b.tif")) == pathlib.Path(
        "C:/data/a b.tif"
    )

    paths, urls = ui_dnd.decode_uri_list(
        "\r\n".join([
            "",
            "   ",
            "# comment line",
            "file://",
            "file:///",
            "http://",
            "https://",
            "bad\x00path.tif",
            "file:///C:/tmp/ok%20file.tif",
            "https://example.com/sample.tif",
            '"C:/tmp/quoted.tif"',
        ])
    )
    assert paths == [pathlib.Path("C:/tmp/ok file.tif"), pathlib.Path("C:/tmp/quoted.tif")]
    assert urls == ["https://example.com/sample.tif"]


def test_decode_mime_items_preserves_http_urls_and_ignores_blank_text():
    handler = ij_dnd.DragAndDrop()
    mime = QMimeData()
    mime.setUrls([QUrl(), QUrl("   "), QUrl("http://example.com/image.tif")])
    mime.setText("   \n\t  ")
    items = ui_dnd.decode_mime_items(mime, handler)
    assert items == ["http://example.com/image.tif"]

    mime_https = QMimeData()
    mime_https.setUrls([QUrl(), QUrl("   "), QUrl("https://example.com/image.tif")])
    mime_https.setText("   \n\t  ")
    https_items = ui_dnd.decode_mime_items(mime_https, handler)
    assert https_items == [pathlib.Path("https://example.com/image.tif")]

    # Comments-only text/uri-list yields empty list safely.
    mime_empty = QMimeData()
    mime_empty.setData("text/uri-list", QByteArray(b"   \r\n# just a comment\r\n"))
    assert ui_dnd.decode_mime_items(mime_empty, handler) == []


def test_drop_filter_routes_unexpected_exceptions_to_ij_error(qapp, monkeypatch):
    parent = SimpleNamespace()
    filt = ui_dnd.DropFilter(None)
    del parent
    try:
        mime = QMimeData()
        mime.setUrls([QUrl("file:///C:/tmp/demo.tif")])
        event = QDropEvent(
            QPointF(5.0, 5.0),
            Qt.CopyAction,
            mime,
            Qt.LeftButton,
            Qt.NoModifier,
        )

        def _boom(_items):
            raise RuntimeError("drop exploded")

        monkeypatch.setattr(filt.handler, "start", _boom)

        # Direct _drop call must not leak exception.
        assert filt._drop(event) is False
        assert "drop exploded" in IJ.statuses[-1]
        assert "drop exploded" in (IJ.get_error_message() or "")

        # Through eventFilter must behave identically.
        IJ.statuses.clear()
        assert filt.eventFilter(None, event) is False
        assert "drop exploded" in IJ.statuses[-1]
        assert "drop exploded" in (IJ.get_error_message() or "")

        # Empty drop reports status without raising or calling IJ.error.
        IJ.statuses.clear()
        empty_mime = QMimeData()
        empty_event = QDropEvent(
            QPointF(5.0, 5.0),
            Qt.CopyAction,
            empty_mime,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        assert filt._drop(empty_event) is False
        assert "no files or URLs found" in IJ.statuses[-1]
        assert IJ.get_error_message() is None
    finally:
        filt.deleteLater()
        qapp.processEvents()


# ---------------------------------------------------------------------------
# 3. StatusBar tooltip mirroring without geometry/pixel changes
# ---------------------------------------------------------------------------
def test_status_bar_tooltip_mirrors_long_readout_and_keeps_geometry(qapp):
    sb = StatusBar()
    try:
        geo = sb.label.geometry()
        assert (geo.x(), geo.y(), geo.width(), geo.height()) == (
            fsb.LABEL_X, fsb.LABEL_Y, fsb.LABEL_W, fsb.LABEL_H,
        )

        short_msg = "x=5, y=3, value=128"
        sb.set_status(short_msg)
        assert sb.label.text() == short_msg
        assert sb.label.toolTip() == ""

        long_msg = (
            "x=1234 (308.50 µm), y=5678 (1419.50 µm), "
            "c=2/3, z=10/20, t=4/5, value=(255,128,64)"
        )
        sb.set_status(long_msg)
        assert sb.label.text() == long_msg
        assert sb.label.toolTip() == long_msg

        sb.set_status("")
        assert sb.label.text() == imagej.version()
    finally:
        sb.deleteLater()
        qapp.processEvents()
