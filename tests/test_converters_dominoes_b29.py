"""B29-3: Converter dominoes — FractalBoxCounter.plot, RGBStackMerge.merge_using_rgb_projection,
ImageConverter, and StackConverter unblocked arms.

Verifies every newly wired arm against ij-1.54p source semantics and committed reference
values (fractal-box-count-reference.tsv and calibrate-reference.tsv), isolates global
listeners (`image_plus.show_listener`, `WindowManager`, `ResultsTable`), and confirms
`PySide6` is never imported.
"""
from __future__ import annotations

import hashlib
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import calibrate_survey as cal                                  # noqa: E402
import fractal_box_counter_survey as fs                         # noqa: E402

from pyfiji.ij1 import (analyzer, composite_image,              # noqa: E402
                        fractal_box_counter as fbc, image_plus,
                        image_stack, lut as lut_mod, macro, plot as plot_mod,
                        plot_window, prefs, rgb_stack_merge as rgbm,
                        type_converter)
from pyfiji.ij1.converter import Converter                      # noqa: E402
from pyfiji.ij1.ij import IJ                                    # noqa: E402
from pyfiji.ij1.image_converter import (ImageConverter,         # noqa: E402
                                        UnsupportedConversion)
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8,  # noqa: E402
                                   GRAY16, GRAY32, ImagePlus)
from pyfiji.ij1.lut import Lut                                  # noqa: E402
from pyfiji.ij1.roi import Roi                                  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                 # noqa: E402
from pyfiji.ij1.stack_converter import StackConverter           # noqa: E402
from pyfiji.ij1.undo import NOTHING, Undo                       # noqa: E402
from pyfiji.ij1.window_manager import WindowManager             # noqa: E402


@pytest.fixture(autouse=True)
def _clean_world():
    prev_show = image_plus.show_listener
    prev_rt = analyzer.get_results_table()
    prev_sizes = fbc.SIZES_S
    prev_bb = fbc.BLACK_BACKGROUND_S
    prefs.reset()
    WindowManager.reset()
    plot_window.reset()
    macro.reset()
    Undo.setup(NOTHING, None)
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()
    prev_rt.reset()
    try:
        yield
    finally:
        image_plus.show_listener = prev_show
        analyzer.set_results_table(prev_rt)
        prev_rt.reset()
        fbc.SIZES_S = prev_sizes
        fbc.BLACK_BACKGROUND_S = prev_bb
        prefs.reset()
        WindowManager.reset()
        plot_window.reset()
        macro.reset()
        Undo.setup(NOTHING, None)
        IJ.statuses.clear()
        IJ.logs.clear()
        IJ.progress.clear()


def _pack(rgb_rows: list[list[tuple[int, int, int]]], alpha: int = 0xFF) -> np.ndarray:
    arr = np.empty((len(rgb_rows), len(rgb_rows[0])), dtype=np.uint32)
    for y, row in enumerate(rgb_rows):
        for x, (r, g, b) in enumerate(row):
            arr[y, x] = (alpha << 24) | (r << 16) | (g << 8) | b
    return arr


def _random_palette(seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 256, size=(256, 3), dtype=np.uint8)


def _pseudocolor_palette() -> np.ndarray:
    """256-entry smooth colour LUT (`is_color()` True and `is_pseudo_color()` True)."""
    ramp = np.arange(256, dtype=np.uint8)
    zeros = np.zeros(256, dtype=np.uint8)
    return np.stack([ramp, zeros, zeros], axis=1)


# ---------------------------------------------------------------------------
# 1. FractalBoxCounter.plot() and do_box_counts()
# ---------------------------------------------------------------------------

