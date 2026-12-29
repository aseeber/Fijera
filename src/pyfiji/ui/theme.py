"""SCAFFOLDING — the UI colour theme: a Light palette that *is* the measured Fiji one, and a Dark one.

**Light is not designed here, it is referenced.** Every Light value that has a source in
the measured tree (`pyfiji.fiji_menubar`, `pyfiji.fiji_status_bar`, `pyfiji.ij1.imagej`)
is read from that module rather than copied, so a re-measurement moves Light and nothing
here goes stale. Only the Dark column is new, and only the chrome has one — never the
pixels of an image on a canvas.

**Import discipline.** This module imports no Qt at the top level, and none of
`ij1.toolbar`, `ij1.image_window`, `ij1.roi` or `ui.menu_style`:

* the first three read a preference at import time, which is what `prefs.load` refuses
  once it has happened (`PrefsLoadedTooLate`); the resolvers below import what they need
  lazily, at paint time, after `prefs.load()`;
* `menu_style` pulls in PySide6 and imports this module back.

That is also what lets `--info` report the theme from a bare wheel: `configured_theme_mode`
reads the preference without `prefs.load()` and without Qt.

Mode resolution (`configured_theme_mode`): `--theme` > `$FIJERA_THEME` > the saved
`.fijera.theme` key in `~/PyFiji/PyFiji_Prefs.txt` > the default.
"""
from __future__ import annotations

import inspect
import os
import sys
import weakref
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pyfiji import fiji_menubar, fiji_status_bar
from pyfiji.ij1 import imagej

RGB = tuple[int, int, int]

THEME_MODES = ("light", "dark", "system")
RESOLVED_THEMES = ("light", "dark")
#: Dotted, so `prefs.set_string` accepts it and it lands in `PyFiji_Prefs.txt`, never in
#: Fiji's own `IJ_Prefs.txt`.
PREF_KEY = "fijera.theme"
ENV_VAR = "FIJERA_THEME"
DEFAULT_INTERACTIVE_MODE = "system"
DEFAULT_WIDGET_THEME = "light"

#: WCAG 2.1 SC 1.4.3, normal text.
TEXT_CONTRAST = 4.5


# ---------------------------------------------------------------------------
# WCAG 2.1 contrast, transcribed from `menu_style.py` without importing it
# ---------------------------------------------------------------------------
def relative_luminance(rgb: RGB) -> float:
    """WCAG 2.1's `L`, for an sRGB triple."""
    def channel(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: RGB, b: RGB) -> float:
    """WCAG 2.1's `(L1 + 0.05) / (L2 + 0.05)`, lighter over darker."""
    dark, light = sorted((relative_luminance(a), relative_luminance(b)))
    return (light + 0.05) / (dark + 0.05)


def _brightest_red(background: RGB, ratio: float = TEXT_CONTRAST) -> RGB:
    """The reddest pure red that still clears `ratio` against `background`."""
    return max(((r, 0, 0) for r in range(256)
                if contrast_ratio((r, 0, 0), background) >= ratio),
               key=lambda rgb: rgb[0])


def ensure_contrast(rgb: RGB, background: RGB, ratio: float = TEXT_CONTRAST) -> RGB:
    """Adjust `rgb` toward white (dark bg) or black (light bg) until contrast >= `ratio`."""
    c = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
    if contrast_ratio(c, background) >= ratio:
        return c
    target = (255, 255, 255) if relative_luminance(background) < 0.5 else (0, 0, 0)
    lo, hi = 0, 256
    best = target
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = (
            round(c[0] + (target[0] - c[0]) * mid / 256),
            round(c[1] + (target[1] - c[1]) * mid / 256),
            round(c[2] + (target[2] - c[2]) * mid / 256),
        )
        if contrast_ratio(cand, background) >= ratio:
            best = cand
            hi = mid - 1
        else:
            lo = mid + 1
    return best


