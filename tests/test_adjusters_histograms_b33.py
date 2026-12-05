"""Brief b33-1: ThresholdAdjuster, ContrastAdjuster, HistogramPlot, and HistogramWindow.

Covers every retired refusal arm and verifies all AST/dict invariants stay intact:
- ThresholdAdjuster: 17 AutoThresholder methods, Stack histogram (regular, hyperstack via
  ChannelSplitter, signed 16-bit +32768), and 32-bit Apply ("Convert to Mask" / "Set to NaN").
- ColorProcessor + ContrastAdjuster: RGB caSnapshot/snapshot/reset/applyTableChannels/
  setMinAndMax, RGB B&C & Color Balance, RGB single & stack Apply, multi-slice 8-bit/16-bit
  stack Apply, virtual-stack guard, and CompositeImage allChannels + propagate.
- HistogramPlot + HistogramWindow: limit (NO_LUT_UPDATE), composite channel LUT vs white stack
  LUT, unscaled color bar, all 6 RGB histogram modes + RGB cycling (including INTENSITY2
  weighting isolation), and Log button replot.
"""
from __future__ import annotations

import ast
import math
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pyfiji.ij1 import (
    analyzer,
    auto_thresholder,
    calibration,
    color_processor,
    composite_image,
    contrast_adjuster,
    generic_dialog,
    histogram_plot,
    histogram_window,
    image_processor,
    image_statistics,
    lut,
    prefs,
    recorder,
    threshold_adjuster,
    thresholder,
    yes_no_cancel_dialog,
)
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY16,
    GRAY32,
    GRAY8,
    NO_THRESHOLD,
    ImagePlus,
)
from pyfiji.ij1.measurements import AREA, LIMIT, MEAN, MIN_MAX, MODE
from pyfiji.ij1.roi import Roi
from pyfiji.ui.contrast_adjuster import ContrastAdjusterWindow
from pyfiji.ui.threshold_adjuster import ThresholdAdjusterWindow


def _clean_wm():
    WindowManager.reset()


def _set_checked(box, state: bool) -> None:
    blocked = box.blockSignals(True)
    box.setChecked(state)
    box.blockSignals(blocked)


def _set_text(combo, text: str) -> None:
    blocked = combo.blockSignals(True)
    combo.setCurrentText(text)
    combo.blockSignals(blocked)


def _close_window(win) -> None:
    win.close()
    if hasattr(win, "_thread") and win._thread.is_alive():
        win._thread.join(5)
        assert not win._thread.is_alive()


@pytest.fixture(autouse=True)
def _restore_b33_1_state():
    saved_method = threshold_adjuster.method
    saved_mode = threshold_adjuster.mode
    saved_thresholder = (thresholder._static_method, thresholder._static_background)
    saved_meas = analyzer.get_measurements()
    saved_rec_macros = recorder.record_in_macros
    saved_hist_listener = histogram_window.show_listener
    saved_ync_listener = yes_no_cancel_dialog.show_listener
    saved_gd_listener = generic_dialog.show_listener
    try:
        yield
    finally:
        if threshold_adjuster.instance is not None:
            _close_window(threshold_adjuster.instance)
        if contrast_adjuster.instance is not None:
            _close_window(contrast_adjuster.instance)
        threshold_adjuster.instance = None
        contrast_adjuster.instance = None
        threshold_adjuster.method = saved_method
        threshold_adjuster.mode = saved_mode
        (thresholder._static_method, thresholder._static_background) = saved_thresholder
        analyzer.set_measurements(saved_meas)
        recorder.record_in_macros = saved_rec_macros
        histogram_window.show_listener = saved_hist_listener
        yes_no_cancel_dialog.show_listener = saved_ync_listener
        generic_dialog.show_listener = saved_gd_listener
        WindowManager.reset()
        prefs.reset()


