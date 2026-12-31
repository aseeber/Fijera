"""Regression tests for Linux desktop testing fixes (v0.7.0)."""
from __future__ import annotations

import time

import numpy as np
import pytest

from pyfiji.ij1 import (
    about_box,
    channels,
    composite_image,
    executer,
    lut as lut_mod,
    lut_viewer,
    lut_window,
    roi,
    roi_manager,
    window_manager,
)
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ImagePlus


def test_about_box_compact_fallback_fits_inside_330x270():
    """Bare-install `330x270` overlay plan keeps all 7 text boxes strictly inside the canvas."""
    text = about_box.current_text()
    plan = about_box.overlay_plan(330, 270, max_memory=1)
    boxes = about_box.overlay_boxes(text, plan)
    assert len(boxes) == about_box.LINES
    for idx, (x, y, w, h) in boxes:
        assert 0 <= x and x + w <= 330, f"line {idx} horizontal clip: {(x, y, w, h)}"
        assert 0 <= y and y + h <= 270, f"line {idx} vertical clip: {(x, y, w, h)}"


def test_lut_viewer_uses_active_channel_lut_for_composite(monkeypatch):
    """`Show LUT` plots the active channel's color LUT on a composite hyperstack."""
    monkeypatch.setattr(lut_window, "show_listener", lambda w: w)
    arr = np.zeros((1, 1, 2, 16, 16), dtype=np.uint16)
    imp = ImagePlus("comp.tif", arr, GRAY16)
    imp.composite = True
    imp.display_mode = composite_image.COMPOSITE
    blue_pal = np.zeros((256, 3), dtype=np.uint8)
    blue_pal[:, 2] = np.arange(256, dtype=np.uint8)
    red_pal = np.zeros((256, 3), dtype=np.uint8)
    red_pal[:, 0] = np.arange(256, dtype=np.uint8)
    imp.luts = [lut_mod.Lut(blue_pal, 0.0, 255.0), lut_mod.Lut(red_pal, 0.0, 255.0)]
    imp.set_position(1, 1, 1)

    viewer = lut_viewer.LutViewer()
    viewer.setup("", imp)
    out = viewer.run(imp.processor())
    buf = out.plane()
    # Channel 1 is pure Blue, so pure-blue pixels (0xFF0000FF) appear in the plot.
    assert np.any((buf & 0x00FFFFFF) == 0x0000FF)


@pytest.mark.qt
def test_linux_gui_fixes_end_to_end(app):
    """Verify icon, modifier keys, TextRoi typing, async Measure, Show All, Channels, and close."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QCloseEvent, QKeyEvent

    from pyfiji.ui.main_window import MainWindow

    mw = MainWindow()
    assert not mw.windowIcon().isNull()

    imp = ImagePlus("gui_fix_test.tif", np.full((64, 64), 42, dtype=np.uint8), GRAY8)
    win = mw.open_image(imp, show=False)
    assert not win.windowIcon().isNull()

    # 1. Bare modifier keys & arrows must not zoom in (`"" in "+="` regression).
    mag0 = win.canvas.mag
    for key, mod in (
        (Qt.Key_Control, Qt.ControlModifier),
        (Qt.Key_Shift, Qt.ShiftModifier),
        (Qt.Key_Alt, Qt.AltModifier),
        (Qt.Key_Left, Qt.NoModifier),
    ):
        win.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, mod, ""))
    assert win.canvas.mag == mag0

    # 2. Text tool accepts typed input and Backspace.
    win.canvas._place_text_roi(8, 12)
    assert imp.roi is not None and imp.roi.text == "Enter text..."
    for ch in "OK!":
        win.keyPressEvent(QKeyEvent(QEvent.KeyPress, ord(ch), Qt.NoModifier, ch))
    win.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Backspace, Qt.NoModifier, ""))
    assert imp.roi.text == "OK"

    # 3. Async Measure populates TextWindow's QTableWidget without off-thread Qt warnings.
    window_manager.WindowManager.set_current_image(imp)
    executer.do_command("Measure")
    deadline = time.time() + 3.0
    res_win = None
    while time.time() < deadline:
        app.processEvents()
        res_win = window_manager.WindowManager.get_window("Results")
        if res_win is not None and res_win.table.rowCount() >= 1:
            break
        time.sleep(0.01)
    assert res_win is not None and res_win.table.rowCount() >= 1

    # 4. ROI Manager Show All paints onto canvas and row selection updates imp.roi.
    rm = roi_manager.RoiManager()
    rm.add_roi(roi.Roi(5, 5, 20, 20))
    rm.add_roi(roi.Roi(30, 30, 15, 15))
    rm.item_state_changed("show all", True)
    assert win.canvas.state.show_all_list is not None
    qimg = win.canvas.render_to_image(dpr=1.0)
    assert qimg.width() > 0
    rm.value_changed([1])
    assert imp.roi is not None and imp.roi.bounds_rect() == (30, 30, 15, 15)

    # 5. ChannelsWindow on non-composite image uses IJ.error (not `IJ().error`).
    executer.run("Channels Tool...")
    cw = channels.instance
    assert cw is not None
    cw._choice_selected(channels.MODES.index("Grayscale"))
    cw.close()

    # 6. MainWindow.closeEvent closes owned image windows cleanly.
    mw.closeEvent(QCloseEvent())
    assert len(mw.image_windows) == 0
    assert win.closed is True
