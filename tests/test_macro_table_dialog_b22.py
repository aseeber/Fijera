"""Tests for Batch 22 (`B22-4`) `Table.*` selection/histogram list, `Dialog.createNonBlocking`, and backed `setOption` arms."""
from __future__ import annotations

import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    fits_reader,
    generic_dialog,
    histogram_plot,
    histogram_window,
    image_converter,
    macro,
    prefs,
    text_roi,
    text_window,
    wand,
)
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_array_table import clear_named_tables
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.non_blocking_generic_dialog import NonBlockingGenericDialog
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _fixed_measure(text: str, font=None) -> int:
    """Deterministic text-width measurer for `GenericDialog.layout` without Qt."""
    per_char = 6 if (font is not None and font[1] <= 10) else 7
    return len(text) * per_char


def _run_macro(code: str, options: str = "") -> list[str]:
    """Run macro end-to-end via `Macro_Runner().run_macro` and return new `IJ.logs` lines."""
    start = len(IJ.logs)
    if options:
        macro.set_options(options)
    result = Macro_Runner().run_macro(code, "")
    assert result != "[aborted]", f"macro aborted unexpectedly: {code!r}"
    return list(IJ.logs[start:])


def _run_macro_last(code: str, options: str = "") -> str:
    logs = _run_macro(code, options=options)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


@pytest.fixture(autouse=True)
def _clean_b22_state():
    """Isolate `Macro`, `WindowManager`, tables, dialog/window listeners, and backed option globals."""
    saved_gd_listener = generic_dialog.show_listener
    saved_gd_measurer = generic_dialog.measurer
    saved_tw_listener = text_window.show_listener
    saved_hw_listener = histogram_window.show_listener
    saved_cal_conv = prefs.get(prefs.CALIBRATE_CONVERSIONS)
    saved_do_scaling = image_converter.get_do_scaling()
    saved_options = prefs.get(prefs.OPTIONS)
    saved_auto_contrast = prefs.get(prefs.AUTO_CONTRAST)
    saved_open_gray = prefs.get(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB)
    saved_all_points = wand.all_points()
    saved_antialiased = text_roi.is_antialiased()
    saved_flip_fits = fits_reader.FITS_Reader.flip_images

    macro.reset()
    clear_named_tables()
    analyzer.set_results_table(None)
    IJ.set_text_panel(None)
    WindowManager.reset()
    yield
    generic_dialog.show_listener = saved_gd_listener
    generic_dialog.measurer = saved_gd_measurer
    text_window.show_listener = saved_tw_listener
    histogram_window.show_listener = saved_hw_listener
    prefs.set(prefs.CALIBRATE_CONVERSIONS, saved_cal_conv)
    image_converter.set_do_scaling(saved_do_scaling)
    prefs.set(prefs.OPTIONS, saved_options)
    prefs.set(prefs.AUTO_CONTRAST, saved_auto_contrast)
    prefs.set(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB, saved_open_gray)
    wand.set_all_points(saved_all_points)
    text_roi.set_antialiased_text(saved_antialiased)
    fits_reader.FITS_Reader.set_flip_images(saved_flip_fits)
    macro.reset()
    clear_named_tables()
    analyzer.set_results_table(None)
    IJ.set_text_panel(None)
    WindowManager.reset()


# -- 1. Inventories & remaining absences --------------------------------------------------


def test_b22_inventories_and_remaining_absences():
    # Batch 23 (`B23-2`): `Table.setLocAndSize`, `Table.setLocationAndSize`, `Dialog.addImage`,
    # and `setOption("show all"/"show")` landed, emptying `TABLE_MEMBERS_ABSENT` and
    # `DIALOG_MEMBERS_ABSENT` and reducing `OPTIONS_ABSENT` from 10 to 8.
    # Batch 30 (`B30-3`): wired `setOption("SupportMacroUndo"/"MouseWheel"/"SetIJMenuBar")`,
    # reducing `OPTIONS_ABSENT` from 8 to 5.
    assert Functions.TABLE_MEMBERS_ABSENT == ()
    assert Functions.TABLE_PREFIXES_ABSENT == ()
    assert {
        "getSelectionStart", "getSelectionEnd", "setSelection",
        "showHistogramTable", "list", "setLocAndSize", "setLocationAndSize",
    } <= set(Functions.TABLE_MEMBERS)
    assert not (set(Functions.TABLE_MEMBERS) & set(Functions.TABLE_MEMBERS_ABSENT))

    assert Functions.DIALOG_MEMBERS_ABSENT == ()
    assert {"createNonBlocking", "addImage"} <= set(Functions.DIALOG_MEMBERS)
    assert not (set(Functions.DIALOG_MEMBERS) & set(Functions.DIALOG_MEMBERS_ABSENT))

    # Batch 35 (`B35-3`): wired remaining `OPTIONS_ABSENT` arms, emptying `OPTIONS_ABSENT`.
    assert Functions.OPTIONS_ABSENT == ()
    for newly_built in (
        "wand", "points", "jfilechooser", "auto", "antialiasedtext",
        "flipfitsimages", "opengrayscale", "calibrate", "show all", "show",
        "supportmacroundo", "mousewheel", "setijmenubar", "savebatchoutput",
        "disablepopupmenu", "openusingplugins", "queuemacros", "monospaced",
    ):
        assert newly_built not in Functions.OPTIONS_ABSENT

    Interpreter().run_with_argument('setOption("disablePopupMenu", true);', None)


