"""Tests for the cleanroom Layer-B `pyfiji.ext.auto_threshold` command (`Auto Threshold`)."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ext import auto_threshold
from pyfiji.ij1 import auto_thresholder, executer, macro, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager


def _bimodal_image(title: str = "blobs.tif") -> ImagePlus:
    """Create a deterministic 64x64 8-bit bimodal image with bright objects on dark bg."""
    y, x = np.mgrid[0:64, 0:64]
    c1 = np.exp(-((x - 20) ** 2 + (y - 20) ** 2) / (2 * 6.0 ** 2))
    c2 = np.exp(-((x - 44) ** 2 + (y - 44) ** 2) / (2 * 7.0 ** 2))
    arr = np.clip(25.0 + 190.0 * (c1 + c2), 0, 255).astype(np.uint8)
    imp = ImagePlus(title, arr)
    WindowManager.set_current_image(imp)
    return imp


@pytest.fixture(autouse=True)
def _clean_state():
    from pyfiji.ij1 import threshold_adjuster

    saved_cmd = executer.COMMANDS.get("Auto Threshold")
    saved_derived = executer.DERIVED_FROM.get("Auto Threshold")
    saved_ta_method = threshold_adjuster.method
    WindowManager.reset()
    IJ.logs.clear()
    macro.reset()
    yield
    threshold_adjuster.method = saved_ta_method
    WindowManager.reset()
    IJ.logs.clear()
    macro.reset()
    if saved_cmd is None:
        executer.COMMANDS.pop("Auto Threshold", None)
    else:
        executer.COMMANDS["Auto Threshold"] = saved_cmd
    if saved_derived is None:
        executer.DERIVED_FROM.pop("Auto Threshold", None)
    else:
        executer.DERIVED_FROM["Auto Threshold"] = saved_derived


def test_methods_choice_list_has_try_all_plus_seventeen_methods():
    """`auto_threshold.METHODS` begins with `'Try all'` followed by the 17 IJ1 methods."""
    assert auto_threshold.METHODS[0] == "Try all"
    assert auto_threshold.METHODS[1:] == auto_thresholder.METHODS
    assert len(auto_threshold.METHODS) == 18


def test_install_overrides_derived_refusal_and_registers_command():
    """`auto_threshold.install()` removes any `DERIVED_FROM` refusal and registers
    `AutoThreshold` in `executer.COMMANDS`."""
    executer.DERIVED_FROM["Auto Threshold"] = "fiji.threshold.Auto_Threshold"
    executer.register("Auto Threshold", executer.NotIj1, ("fiji.threshold.Auto_Threshold", None))
    auto_threshold.install()
    assert "Auto Threshold" not in executer.DERIVED_FROM
    assert executer.COMMANDS["Auto Threshold"] == (auto_threshold.AutoThreshold, "")


def test_macro_otsu_white_sets_threshold_and_binarizes_foreground():
    """Running `Auto Threshold` with `'method=Otsu white'` sets the threshold and produces
    a 0/255 binary mask for white objects on a black background."""
    auto_threshold.install()
    imp = _bimodal_image()
    orig = imp.plane().copy()
    expected_t = auto_thresholder.get_threshold(
        "Otsu", [int(v) for v in np.bincount(orig.ravel(), minlength=256)]
    )

    executer.run_with_options("Auto Threshold", "method=Otsu white")

    assert imp.is_threshold()
    assert imp.min_threshold == float(expected_t + 1)
    assert imp.max_threshold == 255.0
    after = imp.plane()
    assert set(np.unique(after).tolist()) == {0, 255}
    assert np.array_equal(after == 255, orig > expected_t)


def test_dark_objects_on_white_background():
    """Omitting `white` thresholds dark objects (`plane <= t` -> 255) with range `0..t`."""
    auto_threshold.install()
    imp = _bimodal_image()
    # Invert so objects are dark on a bright background
    imp.plane()[...] = 255 - imp.plane()
    orig = imp.plane().copy()
    expected_t = auto_thresholder.get_threshold(
        "Otsu", [int(v) for v in np.bincount(orig.ravel(), minlength=256)]
    )

    executer.run_with_options("Auto Threshold", "method=Otsu")

    assert imp.is_threshold()
    assert imp.min_threshold == 0.0
    assert imp.max_threshold == float(expected_t)
    after = imp.plane()
    assert np.array_equal(after == 255, orig <= expected_t)


def test_set_threshold_option_preserves_grayscale_pixels():
    """`set_threshold` sets `min_threshold..max_threshold` without modifying pixel values."""
    auto_threshold.install()
    imp = _bimodal_image()
    orig = imp.plane().copy()

    executer.run_with_options("Auto Threshold", "method=Triangle white set_threshold show")

    assert imp.is_threshold()
    assert imp.min_threshold > 0
    assert imp.max_threshold == 255.0
    assert np.array_equal(imp.plane(), orig)
    assert any("Triangle threshold:" in str(line) for line in IJ.logs)


def test_ignore_black_and_ignore_white_mask_extremes():
    """`ignore_black` zeroes bin 0 and `ignore_white` zeroes bin 255 in `compute_histogram`."""
    arr = np.zeros((32, 32), dtype=np.uint8)
    arr[:16, :16] = 0
    arr[:16, 16:] = 60
    arr[16:, :16] = 180
    arr[16:, 16:] = 255
    imp = ImagePlus("extremes.tif", arr)

    h_raw = auto_threshold.compute_histogram(imp)
    assert h_raw[0] == 256 and h_raw[255] == 256

    h_masked = auto_threshold.compute_histogram(imp, ignore_black=True, ignore_white=True)
    assert h_masked[0] == 0 and h_masked[255] == 0
    assert h_masked[60] == 256 and h_masked[180] == 256


def test_stack_per_slice_and_stack_histogram_modes():
    """`stack` processes all slices individually; `use_stack_histogram` shares one pooled
    histogram across the stack."""
    auto_threshold.install()
    s1 = _bimodal_image("s1").plane().copy()
    s2 = np.clip(s1.astype(np.int32) + 30, 0, 255).astype(np.uint8)
    stk_imp = ImagePlus("stack.tif", np.stack([s1, s2], axis=0))
    WindowManager.set_current_image(stk_imp)

    executer.run_with_options("Auto Threshold", "method=Otsu white stack show")
    stk = auto_threshold.image_stack.stack_of(stk_imp)
    for s in (1, 2):
        plane = np.asarray(stk.get_pixels(s))
        assert set(np.unique(plane).tolist()) <= {0, 255}
    assert len([m for m in IJ.logs if "Otsu threshold (slice" in str(m)]) == 2

    # Stack histogram mode
    IJ.logs.clear()
    stk_imp2 = ImagePlus("stack2.tif", np.stack([s1, s2], axis=0))
    WindowManager.set_current_image(stk_imp2)
    executer.run_with_options("Auto Threshold", "method=Otsu white stack use_stack_histogram show")
    stk2 = auto_threshold.image_stack.stack_of(stk_imp2)
    for s in (1, 2):
        plane = np.asarray(stk2.get_pixels(s))
        assert set(np.unique(plane).tolist()) <= {0, 255}
    assert len([m for m in IJ.logs if "Otsu threshold:" in str(m)]) == 1


def test_try_all_creates_seventeen_slice_stack():
    """`method=[Try all]` evaluates all 17 methods and opens a 17-slice comparison stack."""
    auto_threshold.install()
    _bimodal_image()
    macro.batch_mode = True
    executer.run_with_options("Auto Threshold", "method=[Try all] white show")
    out = IJ.get_image()
    assert out is not None
    assert out.title == "Try all"
    assert out.stack_size() == 17
    assert len([m for m in IJ.logs if " threshold:" in str(m)]) == 17


def test_macro_recorder_captures_auto_threshold_options():
    """When `Recorder` is active, running `Auto Threshold` records the command and options."""
    auto_threshold.install()
    _bimodal_image()

    class _Sink:
        def __init__(self):
            self.lines: list[str] = []

        def append(self, text: str) -> None:
            self.lines.append(text)

        def get_text(self) -> str:
            return "".join(self.lines)

    sink = _Sink()
    prev_inst = recorder.instance
    prev_area = recorder.text_area
    prev_rec = recorder.recording
    prev_in_macros = recorder.record_in_macros
    try:
        recorder.instance = object()
        recorder.text_area = sink
        recorder.recording = True
        recorder.record_in_macros = True
        executer.run_with_options("Auto Threshold", "method=Otsu white")
        recorded = sink.get_text()
        assert 'run("Auto Threshold"' in recorded
        assert "method=Otsu" in recorded
    finally:
        recorder.instance = prev_inst
        recorder.text_area = prev_area
        recorder.recording = prev_rec
        recorder.record_in_macros = prev_in_macros


def test_workflow_1_step_4_passes_with_auto_threshold_installed(tmp_path):
    """Workflow 1 steps 1.1 through 1.6 (`8-bit` -> `Subtract Background` -> `Gaussian Blur`
    -> `Auto Threshold` -> `IJ.setAutoThreshold` -> `Convert to Mask`) all pass with
    `auto_threshold.install()`."""
    import workflows.run as wr
    from workflows import defs

    auto_threshold.install()
    macro.batch_mode = True
    ctx = wr.Ctx(tmp_path)
    defs._w1_setup(ctx)
    steps = defs.W1["steps"]
    # Run steps 1..6 (indices 1..6)
    for idx in range(1, 7):
        st = steps[idx]
        b = wr.snapshot(ctx)
        ctx.last_before = b
        if st["api"] is not None:
            st["api"](ctx)
        else:
            executer.run_with_options(st["label"], st["options"])
        ok, msg = st["check"](ctx, b)
        assert ok, f"Workflow 1 step {idx} ({st['name']}) failed: {msg}"
