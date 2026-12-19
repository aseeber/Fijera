"""Tests for Batch 30 (`B30-1`): `CurveFitter.doCustomFit`, `Plot.setLimitsToFit`/`update`, and `LineGraphAnalyzer.analyze`.

Custom-fit oracle numbers and iteration counts were measured directly against
`ij-1.54p.jar` under the bundled Zulu 8 JRE's `jjs` (`-Djava.awt.headless=true`).
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ij1 import (
    curve_fitter as cf_mod,
    fitter as fitter_mod,
    generic_dialog,
    image_plus,
    line_graph_analyzer as lga_mod,
    macro,
    macro_builtins_fit_plot as fit_plot,
    plot as plot_mod,
    plot_window,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_b30_state():
    saved_show_listener = image_plus.show_listener
    saved_fitter_listener = fitter_mod.show_listener
    image_plus.show_listener = None
    fitter_mod.show_listener = None
    IJ.logs.clear()
    IJ.statuses.clear()
    WindowManager.reset()
    macro.reset()
    fit_plot.reset_statics()
    fitter_mod.reset_statics()

    yield

    image_plus.show_listener = saved_show_listener
    fitter_mod.show_listener = saved_fitter_listener
    IJ.logs.clear()
    IJ.statuses.clear()
    WindowManager.reset()
    macro.reset()
    fit_plot.reset_statics()
    fitter_mod.reset_statics()


def _run_macro(code: str) -> Interpreter:
    interp = Interpreter()
    interp.run_with_argument(code, None)
    return interp


# ---------------------------------------------------------------------------
# 1. CurveFitter.do_custom_fit against ij-1.54p.jar oracle
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "xs,ys,equation,init_params,weights,expected_n,expected_iters,expected_params,expected_r2",
    [
        (
            [1, 2, 3, 4],
            [2.5, 5.0, 7.5, 10.0],
            "y = a*x",
            None,
            None,
            1,
            50,
            [2.500000000000001],
            1.0,
        ),
        (
            [0, 1, 2, 3, 4],
            [1, 3, 5, 7, 9],
            "y = a + b*x",
            None,
            None,
            2,
            106,
            [0.9999969347085358, 2.0000007585366766],
            0.9999999999995566,
        ),
        (
            [0, 1, 2, 3, 4],
            [1, 2, 5, 10, 17],
            "y = a + b*x + c*x*x",
            None,
            None,
            3,
            209,
            [1.0000014932331511, -3.93671031044557e-06, 1.0000012825787659],
            0.9999999999997361,
        ),
        (
            [0, 1, 2, 3, 4],
            [7.0, 4.032653298563167, 2.8393972058572117, 2.360032830101407, 2.167428025818082],
            "y = a*exp(-b*x) + c",
            [4.0, 0.8, 1.5],
            None,
            3,
            192,
            [4.9622989020881505, 0.9113391931768932, 2.0377324080586656],
            0.9999999949087296,
        ),
        (
            [0, 1, 2, 3, 4, 5, 6],
            [1.0 + 5.0 * math.exp(-((x - 3.0) ** 2) / 2.0) for x in range(7)],
            "y = a + (b-a)*exp(-(x-c)*(x-c)/(2*d*d))",
            [1.2, 5.5, 2.8, 1.2],
            None,
            4,
            269,
            [1.000000353242342, 6.00000353359632, 3.0000000031383767, 0.9999994768329495],
            0.9999999999993473,
        ),
        (
            [0, 1, 2, 3],
            [1, 3, 50, 7],
            "y = a + b*x",
            None,
            [100, 100, 0.0001, 100],
            2,
            108,
            [1.0000065682846515, 2.0000066071629807],
            0.9998915303782523,
        ),
    ],
)
def test_curve_fitter_do_custom_fit_matches_ij1(
    xs,
    ys,
    equation,
    init_params,
    weights,
    expected_n,
    expected_iters,
    expected_params,
    expected_r2,
):
    cf = cf_mod.CurveFitter(xs, ys)
    if weights is not None:
        cf.set_weights(weights)
    n = cf.do_custom_fit(equation, init_params, False)
    assert n == expected_n
    assert cf.get_fit() == cf_mod.CUSTOM
    assert cf.get_name() == "User-defined"
    assert cf.get_formula() == equation
    assert cf.get_macro_code() == equation
    assert cf.get_status() == cf_mod.MINIMIZER_SUCCESS
    assert cf.get_iterations() == expected_iters
    assert cf.get_r_squared() == pytest.approx(expected_r2, abs=1e-12)
    assert cf.get_params()[:n].tolist() == pytest.approx(expected_params, abs=1e-10)
    assert cf.f(xs[0]) == pytest.approx(cf.f(cf.get_params(), xs[0]))


@pytest.mark.parametrize(
    "bad_equation",
    [
        "z = a + b*x",
        "y = a + b",
        "y = 2*x",
        "y = a + * x",
        "y = unknown_fn(x, a)",
    ],
)
def test_curve_fitter_do_custom_fit_invalid_returns_zero(bad_equation):
    cf = cf_mod.CurveFitter([0, 1, 2], [1, 3, 5])
    assert cf.do_custom_fit(bad_equation) == 0


def test_fitter_user_defined_fit_runs_end_to_end(monkeypatch):
    class _FakeWindow:
        def __init__(self, text: str, settings: bool = False):
            self._text = text
            self._settings = settings

        def select_all(self):
            pass

        def get_text(self):
            return self._text

        def select(self, _a, _b):
            pass

        def show_settings(self):
            return self._settings

    shown = []

    def _fake_show(imp, msg=""):
        shown.append(imp)
        return imp

    monkeypatch.setattr(image_plus, "show_listener", _fake_show)
    model = fitter_mod.Fitter()
    model.window = _FakeWindow("0 1\n1 2\n2 5\n3 10\n4 17\n")

    # Cancelled Formula dialog returns False and leaves equation untouched.
    monkeypatch.setattr(generic_dialog.GenericDialog, "show_dialog", lambda self: None)
    monkeypatch.setattr(generic_dialog.GenericDialog, "was_canceled", property(lambda self: True))
    assert model.do_fit(fitter_mod.USER_DEFINED) is False
    assert fitter_mod.equation == fitter_mod.DEFAULT_EQUATION

    # Valid formula fits, logs, and plots.
    monkeypatch.setattr(generic_dialog.GenericDialog, "was_canceled", property(lambda self: False))
    monkeypatch.setattr(
        generic_dialog.GenericDialog, "get_next_string", lambda self: "y = a + b*x + c*x*x"
    )
    assert model.do_fit(fitter_mod.USER_DEFINED) is True
    assert fitter_mod.fit_type == fitter_mod.USER_DEFINED
    assert fitter_mod.cf is not None
    assert fitter_mod.cf.get_params()[:3].tolist() == pytest.approx([1.0, 0.0, 1.0], abs=1e-4)
    assert len(shown) == 1
    assert shown[0].title == "y = a + b*x + c*x*x"
    assert "Formula: y = a + b*x + c*x*x" in IJ.logs[-1]

    # Bad formula logs IJ1's message and returns False.
    monkeypatch.setattr(generic_dialog.GenericDialog, "get_next_string", lambda self: "z = a + b")
    assert model.do_fit(fitter_mod.USER_DEFINED) is False
    assert "Bad formula;" in IJ.logs[-1]


# ---------------------------------------------------------------------------
# 2. Macro Fit.doFit / Fit.doWeightedFit custom equations
# ---------------------------------------------------------------------------

def test_macro_fit_custom_equations_and_weighted_fit():
    interp = _run_macro(
        "x = newArray(0, 1, 2, 3, 4);"
        "y = newArray(1, 2, 5, 10, 17);"
        'Fit.doFit("y = a + b*x + c*x*x", x, y);'
        "np = Fit.nParams();"
        "p0 = Fit.p(0);"
        "p1 = Fit.p(1);"
        "p2 = Fit.p(2);"
        "f5 = Fit.f(5);"
        "r2 = Fit.rSquared;"
        "Fit.plot();"
    )
    assert interp.get_variable2("np") == 3.0
    assert interp.get_variable2("p0") == pytest.approx(1.0, abs=1e-4)
    assert interp.get_variable2("p1") == pytest.approx(0.0, abs=1e-4)
    assert interp.get_variable2("p2") == pytest.approx(1.0, abs=1e-4)
    assert interp.get_variable2("f5") == pytest.approx(26.0, abs=1e-3)
    assert interp.get_variable2("r2") == pytest.approx(1.0, abs=1e-8)

    cur = WindowManager.temp_current_image or WindowManager.current_image
    assert cur is not None
    assert cur.title == "y = a + b*x + c*x*x"

    # Weighted custom fit + initial guesses.
    interp_w = _run_macro(
        "x = newArray(0, 1, 2, 3);"
        "y = newArray(1, 3, 50, 7);"
        "w = newArray(100, 100, 0.0001, 100);"
        "init = newArray(0.5, 1.5);"
        'Fit.doWeightedFit("y = a + b*x", x, y, w, init);'
        "wp0 = Fit.p(0);"
        "wp1 = Fit.p(1);"
        "wf2 = Fit.f(2);"
        "wr2 = Fit.rSquared();"
    )
    assert interp_w.get_variable2("wp0") == pytest.approx(1.0, abs=1e-4)
    assert interp_w.get_variable2("wp1") == pytest.approx(2.0, abs=1e-4)
    assert interp_w.get_variable2("wf2") == pytest.approx(5.0, abs=1e-4)
    assert interp_w.get_variable2("wr2") == pytest.approx(0.99989153, abs=1e-6)

    with pytest.raises(MacroError) as exc:
        _run_macro('x = newArray(0, 1, 2); y = newArray(0, 1, 2); Fit.doFit("y = 2*x", x, y);')
    assert "Invalid custom function" in exc.value.message


# ---------------------------------------------------------------------------
# 3. Plot.set_limits_to_fit and Plot.update directly on Plot
# ---------------------------------------------------------------------------

def test_plot_set_limits_to_fit_and_update():
    plt = plot_mod.Plot("Multi", "X", "Y", [0.0, 1.0, 2.0], [1.0, 2.0, 3.0])
    plt.add_points([0.0, 5.0], [-4.0, 10.0], None, plot_mod.LINE, "y2")
    plt.set_limits(0.0, 1.0, 0.0, 1.0)
    assert plt.get_limits() == [0.0, 1.0, 0.0, 1.0]

    plt.set_limits_to_fit(False)
    xmin, xmax, ymin, ymax = plt.get_limits()
    assert xmin <= 0.0
    assert xmax >= 5.0
    assert ymin <= -4.0
    assert ymax >= 10.0

    # Render once, add another curve, then call update() to redraw in place.
    proc1 = plt.get_processor().pixels.copy()
    plt.set_color((255, 0, 0))
    plt.add_points([0.0, 5.0], [10.0, -4.0], None, plot_mod.LINE, "y3")
    plt.set_limits_to_fit()
    plt.update()
    proc2 = plt.get_processor().pixels
    assert not np.array_equal(proc1, proc2)


# ---------------------------------------------------------------------------
# 4. LineGraphAnalyzer.analyze end-to-end & 0 NotTranscribed sites
# ---------------------------------------------------------------------------

def test_line_graph_analyzer_end_to_end_and_no_refusals(monkeypatch):
    assert not hasattr(lga_mod, "PLOT_ABSENT")
    cf_source = Path(cf_mod.__file__).read_text(encoding="utf-8")
    lga_source = Path(lga_mod.__file__).read_text(encoding="utf-8")
    assert "NotTranscribed" not in cf_source
    assert "NotTranscribed" not in lga_source

    shown = []

    def _fake_show(imp, msg=""):
        p = imp.get_property(plot_mod.PROPERTY_KEY)
        win = plot_window.PlotWindow(p)
        imp.win = win
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        shown.append((imp, p))
        return win

    monkeypatch.setattr(image_plus, "show_listener", _fake_show)

    # Synthetic 20x32 binary graph (white background 255, two black curves 0).
    arr = np.full((1, 1, 1, 24, 32), 255, dtype=np.uint8)
    for x in range(2, 30):
        arr[0, 0, 0, 5, x] = 0
        arr[0, 0, 0, 16, x] = 0
    imp = ImagePlus("graph.tif", arr, image_plus.GRAY8)

    plugin = lga_mod.LineGraphAnalyzer()
    plugin.setup("", imp)
    plugin.run(None)

    assert len(shown) == 1
    out_imp, out_plot = shown[0]
    assert out_imp.title.startswith("Line Graph")
    assert len(out_plot.all_plot_objects) == 2
    assert [obj.label for obj in out_plot.all_plot_objects] == ["y1", "y2"]
    xmin, xmax, ymin, ymax = out_plot.get_limits()
    assert xmin <= 2.0 and xmax >= 29.0
    assert ymin <= 7.0 and ymax >= 18.0

    # Empty image (all background) returns early without opening a plot.
    empty_arr = np.full((1, 1, 1, 16, 16), 255, dtype=np.uint8)
    empty_imp = ImagePlus("empty.tif", empty_arr, image_plus.GRAY8)
    plugin_empty = lga_mod.LineGraphAnalyzer()
    plugin_empty.setup("", empty_imp)
    plugin_empty.run(None)
    assert len(shown) == 1


# ---------------------------------------------------------------------------
# 5. Subprocess check: PySide6 is never imported
# ---------------------------------------------------------------------------

def test_pyside6_not_imported_in_clean_subprocess():
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import curve_fitter, fitter, line_graph_analyzer, "
        "macro, macro_builtins_fit_plot, plot\n"
        "from pyfiji.ij1.image_plus import ImagePlus, GRAY8\n"
        "from pyfiji.ij1.interpreter import Interpreter\n"
        "macro.batch_mode = True\n"
        "cf = curve_fitter.CurveFitter([0, 1, 2, 3], [1, 2, 5, 10])\n"
        "assert cf.do_custom_fit('y = a + b*x + c*x*x') == 3\n"
        "interp = Interpreter()\n"
        "interp.run_with_argument(\n"
        "    'x = newArray(0, 1, 2, 3); y = newArray(1, 3, 5, 7); '\n"
        "    'Fit.doFit(\"y = a + b*x\", x, y); p0 = Fit.p(0); Fit.plot();', None)\n"
        "assert abs(interp.get_variable2('p0') - 1.0) < 1e-3\n"
        "p = plot.Plot('T', 'X', 'Y', [0, 1], [1, 2])\n"
        "p.set_limits_to_fit()\n"
        "p.update()\n"
        "arr = np.full((1, 1, 1, 16, 16), 255, dtype=np.uint8)\n"
        "arr[0, 0, 0, 8, 2:14] = 0\n"
        "lga = line_graph_analyzer.LineGraphAnalyzer()\n"
        "lga.setup('', ImagePlus('g.tif', arr, GRAY8))\n"
        "macro.batch_mode = True\n"
        "lga.run(None)\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
        "print('OK')\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True, env=env,
    )
    assert res.stdout.strip() == "OK"
