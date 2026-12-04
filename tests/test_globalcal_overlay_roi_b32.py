"""Batch 32 (B32-4): global calibration, flattenStack, OverlayCommands, and Roi ops."""
from __future__ import annotations

import ast
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    calibrator,
    file_opener,
    image_plus,
    image_properties,
    macro,
    overlay_commands,
    plugin_filter,
    prefs,
    roi as roi_module,
    roi_decoder,
    roi_manager,
    scale_dialog,
    text_panel,
    text_window,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.roi import FREELINE, LINE, OVAL, POINT, POLYGON, POLYLINE, Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

WORKTREE_ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _reset_global_state():
    """Ensure zero cross-test state leaks for global calibration, prefs, and managers."""
    prev_global = image_plus.get_global_calibration()
    prev_slice_only = prefs.show_all_slice_only
    prev_conflict = file_opener.show_conflict_message
    image_plus.set_global_calibration(None)
    calibrator._x_text = ""
    calibrator._y_text = ""
    prefs.set(prefs.SHOW_ALL_SLICE_ONLY, True)
    macro.set_options(None)
    WindowManager.reset()
    try:
        yield
    finally:
        image_plus.set_global_calibration(prev_global)
        calibrator._x_text = ""
        calibrator._y_text = ""
        prefs.set(prefs.SHOW_ALL_SLICE_ONLY, prev_slice_only)
        file_opener.set_show_conflict_message(prev_conflict)
        macro.set_options(None)
        rm = roi_manager.get_instance2()
        if rm is not None:
            rm.run_command("show none")
            rm.close()
        WindowManager.reset()
        analyzer.get_results_table().reset()
        IJ.get_error_message()


# ---------------------------------------------------------------------------
# 1. Global Calibration across ImagePlus, Calibrator, ScaleDialog, ImageProperties
# ---------------------------------------------------------------------------


