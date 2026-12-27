"""Cross-platform Drag-and-Drop UX hardening tests (B19-4).

All tests run without calling `.show()` on any Qt widget, use synthetic files in
`tmp_path` (no network or external sample dependencies), and are portable across
Windows, macOS, and Linux.
"""
from __future__ import annotations

import ast
import builtins
import pathlib
import sys
import time
import types
from typing import Any

import numpy as np
import pytest
import tifffile
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import QApplication

from pyfiji import ext
from pyfiji.ij1 import (
    drag_and_drop as dnd,
    editor,
    image_plus,
    macro,
    open_dialog,
    opener,
    roi as roi_module,
    roi_encoder,
    roi_manager,
    text_window,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import drag_and_drop as ui_dnd

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture
def isolated_dnd(app, monkeypatch):
    """Isolate `opener` hooks, listeners, `WindowManager`, and suppress all `.show()` calls."""
    from pyfiji.ui import main_window as mw
    from pyfiji.ui.plug_in_dialog import PlugInDialog
    from pyfiji.ui.plug_in_frame import PlugInFrame
    from pyfiji.ui.text_window import TextWindow

    saved_show = image_plus.show_listener
    saved_editor = editor.show_listener
    saved_text = text_window.file_show_listener
    saved_roi_mgr = roi_manager.show_listener
    saved_extra = list(opener._EXTRA_READERS)
    saved_post = list(opener._TIFF_POSTPROCESSORS)

    displayed: list = []
    monkeypatch.setattr(mw, "display", displayed.append)
    monkeypatch.setattr(PlugInFrame, "show", lambda self: None)
    monkeypatch.setattr(PlugInFrame, "raise_", lambda self: None)
    monkeypatch.setattr(PlugInDialog, "show", lambda self: None)
    monkeypatch.setattr(PlugInDialog, "raise_", lambda self: None)
    monkeypatch.setattr(TextWindow, "show", lambda self: None)

    WindowManager.reset()
    open_dialog.reset()
    editor.reset()
    roi_manager.reset_statics()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()

    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    ext.install()

    try:
        yield displayed
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            try:
                win.close()
            except Exception:
                pass
        WindowManager.reset()
        open_dialog.reset()
        editor.reset()
        roi_manager.reset_statics()
        macro.reset()
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.get_error_message()

        image_plus.show_listener = saved_show
        editor.show_listener = saved_editor
        text_window.file_show_listener = saved_text
        roi_manager.show_listener = saved_roi_mgr
        with opener._REGISTRY_LOCK:
            opener._EXTRA_READERS[:] = saved_extra
            opener._TIFF_POSTPROCESSORS[:] = saved_post


def _make_drag_event(cls, x: int, tail: tuple):
    """Construct a Qt drag/drop event preferring Qt 6.12's `QPointF` signature."""
    try:
        return cls(QPointF(x, 5), *tail)
    except TypeError:
        return cls(QPoint(x, 5), *tail)


def _send(widget, kind: str, mime: QMimeData, x: int = 5):
    tail = (Qt.CopyAction, mime, Qt.NoButton, Qt.NoModifier)
    event = {
        "enter": lambda: _make_drag_event(QDragEnterEvent, x, tail),
        "move": lambda: _make_drag_event(QDragMoveEvent, x, tail),
        "drop": lambda: _make_drag_event(QDropEvent, x, tail),
    }[kind]()
    QApplication.sendEvent(widget, event)
    return event


def _drain(drop_filter, timeout: float = 10.0) -> None:
    t = drop_filter.last_thread
    assert t is not None, "drop did not start worker thread"
    deadline = time.monotonic() + timeout
    while t.is_alive():
        QApplication.processEvents()
        if time.monotonic() > deadline:
            raise AssertionError("drop worker thread timed out")
        time.sleep(0.005)
    QApplication.processEvents()


def _drop_mime(win, mime: QMimeData, *, surface: str = "toolbar", x: int = 5):
    widget = {"window": win, "toolbar": win.toolbar, "statusbar": win.status_bar}[surface]
    enter_ev = _send(widget, "enter", mime, x)
    move_ev = _send(widget, "move", mime, x)
    drop_ev = _send(widget, "drop", mime, x)
    if win.drop_filter.last_thread is not None:
        _drain(win.drop_filter)
    return enter_ev, move_ev, drop_ev


# ---------------------------------------------------------------------------
# 1. Architectural boundary
# ---------------------------------------------------------------------------
def test_ij1_drag_and_drop_never_imports_ext_or_pyside6() -> None:
    """Layer A rule: `src/pyfiji/ij1/drag_and_drop.py` must not import `pyfiji.ext` or `PySide6`."""
    target = REPO_ROOT / "src" / "pyfiji" / "ij1" / "drag_and_drop.py"
    tree = ast.parse(target.read_text(encoding="utf-8"), filename=str(target))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(("pyfiji.ext", "PySide6")), alias.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert not mod.startswith(("pyfiji.ext", "PySide6")), mod


# ---------------------------------------------------------------------------
# 2. Cross-platform QUrl & text/uri-list / text/plain decoding
# ---------------------------------------------------------------------------
def test_decode_qurl_handles_posix_windows_unc_localhost_and_percent_encoding(app) -> None:
    posix = ui_dnd.decode_qurl(QUrl("file:///Users/alice/my%20cells.ome.tif"))
    assert posix is not None
    assert posix.as_posix() == "/Users/alice/my cells.ome.tif"

    win_drive = ui_dnd.decode_qurl(QUrl("file:///C:/data/stack%201.tif"))
    assert win_drive is not None
    assert win_drive.as_posix() == "C:/data/stack 1.tif"

    localhost_posix = ui_dnd.decode_qurl(QUrl("file://localhost/Users/alice/a%2Bb.tif"))
    assert localhost_posix is not None
    assert localhost_posix.as_posix() == "/Users/alice/a+b.tif"

    localhost_win = ui_dnd.decode_qurl(QUrl("file://localhost/D:/lab/cell%201.tif"))
    assert localhost_win is not None
    assert localhost_win.as_posix() == "D:/lab/cell 1.tif"

    unc = ui_dnd.decode_qurl(QUrl("file://fileserver/imaging/run%202/stack.tif"))
    assert unc is not None
    assert unc.as_posix() == "//fileserver/imaging/run 2/stack.tif"

    unc_four_slash = ui_dnd.decode_qurl(QUrl("file:////fileserver/imaging/stack%203.tif"))
    assert unc_four_slash is not None
    assert unc_four_slash.as_posix() == "//fileserver/imaging/stack 3.tif"

    assert ui_dnd.decode_qurl(QUrl("https://example.com/image.tif")) is None
    assert ui_dnd.decode_qurl(QUrl()) is None


def test_decode_uri_list_handles_crlf_comments_blank_lines_and_plain_paths(app) -> None:
    payload = (
        "# KDE / Nautilus uri-list comment\r\n"
        "\r\n"
        "file:///Users/alice/my%20cells.ome.tif\r\n"
        "   \r\n"
        "# another comment\n"
        "file:///C:/data/stack%201.tif\n"
        '"/opt/data/quoted path.npy"\n'
        "https://example.org/sample.tif\r\n"
    )
    paths, urls = ui_dnd.decode_uri_list(payload)
    assert [p.as_posix() for p in paths] == [
        "/Users/alice/my cells.ome.tif",
        "C:/data/stack 1.tif",
        "/opt/data/quoted path.npy",
    ]
    assert urls == ["https://example.org/sample.tif"]


def test_decode_mime_items_for_uri_list_and_plain_text_drops(app, tmp_path: pathlib.Path) -> None:
    handler = dnd.DragAndDrop()
    f1 = tmp_path / "cell image 1.tif"
    f2 = tmp_path / "second stack.ome.tif"

    # 1. text/uri-list bytes with CRLF, comments, and blank lines
    mime_uri = QMimeData()
    raw = (
        f"# comment\r\n\r\n{QUrl.fromLocalFile(str(f1)).toString()}\r\n"
        f"{QUrl.fromLocalFile(str(f2)).toString()}\r\n"
    ).encode()
    mime_uri.setData("text/uri-list", raw)
    items_uri = ui_dnd.decode_mime_items(mime_uri, handler)
    assert items_uri == [f1, f2]

    # 2. text/plain drop containing file:// URIs and comments
    mime_text = QMimeData()
    mime_text.setText(
        f"# dropped as text\r\n{QUrl.fromLocalFile(str(f1)).toString()}\r\n\r\n"
    )
    items_text = ui_dnd.decode_mime_items(mime_text, handler)
    assert items_text == [f1]


# ---------------------------------------------------------------------------
# 3. Synthetic formats & scripts end-to-end on unshown MainWindow
# ---------------------------------------------------------------------------
def test_drop_synthetic_tif_ome_tif_npy_npz_png_webp_bmp_with_calibration(
    isolated_dnd, tmp_path: pathlib.Path
) -> None:
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()

    # 1. Standard TIFF
    tif_path = tmp_path / "plain stack.tif"
    tif_data = np.arange(2 * 6 * 8, dtype=np.uint16).reshape(2, 6, 8)
    tifffile.imwrite(str(tif_path), tif_data)

    # 2. OME-TIFF with calibration & channel names
    ome_path = tmp_path / "calibrated.ome.tif"
    ome_data = np.arange(2 * 3 * 5 * 7, dtype=np.uint16).reshape(2, 3, 5, 7)
    tifffile.imwrite(
        str(ome_path),
        ome_data,
        ome=True,
        metadata={
            "axes": "ZCYX",
            "PhysicalSizeX": 0.25,
            "PhysicalSizeXUnit": "µm",
            "PhysicalSizeY": 0.25,
            "PhysicalSizeYUnit": "µm",
            "PhysicalSizeZ": 1.5,
            "PhysicalSizeZUnit": "µm",
            "Channel": {"Name": ["Hoechst", "Alexa488", "mCherry"]},
        },
    )

    # 3. .npy and .npz
    npy_path = tmp_path / "matrix.npy"
    npy_data = np.arange(24, dtype=np.float32).reshape(4, 6)
    np.save(str(npy_path), npy_data)

    npz_path = tmp_path / "volume.npz"
    npz_data = np.arange(2 * 4 * 5, dtype=np.uint8).reshape(2, 4, 5)
    np.savez(str(npz_path), vol=npz_data)

    # 4. .png, .webp, .bmp
    rgb = np.zeros((5, 7, 3), dtype=np.uint8)
    rgb[..., 0] = 180
    rgb[..., 2] = 90
    png_path = tmp_path / "snap.png"
    Image.fromarray(rgb, mode="RGB").save(png_path)
    webp_path = tmp_path / "lossless.webp"
    Image.fromarray(rgb, mode="RGB").save(webp_path, lossless=True)
    bmp_path = tmp_path / "plate.bmp"
    Image.fromarray(np.arange(35, dtype=np.uint8).reshape(5, 7), mode="L").save(bmp_path)

    for path in (tif_path, ome_path, npy_path, npz_path, png_path, webp_path, bmp_path):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        enter_ev, move_ev, drop_ev = _drop_mime(win, mime, surface="toolbar")
        assert enter_ev.isAccepted(), path.name
        assert move_ev.isAccepted(), path.name
        assert drop_ev.isAccepted(), path.name

        imp = WindowManager.current_image
        assert imp is not None, path.name
        assert imp.title == path.name

        if path == tif_path:
            assert imp.image_type == GRAY16
            assert imp.stack_size() == 2
        elif path == ome_path:
            assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 2, 1)
            assert imp.calibration.pixel_width == pytest.approx(0.25)
            assert imp.calibration.pixel_depth == pytest.approx(1.5)
            assert imp.calibration.unit == "µm"
            assert imp.get_prop("OME.ChannelNames") == "Hoechst\nAlexa488\nmCherry"
        elif path == npy_path:
            assert imp.image_type == GRAY32
            assert np.array_equal(imp.plane(), npy_data)
        elif path == npz_path:
            assert imp.image_type == GRAY8
            assert imp.stack_size() == 2
        elif path in (png_path, webp_path):
            assert imp.image_type == COLOR_RGB
            assert (imp.width, imp.height) == (7, 5)
        elif path == bmp_path:
            assert imp.image_type == GRAY8
            assert (imp.width, imp.height) == (7, 5)


