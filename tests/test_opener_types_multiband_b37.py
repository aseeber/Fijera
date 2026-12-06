"""Tests for Brief B37-4: Opener type dispatch, URL HandleExtraFileTypes, and multi-band AwtImage."""
from __future__ import annotations

import io
import pathlib
import struct

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    awt_image,
    editor,
    image_plus,
    macro,
    open_dialog,
    opener,
    results_table,
    roi_encoder,
    text_window,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor
from pyfiji.ui.text_window import TextWindow

WAYFINDER = pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder"


@pytest.fixture(autouse=True)
def _clean_state(app):
    saved_img_listener = image_plus.show_listener
    saved_editor_listener = editor.show_listener
    saved_file_listener = text_window.file_show_listener
    saved_tw_listener = text_window.show_listener
    opener.clear_extra_readers()
    WindowManager.reset()
    editor.reset()
    open_dialog.reset()
    macro.reset()
    analyzer.set_unsaved_measurements(False)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()
    try:
        yield
    finally:
        opener.clear_extra_readers()
        image_plus.show_listener = saved_img_listener
        editor.show_listener = saved_editor_listener
        text_window.file_show_listener = saved_file_listener
        text_window.show_listener = saved_tw_listener
        WindowManager.reset()
        editor.reset()
        open_dialog.reset()
        macro.reset()
        analyzer.set_unsaved_measurements(False)
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.get_error_message()


def _dicom_bytes(
    pixels: np.ndarray,
    *,
    prefix: bytes | None = None,
) -> bytes:
    """Build a minimal explicit-VR little-endian 8-bit or 16-bit monochrome DICOM."""
    h, w = pixels.shape
    bits = 16 if pixels.dtype == np.uint16 else 8

    def elem_us(group: int, elem: int, val: int) -> bytes:
        return struct.pack("<HH2sHH", group, elem, b"US", 2, val)

    def elem_str(group: int, elem: int, vr: bytes, text: str) -> bytes:
        b = text.encode("ascii")
        if len(b) % 2:
            b += b" "
        return struct.pack("<HH2sH", group, elem, vr, len(b)) + b

    body = bytearray()
    body += elem_str(0x0002, 0x0010, b"UI", "1.2.840.10008.1.2.1")
    body += elem_us(0x0028, 0x0002, 1)
    body += elem_str(0x0028, 0x0004, b"CS", "MONOCHROME2")
    body += elem_us(0x0028, 0x0010, h)
    body += elem_us(0x0028, 0x0011, w)
    body += elem_us(0x0028, 0x0100, bits)
    body += elem_us(0x0028, 0x0101, bits)
    body += elem_us(0x0028, 0x0102, bits - 1)
    body += elem_us(0x0028, 0x0103, 0)
    raw_px = pixels.astype("<u2" if bits == 16 else np.uint8).tobytes()
    body += struct.pack(
        "<HH2sHI",
        0x7FE0,
        0x0010,
        b"OW" if bits == 16 else b"OB",
        0,
        len(raw_px),
    )
    body += raw_px

    hdr = bytearray(b"\x00" * 128)
    if prefix is not None:
        hdr[: len(prefix)] = prefix
    return bytes(hdr) + b"DICM" + bytes(body)


# ---------------------------------------------------------------------------
# 1. Multi-band AwtImage splitting (ImagePlus.from_awt_image)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("n_bands", [2, 3, 4])
def test_from_awt_image_splits_multiband_uint8_into_stack(n_bands: int) -> None:
    h, w = 4, 5
    pixels = np.zeros((h, w, n_bands), dtype=np.uint8)
    for b in range(n_bands):
        pixels[..., b] = (b + 1) * 10 + np.arange(h * w, dtype=np.uint8).reshape(h, w)

    awt = awt_image.AwtImage(pixels=pixels, palette=None, bi_type=awt_image.TYPE_CUSTOM)
    imp = ImagePlus.from_awt_image("multi8.png", awt)

    assert imp.title == "multi8.png"
    assert imp.image_type == GRAY8
    assert imp.bit_depth() == 8
    assert imp.dimensions() == (w, h, 1, n_bands, 1)
    assert imp.stack_size() == n_bands
    for b in range(n_bands):
        assert np.array_equal(imp.planes.plane(0, b, 0), pixels[..., b])


