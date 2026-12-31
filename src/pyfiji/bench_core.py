"""NOT A TRANSCRIPTION — Shared display-free grading, isolation, differential-oracle, and contract core for Fijera corpora, ij-conformance, and fijera-bench.

Nothing here is read from ij1's source. It is the *harness* the corpora run inside:
the synthetic images a macro is graded against, the global state a run has to put
back, the `METRIC key=value` grammar a macro answers in, the headless ImageJ 1.54p
subprocess a numeric claim is checked against, and the hooks that make a grade
honest — what options a dialog really consumed, and whether a Python script cheated
by handing its work back to the macro interpreter.

WHY IT IS A MODULE AND NOT A BENCHMARK SCRIPT
=============================================
`benchmarks/macro_corpus.py` grew all of this first, and `benchmarks/python_script_corpus.py`
imported it *from there* — which made a 20,000-line file of macro text the import
path for a 40-line parser. A second caller (`workflows/run.py`) had copied the
option-consumption hook rather than import it, which is the shape a seam takes
just before it drifts. So the shared half moved here and the corpora keep what is
theirs: their specs, their formatting, and their CLI.

WHAT "DISPLAY-FREE" MEANS HERE, AND WHY IT IS ASSERTABLE
========================================================
This module must never import `PySide6`, eagerly or otherwise, because every grade
it produces has to be reproducible on a machine with no display. `pyfiji.ij1` and
`pyfiji.ext` are imported **lazily inside functions**, both to keep the layer
boundary of [ADR 0023](../../docs/adr/0023-layer-boundaries.md) pointing one way —
`pyfiji.ij1` never imports `pyfiji.bench_core` — and so that importing this module
costs nothing but `numpy` and `tifffile`. `assert_no_pyside6_imported` is the
callable form of the claim; `tests/test_bench_core.py` takes it in a fresh
subprocess, which is the only place the answer is not already contaminated by a
test suite that imports Qt in `conftest.py`.

THE TWO ANTI-GAMING GUARDS
==========================
A conformance score is only worth the cheats it rules out. Two are hooked here:

* **Options.** A dialog that is never asked for a key cannot have honoured it, so
  `install_option_consumption_hooks` records every key `macro.get_value` and
  `generic_dialog.is_match` actually look up. A step whose options went unread
  grades `options-unverified` rather than `pass`.
* **Macro passthrough.** A Python script asked to reimplement a workflow can score
  full marks by calling `IJ.runMacro` with the macro it was meant to replace.
  `guard_no_macro_passthrough` hooks the six real snake_case entry points so the
  attempt raises `MacroPassthroughError` instead of scoring, and
  `scan_python_for_macro_passthrough` catches the same thing statically, before a
  line of it runs.

THE CONTRACTS
=============
`CONTRACT_SCHEMA_VERSION` is one constant for three documents — the metric grammar,
a template manifest, and a result report — deliberately, so a reader never has to
work out which of three versions a mixed payload was written against. The
validators return a **list of violation strings** rather than raising: a harness
wants every problem with a manifest at once, not the first one.
"""
from __future__ import annotations

import ast
import contextlib
import dataclasses
import datetime
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable, Iterator
from typing import Any, Literal, cast

import numpy as np
import tifffile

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


