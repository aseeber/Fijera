"""Regression tests for the P0 Core + P1 RAM/Transpiler sprint."""
from __future__ import annotations

import ast
import functools
import http.server
import pathlib
import socketserver
import struct
import threading
import tracemalloc
import zlib

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QKeyEvent, QWheelEvent
from PySide6.QtWidgets import QApplication, QLineEdit

import fijera
import ij
from ij._wrap import unwrap, wrap_imp
from ij.gui import Roi as IjRoi
from ij.measure import ResultsTable as IjResultsTable
from ij.plugin import ChannelSplitter
from ij.plugin.filter import (
    EDM,
    BackgroundSubtracter,
    Convolver,
    GaussianBlur,
    MaximumFinder,
    RankFilters,
)
from ij.process import LUT as IjLUT, ByteProcessor, ImageProcessor
from pyfiji import api, ext
from pyfiji.ext import display as ext_display, scripting
from pyfiji.ij1 import (
    byte_processor,
    channel_arranger,
    color_thresholder,
    composite_image,
    float_processor,
    html_dialog,
    image_plus,
    image_processor,
    image_window,
    lut,
    lut_editor,
    macro_runner,
    plot as plot_mod,
    plot_window,
    prefs,
    recorder,
    roi as roi_mod,
    roi_manager,
    short_processor,
    text as ij1_text,
)
from pyfiji.ij1.image_plus import (
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
    PlaneSource,
)
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import (
    canvas as ui_canvas,
    channel_arranger as ui_channel_arranger,
    color_thresholder as ui_color_thresholder,
    html_dialog as ui_html_dialog,
    lut_editor as ui_lut_editor,
    main_window as ui_main_window,
    plot_window as ui_plot_window,
)
from pyfiji.ui.main_window import MainWindow


def _decode_png_rgb(png_bytes: bytes) -> np.ndarray:
    """Decode an uncompressed/zlib 8-bit RGB PNG (from `render_image_png`) to `(H, W, 3)`."""
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    w, h, bit_depth, color_type = struct.unpack(">IIBB", png_bytes[16:26])
    assert bit_depth == 8 and color_type == 2
    pos = 8
    idat = bytearray()
    while pos < len(png_bytes):
        clen, ctype = struct.unpack(">I4s", png_bytes[pos : pos + 8])
        if ctype == b"IDAT":
            idat.extend(png_bytes[pos + 8 : pos + 8 + clen])
        pos += 12 + clen
    raw = zlib.decompress(bytes(idat))
    arr = np.frombuffer(raw, dtype=np.uint8).reshape(h, 1 + w * 3)
    assert np.all(arr[:, 0] == 0)
    return arr[:, 1:].reshape(h, w, 3).copy()


def _run_on_worker_while_pumping_qt(app, fn):
    """Run `fn()` on a real background thread while pumping Qt events on the GUI thread."""
    result: dict[str, object] = {}
    done = threading.Event()

    def _target():
        try:
            result["value"] = fn()
        except BaseException as exc:
            result["error"] = exc
        finally:
            done.set()

    worker = threading.Thread(target=_target, daemon=True)
    worker.start()
    while not done.wait(0.005):
        app.processEvents()
    worker.join(timeout=5.0)
    app.processEvents()
    if "error" in result:
        raise result["error"]  # type: ignore[misc]
    return result.get("value")


# ===========================================================================
# 1A. StackWindow hyperstack & 1D T/C-stack sliders + hyperstack subtitle
# ===========================================================================


def test_stack_window_hyperstack_sliders_update_position_and_keep_axes(app):
    vol = np.arange(2 * 3 * 2 * 8 * 8, dtype=np.uint8).reshape(2, 3, 2, 8, 8)
    imp = ImagePlus("hs.tif", vol, GRAY8)
    imp.open_as_hyperstack = True
    mw = MainWindow()
    win = mw.open_image(imp, show=False)

    assert win.hyper_stack is True
    assert win.c_selector is not None
    assert win.z_selector is not None
    assert win.t_selector is not None

    # Move C -> 2, Z -> 3, T -> 2 independently and verify other axes persist.
    win.c_selector.bar.setValue(2)
    assert imp.position == (2, 1, 1)
    assert imp.current_slice == imp.stack_index(2, 1, 1)

    win.z_selector.bar.setValue(3)
    assert imp.position == (2, 3, 1)
    assert imp.current_slice == imp.stack_index(2, 3, 1)

    win.t_selector.bar.setValue(2)
    assert imp.position == (2, 3, 2)
    assert imp.current_slice == imp.stack_index(2, 3, 2)

    # `update_slice_selector` honors `if hyperStack: return` and never clobbers z_selector.
    win.update_slice_selector()
    assert win.z_selector.bar.maximum() == 3
    assert win.z_selector.bar.value() == 3

    # Programmatic `set_position` + repaint syncs all hyperstack selectors.
    imp.set_position(1, 2, 1)
    imp.repaint_window()
    app.processEvents()
    assert (
        win.c_selector.bar.value(),
        win.z_selector.bar.value(),
        win.t_selector.bar.value(),
    ) == (1, 2, 1)

    # Locked image guard preserves position.
    assert imp.lock() is True
    try:
        win.z_selector.bar.setValue(3)
        assert imp.position == (1, 2, 1)
    finally:
        imp.unlock()


def test_stack_window_1d_t_and_c_stacks_scrub_full_range(app):
    mw = MainWindow()

    # 1D T-stack (T=5, Z=1, C=1)
    t_vol = np.zeros((5, 1, 1, 8, 8), dtype=np.uint8)
    for t in range(5):
        t_vol[t, 0, 0] = t * 40
    t_imp = ImagePlus("tstack.tif", t_vol, GRAY8)
    t_win = mw.open_image(t_imp, show=False)
    assert t_win.hyper_stack is False
    assert t_win.z_selector is not None
    assert t_win.z_selector.bar.maximum() == 5

    t_win.z_selector.bar.setValue(4)
    assert t_imp.current_slice == 4
    assert t_imp.position == (1, 1, 4)
    # `update_slice_selector` must keep stack_size (5), NOT n_slices (1).
    t_win.update_slice_selector()
    assert t_win.z_selector.bar.maximum() == 5
    assert t_win.z_selector.bar.value() == 4

    # 1D C-stack (T=1, Z=1, C=3, non-hyperstack)
    c_vol = np.zeros((1, 1, 3, 8, 8), dtype=np.uint8)
    for c in range(3):
        c_vol[0, 0, c] = (c + 1) * 50
    c_imp = ImagePlus("cstack.tif", c_vol, GRAY8)
    c_win = mw.open_image(c_imp, show=False)
    assert c_win.hyper_stack is False
    assert c_win.z_selector is not None
    c_win.z_selector.bar.setValue(3)
    assert c_imp.current_slice == 3
    assert c_imp.position == (3, 1, 1)
    c_win.update_slice_selector()
    assert c_win.z_selector.bar.maximum() == 3
    assert c_win.z_selector.bar.value() == 3


