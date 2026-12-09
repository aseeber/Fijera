"""Regression and integration coverage for Brief B34-3 (macro, ROI, clipboard)."""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    batch_processor,
    clipboard,
    color_processor,
    editor,
    functions as functions_module,
    generic_dialog,
    ij as ij_mod,
    image_plus,
    image_processor,
    macro,
    macro_builtins_image_io as mb_io,
    open_dialog,
    options,
    orthogonal_views,
    prefs,
    results_table,
    roi as roi_module,
    roi_manager,
    selection,
    text_panel,
    text_window,
    toolbar,
)
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.orthogonal_views import Orthogonal_Views
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.roi_manager import RoiManager
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _reset_b34_3_state():
    saved_clip = clipboard.system_clipboard
    saved_text_clip = clipboard._text_clipboard
    saved_str_clip = functions_module._STRING_CLIPBOARD
    saved_str_clip_local = functions_module._STRING_CLIPBOARD_LOCAL
    saved_ed_listener = editor.show_listener
    saved_gd_listener = generic_dialog.show_listener
    saved_gd_measurer = generic_dialog.measurer
    saved_od_listener = open_dialog.show_listener
    saved_tw_listener = text_window.show_listener
    saved_ov_inst = Orthogonal_Views.instance
    saved_prev_roi = roi_module.previous_roi
    saved_rm_inst = roi_manager.instance
    saved_cur_img = WindowManager._current
    saved_images = list(WindowManager._images)
    saved_non_images = list(WindowManager._non_image)
    saved_front_win = WindowManager._front_window
    saved_tp = IJ._text_panel
    saved_statuses = list(IJ.statuses)
    saved_status_listener = IJ.status_listener
    saved_multipoint = toolbar.MULTI_POINT_MODE
    saved_fg = toolbar.get_foreground_color()
    saved_bg = toolbar.get_background_color()
    saved_weights = color_processor.weighting_factors()
    saved_debug = options.debug_mode
    saved_hide_proc = ij_mod.hide_process_stack_dialog
    saved_batch_save = batch_processor.BatchProcessor.save_output
    saved_session = dict(prefs._session)
    saved_read = list(prefs._read)
    IJ.set_key_up(IJ.ALL_KEYS)
    IJ.protect_status_bar(False)
    IJ._status_bar_thread = None
    IJ.statuses.clear()
    macro.reset_abort()
    try:
        yield
    finally:
        IJ.set_key_up(IJ.ALL_KEYS)
        IJ.protect_status_bar(False)
        IJ.statuses[:] = saved_statuses
        IJ.status_listener = saved_status_listener
        IJ._text_panel = saved_tp
        clipboard.system_clipboard = saved_clip
        clipboard._text_clipboard = saved_text_clip
        functions_module._STRING_CLIPBOARD = saved_str_clip
        functions_module._STRING_CLIPBOARD_LOCAL = saved_str_clip_local
        analyzer.get_results_table().reset()
        editor.show_listener = saved_ed_listener
        generic_dialog.show_listener = saved_gd_listener
        generic_dialog.measurer = saved_gd_measurer
        open_dialog.show_listener = saved_od_listener
        text_window.show_listener = saved_tw_listener
        Orthogonal_Views.instance = saved_ov_inst
        roi_module.previous_roi = saved_prev_roi
        roi_manager.instance = saved_rm_inst
        WindowManager._current = saved_cur_img
        WindowManager._images[:] = saved_images
        WindowManager._non_image[:] = saved_non_images
        WindowManager._front_window = saved_front_win
        toolbar.MULTI_POINT_MODE = saved_multipoint
        toolbar.set_foreground_color(saved_fg)
        toolbar.set_background_color(saved_bg)
        color_processor.set_weighting_factors(*saved_weights)
        options.debug_mode = saved_debug
        ij_mod.hide_process_stack_dialog = saved_hide_proc
        batch_processor.BatchProcessor.save_output_option(saved_batch_save)
        prefs._session.clear()
        prefs._session.update(saved_session)
        prefs._read[:] = saved_read
        macro.set_options(None)