@pytest.mark.parametrize("n_bands", [2, 3, 4])
def test_from_awt_image_splits_multiband_uint16_into_stack(n_bands: int) -> None:
    h, w = 3, 6
    pixels = np.zeros((h, w, n_bands), dtype=np.uint16)
    for b in range(n_bands):
        pixels[..., b] = (b + 1) * 1000 + np.arange(h * w, dtype=np.uint16).reshape(h, w)

    awt = awt_image.AwtImage(pixels=pixels, palette=None, bi_type=awt_image.TYPE_CUSTOM)
    imp = ImagePlus.from_awt_image("multi16.png", awt)

    assert imp.image_type == GRAY16
    assert imp.bit_depth() == 16
    assert imp.dimensions() == (w, h, 1, n_bands, 1)
    assert imp.stack_size() == n_bands
    for b in range(n_bands):
        assert np.array_equal(imp.planes.plane(0, b, 0), pixels[..., b])


def test_from_awt_image_splits_multiband_float_and_preserves_rgb_types() -> None:
    fpixels = np.zeros((3, 4, 2), dtype=np.float32)
    fpixels[..., 0] = 1.25
    fpixels[..., 1] = 2.5
    fawt = awt_image.AwtImage(pixels=fpixels, palette=None, bi_type=awt_image.TYPE_CUSTOM)
    fimp = ImagePlus.from_awt_image("multif32", fawt)
    assert fimp.image_type == GRAY32
    assert fimp.stack_size() == 2
    assert np.array_equal(fimp.planes.plane(0, 0, 0), fpixels[..., 0])
    assert np.array_equal(fimp.planes.plane(0, 1, 0), fpixels[..., 1])

    rgb_pixels = np.full((2, 3, 3), 42, dtype=np.uint8)
    rgb_awt = awt_image.AwtImage(
        pixels=rgb_pixels, palette=None, bi_type=awt_image.TYPE_3BYTE_BGR
    )
    rgb_imp = ImagePlus.from_awt_image("rgb.png", rgb_awt)
    assert rgb_imp.image_type == COLOR_RGB
    assert rgb_imp.stack_size() == 1


# ---------------------------------------------------------------------------
# 2. _open_url_with_handle_extra_file_types
# ---------------------------------------------------------------------------

def test_open_url_handle_extra_file_types_temp_file_invocation_and_cleanup(
    served_urls,
) -> None:
    seen_paths: list[pathlib.Path] = []
    seen_bytes: list[bytes] = []
    payload = b"\x00\x01EXTRA_MAGIC_BYTES"

    def extra_reader(path: pathlib.Path) -> ImagePlus | None:
        seen_paths.append(path)
        assert path.exists()
        seen_bytes.append(path.read_bytes())
        return ImagePlus.from_array(path.name, np.full((3, 4), 77, dtype=np.uint8))

    opener.register_extra_reader(extra_reader)
    url = "http://example.com/sub/sample.ome.npy?token=1"
    served_urls[url] = payload

    imp = opener.open_url(url)
    assert imp is not None
    assert imp.title == "sample.ome.npy"
    assert (imp.width, imp.height) == (4, 3)
    assert int(imp.plane()[0, 0]) == 77
    assert seen_bytes == [payload]
    assert len(seen_paths) == 1
    assert seen_paths[0].name == "sample.ome.npy"
    assert not seen_paths[0].exists()
    assert not seen_paths[0].parent.exists()


def test_open_url_handle_extra_file_types_returns_none_and_cleans_up_on_unclaimed_or_error(
    served_urls, monkeypatch
) -> None:
    seen_paths: list[pathlib.Path] = []

    def decline_reader(path: pathlib.Path) -> ImagePlus | None:
        seen_paths.append(path)
        assert path.exists()
        return None

    opener.register_extra_reader(decline_reader)
    url = "http://example.com/mystery.xyz"
    served_urls[url] = b"\x00\x01\x02\x03binary"
    monkeypatch.setattr(opener, "url_content_type", lambda _u: "application/octet-stream")

    assert opener.open_url(url) is None
    assert len(seen_paths) == 1
    assert seen_paths[0].name == "mystery.xyz"
    assert not seen_paths[0].exists()
    assert not seen_paths[0].parent.exists()

    # Cleanup also runs in finally if a reader raises.
    opener.clear_extra_readers()
    boom_paths: list[pathlib.Path] = []

    def boom_reader(path: pathlib.Path) -> ImagePlus | None:
        boom_paths.append(path)
        raise RuntimeError("reader crashed")

    opener.register_extra_reader(boom_reader)
    with pytest.raises(RuntimeError, match="reader crashed"):
        opener._open_url_with_handle_extra_file_types(url)
    assert len(boom_paths) == 1
    assert not boom_paths[0].exists()
    assert not boom_paths[0].parent.exists()

    # .db still short-circuits to None without fetching or calling readers.
    assert opener._open_url_with_handle_extra_file_types("http://example.com/Thumbs.db") is None