def test_drop_ijm_macro_and_py_script_opens_editor_without_showing(
    isolated_dnd, tmp_path: pathlib.Path
) -> None:
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()

    ijm_path = tmp_path / "measure_spots.ijm"
    ijm_path.write_text('run("Measure");\n', encoding="utf-8")

    py_path = tmp_path / "analyze_cells.py"
    py_path.write_text("x = 42\n", encoding="utf-8")

    for script_path in (ijm_path, py_path):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(script_path))])
        _, _, drop_ev = _drop_mime(win, mime, surface="window")
        assert drop_ev.isAccepted()
        assert script_path.name in WindowManager.get_non_image_titles()


def test_drop_roi_attaches_to_current_image_and_opens_roi_manager_when_empty(
    isolated_dnd, tmp_path: pathlib.Path
) -> None:
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    roi_path = tmp_path / "cell_box.roi"
    roi = roi_module.Roi(2, 3, 10, 12)
    roi_encoder.write(roi, roi_path)

    # 1. No open image -> loads into RoiManager
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(roi_path))])
    _drop_mime(win, mime, surface="statusbar")
    rm = roi_manager.get_instance()
    assert rm is not None
    assert rm.get_count() == 1

    # 2. Active image present -> sets ROI directly onto current image
    tif_path = tmp_path / "target.tif"
    tifffile.imwrite(str(tif_path), np.zeros((24, 24), dtype=np.uint8))
    mime_tif = QMimeData()
    mime_tif.setUrls([QUrl.fromLocalFile(str(tif_path))])
    _drop_mime(win, mime_tif, surface="toolbar")
    imp = WindowManager.current_image
    assert imp is not None
    assert imp.roi is None

    _drop_mime(win, mime, surface="toolbar")
    assert imp.roi is not None
    assert (imp.roi.x, imp.roi.y, imp.roi.width, imp.roi.height) == (2, 3, 10, 12)


