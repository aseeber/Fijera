"""Tests for Brief B34-2: Plot features, Plot.* macros, Histogram, HistogramWindow Copy & Live."""
from __future__ import annotations

import os
import sys
import threading
import time

if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import (
    analyzer,
    clipboard,
    contrast_adjuster,
    histogram,
    histogram_window,
    image_plus,
    macro,
    macro_builtins_fit_plot,
    measurements,
    plot,
    plot_window,
    prefs,
    roi,
)
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _run_macro(script: str, arg: str = "") -> str:
    return Macro_Runner().run_macro(script, arg)


def _get_qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    if not hasattr(app, "image_windows"):
        app.image_windows = []
    return app


@pytest.fixture(autouse=True)
def _reset_b34_state():
    """Reset module statics, listeners, preferences, and clean up Qt widgets around tests."""
    created_windows = []
    created_ui_windows = []
    saved_show = histogram_window.show_listener
    saved_copy = histogram_window.copy_text_listener
    saved_clip = clipboard.system_clipboard
    saved_text_clip = clipboard._text_clipboard
    saved_range16 = prefs.get(prefs.DEFAULT_16BIT_RANGE)
    saved_batch = macro.batch_mode
    saved_precision = analyzer.get_precision()
    saved_measurements = analyzer.get_measurements()

    clipboard.system_clipboard = None
    clipboard._text_clipboard = None
    plot_window.reset()
    histogram.reset()
    macro_builtins_fit_plot.reset_statics()
    WindowManager.set_temp_current_image(None)

    try:
        yield {"windows": created_windows, "ui_windows": created_ui_windows}
    finally:
        for ui_win in created_ui_windows:
            try:
                if getattr(ui_win, "live_button", None) is not None:
                    ui_win.live_button.blockSignals(True)
                ui_win.close()
            except Exception:
                pass
        for win in created_windows:
            try:
                win.close()
            except Exception:
                pass
        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        histogram_window.show_listener = saved_show
        histogram_window.copy_text_listener = saved_copy
        clipboard.system_clipboard = saved_clip
        clipboard._text_clipboard = saved_text_clip
        prefs.set(prefs.DEFAULT_16BIT_RANGE, saved_range16)
        macro.batch_mode = saved_batch
        analyzer.set_precision(saved_precision)
        analyzer.set_measurements(saved_measurements)
        plot_window.reset()
        histogram.reset()
        macro_builtins_fit_plot.reset_statics()
        WindowManager.set_temp_current_image(None)
        WindowManager.reset()


def _make_source_histogram_window(pixels: np.ndarray, title: str = "src"):
    imp = ImagePlus(title, pixels[None, None, None, :, :], GRAY8)
    stats = imp.get_statistics(
        measurements.AREA | measurements.MEAN | measurements.MODE | measurements.MIN_MAX)
    hw = histogram_window.HistogramWindow.of_stats("Histogram of " + title, imp, stats)
    return imp, hw


def test_plot_not_transcribed_keeps_only_smallfont_and_scale():
    assert set(plot.NOT_TRANSCRIBED) == {"smallfont", "scale"}

    p = plot.Plot("t", "x", "y", [0.0, 1.0], [1.0, 2.0])
    p.scale = 1.5
    with pytest.raises(NotTranscribed):
        p.sc_font(p.default_font)


def test_plot_bars_filled_and_error_bars():
    x = [0.0, 1.0, 2.0, 3.0]
    y = [1.0, 4.0, 2.0, 5.0]
    for shape in (plot.BAR, plot.SEPARATED_BAR, plot.FILLED):
        p = plot.Plot(f"shape-{shape}", "x", "y")
        p.set_color((0, 0, 255), (180, 180, 255))
        p.add_points(x, y, [0.5, 0.5, 0.5, 0.5], shape)
        p.add_horizontal_error_bars([0.1, 0.1, 0.1, 0.1])
        ip = p.get_processor()
        assert ip.width > 0 and ip.height > 0
        assert (ip.pixels != 0xFFFFFF).any()