def test_fractal_box_counter_plot_and_do_box_counts_complete_into_results_table():
    assert not hasattr(fbc, "PLOT_ABSENT")

    shown_imps: list[ImagePlus] = []
    image_plus.show_listener = lambda imp: (
        shown_imps.append(imp), WindowManager.add_image(imp), object()
    )[-1]

    f, imp, plane = fs._primed("carpet", fs.DEFAULT_SIZES, True)
    imp.roi = Roi(1, 1, 5, 5)
    f.do_box_counts(plane)

    # Selection cleared by `:238` and plot window shown once via `:220`.
    assert imp.roi is None
    assert len(shown_imps) == 1
    plot_imp = shown_imps[0]
    assert plot_imp.title == "Plot"

    p = plot_imp.get_property(plot_mod.PROPERTY_KEY)
    assert isinstance(p, plot_mod.Plot)
    assert p.pp.x_label.label == "log (box size)"
    assert p.pp.y_label.label == "log (count)"

    # Compare fitted D, PlotObjects (LINE + CIRCLE + NORMALIZED_LABEL), and limits.
    x_log, params, expected_d, expected_label = fbc.fit_line(
        f.box_sizes, f.box_count_sums)
    px, py, x_min, x_max, y_min, y_max = fbc.plot_curve(
        x_log, params, f.box_count_sums)
    assert p.current_min_max == pytest.approx([x_min, x_max, y_min, y_max])
    assert len(p.all_plot_objects) == 3
    line_obj, pts_obj, lbl_obj = p.all_plot_objects
    assert line_obj.type == plot_mod.PlotObject.XY_DATA
    assert line_obj.shape == plot_mod.LINE
    np.testing.assert_array_equal(line_obj.x_values, px)
    np.testing.assert_array_equal(line_obj.y_values, py)
    assert pts_obj.type == plot_mod.PlotObject.XY_DATA
    assert pts_obj.shape == plot_mod.CIRCLE
    np.testing.assert_array_equal(pts_obj.x_values, x_log)
    np.testing.assert_array_equal(pts_obj.y_values, f.box_count_sums)
    assert lbl_obj.type == plot_mod.PlotObject.NORMALIZED_LABEL
    assert (lbl_obj.x, lbl_obj.y) == (0.8, 0.2)
    assert lbl_obj.label == expected_label

    # ResultsTable holds label, every C<size>, and D matching reference `carpet`.
    rt = analyzer.get_results_table()
    assert rt.size() == 1
    assert rt.get_label(0) == imp.short_title()
    assert rt.get_value("C3", 0) == 64.0
    assert rt.get_value("D", 0) == pytest.approx(expected_d, abs=1e-12)
    assert rt.get_value("D", 0) == pytest.approx(1.575726, abs=1e-6)


def test_fractal_box_counter_plot_dot_specimen_returns_negative_zero():
    shown_imps: list[ImagePlus] = []
    image_plus.show_listener = lambda imp: (shown_imps.append(imp), object())[-1]

    f, _imp, plane = fs._primed("dot", fs.DEFAULT_SIZES, True)
    assert f.find_margins(plane)
    for i, size in enumerate(fs.DEFAULT_SIZES):
        f.box_count_sums[i] = np.float32(np.log(float(f.count(size, plane))))
    d = f.plot()
    assert d == 0.0 and math.copysign(1.0, d) == -1.0
    p = shown_imps[0].get_property(plot_mod.PROPERTY_KEY)
    assert p.all_plot_objects[2].label == "D=-0.0000"


# ---------------------------------------------------------------------------
# 2. RGBStackMerge.merge_using_rgb_projection()
# ---------------------------------------------------------------------------