def test_open_url_handle_extra_file_types_uses_urlopen_when_unhooked(monkeypatch) -> None:
    import urllib.request

    payload = b"\x93NUMPY_MOCK"
    captured_urls: list[str] = []

    class _FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(url, timeout=120):
        captured_urls.append(url)
        return _FakeResponse(payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    opener.register_extra_reader(
        lambda p: ImagePlus.from_array(p.name, np.full((2, 2), 9, dtype=np.uint8))
        if p.suffix == ".npy"
        else None
    )

    imp = opener._open_url_with_handle_extra_file_types("http://example.com/data.npy")
    assert captured_urls == ["http://example.com/data.npy"]
    assert imp is not None
    assert imp.title == "data.npy"
    assert int(imp.plane()[0, 0]) == 9


# ---------------------------------------------------------------------------
# 3. Opener.open_image / open / open_temp_image across formats
# ---------------------------------------------------------------------------

def test_opener_dicom_and_tiff_and_dicom(tmp_path, monkeypatch) -> None:
    assert opener.DICOM in opener.TRANSCRIBED_TYPES
    assert opener.TIFF_AND_DICOM in opener.TRANSCRIBED_TYPES

    arr16 = np.array([[10, 20, 30], [40, 50, 60]], dtype=np.uint16)
    dcm_path = tmp_path / "scan.dcm"
    dcm_path.write_bytes(_dicom_bytes(arr16))
    assert opener.get_file_type(dcm_path) == opener.DICOM

    imp_img = opener.open_image(dcm_path)
    assert imp_img is not None
    assert imp_img.image_type == GRAY16
    assert np.array_equal(imp_img.plane(), arr16)
    assert imp_img.file_info.file_format == opener.FORMAT_DICOM
    assert imp_img.file_info.directory == str(tmp_path.resolve()) + "\\"

    imp_tmp = opener.open_temp_image(str(tmp_path), "scan.dcm")
    assert imp_tmp is not None
    assert np.array_equal(imp_tmp.plane(), arr16)

    # GE Senographe TIFF_AND_DICOM: TIFF little-endian header + DICM at offset 128
    arr8 = np.array([[1, 2], [3, 4]], dtype=np.uint8)
    td_path = tmp_path / "senographe.tif"
    td_path.write_bytes(_dicom_bytes(arr8, prefix=b"II*\x00\x08\x00\x00\x00"))
    assert opener.get_file_type(td_path) == opener.TIFF_AND_DICOM

    imp_td = opener.open_image(td_path)
    assert imp_td is not None
    assert imp_td.image_type == GRAY8
    assert np.array_equal(imp_td.plane(), arr8)
    assert imp_td.file_info.file_format == opener.FORMAT_DICOM

    imp_td_tmp = opener.open_temp_image(str(tmp_path), "senographe.tif")
    assert imp_td_tmp is not None
    assert np.array_equal(imp_td_tmp.plane(), arr8)

    shown: list[ImagePlus] = []
    monkeypatch.setattr(image_plus, "show_listener", lambda imp: (shown.append(imp), "win")[1])
    imp_open = opener.open(str(td_path))
    assert imp_open is not None and len(shown) == 1


def test_opener_lut_roi_table_and_text_types(tmp_path, monkeypatch) -> None:
    # 1. LUT: open_image & open_temp_image return None; open loads via LutLoader
    lut_path = tmp_path / "custom.lut"
    reds = bytes(range(256))
    greens = bytes(255 - i for i in range(256))
    blues = bytes(256)
    lut_path.write_bytes(reds + greens + blues)
    assert opener.get_file_type(lut_path) == opener.LUT
    assert opener.open_image(lut_path) is None
    assert opener.open_temp_image(str(tmp_path), "custom.lut") is None

    shown_imgs: list[ImagePlus] = []

    def on_show(imp):
        shown_imgs.append(imp)
        WindowManager.set_current_image(imp)
        return "win"

    monkeypatch.setattr(image_plus, "show_listener", on_show)
    lut_imp = opener.open(str(lut_path))
    assert lut_imp is not None
    assert lut_imp in shown_imgs
    assert list(lut_imp.luts[0].palette[:, 1]) == list(reversed(range(256)))

    # 2. ROI: open_image & open_temp_image return None; open loads via RoiReader
    roi_path = tmp_path / "box.roi"
    roi_encoder.write(Roi(5, 6, 12, 14), str(roi_path))
    assert opener.get_file_type(roi_path) == opener.ROI
    assert opener.open_image(roi_path) is None
    assert opener.open_temp_image(str(tmp_path), "box.roi") is None

    # With no large enough image in front, RoiReader creates & shows one and attaches ROI.
    WindowManager.reset()
    assert opener.open(str(roi_path)) is None
    curr = WindowManager.current_image
    assert curr is not None
    assert curr.title == "box.roi"
    assert (curr.width, curr.height) == (5 + 12 + 10, 6 + 14 + 10)
    assert curr.roi is not None
    assert curr.roi.bounds_rect() == (5, 6, 12, 14)

    # 3. TABLE: open_image & open_temp_image return None; open loads via open_table
    built_tw: list[TextWindow] = []
    monkeypatch.setattr(
        text_window,
        "show_listener",
        lambda title, headings, lines, w, h: (
            built_tw.append(TextWindow(title, headings, lines, w, h)) or built_tw[-1]
        ),
    )
    csv_path = tmp_path / "measures.csv"
    csv_path.write_text("Area,Mean\n10,25.5\n", encoding="utf-8")
    assert opener.get_file_type(csv_path) == opener.TABLE
    assert opener.open_image(csv_path) is None
    assert opener.open_temp_image(str(tmp_path), "measures.csv") is None
    assert opener.open(str(csv_path)) is None
    assert len(built_tw) == 1
    assert built_tw[0].title == "measures.csv"
    built_tw[0].close()

    # 4. JAVA_OR_TEXT (.txt -> openTextImage in open_image, Editor in open; .py -> None in open_image)
    opened_editors: list[Editor] = []
    monkeypatch.setattr(
        editor,
        "show_listener",
        lambda r, c, fs, opts: (opened_editors.append(Editor(r, c, fs, opts)) or opened_editors[-1]),
    )
    txt_img_path = tmp_path / "matrix.txt"
    txt_img_path.write_text("1 2 3\n4 5 6\n", encoding="utf-8")
    assert opener.get_file_type(txt_img_path) == opener.JAVA_OR_TEXT
    txt_imp = opener.open_image(txt_img_path)
    assert txt_imp is not None
    assert txt_imp.image_type == GRAY32
    assert np.array_equal(txt_imp.plane(), np.array([[1, 2, 3], [4, 5, 6]], dtype=np.float32))
    assert opener.open(str(txt_img_path)) is None
    assert len(opened_editors) == 1 and opened_editors[0].get_title() == "matrix.txt"

    py_path = tmp_path / "script.py"
    py_path.write_text("x = 1\n", encoding="utf-8")
    assert opener.get_file_type(py_path) == opener.JAVA_OR_TEXT
    assert opener.open_image(py_path) is None
    assert opener.open_temp_image(str(tmp_path), "script.py") is None
    assert opener.open(str(py_path)) is None
    assert len(opened_editors) == 2 and opened_editors[1].get_title() == "script.py"

    # 5. TEXT: open_image & open_temp_image return None unless claimed; open opens Editor
    notes_path = tmp_path / "notes"
    notes_path.write_text("hello plain text\n", encoding="utf-8")
    assert opener.get_file_type(notes_path) == opener.TEXT
    assert opener.open_image(notes_path) is None
    assert opener.open_temp_image(str(tmp_path), "notes") is None
    assert opener.open(str(notes_path)) is None
    assert len(opened_editors) == 3 and opened_editors[2].get_title() == "notes"
    for ed in opened_editors:
        ed.close()


def test_refuse_compression_jpeg_still_refuses_cleanly() -> None:
    with pytest.raises(NotTranscribed, match="TIFF compression 7"):
        opener.refuse_compression(opener.TIFF_JPEG, 1)

    jpeg_tif = WAYFINDER / "tiff-specimens" / "compr" / "jpeg.tif"
    if jpeg_tif.exists():
        with pytest.raises(opener.NotTranscribed, match="TIFF compression 7"):
            opener.open_image(jpeg_tif)
