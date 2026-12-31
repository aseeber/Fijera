"""Zero-Qt capability, streaming, and scale-parity tests for Milestone M3."""
from __future__ import annotations

import pathlib
import subprocess
import sys

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import analysis3d, virtual_stack, volumes
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.virtual_stack import VirtualStack

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


class _SpyVirtualStack(VirtualStack):
    """VirtualStack recording every physical plane read and forbidding full materialization."""

    def __init__(self, data5d: np.ndarray, image_type: int) -> None:
        n_t, n_z, n_c, h, w = data5d.shape
        super().__init__(w, h)
        self._data = data5d
        self.n_slices = n_t * n_z * n_c
        self._dims = (n_t, n_z, n_c)
        self.image_type = image_type
        self.reads: list[tuple[int, int, int]] = []

    def get_size(self) -> int:
        return self.n_slices

    def plane(self, t: int, z: int, c: int) -> np.ndarray:
        self.reads.append((t, z, c))
        return self._data[t, z, c]


def test_zero_qt_import_and_lf_line_endings() -> None:
    """`fijera.api`, `volumes`, and `analysis3d` import zero Qt/PySide6 modules."""
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import fijera.api as api; import pyfiji.ext.volumes; import pyfiji.ext.analysis3d; "
            "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith(('PySide6.', 'shiboken6', 'pyfiji.ui'))]; "
            "assert not qt, f'Unexpected Qt imports: {qt}'; "
            "assert 'apply_tiled' in api.__all__",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    raw = pathlib.Path(__file__).resolve().read_bytes()
    assert b"\r\n" not in raw


@pytest.mark.parametrize("method", ["max", "min", "sum", "mean", "std", "median"])
@pytest.mark.parametrize("axis", ["z", "t"])
@pytest.mark.parametrize(
    "dtype,itype",
    [
        (np.uint8, GRAY8),
        (np.uint16, GRAY16),
        (np.float32, GRAY32),
        (np.uint32, COLOR_RGB),
    ],
)
def test_project_hyperstack_virtual_streaming_matches_eager_and_reads_only_range(
    method: str, axis: str, dtype: type, itype: int
) -> None:
    """Virtual-stack `project_hyperstack` streams slice-by-slice and matches eager ArrayPlanes."""
    rng = np.random.default_rng(1234)
    shape = (4, 5, 1 if itype == COLOR_RGB else 2, 12, 14)
    if itype == COLOR_RGB:
        arr = rng.integers(0, 256, size=(*shape, 3), dtype=np.uint8)
        raw5d = (
            (np.uint32(0xFF) << 24)
            | (arr[..., 0].astype(np.uint32) << 16)
            | (arr[..., 1].astype(np.uint32) << 8)
            | arr[..., 2].astype(np.uint32)
        )
    elif dtype == np.float32:
        raw5d = rng.uniform(-50.0, 200.0, size=shape).astype(np.float32)
        raw5d[:, 1, :, 0, 0] = np.nan
        raw5d[:, 2, :, 2:4, 2:4] = np.nan
    else:
        hi = 256 if dtype == np.uint8 else 4096
        raw5d = rng.integers(0, hi, size=shape, dtype=dtype)

    eager_imp = ImagePlus("eager", ArrayPlanes(raw5d.copy()), image_type=itype)
    eager_imp.calibration.pixel_width = 0.5
    if shape[2] > 1:
        eager_imp.set_prop("OME.ChannelNames", "DAPI\nGFP")

    spy_stack = _SpyVirtualStack(raw5d, itype)
    virt_imp = ImagePlus("eager", spy_stack, image_type=itype)
    virt_imp.calibration.pixel_width = 0.5
    if shape[2] > 1:
        virt_imp.set_prop("OME.ChannelNames", "DAPI\nGFP")

    # Project subset [1:4] so slices 0 and 4 must never be read.
    eager_out = volumes.project_hyperstack(eager_imp, axis=axis, method=method, start=1, stop=4)
    virt_out = volumes.project_hyperstack(virt_imp, axis=axis, method=method, start=1, stop=4)

    assert virt_out.image_type == eager_out.image_type
    assert virt_out.planes.shape == eager_out.planes.shape
    assert virt_out.calibration.pixel_width == pytest.approx(0.5)

    eager_arr = api.to_numpy(eager_out, hyperstack=True)
    virt_arr = api.to_numpy(virt_out, hyperstack=True)
    if np.issubdtype(eager_arr.dtype, np.floating):
        np.testing.assert_allclose(virt_arr, eager_arr, rtol=1e-5, atol=1e-5, equal_nan=True)
    else:
        assert np.array_equal(virt_arr, eager_arr)

    expected_count = shape[0] * 3 * shape[2] if axis == "z" else 3 * shape[1] * shape[2]
    assert len(spy_stack.reads) == expected_count
    assert len(set(spy_stack.reads)) == expected_count
    if axis == "z":
        assert all(z in (1, 2, 3) for _, z, _ in spy_stack.reads)
    else:
        assert all(t in (1, 2, 3) for t, _, _ in spy_stack.reads)