def test_plot_arrows_shapes_redraw_grid_and_custom_symbol():
    p = plot.Plot("shapes", "x", "y")
    p.set_limits(0.0, 10.0, 0.0, 10.0)
    p.set_color((255, 0, 0), (255, 200, 200))
    p.draw_vectors([1.0, 2.0], [1.0, 2.0], [4.0, 5.0], [4.0, 5.0])
    p.draw_shapes("rectangles", [[1.0, 1.0, 3.0, 3.0]])
    p.draw_shapes("boxes width=14", [[6.0, 1.0, 2.0, 3.0, 4.0, 5.0]])
    p.draw_shapes("boxesx width=12", [[7.0, 2.0, 3.0, 4.0, 5.0, 6.0]])
    p.draw_shapes("redraw_grid", [])
    p.add("code: drawOval(x-2*s, y-2*s, 4*s, 4*s);", [2.5, 7.5], [2.5, 7.5])
    ip = p.get_processor()
    assert (ip.pixels != 0xFFFFFF).any()


def test_plot_legend_positions_reordering_and_style():
    p = plot.Plot("legend", "x", "y", [0.0, 1.0, 2.0], [1.0, 2.0, 3.0])
    p.set_label(0, "1__Second")
    p.set_color((255, 0, 0))
    p.add_points([0.0, 1.0, 2.0], [3.0, 2.0, 1.0], None, plot.BAR, "0__First")
    p.add_legend(None, "top-right bottom-to-top transparent")
    assert p.pp.legend is not None
    ip = p.get_processor()
    assert ip.width > 0
    # Verify indexed ordering puts "0__First" ahead of "1__Second"
    indexed = p.get_indexed_plot_objects()
    assert [o.label for o in indexed] == ["0__First", "1__Second"]
    # Also exercise auto legend positioning + opaque mode
    p2 = plot.Plot("legend-auto", "x", "y", [0.0, 1.0, 2.0], [1.0, 2.0, 3.0])
    p2.add_legend("Series A", "auto")
    assert p2.get_processor().width > 0


def test_plot_log_axes_and_integer_font_rule_18():
    # At 12px frame font, exponent smallFont is 9.0 (present in glyph_pixels.txt).
    p = plot.Plot("log-12", "x", "y", [1.0, 10.0, 100.0], [1.0, 100.0, 10000.0])
    p.set_font_size(12)
    p.set_log_scale_x(True)
    p.set_log_scale_y(True)
    ip = p.get_processor()
    assert p.log_x_axis is True and p.log_y_axis is True
    assert (ip.pixels != 255).any()

    # At default 14px, smallFont is 10.5 -> refused honestly under #18 when exponents draw.
    p_14 = plot.Plot("log-14", "x", "y", [1.0, 10.0, 100.0], [1.0, 100.0, 10000.0])
    p_14.set_log_scale_y(True)
    with pytest.raises(NotTranscribed):
        p_14.draw()


