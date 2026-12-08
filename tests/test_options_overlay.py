"""Tests for B6-7: OverlayCommands.options, full Colors, and Options core arms."""
from __future__ import annotations

import math
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs  # noqa: E402
import image_census as ic  # noqa: E402
from pyfiji.ij1 import (  # noqa: E402
    analyzer,
    blitter,
    colors,
    executer,
    file_saver,
    generic_dialog,
    ij as ij_module,
    line as line_module,
    macro,
    options,
    overlay_commands,
    prefs,
    roi as roi_module,
    roi_manager,
    toolbar,
    undo,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus  # noqa: E402
from pyfiji.ij1.overlay import Overlay  # noqa: E402
from pyfiji.ij1.roi import Roi  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_state():
    saved_default_roi = overlay_commands.default_roi.clone()
    saved_draw_labels = analyzer._draw_labels  # noqa: SLF001
    saved_line_width = line_module.get_width()
    saved_line_changed = line_module.width_changed
    saved_fg = toolbar.get_foreground_color()
    saved_bg = toolbar.get_background_color()
    saved_roi_color = roi_module.get_color()
    saved_dbz = prefs.get(prefs.DIV_BY_ZERO_VALUE)
    saved_opts = prefs.get(prefs.OPTIONS)
    saved_opts2 = prefs.get(prefs.OPTIONS2)
    saved_hide_stack = ij_module.hide_process_stack_dialog
    saved_jpeg = file_saver.get_jpeg_quality()
    saved_trans = prefs.get_transparent_index()
    saved_ext = prefs.file_value(".options.ext")
    saved_bb = prefs.black_background()
    saved_rt_headers = analyzer.get_results_table().save_column_headers
    saved_flags = (
        options.dont_save_headers,
        options.dont_save_row_numbers,
        options.jfile_chooser_setting_changed,
        options.set_ij_menu_bar,
        options.open_dicoms_as_float,
        options.debug_mode,
        options.reset_preferences,
    )
    yield
    overlay_commands.default_roi = saved_default_roi
    analyzer.draw_labels(saved_draw_labels)
    line_module.set_width(saved_line_width)
    line_module.width_changed = saved_line_changed
    toolbar.set_foreground_color(saved_fg)
    toolbar.set_background_color(saved_bg)
    roi_module.set_color(saved_roi_color)
    prefs.set(prefs.DIV_BY_ZERO_VALUE, saved_dbz)
    prefs.set(prefs.OPTIONS, saved_opts)
    prefs.set(prefs.OPTIONS2, saved_opts2)
    ij_module.hide_process_stack_dialog = saved_hide_stack
    file_saver.set_jpeg_quality(saved_jpeg)
    prefs.set_transparent_index(saved_trans)
    prefs.set_string("options.ext", saved_ext)
    prefs.set_black_background(saved_bb)
    analyzer.get_results_table().save_column_headings(saved_rt_headers)
    (
        options.dont_save_headers,
        options.dont_save_row_numbers,
        options.jfile_chooser_setting_changed,
        options.set_ij_menu_bar,
        options.open_dicoms_as_float,
        options.debug_mode,
        options.reset_preferences,
    ) = saved_flags
    undo.Undo.setup(undo.NOTHING, None)
    macro.set_options(None)
    macro.reset_abort()
    WindowManager.reset()


def _shown_image(w=32, h=32, slices=1):
    WindowManager.reset()
    arr = np.zeros((slices, h, w), dtype=np.uint8) if slices > 1 else np.zeros((h, w), dtype=np.uint8)
    imp = ImagePlus.from_array("test.tif", arr)
    WindowManager.set_temp_current_image(imp)
    return imp


# ---------------------------------------------------------------------------
# 1. OverlayCommands.options (`Image > Overlay > Overlay Options...`)
# ---------------------------------------------------------------------------

def test_overlay_options_registered_and_updates_default_roi_without_overlay():
    factory, arg = executer.COMMANDS["Overlay Options..."]
    assert factory is overlay_commands.OverlayCommands
    assert arg == "options"
    assert executer.is_built(factory, "Overlay Options...")
    assert overlay_commands.MENU_GAPS == {}

    imp = _shown_image()
    imp.set_roi(Roi(2, 3, 10, 10))
    executer.run_with_options("Overlay Options...", "stroke=red width=2 fill=blue")

    assert overlay_commands.default_roi.stroke_color == (255, 0, 0)
    assert overlay_commands.default_roi.stroke_width == 2.0
    assert overlay_commands.default_roi.fill_color == (0, 0, 255)
    assert overlay_commands.default_roi.position == 0
    # Selection on image was cloned before editing, not mutated in place.
    assert imp.roi.stroke_color is None


def test_overlay_options_with_no_overlay_toggles_set_stack_positions():
    imp = _shown_image()
    assert imp.overlay is None

    executer.run_with_options("Overlay Options...", "stroke=green set ")
    assert overlay_commands.default_roi.stroke_color == (0, 255, 0)
    assert overlay_commands.default_roi.position == 1

    executer.run_with_options("Overlay Options...", "stroke=cyan ")
    assert overlay_commands.default_roi.stroke_color == (0, 255, 255)
    assert overlay_commands.default_roi.position == 0


def test_overlay_options_cancel_preserves_default_roi_and_line_width_interaction():
    saved_listener = generic_dialog.show_listener
    saved_measurer = generic_dialog.measurer
    try:
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)

        def _cancel(gd):
            gd.was_canceled = True

        generic_dialog.show_listener = _cancel
        executer.Executer("Overlay Options...").run()
    finally:
        generic_dialog.show_listener = saved_listener
        generic_dialog.measurer = saved_measurer

    assert overlay_commands.default_roi.stroke_color is None
    assert overlay_commands.default_roi.position == 1

    # Line.setWidth > 1 causes _apply_default_stroke to override an existing stroke_color
    # when default_roi has a stroke_color (OverlayCommands.java:405).
    overlay_commands.default_roi.stroke_color = (0, 255, 0)
    executer.run_with_options("Line Width...", "line=4")
    assert line_module.get_width() == 4

    r = Roi(1, 1, 5, 5)
    r.stroke_color = (255, 0, 0)
    overlay_commands._apply_default_stroke(r)
    assert r.stroke_color == (0, 255, 0)