def test_merge_using_rgb_projection_rgb_and_composite_modes():
    # Front image (`RGBStackMerge.imp`) defines the temporary stack's w x h (`:406`).
    front = ImagePlus.from_array("front", np.zeros((2, 3), dtype=np.uint8))
    c1_rgb = ImagePlus.from_array(
        "c1", _pack([[(10, 20, 30), (100, 50, 10), (200, 0, 25)],
                     [(0, 80, 90), (40, 40, 40), (10, 250, 5)]]),
        image_type=COLOR_RGB,
    )
    # Channel 2 is grayscale 8-bit, promoted to RGB by `add_slice_processor` (`(v,v,v)`),
    # then MAX-projected per R/G/B channel against c1_rgb.
    c4_gray = ImagePlus.from_array(
        "c4", np.array([[50, 40, 150], [20, 120, 30]], dtype=np.uint8),
    )

    m = rgbm.RGBStackMerge()
    m.imp = front
    rgb_out = m.merge_using_rgb_projection([c1_rgb, None, None, c4_gray], False)
    assert rgb_out.title == "RGB"
    assert rgb_out.image_type == COLOR_RGB
    assert rgb_out.bit_depth() == 24
    assert rgb_out.dimensions() == (3, 2, 1, 1, 1)
    expected_rgb = _pack([
        [(50, 50, 50), (100, 50, 40), (200, 150, 150)],
        [(20, 80, 90), (120, 120, 120), (30, 250, 30)],
    ])
    np.testing.assert_array_equal(rgb_out.plane(), expected_rgb)

    comp_out = m.merge_using_rgb_projection([c1_rgb, None, None, c4_gray], True)
    assert comp_out.title == "Composite"
    assert comp_out.composite is True
    assert comp_out.display_mode == composite_image.COMPOSITE
    assert comp_out.dimensions() == (3, 2, 3, 1, 1)
    np.testing.assert_array_equal(
        comp_out.plane(c=1), np.array([[50, 100, 200], [20, 120, 30]], dtype=np.uint8))
    np.testing.assert_array_equal(
        comp_out.plane(c=2), np.array([[50, 50, 150], [80, 120, 250]], dtype=np.uint8))
    np.testing.assert_array_equal(
        comp_out.plane(c=3), np.array([[50, 40, 150], [90, 120, 30]], dtype=np.uint8))


def test_merge_using_rgb_projection_crops_or_pads_to_front_image_size():
    front = ImagePlus.from_array("front", np.zeros((2, 2), dtype=np.uint8))
    wider = ImagePlus.from_array(
        "wider", _pack([[(10, 20, 30), (40, 50, 60), (255, 255, 255)],
                        [(70, 80, 90), (1, 2, 3), (255, 255, 255)]]),
        image_type=COLOR_RGB,
    )
    m = rgbm.RGBStackMerge()
    m.imp = front
    out = m.merge_using_rgb_projection([wider, None, None, None], False)
    assert out.dimensions() == (2, 2, 1, 1, 1)
    np.testing.assert_array_equal(
        out.plane(), _pack([[(10, 20, 30), (40, 50, 60)], [(70, 80, 90), (1, 2, 3)]]))


# ---------------------------------------------------------------------------
# 3. ImageConverter: float32->8-bit calibrated, ColorProcessor, inverting LUT, RGBStackToRGB
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("specimen", ["f32", "f32r", "s16", "cal16", "stcal16"])
def test_image_converter_calibrated_32bit_to_8bit_matches_ij1_reference(specimen):
    row = next(r for r in cal.read_reference()
               if (r["group"], r["specimen"], r["calib"]) == ("ic", specimen, "1"))
    imp = cal.make_image(specimen)
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    ImageConverter(imp).convert_to_gray8()
    got = cal.cells(imp)
    got["scaling_out"] = "true"
    assert {k: got[k] for k in cal.COMPARED} == {k: row[k] for k in cal.COMPARED}
    assert imp.image_type == GRAY8
    assert imp.calibration.value_unit == "8-bit converted"


def test_convert_and_calibrate_stack_with_roi_still_refuses():
    # Batch 35 (`B35-1`) made `_stack_extremes` selection-aware via `stack_statistics(imp)`.
    imp = cal.make_image("stcal16")
    imp.roi = Roi(0, 0, 1, 1)
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    ImageConverter(imp).convert_to_gray8()
    assert imp.image_type == GRAY8


def test_image_converter_color_processor_arm_bakes_display_range():
    pal = _random_palette(seed=7)
    pixels = np.array([[0, 50, 125, 200, 255]], dtype=np.uint8)
    imp = ImagePlus.from_array("color8", pixels, image_type=COLOR_256)
    imp.color_model = Lut(pal)
    imp.luts = [Lut(pal)]
    imp.set_display_range(50.0, 200.0)

    # Expected: ramp(50, 200) -> palette[idx] -> unweighted RGB average + 0.5 truncated.
    argb = imp.display_argb()
    expected = type_converter.convert_rgb_to_byte(argb)

    ImageConverter(imp).convert_to_gray8()

    assert imp.image_type == GRAY8
    assert imp.display_range() == (0.0, 255.0)
    assert imp.color_model.palette.tolist() == lut_mod.grayscale().palette.tolist()
    np.testing.assert_array_equal(imp.plane(), expected)


