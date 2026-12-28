"""Zero-Qt contract suite for the Layer-B I/O modules `pyfiji.ext.{readers,writers,zarr_writer,virtual_stack}`."""
from __future__ import annotations

import gzip
import json
import sys

import numpy as np
import pytest
import tifffile

from pyfiji.ext import readers, virtual_stack, writers, zarr_writer
from pyfiji.ext.virtual_stack import TiffVirtualStack, VirtualImagePlus, open_virtual_tiff
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32


def _vol(dtype: np.dtype, shape: tuple[int, int, int] = (3, 5, 7)) -> np.ndarray:
    n = int(np.prod(shape))
    return (np.arange(n) * 3 % 250).astype(dtype).reshape(shape)


def _planes(imp) -> np.ndarray:
    out = []
    for i in range(1, imp.stack_size() + 1):
        imp.set_slice(i)
        out.append(np.asarray(imp.plane()))
    return np.stack(out)


def _calibrated(arr: np.ndarray, axes: str = "ZYX"):
    return readers.array_to_image_plus("c", arr, axes=axes, pixel_sizes=(0.5, 0.25, 2.0), unit="µm")


# ---------------------------------------------------------------- NIfTI


@pytest.mark.parametrize(
    ("dtype", "image_type"),
    [(np.uint8, GRAY8), (np.uint16, GRAY16), (np.float32, GRAY32)],
)
@pytest.mark.parametrize("name", ["v.nii", "v.nii.gz"])
def test_nifti_round_trip_dtype_shape_values_calibration(tmp_path, dtype, image_type, name):
    vol = _vol(dtype)
    out = writers.save_nifti(_calibrated(vol), tmp_path / name)
    assert out.is_file()
    if name.endswith(".gz"):
        with gzip.open(out, "rb") as _gz:
            assert _gz.read(4) == b"\x5c\x01\x00\x00"  # sizeof_hdr 348, LE
    imp = readers.open_nifti(out)
    assert imp.image_type == image_type
    assert (imp.width, imp.height, imp.stack_size()) == (7, 5, 3)
    assert np.array_equal(_planes(imp), vol)
    assert _planes(imp).dtype == vol.dtype
    cal = imp.calibration
    assert cal.pixel_width == pytest.approx(0.5)
    assert cal.pixel_height == pytest.approx(0.25)
    assert cal.pixel_depth == pytest.approx(2.0)


def test_nifti_open_extra_dispatch_and_corrupt_input(tmp_path):
    vol = _vol(np.uint8)
    out = writers.save_nifti(vol, tmp_path / "a.nii")
    assert np.array_equal(_planes(readers.open_extra(out)), vol)
    assert readers.open_extra(tmp_path / "a.unknown") is None
    bad = tmp_path / "bad.nii"
    bad.write_bytes(b"\x00" * 16)
    with pytest.raises(ValueError):
        readers.open_nifti(bad)


def test_nifti_excess_dimension_refused(tmp_path):
    with pytest.raises(ValueError, match=r"2D\.\.5D"):
        writers.save_nifti(np.zeros((1, 1, 1, 1, 1, 2), dtype=np.uint8), tmp_path / "x.nii")
    with pytest.raises(ValueError):
        writers.save_nifti(np.zeros(4, dtype=np.uint8), tmp_path / "y.nii")


# ---------------------------------------------------------------- MRC


@pytest.mark.parametrize(
    ("dtype", "expected_dtype", "expected_type"),
    [
        (np.int16, np.float32, GRAY32),
        (np.uint16, np.uint16, GRAY16),
        (np.float32, np.float32, GRAY32),
    ],
)
def test_mrc_round_trip_values_and_cell_size(tmp_path, dtype, expected_dtype, expected_type):
    vol = _vol(dtype)
    out = writers.save_mrc(_calibrated(vol), tmp_path / "v.mrc")
    raw = out.read_bytes()
    assert (len(raw) - 1024) % vol.size == 0  # 1024-byte header + whole-pixel payload
    assert raw[208:212] == b"MAP "
    imp = readers.open_mrc(out)
    assert imp.image_type == expected_type
    assert (imp.width, imp.height, imp.stack_size()) == (7, 5, 3)
    got = _planes(imp)
    assert got.dtype == np.dtype(expected_dtype)
    assert np.array_equal(got.astype(np.float64), vol.astype(np.float64))
    # cell dimensions are pixel size (Angstrom) * count: 0.5 um = 5000 A
    assert np.frombuffer(raw[40:52], "<f4").tolist() == pytest.approx([5000.0 * 7, 2500.0 * 5, 20000.0 * 3])
    cal = imp.calibration  # MRC stores Angstrom; the reader keeps that unit
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == pytest.approx((5000.0, 2500.0, 20000.0))
    assert cal.unit == "Å"