def _bimodal_uint8_plane() -> np.ndarray:
    """Deterministic bimodal 8-bit plane matching two smooth Gaussian peaks at 60 and 190."""
    hist = [
        max(1, int(round(
            100 * math.exp(-0.5 * ((i - 60) / 15.0) ** 2)
            + 100 * math.exp(-0.5 * ((i - 190) / 15.0) ** 2)
        )))
        for i in range(256)
    ]
    flat = np.repeat(np.arange(256, dtype=np.uint8), hist)
    side = int(math.ceil(math.sqrt(flat.size)))
    pad = side * side - flat.size
    if pad:
        flat = np.concatenate([flat, np.full(pad, 60, dtype=np.uint8)])
    return flat.reshape(side, side)


# ---------------------------------------------------------------------------
# 1. Refusal retirement & AST checks
# ---------------------------------------------------------------------------

NO_NOT_TRANSCRIBED_RAISE_FILES = [
    SRC / "pyfiji" / "ij1" / "threshold_adjuster.py",
    SRC / "pyfiji" / "ij1" / "contrast_adjuster.py",
    SRC / "pyfiji" / "ui" / "threshold_adjuster.py",
    SRC / "pyfiji" / "ui" / "contrast_adjuster.py",
    SRC / "pyfiji" / "ij1" / "histogram_plot.py",
]


@pytest.mark.parametrize("path", NO_NOT_TRANSCRIBED_RAISE_FILES)
def test_zero_not_transcribed_raises_and_no_refuse(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc
            name = (
                exc.func.id
                if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name)
                else (exc.id if isinstance(exc, ast.Name) else None)
            )
            assert name != "NotTranscribed", f"Unexpected raise NotTranscribed in {path}:{node.lineno}"
        if isinstance(node, ast.FunctionDef):
            assert node.name != "_refuse", f"Dead _refuse helper left in {path}:{node.lineno}"


def test_not_transcribed_registries_cleared_except_copy_live():
    assert threshold_adjuster.NOT_TRANSCRIBED == {}
    assert contrast_adjuster.NOT_TRANSCRIBED == {}
    assert histogram_plot.NOT_TRANSCRIBED == {}
    assert set(histogram_window.NOT_TRANSCRIBED) == {"copy", "live"}


# ---------------------------------------------------------------------------
# 2. ThresholdAdjuster: 17 methods, Stack histogram, 32-bit Set to NaN
# ---------------------------------------------------------------------------


def test_threshold_adjuster_runs_all_17_methods(app):
    _clean_wm()
    plane = _bimodal_uint8_plane()
    hist = np.bincount(plane.ravel(), minlength=256).tolist()
    imp = ImagePlus("bimodal", plane)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    win = ThresholdAdjusterWindow()
    try:
        _set_checked(win.dark_background, True)
        for idx, method in enumerate(auto_thresholder.METHODS):
            win.worker_idle.clear()
            _set_text(win.method_choice, method)
            win._item_state_changed("method")
            assert win.worker_idle.wait(5)
            expected = auto_thresholder.get_threshold(method, hist, subtract_one=True)
            assert imp.min_threshold != NO_THRESHOLD
            assert imp.min_threshold == expected + 1
            assert imp.max_threshold == 255
        # Light background on Otsu keeps 0..expected
        _set_checked(win.dark_background, False)
        win.worker_idle.clear()
        _set_text(win.method_choice, "Otsu")
        win._item_state_changed("method")
        assert win.worker_idle.wait(5)
        expected_otsu = auto_thresholder.get_threshold("Otsu", hist, subtract_one=True)
        assert imp.min_threshold == 0
        assert imp.max_threshold == expected_otsu
    finally:
        _close_window(win)
        _clean_wm()