def test_image_converter_inverting_lut_postlude_single_image_and_not_stack():
    base_gray = lut_mod.grayscale().palette.copy()
    prefs.set(prefs.USE_INVERTING_LUT, True)

    # 16-bit single image: converted to 8-bit, then both LUT and pixels inverted (`:51-54`).
    imp16 = ImagePlus.from_array("g16", np.array([[0, 100, 200]], dtype=np.uint16))
    imp16.set_display_range(0.0, 255.0)
    ImageConverter(imp16).convert_to_gray8()
    assert imp16.image_type == GRAY8
    assert imp16.is_inverted_lut() is True
    assert imp16.color_model.palette.tolist() == lut_mod.inverting().palette.tolist()
    np.testing.assert_array_equal(imp16.plane(), np.array([[255, 155, 55]], dtype=np.uint8))

    # Shared `grayscale()` helper was not mutated.
    assert lut_mod.grayscale().is_inverted() is False
    assert np.array_equal(lut_mod.grayscale().palette, base_gray)

    # Already-inverted 8-bit image must NOT be double-inverted (`!ip2.isInvertedLut()`).
    imp_inv = ImagePlus.from_array("inv8", np.array([[10, 20]], dtype=np.uint8))
    imp_inv.color_model = lut_mod.inverting()
    ImageConverter(imp_inv).convert_to_gray8()
    assert imp_inv.is_inverted_lut() is True
    np.testing.assert_array_equal(imp_inv.plane(), np.array([[10, 20]], dtype=np.uint8))

    # Stack delegates to StackConverter and returns before `:51-54` (`ImageConverter.java:25-28`).
    stack16 = ImagePlus.from_array(
        "st16", np.array([[[0, 100]], [[50, 200]]], dtype=np.uint16))
    stack16.set_display_range(0.0, 255.0)
    ImageConverter(stack16).convert_to_gray8()
    assert stack16.image_type == GRAY8
    assert stack16.is_inverted_lut() is False
    np.testing.assert_array_equal(
        stack16.planes.array[0, :, 0], np.array([[[0, 100]], [[50, 200]]], dtype=np.uint8))


def test_image_converter_rgb_stack_to_rgb_three_and_two_slices_and_inverted_lut():
    # 3-slice stack via Converter round-trip preserves ROI (`Converter.convert:50, 141-142`).
    rgb_in = _pack([[(10, 20, 30), (200, 150, 100)],
                    [(1, 2, 3), (255, 0, 128)]])
    imp = ImagePlus.from_array("rgb", rgb_in, image_type=COLOR_RGB)
    roi = Roi(0, 0, 1, 1)
    imp.roi = roi
    WindowManager.set_current_image(imp)
    Converter().run("RGB Stack")
    assert imp.stack_size() == 3
    assert imp.slice_labels == ["Red", "Green", "Blue"]

    Converter().run("RGB Color")
    assert imp.image_type == COLOR_RGB
    assert imp.bit_depth() == 24
    assert imp.stack_size() == 1
    assert imp.has_image_stack() is False
    assert imp.display_range() == (0.0, 255.0)
    assert imp.roi is roi
    np.testing.assert_array_equal(imp.plane(), rgb_in)

    # Direct 2-slice stack fills blue with zeros (`:294-297`) and clears ROI (`setImage`).
    two = ImagePlus.from_array(
        "two", np.stack([np.full((2, 2), 11, np.uint8), np.full((2, 2), 22, np.uint8)]))
    two.roi = Roi(0, 0, 1, 1)
    ImageConverter(two).convert_rgb_stack_to_rgb()
    assert two.image_type == COLOR_RGB
    assert two.roi is None
    np.testing.assert_array_equal(two.plane(), np.full((2, 2), 0xFF0B1600, dtype=np.uint32))

    # Inverted LUT stack calls `cp.invert()` (`:301-302`).
    inv_stack = ImagePlus.from_array(
        "inv3",
        np.stack([np.full((2, 2), 10, np.uint8),
                  np.full((2, 2), 20, np.uint8),
                  np.full((2, 2), 30, np.uint8)]),
    )
    inv_stack.color_model = lut_mod.inverting()
    ImageConverter(inv_stack).convert_rgb_stack_to_rgb()
    assert inv_stack.is_inverted_lut() is False
    np.testing.assert_array_equal(
        inv_stack.plane(),
        _pack([[(245, 235, 225), (245, 235, 225)],
               [(245, 235, 225), (245, 235, 225)]]),
    )


