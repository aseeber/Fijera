"""Zero-Qt bit-exactness, streaming, disk-sink, and peak-RAM tests for Wave 2 Track 2."""
from __future__ import annotations

import pathlib
import subprocess
import sys
import tracemalloc

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import virtual_stack, volumes
from pyfiji.ij1 import edm, float_processor, image_processor, maximum_finder as mf
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.virtual_stack import VirtualStack

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class _SpyVirtualStack(VirtualStack):
    """VirtualStack recording every plane read to assert single-pass Z-slab streaming."""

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


def _touching_cells(size: int, *, step: int = 40, radius: int = 22) -> np.ndarray:
    yy, xx = np.ogrid[:size, :size]
    mask = np.zeros((size, size), dtype=np.uint8)
    for cy in range(24, size - 20, step):
        for cx in range(24, size - 20, step):
            mask[(yy - cy) ** 2 + (xx - cx) ** 2 < radius * radius] = 255
    return mask


def _reference_edm_via_edm_line(
    pixels: np.ndarray, background_value: int, edges_are_background: bool
) -> np.ndarray:
    """Literal reference calling `edm._edm_line` row-by-row (exact IJ1 `EDM.java` port)."""
    values = np.ascontiguousarray(pixels)
    height, width = values.shape
    f_pixels = np.zeros(height * width, dtype=np.float32)
    b_pixels = values.ravel()
    f_pixels[b_pixels != background_value] = edm.FLOAT_MAX
    if width == 0 or height == 0:
        return float_processor.process(f_pixels, image_processor.SQRT, 0).reshape(height, width)

    point_bufs = [[edm.NO_POINT] * width, [edm.NO_POINT] * width]
    y_dist = 0 if edges_are_background else edm.INT_MAX
    for y in range(height):
        if edges_are_background:
            y_dist = y + 1
        edm._edm_line(b_pixels, f_pixels, point_bufs, width, y * width, y, background_value, y_dist)

    point_bufs = [[edm.NO_POINT] * width, [edm.NO_POINT] * width]
    for y in range(height - 1, -1, -1):
        if edges_are_background:
            y_dist = height - y
        edm._edm_line(b_pixels, f_pixels, point_bufs, width, y * width, y, background_value, y_dist)

    return float_processor.process(f_pixels, image_processor.SQRT, 0).reshape(height, width)


def _reference_true_edm_heights_scalar(values: np.ndarray) -> np.ndarray:
    """Literal per-pixel `MaximumFinder.trueEdmHeight` reference (`MaximumFinder.java:879-907`)."""
    vals = float_processor.java_float(values)
    height, width = vals.shape
    out = vals.copy()
    if width < 3 or height < 3:
        return out
    sqrt2 = mf.SQRT2
    half_sqrt2 = float_processor.java_float(np.float32(0.5) * sqrt2)
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            v = vals[y, x]
            if v == np.float32(0):
                continue
            true_h = float_processor.java_float(v + half_sqrt2)
            ridge_or_max = False
            for d in range(4):
                d2 = (d + 4) % 8
                v1 = vals[y + mf.DIR_Y_OFFSET[d], x + mf.DIR_X_OFFSET[d]]
                v2 = vals[y + mf.DIR_Y_OFFSET[d2], x + mf.DIR_X_OFFSET[d2]]
                if v >= v1 and v >= v2:
                    ridge_or_max = True
                    h = float_processor.java_float((v1 + v2) / np.float32(2))
                else:
                    h = v1 if v1 < v2 else v2
                h = float_processor.java_float(h + (np.float32(1) if d % 2 == 0 else sqrt2))
                if true_h > h:
                    true_h = h
            if not ridge_or_max:
                true_h = v
            out[y, x] = true_h
    return out


# ===========================================================================
# 1. Hygiene, zero-Qt, and zero-executer-cascade checks
# ===========================================================================


