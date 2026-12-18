"""Tests for the seven standalone `Edit > Options` dialog plugins (B6-8).

Covers registration (`executer.COMMANDS` / `is_built`) and faithful behavior against
`docs/wayfinder/command-effects.tsv` and the ImageJ 1.54p source for:
`AppearanceOptions`, `ProxySettings`, `WandToolOptions`, `RectToolOptions`,
`ArrowToolOptions`, `PointToolOptions`, and `Startup`.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    appearance_options,
    arrow_tool_options,
    colors,
    contrast_adjuster,
    executer,
    macro,
    menus,
    options,
    point_tool_options,
    prefs,
    proxy_settings,
    recorder,
    rect_tool_options,
    roi as roi_module,
    startup,
    toolbar,
    wand_tool_options,
)
from pyfiji.ij1.appearance_options import AppearanceOptions
from pyfiji.ij1.arrow_tool_options import ArrowToolOptions
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.point_tool_options import PointToolOptions
from pyfiji.ij1.proxy_settings import ProxySettings
from pyfiji.ij1.rect_tool_options import RectToolOptions
from pyfiji.ij1.startup import Startup
from pyfiji.ij1.wand_tool_options import WandToolOptions
from pyfiji.ij1.window_manager import WindowManager

NO_BOXES = " "


@pytest.fixture(autouse=True)
def _isolated_state():
    prefs.reset()
    WindowManager.set_current_image(None)
    macro.set_options(None)
    macro.batch_mode = True
    # Save module statics that plugins mutate.
    prev_always_on_top = appearance_options.always_on_top
    prev_proxy_props = dict(proxy_settings.proxy_properties)
    prev_debug = options.debug_mode
    prev_smooth = wand_tool_options.smooth_wand
    prev_wand_mode = wand_tool_options._mode
    prev_wand_tol = wand_tool_options._tolerance
    prev_wand_start = (wand_tool_options._start_x, wand_tool_options._start_y, wand_tool_options._id)
    prev_rect_gd = rect_tool_options._gd
    prev_rect_sw = rect_tool_options._default_stroke_width
    prev_rect_sc = rect_tool_options._default_stroke_color
    prev_rect_arc = rect_tool_options._arc_size
    prev_arrow_gd = arrow_tool_options._gd
    prev_arrow_mode = arrow_tool_options.arrow_mode
    prev_tb_arrow_mode = toolbar.arrow_mode
    prev_arrow_loaded = arrow_tool_options._defaults_loaded
    prev_arrow_vals = (
        arrow_tool_options._default_style,
        arrow_tool_options._default_width,
        arrow_tool_options._default_head_size,
        arrow_tool_options._default_double_headed,
        arrow_tool_options._default_outline,
    )
    prev_keep_arrow = prefs.keep_arrow_selections
    prev_fg = toolbar.get_foreground_color()
    prev_tool = toolbar.get_tool_id()
    prev_roi_color = roi_module.get_color()
    prev_pt_gd = point_tool_options._gd
    prev_pt_loaded = point_tool_options._defaults_loaded
    prev_pt_vals = (
        point_tool_options._default_type,
        point_tool_options._default_size,
        point_tool_options._default_counter,
        point_tool_options.point_add_to_manager,
        point_tool_options.point_add_to_overlay,
        prefs.point_auto_measure,
        prefs.point_auto_next_slice,
    )
    prev_rec = recorder.recording
    prev_script_out = recorder.script_output
    try:
        yield
    finally:
        macro.set_options(None)
        macro.batch_mode = False
        WindowManager.set_current_image(None)
        appearance_options.always_on_top = prev_always_on_top
        proxy_settings.proxy_properties.clear()
        proxy_settings.proxy_properties.update(prev_proxy_props)
        options.debug_mode = prev_debug
        wand_tool_options.smooth_wand = prev_smooth
        wand_tool_options._mode = prev_wand_mode
        wand_tool_options._tolerance = prev_wand_tol
        (wand_tool_options._start_x, wand_tool_options._start_y,
         wand_tool_options._id) = prev_wand_start
        rect_tool_options._gd = prev_rect_gd
        rect_tool_options._default_stroke_width = prev_rect_sw
        rect_tool_options._default_stroke_color = prev_rect_sc
        rect_tool_options._arc_size = prev_rect_arc
        arrow_tool_options._gd = prev_arrow_gd
        arrow_tool_options.arrow_mode = prev_arrow_mode
        toolbar.arrow_mode = prev_tb_arrow_mode
        arrow_tool_options._defaults_loaded = prev_arrow_loaded
        (arrow_tool_options._default_style,
         arrow_tool_options._default_width,
         arrow_tool_options._default_head_size,
         arrow_tool_options._default_double_headed,
         arrow_tool_options._default_outline) = prev_arrow_vals
        prefs.keep_arrow_selections = prev_keep_arrow
        toolbar.set_foreground_color(prev_fg)
        toolbar.set_current(prev_tool)
        roi_module.set_color(prev_roi_color)
        point_tool_options._gd = prev_pt_gd
        point_tool_options._defaults_loaded = prev_pt_loaded
        (point_tool_options._default_type,
         point_tool_options._default_size,
         point_tool_options._default_counter,
         point_tool_options.point_add_to_manager,
         point_tool_options.point_add_to_overlay,
         prefs.point_auto_measure,
         prefs.point_auto_next_slice) = prev_pt_vals
        recorder.recording = prev_rec
        recorder.script_output = prev_script_out
        prefs.reset()


def _run_macro(label: str, opts: str = NO_BOXES):
    executer.run_with_options(label, opts or NO_BOXES)


# -- Registration --------------------------------------------------------------

def test_all_seven_plugins_are_registered_in_executer():
    expected_built = {
        "Appearance...": AppearanceOptions,
        "Proxy Settings...": ProxySettings,
        "Wand Tool...": WandToolOptions,
        "Rounded Rect Tool...": RectToolOptions,
        "Arrow Tool...": ArrowToolOptions,
        "Point Tool...": PointToolOptions,
        "Startup...": Startup,
    }
    for label, cls in expected_built.items():
        factory, arg = executer.COMMANDS[label]
        assert factory is cls
        assert arg == ""
        assert executer.is_built(factory, label) is True


# -- AppearanceOptions ---------------------------------------------------------

def test_appearance_default_macro_writes_gui_scale_pref():
    """`command-effects.tsv:127`: `prefs=(+.gui.scale=1.0)`."""
    _run_macro("Appearance...", NO_BOXES)
    assert prefs.file_value(".gui.scale") == "1.0"
    assert prefs.get(prefs.GUI_SCALE) == 1.0


def test_appearance_checkboxes_range_and_scale():
    imp = ImagePlus.from_array("g16", np.arange(16, dtype=np.uint16).reshape(4, 4))
    WindowManager.set_current_image(imp)
    _run_macro(
        "Appearance...",
        "interpolate open black no use auto ij 16-bit=[12-bit (0-4095)] menu=18 gui=1.5 ",
    )
    opts = prefs.get(prefs.OPTIONS)
    assert opts & appearance_options.INTERPOLATE_MASK
    assert prefs.bit(prefs.ONE_HUNDRED_PERCENT_BIT) is True
    assert prefs.bit(prefs.BLACK_CANVAS_BIT) is True
    assert opts & appearance_options.NO_BORDER_MASK
    assert prefs.bit(prefs.USE_INVERTING_LUT_BIT) is True
    assert prefs.get(prefs.AUTO_CONTRAST) is True
    assert appearance_options.always_on_top is True
    from pyfiji.ij1.ij import IJ

    assert contrast_adjuster.default_16bit_range() == 12
    assert prefs.get(prefs.MENU_SIZE) == (15 if IJ.is_mac_osx() else 18)
    assert prefs.get(prefs.GUI_SCALE) == 1.5
    assert prefs.file_value(".gui.scale") == "1.5"


def test_appearance_cancel_restores_snapshot():
    from pyfiji.ij1 import generic_dialog

    real = generic_dialog.GenericDialog

    class Cancelled(real):
        @property
        def was_canceled(self):
            return True

    generic_dialog.GenericDialog = Cancelled
    try:
        _run_macro("Appearance...", "interpolate black gui=2.0 16-bit=[12-bit (0-4095)] ")
    finally:
        generic_dialog.GenericDialog = real
        macro.reset_abort()

    assert not (prefs.get(prefs.OPTIONS) & appearance_options.INTERPOLATE_MASK)
    assert prefs.bit(prefs.BLACK_CANVAS_BIT) is False
    assert prefs.get(prefs.GUI_SCALE) == 1.0
    assert contrast_adjuster.default_16bit_range() == 0


# -- ProxySettings -------------------------------------------------------------

def test_proxy_settings_default_oracle_writes_proxy_keys():
    """`command-effects.tsv:139`: `prefs=(+.proxy.port=8080,+.proxy.server=)`."""
    _run_macro("Proxy Settings...", NO_BOXES)
    assert prefs.file_value(".proxy.server") == ""
    assert prefs.file_value(".proxy.port") == "8080"
    assert proxy_settings.proxy_properties["proxySet"] == "false"
    assert proxy_settings.proxy_properties["http.proxyPort"] == "8080"
    assert proxy_settings.proxy_properties["java.net.useSystemProxies"] == "false"


def test_proxy_settings_custom_host_port_and_system_proxies():
    _run_macro("Proxy Settings...", "proxy=proxy.example.org port=3128 or, ")
    assert prefs.file_value(".proxy.server") == "proxy.example.org"
    assert prefs.file_value(".proxy.port") == "3128"
    assert proxy_settings.proxy_properties["proxySet"] == "true"
    assert proxy_settings.proxy_properties["http.proxyHost"] == "proxy.example.org"
    assert proxy_settings.proxy_properties["https.proxyHost"] == "proxy.example.org"
    assert proxy_settings.proxy_properties["https.proxyPort"] == "3128"
    assert proxy_settings.proxy_properties["java.net.useSystemProxies"] == "true"
    assert prefs.get(prefs.OPTIONS2) & proxy_settings.USE_SYSTEM_PROXIES_MASK


# -- WandToolOptions -----------------------------------------------------------

def test_wand_tool_options_updates_mode_tolerance_and_smooth():
    """`command-effects.tsv:143`: completes cleanly with no prefs diff."""
    _run_macro("Wand Tool...", "tolerance=12.5 mode=4-connected smooth ")
    assert wand_tool_options.get_tolerance() == 12.5
    assert wand_tool_options.get_mode() == "4-connected"
    assert wand_tool_options.smooth_wand is True


def test_wand_tool_options_updates_traced_roi_when_start_point_set():
    from pyfiji.ij1.ij import IJ

    IJ.logs.clear()
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[3:11, 4:12] = 200
    imp = ImagePlus.from_array("w", arr)
    imp.set_roi(roi_module.Roi(2, 2, 5, 5, type=roi_module.POLYGON,
                               xs=(2, 7, 7), ys=(2, 2, 7)))
    WindowManager.set_current_image(imp)
    wand_tool_options.set_start(6, 6)
    _run_macro("Wand Tool...", "tolerance=5 mode=4-connected ")
    assert not IJ.logs
    assert imp.roi is not None
    assert imp.roi.type == roi_module.TRACED_ROI
    assert imp.roi.bounds_rect() == (4, 3, 8, 8)


# -- RectToolOptions -----------------------------------------------------------

def test_rect_tool_options_with_rect_roi_matches_oracle():
    """`command-effects.tsv:141`: active RECTANGLE ROI with corner_diameter=0 -> OK, prefs=-."""
    imp = ImagePlus.from_array("r", np.zeros((32, 32), dtype=np.uint8))
    r = roi_module.Roi(4, 4, 10, 10, type=roi_module.RECTANGLE)
    imp.set_roi(r)
    WindowManager.set_current_image(imp)

    _run_macro("Rounded Rect Tool...", "stroke=3 corner=0 color=red fill=blue ")
    assert r.stroke_width == 3.0
    assert r.corner_diameter == 0
    assert r.stroke_color == colors.RED
    assert r.fill_color == colors.BLUE
    assert rect_tool_options.get_default_stroke_width() == 3.0
    assert rect_tool_options.get_default_stroke_color() == colors.RED
    assert prefs.file_value(".toolbar.arc.size") is None


def test_rect_tool_options_positive_corner_sets_arc_pref_and_hits_set_tool():
    from pyfiji.ij1.ij import IJ

    IJ.logs.clear()
    toolbar.set_current(toolbar.OVAL)
    _run_macro("Rounded Rect Tool...", "stroke=2 corner=25 color=yellow fill=none ")
    assert prefs.file_value(".toolbar.arc.size") == "25"
    assert toolbar.get_tool_id() == toolbar.RECTANGLE
    assert not IJ.logs


# -- ArrowToolOptions ----------------------------------------------------------

def test_arrow_tool_options_switches_to_arrow_tool_from_fresh_toolbar():
    toolbar.set_current(toolbar.RECTANGLE)
    arrow_tool_options.arrow_mode = False
    toolbar.arrow_mode = False
    _run_macro("Arrow Tool...", NO_BOXES)
    assert toolbar.get_tool_id() == toolbar.LINE
    assert toolbar.arrow_mode is True
    assert toolbar.get_tool_name() == "arrow"
    assert prefs.file_value(".arrows.loc") == "0,0"


def test_arrow_tool_options_when_arrow_tool_active_writes_oracle_prefs():
    """`command-effects.tsv:128`: writes all 5 `.arrow.*` keys + `.arrows.loc`."""
    imp = ImagePlus.from_array("a", np.zeros((32, 32), dtype=np.uint8))
    imp.set_roi(roi_module.Roi(roi_module.RECTANGLE, 2, 2, 10, 10))
    WindowManager.set_current_image(imp)
    toolbar.set_current(toolbar.LINE)
    arrow_tool_options.arrow_mode = True

    _run_macro("Arrow Tool...", NO_BOXES)
    assert prefs.file_value(".arrow.style") == "0"
    assert prefs.file_value(".arrow.width") == "2.0"
    assert prefs.file_value(".arrow.size") == "10.0"
    assert prefs.file_value(".arrow.outline") == "false"
    assert prefs.file_value(".arrow.double") == "false"
    assert prefs.file_value(".arrows.loc") == "0,0"


def test_arrow_tool_options_updates_defaults_and_foreground_color():
    imp = ImagePlus.from_array("a", np.zeros((32, 32), dtype=np.uint8))
    imp.set_roi(roi_module.Roi(roi_module.RECTANGLE, 2, 2, 10, 10))
    WindowManager.set_current_image(imp)
    toolbar.set_current(toolbar.LINE)
    arrow_tool_options.arrow_mode = True

    _run_macro(
        "Arrow Tool...",
        "width=5 size=18 color=Green style=Notched outline double keep ",
    )
    assert arrow_tool_options.get_default_width() == 5.0
    assert arrow_tool_options.get_default_head_size() == 18.0
    assert arrow_tool_options.get_default_style() == 1
    assert arrow_tool_options.get_default_outline() is True
    assert arrow_tool_options.get_default_double_headed() is True
    assert prefs.keep_arrow_selections is True
    assert toolbar.get_foreground_color() == colors.GREEN


# -- PointToolOptions ----------------------------------------------------------

def test_point_tool_options_default_oracle_writes_point_prefs():
    """`command-effects.tsv:138`: `prefs=(+.point.size=1,+.point.type=0)`."""
    _run_macro("Point Tool...", NO_BOXES)
    assert prefs.file_value(".point.type") == "0"
    assert prefs.file_value(".point.size") == "1"


def test_point_tool_options_legacy_macro_aliases_and_flags():
    _run_macro(
        "Point Tool...",
        "type=Crosshair selection=red marker=Large auto-measure auto-next add_to ",
    )
    assert point_tool_options.get_default_type() == 1
    assert point_tool_options.get_default_size() == 3
    assert roi_module.get_color() == colors.RED
    assert prefs.point_auto_measure is True
    assert prefs.point_auto_next_slice is True
    assert point_tool_options.point_add_to_overlay is True
    assert point_tool_options.point_add_to_manager is False


def test_point_tool_options_multipoint_labels_and_show_all():
    _run_macro("Point Tool...", "type=Dot color=Cyan size=Small label show counter=3 ")
    assert point_tool_options.get_default_type() == 2
    assert roi_module.get_color() == colors.CYAN
    assert not (prefs.get(prefs.OPTIONS) & prefs.NO_POINT_LABELS_BIT.mask)
    assert prefs.get(prefs.OPTIONS2) & point_tool_options.SHOW_ALL_POINTS_MASK
    assert point_tool_options._default_counter == 3


# -- Startup -------------------------------------------------------------------

def test_startup_unchanged_file_runs_cleanly(monkeypatch, tmp_path):
    """`command-effects.tsv:142`: existing unchanged RunAtStartup.ijm -> OK."""
    import os

    macros_dir = tmp_path / "macros"
    macros_dir.mkdir()
    (macros_dir / startup.NAME).write_text("", encoding="cp1252")
    monkeypatch.setattr(menus, "macros_path", lambda: str(macros_dir) + os.sep)
    _run_macro("Startup...", "text1=[] ")


def test_startup_modified_macro_executes_and_refuses_save_string(monkeypatch, tmp_path):
    import os

    macros_dir = tmp_path / "macros"
    macros_dir.mkdir()
    monkeypatch.setattr(menus, "macros_path", lambda: str(macros_dir) + os.sep)
    _run_macro("Startup...", "text1=[x = 1 + 2;] ")
    assert (macros_dir / startup.NAME).read_text(encoding="utf-8") == "x = 1 + 2;"


def test_startup_snippet_choice_refuses_text_area_insert():
    from pyfiji.ij1 import generic_dialog

    s = Startup()
    gd = generic_dialog.GenericDialog("Startup Macros")
    gd.add_text_areas("", None, 10, 40)
    s.gd = gd
    choice = type("C", (), {"items": list(startup.CODE), "selected": 0})()
    s.item_state_changed(choice)  # [Select from list] is a no-op (:106)
    choice.selected = 1
    s.item_state_changed(choice)
    assert gd.get_text_area1().text != ""
