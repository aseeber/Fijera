"""Tests for Batch 21 (`B21-1`): Stack.* calibration/units, IJ.*, String.*, and setOption()."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    clipboard,
    functions as functions_module,
    image_converter,
    image_plus,
    image_processor,
    macro,
    macro_builtins_array_table as arr_tbl,
    options,
    plot_window,
    prefs,
)
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_panel import TextPanel
from pyfiji.ij1.window_manager import WindowManager


def _run_macro(code: str) -> list[str]:
    start = len(IJ.logs)
    res = Macro_Runner().run_macro(code, "")
    assert res != "[aborted]", f"macro aborted unexpectedly: {code!r}"
    return list(IJ.logs[start:])


def _run_macro_last(code: str) -> str:
    logs = _run_macro(code)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


def _make_stack(slices: int = 3, title: str = "stk.tif") -> image_plus.ImagePlus:
    if slices == 1:
        arr = np.zeros((4, 4), dtype=np.uint8)
    else:
        arr = np.zeros((slices, 4, 4), dtype=np.uint8)
    return image_plus.ImagePlus(title, arr, image_plus.GRAY8)


@pytest.fixture(autouse=True)
def _isolated_state():
    saved_wm = WindowManager.current_image
    saved_rt = analyzer.get_results_table()
    saved_tp = IJ.get_text_panel()
    saved_named = dict(arr_tbl._NAMED_TABLES)
    saved_clip = functions_module._STRING_CLIPBOARD
    saved_clip_local = functions_module._STRING_CLIPBOARD_LOCAL
    saved_sys_clip = clipboard.system_clipboard
    saved_redirect = IJ.redirecting_error_messages()
    saved_err = IJ.last_error_message
    saved_debug = options.debug_mode
    saved_scaling = image_converter.get_do_scaling()
    saved_cal_conv = prefs.get(prefs.CALIBRATE_CONVERSIONS)
    saved_opts = prefs.get(prefs.OPTIONS)
    saved_full = prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS)
    saved_interp = plot_window.interpolate
    saved_microns = getattr(prefs, "convert_to_microns", True)
    saved_bicubic = getattr(image_processor, "use_bicubic", False)
    saved_show_nums = saved_rt._show_row_numbers
    saved_base_num = saved_rt.base_row_number

    WindowManager.reset()
    arr_tbl._NAMED_TABLES.clear()
    fresh_rt = ResultsTable()
    analyzer.set_results_table(fresh_rt)
    analyzer.reset_counter()
    IJ.set_text_panel(None)
    clipboard.system_clipboard = None

    try:
        yield
    finally:
        WindowManager.reset()
        if saved_wm is not None:
            WindowManager.set_current_image(saved_wm)
        arr_tbl._NAMED_TABLES.clear()
        arr_tbl._NAMED_TABLES.update(saved_named)
        analyzer.set_results_table(saved_rt)
        saved_rt._show_row_numbers = saved_show_nums
        saved_rt.base_row_number = saved_base_num
        IJ.set_text_panel(saved_tp)
        functions_module._STRING_CLIPBOARD = saved_clip
        functions_module._STRING_CLIPBOARD_LOCAL = saved_clip_local
        clipboard.system_clipboard = saved_sys_clip
        IJ.redirect_error_messages(saved_redirect)
        IJ.last_error_message = saved_err
        options.debug_mode = saved_debug
        image_converter.set_do_scaling(saved_scaling)
        prefs.set(prefs.CALIBRATE_CONVERSIONS, saved_cal_conv)
        prefs.set(prefs.OPTIONS, saved_opts)
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, saved_full)
        plot_window.interpolate = saved_interp
        prefs.convert_to_microns = saved_microns
        image_processor.use_bicubic = saved_bicubic


# -- 1. Stack.* calibration & units ------------------------------------------------------


def test_stack_calibration_and_units_roundtrip_on_stack_and_single_slice():
    expected_10 = {
        "getFrameRate", "setFrameRate", "getFrameInterval", "setFrameInterval",
        "setTUnit", "setXUnit", "setYUnit", "setZUnit", "getUnits", "setUnits",
    }
    assert expected_10 <= set(Functions.STACK_MEMBERS)
    assert Functions.STACK_MEMBERS_ABSENT == ()
    assert {
        "stopOrthoViews", "startOrthoViews", "getOrthoViewsID",
        "getOrthoViewsIDs", "setOrthoViews", "getOrthoViews",
    } <= set(Functions.STACK_MEMBERS)

    for slices in (3, 1):
        imp = _make_stack(slices=slices, title=f"s{slices}.tif")
        WindowManager.set_current_image(imp)
        repainted = []
        imp.repaint_listener = lambda img: repainted.append(img.title)

        out = _run_macro_last(
            'Stack.setFrameRate(24.5);'
            'fr = Stack.getFrameRate();'
            'Stack.setFrameInterval(0.04);'
            'fi = Stack.getFrameInterval();'
            'Stack.setXUnit("um");'
            'Stack.setYUnit("mm");'
            'Stack.setZUnit("cm");'
            'Stack.setTUnit("ms");'
            'Stack.getUnits(ux, uy, uz, ut, uv);'
            'Stack.setYUnit("");'
            'Stack.getUnits(ux2, uy2, uz2, ut2, uv2);'
            'Stack.setUnits("nm", "inch", "pixel", "", "OD");'
            'Stack.getUnits(ux3, uy3, uz3, ut3, uv3);'
            'print("" + fr + "|" + fi + "|" + ux + "," + uy + "," + uz + "," + ut + "," + uv'
            '+ "|" + uy2 + "|" + ux3 + "," + uy3 + "," + uz3 + "," + ut3 + "," + uv3);'
        )
        assert out == "24.5|0.04|\u00b5m,mm,cm,ms,Gray Value|\u00b5m|nm,inch,pixel,sec,OD"
        assert imp.calibration.fps == 24.5
        assert imp.calibration.frame_interval == 0.04
        assert len(repainted) == 1

    # Ortho-view members remain NotTranscribed; unknown members raise MacroError.
    WindowManager.set_current_image(_make_stack(slices=3, title="s3_err.tif"))
    for member in Functions.STACK_MEMBERS_ABSENT:
        with pytest.raises(NotTranscribed, match=f"Stack\\.{member}"):
            Interpreter().run_with_argument(f"Stack.{member}();", None)
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("Stack.noSuchUnitCall();", None)
    assert caught.value.message == "Unrecognized Stack function"


# -- 2. IJ.renameResults & IJ.redirectErrorMessages --------------------------------------


def test_ij_rename_results_one_and_two_arg_and_redirect_error_messages():
    assert "renameResults" in Functions.IJ_MEMBERS
    assert "redirectErrorMessages" in Functions.IJ_MEMBERS
    assert Functions.IJ_MEMBERS_ABSENT == ()

    # 1-arg IJ.renameResults renames system Results (including pending setResult rows).
    out = _run_macro_last(
        'setResult("Area", 0, 42);'
        'IJ.renameResults("CustomRes");'
        'n0 = nResults;'
        'sz = Table.size("CustomRes");'
        'val = Table.get("Area", 0, "CustomRes");'
        'IJ.renameResults("CustomRes", "RenamedRes");'
        'sz2 = Table.size("RenamedRes");'
        'val2 = Table.get("Area", 0, "RenamedRes");'
        'print("" + n0 + "|" + sz + ":" + val + "|" + sz2 + ":" + val2);'
    )
    assert out == "0|1:42|1:42"
    assert arr_tbl._get_rt(Functions(Interpreter(), None), "CustomRes") is None

    # 2-arg rename of missing table errors via IJ.error("Rename", ...).
    try:
        Macro_Runner().run_macro('IJ.renameResults("MissingTbl", "NewTbl");', "")
        assert '"MissingTbl" not found' in (IJ.last_error_message or "")
    finally:
        macro.reset_abort()

    # IJ.redirectErrorMessages clears last_error_message and sets redirect flag.
    IJ.last_error_message = "stale error"
    IJ.redirect_error_messages(False)
    _run_macro("IJ.redirectErrorMessages();")
    assert IJ.redirecting_error_messages() is True
    assert IJ.last_error_message is None


# -- 3. String.copy, String.copyResults, String.paste ------------------------------------


def test_string_copy_paste_and_copy_results_headless_without_qt():
    # Batch 23 (`B23-2`): `String.show` and `String.setFontSize` landed, emptying `STRING_MEMBERS_ABSENT`.
    assert {"copy", "copyResults", "paste", "show", "setFontSize"} <= set(Functions.STRING_MEMBERS)
    assert Functions.STRING_MEMBERS_ABSENT == ()

    out = _run_macro_last(
        'String.copy("alpha\\tbeta\\n1\\t2");'
        'p = String.paste();'
        'print(p);'
    )
    assert out == "alpha\tbeta\n1\t2"

    # Empty / un-updated results raise "No results".
    with pytest.raises(MacroError) as caught_empty:
        Interpreter().run_with_argument("String.copyResults();", None)
    assert caught_empty.value.message == "No results"
    with pytest.raises(MacroError) as caught_pending:
        Interpreter().run_with_argument('setResult("X", 0, 1); String.copyResults();', None)
    assert caught_pending.value.message == "No results"

    # Populated Results table with updateResults() copies rows without headers by default,
    # and includes headers when setOption("CopyHeaders", true) is active.
    out_no_hdr = _run_macro_last(
        'run("Clear Results");'
        'setOption("CopyHeaders", false);'
        'setResult("A", 0, 10); setResult("B", 0, 20);'
        'setResult("A", 1, 30); setResult("B", 1, 40);'
        'updateResults();'
        'String.copyResults();'
        'print(String.paste());'
    )
    assert out_no_hdr == "1\t10\t20\n2\t30\t40\n"

    out_with_hdr = _run_macro_last(
        'setOption("CopyHeaders", true);'
        'String.copyResults();'
        'print(String.paste());'
    )
    assert out_with_hdr == " \tA\tB\n1\t10\t20\n2\t30\t40\n"

    # When IJ.get_text_panel() is installed with a selection, String.copyResults copies selection.
    tp = TextPanel("Results")
    tp.set_column_headings(" \tX\tY")
    tp.append("1\t11\t22")
    tp.append("2\t33\t44")
    tp.sel_start = 1
    tp.sel_end = 1
    IJ.set_text_panel(tp)
    assert _run_macro_last('String.copyResults(); print(String.paste());') == "2\t33\t44"

    # If system_clipboard is installed with text contents, String.paste reads it.
    class _TextClipboard:
        def contents(self):
            return ("text", "from_system")

    functions_module._STRING_CLIPBOARD_LOCAL = False
    clipboard.system_clipboard = _TextClipboard()
    assert _run_macro_last("print(String.paste());") == "from_system"


# -- 4. High-traffic setOption(...) arms -------------------------------------------------


def test_ten_new_set_option_arms_and_prefix_ordering():
    imp = _make_stack(slices=1, title="opt.tif")
    WindowManager.set_current_image(imp)

    # First ensure boolean validation and still-absent option refusal hold.
    # Batch 23 (`B23-2`): `setOption("show all", ...)` and `setOption("show", ...)` now run.
    with pytest.raises(MacroError):
        Interpreter().run_with_argument('setOption("waitForCompletion", 2);', None)
    with pytest.raises(NotTranscribed, match="disablePopupMenu"):
        Interpreter().run_with_argument('setOption("disablePopupMenu", true);', None)

    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    _run_macro(
        'setOption("scaleConversions", false);'
        'setOption("InvertY", true);'
        'setOption("ShowRowIndexes", true);'
        'setOption("CopyHeaders", true);'
        'setOption("ConvertToMicrons", false);'
        'setOption("DebugMode", true);'
        'setOption("InterpolateLines", false);'
        'setOption("Bicubic", true);'
        'setOption("FullRange16bit", true);'
    )
    assert image_converter.get_do_scaling() is False
    assert prefs.get(prefs.CALIBRATE_CONVERSIONS) is False
    assert imp.calibration.get_invert_y() is True
    rt = analyzer.get_results_table()
    assert rt._show_row_numbers is True and rt.base_row_number == 0
    assert bool(prefs.get(prefs.OPTIONS) & options.COPY_HEADERS_MASK) is True
    assert prefs.convert_to_microns is False
    assert options.debug_mode is True
    assert plot_window.interpolate is False
    assert image_processor.use_bicubic is True
    assert prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS) is True

    # Toggle back via false and verify default-true 1-arg form on FullRange16bit.
    _run_macro(
        'setOption("scaleConversions", true);'
        'setOption("InvertY", false);'
        'setOption("ShowRowIndexes", false);'
        'setOption("CopyHeaders", false);'
        'setOption("ConvertToMicrons", true);'
        'setOption("DebugMode", false);'
        'setOption("InterpolateLines", true);'
        'setOption("Bicubic", false);'
        'setOption("FullRange16bit", false);'
    )
    assert image_converter.get_do_scaling() is True
    assert imp.calibration.get_invert_y() is False
    assert rt._show_row_numbers is False and rt.base_row_number == 1
    assert bool(prefs.get(prefs.OPTIONS) & options.COPY_HEADERS_MASK) is False
    assert prefs.convert_to_microns is True
    assert options.debug_mode is False
    assert plot_window.interpolate is True
    assert image_processor.use_bicubic is False
    assert prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS) is False

    # waitForCompletion updates Functions.waitForCompletion on the running interpreter.
    interp = Interpreter()
    interp.run_with_argument('setOption("waitForCompletion", false);', None)
    assert interp.func.waitForCompletion is False
    interp.run_with_argument('setOption("waitForCompletion");', None)
    assert interp.func.waitForCompletion is True
