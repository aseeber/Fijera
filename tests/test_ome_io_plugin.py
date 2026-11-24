"""Tests for the cleanroom `ome_io` GUI plugin and `docs/python-api.md` / `README.md` consistency."""
from __future__ import annotations

import importlib.util
import os
import pathlib
import re
import shutil
import sys

import numpy as np
import pytest
import tifffile

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from pyfiji import api, plugins as dir_plugins
from pyfiji.ext import entry_points
from pyfiji.ext.virtual_stack import TiffVirtualStack
from pyfiji.ij1 import executer, macro, menus, prefs, program
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
OME_IO_DIR = ROOT / "examples" / "plugins" / "ome_io"


def _load_ome_io_module(mod_name: str):
    pkg_init = OME_IO_DIR / "ome_io" / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        mod_name,
        pkg_init,
        submodule_search_locations=[str(pkg_init.parent)],
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


class _FakeEntryPoint:
    def __init__(self, name: str, loader, value: str = "ome_io:get_plugins"):
        self.name = name
        self.value = value
        self.group = entry_points.GROUP
        self._loader = loader

    def load(self):
        return self._loader


@pytest.fixture(autouse=True)
def _isolated_state(tmp_path: pathlib.Path):
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    WindowManager.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    try:
        yield
    finally:
        for img in list(WindowManager.images):
            if hasattr(img, "close"):
                img.close()
        active = WindowManager.current_image
        if active is not None and hasattr(active, "close"):
            active.close()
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
        program.reset_system_table()
        macro.set_options(None)
        IJ.logs.clear()
        IJ.statuses.clear()