# -- 2. Table.getSelectionStart / Table.getSelectionEnd / Table.setSelection --------------


def test_table_selection_headless_named_and_results_tables():
    out = _run_macro_last(
        'Table.create("Sel");'
        'Table.set("X", 0, 10);'
        'Table.set("X", 1, 20);'
        'Table.set("X", 2, 30);'
        's0 = Table.getSelectionStart("Sel");'
        'e0 = Table.getSelectionEnd("Sel");'
        'Table.setSelection(1, 2, "Sel");'
        's1 = Table.getSelectionStart("Sel");'
        'e1 = Table.getSelectionEnd("Sel");'
        'Table.setSelection(9, 1, "Sel");'
        's2 = Table.getSelectionStart("Sel");'
        'e2 = Table.getSelectionEnd("Sel");'
        'Table.setSelection(-1, -1, "Sel");'
        's3 = Table.getSelectionStart("Sel");'
        'e3 = Table.getSelectionEnd("Sel");'
        'print("" + s0 + "," + e0 + "|" + s1 + "," + e1 + "|" + s2 + "," + e2 + "|" + s3 + "," + e3);'
    )
    assert out == "-1,-1|1,2|2,2|-1,-1"

    # Default current / Results table without title argument (both with and without parens).
    out_res = _run_macro_last(
        'Table.create("Results");'
        'Table.set("A", 0, 1); Table.set("A", 1, 2);'
        'Table.setSelection(0, 1);'
        'print("" + Table.getSelectionStart + "," + Table.getSelectionStart()'
        '+ "," + Table.getSelectionEnd + "," + Table.getSelectionEnd());'
    )
    assert out_res == "0,0,1,1"


def test_table_selection_with_text_window_and_error_guards(app):
    from pyfiji.ui.text_window import TextWindow

    built: list[TextWindow] = []

    def _tw_listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = _tw_listener
    try:
        out = _run_macro_last(
            'Table.create("WinTbl");'
            'Table.set("V", 0, 100);'
            'Table.set("V", 1, 200);'
            'Table.set("V", 2, 300);'
            'Table.update("WinTbl");'
            'Table.setSelection(0, 1, "WinTbl");'
            's1 = Table.getSelectionStart("WinTbl");'
            'e1 = Table.getSelectionEnd("WinTbl");'
            'Table.setSelection(-1, -1, "WinTbl");'
            's2 = Table.getSelectionStart("WinTbl");'
            'e2 = Table.getSelectionEnd("WinTbl");'
            'print("" + s1 + "," + e1 + "|" + s2 + "," + e2);'
        )
        assert out == "0,1|-1,-1"
    finally:
        for w in built:
            w.close()

    # Unknown table errors on all three; unshown Results returns -1 on start and errors on end/set.
    for bad_stmt in (
        'Table.setSelection(0, 1, "Missing");',
        'x = Table.getSelectionStart("Missing");',
        'x = Table.getSelectionEnd("Missing");',
    ):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(bad_stmt, None)
        assert caught.value.message == '"Missing" table not found'

    assert _run_macro_last('print(Table.getSelectionStart());') == "-1"
    for bad_res in ('x = Table.getSelectionEnd();', 'Table.setSelection(0, 0);'):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(bad_res, None)
        assert caught.value.message == '"Results" table not found'


# -- 3. Table.showHistogramTable / Table.list ---------------------------------------------


def test_table_show_histogram_table_and_list(app):
    from pyfiji.ui.text_window import TextWindow

    built_tw: list[TextWindow] = []

    def _tw_listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built_tw.append(win)
        return win

    def _hw_listener(hw):
        hw.imp.win = hw
        WindowManager.set_current_image(hw.imp)
        return hw

    text_window.show_listener = _tw_listener
    histogram_window.show_listener = _hw_listener

    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    imp = ImagePlus("ramp.tif", arr, GRAY8)
    plot = histogram_plot.HistogramPlot()
    plot.draw(imp, 256, 0.0, 0.0, 0)
    histogram_window.open_window(plot, imp)

    try:
        # Both aliases (`showHistogramTable` and `list`, with or without parens) work.
        _run_macro('Table.showHistogramTable;')
        assert len(built_tw) == 1
        assert built_tw[0].get_title() == "Histogram of ramp"
        tp0 = built_tw[0].get_text_panel()
        assert tp0.get_line_count() == 256
        assert tp0.get_results_table().get_column_headings() == "value\tcount"

        _run_macro('Table.list();')
        assert len(built_tw) == 1  # reuses existing TextWindow for the same title
    finally:
        for w in built_tw:
            w.close()

    # Without a HistogramWindow on the current image, both raise "No histogram window".
    WindowManager.set_current_image(imp)
    for stmt in ("Table.showHistogramTable;", "Table.list();"):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(stmt, None)
        assert caught.value.message == "No histogram window"


