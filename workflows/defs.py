"""PyFiji workflow scoreboard -- the workflows, as data.

Each workflow is a dict: ``{"name", "setup": fn(ctx), "steps": [step, ...]}``.
Each step is a dict made by `S(...)`:

    name      what a user would call the step
    label     ImageJ menu label (exact, trailing spaces included) -- a *command* step
    options   ImageJ macro options; ``{tmp}`` is replaced by the workflow's temp dir
    api       fn(ctx) -- an *API* step: the display-free equivalent of a mouse action,
              or a script door; `api_desc` says which
    pre       fn(ctx) -- put the state where the step expects it (select an image, make a
              selection). Raising `Blocked` means an earlier step left nothing to work on.
    check     fn(ctx, before) -> (ok, observed). `before` is the snapshot taken just
              before the step (see run.snapshot). A check must prove the step DID
              something: an unchanged image never passes.
    expect    one line: what the check expects
    fallback  fn(ctx) -- if the step did not pass, put the state where it would have left
              it, so the steps after it are graded on their own merits. Never changes this
              step's outcome; the runner notes "fallback applied" on it.
    flags     subset of {"needs-network", "ungraded", "options-unverified", "declared"}
    timeout   seconds (default 30)

Plain data plus small functions.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import zipfile

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPECIMENS = ROOT / "docs" / "wayfinder" / "tiff-specimens"
_VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
VENV_PY = _VENV_PY if _VENV_PY.exists() else pathlib.Path(sys.executable)


class Blocked(Exception):
    """A precondition an earlier step should have produced is missing."""


def S(name, label=None, options="", api=None, api_desc="", pre=None, check=None,
      expect="", fallback=None, flags=(), timeout=30):
    return dict(name=name, label=label, options=options, api=api, api_desc=api_desc,
                pre=pre, check=check, expect=expect, fallback=fallback,
                flags=tuple(flags), timeout=timeout)


# ===================================================================== synthetic inputs
def blobs(seed=0, n=40, size=256, rings=0, pairs=0, noise=4.0, h=None):
    """Gaussian blobs on noise, float64, roughly 0..255. Optional rings (which leave a
    hole after thresholding) and touching pairs (which watershed should cut)."""
    rng = np.random.default_rng(seed)
    hh = size if h is None else h
    yy, xx = np.mgrid[0:hh, 0:size]
    img = np.zeros((hh, size))
    for _ in range(n):
        cx, cy = rng.uniform(12, size - 12), rng.uniform(12, hh - 12)
        r = rng.uniform(3, 6)
        img += 200 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))
    for _ in range(rings):
        cx, cy = rng.uniform(25, size - 25), rng.uniform(25, hh - 25)
        d = np.hypot(xx - cx, yy - cy)
        img += 220 * np.exp(-((d - 12) ** 2) / (2 * 2.0 ** 2))
    for _ in range(pairs):
        cx, cy = rng.uniform(30, size - 30), rng.uniform(30, hh - 30)
        for dx in (-6.5, 6.5):
            img += 220 * np.exp(-((xx - cx - dx) ** 2 + (yy - cy) ** 2) / (2 * 4.5 ** 2))
    img += rng.normal(0, noise, img.shape)
    return np.clip(img, 0, 255)


def u8(a):
    return np.clip(np.round(a), 0, 255).astype(np.uint8)


def ramp(h, w, dtype=np.uint8, k=(3, 5)):
    yy, xx = np.mgrid[0:h, 0:w]
    a = (xx * k[0] + yy * k[1])
    if dtype == np.uint8:
        return (a % 256).astype(np.uint8)
    if dtype == np.uint16:
        return (a * 37 % 65536).astype(np.uint16)
    return (a * 0.37 - 5.5).astype(np.float32)


def rgb_image(h=96, w=128):
    return np.stack([u8(blobs(1, 20, w, h=h)), u8(blobs(2, 20, w, h=h)),
                     u8(blobs(3, 20, w, h=h))], axis=-1)


# ===================================================================== independent maths
def components(mask, conn=8):
    """Count connected components of a boolean mask, by flood fill (no PyFiji code)."""
    m = np.asarray(mask, bool)
    seen = np.zeros_like(m)
    H, W = m.shape
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)] if conn == 8 \
        else [(-1, 0), (1, 0), (0, -1), (0, 1)]
    n = 0
    for y, x in zip(*np.nonzero(m), strict=False):
        if seen[y, x]:
            continue
        n += 1
        stack = [(y, x)]
        seen[y, x] = True
        while stack:
            a, b = stack.pop()
            for da, db in nb:
                c, d = a + da, b + db
                if 0 <= c < H and 0 <= d < W and m[c, d] and not seen[c, d]:
                    seen[c, d] = True
                    stack.append((c, d))
    return n


def fill_holes(fg):
    """Background 4-connected to the border stays background; everything else is fg."""
    fg = np.asarray(fg, bool)
    H, W = fg.shape
    outside = np.zeros_like(fg)
    stack = [(y, x) for y in range(H) for x in (0, W - 1) if not fg[y, x]]
    stack += [(y, x) for x in range(W) for y in (0, H - 1) if not fg[y, x]]
    for y, x in stack:
        outside[y, x] = True
    while stack:
        a, b = stack.pop()
        for c, d in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
            if 0 <= c < H and 0 <= d < W and not fg[c, d] and not outside[c, d]:
                outside[c, d] = True
                stack.append((c, d))
    return ~outside


def mean3(a):
    """3x3 mean, interior only (edges cropped by one pixel)."""
    a = a.astype(np.float64)
    s = sum(a[1 + dy:a.shape[0] - 1 + dy, 1 + dx:a.shape[1] - 1 + dx]
            for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    return s / 9.0


# ===================================================================== PyFiji access
def _wm():
    from pyfiji.ij1.window_manager import WindowManager
    return WindowManager


def cur():
    return _wm().current_image


def img(title):
    return _wm().get_image_by_title(title)


def titles():
    return tuple(_wm().get_image_titles())


def select(title):
    """API: the display-free equivalent of clicking an image window."""
    imp = img(title)
    if imp is None:
        raise Blocked(f"no image titled {title!r} (open: {titles()})")
    from pyfiji.ij1.ij import IJ
    IJ.select_window(imp.id)            # IJ.selectWindow(int), the batch-mode arm
    return imp


def show(title, arr, rgb=False, window=False, **kw):
    """Setup: put a numpy array on screen as an image (not graded)."""
    from pyfiji.ij1 import macro
    from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
    if rgb:
        from pyfiji.ij1.color_processor import pack_rgb
        imp = ImagePlus.from_array(title, pack_rgb(np.asarray(arr)), image_type=COLOR_RGB, **kw)
    else:
        imp = ImagePlus.from_array(title, np.asarray(arr), **kw)
    if window:
        prev = macro.batch_mode
        macro.batch_mode = False
        try:
            imp.show()
        finally:
            macro.batch_mode = prev
    else:
        imp.show()
    return imp


def px(imp, all_planes=False):
    """Pixels as numpy: (H,W) for one plane, (N,H,W) for a stack; RGB gets a trailing 3."""
    if imp is None:
        return None
    a = np.asarray(imp.planes.array)
    H, W = a.shape[-2], a.shape[-1]
    a = a.reshape(-1, H, W)
    if a.shape[0] == 1 and not all_planes:
        a = a[0]
    if imp.bit_depth() == 24:
        a = a.astype(np.uint32)
        a = np.stack([(a >> 16) & 255, (a >> 8) & 255, a & 255], axis=-1).astype(np.uint8)
    return a.copy()


def rt():
    from pyfiji.ij1 import analyzer
    return analyzer.get_results_table()


def nres():
    t = rt()
    return t.size() if t is not None else 0


def col(name, row=-1):
    t = rt()
    n = t.size()
    if not t.column_exists(name):
        raise KeyError(f"no {name!r} column (headings {t.get_headings()!r})")
    return float(t.get_value(name, n + row if row < 0 else row))


def roi_type(imp=None):
    imp = imp or cur()
    r = None if imp is None else imp.roi
    return None if r is None else r.type


def mk_roi(kind, *a):
    from pyfiji.ij1 import roi as R
    if kind == "rect":
        x, y, w, h = a
        return R.Roi(x, y, w, h)
    if kind == "oval":
        x, y, w, h = a
        r = R.Roi(x, y, w, h)
        r.type = R.OVAL
        return r
    if kind in ("poly", "free"):
        xs, ys = a
        x0, y0 = min(xs), min(ys)
        return R.Roi(x0, y0, max(xs) - x0, max(ys) - y0,
                     type=R.POLYGON if kind == "poly" else R.FREEROI, xs=tuple(xs), ys=tuple(ys))
    if kind == "line":
        x1, y1, x2, y2 = a
        return R.Roi(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1), type=R.LINE,
                     bounds=(float(x1), float(y1), float(x2), float(y2)))
    raise ValueError(kind)


def set_roi(kind, *a, title=None):
    """API: the display-free equivalent of dragging a selection."""
    imp = select(title) if title else cur()
    if imp is None:
        raise Blocked("no current image")
    imp.set_roi(mk_roi(kind, *a))
    return imp


def kill_roi(title=None):
    imp = select(title) if title else cur()
    if imp is not None and imp.roi is not None:
        imp.delete_roi()


def roi_manager():
    from pyfiji.ij1 import roi_manager as m
    return m.get_roi_manager()


def run_macro(src):
    """Run macro source the way a display-free macro is written: in batch mode. A top-level
    macro starts with batch mode OFF (Interpreter.run_program, ij1's :151), and headless a
    non-batch newImage lands in no image list at all, so the prefix is not optional."""
    from pyfiji.ij1.interpreter import Interpreter
    return Interpreter().run("setBatchMode(true); " + src)


def ROI():
    from pyfiji.ij1 import roi as R
    return R


# ===================================================================== check helpers
def ok(cond, observed):
    return bool(cond), str(observed)


def same_image(b):
    imp = cur()
    if imp is None:
        return None, "no current image"
    if imp.id != b["id"]:
        return None, f"current image changed from {b['title']!r} to {imp.title!r}"
    return imp, ""


def changed(b, extra=None):
    """The current image is the same image and its pixels differ."""
    imp, why = same_image(b)
    if imp is None:
        return False, why
    a = px(imp)
    if b["px"] is not None and a.shape == b["px"].shape and np.array_equal(a, b["px"]):
        return False, "pixels unchanged"
    if extra is not None:
        return extra(imp, a)
    return True, f"pixels changed ({imp.title}, {imp.bit_depth()}-bit)"


def equals(b, fn, tol=0, what="expected"):
    """Same image, pixels == fn(before pixels) within tol."""
    imp, why = same_image(b)
    if imp is None:
        return False, why
    a = px(imp).astype(np.float64)
    e = np.asarray(fn(b["px"].astype(np.float64)), np.float64)
    if a.shape != e.shape:
        return False, f"shape {a.shape} != {what} {e.shape}"
    if b["px"].shape == a.shape and np.array_equal(px(imp), b["px"]) and not np.array_equal(e, b["px"]):
        return False, "pixels unchanged"
    d = float(np.nanmax(np.abs(a - e))) if a.size else 0.0
    return d <= tol, f"max |diff| vs {what} = {d:.4g} (tol {tol})"


def new_image(b, pred=None, title_has=None):
    """A new image is current (id not seen before the step)."""
    imp = cur()
    if imp is None:
        return False, "no current image"
    if imp.id in b["ids"]:
        return False, f"no new image; current is {imp.title!r}"
    if title_has and title_has not in imp.title:
        return False, f"new image {imp.title!r} lacks {title_has!r}"
    if pred is not None:
        return pred(imp)
    return True, f"new image {imp.title!r} {imp.width}x{imp.height}x{imp.stack_size()} {imp.bit_depth()}-bit"


def any_new_image(b, title_has=None):
    """Some image appeared (not necessarily current)."""
    new = [t for t in titles() if t not in b["titles"]]
    c = cur()
    if c is not None and c.id not in b["ids"] and c.title not in new:
        new.append(c.title + " (current, not in the image list)")
    if title_has:
        new = [t for t in new if title_has in t]
    return ok(new, f"new images: {new}" if new else f"no new image (open: {titles()})")


def file_ok(path, minsize=1):
    p = pathlib.Path(path)
    if not p.exists():
        return False, f"{p.name} not written"
    return p.stat().st_size >= minsize, f"{p.name} {p.stat().st_size} bytes"


def results_grew(b, n=1, colname=None, pred=None):
    k = nres()
    if k < b["nres"] + n:
        return False, f"results rows {b['nres']} -> {k}"
    if colname:
        v = col(colname)
        if pred is not None:
            return pred(v)
        return True, f"rows {b['nres']} -> {k}, {colname}={v:.4g}"
    return True, f"rows {b['nres']} -> {k}"


def tmp(ctx, name):
    return str(ctx.tmp / name)


# =============================================================================
# 1. Count particles
# =============================================================================
def _w1_setup(ctx):
    base = blobs(seed=11, n=30, size=256, rings=4, pairs=4)
    a16 = (base * 120 + 800 + np.random.default_rng(5).normal(0, 60, base.shape))
    show("cells.tif", np.clip(a16, 0, 65535).astype(np.uint16))
    ctx.store["w1_title"] = "cells.tif"


def _w1_threshold(method):
    def go(ctx):
        from pyfiji.ij1.ij import IJ
        IJ.set_auto_threshold(cur(), method)
    return go


def _thr_check(ctx, b):
    imp = cur()
    lo, hi = imp.min_threshold, imp.max_threshold
    return ok(imp.is_threshold() and lo > 0 and hi >= lo, f"is_threshold={imp.is_threshold()} range={lo:g}-{hi:g}")


def _mask_from_threshold_check(ctx, b):
    imp, why = same_image(b)
    if imp is None:
        return False, why
    a = px(imp)
    vals = set(np.unique(a).tolist())
    if not vals <= {0, 255} or imp.bit_depth() != 8:
        return False, f"not a binary 8-bit image: {imp.bit_depth()}-bit values {sorted(vals)[:6]}"
    lo, hi = b["thr"]
    if lo is None or lo < 0:
        return False, "no threshold was set before the step"
    want = (b["px"] >= lo) & (b["px"] <= hi)
    got = a == 255
    diff = int((want != got).sum())
    return diff == 0, f"{int(got.sum())} fg px; {diff} px differ from threshold {lo:g}-{hi:g}"


def _mask_fallback(ctx):
    """Fallback for Convert to Mask: the numpy mask of the threshold, as a new image."""
    b = ctx.last_before
    lo, hi = b["thr"]
    if lo is None or lo < 0:
        lo = float(np.percentile(b["px"], 80))
        hi = float(b["px"].max())
    m = np.where((b["px"] >= lo) & (b["px"] <= hi), 255, 0).astype(np.uint8)
    show("mask-fallback", m)


def _fill_check(ctx, b):
    imp, why = same_image(b)
    if imp is None:
        return False, why
    before = b["px"] == 255
    want = fill_holes(before)
    holes = int(want.sum() - before.sum())
    got = px(imp) == 255
    diff = int((got != want).sum())
    if holes == 0:
        return False, "input had no holes, so the check cannot tell (input design failed)"
    return diff == 0, f"{holes} hole px expected filled; {diff} px differ from independent fill"


def _watershed_check(ctx, b):
    imp, why = same_image(b)
    if imp is None:
        return False, why
    before = b["px"] == 255
    got = px(imp) == 255
    n0, n1 = components(before), components(got)
    removed = int(before.sum() - got.sum())
    subset = not (got & ~before).any()
    return ok(n1 > n0 and subset and 0 < removed < 0.1 * before.sum(),
              f"components {n0} -> {n1}, {removed} px cut, subset={subset}")


def _setmeas_check(ctx, b):
    from pyfiji.ij1 import analyzer, measurements as M
    want = M.AREA | M.MEAN | M.MIN_MAX | M.CENTROID | M.PERIMETER | M.SHAPE_DESCRIPTORS
    got = analyzer.get_measurements()
    return ok(got & want == want, f"measurements bits {got} (want {want} set)")


def _particles_check(ctx, b):
    imp = cur()
    if imp is None:
        return False, "no image"
    target = img(ctx.store.get("mask_title", "cells.tif")) or imp
    m = px(target) == 255
    want = components(m, 8)
    n = nres()
    return ok(n == want and n > 0, f"results rows {n}, independent 8-connected count {want}")


def _csv_check(path):
    def c(ctx, b):
        p = pathlib.Path(tmp(ctx, path))
        if not p.exists():
            return False, "file not written"
        lines = [ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        n = nres()
        return ok(len(lines) - 1 == n and n > 0, f"{len(lines) - 1} data lines, table has {n} rows; header {lines[0][:60]!r}")
    return c


def _ensure_results(ctx):
    """Setup: if particle analysis left the table empty, put two rows in through the
    ResultsTable API so the save is graded on its own (noted as a fallback)."""
    select(ctx.store["w1_title"])
    if nres() == 0:
        t = rt()
        for v in (1.0, 2.0):
            t.increment_counter()
            t.add_value("Area", v)
        ctx.store["results_fallback"] = True


def _tiff_check(path, title=None):
    def c(ctx, b):
        import tifffile
        p = pathlib.Path(tmp(ctx, path))
        if not p.exists():
            return False, "file not written"
        got = tifffile.imread(str(p))
        imp = img(title) if title else cur()
        want = px(imp)
        return ok(got.shape == want.shape and np.array_equal(got, want),
                  f"tifffile reads {got.shape} {got.dtype}; equal={got.shape == want.shape and np.array_equal(got, want)}")
    return c


W1 = dict(name="Count particles", setup=_w1_setup, steps=[
    S("Open Samples > Blobs (the textbook input; synthetic used instead)", "Blobs (25K)", flags=("needs-network",),
      expect="declared, not run"),
    S("8-bit", "8-bit", check=lambda c, b: (lambda imp: ok(imp.bit_depth() == 8 and imp.id == b["id"] and px(imp).max() > 100,
                                                          f"{imp.bit_depth()}-bit, max {px(imp).max()}"))(cur()),
      expect="same image, 8-bit, contrast kept"),
    S("Subtract Background", "Subtract Background...", "rolling=50",
      check=lambda c, b: changed(b, lambda imp, a: ok(a.mean() < b["px"].mean(), f"mean {b['px'].mean():.1f} -> {a.mean():.1f}")),
      expect="pixels change and the mean falls"),
    S("Gaussian Blur", "Gaussian Blur...", "sigma=2",
      check=lambda c, b: changed(b, lambda imp, a: ok(a.std() < b["px"].std(), f"std {b['px'].std():.2f} -> {a.std():.2f}")),
      expect="pixels change and the std falls"),
    S("Image>Adjust>Auto Threshold (Fiji's plugin) Otsu", "Auto Threshold", "method=Otsu white",
      check=_thr_check, expect="a threshold is set"),
    S("Auto-threshold Otsu dark", api=_w1_threshold("Otsu dark"),
      api_desc="IJ.setAutoThreshold(imp, 'Otsu dark') -- what Image>Adjust>Threshold's Auto does",
      check=_thr_check, expect="a threshold is set", fallback=_w1_threshold("Default dark")),
    S("Convert to Mask", "Convert to Mask", "",
      check=_mask_from_threshold_check, expect="binary 0/255, fg == pixels inside the threshold",
      fallback=_mask_fallback),
    S("Fill Holes", "Fill Holes", check=_fill_check, expect="equals an independent hole fill"),
    S("Watershed", "Watershed", check=_watershed_check, expect="more components, a few px cut"),
    S("Set Measurements", "Set Measurements...",
      "area mean min centroid perimeter shape redirect=None decimal=3",
      check=_setmeas_check, expect="AREA|MEAN|MIN_MAX|CENTROID|PERIMETER|SHAPE bits set"),
    S("Analyze Particles (display clear summarize add)", "Analyze Particles...",
      "size=0-Infinity display clear summarize add",
      check=_particles_check, expect="rows == independent 8-connected component count"),
    S("Analyze Particles (clear summarize, no display)", "Analyze Particles...",
      "size=0-Infinity clear summarize",
      check=_particles_check, expect="rows == independent 8-connected component count"),
    S("Analyze Particles (clear only)", "Analyze Particles...", "size=0-Infinity clear",
      check=_particles_check, expect="rows == independent 8-connected component count"),
    S("Save Results as CSV", "Results...", "save=[{tmp}/w1_results.csv]", pre=lambda c: _ensure_results(c),
      check=_csv_check("w1_results.csv"), expect="CSV with one line per results row"),
    S("Save mask as TIFF", "Tiff...", "save=[{tmp}/w1_mask.tif]",
      check=_tiff_check("w1_mask.tif"), expect="tifffile reads back identical pixels"),
])


# =============================================================================
# 2. Measure regions
# =============================================================================
REG = "regions.tif"


def _w2_setup(ctx):
    show(REG, u8(blobs(seed=21, n=40, size=256)), window=True)
    ctx.store["orig"] = px(img(REG))


def _measure_check(area=None, rel=0.0, mean_mask=None, length=None):
    def c(ctx, b):
        k = nres()
        if k != b["nres"] + 1:
            last = ""
            if k and rt().column_exists("Area"):
                last = f"; last row Area={col('Area'):g} (the earlier row was replaced, not appended)" if k == b["nres"] else ""
            return False, f"results rows {b['nres']} -> {k}{last}"
        bits = [f"rows {b['nres']}->{k}"]
        good = True
        if area is not None:
            a = col("Area")
            good &= abs(a - area) <= rel * area + 1e-9
            bits.append(f"Area {a:g} (want {area:g} +-{rel:.0%})")
        if mean_mask is not None:
            want = ctx.store["orig"][mean_mask(ctx)].mean()
            m = col("Mean")
            good &= abs(m - want) <= 1.5
            bits.append(f"Mean {m:.2f} (independent {want:.2f})")
        if length is not None:
            L = col("Length")
            good &= abs(L - length) <= 0.6
            bits.append(f"Length {L:.2f} (want {length:.2f})")
        return good, ", ".join(bits)
    return c


def _rect_mask(x, y, w, h):
    def m(ctx):
        z = np.zeros((256, 256), bool)
        z[y:y + h, x:x + w] = True
        return z
    return m


def _oval_mask(x, y, w, h):
    def m(ctx):
        yy, xx = np.mgrid[0:256, 0:256]
        return (((xx + .5 - x - w / 2) / (w / 2)) ** 2 + ((yy + .5 - y - h / 2) / (h / 2)) ** 2) <= 1
    return m


def _poly_mask(xs, ys):
    def m(ctx):
        from PIL import Image, ImageDraw
        im = Image.new("L", (256, 256), 0)
        ImageDraw.Draw(im).polygon(list(zip(xs, ys, strict=False)), fill=1)
        return np.asarray(im, bool)
    return m


TRI = ([30, 150, 80], [30, 40, 140])
ARROW = ([20, 120, 120, 160, 120, 120, 20], [60, 60, 30, 90, 150, 120, 120])   # concave


def _rm_count():
    rm = roi_manager()
    return 0 if rm is None else rm.get_count()


# The ROI Manager steps go through the macro door. Headless, a `RoiManager()` cannot be
# constructed at all (it wants ui/main_window's show_listener), and in ij1 batch mode the
# macro's `roiManager(...)` is exactly the door that reaches a hidden manager.
def _w2_rm_add(ctx):
    select(REG)
    run_macro('makeRectangle(20,30,100,80); roiManager("Add"); makeRectangle(60,60,40,40); roiManager("Add");')


def _w2_rm_measure(ctx):
    select(REG)
    run_macro('roiManager("Measure");')


def _w2_rm_save(ctx):
    select(REG)
    run_macro(f'roiManager("Save", "{tmp(ctx, "w2_rois.zip").replace(chr(92), "/")}");')


def _zip_check(ctx, b):
    p = pathlib.Path(tmp(ctx, "w2_rois.zip"))
    if not p.exists():
        return False, "zip not written"
    names = zipfile.ZipFile(p).namelist()
    n = _rm_count()
    return ok(len(names) == n and all(x.endswith(".roi") for x in names), f"{len(names)} entries, manager holds {n}")


def _ensure_rows(ctx):
    select(REG)
    if nres() == 0:
        t = rt()
        t.increment_counter()
        t.add_value("x", 1.0)


W2 = dict(name="Measure regions", setup=_w2_setup, steps=[
    S("Rectangle via Specify", "Specify...", "width=100 height=80 x=20 y=30",
      pre=lambda c: kill_roi(REG),
      check=lambda c, b: (lambda r: ok(r is not None and r.type == ROI().RECTANGLE and (r.x, r.y, r.width, r.height) == (20, 30, 100, 80),
                                       f"roi {None if r is None else (r.type, r.x, r.y, r.width, r.height)}"))(cur().roi),
      expect="RECTANGLE 20,30,100,80"),
    S("Measure rectangle", "Measure", check=_measure_check(8000, 0, _rect_mask(20, 30, 100, 80)),
      expect="one row, Area 8000, Mean == numpy mean"),
    S("Oval selection + Measure", "Measure", pre=lambda c: set_roi("oval", 40, 40, 60, 40, title=REG),
      check=_measure_check(np.pi * 30 * 20, 0.02, _oval_mask(40, 40, 60, 40)),
      expect="Area ~ pi*30*20 (2%), Mean ~ numpy"),
    S("Polygon selection + Measure", "Measure", pre=lambda c: set_roi("poly", *TRI, title=REG),
      check=_measure_check(0.5 * abs((150 - 30) * (140 - 30) - (80 - 30) * (40 - 30)), 0.04, _poly_mask(*TRI)),
      expect="Area ~ shoelace (4%), Mean ~ numpy"),
    S("Line selection + Measure", "Measure", pre=lambda c: set_roi("line", 10, 10, 200, 150, title=REG),
      check=_measure_check(length=float(np.hypot(190, 140))), expect="Length == hypot(190,140)"),
    S("Plot Profile on the line", "Plot Profile", pre=lambda c: set_roi("line", 10, 10, 200, 150, title=REG),
      check=lambda c, b: any_new_image(b), expect="a profile plot window/image appears"),
    S("Add to Manager", "Add to Manager", pre=lambda c: set_roi("rect", 20, 30, 100, 80, title=REG),
      check=lambda c, b: ok(_rm_count() == b["rm"] + 1, f"manager {b['rm']} -> {_rm_count()}"),
      expect="ROI Manager count +1"),
    S("Select All", "Select All", pre=lambda c: kill_roi(REG),
      check=lambda c, b: (lambda r: ok(r is not None and (r.x, r.y, r.width, r.height) == (0, 0, 256, 256), f"roi {r and (r.type, r.x, r.y, r.width, r.height)}"))(cur().roi),
      expect="rectangle covering the image"),
    S("Select None", "Select None", pre=lambda c: set_roi("rect", 20, 30, 100, 80, title=REG),
      check=lambda c, b: ok(cur().roi is None, f"roi after: {roi_type()}"), expect="no selection"),
    S("Make Inverse", "Make Inverse", pre=lambda c: set_roi("rect", 20, 30, 100, 80, title=REG),
      check=lambda c, b: ok(roi_type() == ROI().COMPOSITE, f"roi type {roi_type()} (COMPOSITE={ROI().COMPOSITE})"),
      expect="composite selection"),
    S("Enlarge", "Enlarge...", "enlarge=5", pre=lambda c: set_roi("rect", 20, 30, 100, 80, title=REG),
      check=lambda c, b: (lambda r: ok(r is not None and (r.x, r.y, r.width, r.height) == (15, 25, 110, 90), f"roi {r and (r.type, r.x, r.y, r.width, r.height)}"))(cur().roi),
      expect="rectangle 15,25,110,90"),
    S("Create Mask", "Create Mask", pre=lambda c: set_roi("rect", 20, 30, 100, 80, title=REG),
      check=lambda c, b: (lambda m: ok(m is not None and int((px(m) == 255).sum()) == 8000,
                                       f"Mask {'missing' if m is None else int((px(m) == 255).sum())} fg px"))(img("Mask")),
      expect="image 'Mask' with 8000 fg px"),
    S("Fit Ellipse", "Fit Ellipse", pre=lambda c: set_roi("poly", *TRI, title=REG),
      check=lambda c, b: ok(roi_type() not in (None, ROI().POLYGON), f"roi type {roi_type()}"),
      expect="selection replaced by an ellipse"),
    S("Convex Hull", "Convex Hull", pre=lambda c: set_roi("poly", *ARROW, title=REG),
      check=lambda c, b: (lambda r: ok(r is not None and r.type == ROI().POLYGON and len(r.xs) < 7, f"roi {r and (r.type, len(r.xs))} vertices"))(cur().roi),
      expect="polygon with fewer vertices than the concave arrow (7)"),
    S("Crop", "Crop", pre=lambda c: set_roi("rect", 20, 30, 100, 80, title=REG),
      check=lambda c, b: equals(b, lambda a: a[30:110, 20:120]), expect="pixels == the 100x80 crop"),
    S("Duplicate", "Duplicate...", "title=dup", pre=lambda c: kill_roi(REG),
      check=lambda c, b: new_image(b, lambda imp: ok(imp.title == "dup" and np.array_equal(px(imp), b["px"]), f"{imp.title!r} equal={np.array_equal(px(imp), b['px'])}")),
      expect="new image 'dup', same pixels"),
    S("ROI Manager: add two (Add [t])", api=_w2_rm_add, api_desc='macro makeRectangle + roiManager("Add"), twice -- the Add [t] button',
      check=lambda c, b: ok(_rm_count() == b["rm"] + 2, f"manager {b['rm']} -> {_rm_count()}"), expect="count +2"),
    S("ROI Manager: Measure all", api=_w2_rm_measure, api_desc='macro roiManager("Measure") -- the Measure button',
      check=lambda c, b: ok(nres() == b["nres"] + _rm_count() and _rm_count() > 0, f"rows {b['nres']} -> {nres()} for {_rm_count()} rois"),
      expect="one row per ROI"),
    S("ROI Manager: save as zip", api=_w2_rm_save, api_desc='macro roiManager("Save", path) -- the scripted door to More>>Save',
      check=_zip_check, expect="zip with one .roi per manager entry"),
    S("Clear Results", "Clear Results", pre=_ensure_rows,
      check=lambda c, b: ok(b["nres"] > 0 and nres() == 0, f"rows {b['nres']} -> {nres()}"), expect="table emptied"),
])


# =============================================================================
# 3. Stacks
# =============================================================================
STK = "stack.tif"


def _w3_setup(ctx):
    a = np.stack([(blobs(seed=s, n=15, size=128) * 40 + 200).astype(np.uint16) for s in range(10)])
    ctx.store["stack"] = a
    show(STK, a)
    small = np.stack([u8(blobs(seed=50 + s, n=8, size=48)) for s in range(10)])
    ctx.store["small"] = small


def _restack(ctx, title="stk2.tif"):
    """Setup: a fresh copy of the 10-slice stack (not graded)."""
    return show(title, ctx.store["stack"])


def _stack_eq(want_fn, title_has=None, tol=0.0):
    def c(ctx, b):
        def pred(imp):
            a = px(imp, all_planes=True)
            w = np.asarray(want_fn(ctx))
            if w.ndim == 2:
                w = w[None]
            if a.shape != w.shape:
                return False, f"{imp.title!r} shape {a.shape} != {w.shape}"
            d = float(np.abs(a.astype(np.float64) - w).max())
            return d <= tol, f"{imp.title!r} {a.shape} {imp.bit_depth()}-bit max|diff| {d:.3g} (tol {tol})"
        return new_image(b, pred, title_has)
    return c


def _only_split_images(ctx):
    """Setup: close every image except the ten Stack to Images made (the user would)."""
    split = ctx.store.get("split")
    if not split:
        raise Blocked("Stack to Images left no images")
    for t in titles():
        if t not in split:
            img(t).close()
    select(split[0])


def _write_seq(ctx):
    """Fallback: write the ten slices with tifffile so the import step is graded on its own."""
    import tifffile
    d = ctx.tmp / "seq"
    d.mkdir(exist_ok=True)
    for k, a in enumerate(ctx.store["stack"]):
        tifffile.imwrite(str(d / f"seq{k:04d}.tif"), a)


def _seq_files(ctx):
    d = ctx.tmp / "seq"
    return sorted(d.glob("*.tif")) if d.exists() else []


W3 = dict(name="Stacks", setup=_w3_setup, steps=[
    S("Save stack as TIFF", "Tiff...", "save=[{tmp}/w3_stack.tif]", pre=lambda c: _restack(c, "tosave.tif"),
      check=lambda c, b: (lambda p: ok(p.exists() and np.array_equal(__import__("tifffile").imread(str(p)), c.store["stack"]),
                                       f"exists={p.exists()}"))(c.tmp / "w3_stack.tif"),
      expect="tifffile reads the same 10 slices"),
    S("Open the TIFF", "Open...", "path=[{tmp}/w3_stack.tif]",
      check=_stack_eq(lambda c: c.store["stack"]), expect="new 10-slice image, same pixels"),
    S("Z Project max", "Z Project...", "start=1 stop=10 projection=[Max Intensity]", pre=lambda c: select(STK),
      check=_stack_eq(lambda c: c.store["stack"].max(0), "MAX_"), expect="== numpy max over z"),
    S("Z Project average", "Z Project...", "start=1 stop=10 projection=[Average Intensity]", pre=lambda c: select(STK),
      check=_stack_eq(lambda c: np.floor(c.store["stack"].astype(np.float64).mean(0) + 0.5).astype(np.uint16), "AVG_", 0), expect="== (uint16)(mean + 0.5) over z"),
    S("Z Project sum", "Z Project...", "start=1 stop=10 projection=[Sum Slices]", pre=lambda c: select(STK),
      check=_stack_eq(lambda c: c.store["stack"].astype(np.float64).sum(0), "SUM_"), expect="== numpy sum over z"),
    S("Make Substack 2-5", "Make Substack...", "slices=2-5", pre=lambda c: select(STK),
      check=_stack_eq(lambda c: c.store["stack"][1:5]), expect="new 4-slice stack == slices 2..5"),
    S("Reslice from top", "Reslice [/]...", "output=1.000 start=Top avoid", pre=lambda c: select(STK),
      check=_stack_eq(lambda c: np.transpose(c.store["stack"], (1, 0, 2))), expect="128 slices of 10x128 == transpose"),
    S("Make Montage 5x2", "Make Montage...", "columns=5 rows=2 scale=1 border=0", pre=lambda c: select(STK),
      check=lambda c, b: new_image(b, lambda imp: (lambda a, s: ok(a.shape == (256, 640) and np.array_equal(a[:128, 128:256], s[1].astype(a.dtype)) if a.shape == (256, 640) else False,
                                                                    f"{imp.title!r} {a.shape} {a.dtype}"))(px(imp), c.store["stack"])),
      expect="640x256 montage, tile 2 == slice 2"),
    S("Plot Z-axis Profile", "Plot Z-axis Profile", pre=lambda c: (select(STK), kill_roi()),
      check=lambda c, b: (lambda r: ok(r[0] or nres() >= b["nres"] + 10, r[1] + f"; results {b['nres']}->{nres()}"))(any_new_image(b)),
      expect="a plot image or 10 results rows"),
    S("Stack to Images", "Stack to Images", pre=lambda c: select(STK),
      check=lambda c, b: (lambda new: (c.store.__setitem__("split", new), ok(len(new) == 10 and all(np.array_equal(px(img(t)), c.store["stack"][k]) for k, t in enumerate(new)),
                                                                            f"{len(new)} new images {new[:2]}..."))[1])([t for t in titles() if t not in b["titles"]]),
      expect="10 new single images == the slices"),
    S("Images to Stack", "Images to Stack", "name=Stack2 title=[] use",
      pre=_only_split_images,
      check=_stack_eq(lambda c: c.store["stack"]), expect="10-slice stack == the original"),
    S("Next Slice", "Next Slice [>]", pre=lambda c: (_restack(c), cur().set_slice(1)),
      check=lambda c, b: ok(cur().current_slice == 2, f"slice {b['slice']} -> {cur().current_slice}"), expect="slice 1 -> 2"),
    S("Set Slice 5", "Set Slice...", "slice=5", flags=("ungraded",),
      api_desc="ij1's own Animator 'set' arm does nothing on an unshown stack (PyFiji animator.py:155 transcribes that); only gradable with a window",
      expect="slice 5 (needs a window)"),
    S("Add Slice", "Add Slice",
      check=lambda c, b: ok(cur().stack_size() == b["n"] + 1, f"slices {b['n']} -> {cur().stack_size()}"), expect="slices +1"),
    S("Delete Slice", "Delete Slice", pre=lambda c: cur().set_slice(6),
      check=lambda c, b: ok(cur().stack_size() == b["n"] - 1, f"slices {b['n']} -> {cur().stack_size()}"), expect="slices -1"),
    S("Stack to Hyperstack", "Stack to Hyperstack...",
      "order=xyczt(default) channels=2 slices=5 frames=1 display=Color", pre=lambda c: _restack(c, "hyper.tif"),
      check=lambda c, b: (lambda imp: ok(imp.n_channels == 2 and imp.n_slices == 5, f"c={imp.n_channels} z={imp.n_slices} t={imp.n_frames}"))(cur()),
      expect="C=2 Z=5"),
    S("Save as AVI", "AVI... ", "compression=None frame=7 save=[{tmp}/w3.avi]",
      pre=lambda c: show("avi.tif", c.store["small"]),
      check=lambda c, b: (lambda p: ok(p.exists() and p.read_bytes()[:4] == b"RIFF" and p.read_bytes()[8:12] == b"AVI ",
                                       f"exists={p.exists()} size={p.stat().st_size if p.exists() else 0}"))(c.tmp / "w3.avi"),
      expect="a RIFF/AVI file"),
    S("Save as image sequence", "Image Sequence... ", "dir=[{tmp}/seq] format=TIFF name=seq start=0 digits=4",
      pre=lambda c: ((c.tmp / "seq").mkdir(exist_ok=True), _restack(c, "seqsrc.tif")),
      check=lambda c, b: ok(len(_seq_files(c)) == 10, f"{len(_seq_files(c))} tif files"), expect="10 files",
      fallback=_write_seq),
    S("Import image sequence", "Image Sequence...", "dir=[{tmp}/seq] sort",
      check=_stack_eq(lambda c: c.store["stack"]), expect="10-slice stack == original"),
    S("3D Project (small stack)", "3D Project...",
      "projection=[Brightest Point] axis=Y-Axis slice=1 initial=0 total=360 rotation=10 lower=1 upper=255 opacity=0 surface=100 interior=50",
      pre=lambda c: show("small.tif", c.store["small"]), timeout=60,
      check=lambda c, b: new_image(b, lambda imp: ok(imp.stack_size() == 36, f"{imp.title!r} {imp.stack_size()} frames")),
      expect="36-frame projection"),
    S("Orthogonal Views", "Orthogonal Views", pre=lambda c: _restack(c, "ortho.tif"),
      flags=("ungraded",),
      api_desc="ij1's own Orthogonal_Views.run throws NPE on an unshown stack (getWindow()==null); only gradable with a window",
      check=lambda c, b: (lambda new: ok(len(new) >= 2, f"new images {new}"))([t for t in titles() if t not in b["titles"]]),
      expect="XZ and YZ views appear (needs a window)"),
])


# =============================================================================
# 4. Colour and channels
# =============================================================================
RGB = "rgb.tif"


def _w4_setup(ctx):
    a = rgb_image()
    ctx.store["rgb"] = a
    show(RGB, a, rgb=True)


def _lut_bytes(imp):
    lut = imp.lut
    b = lut.get_bytes() if hasattr(lut, "get_bytes") else None
    return np.asarray(b) if b is not None else None


def _rgb_lut(imp):
    """(3, 256) array of the LUT's reds, greens, blues."""
    lut = imp.lut
    p = lut.palette
    p = p() if callable(p) else p
    p = np.asarray(p)
    if p.shape == (256, 3):
        p = p.T
    return p


W4 = dict(name="Colour and channels", setup=_w4_setup, steps=[
    S("Split Channels", "Split Channels", pre=lambda c: select(RGB),
      check=lambda c, b: (lambda new: ok(len(new) == 3 and all(np.array_equal(px(img(t)), c.store["rgb"][..., i]) for i, t in enumerate(new)),
                                         f"new {new}"))([t for t in titles() if t not in b["titles"]]),
      expect="3 new 8-bit images == R, G, B"),
    S("Green LUT on green channel", "Green", pre=lambda c: select(RGB + " (green)"),
      check=lambda c, b: (lambda p: ok(p is not None and p.shape[0] >= 3 and int(p[0][200]) == 0 and int(p[1][200]) == 200 and int(p[2][200]) == 0 and not np.array_equal(_lut_bytes(cur()), b["lut"]),
                                       f"entry 200 = {None if p is None else [int(p[i][200]) for i in range(3)]}"))(_rgb_lut(cur())),
      expect="LUT changed; entry 200 = (0,200,0)"),
    S("Magenta LUT on red channel", "Magenta", pre=lambda c: select(RGB + " (red)"),
      check=lambda c, b: (lambda p: ok(p is not None and int(p[0][200]) == 200 and int(p[1][200]) == 0 and int(p[2][200]) == 200 and not np.array_equal(_lut_bytes(cur()), b["lut"]),
                                       f"entry 200 = {[int(p[i][200]) for i in range(3)]}"))(_rgb_lut(cur())),
      expect="LUT changed; entry 200 = (200,0,200)"),
    S("Fire LUT on blue channel", "Fire", pre=lambda c: select(RGB + " (blue)"),
      check=lambda c, b: (lambda p: ok(not np.array_equal(_lut_bytes(cur()), b["lut"]) and int(p[0][255]) > int(p[2][100]) and len({int(p[0][i]) == int(p[1][i]) == int(p[2][i]) for i in range(256)}) == 2,
                                       f"entry 128 = {[int(p[i][128]) for i in range(3)]}"))(_rgb_lut(cur())),
      expect="LUT changed to a non-grey ramp"),
    S("Enhance Contrast", "Enhance Contrast...", "saturated=0.35",
      pre=lambda c: show("ec.tif", (c.store["rgb"][..., 1].astype(np.float64) * 0.4 + 60).astype(np.uint8)),
      check=lambda c, b: (lambda imp: ok(imp.display_range() != b["range"] and np.array_equal(px(imp), b["px"]),
                                         f"display range {b['range']} -> {imp.display_range()}"))(cur()),
      expect="display range narrows, pixels unchanged"),
    S("Apply LUT", "Apply LUT",
      check=lambda c, b: changed(b, lambda imp, a: ok(a.max() >= b["px"].max(), f"range {b['px'].min()}-{b['px'].max()} -> {a.min()}-{a.max()}")),
      expect="pixels stretched to the display range"),
    S("Merge Channels", "Merge Channels...", f"c1=[{RGB} (red)] c2=[{RGB} (green)] c3=[{RGB} (blue)] create keep",
      check=lambda c, b: new_image(b, lambda imp: ok(imp.n_channels == 3, f"{imp.title!r} channels={imp.n_channels} composite={imp.composite}")),
      expect="new 3-channel composite"),
    S("Make Composite", "Make Composite", "", pre=lambda c: show("rgb2.tif", c.store["rgb"], rgb=True),
      check=lambda c, b: (lambda imp: ok(imp.n_channels == 3 and np.array_equal(px(imp, True), np.moveaxis(c.store["rgb"], -1, 0)),
                                         f"{imp.title!r} channels={imp.n_channels} bits={imp.bit_depth()}"))(cur()),
      expect="3-channel composite == R,G,B"),
    S("Stack to RGB", "Stack to RGB",
      check=lambda c, b: new_image(b, lambda imp: ok(imp.bit_depth() == 24 and np.array_equal(px(imp), c.store["rgb"]),
                                                     f"{imp.title!r} {imp.bit_depth()}-bit equal={imp.bit_depth() == 24 and np.array_equal(px(imp), c.store['rgb'])}")),
      expect="RGB image == original"),
    S("RGB Color (from 8-bit)", "RGB Color", pre=lambda c: show("grey.tif", c.store["rgb"][..., 1]),
      check=lambda c, b: (lambda imp: ok(imp.bit_depth() == 24 and all(np.array_equal(px(imp)[..., i], b["px"]) for i in range(3)),
                                         f"{imp.bit_depth()}-bit"))(cur()),
      expect="24-bit, r==g==b==grey"),
    S("RGB Stack", "RGB Stack", pre=lambda c: show("rgb3.tif", c.store["rgb"], rgb=True),
      check=lambda c, b: (lambda imp: ok(imp.stack_size() == 3 and np.array_equal(px(imp, True), np.moveaxis(c.store["rgb"], -1, 0)),
                                         f"{imp.stack_size()} slices {imp.bit_depth()}-bit"))(cur()),
      expect="3-slice 8-bit stack == R,G,B"),
    S("HSB Stack", "HSB Stack", pre=lambda c: show("rgb4.tif", c.store["rgb"], rgb=True),
      check=lambda c, b: (lambda imp: ok(imp.stack_size() == 3 and np.abs(px(imp, True)[2].astype(int) - c.store["rgb"].max(-1)).max() <= 1,
                                         f"{imp.stack_size()} slices {imp.bit_depth()}-bit"))(cur()),
      expect="3 slices, brightness == max(R,G,B) (+-1)"),
    S("8-bit Color", "8-bit Color", "number=256", pre=lambda c: show("rgb5.tif", c.store["rgb"], rgb=True),
      check=lambda c, b: (lambda imp: ok(imp.bit_depth() == 8 and len(np.unique(px(imp))) > 16, f"{imp.bit_depth()}-bit type={imp.image_type} colours={len(np.unique(px(imp)))}"))(cur()),
      expect="8-bit indexed colour"),
    S("Invert LUT", "Invert LUT", pre=lambda c: show("grey2.tif", c.store["rgb"][..., 0]),
      check=lambda c, b: ok(cur().is_inverted_lut() and np.array_equal(px(cur()), b["px"]), f"inverted={cur().is_inverted_lut()}"),
      expect="LUT inverted, pixels unchanged"),
    S("Invert", "Invert", pre=lambda c: show("grey3.tif", c.store["rgb"][..., 0]),
      check=lambda c, b: equals(b, lambda a: 255 - a), expect="== 255 - p"),
    S("Save PNG", "PNG...", "save=[{tmp}/w4.png]", pre=lambda c: show("rgb_out.tif", c.store["rgb"], rgb=True),
      check=lambda c, b: (lambda p: ok(p.exists() and np.array_equal(np.asarray(__import__("PIL.Image", fromlist=["x"]).open(p).convert("RGB")), c.store["rgb"]),
                                       f"exists={p.exists()}"))(c.tmp / "w4.png"),
      expect="PIL reads identical RGB"),
    S("Save JPEG", "Jpeg...", "save=[{tmp}/w4.jpg]", pre=lambda c: show("rgb_out2.tif", c.store["rgb"], rgb=True),
      check=lambda c, b: (lambda p: ok(p.exists() and (lambda a: a.shape == c.store["rgb"].shape and np.abs(a.astype(int) - c.store["rgb"]).mean() < 8)(np.asarray(__import__("PIL.Image", fromlist=["x"]).open(p).convert("RGB"))),
                                       f"exists={p.exists()}"))(c.tmp / "w4.jpg"),
      expect="PIL reads same size, mean |diff| < 8"),
])


# =============================================================================
# 5. Calibrate, annotate, export
# =============================================================================
CAL = "cal.tif"


def _w5_setup(ctx):
    show(CAL, u8(blobs(seed=31, n=25, size=200, h=160)))


def _ov_n(imp=None):
    imp = imp or cur()
    o = imp.overlay
    try:
        return 0 if o is None else len(o)
    except TypeError:
        return 0 if o is None else len(list(o))


def _add_text(ctx):
    from pyfiji.ij1 import roi as R, roi_decoder, text_roi
    imp = select(CAL)
    r = R.Roi(10, 10, 60, 20, type=R.RECTANGLE, subtype=roi_decoder.SUBTYPE_TEXT, text="Hello",
              text_font=(text_roi.DEFAULT_FAMILY, 0, 14))
    imp.set_roi(r)
    from pyfiji.ij1 import executer
    executer.run_with_options("Add Selection...", "")


W5 = dict(name="Calibrate, annotate, export", setup=_w5_setup, steps=[
    S("Set Scale", "Set Scale...", "distance=10 known=1 unit=um", pre=lambda c: select(CAL),
      check=lambda c, b: (lambda k: ok(abs(k.pixel_width - 0.1) < 1e-9 and k.unit in ("um", "µm", "micron"), f"pw={k.pixel_width} unit={k.unit}"))(cur().calibration),
      expect="pixel width 0.1 um"),
    S("Properties", "Properties...", "channels=1 slices=1 frames=1 pixel_width=0.2 pixel_height=0.2 voxel_depth=1 unit=um",
      check=lambda c, b: (lambda k: ok(abs(k.pixel_width - 0.2) < 1e-9 and abs(k.pixel_height - 0.2) < 1e-9, f"pw={k.pixel_width} ph={k.pixel_height}"))(cur().calibration),
      expect="pixel 0.2 x 0.2"),
    S("Crop", "Crop", pre=lambda c: set_roi("rect", 10, 10, 180, 140, title=CAL),
      check=lambda c, b: equals(b, lambda a: a[10:150, 10:190]), expect="180x140 crop"),
    S("Scale 0.5 (new image)", "Scale...", "x=0.5 y=0.5 interpolation=Bilinear average create title=half",
      pre=lambda c: kill_roi(CAL),
      check=lambda c, b: new_image(b, lambda imp: ok((imp.width, imp.height) == (90, 70), f"{imp.title!r} {imp.width}x{imp.height}")),
      expect="new 90x70 image"),
    S("Size to 100x80", "Size...", "width=100 height=80 depth=1 interpolation=Bilinear", pre=lambda c: select(CAL),
      check=lambda c, b: (lambda imp: ok(imp.id == b["id"] and (imp.width, imp.height) == (100, 80), f"{imp.width}x{imp.height}"))(cur()),
      expect="same image, 100x80"),
    S("Rotate 15 degrees", "Rotate... ", "angle=15 grid=1 interpolation=Bilinear",
      check=lambda c, b: changed(b), expect="pixels change, size kept"),
    S("Rotate 90 Degrees Left", "Rotate 90 Degrees Left", check=lambda c, b: equals(b, lambda a: np.rot90(a, 1)),
      expect="== numpy rot90"),
    S("Flip Vertically", "Flip Vertically", check=lambda c, b: equals(b, np.flipud), expect="== numpy flipud"),
    S("Translate 10,5", "Translate...", "x=10 y=5 interpolation=None",
      check=lambda c, b: equals(b, lambda a: np.pad(a, ((5, 0), (10, 0)))[:a.shape[0], :a.shape[1]]),
      expect="shifted, zero-filled"),
    S("Canvas Size 150x150 centre", "Canvas Size...", "width=150 height=150 position=Center zero",
      check=lambda c, b: equals(b, lambda a: (lambda z: (z.__setitem__((slice((150 - a.shape[0]) // 2, (150 - a.shape[0]) // 2 + a.shape[0]), slice((150 - a.shape[1]) // 2, (150 - a.shape[1]) // 2 + a.shape[1])), a), z)[1])(np.zeros((150, 150)))),
      expect="original centred on a zero canvas"),
    S("Scale Bar (overlay)", "Scale Bar...", "width=5 height=4 font=14 color=White background=None location=[Lower Right] overlay",
      check=lambda c, b: ok(_ov_n() > b["ov"] and np.array_equal(px(cur()), b["px"]), f"overlay {b['ov']} -> {_ov_n()}, pixels unchanged={np.array_equal(px(cur()), b['px'])}"),
      expect="overlay grows, pixels unchanged"),
    S("Scale Bar (burned in)", "Scale Bar...", "width=5 height=4 font=14 color=White background=None location=[Lower Left]",
      check=lambda c, b: changed(b), expect="pixels change"),
    S("Calibration Bar (overlay)", "Calibration Bar...", "location=[Upper Right] fill=White label=Black number=5 decimal=0 font=12 zoom=1 overlay",
      check=lambda c, b: ok(_ov_n() > b["ov"], f"overlay {b['ov']} -> {_ov_n()}"), expect="overlay grows"),
    S("Text annotation on overlay", api=_add_text, api_desc="text selection set through the API (the T tool), then Image>Overlay>Add Selection...",
      check=lambda c, b: ok(_ov_n() == b["ov"] + 1, f"overlay {b['ov']} -> {_ov_n()}"), expect="overlay +1"),
    S("Flatten", "Flatten", pre=lambda c: select(CAL),
      check=lambda c, b: new_image(b, lambda imp: ok(imp.bit_depth() == 24 and imp.width == b["w"], f"{imp.title!r} {imp.bit_depth()}-bit {imp.width}x{imp.height}")),
      expect="new RGB image with overlay burned in"),
    S("Show Info", "Show Info...", pre=lambda c: select(CAL),
      check=lambda c, b: ok(len(_wm().get_non_image_titles()) > len(b["nonimg"]), f"non-image windows {b['nonimg']} -> {_wm().get_non_image_titles()}"),
      expect="an Info window opens"),
    S("Save JPEG", "Jpeg...", "save=[{tmp}/w5.jpg]",
      check=lambda c, b: (lambda p: ok(p.exists() and __import__("PIL.Image", fromlist=["x"]).open(p).size == (b["w"], b["h"]), f"exists={p.exists()}"))(c.tmp / "w5.jpg"),
      expect="JPEG of the same size"),
    S("Save PNG", "PNG...", "save=[{tmp}/w5.png]",
      check=lambda c, b: _png_check(c.tmp / "w5.png", b),
      expect="PIL reads identical pixels (with an overlay: burned in, the rest untouched)"),
])


def _png_check(p, b):
    from PIL import Image
    if not p.exists():
        return False, "not written"
    im = Image.open(p)
    a = np.asarray(im.convert("RGB" if b["bits"] == 24 else "L"))
    if a.shape[:2] != b["px"].shape[:2]:
        return False, f"PNG {im.size} {im.mode} vs image {b['w']}x{b['h']}"
    if np.array_equal(a, b["px"]):
        return True, f"PNG {im.mode} identical"
    grey = np.asarray(im.convert("L")).astype(int)
    frac = float((np.abs(grey - b["px"].astype(int).reshape(grey.shape) if b["px"].ndim == 2 else 0) == 0).mean()) if b["px"].ndim == 2 else 0.0
    if b["ov"] > 0 and b["px"].ndim == 2:
        # overlays are Upper Right calibration bar (x >= half) and "Hello" text at (10,10,60,20);
        # the lower-left quadrant (y >= 40, x < half) must be untouched and the text burned in
        half = b["px"].shape[1] // 2
        untouched = np.array_equal(grey[40:, :half], b["px"][40:, :half].astype(int))
        burned = not np.array_equal(grey[10:30, 10:70], b["px"][10:30, 10:70].astype(int))
        return (untouched and burned), (
            f"PNG {im.mode}: overlay ({b['ov']} rois) burned in={burned}; "
            f"{frac:.1%} equal overall, lower-left untouched={untouched}"
        )
    return False, f"PNG {im.mode} differs; {frac:.1%} equal"


# =============================================================================
# 6. Types and maths
# =============================================================================
MATH = "math.tif"


def _w6_setup(ctx):
    a = (blobs(seed=41, n=20, size=128) * 50 + 500).astype(np.uint16)
    ctx.store["m16"] = a
    show(MATH, a)
    ctx.store["g8"] = u8(blobs(seed=42, n=20, size=128, noise=12))


def _math(fn, tol=1e-3):
    return lambda c, b: equals(b, fn, tol)


def _g8(ctx, title):
    return show(title, ctx.store["g8"])


def _calc_pre(ctx):
    rng = np.random.default_rng(7)
    show("num.tif", (rng.random((64, 64)) * 1000 + 1).astype(np.uint16))
    show("den.tif", (rng.random((64, 64)) * 100 + 1).astype(np.uint16))
    ctx.store["num"], ctx.store["den"] = px(img("num.tif")), px(img("den.tif"))


def _interior_close(fn, tol):
    def c(ctx, b):
        imp, why = same_image(b)
        if imp is None:
            return False, why
        a = px(imp).astype(np.float64)[1:-1, 1:-1]
        e = fn(b["px"])
        if np.array_equal(px(imp), b["px"]):
            return False, "pixels unchanged"
        d = float(np.abs(a - e).max())
        return d <= tol, f"interior max|diff| vs 3x3 mean = {d:.3g}"
    return c


W6 = dict(name="Types and maths", setup=_w6_setup, steps=[
    S("16-bit -> 32-bit", "32-bit", pre=lambda c: select(MATH),
      check=lambda c, b: (lambda imp: ok(imp.bit_depth() == 32 and np.array_equal(px(imp), b["px"].astype(np.float32)), f"{imp.bit_depth()}-bit"))(cur()),
      expect="32-bit, same values"),
    S("Add 10", "Add...", "value=10", check=_math(lambda a: a + 10), expect="p+10"),
    S("Subtract 5", "Subtract...", "value=5", check=_math(lambda a: a - 5), expect="p-5"),
    S("Multiply 2", "Multiply...", "value=2", check=_math(lambda a: a * 2), expect="p*2"),
    S("Divide 4", "Divide...", "value=4", check=_math(lambda a: a / 4), expect="p/4"),
    S("Log", "Log", check=_math(np.log, 1e-4), expect="ln p"),
    S("Square Root", "Square Root", check=_math(np.sqrt, 1e-4), expect="sqrt p"),
    S("Macro v=v*2+1", "Macro...", "code=v=v*2+1", check=_math(lambda a: a * 2 + 1, 1e-4), expect="2p+1"),
    S("Image Calculator divide (32-bit)", "Image Calculator...", "image1=num.tif operation=Divide image2=den.tif create 32-bit",
      pre=_calc_pre,
      check=lambda c, b: new_image(b, lambda imp: (lambda a: ok(imp.bit_depth() == 32 and np.allclose(a, c.store["num"] / c.store["den"].astype(np.float64), rtol=1e-5),
                                                                f"{imp.title!r} {imp.bit_depth()}-bit"))(px(imp))),
      expect="new 32-bit image == num/den"),
    S("32-bit -> 8-bit", "8-bit", pre=lambda c: select(MATH),
      check=lambda c, b: (lambda imp: ok(imp.bit_depth() == 8 and np.corrcoef(px(imp).ravel(), b["px"].ravel())[0, 1] > 0.99, f"{imp.bit_depth()}-bit"))(cur()),
      expect="8-bit, linear in the 32-bit values (r>0.99)"),
    S("32-bit -> 16-bit", "16-bit", pre=lambda c: show("f32.tif", c.store["m16"].astype(np.float32) * 1.5),
      check=lambda c, b: (lambda imp: ok(imp.bit_depth() == 16 and np.corrcoef(px(imp).ravel().astype(float), b["px"].ravel())[0, 1] > 0.99, f"{imp.bit_depth()}-bit"))(cur()),
      expect="16-bit, linear in the 32-bit values"),
    S("Histogram", "Histogram", pre=lambda c: _g8(c, "g8.tif"),
      check=lambda c, b: any_new_image(b, "Histogram"), expect="a 'Histogram of' window"),
    S("Measure", "Measure", pre=lambda c: (select("g8.tif"), kill_roi()),
      check=lambda c, b: results_grew(b, 1, "Mean", lambda v: ok(abs(v - c.store["g8"].mean()) < 0.01, f"Mean {v:.3f} vs numpy {c.store['g8'].mean():.3f}")),
      expect="one row, Mean == numpy"),
    S("Convolve 3x3 mean", "Convolve...", "text1=[1 1 1\n1 1 1\n1 1 1] normalize", pre=lambda c: _g8(c, "conv.tif"),
      check=_interior_close(mean3, 1.0), expect="interior == 3x3 mean (+-1)"),
    S("Median r=2", "Median...", "radius=2", pre=lambda c: _g8(c, "med.tif"),
      check=lambda c, b: changed(b, lambda imp, a: ok(np.abs(np.diff(a.astype(float), axis=1)).mean() < np.abs(np.diff(b["px"], axis=1)).mean(), "pixels changed, roughness falls")),
      expect="pixels change, smoother"),
    S("Unsharp Mask", "Unsharp Mask...", "radius=1 mask=0.60", pre=lambda c: _g8(c, "usm.tif"),
      check=lambda c, b: changed(b), expect="pixels change"),
    S("Variance r=2", "Variance...", "radius=2", pre=lambda c: _g8(c, "var.tif"),
      check=lambda c, b: changed(b), expect="pixels change"),
    S("Find Edges", "Find Edges", pre=lambda c: _g8(c, "edges.tif"), check=lambda c, b: changed(b), expect="pixels change"),
    S("Sharpen", "Sharpen", pre=lambda c: _g8(c, "sharp.tif"), check=lambda c, b: changed(b), expect="pixels change"),
    S("Smooth", "Smooth", pre=lambda c: _g8(c, "smooth.tif"), check=_interior_close(mean3, 1.0), expect="interior == 3x3 mean (+-1)"),
    S("Find Maxima count", "Find Maxima...", "prominence=20 output=Count", pre=lambda c: _g8(c, "max.tif"),
      check=lambda c, b: results_grew(b, 1, "Count", lambda v: ok(5 <= v <= 60, f"Count {v:g}")), expect="a Count row, 5..60"),
    S("FFT", "FFT", pre=lambda c: _g8(c, "fft.tif"),
      check=lambda c, b: new_image(b, title_has="FFT of"), expect="'FFT of fft.tif' window"),
    S("Inverse FFT", "Inverse FFT", pre=lambda c: select("FFT of fft.tif"),
      check=lambda c, b: new_image(b, lambda imp: (lambda a: ok(a.shape == c.store["g8"].shape and np.abs(a - c.store["g8"]).max() <= 1.0, f"{imp.title!r} max|diff| {np.abs(a - c.store['g8']).max() if a.shape == c.store['g8'].shape else a.shape}"))(px(imp).astype(float))),
      expect="== the original within 1"),
    S("Bandpass Filter", "Bandpass Filter...", "filter_large=40 filter_small=3 suppress=None tolerance=5 autoscale saturate",
      pre=lambda c: _g8(c, "band.tif"), check=lambda c, b: changed(b), expect="pixels change"),
    S("Save Text Image", "Text Image...", "save=[{tmp}/w6.txt]", pre=lambda c: _g8(c, "txt.tif"),
      check=lambda c, b: (lambda p: ok(p.exists() and np.array_equal(np.loadtxt(p, ndmin=2), b["px"]), f"exists={p.exists()}"))(c.tmp / "w6.txt"),
      expect="numpy loadtxt reads the same values"),
    S("Import Text Image", "Text Image... ", "open=[{tmp}/w6.txt]",
      check=_stack_eq(lambda c: c.store["g8"]), expect="new image == the values"),
])


# =============================================================================
# 7. Batch macro (+ the language probes, graded as workflow 7L)
# =============================================================================
BATCH_MACRO = r'''
input = "%IN%";
output = "%OUT%";
setBatchMode(true);
list = getFileList(input);
for (i = 0; i < list.length; i++) {
    open(input + list[i]);
    run("8-bit");
    run("Subtract Background...", "rolling=50");
    run("Gaussian Blur...", "sigma=2");
    setAutoThreshold("Otsu dark");
    run("Convert to Mask");
    run("Fill Holes");
    run("Watershed");
    run("Set Measurements...", "area mean min centroid perimeter shape redirect=None decimal=3");
    run("Analyze Particles...", "size=0-Infinity display clear summarize");
    saveAs("Results", output + list[i] + ".csv");
    saveAs("Tiff", output + list[i] + "_mask.tif");
    close();
}
setBatchMode(false);
'''


def _w7_setup(ctx):
    import tifffile
    d_in, d_out = ctx.tmp / "in", ctx.tmp / "out"
    d_in.mkdir(exist_ok=True)
    d_out.mkdir(exist_ok=True)
    for k in range(3):
        a = (blobs(seed=60 + k, n=25, size=128) * 100 + 500).astype(np.uint16)
        tifffile.imwrite(str(d_in / f"img{k}.tif"), a)
    src = BATCH_MACRO.replace("%IN%", str(d_in).replace("\\", "/") + "/").replace("%OUT%", str(d_out).replace("\\", "/") + "/")
    (ctx.tmp / "batch.ijm").write_text(src, encoding="utf-8")


def _w7_check(ctx, b):
    out = ctx.tmp / "out"
    csv = sorted(out.glob("*.csv"))
    masks = sorted(out.glob("*_mask.tif"))
    errs = ctx.macro_errors_since(b)
    if errs:
        return False, f"macro stopped: {errs[-1][:160]}"
    return ok(len(csv) == 3 and len(masks) == 3, f"{len(csv)} csv, {len(masks)} masks")


W7 = dict(name="Batch macro", setup=_w7_setup, steps=[
    S("Run batch.ijm via Plugins>Macros>Run...", "Run...", "path=[{tmp}/batch.ijm]", timeout=120,
      check=_w7_check, expect="3 CSVs and 3 masks written, macro not aborted"),
])

# ---- language probes: (name, code, expected last log line | regex | callable check | None)
PROBE_IMG = "probe.tif"


def probe_setup(ctx):
    a = ramp(48, 64)
    show(PROBE_IMG, a)
    ctx.store["probe"] = a
    (ctx.tmp / "pdir").mkdir(exist_ok=True)
    for k in range(3):
        (ctx.tmp / "pdir" / f"f{k}.txt").write_text("x")
    import tifffile
    tifffile.imwrite(str(ctx.tmp / "p_open.tif"), a)


def _P(name, code, expect=None, pre=None, check=None):
    return dict(name=name, code=code, expect=expect, pre=pre, check=check)


def _pc_roi(kind_name):
    return lambda c: (lambda t: ok(t == getattr(ROI(), kind_name), f"roi type {t}"))(roi_type(mcur()))


def _fresh_probe(c):
    """A fresh probe image, current, no selection (a batch macro's images end with it)."""
    c.store["probe_imp"] = show(PROBE_IMG, c.store["probe"].copy())


def _rt_value(colname, row):
    t = rt()
    return t.get_value(colname, row) if t.column_exists(colname) and t.size() > row else None


# Batch-mode images live only as long as the macro: `Interpreter.finish_up` clears the image
# table and the temp current image. run.py hooks finish_up to record what the macro left
# behind, and the probe checks read that.
MACRO_END: dict = {}


def mcur():
    return MACRO_END.get("cur")


def mimg(title):
    return MACRO_END.get("images", {}).get(title)


def mtitles():
    return tuple(MACRO_END.get("titles", ()))


PROBES = [
    _P("print", 'print("hi");', "hi"),
    _P("string concatenation", 'print("a"+1+"b");', "a1b"),
    _P("variables and arithmetic", 'x=3; y=x*2+1; print(y);', "7"),
    _P("for loop", 's=0; for(i=1;i<=4;i++) s+=i; print(s);', "10"),
    _P("while loop", 'i=0; while(i<5) i++; print(i);', "5"),
    _P("do-while loop", 'i=0; do {i++;} while(i<3); print(i);', "3"),
    _P("if/else", 'if (2>1) print("y"); else print("n");', "y"),
    _P("user-defined function", 'function sq(x){return x*x;} print(sq(4));', "16"),
    _P("array element assign", 'a=newArray(3); a[1]=5; print(a[1]);', "5"),
    _P("d2s", 'print(d2s(3.14159,2));', "3.14"),
    _P("parseInt", 'print(parseInt("42")+1);', "43"),
    _P("parseFloat", 'print(parseFloat("2.5")*2);', "5"),
    _P("IJ.pad", 'print(IJ.pad(7,3));', "007"),
    _P("substring/lengthOf/indexOf", 's="abcdef"; print(substring(s,1,3)+lengthOf(s)+indexOf(s,"d"));', "bc9"),
    _P("replace", 'print(replace("a-b-c","-","+"));', "a+b+c"),
    _P("split", 'a=split("1,2,3",","); print(a.length);', "3"),
    _P("toUpperCase", 'print(toUpperCase("ab"));', "AB"),
    _P("startsWith/endsWith", 'x=startsWith("abc","ab"); y=endsWith("abc","bc"); print(x+y);', "2"),
    _P("matches", 'print(matches("abc","a.c"));', "1"),
    _P("fromCharCode/charCodeAt", 'print(fromCharCode(65)+charCodeAt("B",0));', "A66"),
    _P("toString", 'print(toString(5)+"x");', "5x"),
    _P("String.join", 'print(String.join(newArray("a","b"), "-"));', "a-b"),
    _P("Array.getStatistics", 'a=newArray(1,2,3); Array.getStatistics(a,mn,mx,mean); print(mean);', "2"),
    _P("Array.sort", 'a=Array.sort(newArray(3,1,2)); print(a[0]);', "1"),
    _P("Array.concat", 'a=Array.concat(newArray(1),newArray(2)); print(a.length);', "3"),
    _P("Array.getSequence", 'a=Array.getSequence(4); print(a[3]);', "3"),
    _P("Math.sqrt", 'print(Math.sqrt(16));', "4"),
    _P("Math.max", 'print(Math.max(2,5));', "5"),
    _P("sqrt/pow/round/floor", 'print(sqrt(16)+pow(2,3)+round(2.6)+floor(2.6));', "17"),
    _P("List.set/get", 'List.set("k","v"); print(List.get("k"));', "v"),
    _P("getTitle", 'print(getTitle());', PROBE_IMG, pre=_fresh_probe),
    _P("getDimensions", 'getDimensions(w,h,c,z,t); print(""+w+" "+h+" "+z);', "64 48 1", pre=_fresh_probe),
    _P("getWidth/getHeight", 'print(getWidth()*getHeight());', "3072", pre=_fresh_probe),
    _P("nImages", 'print(nImages);', re.compile(r"^\d+$")),
    _P("isOpen", f'print(isOpen("{PROBE_IMG}"));', "1", pre=_fresh_probe),
    _P("getStatistics", 'getStatistics(area,mean); print(area);', "3072", pre=_fresh_probe),
    _P("getPixel", 'print(getPixel(3,2));', "19", pre=_fresh_probe),
    _P("setPixel", 'setPixel(3,2,200); updateDisplay();', pre=_fresh_probe,
       check=lambda c: ok(px(c.store['probe_imp'])[2, 3] == 200, f"pixel (3,2) = {px(c.store['probe_imp'])[2, 3]}")),
    _P("getValue", 'print(getValue("Mean"));', re.compile(r"^-?\d+(\.\d+)?$"), pre=_fresh_probe),
    _P("makeRectangle", 'makeRectangle(1,2,10,5);', pre=_fresh_probe,
       check=lambda c: (lambda r: ok(r is not None and (r.x, r.y, r.width, r.height) == (1, 2, 10, 5), f"roi {r and (r.x, r.y, r.width, r.height)}"))(mcur().roi)),
    _P("makeOval", 'makeOval(5,5,20,10);', pre=_fresh_probe, check=_pc_roi("OVAL")),
    _P("makeLine", 'makeLine(1,1,30,20);', pre=_fresh_probe, check=_pc_roi("LINE")),
    _P("makePolygon", 'makePolygon(1,1,30,1,15,20);', pre=_fresh_probe, check=_pc_roi("POLYGON")),
    # images the macro selects among are made inside it: a top-level macro starts with an
    # empty batch-mode image table (Interpreter.run_program, ij1's :151-152)
    _P("selectWindow", 'newImage("other.tif","8-bit",8,8,1); newImage("p2","8-bit",8,8,1); selectWindow("other.tif");',
       check=lambda c: ok(mcur() is not None and mcur().title == "other.tif", f"current {mcur() and mcur().title!r}")),
    _P("selectImage(title)", 'newImage("other.tif","8-bit",8,8,1); newImage("p2","8-bit",8,8,1); selectImage("other.tif");',
       check=lambda c: ok(mcur() is not None and mcur().title == "other.tif", f"current {mcur() and mcur().title!r}")),
    _P("newImage", 'newImage("made", "8-bit black", 32, 16, 1);',
       check=lambda c: (lambda m: ok(m is not None and (m.width, m.height) == (32, 16), f"{m and (m.width, m.height)}"))(mimg("made"))),
    _P("rename", 'rename("renamed");', pre=lambda c: c.store.__setitem__("ren", show("torename.tif", ramp(8, 8))),
       check=lambda c: ok(c.store["ren"].title == "renamed", f"title {c.store['ren'].title!r}")),
    _P("close", 'close();', pre=lambda c: c.store.__setitem__("cl", show("toclose.tif", ramp(8, 8))),
       check=lambda c: ok(mcur() is not c.store["cl"] and mimg("toclose.tif") is None, f"current {mcur() and mcur().title!r}; titles {mtitles()}")),
    _P("open", 'open("{tmp}/p_open.tif");',
       check=lambda c: ok(mimg("p_open.tif") is not None, f"titles {mtitles()}")),
    _P("saveAs Tiff", 'saveAs("Tiff", "{tmp}/p_saved.tif");', pre=_fresh_probe,
       check=lambda c: file_ok(c.tmp / "p_saved.tif")),
    _P("getDirectory(temp)", 'print(getDirectory("temp"));', re.compile(r".+")),
    _P("getFileList", 'list=getFileList("{tmp}/pdir/"); print(list.length);', "3"),
    _P("File.exists", 'print(File.exists("{tmp}/pdir/f0.txt"));', "1"),
    _P("File.makeDirectory", 'File.makeDirectory("{tmp}/newdir");',
       check=lambda c: ok((c.tmp / "newdir").is_dir(), f"exists={(c.tmp / 'newdir').is_dir()}")),
    _P("setBatchMode", 'setBatchMode(true); print("ok");', "ok"),
    _P("setSlice/nSlices", 'setSlice(2); print(""+getSliceNumber()+" "+nSlices);', "2 3",
       pre=lambda c: show("pstack.tif", np.stack([ramp(8, 8)] * 3))),
    _P("Stack.setChannel", 'Stack.setChannel(1); print("ok");', "ok", pre=_fresh_probe),
    _P("setMinAndMax", 'setMinAndMax(10,100);', pre=_fresh_probe,
       check=lambda c: ok(tuple(mcur().display_range()) == (10, 100), f"range {mcur().display_range()}")),
    _P("resetMinAndMax", 'resetMinAndMax();', pre=lambda c: (_fresh_probe(c), cur().set_display_range(10, 100)),
       check=lambda c: ok(tuple(mcur().display_range()) != (10, 100), f"range {mcur().display_range()}")),
    _P("setThreshold", 'setThreshold(50,255);', pre=_fresh_probe,
       check=lambda c: ok(mcur().is_threshold() and mcur().min_threshold == 50, f"thr {mcur().min_threshold}-{mcur().max_threshold}")),
    _P("setAutoThreshold", 'setAutoThreshold("Default dark");', pre=_fresh_probe,
       check=lambda c: ok(mcur().is_threshold(), f"thr {mcur().min_threshold}-{mcur().max_threshold}")),
    _P("run(command)", 'run("Invert");', pre=_fresh_probe,
       check=lambda c: ok(np.array_equal(px(mcur()), 255 - c.store["probe"]), "inverted" if np.array_equal(px(mcur()), 255 - c.store["probe"]) else "not inverted")),
    _P("setResult", 'setResult("A",0,5);', pre=lambda c: rt().reset(),
       check=lambda c: ok(_rt_value("A", 0) == 5, f"A[0]={_rt_value('A', 0)}")),
    _P("updateResults", 'updateResults(); print("ok");', "ok"),
    _P("nResults", 'print(nResults);', re.compile(r"^\d+$")),
    _P("getResult", 'print(getResult("A",0));', "5",
       pre=lambda c: (rt().reset(), rt().increment_counter(), rt().add_value("A", 5.0))),
    _P("roiManager(Add)", 'makeRectangle(0,0,5,5); roiManager("Add");', pre=_fresh_probe,
       check=lambda c: ok(_rm_count() >= 1, f"manager count {_rm_count()}")),
    _P("Table.create/set/get", 'Table.create("T"); Table.set("c",0,1); print(Table.get("c",0));', "1"),
    _P("Overlay.addSelection", 'makeRectangle(1,1,4,4); Overlay.addSelection;', pre=_fresh_probe,
       check=lambda c: ok(_ov_n(mcur()) >= 1, f"overlay {_ov_n(mcur())}")),
    _P("wait", 'wait(1); print("ok");', "ok"),
    _P("showProgress", 'showProgress(0.5); print("ok");', "ok"),
    _P("showStatus", 'showStatus("x"); print("ok");', "ok"),
    _P("getTime", 't=getTime(); if (t>0) print("1");', "1"),
    _P("getPixelSize", 'getPixelSize(u,pw,ph); print(u);', re.compile(r"^pixels?"), pre=_fresh_probe),
    _P("exit", 'exit; print("after");', "EXIT"),
]


# =============================================================================
# 8. Python scripts
# =============================================================================
PY_SCRIPT = '''import tempfile, pathlib, numpy as np
t = pathlib.Path.cwd() / "py_prefs"; t.mkdir(exist_ok=True); (t / "p").mkdir(exist_ok=True)
from pyfiji.ij1 import prefs; prefs.set_pyfiji_prefs_dir(t / "p")
from pyfiji.ij1 import executer, macro
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
macro.batch_mode = True
rng = np.random.default_rng(0)
imp = ImagePlus.from_array("s.tif", (rng.random((64, 64)) * 255).astype(np.uint8)); imp.show()
before = np.asarray(imp.planes.array).std()
executer.run_with_options("Gaussian Blur...", "sigma=2")
after = np.asarray(WindowManager.current_image.planes.array).std()
print("STD", before, after)
'''

FIJI_SCRIPT = '''from ij import IJ
imp = IJ.getImage()
IJ.run(imp, "Gaussian Blur...", "sigma=2")
'''


def _w8_setup(ctx):
    (ctx.tmp / "hello.py").write_text("from pyfiji.ij1.ij import IJ\nIJ.log('hello from python')\n", encoding="utf-8")
    (ctx.tmp / "fiji_style.py").write_text(FIJI_SCRIPT, encoding="utf-8")
    (ctx.tmp / "pyfiji_style.py").write_text(PY_SCRIPT, encoding="utf-8")
    show("py.tif", ramp(32, 32))


def _main_options(ctx):
    import pyfiji
    src = (pathlib.Path(pyfiji.__file__).resolve().parent / "__main__.py").read_text(encoding="utf-8")
    flags = re.findall(r"add_argument\(\s*['\"]([^'\"]+)['\"]", src)
    argv = re.findall(r"sys\.argv\[[^\]]*\]", src)
    ctx.store["main_flags"] = flags
    run_like = [f for f in flags if re.search(r"script|run|macro|exec|eval|batch|^-c$|file", f, re.I)]
    ctx.store["main_run"] = run_like
    return flags, argv


def _subproc(script_name, ok_fn):
    def go(ctx):
        r = subprocess.run([str(VENV_PY), str(ctx.tmp / script_name)], capture_output=True, text=True,
                           timeout=120, cwd=str(ctx.tmp))
        ctx.store[script_name] = r
    def check(ctx, b):
        r = ctx.store.get(script_name)
        return ok_fn(r)
    return go, check


def _fiji_ok(r):
    last = (r.stderr.strip().splitlines() or [""])[-1][:160]
    if r.returncode != 0 and "No module named 'ij'" in r.stderr:
        return False, f"exit {r.returncode}: {last}", "absent"
    return ok(r.returncode == 0, f"exit {r.returncode}: {last}")


_fiji_go, _fiji_check = _subproc("fiji_style.py", _fiji_ok)


def _py_ok(r):
    m = re.search(r"STD ([\d.]+) ([\d.]+)", r.stdout)
    if r.returncode != 0 or not m:
        return False, f"exit {r.returncode}: {(r.stderr.strip().splitlines() or [''])[-1][:160]}"
    b, a = float(m.group(1)), float(m.group(2))
    return a < b, f"std {b:.2f} -> {a:.2f}"


_py_go, _py_check = _subproc("pyfiji_style.py", _py_ok)


W8 = dict(name="Python scripts", setup=_w8_setup, steps=[
    S(".py handed to Plugins>Macros>Run...", "Run...", "path=[{tmp}/hello.py]",
      check=lambda c, b: ok(any("hello from python" in str(ln) for ln in c.logs_since(b)), "log: " + repr(c.logs_since(b)[-1:])),
      expect="the script runs and logs"),
    S(".py handed to File>Open...", "Open...", "path=[{tmp}/hello.py]",
      check=lambda c, b: ok(any("hello from python" in str(ln) for ln in c.logs_since(b)) or len(_wm().get_non_image_titles()) > len(b["nonimg"]),
                            f"log {c.logs_since(b)[-1:]}, windows {_wm().get_non_image_titles()}"),
      expect="the script opens in an editor or runs"),
    S("python -m pyfiji option that runs a script", api=lambda c: _main_options(c), api_desc="read src/pyfiji/__main__.py",
      check=lambda c, b: (True, f"script-like flags {c.store['main_run']}") if c.store["main_run"] else
      (False, f"argparse flags {c.store['main_flags']}: none runs a script", "absent"),
      expect="a flag that runs a script file"),
    S("Fiji-style script (from ij import IJ) under the venv", api=_fiji_go, api_desc="subprocess: .venv python fiji_style.py",
      check=_fiji_check, expect="exit 0"),
    S("Plain Python script importing pyfiji.ij1", api=_py_go, api_desc="subprocess: .venv python pyfiji_style.py",
      check=_py_check, expect="exit 0 and the blur lowers the std"),
])


# =============================================================================
# 9. File formats
# =============================================================================
FMT = [
    # key, save label, ext, array maker, open label (None = Open...), open options, exact?
    ("tiff8", "Tiff...", "tif", lambda: ramp(48, 64), None, None, True),
    ("tiff16", "Tiff...", "tif", lambda: ramp(48, 64, np.uint16), None, None, True),
    ("tiff32", "Tiff...", "tif", lambda: ramp(48, 64, np.float32), None, None, True),
    ("tiffRGB", "Tiff...", "tif", lambda: rgb_image(48, 64), None, None, True),
    ("tiffstack", "Tiff...", "tif", lambda: np.stack([ramp(48, 64, np.uint16, (k + 1, 2)) for k in range(5)]), None, None, True),
    ("png", "PNG...", "png", lambda: ramp(48, 64), None, None, True),
    ("jpeg", "Jpeg...", "jpg", lambda: ramp(48, 64), None, None, False),
    ("gif", "Gif...", "gif", lambda: ramp(48, 64), None, None, True),
    ("bmp", "BMP...", "bmp", lambda: ramp(48, 64), None, None, True),
    ("pgm", "PGM...", "pgm", lambda: ramp(48, 64), None, None, True),
    ("fits", "FITS...", "fits", lambda: ramp(48, 64, np.float32), None, None, True),
    ("zip", "ZIP...", "zip", lambda: ramp(48, 64, np.uint16), None, None, True),
    ("raw", "Raw Data...", "raw", lambda: ramp(48, 64), "Raw...",
     "open=[{path}] image=8-bit width=64 height=48 number=1 offset=0 gap=0", True),
    ("text", "Text Image...", "txt", lambda: ramp(48, 64), "Text Image... ", "open=[{path}]", True),
]


def _fmt_steps():
    steps = []
    for key, save, ext, maker, open_label, open_opts, exact in FMT:
        title = f"f_{key}"
        path = "{tmp}/" + f"f_{key}.{ext}"

        def pre_save(c, key=key, maker=maker, title=title):
            a = maker()
            c.store[key] = a
            show(title, a, rgb=(a.ndim == 3 and a.shape[-1] == 3))

        def chk_save(c, b, key=key, ext=ext):
            return file_ok(c.tmp / f"f_{key}.{ext}", 10)

        def chk_open(c, b, key=key, exact=exact):
            def pred(imp):
                a = px(imp, all_planes=c.store[key].ndim == 3 and c.store[key].shape[-1] != 3)
                w = c.store[key]
                if a.shape != w.shape:
                    return False, f"{imp.title!r} shape {a.shape} != {w.shape}"
                if not exact:
                    return True, f"{imp.title!r} {a.shape} (lossy; dims only)"
                eq = np.array_equal(a.astype(np.float64), w.astype(np.float64))
                return eq, f"{imp.title!r} {a.shape} {imp.bit_depth()}-bit equal={eq}"
            return new_image(b, pred)

        steps.append(S(f"{key}: save", save, f"save=[{path}]", pre=pre_save, check=chk_save,
                       expect="file written"))
        steps.append(S(f"{key}: reopen", open_label or "Open...",
                       (open_opts or "path=[{path}]").replace("{path}", path),
                       check=chk_open, expect="new image, same pixels" if exact else "new image, same dims"))
    for p in sorted(SPECIMENS.glob("*.tif")) + sorted((SPECIMENS / "compr").glob("*.tif")):
        def chk_spec(c, b, p=p):
            import tifffile
            want = np.load(SPECIMENS / "compr" / "source.npy") if p.parent.name == "compr" else tifffile.imread(str(p))

            def pred(imp):
                a = px(imp, all_planes=True)
                ww = np.asarray(want)
                if imp.bit_depth() == 24 and ww.ndim == 3 and ww.shape[-1] == 3:
                    a = px(imp)
                cand = [ww, ww.reshape(-1, *ww.shape[-2:]) if ww.ndim >= 2 else ww]
                if ww.ndim == 3 and ww.shape[0] in (2, 3, 4) and ww.shape[-1] not in (3,):
                    cand.append(ww)
                for w in cand:
                    if a.shape == w.shape and np.array_equal(a, w):
                        return True, f"{imp.title!r} {a.shape} == tifffile"
                    if a.squeeze().shape == w.squeeze().shape and np.array_equal(a.squeeze(), w.squeeze()):
                        return True, f"{imp.title!r} {a.shape} == tifffile"
                return False, f"{imp.title!r} {a.shape} {a.dtype} vs tifffile {ww.shape} {ww.dtype}"
            return new_image(b, pred)
        rel = p.relative_to(SPECIMENS).as_posix()
        steps.append(S(f"specimen {rel}: open", "Open...", f"path=[{p}]", check=chk_spec,
                       expect="pixels == tifffile (compr: == source.npy)"))
    return steps


W9 = dict(name="File formats", setup=lambda c: None, steps=_fmt_steps())


# =============================================================================
# 10. Interactive tools (headless Qt event harness — never calls .show())
# =============================================================================
def _qt_mouse(etype, x, y, button=None, buttons=None, mods=None):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    if button is None:
        button = Qt.LeftButton
    if buttons is None:
        buttons = Qt.NoButton if etype == QEvent.MouseButtonRelease else button
    if mods is None:
        mods = Qt.NoModifier
    pt = QPointF(float(x), float(y))
    return QMouseEvent(etype, pt, pt, button, buttons, mods)


def _w10_select_tool(ctx, slot):
    from PySide6.QtCore import QEvent

    from pyfiji.ij1 import toolbar as ij_tb
    tb = ctx.store["main_win"].toolbar
    tb.mousePressEvent(_qt_mouse(QEvent.MouseButtonPress, ij_tb.button_x(slot) + 2, 12))


def _w10_click(canvas, x, y, button=None, mods=None):
    from PySide6.QtCore import QEvent
    canvas.mousePressEvent(_qt_mouse(QEvent.MouseButtonPress, x, y, button=button, mods=mods))
    canvas.mouseReleaseEvent(_qt_mouse(QEvent.MouseButtonRelease, x, y, button=button, mods=mods))


def _w10_drag(canvas, x0, y0, x1, y1, steps=4):
    from PySide6.QtCore import QEvent, Qt
    canvas.mousePressEvent(_qt_mouse(QEvent.MouseButtonPress, x0, y0))
    for i in range(1, steps + 1):
        t = i / steps
        canvas.mouseMoveEvent(_qt_mouse(QEvent.MouseMove, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                                        button=Qt.NoButton, buttons=Qt.LeftButton))
    canvas.mouseReleaseEvent(_qt_mouse(QEvent.MouseButtonRelease, x1, y1))


def _w10_drag_path(canvas, points):
    from PySide6.QtCore import QEvent, Qt
    x0, y0 = points[0]
    canvas.mousePressEvent(_qt_mouse(QEvent.MouseButtonPress, x0, y0))
    for x, y in points[1:]:
        canvas.mouseMoveEvent(_qt_mouse(QEvent.MouseMove, x, y, button=Qt.NoButton, buttons=Qt.LeftButton))
    xn, yn = points[-1]
    canvas.mouseReleaseEvent(_qt_mouse(QEvent.MouseButtonRelease, xn, yn))


def _w10_setup(ctx):
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import text_window
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.image_window import ImageWindow as QtImageWindow
    from pyfiji.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    main_win = MainWindow()
    # Keep headless listeners for TextWindow / Editor (never .show() any Qt window)
    text_window.show_listener = None
    arr = np.full((128, 128), 20, dtype=np.uint8)
    arr[40:80, 40:80] = 200
    imp = ImagePlus.from_array("w10.tif", arr)
    win = QtImageWindow(main_win, imp)
    imp.win = win
    WindowManager.set_current_image(imp)
    ctx.store["qt_app"] = app
    ctx.store["main_win"] = main_win
    ctx.store["win"] = win
    ctx.store["canvas"] = win.canvas
    ctx.store["imp"] = imp


def _w10_select_all_tools(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    tb = ctx.store["main_win"].toolbar
    seen = []
    for slot in range(12):
        _w10_select_tool(ctx, slot)
        seen.append(ij_tb.tool_id(tb.current))
    ctx.store["tools_seen"] = seen


def _w10_rect(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.RECTANGLE))
    _w10_drag(ctx.store["canvas"], 10, 15, 50, 45)


def _w10_oval(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.OVAL))
    _w10_drag(ctx.store["canvas"], 20, 20, 60, 60)


def _w10_polygon(ctx):
    from PySide6.QtCore import QEvent

    from pyfiji.ij1 import toolbar as ij_tb
    c = ctx.store["canvas"]
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.POLYGON))
    for px_, py_ in ((20, 20), (60, 20), (60, 50), (20, 50)):
        _w10_click(c, px_, py_)
    c.mouseDoubleClickEvent(_qt_mouse(QEvent.MouseButtonDblClick, 20, 50))


def _w10_freehand(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.FREEROI))
    _w10_drag_path(ctx.store["canvas"], [(20, 20), (50, 20), (50, 50), (20, 50), (20, 22)])


def _w10_line(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.LINE))
    _w10_drag(ctx.store["canvas"], 10, 10, 40, 50)


def _w10_point(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.POINT))
    _w10_click(ctx.store["canvas"], 33, 44)


def _w10_wand(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.WAND))
    _w10_click(ctx.store["canvas"], 55, 55)