def test_hyperstack_subtitle_matches_fiji_reference_and_skips_ch_prefix():
    got = image_window.subtitle(
        64, 64, 16, 24, 1, "h1",
        hyperstack=True, channels=2, slices=3, frames=4, channel=1, z_slice=1, frame=1,
    )
    assert got == "c:1/2 z:1/3 t:1/4 (h1); 64x64 pixels; 16-bit; 192K"

    # `ch:` labels are suppressed per StackWindow.java:270.
    got_ch = image_window.subtitle(
        64, 64, 16, 24, 1, "ch:1",
        hyperstack=True, channels=2, slices=3, frames=4, channel=2, z_slice=2, frame=3,
    )
    assert got_ch == "c:2/2 z:2/3 t:3/4; 64x64 pixels; 16-bit; 192K"

    # Animating drops dimensions/size tail.
    got_anim = image_window.subtitle(
        64, 64, 16, 24, 1, "h1", animating=True,
        hyperstack=True, channels=2, slices=3, frames=4, channel=2, z_slice=3, frame=4,
    )
    assert got_anim == "c:2/2 z:3/3 t:4/4"


# ===========================================================================
# 1B. Canvas, CompositeImage, ImagePlus & ext/display rendering
# ===========================================================================


def test_color_mode_composite_threshold_forks_channel_lut_and_syncs_on_switch(app):
    vol = np.zeros((1, 1, 2, 4, 4), dtype=np.uint8)
    vol[0, 0, 0] = np.array(
        [[20, 20, 200, 200], [20, 20, 200, 200], [100, 100, 100, 100], [50, 50, 50, 50]],
        dtype=np.uint8,
    )
    vol[0, 0, 1] = 150
    imp = ImagePlus("col.tif", vol, GRAY8)
    composite_image.wrap(imp, mode=composite_image.COLOR)
    # Channel 1 = red, Channel 2 = green.
    mw = MainWindow()
    win = mw.open_image(imp, show=False)

    # Set RED_LUT threshold on channel 1 -> base_color_model must fork channel 1's RED LUT.
    imp.set_threshold(150, 255, image_processor.RED_LUT)
    assert imp.base_color_model is not None
    assert tuple(imp.base_color_model.palette[100]) == (100, 0, 0)
    # Active color_model exposes painted threshold palette (entry 200 = pure red, 100 = ch1 red).
    assert tuple(imp.color_model.palette[200]) == (255, 0, 0)
    assert tuple(imp.color_model.palette[100]) == (100, 0, 0)

    # Switch to channel 2 -> syncs to green LUT and clears stale threshold fork.
    imp.set_position(2, 1, 1)
    assert imp.base_color_model is None
    assert tuple(imp.color_model.palette[150]) == (0, 150, 0)

    # Canvas renders green pixel on channel 2 via Indexed8.
    win.canvas.refresh_pixels()
    assert win.canvas._qimg.format() == QImage.Format_Indexed8
    assert (win.canvas._qimg.pixel(0, 0) & 0xFFFFFF) == 0x009600


def test_threshold_rendering_8bit_no_double_map_and_16_32bit_substitution(app):
    mw = MainWindow()

    # 8-bit with narrowed B&C (50..200) and RED_LUT threshold (100..150):
    arr8 = np.array([[40, 100, 125, 220]], dtype=np.uint8)
    imp8 = ImagePlus.from_array("t8.tif", arr8, image_type=GRAY8)
    imp8.set_display_range(50, 200)
    imp8.set_threshold(100, 150, image_processor.RED_LUT)
    win8 = mw.open_image(imp8, show=False)
    disp8, _ = imp8.display_image()
    # Raw pixel indices preserved (no B&C ramp double-mapping!).
    assert disp8.tolist() == [[40, 100, 125, 220]]
    assert win8.canvas._qimg.format() == QImage.Format_Indexed8
    # Pixels 100 and 125 are pure red; 40 and 220 stay grayscale.
    assert (win8.canvas._qimg.pixel(1, 0) & 0xFFFFFF) == 0xFF0000
    assert (win8.canvas._qimg.pixel(2, 0) & 0xFFFFFF) == 0xFF0000
    assert (win8.canvas._qimg.pixel(0, 0) & 0xFFFFFF) == 0x282828
    assert (win8.canvas._qimg.pixel(3, 0) & 0xFFFFFF) == 0xDCDCDC

    # 16-bit RED_LUT substitution: in-range -> 255 (pure red), out-of-range bright -> <=254 (not red),
    # scaling background with ShortProcessor.java:132-146 (`scale = 255.0 / (max - min + 1)`).
    arr16 = np.array([[0, 500, 1000, 2000, 4000]], dtype=np.uint16)
    imp16 = ImagePlus.from_array("t16.tif", arr16, image_type=GRAY16)
    imp16.set_display_range(0, 4000)
    imp16.set_threshold(400, 1200, image_processor.RED_LUT)
    win16 = mw.open_image(imp16, show=False)
    disp16, _ = imp16.display_image()
    assert disp16[0, 1] == 255 and disp16[0, 2] == 255
    assert disp16[0, 3] == 127  # int(2000 * 255 / 4001 + 0.5) == 127 (not 128 from 256 scale)
    assert disp16[0, 4] == 254  # bright pixel outside threshold capped at 254
    assert (win16.canvas._qimg.pixel(1, 0) & 0xFFFFFF) == 0xFF0000
    assert (win16.canvas._qimg.pixel(4, 0) & 0xFFFFFF) == 0xFEFEFE

    # 16-bit BLACK_AND_WHITE_LUT is always 255 in-range / 0 outside regardless of blackBackground.
    prefs.set_black_background(False)
    imp16.set_threshold(400, 1200, image_processor.BLACK_AND_WHITE_LUT)
    assert imp16.display_image().pixels.tolist() == [[0, 255, 255, 0, 0]]
    assert _decode_png_rgb(ext_display.render_image_png(imp16))[0, :, 0].tolist() == [0, 255, 255, 0, 0]

    # 16-bit NO_LUT_UPDATE must NOT substitute pixels.
    imp16.set_threshold(400, 1200, image_processor.NO_LUT_UPDATE)
    disp16_no, _ = imp16.display_image()
    assert disp16_no[0, 1] != 255

    # 32-bit RED_LUT & BLACK_AND_WHITE_LUT substitution (both blackBackground=False and True):
    arr32 = np.array([[0.0, 2.5, 5.0, 10.0]], dtype=np.float32)
    imp32 = ImagePlus.from_array("t32.tif", arr32, image_type=GRAY32)
    imp32.set_display_range(0.0, 10.0)
    imp32.set_threshold(2.0, 6.0, image_processor.RED_LUT)
    disp32, _ = imp32.display_image()
    assert disp32[0, 1] == 255 and disp32[0, 2] == 255 and disp32[0, 3] == 254

    for bb in (False, True):
        prefs.set_black_background(bb)
        imp32.set_threshold(2.0, 6.0, image_processor.BLACK_AND_WHITE_LUT)
        disp32_bw, _ = imp32.display_image()
        assert disp32_bw.tolist() == [[0, 255, 255, 0]]
        assert _decode_png_rgb(ext_display.render_image_png(imp32))[0, :, 0].tolist() == [0, 255, 255, 0]


