"""Batch 32 B32-2 acceptance tests: ImageCalculator, HyperStackConverter, Projector, ImageMath, FileSaver."""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    composite_image,
    fht as fht_mod,
    file_info_virtual_stack,
    file_saver,
    hyper_stack_converter,
    image_calculator,
    image_math,
    image_plus,
    image_processor,
    lut as lut_mod,
    macro,
    opener,
    prefs,
    projector,
    roi as roi_mod,
    undo,
    window_manager,
    yes_no_cancel_dialog,
)
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, ImagePlus


REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_state():
    prefs.reset()
    window_manager.WindowManager.reset()
    undo.Undo.reset()
    macro.set_options(None)
    yes_no_cancel_dialog.show_listener = None
    yield
    prefs.reset()
    window_manager.WindowManager.reset()
    undo.Undo.reset()
    macro.set_options(None)
    yes_no_cancel_dialog.show_listener = None


def _stack8(title: str, slices: int = 3, val: int = 10, h: int = 4, w: int = 4) -> ImagePlus:
    arr = np.full((slices, h, w), val, dtype=np.uint8)
    for z in range(slices):
        arr[z] = val + z
    return ImagePlus.from_array(title, arr)


# ---------------------------------------------------------------------------
# 1. ImageCalculator: setup_dialog stack arm & duplicate_stack
# ---------------------------------------------------------------------------

def test_image_calculator_setup_dialog_stack_arms():
    img1 = _stack8("s1", slices=3, val=10)
    img2 = ImagePlus.from_array("s2", np.full((4, 4), 5, dtype=np.uint8))

    # Cancel -> returns None, leaves img1 untouched
    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("cancel")
    image_calculator.create_window = False
    image_calculator.float_result = False
    image_calculator.operator = 0  # Add
    assert image_calculator.ImageCalculator().calculate(img1, img2, False) is None
    assert img1.plane(1, 1, 1)[0, 0] == 10

    # No -> single-slice do_operation (slice 1 only)
    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("no")
    img1_no = _stack8("s1_no", slices=3, val=10)
    image_calculator.create_window = False
    image_calculator.float_result = False
    image_calculator.operator = 0
    out_no = image_calculator.ImageCalculator().calculate(img1_no, img2, False)
    assert out_no is None
    assert img1_no.plane(1, 1, 1)[0, 0] == 15
    assert img1_no.plane(1, 2, 1)[0, 0] == 11

    # Yes -> stack arm processes all slices
    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("yes")
    img1_yes = _stack8("s1_yes", slices=3, val=10)
    image_calculator.create_window = False
    image_calculator.float_result = False
    image_calculator.operator = 0
    out_yes = image_calculator.ImageCalculator().calculate(img1_yes, img2, False)
    assert out_yes is None
    assert [int(img1_yes.plane(1, z, 1)[0, 0]) for z in range(1, 4)] == [15, 16, 17]


def test_image_calculator_duplicate_stack_create_32bit_roi_and_composite():
    # Plain stack with ROI set: duplicate_stack calls ip1.resetRoi(); ip1.crop() -> full size
    a = _stack8("src", slices=3, val=10, h=6, w=6)
    a.roi = roi_mod.Roi(1, 1, 2, 2)
    b = ImagePlus.from_array("add", np.full((6, 6), 5, dtype=np.uint8))

    res = image_calculator.run(a, b, "Add create 32-bit stack")
    assert res is not None and res is not a
    assert res.title == "Result of src"
    assert res.bit_depth() == 32
    assert (res.width, res.height, res.stack_size()) == (6, 6, 3)
    assert [float(res.plane(1, z, 1)[0, 0]) for z in range(1, 4)] == [15.0, 16.0, 17.0]
    assert [int(a.plane(1, z, 1)[0, 0]) for z in range(1, 4)] == [10, 11, 12]

    # Composite hyperstack with custom LUT: preserves dims, hyperstack flag, and LUTs
    vol = np.arange(2 * 2 * 2 * 4 * 4, dtype=np.uint8).reshape(2, 2, 2, 4, 4)
    hs = ImagePlus("hs", vol, GRAY8)
    hs = composite_image.wrap(hs, composite_image.COMPOSITE)
    custom_lut = lut_mod.Lut(np.stack([np.arange(256, dtype=np.uint8)] * 3, axis=1), 1.0, 200.0)
    composite_image.set_channel_lut(hs, custom_lut, 2)

    inc = ImagePlus.from_array("inc", np.ones((4, 4), dtype=np.uint8))
    res_hs = image_calculator.run(hs, inc, "Add create stack")
    assert res_hs is not None
    assert res_hs.dimensions()[:5] == (4, 4, 2, 2, 2)
    assert res_hs.composite is True
    assert res_hs.is_hyperstack() is True
    assert res_hs.luts[1].min == 1.0 and res_hs.luts[1].max == 200.0
    assert res_hs.custom_luts is True


