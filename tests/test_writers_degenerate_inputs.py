"""Degenerate-input, NaN/Inf and anisotropic-calibration contracts for the NIfTI/MRC/NRRD writers.

Headers are parsed by hand (struct) so the checks do not lean on the readers.
"""

from __future__ import annotations

import gzip
import struct
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import writers
from pyfiji.ij1.calibration import Calibration


def _read_nifti(path):
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    dim = struct.unpack_from("<8h", raw, 40)
    code, _bitpix = struct.unpack_from("<hh", raw, 70)
    pixdim = struct.unpack_from("<8f", raw, 76)
    units = raw[123]
    dt = {2: "u1", 4: "<i2", 8: "<i4", 16: "<f4", 64: "<f8", 256: "i1", 512: "<u2"}[code]
    shape = tuple(reversed(dim[1 : 1 + dim[0]]))
    n = int(np.prod(shape)) if shape else 0
    data = np.frombuffer(raw, dtype=dt, count=n, offset=352).reshape(shape)
    return data, pixdim, units


def _read_mrc(path):
    raw = path.read_bytes()
    nx, ny, nz, mode = struct.unpack_from("<4i", raw, 0)
    cell = struct.unpack_from("<3f", raw, 40)
    dt = {0: "i1", 1: "<i2", 2: "<f4", 6: "<u2"}[mode]
    data = np.frombuffer(raw, dtype=dt, count=nx * ny * nz, offset=1024).reshape(nz, ny, nx)
    return data, cell, mode


def _read_nrrd(path):
    raw = path.read_bytes()
    head, _, body = raw.partition(b"\n\n")
    fields = {}
    for line in head.decode().splitlines()[1:]:
        k, _, v = line.partition(": ")
        fields[k] = v
    sizes = [int(s) for s in fields["sizes"].split()]
    dt = {"uint8": "u1", "int8": "i1", "uint16": "<u2", "float": "<f4", "double": "<f8"}[fields["type"]]
    if fields["encoding"] == "gzip":
        body = gzip.decompress(body)
    data = np.frombuffer(body, dtype=dt).reshape(tuple(reversed(sizes)))
    return data, fields


def test_no_qt_imported(tmp_path):
    # Fresh interpreter: other test modules may load Qt into the pytest process.
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import writers\n"
        "from pyfiji.ij1.calibration import Calibration\n"
        "writers.save_nifti(np.zeros((2, 2), np.uint8), sys.argv[1])\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path / "q.nii")], capture_output=True, text=True, check=False
    )
    assert res.returncode == 0, res.stderr


@pytest.mark.parametrize("shape", [(1, 1, 1), (1, 1), (1, 4), (3, 1)])
def test_singleton_round_trip_all_formats(tmp_path, shape):
    arr = (np.arange(int(np.prod(shape))) + 5).astype(np.uint16).reshape(shape)

    d, _pix, _u = _read_nifti(writers.save_nifti(arr, tmp_path / "a.nii"))
    assert d.shape == shape and np.array_equal(d, arr)

    d, _cell, mode = _read_mrc(writers.save_mrc(arr, tmp_path / "a.mrc"))
    assert mode == 6
    # MRC always stores 3D; a 2D image becomes a single plane.
    assert d.shape == ((1, *shape) if len(shape) == 2 else shape)
    assert np.array_equal(d.reshape(shape), arr)

    d, fields = _read_nrrd(writers.save_nrrd(arr, tmp_path / "a.nrrd"))
    assert int(fields["dimension"]) == len(shape)
    assert d.shape == shape and np.array_equal(d, arr)


def test_single_plane_imageplus_round_trip(tmp_path):
    arr = np.array([[7]], dtype=np.uint8)
    imp = api.from_numpy(arr, title="one")
    d, _p, _u = _read_nifti(writers.save_nifti(imp, tmp_path / "o.nii.gz"))
    assert d.shape == (1, 1) and d.dtype == np.uint8 and d[0, 0] == 7
    d, _c, mode = _read_mrc(writers.save_mrc(imp, tmp_path / "o.mrc"))
    assert mode == 6 and d.shape == (1, 1, 1) and d[0, 0, 0] == 7  # uint8 widened to uint16
    d, _f = _read_nrrd(writers.save_nrrd(imp, tmp_path / "o.nrrd"))
    assert d.shape == (1, 1) and d.dtype == np.uint8


_SPECIAL = np.array([[np.nan, np.inf], [-np.inf, 1.5]], dtype=np.float32)


def test_nan_inf_preserved_in_nifti_and_nrrd(tmp_path):
    d, _p, _u = _read_nifti(writers.save_nifti(_SPECIAL, tmp_path / "s.nii"))
    assert d.dtype == np.float32 and np.array_equal(d, _SPECIAL, equal_nan=True)
    d, _f = _read_nrrd(writers.save_nrrd(_SPECIAL, tmp_path / "s.nrrd"))
    assert np.array_equal(d, _SPECIAL, equal_nan=True)
    d, _f = _read_nrrd(writers.save_nrrd(_SPECIAL, tmp_path / "sz.nrrd", encoding="gzip"))
    assert np.array_equal(d, _SPECIAL, equal_nan=True)


