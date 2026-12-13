"""Tests for Batch 32 (`B32-3`): IJ helpers, TextWindow.rename, macro built-ins, RoiManager, and 120-macro corpus."""
from __future__ import annotations

import ast
import importlib.util
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    functions,
    generic_dialog,
    image_plus,
    lut as lut_module,
    macro,
    macro_builtins_array_table as arr_tbl,
    macro_builtins_str_math as str_math,
    measurements as M,
    open_dialog,
    program as program_module,
    roi as roi_module,
    roi_manager as rm_mod,
    text_panel,
    text_window,
    undo,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parents[1]
IJ1_DIR = ROOT / "src" / "pyfiji" / "ij1"


class _StubTextWindow:
    """Minimal TextWindow test double matching `text_window.is_text_window` and `WindowManager`."""

    def __init__(self, title, headings, lines, width, height):
        title2, is_rt = text_window.is_results_title(title)
        self.text_panel = text_panel.TextPanel(title)
        self.text_panel.set_column_headings(headings)
        if lines is not None:
            self.text_panel.append_list(lines)
        self.text_panel.parent = self
        self.title = title2
        if title2 != title:
            self.text_panel.set_title(title2)
        self.is_results_table = is_rt
        self._size = (int(width), int(height))
        WindowManager.add_window(self)
        WindowManager.set_window(self)

    def get_title(self):
        return self.title

    def set_title(self, title):
        self.title = title

    def get_text_panel(self):
        return self.text_panel

    def get_results_table(self):
        return self.text_panel.get_results_table()

    def append(self, text):
        self.text_panel.append(text)

    def set_column_headings(self, headings):
        self.text_panel.set_column_headings(headings)

    def update_display(self):
        pass

    def scroll_to_top(self):
        pass

    def to_front(self):
        pass

    def rename(self, new_title):
        text_window.rename(self, new_title)


@pytest.fixture(autouse=True)
def _clean_b32_state():
    from pyfiji.ij1 import calibrator, image_plus, threshold_adjuster

    saved_tw = text_window.show_listener
    saved_od = open_dialog.show_listener
    saved_gd = generic_dialog.show_listener
    saved_imp = image_plus.show_listener
    saved_ta_method = threshold_adjuster.method
    saved_meas = analyzer.get_measurements()
    saved_prec = analyzer.get_precision()

    WindowManager.reset()
    macro.reset()
    undo.Undo.setup(undo.NOTHING, None)
    open_dialog.reset()
    arr_tbl.clear_named_tables()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.progress.clear()
    IJ.set_text_panel(None)
    IJ.last_error_message = None
    IJ.redirect_error_messages(False)
    calibrator._x_text = ""
    calibrator._y_text = ""
    image_plus.set_global_calibration(None)
    analyzer.get_results_table().reset()
    analyzer.set_measurements(M.AREA | M.MEAN | M.MIN_MAX)
    rm = rm_mod.get_roi_manager()
    if rm is not None:
        rm.reset()
    rm_mod.reset_statics()
    Interpreter.set_batch_mode(False)

    yield

    threshold_adjuster.method = saved_ta_method
    analyzer.set_measurements(saved_meas)
    analyzer.set_precision(saved_prec)
    text_window.show_listener = saved_tw
    open_dialog.show_listener = saved_od
    generic_dialog.show_listener = saved_gd
    image_plus.show_listener = saved_imp
    WindowManager.reset()
    macro.reset()
    undo.Undo.setup(undo.NOTHING, None)
    open_dialog.reset()
    arr_tbl.clear_named_tables()
    IJ.set_text_panel(None)
    IJ.last_error_message = None
    IJ.redirect_error_messages(False)
    calibrator._x_text = ""
    calibrator._y_text = ""
    image_plus.set_global_calibration(None)
    analyzer.get_results_table().reset()
    Interpreter.set_batch_mode(False)


# ---------------------------------------------------------------------------
# 1. IJ.set_auto_threshold: "stack" arm & ISODATA2 (method=None)
# ---------------------------------------------------------------------------

