"""B28-1: ImageProcessor.draw_oval, RGB-corner draw_string, Plot shapes/labels/bigmarker,
and CurveFitter.get_plot.

All pixel digests below were measured directly against ij-1.54p.jar under the bundled
Zulu 8 JRE's `jjs` (with no Fiji instance running and no windows shown).
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import (curve_fitter, fitter, image_plus, image_processor,  # noqa: E402
                        plot as plot_mod, plot_window, shortfall)
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402


def _sha8(plane: image_processor.Plane) -> str:
    dtype = np.uint8 if plane.image_type == GRAY8 else "<u4"
    return hashlib.sha256(np.ascontiguousarray(plane.pixels, dtype=dtype).tobytes()).hexdigest()[:8]


@pytest.fixture(autouse=True)
def _clean_plot_state():
    plot_window.reset()
    yield
    plot_window.reset()


def test_draw_oval_matches_ij1_and_guards_oversized_bounds():
    bp1 = image_processor.Plane(np.full((40, 40), 255, np.uint8), GRAY8)
    assert _sha8(image_processor.draw_oval(bp1, 5, 6, 15, 11, 0, 1)) == "36313bb7"

    bp3 = image_processor.Plane(np.full((40, 40), 255, np.uint8), GRAY8)
    assert _sha8(image_processor.draw_oval(bp3, 5, 6, 15, 11, 0, 3)) == "16f2614f"

    # `:1331-1332` — width * height > 4 * plane.width * plane.height is a no-op.
    untouched = image_processor.draw_oval(bp1, 0, 0, 100, 100, 0, 1)
    assert np.array_equal(untouched.pixels, bp1.pixels)

    # Clip rect keeps drawing strictly inside the given frame.
    clipped = image_processor.draw_oval(bp1, 5, 6, 15, 11, 0, 1, clip=(10, 6, 10, 12))
    outside = clipped.pixels.copy()
    outside[6:18, 10:20] = 255
    assert np.all(outside == 255)
    assert np.any(clipped.pixels[6:18, 10:20] == 0)


@pytest.mark.parametrize("color,expected", [
    ((0, 0, 255), "db328177"),
    ((255, 0, 0), "c3fe814a"),
    ((0, 255, 0), "a8d93a9e"),
    ((255, 255, 0), "f2ab1ff9"),
    ((0, 255, 255), "d2ac99ed"),
    ((255, 0, 255), "24a6fe04"),
])
def test_draw_string_rgb_corner_colors_match_ij1(color, expected):
    bg = 0xFF000000 | (200 << 16) | (200 << 8) | 200
    cp = image_processor.Plane(np.full((40, 160), bg, np.uint32), COLOR_RGB)
    out, _cy = image_processor.draw_string(
        cp, "R^2 = 1.000", 10, 25, 14, "PLAIN", True, color,
        image_processor.LEFT_JUSTIFY, "Arial",
    )
    assert _sha8(out) == expected


def test_draw_string_byte_blue_and_non_corner_refusal():
    bp = image_processor.Plane(np.full((40, 160), 200, np.uint8), GRAY8, 0.0, 255.0, None)
    out, _cy = image_processor.draw_string(
        bp, "R^2 = 1.000", 10, 25, 14, "PLAIN", True, (0, 0, 255),
        image_processor.LEFT_JUSTIFY, "Arial",
    )
    assert _sha8(out) == "dfcc5f84"

    with pytest.raises(shortfall.NotTranscribed, match="text_blend.txt"):
        image_processor.draw_string(
            bp, "12", 20, 30, 12, "PLAIN", True, (128, 128, 128),
        )


@pytest.mark.parametrize("shape,expected", [
    (plot_mod.X_MARKER, "0c24f57d"),
    (plot_mod.BOX, "3cd5e2c5"),
    (plot_mod.TRIANGLE, "abda8f8a"),
    (plot_mod.CROSS, "b96c3804"),
    (plot_mod.DIAMOND, "c5859649"),
    (plot_mod.DOT, "dff1d610"),
])
def test_plot_extended_shapes_match_ij1(shape, expected):
    p = plot_mod.Plot("t", "X", "Y")
    p.set_color((255, 0, 0), (255, 255, 0))
    p.add_points([1.0, 2.0, 3.0, 4.0], [2.0, 5.0, 3.0, 6.0], None, shape)
    assert _sha8(p.get_processor()) == expected


@pytest.mark.parametrize("line_width,expected", [
    (2, "e3790cfb"),
    (3, "b44ee446"),
    (5, "83de4e65"),
])
def test_plot_bigmarker_draw_oval_matches_ij1(line_width, expected):
    p = plot_mod.Plot("t", "X", "Y")
    p.set_color((255, 0, 0), (0, 0, 255))
    p.set_line_width(line_width)
    p.add_points([1.0, 2.0, 3.0, 4.0], [2.0, 5.0, 3.0, 6.0], None, plot_mod.CIRCLE)
    assert _sha8(p.get_processor()) == expected


def test_plot_clipped_diamond_and_lines_and_labels_match_ij1():
    pc = plot_mod.Plot("t", "X", "Y")
    pc.set_limits(1.5, 3.5, 2.5, 5.5)
    pc.set_color((255, 0, 0), (255, 255, 0))
    pc.set_line_width(2)
    pc.add_points([1.0, 2.0, 3.0, 4.0], [2.0, 5.0, 3.0, 6.0], None, plot_mod.DIAMOND)
    assert _sha8(pc.get_processor()) == "50ca124a"

    pl = plot_mod.Plot("t", "X", "Y")
    pl.set_frame_size(500, 300)
    pl.set_color((0, 0, 255))
    pl.add_points([1.0, 2.0, 3.0, 4.0], [2.0, 5.0, 3.0, 6.0], None, plot_mod.LINE)
    pl.set_color((255, 0, 0))
    pl.draw_dotted_line(1.0, 2.0, 4.0, 6.0, 5)
    pl.draw_normalized_line(0.1, 0.1, 0.9, 0.9)
    pl.set_color((0, 255, 0))
    pl.add_label(0.1, 0.2, "Line1\nLine2\n")
    assert _sha8(pl.get_processor()) == "4d75eeb2"

    ps = plot_mod.Plot("t", "X", "Y", [1.0, 2.0, 3.0, 4.0], [2.0, 5.0, 3.0, 6.0])
    ps.set_label(0, "main")
    ps.add_label(0.2, 0.3, "old")
    ps.add_label(0.2, 0.3, "replaced")
    ps.add_label(0.2, 0.5, "second")
    ps.set_label(-1, "renamed")
    assert len(ps.all_plot_objects) == 3
    assert ps.all_plot_objects[0].label == "main"
    assert ps.all_plot_objects[1].label == "replaced"
    assert ps.all_plot_objects[2].label == "renamed"
    assert _sha8(ps.get_processor()) == "f10f6d67"


def test_plot_not_transcribed_keeps_genuinely_unbuilt_arms():
    assert "bigmarker" not in plot_mod.NOT_TRANSCRIBED
    expected_keys = {
        "shapes", "legend", "log", "categories", "superscript",
        "smallfont", "scale", "stack", "frozen",
    }
    assert set(plot_mod.NOT_TRANSCRIBED) == expected_keys
    assert "~~" not in plot_mod.NOT_TRANSCRIBED["shapes"]

    for shape in (plot_mod.CUSTOM, plot_mod.BAR, plot_mod.SEPARATED_BAR, plot_mod.FILLED):
        p = plot_mod.Plot("t", "X", "Y")
        p.add_points([1.0, 2.0, 3.0], [2.0, 4.0, 6.0], None, shape)
        with pytest.raises(shortfall.NotTranscribed):
            p.get_processor()

    for obj_type in (plot_mod.PlotObject.ARROWS, plot_mod.PlotObject.SHAPES):
        p = plot_mod.Plot("t", "X", "Y", [0.0, 1.0], [0.0, 1.0])
        p.all_plot_objects.append(plot_mod.PlotObject(obj_type))
        with pytest.raises(shortfall.NotTranscribed):
            p.get_processor()


def test_curve_fitter_get_plot_normal_256_and_init_failure_match_ij1():
    assert not hasattr(curve_fitter, "GET_PLOT_ABSENT")

    cf = curve_fitter.CurveFitter([1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    cf.do_fit(curve_fitter.STRAIGHT_LINE)
    assert _sha8(cf.get_plot().get_processor()) == "a8584251"

    cf_demo = curve_fitter.CurveFitter([0, 1, 2, 3, 4, 5], [0, 0.9, 4.5, 8, 18, 24])
    cf_demo.do_fit(curve_fitter.STRAIGHT_LINE)
    assert _sha8(cf_demo.get_plot().get_processor()) == "334ff3f4"

    cf_256 = curve_fitter.CurveFitter([10.0, 100.0, 200.0], [1.0, 10.0, 20.0])
    cf_256.do_fit(curve_fitter.STRAIGHT_LINE)
    assert _sha8(cf_256.get_plot(256).get_processor()) == "209c1a92"

    cf_fail = curve_fitter.CurveFitter([1.0, 2.0], [2.0, 4.0])
    cf_fail.fit_type = curve_fitter.STRAIGHT_LINE
    assert cf_fail.get_status() == curve_fitter.MINIMIZER_INITIALIZATION_FAILURE
    assert _sha8(cf_fail.get_plot().get_processor()) == "0fb3b23e"


class _HeadlessFitterWindow:
    def __init__(self, text: str) -> None:
        self._text = text

    def select_all(self) -> None:
        pass

    def get_text(self) -> str:
        return self._text

    def select(self, _start: int, _end: int) -> None:
        pass

    def show_settings(self) -> bool:
        return False


def test_fitter_do_fit_and_plot_runs_end_to_end_without_pyside6():
    prev_ip_show = image_plus.show_listener
    prev_fitter_show = fitter.show_listener
    prev_cf = fitter.cf
    prev_fit_type = fitter.fit_type
    shown_imps: list[image_plus.ImagePlus] = []

    def fake_ip_show(imp):
        shown_imps.append(imp)
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        return object()

    demo_text = "\n".join(f"{x}\t{y}" for x, y in fitter.DEMO_DATA)
    image_plus.show_listener = fake_ip_show
    fitter.show_listener = lambda _f: _HeadlessFitterWindow(demo_text)
    try:
        model = fitter.Fitter()
        model.run("")
        ok = model.do_fit(curve_fitter.STRAIGHT_LINE)
        assert ok is True
        assert fitter.fit_type == curve_fitter.STRAIGHT_LINE
        assert len(shown_imps) == 1
        plot_imp = shown_imps[0]
        assert plot_imp.title == "y = a+bx"
        assert _sha8(plot_imp.processor()) == "334ff3f4"
    finally:
        image_plus.show_listener = prev_ip_show
        fitter.show_listener = prev_fitter_show
        fitter.cf = prev_cf
        fitter.fit_type = prev_fit_type
        for imp in shown_imps:
            WindowManager.remove_image(imp)
        WindowManager.set_temp_current_image(None)
        WindowManager.set_current_image(None)

    # Verify in a clean Python process (free of tests/conftest.py) that PySide6 is not imported.
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    script = (
        "import sys\n"
        "from pyfiji.ij1 import curve_fitter, fitter, image_plus\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "class W:\n"
        "  def select_all(self): pass\n"
        "  def get_text(self): return '\\n'.join(f'{x}\\t{y}' for x, y in fitter.DEMO_DATA)\n"
        "  def select(self, a, b): pass\n"
        "  def show_settings(self): return False\n"
        "shown = []\n"
        "image_plus.show_listener = lambda imp: (shown.append(imp), WindowManager.add_image(imp), object())[-1]\n"
        "fitter.show_listener = lambda _f: W()\n"
        "m = fitter.Fitter(); m.run('')\n"
        "assert m.do_fit(curve_fitter.STRAIGHT_LINE) is True\n"
        "assert len(shown) == 1\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], env=env, check=True)
