"""B36-3 tests for ColorThresholder, LUT_Editor, ChannelArranger, ColorPicker.update, and Slicer.draw_line."""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import (  # noqa: E402
    channel_arranger,
    color_picker,
    color_processor,
    color_thresholder,
    composite_image,
    executer,
    generic_dialog,
    image_canvas,
    image_plus,
    image_window,
    lut as lut_module,
    lut_editor,
    macro,
    overlay as overlay_module,
    prefs,
    recorder,
    roi as roi_module,
    slicer,
    toolbar,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus  # noqa: E402
from pyfiji.ui import (  # noqa: E402
    channel_arranger as ui_channel_arranger,
    color_picker as ui_color_picker,
    color_thresholder as ui_color_thresholder,
    lut_editor as ui_lut_editor,
)
from tests.recording_painter import RecordingPainter  # noqa: E402


@pytest.fixture(scope="module")
def qt_app():
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    return inst


@pytest.fixture(autouse=True)
def _clean_b36_state():
    saved = (
        color_thresholder.show_listener,
        lut_editor.show_listener,
        lut_editor.color_chooser_listener,
        channel_arranger.show_listener,
        color_picker.show_listener,
        generic_dialog.show_listener,
        image_plus.show_listener,
        toolbar.FOREGROUND_COLOR,
        toolbar.BACKGROUND_COLOR,
        toolbar.repaint_listener,
        recorder.recording,
    )
    color_thresholder.reset_statics()
    lut_editor._SCALE_METHOD = lut_editor.default_scale_method()
    channel_arranger.show_listener = None
    color_picker.instance = None
    WindowManager_reset()
    prefs.reset()
    macro.reset()
    macro.set_options(None)
    image_window.clear_next_location()
    IJ.logs.clear()
    IJ.statuses.clear()
    try:
        yield
    finally:
        if color_thresholder.instance is not None and hasattr(color_thresholder.instance, "close"):
            color_thresholder.instance.close()
        if color_picker.instance is not None and hasattr(color_picker.instance, "close"):
            color_picker.instance.close()
        color_thresholder.reset_statics()
        lut_editor._SCALE_METHOD = lut_editor.default_scale_method()
        (
            color_thresholder.show_listener,
            lut_editor.show_listener,
            lut_editor.color_chooser_listener,
            channel_arranger.show_listener,
            color_picker.show_listener,
            generic_dialog.show_listener,
            image_plus.show_listener,
            toolbar.FOREGROUND_COLOR,
            toolbar.BACKGROUND_COLOR,
            toolbar.repaint_listener,
            recorder.recording,
        ) = saved
        color_picker.instance = None
        WindowManager_reset()
        prefs.reset()
        macro.reset()
        macro.set_options(None)
        image_window.clear_next_location()
        IJ.logs.clear()
        IJ.statuses.clear()


def WindowManager_reset():
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()


def _rgb_imp(title: str = "rgb", arr: np.ndarray | None = None) -> ImagePlus:
    if arr is None:
        arr = np.array(
            [
                [0xFFFF0000, 0xFF00FF00, 0xFF0000FF, 0xFFFFFFFF],
                [0xFF804020, 0xFF102030, 0xFF000000, 0xFFC86432],
                [0xFFAA5500, 0xFF00AA55, 0xFF5500AA, 0xFF7F7F7F],
            ],
            dtype=np.uint32,
        )
    return ImagePlus(title, arr, image_type=COLOR_RGB)


def _gray_lut_imp(title: str = "lut8", n: int = 256) -> ImagePlus:
    i = np.arange(n, dtype=np.uint8)
    palette = np.stack([i, (i * 2) & 255, 255 - i], axis=1)
    y, x = np.mgrid[0:16, 0:16]
    plane = ((x * 7 + y * 13) % n).astype(np.uint8)
    return ImagePlus(title, plane, luts=[lut_module.Lut(palette)])


# ===========================================================================
# 1. ColorThresholder + ui/color_thresholder
# ===========================================================================

def test_color_thresholder_retires_refusal_and_runs_cleanly_on_rgb_and_empty():
    from pyfiji.ij1.window_manager import WindowManager

    assert not hasattr(color_thresholder, "NOT_TRANSCRIBED_SENTENCE")
    assert executer.is_built(color_thresholder.ColorThresholder, "Color Threshold...")

    # Non-RGB image still hits the :96-98 guard
    WindowManager.set_current_image(ImagePlus("g8", np.zeros((4, 4), dtype=np.uint8), GRAY8))
    color_thresholder.ColorThresholder().run("")
    assert macro.aborted() is True
    assert IJ.get_error_message() == color_thresholder.ERROR_MESSAGE
    assert color_thresholder.instance is None
    macro.reset()
    IJ.logs.clear()

    # No image opens cleanly headless
    WindowManager.set_current_image(None)
    inst = color_thresholder.ColorThresholder().run("")
    assert color_thresholder.instance is inst
    assert WindowManager.get_non_image_titles() == (color_thresholder.WINDOW_TITLE,)
    # Second click takes to_front branch without replacing instance
    inst2 = color_thresholder.ColorThresholder().run("")
    assert inst2 is inst
    inst.close()
    assert color_thresholder.instance is None

    # RGB image runs setup + reset + apply cleanly
    imp = _rgb_imp()
    WindowManager.set_current_image(imp)
    inst = color_thresholder.ColorThresholder().run("")
    assert inst is color_thresholder.instance
    assert imp.get_property("Mask") is not None
    assert imp.get_property("OriginalImage") is not None
    inst.close()


def test_color_thresholder_color_spaces_pass_stop_dark_bg_and_modes():
    from pyfiji.ij1.window_manager import WindowManager

    imp = _rgb_imp()
    orig = imp.plane().copy()
    WindowManager.set_current_image(imp)
    ct = color_thresholder.ColorThresholder()
    ct.setup_image(imp)

    # Lab & YUV conversion checks against ColorThresholder.java formulas
    l_arr, a_arr, b_arr = color_thresholder.get_lab(imp.processor())
    assert l_arr.dtype == np.uint8 and a_arr.dtype == np.uint8 and b_arr.dtype == np.uint8
    # White (255,255,255): L*=100.0, (int)(100.0 * 2.55) == (int)254.99999999999997 == 254
    assert int(l_arr[0, 3]) == 254
    # Black (0,0,0): L*=0, a*=0 -> 128, b*=0 -> 128
    assert (int(l_arr[1, 2]), int(a_arr[1, 2]), int(b_arr[1, 2])) == (0, 128, 128)

    y_arr, u_arr, v_arr = color_thresholder.get_yuv(imp.processor())
    assert (int(y_arr[1, 2]), int(u_arr[1, 2]), int(v_arr[1, 2])) == (0, 128, 128)
    # Pure red (255, 0, 0): yf=76.245 -> 76, U=128+floor(0.493*(-76.245)+0.5)=90
    assert int(y_arr[0, 0]) == 76
    assert int(u_arr[0, 0]) == 90

    # Switch through all 4 color spaces and check band names + dark background toggle
    for space, names in (
        (color_thresholder.RGB, ("Red", "Green", "Blue")),
        (color_thresholder.LAB, ("L*", "a*", "b*")),
        (color_thresholder.YUV, ("Y", "U", "V")),
        (color_thresholder.HSB, ("Hue", "Saturation", "Brightness")),
    ):
        ct.set_color_space(space, imp)
        assert ct.update_names() == names
        ct.set_dark_background(False, imp)
        assert ct.dark_background is False
        ct.set_dark_background(True, imp)
        assert ct.dark_background is True

    # Test all 8 pass/stop filter combinations in RGB space
    ct.set_color_space(color_thresholder.RGB, imp)
    ct.adjust_min_hue(100)
    ct.adjust_max_hue(200)
    ct.adjust_min_sat(50)
    ct.adjust_max_sat(150)
    ct.adjust_min_bri(20)
    ct.adjust_max_bri(100)
    for ph in (True, False):
        for ps in (True, False):
            for pb in (True, False):
                ct.band_pass_h, ct.band_pass_s, ct.band_pass_b = ph, ps, pb
                mask = ct.compute_mask()
                h_ok = (ct.h_source >= 100) & (ct.h_source <= 200)
                s_ok = (ct.s_source >= 50) & (ct.s_source <= 150)
                b_ok = (ct.b_source >= 20) & (ct.b_source <= 100)
                expected = (h_ok if ph else ~h_ok) & (s_ok if ps else ~s_ok) & (b_ok if pb else ~b_ok)
                np.testing.assert_array_equal(mask, np.where(expected, 255, 0))

    # Test display modes RED, WHITE, BLACK, B&W + Original/Filtered reset
    ct.band_pass_h = ct.band_pass_s = ct.band_pass_b = True
    ct.adjust_min_hue(200)
    ct.adjust_max_hue(255)
    ct.adjust_min_sat(0)
    ct.adjust_max_sat(255)
    ct.adjust_min_bri(0)
    ct.adjust_max_bri(255)
    for m_idx, expected_rgb in (
        (color_thresholder.RED, 0xFFFF0000),
        (color_thresholder.WHITE, 0xFFFFFFFF),
        (color_thresholder.BLACK, 0xFF000000),
    ):
        ct.set_mode(m_idx, imp, apply_now=True)
        mask = imp.get_property("Mask").pixels
        assert np.all(imp.plane()[mask != 0] == expected_rgb)
        np.testing.assert_array_equal(imp.plane()[mask == 0], orig[mask == 0])

    ct.set_mode(color_thresholder.BLACK_AND_WHITE, imp, apply_now=True)
    mask = imp.get_property("Mask").pixels
    assert set(np.unique(imp.plane())).issubset({0xFF000000, 0xFFFFFFFF})
    fg = int(imp.plane()[mask != 0][0])
    bg = int(imp.plane()[mask == 0][0])
    assert fg != bg
    assert np.all(imp.plane()[mask != 0] == fg)
    assert np.all(imp.plane()[mask == 0] == bg)

    ct.show_original(imp)
    assert ct.filtered_enabled is True
    np.testing.assert_array_equal(imp.plane(), orig)
    ct.show_filtered(imp)
    assert not np.array_equal(imp.plane(), orig)


def test_color_thresholder_select_sample_stack_and_qt_seam(qt_app):
    from pyfiji.ij1.window_manager import WindowManager

    # Create 2-slice RGB image with clear foreground block
    vol = np.full((1, 2, 1, 8, 8), 0xFF000000, dtype=np.uint32)
    vol[0, 0, 0, 2:6, 2:6] = 0xFFFF0000
    vol[0, 1, 0, 1:4, 1:4] = 0xFFFF0000
    imp = ImagePlus("rgb_stack", vol, image_type=COLOR_RGB)
    WindowManager.set_current_image(imp)

    ct = color_thresholder.ColorThresholder()
    ct.setup_image(imp)
    ct.set_color_space(color_thresholder.RGB, imp)
    ct.band_pass_h = ct.band_pass_s = ct.band_pass_b = True
    ct.adjust_min_hue(200)
    ct.adjust_max_hue(255)
    ct.adjust_min_sat(0)
    ct.adjust_max_sat(50)
    ct.adjust_min_bri(0)
    ct.adjust_max_bri(50)

    # create_selection uses ThresholdToSelection and restores original RGB pixels
    roi = ct.create_selection(imp)
    assert roi is not None
    assert imp.roi is roi
    assert roi.bounds_rect() == (2, 2, 4, 4)
    np.testing.assert_array_equal(imp.plane(z=1), vol[0, 0, 0])

    # sample() from ROI updates bounds and deletes ROI
    imp.set_roi_rect(2, 2, 4, 4)
    ct.sample(imp)
    assert imp.roi is None
    assert (ct.min_hue, ct.max_hue) == (255, 255)

    # apply_stack() thresholds all slices
    ct.apply_stack(imp)
    assert imp.get_property("Mask") is not None

    # Headless-safe Qt panel/window seam
    ui_color_thresholder.install_show_listener()
    WindowManager.set_current_image(imp)
    win = color_thresholder.ColorThresholder().run("")
    assert isinstance(win, ui_color_thresholder.ColorThresholderWindow)
    assert not win.isVisible()
    img = QImage(win.panel.plot.size(), QImage.Format_RGB32)
    win.panel.plot.render(img)
    assert img.width() == 257 and img.height() == 65
    win.close()
    assert color_thresholder.instance is None


# ===========================================================================
# 2. LUT_Editor + ui/lut_editor
# ===========================================================================

def test_lut_editor_retires_panel_absent_and_transcribes_resize_action_and_ui(qt_app):
    from pyfiji.ij1.window_manager import WindowManager

    assert not hasattr(lut_editor, "PANEL_ABSENT")

    imp = _gray_lut_imp()
    imp.set_prop(lut_editor.NAME_KEY, "CustomLUT")
    WindowManager.set_current_image(imp)

    # ColorPanel.resize() under macro options (Set...)
    panel = lut_editor.ColorPanel(imp)
    macro.set_options("number=64 scale=Interpolation")
    try:
        panel.resize()
    finally:
        macro.set_options(None)
    assert panel.get_map_size() == 64
    assert lut_editor._SCALE_METHOD == "Interpolation"

    # Clamp bounds: <2 -> 2, >256 -> 256
    macro.set_options("number=1 scale=Replication")
    try:
        panel.resize()
    finally:
        macro.set_options(None)
    assert panel.get_map_size() == 2

    # Mouse pointer model on ColorPanel
    panel2 = lut_editor.ColorPanel(_gray_lut_imp())
    panel2.mouse_moved(12, 0)
    assert "index=1" in IJ.statuses[-1]
    panel2.mouse_pressed(0, 0)
    assert panel2.initial_c == 0
    panel2.mouse_dragged(24, 0)
    assert panel2.final_c == 2
    panel2.mouse_released(24, 0, color_chooser=lambda _t, _rgb: (10, 20, 30))
    assert panel2.colors[0] == (10, 20, 30)
    assert panel2.colors[2] == (10, 20, 30)
    assert panel2.colors[1] == (10, 20, 30)

    # LUT_Editor.action_performed dispatches Invert... and Set...
    ed = lut_editor.LUT_Editor()
    ed.imp = imp
    ed.color_panel = lut_editor.ColorPanel(imp)
    before_zero = ed.color_panel.colors[0]
    before_last = ed.color_panel.colors[255]
    ed.action_performed("Invert...")
    assert ed.color_panel.colors[0] == before_last
    assert ed.color_panel.colors[255] == before_zero

    # Interactive LUT_Editor.run through ui/lut_editor show_listener seam
    ui_lut_editor.install_show_listener(auto_accept=True)
    imp_run = _gray_lut_imp("run_target")
    imp_run.set_prop(lut_editor.NAME_KEY, "Fire")
    WindowManager.set_current_image(imp_run)
    lut_editor.LUT_Editor().run("")
    assert imp_run.get_prop(lut_editor.NAME_KEY) == "Fire (edited)"

    # Headless-safe ColorPanelWidget & LutEditorDialog rendering + Cancel
    dlg = ui_lut_editor.LutEditorDialog(ed, color_chooser=lambda _t, rgb: rgb)
    assert not dlg.isVisible()
    assert dlg.color_widget.size().width() == 192
    assert dlg.color_widget.size().height() == 192
    qimg = QImage(dlg.color_widget.size(), QImage.Format_RGB32)
    dlg.color_widget.render(qimg)
    dlg._on_cancel()
    assert dlg.result() == 0


# ===========================================================================
# 3. ChannelArranger + ui/channel_arranger
# ===========================================================================

def test_channel_arranger_retires_panel_absent_and_runs_dialog_and_thumbnails(qt_app):
    from pyfiji.ij1.window_manager import WindowManager

    assert not hasattr(channel_arranger, "PANEL_ABSENT")

    # Build a 3-channel composite image
    arr = np.zeros((1, 1, 3, 6, 8), dtype=np.uint8)
    arr[0, 0, 0, :, :] = 10
    arr[0, 0, 1, :, :] = 20
    arr[0, 0, 2, :, :] = 30
    base = ImagePlus("c3", arr, GRAY8)
    base.set_dimensions(3, 1, 1)
    comp = composite_image.wrap(base, composite_image.COMPOSITE)

    # ThumbnailsCanvas reorder & hit-test model
    tc = channel_arranger.ThumbnailsCanvas(comp)
    assert tc.n_channels == 3
    assert tc.seq == "123"
    assert tc.get_stack_pos() == (1, 1, 1)
    assert tc.channel_at(44 + 50, 10 + 50) == 1
    assert tc.channel_at(44 + 150, 10 + 50) == 2
    tc.set_sequence("312")
    assert tc.new_row_slots() == [(1, 1), (2, 2), (3, 0)]
    assert tc.channel_at(44 + 50, 10 + 106 + 50) == 3
    thumbs = tc.render_thumbnails()
    assert len(thumbs) == 3

    # TextListener keystroke filter
    ca = channel_arranger.ChannelArranger()
    ca.n_channels = 3
    ca.allowed_digits = "123"
    ca.pattern_string = "123"
    ca.thumb_nails = tc
    assert ca.filter_order_text("321") == "321"
    assert tc.seq == "321"
    assert ca.filter_order_text("3211") == "321"  # too long rejected
    assert ca.filter_order_text("322") == "321"   # duplicate rejected
    assert ca.filter_order_text("34") == "321"    # out-of-range digit rejected

    # Headless-safe Qt panel & dialog seam
    panel_w = ui_channel_arranger.create_panel(comp)
    assert not panel_w.isVisible()
    qimg = QImage(panel_w.size(), QImage.Format_RGB32)
    panel_w.render(qimg)

    # Full ChannelArranger.run via ui/channel_arranger show_listener seam (reverse channels)
    shown = []
    image_plus.show_listener = shown.append

    def _reverse_accept(arranger, gd):
        dlg = ui_channel_arranger.ArrangeChannelsDialog(arranger, gd)
        dlg.order_field.setText("321")
        dlg._on_ok()
        return dlg

    channel_arranger.show_listener = _reverse_accept
    WindowManager.set_current_image(comp)
    out = channel_arranger.ChannelArranger().run("")
    assert out is not None
    assert out.n_channels == 3
    assert int(out.plane(c=1)[0, 0]) == 30
    assert int(out.plane(c=2)[0, 0]) == 20
    assert int(out.plane(c=3)[0, 0]) == 10


# ===========================================================================
# 4. ColorPicker.update()
# ===========================================================================

def test_color_picker_update_refreshes_swatches_canvas_and_hex_field(qt_app):
    # Null-safe when closed
    color_picker.instance = None
    color_picker.update()

    # Open real ColorPickerWindow and update foreground/background colors via Toolbar
    win = ui_color_picker.ColorPickerWindow()
    color_picker.instance = win
    try:
        assert win.field.text().strip() == "white"
        toolbar.set_foreground_color((255, 0, 0))
        toolbar.set_background_color((0, 255, 0))
        color_picker.update()

        assert win.field.text() == "red"
        # Foreground swatch fill is at (10, YBASE + 268)
        fg_pixel = int(win.canvas._plane.pixels[color_picker.YBASE + 270, 12]) & 0xFFFFFF
        assert fg_pixel == 0xFF0000
        # Background swatch fill is at (w*2 - 10, YBASE + 278) = (34, 280), visible right of fg box
        bg_pixel = int(win.canvas._plane.pixels[color_picker.YBASE + 285, 70]) & 0xFFFFFF
        assert bg_pixel == 0x00FF00
    finally:
        win.close()

    # Also verifies explicit repaint() call on non-QWidget canvas doubles
    class _FakeCanvas:
        def __init__(self):
            self.repainted = 0
            self._plane = color_picker.palette()

        def repaint(self):
            self.repainted += 1

    class _FakeField:
        def __init__(self):
            self.text_value = ""

        def setText(self, t):
            self.text_value = t

    class _FakeCP:
        def __init__(self):
            self.color_canvas = _FakeCanvas()
            self.color_field = _FakeField()

    fake = _FakeCP()
    saved_instance = color_picker.instance
    saved_fg = toolbar.FOREGROUND_COLOR
    try:
        color_picker.instance = fake
        toolbar.FOREGROUND_COLOR = (1, 2, 3)
        color_picker.update()
        assert fake.color_canvas.repainted == 1
        assert fake.color_field.text_value == "#010203"
    finally:
        color_picker.instance = saved_instance
        toolbar.FOREGROUND_COLOR = saved_fg


# ===========================================================================
# 5. Slicer.draw_line
# ===========================================================================

def test_slicer_draw_line_retires_refusal_and_renders_to_canvas_or_overlay():
    assert not hasattr(slicer, "PREVIEW_ABSENT")

    imp = ImagePlus("stk", np.zeros((4, 8, 8), dtype=np.uint8), GRAY8)
    sl = slicer.Slicer()
    assert imp.get_canvas() is None
    assert sl.draw_line(1.2, 2.6, 5.7, 2.4, imp) is None

    # 1. Direct graphics seam (get_graphics -> RecordingPainter)
    painter = RecordingPainter()
    ic_state = image_canvas.ImageCanvas(imp, None, 8, 8)
    ic_state.set_magnification(2.0)

    class _GraphicsCanvas:
        def screen_x(self, x):
            return ic_state.screen_x(x)

        def screen_y(self, y):
            return ic_state.screen_y(y)

        def get_graphics(self):
            return painter

    class _WinG:
        def get_canvas(self):
            return _GraphicsCanvas()

    imp.win = _WinG()
    sl.draw_line(1.2, 2.6, 5.7, 2.4, imp)
    assert ("aa", True) in painter.ops
    assert ("color", sl.line_color) in painter.ops
    # (int)(1.2+0.5)=1, (int)(2.6+0.5)=3, (int)(5.7+0.5)=6, (int)(2.4+0.5)=2 at mag=2.0
    assert ("line", 2, 6, 12, 4) in painter.ops

    # 2. ImageCanvas / overlay seam when get_graphics() is absent
    imp2 = ImagePlus("stk2", np.zeros((4, 8, 8), dtype=np.uint8), GRAY8)
    ic2 = image_canvas.ImageCanvas(imp2, None, 8, 8)
    repaints = []
    imp2.repaint_listener = repaints.append

    class _WinOvl:
        def get_canvas(self):
            return ic2

    imp2.win = _WinOvl()
    sl.draw_line(1.0, 2.0, 6.0, 2.0, imp2)
    assert isinstance(imp2.overlay, overlay_module.Overlay)
    assert len(imp2.overlay) == 1
    line_roi = imp2.overlay[0]
    assert line_roi.type == roi_module.LINE
    assert line_roi.stroke_color == sl.line_color
    assert roi_module.line_ends(line_roi) == (1.0, 2.0, 6.0, 2.0)
    assert len(repaints) == 1
