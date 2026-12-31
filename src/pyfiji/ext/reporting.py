"""NOT A TRANSCRIPTION — Layer-B headless QC contact sheets, histograms, BIDS sidecars, and HTML reports.

Provides pure-NumPy + stdlib quality-control reporting without Qt (`PySide6`), Pillow,
or matplotlib dependencies:

  * `build_qc_montage`: `(H, W, 3)` `uint8` RGB contact sheet from `ImagePlus` or NumPy
    arrays (2D, `(H, W, 3)` RGB, `(Z, Y, X)`, or `(T, Z, C, Y, X)`).
  * `save_png_rgb`: pure-Python PNG encoder (signature, IHDR, zlib scanlines with filter
    byte `0`, IEEE CRC32 chunks, and IEND).
  * `build_histogram_svg`: standalone XML SVG intensity histogram with min/max/mean labels.
  * `build_plate_heatmap_svg`: standalone XML SVG multiwell plate heatmap (`96`/`384`/custom).
  * `build_bids_sidecar`: BIDS-Microscopy JSON metadata sidecar from `ImagePlus` or
    `inspect_metadata()` dicts.
  * `export_qc_report`: self-contained HTML QC report with embedded base64 PNG montage,
    inline SVG histograms, optional plate heatmap SVG, escaped stats table, and optional
    sibling `.bids.json` sidecar.
  * `render_composite_rgb`: pure-NumPy LUT-aware additive composite `(H, W, 3)` `uint8`
    renderer supporting `ImagePlus`, `CompositeImage`, `COLOR_RGB`, and multi-D arrays.
  * `build_channel_montage`: publication-ready `[Ch_0, ..., Merge]` channel montage builder
    with `"row"`/`"column"`/`"grid"` layouts and optional calibrated physical scale bar.
  * `build_figure_svg` / `export_figure`: publication-grade zero-dependency vector SVG
    (and raster PNG) multi-panel figure builder wrapping lossless PNG panels with bold
    panel letters, channel titles, calibrated vector scale bars + text labels, optional
    zoomed ROI inset box + callout panel, and vertical/horizontal LUT colorbars.
"""
from __future__ import annotations

import base64
import dataclasses
import datetime
import html
import json
import math
import os
import pathlib
import re
import struct
import zlib
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np

from pyfiji import __version__ as _PYFIJI_VERSION, api
from pyfiji.ext._common import unpack_rgb_uint8 as _unpack_rgb_plane
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
)

__all__ = [
    "QCPreview",
    "bids_sidecar",
    "build_bids_sidecar",
    "build_channel_montage",
    "build_figure_svg",
    "build_histogram_svg",
    "build_plate_heatmap_svg",
    "build_qc_montage",
    "export_figure",
    "export_qc_report",
    "make_qc_preview",
    "render_composite_rgb",
    "save_png_rgb",
]

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

_IMAGE_TYPE_DTYPE: dict[int, str] = {
    GRAY8: "uint8",
    GRAY16: "uint16",
    GRAY32: "float32",
    COLOR_256: "uint8",
    COLOR_RGB: "uint8",
}

_BIDS_UNIT_MAP: dict[str, str] = {
    "µm": "um",
    "\u03bcm": "um",
    "um": "um",
    "micron": "um",
    "microns": "um",
    "micrometer": "um",
    "micrometers": "um",
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "nm": "nm",
    "nanometer": "nm",
    "nanometers": "nm",
    "cm": "cm",
    "m": "m",
}

_METRES_PER_UNIT = {
    "m": 1.0, "cm": 1e-2, "mm": 1e-3,
    "um": 1e-6, "µm": 1e-6, "μm": 1e-6, "nm": 1e-9, "pm": 1e-12,
    "angstrom": 1e-10, "Å": 1e-10, "in": 0.0254, "inch": 0.0254,
}


def _project_to_2d_or_rgb(image: ImagePlus | np.ndarray) -> np.ndarray:
    """Project an `ImagePlus` or array to 2D grayscale `(H, W)` or RGB `(H, W, 3)`."""
    if isinstance(image, ImagePlus):
        n_t, n_z, n_c, _, _ = image.planes.shape
        if image.image_type == COLOR_RGB:
            return _unpack_rgb_plane(image.planes.plane(0, 0, 0))
        if n_t == 1 and n_z == 1 and n_c == 1:
            return np.asarray(image.planes.plane(0, 0, 0))
        proj: np.ndarray | None = None
        for t in range(n_t):
            for z in range(n_z):
                for c in range(n_c):
                    plane = np.asarray(image.planes.plane(t, z, c))
                    proj = plane.copy() if proj is None else np.maximum(proj, plane)
        if proj is None:
            raise ValueError("ImagePlus has empty plane dimensions")
        return proj

    arr = np.asarray(image)
    if arr.size == 0:
        raise ValueError(f"Cannot project empty array with shape {arr.shape}")
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        if arr.shape[-1] in (3, 4):
            return arr[..., :3]
        return np.max(arr, axis=0)
    if arr.ndim == 4:
        if arr.shape[-1] in (3, 4):
            return arr[0, ..., :3]
        return np.max(arr, axis=(0, 1))
    if arr.ndim == 5:
        return np.max(arr, axis=(0, 1, 2))
    if arr.ndim == 6 and arr.shape[-1] in (3, 4):
        return arr[0, 0, 0, ..., :3]
    raise ValueError(f"Unsupported image shape for projection: {arr.shape}")


def _to_uint8_rgb(arr: np.ndarray, *, normalize: bool, expand_rgb: bool = True) -> np.ndarray:
    """Convert a 2D grayscale or `(H, W, 3)` array to `(H, W, 3)` `uint8`.

    With `expand_rgb=False`, 2D `(H, W)` and `(H, W, 1)` inputs return the 2D `(H, W)`
    `uint8` result instead of repeating it to three channels.
    """
    if arr.ndim == 2:
        work, gray = arr, True
    elif arr.ndim == 3 and arr.shape[2] == 3:
        work, gray = arr, False
    elif arr.ndim == 3 and arr.shape[2] == 1:
        work, gray = arr[..., 0], True
    else:
        raise ValueError(f"Expected 2D or (H, W, 3) array, got shape {arr.shape}")

    is_int = work.dtype == np.bool_ or np.issubdtype(work.dtype, np.integer)
    if not normalize:
        if work.dtype == np.uint8:
            out = work
        elif work.dtype == np.bool_:
            out = np.where(work, np.uint8(255), np.uint8(0))
        elif work.dtype == np.uint16:
            scaled = np.rint(work.astype(np.float64) * (255.0 / 65535.0))
            out = np.clip(scaled, 0.0, 255.0).astype(np.uint8)
        else:
            arr_f = work.astype(np.float64, copy=False)
            finite = arr_f[np.isfinite(arr_f)]
            if finite.size > 0 and float(np.min(finite)) >= 0.0 and float(np.max(finite)) <= 1.0 and np.issubdtype(work.dtype, np.floating):
                arr_f = arr_f * 255.0
            clean = np.where(np.isfinite(arr_f), arr_f, 0.0)
            out = np.clip(np.rint(clean), 0.0, 255.0).astype(np.uint8)
    elif work.dtype == np.bool_:
        out = np.where(work, np.uint8(255), np.uint8(0))
    else:
        # Integer arrays are always finite: skip the isfinite mask and fancy-index copy.
        finite_mask = None if is_int else np.isfinite(work)
        if work.size == 0 or (finite_mask is not None and not np.any(finite_mask)):
            out = np.zeros(work.shape, dtype=np.uint8)
        else:
            if finite_mask is None:
                vmin = float(np.min(work))
                vmax = float(np.max(work))
            else:
                finite_vals = work.astype(np.float64, copy=False)[finite_mask]
                vmin = float(np.min(finite_vals))
                vmax = float(np.max(finite_vals))
            if vmax <= vmin:
                if vmin == 0.0:
                    fill = np.uint8(0)
                elif is_int and 0.0 <= vmin <= 255.0:
                    fill = np.uint8(round(vmin))
                else:
                    fill = np.uint8(128)
                if finite_mask is None:
                    out = np.full(work.shape, fill, dtype=np.uint8)
                else:
                    out = np.where(finite_mask, fill, np.uint8(0)).astype(np.uint8)
            elif finite_mask is None:
                norm = work.astype(np.float64)
                norm -= vmin
                norm *= 255.0 / (vmax - vmin)
                np.rint(norm, out=norm)
                np.clip(norm, 0.0, 255.0, out=norm)
                out = norm.astype(np.uint8)
            else:
                norm = (work.astype(np.float64, copy=False) - vmin) * (255.0 / (vmax - vmin))
                clean = np.where(finite_mask, norm, 0.0)
                out = np.clip(np.rint(clean), 0.0, 255.0).astype(np.uint8)

    if gray and expand_rgb:
        return np.repeat(out[..., None], 3, axis=2)
    if out is work:
        return out.copy()
    return out


def _resize_axis(arr: np.ndarray, target_size: int, axis: int) -> np.ndarray:
    """Resize `arr` along `axis` using area averaging (down) or nearest-neighbor (up)."""
    src_size = arr.shape[axis]
    if src_size == target_size:
        return arr
    if src_size > target_size:
        if src_size % target_size == 0 and np.issubdtype(arr.dtype, np.integer) and arr.dtype.itemsize <= 2:
            # Uniform bins over narrow ints: float64 sums of integers are exact in any order,
            # so a reshape-and-sum is bit-identical to reduceat without the float64 pre-cast.
            factor = src_size // target_size
            grouped = arr.reshape(*arr.shape[:axis], target_size, factor, *arr.shape[axis + 1 :])
            return grouped.sum(axis=axis + 1, dtype=np.float64) / factor
        edges = np.linspace(0, src_size, target_size + 1, dtype=np.intp)
        starts = edges[:-1]
        counts = edges[1:] - starts
        summed = np.add.reduceat(arr.astype(np.float64, copy=False), starts, axis=axis)
        shape = [1] * arr.ndim
        shape[axis] = target_size
        return summed / counts.reshape(shape)
    idx = (np.arange(target_size, dtype=np.intp) * src_size) // target_size
    return np.take(arr, idx, axis=axis)


def _resize_rgb(rgb: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    """Resize `(H, W, 3)` (or 2D `(H, W)`) `uint8` to `(target_h, target_w, 3)` via area/nearest."""
    if rgb.ndim == 2:
        h, w = rgb.shape
    else:
        h, w, _ = rgb.shape
        if h == target_h and w == target_w:
            return rgb
    work = _resize_axis(rgb, target_h, axis=0)
    work = _resize_axis(work, target_w, axis=1)
    if work.dtype != np.uint8:
        work = np.clip(np.rint(work), 0.0, 255.0).astype(np.uint8)
    if rgb.ndim == 2:
        return np.repeat(work[..., None], 3, axis=2)
    return work


@dataclasses.dataclass(frozen=True)
class QCPreview:
    """Compact, bounded-memory stand-in for one QC image.

    Carries the already-normalized `(h, w, 3)` `uint8` thumbnail, the stats dict, the
    histogram SVG and the BIDS sidecar computed from the projected image, so the full
    resolution pixels can be released as soon as `make_qc_preview` returns.
    """

    label: str
    thumbnail_rgb_u8: np.ndarray
    stats: dict[str, Any]
    hist_svg: str
    sidecar: dict[str, Any] | None = None


def make_qc_preview(
    image: ImagePlus | np.ndarray,
    *,
    label: str = "",
    tile_size: int | tuple[int, int] = (128, 128),
    bins: int = 64,
) -> QCPreview:
    """Project `image` once and keep only a thumbnail, stats, histogram and sidecar.

    Stats and histogram are computed from the projection exactly as `export_qc_report`
    would from the same projected array; the thumbnail is contrast-stretched and resized
    once here (consumers must not stretch or resize it again).
    """
    if isinstance(tile_size, (tuple, list)):
        if len(tile_size) != 2:
            raise ValueError(f"tile_size tuple must have length 2; got {tile_size!r}")
        tile_h, tile_w = int(tile_size[0]), int(tile_size[1])
    else:
        tile_h = tile_w = int(tile_size)
    if tile_h < 1 or tile_w < 1:
        raise ValueError(f"tile_size must be >= 1; got {tile_size!r}")
    name = str(label)
    if not name and isinstance(image, ImagePlus):
        name = str(image.title or "")
    proj = _project_to_2d_or_rgb(image)
    stats = _compute_stats(proj)
    hist_svg = build_histogram_svg(proj, bins=bins, title=name)
    thumb = _resize_rgb(_to_uint8_rgb(proj, normalize=True, expand_rgb=False), tile_h, tile_w).copy()
    thumb.setflags(write=False)
    sidecar = build_bids_sidecar(image if isinstance(image, ImagePlus) else proj)
    return QCPreview(
        label=name,
        thumbnail_rgb_u8=thumb,
        stats=stats,
        hist_svg=hist_svg,
        sidecar=sidecar,
    )


def _unwrap_image_entry(item: Any, index: int) -> tuple[str, Any]:
    if isinstance(item, QCPreview):
        return item.label or f"image_{index + 1}", item
    if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str):
        return item[0], item[1]
    if isinstance(item, ImagePlus):
        return str(item.title or f"image_{index + 1}"), item
    return f"image_{index + 1}", np.asarray(item)


def build_qc_montage(
    images: Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    *,
    cols: int | None = None,
    tile_size: int | tuple[int, int] = 128,
    pad: int = 4,
    normalize: bool = True,
    bg: int = 24,
) -> np.ndarray:
    """Build a `(H, W, 3)` `uint8` RGB contact sheet from `ImagePlus` or NumPy arrays.

    Multi-dimensional inputs `(Z, Y, X)` or `(T, Z, C, Y, X)` are projected via
    max-intensity projection (or first plane for RGB). Each tile is optionally contrast
    stretched (`normalize=True`), resized via area/nearest resampling to `tile_size`, and
    framed with a `pad`-pixel border filled with `[bg, bg, bg]`.
    """
    items = list(images)
    if not items:
        raise ValueError("images must contain at least one image")

    if isinstance(tile_size, (tuple, list)):
        if len(tile_size) != 2:
            raise ValueError(f"tile_size tuple must have length 2; got {tile_size!r}")
        tile_h, tile_w = int(tile_size[0]), int(tile_size[1])
    else:
        tile_h = tile_w = int(tile_size)
    if tile_h < 1 or tile_w < 1:
        raise ValueError(f"tile_size must be >= 1; got {tile_size!r}")

    pad_int = int(pad)
    if pad_int < 0:
        raise ValueError(f"pad must be >= 0; got {pad!r}")

    n_tiles = len(items)
    n_cols = math.ceil(math.sqrt(n_tiles)) if cols is None else int(cols)
    if n_cols < 1:
        raise ValueError(f"cols must be >= 1; got {cols!r}")
    n_rows = math.ceil(n_tiles / n_cols)

    bg_u8 = np.uint8(max(0, min(255, int(bg))))
    canvas_h = n_rows * tile_h + (n_rows + 1) * pad_int
    canvas_w = n_cols * tile_w + (n_cols + 1) * pad_int
    canvas = np.full((canvas_h, canvas_w, 3), bg_u8, dtype=np.uint8)

    for idx, entry in enumerate(items):
        _, img = _unwrap_image_entry(entry, idx)
        if isinstance(img, QCPreview):
            # Already normalized and resized by make_qc_preview: no second stretch.
            tile = _resize_rgb(img.thumbnail_rgb_u8, tile_h, tile_w)
        else:
            proj = _project_to_2d_or_rgb(img)
            rgb_u8 = _to_uint8_rgb(proj, normalize=normalize, expand_rgb=False)
            tile = _resize_rgb(rgb_u8, tile_h, tile_w)
        row, col = divmod(idx, n_cols)
        y0 = pad_int + row * (tile_h + pad_int)
        x0 = pad_int + col * (tile_w + pad_int)
        canvas[y0 : y0 + tile_h, x0 : x0 + tile_w] = tile

    return canvas


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    """Encode a single PNG chunk with big-endian length and IEEE CRC32."""
    length = struct.pack(">I", len(data))
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc) & 0xFFFFFFFF
    return length + chunk_type + data + struct.pack(">I", crc)


