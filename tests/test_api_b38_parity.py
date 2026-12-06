"""End-to-end parity tests for Batch 38 Layer-B exports in `pyfiji.api` (B38-7)."""
from __future__ import annotations

import ast
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import readers, writers
from pyfiji.ext.scripting import unregister_python_extensions
from pyfiji.ij1 import analyzer, macro, opener, prefs, roi_manager
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"

B38_API_EXPORTS = (
    "colocalize",
    "pearson_r",
    "manders_coefficients",
    "costes_threshold",
    "detect_spots",
    "link_tracks",
    "track_spots",
    "gaussian_psf",
    "airy_psf",
    "deconvolve_rl",
    "deconvolve_wiener",
    "shading_correction",
    "save_nifti",
    "save_mrc",
    "save_nrrd",
    "export_qc_report",
    "build_qc_montage",
    "run_fiji_python",
    "macro_to_python",
    "register_python_extensions",
)


def _worktree_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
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
def _isolated_session(tmp_path: pathlib.Path):
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    macro.reset_abort()
    macro.set_options(None)
    rm = roi_manager.get_instance()
    if rm is not None:
        rm.reset()
        rm.close()
    unregister_python_extensions()
    try:
        yield
    finally:
        readers.uninstall()
        opener.clear_extra_readers()
        opener.clear_tiff_postprocessors()
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        macro.reset_abort()
        macro.set_options(None)
        rm = roi_manager.get_instance()
        if rm is not None:
            rm.reset()
            rm.close()
        unregister_python_extensions()


# ---------------------------------------------------------------------------
# 1. __all__ membership & display-free import without PySide6
# ---------------------------------------------------------------------------
def test_b38_api_all_and_display_free_import() -> None:
    for sym in B38_API_EXPORTS:
        assert sym in api.__all__, f"{sym!r} missing from pyfiji.api.__all__"
        assert callable(getattr(api, sym)), f"pyfiji.api.{sym} is not callable"

    probe = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"
        "from pyfiji import api\n"
        f"for name in {B38_API_EXPORTS!r}:\n"
        "    assert name in api.__all__\n"
        "    assert callable(getattr(api, name))\n"
        "qt = [m for m in sys.modules if (m == 'PySide6' or m.startswith('PySide6.')) and sys.modules[m] is not None]\n"
        "assert not qt, f'Unexpected PySide6 imports: {qt}'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 2. Colocalization wrappers
# ---------------------------------------------------------------------------
def test_api_colocalization_parity() -> None:
    yy, xx = np.mgrid[:32, :32]
    signal = np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 4.0 ** 2))
    ch1_arr = (signal * 200.0 + 5.0).astype(np.float32)
    ch2_arr = (signal * 150.0 + 3.0).astype(np.float32)

    imp1 = api.from_numpy(ch1_arr, title="ch1")
    imp2 = api.from_numpy(ch2_arr, title="ch2")
    roi = Roi(x=8, y=8, width=16, height=16)

    r_arr = api.pearson_r(ch1_arr, ch2_arr)
    r_imp = api.pearson_r(imp1, imp2)
    assert r_arr == pytest.approx(1.0, abs=1e-5)
    assert r_imp == pytest.approx(r_arr, abs=1e-6)

    t1, t2, slope, intercept = api.costes_threshold(imp1, imp2)
    assert all(math.isfinite(v) for v in (t1, t2, slope, intercept))
    assert slope > 0.0

    m1, m2 = api.manders_coefficients(imp1, imp2, threshold1=t1, threshold2=t2)
    assert 0.0 <= m1 <= 1.0 and 0.0 <= m2 <= 1.0

    res = api.colocalize(imp1, imp2, roi=roi, costes_randomizations=10, seed=42)
    assert res.pearson_r == pytest.approx(1.0, abs=1e-5)
    assert res.mask_pixels == 16 * 16
    assert res.costes_n_randomizations == 10
    assert res.costes_p_value is not None and 0.0 <= res.costes_p_value <= 1.0