# ---------------------------------------------------------------------------
# The spec
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ThemeSpec:
    name: str
    # Window & menu bar
    window_bg: RGB
    menubar_bg: RGB
    menubar_text: RGB
    menubar_highlight_bg: RGB
    menubar_highlight_text: RGB
    # Popup menus (Ij1MenuStyle)
    popup_bg: RGB
    popup_border: RGB
    popup_text: RGB
    popup_highlight_bg: RGB
    popup_highlight_text: RGB
    popup_gray_text: RGB
    popup_emboss_highlight: RGB
    popup_emboss_shadow: RGB
    popup_separator_etch: tuple[tuple[int, RGB], ...]
    popup_mark_text: RGB
    # Status bar / search bar / task monitor
    status_text: RGB
    search_bg: RGB
    search_text_fg: RGB
    search_prompt_fg: RGB
    search_selection_bg: RGB
    task_fg: RGB
    task_bg: RGB
    # ImageWindow / StackWindow chrome (never canvas pixels)
    image_window_bg: RGB
    image_window_fg: RGB
    image_border: RGB
    about_notice_bg: RGB
    about_notice_fg: RGB
    about_notice_border: RGB
    # Sub-window & plot chrome
    live_active_css: str
    live_inactive_css: str
    live_active_fg: RGB
    live_inactive_fg: RGB
    plot_status_bg: RGB
    plot_status_fg: RGB
    hist_plot_bg: RGB
    hist_plot_fg: RGB
    hist_plot_bar: RGB
    hist_plot_red: RGB
    hist_plot_under: RGB
    hist_plot_over: RGB
    dialog_text: RGB
    arranger_border: RGB
    arranger_badge_bg: RGB
    arranger_text: RGB
    lut_empty_bg: RGB
    # Application QPalette
    palette_window: RGB
    palette_window_text: RGB
    palette_base: RGB
    palette_alternate_base: RGB
    palette_text: RGB
    palette_button: RGB
    palette_button_text: RGB
    palette_bright_text: RGB
    palette_highlight: RGB
    palette_highlighted_text: RGB
    palette_placeholder_text: RGB
    palette_tooltip_base: RGB
    palette_tooltip_text: RGB
    palette_light: RGB
    palette_midlight: RGB
    palette_mid: RGB
    palette_dark: RGB
    palette_shadow: RGB
    palette_link: RGB
    palette_disabled_text: RGB
    palette_disabled_button_text: RGB
    palette_disabled_window_text: RGB


_fmb = fiji_menubar
_fsb = fiji_status_bar

LIGHT_THEME = ThemeSpec(
    name="light",
    window_bg=imagej.BACKGROUND,
    menubar_bg=_fmb.BAND_BACKGROUND,
    menubar_text=_fmb.MENU_TEXT,
    menubar_highlight_bg=_fmb.HIGHLIGHT,
    menubar_highlight_text=_fmb.HIGHLIGHT_TEXT,
    popup_bg=_fmb.POPUP_BACKGROUND,
    popup_border=_fmb.POPUP_BORDER,
    popup_text=_fmb.MENU_TEXT,
    popup_highlight_bg=_fmb.HIGHLIGHT,
    popup_highlight_text=_fmb.HIGHLIGHT_TEXT,
    popup_gray_text=_fmb.GRAY_TEXT,
    popup_emboss_highlight=_fmb.EMBOSS_HIGHLIGHT,
    popup_emboss_shadow=_fmb.EMBOSS_SHADOW,
    popup_separator_etch=_fmb.POPUP_SEPARATOR_ETCH,
    popup_mark_text=_brightest_red(_fmb.POPUP_BACKGROUND, TEXT_CONTRAST),
    status_text=(0, 0, 0),
    search_bg=_fsb.SEARCH_BG,
    search_text_fg=_fsb.SEARCH_TEXT_FG,
    search_prompt_fg=_fsb.SEARCH_PROMPT_FG,
    search_selection_bg=_fsb.SEARCH_SELECTION_BG,
    task_fg=_fsb.TASK_FG,
    task_bg=_fsb.TASK_BG,
    image_window_bg=(255, 255, 255),
    image_window_fg=(0, 0, 0),
    image_border=(0, 0, 0),
    about_notice_bg=(244, 244, 244),
    about_notice_fg=(51, 51, 51),
    about_notice_border=(208, 208, 208),
    live_active_css="color: red;",
    live_inactive_css="color: black;",
    live_active_fg=(255, 0, 0),
    live_inactive_fg=(0, 0, 0),
    plot_status_bg=(220, 220, 220),
    plot_status_fg=(0, 0, 0),
    hist_plot_bg=(255, 255, 255),
    hist_plot_fg=(0, 0, 0),
    hist_plot_bar=(128, 128, 128),
    hist_plot_red=(255, 0, 0),
    hist_plot_under=(0, 0, 255),
    hist_plot_over=(0, 255, 0),
    dialog_text=(0, 0, 0),
    arranger_border=(192, 192, 192),
    arranger_badge_bg=(192, 192, 192),
    arranger_text=(0, 0, 0),
    lut_empty_bg=(192, 192, 192),
    palette_window=_fmb.BAND_BACKGROUND,
    palette_window_text=(0, 0, 0),
    palette_base=(255, 255, 255),
    palette_alternate_base=(245, 245, 245),
    palette_text=(0, 0, 0),
    palette_button=_fmb.BAND_BACKGROUND,
    palette_button_text=(0, 0, 0),
    palette_bright_text=(255, 255, 255),
    palette_highlight=_fmb.HIGHLIGHT,
    palette_highlighted_text=_fmb.HIGHLIGHT_TEXT,
    palette_placeholder_text=(110, 110, 110),
    palette_tooltip_base=(255, 255, 225),
    palette_tooltip_text=(0, 0, 0),
    palette_light=(255, 255, 255),
    palette_midlight=(227, 227, 227),
    palette_mid=(180, 180, 180),
    palette_dark=(160, 160, 160),
    palette_shadow=(105, 105, 105),
    palette_link=(0, 102, 204),
    palette_disabled_text=(100, 100, 100),
    palette_disabled_button_text=(100, 100, 100),
    palette_disabled_window_text=(100, 100, 100),
)