class _FakeEditor:
    def __init__(self):
        self.size = None
        self.created = None

    def set_size(self, w, h):
        self.size = (w, h)

    def create(self, title, text):
        self.created = (title, text)


class _FakeTextBoard:
    def __init__(self, initial=None):
        self.published_text = None
        self._contents = initial

    def publish(self, rgb):
        self._contents = ("image", rgb)

    def publish_text(self, text):
        self.published_text = text
        self._contents = ("text", text)

    def contents(self):
        return self._contents


class _FakeCanvas:
    def __init__(self, mag=1.0, show_all_list=None):
        self._mag = mag
        self.show_all_list = show_all_list

    def get_magnification(self):
        return self._mag

    def set_show_all_list(self, overlay):
        self.show_all_list = overlay


class _FakeWin:
    def __init__(self, mag=1.0, show_all_list=None):
        self._canvas = _FakeCanvas(mag=mag, show_all_list=show_all_list)

    def get_canvas(self):
        return self._canvas


class _FakeFrame:
    def __init__(self, title):
        self._title = title
        self.front_count = 0
        self.extended_state = 1  # ICONIFIED

    def get_title(self):
        return self._title

    def to_front(self):
        self.front_count += 1

    def set_extended_state(self, state):
        self.extended_state = state


def test_show_system_clipboard_text_arm_and_string_copy_paste(monkeypatch):
    created_editors = []
    board = _FakeTextBoard(("text", "hello\nworld"))
    clipboard.system_clipboard = board

    def _open_ed(rows, cols, font_sz, opts):
        ed = _FakeEditor()
        created_editors.append(ed)
        return ed

    editor.show_listener = _open_ed
    clipboard.show_system_clipboard()
    assert len(created_editors) == 1
    assert created_editors[0].size == (600, 300)
    assert created_editors[0].created == ("Clipboard", "hello\nworld")
    assert IJ.statuses[-1] == ""

    # Macro String.copy + String.paste with installed board and without one
    Interpreter().run_with_argument(
        'String.copy("macro-text"); out = String.paste(); setResult("S", 0, out);', None
    )
    assert board.published_text == "macro-text"
    rt = analyzer.get_results_table()
    assert rt.get_string_value("S", 0) == "macro-text"

    clipboard.system_clipboard = None
    Interpreter().run_with_argument(
        'String.copy("in-proc"); out = String.paste(); setResult("S", 1, out);', None
    )
    assert rt.get_string_value("S", 1) == "in-proc"

    # Also test ui.clipboard._do_publish text arm directly
    import threading
    from pyfiji.ui import clipboard as ui_clipboard

    class _FakeQtClip:
        def __init__(self):
            self.text = None

        def setText(self, t):
            self.text = t

    qt_clip = _FakeQtClip()
    monkeypatch.setattr(ui_clipboard.QGuiApplication, "clipboard", staticmethod(lambda: qt_clip))
    ev = threading.Event()
    ui_clipboard._do_publish({"done": ev, "text": "qt-clip-text"})
    assert ev.is_set()
    assert qt_clip.text == "qt-clip-text"


def test_string_copy_results_errors_and_copies_selection():
    IJ._text_panel = None
    analyzer.get_results_table().reset()
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("String.copyResults();", None)
    assert caught.value.message == "No results"

    tp = text_panel.TextPanel("Results")
    tp.set_column_headings("A\tB")
    tp.append_line("1\t2")
    tp.append_line("3\t4")
    IJ._text_panel = tp

    clipboard.system_clipboard = None
    tp.set_selection(1, 1)
    Interpreter().run_with_argument("String.copyResults();", None)
    assert clipboard.paste_text() == "3\t4"

    tp.reset_selection()
    Interpreter().run_with_argument("String.copyResults();", None)
    assert "1\t2" in clipboard.paste_text()
    assert "3\t4" in clipboard.paste_text()


