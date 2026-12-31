"""NOT A TRANSCRIPTION — Layer-B headless Jupyter/IPython display helpers (ADR 0023).

Provides rich notebook and IPython representations without Qt (`PySide6`) or
matplotlib dependencies, reusing `pyfiji.ext.reporting`:

  * `render_image_png`: active-slice composite/LUT `(H, W, 3)` PNG bytes (virtual-stack
    safe: reads only the active `(z, t)` slice).
  * `render_image_html`: self-contained HTML card with embedded PNG preview, title,
    dimension/dtype/calibration badges, display range, and inline SVG histogram.
  * `render_results_html`: styled HTML table for `ResultsTable` with row/column summary.
  * `render_roi_svg`: clean inline vector SVG preview for `Roi`, `Overlay`, `RoiManager`,
    and `Plot`.
  * `register_ipython_display`: registers MIME formatters on an active IPython shell.
  * `show_notebook`: renders an `ImagePlus` in Jupyter/IPython with optional `ipywidgets`
    Z/T scrubber fallback.
  * `install`: idempotently attaches `_repr_html_`, `_repr_png_`, and `_repr_svg_` onto
    core `pyfiji.ij1` (and imported `ij`) classes with zero menu or command additions.
"""
from __future__ import annotations

import base64
import html
import math
import sys
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from pyfiji.ext import reporting
from pyfiji.ij1 import (
    byte_processor,
    composite_image,
    float_processor,
    image_processor,
    short_processor,
)
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
    java_int_cast,
)
from pyfiji.ij1.lut import grayscale as _grayscale_lut
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.plot import Plot, PlotObject
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import (
    ANGLE,
    COMPOSITE,
    FREELINE,
    FREEROI,
    LINE,
    OVAL,
    POINT,
    POLYGON,
    POLYLINE,
    RECTANGLE,
    TRACED_ROI,
    Roi,
)
from pyfiji.ij1.roi_manager import RoiManager

__all__ = [
    "install",
    "register_ipython_display",
    "render_image_html",
    "render_image_png",
    "render_results_html",
    "render_roi_svg",
    "show_notebook",
]

_IMAGE_TYPE_NAMES: dict[int, str] = {
    GRAY8: "uint8",
    GRAY16: "uint16",
    GRAY32: "float32",
    COLOR_256: "indexed uint8",
    COLOR_RGB: "RGB",
}

_DISPLAY_HOOK_MARKER = "_fijera_display_hook"


def _unwrap(obj: Any) -> Any:
    """Unwrap an `ij` camelCase facade wrapper if present without importing `ij`."""
    return getattr(obj, "_inner", obj)


def _validate_int(value: Any, name: str, *, minimum: int | None = None) -> int:
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if isinstance(value, (int, np.integer)):
        iv = int(value)
    elif isinstance(value, (float, np.floating)) and math.isfinite(float(value)) and float(value).is_integer():
        iv = int(value)
    else:
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if minimum is not None and iv < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {iv}")
    return iv


def _resolve_slice_indices(
    imp: ImagePlus | np.ndarray,
    slice_z: int | None,
    frame_t: int | None,
) -> tuple[int, int]:
    """Return 0-based `(z_idx, t_idx)` clamped/validated against `imp`."""
    if isinstance(imp, ImagePlus):
        _, pz, pt = imp.position_from_index(imp.current_slice)
        z_idx = (pz - 1) if slice_z is None else _validate_int(slice_z, "slice_z")
        t_idx = (pt - 1) if frame_t is None else _validate_int(frame_t, "frame_t")
        if z_idx < 0 or z_idx >= imp.n_slices:
            raise IndexError(f"slice_z {z_idx} out of range for nZ={imp.n_slices}")
        if t_idx < 0 or t_idx >= imp.n_frames:
            raise IndexError(f"frame_t {t_idx} out of range for nT={imp.n_frames}")
        return z_idx, t_idx

    arr = np.asarray(imp)
    if arr.ndim == 4:
        n_z, n_t = arr.shape[0], 1
    elif arr.ndim == 5:
        n_t, n_z = arr.shape[0], arr.shape[1]
    else:
        n_z, n_t = 1, 1
    z_idx = 0 if slice_z is None else _validate_int(slice_z, "slice_z")
    t_idx = 0 if frame_t is None else _validate_int(frame_t, "frame_t")
    if z_idx < 0 or z_idx >= n_z:
        raise IndexError(f"slice_z {z_idx} out of range for nZ={n_z}")
    if t_idx < 0 or t_idx >= n_t:
        raise IndexError(f"frame_t {t_idx} out of range for nT={n_t}")
    return z_idx, t_idx


def _active_slice_pixels(
    imp: ImagePlus | np.ndarray,
    z_idx: int,
    t_idx: int,
    channels: Sequence[int] | None = None,
) -> np.ndarray:
    """Read ONLY the `(t_idx, z_idx)` slice pixels (never materializing other planes)."""
    if isinstance(imp, ImagePlus):
        if imp.image_type == COLOR_RGB:
            rgb = reporting._unpack_rgb_plane(imp.planes.plane(t_idx, z_idx, 0))
            if channels is not None:
                ch_list = [int(c) for c in channels]
                return rgb[..., ch_list[0]] if len(ch_list) == 1 else rgb[..., ch_list]
            return rgb
        n_c = int(imp.n_channels)
        ch_list = list(range(n_c)) if channels is None else [int(c) for c in channels]
        if len(ch_list) == 1:
            return np.asarray(imp.planes.plane(t_idx, z_idx, ch_list[0]))
        return np.stack(
            [np.asarray(imp.planes.plane(t_idx, z_idx, c)) for c in ch_list],
            axis=0,
        )
    arr = np.asarray(imp)
    if arr.ndim == 4:
        return arr[z_idx]
    if arr.ndim == 5:
        return arr[t_idx, z_idx]
    return arr


