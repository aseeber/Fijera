"""NOT A TRANSCRIPTION — cleanroom Layer-B OME-NGFF v0.4 / v0.5 (.ome.zarr) writer.

Writes 2D planes, 3D stacks, and 5D hyperstacks across 8-bit (`uint8`), 16-bit (`uint16`),
32-bit float (`float32`), and 24-bit RGB (`COLOR_RGB`, stored as 3-channel `CYX` / `TCZYX`
`uint8`) `ImagePlus` instances — including lazy `VirtualImagePlus` stacks — to OME-NGFF
v0.4 (Zarr v2) or OME-NGFF v0.5 (Zarr v3) `.ome.zarr` stores with optional 2x spatial
pyramid levels (`"mean"` or `"max"`), physical/temporal calibration (`axes` and
`coordinateTransformations`), and `omero` channel display metadata.

Pure-Python metadata construction (`build_ome_ngff_metadata`) and pure-Python Zarr v2/v3
chunk encoding (`zlib`/`gzip`/`json`/`pathlib` + NumPy) require zero external `zarr`
dependency while remaining 100% display-free (`PySide6` is never imported). When an
explicit `zarr` module is available for `zarr_format=2`, `save_ome_zarr` remains
compatible with both Zarr v2 and Zarr v3 group/array creation APIs.
"""
from __future__ import annotations

import base64
import gzip
import importlib
import inspect
import itertools
import json
import math
import os
import pathlib
import re
import shutil
import stat
import struct
import tempfile
import zlib
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_uint8 as _unpack_rgb
from pyfiji.ij1 import float_processor
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)

__all__ = [
    "build_ome_ngff_metadata",
    "save_ome_zarr",
    "save_ome_zarr_plate",
]

_CANONICAL_AXIS_ORDER: tuple[str, ...] = ("t", "c", "z", "y", "x")

# Leading "." keeps staging/backup siblings invisible to `batch._is_hidden_or_temp`.
_STAGING_PREFIX = ".tmp_ome_zarr_"
_BACKUP_PREFIX = ".bak_ome_zarr_"

_NGFF_SPACE_UNITS: dict[str, str] = {
    "um": "micrometer",
    "\u03bcm": "micrometer",
    "\u00b5m": "micrometer",
    "micron": "micrometer",
    "microns": "micrometer",
    "micrometer": "micrometer",
    "micrometers": "micrometer",
    "micrometre": "micrometer",
    "micrometres": "micrometer",
    "nm": "nanometer",
    "nanometer": "nanometer",
    "nanometers": "nanometer",
    "nanometre": "nanometer",
    "nanometres": "nanometer",
    "mm": "millimeter",
    "millimeter": "millimeter",
    "millimeters": "millimeter",
    "millimetre": "millimeter",
    "millimetres": "millimeter",
    "cm": "centimeter",
    "centimeter": "centimeter",
    "centimeters": "centimeter",
    "centimetre": "centimeter",
    "centimetres": "centimeter",
    "m": "meter",
    "meter": "meter",
    "meters": "meter",
    "metre": "meter",
    "metres": "meter",
    "pm": "picometer",
    "picometer": "picometer",
    "picometers": "picometer",
    "picometre": "picometer",
    "picometres": "picometer",
    "km": "kilometer",
    "kilometer": "kilometer",
    "kilometers": "kilometer",
    "kilometre": "kilometer",
    "kilometres": "kilometer",
    "\u00c5": "angstrom",
    "\u212b": "angstrom",
    "a": "angstrom",
    "angstrom": "angstrom",
    "angstroms": "angstrom",
    "in": "inch",
    "inch": "inch",
    "inches": "inch",
    "pixel": "pixel",
    "pixels": "pixel",
    "px": "pixel",
}

_NGFF_TIME_UNITS: dict[str, str] = {
    "s": "second",
    "sec": "second",
    "secs": "second",
    "second": "second",
    "seconds": "second",
    "ms": "millisecond",
    "msec": "millisecond",
    "msecs": "millisecond",
    "millisecond": "millisecond",
    "milliseconds": "millisecond",
    "us": "microsecond",
    "usec": "microsecond",
    "usecs": "microsecond",
    "\u00b5s": "microsecond",
    "\u03bcs": "microsecond",
    "microsecond": "microsecond",
    "microseconds": "microsecond",
    "ns": "nanosecond",
    "nsec": "nanosecond",
    "nsecs": "nanosecond",
    "nanosecond": "nanosecond",
    "nanoseconds": "nanosecond",
    "min": "minute",
    "mins": "minute",
    "minute": "minute",
    "minutes": "minute",
    "h": "hour",
    "hr": "hour",
    "hrs": "hour",
    "hour": "hour",
    "hours": "hour",
    "d": "day",
    "day": "day",
    "days": "day",
}

_DEFAULT_CHANNEL_HEX: tuple[str, ...] = (
    "FF0000",
    "00FF00",
    "0000FF",
    "FFFFFF",
    "00FFFF",
    "FF00FF",
    "FFFF00",
    "FFFFFF",
)

_RGB_CHANNEL_HEX: tuple[str, str, str] = ("FF0000", "00FF00", "0000FF")
_RGB_CHANNEL_NAMES: tuple[str, str, str] = ("Red", "Green", "Blue")


def _missing_zarr_error() -> ImportError:
    return ImportError(
        "Writing OME-NGFF (.ome.zarr / .zarr) stores requires the optional `zarr` "
        "package, which is not installed. Install all optional microscope format "
        "support with:\n"
        '    pip install "fijera[formats]"\n'
        "Or install just zarr with:\n"
        "    pip install zarr"
    )


def _normalize_ngff_space_unit(unit: str | None) -> str:
    if not unit or not isinstance(unit, str):
        return "pixel"
    trimmed = unit.strip()
    if not trimmed:
        return "pixel"
    return _NGFF_SPACE_UNITS.get(trimmed.lower(), _NGFF_SPACE_UNITS.get(trimmed, trimmed))


def _normalize_ngff_time_unit(unit: str | None) -> str:
    if not unit or not isinstance(unit, str):
        return "second"
    trimmed = unit.strip()
    if not trimmed:
        return "second"
    return _NGFF_TIME_UNITS.get(trimmed.lower(), _NGFF_TIME_UNITS.get(trimmed, trimmed))


def _target_dtype_for_image_type(image_type: int, fallback_dtype: np.dtype) -> np.dtype:
    if image_type in (GRAY8, COLOR_256, COLOR_RGB):
        return np.dtype(np.uint8)
    if image_type == GRAY16:
        return np.dtype(np.uint16)
    if image_type == GRAY32:
        return np.dtype(np.float32)
    return np.dtype(fallback_dtype)


def _resolve_axes(imp: ImagePlus) -> tuple[list[str], tuple[int, ...]]:
    """Return canonical OME-NGFF v0.4 axis names and output shape for `imp`."""
    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c_raw = max(1, int(imp.n_channels))
    is_rgb = imp.image_type == COLOR_RGB
    n_c = n_c_raw * 3 if is_rgb else n_c_raw
    h = max(1, int(imp.height))
    w = max(1, int(imp.width))

    axis_sizes: dict[str, int] = {"t": n_t, "c": n_c, "z": n_z, "y": h, "x": w}
    # A single optical section may still have a meaningful Z coordinate.
    keep_z = imp.calibration is not None and imp.calibration.z_origin != 0.0
    axes = [
        ax for ax in _CANONICAL_AXIS_ORDER
        if ax in ("y", "x") or axis_sizes[ax] > 1 or (ax == "z" and keep_z)
    ]
    shape = tuple(axis_sizes[ax] for ax in axes)
    return axes, shape