def test_image_calculator_virtual_stack_forces_create_window(tmp_path):
    arr = np.arange(3 * 4 * 4, dtype=np.uint8).reshape(3, 4, 4)
    src = ImagePlus.from_array("virt_src", arr)
    tif_path = tmp_path / "virt.tif"
    assert file_saver.FileSaver(src).save_as_tiff_stack(str(tif_path))

    vs = file_info_virtual_stack.FileInfoVirtualStack()
    vs.init(str(tmp_path) + "\\", "virt.tif")
    v_imp = vs.open()
    b = ImagePlus.from_array("b", np.full((4, 4), 2, dtype=np.uint8))

    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("yes")
    image_calculator.create_window = False
    image_calculator.float_result = False
    image_calculator.operator = 0
    out = image_calculator.ImageCalculator().calculate(v_imp, b, False)
    assert out is not None
    assert out.title == "Result of virt.tif"
    np.testing.assert_array_equal(out.plane(1, 1, 1), arr[0] + 2)


# ---------------------------------------------------------------------------
# 2. HyperStackConverter.to_hyper_stack + Projector
# ---------------------------------------------------------------------------

def test_hyperstack_converter_to_hyper_stack_and_guards():
    # Stack size 1 raises
    one = ImagePlus.from_array("one", np.zeros((4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="Stack required"):
        hyper_stack_converter.HyperStackConverter.to_hyper_stack(one, 1, 1, 1)

    # Mismatched product raises
    flat = ImagePlus.from_array(
        "flat", np.arange(8 * 3 * 3, dtype=np.uint8).reshape(8, 3, 3)
    )
    with pytest.raises(ValueError, match="C\\*Z\\*T"):
        hyper_stack_converter.HyperStackConverter.to_hyper_stack(flat, 2, 2, 3)

    # Reorder "xyztc" -> canonical CZT composite hyperstack
    # Each slice i (0..7) starts at value i * 9
    # In xyztc (ZTC): z varies fastest (z=0..1), then t (t=0..1), then c (c=0..1)
    # c=0: (t=0,z=0)->0, (t=0,z=1)->1, (t=1,z=0)->2, (t=1,z=1)->3
    # c=1: (t=0,z=0)->4, (t=0,z=1)->5, (t=1,z=0)->6, (t=1,z=1)->7
    hs = hyper_stack_converter.HyperStackConverter.to_hyper_stack(
        flat, 2, 2, 2, "xyztc", "composite"
    )
    assert hs.dimensions()[:5] == (3, 3, 2, 2, 2)
    assert hs.composite is True
    assert hs.display_mode == composite_image.COMPOSITE
    assert hs.is_hyperstack() is True
    assert int(hs.plane(1, 1, 1)[0, 0]) == 0
    assert int(hs.plane(2, 1, 1)[0, 0]) == 4 * 9
    assert int(hs.plane(1, 2, 2)[0, 0]) == 3 * 9
    assert int(hs.plane(2, 2, 2)[0, 0]) == 7 * 9


def test_projector_do_hyperstack_projections_multichannel():
    # 2 channels, 3 z-slices, 2 timepoints
    vol = np.zeros((2, 3, 2, 8, 8), dtype=np.uint8)
    vol[:, :, 0, 3:5, 3:5] = 100
    vol[:, :, 1, 2:6, 2:6] = 200
    imp = ImagePlus("multi", vol, GRAY8)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.open_as_hyperstack = True

    proj = projector.Projector()
    proj.imp = imp
    proj.projection_method = projector.BRIGHTEST_POINT
    proj.axis_of_rotation = projector.Y_AXIS
    proj.init_angle = 0
    proj.total_angle = 10
    proj.angle_inc = 10  # 2 projections
    proj.all_time_points = True

    shown = []
    saved_listener = image_plus.show_listener
    image_plus.show_listener = lambda out_imp, _msg="": (
        shown.append(out_imp),
        window_manager.WindowManager.set_current_image(out_imp),
    )
    try:
        proj.do_hyperstack_projections(imp)
    finally:
        image_plus.show_listener = saved_listener

    assert len(shown) == 1
    front = shown[0]
    assert front.title == "Projections of multi"
    assert front.n_channels == 2
    assert front.n_slices == 2
    assert front.n_frames == 2
    assert front.composite is True
    assert front.is_hyperstack() is True


@pytest.mark.parametrize("dtype,val", [(np.uint16, 1000), (np.float32, 12.5)])
def test_projector_z_scale_16bit_and_32bit(dtype, val):
    arr = np.full((3, 6, 6), val, dtype=dtype)
    arr[1] = val * 2
    imp = ImagePlus.from_array("zscale_src", arr)
    proj = projector.Projector()
    proj.slice_interval = 2.0
    out = proj.z_scale(imp, False)
    assert out is not None
    assert imp.bit_depth() == 8  # converted in place via IJ.run(imp, "8-bit", "")
    assert out.bit_depth() == 8
    assert out.stack_size() == 6


# ---------------------------------------------------------------------------
# 3. ImageMath.apply_macro on signed 16-bit calibrated planes
# ---------------------------------------------------------------------------

def test_image_math_apply_macro_signed_16bit():
    # Raw samples: 0 -> -32768, 32768 -> 0, 32778 -> +10, 65535 -> +32767
    raw = np.array([[0, 32768], [32778, 65535]], dtype=np.uint16)
    imp = ImagePlus.from_array("s16", raw)
    cal = calibration.Calibration()
    cal.set_function(calibration.STRAIGHT_LINE, (-32768.0, 1.0), calibration.DEFAULT_VALUE_UNIT)
    imp.set_calibration(cal)
    plane = imp.processor()
    assert image_processor.is_signed_16_bit(plane) is True

    # Test arithmetic, negative clamp (< -32768 -> 0), positive clamp (> 32767 -> 65535)
    out = image_math.ImageMath.apply_macro(plane, "v = v + 10", False)
    expected = np.array([[10, 32778], [32788, 65535]], dtype=np.uint16)
    np.testing.assert_array_equal(out.pixels, expected)

    # Test rounding (+0.5) and negative saturation matching ShortProcessor.putPixelValue
    out2 = image_math.ImageMath.apply_macro(plane, "v = v - 10.6", False)
    # 0 - 32768 - 10.6 -> clamped to 0; 32768->0 - 10.6 -> 32768 - 10.6 = 32757.4 -> +0.5 = 32757
    # 32778->10 - 10.6 = -0.6 -> 32767.4 -> +0.5 = 32767; 65535->32767 - 10.6 = 32756.4 -> 65524.4 -> 65524
    expected2 = np.array([[0, 32757], [32767, 65524]], dtype=np.uint16)
    np.testing.assert_array_equal(out2.pixels, expected2)

    # Via ImageMath instance setup + run
    jm = image_math.ImageMath()
    jm.setup("macro", imp)
    jm.macro2 = "v = v * 2"
    res = jm.run(plane)
    expected3 = np.array([[0, 32768], [32788, 65535]], dtype=np.uint16)
    np.testing.assert_array_equal(res.pixels, expected3)


# ---------------------------------------------------------------------------
# 4. FileSaver: FHT/FFT save & virtual stack TIFF stack + ZIP
# ---------------------------------------------------------------------------

def test_file_saver_fft_tiff_and_zip(tmp_path):
    base = np.arange(16, dtype=np.float32).reshape(4, 4)
    fht_obj = fht_mod.FHT(image_processor.Plane(base, GRAY32), is_frequency_domain=True)
    fht_obj.original_bit_depth = 8

    # 8-bit power-spectrum display image carrying the FHT property
    ps_img = ImagePlus.from_array("FFT of sample", np.zeros((4, 4), dtype=np.uint8))
    ps_img.set_property("FHT", fht_obj)
    ps_img.set_property("Info", "Fast Hartley Transform\n")

    tif_out = tmp_path / "FFT of sample.tif"
    saver = file_saver.FileSaver(ps_img)
    assert saver.save_as_tiff(str(tif_out)) is True
    assert tif_out.exists()
    reopened = opener.open_image(str(tif_out))
    assert reopened.bit_depth() == 32
    np.testing.assert_array_equal(reopened.plane(), base)

    # Also test ZIP path with getattr(imp, "fht") fallback
    ps_img2 = ImagePlus.from_array("FFT of attr", np.zeros((4, 4), dtype=np.uint8))
    ps_img2.fht = fht_obj
    zip_out = tmp_path / "FFT of attr.zip"
    assert file_saver.FileSaver(ps_img2).save_as_zip(str(zip_out)) is True
    assert zip_out.exists()
    with zipfile.ZipFile(zip_out) as zf:
        assert len(zf.namelist()) == 1
        assert zf.namelist()[0].endswith(".tif")


def test_file_saver_virtual_stack_tiff_and_zip(tmp_path):
    arr = np.arange(3 * 4 * 5, dtype=np.uint8).reshape(3, 4, 5)
    src = ImagePlus.from_array("vsrc", arr)
    src.slice_labels = ["s1", "s2", "s3"]
    src_tif = tmp_path / "source_virtual.tif"
    assert file_saver.FileSaver(src).save_as_tiff_stack(str(src_tif)) is True

    vs = file_info_virtual_stack.FileInfoVirtualStack()
    vs.init(str(tmp_path) + "\\", "source_virtual.tif")
    v_imp = vs.open()
    assert v_imp.planes.is_virtual() is True

    # Saving in place must fail and leave source untouched
    from pyfiji.ij1.ij import IJ
    IJ.logs.clear()
    before_bytes = src_tif.read_bytes()
    assert file_saver.FileSaver(v_imp).save_as_tiff_stack(str(src_tif)) is False
    assert any("TIFF virtual stacks cannot be saved in place." in msg for msg in IJ.logs)
    assert src_tif.read_bytes() == before_bytes

    # Saving to a new path writes all slices and labels
    copy_tif = tmp_path / "virtual_copy.tif"
    assert file_saver.FileSaver(v_imp).save_as_tiff_stack(str(copy_tif)) is True
    reopened = opener.open_image(str(copy_tif))
    assert reopened.stack_size() == 3
    for z in range(1, 4):
        np.testing.assert_array_equal(reopened.plane(1, z, 1), arr[z - 1])
        assert reopened.slice_label(z) == f"s{z}"

    # Saving virtual stack as ZIP writes valid zip
    zip_out = tmp_path / "virtual_copy.zip"
    assert file_saver.FileSaver(v_imp).save_as_zip(str(zip_out)) is True
    with zipfile.ZipFile(zip_out) as zf:
        names = zf.namelist()
        assert len(names) == 1 and names[0].endswith(".tif")
        data = zf.read(names[0])
        assert len(data) > 0


# ---------------------------------------------------------------------------
# 5. Hygiene: 0 NotTranscribed in target modules, no PySide6, LF endings
# ---------------------------------------------------------------------------

def test_zero_not_transcribed_no_pyside6_and_lf_endings():
    script = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import (\n"
        "    calibration, file_saver, hyper_stack_converter,\n"
        "    image_calculator, image_math, projector,\n"
        ")\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "a = ImagePlus.from_array('a', np.ones((2, 4, 4), dtype=np.uint8))\n"
        "b = ImagePlus.from_array('b', np.ones((4, 4), dtype=np.uint8))\n"
        "image_calculator.run(a, b, 'Add create stack')\n"
        "hyper_stack_converter.to_hyper_stack(\n"
        "    ImagePlus.from_array('h', np.ones((4, 2, 2), dtype=np.uint8)), 2, 1, 2)\n"
        "p = projector.Projector(); p.slice_interval = 2.0\n"
        "p.z_scale(ImagePlus.from_array('z', np.ones((2, 4, 4), dtype=np.uint16)), False)\n"
        "cal = calibration.Calibration()\n"
        "cal.set_function(calibration.STRAIGHT_LINE, (-32768.0, 1.0), calibration.DEFAULT_VALUE_UNIT)\n"
        "s16 = ImagePlus.from_array('s', np.full((2, 2), 32768, dtype=np.uint16))\n"
        "s16.set_calibration(cal)\n"
        "image_math.ImageMath.apply_macro(s16.processor(), 'v=v+1', False)\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
    )
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
    subprocess.run([sys.executable, "-c", script], env=env, check=True)

    for rel in (
        "src/pyfiji/ij1/image_calculator.py",
        "src/pyfiji/ij1/projector.py",
        "src/pyfiji/ij1/image_math.py",
    ):
        tree = ast.parse((REPO / rel).read_text(encoding="utf-8"))
        raises = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Raise)
            and node.exc is not None
            and "NotTranscribed" in ast.dump(node.exc)
        ]
        assert raises == [], f"{rel} still has NotTranscribed raise(s): {raises}"

    for rel in (
        "src/pyfiji/ij1/image_calculator.py",
        "src/pyfiji/ij1/hyper_stack_converter.py",
        "src/pyfiji/ij1/projector.py",
        "src/pyfiji/ij1/image_math.py",
        "src/pyfiji/ij1/file_saver.py",
        "tests/test_stacks_projector_saver_b32.py",
    ):
        raw = (REPO / rel).read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {rel}"