def _plane_display_indices(
    imp: ImagePlus,
    plane: np.ndarray,
    c_idx: int,
    *,
    allow_threshold: bool,
) -> np.ndarray:
    """Map one 2-D plane to 8-bit LUT indices without reading any other slice."""
    painted = allow_threshold and imp.base_color_model is not None and imp.is_threshold()
    lut = imp.luts[c_idx] if c_idx < len(imp.luts) else imp.luts[0]
    if imp.image_type in (GRAY8, COLOR_256):
        if painted:
            return np.asarray(plane, dtype=np.uint8)
        if lut.is_set and not (imp.composite and lut.min == 0.0 and lut.max == 0.0):
            lo, hi = float(lut.min), float(lut.max)
            if hi < lo:
                lo, hi = 0.0, 255.0
        else:
            lo, hi = 0.0, 255.0
        return byte_processor.to_display(plane, lo, hi)

    if lut.is_set and not (imp.composite and lut.min == 0.0 and lut.max == 0.0):
        lo, hi = float(lut.min), float(lut.max)
    elif imp.image_type == GRAY32:
        lo, hi = float_processor.find_min_and_max(plane)
    elif plane.size:
        lo, hi = float(np.min(plane)), float(np.max(plane))
    else:
        lo, hi = 0.0, 0.0

    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        if imp.image_type == GRAY32:
            if painted and imp.lut_update_mode < image_processor.NO_LUT_UPDATE:
                if imp.lut_update_mode == image_processor.BLACK_AND_WHITE_LUT:
                    return np.where(
                        (plane >= imp.min_threshold) & (plane <= imp.max_threshold),
                        np.uint8(255), np.uint8(0),
                    )
                if imp.lut_update_mode == image_processor.RED_LUT:
                    scale = 255.0 / (hi - lo) if hi != lo else float("inf")
                    v = plane.astype(np.float64) - float(lo)
                    np.maximum(v, 0.0, out=v)
                    ival = float_processor.java_int(v * scale + 0.5)
                    disp = np.clip(ival, 0, 254).astype(np.uint8)
                    disp[(plane >= imp.min_threshold) & (plane <= imp.max_threshold)] = 255
                    return disp
            return float_processor.to_display(plane, lo, hi)

        # GRAY16
        if painted and imp.lut_update_mode < image_processor.NO_LUT_UPDATE:
            t1 = java_int_cast(imp.min_threshold)
            t2 = java_int_cast(imp.max_threshold)
            if imp.lut_update_mode == image_processor.BLACK_AND_WHITE_LUT:
                return np.where((plane >= t1) & (plane <= t2), np.uint8(255), np.uint8(0))
            if imp.lut_update_mode == image_processor.RED_LUT:
                min2, max2 = java_int_cast(lo), java_int_cast(hi)
                denom = max2 - min2 + 1
                scale = 255.0 / denom if denom > 0 else 0.0
                v = plane.astype(np.int32) - min2
                np.clip(v, 0, None, out=v)
                disp = np.clip((v * scale + 0.5).astype(np.int32), 0, 254).astype(np.uint8)
                disp[(plane >= t1) & (plane <= t2)] = 255
                return disp
        return short_processor.to_display(plane, lo, hi)


def _render_image_plus_rgb(imp: ImagePlus, z_idx: int, t_idx: int) -> np.ndarray:
    """Render an ``ImagePlus`` slice honoring composite mode, active channels, LUT, and threshold.

    Virtual-stack safe and non-mutating: reads only the requested ``(t_idx, z_idx)`` slice(s).
    """
    n_c = max(1, int(imp.n_channels))
    c_pos = min(max(int(imp.position[0]), 1), n_c)
    c_idx = c_pos - 1

    if imp.image_type == COLOR_RGB:
        packed = np.asarray(imp.planes.plane(t_idx, z_idx, c_idx), dtype=np.uint32)
        return np.stack(
            (
                ((packed >> 16) & 0xFF).astype(np.uint8),
                ((packed >> 8) & 0xFF).astype(np.uint8),
                (packed & 0xFF).astype(np.uint8),
            ),
            axis=-1,
        )

    mode = imp.display_mode if imp.display_mode is not None else composite_image.COLOR
    if imp.composite and mode == composite_image.COMPOSITE and n_c >= 2:
        active = composite_image.get_active_channels(imp)
        prop = imp.get_prop("CompositeProjection")
        projection = "SUM"
        if prop is not None:
            low = prop.lower()
            if "max" in low:
                projection = "MAX"
            elif "min" in low:
                projection = "MIN"
            elif "invert" in low:
                projection = "INVERT"

        h, w = int(imp.height), int(imp.width)
        n_active = sum(1 for c in range(n_c) if active[c])
        if n_active == 0:
            return np.zeros((h, w, 3), dtype=np.uint8)
        if projection == "INVERT":
            acc = np.zeros((h, w, 3), dtype=np.int32)
            for c in range(n_c):
                if not active[c]:
                    continue
                plane = np.asarray(imp.planes.plane(t_idx, z_idx, c))
                lo, hi = composite_image._channel_range(imp, c, plane)
                with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                    scale = np.float64(255.0) / np.float64(hi - lo)
                    v = float_processor.java_int(
                        np.floor((plane.astype(np.float64) - np.float64(lo)) * scale)
                    )
                v = np.clip(v, 0, 255).astype(np.intp)
                pal = imp.luts[c].palette
                acc += pal[np.clip(v, 0, len(pal) - 1)]
            offset = (n_active - 1) * 255
            return np.clip(acc - offset, 0, 255).astype(np.uint8)

        fill = 255 if projection == "MIN" else 0
        acc = np.full((h, w, 3), fill, dtype=np.int32)
        first = True
        for c in range(n_c):
            if not active[c]:
                continue
            plane = np.asarray(imp.planes.plane(t_idx, z_idx, c))
            idx = _plane_display_indices(imp, plane, c, allow_threshold=False)
            pal = imp.luts[c].palette
            ch_rgb = pal[np.clip(idx, 0, len(pal) - 1)].astype(np.int32)
            if first:
                acc = ch_rgb
                first = False
            elif projection == "SUM":
                acc = np.minimum(acc + ch_rgb, 255)
            elif projection == "MAX":
                acc = np.maximum(acc, ch_rgb)
            else:
                acc = np.minimum(acc, ch_rgb)
        return acc.astype(np.uint8)

    plane = np.asarray(imp.planes.plane(t_idx, z_idx, c_idx))
    idx = _plane_display_indices(imp, plane, c_idx, allow_threshold=True)
    if imp.base_color_model is not None and imp.is_threshold():
        cm = imp.color_model
    elif imp.composite and mode == composite_image.COLOR:
        cm = imp.luts[c_idx]
    else:
        cm = imp.color_model
    pal = cm.palette if cm is not None else _grayscale_lut().palette
    return np.ascontiguousarray(pal[np.clip(idx, 0, len(pal) - 1)], dtype=np.uint8)