def _resolve_channel_labels(
    imp: ImagePlus,
    channel_names: Iterable[str | None] | None,
) -> list[str]:
    """Resolve per-channel labels matching the OME-NGFF output channel count."""
    n_c_raw = max(1, int(imp.n_channels))
    is_rgb = imp.image_type == COLOR_RGB
    out_count = n_c_raw * 3 if is_rgb else n_c_raw

    def _expand_rgb(names: list[str]) -> list[str]:
        if len(names) == out_count:
            return names
        if is_rgb and len(names) == n_c_raw:
            if n_c_raw == 1 and names[0] in ("Channel 1", "C1"):
                return list(_RGB_CHANNEL_NAMES)
            expanded: list[str] = []
            for base in names:
                expanded.extend([f"{base} (R)", f"{base} (G)", f"{base} (B)"])
            return expanded
        return names

    if channel_names is not None:
        raw_list = list(channel_names)
        if raw_list:
            if is_rgb:
                valid_counts = (out_count,) if n_c_raw > 1 else (1, 3)
                if len(raw_list) not in valid_counts:
                    raise ValueError(
                        f"channel_names has {len(raw_list)} entries, expected "
                        f"{' or '.join(str(v) for v in valid_counts)} to match RGB channels"
                    )
            elif len(raw_list) != out_count:
                raise ValueError(
                    f"channel_names has {len(raw_list)} entries, expected {out_count} "
                    "to match image channels"
                )
            cleaned = [
                name.strip() if isinstance(name, str) and name.strip() else f"Channel {i + 1}"
                for i, name in enumerate(raw_list)
            ]
            return _expand_rgb(cleaned)

    prop = imp.get_prop("OME.ChannelNames")
    if not prop:
        prop = imp.get_property("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if (is_rgb and len(parts) in (n_c_raw, out_count)) or (not is_rgb and len(parts) == out_count):
            if any(parts):
                cleaned = [p if p else f"Channel {i + 1}" for i, p in enumerate(parts)]
                return _expand_rgb(cleaned)

    labels = imp.slice_labels
    if (
        n_c_raw > 1
        and labels is not None
        and len(labels) >= n_c_raw
        and all(isinstance(lbl, str) and lbl.strip() for lbl in labels[:n_c_raw])
    ):
        first_cycle = [str(lbl).strip() for lbl in labels[:n_c_raw]]
        n_total = imp.stack_size()
        if len(labels) == n_total and (
            n_total == n_c_raw
            or all(
                isinstance(labels[i], str) and labels[i].strip() == first_cycle[i % n_c_raw]
                for i in range(n_total)
            )
        ):
            return _expand_rgb(first_cycle)

    if is_rgb:
        if n_c_raw == 1:
            return list(_RGB_CHANNEL_NAMES)
        names: list[str] = []
        for idx in range(n_c_raw):
            names.extend([f"C{idx + 1} (R)", f"C{idx + 1} (G)", f"C{idx + 1} (B)"])
        return names

    return [f"Channel {i + 1}" for i in range(out_count)]


def _lut_to_hex_color(lut: Any, channel_idx: int, n_channels: int) -> tuple[str, bool]:
    """Extract `(hex_rrggbb, inverted)` from an ImageJ `Lut`, or fall back to defaults."""
    if lut is None or not hasattr(lut, "palette"):
        default_hex = "FFFFFF" if n_channels == 1 else _DEFAULT_CHANNEL_HEX[channel_idx % len(_DEFAULT_CHANNEL_HEX)]
        return default_hex, False

    pal = np.asarray(lut.palette, dtype=np.uint8)
    inverted = bool(lut.is_inverted()) if hasattr(lut, "is_inverted") else False
    if pal.ndim == 2 and pal.shape[0] >= 1 and pal.shape[1] >= 3:
        top = pal[-1, :3]
        bottom = pal[0, :3]
        if int(top.sum()) > 0:
            rgb = top
        elif int(bottom.sum()) > 0:
            rgb = bottom
        else:
            sums = pal[:, :3].astype(np.int32).sum(axis=1)
            max_idx = int(np.argmax(sums))
            rgb = pal[max_idx, :3] if int(sums[max_idx]) > 0 else np.array([255, 255, 255], dtype=np.uint8)
        return f"{int(rgb[0]):02X}{int(rgb[1]):02X}{int(rgb[2]):02X}", inverted

    default_hex = "FFFFFF" if n_channels == 1 else _DEFAULT_CHANNEL_HEX[channel_idx % len(_DEFAULT_CHANNEL_HEX)]
    return default_hex, inverted


def _finite_pair(lo: float, hi: float, fallback_lo: float = 0.0, fallback_hi: float = 1.0) -> tuple[float, float]:
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return fallback_lo, fallback_hi
    if lo > hi:
        return hi, lo
    return float(lo), float(hi)


def _channel_window(imp: ImagePlus, raw_c: int, lut: Any) -> dict[str, float]:
    """Build OME-NGFF `omero.channels[i].window` (`min`, `max`, `start`, `end`)."""
    image_type = imp.image_type
    if image_type == COLOR_RGB:
        return {"min": 0.0, "max": 255.0, "start": 0.0, "end": 255.0}

    has_explicit_lut_range = (
        lut is not None
        and getattr(lut, "is_set", False)
        and not (
            float(lut.min) == 0.0
            and float(lut.max) == 0.0
            and image_type in (GRAY16, GRAY32)
        )
    )

    if has_explicit_lut_range:
        start, end = float(lut.min), float(lut.max)
    elif image_type in (GRAY8, COLOR_256):
        start, end = 0.0, 255.0
    elif raw_c == 0 or not getattr(imp, "composite", False):
        lo, hi = imp.display_range()
        start, end = float(lo), float(hi)
    else:
        plane = np.asarray(imp.planes.plane(0, 0, raw_c))
        if image_type == GRAY32:
            lo, hi = float_processor.find_min_and_max(plane)
            start, end = float(lo), float(hi)
        else:
            start, end = float(plane.min()), float(plane.max())

    if image_type in (GRAY8, COLOR_256):
        start, end = _finite_pair(start, end, 0.0, 255.0)
        w_min = min(0.0, start)
        w_max = max(255.0, end)
    elif image_type == GRAY16:
        start, end = _finite_pair(start, end, 0.0, 65535.0)
        w_min = min(0.0, start)
        w_max = max(65535.0, end)
    else:
        start, end = _finite_pair(start, end, 0.0, 1.0)
        w_min, w_max = start, end

    return {
        "min": float(w_min),
        "max": float(w_max),
        "start": float(start),
        "end": float(end),
    }


def _channel_active_flag(imp: ImagePlus, raw_c: int) -> bool:
    if imp.image_type == COLOR_RGB:
        return True
    if getattr(imp, "composite", False):
        active = getattr(imp, "active_channels", None)
        if active is not None and raw_c < len(active):
            return bool(active[raw_c])
        display_mode = getattr(imp, "display_mode", 1)
        return True if (raw_c == 0 or display_mode == 1) else False
    return True


def _pyramid_level_shapes(height: int, width: int, levels: int) -> list[tuple[int, int, int]]:
    """Return `[(level_index, h_k, w_k), ...]` stopping cleanly before spatial size < 1."""
    out: list[tuple[int, int, int]] = []
    cur_h = max(1, int(height))
    cur_w = max(1, int(width))
    for lvl in range(levels):
        out.append((lvl, cur_h, cur_w))
        if cur_h < 2 or cur_w < 2:
            break
        cur_h //= 2
        cur_w //= 2
    return out


def build_ome_ngff_metadata(
    imp: ImagePlus,
    *,
    levels: int = 1,
    channel_names: Sequence[str] | None = None,
    zarr_format: int = 2,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build pure-Python OME-NGFF v0.4/v0.5 `(multiscale_dict, omero_dict)` metadata for `imp`.

    Requires zero `zarr` dependency so callers and tests can inspect or validate OME-NGFF
    `multiscales[0]` and `omero` metadata directly without installing `zarr`.
    """
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")
    if isinstance(levels, (bool, np.bool_)) or not isinstance(levels, (int, np.integer)):
        raise ValueError(f"levels must be an integer >= 1; got {levels!r}")
    levels_int = int(levels)
    if levels_int < 1:
        raise ValueError(f"levels must be >= 1; got {levels!r}")
    zarr_fmt = _validate_zarr_format(zarr_format)
    ome_version = "0.4" if zarr_fmt == 2 else "0.5"

    title = (imp.title or "Untitled").strip() or "Untitled"
    axes_names, _ = _resolve_axes(imp)

    cal = imp.calibration
    if cal is None:
        pw, ph, pd, fi = 1.0, 1.0, 1.0, 1.0
        x_unit = y_unit = z_unit = "pixel"
        t_unit = "second"
    else:
        raw_pw = float(cal.pixel_width)
        raw_ph = float(cal.pixel_height)
        raw_pd = float(cal.pixel_depth)
        raw_fi = float(cal.frame_interval)
        pw = raw_pw if (math.isfinite(raw_pw) and raw_pw > 0.0) else 1.0
        ph = raw_ph if (math.isfinite(raw_ph) and raw_ph > 0.0) else 1.0
        pd = raw_pd if (math.isfinite(raw_pd) and raw_pd > 0.0) else 1.0
        fi = raw_fi if (math.isfinite(raw_fi) and raw_fi > 0.0) else 1.0
        x_unit = _normalize_ngff_space_unit(cal.unit)
        y_unit = _normalize_ngff_space_unit(cal.y_unit if cal.y_unit else cal.unit)
        z_unit = _normalize_ngff_space_unit(cal.z_unit if cal.z_unit else cal.unit)
        t_unit = _normalize_ngff_time_unit(cal.time_unit)

    axis_entries: list[dict[str, str]] = []
    for ax in axes_names:
        if ax == "t":
            axis_entries.append({"name": "t", "type": "time", "unit": t_unit})
        elif ax == "c":
            axis_entries.append({"name": "c", "type": "channel"})
        elif ax == "z":
            axis_entries.append({"name": "z", "type": "space", "unit": z_unit})
        elif ax == "y":
            axis_entries.append({"name": "y", "type": "space", "unit": y_unit})
        elif ax == "x":
            axis_entries.append({"name": "x", "type": "space", "unit": x_unit})

    # NGFF applies translation after scale, in physical units. All resolutions
    # share the same physical origin, even as XY pixel sizes double.
    offsets = {} if cal is None else {
        "x": -float(cal.x_origin) * pw,
        "y": -float(cal.y_origin) * ph,
        "z": -float(cal.z_origin) * pd,
    }
    translation = [offsets.get(ax, 0.0) for ax in axes_names]
    if not all(math.isfinite(v) for v in translation):
        raise ValueError("OME-Zarr spatial translation must be finite")
    level_specs = _pyramid_level_shapes(imp.height, imp.width, levels_int)
    datasets: list[dict[str, Any]] = []
    for lvl, _, _ in level_specs:
        factor = float(1 << lvl)
        scale_by_axis = {
            "t": fi,
            "c": 1.0,
            "z": pd,
            "y": ph * factor,
            "x": pw * factor,
        }
        transforms: list[dict[str, Any]] = [
            {"type": "scale", "scale": [scale_by_axis[ax] for ax in axes_names]}
        ]
        if any(translation):
            transforms.append({"type": "translation", "translation": translation.copy()})
        datasets.append({"path": str(lvl), "coordinateTransformations": transforms})

    multiscale_dict: dict[str, Any] = {
        "version": ome_version,
        "name": title,
        "axes": axis_entries,
        "datasets": datasets,
    }

    labels = _resolve_channel_labels(imp, channel_names)
    is_rgb = imp.image_type == COLOR_RGB
    n_c_raw = max(1, int(imp.n_channels))
    luts = getattr(imp, "luts", None) or []

    channels_meta: list[dict[str, Any]] = []
    for out_c, label in enumerate(labels):
        raw_c = out_c // 3 if is_rgb else out_c
        lut = luts[raw_c] if raw_c < len(luts) else None
        if is_rgb:
            color_hex = _RGB_CHANNEL_HEX[out_c % 3]
            inverted = False
        else:
            color_hex, inverted = _lut_to_hex_color(lut, raw_c, n_c_raw)

        channels_meta.append(
            {
                "active": _channel_active_flag(imp, raw_c),
                "coefficient": 1,
                "color": color_hex,
                "family": "linear",
                "inverted": inverted,
                "label": label,
                "window": _channel_window(imp, raw_c, lut),
            }
        )

    omero_dict: dict[str, Any] = {
        "name": title,
        "version": ome_version,
        "channels": channels_meta,
    }
    return multiscale_dict, omero_dict


def _validate_zarr_format(zarr_format: int) -> int:
    if isinstance(zarr_format, (bool, np.bool_)) or not isinstance(zarr_format, (int, np.integer)):
        raise ValueError(f"zarr_format must be 2 or 3; got {zarr_format!r}")
    fmt = int(zarr_format)
    if fmt not in (2, 3):
        raise ValueError(f"zarr_format must be 2 or 3; got {zarr_format!r}")
    return fmt


def _validate_downsample_mode(downsample_mode: str) -> str:
    if not isinstance(downsample_mode, str):
        raise ValueError(
            f"downsample_mode must be 'mean' or 'max'; got {downsample_mode!r}"
        )
    mode = downsample_mode.strip().lower()
    if mode not in ("mean", "max"):
        raise ValueError(
            f"downsample_mode must be 'mean' or 'max'; got {downsample_mode!r}"
        )
    return mode


def _downsample_2x_plane(plane: np.ndarray, downsample_mode: str = "mean") -> np.ndarray:
    """Deterministic 2x spatial (Y, X) downsample (`'mean'` or `'max'`) preserving `plane.dtype`."""
    h, w = plane.shape
    h2 = h // 2
    w2 = w // 2
    cropped = plane[: h2 * 2, : w2 * 2]
    blocks = cropped.reshape(h2, 2, w2, 2)
    if downsample_mode == "max":
        return np.ascontiguousarray(blocks.max(axis=(1, 3)).astype(plane.dtype, copy=False))
    mean = blocks.mean(axis=(1, 3), dtype=np.float64)
    if np.issubdtype(plane.dtype, np.floating):
        return np.ascontiguousarray(mean.astype(plane.dtype))
    info = np.iinfo(plane.dtype)
    rounded = np.rint(mean)
    return np.ascontiguousarray(np.clip(rounded, info.min, info.max).astype(plane.dtype))


def _downsample_2x_array(arr: np.ndarray, downsample_mode: str = "mean") -> np.ndarray:
    """Deterministic 2x spatial (Y, X) downsample (`'mean'` or `'max'`) over trailing `(..., H, W)`."""
    h, w = arr.shape[-2], arr.shape[-1]
    h2 = h // 2
    w2 = w // 2
    cropped = arr[..., : h2 * 2, : w2 * 2]
    blocks = cropped.reshape(*cropped.shape[:-2], h2, 2, w2, 2)
    if downsample_mode == "max":
        return np.ascontiguousarray(blocks.max(axis=(-3, -1)).astype(arr.dtype, copy=False))
    mean = blocks.mean(axis=(-3, -1), dtype=np.float64)
    if np.issubdtype(arr.dtype, np.floating):
        return np.ascontiguousarray(mean.astype(arr.dtype))
    info = np.iinfo(arr.dtype)
    rounded = np.rint(mean)
    return np.ascontiguousarray(np.clip(rounded, info.min, info.max).astype(arr.dtype))


def _accepted_kwargs(fn: Any, candidates: dict[str, Any]) -> dict[str, Any]:
    """Filter `candidates` to kwargs accepted by `fn` (handling Zarr v2/v3 & mocks)."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return dict(candidates)
    params = sig.parameters
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return dict(candidates)
    return {k: v for k, v in candidates.items() if k in params}


def _zarr_supports_v3(zarr_mod: Any) -> bool:
    if getattr(zarr_mod, "supports_v3", False):
        return True
    ver = str(getattr(zarr_mod, "__version__", "")).strip()
    if not ver:
        return False
    major_str = ver.split(".", 1)[0]
    digits = "".join(ch for ch in major_str if ch.isdigit())
    return bool(digits) and int(digits) >= 3


def _open_zarr_group(
    zarr_mod: Any,
    out_path: pathlib.Path,
    *,
    overwrite: bool,
    zarr_format: int = 2,
) -> Any:
    """Open or create a Zarr group across Zarr v2 and Zarr v3 APIs."""
    open_fn = getattr(zarr_mod, "open_group", None)
    if open_fn is None:
        open_fn = zarr_mod.open
    mode = "w" if overwrite else "w-"
    candidates: dict[str, Any] = {"mode": mode}

    # Pass explicit zarr_format when the backend accepts it (e.g. Zarr v3 supports both 2 and 3).
    try:
        sig = inspect.signature(open_fn)
        has_zarr_format = "zarr_format" in sig.parameters
    except (TypeError, ValueError):
        has_zarr_format = False

    if has_zarr_format:
        try:
            return open_fn(str(out_path), mode=mode, zarr_format=zarr_format)
        except TypeError:
            pass
    kwargs = _accepted_kwargs(open_fn, candidates)
    return open_fn(str(out_path), **kwargs)


def _create_zarr_array(
    group: Any,
    name: str,
    *,
    data: np.ndarray | None = None,
    shape: tuple[int, ...] | None = None,
    dtype: np.dtype | None = None,
    chunks: tuple[int, ...] | None = None,
    shards: tuple[int, ...] | None = None,
    overwrite: bool = True,
    dimension_names: Sequence[str] | None = None,
) -> Any:
    """Create a Zarr array using v3 `create_array` or v2 `create_dataset`.

    `dimension_names` (OME-NGFF v0.5 axis names) is forwarded only to backends whose creator
    accepts it, so external backends without it ignore it gracefully.
    """
    creator = getattr(group, "create_array", None)
    if creator is None:
        creator = getattr(group, "create_dataset", None)
    if creator is None:
        if data is not None:
            group[name] = data
            return group[name]
        raise AttributeError("Zarr group exposes neither `create_array` nor `create_dataset`")

    candidates: dict[str, Any] = {}
    if data is not None:
        candidates["data"] = data
    else:
        candidates["shape"] = shape
        candidates["dtype"] = dtype
    if chunks is not None:
        candidates["chunks"] = chunks
    if shards is not None:
        candidates["shards"] = shards
    if overwrite:
        candidates["overwrite"] = True
    if dimension_names is not None:
        candidates["dimension_names"] = list(dimension_names)

    kwargs = _accepted_kwargs(creator, candidates)
    return creator(name, **kwargs)


def _clamp_chunks(chunks: tuple[int, ...] | None, shape: tuple[int, ...]) -> tuple[int, ...] | None:
    if chunks is None:
        return None
    if len(chunks) != len(shape):
        raise ValueError(
            f"chunks has {len(chunks)} dimensions, expected {len(shape)} to match axes shape {shape}"
        )
    clamped: list[int] = []
    for c, s in zip(chunks, shape, strict=False):
        if isinstance(c, (bool, np.bool_)) or not isinstance(c, (int, np.integer)):
            raise ValueError(f"chunk sizes must be positive integers; got {chunks!r}")
        ci = int(c)
        if ci < 1:
            raise ValueError(f"chunk sizes must be >= 1; got {chunks!r}")
        clamped.append(min(ci, int(s)))
    return tuple(clamped)


def _validate_shards(
    shards: tuple[int, ...] | None,
    chunks: tuple[int, ...] | None,
    shape: tuple[int, ...],
    zarr_fmt: int,
) -> tuple[int, ...] | None:
    """Validate `shards` for Zarr v3 (`sharding_indexed`) against `shape` and inner `chunks`."""
    if shards is None:
        return None
    if zarr_fmt != 3:
        raise ValueError(f"shards requires zarr_format=3 (OME-NGFF v0.5); got zarr_format={zarr_fmt}")
    if len(shards) != len(shape):
        raise ValueError(
            f"shards has {len(shards)} dimensions, expected {len(shape)} to match axes shape {shape}"
        )
    validated: list[int] = []
    for raw_s in shards:
        s_any: Any = raw_s
        if isinstance(s_any, (bool, np.bool_)) or not isinstance(s_any, (int, np.integer)) or int(s_any) < 1:
            raise ValueError(f"shard sizes must be integers >= 1; got {shards!r}")
        validated.append(int(s_any))
    if chunks is not None:
        clamped_c = _clamp_chunks(chunks, shape)
        assert clamped_c is not None
        for s_dim, c_dim in zip(validated, clamped_c, strict=True):
            if s_dim % c_dim != 0:
                raise ValueError(
                    f"shards {tuple(validated)} must be integer multiples of inner chunks {clamped_c}"
                )
    return tuple(validated)


def _resolve_level_chunks_and_shards(
    base_chunks: tuple[int, ...] | None,
    base_shards: tuple[int, ...] | None,
    lvl_shape: tuple[int, ...],
    axes_names: list[str],
) -> tuple[tuple[int, ...], tuple[int, ...] | None]:
    """Resolve valid `(lvl_chunks, lvl_shards)` for a pyramid level where `lvl_shards % lvl_chunks == 0`."""
    if base_chunks is not None:
        lvl_chunks = _clamp_chunks(base_chunks, lvl_shape)
        assert lvl_chunks is not None
    else:
        default_c = _default_chunks(lvl_shape, axes_names)
        if base_shards is not None:
            lvl_chunks = tuple(
                min(dc, bs) if (bs % min(dc, bs) == 0) else min(bs, ds)
                for dc, bs, ds in zip(default_c, base_shards, lvl_shape, strict=True)
            )
        else:
            lvl_chunks = default_c

    if base_shards is None:
        return lvl_chunks, None

    lvl_shards: list[int] = []
    for s_req, c_lvl, d_lvl in zip(base_shards, lvl_chunks, lvl_shape, strict=True):
        max_chunks_needed = max(1, math.ceil(d_lvl / c_lvl))
        ratio = max(1, s_req // c_lvl)
        lvl_shards.append(c_lvl * max(1, min(ratio, max_chunks_needed)))
    return lvl_chunks, tuple(lvl_shards)


def _plane_slice_index(
    axes_names: list[str],
    t: int,
    c: int,
    z: int,
) -> tuple[Any, ...]:
    idx: list[Any] = []
    for ax in axes_names:
        if ax == "t":
            idx.append(t)
        elif ax == "c":
            idx.append(c)
        elif ax == "z":
            idx.append(z)
        else:
            idx.append(slice(None))
    return tuple(idx)


def _slab_slice_index(
    axes_names: list[str],
    t: int,
    c: int,
    z0: int,
    z1: int,
) -> tuple[Any, ...]:
    idx: list[Any] = []
    for ax in axes_names:
        if ax == "t":
            idx.append(t)
        elif ax == "c":
            idx.append(c)
        elif ax == "z":
            idx.append(slice(z0, z1))
        else:
            idx.append(slice(None))
    return tuple(idx)


def _prepare_eager_level0(imp: ImagePlus, axes_names: list[str]) -> np.ndarray:
    """Prepare the level-0 array in canonical OME-NGFF `axes_names` order from `ArrayPlanes`."""
    planes = imp.planes
    assert isinstance(planes, ArrayPlanes)
    arr5d = planes.array
    expected = (imp.n_frames, imp.n_slices, imp.n_channels, imp.height, imp.width)
    if arr5d.shape != expected:
        arr5d = np.ascontiguousarray(arr5d.reshape(expected))

    is_rgb = imp.image_type == COLOR_RGB
    if is_rgb:
        # (nT, nZ, nC, H, W) uint32 -> (nT, nZ, nC, H, W, 3) uint8
        rgb6d = _unpack_rgb(arr5d)
        # Reorder to (nT, nC, 3, nZ, H, W) then merge (nC, 3) -> (nT, nC*3, nZ, H, W)
        n_t, n_z, n_c, h, w, _ = rgb6d.shape
        tczyx = np.transpose(rgb6d, (0, 2, 5, 1, 3, 4)).reshape(n_t, n_c * 3, n_z, h, w)
    else:
        target_dtype = _target_dtype_for_image_type(imp.image_type, arr5d.dtype)
        if arr5d.dtype != target_dtype:
            arr5d = np.asarray(arr5d, dtype=target_dtype)
        # (T, Z, C, Y, X) -> (T, C, Z, Y, X)
        tczyx = np.transpose(arr5d, (0, 2, 1, 3, 4))

    slicer = tuple(
        slice(None) if ax in axes_names else 0
        for ax in _CANONICAL_AXIS_ORDER
    )
    return np.ascontiguousarray(tczyx[slicer])


def _write_virtual_levels(
    root: Any,
    imp: ImagePlus,
    axes_names: list[str],
    base_shape: tuple[int, ...],
    level_specs: list[tuple[int, int, int]],
    chunks: tuple[int, ...] | None,
    overwrite: bool,
    downsample_mode: str = "mean",
    dimension_names: Sequence[str] | None = None,
    shards: tuple[int, ...] | None = None,
) -> None:
    """Stream `VirtualImagePlus` (or non-ArrayPlanes) across all pyramid levels with Z-chunk buffering."""
    planes = imp.planes
    is_rgb = imp.image_type == COLOR_RGB
    source_dtype = getattr(planes, "dtype", None)
    if source_dtype is None:
        # Only a source without a declared dtype costs an extra plane read.
        source_dtype = np.asarray(planes.plane(0, 0, 0)).dtype
    target_dtype = _target_dtype_for_image_type(imp.image_type, np.dtype(source_dtype))

    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c_raw = max(1, int(imp.n_channels))
    n_out_c = n_c_raw * 3 if is_rgb else n_c_raw

    level_arrays: list[Any] = []
    lvl0_unit_shape: tuple[int, ...] | None = None
    supports_streaming = True
    try:
        for lvl, h_k, w_k in level_specs:
            lvl_shape = tuple(
                h_k if ax == "y" else (w_k if ax == "x" else dim)
                for ax, dim in zip(axes_names, base_shape, strict=False)
            )
            lvl_chunks, lvl_shards = _resolve_level_chunks_and_shards(
                chunks, shards, lvl_shape, axes_names
            )
            ds = _create_zarr_array(
                root,
                str(lvl),
                shape=lvl_shape,
                dtype=target_dtype,
                chunks=(
                    lvl_chunks
                    if (isinstance(root, _PureZarrGroup) or shards is not None or chunks is not None)
                    else None
                ),
                shards=lvl_shards,
                overwrite=overwrite,
                dimension_names=dimension_names,
            )
            if lvl == 0:
                lvl0_unit_shape = lvl_shards if lvl_shards is not None else lvl_chunks
            level_arrays.append(ds)
    except (AttributeError, TypeError):
        # Strictly an unsupported-API signal (no `create_array`/`create_dataset`, or a creator
        # that rejects the arguments). Real I/O, value and runtime errors must propagate rather
        # than silently materializing the whole volume in RAM.
        supports_streaming = False

    if not supports_streaming:
        # Fallback for minimal mock backends that only implement `create_dataset(name, data=arr)`.
        full_lvl0 = np.empty(base_shape, dtype=target_dtype)
        for t in range(n_t):
            for z in range(n_z):
                for c in range(n_c_raw):
                    raw_plane = np.asarray(planes.plane(t, z, c))
                    if is_rgb:
                        unpacked = _unpack_rgb(raw_plane)
                        for sub in range(3):
                            full_lvl0[_plane_slice_index(axes_names, t, c * 3 + sub, z)] = unpacked[..., sub]
                    else:
                        coerced = np.asarray(raw_plane, dtype=target_dtype)
                        full_lvl0[_plane_slice_index(axes_names, t, c, z)] = coerced
        cur = full_lvl0
        for lvl, _, _ in level_specs:
            lvl_chunks_fb = _clamp_chunks(chunks, cur.shape)
            _create_zarr_array(
                root,
                str(lvl),
                data=cur,
                chunks=lvl_chunks_fb,
                overwrite=overwrite,
                dimension_names=dimension_names,
            )
            if lvl + 1 < len(level_specs):
                cur = _downsample_2x_array(cur, downsample_mode)
        return

    # Buffer Z-slabs matching the Z chunk/shard extent so multi-slice Z chunks are written ONCE
    # instead of undergoing repeated read-decompress-modify-recompress cycles per slice.
    buf_z = 1
    if "z" in axes_names and n_z > 1 and lvl0_unit_shape is not None:
        z_ax = axes_names.index("z")
        buf_z = max(1, min(n_z, int(lvl0_unit_shape[z_ax])))

    if buf_z > 1:
        for t in range(n_t):
            for z0 in range(0, n_z, buf_z):
                z1 = min(n_z, z0 + buf_z)
                slab_z = z1 - z0
                slabs: list[list[np.ndarray]] = [
                    [
                        np.empty((slab_z, h_k, w_k), dtype=target_dtype)
                        for _, h_k, w_k in level_specs
                    ]
                    for _ in range(n_out_c)
                ]
                for dz, z in enumerate(range(z0, z1)):
                    for c in range(n_c_raw):
                        raw_plane = np.asarray(planes.plane(t, z, c))
                        if is_rgb:
                            unpacked = _unpack_rgb(raw_plane)
                            sub_planes = [
                                (c * 3 + sub, np.ascontiguousarray(unpacked[..., sub]))
                                for sub in range(3)
                            ]
                        else:
                            sub_planes = [(c, np.ascontiguousarray(raw_plane, dtype=target_dtype))]
                        for out_c, plane_2d in sub_planes:
                            cur_plane = plane_2d
                            for idx_lvl, _ in enumerate(level_specs):
                                slabs[out_c][idx_lvl][dz] = cur_plane
                                if idx_lvl + 1 < len(level_specs):
                                    cur_plane = _downsample_2x_plane(cur_plane, downsample_mode)
                for out_c in range(n_out_c):
                    for idx_lvl, _ in enumerate(level_specs):
                        level_arrays[idx_lvl][
                            _slab_slice_index(axes_names, t, out_c, z0, z1)
                        ] = slabs[out_c][idx_lvl]
        return

    for t in range(n_t):
        for z in range(n_z):
            for c in range(n_c_raw):
                raw_plane = np.asarray(planes.plane(t, z, c))
                if is_rgb:
                    unpacked = _unpack_rgb(raw_plane)
                    sub_planes = [(c * 3 + sub, np.ascontiguousarray(unpacked[..., sub])) for sub in range(3)]
                else:
                    sub_planes = [(c, np.ascontiguousarray(raw_plane, dtype=target_dtype))]

                for out_c, plane_2d in sub_planes:
                    cur_plane = plane_2d
                    for idx_lvl, _ in enumerate(level_specs):
                        level_arrays[idx_lvl][_plane_slice_index(axes_names, t, out_c, z)] = cur_plane
                        if idx_lvl + 1 < len(level_specs):
                            cur_plane = _downsample_2x_plane(cur_plane, downsample_mode)


def _default_chunks(shape: tuple[int, ...], axes_names: list[str]) -> tuple[int, ...]:
    chunks: list[int] = []
    for ax, dim in zip(axes_names, shape, strict=False):
        if ax in ("y", "x"):
            chunks.append(max(1, min(int(dim), 256)))
        else:
            chunks.append(1)
    return tuple(chunks)


def _little_endian_dtype(dtype: np.dtype) -> np.dtype:
    dt = np.dtype(dtype)
    if dt.itemsize > 1:
        return dt.newbyteorder("<")
    return dt


def _iter_chunk_indices(shape: tuple[int, ...], chunk_shape: tuple[int, ...]) -> Iterable[tuple[int, ...]]:
    counts = [max(1, math.ceil(int(s) / int(c))) for s, c in zip(shape, chunk_shape, strict=False)]
    return itertools.product(*(range(n) for n in counts))


def _chunk_bounds(
    idx: tuple[int, ...],
    shape: tuple[int, ...],
    chunk_shape: tuple[int, ...],
) -> tuple[tuple[slice, ...], tuple[int, ...]]:
    slices = tuple(
        slice(k * c, min((k + 1) * c, s))
        for k, c, s in zip(idx, chunk_shape, shape, strict=False)
    )
    sub_shape = tuple(sl.stop - sl.start for sl in slices)
    return slices, sub_shape


class _PureZarrArrayWriter:
    """Pure-Python Zarr v2 / v3 array writer supporting whole-array, slice writes & v3 sharding."""

    def __init__(
        self,
        array_dir: pathlib.Path,
        *,
        shape: tuple[int, ...],
        dtype: np.dtype,
        chunks: tuple[int, ...],
        zarr_format: int,
        dimension_names: Sequence[str] | None = None,
        shards: tuple[int, ...] | None = None,
    ) -> None:
        self._dir = array_dir
        self._dimension_names = None if dimension_names is None else [str(n) for n in dimension_names]
        if self._dimension_names is not None and len(self._dimension_names) != len(shape):
            raise ValueError(
                f"dimension_names has {len(self._dimension_names)} entries for a {len(shape)}-D array"
            )
        self.shape = tuple(int(s) for s in shape)
        self.dtype = _little_endian_dtype(dtype)
        self.chunks = tuple(int(c) for c in chunks)
        self._zarr_format = zarr_format
        self.shards: tuple[int, ...] | None = None
        if shards is not None:
            if zarr_format != 3:
                raise ValueError(f"shards requires zarr_format=3; got {zarr_format}")
            self.shards = tuple(int(s) for s in shards)
            if len(self.shards) != len(self.shape):
                raise ValueError(f"shards {self.shards} rank mismatch for shape {self.shape}")
            for s_dim, c_dim in zip(self.shards, self.chunks, strict=True):
                if s_dim < c_dim or s_dim % c_dim != 0:
                    raise ValueError(
                        f"shards {self.shards} must be integer multiples of chunks {self.chunks}"
                    )
        self._outer_chunk_shape = self.shards if self.shards is not None else self.chunks
        self._fill_value: int | float = 0.0 if np.issubdtype(self.dtype, np.floating) else 0
        self._dir.mkdir(parents=True, exist_ok=True)
        self._write_metadata()

    def _chunk_path(self, idx: tuple[int, ...]) -> pathlib.Path:
        if self._zarr_format == 2:
            key = ".".join(str(k) for k in idx) if idx else "0"
            return self._dir / key
        if not idx:
            return self._dir / "c"
        return self._dir.joinpath("c", *(str(k) for k in idx))

    def _write_metadata(self) -> None:
        if self._zarr_format == 2:
            meta_v2 = {
                "chunks": list(self.chunks),
                "compressor": {"id": "zlib", "level": 6},
                "dtype": self.dtype.str,
                "fill_value": self._fill_value,
                "filters": None,
                "order": "C",
                "shape": list(self.shape),
                "zarr_format": 2,
            }
            (self._dir / ".zarray").write_text(json.dumps(meta_v2, indent=2) + "\n", encoding="utf-8", newline="\n")
            (self._dir / ".zattrs").write_text("{}\n", encoding="utf-8", newline="\n")
        else:
            inner_codecs: list[dict[str, Any]] = [
                {"name": "bytes", "configuration": {"endian": "little"}},
                {"name": "gzip", "configuration": {"level": 5}},
            ]
            if self.shards is not None:
                codecs_v3: list[dict[str, Any]] = [
                    {
                        "name": "sharding_indexed",
                        "configuration": {
                            "chunk_shape": list(self.chunks),
                            "codecs": inner_codecs,
                            "index_codecs": [
                                {"name": "bytes", "configuration": {"endian": "little"}},
                                {"name": "crc32c"},
                            ],
                            "index_location": "end",
                        },
                    }
                ]
            else:
                codecs_v3 = inner_codecs
            meta_v3: dict[str, Any] = {
                "zarr_format": 3,
                "node_type": "array",
                "shape": list(self.shape),
                "data_type": self.dtype.name,
                "chunk_grid": {
                    "name": "regular",
                    "configuration": {
                        "chunk_shape": list(self._outer_chunk_shape),
                    },
                },
                "chunk_key_encoding": {
                    "name": "default",
                    "configuration": {
                        "separator": "/",
                    },
                },
                "fill_value": self._fill_value,
                "codecs": codecs_v3,
            }
            if self._dimension_names is not None:
                meta_v3["dimension_names"] = list(self._dimension_names)
            (self._dir / "zarr.json").write_text(json.dumps(meta_v3, indent=2) + "\n", encoding="utf-8", newline="\n")

    def _encode(self, raw_bytes: bytes) -> bytes:
        if self._zarr_format == 2:
            return zlib.compress(raw_bytes, level=6)
        return gzip.compress(raw_bytes, compresslevel=5)

    def _decode(self, compressed: bytes) -> bytes:
        if self._zarr_format == 2:
            return zlib.decompress(compressed)
        return gzip.decompress(compressed)

    def _encode_outer_chunk(self, buf: np.ndarray) -> bytes:
        if self.shards is None:
            return self._encode(np.ascontiguousarray(buf, dtype=self.dtype).tobytes(order="C"))
        from pyfiji.ext import readers

        grid_shape = tuple(s // c for s, c in zip(self.shards, self.chunks, strict=True))
        missing = 0xFFFFFFFFFFFFFFFF
        idx_arr = np.full((*grid_shape, 2), missing, dtype=np.dtype("<u8"))
        parts: list[bytes] = []
        offset = 0
        for inner_idx in itertools.product(*(range(g) for g in grid_shape)):
            inner_sl = tuple(
                slice(k * c, (k + 1) * c)
                for k, c in zip(inner_idx, self.chunks, strict=True)
            )
            sub = buf[inner_sl]
            if np.all(sub == self._fill_value):
                continue
            enc = self._encode(np.ascontiguousarray(sub, dtype=self.dtype).tobytes(order="C"))
            off_key = (*inner_idx, 0)
            len_key = (*inner_idx, 1)
            idx_arr[off_key] = offset
            idx_arr[len_key] = len(enc)
            parts.append(enc)
            offset += len(enc)
        index_raw = idx_arr.tobytes(order="C")
        crc = readers._crc32c(index_raw)
        parts.append(index_raw)
        parts.append(struct.pack("<I", crc))
        return b"".join(parts)

    def _decode_outer_chunk(self, raw: bytes) -> np.ndarray:
        if self.shards is None:
            return np.frombuffer(self._decode(raw), dtype=self.dtype).reshape(self.chunks).copy()
        from pyfiji.ext import readers

        grid_shape = tuple(s // c for s, c in zip(self.shards, self.chunks, strict=True))
        index_shape = (*grid_shape, 2)
        fixed_len = math.prod(index_shape) * 8 + 4
        if len(raw) < fixed_len:
            raise ValueError(f"Truncated Zarr v3 shard ({len(raw)} < {fixed_len})")
        index_payload = readers._decode_crc32c(raw[len(raw) - fixed_len :])
        idx_arr = np.frombuffer(index_payload, dtype=np.dtype("<u8")).reshape(index_shape)
        out = np.full(self.shards, self._fill_value, dtype=self.dtype)
        missing = 0xFFFFFFFFFFFFFFFF
        for inner_idx in itertools.product(*(range(g) for g in grid_shape)):
            off_key = (*inner_idx, 0)
            len_key = (*inner_idx, 1)
            off = int(idx_arr[off_key])
            nbytes = int(idx_arr[len_key])
            if off == missing and nbytes == missing:
                continue
            inner_bytes = self._decode(raw[off : off + nbytes])
            inner_arr = np.frombuffer(inner_bytes, dtype=self.dtype).reshape(self.chunks)
            inner_sl = tuple(
                slice(k * c, (k + 1) * c)
                for k, c in zip(inner_idx, self.chunks, strict=True)
            )
            out[inner_sl] = inner_arr
        return out

    def write_full(self, arr: np.ndarray) -> None:
        src = np.ascontiguousarray(arr, dtype=self.dtype)
        outer = self._outer_chunk_shape
        indices = list(_iter_chunk_indices(self.shape, outer))
        parents = {self._chunk_path(idx).parent for idx in indices}
        for parent in parents:
            parent.mkdir(parents=True, exist_ok=True)

        def _write_one(idx: tuple[int, ...]) -> None:
            sl, sub_shape = _chunk_bounds(idx, self.shape, outer)
            sub = src[sl]
            if sub_shape == outer:
                buf = np.ascontiguousarray(sub, dtype=self.dtype)
            else:
                buf = np.full(outer, self._fill_value, dtype=self.dtype)
                buf[tuple(slice(0, d) for d in sub_shape)] = sub
            self._chunk_path(idx).write_bytes(self._encode_outer_chunk(buf))

        if len(indices) >= 8:
            import concurrent.futures

            workers = min(8, os.cpu_count() or 1, len(indices))
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(_write_one, idx) for idx in indices]
                for fut in futs:
                    fut.result()
        else:
            for idx in indices:
                _write_one(idx)

    def __setitem__(self, key: Any, value: Any) -> None:
        if not isinstance(key, tuple):
            key = (key,)
        if len(key) < len(self.shape):
            key = key + (slice(None),) * (len(self.shape) - len(key))

        ranges: list[tuple[int, int]] = []
        squeezed_axes: list[int] = []
        for ax, (sel, dim) in enumerate(zip(key, self.shape, strict=False)):
            if isinstance(sel, (int, np.integer)):
                pos = int(sel)
                if pos < 0:
                    pos += dim
                if pos < 0 or pos >= dim:
                    raise IndexError(f"Index {sel} out of bounds for axis {ax} of size {dim}")
                ranges.append((pos, pos + 1))
                squeezed_axes.append(ax)
            elif isinstance(sel, slice):
                start, stop, step = sel.indices(dim)
                if step != 1:
                    raise NotImplementedError("Stepped slices are not supported in pure-Python Zarr writer")
                ranges.append((start, stop))
            else:
                raise TypeError(f"Unsupported slice key {sel!r}")

        target_shape = tuple(stop - start for start, stop in ranges)
        val_arr = np.asarray(value, dtype=self.dtype)
        for ax in squeezed_axes:
            if val_arr.ndim < len(self.shape):
                val_arr = np.expand_dims(val_arr, axis=ax)
        if val_arr.shape != target_shape:
            val_arr = np.broadcast_to(val_arr, target_shape)

        outer = self._outer_chunk_shape
        chunk_ranges = [
            range(start // cs, max(start // cs + 1, math.ceil(stop / cs)))
            for (start, stop), cs in zip(ranges, outer, strict=False)
            if start < stop
        ]
        if len(chunk_ranges) != len(self.shape):
            return

        indices = list(itertools.product(*chunk_ranges))
        parents = {self._chunk_path(idx).parent for idx in indices}
        for parent in parents:
            parent.mkdir(parents=True, exist_ok=True)

        def _update_one(idx: tuple[int, ...]) -> None:
            c_slices, _ = _chunk_bounds(idx, self.shape, outer)
            chunk_path = self._chunk_path(idx)
            if chunk_path.is_file():
                buf = self._decode_outer_chunk(chunk_path.read_bytes())
            else:
                buf = np.full(outer, self._fill_value, dtype=self.dtype)

            local_dst: list[slice] = []
            local_src: list[slice] = []
            for c_sl, (r_start, r_stop) in zip(c_slices, ranges, strict=False):
                inter_start = max(c_sl.start, r_start)
                inter_stop = min(c_sl.stop, r_stop)
                local_dst.append(slice(inter_start - c_sl.start, inter_stop - c_sl.start))
                local_src.append(slice(inter_start - r_start, inter_stop - r_start))

            buf[tuple(local_dst)] = val_arr[tuple(local_src)]
            chunk_path.write_bytes(self._encode_outer_chunk(buf))

        if len(indices) >= 8:
            import concurrent.futures

            workers = min(8, os.cpu_count() or 1, len(indices))
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(_update_one, idx) for idx in indices]
                for fut in futs:
                    fut.result()
        else:
            for idx in indices:
                _update_one(idx)


class _PureZarrGroup:
    """Adapter exposing `create_array` / `attrs` for pure-Python Zarr v2/v3 stores."""

    def __init__(self, root: pathlib.Path, *, zarr_format: int) -> None:
        # The group never deletes anything: `save_ome_zarr` always hands it a fresh path inside
        # a staging directory and swaps the finished store into place afterwards.
        self._root = root
        self._zarr_format = zarr_format
        if root.exists():
            raise FileExistsError(f"Refusing to write into an existing path: {root}")
        root.mkdir(parents=True)
        self.attrs: dict[str, Any] = {}
        if zarr_format == 2:
            (root / ".zgroup").write_text(json.dumps({"zarr_format": 2}, indent=2) + "\n", encoding="utf-8", newline="\n")

    def create_array(
        self,
        name: str,
        *,
        data: np.ndarray | None = None,
        shape: tuple[int, ...] | None = None,
        dtype: np.dtype | None = None,
        chunks: tuple[int, ...] | None = None,
        shards: tuple[int, ...] | None = None,
        overwrite: bool = True,
        dimension_names: Sequence[str] | None = None,
    ) -> _PureZarrArrayWriter:
        del overwrite
        if data is not None:
            arr = np.asarray(data)
            arr_shape = arr.shape
            arr_dtype = arr.dtype
        else:
            assert shape is not None and dtype is not None
            arr_shape = tuple(int(s) for s in shape)
            arr_dtype = np.dtype(dtype)
        resolved_chunks = chunks if chunks is not None else tuple(max(1, min(int(s), 256)) for s in arr_shape)
        writer = _PureZarrArrayWriter(
            self._root / name,
            shape=arr_shape,
            dtype=arr_dtype,
            chunks=resolved_chunks,
            shards=shards,
            zarr_format=self._zarr_format,
            dimension_names=dimension_names,
        )
        if data is not None:
            writer.write_full(arr)
        return writer

    def finalize_metadata(self, multiscale_meta: dict[str, Any], omero_meta: dict[str, Any]) -> None:
        if self._zarr_format == 2:
            attrs_doc = {
                "multiscales": [multiscale_meta],
                "omero": omero_meta,
            }
            (self._root / ".zattrs").write_text(json.dumps(attrs_doc, indent=2) + "\n", encoding="utf-8", newline="\n")
        else:
            zarr_doc = {
                "zarr_format": 3,
                "node_type": "group",
                "attributes": {
                    "ome": {
                        "version": "0.5",
                        "multiscales": [multiscale_meta],
                        "omero": omero_meta,
                    }
                },
            }
            (self._root / "zarr.json").write_text(json.dumps(zarr_doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def save_ome_zarr(
    imp: ImagePlus,
    path: str | os.PathLike[str],
    *,
    levels: int | None = None,
    pyramid_levels: int = 1,
    downsample_mode: str = "mean",
    zarr_format: int = 2,
    chunks: tuple[int, ...] | None = None,
    shards: tuple[int, ...] | None = None,
    channel_names: Sequence[str] | None = None,
    overwrite: bool = True,
    _resume_incomplete: bool = False,
) -> pathlib.Path:
    """Save an `ImagePlus` (or `VirtualImagePlus`) as an OME-NGFF v0.4 or v0.5 `.ome.zarr` store.

    Parameters
    ----------
    imp:
        Source `ImagePlus` or `VirtualImagePlus`.
    path:
        Destination `.ome.zarr` / `.zarr` directory store path.
    levels:
        Legacy alias for `pyramid_levels`.
    pyramid_levels:
        Number of multi-scale resolution levels (`1` = full resolution only; `>= 2` adds
        2x spatial `(Y, X)` pyramid levels, stopping gracefully if `Y < 2` or `X < 2`).
    downsample_mode:
        Spatial 2x downsampling mode (`"mean"` or `"max"`).
    zarr_format:
        Zarr specification version (`2` = OME-NGFF v0.4 `.zgroup`/`.zattrs`/`.zarray`;
        `3` = OME-NGFF v0.5 `zarr.json` root group & array metadata).
    chunks:
        Optional Zarr chunk shape matching the output OME-NGFF axis dimensionality.
        Automatically clamped to each pyramid level's shape.
    channel_names:
        Optional per-channel labels. When omitted, inherited from
        `imp.get_prop("OME.ChannelNames")`, repeating `slice_labels`, or defaults.
    overwrite:
        When `True` (default), replaces an existing Zarr store or empty directory.
        When `False`, raises `FileExistsError` if `path` already exists.

    Returns
    -------
    pathlib.Path
        The written `.ome.zarr` store path.
    """
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")

    zarr_fmt = _validate_zarr_format(zarr_format)
    ds_mode = _validate_downsample_mode(downsample_mode)

    if isinstance(pyramid_levels, (bool, np.bool_)) or not isinstance(pyramid_levels, (int, np.integer)):
        raise ValueError(f"pyramid_levels must be an integer >= 1; got {pyramid_levels!r}")
    pyr_int = int(pyramid_levels)
    if levels is not None:
        if isinstance(levels, (bool, np.bool_)) or not isinstance(levels, (int, np.integer)):
            raise ValueError(f"levels must be an integer >= 1; got {levels!r}")
        lvl_int = int(levels)
        if pyr_int != 1 and lvl_int != pyr_int:
            raise ValueError(
                f"Conflicting levels={levels!r} and pyramid_levels={pyramid_levels!r}"
            )
        levels_int = lvl_int if pyr_int == 1 else pyr_int
    else:
        levels_int = pyr_int

    if levels_int < 1:
        raise ValueError(f"levels must be >= 1; got {levels_int!r}")

    axes_names, base_shape = _resolve_axes(imp)
    if chunks is not None:
        _clamp_chunks(chunks, base_shape)
    validated_shards = _validate_shards(shards, chunks, base_shape, zarr_fmt)

    multiscale_meta, omero_meta = build_ome_ngff_metadata(
        imp,
        levels=levels_int,
        channel_names=channel_names,
        zarr_format=zarr_fmt,
    )

    out_path = pathlib.Path(path)
    _validate_store_destination(out_path, overwrite=overwrite, resume_incomplete=_resume_incomplete)

    level_specs = _pyramid_level_shapes(imp.height, imp.width, levels_int)

    zarr_mod: Any = None
    try:
        candidate_mod = importlib.import_module("zarr")
    except ImportError:
        candidate_mod = None
    if (
        candidate_mod is not None
        and validated_shards is None
        and (zarr_fmt == 2 or _zarr_supports_v3(candidate_mod))
    ):
        zarr_mod = candidate_mod

    # Stage the whole write in a hidden sibling directory, validate it, and only then swap it
    # over `out_path`: a failure mid-write must never destroy a pre-existing destination.
    out_path.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = pathlib.Path(tempfile.mkdtemp(dir=out_path.parent, prefix=_STAGING_PREFIX))
    try:
        staged = staging_dir / out_path.name
        _write_store(
            imp,
            staged,
            zarr_mod=zarr_mod,
            zarr_fmt=zarr_fmt,
            axes_names=axes_names,
            base_shape=base_shape,
            level_specs=level_specs,
            chunks=chunks,
            shards=validated_shards,
            ds_mode=ds_mode,
            overwrite=overwrite,
            multiscale_meta=multiscale_meta,
            omero_meta=omero_meta,
        )
        _validate_staged_store(staged, zarr_fmt, level_specs, axes_names, external=zarr_mod is not None)
        _commit_staged_store(staged, out_path, overwrite=overwrite, resume_incomplete=_resume_incomplete)
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
    return out_path


def _write_store(
    imp: ImagePlus,
    out_path: pathlib.Path,
    *,
    zarr_mod: Any,
    zarr_fmt: int,
    axes_names: list[str],
    base_shape: tuple[int, ...],
    level_specs: list[tuple[int, int, int]],
    chunks: tuple[int, ...] | None,
    shards: tuple[int, ...] | None = None,
    ds_mode: str,
    overwrite: bool,
    multiscale_meta: dict[str, Any],
    omero_meta: dict[str, Any],
) -> None:
    """Write the complete store for `imp` at the (fresh) path `out_path`."""
    if zarr_mod is not None:
        root = _open_zarr_group(zarr_mod, out_path, overwrite=overwrite, zarr_format=zarr_fmt)
        dim_names = axes_names if zarr_fmt == 3 else None
        if isinstance(imp.planes, ArrayPlanes):
            cur = _prepare_eager_level0(imp, axes_names)
            for lvl, _, _ in level_specs:
                lvl_chunks = _clamp_chunks(chunks, cur.shape)
                _create_zarr_array(
                    root,
                    str(lvl),
                    data=cur,
                    chunks=lvl_chunks,
                    overwrite=overwrite,
                    dimension_names=dim_names,
                )
                if lvl + 1 < len(level_specs):
                    cur = _downsample_2x_array(cur, ds_mode)
        else:
            _write_virtual_levels(
                root,
                imp,
                axes_names,
                base_shape,
                level_specs,
                chunks,
                overwrite,
                downsample_mode=ds_mode,
                dimension_names=dim_names,
                shards=shards,
            )
        if zarr_fmt == 3:
            root.attrs["ome"] = {
                "version": "0.5",
                "multiscales": [multiscale_meta],
                "omero": omero_meta,
            }
        else:
            root.attrs["multiscales"] = [multiscale_meta]
            root.attrs["omero"] = omero_meta
        return

    pure_root = _PureZarrGroup(out_path, zarr_format=zarr_fmt)
    if isinstance(imp.planes, ArrayPlanes):
        cur = _prepare_eager_level0(imp, axes_names)
        for lvl, _, _ in level_specs:
            lvl_chunks, lvl_shards = _resolve_level_chunks_and_shards(
                chunks, shards, cur.shape, axes_names
            )
            pure_root.create_array(
                str(lvl),
                data=cur,
                chunks=lvl_chunks,
                shards=lvl_shards,
                overwrite=overwrite,
                dimension_names=axes_names,
            )
            if lvl + 1 < len(level_specs):
                cur = _downsample_2x_array(cur, ds_mode)
    else:
        _write_virtual_levels(
            pure_root,
            imp,
            axes_names,
            base_shape,
            level_specs,
            chunks,
            overwrite,
            downsample_mode=ds_mode,
            dimension_names=axes_names,
            shards=shards,
        )

    pure_root.finalize_metadata(multiscale_meta, omero_meta)


def _validate_staged_store(
    store: pathlib.Path,
    zarr_fmt: int,
    level_specs: list[tuple[int, int, int]],
    axes_names: list[str],
    *,
    external: bool,
) -> None:
    """Check the staged store carries readable root metadata and every pyramid level."""
    if not store.is_dir():
        raise RuntimeError(f"Staged OME-Zarr store was not created: {store}")
    root_doc = _read_zarr_marker(store / ("zarr.json" if zarr_fmt == 3 else ".zgroup"))
    if root_doc is None or (zarr_fmt == 3 and root_doc["node_type"] != "group"):
        raise RuntimeError(f"Invalid staged OME-Zarr group: {store}")
    if zarr_fmt == 3:
        ome = root_doc["attributes"]["ome"]
        datasets = ome["multiscales"][0]["datasets"]
    else:
        attrs_doc = json.loads((store / ".zattrs").read_text(encoding="utf-8"))
        datasets = attrs_doc["multiscales"][0]["datasets"]
    if len(datasets) != len(level_specs):
        raise RuntimeError(
            f"Staged OME-Zarr metadata lists {len(datasets)} levels, expected {len(level_specs)}"
        )
    for lvl, _, _ in level_specs:
        level_dir = store / str(lvl)
        if external and not level_dir.is_dir():
            # Some external backends store a level in a single `<level>.<ext>` file.
            if not any(p.is_file() and (p.name == str(lvl) or p.name.startswith(f"{lvl}.")) for p in store.iterdir()):
                raise RuntimeError(f"Staged OME-Zarr store is missing level {lvl}: {store}")
            continue
        array_doc = _read_zarr_marker(level_dir / ("zarr.json" if zarr_fmt == 3 else ".zarray"))
        if array_doc is None or (zarr_fmt == 3 and array_doc["node_type"] != "array"):
            raise RuntimeError(f"Invalid staged OME-Zarr array at level {lvl}: {store}")
        if zarr_fmt == 3 and array_doc.get("dimension_names") != list(axes_names):
            raise RuntimeError(f"Staged level {lvl} has wrong dimension_names: {array_doc.get('dimension_names')!r}")


def _is_link(path: pathlib.Path) -> bool:
    # Windows junctions can point outside the destination even on Python without is_junction().
    if os.name == "nt":
        attrs = int(getattr(path.lstat(), "st_file_attributes", 0))
        reparse = int(getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
        return bool(attrs & reparse)
    return path.is_symlink()


def _read_json_dict(path: pathlib.Path) -> dict[str, Any] | None:
    try:
        if _is_link(path) or not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _valid_chunk_shape(chunks: Any, rank: int) -> bool:
    return (
        isinstance(chunks, list) and len(chunks) == rank
        and all(type(n) is int and n > 0 for n in chunks)
    )


def _has_name(component: Any, key: str = "name") -> bool:
    return isinstance(component, dict) and isinstance(component.get(key), str) and bool(component[key].strip())


def _valid_v2_dtype(dtype: Any) -> bool:
    def scalar(value: Any) -> bool:
        if not isinstance(value, str) or not value.startswith(("<", ">", "|")):
            return False
        try:
            np.dtype(value)
        except (TypeError, ValueError, OverflowError):
            return False
        return True

    if not isinstance(dtype, list):
        return scalar(dtype)
    names: set[str] = set()
    for field in dtype:
        if not isinstance(field, list) or len(field) != 2:
            return False
        name, value = field
        if not isinstance(name, str) or name in names or not scalar(value):
            return False
        names.add(name)
    return bool(names)


def _valid_numeric_fill_value(value: Any, dtype: np.dtype, *, allow_hex: bool) -> bool:
    def valid_float(v: Any) -> bool:
        if isinstance(v, str):
            return v in ("NaN", "Infinity", "-Infinity") or (
                allow_hex and re.fullmatch(r"0x[0-9a-fA-F]+", v) is not None
            )
        return type(v) is int or (type(v) is float and math.isfinite(v))

    if dtype.kind == "b":
        return type(value) is bool
    if dtype.kind in "iu":
        limits = np.iinfo(dtype)
        return type(value) is int and limits.min <= value <= limits.max
    if dtype.kind == "f":
        return valid_float(value)
    if dtype.kind == "c":
        return isinstance(value, list) and len(value) == 2 and all(map(valid_float, value))
    return False


def _valid_v2_fill_value(fill_value: Any, dtype_spec: Any) -> bool:
    if fill_value is None:
        return True
    # NumPy expects tuples for the validated field pairs in a structured dtype.
    if isinstance(dtype_spec, list):
        dtype_spec = [tuple(field) for field in dtype_spec]
    try:
        dtype = np.dtype(dtype_spec)
    except (TypeError, ValueError, OverflowError):
        return False
    if dtype.kind in "SV":
        if not isinstance(fill_value, str):
            return False
        try:
            return len(base64.b64decode(fill_value, validate=True)) == dtype.itemsize
        except ValueError:
            return False
    if dtype.kind == "U":
        return isinstance(fill_value, str)
    return _valid_numeric_fill_value(fill_value, dtype, allow_hex=False)


def _valid_v2_array(doc: dict[str, Any], rank: int) -> bool:
    if not _valid_chunk_shape(doc.get("chunks"), rank) or not _valid_v2_dtype(doc.get("dtype")):
        return False
    if not _valid_v2_fill_value(doc["fill_value"], doc["dtype"]):
        return False
    if doc.get("order") not in ("C", "F") or "compressor" not in doc or "filters" not in doc:
        return False
    if doc["compressor"] is not None and not _has_name(doc["compressor"], "id"):
        return False
    filters = doc["filters"]
    return filters is None or (isinstance(filters, list) and all(_has_name(f, "id") for f in filters))


_V3_CORE_TYPES = {
    "bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64",
    "float16", "float32", "float64", "complex64", "complex128",
}


def _valid_v3_fill_value(fill_value: Any, data_type: Any) -> bool:
    if isinstance(fill_value, dict):
        return False
    if not isinstance(data_type, str):
        # Extensions define their own fill representation.
        return _has_name(data_type)
    if data_type in _V3_CORE_TYPES:
        return _valid_numeric_fill_value(fill_value, np.dtype(data_type), allow_hex=True)
    # Match the declared bit width to the exact number of raw bytes.
    return (
        isinstance(fill_value, list) and len(fill_value) > 0
        and data_type == f"r{8 * len(fill_value)}"
        and all(type(byte) is int and 0 <= byte <= 255 for byte in fill_value)
    )


def _valid_v3_component(component: Any) -> bool:
    """Validate the named configuration shared by codecs, grids and key encodings."""
    return (
        _has_name(component)
        and component.keys() <= {"name", "configuration"}
        and isinstance(component.get("configuration", {}), dict)
    )


def _valid_v3_codecs(codecs: Any, rank: int, depth: int = 0) -> bool:
    return (
        isinstance(codecs, list) and bool(codecs)
        and all(_valid_v3_codec(codec, rank, depth) for codec in codecs)
    )


def _valid_v3_codec(codec: Any, rank: int, depth: int) -> bool:
    """Bound nested shard validation before using metadata to authorize an overwrite."""
    if depth > 8 or not _valid_v3_component(codec):
        return False
    name = codec["name"]
    cfg = codec.get("configuration", {})
    if name == "bytes":
        return cfg.keys() <= {"endian"} and cfg.get("endian", "little") in ("little", "big")
    if name == "sharding_indexed":
        # The shard index adds a final axis for the offset and length of each chunk.
        return (
            _valid_chunk_shape(cfg.get("chunk_shape"), rank)
            and cfg.get("index_location", "end") in ("start", "end")
            and _valid_v3_codecs(cfg.get("codecs"), rank, depth + 1)
            and _valid_v3_codecs(cfg.get("index_codecs"), rank + 1, depth + 1)
        )
    if name == "transpose":
        if "order" not in cfg:
            return False
        order = cfg["order"]
        return order in ("C", "F") or (
            isinstance(order, list) and len(order) == rank
            and all(type(axis) is int for axis in order)
            and sorted(order) == list(range(rank))
        )
    if name == "gzip":
        level = cfg.get("level", 5)
        return type(level) is int and 0 <= level <= 9
    if name == "zstd":
        level = cfg.get("level", 0)
        return type(level) is int and -131072 <= level <= 22
    if name == "blosc":
        return (
            ("cname" not in cfg or isinstance(cfg["cname"], str))
            and ("clevel" not in cfg or type(cfg["clevel"]) is int)
            and ("shuffle" not in cfg or cfg["shuffle"] in ("noshuffle", "shuffle", "bitshuffle"))
        )
    return True


def _valid_v3_array(doc: dict[str, Any], rank: int) -> bool:
    if not _valid_v3_fill_value(doc["fill_value"], doc.get("data_type")):
        return False

    grid = doc.get("chunk_grid", {})
    key_encoding = doc.get("chunk_key_encoding")
    if (
        not isinstance(grid, dict) or not _valid_v3_component(grid)
        or not isinstance(key_encoding, dict) or not _valid_v3_component(key_encoding)
    ):
        return False
    if key_encoding["name"] in ("default", "v2"):
        enc_cfg = key_encoding.get("configuration", {})
        if not (enc_cfg.keys() <= {"separator"}):
            return False
        if "separator" in enc_cfg and enc_cfg["separator"] not in (".", "/"):
            return False
    if grid["name"] == "regular" and not _valid_chunk_shape(
        grid.get("configuration", {}).get("chunk_shape"), rank
    ):
        return False
    if not _valid_v3_codecs(doc.get("codecs"), rank):
        return False
    if "dimension_names" in doc:
        names = doc["dimension_names"]
        if not isinstance(names, list) or len(names) != rank:
            return False
        if any(name is not None and not isinstance(name, str) for name in names):
            return False
    return True


def _read_zarr_marker(path: pathlib.Path) -> dict[str, Any] | None:
    """Recognize only markers that can authorize replacement of an entire directory."""
    doc = _read_json_dict(path)
    if doc is None or type(doc.get("zarr_format")) is not int:
        return None
    if path.name == "zarr.json":
        if doc["zarr_format"] != 3 or not isinstance(doc.get("attributes", {}), dict):
            return None
        if doc.get("node_type") == "group":
            if doc.keys() - {"zarr_format", "node_type", "attributes", "consolidated_metadata"}:
                return None
            consolidated = doc.get("consolidated_metadata")
            return doc if consolidated is None or isinstance(consolidated, dict) else None
        if doc.get("node_type") != "array":
            return None
        validate_array = _valid_v3_array
    else:
        if path.name == ".zgroup":
            return doc if doc == {"zarr_format": 2} else None
        if path.name != ".zarray" or doc["zarr_format"] != 2 or "node_type" in doc:
            return None
        validate_array = _valid_v2_array

    shape = doc.get("shape")
    if not isinstance(shape, list) or any(type(n) is not int or n < 0 for n in shape):
        return None
    return doc if "fill_value" in doc and validate_array(doc, len(shape)) else None


def _zarr_markers(store: pathlib.Path) -> list[pathlib.Path]:
    markers = (store / name for name in (".zgroup", ".zarray", "zarr.json"))
    return [p for p in markers if p.exists() or p.is_symlink()]


def _only_v3_chunks(directory: pathlib.Path, dimensions: int) -> bool:
    """A v3 chunk key is c/<index>/.../<index>, one index per dimension."""
    for child in directory.iterdir():
        if _is_link(child) or not child.name.isdecimal():
            return False
        if dimensions == 1:
            if not child.is_file():
                return False
        elif not child.is_dir() or not _only_v3_chunks(child, dimensions - 1):
            return False
    return True


def _is_rootless_pyramid(store: pathlib.Path) -> bool:
    """Recognize only our numbered array levels after loss of the root group marker."""
    if not (store / "0").is_dir():
        return False
    v2 = (store / ".zattrs").is_file()
    marker = ".zarray" if v2 else "zarr.json"
    for level in store.iterdir():
        if v2 and level.name == ".zattrs":
            attrs = _read_json_dict(level)
            if not attrs or not attrs.get("multiscales"):
                return False
            continue
        if _is_link(level) or not level.name.isdecimal() or not level.is_dir():
            return False
        metadata = _read_zarr_marker(level / marker)
        if not metadata or not metadata.get("shape"):
            return False
        shape = metadata["shape"]
        for child in level.iterdir():
            if child.name == marker:
                continue
            if _is_link(child):
                return False
            if v2:
                if child.name == ".zattrs" and _read_json_dict(child) is not None:
                    continue
                indices = child.name.split(".")
                if not child.is_file() or len(indices) != len(shape) or not all(i.isdecimal() for i in indices):
                    return False
            elif child.name != "c" or not child.is_dir() or not _only_v3_chunks(child, len(shape)):
                return False
    return True


def _validate_store_destination(
    out_path: pathlib.Path, *, overwrite: bool, resume_incomplete: bool = False
) -> bool:
    """Return whether a destination exists and can safely be moved into a backup."""
    if not out_path.exists() and not out_path.is_symlink():
        return False
    if not overwrite:
        raise FileExistsError(f"Destination already exists and overwrite=False: {out_path}")
    if _is_link(out_path) or not out_path.is_dir():
        raise ValueError(f"Refusing to overwrite non-directory path with an OME-Zarr store: {out_path}")
    if not any(out_path.iterdir()):
        return True
    present = _zarr_markers(out_path)
    if len(present) == 1 and _read_zarr_marker(present[0]) is not None:
        return True
    if not present and resume_incomplete and _is_rootless_pyramid(out_path):
        return True
    raise ValueError(f"Refusing to overwrite existing non-Zarr directory: {out_path}")


def _commit_staged_store(
    staged: pathlib.Path, out_path: pathlib.Path, *, overwrite: bool, resume_incomplete: bool = False
) -> None:
    """Swap `staged` over `out_path`, keeping any previous destination recoverable until done.

    Windows cannot `os.replace` onto a non-empty directory, so a verified destination
    is first moved into a unique hidden backup holder, the staged store is
    moved into place, and the backup is only deleted afterwards. If the final move fails the
    backup is restored, so the previous destination survives intact.
    """
    # Recheck after staging in case the destination changed during a long write.
    exists = _validate_store_destination(
        out_path, overwrite=overwrite, resume_incomplete=resume_incomplete
    )
    if not exists:
        os.replace(staged, out_path)
        return

    holder = pathlib.Path(tempfile.mkdtemp(dir=out_path.parent, prefix=_BACKUP_PREFIX))
    backup = holder / "previous"
    try:
        os.replace(out_path, backup)
    except BaseException:
        shutil.rmtree(holder, ignore_errors=True)
        raise
    try:
        os.replace(staged, out_path)
    except BaseException:
        # A failed rename cannot create a partial directory. Never remove a path
        # created concurrently. Keep the backup recoverable if restoration fails.
        if out_path.exists() or out_path.is_symlink():
            raise
        os.replace(backup, out_path)
        shutil.rmtree(holder, ignore_errors=True)
        raise
    shutil.rmtree(holder, ignore_errors=True)


def _validate_plate_segment(name: Any, kind: str) -> str:
    text = str(name).strip()
    if not text or text in (".", "..") or "/" in text or "\\" in text:
        raise ValueError(f"Invalid OME-NGFF plate {kind} name: {name!r}")
    return text


def _normalize_plate_well_key(key: Any) -> tuple[str, str]:
    if isinstance(key, str):
        parts = [p for p in key.strip().split("/") if p]
        if len(parts) != 2:
            raise ValueError(f"Plate well key string must be 'row/column'; got {key!r}")
        return _validate_plate_segment(parts[0], "row"), _validate_plate_segment(parts[1], "column")
    if isinstance(key, tuple) and len(key) == 2:
        return _validate_plate_segment(key[0], "row"), _validate_plate_segment(key[1], "column")
    raise ValueError(f"Plate well key must be a (row, column) 2-tuple or 'row/column' string; got {key!r}")


def _normalize_plate_fields(value: Any) -> list[tuple[str, ImagePlus]]:
    if isinstance(value, ImagePlus):
        return [("0", value)]
    if isinstance(value, Mapping):
        if not value:
            raise ValueError("Plate well field mapping must not be empty")
        out: list[tuple[str, ImagePlus]] = []
        for k, imp in value.items():
            if not isinstance(imp, ImagePlus):
                raise TypeError(f"Expected ImagePlus for field {k!r}, got {type(imp).__name__}")
            out.append((_validate_plate_segment(k, "field"), imp))
        return out
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        if not value:
            raise ValueError("Plate well field sequence must not be empty")
        out = []
        for idx, imp in enumerate(value):
            if not isinstance(imp, ImagePlus):
                raise TypeError(f"Expected ImagePlus at field index {idx}, got {type(imp).__name__}")
            out.append((str(idx), imp))
        return out
    raise TypeError(
        f"Well value must be ImagePlus, Sequence[ImagePlus], or Mapping[str|int, ImagePlus]; got {type(value).__name__}"
    )


def save_ome_zarr_plate(
    wells: Mapping[tuple[str, str] | str, Sequence[ImagePlus] | Mapping[str | int, ImagePlus] | ImagePlus],
    path: str | os.PathLike[str],
    *,
    plate_name: str = "plate",
    zarr_format: int = 2,
    pyramid_levels: int = 1,
    overwrite: bool = True,
) -> pathlib.Path:
    """Save an HCS multi-well/multi-field plate as an OME-NGFF v0.4 or v0.5 `.ome.zarr` store."""
    raw_wells: Any = wells
    if not isinstance(raw_wells, Mapping) or not raw_wells:
        raise ValueError("`wells` must be a non-empty mapping of {(row, column): ImagePlus | fields}")

    zarr_fmt = _validate_zarr_format(zarr_format)
    if isinstance(pyramid_levels, (bool, np.bool_)) or not isinstance(pyramid_levels, (int, np.integer)):
        raise ValueError(f"pyramid_levels must be an integer >= 1; got {pyramid_levels!r}")
    pyr_int = int(pyramid_levels)
    if pyr_int < 1:
        raise ValueError(f"pyramid_levels must be >= 1; got {pyramid_levels!r}")

    out_path = pathlib.Path(path)
    _validate_store_destination(out_path, overwrite=overwrite)

    normalized_wells: list[tuple[str, str, list[tuple[str, ImagePlus]]]] = []
    seen_wells: set[tuple[str, str]] = set()
    rows_order: list[str] = []
    cols_order: list[str] = []
    for raw_key, raw_val in wells.items():
        r_name, c_name = _normalize_plate_well_key(raw_key)
        if (r_name, c_name) in seen_wells:
            raise ValueError(f"Duplicate well ({r_name!r}, {c_name!r}) in plate")
        seen_wells.add((r_name, c_name))
        if r_name not in rows_order:
            rows_order.append(r_name)
        if c_name not in cols_order:
            cols_order.append(c_name)
        fields = _normalize_plate_fields(raw_val)
        normalized_wells.append((r_name, c_name, fields))

    row_index_map = {r: i for i, r in enumerate(rows_order)}
    col_index_map = {c: i for i, c in enumerate(cols_order)}
    ome_version = "0.4" if zarr_fmt == 2 else "0.5"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = pathlib.Path(tempfile.mkdtemp(dir=out_path.parent, prefix=_STAGING_PREFIX))
    try:
        staged = staging_dir / out_path.name
        staged.mkdir(parents=True)

        well_entries: list[dict[str, Any]] = []
        for r_name, c_name, fields in normalized_wells:
            well_dir = staged / r_name / c_name
            well_dir.mkdir(parents=True, exist_ok=True)
            well_images: list[dict[str, Any]] = []
            for f_name, imp in fields:
                field_dir = well_dir / f_name
                save_ome_zarr(
                    imp,
                    field_dir,
                    pyramid_levels=pyr_int,
                    zarr_format=zarr_fmt,
                    overwrite=True,
                )
                well_images.append({"path": f_name, "acquisition": 0})

            well_meta: dict[str, Any] = {
                "images": well_images,
                "version": ome_version,
            }
            if zarr_fmt == 2:
                (well_dir / ".zgroup").write_text(
                    json.dumps({"zarr_format": 2}, indent=2) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
                (well_dir / ".zattrs").write_text(
                    json.dumps({"well": well_meta}, indent=2) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
            else:
                (well_dir / "zarr.json").write_text(
                    json.dumps(
                        {
                            "zarr_format": 3,
                            "node_type": "group",
                            "attributes": {
                                "ome": {
                                    "version": "0.5",
                                    "well": well_meta,
                                }
                            },
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
            well_entries.append(
                {
                    "path": f"{r_name}/{c_name}",
                    "rowIndex": row_index_map[r_name],
                    "columnIndex": col_index_map[c_name],
                }
            )

        if zarr_fmt == 3:
            for r_name in rows_order:
                row_dir = staged / r_name
                if not (row_dir / "zarr.json").exists():
                    (row_dir / "zarr.json").write_text(
                        json.dumps({"zarr_format": 3, "node_type": "group", "attributes": {}}, indent=2) + "\n",
                        encoding="utf-8",
                        newline="\n",
                    )
        else:
            for r_name in rows_order:
                row_dir = staged / r_name
                if not (row_dir / ".zgroup").exists():
                    (row_dir / ".zgroup").write_text(
                        json.dumps({"zarr_format": 2}, indent=2) + "\n",
                        encoding="utf-8",
                        newline="\n",
                    )
                    (row_dir / ".zattrs").write_text("{}\n", encoding="utf-8", newline="\n")

        plate_meta: dict[str, Any] = {
            "version": ome_version,
            "name": str(plate_name),
            "rows": [{"name": r} for r in rows_order],
            "columns": [{"name": c} for c in cols_order],
            "wells": well_entries,
        }
        if zarr_fmt == 2:
            (staged / ".zgroup").write_text(
                json.dumps({"zarr_format": 2}, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            (staged / ".zattrs").write_text(
                json.dumps({"plate": plate_meta}, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        else:
            (staged / "zarr.json").write_text(
                json.dumps(
                    {
                        "zarr_format": 3,
                        "node_type": "group",
                        "attributes": {
                            "ome": {
                                "version": "0.5",
                                "plate": plate_meta,
                            }
                        },
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

        _commit_staged_store(staged, out_path, overwrite=overwrite)
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
    return out_path
