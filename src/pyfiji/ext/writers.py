"""NOT A TRANSCRIPTION — cleanroom Layer-B OME-TIFF hyperstack writer backed by tifffile.

Writes 2D planes, 3D stacks, and 5D `(T, Z, C, Y, X)` hyperstacks across 8-bit, 16-bit,
32-bit float, and 24-bit RGB `ImagePlus` instances (including lazy `VirtualImagePlus`
stacks) to standards-compliant OME-TIFF files with spatial calibration (`PhysicalSizeX/Y/Z`
and units), temporal calibration (`TimeIncrement` and unit), and per-channel names.

Also provides the `OmeTiffWriter` command (`"OME-TIFF..."`) with a `GenericDialog` and
macro-options support (`save=... compression=...`), wired into Layer B via `install(menus)`
while preserving zero invented menu rows on bare installs.
"""
from __future__ import annotations

import gzip
import importlib
import json
import math
import os
import pathlib
import re
import struct
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np
import tifffile

from pyfiji.ext import readers
from pyfiji.ext._common import unpack_rgb_uint8 as _unpack_rgb
from pyfiji.ij1 import colors, composite_image, macro
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.lut import Lut

__all__ = [
    "COMMAND_LABEL",
    "COMPRESSION_CHOICES",
    "OmeTiffWriter",
    "install",
    "save_mrc",
    "save_nifti",
    "save_nrrd",
    "save_numpy",
    "save_ome_tiff",
    "save_ome_tiff_labels",
    "set_channel_display",
]

COMMAND_LABEL = "OME-TIFF..."

COMPRESSION_CHOICES: tuple[str, ...] = ("Uncompressed", "Deflate", "LZW")

_COMPRESSION_ALIASES: dict[str, str | None] = {
    "": None,
    "none": None,
    "uncompressed": None,
    "zlib": "zlib",
    "deflate": "zlib",
    "adobe_deflate": "zlib",
    "lzw": "lzw",
}

_CODEC_REQUIRED_COMPRESSIONS: frozenset[str] = frozenset({"lzw"})

_OME_TIME_UNIT_ALIASES: dict[str, str] = {
    "sec": "s",
    "secs": "s",
    "second": "s",
    "seconds": "s",
    "msec": "ms",
    "millisecond": "ms",
    "milliseconds": "ms",
    "usec": "µs",
    "microsecond": "µs",
    "microseconds": "µs",
    "minute": "min",
    "minutes": "min",
    "mins": "min",
    "hour": "h",
    "hours": "h",
    "hr": "h",
    "hrs": "h",
}

_BIGTIFF_THRESHOLD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB
_OME_ORIGIN_NAMESPACE = "urn:fijera:pixel-origin"

#: Session-sticky default compression choice for interactive `Save as OME-TIFF` dialogs.
_default_compression: str = "Uncompressed"


def _missing_codecs_error(compression: str) -> ImportError:
    return ImportError(
        f"Writing {compression.upper()}-compressed OME-TIFF files requires the optional "
        "`imagecodecs` package, which is not installed. Install codec support with:\n"
        '    pip install "fijera[codecs]"\n'
        "Or install just imagecodecs with:\n"
        "    pip install imagecodecs"
    )


def _normalize_compression(compression: str | None) -> str | None:
    if compression is None:
        return None
    if not isinstance(compression, str):
        raise ValueError(
            f"Unsupported OME-TIFF compression: {compression!r}. "
            "Expected None, 'zlib', 'deflate', or 'lzw'."
        )
    key = compression.strip().lower()
    if key not in _COMPRESSION_ALIASES:
        raise ValueError(
            f"Unsupported OME-TIFF compression: {compression!r}. "
            "Supported values: None, 'uncompressed', 'zlib', 'deflate', 'lzw'."
        )
    return _COMPRESSION_ALIASES[key]


def _normalize_time_unit(unit: str | None) -> str:
    if not unit or not isinstance(unit, str):
        return "s"
    trimmed = unit.strip()
    if not trimmed:
        return "s"
    return _OME_TIME_UNIT_ALIASES.get(trimmed.lower(), trimmed)


def _extract_5d_planes(imp: ImagePlus) -> np.ndarray:
    """Extract a canonical `(nT, nZ, nC, H, W)` array from `imp` (including virtual stacks)."""
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        arr = planes.array
        expected = (imp.n_frames, imp.n_slices, imp.n_channels, imp.height, imp.width)
        if arr.shape == expected:
            return arr
        return np.ascontiguousarray(arr.reshape(expected))

    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c = max(1, int(imp.n_channels))
    h = int(imp.height)
    w = int(imp.width)

    first = np.asarray(planes.plane(0, 0, 0))
    out = np.empty((n_t, n_z, n_c, h, w), dtype=first.dtype)
    out[0, 0, 0] = first
    for t in range(n_t):
        for z in range(n_z):
            for c in range(n_c):
                if t == 0 and z == 0 and c == 0:
                    continue
                out[t, z, c] = np.asarray(planes.plane(t, z, c))
    return out


def _prepare_ome_array(imp: ImagePlus) -> tuple[np.ndarray, str, str]:
    """Return `(array, axes, photometric)` ready for `tifffile.imwrite(..., ome=True)`."""
    arr5d = _extract_5d_planes(imp)
    n_t, n_z, n_c, _h, _w = arr5d.shape
    is_rgb = imp.image_type == COLOR_RGB

    if is_rgb:
        rgb5d = _unpack_rgb(arr5d)  # (nT, nZ, nC, H, W, 3) uint8
        if n_t == 1 and n_z == 1 and n_c == 1:
            return rgb5d[0, 0, 0], "YXS", "rgb"
        if n_t == 1 and n_c == 1:
            return rgb5d[0, :, 0], "ZYXS", "rgb"
        if n_z == 1 and n_c == 1:
            return rgb5d[:, 0, 0], "TYXS", "rgb"
        if n_c == 1:
            return rgb5d[:, :, 0], "TZYXS", "rgb"
        # Each logical channel has three interleaved samples in its own IFD.
        return rgb5d, "TZCYXS", "rgb"

    if imp.image_type in (GRAY8, COLOR_256) and arr5d.dtype != np.uint8:
        arr5d = np.ascontiguousarray(arr5d, dtype=np.uint8)
    elif imp.image_type == GRAY16 and arr5d.dtype != np.uint16:
        arr5d = np.ascontiguousarray(arr5d, dtype=np.uint16)
    elif imp.image_type == GRAY32 and arr5d.dtype != np.float32:
        arr5d = np.ascontiguousarray(arr5d, dtype=np.float32)

    if n_t == 1 and n_z == 1 and n_c == 1:
        return np.ascontiguousarray(arr5d[0, 0, 0]), "YX", "minisblack"
    if n_t == 1 and n_c == 1:
        return np.ascontiguousarray(arr5d[0, :, 0]), "ZYX", "minisblack"
    return np.ascontiguousarray(arr5d), "TZCYX", "minisblack"


