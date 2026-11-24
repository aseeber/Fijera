"""Tests for flagship example plugins (`examples/plugins/seg_demo`, `batch_quant`) and Editor Python output."""
from __future__ import annotations

import csv
import importlib.util
import pathlib
import shutil
import sys

import numpy as np
import pytest

from pyfiji import api, plugins as dir_plugins
from pyfiji.ext import entry_points, readers
from pyfiji.ij1 import analyzer, editor, executer, macro, menus, prefs, program, roi_manager
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEG_DEMO_DIR = ROOT / "examples" / "plugins" / "seg_demo"
BATCH_QUANT_DIR = ROOT / "examples" / "plugins" / "batch_quant"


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
    roi_manager.reset_statics()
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
        roi_manager.reset_statics()
        analyzer.get_results_table().reset()
        program.reset_system_table()
        macro.set_options(None)
        IJ.logs.clear()
        IJ.statuses.clear()


def test_example_plugins_register_via_directory_config_and_entry_points(tmp_path, monkeypatch):
    """Both plugins register on the menu bar via `pyfiji.plugins.install` and `entry_points.install`."""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    shutil.copytree(SEG_DEMO_DIR, plugins_dir / "seg_demo")
    shutil.copytree(BATCH_QUANT_DIR, plugins_dir / "batch_quant")

    import os
    monkeypatch.setattr(menus, "plugins_path", lambda: str(plugins_dir) + os.sep)
    added = dir_plugins.install(menus)
    assert added == 2

    submenu = menus.find_menu("Plugins > PyFiji Examples")
    assert submenu is not None
    labels = [item.label for item in submenu.items]
    assert "Nuclei Segmentation Demo..." in labels
    assert "Batch Folder Quantifier..." in labels
    assert "Nuclei Segmentation Demo..." in executer.COMMANDS
    assert "Batch Folder Quantifier..." in executer.COMMANDS

    # Now verify pip entry_points registration on a clean menu bar with zero .show() calls.
    menus.reset_menu_bar()
    menus.menu_bar()
    executer.COMMANDS.pop("Nuclei Segmentation Demo...", None)
    executer.COMMANDS.pop("Batch Folder Quantifier...", None)
    entry_points._REGISTERED_LABELS.clear()

    seg_mod = _load_plugin_module("example_seg_demo_plugin", SEG_DEMO_DIR / "plugin.py")
    batch_mod = _load_plugin_module("example_batch_quant_plugin", BATCH_QUANT_DIR / "plugin.py")

    eps = [
        _FakeEntryPoint("seg_demo", seg_mod.get_plugins),
        _FakeEntryPoint("batch_quant", batch_mod.get_plugins),
    ]
    ep_added = entry_points.install(menus, entry_points_provider=eps)
    assert set(ep_added) == {"Nuclei Segmentation Demo...", "Batch Folder Quantifier..."}
    ep_submenu = menus.find_menu("Plugins > PyFiji Examples")
    assert ep_submenu is not None
    assert {item.label for item in ep_submenu.items} == {
        "Nuclei Segmentation Demo...",
        "Batch Folder Quantifier...",
    }


def test_nuclei_segmentation_demo_end_to_end():
    """`NucleiSegmentationDemo` segments 3 synthetic blobs into ROIs, overlay, and ResultsTable."""
    seg_mod = _load_plugin_module("example_seg_demo_e2e", SEG_DEMO_DIR / "plugin.py")
    entry_points.install(
        menus,
        entry_points_provider=[_FakeEntryPoint("seg_demo", seg_mod.get_plugins)],
    )

    img = np.full((256, 256), 15, dtype=np.uint8)
    yy, xx = np.ogrid[:256, :256]
    blobs = [
        (50, 60, 12, 200),   # (cy, cx, radius, intensity)
        (140, 130, 16, 220),
        (200, 190, 10, 180),
    ]
    for cy, cx, r, val in blobs:
        mask = (yy - cy) ** 2 + (xx - cx) ** 2 <= r**2
        img[mask] = val

    imp = api.from_numpy(img, title="nuclei_test.tif", show=True)
    assert api.active_image() is imp

    api.run(
        "Nuclei Segmentation Demo...",
        "method=[Otsu (NumPy)] min_area=50 add_rois measure",
    )

    rm = roi_manager.get_instance2()
    assert rm is not None
    assert rm.get_count() == 3
    assert imp.overlay is not None and len(imp.overlay) == 3

    rows = api.results_to_dicts()
    assert len(rows) == 3
    areas = sorted(row["Area"] for row in rows)
    expected_areas = sorted(
        int(np.count_nonzero((yy - cy) ** 2 + (xx - cx) ** 2 <= r**2))
        for cy, cx, r, _ in blobs
    )
    assert areas == [float(a) for a in expected_areas]
    for row in rows:
        assert row["Mean"] >= 180.0
        assert "CentroidX" in row and "CentroidY" in row


