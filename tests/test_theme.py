"""The UI theme engine (Wave 106) — pins, contrast, Light-mode exactness, live switching,
mode resolution and the zero-Qt guarantee. Offline, never shows a window."""
from __future__ import annotations

import gc
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QPalette
from PySide6.QtWidgets import QApplication

from pyfiji import fiji_menubar, fiji_status_bar
from pyfiji.ij1 import image_window as ij1_iw, imagej, prefs
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import command_thread, menu_style, theme
from pyfiji.ui.main_window import MainWindow

SRC = str(Path(theme.__file__).resolve().parents[2])


def _rgb(color: QColor):
    return (color.red(), color.green(), color.blue())


@pytest.fixture(autouse=True)
def _clean_theme(app):
    command_thread._marshal = None
    yield
    WindowManager.reset()
    theme.reset_theme(QApplication.instance(), clear_snapshot=True)
    prefs.reset()


@pytest.fixture
def main():
    win = MainWindow()
    yield win
    win.close()
    win.deleteLater()


# ---------------------------------------------------------------------------
# 1. Light theme is the Fiji constants, field for field
# ---------------------------------------------------------------------------
def test_light_theme_fields_equal_their_sources():
    t = theme.LIGHT_THEME
    fmb, fsb = fiji_menubar, fiji_status_bar
    assert t.window_bg == imagej.BACKGROUND
    assert t.menubar_bg == fmb.BAND_BACKGROUND
    assert t.menubar_text == fmb.MENU_TEXT
    assert t.menubar_highlight_bg == fmb.HIGHLIGHT
    assert t.menubar_highlight_text == fmb.HIGHLIGHT_TEXT
    assert t.popup_bg == fmb.POPUP_BACKGROUND
    assert t.popup_border == fmb.POPUP_BORDER
    assert t.popup_text == fmb.MENU_TEXT
    assert t.popup_highlight_bg == fmb.HIGHLIGHT
    assert t.popup_highlight_text == fmb.HIGHLIGHT_TEXT
    assert t.popup_gray_text == fmb.GRAY_TEXT
    assert t.popup_emboss_highlight == fmb.EMBOSS_HIGHLIGHT
    assert t.popup_emboss_shadow == fmb.EMBOSS_SHADOW
    assert t.popup_separator_etch == fmb.POPUP_SEPARATOR_ETCH
    assert t.search_bg == fsb.SEARCH_BG
    assert t.search_text_fg == fsb.SEARCH_TEXT_FG
    assert t.search_prompt_fg == fsb.SEARCH_PROMPT_FG
    assert t.search_selection_bg == fsb.SEARCH_SELECTION_BG
    assert t.task_fg == fsb.TASK_FG
    assert t.task_bg == fsb.TASK_BG
    assert t.image_window_bg == ij1_iw.IMAGE_WINDOW_BG
    assert t.image_window_fg == ij1_iw.IMAGE_WINDOW_FG
    assert t.popup_mark_text == menu_style.MARK_TEXT


# ---------------------------------------------------------------------------
# 2. A dark OS palette must not bleed into Light
# ---------------------------------------------------------------------------
def test_dark_os_palette_does_not_bleed_into_light(app):
    harsh = QPalette()
    for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        harsh.setColor(group, QPalette.Window, QColor(0, 0, 0))
        for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
            harsh.setColor(group, role, QColor(255, 255, 255))
    app.setPalette(harsh)
    theme.apply_theme("light", app)
    win = MainWindow()
    try:
        assert "rgb(0, 0, 0)" in win.menubar.styleSheet()
        fg = _rgb(win.status.palette().color(QPalette.WindowText))
        assert theme.contrast_ratio(fg, (237, 237, 237)) >= 4.5
        pal = QApplication.palette()
        L = theme.LIGHT_THEME
        for role, expect in (
            (QPalette.Window, L.palette_window), (QPalette.WindowText, L.palette_window_text),
            (QPalette.Base, L.palette_base), (QPalette.Text, L.palette_text),
            (QPalette.Button, L.palette_button), (QPalette.ButtonText, L.palette_button_text),
        ):
            assert _rgb(pal.color(role)) == tuple(expect)
        assert theme.contrast_ratio(_rgb(pal.color(QPalette.WindowText)),
                                    _rgb(pal.color(QPalette.Window))) >= 4.5
        assert theme.contrast_ratio(_rgb(pal.color(QPalette.Text)),
                                    _rgb(pal.color(QPalette.Base))) >= 4.5
        assert theme.contrast_ratio(_rgb(pal.color(QPalette.ButtonText)),
                                    _rgb(pal.color(QPalette.Button))) >= 4.5
    finally:
        win.deleteLater()