def test_overlay_options_marks_multipoint_roi_red_before_dialog():
    imp = _shown_image()
    imp.set_roi(Roi(2, 2, 4, 4, type=roi_module.POINT, xs=(2, 5), ys=(2, 5)))
    seen = []
    real_rp = overlay_commands.RoiProperties

    def _capture_rp(title, imp_arg, roi_arg):
        seen.append((title, roi_arg.stroke_color))
        return real_rp(title, imp_arg, roi_arg)

    from pyfiji.ij1 import generic_dialog

    saved_measurer = generic_dialog.measurer
    saved_listener = generic_dialog.show_listener
    overlay_commands.RoiProperties = _capture_rp
    try:
        generic_dialog.measurer = lambda: (lambda text: len(text) * 7)
        generic_dialog.show_listener = lambda gd: setattr(gd, "was_canceled", True)
        overlay_commands.options()
    finally:
        overlay_commands.RoiProperties = real_rp
        generic_dialog.measurer = saved_measurer
        generic_dialog.show_listener = saved_listener

    assert seen == [("Overlay Options", (255, 0, 0))]


def _ovllab(ovl: Overlay) -> str:
    flags = (
        ("L" if ovl.get_draw_labels() else "l")
        + ("N" if ovl.get_draw_names() else "n")
        + ("B" if ovl.get_draw_backgrounds() else "b")
    )
    color = colors.color_to_string(ovl.get_label_color()) if ovl.get_label_color() is not None else "null"
    font = ovl.get_label_font()
    font_str = "null" if font is None else f"{font[0]}-{font[1]}-{font[2]}"
    return f"{flags}/{color}/{font_str}"


