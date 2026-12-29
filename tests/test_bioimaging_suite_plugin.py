"""Tests for the optional Layer-B Bioimaging GUI Plugin Pack (`examples/plugins/bioimaging_suite`)."""
from __future__ import annotations

import importlib.util
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api, ext, plugins as dir_plugins
from pyfiji.ext import deconvolution, entry_points, pathology
from pyfiji.ij1 import analyzer, executer, macro, menus, prefs, program, roi as roi_module
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
SUITE_DIR = ROOT / "examples" / "plugins" / "bioimaging_suite"

EXPECTED_LABELS: tuple[str, ...] = (
    "Deconvolution (RL-TV / Wiener)...",
    "Colocalization & Costes...",
    "3D Segmentation & Morphology...",
    "LAP Particle Tracking...",
    "Stain Deconvolution & H-Score...",
    "2D Grid Stitching & Registration...",
    "Trainable Pixel Classifier...",
    "Declarative Pipeline Runner...",
)


def _load_suite_module(name: str = "example_bioimaging_suite_plugin"):
    spec = importlib.util.spec_from_file_location(name, SUITE_DIR / "plugin.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class _FakeEntryPoint:
    def __init__(self, name: str, loader, value: str = "plugin:get_plugins"):
        self.name = name
        self.value = value
        self.group = entry_points.GROUP
        self._loader = loader

    def load(self):
        return self._loader


@pytest.fixture(autouse=True)
def _isolated_state(tmp_path):
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    WindowManager.reset()
    analyzer.get_results_table().reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        WindowManager.reset()
        analyzer.get_results_table().reset()
        program.reset_system_table()
        macro.set_options(None)
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.get_error_message()


def _install_suite_entry_points():
    mod = _load_suite_module("bioimaging_suite_ep_test")
    entry_points.install(
        menus,
        entry_points_provider=[_FakeEntryPoint("bioimaging_suite", mod.get_plugins)],
    )
    return mod


# ---------------------------------------------------------------------------
# Discovery, registration, packaging metadata, bare-install, and LF checks
# ---------------------------------------------------------------------------


def test_directory_config_discovery_and_execution(tmp_path, monkeypatch):
    """`pyfiji.plugins.install(menus)` discovers all 8 rows and executes lazily."""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    shutil.copytree(SUITE_DIR, plugins_dir / "bioimaging_suite")

    monkeypatch.setattr(menus, "plugins_path", lambda: str(plugins_dir) + os.sep)
    added = dir_plugins.install(menus)
    assert added == 8

    submenu = menus.find_menu("Plugins > Fijera Bioimaging")
    assert submenu is not None
    labels = [item.label for item in submenu.items]
    assert labels == list(EXPECTED_LABELS)
    for label in EXPECTED_LABELS:
        assert label in executer.COMMANDS

    # Verify lazy execution through directory-registered command
    yy, xx = np.mgrid[:32, :32]
    grad = (15.0 + 3.0 * xx + 2.0 * yy).astype(np.float32)
    api.from_numpy(grad, title="dir_ch1.tif", show=True)
    api.from_numpy(grad.copy(), title="dir_ch2.tif", show=True)
    api.run(
        "Colocalization & Costes...",
        "channel_1=dir_ch1.tif channel_2=dir_ch2.tif costes_randomizations=0",
    )
    rows = api.results_to_dicts()
    assert len(rows) == 1
    assert rows[0]["pearson_r"] == pytest.approx(1.0, abs=1e-6)


def test_entry_points_discovery_both_hooks_and_idempotency():
    """`entry_points.install` supports both `get_plugins` and `register_pyfiji_plugin` idempotently."""
    mod = _load_suite_module("bioimaging_suite_dual_hook")

    # 1. `get_plugins` factory + idempotent re-install
    ep_get = [_FakeEntryPoint("bioimaging_suite", mod.get_plugins, "plugin:get_plugins")]
    first_added = entry_points.install(menus, entry_points_provider=ep_get)
    assert first_added == list(EXPECTED_LABELS)

    submenu = menus.find_menu("Plugins > Fijera Bioimaging")
    assert submenu is not None
    assert [item.label for item in submenu.items] == list(EXPECTED_LABELS)

    second_added = entry_points.install(menus, entry_points_provider=ep_get)
    assert second_added == []
    assert [item.label for item in submenu.items] == list(EXPECTED_LABELS)

    # 2. Reset and verify `register_pyfiji_plugin(menus)` hook + idempotency
    menus.reset_menu_bar()
    menus.menu_bar()
    for label in EXPECTED_LABELS:
        executer.COMMANDS.pop(label, None)
    entry_points._REGISTERED_LABELS.clear()
    entry_points._HOOKS_RUN.clear()

    ep_hook = [
        _FakeEntryPoint(
            "bioimaging_suite",
            mod.register_pyfiji_plugin,
            "plugin:register_pyfiji_plugin",
        )
    ]
    hook_first = entry_points.install(menus, entry_points_provider=ep_hook)
    assert hook_first == list(EXPECTED_LABELS)

    hook_submenu = menus.find_menu("Plugins > Fijera Bioimaging")
    assert hook_submenu is not None
    assert [item.label for item in hook_submenu.items] == list(EXPECTED_LABELS)

    hook_second = entry_points.install(menus, entry_points_provider=ep_hook)
    assert hook_second == []
    assert [item.label for item in hook_submenu.items] == list(EXPECTED_LABELS)


def test_pyproject_metadata_and_lf_only_line_endings():
    """Verify `pyproject.toml` metadata, provenance header, and LF-only endings on all new files."""
    pyproject_text = (SUITE_DIR / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "fijera-bioimaging-suite"' in pyproject_text
    assert 'license = "LicenseRef-MITNC-1.0"' in pyproject_text
    assert '[project.entry-points."fijera.plugins"]' in pyproject_text
    assert 'bioimaging_suite = "fijera_bioimaging_suite:get_plugins"' in pyproject_text

    plugin_text = (SUITE_DIR / "plugin.py").read_text(encoding="utf-8")
    assert plugin_text.startswith('"""NOT A TRANSCRIPTION — ')

    files_to_check = [
        SUITE_DIR / "fijera_bioimaging_suite" / "__init__.py",
        SUITE_DIR / "plugin.py",
        SUITE_DIR / "pyfiji.config",
        SUITE_DIR / "pyproject.toml",
        SUITE_DIR / "README.md",
        pathlib.Path(__file__).resolve(),
    ]
    for path in files_to_check:
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {path}"
        assert b"\r" not in raw, f"CR found in {path}"


def test_bare_install_adds_zero_rows_and_command_survey_invents_nothing():
    """ADR 0023: bare `ext.install` adds 0 rows and `command_survey.py --pane pyfiji` invents nothing."""
    before_cmds = set(menus.get_commands().keys())
    installed = ext.install(menus, entry_points_provider=[])
    after_cmds = set(menus.get_commands().keys())
    assert installed == []
    assert after_cmds == before_cmds
    assert menus.find_menu("Plugins > Fijera Bioimaging") is None

    env = dict(os.environ)
    env["PYTHONPATH"] = f"{ROOT / 'src'}{os.pathsep}{ROOT}"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "command_survey.py"), "--pane", "pyfiji"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "PyFiji invents nothing" in proc.stdout


def test_fresh_subprocess_zero_pyside6_imports_headless(tmp_path):
    """Registering and executing the suite headlessly in a fresh Python process imports zero PySide6."""
    script = f"""
import importlib.util, os, pathlib, shutil, sys
import numpy as np

from pyfiji import api, plugins as dir_plugins
from pyfiji.ext import entry_points
from pyfiji.ij1 import menus, prefs
from pyfiji.ij1.window_manager import WindowManager

tmp_dir = pathlib.Path({str(tmp_path)!r})
prefs.reset()
prefs.set_home_dir(str(tmp_dir))
menus.reset_menu_bar()
menus.menu_bar()

# 1. Directory install
pdir = tmp_dir / "plugins"
pdir.mkdir()
shutil.copytree({str(SUITE_DIR)!r}, pdir / "bioimaging_suite")
menus.plugins_path = lambda: str(pdir) + os.sep
assert dir_plugins.install(menus) == 8

# 2. Run a command via directory install
arr = np.zeros((32, 32), dtype=np.float32)
arr[16, 16] = 200.0
api.from_numpy(arr, title="sub_dot.tif", show=True)
api.run("Deconvolution (RL-TV / Wiener)...", "method=Wiener psf_type=Gaussian psf_size=5 psf_sigma=1.0 wiener_balance=0.05")
assert WindowManager.get_image_by_title("Deconvolved_Wiener_sub_dot.tif") is not None

# 3. Entry-point install
spec = importlib.util.spec_from_file_location("sub_suite", {str(SUITE_DIR / 'plugin.py')!r})
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class _EP:
    name = "bioimaging_suite"
    value = "plugin:get_plugins"
    group = entry_points.GROUP
    def load(self):
        return mod.get_plugins
entry_points.install(None, entry_points_provider=[_EP()])

pyside_mods = [m for m in sys.modules if m == "PySide6" or m.startswith("PySide6.")]
assert not pyside_mods, f"Unexpected PySide6 imports: {{pyside_mods}}"
print("HEADLESS_OK")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{ROOT / 'src'}{os.pathsep}{ROOT}"
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "HEADLESS_OK" in proc.stdout


# ---------------------------------------------------------------------------
# Headless macro execution tests for all 8 commands
# ---------------------------------------------------------------------------


def test_01_deconvolution_rl_tv_and_wiener():
    """`Deconvolution (RL-TV / Wiener)...` sharpens a blurred bead using RL-TV and Wiener."""
    _install_suite_entry_points()

    truth = np.zeros((48, 48), dtype=np.float32)
    truth[24, 24] = 1000.0
    psf = deconvolution.gaussian_psf((9, 9), 1.5)
    blurred = deconvolution.convolve_fft(truth, psf, boundary="reflect").astype(np.float32)

    imp = api.from_numpy(blurred, title="bead.tif", show=True)
    peak_before = float(api.to_numpy(imp).max())

    # 1. Richardson-Lucy with mild TV regularization
    api.run(
        "Deconvolution (RL-TV / Wiener)...",
        "method=Richardson-Lucy psf_type=Gaussian psf_size=9 psf_sigma=1.5 "
        "iterations=20 tv_weight=0.0005 boundary=reflect",
    )
    rl_imp = WindowManager.get_image_by_title("Deconvolved_RL_bead.tif")
    assert rl_imp is not None
    rl_arr = api.to_numpy(rl_imp)
    assert rl_arr.shape == (48, 48)
    assert float(rl_arr.max()) > 2.0 * peak_before

    # 2. Wiener with Airy PSF
    WindowManager.set_current_image(imp)
    api.run(
        "Deconvolution (RL-TV / Wiener)...",
        "method=Wiener psf_type=Airy psf_size=9 wavelength_nm=520 na=1.4 "
        "pixel_size_nm=65 wiener_balance=0.02 boundary=reflect",
    )
    wiener_imp = WindowManager.get_image_by_title("Deconvolved_Wiener_bead.tif")
    assert wiener_imp is not None
    wiener_arr = api.to_numpy(wiener_imp)
    assert wiener_arr.shape == (48, 48)
    assert float(wiener_arr[24, 24]) > peak_before


def test_02_colocalization_costes_and_cytofluorogram():
    """`Colocalization & Costes...` populates Costes metrics, P-value, and 256x256 cytofluorogram."""
    _install_suite_entry_points()

    yy, xx = np.mgrid[:48, :48]
    blob = np.exp(-((xx - 24.0) ** 2 + (yy - 24.0) ** 2) / (2.0 * 6.0**2))
    ch1 = (10.0 + 200.0 * blob).astype(np.float32)
    ch2 = (5.0 + 180.0 * blob).astype(np.float32)

    api.from_numpy(ch1, title="c1.tif", show=True)
    api.from_numpy(ch2, title="c2.tif", show=True)

    api.run(
        "Colocalization & Costes...",
        "channel_1=c1.tif channel_2=c2.tif costes_randomizations=15 "
        "psf_radius=4 random_seed=7 show_cytofluorogram",
    )

    rows = api.results_to_dicts()
    assert len(rows) == 1
    row = rows[0]
    assert row["pearson_r"] == pytest.approx(1.0, abs=1e-5)
    assert row["li_icq"] > 0.45
    assert row["costes_n_randomizations"] == pytest.approx(15.0)
    assert row["costes_p_value"] >= 0.85

    cyto = WindowManager.get_image_by_title("Cytofluorogram (c1.tif vs c2.tif)")
    assert cyto is not None
    assert cyto.image_type == GRAY32
    assert api.to_numpy(cyto).shape == (256, 256)


def test_03_segmentation_and_morphology_3d():
    """`3D Segmentation & Morphology...` fills holes, clears borders, watersheds, and measures 3D shape."""
    _install_suite_entry_points()

    zz, yy, xx = np.mgrid[:24, :36, :36]
    vol = np.zeros((24, 36, 36), dtype=np.uint8)

    # Interior sphere 1 with a hollow center voxel (filled by `fill_holes`)
    s1 = (zz - 12) ** 2 + (yy - 12) ** 2 + (xx - 12) ** 2 <= 5**2
    vol[s1] = 200
    vol[12, 12, 12] = 0

    # Interior sphere 2 touching sphere 1 slightly (separated by `Watershed 3D`)
    s2 = (zz - 12) ** 2 + (yy - 12) ** 2 + (xx - 21) ** 2 <= 5**2
    vol[s2] = 220

    # Border-touching artifact (removed by `clear_border`)
    vol[0:4, 0:4, 0:4] = 250

    api.from_numpy(vol, title="spheres3d.tif", show=True)

    api.run(
        "3D Segmentation & Morphology...",
        "method=[Watershed 3D] threshold=50 connectivity=6 min_distance=3.0 "
        "fill_holes clear_border show_labels",
    )

    lbl_imp = WindowManager.get_image_by_title("Labels3D_spheres3d.tif")
    assert lbl_imp is not None
    lbl_arr = api.to_numpy(lbl_imp)
    assert lbl_arr.shape == (24, 36, 36)
    # Border artifact must be gone and hollow center filled
    assert int(lbl_arr[0, 0, 0]) == 0
    assert int(lbl_arr[12, 12, 12]) > 0

    rows = api.results_to_dicts()
    assert len(rows) == 2
    for row in rows:
        assert row["voxel_count"] > 400.0
        assert row["volume"] > 400.0
        assert row["surface_area"] > 0.0
        assert 0.5 < row["sphericity"] <= 1.0
        assert row["mean_intensity"] >= 190.0


def test_04_lap_particle_tracking_with_gap_closing_and_overlay():
    """`LAP Particle Tracking...` detects moving spots, closes a 1-frame gap, and adds POLYLINE overlay."""
    _install_suite_entry_points()

    n_frames, h, w = 8, 96, 96
    yy, xx = np.mgrid[:h, :w].astype(np.float64)
    particles = [
        (20.0, 22.0, 2.5, 0.5, 220.0),
        (72.0, 70.0, -2.0, -1.5, 200.0),
    ]
    stack = np.full((n_frames, h, w), 10.0, dtype=np.float32)
    sigma = 1.6
    inv_2s2 = 1.0 / (2.0 * sigma * sigma)
    for t in range(n_frames):
        frame = np.full((h, w), 10.0, dtype=np.float64)
        for p_idx, (x0, y0, dx, dy, amp) in enumerate(particles):
            # Drop particle 0 on frame 3 to exercise LAP gap closing
            if p_idx == 0 and t == 3:
                continue
            cx = x0 + t * dx
            cy = y0 + t * dy
            frame += amp * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) * inv_2s2)
        stack[t] = frame.astype(np.float32)

    imp = api.from_numpy(stack, title="lap_spots.tif", show=True)

    api.run(
        "LAP Particle Tracking...",
        "detector=LoG spot_radius=2.2 quality_threshold=20.0 max_distance=6.0 "
        "max_gap_frames=1 min_track_length=5 subpixel add_overlay",
    )

    rows = api.results_to_dicts()
    # 7 spots for blinking track + 8 spots for continuous track = 15 rows across 2 tracks
    track_ids = sorted({int(r["Track_ID"]) for r in rows})
    assert track_ids == [0, 1]
    assert len(rows) == 15

    speeds = sorted({round(r["Mean_Speed"], 3) for r in rows})
    expected_speeds = sorted(math.hypot(dx, dy) for _, _, dx, dy, _ in particles)
    assert len(speeds) == 2
    assert speeds == pytest.approx(expected_speeds, abs=0.15)

    assert imp.overlay is not None
    assert len(imp.overlay) == 2
    for tr_roi in imp.overlay:
        assert tr_roi.type == roi_module.POLYLINE
        assert tr_roi.stroke_color is not None


def test_05_stain_deconvolution_and_hscore():
    """`Stain Deconvolution & H-Score...` unmixes H-DAB, reconstructs RGB, and computes clinical H-score."""
    _install_suite_entry_points()

    # Build a synthetic brightfield H-DAB image with 3 graded nuclei (0, 2+, 3+)
    h, w = 48, 48
    h_vec = np.array([0.650, 0.704, 0.286], dtype=np.float64)
    h_vec /= np.linalg.norm(h_vec)
    dab_vec = np.array([0.268, 0.570, 0.776], dtype=np.float64)
    dab_vec /= np.linalg.norm(dab_vec)

    c_h = np.full((h, w), 0.05, dtype=np.float64)
    c_dab = np.zeros((h, w), dtype=np.float64)
    labels = np.zeros((h, w), dtype=np.uint8)

    # Nucleus 1: Hematoxylin only -> grade 0 (DAB = 0.02)
    labels[6:14, 6:14] = 1
    c_h[6:14, 6:14] = 0.55
    c_dab[6:14, 6:14] = 0.02

    # Nucleus 2: Moderate DAB -> grade 2+ (DAB = 0.45)
    labels[6:14, 28:36] = 2
    c_h[6:14, 28:36] = 0.35
    c_dab[6:14, 28:36] = 0.45

    # Nucleus 3: Strong DAB -> grade 3+ (DAB = 0.85)
    labels[28:36, 18:26] = 3
    c_h[28:36, 18:26] = 0.30
    c_dab[28:36, 18:26] = 0.85

    od = c_h[:, :, None] * h_vec[None, None, :] + c_dab[:, :, None] * dab_vec[None, None, :]
    rgb = pathology.optical_density_to_rgb(od, white_level=255.0, dtype="uint8")

    api.from_numpy(labels, title="nuclei_lbl.tif", show=True)
    api.from_numpy(rgb, title="ihc_hdab.tif", rgb=True, show=True)

    api.run(
        "Stain Deconvolution & H-Score...",
        "stain_preset=H-DAB white_level=255 non_negative reconstruct_rgb "
        "nuclei_labels=nuclei_lbl.tif target_stain_index=1 "
        "threshold_1plus=0.15 threshold_2plus=0.35 threshold_3plus=0.60",
    )

    conc_imp = WindowManager.get_image_by_title("StainConcentrations_ihc_hdab.tif")
    assert conc_imp is not None
    assert api.to_numpy(conc_imp).shape == (3, h, w)

    dab_rgb = WindowManager.get_image_by_title("Stain_DAB_ihc_hdab.tif")
    assert dab_rgb is not None
    assert dab_rgb.image_type == COLOR_RGB

    rows = api.results_to_dicts()
    assert len(rows) == 1
    row = rows[0]
    assert row["N_Cells"] == pytest.approx(3.0)
    assert row["Count_0"] == pytest.approx(1.0)
    assert row["Count_2plus"] == pytest.approx(1.0)
    assert row["Count_3plus"] == pytest.approx(1.0)
    # H-score = (0*1 + 1*0 + 2*1 + 3*1) * 100 / 3 = 166.6667
    assert row["H_Score"] == pytest.approx(500.0 / 3.0, abs=1.0)
    assert row["Positive_Fraction"] == pytest.approx(2.0 / 3.0, abs=1e-5)


def test_06_stitching_and_registration_both_modes():
    """`2D Grid Stitching & Registration...` aligns shifted stacks and stitches a 2x2 tile grid."""
    _install_suite_entry_points()

    # Create a non-periodic textured 2D reference scene with localized features
    rng = np.random.default_rng(123)
    yy, xx = np.mgrid[:96, :96].astype(np.float64)
    base = np.full((96, 96), 20.0, dtype=np.float64)
    blobs = [
        (24.0, 26.0, 4.5, 180.0),
        (32.0, 62.0, 5.5, 150.0),
        (54.0, 38.0, 6.0, 210.0),
        (68.0, 70.0, 4.0, 170.0),
        (46.0, 52.0, 3.5, 190.0),
        (72.0, 28.0, 5.0, 160.0),
        (28.0, 48.0, 3.0, 140.0),
    ]
    for cy, cx, sig, amp in blobs:
        base += amp * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sig * sig))
    base = (base + rng.normal(0.0, 1.5, size=(96, 96))).astype(np.float32)

    # Mode A: Register Stack (known shifts: (0, 0), (+2.5, -3.0), (-1.5, +4.0))
    # Build smooth noise-free scene for subpixel phase-correlation accuracy
    yy_s, xx_s = np.mgrid[:64, :64].astype(np.float64)
    def _synth_frame(dy: float, dx: float) -> np.ndarray:
        frame = np.full((64, 64), 20.0, dtype=np.float64)
        for cy, cx, sig, amp in (
            (18.0, 20.0, 3.5, 180.0),
            (28.0, 44.0, 4.5, 150.0),
            (42.0, 24.0, 5.0, 210.0),
            (46.0, 46.0, 3.0, 170.0),
        ):
            frame += amp * np.exp(
                -((yy_s - (cy + dy)) ** 2 + (xx_s - (cx + dx)) ** 2) / (2.0 * sig * sig)
            )
        return frame.astype(np.float32)

    f0 = _synth_frame(0.0, 0.0)
    f1 = _synth_frame(-2.5, 3.0)
    f2 = _synth_frame(1.5, -4.0)
    api.from_numpy(np.stack([f0, f1, f2], axis=0), title="drift_stack.tif", show=True)

    api.run(
        "2D Grid Stitching & Registration...",
        "mode=[Register Stack] reference=first channel=1 upsample_factor=10",
    )

    aligned = WindowManager.get_image_by_title("Aligned_drift_stack.tif")
    assert aligned is not None
    assert api.to_numpy(aligned).shape == (3, 64, 64)
    reg_rows = api.results_to_dicts()
    assert len(reg_rows) == 3
    assert reg_rows[1]["Shift_Y"] == pytest.approx(2.5, abs=0.25)
    assert reg_rows[1]["Shift_X"] == pytest.approx(-3.0, abs=0.25)
    assert reg_rows[2]["Shift_Y"] == pytest.approx(-1.5, abs=0.25)
    assert reg_rows[2]["Shift_X"] == pytest.approx(4.0, abs=0.25)

    # Mode B: Stitch 2D Grid (2x2 overlapping tiles cut from `base`)
    # 56x56 tiles with 16 px overlap -> positions (0,0), (0,40), (40,0), (40,40)
    t00 = base[0:56, 0:56]
    t01 = base[0:56, 40:96]
    t10 = base[40:96, 0:56]
    t11 = base[40:96, 40:96]
    api.from_numpy(t00, title="tile_00.tif", show=True)
    api.from_numpy(t01, title="tile_01.tif", show=True)
    api.from_numpy(t10, title="tile_10.tif", show=True)
    api.from_numpy(t11, title="tile_11.tif", show=True)

    api.run(
        "2D Grid Stitching & Registration...",
        "mode=[Stitch 2D Grid] grid_rows=2 grid_cols=2 overlap_fraction=0.286 "
        "blend_mode=linear compute_overlap upsample_factor=4 "
        "tile_titles=[tile_00.tif,tile_01.tif,tile_10.tif,tile_11.tif]",
    )

    stitched = WindowManager.get_image_by_title("Stitched_tile_00.tif")
    assert stitched is not None
    st_arr = api.to_numpy(stitched)
    assert abs(st_arr.shape[0] - 96) <= 2
    assert abs(st_arr.shape[1] - 96) <= 2

    st_rows = api.results_to_dicts()
    assert len(st_rows) == 4
    by_rc = {(int(r["Row"]), int(r["Col"])): r for r in st_rows}
    assert by_rc[(0, 1)]["Pos_X"] == pytest.approx(40.0, abs=0.8)
    assert by_rc[(1, 0)]["Pos_Y"] == pytest.approx(40.0, abs=0.8)
    assert by_rc[(1, 1)]["RMS_Residual"] < 0.8


def test_07_trainable_pixel_classifier_train_save_and_reload(tmp_path):
    """`Trainable Pixel Classifier...` trains, outputs labels + probabilities, saves & reloads JSON."""
    _install_suite_entry_points()

    img = np.full((48, 48), 20.0, dtype=np.float32)
    img[:, 24:] = 210.0

    scribbles = np.zeros((48, 48), dtype=np.uint8)
    scribbles[4:44, 4:14] = 1   # dark left region
    scribbles[4:44, 34:44] = 2  # bright right region

    api.from_numpy(img, title="sample_cls.tif", show=True)
    api.from_numpy(scribbles, title="scribbles.tif", show=True)

    model_path = tmp_path / "pixel_model.json"
    api.run(
        "Trainable Pixel Classifier...",
        f"input_image=sample_cls.tif label_image=scribbles.tif sigmas=1.0,2.0 "
        f"features=gaussian,gradient num_trees=15 max_depth=6 random_seed=42 "
        f"output_probabilities save_model_json=[{model_path}]",
    )

    assert model_path.is_file()
    cls_imp = WindowManager.get_image_by_title("Classified_sample_cls.tif")
    assert cls_imp is not None
    pred = api.to_numpy(cls_imp)
    assert pred.shape == (48, 48)
    assert float(np.mean(pred[:, :20] == 1)) > 0.95
    assert float(np.mean(pred[:, 28:] == 2)) > 0.95

    prob_imp = WindowManager.get_image_by_title("Probabilities_sample_cls.tif")
    assert prob_imp is not None
    assert api.to_numpy(prob_imp).shape == (2, 48, 48)

    rows = api.results_to_dicts()
    assert len(rows) == 2
    assert rows[0]["Train_Accuracy"] >= 0.95

    # Reload saved JSON model to classify a fresh image without a label map
    img2 = np.full((48, 48), 210.0, dtype=np.float32)
    img2[:, 24:] = 20.0
    api.from_numpy(img2, title="sample_cls2.tif", show=True)

    api.run(
        "Trainable Pixel Classifier...",
        f"input_image=sample_cls2.tif label_image=None load_model_json=[{model_path}]",
    )
    cls_imp2 = WindowManager.get_image_by_title("Classified_sample_cls2.tif")
    assert cls_imp2 is not None
    pred2 = api.to_numpy(cls_imp2)
    assert float(np.mean(pred2[:, :20] == 2)) > 0.95
    assert float(np.mean(pred2[:, 28:] == 1)) > 0.95


def test_08_declarative_pipeline_runner_live_and_dry_run(tmp_path):
    """`Declarative Pipeline Runner...` executes YAML pipelines, writes reports, and supports dry-run."""
    _install_suite_entry_points()

    in_tif = tmp_path / "input_img.tif"
    out_tif = tmp_path / "out_img.tif"
    report_path = tmp_path / "pipeline_report.json"

    arr = np.zeros((32, 32), dtype=np.uint8)
    arr[10:22, 10:22] = 200
    imp_in = api.from_numpy(arr, title="input_img.tif", show=False)
    assert FileSaver(imp_in).save_as_tiff(str(in_tif))

    yaml_path = tmp_path / "demo_pipeline.yaml"
    yaml_path.write_text(
        "name: gui_suite_demo\n"
        "variables:\n"
        "  sigma: 1.0\n"
        "steps:\n"
        "  - id: load\n"
        "    op: open\n"
        "    params:\n"
        "      path: ${in_path}\n"
        "  - id: blur\n"
        "    op: ij.run\n"
        "    inputs: ${load}\n"
        "    params:\n"
        '      command: "Gaussian Blur..."\n'
        '      options: "sigma=${sigma}"\n'
        "  - id: export\n"
        "    op: save\n"
        "    inputs: ${blur}\n"
        "    params:\n"
        "      path: ${out_path}\n",
        encoding="utf-8",
        newline="\n",
    )

    vars_str = f"in_path={in_tif.as_posix()};out_path={out_tif.as_posix()};sigma=1.5"

    # 1. Dry-run mode plans without writing `out_tif`
    api.run(
        "Declarative Pipeline Runner...",
        f"pipeline_file=[{yaml_path}] variables=[{vars_str}] dry_run",
    )
    assert not out_tif.exists()
    dry_rows = api.results_to_dicts()
    assert len(dry_rows) == 3
    assert all(r["Status"] == "planned" for r in dry_rows)

    # 2. Live run writes `out_tif`, writes provenance JSON report, shows output ImagePlus
    api.run(
        "Declarative Pipeline Runner...",
        f"pipeline_file=[{yaml_path}] variables=[{vars_str}] "
        f"report_json=[{report_path}] show_output_images",
    )
    assert out_tif.is_file()
    assert report_path.is_file()
    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_data["name"] == "gui_suite_demo"
    assert len(report_data["steps"]) == 3
    assert all(s["status"] == "ok" for s in report_data["steps"])

    live_rows = api.results_to_dicts()
    assert len(live_rows) == 3
    assert all(r["Status"] == "ok" for r in live_rows)
    # `save` step updates the saved ImagePlus title to `out_img.tif`
    assert WindowManager.get_image_by_title("out_img.tif") is not None