def _encode_png_bytes(rgb: np.ndarray) -> bytes:
    """Encode a 2D grayscale or `(H, W, 3)` RGB array as PNG bytes."""
    arr = np.asarray(rgb)
    if arr.ndim == 2:
        height, width = arr.shape
        channels = 1
        color_type = 0
    elif arr.ndim == 3 and arr.shape[2] == 1:
        height, width = arr.shape[0], arr.shape[1]
        arr = arr[:, :, 0]
        channels = 1
        color_type = 0
    elif arr.ndim == 3 and arr.shape[2] == 3:
        height, width, channels = arr.shape
        color_type = 2
    else:
        raise ValueError(
            f"save_png_rgb expects 2D grayscale or (H, W, 3) RGB array; got shape {arr.shape}"
        )

    if height < 1 or width < 1:
        raise ValueError(f"PNG dimensions must be >= 1; got {(height, width)}")

    if arr.dtype != np.uint8:
        arr_f = arr.astype(np.float64, copy=False)
        clean = np.where(np.isfinite(arr_f), arr_f, 0.0)
        arr_u8 = np.clip(np.rint(clean), 0.0, 255.0).astype(np.uint8)
    else:
        arr_u8 = np.ascontiguousarray(arr)

    flat = arr_u8.reshape(height, width * channels)
    scanlines = np.empty((height, 1 + width * channels), dtype=np.uint8)
    scanlines[:, 0] = 0
    scanlines[:, 1:] = flat
    compressed = zlib.compress(scanlines.tobytes(), level=6)

    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    return (
        _PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr_data)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )


def save_png_rgb(rgb: np.ndarray, path: str | os.PathLike[str]) -> pathlib.Path:
    """Write a 2D grayscale or `(H, W, 3)` RGB array to `path` as a valid PNG file."""
    png_bytes = _encode_png_bytes(rgb)
    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png_bytes)
    return out_path


def _image_to_numeric_array(image: ImagePlus | np.ndarray) -> np.ndarray:
    """Return numeric pixel array for histogram and summary statistics."""
    if isinstance(image, ImagePlus):
        return np.asarray(api.to_numpy(image))
    return np.asarray(image)


def _compute_stats(image: ImagePlus | np.ndarray) -> dict[str, Any]:
    """Compute shape, dtype, min, max, mean, and std for `image`."""
    if isinstance(image, QCPreview):
        return dict(image.stats)
    arr = _image_to_numeric_array(image)
    shape = list(image.planes.shape) if isinstance(image, ImagePlus) else list(arr.shape)
    dtype_str = (
        _IMAGE_TYPE_DTYPE.get(image.image_type, str(arr.dtype.name))
        if isinstance(image, ImagePlus)
        else str(arr.dtype.name)
    )
    if arr.size == 0:
        return {
            "shape": shape,
            "dtype": dtype_str,
            "min": None,
            "max": None,
            "mean": None,
            "std": None,
        }
    if arr.dtype == np.bool_ or (np.issubdtype(arr.dtype, np.integer) and arr.dtype.itemsize <= 2):
        # Narrow ints are always finite and their float64 partial sums are exact integers,
        # so no float64 copy or isfinite mask is needed; ravel keeps the 1-D summation order.
        finite = np.ravel(arr)
    else:
        arr_f = arr.astype(np.float64, copy=False)
        finite = arr_f[np.isfinite(arr_f)]
    if finite.size == 0:
        return {
            "shape": shape,
            "dtype": dtype_str,
            "min": None,
            "max": None,
            "mean": None,
            "std": None,
        }
    return {
        "shape": shape,
        "dtype": dtype_str,
        "min": float(np.min(finite)),
        "max": float(np.max(finite)),
        "mean": float(np.mean(finite, dtype=np.float64)),
        "std": float(np.std(finite, dtype=np.float64)),
    }