# ---------------------------------------------------------------------------
# 3. Spot detection & particle tracking wrappers
# ---------------------------------------------------------------------------
def test_api_tracking_parity() -> None:
    yy, xx = np.mgrid[:48, :48]
    frames = []
    expected_xy = [(12.4, 10.2), (12.4, 14.2), (12.4, 18.2), (12.4, 22.2)]
    for cy, cx in expected_xy:
        spot = 180.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 1.4 ** 2))
        frames.append(spot.astype(np.float32))
    stack = np.stack(frames, axis=0)
    imp = api.from_numpy(stack, title="moving_spot")

    spots = api.detect_spots(imp, radius=2.0, threshold=1.0, method="log")
    assert len(spots) == 4
    tracks = api.link_tracks(spots, max_distance=6.0, min_track_length=4)
    assert len(tracks) == 1
    assert tracks[0].duration == 3
    assert tracks[0].displacement == pytest.approx(12.0, abs=0.4)

    tracks_e2e = api.track_spots(
        stack, radius=2.0, threshold=1.0, method="dog", max_distance=6.0, min_track_length=4
    )
    assert len(tracks_e2e) == 1
    assert len(tracks_e2e[0].spots) == 4


# ---------------------------------------------------------------------------
# 4. PSF, deconvolution & shading correction wrappers
# ---------------------------------------------------------------------------
def test_api_deconvolution_and_shading_parity() -> None:
    psf_g = api.gaussian_psf((15, 15), sigma=1.6)
    assert psf_g.shape == (15, 15)
    assert float(np.sum(psf_g)) == pytest.approx(1.0, abs=1e-12)

    psf_a = api.airy_psf((15, 15), wavelength_nm=520.0, na=1.4, pixel_size_nm=65.0)
    assert psf_a.shape == (15, 15)
    assert float(np.sum(psf_a)) == pytest.approx(1.0, abs=1e-12)

    # Blur a point-like impulse with psf_g and verify RL & Wiener sharpen the peak
    yy, xx = np.mgrid[:32, :32]
    blurred = (200.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 1.6 ** 2)) + 1.0).astype(
        np.float32
    )
    cal = Calibration(pixel_width=0.1, pixel_height=0.1)
    cal.set_unit("um")
    imp_blur = api.from_numpy(blurred, title="bead", calibration=cal)

    rl_imp = api.deconvolve_rl(imp_blur, psf_g, iterations=15, tv_weight=0.0)
    assert rl_imp.calibration.pixel_width == pytest.approx(0.1)
    assert float(np.max(api.to_numpy(rl_imp))) > float(np.max(blurred))

    wiener_arr = api.deconvolve_wiener(blurred, psf_g, balance=0.05)
    assert wiener_arr.shape == blurred.shape
    assert float(np.max(wiener_arr)) > float(np.max(blurred))

    # Shading correction flattens a quadratic vignette
    vignette = (1.0 - 0.35 * (((yy - 16.0) / 16.0) ** 2 + ((xx - 16.0) / 16.0) ** 2) * 0.5)
    uneven = (1000.0 * vignette).astype(np.float32)
    imp_uneven = api.from_numpy(uneven, title="uneven", calibration=cal)
    corr_imp = api.shading_correction(imp_uneven, poly_order=2)
    corr_arr = api.to_numpy(corr_imp)
    assert corr_imp.calibration.pixel_width == pytest.approx(0.1)
    assert float(np.std(corr_arr)) < float(np.std(uneven)) * 0.25