def test_threshold_stack_histogram_regular_stack_and_hyperstack(app):
    _clean_wm()
    # Slice 1 covers 10..60; slice 2 covers 180..230 so stack Otsu moves above slice 1's range
    s1 = np.linspace(10, 60, 256, dtype=np.uint8).reshape(16, 16)
    s2 = np.linspace(180, 230, 256, dtype=np.uint8).reshape(16, 16)
    stack = np.stack([s1, s2], axis=0)
    imp = ImagePlus("two-slice", stack)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    win = ThresholdAdjusterWindow()
    try:
        # Without stack histogram: slice 1 histogram only (min <= 60)
        _set_checked(win.stack_histogram, False)
        _set_checked(win.dark_background, True)
        win.worker_idle.clear()
        _set_text(win.method_choice, "Otsu")
        win._item_state_changed("method")
        assert win.worker_idle.wait(5)
        single_min = imp.min_threshold
        assert 10 <= single_min <= 60

        # With stack histogram: uses both slices so threshold splits ~60 from ~180
        _set_checked(win.stack_histogram, True)
        win.worker_idle.clear()
        win._item_state_changed("stack_histogram")
        assert win.worker_idle.wait(5)
        stack_min = imp.min_threshold
        assert 60 <= stack_min <= 185

        # Hyperstack 2C x 2Z x 1T: channel 1 matches stack_min above, channel 2 is flat 120
        ch2_z1 = np.full((16, 16), 120, dtype=np.uint8)
        ch2_z2 = np.full((16, 16), 120, dtype=np.uint8)
        hs_arr = np.zeros((1, 2, 2, 16, 16), dtype=np.uint8)
        hs_arr[0, 0, 0] = s1
        hs_arr[0, 1, 0] = s2
        hs_arr[0, 0, 1] = ch2_z1
        hs_arr[0, 1, 1] = ch2_z2
        hs = ImagePlus("hyper", hs_arr)
        hs.set_dimensions(2, 2, 1)
        hs.set_position(1, 1, 1)
        assert hs.is_hyperstack()
        WindowManager.add_image(hs)
        WindowManager.set_current_image(hs)

        win.setup_image(hs, False)
        win.worker_idle.clear()
        win._action_performed("Auto")
        assert win.worker_idle.wait(5)
        # ChannelSplitter isolated channel 1, so ch2's 120s did not affect channel 1 threshold
        assert hs.min_threshold == stack_min
    finally:
        _close_window(win)
        _clean_wm()


def test_threshold_stack_histogram_signed_16bit(app):
    _clean_wm()
    s1 = np.full((16, 16), 32000, dtype=np.uint16)  # signed -768
    s2 = np.full((16, 16), 33500, dtype=np.uint16)  # signed +732
    cal = calibration.Calibration()
    cal.set_signed_16bit()
    imp = ImagePlus("signed16", np.stack([s1, s2], axis=0), image_type=GRAY16, calibration=cal)
    assert imp.get_local_calibration().is_signed_16bit()
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    win = ThresholdAdjusterWindow()
    try:
        _set_checked(win.stack_histogram, True)
        _set_checked(win.dark_background, True)
        _set_text(win.method_choice, "Otsu")
        win.worker_idle.clear()
        win._item_state_changed("method")
        assert win.worker_idle.wait(5)
        # ThresholdPlot.set_histogram shifts signed-16bit StackStatistics by +32768
        win.plot.image_id2 = 0
        win.plot.set_histogram(imp, True, False)
        lo, hi = imp.display_range()
        assert lo < 32768 < hi
        assert win.plot.stack_min == 32000.0
        assert win.plot.stack_max == 33500.0
        win._auto_set_levels(imp)
        assert imp.min_threshold != NO_THRESHOLD
    finally:
        _close_window(win)
        _clean_wm()