def test_image_converter_keeps_lab_and_hsb_refused():
    """`B30-2` wired `convert_to_lab`, `convert_hsb_to_rgb`, `convert_hsb32_to_rgb`, and
    `convert_lab_to_rgb` via `ColorSpaceConverter` and `ColorProcessor.set_hsb`."""
    rgb = ImagePlus.from_array("rgb", _pack([[(255, 0, 0)]]), image_type=COLOR_RGB)
    ImageConverter(rgb).convert_to_lab()
    lab = WindowManager.current_image
    assert lab is not rgb
    assert lab.stack_size() == 3 and lab.bit_depth() == 32
    ImageConverter(lab).convert_lab_to_rgb()
    assert lab.stack_size() == 1 and lab.bit_depth() == 24

    hsb = ImagePlus.from_array("hsb", np.full((3, 2, 2), 128, dtype=np.uint8))
    ImageConverter(hsb).convert_hsb_to_rgb()
    assert hsb.bit_depth() == 24

    hsb32 = ImagePlus.from_array("hsb32", np.full((3, 2, 2), 0.5, dtype=np.float32), image_type=GRAY32)
    ImageConverter(hsb32).convert_hsb32_to_rgb()
    assert hsb32.bit_depth() == 24


# ---------------------------------------------------------------------------
# 4. StackConverter: pseudocolor 8-bit, RGB/color 8-bit, float32->8-bit
# ---------------------------------------------------------------------------

def test_stack_converter_pseudocolor_8bit_stack_swaps_color_model_only():
    pal = _pseudocolor_palette()
    px = np.array([[[10, 20], [30, 40]], [[50, 60], [70, 80]]], dtype=np.uint8)
    imp = ImagePlus.from_array("pseudo", px, image_type=GRAY8)
    imp.color_model = Lut(pal)
    imp.luts = [Lut(pal)]
    assert imp.is_color_lut() and imp.is_pseudo_color_lut()

    StackConverter(imp).convert_to_gray8()

    assert imp.image_type == GRAY8
    assert imp.is_color_lut() is False
    assert imp.color_model.palette.tolist() == lut_mod.grayscale().palette.tolist()
    assert image_stack.stack_of(imp).palette.tolist() == lut_mod.grayscale().palette.tolist()
    np.testing.assert_array_equal(imp.planes.array[0, :, 0], px)


def test_stack_converter_plain_8bit_grayscale_stack_preserves_pixels_and_range():
    px = np.array([[[10, 200]], [[50, 120]]], dtype=np.uint8)
    imp = ImagePlus.from_array("gray8", px, image_type=GRAY8)
    imp.set_display_range(50.0, 200.0)
    imp.set_slice(2)

    StackConverter(imp).convert_to_gray8()

    assert imp.image_type == GRAY8
    assert imp.current_slice == 2
    assert imp.display_range() == (50.0, 200.0)
    np.testing.assert_array_equal(imp.planes.array[0, :, 0], px)