def _resolve_channel_names(
    imp: ImagePlus,
    channel_names: Iterable[str | None] | None,
) -> list[str] | None:
    """Resolve channel names from explicit argument, `OME.ChannelNames` property, or labels."""
    expected_count = max(1, int(imp.n_channels))

    if channel_names is not None:
        raw_list = list(channel_names)
        if not raw_list:
            return None
        if len(raw_list) != expected_count:
            raise ValueError(
                f"channel_names has {len(raw_list)} entries, expected {expected_count} "
                f"to match image channels"
            )
        cleaned = [
            name.strip() if isinstance(name, str) and name.strip() else f"C{i + 1}"
            for i, name in enumerate(raw_list)
        ]
        return cleaned

    # 1. `OME.ChannelNames` property set by `pyfiji.ext.readers`.
    prop = imp.get_prop("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) == expected_count and any(parts):
            return [p if p else f"C{i + 1}" for i, p in enumerate(parts)]

    # 2. Repeating channel labels on multi-channel stacks/hyperstacks.
    labels = imp.slice_labels
    if (
        expected_count > 1
        and labels is not None
        and len(labels) >= expected_count
        and all(isinstance(lbl, str) and lbl.strip() for lbl in labels[:expected_count])
    ):
        first_cycle = [str(lbl).strip() for lbl in labels[:expected_count]]
        n_total = imp.stack_size()
        if len(labels) == n_total:
            if n_total == expected_count or all(
                isinstance(labels[i], str) and labels[i].strip() == first_cycle[i % expected_count]
                for i in range(n_total)
            ):
                return first_cycle

    return None


def _extract_channel_ome_colors(imp: ImagePlus) -> list[int] | None:
    """Extract per-channel OME signed 32-bit RGBA integers from `imp.luts`."""
    if imp.image_type == COLOR_RGB:
        return None
    luts = getattr(imp, "luts", None) or []
    if not luts:
        return None

    n_c = max(1, int(imp.n_channels))
    encoded: list[int] = []
    for c in range(n_c):
        lut = luts[c] if c < len(luts) else None
        r, g, b = 255, 255, 255
        if lut is not None and hasattr(lut, "palette"):
            pal = np.asarray(lut.palette, dtype=np.uint8)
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
                    rgb = (
                        pal[max_idx, :3]
                        if int(sums[max_idx]) > 0
                        else np.array([255, 255, 255], dtype=np.uint8)
                    )
                r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
        val = ((r & 0xFF) << 24) | ((g & 0xFF) << 16) | ((b & 0xFF) << 8) | 0xFF
        encoded.append(val - 0x100000000 if val >= 0x80000000 else val)
    return encoded


_NAMED_CHANNEL_COLORS: dict[str, tuple[int, int, int]] = dict(
    zip(colors.COLORS, colors.AWT_COLORS, strict=True)
)


def _parse_channel_color(color: str | tuple[int, int, int]) -> tuple[int, int, int]:
    """Parse `#RRGGBB`, `RRGGBB`, standard color name, or `(R, G, B)` integer triple."""
    if isinstance(color, str):
        trimmed = color.strip()
        if trimmed.startswith("#"):
            hex_part = trimmed[1:]
            if len(hex_part) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", hex_part):
                raise ValueError(f"Invalid channel color hex string: {color!r}")
            return (int(hex_part[0:2], 16), int(hex_part[2:4], 16), int(hex_part[4:6], 16))
        if len(trimmed) == 6 and re.fullmatch(r"[0-9a-fA-F]{6}", trimmed):
            return (int(trimmed[0:2], 16), int(trimmed[2:4], 16), int(trimmed[4:6], 16))
        named = _NAMED_CHANNEL_COLORS.get(trimmed.lower())
        if named is not None:
            return named
        raise ValueError(f"Invalid channel color: {color!r}")

    raw_color: Any = color
    if isinstance(raw_color, (tuple, list)) and len(raw_color) == 3:
        out: list[int] = []
        for comp in raw_color:
            if isinstance(comp, bool) or not isinstance(comp, (int, np.integer)):
                raise ValueError(f"Invalid RGB channel component {comp!r} in {color!r}")
            ival = int(comp)
            if ival < 0 or ival > 255:
                raise ValueError(f"RGB channel component {ival} out of 0..255 in {color!r}")
            out.append(ival)
        return (out[0], out[1], out[2])

    raise ValueError(f"Invalid channel color: {color!r}")


def set_channel_display(
    imp: ImagePlus,
    channel: int,
    *,
    color: str | tuple[int, int, int] | None = None,
    display_range: tuple[float, float] | None = None,
    name: str | None = None,
) -> ImagePlus:
    """Configure LUT color, display window, and/or name for 0-based `channel` on `imp`."""
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")
    if isinstance(channel, bool) or not isinstance(channel, (int, np.integer)):
        raise ValueError(f"channel must be an integer, got {channel!r}")
    ch_idx = int(channel)
    n_c = max(1, int(imp.n_channels))
    if ch_idx < 0 or ch_idx >= n_c:
        raise IndexError(f"Channel index {ch_idx} out of range for image with {n_c} channels")

    rgb: tuple[int, int, int] | None = None
    if color is not None:
        if imp.image_type == COLOR_RGB:
            raise ValueError("Cannot set per-channel LUT color on an RGB image")
        rgb = _parse_channel_color(color)

    parsed_range: tuple[float, float] | None = None
    if display_range is not None:
        raw_dr: Any = display_range
        if not isinstance(raw_dr, (tuple, list)) or len(raw_dr) != 2:
            raise ValueError(f"display_range must be a (min, max) pair, got {display_range!r}")
        raw_lo, raw_hi = raw_dr
        if isinstance(raw_lo, (bool, np.bool_)) or isinstance(raw_hi, (bool, np.bool_)):
            raise ValueError(f"display_range values must be finite numbers, got {display_range!r}")
        try:
            lo_f = float(raw_lo)
            hi_f = float(raw_hi)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"display_range values must be finite numbers, got {display_range!r}") from exc
        if not (math.isfinite(lo_f) and math.isfinite(hi_f)) or lo_f > hi_f:
            raise ValueError(f"Invalid display_range ({lo_f}, {hi_f}); expected finite lo <= hi")
        parsed_range = (lo_f, hi_f)

    parsed_name: str | None = None
    if name is not None:
        if not isinstance(name, str):
            raise ValueError(f"Channel name must be a string, got {name!r}")
        parsed_name = name.strip() or f"C{ch_idx + 1}"

    if n_c > 1 and not imp.composite and imp.image_type != COLOR_RGB:
        existing_ranges = [(lut.min, lut.max) for lut in imp.luts]
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
        for idx, lut in enumerate(imp.luts):
            if (
                idx < len(existing_ranges)
                and existing_ranges[idx][0] is not None
                and existing_ranges[idx][1] is not None
            ):
                lut.min, lut.max = existing_ranges[idx]

    if rgb is not None:
        cur_lut = imp.luts[ch_idx] if ch_idx < len(imp.luts) else Lut()
        new_lut = composite_image.lut_from_color(rgb)
        if parsed_range is None:
            new_lut.min, new_lut.max = cur_lut.min, cur_lut.max
        imp.luts[ch_idx] = new_lut
        if imp.composite:
            imp.custom_luts = True

    if parsed_range is not None:
        lo_f, hi_f = parsed_range
        if n_c == 1 and not imp.composite:
            if lo_f < hi_f:
                imp.set_display_range(lo_f, hi_f)
            else:
                imp.luts[0].min = lo_f
                imp.luts[0].max = hi_f
        else:
            imp.luts[ch_idx].min = lo_f
            imp.luts[ch_idx].max = hi_f

    if n_c == 1 and not imp.composite and (rgb is not None or parsed_range is not None):
        lut0 = imp.luts[0]
        imp._color_model = Lut(lut0.palette.copy(), min=lut0.min, max=lut0.max)

    if parsed_name is not None:
        existing_names = _resolve_channel_names(imp, None)
        if existing_names is None or len(existing_names) != n_c:
            existing_names = [f"C{i + 1}" for i in range(n_c)]
        else:
            existing_names = list(existing_names)
        existing_names[ch_idx] = parsed_name
        imp.set_prop("OME.ChannelNames", "\n".join(existing_names))
        if imp.stack_size() == 1:
            imp.slice_labels = [existing_names[0]]
            imp.slice_label_prop = existing_names[0]
        else:
            imp.slice_labels = [
                existing_names[c]
                for _t in range(imp.n_frames)
                for _z in range(imp.n_slices)
                for c in range(n_c)
            ]

    return imp