def test_threshold_32bit_apply_nan_mask_cancel(app):
    _clean_wm()
    base = np.array(
        [[0.1, 0.2, 0.7, 0.9], [0.3, 0.5, 0.8, 1.0]] * 2,
        dtype=np.float32,
    )

    saved_ync = yes_no_cancel_dialog.show_listener
    win = ThresholdAdjusterWindow()
    try:
        # 1. "Set to NaN" (No button -> yes_pressed=False, cancel_pressed=False)
        imp_nan = ImagePlus("f32-nan", base.copy(), image_type=GRAY32)
        imp_nan.set_threshold(0.4, 1.0, image_processor.RED_LUT)
        WindowManager.add_image(imp_nan)
        WindowManager.set_current_image(imp_nan)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("no")
        win._apply(imp_nan)
        px_nan = imp_nan.plane()
        assert imp_nan.bit_depth() == 32
        assert np.all(np.isnan(px_nan[base < 0.4]))
        assert np.allclose(px_nan[base >= 0.4], base[base >= 0.4])
        assert recorder.record_in_macros is False

        # 2. "Convert to Mask" (Yes button -> yes_pressed=True)
        imp_mask = ImagePlus("f32-mask", base.copy(), image_type=GRAY32)
        imp_mask.set_threshold(0.4, 1.0, image_processor.RED_LUT)
        WindowManager.set_current_image(imp_mask)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("yes")
        win._apply(imp_mask)
        assert imp_mask.bit_depth() == 8
        assert set(np.unique(imp_mask.plane()).tolist()).issubset({0, 255})

        # 3. "Cancel"
        imp_cancel = ImagePlus("f32-cancel", base.copy(), image_type=GRAY32)
        imp_cancel.set_threshold(0.4, 1.0, image_processor.RED_LUT)
        WindowManager.set_current_image(imp_cancel)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("cancel")
        win._apply(imp_cancel)
        assert imp_cancel.bit_depth() == 32
        assert not np.any(np.isnan(imp_cancel.plane()))
        assert np.allclose(imp_cancel.plane(), base)
    finally:
        yes_no_cancel_dialog.show_listener = saved_ync
        recorder.record_in_macros = False
        _close_window(win)
        _clean_wm()


# ---------------------------------------------------------------------------
# 3. ColorProcessor + ContrastAdjuster: RGB, Stack Apply, Composite Propagate
# ---------------------------------------------------------------------------