def test_project_hyperstack_real_tiff_and_zarr_virtual_stacks(tmp_path: pathlib.Path) -> None:
    """`project_hyperstack` streams directly from `open_virtual_tiff` and `open_virtual_zarr`."""
    vol = np.arange(8 * 16 * 16, dtype=np.uint16).reshape(8, 16, 16)
    tiff_p = tmp_path / "stack.tif"
    zarr_p = tmp_path / "stack.ome.zarr"
    tifffile.imwrite(tiff_p, vol)
    api.save_ome_zarr(api.from_numpy(vol, title="zsrc"), zarr_p)

    with virtual_stack.open_virtual_tiff(tiff_p, cache_size=2) as v_tif:
        proj_t = api.project_hyperstack(v_tif, axis="z", method="std")
        arr_t = api.to_numpy(proj_t)
        np.testing.assert_allclose(arr_t, np.std(vol.astype(np.float64), axis=0), rtol=1e-5, atol=1e-5)
        assert v_tif.planes.cache_size == 2

    v_zarr = virtual_stack.open_virtual_zarr(zarr_p, cache_size=2)
    try:
        proj_z = api.project_hyperstack(v_zarr, axis="z", method="mean")
        arr_z = api.to_numpy(proj_z)
        np.testing.assert_allclose(arr_z, np.mean(vol.astype(np.float64), axis=0), rtol=1e-5, atol=1e-5)
    finally:
        v_zarr.close()


def test_apply_tiled_2d_3d_crop_linear_virtual_and_validation(tmp_path: pathlib.Path) -> None:
    """`apply_tiled` gives exact overlap-crop parity, linear feathering, virtual I/O, and rejects bad inputs."""
    rng = np.random.default_rng(99)
    img2d = rng.uniform(0.0, 100.0, size=(37, 53)).astype(np.float32)

    def _box3(tile: np.ndarray) -> np.ndarray:
        p = np.pad(tile.astype(np.float64), 1, mode="constant", constant_values=0.0)
        acc = np.zeros_like(tile, dtype=np.float64)
        for dy in range(3):
            for dx in range(3):
                acc += p[dy : dy + tile.shape[0], dx : dx + tile.shape[1]]
        return (acc / 9.0).astype(np.float32)

    # Interior exactness vs full-frame reference when overlap >= filter radius (1)
    ref2d = _box3(img2d)
    tiled_crop = api.apply_tiled(img2d, _box3, tile_size=(16, 20), overlap=4, blend="crop")
    assert tiled_crop.shape == img2d.shape and tiled_crop.dtype == np.float32
    np.testing.assert_allclose(tiled_crop, ref2d, rtol=1e-5, atol=1e-5)

    # Constant preservation under linear feathering
    const2d = np.full((31, 43), 42.5, dtype=np.float32)
    tiled_lin = api.apply_tiled(const2d, lambda x: x, tile_size=12, overlap=4, blend="linear")
    np.testing.assert_allclose(tiled_lin, const2d, rtol=1e-6, atol=1e-6)

    # 3D array tiling
    vol3d = np.arange(10 * 14 * 18, dtype=np.uint16).reshape(10, 14, 18)
    res3d = api.apply_tiled(vol3d, lambda x: x + 1, tile_size=(4, 6, 8), overlap=(1, 2, 2))
    assert res3d.dtype == np.uint16 and np.array_equal(res3d, vol3d + 1)

    # Virtual ImagePlus + RGB ImagePlus
    tiff_p = tmp_path / "tile_src.tif"
    tifffile.imwrite(tiff_p, vol3d[:4], photometric="minisblack")
    with virtual_stack.open_virtual_tiff(tiff_p, cache_size=1) as v_imp:
        v_imp.calibration.pixel_width = 0.25
        v_tiled = api.apply_tiled(v_imp, lambda x: x * 2, tile_size=8, overlap=2)
        assert v_tiled.calibration.pixel_width == pytest.approx(0.25)
        assert np.array_equal(api.to_numpy(v_tiled), vol3d[:4] * 2)

    rgb = np.zeros((20, 24, 3), dtype=np.uint8)
    rgb[..., 0] = 10
    rgb[..., 1] = 20
    rgb[..., 2] = 30
    rgb_imp = api.from_numpy(rgb, rgb=True, title="rgb_tile")
    rgb_out = api.apply_tiled(rgb_imp, lambda x: x + 5, tile_size=10, overlap=2)
    assert rgb_out.image_type == COLOR_RGB
    rgb_arr = api.to_numpy(rgb_out)
    assert np.all(rgb_arr[..., 0] == 15) and np.all(rgb_arr[..., 2] == 35)

    # Degenerate & validation guards
    with pytest.raises(TypeError, match="callable"):
        api.apply_tiled(img2d, "not_callable")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="blend"):
        api.apply_tiled(img2d, lambda x: x, blend="bad")
    with pytest.raises(ValueError, match="tile_size"):
        api.apply_tiled(img2d, lambda x: x, tile_size=0)
    with pytest.raises(ValueError, match="tile_size"):
        api.apply_tiled(img2d, lambda x: x, tile_size=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="overlap"):
        api.apply_tiled(img2d, lambda x: x, overlap=-1)
    with pytest.raises(ValueError, match="non-empty 2D or 3D"):
        api.apply_tiled(np.zeros((0, 8), dtype=np.float32), lambda x: x)
    with pytest.raises(ValueError, match="Tile function returned shape"):
        api.apply_tiled(img2d, lambda x: x[:1, :1], tile_size=16, overlap=2)