def test_roi_update_add_subtract_points_and_kept_group_color_refusal():
    imp = ImagePlus.from_array("test", np.zeros((40, 40), dtype=np.uint8), image_type=GRAY8)
    r1 = Roi(5, 5, 10, 10)
    r1.name = "base"
    r2 = Roi(10, 5, 10, 10)

    roi_module.set_previous_roi(r1)
    r2.update(True, False, imp=imp)
    assert imp.roi is not None
    assert imp.roi.name == "base"
    assert imp.roi.width == 15
    assert roi_module.previous_roi.mod_state == roi_module.NO_MODS

    # Subtract r2 from whole r1 (0..10) -> [5..10)
    roi_module.set_previous_roi(r1)
    r2.update(False, True, imp=imp)
    assert imp.roi is not None
    assert imp.roi.width == 5

    # PointRoi + PointRoi add_point, and PointRoi - Area subtract_points
    p1 = roi_module.polygon_roi_from_points([3.0, 20.0], [3.0, 20.0], roi_module.POINT, sub_pixel=True)
    p2 = roi_module.polygon_roi_from_points([30.0], [30.0], roi_module.POINT, sub_pixel=True)
    roi_module.set_previous_roi(p1)
    p2.update(True, False, imp=imp)
    assert len(imp.roi.xs) == 3

    remover = Roi(15, 15, 20, 20)
    roi_module.set_previous_roi(imp.roi)
    remover.update(False, True, imp=imp)
    assert imp.roi is not None
    assert tuple(imp.roi.xs) == (3.0,)

    all_cov = Roi(0, 0, 40, 40)
    roi_module.set_previous_roi(imp.roi)
    all_cov.update(False, True, imp=imp)
    assert imp.roi is None

    # ADR 0017 pin, now kept by a fallback rather than by a refusal: W1 (batch 2026-12-09)
    # built `get_group_color`, and with no `luts/Glasbey.lut` installed it answers
    # `ROI_COLOR` and logs rather than inventing a colour.
    roi_module._glasbey_lut = None
    try:
        assert roi_module.get_group_color(1) == roi_module.ROI_COLOR
    finally:
        roi_module._glasbey_lut = None