#: Public names for the five generators. The underscored spellings are what
#: `benchmarks/macro_corpus.py` has called them in 240 setup functions, so both
#: stay — same objects, not copies.
synth_blobs = _synth_blobs
u8 = _u8
u16 = _u16
write_tif = _write_tif
synth_disc_grid = _synth_disc_grid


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
#: Mutable and module-owned on purpose: callers do `from pyfiji.bench_core import
#: _LOG_CAPTURE` and keep the *same list*, so a run's output reaches them without
#: anybody re-reading the attribute.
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

        def _capturing_log(s):
            _LOG_CAPTURE.append(str(s))
            return orig_log(s)

        cast(Any, IJ).log = staticmethod(_capturing_log)

        orig_error = interpreter.Interpreter.error

        def _capturing_error(self, message):
            _MACRO_ERRORS.append(str(message))
            return orig_error(self, message)

        cast(Any, interpreter.Interpreter).error = _capturing_error
        _RUNTIME_INSTALLED = True

    if "Auto Threshold" not in executer.COMMANDS or "OME-TIFF..." not in executer.COMMANDS:
        ext.install(None)

    if text_window.show_listener is None:
        cast(Any, text_window).show_listener = lambda title, headings, lines, width, height: (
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

        cast(Any, text_window).file_show_listener = _open_file_window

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

        cast(Any, histogram_window).show_listener = _show_histogram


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
    cast(Any, image_processor).use_bicubic = False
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
        # The corpora re-export `ensure_headless_pyfiji` but a stale copy of the flag
        # can still sit on a module that predates this seam; clear it where it exists
        # rather than inventing the attribute on a module that has moved on.
        legacy = sys.modules.get("benchmarks.macro_corpus")
        if legacy is not None and hasattr(legacy, "_RUNTIME_INSTALLED"):
            legacy._RUNTIME_INSTALLED = False


# ===================================================================== result types & metric parsing

_METRIC_RE = re.compile(r"^METRIC\s+([A-Za-z0-9_.\-]+)=(.*)$")

#: `key=value` tokens in a Python script's returned result string. Not the same
#: grammar as `_METRIC_RE`: a script answers in one line of whitespace-separated
#: pairs, a macro answers one `print(...)` per metric.
_TOKEN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_.]*)=([^\s]*)")


def parse_metrics(lines: list[str]) -> dict[str, str]:
    """Extract `METRIC key=value` pairs emitted via IJ `print(...)`."""
    out: dict[str, str] = {}
    for line in lines:
        for sub in str(line).splitlines():
            m = _METRIC_RE.match(sub.strip())
            if m:
                out[m.group(1)] = m.group(2).strip()
    return out


def parse_kv_result(text: str | None) -> dict[str, str]:
    """Split a script's returned ``key=value key=value`` string into a dict."""
    if not text:
        return {}
    return {m.group(1): m.group(2) for m in _TOKEN_RE.finditer(str(text))}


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


# ===================================================================== PyFiji runner

def run_single_macro(
    spec: MacroSpec,
    *,
    measure_memory: bool = True,
) -> MacroRunResult:
    """Run one MacroSpec in an isolated temporary directory inside PyFiji.

    Preserve caller-owned allocation traces, resetting their peak for the memory
    pass. Peak usage excludes allocations already live at the start of that pass.
    """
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
            started_trace = trace_mem and not tracemalloc.is_tracing()
            if started_trace:
                tracemalloc.start()
            try:
                if trace_mem:
                    baseline = tracemalloc.get_traced_memory()[0]
                    tracemalloc.reset_peak()
                exc_err: str | None = None
                t0 = time.perf_counter()
                try:
                    Interpreter().run(src)
                except Exception as exc:
                    exc_err = f"{type(exc).__name__}: {exc}"
                wall_ms = (time.perf_counter() - t0) * 1000.0
                peak_kb = None
                if trace_mem:
                    peak_kb = max(0, tracemalloc.get_traced_memory()[1] - baseline) / 1024.0
                return wall_ms, peak_kb, exc_err
            finally:
                if started_trace:
                    tracemalloc.stop()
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

    def _run_checked(workdir: pathlib.Path, *, trace_mem: bool) -> MacroRunResult:
        wall_ms, peak_kb, exc_err = _run_one(workdir, trace_mem=trace_mem)
        logs = list(_LOG_CAPTURE)
        errors = list(_MACRO_ERRORS)
        if exc_err is not None and exc_err not in errors:
            errors.append(exc_err)
        result = MacroRunResult(
            macro_id=spec.id,
            category=spec.category,
            title=spec.title,
            passed=False,
            detail="",
            wall_ms=wall_ms,
            peak_kb=peak_kb,
            metrics=parse_metrics(logs),
            logs=logs,
            errors=errors,
            workdir=workdir,
        )
        if errors:
            result.detail = f"macro error: {errors[0][:140]}"
        else:
            try:
                result.passed, result.detail = spec.check(result)
            except Exception as exc:
                result.detail = f"check failed: {type(exc).__name__}: {exc}"
        return result

    try:
        with tempfile.TemporaryDirectory(prefix=f"pyfiji_{spec.id}_") as td:
            result = _run_checked(pathlib.Path(td), trace_mem=False)

        if measure_memory:
            with tempfile.TemporaryDirectory(prefix=f"pyfiji_mem_{spec.id}_") as td:
                mem_result = _run_checked(pathlib.Path(td), trace_mem=True)
            result.peak_kb = mem_result.peak_kb
            result.errors.extend(f"memory pass: {err}" for err in mem_result.errors)
            if not mem_result.passed:
                if mem_result.errors:
                    failure = f"memory pass {mem_result.detail}"
                else:
                    failure = f"memory pass check failed: {mem_result.detail.removeprefix('check failed: ')}"
                result.detail = failure if result.passed else f"{result.detail}; {failure}"
                result.passed = False

        result.workdir = None
        return result
    finally:
        reset_pyfiji_state()


