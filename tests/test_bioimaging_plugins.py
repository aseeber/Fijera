"""Tests for cleanroom bioimaging plugins (`coloc_quant` and `particle_tracker`)."""
from __future__ import annotations

import importlib.util
import math
import pathlib
import shutil
import sys

import numpy as np
import pytest

from pyfiji import api, plugins as dir_plugins
from pyfiji.ext import entry_points
from pyfiji.ij1 import analyzer, executer, macro, menus, prefs, program, roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY32
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
COLOC_DIR = ROOT / "examples" / "plugins" / "coloc_quant"
TRACKER_DIR = ROOT / "examples" / "plugins" / "particle_tracker"


def _load_plugin_module(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class _FakeEntryPoint:
    def __init__(self, name: str, loader, value: str = "fake:plugin"):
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


def _install_bioimaging_entry_points():
    coloc_mod = _load_plugin_module("example_coloc_quant_plugin", COLOC_DIR / "plugin.py")
    tracker_mod = _load_plugin_module(
        "example_particle_tracker_plugin", TRACKER_DIR / "plugin.py"
    )
    entry_points.install(
        menus,
        entry_points_provider=[
            _FakeEntryPoint("coloc_quant", coloc_mod.get_plugins),
            _FakeEntryPoint("particle_tracker", tracker_mod.get_plugins),
        ],
    )
    return coloc_mod, tracker_mod


# ---------------------------------------------------------------------------
# Registration: pyfiji.plugins.install + pyfiji.ext.entry_points.install
# ---------------------------------------------------------------------------


def test_bioimaging_plugins_register_via_directory_config_and_entry_points(
    tmp_path, monkeypatch
):
    """Both plugins register cleanly via `pyfiji.plugins.install` and `entry_points.install`."""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    shutil.copytree(COLOC_DIR, plugins_dir / "coloc_quant")
    shutil.copytree(TRACKER_DIR, plugins_dir / "particle_tracker")

    import os
    monkeypatch.setattr(menus, "plugins_path", lambda: str(plugins_dir) + os.sep)
    added = dir_plugins.install(menus)
    assert added == 2

    submenu = menus.find_menu("Plugins > Fijera Examples")
    assert submenu is not None
    labels = [item.label for item in submenu.items]
    assert "Colocalization Quantifier..." in labels
    assert "Simple Particle Tracker..." in labels
    assert "Colocalization Quantifier..." in executer.COMMANDS
    assert "Simple Particle Tracker..." in executer.COMMANDS

    # Verify lazy directory-installed command executes headlessly
    grad = np.linspace(10.0, 210.0, 32 * 32, dtype=np.float32).reshape(32, 32)
    api.from_numpy(grad, title="dir_c1.tif", show=True)
    api.from_numpy(grad.copy(), title="dir_c2.tif", show=True)
    api.run(
        "Colocalization Quantifier...",
        "channel_1=dir_c1.tif channel_2=dir_c2.tif threshold_method=None",
    )
    dir_rows = api.results_to_dicts()
    assert len(dir_rows) == 1
    assert dir_rows[0]["Pearson_r"] == pytest.approx(1.0, abs=1e-6)

    # Now verify pip entry_points registration on a clean menu bar with zero .show() calls
    menus.reset_menu_bar()
    menus.menu_bar()
    executer.COMMANDS.pop("Colocalization Quantifier...", None)
    executer.COMMANDS.pop("Simple Particle Tracker...", None)
    entry_points._REGISTERED_LABELS.clear()

    coloc_mod = _load_plugin_module("ep_coloc_quant_plugin", COLOC_DIR / "plugin.py")
    tracker_mod = _load_plugin_module(
        "ep_particle_tracker_plugin", TRACKER_DIR / "plugin.py"
    )
    ep_added = entry_points.install(
        menus,
        entry_points_provider=[
            _FakeEntryPoint("coloc_quant", coloc_mod.get_plugins),
            _FakeEntryPoint("particle_tracker", tracker_mod.get_plugins),
        ],
    )
    assert set(ep_added) == {
        "Colocalization Quantifier...",
        "Simple Particle Tracker...",
    }
    ep_submenu = menus.find_menu("Plugins > Fijera Examples")
    assert ep_submenu is not None
    assert {item.label for item in ep_submenu.items} == {
        "Colocalization Quantifier...",
        "Simple Particle Tracker...",
    }


# ---------------------------------------------------------------------------
# ColocalizationQuantifier analytical ground-truth tests
# ---------------------------------------------------------------------------


def test_coloc_quant_identical_positive_channels_and_cytofluorogram():
    """Identical positive channels yield r=1, M1=M2=1, ICQ~0.5 and a 256x256 cytofluorogram."""
    _install_bioimaging_entry_points()

    yy, xx = np.mgrid[:64, :64]
    ch = (20.0 + 2.0 * xx + 1.5 * yy).astype(np.float32)

    api.from_numpy(ch, title="green.tif", show=True)
    api.from_numpy(ch.copy(), title="red.tif", show=True)

    api.run(
        "Colocalization Quantifier...",
        "channel_1=green.tif channel_2=red.tif threshold_method=None show_cytofluorogram",
    )

    rows = api.results_to_dicts()
    assert len(rows) == 1
    row = rows[0]
    assert row["N_pixels"] == pytest.approx(64.0 * 64.0)
    assert row["Pearson_r"] == pytest.approx(1.0, abs=1e-6)
    assert row["Manders_M1"] == pytest.approx(1.0, abs=1e-6)
    assert row["Manders_M2"] == pytest.approx(1.0, abs=1e-6)
    assert row["Manders_tM1"] == pytest.approx(1.0, abs=1e-6)
    assert row["Manders_tM2"] == pytest.approx(1.0, abs=1e-6)
    assert row["Li_ICQ"] == pytest.approx(0.5, abs=0.01)

    cyto = WindowManager.get_image_by_title("Cytofluorogram (green.tif vs red.tif)")
    assert cyto is not None
    assert cyto.image_type == GRAY32
    cyto_arr = api.to_numpy(cyto)
    assert cyto_arr.shape == (256, 256)
    assert float(cyto_arr.max()) > 0.0
    # Identical channels concentrate counts on the bottom-left to top-right diagonal
    anti_diag = np.fliplr(cyto_arr).diagonal()
    assert float(np.sum(anti_diag)) > 0.5 * float(np.sum(cyto_arr))


def test_coloc_quant_anticorrelated_channels():
    """Perfectly anti-correlated channels yield r=-1.0 and ICQ~-0.5."""
    _install_bioimaging_entry_points()

    yy, xx = np.mgrid[:48, :48]
    ch1 = (10.0 + 3.0 * xx + 2.0 * yy).astype(np.float32)
    ch2 = (300.0 - ch1).astype(np.float32)

    api.from_numpy(ch1, title="anti_a.tif", show=True)
    api.from_numpy(ch2, title="anti_b.tif", show=True)

    api.run(
        "Colocalization Quantifier...",
        "channel_1=anti_a.tif channel_2=anti_b.tif threshold_method=None",
    )

    rows = api.results_to_dicts()
    assert len(rows) == 1
    row = rows[0]
    assert row["Pearson_r"] == pytest.approx(-1.0, abs=1e-6)
    assert row["Li_ICQ"] == pytest.approx(-0.5, abs=0.01)


def test_coloc_quant_disjoint_spots_and_thresholded_manders():
    """Disjoint spots yield M1=M2=0; with background noise, Otsu/Mean tM1=tM2=0."""
    _install_bioimaging_entry_points()

    # Pure disjoint spots on zero background
    ch1 = np.zeros((64, 64), dtype=np.float32)
    ch2 = np.zeros((64, 64), dtype=np.float32)
    ch1[10:22, 10:22] = 200.0
    ch2[40:52, 40:52] = 180.0

    api.from_numpy(ch1, title="spot1.tif", show=True)
    api.from_numpy(ch2, title="spot2.tif", show=True)

    api.run(
        "Colocalization Quantifier...",
        "channel_1=spot1.tif channel_2=spot2.tif threshold_method=None",
    )
    row = api.results_to_dicts()[0]
    assert row["Manders_M1"] == pytest.approx(0.0, abs=1e-6)
    assert row["Manders_M2"] == pytest.approx(0.0, abs=1e-6)
    assert row["Pearson_r"] < 0.0

    # Disjoint spots on positive background (10.0): thresholded tM1/tM2 drop to 0.0
    ch1_bg = ch1 + 10.0
    ch2_bg = ch2 + 10.0
    api.from_numpy(ch1_bg, title="spot1_bg.tif", show=True)
    api.from_numpy(ch2_bg, title="spot2_bg.tif", show=True)

    for method in ("Otsu", "Mean"):
        api.run(
            "Colocalization Quantifier...",
            f"channel_1=spot1_bg.tif channel_2=spot2_bg.tif threshold_method={method}",
        )
        trow = api.results_to_dicts()[0]
        assert trow["Manders_M1"] == pytest.approx(1.0, abs=1e-6)
        assert trow["Manders_tM1"] == pytest.approx(0.0, abs=1e-6)
        assert trow["Manders_tM2"] == pytest.approx(0.0, abs=1e-6)


def test_coloc_quant_roi_restriction_and_active_multichannel():
    """`use_roi` restricts calculation to the ROI mask and supports `Active C1`/`Active C2`."""
    _install_bioimaging_entry_points()

    yy, xx = np.mgrid[:64, :64]
    # Left half: identical gradients; Right half: anti-correlated gradients
    ch1 = (10.0 + 3.0 * xx + 2.0 * yy).astype(np.float32)
    ch2 = ch1.copy()
    ch2[:, 32:] = 500.0 - ch1[:, 32:]

    stack = np.stack([ch1, ch2], axis=0)
    imp = api.from_numpy(stack, title="dual_stack.tif", show=True)
    # Place rectangular ROI strictly inside the identical left half (20x20 = 400 pixels)
    imp.roi = roi_module.Roi(4, 6, 20, 20, type=roi_module.RECTANGLE)

    api.run(
        "Colocalization Quantifier...",
        "channel_1=[Active C1] channel_2=[Active C2] threshold_method=None use_roi",
    )
    roi_row = api.results_to_dicts()[0]
    assert roi_row["N_pixels"] == pytest.approx(400.0)
    assert roi_row["Pearson_r"] == pytest.approx(1.0, abs=1e-6)
    assert roi_row["Manders_M1"] == pytest.approx(1.0, abs=1e-6)
    assert roi_row["Manders_M2"] == pytest.approx(1.0, abs=1e-6)

    # Without `use_roi`, all 4096 pixels are evaluated and Pearson_r drops well below 1.0
    api.run(
        "Colocalization Quantifier...",
        "channel_1=[Active C1] channel_2=[Active C2] threshold_method=None",
    )
    full_row = api.results_to_dicts()[0]
    assert full_row["N_pixels"] == pytest.approx(64.0 * 64.0)
    assert full_row["Pearson_r"] < 0.8


# ---------------------------------------------------------------------------
# SimpleParticleTracker synthetic multi-particle stack tests
# ---------------------------------------------------------------------------


def _make_gaussian_particle_stack(
    *,
    n_frames: int = 10,
    height: int = 128,
    width: int = 128,
    particles: list[tuple[float, float, float, float, float]],
    sigma: float = 1.8,
    background: float = 10.0,
) -> np.ndarray:
    """Create `(n_frames, height, width)` stack with moving 2D Gaussian particles.

    Each particle tuple is `(x0, y0, dx, dy, amplitude)`.
    """
    yy, xx = np.mgrid[:height, :width].astype(np.float64)
    stack = np.full((n_frames, height, width), background, dtype=np.float32)
    inv_2s2 = 1.0 / (2.0 * sigma * sigma)
    for t in range(n_frames):
        frame = np.full((height, width), background, dtype=np.float64)
        for x0, y0, dx, dy, amp in particles:
            cx = x0 + t * dx
            cy = y0 + t * dy
            frame += amp * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) * inv_2s2)
        stack[t] = frame.astype(np.float32)
    return stack