DARK_THEME = ThemeSpec(
    name="dark",
    window_bg=(43, 45, 48),
    menubar_bg=(43, 45, 48),
    menubar_text=(230, 232, 236),
    menubar_highlight_bg=(47, 101, 202),
    menubar_highlight_text=(255, 255, 255),
    popup_bg=(47, 49, 54),
    popup_border=(78, 82, 90),
    popup_text=(230, 232, 236),
    popup_highlight_bg=(47, 101, 202),
    popup_highlight_text=(255, 255, 255),
    popup_gray_text=(152, 156, 164),
    popup_emboss_highlight=(62, 65, 72),
    popup_emboss_shadow=(152, 156, 164),
    popup_separator_etch=((3, (30, 32, 36)), (4, (68, 72, 79))),
    popup_mark_text=(255, 118, 118),
    status_text=(224, 226, 232),
    search_bg=(30, 31, 34),
    search_text_fg=(230, 232, 236),
    search_prompt_fg=(144, 148, 156),
    search_selection_bg=(47, 101, 202),
    task_fg=(66, 153, 235),
    task_bg=(58, 61, 66),
    image_window_bg=(35, 37, 40),
    image_window_fg=(226, 228, 232),
    image_border=(92, 96, 104),
    about_notice_bg=(43, 45, 48),
    about_notice_fg=(216, 218, 223),
    about_notice_border=(69, 72, 78),
    live_active_css="color: rgb(255, 145, 145);",
    live_inactive_css="color: rgb(230, 232, 236);",
    live_active_fg=(255, 145, 145),
    live_inactive_fg=(230, 232, 236),
    plot_status_bg=(52, 55, 61),
    plot_status_fg=(230, 232, 236),
    hist_plot_bg=(30, 31, 34),
    hist_plot_fg=(226, 228, 232),
    hist_plot_bar=(165, 170, 178),
    hist_plot_red=(255, 118, 118),
    hist_plot_under=(122, 178, 255),
    hist_plot_over=(88, 232, 120),
    dialog_text=(230, 232, 236),
    arranger_border=(95, 99, 108),
    arranger_badge_bg=(68, 72, 79),
    arranger_text=(230, 232, 236),
    lut_empty_bg=(58, 61, 66),
    palette_window=(43, 45, 48),
    palette_window_text=(230, 232, 236),
    palette_base=(30, 31, 34),
    palette_alternate_base=(38, 40, 44),
    palette_text=(230, 232, 236),
    palette_button=(58, 61, 66),
    palette_button_text=(230, 232, 236),
    palette_bright_text=(255, 255, 255),
    palette_highlight=(47, 101, 202),
    palette_highlighted_text=(255, 255, 255),
    palette_placeholder_text=(144, 148, 156),
    palette_tooltip_base=(58, 61, 66),
    palette_tooltip_text=(230, 232, 236),
    palette_light=(82, 86, 94),
    palette_midlight=(68, 72, 79),
    palette_mid=(50, 53, 58),
    palette_dark=(30, 32, 36),
    palette_shadow=(15, 16, 18),
    palette_link=(100, 165, 245),
    palette_disabled_text=(165, 170, 178),
    palette_disabled_button_text=(170, 175, 183),
    palette_disabled_window_text=(165, 170, 178),
)

