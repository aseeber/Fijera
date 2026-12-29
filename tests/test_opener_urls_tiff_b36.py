"""Behavioral tests for Brief B36-1 (`Opener` URLs, Exif orientation, ImageIO 16-bit composite, RGB48 & shaped TIFF)."""
from __future__ import annotations

import io
import pathlib
import struct
import zipfile

import numpy as np
import pytest
import tifffile
from PIL import Image, ImageOps

from pyfiji.ij1 import composite_image, editor, image_plus, macro, opener
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor

SPEC_DIR = pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder" / "jdk-specimens"


@pytest.fixture(autouse=True)
def _clean_state(app):
    saved_editor = editor.show_listener
    saved_img = image_plus.show_listener
    WindowManager.reset()
    editor.reset()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()
    yield
    editor.show_listener = saved_editor
    image_plus.show_listener = saved_img
    WindowManager.reset()
    editor.reset()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()


@pytest.fixture
def editors(app):
    opened: list[Editor] = []

    def on_editor(rows, columns, font_size, options):
        win = Editor(rows, columns, font_size, options)
        opened.append(win)
        return win

    editor.show_listener = on_editor
    try:
        yield opened
    finally:
        for win in opened:
            win.close()
        editor.show_listener = None
        WindowManager.reset()


# ---------------------------------------------------------------------------
# Helpers: PNG, DICOM, ZIP, and JPEG+Exif builders
# ---------------------------------------------------------------------------

def _png_bytes(arr: np.ndarray, *, palette: list[int] | None = None,
               transparency: int | None = None) -> bytes:
    im = Image.fromarray(arr)
    if palette is not None:
        im = im.convert("P")
        im.putpalette(palette)
    buf = io.BytesIO()
    kw = {}
    if transparency is not None:
        kw["transparency"] = transparency
    im.save(buf, format="PNG", **kw)
    return buf.getvalue()


def _dicom_bytes(pixels: np.ndarray, *, instance_num: int = 1, series_num: int = 1) -> bytes:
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
    body += elem_str(0x0020, 0x0011, b"IS", str(series_num))
    body += elem_str(0x0020, 0x0013, b"IS", str(instance_num))
    body += elem_us(0x0028, 0x0002, 1)
    body += elem_str(0x0028, 0x0004, b"CS", "MONOCHROME2")
    body += elem_us(0x0028, 0x0010, h)
    body += elem_us(0x0028, 0x0011, w)
    body += elem_us(0x0028, 0x0100, bits)
    body += elem_us(0x0028, 0x0101, bits)
    body += elem_us(0x0028, 0x0102, bits - 1)
    body += elem_us(0x0028, 0x0103, 0)
    raw_px = pixels.astype("<u2" if bits == 16 else np.uint8).tobytes()
    body += struct.pack("<HH2sHI", 0x7FE0, 0x0010, b"OW" if bits == 16 else b"OB", 0, len(raw_px))
    body += raw_px
    return b"\x00" * 128 + b"DICM" + bytes(body)


def _jpeg_with_exif_orientation(arr: np.ndarray, orientation: int, endian: str = "<") -> bytes:
    """Encode a JPEG and inject an APP1/Exif IFD0 Orientation (0x0112) segment."""
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=98, subsampling=0)
    raw = buf.getvalue()
    assert raw[:2] == b"\xff\xd8"

    tiff_hdr = b"II" if endian == "<" else b"MM"
    tiff_hdr += struct.pack(endian + "HI", 42, 8)
    ifd0 = struct.pack(endian + "H", 1)
    ifd0 += struct.pack(endian + "HHIH2x", 0x0112, 3, 1, orientation)
    ifd0 += struct.pack(endian + "I", 0)
    payload = b"Exif\x00\x00" + tiff_hdr + ifd0
    app1 = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    return raw[:2] + app1 + raw[2:]


