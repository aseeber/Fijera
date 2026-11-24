"""NOT A TRANSCRIPTION — stable public Python API for PyFiji (ADR 0023, #102).

Provides a clean, Pythonic facade over `pyfiji.ij1` for scripts, notebooks, and Layer-B
plugins:

  * `to_numpy` / `from_numpy`: zero-copy `ImagePlus` <-> NumPy conversion for 8-bit,
    16-bit, 32-bit float, RGB, stacks, and 5D `(T, Z, C, H, W)` hyperstacks.
  * `roi_to_mask` / `mask_to_roi`: 2D boolean mask <-> ImageJ `Roi` conversion.
  * `results_to_dicts` / `dicts_to_results`: `ResultsTable` <-> list of row dicts.
  * `active_image`, `open_image`, `save_ome_tiff`, `run`: high-level session helpers.
"""
from __future__ import annotations

import math
import os
import pathlib
import sys
from collections.abc import Iterable, Mapping

import numpy as np

from pyfiji.ij1 import (
    analyzer,
    color_processor,
    executer,
    image_plus,
    image_processor,
    macro,
    opener,
    roi as roi_module,
    shortfall,
    threshold_to_selection,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

__all__ = [
    "to_numpy",
    "from_numpy",
    "roi_to_mask",
    "mask_to_roi",
    "results_to_dicts",
    "dicts_to_results",
    "active_image",
    "open_image",
    "save_ome_tiff",
    "run",
]


def _planes_to_5d(imp: ImagePlus) -> np.ndarray:
    """Return the `(nT, nZ, nC, H, W)` backing array (zero-copy for `ArrayPlanes`)."""
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        return planes.array
    nT, nZ, nC, h, w = planes.shape
    out = np.empty((nT, nZ, nC, h, w), dtype=planes.dtype)
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                out[t, z, c] = planes.plane(t, z, c)
    return out


def _unpack_rgb_view(arr: np.ndarray) -> np.ndarray:
    """View packed `0xFFRRGGBB` `uint32` array as `(..., 3)` `uint8` RGB without copying
    when memory layout permits."""
    if arr.dtype == np.uint32 and arr.strides[-1] == arr.itemsize:
        bytes_view = arr.view(np.uint8).reshape(*arr.shape, 4)
        if sys.byteorder == "little":
            # Little-endian 0xAARRGGBB is [B, G, R, A] in memory -> slice [2, 1, 0] = [R, G, B].
            return bytes_view[..., 2::-1]
        return bytes_view[..., 1:4]
    packed = np.asarray(arr, dtype=np.uint32)
    r = ((packed >> 16) & 0xFF).astype(np.uint8)
    g = ((packed >> 8) & 0xFF).astype(np.uint8)
    b = (packed & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def to_numpy(
    imp: ImagePlus,
    *,
    copy: bool = False,
    hyperstack: bool = False,
    slice_index: int | None = None,
) -> np.ndarray:
    """Return a NumPy view (or copy) of `imp`'s pixel buffer.

    Shape conventions:
      * Single grayscale plane (or `slice_index` specified) -> `(H, W)`
      * Grayscale stack (`hyperstack=False`) -> `(N, H, W)` where `N = nT * nZ * nC`
      * Any image with `hyperstack=True` -> `(T, Z, C, H, W)`
      * `COLOR_RGB` image -> appends a trailing channel axis of size 3 (`uint8` RGB):
        `(H, W, 3)`, `(N, H, W, 3)`, or `(T, Z, C, H, W, 3)` when `hyperstack=True`.

    When `imp` is backed by `ArrayPlanes` and `copy=False`, the returned array shares
    memory directly with `imp.planes.array` (zero-copy view). When `slice_index` (1-based)
    is given, only that single plane is read (preserving O(1) lazy reads on virtual stacks).
    """
    if slice_index is not None:
        c, z, t = imp.position_from_index(int(slice_index))
        view = imp.planes.plane(t - 1, z - 1, c - 1)
        if imp.image_type == COLOR_RGB:
            view = _unpack_rgb_view(view)
        if copy:
            return np.array(view, copy=True)
        return view

    arr5d = _planes_to_5d(imp)
    nT, nZ, nC, h, w = arr5d.shape

    if hyperstack:
        view = arr5d
    elif nT == 1 and nZ == 1 and nC == 1:
        view = arr5d[0, 0, 0]
    elif nT == 1 and nC == 1:
        view = arr5d[0, :, 0]
    elif nZ == 1 and nC == 1:
        view = arr5d[:, 0, 0]
    elif nT == 1 and nZ == 1:
        view = arr5d[0, 0, :]
    else:
        view = arr5d.reshape(nT * nZ * nC, h, w)

    if imp.image_type == COLOR_RGB:
        view = _unpack_rgb_view(view)

    if copy:
        return np.array(view, copy=True)
    return view


def from_numpy(
    arr,
    title: str = "Untitled",
    *,
    rgb: bool = False,
    calibration=None,
    show: bool = False,
) -> ImagePlus:
    """Wrap a NumPy array into an `ImagePlus`.

    Supported dtypes and shapes:
      * `uint8`, `uint16`, `float32`: wrapped directly (zero-copy for non-RGB arrays).
      * `float64`, `float16`: converted explicitly to `float32` (`GRAY32`).
      * `bool`: converted explicitly to `uint8` (`0` / `255`, ImageJ binary convention).
      * Signed or wider integers (`int8`, `int16`, `int32`, `int64`, `uint32`, `uint64`):
        converted explicitly to `float32` (`GRAY32`) so negative values are preserved and
        `uint32` is not misread as packed RGB.
      * When `rgb=True`: expects trailing axis of size 3 (or 4, taking RGB channels) with
        shape `(H, W, 3)`, `(N, H, W, 3)`, or `(T, Z, C, H, W, 3)` and packs into
        `COLOR_RGB` `uint32` (`0xFFRRGGBB`).
      * When `rgb=False`: expects `(H, W)`, `(N, H, W)`, or `(T, Z, C, H, W)`.

    When `show=True`, displays `imp` through `imp.show()` if a display listener or batch
    mode is active, or registers it as the current image on `WindowManager` when running
    purely headlessly.
    """
    data = np.asarray(arr)
    if rgb:
        if data.ndim not in (3, 4, 6) or data.shape[-1] not in (3, 4):
            raise ValueError(
                "rgb=True expects shape (H, W, 3), (N, H, W, 3), or (T, Z, C, H, W, 3); "
                f"got {data.shape}"
            )
        channels = data[..., :3]
        if channels.dtype == np.bool_:
            channels = np.where(channels, np.uint8(255), np.uint8(0))
        elif channels.dtype != np.uint8:
            channels = np.clip(np.rint(channels), 0, 255).astype(np.uint8)
        packed = color_processor.pack_rgb(channels)
        imp = ImagePlus(
            title,
            ArrayPlanes(packed),
            image_type=COLOR_RGB,
            calibration=calibration,
        )
    else:
        if data.ndim not in (2, 3, 5):
            raise ValueError(
                "expected a 2-D (H, W), 3-D (N, H, W), or 5-D (T, Z, C, H, W) array; "
                f"got shape {data.shape} (pass rgb=True for channel-last RGB)"
            )
        if data.dtype == np.uint8:
            image_type = GRAY8
        elif data.dtype == np.uint16:
            image_type = GRAY16
        elif data.dtype == np.float32:
            image_type = GRAY32
        elif data.dtype == np.bool_:
            data = np.where(data, np.uint8(255), np.uint8(0))
            image_type = GRAY8
        elif np.issubdtype(data.dtype, np.floating) or np.issubdtype(data.dtype, np.integer):
            data = data.astype(np.float32)
            image_type = GRAY32
        else:
            raise TypeError(f"unsupported array dtype for ImagePlus: {data.dtype}")

        imp = ImagePlus(
            title,
            ArrayPlanes(data),
            image_type=image_type,
            calibration=calibration,
        )
        if image_type in (GRAY16, GRAY32):
            imp.reset_display_range()

    if show:
        if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
            imp.show()
        else:
            WindowManager.set_current_image(imp)
    return imp


def _rounded_rect_mask(w: int, h: int, corner_diameter: int) -> np.ndarray:
    """Cleanroom rasterisation of a rounded rectangle within its `(h, w)` bounding box."""
    r = min(corner_diameter / 2.0, w / 2.0, h / 2.0)
    yy, xx = np.ogrid[:h, :w]
    cx = np.clip(xx + 0.5, r, w - r)
    cy = np.clip(yy + 0.5, r, h - r)
    return ((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) <= (r * r)


def roi_to_mask(roi: Roi | None, shape: tuple[int, int]) -> np.ndarray:
    """Convert an ImageJ `Roi` into a 2D boolean mask of `shape = (H, W)`.

    Supports `RECTANGLE` (including rounded rectangles), `OVAL`, `POLYGON`, `FREEROI`,
    `TRACED_ROI`, `COMPOSITE` (`ShapeRoi`), `POINT`, and `LINE`. Returns an all-`False`
    mask when `roi is None` or lies completely outside `shape`.
    """
    if len(shape) != 2:
        raise ValueError(f"shape must be a 2-tuple (H, W); got {shape!r}")
    H, W = int(shape[0]), int(shape[1])
    out = np.zeros((H, W), dtype=bool)
    if roi is None or H <= 0 or W <= 0:
        return out

    x, y, w, h = roi.bounds_rect()
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)

    if roi.type == roi_module.POINT:
        xs = roi.xs if roi.xs else (roi.x,)
        ys = roi.ys if roi.ys else (roi.y,)
        for px, py in zip(xs, ys):
            ix, iy = int(px), int(py)
            if 0 <= ix < W and 0 <= iy < H:
                out[iy, ix] = True
        return out

    if roi.type == roi_module.LINE and len(roi.xs) >= 2 and len(roi.ys) >= 2:
        x_a, y_a = float(roi.xs[0]), float(roi.ys[0])
        x_b, y_b = float(roi.xs[1]), float(roi.ys[1])
        steps = max(int(math.ceil(max(abs(x_b - x_a), abs(y_b - y_a)))), 1)
        ts = np.linspace(0.0, 1.0, steps + 1)
        ix = np.rint(x_a + ts * (x_b - x_a)).astype(int)
        iy = np.rint(y_a + ts * (y_b - y_a)).astype(int)
        valid = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
        out[iy[valid], ix[valid]] = True
        return out

    if x0 >= x1 or y0 >= y1:
        return out

    try:
        local = roi_module.get_mask(roi)
    except shortfall.NotTranscribed:
        if roi.type == roi_module.RECTANGLE and roi.corner_diameter > 0:
            local = _rounded_rect_mask(w, h, roi.corner_diameter)
        else:
            raise

    if local is None:
        out[y0:y1, x0:x1] = True
    else:
        sub = local[(y0 - y):(y1 - y), (x0 - x):(x1 - x)]
        out[y0:y1, x0:x1] = np.asarray(sub, dtype=bool)
    return out


def mask_to_roi(mask) -> Roi | None:
    """Convert a 2D boolean mask into an ImageJ selection `Roi`.

    Delegates to `threshold_to_selection.convert`, returning `None` when the mask has no
    `True` pixels, a `RECTANGLE` for a single axis-aligned box, a `TRACED_ROI` polygon for
    a single region, or a `COMPOSITE` `ShapeRoi` for regions with holes or multiple
    disconnected components.
    """
    arr = np.asarray(mask, dtype=bool)
    if arr.ndim != 2:
        raise ValueError(f"mask must be 2-D; got shape {arr.shape}")
    if not np.any(arr):
        return None
    u8 = np.where(arr, np.uint8(255), np.uint8(0))
    plane = image_processor.Plane(u8, GRAY8)
    return threshold_to_selection.convert(plane, 255, 255)


def results_to_dicts(rt: ResultsTable | None = None) -> list[dict[str, float | str | None]]:
    """Convert a `ResultsTable` (or the active system ResultsTable) into a list of dicts."""
    table = analyzer.get_results_table() if rt is None else rt
    if table is None or table.size() == 0:
        return []

    n_rows = table.size()
    has_labels = table._row_labels is not None
    label_heading = table.row_label_heading or "Label"

    live_cols: list[tuple[int, str]] = []
    for idx in range(table.get_last_column() + 1):
        if table.column_exists(idx):
            heading = table.get_column_heading(idx) or f"C{idx + 1}"
            live_cols.append((idx, heading))

    str_cols = table._string_columns or {}
    rows: list[dict[str, float | str | None]] = []
    for r in range(n_rows):
        row: dict[str, float | str | None] = {}
        if has_labels:
            row[label_heading] = table.get_label(r)
        for idx, heading in live_cols:
            s_col = str_cols.get(idx)
            if s_col is not None and r < len(s_col) and s_col[r] is not None:
                row[heading] = s_col[r]
            else:
                row[heading] = table.get_value_as_double(idx, r)
        rows.append(row)
    return rows


def dicts_to_results(
    rows: Iterable[Mapping[str, object]],
    title: str = "Results",
    show: bool = False,
) -> ResultsTable:
    """Create a `ResultsTable` from an iterable of row dicts.

    String values under `"Label"` populate the row-label column; all other string values
    are stored as string cells and numeric values as floats. When `show=True`, displays
    the table (or installs it as the system ResultsTable when `title == "Results"` in a
    headless session).
    """
    rt = ResultsTable()
    rt.title = title
    for row in rows:
        rt.increment_counter()
        for key, val in row.items():
            col_name = str(key)
            if col_name == "Label" and isinstance(val, str):
                rt.add_label(val)
            elif val is None:
                rt.add_value(col_name, math.nan)
            elif isinstance(val, str):
                rt.add_value(col_name, val)
            else:
                rt.add_value(col_name, float(val))

    if show:
        if title == "Results" and IJ.get_text_panel() is None:
            rt.show(title)
            analyzer.set_results_table(rt)
        else:
            rt.show(title)
    return rt


def active_image() -> ImagePlus | None:
    """Return the currently active `ImagePlus` (respecting per-thread temp images), or `None`."""
    return WindowManager.current_image


def open_image(path: str | os.PathLike, *, virtual: bool = False) -> ImagePlus:
    """Open an image file from disk and return its `ImagePlus`.

    When `virtual=True`, opens multi-page TIFF / OME-TIFF stacks lazily via
    `pyfiji.ext.virtual_stack.open_virtual_tiff` without loading the full pixel cube.
    """
    if virtual:
        from pyfiji.ext.virtual_stack import open_virtual_tiff

        return open_virtual_tiff(path)
    from pyfiji.ext import readers

    readers.install()
    return opener.open_image(os.fspath(path))


def save_ome_tiff(
    imp: ImagePlus,
    path: str | os.PathLike[str],
    *,
    compression: str | None = None,
    channel_names: Iterable[str | None] | None = None,
) -> pathlib.Path:
    """Save `imp` as an OME-TIFF (2D, 3D stack, or 5D hyperstack) preserving calibration.

    Delegates to `pyfiji.ext.writers.save_ome_tiff`.
    """
    from pyfiji.ext.writers import save_ome_tiff as _save_ome_tiff

    return _save_ome_tiff(
        imp,
        path,
        compression=compression,
        channel_names=channel_names,
    )


def run(command: str, options: str = "", imp: ImagePlus | None = None):
    """Run a registered PyFiji / ImageJ command synchronously with macro `options`."""
    return executer.run_with_options(command, options, imp=imp)