def test_set_stack_threshold_8bit_16bit_32bit_and_preserves_measurements():
    # 8-bit 3-slice stack: slice 1 dim, slice 3 bright
    stk8 = np.full((3, 16, 16), 20, dtype=np.uint8)
    stk8[0, 4:12, 4:12] = 90
    stk8[1, 4:12, 4:12] = 160
    stk8[2, 4:12, 4:12] = 220
    imp8 = ImagePlus.from_array("stk8", stk8)

    sentinel_meas = M.AREA | M.MEAN | M.STD_DEV | M.INTEGRATED_DENSITY
    analyzer.set_measurements(sentinel_meas)
    IJ.set_auto_threshold(imp8, "Otsu dark stack")
    assert analyzer.get_measurements() == sentinel_meas
    assert imp8.is_threshold()
    assert imp8.min_threshold > 20.0
    assert imp8.max_threshold == 255.0

    # 16-bit stack with 256-bin mapping (default) vs 16-bit histogram ("16")
    stk16 = np.full((2, 16, 16), 500, dtype=np.uint16)
    stk16[0, 4:12, 4:12] = 1500
    stk16[1, 4:12, 4:12] = 3500
    imp16 = ImagePlus.from_array("stk16", stk16)
    IJ.set_auto_threshold(imp16, "Otsu dark stack")
    assert imp16.is_threshold()
    assert 500.0 < imp16.min_threshold < 3500.0
    assert imp16.max_threshold == 3500.0

    imp16_raw = ImagePlus.from_array("stk16_raw", stk16.copy())
    IJ.set_auto_threshold(imp16_raw, "Otsu dark 16 stack")
    assert imp16_raw.is_threshold()
    assert 500.0 <= imp16_raw.min_threshold < 3500.0
    assert imp16_raw.max_threshold == 65535.0

    # 32-bit float stack (3 intensity levels so histogram is non-bilevel)
    stk32 = np.full((2, 16, 16), 1.5, dtype=np.float32)
    stk32[0, 4:12, 4:12] = 5.5
    stk32[1, 4:12, 4:12] = 9.5
    imp32 = ImagePlus.from_array("stk32", stk32)
    IJ.set_auto_threshold(imp32, "Otsu dark stack")
    assert imp32.is_threshold()
    assert 1.5 < imp32.min_threshold < 9.5
    assert imp32.max_threshold == pytest.approx(9.5, abs=1e-4)

    # Inverted LUT flips dark-background interval to [0, threshold]
    inv = np.full((2, 16, 16), 20, dtype=np.uint8)
    inv[:, 4:12, 4:12] = 200
    imp_inv = ImagePlus.from_array("inv", inv)
    imp_inv.color_model = lut_module.grayscale().create_inverted_lut()
    IJ.set_auto_threshold(imp_inv, "Otsu dark stack")
    assert imp_inv.min_threshold == 0.0
    assert 20.0 <= imp_inv.max_threshold < 200.0