# ---------------------------------------------------------------------------
# 5. Volume writers & api.open_image round-trips (.nii, .nii.gz, .mrc, .map, .nrrd, .npz)
# ---------------------------------------------------------------------------
def test_api_volume_writers_and_open_image_round_trips(tmp_path: pathlib.Path) -> None:
    # Include width=8 (nx=8) to verify MRC isn't mis-sniffed as DICOM via api.open_image
    arr = np.arange(3 * 6 * 8, dtype=np.float32).reshape(3, 6, 8) + 1.0
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.5)
    cal.set_unit("um")
    imp = api.from_numpy(arr, title="vol3d", calibration=cal)

    p_nii = api.save_nifti(imp, tmp_path / "vol.nii")
    p_niigz = api.save_nifti(imp, tmp_path / "vol.nii.gz")
    p_mrc = api.save_mrc(imp, tmp_path / "vol.mrc")
    p_map = api.save_mrc(imp, tmp_path / "vol.map")
    p_nrrd = api.save_nrrd(imp, tmp_path / "vol.nrrd", encoding="gzip")
    p_npz = writers.save_numpy(imp, tmp_path / "vol.npz", compressed=True)

    for p in (p_nii, p_niigz, p_mrc, p_map, p_nrrd, p_npz):
        assert p.is_file()
        reopened = api.open_image(p)
        assert reopened is not None, f"api.open_image returned None for {p.name}"
        assert (reopened.width, reopened.height, reopened.n_slices) == (8, 6, 3)
        np.testing.assert_allclose(api.to_numpy(reopened), arr, rtol=1e-5, atol=1e-5)

    # Calibration checks on NIfTI & NRRD round-trips
    re_niigz = api.open_image(p_niigz)
    assert re_niigz.calibration.pixel_width == pytest.approx(0.5)
    assert re_niigz.calibration.pixel_depth == pytest.approx(1.5)
    assert re_niigz.calibration.unit == "µm"


# ---------------------------------------------------------------------------
# 6. QC reporting & montage wrappers
# ---------------------------------------------------------------------------
def test_api_qc_montage_and_report_bids(tmp_path: pathlib.Path) -> None:
    cal = Calibration(pixel_width=0.325, pixel_height=0.325)
    cal.set_unit("um")
    imp_a = api.from_numpy(np.arange(16 * 16, dtype=np.uint8).reshape(16, 16), title="a", calibration=cal)
    imp_b = api.from_numpy(np.full((16, 16), 120, dtype=np.uint16), title="b", calibration=cal)

    montage = api.build_qc_montage([imp_a, imp_b], cols=2, tile_size=16, pad=2)
    assert montage.dtype == np.uint8
    assert montage.shape == (16 + 4, 2 * 16 + 6, 3)

    html_path = tmp_path / "qc.html"
    out = api.export_qc_report(
        [("sample_a", imp_a), ("sample_b", imp_b)],
        html_path,
        title="B38 Parity QC",
        include_bids_json=True,
    )
    assert out == html_path and html_path.is_file()
    html_text = html_path.read_text(encoding="utf-8")
    assert "B38 Parity QC" in html_text
    assert "data:image/png;base64," in html_text
    assert "<svg" in html_text

    bids_path = html_path.with_suffix(".bids.json")
    assert bids_path.is_file()
    bids = json.loads(bids_path.read_text(encoding="utf-8"))
    assert "Images" in bids and len(bids["Images"]) == 2


# ---------------------------------------------------------------------------
# 7. Scripting bridge wrappers
# ---------------------------------------------------------------------------
def test_api_scripting_wrappers_and_cleanup() -> None:
    api.from_numpy(np.full((10, 12), 7, dtype=np.uint8), title="script_img", show=True)

    out = api.run_fiji_python(
        "#@ ImagePlus imp\n"
        "#@ int(value=3) factor\n"
        "#@output area_scaled\n"
        "from ij import IJ\n"
        "cur = IJ.getImage()\n"
        "area_scaled = cur.getWidth() * cur.getHeight() * factor\n"
    )
    assert out["area_scaled"] == 10 * 12 * 3

    py_src = api.macro_to_python('run("Gaussian Blur...", "sigma=1.5");\nprint("ok");\n')
    ast.parse(py_src)
    assert "api.run(" in py_src

    api.register_python_extensions({"triple": lambda x: float(x) * 3.0})
    interp = Interpreter()
    interp.run('Ext.install("PythonExtensions");\nres = Ext.triple(7);\nprint(res);\n')
    assert float(IJ.logs[-1].strip()) == pytest.approx(21.0)