def _zip_with_reversed_cd(first_name: str, first_bytes: bytes,
                          second_name: str, second_bytes: bytes) -> bytes:
    """Build a valid ZIP where local-header (archive) order != central-directory order."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(first_name, first_bytes)
        zf.writestr(second_name, second_bytes)
    data = bytearray(buf.getvalue())

    eocd_off = data.rfind(b"PK\x05\x06")
    assert eocd_off != -1
    cd_size, cd_offset = struct.unpack_from("<II", data, eocd_off + 12)
    cd = bytes(data[cd_offset:cd_offset + cd_size])

    # Split the two central directory records (signature PK\x01\x02) and swap them.
    second_cd = cd.find(b"PK\x01\x02", 4)
    assert second_cd != -1
    swapped_cd = cd[second_cd:] + cd[:second_cd]
    data[cd_offset:cd_offset + cd_size] = swapped_cd
    return bytes(data)


# ---------------------------------------------------------------------------
# 1. open_png_using_url (Opener.java:679-696)
# ---------------------------------------------------------------------------

def test_open_png_using_url_returns_none_for_null():
    assert opener.open_png_using_url("x.png", None) is None


def test_open_png_using_url_decodes_rgb_gray8_gray16_and_indexed_without_composite(served_urls):
    rgb = np.array([[[10, 20, 30], [40, 50, 60]],
                    [[70, 80, 90], [100, 110, 120]]], dtype=np.uint8)
    served_urls["http://example.com/a.png?w=1"] = _png_bytes(rgb)
    imp_rgb = opener.open_url("http://example.com/a.png?w=1")
    assert imp_rgb is not None
    assert imp_rgb.title == "a.png"
    assert imp_rgb.image_type == COLOR_RGB
    assert imp_rgb.file_info is None

    g8 = np.array([[1, 2], [3, 4]], dtype=np.uint8)
    served_urls["http://example.com/g8.png"] = _png_bytes(g8)
    imp_g8 = opener.open_url("http://example.com/g8.png")
    assert imp_g8 is not None and imp_g8.image_type == GRAY8
    assert np.array_equal(imp_g8.plane(), g8)

    g16 = np.array([[100, 2000], [30000, 65000]], dtype=np.uint16)
    served_urls["http://example.com/g16.png"] = _png_bytes(g16)
    imp_g16 = opener.open_url("http://example.com/g16.png")
    assert imp_g16 is not None and imp_g16.image_type == GRAY16
    assert np.array_equal(imp_g16.plane(), g16)

    # Indexed PNG with tRNS stays GRAY8 + palette in openPngUsingURL (no white composite).
    pal = [i for i in range(256) for _ in range(3)]
    idx = np.array([[0, 1], [2, 3]], dtype=np.uint8)
    served_urls["http://example.com/trns.png"] = _png_bytes(idx, palette=pal, transparency=0)
    imp_trns = opener.open_url("http://example.com/trns.png")
    assert imp_trns is not None and imp_trns.image_type == GRAY8
    assert imp_trns.file_info is None


def test_open_png_using_url_error_branches_and_interlaced_png(monkeypatch):
    def raise_fnf(_url):
        raise FileNotFoundError("not found")

    monkeypatch.setattr(opener, "url_bytes", raise_fnf)
    IJ.logs.clear()
    assert opener.open_png_using_url("missing.png", "http://x/missing.png") is None
    assert any("Open PNG Using URL" in line for line in IJ.logs)

    def raise_io(_url):
        raise OSError("socket reset")

    monkeypatch.setattr(opener, "url_bytes", raise_io)
    IJ.logs.clear()
    assert opener.open_png_using_url("err.png", "http://x/err.png") is None
    assert any("socket reset" in line for line in IJ.logs)

    monkeypatch.setattr(opener, "url_bytes", lambda _u: (SPEC_DIR / "w-il-g8.png").read_bytes())
    imp_il = opener.open_url("http://x/adam7.png")
    assert imp_il is not None and (imp_il.width, imp_il.height) == (7, 5)

    monkeypatch.setattr(opener, "url_bytes", lambda _u: (SPEC_DIR / "w-rgba16.png").read_bytes())
    imp_rgba16 = opener.open_url("http://x/rgba16.png")
    # Opener.openPngUsingURL skips openUsingImageIO's white-composite step (Opener.java:685-693),
    # so ImagePlus.setImage splits the 4-band TYPE_CUSTOM ushort raster into 4 16-bit slices.
    assert imp_rgba16 is not None and imp_rgba16.image_type == GRAY16
    assert (imp_rgba16.width, imp_rgba16.height, imp_rgba16.stack_size()) == (7, 5, 4)


# ---------------------------------------------------------------------------
# 2. open_url: openZipUsingUrl, openDicomStack, DICOM arm, content-type sniff
# ---------------------------------------------------------------------------

def test_open_zip_using_url_uses_archive_order_not_central_directory(served_urls):
    tif1_buf = io.BytesIO()
    tifffile.imwrite(tif1_buf, np.full((3, 4), 11, dtype=np.uint8))
    tif2_buf = io.BytesIO()
    tifffile.imwrite(tif2_buf, np.full((3, 4), 99, dtype=np.uint8))

    zbytes = _zip_with_reversed_cd("first.tif", tif1_buf.getvalue(),
                                   "second.tif", tif2_buf.getvalue())
    # Confirm central directory really put second.tif first while archive order puts first.tif first.
    with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
        assert [i.filename for i in zf.infolist()] == ["second.tif", "first.tif"]

    url = "http://example.com/archive_order.zip"
    served_urls[url] = zbytes
    imp = opener.open_url(url)
    assert imp is not None
    assert imp.title == "first.tif"
    assert int(imp.plane()[0, 0]) == 11


def test_open_zip_using_url_empty_and_unsupported_entry(served_urls):
    empty_buf = io.BytesIO()
    with zipfile.ZipFile(empty_buf, "w"):
        pass
    served_urls["http://example.com/empty.zip"] = empty_buf.getvalue()
    assert opener.open_url("http://example.com/empty.zip") is None

    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w") as zf:
        zf.writestr("readme.txt", b"hello")
    served_urls["http://example.com/bad.zip"] = bad_buf.getvalue()
    IJ.logs.clear()
    assert opener.open_url("http://example.com/bad.zip") is None
    assert any("Open URL" in line and "readme.txt" in line for line in IJ.logs)


def test_open_zip_using_url_dicom_stack_multi_and_single_entry(served_urls):
    d1 = _dicom_bytes(np.full((4, 5), 10, dtype=np.uint8), instance_num=1)
    d2 = _dicom_bytes(np.full((4, 5), 20, dtype=np.uint8), instance_num=2)
    d3 = _dicom_bytes(np.full((4, 5), 30, dtype=np.uint8), instance_num=3)

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("slice1.dcm", d1)
        zf.writestr("notes.txt", b"skip me")
        zf.writestr("slice2.dcm", d2)
        zf.writestr("slice3.dcm", d3)

    url = "http://example.com/series.zip"
    served_urls[url] = zbuf.getvalue()
    imp = opener.open_url(url)
    assert imp is not None
    assert imp.stack_size() == 3
    assert imp.dimensions() == (5, 4, 1, 3, 1)
    assert int(imp.planes.plane(0, 0, 0)[0, 0]) == 10
    assert int(imp.planes.plane(0, 1, 0)[0, 0]) == 20
    assert int(imp.planes.plane(0, 2, 0)[0, 0]) == 30
    assert imp.slice_label(1).startswith("slice1.dcm\n")
    assert imp.slice_label(2).startswith("slice2.dcm\n")
    assert imp.slice_label(3).startswith("slice3.dcm\n")

    # Single .dcm inside a zip
    z1 = io.BytesIO()
    with zipfile.ZipFile(z1, "w") as zf:
        zf.writestr("only.dcm", d1)
    served_urls["http://example.com/one_dcm.zip"] = z1.getvalue()
    imp1 = opener.open_url("http://example.com/one_dcm.zip")
    assert imp1 is not None and imp1.stack_size() == 1
    assert imp1.has_stack is True
    assert imp1.slice_label(1).startswith("only.dcm\n")


def test_open_url_dicom_arm_dcm_and_ima(served_urls):
    dcm = _dicom_bytes(np.full((4, 6), 42, dtype=np.uint16))
    for ext in ("dcm", "ima"):
        url = f"http://example.com/scan.{ext}"
        served_urls[url] = dcm
        imp = opener.open_url(url)
        assert imp is not None
        assert imp.title == f"scan.{ext}"
        assert imp.dimensions() == (6, 4, 1, 1, 1)
        assert int(imp.plane()[0, 0]) == 42

    served_urls["http://example.com/broken.dcm"] = b"not a dicom"
    IJ.logs.clear()
    assert opener.open_url("http://example.com/broken.dcm") is None


def test_open_url_content_type_sniff_dispatches_tiff_jpeg_gif_png_text_and_keeps_refusal(
        served_urls, editors, tmp_path, monkeypatch):
    # TIFF via .tiff extension (not matched at :455, lands in content-type sniff :467-475)
    tif_buf = io.BytesIO()
    tifffile.imwrite(tif_buf, np.full((3, 4), 77, dtype=np.uint8))
    served_urls["http://example.com/image.tiff"] = tif_buf.getvalue()
    imp_tif = opener.open_url("http://example.com/image.tiff")
    assert imp_tif is not None and imp_tif.title == "image.tiff"
    assert int(imp_tif.plane()[0, 0]) == 77

    # GIF with query string (no .gif? arm at :460 -> lands in sniff)
    gif_buf = io.BytesIO()
    Image.fromarray(np.arange(256, dtype=np.uint8).reshape(16, 16), mode="L").save(
        gif_buf, format="GIF")
    served_urls["http://example.com/anim.gif?w=1"] = gif_buf.getvalue()
    imp_gif = opener.open_url("http://example.com/anim.gif?w=1")
    assert imp_gif is not None and (imp_gif.width, imp_gif.height) == (16, 16)

    # PNG via extensionless URL + explicit content-type
    png_bytes = _png_bytes(np.full((2, 3, 3), 128, dtype=np.uint8))
    served_urls["http://example.com/png_endpoint"] = png_bytes
    imp_png = opener.open_url("http://example.com/png_endpoint")
    assert imp_png is not None and imp_png.image_type == COLOR_RGB

    # JPEG via explicit content-type
    jpg_buf = io.BytesIO()
    Image.fromarray(np.full((2, 3, 3), 64, dtype=np.uint8)).save(jpg_buf, format="JPEG")
    served_urls["http://example.com/jpg_endpoint"] = jpg_buf.getvalue()
    imp_jpg = opener.open_url("http://example.com/jpg_endpoint")
    assert imp_jpg is not None and (imp_jpg.width, imp_jpg.height) == (3, 2)

    # Text via content-type sniff -> openTextURL -> Editor
    monkeypatch.setattr(IJ, "open_url_as_string", lambda _u: "hello world\n")
    served_urls["http://example.com/readme.custom"] = b"hello world\n"
    assert opener.open_url("http://example.com/readme.custom") is None
    assert len(editors) == 1
    assert editors[0].get_title() == "readme.custom"
    assert editors[0].get_text() == "hello world\n"

    # .db returns None without raising (:567-571)
    monkeypatch.setattr(opener, "url_content_type", lambda _u: "application/octet-stream")
    assert opener.open_url("http://example.com/Thumbs.db") is None

    # Unknown plugin/type without extra reader match returns None cleanly after B37-4 HandleExtraFileTypes.
    IJ.logs.clear()
    served_urls["http://example.com/mystery.xyz"] = b"\x00\x01\x02\x03"
    assert opener.open_url("http://example.com/mystery.xyz") is None
    assert IJ.logs == []


def test_open_url_real_file_uri_sniffs_content_type(tmp_path):
    """Real file:// URL without mocking url_bytes sniffs content type and opens TIFF."""
    local_tif = tmp_path / "local.tiff"
    tifffile.imwrite(local_tif, np.full((2, 3), 55, dtype=np.uint8))
    imp_local = opener.open_url(local_tif.as_uri())
    assert imp_local is not None and int(imp_local.plane()[0, 0]) == 55