# ---------------------------------------------------------------------------
# 4. .ome.zarr / .zarr directory drops
# ---------------------------------------------------------------------------
def test_drop_ome_zarr_directory_routes_to_reader_and_reports_clean_error_when_zarr_absent(
    isolated_dnd, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pyfiji.ui.main_window import MainWindow

    zarr_dir = tmp_path / "cells.ome.zarr"
    zarr_dir.mkdir()

    real_import = builtins.__import__

    def _no_zarr(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "zarr" or name.startswith("zarr."):
            raise ImportError("No module named 'zarr'")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "zarr", raising=False)
    monkeypatch.setattr(builtins, "__import__", _no_zarr)

    win = MainWindow()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(zarr_dir))])
    _drop_mime(win, mime, surface="toolbar")

    err = IJ.get_error_message() or ""
    logs = "\n".join(IJ.logs)
    assert 'pip install "fijera[formats]"' in err
    assert "zarr" in err
    assert "FolderOpener" not in logs
    assert "Image Sequence" not in logs


def test_drop_ome_zarr_directory_opens_image_when_zarr_backend_present(
    isolated_dnd, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pyfiji.ui.main_window import MainWindow

    zarr_dir = tmp_path / "embryo.ome.zarr"
    zarr_dir.mkdir()
    synthetic = np.arange(2 * 3 * 4 * 5, dtype=np.uint16).reshape(2, 3, 4, 5)

    class _FakeZarrGroup:
        def __init__(self) -> None:
            self.attrs = {
                "multiscales": [
                    {
                        "axes": [
                            {"name": "c", "type": "channel"},
                            {"name": "z", "type": "space", "unit": "micrometer"},
                            {"name": "y", "type": "space", "unit": "micrometer"},
                            {"name": "x", "type": "space", "unit": "micrometer"},
                        ],
                        "datasets": [
                            {
                                "path": "0",
                                "coordinateTransformations": [
                                    {"type": "scale", "scale": [1.0, 2.0, 0.5, 0.5]}
                                ],
                            }
                        ],
                    }
                ],
                "omero": {"channels": [{"label": "DAPI"}, {"label": "GFP"}]},
            }

        def __getitem__(self, key: str) -> np.ndarray:
            return synthetic

    fake_zarr = types.ModuleType("zarr")
    fake_zarr.open = lambda path, mode="r": _FakeZarrGroup()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", fake_zarr)

    win = MainWindow()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(zarr_dir))])
    _drop_mime(win, mime, surface="window")

    imp = WindowManager.current_image
    assert imp is not None
    assert imp.title == "embryo.ome.zarr"
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 1)
    assert imp.calibration.pixel_width == pytest.approx(0.5)
    assert imp.calibration.pixel_depth == pytest.approx(2.0)
    assert imp.calibration.unit == "µm"
    assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP"