def test_batch_folder_quantifier_end_to_end(tmp_path):
    """`BatchFolderQuantifier` quantifies TIFF and `.npy` images into CSV and ResultsTable."""
    batch_mod = _load_plugin_module("example_batch_quant_e2e", BATCH_QUANT_DIR / "plugin.py")
    readers.install()
    entry_points.install(
        menus,
        entry_points_provider=[_FakeEntryPoint("batch_quant", batch_mod.get_plugins)],
    )

    data_dir = tmp_path / "inputs"
    data_dir.mkdir()

    # 1. Single-channel TIFF with a bright 10x10 square (area=100) on 0 background
    tif_arr = np.zeros((32, 32), dtype=np.uint8)
    tif_arr[4:14, 4:14] = 200
    imp_tif = api.from_numpy(tif_arr, title="sample_a.tif")
    assert FileSaver(imp_tif).save_as_tiff(str(data_dir / "sample_a.tif"))

    # 2. Multi-channel `.npy` stack (2, 16, 16) -> 2 channels
    npy_arr = np.zeros((2, 16, 16), dtype=np.uint16)
    npy_arr[0, 2:6, 2:6] = 1000
    npy_arr[1, 8:12, 8:12] = 2000
    np.save(str(data_dir / "sample_b.npy"), npy_arr)

    out_csv = tmp_path / "out" / "quant.csv"
    api.run(
        "Batch Folder Quantifier...",
        f"input_folder=[{data_dir}] output_csv=[{out_csv}] file_pattern=* auto_threshold_method=Otsu",
    )

    assert out_csv.is_file()
    with out_csv.open("r", encoding="utf-8", newline="") as fh:
        csv_rows = list(csv.DictReader(fh))

    # 1 channel from sample_a.tif + 2 channels from sample_b.npy = 3 rows
    assert len(csv_rows) == 3
    assert [r["File"] for r in csv_rows] == ["sample_a.tif", "sample_b.npy", "sample_b.npy"]
    assert [float(r["Channel"]) for r in csv_rows] == [1.0, 1.0, 2.0]
    assert float(csv_rows[0]["ForegroundPixels"]) == pytest.approx(100.0)
    assert float(csv_rows[1]["ForegroundMean"]) == pytest.approx(1000.0)
    assert float(csv_rows[2]["ForegroundMean"]) == pytest.approx(2000.0)

    rt_rows = api.results_to_dicts()
    assert len(rt_rows) == 3
    assert [r["File"] for r in rt_rows] == ["sample_a.tif", "sample_b.npy", "sample_b.npy"]


def test_editor_run_python_routes_stdout_stderr_and_tracebacks_to_ij_log(app):
    """Clicking `Run` on a `.py` script in `Editor` routes print output and tracebacks to `IJ.log`."""
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create(
            "hello.py",
            "import sys\n"
            "print('hello from stdout')\n"
            "print('hello from stderr', file=sys.stderr)\n",
        )
        ed.run_button.click()

        joined = "\n".join(IJ.logs)
        assert "hello from stdout" in joined
        assert "hello from stderr" in joined

        IJ.logs.clear()
        ed.ta.setPlainText(
            "def boom():\n"
            "    raise ValueError('bad parameter')\n"
            "boom()\n"
        )
        ret = ed.run_button.click()
        assert ret is None

        err_joined = "\n".join(IJ.logs)
        assert "Traceback" in err_joined
        assert "ValueError: bad parameter" in err_joined
    finally:
        ed.close()