@pytest.mark.parametrize("spec", ["a", "b"])
def test_overlay_options_with_overlay_reproduces_census_cell_654(tmp_path, spec):
    """GitHub #654: `Overlay Options...` on an overlay moves `drawlabels 1>0` & `ovllab lnb/null/null>lnB/null/null`."""
    tables = ic.tables()
    pristine = next(r for r in tables[f"pristine.{spec}"] if r["label"] == "Overlay Options...")
    armed = next(r for r in tables[f"armed.{spec}"] if r["label"] == "Overlay Options...")
    assert pristine["drawlabels"] == "1>0"
    assert pristine["ovllab"] == "lnb/null/null>lnB/null/null"
    assert armed["drawlabels"] == "0>0"
    assert armed["ovllab"] == "lnB/null/null>lnB/null/null"

    cs.precondition(spec, tmp_path)
    imp = WindowManager.current_image
    assert isinstance(imp.overlay, Overlay)
    analyzer.draw_labels(True)
    draws = []
    imp.repaint_listener = draws.append

    before_draw = "1" if analyzer._draw_labels else "0"  # noqa: SLF001
    before_ovllab = _ovllab(imp.overlay)
    executer.run_with_options("Overlay Options...", "stroke=none width=0 fill=none")
    after_draw = "1" if analyzer._draw_labels else "0"  # noqa: SLF001
    after_ovllab = _ovllab(imp.overlay)

    assert f"{before_draw}>{after_draw}" == pristine["drawlabels"]
    assert f"{before_ovllab}>{after_ovllab}" == pristine["ovllab"]
    assert imp.get_hide_overlay() is False
    assert draws == [imp]

    # Armed arm: both writes already applied -> nothing moves.
    draws.clear()
    before_draw = "1" if analyzer._draw_labels else "0"  # noqa: SLF001
    before_ovllab = _ovllab(imp.overlay)
    executer.run_with_options("Overlay Options...", "stroke=none width=0 fill=none")
    after_draw = "1" if analyzer._draw_labels else "0"  # noqa: SLF001
    after_ovllab = _ovllab(imp.overlay)
    assert f"{before_draw}>{after_draw}" == armed["drawlabels"]
    assert f"{before_ovllab}>{after_ovllab}" == armed["ovllab"]


def test_overlay_options_click_path_checkbox_defaults_labels_and_unhide():
    """Interactive `Executer("Overlay Options...")`: no-overlay click layout, layout guard, and widget state."""
    # With no overlay, the dialog lays out and runs cleanly via Executer click path.
    imp_no_ovl = _shown_image()
    saved_listener = generic_dialog.show_listener
    saved_measurer = generic_dialog.measurer
    try:
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)

        def _set_stroke_no_ovl(gd):
            gd.string_field[0].text = "cyan"

        generic_dialog.show_listener = _set_stroke_no_ovl
        executer.Executer("Overlay Options...").run()
    finally:
        generic_dialog.show_listener = saved_listener
        generic_dialog.measurer = saved_measurer
    assert imp_no_ovl.overlay is None
    assert overlay_commands.default_roi.stroke_color == (0, 255, 255)

    # With an overlay, "Current overlay has 1 element" / indented checkboxes exceed the
    # 2-column width, so arrange_grid refuses on GridBagLayout's column-growth pass.
    imp = _shown_image()
    ovl = Overlay([Roi(4, 4, 8, 8)])
    imp.set_overlay(ovl)
    analyzer.draw_labels(False)
    draws = []
    imp.repaint_listener = draws.append

    try:
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)
        generic_dialog.show_listener = lambda gd: None
        with pytest.raises(NotTranscribed, match="column-growth pass"):
            executer.Executer("Overlay Options...").run()
    finally:
        generic_dialog.show_listener = saved_listener
        generic_dialog.measurer = saved_measurer

    # Bypassing arrange_grid() exercises the live widget defaults and Show labels / Hide wiring.
    seen = []
    saved_arrange = generic_dialog.arrange_grid
    try:
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)
        generic_dialog.arrange_grid = lambda cells, measure: (260, 240)

        def _tick_show_labels(gd):
            cbs = {cb.text: cb for cb in gd.checkbox}
            seen.append((
                gd.title,
                cbs["Set stack positions"].state,
                cbs["Apply"].state,
                cbs["Show labels"].state,
                cbs["Hide"].state,
            ))
            cbs["Show labels"].state = True

        generic_dialog.show_listener = _tick_show_labels
        executer.Executer("Overlay Options...").run()
    finally:
        generic_dialog.arrange_grid = saved_arrange
        generic_dialog.measurer = saved_measurer
        generic_dialog.show_listener = saved_listener

    assert seen == [("Overlay Options", True, False, False, False)]
    assert ovl.get_draw_labels() is True
    assert ovl.get_draw_backgrounds() is True
    assert analyzer._draw_labels is True  # noqa: SLF001
    assert imp.get_hide_overlay() is False
    assert draws == [imp]

    # Now hide overlay, then interactively uncheck Hide and Show labels.
    imp.set_hide_overlay(True)
    draws.clear()
    seen_hidden = []
    try:
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)
        generic_dialog.arrange_grid = lambda cells, measure: (260, 240)

        def _unhide_and_hide_labels(gd):
            cbs = {cb.text: cb for cb in gd.checkbox}
            msgs = [c.text for c in gd.cells if c.kind == "Label"]
            seen_hidden.append((cbs["Show labels"].state, cbs["Hide"].state, msgs))
            cbs["Show labels"].state = False
            cbs["Hide"].state = False

        generic_dialog.show_listener = _unhide_and_hide_labels
        executer.Executer("Overlay Options...").run()
    finally:
        generic_dialog.arrange_grid = saved_arrange
        generic_dialog.measurer = saved_measurer
        generic_dialog.show_listener = saved_listener

    assert seen_hidden[0][:2] == (True, True)
    assert "Current overlay is hidden" in seen_hidden[0][2]
    assert imp.get_hide_overlay() is False
    assert ovl.get_draw_labels() is False
    assert analyzer._draw_labels is False  # noqa: SLF001
    assert ovl.get_draw_backgrounds() is True
    assert draws == [imp]