# ---------------------------------------------------------------------------
# 5. Multi-file drops & error resilience
# ---------------------------------------------------------------------------
def test_multi_file_mixed_image_and_script_drop_opens_all_items(
    isolated_dnd, tmp_path: pathlib.Path
) -> None:
    from pyfiji.ui.main_window import MainWindow

    tif1 = tmp_path / "img1.tif"
    tif2 = tmp_path / "img2.tif"
    script = tmp_path / "batch.ijm"
    tifffile.imwrite(str(tif1), np.full((4, 4), 10, dtype=np.uint8))
    tifffile.imwrite(str(tif2), np.full((6, 6), 20, dtype=np.uint8))
    script.write_text('print("ok");\n', encoding="utf-8")

    win = MainWindow()
    mime = QMimeData()
    mime.setUrls([
        QUrl.fromLocalFile(str(tif1)),
        QUrl.fromLocalFile(str(tif2)),
        QUrl.fromLocalFile(str(script)),
    ])
    _drop_mime(win, mime, surface="toolbar")

    titles = [imp.title for imp in WindowManager._images]
    assert "img1.tif" in titles
    assert "img2.tif" in titles
    assert "batch.ijm" in WindowManager.get_non_image_titles()


def test_error_resilience_missing_path_empty_mime_and_unsupported_binary(
    isolated_dnd, tmp_path: pathlib.Path
) -> None:
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()

    # 1. Empty MIME data -> refused at drag-enter, ignored safely at drop, no exception
    empty = QMimeData()
    enter_ev, _, drop_ev = _drop_mime(win, empty, surface="toolbar")
    assert not enter_ev.isAccepted()
    assert not drop_ev.isAccepted()
    assert win.drop_filter.last_thread is None

    # 2. Comment-only text/uri-list -> ignored safely
    comments = QMimeData()
    comments.setData("text/uri-list", b"# comment only\r\n\r\n")
    enter_c, _, drop_c = _drop_mime(win, comments, surface="toolbar")
    assert not enter_c.isAccepted()
    assert not drop_c.isAccepted()

    # 3. Missing path -> logs & sets status cleanly without crashing, and multi-file continues
    missing = tmp_path / "does_not_exist.tif"
    valid = tmp_path / "valid.tif"
    tifffile.imwrite(str(valid), np.ones((5, 5), dtype=np.uint8))

    IJ.logs.clear()
    mime_missing = QMimeData()
    mime_missing.setUrls([QUrl.fromLocalFile(str(missing)), QUrl.fromLocalFile(str(valid))])
    _drop_mime(win, mime_missing, surface="window")
    assert any("File not found:" in entry for entry in IJ.logs)
    assert WindowManager.current_image is not None
    assert WindowManager.current_image.title == "valid.tif"

    # 4. Unsupported binary -> reports via IJ.error / IJ.log + IJ.show_status cleanly
    binary = tmp_path / "unknown.bin"
    binary.write_bytes(b"\x00\xff\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a")
    IJ.get_error_message()
    IJ.logs.clear()
    IJ.statuses.clear()
    mime_bin = QMimeData()
    mime_bin.setUrls([QUrl.fromLocalFile(str(binary))])
    _drop_mime(win, mime_bin, surface="statusbar")
    assert any("Format not supported" in entry for entry in IJ.logs)
    assert IJ.get_error_message() is not None
    assert any("unknown.bin" in s for s in IJ.statuses)

    # 5. Corrupt TIFF -> reports via IJ.error + IJ.show_status without unhandled exception
    corrupt = tmp_path / "broken.tif"
    corrupt.write_bytes(b"II*\x00" + b"\xff" * 20)
    IJ.logs.clear()
    IJ.statuses.clear()
    mime_corrupt = QMimeData()
    mime_corrupt.setUrls([QUrl.fromLocalFile(str(corrupt))])
    _drop_mime(win, mime_corrupt, surface="toolbar")
    assert IJ.get_error_message() is not None
    assert any("broken.tif" in s for s in IJ.statuses)