def test_canvas_composite_blend_inverted_lut_and_ext_display_virtual_safe(app):
    mw = MainWindow()

    # Composite SUM blend renders packed Format_RGB32 on Canvas.
    vol = np.zeros((1, 1, 2, 4, 4), dtype=np.uint8)
    vol[0, 0, 0] = 100  # red
    vol[0, 0, 1] = 200  # green
    comp = ImagePlus("blend.tif", vol, GRAY8)
    composite_image.wrap(comp, mode=composite_image.COMPOSITE)
    win = mw.open_image(comp, show=False)
    assert win.canvas._qimg.format() == QImage.Format_RGB32
    assert (win.canvas._qimg.pixel(0, 0) & 0xFFFFFF) == 0x64C800

    # Disabling all channels renders black (0, 0, 0) in every projection mode (SUM/MAX/MIN/INVERT).
    composite_image.set_active_channels(comp, [False, False])
    for proj in ("SUM", "MAX", "MIN", "INVERT"):
        comp.set_prop("CompositeProjection", proj)
        rgb_zero = _decode_png_rgb(ext_display.render_image_png(comp))
        assert tuple(rgb_zero[0, 0]) == (0, 0, 0)
    comp.set_prop("CompositeProjection", "Sum")

    # Disabling channel 2 renders red only in both Canvas and ext.display.render_image_png.
    composite_image.set_active_channels(comp, [True, False])
    win.canvas.refresh_pixels()
    assert (win.canvas._qimg.pixel(0, 0) & 0xFFFFFF) == 0x640000
    rgb_png = _decode_png_rgb(ext_display.render_image_png(comp))
    assert tuple(rgb_png[0, 0]) == (100, 0, 0)

    # COLOR mode + painted threshold in ext.display.render_image_png.
    composite_image.set_mode(comp, composite_image.COLOR)
    comp.set_threshold(90, 110, image_processor.RED_LUT)
    rgb_thr = _decode_png_rgb(ext_display.render_image_png(comp))
    assert tuple(rgb_thr[0, 0]) == (255, 0, 0)

    # Inverted grayscale LUT keeps Format_Grayscale8 with inverted pixels (QIMAGE_FORMAT intact).
    assert set(ui_canvas.QIMAGE_FORMAT) == {
        image_plus.INDEX_COLOR_MODEL,
        image_plus.DIRECT_COLOR_MODEL,
    }
    inv_imp = ImagePlus.from_array("inv.tif", np.array([[10, 250]], dtype=np.uint8), image_type=GRAY8)
    inv_imp.color_model = lut.grayscale().create_inverted_lut()
    inv_win = mw.open_image(inv_imp, show=False)
    assert inv_win.canvas._qimg.format() == QImage.Format_Grayscale8
    assert (inv_win.canvas._qimg.pixel(0, 0) & 0xFFFFFF) == 0xF5F5F5
    assert (inv_win.canvas._qimg.pixel(1, 0) & 0xFFFFFF) == 0x050505

    # Virtual-stack safety of ext.display.render_image_png (only requested slice read, non-mutating).
    class _SpyPlanes(PlaneSource):
        def __init__(self):
            self.reads = []
            self.data = np.arange(2 * 3 * 1 * 4 * 4, dtype=np.uint16).reshape(2, 3, 1, 4, 4)

        @property
        def shape(self):
            return self.data.shape

        @property
        def dtype(self):
            return self.data.dtype

        def plane(self, t, z, c):
            self.reads.append((t, z, c))
            return self.data[t, z, c]

        def reshaped(self, nT, nZ, nC):
            return self

        def is_virtual(self):
            return True

    spy = _SpyPlanes()
    vimp = ImagePlus("v.tif", spy, GRAY16)
    vimp.set_position(1, 1, 1)
    ext_display.render_image_png(vimp, slice_z=2, frame_t=1)
    assert spy.reads == [(1, 2, 0)]
    assert vimp.position == (1, 1, 1)


# ===========================================================================
# 1C. MainWindow shortcut forwarding + StackWindow wheel & `<`/`>` stepping
# ===========================================================================