def _pack_rgb(r: np.ndarray, g: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (
        np.uint32(0xFF000000)
        | (r.astype(np.uint32) << 16)
        | (g.astype(np.uint32) << 8)
        | b.astype(np.uint32)
    )


def _rgb_plane(green: int = 120) -> np.ndarray:
    r = np.full((8, 8), 60, dtype=np.uint8)
    g = np.full((8, 8), green, dtype=np.uint8)
    b = np.full((8, 8), 180, dtype=np.uint8)
    r[:4, :4] = 100
    b[4:, 4:] = 220
    return _pack_rgb(r, g, b)


def test_color_processor_snapshot_reset_and_channels():
    arr = _rgb_plane()
    imp = ImagePlus("rgb-cp", arr.copy(), image_type=COLOR_RGB)
    snap = color_processor.snapshot(imp)
    assert np.array_equal(snap, arr)
    assert color_processor.ca_snapshot(imp) is False
    assert color_processor.ca_snapshot(imp, True) is True
    assert color_processor.ca_snapshot(imp) is True

    # Stretch only red channel (channels=4): [60, 100] -> [0, 255]
    color_processor.set_min_and_max(imp, 60.0, 100.0, channels=4)
    after = imp.plane()
    assert np.array_equal((after >> 8) & 0xFF, (arr >> 8) & 0xFF)
    assert np.array_equal(after & 0xFF, arr & 0xFF)
    assert int((after[0, 0] >> 16) & 0xFF) == 255
    assert int((after[5, 5] >> 16) & 0xFF) == 0

    # reset restores original RGB pixels
    color_processor.reset(imp)
    assert np.array_equal(imp.plane(), arr)


def test_contrast_adjuster_rgb_interactive_balance_and_apply(app, monkeypatch):
    _clean_wm()
    arr = _rgb_plane()
    imp = ImagePlus("rgb-bc", arr.copy(), image_type=COLOR_RGB)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    win = ContrastAdjusterWindow("")
    try:
        win.setup()
        assert win.rgb_image is True
        win._set_min_and_max(imp, 60.0, 180.0)
        assert not np.array_equal(imp.plane(), arr)
        px_50 = int(imp.plane()[5, 0])
        assert ((px_50 >> 16) & 0xFF) == 0
        assert (px_50 & 0xFF) == 255

        # Reset restores RGB snapshot
        win._reset(imp)
        assert np.array_equal(imp.plane(), arr)

        # Slider stretch then Apply commits permanently (subsequent reset reads new snapshot)
        win._set_min_and_max(imp, 60.0, 180.0)
        committed = imp.plane().copy()
        win._apply(imp)
        assert np.array_equal(imp.plane(), committed)
        win._reset(imp)
        assert np.array_equal(imp.plane(), committed)

        # Reset back to raw arr, then Auto measures ROI stats, stretches whole plane, preserves ROI
        win._reset(imp)
        roi = Roi(0, 0, 2, 2)
        imp.set_roi(roi)
        win._auto_adjust(imp)
        assert imp.roi is roi
        assert not np.array_equal(imp.plane()[6:, 6:], arr[6:, 6:])
    finally:
        _close_window(win)
        _clean_wm()

    # Color Balance channel-specific Apply on 2-slice RGB stack
    _clean_wm()
    s1 = _rgb_plane()
    s2 = _rgb_plane(green=200)
    rgb_stack = ImagePlus("rgb-stack", np.stack([s1, s2], axis=0), image_type=COLOR_RGB)
    WindowManager.add_image(rgb_stack)
    WindowManager.set_current_image(rgb_stack)

    monkeypatch.setattr(IJ, "show_message_with_cancel", lambda title, msg: True)
    bal = ContrastAdjusterWindow("balance")
    try:
        bal.setup()
        _set_text(bal.choice, "Red")
        bal.worker_idle.clear()
        bal._item_state_changed(bal.choice.currentIndex())
        if not bal.worker_idle.wait(1):
            with bal._wake:
                bal._wake.notify()
            assert bal.worker_idle.wait(5)
        assert bal.channels == 4
        bal._plot_histogram(rgb_stack)
        bal._set_min_and_max(rgb_stack, 60.0, 100.0)
        bal._apply(rgb_stack)
        # Slice 2 red channel must also have been mapped (60->0, 100->255), green preserved
        s2_after = rgb_stack.planes.plane(0, 1, 0)
        assert int((s2_after[0, 0] >> 16) & 0xFF) == 255
        assert int((s2_after[5, 5] >> 16) & 0xFF) == 0
        assert np.all(((s2_after >> 8) & 0xFF) == 200)
    finally:
        _close_window(bal)
        _clean_wm()


def test_contrast_adjuster_multislice_stack_apply_and_virtual_guard(app, monkeypatch):
    _clean_wm()
    s1 = np.full((8, 8), 50, dtype=np.uint8)
    s2 = np.full((8, 8), 125, dtype=np.uint8)
    s3 = np.full((8, 8), 200, dtype=np.uint8)
    base = np.stack([s1, s2, s3], axis=0)

    saved_ync = yes_no_cancel_dialog.show_listener
    monkeypatch.setattr(IJ, "show_message_with_cancel", lambda title, msg: True)
    win = ContrastAdjusterWindow("")
    try:
        win.setup()

        # Yes -> apply LUT table across all 3 slices
        imp_all = ImagePlus("s-all", base.copy())
        WindowManager.add_image(imp_all)
        WindowManager.set_current_image(imp_all)
        win.setup()
        win._set_min_and_max(imp_all, 50.0, 200.0)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("yes")
        win._apply(imp_all)
        assert np.all(imp_all.planes.plane(0, 0, 0) == 0)
        assert np.all(imp_all.planes.plane(0, 2, 0) == 255)
        assert 120 <= int(imp_all.planes.plane(0, 1, 0)[0, 0]) <= 135

        # No -> apply LUT table only to current slice (slice 1)
        imp_one = ImagePlus("s-one", base.copy())
        WindowManager.set_current_image(imp_one)
        win.setup()
        win._set_min_and_max(imp_one, 50.0, 200.0)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("no")
        win._apply(imp_one)
        assert np.all(imp_one.planes.plane(0, 0, 0) == 0)
        assert np.all(imp_one.planes.plane(0, 1, 0) == 125)
        assert np.all(imp_one.planes.plane(0, 2, 0) == 200)

        # Cancel -> leaves all slices unchanged
        imp_cancel = ImagePlus("s-cancel", base.copy())
        WindowManager.set_current_image(imp_cancel)
        win.setup()
        win._set_min_and_max(imp_cancel, 50.0, 200.0)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("cancel")
        win._apply(imp_cancel)
        assert all(np.array_equal(imp_cancel.planes.plane(0, i, 0), base[i]) for i in range(3))

        # Virtual stack guard -> IJ.error and no slice modification
        imp_virt = ImagePlus("s-virt", base.copy())
        imp_virt.planes.is_virtual = lambda: True  # type: ignore[method-assign]
        WindowManager.set_current_image(imp_virt)
        win.setup()
        win._set_min_and_max(imp_virt, 50.0, 200.0)
        yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("yes")
        _ = IJ.get_error_message()
        win._apply(imp_virt)
        assert "virtual" in (IJ.get_error_message() or "").lower()
        assert all(np.array_equal(imp_virt.planes.plane(0, i, 0), base[i]) for i in range(3))
    finally:
        yes_no_cancel_dialog.show_listener = saved_ync
        _close_window(win)
        _clean_wm()


def _color_lut(channel_idx: int) -> lut.Lut:
    ramp = np.arange(256, dtype=np.uint8)
    pal = np.zeros((256, 3), dtype=np.uint8)
    pal[:, channel_idx] = ramp
    return lut.Lut(palette=pal)


def test_contrast_adjuster_composite_all_channels_and_propagate(app, monkeypatch):
    _clean_wm()
    # Build two 2-channel CompositeImages
    arr1 = np.zeros((1, 1, 2, 8, 8), dtype=np.uint8)
    arr1[0, 0, 0] = 40
    arr1[0, 0, 1] = 180
    base1 = ImagePlus("comp1", arr1)
    base1.set_dimensions(2, 1, 1)
    c1 = composite_image.wrap(base1, mode=composite_image.COLOR)
    composite_image.set_channel_lut(c1, _color_lut(0), 1)
    composite_image.set_channel_lut(c1, _color_lut(1), 2)

    arr2 = np.zeros((1, 1, 2, 8, 8), dtype=np.uint8)
    arr2[0, 0, 0] = 10
    arr2[0, 0, 1] = 220
    base2 = ImagePlus("comp2", arr2)
    base2.set_dimensions(2, 1, 1)
    c2 = composite_image.wrap(base2, mode=composite_image.COLOR)

    WindowManager.add_image(c1)
    WindowManager.add_image(c2)
    WindowManager.set_current_image(c1)

    saved_gd = generic_dialog.show_listener
    monkeypatch.setattr(
        generic_dialog.GenericDialog, "layout", lambda self, measure=None: (300, 200)
    )
    win = ContrastAdjusterWindow("")
    try:
        win.setup()

        def _drive_set_dialog(gd):
            gd.get_numeric_fields()[0].text = "30"
            gd.get_numeric_fields()[1].text = "190"
            gd.get_checkboxes()[1].state = True

        generic_dialog.show_listener = _drive_set_dialog
        win._set_display_range(c1)

        # Both channels of c1 received (30, 190) AND preserved their custom LUT palettes
        c1_l0 = composite_image.get_channel_lut(c1, 1)
        c1_l1 = composite_image.get_channel_lut(c1, 2)
        assert (c1_l0.min, c1_l0.max) == (30.0, 190.0)
        assert (c1_l1.min, c1_l1.max) == (30.0, 190.0)
        assert int(c1_l0.palette[255, 0]) == 255 and int(c1_l0.palette[255, 1]) == 0
        assert int(c1_l1.palette[255, 1]) == 255 and int(c1_l1.palette[255, 0]) == 0

        # Propagate LUTs across open CompositeImages
        contrast_adjuster.propagate(c1)
        c2_l0 = composite_image.get_channel_lut(c2, 1)
        c2_l1 = composite_image.get_channel_lut(c2, 2)
        assert (c2_l0.min, c2_l0.max) == (30.0, 190.0)
        assert (c2_l1.min, c2_l1.max) == (30.0, 190.0)
        assert int(c2_l0.palette[255, 0]) == 255 and int(c2_l1.palette[255, 1]) == 255
    finally:
        generic_dialog.show_listener = saved_gd
        _close_window(win)
        _clean_wm()


# ---------------------------------------------------------------------------
# 4. HistogramPlot + HistogramWindow: limit, composite, unscaled, RGB, Log
# ---------------------------------------------------------------------------


def test_histogram_limit_and_no_lut_update(app):
    _clean_wm()
    plane = np.concatenate(
        [np.full((8, 16), 30, dtype=np.uint8), np.full((8, 16), 210, dtype=np.uint8)],
        axis=0,
    )
    imp = ImagePlus("thresh-hist", plane)

    saved_meas = analyzer.get_measurements()
    saved_listener = histogram_window.show_listener
    try:
        analyzer.set_measurements(AREA + MEAN + MODE + MIN_MAX + LIMIT)
        histogram_window.show_listener = lambda win: None

        # Visible threshold (RED_LUT) limits stats to [180..255]
        imp.set_threshold(180.0, 255.0, image_processor.RED_LUT)
        hp_lim = histogram_plot.HistogramPlot()
        hp_lim.draw(imp, 256, 0.0, 0.0)
        assert hp_lim.stats.area == 128
        assert math.isclose(hp_lim.stats.mean, 210.0, rel_tol=1e-5)

        # Invisible threshold (NO_LUT_UPDATE) ignores LIMIT and measures whole image
        imp.set_threshold(180.0, 255.0, image_processor.NO_LUT_UPDATE)
        hp_nolim = histogram_plot.HistogramPlot()
        hp_nolim.draw(imp, 256, 0.0, 0.0)
        assert hp_nolim.stats.area == 256
        assert math.isclose(hp_nolim.stats.mean, 120.0, rel_tol=1e-5)

        # Also HistogramWindow unthresholded image ignores LIMIT
        imp_none = ImagePlus("unthresh", plane)
        assert not histogram_window._is_threshold(imp_none)
        hw = histogram_window.HistogramWindow.of_image(imp_none)
        assert hw.stats.area == 256
    finally:
        analyzer.set_measurements(saved_meas)
        histogram_window.show_listener = saved_listener
        _clean_wm()


def test_histogram_composite_unscaled_rgb_cycling_and_log(app):
    _clean_wm()
    saved_listener = histogram_window.show_listener
    try:
        histogram_window.show_listener = lambda win: None

        # 1. Composite single-slice uses channel LUT; stack histogram uses white LUT
        arr_comp = np.zeros((1, 2, 2, 8, 8), dtype=np.uint8)
        arr_comp[0, :, 0] = 90
        arr_comp[0, :, 1] = 170
        base_c = ImagePlus("comp-hist", arr_comp)
        base_c.set_dimensions(2, 2, 1)
        comp = composite_image.wrap(base_c, mode=composite_image.COLOR)
        composite_image.set_channel_lut(comp, _color_lut(1), 1)
        composite_image.set_channel_lut(comp, _color_lut(2), 2)
        comp.set_position(1, 1, 1)

        hp_single = histogram_plot.HistogramPlot()
        hp_single.draw(comp, 256, 0.0, 0.0)
        px_s = hp_single.plane()
        # Sample color bar inside plot frame:
        # green channel LUT has green > red and green > blue at right side of color bar
        bar_y = histogram_plot.YMARGIN + histogram_plot.HIST_HEIGHT + 10
        right_x = histogram_plot.XMARGIN + 220
        val_s = int(px_s[bar_y, right_x])
        r_s, g_s, b_s = (val_s >> 16) & 0xFF, (val_s >> 8) & 0xFF, val_s & 0xFF
        assert g_s > r_s and g_s > b_s

        # Stack histogram (via StackStatistics, as ij.plugin.Histogram passes to draw_stats) uses white LUT
        hp_stack = histogram_plot.HistogramPlot()
        hp_stack.stack_histogram = True
        stack_stats = image_statistics.stack_statistics(comp)
        hp_stack.draw_stats(comp, stack_stats)
        px_st = hp_stack.plane()
        val_st = int(px_st[bar_y, right_x])
        r_st, g_st, b_st = (val_st >> 16) & 0xFF, (val_st >> 8) & 0xFF, val_st & 0xFF
        assert r_st == g_st == b_st

        # 2. Unscaled color bar (imp is None / standalone stats)
        hp_unscaled = histogram_plot.HistogramPlot()
        hp_unscaled.plot_lut = _color_lut(0)
        stats_u = ImagePlus("tmp", np.arange(256, dtype=np.uint8).reshape(16, 16)).get_statistics(
            AREA + MEAN + MODE + MIN_MAX, 256, 0.0, 256.0
        )
        hp_unscaled.draw_stats(None, stats_u)
        assert hp_unscaled.plane().dtype == np.uint32

        # 3. RGB HistogramWindow: INTENSITY1 -> INTENSITY2 -> RGB -> RED -> GREEN -> BLUE -> INTENSITY1
        # Pure green pixel: unweighted mean = 255/3 = 85; weighted (0.299,0.587,0.114) = 0.587*255 = 149.685
        rgb_arr = np.full((8, 8), 0xFF00FF00, dtype=np.uint32)
        imp_rgb = ImagePlus("rgb-hw", rgb_arr, image_type=COLOR_RGB)
        WindowManager.add_image(imp_rgb)
        saved_w = color_processor.weighting_factors()
        hw = histogram_window.HistogramWindow.of_image(imp_rgb)
        assert hw.rgb_mode == histogram_plot.INTENSITY1
        assert math.isclose(hw.stats.mean, 85.0, abs_tol=1.0)

        modes_seen = [hw.rgb_mode]
        for _ in range(6):
            hw.action_performed("RGB")
            modes_seen.append(hw.rgb_mode)
            if hw.rgb_mode == histogram_plot.INTENSITY2:
                # Weighted green intensity is ~150 and global weights are restored afterward
                assert math.isclose(hw.stats.mean, 149.685, abs_tol=1.5)
                assert color_processor.weighting_factors() == saved_w
            elif hw.rgb_mode == histogram_plot.GREEN:
                assert math.isclose(hw.stats.mean, 255.0, abs_tol=1e-4)
            elif hw.rgb_mode in (histogram_plot.RED, histogram_plot.BLUE):
                assert math.isclose(hw.stats.mean, 0.0, abs_tol=1e-4)
        assert modes_seen == [
            histogram_plot.INTENSITY1,
            histogram_plot.INTENSITY2,
            histogram_plot.RGB,
            histogram_plot.RED,
            histogram_plot.GREEN,
            histogram_plot.BLUE,
            histogram_plot.INTENSITY1,
        ]

        # 4. Log button toggles log_scale and replots canvas pixels on multi-bar histogram
        log_arr = np.concatenate(
            [np.full((7, 8), 50, dtype=np.uint8), np.full((1, 8), 200, dtype=np.uint8)],
            axis=0,
        )
        imp_log = ImagePlus("log-hw", log_arr)
        WindowManager.add_image(imp_log)
        hw_log = histogram_window.HistogramWindow.of_image(imp_log)
        linear_px = hw_log.imp.plane().copy()
        hw_log.action_performed("Log")
        assert hw_log.log_scale is True
        assert not np.array_equal(hw_log.imp.plane(), linear_px)
        hw_log.action_performed("Log")
        assert hw_log.log_scale is False
        assert np.array_equal(hw_log.imp.plane(), linear_px)
    finally:
        histogram_window.show_listener = saved_listener
        _clean_wm()