def test_generic_dialog_cancel_label_and_roi_manager_select_close(monkeypatch):
    gd = GenericDialog("ROI Manager")
    gd.add_message("Save the 2 displayed ROIs as an overlay?")
    gd.set_ok_label("Discard")
    gd.set_cancel_label("Save as Overlay")
    gd._add_buttons()
    panel = [c for c in gd.cells if c.kind == "Panel"][-1]
    assert [b.text for b in panel.children] == ["Discard", "Save as Overlay"]

    imp = ImagePlus.from_array("rm", np.zeros((40, 40), dtype=np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp)
    rm = RoiManager(show=False)
    rm.add_roi(Roi(2, 2, 10, 10))
    rm.add_roi(Roi(8, 2, 10, 10))
    rm.select(0)
    assert imp.roi.bounds_rect() == (2.0, 2.0, 10.0, 10.0)
    rm.select(1, shift_key_down=True, alt_key_down=False)
    assert imp.roi.width == 16

    # close(): Canceled -> "Save as Overlay" moves ROIs to overlay
    imp.win = _FakeWin(show_all_list=[Roi(0, 0, 5, 5)])
    rm.show_all_state = True
    monkeypatch.setattr(GenericDialog, "layout", lambda self, measure=None: (0, 0))

    def _cancel_close(d):
        d._was_canceled = True
        d._was_oked = False

    generic_dialog.show_listener = _cancel_close
    rm.close()
    assert imp.overlay is not None and len(imp.overlay) == 2

    # close(): OKed -> "Discard" removes overlay
    rm2 = RoiManager(show=False)
    rm2.add_roi(Roi(2, 2, 10, 10))
    rm2.show_all_state = True

    def _ok_close(d):
        d._was_canceled = False
        d._was_oked = True

    generic_dialog.show_listener = _ok_close
    rm2.close()
    assert imp.get_canvas().show_all_list is None


def test_selection_display_counts_rgb_threshold_error_and_make_band():
    imp = ImagePlus.from_array("pts", np.zeros((2, 32, 32), dtype=np.uint8), image_type=GRAY8)
    pts = roi_module.polygon_roi_from_points([4.0, 10.0], [5.0, 12.0], roi_module.POINT, sub_pixel=True)
    pts.point_positions = (1, 2)
    pts.point_counters = (0, 1)
    pts.n_point_counters = 2
    imp.set_roi(pts)
    toolbar.MULTI_POINT_MODE = True
    IJ.set_key_down(IJ.VK_ALT)
    opened_tables = []

    class _FakeTextWindow:
        def __init__(self, tp):
            self._tp = tp

        def get_text_panel(self):
            return self._tp

        def set_column_headings(self, headings):
            self._tp.update_column_headings(headings)

        def append(self, s):
            self._tp.append(s)

        def update_display(self):
            pass

        def set_results_table(self, rt):
            self._tp.set_results_table(rt)

        def to_front(self):
            pass

        def scroll_to_top(self):
            pass

        def get_results_table(self):
            return self._tp.get_results_table()

    def _open_tw(title, headings, lines, width, height):
        tp = text_panel.TextPanel(title)
        tp.set_column_headings(headings)
        for ln in lines:
            tp.append_line(ln)
        opened_tables.append((title, tp))
        return _FakeTextWindow(tp)

    text_window.show_listener = _open_tw
    sel = selection.Selection()
    assert sel.set_properties("Properties", imp) is True
    assert len(opened_tables) == 1
    assert opened_tables[0][0] == "Counts_pts"
    assert opened_tables[0][1].rows[-1].startswith("Total\t")

    # RGB threshold mask must raise ValueError("Non-RGB image requires")
    rgb_imp = ImagePlus.from_array("rgb", np.zeros((16, 16), dtype=np.uint32), image_type=COLOR_RGB)
    rgb_imp.min_threshold = 10.0
    rgb_imp.max_threshold = 200.0
    with pytest.raises(ValueError, match="Non-RGB image requires"):
        sel.create_mask_from_threshold(rgb_imp)

    # Rounded rectangle band subtraction + WIND_NON_ZERO ShapeRoi band subtraction
    rr = Roi(10, 10, 12, 12, corner_diameter=6)
    band_rr = selection._band_subtraction_shape(
        [7.0, 25.0, 25.0, 7.0], [7.0, 7.0, 25.0, 25.0], rr
    )
    assert band_rr is not None and band_rr.is_area()

    p = selection.shape_roi.Path(winding=selection.shape_roi.WIND_NON_ZERO)
    p.append_polygon([12.0, 22.0, 22.0, 12.0], [12.0, 12.0, 22.0, 22.0], 4)
    s_nz = selection.shape_roi.new(p)
    band_nz = selection._band_subtraction_shape(
        [7.0, 27.0, 27.0, 7.0], [7.0, 7.0, 27.0, 27.0], s_nz
    )
    assert band_nz is not None and band_nz.is_area()


def test_image_plus_ok_to_delete_roi_and_set_point_scale(monkeypatch):
    imp = ImagePlus.from_array("ip", np.zeros((32, 32), dtype=np.uint8), image_type=GRAY8)
    imp.win = _FakeWin(mag=2.0)
    pts = roi_module.polygon_roi_from_points([float(i) for i in range(9)], [5.0] * 9, roi_module.POINT, sub_pixel=True)
    pts.n_markers = 9
    imp.set_roi(pts)

    monkeypatch.setattr(GenericDialog, "layout", lambda self, measure=None: (0, 0))
    seen_dialog = []

    def _keep(gd):
        seen_dialog.append((gd.title, gd.ok_label, gd.cancel_label, gd.help_url))
        gd._was_oked = True
        gd._was_canceled = False

    generic_dialog.show_listener = _keep
    assert imp.ok_to_delete_roi() is False
    assert seen_dialog[0][0] == "Delete Points?"
    assert seen_dialog[0][1] == "Keep"
    assert seen_dialog[0][2] == "Delete"
    assert "Point Tool" in seen_dialog[0][3]

    def _delete(gd):
        gd._was_oked = False
        gd._was_canceled = True

    generic_dialog.show_listener = _delete
    assert imp.ok_to_delete_roi() is True

    ov_pt = roi_module.polygon_roi_from_points([4.0], [4.0], roi_module.POINT, sub_pixel=True)
    imp.set_point_scale(pts, [ov_pt])
    assert pts.flatten_scale == 0.5
    assert ov_pt.flatten_scale == 0.5


def test_ij_keys_status_bar_select_window_open_url_and_wand(tmp_path):
    IJ.set_key_down(IJ.VK_SHIFT)
    IJ.set_key_down(IJ.VK_CONTROL)
    IJ.set_key_down(IJ.VK_ALT)
    IJ.set_key_down(IJ.VK_SPACE)
    assert IJ.shift_key_down() and IJ.control_key_down() and IJ.alt_key_down() and IJ.space_bar_down()
    IJ.set_key_up(IJ.ALL_KEYS)
    assert not (IJ.shift_key_down() or IJ.control_key_down() or IJ.alt_key_down() or IJ.space_bar_down())

    Interpreter().run_with_argument('showStatus("!protected");', None)
    assert IJ.status_bar_protected() is True
    assert IJ.statuses[-1] == "protected"
    Interpreter().run_with_argument('showStatus("flash-msg", "flash 1ms");', None)
    assert IJ.status_bar_protected() is False
    assert IJ.statuses[-1] == "flash-msg"

    # Direct IJ.show_status("!locked") sets status_bar_thread so subsequent direct call is suppressed
    IJ.show_status("!locked")
    IJ.show_status("ignored2")
    assert IJ.statuses[-1] == "locked"
    IJ.protect_status_bar(False)

    frame = _FakeFrame("SpecialWin")
    WindowManager.add_window(frame)
    IJ.select_window_by_title("SpecialWin")
    assert frame.extended_state == 0
    assert frame.front_count == 1
    assert WindowManager.get_active_window() is frame

    f = tmp_path / "hello.txt"
    f.write_text("line1\nline2\n", encoding="utf-8")
    assert IJ.open_url_as_string(f.as_uri()) == "line1\nline2\n"
    assert IJ.open_url_as_string(f.as_uri(), max_length=2) == "<Error: file is larger than 5MB>"
    assert IJ.open_url_as_string("http://127.0.0.1:1/nope").startswith("<Error:")

    # Wand Shift-add combine
    arr = np.zeros((30, 30), dtype=np.uint8)
    arr[5:12, 5:12] = 200
    arr[15:22, 15:22] = 200
    wand_imp = ImagePlus.from_array("wand", arr, image_type=GRAY8)
    wand_imp.set_roi(Roi(5, 5, 7, 7))
    IJ.set_key_down(IJ.VK_SHIFT)
    npts = IJ.do_wand(wand_imp, 18, 18, 0.0, "4-connected")
    assert npts > 0
    assert wand_imp.roi is not None and wand_imp.roi.bounds_rect()[2] > 10


def test_ortho_views_accessors_and_stack_macro_builtins():
    imp = ImagePlus.from_array("xy", np.zeros((4, 16, 16), dtype=np.uint8), image_type=GRAY8)
    yz = ImagePlus.from_array("yz", np.zeros((16, 4), dtype=np.uint8), image_type=GRAY8)
    xz = ImagePlus.from_array("xz", np.zeros((4, 16), dtype=np.uint8), image_type=GRAY8)
    ov = Orthogonal_Views()
    ov.imp = imp
    ov.yz_image = yz
    ov.xz_image = xz
    ov.cross_loc = [3, 4]
    ov.initialized = False
    ov.win = type(
        "_FakeOVWin", (),
        {
            "remove_window_listener": lambda self, l: None,
            "remove_mouse_wheel_listener": lambda self, l: None,
            "remove_focus_listener": lambda self, l: None,
        },
    )()
    Orthogonal_Views.instance = ov

    assert Orthogonal_Views.get_image() is imp
    assert Orthogonal_Views.get_image_id() == imp.id
    assert Orthogonal_Views.get_image_ids() == [imp.id, yz.id, xz.id]
    assert Orthogonal_Views.is_ortho_views_image(xz) is True
    assert Orthogonal_Views.get_xz_image(ov) is xz
    assert Orthogonal_Views.get_yz_image(ov) is yz
    assert ov.get_cross_loc() == [3, 4, 0]

    Interpreter().run_with_argument(
        "id = Stack.getOrthoViewsID();"
        "Stack.getOrthoViewsIDs(xy, xz, yz);"
        "Stack.setOrthoViews(7, 8, 2);"
        "Stack.getOrthoViews(gx, gy, gz);"
        'setResult("ID", 0, id);'
        'setResult("XY", 0, xy);'
        'setResult("XZ", 0, xz);'
        'setResult("YZ", 0, yz);'
        'setResult("GX", 0, gx);'
        'setResult("GY", 0, gy);'
        'setResult("GZ", 0, gz);',
        None,
    )
    rt = analyzer.get_results_table()
    assert rt.get_value("ID", 0) == imp.id
    assert rt.get_value("XY", 0) == imp.id
    assert rt.get_value("XZ", 0) == yz.id
    assert rt.get_value("YZ", 0) == xz.id
    assert (rt.get_value("GX", 0), rt.get_value("GY", 0), rt.get_value("GZ", 0)) == (7.0, 8.0, 2.0)
    assert Functions.STACK_MEMBERS_ABSENT == ()

    Orthogonal_Views.stop()
    assert Orthogonal_Views.get_instance() is None


def test_draw_string_bg_set_value_color_value_and_make_selection():
    arr_init = np.zeros((32, 64), dtype=np.uint16)
    arr_init[0, 0] = 65535
    imp = ImagePlus.from_array("draw16", arr_init, image_type=GRAY16)
    imp.set_display_range(0.0, 65535.0)
    WindowManager.set_current_image(imp)

    try:
        Interpreter().run_with_argument(
            'setFont("SansSerif", 9); setOption("AntialiasedText", false);'
            'setColor(1234); drawString("A", 2, 16, "#ffffff");',
            None,
        )
    finally:
        from pyfiji.ij1 import text_roi

        text_roi.set_antialiased_text(True)
    arr = imp.plane()
    assert np.any(arr == 65535)
    assert np.any(arr == 1234)

    # _color_value on 16-bit and 32-bit planes
    assert mb_io._color_value((255, 255, 255)) == 65535.0
    arr32 = np.zeros((8, 8), dtype=np.float32)
    arr32[0, 0] = 10.0
    imp32 = ImagePlus.from_array("draw32", arr32, image_type=GRAY32)
    imp32.set_display_range(0.0, 10.0)
    WindowManager.set_current_image(imp32)
    assert mb_io._color_value((255, 255, 255)) == 10.0

    # makeSelection and makeEllipse shift-add combine
    imp_roi = ImagePlus.from_array("rois", np.zeros((40, 40), dtype=np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp_roi)
    Interpreter().run_with_argument(
        'makeRectangle(2, 2, 10, 10);'
        'setKeyDown("shift");'
        'makeEllipse(20, 10, 30, 10, 0.5);',
        None,
    )
    assert imp_roi.roi is not None and imp_roi.roi.bounds_rect()[2] > 15


def test_file_open_url_dialog_set_option_save_settings_and_kept_refusals(tmp_path):
    f = tmp_path / "url.txt"
    f.write_text("abc\n", encoding="utf-8")
    open_dialog.show_listener = lambda title, path, fname: (str(tmp_path) + "/", "url.txt")

    Interpreter().run_with_argument(
        f'u = File.openUrlAsString("{f.as_uri()}");'
        'd = File.openDialog("Pick");'
        'setResult("U", 0, u);'
        'setResult("D", 0, d);',
        None,
    )
    rt = analyzer.get_results_table()
    assert rt.get_string_value("U", 0) in ("abc\n", "abc\\n")
    assert rt.get_string_value("D", 0).endswith("url.txt")
    assert Functions.FILE_MEMBERS_ABSENT == ()

    batch_processor.BatchProcessor.save_output_option(True)
    Interpreter().run_with_argument('setOption("SaveBatchOutput", false);', None)
    assert batch_processor.BatchProcessor.save_output is False
    assert Functions.OPTIONS_ABSENT == ()

    ij_mod.hide_process_stack_dialog = False
    options.debug_mode = False
    color_processor.set_weighting_factors(1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    toolbar.set_foreground_color((1, 2, 3))
    toolbar.set_background_color((4, 5, 6))
    prefs.set(prefs.AUTO_CONTRAST, False)

    Interpreter().run_with_argument(
        'saveSettings();'
        'setOption("DebugMode", true);'
        'setOption("AutoContrast", true);'
        'setForegroundColor(200, 100, 50);'
        'setBackgroundColor(10, 20, 30);'
        'setRGBWeights(0.299, 0.587, 0.114);',
        None,
    )
    assert options.debug_mode is True
    assert prefs.get(prefs.AUTO_CONTRAST) is True
    assert toolbar.get_foreground_color() == (200, 100, 50)

    # Second run cannot restore without saveSettings(); test single macro save/restore
    Interpreter().run_with_argument(
        'saveSettings();'
        'setOption("DebugMode", true);'
        'restoreSettings();',
        None,
    )
    # Use one program to verify full restore across all newly wired fields
    options.debug_mode = False
    prefs.set(prefs.AUTO_CONTRAST, False)
    toolbar.set_foreground_color((1, 2, 3))
    toolbar.set_background_color((4, 5, 6))
    color_processor.set_weighting_factors(1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    ij_mod.hide_process_stack_dialog = False
    Interpreter().run_with_argument(
        'saveSettings();'
        'setOption("DebugMode", true);'
        'setOption("AutoContrast", true);'
        'setForegroundColor(200, 100, 50);'
        'setBackgroundColor(10, 20, 30);'
        'setRGBWeights(0.299, 0.587, 0.114);'
        'restoreSettings();',
        None,
    )
    assert options.debug_mode is False
    assert prefs.get(prefs.AUTO_CONTRAST) is False
    assert toolbar.get_foreground_color() == (1, 2, 3)
    assert toolbar.get_background_color() == (4, 5, 6)
    assert color_processor.weighting_factors() == pytest.approx((1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0))

    assert Functions.SETTINGS_ABSENT == ()

    from pyfiji.ij1 import functions

    functions.caps_lock_listener = lambda: True
    try:
        Interpreter().run_with_argument('if (!is("caps lock")) exit("expected caps lock");', None)
    finally:
        functions.caps_lock_listener = None
    editor.show_listener = lambda rows, cols, font_sz, opts: _FakeEditor()
    Interpreter().run_with_argument('showText("Test Action Tool");', None)