def test_mainwindow_shortcut_forwarding_and_text_guard(app, monkeypatch):
    mw = MainWindow()
    imp = ImagePlus.from_array("sc.tif", np.full((8, 8), 10, dtype=np.uint8), image_type=GRAY8)
    win = mw.open_image(imp, show=False)

    triggered: list[str] = []
    monkeypatch.setattr(mw, "_run", lambda lbl: triggered.append(lbl))

    # Ctrl+I -> Show Info..., Ctrl+Shift+I -> Invert on ImageWindow forward to MainWindow.
    ev_i = QKeyEvent(QEvent.Type.KeyPress, Qt.Key_I, Qt.ControlModifier, "i")
    win.keyPressEvent(ev_i)
    assert "Show Info..." in triggered
    ev_si = QKeyEvent(
        QEvent.Type.KeyPress, Qt.Key_I, Qt.ControlModifier | Qt.ShiftModifier, "I"
    )
    win.keyPressEvent(ev_si)
    assert "Invert" in triggered

    # Alt+Shift+T on ImageWindow toggles theme via MainWindow (restore original theme afterwards).
    from pyfiji.ui import theme as ui_theme

    orig_theme = ui_theme.current_theme().name
    try:
        ev_theme = QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key_T, Qt.AltModifier | Qt.ShiftModifier, "T"
        )
        win.keyPressEvent(ev_theme)
        assert ui_theme.current_theme().name != orig_theme
    finally:
        ui_theme.apply_theme(orig_theme, persist=False)

    # Ctrl+L focuses search field.
    focused = []
    monkeypatch.setattr(mw.status_bar, "focus_search", lambda: focused.append(True))
    ev_l = QKeyEvent(QEvent.Type.KeyPress, Qt.Key_L, Qt.ControlModifier, "l")
    win.keyPressEvent(ev_l)
    assert focused == [True]

    # Tool window (`PlugInFrame`) opened via MainWindow also forwards shortcuts.
    from pyfiji.ui.line_width_adjuster import LineWidthAdjusterWindow

    monkeypatch.setattr(LineWidthAdjusterWindow, "show", lambda self: None)
    tool_win = mw._open_line_width_adjuster()
    triggered.clear()
    ev_tool = QKeyEvent(
        QEvent.Type.KeyPress, Qt.Key_I, Qt.ControlModifier | Qt.ShiftModifier, "I"
    )
    QApplication.sendEvent(tool_win, ev_tool)
    assert "Invert" in triggered
    tool_win.close()

    # When focus widget is a QLineEdit, dispatch_shortcut must return False (do not steal).
    le = QLineEdit()
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: le))
    ev_c = QKeyEvent(QEvent.Type.KeyPress, Qt.Key_I, Qt.ControlModifier, "i")
    assert mw.dispatch_shortcut(ev_c) is False
    le.deleteLater()


def test_stack_window_wheel_and_angle_bracket_slice_stepping(app):
    mw = MainWindow()
    vol = np.zeros((2, 3, 2, 16, 16), dtype=np.uint8)
    hs = ImagePlus("wheel_hs.tif", vol, GRAY8)
    hs.open_as_hyperstack = True
    win = mw.open_image(hs, show=False)

    def _wheel(dy: int, mods=Qt.NoModifier):
        return QWheelEvent(
            QPointF(4, 4),
            QPointF(4, 4),
            QPoint(0, 0),
            QPoint(0, dy),
            Qt.NoButton,
            mods,
            Qt.NoScrollPhase,
            False,
        )

    # Plain wheel down steps Z forward (1 -> 2), wheel up steps back (2 -> 1).
    win.wheelEvent(_wheel(-120))
    assert hs.position == (1, 2, 1)
    assert win.z_selector.bar.value() == 2
    win.wheelEvent(_wheel(120))
    assert hs.position == (1, 1, 1)
    assert win.z_selector.bar.value() == 1

    # Ctrl + wheel zooms instead of stepping slices.
    mag_before = win.canvas.mag
    win.wheelEvent(_wheel(120, Qt.ControlModifier))
    assert win.canvas.mag > mag_before
    assert hs.position == (1, 1, 1)

    # `>` / `<` step channels on hyperstack; Ctrl+`>` steps Z; Alt+`>` and Alt+wheel step T.
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Greater, Qt.ShiftModifier, ">"))
    assert hs.position == (2, 1, 1)
    assert win.c_selector.bar.value() == 2
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Less, Qt.ShiftModifier, "<"))
    assert hs.position == (1, 1, 1)
    assert win.c_selector.bar.value() == 1
    win.keyPressEvent(
        QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Period, Qt.ControlModifier, ".")
    )
    assert hs.position == (1, 2, 1)
    win.keyPressEvent(
        QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Period, Qt.AltModifier, ".")
    )
    assert hs.position == (1, 2, 2)
    win.wheelEvent(_wheel(120, Qt.AltModifier))
    assert hs.position == (1, 2, 1)

    # Locked hyperstack must NOT broadcast `_sync_windows` and must snap dragged slider back.
    synced: list[object] = []
    orig_sync = win._sync_windows
    win._sync_windows = lambda sel: synced.append(sel)
    assert hs.lock() is True
    try:
        win.wheelEvent(_wheel(-120))
        win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Greater, Qt.ShiftModifier, ">"))
        win.z_selector.bar.setValue(3)
        assert hs.position == (1, 2, 1)
        assert win.z_selector.bar.value() == 2
        assert synced == []
    finally:
        win._sync_windows = orig_sync
        hs.unlock()

    # Plain Z-stack wheel & `<`/`>` stepping.
    plain = ImagePlus("plain_z.tif", np.zeros((1, 4, 1, 16, 16), dtype=np.uint8), GRAY8)
    pwin = mw.open_image(plain, show=False)
    pwin.wheelEvent(_wheel(-120))
    assert plain.current_slice == 2
    pwin.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Period, Qt.NoModifier, "."))
    assert plain.current_slice == 3
    pwin.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Comma, Qt.NoModifier, ","))
    assert plain.current_slice == 2


# ===========================================================================
# 1D. Thread-safe wiring of the 5 Qt dialogs + available_font_families_listener
# ===========================================================================