def test_simple_particle_tracker_recovers_three_known_trajectories():
    """Tracks 3 moving Gaussian particles in a 10-frame 128x128 stack with subpixel accuracy."""
    _install_bioimaging_entry_points()

    # (x0, y0, dx, dy, amplitude) — well-separated trajectories with distinct speeds
    particles = [
        (20.0, 25.0, 3.0, 0.5, 220.0),    # speed = hypot(3.0, 0.5) ≈ 3.0414
        (95.0, 25.0, -2.0, 2.5, 200.0),   # speed = hypot(-2.0, 2.5) ≈ 3.2016
        (30.0, 100.0, 1.5, -3.0, 240.0),  # speed = hypot(1.5, -3.0) ≈ 3.3541
    ]
    n_frames = 10
    stack = _make_gaussian_particle_stack(
        n_frames=n_frames,
        height=128,
        width=128,
        particles=particles,
        sigma=1.8,
        background=10.0,
    )

    imp = api.from_numpy(stack, title="moving_spots.tif", show=True)
    assert api.active_image() is imp

    api.run(
        "Simple Particle Tracker...",
        "min_intensity=0 spot_radius=3 max_displacement=10.0 min_track_length=3 add_overlay",
    )

    rows = api.results_to_dicts()
    assert len(rows) == 3

    expected_speeds = sorted(math.hypot(dx, dy) for _, _, dx, dy, _ in particles)
    expected_net_disps = sorted(
        (n_frames - 1) * math.hypot(dx, dy) for _, _, dx, dy, _ in particles
    )
    expected_msds = sorted(dx * dx + dy * dy for _, _, dx, dy, _ in particles)

    got_speeds = sorted(row["MeanSpeed"] for row in rows)
    got_net_disps = sorted(row["NetDisplacement"] for row in rows)
    got_total_dists = sorted(row["TotalDistance"] for row in rows)
    got_msds = sorted(row["MSD_Lag1"] for row in rows)

    for idx, row in enumerate(rows, start=1):
        assert row["TrackID"] == pytest.approx(float(idx))
        assert row["N_Frames"] == pytest.approx(float(n_frames))
        assert row["StartFrame"] == pytest.approx(1.0)
        assert row["EndFrame"] == pytest.approx(float(n_frames))

    assert got_speeds == pytest.approx(expected_speeds, abs=0.05)
    assert got_net_disps == pytest.approx(expected_net_disps, abs=0.25)
    assert got_total_dists == pytest.approx(expected_net_disps, abs=0.25)
    assert got_msds == pytest.approx(expected_msds, abs=0.25)

    # Verify color-coded POLYLINE track overlays attached to ImagePlus
    assert imp.overlay is not None
    assert len(imp.overlay) == 3
    colors = set()
    for idx, track_roi in enumerate(imp.overlay, start=1):
        assert track_roi.type == roi_module.POLYLINE
        assert track_roi.name == f"Track_{idx}"
        assert len(track_roi.xs) == n_frames
        assert len(track_roi.ys) == n_frames
        assert track_roi.stroke_color is not None
        colors.add(track_roi.stroke_color)
    assert len(colors) == 3


