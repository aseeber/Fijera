"""Tests for `String.show`/`String.setFontSize`, `Table.setLocAndSize`/`setLocationAndSize`, `Dialog.addImage`, and backed `setOption` arms."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    editor,
    generic_dialog,
    macro,
    roi_manager,
    text_window,
)
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_array_table import clear_named_tables
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _fixed_measure(text: str, font=None) -> int:
    """Deterministic text-width measurer for `GenericDialog.layout` without Qt."""
    per_char = 6 if (font is not None and font[1] <= 10) else 7
    return len(text) * per_char


def _run_macro(code: str, options: str = "") -> list[str]:
    """Run macro via `Macro_Runner().run_macro` and return new `IJ.logs` lines."""
    start = len(IJ.logs)
    if options:
        macro.set_options(options)
    result = Macro_Runner().run_macro(code, "")
    assert result != "[aborted]", f"macro aborted unexpectedly: {code!r}"
    return list(IJ.logs[start:])


@pytest.fixture(autouse=True)
def _clean_state():
    """Isolate `Macro`, `WindowManager`, tables, listeners, `Analyzer` flags, and `RoiManager`."""
    saved_gd_listener = generic_dialog.show_listener
    saved_gd_measurer = generic_dialog.measurer
    saved_tw_listener = text_window.show_listener
    saved_ed_listener = editor.show_listener
    saved_show_min = analyzer._show_min
    saved_show_angle = analyzer._show_angle

    macro.reset()
    clear_named_tables()
    analyzer.set_results_table(None)
    IJ.set_text_panel(None)
    WindowManager.reset()
    roi_manager.reset_statics()
    yield
    generic_dialog.show_listener = saved_gd_listener
    generic_dialog.measurer = saved_gd_measurer
    text_window.show_listener = saved_tw_listener
    editor.show_listener = saved_ed_listener
    analyzer._show_min = saved_show_min
    analyzer._show_angle = saved_show_angle
    macro.reset()
    clear_named_tables()
    analyzer.set_results_table(None)
    IJ.set_text_panel(None)
    WindowManager.reset()
    roi_manager.reset_statics()


# -- 1. Inventories & remaining absences --------------------------------------------------


def test_inventories_emptied_and_remaining_options_absent():
    assert Functions.STRING_MEMBERS_ABSENT == ()
    assert {"show", "setFontSize"} <= set(Functions.STRING_MEMBERS)

    assert Functions.TABLE_MEMBERS_ABSENT == ()
    assert {"setLocAndSize", "setLocationAndSize"} <= set(Functions.TABLE_MEMBERS)

    assert Functions.DIALOG_MEMBERS_ABSENT == ()
    assert "addImage" in Functions.DIALOG_MEMBERS

    assert Functions.OPTIONS_ABSENT == (
        "disablepopupmenu",
        "openusingplugins",
        "queuemacros",
        "savebatchoutput",
        "monospaced",
    )
    assert "show all" not in Functions.OPTIONS_ABSENT
    assert "show" not in Functions.OPTIONS_ABSENT
    assert "supportmacroundo" not in Functions.OPTIONS_ABSENT
    assert "mousewheel" not in Functions.OPTIONS_ABSENT
    assert "setijmenubar" not in Functions.OPTIONS_ABSENT

    imp = ImagePlus("opt.tif", np.zeros((8, 8), dtype=np.uint8), GRAY8)
    WindowManager.set_current_image(imp)
    for opt in Functions.OPTIONS_ABSENT:
        with pytest.raises(NotTranscribed, match="thirty-six arms"):
            Interpreter().run_with_argument(f'setOption("{opt}", true);', None)

    for bad_macro in (
        "String.noSuch();",
        "Table.noSuch();",
        'Dialog.create("d"); Dialog.noSuch();',
    ):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(bad_macro, None)
        assert "Unrecognized" in caught.value.message


# -- 2. String.show & String.setFontSize --------------------------------------------------


def test_string_show_creates_and_updates_editor_windows(app):
    from pyfiji.ui.editor import Editor

    opened: list[Editor] = []

    def _ed_listener(rows=24, columns=80, font_size=0, options=editor.MENU_BAR):
        ed = Editor(rows, columns, font_size, options)
        opened.append(ed)
        return ed

    editor.show_listener = _ed_listener
    try:
        # 1-arg String.show(text) opens "Untitled" at 350x300.
        _run_macro('String.show("first text");')
        assert len(opened) == 1
        ed1 = opened[0]
        assert ed1.get_title() == "Untitled"
        assert ed1.get_text() == "first text"
        assert (ed1.width(), ed1.height()) == (350, 300)

        # 2-arg String.show(title, text) opens named Editor window.
        _run_macro('String.show("Notes", "line 1\\nline 2");')
        assert len(opened) == 2
        ed2 = opened[1]
        assert ed2.get_title() == "Notes"
        assert ed2.get_text() == "line 1\nline 2"

        # Repeating String.show("Notes", ...) updates the existing Editor in place.
        _run_macro('String.show("Notes", "replaced content");')
        assert len(opened) == 2
        assert ed2.get_text() == "replaced content"

        # "Test Action Tool" in Untitled triggers MacroInstaller refusal.
        with pytest.raises(NotTranscribed, match="MacroInstaller\\.installSingleTool"):
            Interpreter().run_with_argument('String.show("Test Action Tool - xyz");', None)
    finally:
        for ed in opened:
            ed.close()


def test_string_show_without_listener_raises_runtime_error():
    editor.show_listener = None
    with pytest.raises(RuntimeError, match="editor\\.show_listener is unset"):
        Interpreter().run_with_argument('String.show("hello");', None)


def test_string_set_font_size_requires_image_and_drives_draw_string():
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("String.setFontSize(18);", None)
    assert "There are no images open" in caught.value.message

    # Compare pixel ink between small and large String.setFontSize calls (atlas sizes 9 and 18).
    imp_small = ImagePlus("small.tif", np.zeros((64, 128), dtype=np.uint8), GRAY8)
    WindowManager.set_current_image(imp_small)
    _run_macro('setColor(255); String.setFontSize(9); drawString("H", 10, 40);')
    ink_small = int((imp_small.plane() > 0).sum())

    imp_large = ImagePlus("large.tif", np.zeros((64, 128), dtype=np.uint8), GRAY8)
    WindowManager.set_current_image(imp_large)
    _run_macro(
        'setColor(255); setFont("SansSerif", 12, "bold"); '
        'String.setFontSize(18); drawString("H", 10, 48);'
    )
    ink_large = int((imp_large.plane() > 0).sum())

    assert ink_small > 0
    assert ink_large > ink_small

    # Direct Functions verification: preserves family and style.
    interp = Interpreter()
    interp.run_with_argument(
        'setFont("SansSerif", 12, "bold"); String.setFontSize(22);', None
    )
    assert interp.func.font == ("SansSerif", 1, 22)


# -- 3. Table.setLocAndSize & Table.setLocationAndSize ------------------------------------


def test_table_set_loc_and_size_on_text_window_and_nan_preservation(app):
    from pyfiji.ui.text_window import TextWindow

    built: list[TextWindow] = []

    def _tw_listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = _tw_listener
    try:
        # 5-arg form on named table + NaN partial updates.
        _run_macro(
            'Table.create("GeomTbl");'
            'Table.set("A", 0, 1);'
            'Table.update("GeomTbl");'
            'Table.setLocationAndSize(40, 50, 320, 240, "GeomTbl");'
        )
        win = WindowManager.get_frame("GeomTbl")
        assert win is not None
        assert (win.x(), win.y(), win.width(), win.height()) == (40, 50, 320, 240)

        # NaN preserves x/y while changing size via setLocAndSize alias.
        _run_macro('Table.setLocAndSize(NaN, NaN, 410, 290, "GeomTbl");')
        assert (win.x(), win.y(), win.width(), win.height()) == (40, 50, 410, 290)

        # NaN preserves size while changing location.
        _run_macro('Table.setLocationAndSize(75, 85, NaN, NaN, "GeomTbl");')
        assert (win.x(), win.y(), win.width(), win.height()) == (75, 85, 410, 290)

        # 4-arg form targets the current/Results table.
        _run_macro(
            'Table.create("Results");'
            'Table.set("B", 0, 2);'
            'Table.update("Results");'
            'Table.setLocationAndSize(15, 25, 300, 200);'
        )
        res_win = WindowManager.get_frame("Results")
        assert res_win is not None
        assert (res_win.x(), res_win.y(), res_win.width(), res_win.height()) == (15, 25, 300, 200)
    finally:
        for w in built:
            w.close()


def test_table_set_loc_and_size_headless_no_frame_is_noop():
    text_window.show_listener = None
    _run_macro(
        'Table.create("HeadlessTbl");'
        'Table.set("X", 0, 9);'
        'Table.setLocationAndSize(10, 20, 200, 150, "HeadlessTbl");'
        'Table.setLocAndSize(10, 20, 200, 150);'
    )


# -- 4. Dialog.addImage & GenericDialog.add_image -----------------------------------------


def test_generic_dialog_add_image_and_macro_dialog_add_image(tmp_path):
    # Direct unit test: None is ignored; ImagePlus is recorded and laid out cleanly.
    gd = generic_dialog.GenericDialog("Preview", measure=_fixed_measure)
    assert gd.add_image(None) is None
    assert gd.cells == []
    assert gd.image_panels == []

    imp = ImagePlus("panel.tif", np.zeros((24, 48), dtype=np.uint8), GRAY8)
    cell = gd.add_image(imp)
    assert cell is not None
    assert cell.kind == "ImagePanel"
    assert cell.text == "panel.tif"
    assert cell.preferred_size(_fixed_measure) == (48, 24)
    assert gd.image_panels == [cell]
    assert gd.cells == [cell]
    gd.add_string_field("Caption:", "sample text", 12)
    gd.layout()

    # Save a real TIFF file so IJ.open_image loads it in a macro.
    tif_path = tmp_path / "sample_img.tif"
    FileSaver(imp).save_as_tiff(str(tif_path))

    seen: list[generic_dialog.GenericDialog] = []
    generic_dialog.measurer = lambda: _fixed_measure
    generic_dialog.show_listener = lambda d: seen.append(d)

    tif_macro_path = str(tif_path).replace("\\", "/")
    _run_macro(
        'Dialog.create("With Image");'
        f'Dialog.addImage("{tif_macro_path}");'
        'Dialog.addString("Note", "ok");'
        'Dialog.show();',
        options="note=done",
    )

    # Error when no Dialog.create() precedes Dialog.addImage().
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(f'Dialog.addImage("{tif_macro_path}");', None)
    assert "No dialog created with Dialog.create()" in caught.value.message

    # Verify via Interpreter that gd.image_panels recorded the opened image.
    interp = Interpreter()
    macro.set_options("note=ok")
    interp.run_with_argument(
        'Dialog.create("With Image");'
        f'Dialog.addImage("{tif_macro_path}");'
        'Dialog.addString("Note", "x");'
        'Dialog.show();',
        None,
    )
    assert len(interp.func.gd.image_panels) == 1
    assert interp.func.gd.image_panels[0].text == "sample_img.tif"
    assert interp.func.gd.image_panels[0].preferred_size(_fixed_measure) == (48, 24)


# -- 5. Backed setOption("show all") & setOption("show...") -------------------------------


def test_set_option_show_all_and_analyzer_show_options():
    # Without a RoiManager instance, setOption("show all", ...) is a safe no-op.
    _run_macro('setOption("show all", true); setOption("show all", false);')

    # With an active image and RoiManager holding an ROI, toggles show_all_state.
    imp = ImagePlus("rm.tif", np.zeros((32, 32), dtype=np.uint8), GRAY8)
    WindowManager.set_current_image(imp)
    rm = roi_manager.get_roi_manager()
    rm.add_roi(Roi(2, 2, 10, 10))
    assert rm.show_all_state is False

    _run_macro('setOption("show all", true);')
    assert rm.show_all_state is True

    _run_macro('setOption("show all", false);')
    assert rm.show_all_state is False

    # "show min" and "show angle" route to analyzer.set_option (below "showrowindexes" and "show all").
    analyzer._show_min = True
    analyzer._show_angle = True
    _run_macro('setOption("show min", false); setOption("show angle", false);')
    assert analyzer._show_min is False
    assert analyzer._show_angle is False

    _run_macro('setOption("show min", true); setOption("show angle", true);')
    assert analyzer._show_min is True
    assert analyzer._show_angle is True

    # Prefix ordering: "showrowindexes" still hits ResultsTable.show_row_indexes rather than Analyzer.
    _run_macro('setOption("showRowIndexes", true);')
    assert analyzer.get_results_table().base_row_number == 0

    # Boolean check still rejects non-booleans.
    with pytest.raises(MacroError):
        Interpreter().run_with_argument('setOption("show min", 2);', None)
