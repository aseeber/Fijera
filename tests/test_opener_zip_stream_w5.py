"""First local entry and error routing in Opener.java:1029-1066."""

import io
import struct
import zipfile

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import opener, roi_encoder, roi_manager
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.roi import Roi


@pytest.fixture
def path(tmp_path):
    IJ.logs.clear()
    IJ.redirect_error_messages(True)
    yield tmp_path / "sample.zip"
    IJ.redirect_error_messages(False)
    IJ.logs.clear()


def _tiff():
    buf = io.BytesIO()
    tifffile.imwrite(buf, np.full((4, 5), 77, np.uint8), imagej=True)
    return buf.getvalue()


class _Unseekable(io.BytesIO):
    # Make ZipFile write the sizes and CRC in a trailing data descriptor.
    def seek(self, *args):
        raise io.UnsupportedOperation("seek")


def _local_tiff(compression=zipfile.ZIP_STORED, *, descriptor=False, zip64=False):
    buf = _Unseekable() if descriptor else io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as archive:
        with archive.open("first.tif", "w", force_zip64=zip64) as entry:
            entry.write(_tiff())
    return buf.getvalue()[:archive.start_dir]


def _assert_silent(path):
    assert opener.open_zip(path) is None
    assert IJ.last_error_message is None
    assert IJ.logs == []
    assert IJ.redirecting_error_messages()


def _assert_corrupt(path):
    assert opener.open_zip(path) is None
    assert IJ.last_error_message
    assert IJ.logs == [f"Opener: {IJ.last_error_message}"]
    assert not IJ.redirecting_error_messages()


@pytest.mark.parametrize("raw", [
    b"", b"P", b"PK", b"PK\x03", b"not-a-valid-zip-archive", b"x" * 64,
])
def test_no_first_local_header(path, raw):
    path.write_bytes(raw)
    _assert_silent(path)


def test_empty_archive(path):
    with zipfile.ZipFile(path, "w"):
        pass
    _assert_silent(path)


def test_does_not_scan_past_a_prefix_for_an_archive(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("first.tif", _tiff())
    path.write_bytes(b"prefix" + path.read_bytes())
    _assert_silent(path)


@pytest.mark.parametrize("length", range(4, 30))
def test_truncated_fixed_header(path, length):
    path.write_bytes(b"PK\x03\x04" + bytes(length - 4))
    _assert_corrupt(path)


@pytest.mark.parametrize("length", [30, 38, 39, 58])
def test_truncated_name_or_extra(path, length):
    # 30 fixed bytes, 9 filename bytes, 20 bytes of ZIP64 extra data.
    path.write_bytes(_local_tiff(zip64=True)[:length])
    _assert_corrupt(path)


@pytest.mark.parametrize("compression, descriptor, zip64", [
    (zipfile.ZIP_STORED, False, False),
    (zipfile.ZIP_STORED, False, True),
    (zipfile.ZIP_DEFLATED, False, False),
    (zipfile.ZIP_DEFLATED, True, False),
    (zipfile.ZIP_DEFLATED, True, True),
])
def test_tiff_without_central_directory(path, compression, descriptor, zip64):
    path.write_bytes(_local_tiff(compression, descriptor=descriptor, zip64=zip64))
    imp = opener.open_zip(path)
    assert imp is not None, IJ.last_error_message
    assert imp.title == "first.tif"
    assert imp.original_file_info().file_name == path.name
    np.testing.assert_array_equal(imp.plane(), np.full((4, 5), 77, np.uint8))
    assert IJ.last_error_message is None


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_truncated_payload(path, compression):
    path.write_bytes(_local_tiff(compression)[:-1])
    _assert_corrupt(path)


def test_truncated_descriptor(path):
    path.write_bytes(_local_tiff(zipfile.ZIP_DEFLATED, descriptor=True)[:-1])
    _assert_corrupt(path)


def test_invalid_deflate_stream(path):
    raw = bytearray(_local_tiff(zipfile.ZIP_DEFLATED))
    raw[30 + len("first.tif")] |= 0b110  # reserved deflate block type
    path.write_bytes(raw)
    _assert_corrupt(path)


def test_bad_crc_with_intact_directory(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("first.tif", _tiff())
    raw = bytearray(path.read_bytes())
    raw[archive.start_dir - 1] ^= 1
    path.write_bytes(raw)
    _assert_corrupt(path)


def test_valid_dicom(path):
    # Explicit VR little endian, single 2x2 grayscale frame.
    data = bytearray(bytes(128) + b"DICM")
    data += struct.pack("<HH2sH", 2, 0x10, b"UI", 20) + b"1.2.840.10008.1.2.1\0"
    for tag, value in [(2, 1), (0x10, 2), (0x11, 2), (0x100, 8), (0x101, 8),
                       (0x102, 7), (0x103, 0)]:
        data += struct.pack("<HH2sHH", 0x28, tag, b"US", 2, value)
    data += struct.pack("<HH2sHI", 0x7FE0, 0x10, b"OB", 0, 4) + bytes(range(4))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("scan.dcm", data)
    imp = opener.open_zip(path)
    assert imp.title == "scan.dcm"
    np.testing.assert_array_equal(imp.plane(), [[0, 1], [2, 3]])
    assert imp.original_file_info().file_name == path.name


def test_roi_routes_to_manager(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("box.roi", roi_encoder.save_as_byte_array(Roi(1, 2, 3, 4)))
    roi_manager.reset_statics()
    try:
        assert opener.open_zip(path) is None
        assert roi_manager.get_instance().rois[0].bounds_rect() == (1, 2, 3, 4)
    finally:
        roi_manager.reset_statics()


@pytest.mark.parametrize("silent", [True, False])
def test_unsupported_first_member(path, silent):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("notes.txt", b"hello")
        archive.writestr("second.tif", _tiff())
    assert opener.open_zip(path, silent_mode=silent) is None
    msg = f"This ZIP archive does not contain a TIFF or DICOM file, or ROIs:\n   {path}"
    assert IJ.logs == [msg if silent else f"Opener: {msg}"]
    assert IJ.last_error_message == (None if silent else msg)