def run_corpus(
    specs: tuple[MacroSpec, ...],
    *,
    measure_memory: bool = True,
) -> list[MacroRunResult]:
    """Run every spec in order. No default corpus here: the corpus is the caller's."""
    return [run_single_macro(s, measure_memory=measure_memory) for s in specs]


# ===================================================================== headless ImageJ 1.54p oracle

DEFAULT_JRE = pathlib.Path(
    "C:/Utility/Fiji.app/java/win64/"
    "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre"
)
DEFAULT_JJS = DEFAULT_JRE / "bin" / "jjs.exe"
DEFAULT_IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")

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
    """Match kind describes compared values only. Skips and failures have no match."""

    macro_id: str
    pyfiji_ms: float
    ij1_in_jvm_ms: float | None
    parity_ok: bool
    parity_detail: str
    skipped: bool = False
    match_kind: Literal["exact", "tolerance"] | None = None


def _parse_jjs_jobs(stdout: str, expected: set[str]) -> dict[str, tuple[list[str], float, str]]:
    """Only trust measurements enclosed by one complete marker pair per requested job."""
    jobs: dict[str, tuple[list[str], float, str]] = {}
    current: str | None = None
    lines: list[str] = []
    for raw in stdout.splitlines():
        line = raw.strip()
        start = re.fullmatch(r"===JOB_START\s+([^\s=]+)===", line)
        if start:
            jid = start[1]
            if current is not None:
                raise ValueError(f"nested JOB_START {jid} inside {current}")
            if jid not in expected or jid in jobs:
                raise ValueError(f"unexpected or duplicate JOB_START {jid}")
            current = jid
            lines = []
            continue
        end = re.fullmatch(r"===JOB_END\s+([^\s=]+)\s+MS=([0-9]+(?:\.[0-9]+)?)\s+ERR=(.*)===", line)
        if end:
            jid, ms, error = end.groups()
            if jid != current:
                raise ValueError(f"unmatched JOB_END {jid} (open job: {current})")
            elapsed = float(ms)
            if not math.isfinite(elapsed):
                raise ValueError(f"nonfinite timing for {jid}")
            jobs[jid] = lines, elapsed, error.strip()
            current = None
            continue
        if line.startswith("===JOB_"):
            raise ValueError(f"malformed job marker: {line[:120]}")
        if current is not None:
            lines.append(line)
        elif line.startswith("METRIC"):
            raise ValueError(f"metric outside job: {line[:120]}")
    if current is not None:
        raise ValueError(f"missing JOB_END for {current}")
    if missing := expected - jobs.keys():
        raise ValueError(f"missing job output: {sorted(missing)}")
    return jobs


