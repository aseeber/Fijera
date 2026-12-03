"""B29-1: ij.measure.Minimizer & nonlinear/polynomial CurveFitter fits.

Oracle numbers and iteration counts below were measured directly against ij-1.54p.jar
under the bundled Zulu 8 JRE's `jjs` (`-Djava.awt.headless=true`, single-threaded
`setMaximumThreads(1)` matching PyFiji's deterministic headless execution).
"""
from __future__ import annotations

import math
import os
import pathlib
import subprocess
import sys
import threading

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import curve_fitter as cf_mod, generic_dialog, minimizer as min_mod  # noqa: E402
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed  # noqa: E402


def test_minimizer_exports_and_rosenbrock_match_ij1():
    assert min_mod.SUCCESS == 0
    assert min_mod.INITIALIZATION_FAILURE == 1
    assert min_mod.ABORTED == 2
    assert min_mod.REINITIALIZATION_FAILURE == 3
    assert min_mod.MAX_ITERATIONS_EXCEEDED == 4
    assert min_mod.MAX_RESTARTS_EXCEEDED == 5
    assert len(min_mod.STATUS_STRING) == 6

    m = min_mod.Minimizer()
    m.set_maximum_threads(1)
    m.set_random_seed(0)

    def rosen(p, _x):
        a = 1.0 - p[0]
        b = p[1] - p[0] * p[0]
        return a * a + 100.0 * b * b

    m.set_function(rosen, 2)
    status = m.minimize([-1.2, 1.0], [0.5, 0.5])
    assert status == min_mod.SUCCESS
    assert m.get_iterations() == 526
    assert m.get_completed_minimizations() == 2
    params = m.get_params()
    assert params[0] == pytest.approx(1.0, abs=1e-12)
    assert params[1] == pytest.approx(1.0, abs=1e-12)
    assert m.get_function_value() == pytest.approx(0.0, abs=1e-20)


def test_minimizer_initialization_failure_abort_max_iter_and_no_threads():
    m_nan = min_mod.Minimizer()
    m_nan.set_function(lambda _p, _x: float("nan"), 2)
    status = m_nan.minimize([1.0, 2.0], [0.1, 0.1])
    assert status == min_mod.INITIALIZATION_FAILURE
    assert min_mod.STATUS_STRING[status] == "Initialization failure; no result"
    assert np.all(np.isnan(m_nan.get_params()))
    assert math.isnan(m_nan.get_function_value())

    # Abort from inside UserFunction.
    m_abort = min_mod.Minimizer()

    def aborting_fn(p, _x):
        if m_abort.get_iterations() >= 5:
            m_abort.abort()
        return (p[0] - 3.0) ** 2

    m_abort.set_function(aborting_fn, 1)
    assert m_abort.minimize([0.0], [0.5]) == min_mod.ABORTED

    # MAX_ITERATIONS_EXCEEDED when budget is tiny.
    m_cap = min_mod.Minimizer()
    m_cap.set_max_iterations(4)
    m_cap.set_function(lambda p, _x: (p[0] - 10.0) ** 2 + (p[1] + 5.0) ** 2, 2)
    assert m_cap.minimize([0.0, 0.0], [1.0, 1.0]) == min_mod.MAX_ITERATIONS_EXCEEDED

    # param_resolutions + minimize_once + extra_array_elements.
    m_once = min_mod.Minimizer()
    m_once.set_extra_array_elements(1)
    m_once.set_param_resolutions([1e-3])
    m_once.set_function(lambda p, _x: (p[0] - 2.5) ** 2, 1)
    assert m_once.minimize_once([0.0], [1.0]) == min_mod.SUCCESS
    assert m_once.get_params()[0] == pytest.approx(2.5, abs=1e-3)
    assert len(m_once.get_params()) == 3

    # set_maximum_threads(2) stays synchronous and spawns no OS background threads.
    before_threads = threading.active_count()
    m_sync = min_mod.Minimizer()
    m_sync.set_maximum_threads(2)
    m_sync.set_function(lambda p, _x: (p[0] - 1.0) ** 2 + (p[1] - 2.0) ** 2, 2)
    assert m_sync.minimize([0.0, 0.0], [0.5, 0.5]) == min_mod.SUCCESS
    assert threading.active_count() == before_threads
    assert m_sync.get_params()[0] == pytest.approx(1.0, abs=1e-6)
    assert m_sync.get_params()[1] == pytest.approx(2.0, abs=1e-6)