_SPECS = {"light": LIGHT_THEME, "dark": DARK_THEME}


def contrast_pairs(spec: ThemeSpec) -> tuple[tuple[str, RGB, RGB], ...]:
    """Every `(name, foreground, background)` text pair the theme owns that must clear
    `TEXT_CONTRAST` (WCAG 2.1 AA >= 4.5:1).

    In Light mode, Fiji-measured `search_prompt_fg` `(150, 150, 150)` and IJ1's literal
    `live_active_fg` `(255, 0, 0)` on the native button face are transcribed from Fiji
    rather than invented and are therefore exempt; Dark mode invents both and enforces
    `>= 4.5:1` on both against their real surfaces (`search_bg`, `palette_button`).
    """
    s = spec
    pairs: list[tuple[str, RGB, RGB]] = [
        ("menubar_text/menubar_bg", s.menubar_text, s.menubar_bg),
        ("menubar_highlight_text/bg", s.menubar_highlight_text, s.menubar_highlight_bg),
        ("popup_text/popup_bg", s.popup_text, s.popup_bg),
        ("popup_highlight_text/bg", s.popup_highlight_text, s.popup_highlight_bg),
        ("popup_gray_text/popup_bg", s.popup_gray_text, s.popup_bg),
        ("popup_mark_text/popup_bg", s.popup_mark_text, s.popup_bg),
        ("status_text/window_bg", s.status_text, s.window_bg),
        ("search_text_fg/search_bg", s.search_text_fg, s.search_bg),
        ("image_window_fg/image_window_bg", s.image_window_fg, s.image_window_bg),
        ("about_notice_fg/about_notice_bg", s.about_notice_fg, s.about_notice_bg),
        ("live_inactive_fg/button", s.live_inactive_fg, s.palette_button),
        ("plot_status_fg/plot_status_bg", s.plot_status_fg, s.plot_status_bg),
        ("hist_plot_fg/hist_plot_bg", s.hist_plot_fg, s.hist_plot_bg),
        ("dialog_text/palette_window", s.dialog_text, s.palette_window),
        ("arranger_text/arranger_badge_bg", s.arranger_text, s.arranger_badge_bg),
        ("arranger_text/palette_window", s.arranger_text, s.palette_window),
        ("window_text/window", s.palette_window_text, s.palette_window),
        ("text/base", s.palette_text, s.palette_base),
        ("alt_text/alternate_base", s.palette_text, s.palette_alternate_base),
        ("button_text/button", s.palette_button_text, s.palette_button),
        ("highlighted_text/highlight", s.palette_highlighted_text, s.palette_highlight),
        ("placeholder/base", s.palette_placeholder_text, s.palette_base),
        ("tooltip_text/tooltip_base", s.palette_tooltip_text, s.palette_tooltip_base),
        ("link/window", s.palette_link, s.palette_window),
        ("disabled_window_text/window", s.palette_disabled_window_text, s.palette_window),
        ("disabled_text/base", s.palette_disabled_text, s.palette_base),
        ("disabled_button_text/button", s.palette_disabled_button_text, s.palette_button),
    ]
    if s.name == "dark":
        pairs.extend([
            ("search_prompt_fg/search_bg", s.search_prompt_fg, s.search_bg),
            ("live_active_fg/button", s.live_active_fg, s.palette_button),
            ("hist_plot_bar/hist_plot_bg", s.hist_plot_bar, s.hist_plot_bg),
            ("hist_plot_red/hist_plot_bg", s.hist_plot_red, s.hist_plot_bg),
            ("hist_plot_under/hist_plot_bg", s.hist_plot_under, s.hist_plot_bg),
            ("hist_plot_over/hist_plot_bg", s.hist_plot_over, s.hist_plot_bg),
        ])
    return tuple(pairs)


