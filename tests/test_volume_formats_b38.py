"""Tests for B38-4: pure-Python bioimaging volume formats (NIfTI-1, MRC/CCP4, NRRD, NPZ)."""
from __future__ import annotations

import gzip
import json
import os
import pathlib
import struct
import subprocess
import sys
import zipfile
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import readers, writers
from pyfiji.ij1 import opener
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _worktree_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


@pytest.fixture(autouse=True)
def _isolated_opener() -> Any:
    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    WindowManager.reset()
    readers.install()
    try:
        yield
    finally:
        readers.uninstall()
        opener.clear_extra_readers()
        opener.clear_tiff_postprocessors()
        WindowManager.reset()


def _build_nifti_bytes(
    arr: np.ndarray,
    *,
    endian: str = "<",
    datatype: int = 16,
    bitpix: int = 32,
    pixdim: tuple[float, ...] = (1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0),
    xyzt_units: int = 0,
    scl_slope: float = 1.0,
    scl_inter: float = 0.0,
    magic: bytes = b"n+1\x00",
    vox_offset: float = 352.0,
) -> bytes:
    dims_xyz = [int(d) for d in reversed(arr.shape)]
    dim_arr = [arr.ndim] + dims_xyz + [1] * (7 - len(dims_xyz))
    hdr = bytearray(348)
    struct.pack_into(f"{endian}i", hdr, 0, 348)
    struct.pack_into(f"{endian}8h", hdr, 40, *dim_arr)
    struct.pack_into(f"{endian}hh", hdr, 70, datatype, bitpix)
    struct.pack_into(f"{endian}8f", hdr, 76, *pixdim)
    struct.pack_into(f"{endian}fff", hdr, 108, vox_offset, scl_slope, scl_inter)
    hdr[123] = xyzt_units & 0xFF
    hdr[344:348] = magic
    ext_len = max(0, int(vox_offset) - 348)
    dt = np.dtype(arr.dtype).newbyteorder(endian)
    return bytes(hdr) + (b"\x00" * ext_len) + np.ascontiguousarray(arr, dtype=dt).tobytes()


def _build_mrc_bytes(
    arr3d: np.ndarray,
    *,
    endian: str = "<",
    mode: int = 2,
    cella: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ext_header: bytes = b"",
    machst: bytes | None = None,
) -> bytes:
    nz, ny, nx = arr3d.shape
    hdr = bytearray(1024)
    struct.pack_into(f"{endian}4i", hdr, 0, nx, ny, nz, mode)
    struct.pack_into(f"{endian}3i", hdr, 28, nx, ny, nz)
    struct.pack_into(f"{endian}3f", hdr, 40, *cella)
    struct.pack_into(f"{endian}3f", hdr, 52, 90.0, 90.0, 90.0)
    struct.pack_into(f"{endian}3i", hdr, 64, 1, 2, 3)
    struct.pack_into(f"{endian}2i", hdr, 88, 0, len(ext_header))
    hdr[208:212] = b"MAP "
    if machst is None:
        machst = b"\x11\x11\x00\x00" if endian == ">" else b"\x44\x41\x00\x00"
    hdr[212:216] = machst
    dt = np.dtype(arr3d.dtype).newbyteorder(endian)
    return bytes(hdr) + ext_header + np.ascontiguousarray(arr3d, dtype=dt).tobytes()


# ---------------------------------------------------------------------------
# 1. Extension registry & dispatch
# ---------------------------------------------------------------------------
def test_supported_extensions_and_writers_all() -> None:
    exts = readers.supported_extensions()
    for ext in (".nii", ".nii.gz", ".mrc", ".map", ".nrrd", ".npz", ".npy"):
        assert ext in exts
    for fn_name in ("save_nifti", "save_mrc", "save_nrrd", "save_numpy", "save_ome_tiff"):
        assert fn_name in writers.__all__
        assert hasattr(writers, fn_name)