def test_plot_categories_superscript_frozen_and_stack():
    # Categories + ^^ / !! super-/subscript markup
    p = plot.Plot("cat", "{A,B,C}", "Y^^2!!_0^^", [0.0, 1.0, 2.0], [2.0, 5.0, 3.0])
    p.add_points([0.0, 1.0, 2.0], [2.0, 5.0, 3.0], None, plot.BAR)
    assert p.labels_in_braces("x") == ["A", "B", "C"]
    ip = p.get_processor()
    assert (ip.pixels != 255).any()

    # Freeze stops updates until unfrozen
    p_f = plot.Plot("frozen", "x", "y", [0.0, 1.0], [1.0, 2.0])
    p_f.draw()
    snap_before = p_f.ip.pixels.copy()
    p_f.set_frozen(True)
    assert p_f.is_frozen() is True
    p_f.set_limits(0.0, 10.0, 0.0, 20.0)
    assert np.array_equal(p_f.ip.pixels, snap_before)
    p_f.set_frozen(False)
    assert p_f.is_frozen() is False
    assert not np.array_equal(p_f.ip.pixels, snap_before)

    # Virtual plot stack
    p_s = plot.Plot("vstack", "x", "y", [0.0, 1.0], [1.0, 2.0])
    p_s.add_to_stack()
    p_s.add("line", [0.0, 1.0], [3.0, 1.0])
    p_s.append_to_stack()
    stack = p_s.get_stack()
    assert isinstance(stack, plot.PlotVirtualStack)
    assert stack.get_size() == 2
    assert stack.get_processor(1).width == stack.get_width()
    assert not np.array_equal(stack.get_pixels(1), stack.get_pixels(2))
    imp_stack = p_s.get_image_plus()
    assert imp_stack.stack_size() == 2


def test_plot_supporting_methods():
    tpl = plot.Plot("tpl", "XT", "YT", [0.0, 1.0, 2.0], [1.0, 3.0, 2.0])
    tpl.set_background_color("yellow")
    tpl.set_options("addhspace=4 addvspace=4 xdecimals=1 ydecimals=1")
    tpl.set_axis_label_font(-1, 14)
    tpl.set_format_flags(plot.X_NUMBERS | plot.Y_NUMBERS)
    assert "Line" in tpl.get_plot_object_style(0)

    p = plot.Plot("target", "x", "y", [0.0, float("nan"), 2.0], [1.0, 2.0, 3.0])
    p.remove_nans()
    assert len(p.get_x_values()) == 2
    p.use_template(tpl, plot.COPY_LABELS | plot.COPY_AXIS_STYLE)
    assert p.get_label("x") == "XT"
    idx = p.add_object_from_plot(tpl, 0)
    assert idx == 1
    p.replace(1, "circle", [0.0, 1.0], [2.0, 4.0])
    assert p.all_plot_objects[1].shape == plot.CIRCLE
    p.add_histogram([1.0, 1.2, 2.1, 2.4, 3.5], 1.0, 0.5)
    assert p.all_plot_objects[-1].shape == plot.BAR


