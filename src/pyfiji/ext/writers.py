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

import importlib
import os
import pathlib
import sys
from collections.abc import Iterable
from typing import Any

import numpy as np
import tifffile

from pyfiji.ext import readers
from pyfiji.ij1 import executer, macro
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

__all__ = [
    "COMMAND_LABEL",
    "COMPRESSION_CHOICES",
    "OmeTiffWriter",
    "install",
    "save_ome_tiff",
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

#: Session-sticky default compression choice for interactive `Save as OME-TIFF` dialogs.
_default_compression: str = "Uncompressed"


def _missing_codecs_error(compression: str) -> ImportError:
    return ImportError(
        f"Writing {compression.upper()}-compressed OME-TIFF files requires the optional "
        "`imagecodecs` package, which is not installed. Install codec support with:\n"
        '    pip install "pyfiji[codecs]"\n'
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


def _unpack_rgb(arr: np.ndarray) -> np.ndarray:
    """Unpack `0xFFRRGGBB` `uint32` pixel buffer to contiguous `(..., 3)` `uint8` RGB."""
    if arr.dtype == np.uint32 and arr.strides[-1] == arr.itemsize:
        bytes_view = arr.view(np.uint8).reshape(*arr.shape, 4)
        if sys.byteorder == "little":
            return np.ascontiguousarray(bytes_view[..., 2::-1])
        return np.ascontiguousarray(bytes_view[..., 1:4])
    packed = np.asarray(arr, dtype=np.uint32)
    r = ((packed >> 16) & 0xFF).astype(np.uint8)
    g = ((packed >> 8) & 0xFF).astype(np.uint8)
    b = (packed & 0xFF).astype(np.uint8)
    return np.ascontiguousarray(np.stack((r, g, b), axis=-1))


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
    n_t, n_z, n_c, h, w = arr5d.shape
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
        # Multi-channel RGB stack: flatten C into Z so each RGB frame keeps SamplesPerPixel=3.
        return np.ascontiguousarray(rgb5d.reshape(n_t, n_z * n_c, h, w, 3)), "TZYXS", "rgb"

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
    expected_count = 1 if imp.image_type == COLOR_RGB else max(1, int(imp.n_channels))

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
            if pw > 0.0:
                meta["PhysicalSizeX"] = pw
                meta["PhysicalSizeXUnit"] = x_unit
            if ph > 0.0:
                meta["PhysicalSizeY"] = ph
                meta["PhysicalSizeYUnit"] = y_unit

        has_z_cal = (
            (imp.n_slices > 1 and (z_unit != "pixel" or pd != 1.0))
            or pd != 1.0
            or (cal.z_unit is not None and z_unit != "pixel")
        )
        if has_z_cal and pd > 0.0:
            meta["PhysicalSizeZ"] = pd
            meta["PhysicalSizeZUnit"] = z_unit

        frame_interval = float(cal.frame_interval)
        if frame_interval > 0.0:
            meta["TimeIncrement"] = frame_interval
            meta["TimeIncrementUnit"] = _normalize_time_unit(cal.time_unit)

    resolved_channels = _resolve_channel_names(imp, channel_names)
    if resolved_channels is not None:
        meta["Channel"] = {"Name": resolved_channels}

    return meta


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
        install with `pip install "pyfiji[codecs]"`).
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
    data, axes, photometric = _prepare_ome_array(imp)
    metadata = _build_ome_metadata(imp, axes, channel_names=channel_names)
    use_bigtiff = data.nbytes >= _BIGTIFF_THRESHOLD_BYTES

    try:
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
        if opts is None and isinstance(arg, str) and arg.strip():
            save_ome_tiff(imp, arg.strip())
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
    executer.DERIVED_FROM.pop(COMMAND_LABEL, None)
    executer.register(COMMAND_LABEL, OmeTiffWriter, "")