def test_overlay_options_hide_and_show_macro_arms():
    """Checking `hide` sets `imp.set_hide_overlay(True)` and skips label/background updates; unchecking restores."""
    imp = _shown_image()
    ovl = Overlay([Roi(4, 4, 8, 8)])
    imp.set_overlay(ovl)
    analyzer.draw_labels(True)
    draws = []
    imp.repaint_listener = draws.append

    executer.run_with_options("Overlay Options...", "stroke=none width=0 fill=none hide")
    assert imp.get_hide_overlay() is True
    assert ovl.get_draw_labels() is False
    assert ovl.get_draw_backgrounds() is False
    assert analyzer._draw_labels is True  # noqa: SLF001
    assert draws == []

    executer.run_with_options("Overlay Options...", "stroke=none width=0 fill=none show")
    assert imp.get_hide_overlay() is False
    assert ovl.get_draw_labels() is True
    assert ovl.get_draw_backgrounds() is True
    assert analyzer._draw_labels is True  # noqa: SLF001
    assert draws == [imp]


def test_overlay_options_apply_to_overlay_styles_and_positions():
    """`apply` updates every ROI in `imp.overlay`, records `Undo.OVERLAY`, and honors `set`."""
    imp = _shown_image(slices=3)
    imp.set_slice(2)
    r1 = Roi(1, 1, 4, 4)
    r2 = Roi(6, 6, 4, 4)
    ovl = Overlay([r1, r2])
    imp.set_overlay(ovl)
    draws = []
    imp.repaint_listener = draws.append

    executer.run_with_options("Overlay Options...", "stroke=magenta width=3 fill=none set apply show")
    assert undo.Undo.what == undo.OVERLAY
    for r in ovl:
        assert r.stroke_color == (255, 0, 255)
        assert r.stroke_width == 3.0
        assert r.fill_color is None
        assert r.position == 2
    assert ovl.get_draw_labels() is True
    assert ovl.get_draw_backgrounds() is True
    assert analyzer._draw_labels is True  # noqa: SLF001
    assert draws == [imp]

    # Without `set`, positions are cleared to 0 and fill color is applied to existing ROIs.
    executer.run_with_options("Overlay Options...", "stroke=none width=3 fill=yellow apply")
    for r in ovl:
        assert r.fill_color == (255, 255, 0)
        assert r.position == 0