def test_mrc_uint8_widened_and_excess_dim_refused(tmp_path):
    vol = _vol(np.uint8)
    out = writers.save_mrc(vol, tmp_path / "u8.mrc")
    assert np.array_equal(_planes(readers.open_mrc(out)).astype(np.uint8), vol)
    assert out.stat().st_size == 1024 + vol.size * 2  # mode 6 (uint16)
    with pytest.raises(ValueError, match="2D or 3D"):
        writers.save_mrc(np.zeros((2, 2, 2, 2, 2), dtype=np.uint8), tmp_path / "x.mrc")
    bad = tmp_path / "bad.mrc"
    bad.write_bytes(b"\x01" * 100)
    with pytest.raises(ValueError):
        readers.open_mrc(bad)


# ---------------------------------------------------------------- NRRD


@pytest.mark.parametrize("encoding", ["raw", "gzip", "ascii"])
@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
def test_nrrd_round_trip_encodings(tmp_path, dtype, encoding):
    vol = _vol(dtype)
    out = writers.save_nrrd(_calibrated(vol), tmp_path / "v.nrrd", encoding=encoding)
    assert out.read_bytes().startswith(b"NRRD0004\n")
    imp = readers.open_nrrd(out)
    assert (imp.width, imp.height, imp.stack_size()) == (7, 5, 3)
    assert np.array_equal(_planes(imp), vol)
    assert _planes(imp).dtype == vol.dtype
    cal = imp.calibration
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == pytest.approx((0.5, 0.25, 2.0))


def test_nrrd_header_axes_and_bad_encoding(tmp_path):
    out = writers.save_nrrd(_calibrated(_vol(np.uint8)), tmp_path / "h.nrrd")
    head = out.read_bytes().split(b"\n\n", 1)[0].decode()
    assert "sizes: 7 5 3" in head
    assert "kinds: domain domain domain" in head
    assert "spacings: 0.5 0.25 2.0" in head
    with pytest.raises(ValueError, match="Unsupported NRRD encoding"):
        writers.save_nrrd(_vol(np.uint8), tmp_path / "z.nrrd", encoding="bzip9")
    bad = tmp_path / "bad.nrrd"
    bad.write_bytes(b"not an nrrd file\n")
    with pytest.raises(ValueError):
        readers.open_nrrd(bad)


# ---------------------------------------------------------------- OME-TIFF


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
def test_ome_tiff_round_trip_pixels_and_calibration(tmp_path, dtype):
    vol = _vol(dtype)
    out = writers.save_ome_tiff(_calibrated(vol), tmp_path / "v.ome.tif")
    with tifffile.TiffFile(str(out)) as tf:
        assert tf.is_ome
        data = tf.asarray()
        assert data.dtype == np.dtype(dtype)
    assert np.array_equal(data.reshape(vol.shape), vol)
    with open_virtual_tiff(out) as imp:
        assert (imp.width, imp.height, imp.stack_size()) == (7, 5, 3)
        assert np.array_equal(_planes(imp), vol)
        assert imp.calibration.pixel_width == pytest.approx(0.5)
        assert imp.calibration.pixel_depth == pytest.approx(2.0)


# ---------------------------------------------------------------- OME-Zarr


@pytest.mark.parametrize("zarr_format", [2, 3])
def test_ome_zarr_round_trip_metadata_and_pixels(tmp_path, zarr_format):
    vol = _vol(np.uint16)
    out = zarr_writer.save_ome_zarr(_calibrated(vol), tmp_path / "v.ome.zarr", zarr_format=zarr_format)
    meta_file = out / ("zarr.json" if zarr_format == 3 else ".zattrs")
    attrs = json.loads(meta_file.read_text(encoding="utf-8"))
    json_files = (
        [out / "zarr.json", out / "0" / "zarr.json"]
        if zarr_format == 3
        else [out / ".zgroup", out / ".zattrs", out / "0" / ".zarray", out / "0" / ".zattrs"]
    )
    for p in json_files:
        assert p.is_file()
        assert b"\r\n" not in p.read_bytes()
    if zarr_format == 3:
        attrs = attrs["attributes"]
        assert "ome" in attrs
        attrs = attrs["ome"]
    ms = attrs["multiscales"][0]
    assert [a["name"] for a in ms["axes"]] == ["z", "y", "x"]
    imp = readers.open_zarr(out)
    assert (imp.width, imp.height, imp.stack_size()) == (7, 5, 3)
    assert np.array_equal(_planes(imp), vol)
    assert imp.calibration.pixel_width == pytest.approx(0.5)
    assert imp.calibration.pixel_depth == pytest.approx(2.0)


def test_ome_zarr_pyramid_and_validation(tmp_path):
    vol = _vol(np.uint8, (2, 8, 8))
    out = zarr_writer.save_ome_zarr(_calibrated(vol), tmp_path / "p.ome.zarr", pyramid_levels=2)
    assert readers.open_zarr(out, level=0).width == 8
    assert readers.open_zarr(out, level=1).width == 4
    with pytest.raises(ValueError):
        zarr_writer.save_ome_zarr(_calibrated(vol), tmp_path / "q.ome.zarr", zarr_format=9)
    with pytest.raises(FileExistsError):
        zarr_writer.save_ome_zarr(_calibrated(vol), out, overwrite=False)
    with pytest.raises(ValueError):
        readers.open_zarr(out, level=-1)
    with pytest.raises(TypeError):
        zarr_writer.save_ome_zarr(vol, tmp_path / "r.ome.zarr")