# ---------------------------------------------------------------------------
# 2. NIfTI-1 (.nii & .nii.gz)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("compress", [False, True])
@pytest.mark.parametrize(
    "dtype,expected_type",
    [
        (np.uint8, GRAY8),
        (np.int16, GRAY32),
        (np.float32, GRAY32),
    ],
)
def test_nifti_round_trip_2d_3d_4d_and_calibration(
    tmp_path: pathlib.Path,
    compress: bool,
    dtype: Any,
    expected_type: int,
) -> None:
    ext = ".nii.gz" if compress else ".nii"

    # 2D
    arr2d = (np.arange(5 * 7, dtype=np.float32).reshape(5, 7) * 1.5).astype(dtype)
    if dtype == np.int16:
        arr2d = arr2d - 10
    p2d = tmp_path / f"slice2d{ext}"
    writers.save_nifti(arr2d, p2d)
    imp2d = readers.open_extra(p2d)
    assert imp2d is not None
    assert imp2d.image_type == expected_type
    assert (imp2d.width, imp2d.height, imp2d.n_slices, imp2d.n_frames) == (7, 5, 1, 1)
    np.testing.assert_allclose(api.to_numpy(imp2d), arr2d.astype(np.float32) if expected_type == GRAY32 else arr2d)

    # 3D with Calibration
    arr3d = np.arange(3 * 5 * 6, dtype=dtype).reshape(3, 5, 6)
    cal = Calibration(pixel_width=0.4, pixel_height=0.4, pixel_depth=1.25)
    cal.set_unit("um")
    imp_in = api.from_numpy(arr3d, title="vol3d", calibration=cal)
    p3d = tmp_path / f"vol3d{ext}"
    writers.save_nifti(imp_in, p3d)

    imp3d = opener.open_image(p3d)
    assert imp3d is not None
    assert (imp3d.width, imp3d.height, imp3d.n_slices, imp3d.n_frames) == (6, 5, 3, 1)
    assert imp3d.calibration.pixel_width == pytest.approx(0.4)
    assert imp3d.calibration.pixel_height == pytest.approx(0.4)
    assert imp3d.calibration.pixel_depth == pytest.approx(1.25)
    assert imp3d.calibration.unit == "µm"
    np.testing.assert_allclose(api.to_numpy(imp3d), api.to_numpy(imp_in))

    # 4D (T, Z, Y, X) with temporal calibration
    arr4d = np.arange(2 * 3 * 4 * 5, dtype=dtype).reshape(2, 3, 4, 5)
    cal4 = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0, frame_interval=0.25)
    cal4.set_unit("mm")
    cal4.set_time_unit("s")
    imp_4d_in = ImagePlus("vol4d", arr4d[:, :, None, :, :].astype(np.uint8 if dtype == np.uint8 else np.float32))
    imp_4d_in.calibration = cal4
    p4d = tmp_path / f"vol4d{ext}"
    writers.save_nifti(imp_4d_in, p4d)

    imp4d = opener.open_image(p4d)
    assert imp4d is not None
    assert (imp4d.width, imp4d.height, imp4d.n_slices, imp4d.n_frames) == (5, 4, 3, 2)
    assert imp4d.calibration.pixel_width == pytest.approx(0.5)
    assert imp4d.calibration.pixel_depth == pytest.approx(2.0)
    assert imp4d.calibration.unit == "mm"
    assert imp4d.calibration.frame_interval == pytest.approx(0.25)
    assert imp4d.calibration.time_unit == "s"
    reopened_4d = api.to_numpy(imp4d, hyperstack=True)[:, :, 0, :, :]
    np.testing.assert_allclose(reopened_4d, api.to_numpy(imp_4d_in, hyperstack=True)[:, :, 0, :, :])


def test_nifti_scl_slope_inter_big_endian_and_spatial_units(tmp_path: pathlib.Path) -> None:
    # Big-endian int16 with scl_slope=0.5, scl_inter=10.0, meter units (1)
    raw = np.arange(2 * 3 * 4, dtype=np.int16).reshape(2, 3, 4) - 5
    p_be = tmp_path / "be_scaled.nii.gz"
    payload = _build_nifti_bytes(
        raw,
        endian=">",
        datatype=4,
        bitpix=16,
        pixdim=(1.0, 0.002, 0.003, 0.005, 0.0, 0.0, 0.0, 0.0),
        xyzt_units=1,
        scl_slope=0.5,
        scl_inter=10.0,
    )
    p_be.write_bytes(gzip.compress(payload))

    imp = readers.open_extra(p_be)
    assert imp is not None
    assert imp.image_type == GRAY32
    assert (imp.width, imp.height, imp.n_slices) == (4, 3, 2)
    assert imp.calibration.unit == "m"
    assert imp.calibration.pixel_width == pytest.approx(0.002)
    assert imp.calibration.pixel_height == pytest.approx(0.003)
    assert imp.calibration.pixel_depth == pytest.approx(0.005)
    expected = (raw.astype(np.float64) * 0.5 + 10.0).astype(np.float32)
    np.testing.assert_allclose(api.to_numpy(imp), expected)

    # Fallback Analyze/NIfTI header without magic ("ni1\0" or blank magic) with dim[0]=3
    p_fallback = tmp_path / "fallback.nii"
    u16 = np.arange(2 * 4 * 5, dtype=np.uint16).reshape(2, 4, 5)
    p_fallback.write_bytes(
        _build_nifti_bytes(
            u16,
            endian=">",
            datatype=512,
            bitpix=16,
            magic=b"\x00\x00\x00\x00",
            vox_offset=348.0,
        )
    )
    imp_fb = readers.open_nifti(p_fallback)
    assert imp_fb.image_type == GRAY16
    assert np.array_equal(api.to_numpy(imp_fb), u16)