def test_simple_particle_tracker_filters_short_tracks_and_respects_add_overlay_flag():
    """Short transient blips are excluded by `min_track_length` and omitting `add_overlay` skips overlay."""
    _install_bioimaging_entry_points()

    particles = [
        (40.0, 40.0, 2.0, 1.0, 200.0),
    ]
    stack = _make_gaussian_particle_stack(
        n_frames=6,
        height=96,
        width=96,
        particles=particles,
        sigma=1.6,
        background=5.0,
    )
    # Add a 2-frame transient blip far away on frames 2 and 3 only
    yy, xx = np.mgrid[:96, :96].astype(np.float64)
    blip = 200.0 * np.exp(-((xx - 80.0) ** 2 + (yy - 80.0) ** 2) / (2.0 * 1.6**2))
    stack[2] += blip.astype(np.float32)
    stack[3] += blip.astype(np.float32)

    imp = api.from_numpy(stack, title="filtered_spots.tif", show=True)

    api.run(
        "Simple Particle Tracker...",
        "min_intensity=50 spot_radius=3 max_displacement=8.0 min_track_length=4",
    )

    rows = api.results_to_dicts()
    assert len(rows) == 1
    assert rows[0]["N_Frames"] == pytest.approx(6.0)
    assert rows[0]["MeanSpeed"] == pytest.approx(math.hypot(2.0, 1.0), abs=0.05)
    assert imp.overlay is None
