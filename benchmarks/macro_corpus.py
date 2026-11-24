"""Real-world 25-macro ImageJ (.ijm) community corpus & benchmark harness.

Runs 25 realistic bioimaging workflows written in ImageJ's macro language (.ijm)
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
from typing import Callable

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
        WindowManager.add_window(self)
        WindowManager.set_window(self)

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
    """Install headless PyFiji hooks and isolate prefs directory.

    Re-attaches `text_window` and `image_plus` show listeners whenever cleared
    (e.g., by pytest's per-test autouse fixtures in `tests/conftest.py`).
    """
    global _RUNTIME_INSTALLED, _PREFS_TMPDIR

    from pyfiji import ext
    from pyfiji.ij1 import image_plus, interpreter, prefs, text_window
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_canvas import ImageCanvas
    from pyfiji.ij1.image_window import ImageWindow
    from pyfiji.ij1.window_manager import WindowManager

    if not _RUNTIME_INSTALLED:
        if prefs._pyfiji_prefs_dir_override is None:
            _PREFS_TMPDIR = tempfile.TemporaryDirectory(prefix="pyfiji_macro_prefs_")
            prefs.set_pyfiji_prefs_dir(pathlib.Path(_PREFS_TMPDIR.name))
        ext.install(None)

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


def reset_pyfiji_state() -> None:
    """Clean all per-macro ImageJ state between runs for strict isolation."""
    from pyfiji.ij1 import (
        analyzer,
        interpreter,
        macro,
        macro_builtins_array_table,
        measurements as M,
        roi_manager as rm_mod,
    )
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    _LOG_CAPTURE.clear()
    _MACRO_ERRORS.clear()
    IJ.set_text_panel(None)

    interpreter.Interpreter.set_batch_mode(False)
    macro.set_options(None)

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

    rm = rm_mod.get_roi_manager()
    if rm is not None:
        rm.reset()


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
    check: Callable[["MacroRunResult"], tuple[bool, str]]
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


# ===================================================================== 25 realistic community macros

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
    for (cx, cy, rad, _), inten in zip(centers, intensities):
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
    yy, xx = np.mgrid[0:64, 0:96]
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
)


# ===================================================================== PyFiji runner

def run_single_macro(
    spec: MacroSpec,
    *,
    measure_memory: bool = True,
) -> MacroRunResult:
    """Run one MacroSpec in an isolated temporary directory inside PyFiji."""
    ensure_headless_pyfiji()
    from pyfiji.ij1.interpreter import Interpreter

    with tempfile.TemporaryDirectory(prefix=f"pyfiji_{spec.id}_") as td:
        workdir = pathlib.Path(td)
        spec.setup(workdir)
        src = spec.ijm.replace("{WORKDIR}", str(workdir).replace("\\", "/"))

        # Pass 1: clean wall-clock timing (no tracemalloc slowdown)
        reset_pyfiji_state()
        t0 = time.perf_counter()
        exc_err: str | None = None
        try:
            Interpreter().run(src)
        except Exception as exc:  # noqa: BLE001
            exc_err = f"{type(exc).__name__}: {exc}"
        wall_ms = (time.perf_counter() - t0) * 1000.0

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
            except Exception as exc:  # noqa: BLE001
                passed = False
                detail = f"check failed: {type(exc).__name__}: {exc}"

        peak_kb: float | None = None
        if measure_memory:
            with tempfile.TemporaryDirectory(prefix=f"pyfiji_mem_{spec.id}_") as td_mem:
                mem_dir = pathlib.Path(td_mem)
                spec.setup(mem_dir)
                mem_src = spec.ijm.replace("{WORKDIR}", str(mem_dir).replace("\\", "/"))
                reset_pyfiji_state()
                tracemalloc.start()
                try:
                    Interpreter().run(mem_src)
                except Exception:
                    pass
                _, peak_bytes = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                peak_kb = peak_bytes / 1024.0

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
        "Fire": "ij.plugin.LutLoader(\"fire\")"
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
    parser = argparse.ArgumentParser(description="Run the 25-macro PyFiji bioimaging corpus.")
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
