"""Batch 36 (`B36-5`): GenericDialog event-source plumbing, TextArea caret/scrollbars,
and the six listener/snippet transcriptions that depended on them.
"""
from __future__ import annotations

import ast
import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import (
    batch_processor,
    concatenator,
    generic_dialog,
    image_properties,
    macro,
    roi_enlarger,
    specify_roi,
    startup,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. GenericDialog: TextArea scrollbars, caret/insert, event plumbing, #18
# ---------------------------------------------------------------------------

def test_add_text_areas_scrollbars_suffixes_and_asymmetric_listener():
    gd1 = generic_dialog.GenericDialog("t")
    gd1.add_text_areas("abcSCROLLBARS_BOTH", "def", 10, 20)
    assert gd1.text_area1.text == "abc"
    assert gd1.text_area1.scrollbars == generic_dialog.GenericDialog.SCROLLBARS_BOTH
    assert gd1.text_area2.text == "def"
    assert gd1.text_area2.scrollbars == generic_dialog.GenericDialog.SCROLLBARS_BOTH
    assert gd1.text_area1.text_listener == gd1.text_value_changed
    assert gd1.text_area2.text_listener is None
    assert gd1.text_area2.text_listeners == []

    gd2 = generic_dialog.GenericDialog("t2")
    gd2.add_text_areas("xyzSCROLLBARS_VERTICAL_ONLY", None, 5, 10)
    assert gd2.text_area1.text == "xyz"
    assert gd2.text_area1.scrollbars == generic_dialog.GenericDialog.SCROLLBARS_VERTICAL_ONLY
    assert gd2.text_area2 is None

    gd3 = generic_dialog.GenericDialog("t3")
    gd3.add_text_areas("plain", "right", 5, 10)
    assert gd3.text_area1.scrollbars == generic_dialog.GenericDialog.SCROLLBARS_NONE
    # Layout metrics are unaffected by scrollbars (:281-286)
    assert gd1.text_area1.preferred_size(None) == generic_dialog.text_area_size(10, 20)
    assert gd3.text_area1.preferred_size(None) == generic_dialog.text_area_size(5, 10)


def test_text_area_caret_position_and_insert():
    gd = generic_dialog.GenericDialog("t")
    gd.add_text_areas("hello world", None, 5, 20)
    ta = gd.get_text_area1()
    assert ta.get_caret_position() == 0
    ta.set_caret_position(6)
    assert ta.get_caret_position() == 6
    ta.insert("ij1 ", ta.get_caret_position())
    assert ta.text == "hello ij1 world"
    assert ta.get_caret_position() == 10
    ta.set_caret_position(999)
    assert ta.get_caret_position() == len("hello ij1 world")
    with pytest.raises(ValueError):
        ta.set_caret_position(-1)


def test_text_area1_notifies_dialog_listeners_and_text_area2_does_not():
    seen = []

    class _Listener:
        def dialog_item_changed(self, dialog, event):
            seen.append((dialog, generic_dialog.event_source(event)))
            return True

    gd = generic_dialog.GenericDialog("t")
    gd.add_text_areas("left", "right", 5, 10)
    gd.add_dialog_listener(_Listener())

    gd.notify_text_listeners(gd.text_area2)
    assert seen == []

    gd.notify_text_listeners(gd.text_area1)
    assert len(seen) == 1
    assert seen[0][0] is gd
    assert seen[0][1] is gd.text_area1


def test_dialog_event_source_and_slider_text_listener_plumbing():
    assert generic_dialog.event_source(None) is None
    cell = generic_dialog.Cell("TextField", 0, 0, 1, generic_dialog.WEST, (0, 0, 0, 0), text="10")
    ev = generic_dialog.TextEvent(source=cell)
    assert ev.get_source() is cell
    assert generic_dialog.event_source(ev) is cell
    assert generic_dialog.event_source(cell) is cell

    gd = generic_dialog.GenericDialog("s")
    tf = gd.add_slider("Angle:", -90, 90, 15.0, 0.1)
    tf.text = "30.0"
    gd.notify_text_listeners(tf)
    assert gd.slider[0].selected == 300


def test_critical_peer_metric_refusals_preserved():
    with pytest.raises(NotTranscribed):
        generic_dialog.peer_row_height(("SansSerif", 9))
    with pytest.raises(NotTranscribed):
        generic_dialog.multi_line_label_size("a\nb", lambda s, f=None: 7 * len(s), ("SansSerif", 9))
    with pytest.raises(NotTranscribed):
        generic_dialog.text_area_size(10, 20, ("SansSerif", 17))
    with pytest.raises(NotTranscribed):
        generic_dialog.Cell("Unknown", 0, 0, 1, generic_dialog.WEST, (0, 0, 0, 0)).preferred_size(None)

    gd = generic_dialog.GenericDialog("overflow")
    gd.add_message("A message that is much wider than zero columns")
    gd._add_buttons()
    w, h = gd.layout(lambda s, f=None: 7 * len(s))
    assert w >= 7 * len("A message that is much wider than zero columns") and h > 0


# ---------------------------------------------------------------------------
# 2. BatchProcessor: 14 snippets + TimeStamp.ijm
# ---------------------------------------------------------------------------

def test_batch_processor_inserts_all_14_snippets_and_timestamp_at_caret():
    assert not hasattr(batch_processor, "SNIPPET_ABSENT")
    assert not hasattr(batch_processor, "_refuse_snippet")

    macro.set_options(" ")
    try:
        proc = batch_processor.BatchProcessor()
        proc.show_dialog()
        choice = proc.gd.get_choices()[1]
        ta = proc.gd.get_text_area1()

        # [Select from list] inserts nothing
        choice.select(0)
        proc.gd.notify_item_listeners(choice)
        assert ta.text == ""

        # Every inline snippet inserts exact code at caret
        for name, expected in batch_processor.CODE_SNIPPETS.items():
            ta.set_text("PRE|POST")
            ta.set_caret_position(4)
            choice.select(name)
            proc.gd.notify_item_listeners(choice)
            assert ta.text == "PRE|" + expected + "POST", name

        # Timestamp loads TimeStamp.ijm
        ta.set_text("")
        ta.set_caret_position(0)
        choice.select("Timestamp")
        proc.gd.notify_item_listeners(choice)
        assert ta.text == batch_processor.TIME_STAMP_MACRO
        assert "drawString(s, x, y);" in ta.text
        assert batch_processor.open_macro_from_jar("MissingMacro.ijm") is None
    finally:
        macro.set_options(None)


# ---------------------------------------------------------------------------
# 3. Startup: item_state_changed inserts startup macro templates
# ---------------------------------------------------------------------------

def test_startup_inserts_all_code_snippets_at_caret():
    macro.set_options("text1=[] ")
    try:
        s = startup.Startup()
        s.show_dialog()
        choice = s.gd.get_choices()[0]
        ta = s.gd.get_text_area1()

        # [Select from list] is a no-op
        choice.select(0)
        s.gd.notify_item_listeners(choice)
        assert ta.text == ""

        for label, snippet in startup.SNIPPETS.items():
            ta.set_text("START\nEND")
            ta.set_caret_position(6)
            choice.select(label)
            s.gd.notify_item_listeners(choice)
            assert ta.text == "START\n" + snippet + "END", label
    finally:
        macro.set_options(None)


# ---------------------------------------------------------------------------
# 4. Concatenator: item_state_changed updates Choice widgets cleanly
# ---------------------------------------------------------------------------

def test_concatenator_item_state_changed_updates_choices_and_enabled_flags(monkeypatch):
    WindowManager.reset()
    a = ImagePlus("A", np.zeros((4, 4), np.uint8))
    b = ImagePlus("B", np.zeros((4, 4), np.uint8))
    c = ImagePlus("C", np.zeros((4, 4), np.uint8))
    for imp in (a, b, c):
        WindowManager.add_image(imp)

    captured = {}

    def fake_show(gd):
        captured["gd"] = gd
        # Toggle All_open windows ON via notify_item_listeners
        all_cbx = gd.get_checkboxes()[0]
        all_cbx.set_state(True)
        gd.notify_item_listeners(all_cbx)
        assert [ch.selected for ch in gd.get_choices()] == [0, 1, 2, 3]
        assert all(ch.enabled is False for ch in gd.get_choices())

        # Toggle All_open windows OFF
        all_cbx.set_state(False)
        gd.notify_item_listeners(all_cbx)
        assert all(ch.enabled is True for ch in gd.get_choices())

        # Pick "-- None --" in Image3 (index 2) -> Image4 forced to "-- None --" and disabled
        ch3 = gd.get_choices()[2]
        ch4 = gd.get_choices()[3]
        ch3.select(concatenator.NONE)
        gd.notify_item_listeners(ch3)
        assert ch3.enabled is True
        assert ch4.get_selected_item() == concatenator.NONE
        assert ch4.enabled is False

        # Pick "C" in Image3 -> Image4 re-enabled
        ch3.select("C")
        gd.notify_item_listeners(ch3)
        assert ch4.enabled is True
        gd.was_canceled = True

    monkeypatch.setattr(generic_dialog.GenericDialog, "layout", lambda self, measure=None: (300, 200))
    monkeypatch.setattr(generic_dialog, "show_listener", fake_show)
    try:
        conc = concatenator.Concatenator()
        assert conc.show_dialog() is False
        assert len(captured["gd"].get_choices()) == 4
    finally:
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 5. ImageProperties: split_lines + text_value_changed
# ---------------------------------------------------------------------------

def test_image_properties_split_lines_and_retired_not_transcribed():
    src = (ROOT / "src" / "pyfiji" / "ij1" / "image_properties.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    raises = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Raise)
        and isinstance(n.exc, ast.Call)
        and getattr(n.exc.func, "id", None) == "NotTranscribed"
    ]
    assert raises == []

    assert image_properties.split("", "\n") == ()
    assert image_properties.split("a\r\nb\nc\rd\n", "\n") == ("a", "b", "c", "d")
    assert image_properties.split("a\n\nb", "\n") == ("a", "", "b")
    assert image_properties.split("\n", "\n") == ("",)


def test_image_properties_text_value_changed_duplication_and_unit_rescaling(monkeypatch):
    imp = ImagePlus("props.tif", np.zeros((2, 8, 8), np.uint8))
    cal = Calibration()
    cal.set_unit("µm")
    cal.pixel_width = 1.0
    cal.pixel_height = 1.0
    cal.pixel_depth = 1.0
    imp.set_calibration(cal)

    observed = {}

    def fake_show(gd):
        observed["gd"] = gd
        # 1. Typing Pixel_width duplicates into height & depth
        plugin.pixel_width_field.text = "2.5"
        gd.notify_text_listeners(plugin.pixel_width_field)
        assert plugin.pixel_height_field.text == "2.5"
        assert plugin.pixel_depth_field.text == "2.5"

        # 2. Diverging Pixel_height stops duplication permanently
        plugin.pixel_height_field.text = "3.0"
        gd.notify_text_listeners(plugin.pixel_height_field)
        plugin.pixel_width_field.text = "4.0"
        gd.notify_text_listeners(plugin.pixel_width_field)
        assert plugin.pixel_height_field.text == "3.0"
        assert plugin.pixel_depth_field.text == "2.5"

        # 3. Changing unit from µm to mm rescales width/height/depth fields
        unit_field = gd.get_string_fields()[0]
        unit_field.text = "mm"
        gd.notify_text_listeners(unit_field)
        assert plugin.pixel_width_field.text == "0.0040000"
        assert plugin.pixel_height_field.text == "0.0030000"
        assert plugin.pixel_depth_field.text == "0.0025000"
        gd.was_canceled = True

    monkeypatch.setattr(generic_dialog.GenericDialog, "layout", lambda self, measure=None: (300, 200))
    monkeypatch.setattr(generic_dialog, "show_listener", fake_show)
    plugin = image_properties.ImageProperties()
    plugin.setup("", imp)
    plugin.run()
    assert "gd" in observed


# ---------------------------------------------------------------------------
# 6. RoiEnlarger & SpecifyROI: dialog_item_changed with event.source plumbing
# ---------------------------------------------------------------------------

def test_roi_enlarger_dialog_item_changed_uses_event_source(monkeypatch):
    assert not hasattr(roi_enlarger, "NO_EVENT_SOURCE")
    imp = ImagePlus("scaled.tif", np.zeros((32, 32), np.uint8))
    cal = Calibration()
    cal.set_unit("µm")
    cal.pixel_width = 0.5
    cal.pixel_height = 0.25  # xy scale differs -> exercises update_warning too
    imp.set_calibration(cal)

    def fake_show(gd):
        cb = gd.get_checkboxes()[0]
        nf = gd.get_numeric_fields()[0]
        assert nf.text == "7.50"
        assert "µm" in plugin.units_label.text
        assert "WARNING" in gd.get_message().text

        # Toggle to pixel units
        cb.set_state(True)
        gd.notify_item_listeners(cb)
        assert nf.text == "15"
        assert plugin.units_label.text == "pixels"
        assert gd.get_message().text == " \n "

        # Toggle back to calibrated units
        cb.set_state(False)
        gd.notify_item_listeners(cb)
        assert nf.text == "7.50"
        assert plugin.units_label.text == "µm"
        assert "WARNING" in gd.get_message().text
        gd.was_canceled = True

    monkeypatch.setattr(generic_dialog.GenericDialog, "layout", lambda self, measure=None: (300, 200))
    monkeypatch.setattr(generic_dialog, "show_listener", fake_show)
    plugin = roi_enlarger.RoiEnlarger()
    plugin.default_distance = 15.0
    plugin.default_use_pixels = False
    assert math_isnan(plugin.show_dialog(imp, 15.0))


def math_isnan(val):
    return val != val


def test_specify_roi_dialog_item_changed_uses_event_source(monkeypatch):
    assert not hasattr(specify_roi, "NO_EVENT_SOURCE")
    saved = (
        specify_roi.width, specify_roi.height, specify_roi.x_roi, specify_roi.y_roi,
        specify_roi.oval, specify_roi.square, specify_roi.centered, specify_roi.scaled_units,
    )
    try:
        specify_roi.width = 10.0
        specify_roi.height = 20.0
        specify_roi.x_roi = 5.0
        specify_roi.y_roi = 6.0
        specify_roi.oval = False
        specify_roi.square = False
        specify_roi.centered = False
        specify_roi.scaled_units = False

        imp = ImagePlus("spec.tif", np.zeros((100, 100), np.uint8))
        cal = Calibration()
        cal.set_unit("mm")
        cal.pixel_width = 2.0
        cal.pixel_height = 2.0
        imp.set_calibration(cal)

        def fake_show(gd):
            nfs = gd.get_numeric_fields()
            cbs = gd.get_checkboxes()

            # 1. Constrain square/circle averages width & height
            cbs[specify_roi.SQUARE].set_state(True)
            gd.notify_item_listeners(cbs[specify_roi.SQUARE])
            assert nfs[specify_roi.WIDTH].text == "15"
            assert nfs[specify_roi.HEIGHT].text == "15"

            # 2. Editing width in square mode syncs height
            nfs[specify_roi.WIDTH].text = "24"
            gd.notify_text_listeners(nfs[specify_roi.WIDTH])
            assert nfs[specify_roi.HEIGHT].text == "24"

            # 3. Centered shifts x, y by +0.5 * width/height
            cbs[specify_roi.CENTERED].set_state(True)
            gd.notify_item_listeners(cbs[specify_roi.CENTERED])
            assert nfs[specify_roi.X_ROI].text == "17"
            assert nfs[specify_roi.Y_ROI].text == "18"

            # 4. Scaled units multiplies width/height by pixelWidth and converts origin
            cbs[specify_roi.SCALED_UNITS].set_state(True)
            gd.notify_item_listeners(cbs[specify_roi.SCALED_UNITS])
            assert nfs[specify_roi.WIDTH].text == "48.00"
            assert nfs[specify_roi.HEIGHT].text == "48.00"
            assert nfs[specify_roi.X_ROI].text == "34.00"
            assert nfs[specify_roi.Y_ROI].text == "36.00"

            gd.was_canceled = True

        monkeypatch.setattr(generic_dialog.GenericDialog, "layout", lambda self, measure=None: (300, 250))
        monkeypatch.setattr(generic_dialog, "show_listener", fake_show)
        plugin = specify_roi.SpecifyROI()
        plugin.imp = imp
        plugin.stack_size = 1
        plugin.show_dialog()
    finally:
        (
            specify_roi.width, specify_roi.height, specify_roi.x_roi, specify_roi.y_roi,
            specify_roi.oval, specify_roi.square, specify_roi.centered, specify_roi.scaled_units,
        ) = saved