def test_other_roi_properties_callers_selection_properties_and_add_to_overlay():
    """`Edit > Selection > Properties...` and `Add Selection...` (`Add to Overlay`) remain unaffected."""
    imp = _shown_image(slices=3)
    imp.set_slice(2)
    sel = Roi(2, 2, 6, 6)
    imp.set_roi(sel)

    executer.run_with_options(
        "Properties... ",
        "name=cell-a position=2 group=3 stroke=red width=2 fill=none",
    )
    assert sel.name == "cell-a"
    assert sel.position == 2
    assert sel.group == 3
    assert sel.stroke_color == (255, 0, 0)
    assert sel.stroke_width == 2.0
    assert imp.overlay is None
    assert analyzer._draw_labels is True  # noqa: SLF001

    executer.run_with_options("Add Selection...", "stroke=blue width=2 fill=none")
    assert isinstance(imp.overlay, Overlay)
    assert len(imp.overlay) == 1
    assert imp.overlay[0].stroke_color == (0, 0, 255)
    assert imp.overlay[0].stroke_width == 2.0
    assert overlay_commands.default_roi.stroke_color == (0, 0, 255)
    assert analyzer._draw_labels is True  # noqa: SLF001


# ---------------------------------------------------------------------------
# 2. Full Colors (`Edit > Options > Colors...` + helpers)
# ---------------------------------------------------------------------------

def test_colors_registered_and_macro_door_updates_toolbar_and_roi():
    factory, arg = executer.COMMANDS["Colors..."]
    assert factory is colors.Colors
    assert arg == ""
    assert executer.is_built(factory, "Colors...")

    # Empty macro options preserves defaults (matches command-effects.tsv:129 `-`).
    toolbar.set_foreground_color((255, 255, 255))
    toolbar.set_background_color((0, 0, 0))
    roi_module.set_color((255, 255, 0))
    executer.run_with_options("Colors...", " ")
    assert toolbar.get_foreground_color() == (255, 255, 255)
    assert toolbar.get_background_color() == (0, 0, 0)
    assert roi_module.get_color() == (255, 255, 0)

    executer.run_with_options("Colors...", "foreground=red background=blue selection=green")
    assert toolbar.get_foreground_color() == (255, 0, 0)
    assert toolbar.get_background_color() == (0, 0, 255)
    assert roi_module.get_color() == (0, 255, 0)


def test_colors_item_listener_live_update_and_cancel_restore():
    toolbar.set_foreground_color((255, 255, 255))
    toolbar.set_background_color((0, 0, 0))
    roi_module.set_color((255, 255, 0))
    live = []

    saved_listener = generic_dialog.show_listener
    saved_measurer = generic_dialog.measurer
    try:
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)

        def _preview_and_cancel(gd):
            choices = gd.get_choices()
            choices[0].selected = colors.COLORS.index("cyan")
            choices[0].item_listener()
            choices[1].selected = colors.COLORS.index("magenta")
            choices[1].item_listener()
            choices[2].selected = colors.COLORS.index("orange")
            choices[2].item_listener()
            live.append((
                toolbar.get_foreground_color(),
                toolbar.get_background_color(),
                roi_module.get_color(),
            ))
            gd.was_canceled = True

        generic_dialog.show_listener = _preview_and_cancel
        executer.Executer("Colors...").run()
    finally:
        generic_dialog.show_listener = saved_listener
        generic_dialog.measurer = saved_measurer

    assert live == [((0, 255, 255), (255, 0, 255), (255, 200, 0))]
    assert toolbar.get_foreground_color() == (255, 255, 255)
    assert toolbar.get_background_color() == (0, 0, 0)
    assert roi_module.get_color() == (255, 255, 0)