# -- 4. Dialog.createNonBlocking ----------------------------------------------------------


def test_dialog_create_non_blocking_macro_options_and_stub_listener():
    seen: list[generic_dialog.GenericDialog] = []
    generic_dialog.measurer = lambda: _fixed_measure

    def _nb_stub(gd):
        seen.append(gd)
        gd.was_oked = True
        gd.was_canceled = False
        if hasattr(gd, "dismissed"):
            gd.dismissed()

    # Macro options path skips show_listener cleanly.
    generic_dialog.show_listener = _nb_stub
    logs_opts = _run_macro(
        'Dialog.createNonBlocking("Params");'
        'Dialog.addString("Name", "default");'
        'Dialog.addNumber("Sigma", 1.0);'
        'Dialog.addCheckbox("Smooth", false);'
        'Dialog.show();'
        'print(Dialog.getString() + "|" + Dialog.getNumber() + "|" + Dialog.getCheckbox());',
        options="name=alpha sigma=2.5 smooth",
    )
    assert seen == []
    assert logs_opts == ["alpha|2.5|1"]

    # Interactive stub path constructs NonBlockingGenericDialog (modal == False).
    macro.set_options(None)
    logs_stub = _run_macro(
        'Dialog.createNonBlocking("Modeless");'
        'Dialog.addString("Mode:", "fast", 20);'
        'Dialog.addNumber("Iter:", 5);'
        'Dialog.enableYesNoCancel("Run", "Skip");'
        'Dialog.show();'
        'print(Dialog.getYesNoCancel() + "|" + Dialog.getString() + "|" + Dialog.getNumber());'
    )
    assert len(seen) == 1
    assert isinstance(seen[0], NonBlockingGenericDialog)
    assert seen[0].modal is False
    assert logs_stub == ["yes|fast|5.0"]

    # Cancel aborts macro.
    def _cancel_stub(gd):
        gd.was_oked = False
        gd.was_canceled = True
        if hasattr(gd, "dismissed"):
            gd.dismissed()

    generic_dialog.show_listener = _cancel_stub
    res_cancel = Macro_Runner().run_macro(
        'Dialog.createNonBlocking("Cancelable");'
        'Dialog.addString("Cancelable Label:", "default", 20);'
        'Dialog.show();',
        "",
    )
    assert res_cancel == "[aborted]"


# -- 5. Backed setOption(...) arms --------------------------------------------------------


def test_backed_set_option_arms_and_boolean_validation():
    image_converter.set_do_scaling(False)
    _run_macro(
        'setOption("Calibrate", true);'
        'setOption("OpenGrayscale", true);'
        'setOption("AutoContrast", true);'
        'setOption("FlipFITSImages", false);'
        'setOption("AntialiasedText", false);'
        'setOption("WandAllPoints", true);'
        'setOption("JFileChooser", true);'
    )
    assert prefs.get(prefs.CALIBRATE_CONVERSIONS) is True
    assert image_converter.get_do_scaling() is True
    assert prefs.get(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB) is True
    assert prefs.get(prefs.AUTO_CONTRAST) is True
    assert fits_reader.FITS_Reader.flip_images is False
    assert text_roi.is_antialiased() is False
    assert wand.all_points() is True
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True

    # Toggle back via false and test `"points"` alias + 1-arg default-true form.
    _run_macro(
        'setOption("Calibrate", false);'
        'setOption("OpenGrayscale", false);'
        'setOption("AutoContrast", false);'
        'setOption("FlipFITSImages");'
        'setOption("AntialiasedText");'
        'setOption("all points", false);'
        'setOption("JFileChooser", false);'
    )
    assert prefs.get(prefs.CALIBRATE_CONVERSIONS) is False
    assert image_converter.get_do_scaling() is True
    assert prefs.get(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB) is False
    assert prefs.get(prefs.AUTO_CONTRAST) is False
    assert fits_reader.FITS_Reader.flip_images is True
    assert text_roi.is_antialiased() is True
    assert wand.all_points() is False
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is False

    # `"points"` alone sets wand.all_points True via 1-arg default.
    _run_macro('setOption("select points");')
    assert wand.all_points() is True

    with pytest.raises(MacroError):
        Interpreter().run_with_argument('setOption("Calibrate", 2);', None)