# ---------------------------------------------------------------------------
# Stylesheets
# ---------------------------------------------------------------------------
def window_stylesheet(spec: ThemeSpec) -> str:
    """Scoped to `MainWindow` — a rule matching `QMenu` would make Qt stop calling the
    style's `drawControl` for menu items (see `main_window.py`)."""
    return f"MainWindow {{ background-color: rgb{spec.window_bg}; }}"


# `main_window.py:142-146`, recomputed here because that module imports Qt.
_PAD_TOP = fiji_menubar.LABEL_CELL_TOP_Y
_PAD_BOTTOM = fiji_menubar.BAND_HEIGHT - fiji_menubar.LABEL_CELL_H - _PAD_TOP
_PAD_X = fiji_menubar.ITEM_PADDING_X // 2


def menubar_stylesheet(spec: ThemeSpec) -> str:
    band = f"rgb{spec.menubar_bg}"
    text = f"rgb{spec.menubar_text}"
    return (
        f"QMenuBar {{ padding: 0px; margin: 0px; spacing: 0px;"
        f" background-color: {band}; color: {text}; }}"
        f"QMenuBar::item {{ padding: {_PAD_TOP}px {_PAD_X}px {_PAD_BOTTOM}px {_PAD_X}px;"
        f" margin: 0px 0px {fiji_menubar.BORDER_HEIGHT}px 0px;"
        f" background-color: {band}; color: {text}; }}"
        f"QMenuBar::item:selected {{ background-color: rgb{spec.menubar_highlight_bg};"
        f" color: rgb{spec.menubar_highlight_text}; }}"
    )


def _hex(rgb: RGB) -> str:
    r, g, b = rgb
    return f"#{r:02x}{g:02x}{b:02x}"


def about_notice_stylesheet(spec: ThemeSpec) -> str:
    return (
        f"background-color: {_hex(spec.about_notice_bg)}; "
        f"color: {_hex(spec.about_notice_fg)}; "
        f"border-top: 1px solid {_hex(spec.about_notice_border)}; padding: 4px 6px;"
    )


# ---------------------------------------------------------------------------
# Colour resolvers (QtPainter's `color_resolver`)
# ---------------------------------------------------------------------------
def _remap(flat: dict, aa: dict | None = None):
    """`(rgb, aa) -> rgb` over lookup tables; anything unmapped passes through."""
    def resolve(rgb, antialiased):
        table = aa if (antialiased and aa is not None) else flat
        return table.get(tuple(rgb), rgb)
    return resolve


def toolbar_color_resolver(spec: ThemeSpec):
    """`None` for Light, so the toolbar pays nothing and paints identical pixels."""
    if spec.name == "light":
        return None
    # Lazily: `ij1.toolbar` reads a preference on import.
    from pyfiji.ij1 import toolbar as tb

    flat = {
        imagej.BACKGROUND: (43, 45, 48),
        tb.TB_GRAY: (58, 61, 66),
        tb.TB_BRIGHTER: (82, 86, 94),
        tb.TB_DARKER: (34, 36, 40),
        tb.TB_EVEN_DARKER: (22, 24, 27),
    }
    # Antialiased = the icons. The Dropper's white swatch is deliberately not here.
    icons = {
        tb.TB_TOOL: (225, 232, 240),
        (0, 48, 112): (155, 205, 255),          # C037, the Fiji macro tools
        tb.TB_GRAY: (58, 61, 66),
        tb.TB_TRIANGLE: (255, 145, 145),
        tb.MORE_TOOLS_COLOR: (255, 145, 145),
    }
    return _remap(flat, icons)


def progress_bar_color_resolver(spec: ThemeSpec):
    if spec.name == "light":
        return None
    from pyfiji.ij1 import progress_bar as pb

    return _remap({
        imagej.BACKGROUND: (43, 45, 48),
        pb.PB_FILL: (48, 54, 68),
        pb.PB_BEVEL_DARK: (28, 30, 34),
        pb.PB_BEVEL_LIGHT: (82, 86, 94),
        pb.PB_BAR: (100, 165, 245),
    })


def slider_icon_color_resolver(spec: ThemeSpec):
    if spec.name == "light":
        return None
    from pyfiji.ij1 import image_window as iw

    return _remap({
        iw.ICON_FILL: spec.image_window_bg,
        iw.ICON_INK_COLOR: spec.image_window_fg,
        iw.ICON_IDLE_COLOR: (155, 160, 170),
    })