# ---------------------------------------------------------------------------
# 3. MRC2014 / CCP4 (.mrc & .map)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("ext", [".mrc", ".map"])
@pytest.mark.parametrize(
    "mode,dtype",
    [
        (0, np.int8),
        (1, np.int16),
        (2, np.float32),
        (6, np.uint16),
    ],
)
def test_mrc_modes_voxel_spacing_and_round_trip(
    tmp_path: pathlib.Path,
    ext: str,
    mode: int,
    dtype: Any,
) -> None:
    arr = np.arange(3 * 5 * 7, dtype=dtype).reshape(3, 5, 7)
    if np.issubdtype(dtype, np.signedinteger):
        arr = arr - 15
    cal = Calibration(pixel_width=1.25, pixel_height=1.25, pixel_depth=2.5)
    cal.set_unit("Å")
    p = tmp_path / f"density_{mode}{ext}"

    if dtype in (np.int8, np.int16):
        # Save raw numpy array directly to preserve mode 0 (int8) and mode 1 (int16)
        writers.save_mrc(arr, p)
        imp_direct = readers.open_extra(p)
        assert imp_direct is not None
        assert (imp_direct.width, imp_direct.height, imp_direct.n_slices) == (7, 5, 3)
        np.testing.assert_allclose(api.to_numpy(imp_direct), arr.astype(np.float32))
    else:
        imp_in = api.from_numpy(arr, title="cryo", calibration=cal)
        writers.save_mrc(imp_in, p)
        imp_out = opener.open_image(p)
        assert imp_out is not None
        assert (imp_out.width, imp_out.height, imp_out.n_slices) == (7, 5, 3)
        assert imp_out.calibration.pixel_width == pytest.approx(1.25)
        assert imp_out.calibration.pixel_height == pytest.approx(1.25)
        assert imp_out.calibration.pixel_depth == pytest.approx(2.5)
        assert imp_out.calibration.unit == "Å"
        np.testing.assert_allclose(api.to_numpy(imp_out), arr)


def test_mrc_extended_header_skip_and_big_endian(tmp_path: pathlib.Path) -> None:
    arr = np.arange(2 * 4 * 6, dtype=np.float32).reshape(2, 4, 6) * 0.25
    ext_hdr = b"EXTHDR" * 16  # 96 bytes
    p = tmp_path / "be_ext.map"
    p.write_bytes(
        _build_mrc_bytes(
            arr,
            endian=">",
            mode=2,
            cella=(12.0, 10.0, 8.0),  # 12/6=2.0, 10/4=2.5, 8/2=4.0 Å
            ext_header=ext_hdr,
        )
    )
    imp = opener.open_image(p)
    assert imp is not None
    assert (imp.width, imp.height, imp.n_slices) == (6, 4, 2)
    assert imp.calibration.pixel_width == pytest.approx(2.0)
    assert imp.calibration.pixel_height == pytest.approx(2.5)
    assert imp.calibration.pixel_depth == pytest.approx(4.0)
    assert imp.calibration.unit == "Å"
    np.testing.assert_allclose(api.to_numpy(imp), arr)


