"""Tests for `pyfiji.ij1.image_info` (`Image > Show Info...`, `ImageInfo`)."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    composite_image,
    executer,
    gui,
    image_canvas,
    image_info,
    image_processor,
    image_window,
    interpreter,
    lut,
    macro,
    prefs,
    roi,
    text_window,
)
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.file_info_virtual_stack import FileInfoVirtualStack
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
)
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.text_window import TextWindow as UiTextWindow


@pytest.fixture(autouse=True)
def _clean_ij_state(monkeypatch):
    """Reset WindowManager, IJ logs, listener hooks, and macro state per test."""
    WindowManager.reset()
    IJ.logs.clear()
    monkeypatch.setattr(text_window, "show_listener", None)
    monkeypatch.setattr(gui, "screen_bounds_listener", None)
    monkeypatch.setattr(gui, "screen_device_bounds_listener", None)
    monkeypatch.setattr(interpreter.Interpreter, "instance", None)
    monkeypatch.setattr(macro, "batch_mode", False)
    yield
    WindowManager.reset()
    IJ.logs.clear()


def _install_ui_text_window(app, monkeypatch):
    """Install a `text_window.show_listener` backed by `UiTextWindow` (never `.show()`n)."""
    opened = []

    def _open(title, headings, lines, width, height):
        win = UiTextWindow(title, headings, lines, width, height)
        opened.append((win, width, height))
        return win

    monkeypatch.setattr(text_window, "show_listener", _open)
    return opened


# ---------------------------------------------------------------------------
# 1. Row declarations and executer registration
# ---------------------------------------------------------------------------

def test_menu_row_and_executer_registration():
    executer._register_command_modules()
    assert image_info.MENU_ROWS == {"Show Info...": ""}
    assert image_info.MENU_COMMAND is image_info.ImageInfo
    assert not hasattr(image_info, "MENU_GAPS")
    assert "Show Info..." not in executer.MECHANISM_GAPS

    cmd_cls, arg = executer.COMMANDS["Show Info..."]
    assert cmd_cls is image_info.ImageInfo
    assert arg == ""
    assert not executer.is_filter(image_info.ImageInfo())


# ---------------------------------------------------------------------------
# 2. Pure helpers
# ---------------------------------------------------------------------------

def test_pure_helpers():
    assert image_info.d2s(1.0) == "1"
    assert image_info.d2s(1.5) == "1.5"
    assert image_info.d2s(1.23456) == "1.2346"

    assert image_info.get_lut_info(False, False) == "grayscale LUT"
    assert image_info.get_lut_info(True, False) == "color LUT"
    assert image_info.get_lut_info(False, True) == "inverting grayscale LUT"
    assert image_info.get_lut_info(True, True) == "inverting color LUT"

    c_luts = [lut.grayscale(), lut.grayscale()]
    c_luts[0].min, c_luts[0].max = 0.0, 255.0
    c_luts[1].min, c_luts[1].max = 10.0, 200.5
    ranges = image_info.get_display_ranges(c_luts)
    assert ranges == "Display ranges\n  1: 0-255\n  2: 10-200.5\n"

    assert image_info.get_image_properties(None) is None
    assert image_info.get_image_properties([]) is None
    props_str = image_info.get_image_properties(["Key1", "Val1", "Empty", "", "Long", "x" * 100])
    assert "Key1: Val1\n" in props_str
    assert "Empty: \n" in props_str
    assert "Long: <100 characters>\n" in props_str

    assert image_info.window_size("Title: a\n----\nNo selection\n") == image_info.WINDOW_WIDE
    assert image_info.window_size("Title: a\nNo selection\n") == image_info.WINDOW_SHORT
    assert image_info.window_size("Title: a\nRectangular Selection\n") == image_info.WINDOW_TALL


# ---------------------------------------------------------------------------
# 3. get_image_info: types, LUTs, display & pixel ranges
# ---------------------------------------------------------------------------

def test_get_image_info_gray8_defaults():
    arr = np.array([[5, 200], [10, 50]], dtype=np.uint8)
    imp = ImagePlus.from_array("blobs.gif", arr)
    info = image_info.ImageInfo().get_image_info(imp)

    lines = info.splitlines()
    assert f"Title: blobs.gif" in lines
    assert "Width:  2 pixels" in lines
    assert "Height:  2 pixels" in lines
    assert "Size:  0K" in lines
    assert "Pixel size: 1x1 pixel^2" in lines
    assert f"ID: {imp.id}" in lines
    assert "Bits per pixel: 8 (grayscale LUT)" in lines
    assert "Display range: 0-255" in lines
    assert "Pixel value range: 5-200" in lines
    assert "No threshold" in lines
    assert "Uncalibrated" in lines
    assert "No properties" in lines
    assert "No overlay" in lines
    assert "No selection" in lines


def test_get_image_info_lut_name_color_and_rgb():
    arr8 = np.zeros((4, 4), dtype=np.uint8)
    l = lut.grayscale()
    l = type(l)(palette=l.palette, min=0.0, max=255.0)
    # Give a non-grayscale palette to trigger color LUT
    pal = l.palette.copy()
    pal[1, 0] = 255
    pal[1, 1] = 0
    color_lut = type(l)(palette=pal, min=0.0, max=255.0)
    imp8 = ImagePlus.from_array("colored", arr8, luts=[color_lut])
    imp8.set_prop(lut.NAME_KEY, "Fire")
    info8 = image_info.ImageInfo().get_image_info(imp8)
    assert "Bits per pixel: 8 (color LUT)\n" in info8
    assert "LUT name: Fire\n" in info8

    imp_256 = ImagePlus.from_array("idx", arr8, image_type=COLOR_256)
    assert "Bits per pixel: 8 (color LUT)\n" in image_info.ImageInfo().get_image_info(imp_256)

    arr_rgb = np.zeros((4, 4), dtype=np.uint32)
    imp_rgb = ImagePlus.from_array("rgb", arr_rgb, image_type=COLOR_RGB)
    assert "Bits per pixel: 32 (RGB)\n" in image_info.ImageInfo().get_image_info(imp_rgb)


def test_get_image_info_gray16_signed_calibrated_and_gray32():
    # Unsigned 16-bit
    arr16 = np.array([[100, 1000], [500, 2000]], dtype=np.uint16)
    imp16 = ImagePlus.from_array("u16.tif", arr16, image_type=GRAY16)
    imp16.set_display_range(100, 2000)
    info16 = image_info.ImageInfo().get_image_info(imp16)
    assert "Bits per pixel: 16 (unsigned, grayscale LUT)\n" in info16
    assert "Display range: 100-2000\n" in info16
    assert "Pixel value range: 100-2000\n" in info16

    # Signed 16-bit calibrated
    cal = calibration.Calibration()
    cal.set_signed_16bit()
    imp16_cal = ImagePlus.from_array("s16.tif", arr16, image_type=GRAY16, calibration=cal)
    imp16_cal.set_display_range(32768, 32868)
    info16_cal = image_info.ImageInfo().get_image_info(imp16_cal)
    assert "Bits per pixel: 16 (signed, grayscale LUT)\n" in info16_cal
    assert "Display range: 0 - 100\n" in info16_cal
    assert "Raw pixel value range: -32668 - -30768\n" in info16_cal

    # 32-bit float
    arr32 = np.array([[-1.5, 2.25]], dtype=np.float32)
    imp32 = ImagePlus.from_array("f32.tif", arr32, image_type=GRAY32)
    imp32.set_display_range(-1.5, 2.25)
    info32 = image_info.ImageInfo().get_image_info(imp32)
    assert "Bits per pixel: 32 (float, grayscale LUT)\n" in info32
    assert "Display range: -1.5 - 2.25\n" in info32
    assert "Pixel value range: -1.5 - 2.25\n" in info32


# ---------------------------------------------------------------------------
# 4. get_image_info: spatial and value calibration, threshold, origin
# ---------------------------------------------------------------------------

def test_get_image_info_spatial_and_density_calibration():
    cal = calibration.Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.25
    cal.pixel_depth = 2.0
    cal.set_x_unit("um")
    cal.set_y_unit("mm")
    cal.set_z_unit("nm")
    cal.x_origin = 10.0
    cal.y_origin = 20.0
    cal.z_origin = 3.0
    cal.set_invert_y(True)
    cal.set_function(calibration.STRAIGHT_LINE, [0.0, 2.0], "OD")

    stack = np.zeros((2, 8, 10), dtype=np.uint8)
    imp = ImagePlus.from_array("cal_stack.tif", stack, image_type=GRAY8, calibration=cal)
    info = image_info.ImageInfo().get_image_info(imp)

    assert "Width:  5 \u00b5m (10)\n" in info
    assert "Height:  2 mm (8)\n" in info
    assert "Depth:  4 nm (2)\n" in info
    assert "X Resolution:  2 pixels per \u00b5m\n" in info
    assert "Y Resolution:  4 pixels per mm\n" in info
    assert "Voxel size: 0.5x0.25x2 (\u00b5m x mm x nm)\n" in info
    assert "Calibration function: y = a+bx\n" in info
    assert "  a: 0.000000\n" in info
    assert "  b: 2.000000\n" in info
    assert '  Unit: "OD"\n' in info
    assert "Coordinate origin:  10,20,3\n" in info
    assert "Inverted y coordinates\n" in info


def test_get_image_info_uniform_resolution_od_custom_and_value_unit():
    cal = calibration.Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.set_unit("um")
    cal.set_function(calibration.UNCALIBRATED_OD, None, "OD")
    imp = ImagePlus.from_array("od.tif", np.zeros((4, 4), dtype=np.uint8), calibration=cal)
    info = image_info.ImageInfo().get_image_info(imp)
    assert "Resolution:  2 pixels per \u00b5m\n" in info
    assert "Pixel size: 0.5x0.5 \u00b5m^2\n" in info
    assert "Calibration function: Uncalibrated OD\n" in info

    cal2 = calibration.Calibration()
    cal2.set_value_unit("Counts")
    imp2 = ImagePlus.from_array("unit.tif", np.zeros((4, 4), dtype=np.uint8), calibration=cal2)
    info2 = image_info.ImageInfo().get_image_info(imp2)
    assert 'Calibration function: None\n  Unit: "Counts"\n' in info2


def test_get_image_info_threshold_modes_and_calibration():
    imp = ImagePlus.from_array("thr.tif", np.arange(16, dtype=np.uint8).reshape(4, 4))
    for lut_mode, expected in (
        (image_processor.RED_LUT, "red"),
        (image_processor.BLACK_AND_WHITE_LUT, "B&W"),
        (image_processor.NO_LUT_UPDATE, "invisible"),
        (image_processor.OVER_UNDER_LUT, "over/under"),
    ):
        imp.set_threshold(3, 12, lut_mode)
        assert f"Threshold: 3-12 ({expected})\n" in image_info.ImageInfo().get_image_info(imp)

    imp.calibration.set_function(calibration.STRAIGHT_LINE, [10.0, 2.0], "Units")
    imp.set_threshold(5, 10, image_processor.RED_LUT)
    assert "Threshold: 20-30 (5-10) (red)\n" in image_info.ImageInfo().get_image_info(imp)


# ---------------------------------------------------------------------------
# 5. get_image_info: stacks, hyperstacks, composites, virtual, locked
# ---------------------------------------------------------------------------

def test_get_image_info_stack_frame_rate_hyperstack_composite_virtual_locked():
    # Non-hyperstack time-series stack with slice label & fps
    cal = calibration.Calibration()
    cal.fps = 24.0
    stack = np.zeros((3, 4, 5), dtype=np.uint8)
    imp = ImagePlus.from_array("movie.tif", stack, image_type=GRAY8, calibration=cal)
    imp.set_slice_label("short_lbl", 1)
    info = image_info.ImageInfo().get_image_info(imp)
    assert "Frame: 1/3 (short_lbl)\n" in info
    assert "Frame rate: 24 fps\n" in info

    # Multi-line slice label promotes to info_property + SEPARATOR + short_slice_label
    imp.set_slice_label("ShortName\nextra: meta", 1)
    imp.calibration.fps = 0.0
    imp.calibration.frame_interval = 0.5
    info_ml = image_info.ImageInfo().get_image_info(imp)
    assert image_info.SEPARATOR in info_ml
    assert "ShortName\nextra: meta" in info_ml
    assert "Frame: 1/3 (ShortName)\n" in info_ml
    assert "Frame interval: 0.50000 sec\n" in info_ml

    # Hyperstack + composite
    hs = imp.create_hyper_stack("hs.tif", 2, 3, 2, 8)
    comp = composite_image.wrap(hs, mode=composite_image.COMPOSITE)
    comp.set_position(2, 1, 2)
    comp.lock_silently()
    info_hs = image_info.ImageInfo().get_image_info(comp)
    assert "Display ranges\n" in info_hs
    assert "  Channel: 2/2\n" in info_hs
    assert "  Slice: 1/3\n" in info_hs
    assert "  Frame: 2/2\n" in info_hs
    assert '  Composite mode: "composite"\n' in info_hs
    assert "**Locked**\n" in info_hs
    comp.unlock()

    # Non-hyperstack composite shows Channels: N
    arr_c = np.zeros((2, 4, 4), dtype=np.uint8)
    imp_c = ImagePlus.from_array("comp_nohs", arr_c, image_type=GRAY8)
    imp_c.set_dimensions(2, 1, 1)
    comp2 = composite_image.wrap(imp_c, mode=composite_image.COLOR)
    info_c2 = image_info.ImageInfo().get_image_info(comp2)
    assert "  Channels: 2\n" in info_c2
    assert '  Composite mode: "color"\n' in info_c2

    # Virtual stack
    fi = FileInfo(directory="/tmp/", file_name="v.tif", width=4, height=4, n_images=2)
    vs = FileInfoVirtualStack()
    vs.info = [fi]
    vs.width = 4
    vs.height = 4
    vs.n_slices = 2
    vs.n_images = 2
    vs.image_type = GRAY8
    vs.generate_data = True
    imp_v = ImagePlus("v.tif", vs, GRAY8)
    info_v = image_info.ImageInfo().get_image_info(imp_v)
    assert "Stack type: virtual (FileInfoVirtualStack)\n" in info_v

    # Single-slice virtual/stack flag with label
    imp_s1 = ImagePlus.from_array("s1.tif", np.zeros((4, 4), dtype=np.uint8))
    imp_s1.set_has_stack()
    imp_s1.set_slice_label("only", 1)
    assert "Image: 1/1 (only)\n" in image_info.ImageInfo().get_image_info(imp_s1)


# ---------------------------------------------------------------------------
# 6. get_image_info: canvas, FileInfo, window, props, overlay, macro, ROIs
# ---------------------------------------------------------------------------

def test_get_image_info_canvas_fileinfo_window_props_overlay_macro(monkeypatch):
    imp = ImagePlus.from_array("meta.tif", np.zeros((16, 16), dtype=np.uint8))
    imp.file_info = FileInfo(directory="/data/", file_name="meta.tif")
    imp.win = image_window.ImageWindow(imp, location=(100, 60), initial_mag=2.0)
    imp.win.canvas = image_canvas.ImageCanvas(imp, imp.win)
    imp.win.canvas.set_magnification(2.0)
    imp.win.canvas.set_scale_to_fit(True)
    monkeypatch.setattr(gui, "screen_device_bounds_listener", lambda: ((0, 0, 1920, 1080),))
    imp.set_prop("Alpha", "1")
    imp.set_prop("Info", "Custom Info Header")
    imp.set_overlay([roi.Roi(1, 2, 3, 4)])
    imp.set_hide_overlay(True)
    monkeypatch.setattr(interpreter.Interpreter, "instance", object())
    monkeypatch.setattr(macro, "batch_mode", True)

    info = image_info.ImageInfo().get_image_info(imp)
    assert "Custom Info Header" in info
    assert "Alpha: 1\n" in info
    assert image_info.SEPARATOR in info
    assert "Magnification: 2.00\n" in info
    assert "ScaleToFit: true\n" in info
    assert "Path: /data/meta.tif\n" in info
    assert "Screen location: 100,60 (1920x1080)\n" in info
    assert "Properties: 2 (Alpha Info)\n" in info
    assert "Overlay: 1 selectable  element (hidden)\n" in info
    assert "Macro is running in batch mode\n" in info

    # HideInfo suppresses property block (unless Info / slice label present)
    imp_hidden = ImagePlus.from_array("hide.tif", np.zeros((8, 8), dtype=np.uint8))
    imp_hidden.set_prop("Secret", "hidden_val")
    imp_hidden.set_prop("HideInfo", "true")
    imp_hidden.url = "https://example.org/img.tif"
    info_h = image_info.ImageInfo().get_image_info(imp_hidden)
    assert "Secret:" not in info_h
    assert image_info.SEPARATOR not in info_h
    assert "URL: https://example.org/img.tif\n" in info_h


def test_get_image_info_overlay_selectable_and_non_selectable():
    from pyfiji.ij1 import overlay as overlay_mod

    imp = ImagePlus.from_array("ov.tif", np.zeros((10, 10), dtype=np.uint8))
    ov = overlay_mod.Overlay([roi.Roi(1, 2, 3, 4), roi.Roi(2, 3, 4, 5)])
    imp.set_overlay(ov)
    info = image_info.ImageInfo().get_image_info(imp)
    assert "Overlay: 2 selectable  elements\n" in info

    ov.selectable(False)
    info_non_sel = image_info.ImageInfo().get_image_info(imp)
    assert "Overlay: 2 non-selectable  elements\n" in info_non_sel

    ov_single = overlay_mod.Overlay([roi.Roi(1, 2, 3, 4)])
    ov_single.selectable(False)
    imp.set_overlay(ov_single)
    imp.set_hide_overlay(True)
    info2 = image_info.ImageInfo().get_image_info(imp)
    assert "Overlay: 1 non-selectable  element (hidden)\n" in info2


def test_get_image_info_rois():
    imp = ImagePlus.from_array("roi.tif", np.zeros((20, 20), dtype=np.uint8))

    # Named rectangle ROI
    imp.set_roi(roi.Roi(2, 3, 5, 6, type=roi.RECTANGLE, name="box"))
    info_rect = image_info.ImageInfo().get_image_info(imp)
    assert 'Rectangle Selection ("box")\n' in info_rect
    assert "  X: 2\n  Y: 3\n  Width: 5\n  Height: 6\n" in info_rect

    # Calibrated float-bounds rectangle ROI
    imp.calibration.pixel_width = 0.5
    imp.calibration.pixel_height = 0.5
    imp.calibration.set_unit("um")
    imp.set_roi(roi.Roi(2, 3, 4, 6, type=roi.RECTANGLE, bounds=(2.5, 3.5, 4.0, 6.0)))
    info_cal = image_info.ImageInfo().get_image_info(imp)
    assert "  X: 1.25 (2.50)\n" in info_cal
    assert "  Y: 1.75 (3.50)\n" in info_cal
    assert "  Width: 2.00 (4.00)\n" in info_cal
    assert "  Height: 3.00 (6.00)\n" in info_cal

    # Line ROI
    imp.calibration.pixel_width = 1.0
    imp.calibration.pixel_height = 1.0
    imp.calibration.set_unit("pixel")
    imp.set_roi(roi.Roi(0, 0, 10, 10, type=roi.LINE, bounds=(1.0, 2.0, 8.0, 9.0)))
    info_line = image_info.ImageInfo().get_image_info(imp)
    assert "Straight Line Selection\n" in info_line
    assert "  X1: 1.00\n  Y1: 2.00\n  X2: 8.00\n  Y2: 9.00\n" in info_line

    # Point ROI (plural & singular)
    imp.set_roi(roi.Roi(0, 0, 1, 1, type=roi.POINT, xs=(3, 7), ys=(4, 8)))
    assert "Point Selection (2 points)\n" in image_info.ImageInfo().get_image_info(imp)

    imp.set_roi(roi.Roi(0, 0, 1, 1, type=roi.POINT, xs=(3,), ys=(4,), name="p1"))
    assert 'Point Selection ("p1")\n  (1 point)\n' in image_info.ImageInfo().get_image_info(imp)


# ---------------------------------------------------------------------------
# 7. executer.run("Show Info...") — headless, TextWindow, and no-image arm
# ---------------------------------------------------------------------------

def test_show_info_headless_logs_to_ij():
    imp = ImagePlus.from_array("headless.tif", np.zeros((4, 4), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)

    executer.run("Show Info...")
    assert WindowManager.get_non_image_titles() == ()
    assert len(IJ.logs) == 1
    assert "Title: headless.tif\n" in IJ.logs[0]
    assert "No selection\n" in IJ.logs[0]


def test_show_info_with_text_window_listener_and_sizes(app, monkeypatch):
    opened = _install_ui_text_window(app, monkeypatch)

    # Simulate an existing Results window like command-effects.tsv (`wins=Results|Info for s.tif`)
    UiTextWindow("Results", "Area", ["10"], 300, 200)

    imp = ImagePlus.from_array("s.tif", np.zeros((10, 12), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)

    # 1. No selection -> WINDOW_SHORT (400, 500)
    executer.run("Show Info...")
    assert WindowManager.get_non_image_titles() == ("Results", "Info for s.tif")
    win1, w1, h1 = opened[-1]
    assert (w1, h1) == image_info.WINDOW_SHORT
    panel_lines = win1.get_text_panel().get_text().splitlines()
    assert panel_lines[0].startswith("PyFiji ")
    assert "Title: s.tif" in panel_lines
    assert panel_lines[-1] == "No selection"

    # 2. Selection, no metadata -> WINDOW_TALL (400, 630)
    imp.set_roi(roi.Roi(1, 2, 3, 4))
    executer.run("Show Info...")
    win2, w2, h2 = opened[-1]
    assert (w2, h2) == image_info.WINDOW_TALL
    assert "Rectangle Selection" in win2.get_text_panel().get_text()

    # 3. Metadata ("----") -> WINDOW_WIDE (450, 600)
    imp.set_prop("Info", "Sample metadata")
    executer.run("Show Info...")
    win3, w3, h3 = opened[-1]
    assert (w3, h3) == image_info.WINDOW_WIDE
    assert "Sample metadata" in win3.get_text_panel().get_text()


def test_show_info_no_image_arm(app, monkeypatch, tmp_path):
    opened = _install_ui_text_window(app, monkeypatch)
    monkeypatch.setattr(gui, "screen_bounds_listener", lambda: (0, 0, 1920, 1080))
    monkeypatch.setattr(prefs, "_imagej_dir", str(tmp_path))
    monkeypatch.setattr(prefs, "properties_path", lambda: str(tmp_path / "IJ_Props.txt"))
    monkeypatch.setattr(prefs, "custom_prefs_path", lambda: str(tmp_path / "IJ_Prefs.txt"))

    assert WindowManager.current_image is None
    executer.run("Show Info...")

    assert WindowManager.get_non_image_titles() == ("Info",)
    win, w, h = opened[-1]
    assert (w, h) == (600, 300)
    text = win.get_text_panel().get_text()
    assert "No images are open" in text
    assert f"ImageJ home: {tmp_path}" in text
    assert "Python home:" in text
    assert "Python version:" in text
    assert "Screen size: 1920x1080" in text
    assert "GUI scale:" in text
    assert "*Custom properties*:" in text
    assert "*Custom preferences*:" in text