def map_dialog_label_color(rgb: RGB, spec: ThemeSpec) -> RGB:
    """A macro's `Dialog.addMessage` colour, made legible on the dark dialog: near-black
    becomes the dialog's text colour and a dark hue is lightened until it reads."""
    if spec.name == "light":
        return rgb
    if max(rgb) < 40:
        return spec.dialog_text
    bg = spec.palette_window
    if contrast_ratio(rgb, bg) >= TEXT_CONTRAST:
        return rgb
    for step in range(1, 21):
        lighter = tuple(round(c + (255 - c) * step / 20) for c in rgb)
        if contrast_ratio(lighter, bg) >= TEXT_CONTRAST:
            return lighter
    return (255, 255, 255)


# ---------------------------------------------------------------------------
# Mode resolution
# ---------------------------------------------------------------------------
def normalize_theme_mode(raw: str | None, *, strict: bool = True) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip().lower()
    if not text:
        return None
    if text == "auto":
        text = "system"
    if text in THEME_MODES:
        return text
    if strict:
        raise ValueError(
            f"invalid theme {raw!r}: expected one of {', '.join(THEME_MODES)}"
        )
    return None


def _scan_prefs_file(path: Path, key: str) -> str | None:
    """The value of `key` in a `java.util.Properties` file, found without `prefs.load`."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    found = None
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "#!":
            continue
        cut = min((i for i in (line.find("="), line.find(":")) if i >= 0), default=-1)
        if cut < 0:
            continue
        if line[:cut].strip() == key:
            found = line[cut + 1:].strip()      # last one wins, as in Properties.load
    return found


def saved_theme_mode(*, load_from_disk: bool = False) -> str | None:
    """The `.fijera.theme` preference, or `None`. Never calls `prefs.load` or `prefs.get`."""
    from pyfiji.ij1 import prefs

    key = "." + PREF_KEY
    mode = normalize_theme_mode(prefs.file_value(key), strict=False)
    if mode is not None or not load_from_disk:
        return mode
    path = prefs.pyfiji_prefs_path()
    if not path.is_file():
        if prefs._pyfiji_prefs_dir_override is not None:
            return None
        from pyfiji.ij1 import system_properties

        legacy = (
            Path(
                system_properties.get_property("user.home")
                + prefs._path_sep()
                + prefs.LEGACY_PYFIJI_PREFS_FOLDER_NAME
            )
            / prefs.LEGACY_PYFIJI_PREFS_NAME
        )
        if not legacy.is_file():
            return None
        path = legacy
    return normalize_theme_mode(_scan_prefs_file(path, key), strict=False)


def configured_theme_mode(
    *,
    cli_theme: str | None = None,
    no_prefs: bool = False,
    env: Mapping[str, str] | None = None,
    default: str = DEFAULT_INTERACTIVE_MODE,
    load_from_disk: bool = False,
) -> tuple[str, str]:
    """`(mode, source)`: `--theme` > `$FIJERA_THEME` > saved preference > `default`."""
    mode = normalize_theme_mode(cli_theme)
    if mode is not None:
        return mode, "cli"
    environ = os.environ if env is None else env
    mode = normalize_theme_mode(environ.get(ENV_VAR), strict=False)
    if mode is not None:
        return mode, "env"
    if not no_prefs:
        mode = saved_theme_mode(load_from_disk=load_from_disk)
        if mode is not None:
            return mode, "prefs"
    return default, "default"


# ---------------------------------------------------------------------------
# Live application
# ---------------------------------------------------------------------------
_current_mode: str = DEFAULT_WIDGET_THEME
_current_spec: ThemeSpec = LIGHT_THEME
_subscribers: list = []
_initial_os_palette = None
_initial_style_name: str | None = None
_initial_color_scheme = None


def current_spec() -> ThemeSpec:
    return _current_spec


def current_theme() -> ThemeSpec:
    """Return the active resolved `ThemeSpec` (`LIGHT_THEME` or `DARK_THEME`)."""
    return _current_spec


def spec_for(resolved: str) -> ThemeSpec:
    """Return `LIGHT_THEME` or `DARK_THEME` for a resolved theme name."""
    if resolved not in _SPECS:
        raise ValueError(f"invalid resolved theme {resolved!r}: expected one of {', '.join(RESOLVED_THEMES)}")
    return _SPECS[resolved]


def current_mode() -> str:
    return _current_mode


def _make_ref(callback):
    if inspect.ismethod(callback):
        return weakref.WeakMethod(callback)
    return weakref.ref(callback)


def _prune() -> None:
    _subscribers[:] = [r for r in _subscribers if r() is not None]


def subscribe(callback) -> None:
    """Call `callback(spec)` on every `apply_theme`. Held weakly: a widget that subscribes
    a bound method is not kept alive by this list."""
    _prune()
    if any(r() == callback for r in _subscribers):
        return
    _subscribers.append(_make_ref(callback))


def unsubscribe(callback) -> None:
    _subscribers[:] = [r for r in _subscribers
                       if r() is not None and r() != callback]


def _snapshot_os(app) -> None:
    """Capture what the OS gave us before `apply_theme` ever mutates it."""
    global _initial_os_palette, _initial_style_name, _initial_color_scheme
    if _initial_os_palette is not None:
        return
    from PySide6.QtGui import QPalette

    _initial_os_palette = QPalette(app.palette())
    _initial_style_name = app.style().objectName()
    try:
        _initial_color_scheme = app.styleHints().colorScheme()
    except (AttributeError, RuntimeError):
        _initial_color_scheme = None


def detect_system_theme(app=None) -> str:
    """`"dark"` or `"light"`, per the OS as it was before this module touched anything."""
    if app is None:
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            return DEFAULT_WIDGET_THEME
        inst = getattr(QApplication, "instance", None)
        app = inst() if callable(inst) else None
    if app is None or not callable(getattr(app, "palette", None)):
        return DEFAULT_WIDGET_THEME
    from PySide6.QtCore import Qt

    _snapshot_os(app)
    scheme = _initial_color_scheme
    if scheme is not None and hasattr(Qt, "ColorScheme"):
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"
    from PySide6.QtGui import QPalette

    window = _initial_os_palette.color(QPalette.ColorRole.Window)
    # 0.18 is perceptual midpoint lightness (~sRGB 119), so mid-grey (~170) stays light.
    return "dark" if relative_luminance(
        (window.red(), window.green(), window.blue())) < 0.18 else "light"


def build_palette(spec: ThemeSpec):
    from PySide6.QtGui import QColor, QPalette

    R = QPalette.ColorRole
    G = QPalette.ColorGroup
    pal = QPalette()
    roles = (
        (R.Window, spec.palette_window), (R.WindowText, spec.palette_window_text),
        (R.Base, spec.palette_base), (R.AlternateBase, spec.palette_alternate_base),
        (R.Text, spec.palette_text), (R.Button, spec.palette_button),
        (R.ButtonText, spec.palette_button_text), (R.BrightText, spec.palette_bright_text),
        (R.Highlight, spec.palette_highlight),
        (R.HighlightedText, spec.palette_highlighted_text),
        (R.PlaceholderText, spec.palette_placeholder_text),
        (R.ToolTipBase, spec.palette_tooltip_base), (R.ToolTipText, spec.palette_tooltip_text),
        (R.Light, spec.palette_light), (R.Midlight, spec.palette_midlight),
        (R.Mid, spec.palette_mid), (R.Dark, spec.palette_dark),
        (R.Shadow, spec.palette_shadow), (R.Link, spec.palette_link),
        (R.LinkVisited, spec.palette_link),
    )
    for group in (G.Active, G.Inactive, G.Disabled):
        for role, rgb in roles:
            pal.setColor(group, role, QColor(*rgb))
    pal.setColor(G.Disabled, R.WindowText, QColor(*spec.palette_disabled_window_text))
    pal.setColor(G.Disabled, R.Text, QColor(*spec.palette_disabled_text))
    pal.setColor(G.Disabled, R.ButtonText, QColor(*spec.palette_disabled_button_text))
    return pal


def _set_style(app, spec: ThemeSpec, platform_name: str | None) -> None:
    current = app.style().objectName().lower()
    if spec.name == "dark" or (platform_name or sys.platform) != "win32":
        # Fusion, so a KDE/GTK dark engine cannot override our explicit palette.
        if current != "fusion":
            app.setStyle("Fusion")
    elif _initial_style_name and current != _initial_style_name.lower():
        app.setStyle(_initial_style_name)       # ADR 0001: native windowsvista metrics


def _repaint_everything(app) -> None:
    from PySide6.QtWidgets import QWidget

    for top in app.topLevelWidgets():
        try:
            top.update()
            for child in top.findChildren(QWidget):
                try:
                    child.update()
                except RuntimeError:
                    pass
        except RuntimeError:
            pass


def _initial_os_is_light() -> bool:
    if _initial_os_palette is None:
        return False
    from PySide6.QtGui import QPalette

    window = _initial_os_palette.color(QPalette.ColorRole.Window)
    return relative_luminance((window.red(), window.green(), window.blue())) >= 0.18


def _apply_app_palette(app, spec: ThemeSpec, platform_name: str | None) -> None:
    """Apply `spec`'s palette; on Light Windows whose OS palette is already Light,
    restore the native OS palette so ADR 0001 native controls stay exact."""
    plat = platform_name or sys.platform
    if spec.name == "light" and plat == "win32" and _initial_os_is_light():
        app.setPalette(_initial_os_palette)
    else:
        app.setPalette(build_palette(spec))


def apply_theme(mode: str, app=None, *, persist: bool = False,
                platform_name: str | None = None) -> ThemeSpec:
    """Make `mode` (`light`, `dark` or `system`) the live theme and tell everyone."""
    global _current_mode, _current_spec
    mode = normalize_theme_mode(mode)
    if mode is None:
        raise ValueError("theme mode is required")
    if app is None:
        try:
            from PySide6.QtWidgets import QApplication
            inst = getattr(QApplication, "instance", None)
            app = inst() if callable(inst) else None
        except ImportError:
            app = None
    if app is not None and not callable(getattr(app, "palette", None)):
        app = None
    if app is not None:
        _snapshot_os(app)
    resolved = detect_system_theme(app) if mode == "system" else mode
    spec = _SPECS[resolved]
    _current_mode, _current_spec = mode, spec
    if persist:
        from pyfiji.ij1 import prefs

        prefs.set_string(PREF_KEY, mode)

    if app is not None:
        _set_style(app, spec, platform_name)
        _apply_app_palette(app, spec, platform_name)
        try:
            from PySide6.QtCore import Qt

            app.styleHints().setColorScheme(
                Qt.ColorScheme.Dark if spec.name == "dark" else Qt.ColorScheme.Light)
        except (AttributeError, TypeError, RuntimeError):
            pass

    _prune()
    for ref in list(_subscribers):
        callback = ref()
        if callback is None:
            continue
        try:
            callback(spec)
        except Exception:           # isolate deleted C++ objects or per-widget errors
            pass
    if app is not None:
        _repaint_everything(app)
    return spec


def build_theme_context_menu(parent, *, style, font, on_select):
    """Build a fresh checkable `QMenu` of the three theme modes (never added to the bar)."""
    from PySide6.QtGui import QActionGroup
    from PySide6.QtWidgets import QMenu

    menu = QMenu(parent)
    menu.setStyle(style)
    menu.setFont(font)
    group = QActionGroup(menu)
    group.setExclusive(True)
    current = current_mode()
    for label, mode in (("Light (Classic Fiji)", "light"), ("Dark", "dark"),
                        ("Follow System", "system")):
        act = menu.addAction(label)
        act.setCheckable(True)
        act.setChecked(mode == current)
        group.addAction(act)
        act.triggered.connect(lambda _checked=False, m=mode: on_select(m))
    return menu


def reset_theme(app=None, *, clear_snapshot: bool = False) -> None:
    """Back to Light, with no subscribers' callbacks fired."""
    global _current_mode, _current_spec, _initial_os_palette, _initial_style_name, _initial_color_scheme
    _current_mode = DEFAULT_WIDGET_THEME
    _current_spec = LIGHT_THEME
    _prune()
    if app is not None:
        _set_style(app, LIGHT_THEME, None)
        _apply_app_palette(app, LIGHT_THEME, None)
        try:
            from PySide6.QtCore import Qt

            app.styleHints().setColorScheme(Qt.ColorScheme.Light)
        except (AttributeError, TypeError, RuntimeError):
            pass
    if clear_snapshot:
        _initial_os_palette = None
        _initial_style_name = None
        _initial_color_scheme = None