def _build_ome_metadata(
    imp: ImagePlus,
    axes: str,
    *,
    channel_names: Iterable[str | None] | None = None,
) -> dict[str, Any]:
    """Build the OME-XML metadata dictionary consumed by `tifffile.imwrite(..., ome=True)`."""
    meta: dict[str, Any] = {"axes": axes}

    cal = imp.calibration
    if cal is not None:
        x_unit = readers._normalize_unit(cal.unit)
        y_unit = readers._normalize_unit(cal.y_unit if cal.y_unit else cal.unit)
        z_unit = readers._normalize_unit(cal.z_unit if cal.z_unit else cal.unit)

        pw = float(cal.pixel_width)
        ph = float(cal.pixel_height)
        pd = float(cal.pixel_depth)

        has_xy_cal = (
            x_unit != "pixel"
            or y_unit != "pixel"
            or pw != 1.0
            or ph != 1.0
            or pd != 1.0
            or z_unit != "pixel"
        )
        if has_xy_cal:
            if math.isfinite(pw) and pw > 0.0:
                meta["PhysicalSizeX"] = pw
                meta["PhysicalSizeXUnit"] = x_unit
            if math.isfinite(ph) and ph > 0.0:
                meta["PhysicalSizeY"] = ph
                meta["PhysicalSizeYUnit"] = y_unit

        has_z_cal = (
            (imp.n_slices > 1 and (z_unit != "pixel" or pd != 1.0))
            or pd != 1.0
            or (cal.z_unit is not None and z_unit != "pixel")
        )
        if has_z_cal and math.isfinite(pd) and pd > 0.0:
            meta["PhysicalSizeZ"] = pd
            meta["PhysicalSizeZUnit"] = z_unit

        frame_interval = float(cal.frame_interval)
        if math.isfinite(frame_interval) and frame_interval > 0.0:
            meta["TimeIncrement"] = frame_interval
            meta["TimeIncrementUnit"] = _normalize_time_unit(cal.time_unit)

        # Pixel origins are index offsets, distinct from OME Plane stage positions.
        if imp.image_type == COLOR_RGB and any((cal.x_origin, cal.y_origin, cal.z_origin)):
            meta["MapAnnotation"] = {
                "Namespace": _OME_ORIGIN_NAMESPACE,
                "Value": {
                    "x_origin": str(cal.x_origin),
                    "y_origin": str(cal.y_origin),
                    "z_origin": str(cal.z_origin),
                },
            }

    resolved_channels = _resolve_channel_names(imp, channel_names)
    channel_colors = _extract_channel_ome_colors(imp)
    if resolved_channels is not None or channel_colors is not None:
        ch_meta: dict[str, Any] = {}
        if resolved_channels is not None:
            ch_meta["Name"] = resolved_channels
        if channel_colors is not None:
            ch_meta["Color"] = channel_colors
        meta["Channel"] = ch_meta

    return meta


_OME_CHANNEL_RICH_ATTRS: tuple[str, ...] = (
    "AcquisitionMode",
    "ContrastMethod",
    "EmissionWavelength",
    "EmissionWavelengthUnit",
    "ExcitationWavelength",
    "ExcitationWavelengthUnit",
    "Fluor",
    "IlluminationType",
    "NDFilter",
    "PinholeSize",
    "PinholeSizeUnit",
    "PockelCellSetting",
)
_OME_PLANE_ATTRS: tuple[str, ...] = (
    "DeltaT",
    "DeltaTUnit",
    "ExposureTime",
    "ExposureTimeUnit",
    "PositionX",
    "PositionXUnit",
    "PositionY",
    "PositionYUnit",
    "PositionZ",
    "PositionZUnit",
)
_OME_OBJECTIVE_ATTRS: tuple[str, ...] = (
    "Model",
    "Manufacturer",
    "NominalMagnification",
    "CalibratedMagnification",
    "LensNA",
    "Immersion",
    "Correction",
    "WorkingDistance",
    "WorkingDistanceUnit",
    "SerialNumber",
    "LotNumber",
    "Iris",
)


def _load_json_prop(imp: ImagePlus, key: str) -> Any:
    raw = imp.get_prop(key)
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return None


def _has_ome_rich_props(imp: ImagePlus) -> bool:
    return any(
        isinstance(imp.get_prop(k), str) and bool(str(imp.get_prop(k)).strip())
        for k in ("OME.Channels", "OME.Planes", "OME.Objective")
    )


def _format_xml_attr(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, float):
        if not math.isfinite(val):
            return None
        return repr(val)
    text = str(val).strip()
    return text if text else None