def _w10_zoom(ctx):
    from PySide6.QtCore import Qt

    from pyfiji.ij1 import toolbar as ij_tb
    c = ctx.store["canvas"]
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.MAGNIFIER))
    m0 = c.mag
    _w10_click(c, 64, 64, button=Qt.LeftButton)
    m_in = c.mag
    _w10_click(c, 64, 64, button=Qt.RightButton)
    m_out = c.mag
    ctx.store["zooms"] = (m0, m_in, m_out)


def _w10_pan(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    c = ctx.store["canvas"]
    saved = (c.mag, list(c.src))
    c.state.magnification = 2.0
    c.src[:] = [0, 0, 64, 64]
    s0 = (c.src[0], c.src[1])
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.HAND))
    _w10_drag(c, 60, 60, 20, 20)
    s1 = (c.src[0], c.src[1])
    c.state.magnification = saved[0]
    c.src[:] = saved[1]
    ctx.store["pan"] = (s0, s1)


def _w10_move(ctx):
    from pyfiji.ij1 import toolbar as ij_tb
    c = ctx.store["canvas"]
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.RECTANGLE))
    _w10_drag(c, 10, 10, 40, 40)
    b0 = ctx.store["imp"].roi.bounds_rect()
    _w10_drag(c, 25, 25, 35, 40)
    b1 = ctx.store["imp"].roi.bounds_rect()
    ctx.store["moved"] = (b0, b1)


