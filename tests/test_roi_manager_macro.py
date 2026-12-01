"""Tests for ParticleAnalyzer add-to-manager, RoiManager measure/save, and macro roiManager."""
from __future__ import annotations

import pathlib
import sys
import threading
import zipfile

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import (  # noqa: E402
    analyzer,
    executer,
    generic_dialog,
    interpreter,
    macro,
    particle_analyzer as pa,
    prefs,
    roi_decoder,
    roi_manager as rm_module,
    text_panel,
    text_window,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus  # noqa: E402
from pyfiji.ij1.image_processor import NO_LUT_UPDATE  # noqa: E402
from pyfiji.ij1.results_table import ResultsTable  # noqa: E402
from pyfiji.ij1.roi import Roi  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402


@pytest.fixture(autouse=True)
def _clean():
    """Restore IJ1 global statics after each test."""
    saved_name = threading.current_thread().name
    saved_options = pa._static_options
    prefs.reset()
    rm_module.reset_statics()
    interpreter.Interpreter.instance = None
    IJ.set_text_panel(None)
    yield
    IJ.set_text_panel(None)
    rm_module.reset_statics()
    interpreter.Interpreter.instance = None
    pa._static_options = saved_options
    pa._static_min_size, pa._static_max_size = pa.DEFAULT_MIN_SIZE, pa.DEFAULT_MAX_SIZE
    pa._static_min_circularity, pa._static_max_circularity = 0.0, 1.0
    pa._static_show_choice = pa.NOTHING
    pa._pixel_units = False
    pa.set_results_table(None)
    pa.set_summary_table(None)
    pa.set_roi_manager(None)
    analyzer.set_results_table(None)
    analyzer._load_statics()
    prefs.reset()
    macro.set_options(None)
    macro.reset_abort()
    macro.batch_mode = False
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None
    text_window.show_listener = None
    WindowManager.reset()


def _install_results_window() -> None:
    """Install a headless Results TextWindow listener so multi-row Measure keeps all rows."""
    class _ResultsWin:
        def __init__(self, title, headings, lines, width, height):
            self.title = title
            self.text_panel = text_panel.TextPanel(title)
            if headings:
                self.text_panel.set_column_headings(headings)
            for line in lines:
                self.text_panel.append(line)
            WindowManager.add_window(self)

        def get_title(self):
            return self.title

        def to_front(self):
            pass

        def get_text_panel(self):
            return self.text_panel

        def set_column_headings(self, headings):
            self.text_panel.set_column_headings(headings)

        def close(self):
            WindowManager.remove_window(self)
            IJ.set_text_panel(None)

    text_window.show_listener = _ResultsWin


def _particles_board() -> np.ndarray:
    """Return a 16x16 uint8 plane with three separated bright squares."""
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[1:4, 1:4] = 200      # 3x3 = 9 px
    arr[1:5, 8:12] = 220     # 4x4 = 16 px
    arr[9:13, 3:8] = 240     # 4x5 = 20 px
    return arr


def _make_thresholded_board(name: str = "board") -> ImagePlus:
    imp = ImagePlus(name, _particles_board()[None, :, :])
    imp.set_threshold(128, 255, NO_LUT_UPDATE)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


# ---------------------------------------------------------------------------
# ParticleAnalyzer ADD_TO_MANAGER
# ---------------------------------------------------------------------------

def test_particle_analyzer_add_to_roi_manager_headless_and_macro_step():
    """Workflow 1.10: Analyze Particles... size=0-Infinity display clear summarize add."""
    imp = _make_thresholded_board("pa_board")
    analyzer.get_results_table().increment_counter()
    analyzer.get_results_table().add_value("Area", 999.0)

    executer.run_with_options(
        "Analyze Particles...",
        "size=0-Infinity display clear summarize add",
        imp,
    )

    rm = rm_module.get_instance()
    assert rm is not None
    assert rm.get_count() == 3
    rois = rm.get_rois_as_array()
    assert len(rois) == 3
    assert imp.roi is None

    rt = analyzer.get_results_table()
    assert rt.size() == 3
    assert sorted(rt.get_column("Area")) == [9.0, 16.0, 20.0]


def test_particle_analyzer_set_roi_manager_and_reset_counter():
    """set_roi_manager appends to explicit manager; default manager resets on CLEAR_WORKSHEET."""
    imp = _make_thresholded_board("pa_explicit")
    explicit = rm_module.RoiManager()
    explicit.add_roi(Roi(0, 0, 2, 2))
    assert explicit.get_count() == 1

    pa.set_roi_manager(explicit)
    plugin = pa.ParticleAnalyzer(
        pa.ADD_TO_MANAGER | pa.CLEAR_WORKSHEET | pa.SHOW_RESULTS,
        analyzer.AREA,
        ResultsTable(),
        0.0,
        float("inf"),
    )
    assert plugin.analyze(imp) is True
    # ParticleAnalyzer.java:982 skips reset when staticRoiManager was explicitly supplied.
    assert explicit.get_count() == 4

    # Default singleton manager IS reset on the first particle when CLEAR_WORKSHEET is set.
    rm_module.reset_statics()
    singleton = rm_module.get_roi_manager()
    singleton.add_roi(Roi(0, 0, 2, 2))
    assert singleton.get_count() == 1

    imp2 = _make_thresholded_board("pa_reset")
    plugin2 = pa.ParticleAnalyzer(
        pa.ADD_TO_MANAGER | pa.CLEAR_WORKSHEET | pa.SHOW_RESULTS,
        analyzer.AREA,
        ResultsTable(),
        0.0,
        float("inf"),
    )
    assert plugin2.analyze(imp2) is True
    assert singleton.get_count() == 3


def test_particle_analyzer_add_to_manager_with_window_listener():
    """When windowed (show_listener set, non-batch), executer opens RoiManager frame."""
    opened = []

    class _Win:
        def __init__(self, rm_inst):
            self.rm_inst = rm_inst
            self.title = "ROI Manager"

        def get_title(self):
            return self.title

        def to_front(self):
            pass

        def update_display(self):
            pass

        def close(self):
            pass

    def _listener(rm_inst):
        win = _Win(rm_inst)
        opened.append(rm_inst)
        return win

    rm_module.show_listener = _listener
    imp = _make_thresholded_board("pa_win")
    executer.run_with_options(
        "Analyze Particles...",
        "size=0-Infinity add",
        imp,
    )
    assert len(opened) == 1
    assert rm_module.get_instance().get_count() == 3


# ---------------------------------------------------------------------------
# RoiManager.measure & RoiManager.save / open
# ---------------------------------------------------------------------------

def test_roi_manager_measure_all_and_selected_restores_roi():
    """RoiManager.measure measures selected ROIs or all ROIs and leaves imp cleanly restored."""
    _install_results_window()
    arr = np.full((12, 12), 10, dtype=np.uint8)
    arr[1:3, 1:3] = 50    # area 4, mean 50
    arr[5:8, 5:8] = 100   # area 9, mean 100
    imp = ImagePlus("meas", arr[None, :, :])
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    rm = rm_module.RoiManager()
    rm.add_roi(Roi(1, 1, 2, 2))
    rm.add_roi(Roi(5, 5, 3, 3))

    # Measure all (none selected) -> both ROIs measured, imp ROI cleared (>1 ROI)
    imp.set_roi(Roi(0, 0, 1, 1))
    assert rm.measure(imp) is True
    rt = analyzer.get_results_table()
    assert rt.size() == 2
    assert list(rt.get_column("Area")) == [4.0, 9.0]
    assert list(rt.get_column("Mean")) == [50.0, 100.0]
    assert imp.roi is None

    # Select only index 1 and measure -> only 1 ROI measured, single ROI stays on imp
    rt.reset()
    IJ.get_text_panel().clear()
    rm.select(1)
    assert rm.measure(imp) is True
    assert rt.size() == 1
    assert list(rt.get_column("Area")) == [9.0]
    assert list(rt.get_column("Mean")) == [100.0]
    assert imp.roi is not None


def test_roi_manager_measure_stack_position_restored():
    """ROIs tagged with stack slice position measure on their slice and restore original slice."""
    _install_results_window()
    stack = np.zeros((3, 8, 8), dtype=np.uint8)
    stack[0, 1:3, 1:3] = 30
    stack[2, 1:3, 1:3] = 90
    imp = ImagePlus("stk", stack)
    imp.set_slice(1)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    r1 = Roi(1, 1, 2, 2)
    r1.set_position(1)
    r2 = Roi(1, 1, 2, 2)
    r2.set_position(3)

    rm = rm_module.RoiManager()
    rm.add_roi(r1)
    rm.add_roi(r2)
    assert rm.measure(imp) is True

    rt = analyzer.get_results_table()
    assert rt.size() == 2
    assert list(rt.get_column("Mean")) == [30.0, 90.0]
    assert imp.current_slice == 1


def test_roi_manager_save_zip_and_single_roi_roundtrip(tmp_path):
    """RoiManager.save writes valid .zip (decodable by roi_decoder) and single .roi."""
    rm = rm_module.RoiManager()
    r1 = Roi(2, 3, 4, 5)
    r1.name = "alpha"
    r2 = Roi(6, 7, 3, 4)
    r2.name = "alpha"  # duplicate name triggers get_unique_name
    r3 = Roi(1, 1, 2, 2)
    r3.name = "beta"
    rm.add_roi(r1)
    rm.add_roi(r2)
    rm.add_roi(r3)

    zip_path = tmp_path / "rois.zip"
    assert rm.run_command("save", str(zip_path)) is True
    assert zip_path.exists()

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        assert len(names) == 3
        assert len(set(names)) == 3
        decoded = [roi_decoder.decode(zf.read(n), n) for n in names]
    assert [(r.x, r.y, r.width, r.height) for r in decoded] == [
        (2, 3, 4, 5), (6, 7, 3, 4), (1, 1, 2, 2),
    ]

    # Open zip back into a fresh RoiManager
    rm2 = rm_module.RoiManager()
    assert rm2.open(str(zip_path)) is True
    assert rm2.get_count() == 3

    # Save single selected ROI to .roi
    rm.select(2)
    roi_path = tmp_path / "single.roi"
    assert rm.save_one([2], str(roi_path)) is True
    assert roi_path.exists()
    decoded_single = roi_decoder.decode(roi_path.read_bytes(), "single.roi")
    assert (decoded_single.x, decoded_single.y,
            decoded_single.width, decoded_single.height) == (1, 1, 2, 2)


# ---------------------------------------------------------------------------
# Macro Functions.roi_manager(...)
# ---------------------------------------------------------------------------

def test_macro_roi_manager_add_measure_save_count_workflow(tmp_path):
    """Workflows 2.16, 2.17, 2.18, 7L.66: Add, Measure, Save, count/index/select/rename."""
    _install_results_window()
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[2:5, 2:5] = 80
    arr[8:12, 8:12] = 160
    imp = ImagePlus("macro_rm", arr[None, :, :])
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    zip_out = tmp_path / "macro_rois.zip"
    zip_arg = str(zip_out).replace("\\", "/")

    script = f"""
    setBatchMode(true);
    makeRectangle(2, 2, 3, 3);
    roiManager("Add");
    makeRectangle(8, 8, 4, 4);
    roiManager("Add");
    c = roiManager("count");
    s = roiManager("size");
    roiManager("select", 0);
    idx = roiManager("index");
    roiManager("rename", "first_roi");
    roiManager("deselect");
    roiManager("Measure");
    roiManager("Save", "{zip_arg}");
    print(c + "," + s + "," + idx);
    """
    interp = interpreter.Interpreter()
    interp.run(script)

    rm = rm_module.get_roi_manager()
    assert rm.get_count() == 2
    assert rm.get_name(0) == "first_roi"
    assert zip_out.exists()
    with zipfile.ZipFile(zip_out, "r") as zf:
        assert len(zf.namelist()) == 2
        assert "first_roi.roi" in zf.namelist()

    rt = analyzer.get_results_table()
    assert rt.size() == 2
    assert list(rt.get_column("Area")) == [9.0, 16.0]
    assert list(rt.get_column("Mean")) == [80.0, 160.0]


def test_macro_roi_manager_select_array_delete_reset_open_and_show(tmp_path):
    """Macro roiManager array selection, delete, reset, open, show all/none, add & draw."""
    arr = np.zeros((10, 10), dtype=np.uint8)
    imp = ImagePlus("ops", arr[None, :, :])
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    zip_out = tmp_path / "ops.zip"
    zip_arg = str(zip_out).replace("\\", "/")

    script = f"""
    setBatchMode(true);
    makeRectangle(1, 1, 2, 2);
    roiManager("Add");
    makeRectangle(3, 3, 2, 2);
    roiManager("Add");
    makeRectangle(5, 5, 2, 2);
    roiManager("Add");
    roiManager("Save", "{zip_arg}");
    idxs = newArray(0, 2);
    roiManager("select", idxs);
    roiManager("delete");
    left = roiManager("count");
    roiManager("reset");
    after_reset = roiManager("count");
    roiManager("Open", "{zip_arg}");
    after_open = roiManager("count");
    roiManager("show all");
    roiManager("show none");
    makeRectangle(0, 0, 2, 2);
    roiManager("Add & Draw");
    """
    interpreter.Interpreter().run(script)

    rm = rm_module.get_roi_manager()
    assert rm.get_count() == 4


def test_macro_roi_manager_unbuilt_color_and_unknown_cmd():
    """B25-1 wired `Colors.decode`: `roiManager("Add", "red", 2)` now decodes color and stroke width."""
    imp = ImagePlus("err", np.zeros((8, 8), dtype=np.uint8)[None, :, :])
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    imp.set_roi(Roi(1, 1, 2, 2))

    interpreter.Interpreter().run('setBatchMode(true); roiManager("Add", "red", 2);')
    rm = rm_module.get_roi_manager()
    assert rm.get_count() == 1
    added = rm.get_roi(0)
    assert added.stroke_color == (255, 0, 0)
    assert added.stroke_width == 2.0