def test_ome_zarr_v2_readable_by_zarr_package(tmp_path):
    zarr = pytest.importorskip("zarr")
    vol = _vol(np.uint16)
    out = zarr_writer.save_ome_zarr(_calibrated(vol), tmp_path / "z.ome.zarr", zarr_format=2)
    root = zarr.open(str(out), mode="r")
    assert np.array_equal(np.asarray(root["0"]), vol)


# ---------------------------------------------------------------- virtual stack


def _write_stack(tmp_path, n=12):
    vol = (np.arange(n, dtype=np.uint16)[:, None, None] * 10 + np.arange(6 * 9, dtype=np.uint16).reshape(1, 6, 9))
    path = tmp_path / "stack.tif"
    tifffile.imwrite(str(path), vol, photometric="minisblack", imagej=True, resolution=(4.0, 2.0),
                     metadata={"unit": "um", "spacing": 1.5})
    return path, vol


def test_virtual_stack_lazy_access_is_o1_and_exact(tmp_path):
    deltas = []
    for n_slices in (12, 120):
        sub = tmp_path / f"d{n_slices}"
        sub.mkdir()
        path, vol = _write_stack(sub, n=n_slices)
        with open_virtual_tiff(path, cache_size=2) as imp:
            assert isinstance(imp, VirtualImagePlus)
            assert isinstance(imp.planes, TiffVirtualStack)
            stack = imp.planes
            assert imp.is_virtual()
            assert (imp.width, imp.height, imp.stack_size()) == (9, 6, n_slices)
            assert imp.image_type == GRAY16
            assert stack.cache_misses <= 1  # opening decodes at most slice 1
            base = stack.cache_misses
            mid = n_slices // 2 + 1
            assert np.array_equal(stack.get_pixels(mid), vol[mid - 1])
            deltas.append(stack.cache_misses - base)
            assert stack.cache_misses == base + 1  # one decode, not O(stack depth)
            assert np.array_equal(stack.get_pixels(mid), vol[mid - 1])
            assert stack.cache_misses == base + 1 and stack.cache_hits >= 1
            for n in (1, n_slices, 5, mid):
                assert np.array_equal(stack.get_pixels(n), vol[n - 1])
            assert len(stack.cached_slices()) <= 2
            assert imp.calibration.pixel_width == pytest.approx(0.25)
            assert imp.calibration.pixel_height == pytest.approx(0.5)
            assert imp.calibration.pixel_depth == pytest.approx(1.5)
    assert deltas == [1, 1]


def test_virtual_stack_bounds_errors_and_close(tmp_path):
    path, _ = _write_stack(tmp_path, n=4)
    imp = open_virtual_tiff(path)
    stack = imp.planes
    for bad in (0, 5, -1):
        with pytest.raises(ValueError, match="out of range"):
            stack.get_pixels(bad)
    with pytest.raises(ValueError, match="out of range"):
        stack.get_slice_label(5)
    imp.close()
    assert stack.closed
    with pytest.raises(FileNotFoundError):
        open_virtual_tiff(tmp_path / "missing.tif")
    with pytest.raises(FileNotFoundError):
        TiffVirtualStack(tmp_path)


# ---------------------------------------------------------------- zero-Qt


def test_layer_b_io_never_imports_pyside6(tmp_path, monkeypatch):
    class _BlockPySide6:
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "PySide6" or fullname.startswith("PySide6."):
                raise AssertionError(f"Layer-B I/O attempted to import {fullname}")
            return None

    # Temporarily hide any PySide6 already cached by conftest.py and install a meta_path blocker
    # so any live import attempt inside Layer-B I/O fails loudly without spawning a subprocess.
    saved = {k: v for k, v in sys.modules.items() if k == "PySide6" or k.startswith("PySide6.")}
    for k in saved:
        monkeypatch.delitem(sys.modules, k, raising=False)
    monkeypatch.setattr(sys, "meta_path", [_BlockPySide6(), *sys.meta_path])

    vol = _vol(np.uint8)
    imp = _calibrated(vol)
    writers.save_nifti(imp, tmp_path / "q.nii")
    readers.open_nifti(tmp_path / "q.nii")
    writers.save_mrc(imp, tmp_path / "q.mrc")
    readers.open_mrc(tmp_path / "q.mrc")
    writers.save_nrrd(imp, tmp_path / "q.nrrd")
    readers.open_nrrd(tmp_path / "q.nrrd")
    zarr_writer.save_ome_zarr(imp, tmp_path / "q.ome.zarr", zarr_format=3)
    readers.open_zarr(tmp_path / "q.ome.zarr")
    tifffile.imwrite(str(tmp_path / "q.tif"), vol, photometric="minisblack")
    open_virtual_tiff(tmp_path / "q.tif").close()

    assert not any(k == "PySide6" or k.startswith("PySide6.") for k in sys.modules)
    for mod in (readers, writers, zarr_writer, virtual_stack):
        held = {
            n
            for n, v in vars(mod).items()
            if getattr(v, "__name__", "").startswith("PySide6")
            or getattr(v, "__module__", "").startswith("PySide6")
        }
        assert not held