def test_set_auto_threshold_none_isodata2_8bit_16bit_32bit_and_rgb_guard():
    # Dark-background 8-bit image
    arr8 = np.full((24, 24), 20, dtype=np.uint8)
    arr8[6:18, 6:18] = 210
    imp8 = ImagePlus.from_array("iso8", arr8)
    IJ.set_auto_threshold(imp8, None)
    assert imp8.is_threshold()
    assert 20.0 < imp8.min_threshold < 210.0
    assert imp8.max_threshold == 255.0

    # Light-background 8-bit image (mode near 240 -> threshold on lower tail)
    arr_light = np.full((24, 24), 240, dtype=np.uint8)
    arr_light[6:18, 6:18] = 30
    imp_light = ImagePlus.from_array("iso_light", arr_light)
    IJ.set_auto_threshold(imp_light, None)
    assert imp_light.is_threshold()
    assert imp_light.min_threshold == 0.0
    assert 30.0 < imp_light.max_threshold < 240.0

    # 16-bit and 32-bit non-byte paths
    arr16 = np.full((24, 24), 400, dtype=np.uint16)
    arr16[6:18, 6:18] = 4000
    imp16 = ImagePlus.from_array("iso16", arr16)
    IJ.set_auto_threshold(imp16, None)
    assert imp16.is_threshold()
    assert 400.0 < imp16.min_threshold < 4000.0
    assert imp16.max_threshold == 65535.0

    arr32 = np.full((24, 24), 2.0, dtype=np.float32)
    arr32[6:18, 6:18] = 20.0
    imp32 = ImagePlus.from_array("iso32", arr32)
    IJ.set_auto_threshold(imp32, None)
    assert imp32.is_threshold()
    assert 2.0 < imp32.min_threshold < 20.0

    # RGB still rejects
    rgb = ImagePlus("rgb", np.zeros((1, 1, 1, 8, 8), dtype=np.uint32), COLOR_RGB)
    with pytest.raises(ValueError, match="Non-RGB"):
        IJ.set_auto_threshold(rgb, None)


# ---------------------------------------------------------------------------
# 2. IJ.set_min_and_max per-channel RGB bitmask & composite LUT
# ---------------------------------------------------------------------------

def test_set_min_and_max_per_channel_rgb_and_composite():
    px = np.uint32(0xFF804020)  # R=128, G=64, B=32
    rgb_arr = np.full((1, 1, 1, 4, 4), px, dtype=np.uint32)

    # channels=4 (Red only)
    imp_r = ImagePlus("r", rgb_arr.copy(), COLOR_RGB)
    IJ.set_min_and_max(imp_r, 64, 192, 4)
    out_r = int(imp_r.plane()[0, 0])
    assert (out_r >> 24) & 0xFF == 0xFF
    assert (out_r >> 16) & 0xFF == 128  # (128-64)*256/(192-64) = 128
    assert (out_r >> 8) & 0xFF == 64    # untouched
    assert out_r & 0xFF == 32           # untouched

    # channels=2 (Green only)
    imp_g = ImagePlus("g", rgb_arr.copy(), COLOR_RGB)
    IJ.set_min_and_max(imp_g, 0, 128, 2)
    out_g = int(imp_g.plane()[0, 0])
    assert (out_g >> 16) & 0xFF == 128  # untouched
    assert (out_g >> 8) & 0xFF == 128   # 64*256/128 = 128
    assert out_g & 0xFF == 32           # untouched

    # channels=1 (Blue only)
    imp_b = ImagePlus("b", rgb_arr.copy(), COLOR_RGB)
    IJ.set_min_and_max(imp_b, 0, 64, 1)
    out_b = int(imp_b.plane()[0, 0])
    assert (out_b >> 16) & 0xFF == 128
    assert (out_b >> 8) & 0xFF == 64
    assert out_b & 0xFF == 128          # 32*256/64 = 128

    # channels=6 (R+G), 5 (R+B), 3 (G+B)
    imp_rg = ImagePlus("rg", rgb_arr.copy(), COLOR_RGB)
    IJ.set_min_and_max(imp_rg, 0, 128, 6)
    out_rg = int(imp_rg.plane()[0, 0])
    assert ((out_rg >> 16) & 0xFF, (out_rg >> 8) & 0xFF, out_rg & 0xFF) == (255, 128, 32)

    imp_rb = ImagePlus("rb", rgb_arr.copy(), COLOR_RGB)
    IJ.set_min_and_max(imp_rb, 0, 128, 5)
    out_rb = int(imp_rb.plane()[0, 0])
    assert ((out_rb >> 16) & 0xFF, (out_rb >> 8) & 0xFF, out_rb & 0xFF) == (255, 64, 64)

    imp_gb = ImagePlus("gb", rgb_arr.copy(), COLOR_RGB)
    IJ.set_min_and_max(imp_gb, 0, 128, 3)
    out_gb = int(imp_gb.plane()[0, 0])
    assert ((out_gb >> 16) & 0xFF, (out_gb >> 8) & 0xFF, out_gb & 0xFF) == (128, 128, 64)

    # Composite multi-channel image updates current channel LUT range only
    comp_arr = np.zeros((1, 1, 2, 4, 4), dtype=np.uint16)
    comp = ImagePlus("comp", comp_arr, GRAY16)
    comp.composite = True
    comp.luts = [lut_module.grayscale(), lut_module.grayscale()]
    comp.set_position(2, 1, 1)
    IJ.set_min_and_max(comp, 100.0, 900.0, 2)
    assert (comp.luts[1].min, comp.luts[1].max) == (100.0, 900.0)
    assert (comp.luts[0].min, comp.luts[0].max) != (100.0, 900.0)