def test_colors_static_converters_match_colors_java():
    assert len(colors.COLORS) == len(colors.COLORS2) == len(colors.AWT_COLORS) == 13
    assert colors.get_color("RED", None) == (255, 0, 0)
    assert colors.get_color("light grey", None) == (192, 192, 192)
    assert colors.get_color("dark gray", None) == (64, 64, 64)
    assert colors.get_color("x", (1, 2, 3)) == (1, 2, 3)
    assert colors.get_color(None, (1, 2, 3)) == (1, 2, 3)

    assert colors.decode("#ff8000") == (255, 128, 0)
    assert colors.decode("0x00ff40") == (0, 255, 64)
    assert colors.decode("80112233") == (0x11, 0x22, 0x33)
    assert colors.decode("blue") == (0, 0, 255)
    assert colors.decode("notacolor") == colors.GRAY
    assert colors.decode("notacolor", None) is None
    assert (colors.get_red("#123456"), colors.get_green("#123456"), colors.get_blue("#123456")) == (0x12, 0x34, 0x56)

    assert colors.hex_to_color("#ffff00") == "yellow"
    assert colors.hex_to_color2("#ffff00") == "Yellow"
    assert colors.hex_to_color("#123456") is None

    assert colors.color_to_string(None) == "none"
    assert colors.color_to_string2(None) == "None"
    assert colors.color_to_string((192, 192, 192)) == "lightgray"
    assert colors.color_to_string2((192, 192, 192)) == "lightGray"
    assert colors.color_to_string((1, 2, 3)) == "#010203"
    assert colors.color_to_string2((1, 2, 3)) == "#010203"

    assert colors.get_colors("None", "#112233", "Red", None) == [
        "None", "#112233", *colors.COLORS2,
    ]
    assert colors.to_color(-5, 128, 300) == (0, 128, 255)
    assert colors.wavelength_to_color(300) == (0, 0, 0)
    assert colors.wavelength_to_color(550) == (162, 255, 0)


# ---------------------------------------------------------------------------
# 3. Options remaining 6 arms (`line`, `dicom`, `misc`, `io`, `fresh-start`, `reset`)
# ---------------------------------------------------------------------------

def test_options_line_width_clamps_and_updates_line_static():
    assert set(options.BUILT_LABELS) == set(options.LABELS)
    imp = _shown_image(w=600, h=400)

    executer.run_with_options("Line Width...", "line=7")
    assert line_module.get_width() == 7

    executer.run_with_options("Line Width...", "line=0")
    assert line_module.get_width() == 1

    executer.run_with_options("Line Width...", "line=999")
    assert line_module.get_width() == 600

    WindowManager.reset()
    executer.run_with_options("Line Width...", "line=999")
    assert line_module.get_width() == 500
    assert imp is not None


def test_options_dicom_stores_all_five_flags():
    executer.run_with_options("DICOM...", "open ignore fixed rotate flip")
    assert options.open_dicoms_as_float is True
    assert bool(prefs.get(prefs.OPTIONS2) & options.IGNORE_RESCALE_SLOPE_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS2) & options.FIXED_DICOM_SCALING_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS) & options.ROTATE_YZ_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS) & options.FLIP_XZ_MASK) is True

    executer.run_with_options("DICOM...", " ")
    assert options.open_dicoms_as_float is False
    assert bool(prefs.get(prefs.OPTIONS2) & options.IGNORE_RESCALE_SLOPE_MASK) is False
    assert bool(prefs.get(prefs.OPTIONS2) & options.FIXED_DICOM_SCALING_MASK) is False
    assert bool(prefs.get(prefs.OPTIONS) & options.ROTATE_YZ_MASK) is False
    assert bool(prefs.get(prefs.OPTIONS) & options.FLIP_XZ_MASK) is False


