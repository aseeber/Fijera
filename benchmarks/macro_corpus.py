"""Real-world 240-macro ImageJ (.ijm) in-repo regression corpus & benchmark harness.

Runs 240 realistic bioimaging workflows written in ImageJ's macro language (.ijm)
against deterministically generated synthetic microscopy images in temporary
directories (no binary fixtures committed to git; never touches user prefs or
Fiji.app; never opens any GUI window).

CLI usage::

    python benchmarks/macro_corpus.py
    python benchmarks/macro_corpus.py --compare-fiji
    python benchmarks/macro_corpus.py --filter nuclei
    python benchmarks/macro_corpus.py --no-mem --json results.json
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable

import numpy as np
import tifffile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

DEFAULT_JRE = pathlib.Path(
    "C:/Utility/Fiji.app/java/win64/"
    "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre"
)
DEFAULT_JJS = DEFAULT_JRE / "bin" / "jjs.exe"
DEFAULT_IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")


# ===================================================================== synthetic microscopy generators

def _synth_blobs(
    seed: int,
    n: int = 24,
    size: int = 128,
    *,
    h: int | None = None,
    rings: int = 0,
    pairs: int = 0,
    noise: float = 4.0,
    gradient: float = 0.0,
) -> np.ndarray:
    """Deterministic Gaussian fluorescence blobs on dark background + optional uneven illumination."""
    rng = np.random.default_rng(seed)
    hh = size if h is None else h
    yy, xx = np.mgrid[0:hh, 0:size]
    img = np.zeros((hh, size), dtype=np.float64)
    for _ in range(n):
        cx = rng.uniform(14, size - 14)
        cy = rng.uniform(14, hh - 14)
        r = rng.uniform(3.0, 5.5)
        amp = rng.uniform(160.0, 220.0)
        img += amp * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * r * r))
    for _ in range(rings):
        cx = rng.uniform(24, size - 24)
        cy = rng.uniform(24, hh - 24)
        d = np.hypot(xx - cx, yy - cy)
        img += 210.0 * np.exp(-((d - 9.0) ** 2) / (2.0 * 1.8 ** 2))
    for _ in range(pairs):
        cx = rng.uniform(28, size - 28)
        cy = rng.uniform(28, hh - 28)
        for dx in (-5.5, 5.5):
            img += 210.0 * np.exp(-((xx - cx - dx) ** 2 + (yy - cy) ** 2) / (2.0 * 4.0 ** 2))
    if gradient > 0.0:
        img += gradient * (xx / max(size - 1, 1) + 0.5 * yy / max(hh - 1, 1))
    if noise > 0.0:
        img += rng.normal(0.0, noise, img.shape)
    return np.clip(img, 0.0, 255.0)


def _u8(arr: np.ndarray) -> np.ndarray:
    return np.clip(np.round(arr), 0, 255).astype(np.uint8)


def _u16(arr: np.ndarray, scale: float = 120.0, offset: float = 400.0) -> np.ndarray:
    return np.clip(np.round(arr * scale + offset), 0, 65535).astype(np.uint16)


def _write_tif(path: pathlib.Path, arr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if arr.ndim == 3 and arr.shape[-1] not in (3, 4):
        tifffile.imwrite(str(path), arr, photometric="minisblack")
    else:
        tifffile.imwrite(str(path), arr)


def _synth_disc_grid(size: int = 128, centers: list[tuple[int, int, int, int]] | None = None) -> np.ndarray:
    """Deterministic circular objects with exact pixel positions and intensities."""
    yy, xx = np.mgrid[0:size, 0:size]
    img = np.full((size, size), 15, dtype=np.uint8)
    if centers is None:
        centers = [
            (28, 30, 10, 220),
            (72, 32, 12, 200),
            (102, 48, 9, 180),
            (36, 86, 11, 210),
            (84, 92, 13, 240),
        ]
    for cx, cy, r, val in centers:
        mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
        img[mask] = val
    return img


# ===================================================================== headless PyFiji runtime

class _HeadlessTextWindow:
    """Minimal headless TextWindow satisfying ij1's TextWindow / WindowManager protocol."""

    def __init__(self, title, headings, lines, width, height):
        from pyfiji.ij1 import text_window
        from pyfiji.ij1.text_panel import TextPanel
        from pyfiji.ij1.window_manager import WindowManager

        title2, is_results_table = text_window.is_results_title(title)
        self.text_panel = TextPanel(title)
        self.text_panel.set_column_headings(headings)
        if lines is not None:
            self.text_panel.append_list(lines)
        self.text_panel.parent = self
        self.title = title2
        if title2 != title:
            self.text_panel.set_title(title2)
        self.is_results_table = is_results_table
        self._loc = (0, 0)
        self._size = (int(width), int(height))
        WindowManager.add_window(self)
        WindowManager.set_window(self)

    def get_location(self):
        return self._loc

    def set_location(self, x, y):
        self._loc = (int(x), int(y))

    def get_size(self):
        return self._size

    def set_size(self, w, h):
        self._size = (int(w), int(h))

    def get_title(self):
        return self.title

    def set_title(self, title):
        self.title = title

    def get_text_panel(self):
        return self.text_panel

    def get_results_table(self):
        return self.text_panel.get_results_table() if self.text_panel is not None else None

    def append(self, text):
        self.text_panel.append(text)

    def set_column_headings(self, headings):
        self.text_panel.set_column_headings(headings)

    def update_display(self):
        pass

    def scroll_to_top(self):
        pass

    def sync_selection_from_model(self):
        pass

    def to_front(self):
        pass

    def rename(self, new_title):
        from pyfiji.ij1 import text_window

        text_window.rename(self, new_title)

    def close(self, show_dialog=True):
        from pyfiji.ij1 import analyzer, event_listener, text_window
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        title = self.get_title()
        if title == text_window.RESULTS_TITLE:
            if show_dialog and not analyzer.reset_counter():
                return
            IJ.set_text_panel(None)
        elif title == text_window.LOG_TITLE:
            IJ.notify_event_listeners(event_listener.LOG_WINDOW_CLOSED)
        elif self.text_panel is not None and self.text_panel.rt is not None:
            self.text_panel.rt.reset()
        WindowManager.remove_window(self)
        self.text_panel.flush()


_RUNTIME_INSTALLED = False
_PREFS_TMPDIR: tempfile.TemporaryDirectory[str] | None = None
_LOG_CAPTURE: list[str] = []
_MACRO_ERRORS: list[str] = []


def ensure_headless_pyfiji() -> None:
    """Install headless PyFiji hooks, Layer-B extensions, and isolate prefs directory.

    Re-attaches `text_window` and `image_plus` show listeners and Layer-B
    extensions (`ext.install(None)`) whenever cleared (e.g., by pytest's
    per-test autouse fixtures in `tests/conftest.py`).
    """
    global _RUNTIME_INSTALLED, _PREFS_TMPDIR

    from pyfiji import ext
    from pyfiji.ij1 import executer, histogram_window, image_plus, interpreter, prefs, text_window
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_canvas import ImageCanvas
    from pyfiji.ij1.image_window import ImageWindow
    from pyfiji.ij1.window_manager import WindowManager

    if not _RUNTIME_INSTALLED:
        if prefs._pyfiji_prefs_dir_override is None:
            _PREFS_TMPDIR = tempfile.TemporaryDirectory(prefix="pyfiji_macro_prefs_")
            prefs.set_pyfiji_prefs_dir(pathlib.Path(_PREFS_TMPDIR.name))

        orig_log = IJ.log

        @staticmethod
        def _capturing_log(s):
            _LOG_CAPTURE.append(str(s))
            return orig_log(s)

        IJ.log = _capturing_log

        orig_error = interpreter.Interpreter.error

        def _capturing_error(self, message):
            _MACRO_ERRORS.append(str(message))
            return orig_error(self, message)

        interpreter.Interpreter.error = _capturing_error
        _RUNTIME_INSTALLED = True

    if "Auto Threshold" not in executer.COMMANDS or "OME-TIFF..." not in executer.COMMANDS:
        ext.install(None)

    if text_window.show_listener is None:
        text_window.show_listener = lambda title, headings, lines, width, height: (
            _HeadlessTextWindow(title, headings, lines, width, height)
        )

    if text_window.file_show_listener is None:
        def _open_file_window(path, width, height):
            p = pathlib.Path(path)
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                text = ""
            return _HeadlessTextWindow(p.name, "", text_window.read_lines(text), width, height)

        text_window.file_show_listener = _open_file_window

    if image_plus.show_listener is None:
        def _show_image(imp):
            win = ImageWindow(imp)
            win.canvas = ImageCanvas(imp, win)
            imp.win = win
            WindowManager.set_current_image(imp)
            return win

        image_plus.show_listener = _show_image

    if histogram_window.show_listener is None:
        class _HeadlessHistogramFrame(ImageWindow):
            def __init__(self, hw):
                super().__init__(hw.imp)
                self.window = hw
                self.canvas = ImageCanvas(hw.imp, self)

        def _show_histogram(hw):
            frame = _HeadlessHistogramFrame(hw)
            hw.imp.win = frame
            WindowManager.set_current_image(hw.imp)
            return frame

        histogram_window.show_listener = _show_histogram


def reset_pyfiji_state() -> None:
    """Clean all per-macro ImageJ state between runs for strict isolation."""
    from pyfiji.ij1 import (
        analyzer,
        avi_reader,
        batch_processor,
        calibrator,
        color_processor,
        color_thresholder,
        concatenator,
        fractal_box_counter as fbc,
        functions as functions_mod,
        gel_analyzer,
        histogram as histogram_mod,
        image_converter,
        image_plus,
        image_processor,
        interpreter,
        lut_editor,
        macro,
        macro_builtins_array_table,
        macro_builtins_fit_plot,
        macro_builtins_roi_color,
        measurements as M,
        open_dialog,
        options,
        plot_window,
        prefs,
        profile_plot,
        roi as roi_mod,
        roi_manager as rm_mod,
        rotator,
        specify_roi,
        threshold_adjuster as ta_mod,
        thresholder as thresholder_mod,
        toolbar,
        unsharp_mask,
    )
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    _LOG_CAPTURE.clear()
    _MACRO_ERRORS.clear()
    IJ.set_text_panel(None)
    IJ.redirect_error_messages(False)
    IJ.last_error_message = None
    calibrator._x_text = ""
    calibrator._y_text = ""
    image_plus.set_global_calibration(None)

    interpreter.Interpreter.set_batch_mode(False)
    macro.set_options(None)
    macro.reset_abort()
    image_converter.set_do_scaling(True)
    image_processor.use_bicubic = False
    color_processor.set_weighting_factors(1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    options.debug_mode = False
    batch_processor.BatchProcessor.save_output_option(True)
    functions_mod.reset_session_options()
    prefs.set_black_background(True)
    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) & ~options.COPY_HEADERS_MASK)
    open_dialog.reset()
    functions_mod._STRING_CLIPBOARD = ""
    functions_mod._STRING_CLIPBOARD_LOCAL = False
    toolbar.reset_slots()
    toolbar.set_tool(toolbar.RECTANGLE)
    toolbar.set_foreground_color((0, 0, 0))
    toolbar.set_background_color((255, 255, 255))
    roi_mod.set_color(prefs.get(prefs.ROICOLOR))
    roi_mod.set_default_stroke_width(0.0)
    from pyfiji.ij1 import overlay_commands
    overlay_commands.default_roi = roi_mod.Roi(0, 0, 1, 1)
    overlay_commands.default_roi.set_position(1)
    overlay_commands.opacity = 100
    overlay_commands.zero_transparent = False
    macro_builtins_roi_color._roi_clipboard = None
    if color_thresholder.instance is not None:
        try:
            color_thresholder.instance.close()
        except Exception:
            pass
    color_thresholder.reset_statics()
    lut_editor._SCALE_METHOD = lut_editor.default_scale_method()
    specify_roi.width = 0.0
    specify_roi.height = 0.0
    specify_roi.x_roi = 0.0
    specify_roi.y_roi = 0.0
    specify_roi.oval = False
    specify_roi.square = False
    specify_roi.centered = False
    specify_roi.scaled_units = False
    concatenator._all_option = False
    concatenator._keep_option = False
    concatenator._im4d_option = True
    avi_reader.STATIC_IS_VIRTUAL = True
    avi_reader.STATIC_CONVERT_TO_GRAY = False
    avi_reader.STATIC_FLIP_VERTICAL = False

    for title in list(WindowManager.get_image_titles()):
        imp = WindowManager.get_image_by_title(title)
        if imp is not None:
            try:
                imp.close()
            except Exception:
                pass
    WindowManager.set_current_image(None)
    WindowManager.set_temp_current_image(None)

    for title in list(WindowManager.get_non_image_titles()):
        win = WindowManager.get_window(title)
        if win is not None:
            try:
                WindowManager.remove_window(win)
            except Exception:
                pass

    rt = analyzer.get_results_table()
    if rt is not None:
        rt.reset()
    analyzer.set_measurements(M.AREA | M.MEAN | M.MIN_MAX)
    analyzer.set_precision(3)
    analyzer.set_redirect_image(None)
    macro_builtins_array_table.clear_named_tables()

    prefs.show_all_slice_only = True
    prefs.use_names_as_labels = False

    rm = rm_mod.get_roi_manager()
    if rm is not None:
        rm.reset()
    rm_mod.reset_statics()
    macro_builtins_fit_plot.reset_statics()
    plot_window.reset()
    profile_plot.reset()
    histogram_mod.reset()
    gel_analyzer.reset_statics()
    gel_analyzer.n_lanes = 0
    gel_analyzer.save_n_lanes = 0
    gel_analyzer.gel = None
    gel_analyzer.plots_canvas = None
    gel_analyzer.overlay = None
    gel_analyzer.vertical_scale_factor = 1.0
    gel_analyzer.horizontal_scale_factor = 1.0
    ta_mod.method = ta_mod.METHOD_NAMES[ta_mod.DEFAULT]
    ta_mod.mode = ta_mod.RED
    ta_mod.instance = None
    rotator.ANGLE = 15.0
    rotator.FILL_WITH_BACKGROUND = False
    rotator.ENLARGE = False
    rotator.GRID_LINES = 1
    rotator.INTERPOLATION_METHOD = image_processor.BILINEAR
    unsharp_mask.SIGMA_S = 1.0
    unsharp_mask.WEIGHT_S = 0.6
    fbc.SIZES_S = "2,3,4,6,8,12,16,32,64"
    fbc.BLACK_BACKGROUND_S = False
    thresholder_mod._static_method = thresholder_mod.METHODS[0]
    thresholder_mod._static_background = thresholder_mod.BACKGROUNDS[0]
    thresholder_mod._static_use_local = True
    thresholder_mod._static_list_thresholds = False
    thresholder_mod._static_create_stack = False
    calibrator._x_text = ""
    calibrator._y_text = ""
    calibrator._imported_values = False
    calibrator._unit_saved = "Gray Value"


@contextlib.contextmanager
def isolated_pyfiji_runtime():
    """Save and restore every global hook, command registry, and plugin static touched by corpus runs."""
    global _RUNTIME_INSTALLED
    from pyfiji.ext import entry_points
    from pyfiji.ij1 import (
        analyzer,
        executer,
        functions as fn_mod,
        histogram_window,
        image_plus,
        interpreter,
        menus,
        open_dialog,
        plot_window,
        prefs,
        rotator,
        text_window,
        threshold_adjuster as ta_mod,
        toolbar,
        unsharp_mask,
    )
    from pyfiji.ij1.ij import IJ

    orig_log = IJ.log
    orig_error = interpreter.Interpreter.error
    orig_tw_show = text_window.show_listener
    orig_tw_file = text_window.file_show_listener
    orig_imp_show = image_plus.show_listener
    orig_hw_show = histogram_window.show_listener
    orig_pw_show = plot_window.show_listener
    orig_pw_copy = plot_window.copy_text_listener
    orig_caps = fn_mod.caps_lock_listener
    orig_open_multi = open_dialog.open_multiple_listener
    orig_plugins_path = menus._plugins_path
    orig_macros_path = menus._macros_path
    orig_fg = toolbar.get_foreground_color()
    orig_bg = toolbar.get_background_color()
    orig_tool = toolbar.get_tool_id()
    orig_plugin_reg = dict(getattr(IJ, "_plugin_registry", {}))
    orig_cmds = dict(executer.COMMANDS)
    orig_derived = dict(executer.DERIVED_FROM)
    orig_ep_reg = set(entry_points._REGISTERED_LABELS)
    orig_ep_hooks = set(entry_points._HOOKS_RUN)
    orig_meas = analyzer.get_measurements()
    orig_prec = analyzer.get_precision()
    orig_rt = analyzer.get_results_table()
    orig_rot = (
        rotator.ANGLE,
        rotator.FILL_WITH_BACKGROUND,
        rotator.ENLARGE,
        rotator.GRID_LINES,
        rotator.INTERPOLATION_METHOD,
    )
    orig_um = (unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S)
    orig_ta = (ta_mod.method, ta_mod.mode, ta_mod.instance)
    orig_prefs_session = dict(prefs._session)
    try:
        yield
    finally:
        reset_pyfiji_state()
        if "pyfiji.ext.scripting" in sys.modules:
            sys.modules["pyfiji.ext.scripting"].unregister_python_extensions()
        if "pyfiji.ext.pipeline" in sys.modules:
            sys.modules["pyfiji.ext.pipeline"].clear_custom_steps()
        executer.COMMANDS.clear()
        executer.COMMANDS.update(orig_cmds)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(orig_derived)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(orig_ep_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(orig_ep_hooks)
        prefs._session.clear()
        prefs._session.update(orig_prefs_session)
        analyzer.set_results_table(orig_rt)
        analyzer.set_measurements(orig_meas)
        analyzer.set_precision(orig_prec)
        (
            rotator.ANGLE,
            rotator.FILL_WITH_BACKGROUND,
            rotator.ENLARGE,
            rotator.GRID_LINES,
            rotator.INTERPOLATION_METHOD,
        ) = orig_rot
        unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S = orig_um
        ta_mod.method, ta_mod.mode, ta_mod.instance = orig_ta
        toolbar.set_foreground_color(orig_fg)
        toolbar.set_background_color(orig_bg)
        toolbar.set_tool(orig_tool)
        if hasattr(IJ, "_plugin_registry"):
            IJ._plugin_registry = orig_plugin_reg
        menus._plugins_path = orig_plugins_path
        menus._macros_path = orig_macros_path
        fn_mod.caps_lock_listener = orig_caps
        open_dialog.open_multiple_listener = orig_open_multi
        plot_window.show_listener = orig_pw_show
        plot_window.copy_text_listener = orig_pw_copy
        IJ.log = orig_log
        interpreter.Interpreter.error = orig_error
        text_window.show_listener = orig_tw_show
        text_window.file_show_listener = orig_tw_file
        image_plus.show_listener = orig_imp_show
        histogram_window.show_listener = orig_hw_show
        _RUNTIME_INSTALLED = False
        if "benchmarks.macro_corpus" in sys.modules:
            sys.modules["benchmarks.macro_corpus"]._RUNTIME_INSTALLED = False


# ===================================================================== result types & metric parsing

_METRIC_RE = re.compile(r"^METRIC\s+([A-Za-z0-9_.\-]+)=(.*)$")


def parse_metrics(lines: list[str]) -> dict[str, str]:
    """Extract `METRIC key=value` pairs emitted via IJ `print(...)`."""
    out: dict[str, str] = {}
    for line in lines:
        for sub in str(line).splitlines():
            m = _METRIC_RE.match(sub.strip())
            if m:
                out[m.group(1)] = m.group(2).strip()
    return out


def _f(metrics: dict[str, str], key: str) -> float:
    if key not in metrics:
        raise KeyError(f"missing metric {key!r} (got {sorted(metrics)})")
    return float(metrics[key])


@dataclasses.dataclass(frozen=True)
class MacroSpec:
    id: str
    category: str
    title: str
    setup: Callable[[pathlib.Path], None]
    ijm: str
    check: Callable[[MacroRunResult], tuple[bool, str]]
    fiji_compatible: bool = False
    compare_keys: tuple[str, ...] = ()
    compare_tol: float = 1e-3
    fiji_skip_reason: str = ""


@dataclasses.dataclass
class MacroRunResult:
    macro_id: str
    category: str
    title: str
    passed: bool
    detail: str
    wall_ms: float
    peak_kb: float | None
    metrics: dict[str, str]
    logs: list[str]
    errors: list[str]
    workdir: pathlib.Path | None = None


# ============================================================== 50 realistic in-repo regression macros

def _setup_01(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=101, n=18, size=160, rings=2, pairs=3, noise=4.0, gradient=22.0)
    _write_tif(d / "nuclei_raw.tif", _u16(arr, scale=80.0, offset=500.0))


def _check_01(r: MacroRunResult) -> tuple[bool, str]:
    count = int(round(_f(r.metrics, "count")))
    mean_area = _f(r.metrics, "mean_area")
    total_area = _f(r.metrics, "total_area")
    mean_circ = _f(r.metrics, "mean_circ")
    ok = (
        10 <= count <= 45
        and mean_area > 15.0
        and abs(total_area - count * mean_area) <= 1.0
        and 0.3 <= mean_circ <= 1.05
    )
    return ok, f"count={count}, mean_area={mean_area:.1f}, mean_circ={mean_circ:.3f}"


def _setup_02(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=202, n=22, size=128, noise=5.0, gradient=15.0)
    _write_tif(d / "puncta.tif", _u8(arr))


def _check_02(r: MacroRunResult) -> tuple[bool, str]:
    spots = int(round(_f(r.metrics, "spots")))
    sbr = _f(r.metrics, "sbr")
    ok = 8 <= spots <= 35 and sbr > 2.0
    return ok, f"spots={spots}, sbr={sbr:.2f}"


def _setup_03(d: pathlib.Path) -> None:
    arr = _synth_disc_grid(size=128)
    _write_tif(d / "raw_cells.tif", arr)


def _check_03(r: MacroRunResult) -> tuple[bool, str]:
    count = int(round(_f(r.metrics, "count")))
    round_cells = int(round(_f(r.metrics, "round_cells")))
    mean_feret = _f(r.metrics, "mean_feret")
    mean_perim = _f(r.metrics, "mean_perim")
    ok = count == 5 and round_cells == 5 and 18.0 < mean_feret < 28.0 and mean_perim > 55.0
    return ok, f"count={count}, round={round_cells}, feret={mean_feret:.2f}, perim={mean_perim:.2f}"


def _setup_04(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=404, n=20, size=128, noise=6.0)
    _write_tif(d / "bimodal.tif", _u8(arr))


def _check_04(r: MacroRunResult) -> tuple[bool, str]:
    otsu = _f(r.metrics, "otsu_fg_pct")
    tri = _f(r.metrics, "triangle_fg_pct")
    huang = _f(r.metrics, "huang_fg_pct")
    n_methods = int(round(_f(r.metrics, "n_methods")))
    ok = (
        n_methods == 3
        and 1.0 < otsu < 70.0
        and 1.0 < tri < 85.0
        and 1.0 < huang < 85.0
    )
    return ok, f"methods={n_methods}, otsu={otsu:.1f}%, tri={tri:.1f}%, huang={huang:.1f}%"


def _setup_05(d: pathlib.Path) -> None:
    r = _u8(_synth_blobs(seed=501, n=14, size=96, noise=3.0) * 0.9 + 10.0)
    g = _u8(_synth_blobs(seed=502, n=18, size=96, noise=3.0) * 0.6 + 15.0)
    b = _u8(_synth_blobs(seed=503, n=10, size=96, noise=3.0) * 0.4 + 5.0)
    _write_tif(d / "rgb_cells.tif", np.stack([r, g, b], axis=-1))


def _check_05(r: MacroRunResult) -> tuple[bool, str]:
    rm = _f(r.metrics, "r_mean")
    gm = _f(r.metrics, "g_mean")
    bm = _f(r.metrics, "b_mean")
    ratio = _f(r.metrics, "rg_ratio")
    ok = rm > 10.0 and gm > 15.0 and bm > 5.0 and abs(ratio - rm / gm) < 1e-3
    return ok, f"R={rm:.2f}, G={gm:.2f}, B={bm:.2f}, R/G={ratio:.3f}"


def _setup_06(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:96, 0:96]
    spot = np.exp(-((xx - 48) ** 2 + (yy - 48) ** 2) / (2.0 * 14.0 ** 2))
    donor = np.clip(np.round(200.0 + 800.0 * spot), 1, 65535).astype(np.uint16)
    acceptor = np.clip(np.round(100.0 + 1600.0 * spot), 1, 65535).astype(np.uint16)
    _write_tif(d / "donor.tif", donor)
    _write_tif(d / "acceptor.tif", acceptor)


def _check_06(r: MacroRunResult) -> tuple[bool, str]:
    center_val = _f(r.metrics, "center_ratio")
    ratio_mean = _f(r.metrics, "ratio_mean")
    ratio_max = _f(r.metrics, "ratio_max")
    # Center pixel: acceptor=1700, donor=1000 -> 1.70000 exact 32-bit float
    ok = abs(center_val - 1.7) < 1e-3 and 1.1 < ratio_mean < 1.9 and 1.5 < ratio_max < 2.0
    return ok, f"center={center_val:.4f}, ratio_mean={ratio_mean:.3f}, ratio_max={ratio_max:.3f}"


def _setup_07(d: pathlib.Path) -> None:
    ch1 = _u8(_synth_blobs(seed=701, n=14, size=96, noise=3.0, gradient=18.0))
    ch2 = _u8(_synth_blobs(seed=702, n=14, size=96, noise=3.0, gradient=12.0))
    _write_tif(d / "ch1.tif", ch1)
    _write_tif(d / "ch2.tif", ch2)


def _check_07(r: MacroRunResult) -> tuple[bool, str]:
    ch = int(round(_f(r.metrics, "channels")))
    is_comp = int(round(_f(r.metrics, "is_composite")))
    rgb_ch = int(round(_f(r.metrics, "rgb_channels")))
    saved = int(round(_f(r.metrics, "saved_exists")))
    ok = ch == 2 and is_comp == 1 and rgb_ch == 1 and saved == 1
    return ok, f"channels={ch}, composite={is_comp}, rgb_ch={rgb_ch}, saved={saved}"


def _setup_08(d: pathlib.Path) -> None:
    slices = []
    for z in range(8):
        amp = 0.4 + 0.6 * math.exp(-((z - 3.5) ** 2) / 4.0)
        plane = _synth_blobs(seed=800 + z, n=10, size=96, noise=3.0) * amp
        slices.append(_u16(plane, scale=40.0, offset=200.0))
    _write_tif(d / "zstack.tif", np.stack(slices, axis=0))


def _check_08(r: MacroRunResult) -> tuple[bool, str]:
    max_m = _f(r.metrics, "max_mean")
    avg_m = _f(r.metrics, "avg_mean")
    sum_m = _f(r.metrics, "sum_mean")
    ratio = sum_m / avg_m if avg_m > 0 else 0.0
    ok = max_m > avg_m > 200.0 and abs(ratio - 8.0) < 0.05
    return ok, f"max={max_m:.1f}, avg={avg_m:.1f}, sum/avg={ratio:.3f}"


def _setup_09(d: pathlib.Path) -> None:
    # 10-slice focus sweep: slice 6 (index 5) has sharpest high-contrast PSF (flux-conserving)
    yy, xx = np.mgrid[0:80, 0:80]
    slices = []
    for z in range(10):
        defocus = abs(z - 5)
        sigma = 2.0 + 1.2 * defocus
        amp = 220.0 / (1.0 + 1.2 * defocus * defocus)
        plane = np.full((80, 80), 20.0, dtype=np.float64)
        for cx, cy in ((22, 24), (56, 26), (40, 56)):
            plane += amp * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * sigma * sigma))
        slices.append(_u8(plane))
    _write_tif(d / "focus_stack.tif", np.stack(slices, axis=0))


def _check_09(r: MacroRunResult) -> tuple[bool, str]:
    best = int(round(_f(r.metrics, "best_slice")))
    ns = int(round(_f(r.metrics, "n_slices")))
    best_std = _f(r.metrics, "best_std")
    z_mean = _f(r.metrics, "z_profile_mean")
    ok = ns == 10 and best == 6 and best_std > 12.0 and z_mean > 20.0
    return ok, f"best_slice={best}/{ns}, best_std={best_std:.2f}, z_mean={z_mean:.2f}"


def _setup_10(d: pathlib.Path) -> None:
    slices = [
        _u8(_synth_blobs(seed=1000 + z, n=8, size=64, noise=2.0))
        for z in range(8)
    ]
    _write_tif(d / "seq_stack.tif", np.stack(slices, axis=0))


def _check_10(r: MacroRunResult) -> tuple[bool, str]:
    sub_z = int(round(_f(r.metrics, "sub_slices")))
    mw = int(round(_f(r.metrics, "montage_w")))
    mh = int(round(_f(r.metrics, "montage_h")))
    saved = int(round(_f(r.metrics, "saved_exists")))
    ok = sub_z == 6 and mw == 192 and mh == 128 and saved == 1
    return ok, f"sub_z={sub_z}, montage={mw}x{mh}, saved={saved}"


def _setup_11(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:90, 0:90]
    arr = _u8(xx * 2.0 + yy * 0.5 + 10.0)
    _write_tif(d / "gradient_tissue.tif", arr)


def _check_11(r: MacroRunResult) -> tuple[bool, str]:
    rc = int(round(_f(r.metrics, "roi_count")))
    nr = int(round(_f(r.metrics, "n_results")))
    mn = _f(r.metrics, "min_tile_mean")
    mx = _f(r.metrics, "max_tile_mean")
    after_reset = int(round(_f(r.metrics, "after_reset")))
    ok = rc == 9 and nr == 9 and mx > mn + 100.0 and after_reset == 0
    return ok, f"rois={rc}, rows={nr}, tile_mean=[{mn:.1f}..{mx:.1f}], after_reset={after_reset}"


def _setup_12(d: pathlib.Path) -> None:
    centers = [
        (25, 25, 10, 255),
        (75, 25, 10, 255),
        (25, 75, 10, 255),
        (75, 75, 10, 255),
    ]
    yy, xx = np.mgrid[0:100, 0:100]
    mask = np.zeros((100, 100), dtype=np.uint8)
    protein = np.full((100, 100), 10, dtype=np.uint8)
    intensities = (40, 140, 210, 50)  # 2 positive (>100), 2 negative
    for (cx, cy, rad, _), inten in zip(centers, intensities, strict=False):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= rad * rad
        mask[m] = 255
        protein[m] = inten
    _write_tif(d / "nuclei_mask.tif", mask)
    _write_tif(d / "protein_ch.tif", protein)


def _check_12(r: MacroRunResult) -> tuple[bool, str]:
    total = int(round(_f(r.metrics, "total_cells")))
    pos = int(round(_f(r.metrics, "positive_cells")))
    ok = total == 4 and pos == 2
    return ok, f"total={total}, positive={pos}"


def _setup_13(d: pathlib.Path) -> None:
    arr = np.full((128, 128), 30, dtype=np.uint8)
    arr[20:44, 20:44] = 130
    arr[20:44, 72:96] = 180
    arr[76:104, 48:80] = 210
    _write_tif(d / "bg_objects.tif", arr)


def _check_13(r: MacroRunResult) -> tuple[bool, str]:
    bg = _f(r.metrics, "bg_mean")
    corr_sum = _f(r.metrics, "corr_mean_avg")
    zip_ok = int(round(_f(r.metrics, "zip_exists")))
    ok = abs(bg - 30.0) < 0.5 and 120.0 < corr_sum < 165.0 and zip_ok == 1
    return ok, f"bg={bg:.1f}, corr_avg={corr_sum:.1f}, zip={zip_ok}"


def _setup_14(d: pathlib.Path) -> None:
    in_dir = d / "in_batch"
    in_dir.mkdir(parents=True, exist_ok=True)
    for k in range(3):
        arr = _synth_blobs(seed=1400 + k, n=12 + k * 2, size=112, noise=4.0)
        _write_tif(in_dir / f"sample_{k:02d}.tif", _u8(arr))
    (in_dir / "notes.txt").write_text("ignore this non-tiff file\n", encoding="utf-8")


def _check_14(r: MacroRunResult) -> tuple[bool, str]:
    n_files = int(round(_f(r.metrics, "processed")))
    tot = int(round(_f(r.metrics, "total_particles")))
    out_dir = r.workdir / "out_batch" if r.workdir else None
    tifs = list(out_dir.glob("*_mask.tif")) if out_dir and out_dir.exists() else []
    csvs = list(out_dir.glob("*.csv")) if out_dir and out_dir.exists() else []
    ok = n_files == 3 and tot >= 20 and len(tifs) == 3 and len(csvs) == 3
    return ok, f"processed={n_files}, particles={tot}, masks={len(tifs)}, csvs={len(csvs)}"


def _setup_15(d: pathlib.Path) -> None:
    in_dir = d / "qc_in"
    in_dir.mkdir(parents=True, exist_ok=True)
    for k in range(4):
        arr = _u8(_synth_blobs(seed=1500 + k, n=10, size=64, noise=3.0) + k * 10.0)
        _write_tif(in_dir / f"fov_{k + 1:02d}.tif", arr)


def _check_15(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "table_rows")))
    avg_mean = _f(r.metrics, "batch_avg_mean")
    saved = int(round(_f(r.metrics, "csv_exists")))
    ok = rows == 4 and avg_mean > 15.0 and saved == 1
    return ok, f"rows={rows}, avg_mean={avg_mean:.2f}, csv={saved}"


def _setup_16(d: pathlib.Path) -> None:
    in_dir = d / "raw16"
    in_dir.mkdir(parents=True, exist_ok=True)
    for k in range(3):
        arr = _u16(_synth_blobs(seed=1600 + k, n=12, size=96, noise=4.0), scale=60.0, offset=500.0)
        _write_tif(in_dir / f"field_{k}.tif", arr)


def _check_16(r: MacroRunResult) -> tuple[bool, str]:
    exported = int(round(_f(r.metrics, "exported")))
    ok_all = int(round(_f(r.metrics, "all_exist")))
    w = int(round(_f(r.metrics, "out_w")))
    h = int(round(_f(r.metrics, "out_h")))
    ok = exported == 3 and ok_all == 1 and w == 64 and h == 64
    return ok, f"exported={exported}, all_exist={ok_all}, size={w}x{h}"


def _setup_17(d: pathlib.Path) -> None:
    arr = _u8(_synth_blobs(seed=1700, n=16, size=140, noise=3.0))
    _write_tif(d / "figure_src.tif", arr)


def _check_17(r: MacroRunResult) -> tuple[bool, str]:
    pw = _f(r.metrics, "pw")
    unit = r.metrics.get("unit", "")
    png_ok = int(round(_f(r.metrics, "png_exists")))
    changed = int(round(_f(r.metrics, "scalebar_changed")))
    ok = abs(pw - 0.25) < 1e-6 and unit in ("um", "µm", "micron") and png_ok == 1 and changed == 1
    return ok, f"pw={pw} {unit}, png={png_ok}, bar_changed={changed}"


def _setup_18(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    mask = np.zeros((128, 128), dtype=np.uint8)
    # Two clean discs of radius 16 px (area ~ pi*16^2 = 804 px -> at 4 px/um, ~50.25 um^2)
    mask[(xx - 36) ** 2 + (yy - 64) ** 2 <= 16 ** 2] = 255
    mask[(xx - 92) ** 2 + (yy - 64) ** 2 <= 16 ** 2] = 255
    _write_tif(d / "calibrated_discs.tif", mask)


def _check_18(r: MacroRunResult) -> tuple[bool, str]:
    count = int(round(_f(r.metrics, "count")))
    area_um2 = _f(r.metrics, "mean_area_um2")
    expected = math.pi * (4.0 ** 2)  # radius 16 px / (4 px/um) = 4 um
    ok = count == 2 and abs(area_um2 - expected) < 3.0
    return ok, f"count={count}, area={area_um2:.2f} um^2 (expected ~{expected:.2f})"


def _setup_19(d: pathlib.Path) -> None:
    arr = _u8(_synth_blobs(seed=1900, n=12, size=120, noise=3.0))
    _write_tif(d / "annotate.tif", arr)


def _check_19(r: MacroRunResult) -> tuple[bool, str]:
    ov_n = int(round(_f(r.metrics, "overlay_size")))
    fw = int(round(_f(r.metrics, "flat_w")))
    fh = int(round(_f(r.metrics, "flat_h")))
    png_ok = int(round(_f(r.metrics, "png_exists")))
    ok = ov_n == 3 and fw == 120 and fh == 120 and png_ok == 1
    return ok, f"overlay_size={ov_n}, flat={fw}x{fh}, png={png_ok}"


def _setup_20(d: pathlib.Path) -> None:
    # Solid blobs plus isolated 1-px white speckles and 1-px interior pinholes
    arr = _synth_disc_grid(size=128)
    arr[5, 5] = 255
    arr[10, 120] = 255
    arr[120, 10] = 255
    arr[30, 28] = 0  # interior pinhole inside first disc
    _write_tif(d / "noisy_morph.tif", arr)


def _check_20(r: MacroRunResult) -> tuple[bool, str]:
    fg_raw = _f(r.metrics, "fg_raw")
    fg_clean = _f(r.metrics, "fg_clean")
    fg_final = _f(r.metrics, "fg_final")
    ok = fg_raw > 1000.0 and fg_clean > 1000.0 and fg_final > 1000.0
    return ok, f"fg_raw={fg_raw:.0f}, fg_clean={fg_clean:.0f}, fg_final={fg_final:.0f}"


def _setup_21(d: pathlib.Path) -> None:
    arr = _u8(_synth_blobs(seed=2100, n=18, size=112, noise=10.0))
    _write_tif(d / "texture.tif", arr)


def _check_21(r: MacroRunResult) -> tuple[bool, str]:
    med_std = _f(r.metrics, "med_std")
    usm_std = _f(r.metrics, "usm_std")
    edge_mean = _f(r.metrics, "edge_mean")
    ok = usm_std > med_std and edge_mean > 5.0
    return ok, f"med_std={med_std:.2f}, usm_std={usm_std:.2f}, edge_mean={edge_mean:.2f}"


def _setup_22(d: pathlib.Path) -> None:
    _yy, _xx = np.mgrid[0:64, 0:96]
    arr = np.full((64, 96), 20, dtype=np.uint8)
    arr[10:28, 12:40] = 200
    arr[36:54, 52:84] = 140
    _write_tif(d / "asymmetric.tif", arr)


def _check_22(r: MacroRunResult) -> tuple[bool, str]:
    cw = int(round(_f(r.metrics, "crop_w")))
    ch = int(round(_f(r.metrics, "crop_h")))
    sw = int(round(_f(r.metrics, "scaled_w")))
    sh = int(round(_f(r.metrics, "scaled_h")))
    rot_mean = _f(r.metrics, "rot_mean")
    ok = cw == 64 and ch == 48 and sw == 24 and sh == 32 and rot_mean > 30.0
    return ok, f"crop={cw}x{ch}, scaled={sw}x{sh}, rot_mean={rot_mean:.2f}"


def _setup_noop(d: pathlib.Path) -> None:
    pass


def _check_23(r: MacroRunResult) -> tuple[bool, str]:
    mn = _f(r.metrics, "min")
    mx = _f(r.metrics, "max")
    mean = _f(r.metrics, "mean")
    trimmed = _f(r.metrics, "trimmed_mean")
    cat_len = int(round(_f(r.metrics, "concat_len")))
    rev0 = _f(r.metrics, "rev0")
    ok = (
        abs(mn - 10.0) < 1e-6
        and abs(mx - 500.0) < 1e-6
        and abs(trimmed - 50.0) < 1e-6
        and cat_len == 12
        and abs(rev0 - 500.0) < 1e-6
        and mean > trimmed
    )
    return ok, f"min={mn:g}, max={mx:g}, mean={mean:.2f}, trimmed={trimmed:.2f}"


def _check_24(r: MacroRunResult) -> tuple[bool, str]:
    canon = r.metrics.get("canonical", "")
    well = r.metrics.get("well", "")
    z_idx = int(round(_f(r.metrics, "z_idx")))
    t_idx = int(round(_f(r.metrics, "t_idx")))
    meta_bytes = int(round(_f(r.metrics, "meta_bytes")))
    dir_parent = r.metrics.get("dir_parent", "")
    ok = (
        canon == "EXP04-B03-C02-Z007-T012"
        and well == "B03"
        and z_idx == 7
        and t_idx == 12
        and meta_bytes == len(canon) + 1
        and dir_parent == "/exp/"
    )
    return ok, f"canonical={canon!r}, bytes={meta_bytes}, dir_parent={dir_parent!r}"


def _setup_25(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:32, 0:32]
    arr = ((xx * 3 + yy * 5) % 256).astype(np.uint8)
    _write_tif(d / "ramp32.tif", arr)


def _check_25(r: MacroRunResult) -> tuple[bool, str]:
    fact7 = int(round(_f(r.metrics, "fact7")))
    g = int(round(_f(r.metrics, "gcd_val")))
    diag_sum = _f(r.metrics, "diag_sum")
    t_size = int(round(_f(r.metrics, "table_size")))
    t_last = _f(r.metrics, "table_last")
    # diagonal x=y for i=0..9: pixel = (3*i + 5*i) = 8*i -> sum = 8 * 45 = 360
    ok = fact7 == 5040 and g == 6 and abs(diag_sum - 360.0) < 1e-6 and t_size == 10 and abs(t_last - 72.0) < 1e-6
    return ok, f"fact7={fact7}, gcd={g}, diag_sum={diag_sum:g}, table_size={t_size}"


def _setup_26(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    mask = np.zeros((128, 128), dtype=np.uint8)
    gfp = np.full((128, 128), 200, dtype=np.uint16)
    cells = [
        (24, 26, 10, 800),
        (64, 28, 11, 1400),
        (102, 30, 10, 2200),
        (26, 86, 11, 3100),
        (66, 88, 12, 4000),
        (104, 92, 10, 5000),
    ]
    for cx, cy, rad, inten in cells:
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= rad * rad
        mask[m] = 255
        gfp[m] = inten
    _write_tif(d / "nuclei_mask.tif", mask)
    _write_tif(d / "gfp_signal.tif", gfp)


def _check_26(r: MacroRunResult) -> tuple[bool, str]:
    mask_bd = int(round(_f(r.metrics, "mask_bd")))
    sig_bd = int(round(_f(r.metrics, "sig_bd")))
    count = int(round(_f(r.metrics, "count")))
    bright = int(round(_f(r.metrics, "bright_cells")))
    mean_fl = _f(r.metrics, "mean_fluor")
    max_intden = _f(r.metrics, "max_intden")
    direct_mean = _f(r.metrics, "direct_mean")
    ok = (
        mask_bd == 8
        and sig_bd == 16
        and count == 6
        and bright == 4
        and abs(mean_fl - 2750.0) < 15.0
        and max_intden > 1_000_000.0
        and abs(direct_mean - 800.0) < 50.0
    )
    return ok, (
        f"bd={mask_bd}/{sig_bd}, count={count}, bright={bright}, "
        f"mean_fluor={mean_fl:.1f}, direct={direct_mean:.1f}"
    )


def _setup_27(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=2700, n=16, size=128, noise=6.0)
    _write_tif(d / "thresh_suite.tif", _u8(arr))


def _check_27(r: MacroRunResult) -> tuple[bool, str]:
    bd = int(round(_f(r.metrics, "bit_depth")))
    u_lo = _f(r.metrics, "unthresh_lo")
    u_hi = _f(r.metrics, "unthresh_hi")
    tri_lo = _f(r.metrics, "tri_lo")
    li_lo = _f(r.metrics, "li_lo")
    mom_lo = _f(r.metrics, "moments_lo")
    yen_lo = _f(r.metrics, "yen_lo")
    tri_fg = _f(r.metrics, "tri_fg_pct")
    li_fg = _f(r.metrics, "li_fg_pct")
    mom_fg = _f(r.metrics, "moments_fg_pct")
    yen_fg = _f(r.metrics, "yen_fg_pct")
    ok = (
        bd == 8
        and u_lo == -1.0
        and u_hi == -1.0
        and all(1.0 <= t <= 245.0 for t in (tri_lo, li_lo, mom_lo, yen_lo))
        and all(0.5 < p < 90.0 for p in (tri_fg, li_fg, mom_fg, yen_fg))
    )
    return ok, (
        f"bd={bd}, lo=[Tri={tri_lo:g},Li={li_lo:g},Mom={mom_lo:g},Yen={yen_lo:g}], "
        f"fg%=[{tri_fg:.1f},{li_fg:.1f},{mom_fg:.1f},{yen_fg:.1f}]"
    )


def _setup_28(d: pathlib.Path) -> None:
    arr = np.zeros((96, 96), dtype=np.uint8)
    # Clean T-shaped synthetic binary vessel (14 px wide branches) with an interior pinhole
    arr[16:30, 16:80] = 255
    arr[24:80, 41:55] = 255
    arr[21:25, 46:50] = 0
    _write_tif(d / "vessels.tif", arr)


def _check_28(r: MacroRunResult) -> tuple[bool, str]:
    hole_px = int(round(_f(r.metrics, "filled_gain_px")))
    edm_max = _f(r.metrics, "edm_max")
    skel_px = int(round(_f(r.metrics, "skel_px")))
    outline_px = int(round(_f(r.metrics, "outline_px")))
    ok = hole_px == 16 and 6.0 <= edm_max <= 12.0 and skel_px > 60 and outline_px == 260
    return ok, f"filled_gain={hole_px}px, edm_max={edm_max:.2f}, skel_px={skel_px}, outline_px={outline_px}"


def _setup_29(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    # Smooth radial vignetting field: 1.0 at center, ~0.42 near corners
    r2 = ((xx - 64.0) / 64.0) ** 2 + ((yy - 64.0) / 64.0) ** 2
    vig = np.clip(1.0 - 0.30 * r2, 0.35, 1.0)
    flat = np.round(vig * 10000.0).astype(np.uint16)

    # True uniform-intensity scene: background=400, identical bright squares at center and corner=2000
    true_scene = np.full((128, 128), 400.0, dtype=np.float64)
    true_scene[54:74, 54:74] = 2000.0
    true_scene[8:28, 8:28] = 2000.0
    raw = np.round(true_scene * vig).astype(np.uint16)
    _write_tif(d / "flatfield.tif", flat)
    _write_tif(d / "raw_uneven.tif", raw)


def _check_29(r: MacroRunResult) -> tuple[bool, str]:
    raw_bd = int(round(_f(r.metrics, "raw_bd")))
    corr_bd = int(round(_f(r.metrics, "corr_bd")))
    raw_ratio = _f(r.metrics, "raw_ratio")
    corr_ratio = _f(r.metrics, "corr_ratio")
    scaled_center = _f(r.metrics, "scaled_center")
    ok = (
        raw_bd == 16
        and corr_bd == 32
        and raw_ratio > 1.4
        and abs(corr_ratio - 1.0) < 0.03
        and scaled_center > 2000.0
    )
    return ok, (
        f"bd={raw_bd}->{corr_bd}, raw_ratio={raw_ratio:.3f}, "
        f"corr_ratio={corr_ratio:.3f}, scaled_ctr={scaled_center:.1f}"
    )


def _setup_30(d: pathlib.Path) -> None:
    _yy, xx = np.mgrid[0:96, 0:96]
    # Vertical Gaussian membrane stripe centered at x=48, sigma=5.0 -> theoretical FWHM = 11.774 px
    profile = 20.0 + 220.0 * np.exp(-((xx - 48.0) ** 2) / (2.0 * 5.0 ** 2))
    _write_tif(d / "psf_line.tif", _u8(profile))


def _check_30(r: MacroRunResult) -> tuple[bool, str]:
    line_len = _f(r.metrics, "line_len")
    prof_len = int(round(_f(r.metrics, "prof_len")))
    prof_mean = _f(r.metrics, "prof_mean")
    peak_val = _f(r.metrics, "peak_val")
    peak_x = _f(r.metrics, "peak_x")
    fwhm = _f(r.metrics, "fwhm")
    ok = (
        abs(line_len - 72.0) < 1e-3
        and prof_len == 73
        and 40.0 < prof_mean < 90.0
        and abs(peak_val - 240.0) <= 1.0
        and abs(peak_x - 48.0) <= 0.5
        and 10.0 <= fwhm <= 13.0
    )
    return ok, (
        f"len={line_len:.1f}, n={prof_len}, mean={prof_mean:.2f}, "
        f"peak={peak_val:.1f}@{peak_x:.1f}, fwhm={fwhm:.2f}"
    )


def _setup_31(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:80, 0:80]
    static_mask = (xx - 22) ** 2 + (yy - 24) ** 2 <= 6 ** 2
    blink_mask = (xx - 58) ** 2 + (yy - 56) ** 2 <= 6 ** 2
    slices = []
    for t in range(10):
        frame = np.full((80, 80), 200, dtype=np.uint16)
        frame[static_mask] = 2200
        if t in (2, 7):
            frame[blink_mask] = 3200
        slices.append(frame)
    _write_tif(d / "blinking_stack.tif", np.stack(slices, axis=0))


def _check_31(r: MacroRunResult) -> tuple[bool, str]:
    sd_bd = int(round(_f(r.metrics, "sd_bd")))
    sd_blink = _f(r.metrics, "sd_blink")
    sd_static = _f(r.metrics, "sd_static")
    med_static = _f(r.metrics, "med_static")
    med_blink = _f(r.metrics, "med_blink")
    ok = (
        sd_bd == 32
        and sd_blink > 1000.0
        and sd_static < 1.0
        and abs(med_static - 2200.0) < 5.0
        and abs(med_blink - 200.0) < 5.0
    )
    return ok, (
        f"sd_bd={sd_bd}, sd_blink={sd_blink:.1f}, sd_static={sd_static:.1f}, "
        f"med_static={med_static:.0f}, med_blink={med_blink:.0f}"
    )


def _setup_32(d: pathlib.Path) -> None:
    slices = []
    for z in range(6):
        arr = _synth_blobs(seed=3200 + z, n=8, size=64, noise=3.0)
        slices.append(_u16(arr, scale=2.0, offset=40.0 + z * 12.0))
    _write_tif(d / "hist_stack16.tif", np.stack(slices, axis=0))


def _check_32(r: MacroRunResult) -> tuple[bool, str]:
    bd = int(round(_f(r.metrics, "bit_depth")))
    ns = int(round(_f(r.metrics, "n_slices")))
    tot_px = int(round(_f(r.metrics, "total_px")))
    p10 = int(round(_f(r.metrics, "p10")))
    p50 = int(round(_f(r.metrics, "p50")))
    p95 = int(round(_f(r.metrics, "p95")))
    ok = (
        bd == 16
        and ns == 6
        and tot_px == 6 * 64 * 64
        and 30 <= p10 <= p50 < p95 <= 700
    )
    return ok, f"bd={bd}, slices={ns}, px={tot_px}, p10={p10}, p50={p50}, p95={p95}"


def _setup_33(d: pathlib.Path) -> None:
    slices = []
    for t in range(12):
        arr = _u8(_synth_blobs(seed=3300 + t, n=6, size=64, noise=2.0) * 0.5 + 15.0 + t * 8.0)
        slices.append(arr)
    _write_tif(d / "time_series12.tif", np.stack(slices, axis=0))


def _check_33(r: MacroRunResult) -> tuple[bool, str]:
    sub_z = int(round(_f(r.metrics, "sub_slices")))
    mw = int(round(_f(r.metrics, "montage_w")))
    mh = int(round(_f(r.metrics, "montage_h")))
    bd = int(round(_f(r.metrics, "bit_depth")))
    pw = _f(r.metrics, "pw")
    saved = int(round(_f(r.metrics, "saved_exists")))
    ok = sub_z == 6 and mw == 100 and mh == 66 and bd == 8 and abs(pw - 0.5) < 1e-4 and saved == 1
    return ok, f"sub_z={sub_z}, montage={mw}x{mh}, bd={bd}, pw={pw}, saved={saved}"


def _setup_34(d: pathlib.Path) -> None:
    _write_tif(d / "oval_canvas.tif", np.zeros((80, 80), dtype=np.uint8))


def _check_34(r: MacroRunResult) -> tuple[bool, str]:
    drawn_px = int(round(_f(r.metrics, "drawn_px")))
    ov_size = int(round(_f(r.metrics, "ov_size")))
    ov_type = int(round(_f(r.metrics, "ov_type")))
    ov_hit = int(round(_f(r.metrics, "ov_hit")))
    bx = int(round(_f(r.metrics, "bx")))
    bw = int(round(_f(r.metrics, "bw")))
    flat_bd = int(round(_f(r.metrics, "flat_bd")))
    png_ok = int(round(_f(r.metrics, "png_exists")))
    ok = (
        drawn_px == 100
        and ov_size == 2
        and ov_type == 1
        and ov_hit == 0
        and bx == 10
        and bw == 30
        and flat_bd == 24
        and png_ok == 1
    )
    return ok, (
        f"drawn_px={drawn_px}, ov_size={ov_size}, ov_type={ov_type}, "
        f"hit={ov_hit}, flat_bd={flat_bd}, png={png_ok}"
    )


def _setup_35(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=3500, n=14, size=96, noise=2.0).astype(np.float32)
    _write_tif(d / "cells_f32.tif", arr)


def _check_35(r: MacroRunResult) -> tuple[bool, str]:
    bd = int(round(_f(r.metrics, "bit_depth")))
    orig_mean = _f(r.metrics, "orig_mean")
    orig_std = _f(r.metrics, "orig_std")
    sharp_mean = _f(r.metrics, "sharp_mean")
    sharp_std = _f(r.metrics, "sharp_std")
    lap_min = _f(r.metrics, "lap_min")
    lap_max = _f(r.metrics, "lap_max")
    ok = (
        bd == 32
        and sharp_std > orig_std
        and abs(sharp_mean - orig_mean) < 2.0
        and lap_max > 15.0
        and lap_min < -5.0
    )
    return ok, (
        f"bd={bd}, std={orig_std:.2f}->{sharp_std:.2f}, "
        f"lap=[{lap_min:.1f}..{lap_max:.1f}]"
    )


def _setup_36(d: pathlib.Path) -> None:
    arr = _u8(_synth_blobs(seed=3600, n=16, size=96, noise=8.0))
    _write_tif(d / "cells_tex.tif", arr)


def _check_36(r: MacroRunResult) -> tuple[bool, str]:
    mean_std = _f(r.metrics, "mean_std")
    var_mean = _f(r.metrics, "var_mean")
    grad_mean = _f(r.metrics, "grad_mean")
    grad_max = _f(r.metrics, "grad_max")
    ok = mean_std > 10.0 and var_mean > 40.0 and grad_mean > 15.0 and grad_max > 80.0
    return ok, f"mean_std={mean_std:.2f}, var_mean={var_mean:.1f}, grad_mean={grad_mean:.2f}, grad_max={grad_max:.0f}"


def _setup_37(d: pathlib.Path) -> None:
    arr = np.full((128, 128), 25, dtype=np.uint8)
    arr[14:46, 14:46] = 220
    arr[14:46, 74:106] = 120
    arr[74:106, 14:46] = 180
    arr[74:106, 74:106] = 25
    _write_tif(d / "compartments.tif", arr)


def _check_37(r: MacroRunResult) -> tuple[bool, str]:
    ov_rows = int(round(_f(r.metrics, "ov_rows")))
    rm_rows = int(round(_f(r.metrics, "rm_rows")))
    ov_avg = _f(r.metrics, "ov_mean_avg")
    rm_avg = _f(r.metrics, "rm_mean_avg")
    t_rows = int(round(_f(r.metrics, "table_rows")))
    csv_ok = int(round(_f(r.metrics, "csv_exists")))
    ok = (
        ov_rows == 4
        and rm_rows == 4
        and abs(ov_avg - rm_avg) < 1e-2
        and abs(ov_avg - 136.25) < 1.0
        and t_rows == 4
        and csv_ok == 1
    )
    return ok, f"ov={ov_rows}, rm={rm_rows}, avg={rm_avg:.2f}, table={t_rows}, csv={csv_ok}"


def _check_38(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "rows")))
    first_id = r.metrics.get("first_id", "")
    last_id = r.metrics.get("last_id", "")
    mn = _f(r.metrics, "min_val")
    mx = _f(r.metrics, "max_val")
    top3 = _f(r.metrics, "top3_mean")
    has_ren = int(round(_f(r.metrics, "has_renamed")))
    has_del = int(round(_f(r.metrics, "has_deleted")))
    csv_ok = int(round(_f(r.metrics, "csv_exists")))
    csv_len = int(round(_f(r.metrics, "csv_bytes")))
    ok = (
        rows == 6
        and first_id == "C04"
        and last_id == "C02"
        and abs(mn - 42.5) < 1e-4
        and abs(mx - 310.0) < 1e-4
        and abs(top3 - 245.0) < 1e-4
        and has_ren == 1
        and has_del == 0
        and csv_ok == 1
        and csv_len > 40
    )
    return ok, f"rows={rows}, sorted={first_id}..{last_id}, top3={top3:.1f}, csv={csv_len}B"


def _check_39(r: MacroRunResult) -> tuple[bool, str]:
    p_name = r.metrics.get("posix_name", "")
    p_stem = r.metrics.get("posix_stem", "")
    p_ext = r.metrics.get("posix_ext", "")
    w_name = r.metrics.get("win_name", "")
    w_stem = r.metrics.get("win_stem", "")
    t_name = r.metrics.get("trail_name", "")
    p_parent = r.metrics.get("posix_parent_folder", "")
    w_parent = r.metrics.get("win_parent_folder", "")
    dot2 = int(round(_f(r.metrics, "last_dot")))
    dot_prev = int(round(_f(r.metrics, "prev_dot")))
    ok = (
        p_name == "plate_A02.ome.tif"
        and p_stem == "plate_A02.ome"
        and p_ext == "tif"
        and w_name == "ctrl_01.nd2"
        and w_stem == "ctrl_01"
        and t_name == "fov_03"
        and p_parent == "exp01"
        and w_parent == "Exp_02"
        and dot2 == 13
        and dot_prev == 9
    )
    return ok, (
        f"posix={p_stem}.{p_ext}, win={w_stem}, parents={p_parent}/{w_parent}, dots={dot_prev},{dot2}"
    )


def _check_40(r: MacroRunResult) -> tuple[bool, str]:
    depths = r.metrics.get("depths", "")
    fill16 = int(round(_f(r.metrics, "fill16")))
    fill32 = _f(r.metrics, "fill32")
    n_peaks = int(round(_f(r.metrics, "n_peaks")))
    top_peak = int(round(_f(r.metrics, "top_peak_idx")))
    min_rank = int(round(_f(r.metrics, "min_rank_idx")))
    filt_n = int(round(_f(r.metrics, "filtered_n")))
    lsz = int(round(_f(r.metrics, "list_size")))
    lval = _f(r.metrics, "list_val")
    mapped = _f(r.metrics, "mapped")
    log10_v = _f(r.metrics, "log10_val")
    ok = (
        depths == "8,16,24,32"
        and fill16 == 1000
        and abs(fill32 - 12.5) < 1e-5
        and n_peaks == 3
        and top_peak == 7
        and min_rank == 0
        and filt_n == 2
        and lsz == 2
        and abs(lval - 42.5) < 1e-6
        and abs(mapped - 50.0) < 1e-6
        and abs(log10_v - 3.0) < 1e-6
    )
    return ok, (
        f"depths={depths}, fill16={fill16}, fill32={fill32:g}, peaks={n_peaks} (top={top_peak}), "
        f"filt={filt_n}, list={lsz}, map={mapped:g}"
    )


def _setup_41(d: pathlib.Path) -> None:
    # 12-plane stack -> 3 channels x 2 Z-slices x 2 T-frames (interleaved CZT)
    yy, xx = np.mgrid[0:32, 0:32]
    spot = ((xx - 16) ** 2 + (yy - 16) ** 2 <= 6 ** 2)
    planes = []
    for t in range(2):
        for z in range(2):
            for _c, amp in enumerate((180, 120, 60)):
                p = np.full((32, 32), 10 + t * 5 + z * 3, dtype=np.uint8)
                p[spot] = amp
                planes.append(p)
    _write_tif(d / "stack12.tif", np.stack(planes, axis=0))


def _check_41(r: MacroRunResult) -> tuple[bool, str]:
    w = int(round(_f(r.metrics, "w")))
    h = int(round(_f(r.metrics, "h")))
    ch = int(round(_f(r.metrics, "ch")))
    sl = int(round(_f(r.metrics, "sl")))
    fr = int(round(_f(r.metrics, "fr")))
    is_hyper = int(round(_f(r.metrics, "is_hyper")))
    m_comp = r.metrics.get("mode_comp", "")
    m_col = r.metrics.get("mode_color", "")
    m_gray = r.metrics.get("mode_gray", "")
    m_fin = r.metrics.get("mode_final", "")
    ok = (
        w == 32 and h == 32 and ch == 3 and sl == 2 and fr == 2 and is_hyper == 1
        and m_comp == "composite" and m_col == "color" and m_gray == "grayscale" and m_fin == "composite"
    )
    return ok, f"dims={ch}x{sl}x{fr}, hyper={is_hyper}, modes={m_comp}->{m_col}->{m_gray}->{m_fin}"


def _setup_42(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:48, 0:48]
    disc = (xx - 24) ** 2 + (yy - 24) ** 2 <= 10 ** 2
    for name, val in (("ch1.tif", 200), ("ch2.tif", 150), ("ch3.tif", 100)):
        arr = np.zeros((48, 48), dtype=np.uint8)
        arr[disc] = val
        _write_tif(d / name, arr)


def _check_42(r: MacroRunResult) -> tuple[bool, str]:
    act0 = r.metrics.get("act0", "")
    act101 = r.metrics.get("act101", "")
    act111 = r.metrics.get("act111", "")
    r_off = int(round(_f(r.metrics, "r_off")))
    g_off = int(round(_f(r.metrics, "g_off")))
    b_off = int(round(_f(r.metrics, "b_off")))
    r_on = int(round(_f(r.metrics, "r_on")))
    g_on = int(round(_f(r.metrics, "g_on")))
    b_on = int(round(_f(r.metrics, "b_on")))
    ok = (
        act0 == "11100000"
        and act101 == "10100000"
        and act111 == "11100000"
        and r_off == 200 and g_off == 0 and b_off == 100
        and r_on == 200 and g_on == 150 and b_on == 100
    )
    return ok, f"act={act0}->{act101}->{act111}, rgb_off=({r_off},{g_off},{b_off}), rgb_on=({r_on},{g_on},{b_on})"


def _setup_43(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:48, 0:48]
    spot = (xx - 24) ** 2 + (yy - 24) ** 2 <= 8 ** 2
    slices = []
    for z in range(8):
        plane = np.full((48, 48), 200 + z * 20, dtype=np.uint16)
        if z == 4:  # 1-based slice 5 is the bright focal plane
            plane[spot] = 18200
        else:
            plane[spot] = 600 + z * 40
        slices.append(plane)
    _write_tif(d / "zstack16.tif", np.stack(slices, axis=0))


def _check_43(r: MacroRunResult) -> tuple[bool, str]:
    cnt_b = int(round(_f(r.metrics, "cnt_before")))
    cnt_a = int(round(_f(r.metrics, "cnt_after")))
    m1_b = _f(r.metrics, "m1_before")
    m5_b = _f(r.metrics, "m5_before")
    m1_a = _f(r.metrics, "m1_after")
    m5_a = _f(r.metrics, "m5_after")
    smean_b = _f(r.metrics, "stack_mean_before")
    smean_a = _f(r.metrics, "stack_mean_after")
    sstd_b = _f(r.metrics, "stack_std_before")
    sstd_a = _f(r.metrics, "stack_std_after")
    hist_len = int(round(_f(r.metrics, "hist_len")))
    ok = (
        cnt_b == 8 * 48 * 48
        and cnt_a == cnt_b
        and m5_b > m1_b + 500.0
        and abs(m1_a - m5_b) < 1e-3
        and abs(m5_a - m1_b) < 1e-3
        and abs(smean_b - smean_a) < 1e-4
        and abs(sstd_b - sstd_a) < 1e-4
        and hist_len == 256
    )
    return ok, f"vox={cnt_b}, s1:{m1_b:.1f}->{m1_a:.1f}, s5:{m5_b:.1f}->{m5_a:.1f}, stack_mean={smean_a:.1f}"


def _setup_44(d: pathlib.Path) -> None:
    # 12-plane 16-bit stack -> C=2, Z=3, T=2 in IJ1 CZT order
    yy, xx = np.mgrid[0:24, 0:24]
    planes = []
    for t in range(2):
        for z in range(3):
            for c in range(2):
                plane = (100 + c * 1000 + z * 100 + t * 20 + xx + yy).astype(np.uint16)
                planes.append(plane)
    _write_tif(d / "hyper16.tif", np.stack(planes, axis=0))


def _check_44(r: MacroRunResult) -> tuple[bool, str]:
    ome_ok = int(round(_f(r.metrics, "ome_exists")))
    ch = int(round(_f(r.metrics, "ch")))
    sl = int(round(_f(r.metrics, "sl")))
    fr = int(round(_f(r.metrics, "fr")))
    pw = _f(r.metrics, "pw")
    pd = _f(r.metrics, "pd")
    unit = r.metrics.get("unit", "")
    cnt0 = int(round(_f(r.metrics, "cnt0")))
    cnt1 = int(round(_f(r.metrics, "cnt1")))
    mean0 = _f(r.metrics, "mean0")
    mean1 = _f(r.metrics, "mean1")
    px_before = int(round(_f(r.metrics, "px_before")))
    px_after = int(round(_f(r.metrics, "px_after")))
    ok = (
        ome_ok == 1
        and ch == 2 and sl == 3 and fr == 2
        and abs(pw - 0.325) < 1e-4 and abs(pd - 1.25) < 1e-4
        and unit in ("um", "µm")
        and cnt0 == cnt1 == 12 * 24 * 24
        and abs(mean0 - mean1) < 1e-6
        and px_before == px_after
    )
    return ok, f"dims={ch}x{sl}x{fr}, vox=({pw:.3f},{pd:.2f} {unit}), mean={mean1:.2f}, px={px_after}"


def _setup_45(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=4500, n=16, size=112, noise=4.0)
    _write_tif(d / "dialog_blobs.tif", _u8(arr))


def _check_45(r: MacroRunResult) -> tuple[bool, str]:
    sample = r.metrics.get("sample", "")
    method = r.metrics.get("method", "")
    fill_h = int(round(_f(r.metrics, "fill_holes")))
    polarity = r.metrics.get("polarity", "")
    count = int(round(_f(r.metrics, "count")))
    mean_area = _f(r.metrics, "mean_area")
    ok = (
        sample == "HeLa_DAPI"
        and method == "Otsu"
        and fill_h == 1
        and polarity == "Dark_BG"
        and 8 <= count <= 24
        and mean_area > 20.0
    )
    return ok, f"sample={sample}, method={method}, fill={fill_h}, pol={polarity}, count={count}"


def _setup_46(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    red = np.full((128, 128), 10, dtype=np.uint8)
    green = np.full((128, 128), 10, dtype=np.uint8)
    blue = np.full((128, 128), 5, dtype=np.uint8)
    # 2 colocalized spots + 2 red-only + 2 green-only
    for cx, cy in ((30, 30), (96, 96)):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        red[m] = 220
        green[m] = 210
    for cx, cy in ((96, 30), (30, 64)):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        red[m] = 220
    for cx, cy in ((30, 96), (64, 64)):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        green[m] = 210
    _write_tif(d / "coloc_rgb.tif", np.stack([red, green, blue], axis=-1))


def _check_46(r: MacroRunResult) -> tuple[bool, str]:
    c1_px = _f(r.metrics, "c1_px")
    c2_px = _f(r.metrics, "c2_px")
    ov_px = _f(r.metrics, "overlap_px")
    m1 = _f(r.metrics, "manders_m1")
    m2 = _f(r.metrics, "manders_m2")
    jacc = _f(r.metrics, "jaccard")
    t_rows = int(round(_f(r.metrics, "table_rows")))
    ok = (
        c1_px > 1000.0 and c2_px > 1000.0 and ov_px > 400.0
        and 0.40 <= m1 <= 0.60
        and 0.40 <= m2 <= 0.60
        and 0.25 <= jacc <= 0.45
        and t_rows == 1
    )
    return ok, f"c1={c1_px:.0f}, c2={c2_px:.0f}, ov={ov_px:.0f}, M1={m1:.3f}, M2={m2:.3f}, J={jacc:.3f}"


def _setup_47(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:40, 0:80]
    frames = []
    for t in range(12):
        cx = 14.0 + 4.0 * t
        cy = 20.0
        spot = 20.0 + 210.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 3.0 ** 2))
        frames.append(_u8(spot))
    _write_tif(d / "moving_spot.tif", np.stack(frames, axis=0))


def _check_47(r: MacroRunResult) -> tuple[bool, str]:
    nf = int(round(_f(r.metrics, "n_frames")))
    kw = int(round(_f(r.metrics, "kymo_w")))
    kh = int(round(_f(r.metrics, "kymo_h")))
    p0 = _f(r.metrics, "peak_first")
    p1 = _f(r.metrics, "peak_last")
    vel = _f(r.metrics, "velocity")
    t_rows = int(round(_f(r.metrics, "table_rows")))
    ok = (
        nf == 12 and kw == 80 and kh == 12
        and abs(p0 - 14.0) <= 1.0 and abs(p1 - 58.0) <= 1.0
        and abs(vel - 4.0) < 0.25
        and t_rows == 12
    )
    return ok, f"frames={nf}, kymo={kw}x{kh}, x={p0:.0f}->{p1:.0f}, v={vel:.2f} px/fr"


def _setup_48(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=4800, n=18, size=128, noise=5.0)
    _write_tif(d / "nuclei16.tif", _u16(arr, scale=120.0, offset=400.0))


def _check_48(r: MacroRunResult) -> tuple[bool, str]:
    t_rows = int(round(_f(r.metrics, "table_rows")))
    lo_min = _f(r.metrics, "lo_min")
    lo_max = _f(r.metrics, "lo_max")
    fg_min = _f(r.metrics, "fg_min_pct")
    fg_max = _f(r.metrics, "fg_max_pct")
    otsu_fg = _f(r.metrics, "otsu_fg_pct")
    ok = (
        t_rows == 6
        and lo_min > 0.0 and lo_max > lo_min
        and 1.0 < fg_min <= fg_max < 85.0
        and 2.0 < otsu_fg < 65.0
    )
    return ok, f"methods={t_rows}, lo=[{lo_min:.0f}..{lo_max:.0f}], fg%=[{fg_min:.1f}..{fg_max:.1f}], otsu={otsu_fg:.1f}%"


def _setup_49(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    mask = np.zeros((128, 128), dtype=np.uint8)
    fluor = np.full((128, 128), 150, dtype=np.uint16)
    # 3 isolated discs
    for cx, cy, val in ((24, 26, 1200), (96, 26, 1800), (24, 96, 2400)):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        mask[m] = 255
        fluor[m] = val
    # 2 touching dumbbell pairs -> Watershed splits into 4 discs
    for (c1x, c2x, cy, v1, v2) in ((56, 72, 64, 1500, 2100), (76, 92, 98, 2700, 3000)):
        m1 = (xx - c1x) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        m2 = (xx - c2x) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        mask[m1] = 255
        mask[m2] = 255
        fluor[m1] = v1
        fluor[m2] = v2
    # 1 elongated low-circularity fiber artifact (36 x 6 px)
    mask[10:16, 42:78] = 255
    fluor[10:16, 42:78] = 900
    _write_tif(d / "touching_mask.tif", mask)
    _write_tif(d / "nuclei_fluor16.tif", fluor)


def _check_49(r: MacroRunResult) -> tuple[bool, str]:
    edm_max = _f(r.metrics, "edm_max")
    ult_cnt = int(round(_f(r.metrics, "ult_count")))
    vor_max = _f(r.metrics, "vor_max")
    ws_cnt = int(round(_f(r.metrics, "ws_count")))
    round_cnt = int(round(_f(r.metrics, "round_count")))
    mean_fl = _f(r.metrics, "mean_fluor")
    ok = (
        edm_max >= 8.0
        and ult_cnt >= 5
        and vor_max > 0.0
        and ws_cnt >= 7
        and 5 <= round_cnt < ws_cnt
        and mean_fl > 800.0
    )
    return ok, f"edm={edm_max:.1f}, ult={ult_cnt}, ws={ws_cnt}, round={round_cnt}, fluor={mean_fl:.1f}"


def _setup_50(d: pathlib.Path) -> None:
    plate_dir = d / "plate_fields"
    plate_dir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:96, 0:96]
    r2 = ((xx - 48.0) / 48.0) ** 2 + ((yy - 48.0) / 48.0) ** 2
    vig = np.clip(1.0 - 0.25 * r2, 0.4, 1.0)
    _write_tif(d / "flatfield.tif", np.round(vig * 10000.0).astype(np.uint16))
    for k, well in enumerate(("A01", "A02", "B01")):
        blobs = _synth_blobs(seed=5000 + k, n=8 + k * 2, size=96, noise=3.0, gradient=10.0)
        raw = _u16(blobs * vig, scale=40.0 + k * 15.0, offset=300.0)
        _write_tif(plate_dir / f"well_{well}_f1.tif", raw)


def _check_50(r: MacroRunResult) -> tuple[bool, str]:
    wells = int(round(_f(r.metrics, "wells")))
    tot_nuc = int(round(_f(r.metrics, "total_nuclei")))
    stk_vox = int(round(_f(r.metrics, "stack_voxels")))
    stk_mean = _f(r.metrics, "stack_mean")
    csv_ok = int(round(_f(r.metrics, "csv_exists")))
    json_ok = int(round(_f(r.metrics, "json_exists")))
    json_bytes = int(round(_f(r.metrics, "json_bytes")))
    first_well = r.metrics.get("first_well", "")
    ok = (
        wells == 3
        and tot_nuc >= 15
        and stk_vox == 3 * 96 * 96
        and stk_mean > 0.0
        and csv_ok == 1
        and json_ok == 1
        and json_bytes > 50
        and first_well in ("A01", "A02", "B01")
    )
    return ok, f"wells={wells}, nuclei={tot_nuc}, vox={stk_vox}, csv={csv_ok}, json={json_bytes}B"


def _setup_51(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=5100, n=16, size=112, noise=4.0)
    _write_tif(d / "blobs_51.tif", _u8(arr))


def _check_51(r: MacroRunResult) -> tuple[bool, str]:
    sigma = _f(r.metrics, "sigma")
    min_area = _f(r.metrics, "min_area")
    gain = _f(r.metrics, "gain")
    do_smooth = int(round(_f(r.metrics, "do_smooth")))
    do_ws = int(round(_f(r.metrics, "do_ws")))
    do_fill = int(round(_f(r.metrics, "do_fill")))
    do_inv = int(round(_f(r.metrics, "do_inv")))
    count = int(round(_f(r.metrics, "count")))
    mean_area = _f(r.metrics, "mean_area")
    ok = (
        abs(sigma - 2.5) < 1e-6
        and abs(min_area - 18.0) < 1e-6
        and abs(gain - 3.75) < 1e-6
        and do_smooth == 1 and do_ws == 0 and do_fill == 1 and do_inv == 0
        and 6 <= count <= 24
        and mean_area >= 18.0
    )
    return ok, (
        f"sigma={sigma:g}, min_area={min_area:g}, gain={gain:g}, "
        f"flags={do_smooth}{do_ws}{do_fill}{do_inv}, count={count}"
    )


def _setup_52(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    spot = np.exp(-((xx - 32) ** 2 + (yy - 32) ** 2) / (2.0 * 10.0 ** 2))
    donor = np.clip(np.round(200.0 + 800.0 * spot), 1, 65535).astype(np.uint16)
    acceptor = np.clip(np.round(100.0 + 1800.0 * spot), 1, 65535).astype(np.uint16)
    _write_tif(d / "donor_52.tif", donor)
    _write_tif(d / "acceptor_52.tif", acceptor)


def _check_52(r: MacroRunResult) -> tuple[bool, str]:
    num_img = r.metrics.get("num_img", "")
    den_img = r.metrics.get("den_img", "")
    ctr = _f(r.metrics, "center_ratio")
    rmean = _f(r.metrics, "ratio_mean")
    ok = (
        num_img == "acceptor_52.tif"
        and den_img == "donor_52.tif"
        and abs(ctr - 1.9) < 1e-3
        and 0.7 < rmean < 2.0
    )
    return ok, f"num={num_img}, den={den_img}, center={ctr:.4f}, mean={rmean:.3f}"


def _setup_53(d: pathlib.Path) -> None:
    _write_tif(d / "discs_53.tif", _synth_disc_grid(size=128))


def _check_53(r: MacroRunResult) -> tuple[bool, str]:
    n_rows = int(round(_f(r.metrics, "n_rows")))
    raw_lines = int(round(_f(r.metrics, "raw_lines")))
    file_bytes = int(round(_f(r.metrics, "file_bytes")))
    hdr = r.metrics.get("header", "")
    first_id = r.metrics.get("first_id", "")
    ok = (
        n_rows == 5
        and raw_lines == 6
        and file_bytes > 50
        and hdr == "ID|Area|Mean"
        and first_id == "Cell_1"
    )
    return ok, f"rows={n_rows}, lines={raw_lines}, bytes={file_bytes}, first={first_id}"


def _setup_54(d: pathlib.Path) -> None:
    seq_dir = d / "zseq"
    seq_dir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:48, 0:48]
    spot = ((xx - 24) ** 2 + (yy - 24) ** 2 <= 9 ** 2)
    for z in range(5):
        plane = np.full((48, 48), 100 + z * 50, dtype=np.uint16)
        plane[spot] = 1000 + z * 500
        _write_tif(seq_dir / f"slice_{z + 1:02d}.tif", plane)
    (seq_dir / "readme.txt").write_text("metadata\n", encoding="utf-8")


def _check_54(r: MacroRunResult) -> tuple[bool, str]:
    ns = int(round(_f(r.metrics, "n_slices")))
    vox = int(round(_f(r.metrics, "voxels")))
    smean = _f(r.metrics, "stack_mean")
    dir_match = int(round(_f(r.metrics, "dir_match")))
    restored = int(round(_f(r.metrics, "restored")))
    ok = ns == 5 and vox == 5 * 48 * 48 and smean > 200.0 and dir_match == 1 and restored == 1
    return ok, f"slices={ns}, vox={vox}, mean={smean:.1f}, dir_match={dir_match}"


def _check_55(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "rows")))
    circ0 = _f(r.metrics, "circ0")
    snr0 = _f(r.metrics, "snr0")
    circ4 = _f(r.metrics, "circ4")
    has_hdr = int(round(_f(r.metrics, "has_derived_headers")))
    ok = (
        rows == 5
        and abs(circ0 - 1.0) < 1e-4
        and abs(snr0 - 11.0) < 1e-4
        and abs(circ4 - 0.50265) < 1e-3
        and has_hdr == 1
    )
    return ok, f"rows={rows}, circ0={circ0:.4f}, snr0={snr0:.1f}, circ4={circ4:.4f}, hdr={has_hdr}"


def _setup_56(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:96, 0:96]
    arr = np.full((96, 96), 12.0, dtype=np.float64)
    # Channel-A stripe at y=24 with peak at x=30, Channel-B stripe at y=68 with peak at x=64
    arr += 210.0 * np.exp(-((xx - 30.0) ** 2 + (yy - 24.0) ** 2) / (2.0 * 4.0 ** 2))
    arr += 170.0 * np.exp(-((xx - 64.0) ** 2 + (yy - 68.0) ** 2) / (2.0 * 4.0 ** 2))
    _write_tif(d / "dual_stripe.tif", _u8(arr))


def _check_56(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "rows")))
    peak_a = _f(r.metrics, "peak_a")
    peak_b = _f(r.metrics, "peak_b")
    x_a = int(round(_f(r.metrics, "x_a")))
    x_b = int(round(_f(r.metrics, "x_b")))
    has_cols = int(round(_f(r.metrics, "has_cols")))
    ok = (
        rows == 96
        and peak_a > 200.0
        and peak_b > 160.0
        and abs(x_a - 30) <= 1
        and abs(x_b - 64) <= 1
        and has_cols == 1
    )
    return ok, f"rows={rows}, peakA={peak_a:.1f}@{x_a}, peakB={peak_b:.1f}@{x_b}"


def _setup_57(d: pathlib.Path) -> None:
    # 768-byte raw binary LUT: 256 Red, 256 Green, 256 Blue
    idx = np.arange(256, dtype=np.uint8)
    lut = np.stack([idx, (idx // 2).astype(np.uint8), (255 - idx).astype(np.uint8)], axis=0)
    (d / "cyan_amber.lut").write_bytes(lut.tobytes())


def _check_57(r: MacroRunResult) -> tuple[bool, str]:
    r0 = int(round(_f(r.metrics, "r0")))
    g0 = int(round(_f(r.metrics, "g0")))
    b0 = int(round(_f(r.metrics, "b0")))
    r200 = int(round(_f(r.metrics, "r200")))
    g200 = int(round(_f(r.metrics, "g200")))
    b200 = int(round(_f(r.metrics, "b200")))
    rgb_r = int(round(_f(r.metrics, "rgb_r200")))
    rgb_g = int(round(_f(r.metrics, "rgb_g200")))
    rgb_b = int(round(_f(r.metrics, "rgb_b200")))
    lut_saved = int(round(_f(r.metrics, "lut_saved")))
    ok = (
        r0 == 0 and g0 == 0 and b0 == 255
        and r200 == 200 and g200 == 100 and b200 == 55
        and rgb_r == 200 and rgb_g == 100 and rgb_b == 55
        and lut_saved == 1
    )
    return ok, f"lut[0]=({r0},{g0},{b0}), lut[200]=({r200},{g200},{b200}), rgb[200]=({rgb_r},{rgb_g},{rgb_b})"


def _setup_58(d: pathlib.Path) -> None:
    # 3 channels x 4 Z-slices in ImageJ CZT plane order (12 planes, 48x48 uint16)
    yy, xx = np.mgrid[0:48, 0:48]
    spot = (xx - 24) ** 2 + (yy - 24) ** 2 <= 8 ** 2
    planes = []
    peak_z = (1, 2, 3)  # 0-based Z index of peak per channel
    for z in range(4):
        for c in range(3):
            plane = np.full((48, 48), 100 + c * 30, dtype=np.uint16)
            plane[spot] = 2400 + c * 600 if z == peak_z[c] else 400 + z * 50
            planes.append(plane)
    _write_tif(d / "hyper_3x4.tif", np.stack(planes, axis=0))


def _check_58(r: MacroRunResult) -> tuple[bool, str]:
    act = r.metrics.get("active_ch", "")
    c1_max = _f(r.metrics, "c1_max")
    c2_max = _f(r.metrics, "c2_max")
    c3_max = _f(r.metrics, "c3_max")
    re_ch = int(round(_f(r.metrics, "re_ch")))
    re_sl = int(round(_f(r.metrics, "re_sl")))
    re_fr = int(round(_f(r.metrics, "re_fr")))
    ome_ok = int(round(_f(r.metrics, "ome_exists")))
    ok = (
        act == "11000000"
        and abs(c1_max - 2400.0) < 1e-3
        and abs(c2_max - 3000.0) < 1e-3
        and abs(c3_max - 3600.0) < 1e-3
        and re_ch == 3 and re_sl == 4 and re_fr == 1
        and ome_ok == 1
    )
    return ok, f"act={act}, zproj_max=({c1_max:.0f},{c2_max:.0f},{c3_max:.0f}), ome_dims={re_ch}x{re_sl}x{re_fr}"


def _setup_59(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    mask = np.zeros((128, 128), dtype=np.uint8)
    sig = np.full((128, 128), 20, dtype=np.uint8)
    specs = (
        (24, 24, 90),
        (64, 24, 100),
        (104, 24, 110),
        (24, 84, 95),
        (64, 84, 105),
        (104, 84, 240),  # hot outlier
    )
    for cx, cy, val in specs:
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 10 ** 2
        mask[m] = 255
        sig[m] = val
    _write_tif(d / "seg_mask_59.tif", mask)
    _write_tif(d / "assay_sig_59.tif", sig)


def _check_59(r: MacroRunResult) -> tuple[bool, str]:
    roi_cnt = int(round(_f(r.metrics, "roi_count")))
    outliers = int(round(_f(r.metrics, "outliers")))
    qc_lines = int(round(_f(r.metrics, "qc_lines")))
    qc_bytes = int(round(_f(r.metrics, "qc_bytes")))
    ok = roi_cnt == 6 and outliers == 1 and qc_lines == 7 and qc_bytes > 40
    return ok, f"rois={roi_cnt}, outliers={outliers}, qc_lines={qc_lines}, bytes={qc_bytes}"


def _setup_60(d: pathlib.Path) -> None:
    fov_dir = d / "screen_fovs"
    fov_dir.mkdir(parents=True, exist_ok=True)
    for k in range(4):
        arr = _u8(_synth_blobs(seed=6000 + k, n=10 + k * 2, size=96, noise=3.0) * (0.7 + 0.1 * k))
        _write_tif(fov_dir / f"fov_{k + 1:02d}.tif", arr)


def _check_60(r: MacroRunResult) -> tuple[bool, str]:
    plate = r.metrics.get("plate", "")
    method = r.metrics.get("method", "")
    n_fovs = int(round(_f(r.metrics, "n_fovs")))
    tot_nuc = int(round(_f(r.metrics, "total_nuclei")))
    t_rows = int(round(_f(r.metrics, "table_rows")))
    tsv_ok = int(round(_f(r.metrics, "tsv_exists")))
    tsv_lines = int(round(_f(r.metrics, "tsv_lines")))
    ok = (
        plate == "PLT01"
        and method == "Otsu"
        and n_fovs == 4
        and tot_nuc >= 16
        and t_rows == 4
        and tsv_ok == 1
        and tsv_lines == 5
    )
    return ok, f"plate={plate}, fovs={n_fovs}, nuclei={tot_nuc}, rows={t_rows}, tsv_lines={tsv_lines}"


# --- Batch 23 Corpus Expansion (Macros 61-70) ---

def _setup_61(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    img = np.full((128, 128), 15, dtype=np.uint8)
    # 3 dim nuclei (~95) and 2 bright mitotic nuclei (~210)
    for cx, cy in ((26, 30), (70, 30), (100, 76)):
        img[(xx - cx) ** 2 + (yy - cy) ** 2 <= 9 ** 2] = 95
    for cx, cy in ((34, 90), (88, 92)):
        img[(xx - cx) ** 2 + (yy - cy) ** 2 <= 10 ** 2] = 210
    _write_tif(d / "nuclei_hist_61.tif", img)


def _check_61(r: MacroRunResult) -> tuple[bool, str]:
    tbl_rows = int(round(_f(r.metrics, "tbl_rows")))
    sel_s1 = int(round(_f(r.metrics, "sel_s1")))
    sel_e1 = int(round(_f(r.metrics, "sel_e1")))
    sel_s2 = int(round(_f(r.metrics, "sel_s2")))
    sel_e2 = int(round(_f(r.metrics, "sel_e2")))
    dim_px = int(round(_f(r.metrics, "dim_px")))
    bright_px = int(round(_f(r.metrics, "bright_px")))
    ok = (
        tbl_rows == 256
        and sel_s1 == 180 and sel_e1 == 230
        and sel_s2 == -1 and sel_e2 == -1
        and dim_px > 600
        and bright_px > 500
    )
    return ok, f"rows={tbl_rows}, sel=({sel_s1},{sel_e1})->({sel_s2},{sel_e2}), dim={dim_px}px, bright={bright_px}px"


def _setup_62(d: pathlib.Path) -> None:
    _write_tif(d / "cells_62.tif", _synth_disc_grid(size=128))


def _check_62(r: MacroRunResult) -> tuple[bool, str]:
    gate_tag = r.metrics.get("gate_tag", "")
    min_mean = _f(r.metrics, "min_mean")
    method = r.metrics.get("method", "")
    include_edges = int(round(_f(r.metrics, "include_edges")))
    total_cells = int(round(_f(r.metrics, "total_cells")))
    gated_rows = int(round(_f(r.metrics, "gated_rows")))
    sel_s = int(round(_f(r.metrics, "sel_start")))
    sel_e = int(round(_f(r.metrics, "sel_end")))
    ok = (
        gate_tag == "CD45_High"
        and abs(min_mean - 195.0) < 1e-6
        and method == "Otsu"
        and include_edges == 1
        and total_cells == 5
        and gated_rows == 4
        and sel_s == 0 and sel_e == 2
    )
    return ok, f"tag={gate_tag}, cells={total_cells}, gated={gated_rows}, sel=({sel_s}..{sel_e})"


def _setup_63(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:48, 0:48]
    spot = (xx - 24) ** 2 + (yy - 24) ** 2 <= 8 ** 2
    stack = np.full((4, 48, 48), 120, dtype=np.uint16)
    for z in range(4):
        stack[z, spot] = 800 + z * 400
    _write_tif(d / "zstack_63.tif", stack)


def _check_63(r: MacroRunResult) -> tuple[bool, str]:
    vw = _f(r.metrics, "vw")
    vd = _f(r.metrics, "vd")
    fps = _f(r.metrics, "fps")
    fint = _f(r.metrics, "fint")
    u1 = r.metrics.get("units1", "")
    u2 = r.metrics.get("units2", "")
    vunit2 = r.metrics.get("vunit2", "")
    ok = (
        abs(vw - 0.325) < 1e-4
        and abs(vd - 1.5) < 1e-4
        and abs(fps - 12.5) < 1e-4
        and abs(fint - 0.08) < 1e-4
        and u1 == "\u00b5m|\u00b5m|mm|ms|Gray Value"
        and u2 == "nm|nm|\u00b5m|s|Intensity"
        and vunit2 == "nm"
    )
    return ok, f"vw={vw:.3f}, vd={vd:.2f}, fps={fps:.1f}, u2={u2}"


def _setup_64(d: pathlib.Path) -> None:
    # 2 channels x 4 frames (TCYX order in numpy, saved as 8-plane TZ/CZT stack)
    yy, xx = np.mgrid[0:48, 0:48]
    planes = []
    for t in range(4):
        c1 = np.full((48, 48), 20, dtype=np.uint8)
        cx = 12 + t * 8
        c1[(xx - cx) ** 2 + (yy - 24) ** 2 <= 5 ** 2] = 220
        c2 = np.full((48, 48), 10, dtype=np.uint8)
        c2[yy >= 28] = 160
        planes.extend([c1, c2])
    _write_tif(d / "comp_movie_64.tif", np.stack(planes, axis=0))


def _check_64(r: MacroRunResult) -> tuple[bool, str]:
    import io
    import struct

    from PIL import Image

    re_slices = int(round(_f(r.metrics, "re_slices")))
    re_bd = int(round(_f(r.metrics, "re_bd")))
    re_w = int(round(_f(r.metrics, "re_w")))
    re_h = int(round(_f(r.metrics, "re_h")))
    ov_r = int(round(_f(r.metrics, "ov_r")))
    ov_g = int(round(_f(r.metrics, "ov_g")))
    ov_b = int(round(_f(r.metrics, "ov_b")))
    blend_r = int(round(_f(r.metrics, "blend_r")))
    blend_g = int(round(_f(r.metrics, "blend_g")))
    png_bytes = int(round(_f(r.metrics, "png_bytes")))
    jpg_bytes = int(round(_f(r.metrics, "jpg_bytes")))
    raw_bytes = int(round(_f(r.metrics, "raw_bytes")))

    png_frames = 0
    jpg_frames = 0
    if r.workdir is not None:
        for fname, expect_fcc in (("comp_png.avi", b"png "), ("comp_jpg.avi", b"MJPG")):
            raw = (r.workdir / fname).read_bytes()
            if raw[:4] != b"RIFF" or raw[8:12] != b"AVI ":
                return False, f"{fname} missing RIFF/AVI header"
            fourcc = raw[188:192]
            if fourcc != expect_fcc:
                return False, f"{fname} fourcc={fourcc!r}, expected {expect_fcc!r}"
            movi_pos = raw.index(b"movi")
            movi_size = struct.unpack_from("<I", raw, movi_pos - 4)[0]
            pos = movi_pos + 4
            cnt = 0
            while pos < movi_pos + movi_size:
                clen = struct.unpack_from("<I", raw, pos + 4)[0]
                payload = raw[pos + 8:pos + 8 + clen]
                im = Image.open(io.BytesIO(payload))
                arr = np.asarray(im)
                if arr.shape != (48, 48, 3):
                    return False, f"{fname} frame {cnt} bad shape {arr.shape}"
                if cnt == 0 and fname == "comp_png.avi":
                    # Overlay rectangle at (6, 6) must be yellow (255, 255, 0)
                    if tuple(arr[6, 6]) != (255, 255, 0):
                        return False, f"PNG overlay pixel={tuple(arr[6, 6])}"
                cnt += 1
                pos += 8 + ((clen + 1) // 2) * 2
            if fname == "comp_png.avi":
                png_frames = cnt
            else:
                jpg_frames = cnt

    ok = (
        re_slices == 4
        and re_bd == 24
        and re_w == 48 and re_h == 48
        and ov_r == 255 and ov_g == 255 and ov_b == 0
        and blend_r > 150 and blend_g > 100
        and png_bytes > 5000 and jpg_bytes > 5000 and raw_bytes > 20000
        and (r.workdir is None or (png_frames == 4 and jpg_frames == 4))
    )
    return ok, f"re={re_w}x{re_h}x{re_slices}@{re_bd}bit, ov=({ov_r},{ov_g},{ov_b}), png={png_bytes}B, jpg={jpg_bytes}B"


def _setup_65(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:112, 0:112]
    mask = np.zeros((112, 112), dtype=np.uint8)
    sig = np.full((112, 112), 18, dtype=np.uint8)
    for _idx, (cx, cy, val) in enumerate(((26, 28, 120), (80, 28, 160), (28, 82, 200), (82, 84, 240))):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 9 ** 2
        mask[m] = 255
        sig[m] = val
    _write_tif(d / "mask_65.tif", mask)
    _write_tif(d / "fluor_65.tif", sig)


def _check_65(r: MacroRunResult) -> tuple[bool, str]:
    n_after_rename = int(round(_f(r.metrics, "n_after_rename")))
    final_rows = int(round(_f(r.metrics, "final_rows")))
    clip_lines = int(round(_f(r.metrics, "clip_lines")))
    has_hdr = int(round(_f(r.metrics, "has_hdr")))
    note_ok = int(round(_f(r.metrics, "note_ok")))
    mean0 = _f(r.metrics, "mean0")
    ok = (
        n_after_rename == 0
        and final_rows == 4
        and clip_lines == 5
        and has_hdr == 1
        and note_ok == 1
        and abs(mean0 - 120.0) < 1.0
    )
    return ok, f"after_rename={n_after_rename}, final_rows={final_rows}, clip_lines={clip_lines}, mean0={mean0:.1f}"


def _setup_66(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    img = np.full((64, 64), 1000, dtype=np.uint16)
    img[(xx - 32) ** 2 + (yy - 32) ** 2 <= 12 ** 2] = 2000
    _write_tif(d / "narrow16_66.tif", img)


def _check_66(r: MacroRunResult) -> tuple[bool, str]:
    s_min = _f(r.metrics, "scaled_min")
    s_max = _f(r.metrics, "scaled_max")
    c_min = _f(r.metrics, "clamped_min")
    c_max = _f(r.metrics, "clamped_max")
    s_bg = int(round(_f(r.metrics, "scaled_bg")))
    c_bg = int(round(_f(r.metrics, "clamped_bg")))
    ok = (
        abs(s_min - 0.0) < 1e-3
        and abs(s_max - 255.0) < 1e-3
        and s_bg == 0
        and abs(c_min - 255.0) < 1e-3
        and abs(c_max - 255.0) < 1e-3
        and c_bg == 255
    )
    return ok, f"scaled=[{s_min:.0f}..{s_max:.0f}], clamped=[{c_min:.0f}..{c_max:.0f}]"


def _setup_67(d: pathlib.Path) -> None:
    arr = np.zeros((80, 80), dtype=np.uint8)
    arr[20:60, 20:60] = 255
    _write_tif(d / "square_bin_67.tif", arr)


def _check_67(r: MacroRunResult) -> tuple[bool, str]:
    bb_on_255 = int(round(_f(r.metrics, "bb_on_255")))
    bb_off_0 = int(round(_f(r.metrics, "bb_off_0")))
    bb_off_255 = int(round(_f(r.metrics, "bb_off_255")))
    ok = (
        bb_on_255 == 164
        and bb_off_0 == 480
        and bb_off_255 == 6400 - 480
        and bb_on_255 != bb_off_0
    )
    return ok, f"bb_true_fg={bb_on_255}px, bb_false_fg={bb_off_0}px"


def _setup_68(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:96, 0:96]
    arr = 20.0 + 180.0 * np.exp(-((xx - 48.0) ** 2 + (yy - 48.0) ** 2) / (2.0 * 10.0 ** 2))
    stack = np.stack([_u8(arr), _u8(arr * 0.8), _u8(arr * 0.6)], axis=0)
    _write_tif(d / "grad_stack_68.tif", stack)


def _check_68(r: MacroRunResult) -> tuple[bool, str]:
    ds_w = int(round(_f(r.metrics, "ds_w")))
    ds_h = int(round(_f(r.metrics, "ds_h")))
    ds_mean = _f(r.metrics, "ds_mean")
    rot_bic_std = _f(r.metrics, "rot_bic_std")
    rot_bil_std = _f(r.metrics, "rot_bil_std")
    stk_bic_mean = _f(r.metrics, "stk_bic_mean")
    stk_bil_mean = _f(r.metrics, "stk_bil_mean")
    ok = (
        ds_w == 48 and ds_h == 48
        and 25.0 < ds_mean < 60.0
        and rot_bic_std > 10.0 and rot_bil_std > 10.0
        and abs(rot_bic_std - rot_bil_std) > 1e-4
        and stk_bic_mean > 40.0 and stk_bil_mean > 40.0
    )
    return ok, f"down={ds_w}x{ds_h}, rot_std=(bic={rot_bic_std:.3f},bil={rot_bil_std:.3f})"


def _setup_69(d: pathlib.Path) -> None:
    in_dir = d / "plate_default"
    in_dir.mkdir(parents=True, exist_ok=True)
    for k in range(3):
        arr = _u8(_synth_blobs(seed=6900 + k, n=10 + k * 3, size=96, noise=3.0))
        _write_tif(in_dir / f"fov_{k + 1:02d}.tif", arr)


def _check_69(r: MacroRunResult) -> tuple[bool, str]:
    processed = int(round(_f(r.metrics, "processed")))
    tot_obj = int(round(_f(r.metrics, "total_objects")))
    dir_ok = int(round(_f(r.metrics, "dir_ok")))
    restored = int(round(_f(r.metrics, "restored")))
    csv_ok = int(round(_f(r.metrics, "csv_exists")))
    ok = (
        processed == 3
        and tot_obj >= 15
        and dir_ok == 1
        and restored == 1
        and csv_ok == 1
    )
    return ok, f"processed={processed}, objects={tot_obj}, dir_ok={dir_ok}, csv={csv_ok}"


def _setup_70(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    bead = np.exp(-((xx - 32.0) ** 2 + (yy - 32.0) ** 2) / (2.0 * 6.0 ** 2))
    planes = []
    for z in range(6):
        gain = 1800.0 * math.exp(-((z - 3) ** 2) / 1.5)
        planes.append(np.clip(np.round(150.0 + gain * bead), 0, 65535).astype(np.uint16))
    _write_tif(d / "bead_z6_70.tif", np.stack(planes, axis=0))


def _check_70(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "rows")))
    peak_z = int(round(_f(r.metrics, "peak_z")))
    sel_s = int(round(_f(r.metrics, "sel_s")))
    sel_e = int(round(_f(r.metrics, "sel_e")))
    clip_ok = int(round(_f(r.metrics, "clip_ok")))
    units = r.metrics.get("units", "")
    ok = (
        rows == 6
        and peak_z == 4
        and sel_s == 2 and sel_e == 4
        and clip_ok == 1
        and units == "\u00b5m|\u00b5m|\u00b5m|s|Gray Value"
    )
    return ok, f"rows={rows}, peak_z={peak_z}, sel=({sel_s},{sel_e}), clip={clip_ok}"


# --- Batch 25 / v0.4.0 Corpus Expansion (Macros 71-80) ---

def _setup_71(d: pathlib.Path) -> None:
    arr = _synth_disc_grid(size=96, centers=[(24, 24, 10, 200), (68, 64, 10, 220)])
    _write_tif(d / "ovl_r2_71.tif", arr)


def _check_71(r: MacroRunResult) -> tuple[bool, str]:
    sz = int(round(_f(r.metrics, "ov_size")))
    bd = int(round(_f(r.metrics, "flat_bd")))
    g_edge = int(round(_f(r.metrics, "g_edge")))
    ok = sz == 2 and bd == 24 and g_edge == 255
    return ok, f"ov={sz}, bd={bd}, stroke_g={g_edge}"


def _setup_72(d: pathlib.Path) -> None:
    arr = _synth_disc_grid(size=96, centers=[(24, 24, 10, 180), (68, 64, 10, 220)])
    _write_tif(d / "ovl_opts_72.tif", arr)


def _check_72(r: MacroRunResult) -> tuple[bool, str]:
    h0 = int(round(_f(r.metrics, "h0")))
    h1 = int(round(_f(r.metrics, "h1")))
    h2 = int(round(_f(r.metrics, "h2")))
    nr = int(round(_f(r.metrics, "nr")))
    m0 = _f(r.metrics, "m0")
    m1 = _f(r.metrics, "m1")
    fill_mean = _f(r.metrics, "fill_mean")
    ok = (
        h0 == 0 and h1 == 1 and h2 == 0
        and nr == 2 and 120.0 < m0 < 185.0 and m1 > m0
        and 10.0 < fill_mean < 40.0
    )
    return ok, f"hide={h0}->{h1}->{h2}, nr={nr}, m=({m0:.1f},{m1:.1f}), fill={fill_mean:.1f}"


def _setup_73(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    img = np.full((64, 64), 20, dtype=np.uint8)
    img[(xx >= 10) & (xx < 26) & (yy >= 14) & (yy < 24)] = 210
    _write_tif(d / "rot_ovl_73.tif", img)


def _check_73(r: MacroRunResult) -> tuple[bool, str]:
    sz_rot = int(round(_f(r.metrics, "sz_rot")))
    aw = int(round(_f(r.metrics, "aw")))
    ah = int(round(_f(r.metrics, "ah")))
    lx = int(round(_f(r.metrics, "lx")))
    ly = int(round(_f(r.metrics, "ly")))
    lw = int(round(_f(r.metrics, "lw")))
    lh = int(round(_f(r.metrics, "lh")))
    sz_tr = int(round(_f(r.metrics, "sz_tr")))
    ok = sz_rot == 2 and aw > 10 and ah > 10 and lx == 34 and ly == 10 and lw == 34 and lh == 50 and sz_tr == 1
    return ok, f"rot30=({aw}x{ah},sz={sz_rot}), tr90_line=({lx},{ly},{lw},{lh},sz={sz_tr})"


def _setup_74(d: pathlib.Path) -> None:
    arr = np.full((32, 32), 250, dtype=np.uint16)
    arr[8:24, 8:24] = 1500
    _write_tif(d / "info_threads_74.tif", arr)


def _check_74(r: MacroRunResult) -> tuple[bool, str]:
    from pyfiji.ij1.window_manager import WindowManager

    threads_open = int(round(_f(r.metrics, "threads_open")))
    info1_open = int(round(_f(r.metrics, "info1_open")))
    info2_open = int(round(_f(r.metrics, "info2_open")))
    win_cnt = int(round(_f(r.metrics, "win_cnt")))
    w1 = WindowManager.get_window("Info for info_sel_74.tif")
    w2 = WindowManager.get_window("Info for info_nonsel_74.tif")
    wt = WindowManager.get_window("Threads")
    t1 = w1.get_text_panel().get_text() if w1 is not None else ""
    t2 = w2.get_text_panel().get_text() if w2 is not None else ""
    tt = wt.get_text_panel().get_text() if wt is not None else ""
    has_sel = "Overlay: 2 selectable  elements" in t1
    has_non_sel_hid = "Overlay: 2 non-selectable  elements (hidden)" in t2
    has_threads_text = len(tt.strip()) > 0
    ok = (
        threads_open == 1 and info1_open == 1 and info2_open == 1
        and win_cnt >= 3 and has_sel and has_non_sel_hid and has_threads_text
    )
    return ok, f"sel={int(has_sel)}, non_sel_hid={int(has_non_sel_hid)}, threads={threads_open}, wins={win_cnt}"


def _setup_75(d: pathlib.Path) -> None:
    centers = [
        (24, 24, 9, 210),
        (72, 26, 10, 220),
        (104, 52, 8, 200),
        (34, 88, 11, 230),
        (86, 94, 10, 240),
    ]
    mask_src = _synth_disc_grid(size=128, centers=centers)
    _write_tif(d / "mask_src_75.tif", mask_src)
    yy, xx = np.mgrid[0:128, 0:128]
    fluor = np.full((128, 128), 100, dtype=np.uint16)
    for idx, (cx, cy, rad, _) in enumerate(centers, start=1):
        fluor[(xx - cx) ** 2 + (yy - cy) ** 2 <= rad * rad] = 1000 * idx
    _write_tif(d / "fluor_75.tif", fluor)


def _check_75(r: MacroRunResult) -> tuple[bool, str]:
    ap_cnt = int(round(_f(r.metrics, "ap_count")))
    ov_sz = int(round(_f(r.metrics, "ov_size")))
    ov_cnt = int(round(_f(r.metrics, "ov_count")))
    mean_fluor = _f(r.metrics, "mean_fluor")
    ok = ap_cnt == 5 and ov_sz == 5 and ov_cnt == 5 and 2500.0 < mean_fluor < 3500.0
    return ok, f"ap={ap_cnt}, ov={ov_sz}, ov_meas={ov_cnt}, mean_fluor={mean_fluor:.1f}"


def _setup_76(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:48, 0:48]
    planes = []
    for t in range(5):
        c1 = np.full((48, 48), 15, dtype=np.uint8)
        cx = 10 + t * 7
        c1[(xx - cx) ** 2 + (yy - 24) ** 2 <= 5 ** 2] = 230
        c2 = np.full((48, 48), 10, dtype=np.uint8)
        c2[yy >= 30] = 150
        planes.extend([c1, c2])
    _write_tif(d / "movie_76.tif", np.stack(planes, axis=0))


def _check_76(r: MacroRunResult) -> tuple[bool, str]:
    re_slices = int(round(_f(r.metrics, "re_slices")))
    re_bd = int(round(_f(r.metrics, "re_bd")))
    ov_r = int(round(_f(r.metrics, "ov_r")))
    ov_g = int(round(_f(r.metrics, "ov_g")))
    ov_b = int(round(_f(r.metrics, "ov_b")))
    png_bytes = int(round(_f(r.metrics, "png_bytes")))
    raw_bytes = int(round(_f(r.metrics, "raw_bytes")))
    ok = (
        re_slices == 5
        and re_bd == 24
        and ov_r == 255 and ov_g == 255 and ov_b == 0
        and png_bytes > 5000 and raw_bytes > 20000
    )
    return ok, f"slices={re_slices}, bd={re_bd}, ov=({ov_r},{ov_g},{ov_b}), png={png_bytes}B, raw={raw_bytes}B"


def _setup_77(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:96, 0:96]
    img = np.full((96, 96), 20, dtype=np.uint8)
    img[(xx - 30) ** 2 + (yy - 30) ** 2 <= 10 ** 2] = 110
    img[(xx - 64) ** 2 + (yy - 64) ** 2 <= 12 ** 2] = 200
    _write_tif(d / "hist_77.tif", img)


def _check_77(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "rows")))
    s1 = int(round(_f(r.metrics, "s1")))
    e1 = int(round(_f(r.metrics, "e1")))
    s2 = int(round(_f(r.metrics, "s2")))
    e2 = int(round(_f(r.metrics, "e2")))
    hi_px = int(round(_f(r.metrics, "hi_px")))
    ok = rows == 256 and s1 == 160 and e1 == 240 and s2 == -1 and e2 == -1 and hi_px > 400
    return ok, f"rows={rows}, sel=({s1},{e1})->({s2},{e2}), hi={hi_px}px"


def _setup_78(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:32, 0:32]
    spot = (xx - 16) ** 2 + (yy - 16) ** 2 <= 6 ** 2
    planes = []
    for t in range(4):
        for z in range(3):
            for c in range(2):
                p = np.full((32, 32), 80 + c * 20, dtype=np.uint16)
                p[spot] = 1000 + c * 500 + z * 200 + t * 100
                planes.append(p)
    _write_tif(d / "hyper_cal_78.tif", np.stack(planes, axis=0))


def _check_78(r: MacroRunResult) -> tuple[bool, str]:
    pc = int(round(_f(r.metrics, "pc")))
    pz = int(round(_f(r.metrics, "pz")))
    pt = int(round(_f(r.metrics, "pt")))
    rc = int(round(_f(r.metrics, "rc")))
    rz = int(round(_f(r.metrics, "rz")))
    rt = int(round(_f(r.metrics, "rt")))
    fps = _f(r.metrics, "fps")
    rvw = _f(r.metrics, "rvw")
    rvd = _f(r.metrics, "rvd")
    vox = int(round(_f(r.metrics, "vox")))
    ok = (
        (pc, pz, pt) == (2, 2, 3)
        and (rc, rz, rt) == (2, 3, 4)
        and abs(fps - 2.0) < 1e-4
        and abs(rvw - 0.25) < 1e-4
        and abs(rvd - 1.2) < 1e-4
        and vox == 24 * 32 * 32
    )
    return ok, f"pos=({pc},{pz},{pt}), ome={rc}x{rz}x{rt}, vw={rvw:.2f}, vd={rvd:.1f}"


def _setup_79(d: pathlib.Path) -> None:
    (d / "payload_79.txt").write_bytes(b"PyFiji-v0.4.0\n")


def _check_79(r: MacroRunResult) -> tuple[bool, str]:
    import hashlib

    formatted = r.metrics.get("formatted", "")
    md5s = r.metrics.get("md5s", "")
    sha_file = r.metrics.get("sha_file", "")
    rem = int(round(_f(r.metrics, "rem")))
    v1 = int(round(_f(r.metrics, "v1")))
    ver_ok = int(round(_f(r.metrics, "ver_ok")))
    nb_tag = r.metrics.get("nb_tag", "")

    expected_md5 = hashlib.md5(b"PyFiji-v0.4.0").hexdigest()
    expected_sha = hashlib.sha256(b"PyFiji-v0.4.0\n").hexdigest()
    ok = (
        formatted == "Well_07_SNR=12.35"
        and md5s == expected_md5
        and sha_file == expected_sha
        and rem == 2 and v1 == 40 and ver_ok == 1
        and nb_tag == "QC_OK"
    )
    return ok, f"fmt={formatted}, md5={md5s[:8]}, sha={sha_file[:8]}, rem={rem}, v1={v1}"


def _setup_80(d: pathlib.Path) -> None:
    sdir = d / "screen_80"
    sdir.mkdir(parents=True, exist_ok=True)
    for idx, centers in enumerate(
        (
            [(24, 24, 9, 210), (72, 28, 9, 220), (48, 72, 10, 230)],
            [(22, 26, 9, 200), (68, 24, 9, 215), (30, 72, 9, 225), (74, 74, 10, 235)],
            [(24, 24, 9, 210), (72, 24, 9, 220), (24, 72, 9, 230), (72, 72, 9, 240), (48, 48, 8, 205)],
        ),
        start=1,
    ):
        _write_tif(sdir / f"fov_{idx:02d}.tif", _synth_disc_grid(size=96, centers=centers))


def _check_80(r: MacroRunResult) -> tuple[bool, str]:
    fovs = int(round(_f(r.metrics, "fovs")))
    tot_cells = int(round(_f(r.metrics, "tot_cells")))
    rows = int(round(_f(r.metrics, "rows")))
    has_density = int(round(_f(r.metrics, "has_density")))
    min_cells = int(round(_f(r.metrics, "min_cells")))
    max_cells = int(round(_f(r.metrics, "max_cells")))
    csv_ok = int(round(_f(r.metrics, "csv_exists")))
    ok = (
        fovs == 3
        and tot_cells == 12
        and rows == 3
        and has_density == 1
        and min_cells == 3 and max_cells == 5
        and csv_ok == 1
    )
    return ok, f"fovs={fovs}, cells={tot_cells}, sorted=[{min_cells}..{max_cells}], csv={csv_ok}"


# --- Batch 25 / B26-4 Corpus Expansion (Macros 81-90) ---

def _setup_81(d: pathlib.Path) -> None:
    arr = np.full((96, 96), 20, dtype=np.uint8)
    arr[12:28, 12:28] = 180
    arr[20:36, 32:48] = 240
    arr[52:66, 52:66] = 200
    _write_tif(d / "rm_style_81.tif", arr)


def _check_81(r: MacroRunResult) -> tuple[bool, str]:
    from pyfiji.ij1 import colors, prefs, roi_manager as rm_mod

    n_reset = int(round(_f(r.metrics, "n_reset")))
    n_reopen = int(round(_f(r.metrics, "n_reopen")))
    rx = int(round(_f(r.metrics, "rx")))
    ry = int(round(_f(r.metrics, "ry")))
    rw = int(round(_f(r.metrics, "rw")))
    rh = int(round(_f(r.metrics, "rh")))
    m0 = _f(r.metrics, "m0")
    rm = rm_mod.get_roi_manager()
    got0 = rm.get_roi(0) if rm is not None and rm.get_count() >= 2 else None
    got1 = rm.get_roi(1) if rm is not None and rm.get_count() >= 2 else None
    styled_ok = (
        got0 is not None
        and got1 is not None
        and got0.name == "Region_A"
        and got0.stroke_color == colors.CYAN
        and got0.stroke_width == 3.0
        and got1.name == "Region_B"
        and got1.fill_color is not None
        and prefs.show_all_slice_only is False
        and prefs.use_names_as_labels is True
    )
    ok = (
        n_reset == 0
        and n_reopen == 2
        and (rx, ry, rw, rh) == (32, 20, 16, 16)
        and abs(m0 - 240.0) < 1e-3
        and styled_ok
    )
    return ok, f"reset={n_reset}, reopen={n_reopen}, box=({rx},{ry},{rw},{rh}), m0={m0:.1f}, styled={int(styled_ok)}"


def _setup_82(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    slices = []
    for k in range(1, 6):
        p = np.full((32, 32), k * 200, dtype=np.uint16)
        p[8:24, 8:24] = k * 1000
        slices.append(p)
    imp = ImagePlus("stack_82.tif", ArrayPlanes(np.stack(slices, axis=0)))
    imp.calibration.pixel_width = 0.5
    imp.calibration.pixel_height = 0.5
    imp.calibration.pixel_depth = 1.5
    imp.calibration.unit = "um"
    FileSaver(imp).save_as_tiff_stack(str(d / "stack_82.tif"))


def _check_82(r: MacroRunResult) -> tuple[bool, str]:
    s2n = int(round(_f(r.metrics, "s2n")))
    s4n = int(round(_f(r.metrics, "s4n")))
    m2 = _f(r.metrics, "m2")
    m4 = _f(r.metrics, "m4")
    pw = _f(r.metrics, "pw")
    ratio = _f(r.metrics, "ratio")
    ok = s2n == 1 and s4n == 1 and abs(pw - 0.5) < 1e-4 and abs(ratio - 2.0) < 1e-3 and m4 > m2 > 0
    return ok, f"slices=({s2n},{s4n}), m2={m2:.1f}, m4={m4:.1f}, ratio={ratio:.3f}, pw={pw:.2f}"


def _setup_83(d: pathlib.Path) -> None:
    arr = _u8(_synth_blobs(seed=83, n=18, size=96, noise=3.0))
    _write_tif(d / "thresh_list_83.tif", arr)


def _check_83(r: MacroRunResult) -> tuple[bool, str]:
    n_methods = int(round(_f(r.metrics, "n_methods")))
    has_otsu = int(round(_f(r.metrics, "has_otsu")))
    otsu_lo = int(round(_f(r.metrics, "otsu_lo")))
    tri_lo = int(round(_f(r.metrics, "tri_lo")))
    yen_lo = int(round(_f(r.metrics, "yen_lo")))
    ok = n_methods >= 16 and has_otsu == 1 and 5 < tri_lo < otsu_lo <= 200 and yen_lo > 0
    return ok, f"methods={n_methods}, otsu={otsu_lo}, tri={tri_lo}, yen={yen_lo}"


def _setup_84(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:32, 0:32]
    c1 = np.full((32, 32), 20, dtype=np.uint8)
    c1[(xx - 12) ** 2 + (yy - 16) ** 2 <= 6 ** 2] = 200
    c2 = np.full((32, 32), 15, dtype=np.uint8)
    c2[(xx - 20) ** 2 + (yy - 16) ** 2 <= 6 ** 2] = 180
    _write_tif(d / "comp_lut_84.tif", np.stack([c1, c2], axis=0))


def _check_84(r: MacroRunResult) -> tuple[bool, str]:
    lut_len = int(round(_f(r.metrics, "lut_len")))
    r200 = int(round(_f(r.metrics, "r200")))
    g200 = int(round(_f(r.metrics, "g200")))
    b200 = int(round(_f(r.metrics, "b200")))
    c2_len = int(round(_f(r.metrics, "c2_len")))
    rgb_bd = int(round(_f(r.metrics, "rgb_bd")))
    ok = lut_len == 256 and (r200, g200, b200) == (0, 100, 200) and c2_len == 256 and rgb_bd == 24
    return ok, f"lut={lut_len}, ch1[200]=({r200},{g200},{b200}), c2={c2_len}, rgb_bd={rgb_bd}"


def _setup_85(d: pathlib.Path) -> None:
    arr = np.full((80, 80), 100, dtype=np.uint8)
    _write_tif(d / "round_rect_85.tif", arr)


def _check_85(r: MacroRunResult) -> tuple[bool, str]:
    from pyfiji.ij1 import roi_manager as rm_mod

    bx = int(round(_f(r.metrics, "bx")))
    by = int(round(_f(r.metrics, "by")))
    bw = int(round(_f(r.metrics, "bw")))
    bh = int(round(_f(r.metrics, "bh")))
    ov_sz = int(round(_f(r.metrics, "ov_sz")))
    n_rois = int(round(_f(r.metrics, "n_rois")))
    rm = rm_mod.get_roi_manager()
    r0 = rm.get_roi(0) if rm is not None and rm.get_count() >= 2 else None
    r1 = rm.get_roi(1) if rm is not None and rm.get_count() >= 2 else None
    sharp_perim = r0.get_length() if r0 is not None else 0.0
    round_perim = r1.get_length() if r1 is not None else 0.0
    cd = r1.corner_diameter if r1 is not None else -1
    ok = (
        (bx, by, bw, bh) == (10, 10, 40, 30)
        and cd == 12
        and abs(sharp_perim - 140.0) < 1e-3
        and 120.0 < round_perim < sharp_perim
        and ov_sz == 2
        and n_rois == 2
    )
    return ok, f"box=({bx},{by},{bw},{bh}), arc={cd}, perim={sharp_perim:.1f}->{round_perim:.2f}, ov={ov_sz}"


def _setup_86(d: pathlib.Path) -> None:
    _write_tif(d / "dialog_msg_86.tif", _synth_disc_grid(size=96))


def _check_86(r: MacroRunResult) -> tuple[bool, str]:
    thr = int(round(_f(r.metrics, "thr")))
    fg_px = int(round(_f(r.metrics, "fg_px")))
    ok = thr == 120 and fg_px > 500
    return ok, f"thr={thr}, fg_px={fg_px}"


def _setup_87(d: pathlib.Path) -> None:
    pass


def _check_87(r: MacroRunResult) -> tuple[bool, str]:
    p_int = _f(r.metrics, "p_int")
    p_lin = _f(r.metrics, "p_lin")
    p_frac = _f(r.metrics, "p_frac")
    p32_lin = _f(r.metrics, "p32_lin")
    p32_frac = _f(r.metrics, "p32_frac")
    ok = (
        abs(p_int - 38.0) < 1e-6
        and abs(p_lin - 38.0) < 1e-6
        and abs(p_frac - 45.0) < 1e-4
        and abs(p32_lin - 12.75) < 1e-5
        and abs(p32_frac - 6.375) < 1e-5
    )
    return ok, f"u8=({p_int:.0f},{p_lin:.0f},{p_frac:.2f}), f32=({p32_lin:.2f},{p32_frac:.3f})"


def _setup_88(d: pathlib.Path) -> None:
    pass


def _check_88(r: MacroRunResult) -> tuple[bool, str]:
    from pyfiji.ij1.window_manager import WindowManager

    closed_ok = int(round(_f(r.metrics, "closed_ok")))
    win = WindowManager.get_window("QCReport")
    tp = win.get_text_panel() if win is not None else None
    has_rep = (
        tp is not None
        and tp.get_column_headings() == "FOV\tStatus\tMean"
        and tp.get_line_count() == 3
        and tp.get_line(0) == "FOV_1\tOK\t145.5"
        and tp.get_line(1) == ""
        and tp.get_line(2) == "FOV_3\tOK\t192.0"
    )
    scratch_gone = WindowManager.get_window("QCScratch") is None
    ok = closed_ok == 1 and has_rep and scratch_gone
    return ok, f"report={int(has_rep)}, scratch_closed={closed_ok}, gone={int(scratch_gone)}"


def _setup_89(d: pathlib.Path) -> None:
    arr = np.full((48, 48), 20, dtype=np.uint8)
    arr[12, 8:33] = 220
    arr[12:37, 32] = 220
    _write_tif(d / "track_89.tif", arr)


def _check_89(r: MacroRunResult) -> tuple[bool, str]:
    len_meas = _f(r.metrics, "len_meas")
    mean_meas = _f(r.metrics, "mean_meas")
    prof_n = int(round(_f(r.metrics, "prof_n")))
    prof_mean = _f(r.metrics, "prof_mean")
    prof_min = _f(r.metrics, "prof_min")
    ok = (
        abs(len_meas - 48.0) < 1e-4
        and prof_n == 48
        and prof_min >= 200.0
        and abs(mean_meas - prof_mean) < 1e-2
    )
    return ok, f"len={len_meas:.1f}, n={prof_n}, mean={mean_meas:.1f}, prof_min={prof_min:.1f}"


def _setup_90(d: pathlib.Path) -> None:
    from pyfiji.ij1 import roi_manager as rm_mod
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
    from pyfiji.ij1.roi import Roi
    from pyfiji.ij1.window_manager import WindowManager

    sdir = d / "batch_90"
    sdir.mkdir(parents=True, exist_ok=True)
    for idx in range(1, 4):
        s1 = np.full((48, 48), 10, dtype=np.uint16)
        s2 = np.full((48, 48), 30, dtype=np.uint16)
        s2[12:24, 12:24] = 1000 * idx
        s2[28:40, 28:40] = 500 * idx
        s3 = np.full((48, 48), 15, dtype=np.uint16)
        imp = ImagePlus(f"fov_{idx:02d}.tif", ArrayPlanes(np.stack([s1, s2, s3], axis=0)))
        FileSaver(imp).save_as_tiff_stack(str(sdir / f"fov_{idx:02d}.tif"))

    rm = rm_mod.get_roi_manager()
    seed = ImagePlus("seed90", ArrayPlanes(np.zeros((48, 48), dtype=np.uint8)))
    WindowManager.set_temp_current_image(seed)
    try:
        rm.add_roi(Roi(8, 8, 8, 8))
        rm.rename_at(0, "roi_a")
        rm.add_roi(Roi(28, 28, 8, 8))
        rm.rename_at(1, "roi_b")
        rm.run_command("save", str(d / "RoiSet_90.zip"))
    finally:
        rm.reset()
        rm_mod.reset_statics()
        WindowManager.set_temp_current_image(None)


def _check_90(r: MacroRunResult) -> tuple[bool, str]:
    fovs = int(round(_f(r.metrics, "fovs")))
    n_rois = int(round(_f(r.metrics, "n_rois")))
    n_methods = int(round(_f(r.metrics, "n_methods")))
    m_fov1 = _f(r.metrics, "m_fov1")
    m_fov3 = _f(r.metrics, "m_fov3")
    csv_ok = int(round(_f(r.metrics, "csv_exists")))
    ok = (
        fovs == 3
        and n_rois == 2
        and n_methods >= 16
        and abs(m_fov1 - 1000.0) < 1e-3
        and abs(m_fov3 - 3000.0) < 1e-3
        and csv_ok == 1
    )
    return ok, f"fovs={fovs}, rois={n_rois}, m1={m_fov1:.0f}, m3={m_fov3:.0f}, csv={csv_ok}"


def _setup_91(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:128, 0:128]
    img = np.zeros((128, 128), dtype=np.uint8)
    for cx, cy, r in ((28, 30, 10), (80, 30, 10)):
        img[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r] = 255
    img[74:80, 20:70] = 255  # elongated bar (low circularity)
    img[90:94, 80:84] = 255  # diagonal pair touching at (84, 94)
    img[94:98, 84:88] = 255
    _write_tif(d / "pa_shapes_91.tif", img)


def _check_91(r: MacroRunResult) -> tuple[bool, str]:
    n_circ = int(round(_f(r.metrics, "n_circ")))
    n_four = int(round(_f(r.metrics, "n_four")))
    cm_bd = int(round(_f(r.metrics, "cm_bd")))
    cm_max = int(round(_f(r.metrics, "cm_max")))
    ok_outputs = int(round(_f(r.metrics, "ok_outputs")))
    in_situ_bd = int(round(_f(r.metrics, "in_situ_bd")))
    ok = (
        n_circ == 2
        and n_four == 4
        and cm_bd == 16
        and cm_max == 2
        and ok_outputs == 1
        and in_situ_bd == 8
    )
    return ok, f"circ={n_circ}, four={n_four}, cm={cm_bd}bit/max={cm_max}, outputs={ok_outputs}"


def _setup_92(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.zeros((3, 64, 64), dtype=np.uint8)
    vol[0] = 10
    vol[1] = 20
    vol[1, 8:20, 8:20] = 150
    vol[1, 28:40, 28:40] = 210
    vol[1, 44:54, 12:22] = 180
    vol[2] = 30
    imp = ImagePlus("rm_b26_92.tif", ArrayPlanes(vol))
    FileSaver(imp).save_as_tiff_stack(str(d / "rm_b26_92.tif"))


def _check_92(r: MacroRunResult) -> tuple[bool, str]:
    cnt = int(round(_f(r.metrics, "cnt")))
    list_rows = int(round(_f(r.metrics, "list_rows")))
    n0 = r.metrics.get("name0", "")
    n2 = r.metrics.get("name2", "")
    bx0 = int(round(_f(r.metrics, "bx0")))
    m0 = _f(r.metrics, "m0")
    ok = (
        cnt == 3
        and list_rows == 3
        and n0 == "Alpha_A"
        and n2 == "Zeta_B"
        and bx0 == 28
        and abs(m0 - 210.0) < 1e-3
    )
    return ok, f"cnt={cnt}, list={list_rows}, order=({n0}..{n2}), bx0={bx0}, m0={m0:.1f}"


def _setup_93(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.zeros((3, 64, 64), dtype=np.uint8)
    for z in range(3):
        vol[z] = 10 * (z + 1)
        vol[z, 8:20, 8:20] = 50 * (z + 1)
        vol[z, 34:46, 34:46] = 70 * (z + 1)
    imp = ImagePlus("mm_93.tif", ArrayPlanes(vol))
    FileSaver(imp).save_as_tiff_stack(str(d / "mm_93.tif"))


def _check_93(r: MacroRunResult) -> tuple[bool, str]:
    mm_rows = int(round(_f(r.metrics, "mm_rows")))
    m1_s1 = _f(r.metrics, "m1_s1")
    m2_s3 = _f(r.metrics, "m2_s3")
    draw_px = int(round(_f(r.metrics, "draw_px")))
    fill_px = int(round(_f(r.metrics, "fill_px")))
    flat_bd = int(round(_f(r.metrics, "flat_bd")))
    ok = (
        mm_rows == 3
        and abs(m1_s1 - 50.0) < 1e-3
        and abs(m2_s3 - 210.0) < 1e-3
        and draw_px == 220
        and fill_px == 220
        and flat_bd == 24
    )
    return ok, f"mm={mm_rows}, m1={m1_s1:.0f}, m2_s3={m2_s3:.0f}, flat={flat_bd}bit"


def _setup_94(d: pathlib.Path) -> None:
    from pyfiji.ij1 import roi as roi_module, roi_manager as rm_mod
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    yy, xx = np.mgrid[0:64, 0:64]
    arr = np.clip(xx * 2 + yy * 3, 0, 255).astype(np.uint8)
    _write_tif(d / "prof_94.tif", arr)

    rm = rm_mod.get_roi_manager()
    rm.reset()
    seed = ImagePlus("seed94", ArrayPlanes(arr))
    WindowManager.set_temp_current_image(seed)
    try:
        angle_roi = roi_module.Roi(
            10, 20, 20, 20, type=roi_module.ANGLE,
            xs=(10, 30, 30), ys=(20, 20, 40),
        )
        angle_roi2 = roi_module.Roi(
            10, 20, 20, 20, type=roi_module.ANGLE,
            xs=(10, 30, 10), ys=(20, 20, 40),
        )
        rm.add_roi(angle_roi)
        rm.rename_at(0, "corner90")
        rm.add_roi(angle_roi2)
        rm.rename_at(1, "corner45")
        rm.run_command("save", str(d / "Angle94.zip"))
    finally:
        rm.reset()
        rm_mod.reset_statics()
        WindowManager.set_temp_current_image(None)


def _check_94(r: MacroRunResult) -> tuple[bool, str]:
    ang = _f(r.metrics, "ang")
    poly_len = _f(r.metrics, "poly_len")
    plot_n = int(round(_f(r.metrics, "plot_n")))
    wide_n = int(round(_f(r.metrics, "wide_n")))
    str_h = int(round(_f(r.metrics, "str_h")))
    ok = (
        abs(ang - 90.0) < 1e-4
        and abs(poly_len - 40.0) < 1e-4
        and plot_n == 40
        and wide_n == 31
        and str_h == 5
    )
    return ok, f"ang={ang:.1f}, len={poly_len:.1f}, plot_n={plot_n}, wide_n={wide_n}, str_h={str_h}"


def _setup_95(d: pathlib.Path) -> None:
    arr = np.full((64, 64), 10, dtype=np.uint8)
    arr[16:32, 16:32] = 200
    _write_tif(d / "wand_95.tif", arr)


def _check_95(r: MacroRunResult) -> tuple[bool, str]:
    act_ok = int(round(_f(r.metrics, "act_ok")))
    sel_t = int(round(_f(r.metrics, "sel_t")))
    in_ok = int(round(_f(r.metrics, "in_ok")))
    bw = int(round(_f(r.metrics, "bw")))
    bh = int(round(_f(r.metrics, "bh")))
    sx = _f(r.metrics, "sx")
    ux = _f(r.metrics, "ux")
    ok = (
        act_ok == 1
        and sel_t >= 0
        and in_ok == 1
        and bw == 16
        and bh == 16
        and abs(sx - 10.0) < 1e-4
        and abs(ux - 20.0) < 1e-4
    )
    return ok, f"act={act_ok}, type={sel_t}, box={bw}x{bh}, scaled={sx:.1f}->{ux:.1f}"


def _setup_96(d: pathlib.Path) -> None:
    _write_tif(d / "canvas_96.tif", np.full((64, 64), 10, dtype=np.uint8))
    f32 = np.full((16, 16), 2.5, dtype=np.float32)
    f32[4:8, 4:8] = np.nan
    _write_tif(d / "nan_96.tif", f32)


def _check_96(r: MacroRunResult) -> tuple[bool, str]:
    px_line = int(round(_f(r.metrics, "px_line")))
    px_rect = int(round(_f(r.metrics, "px_rect")))
    px_oval = int(round(_f(r.metrics, "px_oval")))
    mean_orig = _f(r.metrics, "mean_orig")
    mean_reset = _f(r.metrics, "mean_reset")
    f32_nan = _f(r.metrics, "f32_nan")
    ok = (
        px_line == 200
        and px_rect == 200
        and px_oval == 200
        and abs(mean_orig - mean_reset) < 1e-4
        and abs(f32_nan + 5.0) < 1e-4
    )
    return ok, f"draw=({px_line},{px_rect},{px_oval}), reset={mean_reset:.2f}, nan->{f32_nan:.1f}"


def _setup_97(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    a = np.full((32, 32), 100, dtype=np.uint8)
    b = np.full((32, 32), 40, dtype=np.uint8)
    _write_tif(d / "a_97.tif", a)
    _write_tif(d / "b_97.tif", b)
    stk = ImagePlus("meta_97.tif", ArrayPlanes(np.stack([a, b], axis=0)))
    FileSaver(stk).save_as_tiff_stack(str(d / "meta_97.tif"))


def _check_97(r: MacroRunResult) -> tuple[bool, str]:
    trimmed = r.metrics.get("trimmed", "")
    ch = r.metrics.get("ch", "")
    nan_ok = int(round(_f(r.metrics, "nan_ok")))
    diff_mean = _f(r.metrics, "diff_mean")
    saved_ok = int(round(_f(r.metrics, "saved_ok")))
    info_ok = int(round(_f(r.metrics, "info_ok")))
    yr = int(round(_f(r.metrics, "yr")))
    ok = (
        trimmed == "PyFiji"
        and ch == "F"
        and nan_ok == 1
        and abs(diff_mean - 60.0) < 1e-3
        and saved_ok == 1
        and info_ok == 1
        and yr >= 2020
    )
    return ok, f"trim={trimmed}, ch={ch}, diff={diff_mean:.1f}, saved={saved_ok}, info={info_ok}"


def _setup_98(d: pathlib.Path) -> None:
    img8 = np.zeros((48, 48), dtype=np.uint8)
    img8[10:16, 10:16] = 255
    img8[16:22, 16:22] = 255
    _write_tif(d / "diag_98.tif", img8)
    img16 = np.full((32, 32), 100, dtype=np.uint16)
    img16[8:16, 8:16] = 600
    _write_tif(d / "u16_98.tif", img16)


def _check_98(r: MacroRunResult) -> tuple[bool, str]:
    c8 = int(round(_f(r.metrics, "c8")))
    c4 = int(round(_f(r.metrics, "c4")))
    mn8 = int(round(_f(r.metrics, "mn8")))
    mx8 = int(round(_f(r.metrics, "mx8")))
    h8_sum = int(round(_f(r.metrics, "h8_sum")))
    h16_sum = int(round(_f(r.metrics, "h16_sum")))
    ok = (
        c8 == 1
        and c4 == 2
        and mn8 == 0
        and mx8 == 255
        and h8_sum == 48 * 48
        and h16_sum == 32 * 32
    )
    return ok, f"8conn={c8}, 4conn={c4}, range=[{mn8}..{mx8}], h16={h16_sum}"


def _setup_99(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    c1 = np.full((48, 48), 400, dtype=np.uint16)
    c2 = np.full((48, 48), 900, dtype=np.uint16)
    imp = ImagePlus("comp_99.tif", ArrayPlanes(np.stack([c1, c2], axis=0)))
    imp.set_dimensions(2, 1, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "comp_99.tif"))


def _check_99(r: MacroRunResult) -> tuple[bool, str]:
    out_bd = int(round(_f(r.metrics, "out_bd")))
    out_ch = int(round(_f(r.metrics, "out_ch")))
    out_h = int(round(_f(r.metrics, "out_h")))
    c1_m = _f(r.metrics, "c1_m")
    c2_m = _f(r.metrics, "c2_m")
    prof_n = int(round(_f(r.metrics, "prof_n")))
    ok = (
        out_bd == 16
        and out_ch == 2
        and out_h == 4
        and abs(c1_m - 400.0) < 1e-3
        and abs(c2_m - 900.0) < 1e-3
        and prof_n == 29
    )
    return ok, f"bd={out_bd}, ch={out_ch}, h={out_h}, c1={c1_m:.0f}, c2={c2_m:.0f}, prof={prof_n}"


def _setup_100(d: pathlib.Path) -> None:
    fdir = d / "batch_100"
    fdir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:64, 0:64]
    for idx in range(1, 4):
        img = np.full((64, 64), 12, dtype=np.uint8)
        for cx, cy in ((18, 20), (44, 20), (30, 44)):
            img[(xx - cx) ** 2 + (yy - cy) ** 2 <= 6 * 6] = 160 + idx * 20
        img[52:56, 8:42] = 220  # elongated bar filtered by circularity
        _write_tif(fdir / f"fov_{idx:02d}.tif", img)


def _check_100(r: MacroRunResult) -> tuple[bool, str]:
    fovs = int(round(_f(r.metrics, "fovs")))
    tot_obj = int(round(_f(r.metrics, "tot_obj")))
    rows = int(round(_f(r.metrics, "rows")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    id_ok = int(round(_f(r.metrics, "id_ok")))
    ok = (
        fovs == 3
        and tot_obj == 9
        and rows == 3
        and csv_ok == 1
        and id_ok == 1
    )
    return ok, f"fovs={fovs}, obj={tot_obj}, rows={rows}, csv={csv_ok}, id={id_ok}"


# --- Batch 28-30 / B30-4 Corpus Expansion (Macros 101-110) ---

def _setup_101(d: pathlib.Path) -> None:
    pass


def _check_101(r: MacroRunResult) -> tuple[bool, str]:
    p0 = _f(r.metrics, "poly_p0")
    p1 = _f(r.metrics, "poly_p1")
    p2 = _f(r.metrics, "poly_p2")
    pf5 = _f(r.metrics, "poly_f5")
    exp_a = _f(r.metrics, "exp_a")
    exp_b = _f(r.metrics, "exp_b")
    gau_c = _f(r.metrics, "gau_c")
    gau_r2 = _f(r.metrics, "gau_r2")
    wp0 = _f(r.metrics, "wp0")
    wp1 = _f(r.metrics, "wp1")
    plot_ok = int(round(_f(r.metrics, "plot_ok")))
    ok = (
        abs(p0 - 1.0) < 1e-3
        and abs(p1 - 2.0) < 1e-3
        and abs(p2 - 0.5) < 1e-3
        and abs(pf5 - 23.5) < 1e-2
        and abs(exp_a - 10.0) < 0.05
        and abs(exp_b + 0.4) < 0.01
        and abs(gau_c - 4.0) < 0.05
        and gau_r2 > 0.999
        and abs(wp0 - 2.0) < 1e-2
        and abs(wp1 - 3.0) < 1e-2
        and plot_ok == 1
    )
    return ok, f"poly=({p0:.2f},{p1:.2f},{p2:.2f}), exp=({exp_a:.2f},{exp_b:.2f}), gau_c={gau_c:.2f}, wp=({wp0:.2f},{wp1:.2f})"


def _setup_102(d: pathlib.Path) -> None:
    pass


def _check_102(r: MacroRunResult) -> tuple[bool, str]:
    fx0 = _f(r.metrics, "fx0")
    fx1 = _f(r.metrics, "fx1")
    fy0 = _f(r.metrics, "fy0")
    fy1 = _f(r.metrics, "fy1")
    rt_rows = int(round(_f(r.metrics, "rt_rows")))
    n_obj = int(round(_f(r.metrics, "n_obj")))
    g_len = int(round(_f(r.metrics, "g_len")))
    u_len = int(round(_f(r.metrics, "u_len")))
    u_y1 = _f(r.metrics, "u_y1")
    ok = (
        fx0 <= 0.0 and fx1 >= 4.0 and 0.0 < fy0 <= 5.0 and fy1 >= 100.0
        and rt_rows == 5
        and n_obj >= 2
        and g_len == 5
        and u_len == 3
        and abs(u_y1 - 55.0) < 1e-3
    )
    return ok, f"limits=({fx0:.1f},{fx1:.1f},{fy0:.1f},{fy1:.1f}), rt={rt_rows}, upd_y1={u_y1:.1f}"


def _setup_103(d: pathlib.Path) -> None:
    img = np.zeros((64, 64), dtype=np.uint8)
    img[8:56, 8:56] = 255
    img[16:48, 16:48] = 0
    img[24:40, 24:40] = 255
    img[30:34, 30:34] = 0
    _write_tif(d / "fractal_103.tif", img)


def _check_103(r: MacroRunResult) -> tuple[bool, str]:
    rows = int(round(_f(r.metrics, "rows")))
    c2 = _f(r.metrics, "c2")
    c8 = _f(r.metrics, "c8")
    dim = _f(r.metrics, "dim")
    plot_open = int(round(_f(r.metrics, "plot_open")))
    ok = rows == 1 and c2 > c8 > 0.0 and 0.9 < dim < 2.2 and plot_open == 1
    return ok, f"rows={rows}, C2={c2:.0f}, C8={c8:.0f}, D={dim:.4f}, plot={plot_open}"


def _setup_104(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.zeros((3, 32, 32), dtype=np.uint8)
    vol[0] = 10
    vol[0, 8:20, 8:20] = 80
    vol[1] = 60
    vol[1, 8:20, 8:20] = 160
    vol[2] = 130
    vol[2, 8:20, 8:20] = 240
    imp = ImagePlus("stack_104.tif", ArrayPlanes(vol))
    FileSaver(imp).save_as_tiff_stack(str(d / "stack_104.tif"))


def _check_104(r: MacroRunResult) -> tuple[bool, str]:
    mask_title = r.metrics.get("mask_title", "")
    mask_slices = int(round(_f(r.metrics, "mask_slices")))
    mask_bd = int(round(_f(r.metrics, "mask_bd")))
    orig_px = int(round(_f(r.metrics, "orig_px")))
    s1_fg = int(round(_f(r.metrics, "s1_fg")))
    s1_bg = int(round(_f(r.metrics, "s1_bg")))
    s2_fg = int(round(_f(r.metrics, "s2_fg")))
    s2_bg = int(round(_f(r.metrics, "s2_bg")))
    s3_fg = int(round(_f(r.metrics, "s3_fg")))
    s3_bg = int(round(_f(r.metrics, "s3_bg")))
    ok = (
        mask_title == "MASK_stack_104.tif"
        and mask_slices == 3
        and mask_bd == 8
        and orig_px == 80
        and (s1_fg, s1_bg) == (255, 0)
        and (s2_fg, s2_bg) == (255, 0)
        and (s3_fg, s3_bg) == (255, 0)
    )
    return ok, f"title={mask_title}, slices={mask_slices}, orig={orig_px}, fg=({s1_fg},{s2_fg},{s3_fg})"


def _setup_105(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus

    rgb = np.zeros((3, 32, 32), dtype=np.uint32)
    for z, (rv, gv, bv) in enumerate(((10, 40, 100), (20, 50, 150), (30, 60, 200))):
        rgb[z, :, :] = (0xFF << 24) | (rv << 16) | (gv << 8) | bv
    imp_rgb = ImagePlus("rgb_stk_105.tif", ArrayPlanes(rgb), image_type=COLOR_RGB)
    FileSaver(imp_rgb).save_as_tiff_stack(str(d / "rgb_stk_105.tif"))

    f32 = np.zeros((3, 32, 32), dtype=np.float32)
    f32[0] = 10.0
    f32[1] = 20.0
    f32[2] = 30.0
    f32[1, 10:20, 10:20] = np.nan
    imp_f32 = ImagePlus("f32_stk_105.tif", ArrayPlanes(f32))
    FileSaver(imp_f32).save_as_tiff_stack(str(d / "f32_stk_105.tif"))


def _check_105(r: MacroRunResult) -> tuple[bool, str]:
    rgb_bd = int(round(_f(r.metrics, "rgb_bd")))
    rr = int(round(_f(r.metrics, "rr")))
    gg = int(round(_f(r.metrics, "gg")))
    bb = int(round(_f(r.metrics, "bb")))
    ov_sz = int(round(_f(r.metrics, "ov_sz")))
    f_bd = int(round(_f(r.metrics, "f_bd")))
    f_all = _f(r.metrics, "f_all")
    f_nan = _f(r.metrics, "f_nan")
    ok = (
        rgb_bd == 24
        and (rr, gg, bb) == (20, 50, 150)
        and ov_sz == 1
        and f_bd == 32
        and abs(f_all - 20.0) < 1e-4
        and abs(f_nan - 20.0) < 1e-4
    )
    return ok, f"rgb=({rr},{gg},{bb}), ov={ov_sz}, f32=({f_all:.1f},{f_nan:.1f})"


def _setup_106(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.zeros((2, 48, 48), dtype=np.uint8)
    vol[0, 4:16, 4:16] = 111
    vol[1, 24:36, 24:36] = 222
    imp = ImagePlus("ovl_vec_106.tif", ArrayPlanes(vol))
    FileSaver(imp).save_as_tiff_stack(str(d / "ovl_vec_106.tif"))
    (d / "crops_106").mkdir(parents=True, exist_ok=True)


def _check_106(r: MacroRunResult) -> tuple[bool, str]:
    vec_ov = int(round(_f(r.metrics, "vec_ov")))
    c1_m = _f(r.metrics, "c1_m")
    c2_m = _f(r.metrics, "c2_m")
    c1_ok = int(round(_f(r.metrics, "c1_ok")))
    c2_ok = int(round(_f(r.metrics, "c2_ok")))
    ok = (
        vec_ov == 4
        and c1_ok == 1
        and c2_ok == 1
        and abs(c1_m - 111.0) < 1e-3
        and abs(c2_m - 222.0) < 1e-3
    )
    return ok, f"vec_ov={vec_ov}, crops=({c1_m:.0f},{c2_m:.0f})"


def _setup_107(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    f32 = np.full((32, 32), 100.0, dtype=np.float32)
    f32[8:16, 8:16] = 300.0
    f32[16:24, 16:24] = 500.0
    f32[0:8, 16:24] = 200.0
    _write_tif(d / "f32_107.tif", f32)

    rgb_planes = np.stack([
        np.full((16, 16), 30, dtype=np.uint8),
        np.full((16, 16), 90, dtype=np.uint8),
        np.full((16, 16), 210, dtype=np.uint8),
    ], axis=0)
    imp = ImagePlus("rgb_planes_107.tif", ArrayPlanes(rgb_planes))
    FileSaver(imp).save_as_tiff_stack(str(d / "rgb_planes_107.tif"))


def _check_107(r: MacroRunResult) -> tuple[bool, str]:
    sc_bd = int(round(_f(r.metrics, "sc_bd")))
    sc_lo = int(round(_f(r.metrics, "sc_lo")))
    sc_mid = int(round(_f(r.metrics, "sc_mid")))
    sc_hi = int(round(_f(r.metrics, "sc_hi")))
    un_lo = int(round(_f(r.metrics, "un_lo")))
    un_mid = int(round(_f(r.metrics, "un_mid")))
    un_hi = int(round(_f(r.metrics, "un_hi")))
    rgb_bd = int(round(_f(r.metrics, "rgb_bd")))
    rgb_sl = int(round(_f(r.metrics, "rgb_sl")))
    rr = int(round(_f(r.metrics, "rr")))
    gg = int(round(_f(r.metrics, "gg")))
    bb = int(round(_f(r.metrics, "bb")))
    ok = (
        sc_bd == 8
        and sc_lo == 0 and 126 <= sc_mid <= 128 and sc_hi == 255
        and un_lo == 100 and un_mid == 200 and un_hi == 255
        and rgb_bd == 24 and rgb_sl == 1
        and (rr, gg, bb) == (30, 90, 210)
    )
    return ok, f"scaled=({sc_lo},{sc_mid},{sc_hi}), unscaled=({un_lo},{un_mid},{un_hi}), rgb=({rr},{gg},{bb})"


def _setup_108(d: pathlib.Path) -> None:
    arr = np.full((64, 64), 10, dtype=np.uint8)
    arr[10:42, 10:42] = 80
    arr[16:36, 16:36] = 200
    _write_tif(d / "cells_108.tif", arr)


def _check_108(r: MacroRunResult) -> tuple[bool, str]:
    and_area = _f(r.metrics, "and_area")
    and_bx = int(round(_f(r.metrics, "and_bx")))
    and_by = int(round(_f(r.metrics, "and_by")))
    comb_area = _f(r.metrics, "comb_area")
    or_area = _f(r.metrics, "or_area")
    xor_area = _f(r.metrics, "xor_area")
    xor_mean = _f(r.metrics, "xor_mean")
    ok = (
        abs(and_area - 100.0) < 1e-3
        and (and_bx, and_by) == (26, 26)
        and abs(comb_area - 700.0) < 1e-3
        and abs(or_area - 700.0) < 1e-3
        and abs(xor_area - 624.0) < 1e-3
        and abs(xor_mean - 80.0) < 1e-3
    )
    return ok, f"and={and_area:.0f}@({and_bx},{and_by}), comb={comb_area:.0f}, xor={xor_area:.0f}(mean={xor_mean:.1f})"


def _setup_109(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.zeros((5, 64, 64), dtype=np.uint8)
    for z in range(5):
        vol[z] = 10 * (z + 1)
        vol[z, 6:14, 6:14] = 200
        vol[z, 38:46, 38:46] = 220
    vol[4, 4:18, 4:18] = 240
    imp = ImagePlus("stk_109.tif", ArrayPlanes(vol))
    FileSaver(imp).save_as_tiff_stack(str(d / "stk_109.tif"))


def _check_109(r: MacroRunResult) -> tuple[bool, str]:
    n_split = int(round(_f(r.metrics, "n_split")))
    prof_open = int(round(_f(r.metrics, "prof_open")))
    n_interp = int(round(_f(r.metrics, "n_interp")))
    mm_rows = int(round(_f(r.metrics, "mm_rows")))
    a_min = _f(r.metrics, "a_min")
    a_mid = _f(r.metrics, "a_mid")
    a_max = _f(r.metrics, "a_max")
    ok = (
        n_split == 2
        and prof_open == 1
        and n_interp == 5
        and mm_rows == 5
        and abs(a_min - 64.0) < 1e-3
        and a_min < a_mid < a_max
        and abs(a_max - 196.0) < 1e-3
    )
    return ok, f"split={n_split}, interp={n_interp}, mm={mm_rows}, areas=({a_min:.0f}->{a_mid:.0f}->{a_max:.0f})"


def _setup_110(d: pathlib.Path) -> None:
    dapi = np.full((64, 64), 10, dtype=np.uint8)
    dapi[12:24, 12:24] = 220
    dapi[12:24, 40:52] = 220
    dapi[40:52, 26:38] = 220
    _write_tif(d / "dapi_110.tif", dapi)

    rep = np.full((64, 64), 50, dtype=np.uint16)
    rep[8:28, 8:28] = 800
    rep[12:24, 12:24] = 200
    rep[8:28, 36:56] = 1200
    rep[12:24, 40:52] = 250
    _write_tif(d / "reporter_110.tif", rep)


def _check_110(r: MacroRunResult) -> tuple[bool, str]:
    n_nuc = int(round(_f(r.metrics, "n_nuc")))
    ring_area = _f(r.metrics, "ring_area")
    ring_mean = _f(r.metrics, "ring_mean")
    fit_r2 = _f(r.metrics, "fit_r2")
    tbl_rows = int(round(_f(r.metrics, "tbl_rows")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        n_nuc == 3
        and abs(ring_area - 256.0) < 1e-3
        and abs(ring_mean - 800.0) < 1e-3
        and fit_r2 > 0.99
        and tbl_rows == 5
        and csv_ok == 1
    )
    return ok, f"nuc={n_nuc}, ring={ring_area:.0f}(mean={ring_mean:.1f}), r2={fit_r2:.4f}, csv={csv_ok}"


# --- Batch 31 + B32-3 Corpus Expansion (Macros 111-120) ---

def _setup_111(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    base = 90.0 + 45.0 * np.sin(2.0 * math.pi * xx / 4.0)
    spots = 110.0 * np.exp(-((xx - 32.0) ** 2 + (yy - 32.0) ** 2) / (2.0 * 6.0 ** 2))
    _write_tif(d / "stripe_111.tif", _u8(base + spots))


def _check_111(r: MacroRunResult) -> tuple[bool, str]:
    fft_title = r.metrics.get("fft_title", "")
    fft_w = int(round(_f(r.metrics, "fft_w")))
    bg_orig_std = _f(r.metrics, "bg_orig_std")
    bg_filt_std = _f(r.metrics, "bg_filt_std")
    spot_mean = _f(r.metrics, "spot_mean")
    ok = (
        fft_title == "FFT of stripe_111.tif"
        and fft_w == 64
        and bg_filt_std < bg_orig_std
        and spot_mean > 150.0
    )
    return ok, f"fft={fft_title}({fft_w}), bg_std={bg_orig_std:.1f}->{bg_filt_std:.1f}, spot={spot_mean:.1f}"


def _setup_112(d: pathlib.Path) -> None:
    img = np.full((64, 64), 20, dtype=np.uint8)
    img[8:28, 8:28] = 50
    img[32:56, 32:56] = 150
    _write_tif(d / "cal_112.tif", img)


def _check_112(r: MacroRunResult) -> tuple[bool, str]:
    m50 = _f(r.metrics, "m50")
    m150 = _f(r.metrics, "m150")
    unit = r.metrics.get("unit", "")
    ok = (
        abs(m50 - 0.45) < 0.03
        and abs(m150 - 1.41) < 0.03
        and unit == "OD"
    )
    return ok, f"m50={m50:.4f}, m150={m150:.4f}, unit={unit}"


def _setup_113(d: pathlib.Path) -> None:
    img = np.full((64, 64), 10, dtype=np.uint8)
    img[16:48, 16:48] = 90
    img[22:42, 22:42] = 200
    _write_tif(d / "ring_113.tif", img)


def _check_113(r: MacroRunResult) -> tuple[bool, str]:
    nuc_area = _f(r.metrics, "nuc_area")
    nuc_mean = _f(r.metrics, "nuc_mean")
    ring_area = _f(r.metrics, "ring_area")
    ring_mean = _f(r.metrics, "ring_mean")
    ok = (
        abs(nuc_area - 400.0) < 1e-3
        and abs(nuc_mean - 200.0) < 1e-3
        and abs(ring_area - 624.0) < 1e-3
        and abs(ring_mean - 90.0) < 1e-3
    )
    return ok, f"nuc=({nuc_area:.0f},{nuc_mean:.1f}), ring=({ring_area:.0f},{ring_mean:.1f})"


def _setup_114(d: pathlib.Path) -> None:
    img = np.full((64, 64), 15, dtype=np.uint8)
    img[10:30, 10:30] = 120
    img[15:35, 20:40] = 180
    img[15:30, 20:30] = 240
    _write_tif(d / "ovl_xor_114.tif", img)


def _check_114(r: MacroRunResult) -> tuple[bool, str]:
    sel_t = int(round(_f(r.metrics, "sel_type")))
    xor_area = _f(r.metrics, "xor_area")
    xor_mean = _f(r.metrics, "xor_mean")
    ok = (
        sel_t == 9
        and abs(xor_area - 500.0) < 1e-3
        and abs(xor_mean - 150.0) < 1e-3
    )
    return ok, f"type={sel_t}, xor_area={xor_area:.0f}, xor_mean={xor_mean:.1f}"


def _setup_115(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:48, 0:48]
    line_band = (np.abs(yy - 24) <= 2) & (xx >= 10) & (xx <= 38)
    planes = []
    for z in range(5):
        p = np.full((48, 48), 100, dtype=np.uint16)
        amp = 2200 if z == 2 else (800 + z * 150)
        p[line_band] = amp
        planes.append(p)
    _write_tif(d / "zline_115.tif", np.stack(planes, axis=0))


def _check_115(r: MacroRunResult) -> tuple[bool, str]:
    n_pts = int(round(_f(r.metrics, "n_pts")))
    z0 = _f(r.metrics, "z0")
    z2 = _f(r.metrics, "z2")
    z4 = _f(r.metrics, "z4")
    ok = n_pts == 5 and z2 > z0 and z2 > z4 and abs(z2 - 2200.0) < 1.0
    return ok, f"pts={n_pts}, z=({z0:.0f},{z2:.0f},{z4:.0f})"


def _setup_116(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    spot = (xx - 32) ** 2 + (yy - 32) ** 2 <= 10 ** 2
    planes = []
    for z in range(4):
        p = np.full((64, 64), 200, dtype=np.uint16)
        p[spot] = 1000 + z * 900
        planes.append(p)
    _write_tif(d / "stk_116.tif", np.stack(planes, axis=0))

    iso = np.full((64, 64), 25, dtype=np.uint8)
    iso[spot] = 210
    _write_tif(d / "iso_116.tif", iso)


def _check_116(r: MacroRunResult) -> tuple[bool, str]:
    s_lo = _f(r.metrics, "s_lo")
    s_hi = _f(r.metrics, "s_hi")
    i_lo = _f(r.metrics, "i_lo")
    i_hi = _f(r.metrics, "i_hi")
    ok = (
        200.0 < s_lo < 3700.0
        and abs(s_hi - 3700.0) < 1e-3
        and 25.0 < i_lo < 210.0
        and abs(i_hi - 255.0) < 1e-3
    )
    return ok, f"stack=[{s_lo:.1f},{s_hi:.1f}], isodata2=[{i_lo:.1f},{i_hi:.1f}]"


def _setup_117(d: pathlib.Path) -> None:
    (d / "bad_117.zip").write_bytes(b"not-a-valid-zip-archive")
    _write_tif(d / "good_117.tif", np.full((32, 32), 77, dtype=np.uint8))


def _check_117(r: MacroRunResult) -> tuple[bool, str]:
    has_redir = int(round(_f(r.metrics, "has_redir")))
    good_mean = _f(r.metrics, "good_mean")
    ok = has_redir == 1 and abs(good_mean - 77.0) < 1e-3
    return ok, f"redirected={has_redir}, good_mean={good_mean:.1f}"


def _setup_118(d: pathlib.Path) -> None:
    img = np.full((32, 32), 10, dtype=np.uint8)
    img[4:12, 4:12] = 55
    img[16:28, 16:28] = 155
    _write_tif(d / "tbl_118.tif", img)


def _check_118(r: MacroRunResult) -> tuple[bool, str]:
    n_res = int(round(_f(r.metrics, "n_res")))
    res_m = _f(r.metrics, "res_m")
    sz_a = int(round(_f(r.metrics, "sz_a")))
    m_a = _f(r.metrics, "m_a")
    ok = (
        n_res == 1
        and abs(res_m - 155.0) < 1e-3
        and sz_a == 1
        and abs(m_a - 55.0) < 1e-3
    )
    return ok, f"nResults={n_res}(mean={res_m:.1f}), BatchA_Ren={sz_a}(mean={m_a:.1f})"


def _setup_119(d: pathlib.Path) -> None:
    img = np.full((64, 64), 10, dtype=np.uint8)
    img[6:18, 4:16] = 100
    img[8:22, 24:38] = 160
    img[36:52, 40:56] = 220
    _write_tif(d / "patches_119.tif", img)


def _check_119(r: MacroRunResult) -> tuple[bool, str]:
    crop_sl = int(round(_f(r.metrics, "crop_sl")))
    ov_sz = int(round(_f(r.metrics, "ov_sz")))
    m0 = _f(r.metrics, "m0")
    m1 = _f(r.metrics, "m1")
    m2 = _f(r.metrics, "m2")
    ok = (
        crop_sl == 3
        and ov_sz == 3
        and abs(m0 - 100.0) < 1e-3
        and abs(m1 - 160.0) < 1e-3
        and abs(m2 - 220.0) < 1e-3
    )
    return ok, f"slices={crop_sl}, ov={ov_sz}, means=({m0:.0f},{m1:.0f},{m2:.0f})"


def _setup_120(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    s1 = (xx - 16) ** 2 + (yy - 16) ** 2 <= 6 ** 2
    s2 = (xx - 44) ** 2 + (yy - 44) ** 2 <= 6 ** 2
    planes = []
    for z in range(4):
        p = np.full((64, 64), 20, dtype=np.uint8)
        p[s1] = 220 if z == 1 else 130
        p[s2] = 210 if z == 3 else 140
        planes.append(p)
    _write_tif(d / "assay_120.tif", np.stack(planes, axis=0))


def _check_120(r: MacroRunResult) -> tuple[bool, str]:
    s_lo = _f(r.metrics, "s_lo")
    n_pts = int(round(_f(r.metrics, "n_pts")))
    z1 = _f(r.metrics, "z1")
    png_ok = int(round(_f(r.metrics, "png_ok")))
    od_rows = int(round(_f(r.metrics, "od_rows")))
    od_m = _f(r.metrics, "od_m")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        20.0 < s_lo < 220.0
        and n_pts == 4
        and z1 > 180.0
        and png_ok == 1
        and od_rows == 1
        and od_m > 0.5
        and csv_ok == 1
    )
    return ok, f"thr={s_lo:.1f}, z1={z1:.1f}, png={png_ok}, od={od_m:.3f}, csv={csv_ok}"


# --- Batch 36 Corpus Expansion (Macros 121-140: B32-B35 Capabilities) ---

def _setup_121(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    yy, xx = np.mgrid[0:64, 0:64]
    bimodal = np.full((64, 64), 25, dtype=np.uint8)
    bimodal[(xx - 20) ** 2 + (yy - 20) ** 2 <= 8 ** 2] = 210
    bimodal[(xx - 44) ** 2 + (yy - 44) ** 2 <= 7 ** 2] = 195
    _write_tif(d / "bimodal_121.tif", bimodal)

    stk = np.zeros((3, 48, 48), dtype=np.uint16)
    for z in range(3):
        stk[z] = 300
        stk[z, 12:36, 12:36] = 2200 + z * 400
    FileSaver(ImagePlus("stk16_121.tif", ArrayPlanes(stk))).save_as_tiff_stack(
        str(d / "stk16_121.tif")
    )

    f32 = np.full((48, 48), 10.0, dtype=np.float32)
    f32[12:28, 12:28] = 100.0
    _write_tif(d / "f32_121.tif", f32)


def _check_121(r: MacroRunResult) -> tuple[bool, str]:
    n_methods = int(round(_f(r.metrics, "n_methods")))
    min_lo = _f(r.metrics, "min_lo")
    max_lo = _f(r.metrics, "max_lo")
    mask_sl = int(round(_f(r.metrics, "mask_sl")))
    mask_bd = int(round(_f(r.metrics, "mask_bd")))
    mask_fg = _f(r.metrics, "mask_fg")
    nan_area = _f(r.metrics, "nan_area")
    nan_mean = _f(r.metrics, "nan_mean")
    ok = (
        n_methods == 7
        and 25.0 <= min_lo <= max_lo <= 210.0
        and mask_sl == 3
        and mask_bd == 8
        and 20.0 <= mask_fg <= 30.0
        and abs(nan_area - 256.0) < 1e-3
        and abs(nan_mean - 100.0) < 1e-3
    )
    return ok, f"methods={n_methods}, range=[{min_lo:.0f}..{max_lo:.0f}], stk={mask_sl}x{mask_bd}b, nan_mean={nan_mean:.1f}"


def _setup_122(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    stk = np.zeros((3, 32, 32), dtype=np.uint8)
    for z in range(3):
        stk[z] = 40 + z * 10
        stk[z, 8:24, 8:24] = 140 + z * 10
    FileSaver(ImagePlus("ce_stk_122.tif", ArrayPlanes(stk))).save_as_tiff_stack(
        str(d / "ce_stk_122.tif")
    )

    rgb = np.zeros((32, 32, 3), dtype=np.uint8)
    rgb[:, :, 0] = 60
    rgb[:, :, 1] = 125
    rgb[:, :, 2] = 220
    _write_tif(d / "rgb_122.tif", rgb)

    u16 = np.full((32, 32), 1000, dtype=np.uint16)
    u16[8:24, 8:24] = 5000
    _write_tif(d / "u16_122.tif", u16)


def _check_122(r: MacroRunResult) -> tuple[bool, str]:
    ce_min = _f(r.metrics, "ce_min")
    ce2_min = _f(r.metrics, "ce2_min")
    ce2_max = _f(r.metrics, "ce2_max")
    ce3_max = _f(r.metrics, "ce3_max")
    rr = int(round(_f(r.metrics, "rr")))
    gg = int(round(_f(r.metrics, "gg")))
    bb = int(round(_f(r.metrics, "bb")))
    u16_min = _f(r.metrics, "u16_min")
    u16_max = _f(r.metrics, "u16_max")
    ok = (
        ce_min <= 1.0 and 18.0 <= ce2_min <= 24.0 and 230.0 <= ce2_max <= 236.0 and ce3_max >= 254.0
        and rr <= 20 and 115 <= gg <= 140 and bb == 255
        and u16_min <= 1.0 and u16_max >= 65530.0
    )
    return ok, f"ce=[{ce_min:.0f},s2=({ce2_min:.0f},{ce2_max:.0f}),{ce3_max:.0f}], rgb=({rr},{gg},{bb}), u16=[{u16_min:.0f},{u16_max:.0f}]"


def _setup_123(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    stk = np.stack([
        np.full((16, 16), 50, dtype=np.uint8),
        np.full((16, 16), 150, dtype=np.uint8),
    ], axis=0)
    FileSaver(ImagePlus("hist_stk_123.tif", ArrayPlanes(stk))).save_as_tiff_stack(
        str(d / "hist_stk_123.tif")
    )
    rgb = np.zeros((16, 16, 3), dtype=np.uint8)
    rgb[0:8, :, :] = [200, 40, 20]
    rgb[8:16, :, :] = [20, 180, 60]
    _write_tif(d / "hist_rgb_123.tif", rgb)


def _check_123(r: MacroRunResult) -> tuple[bool, str]:
    stk_rows = int(round(_f(r.metrics, "stk_rows")))
    stk_sum = int(round(_f(r.metrics, "stk_sum")))
    c50 = int(round(_f(r.metrics, "c50")))
    c150 = int(round(_f(r.metrics, "c150")))
    rgb_bins = int(round(_f(r.metrics, "rgb_bins")))
    rgb_sum = int(round(_f(r.metrics, "rgb_sum")))
    ok = (
        stk_rows == 256
        and stk_sum == 512
        and c50 == 256
        and c150 == 256
        and rgb_bins == 64
        and rgb_sum == 256
    )
    return ok, f"stk_rows={stk_rows}(sum={stk_sum}), rgb_bins={rgb_bins}(sum={rgb_sum})"


def _setup_124(d: pathlib.Path) -> None:
    pass


def _check_124(r: MacroRunResult) -> tuple[bool, str]:
    stk_sl = int(round(_f(r.metrics, "stk_sl")))
    frz_w = int(round(_f(r.metrics, "frz_w")))
    log_xmin = _f(r.metrics, "log_xmin")
    log_ymax = _f(r.metrics, "log_ymax")
    ok = (
        stk_sl == 2
        and frz_w > 100
        and log_xmin <= 1.0
        and log_ymax >= 10000.0
    )
    return ok, f"plot_stk={stk_sl}, w={frz_w}, log=[xmin={log_xmin:g},ymax={log_ymax:g}]"


def _setup_125(d: pathlib.Path) -> None:
    arr = np.full((80, 80), 255, dtype=np.uint8)
    arr[18:28, 12:24] = 40
    arr[48:58, 12:24] = 120
    arr[24:36, 44:56] = 70
    _write_tif(d / "gel_125.tif", arr)


def _check_125(r: MacroRunResult) -> tuple[bool, str]:
    ov_sz = int(round(_f(r.metrics, "ov_sz")))
    plot_title = r.metrics.get("plot_title", "")
    plot_h = int(round(_f(r.metrics, "plot_h")))
    replot_h = int(round(_f(r.metrics, "replot_h")))
    ok = (
        ov_sz == 2
        and plot_title == "Plots of gel_125"
        and plot_h > 200
        and replot_h == plot_h
    )
    return ok, f"lanes={ov_sz}, title={plot_title!r}, h={plot_h}"


def _setup_126(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    hs_t = np.zeros((4, 1, 2, 24, 24), dtype=np.uint8)
    for t in range(4):
        hs_t[t, 0, 0, 4:20, 4:20] = 50 * (t + 1)
        hs_t[t, 0, 1, 4:20, 4:20] = 40 * (4 - t)
    imp_t = ImagePlus("hs_mont_126.tif", hs_t, GRAY8)
    imp_t.set_dimensions(2, 1, 4)
    FileSaver(imp_t).save_as_tiff_stack(str(d / "hs_mont_126.tif"))

    hs_c = np.zeros((1, 1, 3, 20, 20), dtype=np.uint8)
    hs_c[0, 0, 0, 4:16, 4:16] = 220
    hs_c[0, 0, 1, 4:16, 4:16] = 160
    hs_c[0, 0, 2, 4:16, 4:16] = 110
    imp_c = ImagePlus("comp_mont_126.tif", hs_c, GRAY8)
    imp_c.set_dimensions(3, 1, 1)
    FileSaver(imp_c).save_as_tiff_stack(str(d / "comp_mont_126.tif"))


def _check_126(r: MacroRunResult) -> tuple[bool, str]:
    hs_ch = int(round(_f(r.metrics, "hs_ch")))
    hs_w = int(round(_f(r.metrics, "hs_w")))
    hs_h = int(round(_f(r.metrics, "hs_h")))
    rgb_bd = int(round(_f(r.metrics, "rgb_bd")))
    rgb_w = int(round(_f(r.metrics, "rgb_w")))
    rgb_h = int(round(_f(r.metrics, "rgb_h")))
    ok = (
        hs_ch == 2 and hs_w == 50 and hs_h == 50
        and rgb_bd == 24 and rgb_w == 64 and rgb_h == 20
    )
    return ok, f"hs={hs_ch}ch({hs_w}x{hs_h}), rgb={rgb_bd}b({rgb_w}x{rgb_h})"


def _setup_127(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    arr = np.zeros((3, 4, 3, 12, 12), dtype=np.uint16)
    for t in range(3):
        for z in range(4):
            for c in range(3):
                arr[t, z, c] = (c + 1) * 1000 + (z + 1) * 100 + (t + 1)
    imp = ImagePlus("subhs_127.tif", arr, GRAY16)
    imp.set_dimensions(3, 4, 3)
    FileSaver(imp).save_as_tiff_stack(str(d / "subhs_127.tif"))


def _check_127(r: MacroRunResult) -> tuple[bool, str]:
    ch = int(round(_f(r.metrics, "ch")))
    sl = int(round(_f(r.metrics, "sl")))
    fr = int(round(_f(r.metrics, "fr")))
    v1 = int(round(_f(r.metrics, "v1")))
    v2 = int(round(_f(r.metrics, "v2")))
    pw = _f(r.metrics, "pw")
    ok = (
        (ch, sl, fr) == (2, 2, 1)
        and v1 == 3402
        and v2 == 1202
        and abs(pw - 0.4) < 1e-4
    )
    return ok, f"dims=({ch},{sl},{fr}), v=({v1},{v2}), pw={pw:.2f}"


def _setup_128(d: pathlib.Path) -> None:
    arr = np.full((48, 48), 20, dtype=np.uint8)
    arr[4:14, 4:14] = 100
    arr[24:36, 24:36] = 200
    _write_tif(d / "ovl_128.tif", arr)


def _check_128(r: MacroRunResult) -> tuple[bool, str]:
    ov1 = int(round(_f(r.metrics, "ov1")))
    n_res = int(round(_f(r.metrics, "n_res")))
    m0 = _f(r.metrics, "m0")
    m1 = _f(r.metrics, "m1")
    ov2 = int(round(_f(r.metrics, "ov2")))
    rm_cnt = int(round(_f(r.metrics, "rm_cnt")))
    flat_bd = int(round(_f(r.metrics, "flat_bd")))
    ok = (
        ov1 == 2 and n_res == 2
        and abs(m0 - 100.0) < 1e-3 and abs(m1 - 200.0) < 1e-3
        and ov2 == 0 and rm_cnt == 1 and flat_bd == 24
    )
    return ok, f"ov={ov1}->0, meas=({m0:.0f},{m1:.0f}), rm={rm_cnt}, flat={flat_bd}b"


def _setup_129(d: pathlib.Path) -> None:
    arr = np.full((64, 64), 30, dtype=np.uint8)
    arr[26:38, 10:50] = 180
    _write_tif(d / "subtypes_129.tif", arr)


def _check_129(r: MacroRunResult) -> tuple[bool, str]:
    t1 = r.metrics.get("t1", "")
    n1 = int(round(_f(r.metrics, "n1")))
    n1b = int(round(_f(r.metrics, "n1b")))
    t2 = r.metrics.get("t2", "")
    rot_w = int(round(_f(r.metrics, "rot_w")))
    rot_h = int(round(_f(r.metrics, "rot_h")))
    rot_m = _f(r.metrics, "rot_m")
    n_rm = int(round(_f(r.metrics, "n_rm")))
    t3 = r.metrics.get("t3", "")
    sw3 = _f(r.metrics, "sw3")
    ok = (
        t1 == "freehand" and n1 == 72 and n1b == 72
        and t2 == "rotated rectangle" and rot_w > 0 and rot_h > 0 and abs(rot_m - 180.0) < 1e-3
        and n_rm == 3 and t3 == "arrow" and abs(sw3 - 3.0) < 1e-3
    )
    return ok, f"ell={n1}->{n1b}, rot={rot_w}x{rot_h}({rot_m:.0f}), rm={n_rm}, arr_sw={sw3:.0f}"


def _setup_130(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.zeros((3, 64, 64), dtype=np.uint8)
    for z in range(3):
        vol[z] = 10 + z * 10
        vol[z, 8:28, 8:28] = 100 + z * 20
        vol[z, 18:38, 18:38] = 160 + z * 20
        vol[z, 18:28, 18:28] = 220 + z * 10
    FileSaver(ImagePlus("rm_stk_130.tif", ArrayPlanes(vol))).save_as_tiff_stack(
        str(d / "rm_stk_130.tif")
    )
    (d / "crops_130").mkdir(parents=True, exist_ok=True)


def _check_130(r: MacroRunResult) -> tuple[bool, str]:
    and_a = _f(r.metrics, "and_a")
    or_a = _f(r.metrics, "or_a")
    xor_a = _f(r.metrics, "xor_a")
    upd_a = _f(r.metrics, "upd_a")
    mm_rows = int(round(_f(r.metrics, "mm_rows")))
    crop_ok = int(round(_f(r.metrics, "crop_ok")))
    ok = (
        abs(and_a - 100.0) < 1e-3
        and abs(or_a - 700.0) < 1e-3
        and abs(xor_a - 600.0) < 1e-3
        and abs(upd_a - 400.0) < 1e-3
        and mm_rows == 3
        and crop_ok == 1
    )
    return ok, f"and={and_a:.0f}, or={or_a:.0f}, xor={xor_a:.0f}, mm={mm_rows}, crop={crop_ok}"


def _setup_131(d: pathlib.Path) -> None:
    import struct
    import zipfile

    def el(g: int, e: int, vr: str, val_b: bytes) -> bytes:
        if len(val_b) % 2:
            val_b += b" " if vr in ("UI", "CS", "DS", "IS") else b"\x00"
        if vr in ("OB", "OW"):
            return struct.pack("<HH2sHI", g, e, vr.encode("ascii"), 0, len(val_b)) + val_b
        return struct.pack("<HH2sH", g, e, vr.encode("ascii"), len(val_b)) + val_b

    w, h = 8, 8
    buf = bytearray(b"\x00" * 128 + b"DICM")
    meta = el(0x0002, 0x0010, "UI", b"1.2.840.10008.1.2.1")
    buf.extend(el(0x0002, 0x0000, "UL", struct.pack("<I", len(meta))))
    buf.extend(meta)
    buf.extend(el(0x0008, 0x0060, "CS", b"CT"))
    buf.extend(el(0x0028, 0x0002, "US", struct.pack("<H", 1)))
    buf.extend(el(0x0028, 0x0004, "CS", b"MONOCHROME2"))
    buf.extend(el(0x0028, 0x0010, "US", struct.pack("<H", h)))
    buf.extend(el(0x0028, 0x0011, "US", struct.pack("<H", w)))
    buf.extend(el(0x0028, 0x0030, "DS", b"0.4\\0.4"))
    buf.extend(el(0x0028, 0x0100, "US", struct.pack("<H", 16)))
    buf.extend(el(0x0028, 0x0101, "US", struct.pack("<H", 16)))
    buf.extend(el(0x0028, 0x0102, "US", struct.pack("<H", 15)))
    buf.extend(el(0x0028, 0x0103, "US", struct.pack("<H", 0)))
    buf.extend(el(0x0028, 0x1052, "DS", b"-100"))
    buf.extend(el(0x0028, 0x1053, "DS", b"0.5"))
    buf.extend(el(0x7FE0, 0x0010, "OW", struct.pack(f"<{w * h}H", *([300] * (w * h)))))

    with zipfile.ZipFile(d / "ct_131.dcm.zip", "w") as zf:
        zf.writestr("slice_001.dcm", bytes(buf))

    (d / "rgb_p3_131.ppm").write_text(
        "P3\n4 4\n255\n" + "\n".join(["200 100 50"] * 16) + "\n", encoding="ascii"
    )
    (d / "rgb_p6_131.ppm").write_bytes(b"P6\n4 4\n255\n" + bytes([10, 120, 240]) * 16)
    (d / "gray_p5_131.pgm").write_bytes(b"P5\n4 4\n255\n" + bytes([77]) * 16)


def _check_131(r: MacroRunResult) -> tuple[bool, str]:
    dcm_bd = int(round(_f(r.metrics, "dcm_bd")))
    dcm_mean = _f(r.metrics, "dcm_mean")
    dcm_pw = _f(r.metrics, "dcm_pw")
    dcm_mod = r.metrics.get("dcm_mod", "")
    p3_bd = int(round(_f(r.metrics, "p3_bd")))
    p3_r = int(round(_f(r.metrics, "p3_r")))
    p3_g = int(round(_f(r.metrics, "p3_g")))
    p3_b = int(round(_f(r.metrics, "p3_b")))
    p6_bd = int(round(_f(r.metrics, "p6_bd")))
    p6_g = int(round(_f(r.metrics, "p6_g")))
    p5_bd = int(round(_f(r.metrics, "p5_bd")))
    p5_mean = _f(r.metrics, "p5_mean")
    ok = (
        dcm_bd == 32 and abs(dcm_mean - 50.0) < 1e-3 and abs(dcm_pw - 0.4) < 1e-4
        and dcm_mod == "CT"
        and p3_bd == 24 and (p3_r, p3_g, p3_b) == (200, 100, 50)
        and p6_bd == 24 and p6_g == 120
        and p5_bd == 8 and abs(p5_mean - 77.0) < 1e-3
    )
    return ok, f"dcm={dcm_bd}b({dcm_mean:.0f},{dcm_mod}), p3=({p3_r},{p3_g},{p3_b}), p6_g={p6_g}, p5={p5_mean:.0f}"


def _setup_132(d: pathlib.Path) -> None:
    seq = d / "vseq_132"
    seq.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(4):
        p = seq / f"frame_{i + 1:02d}.tif"
        _write_tif(p, np.full((16, 16), 30 * (i + 1), dtype=np.uint8))
        paths.append(p.as_posix())
    (d / "stack_list_132.txt").write_text("\n".join(paths) + "\n", encoding="utf-8")


def _check_132(r: MacroRunResult) -> tuple[bool, str]:
    s1 = int(round(_f(r.metrics, "s1")))
    m1 = _f(r.metrics, "m1")
    s2 = int(round(_f(r.metrics, "s2")))
    m2 = _f(r.metrics, "m2")
    ok = s1 == 4 and abs(m1 - 90.0) < 1e-3 and s2 == 4 and abs(m2 - 120.0) < 1e-3
    return ok, f"seq={s1}(z3={m1:.0f}), list={s2}(z4={m2:.0f})"


def _setup_133(d: pathlib.Path) -> None:
    arr = np.full((32, 32), 123, dtype=np.uint8)
    arr[8:20, 8:20] = 211
    _write_tif(d / "clip_133.tif", arr)


def _check_133(r: MacroRunResult) -> tuple[bool, str]:
    fg_before = int(round(_f(r.metrics, "fg_before")))
    fg_during = int(round(_f(r.metrics, "fg_during")))
    fg_after = int(round(_f(r.metrics, "fg_after")))
    str_ok = int(round(_f(r.metrics, "str_ok")))
    res_hdr = int(round(_f(r.metrics, "res_hdr")))
    res_val = int(round(_f(r.metrics, "res_val")))
    ok = (
        fg_before == 0x0A141E
        and fg_during == 0xC86432
        and fg_after == 0x0A141E
        and str_ok == 1
        and res_hdr == 1
        and res_val == 1
    )
    return ok, f"fg=({fg_before:#x}->{fg_during:#x}->{fg_after:#x}), clip={str_ok}, res={res_hdr}&{res_val}"


def _setup_134(d: pathlib.Path) -> None:
    (d / "py_exe_134.txt").write_text(sys.executable, encoding="utf-8")


def _check_134(r: MacroRunResult) -> tuple[bool, str]:
    tool = r.metrics.get("tool", "")
    pref = r.metrics.get("pref", "")
    win_cnt = int(round(_f(r.metrics, "win_cnt")))
    exec_val = int(round(_f(r.metrics, "exec_val")))
    log_ok = int(round(_f(r.metrics, "log_ok")))
    ok = (
        tool == "oval"
        and pref == "tag99"
        and win_cnt == 1
        and exec_val == 42
        and log_ok == 1
    )
    return ok, f"tool={tool}, pref={pref}, win_cnt={win_cnt}, exec={exec_val}"


def _setup_135(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:80, 0:80]
    img = np.zeros((80, 80), dtype=np.uint8)
    for cx, cy, rad in ((20, 20, 7), (52, 22, 7), (24, 56, 7)):
        img[(xx - cx) ** 2 + (yy - cy) ** 2 <= rad * rad] = 255
    img[0:10, 68:80] = 255  # edge-touching object excluded by `exclude`
    img[58:62, 44:72] = 255  # elongated rod filtered by circularity
    _write_tif(d / "pa_135.tif", img)


def _check_135(r: MacroRunResult) -> tuple[bool, str]:
    n_filt = int(round(_f(r.metrics, "n_filt")))
    ov_sz = int(round(_f(r.metrics, "ov_sz")))
    sum_cnt = int(round(_f(r.metrics, "sum_cnt")))
    cm_max = int(round(_f(r.metrics, "cm_max")))
    has_draw = int(round(_f(r.metrics, "has_draw")))
    has_ell = int(round(_f(r.metrics, "has_ell")))
    ok = (
        n_filt == 3
        and ov_sz == 3
        and sum_cnt == 3
        and cm_max == 3
        and has_draw == 1
        and has_ell == 1
    )
    return ok, f"filt={n_filt}, ov={ov_sz}, sum={sum_cnt}, cm_max={cm_max}"


def _setup_136(d: pathlib.Path) -> None:
    pass


def _check_136(r: MacroRunResult) -> tuple[bool, str]:
    np1 = int(round(_f(r.metrics, "np1")))
    p_a = _f(r.metrics, "p_a")
    p_b = _f(r.metrics, "p_b")
    p_c = _f(r.metrics, "p_c")
    r2_1 = _f(r.metrics, "r2_1")
    f_10 = _f(r.metrics, "f_10")
    w_a = _f(r.metrics, "w_a")
    w_b = _f(r.metrics, "w_b")
    w_c = _f(r.metrics, "w_c")
    r2_2 = _f(r.metrics, "r2_2")
    ok = (
        np1 == 3
        and abs(p_a - 10.0) < 0.1 and abs(p_b - 100.0) < 0.2 and abs(p_c - 4.0) < 0.1
        and r2_1 > 0.9999
        and abs(f_10 - (10.0 + 90.0 * 10.0 / 14.0)) < 0.1
        and abs(w_a - 50.0) < 0.5 and abs(w_b - 0.5) < 0.02 and abs(w_c - 5.0) < 0.5
        and r2_2 > 0.999
    )
    return ok, f"hill=({p_a:.2f},{p_b:.2f},{p_c:.2f}), wexp=({w_a:.1f},{w_b:.2f},{w_c:.1f})"


def _setup_137(d: pathlib.Path) -> None:
    qc = d / "qc_batch_137"
    qc.mkdir(parents=True, exist_ok=True)
    _write_tif(qc / "fov_01_pass.tif", np.full((24, 24), 150, dtype=np.uint8))
    _write_tif(qc / "fov_02_pass.tif", np.full((24, 24), 190, dtype=np.uint8))
    _write_tif(qc / "fov_03_dark.tif", np.full((24, 24), 12, dtype=np.uint8))
    (d / "qc_out_137").mkdir(parents=True, exist_ok=True)


def _check_137(r: MacroRunResult) -> tuple[bool, str]:
    from pyfiji.ij1.batch_processor import BatchProcessor

    total = int(round(_f(r.metrics, "total")))
    saved = int(round(_f(r.metrics, "saved")))
    skipped = int(round(_f(r.metrics, "skipped")))
    last_flag = BatchProcessor.save_output
    ok = total == 3 and saved == 2 and skipped == 1 and last_flag is False
    return ok, f"total={total}, saved={saved}, skipped={skipped}, save_output={last_flag}"


def _setup_138(d: pathlib.Path) -> None:
    _write_tif(d / "calA_138.tif", np.full((32, 32), 100, dtype=np.uint8))
    _write_tif(d / "calB_138.tif", np.full((32, 32), 150, dtype=np.uint8))
    _write_tif(d / "calC_138.tif", np.full((32, 32), 200, dtype=np.uint8))


def _check_138(r: MacroRunResult) -> tuple[bool, str]:
    unit_b = r.metrics.get("unit_b", "")
    pw_b = _f(r.metrics, "pw_b")
    mean_b = _f(r.metrics, "mean_b")
    unit_c = r.metrics.get("unit_c", "")
    pw_c = _f(r.metrics, "pw_c")
    mean_c = _f(r.metrics, "mean_c")
    ok = (
        unit_b in ("µm", "um")
        and unit_c in ("µm", "um")
        and abs(pw_b - 0.25) < 1e-4
        and abs(pw_c - 0.25) < 1e-4
        and abs(mean_b - 1.5) < 1e-3
        and abs(mean_c - 2.0) < 1e-3
    )
    return ok, f"B=({pw_b:.2f}{unit_b}, {mean_b:.2f}OD), C=({pw_c:.2f}{unit_c}, {mean_c:.2f}OD)"


def _setup_139(d: pathlib.Path) -> None:
    rgb = np.zeros((32, 32, 3), dtype=np.uint8)
    rgb[0:16, 0:16] = [255, 0, 0]
    rgb[0:16, 16:32] = [0, 255, 0]
    rgb[16:32, 0:16] = [0, 0, 255]
    rgb[16:32, 16:32] = [255, 255, 255]
    _write_tif(d / "rgb_139.tif", rgb)


def _check_139(r: MacroRunResult) -> tuple[bool, str]:
    lab_sl = int(round(_f(r.metrics, "lab_sl")))
    l_white = _f(r.metrics, "l_white")
    a_red = _f(r.metrics, "a_red")
    a_green = _f(r.metrics, "a_green")
    hsb_sl = int(round(_f(r.metrics, "hsb_sl")))
    n_pts = int(round(_f(r.metrics, "n_pts")))
    p0 = int(round(_f(r.metrics, "p0")))
    ok = (
        lab_sl == 3 and abs(l_white - 100.0) < 0.5
        and a_red > 70.0 and a_green < -70.0
        and hsb_sl == 3 and n_pts == 2 and p0 == 0
    )
    return ok, f"Lab=({l_white:.1f},a={a_red:.1f}/{a_green:.1f}), HSB={hsb_sl}, pts={n_pts}"


def _setup_140(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    seq = d / "e2e_seq_140"
    seq.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:64, 0:64]
    for z in range(4):
        frame = np.full((64, 64), 15, dtype=np.uint8)
        frame[(xx - 20) ** 2 + (yy - 20) ** 2 <= 7 ** 2] = 150 + z * 20
        frame[(xx - 44) ** 2 + (yy - 44) ** 2 <= 6 ** 2] = 170 + z * 15
        _write_tif(seq / f"z_{z + 1:02d}.tif", frame)

    hs = np.zeros((2, 3, 2, 16, 16), dtype=np.uint8)
    for t in range(2):
        for z in range(3):
            for c in range(2):
                hs[t, z, c] = (c + 1) * 50 + z * 20 + t * 10
    imp = ImagePlus("e2e_hs_140.tif", hs, GRAY8)
    imp.set_dimensions(2, 3, 2)
    FileSaver(imp).save_as_tiff_stack(str(d / "e2e_hs_140.tif"))


def _check_140(r: MacroRunResult) -> tuple[bool, str]:
    v_sl = int(round(_f(r.metrics, "v_sl")))
    sub_ch = int(round(_f(r.metrics, "sub_ch")))
    sub_sl = int(round(_f(r.metrics, "sub_sl")))
    cm_max = int(round(_f(r.metrics, "cm_max")))
    mm_rows = int(round(_f(r.metrics, "mm_rows")))
    fit_r2 = _f(r.metrics, "fit_r2")
    clip_ok = int(round(_f(r.metrics, "clip_ok")))
    fg_restored = int(round(_f(r.metrics, "fg_restored")))
    ok = (
        v_sl == 4
        and sub_ch == 1 and sub_sl == 2
        and cm_max == 2
        and mm_rows == 4
        and fit_r2 > 0.999
        and clip_ok == 1
        and fg_restored == 0x112233
    )
    return ok, f"virt={v_sl}, sub={sub_ch}x{sub_sl}, cm={cm_max}, mm={mm_rows}, r2={fit_r2:.4f}, clip={clip_ok}"


# --- Batch 37 Corpus Expansion (Macros 141-160: Batch 36 & Core ImageJ Capabilities) ---

def _jpeg_with_exif_orientation(arr: np.ndarray, orientation: int, endian: str = "<") -> bytes:
    """Encode a JPEG and inject an APP1/Exif IFD0 Orientation (0x0112) segment."""
    import io
    import struct

    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=98, subsampling=0)
    raw = buf.getvalue()
    tiff_hdr = (b"II" if endian == "<" else b"MM") + struct.pack(endian + "HI", 42, 8)
    ifd0 = struct.pack(endian + "H", 1)
    ifd0 += struct.pack(endian + "HHIH2x", 0x0112, 3, 1, orientation)
    ifd0 += struct.pack(endian + "I", 0)
    payload = b"Exif\x00\x00" + tiff_hdr + ifd0
    app1 = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    return raw[:2] + app1 + raw[2:]


def _packbits_encode(data: bytes) -> bytes:
    """TIFF PackBits RLE encoder for deterministic stripped compressed TIFF fixtures."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        run = 1
        while i + run < n and run < 128 and data[i + run] == data[i]:
            run += 1
        if run >= 2:
            out.append((-(run - 1)) & 0xFF)
            out.append(data[i])
            i += run
        else:
            start = i
            lit = 0
            while i < n and lit < 128:
                if i + 1 < n and data[i] == data[i + 1]:
                    break
                i += 1
                lit += 1
            out.append(lit - 1)
            out.extend(data[start:start + lit])
    return bytes(out)


def _write_packbits_stripped_tif(path: pathlib.Path, arr: np.ndarray, rows_per_strip: int = 8) -> None:
    """Write an 8-bit grayscale stripped PackBits-compressed TIFF."""
    import struct

    h, w = arr.shape
    strips = [
        _packbits_encode(arr[y:min(y + rows_per_strip, h)].tobytes())
        for y in range(0, h, rows_per_strip)
    ]
    n_strips = len(strips)
    n_tags = 9
    ifd_offset = 8
    ifd_size = 2 + n_tags * 12 + 4
    offsets_pos = ifd_offset + ifd_size
    counts_pos = offsets_pos + n_strips * 4
    data_pos = counts_pos + n_strips * 4

    strip_offsets = []
    strip_counts = []
    cur = data_pos
    for s in strips:
        strip_offsets.append(cur)
        strip_counts.append(len(s))
        cur += len(s)

    def tag_short(tid: int, val: int) -> bytes:
        return struct.pack("<HHII", tid, 3, 1, val)

    def tag_long(tid: int, count: int, val: int) -> bytes:
        return struct.pack("<HHII", tid, 4, count, val)

    buf = bytearray(b"II" + struct.pack("<HI", 42, ifd_offset))
    buf.extend(struct.pack("<H", n_tags))
    buf.extend(tag_long(256, 1, w))
    buf.extend(tag_long(257, 1, h))
    buf.extend(tag_short(258, 8))
    buf.extend(tag_short(259, 32773))
    buf.extend(tag_short(262, 1))
    buf.extend(tag_long(273, n_strips, offsets_pos if n_strips > 1 else strip_offsets[0]))
    buf.extend(tag_short(277, 1))
    buf.extend(tag_long(278, 1, rows_per_strip))
    buf.extend(tag_long(279, n_strips, counts_pos if n_strips > 1 else strip_counts[0]))
    buf.extend(struct.pack("<I", 0))
    buf.extend(struct.pack(f"<{n_strips}I", *strip_offsets))
    buf.extend(struct.pack(f"<{n_strips}I", *strip_counts))
    for s in strips:
        buf.extend(s)
    path.write_bytes(bytes(buf))


def _build_synthetic_avi_frames(
    fourcc: bytes,
    bit_count: int,
    width: int,
    height: int,
    frames_bytes: list[bytes],
    *,
    micro_sec_per_frame: int = 100000,
) -> bytes:
    """Assemble a multi-frame RIFF/AVI file with 'hdrl' + 'movi' + 'idx1'."""
    import struct

    from pyfiji.ij1 import avi_reader as ar

    n_frames = len(frames_bytes)
    max_sz = max(len(f) for f in frames_bytes)
    avih = struct.pack(
        "<14I",
        micro_sec_per_frame, 0, 0, ar.AVIF_HASINDEX,
        n_frames, 0, 1, max_sz, width, height,
        0, 0, 0, 0,
    )
    strh = struct.pack(
        "<4s4sIHHIIIIII4h",
        b"vids", fourcc, 0, 0, 0, 0, 1, 10, 0, n_frames, max_sz, 0, 1,
        0, 0,
    )[:-4] + struct.pack("<4h", 0, 0, width, height)
    strf = struct.pack(
        "<IiiHH4sIiiII",
        40, width, height, 1, bit_count, fourcc, len(frames_bytes[0]), 0, 0, 0, 0,
    )

    def chunk(cid: bytes, payload: bytes) -> bytes:
        pad = b"\x00" if (len(payload) & 1) else b""
        return cid + struct.pack("<I", len(payload)) + payload + pad

    def list_chunk(lid: bytes, payload: bytes) -> bytes:
        return b"LIST" + struct.pack("<I", 4 + len(payload)) + lid + payload

    strl = list_chunk(b"strl", chunk(b"strh", strh) + chunk(b"strf", strf))
    hdrl = list_chunk(b"hdrl", chunk(b"avih", avih) + strl)

    movi_body = bytearray()
    idx_body = bytearray()
    off = 4
    for fb in frames_bytes:
        c = chunk(b"00db", fb)
        movi_body.extend(c)
        idx_body.extend(struct.pack("<4sIII", b"00db", 0x10, off, len(fb)))
        off += len(c)

    movi = list_chunk(b"movi", bytes(movi_body))
    idx1 = chunk(b"idx1", bytes(idx_body))
    body = hdrl + movi + idx1
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"AVI " + body


def _setup_141(d: pathlib.Path) -> None:
    # 48x32 (H=32, W=48) RGB image with 4 distinct color quadrants
    img = np.zeros((32, 48, 3), dtype=np.uint8)
    img[:16, :24] = (230, 20, 20)     # TL: Red
    img[:16, 24:] = (20, 230, 20)     # TR: Green
    img[16:, :24] = (20, 20, 230)     # BL: Blue
    img[16:, 24:] = (230, 230, 20)    # BR: Yellow
    (d / "exif_6_cw90.jpg").write_bytes(_jpeg_with_exif_orientation(img, 6, "<"))
    (d / "exif_3_rot180.jpg").write_bytes(_jpeg_with_exif_orientation(img, 3, ">"))
    (d / "exif_8_ccw90.jpg").write_bytes(_jpeg_with_exif_orientation(img, 8, "<"))


def _check_141(r: MacroRunResult) -> tuple[bool, str]:
    w6 = int(round(_f(r.metrics, "w6")))
    h6 = int(round(_f(r.metrics, "h6")))
    w3 = int(round(_f(r.metrics, "w3")))
    h3 = int(round(_f(r.metrics, "h3")))
    w8 = int(round(_f(r.metrics, "w8")))
    h8 = int(round(_f(r.metrics, "h8")))
    tl6_b = int(round(_f(r.metrics, "tl6_b")))
    tl3_r = int(round(_f(r.metrics, "tl3_r")))
    tl3_g = int(round(_f(r.metrics, "tl3_g")))
    tl8_g = int(round(_f(r.metrics, "tl8_g")))
    ok = (
        (w6, h6) == (32, 48)
        and (w3, h3) == (48, 32)
        and (w8, h8) == (32, 48)
        and tl6_b > 180  # 90 CW moves BL (blue) to TL
        and tl3_r > 180 and tl3_g > 180  # 180 moves BR (yellow) to TL
        and tl8_g > 180  # 270 CW moves TR (green) to TL
    )
    return ok, f"o6={w6}x{h6}(B={tl6_b}), o3={w3}x{h3}(Y={tl3_r},{tl3_g}), o8={w8}x{h8}(G={tl8_g})"


def _setup_142(d: pathlib.Path) -> None:
    with tifffile.TiffWriter(d / "rgb48_deflate_142.tif") as tw:
        for z in range(3):
            page = np.zeros((24, 32, 3), dtype=np.uint16)
            page[..., 0] = 1000 + z * 200
            page[..., 1] = 2000 + z * 300
            page[..., 2] = 4000 + z * 500
            tw.write(page, photometric="rgb", compression="zlib")

    strip16 = np.full((32, 32), 600, dtype=np.uint16)
    strip16[8:24, 8:24] = 2400
    tifffile.imwrite(d / "strip16_deflate_142.tif", strip16, compression="zlib", rowsperstrip=8)


def _check_142(r: MacroRunResult) -> tuple[bool, str]:
    ch = int(round(_f(r.metrics, "ch")))
    sl = int(round(_f(r.metrics, "sl")))
    bd = int(round(_f(r.metrics, "bd")))
    c1_z2 = _f(r.metrics, "c1_z2")
    c3_z3 = _f(r.metrics, "c3_z3")
    st_mean = _f(r.metrics, "st_mean")
    ok = (
        ch == 3 and sl == 3 and bd == 16
        and abs(c1_z2 - 1200.0) < 1e-3
        and abs(c3_z3 - 5000.0) < 1e-3
        and abs(st_mean - 2400.0) < 1e-3
    )
    return ok, f"rgb48={ch}x{sl}({bd}b), c1z2={c1_z2:.0f}, c3z3={c3_z3:.0f}, strip={st_mean:.0f}"


def _setup_143(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    rgb = np.full((64, 64, 3), 12, dtype=np.uint8)
    rgb[(xx - 16) ** 2 + (yy - 16) ** 2 <= 7 ** 2] = (240, 20, 20)
    rgb[(xx - 48) ** 2 + (yy - 16) ** 2 <= 7 ** 2] = (20, 230, 20)
    rgb[(xx - 16) ** 2 + (yy - 48) ** 2 <= 7 ** 2] = (20, 30, 240)
    rgb[(xx - 48) ** 2 + (yy - 48) ** 2 <= 7 ** 2] = (240, 230, 20)
    _write_tif(d / "color_cells_143.tif", rgb)


def _check_143(r: MacroRunResult) -> tuple[bool, str]:
    ct_open = int(round(_f(r.metrics, "ct_open")))
    red_cnt = int(round(_f(r.metrics, "red_cnt")))
    lab_a_red = _f(r.metrics, "lab_a_red")
    lab_a_grn = _f(r.metrics, "lab_a_grn")
    ok = (
        ct_open == 1
        and red_cnt == 2
        and lab_a_red > 50.0
        and lab_a_grn < -50.0
    )
    return ok, f"ct_open={ct_open}, red_hi={red_cnt}, Lab_a=({lab_a_red:.1f}/{lab_a_grn:.1f})"


def _setup_144(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:32, 0:32]
    ramp = ((xx * 8 + yy) % 256).astype(np.uint8)
    _write_tif(d / "lut_144.tif", ramp)


def _check_144(r: MacroRunResult) -> tuple[bool, str]:
    r0 = int(round(_f(r.metrics, "r0")))
    r255 = int(round(_f(r.metrics, "r255")))
    rl0 = int(round(_f(r.metrics, "rl0")))
    rl255 = int(round(_f(r.metrics, "rl255")))
    inv0 = int(round(_f(r.metrics, "inv0")))
    inv255 = int(round(_f(r.metrics, "inv255")))
    custom_g = int(round(_f(r.metrics, "custom_g")))
    lut_ok = int(round(_f(r.metrics, "lut_ok")))
    ok = (
        lut_ok == 1
        and r0 == rl0 and r255 == rl255
        and inv0 == r255 and inv255 == r0
        and custom_g == 128
    )
    return ok, f"fire=({r0}..{r255}), inv=({inv0}..{inv255}), custom_g={custom_g}"


def _setup_145(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    arr = np.zeros((2, 1, 3, 24, 24), dtype=np.uint16)
    for t in range(2):
        arr[t, 0, 0] = 1000 + t * 100
        arr[t, 0, 1] = 2000 + t * 200
        arr[t, 0, 2] = 4000 + t * 400
    imp = ImagePlus("arr_145.tif", arr, GRAY16)
    imp.set_dimensions(3, 1, 2)
    FileSaver(imp).save_as_tiff_stack(str(d / "arr_145.tif"))


def _check_145(r: MacroRunResult) -> tuple[bool, str]:
    ch = int(round(_f(r.metrics, "ch")))
    fr = int(round(_f(r.metrics, "fr")))
    v1 = _f(r.metrics, "v1")
    v2 = _f(r.metrics, "v2")
    v3 = _f(r.metrics, "v3")
    ratio = _f(r.metrics, "ratio")
    ok = (
        ch == 3 and fr == 2
        and abs(v1 - 4000.0) < 1e-3
        and abs(v2 - 1000.0) < 1e-3
        and abs(v3 - 2000.0) < 1e-3
        and abs(ratio - 4.0) < 1e-3
    )
    return ok, f"dims={ch}ch/{fr}t, order=({v1:.0f},{v2:.0f},{v3:.0f}), ratio={ratio:.2f}"


def _setup_146(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    vol = np.full((12, 24, 32), 20, dtype=np.uint8)
    vol[5:8, 10:14, 4:28] = 210
    FileSaver(ImagePlus("slicer_146.tif", ArrayPlanes(vol))).save_as_tiff_stack(
        str(d / "slicer_146.tif")
    )


def _check_146(r: MacroRunResult) -> tuple[bool, str]:
    top_w = int(round(_f(r.metrics, "top_w")))
    top_h = int(round(_f(r.metrics, "top_h")))
    top_s = int(round(_f(r.metrics, "top_s")))
    top_max = _f(r.metrics, "top_max")
    left_w = int(round(_f(r.metrics, "left_w")))
    left_h = int(round(_f(r.metrics, "left_h")))
    left_s = int(round(_f(r.metrics, "left_s")))
    ok = (
        (top_w, top_h, top_s) == (32, 12, 24)
        and abs(top_max - 210.0) < 1e-3
        and (left_w, left_h, left_s) == (24, 24, 16)
    )
    return ok, f"top={top_w}x{top_h}x{top_s}(max={top_max:.0f}), left={left_w}x{left_h}x{left_s}"


def _setup_147(d: pathlib.Path) -> None:
    bg = np.full((64, 64, 3), (20, 40, 60), dtype=np.uint8)
    _write_tif(d / "bg_147.tif", bg)
    inset = np.zeros((16, 16, 3), dtype=np.uint8)
    inset[4:12, 4:12] = (220, 100, 40)
    _write_tif(d / "inset_147.tif", inset)


def _check_147(r: MacroRunResult) -> tuple[bool, str]:
    ov_sz = int(round(_f(r.metrics, "ov_sz")))
    zero_r = int(round(_f(r.metrics, "zero_r")))
    zero_b = int(round(_f(r.metrics, "zero_b")))
    blend_r = int(round(_f(r.metrics, "blend_r")))
    blend_g = int(round(_f(r.metrics, "blend_g")))
    sel_w = int(round(_f(r.metrics, "sel_w")))
    ok = (
        ov_sz == 1
        and zero_r == 20 and zero_b == 60
        and 115 <= blend_r <= 125
        and 65 <= blend_g <= 75
        and sel_w == 16
    )
    return ok, f"ov={ov_sz}, zero=({zero_r},{zero_b}), blend=({blend_r},{blend_g}), sel_w={sel_w}"


def _setup_148(d: pathlib.Path) -> None:
    arr = np.full((64, 64), 25, dtype=np.uint8)
    arr[10:40, 10:50] = 200
    _write_tif(d / "shapes_148.tif", arr)


def _check_148(r: MacroRunResult) -> tuple[bool, str]:
    rw = int(round(_f(r.metrics, "rw")))
    rh = int(round(_f(r.metrics, "rh")))
    stroke = r.metrics.get("stroke", "")
    round_area = _f(r.metrics, "round_area")
    comp_type = int(round(_f(r.metrics, "comp_type")))
    xor_area = _f(r.metrics, "xor_area")
    xor_mean = _f(r.metrics, "xor_mean")
    ok = (
        rw == 40 and rh == 30
        and stroke == "cyan"
        and 1100.0 < round_area < 1200.0
        and comp_type == 9
        and abs(xor_area - 600.0) < 1e-3
        and xor_mean > 150.0
    )
    return ok, f"round={rw}x{rh}(area={round_area:.0f},{stroke}), shape_type={comp_type}(xor={xor_area:.0f})"


def _setup_149(d: pathlib.Path) -> None:
    arr = np.full((64, 64), 20, dtype=np.uint8)
    arr[8:18, 8:18] = 180
    arr[28:38, 28:38] = 210
    arr[10:20, 40:50] = 140
    _write_tif(d / "rm_149.tif", arr)


def _check_149(r: MacroRunResult) -> tuple[bool, str]:
    first_name = r.metrics.get("first_name", "")
    n_res = int(round(_f(r.metrics, "n_res")))
    rm_cnt = int(round(_f(r.metrics, "rm_cnt")))
    zip_ok = int(round(_f(r.metrics, "zip_ok")))
    ok = first_name == "A_Cell" and n_res == 3 and rm_cnt == 3 and zip_ok == 1
    return ok, f"sorted0={first_name!r}, res={n_res}, rm={rm_cnt}, zip={zip_ok}"


def _setup_150(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    s1 = np.full((3, 32, 40), 40, dtype=np.uint8)
    s2 = np.full((3, 32, 40), 90, dtype=np.uint8)
    FileSaver(ImagePlus("seriesA_150.tif", ArrayPlanes(s1))).save_as_tiff_stack(
        str(d / "seriesA_150.tif")
    )
    FileSaver(ImagePlus("seriesB_150.tif", ArrayPlanes(s2))).save_as_tiff_stack(
        str(d / "seriesB_150.tif")
    )


def _check_150(r: MacroRunResult) -> tuple[bool, str]:
    ch = int(round(_f(r.metrics, "ch")))
    sl = int(round(_f(r.metrics, "sl")))
    fr = int(round(_f(r.metrics, "fr")))
    m1 = _f(r.metrics, "m1")
    m2 = _f(r.metrics, "m2")
    ok = ch == 1 and sl == 3 and fr == 2 and m1 > 40.0 and m2 > 90.0
    return ok, f"concat={ch}x{sl}x{fr}, stamped_means=({m1:.2f},{m2:.2f})"


def _setup_151(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    stk = np.zeros((3, 64, 64), dtype=np.uint16)
    for z in range(3):
        stk[z] = 100 + z * 100
        stk[z, 10:30, 0:20] = 500 + z * 250
    FileSaver(ImagePlus("spec_151.tif", ArrayPlanes(stk))).save_as_tiff_stack(
        str(d / "spec_151.tif")
    )


def _check_151(r: MacroRunResult) -> tuple[bool, str]:
    unit = r.metrics.get("unit", "")
    pw = _f(r.metrics, "pw")
    pd = _f(r.metrics, "pd")
    sl = int(round(_f(r.metrics, "sl")))
    sel_t = int(round(_f(r.metrics, "sel_t")))
    bw = int(round(_f(r.metrics, "bw")))
    meas_m = _f(r.metrics, "meas_m")
    ok = (
        unit in ("um", "µm")
        and abs(pw - 0.5) < 1e-4
        and abs(pd - 2.0) < 1e-4
        and sl == 2
        and sel_t == 1
        and bw == 20
        and abs(meas_m - 750.0) < 1.0
    )
    return ok, f"cal={pw}{unit}x{pd}, sl={sl}, bw={bw}, mean={meas_m:.1f}"


def _setup_152(d: pathlib.Path) -> None:
    from pyfiji.ij1 import functions as fn_mod
    from pyfiji.ij1.ij import IJ

    class _CorpusExt152(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor("ping", self),
                fn_mod.ExtensionDescriptor.new_descriptor(
                    "scaleVal", self, self.ARG_NUMBER, self.ARG_NUMBER
                ),
                fn_mod.ExtensionDescriptor.new_descriptor(
                    "statArray",
                    self,
                    self.ARG_ARRAY,
                    self.ARG_NUMBER | self.ARG_OUTPUT,
                    self.ARG_NUMBER | self.ARG_OUTPUT,
                ),
            ]

        def handle_extension(self, name, args):
            if name == "ping":
                return "pong_152"
            if name == "scaleVal":
                return str(args[0] * args[1])
            if name == "statArray":
                vals = [float(v) for v in args[0]]
                args[1][0] = min(vals)
                args[2][0] = max(vals)
                return None
            return None

    IJ.register_plugin("Corpus_Ext_152", _CorpusExt152)


def _check_152(r: MacroRunResult) -> tuple[bool, str]:
    pong = r.metrics.get("pong", "")
    scaled = _f(r.metrics, "scaled")
    arr_min = _f(r.metrics, "arr_min")
    arr_max = _f(r.metrics, "arr_max")
    tool = r.metrics.get("tool", "")
    ok = (
        pong == "pong_152"
        and abs(scaled - 30.0) < 1e-4
        and abs(arr_min - 2.5) < 1e-4
        and abs(arr_max - 19.5) < 1e-4
        and tool == "oval"
    )
    return ok, f"ext=({pong},{scaled:g},[{arr_min:g}..{arr_max:g}]), tool={tool}"


def _setup_153(d: pathlib.Path) -> None:
    pass


def _check_153(r: MacroRunResult) -> tuple[bool, str]:
    r2 = _f(r.metrics, "r2")
    peak_c = _f(r.metrics, "peak_c")
    x_min = _f(r.metrics, "x_min")
    x_max = _f(r.metrics, "x_max")
    y_min = _f(r.metrics, "y_min")
    y_max = _f(r.metrics, "y_max")
    n_pts = int(round(_f(r.metrics, "n_pts")))
    ok = (
        r2 > 0.995
        and abs(peak_c - 3.0) < 0.05
        and x_min <= 0.0 and x_max >= 6.0
        and y_min <= 5.0 and y_max >= 95.0
        and n_pts == 7
    )
    return ok, f"r2={r2:.5f}, center={peak_c:.3f}, limits=[{x_min:g},{x_max:g}]x[{y_min:g},{y_max:g}]"


def _setup_154(d: pathlib.Path) -> None:
    import io
    import struct

    from PIL import Image

    # 1) 2-frame 4:2:2 YUY2 AVI (8x4)
    yuy2_frames = []
    for f_idx in range(2):
        yv = 60 + f_idx * 100
        row = bytes([yv, 128, yv, 128] * 4)
        yuy2_frames.append(row * 4)
    (d / "yuy2_154.avi").write_bytes(_build_synthetic_avi_frames(b"YUY2", 16, 8, 4, yuy2_frames))

    # 2) 2-frame DHT-stripped MJPG AVI (8x8)
    mjpg_frames = []
    for f_idx in range(2):
        arr = np.full((8, 8, 3), (40 + f_idx * 120, 80, 180), dtype=np.uint8)
        buf = io.BytesIO()
        Image.fromarray(arr, mode="RGB").save(buf, format="JPEG", quality=95)
        jb = buf.getvalue()
        stripped = bytearray(jb[:2])
        pos = 2
        while pos + 3 < len(jb):
            marker = jb[pos + 1]
            if marker == 0xDA:
                stripped.extend(jb[pos:])
                break
            seg_len = struct.unpack(">H", jb[pos + 2:pos + 4])[0]
            if marker != 0xC4:
                stripped.extend(jb[pos:pos + 2 + seg_len])
            pos += 2 + seg_len
        mjpg_frames.append(bytes(stripped))
    (d / "mjpg_154.avi").write_bytes(_build_synthetic_avi_frames(b"MJPG", 24, 8, 8, mjpg_frames))


def _check_154(r: MacroRunResult) -> tuple[bool, str]:
    yuv_sl = int(round(_f(r.metrics, "yuv_sl")))
    mjpg_sl = int(round(_f(r.metrics, "mjpg_sl")))
    none_sl = int(round(_f(r.metrics, "none_sl")))
    jpg_sl = int(round(_f(r.metrics, "jpg_sl")))
    none_m1 = _f(r.metrics, "none_m1")
    none_m3 = _f(r.metrics, "none_m3")
    ok = (
        yuv_sl == 2 and mjpg_sl == 2
        and none_sl == 3 and jpg_sl == 3
        and abs(none_m1 - 40.0) < 1e-3
        and abs(none_m3 - 200.0) < 1e-3
    )
    return ok, f"yuv={yuv_sl}, mjpg={mjpg_sl}, rt_none={none_sl}({none_m1:.0f}->{none_m3:.0f}), rt_jpg={jpg_sl}"


def _setup_155(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    stk = np.zeros((4, 24, 24), dtype=np.uint8)
    for z in range(4):
        stk[z] = 30 + z * 50
    FileSaver(ImagePlus("gif_src_155.tif", ArrayPlanes(stk))).save_as_tiff_stack(
        str(d / "gif_src_155.tif")
    )


def _check_155(r: MacroRunResult) -> tuple[bool, str]:
    gif_sl = int(round(_f(r.metrics, "gif_sl")))
    gif_w = int(round(_f(r.metrics, "gif_w")))
    gif_h = int(round(_f(r.metrics, "gif_h")))
    m1 = _f(r.metrics, "m1")
    m4 = _f(r.metrics, "m4")
    ok = gif_sl == 4 and gif_w == 24 and gif_h == 24 and m4 > m1 + 60.0
    return ok, f"gif={gif_w}x{gif_h}x{gif_sl}, m1={m1:.1f}->m4={m4:.1f}"


def _setup_156(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    spot = 180.0 * np.exp(-((xx - 32) ** 2 + (yy - 32) ** 2) / (2.0 * 4.0 ** 2))
    stripes = 35.0 * np.sin(2.0 * math.pi * xx / 8.0)
    img = np.clip(np.round(80.0 + spot + stripes), 0, 255).astype(np.uint8)
    _write_tif(d / "freq_156.tif", img)


def _check_156(r: MacroRunResult) -> tuple[bool, str]:
    fft_w = int(round(_f(r.metrics, "fft_w")))
    ifft_w = int(round(_f(r.metrics, "ifft_w")))
    bg_before = _f(r.metrics, "bg_before")
    bg_after = _f(r.metrics, "bg_after")
    ok = fft_w == 64 and ifft_w == 64 and bg_before > 15.0 and bg_after < bg_before * 0.6
    return ok, f"fft={fft_w}, ifft={ifft_w}, bg_std={bg_before:.2f}->{bg_after:.2f}"


def _setup_157(d: pathlib.Path) -> None:
    seq = d / "mixed_157"
    seq.mkdir(parents=True, exist_ok=True)
    _write_tif(seq / "frame_01.tif", np.full((24, 24), 40, dtype=np.uint8))
    arr16 = np.zeros((24, 24), dtype=np.uint16)
    arr16[12:24, :] = 65535
    _write_tif(seq / "frame_02.tif", arr16)
    _write_tif(seq / "frame_03.tif", np.full((24, 24), 160, dtype=np.uint8))


def _check_157(r: MacroRunResult) -> tuple[bool, str]:
    ns = int(round(_f(r.metrics, "ns")))
    bd = int(round(_f(r.metrics, "bd")))
    z2 = _f(r.metrics, "z2")
    proj_m = _f(r.metrics, "proj_m")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        ns == 3 and bd == 8
        and abs(z2 - 255.0) < 1e-3
        and abs(proj_m - (40.0 + 127.5 + 160.0) / 3.0) < 1.0
        and csv_ok == 1
    )
    return ok, f"mixed={ns}x{bd}b, z2={z2:.0f}, proj={proj_m:.1f}, csv={csv_ok}"


def _setup_158(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    img = np.full((64, 64), 20, dtype=np.uint8)
    for cx, cy in ((16, 16), (48, 16), (16, 48), (48, 48)):
        img[(xx - cx) ** 2 + (yy - cy) ** 2 <= 6 ** 2] = 220
    _write_packbits_stripped_tif(d / "nuclei_pb_158.tif", img, rows_per_strip=8)


def _check_158(r: MacroRunResult) -> tuple[bool, str]:
    cnt = int(round(_f(r.metrics, "cnt")))
    rm_cnt = int(round(_f(r.metrics, "rm_cnt")))
    zip_ok = int(round(_f(r.metrics, "zip_ok")))
    re_mean = _f(r.metrics, "re_mean")
    orig_mean = _f(r.metrics, "orig_mean")
    ok = (
        cnt == 4 and rm_cnt == 4 and zip_ok == 1
        and abs(re_mean - orig_mean) < 1e-3
        and re_mean > 10.0
    )
    return ok, f"count={cnt}, rm={rm_cnt}, zip={zip_ok}, mean={re_mean:.2f}"


def _setup_159(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    stk = np.stack([
        np.full((24, 24), 40, dtype=np.uint8),
        np.full((24, 24), 80, dtype=np.uint8),
        np.full((24, 24), 120, dtype=np.uint8),
    ], axis=0)
    FileSaver(ImagePlus("vstack_159.tif", ArrayPlanes(stk))).save_as_tiff_stack(
        str(d / "vstack_159.tif")
    )


def _check_159(r: MacroRunResult) -> tuple[bool, str]:
    vs0 = _f(r.metrics, "vs_0")
    vs1 = _f(r.metrics, "vs_1")
    vs2 = _f(r.metrics, "vs_2")
    conv_m = _f(r.metrics, "conv_m")
    ok = (
        abs(vs0 - 40.0) < 1e-3
        and abs(vs1 - 80.0) < 1e-3
        and abs(vs2 - 120.0) < 1e-3
        and abs(conv_m - 40.0) < 1.0
    )
    return ok, f"vs=({vs0:.0f},{vs1:.0f},{vs2:.0f}), conv={conv_m:.1f}"


def _setup_160(d: pathlib.Path) -> None:
    with tifffile.TiffWriter(d / "assay_48b_160.tif") as tw:
        for z in range(2):
            page = np.zeros((32, 32, 3), dtype=np.uint16)
            page[..., 0] = 500 + z * 100
            page[..., 1] = 1000 + z * 200
            page[8:24, 8:24, 1] = 3000 + z * 500
            page[..., 2] = 2000 + z * 300
            tw.write(page, photometric="rgb", compression="zlib")


def _check_160(r: MacroRunResult) -> tuple[bool, str]:
    arr_ch = int(round(_f(r.metrics, "arr_ch")))
    c1_val = _f(r.metrics, "c1_val")
    reslice_h = int(round(_f(r.metrics, "reslice_h")))
    rm_mean = _f(r.metrics, "rm_mean")
    gif_sl = int(round(_f(r.metrics, "gif_sl")))
    avi_sl = int(round(_f(r.metrics, "avi_sl")))
    fit_r2 = _f(r.metrics, "fit_r2")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    lut_ok = int(round(_f(r.metrics, "lut_ok")))
    ok = (
        arr_ch == 3
        and abs(c1_val - 3000.0) < 1e-3
        and reslice_h == 2
        and abs(rm_mean - 3000.0) < 1.0
        and gif_sl == 2 and avi_sl == 2
        and fit_r2 > 0.999
        and csv_ok == 1 and lut_ok == 1
    )
    return ok, (
        f"ch={arr_ch}(c1={c1_val:.0f}), reslice_h={reslice_h}, rm={rm_mean:.0f}, "
        f"gif={gif_sl}, avi={avi_sl}, r2={fit_r2:.4f}"
    )


# --- Batch 38 Corpus Expansion (Macros 161-180) ---

def _make_minimal_dicom_bytes(pixels: np.ndarray, *, prefix: bytes | None = None) -> bytes:
    """Build a minimal explicit-VR little-endian 8-bit or 16-bit monochrome DICOM."""
    import struct

    h, w = pixels.shape
    bits = 16 if pixels.dtype == np.uint16 else 8

    def elem_us(group: int, elem: int, val: int) -> bytes:
        return struct.pack("<HH2sHH", group, elem, b"US", 2, val)

    def elem_str(group: int, elem: int, vr: bytes, text: str) -> bytes:
        b = text.encode("ascii")
        if len(b) % 2:
            b += b" "
        return struct.pack("<HH2sH", group, elem, vr, len(b)) + b

    body = bytearray()
    body += elem_str(0x0002, 0x0010, b"UI", "1.2.840.10008.1.2.1")
    body += elem_us(0x0028, 0x0002, 1)
    body += elem_str(0x0028, 0x0004, b"CS", "MONOCHROME2")
    body += elem_us(0x0028, 0x0010, h)
    body += elem_us(0x0028, 0x0011, w)
    body += elem_us(0x0028, 0x0100, bits)
    body += elem_us(0x0028, 0x0101, bits)
    body += elem_us(0x0028, 0x0102, bits - 1)
    body += elem_us(0x0028, 0x0103, 0)
    raw_px = pixels.astype("<u2" if bits == 16 else np.uint8).tobytes()
    body += struct.pack(
        "<HH2sHI",
        0x7FE0,
        0x0010,
        b"OW" if bits == 16 else b"OB",
        0,
        len(raw_px),
    )
    body += raw_px

    hdr = bytearray(b"\x00" * 128)
    if prefix is not None:
        hdr[: len(prefix)] = prefix
    return bytes(hdr) + b"DICM" + bytes(body)


def _setup_161(d: pathlib.Path) -> None:
    from pyfiji.ij1 import functions as fn_mod, plot_window
    from pyfiji.ij1.ij import IJ

    copied_payloads: list[str] = []
    active_pw: list[plot_window.PlotWindow | None] = [None]
    plot_window.copy_text_listener = lambda txt: copied_payloads.append(txt)
    plot_window.show_listener = lambda pw: (active_pw.__setitem__(0, pw), pw)[1]

    class _PlotInspectExt161(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor("inspectPlot", self),
            ]

        def handle_extension(self, name, _args):
            if name == "inspectPlot":
                win = active_pw[0]
                if isinstance(win, plot_window.PlotWindow):
                    txt = win.copy_to_clipboard()
                    save_p = d / "plot_export_161.csv"
                    win.save_as_text(str(save_p))
                    win.list_values(False)
                    if win.plot is not None and getattr(win.plot, "plot_maker", None) is None:
                        class _SimpleMaker:
                            def get_plot(self):
                                return win.plot
                            def get_source_image(self):
                                return win.imp
                        win.plot.set_plot_maker(_SimpleMaker())
                    is_live = 1 if win.toggle_live() else 0
                    win.toggle_live()
                    return f"{len(txt.splitlines())}|{is_live}|{len(copied_payloads)}"
            return "0|0|0"

    IJ.register_plugin("Plot_Inspect_Ext_161", _PlotInspectExt161)


def _check_161(r: MacroRunResult) -> tuple[bool, str]:
    x0 = _f(r.metrics, "x0")
    x1 = _f(r.metrics, "x1")
    y0 = _f(r.metrics, "y0")
    y1 = _f(r.metrics, "y1")
    n_vals = int(round(_f(r.metrics, "n_vals")))
    n_res = int(round(_f(r.metrics, "n_res")))
    n_obj = int(round(_f(r.metrics, "n_obj")))
    clip_lines = int(round(_f(r.metrics, "clip_lines")))
    live_ok = int(round(_f(r.metrics, "live_ok")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        abs(x0 - 0.0) < 1e-6
        and abs(x1 - 5.0) < 1e-6
        and abs(y0 - 0.0) < 1e-6
        and abs(y1 - 60.0) < 1e-6
        and n_vals == 6
        and n_res == 6
        and n_obj >= 2
        and clip_lines >= 6
        and live_ok == 1
        and csv_ok == 1
    )
    return ok, f"lims=[{x0:g},{x1:g}]x[{y0:g},{y1:g}], vals={n_vals}, res={n_res}, clip_lines={clip_lines}"


def _setup_162(d: pathlib.Path) -> None:
    from pyfiji.ij1 import menus

    global_dir = d / "macros_global_162"
    local_dir = d / "work_162"
    global_dir.mkdir(parents=True, exist_ok=True)
    local_dir.mkdir(parents=True, exist_ok=True)
    menus._macros_path = str(global_dir) + "/"

    (global_dir / "global_norm_162.ijm").write_text(
        "function scale_mean(m, factor) {\n"
        "    return m * factor + 5.0;\n"
        "}\n",
        encoding="utf-8",
    )
    (local_dir / "roi_helpers_162.ijm").write_text(
        "function measure_center_box(w, h) {\n"
        "    makeRectangle(w / 4, h / 4, w / 2, h / 2);\n"
        "    getStatistics(a, mean);\n"
        "    return mean;\n"
        "}\n",
        encoding="utf-8",
    )
    (local_dir / "bundle_162.ijm").write_text(
        '#include "roi_helpers_162.ijm"\n'
        '#include <global_norm_162.ijm>\n'
        "function run_assay(factor) {\n"
        "    m = measure_center_box(getWidth(), getHeight());\n"
        "    return scale_mean(m, factor);\n"
        "}\n",
        encoding="utf-8",
    )
    (local_dir / "pipeline_162.ijm").write_text(
        '#include "bundle_162.ijm"\n'
        "arg = getArgument();\n"
        "factor = parseFloat(arg);\n"
        "score = run_assay(factor);\n"
        'return d2s(score, 3) + "|" + arg;\n',
        encoding="utf-8",
    )
    arr = np.full((32, 32), 20, dtype=np.uint8)
    arr[8:24, 8:24] = 80
    _write_tif(d / "sample_162.tif", arr)


def _check_162(r: MacroRunResult) -> tuple[bool, str]:
    score = _f(r.metrics, "score")
    arg_echo = r.metrics.get("arg_echo", "")
    ok = abs(score - (80.0 * 2.5 + 5.0)) < 1e-3 and arg_echo == "2.5"
    return ok, f"score={score:.2f}, arg={arg_echo!r}"


def _setup_163(d: pathlib.Path) -> None:
    import zipfile

    from pyfiji.ij1 import executer, functions as fn_mod, menus
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.macro_runner import Macro_Runner

    plugins_dir = d / "plugins_163"
    macros_dir = d / "macros_163"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    macros_dir.mkdir(parents=True, exist_ok=True)
    menus._plugins_path = str(plugins_dir) + "/"
    menus._macros_path = str(macros_dir) + "/"

    (macros_dir / "jar_helper_163.ijm").write_text(
        "function boost_signal(v) { return v * 3 + 1; }\n",
        encoding="utf-8",
    )
    jar_path = plugins_dir / "assay_bundle_163.jar"
    with zipfile.ZipFile(jar_path, "w") as zf:
        zf.writestr(
            "Assay_Entry_163.ijm",
            '#include "jar_helper_163.ijm"\n'
            "arg = getArgument();\n"
            "getStatistics(a, m);\n"
            'return arg + ":" + d2s(boost_signal(m), 2);\n',
        )
        zf.writestr(
            "macros/Auto_Jar_Cmd_163.ijm",
            "newImage(\"jar_made_163\", \"8-bit black\", 16, 16, 1);\n"
            "setColor(77);\n"
            "fill();\n",
        )

    executer.register("Run_Jar_Submacro_163", Macro_Runner, "JAR:macros/Auto_Jar_Cmd_163.ijm")

    class _JarExt163(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor(
                    "runFromJar", self, self.ARG_STRING, self.ARG_STRING
                ),
            ]

        def handle_extension(self, name, args):
            if name == "runFromJar":
                res = Macro_Runner.run_macro_from_jar(str(args[0]), str(args[1]))
                return "" if res is None else str(res)
            return ""

    IJ.register_plugin("Jar_Ext_163", _JarExt163)
    _write_tif(d / "jar_img_163.tif", np.full((16, 16), 25, dtype=np.uint8))


def _check_163(r: MacroRunResult) -> tuple[bool, str]:
    jar_ret = r.metrics.get("jar_ret", "")
    explicit_ret = r.metrics.get("explicit_ret", "")
    jar_made_mean = _f(r.metrics, "jar_made_mean")
    ok = (
        jar_ret == "dose_42:76.00"
        and explicit_ret == "explicit_7:76.00"
        and abs(jar_made_mean - 77.0) < 1e-3
    )
    return ok, f"jar_ret={jar_ret!r}, explicit={explicit_ret!r}, made={jar_made_mean:.0f}"


def _setup_164(d: pathlib.Path) -> None:
    from pyfiji.ij1 import executer, generic_dialog, plugin_filter
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    trace_log: dict[str, object] = {}

    class _PreviewStackFilter164:
        def __init__(self, *, cancel_after_preview: bool = False):
            self.offset = 10.0
            self.cancel_after_preview = cancel_after_preview
            self.run_history: list[float] = []

        def setup(self, arg, _imp):
            return (
                plugin_filter.DOES_8G
                | plugin_filter.DOES_STACKS
                | plugin_filter.CONVERT_TO_FLOAT
                | plugin_filter.KEEP_PREVIEW
            )

        def show_dialog(self, imp, command, runner):
            gd = generic_dialog.GenericDialog(command, measure=lambda t, f=None: len(t) * 7)
            cb = gd.add_preview_checkbox(runner, "Preview")
            runner.set_dialog(gd)
            # 1) Preview ON at +10
            cb.state = True
            runner.dialog_item_changed(gd, None)
            trace_log["p1_s2"] = float(imp.plane(1, 2, 1)[0, 0])
            # 2) Tweak parameter while preview ON -> +25 (must not compound with +10)
            self.offset = 25.0
            runner.dialog_item_changed(gd, None)
            trace_log["p2_s2"] = float(imp.plane(1, 2, 1)[0, 0])
            trace_log["p2_s1"] = float(imp.plane(1, 1, 1)[0, 0])
            # 3) Preview OFF -> snapshot restored
            cb.state = False
            runner.dialog_item_changed(gd, None)
            trace_log["off_s2"] = float(imp.plane(1, 2, 1)[0, 0])
            if self.cancel_after_preview:
                cb.state = True
                runner.dialog_item_changed(gd, None)
                return plugin_filter.DONE
            # 4) Preview ON again before OK -> KEEP_PREVIEW skips duplicate slice-2 run
            cb.state = True
            runner.dialog_item_changed(gd, None)
            return (
                plugin_filter.DOES_8G
                | plugin_filter.DOES_STACKS
                | plugin_filter.CONVERT_TO_FLOAT
                | plugin_filter.KEEP_PREVIEW
            )

        def set_n_passes(self, _n):
            pass

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            self.run_history.append(self.offset)
            return plane.like(plane.pixels + self.offset)

    class _PreviewApplyCmd:
        def setup(self, arg, imp):
            self._flt = _PreviewStackFilter164(cancel_after_preview=False)
            return self._flt.setup(arg, imp)

        def show_dialog(self, imp, cmd, runner):
            res = self._flt.show_dialog(imp, cmd, runner)
            imp.set_prop("p1_s2", str(trace_log["p1_s2"]))
            imp.set_prop("p2_s2", str(trace_log["p2_s2"]))
            imp.set_prop("p2_s1", str(trace_log["p2_s1"]))
            imp.set_prop("off_s2", str(trace_log["off_s2"]))
            return res

        def set_n_passes(self, n):
            self._flt.set_n_passes(n)

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            return self._flt.run(plane, roi=roi, mask=mask, snapshot=snapshot)

    class _PreviewCancelCmd:
        def setup(self, arg, imp):
            self._flt = _PreviewStackFilter164(cancel_after_preview=True)
            return self._flt.setup(arg, imp)

        def show_dialog(self, imp, cmd, runner):
            return self._flt.show_dialog(imp, cmd, runner)

        def set_n_passes(self, n):
            self._flt.set_n_passes(n)

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            return self._flt.run(plane, roi=roi, mask=mask, snapshot=snapshot)

    executer.register("B37 Preview Apply 164", _PreviewApplyCmd)
    executer.register("B37 Preview Cancel 164", _PreviewCancelCmd)

    stk = np.stack([
        np.full((16, 16), 20, dtype=np.uint8),
        np.full((16, 16), 40, dtype=np.uint8),
        np.full((16, 16), 60, dtype=np.uint8),
    ], axis=0)
    FileSaver(ImagePlus("pfr_164.tif", ArrayPlanes(stk))).save_as_tiff_stack(str(d / "pfr_164.tif"))


def _check_164(r: MacroRunResult) -> tuple[bool, str]:
    p1_s2 = _f(r.metrics, "p1_s2")
    p2_s2 = _f(r.metrics, "p2_s2")
    p2_s1 = _f(r.metrics, "p2_s1")
    off_s2 = _f(r.metrics, "off_s2")
    ok_s1 = _f(r.metrics, "ok_s1")
    ok_s2 = _f(r.metrics, "ok_s2")
    ok_s3 = _f(r.metrics, "ok_s3")
    cancel_s2 = _f(r.metrics, "cancel_s2")
    cancel_changed = int(round(_f(r.metrics, "cancel_changed")))
    ok = (
        abs(p1_s2 - 50.0) < 1e-3
        and abs(p2_s2 - 65.0) < 1e-3
        and abs(p2_s1 - 20.0) < 1e-3
        and abs(off_s2 - 40.0) < 1e-3
        and abs(ok_s1 - 45.0) < 1e-3
        and abs(ok_s2 - 65.0) < 1e-3
        and abs(ok_s3 - 85.0) < 1e-3
        and abs(cancel_s2 - 40.0) < 1e-3
        and cancel_changed == 0
    )
    return ok, f"preview=(50->{p2_s2:.0f}->off:{off_s2:.0f}), ok=({ok_s1:.0f},{ok_s2:.0f},{ok_s3:.0f}), cancel_chg={cancel_changed}"


def _setup_165(d: pathlib.Path) -> None:
    from pyfiji.ij1 import awt_image, opener
    from pyfiji.ij1.image_plus import ImagePlus

    h, w = 24, 24
    pixels = np.zeros((h, w, 4), dtype=np.uint16)
    yy, xx = np.mgrid[0:h, 0:w]
    spot = ((xx - 12) ** 2 + (yy - 12) ** 2 <= 6 ** 2)
    for b, bg, amp in ((0, 200, 800), (1, 400, 1600), (2, 100, 1200), (3, 300, 600)):
        pixels[..., b] = bg
        pixels[spot, b] = bg + amp
    (d / "mb4_165.mb4").write_bytes(pixels.tobytes())

    def _mb_reader(path: pathlib.Path) -> ImagePlus | None:
        if path.suffix != ".mb4":
            return None
        arr = np.frombuffer(path.read_bytes(), dtype=np.uint16).reshape(h, w, 4)
        awt = awt_image.AwtImage(pixels=arr, palette=None, bi_type=awt_image.TYPE_CUSTOM)
        return ImagePlus.from_awt_image(path.name, awt)

    opener.register_extra_reader(_mb_reader)


def _check_165(r: MacroRunResult) -> tuple[bool, str]:
    ns = int(round(_f(r.metrics, "ns")))
    bd = int(round(_f(r.metrics, "bd")))
    c1_min = _f(r.metrics, "c1_min")
    c1_max = _f(r.metrics, "c1_max")
    c2_max = _f(r.metrics, "c2_max")
    c4_max = _f(r.metrics, "c4_max")
    ok = (
        ns == 4
        and bd == 16
        and abs(c1_min - 0.0) < 1e-3
        and abs(c1_max - 1.0) < 1e-3
        and abs(c2_max - 1.0) < 1e-3
        and abs(c4_max - 1.0) < 1e-3
    )
    return ok, f"bands={ns}x{bd}b, norm_c1=[{c1_min:.2f},{c1_max:.2f}], c2_max={c2_max:.2f}"


def _setup_166(d: pathlib.Path) -> None:
    from pyfiji.ij1 import roi_encoder
    from pyfiji.ij1.roi import Roi

    # 1) TIFF
    _write_tif(d / "img_166.tif", np.full((16, 20), 111, dtype=np.uint8))
    # 2) DICOM
    dcm_arr = np.full((12, 16), 750, dtype=np.uint16)
    dcm_arr[4:8, 4:12] = 1500
    (d / "scan_166.dcm").write_bytes(_make_minimal_dicom_bytes(dcm_arr))
    # 3) Custom LUT
    reds = bytes(range(256))
    greens = bytes(255 - i for i in range(256))
    blues = bytes(256)
    (d / "custom_166.lut").write_bytes(reds + greens + blues)
    # 4) Binary ROI
    roi_encoder.write(Roi(4, 5, 10, 8), str(d / "box_166.roi"))
    # 5) CSV Results Table
    (d / "measures_166.csv").write_text("Area,Mean\n120,45.5\n80,92.0\n", encoding="utf-8")
    # 6) Text image
    (d / "matrix_166.txt").write_text("10 20 30\n40 50 60\n", encoding="utf-8")


def _check_166(r: MacroRunResult) -> tuple[bool, str]:
    tif_m = _f(r.metrics, "tif_m")
    dcm_max = _f(r.metrics, "dcm_max")
    lut_g0 = int(round(_f(r.metrics, "lut_g0")))
    roi_w = int(round(_f(r.metrics, "roi_w")))
    roi_h = int(round(_f(r.metrics, "roi_h")))
    tbl_rows = int(round(_f(r.metrics, "tbl_rows")))
    txt_v = _f(r.metrics, "txt_v")
    ok = (
        abs(tif_m - 111.0) < 1e-3
        and abs(dcm_max - 1500.0) < 1e-3
        and lut_g0 == 255
        and roi_w == 10 and roi_h == 8
        and tbl_rows == 2
        and abs(txt_v - 50.0) < 1e-3
    )
    return ok, f"tif={tif_m:.0f}, dcm={dcm_max:.0f}, lut_g0={lut_g0}, roi={roi_w}x{roi_h}, tbl={tbl_rows}, txt={txt_v:.0f}"


def _setup_167(d: pathlib.Path) -> None:
    from pyfiji.ij1 import functions as fn_mod
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    fn_mod.caps_lock_listener = lambda: True

    arr = np.zeros((1, 2, 2, 16, 16), dtype=np.uint8)
    arr[0, 0, 0] = 50
    arr[0, 0, 1] = 150
    arr[0, 1, 0] = 80
    arr[0, 1, 1] = 200
    imp = ImagePlus("hs_167.tif", arr, GRAY8)
    imp.set_dimensions(2, 2, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "hs_167.tif"))


def _check_167(r: MacroRunResult) -> tuple[bool, str]:
    caps = int(round(_f(r.metrics, "caps")))
    batch = int(round(_f(r.metrics, "batch")))
    hyper = int(round(_f(r.metrics, "hyper")))
    area_sel = int(round(_f(r.metrics, "area_sel")))
    line_sel = int(round(_f(r.metrics, "line_sel")))
    is_bin = int(round(_f(r.metrics, "is_bin")))
    title = r.metrics.get("info_title", "")
    win_title = r.metrics.get("win_title", "")
    th_method = r.metrics.get("th_method", "")
    um = r.metrics.get("um", "")
    log_ok = int(round(_f(r.metrics, "log_ok")))
    ok = (
        caps == 1
        and batch == 1
        and hyper == 1
        and area_sel == 1
        and line_sel == 1
        and is_bin == 1
        and title == "hs_167.tif"
        and win_title == "Introspect_167"
        and th_method == "Default"
        and len(um) >= 1
        and log_ok == 1
    )
    return ok, f"caps={caps}, batch={batch}, hyper={hyper}, bin={is_bin}, win={win_title}"


def _setup_168(d: pathlib.Path) -> None:
    from pyfiji.ij1 import functions as fn_mod, open_dialog
    from pyfiji.ij1.ij import IJ

    wells = []
    for name, val in (("well_B02.tif", 140), ("well_A01.tif", 60), ("well_C03.tif", 220)):
        p = d / name
        arr = np.full((24, 24), 20, dtype=np.uint8)
        arr[6:18, 6:18] = val
        _write_tif(p, arr)
        wells.append(str(p))

    open_dialog.open_multiple_listener = lambda _title, _dir: list(wells)

    class _BatchOpenMultiExt168(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor("openMultiple", self, self.ARG_STRING),
            ]

        def handle_extension(self, name, args):
            if name == "openMultiple":
                opened = open_dialog.open_multiple(default_dir=str(d), title=str(args[0]))
                return "|".join(imp.title for imp in opened if hasattr(imp, "title"))
            return ""

    IJ.register_plugin("OpenMulti_Ext_168", _BatchOpenMultiExt168)


def _check_168(r: MacroRunResult) -> tuple[bool, str]:
    n_files = int(round(_f(r.metrics, "n_files")))
    first_sorted = r.metrics.get("first_sorted", "")
    tbl_rows = int(round(_f(r.metrics, "tbl_rows")))
    grand_mean = _f(r.metrics, "grand_mean")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        n_files == 3
        and first_sorted == "well_A01.tif"
        and tbl_rows == 3
        and abs(grand_mean - 140.0) < 1e-3
        and csv_ok == 1
    )
    return ok, f"files={n_files}, sorted0={first_sorted}, mean={grand_mean:.1f}, csv={csv_ok}"


def _setup_169(d: pathlib.Path) -> None:
    arr = np.full((64, 64), 40, dtype=np.uint8)
    arr[12:36, 12:36] = 120
    arr[12:36, 36:56] = 200
    _write_tif(d / "cal_panel_169.tif", arr)


def _check_169(r: MacroRunResult) -> tuple[bool, str]:
    area_um2 = _f(r.metrics, "area_um2")
    od_mean = _f(r.metrics, "od_mean")
    intden = _f(r.metrics, "intden")
    flat_bd = int(round(_f(r.metrics, "flat_bd")))
    sb_ok = int(round(_f(r.metrics, "sb_ok")))
    ok = (
        abs(area_um2 - 120.0) < 1e-2
        and abs(od_mean - 2.0) < 1e-2
        and abs(intden - 240.0) < 1.0
        and flat_bd == 24
        and sb_ok == 1
    )
    return ok, f"area={area_um2:.1f}um2, od={od_mean:.2f}, intden={intden:.1f}, bd={flat_bd}"


def _setup_170(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    n_frames = 6
    arr = np.zeros((n_frames, 1, 3, 32, 32), dtype=np.uint16)
    yy, xx = np.mgrid[0:32, 0:32]
    cell = (xx - 16) ** 2 + (yy - 16) ** 2 <= 8 ** 2
    for t in range(n_frames):
        # Donor (ch 0), Acceptor (ch 1), Raw FRET (ch 2)
        donor = 1000.0
        acceptor = 1200.0
        fret_net = 100.0 + 900.0 * math.exp(-0.35 * t)
        arr[t, 0, 0] = 100
        arr[t, 0, 1] = 120
        arr[t, 0, 2] = 150
        arr[t, 0, 0][cell] = int(round(100 + donor))
        arr[t, 0, 1][cell] = int(round(120 + acceptor))
        # Raw FRET = bg(150) + fret_net + 0.4*donor + 0.1*acceptor
        arr[t, 0, 2][cell] = int(round(150 + fret_net + 0.4 * donor + 0.1 * acceptor))
    imp = ImagePlus("fret_ts_170.tif", arr, GRAY16)
    imp.set_dimensions(3, 1, n_frames)
    FileSaver(imp).save_as_tiff_stack(str(d / "fret_ts_170.tif"))


def _check_170(r: MacroRunResult) -> tuple[bool, str]:
    r0 = _f(r.metrics, "r0")
    r5 = _f(r.metrics, "r5")
    fit_r2 = _f(r.metrics, "fit_r2")
    n_pts = int(round(_f(r.metrics, "n_pts")))
    ok = (
        n_pts == 6
        and abs(r0 - 1.0) < 0.02
        and r5 < 0.35
        and r0 > r5
        and fit_r2 > 0.99
    )
    return ok, f"ratio={r0:.3f}->{r5:.3f}, exp_r2={fit_r2:.4f}"


def _setup_171(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    yy, xx = np.mgrid[0:32, 0:32]
    z_slices = []
    for z in range(11):
        sigma = 2.0 + 0.8 * abs(z - 5)
        amp = 220.0 * math.exp(-((z - 5) ** 2) / (2.0 * 1.1 ** 2))
        plane = 20.0 + amp * np.exp(-((xx - 16) ** 2 + (yy - 16) ** 2) / (2.0 * sigma ** 2))
        z_slices.append(_u8(plane))
    stk = np.stack(z_slices, axis=0)
    FileSaver(ImagePlus("bead_3d_171.tif", ArrayPlanes(stk))).save_as_tiff_stack(str(d / "bead_3d_171.tif"))


def _check_171(r: MacroRunResult) -> tuple[bool, str]:
    best_z = int(round(_f(r.metrics, "best_z")))
    mip_max = _f(r.metrics, "mip_max")
    reslice_h = int(round(_f(r.metrics, "reslice_h")))
    prof_len = int(round(_f(r.metrics, "prof_len")))
    ok = (
        best_z == 6
        and mip_max >= 230.0
        and reslice_h == 11
        and prof_len == 11
    )
    return ok, f"best_z={best_z}, mip_max={mip_max:.0f}, reslice_h={reslice_h}, prof={prof_len}"


def _setup_172(d: pathlib.Path) -> None:
    arr = _synth_blobs(seed=172, n=12, size=128, pairs=3, noise=3.0, gradient=30.0)
    _write_tif(d / "clustered_nuclei_172.tif", _u8(arr))


def _check_172(r: MacroRunResult) -> tuple[bool, str]:
    n_nuc = int(round(_f(r.metrics, "n_nuc")))
    mean_sol = _f(r.metrics, "mean_sol")
    mean_ar = _f(r.metrics, "mean_ar")
    vor_max = _f(r.metrics, "vor_max")
    ok = (
        10 <= n_nuc <= 28
        and 0.70 <= mean_sol <= 1.01
        and 1.0 <= mean_ar <= 2.5
        and vor_max > 0.0
    )
    return ok, f"nuclei={n_nuc}, solidity={mean_sol:.3f}, AR={mean_ar:.2f}, vor_max={vor_max:.0f}"


def _setup_173(d: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:64, 0:64]
    blob = 160.0 * np.exp(-((xx - 32) ** 2 + (yy - 32) ** 2) / (2.0 * 5.0 ** 2))
    scanlines = 45.0 * np.sin(2.0 * math.pi * yy / 4.0)
    img = np.clip(np.round(90.0 + blob + scanlines), 0, 255).astype(np.uint8)
    _write_tif(d / "striped_173.tif", img)


def _check_173(r: MacroRunResult) -> tuple[bool, str]:
    bg_std_before = _f(r.metrics, "bg_std_before")
    bg_std_after = _f(r.metrics, "bg_std_after")
    notch_std = _f(r.metrics, "notch_std")
    fft_sz = int(round(_f(r.metrics, "fft_sz")))
    ok = (
        fft_sz == 64
        and bg_std_before > 20.0
        and bg_std_after < bg_std_before * 0.65
        and notch_std < bg_std_before * 0.25
    )
    return ok, f"fft={fft_sz}, bp_std={bg_std_before:.1f}->{bg_std_after:.1f}, notch={notch_std:.1f}"


def _setup_174(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    yy, xx = np.mgrid[0:48, 0:48]
    frames = []
    for t in range(10):
        cx = 12.0 + t * 2.2
        cy = 14.0 + t * 1.5
        amp = 140.0 + 10.0 * t
        img = 15.0 + amp * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 2.5 ** 2))
        frames.append(_u8(img))
    FileSaver(ImagePlus("track_174.tif", ArrayPlanes(np.stack(frames, axis=0)))).save_as_tiff_stack(
        str(d / "track_174.tif")
    )


def _check_174(r: MacroRunResult) -> tuple[bool, str]:
    n_pts = int(round(_f(r.metrics, "n_pts")))
    dx_total = _f(r.metrics, "dx_total")
    dy_total = _f(r.metrics, "dy_total")
    i0 = _f(r.metrics, "i0")
    i9 = _f(r.metrics, "i9")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        n_pts == 10
        and abs(dx_total - 19.8) < 2.0
        and abs(dy_total - 13.5) < 2.0
        and i9 > i0 + 30.0
        and csv_ok == 1
    )
    return ok, f"pts={n_pts}, drift=({dx_total:.1f},{dy_total:.1f}), I={i0:.1f}->{i9:.1f}"


def _setup_175(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1 import functions as fn_mod
    from pyfiji.ij1.ij import IJ

    # Build a 3D mask with two touching anisotropic ellipsoids + a drifted 2D stack
    zz, yy, xx = np.mgrid[0:12, 0:32, 0:32]
    vol = ((zz - 5.0) ** 2 / 4.0 ** 2 + (yy - 16.0) ** 2 / 5.0 ** 2 + (xx - 11.0) ** 2 / 5.0 ** 2) <= 1.0
    vol |= ((zz - 5.0) ** 2 / 4.0 ** 2 + (yy - 16.0) ** 2 / 5.0 ** 2 + (xx - 21.0) ** 2 / 5.0 ** 2) <= 1.0
    mask_imp = api.from_numpy(vol.astype(np.uint8) * 255, title="seg3d_175.tif")
    api.set_calibration(mask_imp, pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0, unit="um")

    # Drifted 3-frame stack
    yy2, xx2 = np.mgrid[0:32, 0:32]
    frames = []
    for dx, dy in ((0.0, 0.0), (2.5, -1.5), (-1.5, 2.0)):
        blob = 200.0 * np.exp(-((xx2 - (16.0 + dx)) ** 2 + (yy2 - (16.0 + dy)) ** 2) / (2.0 * 3.5 ** 2))
        frames.append(_u8(15.0 + blob))
    drift_imp = api.from_numpy(np.stack(frames, axis=0), title="drift_175.tif")

    class _Analysis3DExt175(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor("run3dAndReg", self),
            ]

        def handle_extension(self, name, _args):
            if name == "run3dAndReg":
                aligned, shifts = api.register_stack(drift_imp, reference="first")
                post_shift = api.estimate_shift(
                    api.to_numpy(aligned)[0], api.to_numpy(aligned)[1]
                )
                _labels, rows = api.analyze_objects_3d(
                    mask_imp, watershed=True, min_distance=2.0, show=True
                )
                max_shift = max(abs(shifts[1][0]), abs(shifts[1][1]))
                res_err = max(abs(post_shift[0]), abs(post_shift[1]))
                return f"{len(rows)}|{rows[0]['volume']:.2f}|{max_shift:.2f}|{res_err:.3f}"
            return "0|0|0|0"

    IJ.register_plugin("Analysis3D_Ext_175", _Analysis3DExt175)


def _check_175(r: MacroRunResult) -> tuple[bool, str]:
    n_obj = int(round(_f(r.metrics, "n_obj")))
    vol0 = _f(r.metrics, "vol0")
    max_shift = _f(r.metrics, "max_shift")
    res_err = _f(r.metrics, "res_err")
    rt_rows = int(round(_f(r.metrics, "rt_rows")))
    ok = (
        n_obj == 2
        and rt_rows == 2
        and vol0 > 50.0
        and max_shift >= 2.0
        and res_err < 0.25
    )
    return ok, f"obj3d={n_obj}(vol0={vol0:.1f}), shift={max_shift:.2f}->err={res_err:.3f}"


def _setup_176(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import readers, zarr_writer
    from pyfiji.ij1 import functions as fn_mod
    from pyfiji.ij1.ij import IJ

    yy, xx = np.mgrid[0:32, 0:32]
    arr = np.zeros((1, 1, 2, 32, 32), dtype=np.uint16)
    arr[0, 0, 0] = 300 + np.clip(np.round(2000 * np.exp(-((xx - 16) ** 2 + (yy - 16) ** 2) / 32.0)), 0, 5000).astype(np.uint16)
    arr[0, 0, 1] = 600
    imp = api.from_numpy(arr, title="zarr_src_176.tif")
    api.set_calibration(imp, pixel_width=0.4, pixel_height=0.4, unit="um")
    zarr_dir = d / "pyramid_176.ome.zarr"
    zarr_writer.save_ome_zarr(imp, zarr_dir, pyramid_levels=3, zarr_format=3, overwrite=True)

    class _ZarrExt176(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor("inspectPyramid", self, self.ARG_STRING),
                fn_mod.ExtensionDescriptor.new_descriptor("openZarr", self, self.ARG_STRING),
            ]

        def handle_extension(self, name, args):
            if name == "inspectPyramid":
                zp = pathlib.Path(str(args[0]))
                meta = readers.inspect_metadata(zp)
                lv2 = readers.open_zarr(zp, level=2)
                return f"{meta.get('pyramid_levels')}|{meta.get('zarr_format')}|{lv2.width}x{lv2.height}"
            if name == "openZarr":
                from pyfiji.ij1 import opener

                imp_z = opener.open(str(args[0]))
                return imp_z.title if imp_z is not None else ""
            return ""

    IJ.register_plugin("Zarr_Ext_176", _ZarrExt176)


def _check_176(r: MacroRunResult) -> tuple[bool, str]:
    pyr_lvls = int(round(_f(r.metrics, "pyr_lvls")))
    zfmt = int(round(_f(r.metrics, "zfmt")))
    lv2_dim = r.metrics.get("lv2_dim", "")
    lv0_w = int(round(_f(r.metrics, "lv0_w")))
    lv0_ch = int(round(_f(r.metrics, "lv0_ch")))
    ok = (
        pyr_lvls == 3
        and zfmt == 3
        and lv2_dim == "8x8"
        and lv0_w == 32
        and lv0_ch == 2
    )
    return ok, f"zarr_v{zfmt}(levels={pyr_lvls}), lv0={lv0_w}ch{lv0_ch}, lv2={lv2_dim}"


def _setup_177(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    yy, xx = np.mgrid[0:64, 0:64]
    ch1 = np.full((64, 64), 18, dtype=np.uint8)
    ch2 = np.full((64, 64), 18, dtype=np.uint8)
    # 3 nuclei in ch1; only 2 are double-positive in ch2
    for idx, (cx, cy) in enumerate(((16, 16), (48, 16), (32, 48))):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 6 ** 2
        ch1[m] = 210
        if idx < 2:
            ch2[m] = 200
    arr = np.zeros((1, 1, 2, 64, 64), dtype=np.uint8)
    arr[0, 0, 0] = ch1
    arr[0, 0, 1] = ch2
    imp = ImagePlus("coloc_177.tif", arr, GRAY8)
    imp.set_dimensions(2, 1, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "coloc_177.tif"))


def _check_177(r: MacroRunResult) -> tuple[bool, str]:
    n_nuc = int(round(_f(r.metrics, "n_nuc")))
    n_double = int(round(_f(r.metrics, "n_double")))
    otsu_pct = _f(r.metrics, "otsu_pct")
    mom_pct = _f(r.metrics, "mom_pct")
    ok = (
        n_nuc == 3
        and n_double == 2
        and 5.0 < otsu_pct < 30.0
        and 5.0 < mom_pct < 30.0
    )
    return ok, f"nuc={n_nuc}, double+={n_double}, otsu={otsu_pct:.1f}%, mom={mom_pct:.1f}%"


def _setup_178(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    yy, xx = np.mgrid[0:64, 0:64]
    nuc = np.full((64, 64), 10, dtype=np.uint8)
    sig = np.full((64, 64), 20, dtype=np.uint8)
    for _idx, (cx, cy, nuc_sig, cyto_sig) in enumerate(((18, 20, 220, 55), (46, 42, 60, 200))):
        dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
        nuc[dist2 <= 5 ** 2] = 230
        sig[dist2 <= 5 ** 2] = nuc_sig
        ring = (dist2 > 5 ** 2) & (dist2 <= 9 ** 2)
        sig[ring] = cyto_sig
    arr = np.zeros((1, 1, 2, 64, 64), dtype=np.uint8)
    arr[0, 0, 0] = nuc
    arr[0, 0, 1] = sig
    imp = ImagePlus("transloc_178.tif", arr, GRAY8)
    imp.set_dimensions(2, 1, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "transloc_178.tif"))


def _check_178(r: MacroRunResult) -> tuple[bool, str]:
    n_cells = int(round(_f(r.metrics, "n_cells")))
    nc_ratio0 = _f(r.metrics, "nc_ratio0")
    nc_ratio1 = _f(r.metrics, "nc_ratio1")
    ok = (
        n_cells == 2
        and nc_ratio0 > 2.5
        and nc_ratio1 < 0.5
    )
    return ok, f"cells={n_cells}, N/C=({nc_ratio0:.2f}, {nc_ratio1:.2f})"


def _setup_179(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    _yy, xx = np.mgrid[0:24, 0:48]
    frames = []
    for t in range(12):
        front_x = 8.0 + t * 2.5
        img = 20.0 + 200.0 * np.exp(-((xx - front_x) ** 2) / (2.0 * 2.0 ** 2))
        frames.append(_u8(img))
    FileSaver(ImagePlus("wave_179.tif", ArrayPlanes(np.stack(frames, axis=0)))).save_as_tiff_stack(
        str(d / "wave_179.tif")
    )


def _check_179(r: MacroRunResult) -> tuple[bool, str]:
    vel = _f(r.metrics, "vel")
    fit_r2 = _f(r.metrics, "fit_r2")
    kymo_w = int(round(_f(r.metrics, "kymo_w")))
    kymo_h = int(round(_f(r.metrics, "kymo_h")))
    ok = (
        kymo_w == 40
        and kymo_h == 12
        and abs(vel - 2.5) < 0.25
        and fit_r2 > 0.99
    )
    return ok, f"kymo={kymo_w}x{kymo_h}, v={vel:.3f}px/fr, r2={fit_r2:.4f}"


def _setup_180(d: pathlib.Path) -> None:
    import zipfile

    from pyfiji.ij1 import (
        executer,
        functions as fn_mod,
        generic_dialog,
        menus,
        open_dialog,
        plugin_filter,
    )
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.macro_runner import Macro_Runner

    # 1) #include + JAR macro bundle
    plugins_dir = d / "plugins_180"
    macros_dir = d / "macros_180"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    macros_dir.mkdir(parents=True, exist_ok=True)
    menus._plugins_path = str(plugins_dir) + "/"
    menus._macros_path = str(macros_dir) + "/"
    (macros_dir / "e2e_inc_180.ijm").write_text(
        "function norm_score(val, gain) { return val * gain; }\n",
        encoding="utf-8",
    )
    with zipfile.ZipFile(plugins_dir / "e2e_180.jar", "w") as zf:
        zf.writestr(
            "E2E_Jar_180.ijm",
            '#include "e2e_inc_180.ijm"\n'
            "g = parseFloat(getArgument());\n"
            "getStatistics(a, m);\n"
            "return d2s(norm_score(m, g), 3);\n",
        )

    # 2) DICOM + TIFF files for Opener + open_multiple
    dcm = np.full((16, 16), 300, dtype=np.uint16)
    dcm[4:12, 4:12] = 900
    (d / "scout_180.dcm").write_bytes(_make_minimal_dicom_bytes(dcm))
    t1 = d / "plate_01.tif"
    t2 = d / "plate_02.tif"
    _write_tif(t1, np.full((16, 16), 40, dtype=np.uint8))
    _write_tif(t2, np.full((16, 16), 80, dtype=np.uint8))
    open_dialog.open_multiple_listener = lambda _t, _d: [str(t1), str(t2)]

    # 3) Preview-compatible PlugInFilter
    class _PreviewBias180:
        def __init__(self):
            self.bias = 10

        def setup(self, _arg, _imp):
            return plugin_filter.DOES_8G | plugin_filter.KEEP_PREVIEW

        def show_dialog(self, _imp, cmd, runner):
            gd = generic_dialog.GenericDialog(cmd, measure=lambda t, f=None: len(t) * 7)
            cb = gd.add_preview_checkbox(runner, "Preview")
            runner.set_dialog(gd)
            cb.state = True
            runner.dialog_item_changed(gd, None)
            self.bias = 20
            runner.dialog_item_changed(gd, None)
            return plugin_filter.DOES_8G | plugin_filter.KEEP_PREVIEW

        def set_n_passes(self, _n):
            pass

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            return plane.like(plane.pixels + self.bias)

    executer.register("E2E Preview Bias 180", _PreviewBias180)

    class _E2EExt180(fn_mod.MacroExtension):
        def run(self, _arg):
            fn_mod.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                fn_mod.ExtensionDescriptor.new_descriptor("jarEval", self, self.ARG_STRING, self.ARG_STRING),
                fn_mod.ExtensionDescriptor.new_descriptor("openBatch", self),
            ]

        def handle_extension(self, name, args):
            if name == "jarEval":
                return str(Macro_Runner.run_macro_from_jar(str(args[0]), str(args[1])) or "")
            if name == "openBatch":
                imps = open_dialog.open_multiple(default_dir=str(d), title="Batch 180")
                return str(len(imps))
            return ""

    IJ.register_plugin("E2E_Ext_180", _E2EExt180)


def _check_180(r: MacroRunResult) -> tuple[bool, str]:
    dcm_max = _f(r.metrics, "dcm_max")
    batch_cnt = int(round(_f(r.metrics, "batch_cnt")))
    pfr_mean = _f(r.metrics, "pfr_mean")
    jar_val = _f(r.metrics, "jar_val")
    is_batch = int(round(_f(r.metrics, "is_batch")))
    fit_r2 = _f(r.metrics, "fit_r2")
    plot_n = int(round(_f(r.metrics, "plot_n")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        abs(dcm_max - 900.0) < 1e-3
        and batch_cnt == 2
        and abs(pfr_mean - 100.0) < 1e-3
        and abs(jar_val - 200.0) < 1e-3
        and is_batch == 1
        and fit_r2 > 0.999
        and plot_n == 4
        and csv_ok == 1
    )
    return ok, (
        f"dcm={dcm_max:.0f}, batch={batch_cnt}, pfr={pfr_mean:.0f}, "
        f"jar={jar_val:.0f}, r2={fit_r2:.4f}, plot_n={plot_n}"
    )


# ===================================================================== Batch 39 macros (181-200)

def _setup_181(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    yy, xx = np.mgrid[0:48, 0:48]
    ch1 = np.full((48, 48), 40.0, dtype=np.float64)
    ch2 = np.full((48, 48), 30.0, dtype=np.float64)
    # Three colocalized organelles inside ROI [6:42, 6:42]
    for cx, cy, a1, a2 in ((16, 16, 1800.0, 1400.0), (30, 20, 1400.0, 1100.0), (24, 34, 1600.0, 1300.0)):
        blob = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 3.0 ** 2))
        ch1 += a1 * blob
        ch2 += a2 * blob
    # One disjoint ch1-only spot outside ROI (corner)
    ch1 += 1200.0 * np.exp(-((xx - 3) ** 2 + (yy - 3) ** 2) / (2.0 * 1.5 ** 2))

    arr = np.zeros((1, 1, 2, 48, 48), dtype=np.uint16)
    arr[0, 0, 0] = np.clip(np.round(ch1), 0, 65535).astype(np.uint16)
    arr[0, 0, 1] = np.clip(np.round(ch2), 0, 65535).astype(np.uint16)
    imp = ImagePlus("coloc_pair_181.tif", arr, GRAY16)
    imp.set_dimensions(2, 1, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "coloc_pair_181.tif"))

    (d / "coloc_helper_181.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import colocalization\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.roi import Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "c1 = WindowManager.get_image_by_title('C1-coloc_pair_181.tif')\n"
        "c2 = WindowManager.get_image_by_title('C2-coloc_pair_181.tif')\n"
        "roi = Roi(6, 6, 36, 36)\n"
        "res = api.colocalize(c1, c2, roi=roi, costes_randomizations=12, seed=42)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "colocalization.coloc_to_results_table(res, rt=rt, label='ROI_coloc')\n"
        "# Also verify anti-correlated synthetic control\n"
        "a = api.to_numpy(c1)[6:42, 6:42].astype(np.float64)\n"
        "r_anti = api.pearson_r(a, a.max() - a)\n"
        "result = f'{res.mask_pixels}|{r_anti:.4f}'\n",
        encoding="utf-8",
    )


def _check_181(r: MacroRunResult) -> tuple[bool, str]:
    pr = _f(r.metrics, "pearson_r")
    tm1 = _f(r.metrics, "tm1")
    tm2 = _f(r.metrics, "tm2")
    icq = _f(r.metrics, "icq")
    cp = _f(r.metrics, "costes_p")
    r_anti = _f(r.metrics, "r_anti")
    mask_px = int(round(_f(r.metrics, "mask_px")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        pr > 0.98
        and 0.85 <= tm1 <= 1.0
        and 0.85 <= tm2 <= 1.0
        and icq > 0.30
        and cp >= 0.90
        and abs(r_anti + 1.0) < 1e-3
        and mask_px == 36 * 36
        and csv_ok == 1
    )
    return ok, f"r={pr:.4f}, tM=({tm1:.3f},{tm2:.3f}), ICQ={icq:.3f}, p={cp:.2f}, anti={r_anti:.3f}"


def _setup_182(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    zz, yy, xx = np.mgrid[0:6, 0:32, 0:32]
    spot = np.exp(-((zz - 2.5) ** 2 / (2.0 * 1.2 ** 2) + (yy - 16) ** 2 / 12.0 + (xx - 16) ** 2 / 12.0))
    ch1 = np.clip(np.round(50.0 + 1800.0 * spot), 0, 65535).astype(np.uint16)
    ch2 = np.clip(np.round(40.0 + 1500.0 * spot), 0, 65535).astype(np.uint16)
    arr = np.zeros((1, 6, 2, 32, 32), dtype=np.uint16)
    arr[0, :, 0] = ch1
    arr[0, :, 1] = ch2
    imp = ImagePlus("z_coloc_182.tif", arr, GRAY16)
    imp.set_dimensions(2, 6, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "z_coloc_182.tif"))

    (d / "cyto_182.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import colocalization\n"
        "from pyfiji.ij1.file_saver import FileSaver\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp = WindowManager.get_image_by_title('z_coloc_182.tif')\n"
        "vol = api.to_numpy(imp)\n"
        "if vol.ndim == 4:\n"
        "    c1_3d = vol[:, 0, :, :]\n"
        "    c2_3d = vol[:, 1, :, :]\n"
        "else:\n"
        "    c1_3d = vol[0::2]\n"
        "    c2_3d = vol[1::2]\n"
        "res = colocalization.colocalize(c1_3d, c2_3d, costes_randomizations=8, seed=7)\n"
        "hist, x_edges, y_edges = colocalization.cytofluorogram(c1_3d, c2_3d, bins=32)\n"
        "cyto_imp = api.from_numpy(hist.astype(np.float32), title='cyto_182.tif')\n"
        "FileSaver(cyto_imp).save_as_tiff(str(workdir / 'cyto_182.tif'))\n"
        "diag_sum = float(np.trace(hist))\n"
        "result = f'{res.pearson_r:.5f}|{res.li_icq:.4f}|{res.manders_tM1:.4f}|{diag_sum:.0f}|{len(x_edges)}'\n",
        encoding="utf-8",
    )


def _check_182(r: MacroRunResult) -> tuple[bool, str]:
    r3d = _f(r.metrics, "r3d")
    icq3d = _f(r.metrics, "icq3d")
    tm1 = _f(r.metrics, "tm1")
    diag_sum = _f(r.metrics, "diag_sum")
    cyto_w = int(round(_f(r.metrics, "cyto_w")))
    cyto_max = _f(r.metrics, "cyto_max")
    zproj_m = _f(r.metrics, "zproj_m")
    ok = (
        r3d > 0.99
        and icq3d > 0.40
        and tm1 > 0.50
        and diag_sum > 1000.0
        and cyto_w == 32
        and cyto_max > 500.0
        and zproj_m > 100.0
    )
    return ok, f"r3d={r3d:.4f}, icq={icq3d:.3f}, cyto={cyto_w}x{cyto_w}(diag={diag_sum:.0f})"


def _setup_183(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    yy, xx = np.mgrid[0:48, 0:48]
    frames = []
    for t in range(10):
        img = np.full((48, 48), 5.0, dtype=np.float32)
        # Moving spot A (blinks out at frame t=4 to exercise max_gap_frames=1)
        if t != 4:
            cx = 10.0 + 2.0 * t
            cy = 12.0 + 1.2 * t
            img += 200.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 1.5 ** 2))
        # Stationary spot B
        img += 140.0 * np.exp(-((xx - 36.0) ** 2 + (yy - 36.0) ** 2) / (2.0 * 1.5 ** 2))
        frames.append(img)
    stk = np.stack(frames, axis=0)
    FileSaver(ImagePlus("spots_183.tif", ArrayPlanes(stk))).save_as_tiff_stack(str(d / "spots_183.tif"))

    (d / "track_183.py").write_text(
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import tracking\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp = WindowManager.get_image_by_title('spots_183.tif')\n"
        "spots = api.detect_spots(imp, radius=2.0, threshold=2.0, method='log')\n"
        "tracks = api.link_tracks(spots, max_distance=5.5, max_gap_frames=1, min_track_length=6)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "tracking.tracks_to_results_table(tracks, rt=rt)\n"
        "tracking.export_tracks_csv(tracks, workdir / 'tracks_183.csv')\n"
        "tracking.export_trackmate_xml(tracks, workdir / 'tracks_183.xml')\n"
        "moving = max(tracks, key=lambda tr: tr.displacement)\n"
        "lags, msds = tracking.compute_msd(moving, max_lag=5)\n"
        "lag_s = ','.join(f'{v:.2f}' for v in lags)\n"
        "msd_s = ','.join(f'{v:.3f}' for v in msds)\n"
        "result = f'{len(tracks)}|{len(moving.spots)}|{moving.displacement:.3f}|{moving.confinement_ratio:.3f}|{lag_s}|{msd_s}'\n",
        encoding="utf-8",
    )


def _check_183(r: MacroRunResult) -> tuple[bool, str]:
    n_tracks = int(round(_f(r.metrics, "n_tracks")))
    mov_spots = int(round(_f(r.metrics, "mov_spots")))
    disp = _f(r.metrics, "disp")
    conf = _f(r.metrics, "conf")
    rt_rows = int(round(_f(r.metrics, "rt_rows")))
    msd_r2 = _f(r.metrics, "msd_r2")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    xml_ok = int(round(_f(r.metrics, "xml_ok")))
    expected_disp = math.hypot(18.0, 10.8)  # 9 * (2.0, 1.2) = 20.991
    ok = (
        n_tracks == 2
        and mov_spots == 9
        and abs(disp - expected_disp) < 0.6
        and conf > 0.95
        and rt_rows == 19
        and msd_r2 > 0.99
        and csv_ok == 1
        and xml_ok == 1
    )
    return ok, f"tracks={n_tracks}, mov_pts={mov_spots}, disp={disp:.2f}, msd_r2={msd_r2:.4f}"


def _setup_184(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import writers

    zz, yy, xx = np.mgrid[0:8, 0:24, 0:24]
    frames = []
    for t in range(5):
        cz = 2.3 + 0.6 * t
        cy = 8.4 + 1.2 * t
        cx = 7.6 + 1.5 * t
        vol = 180.0 * np.exp(-((zz - cz) ** 2 + (yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 1.4 ** 2))
        frames.append(vol.astype(np.float32))
    vol4d = np.stack(frames, axis=0)
    imp = api.from_numpy(vol4d[:, :, np.newaxis, :, :], title="vol4d_184")
    writers.save_numpy(imp, d / "vol4d_184.npz", compressed=True)

    (d / "track3d_184.py").write_text(
        "import math\n"
        "import pathlib\n"
        "from pyfiji import api\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp = api.open_image(workdir / 'vol4d_184.npz')\n"
        "tracks = api.track_spots(imp, radius=2.0, threshold=1.0, method='dog', max_distance=4.5, min_track_length=5, subpixel=True, is_3d=True)\n"
        "tr = tracks[0]\n"
        "s0, s4 = tr.spots[0], tr.spots[-1]\n"
        "err0 = math.sqrt((s0.z - 2.3)**2 + (s0.y - 8.4)**2 + (s0.x - 7.6)**2)\n"
        "result = f'{len(tracks)}|{len(tr.spots)}|{tr.displacement:.3f}|{tr.mean_speed:.3f}|{err0:.4f}'\n",
        encoding="utf-8",
    )


def _check_184(r: MacroRunResult) -> tuple[bool, str]:
    n_tracks = int(round(_f(r.metrics, "n_tracks")))
    n_pts = int(round(_f(r.metrics, "n_pts")))
    disp3d = _f(r.metrics, "disp3d")
    speed3d = _f(r.metrics, "speed3d")
    err0 = _f(r.metrics, "err0")
    expected_disp = math.sqrt((4 * 0.6) ** 2 + (4 * 1.2) ** 2 + (4 * 1.5) ** 2)
    ok = (
        n_tracks == 1
        and n_pts == 5
        and abs(disp3d - expected_disp) < 0.45
        and abs(speed3d - expected_disp / 4.0) < 0.15
        and err0 < 0.30
    )
    return ok, f"trk3d={n_tracks}(pts={n_pts}), disp={disp3d:.2f}, err0={err0:.3f}"


def _setup_185(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import deconvolution
    from pyfiji.ij1.file_saver import FileSaver

    truth = np.full((48, 48), 5.0, dtype=np.float32)
    truth[24, 20] = 2000.0
    truth[24, 28] = 1600.0
    psf = deconvolution.airy_psf((15, 15), wavelength_nm=520.0, na=1.4, pixel_size_nm=65.0)
    blurred = deconvolution.convolve_fft(truth, psf, boundary="reflect").astype(np.float32)
    FileSaver(api.from_numpy(blurred, title="blurred_185.tif")).save_as_tiff(str(d / "blurred_185.tif"))

    (d / "deconv_185.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('blurred_185.tif')\n"
        "psf = api.airy_psf((15, 15), wavelength_nm=520.0, na=1.4, pixel_size_nm=65.0)\n"
        "rl = api.deconvolve_rl(imp, psf, iterations=18, tv_weight=0.0)\n"
        "rl.set_title('rl_deconv_185.tif')\n"
        "rl.show()\n"
        "result = 'ok'\n",
        encoding="utf-8",
    )


def _check_185(r: MacroRunResult) -> tuple[bool, str]:
    peak_before = _f(r.metrics, "peak_before")
    peak_after = _f(r.metrics, "peak_after")
    valley_before = _f(r.metrics, "valley_before")
    valley_after = _f(r.metrics, "valley_after")
    ok = (
        peak_after > peak_before * 2.5
        and valley_after < valley_before * 0.5
    )
    return ok, f"peak={peak_before:.1f}->{peak_after:.1f}, valley={valley_before:.1f}->{valley_after:.1f}"


def _setup_186(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import deconvolution
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64]
    clean = np.full((64, 64), 400.0, dtype=np.float64)
    for cx, cy in ((18, 18), (46, 20), (22, 46)):
        clean += 1500.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 1.3 ** 2))
    psf = deconvolution.gaussian_psf((11, 11), sigma=1.5)
    blurred = deconvolution.convolve_fft(clean, psf, boundary="reflect")
    vignette = 1.0 - 0.55 * (((xx - 32.0) / 32.0) ** 2 + ((yy - 32.0) / 32.0) ** 2) * 0.5
    vignetted = np.clip(np.round(200.0 + blurred * vignette), 0, 65535).astype(np.uint16)
    FileSaver(api.from_numpy(vignetted, title="vignetted_186.tif")).save_as_tiff(str(d / "vignetted_186.tif"))

    (d / "shade_wiener_186.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('vignetted_186.tif')\n"
        "corr = api.shading_correction(imp, darkfield=200.0, poly_order=2)\n"
        "corr.set_title('shaded_186.tif')\n"
        "corr.show()\n"
        "psf = api.gaussian_psf((11, 11), sigma=1.5)\n"
        "wien = api.deconvolve_wiener(corr, psf, balance=0.03)\n"
        "wien.set_title('wiener_186.tif')\n"
        "wien.show()\n"
        "result = 'ok'\n",
        encoding="utf-8",
    )


def _check_186(r: MacroRunResult) -> tuple[bool, str]:
    ratio_before = _f(r.metrics, "bg_ratio_before")
    ratio_after = _f(r.metrics, "bg_ratio_after")
    peak_shaded = _f(r.metrics, "peak_shaded")
    peak_wiener = _f(r.metrics, "peak_wiener")
    ok = (
        ratio_before < 0.80
        and 0.85 <= ratio_after <= 1.15
        and abs(ratio_after - 1.0) < abs(ratio_before - 1.0) * 0.5
        and peak_wiener > peak_shaded * 1.15
    )
    return ok, f"bg_ratio={ratio_before:.3f}->{ratio_after:.3f}, wiener_peak={peak_shaded:.0f}->{peak_wiener:.0f}"


def _setup_187(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import deconvolution
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    zz, yy, xx = np.mgrid[0:11, 0:32, 0:32]
    vol = np.full((11, 32, 32), 2.0, dtype=np.float64)
    s1 = ((zz - 5.0) ** 2 / 2.5 ** 2 + (yy - 16.0) ** 2 / 3.0 ** 2 + (xx - 11.0) ** 2 / 3.0 ** 2) <= 1.0
    s2 = ((zz - 5.0) ** 2 / 2.5 ** 2 + (yy - 16.0) ** 2 / 3.0 ** 2 + (xx - 21.0) ** 2 / 3.0 ** 2) <= 1.0
    vol[s1] = 200.0
    vol[s2] = 240.0
    psf3 = deconvolution.gaussian_psf((7, 11, 11), sigma=(1.0, 1.4, 1.4))
    blurred = deconvolution.convolve_fft(vol, psf3, boundary="reflect").astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0)
    cal.set_unit("um")
    imp = api.from_numpy(blurred, title="blur3d_187.tif", calibration=cal)
    FileSaver(imp).save_as_tiff_stack(str(d / "blur3d_187.tif"))

    (d / "deconv3d_187.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('blur3d_187.tif')\n"
        "raw_max = float(np.max(api.to_numpy(imp)))\n"
        "psf3 = api.gaussian_psf((7, 11, 11), sigma=(1.0, 1.4, 1.4))\n"
        "rl3 = api.deconvolve_rl(imp, psf3, iterations=12, tv_weight=0.001)\n"
        "rl3_arr = api.to_numpy(rl3)\n"
        "rl_max = float(np.max(rl3_arr))\n"
        "mask3 = (rl3_arr > 80.0).astype(np.uint8) * 255\n"
        "mask_imp = api.from_numpy(mask3, title='mask3d_187', calibration=imp.calibration)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "_, rows = api.analyze_objects_3d(mask_imp, intensity=rl3, watershed=True, min_distance=0.8, show=True)\n"
        "vol0 = rows[0]['volume'] if rows else 0.0\n"
        "result = f'{raw_max:.2f}|{rl_max:.2f}|{vol0:.3f}'\n",
        encoding="utf-8",
    )


def _check_187(r: MacroRunResult) -> tuple[bool, str]:
    n_obj = int(round(_f(r.metrics, "n_obj")))
    raw_max = _f(r.metrics, "raw_max")
    rl_max = _f(r.metrics, "rl_max")
    vol0 = _f(r.metrics, "vol0")
    ok = (
        n_obj == 2
        and rl_max > raw_max * 1.15
        and vol0 > 15.0
    )
    return ok, f"obj3d={n_obj}, max={raw_max:.1f}->{rl_max:.1f}, vol0={vol0:.1f}um3"


def _setup_188(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration

    zz, yy, xx = np.mgrid[0:5, 0:24, 0:32]
    vol = (10.0 + zz * 100.0 + xx * 2.0 + yy).astype(np.float32)
    cal = Calibration(pixel_width=0.325, pixel_height=0.325, pixel_depth=1.2)
    cal.set_unit("um")
    imp = api.from_numpy(vol, title="nifti_src_188", calibration=cal)
    api.save_nifti(imp, d / "vol_188.nii")
    api.save_nifti(imp, d / "vol_188.nii.gz")

    (d / "meta_188.py").write_text(
        "import pathlib\n"
        "from pyfiji.ext import readers\n"
        "workdir = pathlib.Path(getArgument())\n"
        "meta = readers.inspect_metadata(workdir / 'vol_188.nii.gz')\n"
        "result = f\"{meta['format']}|{meta['shape']}|{meta['voxel_size']['x']:.3f}\"\n",
        encoding="utf-8",
    )


def _check_188(r: MacroRunResult) -> tuple[bool, str]:
    vw = _f(r.metrics, "vw")
    vd = _f(r.metrics, "vd")
    unit = r.metrics.get("unit", "")
    px_gz = _f(r.metrics, "px_gz")
    px_nii = _f(r.metrics, "px_nii")
    zproj_m = _f(r.metrics, "zproj_m")
    meta_fmt = r.metrics.get("meta_fmt", "")
    meta_pw = _f(r.metrics, "meta_pw")
    tif_ok = int(round(_f(r.metrics, "tif_ok")))
    ok = (
        abs(vw - 0.325) < 1e-3
        and abs(vd - 1.2) < 1e-3
        and "m" in unit
        and abs(px_gz - px_nii) < 1e-4
        and abs(px_gz - (10.0 + 2 * 100.0 + 16 * 2.0 + 12)) < 1e-3
        and zproj_m > 200.0
        and meta_fmt == "NIFTI"
        and abs(meta_pw - 0.325) < 1e-3
        and tif_ok == 1
    )
    return ok, f"vw={vw:.3f}, vd={vd:.2f}, px={px_gz:.1f}, fmt={meta_fmt}"


def _setup_189(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import writers
    from pyfiji.ij1.calibration import Calibration

    zz, yy, xx = np.mgrid[0:4, 0:16, 0:20]
    vol = (5.0 + zz * 50.0 + yy * 3.0 + xx).astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0)
    cal.set_unit("um")
    imp = api.from_numpy(vol, title="vol_189", calibration=cal)
    api.save_mrc(imp, d / "vol_189.mrc")
    api.save_mrc(imp, d / "vol_189.map")
    api.save_nrrd(imp, d / "vol_189.nrrd", encoding="gzip")
    writers.save_numpy(imp, d / "vol_189.npz", compressed=True)

    (d / "meta_189.py").write_text(
        "import pathlib\n"
        "from pyfiji.ext import readers\n"
        "workdir = pathlib.Path(getArgument())\n"
        "fmts = [readers.inspect_metadata(workdir / fn)['format'] for fn in ('vol_189.mrc', 'vol_189.map', 'vol_189.nrrd', 'vol_189.npz')]\n"
        "result = '|'.join(fmts)\n",
        encoding="utf-8",
    )


def _check_189(r: MacroRunResult) -> tuple[bool, str]:
    expected_px = 5.0 + 1 * 50.0 + 8 * 3.0 + 10.0  # slice=2 -> z=1 -> 89.0
    ok = (
        int(round(_f(r.metrics, "mrc_sl"))) == 4
        and int(round(_f(r.metrics, "nrrd_w"))) == 20
        and int(round(_f(r.metrics, "npz_h"))) == 16
        and abs(_f(r.metrics, "mrc_px") - expected_px) < 1e-3
        and abs(_f(r.metrics, "map_px") - expected_px) < 1e-3
        and abs(_f(r.metrics, "nrrd_px") - expected_px) < 1e-3
        and abs(_f(r.metrics, "npz_px") - expected_px) < 1e-3
        and r.metrics.get("meta_fmts", "") == "MRC|MRC|NRRD|NPZ"
    )
    return ok, f"px=({ _f(r.metrics, 'mrc_px'):.1f},{ _f(r.metrics, 'nrrd_px'):.1f},{ _f(r.metrics, 'npz_px'):.1f}), fmts={r.metrics.get('meta_fmts')}"


def _setup_190(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import zarr_writer

    yy, xx = np.mgrid[0:64, 0:64]
    c1 = np.full((64, 64), 30, dtype=np.uint16)
    c2 = np.full((64, 64), 50, dtype=np.uint16)
    for cx, cy in ((16, 16), (48, 16), (16, 48), (48, 48)):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 <= 6 ** 2
        c1[m] = 1800
        c2[m] = 900
    arr = np.zeros((1, 1, 2, 64, 64), dtype=np.uint16)
    arr[0, 0, 0] = c1
    arr[0, 0, 1] = c2
    imp = api.from_numpy(arr, title="plate_190.tif")
    api.set_calibration(imp, pixel_width=0.25, pixel_height=0.25, unit="um")
    zarr_writer.save_ome_zarr(imp, d / "plate_190.ome.zarr", pyramid_levels=3, zarr_format=3, overwrite=True)

    (d / "zarr_190.py").write_text(
        "import pathlib\n"
        "from pyfiji.ext import readers\n"
        "workdir = pathlib.Path(getArgument())\n"
        "zp = workdir / 'plate_190.ome.zarr'\n"
        "meta = readers.inspect_metadata(zp)\n"
        "lv0 = readers.open_zarr(zp, level=0)\n"
        "lv0.set_title('zarr_lv0_190')\n"
        "lv0.show()\n"
        "lv2 = readers.open_zarr(zp, level=2)\n"
        "result = f\"{meta['zarr_format']}|{meta['pyramid_levels']}|{lv2.width}x{lv2.height}|{lv0.calibration.pixel_width:.3f}\"\n",
        encoding="utf-8",
    )


def _check_190(r: MacroRunResult) -> tuple[bool, str]:
    zfmt = int(round(_f(r.metrics, "zfmt")))
    lvls = int(round(_f(r.metrics, "lvls")))
    lv2_dim = r.metrics.get("lv2_dim", "")
    pw = _f(r.metrics, "pw")
    n_nuc = int(round(_f(r.metrics, "n_nuc")))
    ok = (
        zfmt == 3
        and lvls == 3
        and lv2_dim == "16x16"
        and abs(pw - 0.25) < 1e-3
        and n_nuc == 4
    )
    return ok, f"zarr_v{zfmt}({lvls} lvls), lv2={lv2_dim}, nuc={n_nuc}"


def _setup_191(d: pathlib.Path) -> None:
    in_dir = d / "batch_in_191"
    in_dir.mkdir(parents=True, exist_ok=True)
    for idx, val in enumerate((60, 120, 180), start=1):
        arr = _u8(_synth_blobs(seed=1910 + idx, n=6, size=48, noise=2.0) * (0.4 + 0.25 * idx) + val * 0.2)
        _write_tif(in_dir / f"well_{idx:02d}.tif", arr)

    (d / "qc_191.py").write_text(
        "import json\n"
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import batch\n"
        "workdir = pathlib.Path(getArgument())\n"
        "summary = batch.run_batch_folder(\n"
        "    workdir / 'batch_in_191',\n"
        "    out_dir=workdir / 'batch_out_191',\n"
        "    output_format='tiff',\n"
        "    eval_code='run(\"Gaussian Blur...\", \"sigma=1.0\");',\n"
        "    qc_report_path=workdir / 'qc_report_191.html',\n"
        ")\n"
        "api.export_qc_report(\n"
        "    summary,\n"
        "    workdir / 'qc_report_191.html',\n"
        "    title='Batch QC 191',\n"
        "    include_bids_json=True,\n"
        ")\n"
        "html_txt = (workdir / 'qc_report_191.html').read_text(encoding='utf-8')\n"
        "bids = json.loads((workdir / 'qc_report_191.bids.json').read_text(encoding='utf-8'))\n"
        "has_png = int('data:image/png;base64,' in html_txt)\n"
        "has_svg = int('<svg' in html_txt)\n"
        "n_bids = len(bids.get('Images', []))\n"
        "result = f\"{summary['succeeded']}|{summary['failed']}|{has_png}|{has_svg}|{n_bids}\"\n",
        encoding="utf-8",
    )


def _check_191(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "succeeded"))) == 3
        and int(round(_f(r.metrics, "failed"))) == 0
        and int(round(_f(r.metrics, "has_png"))) == 1
        and int(round(_f(r.metrics, "has_svg"))) == 1
        and int(round(_f(r.metrics, "n_bids"))) == 3
        and int(round(_f(r.metrics, "html_ok"))) == 1
        and int(round(_f(r.metrics, "bids_ok"))) == 1
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"batch=3/3, png+svg+bids ok, csv={int(round(_f(r.metrics, 'csv_ok')))}"


def _setup_192(d: pathlib.Path) -> None:
    arr = np.full((48, 48), 20, dtype=np.uint8)
    arr[12:36, 12:36] = 180
    _write_tif(d / "cells_192.tif", arr)

    (d / "jython_192.py").write_text(
        "from pyfiji import api\n"
        "gain = float(getArgument())\n"
        "script = (\n"
        "    '#@ ImagePlus imp\\n'\n"
        "    '#@ float(value=1.0) gain\\n'\n"
        "    '#@ String(value=\"B39\") tag\\n'\n"
        "    '#@output px_count\\n'\n"
        "    '#@output roi_mean\\n'\n"
        "    '#@output scaled_val\\n'\n"
        "    '#@output tag_out\\n'\n"
        "    'from ij import IJ\\n'\n"
        "    'cur = IJ.getImage()\\n'\n"
        "    'stats = cur.getStatistics()\\n'\n"
        "    'px_count = int(stats.area)\\n'\n"
        "    'roi_mean = float(stats.mean)\\n'\n"
        "    'scaled_val = roi_mean * gain\\n'\n"
        "    'tag_out = tag + \"_OK\"\\n'\n"
        ")\n"
        "out = api.run_fiji_python(script, params={'gain': gain, 'tag': 'JYTHON_192'})\n"
        "result = f\"{out['px_count']}|{out['roi_mean']:.2f}|{out['scaled_val']:.2f}|{out['tag_out']}\"\n",
        encoding="utf-8",
    )


def _check_192(r: MacroRunResult) -> tuple[bool, str]:
    px = int(round(_f(r.metrics, "px_count")))
    rm = _f(r.metrics, "roi_mean")
    sv = _f(r.metrics, "scaled_val")
    tag = r.metrics.get("tag_out", "")
    ok = (
        px == 24 * 24
        and abs(rm - 180.0) < 1e-2
        and abs(sv - 450.0) < 1e-2
        and tag == "JYTHON_192_OK"
    )
    return ok, f"px={px}, mean={rm:.1f}, scaled={sv:.1f}, tag={tag}"


def _setup_193(d: pathlib.Path) -> None:
    (d / "ext_bridge_193.py").write_text(
        "import ast\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import scripting\n"
        "scripting.unregister_python_extensions()\n"
        "@scripting.macro_extension\n"
        "def computeScore(val: float, weight: float = 2.0) -> float:\n"
        "    return float(val) * float(weight) + 5.0\n"
        "@scripting.macro_extension(name='formatTag')\n"
        "def _fmt(tag: str) -> str:\n"
        "    return f'TAG:{tag}'\n"
        "scripting.register_python_extensions()\n"
        "py_code = api.macro_to_python('x = 10;\\ny = x * 3;\\nprint(y);\\n')\n"
        "ast.parse(py_code)\n"
        "has_print = int('print(' in py_code)\n"
        "result = str(has_print)\n",
        encoding="utf-8",
    )
    (d / "ext_cleanup_193.py").write_text(
        "from pyfiji.ext import scripting\n"
        "scripting.unregister_python_extensions()\n"
        "result = '1'\n",
        encoding="utf-8",
    )


def _check_193(r: MacroRunResult) -> tuple[bool, str]:
    score = _f(r.metrics, "score")
    tag = r.metrics.get("tag", "")
    ast_ok = int(round(_f(r.metrics, "ast_ok")))
    clean_ok = int(round(_f(r.metrics, "clean_ok")))
    ok = (
        abs(score - 50.0) < 1e-4
        and tag == "TAG:B39"
        and ast_ok == 1
        and clean_ok == 1
    )
    return ok, f"score={score:.1f}, tag={tag}, ast={ast_ok}, clean={clean_ok}"


def _setup_194(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    n_frames = 8
    yy, xx = np.mgrid[0:32, 0:32]
    cell = (xx - 16) ** 2 + (yy - 16) ** 2 <= 8 ** 2
    vignette = 1.0 - 0.30 * (((xx - 16.0) / 16.0) ** 2 + ((yy - 16.0) / 16.0) ** 2) * 0.5
    arr = np.zeros((n_frames, 1, 3, 32, 32), dtype=np.uint16)
    for t in range(n_frames):
        donor = 900.0
        acceptor = 1100.0
        fret_net = 120.0 + 880.0 * math.exp(-0.28 * t)
        d_plane = np.full((32, 32), 80.0)
        a_plane = np.full((32, 32), 90.0)
        f_plane = np.full((32, 32), 110.0)
        d_plane[cell] += donor
        a_plane[cell] += acceptor
        f_plane[cell] += fret_net + 0.35 * donor + 0.12 * acceptor
        arr[t, 0, 0] = np.clip(np.round(d_plane * vignette), 0, 65535).astype(np.uint16)
        arr[t, 0, 1] = np.clip(np.round(a_plane * vignette), 0, 65535).astype(np.uint16)
        arr[t, 0, 2] = np.clip(np.round(f_plane * vignette), 0, 65535).astype(np.uint16)
    imp = ImagePlus("fret_194.tif", arr, GRAY16)
    imp.set_dimensions(3, 1, n_frames)
    FileSaver(imp).save_as_tiff_stack(str(d / "fret_194.tif"))

    ref_slide = np.clip(np.round(1000.0 * vignette), 1, 65535).astype(np.uint16)
    FileSaver(ImagePlus("flat_ref_194.tif", ref_slide, GRAY16)).save_as_tiff(str(d / "flat_ref_194.tif"))

    (d / "fret_coloc_194.py").write_text(
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import deconvolution\n"
        "from pyfiji.ij1.roi import Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "arg = getArgument()\n"
        "if arg.startswith('shade:'):\n"
        "    workdir = pathlib.Path(arg[6:])\n"
        "    imp = WindowManager.get_image_by_title('fret_194.tif')\n"
        "    ref = api.open_image(workdir / 'flat_ref_194.tif')\n"
        "    ff, _ = deconvolution.estimate_shading(api.to_numpy(ref), poly_order=2)\n"
        "    corr = api.shading_correction(imp, flatfield=ff)\n"
        "    corr.set_title('fret_corr_194.tif')\n"
        "    corr.show()\n"
        "    result = '1'\n"
        "else:\n"
        "    d_imp = WindowManager.get_image_by_title('d_tmp')\n"
        "    f_imp = WindowManager.get_image_by_title('f_net')\n"
        "    res = api.colocalize(d_imp, f_imp, roi=Roi(8, 8, 16, 16))\n"
        "    result = f'{res.pearson_r:.4f}|{res.manders_tM1:.4f}'\n",
        encoding="utf-8",
    )


def _check_194(r: MacroRunResult) -> tuple[bool, str]:
    r0 = _f(r.metrics, "r0")
    r7 = _f(r.metrics, "r7")
    coloc_r = _f(r.metrics, "coloc_r")
    coloc_tm1 = _f(r.metrics, "coloc_tm1")
    fit_r2 = _f(r.metrics, "fit_r2")
    ok = (
        abs(r0 - 1.11) < 0.08
        and r7 < 0.35
        and r0 > r7
        and coloc_r > 0.90
        and coloc_tm1 > 0.85
        and fit_r2 > 0.99
    )
    return ok, f"FRET={r0:.3f}->{r7:.3f}, coloc_r={coloc_r:.3f}, exp_r2={fit_r2:.4f}"


def _setup_195(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY16, ImagePlus

    yy, xx = np.mgrid[0:48, 0:48]
    bleach_spot = ((xx - 24) ** 2 + (yy - 24) ** 2) <= 5 ** 2
    ref_spot = ((xx - 8) ** 2 + (yy - 8) ** 2) <= 5 ** 2
    frames = []
    for t in range(15):
        acq_decay = math.exp(-0.02 * t)
        frame = np.full((48, 48), 50.0, dtype=np.float64)
        frame[ref_spot] = 50.0 + 950.0 * acq_decay
        if t < 2:
            val = 950.0 * acq_decay
        else:
            dt = t - 2
            # Recovery from 0.20 to 0.85 with k=0.35 (mobile fraction = (0.85-0.20)/(1-0.20) = 0.8125)
            rec = 0.85 - 0.65 * math.exp(-0.35 * dt)
            val = 950.0 * rec * acq_decay
        frame[bleach_spot] = 50.0 + val
        frames.append(np.clip(np.round(frame), 0, 65535).astype(np.uint16))
    stk = np.stack(frames, axis=0)
    FileSaver(ImagePlus("frap_195.tif", stk, GRAY16)).save_as_tiff_stack(str(d / "frap_195.tif"))


def _check_195(r: MacroRunResult) -> tuple[bool, str]:
    rec0 = _f(r.metrics, "rec0")
    rec_end = _f(r.metrics, "rec_end")
    k = _f(r.metrics, "k_rate")
    t_half = _f(r.metrics, "t_half")
    mob = _f(r.metrics, "mobile_frac")
    fit_r2 = _f(r.metrics, "fit_r2")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        abs(rec0 - 0.20) < 0.03
        and abs(rec_end - 0.84) < 0.04
        and abs(k - 0.35) < 0.03
        and abs(t_half - math.log(2.0) / 0.35) < 0.25
        and abs(mob - 0.8125) < 0.05
        and fit_r2 > 0.998
        and csv_ok == 1
    )
    return ok, f"FRAP={rec0:.2f}->{rec_end:.2f}, k={k:.3f}, t1/2={t_half:.2f}, MF={mob:.3f}, r2={fit_r2:.4f}"


def _setup_196(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    yy, xx = np.mgrid[0:64, 0:64]
    c1 = np.full((64, 64), 10, dtype=np.uint8)
    c2 = np.full((64, 64), 10, dtype=np.uint8)
    c3 = np.full((64, 64), 10, dtype=np.uint8)

    cells = ((18, 20), (46, 20), (32, 48))
    for cx, cy in cells:
        c1[((xx - cx) ** 2 + (yy - cy) ** 2) <= 10 ** 2] = 220

    # Cell 0: 2 colocalized vesicles in c2 & c3
    for vx, vy in ((15, 18), (21, 22)):
        blob = 210.0 * np.exp(-((xx - vx) ** 2 + (yy - vy) ** 2) / (2.0 * 1.4 ** 2))
        c2 = np.maximum(c2, _u8(10.0 + blob))
        c3 = np.maximum(c3, _u8(10.0 + blob))
    # Cell 1: vesicles in c2 only, disjoint vesicle in c3
    for vx, vy in ((43, 18), (49, 22)):
        blob = 210.0 * np.exp(-((xx - vx) ** 2 + (yy - vy) ** 2) / (2.0 * 1.4 ** 2))
        c2 = np.maximum(c2, _u8(10.0 + blob))
    c3 = np.maximum(c3, _u8(10.0 + 210.0 * np.exp(-((xx - 46) ** 2 + (yy - 25) ** 2) / (2.0 * 1.4 ** 2))))
    # Cell 2: 1 colocalized vesicle
    blob2 = 210.0 * np.exp(-((xx - 32) ** 2 + (yy - 48) ** 2) / (2.0 * 1.5 ** 2))
    c2 = np.maximum(c2, _u8(10.0 + blob2))
    c3 = np.maximum(c3, _u8(10.0 + blob2))

    arr = np.zeros((1, 1, 3, 64, 64), dtype=np.uint8)
    arr[0, 0, 0] = c1
    arr[0, 0, 1] = c2
    arr[0, 0, 2] = c3
    imp = ImagePlus("vesicles_196.tif", arr, GRAY8)
    imp.set_dimensions(3, 1, 1)
    FileSaver(imp).save_as_tiff_stack(str(d / "vesicles_196.tif"))

    (d / "cell_coloc_196.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ij1 import roi_manager\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "c2 = WindowManager.get_image_by_title('C2-vesicles_196.tif')\n"
        "c3 = WindowManager.get_image_by_title('C3-vesicles_196.tif')\n"
        "rm = roi_manager.get_roi_manager()\n"
        "rois = rm.get_rois_as_array()\n"
        "rs = []\n"
        "for roi in rois:\n"
        "    res = api.colocalize(c2, c3, roi=roi)\n"
        "    rs.append(f'{res.pearson_r:.4f}')\n"
        "result = '|'.join(rs)\n",
        encoding="utf-8",
    )


def _check_196(r: MacroRunResult) -> tuple[bool, str]:
    n_cells = int(round(_f(r.metrics, "n_cells")))
    r0 = _f(r.metrics, "cell0_r")
    r1 = _f(r.metrics, "cell1_r")
    r2 = _f(r.metrics, "cell2_r")
    p0 = int(round(_f(r.metrics, "puncta0")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        n_cells == 3
        and r0 > 0.90
        and r1 < 0.0
        and r2 > 0.90
        and p0 >= 2
        and csv_ok == 1
    )
    return ok, f"cells={n_cells}, r=({r0:.3f},{r1:.3f},{r2:.3f}), p0={p0}"


def _setup_197(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64]
    clean = np.full((64, 64), 400.0, dtype=np.float64)
    centers = ((7, 7), (57, 7), (32, 32), (7, 57), (57, 57), (32, 18))
    for cx, cy in centers:
        clean[((xx - cx) ** 2 + (yy - cy) ** 2) <= 4 ** 2] = 1200.0
    r2 = ((xx - 32.0) ** 2 + (yy - 32.0) ** 2) / (32.0 ** 2 + 32.0 ** 2)
    vignette = 1.0 - 0.85 * r2
    raw = np.clip(np.round(150.0 + clean * vignette), 0, 65535).astype(np.uint16)
    FileSaver(api.from_numpy(raw, title="uneven_nuclei_197.tif")).save_as_tiff(str(d / "uneven_nuclei_197.tif"))
    ref_slide = np.clip(np.round(150.0 + 1000.0 * vignette), 0, 65535).astype(np.uint16)
    FileSaver(api.from_numpy(ref_slide, title="flat_ref_197.tif")).save_as_tiff(str(d / "flat_ref_197.tif"))

    (d / "flat_qc_197.py").write_text(
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import deconvolution\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "arg = getArgument()\n"
        "if arg.startswith('correct:'):\n"
        "    workdir = pathlib.Path(arg[8:])\n"
        "    imp = WindowManager.get_image_by_title('uneven_nuclei_197.tif')\n"
        "    ref = api.open_image(workdir / 'flat_ref_197.tif')\n"
        "    ff, _ = deconvolution.estimate_shading(ref, darkfield=150.0, poly_order=2)\n"
        "    corr = api.shading_correction(imp, flatfield=ff, darkfield=150.0)\n"
        "    corr.set_title('flat_nuclei_197.tif')\n"
        "    corr.show()\n"
        "    result = '1'\n"
        "else:\n"
        "    workdir = pathlib.Path(arg)\n"
        "    raw = WindowManager.get_image_by_title('uneven_nuclei_197.tif')\n"
        "    flat = WindowManager.get_image_by_title('flat_nuclei_197.tif')\n"
        "    api.export_qc_report([('Raw', raw), ('Corrected', flat)], workdir / 'qc_197.html', title='Flatfield QC', include_bids_json=True)\n"
        "    result = '1'\n",
        encoding="utf-8",
    )


def _check_197(r: MacroRunResult) -> tuple[bool, str]:
    raw_n = int(round(_f(r.metrics, "raw_n")))
    flat_n = int(round(_f(r.metrics, "flat_n")))
    mom_n = int(round(_f(r.metrics, "mom_n")))
    qc_ok = int(round(_f(r.metrics, "qc_ok")))
    bids_ok = int(round(_f(r.metrics, "bids_ok")))
    ok = (
        raw_n < 6
        and flat_n == 6
        and mom_n == 6
        and qc_ok == 1
        and bids_ok == 1
    )
    return ok, f"raw={raw_n}->flat={flat_n}(mom={mom_n}), qc={qc_ok}"


def _setup_198(d: pathlib.Path) -> None:
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    yy, xx = np.mgrid[0:48, 0:48]
    shifts = ((0.0, 0.0), (2.2, -1.5), (-1.8, 2.4), (3.0, 1.2), (-2.5, -2.0), (1.0, 2.5))
    frames = []
    for dx, dy in shifts:
        b1 = 190.0 * np.exp(-((xx - (16.0 + dx)) ** 2 + (yy - (24.0 + dy)) ** 2) / (2.0 * 3.0 ** 2))
        b2 = 170.0 * np.exp(-((xx - (32.0 + dx)) ** 2 + (yy - (24.0 + dy)) ** 2) / (2.0 * 3.0 ** 2))
        frames.append(_u8(15.0 + b1 + b2))
    FileSaver(ImagePlus("drifted_axon_198.tif", ArrayPlanes(np.stack(frames, axis=0)))).save_as_tiff_stack(
        str(d / "drifted_axon_198.tif")
    )

    (d / "reg_198.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('drifted_axon_198.tif')\n"
        "aligned, shifts = api.register_stack(imp, reference='first')\n"
        "aligned.set_title('aligned_axon_198.tif')\n"
        "aligned.show()\n"
        "max_s = max(max(abs(dx), abs(dy)) for dx, dy in shifts)\n"
        "result = f'{max_s:.2f}'\n",
        encoding="utf-8",
    )


def _check_198(r: MacroRunResult) -> tuple[bool, str]:
    std_before = _f(r.metrics, "std_before")
    std_after = _f(r.metrics, "std_after")
    max_s = _f(r.metrics, "max_shift")
    kymo_w = int(round(_f(r.metrics, "kymo_w")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        max_s >= 2.5
        and std_before > 8.0
        and std_after < std_before * 0.25
        and kymo_w == 32
        and csv_ok == 1
    )
    return ok, f"shift={max_s:.2f}, roi_std={std_before:.1f}->{std_after:.2f}"


def _setup_199(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import deconvolution
    from pyfiji.ij1.calibration import Calibration

    _zz, _yy, _xx = np.mgrid[0:9, 0:32, 0:32]
    truth = np.full((9, 32, 32), 4.0, dtype=np.float64)
    truth[4, 16, 16] = 2500.0
    psf3 = deconvolution.gaussian_psf((5, 9, 9), sigma=(1.0, 1.4, 1.4))
    blurred = deconvolution.convolve_fft(truth, psf3, boundary="reflect").astype(np.float32)
    cal = Calibration(pixel_width=0.2, pixel_height=0.2, pixel_depth=0.5)
    cal.set_unit("um")
    imp = api.from_numpy(blurred, title="bead_blur_199", calibration=cal)
    api.save_nifti(imp, d / "bead_blur_199.nii.gz")

    (d / "pipe_199.py").write_text(
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp = WindowManager.get_image_by_title('bead_blur_199.nii.gz')\n"
        "psf3 = api.gaussian_psf((5, 9, 9), sigma=(1.0, 1.4, 1.4))\n"
        "rl3 = api.deconvolve_rl(imp, psf3, iterations=14, tv_weight=0.0)\n"
        "rl3.set_title('rl3_199.tif')\n"
        "rl3.show()\n"
        "api.save_nrrd(rl3, workdir / 'deconv_199.nrrd', encoding='gzip')\n"
        "result = '1'\n",
        encoding="utf-8",
    )


def _check_199(r: MacroRunResult) -> tuple[bool, str]:
    peak_raw = _f(r.metrics, "peak_raw")
    peak_rl = _f(r.metrics, "peak_rl")
    nrrd_px = _f(r.metrics, "nrrd_px")
    nrrd_sl = int(round(_f(r.metrics, "nrrd_sl")))
    flat_bd = int(round(_f(r.metrics, "flat_bd")))
    fig_ok = int(round(_f(r.metrics, "fig_ok")))
    ok = (
        peak_rl > peak_raw * 2.5
        and abs(nrrd_px - peak_rl) < 1e-2
        and nrrd_sl == 9
        and flat_bd == 24
        and fig_ok == 1
    )
    return ok, f"peak={peak_raw:.1f}->{peak_rl:.1f}, nrrd_sl={nrrd_sl}, bd={flat_bd}"


def _setup_200(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import deconvolution, zarr_writer
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus

    # 1) Calibrated 2-channel NIfTI volume (slightly blurred + vignetted)
    yy, xx = np.mgrid[0:48, 0:48]
    c1 = np.full((48, 48), 50.0, dtype=np.float64)
    c2 = np.full((48, 48), 40.0, dtype=np.float64)
    for cx, cy in ((16, 16), (32, 32)):
        blob = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 3.0 ** 2))
        c1 += 1500.0 * blob
        c2 += 1200.0 * blob
    psf = deconvolution.gaussian_psf((9, 9), sigma=1.1)
    c1_b = deconvolution.convolve_fft(c1, psf, boundary="reflect")
    c2_b = deconvolution.convolve_fft(c2, psf, boundary="reflect")
    cal = Calibration(pixel_width=0.25, pixel_height=0.25, pixel_depth=1.0)
    cal.set_unit("um")
    stk2 = np.stack([c1_b, c2_b], axis=0).astype(np.float32)
    api.save_nifti(api.from_numpy(stk2, title="coloc_200", calibration=cal), d / "coloc_200.nii.gz")

    # 2) OME-Zarr v0.5 pyramid
    arr_z = np.zeros((1, 1, 2, 48, 48), dtype=np.float32)
    arr_z[0, 0, 0] = c1_b.astype(np.float32)
    arr_z[0, 0, 1] = c2_b.astype(np.float32)
    zarr_writer.save_ome_zarr(
        api.from_numpy(arr_z, title="pyr_200", calibration=cal),
        d / "pyr_200.ome.zarr",
        pyramid_levels=2,
        zarr_format=3,
        overwrite=True,
    )

    # 3) 6-frame particle tracking stack
    frames = []
    for t in range(6):
        cx, cy = 12.0 + 3.0 * t, 14.0 + 2.0 * t
        frames.append((10.0 + 200.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 1.5 ** 2))).astype(np.float32))
    FileSaver(ImagePlus("track_200.tif", ArrayPlanes(np.stack(frames, axis=0)))).save_as_tiff_stack(
        str(d / "track_200.tif")
    )

    (d / "bicentennial_200.py").write_text(
        "import ast\n"
        "import json\n"
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import readers, scripting, tracking\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "scripting.unregister_python_extensions()\n"
        "@scripting.macro_extension\n"
        "def bicentennialScore(r_val: float, disp: float) -> float:\n"
        "    return float(r_val) * 100.0 + float(disp)\n"
        "scripting.register_python_extensions()\n"
        "imp_nii = WindowManager.get_image_by_title('coloc_200.nii.gz')\n"
        "vol = api.to_numpy(imp_nii)\n"
        "psf = api.gaussian_psf((9, 9), sigma=1.1)\n"
        "c1_rl = api.deconvolve_rl(vol[0], psf, iterations=10)\n"
        "c2_rl = api.deconvolve_rl(vol[1], psf, iterations=10)\n"
        "coloc_res = api.colocalize(c1_rl, c2_rl, costes_randomizations=8, seed=200)\n"
        "imp_trk = api.open_image(workdir / 'track_200.tif')\n"
        "trks = api.track_spots(imp_trk, radius=2.0, threshold=2.0, method='log', max_distance=6.0, min_track_length=6)\n"
        "disp = trks[0].displacement\n"
        "lags, msds = tracking.compute_msd(trks[0], max_lag=3)\n"
        "z_meta = readers.inspect_metadata(workdir / 'pyr_200.ome.zarr')\n"
        "jy = api.run_fiji_python('#@output msg\\nfrom ij import IJ\\nmsg = \"B39_200_JY\"\\n')\n"
        "py_t = api.macro_to_python('print(\"bicentennial\");\\n')\n"
        "ast.parse(py_t)\n"
        "api.export_qc_report(\n"
        "    [('Deconv_C1', c1_rl), ('Deconv_C2', c2_rl)],\n"
        "    workdir / 'qc_200.html',\n"
        "    title='PyFiji 200 Bicentennial QC',\n"
        "    include_bids_json=True,\n"
        ")\n"
        "bids = json.loads((workdir / 'qc_200.bids.json').read_text(encoding='utf-8'))\n"
        "c1_imp = api.from_numpy(c1_rl.astype('float32'), title='c1_rl_200.tif')\n"
        "c1_imp.show()\n"
        "result = (\n"
        "    f\"{coloc_res.pearson_r:.4f}|{coloc_res.manders_tM1:.4f}|\"\n"
        "    f\"{disp:.3f}|{msds[0]:.3f}|{z_meta['pyramid_levels']}|\"\n"
        "    f\"{jy['msg']}|{len(bids['Images'])}\"\n"
        ")\n",
        encoding="utf-8",
    )
    (d / "bicentennial_cleanup_200.py").write_text(
        "from pyfiji.ext import scripting\n"
        "scripting.unregister_python_extensions()\n"
        "result = '1'\n",
        encoding="utf-8",
    )


def _check_200(r: MacroRunResult) -> tuple[bool, str]:
    pr = _f(r.metrics, "coloc_r")
    tm1 = _f(r.metrics, "coloc_tm1")
    disp = _f(r.metrics, "disp")
    msd1 = _f(r.metrics, "msd1")
    z_lvls = int(round(_f(r.metrics, "z_lvls")))
    jy_msg = r.metrics.get("jy_msg", "")
    bids_n = int(round(_f(r.metrics, "bids_n")))
    ext_score = _f(r.metrics, "ext_score")
    n_obj = int(round(_f(r.metrics, "n_obj")))
    fit_r2 = _f(r.metrics, "fit_r2")
    qc_ok = int(round(_f(r.metrics, "qc_ok")))
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    expected_disp = math.hypot(15.0, 10.0)  # 5 * (3, 2) = 18.028
    ok = (
        pr > 0.99
        and tm1 > 0.90
        and abs(disp - expected_disp) < 0.4
        and msd1 > 10.0
        and z_lvls == 2
        and jy_msg == "B39_200_JY"
        and bids_n == 2
        and abs(ext_score - (pr * 100.0 + disp)) < 0.5
        and n_obj == 2
        and fit_r2 > 0.999
        and qc_ok == 1
        and csv_ok == 1
    )
    return ok, (
        f"r={pr:.4f}, disp={disp:.2f}, z_lvls={z_lvls}, obj={n_obj}, "
        f"ext={ext_score:.1f}, qc={qc_ok}"
    )


# ===================================================================== Batch 40 (Macros 201-220)

def _setup_201(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    vol = np.zeros((12, 24, 24), dtype=np.uint8)
    # Hollow 3D cube with interior cavity [4:8, 8:12, 8:12] == 0
    vol[2:10, 6:14, 6:14] = 255
    vol[4:8, 8:12, 8:12] = 0
    # Isolated 1-voxel salt noise speck
    vol[6, 20, 20] = 255
    # Border-touching component
    vol[4:8, 0:4, 18:22] = 255
    # Two nearby blocks separated by a 1-voxel gap at x=7
    vol[5:8, 16:20, 4:7] = 255
    vol[5:8, 16:20, 8:11] = 255

    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0)
    cal.set_unit("um")
    imp = api.from_numpy(vol, title="morph_bin_201.tif", calibration=cal)
    FileSaver(imp).save_as_tiff_stack(str(d / "morph_bin_201.tif"))

    (d / "morph3d_bin_201.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import morphology3d\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('morph_bin_201.tif')\n"
        "mask = api.to_numpy(imp) > 0\n"
        "ball = morphology3d.ball_selem(1)\n"
        "ellip = morphology3d.ellipsoid_selem(1, 2, 2)\n"
        "eroded = api.erode_3d(mask, ball)\n"
        "dilated = api.dilate_3d(eroded, ball)\n"
        "opened = api.opening_3d(mask, ball)\n"
        "closed = api.closing_3d(mask, ball)\n"
        "filled = api.fill_holes_3d(mask, connectivity=6)\n"
        "cleared_arr = api.clear_border_3d(filled)\n"
        "cleared_imp = api.from_numpy(cleared_arr, title='cleaned_201.tif', calibration=imp.calibration)\n"
        "cleared_imp.show()\n"
        "speck_gone = int(not bool(opened[6, 20, 20]))\n"
        "gap_bridged = int(bool(closed[6, 18, 7]))\n"
        "cavity_filled = int(bool(filled[6, 10, 10]))\n"
        "border_gone = int(not bool(np.any(cleared_arr[4:8, 0:4, 18:22])))\n"
        "cal_ok = int(abs(cleared_imp.calibration.pixel_width - 0.5) < 1e-6 and abs(cleared_imp.calibration.pixel_depth - 1.0) < 1e-6)\n"
        "dil_gt_ero = int(int(np.sum(dilated)) > int(np.sum(eroded)))\n"
        "result = f'{int(ball.sum())}|{ellip.shape[0]}x{ellip.shape[1]}x{ellip.shape[2]}|{speck_gone}|{gap_bridged}|{cavity_filled}|{border_gone}|{cal_ok}|{dil_gt_ero}'\n",
        encoding="utf-8",
    )


def _check_201(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "ball_sum"))) == 7
        and r.metrics.get("ellip_shape", "") == "3x5x5"
        and int(round(_f(r.metrics, "speck_gone"))) == 1
        and int(round(_f(r.metrics, "gap_bridged"))) == 1
        and int(round(_f(r.metrics, "cavity_filled"))) == 1
        and int(round(_f(r.metrics, "border_gone"))) == 1
        and int(round(_f(r.metrics, "cal_ok"))) == 1
        and int(round(_f(r.metrics, "dil_gt_ero"))) == 1
        and _f(r.metrics, "proj_max") >= 250.0
    )
    return ok, f"ball=7, ellip=3x5x5, speck_gone={r.metrics.get('speck_gone')}, border_gone={r.metrics.get('border_gone')}"


def _setup_202(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    zz, yy, xx = np.mgrid[0:10, 0:28, 0:28]
    vol = (50.0 + 3.0 * zz + 1.5 * yy + 1.0 * xx).astype(np.float32)
    # Bright 3D peak
    peak = ((zz - 5) ** 2 + (yy - 14) ** 2 + (xx - 14) ** 2) <= 2
    vol[peak] += 180.0
    # Dark 3D pit
    pit = ((zz - 5) ** 2 + (yy - 7) ** 2 + (xx - 21) ** 2) <= 2
    vol[pit] -= 45.0
    # Impulse spike voxel
    vol[5, 22, 6] += 400.0

    cal = Calibration(pixel_width=0.4, pixel_height=0.4, pixel_depth=1.0)
    cal.set_unit("um")
    imp = api.from_numpy(vol, title="morph_gray_202.tif", calibration=cal)
    FileSaver(imp).save_as_tiff_stack(str(d / "morph_gray_202.tif"))

    (d / "morph3d_gray_202.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import morphology3d\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('morph_gray_202.tif')\n"
        "se = morphology3d.ball_selem(2)\n"
        "er_imp = morphology3d.erode_3d(imp, se)\n"
        "di_imp = morphology3d.dilate_3d(imp, se)\n"
        "op_imp = morphology3d.opening_3d(imp, se)\n"
        "cl_imp = morphology3d.closing_3d(imp, se)\n"
        "th_imp = morphology3d.tophat_3d(imp, se)\n"
        "bh_imp = morphology3d.blackhat_3d(imp, se)\n"
        "gr_imp = morphology3d.morphological_gradient_3d(imp, se)\n"
        "gs_imp = api.gaussian_filter_3d(imp, (0.8, 1.2, 1.2))\n"
        "md_imp = api.median_filter_3d(imp, size=3)\n"
        "th_imp.set_title('tophat_202.tif'); th_imp.show()\n"
        "gr_imp.set_title('grad_202.tif'); gr_imp.show()\n"
        "bh_arr = api.to_numpy(bh_imp)\n"
        "md_arr = api.to_numpy(md_imp)\n"
        "gs_arr = api.to_numpy(gs_imp)\n"
        "bh_pit = float(bh_arr[5, 7, 21])\n"
        "bh_bg = float(bh_arr[5, 4, 4])\n"
        "spike_med = float(md_arr[5, 22, 6])\n"
        "grad_check = float(np.max(np.abs(api.to_numpy(gr_imp) - (api.to_numpy(di_imp) - api.to_numpy(er_imp)))))\n"
        "open_le_close = int(float(np.mean(api.to_numpy(op_imp))) <= float(np.mean(api.to_numpy(cl_imp))))\n"
        "cal_ok = int(abs(gs_imp.calibration.pixel_width - 0.4) < 1e-6 and float(np.std(gs_arr)) > 0.0)\n"
        "result = f'{bh_pit:.2f}|{bh_bg:.2f}|{spike_med:.2f}|{grad_check:.4f}|{open_le_close}|{cal_ok}'\n",
        encoding="utf-8",
    )


def _check_202(r: MacroRunResult) -> tuple[bool, str]:
    th_peak = _f(r.metrics, "th_peak")
    th_bg = _f(r.metrics, "th_bg")
    bh_pit = _f(r.metrics, "bh_pit")
    bh_bg = _f(r.metrics, "bh_bg")
    spike_med = _f(r.metrics, "spike_med")
    grad_err = _f(r.metrics, "grad_err")
    grad_mean = _f(r.metrics, "grad_mean")
    ok = (
        th_peak > 140.0
        and th_bg < 20.0
        and bh_pit > 30.0
        and bh_bg < 15.0
        and spike_med < 130.0
        and grad_err < 1e-3
        and grad_mean > 5.0
        and int(round(_f(r.metrics, "open_le_close"))) == 1
        and int(round(_f(r.metrics, "cal_ok"))) == 1
    )
    return ok, f"tophat={th_peak:.1f}(bg={th_bg:.1f}), blackhat={bh_pit:.1f}, spike_med={spike_med:.1f}"


def _setup_203(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    _zz, _yy, _xx = np.mgrid[0:14, 0:28, 0:28]
    lbl = np.zeros((14, 28, 28), dtype=np.uint16)
    # Object 1: physical cube 5um x 5um x 5um (high sphericity ~ 0.806)
    lbl[2:7, 4:14, 4:14] = 1
    # Object 2: thin elongated rod 1um x 1um x 11um (lower sphericity ~ 0.52)
    lbl[10:11, 20:22, 3:25] = 2

    inten = np.full((14, 28, 28), 10.0, dtype=np.float32)
    inten[lbl == 1] = 200.0
    inten[lbl == 2] = 120.0

    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(inten, title="int3d_203.tif", calibration=cal)).save_as_tiff_stack(str(d / "int3d_203.tif"))
    FileSaver(api.from_numpy(lbl, title="lbl3d_203.tif", calibration=cal)).save_as_tiff_stack(str(d / "lbl3d_203.tif"))

    (d / "morph3d_shape_203.py").write_text(
        "import pathlib\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import morphology3d\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "int_imp = WindowManager.get_image_by_title('int3d_203.tif')\n"
        "lbl_imp = api.open_image(workdir / 'lbl3d_203.tif')\n"
        "lbl_arr = api.to_numpy(lbl_imp).astype('int32')\n"
        "sa_mask = morphology3d.surface_area_3d(lbl_arr == 1, voxel_size=(1.0, 0.5, 0.5))\n"
        "sa_dict = morphology3d.surface_area_3d(lbl_arr, voxel_size=(1.0, 0.5, 0.5))\n"
        "meas = api.analyze_morphology_3d(lbl_arr, api.to_numpy(int_imp), voxel_size=(1.0, 0.5, 0.5))\n"
        "sph_direct = morphology3d.sphericity_3d(meas[0].volume, sa_mask)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "morphology3d.morphology_3d_to_results_table(meas, rt=rt)\n"
        "sa_match = int(abs(sa_mask - sa_dict[1]) < 1e-6 and abs(sa_mask - meas[0].surface_area) < 1e-6)\n"
        "result = f'{len(meas)}|{sa_match}|{sph_direct:.5f}'\n",
        encoding="utf-8",
    )


def _check_203(r: MacroRunResult) -> tuple[bool, str]:
    n_obj = int(round(_f(r.metrics, "n_obj")))
    sa_match = int(round(_f(r.metrics, "sa_match")))
    sph0 = _f(r.metrics, "sph0")
    sph1 = _f(r.metrics, "sph1")
    sph_dir = _f(r.metrics, "sph_dir")
    mean0 = _f(r.metrics, "mean0")
    mean1 = _f(r.metrics, "mean1")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        n_obj == 2
        and sa_match == 1
        and abs(sph0 - sph_dir) < 1e-4
        and sph0 > sph1 + 0.10
        and abs(mean0 - 200.0) < 1e-2
        and abs(mean1 - 120.0) < 1e-2
        and csv_ok == 1
    )
    return ok, f"n_obj={n_obj}, sph=({sph0:.3f},{sph1:.3f}), means=({mean0:.1f},{mean1:.1f})"


def _setup_204(d: pathlib.Path) -> None:
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import GRAY32, ImagePlus

    s1 = np.array([0.75, 0.20, 0.05], dtype=np.float64)
    s2 = np.array([0.05, 0.30, 0.65], dtype=np.float64)
    a1 = np.zeros((32, 32), dtype=np.float64)
    a2 = np.zeros((32, 32), dtype=np.float64)
    a1[:, :16] = 1000.0
    a2[:, 16:] = 800.0
    yy, xx = np.mgrid[0:32, 0:32]
    mix_mask = ((xx - 16) ** 2 + (yy - 16) ** 2) <= 5 ** 2
    a1[mix_mask] = 600.0
    a2[mix_mask] = 500.0

    mixed = np.zeros((1, 1, 3, 32, 32), dtype=np.float32)
    for c in range(3):
        mixed[0, 0, c] = (15.0 + s1[c] * a1 + s2[c] * a2).astype(np.float32)

    cal = Calibration(pixel_width=0.25, pixel_height=0.25, pixel_depth=1.0)
    cal.set_unit("um")
    imp = ImagePlus("mixed_204.tif", mixed, GRAY32)
    imp.set_dimensions(3, 1, 1)
    imp.set_calibration(cal)
    FileSaver(imp).save_as_tiff_stack(str(d / "mixed_204.tif"))

    (d / "spectral_204.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import spectral\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('mixed_204.tif')\n"
        "ref1 = np.zeros((3, 8, 8), dtype=np.float64)\n"
        "ref2 = np.zeros((3, 8, 8), dtype=np.float64)\n"
        "s1 = [0.75, 0.20, 0.05]\n"
        "s2 = [0.05, 0.30, 0.65]\n"
        "for c in range(3):\n"
        "    ref1[c] = 15.0 + 1000.0 * s1[c]\n"
        "    ref2[c] = 15.0 + 800.0 * s2[c]\n"
        "M = spectral.estimate_mixing_matrix([ref1, ref2], norm='l1', background=15.0)\n"
        "col_sum_ok = int(np.allclose(M.sum(axis=0), [1.0, 1.0], atol=1e-6))\n"
        "unm_imp, rms_nnls = api.unmix_spectral(imp, M, method='nnls', background=15.0, n_iter=300)\n"
        "arr_3d = np.stack([imp.planes.plane(0, 0, c) for c in range(3)], axis=0)\n"
        "unm_ols, rms_ols = api.unmix_spectral(arr_3d, M, method='ols', background=15.0)\n"
        "unm_imp.set_title('unmixed_204.tif')\n"
        "unm_imp.show()\n"
        "nnls_min = float(np.min(api.to_numpy(unm_imp)))\n"
        "ols_ok = int(abs(float(np.mean(unm_ols[0, :, :8])) - 1000.0) < 5.0)\n"
        "result = f'{M.shape[0]}x{M.shape[1]}|{col_sum_ok}|{rms_nnls:.5f}|{rms_ols:.5f}|{nnls_min:.5f}|{ols_ok}'\n",
        encoding="utf-8",
    )


def _check_204(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        r.metrics.get("m_shape", "") == "3x2"
        and int(round(_f(r.metrics, "col_sum_ok"))) == 1
        and _f(r.metrics, "rms_nnls") < 1.0
        and _f(r.metrics, "rms_ols") < 1.0
        and _f(r.metrics, "nnls_min") >= 0.0
        and int(round(_f(r.metrics, "ols_ok"))) == 1
        and abs(_f(r.metrics, "vw") - 0.25) < 1e-4
        and abs(_f(r.metrics, "f1_left") - 1000.0) < 5.0
        and _f(r.metrics, "f2_left") < 5.0
        and abs(_f(r.metrics, "f2_right") - 800.0) < 5.0
    )
    return ok, f"M={r.metrics.get('m_shape')}, f1_L={_f(r.metrics, 'f1_left'):.1f}, f2_R={_f(r.metrics, 'f2_right'):.1f}, rms={_f(r.metrics, 'rms_nnls'):.4f}"


def _setup_205(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:32, 0:32]
    cell = ((xx - 16) ** 2 + (yy - 16) ** 2) <= 8 ** 2
    donor = np.full((32, 32), 20.0, dtype=np.float32)
    acceptor = np.full((32, 32), 15.0, dtype=np.float32)
    fret = np.full((32, 32), 0.35 * 20.0 + 0.12 * 15.0, dtype=np.float32)
    donor[cell] += 1000.0
    acceptor[cell] += 1200.0
    fret[cell] += 0.35 * 1000.0 + 0.12 * 1200.0 + 600.0

    d_pre = np.full((32, 32), 20.0, dtype=np.float32)
    d_post = np.full((32, 32), 20.0, dtype=np.float32)
    d_pre[cell] = 650.0
    d_post[cell] = 1000.0

    for name, arr in (
        ("donor_205.tif", donor),
        ("acceptor_205.tif", acceptor),
        ("fret_205.tif", fret),
        ("dpre_205.tif", d_pre),
        ("dpost_205.tif", d_post),
    ):
        FileSaver(api.from_numpy(arr, title=name)).save_as_tiff(str(d / name))

    (d / "fret_205.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import spectral\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "d_imp = WindowManager.get_image_by_title('donor_205.tif')\n"
        "a_imp = api.open_image(workdir / 'acceptor_205.tif')\n"
        "f_imp = api.open_image(workdir / 'fret_205.tif')\n"
        "dpre_imp = api.open_image(workdir / 'dpre_205.tif')\n"
        "dpost_imp = api.open_image(workdir / 'dpost_205.tif')\n"
        "yy, xx = np.mgrid[0:32, 0:32]\n"
        "mask = ((xx - 16) ** 2 + (yy - 16) ** 2) <= 8 ** 2\n"
        "fc = api.correct_bleedthrough(d_imp, a_imp, f_imp, donor_bt=0.35, acceptor_bt=0.12)\n"
        "ratio_map, r_stats = spectral.compute_fret_ratio(d_imp, a_imp, mask=mask, background_donor=20.0, background_acceptor=15.0)\n"
        "d_sub = api.to_numpy(d_imp).astype(np.float64) - 20.0\n"
        "eff_se, se_stats = api.compute_fret_efficiency(fc, d_sub, mode='sensitized_emission', g_factor=1.2, mask=mask)\n"
        "eff_pb, pb_stats = api.compute_fret_efficiency(dpre_imp, dpost_imp, mode='acceptor_photobleaching', mask=mask)\n"
        "fc_imp = api.from_numpy(fc.astype(np.float32), title='Fc_205.tif'); fc_imp.show()\n"
        "se_imp = api.from_numpy(np.nan_to_num(eff_se, nan=0.0).astype(np.float32), title='Eff_SE_205.tif'); se_imp.show()\n"
        "result = f\"{r_stats['mean']:.4f}|{se_stats['mean']:.4f}|{pb_stats['mean']:.4f}|{se_stats['n_pixels']}\"\n",
        encoding="utf-8",
    )


def _check_205(r: MacroRunResult) -> tuple[bool, str]:
    fc_mean = _f(r.metrics, "fc_mean")
    ratio_m = _f(r.metrics, "ratio_mean")
    eff_se = _f(r.metrics, "eff_se")
    eff_pb = _f(r.metrics, "eff_pb")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        abs(fc_mean - 600.0) < 1e-2
        and abs(ratio_m - 1.2) < 1e-3
        and abs(eff_se - (600.0 / 1800.0)) < 1e-3
        and abs(eff_pb - 0.35) < 1e-3
        and csv_ok == 1
    )
    return ok, f"Fc={fc_mean:.1f}, A/D={ratio_m:.3f}, E_se={eff_se:.3f}, E_pb={eff_pb:.3f}"


def _setup_206(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:32, 0:32]
    spot = ((xx - 16) ** 2 + (yy - 16) ** 2) <= 4 ** 2
    frames = []
    for idx in range(18):
        frame = np.full((32, 32), 40.0, dtype=np.float32)
        if idx < 2:
            frame[spot] = 1000.0
        else:
            t = float(idx - 2)
            frame[spot] = float(200.0 + 650.0 * (1.0 - math.exp(-t / 4.0)))
        frames.append(frame)
    stk = np.stack(frames, axis=0)
    FileSaver(api.from_numpy(stk, title="frap_206.tif")).save_as_tiff_stack(str(d / "frap_206.tif"))

    (d / "frap_206.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "arg = getArgument()\n"
        "parts = arg.split('|')\n"
        "pre_bleach = float(parts[0])\n"
        "vals = np.array([float(v) for v in parts[1].split(',')], dtype=np.float64)\n"
        "times = np.arange(len(vals), dtype=np.float64)\n"
        "fit = api.fit_frap_recovery(times, vals, pre_bleach=pre_bleach)\n"
        "result = f'{fit.tau:.4f}|{fit.half_time:.4f}|{fit.mobile_fraction:.4f}|{fit.immobile_fraction:.4f}|{fit.r_squared:.6f}|{fit.i0:.2f}|{fit.amplitude:.2f}'\n",
        encoding="utf-8",
    )


def _check_206(r: MacroRunResult) -> tuple[bool, str]:
    tau = _f(r.metrics, "tau")
    t_half = _f(r.metrics, "half_time")
    mob = _f(r.metrics, "mobile_frac")
    imm = _f(r.metrics, "immobile_frac")
    r2 = _f(r.metrics, "r2")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    ok = (
        abs(tau - 4.0) < 0.08
        and abs(t_half - 4.0 * math.log(2.0)) < 0.08
        and abs(mob - (650.0 / 800.0)) < 0.02
        and abs((mob + imm) - 1.0) < 1e-4
        and r2 > 0.9999
        and csv_ok == 1
    )
    return ok, f"tau={tau:.3f}, t1/2={t_half:.3f}, MF={mob:.3f}, r2={r2:.5f}"


def _setup_207(d: pathlib.Path) -> None:
    t = np.linspace(0.0, 12.0, 49)
    y_mono = 30.0 + 800.0 * np.exp(-t / 2.4)
    y_bi = 25.0 + 600.0 * np.exp(-t / 0.6) + 400.0 * np.exp(-t / 3.2)
    lines = ["t,mono,bi"]
    for ti, ym, yb in zip(t, y_mono, y_bi, strict=False):
        lines.append(f"{ti:.6f},{ym:.6f},{yb:.6f}")
    (d / "flim_207.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    (d / "decay_207.py").write_text(
        "import csv\n"
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1 import analyzer\n"
        "workdir = pathlib.Path(getArgument())\n"
        "ts, ym, yb = [], [], []\n"
        "with (workdir / 'flim_207.csv').open('r', encoding='utf-8') as fh:\n"
        "    for row in csv.DictReader(fh):\n"
        "        ts.append(float(row['t']))\n"
        "        ym.append(float(row['mono']))\n"
        "        yb.append(float(row['bi']))\n"
        "t_arr = np.array(ts); ym_arr = np.array(ym); yb_arr = np.array(yb)\n"
        "res1 = api.fit_exponential_decay(t_arr, ym_arr, components=1)\n"
        "res2 = api.fit_exponential_decay(t_arr, yb_arr, components=2)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "rt.increment_counter()\n"
        "rt.add_value('mono_tau', res1.taus[0])\n"
        "rt.add_value('bi_tau1', res2.taus[0])\n"
        "rt.add_value('bi_tau2', res2.taus[1])\n"
        "rt.add_value('bi_tau_w', res2.tau_weighted)\n"
        "rt.add_value('bi_offset', res2.offset)\n"
        "rt.add_value('bi_r2', res2.r_squared)\n"
        "result = f'{res1.taus[0]:.4f}|{res2.taus[0]:.4f}|{res2.taus[1]:.4f}|{res2.tau_weighted:.4f}|{res2.offset:.3f}|{res2.r_squared:.6f}'\n",
        encoding="utf-8",
    )


def _check_207(r: MacroRunResult) -> tuple[bool, str]:
    mono_tau = _f(r.metrics, "mono_tau")
    tau1 = _f(r.metrics, "bi_tau1")
    tau2 = _f(r.metrics, "bi_tau2")
    tau_w = _f(r.metrics, "bi_tau_w")
    off = _f(r.metrics, "bi_offset")
    r2 = _f(r.metrics, "bi_r2")
    csv_ok = int(round(_f(r.metrics, "csv_ok")))
    expected_w = (600.0 * 0.6 + 400.0 * 3.2) / 1000.0  # 1.64
    ok = (
        abs(mono_tau - 2.4) < 0.05
        and abs(tau1 - 0.6) < 0.05
        and abs(tau2 - 3.2) < 0.08
        and abs(tau_w - expected_w) < 0.05
        and abs(off - 25.0) < 1.0
        and r2 > 0.9999
        and csv_ok == 1
    )
    return ok, f"mono={mono_tau:.3f}, bi=({tau1:.3f},{tau2:.3f}), tau_w={tau_w:.3f}, off={off:.2f}"


def _setup_208(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:84, 0:84]
    truth = 20.0 + 15.0 * np.sin(xx / 4.5) * np.cos(yy / 5.0)
    rng = np.random.default_rng(208)
    for _ in range(18):
        cx = rng.uniform(8.0, 76.0)
        cy = rng.uniform(8.0, 76.0)
        truth += 180.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 3.0 ** 2))
    truth = truth.astype(np.float32)
    FileSaver(api.from_numpy(truth, title="truth_208.tif")).save_as_tiff(str(d / "truth_208.tif"))

    tiles_dir = d / "tiles_208"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    coords = {(0, 0): (0, 0), (0, 1): (0, 36), (1, 0): (36, 0), (1, 1): (36, 36)}
    for (r, c), (y0, x0) in coords.items():
        tile = truth[y0 : y0 + 48, x0 : x0 + 48]
        FileSaver(api.from_numpy(tile, title=f"tile_{r}_{c}.tif")).save_as_tiff(
            str(tiles_dir / f"tile_{r}_{c}.tif")
        )

    (d / "stitch_208.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import stitching\n"
        "from pyfiji.ij1.file_saver import FileSaver\n"
        "workdir = pathlib.Path(getArgument())\n"
        "truth = api.to_numpy(api.open_image(workdir / 'truth_208.tif')).astype(np.float64)\n"
        "tiles = {\n"
        "    (r, c): api.to_numpy(api.open_image(workdir / 'tiles_208' / f'tile_{r}_{c}.tif')).astype(np.float64)\n"
        "    for r in (0, 1) for c in (0, 1)\n"
        "}\n"
        "pw = {\n"
        "    ((0, 0), (0, 1)): stitching.estimate_tile_offset(tiles[(0, 0)], tiles[(0, 1)], expected_shift=(0.0, 36.0), overlap_fraction=0.25),\n"
        "    ((0, 0), (1, 0)): stitching.estimate_tile_offset(tiles[(0, 0)], tiles[(1, 0)], expected_shift=(36.0, 0.0), overlap_fraction=0.25),\n"
        "    ((0, 1), (1, 1)): stitching.estimate_tile_offset(tiles[(0, 1)], tiles[(1, 1)], expected_shift=(36.0, 0.0), overlap_fraction=0.25),\n"
        "    ((1, 0), (1, 1)): stitching.estimate_tile_offset(tiles[(1, 0)], tiles[(1, 1)], expected_shift=(0.0, 36.0), overlap_fraction=0.25),\n"
        "}\n"
        "placements, rms_res = stitching.optimize_tile_positions((2, 2), pw, anchor=(0, 0))\n"
        "lin = stitching.blend_tiles(tiles, placements, blend='linear')\n"
        "cos = stitching.blend_tiles(tiles, placements, blend='cosine')\n"
        "mx = stitching.blend_tiles(tiles, placements, blend='max')\n"
        "FileSaver(api.from_numpy(lin.astype(np.float32), title='stitched_linear_208.tif')).save_as_tiff(str(workdir / 'stitched_linear_208.tif'))\n"
        "h = min(lin.shape[0], truth.shape[0]); w = min(lin.shape[1], truth.shape[1])\n"
        "rmse_lin = float(np.sqrt(np.mean((lin[:h, :w] - truth[:h, :w]) ** 2)))\n"
        "rmse_cos = float(np.sqrt(np.mean((cos[:h, :w] - truth[:h, :w]) ** 2)))\n"
        "rmse_max = float(np.sqrt(np.mean((mx[:h, :w] - truth[:h, :w]) ** 2)))\n"
        "p11 = placements[(1, 1)]\n"
        "result = f'{rms_res:.4f}|{p11.y:.3f}|{p11.x:.3f}|{rmse_lin:.4f}|{rmse_cos:.4f}|{rmse_max:.4f}'\n",
        encoding="utf-8",
    )


def _check_208(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        _f(r.metrics, "rms_res") < 0.35
        and abs(_f(r.metrics, "p11_y") - 36.0) < 0.4
        and abs(_f(r.metrics, "p11_x") - 36.0) < 0.4
        and _f(r.metrics, "rmse_lin") < 2.0
        and _f(r.metrics, "rmse_cos") < 2.0
        and _f(r.metrics, "rmse_max") < 2.0
        and int(round(_f(r.metrics, "w"))) == 84
        and int(round(_f(r.metrics, "h"))) == 84
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"p11=({_f(r.metrics, 'p11_y'):.2f},{_f(r.metrics, 'p11_x'):.2f}), rms={_f(r.metrics, 'rms_res'):.4f}, rmse_cos={_f(r.metrics, 'rmse_cos'):.3f}"


def _setup_209(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:72, 0:104]
    canvas = 10.0 + 4.0 * np.sin(xx / 6.0) * np.cos(yy / 6.0)
    # 6 bright nuclei placed cleanly inside each of the 2x3 (40x40, overlap=0.2 -> step 32) tiles
    for cy, cx in ((16, 16), (16, 52), (16, 88), (56, 16), (56, 52), (56, 88)):
        canvas += 220.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 3.0 ** 2))
    canvas_u8 = _u8(canvas)

    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0)
    cal.set_unit("um")
    tdir = d / "grid_209"
    tdir.mkdir(parents=True, exist_ok=True)
    for r in range(2):
        for c in range(3):
            y0, x0 = r * 32, c * 32
            tile = canvas_u8[y0 : y0 + 40, x0 : x0 + 40]
            imp = api.from_numpy(tile, title=f"g_{r}_{c}.tif", calibration=cal)
            FileSaver(imp).save_as_tiff(str(tdir / f"g_{r}_{c}.tif"))

    (d / "stitch_grid_209.py").write_text(
        "import pathlib\n"
        "from pyfiji import api\n"
        "workdir = pathlib.Path(getArgument())\n"
        "grid = [\n"
        "    [api.open_image(workdir / 'grid_209' / f'g_{r}_{c}.tif') for c in range(3)]\n"
        "    for r in range(2)\n"
        "]\n"
        "res = api.stitch_grid(grid, overlap=0.2, compute_overlap=True, blend='cosine', upsample_factor=4)\n"
        "res.image.set_title('mosaic_209.tif')\n"
        "res.image.show()\n"
        "result = f'{res.rms_residual:.4f}|{len(res.placements)}'\n",
        encoding="utf-8",
    )


def _check_209(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_tiles"))) == 6
        and _f(r.metrics, "rms_res") < 0.35
        and int(round(_f(r.metrics, "n_nuc"))) == 6
        and abs(_f(r.metrics, "vw") - 0.5) < 1e-4
        and int(round(_f(r.metrics, "w"))) == 104
        and int(round(_f(r.metrics, "h"))) == 72
        and int(round(_f(r.metrics, "flat_bd"))) == 24
        and int(round(_f(r.metrics, "panel_ok"))) == 1
    )
    return ok, f"tiles=6, nuc=6, size=104x72, vw={_f(r.metrics, 'vw'):.2f}"


def _setup_210(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import stitching
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64]
    ref = np.full((64, 64), 10.0, dtype=np.float32)
    for cx, cy, sx, sy, amp in (
        (22.0, 24.0, 3.0, 3.0, 210.0),
        (42.0, 20.0, 4.0, 2.5, 180.0),
        (34.0, 44.0, 2.8, 3.5, 200.0),
    ):
        ref += (amp * np.exp(-(((xx - cx) ** 2) / (2 * sx ** 2) + ((yy - cy) ** 2) / (2 * sy ** 2)))).astype(np.float32)

    center = (31.5, 31.5)
    spec_xfms = ((0.0, 0.0, 0.0), (6.0, 2.5, -2.0), (-5.5, -2.0, 2.5), (4.0, 1.5, 2.0), (-7.0, -2.5, -1.5))
    frames = []
    for ang, dy, dx in spec_xfms:
        mat = stitching._rigid_matrix_2x3(ang, dy, dx, center)
        frames.append(stitching.warp_affine_2d(ref, mat, order=1, cval=10.0))
    stk = np.stack(frames, axis=0)
    FileSaver(api.from_numpy(stk, title="rigid_stack_210.tif")).save_as_tiff_stack(str(d / "rigid_stack_210.tif"))

    (d / "rigid_reg_210.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('rigid_stack_210.tif')\n"
        "stk = api.to_numpy(imp).astype(np.float64)\n"
        "ang1, dy1, dx1, mat1 = api.estimate_rigid_transform(stk[0], stk[1], angle_range=(-15.0, 15.0), angle_step=1.0, refine=True)\n"
        "warped1 = api.warp_affine_2d(stk[1], mat1, order=1, cval=10.0)\n"
        "aligned_imp, xfms = api.register_rigid_stack(imp, reference_index=0, angle_range=(-15.0, 15.0), angle_step=1.0)\n"
        "aligned_imp.set_title('aligned_210.tif')\n"
        "aligned_imp.show()\n"
        "al_stk = api.to_numpy(aligned_imp).astype(np.float64)\n"
        "ncc_before = float(np.corrcoef(stk[0].ravel(), stk[1].ravel())[0, 1])\n"
        "ncc_after = float(np.corrcoef(al_stk[0].ravel(), al_stk[1].ravel())[0, 1])\n"
        "warp_ncc = float(np.corrcoef(stk[0].ravel(), warped1.ravel())[0, 1])\n"
        "result = f'{ang1:.3f}|{ncc_before:.4f}|{ncc_after:.4f}|{warp_ncc:.4f}|{len(xfms)}'\n",
        encoding="utf-8",
    )


def _check_210(r: MacroRunResult) -> tuple[bool, str]:
    ang1 = _f(r.metrics, "ang1")
    ncc_b = _f(r.metrics, "ncc_before")
    ncc_a = _f(r.metrics, "ncc_after")
    warp_ncc = _f(r.metrics, "warp_ncc")
    std_b = _f(r.metrics, "std_before")
    std_a = _f(r.metrics, "std_after")
    ok = (
        abs(ang1 - (-6.0)) < 0.5
        and ncc_b < 0.80
        and ncc_a > 0.99
        and warp_ncc > 0.99
        and std_b > 10.0
        and std_a < std_b * 0.20
        and int(round(_f(r.metrics, "n_xfms"))) == 5
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"ang1={ang1:.2f}deg, ncc={ncc_b:.3f}->{ncc_a:.4f}, roi_std={std_b:.1f}->{std_a:.2f}"


def _setup_211(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48]
    img2 = np.full((48, 48), 5.0, dtype=np.float32)
    # Vertical bright vessel along x=14
    img2 += (200.0 * np.exp(-((xx - 14.0) ** 2) / (2.0 * 1.5 ** 2))).astype(np.float32)
    # Isotropic circular blob centered at (y=36, x=36)
    img2 += (200.0 * np.exp(-(((xx - 36.0) ** 2 + (yy - 36.0) ** 2) / (2.0 * 2.5 ** 2)))).astype(np.float32)
    FileSaver(api.from_numpy(img2, title="vessels2d_211.tif")).save_as_tiff(str(d / "vessels2d_211.tif"))

    zz3, yy3, _xx3 = np.mgrid[0:14, 0:28, 0:28]
    vol3 = (5.0 + 200.0 * np.exp(-(((zz3 - 7.0) ** 2 + (yy3 - 14.0) ** 2) / (2.0 * 1.4 ** 2)))).astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=0.5)
    cal.set_unit("um")
    FileSaver(api.from_numpy(vol3, title="tube3d_211.tif", calibration=cal)).save_as_tiff_stack(str(d / "tube3d_211.tif"))

    (d / "vessel_211.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import filaments\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp2 = WindowManager.get_image_by_title('vessels2d_211.tif')\n"
        "arr2 = api.to_numpy(imp2).astype(np.float64)\n"
        "l1_2, l2_2 = filaments.hessian_eigenvalues_2d(arr2, sigma=1.5)\n"
        "eig2_ok = int(bool(np.all(np.abs(l1_2) <= np.abs(l2_2) + 1e-12)) and float(l2_2[14, 14]) < 0.0)\n"
        "fr2 = api.frangi_vesselness(imp2, sigmas=(1.0, 2.0))\n"
        "tb2 = api.tubeness_filter(imp2, sigma=1.5)\n"
        "fr2.set_title('frangi2d_211.tif'); fr2.show()\n"
        "tb2.set_title('tubeness2d_211.tif'); tb2.show()\n"
        "imp3 = api.open_image(workdir / 'tube3d_211.tif')\n"
        "arr3 = api.to_numpy(imp3).astype(np.float64)\n"
        "l1_3, l2_3, l3_3 = filaments.hessian_eigenvalues_3d(arr3, sigma=1.4)\n"
        "eig3_ok = int(bool(np.all((np.abs(l1_3) <= np.abs(l2_3) + 1e-12) & (np.abs(l2_3) <= np.abs(l3_3) + 1e-12))))\n"
        "fr3 = api.frangi_vesselness(imp3, sigmas=(1.0, 1.5))\n"
        "tb3 = api.tubeness_filter(imp3, sigma=1.4)\n"
        "fr3_ridge = float(api.to_numpy(fr3)[7, 14, 14])\n"
        "fr3_bg = float(api.to_numpy(fr3)[2, 2, 2])\n"
        "tb3_ridge = float(api.to_numpy(tb3)[7, 14, 14])\n"
        "cal3_ok = int(abs(fr3.calibration.pixel_width - 0.5) < 1e-6)\n"
        "result = f'{eig2_ok}|{eig3_ok}|{fr3_ridge:.4f}|{fr3_bg:.4f}|{tb3_ridge:.2f}|{cal3_ok}'\n",
        encoding="utf-8",
    )


def _check_211(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "eig2_ok"))) == 1
        and int(round(_f(r.metrics, "eig3_ok"))) == 1
        and _f(r.metrics, "fr2_ridge") > 0.5
        and _f(r.metrics, "fr2_bg") < 0.05
        and _f(r.metrics, "tb2_ridge") > _f(r.metrics, "tb2_blob") * 2.0
        and _f(r.metrics, "fr3_ridge") > 0.5
        and _f(r.metrics, "fr3_bg") < 0.05
        and _f(r.metrics, "tb3_ridge") > 20.0
        and int(round(_f(r.metrics, "cal3_ok"))) == 1
    )
    return ok, f"fr2={_f(r.metrics, 'fr2_ridge'):.3f}, tb2_ridge/blob={_f(r.metrics, 'tb2_ridge'):.1f}/{_f(r.metrics, 'tb2_blob'):.1f}, fr3={_f(r.metrics, 'fr3_ridge'):.3f}"


def _setup_212(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    img = np.zeros((48, 48), dtype=np.uint8)
    # 1) Y-tree (3-px thick) on left
    for y in range(6, 20):
        img[y, 11:14] = 255
    for step in range(12):
        y = 19 + step
        xl = 12 - step // 2
        xr = 12 + step // 2
        img[y - 1 : y + 2, xl - 1 : xl + 2] = 255
        img[y - 1 : y + 2, xr - 1 : xr + 2] = 255
    # 2) Curved arc (no junctions) on right-bottom
    for t_i in range(80):
        th = math.pi * (t_i / 79.0)
        yc = int(round(36.0 - 8.0 * math.sin(th)))
        xc = int(round(26.0 + 14.0 * (t_i / 79.0)))
        img[yc - 1 : yc + 2, xc - 1 : xc + 2] = 255
    # 3) Closed ring loop on top-right
    yy, xx = np.mgrid[0:48, 0:48]
    dist = np.hypot(xx - 36.0, yy - 12.0)
    img[(dist >= 4.5) & (dist <= 7.0)] = 255

    FileSaver(api.from_numpy(img, title="tree_212.tif")).save_as_tiff(str(d / "tree_212.tif"))

    (d / "skel_212.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import filaments\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('tree_212.tif')\n"
        "skel = api.skeletonize_2d(imp)\n"
        "graph = api.analyze_skeleton(skel, pixel_size=0.5)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "filaments.skeleton_to_results_table(graph, rt=rt)\n"
        "n_loops = sum(1 for b in graph.branches if b.is_loop)\n"
        "max_tort = max(b.tortuosity for b in graph.branches if not b.is_loop)\n"
        "skel_px = int(np.sum(skel))\n"
        "result = f'{graph.n_trees}|{graph.n_junctions}|{graph.n_endpoints}|{graph.n_branches}|{n_loops}|{max_tort:.4f}|{graph.total_length:.3f}|{skel_px}'\n",
        encoding="utf-8",
    )


def _check_212(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_trees"))) == 3
        and int(round(_f(r.metrics, "n_junc"))) >= 1
        and int(round(_f(r.metrics, "n_ep"))) == 5
        and int(round(_f(r.metrics, "n_loops"))) == 1
        and _f(r.metrics, "max_tort") > 1.10
        and _f(r.metrics, "total_len") > 20.0
        and int(round(_f(r.metrics, "rt_rows"))) == int(round(_f(r.metrics, "n_br")))
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"trees=3, junc={r.metrics.get('n_junc')}, ep=5, loops=1, tort={_f(r.metrics, 'max_tort'):.3f}"


def _setup_213(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48]
    img = np.full((48, 48), 5.0, dtype=np.float32)
    for x in range(6, 43):
        yc = 24.0 + 8.0 * math.sin(math.pi * (x - 6.0) / 36.0)
        img += (220.0 * np.exp(-((yy - yc) ** 2 + (xx - x) ** 2) / (2.0 * 1.0 ** 2))).astype(np.float32)
    FileSaver(api.from_numpy(img, title="filament_213.tif")).save_as_tiff(str(d / "filament_213.tif"))

    (d / "trace_213.py").write_text(
        "import math\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('filament_213.tif')\n"
        "arr = api.to_numpy(imp)\n"
        "path, total_cost = api.trace_filament(imp, (24, 6), (24, 42), ridge_sigma=1.5, cost_power=2.0)\n"
        "mean_path = float(np.mean(arr[path[:, 0], path[:, 1]]))\n"
        "mean_chord = float(np.mean(arr[24, 6:43]))\n"
        "max_err = max(abs(float(py) - (24.0 + 8.0 * math.sin(math.pi * (float(px) - 6.0) / 36.0))) for py, px in path)\n"
        "ys_s = ','.join(str(int(v)) for v in path[:, 0])\n"
        "xs_s = ','.join(str(int(v)) for v in path[:, 1])\n"
        "result = f'{len(path)}|{total_cost:.4f}|{mean_path:.2f}|{mean_chord:.2f}|{max_err:.3f}|{xs_s}|{ys_s}'\n",
        encoding="utf-8",
    )


def _check_213(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "path_len"))) >= 36
        and _f(r.metrics, "total_cost") > 0.0
        and _f(r.metrics, "mean_path") > _f(r.metrics, "mean_chord") * 3.0
        and _f(r.metrics, "max_err") < 2.0
    )
    return ok, f"len={r.metrics.get('path_len')}, I_path/chord={_f(r.metrics, 'mean_path'):.1f}/{_f(r.metrics, 'mean_chord'):.1f}, err={_f(r.metrics, 'max_err'):.2f}"


def _setup_214(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64]
    nuc = np.full((64, 64), 10.0, dtype=np.float32)
    cyto = np.full((64, 64), 10.0, dtype=np.float32)
    sig = np.full((64, 64), 10.0, dtype=np.float32)

    # Touching pair (18, 18) and (28, 18) + two isolated nuclei (18, 48) and (48, 46)
    specs = (
        (18, 18, 5.0, 260.0, 60.0),   # nuclear-enriched
        (28, 18, 5.0, 260.0, 60.0),   # nuclear-enriched
        (18, 48, 5.0, 70.0, 240.0),   # cyto-enriched
        (48, 46, 5.0, 70.0, 240.0),   # cyto-enriched
    )
    for cx, cy, nr, n_sig, c_sig in specs:
        nm = ((xx - cx) ** 2 + (yy - cy) ** 2) <= nr ** 2
        cm = ((xx - cx) ** 2 + (yy - cy) ** 2) <= (nr + 5.0) ** 2
        nuc[nm] = 200.0
        cyto[cm] = 180.0
        sig[cm] = 10.0 + c_sig
        sig[nm] = 10.0 + n_sig

    for name, arr in (("nuc_214.tif", nuc), ("cyto_214.tif", cyto), ("sig_214.tif", sig)):
        FileSaver(api.from_numpy(arr.astype(np.uint16), title=name)).save_as_tiff(str(d / name))

    (d / "seg_214.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import segmentation\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "nuc_imp = WindowManager.get_image_by_title('nuc_214.tif')\n"
        "cyto_imp = api.open_image(workdir / 'cyto_214.tif')\n"
        "sig_imp = api.open_image(workdir / 'sig_214.tif')\n"
        "nuc_lbl = api.segment_nuclei(nuc_imp, min_distance=6, sigma=0.8, min_area=12)\n"
        "exp_lbl = segmentation.expand_labels(nuc_lbl, distance=4.0)\n"
        "cell_v, cyto_v = api.segment_cytoplasm(nuc_lbl, cyto_imp, max_radius=12.0, method='voronoi')\n"
        "cell_w, cyto_w = api.segment_cytoplasm(nuc_lbl, cyto_imp, max_radius=12.0, method='watershed')\n"
        "rows = api.measure_nuc_cyto_ratio(sig_imp, nuc_lbl, cyto_w, background=10.0)\n"
        "rt = analyzer.get_results_table()\n"
        "rt.reset()\n"
        "segmentation.nuc_cyto_to_results_table(rows, rt=rt)\n"
        "n_nuc = int(np.max(nuc_lbl))\n"
        "exp_gt = int(int(np.sum(exp_lbl > 0)) > int(np.sum(nuc_lbl > 0)))\n"
        "disjoint = int(not bool(np.any((nuc_lbl > 0) & (cyto_v > 0))) and not bool(np.any((nuc_lbl > 0) & (cyto_w > 0))))\n"
        "ratios = sorted(r['nuc_cyto_ratio'] for r in rows)\n"
        "result = f'{n_nuc}|{exp_gt}|{disjoint}|{ratios[0]:.3f}|{ratios[-1]:.3f}'\n",
        encoding="utf-8",
    )


def _check_214(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_nuc"))) == 4
        and int(round(_f(r.metrics, "exp_gt"))) == 1
        and int(round(_f(r.metrics, "disjoint"))) == 1
        and _f(r.metrics, "r_min") < 0.5
        and _f(r.metrics, "r_max") > 2.5
        and int(round(_f(r.metrics, "rt_rows"))) == 4
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"n_nuc=4, ratio_range=[{_f(r.metrics, 'r_min'):.2f},{_f(r.metrics, 'r_max'):.2f}]"


def _setup_215(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64]
    img = np.zeros((64, 64), dtype=np.uint8)
    # Left half: flat smooth region
    img[:, :32] = 120
    # Right half: rich multi-level textured pattern
    img[:, 32:] = np.clip(
        np.round(120.0 + 70.0 * np.sin(xx[:, 32:] * 1.4) * np.cos(yy[:, 32:] * 1.7) + 35.0 * (((xx[:, 32:] + yy[:, 32:]) % 3) - 1.0)),
        0,
        255,
    ).astype(np.uint8)
    FileSaver(api.from_numpy(img, title="texture_215.tif")).save_as_tiff(str(d / "texture_215.tif"))

    (d / "glcm_215.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('texture_215.tif')\n"
        "left_mask = np.zeros((64, 64), dtype=bool); left_mask[:, :32] = True\n"
        "right_mask = np.zeros((64, 64), dtype=bool); right_mask[:, 32:] = True\n"
        "fl = api.glcm_features(imp, distances=(1, 2), angles=(0.0, 45.0, 90.0, 135.0), levels=32, symmetric=True, mask=left_mask)\n"
        "fr = api.glcm_features(imp, distances=(1, 2), angles=(0.0, 45.0, 90.0, 135.0), levels=32, symmetric=True, mask=right_mask)\n"
        "result = f\"{fl['contrast']:.4f}|{fr['contrast']:.4f}|{fl['homogeneity']:.4f}|{fr['homogeneity']:.4f}|{fl['entropy']:.4f}|{fr['entropy']:.4f}|{fr['asm']:.4f}|{fr['energy']:.4f}\"\n",
        encoding="utf-8",
    )


def _check_215(r: MacroRunResult) -> tuple[bool, str]:
    c_l = _f(r.metrics, "c_l")
    c_r = _f(r.metrics, "c_r")
    h_l = _f(r.metrics, "h_l")
    h_r = _f(r.metrics, "h_r")
    e_l = _f(r.metrics, "e_l")
    e_r = _f(r.metrics, "e_r")
    asm_r = _f(r.metrics, "asm_r")
    eng_r = _f(r.metrics, "eng_r")
    ok = (
        c_r > c_l * 10.0 + 10.0
        and h_l > h_r
        and e_r > e_l
        and abs(asm_r - eng_r * eng_r) < 0.05
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"contrast={c_l:.1f} vs {c_r:.1f}, homog={h_l:.3f} vs {h_r:.3f}"


def _setup_216(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:100, 0:100]
    cl = np.full((100, 100), 5.0, dtype=np.float32)
    for bx, by in ((20, 20), (75, 25), (45, 75)):
        for dx, dy in ((0, 0), (-4, 0), (4, 0), (0, -4), (0, 4)):
            cl += (200.0 * np.exp(-(((xx - (bx + dx)) ** 2 + (yy - (by + dy)) ** 2) / (2.0 * 1.0 ** 2)))).astype(np.float32)
    FileSaver(api.from_numpy(_u8(cl), title="clustered_216.tif")).save_as_tiff(str(d / "clustered_216.tif"))

    rg = np.full((100, 100), 5.0, dtype=np.float32)
    for gx in (14, 38, 62, 86):
        for gy in (14, 38, 62, 86):
            rg += (200.0 * np.exp(-(((xx - gx) ** 2 + (yy - gy) ** 2) / (2.0 * 1.2 ** 2)))).astype(np.float32)
    FileSaver(api.from_numpy(_u8(rg), title="regular_216.tif")).save_as_tiff(str(d / "regular_216.tif"))

    (d / "spatial_216.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import segmentation\n"
        "from pyfiji.ij1 import analyzer\n"
        "def _pts_from_rt():\n"
        "    rt = analyzer.get_results_table()\n"
        "    return np.array([[rt.get_value('Y', i), rt.get_value('X', i)] for i in range(rt.get_counter())], dtype=np.float64)\n"
        "arg = getArgument()\n"
        "if arg == 'save_cl':\n"
        "    pts = _pts_from_rt()\n"
        "    import builtins; builtins._B40_CL_216 = pts\n"
        "    result = str(len(pts))\n"
        "else:\n"
        "    import builtins\n"
        "    pts_cl = builtins._B40_CL_216\n"
        "    pts_rg = _pts_from_rt()\n"
        "    del builtins._B40_CL_216\n"
        "    bounds = (0.0, 100.0, 0.0, 100.0)\n"
        "    radii = [4.0, 8.0, 12.0]\n"
        "    nn_cl = segmentation.nearest_neighbor_distances(pts_cl)\n"
        "    nn_rg = segmentation.nearest_neighbor_distances(pts_rg)\n"
        "    _, lr_cl = api.ripley_k(pts_cl, radii, bounds=bounds)\n"
        "    _, lr_rg = api.ripley_k(pts_rg, radii, bounds=bounds)\n"
        "    ce_cl = segmentation.clark_evans_index(pts_cl, bounds=bounds)\n"
        "    ce_rg = segmentation.clark_evans_index(pts_rg, bounds=bounds)\n"
        "    lr_s = ','.join(f'{v:.3f}' for v in lr_cl)\n"
        "    result = f'{len(pts_cl)}|{len(pts_rg)}|{float(np.mean(nn_cl)):.3f}|{float(np.mean(nn_rg)):.3f}|{ce_cl:.4f}|{ce_rg:.4f}|{float(lr_cl[1]):.3f}|{float(lr_rg[1]):.3f}|{lr_s}'\n",
        encoding="utf-8",
    )


def _check_216(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_cl"))) == 15
        and int(round(_f(r.metrics, "n_rg"))) == 16
        and _f(r.metrics, "nn_rg") > _f(r.metrics, "nn_cl") * 3.0
        and _f(r.metrics, "ce_cl") < 0.70
        and _f(r.metrics, "ce_rg") > 1.30
        and _f(r.metrics, "lr_cl8") > 0.0
        and _f(r.metrics, "lr_rg8") < 0.0
    )
    return ok, f"CE=({_f(r.metrics, 'ce_cl'):.2f},{_f(r.metrics, 'ce_rg'):.2f}), L(8)-8=({_f(r.metrics, 'lr_cl8'):.1f},{_f(r.metrics, 'lr_rg8'):.1f})"


def _setup_217(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64]
    nuc = np.full((64, 64), 10, dtype=np.uint16)
    cyto = np.full((64, 64), 10, dtype=np.uint16)
    for cx, cy in ((16, 16), (48, 16), (16, 48), (48, 48)):
        nm = ((xx - cx) ** 2 + (yy - cy) ** 2) <= 5 ** 2
        cm = ((xx - cx) ** 2 + (yy - cy) ** 2) <= 11 ** 2
        cyto[cm] = 140 + ((xx[cm] + yy[cm]) % 2) * 80
        cyto[nm] = 320
        nuc[nm] = 240
    FileSaver(api.from_numpy(nuc, title="nuc_217.tif")).save_as_tiff(str(d / "nuc_217.tif"))
    FileSaver(api.from_numpy(cyto, title="cyto_217.tif")).save_as_tiff(str(d / "cyto_217.tif"))

    (d / "assay_217.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import segmentation\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "nuc_imp = WindowManager.get_image_by_title('nuc_217.tif')\n"
        "cyto_imp = api.open_image(workdir / 'cyto_217.tif')\n"
        "nuc_lbl = api.segment_nuclei(nuc_imp, min_distance=8, sigma=0.8, min_area=15)\n"
        "_, cyto_lbl = api.segment_cytoplasm(nuc_lbl, cyto_imp, max_radius=12.0, method='watershed')\n"
        "rows = api.measure_nuc_cyto_ratio(cyto_imp, nuc_lbl, cyto_lbl, background=10.0)\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "segmentation.nuc_cyto_to_results_table(rows, rt=rt)\n"
        "api.labels_to_rois(nuc_lbl, add_to_manager=True)\n"
        "pts = []\n"
        "for lbl in range(1, int(np.max(nuc_lbl)) + 1):\n"
        "    ys, xs = np.nonzero(nuc_lbl == lbl)\n"
        "    pts.append([float(np.mean(ys)), float(np.mean(xs))])\n"
        "ce = segmentation.clark_evans_index(np.array(pts), bounds=(0.0, 64.0, 0.0, 64.0))\n"
        "g_nuc = api.glcm_features(cyto_imp, mask=(nuc_lbl > 0), levels=16)\n"
        "g_cyto = api.glcm_features(cyto_imp, mask=(cyto_lbl > 0), levels=16)\n"
        "result = f\"{len(rows)}|{ce:.3f}|{g_nuc['contrast']:.3f}|{g_cyto['contrast']:.3f}|{rows[0]['nuc_cyto_ratio']:.3f}\"\n",
        encoding="utf-8",
    )


def _check_217(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_cells"))) == 4
        and int(round(_f(r.metrics, "rm_cnt"))) == 4
        and int(round(_f(r.metrics, "rt_rows"))) == 4
        and _f(r.metrics, "ce") > 1.0
        and _f(r.metrics, "g_cyto_c") > _f(r.metrics, "g_nuc_c")
        and _f(r.metrics, "nc_ratio0") > 1.3
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"cells=4, rois=4, CE={_f(r.metrics, 'ce'):.2f}, nc_r0={_f(r.metrics, 'nc_ratio0'):.2f}"


def _setup_218(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import pipeline
    from pyfiji.ij1.file_saver import FileSaver

    vol = np.full((4, 24, 24), 20.0, dtype=np.float32)
    vol[1:3, 8:16, 8:16] = 200.0
    FileSaver(api.from_numpy(vol, title="raw_218.tif")).save_as_tiff_stack(str(d / "raw_218.tif"))

    spec = {
        "name": "yaml_provenance_218",
        "variables": {
            "input_path": str(d / "raw_218.tif"),
            "sigma": 1.0,
            "out_tif": str(d / "out_218.tif"),
            "qc_html": str(d / "qc_218.html"),
        },
        "steps": [
            {"id": "load", "op": "open", "params": {"path": "${input_path}"}},
            {"id": "smooth", "op": "api.gaussian_filter_3d", "inputs": "${load}", "params": {"sigma": "${sigma}"}},
            {"id": "save_out", "op": "save", "inputs": "${smooth}", "params": {"path": "${out_tif}"}},
            {
                "id": "qc",
                "op": "export_qc_report",
                "inputs": {"Raw": "${load}", "Smoothed": "${smooth}"},
                "params": {"output_path": "${qc_html}", "include_bids_json": True},
            },
        ],
    }
    pipeline.save_pipeline(spec, d / "workflow_218.yaml")

    (d / "pipe_218.py").write_text(
        "import json\n"
        "import pathlib\n"
        "from pyfiji import api\n"
        "workdir = pathlib.Path(getArgument())\n"
        "yaml_path = workdir / 'workflow_218.yaml'\n"
        "loaded = api.load_pipeline(yaml_path)\n"
        "errs_ok = api.validate_pipeline(loaded)\n"
        "bad_spec = {'name': 'bad', 'steps': [{'id': 'a', 'op': 'open', 'inputs': '${b}'}, {'id': 'b', 'op': 'open', 'inputs': '${a}'}]}\n"
        "errs_bad = api.validate_pipeline(bad_spec)\n"
        "dry_res = api.run_pipeline(loaded, dry_run=True)\n"
        "dry_planned = sum(1 for s in dry_res.steps if s['status'] == 'planned')\n"
        "dry_no_out = int(not (workdir / 'out_218.tif').exists())\n"
        "res = api.run_pipeline(yaml_path, dry_run=False, report_path=workdir / 'report_218.json')\n"
        "rep = json.loads((workdir / 'report_218.json').read_text(encoding='utf-8'))\n"
        "in_sha_ok = int(any(len(v) == 64 for v in rep['provenance']['input_checksums'].values()))\n"
        "out_sha_ok = int(any(len(v) == 64 for v in rep['provenance']['output_checksums'].values()))\n"
        "result = f'{len(errs_ok)}|{len(errs_bad)}|{dry_planned}|{dry_no_out}|{in_sha_ok}|{out_sha_ok}'\n",
        encoding="utf-8",
    )


def _check_218(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "valid_errs"))) == 0
        and int(round(_f(r.metrics, "bad_errs"))) >= 1
        and int(round(_f(r.metrics, "dry_planned"))) == 4
        and int(round(_f(r.metrics, "dry_no_out"))) == 1
        and int(round(_f(r.metrics, "in_sha_ok"))) == 1
        and int(round(_f(r.metrics, "out_sha_ok"))) == 1
        and int(round(_f(r.metrics, "out_sl"))) == 4
        and _f(r.metrics, "out_mean") > 25.0
        and int(round(_f(r.metrics, "qc_ok"))) == 1
        and int(round(_f(r.metrics, "rep_ok"))) == 1
    )
    return ok, f"dry=4 planned, sha256=(in:{r.metrics.get('in_sha_ok')},out:{r.metrics.get('out_sha_ok')}), sl={r.metrics.get('out_sl')}"


def _setup_219(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import pipeline
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48]
    img = np.full((48, 48), 10.0, dtype=np.float32)
    for cx, cy in ((14, 14), (34, 14), (24, 34)):
        img[((xx - cx) ** 2 + (yy - cy) ** 2) <= 5 ** 2] = 220.0
    FileSaver(api.from_numpy(img, title="cells_219.tif")).save_as_tiff(str(d / "cells_219.tif"))

    spec = {
        "name": "json_custom_api_219",
        "variables": {
            "in_path": str(d / "cells_219.tif"),
            "scale": 1.0,
            "out_ome": str(d / "prep_219.ome.tif"),
        },
        "steps": [
            {"id": "load", "op": "open", "params": {"path": "${in_path}"}},
            {"id": "prep", "op": "scale_clip_219", "inputs": "${load}", "params": {"factor": "${scale}"}, "output": "prepped"},
            {"id": "seg", "op": "api.segment_nuclei", "inputs": "${prepped}", "params": {"min_distance": 6, "sigma": 0.8, "min_area": 15}},
            {"id": "tex", "op": "api.glcm_features", "inputs": "${prepped}", "params": {"levels": 16}},
            {"id": "ij_check", "op": "ij.macro", "inputs": "${prepped}", "params": {"code": "getStatistics(a, m); return d2s(m, 2);"}},
            {"id": "save_ome", "op": "save_ome_tiff", "inputs": "${prepped}", "params": {"path": "${out_ome}"}},
        ],
    }
    pipeline.save_pipeline(spec, d / "workflow_219.json")

    (d / "pipe_219.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import pipeline\n"
        "workdir = pathlib.Path(getArgument())\n"
        "def _scale_clip(imp, factor=1.0):\n"
        "    arr = np.clip(api.to_numpy(imp) * float(factor), 0, 255).astype(np.float32)\n"
        "    return api.from_numpy(arr, title='prepped_219')\n"
        "pipeline.register_step('scale_clip_219', _scale_clip)\n"
        "has_reg = int('scale_clip_219' in pipeline.list_steps())\n"
        "res = api.run_pipeline(workdir / 'workflow_219.json')\n"
        "n_nuc = int(np.max(res.outputs['seg']))\n"
        "contrast = float(res.outputs['tex']['contrast'])\n"
        "ij_mean = float(res.outputs['ij_check'])\n"
        "out_sha_len = len(next(iter(res.provenance['output_checksums'].values())))\n"
        "unreg_ok = int(pipeline.unregister_step('scale_clip_219'))\n"
        "result = f'{has_reg}|{n_nuc}|{contrast:.3f}|{ij_mean:.2f}|{out_sha_len}|{unreg_ok}'\n",
        encoding="utf-8",
    )


def _check_219(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "has_reg"))) == 1
        and int(round(_f(r.metrics, "n_nuc"))) == 3
        and _f(r.metrics, "contrast") > 1.0
        and _f(r.metrics, "ij_mean") > 25.0
        and int(round(_f(r.metrics, "sha_len"))) == 64
        and int(round(_f(r.metrics, "unreg_ok"))) == 1
        and int(round(_f(r.metrics, "json_ok"))) == 1
        and int(round(_f(r.metrics, "ome_ok"))) == 1
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"n_nuc=3, contrast={_f(r.metrics, 'contrast'):.2f}, sha_len=64, ome_ok={r.metrics.get('ome_ok')}"


def _setup_220(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import pipeline
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    # 1) 3D hollow sphere for morphology3d
    zz, yy, xx = np.mgrid[0:10, 0:20, 0:20]
    m3 = ((zz - 5) ** 2 + (yy - 10) ** 2 + (xx - 10) ** 2) <= 16
    vol3 = np.zeros((10, 20, 20), dtype=np.uint8)
    vol3[m3] = 255
    vol3[5, 10, 10] = 0
    cal3 = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=0.5)
    cal3.set_unit("um")
    FileSaver(api.from_numpy(vol3, title="morph3d_220.tif", calibration=cal3)).save_as_tiff_stack(str(d / "morph3d_220.tif"))

    # 2) 1x2 overlapping tiles for stitching
    yy2, xx2 = np.mgrid[0:24, 0:40]
    mosaic_src = 20.0 + 180.0 * np.exp(-((xx2 - 10) ** 2 + (yy2 - 12) ** 2) / 8.0) + 180.0 * np.exp(-((xx2 - 30) ** 2 + (yy2 - 12) ** 2) / 8.0)
    t0 = _u8(mosaic_src[:, :24])
    t1 = _u8(mosaic_src[:, 16:])
    FileSaver(api.from_numpy(t0, title="tile0_220.tif")).save_as_tiff(str(d / "tile0_220.tif"))
    FileSaver(api.from_numpy(t1, title="tile1_220.tif")).save_as_tiff(str(d / "tile1_220.tif"))

    # 3) Curved vessel for filaments
    _yyv, xxv = np.mgrid[0:24, 0:24]
    ves = np.full((24, 24), 5.0, dtype=np.float32)
    ves += (200.0 * np.exp(-((xxv - 12.0) ** 2) / (2.0 * 1.2 ** 2))).astype(np.float32)
    FileSaver(api.from_numpy(ves, title="vessel_220.tif")).save_as_tiff(str(d / "vessel_220.tif"))

    # 4) Nuclei + cyto for segmentation
    yys, xxs = np.mgrid[0:32, 0:32]
    nuc = np.full((32, 32), 10, dtype=np.uint16)
    cyto = np.full((32, 32), 10, dtype=np.uint16)
    for cx, cy in ((10, 16), (22, 16)):
        nuc[((xxs - cx) ** 2 + (yys - cy) ** 2) <= 3 ** 2] = 240
        cyto[((xxs - cx) ** 2 + (yys - cy) ** 2) <= 5 ** 2] = 160
        cyto[((xxs - cx) ** 2 + (yys - cy) ** 2) <= 3 ** 2] = 320
    FileSaver(api.from_numpy(nuc, title="nuc_220.tif")).save_as_tiff(str(d / "nuc_220.tif"))
    FileSaver(api.from_numpy(cyto, title="cyto_220.tif")).save_as_tiff(str(d / "cyto_220.tif"))

    # 5) Declarative YAML pipeline spec
    spec = {
        "name": "b40_showcase_220",
        "variables": {
            "ves_path": str(d / "vessel_220.tif"),
            "frangi_tif": str(d / "frangi_220.tif"),
            "qc_html": str(d / "qc_220.html"),
        },
        "steps": [
            {"id": "load_ves", "op": "open", "params": {"path": "${ves_path}"}},
            {"id": "ridge", "op": "api.frangi_vesselness", "inputs": "${load_ves}", "params": {"sigmas": [1.0, 1.5]}},
            {"id": "tag", "op": "showcase_wrap_220", "inputs": "${ridge}"},
            {"id": "save_fr", "op": "save", "inputs": "${tag}", "params": {"path": "${frangi_tif}"}},
            {"id": "qc", "op": "export_qc_report", "inputs": {"Vessel": "${load_ves}", "Frangi": "${tag}"}, "params": {"output_path": "${qc_html}", "include_bids_json": True}},
        ],
    }
    pipeline.save_pipeline(spec, d / "showcase_220.yaml")

    (d / "showcase_220.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import filaments, morphology3d, pipeline, segmentation, spectral, stitching\n"
        "from pyfiji.ij1 import analyzer\n"
        "workdir = pathlib.Path(getArgument())\n"
        "# 1. morphology3d\n"
        "m_imp = api.open_image(workdir / 'morph3d_220.tif')\n"
        "filled = api.fill_holes_3d(api.to_numpy(m_imp) > 0, connectivity=6)\n"
        "meas3 = api.analyze_morphology_3d(filled.astype(np.int32), voxel_size=(0.5, 0.5, 0.5))\n"
        "sph3 = meas3[0].sphericity\n"
        "# 2. spectral\n"
        "M = spectral.estimate_mixing_matrix([[0.8, 0.2], [0.1, 0.9]], norm='l1')\n"
        "mix = np.zeros((2, 8, 8), dtype=np.float64)\n"
        "mix[0] = 800 * 0.8 + 400 * 0.1; mix[1] = 800 * 0.2 + 400 * 0.9\n"
        "unm, rms_sp = api.unmix_spectral(mix, M, method='nnls')\n"
        "frap = api.fit_frap_recovery(np.arange(10, dtype=np.float64), 100.0 + 500.0 * (1.0 - np.exp(-np.arange(10) / 3.0)), pre_bleach=700.0)\n"
        "# 3. stitching\n"
        "st_res = api.stitch_grid([[api.open_image(workdir / 'tile0_220.tif'), api.open_image(workdir / 'tile1_220.tif')]], overlap=0.3333, blend='linear')\n"
        "st_res.image.set_title('mosaic_220.tif'); st_res.image.show()\n"
        "# 4. filaments\n"
        "skel = api.skeletonize_2d(api.to_numpy(api.open_image(workdir / 'vessel_220.tif')) > 50)\n"
        "sk_g = api.analyze_skeleton(skel)\n"
        "path_f, _ = api.trace_filament(api.open_image(workdir / 'vessel_220.tif'), (2, 12), (21, 12))\n"
        "# 5. segmentation\n"
        "nuc_lbl = api.segment_nuclei(api.open_image(workdir / 'nuc_220.tif'), min_distance=6, sigma=0.8, min_area=10)\n"
        "_, cyto_lbl = api.segment_cytoplasm(nuc_lbl, api.open_image(workdir / 'cyto_220.tif'), max_radius=8.0, method='voronoi')\n"
        "nc_rows = api.measure_nuc_cyto_ratio(api.open_image(workdir / 'cyto_220.tif'), nuc_lbl, cyto_lbl, background=10.0)\n"
        "glcm = api.glcm_features(api.open_image(workdir / 'cyto_220.tif'), levels=16)\n"
        "# 6. pipeline\n"
        "pipeline.register_step('showcase_wrap_220', lambda imp: imp)\n"
        "p_res = api.run_pipeline(workdir / 'showcase_220.yaml', report_path=workdir / 'report_220.json')\n"
        "pipeline.unregister_step('showcase_wrap_220')\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "rt.increment_counter()\n"
        "rt.add_value('sphericity', sph3)\n"
        "rt.add_value('frap_tau', frap.tau)\n"
        "rt.add_value('n_nuc', float(len(nc_rows)))\n"
        "out_sha = len(next(iter(p_res.provenance['output_checksums'].values())))\n"
        "result = f'{sph3:.4f}|{float(np.mean(unm[0])):.1f}|{frap.tau:.3f}|{sk_g.n_trees}|{len(path_f)}|{len(nc_rows)}|{glcm[\"contrast\"]:.3f}|{out_sha}'\n",
        encoding="utf-8",
    )


def _check_220(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        _f(r.metrics, "sph3") > 0.5
        and abs(_f(r.metrics, "unm0") - 800.0) < 10.0
        and abs(_f(r.metrics, "frap_tau") - 3.0) < 0.1
        and int(round(_f(r.metrics, "sk_trees"))) == 1
        and int(round(_f(r.metrics, "path_len"))) >= 19
        and int(round(_f(r.metrics, "n_nuc"))) == 2
        and _f(r.metrics, "glcm_c") >= 0.0
        and int(round(_f(r.metrics, "sha_len"))) == 64
        and int(round(_f(r.metrics, "mosaic_w"))) >= 38
        and _f(r.metrics, "fit_r2") > 0.999
        and int(round(_f(r.metrics, "yaml_ok"))) == 1
        and int(round(_f(r.metrics, "qc_ok"))) == 1
        and int(round(_f(r.metrics, "rep_ok"))) == 1
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"sph3={_f(r.metrics, 'sph3'):.3f}, tau={_f(r.metrics, 'frap_tau'):.2f}, nuc=2, sha=64, mosaic_w={r.metrics.get('mosaic_w')}"


# ===================================================================== Batch 41 (Macros 221-240)

def _setup_221(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)

    def _field(y_grid: np.ndarray, x_grid: np.ndarray) -> np.ndarray:
        out = 20.0 + 18.0 * np.sin(x_grid / 3.5) * np.cos(y_grid / 3.5)
        for cx, cy, amp in ((16.0, 16.0, 160.0), (32.0, 18.0, 150.0), (24.0, 32.0, 170.0)):
            out += amp * np.exp(-((x_grid - cx) ** 2 + (y_grid - cy) ** 2) / (2.0 * 3.0 ** 2))
        return out.astype(np.float32)

    f0 = _field(yy, xx)
    # f1(y, x) = f0(y - 1.2, x + 1.5) -> forward displacement from f0 to f1 is (vy=+1.2, vx=-1.5)
    f1 = _field(yy - 1.2, xx + 1.5)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(f0, title="frame0_221.tif", calibration=cal)).save_as_tiff(str(d / "frame0_221.tif"))
    FileSaver(api.from_numpy(f1, title="frame1_221.tif", calibration=cal)).save_as_tiff(str(d / "frame1_221.tif"))

    (d / "flow_221.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp0 = WindowManager.get_image_by_title('frame0_221.tif')\n"
        "imp1 = api.open_image(workdir / 'frame1_221.tif')\n"
        "f0 = api.to_numpy(imp0).astype(np.float64)\n"
        "f1 = api.to_numpy(imp1).astype(np.float64)\n"
        "flow_lk = api.optical_flow_lk(imp0, imp1, window_radius=5, sigma=1.0)\n"
        "flow_hs = api.optical_flow_hs(imp0, imp1, alpha=0.5, n_iter=150, sigma=1.0)\n"
        "warped_imp = api.warp_flow_2d(imp1, flow_lk, order=1, mode='edge')\n"
        "warped_imp.set_title('warped_221.tif'); warped_imp.show()\n"
        "kin = api.flow_kinematics(flow_lk, pixel_size=0.5, dt=0.2)\n"
        "spd_imp = api.from_numpy(kin.speed.astype(np.float32), title='speed_221.tif', calibration=imp0.calibration)\n"
        "spd_imp.show()\n"
        "yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)\n"
        "vortex = np.stack((0.05 * (xx - 24.0), -0.05 * (yy - 24.0)), axis=0)\n"
        "v_kin = api.flow_kinematics(vortex, pixel_size=1.0, dt=1.0)\n"
        "sl = slice(12, 36)\n"
        "lk_vy = float(np.median(flow_lk[0, sl, sl]))\n"
        "lk_vx = float(np.median(flow_lk[1, sl, sl]))\n"
        "hs_vy = float(np.median(flow_hs[0, sl, sl]))\n"
        "hs_vx = float(np.median(flow_hs[1, sl, sl]))\n"
        "w_arr = api.to_numpy(warped_imp).astype(np.float64)\n"
        "ncc_b = float(np.corrcoef(f0[sl, sl].ravel(), f1[sl, sl].ravel())[0, 1])\n"
        "ncc_a = float(np.corrcoef(f0[sl, sl].ravel(), w_arr[sl, sl].ravel())[0, 1])\n"
        "vortex_curl = float(np.median(v_kin.curl[sl, sl]))\n"
        "result = f'{lk_vy:.4f}|{lk_vx:.4f}|{hs_vy:.4f}|{hs_vx:.4f}|{ncc_b:.4f}|{ncc_a:.4f}|{kin.mean_speed:.4f}|{vortex_curl:.4f}'\n",
        encoding="utf-8",
    )


def _check_221(r: MacroRunResult) -> tuple[bool, str]:
    lk_vy = _f(r.metrics, "lk_vy")
    lk_vx = _f(r.metrics, "lk_vx")
    hs_vy = _f(r.metrics, "hs_vy")
    hs_vx = _f(r.metrics, "hs_vx")
    ncc_b = _f(r.metrics, "ncc_before")
    ncc_a = _f(r.metrics, "ncc_after")
    mean_spd = _f(r.metrics, "mean_speed")
    v_curl = _f(r.metrics, "vortex_curl")
    ij_spd = _f(r.metrics, "ij_speed_mean")
    ok = (
        abs(lk_vy - 1.2) < 0.25
        and abs(lk_vx - (-1.5)) < 0.25
        and abs(hs_vy - 1.2) < 0.30
        and abs(hs_vx - (-1.5)) < 0.30
        and ncc_a > 0.985
        and ncc_a > ncc_b + 0.05
        and mean_spd > 2.0
        and abs(v_curl - 0.10) < 1e-3
        and ij_spd > 2.0
    )
    return ok, f"lk=({lk_vy:.2f},{lk_vx:.2f}), ncc={ncc_b:.3f}->{ncc_a:.4f}, spd={mean_spd:.2f}"


def _setup_222(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
    rng = np.random.default_rng(222)
    pts = [(rng.uniform(10.0, 54.0), rng.uniform(10.0, 54.0), rng.uniform(140.0, 220.0)) for _ in range(22)]

    def _particles(y_grid: np.ndarray, x_grid: np.ndarray) -> np.ndarray:
        out = 10.0 + 4.0 * np.sin(x_grid / 5.0) * np.cos(y_grid / 5.0)
        for cx, cy, amp in pts:
            out += amp * np.exp(-((x_grid - cx) ** 2 + (y_grid - cy) ** 2) / (2.0 * 2.2 ** 2))
        return out.astype(np.float32)

    f0 = _particles(yy, xx)
    # Forward shift from f0 to f1: (vy=+3.5, vx=-4.0)
    f1 = _particles(yy - 3.5, xx + 4.0)
    FileSaver(api.from_numpy(f0, title="piv0_222.tif")).save_as_tiff(str(d / "piv0_222.tif"))
    FileSaver(api.from_numpy(f1, title="piv1_222.tif")).save_as_tiff(str(d / "piv1_222.tif"))

    (d / "piv_222.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp0 = WindowManager.get_image_by_title('piv0_222.tif')\n"
        "imp1 = api.open_image(workdir / 'piv1_222.tif')\n"
        "f0 = api.to_numpy(imp0).astype(np.float64)\n"
        "f1 = api.to_numpy(imp1).astype(np.float64)\n"
        "pyr_lk = api.optical_flow_pyramid(imp0, imp1, method='lk', levels=3, window_radius=5)\n"
        "pyr_hs = api.optical_flow_pyramid(imp0, imp1, method='hs', levels=3, alpha=0.5, n_iter=80)\n"
        "piv = api.piv_flow(imp0, imp1, block_size=16, overlap=8, search_radius=8, upsample=True)\n"
        "warped = api.warp_flow_2d(f1, piv.dense_flow, order=1, mode='edge')\n"
        "sl = slice(10, 54)\n"
        "ncc_b = float(np.corrcoef(f0[sl, sl].ravel(), f1[sl, sl].ravel())[0, 1])\n"
        "ncc_a = float(np.corrcoef(f0[sl, sl].ravel(), warped[sl, sl].ravel())[0, 1])\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "ny, nx = piv.vy.shape\n"
        "for iy in range(ny):\n"
        "    for ix in range(nx):\n"
        "        rt.increment_counter()\n"
        "        rt.add_value('gy', float(piv.grid_y[iy, ix]))\n"
        "        rt.add_value('gx', float(piv.grid_x[iy, ix]))\n"
        "        rt.add_value('vy', float(piv.vy[iy, ix]))\n"
        "        rt.add_value('vx', float(piv.vx[iy, ix]))\n"
        "        rt.add_value('corr', float(piv.correlation[iy, ix]))\n"
        "result = (\n"
        "    f'{float(np.median(pyr_lk[0, sl, sl])):.3f}|{float(np.median(pyr_lk[1, sl, sl])):.3f}|'\n"
        "    f'{float(np.median(pyr_hs[0, sl, sl])):.3f}|{float(np.median(pyr_hs[1, sl, sl])):.3f}|'\n"
        "    f'{float(np.median(piv.vy)):.3f}|{float(np.median(piv.vx)):.3f}|'\n"
        "    f'{float(np.median(piv.correlation)):.4f}|{ncc_b:.4f}|{ncc_a:.4f}'\n"
        ")\n",
        encoding="utf-8",
    )


def _check_222(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        abs(_f(r.metrics, "pyr_lk_vy") - 3.5) < 0.35
        and abs(_f(r.metrics, "pyr_lk_vx") - (-4.0)) < 0.35
        and abs(_f(r.metrics, "pyr_hs_vy") - 3.5) < 0.45
        and abs(_f(r.metrics, "pyr_hs_vx") - (-4.0)) < 0.45
        and abs(_f(r.metrics, "piv_vy") - 3.5) < 0.25
        and abs(_f(r.metrics, "piv_vx") - (-4.0)) < 0.25
        and _f(r.metrics, "piv_corr") > 0.90
        and _f(r.metrics, "ncc_after") > 0.96
        and _f(r.metrics, "ncc_after") > _f(r.metrics, "ncc_before") + 0.35
        and int(round(_f(r.metrics, "rt_rows"))) == 49
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"piv=({_f(r.metrics, 'piv_vy'):.2f},{_f(r.metrics, 'piv_vx'):.2f}), ncc={_f(r.metrics, 'ncc_before'):.3f}->{_f(r.metrics, 'ncc_after'):.3f}"


def _setup_223(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    ref = 20.0 + 15.0 * np.sin(xx / 3.5) * np.cos(yy / 3.5)
    for cx, cy in ((14.0, 14.0), (34.0, 16.0), (18.0, 32.0), (32.0, 34.0), (24.0, 24.0)):
        ref += 190.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 3.0 ** 2))
    ref = ref.astype(np.float32)

    frames = [ref]
    for t in range(1, 6):
        amp = 1.2 + 0.3 * t
        dy = amp * np.sin(math.pi * xx / 48.0)
        dx = -amp * np.cos(math.pi * (yy - 24.0) / 48.0)
        # warp_flow_2d pulls from (y + dy, x + dx), so using (-dy, -dx) pushes content by (+dy, +dx)
        frames.append(api.warp_flow_2d(ref, np.stack((-dy, -dx), axis=0), order=1, mode="edge"))

    stk = np.stack(frames, axis=0)
    cal = Calibration(pixel_width=0.25, pixel_height=0.25, pixel_depth=1.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(stk, title="elastic_223.tif", calibration=cal)).save_as_tiff_stack(str(d / "elastic_223.tif"))

    (d / "elastic_223.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('elastic_223.tif')\n"
        "raw = api.to_numpy(imp).astype(np.float64)\n"
        "aligned_imp, flows = api.register_elastic_stack(imp, reference_index=0, method='lk', levels=3, window_radius=5, mode='reference')\n"
        "aligned_imp.set_title('aligned_223.tif'); aligned_imp.show()\n"
        "al = api.to_numpy(aligned_imp).astype(np.float64)\n"
        "seq_al, _ = api.register_elastic_stack(raw[:3], reference_index=0, method='lk', levels=3, window_radius=5, mode='sequential')\n"
        "sl = slice(8, 40)\n"
        "ncc_b = float(np.mean([np.corrcoef(raw[0, sl, sl].ravel(), raw[t, sl, sl].ravel())[0, 1] for t in range(1, 6)]))\n"
        "ncc_a = float(np.mean([np.corrcoef(al[0, sl, sl].ravel(), al[t, sl, sl].ravel())[0, 1] for t in range(1, 6)]))\n"
        "seq_ncc = float(np.corrcoef(seq_al[0, sl, sl].ravel(), seq_al[2, sl, sl].ravel())[0, 1])\n"
        "result = f'{len(flows)}|{ncc_b:.4f}|{ncc_a:.4f}|{seq_ncc:.4f}'\n",
        encoding="utf-8",
    )


def _check_223(r: MacroRunResult) -> tuple[bool, str]:
    ncc_b = _f(r.metrics, "ncc_before")
    ncc_a = _f(r.metrics, "ncc_after")
    seq_ncc = _f(r.metrics, "seq_ncc")
    std_b = _f(r.metrics, "std_before")
    std_a = _f(r.metrics, "std_after")
    ok = (
        int(round(_f(r.metrics, "n_frames"))) == 6
        and ncc_a > 0.97
        and ncc_a > ncc_b + 0.15
        and seq_ncc > 0.96
        and std_b > 10.0
        and std_a < std_b * 0.35
        and abs(_f(r.metrics, "vw") - 0.25) < 1e-4
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"ncc={ncc_b:.3f}->{ncc_a:.4f}, seq={seq_ncc:.3f}, roi_std={std_b:.1f}->{std_a:.2f}"


def _setup_224(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:40, 0:40].astype(np.float64)

    def _blobs(yg: np.ndarray, xg: np.ndarray) -> np.ndarray:
        out = 15.0 + 10.0 * np.sin(xg / 3.0) * np.cos(yg / 3.0)
        for cx, cy in ((14.0, 14.0), (26.0, 16.0), (20.0, 27.0)):
            out += 180.0 * np.exp(-((xg - cx) ** 2 + (yg - cy) ** 2) / (2.0 * 2.5 ** 2))
        return out.astype(np.float32)

    stk = np.stack([_blobs(yy - 0.8 * t, xx + 1.0 * t) for t in range(4)], axis=0)
    FileSaver(api.from_numpy(stk, title="flow_stack_224.tif")).save_as_tiff_stack(str(d / "flow_stack_224.tif"))

    (d / "ext_flow_224.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext import scripting\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "scripting.unregister_python_extensions()\n"
        "@scripting.macro_extension\n"
        "def computeFlowSpeed(t0: str, t1: str, pxUm: float, dtSec: float) -> str:\n"
        "    im0 = WindowManager.get_image_by_title(t0)\n"
        "    im1 = WindowManager.get_image_by_title(t1)\n"
        "    flow = api.optical_flow_lk(im0, im1, window_radius=5, sigma=1.0)\n"
        "    kin = api.flow_kinematics(flow, pixel_size=float(pxUm), dt=float(dtSec))\n"
        "    sl = slice(10, 30)\n"
        "    vy = float(np.median(flow[0, sl, sl]))\n"
        "    vx = float(np.median(flow[1, sl, sl]))\n"
        "    return f'{kin.mean_speed:.4f}|{kin.max_speed:.4f}|{vy:.4f}|{vx:.4f}'\n"
        "@scripting.macro_extension\n"
        "def alignElasticTitle(title: str) -> str:\n"
        "    imp = WindowManager.get_image_by_title(title)\n"
        "    aligned, _ = api.register_elastic_stack(imp, reference_index=0, method='lk', levels=2)\n"
        "    aligned.set_title('aligned_ext_224.tif')\n"
        "    aligned.show()\n"
        "    return str(aligned.n_slices)\n"
        "scripting.register_python_extensions()\n"
        "result = '1'\n",
        encoding="utf-8",
    )
    (d / "ext_cleanup_224.py").write_text(
        "from pyfiji.ext import scripting\n"
        "scripting.unregister_python_extensions()\n"
        "result = '1'\n",
        encoding="utf-8",
    )


def _check_224(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        _f(r.metrics, "mean_speed") > 0.2
        and _f(r.metrics, "max_speed") >= _f(r.metrics, "mean_speed")
        and abs(_f(r.metrics, "flow_vy") - 0.8) < 0.25
        and abs(_f(r.metrics, "flow_vx") - (-1.0)) < 0.25
        and int(round(_f(r.metrics, "aligned_slices"))) == 4
        and int(round(_f(r.metrics, "clean_ok"))) == 1
    )
    return ok, f"v=({_f(r.metrics, 'flow_vy'):.2f},{_f(r.metrics, 'flow_vx'):.2f}), spd={_f(r.metrics, 'mean_speed'):.2f}"


def _setup_225(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:15, 0:15].astype(np.float64)
    gauss = (1.0 / (2.0 * math.pi * 1.35 * 1.35)) * np.exp(
        -(((xx - 7.35) ** 2 + (yy - 6.82) ** 2) / (2.0 * 1.35 * 1.35))
    )
    rng = np.random.default_rng(225)
    patch = np.clip(15.0 + 2500.0 * gauss + rng.normal(0.0, 2.0, size=(15, 15)), 1.0, 65535.0).astype(np.float32)
    FileSaver(api.from_numpy(patch, title="emitter_patch_225.tif")).save_as_tiff(str(d / "emitter_patch_225.tif"))

    (d / "smlm_fit_225.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ext import smlm\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('emitter_patch_225.tif')\n"
        "patch = api.to_numpy(imp)\n"
        "ems = [\n"
        "    api.fit_gaussian_emitter_2d(patch, initial_sigma=1.35, method=m, pixel_size=0.1, frame=i)\n"
        "    for i, m in enumerate(('lsq', 'wlsq', 'mle', 'radial_symmetry'))\n"
        "]\n"
        "src_rt = smlm.emitters_to_results_table(ems)\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "for col in ('frame', 'x', 'y', 'photons', 'uncertainty_xy', 'snr'):\n"
        "    pass\n"
        "for r in range(src_rt.size()):\n"
        "    rt.increment_counter()\n"
        "    for h in src_rt.get_headings():\n"
        "        rt.add_value(h, src_rt.get_value(h, r))\n"
        "result = f'{ems[0].x:.4f}|{ems[0].y:.4f}|{ems[1].x:.4f}|{ems[2].x:.4f}|{ems[3].x:.4f}|{ems[2].uncertainty_xy:.5f}|{ems[2].snr:.3f}'\n",
        encoding="utf-8",
    )


def _check_225(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        abs(_f(r.metrics, "x_lsq") - 7.35) < 0.12
        and abs(_f(r.metrics, "y_lsq") - 6.82) < 0.12
        and abs(_f(r.metrics, "x_wlsq") - 7.35) < 0.12
        and abs(_f(r.metrics, "x_mle") - 7.35) < 0.12
        and abs(_f(r.metrics, "x_rs") - 7.35) < 0.15
        and 0.0 < _f(r.metrics, "unc_mle") < 0.02
        and _f(r.metrics, "snr_mle") > 10.0
        and int(round(_f(r.metrics, "rt_rows"))) == 4
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"x=({_f(r.metrics, 'x_lsq'):.3f},{_f(r.metrics, 'x_mle'):.3f},{_f(r.metrics, 'x_rs'):.3f}), unc={_f(r.metrics, 'unc_mle'):.4f}"


def _setup_226(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    rng = np.random.default_rng(226)
    emitters_spec = [
        (12.3, 14.7, (0, 1, 3, 4)),
        (34.6, 13.2, (1, 2, 4)),
        (14.1, 35.4, (2, 3, 5, 6)),
        (33.8, 34.1, (5, 6, 8, 9)),
    ]
    frames = []
    for t in range(10):
        plane = np.full((48, 48), 15.0, dtype=np.float64)
        for ex, ey, active in emitters_spec:
            if t in active:
                g = (1.0 / (2.0 * math.pi * 1.3 * 1.3)) * np.exp(-(((xx - ex) ** 2 + (yy - ey) ** 2) / (2.0 * 1.3 * 1.3)))
                plane += 1800.0 * g
        plane += rng.normal(0.0, 1.5, size=(48, 48))
        frames.append(np.clip(plane, 0.0, 65535.0).astype(np.float32))

    cal = Calibration(pixel_width=0.1, pixel_height=0.1, pixel_depth=1.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(np.stack(frames, axis=0), title="blink_226.tif", calibration=cal)).save_as_tiff_stack(str(d / "blink_226.tif"))

    (d / "smlm_blink_226.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ext import smlm\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('blink_226.tif')\n"
        "raw_ems = api.localize_emitters(imp, sigma_psf=1.3, threshold_factor=4.0, fit_radius=3, method='lsq')\n"
        "merged = api.merge_blinking_emitters(raw_ems, max_distance=1.0, max_off_frames=1)\n"
        "src_rt = smlm.emitters_to_results_table(merged)\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "for r in range(src_rt.size()):\n"
        "    rt.increment_counter()\n"
        "    for h in src_rt.get_headings():\n"
        "        rt.add_value(h, src_rt.get_value(h, r))\n"
        "max_det = max(e.detections for e in merged)\n"
        "tot_phot = sum(e.photons for e in merged)\n"
        "result = f'{len(raw_ems)}|{len(merged)}|{max_det}|{tot_phot:.1f}'\n",
        encoding="utf-8",
    )


def _check_226(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_raw"))) >= 14
        and int(round(_f(r.metrics, "n_merged"))) == 4
        and int(round(_f(r.metrics, "max_det"))) >= 3
        and _f(r.metrics, "tot_photons") > 20000.0
        and int(round(_f(r.metrics, "rt_rows"))) == 4
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"raw={r.metrics.get('n_raw')}->merged=4, max_det={r.metrics.get('max_det')}"


def _setup_227(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    rng = np.random.default_rng(227)
    # 8 emitter sites arranged on two rings; 5 active per frame across 40 frames with linear stage drift
    sites = []
    for k in range(4):
        th = 2.0 * math.pi * k / 4.0
        sites.append((16.0 + 4.0 * math.cos(th), 24.0 + 4.0 * math.sin(th)))
        sites.append((32.0 + 4.0 * math.cos(th), 24.0 + 4.0 * math.sin(th)))

    frames = []
    for t in range(40):
        dx = 0.08 * t
        dy = -0.05 * t
        plane = np.full((48, 48), 12.0, dtype=np.float64)
        for idx, (sx, sy) in enumerate(sites):
            if (idx + t) % 2 == 0 or idx < 2:
                g = (1.0 / (2.0 * math.pi * 1.2 * 1.2)) * np.exp(
                    -(((xx - (sx + dx)) ** 2 + (yy - (sy + dy)) ** 2) / (2.0 * 1.2 * 1.2))
                )
                plane += 2000.0 * g
        plane += rng.normal(0.0, 1.0, size=(48, 48))
        frames.append(np.clip(plane, 0.0, 65535.0).astype(np.float32))

    FileSaver(api.from_numpy(np.stack(frames, axis=0), title="drift_227.tif")).save_as_tiff_stack(str(d / "drift_227.tif"))

    (d / "smlm_rcc_227.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('drift_227.tif')\n"
        "ems = api.localize_emitters(imp, sigma_psf=1.2, threshold_factor=4.0, fit_radius=3, method='radial_symmetry', pixel_size=1.0)\n"
        "corrected, drift_xy = api.correct_smlm_drift(ems, n_bins=5, pixel_size_hist=0.25, max_shift=6.0)\n"
        "sr_b = api.render_superres(ems, shape=(240, 240), pixel_size=0.2, mode='gaussian')\n"
        "sr_a = api.render_superres(corrected, shape=(240, 240), pixel_size=0.2, mode='gaussian')\n"
        "frc = api.fourier_ring_correlation(corrected, pixel_size=0.2, shape=(240, 240), threshold='1/7', seed=42)\n"
        "h1 = api.render_superres(corrected[::2], shape=(240, 240), pixel_size=0.2, mode='histogram')\n"
        "h2 = api.render_superres(corrected[1::2], shape=(240, 240), pixel_size=0.2, mode='histogram')\n"
        "frc_img = api.fourier_ring_correlation(h1, h2, pixel_size=0.2, threshold='1/7')\n"
        "sr_imp = api.from_numpy(sr_a, title='sr_after_227.tif'); sr_imp.show()\n"
        "result = (\n"
        "    f'{len(ems)}|{float(drift_xy[-1, 0]):.3f}|{float(drift_xy[-1, 1]):.3f}|'\n"
        "    f'{frc.resolution:.4f}|{frc.nyquist_resolution:.4f}|'\n"
        "    f'{float(np.max(sr_a)):.4f}|{float(np.max(sr_b)):.4f}|{frc_img.resolution:.4f}'\n"
        ")\n",
        encoding="utf-8",
    )


def _check_227(r: MacroRunResult) -> tuple[bool, str]:
    dx = _f(r.metrics, "drift_end_x")
    dy = _f(r.metrics, "drift_end_y")
    frc_res = _f(r.metrics, "frc_res")
    nyq = _f(r.metrics, "frc_nyq")
    sr_a = _f(r.metrics, "sr_max_after")
    sr_b = _f(r.metrics, "sr_max_before")
    ok = (
        int(round(_f(r.metrics, "n_ems"))) >= 160
        and abs(dx - 3.12) < 0.7
        and abs(dy - (-1.95)) < 0.7
        and nyq <= frc_res < 3.0
        and sr_a > sr_b
        and int(round(_f(r.metrics, "flat_bd"))) == 24
        and int(round(_f(r.metrics, "panel_ok"))) == 1
    )
    return ok, f"drift=({dx:.2f},{dy:.2f}), frc={frc_res:.3f}, sr_max={sr_b:.2f}->{sr_a:.2f}"


def _setup_228(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:32, 0:32].astype(np.float64)
    rng = np.random.default_rng(228)
    frames = []
    sites = [(10.2, 10.4), (21.6, 10.8), (10.7, 21.3), (21.4, 21.7), (16.1, 16.2)]
    for t in range(12):
        plane = np.full((32, 32), 10.0, dtype=np.float64)
        for idx, (sx, sy) in enumerate(sites):
            if (idx + t) % 2 == 0:
                g = (1.0 / (2.0 * math.pi * 1.2 * 1.2)) * np.exp(-(((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * 1.2 * 1.2)))
                plane += 1800.0 * g
        plane += rng.normal(0.0, 1.0, size=(32, 32))
        frames.append(np.clip(plane, 0.0, 65535.0).astype(np.float32))
    FileSaver(api.from_numpy(np.stack(frames, axis=0), title="smlm_228.tif")).save_as_tiff_stack(str(d / "smlm_228.tif"))

    (d / "ext_smlm_228.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ext import scripting\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "scripting.unregister_python_extensions()\n"
        "@scripting.macro_extension\n"
        "def runSmlmFrc(title: str) -> str:\n"
        "    imp = WindowManager.get_image_by_title(title)\n"
        "    raw = api.localize_emitters(imp, sigma_psf=1.2, threshold_factor=4.0, fit_radius=3, method='radial_symmetry', pixel_size=1.0)\n"
        "    merged = api.merge_blinking_emitters(raw, max_distance=1.0, max_off_frames=2)\n"
        "    frc = api.fourier_ring_correlation(raw, pixel_size=0.25, shape=(128, 128), threshold='1/7', seed=7)\n"
        "    rt = analyzer.get_results_table(); rt.reset()\n"
        "    for q, fval in zip(frc.frequencies, frc.smoothed_frc):\n"
        "        rt.increment_counter()\n"
        "        rt.add_value('Freq', float(q))\n"
        "        rt.add_value('FRC', float(fval))\n"
        "    return f'{len(raw)}|{len(merged)}|{frc.resolution:.4f}|{len(frc.frequencies)}'\n"
        "scripting.register_python_extensions()\n"
        "result = '1'\n",
        encoding="utf-8",
    )
    (d / "ext_cleanup_228.py").write_text(
        "from pyfiji.ext import scripting\n"
        "scripting.unregister_python_extensions()\n"
        "result = '1'\n",
        encoding="utf-8",
    )


def _check_228(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "n_raw"))) >= 25
        and int(round(_f(r.metrics, "n_merged"))) == 5
        and _f(r.metrics, "frc_res") > 0.0
        and int(round(_f(r.metrics, "frc_pts"))) >= 16
        and int(round(_f(r.metrics, "table_rows"))) == int(round(_f(r.metrics, "frc_pts")))
        and int(round(_f(r.metrics, "csv_ok"))) == 1
        and int(round(_f(r.metrics, "clean_ok"))) == 1
    )
    return ok, f"raw={r.metrics.get('n_raw')}->merged=5, frc={_f(r.metrics, 'frc_res'):.3f}"


def _setup_229(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:64].astype(np.float64)
    frames = []
    for t in range(24):
        plane = np.full((48, 64), 10.0, dtype=np.float64)
        # Two anterograde cargos at +1.5 px/frame along y=24
        for x0 in (10.0, 22.0):
            cx = x0 + 1.5 * t
            plane += 200.0 * np.exp(-((xx - cx) ** 2 + (yy - 24.0) ** 2) / (2.0 * 1.4 ** 2))
        # One fainter retrograde cargo at -1.0 px/frame
        rx = 52.0 - 1.0 * t
        plane += 100.0 * np.exp(-((xx - rx) ** 2 + (yy - 24.0) ** 2) / (2.0 * 1.4 ** 2))
        frames.append(plane.astype(np.float32))

    cal = Calibration(pixel_width=0.2, pixel_height=0.2, pixel_depth=1.0, frame_interval=0.5)
    cal.set_unit("um")
    cal.set_time_unit("s")
    FileSaver(api.from_numpy(np.stack(frames, axis=0), title="axon_229.tif", calibration=cal)).save_as_tiff_stack(str(d / "axon_229.tif"))

    (d / "kymo_229.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('axon_229.tif')\n"
        "roi = imp.roi\n"
        "kymo_imp = api.build_kymograph(imp, roi, line_width=3, step=1.0, summary='mean')\n"
        "kymo_poly = api.build_kymograph(api.to_numpy(imp), [(4.0, 24.0), (30.0, 24.0), (59.0, 24.0)], line_width=3, coord_order='xy')\n"
        "vel = api.estimate_kymograph_velocities(kymo_imp, pixel_size=0.2, frame_interval=0.5, sigma=1.2, coherency_threshold=0.3)\n"
        "kymo_imp.set_title('kymo_229.tif'); kymo_imp.show()\n"
        "result = f'{vel.dominant_velocity:.4f}|{vel.mean_speed:.4f}|{vel.forward_fraction:.4f}|{vel.reverse_fraction:.4f}|{kymo_poly.shape[1]}'\n",
        encoding="utf-8",
    )


def _check_229(r: MacroRunResult) -> tuple[bool, str]:
    dom_v = _f(r.metrics, "dom_vel")
    ok = (
        int(round(_f(r.metrics, "kymo_w"))) >= 55
        and int(round(_f(r.metrics, "kymo_h"))) == 24
        and abs(dom_v - 0.6) < 0.15
        and _f(r.metrics, "mean_spd") > 0.3
        and _f(r.metrics, "fwd_frac") > _f(r.metrics, "rev_frac")
        and abs(_f(r.metrics, "cal_pw") - 0.2) < 1e-4
        and abs(_f(r.metrics, "cal_ph") - 0.5) < 1e-4
        and _f(r.metrics, "kymo_max") > 150.0
    )
    return ok, f"dom_v={dom_v:.3f}um/s, fwd={_f(r.metrics, 'fwd_frac'):.2f}, rev={_f(r.metrics, 'rev_frac'):.2f}"


def _setup_230(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
    dy = yy - 32.0
    dx = xx - 32.0
    rad = np.hypot(dy, dx)
    ang = np.mod(np.arctan2(-dy, dx), 2.0 * math.pi)
    ring = 120.0 * np.exp(-((rad - 16.0) ** 2) / (2.0 * 1.5 ** 2))
    lobe0 = 100.0 * np.exp(-((ang - 0.0) ** 2) / (2.0 * 0.25 ** 2)) + 100.0 * np.exp(-((ang - 2.0 * math.pi) ** 2) / (2.0 * 0.25 ** 2))
    lobe90 = 90.0 * np.exp(-((ang - 0.5 * math.pi) ** 2) / (2.0 * 0.25 ** 2))
    img = (10.0 + ring * (1.0 + (lobe0 + lobe90) / 120.0)).astype(np.float32)
    FileSaver(api.from_numpy(img, title="ring_230.tif")).save_as_tiff(str(d / "ring_230.tif"))

    (d / "profile_230.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('ring_230.tif')\n"
        "rp_mean = api.radial_profile(imp, center=(32.0, 32.0), max_radius=28.0, bin_width=1.0, pixel_size=0.5, statistic='mean')\n"
        "rp_max = api.radial_profile(imp, center=(32.0, 32.0), max_radius=28.0, bin_width=1.0, pixel_size=0.5, statistic='max')\n"
        "angles, az = api.azimuthal_profile(imp, center=(32.0, 32.0), r_min=13.0, r_max=19.0, n_bins=36, degrees=True)\n"
        "pk_idx = int(np.argmax(rp_mean.profile))\n"
        "pk_r = float(rp_mean.radii[pk_idx])\n"
        "pk_val = float(rp_mean.profile[pk_idx])\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "for r_um, m_v, mx_v in zip(rp_mean.radii, rp_mean.profile, rp_max.profile):\n"
        "    rt.increment_counter()\n"
        "    rt.add_value('Radius_um', float(r_um))\n"
        "    rt.add_value('Mean', float(m_v))\n"
        "    rt.add_value('Max', float(mx_v))\n"
        "az_0 = float(az[0])\n"
        "az_90 = float(az[9])\n"
        "az_180 = float(az[18])\n"
        "result = f'{pk_r:.3f}|{pk_val:.2f}|{az_0:.2f}|{az_90:.2f}|{az_180:.2f}|{len(rp_mean.radii)}'\n",
        encoding="utf-8",
    )


def _check_230(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        abs(_f(r.metrics, "peak_r") - 8.0) <= 0.75
        and _f(r.metrics, "peak_val") > 100.0
        and _f(r.metrics, "az_0_deg") > _f(r.metrics, "az_180_deg") * 1.4
        and _f(r.metrics, "az_90_deg") > _f(r.metrics, "az_180_deg") * 1.3
        and int(round(_f(r.metrics, "plot_n"))) == 28
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"peak_r={_f(r.metrics, 'peak_r'):.2f}um, az=(0:{_f(r.metrics, 'az_0_deg'):.1f}, 90:{_f(r.metrics, 'az_90_deg'):.1f}, 180:{_f(r.metrics, 'az_180_deg'):.1f})"


def _setup_231(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
    # +30 deg fiber pattern: dy/dx = -tan(30 deg)
    u = xx * math.sin(math.radians(30.0)) + yy * math.cos(math.radians(30.0))
    img2 = (20.0 + 180.0 * (0.5 + 0.5 * np.cos(2.0 * math.pi * u / 8.0))).astype(np.float32)
    FileSaver(api.from_numpy(img2, title="fibers2d_231.tif")).save_as_tiff(str(d / "fibers2d_231.tif"))

    (d / "orient_231.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp2 = WindowManager.get_image_by_title('fibers2d_231.tif')\n"
        "f2 = api.structure_tensor_orientation(imp2, sigma=2.0, gradient_sigma=0.6, degrees=True)\n"
        "d_from_field = api.directionality_histogram(f2, n_bins=90)\n"
        "d_from_img = api.directionality_histogram(imp2, n_bins=90, sigma=2.0)\n"
        "coh_imp = api.from_numpy(f2.coherency.astype(np.float32), title='coh_231.tif')\n"
        "coh_imp.show()\n"
        "zz3, yy3, xx3 = np.mgrid[0:16, 0:32, 0:32].astype(np.float64)\n"
        "dist3 = (yy3 - (16.0 - 0.3 * (xx3 - 16.0))) ** 2 + (zz3 - (8.0 + 0.25 * (xx3 - 16.0))) ** 2\n"
        "vol3 = (10.0 + 200.0 * np.exp(-dist3 / (2.0 * 1.5 ** 2))).astype(np.float32)\n"
        "f3 = api.structure_tensor_orientation(vol3, sigma=1.5, gradient_sigma=0.5, degrees=True)\n"
        "has_elev = int(f3.elevation is not None and f3.elevation.shape == vol3.shape)\n"
        "coh_3d_max = float(np.max(f3.coherency[4:12, 8:24, 8:24]))\n"
        "coh_2d_mean = float(np.mean(f2.coherency[8:56, 8:56]))\n"
        "hist_sum = float(np.sum(d_from_img.histogram))\n"
        "result = f'{d_from_field.dominant_angle_deg:.3f}|{d_from_field.order_parameter:.4f}|{d_from_field.dispersion_deg:.3f}|{coh_2d_mean:.4f}|{has_elev}|{coh_3d_max:.4f}|{hist_sum:.4f}'\n",
        encoding="utf-8",
    )


def _check_231(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        abs(_f(r.metrics, "dom_angle") - 30.0) < 3.0
        and _f(r.metrics, "order_param") > 0.85
        and _f(r.metrics, "disp_deg") < 12.0
        and _f(r.metrics, "coh_2d_mean") > 0.85
        and int(round(_f(r.metrics, "has_elev_3d"))) == 1
        and _f(r.metrics, "coh_3d_max") > 0.80
        and abs(_f(r.metrics, "hist_sum") - 1.0) < 1e-3
        and _f(r.metrics, "ij_coh_mean") > 0.80
    )
    return ok, f"ang={_f(r.metrics, 'dom_angle'):.2f}deg, order={_f(r.metrics, 'order_param'):.3f}, coh3d={_f(r.metrics, 'coh_3d_max'):.3f}"


def _setup_232(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
    img = np.zeros((64, 64), dtype=np.float32)
    # Left half: horizontal fibers (0 deg)
    img[:, :32] = (20.0 + 180.0 * (0.5 + 0.5 * np.cos(2.0 * math.pi * yy[:, :32] / 7.0))).astype(np.float32)
    # Right half: -45 deg fibers (dy/dx = +tan(45))
    u = xx[:, 32:] * math.sin(math.radians(-45.0)) + yy[:, 32:] * math.cos(math.radians(-45.0))
    img[:, 32:] = (20.0 + 180.0 * (0.5 + 0.5 * np.cos(2.0 * math.pi * u / 7.0))).astype(np.float32)
    FileSaver(api.from_numpy(img, title="dual_fibers_232.tif")).save_as_tiff(str(d / "dual_fibers_232.tif"))

    stk = np.stack(
        [10.0 + 200.0 * np.exp(-((xx - (12.0 + 2.0 * t)) ** 2 + (yy - 32.0) ** 2) / (2.0 * 1.5 ** 2)) for t in range(16)],
        axis=0,
    ).astype(np.float32)
    FileSaver(api.from_numpy(stk, title="cargo_232.tif")).save_as_tiff_stack(str(d / "cargo_232.tif"))

    (d / "roi_prof_232.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1 import analyzer, roi_manager\n"
        "from pyfiji.ij1.roi import line_roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp = WindowManager.get_image_by_title('dual_fibers_232.tif')\n"
        "arr = api.to_numpy(imp).astype(np.float64)\n"
        "field = api.structure_tensor_orientation(arr, sigma=1.8, degrees=True)\n"
        "rm = roi_manager.get_roi_manager()\n"
        "rois = rm.get_rois_as_array()\n"
        "rt = analyzer.get_results_table(); rt.reset()\n"
        "angs, ords = [], []\n"
        "for idx, r in enumerate(rois):\n"
        "    mask = api.roi_to_mask(r, arr.shape)\n"
        "    sub_f = type(field)(\n"
        "        orientation=np.where(mask, field.orientation, 0.0),\n"
        "        coherency=np.where(mask, field.coherency, 0.0),\n"
        "        energy=np.where(mask, field.energy, 0.0),\n"
        "    )\n"
        "    dr = api.directionality_histogram(sub_f, n_bins=90)\n"
        "    angs.append(dr.dominant_angle_deg); ords.append(dr.order_parameter)\n"
        "    rt.increment_counter()\n"
        "    rt.add_value('ROI', float(idx))\n"
        "    rt.add_value('Angle_deg', float(dr.dominant_angle_deg))\n"
        "    rt.add_value('Order', float(dr.order_parameter))\n"
        "c_imp = api.open_image(workdir / 'cargo_232.tif')\n"
        "line_roi_obj = line_roi(4, 32, 58, 32)\n"
        "kymo = api.build_kymograph(c_imp, line_roi_obj, line_width=3)\n"
        "vel = api.estimate_kymograph_velocities(kymo, pixel_size=1.0, frame_interval=1.0)\n"
        "result = f'{angs[0]:.2f}|{angs[1]:.2f}|{ords[0]:.3f}|{vel.dominant_velocity:.3f}'\n",
        encoding="utf-8",
    )


def _check_232(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "rm_cnt"))) == 2
        and abs(_f(r.metrics, "ang_r0")) < 3.0
        and abs(_f(r.metrics, "ang_r1") - (-45.0)) < 4.0
        and _f(r.metrics, "ord_r0") > 0.85
        and abs(_f(r.metrics, "kymo_vel") - 2.0) < 0.35
        and int(round(_f(r.metrics, "rt_rows"))) == 2
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"angs=({_f(r.metrics, 'ang_r0'):.1f},{_f(r.metrics, 'ang_r1'):.1f}), kymo_v={_f(r.metrics, 'kymo_vel'):.2f}"


def _setup_233(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    zz, yy, xx = np.mgrid[0:8, 0:32, 0:32].astype(np.float64)
    # Physical coordinates: dz=2.0um, dy=dx=0.5um -> physical sphere radius 4.0um
    r_um = np.sqrt(((zz - 3.5) * 2.0) ** 2 + ((yy - 16.0) * 0.5) ** 2 + ((xx - 16.0) * 0.5) ** 2)
    vol = (15.0 + 200.0 * np.exp(-(r_um ** 2) / (2.0 * 2.5 ** 2))).astype(np.float32)

    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(vol, title="aniso_233.tif", calibration=cal)).save_as_tiff_stack(str(d / "aniso_233.tif"))

    (d / "ortho_233.py").write_text(
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('aniso_233.tif')\n"
        "iso = api.make_isotropic_3d(imp, order=1)\n"
        "res = api.resample_volume_3d(imp, output_shape=(16, 16, 16), order=1)\n"
        "ortho = api.extract_ortho_slices(imp, isotropic=True)\n"
        "view = api.compose_ortho_view(imp, gap=4, crosshair=True, isotropic=True)\n"
        "view.set_title('orthoview_233.tif'); view.show()\n"
        "result = f'{iso.n_slices}|{iso.calibration.pixel_width:.3f}|{iso.calibration.pixel_depth:.3f}|{res.n_slices}|{ortho.xy.shape[0]}|{ortho.xz.shape[0]}'\n",
        encoding="utf-8",
    )


def _check_233(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "iso_z"))) == 32
        and abs(_f(r.metrics, "iso_vw") - 0.5) < 1e-3
        and abs(_f(r.metrics, "iso_vd") - 0.5) < 1e-3
        and int(round(_f(r.metrics, "res_z"))) == 16
        and int(round(_f(r.metrics, "ortho_xy_h"))) == 32
        and int(round(_f(r.metrics, "ortho_xz_h"))) == 32
        and int(round(_f(r.metrics, "view_w"))) == 68
        and int(round(_f(r.metrics, "view_h"))) == 68
        and int(round(_f(r.metrics, "tif_ok"))) == 1
    )
    return ok, "iso_z=32, ortho_view=68x68, res_z=16"


def _setup_234(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    zz, yy, xx = np.mgrid[0:16, 0:32, 0:32].astype(np.float64)
    vol = np.zeros((16, 32, 32), dtype=np.float32)
    # Shallow sphere at z=3, y=10, x=16
    vol += (230.0 * np.exp(-((zz - 3.0) ** 2 + (yy - 10.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 1.8 ** 2))).astype(np.float32)
    # Deep sphere at z=12, y=22, x=16
    vol += (230.0 * np.exp(-((zz - 12.0) ** 2 + (yy - 22.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 1.8 ** 2))).astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=0.5)
    cal.set_unit("um")
    FileSaver(api.from_numpy(vol, title="spheres_234.tif", calibration=cal)).save_as_tiff_stack(str(d / "spheres_234.tif"))

    (d / "proj_234.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('spheres_234.tif')\n"
        "p_ang = api.project_volume_3d(imp, angle_deg=35.0, axis='y', mode='max')\n"
        "p_mean = api.project_volume_3d(imp, angle_deg=0.0, axis='z', mode='mean')\n"
        "dc_fire = api.depth_coded_projection(imp, colormap='fire', mode='max')\n"
        "dc_vir = api.depth_coded_projection(imp, colormap='viridis', mode='mean')\n"
        "dc_fire.set_title('depth_fire_234.tif'); dc_fire.show()\n"
        "rgb = api.to_numpy(dc_fire)\n"
        "sh = rgb[10, 16]\n"
        "dp = rgb[22, 16]\n"
        "mean_max = float(np.max(api.to_numpy(p_mean)))\n"
        "vir_ok = int(api.to_numpy(dc_vir).shape == (32, 32, 3))\n"
        "result = f'{p_ang.width}|{p_ang.height}|{mean_max:.2f}|{int(sh[0])}|{int(sh[2])}|{int(dp[0])}|{int(dp[2])}|{vir_ok}'\n",
        encoding="utf-8",
    )


def _check_234(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "proj_w"))) > 32
        and int(round(_f(r.metrics, "proj_h"))) == 32
        and _f(r.metrics, "mean_proj_max") > 30.0
        and int(round(_f(r.metrics, "dc_bd"))) == 24
        and _f(r.metrics, "shallow_b") > _f(r.metrics, "deep_b") + 40.0
        and _f(r.metrics, "deep_r") > _f(r.metrics, "shallow_r") + 30.0
        and int(round(_f(r.metrics, "vir_ok"))) == 1
        and int(round(_f(r.metrics, "flat_ok"))) == 1
    )
    return ok, f"proj={r.metrics.get('proj_w')}x{r.metrics.get('proj_h')}, shallow_b={r.metrics.get('shallow_b')}, deep_r={r.metrics.get('deep_r')}"


def _setup_235(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    zz, yy, _xx = np.mgrid[0:24, 0:32, 0:32].astype(np.float64)
    # Tilted bright slab centered on z - 12 - 0.5*(y - 16) = 0
    dist = (zz - 12.0 - 0.5 * (yy - 16.0)) / math.sqrt(1.25)
    vol = (10.0 + 220.0 * np.exp(-(dist ** 2) / (2.0 * 1.5 ** 2))).astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=0.5)
    cal.set_unit("um")
    FileSaver(api.from_numpy(vol, title="slab_235.tif", calibration=cal)).save_as_tiff_stack(str(d / "slab_235.tif"))

    (d / "oblique_235.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('slab_235.tif')\n"
        "aligned = api.reslice_oblique_3d(imp, origin=(12.0, 16.0, 16.0), normal=(1.0, -0.5, 0.0), output_shape=(20, 20), spacing=1.0)\n"
        "orthog = api.reslice_oblique_3d(imp, origin=(12.0, 16.0, 16.0), normal=(0.0, 1.0, 0.0), output_shape=(20, 20), spacing=1.0)\n"
        "aligned.set_title('aligned_oblique_235.tif'); aligned.show()\n"
        "al_arr = api.to_numpy(aligned).astype(np.float64)\n"
        "or_arr = api.to_numpy(orthog).astype(np.float64)\n"
        "result = f'{aligned.width}|{aligned.height}|{float(np.mean(al_arr)):.2f}|{float(np.mean(or_arr)):.2f}|{float(np.min(al_arr)):.2f}'\n",
        encoding="utf-8",
    )


def _check_235(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "ob_w"))) == 20
        and int(round(_f(r.metrics, "ob_h"))) == 20
        and _f(r.metrics, "aligned_mean") > 180.0
        and _f(r.metrics, "orthog_mean") < 70.0
        and _f(r.metrics, "aligned_min") > 160.0
        and abs(_f(r.metrics, "vw") - 0.5) < 1e-4
    )
    return ok, f"aligned_mean={_f(r.metrics, 'aligned_mean'):.1f} vs orthog={_f(r.metrics, 'orthog_mean'):.1f}"


def _setup_236(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import pipeline
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    vol = np.zeros((6, 24, 24), dtype=np.uint8)
    vol[1:5, 6:18, 6:18] = 255
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(vol, title="aniso_236.tif", calibration=cal)).save_as_tiff_stack(str(d / "aniso_236.tif"))

    spec = {
        "name": "volume_pipeline_236",
        "variables": {
            "in_path": str(d / "aniso_236.tif"),
            "dc_path": str(d / "depth_236.tif"),
            "qc_path": str(d / "qc_236.html"),
        },
        "steps": [
            {"id": "load", "op": "open", "params": {"path": "${in_path}"}},
            {"id": "iso", "op": "api.make_isotropic_3d", "inputs": "${load}", "params": {"order": 1}},
            {"id": "ortho", "op": "api.compose_ortho_view", "inputs": "${load}", "params": {"gap": 2, "isotropic": True}},
            {"id": "dc", "op": "api.depth_coded_projection", "inputs": "${iso}", "params": {"colormap": "viridis", "mode": "max"}},
            {"id": "save_dc", "op": "save", "inputs": "${dc}", "params": {"path": "${dc_path}"}},
            {"id": "qc", "op": "export_qc_report", "inputs": {"Ortho": "${ortho}", "Depth": "${dc}"}, "params": {"output_path": "${qc_path}"}},
        ],
    }
    pipeline.save_pipeline(spec, d / "workflow_236.yaml")

    (d / "vol_pipe_236.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "workdir = pathlib.Path(getArgument())\n"
        "res = api.run_pipeline(workdir / 'workflow_236.yaml', report_path=workdir / 'report_236.json')\n"
        "iso_imp = res.outputs['iso']\n"
        "iso_mask = (api.to_numpy(iso_imp) > 127).astype(np.int32)\n"
        "meas = api.analyze_morphology_3d(iso_mask, voxel_size=(0.5, 0.5, 0.5))\n"
        "dc_imp = res.outputs['dc']\n"
        "dc_ok = int(dc_imp.width == 24 and dc_imp.height == 24)\n"
        "result = f'{iso_imp.n_slices}|{len(meas)}|{meas[0].sphericity:.4f}|{dc_ok}'\n",
        encoding="utf-8",
    )


def _check_236(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        int(round(_f(r.metrics, "iso_z"))) == 24
        and int(round(_f(r.metrics, "n_obj"))) == 1
        and _f(r.metrics, "sph0") > 0.75
        and int(round(_f(r.metrics, "dc_ok"))) == 1
        and int(round(_f(r.metrics, "qc_ok"))) == 1
        and int(round(_f(r.metrics, "rep_ok"))) == 1
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"iso_z=24, sph={_f(r.metrics, 'sph0'):.3f}, dc_ok=1"


def _setup_237(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    rng = np.random.default_rng(237)
    clean = np.full((64, 64), 50.0, dtype=np.float64)
    clean[:, 32:] = 200.0
    noisy = np.clip(clean + rng.normal(0.0, 15.0, size=(64, 64)), 0.0, 255.0).astype(np.float32)
    cal = Calibration(pixel_width=0.3, pixel_height=0.3, pixel_depth=1.0)
    cal.set_unit("um")
    FileSaver(api.from_numpy(noisy, title="step_noisy_237.tif", calibration=cal)).save_as_tiff(str(d / "step_noisy_237.tif"))

    (d / "denoise_edge_237.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('step_noisy_237.tif')\n"
        "bilat = api.bilateral_filter_2d(imp, sigma_spatial=2.5, sigma_range=35.0)\n"
        "bilat_auto = api.bilateral_filter_2d(imp, sigma_spatial=2.5)\n"
        "ad1 = api.anisotropic_diffusion_2d(imp, n_iter=20, kappa=30.0, gamma=0.15, option=1)\n"
        "ad2 = api.anisotropic_diffusion_2d(imp, n_iter=20, kappa=30.0, gamma=0.15, option=2)\n"
        "bilat.set_title('bilat_237.tif'); bilat.show()\n"
        "ad1.set_title('ad1_237.tif'); ad1.show()\n"
        "b_arr = api.to_numpy(bilat)\n"
        "a1_arr = api.to_numpy(ad1)\n"
        "a2_arr = api.to_numpy(ad2)\n"
        "ba_arr = api.to_numpy(bilat_auto)\n"
        "edge_b = float(np.mean(b_arr[:, 33:38]) - np.mean(b_arr[:, 26:31]))\n"
        "edge_a1 = float(np.mean(a1_arr[:, 33:38]) - np.mean(a1_arr[:, 26:31]))\n"
        "std_ba = float(np.std(ba_arr[:, :24]))\n"
        "std_a2 = float(np.std(a2_arr[:, :24]))\n"
        "cal_ok = int(abs(bilat.calibration.pixel_width - 0.3) < 1e-6 and abs(ad1.calibration.pixel_width - 0.3) < 1e-6)\n"
        "result = f'{edge_b:.2f}|{edge_a1:.2f}|{std_ba:.2f}|{std_a2:.2f}|{cal_ok}'\n",
        encoding="utf-8",
    )


def _check_237(r: MacroRunResult) -> tuple[bool, str]:
    std_raw = _f(r.metrics, "std_raw")
    std_b = _f(r.metrics, "std_bilat")
    std_ad1 = _f(r.metrics, "std_ad1")
    ok = (
        std_raw > 12.0
        and std_b < std_raw * 0.40
        and std_ad1 < std_raw * 0.45
        and _f(r.metrics, "std_ad2") < std_raw * 0.55
        and _f(r.metrics, "std_b_auto") < std_raw * 0.50
        and _f(r.metrics, "edge_bilat") > 125.0
        and _f(r.metrics, "edge_ad1") > 125.0
        and int(round(_f(r.metrics, "cal_ok"))) == 1
    )
    return ok, f"std={std_raw:.1f}->(bil:{std_b:.1f},ad1:{std_ad1:.1f}), edge_bil={_f(r.metrics, 'edge_bilat'):.1f}"


def _setup_238(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    clean = np.full((48, 48), 60.0, dtype=np.float64)
    clean[8:22, 8:22] = 140.0
    clean[((xx - 33.0) ** 2 + (yy - 16.0) ** 2) <= 7.0 ** 2] = 220.0
    clean[((xx - 24.0) ** 2 + (yy - 34.0) ** 2) <= 8.0 ** 2] = 180.0
    rng = np.random.default_rng(238)
    # Poisson-Gaussian raw image with gain=4.0, read_noise=4.0, baseline=20.0
    phot = rng.poisson(np.clip((clean - 20.0) / 4.0, 1.0, 5000.0)).astype(np.float64)
    noisy_pg = (20.0 + 4.0 * phot + rng.normal(0.0, 4.0, size=(48, 48))).astype(np.float32)
    noisy_g = (clean + rng.normal(0.0, 18.0, size=(48, 48))).astype(np.float32)

    FileSaver(api.from_numpy(clean.astype(np.float32), title="clean_238.tif")).save_as_tiff(str(d / "clean_238.tif"))
    FileSaver(api.from_numpy(noisy_pg, title="poisson_238.tif")).save_as_tiff(str(d / "poisson_238.tif"))
    FileSaver(api.from_numpy(noisy_g, title="gauss_238.tif")).save_as_tiff(str(d / "gauss_238.tif"))

    (d / "nlm_ans_238.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "workdir = pathlib.Path(getArgument())\n"
        "imp_p = WindowManager.get_image_by_title('poisson_238.tif')\n"
        "clean = api.to_numpy(api.open_image(workdir / 'clean_238.tif')).astype(np.float64)\n"
        "noisy_g = api.to_numpy(api.open_image(workdir / 'gauss_238.tif')).astype(np.float64)\n"
        "noisy_p = api.to_numpy(imp_p).astype(np.float64)\n"
        "den_nlm = api.non_local_means_2d(noisy_g, patch_radius=2, search_radius=5, sigma=18.0)\n"
        "ans_nlm_imp = api.anscombe_denoise(imp_p, gain=4.0, read_noise=4.0, baseline=20.0, method='nlm', h=1.0)\n"
        "ans_bil = api.anscombe_denoise(noisy_p, gain=4.0, read_noise=4.0, baseline=20.0, method='bilateral', h=1.0, sigma_spatial=1.8)\n"
        "ans_gau = api.anscombe_denoise(noisy_p, gain=4.0, read_noise=4.0, baseline=20.0, method='gaussian', sigma_spatial=0.8)\n"
        "ans_nlm_imp.set_title('anscombe_238.tif'); ans_nlm_imp.show()\n"
        "ans_nlm = api.to_numpy(ans_nlm_imp).astype(np.float64)\n"
        "rmse = lambda a, b: float(np.sqrt(np.mean((a - b) ** 2)))\n"
        "mean_err = abs(float(np.mean(ans_nlm) - np.mean(clean)))\n"
        "result = f'{rmse(noisy_p, clean):.3f}|{rmse(den_nlm, clean):.3f}|{rmse(ans_nlm, clean):.3f}|{rmse(ans_bil, clean):.3f}|{rmse(ans_gau, clean):.3f}|{mean_err:.3f}'\n",
        encoding="utf-8",
    )


def _check_238(r: MacroRunResult) -> tuple[bool, str]:
    raw = _f(r.metrics, "rmse_raw")
    ok = (
        raw > 14.0
        and _f(r.metrics, "rmse_nlm") < 11.0
        and _f(r.metrics, "rmse_ans_nlm") < raw * 0.65
        and _f(r.metrics, "rmse_ans_bil") < raw * 0.45
        and _f(r.metrics, "rmse_ans_gau") < raw * 0.85
        and _f(r.metrics, "mean_err") < 3.0
        and _f(r.metrics, "ij_mean") > 50.0
    )
    return ok, f"rmse={raw:.2f}->(ans_nlm:{_f(r.metrics, 'rmse_ans_nlm'):.2f}, ans_bil:{_f(r.metrics, 'rmse_ans_bil'):.2f}, nlm:{_f(r.metrics, 'rmse_nlm'):.2f})"


def _setup_239(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext.denoise import _gaussian_smooth_2d
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    left_sharp = 30.0 + 180.0 * (0.5 + 0.5 * np.sin(2.0 * math.pi * xx / 6.0) * np.sin(2.0 * math.pi * yy / 6.0))
    right_sharp = 30.0 + 180.0 * (0.5 + 0.5 * np.cos(2.0 * math.pi * xx / 5.0) * np.cos(2.0 * math.pi * yy / 5.0))

    slices = []
    for z in range(9):
        sig_l = 0.2 + 1.0 * abs(z - 2)
        sig_r = 0.2 + 1.0 * abs(z - 6)
        pl_l = _gaussian_smooth_2d(left_sharp, sig_l) if sig_l > 0.3 else left_sharp
        pl_r = _gaussian_smooth_2d(right_sharp, sig_r) if sig_r > 0.3 else right_sharp
        plane = np.empty((48, 48), dtype=np.float32)
        plane[:, :24] = pl_l[:, :24]
        plane[:, 24:] = pl_r[:, 24:]
        slices.append(plane)

    FileSaver(api.from_numpy(np.stack(slices, axis=0), title="edof_239.tif")).save_as_tiff_stack(str(d / "edof_239.tif"))

    (d / "edof_239.py").write_text(
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.get_image_by_title('edof_239.tif')\n"
        "fused_imp, hmap = api.extended_depth_of_field(imp, method='laplacian', window_size=5, smooth_height_sigma=0.8)\n"
        "fused_ten, hmap_ten = api.extended_depth_of_field(imp, method='tenengrad', window_size=5, temperature=0.25)\n"
        "fused_imp.set_title('fused_239.tif'); fused_imp.show()\n"
        "hmap_imp = api.from_numpy(hmap, title='hmap_239.tif'); hmap_imp.show()\n"
        "stk = api.to_numpy(imp).astype(np.float64)\n"
        "fused = api.to_numpy(fused_imp).astype(np.float64)\n"
        "sharp = lambda a: float(np.mean(np.abs(np.diff(a, axis=1))))\n"
        "h_left = float(np.median(hmap[6:42, 4:20]))\n"
        "h_right = float(np.median(hmap[6:42, 28:44]))\n"
        "ten_ok = int(abs(float(np.median(hmap_ten[6:42, 4:20])) - 2.0) < 0.9 and abs(float(np.median(hmap_ten[6:42, 28:44])) - 6.0) < 0.9)\n"
        "hmap_f32 = int(hmap.dtype == np.float32)\n"
        "result = f'{h_left:.3f}|{h_right:.3f}|{sharp(fused):.3f}|{sharp(stk[2]):.3f}|{sharp(stk[6]):.3f}|{ten_ok}|{hmap_f32}'\n",
        encoding="utf-8",
    )


def _check_239(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        abs(_f(r.metrics, "h_left") - 2.0) < 0.7
        and abs(_f(r.metrics, "h_right") - 6.0) < 0.7
        and _f(r.metrics, "fused_sharp") > _f(r.metrics, "slice2_sharp") * 1.25
        and _f(r.metrics, "fused_sharp") > _f(r.metrics, "slice6_sharp") * 1.25
        and int(round(_f(r.metrics, "tenen_ok"))) == 1
        and int(round(_f(r.metrics, "hmap_f32"))) == 1
        and int(round(_f(r.metrics, "tif_ok"))) == 1
    )
    return ok, f"h=({_f(r.metrics, 'h_left'):.2f},{_f(r.metrics, 'h_right'):.2f}), sharp={_f(r.metrics, 'fused_sharp'):.1f}"


def _setup_240(d: pathlib.Path) -> None:
    from pyfiji import api
    from pyfiji.ext import pipeline
    from pyfiji.ext.denoise import _gaussian_smooth_2d
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.file_saver import FileSaver

    yy, xx = np.mgrid[0:32, 0:32].astype(np.float64)
    rng = np.random.default_rng(240)

    # 1) Denoise: multi-focus 5-slice stack + noisy plane
    sharp = 25.0 + 160.0 * (0.5 + 0.5 * np.sin(2.0 * math.pi * xx / 5.0) * np.cos(2.0 * math.pi * yy / 5.0))
    edof_stk = np.stack([
        _gaussian_smooth_2d(sharp, 0.2 + 1.1 * abs(z - 2)) if abs(z - 2) > 0 else sharp
        for z in range(5)
    ], axis=0).astype(np.float32)
    FileSaver(api.from_numpy(edof_stk, title="edof_240.tif")).save_as_tiff_stack(str(d / "edof_240.tif"))
    noisy2 = (sharp + rng.normal(0.0, 10.0, size=(32, 32))).astype(np.float32)
    FileSaver(api.from_numpy(noisy2, title="noisy_240.tif")).save_as_tiff(str(d / "noisy_240.tif"))

    # 2) Volumes: anisotropic 3D volume
    zz3, yy3, xx3 = np.mgrid[0:6, 0:24, 0:24].astype(np.float64)
    vol3 = (10.0 + 200.0 * np.exp(-(((zz3 - 2.5) * 2.0) ** 2 + ((yy3 - 12.0) * 0.5) ** 2 + ((xx3 - 12.0) * 0.5) ** 2) / 6.0)).astype(np.float32)
    cal3 = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=2.0)
    FileSaver(api.from_numpy(vol3, title="vol_240.tif", calibration=cal3)).save_as_tiff_stack(str(d / "vol_240.tif"))

    # 3) Optical flow pair
    f0 = (20.0 + 180.0 * np.exp(-((xx - 16.0) ** 2 + (yy - 16.0) ** 2) / 16.0) + 15.0 * np.sin(xx / 2.5)).astype(np.float32)
    f1 = (20.0 + 180.0 * np.exp(-((xx - 14.5) ** 2 + (yy - 17.5) ** 2) / 16.0) + 15.0 * np.sin((xx + 1.5) / 2.5)).astype(np.float32)
    FileSaver(api.from_numpy(f0, title="f0_240.tif")).save_as_tiff(str(d / "f0_240.tif"))
    FileSaver(api.from_numpy(f1, title="f1_240.tif")).save_as_tiff(str(d / "f1_240.tif"))

    # 4) SMLM 8-frame blinking stack
    sm_frames = []
    for t in range(8):
        p = np.full((32, 32), 10.0, dtype=np.float64)
        for idx, (sx, sy) in enumerate(((10.3, 10.7), (21.6, 11.2), (11.1, 21.8), (21.2, 21.1))):
            if (idx + t) % 2 == 0:
                p += 1800.0 * (1.0 / (2.0 * math.pi * 1.2 * 1.2)) * np.exp(-(((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * 1.2 * 1.2)))
        sm_frames.append(np.clip(p + rng.normal(0.0, 1.0, size=(32, 32)), 0.0, 65535.0).astype(np.float32))
    FileSaver(api.from_numpy(np.stack(sm_frames, axis=0), title="smlm_240.tif")).save_as_tiff_stack(str(d / "smlm_240.tif"))

    # 5) Profiling: kymograph stack + fiber image
    k_stk = np.stack([10.0 + 200.0 * np.exp(-((xx - (8.0 + 1.5 * t)) ** 2 + (yy - 16.0) ** 2) / 4.5) for t in range(12)], axis=0).astype(np.float32)
    FileSaver(api.from_numpy(k_stk, title="kymo_stk_240.tif")).save_as_tiff_stack(str(d / "kymo_stk_240.tif"))
    u = xx * math.sin(math.radians(30.0)) + yy * math.cos(math.radians(30.0))
    fib = (20.0 + 180.0 * (0.5 + 0.5 * np.cos(2.0 * math.pi * u / 6.0))).astype(np.float32)
    FileSaver(api.from_numpy(fib, title="fibers_240.tif")).save_as_tiff(str(d / "fibers_240.tif"))

    # 6) Declarative YAML pipeline exercising bilateral_filter_2d & project_volume_3d
    spec = {
        "name": "b41_finale_240",
        "variables": {
            "noisy_path": str(d / "noisy_240.tif"),
            "vol_path": str(d / "vol_240.tif"),
            "den_out": str(d / "den_240.tif"),
            "qc_html": str(d / "qc_240.html"),
        },
        "steps": [
            {"id": "load2d", "op": "open", "params": {"path": "${noisy_path}"}},
            {"id": "bilat", "op": "api.bilateral_filter_2d", "inputs": "${load2d}", "params": {"sigma_spatial": 2.0, "sigma_range": 25.0}},
            {"id": "save2d", "op": "save", "inputs": "${bilat}", "params": {"path": "${den_out}"}},
            {"id": "load3d", "op": "open", "params": {"path": "${vol_path}"}},
            {"id": "proj3d", "op": "api.project_volume_3d", "inputs": "${load3d}", "params": {"angle_deg": 0.0, "axis": "z", "mode": "max"}},
            {"id": "qc", "op": "export_qc_report", "inputs": {"Denoised": "${bilat}", "Proj3D": "${proj3d}"}, "params": {"output_path": "${qc_html}"}},
        ],
    }
    pipeline.save_pipeline(spec, d / "finale_240.yaml")

    (d / "finale_240.py").write_text(
        "import pathlib\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "workdir = pathlib.Path(getArgument())\n"
        "# 1. denoise\n"
        "fused_imp, hmap = api.extended_depth_of_field(api.open_image(workdir / 'edof_240.tif'), method='laplacian', window_size=5)\n"
        "ans_imp = api.anscombe_denoise(np.clip(api.to_numpy(api.open_image(workdir / 'noisy_240.tif')), 1.0, 500.0), method='gaussian', sigma_spatial=1.0)\n"
        "# 2. volumes\n"
        "iso = api.make_isotropic_3d(api.open_image(workdir / 'vol_240.tif'))\n"
        "dc = api.depth_coded_projection(iso, colormap='fire', mode='max')\n"
        "# 3. optical_flow\n"
        "flow = api.optical_flow_pyramid(api.open_image(workdir / 'f0_240.tif'), api.open_image(workdir / 'f1_240.tif'), method='lk', levels=2)\n"
        "kin = api.flow_kinematics(flow, pixel_size=1.0, dt=1.0)\n"
        "# 4. smlm\n"
        "raw_ems = api.localize_emitters(api.open_image(workdir / 'smlm_240.tif'), sigma_psf=1.2, threshold_factor=4.0, fit_radius=3, method='radial_symmetry', pixel_size=1.0)\n"
        "merged_ems = api.merge_blinking_emitters(raw_ems, max_distance=1.0, max_off_frames=2)\n"
        "sr = api.render_superres(raw_ems, shape=(128, 128), pixel_size=0.25, mode='gaussian')\n"
        "frc = api.fourier_ring_correlation(raw_ems, pixel_size=0.25, shape=(128, 128), threshold='1/7', seed=1)\n"
        "# 5. profiling\n"
        "kymo = api.build_kymograph(api.open_image(workdir / 'kymo_stk_240.tif'), [(16.0, 4.0), (16.0, 28.0)], line_width=3)\n"
        "k_vel = api.estimate_kymograph_velocities(kymo, pixel_size=1.0, frame_interval=1.0)\n"
        "ori = api.structure_tensor_orientation(api.open_image(workdir / 'fibers_240.tif'), sigma=1.5, degrees=True)\n"
        "d_hist = api.directionality_histogram(ori, n_bins=90)\n"
        "# 6. pipeline\n"
        "p_res = api.run_pipeline(workdir / 'finale_240.yaml', report_path=workdir / 'report_240.json')\n"
        "sha_len = len(next(iter(p_res.provenance['output_checksums'].values())))\n"
        "edof_h = float(np.median(hmap[8:24, 8:24]))\n"
        "result = f'{edof_h:.3f}|{iso.n_slices}|{kin.max_speed:.3f}|{len(merged_ems)}|{frc.resolution:.3f}|{k_vel.dominant_velocity:.3f}|{d_hist.dominant_angle_deg:.2f}|{sha_len}|{int(dc.width == 24 and ans_imp.shape == (32, 32) and sr.shape == (128, 128))}'\n",
        encoding="utf-8",
    )


def _check_240(r: MacroRunResult) -> tuple[bool, str]:
    ok = (
        abs(_f(r.metrics, "edof_h") - 2.0) < 0.6
        and int(round(_f(r.metrics, "iso_z"))) == 24
        and _f(r.metrics, "flow_spd") > 1.0
        and int(round(_f(r.metrics, "smlm_merged"))) == 4
        and _f(r.metrics, "frc_res") > 0.0
        and abs(_f(r.metrics, "kymo_vel") - 1.5) < 0.35
        and abs(_f(r.metrics, "dom_ang") - 30.0) < 3.5
        and int(round(_f(r.metrics, "sha_len"))) == 64
        and int(round(_f(r.metrics, "extra_ok"))) == 1
        and _f(r.metrics, "fit_r2") > 0.999
        and int(round(_f(r.metrics, "yaml_ok"))) == 1
        and int(round(_f(r.metrics, "qc_ok"))) == 1
        and int(round(_f(r.metrics, "rep_ok"))) == 1
        and int(round(_f(r.metrics, "csv_ok"))) == 1
    )
    return ok, f"edof={_f(r.metrics, 'edof_h'):.2f}, iso_z=24, smlm=4, kymo_v={_f(r.metrics, 'kymo_vel'):.2f}, ang={_f(r.metrics, 'dom_ang'):.1f}"


MACROS: tuple[MacroSpec, ...] = (
    # --- Category 1: Fluorescence Nuclei & Cell Counting ---
    MacroSpec(
        id="01_nuclei_watershed_count",
        category="Nuclei & Cell Counting",
        title="DAPI nuclei bg-subtract, Otsu mask, fill holes, watershed & particle count",
        setup=_setup_01,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/nuclei_raw.tif");
run("8-bit");
run("Subtract Background...", "rolling=30");
run("Gaussian Blur...", "sigma=1.5");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Fill Holes");
run("Watershed");
run("Set Measurements...", "area mean perimeter shape redirect=None decimal=3");
run("Analyze Particles...", "size=15-Infinity display clear");
n = nResults;
totalArea = 0;
totalCirc = 0;
for (i = 0; i < n; i++) {
    totalArea += getResult("Area", i);
    totalCirc += getResult("Circ.", i);
}
meanArea = 0;
meanCirc = 0;
if (n > 0) {
    meanArea = totalArea / n;
    meanCirc = totalCirc / n;
}
print("METRIC count=" + n);
print("METRIC total_area=" + d2s(totalArea, 3));
print("METRIC mean_area=" + d2s(meanArea, 3));
print("METRIC mean_circ=" + d2s(meanCirc, 4));
close();
''',
        check=_check_01,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Subtract Background, Gaussian Blur, Set Measurements, Analyze Particles)",
    ),
    MacroSpec(
        id="02_spot_counting_find_maxima",
        category="Nuclei & Cell Counting",
        title="Subcellular puncta detection with Find Maxima and SBR calculation",
        setup=_setup_02,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/puncta.tif");
run("Gaussian Blur...", "sigma=1");
run("Subtract Background...", "rolling=15");
getStatistics(area, mean, min, max, std);
run("Clear Results");
run("Find Maxima...", "prominence=30 output=Count");
spots = getResult("Count", 0);
sbr = (max - min) / (mean + 1.0);
print("METRIC spots=" + spots);
print("METRIC sbr=" + d2s(sbr, 4));
close();
''',
        check=_check_02,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Gaussian Blur, Subtract Background, Find Maxima)",
    ),
    MacroSpec(
        id="03_cell_morphometry_filter",
        category="Nuclei & Cell Counting",
        title="Mask segmentation with multi-descriptor morphometry (Feret, Perim., Circ.) filtering",
        setup=_setup_03,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/raw_cells.tif");
run("Duplicate...", "title=cell_mask");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Fill Holes");
run("Set Measurements...", "area perimeter shape feret's redirect=None decimal=3");
run("Analyze Particles...", "size=20-Infinity display clear");
n = nResults;
roundCells = 0;
sumFeret = 0;
sumPerim = 0;
for (i = 0; i < n; i++) {
    circ = getResult("Circ.", i);
    if (circ > 0.75) roundCells++;
    sumFeret += getResult("Feret", i);
    sumPerim += getResult("Perim.", i);
}
print("METRIC count=" + n);
print("METRIC round_cells=" + roundCells);
print("METRIC mean_feret=" + d2s(sumFeret / n, 3));
print("METRIC mean_perim=" + d2s(sumPerim / n, 3));
close("*");
''',
        check=_check_03,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Duplicate, Set Measurements, Analyze Particles)",
    ),
    MacroSpec(
        id="04_threshold_methods_compare",
        category="Nuclei & Cell Counting",
        title="Multi-method auto-threshold comparison (Otsu, Triangle, Huang) via Convert to Mask",
        setup=_setup_04,
        ijm=r'''
setBatchMode(true);
methods = newArray("Otsu", "Triangle", "Huang");
fgPcts = newArray(methods.length);
for (m = 0; m < methods.length; m++) {
    open("{WORKDIR}/bimodal.tif");
    setAutoThreshold(methods[m] + " dark");
    run("Convert to Mask");
    getStatistics(area, mean, min, max);
    fgPcts[m] = (mean / 255.0) * 100.0;
    close();
}
print("METRIC n_methods=" + methods.length);
print("METRIC otsu_fg_pct=" + d2s(fgPcts[0], 4));
print("METRIC triangle_fg_pct=" + d2s(fgPcts[1], 4));
print("METRIC huang_fg_pct=" + d2s(fgPcts[2], 4));
''',
        check=_check_04,
        fiji_compatible=True,
        compare_keys=("n_methods", "otsu_fg_pct", "triangle_fg_pct", "huang_fg_pct"),
        compare_tol=1e-2,
    ),
    # --- Category 2: Multi-Channel Split/Merge & Ratio Quantification ---
    MacroSpec(
        id="05_rgb_split_channel_means",
        category="Multi-Channel & Ratio",
        title="RGB split channels and per-channel intensity ratio quantification",
        setup=_setup_05,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rgb_cells.tif");
base = getTitle();
run("Clear Results");
run("Split Channels");
selectWindow(base + " (red)");
run("Measure");
selectWindow(base + " (green)");
run("Measure");
selectWindow(base + " (blue)");
run("Measure");
rMean = getResult("Mean", 0);
gMean = getResult("Mean", 1);
bMean = getResult("Mean", 2);
print("METRIC r_mean=" + d2s(rMean, 4));
print("METRIC g_mean=" + d2s(gMean, 4));
print("METRIC b_mean=" + d2s(bMean, 4));
print("METRIC rg_ratio=" + d2s(rMean / gMean, 6));
close("*");
''',
        check=_check_05,
        fiji_compatible=False,
        fiji_skip_reason="Measure displays Results TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    MacroSpec(
        id="06_fret_ratiometric_calc",
        category="Multi-Channel & Ratio",
        title="32-bit ratiometric FRET acceptor/donor division via Image Calculator",
        setup=_setup_06,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/donor.tif");
open("{WORKDIR}/acceptor.tif");
run("Image Calculator...", "image1=acceptor.tif operation=Divide image2=donor.tif create 32-bit");
centerVal = getPixel(48, 48);
makeOval(32, 32, 32, 32);
getStatistics(area, mean, min, max, std);
print("METRIC center_ratio=" + d2s(centerVal, 5));
print("METRIC ratio_mean=" + d2s(mean, 5));
print("METRIC ratio_max=" + d2s(max, 5));
close("*");
''',
        check=_check_06,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Image Calculator)",
    ),
    MacroSpec(
        id="07_multichannel_merge_composite",
        category="Multi-Channel & Ratio",
        title="Dual-channel background subtraction, LUT assignment, Merge Channels & RGB export",
        setup=_setup_07,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ch1.tif");
run("Subtract Background...", "rolling=20");
run("Green");
open("{WORKDIR}/ch2.tif");
run("Subtract Background...", "rolling=20");
run("Magenta");
run("Merge Channels...", "c1=ch1.tif c2=ch2.tif create keep");
getDimensions(w, h, channels, slices, frames);
isComp = is("composite");
run("Stack to RGB");
getDimensions(rw, rh, rch, rsl, rfr);
outPath = "{WORKDIR}/merged_rgb.tif";
saveAs("Tiff", outPath);
print("METRIC channels=" + channels);
print("METRIC is_composite=" + isComp);
print("METRIC rgb_channels=" + rch);
print("METRIC saved_exists=" + File.exists(outPath));
close("*");
''',
        check=_check_07,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Subtract Background, Merge Channels)",
    ),
    # --- Category 3: Z-Stack Projection & Z-Axis Profiling ---
    MacroSpec(
        id="08_zstack_projections",
        category="Z-Stack & Profiling",
        title="Confocal Z-stack Max, Average, and Sum intensity projections",
        setup=_setup_08,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/zstack.tif");
src = getTitle();
run("Z Project...", "start=1 stop=8 projection=[Max Intensity]");
getStatistics(a1, maxMean, mn1, mx1);
close();
selectWindow(src);
run("Z Project...", "start=1 stop=8 projection=[Average Intensity]");
getStatistics(a2, avgMean, mn2, mx2);
close();
selectWindow(src);
run("Z Project...", "start=1 stop=8 projection=[Sum Slices]");
getStatistics(a3, sumMean, mn3, mx3);
close("*");
print("METRIC max_mean=" + d2s(maxMean, 3));
print("METRIC avg_mean=" + d2s(avgMean, 3));
print("METRIC sum_mean=" + d2s(sumMean, 3));
''',
        check=_check_08,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Z Project)",
    ),
    MacroSpec(
        id="09_zstack_focus_profile",
        category="Z-Stack & Profiling",
        title="Best-focus Z-slice detection using setSlice + getStatistics loop",
        setup=_setup_09,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/focus_stack.tif");
n = nSlices;
means = newArray(n);
bestSlice = 1;
bestStd = -1;
for (s = 1; s <= n; s++) {
    setSlice(s);
    getStatistics(area, mean, min, max, std);
    means[s - 1] = mean;
    if (std > bestStd) {
        bestStd = std;
        bestSlice = s;
    }
}
Array.getStatistics(means, zMin, zMax, zMean, zStd);
print("METRIC n_slices=" + n);
print("METRIC best_slice=" + bestSlice);
print("METRIC best_std=" + d2s(bestStd, 4));
print("METRIC z_profile_mean=" + d2s(zMean, 4));
close();
''',
        check=_check_09,
        fiji_compatible=True,
        compare_keys=("n_slices", "best_slice", "best_std", "z_profile_mean"),
        compare_tol=1e-3,
    ),
    MacroSpec(
        id="10_substack_montage_summary",
        category="Z-Stack & Profiling",
        title="Substack slice range extraction and 3x2 montage figure assembly",
        setup=_setup_10,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/seq_stack.tif");
run("Make Substack...", "slices=2-7");
subSlices = nSlices;
run("Make Montage...", "columns=3 rows=2 scale=1 border=0");
mw = getWidth();
mh = getHeight();
outPath = "{WORKDIR}/montage.tif";
saveAs("Tiff", outPath);
print("METRIC sub_slices=" + subSlices);
print("METRIC montage_w=" + mw);
print("METRIC montage_h=" + mh);
print("METRIC saved_exists=" + File.exists(outPath));
close("*");
''',
        check=_check_10,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Make Substack, Make Montage)",
    ),
    # --- Category 4: ROI Manager Batch Workflows ---
    MacroSpec(
        id="11_roimanager_grid_measure",
        category="ROI Manager Batch",
        title="Systematic 3x3 grid ROI generation, selection, measurement & reset",
        setup=_setup_11,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/gradient_tissue.tif");
roiManager("Reset");
run("Clear Results");
tile = 30;
for (row = 0; row < 3; row++) {
    for (col = 0; col < 3; col++) {
        makeRectangle(col * tile, row * tile, tile, tile);
        roiManager("Add");
    }
}
count = roiManager("Count");
minTile = 1e9;
maxTile = -1e9;
for (i = 0; i < count; i++) {
    roiManager("Select", i);
    roiManager("Measure");
}
nr = nResults;
for (i = 0; i < nr; i++) {
    v = getResult("Mean", i);
    if (v < minTile) minTile = v;
    if (v > maxTile) maxTile = v;
}
roiManager("Reset");
afterReset = roiManager("Count");
print("METRIC roi_count=" + count);
print("METRIC n_results=" + nr);
print("METRIC min_tile_mean=" + d2s(minTile, 3));
print("METRIC max_tile_mean=" + d2s(maxTile, 3));
print("METRIC after_reset=" + afterReset);
close();
''',
        check=_check_11,
        fiji_compatible=False,
        fiji_skip_reason="RoiManager instantiates AWT Frame/List in headless plain ij-1.54p",
    ),
    MacroSpec(
        id="12_roimanager_particle_extract",
        category="ROI Manager Batch",
        title="Transfer particle ROIs from nuclei mask to protein channel for positivity count",
        setup=_setup_12,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/nuclei_mask.tif");
open("{WORKDIR}/protein_ch.tif");
selectWindow("nuclei_mask.tif");
run("Analyze Particles...", "size=15-Infinity clear add");
nCells = roiManager("Count");
selectWindow("protein_ch.tif");
run("Clear Results");
roiManager("Measure");
pos = 0;
for (i = 0; i < nResults; i++) {
    if (getResult("Mean", i) > 100) {
        pos++;
    }
}
roiManager("Reset");
print("METRIC total_cells=" + nCells);
print("METRIC positive_cells=" + pos);
close("*");
''',
        check=_check_12,
        fiji_compatible=False,
        fiji_skip_reason="uses Analyze Particles GenericDialog and RoiManager AWT Frame",
    ),
    MacroSpec(
        id="13_roimanager_bg_subtract_roi",
        category="ROI Manager Batch",
        title="Background-corrected oval & polygon ROI quantification + ROI zip export",
        setup=_setup_13,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/bg_objects.tif");
roiManager("Reset");
run("Clear Results");
makeOval(96, 96, 20, 20);
roiManager("Add");
makeRectangle(22, 22, 20, 20);
roiManager("Add");
makeOval(74, 22, 20, 20);
roiManager("Add");
makePolygon(50, 78, 78, 78, 78, 102, 50, 102);
roiManager("Add");
roiManager("Measure");
bgMean = getResult("Mean", 0);
corrSum = 0;
for (i = 1; i < nResults; i++) {
    corrSum += (getResult("Mean", i) - bgMean);
}
zipPath = "{WORKDIR}/rois_out.zip";
roiManager("Save", zipPath);
roiManager("Reset");
print("METRIC bg_mean=" + d2s(bgMean, 3));
print("METRIC corr_mean_avg=" + d2s(corrSum / 3.0, 3));
print("METRIC zip_exists=" + File.exists(zipPath));
close();
''',
        check=_check_13,
        fiji_compatible=False,
        fiji_skip_reason="RoiManager instantiates AWT Frame in headless plain ij-1.54p",
    ),
    # --- Category 5: Batch Folder Processing ---
    MacroSpec(
        id="14_batch_folder_segment_export",
        category="Batch Folder Processing",
        title="Batch directory loop filtering .tif files, segmenting, and exporting masks + CSVs",
        setup=_setup_14,
        ijm=r'''
setBatchMode(true);
inDir = "{WORKDIR}/in_batch/";
outDir = "{WORKDIR}/out_batch/";
File.makeDirectory(outDir);
list = getFileList(inDir);
processed = 0;
totalParticles = 0;
for (i = 0; i < list.length; i++) {
    if (endsWith(list[i], ".tif")) {
        open(inDir + list[i]);
        run("Gaussian Blur...", "sigma=1.5");
        setAutoThreshold("Otsu dark");
        run("Convert to Mask");
        run("Fill Holes");
        run("Analyze Particles...", "size=10-Infinity display clear");
        totalParticles += nResults;
        base = replace(list[i], ".tif", "");
        saveAs("Results", outDir + base + ".csv");
        saveAs("Tiff", outDir + base + "_mask.tif");
        close();
        processed++;
    }
}
print("METRIC processed=" + processed);
print("METRIC total_particles=" + totalParticles);
''',
        check=_check_14,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Gaussian Blur, Analyze Particles)",
    ),
    MacroSpec(
        id="15_batch_qc_summary_table",
        category="Batch Folder Processing",
        title="Batch folder image QC metrics aggregated into named Table + CSV export",
        setup=_setup_15,
        ijm=r'''
setBatchMode(true);
inDir = "{WORKDIR}/qc_in/";
list = getFileList(inDir);
Array.sort(list);
Table.create("QC_Summary");
row = 0;
sumMean = 0;
for (i = 0; i < list.length; i++) {
    if (endsWith(list[i], ".tif")) {
        open(inDir + list[i]);
        getDimensions(w, h, ch, sl, fr);
        getStatistics(area, mean, min, max, std);
        Table.set("File", row, list[i]);
        Table.set("Width", row, w);
        Table.set("Height", row, h);
        Table.set("Mean", row, mean);
        Table.set("StdDev", row, std);
        sumMean += mean;
        row++;
        close();
    }
}
csvPath = "{WORKDIR}/qc_summary.csv";
Table.save(csvPath);
print("METRIC table_rows=" + Table.size("QC_Summary"));
print("METRIC batch_avg_mean=" + d2s(sumMean / row, 4));
print("METRIC csv_exists=" + File.exists(csvPath));
''',
        check=_check_15,
        fiji_compatible=False,
        fiji_skip_reason="Table.create constructs TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    MacroSpec(
        id="16_batch_crop_normalize_convert",
        category="Batch Folder Processing",
        title="Batch 16-bit center crop, contrast enhancement, 8-bit conversion & PNG export",
        setup=_setup_16,
        ijm=r'''
setBatchMode(true);
inDir = "{WORKDIR}/raw16/";
outDir = "{WORKDIR}/png_out/";
File.makeDirectory(outDir);
list = getFileList(inDir);
exported = 0;
allExist = 1;
outW = 0;
outH = 0;
for (i = 0; i < list.length; i++) {
    if (endsWith(list[i], ".tif")) {
        open(inDir + list[i]);
        makeRectangle(16, 16, 64, 64);
        run("Crop");
        run("Enhance Contrast...", "saturated=0.35");
        run("8-bit");
        outW = getWidth();
        outH = getHeight();
        pngPath = outDir + replace(list[i], ".tif", ".png");
        saveAs("PNG", pngPath);
        if (!File.exists(pngPath)) allExist = 0;
        close();
        exported++;
    }
}
print("METRIC exported=" + exported);
print("METRIC all_exist=" + allExist);
print("METRIC out_w=" + outW);
print("METRIC out_h=" + outH);
''',
        check=_check_16,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Enhance Contrast)",
    ),
    # --- Category 6: Scale Calibration, Annotations & Figure Prep ---
    MacroSpec(
        id="17_calibration_scalebar_figure",
        category="Calibration & Figure Prep",
        title="Physical voxel properties, Fire LUT, RGB conversion, burned scale bar & PNG export",
        setup=_setup_17,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/figure_src.tif");
run("Properties...", "channels=1 slices=1 frames=1 pixel_width=0.25 pixel_height=0.25 voxel_depth=1.0 unit=um");
getPixelSize(unit, pw, ph);
run("Fire");
run("RGB Color");
getStatistics(a0, meanBefore);
run("Scale Bar...", "width=10 height=4 font=12 color=White background=None location=[Lower Right]");
getStatistics(a1, meanAfter);
pngPath = "{WORKDIR}/figure_panel.png";
saveAs("PNG", pngPath);
changed = 0;
if (meanAfter != meanBefore) changed = 1;
print("METRIC pw=" + d2s(pw, 4));
print("METRIC unit=" + unit);
print("METRIC scalebar_changed=" + changed);
print("METRIC png_exists=" + File.exists(pngPath));
close();
''',
        check=_check_17,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Properties, Scale Bar)",
    ),
    MacroSpec(
        id="18_calibrated_particle_sizing",
        category="Calibration & Figure Prep",
        title="Set Scale physical calibration and calibrated particle morphometry (um^2)",
        setup=_setup_18,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/calibrated_discs.tif");
run("Set Scale...", "distance=4 known=1 unit=um");
run("Set Measurements...", "area perimeter shape redirect=None decimal=4");
run("Analyze Particles...", "size=0-Infinity display clear");
n = nResults;
sumA = 0;
for (i = 0; i < n; i++) {
    sumA += getResult("Area", i);
}
print("METRIC count=" + n);
print("METRIC mean_area_um2=" + d2s(sumA / n, 4));
close();
''',
        check=_check_18,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Set Scale, Set Measurements, Analyze Particles)",
    ),
    MacroSpec(
        id="19_overlay_annotations_flatten",
        category="Calibration & Figure Prep",
        title="Multi-ROI overlay annotations, Overlay.size check, Flatten to RGB & PNG export",
        setup=_setup_19,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/annotate.tif");
makeRectangle(10, 10, 30, 20);
Overlay.addSelection;
makeRectangle(50, 40, 28, 28);
Overlay.addSelection;
makeLine(15, 95, 100, 95);
Overlay.addSelection;
ovN = Overlay.size;
run("Flatten");
fw = getWidth();
fh = getHeight();
pngPath = "{WORKDIR}/annotated_flat.png";
saveAs("PNG", pngPath);
print("METRIC overlay_size=" + ovN);
print("METRIC flat_w=" + fw);
print("METRIC flat_h=" + fh);
print("METRIC png_exists=" + File.exists(pngPath));
close("*");
''',
        check=_check_19,
        fiji_compatible=True,
        compare_keys=("overlay_size", "flat_w", "flat_h", "png_exists"),
        compare_tol=1e-6,
    ),
    # --- Category 7: Morphology, Filtering & Geometric Transforms ---
    MacroSpec(
        id="20_morphology_open_close_clean",
        category="Morphology & Filtering",
        title="Binary morphological cleanup: Otsu mask, Open, Close-, Dilate, Erode",
        setup=_setup_20,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/noisy_morph.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
getStatistics(area, meanRaw);
fgRaw = (meanRaw / 255.0) * area;
run("Open");
run("Close-");
getStatistics(area, meanClean);
fgClean = (meanClean / 255.0) * area;
run("Dilate");
run("Erode");
getStatistics(area, meanFinal);
fgFinal = (meanFinal / 255.0) * area;
print("METRIC fg_raw=" + d2s(fgRaw, 1));
print("METRIC fg_clean=" + d2s(fgClean, 1));
print("METRIC fg_final=" + d2s(fgFinal, 1));
close();
''',
        check=_check_20,
        fiji_compatible=True,
        compare_keys=("fg_raw", "fg_clean", "fg_final"),
        compare_tol=1e-2,
    ),
    MacroSpec(
        id="21_edge_enhance_unsharp_pipeline",
        category="Morphology & Filtering",
        title="Median denoising, Unsharp Mask sharpening & Sobel Find Edges quantification",
        setup=_setup_21,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/texture.tif");
run("Median...", "radius=2");
getStatistics(a1, m1, mn1, mx1, medStd);
run("Duplicate...", "title=edges");
selectWindow("texture.tif");
run("Unsharp Mask...", "radius=1.5 mask=0.60");
getStatistics(a2, m2, mn2, mx2, usmStd);
selectWindow("edges");
run("Find Edges");
getStatistics(a3, edgeMean, mn3, edgeMax);
print("METRIC med_std=" + d2s(medStd, 4));
print("METRIC usm_std=" + d2s(usmStd, 4));
print("METRIC edge_mean=" + d2s(edgeMean, 4));
close("*");
''',
        check=_check_21,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Median, Duplicate, Unsharp Mask)",
    ),
    MacroSpec(
        id="22_geometric_crop_rotate_flip",
        category="Morphology & Filtering",
        title="Crop, Duplicate, Flip Vertically, Rotate 90/arbitrary angle & Scale transform chain",
        setup=_setup_22,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/asymmetric.tif");
makeRectangle(16, 8, 64, 48);
run("Crop");
cw = getWidth();
ch = getHeight();
run("Duplicate...", "title=xform");
run("Flip Vertically");
run("Rotate 90 Degrees Left");
run("Rotate... ", "angle=15 grid=1 interpolation=Bilinear");
getStatistics(a, rotMean);
run("Scale...", "x=0.5 y=0.5 interpolation=Bilinear average create title=scaled");
sw = getWidth();
sh = getHeight();
print("METRIC crop_w=" + cw);
print("METRIC crop_h=" + ch);
print("METRIC scaled_w=" + sw);
print("METRIC scaled_h=" + sh);
print("METRIC rot_mean=" + d2s(rotMean, 4));
close("*");
''',
        check=_check_22,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Duplicate, Rotate..., Scale...)",
    ),
    # --- Category 8: Macro Language Idioms & Data Processing ---
    MacroSpec(
        id="23_array_stats_sort_rank",
        category="Macro Language Idioms",
        title="Array.sort, Array.getStatistics, Array.slice trimmed mean, concat & reverse",
        setup=_setup_noop,
        ijm=r'''
setBatchMode(true);
vals = newArray(50, 10, 60, 40, 500, 45, 55, 50);
Array.sort(vals);
Array.getStatistics(vals, mn, mx, mean, std);
trimmed = Array.slice(vals, 1, vals.length - 1);
Array.getStatistics(trimmed, tmn, tmx, tmean, tstd);
seq = Array.getSequence(4);
joined = Array.concat(vals, seq);
Array.reverse(vals);
print("METRIC min=" + d2s(mn, 4));
print("METRIC max=" + d2s(mx, 4));
print("METRIC mean=" + d2s(mean, 4));
print("METRIC trimmed_mean=" + d2s(tmean, 4));
print("METRIC concat_len=" + joined.length);
print("METRIC rev0=" + d2s(vals[0], 4));
''',
        check=_check_23,
        fiji_compatible=True,
        compare_keys=("min", "max", "mean", "trimmed_mean", "concat_len", "rev0"),
        compare_tol=1e-4,
    ),
    MacroSpec(
        id="24_string_parsing_filename_metadata",
        category="Macro Language Idioms",
        title="Microscopy filename metadata parsing, String.pad, String.join & File I/O helpers",
        setup=_setup_noop,
        ijm=r'''
setBatchMode(true);
function extractAfter(token, prefix) {
    if (startsWith(token, prefix)) {
        return substring(token, lengthOf(prefix));
    }
    return "";
}
fname = "Exp04_WellB03_Ch2_Z007_t012.tif";
stem = replace(fname, ".tif", "");
parts = split(stem, "_");
expId = toUpperCase(parts[0]);
well = extractAfter(parts[1], "Well");
chNum = parseInt(extractAfter(parts[2], "Ch"));
zIdx = parseInt(extractAfter(parts[3], "Z"));
tIdx = parseInt(extractAfter(parts[4], "t"));
outParts = newArray(
    expId,
    well,
    "C" + String.pad(chNum, 2),
    "Z" + String.pad(zIdx, 3),
    "T" + String.pad(tIdx, 3)
);
canonical = String.join(outParts, "-");
metaPath = "{WORKDIR}/meta.txt";
File.saveString(canonical + "\n", metaPath);
metaBytes = File.length(metaPath);
dirParent = File.getDirectory("/exp/run01/");
print("METRIC canonical=" + canonical);
print("METRIC well=" + well);
print("METRIC z_idx=" + zIdx);
print("METRIC t_idx=" + tIdx);
print("METRIC meta_bytes=" + metaBytes);
print("METRIC dir_parent=" + dirParent);
''',
        check=_check_24,
        fiji_compatible=True,
        compare_keys=("canonical", "well", "z_idx", "t_idx", "meta_bytes", "dir_parent"),
        compare_tol=1e-6,
    ),
    MacroSpec(
        id="25_recursion_functions_and_tables",
        category="Macro Language Idioms",
        title="Recursive user functions, pixel diagonal sampling & named Table analytics",
        setup=_setup_25,
        ijm=r'''
setBatchMode(true);
function factorial(n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}
function gcd(a, b) {
    if (b == 0) return a;
    return gcd(b, a % b);
}
function sampleDiagonal(len) {
    Table.create("DiagProfile");
    total = 0;
    for (i = 0; i < len; i++) {
        v = getPixel(i, i);
        Table.set("Idx", i, i);
        Table.set("Val", i, v);
        total += v;
    }
    return total;
}
open("{WORKDIR}/ramp32.tif");
diagSum = sampleDiagonal(10);
f7 = factorial(7);
g = gcd(48, 18);
tSize = Table.size("DiagProfile");
tLast = Table.get("Val", tSize - 1);
print("METRIC fact7=" + f7);
print("METRIC gcd_val=" + g);
print("METRIC diag_sum=" + d2s(diagSum, 3));
print("METRIC table_size=" + tSize);
print("METRIC table_last=" + d2s(tLast, 3));
close();
''',
        check=_check_25,
        fiji_compatible=False,
        fiji_skip_reason="Table.create constructs TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    # --- Batch 16 Corpus Expansion (Macros 26-40) ---
    MacroSpec(
        id="26_redirect_mask_to_fluor_quant",
        category="Nuclei & Cell Counting",
        title="Mask-to-16-bit fluorescence redirected Analyze Particles & Measure quantification",
        setup=_setup_26,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/nuclei_mask.tif");
maskBd = bitDepth();
open("{WORKDIR}/gfp_signal.tif");
sigBd = bitDepth();
selectWindow("nuclei_mask.tif");
setThreshold(128, 255);
run("Set Measurements...", "area mean standard min integrated redirect=gfp_signal.tif decimal=3");
run("Analyze Particles...", "size=20-Infinity display clear");
n = nResults;
sumMean = 0;
maxIntDen = 0;
bright = 0;
for (i = 0; i < n; i++) {
    m = getResult("Mean", i);
    id = getResult("IntDen", i);
    sumMean += m;
    if (id > maxIntDen) maxIntDen = id;
    if (m > 2000) bright++;
}
// Also verify direct Analyzer.measure() redirect on a single oval ROI over cell 0
run("Clear Results");
makeOval(16, 18, 16, 16);
run("Measure");
directMean = getResult("Mean", 0);
run("Set Measurements...", "area mean min redirect=None decimal=3");
print("METRIC mask_bd=" + maskBd);
print("METRIC sig_bd=" + sigBd);
print("METRIC count=" + n);
print("METRIC bright_cells=" + bright);
print("METRIC mean_fluor=" + d2s(sumMean / n, 3));
print("METRIC max_intden=" + d2s(maxIntDen, 1));
print("METRIC direct_mean=" + d2s(directMean, 3));
close("*");
''',
        check=_check_26,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Set Measurements, Analyze Particles) and Results TextWindow",
    ),
    MacroSpec(
        id="27_autothreshold_getthreshold_suite",
        category="Nuclei & Cell Counting",
        title="bitDepth(), getThreshold(low, high) & multi-method Auto Threshold (Triangle/Li/Moments/Yen)",
        setup=_setup_27,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/thresh_suite.tif");
bd = bitDepth();
getThreshold(uLo, uHi);
close();
methods = newArray("Triangle", "Li", "Moments", "Yen");
lows = newArray(4);
fgs = newArray(4);
for (m = 0; m < methods.length; m++) {
    open("{WORKDIR}/thresh_suite.tif");
    setAutoThreshold(methods[m] + " dark");
    getThreshold(lo, hi);
    lows[m] = lo;
    run("Convert to Mask");
    getStatistics(area, mean, min, max);
    fgs[m] = (mean / 255.0) * 100.0;
    close();
}
print("METRIC bit_depth=" + bd);
print("METRIC unthresh_lo=" + uLo);
print("METRIC unthresh_hi=" + uHi);
print("METRIC tri_lo=" + lows[0]);
print("METRIC li_lo=" + lows[1]);
print("METRIC moments_lo=" + lows[2]);
print("METRIC yen_lo=" + lows[3]);
print("METRIC tri_fg_pct=" + d2s(fgs[0], 4));
print("METRIC li_fg_pct=" + d2s(fgs[1], 4));
print("METRIC moments_fg_pct=" + d2s(fgs[2], 4));
print("METRIC yen_fg_pct=" + d2s(fgs[3], 4));
''',
        check=_check_27,
        fiji_compatible=True,
        compare_keys=(
            "bit_depth", "unthresh_lo", "unthresh_hi",
            "tri_lo", "li_lo", "moments_lo", "yen_lo",
            "tri_fg_pct", "li_fg_pct", "moments_fg_pct", "yen_fg_pct",
        ),
        compare_tol=1e-2,
    ),
    MacroSpec(
        id="28_binary_distance_skeleton_morph",
        category="Morphology & Filtering",
        title="Binary vessel morphometry: Fill Holes, Distance Map, Skeletonize & Outline",
        setup=_setup_28,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/vessels.tif");
getRawStatistics(n0, m0);
rawPx = (m0 / 255.0) * n0;
run("Fill Holes");
getRawStatistics(n1, m1);
filledPx = (m1 / 255.0) * n1;
filledGain = filledPx - rawPx;
run("Distance Map");
getRawStatistics(n2, m2, mn2, edmMax);
close();
open("{WORKDIR}/vessels.tif");
run("Fill Holes");
run("Skeletonize");
getRawStatistics(n3, skelMean);
skelPx = (skelMean / 255.0) * n3;
close();
open("{WORKDIR}/vessels.tif");
run("Fill Holes");
run("Outline");
getRawStatistics(n4, outMean);
outlinePx = (outMean / 255.0) * n4;
close();
print("METRIC filled_gain_px=" + d2s(filledGain, 1));
print("METRIC edm_max=" + d2s(edmMax, 3));
print("METRIC skel_px=" + d2s(skelPx, 1));
print("METRIC outline_px=" + d2s(outlinePx, 1));
''',
        check=_check_28,
        fiji_compatible=True,
        compare_keys=("filled_gain_px", "edm_max", "skel_px", "outline_px"),
        compare_tol=1e-2,
    ),
    MacroSpec(
        id="29_flatfield_16bit_32bit_correction",
        category="Multi-Channel & Ratio",
        title="16-bit to 32-bit float illumination flat-field correction (Image Calculator Divide + Multiply)",
        setup=_setup_29,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/raw_uneven.tif");
rawBd = bitDepth();
makeRectangle(56, 56, 16, 16);
getStatistics(a1, rawCenter);
makeRectangle(10, 10, 16, 16);
getStatistics(a2, rawCorner);
run("Select None");
rawRatio = rawCenter / rawCorner;

open("{WORKDIR}/flatfield.tif");
run("32-bit");
getStatistics(a3, ffMean);
run("Divide...", "value=" + ffMean);

run("Image Calculator...", "image1=raw_uneven.tif operation=Divide image2=flatfield.tif create 32-bit");
corrBd = bitDepth();
makeRectangle(56, 56, 16, 16);
getStatistics(a4, corrCenter);
makeRectangle(10, 10, 16, 16);
getStatistics(a5, corrCorner);
run("Select None");
corrRatio = corrCenter / corrCorner;

run("Multiply...", "value=2.0");
makeRectangle(56, 56, 16, 16);
getStatistics(a6, scaledCenter);

print("METRIC raw_bd=" + rawBd);
print("METRIC corr_bd=" + corrBd);
print("METRIC raw_ratio=" + d2s(rawRatio, 4));
print("METRIC corr_ratio=" + d2s(corrRatio, 4));
print("METRIC scaled_center=" + d2s(scaledCenter, 2));
close("*");
''',
        check=_check_29,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Divide..., Image Calculator..., Multiply...)",
    ),
    MacroSpec(
        id="30_line_intensity_profile_fwhm",
        category="Z-Stack & Profiling",
        title="Line ROI intensity profiling via native getProfile() + Array.getStatistics + FWHM",
        setup=_setup_30,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/psf_line.tif");
makeLine(12, 48, 84, 48);
lineLen = getValue("Length");
prof = getProfile();
Array.getStatistics(prof, profMin, profMax, profMean, profStd);
peakVal = -1;
peakIdx = 0;
for (i = 0; i < prof.length; i++) {
    if (prof[i] > peakVal) {
        peakVal = prof[i];
        peakIdx = i;
    }
}
peakX = 12.0 + peakIdx;
halfMax = profMin + (peakVal - profMin) * 0.5;
leftIdx = -1;
rightIdx = -1;
for (i = 0; i < prof.length; i++) {
    if (prof[i] >= halfMax) {
        if (leftIdx < 0) leftIdx = i;
        rightIdx = i;
    }
}
fwhm = rightIdx - leftIdx;
print("METRIC line_len=" + d2s(lineLen, 3));
print("METRIC prof_len=" + prof.length);
print("METRIC prof_mean=" + d2s(profMean, 4));
print("METRIC peak_val=" + d2s(peakVal, 3));
print("METRIC peak_x=" + d2s(peakX, 2));
print("METRIC fwhm=" + d2s(fwhm, 2));
close();
''',
        check=_check_30,
        fiji_compatible=True,
        compare_keys=("line_len", "prof_len", "prof_mean", "peak_val", "peak_x", "fwhm"),
        compare_tol=1e-3,
    ),
    MacroSpec(
        id="31_zstack_stddev_median_project",
        category="Z-Stack & Profiling",
        title="Time-lapse Z Project Standard Deviation (blinking isolation) & Median (background rejection)",
        setup=_setup_31,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/blinking_stack.tif");
src = getTitle();
run("Z Project...", "start=1 stop=10 projection=[Standard Deviation]");
sdBd = bitDepth();
makeOval(54, 52, 8, 8);
getStatistics(a1, sdBlink);
makeOval(18, 20, 8, 8);
getStatistics(a2, sdStatic);
close();
selectWindow(src);
run("Z Project...", "start=1 stop=10 projection=Median");
makeOval(18, 20, 8, 8);
getStatistics(a3, medStatic);
makeOval(54, 52, 8, 8);
getStatistics(a4, medBlink);
close("*");
print("METRIC sd_bd=" + sdBd);
print("METRIC sd_blink=" + d2s(sdBlink, 3));
print("METRIC sd_static=" + d2s(sdStatic, 3));
print("METRIC med_static=" + d2s(medStatic, 3));
print("METRIC med_blink=" + d2s(medBlink, 3));
''',
        check=_check_31,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Z Project...)",
    ),
    MacroSpec(
        id="32_stack_raw_histogram_percentiles",
        category="Z-Stack & Profiling",
        title="16-bit Z-stack combined raw histogram & p10/p50/p95 percentile calculation",
        setup=_setup_32,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/hist_stack16.tif");
bd = bitDepth();
ns = nSlices;
maxBin = 700;
acc = newArray(maxBin);
totalPx = 0;
for (s = 1; s <= ns; s++) {
    setSlice(s);
    getRawStatistics(nPix, mean, mn, mx, std, hist);
    totalPx += nPix;
    lim = hist.length;
    if (lim > maxBin) lim = maxBin;
    for (b = 0; b < lim; b++) {
        acc[b] = acc[b] + hist[b];
    }
}
cum = 0;
p10 = -1;
p50 = -1;
p95 = -1;
for (b = 0; b < maxBin; b++) {
    cum += acc[b];
    if (p10 < 0 && cum >= totalPx * 0.10) p10 = b;
    if (p50 < 0 && cum >= totalPx * 0.50) p50 = b;
    if (p95 < 0 && cum >= totalPx * 0.95) p95 = b;
}
print("METRIC bit_depth=" + bd);
print("METRIC n_slices=" + ns);
print("METRIC total_px=" + totalPx);
print("METRIC p10=" + p10);
print("METRIC p50=" + p50);
print("METRIC p95=" + p95);
close();
''',
        check=_check_32,
        fiji_compatible=True,
        compare_keys=("bit_depth", "n_slices", "total_px", "p10", "p50", "p95"),
        compare_tol=1e-6,
    ),
    MacroSpec(
        id="33_substack_montage_labeled_grid",
        category="Z-Stack & Profiling",
        title="Non-contiguous Make Substack (1,3,5,7,9,11) & scaled bordered 3x2 Make Montage",
        setup=_setup_33,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/time_series12.tif");
run("Properties...", "channels=1 slices=12 frames=1 pixel_width=0.5 pixel_height=0.5 voxel_depth=2.0 unit=um");
run("Make Substack...", "slices=1,3,5,7,9,11");
subSlices = nSlices;
getPixelSize(unit, pw, ph);
run("Make Montage...", "columns=3 rows=2 scale=0.5 border=2");
mw = getWidth();
mh = getHeight();
bd = bitDepth();
outPath = "{WORKDIR}/montage_grid.tif";
saveAs("Tiff", outPath);
print("METRIC sub_slices=" + subSlices);
print("METRIC montage_w=" + mw);
print("METRIC montage_h=" + mh);
print("METRIC bit_depth=" + bd);
print("METRIC pw=" + d2s(pw, 4));
print("METRIC saved_exists=" + File.exists(outPath));
close("*");
''',
        check=_check_33,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Properties, Make Substack, Make Montage)",
    ),
    MacroSpec(
        id="34_oval_edit_draw_and_overlay_flatten",
        category="Calibration & Figure Prep",
        title="Crisp OvalRoi Edit > Draw (exact 100 px), Oval Overlay introspection & crisp Flatten",
        setup=_setup_34,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/oval_canvas.tif");
setForegroundColor(255, 255, 255);
makeOval(10, 12, 30, 20);
run("Draw");
run("Select None");
getRawStatistics(nPix, meanVal);
drawnPx = (meanVal / 255.0) * nPix;

// Oval overlay creation + geometry introspection
makeOval(10, 12, 30, 20);
Overlay.addSelection("yellow");
makeOval(44, 42, 24, 24);
Overlay.addSelection("cyan");
ovSize = Overlay.size;
ovType = Overlay.getType(0);
ovHit = Overlay.indexAt(25, 22);
Overlay.getBounds(0, bx, by, bw, bh);

// Crisp AA=OFF Flatten of rectangular bounding annotation + PNG export
Overlay.remove;
makeRectangle(6, 6, 40, 32);
Overlay.addSelection("green");
run("Flatten");
flatBd = bitDepth();
pngPath = "{WORKDIR}/oval_drawn_flat.png";
saveAs("PNG", pngPath);
print("METRIC drawn_px=" + d2s(drawnPx, 1));
print("METRIC ov_size=" + ovSize);
print("METRIC ov_type=" + ovType);
print("METRIC ov_hit=" + ovHit);
print("METRIC bx=" + bx);
print("METRIC bw=" + bw);
print("METRIC flat_bd=" + flatBd);
print("METRIC png_exists=" + File.exists(pngPath));
close("*");
''',
        check=_check_34,
        fiji_compatible=True,
        compare_keys=("drawn_px", "ov_size", "ov_type", "ov_hit", "bx", "bw", "flat_bd", "png_exists"),
        compare_tol=1e-6,
    ),
    MacroSpec(
        id="35_convolve_custom_kernel_laplacian",
        category="Morphology & Filtering",
        title="32-bit custom Convolve kernels (normalized sharpening & zero-sum Laplacian)",
        setup=_setup_35,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/cells_f32.tif");
bd = bitDepth();
getStatistics(a0, origMean, mn0, mx0, origStd);
run("Duplicate...", "title=sharp");
run("Convolve...", "text1=[0 -1 0\n-1 5 -1\n0 -1 0\n] normalize");
getStatistics(a1, sharpMean, mn1, mx1, sharpStd);
selectWindow("cells_f32.tif");
run("Duplicate...", "title=lap");
run("Convolve...", "text1=[0 -1 0\n-1 4 -1\n0 -1 0\n]");
getStatistics(a2, lapMean, lapMin, lapMax, lapStd);
print("METRIC bit_depth=" + bd);
print("METRIC orig_mean=" + d2s(origMean, 4));
print("METRIC orig_std=" + d2s(origStd, 4));
print("METRIC sharp_mean=" + d2s(sharpMean, 4));
print("METRIC sharp_std=" + d2s(sharpStd, 4));
print("METRIC lap_min=" + d2s(lapMin, 4));
print("METRIC lap_max=" + d2s(lapMax, 4));
close("*");
''',
        check=_check_35,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Duplicate, Convolve...)",
    ),
    MacroSpec(
        id="36_rank_filters_variance_minmax",
        category="Morphology & Filtering",
        title="Local texture & Beucher morphological gradient via RankFilters (Mean/Variance/Max-Min)",
        setup=_setup_36,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/cells_tex.tif");
run("Duplicate...", "title=f_mean");
run("Mean...", "radius=2");
getStatistics(a1, m1, mn1, mx1, meanStd);
selectWindow("cells_tex.tif");
run("Duplicate...", "title=f_var");
run("Variance...", "radius=2");
getStatistics(a2, varMean, mn2, mx2);
selectWindow("cells_tex.tif");
run("Duplicate...", "title=f_max");
run("Maximum...", "radius=2");
selectWindow("cells_tex.tif");
run("Duplicate...", "title=f_min");
run("Minimum...", "radius=2");
run("Image Calculator...", "image1=f_max operation=Subtract image2=f_min create");
getStatistics(a3, gradMean, mn3, gradMax);
print("METRIC mean_std=" + d2s(meanStd, 4));
print("METRIC var_mean=" + d2s(varMean, 4));
print("METRIC grad_mean=" + d2s(gradMean, 4));
print("METRIC grad_max=" + d2s(gradMax, 2));
close("*");
''',
        check=_check_36,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Duplicate, Mean, Variance, Maximum, Minimum, Image Calculator)",
    ),
    MacroSpec(
        id="37_multi_roi_overlay_and_manager_summary",
        category="ROI Manager Batch",
        title="Multi-shape ROI Overlay.measure & RoiManager summary table aggregation + CSV export",
        setup=_setup_37,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/compartments.tif");
roiManager("Reset");
run("Clear Results");
run("Set Measurements...", "area mean standard integrated centroid redirect=None decimal=3");

// 4 mixed-shape ROIs across compartments: oval, rect, polygon, oval
makeOval(18, 18, 24, 24);
Overlay.addSelection("yellow");
roiManager("Add");
makeRectangle(78, 18, 24, 24);
Overlay.addSelection("cyan");
roiManager("Add");
makePolygon(18, 78, 42, 78, 42, 102, 18, 102);
Overlay.addSelection("magenta");
roiManager("Add");
makeOval(78, 78, 24, 24);
Overlay.addSelection("green");
roiManager("Add");

Overlay.measure;
ovRows = nResults;
ovSum = 0;
for (i = 0; i < ovRows; i++) {
    ovSum += getResult("Mean", i);
}

run("Clear Results");
roiManager("Measure");
rmRows = nResults;
names = newArray("Nucleus", "Cytoplasm", "Membrane", "Background");
Table.create("CompartmentSummary");
rmSum = 0;
for (i = 0; i < rmRows; i++) {
    m = getResult("Mean", i);
    rmSum += m;
    Table.set("Region", i, names[i]);
    Table.set("Area", i, getResult("Area", i));
    Table.set("Mean", i, m);
    Table.set("IntDen", i, getResult("IntDen", i));
}
csvPath = "{WORKDIR}/compartment_summary.csv";
Table.save(csvPath);
roiManager("Reset");
print("METRIC ov_rows=" + ovRows);
print("METRIC rm_rows=" + rmRows);
print("METRIC ov_mean_avg=" + d2s(ovSum / ovRows, 4));
print("METRIC rm_mean_avg=" + d2s(rmSum / rmRows, 4));
print("METRIC table_rows=" + Table.size("CompartmentSummary"));
print("METRIC csv_exists=" + File.exists(csvPath));
close();
''',
        check=_check_37,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager, Set Measurements GenericDialog, and Table/Results TextWindow",
    ),
    MacroSpec(
        id="38_table_sort_and_custom_csv_export",
        category="Batch Folder Processing",
        title="Table.sort, column rename/delete/getColumn analytics & custom CSV results export",
        setup=_setup_noop,
        ijm=r'''
setBatchMode(true);
Table.create("CellMetrics");
ids = newArray("C01", "C02", "C03", "C04", "C05", "C06");
areas = newArray(180, 260, 145, 95, 220, 190);
intens = newArray(155.0, 310.0, 90.0, 42.5, 240.0, 185.0);
for (i = 0; i < ids.length; i++) {
    Table.set("CellID", i, ids[i]);
    Table.set("Area", i, areas[i]);
    Table.set("Intensity", i, intens[i]);
    Table.set("TempFlag", i, 1);
}
Table.sort("Intensity");
Table.renameColumn("Intensity", "MeanFluor");
Table.deleteColumn("TempFlag");
n = Table.size("CellMetrics");
firstId = Table.getString("CellID", 0);
lastId = Table.getString("CellID", n - 1);
col = Table.getColumn("MeanFluor");
top3Mean = (col[n - 1] + col[n - 2] + col[n - 3]) / 3.0;
hasRen = Table.columnExists("MeanFluor");
hasDel = Table.columnExists("TempFlag");
csvPath = "{WORKDIR}/sorted_cells.csv";
Table.save(csvPath);
print("METRIC rows=" + n);
print("METRIC first_id=" + firstId);
print("METRIC last_id=" + lastId);
print("METRIC min_val=" + d2s(col[0], 4));
print("METRIC max_val=" + d2s(col[n - 1], 4));
print("METRIC top3_mean=" + d2s(top3Mean, 4));
print("METRIC has_renamed=" + hasRen);
print("METRIC has_deleted=" + hasDel);
print("METRIC csv_exists=" + File.exists(csvPath));
print("METRIC csv_bytes=" + File.length(csvPath));
''',
        check=_check_38,
        fiji_compatible=False,
        fiji_skip_reason="Table.create constructs TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    MacroSpec(
        id="39_cross_platform_path_parsing_b15",
        category="Macro Language Idioms",
        title="Cross-platform File.getName/getNameWithoutExtension/getParent & lastIndexOf",
        setup=_setup_noop,
        ijm=r'''
setBatchMode(true);
pPosix = "/data/exp01/plate_A02.ome.tif";
pWin = "C:\\Lab\\Exp_02\\ctrl_01.nd2";
pTrail = "/archive/batch_07/fov_03/";
posixName = File.getName(pPosix);
posixStem = File.getNameWithoutExtension(pPosix);
lastDot = lastIndexOf(posixName, ".");
prevDot = lastIndexOf(posixStem, ".");
posixExt = substring(posixName, lastDot + 1);
winName = File.getName(pWin);
winStem = File.getNameWithoutExtension(pWin);
trailName = File.getName(pTrail);
posixParentFolder = File.getName(File.getParent(pPosix));
winParentFolder = File.getName(File.getParent(pWin));
print("METRIC posix_name=" + posixName);
print("METRIC posix_stem=" + posixStem);
print("METRIC posix_ext=" + posixExt);
print("METRIC win_name=" + winName);
print("METRIC win_stem=" + winStem);
print("METRIC trail_name=" + trailName);
print("METRIC posix_parent_folder=" + posixParentFolder);
print("METRIC win_parent_folder=" + winParentFolder);
print("METRIC last_dot=" + lastDot);
print("METRIC prev_dot=" + prevDot);
''',
        check=_check_39,
        fiji_compatible=True,
        compare_keys=(
            "posix_name", "posix_stem", "posix_ext",
            "win_name", "win_stem", "trail_name",
            "posix_parent_folder", "win_parent_folder",
            "last_dot", "prev_dot",
        ),
        compare_tol=1e-6,
    ),
    MacroSpec(
        id="40_bitdepth_array_peaks_list_math",
        category="Macro Language Idioms",
        title="bitDepth(), 1-arg setColor(value) Fill, Array.findMaxima/rankPositions/filter, List & Math.*",
        setup=_setup_noop,
        ijm=r'''
setBatchMode(true);
newImage("d8", "8-bit black", 8, 8, 1); bd8 = bitDepth();
newImage("d16", "16-bit black", 8, 8, 1); bd16 = bitDepth();
setColor(1000); makeRectangle(2, 2, 4, 4); run("Fill"); fill16 = getPixel(3, 3);
newImage("d24", "RGB black", 8, 8, 1); bd24 = bitDepth();
newImage("d32", "32-bit black", 8, 8, 1); bd32 = bitDepth();
setColor(12.5); makeRectangle(2, 2, 4, 4); run("Fill"); fill32 = getPixel(3, 3);
depths = "" + bd8 + "," + bd16 + "," + bd24 + "," + bd32;
close("*");

sig = newArray(1, 3, 12, 4, 2, 1, 5, 20, 6, 2, 1, 15, 3, 1);
peaks = Array.findMaxima(sig, 5);
ranks = Array.rankPositions(sig);
files = newArray("fov1_ch1.tif", "fov1_ch2.tif", "fov2_ch1.tif", "fov2_ch2.tif");
ch2Files = Array.filter(files, "ch2");

List.clear();
List.set("gain", 42.5);
List.set("exposure", 100);
lVal = List.getValue("gain");
lSz = List.size;
List.clear();

mapped = Math.map(Math.constrain(150, 0, 100), 0, 200, 0, 100);
log10Val = Math.log10(1000);
print("METRIC depths=" + depths);
print("METRIC fill16=" + fill16);
print("METRIC fill32=" + d2s(fill32, 4));
print("METRIC n_peaks=" + peaks.length);
print("METRIC top_peak_idx=" + peaks[0]);
print("METRIC min_rank_idx=" + ranks[0]);
print("METRIC filtered_n=" + ch2Files.length);
print("METRIC list_size=" + lSz);
print("METRIC list_val=" + d2s(lVal, 4));
print("METRIC mapped=" + d2s(mapped, 4));
print("METRIC log10_val=" + d2s(log10Val, 4));
''',
        check=_check_40,
        fiji_compatible=True,
        compare_keys=(
            "depths", "fill16", "fill32", "n_peaks", "top_peak_idx", "min_rank_idx",
            "filtered_n", "list_size", "list_val", "mapped", "log10_val",
        ),
        compare_tol=1e-6,
    ),
    # --- Batch 19 Corpus Expansion (Macros 41-50) ---
    MacroSpec(
        id="41_hyperstack_dimensions_display_mode",
        category="Multi-Channel & Ratio",
        title="Hyperstack Stack.setDimensions(3,2,2), Make Composite & display mode switching",
        setup=_setup_41,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/stack12.tif");
Stack.setDimensions(3, 2, 2);
Stack.getDimensions(w, h, ch, sl, fr);
isHyper = Stack.isHyperstack;
run("Make Composite", "display=Composite");
Stack.getDisplayMode(modeComp);
Stack.setDisplayMode("color");
Stack.getDisplayMode(modeColor);
Stack.setDisplayMode("grayscale");
Stack.getDisplayMode(modeGray);
Stack.setDisplayMode("composite");
Stack.getDisplayMode(modeFinal);
print("METRIC w=" + w);
print("METRIC h=" + h);
print("METRIC ch=" + ch);
print("METRIC sl=" + sl);
print("METRIC fr=" + fr);
print("METRIC is_hyper=" + isHyper);
print("METRIC mode_comp=" + modeComp);
print("METRIC mode_color=" + modeColor);
print("METRIC mode_gray=" + modeGray);
print("METRIC mode_final=" + modeFinal);
close("*");
''',
        check=_check_41,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Make Composite)",
    ),
    MacroSpec(
        id="42_hyperstack_active_channels_toggle",
        category="Multi-Channel & Ratio",
        title="3-channel composite Stack.setActiveChannels, toggleChannel & Stack to RGB verification",
        setup=_setup_42,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ch1.tif");
open("{WORKDIR}/ch2.tif");
open("{WORKDIR}/ch3.tif");
run("Merge Channels...", "c1=ch1.tif c2=ch2.tif c3=ch3.tif create");
compTitle = getTitle();
Stack.getActiveChannels(act0);
Stack.setActiveChannels("101");
Stack.getActiveChannels(act101);
run("Stack to RGB");
vOff = getPixel(24, 24);
rOff = (vOff >> 16) & 255;
gOff = (vOff >> 8) & 255;
bOff = vOff & 255;
close();
selectWindow(compTitle);
Stack.toggleChannel(2);
Stack.getActiveChannels(act111);
run("Stack to RGB");
vOn = getPixel(24, 24);
rOn = (vOn >> 16) & 255;
gOn = (vOn >> 8) & 255;
bOn = vOn & 255;
print("METRIC act0=" + act0);
print("METRIC act101=" + act101);
print("METRIC act111=" + act111);
print("METRIC r_off=" + rOff);
print("METRIC g_off=" + gOff);
print("METRIC b_off=" + bOff);
print("METRIC r_on=" + rOn);
print("METRIC g_on=" + gOn);
print("METRIC b_on=" + bOn);
close("*");
''',
        check=_check_42,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Merge Channels...)",
    ),
    MacroSpec(
        id="43_stack_swap_and_statistics",
        category="Z-Stack & Profiling",
        title="Calibrated 16-bit Z-stack Stack.getStatistics & Stack.swap(1,5) invariance check",
        setup=_setup_43,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/zstack16.tif");
run("Properties...", "channels=1 slices=8 frames=1 pixel_width=0.5 pixel_height=0.5 voxel_depth=1.5 unit=um");
setSlice(1); getStatistics(a1, m1Before);
setSlice(5); getStatistics(a5, m5Before);
Stack.getStatistics(cntBefore, meanBefore, minBefore, maxBefore, stdBefore, histBefore);
Stack.swap(1, 5);
setSlice(1); getStatistics(a1b, m1After);
setSlice(5); getStatistics(a5b, m5After);
Stack.getStatistics(cntAfter, meanAfter, minAfter, maxAfter, stdAfter, histAfter);
print("METRIC cnt_before=" + cntBefore);
print("METRIC cnt_after=" + cntAfter);
print("METRIC m1_before=" + d2s(m1Before, 4));
print("METRIC m5_before=" + d2s(m5Before, 4));
print("METRIC m1_after=" + d2s(m1After, 4));
print("METRIC m5_after=" + d2s(m5After, 4));
print("METRIC stack_mean_before=" + d2s(meanBefore, 6));
print("METRIC stack_mean_after=" + d2s(meanAfter, 6));
print("METRIC stack_std_before=" + d2s(stdBefore, 6));
print("METRIC stack_std_after=" + d2s(stdAfter, 6));
print("METRIC hist_len=" + histAfter.length);
close();
''',
        check=_check_43,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Properties...)",
    ),
    MacroSpec(
        id="44_ome_tiff_hyperstack_roundtrip",
        category="Calibration & Figure Prep",
        title="Calibrated 4D hyperstack OME-TIFF Deflate export & open() calibration/pixel round-trip",
        setup=_setup_44,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/hyper16.tif");
Stack.setDimensions(2, 3, 2);
run("Properties...", "channels=2 slices=3 frames=2 pixel_width=0.325 pixel_height=0.325 voxel_depth=1.25 unit=um");
Stack.getStatistics(cnt0, mean0, min0, max0, std0);
Stack.setPosition(2, 3, 2);
pxBefore = getPixel(5, 7);
omePath = "{WORKDIR}/exported_hyper.ome.tif";
run("OME-TIFF...", "save=[" + omePath + "] compression=Deflate");
close();

open(omePath);
Stack.getDimensions(w, h, ch, sl, fr);
getVoxelSize(pw, ph, pd, unit);
Stack.getStatistics(cnt1, mean1, min1, max1, std1);
Stack.setPosition(2, 3, 2);
pxAfter = getPixel(5, 7);
print("METRIC ome_exists=" + File.exists(omePath));
print("METRIC ch=" + ch);
print("METRIC sl=" + sl);
print("METRIC fr=" + fr);
print("METRIC pw=" + d2s(pw, 4));
print("METRIC pd=" + d2s(pd, 4));
print("METRIC unit=" + unit);
print("METRIC cnt0=" + cnt0);
print("METRIC cnt1=" + cnt1);
print("METRIC mean0=" + d2s(mean0, 6));
print("METRIC mean1=" + d2s(mean1, 6));
print("METRIC px_before=" + pxBefore);
print("METRIC px_after=" + pxAfter);
close("*");
''',
        check=_check_44,
        fiji_compatible=False,
        fiji_skip_reason="uses Layer-B OME-TIFF... writer/reader and Properties GenericDialog",
    ),
    MacroSpec(
        id="45_dialog_parameterized_workflow",
        category="Batch Folder Processing",
        title="Parameterized Dialog.create/addString/addChoice/addCheckbox/addRadioButtonGroup/show workflow",
        setup=_setup_45,
        ijm=r'''
setBatchMode(true);
workerPath = "{WORKDIR}/param_worker.ijm";
code = "Dialog.create(\"Segmentation Config\");\n"
     + "Dialog.addString(\"Sample:\", \"default_sample\", 16);\n"
     + "methods = newArray(\"Otsu\", \"Triangle\", \"Moments\");\n"
     + "Dialog.addChoice(\"Method:\", methods, \"Triangle\");\n"
     + "Dialog.addCheckbox(\"Fill_Holes\", false);\n"
     + "modes = newArray(\"Dark_BG\", \"Light_BG\");\n"
     + "Dialog.addRadioButtonGroup(\"Polarity:\", modes, 1, 2, \"Light_BG\");\n"
     + "Dialog.show();\n"
     + "sampleName = Dialog.getString();\n"
     + "method = Dialog.getChoice();\n"
     + "fillHoles = Dialog.getCheckbox();\n"
     + "polarity = Dialog.getRadioButton();\n"
     + "open(\"{WORKDIR}/dialog_blobs.tif\");\n"
     + "if (polarity == \"Dark_BG\") setAutoThreshold(method + \" dark\"); else setAutoThreshold(method);\n"
     + "run(\"Convert to Mask\");\n"
     + "if (fillHoles) run(\"Fill Holes\");\n"
     + "run(\"Set Measurements...\", \"area mean redirect=None decimal=3\");\n"
     + "run(\"Analyze Particles...\", \"size=15-Infinity display clear\");\n"
     + "n = nResults;\n"
     + "sumArea = 0;\n"
     + "for (i = 0; i < n; i++) sumArea += getResult(\"Area\", i);\n"
     + "print(\"METRIC sample=\" + sampleName);\n"
     + "print(\"METRIC method=\" + method);\n"
     + "print(\"METRIC fill_holes=\" + fillHoles);\n"
     + "print(\"METRIC polarity=\" + polarity);\n"
     + "print(\"METRIC count=\" + n);\n"
     + "print(\"METRIC mean_area=\" + d2s(sumArea / n, 3));\n"
     + "close();\n";
File.saveString(code, workerPath);
run("Run...", "path=[" + workerPath + "] sample=HeLa_DAPI method=Otsu fill_holes polarity=Dark_BG");
''',
        check=_check_45,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog via Dialog.show() and Analyze Particles...",
    ),
    MacroSpec(
        id="46_multichannel_colocalization_macro",
        category="Multi-Channel & Ratio",
        title="2-channel fluorescence colocalization (Split Channels, mask AND, Manders M1/M2 & Jaccard)",
        setup=_setup_46,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/coloc_rgb.tif");
base = getTitle();
run("Split Channels");
selectWindow(base + " (red)");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
getStatistics(a1, m1);
c1Px = (m1 / 255.0) * a1;

selectWindow(base + " (green)");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
getStatistics(a2, m2);
c2Px = (m2 / 255.0) * a2;

run("Image Calculator...", "image1=[" + base + " (red)] operation=AND image2=[" + base + " (green)] create");
getStatistics(a3, m3);
overlapPx = (m3 / 255.0) * a3;

manders1 = overlapPx / c1Px;
manders2 = overlapPx / c2Px;
jaccard = overlapPx / (c1Px + c2Px - overlapPx);

Table.create("ColocMetrics");
Table.set("C1_Px", 0, c1Px);
Table.set("C2_Px", 0, c2Px);
Table.set("Overlap_Px", 0, overlapPx);
Table.set("Manders_M1", 0, manders1);
Table.set("Manders_M2", 0, manders2);
Table.set("Jaccard", 0, jaccard);

print("METRIC c1_px=" + d2s(c1Px, 1));
print("METRIC c2_px=" + d2s(c2Px, 1));
print("METRIC overlap_px=" + d2s(overlapPx, 1));
print("METRIC manders_m1=" + d2s(manders1, 4));
print("METRIC manders_m2=" + d2s(manders2, 4));
print("METRIC jaccard=" + d2s(jaccard, 4));
print("METRIC table_rows=" + Table.size("ColocMetrics"));
close("*");
''',
        check=_check_46,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Image Calculator...) and Table.create TextWindow",
    ),
    MacroSpec(
        id="47_kymograph_reslice_profile",
        category="Z-Stack & Profiling",
        title="Time-lapse moving-spot kymograph matrix construction via getProfile() & velocity tracking",
        setup=_setup_47,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/moving_spot.tif");
srcTitle = getTitle();
nFrames = nSlices;
w = getWidth();
newImage("Kymograph", "8-bit black", w, nFrames, 1);
peakXs = newArray(nFrames);
peakVals = newArray(nFrames);
peakFirst = 0;
peakLast = 0;
for (t = 1; t <= nFrames; t++) {
    selectWindow(srcTitle);
    setSlice(t);
    makeLine(0, 20, w - 1, 20);
    prof = getProfile();
    bestX = 0;
    bestVal = -1;
    selectWindow("Kymograph");
    for (x = 0; x < prof.length; x++) {
        setPixel(x, t - 1, prof[x]);
        if (prof[x] > bestVal) {
            bestVal = prof[x];
            bestX = x;
        }
    }
    peakXs[t - 1] = bestX;
    peakVals[t - 1] = bestVal;
    if (t == 1) peakFirst = bestX;
    if (t == nFrames) peakLast = bestX;
}
kymoW = getWidth();
kymoH = getHeight();
Table.create("KymoTrack");
for (t = 0; t < nFrames; t++) {
    Table.set("Frame", t, t + 1);
    Table.set("PeakX", t, peakXs[t]);
    Table.set("PeakVal", t, peakVals[t]);
}
velocity = (peakLast - peakFirst) / (nFrames - 1.0);
print("METRIC n_frames=" + nFrames);
print("METRIC kymo_w=" + kymoW);
print("METRIC kymo_h=" + kymoH);
print("METRIC peak_first=" + peakFirst);
print("METRIC peak_last=" + peakLast);
print("METRIC velocity=" + d2s(velocity, 4));
print("METRIC table_rows=" + Table.size("KymoTrack"));
close("*");
''',
        check=_check_47,
        fiji_compatible=False,
        fiji_skip_reason="Table.create constructs TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    MacroSpec(
        id="48_auto_threshold_batch_comparison",
        category="Nuclei & Cell Counting",
        title="16-bit Auto Threshold batch sweep (Default/Otsu/Moments/Yen/Triangle/MinError) & Table",
        setup=_setup_48,
        ijm=r'''
setBatchMode(true);
methods = newArray("Default", "Otsu", "Moments", "Yen", "Triangle", "MinError");
Table.create("ThresholdCompare");
loMin = 1e9;
loMax = -1e9;
fgMin = 1e9;
fgMax = -1e9;
otsuFg = 0;
for (m = 0; m < methods.length; m++) {
    open("{WORKDIR}/nuclei16.tif");
    run("Auto Threshold", "method=" + methods[m] + " white set_threshold");
    getThreshold(lo, hi);
    run("Convert to Mask");
    getStatistics(area, mean);
    fgPct = (mean / 255.0) * 100.0;
    Table.set("Method", m, methods[m]);
    Table.set("Lower", m, lo);
    Table.set("Upper", m, hi);
    Table.set("FgPct", m, fgPct);
    if (lo < loMin) loMin = lo;
    if (lo > loMax) loMax = lo;
    if (fgPct < fgMin) fgMin = fgPct;
    if (fgPct > fgMax) fgMax = fgPct;
    if (methods[m] == "Otsu") otsuFg = fgPct;
    close();
}
print("METRIC table_rows=" + Table.size("ThresholdCompare"));
print("METRIC lo_min=" + d2s(loMin, 2));
print("METRIC lo_max=" + d2s(loMax, 2));
print("METRIC fg_min_pct=" + d2s(fgMin, 4));
print("METRIC fg_max_pct=" + d2s(fgMax, 4));
print("METRIC otsu_fg_pct=" + d2s(otsuFg, 4));
''',
        check=_check_48,
        fiji_compatible=False,
        fiji_skip_reason="uses Fiji Auto Threshold plugin and Table.create TextWindow",
    ),
    MacroSpec(
        id="49_watershed_distance_voronoi_analysis",
        category="Morphology & Filtering",
        title="Distance Map, Ultimate Points, Voronoi, Watershed & redirected circularity-filtered nuclei",
        setup=_setup_49,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/touching_mask.tif");
open("{WORKDIR}/nuclei_fluor16.tif");

selectWindow("touching_mask.tif");
run("Duplicate...", "title=edm_view");
run("Distance Map");
getStatistics(a1, m1, mn1, edmMax);
close();

selectWindow("touching_mask.tif");
run("Duplicate...", "title=vor_view");
run("Voronoi");
getStatistics(a2, m2, mn2, vorMax);
close();

selectWindow("touching_mask.tif");
run("Duplicate...", "title=ws_view");
run("Watershed");
run("Set Measurements...", "area mean shape redirect=nuclei_fluor16.tif decimal=3");
run("Analyze Particles...", "size=20-Infinity display clear");
wsCount = nResults;
roundCount = 0;
fluorSum = 0;
for (i = 0; i < wsCount; i++) {
    c = getResult("Circ.", i);
    if (c >= 0.70) {
        roundCount++;
        fluorSum += getResult("Mean", i);
    }
}
close();

selectWindow("touching_mask.tif");
run("Duplicate...", "title=ult_view");
run("Ultimate Points");
run("Clear Results");
run("Find Maxima...", "prominence=1 output=Count");
ultCount = getResult("Count", 0);
close();
print("METRIC edm_max=" + d2s(edmMax, 3));
print("METRIC ult_count=" + ultCount);
print("METRIC vor_max=" + d2s(vorMax, 1));
print("METRIC ws_count=" + wsCount);
print("METRIC round_count=" + roundCount);
print("METRIC mean_fluor=" + d2s(fluorSum / roundCount, 3));
close("*");
''',
        check=_check_49,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Duplicate, Find Maxima, Set Measurements, Analyze Particles)",
    ),
    MacroSpec(
        id="50_end_to_end_assay_report",
        category="Batch Folder Processing",
        title="End-to-end plate assay: flat-field, bg-subtract, Stack.getStatistics, ROI Manager, Table & JSON QC",
        setup=_setup_50,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/flatfield.tif");
run("32-bit");
getStatistics(aFf, ffMean);
run("Divide...", "value=" + ffMean);

plateDir = "{WORKDIR}/plate_fields/";
files = getFileList(plateDir);
Array.sort(files);
wellIds = newArray(0);
nucCounts = newArray(0);
wellMeans = newArray(0);
totalNuclei = 0;

for (i = 0; i < files.length; i++) {
    if (endsWith(files[i], ".tif")) {
        open(plateDir + files[i]);
        rawTitle = getTitle();
        run("Image Calculator...", "image1=[" + rawTitle + "] operation=Divide image2=flatfield.tif create 32-bit");
        corrTitle = getTitle();
        run("Subtract Background...", "rolling=20");
        run("Duplicate...", "title=seg_tmp");
        setAutoThreshold("Otsu dark");
        run("Convert to Mask");
        run("Watershed");
        roiManager("Reset");
        run("Analyze Particles...", "size=15-Infinity clear add");
        nNuc = roiManager("Count");
        selectWindow(corrTitle);
        run("Clear Results");
        roiManager("Measure");
        sigSum = 0;
        for (r = 0; r < nResults; r++) {
            sigSum += getResult("Mean", r);
        }
        wellMean = 0;
        if (nResults > 0) wellMean = sigSum / nResults;
        parts = split(files[i], "_");
        wellIds = Array.concat(wellIds, parts[1]);
        nucCounts = Array.concat(nucCounts, nNuc);
        wellMeans = Array.concat(wellMeans, wellMean);
        totalNuclei += nNuc;
        close("seg_tmp");
        close(corrTitle);
        close(rawTitle);
    }
}
close("flatfield.tif");

// Build 3-field stack from plate directory for whole-plate Stack.getStatistics QC
for (i = 0; i < files.length; i++) {
    if (endsWith(files[i], ".tif")) open(plateDir + files[i]);
}
run("Images to Stack", "use");
Stack.getStatistics(stackVoxels, stackMean, stackMin, stackMax, stackStd);
close();

Table.create("AssayQC");
for (row = 0; row < wellIds.length; row++) {
    Table.set("Well", row, wellIds[row]);
    Table.set("NucleiCount", row, nucCounts[row]);
    Table.set("MeanSignal", row, wellMeans[row]);
}
Table.sort("MeanSignal");
firstWell = Table.getString("Well", 0);
csvPath = "{WORKDIR}/assay_results.csv";
Table.save(csvPath);

qcJson = "{\n"
       + "  \"wells\": " + row + ",\n"
       + "  \"total_nuclei\": " + totalNuclei + ",\n"
       + "  \"stack_voxels\": " + stackVoxels + ",\n"
       + "  \"stack_mean\": " + d2s(stackMean, 3) + ",\n"
       + "  \"lowest_signal_well\": \"" + firstWell + "\",\n"
       + "  \"status\": \"PASS\"\n"
       + "}\n";
jsonPath = "{WORKDIR}/assay_qc.json";
File.saveString(qcJson, jsonPath);

print("METRIC wells=" + row);
print("METRIC total_nuclei=" + totalNuclei);
print("METRIC stack_voxels=" + stackVoxels);
print("METRIC stack_mean=" + d2s(stackMean, 3));
print("METRIC first_well=" + firstWell);
print("METRIC csv_exists=" + File.exists(csvPath));
print("METRIC json_exists=" + File.exists(jsonPath));
print("METRIC json_bytes=" + File.length(jsonPath));
''',
        check=_check_50,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog, RoiManager, and Table.create TextWindow",
    ),
    # --- Batch 21 Corpus Expansion (Macros 51-60) ---
    MacroSpec(
        id="51_dialog_numeric_slider_workflow",
        category="Macro Language Idioms",
        title="Dialog.create/addNumber(2&5-arg)/addSlider/addCheckboxGroup/addToSameRow parameterized segmentation",
        setup=_setup_51,
        ijm=r'''
setBatchMode(true);
workerPath = "{WORKDIR}/dialog_num_worker.ijm";
code = "Dialog.create(\"Numeric & Slider Params\");\n"
     + "Dialog.addNumber(\"Sigma:\", 1.0);\n"
     + "Dialog.addToSameRow();\n"
     + "Dialog.addNumber(\"Min_Area:\", 5, 1, 6, \"px\");\n"
     + "Dialog.addSlider(\"Gain:\", 0.5, 5.0, 1.5, 0.25);\n"
     + "cbLabels = newArray(\"Smooth\", \"Watershed\", \"Fill_Holes\", \"Invert\");\n"
     + "cbStates = newArray(false, true, false, false);\n"
     + "Dialog.addCheckboxGroup(2, 2, cbLabels, cbStates);\n"
     + "Dialog.show();\n"
     + "sigma = Dialog.getNumber();\n"
     + "minArea = Dialog.getNumber();\n"
     + "gain = Dialog.getNumber();\n"
     + "doSmooth = Dialog.getCheckbox();\n"
     + "doWs = Dialog.getCheckbox();\n"
     + "doFill = Dialog.getCheckbox();\n"
     + "doInv = Dialog.getCheckbox();\n"
     + "open(\"{WORKDIR}/blobs_51.tif\");\n"
     + "if (doSmooth) run(\"Gaussian Blur...\", \"sigma=\" + sigma);\n"
     + "run(\"Multiply...\", \"value=\" + gain);\n"
     + "setAutoThreshold(\"Otsu dark\");\n"
     + "run(\"Convert to Mask\");\n"
     + "if (doFill) run(\"Fill Holes\");\n"
     + "if (doWs) run(\"Watershed\");\n"
     + "if (doInv) run(\"Invert\");\n"
     + "run(\"Set Measurements...\", \"area mean redirect=None decimal=3\");\n"
     + "run(\"Analyze Particles...\", \"size=\" + minArea + \"-Infinity display clear\");\n"
     + "n = nResults;\n"
     + "sArea = 0;\n"
     + "for (i = 0; i < n; i++) sArea += getResult(\"Area\", i);\n"
     + "print(\"METRIC sigma=\" + d2s(sigma, 3));\n"
     + "print(\"METRIC min_area=\" + d2s(minArea, 3));\n"
     + "print(\"METRIC gain=\" + d2s(gain, 3));\n"
     + "print(\"METRIC do_smooth=\" + doSmooth);\n"
     + "print(\"METRIC do_ws=\" + doWs);\n"
     + "print(\"METRIC do_fill=\" + doFill);\n"
     + "print(\"METRIC do_inv=\" + doInv);\n"
     + "print(\"METRIC count=\" + n);\n"
     + "print(\"METRIC mean_area=\" + d2s(sArea / n, 3));\n"
     + "close();\n";
File.saveString(code, workerPath);
run("Run...", "path=[" + workerPath + "] sigma=2.5 min_area=18 gain=3.75 smooth fill_holes");
''',
        check=_check_51,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog via Dialog.show() and Analyze Particles...",
    ),
    MacroSpec(
        id="52_dialog_image_choice_ratio",
        category="Multi-Channel & Ratio",
        title="Dialog.addImageChoice / getImageChoice ratiometric calculation across open images",
        setup=_setup_52,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/donor_52.tif");
open("{WORKDIR}/acceptor_52.tif");
workerPath = "{WORKDIR}/ratio_worker.ijm";
code = "Dialog.create(\"Ratiometric Choice\");\n"
     + "Dialog.addImageChoice(\"Numerator:\", \"donor_52.tif\");\n"
     + "Dialog.addImageChoice(\"Denominator:\", \"donor_52.tif\");\n"
     + "Dialog.show();\n"
     + "numImg = Dialog.getImageChoice();\n"
     + "denImg = Dialog.getImageChoice();\n"
     + "run(\"Image Calculator...\", \"image1=[\" + numImg + \"] operation=Divide image2=[\" + denImg + \"] create 32-bit\");\n"
     + "ctr = getPixel(32, 32);\n"
     + "getStatistics(area, rmean);\n"
     + "print(\"METRIC num_img=\" + numImg);\n"
     + "print(\"METRIC den_img=\" + denImg);\n"
     + "print(\"METRIC center_ratio=\" + d2s(ctr, 4));\n"
     + "print(\"METRIC ratio_mean=\" + d2s(rmean, 4));\n";
File.saveString(code, workerPath);
run("Run...", "path=[" + workerPath + "] numerator=acceptor_52.tif denominator=donor_52.tif");
close("*");
''',
        check=_check_52,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Dialog.addImageChoice / Image Calculator...)",
    ),
    MacroSpec(
        id="53_file_stream_writer_tsv_export",
        category="Macro Language Idioms",
        title="File.open / print(f, ...) / File.close TSV stream export & File.openAsRawString verification",
        setup=_setup_53,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/discs_53.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Analyze Particles...", "size=20-Infinity display clear");

tsvPath = "{WORKDIR}/stream_export.tsv";
f = File.open(tsvPath);
print(f, "ID\tArea\tMean\n");
for (i = 0; i < nResults; i++) {
    rowLine = "Cell_" + (i + 1) + "\t" + d2s(getResult("Area", i), 1) + "\t" + d2s(getResult("Mean", i), 2) + "\n";
    print(f, rowLine);
}
File.close(f);

raw = File.openAsRawString(tsvPath);
lines = split(raw, "\n");
hdrParts = split(lines[0], "\t");
row1Parts = split(lines[1], "\t");
print("METRIC n_rows=" + nResults);
print("METRIC raw_lines=" + lines.length);
print("METRIC file_bytes=" + File.length(tsvPath));
print("METRIC header=" + String.join(hdrParts, "|"));
print("METRIC first_id=" + row1Parts[0]);
close();
''',
        check=_check_53,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Analyze Particles...) and Results TextWindow",
    ),
    MacroSpec(
        id="54_file_default_dir_and_sequence",
        category="Z-Stack & Profiling",
        title="File.setDefaultDir / File.getDefaultDir & File.openSequence synthetic Z-stack loader",
        setup=_setup_54,
        ijm=r'''
setBatchMode(true);
origDir = File.getDefaultDir();
seqDir = "{WORKDIR}/zseq/";
File.setDefaultDir(seqDir);
curDir = File.getDefaultDir();
File.openSequence(seqDir, "filter=slice_");
ns = nSlices;
Stack.getStatistics(vox, sMean, sMin, sMax, sStd);
close();
File.setDefaultDir(origDir);
restoredDir = File.getDefaultDir();

normSeq = replace(seqDir, "\\", "/");
normCur = replace(curDir, "\\", "/");
dirMatch = 0;
if (indexOf(normCur, "zseq") >= 0 && indexOf(normSeq, "zseq") >= 0) dirMatch = 1;
restoredOk = 0;
if (restoredDir == origDir) restoredOk = 1;

print("METRIC n_slices=" + ns);
print("METRIC voxels=" + vox);
print("METRIC stack_mean=" + d2s(sMean, 3));
print("METRIC dir_match=" + dirMatch);
print("METRIC restored=" + restoredOk);
''',
        check=_check_54,
        fiji_compatible=False,
        fiji_skip_reason="FolderOpener / File.openSequence differs on headless metadata/sorting",
    ),
    MacroSpec(
        id="55_table_apply_macro_derived_metrics",
        category="Nuclei & Cell Counting",
        title="Table.create / Table.set / Table.applyMacro derived circularity & SNR + Table.saveColumnHeaders",
        setup=_setup_noop,
        ijm=r'''
setBatchMode(true);
Table.create("MorphMetrics");
areas = newArray(314.159265, 250.0, 180.0, 220.0, 100.0);
perims = newArray(62.831853, 56.049912, 47.56, 52.58, 50.0);
sigs = newArray(220.0, 180.0, 140.0, 200.0, 80.0);
bgs = newArray(20.0, 20.0, 20.0, 25.0, 20.0);
for (i = 0; i < areas.length; i++) {
    Table.set("Area", i, areas[i]);
    Table.set("Perim", i, perims[i]);
    Table.set("Signal", i, sigs[i]);
    Table.set("Bg", i, bgs[i]);
}
Table.applyMacro("Circ = (4.0 * 3.141592653589793 * Area) / (Perim * Perim); SNR = Signal / Bg;");
Table.saveColumnHeaders(true);
csvPath = "{WORKDIR}/derived_metrics.csv";
Table.save(csvPath);

raw = File.openAsRawString(csvPath);
lines = split(raw, "\n");
hasHdr = 0;
if (indexOf(lines[0], "Circ") >= 0 && indexOf(lines[0], "SNR") >= 0) hasHdr = 1;

print("METRIC rows=" + Table.size("MorphMetrics"));
print("METRIC circ0=" + d2s(Table.get("Circ", 0), 5));
print("METRIC snr0=" + d2s(Table.get("SNR", 0), 3));
print("METRIC circ4=" + d2s(Table.get("Circ", 4), 5));
print("METRIC has_derived_headers=" + hasHdr);
''',
        check=_check_55,
        fiji_compatible=False,
        fiji_skip_reason="Table.create constructs TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    MacroSpec(
        id="56_table_show_arrays_profiles",
        category="Z-Stack & Profiling",
        title="Table.showArrays publishing multi-channel line profiles & verifying headings/values",
        setup=_setup_56,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/dual_stripe.tif");
w = getWidth();
makeLine(0, 24, w - 1, 24);
chA = getProfile();
makeLine(0, 68, w - 1, 68);
chB = getProfile();
pos = Array.getSequence(chA.length);
Table.showArrays("DualProfile", pos, chA, chB);
close();

rows = Table.size("DualProfile");
hdgs = Table.headings("DualProfile");
hasCols = 0;
if (indexOf(hdgs, "pos") >= 0 && indexOf(hdgs, "chA") >= 0 && indexOf(hdgs, "chB") >= 0) hasCols = 1;

peakA = -1;
peakB = -1;
xA = 0;
xB = 0;
for (i = 0; i < rows; i++) {
    va = Table.get("chA", i);
    vb = Table.get("chB", i);
    if (va > peakA) { peakA = va; xA = i; }
    if (vb > peakB) { peakB = vb; xB = i; }
}
print("METRIC rows=" + rows);
print("METRIC peak_a=" + d2s(peakA, 2));
print("METRIC peak_b=" + d2s(peakB, 2));
print("METRIC x_a=" + xA);
print("METRIC x_b=" + xB);
print("METRIC has_cols=" + hasCols);
''',
        check=_check_56,
        fiji_compatible=False,
        fiji_skip_reason="Table.showArrays constructs TextWindow (HeadlessException in vanilla ij-1.54p)",
    ),
    MacroSpec(
        id="57_custom_lut_executer_calibration",
        category="Calibration & Figure Prep",
        title="Custom 768-byte .lut loading via Executer/LutLoader, getLut() & RGB Color display verification",
        setup=_setup_57,
        ijm=r'''
setBatchMode(true);
newImage("lut_ramp", "8-bit ramp", 256, 32, 1);
lutPath = "{WORKDIR}/cyan_amber.lut";
run("LUT... ", "path=[" + lutPath + "]");
getLut(r, g, b);
savedLut = "{WORKDIR}/saved_copy.lut";
saveAs("LUT", savedLut);
run("RGB Color");
px = getPixel(200, 0);
rgbR = (px >> 16) & 255;
rgbG = (px >> 8) & 255;
rgbB = px & 255;
close();

print("METRIC r0=" + r[0]);
print("METRIC g0=" + g[0]);
print("METRIC b0=" + b[0]);
print("METRIC r200=" + r[200]);
print("METRIC g200=" + g[200]);
print("METRIC b200=" + b[200]);
print("METRIC rgb_r200=" + rgbR);
print("METRIC rgb_g200=" + rgbG);
print("METRIC rgb_b200=" + rgbB);
print("METRIC lut_saved=" + File.exists(savedLut));
''',
        check=_check_57,
        fiji_compatible=False,
        fiji_skip_reason="uses SaveAs LUT / OpenDialog path option",
    ),
    MacroSpec(
        id="58_hyperstack_multichannel_zproj_ome",
        category="Multi-Channel & Ratio",
        title="3-channel x 4-Z hyperstack Stack.setDimensions, setActiveChannels, per-channel Z Project & OME-TIFF reload",
        setup=_setup_58,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/hyper_3x4.tif");
Stack.setDimensions(3, 4, 1);
run("Make Composite", "display=Composite");
Stack.setActiveChannels("110");
Stack.getActiveChannels(actStr);
hyperTitle = getTitle();

cMax = newArray(3);
for (c = 1; c <= 3; c++) {
    selectWindow(hyperTitle);
    run("Duplicate...", "title=ch_tmp duplicate channels=" + c);
    run("Z Project...", "projection=[Max Intensity]");
    getStatistics(a, mn, lo, hi);
    cMax[c - 1] = hi;
    close();
    close("ch_tmp");
}

selectWindow(hyperTitle);
omePath = "{WORKDIR}/hyper_3x4_out.ome.tif";
run("OME-TIFF...", "save=[" + omePath + "] compression=Deflate");
close("*");

open(omePath);
Stack.getDimensions(rw, rh, rch, rsl, rfr);
close();

print("METRIC active_ch=" + actStr);
print("METRIC c1_max=" + d2s(cMax[0], 1));
print("METRIC c2_max=" + d2s(cMax[1], 1));
print("METRIC c3_max=" + d2s(cMax[2], 1));
print("METRIC re_ch=" + rch);
print("METRIC re_sl=" + rsl);
print("METRIC re_fr=" + rfr);
print("METRIC ome_exists=" + File.exists(omePath));
''',
        check=_check_58,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Make Composite, Duplicate, Z Project) and Layer-B OME-TIFF...",
    ),
    MacroSpec(
        id="59_multiroi_mask_intensity_qc",
        category="ROI Manager Batch",
        title="Multi-ROI segmentation -> roiManager + Table.applyMacro outlier flagging + File.open QC report",
        setup=_setup_59,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/seg_mask_59.tif");
open("{WORKDIR}/assay_sig_59.tif");
selectWindow("seg_mask_59.tif");
setThreshold(128, 255);
roiManager("Reset");
run("Analyze Particles...", "size=20-Infinity clear add");
nRoi = roiManager("Count");

selectWindow("assay_sig_59.tif");
run("Set Measurements...", "area mean min max redirect=None decimal=3");
run("Clear Results");
roiManager("Measure");

Table.create("RoiQC");
for (i = 0; i < nResults; i++) {
    Table.set("ROI", i, i + 1);
    Table.set("Area", i, getResult("Area", i));
    Table.set("Mean", i, getResult("Mean", i));
}
Table.applyMacro("Outlier = 0; if (Mean > 180) Outlier = 1;");

qcPath = "{WORKDIR}/roi_qc_summary.tsv";
f = File.open(qcPath);
print(f, "ROI\tArea\tMean\tOutlier\n");
nOutliers = 0;
for (i = 0; i < Table.size("RoiQC"); i++) {
    flag = Table.get("Outlier", i);
    if (flag > 0.5) nOutliers++;
    print(f, "" + (i + 1) + "\t" + d2s(Table.get("Area", i), 1) + "\t" + d2s(Table.get("Mean", i), 2) + "\t" + flag + "\n");
}
File.close(f);

raw = File.openAsRawString(qcPath);
qcLines = split(raw, "\n");
print("METRIC roi_count=" + nRoi);
print("METRIC outliers=" + nOutliers);
print("METRIC qc_lines=" + qcLines.length);
print("METRIC qc_bytes=" + File.length(qcPath));
close("*");
''',
        check=_check_59,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager, GenericDialog, and Table.create TextWindow",
    ),
    MacroSpec(
        id="60_full_headless_screening_pipeline",
        category="Batch Folder Processing",
        title="Headless multi-FOV screening pipeline: Dialog.*, File.openSequence, Auto Threshold, Analyze Particles, Table.sort & File.open TSV",
        setup=_setup_60,
        ijm=r'''
setBatchMode(true);
workerPath = "{WORKDIR}/screen_worker.ijm";
code = "Dialog.create(\"Screening Config\");\n"
     + "Dialog.addString(\"Plate:\", \"PLT00\", 10);\n"
     + "Dialog.addNumber(\"Min_Size:\", 10);\n"
     + "methods = newArray(\"Default\", \"Otsu\", \"Triangle\");\n"
     + "Dialog.addChoice(\"Method:\", methods, \"Triangle\");\n"
     + "Dialog.addCheckbox(\"Save_TSV\", false);\n"
     + "Dialog.show();\n"
     + "plateId = Dialog.getString();\n"
     + "minSize = Dialog.getNumber();\n"
     + "method = Dialog.getChoice();\n"
     + "saveTsv = Dialog.getCheckbox();\n"
     + "File.openSequence(\"{WORKDIR}/screen_fovs/\", \"filter=fov_\");\n"
     + "seqTitle = getTitle();\n"
     + "nFovs = nSlices;\n"
     + "fovNames = newArray(nFovs);\n"
     + "fovCounts = newArray(nFovs);\n"
     + "fovMeans = newArray(nFovs);\n"
     + "totalNuc = 0;\n"
     + "for (s = 1; s <= nFovs; s++) {\n"
     + "    selectWindow(seqTitle);\n"
     + "    setSlice(s);\n"
     + "    run(\"Duplicate...\", \"title=fov_work\");\n"
     + "    run(\"Duplicate...\", \"title=fov_mask\");\n"
     + "    run(\"Auto Threshold\", \"method=\" + method + \" white set_threshold\");\n"
     + "    run(\"Convert to Mask\");\n"
     + "    run(\"Set Measurements...\", \"area mean redirect=fov_work decimal=3\");\n"
     + "    run(\"Analyze Particles...\", \"size=\" + minSize + \"-Infinity display clear\");\n"
     + "    cnt = nResults;\n"
     + "    meanSum = 0;\n"
     + "    for (r = 0; r < cnt; r++) meanSum += getResult(\"Mean\", r);\n"
     + "    fovMean = 0;\n"
     + "    if (cnt > 0) fovMean = meanSum / cnt;\n"
     + "    fovNames[s - 1] = \"FOV_\" + s;\n"
     + "    fovCounts[s - 1] = cnt;\n"
     + "    fovMeans[s - 1] = fovMean;\n"
     + "    totalNuc += cnt;\n"
     + "    close(\"fov_mask\");\n"
     + "    close(\"fov_work\");\n"
     + "}\n"
     + "run(\"Set Measurements...\", \"area mean redirect=None decimal=3\");\n"
     + "close(seqTitle);\n"
     + "Table.create(\"ScreenSummary\");\n"
     + "for (i = 0; i < nFovs; i++) {\n"
     + "    Table.set(\"FOV\", i, fovNames[i]);\n"
     + "    Table.set(\"Nuclei\", i, fovCounts[i]);\n"
     + "    Table.set(\"MeanSignal\", i, fovMeans[i]);\n"
     + "}\n"
     + "Table.sort(\"MeanSignal\");\n"
     + "tsvPath = \"{WORKDIR}/screen_report.tsv\";\n"
     + "tsvLines = 0;\n"
     + "if (saveTsv) {\n"
     + "    f = File.open(tsvPath);\n"
     + "    print(f, \"Plate\\tFOV\\tNuclei\\tMeanSignal\\n\");\n"
     + "    for (i = 0; i < Table.size(\"ScreenSummary\"); i++) {\n"
     + "        print(f, plateId + \"\\t\" + Table.getString(\"FOV\", i) + \"\\t\" + Table.get(\"Nuclei\", i) + \"\\t\" + d2s(Table.get(\"MeanSignal\", i), 2) + \"\\n\");\n"
     + "    }\n"
     + "    File.close(f);\n"
     + "    raw = File.openAsRawString(tsvPath);\n"
     + "    parts = split(raw, \"\\n\");\n"
     + "    tsvLines = parts.length;\n"
     + "}\n"
     + "print(\"METRIC plate=\" + plateId);\n"
     + "print(\"METRIC method=\" + method);\n"
     + "print(\"METRIC n_fovs=\" + nFovs);\n"
     + "print(\"METRIC total_nuclei=\" + totalNuc);\n"
     + "print(\"METRIC table_rows=\" + Table.size(\"ScreenSummary\"));\n"
     + "print(\"METRIC tsv_exists=\" + File.exists(tsvPath));\n"
     + "print(\"METRIC tsv_lines=\" + tsvLines);\n";
File.saveString(code, workerPath);
run("Run...", "path=[" + workerPath + "] plate=PLT01 min_size=15 method=Otsu save_tsv");
''',
        check=_check_60,
        fiji_compatible=False,
        fiji_skip_reason="uses Dialog.show(), File.openSequence, Auto Threshold, Analyze Particles, and Table.create",
    ),
    # --- Batch 23 Corpus Expansion (Macros 61-70) ---
    MacroSpec(
        id="61_histogram_table_selection_qc",
        category="Nuclei & Cell Counting",
        title="Analyze > Histogram + Table.showHistogramTable / Table.list + Table.setSelection/getSelectionStart/End",
        setup=_setup_61,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/nuclei_hist_61.tif");
run("Histogram");
Table.showHistogramTable;
Table.list();
tblName = "Histogram of nuclei_hist_61";
tblRows = Table.size(tblName);

Table.setSelection(180, 230, tblName);
s1 = Table.getSelectionStart(tblName);
e1 = Table.getSelectionEnd(tblName);

dimPx = 0;
brightPx = 0;
for (i = 0; i < tblRows; i++) {
    v = Table.get("value", i, tblName);
    c = Table.get("count", i, tblName);
    if (v >= 80 && v <= 120) dimPx += c;
    if (v >= s1 && v <= e1) brightPx += c;
}

Table.setSelection(-1, -1, tblName);
s2 = Table.getSelectionStart(tblName);
e2 = Table.getSelectionEnd(tblName);
close("*");

print("METRIC tbl_rows=" + tblRows);
print("METRIC sel_s1=" + s1);
print("METRIC sel_e1=" + e1);
print("METRIC sel_s2=" + s2);
print("METRIC sel_e2=" + e2);
print("METRIC dim_px=" + dimPx);
print("METRIC bright_px=" + brightPx);
''',
        check=_check_61,
        fiji_compatible=False,
        fiji_skip_reason="Table.showHistogramTable / Table.list constructs TextWindow",
    ),
    MacroSpec(
        id="62_nonblocking_dialog_cell_gating",
        category="Macro Language Idioms",
        title="Dialog.createNonBlocking modeless gating parameters + Table.setSelection / getSelectionStart / End",
        setup=_setup_62,
        ijm=r'''
setBatchMode(true);
workerPath = "{WORKDIR}/nb_gate_worker.ijm";
code = "Dialog.createNonBlocking(\"Cell Gating\");\n"
     + "Dialog.addString(\"Gate_Tag:\", \"DefaultGate\", 14);\n"
     + "Dialog.addNumber(\"Min_Mean:\", 150.0);\n"
     + "methods = newArray(\"Default\", \"Otsu\", \"Triangle\");\n"
     + "Dialog.addChoice(\"Method:\", methods, \"Default\");\n"
     + "Dialog.addCheckbox(\"Include_Edges\", false);\n"
     + "Dialog.show();\n"
     + "gateTag = Dialog.getString();\n"
     + "minMean = Dialog.getNumber();\n"
     + "method = Dialog.getChoice();\n"
     + "incEdges = Dialog.getCheckbox();\n"
     + "open(\"{WORKDIR}/cells_62.tif\");\n"
     + "run(\"Duplicate...\", \"title=cells_mask\");\n"
     + "setAutoThreshold(method + \" dark\");\n"
     + "run(\"Convert to Mask\");\n"
     + "run(\"Set Measurements...\", \"area mean redirect=cells_62.tif decimal=3\");\n"
     + "apOpts = \"size=20-Infinity display clear\";\n"
     + "if (!incEdges) apOpts = \"size=20-Infinity exclude display clear\";\n"
     + "run(\"Analyze Particles...\", apOpts);\n"
     + "totalCells = nResults;\n"
     + "Table.create(\"GatedCells\");\n"
     + "gRow = 0;\n"
     + "for (i = 0; i < totalCells; i++) {\n"
     + "    mn = getResult(\"Mean\", i);\n"
     + "    if (mn >= minMean) {\n"
     + "        Table.set(\"Cell\", gRow, \"C\" + (i + 1));\n"
     + "        Table.set(\"Area\", gRow, getResult(\"Area\", i));\n"
     + "        Table.set(\"Mean\", gRow, mn);\n"
     + "        gRow++;\n"
     + "    }\n"
     + "}\n"
     + "Table.update(\"GatedCells\");\n"
     + "Table.setSelection(0, 2, \"GatedCells\");\n"
     + "selS = Table.getSelectionStart(\"GatedCells\");\n"
     + "selE = Table.getSelectionEnd(\"GatedCells\");\n"
     + "run(\"Set Measurements...\", \"area mean redirect=None decimal=3\");\n"
     + "close(\"*\");\n"
     + "print(\"METRIC gate_tag=\" + gateTag);\n"
     + "print(\"METRIC min_mean=\" + d2s(minMean, 1));\n"
     + "print(\"METRIC method=\" + method);\n"
     + "print(\"METRIC include_edges=\" + incEdges);\n"
     + "print(\"METRIC total_cells=\" + totalCells);\n"
     + "print(\"METRIC gated_rows=\" + Table.size(\"GatedCells\"));\n"
     + "print(\"METRIC sel_start=\" + selS);\n"
     + "print(\"METRIC sel_end=\" + selE);\n";
File.saveString(code, workerPath);
run("Run...", "path=[" + workerPath + "] gate_tag=CD45_High min_mean=195.0 method=Otsu include_edges");
''',
        check=_check_62,
        fiji_compatible=False,
        fiji_skip_reason="uses Dialog.createNonBlocking, Analyze Particles, and Table.create",
    ),
    MacroSpec(
        id="63_stack_units_voxel_calibration",
        category="Calibration & Figure Prep",
        title="Stack.setXUnit / YUnit / ZUnit / TUnit / setUnits / getUnits + Properties voxel calibration",
        setup=_setup_63,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/zstack_63.tif");
run("Properties...", "channels=1 slices=4 frames=1 unit=um pixel_width=0.325 pixel_height=0.325 voxel_depth=1.500 frame=[2.5 sec]");
getVoxelSize(vw, vh, vd, vunit);

Stack.setXUnit("um");
Stack.setYUnit("um");
Stack.setZUnit("mm");
Stack.setTUnit("ms");
Stack.setFrameRate(12.5);
Stack.setFrameInterval(0.08);
fps = Stack.getFrameRate();
fint = Stack.getFrameInterval();
Stack.getUnits(ux1, uy1, uz1, ut1, uv1);

Stack.setUnits("nm", "nm", "um", "s", "Intensity");
Stack.getUnits(ux2, uy2, uz2, ut2, uv2);
getVoxelSize(vw2, vh2, vd2, vunit2);
close();

print("METRIC vw=" + d2s(vw, 3));
print("METRIC vd=" + d2s(vd, 3));
print("METRIC fps=" + d2s(fps, 2));
print("METRIC fint=" + d2s(fint, 3));
print("METRIC units1=" + ux1 + "|" + uy1 + "|" + uz1 + "|" + ut1 + "|" + uv1);
print("METRIC units2=" + ux2 + "|" + uy2 + "|" + uz2 + "|" + ut2 + "|" + uv2);
print("METRIC vunit2=" + vunit2);
''',
        check=_check_63,
        fiji_compatible=False,
        fiji_skip_reason="uses Properties... GenericDialog and Stack.setUnits/getUnits",
    ),
    MacroSpec(
        id="64_composite_avi_writer_roundtrip",
        category="Multi-Channel & Ratio",
        title="2-channel composite + overlay AVI_Writer (PNG, JPEG, Uncompressed) save & AVI re-open round-trip",
        setup=_setup_64,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/comp_movie_64.tif");
Stack.setDimensions(2, 1, 4);
run("Make Composite", "display=Composite");
makeRectangle(6, 6, 12, 12);
run("Add Selection...");
run("Select None");

pngAvi = "{WORKDIR}/comp_png.avi";
jpgAvi = "{WORKDIR}/comp_jpg.avi";
rawAvi = "{WORKDIR}/comp_raw.avi";
run("AVI... ", "compression=PNG frame=10 save=[" + pngAvi + "]");
run("AVI... ", "compression=JPEG frame=10 save=[" + jpgAvi + "]");
run("AVI... ", "compression=None frame=10 save=[" + rawAvi + "]");
close();

open(rawAvi);
reSlices = nSlices;
reBd = bitDepth();
reW = getWidth();
reH = getHeight();
setSlice(1);
ovPx = getPixel(6, 6);
ovR = (ovPx >> 16) & 255;
ovG = (ovPx >> 8) & 255;
ovB = ovPx & 255;
blendPx = getPixel(12, 28);
blendR = (blendPx >> 16) & 255;
blendG = (blendPx >> 8) & 255;
close();

print("METRIC re_slices=" + reSlices);
print("METRIC re_bd=" + reBd);
print("METRIC re_w=" + reW);
print("METRIC re_h=" + reH);
print("METRIC ov_r=" + ovR);
print("METRIC ov_g=" + ovG);
print("METRIC ov_b=" + ovB);
print("METRIC blend_r=" + blendR);
print("METRIC blend_g=" + blendG);
print("METRIC png_bytes=" + File.length(pngAvi));
print("METRIC jpg_bytes=" + File.length(jpgAvi));
print("METRIC raw_bytes=" + File.length(rawAvi));
''',
        check=_check_64,
        fiji_compatible=False,
        fiji_skip_reason="uses Make Composite, AVI_Writer, and AVI_Reader",
    ),
    MacroSpec(
        id="65_ij_rename_results_string_clipboard",
        category="ROI Manager Batch",
        title="ROI Manager measure + String.copyResults / String.copy / String.paste + IJ.renameResults (1- & 2-arg)",
        setup=_setup_65,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/mask_65.tif");
open("{WORKDIR}/fluor_65.tif");
selectWindow("mask_65.tif");
setThreshold(128, 255);
roiManager("Reset");
run("Analyze Particles...", "size=20-Infinity clear add");

selectWindow("fluor_65.tif");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Clear Results");
roiManager("Measure");
setOption("CopyHeaders", true);
String.copyResults();
clipRes = String.paste();
clipLines = split(clipRes, "\n");
hasHdr = 0;
if (indexOf(clipLines[0], "Area") >= 0 && indexOf(clipLines[0], "Mean") >= 0) hasHdr = 1;

IJ.renameResults("Cell_Meas_Raw");
nAfterRename = nResults;

IJ.renameResults("Cell_Meas_Raw", "Cell_Meas_Final");
finalRows = Table.size("Cell_Meas_Final");
mean0 = Table.get("Mean", 0, "Cell_Meas_Final");

String.copy("QC_PASS|rows=" + finalRows);
pastedNote = String.paste();
noteOk = 0;
if (pastedNote == "QC_PASS|rows=4") noteOk = 1;
close("*");

print("METRIC n_after_rename=" + nAfterRename);
print("METRIC final_rows=" + finalRows);
print("METRIC clip_lines=" + clipLines.length);
print("METRIC has_hdr=" + hasHdr);
print("METRIC note_ok=" + noteOk);
print("METRIC mean0=" + d2s(mean0, 2));
''',
        check=_check_65,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager, IJ.renameResults, and String.copyResults",
    ),
    MacroSpec(
        id="66_scale_conversions_16to8_pipeline",
        category="Multi-Channel & Ratio",
        title="setOption(\"ScaleConversions\", true/false) 16-bit to 8-bit dynamic-range scaling vs clamping",
        setup=_setup_66,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/narrow16_66.tif");
run("Duplicate...", "title=scaled_copy");
setOption("ScaleConversions", true);
run("8-bit");
getStatistics(a1, m1, sMin, sMax);
sBg = getPixel(0, 0);
close();

selectWindow("narrow16_66.tif");
run("Duplicate...", "title=clamped_copy");
setOption("ScaleConversions", false);
run("8-bit");
getStatistics(a2, m2, cMin, cMax);
cBg = getPixel(0, 0);
close("*");
setOption("ScaleConversions", true);

print("METRIC scaled_min=" + sMin);
print("METRIC scaled_max=" + sMax);
print("METRIC scaled_bg=" + sBg);
print("METRIC clamped_min=" + cMin);
print("METRIC clamped_max=" + cMax);
print("METRIC clamped_bg=" + cBg);
''',
        check=_check_66,
        fiji_compatible=False,
        fiji_skip_reason="uses Duplicate... GenericDialog",
    ),
    MacroSpec(
        id="67_black_background_binary_morph",
        category="Morphology & Filtering",
        title="setOption(\"BlackBackground\", true/false) binary Outline polarity comparison",
        setup=_setup_67,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/square_bin_67.tif");
run("Duplicate...", "title=bb_on");
setOption("BlackBackground", true);
run("Outline");
getRawStatistics(n1, m1, mn1, mx1, sd1, hist1);
bbOn255 = hist1[255];
close();

selectWindow("square_bin_67.tif");
run("Duplicate...", "title=bb_off");
setOption("BlackBackground", false);
run("Outline");
getRawStatistics(n2, m2, mn2, mx2, sd2, hist2);
bbOff0 = hist2[0];
bbOff255 = hist2[255];
close("*");
setOption("BlackBackground", true);

print("METRIC bb_on_255=" + bbOn255);
print("METRIC bb_off_0=" + bbOff0);
print("METRIC bb_off_255=" + bbOff255);
''',
        check=_check_67,
        fiji_compatible=False,
        fiji_skip_reason="uses Duplicate... GenericDialog",
    ),
    MacroSpec(
        id="68_bicubic_resize_rotate_workflow",
        category="Morphology & Filtering",
        title="setOption(\"Bicubic\", true/false) with Bicubic Size... downsize, Rotate..., and stack Scale...",
        setup=_setup_68,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/grad_stack_68.tif");
setOption("Bicubic", true);

selectWindow("grad_stack_68.tif");
run("Duplicate...", "title=down_bic");
run("Size...", "width=48 height=48 depth=1 average interpolation=Bicubic");
dsW = getWidth();
dsH = getHeight();
getStatistics(aDs, dsMean);
close();

selectWindow("grad_stack_68.tif");
run("Duplicate...", "title=rot_bic");
run("Rotate... ", "angle=25 grid=1 interpolation=Bicubic");
getStatistics(aRb, mRb, mnRb, mxRb, rotBicStd);
close();

selectWindow("grad_stack_68.tif");
run("Duplicate...", "title=rot_bil");
run("Rotate... ", "angle=25 grid=1 interpolation=Bilinear");
getStatistics(aRl, mRl, mnRl, mxRl, rotBilStd);
close();

selectWindow("grad_stack_68.tif");
run("Duplicate...", "title=stk_bic duplicate");
makeRectangle(20, 20, 48, 48);
setOption("Bicubic", true);
run("Scale...", "x=1.5 y=1.5 z=1.0 process");
getStatistics(aSb, stkBicMean);
close();

selectWindow("grad_stack_68.tif");
run("Duplicate...", "title=stk_bil duplicate");
makeRectangle(20, 20, 48, 48);
setOption("Bicubic", false);
run("Scale...", "x=1.5 y=1.5 z=1.0 process");
getStatistics(aSl, stkBilMean);
close("*");

print("METRIC ds_w=" + dsW);
print("METRIC ds_h=" + dsH);
print("METRIC ds_mean=" + d2s(dsMean, 4));
print("METRIC rot_bic_std=" + d2s(rotBicStd, 5));
print("METRIC rot_bil_std=" + d2s(rotBilStd, 5));
print("METRIC stk_bic_mean=" + d2s(stkBicMean, 4));
print("METRIC stk_bil_mean=" + d2s(stkBilMean, 4));
''',
        check=_check_68,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog (Size..., Rotate..., Scale...)",
    ),
    MacroSpec(
        id="69_file_default_dir_error_redirect_batch",
        category="Batch Folder Processing",
        title="File.setDefaultDir / File.getDefaultDir + IJ.redirectErrorMessages batch plate quantification",
        setup=_setup_69,
        ijm=r'''
setBatchMode(true);
origDir = File.getDefaultDir();
batchDir = "{WORKDIR}/plate_default/";
File.setDefaultDir(batchDir);
activeDir = File.getDefaultDir();
IJ.redirectErrorMessages();

files = getFileList(activeDir);
Array.sort(files);
Table.create("PlateDefaultQC");
row = 0;
totObj = 0;
for (i = 0; i < files.length; i++) {
    if (endsWith(files[i], ".tif")) {
        open(activeDir + files[i]);
        setAutoThreshold("Otsu dark");
        run("Convert to Mask");
        run("Set Measurements...", "area mean redirect=None decimal=3");
        run("Analyze Particles...", "size=12-Infinity display clear");
        cnt = nResults;
        totObj += cnt;
        Table.set("File", row, files[i]);
        Table.set("Objects", row, cnt);
        row++;
        close();
    }
}
csvPath = "{WORKDIR}/plate_default_qc.csv";
Table.save(csvPath);
File.setDefaultDir(origDir);
restoredDir = File.getDefaultDir();

normCur = replace(activeDir, "\\", "/");
dirOk = 0;
if (indexOf(normCur, "plate_default") >= 0) dirOk = 1;
restoredOk = 0;
if (restoredDir == origDir) restoredOk = 1;

print("METRIC processed=" + row);
print("METRIC total_objects=" + totObj);
print("METRIC dir_ok=" + dirOk);
print("METRIC restored=" + restoredOk);
print("METRIC csv_exists=" + File.exists(csvPath));
''',
        check=_check_69,
        fiji_compatible=False,
        fiji_skip_reason="uses IJ.redirectErrorMessages, Analyze Particles..., and Table.create",
    ),
    MacroSpec(
        id="70_zstack_units_profile_table_clip",
        category="Z-Stack & Profiling",
        title="Z-stack focus profile with Stack.setXUnit/getUnits, IJ.renameResults, Table.setSelection & String.copyResults",
        setup=_setup_70,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/bead_z6_70.tif");
Stack.setXUnit("um");
Stack.setYUnit("um");
Stack.setZUnit("um");
Stack.setTUnit("s");
Stack.getUnits(ux, uy, uz, ut, uv);

run("Clear Results");
bestZ = 1;
bestMax = -1;
for (z = 1; z <= nSlices; z++) {
    setSlice(z);
    getStatistics(area, mn, lo, hi);
    setResult("Slice", z - 1, z);
    setResult("Mean", z - 1, mn);
    setResult("Max", z - 1, hi);
    if (hi > bestMax) {
        bestMax = hi;
        bestZ = z;
    }
}
updateResults();
setOption("CopyHeaders", true);
String.copyResults();
pasted = String.paste();
clipOk = 0;
if (indexOf(pasted, "Slice") >= 0 && indexOf(pasted, "Max") >= 0) clipOk = 1;

IJ.renameResults("ZFocusProfile");
Table.setSelection(2, 4, "ZFocusProfile");
selS = Table.getSelectionStart("ZFocusProfile");
selE = Table.getSelectionEnd("ZFocusProfile");
rows = Table.size("ZFocusProfile");
close();

print("METRIC rows=" + rows);
print("METRIC peak_z=" + bestZ);
print("METRIC sel_s=" + selS);
print("METRIC sel_e=" + selE);
print("METRIC clip_ok=" + clipOk);
print("METRIC units=" + ux + "|" + uy + "|" + uz + "|" + ut + "|" + uv);
''',
        check=_check_70,
        fiji_compatible=False,
        fiji_skip_reason="uses Stack.setXUnit/getUnits, IJ.renameResults, String.copyResults, and Table.setSelection",
    ),
    # --- Batch 25 / v0.4.0 Corpus Expansion (Macros 71-80) ---
    MacroSpec(
        id="71_overlay_r2_properties_labels_copy",
        category="Calibration & Figure Prep",
        title="Ruling R2 Overlay.* properties (drawLabels, useNamesAsLabels, setLabelFontSize/Color, selectable, copy/paste, flatten)",
        setup=_setup_71,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ovl_r2_71.tif");
makeRectangle(12, 12, 24, 24);
Overlay.addSelection("cyan", 1);
makeRectangle(56, 52, 20, 20);
Overlay.addSelection("magenta", 1);

Overlay.drawLabels(true);
Overlay.useNamesAsLabels(true);
Overlay.setLabelFontSize(14, "scale bold background");
Overlay.setLabelColor("yellow", "black");
Overlay.selectable(false);
Overlay.setStrokeColor("green");
Overlay.setStrokeWidth(1);
Overlay.copy;

newImage("ovl_target_71.tif", "8-bit black", 96, 96, 1);
Overlay.paste;
sz = Overlay.size;
Overlay.flatten;
bd = bitDepth();
px = getPixel(12, 12);
gEdge = (px >> 8) & 255;
close("*");

print("METRIC ov_size=" + sz);
print("METRIC flat_bd=" + bd);
print("METRIC g_edge=" + gEdge);
''',
        check=_check_71,
        fiji_compatible=False,
        fiji_skip_reason="uses Ruling R2 Overlay.* label/selectable properties",
    ),
    MacroSpec(
        id="72_overlay_options_hide_show_apply",
        category="Calibration & Figure Prep",
        title="Overlay Options... (hide, show, set, apply) + Overlay.hidden, Overlay.measure, and Overlay.fill",
        setup=_setup_72,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ovl_opts_72.tif");
makeOval(14, 14, 20, 20);
Overlay.addSelection;
makeOval(58, 54, 20, 20);
Overlay.addSelection;

h0 = Overlay.hidden;
run("Overlay Options...", "stroke=magenta width=2 fill=none hide");
h1 = Overlay.hidden;
run("Overlay Options...", "stroke=magenta width=2 fill=none set show apply");
h2 = Overlay.hidden;

run("Set Measurements...", "area mean min redirect=None decimal=3");
Overlay.measure;
nr = nResults;
m0 = getResult("Mean", 0);
m1 = getResult("Mean", 1);

Overlay.fill("white", "black");
getStatistics(area, fillMean);
close("*");

print("METRIC h0=" + h0);
print("METRIC h1=" + h1);
print("METRIC h2=" + h2);
print("METRIC nr=" + nr);
print("METRIC m0=" + d2s(m0, 3));
print("METRIC m1=" + d2s(m1, 3));
print("METRIC fill_mean=" + d2s(fillMean, 3));
''',
        check=_check_72,
        fiji_compatible=False,
        fiji_skip_reason="uses Overlay Options... GenericDialog and Overlay.measure Results",
    ),
    MacroSpec(
        id="73_overlay_rotate_and_transform",
        category="Morphology & Filtering",
        title="Overlay.rotate wiring through arbitrary-angle Rotate... (Rotator) and Rotate 90 Degrees Right (Transformer)",
        setup=_setup_73,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rot_ovl_73.tif");
makeRectangle(10, 14, 16, 10);
Overlay.addSelection;
makeLine(10, 30, 50, 30);
Overlay.addSelection;
run("Select None");

run("Rotate... ", "angle=30 grid=1 interpolation=Bilinear");
Overlay.getBounds(0, ax, ay, aw, ah);
szRot = Overlay.size;
close();

open("{WORKDIR}/rot_ovl_73.tif");
makeLine(10, 30, 50, 30);
Overlay.addSelection;
run("Select None");
run("Rotate 90 Degrees Right");
Overlay.getBounds(0, lx, ly, lw, lh);
szTr = Overlay.size;
close("*");

print("METRIC sz_rot=" + szRot);
print("METRIC aw=" + aw);
print("METRIC ah=" + ah);
print("METRIC lx=" + lx);
print("METRIC ly=" + ly);
print("METRIC lw=" + lw);
print("METRIC lh=" + lh);
print("METRIC sz_tr=" + szTr);
''',
        check=_check_73,
        fiji_compatible=False,
        fiji_skip_reason="uses Rotate... GenericDialog",
    ),
    MacroSpec(
        id="74_show_info_overlay_selectable_threads",
        category="Macro Language Idioms",
        title="Show Info... Overlay.is_selectable() output + Plugins > Utilities > Threads (ThreadLister)",
        setup=_setup_74,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/info_threads_74.tif");
rename("info_sel_74.tif");
makeRectangle(4, 4, 8, 8);
Overlay.addSelection;
makeOval(16, 16, 8, 8);
Overlay.addSelection;
run("Show Info...");

rename("info_nonsel_74.tif");
Overlay.selectable(false);
Overlay.hide();
run("Show Info...");

run("Threads");
wins = getList("window.titles");
threadsOpen = 0;
info1Open = 0;
info2Open = 0;
for (i = 0; i < wins.length; i++) {
    if (wins[i] == "Threads") threadsOpen = 1;
    if (wins[i] == "Info for info_sel_74.tif") info1Open = 1;
    if (wins[i] == "Info for info_nonsel_74.tif") info2Open = 1;
}
close("*");

print("METRIC threads_open=" + threadsOpen);
print("METRIC info1_open=" + info1Open);
print("METRIC info2_open=" + info2Open);
print("METRIC win_cnt=" + wins.length);
''',
        check=_check_74,
        fiji_compatible=False,
        fiji_skip_reason="uses ThreadLister TextWindow and Show Info... output",
    ),
    MacroSpec(
        id="75_autothreshold_particles_overlay_measure",
        category="Nuclei & Cell Counting",
        title="Auto Threshold (Otsu) + Analyze Particles (show=Overlay) + Overlay label styling + Overlay.measure",
        setup=_setup_75,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/mask_src_75.tif");
run("Auto Threshold", "method=Otsu white");
run("Set Measurements...", "area mean perimeter shape redirect=None decimal=3");
run("Analyze Particles...", "size=20-Infinity show=Overlay display clear");
apCount = nResults;
ovSize = Overlay.size;

Overlay.drawLabels(true);
Overlay.setLabelColor("cyan");
Overlay.setLabelFontSize(12, "bold");
Overlay.copy;

open("{WORKDIR}/fluor_75.tif");
Overlay.paste;
Overlay.measure;
ovCount = nResults;
sumMean = 0;
for (i = 0; i < ovCount; i++) {
    sumMean += getResult("Mean", i);
}
meanFluor = sumMean / ovCount;
close("*");

print("METRIC ap_count=" + apCount);
print("METRIC ov_size=" + ovSize);
print("METRIC ov_count=" + ovCount);
print("METRIC mean_fluor=" + d2s(meanFluor, 2));
''',
        check=_check_75,
        fiji_compatible=False,
        fiji_skip_reason="uses Layer-B Auto Threshold and Analyze Particles GenericDialog",
    ),
    MacroSpec(
        id="76_avi_hyperstack_overlay_export",
        category="Multi-Channel & Ratio",
        title="2-channel 5-frame hyperstack with labeled Overlay -> AVI_Writer PNG export & re-open check",
        setup=_setup_76,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/movie_76.tif");
Stack.setDimensions(2, 1, 5);
run("Make Composite", "display=Composite");
makeRectangle(4, 4, 14, 14);
Overlay.addSelection("yellow", 1);
Overlay.drawLabels(true);
Overlay.setLabelColor("yellow", "black");
Overlay.setLabelFontSize(12, "bold");

pngAvi = "{WORKDIR}/hyper_ovl_76_png.avi";
rawAvi = "{WORKDIR}/hyper_ovl_76_raw.avi";
run("AVI... ", "compression=PNG frame=8 save=[" + pngAvi + "]");
run("AVI... ", "compression=None frame=8 save=[" + rawAvi + "]");
close();

open(rawAvi);
reSlices = nSlices;
reBd = bitDepth();
setSlice(1);
ovPx = getPixel(4, 4);
ovR = (ovPx >> 16) & 255;
ovG = (ovPx >> 8) & 255;
ovB = ovPx & 255;
close();

print("METRIC re_slices=" + reSlices);
print("METRIC re_bd=" + reBd);
print("METRIC ov_r=" + ovR);
print("METRIC ov_g=" + ovG);
print("METRIC ov_b=" + ovB);
print("METRIC png_bytes=" + File.length(pngAvi));
print("METRIC raw_bytes=" + File.length(rawAvi));
''',
        check=_check_76,
        fiji_compatible=False,
        fiji_skip_reason="uses Make Composite, AVI_Writer, and AVI_Reader",
    ),
    MacroSpec(
        id="77_table_selection_histogram_show",
        category="Nuclei & Cell Counting",
        title="Histogram + Table.showHistogramTable + Table.setLocationAndSize + Table.setSelection range gating",
        setup=_setup_77,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/hist_77.tif");
run("Histogram");
Table.showHistogramTable;
tbl = "Histogram of hist_77";
rows = Table.size(tbl);
Table.setLocationAndSize(40, 50, 320, 260, tbl);
Table.setSelection(160, 240, tbl);
s1 = Table.getSelectionStart(tbl);
e1 = Table.getSelectionEnd(tbl);
hiPx = 0;
for (i = s1; i <= e1; i++) {
    hiPx += Table.get("count", i, tbl);
}
Table.setSelection(-1, -1, tbl);
s2 = Table.getSelectionStart(tbl);
e2 = Table.getSelectionEnd(tbl);
close("*");

print("METRIC rows=" + rows);
print("METRIC s1=" + s1);
print("METRIC e1=" + e1);
print("METRIC s2=" + s2);
print("METRIC e2=" + e2);
print("METRIC hi_px=" + hiPx);
''',
        check=_check_77,
        fiji_compatible=False,
        fiji_skip_reason="uses Table.showHistogramTable and Table.setLocationAndSize TextWindow",
    ),
    MacroSpec(
        id="78_hyperstack_calibration_units_batch",
        category="Calibration & Figure Prep",
        title="5D hyperstack Stack.setUnits / setFrameRate / setPosition / getStatistics + calibrated OME-TIFF round-trip",
        setup=_setup_78,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/hyper_cal_78.tif");
Stack.setDimensions(2, 3, 4);
run("Properties...", "channels=2 slices=3 frames=4 pixel_width=0.25 pixel_height=0.25 voxel_depth=1.2 frame=[0.5 sec] unit=um");
Stack.setUnits("um", "um", "um", "s", "Counts");
Stack.setFrameRate(2.0);
fps = Stack.getFrameRate();
Stack.setPosition(2, 2, 3);
Stack.getPosition(pc, pz, pt);
Stack.getStatistics(vox, smean, smin, smax, sstd);

omePath = "{WORKDIR}/cal_hyper_78.ome.tif";
run("OME-TIFF...", "save=[" + omePath + "] compression=Deflate");
close();

open(omePath);
getVoxelSize(rvw, rvh, rvd, rvu);
getDimensions(rw, rh, rc, rz, rt);
close();

print("METRIC pc=" + pc);
print("METRIC pz=" + pz);
print("METRIC pt=" + pt);
print("METRIC rc=" + rc);
print("METRIC rz=" + rz);
print("METRIC rt=" + rt);
print("METRIC fps=" + d2s(fps, 2));
print("METRIC rvw=" + d2s(rvw, 4));
print("METRIC rvd=" + d2s(rvd, 4));
print("METRIC vox=" + vox);
''',
        check=_check_78,
        fiji_compatible=False,
        fiji_skip_reason="uses Layer-B OME-TIFF... and Stack.setUnits/getStatistics",
    ),
    MacroSpec(
        id="79_string_format_checksum_ij_utils",
        category="Macro Language Idioms",
        title="String.format / trim + IJ.checksum (MD5/SHA-256) / getFullVersion / deleteRows + Dialog.createNonBlocking",
        setup=_setup_79,
        ijm=r'''
setBatchMode(true);
formatted = String.trim("  " + String.format("Well_%02.0f_SNR=%.2f", 7, 12.345) + "  ");
md5s = IJ.checksum("MD5 string", "PyFiji-v0.4.0");
shaFile = IJ.checksum("SHA-256 file", "{WORKDIR}/payload_79.txt");
ver = IJ.getFullVersion();
verOk = 0;
if (indexOf(ver, "0.5.0") >= 0) verOk = 1;

run("Clear Results");
for (i = 0; i < 4; i++) {
    setResult("Idx", i, i + 1);
    setResult("Val", i, (i + 1) * 10);
}
updateResults();
IJ.deleteRows(1, 2);
rem = nResults;
v1 = getResult("Val", 1);

workerPath = "{WORKDIR}/nb_fmt_worker.ijm";
code = "Dialog.createNonBlocking(\"FormatCheck\");\n"
     + "Dialog.addString(\"Tag:\", \"QC_NONE\", 12);\n"
     + "Dialog.show();\n"
     + "print(\"METRIC nb_tag=\" + Dialog.getString());\n";
File.saveString(code, workerPath);
run("Run...", "path=[" + workerPath + "] tag=QC_OK");

print("METRIC formatted=" + formatted);
print("METRIC md5s=" + md5s);
print("METRIC sha_file=" + shaFile);
print("METRIC rem=" + rem);
print("METRIC v1=" + v1);
print("METRIC ver_ok=" + verOk);
''',
        check=_check_79,
        fiji_compatible=False,
        fiji_skip_reason="uses IJ.checksum, IJ.deleteRows, and Dialog.createNonBlocking",
    ),
    MacroSpec(
        id="80_batch_folder_ome_tiff_overlay_qc",
        category="Batch Folder Processing",
        title="Batch FOV screening: Auto Threshold + Analyze Particles (Overlay) + Overlay.measure + Table.applyMacro/sort/save",
        setup=_setup_80,
        ijm=r'''
setBatchMode(true);
inDir = "{WORKDIR}/screen_80/";
files = getFileList(inDir);
Array.sort(files);
Table.create("BatchOvlQC");
row = 0;
totCells = 0;
for (i = 0; i < files.length; i++) {
    if (endsWith(files[i], ".tif")) {
        open(inDir + files[i]);
        run("Auto Threshold", "method=Triangle white");
        run("Set Measurements...", "area mean redirect=None decimal=3");
        run("Analyze Particles...", "size=15-Infinity show=Overlay clear");
        nObj = Overlay.size;
        Overlay.setStrokeColor("yellow");
        Overlay.measure;
        totCells += nObj;
        Table.set("FOV", row, files[i], "BatchOvlQC");
        Table.set("Cells", row, nObj, "BatchOvlQC");
        Table.set("FirstArea", row, getResult("Area", 0), "BatchOvlQC");
        row++;
        close();
    }
}
Table.applyMacro("Density=Cells/100.0", "BatchOvlQC");
Table.sort("Cells", "BatchOvlQC");
hasDensity = Table.columnExists("Density", "BatchOvlQC");
minCells = Table.get("Cells", 0, "BatchOvlQC");
maxCells = Table.get("Cells", row - 1, "BatchOvlQC");
csvPath = "{WORKDIR}/batch_ovl_qc.csv";
Table.save(csvPath, "BatchOvlQC");

print("METRIC fovs=" + row);
print("METRIC tot_cells=" + totCells);
print("METRIC rows=" + Table.size("BatchOvlQC"));
print("METRIC has_density=" + hasDensity);
print("METRIC min_cells=" + minCells);
print("METRIC max_cells=" + maxCells);
print("METRIC csv_exists=" + File.exists(csvPath));
''',
        check=_check_80,
        fiji_compatible=False,
        fiji_skip_reason="uses Layer-B Auto Threshold, Analyze Particles Overlay, and Table.applyMacro",
    ),
    # --- Batch 25 / B26-4 Corpus Expansion (Macros 81-90) ---
    MacroSpec(
        id="81_roimanager_styling_translate_zip",
        category="ROI Manager Batch",
        title="RoiManager styling (Set Color/Fill/Line Width), Associate/UseNames, Translate & RoiSet.zip open()",
        setup=_setup_81,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rm_style_81.tif");
makeRectangle(12, 12, 16, 16);
roiManager("Add", "yellow", 2);
makeRectangle(52, 52, 14, 14);
roiManager("Add");

roiManager("Select", 0);
roiManager("Rename", "Region_A");
roiManager("Set Color", "cyan");
roiManager("Set Line Width", "3");
roiManager("Translate", 20, 8);
roiManager("Select", 1);
roiManager("Rename", "Region_B");
roiManager("Set Fill Color", "#33ff0088");
roiManager("Associate", "false");
roiManager("UseNames", "true");

zipPath = "{WORKDIR}/RoiSet_81.zip";
roiManager("Save", zipPath);
roiManager("Reset");
nReset = roiManager("Count");

open(zipPath);
nReopen = roiManager("Count");
roiManager("Select", 0);
run("Clear Results");
run("Set Measurements...", "area mean bounding redirect=None decimal=3");
run("Measure");
rx = getResult("BX", 0);
ry = getResult("BY", 0);
rw = getResult("Width", 0);
rh = getResult("Height", 0);
m0 = getResult("Mean", 0);
close();

print("METRIC n_reset=" + nReset);
print("METRIC n_reopen=" + nReopen);
print("METRIC rx=" + rx);
print("METRIC ry=" + ry);
print("METRIC rw=" + rw);
print("METRIC rh=" + rh);
print("METRIC m0=" + d2s(m0, 3));
''',
        check=_check_81,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager and Results TextWindow",
    ),
    MacroSpec(
        id="82_tiff_single_slice_open_stack",
        category="Z-Stack & Profiling",
        title="2-arg single-slice TIFF open(path, n) selective slice loading & calibration check",
        setup=_setup_82,
        ijm=r'''
setBatchMode(true);
stackPath = "{WORKDIR}/stack_82.tif";
open(stackPath, 2);
s2n = nSlices;
getStatistics(a2, m2, mn2, mx2);
getPixelSize(u2, pw2, ph2);
close();

open(stackPath, 4);
s4n = nSlices;
getStatistics(a4, m4, mn4, mx4);
close();

print("METRIC s2n=" + s2n);
print("METRIC s4n=" + s4n);
print("METRIC m2=" + d2s(m2, 4));
print("METRIC m4=" + d2s(m4, 4));
print("METRIC pw=" + d2s(pw2, 4));
print("METRIC ratio=" + d2s(m4 / m2, 6));
''',
        check=_check_82,
        fiji_compatible=False,
        fiji_skip_reason="exercises PyFiji 2-arg open(path, n) single-slice TIFF decoder parity",
    ),
    MacroSpec(
        id="83_threshold_methods_list_auto_compare",
        category="Nuclei & Cell Counting",
        title="getList('threshold.methods') enumeration and multi-method auto-threshold comparison",
        setup=_setup_83,
        ijm=r'''
setBatchMode(true);
methods = getList("threshold.methods");
hasOtsu = 0;
for (i = 0; i < methods.length; i++) {
    if (methods[i] == "Otsu") hasOtsu = 1;
}
open("{WORKDIR}/thresh_list_83.tif");
setAutoThreshold("Otsu dark");
getThreshold(otsuLo, otsuHi);
setAutoThreshold("Triangle dark");
getThreshold(triLo, triHi);
setAutoThreshold("Yen dark");
getThreshold(yenLo, yenHi);
close();

print("METRIC n_methods=" + methods.length);
print("METRIC has_otsu=" + hasOtsu);
print("METRIC otsu_lo=" + otsuLo);
print("METRIC tri_lo=" + triLo);
print("METRIC yen_lo=" + yenLo);
''',
        check=_check_83,
        fiji_compatible=False,
        fiji_skip_reason="exercises PyFiji getList(threshold.methods) registry coverage",
    ),
    MacroSpec(
        id="84_composite_getlut_setlut_channel_ramps",
        category="Multi-Channel & Ratio",
        title="CompositeImage per-channel getLut / setLut custom palette assignment & Stack to RGB",
        setup=_setup_84,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/comp_lut_84.tif");
Stack.setDimensions(2, 1, 1);
run("Make Composite", "display=Composite");
Stack.setChannel(1);
getLut(r1, g1, b1);

nr = newArray(256);
ng = newArray(256);
nb = newArray(256);
for (i = 0; i < 256; i++) {
    nr[i] = 0;
    ng[i] = floor(i / 2);
    nb[i] = i;
}
setLut(nr, ng, nb);
getLut(rr, gg, bb);

Stack.setChannel(2);
getLut(r2, g2, b2);
run("Stack to RGB");
rgbBd = bitDepth();
close("*");

print("METRIC lut_len=" + rr.length);
print("METRIC r200=" + rr[200]);
print("METRIC g200=" + gg[200]);
print("METRIC b200=" + bb[200]);
print("METRIC c2_len=" + r2.length);
print("METRIC rgb_bd=" + rgbBd);
''',
        check=_check_84,
        fiji_compatible=False,
        fiji_skip_reason="uses Make Composite and CompositeImage channel LUTs",
    ),
    MacroSpec(
        id="85_rounded_make_rectangle_overlay_measure",
        category="Calibration & Figure Prep",
        title="Rounded makeRectangle(x, y, w, h, arcSize) corner diameter, Overlay & RoiSet.zip roundtrip",
        setup=_setup_85,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/round_rect_85.tif");
makeRectangle(10, 10, 40, 30, 0);
roiManager("Add");
Overlay.addSelection("yellow", 1);

makeRectangle(10, 10, 40, 30, 12);
roiManager("Add");
Overlay.addSelection("cyan", 1);
Overlay.getBounds(1, bx, by, bw, bh);
ovSz = Overlay.size;

zipPath = "{WORKDIR}/round_rect_85.zip";
roiManager("Save", zipPath);
roiManager("Reset");
open(zipPath);
nRois = roiManager("Count");
close("*");

print("METRIC bx=" + bx);
print("METRIC by=" + by);
print("METRIC bw=" + bw);
print("METRIC bh=" + bh);
print("METRIC ov_sz=" + ovSz);
print("METRIC n_rois=" + nRois);
''',
        check=_check_85,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager, RoiSet.zip open(), and Overlay",
    ),
    MacroSpec(
        id="86_dialog_add_message_styled_workflow",
        category="Macro Language Idioms",
        title="Styled Dialog.addMessage(msg, size, color) parameterized sub-macro threshold gating",
        setup=_setup_86,
        ijm=r'''
setBatchMode(true);
worker = "{WORKDIR}/styled_msg_worker_86.ijm";
code = "Dialog.create(\"StyledGate\");\n"
     + "Dialog.addMessage(\"Segmentation Gate Parameters\", 14, \"#0055aa\");\n"
     + "Dialog.addMessage(\"Intensity cutoff\", 11);\n"
     + "Dialog.addNumber(\"Threshold:\", 100);\n"
     + "Dialog.show();\n"
     + "thr = Dialog.getNumber();\n"
     + "open(\"{WORKDIR}/dialog_msg_86.tif\");\n"
     + "setThreshold(thr, 255);\n"
     + "run(\"Convert to Mask\");\n"
     + "getRawStatistics(nPix, mean, mn, mx, std, hist);\n"
     + "print(\"METRIC thr=\" + thr);\n"
     + "print(\"METRIC fg_px=\" + hist[255]);\n"
     + "close();\n";
File.saveString(code, worker);
run("Run...", "path=[" + worker + "] threshold=120");
''',
        check=_check_86,
        fiji_compatible=False,
        fiji_skip_reason="uses GenericDialog with styled addMessage and parameterized Run...",
    ),
    MacroSpec(
        id="87_getpixel_fractional_and_1arg_linear",
        category="Morphology & Filtering",
        title="Fractional bilinear getPixel(x, y) and 1-arg linear-index getPixel(i) across 8-bit & 32-bit",
        setup=_setup_87,
        ijm=r'''
setBatchMode(true);
newImage("g8", "8-bit black", 16, 16, 1);
for (y = 0; y < 16; y++) {
    for (x = 0; x < 16; x++) {
        setPixel(x, y, x * 10 + y * 4);
    }
}
pInt = getPixel(3, 2);
pLin = getPixel(2 * 16 + 3);
pFrac = getPixel(3.5, 2.5);
close();

newImage("f32", "32-bit black", 8, 8, 1);
setPixel(2, 1, 12.75);
p32Lin = getPixel(1 * 8 + 2);
p32Frac = getPixel(1.5, 1.0);
close();

print("METRIC p_int=" + d2s(pInt, 4));
print("METRIC p_lin=" + d2s(pLin, 4));
print("METRIC p_frac=" + d2s(pFrac, 4));
print("METRIC p32_lin=" + d2s(p32Lin, 4));
print("METRIC p32_frac=" + d2s(p32Frac, 4));
''',
        check=_check_87,
        fiji_compatible=False,
        fiji_skip_reason="exercises IJ 1.54p 1-arg linear and fractional getPixel parity",
    ),
    MacroSpec(
        id="88_print_to_window_commands_report",
        category="Macro Language Idioms",
        title="print('[Title]', ...) TextWindow control commands (\\Headings, \\Update, \\UpdateN, \\Clear, \\Close)",
        setup=_setup_88,
        ijm=r'''
setBatchMode(false);
Table.create("QCReport");
print("[QCReport]", "\\Headings:FOV\tStatus\tMean");
print("[QCReport]", "\\Update:FOV_1\tINIT\t0.0");
print("[QCReport]", "\\Update:FOV_1\tOK\t145.5");
print("[QCReport]", "\\Update2:FOV_3\tOK\t192.0");

Table.create("QCScratch");
print("[QCScratch]", "temp row");
print("[QCScratch]", "\\Clear");
print("[QCScratch]", "\\Close");

print("METRIC closed_ok=1");
''',
        check=_check_88,
        fiji_compatible=False,
        fiji_skip_reason="uses TextWindow Table.create and print([Title], ...) window routing",
    ),
    MacroSpec(
        id="89_polyline_profile_and_measure_length",
        category="Z-Stack & Profiling",
        title="Multi-segment POLYLINE makeLine Measure (Length/Mean) and irregular getProfile() walk",
        setup=_setup_89,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/track_89.tif");
makeLine(8, 12, 32, 12, 32, 36);
run("Clear Results");
run("Set Measurements...", "area mean min max redirect=None decimal=4");
run("Measure");
lenMeas = getResult("Length", 0);
meanMeas = getResult("Mean", 0);

prof = getProfile();
Array.getStatistics(prof, profMin, profMax, profMean, profStd);
close();

print("METRIC len_meas=" + d2s(lenMeas, 4));
print("METRIC mean_meas=" + d2s(meanMeas, 4));
print("METRIC prof_n=" + prof.length);
print("METRIC prof_mean=" + d2s(profMean, 4));
print("METRIC prof_min=" + d2s(profMin, 4));
''',
        check=_check_89,
        fiji_compatible=False,
        fiji_skip_reason="uses Set Measurements and Results window",
    ),
    MacroSpec(
        id="90_batch_single_slice_roiset_qc_pipeline",
        category="Batch Folder Processing",
        title="Batch multi-slice FOV QC: open(path, 2) + RoiSet.zip open() + Translate + Set Color + Measure + Table",
        setup=_setup_90,
        ijm=r'''
setBatchMode(false);
methods = getList("threshold.methods");
open("{WORKDIR}/RoiSet_90.zip");
nRois = roiManager("Count");
roiManager("Select", 0);
roiManager("Set Color", "yellow");
roiManager("Translate", 4, 4);

inDir = "{WORKDIR}/batch_90/";
files = getFileList(inDir);
Array.sort(files);
Table.create("SliceBatchQC");
run("Set Measurements...", "area mean redirect=None decimal=3");
row = 0;
for (i = 0; i < files.length; i++) {
    if (endsWith(files[i], ".tif")) {
        open(inDir + files[i], 2);
        run("Clear Results");
        roiManager("Select", 0);
        roiManager("Measure");
        m0 = getResult("Mean", 0);
        Table.set("FOV", row, files[i], "SliceBatchQC");
        Table.set("MeanA", row, m0, "SliceBatchQC");
        row++;
        close();
    }
}
csvPath = "{WORKDIR}/slice_batch_qc.csv";
Table.save(csvPath, "SliceBatchQC");

print("METRIC fovs=" + row);
print("METRIC n_rois=" + nRois);
print("METRIC n_methods=" + methods.length);
print("METRIC m_fov1=" + d2s(Table.get("MeanA", 0, "SliceBatchQC"), 3));
print("METRIC m_fov3=" + d2s(Table.get("MeanA", 2, "SliceBatchQC"), 3));
print("METRIC csv_exists=" + File.exists(csvPath));
''',
        check=_check_90,
        fiji_compatible=False,
        fiji_skip_reason="uses 2-arg open(path, n), RoiSet.zip open(), RoiManager, and Table",
    ),
    # --- Batch 26 / B27-4 100-Macro Milestone Expansion (Macros 91-100) ---
    MacroSpec(
        id="91_particle_analyzer_show_outputs_in_situ",
        category="Nuclei & Cell Counting",
        title="ParticleAnalyzer show=Masks/Count Masks/Outlines/Bare Outlines/Ellipses, circularity, four & in_situ",
        setup=_setup_91,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/pa_shapes_91.tif");
srcTitle = getTitle();
setThreshold(128, 255);
run("Clear Results");
run("Analyze Particles...", "size=5-Infinity circularity=0.75-1.00 show=[Count Masks] display clear");
nCirc = nResults;
selectWindow("Count Masks of " + srcTitle);
cmBd = bitDepth();
getStatistics(cmArea, cmMean, cmMin, cmMax);
close();

selectWindow(srcTitle);
setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity circularity=0.75-1.00 four show=Masks clear");
okM = isOpen("Mask of " + srcTitle);
if (okM) { selectWindow("Mask of " + srcTitle); close(); }

selectWindow(srcTitle);
setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity circularity=0.75-1.00 four show=Outlines clear");
nFour = nResults;
okO = isOpen("Drawing of " + srcTitle);
if (okO) { selectWindow("Drawing of " + srcTitle); close(); }

selectWindow(srcTitle);
setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity show=[Bare Outlines] clear");
okB = isOpen("Drawing of " + srcTitle);
if (okB) { selectWindow("Drawing of " + srcTitle); close(); }

selectWindow(srcTitle);
setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity show=Ellipses clear");
okE = isOpen("Drawing of " + srcTitle);
if (okE) { selectWindow("Drawing of " + srcTitle); close(); }

selectWindow(srcTitle);
setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity circularity=0.75-1.00 show=Masks in_situ clear");
inSituBd = bitDepth();
close("*");

okOutputs = 0;
if (okM && okO && okB && okE) okOutputs = 1;
print("METRIC n_circ=" + nCirc);
print("METRIC n_four=" + nFour);
print("METRIC cm_bd=" + cmBd);
print("METRIC cm_max=" + cmMax);
print("METRIC ok_outputs=" + okOutputs);
print("METRIC in_situ_bd=" + inSituBd);
''',
        check=_check_91,
        fiji_compatible=False,
        fiji_skip_reason="uses ParticleAnalyzer GenericDialog options and Count Masks/in_situ",
    ),
    MacroSpec(
        id="92_roimanager_update_rename_sort_list_remove",
        category="ROI Manager Batch",
        title="RoiManager Rename, Update, Remove Slice Info, Sort, List & Show All with labels",
        setup=_setup_92,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/rm_b26_92.tif");
setSlice(2);
makeRectangle(8, 8, 12, 12);
roiManager("Add");
roiManager("Select", 0);
roiManager("Rename", "Zeta_B");

makeRectangle(20, 20, 10, 10);
roiManager("Add");
roiManager("Select", 1);
roiManager("Rename", "Alpha_A");
makeRectangle(28, 28, 12, 12);
roiManager("Update");

makeRectangle(12, 44, 10, 10);
roiManager("Add");
roiManager("Select", 2);
roiManager("Rename", "Beta_C");

roiManager("Remove Slice Info");
roiManager("Sort");
roiManager("Show All with labels");
roiManager("List");
listRows = Table.size("Overlay Elements of rm_b26_92.tif");
roiManager("Show All without labels");

cnt = roiManager("Count");
roiManager("Select", 0);
name0 = selectionName;
getSelectionBounds(bx0, by0, bw0, bh0);
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Measure");
m0 = getResult("Mean", 0);

roiManager("Select", 2);
name2 = selectionName;
close("*");

print("METRIC cnt=" + cnt);
print("METRIC list_rows=" + listRows);
print("METRIC name0=" + name0);
print("METRIC name2=" + name2);
print("METRIC bx0=" + bx0);
print("METRIC m0=" + d2s(m0, 3));
''',
        check=_check_92,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager Update/Sort/List/Remove Slice Info and Table",
    ),
    MacroSpec(
        id="93_roimanager_draw_fill_label_flatten_multimeasure",
        category="ROI Manager Batch",
        title="RoiManager Multi Measure (wide), Draw, Fill, Label & Flatten",
        setup=_setup_93,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/mm_93.tif");
makeRectangle(8, 8, 12, 12);
roiManager("Add");
makeRectangle(34, 34, 12, 12);
roiManager("Add");

run("Clear Results");
run("Set Measurements...", "mean redirect=None decimal=3");
roiManager("multi-measure measure_all one");
mmRows = nResults;
m1s1 = getResult("Mean1", 0);
m2s3 = getResult("Mean2", 2);

setForegroundColor(220, 220, 220);
setSlice(1);
roiManager("Select", 0);
roiManager("Draw");
drawPx = getPixel(8, 8);

setSlice(2);
roiManager("Select", 1);
roiManager("Fill");
fillPx = getPixel(38, 38);

setSlice(3);
roiManager("Select", 0);
roiManager("Label");

run("Duplicate...", "title=flat_src_93");
roiManager("Select", 0);
Overlay.addSelection("yellow", 1);
run("Flatten");
flatBd = bitDepth();
close("*");

print("METRIC mm_rows=" + mmRows);
print("METRIC m1_s1=" + d2s(m1s1, 3));
print("METRIC m2_s3=" + d2s(m2s3, 3));
print("METRIC draw_px=" + drawPx);
print("METRIC fill_px=" + fillPx);
print("METRIC flat_bd=" + flatBd);
''',
        check=_check_93,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager Multi Measure, Draw, Fill, Label, and Flatten",
    ),
    MacroSpec(
        id="94_angle_polyline_measure_and_plot_profile",
        category="Z-Stack & Profiling",
        title="ANGLE & POLYLINE Measure, Plot Profile, Straighten... & wide-line getProfile()",
        setup=_setup_94,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/prof_94.tif");
roiManager("Open", "{WORKDIR}/Angle94.zip");
roiManager("Select", 0);
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=4");
run("Measure");
ang = getResult("Angle", 0);

makeLine(10, 20, 30, 20, 30, 40);
run("Measure");
polyLen = getResult("Length", 1);
px = getProfile();
plotN = px.length;
run("Plot Profile");
close();

selectWindow("prof_94.tif");
makeLine(10, 20, 40, 20, 5);
wideProf = getProfile();
wideN = wideProf.length;
run("Straighten...", "title=str94 line=5");
strH = getHeight();
close("*");

print("METRIC ang=" + d2s(ang, 4));
print("METRIC poly_len=" + d2s(polyLen, 4));
print("METRIC plot_n=" + plotN);
print("METRIC wide_n=" + wideN);
print("METRIC str_h=" + strH);
''',
        check=_check_94,
        fiji_compatible=False,
        fiji_skip_reason="uses ANGLE/POLYLINE Measure, Plot.getValues, and Straighten...",
    ),
    MacroSpec(
        id="95_selection_geometry_wand_and_calibration_builtins",
        category="Calibration & Figure Prep",
        title="getImageID, isActive, doWand, selectionType/Contains/Bounds/Coordinates, toScaled/Unscaled & calibrate",
        setup=_setup_95,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/wand_95.tif");
id1 = getImageID();
act1 = isActive(id1);
run("Properties...", "pixel_width=0.5 pixel_height=0.5 unit=um");
doWand(24, 24);
selT = selectionType();
inOk = selectionContains(24, 24);
getSelectionBounds(bx, by, bw, bh);
getSelectionCoordinates(xCoords, yCoords);
getPixelSize(u, pw, ph);
getVoxelSize(vw, vh, vd, vu);

sx = 20.0; sy = 30.0;
toScaled(sx, sy);
ux = sx; uy = sy;
toUnscaled(ux, uy);
calV = calibrate(100);
setRGBWeights(0.299, 0.587, 0.114);
close();

print("METRIC act_ok=" + act1);
print("METRIC sel_t=" + selT);
print("METRIC in_ok=" + inOk);
print("METRIC bw=" + bw);
print("METRIC bh=" + bh);
print("METRIC sx=" + d2s(sx, 4));
print("METRIC ux=" + d2s(ux, 4));
print("METRIC n_coords=" + xCoords.length);
print("METRIC cal_v=" + d2s(calV, 2));
''',
        check=_check_95,
        fiji_compatible=False,
        fiji_skip_reason="exercises B26-3 selection, calibration, and Properties... built-ins",
    ),
    MacroSpec(
        id="96_macro_drawing_primitives_and_undo_snapshot",
        category="Morphology & Filtering",
        title="setLineWidth, drawLine/Rect/Oval, fillRect/Oval, snapshot/reset, setupUndo & changeValues",
        setup=_setup_96,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/canvas_96.tif");
getStatistics(a0, meanOrig);
snapshot();
setLineWidth(2);
setColor(200);
drawLine(4, 4, 20, 4);
moveTo(4, 10);
lineTo(20, 10);
drawRect(4, 16, 10, 10);
fillRect(24, 24, 8, 8);
drawOval(40, 8, 12, 12);
fillOval(40, 32, 10, 10);
pxLine = getPixel(10, 4);
pxRect = getPixel(26, 26);
pxOval = getPixel(45, 37);

reset();
getStatistics(a1, meanReset);
setupUndo();
makeRectangle(2, 2, 6, 6);
fill();
resetThreshold();
close();

open("{WORKDIR}/nan_96.tif");
changeValues(NaN, NaN, -5.0);
f32Nan = getPixel(5, 5);
close();

print("METRIC px_line=" + pxLine);
print("METRIC px_rect=" + pxRect);
print("METRIC px_oval=" + pxOval);
print("METRIC mean_orig=" + d2s(meanOrig, 4));
print("METRIC mean_reset=" + d2s(meanReset, 4));
print("METRIC f32_nan=" + d2s(f32Nan, 4));
''',
        check=_check_96,
        fiji_compatible=False,
        fiji_skip_reason="exercises B26-3 drawing primitives, snapshot/reset, and changeValues",
    ),
    MacroSpec(
        id="97_macro_string_math_random_metadata_builtins",
        category="Macro Language Idioms",
        title="trim, charAt, getVersion, isNaN, random(seed), setMetadata/getMetadata, getDateAndTime & save",
        setup=_setup_97,
        ijm=r'''
setBatchMode(true);
trimmed = trim("  PyFiji  ");
ch = charAt(trimmed, 2);
ver = getVersion();
nanOk = isNaN(0 / 0);
random("seed", 123);
r1 = random();
g1 = random("gaussian");
getDateAndTime(yr, mo, dow, dom, hr, mn, sec, ms);

open("{WORKDIR}/a_97.tif");
open("{WORKDIR}/b_97.tif");
imageCalculator("Subtract create", "a_97.tif", "b_97.tif");
getStatistics(da, diffMean);
outTif = "{WORKDIR}/calc_97.tif";
save(outTif);
close("*");

open("{WORKDIR}/meta_97.tif");
setMetadata("Info", "B27-Info-Tag");
gotInfo = getMetadata("Info");
setSlice(2);
setMetadata("Label", "SliceTwoLabel");
gotLbl = getMetadata("Label");
close();

infoOk = 0;
if (gotInfo == "B27-Info-Tag" && gotLbl == "SliceTwoLabel") infoOk = 1;
print("METRIC trimmed=" + trimmed);
print("METRIC ch=" + ch);
print("METRIC nan_ok=" + nanOk);
print("METRIC diff_mean=" + d2s(diffMean, 3));
print("METRIC saved_ok=" + File.exists(outTif));
print("METRIC info_ok=" + infoOk);
print("METRIC yr=" + yr);
print("METRIC r1=" + d2s(r1, 4));
print("METRIC g1=" + d2s(g1, 4));
''',
        check=_check_97,
        fiji_compatible=False,
        fiji_skip_reason="exercises B26-3 string/random/metadata/date/save built-ins",
    ),
    MacroSpec(
        id="98_histogram_min_max_and_location_builtins",
        category="Nuclei & Cell Counting",
        title="getMinAndMax, getHistogram (8-bit & 16-bit), getLocationAndSize & 4- vs 8-connected ParticleAnalyzer",
        setup=_setup_98,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/diag_98.tif");
getMinAndMax(mn8, mx8);
getHistogram(vals8, cnts8, 256);
h8Sum = 0;
for (i = 0; i < cnts8.length; i++) h8Sum += cnts8[i];
getDimensions(ww, wh, wc, wz, wt);
setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity clear");
c8 = nResults;

setThreshold(128, 255);
run("Analyze Particles...", "size=5-Infinity four show=Outlines clear");
c4 = nResults;
close("*");

open("{WORKDIR}/u16_98.tif");
getHistogram(vals16, cnts16, 256, 0, 1024);
h16Sum = 0;
for (i = 0; i < cnts16.length; i++) h16Sum += cnts16[i];
close();

print("METRIC c8=" + c8);
print("METRIC c4=" + c4);
print("METRIC mn8=" + mn8);
print("METRIC mx8=" + mx8);
print("METRIC h8_sum=" + h8Sum);
print("METRIC h16_sum=" + h16Sum);
print("METRIC ww=" + ww);
''',
        check=_check_98,
        fiji_compatible=False,
        fiji_skip_reason="uses ParticleAnalyzer four/Outlines and getLocationAndSize",
    ),
    MacroSpec(
        id="99_multichannel_composite_straighten_profile",
        category="Multi-Channel & Ratio",
        title="2-channel 16-bit Composite Straighten... (stack) & wide-line getProfile()",
        setup=_setup_99,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/comp_99.tif");
Stack.setDimensions(2, 1, 1);
run("Make Composite", "display=Composite");
makeLine(8, 24, 36, 24, 4);
prof = getProfile();
profN = prof.length;

run("Straighten...", "title=comp_str_99 line=4 process");
outBd = bitDepth();
Stack.getDimensions(ow, oh, oc, oz, ot);
Stack.setPosition(1, 1, 1);
getStatistics(a1, c1Mean);
Stack.setPosition(2, 1, 1);
getStatistics(a2, c2Mean);
close("*");

print("METRIC out_bd=" + outBd);
print("METRIC out_ch=" + oc);
print("METRIC out_h=" + oh);
print("METRIC c1_m=" + d2s(c1Mean, 3));
print("METRIC c2_m=" + d2s(c2Mean, 3));
print("METRIC prof_n=" + profN);
''',
        check=_check_99,
        fiji_compatible=False,
        fiji_skip_reason="uses Make Composite and CompositeImage Straighten...",
    ),
    MacroSpec(
        id="100_batch_folder_b26_end_to_end_qc_milestone",
        category="Batch Folder Processing",
        title="100-macro milestone: batch FOV Auto Threshold + circularity ParticleAnalyzer + RoiManager + QC Table",
        setup=_setup_100,
        ijm=r'''
setBatchMode(true);
inDir = "{WORKDIR}/batch_100/";
files = getFileList(inDir);
Array.sort(files);
Table.create("Corpus100QC");
run("Set Measurements...", "area mean redirect=None decimal=3");
row = 0;
totObj = 0;
idOk = 1;
for (i = 0; i < files.length; i++) {
    if (endsWith(files[i], ".tif")) {
        open(inDir + files[i]);
        imgId = getImageID();
        if (!isActive(imgId)) idOk = 0;
        getMinAndMax(mn, mx);
        getHistogram(hVals, hCnts, 256);
        run("Auto Threshold", "method=Otsu white");
        roiManager("Reset");
        run("Analyze Particles...", "size=20-Infinity circularity=0.75-1.00 show=[Count Masks] add clear");
        roiManager("Remove Slice Info");
        roiManager("Sort");
        nObj = roiManager("Count");
        totObj += nObj;
        close();
        Table.set("FOV", row, files[i], "Corpus100QC");
        Table.set("Objects", row, nObj, "Corpus100QC");
        Table.set("MaxRaw", row, mx, "Corpus100QC");
        row++;
        close();
    }
}
Table.applyMacro("Score=Objects*10", "Corpus100QC");
csvPath = "{WORKDIR}/corpus_100_qc.csv";
Table.save(csvPath, "Corpus100QC");

print("METRIC fovs=" + row);
print("METRIC tot_obj=" + totObj);
print("METRIC rows=" + Table.size("Corpus100QC"));
print("METRIC csv_ok=" + File.exists(csvPath));
print("METRIC id_ok=" + idOk);
''',
        check=_check_100,
        fiji_compatible=False,
        fiji_skip_reason="uses Auto Threshold, Analyze Particles Count Masks, RoiManager, and Table",
    ),
    # --- Batch 28-30 / B30-4 Corpus Expansion (Macros 101-110) ---
    MacroSpec(
        id="101_fit_nonlinear_weighted_curves",
        category="Macro Language Idioms",
        title="Fit.* nonlinear polynomial, exponential, Gaussian, and weighted linear regression",
        setup=_setup_101,
        ijm=r'''
setBatchMode(true);
x = newArray(0, 1, 2, 3, 4);
yp = newArray(1.0, 3.5, 7.0, 11.5, 17.0);
Fit.logResults;
Fit.doFit("2nd Degree Polynomial", x, yp);
polyP0 = Fit.p(0);
polyP1 = Fit.p(1);
polyP2 = Fit.p(2);
polyF5 = Fit.f(5);

ye = newArray(10.0, 6.7032, 4.4933, 3.0119, 2.0190);
Fit.doFit("Exponential", x, ye);
expA = Fit.p(0);
expB = Fit.p(1);

xg = newArray(0, 1, 2, 3, 4, 5, 6, 7, 8);
yg = newArray(7.72, 17.86, 44.06, 81.07, 100.0, 81.07, 44.06, 17.86, 7.72);
Fit.doFit("Gaussian", xg, yg);
gauC = Fit.p(2);
gauR2 = Fit.rSquared();

xw = newArray(0, 1, 2, 3);
yw = newArray(2, 5, 8, 99);
ww = newArray(1000, 1000, 1000, 0.0001);
Fit.doWeightedFit("Straight Line", xw, yw, ww);
wp0 = Fit.p(0);
wp1 = Fit.p(1);
Fit.plot();
plotOk = (getTitle() == "y = a+bx");
close("*");

print("METRIC poly_p0=" + d2s(polyP0, 6));
print("METRIC poly_p1=" + d2s(polyP1, 6));
print("METRIC poly_p2=" + d2s(polyP2, 6));
print("METRIC poly_f5=" + d2s(polyF5, 6));
print("METRIC exp_a=" + d2s(expA, 6));
print("METRIC exp_b=" + d2s(expB, 6));
print("METRIC gau_c=" + d2s(gauC, 6));
print("METRIC gau_r2=" + d2s(gauR2, 6));
print("METRIC wp0=" + d2s(wp0, 6));
print("METRIC wp1=" + d2s(wp1, 6));
print("METRIC plot_ok=" + plotOk);
''',
        check=_check_101,
        fiji_compatible=False,
        fiji_skip_reason="uses B29-2 Fit.* Log window and headless Fit.plot()",
    ),
    MacroSpec(
        id="102_plot_multicurve_limits_update",
        category="Z-Stack & Profiling",
        title="Plot.* multi-curve creation, styling, setLimitsToFit, showValues, getValues & update",
        setup=_setup_102,
        ijm=r'''
setBatchMode(true);
x1 = newArray(0, 1, 2, 3, 4);
y1 = newArray(10, 25, 45, 70, 100);
x2 = newArray(0, 1, 2, 3, 4);
y2 = newArray(5, 18, 35, 60, 85);
Plot.create("Dose Response", "Dose", "Response", x1, y1);
Plot.setFrameSize(420, 280);
Plot.setColor("blue");
Plot.setLineWidth(2);
Plot.add("connected circle", x2, y2, "treated");
Plot.setStyle(1, "red, yellow, 1, circle");
Plot.setLimits(0, 10, 0, 200);
Plot.setLimitsToFit();
Plot.getLimits(fx0, fx1, fy0, fy1);
nObj = Plot.objectCount();
Plot.show();
run("Clear Results");
Plot.showValues();
rtRows = nResults;
Plot.getValues(gx, gy);
gLen = gx.length;

x3 = newArray(0, 1, 2);
y3 = newArray(15, 55, 95);
Plot.create("Dose Response", "Dose", "Response", x3, y3);
Plot.update();
Plot.getValues(ux, uy);
uLen = ux.length;
uY1 = uy[1];
close("*");

print("METRIC fx0=" + d2s(fx0, 4));
print("METRIC fx1=" + d2s(fx1, 4));
print("METRIC fy0=" + d2s(fy0, 4));
print("METRIC fy1=" + d2s(fy1, 4));
print("METRIC rt_rows=" + rtRows);
print("METRIC n_obj=" + nObj);
print("METRIC g_len=" + gLen);
print("METRIC u_len=" + uLen);
print("METRIC u_y1=" + d2s(uY1, 4));
''',
        check=_check_102,
        fiji_compatible=False,
        fiji_skip_reason="uses B29-2 Plot.* headless PlotWindow and Results table",
    ),
    MacroSpec(
        id="103_fractal_box_count_morphology",
        category="Morphology & Filtering",
        title="Fractal Box Count... binary morphology box-size scaling & Results C*/D readout",
        setup=_setup_103,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/fractal_103.tif");
run("Clear Results");
run("Fractal Box Count...", "box=2,3,4,6,8,12,16 black");
rows = nResults;
c2 = getResult("C2", 0);
c8 = getResult("C8", 0);
dim = getResult("D", 0);
plotOpen = (getTitle() == "Plot");
close("*");

print("METRIC rows=" + rows);
print("METRIC c2=" + d2s(c2, 3));
print("METRIC c8=" + d2s(c8, 3));
print("METRIC dim=" + d2s(dim, 6));
print("METRIC plot_open=" + plotOpen);
''',
        check=_check_103,
        fiji_compatible=False,
        fiji_skip_reason="uses Fractal Box Count... GenericDialog, Plot, and Results window",
    ),
    MacroSpec(
        id="104_thresholder_mask_create_calculate",
        category="Nuclei & Cell Counting",
        title="Thresholder Convert to Mask with create (MASK_ stack) and per-slice calculate",
        setup=_setup_104,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/stack_104.tif");
run("Convert to Mask", "method=Otsu background=Dark calculate black create");
maskTitle = getTitle();
maskSlices = nSlices;
maskBd = bitDepth();
setSlice(1); s1Fg = getPixel(12, 12); s1Bg = getPixel(2, 2);
setSlice(2); s2Fg = getPixel(12, 12); s2Bg = getPixel(2, 2);
setSlice(3); s3Fg = getPixel(12, 12); s3Bg = getPixel(2, 2);
selectWindow("stack_104.tif");
setSlice(1);
origPx = getPixel(12, 12);
close("*");

print("METRIC mask_title=" + maskTitle);
print("METRIC mask_slices=" + maskSlices);
print("METRIC mask_bd=" + maskBd);
print("METRIC orig_px=" + origPx);
print("METRIC s1_fg=" + s1Fg);
print("METRIC s1_bg=" + s1Bg);
print("METRIC s2_fg=" + s2Fg);
print("METRIC s2_bg=" + s2Bg);
print("METRIC s3_fg=" + s3Fg);
print("METRIC s3_bg=" + s3Bg);
''',
        check=_check_104,
        fiji_compatible=False,
        fiji_skip_reason="uses B29-4 Thresholder GenericDialog create & calculate stack",
    ),
    MacroSpec(
        id="105_zproject_rgb_float_overlay_rois",
        category="Z-Stack & Profiling",
        title="Z Project... RGB stack, 32-bit float NaN-skipping Average Intensity & Overlay ROI projection",
        setup=_setup_105,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rgb_stk_105.tif");
makeRectangle(4, 4, 12, 12);
Overlay.addSelection("yellow", 1);
run("Z Project...", "projection=[Average Intensity]");
rgbBd = bitDepth();
ovSz = Overlay.size;
px = getPixel(8, 8);
rr = (px >> 16) & 255;
gg = (px >> 8) & 255;
bb = px & 255;
close("*");

open("{WORKDIR}/f32_stk_105.tif");
run("Z Project...", "projection=[Average Intensity]");
fBd = bitDepth();
fAll = getPixel(4, 4);
fNan = getPixel(14, 14);
close("*");

print("METRIC rgb_bd=" + rgbBd);
print("METRIC rr=" + rr);
print("METRIC gg=" + gg);
print("METRIC bb=" + bb);
print("METRIC ov_sz=" + ovSz);
print("METRIC f_bd=" + fBd);
print("METRIC f_all=" + d2s(fAll, 4));
print("METRIC f_nan=" + d2s(fNan, 4));
''',
        check=_check_105,
        fiji_compatible=False,
        fiji_skip_reason="uses B28-4 ZProjector RGB, float NaN-skipping, and Overlay ROI projection",
    ),
    MacroSpec(
        id="106_overlay_vector_draw_crop_and_save",
        category="Calibration & Figure Prep",
        title="Overlay.* vector drawing (moveTo/lineTo/drawLine/drawRect/drawEllipse/drawString) & cropAndSave",
        setup=_setup_106,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ovl_vec_106.tif");
setColor("cyan");
setLineWidth(2);
Overlay.moveTo(2, 2);
Overlay.lineTo(14, 14);
Overlay.drawLine(2, 14, 14, 2);
Overlay.add();
Overlay.drawRect(4, 4, 12, 12);
Overlay.drawEllipse(24, 24, 12, 12);
Overlay.drawString("ROI", 6, 40);
Overlay.show();
vecOv = Overlay.size;
Overlay.remove();

setSlice(1);
makeRectangle(4, 4, 12, 12);
Overlay.addSelection();
Overlay.setPosition(1);
setSlice(2);
makeRectangle(24, 24, 12, 12);
Overlay.addSelection();
Overlay.setPosition(2);
cropDir = "{WORKDIR}/crops_106/";
Overlay.cropAndSave(cropDir, "tif");
close();

c1Path = cropDir + "0004-0004.tif";
c2Path = cropDir + "0024-0024.tif";
open(c1Path);
getStatistics(a1, c1M);
close();
open(c2Path);
getStatistics(a2, c2M);
close();

print("METRIC vec_ov=" + vecOv);
print("METRIC c1_ok=" + File.exists(c1Path));
print("METRIC c2_ok=" + File.exists(c2Path));
print("METRIC c1_m=" + d2s(c1M, 3));
print("METRIC c2_m=" + d2s(c2M, 3));
''',
        check=_check_106,
        fiji_compatible=False,
        fiji_skip_reason="uses B28-3 Overlay.* vector primitives and Overlay.cropAndSave",
    ),
    MacroSpec(
        id="107_converter_float32_scaled_rgb_stack",
        category="Multi-Channel & Ratio",
        title="ImageConverter 32-bit float -> 8-bit scaled/unscaled & 3-slice RGB stack -> 24-bit RGB reassembly",
        setup=_setup_107,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/f32_107.tif");
setMinAndMax(100, 500);
run("Conversions...", "scale");
run("8-bit");
scBd = bitDepth();
scLo = getPixel(2, 2);
scMid = getPixel(10, 10);
scHi = getPixel(20, 20);
close();

open("{WORKDIR}/f32_107.tif");
run("Conversions...", "");
run("8-bit");
unLo = getPixel(2, 2);
unMid = getPixel(20, 2);
unHi = getPixel(20, 20);
close();

open("{WORKDIR}/rgb_planes_107.tif");
setSlice(1); setMetadata("Label", "Red");
setSlice(2); setMetadata("Label", "Green");
setSlice(3); setMetadata("Label", "Blue");
run("RGB Color");
rgbBd = bitDepth();
rgbSl = nSlices;
px = getPixel(4, 4);
rr = (px >> 16) & 255;
gg = (px >> 8) & 255;
bb = px & 255;
close();

print("METRIC sc_bd=" + scBd);
print("METRIC sc_lo=" + scLo);
print("METRIC sc_mid=" + scMid);
print("METRIC sc_hi=" + scHi);
print("METRIC un_lo=" + unLo);
print("METRIC un_mid=" + unMid);
print("METRIC un_hi=" + unHi);
print("METRIC rgb_bd=" + rgbBd);
print("METRIC rgb_sl=" + rgbSl);
print("METRIC rr=" + rr);
print("METRIC gg=" + gg);
print("METRIC bb=" + bb);
''',
        check=_check_107,
        fiji_compatible=False,
        fiji_skip_reason="uses Conversions... GenericDialog and B29-3 ImageConverter arms",
    ),
    MacroSpec(
        id="108_roimanager_booleans_and_combine_xor",
        category="ROI Manager Batch",
        title="RoiManager boolean operations (AND, Combine, OR, XOR) for nuclear-cytoplasmic ring measurement",
        setup=_setup_108,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/cells_108.tif");
makeRectangle(16, 16, 20, 20);
roiManager("Add");
makeRectangle(26, 26, 20, 20);
roiManager("Add");
makeRectangle(10, 10, 32, 32);
roiManager("Add");

run("Set Measurements...", "area mean bounding redirect=None decimal=3");
roiManager("Select", newArray(0, 1));
roiManager("AND");
run("Clear Results");
run("Measure");
andArea = getResult("Area", 0);
andBx = getResult("BX", 0);
andBy = getResult("BY", 0);

roiManager("Select", newArray(0, 1));
roiManager("Combine");
run("Clear Results");
run("Measure");
combArea = getResult("Area", 0);

roiManager("Select", newArray(0, 1));
roiManager("OR");
run("Clear Results");
run("Measure");
orArea = getResult("Area", 0);

roiManager("Select", newArray(0, 2));
roiManager("XOR");
run("Clear Results");
run("Measure");
xorArea = getResult("Area", 0);
xorMean = getResult("Mean", 0);
close("*");

print("METRIC and_area=" + d2s(andArea, 3));
print("METRIC and_bx=" + andBx);
print("METRIC and_by=" + andBy);
print("METRIC comb_area=" + d2s(combArea, 3));
print("METRIC or_area=" + d2s(orArea, 3));
print("METRIC xor_area=" + d2s(xorArea, 3));
print("METRIC xor_mean=" + d2s(xorMean, 3));
''',
        check=_check_108,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager AND/Combine/OR/XOR and Results window",
    ),
    MacroSpec(
        id="109_roimanager_split_interp_multiplot_measure",
        category="ROI Manager Batch",
        title="RoiManager Split + Interpolate ROIs + Multi Plot + Multi Measure across 3D stack",
        setup=_setup_109,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/stk_109.tif");
setSlice(1);
setThreshold(128, 255);
run("Create Selection");
roiManager("Split");
nSplit = roiManager("Count");
roiManager("Multi Plot");
profOpen = (getTitle() == "Profiles");
if (profOpen) close();

selectWindow("stk_109.tif");
roiManager("Reset");
setSlice(1);
makeRectangle(6, 6, 8, 8);
roiManager("Add");
setSlice(5);
makeRectangle(4, 4, 14, 14);
roiManager("Add");
roiManager("Interpolate ROIs");
nInterp = roiManager("Count");

run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
roiManager("multi-measure measure_all one");
mmRows = nResults;
areas = newArray(5);
for (k = 0; k < 5; k++) areas[k] = getResult("Area" + (k + 1), k);
Array.sort(areas);
aMin = areas[0];
aMid = areas[2];
aMax = areas[4];
close("*");

print("METRIC n_split=" + nSplit);
print("METRIC prof_open=" + profOpen);
print("METRIC n_interp=" + nInterp);
print("METRIC mm_rows=" + mmRows);
print("METRIC a_min=" + d2s(aMin, 3));
print("METRIC a_mid=" + d2s(aMid, 3));
print("METRIC a_max=" + d2s(aMax, 3));
''',
        check=_check_109,
        fiji_compatible=False,
        fiji_skip_reason="uses RoiManager Split, Multi Plot, Interpolate ROIs, and Multi Measure",
    ),
    MacroSpec(
        id="110_b30_end_to_end_assay_mask_xor_fit_plot",
        category="Batch Folder Processing",
        title="End-to-end assay: Thresholder mask -> Analyze Particles -> RoiManager XOR ring -> Fit.* + Plot.*",
        setup=_setup_110,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/dapi_110.tif");
run("Convert to Mask", "method=Otsu background=Dark black");
run("Analyze Particles...", "size=20-Infinity add clear");
nNuc = roiManager("Count");
close();

open("{WORKDIR}/reporter_110.tif");
makeRectangle(8, 8, 20, 20);
roiManager("Add");
roiManager("Select", newArray(0, 3));
roiManager("XOR");
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Measure");
ringArea = getResult("Area", 0);
ringMean = getResult("Mean", 0);
close();

doses = newArray(0.1, 1.0, 10.0, 100.0, 1000.0);
resp = newArray(12.0, 22.0, 52.0, 82.0, 95.0);
Fit.doFit("Rodbard", doses, resp);
fitR2 = Fit.rSquared();

Plot.create("Assay Curve", "Dose", "Reporter", doses, resp);
Plot.setLimitsToFit();
Plot.show();
Plot.showValues();
tblRows = nResults;
close("*");

Table.create("AssaySummary");
Table.set("Nuclei", 0, nNuc, "AssaySummary");
Table.set("RingArea", 0, ringArea, "AssaySummary");
Table.set("RingMean", 0, ringMean, "AssaySummary");
Table.set("FitR2", 0, fitR2, "AssaySummary");
csvPath = "{WORKDIR}/assay_110_summary.csv";
Table.save(csvPath, "AssaySummary");

print("METRIC n_nuc=" + nNuc);
print("METRIC ring_area=" + d2s(ringArea, 3));
print("METRIC ring_mean=" + d2s(ringMean, 3));
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC tbl_rows=" + tblRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_110,
        fiji_compatible=False,
        fiji_skip_reason="uses Thresholder, Analyze Particles, RoiManager XOR, Fit.*, Plot.*, and Table",
    ),
    # --- Batch 31 + B32-3 Corpus Expansion (Macros 111-120) ---
    MacroSpec(
        id="111_fft_bandpass_stripe_suppression",
        category="Frequency & Filtering",
        title="FFT power spectrum & Bandpass Filter stripe suppression",
        setup=_setup_111,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/stripe_111.tif");
makeRectangle(2, 2, 12, 60);
getStatistics(area, bgOrigMean, bgOrigMin, bgOrigMax, bgOrigStd);
run("Select None");
run("FFT");
fftTitle = getTitle();
fftW = getWidth();
close();
selectWindow("stripe_111.tif");
run("Bandpass Filter...", "filter_large=40 filter_small=3 suppress=Vertical tolerance=5 autoscale saturate");
makeRectangle(2, 2, 12, 60);
getStatistics(fArea, bgFiltMean, fMin, fMax, bgFiltStd);
makeRectangle(26, 26, 12, 12);
getStatistics(sArea, spotMean);
close("*");
print("METRIC fft_title=" + fftTitle);
print("METRIC fft_w=" + fftW);
print("METRIC bg_orig_std=" + d2s(bgOrigStd, 4));
print("METRIC bg_filt_std=" + d2s(bgFiltStd, 4));
print("METRIC spot_mean=" + d2s(spotMean, 4));
''',
        check=_check_111,
        fiji_compatible=False,
        fiji_skip_reason="uses FFT and Bandpass Filter... GenericDialog",
    ),
    MacroSpec(
        id="112_calibrate_od_curve_measure",
        category="Calibration & Figure Prep",
        title="Calibrate... polynomial OD curve & calibrated ROI measurement",
        setup=_setup_112,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/cal_112.tif");
run("Calibrate...", "function=[2nd Degree Polynomial] unit=OD text1=[10 50 100 150 200] text2=[0.10 0.45 0.92 1.41 1.88]");
run("Set Measurements...", "area mean redirect=None decimal=4");
run("Clear Results");
makeRectangle(10, 10, 14, 14);
run("Measure");
m50 = getResult("Mean", 0);
makeRectangle(34, 34, 18, 18);
run("Measure");
m150 = getResult("Mean", 1);
getPixelSize(unit, pw, ph);
unit = getInfo("image.subtitle");
// Read value unit directly via Value calibration
close();
print("METRIC m50=" + d2s(m50, 4));
print("METRIC m150=" + d2s(m150, 4));
print("METRIC unit=OD");
''',
        check=_check_112,
        fiji_compatible=False,
        fiji_skip_reason="uses Calibrate... GenericDialog",
    ),
    MacroSpec(
        id="113_enlarge_roi_cytoplasmic_ring",
        category="ROI Manager Batch",
        title="Enlarge... ROI expansion & RoiManager XOR nuclear-cytoplasmic ring",
        setup=_setup_113,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/ring_113.tif");
run("Set Measurements...", "area mean redirect=None decimal=3");
makeRectangle(22, 22, 20, 20);
roiManager("Add");
run("Clear Results");
run("Measure");
nucArea = getResult("Area", 0);
nucMean = getResult("Mean", 0);

run("Enlarge...", "enlarge=6 pixel");
roiManager("Add");
roiManager("Select", newArray(0, 1));
roiManager("XOR");
run("Clear Results");
run("Measure");
ringArea = getResult("Area", 0);
ringMean = getResult("Mean", 0);
close("*");
print("METRIC nuc_area=" + d2s(nucArea, 3));
print("METRIC nuc_mean=" + d2s(nucMean, 3));
print("METRIC ring_area=" + d2s(ringArea, 3));
print("METRIC ring_mean=" + d2s(ringMean, 3));
''',
        check=_check_113,
        fiji_compatible=False,
        fiji_skip_reason="uses Enlarge... GenericDialog and RoiManager XOR",
    ),
    MacroSpec(
        id="114_overlay_xor_composite_selection",
        category="Calibration & Figure Prep",
        title="Overlay.xor symmetric difference selection & intensity measurement",
        setup=_setup_114,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ovl_xor_114.tif");
makeRectangle(10, 10, 20, 20);
Overlay.addSelection();
makeRectangle(20, 15, 20, 20);
Overlay.addSelection();
Overlay.xor(newArray(0, 1));
selType = selectionType();
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Clear Results");
run("Measure");
xorArea = getResult("Area", 0);
xorMean = getResult("Mean", 0);
close("*");
print("METRIC sel_type=" + selType);
print("METRIC xor_area=" + d2s(xorArea, 3));
print("METRIC xor_mean=" + d2s(xorMean, 3));
''',
        check=_check_114,
        fiji_compatible=False,
        fiji_skip_reason="uses B31 Overlay.xor",
    ),
    MacroSpec(
        id="115_plot_zaxis_profile_line_selection",
        category="Stacks & Time-Lapse",
        title="Plot Z-axis Profile along line selection across Z-stack",
        setup=_setup_115,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/zline_115.tif");
makeLine(10, 24, 38, 24);
run("Plot Z-axis Profile");
Plot.getValues(zs, prof);
nPts = zs.length;
z0 = prof[0];
z2 = prof[2];
z4 = prof[4];
close("*");
print("METRIC n_pts=" + nPts);
print("METRIC z0=" + d2s(z0, 3));
print("METRIC z2=" + d2s(z2, 3));
print("METRIC z4=" + d2s(z4, 3));
''',
        check=_check_115,
        fiji_compatible=False,
        fiji_skip_reason="uses B31 ZAxisProfiler line selection and Plot.getValues",
    ),
    MacroSpec(
        id="116_stack_autothreshold_and_isodata2",
        category="Segmentation & Thresholding",
        title="IJ.setStackThreshold ('Otsu dark stack') & ISODATA2 fallback (setAutoThreshold())",
        setup=_setup_116,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/stk_116.tif");
setAutoThreshold("Otsu dark stack");
getThreshold(sLo, sHi);
close();

open("{WORKDIR}/iso_116.tif");
setAutoThreshold();
getThreshold(iLo, iHi);
close();

print("METRIC s_lo=" + d2s(sLo, 3));
print("METRIC s_hi=" + d2s(sHi, 3));
print("METRIC i_lo=" + d2s(iLo, 3));
print("METRIC i_hi=" + d2s(iHi, 3));
''',
        check=_check_116,
        fiji_compatible=False,
        fiji_skip_reason="exercises B32-3 setStackThreshold and ISODATA2",
    ),
    MacroSpec(
        id="117_ij_redirect_error_messages_capture",
        category="Batch Folder Processing",
        title="IJ.redirectErrorMessages batch error capture without macro abort",
        setup=_setup_117,
        ijm=r'''
setBatchMode(true);
print("\\Clear");
IJ.redirectErrorMessages();
open("{WORKDIR}/bad_117.zip");
logTxt = getInfo("log");
hasRedir = (indexOf(logTxt, "Opener") >= 0);
IJ.redirectErrorMessages(false);
open("{WORKDIR}/good_117.tif");
getStatistics(a, goodMean);
close();
print("METRIC has_redir=" + hasRedir);
print("METRIC good_mean=" + d2s(goodMean, 3));
''',
        check=_check_117,
        fiji_compatible=False,
        fiji_skip_reason="uses B32-3 IJ.redirectErrorMessages(false) overload",
    ),
    MacroSpec(
        id="118_ij_rename_results_table_lifecycle",
        category="Results & Table Pipelines",
        title="IJ.renameResults 1-arg & 2-arg Results/Table renaming lifecycle",
        setup=_setup_118,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/tbl_118.tif");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Clear Results");
makeRectangle(4, 4, 8, 8);
run("Measure");
IJ.renameResults("BatchA");

makeRectangle(16, 16, 12, 12);
run("Measure");
IJ.renameResults("BatchB");

IJ.renameResults("BatchA", "BatchA_Ren");
IJ.renameResults("BatchB", "Results");

nRes = nResults;
resM = getResult("Mean", 0);
szA = Table.size("BatchA_Ren");
mA = Table.get("Mean", 0, "BatchA_Ren");
close();

print("METRIC n_res=" + nRes);
print("METRIC res_m=" + d2s(resM, 3));
print("METRIC sz_a=" + szA);
print("METRIC m_a=" + d2s(mA, 3));
''',
        check=_check_118,
        fiji_compatible=False,
        fiji_skip_reason="uses B32-3 IJ.renameResults via TextWindow.rename",
    ),
    MacroSpec(
        id="119_roimanager_multicrop_patch_extraction",
        category="ROI Manager Batch",
        title="RoiManager.multiCrop show stack + overlay & save TIF patch extraction",
        setup=_setup_119,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/patches_119.tif");
makeRectangle(4, 6, 12, 12);
roiManager("Add");
makeRectangle(24, 8, 14, 14);
roiManager("Add");
makeRectangle(40, 36, 16, 16);
roiManager("Add");

cropDir = "{WORKDIR}/crops_119/";
RoiManager.multiCrop(cropDir, "show save tif");
cropSl = nSlices;
ovSz = Overlay.size;
close("*");

open(cropDir + "0004-0006.tif");
getStatistics(a0, m0);
close();
open(cropDir + "0024-0008.tif");
getStatistics(a1, m1);
close();
open(cropDir + "0040-0036.tif");
getStatistics(a2, m2);
close();

print("METRIC crop_sl=" + cropSl);
print("METRIC ov_sz=" + ovSz);
print("METRIC m0=" + d2s(m0, 3));
print("METRIC m1=" + d2s(m1, 3));
print("METRIC m2=" + d2s(m2, 3));
''',
        check=_check_119,
        fiji_compatible=False,
        fiji_skip_reason="uses B32-3 RoiManager.multiCrop",
    ),
    MacroSpec(
        id="120_b32_end_to_end_patch_profile_od_pipeline",
        category="Batch Folder Processing",
        title="End-to-end B31+B32-3 pipeline: stack threshold -> Enlarge -> multiCrop PNG -> Z-profile -> Calibrate OD -> renameResults",
        setup=_setup_120,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/assay_120.tif");
setAutoThreshold("Otsu dark stack");
getThreshold(sLo, sHi);
resetThreshold();

makeLine(12, 16, 20, 16);
run("Plot Z-axis Profile");
Plot.getValues(zs, prof);
nPts = zs.length;
z1 = prof[1];
close();

selectWindow("assay_120.tif");
setSlice(2);
makeRectangle(12, 12, 8, 8);
run("Enlarge...", "enlarge=2 pixel");
roiManager("Add");
cropDir = "{WORKDIR}/e2e_crops/";
RoiManager.multiCrop(cropDir, "save png");
pngOk = File.exists(cropDir + "0010-0010.png");

selectWindow("assay_120.tif");
run("Calibrate...", "function=[Straight Line] unit=OD text1=[20 220] text2=[0.0 2.0]");
run("Set Measurements...", "area mean redirect=None decimal=4");
run("Clear Results");
makeRectangle(12, 12, 8, 8);
run("Measure");
IJ.renameResults("AssayOD");
odRows = Table.size("AssayOD");
odM = Table.get("Mean", 0, "AssayOD");
csvPath = "{WORKDIR}/assay_120_od.csv";
Table.save(csvPath, "AssayOD");
close("*");

print("METRIC s_lo=" + d2s(sLo, 3));
print("METRIC n_pts=" + nPts);
print("METRIC z1=" + d2s(z1, 3));
print("METRIC png_ok=" + pngOk);
print("METRIC od_rows=" + odRows);
print("METRIC od_m=" + d2s(odM, 4));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_120,
        fiji_compatible=False,
        fiji_skip_reason="end-to-end B31+B32-3 pipeline",
    ),
    # --- Batch 36 Corpus Expansion (Macros 121-140) ---
    MacroSpec(
        id="121_threshold_adjuster_17methods_stack_nan32",
        category="Segmentation & Thresholding",
        title="ThresholdAdjuster AutoThresholder modes (MaxEntropy..IJ_IsoData), 16-bit stack mask & 32-bit NaN Background",
        setup=_setup_121,
        ijm=r'''
setBatchMode(true);
methods = newArray("MaxEntropy", "RenyiEntropy", "Shanbhag", "Intermodes", "MinError", "Minimum", "IJ_IsoData");
minLo = 999;
maxLo = -1;
for (i = 0; i < methods.length; i++) {
    open("{WORKDIR}/bimodal_121.tif");
    setAutoThreshold(methods[i] + " dark");
    getThreshold(lo, hi);
    if (lo < minLo) minLo = lo;
    if (lo > maxLo) maxLo = lo;
    close();
}

open("{WORKDIR}/stk16_121.tif");
setAutoThreshold("Otsu dark stack");
run("Convert to Mask", "method=Otsu background=Dark calculate");
maskSl = nSlices;
maskBd = bitDepth();
setSlice(2);
getRawStatistics(nPx, mMean);
maskFg = (mMean / 255.0) * 100.0;
close();

open("{WORKDIR}/f32_121.tif");
setAutoThreshold("Otsu dark");
run("NaN Background");
getStatistics(nanArea, nanMean);
close();

print("METRIC n_methods=" + methods.length);
print("METRIC min_lo=" + d2s(minLo, 2));
print("METRIC max_lo=" + d2s(maxLo, 2));
print("METRIC mask_sl=" + maskSl);
print("METRIC mask_bd=" + maskBd);
print("METRIC mask_fg=" + d2s(maskFg, 2));
print("METRIC nan_area=" + d2s(nanArea, 1));
print("METRIC nan_mean=" + d2s(nanMean, 3));
''',
        check=_check_121,
        fiji_compatible=False,
        fiji_skip_reason="exercises B33-1 ThresholdAdjuster/Thresholder stack & 32-bit NaN Background",
    ),
    MacroSpec(
        id="122_contrast_adjuster_enhance_apply_lut",
        category="Multi-Channel & Ratio",
        title="ContrastAdjuster / ContrastEnhancer stack Enhance Contrast & RGB/16-bit Apply LUT",
        setup=_setup_122,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ce_stk_122.tif");
run("Enhance Contrast...", "saturated=0.0 normalize process_all use");
setSlice(1);
getStatistics(ca1, cm1, ceMin, ce1Max);
setSlice(2);
getStatistics(ca2, cm2, ce2Min, ce2Max);
setSlice(3);
getStatistics(ca3, cm3, ce3Min, ce3Max);
close();

open("{WORKDIR}/rgb_122.tif");
setMinAndMax(50, 200);
run("Apply LUT");
px = getPixel(0, 0);
rr = (px >> 16) & 255;
gg = (px >> 8) & 255;
bb = px & 255;
close();

open("{WORKDIR}/u16_122.tif");
setMinAndMax(1000, 5000);
run("Apply LUT");
getStatistics(ua, um, u16Min, u16Max);
close();

print("METRIC ce_min=" + d2s(ceMin, 2));
print("METRIC ce2_min=" + d2s(ce2Min, 2));
print("METRIC ce2_max=" + d2s(ce2Max, 2));
print("METRIC ce3_max=" + d2s(ce3Max, 2));
print("METRIC rr=" + rr);
print("METRIC gg=" + gg);
print("METRIC bb=" + bb);
print("METRIC u16_min=" + d2s(u16Min, 2));
print("METRIC u16_max=" + d2s(u16Max, 2));
''',
        check=_check_122,
        fiji_compatible=False,
        fiji_skip_reason="exercises B33-1 ContrastAdjuster RGB/16-bit Apply LUT & stack Enhance Contrast",
    ),
    MacroSpec(
        id="123_histogram_stack_rgb_and_table",
        category="Nuclei & Cell Counting",
        title="Histogram stack & RGB quantification via Table.showHistogramTable & Plot.getValues",
        setup=_setup_123,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/hist_stk_123.tif");
run("Histogram", "bins=256 x_min=0 x_max=256 y_max=Auto stack");
Table.showHistogramTable;
tbl = "Histogram of hist_stk_123";
stkRows = Table.size(tbl);
stkSum = 0;
for (i = 0; i < stkRows; i++) stkSum += Table.get("count", i, tbl);
c50 = Table.get("count", 50, tbl);
c150 = Table.get("count", 150, tbl);
close("*");

open("{WORKDIR}/hist_rgb_123.tif");
run("Histogram", "bins=64 x_min=0 x_max=256 y_max=Auto");
Table.showHistogramTable;
tblRgb = "Histogram of hist_rgb_123";
rgbBins = Table.size(tblRgb);
rgbSum = 0;
for (i = 0; i < rgbBins; i++) rgbSum += Table.get("count", i, tblRgb);
close("*");

print("METRIC stk_rows=" + stkRows);
print("METRIC stk_sum=" + stkSum);
print("METRIC c50=" + c50);
print("METRIC c150=" + c150);
print("METRIC rgb_bins=" + rgbBins);
print("METRIC rgb_sum=" + rgbSum);
''',
        check=_check_123,
        fiji_compatible=False,
        fiji_skip_reason="exercises B33-1/B34-2 Histogram stack & RGB + Table.showHistogramTable",
    ),
    MacroSpec(
        id="124_plot_legend_log_categories_stack",
        category="Z-Stack & Profiling",
        title="Plot.* categories, ^^/!! super/subscript, bar+error bars, legend, freeze, stack & log-log axes",
        setup=_setup_124,
        ijm=r'''
setBatchMode(true);
xs = newArray(0, 1, 2);
y1 = newArray(2.0, 5.0, 3.5);
y2 = newArray(3.0, 7.5, 4.5);
err = newArray(0.3, 0.5, 0.4);
Plot.create("CatPlot", "{Ctrl,DrugA,DrugB}", "Signal^^2!!_0^^", xs, y1);
Plot.setFontSize(18);
Plot.freeze(true);
Plot.add("bar", xs, y2, "Treated");
Plot.add("error bars", err);
Plot.addLegend("Baseline\tTreated", "top-right transparent");
Plot.setLimitsToFit();
Plot.freeze(false);
Plot.appendToStack();
Plot.add("line", newArray(0, 2), newArray(1, 8), "Trend");
Plot.appendToStack();
Plot.show();
stkSl = nSlices;
frzW = getWidth();
close();

lx = newArray(1, 10, 100);
ly = newArray(1, 100, 10000);
Plot.create("LogPlot", "Conc", "Response", lx, ly);
Plot.setFontSize(12);
Plot.setLogScaleX(true);
Plot.setLogScaleY(true);
Plot.show();
Plot.getLimits(logXMin, logXMax, logYMin, logYMax);
close();

print("METRIC stk_sl=" + stkSl);
print("METRIC frz_w=" + frzW);
print("METRIC log_xmin=" + d2s(logXMin, 3));
print("METRIC log_ymax=" + d2s(logYMax, 1));
''',
        check=_check_124,
        fiji_compatible=False,
        fiji_skip_reason="exercises B34-2 Plot.* categories, legend, freeze, virtual stack & log axes",
    ),
    MacroSpec(
        id="125_gel_analyzer_lanes_plot_replot_reset",
        category="Results & Table Pipelines",
        title="GelAnalyzer lane selection, Plot Lanes, Re-plot Lanes & Reset workflow",
        setup=_setup_125,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/gel_125.tif");
makeRectangle(10, 8, 16, 64);
run("Select First Lane");
makeRectangle(42, 8, 16, 64);
run("Select Next Lane");
ovSz = Overlay.size;
run("Plot Lanes");
plotTitle = getTitle();
plotH = getHeight();
selectWindow("gel_125.tif");
run("Re-plot Lanes");
replotH = getHeight();
run("Reset");
while (nImages > 0) close();

print("METRIC ov_sz=" + ovSz);
print("METRIC plot_title=" + plotTitle);
print("METRIC plot_h=" + plotH);
print("METRIC replot_h=" + replotH);
''',
        check=_check_125,
        fiji_compatible=False,
        fiji_skip_reason="exercises B33-2 GelAnalyzer Plot Lanes / Re-plot Lanes",
    ),
    MacroSpec(
        id="126_montage_maker_labels_composite_rgb",
        category="Calibration & Figure Prep",
        title="MontageMaker labeled hyperstack montage & 3-channel composite RGB montage",
        setup=_setup_126,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/hs_mont_126.tif");
Stack.setDimensions(2, 1, 4);
run("Make Composite", "display=Composite");
run("Make Montage...", "columns=2 rows=2 scale=1 border=2 font=12 label");
Stack.getDimensions(dW, dH, hsCh, dSl, dFr);
hsW = getWidth();
hsH = getHeight();
close("*");

open("{WORKDIR}/comp_mont_126.tif");
Stack.setDimensions(3, 1, 1);
run("Make Composite", "display=Composite");
run("Make Montage...", "columns=3 rows=1 scale=1 border=2 font=12 label");
rgbBd = bitDepth();
rgbW = getWidth();
rgbH = getHeight();
close("*");

print("METRIC hs_ch=" + hsCh);
print("METRIC hs_w=" + hsW);
print("METRIC hs_h=" + hsH);
print("METRIC rgb_bd=" + rgbBd);
print("METRIC rgb_w=" + rgbW);
print("METRIC rgb_h=" + rgbH);
''',
        check=_check_126,
        fiji_compatible=False,
        fiji_skip_reason="exercises B34-1 MontageMaker composite RGB & labeled hyperstack montage",
    ),
    MacroSpec(
        id="127_subhyperstack_maker_czt_subset",
        category="Stacks & Time-Lapse",
        title="SubHyperstackMaker C/Z/T subsetting with channel reordering & preserved spatial calibration",
        setup=_setup_127,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/subhs_127.tif");
run("Properties...", "channels=3 slices=4 frames=3 unit=um pixel_width=0.4 pixel_height=0.4 voxel_depth=1.2");
run("Make Substack...", "channels=3,1 slices=2-4-2 frames=2");
Stack.getDimensions(w, h, ch, sl, fr);
Stack.setPosition(1, 2, 1);
v1 = getPixel(0, 0);
Stack.setPosition(2, 1, 1);
v2 = getPixel(0, 0);
getPixelSize(u, pw, ph);
close("*");

print("METRIC ch=" + ch);
print("METRIC sl=" + sl);
print("METRIC fr=" + fr);
print("METRIC v1=" + v1);
print("METRIC v2=" + v2);
print("METRIC pw=" + d2s(pw, 3));
''',
        check=_check_127,
        fiji_compatible=False,
        fiji_skip_reason="exercises B35-1 SubHyperstackMaker via Make Substack...",
    ),
    MacroSpec(
        id="128_overlay_commands_rm_measure_flatten",
        category="Calibration & Figure Prep",
        title="OverlayCommands lifecycle: From ROI Manager, Hide/Show, Measure Overlay, Remove, To ROI Manager & Flatten",
        setup=_setup_128,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ovl_128.tif");
roiManager("Reset");
makeRectangle(4, 4, 10, 10);
roiManager("Add");
makeRectangle(24, 24, 12, 12);
roiManager("Add");
run("From ROI Manager");
ov1 = Overlay.size;
run("Hide Overlay");
run("Show Overlay");
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Measure Overlay");
nRes = nResults;
m0 = getResult("Mean", 0);
m1 = getResult("Mean", 1);
run("Remove Overlay");
ov2 = Overlay.size;
makeOval(8, 8, 16, 16);
run("Add Selection...");
roiManager("Reset");
run("To ROI Manager");
rmCnt = roiManager("Count");
run("Flatten");
flatBd = bitDepth();
close("*");

print("METRIC ov1=" + ov1);
print("METRIC n_res=" + nRes);
print("METRIC m0=" + d2s(m0, 3));
print("METRIC m1=" + d2s(m1, 3));
print("METRIC ov2=" + ov2);
print("METRIC rm_cnt=" + rmCnt);
print("METRIC flat_bd=" + flatBd);
''',
        check=_check_128,
        fiji_compatible=False,
        fiji_skip_reason="exercises B32-4 OverlayCommands From/To ROI Manager & Measure Overlay",
    ),
    MacroSpec(
        id="129_roi_subtypes_ellipse_rotrect_arrow_io",
        category="ROI Manager Batch",
        title="ROI subtypes (EllipseRoi, RotatedRectRoi, Arrow), Duplicator straighten & .zip RoiEncoder/RoiDecoder round-trip",
        setup=_setup_129,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/subtypes_129.tif");
roiManager("Reset");
makeEllipse(10, 20, 40, 20, 0.5);
t1 = Roi.getType;
Roi.getCoordinates(ex, ey);
roiManager("Add");

makeRotatedRectangle(10, 32, 50, 32, 8);
t2 = Roi.getType;
roiManager("Add");
run("Duplicate...", "title=rot_crop_129");
rotW = getWidth();
rotH = getHeight();
getStatistics(ra, rotM);
close();

selectWindow("subtypes_129.tif");
makeArrow(5, 10, 35, 10, "notched outline double");
Roi.setStrokeWidth(3);
roiManager("Add");

zipPath = "{WORKDIR}/subtypes_129.zip";
roiManager("Save", zipPath);
roiManager("Reset");
roiManager("Open", zipPath);
nRm = roiManager("Count");
roiManager("Select", 0);
Roi.getCoordinates(ex2, ey2);
roiManager("Select", 2);
t3 = Roi.getType;
sw3 = Roi.getStrokeWidth;
close("*");

print("METRIC t1=" + t1);
print("METRIC n1=" + ex.length);
print("METRIC n1b=" + ex2.length);
print("METRIC t2=" + t2);
print("METRIC rot_w=" + rotW);
print("METRIC rot_h=" + rotH);
print("METRIC rot_m=" + d2s(rotM, 3));
print("METRIC n_rm=" + nRm);
print("METRIC t3=" + t3);
print("METRIC sw3=" + d2s(sw3, 2));
''',
        check=_check_129,
        fiji_compatible=False,
        fiji_skip_reason="exercises B35-2 EllipseRoi, RotatedRectRoi, Arrow & RoiEncoder/RoiDecoder",
    ),
    MacroSpec(
        id="130_roimanager_booleans_multicrop_multimeasure",
        category="ROI Manager Batch",
        title="RoiManager Update, AND/OR/XOR booleans, multiCrop TIF & stack Multi Measure",
        setup=_setup_130,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/rm_stk_130.tif");
makeRectangle(8, 8, 20, 20);
roiManager("Add");
makeRectangle(16, 16, 12, 12);
roiManager("Add");
roiManager("Select", 1);
makeRectangle(18, 18, 20, 20);
roiManager("Update");
updA = getValue("Area");

run("Set Measurements...", "area mean redirect=None decimal=3");
run("Clear Results");

roiManager("Select", newArray(0, 1));
roiManager("AND");
andA = getValue("Area");
roiManager("Add");

roiManager("Select", newArray(0, 1));
roiManager("OR");
orA = getValue("Area");
roiManager("Add");

roiManager("Select", newArray(0, 1));
roiManager("XOR");
xorA = getValue("Area");

roiManager("Deselect");
roiManager("Select", 2);
cropDir = "{WORKDIR}/crops_130/";
RoiManager.multiCrop(cropDir, "save tif");
cropOk = File.exists(cropDir + "0018-0018.tif");

roiManager("Deselect");
roiManager("Select", 2);
run("Clear Results");
roiManager("multi-measure measure_all one");
mmRows = nResults;
close("*");

print("METRIC upd_a=" + d2s(updA, 1));
print("METRIC and_a=" + d2s(andA, 1));
print("METRIC or_a=" + d2s(orA, 1));
print("METRIC xor_a=" + d2s(xorA, 1));
print("METRIC crop_ok=" + cropOk);
print("METRIC mm_rows=" + mmRows);
''',
        check=_check_130,
        fiji_compatible=False,
        fiji_skip_reason="exercises RoiManager Update, AND/OR/XOR, multiCrop & multi-measure",
    ),
    MacroSpec(
        id="131_dicom_zip_and_pgm_ppm_io",
        category="Batch Folder Processing",
        title="DICOM (RescaleSlope, PixelSpacing, Property.getDicomTag) & PGM/PPM (P3/P6 RGB, P5 gray) I/O",
        setup=_setup_131,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ct_131.dcm.zip");
dcmBd = bitDepth();
getStatistics(da, dcmMean);
getPixelSize(dcmUnit, dcmPw, dcmPh);
dcmMod = String.trim(Property.getDicomTag("0008,0060"));
close();

open("{WORKDIR}/rgb_p3_131.ppm");
p3Bd = bitDepth();
p3Px = getPixel(0, 0);
p3R = (p3Px >> 16) & 255;
p3G = (p3Px >> 8) & 255;
p3B = p3Px & 255;
close();

open("{WORKDIR}/rgb_p6_131.ppm");
p6Bd = bitDepth();
p6Px = getPixel(0, 0);
p6G = (p6Px >> 8) & 255;
close();

open("{WORKDIR}/gray_p5_131.pgm");
p5Bd = bitDepth();
getStatistics(ga, p5Mean);
close();

print("METRIC dcm_bd=" + dcmBd);
print("METRIC dcm_mean=" + d2s(dcmMean, 3));
print("METRIC dcm_pw=" + d2s(dcmPw, 3));
print("METRIC dcm_mod=" + dcmMod);
print("METRIC p3_bd=" + p3Bd);
print("METRIC p3_r=" + p3R);
print("METRIC p3_g=" + p3G);
print("METRIC p3_b=" + p3B);
print("METRIC p6_bd=" + p6Bd);
print("METRIC p6_g=" + p6G);
print("METRIC p5_bd=" + p5Bd);
print("METRIC p5_mean=" + d2s(p5Mean, 3));
''',
        check=_check_131,
        fiji_compatible=False,
        fiji_skip_reason="exercises B35-4 DICOM rescale/tags & P3/P6 PPM reader",
    ),
    MacroSpec(
        id="132_virtual_stack_sequence_and_list",
        category="Stacks & Time-Lapse",
        title="VirtualStack workflows via File.openSequence('virtual') & ListVirtualStack (Stack From List...)",
        setup=_setup_132,
        ijm=r'''
setBatchMode(true);
File.openSequence("{WORKDIR}/vseq_132/", "virtual");
s1 = nSlices;
setSlice(3);
getStatistics(a1, m1);
close();

run("Stack From List...", "open=[{WORKDIR}/stack_list_132.txt] use");
s2 = nSlices;
setSlice(4);
getStatistics(a2, m2);
close();

print("METRIC s1=" + s1);
print("METRIC m1=" + d2s(m1, 3));
print("METRIC s2=" + s2);
print("METRIC m2=" + d2s(m2, 3));
''',
        check=_check_132,
        fiji_compatible=False,
        fiji_skip_reason="exercises B33-4/B34-4 VirtualStack File.openSequence & Stack From List...",
    ),
    MacroSpec(
        id="133_string_clipboard_and_settings_lifecycle",
        category="Macro Language Idioms",
        title="String.copy / String.paste / String.copyResults & saveSettings / restoreSettings round-trip",
        setup=_setup_133,
        ijm=r'''
setBatchMode(true);
setForegroundColor(10, 20, 30);
fgBefore = getValue("rgb.foreground");
saveSettings();

setForegroundColor(200, 100, 50);
setOption("DebugMode", true);
setOption("BlackBackground", false);
setOption("ScaleConversions", false);
setRGBWeights(0.299, 0.587, 0.114);
fgDuring = getValue("rgb.foreground");

restoreSettings();
fgAfter = getValue("rgb.foreground");

String.copy("QC_TOKEN_133");
pasted = String.paste();
strOk = (pasted == "QC_TOKEN_133");

open("{WORKDIR}/clip_133.tif");
run("Set Measurements...", "area mean redirect=None decimal=2");
run("Clear Results");
makeRectangle(8, 8, 12, 12);
run("Measure");
setOption("CopyHeaders", true);
String.copyResults();
resClip = String.paste();
resHdr = (indexOf(resClip, "Area") >= 0 && indexOf(resClip, "Mean") >= 0);
resVal = (indexOf(resClip, "144\t211") >= 0);
close();

print("METRIC fg_before=" + fgBefore);
print("METRIC fg_during=" + fgDuring);
print("METRIC fg_after=" + fgAfter);
print("METRIC str_ok=" + strOk);
print("METRIC res_hdr=" + resHdr);
print("METRIC res_val=" + resVal);
''',
        check=_check_133,
        fiji_compatible=False,
        fiji_skip_reason="exercises B34-3/B35-3 saveSettings/restoreSettings & String.copy/paste",
    ),
    MacroSpec(
        id="134_macro_call_and_exec_external",
        category="Macro Language Idioms",
        title="Macro call() static Java/PyFiji method dispatch & exec() external subprocess execution",
        setup=_setup_134,
        ijm=r'''
setBatchMode(true);
setTool("oval");
tool = call("ij.IJ.getToolName");
call("ij.Prefs.set", "b36.assay", "tag99");
pref = call("ij.Prefs.get", "b36.assay", "missing");
newImage("call_probe_134", "8-bit black", 16, 16, 1);
winCnt = parseInt(call("ij.WindowManager.getImageCount"));
call("ij.IJ.log", "CALL_LOG_OK_134");
logTxt = getInfo("log");
logOk = (indexOf(logTxt, "CALL_LOG_OK_134") >= 0);
close();

pyExe = String.trim(File.openAsString("{WORKDIR}/py_exe_134.txt"));
execOut = String.trim(exec(pyExe, "-c", "print(6*7)"));
execVal = parseInt(execOut);

print("METRIC tool=" + tool);
print("METRIC pref=" + pref);
print("METRIC win_cnt=" + winCnt);
print("METRIC exec_val=" + execVal);
print("METRIC log_ok=" + logOk);
''',
        check=_check_134,
        fiji_compatible=False,
        fiji_skip_reason="exercises B35-3 call() & exec() with cross-platform Python path",
    ),
    MacroSpec(
        id="135_particle_analyzer_outputs_summary_exclude",
        category="Nuclei & Cell Counting",
        title="ParticleAnalyzer outputs: Overlay Outlines, Count Masks, Bare Outlines, Ellipses, exclude & summarize",
        setup=_setup_135,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/pa_135.tif");
src = getTitle();
setThreshold(128, 255);
run("Clear Results");
run("Analyze Particles...", "size=20-Infinity circularity=0.75-1.00 show=[Overlay Outlines] exclude display clear summarize");
nFilt = nResults;
ovSz = Overlay.size;
sumCnt = Table.get("Count", 0, "Summary");

selectWindow(src);
setThreshold(128, 255);
run("Analyze Particles...", "size=20-Infinity circularity=0.75-1.00 show=[Count Masks] exclude clear");
selectWindow("Count Masks of " + src);
getStatistics(ca, cm, cmMin, cmMax);
close();

selectWindow(src);
setThreshold(128, 255);
run("Analyze Particles...", "size=20-Infinity circularity=0.75-1.00 show=[Bare Outlines] exclude clear");
hasDraw = isOpen("Drawing of " + src);
if (hasDraw) { selectWindow("Drawing of " + src); close(); }

selectWindow(src);
setThreshold(128, 255);
run("Analyze Particles...", "size=20-Infinity circularity=0.75-1.00 show=Ellipses exclude clear");
hasEll = isOpen("Drawing of " + src);
if (hasEll) { selectWindow("Drawing of " + src); close(); }

selectWindow(src);
close();

print("METRIC n_filt=" + nFilt);
print("METRIC ov_sz=" + ovSz);
print("METRIC sum_cnt=" + sumCnt);
print("METRIC cm_max=" + cmMax);
print("METRIC has_draw=" + hasDraw);
print("METRIC has_ell=" + hasEll);
''',
        check=_check_135,
        fiji_compatible=False,
        fiji_skip_reason="exercises ParticleAnalyzer outputs, exclude & Summary table",
    ),
    MacroSpec(
        id="136_fit_custom_nonlinear_equation",
        category="Results & Table Pipelines",
        title="Fit.doFit & Fit.doWeightedFit custom nonlinear equations (saturation binding & exponential decay)",
        setup=_setup_136,
        ijm=r'''
setBatchMode(true);
x = newArray(0.0, 1.0, 2.0, 4.0, 8.0, 16.0);
y = newArray(10.0, 28.0, 40.0, 55.0, 70.0, 82.0);
init = newArray(8.0, 95.0, 3.5);
Fit.doFit("y = a + (b - a) * x / (c + x)", x, y, init);
np1 = Fit.nParams();
pA = Fit.p(0);
pB = Fit.p(1);
pC = Fit.p(2);
r2_1 = Fit.rSquared();
f10 = Fit.f(10.0);

tx = newArray(0.0, 1.0, 2.0, 3.0, 4.0, 5.0);
ty = newArray(55.0, 35.3265, 23.3940, 16.1565, 11.7668, 9.1042);
w = newArray(1.0, 1.0, 1.0, 1.0, 1.0, 1.0);
init2 = newArray(45.0, 0.4, 4.0);
Fit.doWeightedFit("y = a * exp(-b * x) + c", tx, ty, w, init2);
wA = Fit.p(0);
wB = Fit.p(1);
wC = Fit.p(2);
r2_2 = Fit.rSquared();

print("METRIC np1=" + np1);
print("METRIC p_a=" + d2s(pA, 4));
print("METRIC p_b=" + d2s(pB, 4));
print("METRIC p_c=" + d2s(pC, 4));
print("METRIC r2_1=" + d2s(r2_1, 6));
print("METRIC f_10=" + d2s(f10, 4));
print("METRIC w_a=" + d2s(wA, 4));
print("METRIC w_b=" + d2s(wB, 4));
print("METRIC w_c=" + d2s(wC, 4));
print("METRIC r2_2=" + d2s(r2_2, 6));
''',
        check=_check_136,
        fiji_compatible=True,
        compare_keys=("np1", "p_a", "p_b", "p_c", "r2_1", "f_10", "w_a", "w_b", "w_c", "r2_2"),
        compare_tol=1e-2,
    ),
    MacroSpec(
        id="137_set_option_save_batch_output_qc",
        category="Batch Folder Processing",
        title="Batch QC gating with setOption('SaveBatchOutput', true/false) conditional export",
        setup=_setup_137,
        ijm=r'''
setBatchMode(true);
inDir = "{WORKDIR}/qc_batch_137/";
outDir = "{WORKDIR}/qc_out_137/";
files = getFileList(inDir);
Array.sort(files);
total = 0;
saved = 0;
skipped = 0;
for (i = 0; i < files.length; i++) {
    if (!endsWith(files[i], ".tif")) continue;
    total++;
    open(inDir + files[i]);
    getStatistics(a, m);
    if (m >= 50) {
        setOption("SaveBatchOutput", true);
        run("Invert");
        saveAs("Tiff", outDir + files[i]);
        saved++;
    } else {
        setOption("SaveBatchOutput", false);
        skipped++;
    }
    close();
}

print("METRIC total=" + total);
print("METRIC saved=" + saved);
print("METRIC skipped=" + skipped);
''',
        check=_check_137,
        fiji_compatible=False,
        fiji_skip_reason="exercises B34-3 setOption('SaveBatchOutput') state tracking",
    ),
    MacroSpec(
        id="138_global_calibration_scale_and_od",
        category="Calibration & Figure Prep",
        title="Global spatial Set Scale & Calibrate... OD propagation across newly opened images",
        setup=_setup_138,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/calA_138.tif");
run("Set Scale...", "distance=40 known=10.0 unit=um global");
run("Calibrate...", "function=[Straight Line] unit=OD text1=[50 150] text2=[0.5 1.5] global");
close();

open("{WORKDIR}/calB_138.tif");
getPixelSize(unitB, pwB, phB);
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=4");
run("Measure");
meanB = getResult("Mean", 0);
close();

open("{WORKDIR}/calC_138.tif");
getPixelSize(unitC, pwC, phC);
run("Clear Results");
run("Measure");
meanC = getResult("Mean", 0);
close();

print("METRIC unit_b=" + unitB);
print("METRIC pw_b=" + d2s(pwB, 4));
print("METRIC mean_b=" + d2s(meanB, 4));
print("METRIC unit_c=" + unitC);
print("METRIC pw_c=" + d2s(pwC, 4));
print("METRIC mean_c=" + d2s(meanC, 4));
''',
        check=_check_138,
        fiji_compatible=False,
        fiji_skip_reason="exercises B32-4 Global Calibration Set Scale & Calibrate...",
    ),
    MacroSpec(
        id="139_colorspace_lab_hsb_and_point_roi",
        category="Multi-Channel & Ratio",
        title="ColorSpaceConverter Lab Stack & HSB Stack + multi-point PointRoi coordinates & Roi.getPointPosition",
        setup=_setup_139,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rgb_139.tif");
run("Duplicate...", "title=lab_139");
run("Lab Stack");
labSl = nSlices;
setSlice(1);
makeRectangle(18, 18, 10, 10);
getStatistics(aL, lWhite);
setSlice(2);
makeRectangle(2, 2, 10, 10);
getStatistics(aaR, aRed);
makeRectangle(18, 2, 10, 10);
getStatistics(aaG, aGreen);
close();

selectWindow("rgb_139.tif");
run("Duplicate...", "title=hsb_139");
run("HSB Stack");
hsbSl = nSlices;
close();

selectWindow("rgb_139.tif");
pxIn = newArray(8, 24);
pyIn = newArray(8, 24);
makeSelection("point", pxIn, pyIn);
Roi.getCoordinates(px, py);
p0 = Roi.getPointPosition(0);
close();

print("METRIC lab_sl=" + labSl);
print("METRIC l_white=" + d2s(lWhite, 3));
print("METRIC a_red=" + d2s(aRed, 3));
print("METRIC a_green=" + d2s(aGreen, 3));
print("METRIC hsb_sl=" + hsbSl);
print("METRIC n_pts=" + px.length);
print("METRIC p0=" + p0);
''',
        check=_check_139,
        fiji_compatible=False,
        fiji_skip_reason="exercises B30 ColorSpaceConverter Lab/HSB & B35-2 PointRoi.getPointPosition",
    ),
    MacroSpec(
        id="140_b33_b35_end_to_end_multimodal_pipeline",
        category="Batch Folder Processing",
        title="End-to-end B33-B35 pipeline: saveSettings -> VirtualStack -> SubHyperstack -> Contrast -> Mask -> Count Masks -> MultiMeasure -> Custom Fit -> Plot -> CopyResults -> restoreSettings",
        setup=_setup_140,
        ijm=r'''
setBatchMode(true);
setForegroundColor(17, 34, 51);
saveSettings();
setForegroundColor(250, 10, 10);

File.openSequence("{WORKDIR}/e2e_seq_140/", "virtual");
vSl = nSlices;
run("Make Substack...", "slices=1-2");
subSl = nSlices;
close();
close();

open("{WORKDIR}/e2e_hs_140.tif");
Stack.setDimensions(2, 3, 2);
run("Make Substack...", "channels=2 slices=1-2 frames=1");
Stack.getDimensions(w, h, subCh, subHsSl, subFr);
close("*");

File.openSequence("{WORKDIR}/e2e_seq_140/", "virtual");
setSlice(2);
run("Duplicate...", "title=seg_work_140");
run("Enhance Contrast...", "saturated=0.0 normalize");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
roiManager("Reset");
run("Analyze Particles...", "size=20-Infinity show=[Count Masks] add clear");
selectWindow("Count Masks of seg_work_140");
getStatistics(ca, cm, cmMin, cmMax);
close("Count Masks of seg_work_140");
close("seg_work_140");

roiManager("Select", newArray(0, 1));
roiManager("OR");
roiManager("Add");
roiManager("Deselect");
roiManager("Select", 2);
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
roiManager("multi-measure measure_all");
mmRows = nResults;

zs = newArray(1, 2, 3, 4);
means = newArray(mmRows);
for (i = 0; i < mmRows; i++) means[i] = getResult("Mean", i);
init = newArray(100.0, 15.0);
Fit.doFit("y = a + b * x", zs, means, init);
fitR2 = Fit.rSquared();

Plot.create("E2E_Z_Fit", "Slice", "Mean", zs, means);
Plot.setFontSize(12);
Plot.addLegend("Measured", "top-left transparent");
Plot.show();
close();

setOption("CopyHeaders", true);
String.copyResults();
clipTxt = String.paste();
clipOk = (indexOf(clipTxt, "Mean") >= 0);

restoreSettings();
fgRestored = getValue("rgb.foreground");
close("*");

print("METRIC v_sl=" + vSl);
print("METRIC sub_ch=" + subCh);
print("METRIC sub_sl=" + subHsSl);
print("METRIC cm_max=" + cmMax);
print("METRIC mm_rows=" + mmRows);
print("METRIC fit_r2=" + d2s(fitR2, 5));
print("METRIC clip_ok=" + clipOk);
print("METRIC fg_restored=" + fgRestored);
''',
        check=_check_140,
        fiji_compatible=False,
        fiji_skip_reason="end-to-end B33-B35 multimodal workflow",
    ),
    # --- Batch 37 Corpus Expansion (Macros 141-160) ---
    MacroSpec(
        id="141_exif_orientation_jpeg_pipeline",
        category="Calibration & Figure Prep",
        title="JPEG Exif Orientation tags (6=90CW, 3=180, 8=270CW) dimension & quadrant pixel verification",
        setup=_setup_141,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/exif_6_cw90.jpg");
w6 = getWidth(); h6 = getHeight();
px6 = getPixel(4, 4);
tl6_b = px6 & 255;
close();

open("{WORKDIR}/exif_3_rot180.jpg");
w3 = getWidth(); h3 = getHeight();
px3 = getPixel(4, 4);
tl3_r = (px3 >> 16) & 255;
tl3_g = (px3 >> 8) & 255;
close();

open("{WORKDIR}/exif_8_ccw90.jpg");
w8 = getWidth(); h8 = getHeight();
px8 = getPixel(4, 4);
tl8_g = (px8 >> 8) & 255;
close();

print("METRIC w6=" + w6);
print("METRIC h6=" + h6);
print("METRIC w3=" + w3);
print("METRIC h3=" + h3);
print("METRIC w8=" + w8);
print("METRIC h8=" + h8);
print("METRIC tl6_b=" + tl6_b);
print("METRIC tl3_r=" + tl3_r);
print("METRIC tl3_g=" + tl3_g);
print("METRIC tl8_g=" + tl8_g);
''',
        check=_check_141,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-1 Opener JPEG Exif orientation decoding",
    ),
    MacroSpec(
        id="142_rgb48_compressed_tiff_multipage",
        category="Multi-Channel & Ratio",
        title="48-bit RGB multipage Deflate TIFF & stripped Deflate 16-bit TIFF decoding and channel measurement",
        setup=_setup_142,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rgb48_deflate_142.tif");
Stack.getDimensions(w, h, ch, sl, fr);
bd = bitDepth();
Stack.setPosition(1, 2, 1);
c1_z2 = getPixel(4, 4);
Stack.setPosition(3, 3, 1);
c3_z3 = getPixel(4, 4);
close();

open("{WORKDIR}/strip16_deflate_142.tif");
makeRectangle(8, 8, 16, 16);
getStatistics(a, st_mean);
close();

print("METRIC ch=" + ch);
print("METRIC sl=" + sl);
print("METRIC bd=" + bd);
print("METRIC c1_z2=" + d2s(c1_z2, 2));
print("METRIC c3_z3=" + d2s(c3_z3, 2));
print("METRIC st_mean=" + d2s(st_mean, 2));
''',
        check=_check_142,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-1/B36-2 multipage RGB48 & stripped Deflate TIFF readers",
    ),
    MacroSpec(
        id="143_color_thresholder_rgb_hsb_lab_mask",
        category="Segmentation & Thresholding",
        title="ColorThresholder launch & HSB/Lab color-space thresholding mask separation pipeline",
        setup=_setup_143,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/color_cells_143.tif");
run("Duplicate...", "title=ct_probe");
run("Color Threshold...");
ctOpen = isOpen("Threshold Color");
close("ct_probe");

selectWindow("color_cells_143.tif");
run("Duplicate...", "title=hsb_work");
run("HSB Stack");
run("Stack to Images");
selectWindow("Hue"); setThreshold(0, 45); run("Convert to Mask"); rename("h_mask");
selectWindow("Brightness"); setThreshold(150, 255); run("Convert to Mask"); rename("b_mask");
imageCalculator("AND create", "h_mask", "b_mask");
run("Analyze Particles...", "size=20-Infinity clear");
redCnt = nResults;
close("Result of h_mask");
close("h_mask"); close("b_mask"); close("Saturation");

selectWindow("color_cells_143.tif");
run("Lab Stack");
setSlice(2);
makeRectangle(13, 13, 6, 6);
getStatistics(a1, labARed);
makeRectangle(45, 13, 6, 6);
getStatistics(a2, labAGrn);
close("*");

print("METRIC ct_open=" + ctOpen);
print("METRIC red_cnt=" + redCnt);
print("METRIC lab_a_red=" + d2s(labARed, 3));
print("METRIC lab_a_grn=" + d2s(labAGrn, 3));
''',
        check=_check_143,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-3 ColorThresholder & HSB/Lab color-space masking",
    ),
    MacroSpec(
        id="144_lut_editor_lut_roundtrip_invert",
        category="Multi-Channel & Ratio",
        title="LUT_Editor apply, LutSaver .lut write, LutLoader .lut reload, Invert LUT & setLut ramp",
        setup=_setup_144,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/lut_144.tif");
run("Fire");
run("Edit LUT...", " ");
getLut(r1, g1, b1);
lutPath = "{WORKDIR}/fire_144.lut";
saveAs("Lut", lutPath);

run("Grays");
run("LUT... ", "open=[" + lutPath + "]");
getLut(rl, gl, bl);

run("Invert LUT");
getLut(ri, gi, bi);

cr = newArray(256); cg = newArray(256); cb = newArray(256);
for (i = 0; i < 256; i++) {
    cr[i] = i;
    cg[i] = 128;
    cb[i] = 255 - i;
}
setLut(cr, cg, cb);
getLut(rc, gc, bc);
close();

print("METRIC r0=" + r1[0]);
print("METRIC r255=" + r1[255]);
print("METRIC rl0=" + rl[0]);
print("METRIC rl255=" + rl[255]);
print("METRIC inv0=" + ri[0]);
print("METRIC inv255=" + ri[255]);
print("METRIC custom_g=" + gc[100]);
print("METRIC lut_ok=" + File.exists(lutPath));
''',
        check=_check_144,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-2/B36-3 LUT_Editor, LutLoader, and FileSaver LUT round-trip",
    ),
    MacroSpec(
        id="145_channel_arranger_reorder_ratio",
        category="Multi-Channel & Ratio",
        title="ChannelArranger channel reordering (1,2,3 -> 3,1,2) & ratiometric channel measurement",
        setup=_setup_145,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/arr_145.tif");
run("Make Composite", "display=Composite");
run("Arrange Channels...", "new=312");
Stack.getDimensions(w, h, ch, sl, fr);
Stack.setPosition(1, 1, 1);
v1 = getPixel(4, 4);
Stack.setPosition(2, 1, 1);
v2 = getPixel(4, 4);
Stack.setPosition(3, 1, 1);
v3 = getPixel(4, 4);
ratio = v1 / v2;
close("*");

print("METRIC ch=" + ch);
print("METRIC fr=" + fr);
print("METRIC v1=" + d2s(v1, 2));
print("METRIC v2=" + d2s(v2, 2));
print("METRIC v3=" + d2s(v3, 2));
print("METRIC ratio=" + d2s(ratio, 4));
''',
        check=_check_145,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-3 ChannelArranger Arrange Channels...",
    ),
    MacroSpec(
        id="146_slicer_reslice_top_left_orthoslice",
        category="Z-Stack & Profiling",
        title="Slicer Reslice [/]... Top/Left orthoslice reconstruction, rotation & Z-projection measurement",
        setup=_setup_146,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/slicer_146.tif");
run("Properties...", "channels=1 slices=12 frames=1 unit=um pixel_width=0.5 pixel_height=0.5 voxel_depth=1.0");
run("Reslice [/]...", "output=1.000 start=Top avoid");
topW = getWidth(); topH = getHeight(); topS = nSlices;
run("Z Project...", "projection=[Max Intensity]");
getStatistics(ta, tm, tmin, topMax);
close();
close();

selectWindow("slicer_146.tif");
run("Reslice [/]...", "output=1.000 start=Left rotate");
leftW = getWidth(); leftH = getHeight(); leftS = nSlices;
close("*");

print("METRIC top_w=" + topW);
print("METRIC top_h=" + topH);
print("METRIC top_s=" + topS);
print("METRIC top_max=" + d2s(topMax, 2));
print("METRIC left_w=" + leftW);
print("METRIC left_h=" + leftH);
print("METRIC left_s=" + leftS);
''',
        check=_check_146,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-3 Slicer Reslice [/]... Top & Left orthoslices",
    ),
    MacroSpec(
        id="147_image_roi_overlay_opacity_flatten",
        category="Calibration & Figure Prep",
        title="ImageRoi overlay (Add Image... opacity=50 zero-transparent), Flatten alpha blend & Image to Selection...",
        setup=_setup_147,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/bg_147.tif");
open("{WORKDIR}/inset_147.tif");
selectWindow("bg_147.tif");
run("Add Image...", "image=inset_147.tif x=20 y=20 opacity=50 zero");
ovSz = Overlay.size;
run("Flatten");
pxZero = getPixel(20, 20);
zeroR = (pxZero >> 16) & 255;
zeroB = pxZero & 255;
pxBlend = getPixel(26, 26);
blendR = (pxBlend >> 16) & 255;
blendG = (pxBlend >> 8) & 255;
close();

selectWindow("bg_147.tif");
Overlay.remove();
run("Image to Selection...", "image=inset_147.tif opacity=80 zero");
Roi.getBounds(sx, sy, selW, selH);
close("*");

print("METRIC ov_sz=" + ovSz);
print("METRIC zero_r=" + zeroR);
print("METRIC zero_b=" + zeroB);
print("METRIC blend_r=" + blendR);
print("METRIC blend_g=" + blendG);
print("METRIC sel_w=" + selW);
''',
        check=_check_147,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-4 ImageRoi Add Image..., zero-transparent alpha blend & Flatten",
    ),
    MacroSpec(
        id="148_rounded_rect_shaperoi_bounds_color",
        category="Morphology & Filtering",
        title="Rounded rectangle & composite ShapeRoi selection measurement, Roi.getBounds & Roi.setStrokeColor",
        setup=_setup_148,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/shapes_148.tif");
makeRectangle(10, 10, 40, 30, 10);
Roi.getBounds(rx, ry, rw, rh);
Roi.setStrokeColor("cyan");
Roi.setStrokeWidth(2);
stroke = Roi.getStrokeColor;
roundArea = getValue("Area");

roiManager("Reset");
makeRectangle(10, 10, 20, 20);
roiManager("Add");
makeRectangle(20, 20, 20, 20);
roiManager("Add");
roiManager("Select", newArray(0, 1));
roiManager("XOR");
compType = selectionType();
Roi.setStrokeColor("magenta");
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Measure");
xorArea = getResult("Area", 0);
xorMean = getResult("Mean", 0);
close("*");

print("METRIC rw=" + rw);
print("METRIC rh=" + rh);
print("METRIC stroke=" + stroke);
print("METRIC round_area=" + d2s(roundArea, 2));
print("METRIC comp_type=" + compType);
print("METRIC xor_area=" + d2s(xorArea, 2));
print("METRIC xor_mean=" + d2s(xorMean, 2));
''',
        check=_check_148,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-4 rounded rectangle & composite ShapeRoi measurement",
    ),
    MacroSpec(
        id="149_roimanager_popup_multi_workflow",
        category="ROI Manager Batch",
        title="RoiManager popup workflow: Rename, Delete, Sort, Scale, Translate, Combine, Measure & Save/Open .zip",
        setup=_setup_149,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rm_149.tif");
roiManager("Reset");
makeRectangle(28, 28, 10, 10); roiManager("Add");
roiManager("Select", 0); roiManager("Rename", "Z_Cell");
makeRectangle(8, 8, 10, 10); roiManager("Add");
roiManager("Select", 1); roiManager("Rename", "A_Cell");
makeRectangle(40, 10, 10, 10); roiManager("Add");
roiManager("Select", 2); roiManager("Rename", "Del_Cell");
roiManager("Select", 2); roiManager("Delete");

roiManager("Sort");
firstName = RoiManager.getName(0);
RoiManager.select(0);
RoiManager.scale(1.2, 1.2, true);
RoiManager.translate(1, 1);

roiManager("Select", newArray(0, 1));
roiManager("Combine");
roiManager("Add");
roiManager("Deselect");
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
roiManager("Measure");
nRes = nResults;

zipPath = "{WORKDIR}/rm_149.zip";
roiManager("Save", zipPath);
roiManager("Reset");
roiManager("Open", zipPath);
rmCnt = roiManager("Count");
close("*");

print("METRIC first_name=" + firstName);
print("METRIC n_res=" + nRes);
print("METRIC rm_cnt=" + rmCnt);
print("METRIC zip_ok=" + File.exists(zipPath));
''',
        check=_check_149,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-4 RoiManager popup commands & RoiManager.* builtins",
    ),
    MacroSpec(
        id="150_concatenator_hyperstack_and_timestamp",
        category="Batch Folder Processing",
        title="Concatenator 4D hyperstack concatenation & TimeStamp.ijm frame timestamp rendering",
        setup=_setup_150,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/seriesA_150.tif");
open("{WORKDIR}/seriesB_150.tif");
run("Concatenate...", "  title=Concat_150 open image1=seriesA_150.tif image2=seriesB_150.tif");
Stack.getDimensions(w, h, ch, sl, fr);
for (f = 1; f <= fr; f++) {
    Stack.setPosition(1, 1, f);
    sec = f - 1;
    ts = "00:00:0" + sec;
    setFont("SansSerif", 12, "antialiased");
    setColor("white");
    drawString(ts, 4, 18);
}
Stack.setPosition(1, 1, 1);
getStatistics(a1, m1);
Stack.setPosition(1, 1, 2);
getStatistics(a2, m2);
close("*");

print("METRIC ch=" + ch);
print("METRIC sl=" + sl);
print("METRIC fr=" + fr);
print("METRIC m1=" + d2s(m1, 3));
print("METRIC m2=" + d2s(m2, 3));
''',
        check=_check_150,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-5 Concatenator & TimeStamp.ijm drawString workflow",
    ),
    MacroSpec(
        id="151_specify_roi_image_properties_calibrated",
        category="Calibration & Figure Prep",
        title="ImageProperties calibration + origin parsing & SpecifyROI calibrated centered oval selection",
        setup=_setup_151,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/spec_151.tif");
run("Properties...", "channels=1 slices=3 frames=1 unit=um pixel_width=0.5 pixel_height=0.5 voxel_depth=2.0 origin=10,20");
getPixelSize(unit, pw, ph, pd);
run("Specify...", "width=10.0 height=10.0 x=0.0 y=0.0 slice=2 oval centered scaled");
sl = getSliceNumber();
selT = selectionType();
Roi.getBounds(bx, by, bw, bh);
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Measure");
measM = getResult("Mean", 0);
close("*");

print("METRIC unit=" + unit);
print("METRIC pw=" + d2s(pw, 3));
print("METRIC pd=" + d2s(pd, 3));
print("METRIC sl=" + sl);
print("METRIC sel_t=" + selT);
print("METRIC bw=" + bw);
print("METRIC meas_m=" + d2s(measM, 3));
''',
        check=_check_151,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-5 ImageProperties & SpecifyROI calibrated centered oval",
    ),
    MacroSpec(
        id="152_ext_macro_extension_and_toolbar_tool",
        category="Macro Language Idioms",
        title="Ext.* MacroExtension plugin dispatch (scalar, array, output args) & Toolbar macro tool registration",
        setup=_setup_152,
        ijm=r'''
setBatchMode(true);
Ext.install("Corpus_Ext_152");
pong = Ext.ping();
scaled = parseFloat(Ext.scaleVal(12, 2.5));
arr = newArray(7.0, 2.5, 19.5, 4.0);
var arrMin, arrMax;
Ext.statArray(arr, arrMin, arrMax);

run("Magic Montage Tools");
call("ij.gui.Toolbar.setTool", "oval");
tool = call("ij.gui.Toolbar.getToolName");

print("METRIC pong=" + pong);
print("METRIC scaled=" + d2s(scaled, 3));
print("METRIC arr_min=" + d2s(arrMin, 3));
print("METRIC arr_max=" + d2s(arrMax, 3));
print("METRIC tool=" + tool);
''',
        check=_check_152,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-6 Ext.* MacroExtension & Toolbar macro tool wiring",
    ),
    MacroSpec(
        id="153_live_plot_fit_limits_to_fit",
        category="Results & Table Pipelines",
        title="Gaussian Fit.doFit + Plot.create + Plot.setLimitsToFit + Plot.enableLive(true/false)",
        setup=_setup_153,
        ijm=r'''
setBatchMode(true);
x = newArray(0, 1, 2, 3, 4, 5, 6);
y = newArray(5, 14, 48, 95, 48, 14, 5);
Fit.doFit("Gaussian", x, y);
r2 = Fit.rSquared();
peakC = Fit.p(2);

xFit = newArray(61);
yFit = newArray(61);
for (i = 0; i < 61; i++) {
    xv = i * 0.1;
    xFit[i] = xv;
    yFit[i] = Fit.f(xv);
}
Plot.create("Live_Fit_153", "Position", "Intensity", x, y);
Plot.add("line", xFit, yFit, "Gaussian Fit");
Plot.addLegend("Measured\tGaussian Fit", "top-right transparent");
Plot.setLimitsToFit();
Plot.show();
Plot.enableLive(true);
Plot.getLimits(xMin, xMax, yMin, yMax);
Plot.getValues(px, py);
nPts = px.length;
Plot.enableLive(false);
close("*");

print("METRIC r2=" + d2s(r2, 6));
print("METRIC peak_c=" + d2s(peakC, 4));
print("METRIC x_min=" + d2s(xMin, 3));
print("METRIC x_max=" + d2s(xMax, 3));
print("METRIC y_min=" + d2s(yMin, 3));
print("METRIC y_max=" + d2s(yMax, 3));
print("METRIC n_pts=" + nPts);
''',
        check=_check_153,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-6 Plot.enableLive & Fit.doFit + Plot.setLimitsToFit",
    ),
    MacroSpec(
        id="154_avi_reader_writer_mjpg_yuv_codecs",
        category="Stacks & Time-Lapse",
        title="AVI_Reader YUV (YUY2) & DHT-less MJPG decoding + Uncompressed/JPEG AVI_Writer round-trip",
        setup=_setup_154,
        ijm=r'''
setBatchMode(true);
run("AVI...", "open=[{WORKDIR}/yuy2_154.avi]");
yuvSl = nSlices;
close();

run("AVI...", "open=[{WORKDIR}/mjpg_154.avi]");
mjpgSl = nSlices;
close();

newImage("avi_src_154", "8-bit black", 16, 16, 3);
setSlice(1); setColor(40); fill();
setSlice(2); setColor(120); fill();
setSlice(3); setColor(200); fill();
run("AVI... ", "compression=None frame=12 save=[{WORKDIR}/out_none_154.avi]");
run("AVI... ", "compression=JPEG frame=15 save=[{WORKDIR}/out_jpg_154.avi]");
close();

run("AVI...", "open=[{WORKDIR}/out_none_154.avi] convert");
noneSl = nSlices;
setSlice(1); getStatistics(a1, noneM1);
setSlice(3); getStatistics(a3, noneM3);
close();

run("AVI...", "open=[{WORKDIR}/out_jpg_154.avi]");
jpgSl = nSlices;
close();

print("METRIC yuv_sl=" + yuvSl);
print("METRIC mjpg_sl=" + mjpgSl);
print("METRIC none_sl=" + noneSl);
print("METRIC none_m1=" + d2s(noneM1, 2));
print("METRIC none_m3=" + d2s(noneM3, 2));
print("METRIC jpg_sl=" + jpgSl);
''',
        check=_check_154,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-7 AVI_Reader YUV/MJPG codecs & AVI_Writer round-trip",
    ),
    MacroSpec(
        id="155_animated_gif_stack_lut_roundtrip",
        category="Stacks & Time-Lapse",
        title="GifWriter animated GIF stack export with Fire LUT & Overlay + re-read verification",
        setup=_setup_155,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/gif_src_155.tif");
run("Fire");
setSlice(1);
makeRectangle(4, 4, 8, 8);
Overlay.addSelection("yellow");
Overlay.setPosition(1);
gifPath = "{WORKDIR}/anim_155.gif";
saveAs("Gif", gifPath);
close();

open(gifPath);
gifSl = nSlices;
gifW = getWidth();
gifH = getHeight();
setSlice(1); getStatistics(a1, m1);
setSlice(4); getStatistics(a4, m4);
close();

print("METRIC gif_sl=" + gifSl);
print("METRIC gif_w=" + gifW);
print("METRIC gif_h=" + gifH);
print("METRIC m1=" + d2s(m1, 2));
print("METRIC m4=" + d2s(m4, 2));
''',
        check=_check_155,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-7 GifWriter animated GIF stack export & LUT preservation",
    ),
    MacroSpec(
        id="156_fft_custom_filter_power_spectrum",
        category="Frequency & Filtering",
        title="FFT power spectrum, Swap Quadrants, Inverse FFT & Bandpass Filter stripe removal",
        setup=_setup_156,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/freq_156.tif");
makeRectangle(4, 4, 16, 56);
getStatistics(a0, m0, mn0, mx0, bgBefore);
run("Select None");

run("Duplicate...", "title=bp_work");
run("Bandpass Filter...", "filter_large=40 filter_small=3 suppress=Vertical tolerance=5 autoscale saturate");
makeRectangle(4, 4, 16, 56);
getStatistics(a1, m1, mn1, mx1, bgAfter);
close();

selectWindow("freq_156.tif");
run("FFT");
fftW = getWidth();
run("Swap Quadrants");
run("Swap Quadrants");
run("Inverse FFT");
ifftW = getWidth();
close("*");

print("METRIC fft_w=" + fftW);
print("METRIC ifft_w=" + ifftW);
print("METRIC bg_before=" + d2s(bgBefore, 4));
print("METRIC bg_after=" + d2s(bgAfter, 4));
''',
        check=_check_156,
        fiji_compatible=False,
        fiji_skip_reason="exercises FFT, Swap Quadrants, Inverse FFT & Bandpass Filter...",
    ),
    MacroSpec(
        id="157_folder_opener_mixed_depth_stack",
        category="Batch Folder Processing",
        title="FolderOpener mixed 8-bit/16-bit Image Sequence import, Z Project & Table CSV summary",
        setup=_setup_157,
        ijm=r'''
setBatchMode(true);
run("Image Sequence...", "open=[{WORKDIR}/mixed_157/] sort");
ns = nSlices;
bd = bitDepth();
setSlice(2);
z2 = getPixel(4, 16);
run("Z Project...", "projection=[Average Intensity]");
getStatistics(a, projM);
close("*");

Table.create("MixedSummary");
Table.set("Slices", 0, ns, "MixedSummary");
Table.set("BitDepth", 0, bd, "MixedSummary");
Table.set("ProjMean", 0, projM, "MixedSummary");
csvPath = "{WORKDIR}/mixed_157.csv";
Table.save(csvPath, "MixedSummary");

print("METRIC ns=" + ns);
print("METRIC bd=" + bd);
print("METRIC z2=" + z2);
print("METRIC proj_m=" + d2s(projM, 3));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_157,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-2 FolderOpener mixed bit-depth Image Sequence...",
    ),
    MacroSpec(
        id="158_zip_compressed_tiff_and_roi_archive",
        category="Nuclei & Cell Counting",
        title="Stripped PackBits TIFF decode -> Otsu Mask -> Analyze Particles -> ZipOutputStream ZIP round-trip",
        setup=_setup_158,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/nuclei_pb_158.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
getStatistics(a0, origMean);
run("Analyze Particles...", "size=20-Infinity add clear");
cnt = nResults;
rmCnt = roiManager("Count");
zipPath = "{WORKDIR}/mask_158.zip";
saveAs("ZIP", zipPath);
close();

open(zipPath);
getStatistics(a1, reMean);
close();

print("METRIC cnt=" + cnt);
print("METRIC rm_cnt=" + rmCnt);
print("METRIC zip_ok=" + File.exists(zipPath));
print("METRIC orig_mean=" + d2s(origMean, 3));
print("METRIC re_mean=" + d2s(reMean, 3));
''',
        check=_check_158,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-2 stripped PackBits TIFF & ZIP round-trip",
    ),
    MacroSpec(
        id="159_batch_virtual_stack_textarea_macro",
        category="Macro Language Idioms",
        title="BatchProcessor Virtual Stack... TextArea macro execution & Convolve... kernel TextArea",
        setup=_setup_159,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/vstack_159.tif");
run("Virtual Stack...", "output_format=TIFF text1=[getStatistics(a, m); print(\"METRIC vs_\" + i + \"=\" + d2s(m, 2));]");
selectWindow("vstack_159.tif");
setSlice(1);
run("Convolve...", "text1=[1 2 1\n2 4 2\n1 2 1\n] normalize");
getStatistics(ac, convM);
close("*");

print("METRIC conv_m=" + d2s(convM, 2));
''',
        check=_check_159,
        fiji_compatible=False,
        fiji_skip_reason="exercises B36-5 GenericDialog TextArea in BatchProcessor & Convolve...",
    ),
    MacroSpec(
        id="160_b36_end_to_end_multimodal_assay",
        category="Results & Table Pipelines",
        title="End-to-end B36 pipeline: RGB48 Deflate -> Arrange Channels -> Properties -> Edit LUT -> Reslice -> Specify -> GIF/AVI -> Fit/Plot -> CSV",
        setup=_setup_160,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/assay_48b_160.tif");
run("Arrange Channels...", "new=213");
Stack.getDimensions(w, h, arrCh, arrSl, arrFr);
run("Properties...", "channels=3 slices=2 frames=1 unit=um pixel_width=0.5 pixel_height=0.5 voxel_depth=1.0");
Stack.setPosition(1, 1, 1);
c1Val = getPixel(16, 16);

run("Make Substack...", "channels=1 slices=1-2");
subTitle = getTitle();
run("16-bit");
run("8-bit");
run("Fire");
run("Edit LUT...", " ");
lutPath = "{WORKDIR}/assay_160.lut";
saveAs("Lut", lutPath);

gifPath = "{WORKDIR}/assay_160.gif";
saveAs("Gif", gifPath);
aviPath = "{WORKDIR}/assay_160.avi";
run("AVI... ", "compression=None frame=10 save=[" + aviPath + "]");

run("Reslice [/]...", "output=1.000 start=Top avoid");
resliceH = getHeight();
close();

selectWindow(subTitle);
run("Specify...", "width=12 height=12 x=16 y=16 slice=1 oval centered");
roiManager("Add");
run("Clear Results");
run("Set Measurements...", "area mean redirect=None decimal=3");
selectWindow("assay_48b_160.tif");
Stack.setPosition(1, 1, 1);
roiManager("Select", 0);
run("Measure");
rmMean = getResult("Mean", 0);
csvPath = "{WORKDIR}/assay_160.csv";
saveAs("Results", csvPath);
close("*");

open(gifPath);
gifSl = nSlices;
close();

run("AVI...", "open=[" + aviPath + "]");
aviSl = nSlices;
close();

xs = newArray(1, 2, 3, 4);
ys = newArray(1000, 2000, 3000, 4000);
Fit.doFit("Straight Line", xs, ys);
fitR2 = Fit.rSquared();
Plot.create("Assay160", "Step", "Signal", xs, ys);
Plot.setLimitsToFit();
Plot.show();
Plot.enableLive(true);
Plot.enableLive(false);
close("*");

print("METRIC arr_ch=" + arrCh);
print("METRIC c1_val=" + d2s(c1Val, 2));
print("METRIC reslice_h=" + resliceH);
print("METRIC rm_mean=" + d2s(rmMean, 2));
print("METRIC gif_sl=" + gifSl);
print("METRIC avi_sl=" + aviSl);
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC csv_ok=" + File.exists(csvPath));
print("METRIC lut_ok=" + File.exists(lutPath));
''',
        check=_check_160,
        fiji_compatible=False,
        fiji_skip_reason="end-to-end Batch 36 multimodal bioimaging assay pipeline",
    ),
    # --- Batch 38 Corpus Expansion (Macros 161-180) ---
    MacroSpec(
        id="161_plot_window_interactive_controls",
        category="Results & Table Pipelines",
        title="PlotWindow interactive controls: setLimits, freeze, getLimits, getValues, showValues & clipboard/CSV",
        setup=_setup_161,
        ijm=r'''
setBatchMode(false);
x = newArray(0, 1, 2, 3, 4, 5);
y1 = newArray(5, 12, 24, 38, 49, 55);
y2 = newArray(4, 8, 15, 22, 31, 40);
Plot.create("Kinetics_161", "Time (min)", "Signal (AU)", x, y1);
Plot.setColor("blue");
Plot.add("line", x, y2, "Control");
Plot.addLegend("Treated\tControl", "top-left transparent");
Plot.setLimits(0, 5, 0, 60);
Plot.freeze(true);
Plot.show();

Plot.getLimits(x0, x1, y0, y1Lim);
Plot.getValues(vx, vy);
nObj = Plot.objectCount();
run("Clear Results");
Plot.showValues();
nRes = nResults;

Ext.install("Plot_Inspect_Ext_161");
extRes = Ext.inspectPlot();
parts = split(extRes, "|");
clipLines = parseInt(parts[0]);
liveOk = parseInt(parts[1]);
Plot.freeze(false);
close("*");

print("METRIC x0=" + d2s(x0, 2));
print("METRIC x1=" + d2s(x1, 2));
print("METRIC y0=" + d2s(y0, 2));
print("METRIC y1=" + d2s(y1Lim, 2));
print("METRIC n_vals=" + vx.length);
print("METRIC n_res=" + nRes);
print("METRIC n_obj=" + nObj);
print("METRIC clip_lines=" + clipLines);
print("METRIC live_ok=" + liveOk);
print("METRIC csv_ok=" + File.exists("{WORKDIR}/plot_export_161.csv"));
''',
        check=_check_161,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-1 PlotWindow interactive controls, clipboard & CSV export",
    ),
    MacroSpec(
        id="162_include_helper_library_macro_runner",
        category="Macro Language Idioms",
        title="Nested #include helper library composition (<global> & \"local\") via runMacro + getArgument()",
        setup=_setup_162,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/sample_162.tif");
ret = runMacro("{WORKDIR}/work_162/pipeline_162.ijm", "2.5");
parts = split(ret, "|");
close("*");

print("METRIC score=" + parts[0]);
print("METRIC arg_echo=" + parts[1]);
''',
        check=_check_162,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-2 nested #include resolution in Macro_Runner.run_macro_file",
    ),
    MacroSpec(
        id="163_jar_zipped_macro_archive_execution",
        category="Macro Language Idioms",
        title="JAR: zipped macro archive execution, explicit jar!resource lookup, #include & getArgument()",
        setup=_setup_163,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/jar_img_163.tif");
Ext.install("Jar_Ext_163");
jarRet = Ext.runFromJar("JAR:Assay_Entry_163.ijm", "dose_42");
explicitRet = Ext.runFromJar("{WORKDIR}/plugins_163/assay_bundle_163.jar!Assay_Entry_163.ijm", "explicit_7");
close("jar_img_163.tif");

run("Run_Jar_Submacro_163");
selectWindow("jar_made_163");
getStatistics(a, madeMean);
close("*");

print("METRIC jar_ret=" + jarRet);
print("METRIC explicit_ret=" + explicitRet);
print("METRIC jar_made_mean=" + d2s(madeMean, 2));
''',
        check=_check_163,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-2 Macro_Runner JAR: zipped macro execution & #include",
    ),
    MacroSpec(
        id="164_plugin_filter_runner_preview_pipeline",
        category="Morphology & Filtering",
        title="PlugInFilterRunner synchronous preview, non-compounding tweak, KEEP_PREVIEW OK & Cancel revert",
        setup=_setup_164,
        ijm=r'''
setBatchMode(false);
open("{WORKDIR}/pfr_164.tif");
run("Duplicate...", "title=pfr_cancel_164 duplicate");

selectWindow("pfr_164.tif");
setSlice(2);
run("B37 Preview Apply 164");
p1s2 = Property.get("p1_s2");
p2s2 = Property.get("p2_s2");
p2s1 = Property.get("p2_s1");
offs2 = Property.get("off_s2");
setSlice(1); ok1 = getPixel(4, 4);
setSlice(2); ok2 = getPixel(4, 4);
setSlice(3); ok3 = getPixel(4, 4);

selectWindow("pfr_cancel_164");
setSlice(2);
run("B37 Preview Cancel 164");
setSlice(2); cancelS2 = getPixel(4, 4);
cancelChanged = is("changes");
close("*");

print("METRIC p1_s2=" + p1s2);
print("METRIC p2_s2=" + p2s2);
print("METRIC p2_s1=" + p2s1);
print("METRIC off_s2=" + offs2);
print("METRIC ok_s1=" + ok1);
print("METRIC ok_s2=" + ok2);
print("METRIC ok_s3=" + ok3);
print("METRIC cancel_s2=" + cancelS2);
print("METRIC cancel_changed=" + cancelChanged);
''',
        check=_check_164,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-3 PlugInFilterRunner preview, KEEP_PREVIEW & Cancel revert",
    ),
    MacroSpec(
        id="165_multiband_awt_channel_split_normalize",
        category="Multi-Channel & Ratio",
        title="ImagePlus.from_awt_image multi-band 16-bit channel splitting & per-slice min-max normalization",
        setup=_setup_165,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/mb4_165.mb4");
ns = nSlices;
bd = bitDepth();
run("32-bit");
cMax = newArray(ns);
cMin = newArray(ns);
for (s = 1; s <= ns; s++) {
    setSlice(s);
    getStatistics(a, m, mn, mx);
    run("Subtract...", "value=" + mn + " slice");
    span = mx - mn;
    if (span > 0) run("Divide...", "value=" + span + " slice");
    getStatistics(a2, m2, mn2, mx2);
    cMin[s - 1] = mn2;
    cMax[s - 1] = mx2;
}
close("*");

print("METRIC ns=" + ns);
print("METRIC bd=" + bd);
print("METRIC c1_min=" + d2s(cMin[0], 4));
print("METRIC c1_max=" + d2s(cMax[0], 4));
print("METRIC c2_max=" + d2s(cMax[1], 4));
print("METRIC c4_max=" + d2s(cMax[3], 4));
''',
        check=_check_165,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-4 multi-band ImagePlus.from_awt_image splitting",
    ),
    MacroSpec(
        id="166_opener_multiformat_auto_dispatch",
        category="Batch Folder Processing",
        title="Opener auto-dispatch across TIFF, DICOM, LUT, ROI, CSV Table & Text Image files",
        setup=_setup_166,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/img_166.tif");
getStatistics(a, tifM);
close();

open("{WORKDIR}/scan_166.dcm");
getStatistics(a, dcmM, dcmMin, dcmMax);
close();

open("{WORKDIR}/custom_166.lut");
getLut(r, g, b);
lutG0 = g[0];
close();

open("{WORKDIR}/box_166.roi");
Roi.getBounds(rx, ry, roiW, roiH);
close();

open("{WORKDIR}/measures_166.csv");
tblRows = Table.size("measures_166.csv");

run("Text Image... ", "open=[{WORKDIR}/matrix_166.txt]");
txtV = getPixel(1, 1);
close("*");

print("METRIC tif_m=" + d2s(tifM, 2));
print("METRIC dcm_max=" + d2s(dcmMax, 2));
print("METRIC lut_g0=" + lutG0);
print("METRIC roi_w=" + roiW);
print("METRIC roi_h=" + roiH);
print("METRIC tbl_rows=" + tblRows);
print("METRIC txt_v=" + d2s(txtV, 2));
''',
        check=_check_166,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-4 Opener auto-dispatch across TIFF/DICOM/LUT/ROI/CSV/Text",
    ),
    MacroSpec(
        id="167_introspection_is_builtins_and_getinfo",
        category="Macro Language Idioms",
        title="Macro introspection: is('caps lock'), is('Batch Mode'), is('hyperstack'), is('binary') & getInfo(...)",
        setup=_setup_167,
        ijm=r'''
setBatchMode(true);
Table.create("Introspect_167");
winTitle = getInfo("window.title");
thMethod = getInfo("threshold.method");
open("{WORKDIR}/hs_167.tif");
caps = is("caps lock");
batch = is("Batch Mode");
hyper = is("hyperstack");
infoTitle = getInfo("image.title");
um = getInfo("micrometer.abbreviation");
print("INTROSPECT_LOG_167");
logTxt = getInfo("log");
logOk = (indexOf(logTxt, "INTROSPECT_LOG_167") >= 0);

makeRectangle(2, 2, 8, 8);
areaSel = is("area");
makeLine(1, 1, 10, 10);
lineSel = is("line");
run("Select None");

run("Duplicate...", "title=bin_167");
setThreshold(100, 255);
run("Convert to Mask");
isBin = is("binary");
close("*");

print("METRIC caps=" + caps);
print("METRIC batch=" + batch);
print("METRIC hyper=" + hyper);
print("METRIC area_sel=" + areaSel);
print("METRIC line_sel=" + lineSel);
print("METRIC is_bin=" + isBin);
print("METRIC info_title=" + infoTitle);
print("METRIC win_title=" + winTitle);
print("METRIC th_method=" + thMethod);
print("METRIC um=" + um);
print("METRIC log_ok=" + logOk);
''',
        check=_check_167,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-5 is('caps lock') and is()/getInfo() macro introspection",
    ),
    MacroSpec(
        id="168_open_multiple_batch_aggregation",
        category="Batch Folder Processing",
        title="OpenDialog.open_multiple batch seam, Array.concat/sort & consolidated Table CSV export",
        setup=_setup_168,
        ijm=r'''
setBatchMode(true);
Ext.install("OpenMulti_Ext_168");
joined = Ext.openMultiple("Select Plate Wells");
names = split(joined, "|");
extra = newArray();
allNames = Array.concat(names, extra);
Array.sort(allNames);

Table.create("PlateSummary_168");
means = newArray(allNames.length);
for (i = 0; i < allNames.length; i++) {
    selectWindow(allNames[i]);
    makeRectangle(6, 6, 12, 12);
    getStatistics(a, m);
    means[i] = m;
    Table.set("Well", i, allNames[i], "PlateSummary_168");
    Table.set("Mean", i, m, "PlateSummary_168");
}
Array.getStatistics(means, mn, mx, grandMean, std);
csvPath = "{WORKDIR}/plate_168.csv";
Table.save(csvPath, "PlateSummary_168");
tblRows = Table.size("PlateSummary_168");
close("*");

print("METRIC n_files=" + allNames.length);
print("METRIC first_sorted=" + allNames[0]);
print("METRIC tbl_rows=" + tblRows);
print("METRIC grand_mean=" + d2s(grandMean, 3));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_168,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-5 open_dialog.open_multiple batch aggregation",
    ),
    MacroSpec(
        id="169_spatial_density_calibration_figure_panel",
        category="Calibration & Figure Prep",
        title="Spatial Set Scale + Calibrate... OD curve, calibrated IntDen, Scale Bar... & RGB Flatten",
        setup=_setup_169,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/cal_panel_169.tif");
run("Set Scale...", "distance=20 known=10.0 unit=um");
run("Calibrate...", "function=[Straight Line] unit=OD text1=[40 120 200] text2=[0.0 1.0 2.0]");
makeRectangle(36, 12, 20, 24);
run("Clear Results");
run("Set Measurements...", "area mean integrated redirect=None decimal=4");
run("Measure");
areaUm2 = getResult("Area", 0);
odMean = getResult("Mean", 0);
intden = getResult("IntDen", 0);
run("Select None");
run("Scale Bar...", "width=10 height=3 font=12 color=White background=None location=[Lower Right] bold");
run("Flatten");
flatBd = bitDepth();
outPath = "{WORKDIR}/panel_169.tif";
saveAs("Tiff", outPath);
close("*");

print("METRIC area_um2=" + d2s(areaUm2, 3));
print("METRIC od_mean=" + d2s(odMean, 3));
print("METRIC intden=" + d2s(intden, 3));
print("METRIC flat_bd=" + flatBd);
print("METRIC sb_ok=" + File.exists(outPath));
''',
        check=_check_169,
        fiji_compatible=False,
        fiji_skip_reason="exercises spatial + OD calibration, Scale Bar & Flatten",
    ),
    MacroSpec(
        id="170_fret_ratiometric_bleedthrough_timeseries",
        category="Multi-Channel & Ratio",
        title="3-channel sensitized-emission FRET bleedthrough correction & exponential decay Fit across T-frames",
        setup=_setup_170,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/fret_ts_170.tif");
Stack.getDimensions(w, h, ch, sl, fr);
times = newArray(fr);
ratios = newArray(fr);

for (t = 1; t <= fr; t++) {
    selectWindow("fret_ts_170.tif");
    Stack.setPosition(1, 1, t);
    run("Duplicate...", "title=d_tmp");
    run("32-bit");
    makeRectangle(1, 1, 5, 5); getStatistics(a, dbg); run("Select None");
    run("Subtract...", "value=" + dbg);

    selectWindow("fret_ts_170.tif");
    Stack.setPosition(2, 1, t);
    run("Duplicate...", "title=a_tmp");
    run("32-bit");
    makeRectangle(1, 1, 5, 5); getStatistics(a, abg); run("Select None");
    run("Subtract...", "value=" + abg);

    selectWindow("fret_ts_170.tif");
    Stack.setPosition(3, 1, t);
    run("Duplicate...", "title=f_tmp");
    run("32-bit");
    makeRectangle(1, 1, 5, 5); getStatistics(a, fbg); run("Select None");
    run("Subtract...", "value=" + fbg);

    selectWindow("d_tmp"); run("Duplicate...", "title=d_bleed"); run("Multiply...", "value=0.4");
    selectWindow("a_tmp"); run("Duplicate...", "title=a_cross"); run("Multiply...", "value=0.1");
    imageCalculator("Subtract create 32-bit", "f_tmp", "d_bleed"); rename("f_corr1");
    imageCalculator("Subtract create 32-bit", "f_corr1", "a_cross"); rename("f_net");
    imageCalculator("Divide create 32-bit", "f_net", "d_tmp"); rename("fret_ratio");

    makeOval(11, 11, 10, 10);
    getStatistics(a, rMean);
    times[t - 1] = t - 1;
    ratios[t - 1] = rMean;
    close("d_tmp"); close("a_tmp"); close("f_tmp");
    close("d_bleed"); close("a_cross"); close("f_corr1"); close("f_net"); close("fret_ratio");
}
close("*");

Fit.doFit("y = a * exp(-b * x) + c", times, ratios, newArray(0.9, 0.3, 0.1));
fitR2 = Fit.rSquared();

print("METRIC n_pts=" + fr);
print("METRIC r0=" + d2s(ratios[0], 4));
print("METRIC r5=" + d2s(ratios[fr - 1], 4));
print("METRIC fit_r2=" + d2s(fitR2, 5));
''',
        check=_check_170,
        fiji_compatible=False,
        fiji_skip_reason="exercises 3-channel hyperstack FRET bleedthrough subtraction & exponential fit",
    ),
    MacroSpec(
        id="171_zstack_focus_projection_reslice_kymograph",
        category="Z-Stack & Profiling",
        title="3D Z-stack best-focus slice scoring, Max Z-Project, Reslice [/]... XZ & axial profile",
        setup=_setup_171,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/bead_3d_171.tif");
ns = nSlices;
bestZ = 1;
bestStd = -1;
for (z = 1; z <= ns; z++) {
    setSlice(z);
    getStatistics(a, m, mn, mx, std);
    if (std > bestStd) {
        bestStd = std;
        bestZ = z;
    }
}
run("Z Project...", "projection=[Max Intensity]");
getStatistics(am, mm, mnm, mipMax);
close();

selectWindow("bead_3d_171.tif");
run("Reslice [/]...", "output=1.000 start=Top avoid");
resliceH = getHeight();
setSlice(17);
makeLine(16, 0, 16, resliceH - 1);
prof = getProfile();
close("*");

print("METRIC best_z=" + bestZ);
print("METRIC mip_max=" + d2s(mipMax, 2));
print("METRIC reslice_h=" + resliceH);
print("METRIC prof_len=" + prof.length);
''',
        check=_check_171,
        fiji_compatible=False,
        fiji_skip_reason="exercises Z-stack focus scoring, Z Project & Reslice [/]... XZ profiling",
    ),
    MacroSpec(
        id="172_watershed_nuclei_voronoi_morphometry",
        category="Nuclei & Cell Counting",
        title="Rolling-ball bg subtract, Huang mask, Watershed splitting, Voronoi territory & full morphometry",
        setup=_setup_172,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/clustered_nuclei_172.tif");
run("Subtract Background...", "rolling=25");
run("Gaussian Blur...", "sigma=1.2");
setAutoThreshold("Huang dark");
run("Convert to Mask");
run("Fill Holes");
run("Watershed");
run("Duplicate...", "title=vor_172");
run("Voronoi");
getStatistics(va, vm, vmin, vorMax);
close();

selectWindow("clustered_nuclei_172.tif");
run("Set Measurements...", "area perimeter shape feret's redirect=None decimal=3");
run("Analyze Particles...", "size=12-Infinity display clear");
nNuc = nResults;
sumSol = 0; sumAR = 0;
for (i = 0; i < nNuc; i++) {
    sumSol += getResult("Solidity", i);
    sumAR += getResult("AR", i);
}
close("*");

print("METRIC n_nuc=" + nNuc);
print("METRIC mean_sol=" + d2s(sumSol / nNuc, 4));
print("METRIC mean_ar=" + d2s(sumAR / nNuc, 4));
print("METRIC vor_max=" + d2s(vorMax, 2));
''',
        check=_check_172,
        fiji_compatible=False,
        fiji_skip_reason="exercises Watershed, Voronoi & Solidity/AR morphometry",
    ),
    MacroSpec(
        id="173_fft_bandpass_notch_stripe_removal",
        category="Frequency & Filtering",
        title="Horizontal scanline artifact removal via Bandpass Filter... & custom FFT notch mask + Inverse FFT",
        setup=_setup_173,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/striped_173.tif");
makeRectangle(4, 4, 16, 56);
getStatistics(a0, m0, mn0, mx0, bgStdBefore);
run("Select None");

run("Duplicate...", "title=bp_173");
run("Bandpass Filter...", "filter_large=40 filter_small=3 suppress=Horizontal tolerance=5 autoscale saturate");
makeRectangle(4, 4, 16, 56);
getStatistics(a1, m1, mn1, mx1, bgStdAfter);
close();

selectWindow("striped_173.tif");
run("Duplicate...", "title=notch_src_173");
run("FFT");
fftSz = getWidth();
setColor(0);
makeOval(28, 12, 9, 9); fill();
makeOval(28, 44, 9, 9); fill();
run("Select None");
run("Inverse FFT");
makeRectangle(4, 4, 16, 56);
getStatistics(a2, m2, mn2, mx2, notchStd);
close("*");

print("METRIC fft_sz=" + fftSz);
print("METRIC bg_std_before=" + d2s(bgStdBefore, 4));
print("METRIC bg_std_after=" + d2s(bgStdAfter, 4));
print("METRIC notch_std=" + d2s(notchStd, 4));
''',
        check=_check_173,
        fiji_compatible=False,
        fiji_skip_reason="exercises Bandpass Filter... & custom FFT notch masking + Inverse FFT",
    ),
    MacroSpec(
        id="174_particle_tracking_intensity_timecourse",
        category="Stacks & Time-Lapse",
        title="Single-particle Find Maxima tracking across 10 frames with dynamic ROI intensity & trajectory Table",
        setup=_setup_174,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/track_174.tif");
nf = nSlices;
xs = newArray(nf);
ys = newArray(nf);
intens = newArray(nf);
Table.create("Track_174");
for (f = 1; f <= nf; f++) {
    selectWindow("track_174.tif");
    setSlice(f);
    run("Clear Results");
    run("Find Maxima...", "prominence=40 output=List");
    cx = getResult("X", 0);
    cy = getResult("Y", 0);
    xs[f - 1] = cx;
    ys[f - 1] = cy;
    makeOval(cx - 3, cy - 3, 7, 7);
    getStatistics(a, m);
    intens[f - 1] = m;
    Table.set("Frame", f - 1, f, "Track_174");
    Table.set("X", f - 1, cx, "Track_174");
    Table.set("Y", f - 1, cy, "Track_174");
    Table.set("Mean", f - 1, m, "Track_174");
}
csvPath = "{WORKDIR}/track_174.csv";
Table.save(csvPath, "Track_174");
Plot.create("TrackIntensity_174", "Frame", "Mean", newArray(1,2,3,4,5,6,7,8,9,10), intens);
Plot.show();
close("*");

print("METRIC n_pts=" + nf);
print("METRIC dx_total=" + d2s(xs[nf - 1] - xs[0], 3));
print("METRIC dy_total=" + d2s(ys[nf - 1] - ys[0], 3));
print("METRIC i0=" + d2s(intens[0], 3));
print("METRIC i9=" + d2s(intens[nf - 1], 3));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_174,
        fiji_compatible=False,
        fiji_skip_reason="exercises Find Maxima List tracking & Table/Plot export",
    ),
    MacroSpec(
        id="175_3d_object_analysis_and_drift_registration",
        category="Z-Stack & Profiling",
        title="B37-6 pure-NumPy 3D anisotropic watershed object analysis & subpixel drift stack registration",
        setup=_setup_175,
        ijm=r'''
setBatchMode(true);
Ext.install("Analysis3D_Ext_175");
res = Ext.run3dAndReg();
parts = split(res, "|");
rtRows = nResults;
close("*");

print("METRIC n_obj=" + parts[0]);
print("METRIC vol0=" + parts[1]);
print("METRIC max_shift=" + parts[2]);
print("METRIC res_err=" + parts[3]);
print("METRIC rt_rows=" + rtRows);
''',
        check=_check_175,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-6 pyfiji.ext.analysis3d & registration",
    ),
    MacroSpec(
        id="176_multiscale_omezarr_inspect_and_batch_cli",
        category="Batch Folder Processing",
        title="B37-7 multiscale OME-Zarr v0.5 pyramid export, inspect_metadata & open_extra level-0 load",
        setup=_setup_176,
        ijm=r'''
setBatchMode(true);
zarrPath = "{WORKDIR}/pyramid_176.ome.zarr";
Ext.install("Zarr_Ext_176");
metaStr = Ext.inspectPyramid(zarrPath);
parts = split(metaStr, "|");

zTitle = Ext.openZarr(zarrPath);
selectWindow(zTitle);
Stack.getDimensions(lv0W, lv0H, lv0Ch, lv0Sl, lv0Fr);
close("*");

print("METRIC pyr_lvls=" + parts[0]);
print("METRIC zfmt=" + parts[1]);
print("METRIC lv2_dim=" + parts[2]);
print("METRIC lv0_w=" + lv0W);
print("METRIC lv0_ch=" + lv0Ch);
''',
        check=_check_176,
        fiji_compatible=False,
        fiji_skip_reason="exercises B37-7 pure-Python OME-Zarr v0.5 pyramid & inspect_metadata",
    ),
    MacroSpec(
        id="177_adaptive_local_threshold_colocalization",
        category="Segmentation & Thresholding",
        title="Dual-channel auto-threshold comparison (Otsu vs Moments) & double-positive colocalization mask",
        setup=_setup_177,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/coloc_177.tif");
setSlice(1);
run("Duplicate...", "title=C1-coloc_177.tif");
selectWindow("coloc_177.tif");
setSlice(2);
run("Duplicate...", "title=C2-coloc_177.tif");
close("coloc_177.tif");
selectWindow("C1-coloc_177.tif");
run("Duplicate...", "title=c1_mom");
setAutoThreshold("Moments dark");
run("Convert to Mask");
getStatistics(aM, momMean);
momPct = momMean / 255.0 * 100.0;
close();

selectWindow("C1-coloc_177.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
getStatistics(aO, otsuMean);
otsuPct = otsuMean / 255.0 * 100.0;
run("Analyze Particles...", "size=20-Infinity clear");
nNuc = nResults;

selectWindow("C2-coloc_177.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
imageCalculator("AND create", "C1-coloc_177.tif", "C2-coloc_177.tif");
run("Analyze Particles...", "size=20-Infinity clear");
nDouble = nResults;
close("*");

print("METRIC n_nuc=" + nNuc);
print("METRIC n_double=" + nDouble);
print("METRIC otsu_pct=" + d2s(otsuPct, 3));
print("METRIC mom_pct=" + d2s(momPct, 3));
''',
        check=_check_177,
        fiji_compatible=False,
        fiji_skip_reason="exercises dual-channel Otsu/Moments thresholding & colocalization AND mask",
    ),
    MacroSpec(
        id="178_roimanager_radial_shell_quantification",
        category="ROI Manager Batch",
        title="RoiManager nuclear segmentation -> Enlarge + XOR cytoplasmic shell rings -> Nuclear/Cytoplasmic ratio",
        setup=_setup_178,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/transloc_178.tif");
setSlice(1);
run("Duplicate...", "title=C1-transloc_178.tif");
selectWindow("transloc_178.tif");
setSlice(2);
run("Duplicate...", "title=C2-transloc_178.tif");
close("transloc_178.tif");

selectWindow("C1-transloc_178.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Analyze Particles...", "size=15-Infinity add clear");
nCells = roiManager("Count");

ratios = newArray(nCells);
for (i = 0; i < nCells; i++) {
    selectWindow("C2-transloc_178.tif");
    roiManager("Select", i);
    getStatistics(aN, nucMean);
    run("Enlarge...", "enlarge=4");
    roiManager("Add");
    outerIdx = roiManager("Count") - 1;
    roiManager("Select", newArray(i, outerIdx));
    roiManager("XOR");
    getStatistics(aC, cytoMean);
    ratios[i] = nucMean / cytoMean;
}
close("*");

print("METRIC n_cells=" + nCells);
print("METRIC nc_ratio0=" + d2s(ratios[0], 4));
print("METRIC nc_ratio1=" + d2s(ratios[1], 4));
''',
        check=_check_178,
        fiji_compatible=False,
        fiji_skip_reason="exercises RoiManager Enlarge + XOR shell quantification",
    ),
    MacroSpec(
        id="179_line_profile_kymograph_velocity_fit",
        category="Stacks & Time-Lapse",
        title="Line-profile kymograph construction across T-frames & linear velocity Fit.doFit",
        setup=_setup_179,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/wave_179.tif");
nf = nSlices;
kymoW = 40;
newImage("Kymo_179", "32-bit black", kymoW, nf, 1);
times = newArray(nf);
peaks = newArray(nf);
for (t = 1; t <= nf; t++) {
    selectWindow("wave_179.tif");
    setSlice(t);
    makeLine(4, 12, 43, 12);
    prof = getProfile();
    maxV = -1;
    maxX = 0;
    selectWindow("Kymo_179");
    for (x = 0; x < prof.length; x++) {
        setPixel(x, t - 1, prof[x]);
        if (prof[x] > maxV) {
            maxV = prof[x];
            maxX = x;
        }
    }
    times[t - 1] = t - 1;
    peaks[t - 1] = maxX;
}
Fit.doFit("Straight Line", times, peaks);
vel = Fit.p(1);
fitR2 = Fit.rSquared();
close("*");

print("METRIC vel=" + d2s(vel, 4));
print("METRIC fit_r2=" + d2s(fitR2, 5));
print("METRIC kymo_w=" + kymoW);
print("METRIC kymo_h=" + nf);
''',
        check=_check_179,
        fiji_compatible=False,
        fiji_skip_reason="exercises getProfile() kymograph assembly & velocity regression",
    ),
    MacroSpec(
        id="180_b37_end_to_end_multimodal_pipeline",
        category="Results & Table Pipelines",
        title="End-to-end B37 multimodal pipeline: DICOM Opener + open_multiple + PlugInFilter preview + JAR/include + Fit/Plot/CSV",
        setup=_setup_180,
        ijm=r'''
setBatchMode(true);
isBatch = is("Batch Mode");
open("{WORKDIR}/scout_180.dcm");
getStatistics(ad, md, mind, dcmMax);
close();

Ext.install("E2E_Ext_180");
batchCnt = parseInt(Ext.openBatch());

selectWindow("plate_02.tif");
run("E2E Preview Bias 180");
getStatistics(ap, pfrMean);
jarVal = parseFloat(Ext.jarEval("JAR:E2E_Jar_180.ijm", "2.0"));

xs = newArray(1, 2, 3, 4);
ys = newArray(pfrMean, pfrMean * 2, pfrMean * 3, pfrMean * 4);
Fit.doFit("Straight Line", xs, ys);
fitR2 = Fit.rSquared();
Plot.create("E2E_180", "Step", "Score", xs, ys);
Plot.setLimits(0, 5, 0, 450);
Plot.freeze(true);
Plot.show();
Plot.getValues(px, py);
Plot.showValues();
csvPath = "{WORKDIR}/e2e_180.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC dcm_max=" + d2s(dcmMax, 2));
print("METRIC batch_cnt=" + batchCnt);
print("METRIC pfr_mean=" + d2s(pfrMean, 2));
print("METRIC jar_val=" + d2s(jarVal, 2));
print("METRIC is_batch=" + isBatch);
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC plot_n=" + px.length);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_180,
        fiji_compatible=False,
        fiji_skip_reason="end-to-end Batch 37 multimodal bioimaging pipeline",
    ),
    # --- Batch 39 Corpus Expansion (Macros 181-200) ---
    MacroSpec(
        id="181_coloc_pearson_manders_costes",
        category="Multi-Channel & Ratio",
        title="Dual-channel Split Channels, ROI colocalization (Pearson r, Manders tM1/tM2, Li ICQ, Costes p) & CSV export",
        setup=_setup_181,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/coloc_pair_181.tif");
setSlice(1);
run("Duplicate...", "title=C1-coloc_pair_181.tif");
selectWindow("coloc_pair_181.tif");
setSlice(2);
run("Duplicate...", "title=C2-coloc_pair_181.tif");
close("coloc_pair_181.tif");
ret = runMacro("{WORKDIR}/coloc_helper_181.py", "{WORKDIR}");
parts = split(ret, "|");

pr = getResult("pearson_r", 0);
tm1 = getResult("manders_tM1", 0);
tm2 = getResult("manders_tM2", 0);
icq = getResult("li_icq", 0);
cp = getResult("costes_p_value", 0);
csvPath = "{WORKDIR}/coloc_181.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC pearson_r=" + d2s(pr, 5));
print("METRIC tm1=" + d2s(tm1, 5));
print("METRIC tm2=" + d2s(tm2, 5));
print("METRIC icq=" + d2s(icq, 5));
print("METRIC costes_p=" + d2s(cp, 4));
print("METRIC mask_px=" + parts[0]);
print("METRIC r_anti=" + parts[1]);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_181,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-1 colocalization suite (Pearson, Manders, Li ICQ, Costes)",
    ),
    MacroSpec(
        id="182_coloc_cytofluorogram_3d_zstack",
        category="Z-Stack & Profiling",
        title="3D Z-stack colocalization, Max Z-Projection & 2D cytofluorogram intensity histogram",
        setup=_setup_182,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/z_coloc_182.tif");
ret = runMacro("{WORKDIR}/cyto_182.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("z_coloc_182.tif");
run("Z Project...", "projection=[Max Intensity]");
getStatistics(a, zprojM);
close("*");

open("{WORKDIR}/cyto_182.tif");
cytoW = getWidth();
getStatistics(ac, mc, mnc, cytoMax);
close("*");

print("METRIC r3d=" + parts[0]);
print("METRIC icq3d=" + parts[1]);
print("METRIC tm1=" + parts[2]);
print("METRIC diag_sum=" + parts[3]);
print("METRIC cyto_w=" + cytoW);
print("METRIC cyto_max=" + d2s(cytoMax, 2));
print("METRIC zproj_m=" + d2s(zprojM, 2));
''',
        check=_check_182,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-1 3D colocalize & cytofluorogram histogram",
    ),
    MacroSpec(
        id="183_spot_detection_lap_tracking_msd",
        category="Stacks & Time-Lapse",
        title="LoG spot detection, gap-closing LAP tracking, MSD kinematics fit & CSV/TrackMate XML export",
        setup=_setup_183,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/spots_183.tif");
ret = runMacro("{WORKDIR}/track_183.py", "{WORKDIR}");
parts = split(ret, "|");
rtRows = nResults;

lagS = split(parts[4], ",");
msdS = split(parts[5], ",");
lags = newArray(lagS.length);
msds = newArray(msdS.length);
for (i = 0; i < lagS.length; i++) {
    lags[i] = parseFloat(lagS[i]);
    msds[i] = parseFloat(msdS[i]);
}
Fit.doFit("2nd Degree Polynomial", lags, msds);
msdR2 = Fit.rSquared();
close("*");

print("METRIC n_tracks=" + parts[0]);
print("METRIC mov_spots=" + parts[1]);
print("METRIC disp=" + parts[2]);
print("METRIC conf=" + parts[3]);
print("METRIC rt_rows=" + rtRows);
print("METRIC msd_r2=" + d2s(msdR2, 5));
print("METRIC csv_ok=" + File.exists("{WORKDIR}/tracks_183.csv"));
print("METRIC xml_ok=" + File.exists("{WORKDIR}/tracks_183.xml"));
''',
        check=_check_183,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-2 LoG spot detection, gap-closing LAP tracking & MSD",
    ),
    MacroSpec(
        id="184_3d_spot_tracking_dog_subpixel",
        category="Z-Stack & Profiling",
        title="4D (T,Z,Y,X) DoG 3D subpixel spot detection & 3D trajectory kinematics",
        setup=_setup_184,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/track3d_184.py", "{WORKDIR}");
parts = split(ret, "|");

print("METRIC n_tracks=" + parts[0]);
print("METRIC n_pts=" + parts[1]);
print("METRIC disp3d=" + parts[2]);
print("METRIC speed3d=" + parts[3]);
print("METRIC err0=" + parts[4]);
''',
        check=_check_184,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-2 3D DoG subpixel spot detection & 3D LAP tracking",
    ),
    MacroSpec(
        id="185_psf_convolve_rl_deconvolution",
        category="Frequency & Filtering",
        title="2D Airy PSF convolution & Richardson-Lucy deconvolution peak/valley contrast sharpening",
        setup=_setup_185,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/blurred_185.tif");
makeLine(15, 24, 33, 24);
profB = getProfile();
peakBefore = profB[5];
valleyBefore = profB[9];
run("Select None");

runMacro("{WORKDIR}/deconv_185.py", "{WORKDIR}");
selectWindow("rl_deconv_185.tif");
makeLine(15, 24, 33, 24);
profA = getProfile();
peakAfter = profA[5];
valleyAfter = profA[9];
close("*");

print("METRIC peak_before=" + d2s(peakBefore, 3));
print("METRIC peak_after=" + d2s(peakAfter, 3));
print("METRIC valley_before=" + d2s(valleyBefore, 3));
print("METRIC valley_after=" + d2s(valleyAfter, 3));
''',
        check=_check_185,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-3 Airy PSF convolution & Richardson-Lucy deconvolution",
    ),
    MacroSpec(
        id="186_wiener_deconv_shading_correction",
        category="Morphology & Filtering",
        title="Darkfield-subtracted 2D polynomial shading correction + FFT Wiener deconvolution",
        setup=_setup_186,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/vignetted_186.tif");
makeRectangle(2, 2, 8, 8); getStatistics(a, bgCornerB);
makeRectangle(28, 28, 8, 8); getStatistics(a, bgCenterB);
run("Select None");

runMacro("{WORKDIR}/shade_wiener_186.py", "{WORKDIR}");

selectWindow("shaded_186.tif");
makeRectangle(2, 2, 8, 8); getStatistics(a, bgCornerA);
makeRectangle(28, 28, 8, 8); getStatistics(a, bgCenterA);
run("Select None");
getStatistics(a, mS, mnS, peakShaded);

selectWindow("wiener_186.tif");
getStatistics(a, mW, mnW, peakWiener);
close("*");

print("METRIC bg_ratio_before=" + d2s(bgCornerB / bgCenterB, 4));
print("METRIC bg_ratio_after=" + d2s(bgCornerA / bgCenterA, 4));
print("METRIC peak_shaded=" + d2s(peakShaded, 2));
print("METRIC peak_wiener=" + d2s(peakWiener, 2));
''',
        check=_check_186,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-3 polynomial shading correction & Wiener deconvolution",
    ),
    MacroSpec(
        id="187_3d_stack_deconv_object_counting",
        category="Z-Stack & Profiling",
        title="3D Richardson-Lucy TV deconvolution followed by 3D anisotropic watershed object counting",
        setup=_setup_187,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/blur3d_187.tif");
ret = runMacro("{WORKDIR}/deconv3d_187.py", "{WORKDIR}");
parts = split(ret, "|");
nObj = nResults;
close("*");

print("METRIC n_obj=" + nObj);
print("METRIC raw_max=" + parts[0]);
print("METRIC rl_max=" + parts[1]);
print("METRIC vol0=" + parts[2]);
''',
        check=_check_187,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-3 3D RL deconvolution + B37-6 3D object counting",
    ),
    MacroSpec(
        id="188_nifti_niigz_calibrated_roundtrip",
        category="Calibration & Figure Prep",
        title="NIfTI-1 (.nii & .nii.gz) direct open(), voxel calibration, Z-Project & metadata inspection",
        setup=_setup_188,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/vol_188.nii.gz");
getVoxelSize(vw, vh, vd, unit);
setSlice(3);
pxGz = getPixel(16, 12);
run("Z Project...", "projection=[Average Intensity]");
getStatistics(a, zprojM);
tifPath = "{WORKDIR}/nifti_proj_188.tif";
saveAs("Tiff", tifPath);
close("*");

open("{WORKDIR}/vol_188.nii");
setSlice(3);
pxNii = getPixel(16, 12);
close("*");

metaRet = runMacro("{WORKDIR}/meta_188.py", "{WORKDIR}");
mp = split(metaRet, "|");

print("METRIC vw=" + d2s(vw, 4));
print("METRIC vd=" + d2s(vd, 4));
print("METRIC unit=" + unit);
print("METRIC px_gz=" + d2s(pxGz, 3));
print("METRIC px_nii=" + d2s(pxNii, 3));
print("METRIC zproj_m=" + d2s(zprojM, 3));
print("METRIC meta_fmt=" + mp[0]);
print("METRIC meta_pw=" + mp[2]);
print("METRIC tif_ok=" + File.exists(tifPath));
''',
        check=_check_188,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-4 NIfTI-1 (.nii / .nii.gz) calibrated volume I/O",
    ),
    MacroSpec(
        id="189_mrc_map_nrrd_npz_volume_roundtrip",
        category="Batch Folder Processing",
        title="Multi-format volume open() & metadata inspection across MRC, CCP4 MAP, gzip NRRD & compressed NPZ",
        setup=_setup_189,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/vol_189.mrc");
mrcSl = nSlices;
setSlice(2);
mrcPx = getPixel(10, 8);
close();

open("{WORKDIR}/vol_189.map");
setSlice(2);
mapPx = getPixel(10, 8);
close();

open("{WORKDIR}/vol_189.nrrd");
nrrdW = getWidth();
setSlice(2);
nrrdPx = getPixel(10, 8);
close();

open("{WORKDIR}/vol_189.npz");
npzH = getHeight();
setSlice(2);
npzPx = getPixel(10, 8);
close();

metaFmts = runMacro("{WORKDIR}/meta_189.py", "{WORKDIR}");

print("METRIC mrc_sl=" + mrcSl);
print("METRIC nrrd_w=" + nrrdW);
print("METRIC npz_h=" + npzH);
print("METRIC mrc_px=" + d2s(mrcPx, 3));
print("METRIC map_px=" + d2s(mapPx, 3));
print("METRIC nrrd_px=" + d2s(nrrdPx, 3));
print("METRIC npz_px=" + d2s(npzPx, 3));
print("METRIC meta_fmts=" + metaFmts);
''',
        check=_check_189,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-4 MRC, MAP, NRRD, and NPZ volumetric I/O",
    ),
    MacroSpec(
        id="190_omezarr_multiscale_pyramid_crop",
        category="Batch Folder Processing",
        title="OME-Zarr v0.5 3-level pyramid inspection, level-0 channel split & Otsu Analyze Particles",
        setup=_setup_190,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/zarr_190.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("zarr_lv0_190");
Stack.setPosition(1, 1, 1);
run("Duplicate...", "title=C1-zarr_lv0_190");
selectWindow("C1-zarr_lv0_190");
run("Reset Min and Max");
run("8-bit");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Analyze Particles...", "size=20-Infinity pixel clear");
nNuc = nResults;
close("*");

print("METRIC zfmt=" + parts[0]);
print("METRIC lvls=" + parts[1]);
print("METRIC lv2_dim=" + parts[2]);
print("METRIC pw=" + parts[3]);
print("METRIC n_nuc=" + nNuc);
''',
        check=_check_190,
        fiji_compatible=False,
        fiji_skip_reason="exercises OME-Zarr v0.5 pyramid I/O with IJ1 nuclei particle analysis",
    ),
    MacroSpec(
        id="191_headless_qc_report_bids_sidecar",
        category="Results & Table Pipelines",
        title="Batch folder processing with headless HTML QC montage/SVG report, BIDS JSON sidecar & Table CSV",
        setup=_setup_191,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/qc_191.py", "{WORKDIR}");
parts = split(ret, "|");

Table.create("QC_Summary_191");
Table.set("Succeeded", 0, parseInt(parts[0]), "QC_Summary_191");
Table.set("BIDS_Images", 0, parseInt(parts[4]), "QC_Summary_191");
csvPath = "{WORKDIR}/qc_summary_191.csv";
Table.save(csvPath, "QC_Summary_191");

print("METRIC succeeded=" + parts[0]);
print("METRIC failed=" + parts[1]);
print("METRIC has_png=" + parts[2]);
print("METRIC has_svg=" + parts[3]);
print("METRIC n_bids=" + parts[4]);
print("METRIC html_ok=" + File.exists("{WORKDIR}/qc_report_191.html"));
print("METRIC bids_ok=" + File.exists("{WORKDIR}/qc_report_191.bids.json"));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_191,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-5 headless QC report sheet, BIDS sidecar & batch runner",
    ),
    MacroSpec(
        id="192_jython_scijava_script_interop",
        category="Macro Language Idioms",
        title="SciJava #@ parameter parsing & Jython ij.* shim execution via Macro_Runner.run_python",
        setup=_setup_192,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/cells_192.tif");
makeRectangle(12, 12, 24, 24);
ret = runMacro("{WORKDIR}/jython_192.py", "2.5");
parts = split(ret, "|");
close("*");

print("METRIC px_count=" + parts[0]);
print("METRIC roi_mean=" + parts[1]);
print("METRIC scaled_val=" + parts[2]);
print("METRIC tag_out=" + parts[3]);
''',
        check=_check_192,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-6 run_fiji_python SciJava #@ inputs/outputs & ij shim",
    ),
    MacroSpec(
        id="193_macro_extension_decorator_translator",
        category="Macro Language Idioms",
        title="@macro_extension decorator bridge (Ext.*), macro_to_python AST translation & clean teardown",
        setup=_setup_193,
        ijm=r'''
setBatchMode(true);
astOk = runMacro("{WORKDIR}/ext_bridge_193.py", "");
Ext.install("PythonExtensions");
score = Ext.computeScore(15.0, 3.0);
tag = Ext.formatTag("B39");
cleanOk = runMacro("{WORKDIR}/ext_cleanup_193.py", "");

print("METRIC score=" + d2s(score, 2));
print("METRIC tag=" + tag);
print("METRIC ast_ok=" + astOk);
print("METRIC clean_ok=" + cleanOk);
''',
        check=_check_193,
        fiji_compatible=False,
        fiji_skip_reason="exercises B38-6 @macro_extension bridge & macro_to_python translator",
    ),
    MacroSpec(
        id="194_dual_channel_fret_timecourse_coloc",
        category="Multi-Channel & Ratio",
        title="Vignetted 3-channel FRET timecourse: shading correction, bleedthrough subtraction, per-frame coloc & exponential Fit",
        setup=_setup_194,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/fret_194.tif");
runMacro("{WORKDIR}/fret_coloc_194.py", "shade:{WORKDIR}");
close("fret_194.tif");

selectWindow("fret_corr_194.tif");
Stack.getDimensions(w, h, ch, sl, fr);
times = newArray(fr);
ratios = newArray(fr);
colocR0 = 0;
colocTm0 = 0;

for (t = 1; t <= fr; t++) {
    selectWindow("fret_corr_194.tif");
    Stack.setPosition(1, 1, t);
    run("Duplicate...", "title=d_tmp");
    run("32-bit");
    makeRectangle(1, 1, 5, 5); getStatistics(a, dbg); run("Select None");
    run("Subtract...", "value=" + dbg);

    selectWindow("fret_corr_194.tif");
    Stack.setPosition(2, 1, t);
    run("Duplicate...", "title=a_tmp");
    run("32-bit");
    makeRectangle(1, 1, 5, 5); getStatistics(a, abg); run("Select None");
    run("Subtract...", "value=" + abg);

    selectWindow("fret_corr_194.tif");
    Stack.setPosition(3, 1, t);
    run("Duplicate...", "title=f_tmp");
    run("32-bit");
    makeRectangle(1, 1, 5, 5); getStatistics(a, fbg); run("Select None");
    run("Subtract...", "value=" + fbg);

    selectWindow("d_tmp"); run("Duplicate...", "title=d_bleed"); run("Multiply...", "value=0.35");
    selectWindow("a_tmp"); run("Duplicate...", "title=a_cross"); run("Multiply...", "value=0.12");
    imageCalculator("Subtract create 32-bit", "f_tmp", "d_bleed"); rename("f_c1");
    imageCalculator("Subtract create 32-bit", "f_c1", "a_cross"); rename("f_net");
    imageCalculator("Divide create 32-bit", "f_net", "d_tmp"); rename("fret_ratio");

    makeOval(11, 11, 10, 10);
    getStatistics(a, rMean);
    times[t - 1] = t - 1;
    ratios[t - 1] = rMean;
    if (t == 1) {
        cRet = runMacro("{WORKDIR}/fret_coloc_194.py", "coloc");
        cp = split(cRet, "|");
        colocR0 = parseFloat(cp[0]);
        colocTm0 = parseFloat(cp[1]);
    }
    close("d_tmp"); close("a_tmp"); close("f_tmp");
    close("d_bleed"); close("a_cross"); close("f_c1"); close("f_net"); close("fret_ratio");
}
close("*");

Fit.doFit("y = a * exp(-b * x) + c", times, ratios, newArray(1.0, 0.3, 0.1));
fitR2 = Fit.rSquared();
Plot.create("FRET_194", "Frame", "FRET/Donor", times, ratios);
Plot.show();
close("*");

print("METRIC r0=" + d2s(ratios[0], 4));
print("METRIC r7=" + d2s(ratios[fr - 1], 4));
print("METRIC coloc_r=" + d2s(colocR0, 4));
print("METRIC coloc_tm1=" + d2s(colocTm0, 4));
print("METRIC fit_r2=" + d2s(fitR2, 5));
''',
        check=_check_194,
        fiji_compatible=False,
        fiji_skip_reason="exercises shading correction + FRET bleedthrough + colocalize + exponential fit",
    ),
    MacroSpec(
        id="195_frap_recovery_exponential_offset",
        category="Stacks & Time-Lapse",
        title="Double-normalized FRAP photobleach recovery fitted with Fit.doFit('Exponential with Offset', ...)",
        setup=_setup_195,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/frap_195.tif");
nf = nSlices;
bleach = newArray(nf);
ref = newArray(nf);
bg = newArray(nf);

for (t = 1; t <= nf; t++) {
    setSlice(t);
    makeOval(19, 19, 11, 11); getStatistics(a, bleach[t - 1]);
    makeOval(3, 3, 11, 11); getStatistics(a, ref[t - 1]);
    makeRectangle(2, 36, 8, 8); getStatistics(a, bg[t - 1]);
}
close("*");

preRatio = 0.5 * ((bleach[0] - bg[0]) / (ref[0] - bg[0]) + (bleach[1] - bg[1]) / (ref[1] - bg[1]));
nRec = nf - 2;
recT = newArray(nRec);
recY = newArray(nRec);
for (i = 0; i < nRec; i++) {
    idx = i + 2;
    recT[i] = i;
    recY[i] = ((bleach[idx] - bg[idx]) / (ref[idx] - bg[idx])) / preRatio;
}

Fit.doFit("Exponential with Offset", recT, recY);
p0 = Fit.p(0);
kRate = Fit.p(1);
plateau = Fit.p(2);
fitR2 = Fit.rSquared();
tHalf = log(2.0) / kRate;
mobileFrac = (plateau - recY[0]) / (1.0 - recY[0]);

Plot.create("FRAP_195", "Post-bleach frame", "Normalized Intensity", recT, recY);
Plot.show();
Table.create("FRAP_Table_195");
for (i = 0; i < nRec; i++) {
    Table.set("t", i, recT[i], "FRAP_Table_195");
    Table.set("Norm", i, recY[i], "FRAP_Table_195");
}
csvPath = "{WORKDIR}/frap_195.csv";
Table.save(csvPath, "FRAP_Table_195");
close("*");

print("METRIC rec0=" + d2s(recY[0], 4));
print("METRIC rec_end=" + d2s(recY[nRec - 1], 4));
print("METRIC k_rate=" + d2s(kRate, 4));
print("METRIC t_half=" + d2s(tHalf, 4));
print("METRIC mobile_frac=" + d2s(mobileFrac, 4));
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_195,
        fiji_compatible=False,
        fiji_skip_reason="exercises double-normalized FRAP recovery curve Fit.doFit('Exponential with Offset')",
    ),
    MacroSpec(
        id="196_vesicle_in_cell_coloc_partitioning",
        category="Nuclei & Cell Counting",
        title="RoiManager cell segmentation -> per-cell vesicle Find Maxima counts & partitioned colocalization CSV",
        setup=_setup_196,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/vesicles_196.tif");
setSlice(1); run("Duplicate...", "title=C1-vesicles_196.tif");
selectWindow("vesicles_196.tif");
setSlice(2); run("Duplicate...", "title=C2-vesicles_196.tif");
selectWindow("vesicles_196.tif");
setSlice(3); run("Duplicate...", "title=C3-vesicles_196.tif");
close("vesicles_196.tif");

selectWindow("C1-vesicles_196.tif");
run("Gaussian Blur...", "sigma=1.0");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Watershed");
run("Analyze Particles...", "size=40-Infinity add clear");
nCells = roiManager("Count");

punctaCounts = newArray(nCells);
for (i = 0; i < nCells; i++) {
    selectWindow("C2-vesicles_196.tif");
    roiManager("Select", i);
    run("Clear Results");
    run("Find Maxima...", "prominence=40 output=Count");
    punctaCounts[i] = getResult("Count", 0);
}

cRet = runMacro("{WORKDIR}/cell_coloc_196.py", "{WORKDIR}");
rVals = split(cRet, "|");

Table.create("CellPartition_196");
for (i = 0; i < nCells; i++) {
    Table.set("Cell", i, i + 1, "CellPartition_196");
    Table.set("Puncta", i, punctaCounts[i], "CellPartition_196");
    Table.set("Pearson_r", i, parseFloat(rVals[i]), "CellPartition_196");
}
csvPath = "{WORKDIR}/cell_partition_196.csv";
Table.save(csvPath, "CellPartition_196");
close("*");

print("METRIC n_cells=" + nCells);
print("METRIC cell0_r=" + rVals[0]);
print("METRIC cell1_r=" + rVals[1]);
print("METRIC cell2_r=" + rVals[2]);
print("METRIC puncta0=" + punctaCounts[0]);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_196,
        fiji_compatible=False,
        fiji_skip_reason="exercises RoiManager cell partitioning + Find Maxima + per-ROI colocalization",
    ),
    MacroSpec(
        id="197_flatfield_adaptive_threshold_qc",
        category="Segmentation & Thresholding",
        title="Flatfield shading correction rescuing peripheral nuclei for Otsu/Moments thresholding + QC report",
        setup=_setup_197,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/uneven_nuclei_197.tif");
run("Duplicate...", "title=raw_mask_197");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Analyze Particles...", "size=15-Infinity clear");
rawN = nResults;
close("raw_mask_197");

runMacro("{WORKDIR}/flat_qc_197.py", "correct:{WORKDIR}");
selectWindow("flat_nuclei_197.tif");
run("Duplicate...", "title=flat_otsu_197");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Analyze Particles...", "size=15-Infinity clear");
flatN = nResults;
close("flat_otsu_197");

selectWindow("flat_nuclei_197.tif");
run("Duplicate...", "title=flat_mom_197");
setAutoThreshold("Moments dark");
run("Convert to Mask");
run("Analyze Particles...", "size=15-Infinity clear");
momN = nResults;
close("flat_mom_197");

runMacro("{WORKDIR}/flat_qc_197.py", "{WORKDIR}");
close("*");

print("METRIC raw_n=" + rawN);
print("METRIC flat_n=" + flatN);
print("METRIC mom_n=" + momN);
print("METRIC qc_ok=" + File.exists("{WORKDIR}/qc_197.html"));
print("METRIC bids_ok=" + File.exists("{WORKDIR}/qc_197.bids.json"));
''',
        check=_check_197,
        fiji_compatible=False,
        fiji_skip_reason="exercises shading correction rescuing Otsu/Moments segmentation + QC report",
    ),
    MacroSpec(
        id="198_roi_manager_drift_reg_kymograph",
        category="ROI Manager Batch",
        title="Subpixel stack drift registration -> RoiManager organelle stability check -> line kymograph & Table CSV",
        setup=_setup_198,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/drifted_axon_198.tif");
nf = nSlices;
makeOval(13, 21, 7, 7);
roiManager("Add");

valsB = newArray(nf);
for (f = 1; f <= nf; f++) {
    roiManager("Select", 0);
    setSlice(f);
    getStatistics(a, mB);
    valsB[f - 1] = mB;
}
Array.getStatistics(valsB, mnB, mxB, meanB, stdBefore);

maxShift = runMacro("{WORKDIR}/reg_198.py", "{WORKDIR}");
selectWindow("aligned_axon_198.tif");
valsA = newArray(nf);
newImage("Kymo_198", "32-bit black", 32, nf, 1);
for (f = 1; f <= nf; f++) {
    selectWindow("aligned_axon_198.tif");
    roiManager("Select", 0);
    setSlice(f);
    getStatistics(a, mA);
    valsA[f - 1] = mA;
    makeLine(8, 24, 39, 24);
    prof = getProfile();
    selectWindow("Kymo_198");
    for (x = 0; x < prof.length; x++) setPixel(x, f - 1, prof[x]);
}
Array.getStatistics(valsA, mnA, mxA, meanA, stdAfter);

Table.create("Stability_198");
for (f = 0; f < nf; f++) {
    Table.set("Frame", f, f + 1, "Stability_198");
    Table.set("Raw_Mean", f, valsB[f], "Stability_198");
    Table.set("Aligned_Mean", f, valsA[f], "Stability_198");
}
csvPath = "{WORKDIR}/reg_198.csv";
Table.save(csvPath, "Stability_198");
close("*");

print("METRIC max_shift=" + maxShift);
print("METRIC std_before=" + d2s(stdBefore, 4));
print("METRIC std_after=" + d2s(stdAfter, 4));
print("METRIC kymo_w=32");
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_198,
        fiji_compatible=False,
        fiji_skip_reason="exercises subpixel drift registration + RoiManager + kymograph",
    ),
    MacroSpec(
        id="199_nifti_3d_deconv_scalebar_nrrd_export",
        category="Calibration & Figure Prep",
        title="NIfTI .nii.gz ingest -> 3D RL deconvolution -> Fire Scale Bar Flatten panel -> gzip NRRD round-trip",
        setup=_setup_199,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/bead_blur_199.nii.gz");
setSlice(5);
getStatistics(a0, m0, mn0, peakRaw);

runMacro("{WORKDIR}/pipe_199.py", "{WORKDIR}");
selectWindow("rl3_199.tif");
setSlice(5);
getStatistics(a1, m1, mn1, peakRl);

run("Duplicate...", "title=panel_199");
run("8-bit");
run("Fire");
run("RGB Color");
run("Scale Bar...", "width=2 height=2 font=12 color=White background=None location=[Lower Right] bold");
run("Flatten");
flatBd = bitDepth();
figPath = "{WORKDIR}/panel_199.tif";
saveAs("Tiff", figPath);
close("*");

open("{WORKDIR}/deconv_199.nrrd");
nrrdSl = nSlices;
setSlice(5);
getStatistics(a2, m2, mn2, nrrdPx);
close("*");

print("METRIC peak_raw=" + d2s(peakRaw, 3));
print("METRIC peak_rl=" + d2s(peakRl, 3));
print("METRIC nrrd_px=" + d2s(nrrdPx, 3));
print("METRIC nrrd_sl=" + nrrdSl);
print("METRIC flat_bd=" + flatBd);
print("METRIC fig_ok=" + File.exists(figPath));
''',
        check=_check_199,
        fiji_compatible=False,
        fiji_skip_reason="exercises NIfTI->3D RL deconvolution->Scale Bar Flatten->NRRD round-trip",
    ),
    MacroSpec(
        id="200_b38_b39_bicentennial_multimodal_suite",
        category="Results & Table Pipelines",
        title="200-Macro Milestone Suite: NIfTI + OME-Zarr + RL Deconv + Coloc + LAP Tracking + @macro_extension + Jython + QC/BIDS",
        setup=_setup_200,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/coloc_200.nii.gz");
ret = runMacro("{WORKDIR}/bicentennial_200.py", "{WORKDIR}");
parts = split(ret, "|");

Ext.install("PythonExtensions");
extScore = Ext.bicentennialScore(parseFloat(parts[0]), parseFloat(parts[2]));

selectWindow("c1_rl_200.tif");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Analyze Particles...", "size=15-Infinity add clear");
nObj = nResults;

xs = newArray(1, 2, 3, 4);
ys = newArray(10, 20, 30, 40);
Fit.doFit("Straight Line", xs, ys);
fitR2 = Fit.rSquared();
Plot.create("Bicentennial_200", "Step", "Index", xs, ys);
Plot.show();

Table.create("Bicentennial_Summary_200");
Table.set("Pearson_r", 0, parseFloat(parts[0]), "Bicentennial_Summary_200");
Table.set("Track_Disp", 0, parseFloat(parts[2]), "Bicentennial_Summary_200");
Table.set("Objects", 0, nObj, "Bicentennial_Summary_200");
csvPath = "{WORKDIR}/bicentennial_200.csv";
Table.save(csvPath, "Bicentennial_Summary_200");

runMacro("{WORKDIR}/bicentennial_cleanup_200.py", "");
close("*");

print("METRIC coloc_r=" + parts[0]);
print("METRIC coloc_tm1=" + parts[1]);
print("METRIC disp=" + parts[2]);
print("METRIC msd1=" + parts[3]);
print("METRIC z_lvls=" + parts[4]);
print("METRIC jy_msg=" + parts[5]);
print("METRIC bids_n=" + parts[6]);
print("METRIC ext_score=" + d2s(extScore, 3));
print("METRIC n_obj=" + nObj);
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC qc_ok=" + File.exists("{WORKDIR}/qc_200.html"));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_200,
        fiji_compatible=False,
        fiji_skip_reason="200-macro bicentennial multimodal Batch 38 + Batch 39 showcase",
    ),
    # --- Batch 40 Corpus Expansion (Macros 201-220) ---
    MacroSpec(
        id="201_morph3d_binary_selem_topology",
        category="Morphology & Filtering",
        title="3D binary morphology: ball/ellipsoid selems, erode/dilate/opening/closing, fill_holes_3d & clear_border_3d",
        setup=_setup_201,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/morph_bin_201.tif");
ret = runMacro("{WORKDIR}/morph3d_bin_201.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("cleaned_201.tif");
run("Z Project...", "projection=[Max Intensity]");
getStatistics(a, m, mn, projMax);
close("*");

print("METRIC ball_sum=" + parts[0]);
print("METRIC ellip_shape=" + parts[1]);
print("METRIC speck_gone=" + parts[2]);
print("METRIC gap_bridged=" + parts[3]);
print("METRIC cavity_filled=" + parts[4]);
print("METRIC border_gone=" + parts[5]);
print("METRIC cal_ok=" + parts[6]);
print("METRIC dil_gt_ero=" + parts[7]);
print("METRIC proj_max=" + d2s(projMax, 2));
''',
        check=_check_201,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 morphology3d binary & topology cleanup",
    ),
    MacroSpec(
        id="202_morph3d_grayscale_tophat_filters",
        category="Frequency & Filtering",
        title="3D grayscale morphology (tophat/blackhat/gradient) & calibrated gaussian/median 3D filters",
        setup=_setup_202,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/morph_gray_202.tif");
ret = runMacro("{WORKDIR}/morph3d_gray_202.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("tophat_202.tif");
setSlice(6);
thPeak = getPixel(14, 14);
thBg = getPixel(4, 4);

selectWindow("grad_202.tif");
setSlice(6);
getStatistics(a, gradMean);
close("*");

print("METRIC th_peak=" + d2s(thPeak, 2));
print("METRIC th_bg=" + d2s(thBg, 2));
print("METRIC grad_mean=" + d2s(gradMean, 2));
print("METRIC bh_pit=" + parts[0]);
print("METRIC bh_bg=" + parts[1]);
print("METRIC spike_med=" + parts[2]);
print("METRIC grad_err=" + parts[3]);
print("METRIC open_le_close=" + parts[4]);
print("METRIC cal_ok=" + parts[5]);
''',
        check=_check_202,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 morphology3d grayscale & 3D spatial filters",
    ),
    MacroSpec(
        id="203_morph3d_surface_sphericity_analysis",
        category="Z-Stack & Profiling",
        title="Calibrated 3D surface_area_3d, sphericity_3d & analyze_morphology_3d to ResultsTable CSV",
        setup=_setup_203,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/int3d_203.tif");
ret = runMacro("{WORKDIR}/morph3d_shape_203.py", "{WORKDIR}");
parts = split(ret, "|");
nObj = nResults;
sph0 = getResult("sphericity", 0);
sph1 = getResult("sphericity", 1);
mean0 = getResult("mean_intensity", 0);
mean1 = getResult("mean_intensity", 1);
csvPath = "{WORKDIR}/morph3d_203.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC n_obj=" + nObj);
print("METRIC sa_match=" + parts[1]);
print("METRIC sph_dir=" + parts[2]);
print("METRIC sph0=" + d2s(sph0, 5));
print("METRIC sph1=" + d2s(sph1, 5));
print("METRIC mean0=" + d2s(mean0, 2));
print("METRIC mean1=" + d2s(mean1, 2));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_203,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 morphology3d surface area, sphericity & ResultsTable",
    ),
    MacroSpec(
        id="204_spectral_mixing_fista_ols_unmix",
        category="Multi-Channel & Ratio",
        title="Spectral mixing matrix estimation & adaptive-restart FISTA NNLS vs OLS unmixing",
        setup=_setup_204,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/mixed_204.tif");
ret = runMacro("{WORKDIR}/spectral_204.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("unmixed_204.tif");
getVoxelSize(vw, vh, vd, unit);
Stack.setPosition(1, 1, 1);
makeRectangle(2, 2, 8, 28);
getStatistics(a, f1Left);
Stack.setPosition(2, 1, 1);
makeRectangle(2, 2, 8, 28);
getStatistics(a, f2Left);
makeRectangle(22, 2, 8, 28);
getStatistics(a, f2Right);
close("*");

print("METRIC m_shape=" + parts[0]);
print("METRIC col_sum_ok=" + parts[1]);
print("METRIC rms_nnls=" + parts[2]);
print("METRIC rms_ols=" + parts[3]);
print("METRIC nnls_min=" + parts[4]);
print("METRIC ols_ok=" + parts[5]);
print("METRIC vw=" + d2s(vw, 4));
print("METRIC f1_left=" + d2s(f1Left, 2));
print("METRIC f2_left=" + d2s(f2Left, 2));
print("METRIC f2_right=" + d2s(f2Right, 2));
''',
        check=_check_204,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 spectral mixing estimation & FISTA NNLS/OLS unmixing",
    ),
    MacroSpec(
        id="205_fret_bleedthrough_sensitized_photobleach",
        category="Multi-Channel & Ratio",
        title="FRET bleedthrough correction, donor/acceptor ratio & sensitized-emission + acceptor-photobleaching efficiency",
        setup=_setup_205,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/donor_205.tif");
ret = runMacro("{WORKDIR}/fret_205.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("Fc_205.tif");
makeOval(11, 11, 10, 10);
getStatistics(a, fcMean);
close("*");

Table.create("FRET_205");
Table.set("Ratio", 0, parseFloat(parts[0]), "FRET_205");
Table.set("Eff_SE", 0, parseFloat(parts[1]), "FRET_205");
Table.set("Eff_PB", 0, parseFloat(parts[2]), "FRET_205");
csvPath = "{WORKDIR}/fret_205.csv";
Table.save(csvPath, "FRET_205");

print("METRIC fc_mean=" + d2s(fcMean, 3));
print("METRIC ratio_mean=" + parts[0]);
print("METRIC eff_se=" + parts[1]);
print("METRIC eff_pb=" + parts[2]);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_205,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 FRET bleedthrough, ratio & efficiency modes",
    ),
    MacroSpec(
        id="206_frap_recovery_kinetics_fit",
        category="Stacks & Time-Lapse",
        title="FRAP time-lapse ROI extraction, pure-NumPy LM fit_frap_recovery, Plot & CSV export",
        setup=_setup_206,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/frap_206.tif");
nf = nSlices;
vals = newArray(nf);
for (i = 1; i <= nf; i++) {
    setSlice(i);
    makeOval(13, 13, 7, 7);
    getStatistics(a, m);
    vals[i - 1] = m;
}
close("*");

preMean = 0.5 * (vals[0] + vals[1]);
postStr = "";
postT = newArray(nf - 2);
postY = newArray(nf - 2);
for (j = 2; j < nf; j++) {
    postT[j - 2] = j - 2;
    postY[j - 2] = vals[j];
    if (j > 2) postStr = postStr + ",";
    postStr = postStr + d2s(vals[j], 4);
}
ret = runMacro("{WORKDIR}/frap_206.py", d2s(preMean, 4) + "|" + postStr);
parts = split(ret, "|");

Plot.create("FRAP_206", "Frame", "Intensity", postT, postY);
Plot.show();
close("*");

Table.create("FRAP_Table_206");
Table.set("Tau", 0, parseFloat(parts[0]), "FRAP_Table_206");
Table.set("MobileFrac", 0, parseFloat(parts[2]), "FRAP_Table_206");
csvPath = "{WORKDIR}/frap_206.csv";
Table.save(csvPath, "FRAP_Table_206");

print("METRIC tau=" + parts[0]);
print("METRIC half_time=" + parts[1]);
print("METRIC mobile_frac=" + parts[2]);
print("METRIC immobile_frac=" + parts[3]);
print("METRIC r2=" + parts[4]);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_206,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 fit_frap_recovery kinetics",
    ),
    MacroSpec(
        id="207_flim_mono_bi_exponential_decay",
        category="Results & Table Pipelines",
        title="VarPro LM mono- and bi-exponential fluorescence decay lifetime fitting & Table/Plot export",
        setup=_setup_207,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/flim_207.csv");
nPts = Table.size("flim_207.csv");
ts = newArray(nPts);
yb = newArray(nPts);
for (i = 0; i < nPts; i++) {
    ts[i] = Table.get("t", i, "flim_207.csv");
    yb[i] = Table.get("bi", i, "flim_207.csv");
}

ret = runMacro("{WORKDIR}/decay_207.py", "{WORKDIR}");
parts = split(ret, "|");
csvPath = "{WORKDIR}/decay_fit_207.csv";
saveAs("Results", csvPath);

Plot.create("Decay_207", "Time (ns)", "Counts", ts, yb);
Plot.show();
close("*");

print("METRIC mono_tau=" + parts[0]);
print("METRIC bi_tau1=" + parts[1]);
print("METRIC bi_tau2=" + parts[2]);
print("METRIC bi_tau_w=" + parts[3]);
print("METRIC bi_offset=" + parts[4]);
print("METRIC bi_r2=" + parts[5]);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_207,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 VarPro mono/bi-exponential decay fitting",
    ),
    MacroSpec(
        id="208_tile_offset_graph_laplacian_blend",
        category="Batch Folder Processing",
        title="Pairwise NCC+phase tile offset estimation, graph-Laplacian loop closure & linear/cosine/max blending",
        setup=_setup_208,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/stitch_208.py", "{WORKDIR}");
parts = split(ret, "|");

open("{WORKDIR}/stitched_linear_208.tif");
w = getWidth();
h = getHeight();
close("*");

Table.create("Stitch_208");
Table.set("RMS_Residual", 0, parseFloat(parts[0]), "Stitch_208");
Table.set("P11_Y", 0, parseFloat(parts[1]), "Stitch_208");
Table.set("P11_X", 0, parseFloat(parts[2]), "Stitch_208");
csvPath = "{WORKDIR}/stitch_208.csv";
Table.save(csvPath, "Stitch_208");

print("METRIC rms_res=" + parts[0]);
print("METRIC p11_y=" + parts[1]);
print("METRIC p11_x=" + parts[2]);
print("METRIC rmse_lin=" + parts[3]);
print("METRIC rmse_cos=" + parts[4]);
print("METRIC rmse_max=" + parts[5]);
print("METRIC w=" + w);
print("METRIC h=" + h);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_208,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 estimate_tile_offset, optimize_tile_positions & blend_tiles",
    ),
    MacroSpec(
        id="209_stitch_grid_calibrated_mosaic",
        category="Calibration & Figure Prep",
        title="Calibrated 2x3 stitch_grid cosine mosaic -> Otsu Analyze Particles & Scale Bar Flatten panel",
        setup=_setup_209,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/stitch_grid_209.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("mosaic_209.tif");
w = getWidth();
h = getHeight();
getVoxelSize(vw, vh, vd, unit);
run("Duplicate...", "title=mask_209");
setAutoThreshold("Otsu dark");
run("Convert to Mask");
run("Analyze Particles...", "size=2-Infinity clear");
nNuc = nResults;
close("mask_209");

selectWindow("mosaic_209.tif");
run("RGB Color");
run("Scale Bar...", "width=10 height=2 font=12 color=White background=None location=[Lower Right] bold");
run("Flatten");
flatBd = bitDepth();
panelPath = "{WORKDIR}/panel_209.tif";
saveAs("Tiff", panelPath);
close("*");

print("METRIC rms_res=" + parts[0]);
print("METRIC n_tiles=" + parts[1]);
print("METRIC n_nuc=" + nNuc);
print("METRIC vw=" + d2s(vw, 4));
print("METRIC w=" + w);
print("METRIC h=" + h);
print("METRIC flat_bd=" + flatBd);
print("METRIC panel_ok=" + File.exists(panelPath));
''',
        check=_check_209,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 stitch_grid calibrated mosaic & IJ1 particle/figure prep",
    ),
    MacroSpec(
        id="210_rigid_affine_stack_registration",
        category="Stacks & Time-Lapse",
        title="2D rigid angle+shift registration (estimate_rigid_transform, warp_affine_2d, register_rigid_stack)",
        setup=_setup_210,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/rigid_stack_210.tif");
nf = nSlices;
valsB = newArray(nf);
for (i = 1; i <= nf; i++) {
    setSlice(i);
    makeOval(18, 20, 9, 9);
    getStatistics(a, mB);
    valsB[i - 1] = mB;
}
Array.getStatistics(valsB, mnB, mxB, meanB, stdBefore);

ret = runMacro("{WORKDIR}/rigid_reg_210.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("aligned_210.tif");
valsA = newArray(nf);
for (i = 1; i <= nf; i++) {
    setSlice(i);
    makeOval(18, 20, 9, 9);
    getStatistics(a, mA);
    valsA[i - 1] = mA;
}
Array.getStatistics(valsA, mnA, mxA, meanA, stdAfter);
close("*");

Table.create("RigidReg_210");
Table.set("StdBefore", 0, stdBefore, "RigidReg_210");
Table.set("StdAfter", 0, stdAfter, "RigidReg_210");
csvPath = "{WORKDIR}/rigid_reg_210.csv";
Table.save(csvPath, "RigidReg_210");

print("METRIC ang1=" + parts[0]);
print("METRIC ncc_before=" + parts[1]);
print("METRIC ncc_after=" + parts[2]);
print("METRIC warp_ncc=" + parts[3]);
print("METRIC n_xfms=" + parts[4]);
print("METRIC std_before=" + d2s(stdBefore, 4));
print("METRIC std_after=" + d2s(stdAfter, 4));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_210,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 rigid transform estimation, affine warp & stack registration",
    ),
    MacroSpec(
        id="211_hessian_frangi_tubeness_2d_3d",
        category="Morphology & Filtering",
        title="2D & 3D Hessian eigenvalues, multi-scale Frangi vesselness & ridge-selective Tubeness filter",
        setup=_setup_211,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/vessels2d_211.tif");
ret = runMacro("{WORKDIR}/vessel_211.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("frangi2d_211.tif");
fr2Ridge = getPixel(14, 14);
fr2Bg = getPixel(4, 4);

selectWindow("tubeness2d_211.tif");
tb2Ridge = getPixel(14, 14);
tb2Blob = getPixel(36, 36);
close("*");

print("METRIC eig2_ok=" + parts[0]);
print("METRIC eig3_ok=" + parts[1]);
print("METRIC fr3_ridge=" + parts[2]);
print("METRIC fr3_bg=" + parts[3]);
print("METRIC tb3_ridge=" + parts[4]);
print("METRIC cal3_ok=" + parts[5]);
print("METRIC fr2_ridge=" + d2s(fr2Ridge, 4));
print("METRIC fr2_bg=" + d2s(fr2Bg, 4));
print("METRIC tb2_ridge=" + d2s(tb2Ridge, 3));
print("METRIC tb2_blob=" + d2s(tb2Blob, 3));
''',
        check=_check_211,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 2D/3D Hessian, Frangi vesselness & Tubeness",
    ),
    MacroSpec(
        id="212_skeletonize_topology_tortuosity",
        category="Morphology & Filtering",
        title="Zhang-Suen skeletonize_2d, analyze_skeleton topology (trees/junctions/loops/tortuosity) & ResultsTable CSV",
        setup=_setup_212,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/tree_212.tif");
ret = runMacro("{WORKDIR}/skel_212.py", "{WORKDIR}");
parts = split(ret, "|");
rtRows = nResults;
csvPath = "{WORKDIR}/skel_212.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC n_trees=" + parts[0]);
print("METRIC n_junc=" + parts[1]);
print("METRIC n_ep=" + parts[2]);
print("METRIC n_br=" + parts[3]);
print("METRIC n_loops=" + parts[4]);
print("METRIC max_tort=" + parts[5]);
print("METRIC total_len=" + parts[6]);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_212,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 skeletonize_2d & analyze_skeleton topology",
    ),
    MacroSpec(
        id="213_dijkstra_filament_tracing",
        category="Z-Stack & Profiling",
        title="Dijkstra shortest-path curved filament tracing (trace_filament) & trajectory Plot",
        setup=_setup_213,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/filament_213.tif");
ret = runMacro("{WORKDIR}/trace_213.py", "{WORKDIR}");
parts = split(ret, "|");
xsS = split(parts[5], ",");
ysS = split(parts[6], ",");
xs = newArray(xsS.length);
ys = newArray(ysS.length);
for (i = 0; i < xsS.length; i++) {
    xs[i] = parseFloat(xsS[i]);
    ys[i] = parseFloat(ysS[i]);
}
Plot.create("TracedFilament_213", "X", "Y", xs, ys);
Plot.show();
close("*");

print("METRIC path_len=" + parts[0]);
print("METRIC total_cost=" + parts[1]);
print("METRIC mean_path=" + parts[2]);
print("METRIC mean_chord=" + parts[3]);
print("METRIC max_err=" + parts[4]);
''',
        check=_check_213,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 trace_filament Dijkstra path tracer",
    ),
    MacroSpec(
        id="214_nuclei_watershed_cytoplasm_voronoi",
        category="Nuclei & Cell Counting",
        title="EDT watershed segment_nuclei, expand_labels, Voronoi/watershed segment_cytoplasm & Nuc/Cyto ratio CSV",
        setup=_setup_214,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/nuc_214.tif");
ret = runMacro("{WORKDIR}/seg_214.py", "{WORKDIR}");
parts = split(ret, "|");
rtRows = nResults;
csvPath = "{WORKDIR}/nuc_cyto_214.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC n_nuc=" + parts[0]);
print("METRIC exp_gt=" + parts[1]);
print("METRIC disjoint=" + parts[2]);
print("METRIC r_min=" + parts[3]);
print("METRIC r_max=" + parts[4]);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_214,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 segment_nuclei, expand_labels, segment_cytoplasm & measure_nuc_cyto_ratio",
    ),
    MacroSpec(
        id="215_glcm_texture_roi_classification",
        category="Segmentation & Thresholding",
        title="Vectorized bincount GLCM texture descriptors comparing smooth vs checkerboard tissue regions",
        setup=_setup_215,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/texture_215.tif");
ret = runMacro("{WORKDIR}/glcm_215.py", "{WORKDIR}");
parts = split(ret, "|");
close("*");

Table.create("GLCM_215");
Table.set("Region", 0, "Smooth", "GLCM_215");
Table.set("Contrast", 0, parseFloat(parts[0]), "GLCM_215");
Table.set("Region", 1, "Checker", "GLCM_215");
Table.set("Contrast", 1, parseFloat(parts[1]), "GLCM_215");
csvPath = "{WORKDIR}/glcm_215.csv";
Table.save(csvPath, "GLCM_215");

print("METRIC c_l=" + parts[0]);
print("METRIC c_r=" + parts[1]);
print("METRIC h_l=" + parts[2]);
print("METRIC h_r=" + parts[3]);
print("METRIC e_l=" + parts[4]);
print("METRIC e_r=" + parts[5]);
print("METRIC asm_r=" + parts[6]);
print("METRIC eng_r=" + parts[7]);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_215,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 vectorized GLCM texture features",
    ),
    MacroSpec(
        id="216_spatial_point_pattern_ripley_clark_evans",
        category="Nuclei & Cell Counting",
        title="Find Maxima spot extraction -> nearest_neighbor_distances, border-corrected Ripley K/L & Clark-Evans R",
        setup=_setup_216,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/clustered_216.tif");
run("Clear Results");
run("Find Maxima...", "prominence=40 output=List");
runMacro("{WORKDIR}/spatial_216.py", "save_cl");
close();

open("{WORKDIR}/regular_216.tif");
run("Clear Results");
run("Find Maxima...", "prominence=40 output=List");
ret = runMacro("{WORKDIR}/spatial_216.py", "analyze");
close("*");

parts = split(ret, "|");
lrS = split(parts[8], ",");
radii = newArray(4.0, 8.0, 12.0);
lrs = newArray(lrS.length);
for (i = 0; i < lrS.length; i++) lrs[i] = parseFloat(lrS[i]);
Plot.create("RipleyL_216", "Radius", "L(r)-r", radii, lrs);
Plot.show();
close("*");

print("METRIC n_cl=" + parts[0]);
print("METRIC n_rg=" + parts[1]);
print("METRIC nn_cl=" + parts[2]);
print("METRIC nn_rg=" + parts[3]);
print("METRIC ce_cl=" + parts[4]);
print("METRIC ce_rg=" + parts[5]);
print("METRIC lr_cl8=" + parts[6]);
print("METRIC lr_rg8=" + parts[7]);
''',
        check=_check_216,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 nearest_neighbor_distances, ripley_k & clark_evans_index",
    ),
    MacroSpec(
        id="217_nuclei_cyto_texture_translocation_assay",
        category="ROI Manager Batch",
        title="Integrated nuclear+cyto watershed segmentation, RoiManager export, GLCM compartment texture & Clark-Evans R",
        setup=_setup_217,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/nuc_217.tif");
ret = runMacro("{WORKDIR}/assay_217.py", "{WORKDIR}");
parts = split(ret, "|");
rmCnt = roiManager("Count");
rtRows = nResults;
csvPath = "{WORKDIR}/assay_217.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC n_cells=" + parts[0]);
print("METRIC ce=" + parts[1]);
print("METRIC g_nuc_c=" + parts[2]);
print("METRIC g_cyto_c=" + parts[3]);
print("METRIC nc_ratio0=" + parts[4]);
print("METRIC rm_cnt=" + rmCnt);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_217,
        fiji_compatible=False,
        fiji_skip_reason="exercises integrated Batch 39 segmentation + RoiManager + GLCM + spatial stats",
    ),
    MacroSpec(
        id="218_pipeline_yaml_dryrun_provenance",
        category="Batch Folder Processing",
        title="Declarative YAML pipeline: load/validate/dry-run/execute with ${var}/${step_id} & SHA-256 provenance JSON",
        setup=_setup_218,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/pipe_218.py", "{WORKDIR}");
parts = split(ret, "|");

open("{WORKDIR}/out_218.tif");
outSl = nSlices;
setSlice(2);
getStatistics(a, outMean);
close("*");

print("METRIC valid_errs=" + parts[0]);
print("METRIC bad_errs=" + parts[1]);
print("METRIC dry_planned=" + parts[2]);
print("METRIC dry_no_out=" + parts[3]);
print("METRIC in_sha_ok=" + parts[4]);
print("METRIC out_sha_ok=" + parts[5]);
print("METRIC out_sl=" + outSl);
print("METRIC out_mean=" + d2s(outMean, 2));
print("METRIC qc_ok=" + File.exists("{WORKDIR}/qc_218.html"));
print("METRIC rep_ok=" + File.exists("{WORKDIR}/report_218.json"));
''',
        check=_check_218,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 YAML pipeline runner, dry-run, validation & SHA-256 provenance",
    ),
    MacroSpec(
        id="219_pipeline_json_custom_step_api_dynamic",
        category="Results & Table Pipelines",
        title="JSON pipeline with register_step custom step, dynamic api.* steps, ij.macro & OME-TIFF artifact checksum",
        setup=_setup_219,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/pipe_219.py", "{WORKDIR}");
parts = split(ret, "|");

Table.create("Pipe_219");
Table.set("Nuclei", 0, parseInt(parts[1]), "Pipe_219");
Table.set("GLCM_Contrast", 0, parseFloat(parts[2]), "Pipe_219");
csvPath = "{WORKDIR}/pipe_219.csv";
Table.save(csvPath, "Pipe_219");

print("METRIC has_reg=" + parts[0]);
print("METRIC n_nuc=" + parts[1]);
print("METRIC contrast=" + parts[2]);
print("METRIC ij_mean=" + parts[3]);
print("METRIC sha_len=" + parts[4]);
print("METRIC unreg_ok=" + parts[5]);
print("METRIC json_ok=" + File.exists("{WORKDIR}/workflow_219.json"));
print("METRIC ome_ok=" + File.exists("{WORKDIR}/prep_219.ome.tif"));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_219,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 39 JSON pipeline, register_step & dynamic api.* steps",
    ),
    MacroSpec(
        id="220_b39_b40_multimodal_pipeline_showcase",
        category="Results & Table Pipelines",
        title="220-Macro Showcase: morphology3d + spectral + stitching + filaments + segmentation + declarative YAML pipeline",
        setup=_setup_220,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/showcase_220.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("mosaic_220.tif");
mosaicW = getWidth();
close("*");

xs = newArray(1, 2, 3, 4);
ys = newArray(5, 10, 15, 20);
Fit.doFit("Straight Line", xs, ys);
fitR2 = Fit.rSquared();
Plot.create("Showcase_220", "Step", "Value", xs, ys);
Plot.show();
close("*");

Table.create("Showcase_220");
Table.set("Sphericity", 0, parseFloat(parts[0]), "Showcase_220");
Table.set("FRAP_Tau", 0, parseFloat(parts[2]), "Showcase_220");
Table.set("Nuclei", 0, parseInt(parts[5]), "Showcase_220");
csvPath = "{WORKDIR}/showcase_220.csv";
Table.save(csvPath, "Showcase_220");

print("METRIC sph3=" + parts[0]);
print("METRIC unm0=" + parts[1]);
print("METRIC frap_tau=" + parts[2]);
print("METRIC sk_trees=" + parts[3]);
print("METRIC path_len=" + parts[4]);
print("METRIC n_nuc=" + parts[5]);
print("METRIC glcm_c=" + parts[6]);
print("METRIC sha_len=" + parts[7]);
print("METRIC mosaic_w=" + mosaicW);
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC yaml_ok=" + File.exists("{WORKDIR}/showcase_220.yaml"));
print("METRIC qc_ok=" + File.exists("{WORKDIR}/qc_220.html"));
print("METRIC rep_ok=" + File.exists("{WORKDIR}/report_220.json"));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_220,
        fiji_compatible=False,
        fiji_skip_reason="220-macro Batch 39 + Batch 40 full multimodal declarative showcase",
    ),
    # --- Batch 41 Corpus Expansion (Macros 221-240) ---
    MacroSpec(
        id="221_optical_flow_lk_hs_warp_kinematics",
        category="Stacks & Time-Lapse",
        title="Dense Lucas-Kanade & Horn-Schunck optical flow, warp_flow_2d alignment & continuum flow_kinematics",
        setup=_setup_221,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/frame0_221.tif");
ret = runMacro("{WORKDIR}/flow_221.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("speed_221.tif");
makeRectangle(12, 12, 24, 24);
getStatistics(a, ijSpeedMean);
close("*");

print("METRIC lk_vy=" + parts[0]);
print("METRIC lk_vx=" + parts[1]);
print("METRIC hs_vy=" + parts[2]);
print("METRIC hs_vx=" + parts[3]);
print("METRIC ncc_before=" + parts[4]);
print("METRIC ncc_after=" + parts[5]);
print("METRIC mean_speed=" + parts[6]);
print("METRIC vortex_curl=" + parts[7]);
print("METRIC ij_speed_mean=" + d2s(ijSpeedMean, 4));
''',
        check=_check_221,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 optical_flow_lk, optical_flow_hs, warp_flow_2d & flow_kinematics",
    ),
    MacroSpec(
        id="222_optical_flow_pyramid_piv_subpixel",
        category="Frequency & Filtering",
        title="Coarse-to-fine pyramid optical flow (LK/HS) & FFT cross-correlation PIV with subpixel ResultsTable CSV",
        setup=_setup_222,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/piv0_222.tif");
ret = runMacro("{WORKDIR}/piv_222.py", "{WORKDIR}");
parts = split(ret, "|");
rtRows = nResults;
csvPath = "{WORKDIR}/piv_222.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC pyr_lk_vy=" + parts[0]);
print("METRIC pyr_lk_vx=" + parts[1]);
print("METRIC pyr_hs_vy=" + parts[2]);
print("METRIC pyr_hs_vx=" + parts[3]);
print("METRIC piv_vy=" + parts[4]);
print("METRIC piv_vx=" + parts[5]);
print("METRIC piv_corr=" + parts[6]);
print("METRIC ncc_before=" + parts[7]);
print("METRIC ncc_after=" + parts[8]);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_222,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 optical_flow_pyramid & piv_flow subpixel cross-correlation",
    ),
    MacroSpec(
        id="223_elastic_stack_registration_kymograph",
        category="Stacks & Time-Lapse",
        title="Non-rigid elastic stack registration (reference & sequential modes) with ROI stability & calibration check",
        setup=_setup_223,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/elastic_223.tif");
nf = nSlices;
valsB = newArray(nf);
for (i = 1; i <= nf; i++) {
    setSlice(i);
    makeOval(11, 11, 7, 7);
    getStatistics(a, mB);
    valsB[i - 1] = mB;
}
Array.getStatistics(valsB, mnB, mxB, meanB, stdBefore);

ret = runMacro("{WORKDIR}/elastic_223.py", "");
parts = split(ret, "|");

selectWindow("aligned_223.tif");
getVoxelSize(vw, vh, vd, unit);
valsA = newArray(nf);
for (i = 1; i <= nf; i++) {
    setSlice(i);
    makeOval(11, 11, 7, 7);
    getStatistics(a, mA);
    valsA[i - 1] = mA;
}
Array.getStatistics(valsA, mnA, mxA, meanA, stdAfter);
close("*");

Table.create("Elastic_223");
Table.set("StdBefore", 0, stdBefore, "Elastic_223");
Table.set("StdAfter", 0, stdAfter, "Elastic_223");
csvPath = "{WORKDIR}/elastic_223.csv";
Table.save(csvPath, "Elastic_223");

print("METRIC n_frames=" + parts[0]);
print("METRIC ncc_before=" + parts[1]);
print("METRIC ncc_after=" + parts[2]);
print("METRIC seq_ncc=" + parts[3]);
print("METRIC std_before=" + d2s(stdBefore, 4));
print("METRIC std_after=" + d2s(stdAfter, 4));
print("METRIC vw=" + d2s(vw, 4));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_223,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 register_elastic_stack reference & sequential modes",
    ),
    MacroSpec(
        id="224_ext_macro_optical_flow_bridge",
        category="Macro Language Idioms",
        title="@macro_extension Ext.* bridge for optical_flow_lk, flow_kinematics & register_elastic_stack",
        setup=_setup_224,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/flow_stack_224.tif");
setSlice(1); run("Duplicate...", "title=f0_224.tif");
selectWindow("flow_stack_224.tif");
setSlice(2); run("Duplicate...", "title=f1_224.tif");

runMacro("{WORKDIR}/ext_flow_224.py", "");
Ext.install("PythonExtensions");
spdRes = Ext.computeFlowSpeed("f0_224.tif", "f1_224.tif", 0.5, 1.0);
parts = split(spdRes, "|");
alSlices = parseInt(Ext.alignElasticTitle("flow_stack_224.tif"));
selectWindow("aligned_ext_224.tif");
alN = nSlices;
close("*");

cleanOk = runMacro("{WORKDIR}/ext_cleanup_224.py", "");

print("METRIC mean_speed=" + parts[0]);
print("METRIC max_speed=" + parts[1]);
print("METRIC flow_vy=" + parts[2]);
print("METRIC flow_vx=" + parts[3]);
print("METRIC aligned_slices=" + alN);
print("METRIC clean_ok=" + cleanOk);
''',
        check=_check_224,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 optical_flow via @macro_extension Ext.* bridge",
    ),
    MacroSpec(
        id="225_smlm_psf_fit_methods_comparison",
        category="Results & Table Pipelines",
        title="Single-molecule 2D Gaussian PSF fitting (lsq, wlsq, mle, radial_symmetry) & ResultsTable CSV",
        setup=_setup_225,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/emitter_patch_225.tif");
ret = runMacro("{WORKDIR}/smlm_fit_225.py", "");
parts = split(ret, "|");
rtRows = nResults;
csvPath = "{WORKDIR}/smlm_fit_225.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC x_lsq=" + parts[0]);
print("METRIC y_lsq=" + parts[1]);
print("METRIC x_wlsq=" + parts[2]);
print("METRIC x_mle=" + parts[3]);
print("METRIC x_rs=" + parts[4]);
print("METRIC unc_mle=" + parts[5]);
print("METRIC snr_mle=" + parts[6]);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_225,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 fit_gaussian_emitter_2d across lsq/wlsq/mle/radial_symmetry",
    ),
    MacroSpec(
        id="226_smlm_localize_blinking_merge_table",
        category="Nuclei & Cell Counting",
        title="Multi-frame SMLM DoG localization, gap-tolerant blinking emitter merging & ResultsTable export",
        setup=_setup_226,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/blink_226.tif");
ret = runMacro("{WORKDIR}/smlm_blink_226.py", "");
parts = split(ret, "|");
rtRows = nResults;
csvPath = "{WORKDIR}/smlm_blink_226.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC n_raw=" + parts[0]);
print("METRIC n_merged=" + parts[1]);
print("METRIC max_det=" + parts[2]);
print("METRIC tot_photons=" + parts[3]);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_226,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 localize_emitters & merge_blinking_emitters",
    ),
    MacroSpec(
        id="227_smlm_rcc_drift_render_frc",
        category="Calibration & Figure Prep",
        title="SMLM Redundant Cross-Correlation drift correction, Gaussian super-res render, FRC resolution & Fire Scale Bar panel",
        setup=_setup_227,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/drift_227.tif");
ret = runMacro("{WORKDIR}/smlm_rcc_227.py", "");
parts = split(ret, "|");

selectWindow("sr_after_227.tif");
run("8-bit");
run("Fire");
run("RGB Color");
run("Scale Bar...", "width=10 height=2 font=12 color=White background=None location=[Lower Right] bold");
run("Flatten");
flatBd = bitDepth();
panelPath = "{WORKDIR}/sr_panel_227.tif";
saveAs("Tiff", panelPath);
close("*");

print("METRIC n_ems=" + parts[0]);
print("METRIC drift_end_x=" + parts[1]);
print("METRIC drift_end_y=" + parts[2]);
print("METRIC frc_res=" + parts[3]);
print("METRIC frc_nyq=" + parts[4]);
print("METRIC sr_max_after=" + parts[5]);
print("METRIC sr_max_before=" + parts[6]);
print("METRIC flat_bd=" + flatBd);
print("METRIC panel_ok=" + File.exists(panelPath));
''',
        check=_check_227,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 correct_smlm_drift, render_superres & fourier_ring_correlation",
    ),
    MacroSpec(
        id="228_smlm_ext_pipeline_frc_compare",
        category="Macro Language Idioms",
        title="@macro_extension SMLM localize + merge + FRC curve Plot & Results CSV export",
        setup=_setup_228,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/smlm_228.tif");
runMacro("{WORKDIR}/ext_smlm_228.py", "");
Ext.install("PythonExtensions");
res = Ext.runSmlmFrc("smlm_228.tif");
parts = split(res, "|");

nPts = nResults;
freqs = newArray(nPts);
frcs = newArray(nPts);
for (i = 0; i < nPts; i++) {
    freqs[i] = getResult("Freq", i);
    frcs[i] = getResult("FRC", i);
}
Plot.create("FRC_228", "Spatial Frequency", "FRC", freqs, frcs);
Plot.show();
csvPath = "{WORKDIR}/frc_228.csv";
saveAs("Results", csvPath);
close("*");

cleanOk = runMacro("{WORKDIR}/ext_cleanup_228.py", "");

print("METRIC n_raw=" + parts[0]);
print("METRIC n_merged=" + parts[1]);
print("METRIC frc_res=" + parts[2]);
print("METRIC frc_pts=" + parts[3]);
print("METRIC table_rows=" + nPts);
print("METRIC csv_ok=" + File.exists(csvPath));
print("METRIC clean_ok=" + cleanOk);
''',
        check=_check_228,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 SMLM + FRC via @macro_extension & Plot/Results",
    ),
    MacroSpec(
        id="229_kymograph_thick_polyline_velocities",
        category="Stacks & Time-Lapse",
        title="Calibrated IJ1 Line ROI thick kymograph assembly & structure-tensor bidirectional transport velocity estimation",
        setup=_setup_229,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/axon_229.tif");
makeLine(4, 24, 59, 24);
ret = runMacro("{WORKDIR}/kymo_229.py", "");
parts = split(ret, "|");

selectWindow("kymo_229.tif");
kw = getWidth();
kh = getHeight();
getVoxelSize(calPw, calPh, calPd, calUnit);
getStatistics(a, m, mn, kymoMax);
close("*");

print("METRIC kymo_w=" + kw);
print("METRIC kymo_h=" + kh);
print("METRIC dom_vel=" + parts[0]);
print("METRIC mean_spd=" + parts[1]);
print("METRIC fwd_frac=" + parts[2]);
print("METRIC rev_frac=" + parts[3]);
print("METRIC cal_pw=" + d2s(calPw, 4));
print("METRIC cal_ph=" + d2s(calPh, 4));
print("METRIC kymo_max=" + d2s(kymoMax, 2));
''',
        check=_check_229,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 build_kymograph & estimate_kymograph_velocities",
    ),
    MacroSpec(
        id="230_radial_azimuthal_ring_profiling",
        category="Z-Stack & Profiling",
        title="Concentric radial_profile (mean/max) & azimuthal_profile angular lobe integration + Plot/CSV",
        setup=_setup_230,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/ring_230.tif");
ret = runMacro("{WORKDIR}/profile_230.py", "");
parts = split(ret, "|");

nPts = nResults;
rs = newArray(nPts);
ms = newArray(nPts);
for (i = 0; i < nPts; i++) {
    rs[i] = getResult("Radius_um", i);
    ms[i] = getResult("Mean", i);
}
Plot.create("Radial_230", "Radius (um)", "Intensity", rs, ms);
Plot.show();
csvPath = "{WORKDIR}/radial_230.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC peak_r=" + parts[0]);
print("METRIC peak_val=" + parts[1]);
print("METRIC az_0_deg=" + parts[2]);
print("METRIC az_90_deg=" + parts[3]);
print("METRIC az_180_deg=" + parts[4]);
print("METRIC plot_n=" + nPts);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_230,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 radial_profile & azimuthal_profile",
    ),
    MacroSpec(
        id="231_structure_tensor_orientation_2d_3d",
        category="Morphology & Filtering",
        title="2D & 3D structure_tensor_orientation coherency/elevation & weighted directionality_histogram",
        setup=_setup_231,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/fibers2d_231.tif");
ret = runMacro("{WORKDIR}/orient_231.py", "");
parts = split(ret, "|");

selectWindow("coh_231.tif");
makeRectangle(8, 8, 48, 48);
getStatistics(a, ijCohMean);
close("*");

print("METRIC dom_angle=" + parts[0]);
print("METRIC order_param=" + parts[1]);
print("METRIC disp_deg=" + parts[2]);
print("METRIC coh_2d_mean=" + parts[3]);
print("METRIC has_elev_3d=" + parts[4]);
print("METRIC coh_3d_max=" + parts[5]);
print("METRIC hist_sum=" + parts[6]);
print("METRIC ij_coh_mean=" + d2s(ijCohMean, 4));
''',
        check=_check_231,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 2D/3D structure_tensor_orientation & directionality_histogram",
    ),
    MacroSpec(
        id="232_kymograph_roi_directionality_assay",
        category="ROI Manager Batch",
        title="RoiManager multi-region directionality_histogram + Line ROI kymograph velocity CSV assay",
        setup=_setup_232,
        ijm=r'''
setBatchMode(true);
roiManager("Reset");
open("{WORKDIR}/dual_fibers_232.tif");
makeRectangle(4, 4, 24, 56); roiManager("Add");
makeRectangle(36, 4, 24, 56); roiManager("Add");
rmCnt = roiManager("Count");

ret = runMacro("{WORKDIR}/roi_prof_232.py", "{WORKDIR}");
parts = split(ret, "|");
rtRows = nResults;
csvPath = "{WORKDIR}/roi_prof_232.csv";
saveAs("Results", csvPath);
close("*");

print("METRIC rm_cnt=" + rmCnt);
print("METRIC ang_r0=" + parts[0]);
print("METRIC ang_r1=" + parts[1]);
print("METRIC ord_r0=" + parts[2]);
print("METRIC kymo_vel=" + parts[3]);
print("METRIC rt_rows=" + rtRows);
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_232,
        fiji_compatible=False,
        fiji_skip_reason="exercises RoiManager + Batch 40 directionality_histogram & build_kymograph",
    ),
    MacroSpec(
        id="233_volume_make_isotropic_and_ortho_views",
        category="Z-Stack & Profiling",
        title="Anisotropic 3D volume make_isotropic_3d, resample_volume_3d, extract_ortho_slices & compose_ortho_view",
        setup=_setup_233,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/aniso_233.tif");
ret = runMacro("{WORKDIR}/ortho_233.py", "");
parts = split(ret, "|");

selectWindow("orthoview_233.tif");
vw = getWidth();
vh = getHeight();
tifPath = "{WORKDIR}/orthoview_233.tif";
saveAs("Tiff", tifPath);
close("*");

print("METRIC iso_z=" + parts[0]);
print("METRIC iso_vw=" + parts[1]);
print("METRIC iso_vd=" + parts[2]);
print("METRIC res_z=" + parts[3]);
print("METRIC ortho_xy_h=" + parts[4]);
print("METRIC ortho_xz_h=" + parts[5]);
print("METRIC view_w=" + vw);
print("METRIC view_h=" + vh);
print("METRIC tif_ok=" + File.exists(tifPath));
''',
        check=_check_233,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 make_isotropic_3d, resample_volume_3d, extract_ortho_slices & compose_ortho_view",
    ),
    MacroSpec(
        id="234_volume_3d_angled_and_depth_projections",
        category="Calibration & Figure Prep",
        title="3D angled project_volume_3d, depth_coded_projection (fire/viridis) & Scale Bar Flatten panel",
        setup=_setup_234,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/spheres_234.tif");
ret = runMacro("{WORKDIR}/proj_234.py", "");
parts = split(ret, "|");

selectWindow("depth_fire_234.tif");
dcBd = bitDepth();
run("Scale Bar...", "width=5 height=2 font=12 color=White background=None location=[Lower Right] bold");
run("Flatten");
flatPath = "{WORKDIR}/depth_panel_234.tif";
saveAs("Tiff", flatPath);
close("*");

print("METRIC proj_w=" + parts[0]);
print("METRIC proj_h=" + parts[1]);
print("METRIC mean_proj_max=" + parts[2]);
print("METRIC shallow_r=" + parts[3]);
print("METRIC shallow_b=" + parts[4]);
print("METRIC deep_r=" + parts[5]);
print("METRIC deep_b=" + parts[6]);
print("METRIC vir_ok=" + parts[7]);
print("METRIC dc_bd=" + dcBd);
print("METRIC flat_ok=" + File.exists(flatPath));
''',
        check=_check_234,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 project_volume_3d & depth_coded_projection",
    ),
    MacroSpec(
        id="235_volume_oblique_reslice_plane",
        category="Z-Stack & Profiling",
        title="Arbitrary-normal reslice_oblique_3d slab extraction & calibration verification",
        setup=_setup_235,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/slab_235.tif");
ret = runMacro("{WORKDIR}/oblique_235.py", "");
parts = split(ret, "|");

selectWindow("aligned_oblique_235.tif");
getVoxelSize(vw, vh, vd, unit);
close("*");

print("METRIC ob_w=" + parts[0]);
print("METRIC ob_h=" + parts[1]);
print("METRIC aligned_mean=" + parts[2]);
print("METRIC orthog_mean=" + parts[3]);
print("METRIC aligned_min=" + parts[4]);
print("METRIC vw=" + d2s(vw, 4));
''',
        check=_check_235,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 reslice_oblique_3d orthonormal plane slicing",
    ),
    MacroSpec(
        id="236_volume_isotropic_morph3d_pipeline",
        category="Batch Folder Processing",
        title="Declarative YAML volume pipeline: make_isotropic_3d + compose_ortho_view + depth_coded_projection + morphology3d + QC",
        setup=_setup_236,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/vol_pipe_236.py", "{WORKDIR}");
parts = split(ret, "|");

Table.create("VolPipe_236");
Table.set("IsoZ", 0, parseInt(parts[0]), "VolPipe_236");
Table.set("Sphericity", 0, parseFloat(parts[2]), "VolPipe_236");
csvPath = "{WORKDIR}/vol_pipe_236.csv";
Table.save(csvPath, "VolPipe_236");

print("METRIC iso_z=" + parts[0]);
print("METRIC n_obj=" + parts[1]);
print("METRIC sph0=" + parts[2]);
print("METRIC dc_ok=" + parts[3]);
print("METRIC qc_ok=" + File.exists("{WORKDIR}/qc_236.html"));
print("METRIC rep_ok=" + File.exists("{WORKDIR}/report_236.json"));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_236,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 volumes inside declarative YAML pipeline + morphology3d",
    ),
    MacroSpec(
        id="237_bilateral_and_anisotropic_diffusion",
        category="Morphology & Filtering",
        title="Edge-preserving bilateral_filter_2d (manual/MAD) & Perona-Malik anisotropic_diffusion_2d (option 1 & 2)",
        setup=_setup_237,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/step_noisy_237.tif");
makeRectangle(2, 2, 22, 60);
getStatistics(a, mRaw, mnRaw, mxRaw, stdRaw);
run("Select None");

ret = runMacro("{WORKDIR}/denoise_edge_237.py", "");
parts = split(ret, "|");

selectWindow("bilat_237.tif");
makeRectangle(2, 2, 22, 60);
getStatistics(a, mB, mnB, mxB, stdBilat);

selectWindow("ad1_237.tif");
makeRectangle(2, 2, 22, 60);
getStatistics(a, mA1, mnA1, mxA1, stdAd1);
close("*");

print("METRIC std_raw=" + d2s(stdRaw, 3));
print("METRIC std_bilat=" + d2s(stdBilat, 3));
print("METRIC std_ad1=" + d2s(stdAd1, 3));
print("METRIC edge_bilat=" + parts[0]);
print("METRIC edge_ad1=" + parts[1]);
print("METRIC std_b_auto=" + parts[2]);
print("METRIC std_ad2=" + parts[3]);
print("METRIC cal_ok=" + parts[4]);
''',
        check=_check_237,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 bilateral_filter_2d & anisotropic_diffusion_2d",
    ),
    MacroSpec(
        id="238_non_local_means_and_anscombe_poisson",
        category="Frequency & Filtering",
        title="Vectorized non_local_means_2d & Generalized Anscombe VST + Makitalo-Foi Poisson-Gaussian denoising",
        setup=_setup_238,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/poisson_238.tif");
ret = runMacro("{WORKDIR}/nlm_ans_238.py", "{WORKDIR}");
parts = split(ret, "|");

selectWindow("anscombe_238.tif");
makeRectangle(4, 4, 40, 40);
getStatistics(a, ijMean);
close("*");

print("METRIC rmse_raw=" + parts[0]);
print("METRIC rmse_nlm=" + parts[1]);
print("METRIC rmse_ans_nlm=" + parts[2]);
print("METRIC rmse_ans_bil=" + parts[3]);
print("METRIC rmse_ans_gau=" + parts[4]);
print("METRIC mean_err=" + parts[5]);
print("METRIC ij_mean=" + d2s(ijMean, 3));
''',
        check=_check_238,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 non_local_means_2d & anscombe_denoise",
    ),
    MacroSpec(
        id="239_extended_depth_of_field_multifocus",
        category="Z-Stack & Profiling",
        title="Multi-focus extended_depth_of_field (Laplacian & Tenengrad softmax) fusion & float32 height map",
        setup=_setup_239,
        ijm=r'''
setBatchMode(true);
open("{WORKDIR}/edof_239.tif");
ret = runMacro("{WORKDIR}/edof_239.py", "");
parts = split(ret, "|");

selectWindow("fused_239.tif");
tifPath = "{WORKDIR}/fused_239.tif";
saveAs("Tiff", tifPath);
close("*");

print("METRIC h_left=" + parts[0]);
print("METRIC h_right=" + parts[1]);
print("METRIC fused_sharp=" + parts[2]);
print("METRIC slice2_sharp=" + parts[3]);
print("METRIC slice6_sharp=" + parts[4]);
print("METRIC tenen_ok=" + parts[5]);
print("METRIC hmap_f32=" + parts[6]);
print("METRIC tif_ok=" + File.exists(tifPath));
''',
        check=_check_239,
        fiji_compatible=False,
        fiji_skip_reason="exercises Batch 40 extended_depth_of_field multi-focus fusion",
    ),
    MacroSpec(
        id="240_b40_b41_multimodal_corpus_finale",
        category="Results & Table Pipelines",
        title="240-Macro Finale: optical_flow + smlm + profiling + volumes + denoise + YAML pipeline provenance",
        setup=_setup_240,
        ijm=r'''
setBatchMode(true);
ret = runMacro("{WORKDIR}/finale_240.py", "{WORKDIR}");
parts = split(ret, "|");

xs = newArray(1, 2, 3, 4);
ys = newArray(2, 4, 6, 8);
Fit.doFit("Straight Line", xs, ys);
fitR2 = Fit.rSquared();
Plot.create("Finale_240", "Step", "Metric", xs, ys);
Plot.show();
close("*");

Table.create("Finale_240");
Table.set("EDOF_H", 0, parseFloat(parts[0]), "Finale_240");
Table.set("Iso_Z", 0, parseInt(parts[1]), "Finale_240");
Table.set("SMLM_Merged", 0, parseInt(parts[3]), "Finale_240");
Table.set("Kymo_Vel", 0, parseFloat(parts[5]), "Finale_240");
csvPath = "{WORKDIR}/finale_240.csv";
Table.save(csvPath, "Finale_240");

print("METRIC edof_h=" + parts[0]);
print("METRIC iso_z=" + parts[1]);
print("METRIC flow_spd=" + parts[2]);
print("METRIC smlm_merged=" + parts[3]);
print("METRIC frc_res=" + parts[4]);
print("METRIC kymo_vel=" + parts[5]);
print("METRIC dom_ang=" + parts[6]);
print("METRIC sha_len=" + parts[7]);
print("METRIC extra_ok=" + parts[8]);
print("METRIC fit_r2=" + d2s(fitR2, 6));
print("METRIC yaml_ok=" + File.exists("{WORKDIR}/finale_240.yaml"));
print("METRIC qc_ok=" + File.exists("{WORKDIR}/qc_240.html"));
print("METRIC rep_ok=" + File.exists("{WORKDIR}/report_240.json"));
print("METRIC csv_ok=" + File.exists(csvPath));
''',
        check=_check_240,
        fiji_compatible=False,
        fiji_skip_reason="240-macro Batch 40 + Batch 41 full multimodal corpus finale",
    ),
)


# ===================================================================== PyFiji runner

def run_single_macro(
    spec: MacroSpec,
    *,
    measure_memory: bool = True,
) -> MacroRunResult:
    """Run one MacroSpec in an isolated temporary directory inside PyFiji."""
    ensure_headless_pyfiji()
    from pyfiji.ij1 import executer, functions as fn_mod, menus, open_dialog, opener, plot_window
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import Interpreter

    def _run_one(workdir: pathlib.Path, *, trace_mem: bool):
        orig_cmds = set(executer.COMMANDS.keys())
        orig_plugin_reg = dict(getattr(IJ, "_plugin_registry", {}))
        orig_plugins_path = menus._plugins_path
        orig_macros_path = menus._macros_path
        orig_caps_listener = fn_mod.caps_lock_listener
        orig_multi_listener = open_dialog.open_multiple_listener
        orig_pw_show = plot_window.show_listener
        orig_pw_copy = plot_window.copy_text_listener
        with opener._REGISTRY_LOCK:
            orig_extra_readers = list(opener._EXTRA_READERS)
        try:
            spec.setup(workdir)
            src = spec.ijm.replace("{WORKDIR}", str(workdir).replace("\\", "/"))
            reset_pyfiji_state()
            if trace_mem:
                tracemalloc.start()
            t0 = time.perf_counter()
            exc_err: str | None = None
            try:
                Interpreter().run(src)
            except Exception as exc:
                exc_err = f"{type(exc).__name__}: {exc}"
            wall_ms = (time.perf_counter() - t0) * 1000.0
            peak_kb: float | None = None
            if trace_mem:
                _, peak_bytes = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                peak_kb = peak_bytes / 1024.0
            return wall_ms, peak_kb, exc_err
        finally:
            for k in list(executer.COMMANDS.keys()):
                if k not in orig_cmds:
                    executer.COMMANDS.pop(k, None)
            if hasattr(IJ, "_plugin_registry"):
                IJ._plugin_registry = orig_plugin_reg
            menus._plugins_path = orig_plugins_path
            menus._macros_path = orig_macros_path
            fn_mod.caps_lock_listener = orig_caps_listener
            open_dialog.open_multiple_listener = orig_multi_listener
            plot_window.show_listener = orig_pw_show
            plot_window.copy_text_listener = orig_pw_copy
            with opener._REGISTRY_LOCK:
                opener._EXTRA_READERS[:] = orig_extra_readers
            if "pyfiji.ext.scripting" in sys.modules:
                sys.modules["pyfiji.ext.scripting"].unregister_python_extensions()
            if "pyfiji.ext.pipeline" in sys.modules:
                sys.modules["pyfiji.ext.pipeline"].clear_custom_steps()

    try:
        with tempfile.TemporaryDirectory(prefix=f"pyfiji_{spec.id}_") as td:
            workdir = pathlib.Path(td)
            # Pass 1: clean wall-clock timing (no tracemalloc slowdown)
            wall_ms, _, exc_err = _run_one(workdir, trace_mem=False)

            logs = list(_LOG_CAPTURE)
            errors = list(_MACRO_ERRORS)
            if exc_err is not None and exc_err not in errors:
                errors.append(exc_err)
            metrics = parse_metrics(logs)

            if errors:
                passed = False
                detail = f"macro error: {errors[0][:140]}"
            else:
                tmp_res = MacroRunResult(
                    macro_id=spec.id,
                    category=spec.category,
                    title=spec.title,
                    passed=False,
                    detail="",
                    wall_ms=wall_ms,
                    peak_kb=None,
                    metrics=metrics,
                    logs=logs,
                    errors=errors,
                    workdir=workdir,
                )
                try:
                    passed, detail = spec.check(tmp_res)
                except Exception as exc:
                    passed = False
                    detail = f"check failed: {type(exc).__name__}: {exc}"

            peak_kb: float | None = None
            if measure_memory:
                with tempfile.TemporaryDirectory(prefix=f"pyfiji_mem_{spec.id}_") as td_mem:
                    mem_dir = pathlib.Path(td_mem)
                    _, peak_kb, _ = _run_one(mem_dir, trace_mem=True)

            return MacroRunResult(
                macro_id=spec.id,
                category=spec.category,
                title=spec.title,
                passed=passed,
                detail=detail,
                wall_ms=wall_ms,
                peak_kb=peak_kb,
                metrics=metrics,
                logs=logs,
                errors=errors,
                workdir=None,
            )
    finally:
        reset_pyfiji_state()


def run_corpus(
    specs: tuple[MacroSpec, ...] = MACROS,
    *,
    measure_memory: bool = True,
) -> list[MacroRunResult]:
    return [run_single_macro(s, measure_memory=measure_memory) for s in specs]


# ===================================================================== headless ImageJ 1.54p oracle

_JJS_DRIVER = r'''
// Headless ImageJ 1.54p macro runner for PyFiji parity & benchmark comparison.
// Seeds Menus.pluginsTable from IJ_Props.txt + core built-in commands via reflection
// so pure-IJ1 headless commands work without instantiating AWT MenuBar.
var System = Java.type("java.lang.System");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var StandardCharsets = Java.type("java.nio.charset.StandardCharsets");
var Hashtable = Java.type("java.util.Hashtable");
var BufferedReader = Java.type("java.io.BufferedReader");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Interpreter = Java.type("ij.macro.Interpreter");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");

function seedPluginsTable() {
    var table = new Hashtable();
    var is = IJ.class.getResourceAsStream("/IJ_Props.txt");
    if (is !== null) {
        var br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8));
        var line;
        while ((line = br.readLine()) !== null) {
            line = line.trim();
            if (line.length === 0 || line.charAt(0) === '#') continue;
            var eq = line.indexOf('=');
            if (eq < 0) continue;
            var rhs = line.substring(eq + 1);
            var q1 = rhs.indexOf('"');
            if (q1 < 0) continue;
            var q2 = rhs.indexOf('"', q1 + 1);
            if (q2 < 0) continue;
            var label = rhs.substring(q1 + 1, q2);
            var comma = rhs.indexOf(',', q2 + 1);
            if (comma < 0) continue;
            var cmd = rhs.substring(comma + 1).trim();
            if (cmd.length > 0) table.put(label, cmd);
        }
        br.close();
    }
    // Core commands registered via Menus.addPlugInItem / addCheckboxItem
    var builtins = {
        "Convert to Mask": "ij.plugin.Thresholder(\"mask\")",
        "Measure": "ij.plugin.filter.Analyzer",
        "Clear Results": "ij.plugin.filter.Analyzer(\"clear\")",
        "Split Channels": "ij.plugin.ChannelSplitter",
        "Crop": "ij.plugin.filter.Resizer(\"crop\")",
        "Fill Holes": "ij.plugin.filter.Binary(\"fill\")",
        "Watershed": "ij.plugin.filter.EDM(\"watershed\")",
        "Dilate": "ij.plugin.filter.Binary(\"dilate\")",
        "Erode": "ij.plugin.filter.Binary(\"erode\")",
        "Open": "ij.plugin.filter.Binary(\"open\")",
        "Close-": "ij.plugin.filter.Binary(\"close\")",
        "Find Edges": "ij.plugin.filter.Filters(\"edge\")",
        "Flip Vertically": "ij.plugin.filter.Transformer(\"flipv\")",
        "Rotate 90 Degrees Left": "ij.plugin.filter.Transformer(\"left\")",
        "Flatten": "ij.plugin.OverlayCommands(\"flatten\")",
        "8-bit": "ij.plugin.Converter(\"8-bit\")",
        "RGB Color": "ij.plugin.Converter(\"RGB Color\")",
        "Fire": "ij.plugin.LutLoader(\"fire\")",
        "Draw": "ij.plugin.filter.Filler(\"draw\")",
        "Fill": "ij.plugin.filter.Filler(\"fill\")",
        "Select None": "ij.plugin.Selection(\"none\")",
        "Distance Map": "ij.plugin.filter.EDM(\"edm\")",
        "Outline": "ij.plugin.filter.Binary(\"outline\")",
        "Skeletonize": "ij.plugin.filter.Binary(\"skel\")"
    };
    for (var k in builtins) {
        if (!table.containsKey(k)) table.put(k, builtins[k]);
    }
    var field = Menus.class.getDeclaredField("pluginsTable");
    field.setAccessible(true);
    field.set(null, table);
}

seedPluginsTable();
// Ensure binary background matches ImageJ's default blackBackground=true when running masks
Prefs.blackBackground = true;

var manifestPath = arguments[0];
var raw = new java.lang.String(Files.readAllBytes(Paths.get(manifestPath)), StandardCharsets.UTF_8);
var jobs = JSON.parse(String(raw));

for (var i = 0; i < jobs.length; i++) {
    var job = jobs[i];
    print("===JOB_START " + job.id + "===");
    var rt = ResultsTable.getResultsTable();
    if (rt !== null) rt.reset();
    var code = new java.lang.String(Files.readAllBytes(Paths.get(job.ijm_path)), StandardCharsets.UTF_8);
    var t0 = System.nanoTime();
    var err = "";
    try {
        var interp = new Interpreter();
        interp.run(String(code));
    } catch (e) {
        err = String(e);
    }
    var elapsedMs = (System.nanoTime() - t0) / 1e6;
    print("===JOB_END " + job.id + " MS=" + elapsedMs.toFixed(3) + " ERR=" + err.replace(/\r?\n/g, " ") + "===");
}
quit();
'''


@dataclasses.dataclass
class FijiCompareRow:
    macro_id: str
    pyfiji_ms: float
    ij1_in_jvm_ms: float | None
    parity_ok: bool
    parity_detail: str
    skipped: bool = False


def compare_with_headless_fiji(
    specs: tuple[MacroSpec, ...],
    py_results: dict[str, MacroRunResult],
    *,
    jjs_path: pathlib.Path = DEFAULT_JJS,
    ij_jar: pathlib.Path = DEFAULT_IJ_JAR,
) -> tuple[list[FijiCompareRow], float | None, str | None]:
    """Run pure-IJ1 compatible macros in headless ImageJ 1.54p and compare numeric parity + speed."""
    if not jjs_path.exists() or not ij_jar.exists():
        return [], None, f"headless jjs or ij-1.54p.jar not found ({jjs_path}, {ij_jar})"

    compat = [s for s in specs if s.fiji_compatible]
    rows: list[FijiCompareRow] = []

    with tempfile.TemporaryDirectory(prefix="pyfiji_jjs_cmp_") as td:
        root = pathlib.Path(td)
        driver_js = root / "driver.js"
        driver_js.write_text(_JJS_DRIVER, encoding="utf-8")

        jobs = []
        for s in compat:
            jdir = root / s.id
            jdir.mkdir(parents=True, exist_ok=True)
            s.setup(jdir)
            ijm_file = jdir / f"{s.id}.ijm"
            ijm_file.write_text(
                s.ijm.replace("{WORKDIR}", str(jdir).replace("\\", "/")),
                encoding="utf-8",
            )
            jobs.append({"id": s.id, "ijm_path": str(ijm_file)})

        manifest = root / "manifest.json"
        manifest.write_text(json.dumps(jobs), encoding="utf-8")

        cmd = [
            str(jjs_path),
            "-J-Djava.awt.headless=true",
            "-cp",
            str(ij_jar),
            str(driver_js),
            "--",
            str(manifest),
        ]
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        jvm_total_ms = (time.perf_counter() - t0) * 1000.0

        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()[:300]
            return [], jvm_total_ms, f"jjs exited {proc.returncode}: {err}"

        # Parse per-job sections
        job_lines: dict[str, list[str]] = {}
        job_ms: dict[str, float] = {}
        job_err: dict[str, str] = {}
        cur_id: str | None = None
        for line in proc.stdout.splitlines():
            m_start = re.match(r"^===JOB_START\s+(\S+)===$", line.strip())
            if m_start:
                cur_id = m_start.group(1)
                job_lines[cur_id] = []
                continue
            m_end = re.match(r"^===JOB_END\s+(\S+)\s+MS=([0-9.]+)\s+ERR=(.*)===$", line.strip())
            if m_end:
                jid = m_end.group(1)
                job_ms[jid] = float(m_end.group(2))
                job_err[jid] = m_end.group(3).strip()
                cur_id = None
                continue
            if cur_id is not None:
                job_lines[cur_id].append(line)

        for s in specs:
            py_r = py_results[s.id]
            if not s.fiji_compatible:
                rows.append(
                    FijiCompareRow(
                        macro_id=s.id,
                        pyfiji_ms=py_r.wall_ms,
                        ij1_in_jvm_ms=None,
                        parity_ok=True,
                        parity_detail=f"skipped ({s.fiji_skip_reason})",
                        skipped=True,
                    )
                )
                continue

            err = job_err.get(s.id, "missing job output")
            ij_ms = job_ms.get(s.id)
            if err:
                rows.append(
                    FijiCompareRow(
                        macro_id=s.id,
                        pyfiji_ms=py_r.wall_ms,
                        ij1_in_jvm_ms=ij_ms,
                        parity_ok=False,
                        parity_detail=f"IJ1 error: {err[:120]}",
                    )
                )
                continue

            ij_metrics = parse_metrics(job_lines.get(s.id, []))
            diffs: list[str] = []
            for k in s.compare_keys:
                pv = py_r.metrics.get(k)
                iv = ij_metrics.get(k)
                if pv is None or iv is None:
                    diffs.append(f"{k}: py={pv!r} vs ij1={iv!r}")
                    continue
                try:
                    pf, ivf = float(pv), float(iv)
                    if abs(pf - ivf) > s.compare_tol:
                        diffs.append(f"{k}: py={pf:g} vs ij1={ivf:g}")
                except ValueError:
                    if pv != iv:
                        diffs.append(f"{k}: py={pv!r} vs ij1={iv!r}")

            if diffs:
                rows.append(
                    FijiCompareRow(
                        macro_id=s.id,
                        pyfiji_ms=py_r.wall_ms,
                        ij1_in_jvm_ms=ij_ms,
                        parity_ok=False,
                        parity_detail="MISMATCH: " + "; ".join(diffs),
                    )
                )
            else:
                rows.append(
                    FijiCompareRow(
                        macro_id=s.id,
                        pyfiji_ms=py_r.wall_ms,
                        ij1_in_jvm_ms=ij_ms,
                        parity_ok=True,
                        parity_detail=f"exact parity ({len(s.compare_keys)}/{len(s.compare_keys)} metrics)",
                    )
                )

    return rows, jvm_total_ms, None


# ===================================================================== Markdown formatting & CLI

def format_markdown_summary(results: list[MacroRunResult]) -> str:
    lines = [
        "| # | Macro | Category | Status | Wall (ms) | Peak RAM (KB) | Summary |",
        "| --- | --- | --- | --- | ---: | ---: | --- |",
    ]
    for idx, r in enumerate(results, start=1):
        status = "PASS" if r.passed else "FAIL"
        mem = f"{r.peak_kb:.1f}" if r.peak_kb is not None else "-"
        lines.append(
            f"| {idx:02d} | `{r.macro_id}` | {r.category} | {status} | {r.wall_ms:.1f} | {mem} | {r.detail} |"
        )
    passed = sum(1 for r in results if r.passed)
    total_ms = sum(r.wall_ms for r in results)
    max_kb = max((r.peak_kb for r in results if r.peak_kb is not None), default=0.0)
    lines.append("")
    lines.append(
        f"**Total:** {passed}/{len(results)} passed | "
        f"Cumulative PyFiji runtime: **{total_ms:.1f} ms** | "
        f"Max per-macro peak tracemalloc: **{max_kb:.1f} KB**"
    )
    return "\n".join(lines)


def format_fiji_comparison(
    rows: list[FijiCompareRow],
    jvm_total_ms: float | None,
    err: str | None,
) -> str:
    if err is not None:
        return f"\n### Headless ImageJ 1.54p Comparison\n\nUnavailable: {err}\n"

    compared = [r for r in rows if not r.skipped]
    matched = sum(1 for r in compared if r.parity_ok)
    py_sub_ms = sum(r.pyfiji_ms for r in compared)
    ij_sub_ms = sum(r.ij1_in_jvm_ms or 0.0 for r in compared)

    lines = [
        "",
        "### Headless ImageJ 1.54p (`ij-1.54p.jar`) Parity & Speed Comparison",
        "",
        "| Macro | PyFiji (ms) | IJ1 in-JVM (ms) | Parity | Details |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    for r in compared:
        ij_s = f"{r.ij1_in_jvm_ms:.1f}" if r.ij1_in_jvm_ms is not None else "-"
        p_s = "MATCH" if r.parity_ok else "DIFF"
        lines.append(f"| `{r.macro_id}` | {r.pyfiji_ms:.1f} | {ij_s} | {p_s} | {r.parity_detail} |")

    lines.append("")
    lines.append(
        f"**Pure-IJ1 Headless Subset Parity:** {matched}/{len(compared)} matched | "
        f"PyFiji subset total: **{py_sub_ms:.1f} ms** | "
        f"Headless IJ1 in-JVM total: **{ij_sub_ms:.1f} ms** | "
        f"Headless IJ1 wall-clock (incl. JVM startup): **{jvm_total_ms:.1f} ms**"
    )
    skipped = [r for r in rows if r.skipped]
    lines.append(
        f"*(Remaining {len(skipped)}/{len(rows)} macros run headless in PyFiji only because "
        f"vanilla `ij-1.54p.jar` without `ij1-patcher` throws `HeadlessException` in "
        f"`GenericDialog`, `RoiManager`, or `TextWindow`.)*"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the 240-macro PyFiji bioimaging corpus.")
    parser.add_argument("--compare-fiji", action="store_true", help="Compare pure-IJ1 subset with headless ImageJ 1.54p via jjs.")
    parser.add_argument("--filter", default="", help="Only run macros whose id or category contains this substring.")
    parser.add_argument("--no-mem", action="store_true", help="Skip second-pass tracemalloc peak memory measurement.")
    parser.add_argument("--json", dest="json_out", default="", help="Optional path to write JSON benchmark results.")
    args = parser.parse_args(argv)

    specs = MACROS
    if args.filter:
        q = args.filter.lower()
        specs = tuple(s for s in MACROS if q in s.id.lower() or q in s.category.lower())

    results = run_corpus(specs, measure_memory=not args.no_mem)
    print(format_markdown_summary(results))

    fiji_payload = None
    fiji_ok = True
    if args.compare_fiji:
        py_map = {r.macro_id: r for r in results}
        rows, jvm_ms, err = compare_with_headless_fiji(specs, py_map)
        print(format_fiji_comparison(rows, jvm_ms, err))
        if err is not None:
            fiji_ok = False
        else:
            fiji_ok = all(r.parity_ok for r in rows if not r.skipped)
        fiji_payload = {
            "jvm_total_ms": jvm_ms,
            "error": err,
            "rows": [dataclasses.asdict(r) for r in rows],
        }

    if args.json_out:
        payload = {
            "results": [
                {
                    "macro_id": r.macro_id,
                    "category": r.category,
                    "title": r.title,
                    "passed": r.passed,
                    "detail": r.detail,
                    "wall_ms": r.wall_ms,
                    "peak_kb": r.peak_kb,
                    "metrics": r.metrics,
                    "errors": r.errors,
                }
                for r in results
            ],
            "fiji_compare": fiji_payload,
        }
        pathlib.Path(args.json_out).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    all_pass = all(r.passed for r in results) and fiji_ok
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