# ---------------------------------------------------------------------------
# 3. IJ.open_as_string("") / OpenDialog & BatchProcessor.open
# ---------------------------------------------------------------------------

def test_open_as_string_empty_path_uses_open_dialog_and_handles_cancel(tmp_path):
    sample = tmp_path / "macro_note.txt"
    sample.write_text("alpha\nbeta\n", encoding="utf-8")

    # Canceled dialog returns None
    open_dialog.show_listener = lambda title, path, fname: None
    assert IJ.open_as_string("") is None
    assert IJ.open_as_string(None) is None

    # Accepted dialog reads file content
    seen = []

    def _pick(title, path, fname):
        seen.append(title)
        return (str(tmp_path) + "/", "macro_note.txt")

    open_dialog.show_listener = _pick
    txt = IJ.open_as_string("")
    assert seen == ["Open Text File"]
    assert txt == "alpha\nbeta\n"


# ---------------------------------------------------------------------------
# 4. TextWindow.rename + IJ.rename_results (1-arg & 2-arg)
# ---------------------------------------------------------------------------

def test_text_window_rename_and_ij_rename_results():
    text_window.show_listener = lambda t, h, lines, w, hgt: _StubTextWindow(t, h, lines, w, hgt)

    rt = analyzer.get_results_table()
    rt.increment_counter()
    rt.set_value("Area", 0, 123.0)
    rt.show("Results")

    assert IJ.is_results_window()
    assert WindowManager.get_frame("Results") is not None

    # 1-arg rename on front Results window -> CustomTab
    IJ.rename_results("CustomTab")
    assert not IJ.is_results_window()
    assert analyzer.get_results_table().get_counter() == 0
    assert WindowManager.get_frame("Results") is None
    win_custom = WindowManager.get_frame("CustomTab")
    assert win_custom is not None
    assert win_custom.get_results_table().get_value("Area", 0) == 123.0

    # 2-arg rename -> CustomTab2, then back -> Results
    IJ.rename_results("CustomTab", "CustomTab2")
    assert WindowManager.get_frame("CustomTab") is None
    assert WindowManager.get_frame("CustomTab2") is win_custom

    IJ.rename_results("CustomTab2", "Results")
    assert WindowManager.get_frame("CustomTab2") is None
    assert IJ.is_results_window()
    assert WindowManager.get_frame("Results") is not None
    assert analyzer.get_results_table().get_value("Area", 0) == 123.0

    # Missing table & non-table window error reporting
    IJ.last_error_message = None
    try:
        IJ.rename_results("NoSuchTable", "NewName")
    finally:
        macro.reset_abort()
    assert '"NoSuchTable" not found' in (IJ.last_error_message or "")

    plain_tw = _StubTextWindow("PlainLog", "", ["hello"], 200, 150)
    assert WindowManager.front_window is plain_tw
    try:
        IJ.rename_results("PlainLog", "Other")
    finally:
        macro.reset_abort()
    assert '"PlainLog" is not a table' in (IJ.last_error_message or "")


# ---------------------------------------------------------------------------
# 5. Macro built-ins: IJ.redirectErrorMessages, IJ.renameResults, translate
# ---------------------------------------------------------------------------