def test_zero_qt_zero_executer_and_lf_line_endings() -> None:
    """Owned modules import zero Qt and zero `executer`, and all owned files are LF-only."""
    code = (
        "import sys; "
        "import pyfiji.ij1.edm, pyfiji.ij1.maximum_finder, pyfiji.ext.volumes; "
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith(('PySide6.', 'shiboken6', 'pyfiji.ui'))]; "
        "assert not qt, f'Unexpected Qt imports: {qt}'; "
        "assert 'pyfiji.ij1.executer' not in sys.modules, 'Unexpected executer cascade'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout

    for rel in (
        "src/pyfiji/ij1/maximum_finder.py",
        "src/pyfiji/ij1/edm.py",
        "src/pyfiji/ext/volumes.py",
        "tests/test_wave2_scale_ram.py",
    ):
        raw = (REPO_ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, f"CRLF line endings found in {rel}"


# ===========================================================================
# 2. Layer-A EDM bit-exactness, progress/interrupt parity, and RAM budget
# ===========================================================================


@pytest.mark.parametrize("edges_are_background", [False, True])
@pytest.mark.parametrize(
    "case_name",
    [
        "touching_128",
        "big_disc_96",
        "tall_rect",
        "wide_rect",
        "single_col",
        "single_row",
        "one_by_one_fg",
        "one_by_one_bg",
        "two_by_two_fg",
        "rand_sparse",
        "rand_dense",
        "all_fg",
        "all_bg",
        "inverted_polarity",
    ],
)
def test_edm_wavefront_is_bit_exact_against_literal_edm_line(
    case_name: str, edges_are_background: bool
) -> None:
    """Vectorized 4-pass wavefront `make_float_edm` matches literal `_edm_line` bit-for-bit."""
    rng = np.random.default_rng(2026)
    bg = 0
    if case_name == "touching_128":
        img = _touching_cells(128, step=32, radius=18)
    elif case_name == "big_disc_96":
        yy, xx = np.ogrid[:96, :96]
        img = (((yy - 48) ** 2 + (xx - 48) ** 2) < 42**2).astype(np.uint8) * 255
    elif case_name == "tall_rect":
        img = (rng.random((97, 31)) > 0.12).astype(np.uint8) * 255
    elif case_name == "wide_rect":
        img = (rng.random((29, 103)) > 0.12).astype(np.uint8) * 255
    elif case_name == "single_col":
        img = (rng.random((45, 1)) > 0.25).astype(np.uint8) * 255
    elif case_name == "single_row":
        img = (rng.random((1, 45)) > 0.25).astype(np.uint8) * 255
    elif case_name == "one_by_one_fg":
        img = np.array([[255]], dtype=np.uint8)
    elif case_name == "one_by_one_bg":
        img = np.array([[0]], dtype=np.uint8)
    elif case_name == "two_by_two_fg":
        img = np.full((2, 2), 255, dtype=np.uint8)
    elif case_name == "rand_sparse":
        img = (rng.random((72, 72)) > 0.06).astype(np.uint8) * 255
    elif case_name == "rand_dense":
        img = (rng.random((72, 72)) > 0.55).astype(np.uint8) * 255
    elif case_name == "all_fg":
        img = np.full((40, 40), 255, dtype=np.uint8)
    elif case_name == "all_bg":
        img = np.zeros((40, 40), dtype=np.uint8)
    elif case_name == "inverted_polarity":
        img = _touching_cells(96, step=28, radius=16)
        bg = 255
    else:
        raise AssertionError(case_name)

    ref = _reference_edm_via_edm_line(img, bg, edges_are_background)
    got = edm.EDM().make_float_edm(img, bg, edges_are_background)
    assert got.dtype == np.float32 and got.shape == img.shape
    assert np.array_equal(got.view(np.uint32), ref.view(np.uint32))


def test_edm_empty_shape_progress_and_interrupt(monkeypatch: pytest.MonkeyPatch) -> None:
    """Empty arrays, progress ticks, and thread-interruption abort behave identically to IJ1."""
    assert edm.EDM().make_float_edm(np.zeros((0, 8), dtype=np.uint8), 0, False).shape == (0, 8)
    assert edm.EDM().make_float_edm(np.zeros((8, 0), dtype=np.uint8), 0, False).shape == (8, 0)

    IJ.progress.clear()
    inst = edm.EDM()
    inst.set_n_passes(1)
    tall = np.pad(np.full((240, 8), 255, dtype=np.uint8), 4)
    out = inst.make_float_edm(tall, 0, False)
    assert out is not None and out.shape == tall.shape
    assert len(IJ.progress) == 6
    assert IJ.progress == [pytest.approx(0.25 * k) for k in range(1, 7)]

    monkeypatch.setattr(edm, "_thread_interrupted", lambda: True)
    assert edm.EDM().make_float_edm(tall, 0, False) is None
    assert edm.EDM().make_float_edm(np.zeros((16, 16), dtype=np.uint8), 0, False) is None
    assert edm.EDM().make_float_edm(np.full((16, 16), 255, dtype=np.uint8), 0, False) is None


def test_edm_512_peak_ram_budget() -> None:
    """512x512 EDM peak `tracemalloc` stays far below the pre-optimization 7.94 MB baseline."""
    mask = _touching_cells(512)
    tracemalloc.start()
    dist = edm.EDM().make_float_edm(mask, 0, False)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert dist is not None and dist.shape == (512, 512)
    assert peak < 5.5 * 1024 * 1024, f"EDM 512x512 peak RAM regressed: {peak / 1e6:.2f} MB"


# ===========================================================================
# 3. Layer-A MaximumFinder bit-exactness, dynamic buffers, and RAM budget
# ===========================================================================


@pytest.mark.parametrize(
    "roi",
    [
        (0, 0, 17, 13),
        (3, 2, 10, 8),
        (0, 0, 5, 5),
        (12, 8, 5, 5),
        (16, 12, 1, 1),
        (5, 5, 0, 4),
    ],
)
def test_maximum_finder_within_plane_matches_is_within_without_mgrid(
    roi: tuple[int, int, int, int],
) -> None:
    """Border-slice `_within_plane` matches scalar `is_within` across all 8 directions and ROIs."""
    finder = mf.MaximumFinder()
    finder.make_direction_offsets(17, 13)
    rx, ry, rw, rh = roi
    for d in range(8):
        got = finder._within_plane(d, roi)
        expected = np.zeros((rh, rw), dtype=bool)
        for y in range(rh):
            for x in range(rw):
                expected[y, x] = finder.is_within(rx + x, ry + y, d)
        assert got.dtype == bool and np.array_equal(got, expected)


def test_true_edm_heights_strip_chunking_is_bit_exact() -> None:
    """Strip-chunked `_true_edm_heights` matches scalar IJ1 `trueEdmHeight` bit-for-bit across strips."""
    mask = _touching_cells(140, step=32, radius=18)
    dist = edm.EDM().make_float_edm(mask, 0, False)
    finder = mf.MaximumFinder()
    finder.make_direction_offsets(140, 140)
    got = mf._true_edm_heights(dist, finder.dir_offset, 140, 140)
    ref = _reference_true_edm_heights_scalar(dist)
    assert np.array_equal(got.view(np.uint32), ref.view(np.uint32))

    # Small edge shapes (< 3) return untouched copy
    tiny = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
    assert np.array_equal(mf._true_edm_heights(tiny, None, 2, 2), tiny)


def test_maximum_finder_large_plateau_dynamic_plist_and_strip_watershed() -> None:
    """Dynamic `p_list` growth (>4096 pixels), flat images, and non-EDM border promotion work cleanly."""
    # 1. Plateau > 4096 pixels triggers p_list doubling in _analyze_and_mark_maxima and _cleanup_maxima
    img = np.full((90, 90), 50.0, dtype=np.float32)  # 8100 pixels > initial p_cap=4096
    img[20, 20] = 100.0
    img[70, 70] = 60.0  # secondary maximum within tolerance=60 -> eliminated & cleaned up
    img[0, :] = 0.0
    img[-1, :] = 0.0
    img[:, 0] = 0.0
    img[:, -1] = 0.0
    seg = mf.MaximumFinder().find_maxima(
        img, 60.0, False, mf.NO_THRESHOLD, mf.SEGMENTED, False, False
    )
    assert seg is not None and seg.shape == (90, 90) and seg.dtype == np.uint8
    assert int((seg == 255).sum()) > 5000

    # 2. Flat uniform image (n_max == 0 fast-fill branch)
    flat = np.full((64, 64), 123, dtype=np.uint8)
    flat_tol = mf.MaximumFinder().find_maxima(
        flat, 10.0, False, mf.NO_THRESHOLD, mf.IN_TOLERANCE, False, False
    )
    assert flat_tol is not None and np.all(flat_tol == 255)

    # 3. Strip-crossing watershed (260x260 > 128-row strip) cuts necks cleanly and deterministically
    cells = _touching_cells(260)
    dist = edm.EDM().make_float_edm(cells, 0, False)
    ws_all = mf.MaximumFinder().find_maxima(
        dist, 0.5, False, mf.NO_THRESHOLD, mf.SEGMENTED, False, True
    )
    ws_no_edge = mf.MaximumFinder().find_maxima(
        dist, 0.5, False, mf.NO_THRESHOLD, mf.SEGMENTED, True, True
    )
    assert ws_all is not None and ws_no_edge is not None
    # Watershed splits touching cells by inserting 0-valued cuts inside the foreground mask
    cuts = (cells == 255) & (ws_all == 0)
    assert int(cuts.sum()) > 100
    assert int((ws_no_edge == 255).sum()) <= int((ws_all == 255).sum())


def test_maximum_finder_watershed_512_peak_ram_budget() -> None:
    """512x512 watershed peak `tracemalloc` stays far below the pre-optimization 20.19 MB baseline."""
    mask = _touching_cells(512)
    dist = edm.EDM().make_float_edm(mask, 0, False)
    tracemalloc.start()
    ws = mf.MaximumFinder().find_maxima(
        dist, 0.5, False, mf.NO_THRESHOLD, mf.SEGMENTED, False, True
    )
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert ws is not None and int(ws.sum()) == 51248880
    assert peak < 10.0 * 1024 * 1024, f"MF_WS 512x512 peak RAM regressed: {peak / 1e6:.2f} MB"


# ===========================================================================
# 4. Layer-B apply_tiled 3D Z-slab streaming and out_path= disk sinks
# ===========================================================================


def _box3d(tile: np.ndarray) -> np.ndarray:
    """Simple 3x3x3 box filter sensitive to Z/Y/X halos."""
    padded = np.pad(tile.astype(np.float64), 1, mode="edge")
    tz, ty, tx = tile.shape
    acc = np.zeros((tz, ty, tx), dtype=np.float64)
    for dz in range(3):
        for dy in range(3):
            for dx in range(3):
                acc += padded[dz : dz + tz, dy : dy + ty, dx : dx + tx]
    return (acc / 27.0).astype(np.float32)


def _reference_linear_3d(
    vol: np.ndarray,
    fn,
    tile_size: tuple[int, int, int],
    overlap: tuple[int, int, int],
) -> np.ndarray:
    """Full-volume float64 reference for linear feathering parity."""
    nz, h, w = vol.shape
    tz, ty, tx = tile_size
    oz, oy, ox = overlap
    num = np.zeros_like(vol, dtype=np.float64)
    den = np.zeros_like(vol, dtype=np.float64)
    out_dt = None
    for z0 in range(0, nz, tz):
        z1 = min(nz, z0 + tz)
        pz0, pz1 = max(0, z0 - oz), min(nz, z1 + oz)
        wz = volumes._tile_blend_1d_weights(z0, z1, pz0, pz1, nz)
        for y0 in range(0, h, ty):
            y1 = min(h, y0 + ty)
            py0, py1 = max(0, y0 - oy), min(h, y1 + oy)
            wy = volumes._tile_blend_1d_weights(y0, y1, py0, py1, h)
            for x0 in range(0, w, tx):
                x1 = min(w, x0 + tx)
                px0, px1 = max(0, x0 - ox), min(w, x1 + ox)
                wx = volumes._tile_blend_1d_weights(x0, x1, px0, px1, w)
                t_out = np.asarray(fn(vol[pz0:pz1, py0:py1, px0:px1].copy()))
                if out_dt is None:
                    out_dt = t_out.dtype
                wt = wz[:, None, None] * wy[None, :, None] * wx[None, None, :]
                num[pz0:pz1, py0:py1, px0:px1] += t_out.astype(np.float64) * wt
                den[pz0:pz1, py0:py1, px0:px1] += wt
    assert out_dt is not None
    return volumes._cast_to_dtype(num / np.maximum(den, 1e-12), out_dt)


@pytest.mark.parametrize(
    "tile_size,overlap",
    [
        ((4, 12, 14), (2, 4, 4)),
        ((4, 12, 14), (0, 0, 0)),
        ((2, 10, 10), (4, 3, 3)),  # ov_z > tile_z
        ((20, 40, 40), (2, 2, 2)),  # tile_size > volume shape
    ],
)
def test_apply_tiled_3d_streaming_matches_full_volume_crop_and_linear(
    tile_size: tuple[int, int, int],
    overlap: tuple[int, int, int],
    tmp_path: pathlib.Path,
) -> None:
    """Streaming Z-slab `apply_tiled` matches exact full-volume results in crop and linear modes."""
    rng = np.random.default_rng(77)
    vol = rng.uniform(0.0, 200.0, size=(12, 22, 26)).astype(np.float32)

    # Crop parity (with overlap >= 1 in all axes, matches full-frame _box3d)
    crop_arr = volumes.apply_tiled(vol, _box3d, tile_size=tile_size, overlap=overlap, blend="crop")
    if all(o >= 1 for o in overlap):
        np.testing.assert_allclose(crop_arr, _box3d(vol), rtol=1e-5, atol=1e-5)

    # Linear parity against full-volume reference
    ref_lin = _reference_linear_3d(vol, _box3d, tile_size, overlap)
    got_lin = volumes.apply_tiled(vol, _box3d, tile_size=tile_size, overlap=overlap, blend="linear")
    np.testing.assert_allclose(got_lin, ref_lin, rtol=1e-6, atol=1e-6)

    # VirtualStack-backed TIFF and Zarr disk sinks match in-memory linear output
    out_tif = tmp_path / "lin.ome.tif"
    out_zarr = tmp_path / "lin.ome.zarr"
    res_tif = volumes.apply_tiled(
        vol, _box3d, tile_size=tile_size, overlap=overlap, blend="linear", out_path=out_tif
    )
    try:
        assert isinstance(res_tif, ImagePlus) and res_tif.planes.is_virtual()
        assert res_tif.image_type == GRAY32
        np.testing.assert_allclose(api.to_numpy(res_tif), ref_lin, rtol=1e-6, atol=1e-6)
    finally:
        res_tif.close()

    res_zarr = volumes.apply_tiled(
        vol, _box3d, tile_size=tile_size, overlap=overlap, blend="linear", out_path=out_zarr
    )
    try:
        assert isinstance(res_zarr, ImagePlus) and res_zarr.planes.is_virtual()
        assert res_zarr.image_type == GRAY32
        np.testing.assert_allclose(api.to_numpy(res_zarr), ref_lin, rtol=1e-6, atol=1e-6)
    finally:
        res_zarr.close()


@pytest.mark.parametrize("blend", ["crop", "linear"])
@pytest.mark.parametrize("sink_ext", [None, ".ome.tif", ".ome.zarr"])
def test_apply_tiled_virtual_stack_reads_each_plane_exactly_once_in_order(
    blend: str, sink_ext: str | None, tmp_path: pathlib.Path
) -> None:
    """3D Z-slab streaming reads every plane of a `VirtualStack` at most once in ascending Z order."""
    vol = np.arange(16 * 24 * 28, dtype=np.uint16).reshape(1, 16, 1, 24, 28)
    spy = _SpyVirtualStack(vol, GRAY16)
    imp = ImagePlus("spy_vol", spy, image_type=GRAY16)
    cal = Calibration(pixel_width=0.25, pixel_height=0.25, pixel_depth=1.5)
    cal.set_unit("um")
    imp.set_calibration(cal)

    out_p = tmp_path / f"out_{blend}{sink_ext}" if sink_ext is not None else None
    res = volumes.apply_tiled(
        imp,
        lambda x: x + 3,
        tile_size=(4, 12, 14),
        overlap=(2, 4, 4),
        blend=blend,
        out_path=out_p,
    )
    try:
        assert spy.reads == [(0, z, 0) for z in range(16)]
        assert np.array_equal(api.to_numpy(res), vol[0, :, 0] + 3)
        assert res.calibration.pixel_width == pytest.approx(0.25)
        assert res.calibration.pixel_depth == pytest.approx(1.5)
        if out_p is not None:
            assert res.planes.is_virtual()
    finally:
        if hasattr(res, "close"):
            res.close()


def test_apply_tiled_disk_sink_hyperstack_rgb_2d_overwrite_and_abort(
    tmp_path: pathlib.Path,
) -> None:
    """Disk sinks handle 5D hyperstacks, RGB, 2D tiling, overwrites, and clean error rollback."""
    # 1. Multi-T, multi-C 5D hyperstack -> OME-TIFF and OME-Zarr preserving calibration & channel names
    raw5d = np.arange(2 * 6 * 2 * 16 * 20, dtype=np.uint16).reshape(2, 6, 2, 16, 20)
    imp5d = ImagePlus("hyper", ArrayPlanes(raw5d), image_type=GRAY16)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0, frame_interval=5.0)
    cal.set_unit("um")
    cal.set_time_unit("s")
    imp5d.set_calibration(cal)
    imp5d.set_prop("OME.ChannelNames", "DAPI\nGFP")

    for suffix in (".ome.tif", ".ome.zarr"):
        dest = tmp_path / f"hyper{suffix}"
        res = volumes.apply_tiled(
            imp5d,
            lambda x: x + 1,
            tile_size=(3, 8, 10),
            overlap=(1, 2, 2),
            blend="crop",
            out_path=dest,
        )
        try:
            assert res.planes.is_virtual()
            assert res.planes.shape == (2, 6, 2, 16, 20)
            assert np.array_equal(api.to_numpy(res, hyperstack=True), raw5d + 1)
            assert res.calibration.pixel_width == pytest.approx(0.5)
            assert res.calibration.pixel_depth == pytest.approx(2.0)
        finally:
            res.close()

    # 2. RGB 3D stack -> OME-TIFF stays COLOR_RGB
    rgb = np.zeros((4, 16, 20, 3), dtype=np.uint8)
    rgb[..., 0] = 10
    rgb[..., 1] = 20
    rgb[..., 2] = 30
    rgb_imp = api.from_numpy(rgb, rgb=True, title="rgb3d")
    rgb_tif = tmp_path / "rgb3d.tif"
    res_rgb = volumes.apply_tiled(
        rgb_imp,
        lambda x: x + 7,
        tile_size=(2, 8, 10),
        overlap=(1, 2, 2),
        blend="linear",
        out_path=rgb_tif,
    )
    try:
        assert res_rgb.planes.is_virtual()
        assert res_rgb.image_type == COLOR_RGB
        arr_rgb = api.to_numpy(res_rgb)
        assert np.all(arr_rgb[..., 0] == 17)
        assert np.all(arr_rgb[..., 1] == 27)
        assert np.all(arr_rgb[..., 2] == 37)
    finally:
        res_rgb.close()

    # 3. 2D tiling (scalar tile_size) + 2D ndarray -> disk sink + overwrite existing destination
    img2d = np.arange(16 * 20, dtype=np.uint8).reshape(16, 20)
    p2d = tmp_path / "plane2d.ome.tif"
    r1 = volumes.apply_tiled(img2d, lambda x: x, tile_size=8, overlap=2, out_path=p2d)
    try:
        assert r1.planes.is_virtual() and r1.image_type == GRAY8
        assert np.array_equal(api.to_numpy(r1), img2d)
    finally:
        r1.close()
    # Overwrite same path with modified content
    r2 = volumes.apply_tiled(img2d, lambda x: np.minimum(x, 100), tile_size=8, overlap=2, out_path=p2d)
    try:
        assert np.array_equal(api.to_numpy(r2), np.minimum(img2d, 100))
    finally:
        r2.close()

    # 4. float64 -> GRAY32 and bool -> GRAY8 coercion through disk sink + Zarr overwrite
    z_f64 = tmp_path / "f64.ome.zarr"
    r_f64 = volumes.apply_tiled(
        img2d, lambda x: x.astype(np.float64) * 0.5, tile_size=8, overlap=2, out_path=z_f64
    )
    try:
        assert r_f64.planes.is_virtual() and r_f64.image_type == GRAY32
        np.testing.assert_allclose(api.to_numpy(r_f64), img2d.astype(np.float32) * 0.5)
    finally:
        r_f64.close()
    # Overwrite existing .ome.zarr with bool output -> GRAY8 (0/255)
    r_bool = volumes.apply_tiled(
        img2d, lambda x: x > 100, tile_size=8, overlap=2, out_path=z_f64
    )
    try:
        assert r_bool.planes.is_virtual() and r_bool.image_type == GRAY8
        assert np.array_equal(api.to_numpy(r_bool), np.where(img2d > 100, 255, 0).astype(np.uint8))
    finally:
        r_bool.close()

    # 5. Atomic rollback on mid-stream failure preserves pre-existing file and leaves no temp clutter
    sentinel_bytes = p2d.read_bytes()
    calls = {"n": 0}

    def _boom(tile: np.ndarray) -> np.ndarray:
        calls["n"] += 1
        if calls["n"] >= 2:
            raise RuntimeError("boom mid-stream")
        return tile

    with pytest.raises(RuntimeError, match="boom mid-stream"):
        volumes.apply_tiled(img2d, _boom, tile_size=8, overlap=2, out_path=p2d)
    assert p2d.read_bytes() == sentinel_bytes
    assert not list(tmp_path.glob(".tmp_tiled_*"))

    calls["n"] = 0
    with pytest.raises(RuntimeError, match="boom mid-stream"):
        volumes.apply_tiled(img2d, _boom, tile_size=8, overlap=2, out_path=z_f64)
    assert not list(tmp_path.glob(".tmp_ome_zarr_*"))

    # 6. Validation errors on bad out_path
    with pytest.raises(ValueError, match="Unsupported out_path format"):
        volumes.apply_tiled(img2d, lambda x: x, out_path=tmp_path / "bad.png")
    with pytest.raises(ValueError, match="non-empty"):
        volumes.apply_tiled(img2d, lambda x: x, out_path="   ")
    with pytest.raises(TypeError, match="out_path"):
        volumes.apply_tiled(img2d, lambda x: x, out_path=True)  # type: ignore[arg-type]