def render_image_png(
    imp: Any,
    *,
    max_width: int = 512,
    slice_z: int | None = None,
    frame_t: int | None = None,
    channels: Sequence[int] | None = None,
) -> bytes:
    """Render the active `(z, t)` plane of `imp` to PNG bytes.

    Virtual-stack safe: reads only the single requested `(z, t)` slice across channels.
    """
    max_w = _validate_int(max_width, "max_width", minimum=1)
    target = _unwrap(imp)
    if not isinstance(target, (ImagePlus, np.ndarray)):
        target = np.asarray(target)

    z_idx, t_idx = _resolve_slice_indices(target, slice_z, frame_t)
    if isinstance(target, ImagePlus) and channels is None:
        rgb = _render_image_plus_rgb(target, z_idx, t_idx)
    else:
        rgb = reporting.render_composite_rgb(target, channels=channels, slice_z=z_idx, frame_t=t_idx)
    h, w, _ = rgb.shape
    if w > max_w:
        target_w = max_w
        target_h = max(1, int(round(h * (target_w / w))))
        rgb = reporting._resize_rgb(rgb, target_h, target_w)
    return reporting._encode_png_bytes(rgb)


def render_image_html(
    imp: Any,
    *,
    max_width: int = 512,
    slice_z: int | None = None,
    frame_t: int | None = None,
    channels: Sequence[int] | None = None,
) -> str:
    """Render an `ImagePlus` (or array) as a self-contained HTML card with SVG histogram.

    Virtual-stack safe: reads only the active `(z, t)` slice.
    """
    max_w = _validate_int(max_width, "max_width", minimum=1)
    target = _unwrap(imp)
    if not isinstance(target, (ImagePlus, np.ndarray)):
        target = np.asarray(target)

    z_idx, t_idx = _resolve_slice_indices(target, slice_z, frame_t)
    png_bytes = render_image_png(
        target,
        max_width=max_w,
        slice_z=z_idx,
        frame_t=t_idx,
        channels=channels,
    )
    png_b64 = base64.b64encode(png_bytes).decode("ascii")

    active_arr = _active_slice_pixels(target, z_idx, t_idx, channels=channels)

    if isinstance(target, ImagePlus):
        title = str(target.title or "Untitled")
        dims_badge = f"{target.width} &times; {target.height}"
        czt_badge = f"C={target.n_channels} Z={target.n_slices} T={target.n_frames}"
        dtype_name = _IMAGE_TYPE_NAMES.get(target.image_type, str(target.planes.dtype))
        depth_badge = f"{target.bit_depth()}-bit {dtype_name}"
        is_virtual = bool(target.planes.is_virtual())
        lut = target.lut
        if lut.is_set:
            dmin, dmax = float(lut.min), float(lut.max)
        elif target.image_type in (GRAY8, COLOR_256, COLOR_RGB):
            dmin, dmax = 0.0, 255.0
        else:
            finite = active_arr[np.isfinite(active_arr)] if active_arr.size else active_arr
            if finite.size:
                dmin, dmax = float(np.min(finite)), float(np.max(finite))
            else:
                dmin, dmax = float("nan"), float("nan")
        range_badge = f"Range [{dmin:g}, {dmax:g}]"
        cal = target.calibration
        cal_badge = ""
        if cal is not None and (cal.scaled() or (target.n_frames > 1 and cal.frame_interval > 0)):
            x_unit = (cal.get_x_unit() or "").strip() or "px"
            y_unit = (cal.get_y_unit() or "").strip() or x_unit
            z_unit = (cal.get_z_unit() or "").strip() or x_unit
            if y_unit == x_unit:
                parts = [f"{cal.pixel_width:g}&times;{cal.pixel_height:g} {html.escape(x_unit, quote=True)}/px"]
            else:
                parts = [
                    f"{cal.pixel_width:g} {html.escape(x_unit, quote=True)}&times;"
                    f"{cal.pixel_height:g} {html.escape(y_unit, quote=True)}/px"
                ]
            if target.n_slices > 1 and (cal.pixel_depth != 1.0 or z_unit != x_unit):
                parts.append(f"dz={cal.pixel_depth:g} {html.escape(z_unit, quote=True)}")
            if target.n_frames > 1 and cal.frame_interval > 0:
                t_unit = cal.time_unit or "s"
                parts.append(f"dt={cal.frame_interval:g} {html.escape(t_unit, quote=True)}")
            cal_badge = ", ".join(parts)
        hist_title = (
            f"Slice z={z_idx + 1}/{target.n_slices} t={t_idx + 1}/{target.n_frames}"
            if (target.n_slices > 1 or target.n_frames > 1)
            else "Intensity Histogram"
        )
        slice_badge = (
            f"z={z_idx + 1}/{target.n_slices}, t={t_idx + 1}/{target.n_frames}"
            if (target.n_slices > 1 or target.n_frames > 1)
            else ""
        )
    else:
        title = "Array"
        arr = np.asarray(target)
        dims_badge = " &times; ".join(str(s) for s in arr.shape)
        czt_badge = f"ndim={arr.ndim}"
        depth_badge = str(arr.dtype.name)
        is_virtual = False
        finite = active_arr[np.isfinite(active_arr)] if active_arr.size else active_arr
        if finite.size:
            range_badge = f"Range [{float(np.min(finite)):g}, {float(np.max(finite)):g}]"
        else:
            range_badge = "Range [-, -]"
        cal_badge = ""
        hist_title = "Intensity Histogram"
        slice_badge = ""

    hist_svg = reporting.build_histogram_svg(
        active_arr,
        bins=64,
        width=280,
        height=108,
        title=hist_title,
    )

    badges = [
        f'<span style="background:#21262d;border:1px solid #30363d;border-radius:4px;padding:2px 6px;">{dims_badge}</span>',
        f'<span style="background:#21262d;border:1px solid #30363d;border-radius:4px;padding:2px 6px;">{html.escape(czt_badge, quote=True)}</span>',
        f'<span style="background:#21262d;border:1px solid #30363d;border-radius:4px;padding:2px 6px;">{html.escape(depth_badge, quote=True)}</span>',
        f'<span style="background:#21262d;border:1px solid #30363d;border-radius:4px;padding:2px 6px;">{html.escape(range_badge, quote=True)}</span>',
    ]
    if slice_badge:
        badges.append(
            f'<span style="background:#1f3a5f;border:1px solid #388bfd;border-radius:4px;padding:2px 6px;color:#cae8ff;">{html.escape(slice_badge, quote=True)}</span>'
        )
    if is_virtual:
        badges.append(
            '<span style="background:#2d2240;border:1px solid #8957e5;border-radius:4px;padding:2px 6px;color:#d2a8ff;">virtual</span>'
        )
    if cal_badge:
        badges.append(
            f'<span style="background:#1b3328;border:1px solid #2ea043;border-radius:4px;padding:2px 6px;color:#aff5b4;">{cal_badge}</span>'
        )

    esc_title = html.escape(title, quote=True)
    return (
        '<div class="fijera-image-card" style="display:inline-block;background:#161b22;color:#e6edf3;'
        'border:1px solid #30363d;border-radius:8px;padding:12px;font-family:-apple-system,'
        'BlinkMacSystemFont,\'Segoe UI\',sans-serif;max-width:100%;">'
        f'<div style="font-weight:600;font-size:13px;margin-bottom:6px;">{esc_title}</div>'
        f'<div style="display:flex;flex-wrap:wrap;gap:6px;font-size:11px;font-family:monospace;margin-bottom:10px;">{"".join(badges)}</div>'
        '<div style="display:flex;flex-wrap:wrap;gap:12px;align-items:flex-start;">'
        f'<img src="data:image/png;base64,{png_b64}" alt="{esc_title}" '
        f'style="max-width:{max_w}px;height:auto;border-radius:4px;border:1px solid #30363d;image-rendering:pixelated;" />'
        f'<div style="flex:0 0 auto;">{hist_svg}</div>'
        "</div>"
        "</div>"
    )