# ---------------------------------------------------------------------------
# 3. WCAG 2.1 AA
# ---------------------------------------------------------------------------
def test_dark_contrast_pairs_clear_aa():
    for name, fg, bg in theme.contrast_pairs(theme.DARK_THEME):
        assert theme.contrast_ratio(fg, bg) >= 4.5, name


def test_light_contrast_pairs_clear_aa_rounded():
    for name, fg, bg in theme.contrast_pairs(theme.LIGHT_THEME):
        assert round(theme.contrast_ratio(fg, bg), 2) >= 4.50, name


def test_contrast_pairs_cover_the_named_surfaces():
    for spec in (theme.LIGHT_THEME, theme.DARK_THEME):
        pairs = {(fg, bg) for _n, fg, bg in theme.contrast_pairs(spec)}
        assert (spec.menubar_text, spec.menubar_bg) in pairs
        assert (spec.menubar_highlight_text, spec.menubar_highlight_bg) in pairs
        assert (spec.popup_text, spec.popup_bg) in pairs
        assert (spec.popup_highlight_text, spec.popup_highlight_bg) in pairs
        assert (spec.popup_mark_text, spec.popup_bg) in pairs
        assert (spec.status_text, spec.window_bg) in pairs
        assert (spec.search_text_fg, spec.search_bg) in pairs
        assert (spec.image_window_fg, spec.image_window_bg) in pairs
        assert (spec.about_notice_fg, spec.about_notice_bg) in pairs
        assert (spec.plot_status_fg, spec.plot_status_bg) in pairs
        assert (spec.live_inactive_fg, spec.palette_button) in pairs
        assert (spec.arranger_text, spec.palette_window) in pairs
        assert (spec.arranger_text, spec.arranger_badge_bg) in pairs
        assert (spec.hist_plot_fg, spec.hist_plot_bg) in pairs
    dark = {(fg, bg) for _n, fg, bg in theme.contrast_pairs(theme.DARK_THEME)}
    assert (theme.DARK_THEME.live_active_fg, theme.DARK_THEME.palette_button) in dark


def test_dark_toolbar_resolver_keeps_icons_legible():
    from pyfiji.ij1 import toolbar as tb

    resolve = theme.toolbar_color_resolver(theme.DARK_THEME)
    face = resolve(tb.TB_GRAY, False)
    for rgb in (tb.TB_TOOL, (0, 48, 112), tb.TB_TRIANGLE, tb.MORE_TOOLS_COLOR):
        assert theme.contrast_ratio(resolve(rgb, True), face) >= 4.5, rgb
    assert resolve((255, 255, 255), True) == (255, 255, 255)
    assert resolve((255, 255, 255), False) != (255, 255, 255)
    assert resolve(tb.TB_BRIGHTER, False) == (82, 86, 94)


def test_dark_slider_icon_resolver_remaps():
    from pyfiji.ij1 import image_window as iw

    spec = theme.DARK_THEME
    resolve = theme.slider_icon_color_resolver(spec)
    assert resolve(iw.ICON_IDLE_COLOR, False) == (155, 160, 170)
    assert resolve(iw.ICON_INK_COLOR, False) == spec.image_window_fg
    assert resolve(iw.ICON_FILL, False) == spec.image_window_bg
    assert resolve((1, 2, 3), False) == (1, 2, 3)


# ---------------------------------------------------------------------------
# 4. ADR 0001: Light is exact, and Dark moves no geometry
# ---------------------------------------------------------------------------
def test_light_resolvers_are_none():
    spec = theme.LIGHT_THEME
    assert theme.toolbar_color_resolver(spec) is None
    assert theme.progress_bar_color_resolver(spec) is None
    assert theme.slider_icon_color_resolver(spec) is None