def _w10_resize(ctx):
    from pyfiji.ij1 import roi as ij_roi, toolbar as ij_tb
    c = ctx.store["canvas"]
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.RECTANGLE))
    _w10_drag(c, 10, 10, 40, 40)
    b0 = ctx.store["imp"].roi.bounds_rect()
    se_x, se_y = ij_roi.handle_positions(ctx.store["imp"].roi, c.src[0], c.src[1], c.mag)[4]
    _w10_drag(c, se_x, se_y, se_x + 20, se_y + 15)
    b1 = ctx.store["imp"].roi.bounds_rect()
    ctx.store["resized"] = (b0, b1)


def _w10_measure_drawn(ctx):
    from pyfiji.ij1 import analyzer, executer, toolbar as ij_tb
    c = ctx.store["canvas"]
    analyzer.get_results_table().reset()
    ctx.store["imp"].delete_roi()
    _w10_select_tool(ctx, ij_tb.tool_index(ij_tb.RECTANGLE))
    _w10_drag(c, 40, 40, 80, 80)
    executer.run("Measure")
    rt = analyzer.get_results_table()
    ctx.store["w10_measure"] = (
        rt.get_counter(),
        rt.get_value("Area", 0) if rt.get_counter() else None,
        rt.get_value("Mean", 0) if rt.get_counter() else None,
    )