def test_macro_plot_builtins_b34():
    macro.batch_mode = True
    # Create a template plot first and keep its image ID
    src_script = """
    x = newArray(1, 10, 100);
    y = newArray(1, 100, 10000);
    Plot.create("TemplatePlot", "X", "Y", x, y);
    Plot.setBackgroundColor("lightgray");
    Plot.setFontSize(12);
    Plot.setAxisLabelSize(14, "bold");
    Plot.setFormatFlags("1111");
    Plot.setLogScaleX(true);
    Plot.setLogScaleY(true);
    Plot.setOptions("addhspace=2 addvspace=2");
    Plot.show();
    """
    assert _run_macro(src_script, "") is None
    tpl_imp = WindowManager.temp_current_image
    assert tpl_imp is not None

    # Now exercise all newly wired Plot.* macro built-ins
    main_script = """
    x = newArray(0, 1, 2, NaN, 3);
    y = newArray(1, 4, 2, NaN, 5);
    Plot.create("MainPlot", "X", "Y", x, y);
    Plot.removeNaNs();
    Plot.freeze(true);
    Plot.setFontSize(12);
    Plot.setAxisLabelSize(14);
    Plot.setBackgroundColor("white");
    Plot.setFormatFlags("111111");
    Plot.setLogScaleX(false);
    Plot.setLogScaleY(false);
    Plot.setOptions("xinterval=1");
    Plot.add("line", newArray(0, 1, 2, 3), newArray(2, 3, 4, 5), "C2");
    Plot.add("error bars", newArray(0.1, 0.1, 0.1, 0.1));
    Plot.add("xerror bars", newArray(0.05, 0.05, 0.05, 0.05));
    Plot.replace(1, "bar", newArray(0, 1, 2, 3), newArray(1, 2, 3, 2));
    Plot.drawVectors(newArray(0.5), newArray(1.0), newArray(1.5), newArray(2.0));
    Plot.drawShapes("rectangles", 0.2, 0.5, 0.8, 1.5);
    Plot.drawShapes("rectangles", newArray(0.1, 0.3), newArray(0.2, 0.4), newArray(0.5, 0.7), newArray(1.0, 1.2));
    Plot.drawGrid();
    Plot.addHistogram(newArray(0.5, 0.7, 1.2, 2.3), 1.0, 0.5);
    Plot.addLegend("C1\\tC2", "top-left");
    Plot.setLegend("S1\\tS2", "bottom-right transparent");
    Plot.freeze(false);
    Plot.appendToStack();
    Plot.add("line", newArray(0, 1), newArray(5, 1));
    Plot.appendToStack();
    Plot.show();
    """
    assert _run_macro(main_script, "") is None
    stack_imp = WindowManager.temp_current_image
    assert stack_imp is not None
    assert stack_imp.stack_size() == 2

    # useTemplate / addFromPlot via Plot.* macro
    p1 = plot.Plot("SourcePlot", "SX", "SY", [0.0, 1.0], [1.0, 2.0])
    p1_imp = p1.get_image_plus()
    WindowManager.add_image(p1_imp)
    from_script = f"""
    Plot.create("Derived", "x", "y", newArray(0, 1), newArray(2, 3));
    Plot.useTemplate({p1_imp.id});
    Plot.addFromPlot({p1_imp.id}, 0);
    Plot.show();
    """
    assert _run_macro(from_script, "") is None

    # makeHighResolution (W2-1) and enableLive (B36-6) both run cleanly at measured scaled sizes
    # (9*2=18); unmeasured default 14*2=28 remains an honest NotTranscribed refusal.
    assert _run_macro(
        'setBatchMode(true); Plot.create("R","x","y",newArray(0,1,2),newArray(0,1,4)); '
        'Plot.setFontSize(9); Plot.show(); Plot.makeHighResolution("HR", 2.0);',
        "",
    ) is None
    with pytest.raises(NotTranscribed):
        _run_macro('Plot.create("R","x","y",newArray(0,1),newArray(0,1)); Plot.makeHighResolution("HR", 2.0);', "")
    assert _run_macro('Plot.create("R","x","y",newArray(0,1),newArray(0,1)); Plot.enableLive(true);', "") is None


def test_histogram_16bit_range_and_retired_keys():
    assert histogram.NOT_TRANSCRIBED == {}
    assert histogram.default_16bit_range() == 0

    contrast_adjuster.set_16bit_range(3)  # index 3 -> 12-bit range (0..4095)
    assert histogram.default_16bit_range() == 12

    arr16 = np.array([[0, 1000, 4095]], dtype=np.uint16)
    imp16 = ImagePlus("u16", arr16[None, None, None, :, :], GRAY16)
    hw = histogram_window.open_window(
        histogram_window.HistogramWindow.of_bins("H16", imp16, 256, 0.0, float((1 << 12) - 1)),
        imp16,
    ) if False else histogram_window.HistogramWindow.of_bins(
        "H16", imp16, 256, 0.0, float((1 << 12) - 1)
    )
    assert hw.stats.hist_max == float((1 << 12) - 1)