def test_main_window_geometry_is_theme_invariant(app, main):
    def geometry():
        return (main.size(), main.sizeHint(), main.menubar.sizeHint(),
                len(main.menubar.actions()))

    light = geometry()
    theme.apply_theme("dark", app)
    dark = geometry()
    assert dark == light
    assert len(main.menubar.actions()) == 8
    assert len(main.actions()) == 0
    # On Windows under QT_QPA_PLATFORM=offscreen there is no font DB (matching
    # test_main_window.py's real_fonts rule); verify exact 609x77 whenever real fonts exist.
    if not (sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM") == "offscreen"):
        assert (main.width(), main.height()) == (609, 77)
        assert main.menubar.sizeHint().height() == 20


def _paint_menu_item(menu, style, text, *, selected=False, marked=False):
    from PySide6.QtGui import QFontMetrics, QPainter
    from PySide6.QtWidgets import QStyle, QStyleOptionMenuItem

    prev_marked = getattr(menu, "marked", frozenset())
    menu.marked = frozenset({text}) if marked else frozenset()
    try:
        img = QImage(220, fiji_menubar.POPUP_ITEM_H, QImage.Format_RGB32)
        img.fill(Qt.magenta)
        painter = QPainter(img)
        opt = QStyleOptionMenuItem()
        opt.initFrom(menu)
        opt.rect = img.rect()
        opt.text = text
        opt.font = menu.font()
        opt.fontMetrics = QFontMetrics(menu.font())
        opt.menuItemType = QStyleOptionMenuItem.MenuItemType.Normal
        opt.checkType = QStyleOptionMenuItem.CheckType.NotCheckable
        opt.state |= QStyle.StateFlag.State_Enabled
        if selected:
            opt.state |= QStyle.StateFlag.State_Selected
        style.drawControl(QStyle.ControlElement.CE_MenuItem, opt, painter, menu)
        painter.end()
    finally:
        menu.marked = prev_marked
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    return {tuple(int(c) for c in v) for v in np.unique(arr.reshape(-1, 3), axis=0)}


def test_menu_style_sizes_and_dark_colours(app, main):
    style = main.menu_style
    menu = next(iter(main._qmenus.values()))
    from PySide6.QtWidgets import QStyle, QStyleOptionMenuItem

    opt = QStyleOptionMenuItem()
    opt.menuItemType = QStyleOptionMenuItem.Normal
    opt.text = "Open..."
    opt.font = main.menu_font
    base = QSize(100, 20)
    light = style.sizeFromContents(QStyle.CT_MenuItem, opt, base, menu)
    theme.apply_theme("dark", app)
    dark = main.menu_style.sizeFromContents(QStyle.CT_MenuItem, opt, base, menu)
    assert light == dark
    # Painted pixels reflect DARK_THEME colours for plain, marked and selected rows.
    plain_px = _paint_menu_item(menu, main.menu_style, "Open...")
    marked_px = _paint_menu_item(menu, main.menu_style, "Open...", marked=True)
    sel_px = _paint_menu_item(menu, main.menu_style, "Open...", selected=True)
    assert theme.DARK_THEME.popup_bg in plain_px
    assert theme.DARK_THEME.popup_mark_text in marked_px
    assert theme.DARK_THEME.popup_highlight_bg in sel_px


def _open(main, arr, title="t.tif"):
    imp = ImagePlus(title, arr)
    return main.open_image(imp, show=False)


def _canvas_pixels(win) -> bytes:
    img = win.canvas.grab().toImage().convertToFormat(QImage.Format_RGB32)
    return bytes(img.constBits())


def test_image_window_canvas_pixels_do_not_change(app, main):
    win = _open(main, np.arange(64 * 80, dtype=np.uint8).reshape(64, 80) % 251)
    before = _canvas_pixels(win)
    theme.apply_theme("dark", app)
    assert "rgb" + str(theme.DARK_THEME.image_window_bg) in win.styleSheet()
    assert _canvas_pixels(win) == before
    theme.apply_theme("light", app)
    assert "rgb" + str(theme.LIGHT_THEME.image_window_bg) in win.styleSheet()
    assert _canvas_pixels(win) == before
    # scoped to the class name, never a bare cascade into children
    assert win.styleSheet().startswith(type(win).__name__ + " {")


# ---------------------------------------------------------------------------
# 5. Live switching, weak subscribers, prefs round trip
# ---------------------------------------------------------------------------
def test_live_switching_updates_windows(app, main):
    win = _open(main, np.zeros((16, 16), dtype=np.uint8))
    stack = _open(main, np.zeros((3, 16, 16), dtype=np.uint8), "s.tif")
    main.toggle_theme()
    assert theme.current_theme() is theme.DARK_THEME
    for w in (win, stack):
        assert str(theme.DARK_THEME.image_window_bg) in w.styleSheet().replace(" ", "").replace(
            "rgb(", "(") or "rgb" + str(theme.DARK_THEME.image_window_bg) in w.styleSheet()
    assert _rgb(QApplication.palette().color(QPalette.Window)) == theme.DARK_THEME.palette_window
    assert _rgb(main.status.palette().color(QPalette.WindowText)) == theme.DARK_THEME.status_text
    main.set_theme("light", persist=True)
    assert theme.current_theme() is theme.LIGHT_THEME
    assert _rgb(main.status.palette().color(QPalette.WindowText)) == theme.LIGHT_THEME.status_text


def test_set_theme_persists_through_prefs_round_trip(main, tmp_path):
    main.set_theme("dark", persist=True)
    path = tmp_path / "PyFiji_Prefs.txt"
    prefs.save(path)
    assert ".fijera.theme=dark" in path.read_text(encoding="utf-8")
    prefs.reset()
    assert theme.saved_theme_mode() is None
    prefs.load(path)
    assert theme.saved_theme_mode() == "dark"


def test_context_menu_has_three_modes_and_adds_no_menubar_rows(main):
    before = len(main.menubar.actions())
    menu = main._build_theme_context_menu()
    acts = menu.actions()
    assert len(acts) == 3 and all(a.isCheckable() for a in acts)
    assert [a.isChecked() for a in acts] == [True, False, False]
    acts[1].trigger()
    assert theme.current_theme() is theme.DARK_THEME
    assert len(main.menubar.actions()) == before
    assert [a.isChecked() for a in main._build_theme_context_menu().actions()] == [False, True, False]


def test_collected_subscribers_are_pruned_without_errors(app):
    # `MainWindow` is held by a dozen module-level seams (`menus.update_menus_listener`, ...),
    # so the weak-subscriber contract is proven on an object nothing else holds.
    class Listener:
        calls = 0

        def apply_theme(self, spec):
            Listener.calls += 1

    gc.collect()
    theme.apply_theme("light", app)
    n = len(theme._subscribers)
    obj = Listener()
    theme.subscribe(obj.apply_theme)
    theme.subscribe(obj.apply_theme)
    assert len(theme._subscribers) == n + 1
    theme.apply_theme("dark", app)
    assert Listener.calls == 1
    del obj
    gc.collect()
    theme.apply_theme("light", app)
    assert Listener.calls == 1
    assert len(theme._subscribers) == n


# ---------------------------------------------------------------------------
# 6. Mode resolution
# ---------------------------------------------------------------------------
def test_normalize_theme_mode():
    assert theme.normalize_theme_mode("Light") == "light"
    assert theme.normalize_theme_mode(" dark ") == "dark"
    assert theme.normalize_theme_mode("system") == "system"
    assert theme.normalize_theme_mode("auto") == "system"
    assert theme.normalize_theme_mode(None) is None
    with pytest.raises(ValueError):
        theme.normalize_theme_mode("purple")
    assert theme.normalize_theme_mode("purple", strict=False) is None


def test_configured_theme_mode_precedence():
    prefs.reset()
    prefs.set_string(theme.PREF_KEY, "dark")
    env = {theme.ENV_VAR: "light"}
    assert theme.configured_theme_mode(cli_theme="system", env=env) == ("system", "cli")
    assert theme.configured_theme_mode(env=env) == ("light", "env")
    assert theme.configured_theme_mode(env={}) == ("dark", "prefs")
    assert theme.configured_theme_mode(env={}, no_prefs=True) == ("system", "default")
    prefs.reset()
    assert theme.configured_theme_mode(env={}) == ("system", "default")


class _Hints:
    def __init__(self, scheme):
        self._scheme = scheme

    def colorScheme(self):
        return self._scheme

    def setColorScheme(self, _scheme):
        pass


class _FakeApp:
    def __init__(self, scheme, window):
        self._scheme = scheme
        self._palette = QPalette()
        self._palette.setColor(QPalette.Window, QColor(*window))

    def palette(self):
        return self._palette

    def style(self):
        return QApplication.style()

    def styleHints(self):
        return _Hints(self._scheme)


@pytest.mark.parametrize("scheme, window, expected", [
    (Qt.ColorScheme.Dark, (240, 240, 240), "dark"),
    (Qt.ColorScheme.Light, (20, 20, 20), "light"),
    (Qt.ColorScheme.Unknown, (20, 20, 20), "dark"),
    (Qt.ColorScheme.Unknown, (170, 170, 170), "light"),
    (Qt.ColorScheme.Unknown, (240, 240, 240), "light"),
])
def test_detect_system_theme(scheme, window, expected):
    theme.reset_theme(None, clear_snapshot=True)
    assert theme.detect_system_theme(_FakeApp(scheme, window)) == expected


def _grab_rgb(widget) -> set[tuple[int, int, int]]:
    img = widget.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    return {tuple(int(c) for c in v) for v in np.unique(arr.reshape(-1, 3), axis=0)}


def test_sub_window_plots_paint_dark_surface_when_dark(app):
    from pyfiji.ij1 import color_thresholder as ij1_ct
    from pyfiji.ui.color_thresholder import BandPlot
    from pyfiji.ui.contrast_adjuster import ContrastPlot
    from pyfiji.ui.threshold_adjuster import ThresholdPlot

    cplot = ContrastPlot(1.0)
    tplot = ThresholdPlot(1.0)
    bplot = BandPlot(ij1_ct.BandPlotModel())
    for widget in (cplot, tplot, bplot):
        assert theme.LIGHT_THEME.hist_plot_bg in _grab_rgb(widget)
    theme.apply_theme("dark", app)
    for widget in (cplot, tplot, bplot):
        px = _grab_rgb(widget)
        assert theme.DARK_THEME.hist_plot_bg in px
        assert theme.DARK_THEME.hist_plot_fg in px


def _run(args, env_extra=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC + os.pathsep + env.get("PYTHONPATH", "")
    env["QT_QPA_PLATFORM"] = "offscreen"
    env.pop(theme.ENV_VAR, None)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, *args], capture_output=True, text=True,
                          env=env, timeout=120, check=False)


def test_cli_reports_theme_without_qt():
    code = (
        "import io, json, sys, contextlib\n"
        "from pyfiji import __main__ as entry\n"
        "buf = io.StringIO()\n"
        "with contextlib.redirect_stdout(buf):\n"
        "    rc = entry.main(['--theme', 'dark', '--info', '--json'])\n"
        "assert rc == 0\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 imported by --info'\n"
        "data = json.loads(buf.getvalue())\n"
        "assert data['theme'] == {'mode': 'dark', 'source': 'cli'}, data['theme']\n"
        "print('ok')\n"
    )
    done = _run(["-c", code])
    assert done.returncode == 0 and "ok" in done.stdout, done.stderr


def test_cli_help_mentions_theme():
    done = _run(["-m", "pyfiji", "--help"])
    assert done.returncode == 0 and "--theme" in done.stdout


def test_importing_theme_is_zero_qt():
    code = (
        "import sys\n"
        "from pyfiji.ij1 import prefs\n"
        "import pyfiji.ui.theme\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 imported'\n"
        "assert prefs._read == [], prefs._read\n"
        "print('ok')\n"
    )
    done = _run(["-c", code], {"PYTHONPATH": SRC})
    assert done.returncode == 0 and "ok" in done.stdout, done.stderr