def test_nan_inf_preserved_in_mrc_data_and_stats_ignore_nonfinite(tmp_path):
    p = writers.save_mrc(_SPECIAL, tmp_path / "s.mrc")
    d, _c, mode = _read_mrc(p)
    assert mode == 2 and np.array_equal(d[0], _SPECIAL, equal_nan=True)
    dmin, dmax, dmean = struct.unpack_from("<3f", p.read_bytes(), 76)
    # Only the one finite value contributes to the header statistics.
    assert (dmin, dmax, dmean) == (1.5, 1.5, 1.5)


def test_mrc_all_nonfinite_stats_are_zero(tmp_path):
    arr = np.full((2, 2), np.nan, dtype=np.float32)
    p = writers.save_mrc(arr, tmp_path / "n.mrc")
    assert struct.unpack_from("<3f", p.read_bytes(), 76) == (0.0, 0.0, 0.0)


def test_nifti_anisotropic_mm_and_unit_conversion(tmp_path):
    arr = np.zeros((2, 3, 4), dtype=np.uint8)

    def pix(unit, pw, ph, pd):
        cal = Calibration(pixel_width=pw, pixel_height=ph, pixel_depth=pd)
        cal.set_unit(unit)
        imp = api.from_numpy(arr, title="c", calibration=cal)
        _d, pixdim, units = _read_nifti(writers.save_nifti(imp, tmp_path / f"{unit}.nii"))
        return pixdim, units & 0x07

    pixdim, code = pix("mm", 0.5, 0.25, 3.0)
    assert code == 2
    assert pixdim[1:4] == pytest.approx((0.5, 0.25, 3.0))

    pixdim, code = pix("um", 0.5, 0.25, 3.0)
    assert code == 3 and pixdim[1:4] == pytest.approx((0.5, 0.25, 3.0))

    pixdim, code = pix("cm", 0.5, 0.25, 3.0)  # cm -> mm, x10
    assert code == 2 and pixdim[1:4] == pytest.approx((5.0, 2.5, 30.0))

    pixdim, code = pix("nm", 500.0, 250.0, 3000.0)  # nm -> um, x1e-3
    assert code == 3 and pixdim[1:4] == pytest.approx((0.5, 0.25, 3.0))


def test_nrrd_and_mrc_anisotropic_calibration(tmp_path):
    arr = np.zeros((2, 3, 4), dtype=np.uint16)  # Z=2, Y=3, X=4
    cal = Calibration(pixel_width=0.5, pixel_height=0.25, pixel_depth=3.0)
    cal.set_unit("um")
    imp = api.from_numpy(arr, title="c", calibration=cal)

    _d, fields = _read_nrrd(writers.save_nrrd(imp, tmp_path / "c.nrrd"))
    assert [float(s) for s in fields["spacings"].split()] == [0.5, 0.25, 3.0]

    _d, cell, _m = _read_mrc(writers.save_mrc(imp, tmp_path / "c.mrc"))
    # cell = pixel size * angstroms-per-um * voxel count along each axis
    assert cell == pytest.approx((0.5 * 1e4 * 4, 0.25 * 1e4 * 3, 3.0 * 1e4 * 2))


@pytest.mark.parametrize(
    ("dtype", "expected"),
    [
        (np.int64, np.float32),  # not in _NIFTI_CODE_FROM_DTYPE -> narrowed to float32
        (np.uint32, np.float32),
        (np.float64, np.float64),  # present in the table: kept
        (np.int8, np.int8),
        (np.bool_, np.uint8),  # True -> 255
    ],
)
def test_nifti_dtype_narrowing(tmp_path, dtype, expected):
    arr = np.array([[0, 1], [1, 0]]).astype(dtype)
    d, _p, _u = _read_nifti(writers.save_nifti(arr, tmp_path / "t.nii"))
    assert d.dtype == np.dtype(expected)
    assert np.array_equal(d.astype(np.float64), np.where(arr != 0, 255.0 if dtype is np.bool_ else 1.0, 0.0))


def test_zero_size_input_observed_behaviour(tmp_path):
    # _coerce_volume_input only rejects 0-d arrays; an empty 2D array passes through.
    with pytest.raises(ValueError, match="at least 1D"):
        writers._coerce_volume_input(np.float32(3.0))
    arr, axes, cal = writers._coerce_volume_input(np.zeros((0, 3), dtype=np.uint8))
    assert arr.shape == (0, 3) and axes == "YX" and cal is None

    # NIfTI writes a header with a zero dimension and no payload.
    p = writers.save_nifti(np.zeros((0, 3), dtype=np.uint8), tmp_path / "z.nii")
    assert p.stat().st_size == 352
    # 1D input is refused by NIfTI (2D..5D only).
    with pytest.raises(ValueError, match=r"2D\.\.5D"):
        writers.save_nifti(np.zeros(3, dtype=np.uint8), tmp_path / "one.nii")
    # MRC refuses 1D and 5D.
    with pytest.raises(ValueError, match="2D or 3D"):
        writers.save_mrc(np.zeros(3, dtype=np.uint8), tmp_path / "one.mrc")