def test_apply_tiled_o_slab_peak_ram_stays_bounded_as_depth_doubles(
    tmp_path: pathlib.Path,
) -> None:
    """Peak RAM of streaming `apply_tiled(..., out_path=...)` is O(slab), not O(volume)."""
    peaks: dict[tuple[int, str], int] = {}
    for nz in (32, 64):
        vol = np.random.default_rng(100 + nz).integers(0, 4096, size=(nz, 256, 256), dtype=np.uint16)
        src_tif = tmp_path / f"src_{nz}.tif"
        tifffile.imwrite(src_tif, vol, photometric="minisblack")
        for mode in ("crop", "linear"):
            out_tif = tmp_path / f"out_{nz}_{mode}.ome.tif"
            with virtual_stack.open_virtual_tiff(src_tif, cache_size=2) as v:
                tracemalloc.start()
                res = volumes.apply_tiled(
                    v,
                    lambda x: x + 1,
                    tile_size=(8, 128, 128),
                    overlap=(2, 16, 16),
                    blend=mode,
                    out_path=out_tif,
                )
                _, pk = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                res.close()
            peaks[(nz, mode)] = pk

    # Linear at 32x256x256 used 90.85 MB before streaming; now stays ~16.5 MB even at 64 slices!
    assert peaks[(32, "crop")] < 10.0 * 1024 * 1024
    assert peaks[(32, "linear")] < 22.0 * 1024 * 1024
    # Doubling volume depth (32 -> 64) must NOT double peak RAM (constant O(slab))
    assert peaks[(64, "crop")] < peaks[(32, "crop")] * 1.25
    assert peaks[(64, "linear")] < peaks[(32, "linear")] * 1.25
