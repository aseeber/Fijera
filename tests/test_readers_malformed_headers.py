"""Zero-Qt malformed-header and big-endian contracts for the NIfTI-1 and MRC readers."""
from __future__ import annotations

import struct
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import readers


def _nifti_header(
    dims=(3, 2, 1),
    datatype=2,
    endian="<",
    sizeof=348,
    magic=b"n+1\x00",
    vox_offset=352.0,
    ndim=None,
) -> bytes:
    hdr = bytearray(348)
    struct.pack_into(f"{endian}i", hdr, 0, sizeof)
    d = [len(dims) if ndim is None else ndim, *dims] + [1] * (7 - len(dims))
    struct.pack_into(f"{endian}8h", hdr, 40, *d[:8])
    struct.pack_into(f"{endian}h", hdr, 70, datatype)
    struct.pack_into(f"{endian}8f", hdr, 76, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)
    struct.pack_into(f"{endian}f", hdr, 108, vox_offset)
    hdr[344:348] = magic
    return bytes(hdr)


def _write_nii(tmp_path, hdr: bytes, payload: bytes, name="a.nii"):
    p = tmp_path / name
    p.write_bytes(hdr + b"\x00\x00\x00\x00" + payload)
    return p


def _mrc_header(nx=3, ny=2, nz=1, mode=1, endian="<", nsymbt=0, machst=None, map_magic=b"MAP ") -> bytes:
    hdr = bytearray(1024)
    struct.pack_into(f"{endian}4i", hdr, 0, nx, ny, nz, mode)
    struct.pack_into(f"{endian}3i", hdr, 28, 1, 1, 1)
    struct.pack_into(f"{endian}i", hdr, 92, nsymbt)
    hdr[208:212] = map_magic
    if machst is not None:
        hdr[212:216] = machst
    return bytes(hdr)


# ---------------------------------------------------------------- NIfTI


def test_nifti_header_shorter_than_348_refused():
    with pytest.raises(ValueError, match="shorter than 348"):
        readers._parse_nifti_header(b"\x00" * 347, "s.nii")


def test_nifti_wrong_sizeof_with_valid_dim_is_tolerated(tmp_path):
    # readers.py:577 falls back to little-endian when dim[0] is valid, whatever sizeof_hdr says.
    p = _write_nii(tmp_path, _nifti_header(sizeof=999), bytes(range(6)))
    imp = readers.open_nifti(p)
    assert (imp.width, imp.height) == (3, 2)


def test_nifti_wrong_sizeof_and_invalid_dim_refused():
    hdr = _nifti_header(sizeof=999, ndim=0)
    with pytest.raises(ValueError, match="invalid NIfTI-1 header"):
        readers._parse_nifti_header(hdr, "w.nii")


def test_nifti_unknown_magic_with_wrong_sizeof_refused():
    hdr = _nifti_header(sizeof=999, magic=b"xxxx")
    with pytest.raises(ValueError, match="unrecognized NIfTI-1 magic"):
        readers._parse_nifti_header(hdr, "m.nii")


def test_nifti_unsupported_datatype_refused():
    with pytest.raises(ValueError, match="unsupported NIfTI-1 datatype code 12345"):
        readers._parse_nifti_header(_nifti_header(datatype=12345), "d.nii")


@pytest.mark.parametrize("dims", [(0, 2, 1), (3, -2, 1)])
def test_nifti_non_positive_dim_refused(dims):
    with pytest.raises(ValueError, match="non-positive"):
        readers._parse_nifti_header(_nifti_header(dims=dims), "z.nii")


def test_nifti_truncated_payload_refused(tmp_path):
    p = _write_nii(tmp_path, _nifti_header(dims=(3, 2, 1)), b"\x01\x02\x03")
    with pytest.raises(ValueError, match="truncated NIfTI-1 pixel payload"):
        readers.open_nifti(p)


def test_nifti_eof_before_vox_offset_refused(tmp_path):
    p = tmp_path / "e.nii"
    p.write_bytes(_nifti_header(vox_offset=400.0))
    with pytest.raises(ValueError, match="unexpected EOF"):
        readers.open_nifti(p)


def test_nifti_big_endian_round_trip(tmp_path):
    vals = np.array([[1, 2, 3], [400, 500, 600]], dtype=">i2")
    p = _write_nii(tmp_path, _nifti_header(dims=(3, 2), datatype=4, endian=">"), vals.tobytes())
    imp = readers.open_nifti(p)
    assert (imp.width, imp.height) == (3, 2)
    assert np.asarray(imp.plane()).tolist() == vals.tolist()


def test_nifti_big_endian_header_parse():
    meta = readers._parse_nifti_header(_nifti_header(dims=(3, 2), datatype=4, endian=">"), "b.nii")
    assert meta["endian"] == ">"
    assert meta["np_shape"] == [2, 3]
    assert meta["dtype"] == np.dtype(">i2")