def test_histogram_window_copy_and_live_headless(_reset_b34_state):
    assert histogram_window.NOT_TRANSCRIBED == {}
    assert not hasattr(histogram_window, "_refuse")

    arr = np.arange(16, dtype=np.uint8).reshape(4, 4)
    src_imp, hw = _make_source_histogram_window(arr, "live_src")
    _reset_b34_state["windows"].append(hw)

    # Copy to clipboard seam (headless)
    copied = []
    histogram_window.copy_text_listener = copied.append
    text = hw.action_performed("Copy")
    assert text == hw.last_copied_text
    assert copied == [text]
    lines = text.splitlines()
    assert len(lines) == 256
    assert lines[0] == "0\t1"
    assert lines[15] == "15\t1"
    assert lines[20] == "20\t0"

    # Toggle Live ON -> mutate image + notify -> verify histogram updates
    assert hw.live_mode() is False
    hw.action_performed("Live")
    assert hw.live_mode() is True
    assert hw in image_plus.get_listeners()
    assert hw in roi.get_roi_listeners()

    src_imp.set_processor(None, np.full((4, 4), 42, dtype=np.uint8), GRAY8)
    hw.image_updated(src_imp)
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and int(hw.histogram[42]) != 16:
        time.sleep(0.01)
    assert int(hw.histogram[42]) == 16

    # ROI modification triggers recompute as well
    src_imp.set_processor(None, np.full((4, 4), 99, dtype=np.uint8), GRAY8)
    hw.roi_modified(src_imp, 0)
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and int(hw.histogram[99]) != 16:
        time.sleep(0.01)
    assert int(hw.histogram[99]) == 16

    # Toggle Live OFF
    hw.action_performed("Live")
    assert hw.live_mode() is False
    assert hw not in image_plus.get_listeners()
    assert hw not in roi.get_roi_listeners()

    # Toggle ON again, then close() must stop background thread and clear listeners cleanly
    hw.action_performed("Live")
    assert hw.live_mode() is True
    hw.close()
    assert hw.live_mode() is False
    assert hw._bg_thread is None
    assert hw not in image_plus.get_listeners()
    assert hw not in roi.get_roi_listeners()
    assert not any(t.name == "Live Histogram" and t.is_alive() for t in threading.enumerate())


def test_ui_histogram_window_copy_live_and_cleanup(_reset_b34_state, monkeypatch):
    from pyfiji.ui.histogram_window import HistogramWindow as UiHistogramWindow

    class _FakeClipboard:
        def __init__(self) -> None:
            self._text = ""

        def setText(self, text: str) -> None:
            self._text = text

        def text(self) -> str:
            return self._text

    fake_clip = _FakeClipboard()
    monkeypatch.setattr(QGuiApplication, "clipboard", staticmethod(lambda: fake_clip))

    app = _get_qapp()
    arr = np.full((4, 4), 10, dtype=np.uint8)
    src_imp, ij_hw = _make_source_histogram_window(arr, "ui_live")
    ui_hw = UiHistogramWindow(app, ij_hw)
    _reset_b34_state["ui_windows"].append(ui_hw)

    # Clicking Copy places tab-separated bins onto system clipboard
    ui_hw._pressed("Copy")
    app.processEvents()
    clip_text = QGuiApplication.clipboard().text()
    assert "10\t16\n" in clip_text

    # Clicking Live updates button styling (bold + red) and starts tracking
    ui_hw._pressed("Live")
    app.processEvents()
    assert ij_hw.live_mode() is True
    assert ui_hw.live_button is not None
    assert ui_hw.live_button.font().bold() is True
    assert "red" in ui_hw.live_button.styleSheet()

    # Source update updates live histogram
    src_imp.set_processor(None, np.full((4, 4), 77, dtype=np.uint8), GRAY8)
    ij_hw.image_updated(src_imp)
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and int(ij_hw.histogram[77]) != 16:
        app.processEvents()
        time.sleep(0.01)
    assert int(ij_hw.histogram[77]) == 16

    # Closing UI window cleans up live thread & listeners with zero leaks
    ui_hw.live_button.blockSignals(True)
    ui_hw.close()
    app.processEvents()
    assert ij_hw.live_mode() is False
    assert ij_hw._bg_thread is None
    assert ij_hw not in image_plus.get_listeners()
    assert ij_hw not in roi.get_roi_listeners()
    assert not any(t.name == "Live Histogram" and t.is_alive() for t in threading.enumerate())
