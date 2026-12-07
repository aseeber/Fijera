"""Comprehensive tests for `pyfiji.ext.profiling` (B40-3)."""
from __future__ import annotations

import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import profiling
from pyfiji.ext.profiling import (
    DirectionalityResult,
    KymographVelocityResult,
    OrientationField,
    RadialProfileResult,
    azimuthal_profile,
    build_kymograph,
    directionality_histogram,
    estimate_kymograph_velocities,
    radial_profile,
    structure_tensor_orientation,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.roi import FREELINE, LINE, POLYLINE, RECTANGLE, Roi, line_roi

_REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_puncta_stack_along_polyline(
    shape_thw: tuple[int, int, int],
    polyline_yx: np.ndarray,
    speeds_px_per_frame: list[tuple[float, float, float]],
    *,
    spot_sigma: float = 1.2,
    perp_offset: float = 0.0,
) -> np.ndarray:
    """Synthesize `(T, H, W)` stack with Gaussian puncta moving along `polyline_yx`.

    Each entry in `speeds_px_per_frame` is `(s0, v, amplitude)`.
    """
    n_t, h, w = shape_thw
    diffs = np.diff(polyline_yx, axis=0)
    seg_lens = np.hypot(diffs[:, 0], diffs[:, 1])
    cum_s = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total_len = float(cum_s[-1])

    yy, xx = np.mgrid[:h, :w]
    yy_f = yy.astype(np.float64)
    xx_f = xx.astype(np.float64)

    stack = np.zeros((n_t, h, w), dtype=np.float32)
    inv_2s2 = 0.5 / (spot_sigma * spot_sigma)

    for t in range(n_t):
        frame = np.zeros((h, w), dtype=np.float64)
        for s0, v, amp in speeds_px_per_frame:
            s = float(np.clip(s0 + v * t, 0.0, total_len))
            idx = int(np.clip(np.searchsorted(cum_s[1:], s, side="right"), 0, len(seg_lens) - 1))
            frac = (s - cum_s[idx]) / seg_lens[idx]
            pt = polyline_yx[idx] + frac * diffs[idx]
            tang = diffs[idx] / seg_lens[idx]
            norm = np.array([-tang[1], tang[0]])
            cy, cx = pt + perp_offset * norm
            d2 = (yy_f - cy) ** 2 + (xx_f - cx) ** 2
            frame += amp * np.exp(-d2 * inv_2s2)
        stack[t] = frame.astype(np.float32)
    return stack


def test_display_free_and_pure_numpy_subprocess():
    """Importing and running `pyfiji.ext.profiling` works with `PySide6` blocked and no SciPy/skimage/PIL."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "from pyfiji.ext import profiling; "
        "stack = np.zeros((10, 24, 24), dtype=np.float32); "
        "stack[np.arange(10), 12, np.arange(5, 15)] = 100.0; "
        "kymo = profiling.build_kymograph(stack, [(12, 2), (12, 20)], line_width=3); "
        "vel = profiling.estimate_kymograph_velocities(kymo); "
        "rp = profiling.radial_profile(stack[0]); "
        "ang, az = profiling.azimuthal_profile(stack[0]); "
        "field = profiling.structure_tensor_orientation(kymo, degrees=True); "
        "dh = profiling.directionality_histogram(field); "
        "assert kymo.shape[0] == 10 and kymo.dtype == np.float32; "
        "assert isinstance(vel.dominant_velocity, float) and rp.counts.sum() == 24 * 24; "
        "assert len(ang) == 36 and len(az) == 36 and field.orientation.shape == kymo.shape; "
        "assert 0.0 <= dh.order_parameter <= 1.0; "
        "bad = [m for m in sys.modules if m.startswith(('scipy', 'skimage', 'PIL'))]; "
        "assert not bad, f'Unexpected forbidden imports: {bad}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_files_use_lf_only_line_endings():
    """Write-set files must contain zero CRLF (`\\r\\n`) byte sequences."""
    for rel in ("src/pyfiji/ext/profiling.py", "tests/test_profiling_b40.py"):
        path = _REPO_ROOT / rel
        assert path.exists(), f"Missing {path}"
        assert b"\r\n" not in path.read_bytes(), f"CRLF detected in {rel}"


def test_build_kymograph_curved_polyline_widths_and_summaries():
    """Multi-segment bent polyline kymograph captures on-path and off-centerline puncta."""
    # Curved 4-segment arc in (y, x)
    poly_yx = np.array(
        [
            [10.0, 8.0],
            [10.0, 24.0],
            [18.0, 36.0],
            [32.0, 42.0],
            [44.0, 42.0],
        ],
        dtype=np.float64,
    )
    n_t = 24
    # Punctum offset 1.5 px perpendicular to the polyline centerline
    stack_off = _make_puncta_stack_along_polyline(
        (n_t, 56, 56),
        poly_yx,
        [(6.0, 1.5, 100.0)],
        spot_sigma=0.7,
        perp_offset=1.6,
    )
    kymo_w1 = build_kymograph(stack_off, poly_yx, line_width=1, summary="mean")
    kymo_w5_mean = build_kymograph(stack_off, poly_yx, line_width=5, summary="mean")
    kymo_w5_max = build_kymograph(stack_off, poly_yx, line_width=5, summary="max")
    kymo_w5_sum = build_kymograph(stack_off, poly_yx, line_width=5, summary="sum")
    kymo_w5_med = build_kymograph(stack_off, poly_yx, line_width=5, summary="median")

    assert isinstance(kymo_w1, np.ndarray)
    assert kymo_w1.dtype == np.float32
    assert kymo_w1.shape[0] == n_t
    assert kymo_w5_mean.shape == kymo_w1.shape

    # line_width=5 captures the off-centerline punctum much more strongly than line_width=1.
    assert float(np.max(kymo_w5_max)) > 80.0
    assert float(np.max(kymo_w5_max)) > 4.0 * float(np.max(kymo_w1))
    assert float(np.max(kymo_w5_mean)) > 2.0 * float(np.max(kymo_w1))
    assert np.allclose(kymo_w5_sum, kymo_w5_mean * 5.0, rtol=1e-5)
    assert float(np.max(kymo_w5_med)) >= 0.0

    # `coord_order="xy"` must produce the exact same kymograph as swapped `(y, x)` points.
    poly_xy = poly_yx[:, [1, 0]]
    kymo_xy = build_kymograph(stack_off, poly_xy, line_width=5, summary="mean", coord_order="xy")
    assert np.allclose(kymo_xy, kymo_w5_mean, atol=1e-5)

    # `step=2.0` halves the arc-length sample count (approx).
    kymo_step2 = build_kymograph(stack_off, poly_yx, line_width=5, step=2.0)
    assert kymo_step2.shape[0] == n_t
    assert kymo_step2.shape[1] < kymo_w1.shape[1]


def test_build_kymograph_imageplus_and_rois():
    """`build_kymograph` handles `ImagePlus` calibration and `LINE`/`POLYLINE`/`FREELINE` `Roi`."""
    poly_yx = np.array([[12.0, 6.0], [12.0, 26.0], [28.0, 40.0]], dtype=np.float64)
    stack = _make_puncta_stack_along_polyline(
        (16, 40, 48),
        poly_yx,
        [(4.0, 1.25, 120.0)],
        spot_sigma=1.1,
    )
    cal = Calibration(pixel_width=0.2, pixel_height=0.2, unit="um", frame_interval=0.5, time_unit="sec")
    # Pass 5D (T, 1, 1, H, W) ImagePlus with calibration
    imp = ImagePlus("vesicles", ArrayPlanes(stack[:, None, None, :, :]), image_type=GRAY32, calibration=cal)

    poly_roi = Roi(
        6,
        12,
        34,
        16,
        type=POLYLINE,
        xs=(6, 26, 40),
        ys=(12, 12, 28),
    )
    kymo_imp = build_kymograph(imp, poly_roi, line_width=3, step=0.5, summary="max")
    assert isinstance(kymo_imp, ImagePlus)
    assert kymo_imp.image_type == GRAY32
    assert kymo_imp.height == 16
    assert kymo_imp.calibration.pixel_width == pytest.approx(0.1)
    assert kymo_imp.calibration.pixel_height == pytest.approx(0.5)
    assert kymo_imp.calibration.unit == "µm" or kymo_imp.calibration.unit == "um"
    assert kymo_imp.calibration.y_unit == "sec"

    # Also test LINE and FREELINE ROIs on a 3D (promoted Z-stack) ImagePlus
    imp_z = ImagePlus("vesicles_z", stack, image_type=GRAY32)
    l_roi = line_roi(6.0, 12.0, 40.0, 12.0)
    k_line = build_kymograph(imp_z, l_roi, line_width=1)
    assert isinstance(k_line, ImagePlus)
    assert k_line.height == 16
    assert k_line.width == 35

    f_roi = Roi(6, 12, 34, 16, type=FREELINE, xs=(6, 26, 40), ys=(12, 12, 28))
    k_free = build_kymograph(imp_z, f_roi, line_width=3)
    assert isinstance(k_free, ImagePlus)
    assert k_free.height == 16


def test_build_kymograph_rgb_imageplus():
    """RGB `ImagePlus` frames are converted cleanly to luminance before reslicing."""
    n_t, h, w = 8, 20, 30
    packed = np.zeros((n_t, 1, 1, h, w), dtype=np.uint32)
    for t in range(n_t):
        x = 5 + 2 * t
        packed[t, 0, 0, 10, x] = (200 << 16) | (100 << 8) | 50
    imp_rgb = ImagePlus("rgb", ArrayPlanes(packed), image_type=COLOR_RGB)
    kymo = build_kymograph(imp_rgb, [(10.0, 2.0), (10.0, 28.0)], line_width=1)
    assert isinstance(kymo, ImagePlus)
    arr = kymo.planes.plane(0, 0, 0)
    expected_lum = 0.299 * 200.0 + 0.587 * 100.0 + 0.114 * 50.0
    assert float(np.max(arr)) == pytest.approx(expected_lum, rel=1e-4)


def test_estimate_kymograph_velocities_anterograde_retrograde_stationary():
    """`estimate_kymograph_velocities` recovers exact signed velocities and fractions."""
    n_t, n_x = 60, 120
    t_grid = np.arange(n_t, dtype=np.float64)[:, None]
    x_grid = np.arange(n_x, dtype=np.float64)[None, :]

    # Case 1: Pure anterograde punctum at v = +1.4 px/frame
    v_fwd = 1.4
    kymo_fwd = np.exp(-0.5 * ((x_grid - (15.0 + v_fwd * t_grid)) / 1.5) ** 2)
    res_fwd = estimate_kymograph_velocities(kymo_fwd, pixel_size=0.5, frame_interval=0.25)
    assert isinstance(res_fwd, KymographVelocityResult)
    scale = 0.5 / 0.25
    assert res_fwd.dominant_velocity == pytest.approx(v_fwd * scale, rel=0.05)
    assert res_fwd.mean_speed == pytest.approx(abs(v_fwd) * scale, rel=0.05)
    assert res_fwd.forward_fraction > 0.95
    assert res_fwd.reverse_fraction < 0.02
    assert res_fwd.stationary_fraction < 0.05
    assert res_fwd.local_velocities.shape == kymo_fwd.shape
    assert res_fwd.weights.shape == kymo_fwd.shape

    # Case 2: Pure retrograde punctum at v = -0.85 px/frame
    v_rev = -0.85
    kymo_rev = np.exp(-0.5 * ((x_grid - (95.0 + v_rev * t_grid)) / 1.5) ** 2)
    res_rev = estimate_kymograph_velocities(kymo_rev)
    assert res_rev.dominant_velocity == pytest.approx(v_rev, rel=0.05)
    assert res_rev.mean_speed == pytest.approx(abs(v_rev), rel=0.05)
    assert res_rev.reverse_fraction > 0.95
    assert res_rev.forward_fraction < 0.02

    # Case 3: Pure stationary punctum (v = 0)
    kymo_stat = np.exp(-0.5 * ((x_grid - 60.0) / 1.5) ** 2) * np.ones((n_t, 1))
    res_stat = estimate_kymograph_velocities(kymo_stat)
    assert abs(res_stat.dominant_velocity) < 0.02
    assert res_stat.mean_speed < 0.02
    assert res_stat.stationary_fraction > 0.95

    # Case 4: Combined anterograde + retrograde tracks
    kymo_mix = kymo_fwd + kymo_rev
    res_mix = estimate_kymograph_velocities(kymo_mix)
    assert res_mix.forward_fraction > 0.35
    assert res_mix.reverse_fraction > 0.35
    assert (
        res_mix.forward_fraction + res_mix.reverse_fraction + res_mix.stationary_fraction
    ) == pytest.approx(1.0)

    # Case 5: Blank kymograph returns zeros cleanly
    res_blank = estimate_kymograph_velocities(np.zeros((20, 30), dtype=np.float32))
    assert res_blank.dominant_velocity == 0.0
    assert res_blank.mean_speed == 0.0
    assert float(np.sum(res_blank.weights)) == 0.0


def test_radial_profile_concentric_rings_and_statistics():
    """`radial_profile` recovers concentric ring peaks and supports all summary statistics."""
    h, w = 81, 81
    cy, cx = 40.0, 40.0
    yy, xx = np.mgrid[:h, :w]
    r = np.hypot(yy - cy, xx - cx)

    img = 100.0 * np.exp(-0.5 * ((r - 15.0) / 1.0) ** 2) + 50.0 * np.exp(
        -0.5 * ((r - 28.0) / 1.0) ** 2
    )
    res = radial_profile(img, center=(cy, cx), max_radius=35.0, bin_width=1.0, pixel_size=0.5)
    assert isinstance(res, RadialProfileResult)
    assert res.radii.shape == res.profile.shape == res.std.shape == res.counts.shape
    assert len(res.radii) == 35
    assert np.all(res.counts > 0)

    # Primary ring at r=15 px -> calibrated radius 7.5..8.0 (bin index 15 -> 15.5 * 0.5 = 7.75)
    peak_idx = int(np.argmax(res.profile))
    assert peak_idx == 15
    assert res.radii[peak_idx] == pytest.approx(15.5 * 0.5)
    assert res.profile[peak_idx] > 85.0

    # Secondary ring at r=28 px -> bin index 28
    assert res.profile[28] > res.profile[22]
    assert res.profile[28] > res.profile[33]

    # Compare statistics with ImagePlus input
    imp = ImagePlus("rings", img.astype(np.float32), image_type=GRAY32)
    res_sum = radial_profile(imp, max_radius=35.0, statistic="sum")
    res_max = radial_profile(imp, max_radius=35.0, statistic="max")
    res_med = radial_profile(imp, max_radius=35.0, statistic="median")
    assert np.allclose(res_sum.profile, res.profile * res.counts, rtol=1e-5)
    assert np.all(res_max.profile >= res.profile - 1e-6)
    assert int(np.argmax(res_med.profile)) == 15


def test_azimuthal_profile_sectors():
    """`azimuthal_profile` isolates angular sectors in both degrees and radians."""
    h, w = 81, 81
    cy, cx = 40.0, 40.0
    yy, xx = np.mgrid[:h, :w]
    dy = yy.astype(np.float64) - cy
    dx = xx.astype(np.float64) - cx
    r = np.hypot(dy, dx)
    theta_deg = np.mod(np.degrees(np.arctan2(-dy, dx)), 360.0)

    # Bright sector at 60 deg (screen CCW from +x) within r in [10, 32], plus dim ring at r=5
    in_annulus = (r >= 10.0) & (r <= 32.0)
    diff_60 = np.abs(((theta_deg - 60.0 + 180.0) % 360.0) - 180.0)
    img = np.where(in_annulus & (diff_60 <= 10.0), 200.0, 0.0)
    img = np.where(r <= 6.0, 500.0, img)  # outside [r_min, r_max]

    angles_deg, vals = azimuthal_profile(
        img, center=(cy, cx), r_min=10.0, r_max=32.0, n_bins=36, degrees=True
    )
    assert angles_deg.shape == (36,)
    assert vals.shape == (36,)
    peak_angle = float(angles_deg[int(np.argmax(vals))])
    assert abs(peak_angle - 60.0) <= 10.0
    assert float(np.max(vals)) == pytest.approx(200.0)
    # Away from 60 deg sector (e.g. 240 deg), intensity is 0 (inner r<=6 excluded).
    assert float(vals[24]) == pytest.approx(0.0)

    # Radians mode with ImagePlus
    imp = ImagePlus("sector", img.astype(np.float32), image_type=GRAY32)
    angles_rad, vals_rad = azimuthal_profile(
        imp, r_min=10.0, r_max=32.0, n_bins=36, degrees=False
    )
    assert np.allclose(angles_rad, np.radians(angles_deg))
    assert np.allclose(vals_rad, vals, atol=1e-4)


def test_structure_tensor_orientation_2d_known_angles():
    """2D `structure_tensor_orientation` matches 0, +30, -45, +-90 deg gratings and energy/coherency."""
    h, w = 64, 64
    yy, xx = np.mgrid[:h, :w]
    yy_f = yy.astype(np.float64)
    xx_f = xx.astype(np.float64)
    freq = 2.0 * math.pi / 8.0

    # In screen y-down coords, fiber tilted at angle `alpha_deg` has tangent `(dy, dx) = (-sin(a), cos(a))`,
    # so perpendicular wavevector is `(sin(a), cos(a))` in `(x, y)`: `sin(freq * (sin(a)*x + cos(a)*y))`.
    for target_deg in (0.0, 30.0, -45.0, 90.0):
        rad = math.radians(target_deg)
        grating = np.sin(freq * (math.sin(rad) * xx_f + math.cos(rad) * yy_f))
        field = structure_tensor_orientation(grating, sigma=1.5, gradient_sigma=0.5, degrees=True)
        assert isinstance(field, OrientationField)
        assert field.elevation is None
        assert field.orientation.shape == (h, w)
        assert np.all((field.coherency >= 0.0) & (field.coherency <= 1.0))
        assert np.all(field.energy >= 0.0)

        # Interior away from boundary padding
        interior_ori = field.orientation[8:-8, 8:-8]
        interior_coh = field.coherency[8:-8, 8:-8]
        assert float(np.mean(interior_coh)) > 0.98

        # Axial difference modulo 180 deg handles +-90 equivalence
        diff = ((interior_ori - target_deg + 90.0) % 180.0) - 90.0
        assert float(np.max(np.abs(diff))) < 1.5

    # Constant image yields zero coherency and zero energy
    const = np.full((24, 24), 1e4, dtype=np.float64)
    c_field = structure_tensor_orientation(const, degrees=True)
    assert np.allclose(c_field.coherency, 0.0)
    assert np.allclose(c_field.energy, 0.0)


def test_structure_tensor_orientation_3d_azimuth_and_elevation():
    """3D `structure_tensor_orientation` recovers fiber azimuth and elevation from smallest eigenvector."""
    z_dim, y_dim, x_dim = 33, 33, 33
    zz, yy, xx = np.mgrid[:z_dim, :y_dim, :x_dim]
    cz, cy, cx = 16.0, 16.0, 16.0

    # Fiber with azimuth = +30 deg (`dy/dx = -tan(30)`) and elevation = +20 deg (`dz/r_xy = tan(20)`).
    az_deg = 30.0
    el_deg = 20.0
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    # Tangent vector `(vz, vy, vx)`
    vz = math.sin(el)
    vy = -math.cos(el) * math.sin(az)
    vx = math.cos(el) * math.cos(az)

    dz = zz.astype(np.float64) - cz
    dy = yy.astype(np.float64) - cy
    dx = xx.astype(np.float64) - cx
    proj = dz * vz + dy * vy + dx * vx
    d_perp2 = (dz - proj * vz) ** 2 + (dy - proj * vy) ** 2 + (dx - proj * vx) ** 2
    vol = np.exp(-0.5 * d_perp2 / (1.5 ** 2))

    imp3d = ImagePlus("fiber3d", vol.astype(np.float32), image_type=GRAY32)
    field3d = structure_tensor_orientation(imp3d, sigma=1.5, gradient_sigma=0.6, degrees=True)
    assert field3d.elevation is not None
    assert field3d.orientation.shape == (z_dim, y_dim, x_dim)
    assert field3d.elevation.shape == (z_dim, y_dim, x_dim)
    assert np.all((field3d.coherency >= 0.0) & (field3d.coherency <= 1.0))

    # Sample right along the centerline at the volume center
    assert float(field3d.coherency[16, 16, 16]) > 0.9
    ori_center = float(field3d.orientation[16, 16, 16])
    el_center = float(field3d.elevation[16, 16, 16])
    assert abs(((ori_center - az_deg + 90.0) % 180.0) - 90.0) < 3.0
    assert abs(el_center - el_deg) < 3.0


def test_directionality_histogram_aligned_vs_isotropic():
    """`directionality_histogram` yields S ~ 1 for aligned fibers and S ~ 0 for isotropic noise."""
    h, w = 64, 64
    yy, xx = np.mgrid[:h, :w]
    freq = 2.0 * math.pi / 8.0
    rad = math.radians(-35.0)
    aligned = np.sin(freq * (math.sin(rad) * xx.astype(np.float64) + math.cos(rad) * yy.astype(np.float64)))

    res_aligned = directionality_histogram(aligned, n_bins=90, sigma=1.5, weight_by_coherency=True)
    assert isinstance(res_aligned, DirectionalityResult)
    assert res_aligned.angles_deg.shape == (90,)
    assert res_aligned.histogram.shape == (90,)
    assert float(np.sum(res_aligned.histogram)) == pytest.approx(1.0)
    assert res_aligned.order_parameter > 0.95
    assert abs(((res_aligned.dominant_angle_deg - (-35.0) + 90.0) % 180.0) - 90.0) < 2.0
    assert res_aligned.dispersion_deg < 5.0

    # Passing precomputed OrientationField (both radians and degrees) gives consistent result
    field_rad = structure_tensor_orientation(aligned, sigma=1.5, degrees=False)
    field_deg = structure_tensor_orientation(aligned, sigma=1.5, degrees=True)
    res_from_rad = directionality_histogram(field_rad, n_bins=90)
    res_from_deg = directionality_histogram(field_deg, n_bins=90)
    assert res_from_rad.order_parameter == pytest.approx(res_aligned.order_parameter, rel=1e-6)
    assert res_from_deg.order_parameter == pytest.approx(res_aligned.order_parameter, rel=1e-6)

    # Isotropic Gaussian noise yields low nematic order S ~ 0
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, size=(128, 128))
    res_iso = directionality_histogram(noise, n_bins=36, sigma=1.5)
    assert res_iso.order_parameter < 0.15
    assert float(np.sum(res_iso.histogram)) == pytest.approx(1.0)

    # Orthogonal crossed gratings cancel to low nematic order S ~ 0
    crossed = np.sin(freq * yy.astype(np.float64)) + np.sin(freq * xx.astype(np.float64))
    res_cross = directionality_histogram(crossed, n_bins=36, sigma=1.5)
    assert res_cross.order_parameter < 0.15


def test_profiling_validation_errors():
    """Invalid arguments, shapes, ROI types, and parameter ranges raise `ValueError`."""
    stack = np.zeros((5, 16, 16), dtype=np.float32)
    img2d = np.zeros((16, 16), dtype=np.float32)

    with pytest.raises(ValueError):
        build_kymograph(img2d, [(2, 2), (10, 10)])
    with pytest.raises(ValueError):
        build_kymograph(stack, [(2, 2)])
    with pytest.raises(ValueError):
        build_kymograph(stack, [(2, 2), (2, 2)])
    with pytest.raises(ValueError):
        build_kymograph(stack, [(2, 2), (10, 10)], line_width=0)
    with pytest.raises(ValueError):
        build_kymograph(stack, [(2, 2), (10, 10)], step=0.0)
    with pytest.raises(ValueError):
        build_kymograph(stack, [(2, 2), (10, 10)], summary="mode")
    with pytest.raises(ValueError):
        build_kymograph(stack, [(2, 2), (10, 10)], coord_order="zyx")
    with pytest.raises(ValueError):
        build_kymograph(stack, Roi(1, 1, 5, 5, type=RECTANGLE))

    with pytest.raises(ValueError):
        estimate_kymograph_velocities(np.zeros((1, 10)))
    with pytest.raises(ValueError):
        estimate_kymograph_velocities(img2d, coherency_threshold=1.5)
    with pytest.raises(ValueError):
        estimate_kymograph_velocities(img2d, pixel_size=-1.0)

    with pytest.raises(ValueError):
        radial_profile(stack)
    with pytest.raises(ValueError):
        radial_profile(img2d, bin_width=0.0)
    with pytest.raises(ValueError):
        radial_profile(img2d, statistic="variance")

    with pytest.raises(ValueError):
        azimuthal_profile(img2d, r_min=5.0, r_max=5.0)
    with pytest.raises(ValueError):
        azimuthal_profile(img2d, n_bins=0)

    with pytest.raises(ValueError):
        structure_tensor_orientation(np.zeros((2, 3, 4, 5)))
    with pytest.raises(ValueError):
        structure_tensor_orientation(img2d, sigma=0.0)

    with pytest.raises(ValueError):
        directionality_histogram(img2d, n_bins=0)
    with pytest.raises(ValueError):
        directionality_histogram(
            OrientationField(
                orientation=np.zeros((4, 4)),
                coherency=np.zeros((4, 5)),
                energy=np.zeros((4, 4)),
            )
        )
