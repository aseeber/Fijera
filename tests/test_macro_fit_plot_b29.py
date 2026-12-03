"""Tests for Batch 29 (`B29-2`): `Fit.*` and `Plot.*` macro namespaces."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    curve_fitter,
    functions,
    image_plus,
    macro,
    macro_builtins_fit_plot as fit_plot,
    macro_constants as mc,
    plot as plot_mod,
    plot_window,
    program as program_module,
    text_panel,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_b29_state():
    saved_show_listener = image_plus.show_listener
    saved_tp = IJ.get_text_panel()
    saved_rt = analyzer.get_results_table()

    image_plus.show_listener = None
    IJ.set_text_panel(None)
    IJ.logs.clear()
    IJ.statuses.clear()
    analyzer.set_results_table(None)
    WindowManager.reset()
    macro.reset()
    fit_plot.reset_statics()

    yield

    image_plus.show_listener = saved_show_listener
    IJ.set_text_panel(saved_tp)
    IJ.logs.clear()
    IJ.statuses.clear()
    analyzer.set_results_table(saved_rt)
    WindowManager.reset()
    macro.reset()
    fit_plot.reset_statics()


def _run(code: str) -> Interpreter:
    interp = Interpreter()
    interp.run_with_argument(code, None)
    return interp


def _assert_macro_error(code: str, expected_substr: str) -> None:
    with pytest.raises(MacroError) as exc:
        _run(code)
    assert expected_substr in exc.value.message


def _array_values(interp: Interpreter, name: str) -> list[float]:
    for i in range(interp.topOfStack, -1, -1):
        v = interp.stack[i]
        if interp.pgm.table[v.symTabIndex].str == name:
            return [el.get_value() for el in v.get_array()]
    raise KeyError(name)


# ---------------------------------------------------------------------------
# 1. BUILT_IDS 2-way consistency (202 -> 204) & unbuilt exemplars
# ---------------------------------------------------------------------------

def test_built_ids_two_way_and_count_204():
    assert {1055, 1058} <= functions.BUILT_IDS
    assert len(functions.BUILT_IDS) >= 204
    for unbuilt_id in (mc.CALL, 2025, 2026):
        assert unbuilt_id not in functions.BUILT_IDS

    dispatchers = [
        (mc.PREDEFINED_FUNCTIONS, "do_function"),
        (mc.NUMERIC_FUNCTIONS, "get_function_value"),
        (mc.STRING_FUNCTIONS, "get_string_function"),
        (mc.ARRAY_FUNCTIONS, "get_array_function"),
        (mc.VARIABLE_FUNCTIONS, "get_variable_function"),
    ]
    seen = set()
    for table, method in dispatchers:
        for spelling, identifier in table:
            func = functions.Functions(Interpreter(), program_module.Program())
            try:
                getattr(func, method)(identifier)
                refused = False
            except NotTranscribed as exc:
                refused = f"`{spelling}()`" in str(exc)
            except Exception:
                refused = False
            assert refused == (identifier not in functions.BUILT_IDS), (spelling, identifier)
            if not refused:
                seen.add(identifier)
    assert seen == set(functions.BUILT_IDS)


# ---------------------------------------------------------------------------
# 2. Fit.* namespace
# ---------------------------------------------------------------------------

def test_fit_n_equations_and_get_equation():
    interp = _run(
        "n1 = Fit.nEquations();"
        "n2 = Fit.nEquations;"
        "Fit.getEquation(0, name0, form0, code0);"
        "Fit.getEquation(1, name1, form1);"
    )
    assert interp.get_variable2("n1") == len(curve_fitter.FIT_LIST) == 25.0
    assert interp.get_variable2("n2") == 25.0
    assert interp.get_string_variable("name0") == "Straight Line"
    assert interp.get_string_variable("form0") == "y = a+bx"
    assert interp.get_string_variable("code0") == "y = a+x*b"
    assert interp.get_string_variable("name1") == "2nd Degree Polynomial"
    assert interp.get_string_variable("form1") == "y = a+bx+cx^2"

    _assert_macro_error("Fit.getEquation(25, name, form);", "outside of the 0-24 range")


def test_fit_straight_line_log_results_f_p_r_squared_and_plot():
    interp = _run(
        "x = newArray(0, 1, 2, 3, 4);"
        "y = newArray(1, 3, 5, 7, 9);"
        "Fit.logResults;"
        "Fit.showDialog;"
        'Fit.doFit("Straight Line", x, y);'
        "np = Fit.nParams();"
        "p0 = Fit.p(0);"
        "p1 = Fit.p(1);"
        "y10 = Fit.f(10);"
        "r2 = Fit.rSquared();"
        "Fit.plot();"
        "Fit.doFit(0, x, y);"
    )
    assert interp.get_variable2("np") == 2.0
    assert interp.get_variable2("p0") == pytest.approx(1.0)
    assert interp.get_variable2("p1") == pytest.approx(2.0)
    assert interp.get_variable2("y10") == pytest.approx(21.0)
    assert interp.get_variable2("r2") == pytest.approx(1.0)
    # Only the first fit had Fit.logResults armed.
    assert len(IJ.logs) == 1
    assert "Formula: y = a+bx" in IJ.logs[0]
    assert "R^2:" in IJ.logs[0]
    # Fit.plot() produced a Plot image headlessly without opening a window.
    cur = WindowManager.temp_current_image or WindowManager.current_image
    assert cur is not None
    assert cur.title == "y = a+bx"


def test_fit_weighted_fit_errors_and_refusals():
    interp = _run(
        "x = newArray(0, 1, 2);"
        "y = newArray(0, 2, 10);"
        "w = newArray(1000, 1000, 0.0001);"
        'Fit.doWeightedFit("Straight Line", x, y, w);'
        "wp0 = Fit.p(0);"
        "wp1 = Fit.p(1);"
    )
    assert interp.get_variable2("wp0") == pytest.approx(0.0, abs=1e-3)
    assert interp.get_variable2("wp1") == pytest.approx(2.0, abs=1e-3)

    _assert_macro_error("v = Fit.p(0);", "No fit")
    _assert_macro_error(
        "x = newArray(0, 1); y = newArray(0, 1); Fit.doFit(0, x, y); v = Fit.p(2);",
        "outside of the 0-1 range",
    )
    _assert_macro_error(
        'x = newArray(0, 1); y = newArray(0, 1); Fit.doFit("no_such_fit", x, y);',
        "Unrecognized fit",
    )
    _assert_macro_error(
        "x = newArray(0, 1); y = newArray(0); Fit.doFit(0, x, y);",
        "Arrays not same length",
    )
    _assert_macro_error(
        "x = newArray(0); y = newArray(0); Fit.doFit(0, x, y);",
        "Zero length array",
    )

    poly = _run(
        "x = newArray(0, 1, 2, 3);"
        "y = newArray(0, 1, 4, 9);"
        'Fit.doFit("2nd Degree Polynomial", x, y);'
        "p0 = Fit.p(0); p1 = Fit.p(1); p2 = Fit.p(2); r2 = Fit.rSquared;"
    )
    assert poly.get_variable2("p0") == pytest.approx(0.0, abs=1e-4)
    assert poly.get_variable2("p1") == pytest.approx(0.0, abs=1e-4)
    assert poly.get_variable2("p2") == pytest.approx(1.0, abs=1e-4)
    assert poly.get_variable2("r2") == pytest.approx(1.0, abs=1e-8)
    custom = _run(
        "x = newArray(0, 1, 2);"
        "y = newArray(0, 1, 4);"
        'Fit.doFit("y = a + b*x*x", x, y);'
        "ca = Fit.p(0); cb = Fit.p(1); cr2 = Fit.rSquared;"
    )
    assert custom.get_variable2("ca") == pytest.approx(0.0, abs=1e-4)
    assert custom.get_variable2("cb") == pytest.approx(1.0, abs=1e-4)
    assert custom.get_variable2("cr2") == pytest.approx(1.0, abs=1e-8)


# ---------------------------------------------------------------------------
# 3. Plot.* namespace
# ---------------------------------------------------------------------------

def test_plot_create_add_styling_lines_text_limits_bounds_objects_show_getvalues():
    interp = _run(
        "x1 = newArray(0, 1, 2, 3);"
        "y1 = newArray(0, 2, 4, 6);"
        "x2 = newArray(0.5, 1.5, 2.5);"
        "y2 = newArray(1, 5, 3);"
        'Plot.create("Demo Plot", "X axis", "Y axis", x1, y1);'
        "Plot.setFrameSize(400, 250);"
        'Plot.setColor("red", "blue");'
        "Plot.setLineWidth(2);"
        'Plot.add("connected circle", x2, y2, "series2");'
        'Plot.setStyle(1, "green, yellow, 1, circle");'
        'Plot.setJustification("center");'
        'Plot.addText("peak", 0.5, 0.2);'
        'Plot.drawLabel("corner", 0.1, 0.9);'
        "Plot.drawLine(0, 0, 3, 6);"
        "Plot.drawNormalizedLine(0, 1, 1, 0);"
        'Plot.setXYLabels("Time", "Signal");'
        "Plot.setLimits(0, 10, -1, 20);"
        "Plot.getLimits(lx0, lx1, ly0, ly1);"
        "Plot.setLimitsToFit();"
        "Plot.getLimits(fx0, fx1, fy0, fy1);"
        "nobj = Plot.objectCount();"
        "nobj2 = Plot.getNumObjects;"
        "Plot.getFrameBounds(bx, by, bw, bh);"
        "Plot.show();"
        "Plot.getValues(gx, gy);"
    )
    assert (interp.get_variable2("lx0"), interp.get_variable2("lx1"),
            interp.get_variable2("ly0"), interp.get_variable2("ly1")) == (0.0, 10.0, -1.0, 20.0)
    assert interp.get_variable2("fx0") <= 0.0
    assert interp.get_variable2("fx1") >= 3.0
    assert interp.get_variable2("fy0") <= 0.0
    assert interp.get_variable2("fy1") >= 6.0
    assert interp.get_variable2("nobj") == 6.0
    assert interp.get_variable2("nobj2") == 6.0
    assert interp.get_variable2("bw") == 400.0
    assert interp.get_variable2("bh") == 250.0
    assert _array_values(interp, "gx") == pytest.approx([0.0, 1.0, 2.0, 3.0])
    assert _array_values(interp, "gy") == pytest.approx([0.0, 2.0, 4.0, 6.0])

    cur = WindowManager.temp_current_image or WindowManager.current_image
    assert cur is not None
    assert cur.title == "Demo Plot"
    shown_plot = cur.get_property(plot_mod.PROPERTY_KEY)
    assert shown_plot is not None
    assert shown_plot.pp.x_label.label == "Time"
    assert shown_plot.pp.y_label.label == "Signal"


def test_plot_single_array_batch_mode_and_update():
    opened = []

    def _fake_show(imp, msg=""):
        p = imp.get_property(plot_mod.PROPERTY_KEY)
        win = plot_window.PlotWindow(p)
        imp.win = win
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        opened.append(win)
        return win

    image_plus.show_listener = _fake_show

    interp = _run(
        "y = newArray(10, 20, 30);"
        'Plot.create("Single", "Idx", "Val", y);'
        'Plot.add("circle", newArray(12, 22));'
        "Plot.show();"
        "x2 = newArray(0, 1);"
        "y2 = newArray(5, 15);"
        'Plot.create("Single", "Idx", "Val", x2, y2);'
        "Plot.update();"
        "Plot.getValues(gx, gy);"
    )
    assert len(opened) == 1
    assert _array_values(interp, "gx") == pytest.approx([0.0, 1.0])
    assert _array_values(interp, "gy") == pytest.approx([5.0, 15.0])

    # Batch-mode Plot.show() populates XValues/YValues properties for Plot.getValues().
    image_plus.show_listener = None
    interp2 = _run(
        "setBatchMode(true);"
        "y = newArray(4, 8, 12);"
        'Plot.create("Batch", "I", "V", y);'
        "Plot.show();"
        "Plot.getValues(bx, by);"
        "setBatchMode(false);"
    )
    assert _array_values(interp2, "bx") == pytest.approx([0.0, 1.0, 2.0])
    assert _array_values(interp2, "by") == pytest.approx([4.0, 8.0, 12.0])


def test_plot_show_values_and_show_values_with_labels():
    tp = text_panel.TextPanel()
    IJ.set_text_panel(tp)

    _run(
        "x = newArray(1, 2);"
        "y1 = newArray(10, 20);"
        "y2 = newArray(30, 40);"
        'Plot.create("Tbl", "X axis", "Y axis", x, y1);'
        'Plot.add("line", x, y2, "series2");'
        "Plot.show();"
        "Plot.showValues();"
    )
    rt1 = analyzer.get_results_table()
    assert rt1 is not None
    assert rt1.get_headings() == ["X0", "Y0", "Y1"]
    assert rt1.get_value("X0", 0) == pytest.approx(1.0)
    assert rt1.get_value("Y1", 1) == pytest.approx(40.0)

    _run("Plot.showValuesWithLabels();")
    rt2 = analyzer.get_results_table()
    assert rt2 is not None
    assert rt2.get_headings() == ["X_axis", "Y_axis", "series2"]
    assert rt2.get_value("series2", 0) == pytest.approx(30.0)


def test_plot_unbuilt_refusals_and_errors():
    _assert_macro_error(
        "Plot.show();",
        "There are no images open",
    )
    imp = ImagePlus.from_array("plain", np.zeros((16, 16), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    _assert_macro_error(
        "Plot.show();",
        "No plot window and no plot under construction",
    )
    _assert_macro_error(
        'x = newArray(0, 1); y = newArray(0, 1);'
        'Plot.create("P", "X", "Y", x, y);'
        "Plot.show();"
        "Plot.drawLine(0, 0, 1, 1);",
        "No plot defined",
    )
    _assert_macro_error(
        'Plot.create("P", "X", "Y"); Plot.noSuchCmd();',
        "Unrecognized plot function",
    )
    _assert_macro_error(
        'Plot.create("P", "X", "Y"); Plot.setStyle(0, "red, blue");',
        "Index out of bounds",
    )

    unbuilt_calls = [
        ("setLogScaleX", "Plot.setLogScaleX(true);"),
        ("setLogScaleY", "Plot.setLogScaleY(true);"),
        ("addLegend", 'Plot.addLegend("a\\tb");'),
        ("setLegend", 'Plot.setLegend("a\\tb");'),
        ("freeze", "Plot.freeze(true);"),
        ("makeHighResolution", 'Plot.makeHighResolution("Hi", 2.0);'),
        ("useTemplate", 'Plot.useTemplate("other");'),
        ("addFromPlot", 'Plot.addFromPlot("other", 0);'),
        ("drawVectors", "a = newArray(0); Plot.drawVectors(a, a, a, a);"),
        ("drawShapes", 'a = newArray(0); Plot.drawShapes("rectangles", a, a, a, a);'),
        ("setBackgroundColor", 'Plot.setBackgroundColor("white");'),
        ("setFontSize", "Plot.setFontSize(12);"),
        ("setAxisLabelSize", "Plot.setAxisLabelSize(12);"),
        ("setFormatFlags", 'Plot.setFormatFlags("1111");'),
        ("setOptions", 'Plot.setOptions("xinterval=1");'),
        ("removeNaNs", "Plot.removeNaNs();"),
        ("replace", 'a = newArray(0); Plot.replace(0, "line", a, a);'),
        ("enableLive", "Plot.enableLive(true);"),
        ("drawGrid", "Plot.drawGrid();"),
        ("addHistogram", "a = newArray(1, 2); Plot.addHistogram(a, 1);"),
        ("appendToStack", "Plot.appendToStack();"),
    ]
    for name, stmt in unbuilt_calls:
        with pytest.raises(NotTranscribed, match=f"Plot\\.{name}"):
            _run(f'Plot.create("P", "X", "Y"); {stmt}')

    with pytest.raises(NotTranscribed):
        _run('x = newArray(0, 1); y = newArray(1, 2); Plot.create("P", "X", "Y", x, y); Plot.add("error bars", newArray(0.1, 0.2));')
    with pytest.raises(NotTranscribed):
        _run('x = newArray(0, 1); y = newArray(1, 2); Plot.create("P", "X", "Y", x, y); Plot.add("xerror bars", newArray(0.1, 0.2));')


# ---------------------------------------------------------------------------
# 4. Headless guarantee: PySide6 is never imported
# ---------------------------------------------------------------------------

def test_pyside6_not_imported():
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    code = (
        "import sys\n"
        "from pyfiji.ij1.interpreter import Interpreter\n"
        "i = Interpreter()\n"
        "macro_src = (\n"
        "    'x = newArray(0, 1, 2); y = newArray(1, 3, 5);'\n"
        "    'Fit.doFit(\"Straight Line\", x, y);'\n"
        "    'p0 = Fit.p(0); p1 = Fit.p(1); Fit.plot();'\n"
        "    'Plot.create(\"H\", \"X\", \"Y\", x, y);'\n"
        "    'Plot.setLimitsToFit(); Plot.show();'\n"
        "    'Plot.getValues(gx, gy);'\n"
        ")\n"
        "i.run_with_argument(macro_src, None)\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
        "print('OK', i.get_variable2('p0'), i.get_variable2('p1'))\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True, env=env,
    )
    assert res.stdout.strip().startswith("OK ")