# ---------------------------------------------------------------------------
# 3. Opener.openTextURL (Opener.java:89, :542-562)
# ---------------------------------------------------------------------------

def test_open_text_url_opens_in_editor_with_ij1_title_and_size(editors, monkeypatch):
    monkeypatch.setattr(IJ, "open_url_as_string", lambda _u: "print('hi')\n")
    IJ.statuses.clear()

    assert opener.open("http://example.com/scripts/my%20macro.ijm") is None
    assert len(editors) == 1
    ed = editors[0]
    assert ed.get_title() == "my macro.ijm"
    assert ed.get_text() == "print('hi')\n"
    assert (ed.width(), ed.height()) == (600, 300)
    assert IJ.statuses[-1] == ""

    # Trailing slash strips to parent path segment
    assert opener.open("http://example.com/docs/") is None
    assert editors[1].get_title() == "example.com/docs"


def test_open_text_url_error_and_pdf_zip_guards(editors, monkeypatch):
    monkeypatch.setattr(IJ, "open_url_as_string", lambda _u: "<Error: 404>")
    IJ.logs.clear()
    opener.open_text_url("http://example.com/missing.txt")
    assert editors == []
    assert any("Open Text URL" in line and "<Error: 404>" in line for line in IJ.logs)

    called = []
    monkeypatch.setattr(IJ, "open_url_as_string", lambda u: called.append(u) or "x")
    opener.open_text_url("http://example.com/doc.pdf")
    opener.open_text_url("http://example.com/arch.zip")
    assert called == [] and editors == []