def test_nifti_pair_missing_img_refused(tmp_path):
    p = tmp_path / "pair.hdr"
    p.write_bytes(_nifti_header(magic=b"ni1\x00"))
    with pytest.raises(FileNotFoundError, match=r"missing companion \.img"):
        readers.open_nifti(p)


def test_nifti_pair_truncated_img_refused(tmp_path):
    p = tmp_path / "pair.hdr"
    p.write_bytes(_nifti_header(magic=b"ni1\x00"))
    (tmp_path / "pair.img").write_bytes(b"\x01\x02")
    with pytest.raises(ValueError, match="truncated NIfTI-1 pixel payload"):
        readers.open_nifti(p)


def test_nifti_pair_valid_img_reads(tmp_path):
    p = tmp_path / "pair.hdr"
    p.write_bytes(_nifti_header(magic=b"ni1\x00"))
    (tmp_path / "pair.img").write_bytes(bytes([9, 8, 7, 6, 5, 4]))
    imp = readers.open_nifti(p)
    assert np.asarray(imp.plane()).ravel().tolist() == [9, 8, 7, 6, 5, 4]


# ---------------------------------------------------------------- MRC


def test_mrc_header_shorter_than_1024_refused():
    with pytest.raises(ValueError, match="shorter than 1024"):
        readers._parse_mrc_header(b"\x00" * 1023, "s.mrc")


@pytest.mark.parametrize("dims", [(0, 2, 1), (3, -2, 1), (3, 2, 0)])
def test_mrc_non_positive_dims_refused(dims):
    with pytest.raises(ValueError, match="invalid MRC2014"):
        readers._parse_mrc_header(_mrc_header(*dims), "z.mrc")


def test_mrc_unknown_mode_refused():
    with pytest.raises(ValueError, match="mode=3"):
        readers._parse_mrc_header(_mrc_header(mode=3), "m.mrc")


def test_mrc_negative_nsymbt_refused():
    with pytest.raises(ValueError, match="invalid MRC2014"):
        readers._parse_mrc_header(_mrc_header(nsymbt=-1), "n.mrc")


def test_mrc_nsymbt_skipped_before_payload(tmp_path):
    vals = np.arange(6, dtype="<i2")
    p = tmp_path / "sym.mrc"
    p.write_bytes(_mrc_header(nsymbt=8) + b"\xff" * 8 + vals.tobytes())
    imp = readers.open_mrc(p)
    assert np.asarray(imp.plane()).ravel().tolist() == list(range(6))


def test_mrc_truncated_payload_refused(tmp_path):
    p = tmp_path / "t.mrc"
    p.write_bytes(_mrc_header() + b"\x00\x01")
    with pytest.raises(ValueError, match="truncated MRC pixel payload"):
        readers.open_mrc(p)


def test_mrc_big_endian_with_machst(tmp_path):
    vals = np.arange(6, dtype=">i2")
    p = tmp_path / "be.mrc"
    p.write_bytes(_mrc_header(endian=">", machst=b"\x11\x11\x00\x00") + vals.tobytes())
    meta = readers._parse_mrc_header(p.read_bytes()[:1024], "be.mrc")
    assert meta["endian"] == ">"
    imp = readers.open_mrc(p)
    assert (imp.width, imp.height) == (3, 2)
    assert np.asarray(imp.plane()).ravel().tolist() == list(range(6))


def test_mrc_big_endian_fallback_without_machst(tmp_path):
    # No machst stamp: little-endian is tried first, fails validation, big-endian is chosen.
    vals = np.arange(6, dtype=">i2")
    p = tmp_path / "be2.mrc"
    p.write_bytes(_mrc_header(endian=">", machst=b"\x00\x00\x00\x00") + vals.tobytes())
    assert readers._parse_mrc_header(p.read_bytes()[:1024], "be2.mrc")["endian"] == ">"
    assert np.asarray(readers.open_mrc(p).plane()).ravel().tolist() == list(range(6))


def test_mrc_missing_map_magic_is_accepted(tmp_path):
    # The reader never checks bytes 208-212 for "MAP " (readers.py:736-786), so a header
    # without it opens fine.
    vals = np.arange(6, dtype="<i2")
    p = tmp_path / "nomap.mrc"
    p.write_bytes(_mrc_header(map_magic=b"\x00\x00\x00\x00") + vals.tobytes())
    imp = readers.open_mrc(p)
    assert np.asarray(imp.plane()).ravel().tolist() == list(range(6))


def test_readers_import_without_qt():
    # tests/conftest.py imports PySide6 into this process, so check in a fresh interpreter.
    code = "import sys; import pyfiji.ext.readers; sys.exit('PySide6' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