def _augment_ome_xml(ome_xml: str, imp: ImagePlus) -> str:
    """Enrich generated OME-XML with `<Channel>`, `<Plane>`, and `<Instrument>/<Objective>` props."""
    ch_meta = _load_json_prop(imp, "OME.Channels")
    plane_meta = _load_json_prop(imp, "OME.Planes")
    obj_meta = _load_json_prop(imp, "OME.Objective")
    if not (
        (isinstance(ch_meta, list) and any(isinstance(c, dict) for c in ch_meta))
        or (isinstance(plane_meta, list) and any(isinstance(p, dict) for p in plane_meta))
        or (isinstance(obj_meta, dict) and bool(obj_meta))
    ):
        return ome_xml

    try:
        root = readers._safe_parse_xml(ome_xml)
    except ET.ParseError:
        return ome_xml

    ns = ""
    if root.tag.startswith("{") and "}" in root.tag:
        ns = root.tag[1 : root.tag.index("}")]
    prefix = f"{{{ns}}}" if ns else ""
    if ns:
        ET.register_namespace("", ns)

    image_el = next((el for el in root if readers._local_tag(el.tag) == "Image"), None)
    pixels_el = (
        next((el for el in image_el if readers._local_tag(el.tag) == "Pixels"), None)
        if image_el is not None
        else None
    )
    if image_el is None or pixels_el is None:
        return ome_xml

    # 1. Enrich <Channel> elements with fluorescence/wavelength/pinhole/mode attributes.
    if isinstance(ch_meta, list):
        ch_elems = [el for el in pixels_el if readers._local_tag(el.tag) == "Channel"]
        for c_idx, ch_el in enumerate(ch_elems):
            if c_idx >= len(ch_meta) or not isinstance(ch_meta[c_idx], dict):
                continue
            entry = ch_meta[c_idx]
            for attr_name in _OME_CHANNEL_RICH_ATTRS:
                if attr_name in entry:
                    fmt = _format_xml_attr(entry[attr_name])
                    if fmt is not None:
                        ch_el.set(attr_name, fmt)
            for fallback_key in ("Name", "Color"):
                if fallback_key not in ch_el.attrib and fallback_key in entry:
                    fmt = _format_xml_attr(entry[fallback_key])
                    if fmt is not None:
                        ch_el.set(fallback_key, fmt)

    # 2. Emit <Plane> elements after <TiffData> for per-plane timestamps/positions/exposures.
    if isinstance(plane_meta, list):
        valid_planes: list[dict[str, str]] = []
        n_c = max(1, int(imp.n_channels))
        n_z = max(1, int(imp.n_slices))
        n_t = max(1, int(imp.n_frames))
        for p_entry in plane_meta:
            if not isinstance(p_entry, dict):
                continue
            try:
                the_c = int(p_entry.get("TheC", 0))
                the_z = int(p_entry.get("TheZ", 0))
                the_t = int(p_entry.get("TheT", 0))
            except (TypeError, ValueError):
                continue
            if not (0 <= the_c < n_c and 0 <= the_z < n_z and 0 <= the_t < n_t):
                continue
            attrs: dict[str, str] = {
                "TheC": str(the_c),
                "TheZ": str(the_z),
                "TheT": str(the_t),
            }
            for attr_name in _OME_PLANE_ATTRS:
                if attr_name in p_entry:
                    fmt = _format_xml_attr(p_entry[attr_name])
                    if fmt is not None:
                        attrs[attr_name] = fmt
            if len(attrs) > 3:
                valid_planes.append(attrs)
        if valid_planes:
            for existing in list(pixels_el):
                if readers._local_tag(existing.tag) == "Plane":
                    pixels_el.remove(existing)
            for attrs in valid_planes:
                ET.SubElement(pixels_el, f"{prefix}Plane", attrs)

    # 3. Emit <Instrument><Objective .../></Instrument> + <InstrumentRef>/<ObjectiveSettings>.
    if isinstance(obj_meta, dict) and obj_meta:
        obj_id = _format_xml_attr(obj_meta.get("ID")) or "Objective:0"
        obj_attrs: dict[str, str] = {"ID": obj_id}
        for attr_name in _OME_OBJECTIVE_ATTRS:
            if attr_name in obj_meta:
                fmt = _format_xml_attr(obj_meta[attr_name])
                if fmt is not None:
                    obj_attrs[attr_name] = fmt
        settings_attrs: dict[str, str] = {"ID": obj_id}
        for s_key in ("RefractiveIndex", "Medium"):
            if s_key in obj_meta:
                fmt = _format_xml_attr(obj_meta[s_key])
                if fmt is not None:
                    settings_attrs[s_key] = fmt

        if len(obj_attrs) > 1 or len(settings_attrs) > 1:
            inst_el = ET.Element(f"{prefix}Instrument", {"ID": "Instrument:0"})
            ET.SubElement(inst_el, f"{prefix}Objective", obj_attrs)
            root_children = list(root)
            img_pos = root_children.index(image_el)
            root.insert(img_pos, inst_el)

            img_children = list(image_el)
            pix_pos = img_children.index(pixels_el)
            image_el.insert(pix_pos, ET.Element(f"{prefix}InstrumentRef", {"ID": "Instrument:0"}))
            image_el.insert(pix_pos + 1, ET.Element(f"{prefix}ObjectiveSettings", settings_attrs))

    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def _stream_ome_tiff(
    imp: ImagePlus,
    out_path: pathlib.Path,
    *,
    compression: str | None,
    channel_names: Iterable[str | None] | None,
) -> None:
    """Stream `imp.planes` plane-by-plane into an OME-TIFF without materializing a 5D buffer."""
    planes = imp.planes
    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c = max(1, int(imp.n_channels))
    h = int(imp.height)
    w = int(imp.width)
    is_rgb = imp.image_type == COLOR_RGB

    np_dtype: np.dtype[Any]
    if is_rgb:
        np_dtype = np.dtype(np.uint8)
        photometric = "rgb"
        samples = 3
        if n_t == 1 and n_z == 1 and n_c == 1:
            shape: tuple[int, ...] = (h, w, 3)
            axes = "YXS"
        elif n_t == 1 and n_c == 1:
            shape = (n_z, h, w, 3)
            axes = "ZYXS"
        elif n_z == 1 and n_c == 1:
            shape = (n_t, h, w, 3)
            axes = "TYXS"
        elif n_c == 1:
            shape = (n_t, n_z, h, w, 3)
            axes = "TZYXS"
        else:
            shape = (n_t, n_z, n_c, h, w, 3)
            axes = "TZCYXS"
        storedshape = (n_t * n_z * n_c, 1, 1, h, w, 3)
    else:
        photometric = "minisblack"
        samples = 1
        if imp.image_type in (GRAY8, COLOR_256):
            np_dtype = np.dtype(np.uint8)
        elif imp.image_type == GRAY16:
            np_dtype = np.dtype(np.uint16)
        elif imp.image_type == GRAY32:
            np_dtype = np.dtype(np.float32)
        else:
            np_dtype = np.dtype(planes.dtype)

        if n_t == 1 and n_z == 1 and n_c == 1:
            shape = (h, w)
            axes = "YX"
        elif n_t == 1 and n_c == 1:
            shape = (n_z, h, w)
            axes = "ZYX"
        else:
            shape = (n_t, n_z, n_c, h, w)
            axes = "TZCYX"
        storedshape = (n_t * n_z * n_c, 1, 1, h, w, 1)

    est_bytes = n_t * n_z * n_c * h * w * np_dtype.itemsize * samples
    use_bigtiff = est_bytes >= _BIGTIFF_THRESHOLD_BYTES
    metadata = _build_ome_metadata(imp, axes, channel_names=channel_names)

    ox = tifffile.OmeXml()
    ox.addimage(np_dtype, shape, storedshape, **metadata)
    ome_xml_bytes = _augment_ome_xml(ox.tostring(declaration=True), imp).encode("utf-8")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    first_plane = True
    with tifffile.TiffWriter(str(out_path), bigtiff=use_bigtiff, ome=False) as tw:
        for t in range(n_t):
            for z in range(n_z):
                for c in range(n_c):
                    raw_plane = np.asarray(planes.plane(t, z, c))
                    if is_rgb:
                        if raw_plane.ndim != 2:
                            raw_plane = raw_plane.reshape(h, w)
                        plane_out = _unpack_rgb(raw_plane)
                    elif raw_plane.dtype != np_dtype:
                        plane_out = np.ascontiguousarray(raw_plane, dtype=np_dtype)
                    else:
                        plane_out = np.ascontiguousarray(raw_plane)
                    tw.write(
                        plane_out,
                        photometric=photometric,
                        compression=compression,
                        description=ome_xml_bytes if first_plane else None,
                        metadata=None,
                    )
                    first_plane = False


def save_ome_tiff(
    imp: ImagePlus,
    path: str | os.PathLike[str],
    *,
    compression: str | None = None,
    channel_names: Iterable[str | None] | None = None,
) -> pathlib.Path:
    """Save an `ImagePlus` as an OME-TIFF preserving pixels, hyperstack axes, and calibration.

    Supports 2D planes, 3D stacks, and 5D `(T, Z, C, Y, X)` hyperstacks across `uint8`,
    `uint16`, `float32`, and 24-bit RGB, including lazy `VirtualImagePlus` instances.

    Parameters
    ----------
    imp:
        Source `ImagePlus` (or `VirtualImagePlus`).
    path:
        Destination `.ome.tif` / `.ome.tiff` file path.
    compression:
        Optional TIFF compression codec: `None` / `"uncompressed"` (default),
        `"zlib"` / `"deflate"`, or `"lzw"` (requires optional `imagecodecs` package;
        install with `pip install "fijera[codecs]"`).
    channel_names:
        Optional sequence of per-channel names. When omitted, channel names are inherited
        from `imp.get_prop("OME.ChannelNames")` or repeating channel `slice_labels` if present.

    Returns
    -------
    pathlib.Path
        The path written on disk.
    """
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")

    comp = _normalize_compression(compression)
    if comp in _CODEC_REQUIRED_COMPRESSIONS:
        try:
            importlib.import_module("imagecodecs")
        except ImportError as exc:
            raise _missing_codecs_error(comp) from exc

    out_path = pathlib.Path(path)
    if not isinstance(imp.planes, ArrayPlanes):
        try:
            _stream_ome_tiff(
                imp,
                out_path,
                compression=comp,
                channel_names=channel_names,
            )
        except (KeyError, ValueError, ImportError) as exc:
            if comp is not None and "imagecodecs" in str(exc).lower():
                raise _missing_codecs_error(comp) from exc
            raise
        return out_path

    data, axes, photometric = _prepare_ome_array(imp)
    metadata = _build_ome_metadata(imp, axes, channel_names=channel_names)
    use_bigtiff = data.nbytes >= _BIGTIFF_THRESHOLD_BYTES
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        if _has_ome_rich_props(imp):
            is_rgb = imp.image_type == COLOR_RGB
            samples = 3 if is_rgb else 1
            h = int(imp.height)
            w = int(imp.width)
            n_pages = (
                math.prod(data.shape[:-3]) if is_rgb else math.prod(data.shape[:-2])
            )
            ox = tifffile.OmeXml()
            ox.addimage(
                data.dtype,
                data.shape,
                (int(n_pages), 1, 1, h, w, samples),
                **metadata,
            )
            ome_xml_bytes = _augment_ome_xml(
                ox.tostring(declaration=True), imp
            ).encode("utf-8")
            tifffile.imwrite(
                str(out_path),
                data,
                ome=False,
                bigtiff=use_bigtiff,
                photometric=photometric,
                compression=comp,
                description=ome_xml_bytes,
                metadata=None,
            )
        else:
            tifffile.imwrite(
                str(out_path),
                data,
                ome=True,
                bigtiff=use_bigtiff,
                photometric=photometric,
                compression=comp,
                metadata=metadata,
            )
    except (KeyError, ValueError, ImportError) as exc:
        if comp is not None and "imagecodecs" in str(exc).lower():
            raise _missing_codecs_error(comp) from exc
        raise

    return out_path