def test_options_misc_updates_divide_by_zero_and_checkboxes():
    reg_before = len(IJ.registered)
    executer.run_with_options(
        "Misc...",
        "divide=42.5 use hide require move run enhanced reverse non-blocking debug",
    )
    assert len(IJ.registered) == reg_before + 1
    assert blitter.divide_by_zero() == 42.5
    assert bool(prefs.get(prefs.OPTIONS) & options.USE_POINTER_MASK) is True
    assert ij_module.hide_process_stack_dialog is True
    assert prefs.bit(prefs.REQUIRE_CONTROL_BIT) is True
    assert bool(prefs.get(prefs.OPTIONS) & options.MOVE_TO_MISC_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS) & options.RUN_SOCKET_LISTENER_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS2) & options.ENHANCED_LINE_TOOL_MASK) is True
    assert prefs.bit(prefs.REVERSE_NEXT_PREVIOUS_ORDER_BIT) is True
    assert prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT) is True
    assert options.debug_mode is True

    executer.run_with_options("Misc...", "divide=Infinity ")
    assert math.isinf(blitter.divide_by_zero()) and blitter.divide_by_zero() > 0

    executer.run_with_options("Misc...", "divide=NaN ")
    assert math.isnan(blitter.divide_by_zero())


def test_options_io_updates_jpeg_transparent_ext_and_flags(tmp_path):
    cs.precondition("a", tmp_path)
    executer.run_with_options(
        "Input/Output...",
        "jpeg=150 gif=12 file=tsv use use_file save skip copy_column copy_row save_column save_row",
    )
    assert file_saver.get_jpeg_quality() == 100
    assert prefs.get_transparent_index() == 12
    assert prefs.file_value(".options.ext") == ".tsv"
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True
    assert options.jfile_chooser_setting_changed is True
    assert prefs.bit(prefs.USE_FILE_CHOOSER_BIT) is True
    assert prefs.bit(prefs.INTEL_BYTE_ORDER_BIT) is True
    assert bool(prefs.get(prefs.OPTIONS2) & options.SKIP_RAW_DIALOG_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS) & options.COPY_HEADERS_MASK) is True
    assert bool(prefs.get(prefs.OPTIONS) & options.NO_ROW_NUMBERS_MASK) is False
    assert options.dont_save_headers is False
    assert analyzer.get_results_table().save_column_headers is True
    assert options.dont_save_row_numbers is False

    # Macro defaults (unchecked boxes) flip save_tiff / intelByteOrder false & write .csv
    executer.run_with_options("Input/Output...", "jpeg=-5 gif=-1 file=.csv ")
    assert file_saver.get_jpeg_quality() == 0
    assert prefs.get_transparent_index() == -1
    assert prefs.file_value(".options.ext") == ".csv"
    assert prefs.bit(prefs.INTEL_BYTE_ORDER_BIT) is False
    assert options.dont_save_headers is True
    assert analyzer.get_results_table().save_column_headers is False
    assert options.dont_save_row_numbers is True


def test_options_fresh_start_reproduces_cell_and_respects_keep_flags(tmp_path):
    cs.precondition("a", tmp_path)
    prefs.set_black_background(False)
    rt = analyzer.get_results_table()
    rt.increment_counter()
    assert WindowManager.get_image_count() == 2
    assert rt.get_counter() > 0

    # Keep flags preserve images/results when asked.
    executer.run_with_options("Fresh Start", "images results rois")
    assert WindowManager.get_image_count() == 2
    assert rt.get_counter() > 0
    assert prefs.black_background() is True

    # Full Fresh Start closes images, clears results, resets RoiManager, sets blackBackground.
    rm = roi_manager.RoiManager()
    rm.run("")
    rm.add_roi(Roi(1, 1, 2, 2))
    assert rm.get_count() == 1
    try:
        executer.run_with_options("Fresh Start", " ")
        assert WindowManager.get_image_count() == 0
        assert rt.get_counter() == 0
        assert rm.get_count() == 0
        assert prefs.black_background() is True
    finally:
        rm.close()


def test_options_reset_sets_flag_on_ok_and_skips_on_cancel():
    assert options.reset_preferences is False
    executer.run_with_options("Reset... ", " ")
    assert options.reset_preferences is True

    options.reset_preferences = False
    saved_show = IJ.show_message_with_cancel
    seen = []
    try:
        def _cancel(title, msg):
            seen.append((title, msg))
            return False

        IJ.show_message_with_cancel = _cancel
        executer.Executer("Reset... ").run()
    finally:
        IJ.show_message_with_cancel = saved_show
    assert seen == [("Reset Preferences", "Preferences will be reset when ImageJ restarts.")]
    assert options.reset_preferences is False