def test_stack_converter_rgb_and_color256_stacks_convert_via_convert_rgb_to_gray8():
    # RGB stack: unweighted (1/3, 1/3, 1/3) + 0.5 truncated.
    s1 = _pack([[(30, 60, 90), (255, 0, 0)]])
    s2 = _pack([[(0, 255, 0), (10, 20, 30)]])
    rgb_st = ImagePlus.from_array("rgb_st", np.stack([s1, s2]), image_type=COLOR_RGB)
    rgb_st.set_slice(2)

    StackConverter(rgb_st).convert_to_gray8()

    assert rgb_st.image_type == GRAY8
    assert rgb_st.current_slice == 2
    assert rgb_st.display_range() == (0.0, 255.0)
    assert rgb_st.color_model.palette.tolist() == lut_mod.grayscale().palette.tolist()
    np.testing.assert_array_equal(rgb_st.plane(z=1), np.array([[60, 85]], dtype=np.uint8))
    np.testing.assert_array_equal(rgb_st.plane(z=2), np.array([[85, 20]], dtype=np.uint8))

    # COLOR_256 stack with real colour palette bakes palette + display range per slice.
    pal = _random_palette(seed=13)
    idx_px = np.array([[[0, 100]], [[150, 255]]], dtype=np.uint8)
    c256 = ImagePlus.from_array("c256", idx_px, image_type=COLOR_256)
    c256.color_model = Lut(pal)
    c256.luts = [Lut(pal)]
    c256.set_display_range(50.0, 200.0)
    expected_s1 = type_converter.convert_rgb_to_byte(c256.display_argb())

    StackConverter(c256).convert_to_gray8()

    assert c256.image_type == GRAY8
    assert c256.display_range() == (0.0, 255.0)
    assert c256.is_color_lut() is False
    np.testing.assert_array_equal(c256.plane(z=1), expected_s1)


def test_stack_converter_float32_stack_to_8bit_scaled_unscaled_and_composite():
    # Plain 32-bit stack uses current slice's display range (`StackConverter.java:55-56, 70`).
    arr = np.array([[[0.0, 50.0], [100.0, 200.0]],
                    [[0.0, 25.0], [50.0, 100.0]]], dtype=np.float32)
    imp = ImagePlus.from_array("f32st", arr, image_type=GRAY32)
    imp.set_display_range(0.0, 100.0)
    imp.set_slice(2)

    StackConverter(imp).convert_to_gray8()

    assert imp.image_type == GRAY8
    assert imp.current_slice == 2
    assert imp.display_range() == (0.0, 255.0)
    # 0..100 scaled via FloatProcessor.create8BitImage (`float_processor.to_display`:
    # `255f / 100f` in float32 gives 127 for 50.0 and 255 clamped for 200.0).
    np.testing.assert_array_equal(
        imp.plane(z=1), np.array([[0, 127], [255, 255]], dtype=np.uint8))
    np.testing.assert_array_equal(
        imp.plane(z=2), np.array([[0, 64], [127, 255]], dtype=np.uint8))

    # Unscaled arm (`do_scaling=False`) uses `set_pixels_from_float` and resets range to 0..255.
    imp_unscaled = ImagePlus.from_array(
        "f32un", np.array([[[-5.0, 10.4], [200.6, 300.0]],
                           [[1.0, 2.0], [3.0, 4.0]]], dtype=np.float32),
        image_type=GRAY32,
    )
    imp_unscaled.set_display_range(0.0, 1000.0)
    prefs.set(prefs.DO_SCALING, False)
    StackConverter(imp_unscaled).convert_to_gray8()
    assert imp_unscaled.display_range() == (0.0, 255.0)
    np.testing.assert_array_equal(
        imp_unscaled.plane(z=1), np.array([[0, 10], [201, 255]], dtype=np.uint8))

    # Composite 32-bit stack scales each channel by its own LUT range and preserves LUT colors.
    prefs.set(prefs.DO_SCALING, True)
    comp_arr = np.zeros((1, 2, 2, 1, 2), dtype=np.float32)
    comp_arr[0, 0, 0] = [[0.0, 10.0]]
    comp_arr[0, 0, 1] = [[0.0, 100.0]]
    comp_arr[0, 1, 0] = [[5.0, 10.0]]
    comp_arr[0, 1, 1] = [[50.0, 100.0]]
    comp = ImagePlus.from_array("cmp32", comp_arr, image_type=GRAY32, composite=True)
    comp.luts[0].min, comp.luts[0].max = 0.0, 10.0
    comp.luts[1].min, comp.luts[1].max = 0.0, 100.0
    ch0_pal = comp.luts[0].palette.copy()

    StackConverter(comp).convert_to_gray8()

    assert comp.image_type == GRAY8
    assert comp.composite is True
    assert (comp.luts[0].min, comp.luts[0].max) == (0.0, 255.0)
    assert (comp.luts[1].min, comp.luts[1].max) == (0.0, 255.0)
    assert np.array_equal(comp.luts[0].palette, ch0_pal)
    np.testing.assert_array_equal(comp.plane(c=1, z=1), np.array([[0, 255]], dtype=np.uint8))
    np.testing.assert_array_equal(comp.plane(c=2, z=2), np.array([[127, 255]], dtype=np.uint8))