def _ome_label_metadata(ndim: int, metadata: Mapping[str, Any] | None) -> dict[str, Any]:
    """Map Napari layer transforms and nested calibration to OME spatial axes."""
    fields = dict(metadata or {})
    inner = fields.get("metadata")
    if isinstance(inner, Mapping):
        fields = {**inner, **fields}
    axes = {2: "YX", 3: "ZYX", 4: "TZYX", 5: "TZCYX"}[ndim]
    hint = str(fields.get("axes", "")).upper()
    if (
        len(hint) == ndim and hint.endswith("YX")
        and len(set(hint)) == ndim and set(hint) <= set("TZCYX")
    ):
        axes = hint
    ome: dict[str, Any] = {"axes": axes}
    if fields.get("name"):
        ome["Name"] = str(fields["name"])

    steps: dict[str, Any] = {}
    if fields.get("scale") is not None:
        scale = tuple(fields["scale"])
        # A spatial-only scale omits time and logical channels.
        spatial = "".join(axis for axis in axes if axis in "ZYX")
        scale_axes = axes if len(scale) == ndim else spatial[-len(scale):]
        if len(scale) < 2 or len(scale_axes) != len(scale):
            raise ValueError(f"Label scale {scale!r} does not match axes {axes}")
        steps = dict(zip(scale_axes, scale, strict=True))

    for axis, key in (("X", "pixel_width"), ("Y", "pixel_height"), ("Z", "pixel_depth")):
        unit = fields.get(f"{axis.lower()}_unit") or fields.get("unit")
        size = steps.get(axis, fields.get(key))
        if size is None and unit and axis in axes:
            size = 1.0
        if size is not None:
            step = readers._parse_positive_float(size)
            if step is None:
                raise ValueError(f"Label scale for {axis} must be finite and positive")
            ome[f"PhysicalSize{axis}"] = step
            ome[f"PhysicalSize{axis}Unit"] = readers._normalize_unit(unit)
    return ome


def save_ome_tiff_labels(
    labels: np.ndarray,
    path: str | os.PathLike[str],
    *,
    metadata: Mapping[str, Any] | None = None,
    compression: str | None = None,
) -> pathlib.Path:
    """Write integer labels directly, narrowing 64-bit IDs only when lossless in OME.

    Accept Napari layer metadata including scale and unit. The default axes are
    YX, ZYX, TZYX or TZCYX, unless the layer specifies its own axis order.
    """
    data = np.asarray(labels)
    if data.dtype.kind not in "iu":
        raise ValueError(f"OME-TIFF labels require an integer dtype, got {data.dtype}")
    if not 2 <= data.ndim <= 5 or not data.size:
        raise ValueError(f"OME-TIFF labels require a nonempty 2D to 5D array, got {data.shape}")

    if data.dtype.itemsize > 4:
        low, high = int(data.min()), int(data.max())
        if low >= 0 and high <= np.iinfo(np.uint32).max:
            data = data.astype(np.uint32)
        elif low >= np.iinfo(np.int32).min and high <= np.iinfo(np.int32).max:
            data = data.astype(np.int32)
        else:
            raise ValueError(
                f"Label IDs [{low}, {high}] cannot be stored losslessly as 32-bit OME-TIFF "
                "integers. Use OME-Zarr (save_ome_zarr_labels) to preserve the IDs."
            )

    ome = _ome_label_metadata(data.ndim, metadata)
    comp = _normalize_compression(compression)
    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        out_path, data, ome=True, photometric="minisblack", metadata=ome,
        compression=comp, bigtiff=data.nbytes >= _BIGTIFF_THRESHOLD_BYTES,
    )
    return out_path


def _default_output_name(imp: ImagePlus) -> str:
    title = (imp.title or "Untitled").strip() or "Untitled"
    lower = title.lower()
    if lower.endswith((".ome.tif", ".ome.tiff")):
        return title
    for ext in (".tiff", ".tif", ".png", ".jpg", ".jpeg", ".bmp", ".npy", ".npz"):
        if lower.endswith(ext):
            title = title[: -len(ext)]
            break
    return f"{title}.ome.tif"


class OmeTiffWriter:
    """Cleanroom Layer-B command for `Save as OME-TIFF` (`"OME-TIFF..."`)."""

    def run(self, arg: str = "") -> None:
        global _default_compression

        imp = IJ.get_image()
        if imp is None:
            return

        opts = macro.get_options()
        raw_arg: Any = arg
        if opts is None and isinstance(raw_arg, str) and raw_arg.strip():
            save_ome_tiff(imp, raw_arg.strip())
            return

        gd = GenericDialog("Save as OME-TIFF")
        gd.add_file_field("Save:", _default_output_name(imp))
        gd.add_choice("Compression:", COMPRESSION_CHOICES, _default_compression)
        gd.show_dialog()
        if gd.was_canceled:
            return

        save_path = gd.get_next_string().strip()
        comp_choice = gd.get_next_choice().strip()

        if not IJ.is_macro() and comp_choice in COMPRESSION_CHOICES:
            _default_compression = comp_choice

        if not save_path:
            IJ.error("Save as OME-TIFF", "No output file path specified.")
            return

        save_ome_tiff(imp, save_path, compression=comp_choice)


def install(menus=None) -> None:
    """Register `"OME-TIFF..."` into `executer.COMMANDS`.

    When `menus` is supplied (`MainWindow` menu build), only register if `"OME-TIFF..."`
    already exists on `menus.get_commands()`, so a bare IJ1 menu bar gains neither an
    invented menu row nor an unshown registration (`invented == 0`). When `menus is None`
    (headless / CLI / workflow installation), register unconditionally.
    """
    if menus is not None and hasattr(menus, "get_commands"):
        cmds = menus.get_commands()
        if not isinstance(cmds, dict) or COMMAND_LABEL not in cmds:
            return
    from pyfiji.ij1 import executer

    executer.DERIVED_FROM.pop(COMMAND_LABEL, None)
    executer.register(COMMAND_LABEL, OmeTiffWriter, "")