@pytest.mark.parametrize("fit_type,xs,ys,expected_params,expected_iter", [
    (
        cf_mod.POLY2,
        [0, 1, 2, 3],
        [1, 2, 5, 10],
        [1.0, 0.0, 1.0],
        44,
    ),
    (
        cf_mod.POLY2,
        [0, 1, 2, 3, 4, 5],
        [0, 0.9, 4.5, 8, 18, 24],
        [-0.2107153029668908, 0.4317872401646218, 0.9124996948242186],
        42,
    ),
    (
        cf_mod.POLY3,
        [0, 1, 2, 3, 4],
        [1, 3, 11, 31, 69],
        [1.0, 1.0, 0.0, 1.0],
        114,
    ),
    (
        cf_mod.POLY4,
        [-2, -1, 0, 1, 2],
        [
            1 + 2 * -2 + 3 * 4 - 1 * -8 + 0.5 * 16,
            1 + 2 * -1 + 3 * 1 - 1 * -1 + 0.5 * 1,
            1,
            1 + 2 + 3 - 1 + 0.5,
            1 + 4 + 12 - 8 + 8,
        ],
        [1.0, 2.0, 3.0, -1.0, 0.5],
        192,
    ),
    (
        cf_mod.POLY5,
        [-2, -1, 0, 1, 2, 3],
        [-28, 0, 2, 2, 36, 242],
        [2.0, -1.0, -1.5, 1.25, 0.5, 0.75],
        378,
    ),
    (
        cf_mod.POLY6,
        [-3, -2, -1, 0, 1, 2, 3],
        [1, 2, 0, 1, 2, 5, 20],
        [
            1.0000048347258577, 1.3666651945243984, -0.26944639573598594,
            -0.4374992596552024, 0.28472206769825326, 0.07083326791293232,
            -0.015277745611669419,
        ],
        786,
    ),
    (
        cf_mod.POLY7,
        [-3, -2, -1, 0, 1, 2, 3, 4],
        [1, 2, 0, 1, 2, 5, 20, 50],
        [
            1.000004745934562, 1.4166604263043845, -0.26944826825011975,
            -0.5055522261182771, 0.2847226801216932, 0.09027736109585022,
            -0.015277787950858733, -0.0013888754798946504,
        ],
        1232,
    ),
    (
        cf_mod.POLY8,
        [-4, -3, -2, -1, 0, 1, 2, 3, 4],
        [5, 1, 2, 0, 1, 2, 5, 20, 50],
        [
            1.0000124386951148, 1.5631061401486677, -0.30607873523659473,
            -0.7048659733098479, 0.3345590297612652, 0.1472227977937561,
            -0.02951509977757663, -0.005456368837441485, 0.0010169064247979608,
        ],
        1766,
    ),
])
def test_curve_fitter_polynomial_fits_match_ij1(fit_type, xs, ys, expected_params, expected_iter):
    cf = cf_mod.CurveFitter(xs, ys)
    cf.do_fit(fit_type)
    assert cf.get_status() == cf_mod.MINIMIZER_SUCCESS
    assert cf.get_iterations() == expected_iter
    assert cf.get_minimizer().get_completed_minimizations() == 2
    assert cf.get_params()[:len(expected_params)] == pytest.approx(expected_params, abs=1e-4)
    expected_r2 = 0.9874413728605546 if ys == [0, 0.9, 4.5, 8, 18, 24] else 1.0
    assert cf.get_r_squared() == pytest.approx(expected_r2, abs=1e-4)


