"""Tests for Ruling R2 (#650) `Overlay` wiring in downstream `ij1` callers."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (analyzer, calibration_bar, colors, executer,
                        gel_analyzer, overlay_labels, particle_analyzer,
                        roi_manager, toolbar)
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.image_processor import NO_LUT_UPDATE
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import COMPOSITE, Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_state(sample_row_state):
    """Reset module statics touched by downstream overlay callers."""
    saved_gel = (gel_analyzer.gel, gel_analyzer.overlay,
                 gel_analyzer.n_lanes, gel_analyzer.save_id)
    saved_draw_labels = analyzer._draw_labels
    saved_default_ovl = overlay_labels.default_overlay.duplicate()
    saved_cb_statics = dict(calibration_bar.STATICS)
    saved_tool = toolbar.get_tool_id()
    WindowManager.reset()
    roi_manager.reset_statics()
    yield
    (gel_analyzer.gel, gel_analyzer.overlay,
     gel_analyzer.n_lanes, gel_analyzer.save_id) = saved_gel
    analyzer.draw_labels(saved_draw_labels)
    overlay_labels.default_overlay = saved_default_ovl
    calibration_bar.STATICS.clear()
    calibration_bar.STATICS.update(saved_cb_statics)
    toolbar.set_current(saved_tool)
    roi_manager.reset_statics()
    WindowManager.reset()


def _binary_two_blobs() -> ImagePlus:
    plane = np.zeros((16, 16), dtype=np.uint8)
    plane[2:5, 2:5] = 255
    plane[9:13, 9:13] = 255
    imp = ImagePlus.from_array("blobs.tif", plane)
    imp.set_threshold(128.0, 255.0, NO_LUT_UPDATE)
    return imp


# ---------------------------------------------------------------------------
# 1. ParticleAnalyzer.draw_outline
# ---------------------------------------------------------------------------

def test_particle_analyzer_draw_outline_wires_overlay_properties():
    imp = _binary_two_blobs()
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options("Analyze Particles...", "clear overlay", imp)

    ovl = imp.overlay
    assert isinstance(ovl, Overlay)
    assert ovl.size() == 2
    assert ovl.get_draw_labels() is True
    assert ovl.get_label_font() == (
        "SansSerif", "PLAIN", particle_analyzer.DEFAULT_FONT_SIZE)
    assert ovl.is_draggable() is False
    assert {r.stroke_color for r in ovl} == {particle_analyzer.CYAN}


# ---------------------------------------------------------------------------
# 2. GelAnalyzer.update_roi_list
# ---------------------------------------------------------------------------

def test_gel_analyzer_update_roi_list_wires_overlay_properties():
    imp = ImagePlus.from_array("gel.tif", np.zeros((32, 32), dtype=np.uint8))
    gel_analyzer.gel = imp
    gel_analyzer.overlay = None

    gel_analyzer.GelAnalyzer.update_roi_list((2, 3, 6, 10))
    ovl = imp.overlay
    assert isinstance(ovl, Overlay)
    assert ovl is gel_analyzer.overlay
    assert ovl.size() == 1
    assert ovl.get_draw_labels() is True
    assert ovl.get_label_color() == colors.WHITE
    assert ovl.get_draw_backgrounds() is True

    gel_analyzer.GelAnalyzer.update_roi_list((12, 3, 6, 10))
    assert ovl.size() == 2
    assert imp.overlay is ovl


# ---------------------------------------------------------------------------
# 3. Analyzer.add_roi_to_overlay
# ---------------------------------------------------------------------------

def test_analyzer_add_roi_to_overlay_transcribed_and_wired():
    assert "overlay" not in analyzer.NOT_TRANSCRIBED

    imp = ImagePlus.from_array("meas.tif", np.full((16, 16), 10, dtype=np.uint8))
    imp.roi = Roi(2, 2, 4, 4)
    rt = ResultsTable()
    a = analyzer.Analyzer(imp, analyzer.AREA | analyzer.ADD_TO_OVERLAY, rt)

    analyzer.draw_labels(True)
    a.run(imp.processor())

    ovl = imp.overlay
    assert isinstance(ovl, Overlay)
    assert ovl.size() == 1
    assert ovl.get(0).name == "1"
    assert imp.roi.name is None, "cloned before naming"
    assert ovl.get_draw_labels() is True
    assert ovl.get_draw_names() is True
    assert ovl.get_label_color() == colors.WHITE
    assert ovl.get_draw_backgrounds() is True


def test_analyzer_add_roi_to_overlay_respects_draw_labels_false_and_stack_position():
    stack = ImagePlus.from_array("stack.tif", np.zeros((1, 3, 1, 16, 16), dtype=np.uint8))
    stack.set_slice(2)
    stack.roi = Roi(1, 1, 3, 3, name="keep-me")
    rt = ResultsTable()
    a = analyzer.Analyzer(stack, analyzer.ADD_TO_OVERLAY, rt)

    analyzer.draw_labels(False)
    a.add_roi_to_overlay()

    ovl = stack.overlay
    assert isinstance(ovl, Overlay)
    assert ovl.size() == 1
    assert ovl.get(0).name == "keep-me"
    assert ovl.get(0).position == 2
    assert ovl.get_draw_labels() is False
    assert ovl.get_draw_names() is True
    assert ovl.get_label_color() == colors.WHITE
    assert ovl.get_draw_backgrounds() is True

    # Hyperstack branch (:125-126)
    hyper = ImagePlus.from_array(
        "hyper.tif", np.zeros((2, 3, 2, 16, 16), dtype=np.uint8))
    hyper.set_position(2, 3, 2)
    hyper.roi = Roi(0, 0, 2, 2, name="h")
    a_h = analyzer.Analyzer(hyper, analyzer.ADD_TO_OVERLAY, ResultsTable())
    a_h.add_roi_to_overlay()
    h_roi = hyper.overlay.get(0)
    assert (h_roi.c_position(), h_roi.z_position(), h_roi.t_position()) == (0, 3, 2)


def test_analyzer_add_roi_to_overlay_brush_composite_deletes_roi(monkeypatch):
    imp = ImagePlus.from_array("brush.tif", np.zeros((16, 16), dtype=np.uint8))
    comp = Roi(2, 2, 4, 4)
    comp.type = COMPOSITE
    imp.roi = comp
    toolbar.set_current(toolbar.OVAL)
    monkeypatch.setattr(toolbar, "get_brush_size", lambda: 15, raising=False)

    a = analyzer.Analyzer(imp, analyzer.ADD_TO_OVERLAY, ResultsTable())
    a.add_roi_to_overlay()

    assert imp.overlay.size() == 1
    assert imp.roi is None


# ---------------------------------------------------------------------------
# 4. RoiManager.new_overlay, set_overlay, move_rois_to_overlay
# ---------------------------------------------------------------------------

def test_roi_manager_new_overlay_and_move_rois_to_overlay():
    rm = roi_manager.RoiManager()
    rm.labels_state = True
    overlay_labels.default_overlay = Overlay()

    fresh = rm.new_overlay()
    assert isinstance(fresh, Overlay)
    assert fresh.get_draw_labels() is True
    assert fresh.get_label_color() == colors.WHITE
    assert fresh.get_draw_backgrounds() is True
    assert fresh.get_draw_names() is False

    # Template from set_overlay is preserved and copied into new_overlay & move_rois_to_overlay
    src = Overlay([Roi(1, 1, 5, 5, name="r1")])
    src.draw_labels(False)
    src.draw_names(True)
    src.draw_backgrounds(False)
    src.set_label_color(colors.RED)
    src.set_label_font(("SansSerif", "BOLD", 14), True)

    imp_src = ImagePlus.from_array("src.tif", np.zeros((32, 32), dtype=np.uint8))
    WindowManager.add_image(imp_src)
    WindowManager.set_current_image(imp_src)
    rm.set_overlay(src)

    assert isinstance(rm.overlay_template, Overlay)
    assert rm.overlay_template.size() == 0
    assert rm.overlay_template.get_draw_labels() is False
    assert rm.overlay_template.get_draw_names() is True
    assert rm.overlay_template.get_label_color() == colors.RED
    assert rm.overlay_template.get_label_font() == ("SansSerif", "BOLD", 14)
    assert rm.overlay_template.scalable_labels() is True

    # set_overlay called set_edit_mode(None, True), turning labels_state True
    from_tpl = rm.new_overlay()
    assert from_tpl.get_draw_labels() is True
    assert from_tpl.get_draw_names() is True
    assert from_tpl.get_draw_backgrounds() is False
    assert from_tpl.get_label_color() == colors.RED
    assert from_tpl.get_label_font() == ("SansSerif", "BOLD", 14)
    assert from_tpl.scalable_labels() is True

    dst = ImagePlus.from_array("dst.tif", np.zeros((32, 32), dtype=np.uint8))
    rm.move_rois_to_overlay(dst)
    assert isinstance(dst.overlay, Overlay)
    assert dst.overlay.size() == 1
    assert dst.overlay.get_draw_labels() is False, ":2698-2699 copies template draw_labels"
    assert dst.overlay.get_draw_names() is True
    assert dst.overlay.get_label_color() == colors.RED


# ---------------------------------------------------------------------------
# 5. CalibrationBar
# ---------------------------------------------------------------------------

def test_calibration_bar_sets_and_clears_is_calibration_bar(monkeypatch):
    imp = ImagePlus.from_array("cb.tif", np.arange(256, dtype=np.uint8).reshape(16, 16))
    bar = calibration_bar.CalibrationBar()
    bar.imp = imp
    bar.stats = calibration_bar.statistics_of(imp)
    bar.cal = imp.calibration

    ovl = bar.draw_bar_as_overlay(imp, 1, 1)
    assert isinstance(ovl, Overlay)
    assert imp.overlay is ovl
    assert ovl.is_calibration_bar() is True

    # Cancel arm (:117-121) clears is_calibration_bar and removes |CB| elements
    imp.overlay.add(Roi(0, 0, 2, 2), "user-roi")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    bar.imp = imp
    monkeypatch.setattr(bar, "show_dialog", lambda: False)
    monkeypatch.setattr(bar, "update_color_bar", lambda: None)
    bar.run("")
    assert imp.overlay.is_calibration_bar() is False
    assert [r.name for r in imp.overlay] == ["user-roi"]

    # Separate-image arm (:137-153) clears is_calibration_bar on original's overlay
    bar.draw_bar_as_overlay(imp, 1, 1)
    assert imp.overlay.is_calibration_bar() is True
    bar.flatten = False
    bar.location = calibration_bar.LOCATIONS[calibration_bar.SEPARATE_IMAGE]
    monkeypatch.setattr(bar, "show_dialog", lambda: True)
    monkeypatch.setattr(calibration_bar.IJ, "is_macro", lambda: False)
    monkeypatch.setattr(ImagePlus, "show", lambda self: None)
    bar.run("")
    assert imp.overlay.is_calibration_bar() is False
    assert [r.name for r in imp.overlay] == ["user-roi"]
