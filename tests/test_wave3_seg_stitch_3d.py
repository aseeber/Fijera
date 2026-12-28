"""Comprehensive unit, analytical, and degenerate-input tests for Wave 3 Track 1:
3D nuclei/cytoplasm segmentation (`pyfiji.ext.segmentation`) and serpentine,
3D Z-stack, and 2D/3D stage-coordinate stitching (`pyfiji.ext.stitching`).
"""
from __future__ import annotations

import inspect
import math
import os
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext import segmentation, stitching
from pyfiji.ext.segmentation import (
    segment_cytoplasm,
    segment_cytoplasm_3d,
    segment_nuclei,
    segment_nuclei_3d,
)
from pyfiji.ext.stitching import (
    StitchResult,
    TilePlacement,
    order_tiles_grid,
    stitch_grid,
    stitch_stage_positions,
    warp_affine_2d,
)
from pyfiji.ij1 import color_processor
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


# ---------------------------------------------------------------------------
# Synthetic 2D / 3D generators
# ---------------------------------------------------------------------------


def _make_ellipsoids_3d(
    shape: tuple[int, int, int],
    specs: list[tuple[float, float, float, float, float, float, float]],
    *,
    bg: float = 0.0,
) -> np.ndarray:
    """Create a smooth 3D fluorescence volume of soft-edged ellipsoids.

    Each spec is `(cz, cy, cx, rz, ry, rx, amp)`.
    """
    d, h, w = shape
    zz, yy, xx = np.ogrid[0:d, 0:h, 0:w]
    vol = np.full(shape, bg, dtype=np.float64)
    for cz, cy, cx, rz, ry, rx, amp in specs:
        norm_r = np.sqrt(
            ((zz - cz) / rz) ** 2 + ((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2
        )
        shell = 1.0 / (1.0 + np.exp((norm_r - 1.0) * 6.0))
        vol = np.maximum(vol, bg + amp * shell)
    return vol


def _make_textured_2d(h: int, w: int, seed: int = 17) -> np.ndarray:
    """Create a smooth textured 2D field with blobs, ridges, and band-limited speckle."""
    rng = np.random.default_rng(seed)
    y = np.arange(h, dtype=np.float64)
    x = np.arange(w, dtype=np.float64)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    img = np.full((h, w), 60.0, dtype=np.float64)
    for _ in range(max(20, (h * w) // 500)):
        cy = rng.uniform(6.0, h - 6.0)
        cx = rng.uniform(6.0, w - 6.0)
        sig = rng.uniform(1.6, 4.0)
        amp = rng.uniform(60.0, 200.0)
        inv = 1.0 / (2.0 * sig * sig)
        img += (amp * np.exp(-((y - cy) ** 2) * inv))[:, None] * np.exp(-((x - cx) ** 2) * inv)[None, :]
    img += 20.0 * np.sin(0.21 * yy + 0.14 * xx) * np.cos(0.13 * yy - 0.19 * xx)
    noise_f = np.fft.fft2(rng.normal(0.0, 1.0, (h, w)))
    fy, fx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    lp = np.exp(-(fy * fy + fx * fx) / (2.0 * 0.15 * 0.15))
    img += 15.0 * np.real(np.fft.ifft2(noise_f * lp))
    return img


def _make_textured_3d(d: int, h: int, w: int, seed: int = 23) -> np.ndarray:
    """Create a textured 3D volume with distinct 3D Gaussian spheres and smooth volumetric texture."""
    rng = np.random.default_rng(seed)
    z = np.arange(d, dtype=np.float64)
    y = np.arange(h, dtype=np.float64)
    x = np.arange(w, dtype=np.float64)
    vol = np.full((d, h, w), 50.0, dtype=np.float64)
    n_blobs = max(24, (d * h * w) // 3500)
    for _ in range(n_blobs):
        cz = rng.uniform(2.0, max(2.5, d - 2.0))
        cy = rng.uniform(6.0, max(6.5, h - 6.0))
        cx = rng.uniform(6.0, max(6.5, w - 6.0))
        sz = rng.uniform(1.3, 2.8)
        sxy = rng.uniform(2.0, 4.5)
        amp = rng.uniform(80.0, 220.0)
        ez = np.exp(-((z - cz) ** 2) / (2.0 * sz * sz))
        ey = np.exp(-((y - cy) ** 2) / (2.0 * sxy * sxy))
        ex = np.exp(-((x - cx) ** 2) / (2.0 * sxy * sxy))
        vol += amp * ez[:, None, None] * ey[None, :, None] * ex[None, None, :]
    zz, yy, xx = np.mgrid[0:d, 0:h, 0:w].astype(np.float64)
    vol += 18.0 * np.sin(0.45 * zz + 0.17 * yy - 0.13 * xx) * np.cos(0.31 * zz - 0.15 * yy + 0.21 * xx)
    return vol


def _crop_2d(scene: np.ndarray, y0: float, x0: float, h: int, w: int) -> np.ndarray:
    """Subpixel crop of a 2D scene starting at `(y0, x0)`."""
    mat = np.array([[1.0, 0.0, -float(y0)], [0.0, 1.0, -float(x0)]], dtype=np.float64)
    return warp_affine_2d(scene, mat, output_shape=(h, w), order=1, cval=0.0)


def _crop_3d(vol: np.ndarray, z0: float, y0: float, x0: float, d: int, h: int, w: int) -> np.ndarray:
    """Trilinear sub-voxel crop of a 3D volume starting at continuous `(z0, y0, x0)`."""
    tz = np.arange(d, dtype=np.float64) + float(z0)
    ty = np.arange(h, dtype=np.float64) + float(y0)
    tx = np.arange(w, dtype=np.float64) + float(x0)
    vd, vh, vw = vol.shape
    tz_c = np.clip(tz, 0.0, float(vd - 1))
    ty_c = np.clip(ty, 0.0, float(vh - 1))
    tx_c = np.clip(tx, 0.0, float(vw - 1))
    z_lo = np.floor(tz_c).astype(np.intp)
    z_hi = np.minimum(z_lo + 1, vd - 1)
    fz = tz_c - z_lo
    y_lo = np.floor(ty_c).astype(np.intp)
    y_hi = np.minimum(y_lo + 1, vh - 1)
    fy = (ty_c - y_lo)[:, None]
    x_lo = np.floor(tx_c).astype(np.intp)
    x_hi = np.minimum(x_lo + 1, vw - 1)
    fx = (tx_c - x_lo)[None, :]

    out = np.empty((d, h, w), dtype=np.float64)
    for k in range(d):
        p0 = (
            (1.0 - fy) * (1.0 - fx) * vol[z_lo[k]][y_lo[:, None], x_lo[None, :]]
            + (1.0 - fy) * fx * vol[z_lo[k]][y_lo[:, None], x_hi[None, :]]
            + fy * (1.0 - fx) * vol[z_lo[k]][y_hi[:, None], x_lo[None, :]]
            + fy * fx * vol[z_lo[k]][y_hi[:, None], x_hi[None, :]]
        )
        if fz[k] == 0.0 or z_lo[k] == z_hi[k]:
            out[k] = p0
        else:
            p1 = (
                (1.0 - fy) * (1.0 - fx) * vol[z_hi[k]][y_lo[:, None], x_lo[None, :]]
                + (1.0 - fy) * fx * vol[z_hi[k]][y_lo[:, None], x_hi[None, :]]
                + fy * (1.0 - fx) * vol[z_hi[k]][y_hi[:, None], x_lo[None, :]]
                + fy * fx * vol[z_hi[k]][y_hi[:, None], x_hi[None, :]]
            )
            out[k] = (1.0 - fz[k]) * p0 + fz[k] * p1
    return out


# ---------------------------------------------------------------------------
# 1. Cross-track exact signatures, __all__, and zero-Qt / zero-executer contract
# ---------------------------------------------------------------------------


def test_cross_track_exact_signatures_and_exports() -> None:
    """All four Wave 3 Track 1 functions match the exact cross-track contract verbatim."""
    assert "segment_nuclei_3d" in segmentation.__all__
    assert "segment_cytoplasm_3d" in segmentation.__all__
    assert "stitch_stage_positions" in stitching.__all__
    assert "order_tiles_grid" in stitching.__all__

    sig_nuc = inspect.signature(segment_nuclei_3d)
    assert list(sig_nuc.parameters) == [
        "volume",
        "min_distance",
        "threshold",
        "sigma",
        "voxel_size",
        "min_volume",
        "max_volume",
    ]
    assert sig_nuc.parameters["volume"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    for kw in ("min_distance", "threshold", "sigma", "voxel_size", "min_volume", "max_volume"):
        assert sig_nuc.parameters[kw].kind is inspect.Parameter.KEYWORD_ONLY
    assert sig_nuc.parameters["min_distance"].default == 5
    assert sig_nuc.parameters["threshold"].default is None
    assert sig_nuc.parameters["sigma"].default == 1.0
    assert sig_nuc.parameters["voxel_size"].default == (1.0, 1.0, 1.0)
    assert sig_nuc.parameters["min_volume"].default == 20
    assert sig_nuc.parameters["max_volume"].default is None

    sig_cyto = inspect.signature(segment_cytoplasm_3d)
    assert list(sig_cyto.parameters) == [
        "volume",
        "nuclei_labels",
        "threshold",
        "sigma",
        "voxel_size",
        "max_distance",
        "min_volume",
    ]
    assert sig_cyto.parameters["volume"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert sig_cyto.parameters["nuclei_labels"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    for kw in ("threshold", "sigma", "voxel_size", "max_distance", "min_volume"):
        assert sig_cyto.parameters[kw].kind is inspect.Parameter.KEYWORD_ONLY
    assert sig_cyto.parameters["threshold"].default is None
    assert sig_cyto.parameters["sigma"].default == 1.0
    assert sig_cyto.parameters["voxel_size"].default == (1.0, 1.0, 1.0)
    assert sig_cyto.parameters["max_distance"].default is None
    assert sig_cyto.parameters["min_volume"].default == 20

    sig_stage = inspect.signature(stitch_stage_positions)
    assert list(sig_stage.parameters) == [
        "tiles",
        "positions",
        "pixel_size",
        "refine",
        "max_shift",
        "blend",
        "fill_value",
    ]
    assert sig_stage.parameters["tiles"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert sig_stage.parameters["positions"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    for kw in ("pixel_size", "refine", "max_shift", "blend", "fill_value"):
        assert sig_stage.parameters[kw].kind is inspect.Parameter.KEYWORD_ONLY
    assert sig_stage.parameters["pixel_size"].default == 1.0
    assert sig_stage.parameters["refine"].default is True
    assert sig_stage.parameters["max_shift"].default is None
    assert sig_stage.parameters["blend"].default == "linear"
    assert sig_stage.parameters["fill_value"].default == 0.0

    sig_ord = inspect.signature(order_tiles_grid)
    assert list(sig_ord.parameters) == ["tiles", "rows", "cols", "order", "start"]
    for pos in ("tiles", "rows", "cols"):
        assert sig_ord.parameters[pos].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    for kw in ("order", "start"):
        assert sig_ord.parameters[kw].kind is inspect.Parameter.KEYWORD_ONLY
    assert sig_ord.parameters["order"].default == "row_by_row"
    assert sig_ord.parameters["start"].default == "top_left"


def test_pure_layer_b_subprocess_zero_qt_and_zero_executer() -> None:
    """Running all new Wave 3 3D segmentation and stitching APIs imports zero Qt or executer."""
    code = (
        "import sys, numpy as np\n"
        "from pyfiji.ext import segmentation, stitching\n"
        "vol = np.zeros((10, 20, 20), dtype=np.float32)\n"
        "vol[2:8, 4:10, 4:10] = 200.0\n"
        "nuc = segmentation.segment_nuclei_3d(vol, min_distance=3, sigma=0.5, min_volume=10)\n"
        "cell = segmentation.segment_cytoplasm_3d(vol, nuc, sigma=0.5, min_volume=10)\n"
        "assert nuc.max() == 1 and cell.max() == 1\n"
        "grid = stitching.order_tiles_grid([vol, vol], 1, 2, order='snake_rows')\n"
        "r1 = stitching.stitch_grid(grid, overlap=0.2, compute_overlap=False)\n"
        "r2 = stitching.stitch_stage_positions([vol, vol], [(0, 0, 0), (0, 0, 12)], refine=False)\n"
        "assert r1.image.ndim == 3 and r2.image.ndim == 3\n"
        "bad = [m for m in sys.modules if m.startswith(('PySide6', 'shiboken6', 'pyfiji.ui')) or 'executer' in m]\n"
        "assert not bad, f'Forbidden imports: {bad}'\n"
        "print('OK')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert proc.stdout.strip() == "OK"


# ---------------------------------------------------------------------------
# 2. 3D Nuclei Segmentation (`segment_nuclei_3d`)
# ---------------------------------------------------------------------------


def test_segment_nuclei_2d_3d_error_hint() -> None:
    """Passing a 3D volume to 2D `segment_nuclei` / `segment_cytoplasm` hints the 3D APIs."""
    with pytest.raises(ValueError, match="segment_nuclei_3d"):
        segment_nuclei(np.zeros((6, 16, 16), dtype=np.float32))
    with pytest.raises(ValueError, match="segment_cytoplasm_3d"):
        segment_cytoplasm(np.zeros((6, 16, 16), dtype=np.int32))


def test_segment_nuclei_3d_touching_dumbbell_and_cluster_and_filtering() -> None:
    """Touching 3D dumbbell and 4-nucleus 3D cluster split accurately and deterministically."""
    # Touching 3D dumbbell along X (two radius-6 spheres separated by 9 voxels)
    db = _make_ellipsoids_3d(
        (24, 28, 40),
        [
            (12.0, 14.0, 15.0, 6.0, 6.0, 6.0, 220.0),
            (12.0, 14.0, 24.0, 6.0, 6.0, 6.0, 220.0),
        ],
        bg=10.0,
    )
    lbl = segment_nuclei_3d(db, min_distance=5, sigma=0.8, min_volume=20)
    assert lbl.dtype == np.int32
    assert lbl.shape == db.shape
    assert np.array_equal(np.unique(lbl), np.array([0, 1, 2], dtype=np.int32))
    assert lbl[12, 14, 15] == 1
    assert lbl[12, 14, 24] == 2
    # Determinism
    assert np.array_equal(lbl, segment_nuclei_3d(db, min_distance=5, sigma=0.8, min_volume=20))

    # 3D cluster of 4 touching spheres (including Z-stacked pair)
    cluster = _make_ellipsoids_3d(
        (30, 34, 34),
        [
            (9.0, 12.0, 12.0, 5.5, 5.5, 5.5, 200.0),
            (19.0, 12.0, 12.0, 5.5, 5.5, 5.5, 200.0),
            (14.0, 22.0, 12.0, 5.5, 5.5, 5.5, 200.0),
            (14.0, 17.0, 22.0, 5.5, 5.5, 5.5, 200.0),
        ],
        bg=5.0,
    )
    lbl_c = segment_nuclei_3d(cluster, min_distance=5, sigma=0.8, min_volume=30)
    assert np.array_equal(np.unique(lbl_c), np.array([0, 1, 2, 3, 4], dtype=np.int32))
    centers = [
        int(lbl_c[9, 12, 12]),
        int(lbl_c[19, 12, 12]),
        int(lbl_c[14, 22, 12]),
        int(lbl_c[14, 17, 22]),
    ]
    assert set(centers) == {1, 2, 3, 4}

    # Volume filtering removes tiny speck and giant artifact
    mixed = _make_ellipsoids_3d(
        (24, 32, 48),
        [
            (5.0, 6.0, 6.0, 1.5, 1.5, 1.5, 200.0),       # tiny speck (~15 vox)
            (12.0, 16.0, 20.0, 4.0, 4.0, 4.0, 200.0),    # medium nucleus (~268 vox)
            (12.0, 16.0, 38.0, 8.0, 8.0, 8.0, 200.0),    # giant blob (~2100 vox)
        ],
        bg=0.0,
    )
    lbl_f = segment_nuclei_3d(mixed, min_distance=4, sigma=0.5, min_volume=80, max_volume=700)
    assert np.array_equal(np.unique(lbl_f), np.array([0, 1], dtype=np.int32))
    assert lbl_f[12, 16, 20] == 1
    assert lbl_f[5, 6, 6] == 0
    assert lbl_f[12, 16, 38] == 0


def test_segment_nuclei_3d_anisotropic_voxel_size_and_imageplus_calibration() -> None:
    """Anisotropic Z spacing separates Z-stacked confocal nuclei and reads ImagePlus calibration."""
    # Confocal-style anisotropy: vz = 2.5 um, vy = vx = 1.0 um
    # Two oblate nuclei (physical radius 5.0 um -> rz = 2.0 slices, rxy = 5.0 px)
    # touching along Z at z = 6 and z = 10 (4 slices = 10.0 um apart).
    vol = _make_ellipsoids_3d(
        (18, 28, 28),
        [
            (6.0, 14.0, 14.0, 2.4, 5.5, 5.5, 200.0),
            (11.0, 14.0, 14.0, 2.4, 5.5, 5.5, 200.0),
        ],
        bg=5.0,
    )
    lbl_aniso = segment_nuclei_3d(
        vol, min_distance=5, sigma=1.0, voxel_size=(2.5, 1.0, 1.0), min_volume=20
    )
    assert np.array_equal(np.unique(lbl_aniso), np.array([0, 1, 2], dtype=np.int32))
    assert lbl_aniso[6, 14, 14] == 1
    assert lbl_aniso[11, 14, 14] == 2

    # Unit-scale invariance: scaling voxel_size uniformly by 0.2x gives identical labels
    lbl_um = segment_nuclei_3d(
        vol, min_distance=5, sigma=1.0, voxel_size=(0.5, 0.2, 0.2), min_volume=20
    )
    assert np.array_equal(lbl_um, lbl_aniso)

    # Explicit 3-tuple sigma works cleanly
    lbl_tuple_sig = segment_nuclei_3d(
        vol, min_distance=5, sigma=(0.4, 1.0, 1.0), voxel_size=(2.5, 1.0, 1.0), min_volume=20
    )
    assert np.array_equal(np.unique(lbl_tuple_sig), np.array([0, 1, 2], dtype=np.int32))

    # Calibrated ImagePlus automatically supplies voxel_size when default (1, 1, 1) is left
    cal = Calibration()
    cal.pixel_depth = 2.5
    cal.pixel_height = 1.0
    cal.pixel_width = 1.0
    cal.set_unit("um")
    imp = ImagePlus("zstack_nuc", ArrayPlanes(vol.astype(np.float32)), calibration=cal)
    lbl_imp = segment_nuclei_3d(imp, min_distance=5, sigma=1.0, min_volume=20)
    assert np.array_equal(lbl_imp, lbl_aniso)

    # Explicit voxel_size overrides ImagePlus calibration
    lbl_override = segment_nuclei_3d(
        imp, min_distance=6, sigma=0.0, voxel_size=(0.5, 1.0, 1.0), min_volume=20
    )
    # With vz=0.5, 5 Z slices is only 2.5 physical units (< min_distance*0.5=3.0) -> merges into 1
    assert int(lbl_override.max()) == 1

    # COLOR_RGB Z-stack ImagePlus also works
    u8 = np.clip(np.rint(vol), 0, 255).astype(np.uint8)
    packed = np.stack(
        [color_processor.pack_rgb(np.stack([u8[z], u8[z], u8[z]], axis=-1)) for z in range(u8.shape[0])],
        axis=0,
    )
    rgb_imp = ImagePlus("rgb_z", ArrayPlanes(packed), image_type=COLOR_RGB, calibration=cal)
    lbl_rgb = segment_nuclei_3d(rgb_imp, min_distance=5, sigma=1.0, min_volume=20)
    assert np.array_equal(np.unique(lbl_rgb), np.array([0, 1, 2], dtype=np.int32))


def test_segment_nuclei_3d_degenerate_and_validation() -> None:
    """Verify empty, constant, NaN/Inf, all-foreground, and invalid-arg behavior."""
    for shape in ((0, 8, 8), (4, 0, 8), (4, 8, 0)):
        out = segment_nuclei_3d(np.zeros(shape, dtype=np.float32))
        assert out.shape == shape and out.dtype == np.int32

    for trivial in (
        np.zeros((4, 8, 8)),
        np.full((4, 8, 8), 7.0),
        np.full((4, 8, 8), np.nan),
    ):
        out = segment_nuclei_3d(trivial, sigma=0.5)
        assert out.shape == trivial.shape and not out.any()

    # Single-slice (1, H, W) volume with 1 nucleus works
    one_z = np.zeros((1, 24, 24), dtype=np.float64)
    one_z[0, 6:18, 6:18] = 150.0
    lbl_1z = segment_nuclei_3d(one_z, min_distance=4, sigma=0.5, min_volume=20)
    assert lbl_1z.shape == (1, 24, 24) and int(lbl_1z.max()) == 1

    # All-foreground volume gated by min_volume / max_volume
    all_fg = np.full((3, 4, 4), 10.0)
    assert np.all(segment_nuclei_3d(all_fg, threshold=1.0, sigma=0.0, min_volume=10) == 1)
    assert not segment_nuclei_3d(all_fg, threshold=1.0, sigma=0.0, min_volume=100).any()
    assert not segment_nuclei_3d(all_fg, threshold=1.0, sigma=0.0, min_volume=1, max_volume=10).any()

    # Partial NaN/Inf raises zero warnings
    noisy = np.zeros((6, 12, 12), dtype=np.float64)
    noisy[1:5, 3:9, 3:9] = 100.0
    noisy[0, 0, 0] = np.nan
    noisy[5, 11, 11] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out_n = segment_nuclei_3d(noisy, sigma=0.5, min_distance=3, min_volume=5)
    assert out_n.dtype == np.int32

    # Validation errors
    v = np.zeros((4, 4, 4))
    with pytest.raises(ValueError):
        segment_nuclei_3d(np.zeros((8, 8)))
    with pytest.raises(ValueError):
        segment_nuclei_3d(np.zeros((2, 4, 4, 4)))
    for bad_kw in (
        {"min_distance": -1},
        {"min_distance": True},
        {"threshold": float("nan")},
        {"threshold": float("inf")},
        {"sigma": -1.0},
        {"sigma": (1.0, 1.0)},
        {"sigma": (1.0, -0.1, 1.0)},
        {"voxel_size": (1.0, 0.0, 1.0)},
        {"voxel_size": (1.0, 1.0)},
        {"min_volume": -1},
        {"min_volume": 50, "max_volume": 10},
    ):
        with pytest.raises(ValueError):
            segment_nuclei_3d(v, **bad_kw)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 3. 3D Cytoplasm Segmentation (`segment_cytoplasm_3d`)
# ---------------------------------------------------------------------------


def test_segment_cytoplasm_3d_expansion_voronoi_anisotropy_and_limits() -> None:
    """segment_cytoplasm_3d expands nuclear IDs anisotropically, respects max_distance & barriers."""
    shape = (18, 32, 44)
    nuc_vol = _make_ellipsoids_3d(
        shape,
        [
            (9.0, 16.0, 13.0, 3.0, 3.5, 3.5, 200.0),
            (9.0, 16.0, 31.0, 3.0, 3.5, 3.5, 200.0),
        ],
        bg=0.0,
    )
    nuc = segment_nuclei_3d(nuc_vol, min_distance=5, sigma=0.5, min_volume=20)
    assert np.array_equal(np.unique(nuc), np.array([0, 1, 2], dtype=np.int32))

    # Touching cytoplasm bodies spanning both cells
    cyto_vol = _make_ellipsoids_3d(
        shape,
        [
            (9.0, 16.0, 13.0, 6.0, 10.0, 11.0, 150.0),
            (9.0, 16.0, 31.0, 6.0, 10.0, 11.0, 150.0),
        ],
        bg=5.0,
    )
    cells = segment_cytoplasm_3d(cyto_vol, nuc, sigma=0.5, min_volume=20)
    assert cells.dtype == np.int32
    assert cells.shape == shape
    assert np.array_equal(np.unique(cells), np.array([0, 1, 2], dtype=np.int32))
    # Every nuclear voxel keeps its exact nuclear label
    assert np.all(cells[nuc == 1] == 1)
    assert np.all(cells[nuc == 2] == 2)
    # Cells grew strictly larger than nuclei
    assert int(np.sum(cells == 1)) > int(np.sum(nuc == 1)) * 2
    assert int(np.sum(cells == 2)) > int(np.sum(nuc == 2)) * 2
    # Bisector near x = 22 cleanly partitions the two cells
    assert cells[9, 16, 19] == 1
    assert cells[9, 16, 25] == 2
    # Outside cytoplasm remains background
    assert cells[0, 0, 0] == 0

    # Anisotropic max_distance check: single point nucleus at center of uniform cytoplasm
    uni = np.full((15, 25, 25), 100.0, dtype=np.float64)
    seed_nuc = np.zeros((15, 25, 25), dtype=np.int32)
    seed_nuc[7, 12, 12] = 5  # non-1 nuclear ID preserved!
    out_aniso = segment_cytoplasm_3d(
        uni,
        seed_nuc,
        threshold=10.0,
        sigma=0.0,
        voxel_size=(2.0, 1.0, 1.0),
        max_distance=4.0,
        min_volume=1,
    )
    assert set(np.unique(out_aniso).tolist()) == {0, 5}
    # Along X/Y (spacing 1.0), max_distance=4.0 reaches +-4 px; not +-5 px
    assert out_aniso[7, 12, 16] == 5 and out_aniso[7, 12, 17] == 0
    # Along Z (spacing 2.0), max_distance=4.0 reaches +-2 slices; not +-3 slices
    assert out_aniso[9, 12, 12] == 5 and out_aniso[10, 12, 12] == 0

    # max_distance=0.0 does not expand beyond nuclei
    out_zero = segment_cytoplasm_3d(
        uni, seed_nuc, threshold=10.0, sigma=0.0, max_distance=0.0, min_volume=1
    )
    assert np.array_equal(out_zero, seed_nuc)

    # Calibrated ImagePlus automatically applies calibration voxel_size
    cal = Calibration()
    cal.pixel_depth = 2.0
    cal.pixel_height = 1.0
    cal.pixel_width = 1.0
    cal.set_unit("um")
    uni_imp = ImagePlus("cyto", ArrayPlanes(uni.astype(np.float32)), calibration=cal)
    out_imp = segment_cytoplasm_3d(
        uni_imp, seed_nuc, threshold=10.0, sigma=0.0, max_distance=4.0, min_volume=1
    )
    assert np.array_equal(out_imp, out_aniso)


def test_segment_cytoplasm_3d_barriers_dark_nuclei_and_min_volume_id_preservation() -> None:
    """Expansion cannot cross background gaps, preserves dark nuclei, and retains surviving IDs."""
    # Two disconnected cytoplasm islands with a 4-voxel background gap between them
    cyto = np.zeros((10, 16, 26), dtype=np.float64)
    cyto[2:8, 3:13, 2:10] = 100.0   # left island
    cyto[2:8, 3:13, 14:24] = 100.0  # right island
    # Hollow out nucleus 1 location in cytoplasm channel to confirm nuclei are forced foreground
    cyto[4:6, 7:9, 5:7] = 0.0

    nuc = np.zeros((10, 16, 26), dtype=np.int32)
    nuc[4:6, 7:9, 5:7] = 1     # small island (total 8*10*6=480)
    nuc[5, 8, 18] = 2          # single-voxel nucleus inside right island (total 6*10*10=600)
    nuc[1, 1, 1] = 3           # isolated 1-voxel speck outside cytoplasm

    cells = segment_cytoplasm_3d(cyto, nuc, threshold=50.0, sigma=0.0, min_volume=10)
    # Speck 3 has volume 1 < 10 -> dropped, while 1 and 2 keep exact IDs 1 and 2
    assert set(np.unique(cells).tolist()) == {0, 1, 2}
    assert np.all(cells[nuc == 1] == 1)
    assert np.all(cells[2:8, 3:13, 2:10] == 1)
    assert np.all(cells[2:8, 3:13, 14:24] == 2)
    assert np.all(cells[:, :, 10:14] == 0)  # gap untouched

    # Filtering out ID 1 while keeping ID 2 preserves exact ID 2 (does not renumber to 1)
    cells_only_2 = segment_cytoplasm_3d(cyto, nuc, threshold=50.0, sigma=0.0, min_volume=500)
    assert set(np.unique(cells_only_2).tolist()) == {0, 2}
    assert np.all(cells_only_2[2:8, 3:13, 14:24] == 2)


def test_segment_cytoplasm_3d_degenerate_and_validation() -> None:
    """Empty, all-zero nuclei, non-finite volume, sparse IDs, and validation errors."""
    for shape in ((0, 4, 4), (4, 0, 4), (4, 4, 0)):
        out = segment_cytoplasm_3d(np.zeros(shape), np.zeros(shape, dtype=np.int32))
        assert out.shape == shape and out.dtype == np.int32

    assert not segment_cytoplasm_3d(
        np.ones((4, 6, 6)), np.zeros((4, 6, 6), dtype=np.int32)
    ).any()

    # Large sparse label ID works without giant bincount allocation
    vol = np.full((4, 6, 6), 50.0)
    sparse_nuc = np.zeros((4, 6, 6), dtype=np.int32)
    sparse_nuc[1:3, 2:4, 2:4] = 2_000_000
    out_sparse = segment_cytoplasm_3d(vol, sparse_nuc, threshold=10.0, sigma=0.0, min_volume=5)
    assert set(np.unique(out_sparse).tolist()) == {2_000_000}

    # NaN / Inf cytoplasm emits zero warnings
    bad_vol = np.full((5, 8, 8), 20.0)
    bad_vol[0, 0, 0] = np.nan
    bad_vol[4, 7, 7] = np.inf
    nuc_ok = np.zeros((5, 8, 8), dtype=np.int32)
    nuc_ok[2, 4, 4] = 1
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out_bad = segment_cytoplasm_3d(bad_vol, nuc_ok, sigma=0.5, min_volume=1)
    assert out_bad[2, 4, 4] == 1

    # Validation errors
    v = np.zeros((4, 4, 4))
    n = np.zeros((4, 4, 4), dtype=np.int32)
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(v, np.zeros((4, 4, 5), dtype=np.int32))
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(v, -np.ones((4, 4, 4), dtype=np.int32))
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(v, n, max_distance=-1.0)
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(v, n, max_distance=float("nan"))
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(v, n, min_volume=-1)
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(v, n, threshold=float("nan"))
    with pytest.raises(ValueError):
        segment_cytoplasm_3d(np.zeros((4, 4)), n)


# ---------------------------------------------------------------------------
# 4. Serpentine & Corner Grid Reordering (`order_tiles_grid`)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("order", ("row_by_row", "col_by_col", "snake_rows", "snake_cols"))
@pytest.mark.parametrize("start", ("top_left", "top_right", "bottom_left", "bottom_right"))
def test_order_tiles_grid_all_16_combinations(order: str, start: str) -> None:
    """Every (order, start) combination forms an exact bijection with correct start & adjacency."""
    rows, cols = 3, 4
    tiles = list(range(rows * cols))
    grid = order_tiles_grid(tiles, rows, cols, order=order, start=start)
    assert len(grid) == rows
    assert all(len(row) == cols for row in grid)

    # Exact bijection: every index 0..11 appears once
    pos_of: dict[int, tuple[int, int]] = {}
    for r in range(rows):
        for c in range(cols):
            val = grid[r][c]
            assert val not in pos_of
            pos_of[val] = (r, c)
    assert set(pos_of) == set(tiles)

    # First acquired tile sits at the requested start corner
    expected_start = {
        "top_left": (0, 0),
        "top_right": (0, cols - 1),
        "bottom_left": (rows - 1, 0),
        "bottom_right": (rows - 1, cols - 1),
    }[start]
    assert pos_of[0] == expected_start

    # Serpentine orders always step by Manhattan distance 1 between consecutive tiles
    if order in ("snake_rows", "snake_cols"):
        for k in range(len(tiles) - 1):
            r0, c0 = pos_of[k]
            r1, c1 = pos_of[k + 1]
            assert abs(r1 - r0) + abs(c1 - c0) == 1


def test_order_tiles_grid_exact_layouts_and_stitch_integration() -> None:
    """Verify explicit 2x3 layouts, validation errors, and serpentine -> stitch_grid round-trip."""
    t = list(range(6))
    assert order_tiles_grid(t, 2, 3, order="row_by_row", start="top_left") == [
        [0, 1, 2],
        [3, 4, 5],
    ]
    assert order_tiles_grid(t, 2, 3, order="snake_rows", start="top_left") == [
        [0, 1, 2],
        [5, 4, 3],
    ]
    assert order_tiles_grid(t, 2, 3, order="col_by_col", start="top_left") == [
        [0, 2, 4],
        [1, 3, 5],
    ]
    assert order_tiles_grid(t, 2, 3, order="snake_cols", start="top_left") == [
        [0, 3, 4],
        [1, 2, 5],
    ]
    assert order_tiles_grid(t, 2, 3, order="snake_rows", start="bottom_right") == [
        [3, 4, 5],
        [2, 1, 0],
    ]

    # End-to-end serpentine acquisition -> order_tiles_grid -> stitch_grid
    scene = _make_textured_2d(260, 340, seed=41)
    tile_h, tile_w = 96, 96
    overlap = 0.2
    step = tile_h * (1.0 - overlap)
    # Acquire 2x3 tiles in snake_rows starting from top_right:
    # (0,2), (0,1), (0,0), (1,0), (1,1), (1,2)
    acq_coords = [(0, 2), (0, 1), (0, 0), (1, 0), (1, 1), (1, 2)]
    acquired = [
        _crop_2d(scene, 20.0 + r * step, 20.0 + c * step, tile_h, tile_w).astype(np.float32)
        for r, c in acq_coords
    ]
    grid = order_tiles_grid(acquired, 2, 3, order="snake_rows", start="top_right")
    res = stitch_grid(grid, overlap=overlap, compute_overlap=True, blend="linear")
    assert res.rms_residual < 0.3
    gt = _crop_2d(scene, 20.0, 20.0, res.image.shape[0], res.image.shape[1])
    corr = float(np.corrcoef(res.image[8:-8, 8:-8].ravel(), gt[8:-8, 8:-8].ravel())[0, 1])
    assert corr > 0.998

    # Validation
    with pytest.raises(ValueError):
        order_tiles_grid([1, 2, 3], 2, 2)
    with pytest.raises(ValueError):
        order_tiles_grid([1], 0, 1)
    with pytest.raises(ValueError):
        order_tiles_grid([1], True, 1)
    with pytest.raises(ValueError):
        order_tiles_grid([1], 1, 1, order="diagonal")
    with pytest.raises(ValueError):
        order_tiles_grid([1], 1, 1, start="center")
    with pytest.raises(ValueError):
        order_tiles_grid("abcd", 2, 2)


# ---------------------------------------------------------------------------
# 5. 3D Z-Stack Grid Stitching (`stitch_grid` on 3D volumes & ImagePlus)
# ---------------------------------------------------------------------------


def test_stitch_grid_3d_numpy_and_imageplus_zstack() -> None:
    """stitch_grid stitches 2x2 3D (Z, H, W) tiles and Z-stack ImagePlus consistently across Z."""
    vol = _make_textured_3d(8, 220, 220, seed=52)
    tile_h, tile_w = 96, 96
    overlap = 0.2
    nom = tile_h * (1.0 - overlap)
    jitters = {
        (0, 0): (0.0, 0.0),
        (0, 1): (2.1, -2.6),
        (1, 0): (-1.8, 2.4),
        (1, 1): (1.4, -1.9),
    }

    grid_np: list[list[np.ndarray]] = []
    for r in range(2):
        row = []
        for c in range(2):
            jy, jx = jitters[(r, c)]
            tile = _crop_3d(vol, 0.0, 20.0 + r * nom + jy, 20.0 + c * nom + jx, 8, tile_h, tile_w)
            row.append(tile.astype(np.float32))
        grid_np.append(row)

    res = stitch_grid(grid_np, overlap=overlap, compute_overlap=True, blend="linear")
    assert isinstance(res, StitchResult)
    assert isinstance(res.image, np.ndarray)
    assert res.image.ndim == 3 and res.image.shape[0] == 8
    assert res.image.dtype == np.float32
    assert res.rms_residual < 0.5
    for (r, c), (jy, jx) in jitters.items():
        pl = res.placements[(r, c)]
        assert math.hypot(pl.y - (r * nom + jy), pl.x - (c * nom + jx)) < 0.5

    min_y = min(p.y for p in res.placements.values())
    min_x = min(p.x for p in res.placements.values())
    gt = _crop_3d(vol, 0.0, 20.0 + min_y, 20.0 + min_x, 8, res.image.shape[1], res.image.shape[2])
    for z in range(8):
        corr_z = float(
            np.corrcoef(res.image[z, 8:-8, 8:-8].ravel(), gt[z, 8:-8, 8:-8].ravel())[0, 1]
        )
        assert corr_z > 0.995, f"Z plane {z} correlation too low: {corr_z:.4f}"

    # Calibrated Z-stack ImagePlus preserves nZ, calibration, LUTs, and properties
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.pixel_depth = 0.8
    cal.set_unit("um")
    lut_c = Lut(
        np.stack([np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8), np.arange(256, dtype=np.uint8)], axis=1),
        min=0.0,
        max=600.0,
    )
    grid_imp = [
        [
            ImagePlus(
                f"z_{r}_{c}",
                ArrayPlanes(np.clip(np.rint(grid_np[r][c]), 0, 65535).astype(np.uint16)),
                image_type=GRAY16,
                luts=[lut_c],
                calibration=cal,
            )
            for c in range(2)
        ]
        for r in range(2)
    ]
    grid_imp[0][0].set_prop("ZStitch", "Wave3")
    res_imp = stitch_grid(grid_imp, overlap=overlap, compute_overlap=True, blend="cosine")
    assert isinstance(res_imp.image, ImagePlus)
    assert res_imp.image.planes.shape[1] == 8
    assert res_imp.image.image_type == GRAY16
    assert res_imp.image.calibration.pixel_depth == pytest.approx(0.8)
    assert res_imp.image.calibration.pixel_width == pytest.approx(0.25)
    assert res_imp.image.get_prop("ZStitch") == "Wave3"
    assert np.array_equal(res_imp.image.luts[0].palette, lut_c.palette)

    # Small Z (Z=3) and mismatched Z depth validation
    small_z = [
        [grid_np[0][0][:3], grid_np[0][1][:3]],
    ]
    res_small = stitch_grid(small_z, overlap=overlap, compute_overlap=False, blend="max")
    assert res_small.image.shape[0] == 3

    with pytest.raises(ValueError, match="Z depth"):
        stitch_grid([[grid_np[0][0][:4], grid_np[0][1][:6]]])
    with pytest.raises(ValueError):
        stitch_grid([[grid_np[0][0], grid_np[0][1][0]]])


# ---------------------------------------------------------------------------
# 6. Stage-Coordinate 2D & 3D Stitching (`stitch_stage_positions`)
# ---------------------------------------------------------------------------


def test_stitch_stage_positions_2d_physical_refine_max_shift_and_islands() -> None:
    """2D stage stitching handles physical pixel_size, L-shape, max_shift, refine=False, and islands."""
    scene = _make_textured_2d(320, 360, seed=63)
    tile_h, tile_w = 96, 96
    # Non-rectangular L-shaped 3-tile arrangement in pixel coordinates:
    true_px = [(20.0, 20.0), (22.4, 93.2), (94.3, 18.7)]
    # Nominal stage coordinates with +-3 px error, expressed in micrometers at pixel_size=(0.5, 0.25)
    py_um, px_um = 0.5, 0.25
    nom_px = [(20.0, 20.0), (20.0, 96.0), (96.0, 20.0)]
    stage_um = [(y * py_um, x * px_um) for y, x in nom_px]
    tiles = [_crop_2d(scene, y, x, tile_h, tile_w).astype(np.float32) for y, x in true_px]

    res = stitch_stage_positions(
        tiles,
        stage_um,
        pixel_size=(py_um, px_um),
        refine=True,
        max_shift=8,
        blend="linear",
        fill_value=-1.0,
    )
    assert isinstance(res, StitchResult)
    assert isinstance(res.image, np.ndarray) and res.image.dtype == np.float32
    assert len(res.placements) == 3
    assert res.rms_residual < 0.4

    # Relative displacements from tile 0 match true subpixel positions within < 0.5 px
    p0 = res.placements[(0, 0)]
    for i in range(1, 3):
        pi = res.placements[(0, i)]
        dy_true = true_px[i][0] - true_px[0][0]
        dx_true = true_px[i][1] - true_px[0][1]
        assert math.hypot((pi.y - p0.y) - dy_true, (pi.x - p0.x) - dx_true) < 0.5

    # Uncovered bottom-right corner of L-shape uses fill_value
    assert res.image[-2, -2] == pytest.approx(-1.0)

    # refine=False uses exact nominal positions and rms_residual == 0.0
    res_nom = stitch_stage_positions(
        tiles, stage_um, pixel_size=(py_um, px_um), refine=False, blend="overwrite"
    )
    assert res_nom.rms_residual == 0.0
    assert res_nom.placements[(0, 1)].x == pytest.approx(96.0)
    assert res_nom.placements[(0, 2)].y == pytest.approx(96.0)

    # max_shift=0 freezes offsets at nominal; max_shift=1 bounds pairwise adjustment <= 1.0 px
    res_ms0 = stitch_stage_positions(
        tiles, stage_um, pixel_size=(py_um, px_um), refine=True, max_shift=0
    )
    assert res_ms0.placements[(0, 1)].x == pytest.approx(96.0)
    res_ms1_pair = stitch_stage_positions(
        tiles[:2], stage_um[:2], pixel_size=(py_um, px_um), refine=True, max_shift=1
    )
    assert abs((res_ms1_pair.placements[(0, 1)].x - res_ms1_pair.placements[(0, 0)].x) - 76.0) <= 1.0 + 1e-6
    assert abs((res_ms1_pair.placements[(0, 1)].y - res_ms1_pair.placements[(0, 0)].y) - 0.0) <= 1.0 + 1e-6

    # Disconnected islands preserve relative stage offset and fill gap with fill_value
    t_a = np.full((20, 20), 100.0, dtype=np.float32)
    t_b = np.full((20, 20), 200.0, dtype=np.float32)
    res_isl = stitch_stage_positions(
        [t_a, t_b],
        [(1000.0, 2000.0), (1000.0, 2040.0)],  # large stage origin, 20 px empty gap between tiles
        pixel_size=1.0,
        refine=True,
        blend="linear",
        fill_value=-5.0,
    )
    assert res_isl.image.shape == (20, 60)
    assert np.allclose(res_isl.image[:, :20], 100.0)
    assert np.allclose(res_isl.image[:, 20:40], -5.0)
    assert np.allclose(res_isl.image[:, 40:], 200.0)

    # ImagePlus 2D stage stitching preserves calibration
    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.set_unit("um")
    imp_tiles = [
        ImagePlus(f"s_{i}", ArrayPlanes(t), calibration=cal) for i, t in enumerate(tiles)
    ]
    res_imp = stitch_stage_positions(
        imp_tiles, [(y * 0.5, x * 0.5) for y, x in nom_px], pixel_size=0.5, refine=True
    )
    assert isinstance(res_imp.image, ImagePlus)
    assert res_imp.image.calibration.pixel_width == pytest.approx(0.5)


def test_stitch_stage_positions_3d_overlap_refinement_and_blending() -> None:
    """3D (z, y, x) stage stitching refines Z/Y/X offsets accurately and blends smoothly in 3D."""
    vol = _make_textured_3d(28, 128, 148, seed=71)
    td, th, tw = 16, 64, 64

    # 3 overlapping 3D tiles overlapping in BOTH Z and XY with sub-voxel jitter
    true_pos = [
        (4.0, 20.0, 20.0),
        (6.4, 21.6, 62.3),   # shifted in Z (+2.4), Y (+1.6), X (+42.3)
        (5.3, 61.7, 21.4),   # shifted in Z (+1.3), Y (+41.7), X (+1.4)
    ]
    # Stage coordinates with +-2 voxel errors, in physical units with pixel_size=(2.0, 0.5, 0.5)
    pz_s, py_s, px_s = 2.0, 0.5, 0.5
    nom_pos = [
        (4.0, 20.0, 20.0),
        (5.0, 20.0, 64.0),
        (6.0, 64.0, 20.0),
    ]
    stage_phys = [(z * pz_s, y * py_s, x * px_s) for z, y, x in nom_pos]
    tiles_3d = [_crop_3d(vol, z, y, x, td, th, tw).astype(np.float32) for z, y, x in true_pos]

    res = stitch_stage_positions(
        tiles_3d,
        stage_phys,
        pixel_size=(pz_s, py_s, px_s),
        refine=True,
        max_shift=6,
        blend="linear",
        fill_value=0.0,
    )
    assert isinstance(res, StitchResult)
    assert isinstance(res.image, np.ndarray)
    assert res.image.ndim == 3 and res.image.dtype == np.float32
    assert res.rms_residual < 0.5

    p0 = res.placements[(0, 0)]
    for i in range(1, 3):
        pi = res.placements[(0, i)]
        dz_true = true_pos[i][0] - true_pos[0][0]
        dy_true = true_pos[i][1] - true_pos[0][1]
        dx_true = true_pos[i][2] - true_pos[0][2]
        assert (pi.z - p0.z) == pytest.approx(dz_true, abs=0.5)
        assert (pi.y - p0.y) == pytest.approx(dy_true, abs=0.5)
        assert (pi.x - p0.x) == pytest.approx(dx_true, abs=0.5)

    # Check blended 3D volume accuracy in covered core of tile 0 + tile 1 overlap
    min_z = min(p.z for p in res.placements.values())
    min_y = min(p.y for p in res.placements.values())
    min_x = min(p.x for p in res.placements.values())
    gt = _crop_3d(vol, min_z, min_y, min_x, *res.image.shape)
    # Region well inside tile 0 & tile 1 union
    sub_out = res.image[3:14, 24:56, 24:96]
    sub_gt = gt[3:14, 24:56, 24:96]
    corr = float(np.corrcoef(sub_out.ravel(), sub_gt.ravel())[0, 1])
    assert corr > 0.99

    # Test smooth 3D linear vs cosine vs max vs overwrite blending along Z and X overlap
    c1 = np.full((12, 20, 20), 200.0, dtype=np.float32)
    c2 = np.full((12, 20, 20), 100.0, dtype=np.float32)
    r_lin = stitch_stage_positions([c1, c2], [(0, 0, 0), (6, 0, 0)], refine=False, blend="linear")
    r_cos = stitch_stage_positions([c1, c2], [(0, 0, 0), (6, 0, 0)], refine=False, blend="cosine")
    r_max = stitch_stage_positions([c1, c2], [(0, 0, 0), (6, 0, 0)], refine=False, blend="max")
    r_ovw = stitch_stage_positions([c1, c2], [(0, 0, 0), (6, 0, 0)], refine=False, blend="overwrite")
    assert r_lin.image.shape == (18, 20, 20)
    # Linear Z-overlap transition monotonically decreases from ~200 to ~100
    z_prof_lin = r_lin.image[6:12, 10, 10]
    assert np.all(np.diff(z_prof_lin) <= 1e-4)
    assert z_prof_lin[0] > 160.0 and z_prof_lin[-1] < 140.0
    assert not np.allclose(z_prof_lin, r_cos.image[6:12, 10, 10], atol=1e-2)
    assert np.allclose(r_max.image[6:12, :, :], 200.0)
    assert np.allclose(r_ovw.image[6:18, :, :], 100.0)

    # Also verify 3D Z-stack ImagePlus tiles with 3D positions
    cal = Calibration()
    cal.pixel_depth = 2.0
    cal.pixel_height = 0.5
    cal.pixel_width = 0.5
    cal.set_unit("um")
    imp_3d = [ImagePlus(f"v_{i}", ArrayPlanes(t), calibration=cal) for i, t in enumerate(tiles_3d)]
    res_imp_3d = stitch_stage_positions(
        imp_3d, stage_phys, pixel_size=(pz_s, py_s, px_s), refine=True, max_shift=6
    )
    assert isinstance(res_imp_3d.image, ImagePlus)
    assert res_imp_3d.image.planes.shape[1] == res.image.shape[0]
    assert res_imp_3d.image.calibration.pixel_depth == pytest.approx(2.0)

    # Fixed-Z 3D tiles with 2D (y, x) stage positions also stitch into 3D (Z, H_out, W_out)
    res_2d_pos_3d = stitch_stage_positions(
        [vol[:6, 0:48, 0:48], vol[:6, 0:48, 36:84]],
        [(0.0, 0.0), (0.0, 36.0)],
        refine=True,
    )
    assert res_2d_pos_3d.image.shape[0] == 6


def test_stitch_stage_positions_degenerate_and_validation() -> None:
    """Single tile, constant/NaN/Inf tiles, empty shapes, and all invalid arguments."""
    t2 = np.arange(64, dtype=np.float32).reshape(8, 8)
    r1 = stitch_stage_positions([t2], [(5.0, 10.0)])
    assert np.array_equal(r1.image, t2) and r1.rms_residual == 0.0

    t3 = np.arange(128, dtype=np.float32).reshape(2, 8, 8)
    r3 = stitch_stage_positions([t3], [(1.0, 2.0, 3.0)])
    assert np.array_equal(r3.image, t3) and r3.rms_residual == 0.0
    assert r3.placements[(0, 0)] == TilePlacement(row=0, col=0, y=2.0, x=3.0, confidence=1.0, z=1.0)

    # Constant and NaN/Inf tiles fall back cleanly to nominal with zero warnings
    const3 = np.full((6, 12, 12), 5.0)
    bad3 = const3.copy()
    bad3[0, 0, 0] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r_const = stitch_stage_positions([const3, const3], [(0, 0, 0), (0, 0, 8)], refine=True)
        r_nan = stitch_stage_positions([const3, bad3], [(0, 0, 0), (0, 0, 8)], refine=True)
    assert r_const.image.shape == (6, 12, 20)
    assert r_nan.image.shape == (6, 12, 20)

    # Empty 3D volume handled gracefully
    r_emp = stitch_stage_positions([np.zeros((0, 6, 6), dtype=np.float32)], [(0, 0, 0)])
    assert r_emp.image.shape == (0, 6, 6)

    # Validation errors
    with pytest.raises(ValueError):
        stitch_stage_positions([], [])
    with pytest.raises(ValueError):
        stitch_stage_positions([t2, t2], [(0, 0)])
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0,)])
    with pytest.raises(ValueError):
        stitch_stage_positions([t2, t2], [(0, 0), (0, 0, 0)])
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(float("nan"), 0.0)])
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0.0, 0.0)], pixel_size=0.0)
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0.0, 0.0)], pixel_size=(1.0, 1.0, 1.0))
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0.0, 0.0)], max_shift=-1)
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0.0, 0.0)], max_shift=True)
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0.0, 0.0)], blend="invalid")
    with pytest.raises(ValueError):
        stitch_stage_positions([t2], [(0.0, 0.0, 0.0)])  # 2D tile with 3D pos