def render_results_html(rt: Any, *, max_rows: int = 25) -> str:
    """Render a `ResultsTable` as a styled HTML table with summary footer."""
    limit = _validate_int(max_rows, "max_rows", minimum=1)
    table = _unwrap(rt)
    if not isinstance(table, ResultsTable):
        raise TypeError(f"Expected ResultsTable; got {type(rt).__name__}")

    n_rows = int(table.size())
    active_cols: list[tuple[int, str]] = []
    for col_idx in range(table.get_last_column() + 1):
        if table._columns[col_idx] is None:
            continue
        heading = table._headings[col_idx]
        active_cols.append((col_idx, heading if heading is not None else f"C{col_idx + 1}"))

    has_row_nums = bool(getattr(table, "_show_row_numbers", False))
    has_labels = table._row_labels is not None
    title = str(table.title or "ResultsTable")
    n_display_cols = len(active_cols) + (1 if has_labels else 0)

    header_cells: list[str] = []
    if has_row_nums:
        header_cells.append('<th style="text-align:right;color:#8b949e;padding:5px 8px;border-bottom:1px solid #30363d;">#</th>')
    if has_labels:
        lbl_head = html.escape(str(table.row_label_heading or "Label"), quote=True)
        header_cells.append(f'<th style="text-align:left;color:#c9d1d9;padding:5px 8px;border-bottom:1px solid #30363d;">{lbl_head}</th>')
    for _, heading in active_cols:
        header_cells.append(
            f'<th style="text-align:right;color:#c9d1d9;padding:5px 8px;border-bottom:1px solid #30363d;">'
            f'{html.escape(str(heading), quote=True)}</th>'
        )

    shown_rows = min(n_rows, limit)
    body_rows: list[str] = []
    for r in range(shown_rows):
        cells: list[str] = []
        if has_row_nums:
            row_num = r + int(getattr(table, "base_row_number", 1))
            cells.append(
                f'<td style="text-align:right;color:#8b949e;padding:4px 8px;border-bottom:1px solid #21262d;'
                f'font-variant-numeric:tabular-nums;">{row_num}</td>'
            )
        if has_labels:
            lbl_val = table.get_label(r)
            cells.append(
                f'<td style="text-align:left;padding:4px 8px;border-bottom:1px solid #21262d;">'
                f'{html.escape("" if lbl_val is None else str(lbl_val), quote=True)}</td>'
            )
        for col_idx, _ in active_cols:
            cell_str = table.get_string_value(col_idx, r)
            cells.append(
                f'<td style="text-align:right;padding:4px 8px;border-bottom:1px solid #21262d;'
                f'font-variant-numeric:tabular-nums;">{html.escape(str(cell_str), quote=True)}</td>'
            )
        body_rows.append(f"<tr>{''.join(cells)}</tr>")

    if not body_rows:
        col_span = max(1, len(header_cells))
        body_html = (
            f'<tr><td colspan="{col_span}" style="padding:10px 8px;color:#8b949e;text-align:center;">'
            "No rows</td></tr>"
        )
    else:
        body_html = "".join(body_rows)

    trunc_note = f" (showing first {shown_rows} of {n_rows})" if n_rows > shown_rows else ""
    esc_title = html.escape(title, quote=True)
    return (
        '<div class="fijera-results-card" style="display:inline-block;background:#161b22;color:#e6edf3;'
        'border:1px solid #30363d;border-radius:8px;padding:10px 12px;font-family:-apple-system,'
        'BlinkMacSystemFont,\'Segoe UI\',sans-serif;max-width:100%;overflow-x:auto;">'
        f'<div style="font-weight:600;font-size:13px;margin-bottom:6px;">{esc_title}</div>'
        '<table style="border-collapse:collapse;font-size:12px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">'
        f'<thead><tr>{"".join(header_cells)}</tr></thead>'
        f"<tbody>{body_html}</tbody>"
        "</table>"
        f'<div style="margin-top:6px;font-size:11px;color:#8b949e;">'
        f"{n_rows} row{'' if n_rows == 1 else 's'} &times; "
        f"{n_display_cols} col{'' if n_display_cols == 1 else 's'}{html.escape(trunc_note, quote=True)}</div>"
        "</div>"
    )


def _rgb_to_hex(color: tuple[int, int, int] | None, default: str = "#ffd43b") -> str:
    if color is None:
        return default
    try:
        r, g, b = int(color[0]) & 0xFF, int(color[1]) & 0xFF, int(color[2]) & 0xFF
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return default


def _roi_coords_bounds(roi: Roi) -> tuple[float, float, float, float]:
    """Compute `(min_x, min_y, max_x, max_y)` for `roi`."""
    if roi.type == LINE and roi.bounds is not None and len(roi.bounds) == 4:
        x1, y1, x2, y2 = (float(v) for v in roi.bounds)
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)
    pts_x = roi.x_spline if roi.x_spline is not None else roi.xs
    pts_y = roi.y_spline if roi.y_spline is not None else roi.ys
    if pts_x and pts_y:
        xs = [float(v) for v in pts_x]
        ys = [float(v) for v in pts_y]
        return min(xs), min(ys), max(xs), max(ys)
    if roi.bounds is not None and len(roi.bounds) == 4:
        bx, by, bw, bh = (float(v) for v in roi.bounds)
        return bx, by, bx + max(0.0, bw), by + max(0.0, bh)
    x0 = float(roi.x)
    y0 = float(roi.y)
    return x0, y0, x0 + max(0.0, float(roi.width)), y0 + max(0.0, float(roi.height))