# --------------------------------------------------------------------------
# Bioimaging volume & NumPy writers (NIfTI-1, MRC2014/CCP4, NRRD, NPY/NPZ)
# --------------------------------------------------------------------------
_ANGSTROM_SCALE_FROM_UNIT: dict[str, float] = {
    "pm": 1e-2,
    "picometer": 1e-2,
    "picometers": 1e-2,
    "picometre": 1e-2,
    "picometres": 1e-2,
    "å": 1.0,
    "\u212b": 1.0,
    "a": 1.0,
    "angstrom": 1.0,
    "angstroms": 1.0,
    "pixel": 1.0,
    "pixels": 1.0,
    "px": 1.0,
    "nm": 10.0,
    "nanometer": 10.0,
    "nanometers": 10.0,
    "nanometre": 10.0,
    "nanometres": 10.0,
    "µm": 1e4,
    "\u03bcm": 1e4,
    "um": 1e4,
    "micron": 1e4,
    "microns": 1e4,
    "micrometer": 1e4,
    "micrometers": 1e4,
    "micrometre": 1e4,
    "micrometres": 1e4,
    "mm": 1e7,
    "millimeter": 1e7,
    "millimeters": 1e7,
    "millimetre": 1e7,
    "millimetres": 1e7,
    "cm": 1e8,
    "centimeter": 1e8,
    "centimeters": 1e8,
    "centimetre": 1e8,
    "centimetres": 1e8,
    "in": 2.54e8,
    "inch": 2.54e8,
    "inches": 2.54e8,
    "m": 1e10,
    "meter": 1e10,
    "meters": 1e10,
    "metre": 1e10,
    "metres": 1e10,
    "km": 1e13,
    "kilometer": 1e13,
    "kilometers": 1e13,
    "kilometre": 1e13,
    "kilometres": 1e13,
}

_NIFTI_CODE_FROM_DTYPE: dict[np.dtype, tuple[int, int]] = {
    np.dtype(np.uint8): (2, 8),
    np.dtype(np.int16): (4, 16),
    np.dtype(np.int32): (8, 32),
    np.dtype(np.float32): (16, 32),
    np.dtype(np.float64): (64, 64),
    np.dtype(np.int8): (256, 8),
    np.dtype(np.uint16): (512, 16),
}

_NRRD_TYPE_FROM_DTYPE: dict[np.dtype, str] = {
    np.dtype(np.int8): "int8",
    np.dtype(np.uint8): "uint8",
    np.dtype(np.int16): "int16",
    np.dtype(np.uint16): "uint16",
    np.dtype(np.int32): "int32",
    np.dtype(np.uint32): "uint32",
    np.dtype(np.int64): "int64",
    np.dtype(np.uint64): "uint64",
    np.dtype(np.float32): "float",
    np.dtype(np.float64): "double",
}


def _extract_calibration_dict(imp: ImagePlus) -> dict[str, Any] | None:
    cal = imp.calibration
    if cal is None:
        return None
    has_spatial = bool(cal.scaled())
    has_temporal = float(cal.frame_interval) > 0.0
    if not has_spatial and not has_temporal:
        return None
    return {
        "has_spatial": has_spatial,
        "has_temporal": has_temporal,
        "pw": float(cal.pixel_width) if cal.pixel_width > 0.0 else 1.0,
        "ph": float(cal.pixel_height) if cal.pixel_height > 0.0 else 1.0,
        "pd": float(cal.pixel_depth) if cal.pixel_depth > 0.0 else 1.0,
        "unit": readers._normalize_unit(cal.unit),
        "y_unit": readers._normalize_unit(cal.y_unit) if cal.y_unit else None,
        "z_unit": readers._normalize_unit(cal.z_unit) if cal.z_unit else None,
        "dt": float(cal.frame_interval) if has_temporal else 0.0,
        "time_unit": cal.time_unit or "sec",
    }


def _coerce_volume_input(
    imp_or_arr: ImagePlus | np.ndarray,
    *,
    allow_rgb: bool = False,
) -> tuple[np.ndarray, str, dict[str, Any] | None]:
    """Normalize an `ImagePlus` or `np.ndarray` into `(array, axes, cal_info)`."""
    if isinstance(imp_or_arr, ImagePlus):
        arr5d = _extract_5d_planes(imp_or_arr)
        n_t, n_z, n_c, _h, _w = arr5d.shape
        cal_info = _extract_calibration_dict(imp_or_arr)

        if imp_or_arr.image_type == COLOR_RGB:
            if not allow_rgb:
                raise ValueError("RGB ImagePlus cannot be written directly as a scalar volume")
            rgb5d = _unpack_rgb(arr5d)  # (nT, nZ, nC, H, W, 3) uint8
            if n_t == 1 and n_z == 1 and n_c == 1:
                return np.ascontiguousarray(rgb5d[0, 0, 0]), "YXS", cal_info
            if n_t == 1 and n_c == 1:
                return np.ascontiguousarray(rgb5d[0, :, 0]), "ZYXS", cal_info
            if n_c == 1:
                return np.ascontiguousarray(rgb5d[:, :, 0]), "TZYXS", cal_info
            return np.ascontiguousarray(rgb5d), "TZCYXS", cal_info

        if imp_or_arr.image_type in (GRAY8, COLOR_256) and arr5d.dtype != np.uint8:
            arr5d = np.ascontiguousarray(arr5d, dtype=np.uint8)
        elif imp_or_arr.image_type == GRAY16 and arr5d.dtype != np.uint16:
            arr5d = np.ascontiguousarray(arr5d, dtype=np.uint16)
        elif imp_or_arr.image_type == GRAY32 and arr5d.dtype != np.float32:
            arr5d = np.ascontiguousarray(arr5d, dtype=np.float32)

        if n_t == 1 and n_z == 1 and n_c == 1:
            return np.ascontiguousarray(arr5d[0, 0, 0]), "YX", cal_info
        if n_t == 1 and n_c == 1:
            return np.ascontiguousarray(arr5d[0, :, 0]), "ZYX", cal_info
        if n_c == 1:
            return np.ascontiguousarray(arr5d[:, :, 0]), "TZYX", cal_info
        # Multi-channel: transpose (T, Z, C, Y, X) -> (C, T, Z, Y, X) so X,Y,Z,T,C matches volume formats.
        ctzyx = np.ascontiguousarray(np.transpose(arr5d, (2, 0, 1, 3, 4)))
        return ctzyx, "CTZYX", cal_info

    arr = np.asarray(imp_or_arr)
    if arr.ndim < 1:
        raise ValueError(f"Expected at least 1D array, got shape {arr.shape}")
    default_axes = {1: "X", 2: "YX", 3: "ZYX", 4: "TZYX", 5: "CTZYX"}.get(arr.ndim, "")
    return arr, default_axes, None