def test_image_plus_global_calibration_inheritance_and_reset():
    assert image_plus.get_global_calibration() is None
    assert ImagePlus.get_global_calibration() is None

    imp_existing = ImagePlus("existing", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
    imp16 = ImagePlus("u16", np.zeros((1, 1, 1, 8, 8), dtype=np.uint16), GRAY16)
    assert imp_existing.calibration.pixel_width == 1.0
    assert imp_existing.calibration.get_unit() == "pixel"

    gcal = Calibration()
    gcal.pixel_width = 0.25
    gcal.pixel_height = 0.25
    gcal.set_unit("um")
    ImagePlus.set_global_calibration(gcal)
    # Mutating caller's copy must not mutate global state.
    gcal.pixel_width = 99.0

    assert ImagePlus.get_global_calibration().pixel_width == pytest.approx(0.25)
    assert imp_existing.calibration.pixel_width == pytest.approx(0.25)
    assert imp_existing.calibration.get_unit() == "µm"
    assert imp16.calibration.pixel_width == pytest.approx(0.25)
    assert imp16.calibration.bit_depth == 16

    imp_new = ImagePlus("new", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
    assert imp_new.calibration.pixel_width == pytest.approx(0.25)

    # Local override via ignore_global_calibration returns local uncalibrated state.
    imp_new.set_ignore_global_calibration(True)
    assert imp_new.calibration.pixel_width == 1.0
    assert imp_new.get_local_calibration().pixel_width == 1.0
    imp_new.set_ignore_global_calibration(False)
    assert imp_new.calibration.pixel_width == pytest.approx(0.25)

    # Clearing global calibration restores uncalibrated state.
    ImagePlus.set_global_calibration(None)
    assert ImagePlus.get_global_calibration() is None
    assert imp_existing.calibration.pixel_width == 1.0
    assert imp_new.calibration.pixel_width == 1.0


def test_calibrator_sets_and_clears_global_calibration():
    imp1 = ImagePlus("c1.tif", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
    imp2 = ImagePlus("c2.tif", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
    repaints = []
    imp1.repaint_listener = lambda im: repaints.append(im.title)
    imp2.repaint_listener = lambda im: repaints.append(im.title)
    WindowManager.set_current_image(imp1)
    WindowManager.set_current_image(imp2)

    file_opener.set_show_conflict_message(False)
    plugin = calibrator.Calibrator()
    plugin.setup("", imp1)
    plugin.global1 = False
    plugin.global2 = True
    plugin.choice_index = plugin.inverter_index()
    plugin.unit = "Inverted Gray Value"
    plugin.calibrate(imp1)

    gcal = ImagePlus.get_global_calibration()
    assert gcal is not None
    assert gcal.value_unit == "Inverted Gray Value"
    assert imp2.calibration.value_unit == "Inverted Gray Value"
    assert "c1.tif" in repaints and "c2.tif" in repaints
    assert file_opener.show_conflict_message is True

    # Clearing global calibration via global2=False clears it cleanly.
    plugin2 = calibrator.Calibrator()
    plugin2.setup("", imp1)
    plugin2.global1 = image_plus.get_global_calibration() is not None
    assert plugin2.global1 is True
    plugin2.old_function = imp1.calibration.function
    plugin2.global2 = False
    plugin2.choice_index = 0
    plugin2.unit = "Gray Value"
    plugin2.calibrate(imp1)
    assert ImagePlus.get_global_calibration() is None
    assert imp2.calibration.value_unit == "Gray Value"


def test_scale_dialog_sets_and_clears_global_calibration_and_line_seed():
    imp = ImagePlus("s.tif", np.zeros((1, 1, 1, 32, 32), dtype=np.uint8), GRAY8)
    imp2 = ImagePlus("s2.tif", np.zeros((1, 1, 1, 32, 32), dtype=np.uint8), GRAY8)
    WindowManager.set_current_image(imp)
    WindowManager.set_current_image(imp2)

    macro.set_options("distance=10 known=5 unit=mm global")
    try:
        sd = scale_dialog.ScaleDialog()
        sd.setup("", imp)
        sd.run(None)
    finally:
        macro.set_options(None)

    gcal = ImagePlus.get_global_calibration()
    assert gcal is not None
    assert gcal.pixel_width == pytest.approx(0.5)
    assert gcal.get_unit() == "mm"
    assert imp2.calibration.pixel_width == pytest.approx(0.5)

    # seed_from_roi on LINE ROI uses Line.getRawLength()
    line_roi = Roi(1, 2, 3, 4, type=LINE, bounds=(1.0, 2.0, 4.0, 6.0))
    measured, length_str = scale_dialog.seed_from_roi(line_roi)
    assert measured == pytest.approx(5.0)
    assert length_str == "5.00"

    diag_line = Roi(0, 0, 1, 1, type=LINE, bounds=(0.0, 0.0, 1.0, 1.0))
    m_diag, l_diag = scale_dialog.seed_from_roi(diag_line)
    assert m_diag == pytest.approx(math.sqrt(2.0))
    assert l_diag == "1.41"

    # Uncheck global via macro
    macro.set_options("distance=10 known=5 unit=mm")
    try:
        sd2 = scale_dialog.ScaleDialog()
        sd2.setup("", imp)
        sd2.run(None)
    finally:
        macro.set_options(None)
    assert ImagePlus.get_global_calibration() is None
    assert imp2.calibration.pixel_width == pytest.approx(1.0)


def test_image_properties_sets_and_clears_global_calibration():
    imp = ImagePlus("p.tif", np.zeros((1, 1, 1, 16, 16), dtype=np.uint8), GRAY8)
    imp2 = ImagePlus("p2.tif", np.zeros((1, 1, 1, 16, 16), dtype=np.uint8), GRAY8)
    WindowManager.set_current_image(imp)
    WindowManager.set_current_image(imp2)

    cal = imp.calibration
    cal_orig = cal.copy()
    answers = [1, 1, 1, 0.2, "um", 0.2, "-", 1.0, "-", "0 sec", "0,0,0", False, True]
    image_properties.apply_properties(imp, cal, cal_orig, answers, global1=False)

    gcal = ImagePlus.get_global_calibration()
    assert gcal is not None
    assert gcal.pixel_width == pytest.approx(0.2)
    assert imp2.calibration.pixel_width == pytest.approx(0.2)

    # show_dialog observes global1=True via pending[11]
    macro.set_options("channels=1 slices=1 frames=1 pixel_width=0.2 pixel_height=0.2 voxel_depth=1.0")
    try:
        iprop = image_properties.ImageProperties()
        iprop.setup("", imp)
        iprop.show_dialog(imp)
    finally:
        macro.set_options(None)
    assert iprop.pending[11] is True

    # Clear global calibration
    cal2 = imp.calibration
    cal2_orig = cal2.copy()
    answers_off = [1, 1, 1, 1.0, "pixel", 1.0, "-", 1.0, "-", "0 sec", "0,0,0", False, False]
    image_properties.apply_properties(imp, cal2, cal2_orig, answers_off, global1=True)
    assert ImagePlus.get_global_calibration() is None
    assert imp2.calibration.pixel_width == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 2. ImagePlus.flatten_stack and OverlayCommands completion
# ---------------------------------------------------------------------------


def test_flatten_stack_burns_per_slice_and_all_slice_overlays():
    arr = np.zeros((1, 3, 1, 20, 20), dtype=np.uint8)
    imp = ImagePlus("stk.tif", arr, GRAY8)
    r_all = Roi(2, 2, 4, 4, stroke_color=(255, 0, 0))
    r_all.set_position(0)
    r_s2 = Roi(10, 10, 4, 4, stroke_color=(0, 255, 0))
    r_s2.set_position(2)
    imp.set_overlay([r_all, r_s2])

    imp.flatten_stack()
    assert imp.image_type == COLOR_RGB
    assert imp.bit_depth() == 24
    assert imp.stack_size() == 3
    assert imp.overlay is None

    # Slice 1: r_all drawn at (2, 2), r_s2 NOT drawn at (10, 10)
    assert (imp.planes.plane(0, 0, 0)[2, 2] & 0xFFFFFF) == 0xFF0000
    assert (imp.planes.plane(0, 0, 0)[10, 10] & 0xFFFFFF) == 0x000000
    # Slice 2: both drawn
    assert (imp.planes.plane(0, 1, 0)[2, 2] & 0xFFFFFF) == 0xFF0000
    assert (imp.planes.plane(0, 1, 0)[10, 10] & 0xFFFFFF) == 0x00FF00
    # Slice 3: only r_all drawn
    assert (imp.planes.plane(0, 2, 0)[2, 2] & 0xFFFFFF) == 0xFF0000
    assert (imp.planes.plane(0, 2, 0)[10, 10] & 0xFFFFFF) == 0x000000


def test_flatten_stack_hyperstack_and_overlay_commands_flatten(monkeypatch):
    # HyperStack (nT=2, nZ=2, nC=1)
    arr = np.zeros((2, 2, 1, 16, 16), dtype=np.uint8)
    imp = ImagePlus("hyp.tif", arr, GRAY8)
    r_zt = Roi(3, 3, 4, 4, stroke_color=(0, 0, 255))
    r_zt.set_position(1, 2, 1)  # c=1, z=2, t=1
    imp.set_overlay([r_zt])
    WindowManager.set_current_image(imp)

    monkeypatch.setattr(
        overlay_commands, "setup_dialog",
        lambda _imp, _flags: plugin_filter.DOES_STACKS,
    )
    overlay_commands.flatten()

    assert imp.image_type == COLOR_RGB
    assert imp.overlay is None
    # Drawn at (t=0, z=1) -> z=2, t=1
    assert (imp.planes.plane(0, 1, 0)[3, 3] & 0xFFFFFF) == 0x0000FF
    assert (imp.planes.plane(0, 0, 0)[3, 3] & 0xFFFFFF) == 0x000000
    assert (imp.planes.plane(1, 1, 0)[3, 3] & 0xFFFFFF) == 0x000000

    # Empty overlay raises RuntimeError
    imp_empty = ImagePlus("empty.tif", np.zeros((1, 2, 1, 8, 8), dtype=np.uint8), GRAY8)
    with pytest.raises(RuntimeError, match="non-empty overlay"):
        imp_empty.flatten_stack()


def test_overlay_commands_list_rois_sixteen_columns(monkeypatch):
    imp = ImagePlus("ovl_list.tif", np.zeros((1, 1, 1, 32, 32), dtype=np.uint8), GRAY8)
    rect = Roi(2, 3, 5, 6, name="box", stroke_color=(255, 0, 0), stroke_width=1.5, group=2)
    pt = roi_module.polygon_roi_from_points([10.4], [12.6], POINT, sub_pixel=True)
    arr = Roi(1, 1, 8, 8, type=LINE, subtype=roi_decoder.SUBTYPE_ARROW,
              bounds=(1.0, 1.0, 9.0, 9.0))
    imp.set_overlay([rect, pt, arr])
    WindowManager.set_current_image(imp)

    captured = []

    class _FakeTextWindow:
        def __init__(self, title, headings, lines, width, height):
            self.title = title
            self.panel = text_panel.TextPanel()
            self.panel.set_column_headings(headings)
            for line in lines:
                self.panel.append(line)
            WindowManager.add_window(self)

        def get_title(self):
            return self.title

        def get_text_panel(self):
            return self.panel

        def set_column_headings(self, headings):
            self.panel.set_column_headings(headings)

        def update_display(self):
            pass

        def scroll_to_top(self):
            pass

    monkeypatch.setattr(
        text_window, "show_listener",
        lambda title, headings, lines, w, h: (
            captured.append(_FakeTextWindow(title, headings, lines, w, h)) or captured[-1]
        ),
    )
    overlay_commands.list_()
    assert len(captured) == 1
    win = captured[0]
    assert win.title == "Overlay Elements of ovl_list.tif"
    headings = win.panel.get_column_headings().split("\t")[1:]
    expected = [
        "Index", "Name", "Type", "Group", "X", "Y", "Width", "Height",
        "Points", "Color", "Fill", "LWidth", "Pos", "C", "Z", "T",
    ]
    assert headings == expected
    assert win.panel.get_line_count() == 3
    row0 = dict(zip(expected, win.panel.get_line(0).split("\t")[1:]))
    row1 = dict(zip(expected, win.panel.get_line(1).split("\t")[1:]))
    row2 = dict(zip(expected, win.panel.get_line(2).split("\t")[1:]))
    assert row0["Name"] == "box" and row0["Type"] == "Rectangle"
    assert row0["Group"] == "2" and row0["LWidth"] == "1.5"
    assert row1["Type"] == "Point" and row1["X"] == "10" and row1["Y"] == "13"
    assert row2["X"] == "9" and row2["Y"] == "9"


def test_crop_points_and_overlay_commands_measure_point_roi():
    pts = roi_module.polygon_roi_from_points(
        [5, 15, 25, 16], [5, 15, 25, 16], POINT, sub_pixel=False
    )
    pts.name = "spots"
    rect = Roi(10, 10, 10, 10)
    cropped = roi_module.crop_points(pts, rect)
    assert cropped is not None
    assert cropped.type == POINT
    assert cropped.xs == (15, 16)
    assert cropped.ys == (15, 16)
    assert cropped.name == "spots"

    # Oval mask clipping excludes bounding-box corner (0, 0)
    oval = Roi(0, 0, 20, 20, type=OVAL)
    corner_and_center = roi_module.polygon_roi_from_points(
        [0, 10], [0, 10], POINT, sub_pixel=False
    )
    cropped_oval = roi_module.crop_points(corner_and_center, oval)
    assert cropped_oval is not None
    assert cropped_oval.xs == (10,) and cropped_oval.ys == (10,)

    # Disjoint -> None
    assert roi_module.crop_points(pts, Roi(40, 40, 5, 5)) is None

    # OverlayCommands.measure with PointRoi inside area ROI reaches Analyzer.measurePoint,
    # which Batch 33 (`B33-2`) built, and restores imp.roi afterward.
    from pyfiji.ij1 import analyzer as analyzer_mod, results_table as rt_mod
    imp = ImagePlus("pts.tif", np.zeros((1, 1, 1, 32, 32), dtype=np.uint8), GRAY8)
    imp.set_overlay([pts])
    imp.roi = Roi(24, 24, 6, 6)
    WindowManager.set_current_image(imp)
    saved_rt = analyzer_mod.get_results_table()
    rt = rt_mod.ResultsTable()
    analyzer_mod.set_results_table(rt)
    try:
        overlay_commands.measure()
        assert imp.roi == Roi(24, 24, 6, 6)
        assert rt.size() >= 1
    finally:
        analyzer_mod.set_results_table(saved_rt)

    # Disjoint point set crops to None and skips Analyzer without measuring whole image.
    imp.roi = Roi(0, 0, 2, 2)
    overlay_commands.measure()
    assert imp.roi == Roi(0, 0, 2, 2)


def test_to_roi_manager_sets_show_all_slice_only():
    prefs.set(prefs.SHOW_ALL_SLICE_ONLY, False)
    assert prefs.get(prefs.SHOW_ALL_SLICE_ONLY) is False
    assert prefs.show_all_slice_only is False

    imp = ImagePlus("rm.tif", np.zeros((1, 5, 1, 16, 16), dtype=np.uint8), GRAY8)
    ovl = []
    for pos in (1, 2, 3, 4):
        r = Roi(1, 1, 4, 4)
        r.set_position(pos)
        ovl.append(r)
    imp.set_overlay(ovl)
    WindowManager.set_current_image(imp)

    overlay_commands.to_roi_manager()
    assert prefs.get(prefs.SHOW_ALL_SLICE_ONLY) is True
    assert prefs.show_all_slice_only is True
    assert imp.overlay is None
    rm = roi_manager.get_instance2()
    assert rm is not None and rm.get_count() == 4


# ---------------------------------------------------------------------------
# 3. Roi.translate fractional/subpixel & Roi.line_area_mask polyline/freeline
# ---------------------------------------------------------------------------


def test_roi_translate_subpixel_and_fractional_offsets():
    # Rectangle promoted to subpixel on fractional translate
    rect = Roi(10, 12, 8, 6)
    rect.translate(1.5, 2.25)
    assert rect.sub_pixel is True
    assert rect.float_bounds() == pytest.approx((11.5, 14.25, 8.0, 6.0))
    # Subsequent integer translate preserves subpixel offset
    rect.translate(2, -1)
    assert rect.float_bounds() == pytest.approx((13.5, 13.25, 8.0, 6.0))

    # Polygon fractional translate shifts vertices and bounds
    poly = roi_module.polygon_roi_from_points([4, 10, 7], [4, 4, 9], POLYGON, sub_pixel=False)
    poly.translate(0.5, -0.25)
    assert poly.sub_pixel is True
    assert poly.xs == pytest.approx((4.5, 10.5, 7.5))
    assert poly.ys == pytest.approx((3.75, 3.75, 8.75))

    # PointRoi fractional translate
    pt = roi_module.polygon_roi_from_points([5, 8], [6, 9], POINT, sub_pixel=False)
    pt.translate(0.25, 0.75)
    assert pt.sub_pixel is True
    assert pt.xs == pytest.approx((5.25, 8.25))
    assert pt.ys == pytest.approx((6.75, 9.75))

    # Reversed-endpoint Line ROI fractional translate shifts both endpoints identically
    line = Roi(2, 4, 8, 6, type=LINE, bounds=(10.0, 10.0, 2.0, 4.0))
    line.translate(0.5, -1.5)
    assert roi_module.line_ends(line) == pytest.approx((10.5, 8.5, 2.5, 2.5))


def test_line_area_mask_polyline_and_freeline():
    poly_line = roi_module.polygon_roi_from_points(
        [4, 14, 14], [4, 4, 14], POLYLINE, sub_pixel=False
    )
    poly_line.set_stroke_width(3.0)
    x0, y0, mask = roi_module.line_area_mask(poly_line)
    assert mask.dtype == np.uint8
    assert mask.any()
    # Both horizontal segment around y=4 and vertical segment around x=14 must be filled.
    assert mask[4 - y0, 9 - x0] == 255
    assert mask[9 - y0, 14 - x0] == 255

    free_line = roi_module.polygon_roi_from_points(
        [2, 6, 10, 14], [2, 5, 7, 12], FREELINE, sub_pixel=False
    )
    free_line.set_stroke_width(2.0)
    fx0, fy0, fmask = roi_module.line_area_mask(free_line)
    assert fmask.dtype == np.uint8
    assert fmask.any()
    assert fmask[5 - fy0, 6 - fx0] == 255


# ---------------------------------------------------------------------------
# 4. Retired-refusal, headless, and LF line-ending checks
# ---------------------------------------------------------------------------


def test_zero_not_transcribed_and_headless_and_lf():
    for rel in ("src/pyfiji/ij1/calibrator.py", "src/pyfiji/ij1/scale_dialog.py"):
        src = (WORKTREE_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src)
        raises = [
            n for n in ast.walk(tree)
            if isinstance(n, ast.Raise)
            and n.exc is not None
            and "NotTranscribed" in ast.dump(n.exc)
        ]
        assert raises == [], f"{rel} still raises NotTranscribed"

    assert overlay_commands.NOT_TRANSCRIBED == {}
    assert not hasattr(calibrator, "GLOBAL_CALIBRATION_ABSENT")
    assert not hasattr(scale_dialog, "GLOBAL_CALIBRATION_ABSENT")
    assert not hasattr(scale_dialog, "RAW_LENGTH_ABSENT")
    assert not hasattr(image_properties, "GLOBAL_CALIBRATION_ABSENT")

    # Verify ij1 modules import and execute headlessly without pulling in PySide6.
    subprocess.check_call(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "from pyfiji.ij1 import calibrator, image_plus, image_properties, "
                "overlay_commands, prefs, roi, scale_dialog; "
                "assert 'PySide6' not in sys.modules"
            ),
        ],
        cwd=str(WORKTREE_ROOT),
        env={**os.environ, "PYTHONPATH": str(WORKTREE_ROOT / "src")},
    )

    write_set = (
        "src/pyfiji/ij1/image_plus.py",
        "src/pyfiji/ij1/prefs.py",
        "src/pyfiji/ij1/calibrator.py",
        "src/pyfiji/ij1/scale_dialog.py",
        "src/pyfiji/ij1/image_properties.py",
        "src/pyfiji/ij1/overlay_commands.py",
        "src/pyfiji/ij1/roi.py",
        "tests/test_globalcal_overlay_roi_b32.py",
    )
    for rel in write_set:
        raw = (WORKTREE_ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, f"{rel} contains CRLF line endings"