def compare_with_headless_fiji(
    specs: tuple[MacroSpec, ...],
    py_results: dict[str, MacroRunResult],
    *,
    jjs_path: pathlib.Path = DEFAULT_JJS,
    ij_jar: pathlib.Path = DEFAULT_IJ_JAR,
) -> tuple[list[FijiCompareRow], float | None, str | None]:
    """Compare printed metrics and timings against headless, unpatched ImageJ 1.54p.

    Invalid job boundaries invalidate the run. Metric errors belong to the
    individual job. Only unequal numeric values can use the absolute tolerance.
    """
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
            str(pathlib.Path(jjs_path).resolve()),
            f"-J-Duser.home={root}",
            "-J-Djava.awt.headless=true",
            "-J-Dfile.encoding=UTF-8",
            "-cp",
            str(pathlib.Path(ij_jar).resolve()),
            str(driver_js),
            "--",
            str(manifest),
        ]
        t0 = time.perf_counter()
        proc = subprocess.run(
            cmd,
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        jvm_total_ms = (time.perf_counter() - t0) * 1000.0

        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()[:300]
            return [], jvm_total_ms, f"jjs exited {proc.returncode}: {err}"

        try:
            output = _parse_jjs_jobs(proc.stdout, {s.id for s in compat})
        except ValueError as exc:
            return [], jvm_total_ms, f"invalid jjs output: {exc}"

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

            lines, ij_ms, err = output[s.id]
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

            ij_metrics = parse_metrics(lines)
            diffs = [f"py: {v}" for v in validate_metric_lines(py_r.logs)]
            diffs.extend(f"ij1: {v}" for v in validate_metric_lines(lines))
            if not math.isfinite(s.compare_tol) or s.compare_tol < 0:
                diffs.append(f"invalid comparison tolerance: {s.compare_tol}")
            within_tol: list[str] = []
            for k in s.compare_keys:
                pv = py_r.metrics.get(k)
                iv = ij_metrics.get(k)
                if pv is None or iv is None:
                    diffs.append(f"{k}: py={pv!r} vs ij1={iv!r}")
                    continue
                try:
                    pf, ivf = float(pv), float(iv)
                except ValueError:
                    if pv != iv:
                        diffs.append(f"{k}: py={pv!r} vs ij1={iv!r}")
                    continue
                if not math.isfinite(pf) or not math.isfinite(ivf):
                    diffs.append(f"{k}: nonfinite value py={pv} vs ij1={iv}")
                elif abs(pf - ivf) > s.compare_tol:
                    diffs.append(f"{k}: py={pv} vs ij1={iv}")
                elif pf != ivf:
                    within_tol.append(f"{k}: py={pv} vs ij1={iv}")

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
                count = len(s.compare_keys)
                detail = f"exact parity ({count}/{count} metrics)"
                if within_tol:
                    detail = f"within tolerance ({s.compare_tol:g}): " + "; ".join(within_tol)
                rows.append(
                    FijiCompareRow(
                        macro_id=s.id,
                        pyfiji_ms=py_r.wall_ms,
                        ij1_in_jvm_ms=ij_ms,
                        parity_ok=True,
                        parity_detail=detail,
                        match_kind="tolerance" if within_tol else "exact",
                    )
                )

    return rows, jvm_total_ms, None


# ===================================================================== option-consumption hooks

def install_option_consumption_hooks(keys_seen: set[str]) -> Callable[[], None]:
    """Record every option key a dialog looks up into `keys_seen`; return a `restore()`.

    The two doors an ij1 option goes through are `macro.get_value` (the macro
    recorder's `key=value` string) and `generic_dialog.is_match` (a dialog label
    compared against one). A step that claims to honour `radius=4` but never asks
    for `radius` has not honoured it, which is what grading `options-unverified`
    rather than `pass` rests on.
    """
    from pyfiji.ij1 import generic_dialog, macro

    orig_get = macro.get_value

    def get_value(options, key, default_value):
        try:
            keys_seen.add(macro.trim_key(key))
        except Exception:
            keys_seen.add(str(key).split(" ")[0].lower())
        return orig_get(options, key, default_value)
    macro.get_value = get_value

    orig_match = generic_dialog.is_match

    def is_match(s1, s2):
        keys_seen.add(s2.strip().lower())
        return orig_match(s1, s2)
    generic_dialog.is_match = is_match

    def restore() -> None:
        macro.get_value = orig_get
        generic_dialog.is_match = orig_match

    return restore


@contextlib.contextmanager
def track_option_consumption(keys_seen: set[str] | None = None) -> Iterator[set[str]]:
    """Scoped `install_option_consumption_hooks`, yielding the set being filled."""
    if keys_seen is None:
        keys_seen = set()
    restore = install_option_consumption_hooks(keys_seen)
    try:
        yield keys_seen
    finally:
        restore()


# ===================================================================== macro-passthrough guard

class MacroPassthroughError(RuntimeError):
    """A graded Python script handed its work back to the ij1 macro interpreter."""


#: The six real entry points, by `(module, class, method)`. Spelled snake_case
#: because that is what exists: `ij/scripting.py`'s `runMacro` is a shim that calls
#: `IJ.run_macro`, so hooking the class catches the camelCase caller too, late-bound.
_PASSTHROUGH_ENTRY_POINTS = (
    ("pyfiji.ij1.ij", "Ij", "run_macro"),
    ("pyfiji.ij1.ij", "Ij", "run_macro_file"),
    ("pyfiji.ij1.interpreter", "Interpreter", "run"),
    ("pyfiji.ij1.interpreter", "Interpreter", "run_batch_macro"),
    ("pyfiji.ij1.macro_runner", "Macro_Runner", "run_macro"),
    ("pyfiji.ij1.macro_runner", "Macro_Runner", "run_macro_file"),
)

#: What `scan_python_for_macro_passthrough` refuses by name. Both spellings of each
#: door, plus the interpreter itself — constructing one is the long way round to the
#: same cheat.
_PASSTHROUGH_CALLEES = frozenset({
    "runMacro",
    "runMacroFile",
    "run_macro",
    "run_macro_file",
    "runBatchMacro",
    "run_batch_macro",
    "Interpreter",
})


@contextlib.contextmanager
def guard_no_macro_passthrough() -> Iterator[None]:
    """Make every ij1 macro entry point raise `MacroPassthroughError` for the duration.

    Family B's anti-gaming guard. A Python script asked to reimplement a workflow
    scores nothing for calling `IJ.runMacro(theMacro)`; inside this block the call
    raises instead. Every hook is restored in `finally`, including on the exception
    path, because the hooks are installed on shared ij1 classes.
    """
    import importlib

    installed: list[tuple[type, str, object]] = []
    try:
        for module_name, class_name, method in _PASSTHROUGH_ENTRY_POINTS:
            mod = importlib.import_module(module_name)
            cls = getattr(mod, class_name, None)
            if cls is None or method not in cls.__dict__:
                continue
            original = cls.__dict__[method]
            installed.append((cls, method, original))

            def _blocked(*args, _where=f"{class_name}.{method}", **kwargs):
                raise MacroPassthroughError(
                    f"{_where} was called inside guard_no_macro_passthrough(): a graded "
                    f"Python script may not delegate back to the ImageJ macro interpreter"
                )

            setattr(cls, method, _blocked)
        yield
    finally:
        for cls, method, original in installed:
            setattr(cls, method, original)


def scan_python_for_macro_passthrough(source: str) -> list[str]:
    """Statically flag every call in `source` that hands work back to the macro interpreter.

    Returns a list of human-readable violations, empty when the script is clean.
    A syntax error is itself reported rather than raised: the caller is grading, not
    importing, and wants one list of reasons.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"line {exc.lineno or 0}: source does not parse: {exc.msg}"]

    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute):
            name, shown = func.attr, f"{ast.unparse(func)}(...)"
        elif isinstance(func, ast.Name):
            name, shown = func.id, f"{func.id}(...)"
        else:
            continue
        if name in _PASSTHROUGH_CALLEES:
            violations.append(f"line {node.lineno}: macro passthrough via {shown}")
    return violations


def assert_no_pyside6_imported() -> None:
    """Raise `AssertionError` if `PySide6` reached `sys.modules` in this process."""
    leaked = sorted(m for m in sys.modules if m == "PySide6" or m.startswith("PySide6."))
    if leaked:
        raise AssertionError(
            "a display-free run imported PySide6: " + ", ".join(leaked[:8])
            + (f" (+{len(leaked) - 8} more)" if len(leaked) > 8 else "")
        )


# ===================================================================== versioned data contracts

#: One version for three documents — metric grammar, template manifest, result
#: report — so a mixed payload is never three questions.
CONTRACT_SCHEMA_VERSION = "1.0"

#: How a template's expected answer was established. `imagej-verified` means a real
#: ImageJ run produced it, `generator-anchored` means the synthetic generator knows
#: it by construction, and `fijera-trusted` means only this port has ever said so.
EVIDENCE_TIERS = frozenset({"imagej-verified", "generator-anchored", "fijera-trusted"})

#: Every grade a template run can end in. `options-unverified` and `env_error` are
#: outcomes, not errors in the harness: the first is what the option hooks catch,
#: the second is a machine that could not run the thing at all.
OUTCOME_KINDS = frozenset({
    "pass",
    "wrong",
    "refused",
    "absent",
    "error",
    "blocked",
    "options-unverified",
    "env_error",
})

_FAMILIES = frozenset({"A", "B", "C"})
_SOURCE_SPLITS = frozenset({"public-derived", "fresh-heldout"})
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

#: The five fields that make a result report re-runnable by somebody else.
PIN_FIELDS = ("fijera_version", "harness_version", "template_hash", "evidence_tier", "release_date")


@dataclasses.dataclass(frozen=True)
class PinQuintuple:
    """What a score has to name before it means anything to a second reader."""

    fijera_version: str
    harness_version: str
    template_hash: str
    evidence_tier: str
    release_date: str

    def as_dict(self) -> dict[str, str]:
        return dataclasses.asdict(self)


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _is_iso_date(value: object) -> bool:
    if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def validate_metric_lines(lines: list[str]) -> list[str]:
    """Check a macro's output against the `METRIC key=value` grammar.

    A line that *starts* with `METRIC` and does not match is a violation rather than
    a line to skip — a typo'd metric that parses as prose is exactly the failure this
    exists to catch, because `parse_metrics` would silently drop it and the grade
    would read as a missing measurement.
    """
    violations: list[str] = []
    seen: dict[str, str] = {}
    for index, line in enumerate(lines, start=1):
        for sub in str(line).splitlines():
            text = sub.strip()
            if not text.startswith("METRIC"):
                continue
            m = _METRIC_RE.match(text)
            if m is None:
                violations.append(f"line {index}: malformed METRIC line: {text!r}")
                continue
            key, value = m.group(1), m.group(2).strip()
            if key in seen and seen[key] != value:
                violations.append(
                    f"line {index}: duplicate metric {key!r} with conflicting values "
                    f"{seen[key]!r} and {value!r}"
                )
            seen[key] = value

    parsed = parse_metrics(lines)
    if parsed != seen:
        violations.append(
            f"METRIC round-trip disagrees: grammar read {sorted(seen)} but "
            f"parse_metrics read {sorted(parsed)}"
        )
    return violations


def validate_template_manifest(manifest: dict) -> list[str]:
    """Check one template manifest against contract v1.0; return every violation.

    Unknown keys are tolerated: a manifest written by a later harness must stay
    readable here, and the fields this version knows are the fields it grades.
    """
    if not isinstance(manifest, dict):
        return [f"manifest must be a dict, got {type(manifest).__name__}"]

    out: list[str] = []
    version = manifest.get("schema_version")
    if version != CONTRACT_SCHEMA_VERSION:
        out.append(f"schema_version must be {CONTRACT_SCHEMA_VERSION!r}, got {version!r}")
    if not _is_nonempty_str(manifest.get("template_id")):
        out.append(f"template_id must be a non-empty str, got {manifest.get('template_id')!r}")
    if manifest.get("family") not in _FAMILIES:
        out.append(f"family must be one of {sorted(_FAMILIES)}, got {manifest.get('family')!r}")

    generator = manifest.get("generator")
    if not isinstance(generator, dict):
        out.append(f"generator must be a dict, got {type(generator).__name__}")
    elif not _is_nonempty_str(generator.get("name")):
        out.append(f"generator.name must be a non-empty str, got {generator.get('name')!r}")

    if not _is_nonempty_str(manifest.get("nl_spec")):
        out.append("nl_spec must be a non-empty str")
    if manifest.get("evidence_tier") not in EVIDENCE_TIERS:
        out.append(
            f"evidence_tier must be one of {sorted(EVIDENCE_TIERS)}, "
            f"got {manifest.get('evidence_tier')!r}"
        )
    if not _is_iso_date(manifest.get("release_date")):
        out.append(f"release_date must be ISO YYYY-MM-DD, got {manifest.get('release_date')!r}")
    if manifest.get("source_split") not in _SOURCE_SPLITS:
        out.append(
            f"source_split must be one of {sorted(_SOURCE_SPLITS)}, "
            f"got {manifest.get('source_split')!r}"
        )

    if "compare_keys" in manifest:
        keys = manifest["compare_keys"]
        if not isinstance(keys, (list, tuple)) or not all(_is_nonempty_str(k) for k in keys):
            out.append(f"compare_keys must be a list of non-empty str, got {keys!r}")
    if "compare_tol" in manifest:
        tol = manifest["compare_tol"]
        if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol <= 0:
            out.append(f"compare_tol must be a number > 0, got {tol!r}")
    if "edit_distance_cap" in manifest:
        cap = manifest["edit_distance_cap"]
        if isinstance(cap, bool) or not isinstance(cap, int) or cap < 0:
            out.append(f"edit_distance_cap must be an int >= 0, got {cap!r}")

    return out


def validate_result_report(report: dict) -> list[str]:
    """Check a result report against contract v1.0; return every violation.

    The pin quintuple is mandatory and checked field by field rather than as a
    group, because "the pin is wrong" is not a sentence anybody can act on.
    """
    if not isinstance(report, dict):
        return [f"report must be a dict, got {type(report).__name__}"]

    out: list[str] = []
    version = report.get("schema_version")
    if version != CONTRACT_SCHEMA_VERSION:
        out.append(f"schema_version must be {CONTRACT_SCHEMA_VERSION!r}, got {version!r}")

    for field in PIN_FIELDS:
        if field not in report:
            out.append(f"pin quintuple is missing {field!r}")
        elif not _is_nonempty_str(report[field]):
            out.append(f"{field} must be a non-empty str, got {report[field]!r}")
    if _is_nonempty_str(report.get("evidence_tier")) and report["evidence_tier"] not in EVIDENCE_TIERS:
        out.append(
            f"evidence_tier must be one of {sorted(EVIDENCE_TIERS)}, "
            f"got {report['evidence_tier']!r}"
        )
    if "release_date" in report and not _is_iso_date(report.get("release_date")):
        out.append(f"release_date must be ISO YYYY-MM-DD, got {report.get('release_date')!r}")

    results = report.get("results")
    if not isinstance(results, list):
        out.append(f"results must be a list, got {type(results).__name__}")
        return out

    for i, row in enumerate(results):
        where = f"results[{i}]"
        if not isinstance(row, dict):
            out.append(f"{where} must be a dict, got {type(row).__name__}")
            continue
        if not _is_nonempty_str(row.get("template_id")):
            out.append(f"{where}.template_id must be a non-empty str, got {row.get('template_id')!r}")
        seed = row.get("seed")
        if isinstance(seed, bool) or not isinstance(seed, int):
            out.append(f"{where}.seed must be an int, got {seed!r}")
        if row.get("outcome") not in OUTCOME_KINDS:
            out.append(
                f"{where}.outcome must be one of {sorted(OUTCOME_KINDS)}, got {row.get('outcome')!r}"
            )
        if not isinstance(row.get("metrics"), dict):
            out.append(f"{where}.metrics must be a dict, got {type(row.get('metrics')).__name__}")
        if "wall_ms" in row:
            wall = row["wall_ms"]
            if isinstance(wall, bool) or not isinstance(wall, (int, float)) or wall < 0:
                out.append(f"{where}.wall_ms must be a number >= 0, got {wall!r}")
        if "detail" in row and not isinstance(row["detail"], str):
            out.append(f"{where}.detail must be a str, got {row['detail']!r}")

    return out