def test_stack_converter_keeps_hsb_and_median_cut_refused():
    """`B30-2` wired `convert_to_hsb_hyperstack`, `convert_to_hsb32_hyperstack`, and
    `convert_to_indexed_color` (retiring all remaining refusals in `stack_converter.py`)."""
    rgb_st = ImagePlus.from_array(
        "rgb_st", np.full((2, 2, 2), 0xFF010203, dtype=np.uint32), image_type=COLOR_RGB)
    StackConverter(rgb_st).convert_to_hsb_hyperstack()
    assert rgb_st.bit_depth() == 8 and rgb_st.n_channels == 3

    rgb_st2 = ImagePlus.from_array(
        "rgb_st2", np.full((2, 2, 2), 0xFF010203, dtype=np.uint32), image_type=COLOR_RGB)
    StackConverter(rgb_st2).convert_to_hsb32_hyperstack()
    assert rgb_st2.bit_depth() == 32 and rgb_st2.n_channels == 3

    rgb_st3 = ImagePlus.from_array(
        "rgb_st3", np.full((2, 2, 2), 0xFF010203, dtype=np.uint32), image_type=COLOR_RGB)
    StackConverter(rgb_st3).convert_to_indexed_color(16)
    assert rgb_st3.bit_depth() == 8 and rgb_st3.stack_size() == 2


# ---------------------------------------------------------------------------
# 5. Subprocess isolation check: PySide6 is never imported
# ---------------------------------------------------------------------------

def test_no_pyside6_imported_in_clean_process():
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    script = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import fractal_box_counter as fbc, image_plus, rgb_stack_merge as rgbm\n"
        "from pyfiji.ij1.image_converter import ImageConverter\n"
        "from pyfiji.ij1.stack_converter import StackConverter\n"
        "shown = []\n"
        "image_plus.show_listener = lambda imp: (shown.append(imp), object())[-1]\n"
        "f = fbc.FractalBoxCounter()\n"
        "arr = np.zeros((16, 16), np.uint8); arr[2:14, 2:14] = 255\n"
        "imp = image_plus.ImagePlus.from_array('b', arr)\n"
        "f.setup('', imp)\n"
        "f.box_sizes = [2, 4, 8]; f.box_count_sums = np.zeros(3, np.float32)\n"
        "f.max_box_size = 8; f.counts = np.zeros(65, np.int32); f.foreground = 255\n"
        "f.do_box_counts(imp.processor())\n"
        "m = rgbm.RGBStackMerge()\n"
        "m.imp = image_plus.ImagePlus.from_array('f', np.zeros((4, 4), np.uint8))\n"
        "rgb = image_plus.ImagePlus.from_array('r', np.full((4, 4), 0xFF102030, np.uint32), image_type=image_plus.COLOR_RGB)\n"
        "m.merge_using_rgb_projection([rgb, None, None, m.imp], True)\n"
        "st = image_plus.ImagePlus.from_array('st', np.ones((2, 4, 4), np.float32))\n"
        "StackConverter(st).convert_to_gray8()\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], env=env, check=True)