def _nifti_unit_codes(cal_info: dict[str, Any] | None) -> tuple[int, float, int]:
    """Return `(xyzt_units_byte, spatial_scale, temporal_code)` for NIfTI-1."""
    if cal_info is None:
        return 0, 1.0, 0

    spatial_code = 0
    spatial_scale = 1.0
    if cal_info["has_spatial"]:
        u = cal_info["unit"].strip().lower()
        if u in ("km", "kilometer", "kilometers", "kilometre", "kilometres"):
            spatial_code, spatial_scale = 1, 1000.0
        elif u in ("m", "meter", "meters", "metre", "metres"):
            spatial_code, spatial_scale = 1, 1.0
        elif u in ("mm", "millimeter", "millimeters", "millimetre", "millimetres"):
            spatial_code, spatial_scale = 2, 1.0
        elif u in ("cm", "centimeter", "centimeters", "centimetre", "centimetres"):
            spatial_code, spatial_scale = 2, 10.0
        elif u in ("in", "inch", "inches"):
            spatial_code, spatial_scale = 2, 25.4
        elif u in (
            "µm", "\u03bcm", "um", "micron", "microns",
            "micrometer", "micrometers", "micrometre", "micrometres",
        ):
            spatial_code, spatial_scale = 3, 1.0
        elif u in ("nm", "nanometer", "nanometers", "nanometre", "nanometres"):
            spatial_code, spatial_scale = 3, 1e-3
        elif u in ("å", "\u212b", "a", "angstrom", "angstroms"):
            spatial_code, spatial_scale = 3, 1e-4
        elif u in ("pm", "picometer", "picometers", "picometre", "picometres"):
            spatial_code, spatial_scale = 3, 1e-6

    temporal_code = 0
    if cal_info["has_temporal"]:
        tu = _normalize_time_unit(cal_info["time_unit"]).lower()
        if tu in ("s", "sec", "second", "seconds"):
            temporal_code = 8
        elif tu in ("ms", "msec", "millisecond", "milliseconds"):
            temporal_code = 16
        elif tu in ("µs", "\u03bcs", "us", "usec", "microsecond", "microseconds"):
            temporal_code = 24
        elif tu == "hz":
            temporal_code = 32
        elif tu == "ppm":
            temporal_code = 40
        elif tu == "rad/s":
            temporal_code = 48
        else:
            temporal_code = 8

    return (spatial_code & 0x07) | (temporal_code & 0x38), spatial_scale, temporal_code


def save_nifti(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
    *,
    compress: bool | None = None,
) -> pathlib.Path:
    """Save an `ImagePlus` or NumPy array as a NIfTI-1 (`.nii` or `.nii.gz`) file."""
    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    use_gzip = out_path.name.lower().endswith(".nii.gz") if compress is None else bool(compress)

    arr, _axes, cal_info = _coerce_volume_input(imp_or_arr, allow_rgb=False)
    if arr.ndim < 2 or arr.ndim > 5:
        raise ValueError(f"NIfTI-1 writer supports 2D..5D volumes, got shape {arr.shape}")

    if arr.dtype == np.bool_:
        arr = np.where(arr, np.uint8(255), np.uint8(0))
    elif np.dtype(arr.dtype.newbyteorder("=")) not in _NIFTI_CODE_FROM_DTYPE:
        arr = arr.astype(np.float32)

    native_dt = np.dtype(arr.dtype.newbyteorder("="))
    datatype_code, bitpix = _NIFTI_CODE_FROM_DTYPE[native_dt]

    # NIfTI dim[1..ndim] is fastest-to-slowest (X, Y, Z, T, C) -> reversed C-order shape.
    dims_xyz = [int(d) for d in reversed(arr.shape)]
    dim_arr = [arr.ndim] + dims_xyz + [1] * (7 - len(dims_xyz))

    xyzt_units, spatial_scale, _ = _nifti_unit_codes(cal_info)
    pixdim = [1.0] * 8
    if cal_info is not None:
        if cal_info["has_spatial"]:
            pw = float(cal_info["pw"])
            ph = float(cal_info["ph"])
            pd = float(cal_info["pd"])
            if isinstance(imp_or_arr, ImagePlus) and imp_or_arr.calibration is not None:
                from pyfiji.ext import volumes as _volumes

                (raw_pd, raw_ph, raw_pw), _ = _volumes._spatial_calibration(
                    imp_or_arr.calibration, z_active=_volumes._has_spatial_z(imp_or_arr)
                )
                pw = raw_pw if (math.isfinite(raw_pw) and raw_pw > 0.0) else 1.0
                ph = raw_ph if (math.isfinite(raw_ph) and raw_ph > 0.0) else 1.0
                pd = raw_pd if (math.isfinite(raw_pd) and raw_pd > 0.0) else 1.0
            pixdim[1] = pw * spatial_scale
            pixdim[2] = ph * spatial_scale
            pixdim[3] = pd * spatial_scale if arr.ndim >= 3 else 0.0
        if cal_info["has_temporal"] and arr.ndim >= 4:
            pixdim[4] = cal_info["dt"]
        else:
            pixdim[4] = 0.0
    else:
        for i in range(arr.ndim):
            pixdim[i + 1] = 1.0
        for i in range(arr.ndim, 7):
            pixdim[i + 1] = 0.0

    hdr = bytearray(348)
    struct.pack_into("<i", hdr, 0, 348)
    struct.pack_into("<h", hdr, 38, ord("r"))
    struct.pack_into("<8h", hdr, 40, *dim_arr)
    struct.pack_into("<hh", hdr, 70, datatype_code, bitpix)
    struct.pack_into("<8f", hdr, 76, *pixdim)
    struct.pack_into("<fff", hdr, 108, 352.0, 1.0, 0.0)
    hdr[123] = xyzt_units & 0xFF
    hdr[344:348] = b"n+1\x00"

    le_dt = native_dt.newbyteorder("<")
    data_bytes = np.ascontiguousarray(arr, dtype=le_dt).tobytes()
    payload = bytes(hdr) + b"\x00\x00\x00\x00" + data_bytes

    if use_gzip:
        with gzip.open(out_path, "wb") as gz:
            gz.write(payload)
    else:
        out_path.write_bytes(payload)
    return out_path


def save_mrc(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
) -> pathlib.Path:
    """Save an `ImagePlus` or 2D/3D NumPy array as an MRC2014 / CCP4 (`.mrc`, `.map`) map."""
    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    arr, _axes, cal_info = _coerce_volume_input(imp_or_arr, allow_rgb=False)
    if arr.ndim == 2:
        arr3d = arr[None, :, :]
    elif arr.ndim == 3:
        arr3d = arr
    elif arr.ndim == 4 and arr.shape[1] == 1:
        arr3d = arr[:, 0, :, :]
    else:
        raise ValueError(f"MRC writer supports 2D or 3D volumes, got shape {arr.shape}")

    nz, ny, nx = (int(arr3d.shape[0]), int(arr3d.shape[1]), int(arr3d.shape[2]))
    native_dt = np.dtype(arr3d.dtype.newbyteorder("="))
    if native_dt == np.dtype(np.int8):
        mode = 0
    elif native_dt == np.dtype(np.int16):
        mode = 1
    elif native_dt == np.dtype(np.float32):
        mode = 2
    elif native_dt == np.dtype(np.uint16):
        mode = 6
    elif native_dt == np.dtype(np.uint8):
        arr3d = arr3d.astype(np.uint16)
        native_dt = np.dtype(np.uint16)
        mode = 6
    elif native_dt == np.dtype(np.bool_):
        arr3d = np.where(arr3d, np.uint16(255), np.uint16(0))
        native_dt = np.dtype(np.uint16)
        mode = 6
    else:
        arr3d = arr3d.astype(np.float32)
        native_dt = np.dtype(np.float32)
        mode = 2

    arr_f64 = arr3d.astype(np.float64, copy=False)
    finite_mask = np.isfinite(arr_f64)
    if np.any(finite_mask):
        vals = arr_f64[finite_mask]
        dmin = float(np.min(vals))
        dmax = float(np.max(vals))
        dmean = float(np.mean(vals))
        rms = float(np.std(vals))
    else:
        dmin = dmax = dmean = rms = 0.0

    cella_x = cella_y = cella_z = 0.0
    if cal_info is not None and cal_info["has_spatial"]:
        from pyfiji.ext import volumes as _volumes

        pw = float(cal_info["pw"])
        ph = float(cal_info["ph"])
        pd = float(cal_info["pd"])
        if isinstance(imp_or_arr, ImagePlus) and imp_or_arr.calibration is not None:
            (raw_pd, raw_ph, raw_pw), norm_unit = _volumes._spatial_calibration(
                imp_or_arr.calibration, z_active=_volumes._has_spatial_z(imp_or_arr)
            )
            pw = raw_pw if (math.isfinite(raw_pw) and raw_pw > 0.0) else 1.0
            ph = raw_ph if (math.isfinite(raw_ph) and raw_ph > 0.0) else 1.0
            pd = raw_pd if (math.isfinite(raw_pd) and raw_pd > 0.0) else 1.0
        else:
            norm_unit = _volumes._normalize_unit(cal_info["unit"])
        if norm_unit == "pixel":
            scale_a = 1.0
        elif norm_unit in _volumes._LENGTH_IN_PM:
            scale_a = _volumes._LENGTH_IN_PM[norm_unit] / _volumes._LENGTH_IN_PM["Å"]
        else:
            raise ValueError(f"Unsupported spatial unit for MRC2014 cella header: {norm_unit!r}")
        cella_x = float(pw * scale_a * nx)
        cella_y = float(ph * scale_a * ny)
        cella_z = float(pd * scale_a * nz)

    hdr = bytearray(1024)
    struct.pack_into("<4i", hdr, 0, nx, ny, nz, mode)
    struct.pack_into("<3i", hdr, 16, 0, 0, 0)
    struct.pack_into("<3i", hdr, 28, nx, ny, nz)
    struct.pack_into("<3f", hdr, 40, cella_x, cella_y, cella_z)
    struct.pack_into("<3f", hdr, 52, 90.0, 90.0, 90.0)
    struct.pack_into("<3i", hdr, 64, 1, 2, 3)
    struct.pack_into("<3f", hdr, 76, dmin, dmax, dmean)
    struct.pack_into("<2i", hdr, 88, 0, 0)
    hdr[104:108] = b"MRC "
    struct.pack_into("<i", hdr, 108, 20140)
    hdr[208:212] = b"MAP "
    hdr[212:216] = b"\x44\x41\x00\x00"
    struct.pack_into("<f", hdr, 216, rms)

    le_dt = native_dt.newbyteorder("<")
    data_bytes = np.ascontiguousarray(arr3d, dtype=le_dt).tobytes()
    out_path.write_bytes(bytes(hdr) + data_bytes)
    return out_path