def test_mainwindow_wires_five_dialogs_and_fonts_thread_safely(app, monkeypatch):
    mw = MainWindow()

    assert html_dialog.show_listener is not None
    assert color_thresholder.show_listener is not None
    assert channel_arranger.show_listener is not None
    assert lut_editor.show_listener is not None
    assert plot_window.show_listener is not None
    assert ij1_text.available_font_families_listener is not None

    gui_thread = QApplication.instance().thread()

    # 1. HTMLDialog from worker thread runs on GUI thread and propagates errors.
    seen_threads: list[object] = []

    def _fake_html_modal(dlg):
        seen_threads.append(dlg.thread())
        dlg.accept()
        return 1

    monkeypatch.setattr(ui_html_dialog, "run_modal", _fake_html_modal)
    _run_on_worker_while_pumping_qt(
        app, lambda: html_dialog.HTMLDialog("Info", "<p>hello</p>", modal=True)
    )
    assert seen_threads == [gui_thread]

    monkeypatch.setattr(
        ui_html_dialog, "run_modal", lambda _dlg: (_ for _ in ()).throw(RuntimeError("html-boom"))
    )
    with pytest.raises(RuntimeError, match="html-boom"):
        _run_on_worker_while_pumping_qt(
            app, lambda: html_dialog.HTMLDialog("Err", "<p>x</p>", modal=True)
        )

    # 2. ChannelArranger from worker thread marshals to GUI & Escape/reject marks canceled.
    arr_threads: list[object] = []

    def _fake_arranger_modal(dlg):
        arr_threads.append(dlg.thread())
        dlg.reject()
        return 0

    monkeypatch.setattr(ui_channel_arranger, "run_modal", _fake_arranger_modal)
    c2 = composite_image.wrap(
        ImagePlus("ca.tif", np.zeros((1, 1, 2, 6, 6), dtype=np.uint8), GRAY8),
        mode=composite_image.COMPOSITE,
    )
    WindowManager.set_current_image(c2)
    gd_ca = type("_GD", (), {"was_canceled": False, "was_oked": True, "cells": [], "help_url": None})()
    _run_on_worker_while_pumping_qt(
        app, lambda: channel_arranger.show_listener(channel_arranger.ChannelArranger(), gd_ca)
    )
    assert arr_threads == [gui_thread]
    assert gd_ca.was_canceled is True and gd_ca.was_oked is False

    # 3. LUT Editor from worker thread marshals to GUI & Escape/reject marks canceled.
    lut_threads: list[object] = []

    def _fake_lut_modal(dlg):
        lut_threads.append(dlg.thread())
        dlg.reject()
        return 0

    monkeypatch.setattr(ui_lut_editor, "run_modal", _fake_lut_modal)
    g8 = ImagePlus.from_array("le.tif", np.zeros((6, 6), dtype=np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(g8)
    ed = lut_editor.LUT_Editor()
    ed.imp = g8
    ed.color_panel = lut_editor.ColorPanel(g8)
    gd_le = type("_GD", (), {"was_canceled": False, "was_oked": True})()
    _run_on_worker_while_pumping_qt(app, lambda: lut_editor.show_listener(ed, gd_le))
    assert lut_threads == [gui_thread]
    assert gd_le.was_canceled is True and gd_le.was_oked is False

    # 4. ColorThresholder via MainWindow marshals to GUI and registers in _plug_in_frames.
    rgb_imp = ImagePlus.from_array("ct.tif", np.zeros((6, 6), dtype=np.uint32), image_type=image_plus.COLOR_RGB)
    WindowManager.set_current_image(rgb_imp)
    monkeypatch.setattr(ui_color_thresholder.ColorThresholderWindow, "show", lambda self: None)
    ct_win = _run_on_worker_while_pumping_qt(
        app, lambda: color_thresholder.ColorThresholder().run("")
    )
    assert isinstance(ct_win, ui_color_thresholder.ColorThresholderWindow)
    assert ct_win.thread() is gui_thread
    assert ct_win in mw._plug_in_frames
    ct_win.close()

    # 5. PlotWindow `existing_win` branch from worker thread marshals to GUI, sums heights,
    #    and replaces (rather than duplicates) PlotWindowWidget on repeated show calls.
    monkeypatch.setattr(ui_main_window, "display", lambda _w: None)
    p = plot_mod.Plot("Profile", "X", "Y", [0.0, 1.0, 2.0], [1.0, 4.0, 2.0])
    pw = _run_on_worker_while_pumping_qt(app, lambda: plot_window.open_window(p))
    assert isinstance(pw.ui_window, ui_plot_window.PlotWindowWidget)
    assert pw.ui_window.thread() is gui_thread
    assert not pw.ui_window.isHidden()
    assert len(pw.imp.win.selectors) == 1
    assert pw.imp.win.slider_height == image_window.slider_height(
        [s.height() for s in pw.imp.win.selectors]
    )
    panel2 = _run_on_worker_while_pumping_qt(app, lambda: plot_window.show_listener(pw))
    assert isinstance(panel2, ui_plot_window.PlotWindowWidget)
    assert len(pw.imp.win.selectors) == 1
    assert pw.imp.win.selectors[0] is panel2

    # 6. `text.get_fonts()` from a worker thread succeeds safely via GUI-cached families.
    fams = _run_on_worker_while_pumping_qt(app, ij1_text.get_fonts)
    assert fams[:3] == ["SansSerif", "Serif", "Monospaced"]


# ===========================================================================
# 2A, 2B, 2C. Live crashes, `src/ij/` interop & Recorder Python mode
# ===========================================================================


def test_ij_get_directory_live_crashes_fixed(tmp_path):
    from pyfiji.ij1 import macro

    # 1. `call("ij.IJ.getDirectory", "temp")` via macro interpreter no longer crashes.
    res = api.run_macro('return call("ij.IJ.getDirectory", "temp");')
    assert isinstance(res["return_value"], str) and len(res["return_value"]) > 0

    # 2. `RoiManager.multi_crop()` (directory=None dialog path) executes both
    #    `ij_module.get_directory("downloads")` and `ij_module.add_separator(...)`.
    imp = ImagePlus.from_array("mc.tif", np.arange(64, dtype=np.uint8).reshape(8, 8), image_type=GRAY8)
    WindowManager.set_current_image(imp)
    rm = roi_manager.RoiManager(show=False)
    rm.add_roi(roi_mod.Roi(1, 1, 3, 3))
    out_dir = tmp_path / "crops"
    out_dir.mkdir()
    macro.set_options(f"dir=[{out_dir}] format=tif save")
    try:
        rm.multi_crop()
    finally:
        macro.set_options(None)
    assert list(out_dir.glob("*.tif"))


def test_src_ij_in_place_filters_constructors_luts_and_fijera_api_unwrap(tmp_path):
    # ByteProcessor(..., bytes) and LUT(bytes, ...) via np.frombuffer.
    bp = ByteProcessor(2, 2, bytes([10, 20, 30, 40]))
    assert bp.toNumpy().tolist() == [[10, 20], [30, 40]]
    ramp_bytes = bytes(range(256))
    red_lut = IjLUT(ramp_bytes, bytes(256), bytes(256))
    assert red_lut.getRed(200) == 200 and red_lut.getGreen(200) == 0

    # ImagePlus(title, ip) and ImagePlus(title, stack).
    imp_from_ip = ij.ImagePlus("from_ip", bp)
    assert imp_from_ip.getWidth() == 2 and imp_from_ip.getHeight() == 2
    assert imp_from_ip.getProcessor().getPixel(1, 1) == 40

    stk = ij.ImageStack(3, 3)
    stk.addSlice("s1", np.full((3, 3), 7, dtype=np.uint8))
    stk.addSlice("s2", np.full((3, 3), 9, dtype=np.uint8))
    imp_from_stk = ij.ImagePlus("from_stk", stk)
    assert imp_from_stk.getStackSize() == 2
    imp_from_stk.setSlice(2)
    assert imp_from_stk.getProcessor().getPixel(0, 0) == 9

    # In-place filter mutations via imp.getProcessor() (previously silent no-ops!).
    src = np.zeros((9, 9), dtype=np.uint8)
    src[4, 4] = 255
    imp_rank = ij.ImagePlus("rank", src.copy())
    ip_rank = imp_rank.getProcessor()
    ret_rank = RankFilters().rank(ip_rank, 1.0, RankFilters.MEDIAN)
    assert isinstance(ret_rank, ImageProcessor)
    assert int(imp_rank.getProcessor().getPixel(4, 4)) == 0

    grad = np.tile(np.linspace(50, 200, 16, dtype=np.uint8), (16, 1))
    imp_bs = ij.ImagePlus("bs", grad.copy())
    ret_bs = BackgroundSubtracter().rollingBallBackground(imp_bs.getProcessor(), 5.0)
    assert isinstance(ret_bs, ImageProcessor)
    assert not np.array_equal(imp_bs.getProcessor().toNumpy(), grad)

    imp_conv = ij.ImagePlus("conv", src.copy())
    ret_conv = Convolver().convolve(imp_conv.getProcessor(), [1.0] * 9, 3, 3)
    assert isinstance(ret_conv, ImageProcessor)
    assert int(imp_conv.getProcessor().getPixel(4, 4)) < 255

    box = np.zeros((9, 9), dtype=np.uint8)
    box[2:7, 2:7] = 255
    imp_edm = ij.ImagePlus("edm", box.copy())
    ret_edm = EDM().toEDM(imp_edm.getProcessor())
    assert isinstance(ret_edm, ImageProcessor)
    assert int(imp_edm.getProcessor().getPixel(4, 4)) == 3

    yy, xx = np.ogrid[:32, :48]
    circles = np.where(
        ((yy - 16) ** 2 + (xx - 15) ** 2 <= 10 ** 2)
        | ((yy - 16) ** 2 + (xx - 31) ** 2 <= 10 ** 2),
        255,
        0,
    ).astype(np.uint8)
    imp_ws = ij.ImagePlus("ws", circles.copy())
    ret_ws = EDM().toWatershed(imp_ws.getProcessor())
    assert isinstance(ret_ws, ImageProcessor)
    assert int(imp_ws.getProcessor().toNumpy()[:, 23].min()) == 0
    assert not np.array_equal(imp_ws.getProcessor().toNumpy(), circles)

    imp_gb = ij.ImagePlus("gb", src.copy())
    ret_gb = GaussianBlur().blurGaussian(imp_gb.getProcessor(), 1.0)
    assert isinstance(ret_gb, ImageProcessor)
    assert int(imp_gb.getProcessor().getPixel(4, 4)) < 255

    # MaximumFinder.findMaxima returns a wrapped ByteProcessor (wrap_plane -> wrap_processor).
    mf_out = MaximumFinder().findMaxima(
        ij.ImagePlus("mf", box.copy()).getProcessor(),
        10.0, 0, MaximumFinder.SINGLE_POINTS, False, False,
    )
    assert isinstance(mf_out, ByteProcessor)
    assert mf_out.getWidth() == 9

    # imp.getProcessor() passes imp=self so setThreshold/setMinAndMax reach imp.
    imp_thr = ij.ImagePlus("thr", np.array([[10, 100, 200]], dtype=np.uint8))
    ip_thr = imp_thr.getProcessor()
    ip_thr.setThreshold(50, 150, ImageProcessor.RED_LUT)
    assert imp_thr.isThreshold() is True
    assert unwrap(imp_thr).base_color_model is not None
    ip_thr.setMinAndMax(20, 180)
    assert (imp_thr.getDisplayRangeMin(), imp_thr.getDisplayRangeMax()) == (20.0, 180.0)

    # wrap_imp returns CompositeImage; setChannelLut(lut) / setChannelLut(lut, c) / setLut unwrap LUT.
    raw_comp = composite_image.wrap(
        ImagePlus("wc.tif", np.zeros((1, 1, 2, 4, 4), dtype=np.uint8), GRAY8),
        mode=composite_image.COLOR,
    )
    wrapped_comp = wrap_imp(raw_comp)
    assert isinstance(wrapped_comp, ij.CompositeImage)
    wrapped_comp.setChannelLut(red_lut)
    wrapped_comp.setChannelLut(red_lut, 2)
    wrapped_comp.setLut(red_lut)
    assert wrapped_comp.getChannelLut(2).palette[200, 0] == 200
    raw_comp.win = object()
    try:
        blue_lut = IjLUT(bytes(256), bytes(256), ramp_bytes)
        wrapped_comp.setLut(blue_lut)
        assert tuple(raw_comp._color_model.palette[200]) == (0, 0, 200)
    finally:
        raw_comp.win = None

    # ChannelSplitter.getChannel returns ij.ImageStack, and ImageStack() is idempotent.
    ch_stk = ChannelSplitter.getChannel(wrapped_comp, 2)
    assert isinstance(ch_stk, ij.ImageStack)
    assert ch_stk.getSize() == 1
    assert isinstance(ij.ImageStack(ch_stk), ij.ImageStack)
    assert ij.ImageStack(ch_stk).getSize() == 1

    # fijera.api unwraps ij._Wrapper._inner cleanly.
    arr_np = fijera.api.to_numpy(imp_from_ip)
    assert arr_np.tolist() == [[10, 20], [30, 40]]
    fijera.api.set_calibration(imp_from_ip, pixel_width=0.5, unit="um")
    assert fijera.api.get_calibration(imp_from_ip)["pixel_width"] == pytest.approx(0.5)

    ij_roi = IjRoi(0, 0, 2, 2)
    mask = fijera.api.roi_to_mask(ij_roi, (4, 4))
    assert int(mask.sum()) == 4
    labels = fijera.api.rois_to_labels((r for r in [ij_roi]), (4, 4))
    assert int((labels == 1).sum()) == 4
    fijera.api.show_overlay(imp_from_ip, [ij_roi])
    assert unwrap(imp_from_ip).overlay is not None

    ij_rt = IjResultsTable()
    ij_rt.incrementCounter()
    ij_rt.addValue("Area", 42.0)
    rows = fijera.api.results_to_dicts(ij_rt)
    assert rows == [{"Area": 42.0}]

    ome_out = tmp_path / "wrapped.ome.tiff"
    fijera.api.save_ome_tiff(imp_from_ip, ome_out)
    assert ome_out.is_file()


def test_recorder_python_mode_and_adr0023_boundary():
    # ADR 0023 check: `src/pyfiji/ij1/macro_runner.py` must never import `pyfiji.ext`.
    mr_path = pathlib.Path(macro_runner.__file__)
    tree = ast.parse(mr_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("pyfiji.ext")
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("pyfiji.ext")

    ext.install(None)
    assert macro_runner.python_runner_listener is not None

    imp = ImagePlus.from_array("rec.tif", np.full((4, 4), 10, dtype=np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp)

    # Recorder Run (selected line directly) + Create -> Editor -> Run.
    buf: list[str] = []
    recorder.opened(object(), buf)
    recorder.script_output = True
    try:
        recorder.run_code('IJ.run(imp, "Invert", "");\n', "Script.py")
        assert int(imp.plane()[0, 0]) == 245

        name, created = recorder.create_macro(
            'IJ.run(imp, "Invert", "");\n', "Script.py", "Python"
        )
        assert name == "Script.py"
        assert "imp = IJ.getImage();" in created
        macro_runner.Macro_Runner().run_python(created, "")
        assert int(imp.plane()[0, 0]) == 10
    finally:
        recorder.closed()


# ===========================================================================
# 3A, 3B, 3C, 3D. open_image edge bugs, namespaces, and macro_to_python 240/240
# ===========================================================================


def test_open_image_edge_bugs_multiseries_pyramid_folder_and_remote_zarr(tmp_path):
    tifffile = pytest.importorskip("tifffile")

    # 1. Multi-series CZYX OME-TIFF with virtual=True, scene=...
    ms_path = tmp_path / "multiseries.ome.tiff"
    s0 = np.full((2, 2, 8, 8), 11, dtype=np.uint16)
    s0[1, 1] = 22
    s1 = np.full((1, 3, 6, 6), 33, dtype=np.uint16)
    s1[0, 2] = 44
    with tifffile.TiffWriter(ms_path, ome=True) as tw:
        tw.write(s0, metadata={"axes": "CZYX"})
        tw.write(s1, metadata={"axes": "CZYX"})

    v0 = api.open_image(ms_path, virtual=True, scene=0)
    assert (v0.n_channels, v0.n_slices, v0.height, v0.width) == (2, 2, 8, 8)
    assert int(v0.plane(c=2, z=2)[0, 0]) == 22

    v1 = api.open_image(ms_path, virtual=True, scene=1)
    assert (v1.n_channels, v1.n_slices, v1.height, v1.width) == (1, 3, 6, 6)
    assert int(v1.plane(c=1, z=3)[0, 0]) == 44

    # 2. Pyramidal TIFF with level=0 and level=1 (eager + virtual).
    pyr_path = tmp_path / "pyramid.ome.tiff"
    lvl0 = np.full((16, 16), 100, dtype=np.uint16)
    lvl1 = np.full((8, 8), 55, dtype=np.uint16)
    with tifffile.TiffWriter(pyr_path, ome=True) as tw:
        tw.write(lvl0, subifds=1, metadata={"axes": "YX"})
        tw.write(lvl1, subfiletype=1)

    p0 = api.open_image(pyr_path, level=0)
    p1 = api.open_image(pyr_path, level=1)
    vp1 = api.open_image(pyr_path, virtual=True, level=1)
    assert (p0.height, p0.width) == (16, 16)
    assert (p1.height, p1.width) == (8, 8) and int(p1.plane()[0, 0]) == 55
    assert (vp1.height, vp1.width) == (8, 8) and int(vp1.plane()[0, 0]) == 55

    # 3. Folder of TIFFs (eager + virtual), including mixed non-image files and subdirs.
    folder = tmp_path / "tif_series"
    folder.mkdir()
    (folder / "subdir").mkdir()
    (folder / "README.txt").write_text("notes", encoding="utf-8")
    (folder / "meta.json").write_text("{}", encoding="utf-8")
    for i in range(3):
        tifffile.imwrite(folder / f"img_{i:02d}.tif", np.full((6, 6), (i + 1) * 10, dtype=np.uint8))

    f_eager = api.open_image(folder)
    f_virt = api.open_image(folder, virtual=True)
    assert f_eager.stack_size() == 3 and int(f_eager.plane(z=3)[0, 0]) == 30
    assert f_virt.stack_size() == 3 and f_virt.planes.is_virtual()
    assert int(f_virt.plane(z=2)[0, 0]) == 20
    assert int(f_virt.plane(z=3)[0, 0]) == 30

    # 4. Remote HTTP `.ome.zarr` plate URL with `virtual=True, scene=...`.
    plate_dir = tmp_path / "plate.ome.zarr"
    well_a = ImagePlus.from_array("A1", np.full((8, 8), 77, dtype=np.uint8), image_type=GRAY8)
    well_b = ImagePlus.from_array("B2", np.full((8, 8), 99, dtype=np.uint8), image_type=GRAY8)
    api.save_ome_zarr_plate({"A/1": well_a, "B/2": well_b}, plate_dir)

    class _QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    handler = functools.partial(_QuietHandler, directory=str(tmp_path))
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        port = httpd.server_address[1]
        srv = threading.Thread(target=httpd.serve_forever, daemon=True)
        srv.start()
        try:
            url = f"http://127.0.0.1:{port}/plate.ome.zarr"
            ra = api.open_image(url, virtual=True, scene="A/1/0")
            rb = api.open_image(url, virtual=True, scene="B/2/0")
            assert int(ra.plane()[0, 0]) == 77
            assert int(rb.plane()[0, 0]) == 99
        finally:
            httpd.shutdown()
            srv.join(timeout=5.0)


def test_ext_annotations_not_shadowed_and_fijera_dir_complete():
    from pyfiji.ext import annotations

    assert hasattr(annotations, "load_rois")
    assert hasattr(annotations, "rois_to_geojson")

    names = dir(fijera)
    for expected in ("api", "ext", "ij1", "ui", "__version__"):
        assert expected in names


def test_macro_to_python_parses_all_240_corpus_macros_and_edge_cases():
    from benchmarks.macro_corpus import MACROS

    assert len(MACROS) == 240
    for spec in MACROS:
        py_src = scripting.macro_to_python(spec.ijm)
        ast.parse(py_src)

    # Explicit edge-case checks:
    for_le = scripting.macro_to_python("for (i=0; i<=5; i++) { x = i; }")
    assert "+ 1" in for_le and "range(" in for_le
    ast.parse(for_le)

    is_expr = scripting.macro_to_python('if (is("Batch Mode")) { x = 1; }')
    ast.parse(is_expr)
    assert "IJ.run_macro" in is_expr

    ext_nested = scripting.macro_to_python('print(Ext.getVal("a", 1) + 2);')
    ast.parse(ext_nested)

    # AST fallback must comment out only malformed if/else blocks without wiping valid neighbors.
    broken_block = scripting.macro_to_python(
        "a = 1;\nif (x @@@ y) {\n  b = 2;\n} else {\n  c = 3;\n}\nd = 4;\n"
    )
    ast.parse(broken_block)
    assert "\na = 1\n" in broken_block
    assert "\nd = 4\n" in broken_block


# ===========================================================================
# 4. Shared camera-scale peak-RAM bit-exact float32 path
# ===========================================================================


def test_float32_pixel_narrowing_bit_exact_and_low_peak_ram():
    edges = np.array(
        [
            -np.inf, np.inf, np.nan, -0.0, 0.0, -1.5, -0.5, -0.4, 0.4, 0.5,
            254.4, 254.5, 255.0, 255.4, 255.5, 256.0,
            65534.4, 65534.5, 65535.0, 65535.4, 65535.5, 65536.0,
            -2147483648.0, -2147483520.0, 2147483520.0, 2147483648.0, 1e30, -1e30,
        ],
        dtype=np.float32,
    )

    def _ref_java_int(x):
        a = np.asarray(x, dtype=np.float64)
        out = np.trunc(a)
        out = np.where(np.isnan(a), 0.0, out)
        return np.clip(out, float_processor.INT_MIN, float_processor.INT_MAX).astype(np.int64)

    def _ref_byte(x):
        v = np.asarray(x, dtype=np.float32) + np.float32(0.5)
        v = np.where(v < np.float32(0), np.float32(0), v)
        v = np.where(v > np.float32(255), np.float32(255), v)
        return _ref_java_int(v).astype(np.uint8)

    def _ref_short(x):
        v = np.asarray(x, dtype=np.float32) + np.float32(0.5)
        v = np.where(v < np.float32(0), np.float32(0), v)
        v = np.where(v > np.float32(65535), np.float32(65535), v)
        return _ref_java_int(v).astype(np.uint16)

    np.testing.assert_array_equal(float_processor.java_int(edges), _ref_java_int(edges))
    np.testing.assert_array_equal(byte_processor.set_pixels_from_float(edges), _ref_byte(edges))
    np.testing.assert_array_equal(short_processor.set_pixels_from_float(edges), _ref_short(edges))

    # 0-D scalar path stays safe too.
    assert int(byte_processor.set_pixels_from_float(np.float32(12.6))) == 13
    assert int(short_processor.set_pixels_from_float(np.float32(1000.6))) == 1001
    assert int(float_processor.java_int(np.float32(-3.9))) == -3

    # RGB 24-bit callers (`image_stack.set_voxels` & `slicer._setf`) must not
    # raise OverflowError on int32 `java_int` output under Windows + NumPy 2.x NEP 50.
    from pyfiji.ij1 import image_stack, slicer

    rgb_stk = image_stack.Stack(2, 2, image_type=image_plus.COLOR_RGB)
    rgb_stk.add_slice(np.zeros((2, 2), dtype=np.uint32))
    voxels = np.array([-3664896.0, 0.0, 16777215.0, -1.0], dtype=np.float32)
    rgb_stk.set_voxels(0, 0, 0, 2, 2, 1, voxels)
    assert rgb_stk.slices[0].ravel().tolist() == [
        (-3664896) & 0xFFFFFFFF,
        0,
        16777215,
        0xFFFFFFFF,
    ]
    rgb_plane = image_processor.Plane(np.zeros((2, 2), dtype=np.uint32), image_plus.COLOR_RGB)
    assert slicer._setf(rgb_plane, voxels).tolist() == [
        (-3664896) & 0xFFFFFFFF,
        0,
        16777215,
        0xFFFFFFFF,
    ]

    # Peak RAM check on a 1024x1024 float32 plane (4 MB input): stays well under float64/int64 overhead.
    big = np.linspace(-10.0, 70000.0, 1024 * 1024, dtype=np.float32).reshape(1024, 1024)
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        _ = byte_processor.set_pixels_from_float(big)
        _, peak_b = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        _ = short_processor.set_pixels_from_float(big)
        _, peak_s = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        _ = float_processor.java_int(big)
        _, peak_i = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # Old float64+int64 path peaked at ~21-24 MB for a 4 MB float32 plane; new path stays <= 13 MB.
    assert peak_b < 10 * 1024 * 1024
    assert peak_s < 11 * 1024 * 1024
    assert peak_i < 13 * 1024 * 1024