def test_ome_io_discovery_via_pyfiji_config_and_entry_points(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`ome_io` registers via both drop-in `pyfiji.config` and `entry_points(group="pyfiji.plugins")`."""
    pyproject_data = tomllib.loads((OME_IO_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    ep_table = pyproject_data["project"]["entry-points"]["pyfiji.plugins"]
    assert ep_table == {"ome_io": "ome_io:get_plugins"}

    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    shutil.copytree(OME_IO_DIR, plugins_dir / "ome_io")

    monkeypatch.setattr(menus, "plugins_path", lambda: str(plugins_dir) + os.sep)
    added = dir_plugins.install(menus)
    assert added == 2

    submenu = menus.find_menu("Plugins > PyFiji Examples")
    assert submenu is not None
    labels = [item.label for item in submenu.items]
    assert "Open Virtual TIFF / OME-TIFF..." in labels
    assert "Save as OME-TIFF..." in labels
    assert "Open Virtual TIFF / OME-TIFF..." in executer.COMMANDS
    assert "Save as OME-TIFF..." in executer.COMMANDS

    # Exercise directory-registered Save + Open lazily through pyfiji.config
    arr3d = np.arange(3 * 8 * 10, dtype=np.uint16).reshape(3, 8, 10)
    api.from_numpy(arr3d, title="dir_stack.tif", show=True)
    dir_out = tmp_path / "dir_roundtrip.ome.tif"
    api.run(
        "Save as OME-TIFF...",
        f"output_path=[{dir_out}] compression=None",
    )
    assert dir_out.is_file()

    WindowManager.reset()
    api.run(
        "Open Virtual TIFF / OME-TIFF...",
        f"file_path=[{dir_out}] cache_size=2",
    )
    dir_reopened = api.active_image()
    assert dir_reopened is not None
    assert dir_reopened.is_virtual() is True
    assert np.array_equal(api.to_numpy(dir_reopened), arr3d)
    dir_reopened.close()

    # Now verify entry_points registration on a clean menu bar with zero .show() calls
    menus.reset_menu_bar()
    menus.menu_bar()
    executer.COMMANDS.pop("Open Virtual TIFF / OME-TIFF...", None)
    executer.COMMANDS.pop("Save as OME-TIFF...", None)
    entry_points._REGISTERED_LABELS.clear()

    ome_mod = _load_ome_io_module("example_ome_io_ep")
    ep_added = entry_points.install(
        menus,
        entry_points_provider=[_FakeEntryPoint("ome_io", ome_mod.get_plugins)],
    )
    assert set(ep_added) == {
        "Open Virtual TIFF / OME-TIFF...",
        "Save as OME-TIFF...",
    }
    ep_submenu = menus.find_menu("Plugins > PyFiji Examples")
    assert ep_submenu is not None
    assert {item.label for item in ep_submenu.items} == {
        "Open Virtual TIFF / OME-TIFF...",
        "Save as OME-TIFF...",
    }


def test_ome_io_roundtrip_calibrated_5d_and_3d_virtual_stack(tmp_path: pathlib.Path) -> None:
    """Save calibrated 3D & 5D images via `Save as OME-TIFF...` and reopen via `Open Virtual TIFF / OME-TIFF...`."""
    ome_mod = _load_ome_io_module("example_ome_io_e2e")
    entry_points.install(
        menus,
        entry_points_provider=[_FakeEntryPoint("ome_io", ome_mod.get_plugins)],
    )

    # 1. Calibrated 5D (T=2, Z=3, C=2, H=16, W=20) uint16 hyperstack with deflate compression
    cube = np.arange(2 * 3 * 2 * 16 * 20, dtype=np.uint16).reshape(2, 3, 2, 16, 20)
    cal5 = Calibration()
    cal5.pixel_width = 0.325
    cal5.pixel_height = 0.325
    cal5.pixel_depth = 1.5
    cal5.set_unit("µm")
    cal5.frame_interval = 2.5
    cal5.time_unit = "s"

    imp5 = api.from_numpy(cube, title="hyper5d.tif", calibration=cal5, show=True)
    imp5.set_prop("OME.ChannelNames", "DAPI\nGFP")

    out5 = tmp_path / "calibrated 5d.ome.tif"
    IJ.logs.clear()
    api.run(
        "Save as OME-TIFF...",
        f"output_path=[{out5}] compression=deflate",
    )
    assert out5.is_file()
    save_log = "\n".join(IJ.logs)
    assert str(out5) in save_log
    assert "TZCYX" in save_log

    with tifffile.TiffFile(str(out5)) as tf:
        assert tf.is_ome
        assert int(tf.pages[0].compression) in (8, 32946)

    WindowManager.reset()
    IJ.logs.clear()
    api.run(
        "Open Virtual TIFF / OME-TIFF...",
        f"file_path=[{out5}] cache_size=3",
    )
    vimp5 = api.active_image()
    assert vimp5 is not None
    try:
        assert vimp5.is_virtual() is True
        assert isinstance(vimp5.planes, TiffVirtualStack)
        assert vimp5.planes.cache_size == 3
        assert (vimp5.width, vimp5.height) == (20, 16)
        assert (vimp5.n_channels, vimp5.n_slices, vimp5.n_frames) == (2, 3, 2)
        assert vimp5.calibration.pixel_width == pytest.approx(0.325)
        assert vimp5.calibration.pixel_height == pytest.approx(0.325)
        assert vimp5.calibration.pixel_depth == pytest.approx(1.5)
        assert vimp5.calibration.unit == "µm"
        assert vimp5.calibration.frame_interval == pytest.approx(2.5)
        assert vimp5.get_prop("OME.ChannelNames") == "DAPI\nGFP"
        assert np.array_equal(api.to_numpy(vimp5, hyperstack=True), cube)
        assert len(vimp5.planes.cached_slices()) <= 3

        open_log = "\n".join(IJ.logs)
        assert "W=20" in open_log and "H=16" in open_log
        assert "C=2" in open_log and "Z=3" in open_log and "T=2" in open_log
        assert "0.325" in open_log
    finally:
        vimp5.close()
        assert vimp5.planes.closed is True

    # 2. Calibrated 3D (Z=4, H=12, W=14) float32 stack
    WindowManager.reset()
    vol3 = (np.arange(4 * 12 * 14, dtype=np.float32).reshape(4, 12, 14) * 0.25) - 2.0
    cal3 = Calibration()
    cal3.pixel_width = 0.5
    cal3.pixel_height = 0.5
    cal3.pixel_depth = 2.0
    cal3.set_unit("µm")
    api.from_numpy(vol3, title="stack3d.tif", calibration=cal3, show=True)

    out3 = tmp_path / "stack3d.ome.tif"
    IJ.logs.clear()
    api.run(
        "Save as OME-TIFF...",
        f"output_path=[{out3}] compression=None",
    )
    assert out3.is_file()
    assert "ZYX" in "\n".join(IJ.logs)

    WindowManager.reset()
    api.run(
        "Open Virtual TIFF / OME-TIFF...",
        f"file_path=[{out3}] cache_size=2",
    )
    vimp3 = api.active_image()
    assert vimp3 is not None
    try:
        assert vimp3.is_virtual() is True
        assert (vimp3.n_channels, vimp3.n_slices, vimp3.n_frames) == (1, 4, 1)
        assert vimp3.calibration.pixel_width == pytest.approx(0.5)
        assert vimp3.calibration.pixel_depth == pytest.approx(2.0)
        assert np.array_equal(api.to_numpy(vimp3), vol3)
    finally:
        vimp3.close()


def test_ome_io_plugin_error_guards_without_active_image_or_missing_file(
    tmp_path: pathlib.Path,
) -> None:
    """Missing active image or missing input path reports cleanly via `IJ.error`."""
    ome_mod = _load_ome_io_module("example_ome_io_err")
    entry_points.install(
        menus,
        entry_points_provider=[_FakeEntryPoint("ome_io", ome_mod.get_plugins)],
    )

    WindowManager.reset()
    IJ.logs.clear()
    api.run("Save as OME-TIFF...", f"output_path=[{tmp_path / 'unused.ome.tif'}]")
    assert any("No image open" in msg for msg in IJ.logs)

    IJ.logs.clear()
    missing = tmp_path / "does_not_exist.ome.tif"
    api.run("Open Virtual TIFF / OME-TIFF...", f"file_path=[{missing}] cache_size=4")
    assert any("File not found" in msg for msg in IJ.logs)


def test_python_api_doc_and_readme_links_and_lf_endings() -> None:
    """`docs/python-api.md` and `ome_io` files use LF and all `README.md` links resolve on disk."""
    doc_path = ROOT / "docs" / "python-api.md"
    assert doc_path.is_file()
    raw_doc = doc_path.read_bytes()
    assert b"\r\n" not in raw_doc, "docs/python-api.md must use LF line endings"

    doc_text = raw_doc.decode("utf-8")
    for expected in (
        "to_numpy",
        "from_numpy",
        "open_image",
        "virtual=True",
        "save_ome_tiff",
        "roi_to_mask",
        "mask_to_roi",
        "results_to_dicts",
        "dicts_to_results",
        "--batch",
        "--eval",
        "--macro",
        "--run",
        "--info",
        "--list-plugins",
        "--json",
        "scikit-image",
        "scipy.ndimage",
        "napari",
        "pyfiji.plugins",
    ):
        assert expected in doc_text, f"docs/python-api.md missing {expected!r}"

    for rel in (
        "examples/plugins/ome_io/pyfiji.config",
        "examples/plugins/ome_io/pyproject.toml",
        "examples/plugins/ome_io/README.md",
        "examples/plugins/ome_io/ome_io/__init__.py",
    ):
        p = ROOT / rel
        assert p.is_file(), f"missing {rel}"
        assert b"\r\n" not in p.read_bytes(), f"{rel} must use LF line endings"

    readme_path = ROOT / "README.md"
    readme_text = readme_path.read_text(encoding="utf-8")
    for expected_ref in (
        "docs/python-api.md",
        "examples/plugins/ome_io/README.md",
        "examples/plugins/coloc_quant/README.md",
        "examples/plugins/particle_tracker/README.md",
        "save_ome_tiff",
        "--info",
        "--list-plugins",
    ):
        assert expected_ref in readme_text, f"README.md missing {expected_ref!r}"

    # Every relative local markdown link in README.md and docs/python-api.md resolves on disk
    for md_path, text in ((readme_path, readme_text), (doc_path, doc_text)):
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (md_path.parent / target).resolve()
            assert resolved.exists(), f"{md_path.name} broken link: {target!r} -> {resolved}"