@pytest.mark.parametrize("fit_type,xs,ys,expected_params,expected_iter", [
    (
        cf_mod.EXPONENTIAL,
        [0, 1, 2, 3, 4],
        [2 * math.exp(0.5 * x) for x in range(5)],
        [2.0, 0.5],
        46,
    ),
    (
        cf_mod.EXP_REGRESSION,
        [0, 1, 2, 3, 4],
        [2 * math.exp(0.5 * x) for x in range(5)],
        [2.0, 0.5],
        1,
    ),
    (
        cf_mod.POWER,
        [1, 2, 3, 4, 5],
        [3 * (x ** 1.5) for x in range(1, 6)],
        [3.0, 1.5],
        44,
    ),
    (
        cf_mod.POWER_REGRESSION,
        [1, 2, 3, 4, 5],
        [3 * (x ** 1.5) for x in range(1, 6)],
        [3.0, 1.5],
        1,
    ),
    (
        cf_mod.LOG,
        [1, 2, 4, 8],
        [2 * math.log(3 * x) for x in (1, 2, 4, 8)],
        [2.0, 3.0],
        48,
    ),
    (
        cf_mod.LOG2,
        [2, 3, 5, 9],
        [1 + 2 * math.log(x - 1) for x in (2, 3, 5, 9)],
        [1.0, 2.0, 1.0],
        54,
    ),
    (
        cf_mod.RODBARD,
        [1, 2, 4, 8, 16],
        [10 + (2 - 10) / (1 + (x / 4) ** 2) for x in (1, 2, 4, 8, 16)],
        [2.0, 2.0, 4.0, 10.0],
        113,
    ),
    (
        cf_mod.RODBARD2,
        [2.5, 3.5, 6.0, 8.5, 9.5],
        [1, 2, 4, 8, 16],
        [2.1811831952531735, 2.260408926738254, 3.9999989672969076, 9.8188157070023],
        118,
    ),
    (
        cf_mod.INV_RODBARD,
        [2.5, 3.5, 6.0, 8.5, 9.5],
        [1, 2, 4, 8, 16],
        [2.1811912894969208, 2.2604182657721488, 4.0000056802613635, 9.818811870797866],
        350,
    ),
    (
        cf_mod.EXP_WITH_OFFSET,
        [0, 1, 2, 3, 4],
        [5 * math.exp(-0.5 * x) + 2 for x in range(5)],
        [5.0, 0.5, 2.0],
        40,
    ),
    (
        cf_mod.GAUSSIAN,
        [0, 1, 2, 3, 4, 5, 6],
        [1 + 5 * math.exp(-((x - 3) ** 2) / 2.0) for x in range(7)],
        [1.0, 6.0, 3.0, 1.0],
        92,
    ),
    (
        cf_mod.GAUSSIAN_NOOFFSET,
        [0, 1, 2, 3, 4, 5, 6],
        [5 * math.exp(-((x - 3) ** 2) / 2.0) for x in range(7)],
        [5.0, 3.0, 1.0],
        92,
    ),
    (
        cf_mod.EXP_RECOVERY,
        [0, 1, 2, 3, 4],
        [5 * (1 - math.exp(-0.5 * x)) + 2 for x in range(5)],
        [5.0, 0.5, 2.0],
        40,
    ),
    (
        cf_mod.EXP_RECOVERY_NOOFFSET,
        [0, 1, 2, 3, 4],
        [5 * (1 - math.exp(-0.5 * x)) for x in range(5)],
        [5.0, 0.5],
        42,
    ),
    (
        cf_mod.GAMMA_VARIATE,
        [1, 2, 3, 4, 5, 6],
        [0.0] + [2.0 * ((x - 1) ** 2.0) * math.exp(-(x - 1) / 1.5) for x in range(2, 7)],
        [1.0, 2.0, 2.0, 1.5],
        228,
    ),
    (
        cf_mod.CHAPMAN,
        [0.5, 1, 2, 3, 4, 6],
        [10 * ((1 - math.exp(-0.5 * x)) ** 1.5) for x in (0.5, 1, 2, 3, 4, 6)],
        [10.0, 0.5, 1.5],
        74,
    ),
    (
        cf_mod.ERF,
        [0, 1, 2, 3, 4, 5],
        [1.0 + 2.0 * float(cf_mod._ij_erf_array(np.array([(x - 2.5) / 1.2]))[0]) for x in range(6)],
        [1.0, 2.0, 2.5, 1.2],
        91,
    ),
])
def test_curve_fitter_nonlinear_fits_match_ij1(fit_type, xs, ys, expected_params, expected_iter):
    cf = cf_mod.CurveFitter(xs, ys)
    cf.do_fit(fit_type)
    assert cf.get_status() == cf_mod.MINIMIZER_SUCCESS
    assert cf.get_iterations() == expected_iter
    assert cf.get_params()[:len(expected_params)] == pytest.approx(expected_params, abs=1e-3)
    assert cf.get_r_squared() == pytest.approx(1.0, abs=1e-6)
    assert cf.f(xs[0]) == pytest.approx(ys[0], abs=1e-4)