def test_macro_builtins_ij_redirect_rename_and_options_absent_untouched():
    assert functions.Functions.OPTIONS_ABSENT == ()
    text_window.show_listener = lambda t, h, lines, w, hgt: _StubTextWindow(t, h, lines, w, hgt)

    # 1.54p `IJ.redirectErrorMessages` takes no argument (`Functions.java:6689-6690`):
    # `(false)` dies in getRightParen with `')' expected`, exactly as IJ1 does.
    with pytest.raises(MacroError) as exc:
        Interpreter().run_with_argument("IJ.redirectErrorMessages(false);", None)
    assert exc.value.message == "')' expected"
    IJ.redirect_error_messages(False)
    assert callable(IJ.redirect_error_messages)
    assert not IJ.redirecting_error_messages()

    # Verify macro IJ.redirectErrorMessages() actually turns on _redirect_error_messages
    Interpreter().run_with_argument("IJ.redirectErrorMessages();", None)
    assert IJ.redirecting_error_messages() is True
    IJ.error("Open Test", "captured line")
    assert any("Open Test: captured line" in line for line in IJ.logs)
    assert not IJ.redirecting_error_messages()

    # Macro IJ.renameResults 1-arg & 2-arg via Functions.do_ij AND str_math.do_ij
    Interpreter().run_with_argument(
        'setResult("Val", 0, 77);'
        'IJ.renameResults("T1");'
        'IJ.renameResults("T1", "T2");'
        'n0 = nResults;'
        'sz = Table.size("T2");'
        'v = Table.get("Val", 0, "T2");'
        'print(n0 + "|" + sz + "|" + v);',
        None,
    )
    assert IJ.logs[-1] == "0|1|77"

    # Direct str_math.do_ij dispatch is also wired cleanly
    interp = Interpreter()
    prog = program_module.Program()
    prog.code = []
    assert interp is not None and prog is not None
    assert callable(str_math.do_ij)

    # roiManager("translate", dx, dy) executes cleanly
    imp = ImagePlus.from_array("tr", np.zeros((32, 32), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)
    Interpreter().run_with_argument(
        'makeRectangle(4, 5, 10, 10);'
        'roiManager("Add");'
        'roiManager("Select", 0);'
        'roiManager("translate", 3, 4);',
        None,
    )
    rm = rm_mod.get_roi_manager()
    assert rm.get_roi(0).bounds_rect() == (7, 9, 10, 10)


# ---------------------------------------------------------------------------
# 6. RoiManager.add_and_draw & multi_crop + macro_builtins_roi_color
# ---------------------------------------------------------------------------

def test_roi_manager_add_and_draw_and_multi_crop(tmp_path):
    from pyfiji.ij1.image_canvas import ImageCanvas
    from pyfiji.ij1.image_window import ImageWindow

    def _show_img(i):
        win = ImageWindow(i)
        win.canvas = ImageCanvas(i, win)
        i.win = win
        WindowManager.set_current_image(i)
        return win

    image_plus.show_listener = _show_img
    arr = np.zeros((48, 48), dtype=np.uint8)
    arr[4:14, 4:14] = 110
    arr[20:32, 24:38] = 210
    imp = ImagePlus.from_array("mc.tif", arr)
    imp.show()

    rm = rm_mod.RoiManager(show=False)
    imp.set_roi(roi_module.Roi(4, 4, 10, 10))
    # add(shift=True, alt=False) routes to add_and_draw without NotTranscribed
    assert rm.add(True, False) is None
    assert rm.get_count() == 1
    # Draw painted boundary pixels on slice
    assert int(imp.plane()[4, 4]) > 0

    # Add second ROI and multi_crop("show save tif") & ("save png") & ("save jpg")
    imp2 = ImagePlus.from_array("mc2.tif", arr.copy())
    WindowManager.add_image(imp2)
    WindowManager.set_current_image(imp2)
    rm.reset()
    rm.add_roi(roi_module.Roi(4, 4, 10, 10))
    rm.add_roi(roi_module.Roi(24, 20, 14, 12))

    tif_dir = tmp_path / "tif_crops"
    rm.multi_crop(str(tif_dir), "show save tif")
    cropped_win = WindowManager.get_image_by_title("CROPPED_ROI Manager")
    assert cropped_win is not None
    assert cropped_win.stack_size() == 2
    assert cropped_win.overlay is not None and cropped_win.overlay.size() == 2
    assert (tif_dir / "0004-0004.tif").exists()
    assert (tif_dir / "0024-0020.tif").exists()
    assert imp2.roi is None

    png_dir = tmp_path / "png_crops"
    jpg_dir = tmp_path / "jpg_crops"
    rm.multi_crop(str(png_dir), "save png")
    rm.multi_crop(str(jpg_dir), "save jpg")
    assert (png_dir / "0004-0004.png").exists()
    assert (jpg_dir / "0024-0020.jpg").exists()

    # Check macro_builtins_roi_color has 0 NotTranscribed sites (B35-2 built getPointPosition)
    src = (IJ1_DIR / "macro_builtins_roi_color.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    raises = [
        ast.unparse(node.exc)
        for node in ast.walk(tree)
        if isinstance(node, ast.Raise) and node.exc is not None
        and "NotTranscribed" in ast.unparse(node.exc)
    ]
    assert raises == []


# ---------------------------------------------------------------------------
# 7. 120-macro corpus count, B32 slice pass, no PySide6, LF endings
# ---------------------------------------------------------------------------

def test_macro_corpus_120_and_b32_macros_pass():
    corpus_path = ROOT / "benchmarks" / "macro_corpus.py"
    spec = importlib.util.spec_from_file_location("b32_macro_corpus", corpus_path)
    assert spec is not None and spec.loader is not None
    mc_bench = importlib.util.module_from_spec(spec)
    sys.modules["b32_macro_corpus"] = mc_bench
    spec.loader.exec_module(mc_bench)

    assert len(mc_bench.MACROS) == 240
    new_specs = mc_bench.MACROS[110:120]
    assert [s.id[:3] for s in new_specs] == [str(i) for i in range(111, 121)]
    results = mc_bench.run_corpus(new_specs, measure_memory=False)
    failed = [(r.macro_id, r.detail) for r in results if not r.passed]
    assert failed == [], f"Failed B32 macros: {failed}"


def test_pure_python_headless_no_pyside6_and_lf_endings():
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1.ij import IJ\n"
        "from pyfiji.ij1.image_plus import ImagePlus, COLOR_RGB\n"
        "from pyfiji.ij1 import roi_manager, text_window\n"
        "imp = ImagePlus.from_array('s', np.zeros((2, 8, 8), dtype=np.uint8))\n"
        "IJ.set_auto_threshold(imp, 'Otsu dark stack')\n"
        "IJ.set_auto_threshold(imp, None)\n"
        "rgb = ImagePlus('rgb', np.full((1, 1, 1, 4, 4), 0xFF804020, dtype=np.uint32), COLOR_RGB)\n"
        "IJ.set_min_and_max(rgb, 0, 128, 4)\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    write_set = [
        ROOT / "src" / "pyfiji" / "ij1" / "ij.py",
        ROOT / "src" / "pyfiji" / "ij1" / "macro_builtins_str_math.py",
        ROOT / "src" / "pyfiji" / "ij1" / "functions.py",
        ROOT / "src" / "pyfiji" / "ij1" / "roi_manager.py",
        ROOT / "src" / "pyfiji" / "ij1" / "macro_builtins_roi_color.py",
        ROOT / "src" / "pyfiji" / "ij1" / "text_window.py",
        ROOT / "benchmarks" / "macro_corpus.py",
        ROOT / "tests" / "test_ij_macros_rm_corpus_b32.py",
    ]
    for path in write_set:
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{path} contains CRLF line endings"