def save_nrrd(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
    *,
    encoding: str = "raw",
) -> pathlib.Path:
    """Save an `ImagePlus` or NumPy array as an NRRD (`NRRD0004`, `.nrrd`) file."""
    enc = str(encoding).strip().lower()
    if enc == "gz":
        enc = "gzip"
    elif enc in ("txt", "text"):
        enc = "ascii"
    if enc not in ("raw", "gzip", "ascii"):
        raise ValueError(f"Unsupported NRRD encoding {encoding!r}; expected 'raw', 'gzip', or 'ascii'")

    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    arr, axes, cal_info = _coerce_volume_input(imp_or_arr, allow_rgb=True)
    if arr.dtype == np.bool_:
        arr = np.where(arr, np.uint8(255), np.uint8(0))
    elif np.dtype(arr.dtype.newbyteorder("=")) not in _NRRD_TYPE_FROM_DTYPE:
        arr = arr.astype(np.float32)

    native_dt = np.dtype(arr.dtype.newbyteorder("="))
    nrrd_type = _NRRD_TYPE_FROM_DTYPE[native_dt]

    # NRRD lists dimensions fastest-to-slowest (reversed relative to C-order shape).
    nrrd_sizes = [int(d) for d in reversed(arr.shape)]
    nrrd_axes = list(reversed(axes)) if len(axes) == arr.ndim else []

    lines = [
        "NRRD0004",
        f"type: {nrrd_type}",
        f"dimension: {arr.ndim}",
        f"sizes: {' '.join(str(d) for d in nrrd_sizes)}",
    ]
    if enc != "ascii" and native_dt.itemsize > 1:
        lines.append("endian: little")
    lines.append(f"encoding: {enc}")

    if nrrd_axes:
        kind_map = {
            "X": "domain",
            "Y": "domain",
            "Z": "domain",
            "T": "time",
            "C": "list",
            "S": "RGB-color",
        }
        lines.append("kinds: " + " ".join(kind_map.get(ax, "domain") for ax in nrrd_axes))

    if cal_info is not None and nrrd_axes:
        spacings_toks: list[str] = []
        unit_toks: list[str] = []
        for ax in nrrd_axes:
            if ax == "X" and cal_info["has_spatial"]:
                spacings_toks.append(repr(cal_info["pw"]))
                unit_toks.append(f'"{cal_info["unit"]}"')
            elif ax == "Y" and cal_info["has_spatial"]:
                spacings_toks.append(repr(cal_info["ph"]))
                unit_toks.append(f'"{cal_info["y_unit"] or cal_info["unit"]}"')
            elif ax == "Z" and cal_info["has_spatial"]:
                spacings_toks.append(repr(cal_info["pd"]))
                unit_toks.append(f'"{cal_info["z_unit"] or cal_info["unit"]}"')
            elif ax == "T" and cal_info["has_temporal"]:
                spacings_toks.append(repr(cal_info["dt"]))
                unit_toks.append(f'"{cal_info["time_unit"]}"')
            else:
                spacings_toks.append("nan")
                unit_toks.append('""')
        lines.append("spacings: " + " ".join(spacings_toks))
        lines.append("space units: " + " ".join(unit_toks))

    header_bytes = ("\n".join(lines) + "\n\n").encode("utf-8")

    if enc == "raw":
        le_dt = native_dt.newbyteorder("<")
        payload = np.ascontiguousarray(arr, dtype=le_dt).tobytes()
    elif enc == "gzip":
        le_dt = native_dt.newbyteorder("<")
        payload = gzip.compress(np.ascontiguousarray(arr, dtype=le_dt).tobytes())
    else:
        flat = np.ascontiguousarray(arr, dtype=native_dt).ravel()
        if np.issubdtype(native_dt, np.floating):
            text = " ".join(repr(float(v)) for v in flat)
        else:
            text = " ".join(str(int(v)) for v in flat)
        payload = (text + "\n").encode("ascii")

    out_path.write_bytes(header_bytes + payload)
    return out_path


def save_numpy(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
    *,
    compressed: bool = False,
) -> pathlib.Path:
    """Save an `ImagePlus` or NumPy array as `.npy` or `.npz` (optionally compressed)."""
    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lower = out_path.name.lower()

    arr, axes, cal_info = _coerce_volume_input(imp_or_arr, allow_rgb=True)
    if axes == "CTZYX" and arr.ndim == 5:
        arr = np.ascontiguousarray(np.transpose(arr, (1, 2, 0, 3, 4)))
        axes = "TZCYX"
    if lower.endswith(".npz") or compressed:
        payload: dict[str, Any] = {"data": arr}
        if cal_info is not None:
            payload["__pyfiji_pixel_sizes__"] = np.array(
                [cal_info["pw"], cal_info["ph"], cal_info["pd"], cal_info["dt"]],
                dtype=np.float64,
            )
            payload["__pyfiji_units__"] = np.array(
                [
                    cal_info["unit"],
                    cal_info["y_unit"] or "",
                    cal_info["z_unit"] or "",
                    cal_info["time_unit"] if cal_info["has_temporal"] else "",
                ]
            )
        if axes and (
            "S" in axes
            or (arr.ndim == 4 and axes != "ZCYX")
            or (arr.ndim == 5 and axes != "TZCYX")
        ):
            payload["__pyfiji_axes__"] = np.array(list(axes))
        saver = np.savez_compressed if compressed else np.savez
        with open(out_path, "wb") as fh:
            saver(fh, **payload)
    else:
        with open(out_path, "wb") as fh:
            np.save(fh, arr, allow_pickle=False)
    return out_path