def test_curve_fitter_weighted_fit_result_string_and_status():
    cf = cf_mod.CurveFitter([0, 1, 2, 3, 4], [1, 2, 50, 10, 17])
    cf.set_weights([100, 100, 0.001, 100, 100])
    cf.do_fit(cf_mod.POLY2)
    assert cf.get_status() == cf_mod.MINIMIZER_SUCCESS
    assert cf.get_iterations() == 50
    assert cf.get_params().tolist() == pytest.approx(
        [0.9999255936751263, 0.0004984140396118163, 0.999875396490097, 2.024980875321262],
        abs=1e-8,
    )
    assert cf.get_r_squared() == pytest.approx(0.9998801914513804, abs=1e-9)
    assert cf.get_fit_goodness() == pytest.approx(0.999700478628451, abs=1e-9)
    assert cf.get_sd() == pytest.approx(20.124472487406855, abs=1e-9)

    # Exact result string formatting for nonlinear minimized fit.
    cf_demo = cf_mod.CurveFitter([0, 1, 2, 3, 4, 5], [0, 0.9, 4.5, 8, 18, 24])
    cf_demo.do_fit(cf_mod.POLY2)
    lines = cf_demo.get_result_string().split("\n")
    assert lines[0] == ""
    assert lines[1] == "Formula: y = a+bx+cx^2"
    assert lines[2] == "Macro code: y = a+x*(b+x*c)"
    assert lines[3] == "Status: Success"
    assert lines[4] == "Number of completed minimizations: 2"
    assert lines[5] == "Number of iterations: 42 (max: 1500)"
    assert lines[7] == "Sum of residuals squared: 5.94693"
    assert lines[8] == "Standard deviation: 1.09059"
    assert lines[9] == "R^2: 0.98744"
    assert lines[11] == "\ta = -0.21072"
    assert lines[12] == "\tb = 0.43179"
    assert lines[13] == "\tc = 0.91250"