def _w10_editor_run(ctx):
    from pyfiji.ij1 import editor as ij_editor
    from pyfiji.ui.editor import Editor
    ijm = ctx.tmp / "w10_test.ijm"
    ijm.write_text('print("before");\n', encoding="utf-8")
    ed1 = Editor(24, 80, 0, ij_editor.MENU_BAR | ij_editor.RUN_BAR)
    try:
        ed1.open(str(ctx.tmp) + "/", "w10_test.ijm")
        ed1.ta.setPlainText('print("w10_ijm_ok");\n')
        ed1.run_button.click()
    finally:
        ed1.close()
    py_file = ctx.tmp / "w10_test.py"
    py_file.write_text('from ij import IJ\nIJ.log("before")\n', encoding="utf-8")
    ed2 = Editor(24, 80, 0, ij_editor.MENU_BAR | ij_editor.RUN_BAR)
    try:
        ed2.open(str(ctx.tmp) + "/", "w10_test.py")
        ed2.ta.setPlainText('from ij import IJ\nIJ.log("w10_py_ok")\n')
        ed2.run_button.click()
    finally:
        ed2.close()


W10 = dict(name="Interactive tools", main_thread=True, setup=_w10_setup, steps=[
    S("select each toolbar tool", api=_w10_select_all_tools, api_desc="Qt Toolbar mousePressEvent on all 12 slots",
      check=lambda c, b: ok(len(set(c.store["tools_seen"])) == 12, f"12 unique tools: {c.store['tools_seen']}"),
      expect="all 12 built-in toolbar tools selectable"),
    S("drag a rectangle", api=_w10_rect, api_desc="Qt Canvas drag with RECTANGLE tool",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 0 and c.store["imp"].roi.bounds_rect() == (10, 15, 40, 30),
                            f"roi={c.store['imp'].roi.type if c.store['imp'].roi else None} bounds={c.store['imp'].roi.bounds_rect() if c.store['imp'].roi else None}"),
      expect="RECTANGLE (10, 15, 40, 30)"),
    S("drag an oval", api=_w10_oval, api_desc="Qt Canvas drag with OVAL tool",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 1 and c.store["imp"].roi.bounds_rect() == (20, 20, 40, 40),
                            f"roi={c.store['imp'].roi.type if c.store['imp'].roi else None} bounds={c.store['imp'].roi.bounds_rect() if c.store['imp'].roi else None}"),
      expect="OVAL (20, 20, 40, 40)"),
    S("click out a polygon", api=_w10_polygon, api_desc="Qt Canvas multi-click + double-click with POLYGON tool",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 2 and c.store["imp"].roi.state == 3 and len(c.store["imp"].roi.xs) == 4,
                            f"roi={c.store['imp'].roi.type if c.store['imp'].roi else None} state={c.store['imp'].roi.state if c.store['imp'].roi else None} n={len(c.store['imp'].roi.xs) if c.store['imp'].roi and c.store['imp'].roi.xs else 0}"),
      expect="POLYGON NORMAL with 4 vertices"),
    S("drag a freehand selection", api=_w10_freehand, api_desc="Qt Canvas path drag with FREEROI tool",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 3 and c.store["imp"].roi.state == 3 and c.store["imp"].roi.width > 0,
                            f"roi={c.store['imp'].roi.type if c.store['imp'].roi else None} bounds={c.store['imp'].roi.bounds_rect() if c.store['imp'].roi else None}"),
      expect="FREEROI NORMAL non-empty"),
    S("drag a straight line", api=_w10_line, api_desc="Qt Canvas drag with LINE tool",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 5 and abs(c.store["imp"].roi.get_length() - 50.0) < 1e-6,
                            f"type={c.store['imp'].roi.type if c.store['imp'].roi else None} len={c.store['imp'].roi.get_length() if c.store['imp'].roi else None}"),
      expect="LINE length 50.0"),
    S("click a point", api=_w10_point, api_desc="Qt Canvas click with POINT tool",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 10 and c.store["imp"].roi.xs == (33,) and c.store["imp"].roi.ys == (44,),
                            f"type={c.store['imp'].roi.type if c.store['imp'].roi else None} pt=({c.store['imp'].roi.xs if c.store['imp'].roi else None}, {c.store['imp'].roi.ys if c.store['imp'].roi else None})"),
      expect="POINT at (33, 44)"),
    S("wand click", api=_w10_wand, api_desc="Qt Canvas click with WAND tool on 40x40 bright square",
      check=lambda c, b: ok(c.store["imp"].roi is not None and c.store["imp"].roi.type == 4 and c.store["imp"].roi.bounds_rect() == (40, 40, 40, 40),
                            f"type={c.store['imp'].roi.type if c.store['imp'].roi else None} bounds={c.store['imp'].roi.bounds_rect() if c.store['imp'].roi else None}"),
      expect="TRACED_ROI bounding (40, 40, 40, 40)"),
    S("zoom in and out", api=_w10_zoom, api_desc="Qt Canvas left/right click with MAGNIFIER tool",
      check=lambda c, b: ok(c.store["zooms"][1] > c.store["zooms"][0] and c.store["zooms"][2] == c.store["zooms"][0],
                            f"mags={c.store['zooms']}"),
      expect="magnifier left-click zooms in and right-click restores"),
    S("pan", api=_w10_pan, api_desc="Qt Canvas drag with HAND tool while zoomed in",
      check=lambda c, b: ok(c.store["pan"][1] != c.store["pan"][0], f"src_rect {c.store['pan'][0]} -> {c.store['pan'][1]}"),
      expect="src_rect shifts on HAND drag"),
    S("move a selection", api=_w10_move, api_desc="Qt Canvas drag inside existing RECTANGLE",
      check=lambda c, b: ok(c.store["moved"] == ((10, 10, 30, 30), (20, 25, 30, 30)),
                            f"bounds {c.store['moved'][0]} -> {c.store['moved'][1]}"),
      expect="bounds shifted by (+10, +15)"),
    S("resize a selection by a handle", api=_w10_resize, api_desc="Qt Canvas drag SE handle of RECTANGLE",
      check=lambda c, b: ok(c.store["resized"] == ((10, 10, 30, 30), (10, 10, 50, 45)),
                            f"bounds {c.store['resized'][0]} -> {c.store['resized'][1]}"),
      expect="bounds resized (30,30) -> (50,45)"),
    S("Measure the drawn selection", api=_w10_measure_drawn, api_desc="Qt Canvas drag RECTANGLE over bright square + executer.run('Measure')",
      check=lambda c, b: ok(c.store["w10_measure"][0] == 1 and abs(c.store["w10_measure"][1] - 1600.0) < 1e-6 and abs(c.store["w10_measure"][2] - 200.0) < 1e-6,
                            f"rows={c.store['w10_measure'][0]} Area={c.store['w10_measure'][1]} Mean={c.store['w10_measure'][2]}"),
      expect="Area 1600, Mean 200"),
    S("Editor opens, edits, and runs (.ijm and .py)", api=_w10_editor_run, api_desc="Qt Editor open + edit + Run button click (.ijm & .py)",
      check=lambda c, b: ok(any("w10_ijm_ok" in str(ln) for ln in c.logs_since(b)) and any("w10_py_ok" in str(ln) for ln in c.logs_since(b)),
                            f"logs={c.logs_since(b)}"),
      expect="both edited .ijm and .py run from Editor Run button"),
])


WORKFLOWS = {1: W1, 2: W2, 3: W3, 4: W4, 5: W5, 6: W6, 7: W7, 8: W8, 9: W9, 10: W10}