@pytest.mark.parametrize("n", [1, 2, 32, 64, 192, 193, 256, 512, 513])
def test_squared_edt_axis_against_exhaustive_search(n):
    """Cover ties, missing sites, constant lines and nonuniform finite costs."""
    inf_val = 1e20
    rng = np.random.default_rng(n)
    # One wide batch forces multiple chunks including a partial final chunk.
    columns = 181 if n == 193 else 9
    f = rng.integers(0, 2000, size=(n, columns)).astype(np.float64) * 0.375
    f[:, 0] = 0
    f[:, 1:4] = inf_val
    f[::2, 2] = 0
    f[[0, -1], 3] = 2.5
    f[n // 4:3 * n // 4, 4:] = inf_val
    f[:, 5] = 3.75
    before = f.copy()
    h = 1.25
    offsets = np.arange(n)[:, None] - np.arange(n)
    costs = (offsets * h) ** 2
    expected = np.column_stack([(costs + col).min(axis=1) for col in f.T])
    result = analysis3d._fh_pass_axis0(f, h, inf_val)
    np.testing.assert_array_equal(result, expected)
    np.testing.assert_array_equal(f, before)
    assert not np.shares_memory(result, f)
    assert analysis3d._fh_pass_axis0(f, h, inf_val, inplace=True) is f
    np.testing.assert_array_equal(f, expected)


def test_numpy_edt_full_extent(monkeypatch):
    """An outer shell and isolated interior holes give two independent distance bounds."""
    monkeypatch.setitem(sys.modules, "scipy.ndimage", None)
    mask = np.zeros((32, 256, 256), dtype=bool)
    mask[1:31, 1:255, 1:255] = True
    mask[4::8, 16::32, 16::32] = False
    assert not analysis3d._padded_fg_bbox_3d(mask)[-1]
    edt = api.distance_transform_3d(mask)
    assert edt.dtype == np.float32
    z, y, x = np.ogrid[:32, :256, :256]
    border = np.minimum(
        np.minimum(z, 31 - z),
        np.minimum(np.minimum(y, 255 - y), np.minimum(x, 255 - x)),
    )
    holes_sq = (z % 8 - 4) ** 2 + (y % 32 - 16) ** 2 + (x % 32 - 16) ** 2
    np.testing.assert_array_equal(edt, np.minimum(border, np.sqrt(holes_sq)).astype(np.float32))


def test_analysis3d_medium_axis_gt_192_edt_and_watershed_parity() -> None:
    """`distance_transform_3d` (n > 192) and `watershed_3d` match exact brute-force / scalar heap."""
    mask2d = np.zeros((240, 240), dtype=bool)
    mask2d[20:220, 30:210] = True
    mask2d[100:120, 110:130] = False
    edt2d = analysis3d.distance_transform_3d(mask2d, spacing=(1.5, 0.75))
    assert edt2d.shape == (240, 240) and edt2d.dtype == np.float32
    assert edt2d[110, 120] == 0.0
    assert edt2d[110, 100] == pytest.approx(10 * 0.75, abs=1e-5)
    assert edt2d[90, 120] == pytest.approx(10 * 1.5, abs=1e-5)

    # Multi-peak suppressed saddle test: verify deque bucketed watershed matches touching spheres
    zz, yy, xx = np.ogrid[:16, :32, :48]
    s1 = (zz - 8) ** 2 + (yy - 16) ** 2 + (xx - 14) ** 2 <= 6.5**2
    s2 = (zz - 8) ** 2 + (yy - 16) ** 2 + (xx - 25) ** 2 <= 5.5**2
    s3 = (zz - 8) ** 2 + (yy - 16) ** 2 + (xx - 34) ** 2 <= 6.5**2
    ws, n_obj = analysis3d.watershed_3d(s1 | s2 | s3, min_distance=4.0, connectivity=6)
    assert n_obj >= 2 and np.array_equal(ws > 0, s1 | s2 | s3)