# ---------------------------------------------------------------------------
# 4. NRRD (NRRD0004 / NRRD0005)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("encoding", ["raw", "gzip", "ascii"])
def test_nrrd_round_trip_encodings_and_calibration(
    tmp_path: pathlib.Path,
    encoding: str,
) -> None:
    arr = np.arange(3 * 4 * 5, dtype=np.uint16).reshape(3, 4, 5) + 10
    cal = Calibration(pixel_width=0.35, pixel_height=0.35, pixel_depth=1.5)
    cal.set_unit("um")
    imp_in = api.from_numpy(arr, title="nrrd_vol", calibration=cal)

    p = tmp_path / f"vol_{encoding}.nrrd"
    writers.save_nrrd(imp_in, p, encoding=encoding)

    imp_out = opener.open_image(p)
    assert imp_out is not None
    assert imp_out.image_type == GRAY16
    assert (imp_out.width, imp_out.height, imp_out.n_slices) == (5, 4, 3)
    assert imp_out.calibration.pixel_width == pytest.approx(0.35)
    assert imp_out.calibration.pixel_height == pytest.approx(0.35)
    assert imp_out.calibration.pixel_depth == pytest.approx(1.5)
    assert imp_out.calibration.unit == "µm"
    assert np.array_equal(api.to_numpy(imp_out), arr)


def test_nrrd_0005_big_endian_space_directions_and_double(tmp_path: pathlib.Path) -> None:
    arr = np.linspace(-2.5, 5.5, 2 * 3 * 4, dtype=np.float64).reshape(2, 3, 4)
    header = (
        "NRRD0005\n"
        "type: double\n"
        "dimension: 3\n"
        "sizes: 4 3 2\n"
        "endian: big\n"
        "encoding: raw\n"
        "space directions: (0.25,0,0) (0,0.5,0) (0,0,1.2)\n"
        'space units: "mm" "mm" "mm"\n'
        "\n"
    ).encode("ascii")
    p = tmp_path / "be_nrrd5.nrrd"
    p.write_bytes(header + np.ascontiguousarray(arr, dtype=">f8").tobytes())

    imp = opener.open_image(p)
    assert imp is not None
    assert imp.image_type == GRAY32
    assert (imp.width, imp.height, imp.n_slices) == (4, 3, 2)
    assert imp.calibration.pixel_width == pytest.approx(0.25)
    assert imp.calibration.pixel_height == pytest.approx(0.5)
    assert imp.calibration.pixel_depth == pytest.approx(1.2)
    assert imp.calibration.unit == "mm"
    np.testing.assert_allclose(api.to_numpy(imp), arr.astype(np.float32), rtol=1e-6)


# ---------------------------------------------------------------------------
# 5. NPZ key preference, round-trip & header-only inspect_metadata
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("compressed", [False, True])
def test_npz_round_trip_calibration_and_key_priority(
    tmp_path: pathlib.Path,
    compressed: bool,
) -> None:
    arr = np.arange(2 * 4 * 6, dtype=np.uint16).reshape(2, 4, 6)
    cal = Calibration(pixel_width=0.2, pixel_height=0.2, pixel_depth=0.8)
    cal.set_unit("um")
    imp_in = api.from_numpy(arr, title="npz_vol", calibration=cal)

    p = tmp_path / f"saved_{compressed}.npz"
    writers.save_numpy(imp_in, p, compressed=compressed)
    imp_out = opener.open_image(p)
    assert imp_out is not None
    assert imp_out.image_type == GRAY16
    assert (imp_out.width, imp_out.height, imp_out.n_slices) == (6, 4, 2)
    assert imp_out.calibration.pixel_width == pytest.approx(0.2)
    assert imp_out.calibration.pixel_depth == pytest.approx(0.8)
    assert imp_out.calibration.unit == "µm"
    assert np.array_equal(api.to_numpy(imp_out), arr)

    # Verify key selection priority: 'data' > 'image' > 'arr_0' > first key
    p_prio = tmp_path / "prio.npz"
    np.savez(
        p_prio,
        other=np.zeros((2, 2), dtype=np.uint8),
        arr_0=np.full((2, 2), 1, dtype=np.uint8),
        image=np.full((2, 2), 2, dtype=np.uint8),
        data=np.full((2, 2), 3, dtype=np.uint8),
    )
    assert int(api.to_numpy(readers.open_numpy(p_prio))[0, 0]) == 3

    p_img = tmp_path / "img_key.npz"
    np.savez(p_img, zeta=np.zeros((2, 2), dtype=np.uint8), image=np.full((2, 2), 7, dtype=np.uint8))
    assert int(api.to_numpy(readers.open_numpy(p_img))[0, 0]) == 7