def _format_stat(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "-"
    if float(value).is_integer() and abs(value) < 1e9:
        return str(int(value))
    return f"{value:.4g}"


def build_histogram_svg(
    image: ImagePlus | np.ndarray,
    *,
    bins: int = 64,
    width: int = 320,
    height: int = 120,
    title: str = "",
) -> str:
    """Render an intensity histogram as a standalone valid XML SVG string."""
    if isinstance(image, QCPreview):
        return image.hist_svg
    n_bins = int(bins)
    svg_w = int(width)
    svg_h = int(height)
    if n_bins < 1:
        raise ValueError(f"bins must be >= 1; got {bins!r}")
    if svg_w < 40 or svg_h < 40:
        raise ValueError(f"width and height must be >= 40; got {(width, height)!r}")

    arr = _image_to_numeric_array(image)
    if arr.size > 0 and (arr.dtype == np.bool_ or (np.issubdtype(arr.dtype, np.integer) and arr.dtype.itemsize <= 2)):
        finite = np.ravel(arr)
        if finite.dtype == np.bool_:
            finite = finite.astype(np.uint8)  # np.histogram warns on bool input
    else:
        arr_f = arr.astype(np.float64, copy=False)
        finite = arr_f[np.isfinite(arr_f)]

    pad_left = 10.0
    pad_right = 10.0
    pad_top = 22.0 if title else 10.0
    pad_bottom = 24.0
    plot_w = max(10.0, svg_w - pad_left - pad_right)
    plot_h = max(10.0, svg_h - pad_top - pad_bottom)
    base_y = pad_top + plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" '
        f'viewBox="0 0 {svg_w} {svg_h}" role="img">',
        f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" rx="4" fill="#181b20" stroke="#2c323c" />',
    ]

    if title:
        esc_title = html.escape(str(title), quote=True)
        parts.append(
            f'<text x="{pad_left:.1f}" y="15" fill="#e6edf3" '
            f'font-family="monospace, sans-serif" font-size="11" font-weight="600">{esc_title}</text>'
        )

    if finite.size == 0:
        parts.append(
            f'<text x="{svg_w / 2:.1f}" y="{svg_h / 2:.1f}" text-anchor="middle" '
            'fill="#8b949e" font-family="monospace, sans-serif" font-size="11">No finite pixels</text>'
        )
        parts.append("</svg>")
        return "\n".join(parts)

    vmin = float(np.min(finite))
    vmax = float(np.max(finite))
    vmean = float(np.mean(finite, dtype=np.float64))

    if vmax <= vmin:
        counts, _ = np.histogram(finite, bins=n_bins, range=(vmin - 0.5, vmax + 0.5))
    else:
        counts, _ = np.histogram(finite, bins=n_bins, range=(vmin, vmax))

    max_count = int(np.max(counts)) if counts.size else 0
    bar_step = plot_w / n_bins
    bar_w = max(1.0, bar_step - (0.5 if bar_step > 2.0 else 0.0))

    if max_count > 0:
        for idx, count in enumerate(counts):
            if count <= 0:
                continue
            bar_h = (float(count) / float(max_count)) * plot_h
            bx = pad_left + idx * bar_step
            by = base_y - bar_h
            parts.append(
                f'<rect class="hist-bar" x="{bx:.2f}" y="{by:.2f}" '
                f'width="{bar_w:.2f}" height="{bar_h:.2f}" fill="#4ea1f3" />'
            )

    parts.append(
        f'<line x1="{pad_left:.1f}" y1="{base_y:.1f}" x2="{pad_left + plot_w:.1f}" '
        f'y2="{base_y:.1f}" stroke="#48515e" stroke-width="1" />'
    )
    stats_label = html.escape(
        f"min={_format_stat(vmin)} max={_format_stat(vmax)} mean={_format_stat(vmean)}",
        quote=True,
    )
    parts.append(
        f'<text x="{pad_left:.1f}" y="{svg_h - 7:.1f}" fill="#9da7b3" '
        f'font-family="monospace, sans-serif" font-size="10">{stats_label}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def _normalize_bids_unit(unit: str | None) -> str | None:
    if unit is None:
        return None
    trimmed = str(unit).strip()
    if not trimmed:
        return None
    return _BIDS_UNIT_MAP.get(trimmed.lower(), _BIDS_UNIT_MAP.get(trimmed, trimmed))


def _bids_pixel_size(
    px: float | None, py: float | None, pz: float | None,
    x_unit: str | None, y_unit: str | None, z_unit: str | None,
    n_slices: int,
) -> tuple[list[float] | None, str | None]:
    """Express all reported spacings in the single unit allowed by PixelSizeUnits."""
    target = _normalize_bids_unit(x_unit)
    if px is None and py is None:
        return None, target or "pixel"

    def convert(value: float, source: str | None, axis: str) -> float:
        if source == target:
            return value
        if source not in _METRES_PER_UNIT or target not in _METRES_PER_UNIT:
            raise ValueError(f"Cannot convert {axis} pixel size from {source!r} to {target!r}")
        return value * (_METRES_PER_UNIT[source] / _METRES_PER_UNIT[target])

    if py is not None:
        py = convert(py, _normalize_bids_unit(y_unit), "Y")
    # Fill a missing lateral size only after conversion.
    if px is None:
        assert py is not None
        px = py
    sizes = [px, py if py is not None else px]
    z_source = _normalize_bids_unit(z_unit)
    if pz is not None and (n_slices > 1 or pz != 1.0 or z_source != target):
        sizes.append(convert(pz, z_source, "Z"))
    return sizes, target


def _resolve_imp_channels(imp: ImagePlus) -> list[str]:
    if imp.image_type == COLOR_RGB:
        prop = imp.get_prop("OME.ChannelNames") or imp.get_property("OME.ChannelNames")
        if isinstance(prop, str) and prop.strip():
            parts = [p.strip() for p in prop.splitlines() if p.strip()]
            if parts:
                return parts
        return ["Red", "Green", "Blue"]

    n_c = max(1, int(imp.n_channels))
    prop = imp.get_prop("OME.ChannelNames") or imp.get_property("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) == n_c and any(parts):
            return [p if p else f"Channel {i + 1}" for i, p in enumerate(parts)]
    return [f"Channel {i + 1}" for i in range(n_c)]


def build_bids_sidecar(
    imp_or_meta: ImagePlus | Mapping[str, Any] | np.ndarray,
    *,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct a BIDS-Microscopy JSON metadata sidecar dict.

    Accepts an `ImagePlus`, an `inspect_metadata()` mapping, or a NumPy array.
    Pixel sizes use the X unit. Incompatible spatial units raise `ValueError`.
    """
    if extra is not None and not isinstance(extra, Mapping):
        raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")

    if isinstance(imp_or_meta, QCPreview):
        if imp_or_meta.sidecar is None:
            raise TypeError("QCPreview carries no sidecar")
        sidecar = dict(imp_or_meta.sidecar)
        if extra:
            sidecar.update(extra)
        return sidecar

    if isinstance(imp_or_meta, ImagePlus):
        imp = imp_or_meta
        cal = imp.calibration
        px = float(cal.pixel_width) if cal is not None else 1.0
        py = float(cal.pixel_height) if cal is not None else 1.0
        pz = float(cal.pixel_depth) if cal is not None else 1.0
        pt = float(cal.frame_interval) if cal is not None else 0.0
        raw_unit = cal.unit if cal is not None else "pixel"
        time_unit = cal.time_unit if cal is not None else "sec"

        pixel_size, pixel_units = _bids_pixel_size(
            px, py, pz, raw_unit,
            cal.get_y_unit() if cal is not None else raw_unit,
            cal.get_z_unit() if cal is not None else raw_unit,
            int(imp.n_slices),
        )

        shape = [int(d) for d in imp.planes.shape]
        if imp.image_type == COLOR_RGB:
            shape = [*shape, 3]
        axes = "TZCYXS" if imp.image_type == COLOR_RGB else "TZCYX"
        dims = {
            "x": int(imp.width),
            "y": int(imp.height),
            "z": int(imp.n_slices),
            "c": 3 if imp.image_type == COLOR_RGB else int(imp.n_channels),
            "t": int(imp.n_frames),
        }
        sidecar = {
            "Title": str(imp.title or "Untitled"),
            "ImageShape": shape,
            "Dtype": _IMAGE_TYPE_DTYPE.get(imp.image_type, "uint8"),
            "Axes": axes,
            "Dimensions": dims,
            "PixelSize": pixel_size,
            "PixelSizeUnits": pixel_units or "pixel",
            "FrameInterval": pt if pt > 0.0 else None,
            "FrameIntervalUnits": str(time_unit) if pt > 0.0 and time_unit else None,
            "Channels": _resolve_imp_channels(imp),
            "Format": None,
            "SourcePath": None,
        }
    elif isinstance(imp_or_meta, Mapping):
        meta = imp_or_meta
        dims_raw = meta.get("dims") or {}
        dims = {
            "x": int(dims_raw.get("x", 1)),
            "y": int(dims_raw.get("y", 1)),
            "z": int(dims_raw.get("z", 1)),
            "c": int(dims_raw.get("c", 1)),
            "t": int(dims_raw.get("t", 1)),
        }
        voxel = meta.get("voxel_size") or {}
        m_px = float(voxel["x"]) if voxel.get("x") is not None else None
        m_py = float(voxel["y"]) if voxel.get("y") is not None else None
        m_pz = float(voxel["z"]) if voxel.get("z") is not None else None
        m_pt = float(voxel["t"]) if voxel.get("t") is not None else None

        units = meta.get("voxel_units") or {}
        default_unit = meta.get("unit") or units.get("x")
        m_pixel_size, m_pixel_units = _bids_pixel_size(
            m_px, m_py, m_pz,
            units.get("x") or default_unit,
            units.get("y") or default_unit,
            units.get("z") or default_unit,
            dims["z"],
        )

        shape_val = meta.get("shape")
        if shape_val is not None:
            shape = [int(d) for d in shape_val]
        else:
            shape = [dims["t"], dims["z"], dims["c"], dims["y"], dims["x"]]

        title_val = meta.get("name")
        if not title_val and meta.get("path"):
            title_val = pathlib.Path(str(meta["path"])).name
        channels = meta.get("channels")
        sidecar = {
            "Title": str(title_val or "Untitled"),
            "ImageShape": shape,
            "Dtype": str(meta.get("dtype") or "unknown"),
            "Axes": meta.get("axes"),
            "Dimensions": dims,
            "PixelSize": m_pixel_size,
            "PixelSizeUnits": m_pixel_units,
            "FrameInterval": m_pt,
            "FrameIntervalUnits": meta.get("time_unit") if m_pt is not None else None,
            "Channels": [str(c) for c in channels] if channels else None,
            "Format": meta.get("format"),
            "SourcePath": meta.get("path"),
        }
        if meta.get("pyramid_levels") is not None:
            sidecar["PyramidLevels"] = int(meta["pyramid_levels"])
        if meta.get("ome_zarr_version") is not None:
            sidecar["OMEZarrVersion"] = str(meta["ome_zarr_version"])
    elif isinstance(imp_or_meta, np.ndarray):
        arr = imp_or_meta
        sidecar = {
            "Title": "array",
            "ImageShape": [int(d) for d in arr.shape],
            "Dtype": str(arr.dtype.name),
            "Axes": None,
            "Dimensions": None,
            "PixelSize": None,
            "PixelSizeUnits": "pixel",
            "FrameInterval": None,
            "FrameIntervalUnits": None,
            "Channels": None,
            "Format": "NUMPY",
            "SourcePath": None,
        }
    else:
        raise TypeError(
            "Expected an ImagePlus, metadata dict, or NumPy array; "
            f"got {type(imp_or_meta).__name__}"
        )

    sidecar["Software"] = "Fijera"
    sidecar["SoftwareVersion"] = str(_PYFIJI_VERSION)
    if extra:
        sidecar.update(extra)
    return sidecar


bids_sidecar = build_bids_sidecar


def _is_batch_summary(obj: Any) -> bool:
    return isinstance(obj, Mapping) and (
        "files" in obj or ("input_dir" in obj and "total" in obj)
    )


def _normalize_image_items(
    items: Sequence[Any] | Iterable[Any],
) -> list[tuple[str, ImagePlus | np.ndarray]]:
    out: list[tuple[str, ImagePlus | np.ndarray]] = []
    for idx, entry in enumerate(items):
        out.append(_unwrap_image_entry(entry, idx))
    return out


def _load_preview_from_path(path_str: str) -> np.ndarray | None:
    """Open `path_str` briefly to obtain a projected 2D/RGB preview without leaking handles."""
    p = pathlib.Path(path_str)
    if not p.exists():
        return None
    imp = None
    try:
        imp = api.open_image(p, virtual=False)
        if imp is None:
            return None
        return _project_to_2d_or_rgb(imp)
    except Exception:
        return None
    finally:
        if imp is not None:
            try:
                imp.close()
            except Exception:
                pass


_PLATE_WELL_RE = re.compile(r"^\s*([A-Za-z]+)(\d+)\s*$")
_VIRIDIS_STOPS: tuple[tuple[int, int, int], ...] = (
    (68, 1, 84),
    (59, 82, 139),
    (33, 145, 140),
    (94, 201, 98),
    (253, 231, 37),
)


def _row_letters_to_index(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _index_to_row_letters(idx: int) -> str:
    n = idx + 1
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(ord("A") + rem) + out
    return out


def _parse_plate_well_key(well: str) -> tuple[int, int]:
    m = _PLATE_WELL_RE.match(str(well))
    if not m:
        raise ValueError(f"Invalid plate well key: {well!r}")
    r_idx = _row_letters_to_index(m.group(1))
    c_num = int(m.group(2))
    if c_num < 1:
        raise ValueError(f"Well column must be >= 1: {well!r}")
    return r_idx, c_num - 1


def _interpolate_viridis_hex(t: float) -> str:
    tc = max(0.0, min(1.0, float(t)))
    n_seg = len(_VIRIDIS_STOPS) - 1
    pos = tc * n_seg
    i0 = min(n_seg - 1, int(math.floor(pos)))
    frac = pos - i0
    r0, g0, b0 = _VIRIDIS_STOPS[i0]
    r1, g1, b1 = _VIRIDIS_STOPS[i0 + 1]
    r = int(round(r0 + frac * (r1 - r0)))
    g = int(round(g0 + frac * (g1 - g0)))
    b = int(round(b0 + frac * (b1 - b0)))
    return f"#{r:02x}{g:02x}{b:02x}"


def build_plate_heatmap_svg(
    well_values: Mapping[str, float],
    *,
    rows: int = 8,
    cols: int = 12,
    title: str = "Plate Heatmap",
    width: int = 480,
    height: int = 320,
) -> str:
    """Render a multiwell plate heatmap as a standalone valid XML SVG string."""
    n_rows = _validate_int_arg(rows, "rows")
    n_cols = _validate_int_arg(cols, "cols")
    svg_w = _validate_int_arg(width, "width")
    svg_h = _validate_int_arg(height, "height")
    if n_rows < 1 or n_cols < 1:
        raise ValueError(f"rows and cols must be >= 1; got {(rows, cols)!r}")
    if svg_w < 100 or svg_h < 80:
        raise ValueError(f"width must be >= 100 and height >= 80; got {(width, height)!r}")
    if not isinstance(well_values, Mapping):
        raise TypeError(f"well_values must be a mapping; got {type(well_values).__name__}")

    parsed: dict[tuple[int, int], float] = {}
    finite_vals: list[float] = []
    for k, raw_v in well_values.items():
        r_idx, c_idx = _parse_plate_well_key(str(k))
        if r_idx < 0 or r_idx >= n_rows or c_idx < 0 or c_idx >= n_cols:
            raise ValueError(
                f"Well {k!r} exceeds plate dimensions ({n_rows}x{n_cols})"
            )
        raw_v_any: Any = raw_v
        fval = float(raw_v_any) if raw_v_any is not None else math.nan
        parsed[(r_idx, c_idx)] = fval
        if math.isfinite(fval):
            finite_vals.append(fval)

    pad_left = 34.0
    pad_right = 16.0
    pad_top = 40.0 if title else 24.0
    pad_bottom = 36.0
    grid_w = max(20.0, float(svg_w) - pad_left - pad_right)
    grid_h = max(20.0, float(svg_h) - pad_top - pad_bottom)
    cell_w = grid_w / float(n_cols)
    cell_h = grid_h / float(n_rows)
    gap = min(2.0, 0.12 * min(cell_w, cell_h))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" '
        f'viewBox="0 0 {svg_w} {svg_h}" role="img">',
        f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" rx="6" fill="#181b20" stroke="#2c323c" />',
    ]

    if title:
        esc_title = html.escape(str(title), quote=True)
        parts.append(
            f'<text x="{pad_left:.1f}" y="19" fill="#e6edf3" '
            f'font-family="monospace, sans-serif" font-size="12" font-weight="600">{esc_title}</text>'
        )

    for c_idx in range(n_cols):
        cx = pad_left + (c_idx + 0.5) * cell_w
        parts.append(
            f'<text x="{cx:.1f}" y="{pad_top - 6:.1f}" text-anchor="middle" '
            f'fill="#9da7b3" font-family="monospace, sans-serif" font-size="9">{c_idx + 1}</text>'
        )

    for r_idx in range(n_rows):
        cy = pad_top + (r_idx + 0.5) * cell_h + 3.0
        r_lbl = html.escape(_index_to_row_letters(r_idx), quote=True)
        parts.append(
            f'<text x="{pad_left - 8:.1f}" y="{cy:.1f}" text-anchor="end" '
            f'fill="#9da7b3" font-family="monospace, sans-serif" font-size="9">{r_lbl}</text>'
        )

    has_range = len(finite_vals) > 0
    vmin = min(finite_vals) if has_range else 0.0
    vmax = max(finite_vals) if has_range else 1.0
    span = vmax - vmin

    for r_idx in range(n_rows):
        r_lbl = _index_to_row_letters(r_idx)
        for c_idx in range(n_cols):
            val = parsed.get((r_idx, c_idx))
            well_name = f"{r_lbl}{c_idx + 1:02d}"
            if val is not None and math.isfinite(val):
                t = 0.5 if span <= 0.0 else (val - vmin) / span
                fill_hex = _interpolate_viridis_hex(t)
                stroke_hex = "#3b424d"
                tip = f"{well_name}: {_format_stat(val)}"
            else:
                fill_hex = "#262b33"
                stroke_hex = "#30363d"
                tip = f"{well_name}: empty"

            x0 = pad_left + c_idx * cell_w + 0.5 * gap
            y0 = pad_top + r_idx * cell_h + 0.5 * gap
            rw = max(1.0, cell_w - gap)
            rh = max(1.0, cell_h - gap)
            rad = min(4.0, 0.2 * min(rw, rh))
            esc_tip = html.escape(tip, quote=True)
            parts.append(
                f'<rect class="plate-well" data-well="{html.escape(well_name, quote=True)}" '
                f'x="{x0:.2f}" y="{y0:.2f}" width="{rw:.2f}" height="{rh:.2f}" rx="{rad:.2f}" '
                f'fill="{fill_hex}" stroke="{stroke_hex}" stroke-width="0.75">'
                f"<title>{esc_tip}</title></rect>"
            )

    # Bottom colorbar legend.
    leg_y = pad_top + grid_h + 12.0
    leg_w = min(140.0, grid_w * 0.45)
    leg_x = pad_left + grid_w - leg_w
    if has_range:
        n_swatches = 16
        sw = leg_w / float(n_swatches)
        for s_idx in range(n_swatches):
            col_hex = _interpolate_viridis_hex(float(s_idx) / float(n_swatches - 1))
            parts.append(
                f'<rect x="{leg_x + s_idx * sw:.2f}" y="{leg_y:.1f}" '
                f'width="{sw + 0.5:.2f}" height="8" fill="{col_hex}" />'
            )
        min_lbl = html.escape(_format_stat(vmin), quote=True)
        max_lbl = html.escape(_format_stat(vmax), quote=True)
        parts.append(
            f'<text x="{leg_x - 4:.1f}" y="{leg_y + 8:.1f}" text-anchor="end" '
            f'fill="#9da7b3" font-family="monospace, sans-serif" font-size="9">{min_lbl}</text>'
        )
        parts.append(
            f'<text x="{leg_x + leg_w:.1f}" y="{leg_y + 18:.1f}" text-anchor="end" '
            f'fill="#9da7b3" font-family="monospace, sans-serif" font-size="9">max={max_lbl}</text>'
        )
    else:
        parts.append(
            f'<text x="{pad_left:.1f}" y="{leg_y + 10:.1f}" fill="#8b949e" '
            'font-family="monospace, sans-serif" font-size="10">No finite well values</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def export_qc_report(
    images_or_summary: (
        ImagePlus
        | np.ndarray
        | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]]
        | Mapping[str, Any]
    ),
    output_path: str | os.PathLike[str],
    *,
    title: str = "Fijera QC Report",
    include_montage: bool = True,
    include_histograms: bool = True,
    include_bids_json: bool = False,
    images: Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]] | None = None,
    metadata: Mapping[str, Any] | None = None,
    plate_values: Mapping[str, float] | None = None,
) -> pathlib.Path:
    """Write a self-contained HTML QC report (and optional sibling `.bids.json` sidecar).

    Accepts a single `ImagePlus`/`np.ndarray`, a sequence of `(label, image)` or images,
    or a `run_batch_folder` summary dict (optionally paired with `images`).
    """
    summary: Mapping[str, Any] | None = None
    collected: list[tuple[str, ImagePlus | np.ndarray]] = []

    if _is_batch_summary(images_or_summary):
        assert isinstance(images_or_summary, Mapping)
        summary = images_or_summary
        if images is not None:
            collected = _normalize_image_items(images)
        else:
            for entry in summary.get("files") or ():
                if entry.get("status") not in ("ok", "skipped", None):
                    continue
                cand = entry.get("output_path") or entry.get("path")
                if not cand:
                    continue
                preview = _load_preview_from_path(str(cand))
                if preview is not None:
                    label = pathlib.Path(str(entry.get("path") or cand)).name
                    collected.append((label, preview))
    elif isinstance(images_or_summary, (ImagePlus, np.ndarray)):
        label = (
            str(images_or_summary.title or "Image")
            if isinstance(images_or_summary, ImagePlus)
            else "Image 1"
        )
        collected = [(label, images_or_summary)]
    elif isinstance(images_or_summary, Mapping):
        raise TypeError(
            "Mapping argument must be a run_batch_folder summary dict containing 'files' or 'input_dir'"
        )
    else:
        collected = _normalize_image_items(images_or_summary)
        if images is not None:
            collected.extend(_normalize_image_items(images))

    out_path = pathlib.Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    timestamp = (
        datetime.datetime.now(datetime.timezone.utc)
        .strftime("%Y-%m-%d %H:%M:%S UTC")
    )

    montage_html = ""
    if include_montage and collected:
        montage_arr = build_qc_montage(collected)
        png_b64 = base64.b64encode(_encode_png_bytes(montage_arr)).decode("ascii")
        alt_text = html.escape(f"{title} montage", quote=True)
        montage_html = (
            '<section class="card">'
            "<h2>Contact Sheet Montage</h2>"
            f'<div class="montage-wrap"><img src="data:image/png;base64,{png_b64}" '
            f'alt="{alt_text}" /></div>'
            "</section>"
        )

    histograms_html = ""
    if include_histograms and collected:
        svg_cards = []
        for label, img in collected:
            svg = build_histogram_svg(img, title=label)
            svg_cards.append(f'<div class="hist-card">{svg}</div>')
        histograms_html = (
            '<section class="card">'
            "<h2>Intensity Histograms</h2>"
            f'<div class="hist-grid">{"".join(svg_cards)}</div>'
            "</section>"
        )

    stats_rows_html = []
    bids_entries: list[dict[str, Any]] = []
    for label, img in collected:
        st = _compute_stats(img)
        shape_str = " x ".join(str(d) for d in st["shape"]) if st["shape"] else "-"
        stats_rows_html.append(
            "<tr>"
            f"<td>{html.escape(label, quote=True)}</td>"
            f"<td><code>{html.escape(shape_str, quote=True)}</code></td>"
            f"<td><code>{html.escape(str(st['dtype']), quote=True)}</code></td>"
            f'<td class="num">{html.escape(_format_stat(st["min"]), quote=True)}</td>'
            f'<td class="num">{html.escape(_format_stat(st["max"]), quote=True)}</td>'
            f'<td class="num">{html.escape(_format_stat(st["mean"]), quote=True)}</td>'
            f'<td class="num">{html.escape(_format_stat(st["std"]), quote=True)}</td>'
            "</tr>"
        )
        if include_bids_json:
            extra_fields = {"Label": label}
            if metadata is not None and len(collected) == 1:
                sidecar = build_bids_sidecar(metadata, extra=extra_fields)
            else:
                sidecar = build_bids_sidecar(img, extra=extra_fields)
            bids_entries.append(sidecar)

    stats_html = ""
    if stats_rows_html:
        stats_html = (
            '<section class="card">'
            "<h2>Image Statistics</h2>"
            "<table>"
            "<thead><tr>"
            "<th>Image</th><th>Shape</th><th>Dtype</th>"
            '<th class="num">Min</th><th class="num">Max</th>'
            '<th class="num">Mean</th><th class="num">Std</th>'
            "</tr></thead>"
            f"<tbody>{''.join(stats_rows_html)}</tbody>"
            "</table>"
            "</section>"
        )

    batch_html = ""
    if summary is not None:
        file_rows = []
        for entry in summary.get("files") or ():
            name = pathlib.Path(str(entry.get("path", ""))).name or "-"
            status_val = str(entry.get("status") or "-")
            shape_val = entry.get("shape")
            shape_s = " x ".join(str(d) for d in shape_val) if shape_val else "-"
            rows_cnt = int(entry.get("results_rows", 0))
            ms_val = float(entry.get("elapsed_ms", 0.0))
            err_val = str(entry.get("error") or "")
            file_rows.append(
                "<tr>"
                f"<td>{html.escape(name, quote=True)}</td>"
                f"<td><code>{html.escape(status_val, quote=True)}</code></td>"
                f"<td><code>{html.escape(shape_s, quote=True)}</code></td>"
                f'<td class="num">{rows_cnt}</td>'
                f'<td class="num">{ms_val:.1f}</td>'
                f"<td>{html.escape(err_val, quote=True)}</td>"
                "</tr>"
            )
        batch_meta = (
            f"<p>Input: <code>{html.escape(str(summary.get('input_dir', '')), quote=True)}</code> | "
            f"Total: {int(summary.get('total', 0))} | "
            f"Succeeded: {int(summary.get('succeeded', 0))} | "
            f"Failed: {int(summary.get('failed', 0))} | "
            f"Skipped: {int(summary.get('skipped', 0))} | "
            f"Elapsed: {float(summary.get('elapsed_ms', 0.0)):.1f} ms</p>"
        )
        batch_table = (
            "<table><thead><tr>"
            "<th>File</th><th>Status</th><th>Shape</th>"
            '<th class="num">Results Rows</th><th class="num">Time (ms)</th><th>Error</th>'
            f"</tr></thead><tbody>{''.join(file_rows)}</tbody></table>"
            if file_rows
            else "<p>No matching files.</p>"
        )
        batch_html = f'<section class="card"><h2>Batch Run Summary</h2>{batch_meta}{batch_table}</section>'

    meta_html = ""
    if metadata is not None:
        meta_rows = []
        for k, v in metadata.items():
            meta_rows.append(
                "<tr>"
                f"<th>{html.escape(str(k), quote=True)}</th>"
                f"<td><code>{html.escape(json.dumps(v) if isinstance(v, (dict, list)) else str(v), quote=True)}</code></td>"
                "</tr>"
            )
        meta_html = (
            '<section class="card"><h2>Metadata</h2>'
            f"<table><tbody>{''.join(meta_rows)}</tbody></table></section>"
        )

    plate_html = ""
    if plate_values is not None:
        max_r_idx = 7
        max_c_idx = 11
        for wk in plate_values:
            r_idx, c_idx = _parse_plate_well_key(str(wk))
            max_r_idx = max(max_r_idx, r_idx)
            max_c_idx = max(max_c_idx, c_idx)
        p_rows = 16 if (max_r_idx >= 8 or max_c_idx >= 12) else 8
        p_cols = 24 if (max_r_idx >= 8 or max_c_idx >= 12) else 12
        p_rows = max(p_rows, max_r_idx + 1)
        p_cols = max(p_cols, max_c_idx + 1)
        plate_svg = build_plate_heatmap_svg(plate_values, rows=p_rows, cols=p_cols)
        plate_html = (
            '<section class="card">'
            "<h2>Plate Heatmap</h2>"
            f'<div class="plate-wrap">{plate_svg}</div>'
            "</section>"
        )

    esc_title = html.escape(str(title), quote=True)
    doc = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8" />\n'
        f"<title>{esc_title}</title>\n"
        "<style>\n"
        "body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; "
        "background: #0f1216; color: #e6edf3; margin: 24px; line-height: 1.45; }\n"
        "h1 { margin: 0 0 6px 0; font-size: 1.5rem; }\n"
        "h2 { margin: 0 0 12px 0; font-size: 1.1rem; color: #c9d1d9; }\n"
        ".subtitle { color: #8b949e; font-size: 0.9rem; margin-bottom: 20px; }\n"
        ".card { background: #161b22; border: 1px solid #30363d; border-radius: 8px; "
        "padding: 16px; margin-bottom: 18px; }\n"
        ".montage-wrap { overflow-x: auto; }\n"
        ".montage-wrap img { max-width: 100%; height: auto; border-radius: 4px; image-rendering: pixelated; }\n"
        ".hist-grid { display: flex; flex-wrap: wrap; gap: 12px; }\n"
        ".hist-card { flex: 0 0 auto; }\n"
        "table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }\n"
        "th, td { border-bottom: 1px solid #21262d; padding: 6px 10px; text-align: left; }\n"
        "th { color: #8b949e; font-weight: 600; }\n"
        ".num { text-align: right; font-variant-numeric: tabular-nums; }\n"
        "code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.85em; }\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f"<h1>{esc_title}</h1>\n"
        f'<div class="subtitle">Generated by Fijera {html.escape(str(_PYFIJI_VERSION), quote=True)} &middot; {html.escape(timestamp, quote=True)}</div>\n'
        f"{batch_html}\n"
        f"{meta_html}\n"
        f"{plate_html}\n"
        f"{montage_html}\n"
        f"{histograms_html}\n"
        f"{stats_html}\n"
        "</body>\n"
        "</html>\n"
    )
    out_path.write_bytes(doc.encode("utf-8"))

    if include_bids_json:
        sidecar_path = out_path.with_suffix(".bids.json")
        if len(bids_entries) == 1:
            sidecar_payload: dict[str, Any] = bids_entries[0]
        elif metadata is not None and not bids_entries:
            sidecar_payload = build_bids_sidecar(metadata)
        elif bids_entries:
            sidecar_payload = dict(bids_entries[0])
            sidecar_payload["Images"] = bids_entries
        else:
            sidecar_payload = {
                "Title": str(title),
                "Software": "Fijera",
                "SoftwareVersion": str(_PYFIJI_VERSION),
                "Images": [],
            }
        sidecar_path.write_bytes(
            (json.dumps(sidecar_payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        )

    return out_path


_DEFAULT_CHANNEL_COLORS: tuple[tuple[int, int, int], ...] = (
    (255, 0, 0),
    (0, 255, 0),
    (0, 0, 255),
    (255, 255, 255),
    (0, 255, 255),
    (255, 0, 255),
    (255, 255, 0),
    (255, 255, 255),
)

_NAMED_RGB_COLORS: dict[str, tuple[int, int, int]] = {
    "red": (255, 0, 0),
    "r": (255, 0, 0),
    "green": (0, 255, 0),
    "g": (0, 255, 0),
    "blue": (0, 0, 255),
    "b": (0, 0, 255),
    "cyan": (0, 255, 255),
    "c": (0, 255, 255),
    "magenta": (255, 0, 255),
    "m": (255, 0, 255),
    "yellow": (255, 255, 0),
    "y": (255, 255, 0),
    "white": (255, 255, 255),
    "w": (255, 255, 255),
    "gray": (255, 255, 255),
    "grey": (255, 255, 255),
    "grays": (255, 255, 255),
    "orange": (255, 165, 0),
}

_VALID_Z_PROJECTIONS = ("max", "mean", "sum", "min")
_VALID_MONTAGE_LAYOUTS = ("row", "column", "grid")


def _validate_int_arg(value: int, name: str) -> int:
    """Validate that `value` is an integer (rejecting booleans and fractional floats)."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)) and math.isfinite(float(value)) and float(value).is_integer():
        return int(value)
    raise ValueError(f"{name} must be an integer; got {value!r}")


def _validate_pos_float_arg(value: float, name: str) -> float:
    """Validate that `value` is finite and strictly positive."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be a positive number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return val


def _parse_rgb_color(color: str | Sequence[int | float]) -> tuple[int, int, int]:
    """Parse a color name, `#RRGGBB` hex string, or 3-element RGB sequence into `(r, g, b)`."""
    if isinstance(color, str):
        key = color.strip().lower()
        if key in _NAMED_RGB_COLORS:
            return _NAMED_RGB_COLORS[key]
        if len(key) == 7 and key.startswith("#"):
            try:
                return (int(key[1:3], 16), int(key[3:5], 16), int(key[5:7], 16))
            except ValueError as exc:
                raise ValueError(f"Invalid hex color: {color!r}") from exc
        raise ValueError(f"Unsupported color name: {color!r}")

    if isinstance(color, (bytes, bytearray)) or not isinstance(color, (Sequence, np.ndarray)):
        raise ValueError(f"Color must be a string or 3-tuple of ints; got {color!r}")
    items = list(color)
    if len(items) != 3:
        raise ValueError(f"RGB color must have 3 components; got {color!r}")
    rgb: list[int] = []
    for comp in items:
        if isinstance(comp, (bool, np.bool_)):
            raise ValueError(f"RGB color component cannot be bool; got {color!r}")
        val = float(comp)
        if not math.isfinite(val) or val < 0.0 or val > 255.0:
            raise ValueError(f"RGB color components must be in [0, 255]; got {color!r}")
        rgb.append(int(round(val)))
    return (rgb[0], rgb[1], rgb[2])


def _palette_from_rgb(rgb: tuple[int, int, int]) -> np.ndarray:
    """Build a `(256, 3)` `uint8` linear ramp LUT from an `(r, g, b)` target color."""
    ramp = np.linspace(0.0, 1.0, 256, dtype=np.float64)[:, None]
    target = np.asarray(rgb, dtype=np.float64)[None, :]
    return np.clip(np.rint(ramp * target), 0.0, 255.0).astype(np.uint8)


def _project_z_stack(stack: np.ndarray, mode: str) -> np.ndarray:
    """Safely reduce `(Z, H, W)` `float64` stack over Z without NaN/Inf warnings."""
    if stack.shape[0] == 1:
        return stack[0].copy()
    finite = np.isfinite(stack)
    cnt = np.sum(finite, axis=0)
    has_any = cnt > 0
    if mode == "sum":
        with np.errstate(invalid="ignore", over="ignore"):
            sums = np.sum(np.where(finite, stack, 0.0), axis=0)
        return np.where(has_any, sums, np.nan)
    if mode == "mean":
        with np.errstate(invalid="ignore", over="ignore"):
            sums = np.sum(np.where(finite, stack, 0.0), axis=0)
        out = np.full(stack.shape[1:], np.nan, dtype=np.float64)
        out[has_any] = sums[has_any] / cnt[has_any]
        return out
    if mode == "max":
        return np.where(has_any, np.max(np.where(finite, stack, -np.inf), axis=0), np.nan)
    if mode == "min":
        return np.where(has_any, np.min(np.where(finite, stack, np.inf), axis=0), np.nan)
    raise ValueError(f"z_projection must be one of {_VALID_Z_PROJECTIONS}; got {mode!r}")


def _validate_channel_indices(channels: Sequence[int] | None, total_c: int) -> list[int]:
    """Validate optional 0-based channel selection against `total_c`."""
    if channels is None:
        return list(range(total_c))
    if isinstance(channels, (str, bytes)):
        raise ValueError("channels must be a sequence of integer channel indices")
    raw = list(channels)
    if not raw:
        raise ValueError("channels must be non-empty when specified")
    out: list[int] = []
    for ch in raw:
        idx = _validate_int_arg(ch, "channel")
        if idx < 0 or idx >= total_c:
            raise IndexError(f"Channel index {idx} out of range for nC={total_c}")
        out.append(idx)
    return out


def _extract_composite_inputs(
    imp: ImagePlus | np.ndarray,
    *,
    channels: Sequence[int] | None,
    z_projection: str | None,
    slice_z: int,
    frame_t: int,
) -> tuple[list[np.ndarray], int, list[int], bool, ImagePlus | None]:
    """Extract per-channel 2D `float64` planes and metadata for composite rendering."""
    if z_projection is not None and z_projection not in _VALID_Z_PROJECTIONS:
        raise ValueError(
            f"z_projection must be None or one of {_VALID_Z_PROJECTIONS}; got {z_projection!r}"
        )
    z_idx = _validate_int_arg(slice_z, "slice_z")
    t_idx = _validate_int_arg(frame_t, "frame_t")

    if isinstance(imp, ImagePlus):
        n_t, n_z, n_c, h, w = imp.planes.shape
        if h == 0 or w == 0:
            raise ValueError(f"Input ImagePlus cannot be empty; got shape {(h, w)}")
        if t_idx < 0 or t_idx >= n_t:
            raise IndexError(f"frame_t {t_idx} out of range for nT={n_t}")
        if z_projection is None and (z_idx < 0 or z_idx >= n_z):
            raise IndexError(f"slice_z {z_idx} out of range for nZ={n_z}")

        if imp.image_type == COLOR_RGB:
            total_c = 3
            sel = _validate_channel_indices(channels, total_c)
            if z_projection is None:
                packed = np.asarray(imp.planes.plane(t_idx, z_idx, 0), dtype=np.uint32)
                rgb_u8 = _unpack_rgb_plane(packed)
                planes = [rgb_u8[..., c].astype(np.float64) for c in sel]
            else:
                z_planes = np.stack(
                    [_unpack_rgb_plane(imp.planes.plane(t_idx, z, 0)).astype(np.float64) for z in range(n_z)],
                    axis=0,
                )
                planes = [_project_z_stack(z_planes[..., c], z_projection) for c in sel]
            return planes, total_c, sel, True, imp

        sel = _validate_channel_indices(channels, n_c)
        planes = []
        for c in sel:
            if z_projection is None:
                planes.append(np.asarray(imp.planes.plane(t_idx, z_idx, c), dtype=np.float64))
            else:
                stack_c = np.stack(
                    [np.asarray(imp.planes.plane(t_idx, z, c), dtype=np.float64) for z in range(n_z)],
                    axis=0,
                )
                planes.append(_project_z_stack(stack_c, z_projection))
        return planes, n_c, sel, False, imp

    arr = np.asarray(imp)
    if arr.size == 0 or any(dim == 0 for dim in arr.shape):
        raise ValueError(f"Input array cannot be empty; got shape {arr.shape}")
    if arr.ndim == 2:
        arr_5d = arr[np.newaxis, np.newaxis, np.newaxis, :, :]
    elif arr.ndim == 3:
        arr_5d = arr[np.newaxis, np.newaxis, :, :, :]
    elif arr.ndim == 4:
        arr_5d = arr[np.newaxis, :, :, :, :]
    elif arr.ndim == 5:
        arr_5d = arr
    else:
        raise ValueError(f"Expected 2D, 3D (C, Y, X), 4D (Z, C, Y, X), or 5D (T, Z, C, Y, X) array; got {arr.shape}")

    n_t, n_z, n_c, _, _ = arr_5d.shape
    if t_idx < 0 or t_idx >= n_t:
        raise IndexError(f"frame_t {t_idx} out of range for nT={n_t}")
    if z_projection is None and (z_idx < 0 or z_idx >= n_z):
        raise IndexError(f"slice_z {z_idx} out of range for nZ={n_z}")

    sel = _validate_channel_indices(channels, n_c)
    planes = []
    for c in sel:
        if z_projection is None:
            planes.append(np.asarray(arr_5d[t_idx, z_idx, c], dtype=np.float64))
        else:
            stack_c = np.asarray(arr_5d[t_idx, :, c], dtype=np.float64)
            planes.append(_project_z_stack(stack_c, z_projection))
    return planes, n_c, sel, False, None


def render_composite_rgb(
    imp: ImagePlus | np.ndarray,
    *,
    channels: Sequence[int] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    percentiles: tuple[float, float] | None = None,
    z_projection: str | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
) -> np.ndarray:
    """Render single- or multi-channel `ImagePlus` or array to `(H, W, 3)` `uint8` RGB.

    Honors `ImagePlus.luts` (palettes and `(lut.min, lut.max)` when `lut.max > lut.min`)
    by default, supports `COLOR_RGB` unpacking and Z projections (`"max"`, `"mean"`, `"sum"`,
    `"min"`), and falls back safely to finite min/max or percentiles without crashing on
    constant, NaN, or Inf planes.
    """
    planes, total_c, sel, is_rgb, src_imp = _extract_composite_inputs(
        imp,
        channels=channels,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )
    n_sel = len(sel)

    if (
        is_rgb
        and channels is None
        and colors is None
        and display_ranges is None
        and percentiles is None
    ):
        stacked = np.stack(planes, axis=-1)
        clean = np.where(np.isfinite(stacked), stacked, 0.0)
        return np.clip(np.rint(clean), 0.0, 255.0).astype(np.uint8)

    if colors is not None:
        color_list = list(colors)
        if len(color_list) != n_sel:
            raise ValueError(
                f"colors length ({len(color_list)}) must match selected channels ({n_sel})"
            )
        palettes = [_palette_from_rgb(_parse_rgb_color(c)) for c in color_list]
    elif is_rgb:
        palettes = [_palette_from_rgb(_DEFAULT_CHANNEL_COLORS[c]) for c in sel]
    elif src_imp is not None and len(src_imp.luts) >= total_c and (
        src_imp.composite or total_c == 1 or any(not lut.is_default() for lut in src_imp.luts)
    ):
        palettes = [np.asarray(src_imp.luts[c].palette, dtype=np.uint8) for c in sel]
    elif total_c == 1:
        palettes = [_palette_from_rgb((255, 255, 255))]
    else:
        palettes = [_palette_from_rgb(_DEFAULT_CHANNEL_COLORS[c % len(_DEFAULT_CHANNEL_COLORS)]) for c in sel]

    parsed_ranges: list[tuple[float, float]] | None = None
    if display_ranges is not None:
        range_list = list(display_ranges)
        if len(range_list) != n_sel:
            raise ValueError(
                f"display_ranges length ({len(range_list)}) must match selected channels ({n_sel})"
            )
        parsed_ranges = []
        for rng_item in range_list:
            raw_rng: Any = rng_item
            if isinstance(raw_rng, (str, bytes)) or not isinstance(raw_rng, (Sequence, np.ndarray)) or len(raw_rng) != 2:
                raise ValueError(f"Each display_range must be a (lo, hi) 2-tuple; got {rng_item!r}")
            if isinstance(raw_rng[0], (bool, np.bool_)) or isinstance(raw_rng[1], (bool, np.bool_)):
                raise ValueError(f"display_range bounds cannot be bool; got {rng_item!r}")
            lo_f = float(raw_rng[0])
            hi_f = float(raw_rng[1])
            if not (math.isfinite(lo_f) and math.isfinite(hi_f)) or hi_f < lo_f:
                raise ValueError(f"Invalid display_range {(lo_f, hi_f)!r}; require finite lo <= hi")
            parsed_ranges.append((lo_f, hi_f))

    pct_bounds: tuple[float, float] | None = None
    if percentiles is not None:
        raw_pct: Any = percentiles
        if isinstance(raw_pct, (str, bytes)) or not isinstance(raw_pct, (Sequence, np.ndarray)) or len(raw_pct) != 2:
            raise ValueError(f"percentiles must be a (low, high) 2-tuple; got {percentiles!r}")
        if isinstance(raw_pct[0], (bool, np.bool_)) or isinstance(raw_pct[1], (bool, np.bool_)):
            raise ValueError(f"percentiles cannot be bool; got {percentiles!r}")
        p_lo = float(raw_pct[0])
        p_hi = float(raw_pct[1])
        if not (math.isfinite(p_lo) and math.isfinite(p_hi)) or p_lo < 0.0 or p_hi > 100.0 or p_hi < p_lo:
            raise ValueError(f"percentiles must satisfy 0 <= low <= high <= 100; got {percentiles!r}")
        pct_bounds = (p_lo, p_hi)

    h, w = planes[0].shape
    acc = np.zeros((h, w, 3), dtype=np.int32)

    for idx, c in enumerate(sel):
        plane = planes[idx]
        finite_mask = np.isfinite(plane)
        if not np.any(finite_mask):
            continue

        if parsed_ranges is not None:
            lo_v, hi_v = parsed_ranges[idx]
        elif pct_bounds is not None:
            finite_vals = plane[finite_mask]
            q_lo, q_hi = np.percentile(finite_vals, [pct_bounds[0], pct_bounds[1]])
            lo_v, hi_v = float(q_lo), float(q_hi)
        elif (
            not is_rgb
            and src_imp is not None
            and len(src_imp.luts) > c
            and src_imp.luts[c].is_set
            and math.isfinite(float(src_imp.luts[c].min))
            and math.isfinite(float(src_imp.luts[c].max))
            and float(src_imp.luts[c].max) > float(src_imp.luts[c].min)
        ):
            lo_v = float(src_imp.luts[c].min)
            hi_v = float(src_imp.luts[c].max)
        elif is_rgb:
            lo_v, hi_v = 0.0, 255.0
        else:
            finite_vals = plane[finite_mask]
            lo_v = float(np.min(finite_vals))
            hi_v = float(np.max(finite_vals))

        if not (math.isfinite(lo_v) and math.isfinite(hi_v)) or hi_v <= lo_v:
            continue

        pal = palettes[idx]
        max_pal = len(pal) - 1
        with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
            span = hi_v - lo_v
            if math.isfinite(span) and span > 0.0:
                scale = float(max_pal) / span
                scaled = (np.where(finite_mask, plane, lo_v) - lo_v) * scale
            else:
                half_span = (hi_v * 0.5) - (lo_v * 0.5)
                if math.isfinite(half_span) and half_span > 0.0:
                    scaled = (
                        (np.where(finite_mask, plane, lo_v) * 0.5 - lo_v * 0.5) / half_span
                    ) * float(max_pal)
                else:
                    scaled = np.zeros_like(plane, dtype=np.float64)
            scaled = np.nan_to_num(scaled, nan=0.0, posinf=float(max_pal), neginf=0.0)
            lut_idx = np.clip(np.rint(scaled), 0.0, float(max_pal)).astype(np.intp)
        rgb_ch = pal[lut_idx]
        if not np.all(finite_mask):
            rgb_ch = np.where(finite_mask[..., None], rgb_ch, np.uint8(0))
        acc += rgb_ch

    return np.clip(acc, 0, 255).astype(np.uint8)


def build_channel_montage(
    imp: ImagePlus | np.ndarray,
    *,
    include_merge: bool = True,
    split_grayscale: bool = False,
    layout: str = "row",
    gap_px: int = 4,
    gap_color: tuple[int, int, int] = (255, 255, 255),
    scale_bar_length: float | None = None,
    pixel_size: float | None = None,
    scale_bar_height_px: int = 4,
    scale_bar_margin_px: int = 12,
    scale_bar_color: tuple[int, int, int] = (255, 255, 255),
    **render_kwargs: Any,
) -> np.ndarray:
    """Build a publication-ready `[Ch_0, ..., Merge]` channel montage `(H, W, 3)` `uint8`.

    Renders each selected channel individually (in grayscale when `split_grayscale=True` or
    its LUT color otherwise) plus an optional additive `Merge` composite panel, arranged in
    `"row"`, `"column"`, or `"grid"` layout with optional calibrated scale bar on the last panel.
    """
    if layout not in _VALID_MONTAGE_LAYOUTS:
        raise ValueError(f"layout must be one of {_VALID_MONTAGE_LAYOUTS}; got {layout!r}")
    gap_i = _validate_int_arg(gap_px, "gap_px")
    if gap_i < 0:
        raise ValueError(f"gap_px must be >= 0; got {gap_px!r}")
    gap_rgb = _parse_rgb_color(gap_color)

    bar_h = _validate_int_arg(scale_bar_height_px, "scale_bar_height_px")
    if bar_h < 1:
        raise ValueError(f"scale_bar_height_px must be >= 1; got {scale_bar_height_px!r}")
    bar_margin = _validate_int_arg(scale_bar_margin_px, "scale_bar_margin_px")
    if bar_margin < 0:
        raise ValueError(f"scale_bar_margin_px must be >= 0; got {scale_bar_margin_px!r}")
    bar_rgb = _parse_rgb_color(scale_bar_color)

    bar_len = _validate_pos_float_arg(scale_bar_length, "scale_bar_length") if scale_bar_length is not None else None
    px_override = _validate_pos_float_arg(pixel_size, "pixel_size") if pixel_size is not None else None

    allowed_render_keys = {
        "channels",
        "colors",
        "display_ranges",
        "percentiles",
        "z_projection",
        "slice_z",
        "frame_t",
    }
    unknown = set(render_kwargs) - allowed_render_keys
    if unknown:
        first = sorted(unknown)[0]
        raise TypeError(f"build_channel_montage() got an unexpected keyword argument {first!r}")

    channels = render_kwargs.get("channels")
    colors = render_kwargs.get("colors")
    display_ranges = render_kwargs.get("display_ranges")
    percentiles = render_kwargs.get("percentiles")
    z_projection = render_kwargs.get("z_projection")
    slice_z = render_kwargs.get("slice_z", 0)
    frame_t = render_kwargs.get("frame_t", 0)

    _, _, sel_channels, _, src_imp = _extract_composite_inputs(
        imp,
        channels=channels,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )
    n_sel = len(sel_channels)

    colors_list = list(colors) if colors is not None else None
    if colors_list is not None and len(colors_list) != n_sel:
        raise ValueError(
            f"colors length ({len(colors_list)}) must match selected channels ({n_sel})"
        )
    ranges_list = list(display_ranges) if display_ranges is not None else None
    if ranges_list is not None and len(ranges_list) != n_sel:
        raise ValueError(
            f"display_ranges length ({len(ranges_list)}) must match selected channels ({n_sel})"
        )

    panels: list[np.ndarray] = []
    for idx, ch in enumerate(sel_channels):
        ch_colors: Sequence[str | tuple[int, int, int]] | None
        if split_grayscale:
            ch_colors = [(255, 255, 255)]
        elif colors_list is not None:
            ch_colors = [colors_list[idx]]
        else:
            ch_colors = None
        ch_ranges = [ranges_list[idx]] if ranges_list is not None else None
        panel = render_composite_rgb(
            imp,
            channels=[ch],
            colors=ch_colors,
            display_ranges=ch_ranges,
            percentiles=percentiles,
            z_projection=z_projection,
            slice_z=slice_z,
            frame_t=frame_t,
        )
        panels.append(panel)

    if include_merge:
        merge_panel = render_composite_rgb(
            imp,
            channels=sel_channels,
            colors=colors_list,
            display_ranges=ranges_list,
            percentiles=percentiles,
            z_projection=z_projection,
            slice_z=slice_z,
            frame_t=frame_t,
        )
        panels.append(merge_panel)

    panel_h, panel_w, _ = panels[0].shape

    if bar_len is not None:
        if px_override is not None:
            eff_px = px_override
        elif (
            src_imp is not None
            and src_imp.calibration is not None
            and math.isfinite(float(src_imp.calibration.pixel_width))
            and float(src_imp.calibration.pixel_width) > 0.0
        ):
            eff_px = float(src_imp.calibration.pixel_width)
        else:
            eff_px = 1.0

        ratio = bar_len / eff_px
        if not math.isfinite(ratio):
            raise ValueError(
                f"Scale bar ratio {bar_len!r} / {eff_px!r} overflows finite float"
            )
        try:
            bar_px = max(1, int(round(ratio)))
        except (OverflowError, ValueError) as exc:
            raise ValueError(
                f"Scale bar width for length {bar_len!r} and pixel_size {eff_px!r} overflows"
            ) from exc
        if bar_px > panel_w:
            raise ValueError(
                f"Scale bar width ({bar_px} px) exceeds panel width ({panel_w} px)"
            )
        if bar_h > panel_h:
            raise ValueError(
                f"Scale bar height ({bar_h} px) exceeds panel height ({panel_h} px)"
            )
        margin_x = min(bar_margin, max(0, panel_w - bar_px))
        margin_y = min(bar_margin, max(0, panel_h - bar_h))
        x1 = panel_w - margin_x
        x0 = x1 - bar_px
        y1 = panel_h - margin_y
        y0 = y1 - bar_h

        last_panel = panels[-1].copy()
        last_panel[y0:y1, x0:x1] = np.asarray(bar_rgb, dtype=np.uint8)
        panels[-1] = last_panel

    n_panels = len(panels)
    if layout == "row":
        n_rows, n_cols = 1, n_panels
    elif layout == "column":
        n_rows, n_cols = n_panels, 1
    else:
        n_cols = math.ceil(math.sqrt(n_panels))
        n_rows = math.ceil(n_panels / n_cols)

    canvas_h = n_rows * panel_h + max(0, n_rows - 1) * gap_i
    canvas_w = n_cols * panel_w + max(0, n_cols - 1) * gap_i
    canvas = np.empty((canvas_h, canvas_w, 3), dtype=np.uint8)
    canvas[:] = np.asarray(gap_rgb, dtype=np.uint8)

    for idx, panel in enumerate(panels):
        row, col = divmod(idx, n_cols)
        y0 = row * (panel_h + gap_i)
        x0 = col * (panel_w + gap_i)
        canvas[y0 : y0 + panel_h, x0 : x0 + panel_w] = panel

    return canvas


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def _parse_color_hex_and_rgb(color: str | Sequence[int | float]) -> tuple[str, tuple[int, int, int]]:
    if isinstance(color, str):
        stripped = color.strip()
        if len(stripped) == 4 and stripped.startswith("#"):
            try:
                r = int(stripped[1] * 2, 16)
                g = int(stripped[2] * 2, 16)
                b = int(stripped[3] * 2, 16)
                return _rgb_to_hex((r, g, b)), (r, g, b)
            except ValueError as exc:
                raise ValueError(f"Invalid hex color: {color!r}") from exc
    rgb = _parse_rgb_color(color)
    return _rgb_to_hex(rgb), rgb


def _index_to_panel_letter(idx: int) -> str:
    return _index_to_row_letters(idx)


def _resolve_scale_bar_unit(src_imp: ImagePlus | None, scale_bar_unit: str | None) -> str:
    if scale_bar_unit is not None:
        cleaned = str(scale_bar_unit).strip()
        return cleaned if cleaned else "px"
    if src_imp is not None and src_imp.calibration is not None:
        raw = str(src_imp.calibration.unit or "").strip()
        if raw and raw.lower() not in ("pixel", "pixels", "px"):
            if raw.lower() in ("micron", "microns", "micrometer", "micrometers"):
                return "\u00b5m"
            return raw
    return "px"


def _format_scale_bar_text(length: float, unit: str) -> str:
    val_str = str(int(length)) if float(length).is_integer() and abs(length) < 1e9 else f"{length:g}"
    return f"{val_str} {unit}"


def _resolve_inset_rect(inset_roi: Any, panel_w: int, panel_h: int) -> tuple[int, int, int, int]:
    """Resolve an ImageJ `Roi` or `(x, y, w, h)` tuple into a clamped pixel rect."""
    candidate = getattr(inset_roi, "_inner", inset_roi)
    if hasattr(candidate, "bounds_rect"):
        rx, ry, rw, rh = (int(v) for v in candidate.bounds_rect())
    elif isinstance(candidate, (tuple, list)) and len(candidate) == 4:
        vals: list[int] = []
        for item in candidate:
            if isinstance(item, (bool, np.bool_)):
                raise ValueError(f"inset_roi coordinates cannot be bool; got {inset_roi!r}")
            fval = float(item)
            if not math.isfinite(fval):
                raise ValueError(f"inset_roi coordinates must be finite; got {inset_roi!r}")
            vals.append(int(round(fval)))
        rx, ry, rw, rh = vals
    else:
        raise TypeError(
            "inset_roi must be a Roi or a 4-tuple (x, y, w, h); "
            f"got {type(inset_roi).__name__}"
        )

    if rw < 1 or rh < 1:
        raise ValueError(f"inset_roi width and height must be >= 1; got {(rx, ry, rw, rh)!r}")
    x0 = max(0, rx)
    y0 = max(0, ry)
    x1 = min(panel_w, rx + rw)
    y1 = min(panel_h, ry + rh)
    if x1 <= x0 or y1 <= y0:
        raise ValueError(
            f"inset_roi {(rx, ry, rw, rh)!r} does not intersect panel size {(panel_w, panel_h)!r}"
        )
    return x0, y0, x1 - x0, y1 - y0


def _resolve_channel_range_and_palette(
    plane: np.ndarray,
    ch_idx: int,
    *,
    is_rgb: bool,
    src_imp: ImagePlus | None,
    total_c: int,
    explicit_color: str | tuple[int, int, int] | None,
    explicit_range: tuple[float, float] | None,
    percentiles: tuple[float, float] | None,
    split_grayscale: bool,
) -> tuple[np.ndarray, tuple[float, float]]:
    if split_grayscale:
        palette = _palette_from_rgb((255, 255, 255))
    elif explicit_color is not None:
        palette = _palette_from_rgb(_parse_rgb_color(explicit_color))
    elif is_rgb:
        palette = _palette_from_rgb(_DEFAULT_CHANNEL_COLORS[ch_idx % len(_DEFAULT_CHANNEL_COLORS)])
    elif src_imp is not None and len(src_imp.luts) > ch_idx and (
        src_imp.composite or total_c == 1 or any(not lut.is_default() for lut in src_imp.luts)
    ):
        palette = np.asarray(src_imp.luts[ch_idx].palette, dtype=np.uint8)
    elif total_c == 1:
        palette = _palette_from_rgb((255, 255, 255))
    else:
        palette = _palette_from_rgb(_DEFAULT_CHANNEL_COLORS[ch_idx % len(_DEFAULT_CHANNEL_COLORS)])

    finite_mask = np.isfinite(plane)
    if explicit_range is not None:
        lo_v, hi_v = float(explicit_range[0]), float(explicit_range[1])
    elif percentiles is not None and np.any(finite_mask):
        q_lo, q_hi = np.percentile(plane[finite_mask], [float(percentiles[0]), float(percentiles[1])])
        lo_v, hi_v = float(q_lo), float(q_hi)
    elif (
        not is_rgb
        and src_imp is not None
        and len(src_imp.luts) > ch_idx
        and src_imp.luts[ch_idx].is_set
        and math.isfinite(float(src_imp.luts[ch_idx].min))
        and math.isfinite(float(src_imp.luts[ch_idx].max))
        and float(src_imp.luts[ch_idx].max) > float(src_imp.luts[ch_idx].min)
    ):
        lo_v, hi_v = float(src_imp.luts[ch_idx].min), float(src_imp.luts[ch_idx].max)
    elif is_rgb:
        lo_v, hi_v = 0.0, 255.0
    elif np.any(finite_mask):
        finite_vals = plane[finite_mask]
        lo_v, hi_v = float(np.min(finite_vals)), float(np.max(finite_vals))
    else:
        lo_v, hi_v = 0.0, 1.0
    return palette, (lo_v, hi_v)


def _is_custom_panel_sequence(obj: Any) -> bool:
    return isinstance(obj, Sequence) and not isinstance(
        obj, (str, bytes, bytearray, np.ndarray, ImagePlus)
    )


def _prepare_figure_panels(
    imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    *,
    include_merge: bool,
    split_grayscale: bool,
    channels: Sequence[int] | None,
    colors: Sequence[str | tuple[int, int, int]] | None,
    display_ranges: Sequence[tuple[float, float]] | None,
    percentiles: tuple[float, float] | None,
    z_projection: str | None,
    slice_z: int,
    frame_t: int,
) -> tuple[list[np.ndarray], list[str], np.ndarray, tuple[float, float], ImagePlus | None]:
    """Render panel RGB arrays, default titles, reference LUT palette, range, and source `ImagePlus`."""
    if _is_custom_panel_sequence(imp):
        assert isinstance(imp, Sequence)
        entries = list(imp)
        if not entries:
            raise ValueError("Panel sequence must contain at least one panel")
        panels: list[np.ndarray] = []
        titles: list[str] = []
        src_imp: ImagePlus | None = None
        ref_palette = _palette_from_rgb((255, 255, 255))
        ref_range = (0.0, 255.0)
        colors_list = list(colors) if colors is not None else None
        ranges_list = list(display_ranges) if display_ranges is not None else None
        if colors_list is not None and len(colors_list) != len(entries):
            raise ValueError(
                f"colors length ({len(colors_list)}) must match panel count ({len(entries)})"
            )
        if ranges_list is not None and len(ranges_list) != len(entries):
            raise ValueError(
                f"display_ranges length ({len(ranges_list)}) must match panel count ({len(entries)})"
            )

        for idx, entry in enumerate(entries):
            raw_entry: Any = entry
            if isinstance(raw_entry, tuple) and len(raw_entry) == 2 and isinstance(raw_entry[0], str):
                p_title, raw_img = raw_entry[0], raw_entry[1]
            else:
                raw_img = raw_entry
                if isinstance(raw_img, ImagePlus):
                    p_title = str(raw_img.title or f"Panel {idx + 1}")
                else:
                    p_title = f"Panel {idx + 1}"

            raw_img = getattr(raw_img, "_inner", raw_img)
            if isinstance(raw_img, ImagePlus) and src_imp is None:
                src_imp = raw_img

            p_color = [colors_list[idx]] if colors_list is not None else None
            p_range = [ranges_list[idx]] if ranges_list is not None else None
            if (
                isinstance(raw_img, np.ndarray)
                and raw_img.ndim == 3
                and raw_img.shape[2] == 3
                and raw_img.dtype == np.uint8
                and p_color is None
                and p_range is None
                and percentiles is None
                and z_projection is None
            ):
                rgb = raw_img.copy()
                if idx == 0:
                    ref_range = (float(np.min(rgb)), float(np.max(rgb)))
            else:
                rgb = render_composite_rgb(
                    raw_img,
                    channels=channels,
                    colors=p_color,
                    display_ranges=p_range,
                    percentiles=percentiles,
                    z_projection=z_projection,
                    slice_z=slice_z,
                    frame_t=frame_t,
                )
                if idx == 0:
                    planes0, total0, sel0, is_rgb0, simp0 = _extract_composite_inputs(
                        raw_img,
                        channels=channels,
                        z_projection=z_projection,
                        slice_z=slice_z,
                        frame_t=frame_t,
                    )
                    ref_palette, ref_range = _resolve_channel_range_and_palette(
                        planes0[0],
                        sel0[0],
                        is_rgb=is_rgb0,
                        src_imp=simp0,
                        total_c=total0,
                        explicit_color=colors_list[0] if colors_list is not None else None,
                        explicit_range=ranges_list[0] if ranges_list is not None else None,
                        percentiles=percentiles,
                        split_grayscale=split_grayscale,
                    )
            panels.append(rgb)
            titles.append(p_title)
        return panels, titles, ref_palette, ref_range, src_imp

    target: Any = getattr(imp, "_inner", imp)
    planes, total_c, sel_channels, is_rgb, src_imp = _extract_composite_inputs(
        target,
        channels=channels,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )
    n_sel = len(sel_channels)
    colors_list = list(colors) if colors is not None else None
    if colors_list is not None and len(colors_list) != n_sel:
        raise ValueError(
            f"colors length ({len(colors_list)}) must match selected channels ({n_sel})"
        )
    ranges_list = list(display_ranges) if display_ranges is not None else None
    if ranges_list is not None and len(ranges_list) != n_sel:
        raise ValueError(
            f"display_ranges length ({len(ranges_list)}) must match selected channels ({n_sel})"
        )

    imp_ch_names = _resolve_imp_channels(src_imp) if src_imp is not None else []
    panels = []
    titles = []
    for idx, ch in enumerate(sel_channels):
        ch_colors: Sequence[str | tuple[int, int, int]] | None
        if split_grayscale:
            ch_colors = [(255, 255, 255)]
        elif colors_list is not None:
            ch_colors = [colors_list[idx]]
        else:
            ch_colors = None
        ch_ranges = [ranges_list[idx]] if ranges_list is not None else None
        panel = render_composite_rgb(
            target,
            channels=[ch],
            colors=ch_colors,
            display_ranges=ch_ranges,
            percentiles=percentiles,
            z_projection=z_projection,
            slice_z=slice_z,
            frame_t=frame_t,
        )
        panels.append(panel)
        if ch < len(imp_ch_names):
            titles.append(imp_ch_names[ch])
        else:
            titles.append(f"Channel {ch + 1}")

    if include_merge and n_sel > 1:
        merge_panel = render_composite_rgb(
            target,
            channels=sel_channels,
            colors=colors_list,
            display_ranges=ranges_list,
            percentiles=percentiles,
            z_projection=z_projection,
            slice_z=slice_z,
            frame_t=frame_t,
        )
        panels.append(merge_panel)
        titles.append("Merge")

    ref_palette, ref_range = _resolve_channel_range_and_palette(
        planes[0],
        sel_channels[0],
        is_rgb=is_rgb,
        src_imp=src_imp,
        total_c=total_c,
        explicit_color=colors_list[0] if colors_list is not None else None,
        explicit_range=ranges_list[0] if ranges_list is not None else None,
        percentiles=percentiles,
        split_grayscale=split_grayscale,
    )
    return panels, titles, ref_palette, ref_range, src_imp


def _resolve_panel_index(index: int, count: int, name: str) -> int:
    idx = _validate_int_arg(index, name)
    resolved = idx + count if idx < 0 else idx
    if resolved < 0 or resolved >= count:
        raise IndexError(f"{name}={index} out of range for {count} panels")
    return resolved


def _normalize_colorbar_mode(colorbar: bool | str) -> str | None:
    if isinstance(colorbar, (bool, np.bool_)):
        return "vertical" if bool(colorbar) else None
    if isinstance(colorbar, str):
        low = colorbar.strip().lower()
        if low in ("", "none", "false", "off"):
            return None
        if low in ("vertical", "v", "right"):
            return "vertical"
        if low in ("horizontal", "h", "bottom"):
            return "horizontal"
    raise ValueError(
        f"colorbar must be False, True, 'vertical', or 'horizontal'; got {colorbar!r}"
    )


def build_figure_svg(
    imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    *,
    include_merge: bool = True,
    split_grayscale: bool = False,
    layout: str = "row",
    panel_width_px: int = 256,
    gap_px: int = 12,
    margin_px: int = 16,
    background: str | tuple[int, int, int] = "#ffffff",
    text_color: str | tuple[int, int, int] = "#111111",
    font_family: str = "Arial, Helvetica, sans-serif",
    panel_labels: Sequence[str] | bool | None = True,
    channel_titles: Sequence[str] | bool | None = True,
    title: str | None = None,
    scale_bar_length: float | None = None,
    pixel_size: float | None = None,
    scale_bar_unit: str | None = None,
    scale_bar_color: str | tuple[int, int, int] = "#ffffff",
    scale_bar_height_px: float = 4.0,
    scale_bar_panel: int = -1,
    inset_roi: Any | None = None,
    inset_panel: int = -1,
    inset_zoom: float = 2.5,
    inset_color: str | tuple[int, int, int] = "#ffd166",
    colorbar: bool | str = False,
    colorbar_label: str | None = None,
    colorbar_range: tuple[float, float] | None = None,
    colorbar_color: str | tuple[int, int, int] | None = None,
    channels: Sequence[int] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    percentiles: tuple[float, float] | None = None,
    z_projection: str | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
) -> str:
    """Build a publication-grade vector SVG figure wrapping lossless base64 PNG panels.

    Supports multi-channel `[Ch_0, ..., Merge]` or custom panel sequences arranged in
    `"row"`, `"column"`, or `"grid"` layout, with bold panel letters (`A`, `B`, `C`, ...),
    per-panel channel titles, calibrated vector scale bar + text label, optional zoomed
    ROI inset highlight box + callout panel, and vertical/horizontal LUT colorbar.
    """
    if layout not in _VALID_MONTAGE_LAYOUTS:
        raise ValueError(f"layout must be one of {_VALID_MONTAGE_LAYOUTS}; got {layout!r}")
    p_width = _validate_int_arg(panel_width_px, "panel_width_px")
    if p_width < 16:
        raise ValueError(f"panel_width_px must be >= 16; got {panel_width_px!r}")
    gap_i = _validate_int_arg(gap_px, "gap_px")
    if gap_i < 0:
        raise ValueError(f"gap_px must be >= 0; got {gap_px!r}")
    margin_i = _validate_int_arg(margin_px, "margin_px")
    if margin_i < 0:
        raise ValueError(f"margin_px must be >= 0; got {margin_px!r}")

    bg_hex, _ = _parse_color_hex_and_rgb(background)
    txt_hex, _ = _parse_color_hex_and_rgb(text_color)
    sb_hex, _ = _parse_color_hex_and_rgb(scale_bar_color)
    inset_hex, _ = _parse_color_hex_and_rgb(inset_color)
    sb_h = _validate_pos_float_arg(scale_bar_height_px, "scale_bar_height_px")
    bar_len = (
        _validate_pos_float_arg(scale_bar_length, "scale_bar_length")
        if scale_bar_length is not None
        else None
    )
    px_override = (
        _validate_pos_float_arg(pixel_size, "pixel_size") if pixel_size is not None else None
    )
    zoom_val = _validate_pos_float_arg(inset_zoom, "inset_zoom")
    cb_mode = _normalize_colorbar_mode(colorbar)

    panels, default_titles, ref_palette, ref_range, src_imp = _prepare_figure_panels(
        imp,
        include_merge=include_merge,
        split_grayscale=split_grayscale,
        channels=channels,
        colors=colors,
        display_ranges=display_ranges,
        percentiles=percentiles,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )
    n_base_panels = len(panels)

    inset_overlay: tuple[int, int, int, int, int, int, int] | None = None
    inset_callout_idx: int | None = None
    if inset_roi is not None:
        target_idx = _resolve_panel_index(inset_panel, n_base_panels, "inset_panel")
        target_h, target_w, _ = panels[target_idx].shape
        rx, ry, rw, rh = _resolve_inset_rect(inset_roi, target_w, target_h)
        crop_rgb = panels[target_idx][ry : ry + rh, rx : rx + rw].copy()
        panels.append(crop_rgb)
        default_titles.append(f"Inset ({zoom_val:g}x)")
        inset_overlay = (target_idx, rx, ry, rw, rh, target_w, target_h)
        inset_callout_idx = len(panels) - 1

    n_panels = len(panels)

    # Panel letters (`A`, `B`, `C`, ... or custom list).
    resolved_letters: list[str] | None
    raw_pl: Any = panel_labels
    if raw_pl is False or raw_pl is None:
        resolved_letters = None
    elif raw_pl is True:
        resolved_letters = [_index_to_panel_letter(i) for i in range(n_panels)]
    elif isinstance(raw_pl, Sequence) and not isinstance(raw_pl, (str, bytes)):
        resolved_letters = [str(x) for x in raw_pl]
        if len(resolved_letters) != n_panels:
            raise ValueError(
                f"panel_labels length ({len(resolved_letters)}) must match panel count ({n_panels})"
            )
    else:
        raise TypeError(f"panel_labels must be bool, None, or sequence of strings; got {panel_labels!r}")

    # Per-panel channel titles.
    resolved_titles: list[str] | None
    raw_ct: Any = channel_titles
    if raw_ct is False or raw_ct is None:
        resolved_titles = None
    elif raw_ct is True:
        resolved_titles = list(default_titles)
    elif isinstance(raw_ct, Sequence) and not isinstance(raw_ct, (str, bytes)):
        custom_t = [str(x) for x in raw_ct]
        if inset_callout_idx is not None and len(custom_t) == n_base_panels:
            custom_t.append(default_titles[-1])
        if len(custom_t) != n_panels:
            raise ValueError(
                f"channel_titles length ({len(custom_t)}) must match panel count ({n_panels})"
            )
        resolved_titles = custom_t
    else:
        raise TypeError(
            f"channel_titles must be bool, None, or sequence of strings; got {channel_titles!r}"
        )

    # Resolve calibrated scale bar dimensions before layout emission.
    sb_target_idx: int | None = None
    sb_frac_w = 0.0
    sb_text = ""
    if bar_len is not None:
        sb_target_idx = (
            _resolve_panel_index(scale_bar_panel, n_base_panels, "scale_bar_panel")
            if scale_bar_panel < 0
            else _resolve_panel_index(scale_bar_panel, n_panels, "scale_bar_panel")
        )
        _sb_src_h, sb_src_w, _ = panels[sb_target_idx].shape
        if px_override is not None:
            eff_px = px_override
        elif (
            src_imp is not None
            and src_imp.calibration is not None
            and math.isfinite(float(src_imp.calibration.pixel_width))
            and float(src_imp.calibration.pixel_width) > 0.0
        ):
            eff_px = float(src_imp.calibration.pixel_width)
        else:
            eff_px = 1.0
        ratio = bar_len / eff_px
        if not math.isfinite(ratio) or ratio <= 0.0:
            raise ValueError(f"Scale bar ratio {bar_len!r} / {eff_px!r} is invalid")
        if ratio > float(sb_src_w):
            raise ValueError(
                f"Scale bar width ({ratio:.2f} px) exceeds panel width ({sb_src_w} px)"
            )
        sb_frac_w = ratio / float(sb_src_w)
        sb_unit = _resolve_scale_bar_unit(src_imp, scale_bar_unit)
        sb_text = _format_scale_bar_text(bar_len, sb_unit)

    # Colorbar palette & range.
    cb_palette = ref_palette
    if colorbar_color is not None:
        cb_palette = _palette_from_rgb(_parse_rgb_color(colorbar_color))
    if colorbar_range is not None:
        raw_cbr: Any = colorbar_range
        if (
            isinstance(raw_cbr, (str, bytes))
            or not isinstance(raw_cbr, (Sequence, np.ndarray))
            or len(raw_cbr) != 2
        ):
            raise ValueError(f"colorbar_range must be a (lo, hi) 2-tuple; got {colorbar_range!r}")
        c_lo, c_hi = float(raw_cbr[0]), float(raw_cbr[1])
        if not (math.isfinite(c_lo) and math.isfinite(c_hi)) or c_hi < c_lo:
            raise ValueError(f"Invalid colorbar_range {(c_lo, c_hi)!r}; require finite lo <= hi")
        cb_min, cb_max = c_lo, c_hi
    else:
        cb_min, cb_max = ref_range

    # Layout grid dimensions.
    if layout == "row":
        n_rows, n_cols = 1, n_panels
    elif layout == "column":
        n_rows, n_cols = n_panels, 1
    else:
        n_cols = math.ceil(math.sqrt(n_panels))
        n_rows = math.ceil(n_panels / n_cols)

    disp_sizes: list[tuple[float, float]] = []
    for p in panels:
        ph, pw, _ = p.shape
        disp_h = max(16.0, round(float(p_width) * float(ph) / float(pw), 2))
        disp_sizes.append((float(p_width), disp_h))

    cell_w = float(p_width)
    cell_img_h = max(dh for _, dh in disp_sizes)
    header_h = 22.0 if (resolved_letters is not None or resolved_titles is not None) else 0.0
    cell_total_h = header_h + cell_img_h
    fig_title_h = 28.0 if (title is not None and str(title).strip()) else 0.0

    grid_w = n_cols * cell_w + max(0, n_cols - 1) * float(gap_i)
    grid_h = n_rows * cell_total_h + max(0, n_rows - 1) * float(gap_i)

    cb_right_w = 72.0 if cb_mode == "vertical" else 0.0
    cb_bottom_h = 52.0 if cb_mode == "horizontal" else 0.0

    svg_w = 2.0 * float(margin_i) + grid_w + cb_right_w
    svg_h = 2.0 * float(margin_i) + fig_title_h + grid_h + cb_bottom_h

    esc_font = html.escape(str(font_family), quote=True)
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w:.1f}" height="{svg_h:.1f}" '
        f'viewBox="0 0 {svg_w:.1f} {svg_h:.1f}" role="img">',
    ]

    if cb_mode is not None:
        grad_attrs = (
            'x1="0%" y1="100%" x2="0%" y2="0%"'
            if cb_mode == "vertical"
            else 'x1="0%" y1="0%" x2="100%" y2="0%"'
        )
        n_stops = 16
        stop_elems: list[str] = []
        for s_idx in range(n_stops):
            frac = float(s_idx) / float(n_stops - 1)
            lut_i = int(round(frac * (len(cb_palette) - 1)))
            r_c, g_c, b_c = (int(cb_palette[lut_i, 0]), int(cb_palette[lut_i, 1]), int(cb_palette[lut_i, 2]))
            stop_elems.append(
                f'<stop offset="{frac * 100.0:.2f}%" stop-color="#{r_c:02x}{g_c:02x}{b_c:02x}" />'
            )
        parts.append(
            f'<defs><linearGradient id="figure-colorbar-grad" {grad_attrs}>'
            + "".join(stop_elems)
            + "</linearGradient></defs>"
        )

    parts.append(
        f'<rect class="figure-bg" x="0" y="0" width="{svg_w:.1f}" height="{svg_h:.1f}" fill="{bg_hex}" />'
    )

    if fig_title_h > 0.0 and title is not None:
        esc_title = html.escape(str(title).strip(), quote=True)
        parts.append(
            f'<text class="figure-title" x="{margin_i:.1f}" y="{margin_i + 18.0:.1f}" '
            f'fill="{txt_hex}" font-family="{esc_font}" font-size="16" font-weight="700">'
            f"{esc_title}</text>"
        )

    grid_x0 = float(margin_i)
    grid_y0 = float(margin_i) + fig_title_h

    for idx, panel_rgb in enumerate(panels):
        row, col = divmod(idx, n_cols)
        px0 = grid_x0 + col * (cell_w + float(gap_i))
        py0 = grid_y0 + row * (cell_total_h + float(gap_i))
        img_x = px0
        img_y = py0 + header_h
        disp_w, disp_h = disp_sizes[idx]
        img_y_centered = img_y + 0.5 * (cell_img_h - disp_h)

        parts.append(f'<g class="figure-panel" data-panel-index="{idx}">')

        if header_h > 0.0:
            baseline_y = py0 + header_h - 6.0
            if resolved_letters is not None:
                esc_letter = html.escape(resolved_letters[idx], quote=True)
                parts.append(
                    f'<text class="figure-panel-label" x="{px0:.1f}" y="{baseline_y:.1f}" '
                    f'fill="{txt_hex}" font-family="{esc_font}" font-size="14" font-weight="700">'
                    f"{esc_letter}</text>"
                )
            if resolved_titles is not None:
                esc_ch = html.escape(resolved_titles[idx], quote=True)
                title_x = px0 + (cell_w * 0.5)
                parts.append(
                    f'<text class="figure-panel-title" x="{title_x:.1f}" y="{baseline_y:.1f}" '
                    f'text-anchor="middle" fill="{txt_hex}" font-family="{esc_font}" '
                    f'font-size="12" font-weight="600">{esc_ch}</text>'
                )

        png_b64 = base64.b64encode(_encode_png_bytes(panel_rgb)).decode("ascii")
        parts.append(
            f'<image class="figure-panel-image" x="{img_x:.2f}" y="{img_y_centered:.2f}" '
            f'width="{disp_w:.2f}" height="{disp_h:.2f}" '
            f'href="data:image/png;base64,{png_b64}" '
            'preserveAspectRatio="none" style="image-rendering:pixelated" />'
        )

        if idx == inset_callout_idx:
            parts.append(
                f'<rect class="figure-inset-callout" x="{img_x:.2f}" y="{img_y_centered:.2f}" '
                f'width="{disp_w:.2f}" height="{disp_h:.2f}" fill="none" '
                f'stroke="{inset_hex}" stroke-width="2" />'
            )
        else:
            parts.append(
                f'<rect class="figure-panel-frame" x="{img_x:.2f}" y="{img_y_centered:.2f}" '
                f'width="{disp_w:.2f}" height="{disp_h:.2f}" fill="none" '
                'stroke="#333333" stroke-width="0.75" stroke-opacity="0.35" />'
            )

        if inset_overlay is not None and inset_overlay[0] == idx:
            _, rx, ry, rw, rh, src_w, src_h = inset_overlay
            sx = disp_w / float(src_w)
            sy = disp_h / float(src_h)
            bx = img_x + float(rx) * sx
            by = img_y_centered + float(ry) * sy
            bw = float(rw) * sx
            bh = float(rh) * sy
            parts.append(
                f'<rect class="figure-inset-box" x="{bx:.2f}" y="{by:.2f}" '
                f'width="{bw:.2f}" height="{bh:.2f}" fill="none" '
                f'stroke="{inset_hex}" stroke-width="1.5" stroke-dasharray="4,2" />'
            )

        if sb_target_idx is not None and idx == sb_target_idx:
            sb_svg_w = max(2.0, sb_frac_w * disp_w)
            pad_sb = max(6.0, min(14.0, disp_w * 0.05))
            sb_x = img_x + disp_w - pad_sb - sb_svg_w
            sb_y = img_y_centered + disp_h - pad_sb - sb_h
            sb_cx = sb_x + 0.5 * sb_svg_w
            sb_ty = sb_y - 4.0
            esc_sb = html.escape(sb_text, quote=True)
            parts.append(
                '<g class="figure-scale-bar-group">'
                f'<rect class="figure-scale-bar" x="{sb_x:.2f}" y="{sb_y:.2f}" '
                f'width="{sb_svg_w:.2f}" height="{sb_h:.2f}" fill="{sb_hex}" />'
                f'<text class="figure-scale-bar-label" x="{sb_cx:.2f}" y="{sb_ty:.2f}" '
                f'text-anchor="middle" fill="{sb_hex}" font-family="{esc_font}" '
                f'font-size="11" font-weight="600" paint-order="stroke" '
                f'stroke="#000000" stroke-width="2" stroke-opacity="0.55">{esc_sb}</text>'
                "</g>"
            )

        parts.append("</g>")

    if cb_mode == "vertical":
        cb_x = grid_x0 + grid_w + 16.0
        cb_y = grid_y0 + header_h
        cb_w = 14.0
        cb_h = max(24.0, grid_h - header_h)
        min_lbl = html.escape(_format_stat(cb_min), quote=True)
        max_lbl = html.escape(_format_stat(cb_max), quote=True)
        parts.append('<g class="figure-colorbar" data-orientation="vertical">')
        parts.append(
            f'<rect class="figure-colorbar-bar" x="{cb_x:.2f}" y="{cb_y:.2f}" '
            f'width="{cb_w:.2f}" height="{cb_h:.2f}" fill="url(#figure-colorbar-grad)" '
            f'stroke="{txt_hex}" stroke-width="0.75" />'
        )
        parts.append(
            f'<line class="figure-colorbar-tick" x1="{cb_x + cb_w:.2f}" y1="{cb_y:.2f}" '
            f'x2="{cb_x + cb_w + 4.0:.2f}" y2="{cb_y:.2f}" stroke="{txt_hex}" stroke-width="0.9" />'
        )
        parts.append(
            f'<text class="figure-colorbar-tick-label" x="{cb_x + cb_w + 6.0:.2f}" y="{cb_y + 4.0:.2f}" '
            f'fill="{txt_hex}" font-family="{esc_font}" font-size="10">{max_lbl}</text>'
        )
        parts.append(
            f'<line class="figure-colorbar-tick" x1="{cb_x + cb_w:.2f}" y1="{cb_y + cb_h:.2f}" '
            f'x2="{cb_x + cb_w + 4.0:.2f}" y2="{cb_y + cb_h:.2f}" stroke="{txt_hex}" stroke-width="0.9" />'
        )
        parts.append(
            f'<text class="figure-colorbar-tick-label" x="{cb_x + cb_w + 6.0:.2f}" y="{cb_y + cb_h + 3.0:.2f}" '
            f'fill="{txt_hex}" font-family="{esc_font}" font-size="10">{min_lbl}</text>'
        )
        if colorbar_label:
            esc_cbl = html.escape(str(colorbar_label), quote=True)
            lx = cb_x + cb_w + 44.0
            ly = cb_y + 0.5 * cb_h
            parts.append(
                f'<text class="figure-colorbar-title" x="{lx:.2f}" y="{ly:.2f}" '
                f'text-anchor="middle" fill="{txt_hex}" font-family="{esc_font}" font-size="10" '
                f'transform="rotate(-90 {lx:.2f} {ly:.2f})">{esc_cbl}</text>'
            )
        parts.append("</g>")
    elif cb_mode == "horizontal":
        cb_w = max(48.0, min(grid_w, 240.0))
        cb_x = grid_x0 + 0.5 * (grid_w - cb_w)
        cb_y = grid_y0 + grid_h + 14.0
        cb_h = 12.0
        min_lbl = html.escape(_format_stat(cb_min), quote=True)
        max_lbl = html.escape(_format_stat(cb_max), quote=True)
        parts.append('<g class="figure-colorbar" data-orientation="horizontal">')
        parts.append(
            f'<rect class="figure-colorbar-bar" x="{cb_x:.2f}" y="{cb_y:.2f}" '
            f'width="{cb_w:.2f}" height="{cb_h:.2f}" fill="url(#figure-colorbar-grad)" '
            f'stroke="{txt_hex}" stroke-width="0.75" />'
        )
        parts.append(
            f'<line class="figure-colorbar-tick" x1="{cb_x:.2f}" y1="{cb_y + cb_h:.2f}" '
            f'x2="{cb_x:.2f}" y2="{cb_y + cb_h + 4.0:.2f}" stroke="{txt_hex}" stroke-width="0.9" />'
        )
        parts.append(
            f'<text class="figure-colorbar-tick-label" x="{cb_x:.2f}" y="{cb_y + cb_h + 14.0:.2f}" '
            f'text-anchor="start" fill="{txt_hex}" font-family="{esc_font}" font-size="10">{min_lbl}</text>'
        )
        parts.append(
            f'<line class="figure-colorbar-tick" x1="{cb_x + cb_w:.2f}" y1="{cb_y + cb_h:.2f}" '
            f'x2="{cb_x + cb_w:.2f}" y2="{cb_y + cb_h + 4.0:.2f}" stroke="{txt_hex}" stroke-width="0.9" />'
        )
        parts.append(
            f'<text class="figure-colorbar-tick-label" x="{cb_x + cb_w:.2f}" y="{cb_y + cb_h + 14.0:.2f}" '
            f'text-anchor="end" fill="{txt_hex}" font-family="{esc_font}" font-size="10">{max_lbl}</text>'
        )
        if colorbar_label:
            esc_cbl = html.escape(str(colorbar_label), quote=True)
            parts.append(
                f'<text class="figure-colorbar-title" x="{cb_x + 0.5 * cb_w:.2f}" '
                f'y="{cb_y + cb_h + 28.0:.2f}" text-anchor="middle" fill="{txt_hex}" '
                f'font-family="{esc_font}" font-size="10">{esc_cbl}</text>'
            )
        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts)


def _render_figure_raster(
    imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    *,
    include_merge: bool = True,
    split_grayscale: bool = False,
    layout: str = "row",
    panel_width_px: int | None = None,
    gap_px: int = 8,
    margin_px: int = 8,
    background: str | tuple[int, int, int] = "#ffffff",
    scale_bar_length: float | None = None,
    pixel_size: float | None = None,
    scale_bar_color: str | tuple[int, int, int] = "#ffffff",
    scale_bar_height_px: float = 4.0,
    scale_bar_panel: int = -1,
    inset_roi: Any | None = None,
    inset_panel: int = -1,
    inset_color: str | tuple[int, int, int] = "#ffd166",
    colorbar: bool | str = False,
    colorbar_color: str | tuple[int, int, int] | None = None,
    channels: Sequence[int] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    percentiles: tuple[float, float] | None = None,
    z_projection: str | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
) -> np.ndarray:
    """Render a raster `(H, W, 3)` `uint8` figure for PNG export without external deps."""
    if layout not in _VALID_MONTAGE_LAYOUTS:
        raise ValueError(f"layout must be one of {_VALID_MONTAGE_LAYOUTS}; got {layout!r}")
    gap_i = _validate_int_arg(gap_px, "gap_px")
    if gap_i < 0:
        raise ValueError(f"gap_px must be >= 0; got {gap_px!r}")
    margin_i = _validate_int_arg(margin_px, "margin_px")
    if margin_i < 0:
        raise ValueError(f"margin_px must be >= 0; got {margin_px!r}")
    _, bg_rgb = _parse_color_hex_and_rgb(background)
    _, sb_rgb = _parse_color_hex_and_rgb(scale_bar_color)
    _, inset_rgb = _parse_color_hex_and_rgb(inset_color)
    sb_h = max(1, int(round(_validate_pos_float_arg(scale_bar_height_px, "scale_bar_height_px"))))
    bar_len = (
        _validate_pos_float_arg(scale_bar_length, "scale_bar_length")
        if scale_bar_length is not None
        else None
    )
    px_override = (
        _validate_pos_float_arg(pixel_size, "pixel_size") if pixel_size is not None else None
    )
    cb_mode = _normalize_colorbar_mode(colorbar)

    panels, _, ref_palette, _, src_imp = _prepare_figure_panels(
        imp,
        include_merge=include_merge,
        split_grayscale=split_grayscale,
        channels=channels,
        colors=colors,
        display_ranges=display_ranges,
        percentiles=percentiles,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )
    n_base = len(panels)

    if inset_roi is not None:
        target_idx = _resolve_panel_index(inset_panel, n_base, "inset_panel")
        th, tw, _ = panels[target_idx].shape
        rx, ry, rw, rh = _resolve_inset_rect(inset_roi, tw, th)
        crop = panels[target_idx][ry : ry + rh, rx : rx + rw].copy()
        marked = panels[target_idx].copy()
        box_col = np.asarray(inset_rgb, dtype=np.uint8)
        marked[ry, rx : rx + rw] = box_col
        marked[ry + rh - 1, rx : rx + rw] = box_col
        marked[ry : ry + rh, rx] = box_col
        marked[ry : ry + rh, rx + rw - 1] = box_col
        panels[target_idx] = marked
        panels.append(crop)

    if bar_len is not None:
        sb_idx = (
            _resolve_panel_index(scale_bar_panel, n_base, "scale_bar_panel")
            if scale_bar_panel < 0
            else _resolve_panel_index(scale_bar_panel, len(panels), "scale_bar_panel")
        )
        ph, pw, _ = panels[sb_idx].shape
        if px_override is not None:
            eff_px = px_override
        elif (
            src_imp is not None
            and src_imp.calibration is not None
            and math.isfinite(float(src_imp.calibration.pixel_width))
            and float(src_imp.calibration.pixel_width) > 0.0
        ):
            eff_px = float(src_imp.calibration.pixel_width)
        else:
            eff_px = 1.0
        ratio = bar_len / eff_px
        bar_px = max(1, int(round(ratio)))
        if bar_px > pw:
            raise ValueError(f"Scale bar width ({bar_px} px) exceeds panel width ({pw} px)")
        bar_h = min(sb_h, ph)
        mx = min(max(2, pw // 20), max(0, pw - bar_px))
        my = min(max(2, ph // 20), max(0, ph - bar_h))
        p_copy = panels[sb_idx].copy()
        p_copy[ph - my - bar_h : ph - my, pw - mx - bar_px : pw - mx] = np.asarray(sb_rgb, dtype=np.uint8)
        panels[sb_idx] = p_copy

    target_w = (
        _validate_int_arg(panel_width_px, "panel_width_px")
        if panel_width_px is not None
        else max(p.shape[1] for p in panels)
    )
    if target_w < 1:
        raise ValueError(f"panel_width_px must be >= 1; got {panel_width_px!r}")
    resized = [
        _resize_rgb(p, max(1, int(round(target_w * p.shape[0] / p.shape[1]))), target_w)
        for p in panels
    ]
    cell_h = max(p.shape[0] for p in resized)
    cell_w = target_w
    n_panels = len(resized)
    if layout == "row":
        n_rows, n_cols = 1, n_panels
    elif layout == "column":
        n_rows, n_cols = n_panels, 1
    else:
        n_cols = math.ceil(math.sqrt(n_panels))
        n_rows = math.ceil(n_panels / n_cols)

    grid_w = n_cols * cell_w + max(0, n_cols - 1) * gap_i
    grid_h = n_rows * cell_h + max(0, n_rows - 1) * gap_i
    cb_palette = (
        _palette_from_rgb(_parse_rgb_color(colorbar_color))
        if colorbar_color is not None
        else ref_palette
    )
    cb_w = 18 if cb_mode == "vertical" else 0
    cb_h = 18 if cb_mode == "horizontal" else 0
    cb_gap = 8 if cb_mode is not None else 0

    canvas_w = 2 * margin_i + grid_w + (cb_gap + cb_w if cb_mode == "vertical" else 0)
    canvas_h = 2 * margin_i + grid_h + (cb_gap + cb_h if cb_mode == "horizontal" else 0)
    canvas = np.empty((canvas_h, canvas_w, 3), dtype=np.uint8)
    canvas[:] = np.asarray(bg_rgb, dtype=np.uint8)

    for idx, panel in enumerate(resized):
        row, col = divmod(idx, n_cols)
        y0 = margin_i + row * (cell_h + gap_i) + (cell_h - panel.shape[0]) // 2
        x0 = margin_i + col * (cell_w + gap_i)
        canvas[y0 : y0 + panel.shape[0], x0 : x0 + panel.shape[1]] = panel

    if cb_mode == "vertical":
        cx0 = margin_i + grid_w + cb_gap
        lut_idx = np.linspace(len(cb_palette) - 1, 0, grid_h).round().astype(np.intp)
        strip = cb_palette[lut_idx][:, None, :]
        canvas[margin_i : margin_i + grid_h, cx0 : cx0 + cb_w] = strip
    elif cb_mode == "horizontal":
        cy0 = margin_i + grid_h + cb_gap
        lut_idx = np.linspace(0, len(cb_palette) - 1, grid_w).round().astype(np.intp)
        strip = cb_palette[lut_idx][None, :, :]
        canvas[cy0 : cy0 + cb_h, margin_i : margin_i + grid_w] = strip

    return canvas


def export_figure(
    imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    path: str | os.PathLike[str],
    *,
    format: str | None = None,
    **figure_kwargs: Any,
) -> pathlib.Path:
    """Export a publication-grade figure as vector `.svg` or raster `.png` based on suffix/format."""
    out_path = pathlib.Path(path)
    fmt = (
        str(format).strip().lower().lstrip(".")
        if format is not None
        else out_path.suffix.lower().lstrip(".")
    )
    if fmt not in ("svg", "png"):
        raise ValueError(
            f"Unsupported figure export format {fmt or out_path.suffix!r}; expected 'svg' or 'png'"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "svg":
        svg = build_figure_svg(imp, **figure_kwargs)
        payload = svg if svg.endswith("\n") else svg + "\n"
        out_path.write_bytes(payload.encode("utf-8"))
        return out_path

    # Raster PNG path: forward supported rendering/layout/annotation kwargs.
    png_allowed = {
        "include_merge",
        "split_grayscale",
        "layout",
        "panel_width_px",
        "gap_px",
        "margin_px",
        "background",
        "scale_bar_length",
        "pixel_size",
        "scale_bar_color",
        "scale_bar_height_px",
        "scale_bar_panel",
        "inset_roi",
        "inset_panel",
        "inset_color",
        "colorbar",
        "colorbar_color",
        "channels",
        "colors",
        "display_ranges",
        "percentiles",
        "z_projection",
        "slice_z",
        "frame_t",
    }
    svg_only_ignored = {
        "text_color",
        "font_family",
        "panel_labels",
        "channel_titles",
        "title",
        "scale_bar_unit",
        "inset_zoom",
        "colorbar_label",
        "colorbar_range",
    }
    unknown = set(figure_kwargs) - png_allowed - svg_only_ignored
    if unknown:
        first = sorted(unknown)[0]
        raise TypeError(f"export_figure() got an unexpected keyword argument {first!r}")
    raster_kwargs = {k: v for k, v in figure_kwargs.items() if k in png_allowed}
    rgb = _render_figure_raster(imp, **raster_kwargs)
    return save_png_rgb(rgb, out_path)