def test_curve_fitter_error_checks_custom_and_settings_dialog(monkeypatch):
    # Data domain checks set error_string and INITIALIZATION_FAILURE.
    cf_log = cf_mod.CurveFitter([0, 1, 2], [1, 2, 3])
    cf_log.do_fit(cf_mod.LOG)
    assert cf_log.get_status() == cf_mod.MINIMIZER_INITIALIZATION_FAILURE
    assert cf_log.get_status_string() == "Cannot fit Log when x<=0"
    assert "Status: Cannot fit Log when x<=0" in cf_log.get_result_string()

    cf_empty = cf_mod.CurveFitter([], [])
    cf_empty.do_fit(cf_mod.POLY2)
    assert cf_empty.get_status() == cf_mod.MINIMIZER_INITIALIZATION_FAILURE
    assert cf_empty.get_status_string() == "No data to fit"

    cf_rodbard = cf_mod.CurveFitter([-1, 1, 2], [1, 2, 3])
    cf_rodbard.do_fit(cf_mod.RODBARD)
    assert cf_rodbard.get_status() == cf_mod.MINIMIZER_INITIALIZATION_FAILURE
    assert cf_rodbard.get_status_string() == "Cannot fit Rodbard to mixture of x<0 and x>0"
    assert cf_rodbard.get_name() == "Rodbard"

    # Macro doCustomFit and Python UserFunction overload both work (`B30-1`).
    cf_macro = cf_mod.CurveFitter([0, 1, 2], [1, 3, 5])
    assert cf_macro.do_custom_fit("y = a + b*x") == 2
    assert cf_macro.get_params()[:2] == pytest.approx([1.0, 2.0], abs=1e-4)

    cf_user = cf_mod.CurveFitter([1.0, 2.0, 3.0, 4.0], [3.0, 6.0, 11.0, 18.0])
    cf_user.set_offset_multiply_slope_params(0, 1, -1)
    cf_user.do_custom_fit_function(
        lambda p, x: p[0] + p[1] * float(np.power(x, p[2])),
        3,
        "y = a + b*x^c",
        [1.0, 1.0, 1.5],
        [0.5, 0.5, 0.5],
    )
    assert cf_user.get_status() == cf_mod.MINIMIZER_SUCCESS
    assert cf_user.get_name() == "User-defined"
    assert cf_user.get_formula() == "y = a + b*x^c"
    assert cf_user.get_params()[:3] == pytest.approx([2.0, 1.0, 2.0], abs=1e-4)

    # show_settings=True opens GenericDialog("Simplex Fitting Options") cleanly.
    nums = iter([0.5, 0.5, 1.0, 500.0, 1.0, 8.0])
    monkeypatch.setattr(generic_dialog.GenericDialog, "show_dialog", lambda self: None)
    monkeypatch.setattr(generic_dialog.GenericDialog, "was_canceled", lambda self: False)
    monkeypatch.setattr(generic_dialog.GenericDialog, "get_next_number", lambda self: next(nums))
    cf_set = cf_mod.CurveFitter([0, 1, 2, 3], [1, 2, 5, 10])
    cf_set.do_fit(cf_mod.POLY2, show_settings=True)
    assert cf_set.get_status() == cf_mod.MINIMIZER_SUCCESS
    assert cf_set.get_restarts() == 1
    assert cf_set.get_max_iterations() == 500
    assert cf_set.get_params()[:3] == pytest.approx([1.0, 0.0, 1.0], abs=1e-4)


def test_curve_fitter_nonlinear_get_plot_and_pyside6_free_subprocess():
    for fit_type, xs, ys, expected_title in (
        (cf_mod.POLY2, [0, 1, 2, 3, 4, 5], [0, 0.9, 4.5, 8, 18, 24], "y = a+bx+cx^2"),
        (
            cf_mod.GAUSSIAN,
            [0, 1, 2, 3, 4, 5, 6],
            [1 + 5 * math.exp(-((x - 3) ** 2) / 2.0) for x in range(7)],
            "y = a + (b-a)*exp(-(x-c)*(x-c)/(2*d*d))",
        ),
        (
            cf_mod.EXP_RECOVERY,
            [0, 1, 2, 3, 4],
            [5 * (1 - math.exp(-0.5 * x)) + 2 for x in range(5)],
            "y = a*(1-exp(-b*x)) + c",
        ),
    ):
        cf = cf_mod.CurveFitter(xs, ys)
        cf.do_fit(fit_type)
        plt = cf.get_plot()
        assert plt.title == expected_title
        proc = plt.get_processor()
        assert proc.width > 600 and proc.height > 350

    # Initialization failure plot carries the error_string label.
    cf_err = cf_mod.CurveFitter([0, 1, 2], [1, 2, 3])
    cf_err.do_fit(cf_mod.LOG)
    err_plot = cf_err.get_plot()
    assert err_plot.all_plot_objects[-1].label == "Cannot fit Log when x<=0"

    # Subprocess import & fit check ensuring PySide6 is never imported.
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    script = (
        "import sys\n"
        "from pyfiji.ij1 import curve_fitter, minimizer\n"
        "cf = curve_fitter.CurveFitter([0, 1, 2, 3], [1, 2, 5, 10])\n"
        "cf.do_fit(curve_fitter.POLY2)\n"
        "assert cf.get_status() == minimizer.SUCCESS\n"
        "assert abs(cf.get_params()[2] - 1.0) < 1e-6\n"
        "p = cf.get_plot()\n"
        "assert p.get_processor().width > 600\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], env=env, check=True)