def test_inspect_metadata_all_volume_formats_and_npz_header_only(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    arr = np.arange(3 * 5 * 7, dtype=np.float32).reshape(3, 5, 7)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.5)
    cal.set_unit("um")
    imp = api.from_numpy(arr, title="meta_vol", calibration=cal)

    p_nii = tmp_path / "m.nii.gz"
    p_mrc = tmp_path / "m.mrc"
    p_nrrd = tmp_path / "m.nrrd"
    p_npz = tmp_path / "m.npz"
    writers.save_nifti(imp, p_nii)
    writers.save_mrc(imp, p_mrc)
    writers.save_nrrd(imp, p_nrrd, encoding="gzip")
    writers.save_numpy(imp, p_npz, compressed=True)

    m_nii = readers.inspect_metadata(p_nii)
    assert m_nii["format"] == "NIFTI"
    assert m_nii["shape"] == [3, 5, 7]
    assert m_nii["dtype"] == "float32"
    assert m_nii["dims"] == {"x": 7, "y": 5, "z": 3, "c": 1, "t": 1}
    assert m_nii["voxel_size"]["x"] == pytest.approx(0.5)
    assert m_nii["voxel_size"]["z"] == pytest.approx(1.5)
    assert m_nii["unit"] == "µm"
    json.dumps(m_nii)

    m_mrc = readers.inspect_metadata(p_mrc)
    assert m_mrc["format"] == "MRC"
    assert m_mrc["shape"] == [3, 5, 7]
    assert m_mrc["dtype"] == "float32"
    assert m_mrc["dims"] == {"x": 7, "y": 5, "z": 3, "c": 1, "t": 1}
    assert m_mrc["voxel_size"]["x"] == pytest.approx(5000.0)  # 0.5 µm = 5000 Å
    assert m_mrc["unit"] == "Å"
    json.dumps(m_mrc)

    m_nrrd = readers.inspect_metadata(p_nrrd)
    assert m_nrrd["format"] == "NRRD"
    assert m_nrrd["shape"] == [3, 5, 7]
    assert m_nrrd["dtype"] == "float32"
    assert m_nrrd["voxel_size"]["z"] == pytest.approx(1.5)
    assert m_nrrd["unit"] == "µm"
    json.dumps(m_nrrd)

    # Confirm NPZ inspection reads only the .npy header without decompressing full array via np.load
    def _fail_np_load(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("inspect_metadata should not call np.load on .npz")

    monkeypatch.setattr(np, "load", _fail_np_load)
    m_npz = readers.inspect_metadata(p_npz)
    assert m_npz["format"] == "NPZ"
    assert m_npz["shape"] == [3, 5, 7]
    assert m_npz["dtype"] == "float32"
    assert m_npz["voxel_size"]["x"] == pytest.approx(0.5)
    assert m_npz["unit"] == "µm"
    json.dumps(m_npz)


# ---------------------------------------------------------------------------
# 6. Display-free import without PySide6 / nibabel / mrcfile / pynrrd
# ---------------------------------------------------------------------------
def test_display_free_import_and_round_trip_without_pyside6(tmp_path: pathlib.Path) -> None:
    probe = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import readers, writers\n"
        "arr = np.arange(24, dtype=np.float32).reshape(2, 3, 4)\n"
        f"writers.save_nifti(arr, {str(tmp_path / 'sub.nii.gz')!r})\n"
        f"writers.save_mrc(arr, {str(tmp_path / 'sub.mrc')!r})\n"
        f"writers.save_nrrd(arr, {str(tmp_path / 'sub.nrrd')!r}, encoding='gzip')\n"
        f"writers.save_numpy(arr, {str(tmp_path / 'sub.npz')!r}, compressed=True)\n"
        f"assert readers.open_extra({str(tmp_path / 'sub.nii.gz')!r}).n_slices == 2\n"
        f"assert readers.open_extra({str(tmp_path / 'sub.mrc')!r}).n_slices == 2\n"
        f"assert readers.open_extra({str(tmp_path / 'sub.nrrd')!r}).n_slices == 2\n"
        f"assert readers.open_extra({str(tmp_path / 'sub.npz')!r}).n_slices == 2\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