# ---------------------------------------------------------------------------
# 4. JPEG Exif Orientation tag 0x0112 (orientations 1..8)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("orientation", [1, 2, 3, 4, 5, 6, 7, 8])
def test_open_jpeg_or_gif_applies_exif_orientation(tmp_path, orientation, endian):
    assert not hasattr(opener, "_refuse_exif_rotation")
    # Distinct RGB quadrants in a 6x4 (H=4, W=6) non-square image so every symmetry is distinct.
    img = np.zeros((4, 6, 3), dtype=np.uint8)
    img[:2, :3] = (240, 20, 20)
    img[:2, 3:] = (20, 240, 20)
    img[2:, :3] = (20, 20, 240)
    img[2:, 3:] = (240, 240, 20)

    raw = _jpeg_with_exif_orientation(img, orientation, endian=endian)
    p = tmp_path / f"orient_{orientation}.jpg"
    p.write_bytes(raw)

    imp = opener.open_jpeg_or_gif(str(tmp_path), p.name)
    assert imp is not None

    expected = np.asarray(ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB"))
    eh, ew, _ = expected.shape
    assert (imp.width, imp.height) == (ew, eh)

    packed = imp.plane()
    r = ((packed >> 16) & 0xFF).astype(np.uint8)
    g = ((packed >> 8) & 0xFF).astype(np.uint8)
    b = (packed & 0xFF).astype(np.uint8)
    got = np.stack([r, g, b], axis=-1)
    assert np.array_equal(got, expected)


# ---------------------------------------------------------------------------
# 5. open_using_image_io 16-bit multi-slice -> CompositeImage (Opener.java:770-771)
# ---------------------------------------------------------------------------

def test_rgb16_png_opens_as_composite_on_disk_and_z_stack_over_url(served_urls):
    path = SPEC_DIR / "w-rgb16.png"
    disk = opener.open_image(path)
    assert disk.dimensions() == (7, 5, 3, 1, 1)
    assert disk.composite and disk.display_mode == composite_image.COMPOSITE
    assert disk.file_info.file_format == opener.FORMAT_IMAGEIO

    url = "http://example.com/w-rgb16.png"
    served_urls[url] = path.read_bytes()
    remote = opener.open_url(url)
    assert remote.dimensions() == (7, 5, 1, 3, 1)
    assert not remote.composite and remote.file_info is None
    assert disk.image_type == remote.image_type == GRAY16
    assert disk.bit_depth() == remote.bit_depth() == 16

    # jdk-decoders-w1.tsv:15 measures slice 1. Rebuild all three from
    # tools/jdk_decoders.py::_w1_sample, including the low byte of each sample.
    y, x = np.indices((5, 7))
    for band in range(3):
        expected = ((3 * x + 5 * y + 7 * band) * (65535 // 7)).astype(np.uint16)
        np.testing.assert_array_equal(disk.planes.plane(0, 0, band), expected)
        np.testing.assert_array_equal(remote.planes.plane(0, band, 0), expected)


# ---------------------------------------------------------------------------
# 6. 4-sample 48-bit RGB, multi-page 48-bit RGB, and shaped single-page TIFFs
# ---------------------------------------------------------------------------

def test_rgb48_four_sample_adds_gray_channel_and_cmyk_inverts(tmp_path):
    arr = np.zeros((3, 4, 4), dtype=np.uint16)
    arr[..., 0] = 100
    arr[..., 1] = 200
    arr[..., 2] = 300
    arr[..., 3] = 400

    planes, labels = opener.rgb48_channels(arr, 4)
    assert planes.shape == (4, 3, 4)
    assert labels == ["Red", "Green", "Blue", "Gray"]

    p = tmp_path / "rgb48_4ch.tif"
    tifffile.imwrite(p, arr, photometric="rgb", extrasamples=["unspecified"])
    imp = opener.open_image(p)
    assert imp is not None
    assert imp.dimensions() == (4, 3, 4, 1, 1)
    assert imp.slice_labels == ["Red", "Green", "Blue", "Gray"]
    assert imp.composite is True
    assert imp.display_mode == composite_image.COMPOSITE
    assert int(imp.planes.plane(0, 0, 3)[0, 0]) == 400

    # Photometric=5 (SEPARATED / CMYK) with 4-sample 16-bit sets whiteIsZero and inverts.
    cmyk_arr = arr.copy()
    cmyk_arr[0, 0, :] = [100, 200, 300, 400]
    cmyk_arr[-1, -1, :] = [1000, 2000, 3000, 4000]
    cmyk_path = tmp_path / "cmyk16.tif"
    tifffile.imwrite(cmyk_path, cmyk_arr, photometric="separated")
    imp_cmyk = opener.open_image(cmyk_path)
    assert imp_cmyk is not None
    assert imp_cmyk.original_file_info().white_is_zero is True
    assert int(imp_cmyk.planes.plane(0, 0, 0)[0, 0]) == 1000
    assert int(imp_cmyk.planes.plane(0, 0, 0)[-1, -1]) == 100
    assert int(imp_cmyk.planes.plane(0, 0, 3)[0, 0]) == 4000
    assert int(imp_cmyk.planes.plane(0, 0, 3)[-1, -1]) == 400


def test_open_tiff_multipage_rgb48_reads_every_page_per_channel(tmp_path):
    p = tmp_path / "multipage_rgb48.tif"
    pages = []
    with tifffile.TiffWriter(p) as tw:
        for z in range(3):
            page = np.zeros((4, 5, 3), dtype=np.uint16)
            page[..., 0] = 100 + z
            page[..., 1] = 200 + z
            page[..., 2] = 300 + z
            pages.append(page)
            tw.write(page, photometric="rgb")

    imp = opener.open_image(p)
    assert imp is not None
    assert imp.dimensions() == (5, 4, 3, 3, 1)
    assert imp.bit_depth() == 16
    assert imp.composite is True
    assert imp.open_as_hyperstack is True
    for z in range(3):
        for c, base in enumerate((100, 200, 300)):
            assert int(imp.planes.plane(0, z, c)[0, 0]) == base + z


def test_open_tiff_shaped_and_planar_single_page_layouts(tmp_path):
    # Planar 8-bit RGB
    planar_rgb = np.zeros((3, 4, 5), dtype=np.uint8)
    planar_rgb[0] = 10
    planar_rgb[1] = 20
    planar_rgb[2] = 30
    p_rgb = tmp_path / "planar_rgb.tif"
    tifffile.imwrite(p_rgb, planar_rgb, photometric="rgb", planarconfig="separate")
    imp_rgb = opener.open_image(p_rgb)
    assert imp_rgb is not None and imp_rgb.image_type == COLOR_RGB
    assert imp_rgb.dimensions() == (5, 4, 1, 1, 1)
    assert (int(imp_rgb.plane()[0, 0]) & 0xFFFFFF) == ((10 << 16) | (20 << 8) | 30)

    # Planar 48-bit RGB
    planar_48 = np.zeros((3, 4, 5), dtype=np.uint16)
    planar_48[0] = 111
    planar_48[1] = 222
    planar_48[2] = 333
    p_48 = tmp_path / "planar_48.tif"
    tifffile.imwrite(p_48, planar_48, photometric="rgb", planarconfig="separate")
    imp_48 = opener.open_image(p_48)
    assert imp_48 is not None and imp_48.dimensions() == (5, 4, 3, 1, 1)
    assert imp_48.composite is True
    assert int(imp_48.planes.plane(0, 0, 2)[0, 0]) == 333

    # Shaped single-page 3-D and 4-D grayscale via _open_tiff (simulated single shaped page)
    shaped_3d = np.arange(2 * 4 * 5, dtype=np.uint16).reshape(2, 4, 5)
    p_dummy = tmp_path / "shaped3d.tif"
    tifffile.imwrite(p_dummy, shaped_3d[0])
    orig_read = opener.read_tiff_planes
    try:
        opener.read_tiff_planes = lambda *_a, **_kw: ([shaped_3d], opener.TiffHeader(file_type=opener.TYPE_GRAY16_UNSIGNED))
        imp_3d = opener.open_tiff(p_dummy)
        assert imp_3d.dimensions() == (5, 4, 1, 2, 1)
        assert np.array_equal(imp_3d.planes.plane(0, 1, 0), shaped_3d[1])

        shaped_4d_rgb = np.full((2, 4, 5, 3), 77, dtype=np.uint8)
        opener.read_tiff_planes = lambda *_a, **_kw: ([shaped_4d_rgb], opener.TiffHeader(file_type=opener.TYPE_RGB, samples_per_pixel=3))
        imp_4d_rgb = opener.open_tiff(p_dummy)
        assert imp_4d_rgb.image_type == COLOR_RGB
        assert imp_4d_rgb.dimensions() == (5, 4, 1, 2, 1)
    finally:
        opener.read_tiff_planes = orig_read


# ---------------------------------------------------------------------------
# 7. Truly invalid / unsupported ij1 error guards remain honest
# ---------------------------------------------------------------------------

def test_invalid_and_unsupported_ij1_guards_remain_honest(tmp_path):
    with pytest.raises(NotTranscribed, match="TIFF compression 7"):
        opener.refuse_compression(opener.TIFF_JPEG, 1)

    class _BadBitsPage:
        bitspersample = 24
        samplesperpixel = 1
        sampleformat = 1

    with pytest.raises(OSError, match="Unsupported BitsPerSample: 24"):
        opener._file_type(_BadBitsPage())

    # Construct a minimal uncompressed 4-bit TIFF (`BitsPerSample=4`) and verify
    # IJ1 parity across `read_tiff_planes`, `open_tiff`, `open_tiff_stream`, and `open_image`.
    bad_tif = tmp_path / "bad_4bit.tif"
    # Little-endian TIFF header -> IFD at offset 8 with 6 entries (width=2, length=2,
    # bits=4, compression=1, photometric=1, stripoffsets=86, rowsperstrip=2, stripbytecounts=2)
    entries = [
        (256, 4, 1, 2),   # ImageWidth
        (257, 4, 1, 2),   # ImageLength
        (258, 3, 1, 4),   # BitsPerSample = 4 (unsupported in IJ1)
        (259, 3, 1, 1),   # Compression = NONE
        (262, 3, 1, 1),   # Photometric = MINISBLACK
        (273, 4, 1, 86),  # StripOffsets
    ]
    ifd = bytearray(struct.pack("<H", len(entries)))
    for tag, typ, count, val in entries:
        ifd += struct.pack("<HHII", tag, typ, count, val)
    ifd += struct.pack("<I", 0)  # next IFD
    assert 8 + len(ifd) <= 86
    raw_bad = b"II*\x00" + struct.pack("<I", 8) + bytes(ifd)
    raw_bad = raw_bad.ljust(86, b"\x00") + b"\x00\x00"
    bad_tif.write_bytes(raw_bad)

    with pytest.raises(OSError, match="Unsupported BitsPerSample: 4"):
        opener.read_tiff_planes(bad_tif)

    IJ.get_error_message()
    assert opener.open_tiff(bad_tif, n=1) is None
    assert IJ.get_error_message() == "Unsupported BitsPerSample: 4"

    assert opener.open_tiff(bad_tif) is None
    assert IJ.get_error_message() == f"Unsupported format or file not found:\n{bad_tif}"

    assert opener.open_image(bad_tif) is None
    assert IJ.get_error_message() == f"Unsupported format or file not found:\n{bad_tif}"

    assert opener.open_tiff_stream(io.BytesIO(raw_bad), "bad_4bit.tif") is None
    assert IJ.get_error_message() == "Unsupported BitsPerSample: 4"

    roi_path = tmp_path / "x.roi"
    roi_path.write_bytes(b"Iout" + b"\x00" * 16)
    assert opener.open_image(roi_path) is None

    unk_path = tmp_path / "mystery.bin"
    unk_path.write_bytes(b"\x01\x02\x03\x04")
    assert opener.open_image(unk_path) is None

    # int16, int32/uint32 and bool are converted before `_image_type` sees them (W15.2,
    # `tests/test_tiff_numeric_w15.py`); what reaches it unconverted is still refused.
    with pytest.raises(NotTranscribed, match="float64"):
        opener._image_type(np.zeros((1, 4, 4), dtype=np.float64), "bad.tif")
    with pytest.raises(NotTranscribed, match="int64"):
        opener._image_type(np.zeros((1, 4, 4), dtype=np.int64), "bad.tif")