def _render_plot_svg(plot_obj: Plot, svg_w: int, svg_h: int) -> str:
    """Render an `ij1.plot.Plot` into a clean standalone vector SVG."""
    pad_l, pad_r, pad_t, pad_b = 42.0, 14.0, 26.0, 32.0
    plot_w = max(10.0, svg_w - pad_l - pad_r)
    plot_h = max(10.0, svg_h - pad_t - pad_b)

    title = str(plot_obj.get_title() or "Plot")
    x_lbl = str(plot_obj.pp.x_label.label or "")
    y_lbl = str(plot_obj.pp.y_label.label or "")

    xs_all: list[np.ndarray] = []
    ys_all: list[np.ndarray] = []
    for po in plot_obj.all_plot_objects:
        if po.has_flag(PlotObject.HIDDEN):
            continue
        if po.type == PlotObject.XY_DATA and po.x_values is not None and po.y_values is not None:
            xv = np.asarray(po.x_values, dtype=np.float64)
            yv = np.asarray(po.y_values, dtype=np.float64)
            mask = np.isfinite(xv) & np.isfinite(yv)
            if np.any(mask):
                xs_all.append(xv[mask])
                ys_all.append(yv[mask])

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" '
        f'viewBox="0 0 {svg_w} {svg_h}" role="img">',
        f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" rx="6" fill="#181b20" stroke="#30363d" />',
        f'<text x="{pad_l:.1f}" y="17" fill="#e6edf3" font-family="sans-serif" font-size="11" '
        f'font-weight="600">{html.escape(title, quote=True)}</text>',
        f'<rect x="{pad_l:.1f}" y="{pad_t:.1f}" width="{plot_w:.1f}" height="{plot_h:.1f}" '
        'fill="#0f1216" stroke="#3b434f" stroke-width="1" />',
    ]

    if not xs_all:
        parts.append(
            f'<text x="{pad_l + plot_w / 2:.1f}" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
            'fill="#8b949e" font-family="monospace, sans-serif" font-size="11">Empty Plot</text>'
        )
        parts.append("</svg>")
        return "\n".join(parts)

    x_cat = np.concatenate(xs_all)
    y_cat = np.concatenate(ys_all)
    xmin, xmax = float(np.min(x_cat)), float(np.max(x_cat))
    ymin, ymax = float(np.min(y_cat)), float(np.max(y_cat))

    cmm = getattr(plot_obj, "current_min_max", None)
    if cmm and len(cmm) == 4 and all(math.isfinite(float(v)) for v in cmm):
        if float(cmm[1]) > float(cmm[0]):
            xmin, xmax = float(cmm[0]), float(cmm[1])
        if float(cmm[3]) > float(cmm[2]):
            ymin, ymax = float(cmm[2]), float(cmm[3])

    if xmax <= xmin:
        xmin -= 0.5
        xmax += 0.5
    if ymax <= ymin:
        ymin -= 0.5
        ymax += 0.5

    def map_x(val: float) -> float:
        return pad_l + ((val - xmin) / (xmax - xmin)) * plot_w

    def map_y(val: float) -> float:
        return pad_t + plot_h - ((val - ymin) / (ymax - ymin)) * plot_h

    for frac in (0.25, 0.5, 0.75):
        gx = pad_l + frac * plot_w
        gy = pad_t + frac * plot_h
        parts.append(
            f'<line x1="{gx:.1f}" y1="{pad_t:.1f}" x2="{gx:.1f}" y2="{pad_t + plot_h:.1f}" '
            'stroke="#21262d" stroke-width="1" />'
        )
        parts.append(
            f'<line x1="{pad_l:.1f}" y1="{gy:.1f}" x2="{pad_l + plot_w:.1f}" y2="{gy:.1f}" '
            'stroke="#21262d" stroke-width="1" />'
        )

    palette = ("#58a6ff", "#3fb950", "#f78166", "#d2a8ff", "#ffd43b")
    curve_idx = 0
    for po in plot_obj.all_plot_objects:
        if po.has_flag(PlotObject.HIDDEN):
            continue
        if po.type == PlotObject.XY_DATA and po.x_values is not None and po.y_values is not None:
            xv = np.asarray(po.x_values, dtype=np.float64)
            yv = np.asarray(po.y_values, dtype=np.float64)
            mask = np.isfinite(xv) & np.isfinite(yv)
            if not np.any(mask):
                continue
            color_hex = _rgb_to_hex(po.color, default=palette[curve_idx % len(palette)])
            if color_hex == "#000000":
                color_hex = palette[curve_idx % len(palette)]
            curve_idx += 1
            pts = " ".join(f"{map_x(float(px)):.2f},{map_y(float(py)):.2f}" for px, py in zip(xv[mask], yv[mask], strict=True))
            sw = max(1.2, float(po.line_width) if po.line_width > 0 else 1.5)
            if po.has_curve():
                parts.append(
                    f'<polyline fill="none" stroke="{color_hex}" stroke-width="{sw:.2f}" '
                    f'stroke-linejoin="round" points="{pts}" />'
                )
            if po.has_marker() and np.count_nonzero(mask) <= 128:
                for px, py in zip(xv[mask], yv[mask], strict=True):
                    parts.append(
                        f'<circle cx="{map_x(float(px)):.2f}" cy="{map_y(float(py)):.2f}" '
                        f'r="2.2" fill="{color_hex}" />'
                    )
        elif po.type == PlotObject.LINE_OBJ:
            color_hex = _rgb_to_hex(po.color, default="#8b949e")
            parts.append(
                f'<line x1="{map_x(po.x):.2f}" y1="{map_y(po.y):.2f}" '
                f'x2="{map_x(po.x_end):.2f}" y2="{map_y(po.y_end):.2f}" '
                f'stroke="{color_hex}" stroke-width="1.2" />'
            )

    parts.append(
        f'<text x="{pad_l - 4:.1f}" y="{pad_t + 8:.1f}" text-anchor="end" fill="#8b949e" '
        f'font-family="monospace" font-size="9">{ymax:.3g}</text>'
    )
    parts.append(
        f'<text x="{pad_l - 4:.1f}" y="{pad_t + plot_h:.1f}" text-anchor="end" fill="#8b949e" '
        f'font-family="monospace" font-size="9">{ymin:.3g}</text>'
    )
    parts.append(
        f'<text x="{pad_l:.1f}" y="{pad_t + plot_h + 12:.1f}" text-anchor="start" fill="#8b949e" '
        f'font-family="monospace" font-size="9">{xmin:.3g}</text>'
    )
    parts.append(
        f'<text x="{pad_l + plot_w:.1f}" y="{pad_t + plot_h + 12:.1f}" text-anchor="end" fill="#8b949e" '
        f'font-family="monospace" font-size="9">{xmax:.3g}</text>'
    )
    if x_lbl:
        parts.append(
            f'<text x="{pad_l + plot_w / 2:.1f}" y="{svg_h - 5:.1f}" text-anchor="middle" '
            f'fill="#c9d1d9" font-family="sans-serif" font-size="10">{html.escape(x_lbl, quote=True)}</text>'
        )
    if y_lbl:
        cy = pad_t + plot_h / 2
        parts.append(
            f'<text x="11" y="{cy:.1f}" text-anchor="middle" transform="rotate(-90 11 {cy:.1f})" '
            f'fill="#c9d1d9" font-family="sans-serif" font-size="10">{html.escape(y_lbl, quote=True)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _shape_path_to_svg(roi: Roi, map_x: Any, map_y: Any) -> str | None:
    """Convert `roi.shape` (`shape_roi.Path`) to an SVG path `d` attribute string."""
    shape = getattr(roi, "shape", None)
    segments = getattr(shape, "segments", None)
    if not segments:
        return None
    ox, oy = float(roi.x), float(roi.y)
    cmds: list[str] = []
    for seg in segments:
        if not seg:
            continue
        kind = seg[0]
        if kind == "M" and len(seg) >= 3:
            cmds.append(f"M {map_x(ox + float(seg[1])):.2f} {map_y(oy + float(seg[2])):.2f}")
        elif kind == "L" and len(seg) >= 3:
            cmds.append(f"L {map_x(ox + float(seg[1])):.2f} {map_y(oy + float(seg[2])):.2f}")
        elif kind == "Q" and len(seg) >= 5:
            cmds.append(
                f"Q {map_x(ox + float(seg[1])):.2f} {map_y(oy + float(seg[2])):.2f} "
                f"{map_x(ox + float(seg[3])):.2f} {map_y(oy + float(seg[4])):.2f}"
            )
        elif kind == "C" and len(seg) >= 7:
            cmds.append(
                f"C {map_x(ox + float(seg[1])):.2f} {map_y(oy + float(seg[2])):.2f} "
                f"{map_x(ox + float(seg[3])):.2f} {map_y(oy + float(seg[4])):.2f} "
                f"{map_x(ox + float(seg[5])):.2f} {map_y(oy + float(seg[6])):.2f}"
            )
        elif kind == "Z":
            cmds.append("Z")
    return " ".join(cmds) if cmds else None


def render_roi_svg(
    roi_or_overlay: Any,
    *,
    width: int = 256,
    height: int = 256,
) -> str:
    """Render a `Roi`, `Overlay`, `RoiManager`, `Plot`, or sequence of `Roi`s as inline SVG."""
    svg_w = _validate_int(width, "width", minimum=40)
    svg_h = _validate_int(height, "height", minimum=40)
    obj = _unwrap(roi_or_overlay)

    if isinstance(obj, Plot):
        return _render_plot_svg(obj, svg_w, svg_h)

    if isinstance(obj, Roi):
        rois = [obj]
        header = obj.name or obj.type_as_string()
    elif isinstance(obj, RoiManager):
        rois = list(obj.rois)
        header = f"RoiManager ({len(rois)})"
    elif isinstance(obj, Overlay):
        rois = list(obj)
        header = f"Overlay ({len(rois)})"
    elif isinstance(obj, Sequence) and not isinstance(obj, (str, bytes, bytearray)):
        rois = [_unwrap(r) for r in obj]
        header = f"ROIs ({len(rois)})"
    else:
        raise TypeError(
            "render_roi_svg expects a Roi, Overlay, RoiManager, Plot, or sequence of Rois; "
            f"got {type(roi_or_overlay).__name__}"
        )

    pad_l, pad_r, pad_t, pad_b = 14.0, 14.0, 24.0, 20.0
    draw_w = max(10.0, svg_w - pad_l - pad_r)
    draw_h = max(10.0, svg_h - pad_t - pad_b)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" '
        f'viewBox="0 0 {svg_w} {svg_h}" role="img">',
        f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" rx="6" fill="#181b20" stroke="#30363d" />',
        f'<text x="{pad_l:.1f}" y="16" fill="#e6edf3" font-family="sans-serif" font-size="11" '
        f'font-weight="600">{html.escape(header, quote=True)}</text>',
    ]

    if not rois:
        parts.append(
            f'<text x="{svg_w / 2:.1f}" y="{svg_h / 2:.1f}" text-anchor="middle" '
            'fill="#8b949e" font-family="monospace, sans-serif" font-size="11">Empty (0 ROIs)</text>'
        )
        parts.append("</svg>")
        return "\n".join(parts)

    bounds_list = [_roi_coords_bounds(r) for r in rois]
    min_x = min(b[0] for b in bounds_list)
    min_y = min(b[1] for b in bounds_list)
    max_x = max(b[2] for b in bounds_list)
    max_y = max(b[3] for b in bounds_list)

    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)
    scale = min(draw_w / span_x, draw_h / span_y)
    ox = pad_l + (draw_w - span_x * scale) * 0.5
    oy = pad_t + (draw_h - span_y * scale) * 0.5

    def map_x(val: float) -> float:
        return ox + (val - min_x) * scale

    def map_y(val: float) -> float:
        return oy + (val - min_y) * scale

    for roi in rois:
        stroke = _rgb_to_hex(roi.stroke_color, default="#ffd43b")
        fill = _rgb_to_hex(roi.fill_color, default="none") if roi.fill_color is not None else "none"
        fill_attr = f'fill="{fill}" fill-opacity="0.28"' if fill != "none" else 'fill="none"'
        sw = max(1.2, min(4.0, float(roi.stroke_width) if roi.stroke_width > 0 else 1.5))
        title_el = f"<title>{html.escape(str(roi.name), quote=True)}</title>" if roi.name else ""

        if roi.type == RECTANGLE:
            rx_val = map_x(float(roi.bounds[0]) if roi.bounds is not None else float(roi.x))
            ry_val = map_y(float(roi.bounds[1]) if roi.bounds is not None else float(roi.y))
            rw_val = max(1.0, (float(roi.bounds[2]) if roi.bounds is not None else float(roi.width)) * scale)
            rh_val = max(1.0, (float(roi.bounds[3]) if roi.bounds is not None else float(roi.height)) * scale)
            arc = max(0.0, 0.5 * float(roi.corner_diameter) * scale)
            rx_attr = f' rx="{arc:.2f}" ry="{arc:.2f}"' if arc > 0 else ""
            parts.append(
                f'<rect x="{rx_val:.2f}" y="{ry_val:.2f}" width="{rw_val:.2f}" height="{rh_val:.2f}"'
                f'{rx_attr} {fill_attr} stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</rect>'
            )
        elif roi.type == OVAL:
            bx = float(roi.bounds[0]) if roi.bounds is not None else float(roi.x)
            by = float(roi.bounds[1]) if roi.bounds is not None else float(roi.y)
            bw = float(roi.bounds[2]) if roi.bounds is not None else float(roi.width)
            bh = float(roi.bounds[3]) if roi.bounds is not None else float(roi.height)
            cx = map_x(bx + 0.5 * bw)
            cy = map_y(by + 0.5 * bh)
            rx_r = max(0.5, 0.5 * bw * scale)
            ry_r = max(0.5, 0.5 * bh * scale)
            parts.append(
                f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx_r:.2f}" ry="{ry_r:.2f}" '
                f'{fill_attr} stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</ellipse>'
            )
        elif roi.type == LINE:
            if roi.bounds is not None and len(roi.bounds) == 4:
                x1, y1, x2, y2 = (float(v) for v in roi.bounds)
            else:
                x1, y1 = float(roi.x), float(roi.y)
                x2, y2 = x1 + float(roi.width), y1 + float(roi.height)
            parts.append(
                f'<line x1="{map_x(x1):.2f}" y1="{map_y(y1):.2f}" '
                f'x2="{map_x(x2):.2f}" y2="{map_y(y2):.2f}" '
                f'stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</line>'
            )
        elif roi.type == POINT:
            pts_x = roi.xs if roi.xs else (roi.x,)
            pts_y = roi.ys if roi.ys else (roi.y,)
            for px, py in zip(pts_x, pts_y, strict=False):
                cx, cy = map_x(float(px)), map_y(float(py))
                parts.append(
                    f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="3.0" '
                    f'fill="{stroke}" stroke="#0f1216" stroke-width="0.8">{title_el}</circle>'
                )
        elif roi.type == COMPOSITE:
            d_attr = _shape_path_to_svg(roi, map_x, map_y)
            if d_attr:
                wind = getattr(roi.shape, "winding_rule", 1)
                fill_rule = "nonzero" if wind == 0 else "evenodd"
                parts.append(
                    f'<path d="{d_attr}" fill-rule="{fill_rule}" {fill_attr} '
                    f'stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</path>'
                )
            else:
                parts.append(
                    f'<rect x="{map_x(float(roi.x)):.2f}" y="{map_y(float(roi.y)):.2f}" '
                    f'width="{max(1.0, float(roi.width) * scale):.2f}" '
                    f'height="{max(1.0, float(roi.height) * scale):.2f}" '
                    f'{fill_attr} stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</rect>'
                )
        elif roi.type in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
            poly_x: tuple[float, ...] | tuple[int, ...] = (
                roi.x_spline if roi.x_spline is not None else roi.xs
            )
            poly_y: tuple[float, ...] | tuple[int, ...] = (
                roi.y_spline if roi.y_spline is not None else roi.ys
            )
            if poly_x and poly_y:
                pts_str = " ".join(
                    f"{map_x(float(px)):.2f},{map_y(float(py)):.2f}"
                    for px, py in zip(poly_x, poly_y, strict=False)
                )
                if roi.type in (POLYGON, FREEROI, TRACED_ROI):
                    parts.append(
                        f'<polygon points="{pts_str}" {fill_attr} '
                        f'stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</polygon>'
                    )
                else:
                    parts.append(
                        f'<polyline points="{pts_str}" fill="none" '
                        f'stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</polyline>'
                    )
            else:
                parts.append(
                    f'<rect x="{map_x(float(roi.x)):.2f}" y="{map_y(float(roi.y)):.2f}" '
                    f'width="{max(1.0, float(roi.width) * scale):.2f}" '
                    f'height="{max(1.0, float(roi.height) * scale):.2f}" '
                    f'{fill_attr} stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</rect>'
                )
        else:
            parts.append(
                f'<rect x="{map_x(float(roi.x)):.2f}" y="{map_y(float(roi.y)):.2f}" '
                f'width="{max(1.0, float(roi.width) * scale):.2f}" '
                f'height="{max(1.0, float(roi.height) * scale):.2f}" '
                f'{fill_attr} stroke="{stroke}" stroke-width="{sw:.2f}">{title_el}</rect>'
            )

    parts.append(
        f'<text x="{svg_w - pad_r:.1f}" y="{svg_h - 6:.1f}" text-anchor="end" '
        f'fill="#8b949e" font-family="monospace" font-size="9">'
        f'[{min_x:g},{min_y:g}]..[{max_x:g},{max_y:g}]</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def _attach_hook(cls: type[Any] | None, attr: str, fn: Any) -> None:
    if cls is None:
        return
    existing = cls.__dict__.get(attr)
    if existing is not None and getattr(existing, _DISPLAY_HOOK_MARKER, False):
        return
    setattr(fn, _DISPLAY_HOOK_MARKER, True)
    setattr(cls, attr, fn)


def _attach_all_hooks() -> None:
    def _img_repr_html(self: Any) -> str:
        return render_image_html(self)

    def _img_repr_png(self: Any) -> bytes:
        return render_image_png(self)

    def _rt_repr_html(self: Any) -> str:
        return render_results_html(self)

    def _roi_repr_svg(self: Any) -> str:
        return render_roi_svg(self)

    _attach_hook(ImagePlus, "_repr_html_", _img_repr_html)
    _attach_hook(ImagePlus, "_repr_png_", _img_repr_png)
    _attach_hook(ResultsTable, "_repr_html_", _rt_repr_html)
    for cls in (Roi, Overlay, RoiManager, Plot):
        _attach_hook(cls, "_repr_svg_", _roi_repr_svg)

    ij_mod = sys.modules.get("ij")
    if ij_mod is not None:
        _attach_hook(getattr(ij_mod, "ImagePlus", None), "_repr_html_", _img_repr_html)
        _attach_hook(getattr(ij_mod, "ImagePlus", None), "_repr_png_", _img_repr_png)

    ij_measure = sys.modules.get("ij.measure")
    if ij_measure is not None:
        _attach_hook(getattr(ij_measure, "ResultsTable", None), "_repr_html_", _rt_repr_html)

    ij_gui = sys.modules.get("ij.gui")
    if ij_gui is not None:
        for name in ("Roi", "Overlay", "Plot"):
            _attach_hook(getattr(ij_gui, name, None), "_repr_svg_", _roi_repr_svg)

    ij_frame = sys.modules.get("ij.plugin.frame")
    if ij_frame is not None:
        _attach_hook(getattr(ij_frame, "RoiManager", None), "_repr_svg_", _roi_repr_svg)


def install(menus: Any = None) -> list[str]:
    """Attach Jupyter/IPython rich display methods idempotently.

    Accepts `menus=None` for compatibility with `pyfiji.ext.install(menus)`, adds zero
    menu rows and zero commands (`invented == 0`), and always returns `[]`.
    """
    _ = menus
    _attach_all_hooks()
    return []


def register_ipython_display(ip: Any = None) -> bool:
    """Register HTML/PNG/SVG formatters on an IPython shell's `DisplayFormatter`.

    Returns `True` if registration succeeded, or `False` when IPython is unavailable or
    no active shell exists.
    """
    install()
    if ip is None:
        try:
            from IPython import get_ipython

            ip = get_ipython()
        except ImportError:
            return False
    if ip is None:
        return False

    display_formatter = getattr(ip, "display_formatter", None)
    formatters = getattr(display_formatter, "formatters", None)
    if not isinstance(formatters, Mapping):
        return False

    registered = False
    html_fmt = formatters.get("text/html")
    if html_fmt is not None and hasattr(html_fmt, "for_type"):
        html_fmt.for_type(ImagePlus, lambda obj: render_image_html(obj))
        html_fmt.for_type(ResultsTable, lambda obj: render_results_html(obj))
        ij_mod = sys.modules.get("ij")
        if ij_mod is not None and hasattr(ij_mod, "ImagePlus"):
            html_fmt.for_type(ij_mod.ImagePlus, lambda obj: render_image_html(obj))
        ij_measure = sys.modules.get("ij.measure")
        if ij_measure is not None and hasattr(ij_measure, "ResultsTable"):
            html_fmt.for_type(ij_measure.ResultsTable, lambda obj: render_results_html(obj))
        registered = True

    png_fmt = formatters.get("image/png")
    if png_fmt is not None and hasattr(png_fmt, "for_type"):
        png_fmt.for_type(ImagePlus, lambda obj: render_image_png(obj))
        ij_mod = sys.modules.get("ij")
        if ij_mod is not None and hasattr(ij_mod, "ImagePlus"):
            png_fmt.for_type(ij_mod.ImagePlus, lambda obj: render_image_png(obj))
        registered = True

    svg_fmt = formatters.get("image/svg+xml")
    if svg_fmt is not None and hasattr(svg_fmt, "for_type"):
        for cls in (Roi, Overlay, RoiManager, Plot):
            svg_fmt.for_type(cls, lambda obj: render_roi_svg(obj))
        ij_gui = sys.modules.get("ij.gui")
        if ij_gui is not None:
            for name in ("Roi", "Overlay", "Plot"):
                ij_cls: Any = getattr(ij_gui, name, None)
                if ij_cls is not None:
                    svg_fmt.for_type(ij_cls, lambda obj: render_roi_svg(obj))
        ij_frame = sys.modules.get("ij.plugin.frame")
        if ij_frame is not None and hasattr(ij_frame, "RoiManager"):
            svg_fmt.for_type(ij_frame.RoiManager, lambda obj: render_roi_svg(obj))
        registered = True

    return registered


def show_notebook(
    imp: Any,
    *,
    interactive: bool = False,
    max_width: int = 512,
) -> Any:
    """Display `imp` for Jupyter/IPython notebooks, with optional `ipywidgets` scrubber.

    Never imports Qt (`PySide6`). Falls back cleanly to static HTML when `ipywidgets` or
    `IPython` is not installed.
    """
    install()
    max_w = _validate_int(max_width, "max_width", minimum=1)
    target = _unwrap(imp)

    if interactive and isinstance(target, ImagePlus):
        try:
            import ipywidgets as widgets
            from IPython.display import HTML, display

            n_z = max(1, int(target.n_slices))
            n_t = max(1, int(target.n_frames))
            n_c = max(1, int(target.n_channels))
            _pc, pz, pt = target.position_from_index(target.current_slice)

            z_slider = widgets.IntSlider(
                value=pz,
                min=1,
                max=n_z,
                step=1,
                description="Z:",
                disabled=(n_z <= 1),
            )
            t_slider = widgets.IntSlider(
                value=pt,
                min=1,
                max=n_t,
                step=1,
                description="T:",
                disabled=(n_t <= 1),
            )
            c_slider = widgets.IntSlider(
                value=0,
                min=0,
                max=n_c,
                step=1,
                description="C (0=All):",
                disabled=(n_c <= 1),
            )

            def _render_view(z: int = pz, t: int = pt, c: int = 0) -> Any:
                ch_sel = None if int(c) <= 0 else [int(c) - 1]
                html_obj = HTML(
                    render_image_html(
                        target,
                        max_width=max_w,
                        slice_z=int(z) - 1,
                        frame_t=int(t) - 1,
                        channels=ch_sel,
                    )
                )
                display(html_obj)
                return html_obj

            controls = [
                w
                for w, cnt in ((c_slider, n_c), (z_slider, n_z), (t_slider, n_t))
                if cnt > 1
            ]
            out = widgets.interactive_output(
                _render_view,
                {"z": z_slider, "t": t_slider, "c": c_slider},
            )
            panel = widgets.VBox([widgets.HBox(controls), out]) if controls else out
            try:
                from IPython import get_ipython

                if get_ipython() is not None:
                    display(panel)
            except ImportError:
                pass
            return panel
        except ImportError:
            pass

    html_str = render_image_html(target, max_width=max_w)
    try:
        from IPython.display import HTML, display

        obj = HTML(html_str)
        try:
            from IPython import get_ipython

            if get_ipython() is not None:
                display(obj)
        except ImportError:
            pass
        return obj
    except ImportError:
        return html_str
