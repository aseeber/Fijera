"""NOT A TRANSCRIPTION — Layer-B microscope & scientific image readers wired into Opener's HandleExtraFileTypes seam.

This module sits on the extension side of PyFiji's one-way import boundary:
`pyfiji.ij1.opener` never imports `pyfiji.ext`. Calling `install()` registers:

1. `open_extra` into `opener.register_extra_reader(...)` (the `HandleExtraFileTypes`
   fallback seam), enabling GUI `File > Open...`, GUI Drag-and-Drop, `IJ.open()`,
   `IJ.openImage()`, `FolderOpener`, and CLI `--open` to open:
   - Built-in formats (using baseline dependencies `numpy` and `Pillow`):
     `.npy`, `.npz`, `.bmp`, `.dib`, `.webp`
   - Optional vendor microscope formats (lazy-imported; install `fijera[formats]`):
     `.nd2` (Nikon via `nd2`), `.czi` (Zeiss via `pylibCZIrw` or `czifile`),
     `.lif` (Leica via `readlif`), `.ome.zarr` / `.zarr` (OME-NGFF via `zarr`).
2. `enrich_ome_tiff` into `opener.register_tiff_postprocessor(...)`, populating
   spatial calibration (`PhysicalSizeX/Y/Z`, units), time increment, hyperstack
   dimensions (`SizeC/Z/T`, `DimensionOrder`), and channel names from OME-XML
   when a TIFF carries OME-XML and does not already have an overriding ImageJ header.
"""
from __future__ import annotations

import ast
import bz2
import gzip
import importlib
import itertools
import json
import lzma
import math
import os
import pathlib
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

from pyfiji.ij1 import composite_image, file_info_virtual_stack, opener
from pyfiji.ij1.calibration import sanitize_unit
from pyfiji.ij1.color_processor import pack_rgb
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.lut import Lut

BUILTIN_EXTENSIONS: tuple[str, ...] = (
    ".npy",
    ".npz",
    ".bmp",
    ".dib",
    ".webp",
    ".nii",
    ".nii.gz",
    ".mrc",
    ".map",
    ".nrrd",
)
OME_TIFF_EXTENSIONS: tuple[str, ...] = (".ome.tif", ".ome.tiff")
VENDOR_EXTENSIONS: tuple[str, ...] = (".nd2", ".czi", ".lif", ".ome.zarr", ".zarr")

_OME_UNIT_ALIASES: dict[str, str] = {
    "um": "µm",
    "\u03bcm": "µm",  # Greek small letter mu + m -> micro sign + m
    "\u00b5m": "µm",
    "micron": "µm",
    "microns": "µm",
    "micrometer": "µm",
    "micrometers": "µm",
    "micrometre": "µm",
    "micrometres": "µm",
    "nanometer": "nm",
    "nanometers": "nm",
    "nanometre": "nm",
    "nanometres": "nm",
    "millimeter": "mm",
    "millimeters": "mm",
    "millimetre": "mm",
    "millimetres": "mm",
    "centimeter": "cm",
    "centimeters": "cm",
    "centimetre": "cm",
    "centimetres": "cm",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "angstrom": "Å",
    "angstroms": "Å",
    "\u212b": "Å",
}


def supported_extensions() -> tuple[str, ...]:
    """Return all extensions handled or enriched by `pyfiji.ext.readers`."""
    return OME_TIFF_EXTENSIONS + BUILTIN_EXTENSIONS + VENDOR_EXTENSIONS


def _normalize_unit(unit: str | None) -> str:
    if unit is None:
        return "pixel"
    trimmed = unit.strip()
    if not trimmed:
        return "pixel"
    mapped = _OME_UNIT_ALIASES.get(trimmed.lower(), _OME_UNIT_ALIASES.get(trimmed, trimmed))
    return sanitize_unit(mapped)


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _parse_positive_float(value: Any) -> float | None:
    if value is None or isinstance(value, (bool, np.bool_)):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if (math.isfinite(parsed) and parsed > 0.0) else None


def _parse_positive_int(value: str | None, default: int = 1) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _parse_finite_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _parse_hex_rgb(value: Any) -> tuple[tuple[int, int, int], str] | None:
    if not isinstance(value, str):
        return None
    trimmed = value.strip()
    if trimmed.startswith("#"):
        trimmed = trimmed[1:]
    if len(trimmed) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", trimmed):
        return None
    upper = trimmed.upper()
    rgb = (int(upper[0:2], 16), int(upper[2:4], 16), int(upper[4:6], 16))
    return rgb, upper


def _parse_ome_color_int(value: Any) -> tuple[int, int, int] | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    if parsed < -0x80000000 or parsed > 0xFFFFFFFF:
        return None
    uval = parsed & 0xFFFFFFFF
    return ((uval >> 24) & 0xFF, (uval >> 16) & 0xFF, (uval >> 8) & 0xFF)


def _with_sep(directory: str) -> str:
    return directory if directory.endswith(os.sep) else directory + os.sep


def _missing_format_error(ext: str, package_hint: str, pip_pkg: str) -> ImportError:
    return ImportError(
        f"Opening {ext} files requires the optional {package_hint} package, which is "
        f'not installed. Install all optional microscope format readers with:\n'
        f'    pip install "fijera[formats]"\n'
        f"Or install just this backend with:\n"
        f"    pip install {pip_pkg}"
    )


def _coerce_pixel_array(arr: np.ndarray) -> tuple[np.ndarray, int]:
    """Coerce an array's dtype to a PyFiji-supported type, preserving uint8/uint16/float32."""
    arr = np.asarray(arr)
    if arr.dtype == np.uint8:
        return np.ascontiguousarray(arr), GRAY8
    if arr.dtype == np.uint16:
        return np.ascontiguousarray(arr), GRAY16
    if arr.dtype == np.float32:
        return np.ascontiguousarray(arr), GRAY32
    if arr.dtype == np.bool_:
        return np.where(arr, np.uint8(255), np.uint8(0)), GRAY8
    # Signed ints, 32/64-bit ints, float16/float64 -> float32 to preserve sign & range.
    return np.ascontiguousarray(arr, dtype=np.float32), GRAY32


def _normalize_axes_to_tzcyx(
    arr: np.ndarray,
    axes: str | list[str] | tuple[str, ...] | None,
) -> tuple[np.ndarray, bool]:
    """Reorder an array into canonical `(nT, nZ, nC, H, W)` with optional RGB samples last.

    Returns `(canonical_array, is_rgb_samples)`.
    """
    arr = np.asarray(arr)
    if axes is None:
        if arr.ndim == 1:
            arr = arr[None, :]
        if arr.ndim == 2:
            return arr[None, None, None, :, :], False
        if arr.ndim == 3:
            return arr[None, :, None, :, :], False
        if arr.ndim == 4:
            # Default 4-D layout: (Z, C, H, W) -> (1, Z, C, H, W)
            return arr[None, :, :, :, :], False
        if arr.ndim == 5:
            return arr, False
        raise ValueError(f"Unsupported array dimensionality {arr.ndim} for shape {arr.shape}")

    if len(axes) != arr.ndim:
        raise ValueError(
            f"Expected one label per dimension, got axes {axes!r} for shape {arr.shape}"
        )

    # Only non-singleton axes carry independent coordinates. Reinsert missing
    # canonical dimensions below, including singleton spatial dimensions.
    sizes: dict[str, int] = {}
    for label, size in zip(axes, arr.shape, strict=True):
        if size == 1:
            continue
        ax = "S" if label == "0" else label.upper()
        if ax in sizes:
            raise ValueError(
                f"Found duplicate non-singleton axis {ax!r} in {axes!r} for shape {arr.shape}. "
                "Specify a unique label for each dimension."
            )
        if ax == "S":
            if size != 3 or arr.dtype != np.uint8:
                raise ValueError(
                    f"Sample axis {label!r} has size {size} and dtype {arr.dtype}. "
                    "RGB requires three uint8 samples per pixel."
                )
        elif ax not in ("T", "Z", "C", "Y", "X"):
            raise ValueError(
                f"Unsupported axis {label!r} of size {size} in {axes!r} for shape {arr.shape}. "
                "Select a single position on this axis before opening."
            )
        sizes[ax] = size

    has_rgb = "S" in sizes
    target = "TZCYXS" if has_rgb else "TZCYX"
    present = list(sizes)
    perm = [present.index(ax) for ax in target if ax in sizes]
    shape = tuple(sizes.get(ax, 1) for ax in target)
    canonical = arr.squeeze().transpose(perm).reshape(shape)
    return np.ascontiguousarray(canonical), has_rgb


def _apply_channel_names(imp: ImagePlus, channel_names: list[str | None] | tuple[str | None, ...]) -> None:
    cleaned = [name.strip() if isinstance(name, str) and name.strip() else None for name in channel_names]
    if not any(cleaned):
        return
    n_c = imp.n_channels
    if len(cleaned) != n_c:
        return
    resolved = [name if name is not None else f"C{i + 1}" for i, name in enumerate(cleaned)]
    imp.set_prop("OME.ChannelNames", "\n".join(resolved))
    if imp.slice_labels is None or not any(imp.slice_labels):
        if imp.stack_size() == 1:
            imp.slice_labels = [resolved[0]]
            imp.slice_label_prop = resolved[0]
        else:
            imp.slice_labels = [
                resolved[c]
                for _t in range(imp.n_frames)
                for _z in range(imp.n_slices)
                for c in range(n_c)
            ]


def array_to_image_plus(
    title: str,
    arr: np.ndarray,
    *,
    path: pathlib.Path | None = None,
    axes: str | list[str] | tuple[str, ...] | None = None,
    pixel_sizes: tuple[float | None, float | None, float | None] | None = None,
    unit: str | None = None,
    channel_names: list[str | None] | tuple[str | None, ...] | None = None,
    file_format: int = opener.FORMAT_UNKNOWN,
) -> ImagePlus:
    """Build an `ImagePlus` from a numpy array with optional calibration and metadata."""
    canonical, is_rgb = _normalize_axes_to_tzcyx(arr, axes)
    if is_rgb:
        # canonical shape: (nT, nZ, nC, H, W, 3) -> pack RGB into uint32 (nT, nZ, nC, H, W)
        packed = pack_rgb(canonical)
        imp = ImagePlus(title, ArrayPlanes(packed), image_type=COLOR_RGB)
    else:
        coerced, image_type = _coerce_pixel_array(canonical)
        imp = ImagePlus(title, ArrayPlanes(coerced), image_type=image_type)
        if image_type in (GRAY16, GRAY32):
            opener.set_open_display_range(imp)

    if imp.n_channels > 1 and imp.image_type != COLOR_RGB and (imp.n_slices > 1 or imp.n_frames > 1):
        imp.open_as_hyperstack = True

    if pixel_sizes is not None:
        px, py, pz = pixel_sizes
        cal = imp.calibration
        has_any = False
        if px is not None and px > 0.0:
            cal.pixel_width = float(px)
            has_any = True
        if py is not None and py > 0.0:
            cal.pixel_height = float(py)
            has_any = True
        elif px is not None and px > 0.0:
            cal.pixel_height = float(px)
        if pz is not None and pz > 0.0:
            cal.pixel_depth = float(pz)
            has_any = True
        if has_any:
            cal.set_unit(_normalize_unit(unit or "µm"))

    if channel_names:
        _apply_channel_names(imp, channel_names)

    if path is not None:
        resolved_path = pathlib.Path(path)
        imp.file_info = FileInfo(
            directory=_with_sep(str(resolved_path.resolve().parent)),
            file_name=resolved_path.name,
            file_format=file_format,
        )
    return imp


# --------------------------------------------------------------------------
# OME-TIFF postprocessor (calibration, hyperstack dims, channel names)
# --------------------------------------------------------------------------
def enrich_ome_tiff(
    imp: ImagePlus,
    path: pathlib.Path | None,
    ome_xml: str | None,
) -> ImagePlus | None:
    """Enrich an opened TIFF `ImagePlus` with OME-XML calibration & channel metadata.

    Strictly preserves ImageJ-header TIFFs: returns immediately if `ome_xml` is absent
    or if the TIFF carries an ImageJ `ImageDescription` header.
    """
    if not ome_xml:
        return None
    fi = imp.file_info
    if fi is not None and isinstance(fi.description, str) and fi.description.startswith("ImageJ"):
        return None

    try:
        root = ET.fromstring(ome_xml)
    except ET.ParseError:
        return None

    pixels = None
    for elem in root.iter():
        if _local_tag(elem.tag) == "Pixels":
            pixels = elem
            break
    if pixels is None:
        return None

    attrib = pixels.attrib

    # 1. Hyperstack dimensions & DimensionOrder (only when product matches stack size).
    size_c = _parse_positive_int(attrib.get("SizeC"), 1)
    size_z = _parse_positive_int(attrib.get("SizeZ"), 1)
    size_t = _parse_positive_int(attrib.get("SizeT"), 1)
    total = size_c * size_z * size_t
    if imp.stack_size() > 1 and total == imp.stack_size():
        dim_order = attrib.get("DimensionOrder", "XYCZT").upper()
        if len(dim_order) == 5 and dim_order.startswith("XY") and set(dim_order[2:]) == {"C", "Z", "T"}:
            # OME DimensionOrder lists fastest-varying axis first; in a flat page
            # sequence, slowest axis is outer (axis 0) and fastest is inner (axis 2).
            outer_to_inner = list(reversed(dim_order[2:]))
            if outer_to_inner != ["T", "Z", "C"]:
                size_map = {"T": size_t, "Z": size_z, "C": size_c}
                if imp.planes.is_virtual() and hasattr(imp.planes, "set_indexes"):
                    indexes = [
                        (
                            ({"T": t, "Z": z, "C": c}[outer_to_inner[0]] * size_map[outer_to_inner[1]])
                            + {"T": t, "Z": z, "C": c}[outer_to_inner[1]]
                        ) * size_map[outer_to_inner[2]]
                        + {"T": t, "Z": z, "C": c}[outer_to_inner[2]]
                        for t in range(size_t)
                        for z in range(size_z)
                        for c in range(size_c)
                    ]
                    imp.planes.set_indexes(indexes)
                else:
                    flat = imp.planes.array.reshape(
                        size_map[outer_to_inner[0]],
                        size_map[outer_to_inner[1]],
                        size_map[outer_to_inner[2]],
                        imp.height,
                        imp.width,
                    )
                    perm = [
                        outer_to_inner.index("T"),
                        outer_to_inner.index("Z"),
                        outer_to_inner.index("C"),
                        3,
                        4,
                    ]
                    reordered = np.ascontiguousarray(np.transpose(flat, perm))
                    imp.planes = ArrayPlanes(reordered)
        if (size_c, size_z, size_t) != (imp.n_channels, imp.n_slices, imp.n_frames):
            imp.set_dimensions(size_c, size_z, size_t)
        if size_c > 1 and imp.image_type != COLOR_RGB and (size_z > 1 or size_t > 1):
            imp.open_as_hyperstack = True

    # 2. Spatial & temporal calibration from Pixels attributes.
    px = _parse_positive_float(attrib.get("PhysicalSizeX"))
    py = _parse_positive_float(attrib.get("PhysicalSizeY"))
    pz = _parse_positive_float(attrib.get("PhysicalSizeZ"))
    x_unit_raw = attrib.get("PhysicalSizeXUnit")
    y_unit_raw = attrib.get("PhysicalSizeYUnit")
    z_unit_raw = attrib.get("PhysicalSizeZUnit")

    cal = imp.calibration
    if px is not None or py is not None or pz is not None:
        x_unit = _normalize_unit(x_unit_raw or y_unit_raw or z_unit_raw or "µm")
        if px is not None:
            cal.pixel_width = px
        if py is not None:
            cal.pixel_height = py
        elif px is not None:
            cal.pixel_height = px
        if pz is not None:
            cal.pixel_depth = pz
        cal.set_unit(x_unit)
        if y_unit_raw:
            y_unit = _normalize_unit(y_unit_raw)
            if y_unit != cal.unit:
                cal.set_y_unit(y_unit)
        if z_unit_raw:
            z_unit = _normalize_unit(z_unit_raw)
            if z_unit != cal.unit:
                cal.set_z_unit(z_unit)

    time_inc = _parse_positive_float(attrib.get("TimeIncrement"))
    if time_inc is not None:
        cal.frame_interval = time_inc
        time_unit = attrib.get("TimeIncrementUnit")
        if time_unit:
            cal.set_time_unit(time_unit)

    # 3. Channel names and colors from <Channel Name="..." Color="..."> elements.
    channel_names: list[str | None] = []
    channel_rgbs: list[tuple[int, int, int] | None] = []
    for child in pixels:
        if _local_tag(child.tag) == "Channel":
            channel_names.append(child.attrib.get("Name"))
            channel_rgbs.append(_parse_ome_color_int(child.attrib.get("Color")))
    if channel_names:
        _apply_channel_names(imp, channel_names)

    n_c = max(1, int(imp.n_channels))
    if (
        imp.image_type != COLOR_RGB
        and not (fi is not None and fi.channel_luts)
        and any(rgb is not None for rgb in channel_rgbs[:n_c])
    ):
        existing_ranges = [(lut.min, lut.max) for lut in imp.luts]
        if n_c == 1:
            rgb0 = channel_rgbs[0]
            if rgb0 is not None:
                lut = composite_image.lut_from_color(rgb0)
                if existing_ranges:
                    lut.min, lut.max = existing_ranges[0]
                imp.luts = [lut]
                imp._color_model = Lut(lut.palette.copy(), min=lut.min, max=lut.max)
        else:
            if not imp.composite:
                imp = composite_image.wrap(imp, composite_image.COMPOSITE)
            for c in range(n_c):
                rgb = channel_rgbs[c] if c < len(channel_rgbs) else None
                lut = (
                    composite_image.lut_from_color(rgb)
                    if rgb is not None
                    else imp.luts[c].copy()
                )
                if (
                    c < len(existing_ranges)
                    and existing_ranges[c][0] is not None
                    and existing_ranges[c][1] is not None
                ):
                    lut.min, lut.max = existing_ranges[c]
                imp.luts[c] = lut
            imp.custom_luts = True

    return imp


# --------------------------------------------------------------------------
# Built-in readers (numpy & Pillow — baseline dependencies)
# --------------------------------------------------------------------------
def _select_npz_key(files: Sequence[str]) -> str:
    """Select the primary array key from an `.npz` archive."""
    non_meta = [name for name in files if not name.startswith("__pyfiji_")]
    pool = non_meta if non_meta else list(files)
    for candidate in ("data", "image", "arr_0"):
        if candidate in pool:
            return candidate
    return pool[0]


def _apply_optional_npz_calibration(imp: ImagePlus, archive: Any) -> None:
    """Restore optional PyFiji calibration arrays stored inside an `.npz` archive."""
    files = set(archive.files)
    cal = imp.calibration
    if "__pyfiji_pixel_sizes__" in files:
        sizes = np.asarray(archive["__pyfiji_pixel_sizes__"], dtype=np.float64).ravel()
        if sizes.size >= 1 and math.isfinite(sizes[0]) and sizes[0] > 0.0:
            cal.pixel_width = float(sizes[0])
        if sizes.size >= 2 and math.isfinite(sizes[1]) and sizes[1] > 0.0:
            cal.pixel_height = float(sizes[1])
        if sizes.size >= 3 and math.isfinite(sizes[2]) and sizes[2] > 0.0:
            cal.pixel_depth = float(sizes[2])
        if sizes.size >= 4 and math.isfinite(sizes[3]) and sizes[3] > 0.0:
            cal.frame_interval = float(sizes[3])
    if "__pyfiji_units__" in files:
        units = [str(u) for u in np.asarray(archive["__pyfiji_units__"]).ravel().tolist()]
        if len(units) >= 1 and units[0]:
            cal.set_unit(_normalize_unit(units[0]))
        if len(units) >= 2 and units[1]:
            y_unit = _normalize_unit(units[1])
            if y_unit != cal.unit:
                cal.set_y_unit(y_unit)
        if len(units) >= 3 and units[2]:
            z_unit = _normalize_unit(units[2])
            if z_unit != cal.unit:
                cal.set_z_unit(z_unit)
        if len(units) >= 4 and units[3]:
            cal.set_time_unit(units[3])


def open_numpy(path: str | os.PathLike[str]) -> ImagePlus:
    """Open a `.npy` or `.npz` numpy array into an `ImagePlus`."""
    path = pathlib.Path(path)
    lower = path.name.lower()
    axes: list[str] | None = None
    if lower.endswith(".npy"):
        arr = np.load(str(path), allow_pickle=False)
        imp = array_to_image_plus(path.name, arr, path=path)
        return imp
    if lower.endswith(".npz"):
        with np.load(str(path), allow_pickle=False) as archive:
            if not archive.files:
                raise ValueError(f"{path.name}: NPZ archive contains no arrays")
            key = _select_npz_key(archive.files)
            arr = np.array(archive[key], copy=True)
            if "__pyfiji_axes__" in archive.files:
                axes = [str(a) for a in np.asarray(archive["__pyfiji_axes__"]).ravel().tolist()]
            imp = array_to_image_plus(path.name, arr, path=path, axes=axes)
            _apply_optional_npz_calibration(imp, archive)
        return imp
    raise ValueError(f"{path.name}: unsupported numpy extension")


# --------------------------------------------------------------------------
# Pure-Python Bioimaging Volume Readers (NIfTI-1, MRC2014/CCP4, NRRD)
# --------------------------------------------------------------------------
_NIFTI_DTYPES: dict[int, str] = {
    2: "u1",
    4: "i2",
    8: "i4",
    16: "f4",
    64: "f8",
    256: "i1",
    512: "u2",
}

_NIFTI_SPATIAL_UNITS: dict[int, str] = {
    1: "m",
    2: "mm",
    3: "µm",
}

_NIFTI_TEMPORAL_UNITS: dict[int, str] = {
    8: "s",
    16: "ms",
    24: "µs",
    32: "Hz",
    40: "ppm",
    48: "rad/s",
}


def _is_gzip_file(path: pathlib.Path, lower_name: str) -> bool:
    if lower_name.endswith(".gz"):
        return True
    try:
        with open(path, "rb") as fh:
            return fh.read(2) == b"\x1f\x8b"
    except OSError:
        return False


def _nifti_axes_for_shape(ndim: int, dims_xyz: list[int]) -> tuple[list[int], list[str]]:
    """Trim trailing singleton dims past 4D and return `(dims_xyz, numpy_axes)`."""
    trimmed = list(dims_xyz)
    while len(trimmed) > 4 and trimmed[-1] == 1:
        trimmed.pop()

    n = len(trimmed)
    if n == 1:
        return [trimmed[0], 1], ["Y", "X"]
    if n == 2:
        return trimmed, ["Y", "X"]
    if n == 3:
        return trimmed, ["Z", "Y", "X"]
    if n == 4:
        return trimmed, ["T", "Z", "Y", "X"]
    if n == 5:
        return trimmed, ["C", "T", "Z", "Y", "X"]
    # Collapse dims > 5 to first index by limiting to 5D or keeping leading dims.
    return trimmed[:5], ["C", "T", "Z", "Y", "X"]


def _parse_nifti_header(hdr: bytes, name: str) -> dict[str, Any]:
    if len(hdr) < 348:
        raise ValueError(f"{name}: NIfTI-1 header is shorter than 348 bytes ({len(hdr)})")

    le_sizeof = struct.unpack_from("<i", hdr, 0)[0]
    be_sizeof = struct.unpack_from(">i", hdr, 0)[0]
    le_ndim = struct.unpack_from("<h", hdr, 40)[0]
    be_ndim = struct.unpack_from(">h", hdr, 40)[0]

    if le_sizeof == 348 and 1 <= le_ndim <= 7:
        endian = "<"
    elif be_sizeof == 348 and 1 <= be_ndim <= 7:
        endian = ">"
    elif 1 <= le_ndim <= 7:
        endian = "<"
    elif 1 <= be_ndim <= 7:
        endian = ">"
    else:
        raise ValueError(f"{name}: invalid NIfTI-1 header (sizeof_hdr={le_sizeof}/{be_sizeof}, dim[0]={le_ndim}/{be_ndim})")

    sizeof_hdr = struct.unpack_from(f"{endian}i", hdr, 0)[0]
    magic = hdr[344:348]
    if magic not in (b"n+1\x00", b"ni1\x00") and sizeof_hdr != 348:
        raise ValueError(f"{name}: unrecognized NIfTI-1 magic {magic!r}")

    dim = struct.unpack_from(f"{endian}8h", hdr, 40)
    ndim = int(dim[0])
    if ndim < 1 or ndim > 7:
        raise ValueError(f"{name}: invalid NIfTI-1 dim[0]={ndim}")

    dims_raw = [int(dim[i]) for i in range(1, ndim + 1)]
    if any(d <= 0 for d in dims_raw):
        raise ValueError(f"{name}: non-positive NIfTI-1 dimensions {dims_raw}")

    datatype = int(struct.unpack_from(f"{endian}h", hdr, 70)[0])
    if datatype not in _NIFTI_DTYPES:
        raise ValueError(f"{name}: unsupported NIfTI-1 datatype code {datatype}")
    np_dtype = np.dtype(endian + _NIFTI_DTYPES[datatype])

    pixdim = struct.unpack_from(f"{endian}8f", hdr, 76)
    vox_offset_raw = float(struct.unpack_from(f"{endian}f", hdr, 108)[0])
    vox_offset = int(vox_offset_raw) if math.isfinite(vox_offset_raw) and vox_offset_raw >= 348 else 352
    scl_slope = float(struct.unpack_from(f"{endian}f", hdr, 112)[0])
    scl_inter = float(struct.unpack_from(f"{endian}f", hdr, 116)[0])
    xyzt_units = int(hdr[123])

    spatial_unit = _NIFTI_SPATIAL_UNITS.get(xyzt_units & 0x07)
    temporal_unit = _NIFTI_TEMPORAL_UNITS.get(xyzt_units & 0x38)

    px = float(pixdim[1]) if ndim >= 1 and math.isfinite(pixdim[1]) and pixdim[1] > 0.0 else None
    py = float(pixdim[2]) if ndim >= 2 and math.isfinite(pixdim[2]) and pixdim[2] > 0.0 else None
    pz = float(pixdim[3]) if ndim >= 3 and math.isfinite(pixdim[3]) and pixdim[3] > 0.0 else None
    pt = float(pixdim[4]) if ndim >= 4 and math.isfinite(pixdim[4]) and pixdim[4] > 0.0 else None

    slope = scl_slope if math.isfinite(scl_slope) else 0.0
    inter = scl_inter if math.isfinite(scl_inter) else 0.0
    has_scaling = slope != 0.0 and (slope != 1.0 or inter != 0.0)

    dims_trimmed, axes = _nifti_axes_for_shape(ndim, dims_raw)
    if ndim == 1:
        np_shape = [1, dims_raw[0]]
    else:
        np_shape = [int(d) for d in reversed(dims_trimmed)]

    return {
        "endian": endian,
        "magic": magic,
        "ndim": ndim,
        "dims_raw": dims_raw,
        "dims_trimmed": dims_trimmed,
        "np_shape": np_shape,
        "axes": axes,
        "dtype": np_dtype,
        "vox_offset": vox_offset,
        "scl_slope": slope,
        "scl_inter": inter,
        "has_scaling": has_scaling,
        "px": px,
        "py": py,
        "pz": pz,
        "pt": pt,
        "spatial_unit": spatial_unit,
        "temporal_unit": temporal_unit,
    }


def _resolve_nifti_pair_data_path(path: pathlib.Path) -> pathlib.Path:
    stem = path.name[:-7] if path.name.lower().endswith(".hdr.gz") else path.stem
    for suffix in (".img", ".img.gz", ".IMG", ".IMG.GZ"):
        candidate = path.parent / f"{stem}{suffix}"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"{path.name}: NIfTI-1 pair header (`ni1`) missing companion .img file")


def open_nifti(path: str | os.PathLike[str]) -> ImagePlus:
    """Open a NIfTI-1 (`.nii` or `.nii.gz`) volume cleanly using pure Python + NumPy."""
    p = pathlib.Path(path)
    lower = p.name.lower()
    is_gz = _is_gzip_file(p, lower)
    opener_fn = gzip.open if is_gz else open

    with opener_fn(p, "rb") as fh:
        hdr = fh.read(348)
        meta = _parse_nifti_header(hdr, p.name)
        dt: np.dtype = meta["dtype"]
        n_voxels = int(math.prod(meta["dims_raw"]))
        n_bytes = n_voxels * dt.itemsize

        if meta["magic"] == b"ni1\x00" and lower.endswith((".hdr", ".hdr.gz")):
            img_path = _resolve_nifti_pair_data_path(p)
            img_opener = gzip.open if _is_gzip_file(img_path, img_path.name.lower()) else open
            with img_opener(img_path, "rb") as img_fh:
                raw_pixels = img_fh.read(n_bytes)
        else:
            skip = max(0, int(meta["vox_offset"]) - 348)
            if skip:
                skipped = fh.read(skip)
                if len(skipped) < skip:
                    raise ValueError(f"{p.name}: unexpected EOF before NIfTI-1 voxel data")
            raw_pixels = fh.read(n_bytes)

    if len(raw_pixels) < n_bytes:
        raise ValueError(
            f"{p.name}: truncated NIfTI-1 pixel payload (expected {n_bytes} bytes, got {len(raw_pixels)})"
        )

    raw_shape = tuple(reversed(meta["dims_raw"]))
    arr = np.frombuffer(raw_pixels, dtype=dt, count=n_voxels).reshape(raw_shape)
    while arr.ndim > len(meta["np_shape"]):
        arr = arr[0]
    if arr.shape != tuple(meta["np_shape"]):
        arr = arr.reshape(tuple(meta["np_shape"]))
    arr = np.ascontiguousarray(arr, dtype=arr.dtype.newbyteorder("="))

    if meta["has_scaling"]:
        arr = (arr.astype(np.float64) * meta["scl_slope"] + meta["scl_inter"]).astype(np.float32)

    px, py, pz, pt = meta["px"], meta["py"], meta["pz"], meta["pt"]
    spatial_unit = meta["spatial_unit"]
    has_spatial_cal = (
        spatial_unit is not None
        or (px is not None and px != 1.0)
        or (py is not None and py != 1.0)
        or (pz is not None and pz != 1.0)
    )
    pixel_sizes = (px, py, pz) if has_spatial_cal else None
    cal_unit = spatial_unit if spatial_unit is not None else ("pixel" if has_spatial_cal else None)

    imp = array_to_image_plus(
        p.name,
        arr,
        path=p,
        axes=meta["axes"],
        pixel_sizes=pixel_sizes,
        unit=cal_unit,
    )
    if pt is not None and meta["ndim"] >= 4:
        imp.calibration.frame_interval = pt
        if meta["temporal_unit"]:
            imp.calibration.set_time_unit(meta["temporal_unit"])
    return imp


_MRC_DTYPES: dict[int, str] = {
    0: "i1",
    1: "i2",
    2: "f4",
    6: "u2",
}


def _parse_mrc_header(hdr: bytes, name: str) -> dict[str, Any]:
    if len(hdr) < 1024:
        raise ValueError(f"{name}: MRC header is shorter than 1024 bytes ({len(hdr)})")

    machst = hdr[212:216]
    candidates = (">", "<") if machst[:2] == b"\x11\x11" else ("<", ">")

    def _is_valid(endian: str) -> bool:
        nx, ny, nz, mode = struct.unpack_from(f"{endian}4i", hdr, 0)
        nsymbt = struct.unpack_from(f"{endian}i", hdr, 92)[0]
        return (
            1 <= nx <= 10_000_000
            and 1 <= ny <= 10_000_000
            and 1 <= nz <= 10_000_000
            and mode in _MRC_DTYPES
            and 0 <= nsymbt <= 100_000_000
        )

    chosen: str | None = None
    for endian in candidates:
        if _is_valid(endian):
            chosen = endian
            break
    if chosen is None:
        nx, ny, nz, mode = struct.unpack_from("<4i", hdr, 0)
        raise ValueError(
            f"{name}: invalid MRC2014/CCP4 header (nx={nx}, ny={ny}, nz={nz}, mode={mode})"
        )

    nx, ny, nz, mode = struct.unpack_from(f"{chosen}4i", hdr, 0)
    mx, my, mz = struct.unpack_from(f"{chosen}3i", hdr, 28)
    cella_x, cella_y, cella_z = struct.unpack_from(f"{chosen}3f", hdr, 40)
    nsymbt = int(struct.unpack_from(f"{chosen}i", hdr, 92)[0])

    px = float(cella_x) / float(mx) if mx > 0 and math.isfinite(cella_x) and cella_x > 0.0 else None
    py = float(cella_y) / float(my) if my > 0 and math.isfinite(cella_y) and cella_y > 0.0 else None
    pz = float(cella_z) / float(mz) if mz > 0 and math.isfinite(cella_z) and cella_z > 0.0 else None

    np_dtype = np.dtype(chosen + _MRC_DTYPES[mode])
    return {
        "endian": chosen,
        "nx": int(nx),
        "ny": int(ny),
        "nz": int(nz),
        "mode": int(mode),
        "dtype": np_dtype,
        "nsymbt": nsymbt,
        "px": px,
        "py": py,
        "pz": pz,
    }


def open_mrc(path: str | os.PathLike[str]) -> ImagePlus:
    """Open an MRC2014 / CCP4 density map (`.mrc`, `.map`) using pure Python + NumPy."""
    p = pathlib.Path(path)
    with open(p, "rb") as fh:
        hdr = fh.read(1024)
        meta = _parse_mrc_header(hdr, p.name)
        if meta["nsymbt"]:
            fh.seek(meta["nsymbt"], os.SEEK_CUR)
        nx, ny, nz = meta["nx"], meta["ny"], meta["nz"]
        dt: np.dtype = meta["dtype"]
        n_voxels = nx * ny * nz
        n_bytes = n_voxels * dt.itemsize
        raw_pixels = fh.read(n_bytes)

    if len(raw_pixels) < n_bytes:
        raise ValueError(
            f"{p.name}: truncated MRC pixel payload (expected {n_bytes} bytes, got {len(raw_pixels)})"
        )

    arr = np.frombuffer(raw_pixels, dtype=dt, count=n_voxels).reshape((nz, ny, nx))
    arr = np.ascontiguousarray(arr, dtype=arr.dtype.newbyteorder("="))
    if nz == 1:
        data_view = arr[0]
        axes = ["Y", "X"]
    else:
        data_view = arr
        axes = ["Z", "Y", "X"]

    px, py, pz = meta["px"], meta["py"], meta["pz"]
    has_cal = any(v is not None for v in (px, py, pz))
    pixel_sizes = (px, py, pz) if has_cal else None
    unit = "Å" if has_cal else None

    return array_to_image_plus(
        p.name,
        data_view,
        path=p,
        axes=axes,
        pixel_sizes=pixel_sizes,
        unit=unit,
    )


_NRRD_TYPES: dict[str, str] = {
    "signed char": "i1",
    "int8": "i1",
    "int8_t": "i1",
    "uchar": "u1",
    "unsigned char": "u1",
    "uint8": "u1",
    "uint8_t": "u1",
    "short": "i2",
    "short int": "i2",
    "signed short": "i2",
    "signed short int": "i2",
    "int16": "i2",
    "int16_t": "i2",
    "ushort": "u2",
    "unsigned short": "u2",
    "unsigned short int": "u2",
    "uint16": "u2",
    "uint16_t": "u2",
    "int": "i4",
    "signed int": "i4",
    "int32": "i4",
    "int32_t": "i4",
    "uint": "u4",
    "unsigned int": "u4",
    "uint32": "u4",
    "uint32_t": "u4",
    "longlong": "i8",
    "long long": "i8",
    "long long int": "i8",
    "signed long long": "i8",
    "signed long long int": "i8",
    "int64": "i8",
    "int64_t": "i8",
    "ulonglong": "u8",
    "unsigned long long": "u8",
    "unsigned long long int": "u8",
    "uint64": "u8",
    "uint64_t": "u8",
    "float": "f4",
    "double": "f8",
}


def _parse_nrrd_quoted_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for quoted, bare in re.findall(r'"([^"]*)"|(\S+)', text):
        tokens.append(quoted if bare == "" else bare)
    return tokens


def _parse_nrrd_spacings(text: str) -> list[float | None]:
    out: list[float | None] = []
    for tok in text.split():
        low = tok.lower()
        if low in ("nan", "none", "inf", "-inf"):
            out.append(None)
        else:
            val = float(tok)
            out.append(val if math.isfinite(val) and val > 0.0 else None)
    return out


def _parse_nrrd_space_directions(text: str) -> list[float | None]:
    out: list[float | None] = []
    for match in re.finditer(r"\(([^)]+)\)|none", text, flags=re.IGNORECASE):
        vec_str = match.group(1)
        if vec_str is None:
            out.append(None)
        else:
            coords = [float(c.strip()) for c in vec_str.split(",") if c.strip()]
            norm = math.sqrt(sum(c * c for c in coords))
            out.append(norm if math.isfinite(norm) and norm > 0.0 else None)
    return out


def _assign_nrrd_axes(
    ndim: int,
    sizes: list[int],
    kinds: list[str] | None,
    base_dtype: np.dtype,
) -> list[str]:
    """Assign canonical axis letters `(X, Y, Z, T, C, S)` to NRRD's fastest-to-slowest dims."""
    if kinds and len(kinds) == ndim:
        assigned: list[str | None] = [None] * ndim
        spatial_slots = ["X", "Y", "Z"]
        spatial_idx = 0
        for i, raw_kind in enumerate(kinds):
            k = raw_kind.strip().lower()
            if k in ("rgb-color", "rgba-color") and sizes[i] in (3, 4) and base_dtype == np.uint8:
                assigned[i] = "S"
            elif k in ("time", "t"):
                assigned[i] = "T"
            elif k in ("list", "vector", "covariant-vector", "normal", "3-color", "4-color"):
                if "S" not in assigned and sizes[i] == 3 and base_dtype == np.uint8 and ndim == 3:
                    assigned[i] = "S"
                elif "C" not in assigned:
                    assigned[i] = "C"
            elif k in ("domain", "space"):
                if spatial_idx < len(spatial_slots):
                    assigned[i] = spatial_slots[spatial_idx]
                    spatial_idx += 1
        for i in range(ndim):
            if assigned[i] is None:
                if spatial_idx < len(spatial_slots):
                    assigned[i] = spatial_slots[spatial_idx]
                    spatial_idx += 1
                elif "T" not in assigned:
                    assigned[i] = "T"
                else:
                    assigned[i] = "C"
        return [ax for ax in assigned if ax is not None]

    if ndim == 1:
        return ["X"]
    if ndim == 2:
        return ["X", "Y"]
    if ndim == 3:
        return ["X", "Y", "Z"]
    if ndim == 4:
        return ["X", "Y", "Z", "T"]
    if ndim == 5:
        return ["X", "Y", "Z", "T", "C"]
    raise ValueError(f"Unsupported NRRD dimensionality: {ndim}")


def _parse_nrrd_header(fh: Any, name: str) -> dict[str, Any]:
    magic_line = fh.readline()
    if not magic_line:
        raise ValueError(f"{name}: empty NRRD file")
    magic = magic_line.decode("ascii", errors="replace").strip()
    if not re.match(r"^NRRD000[1-9]$", magic):
        raise ValueError(f"{name}: invalid NRRD magic {magic!r}")

    fields: dict[str, str] = {}
    while True:
        raw_line = fh.readline()
        if not raw_line or raw_line in (b"\n", b"\r\n"):
            break
        line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
        if not line:
            break
        if line.startswith("#"):
            continue
        if ":=" in line:
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            fields[key.strip().lower()] = val.strip()

    type_raw = fields.get("type", "").strip().lower()
    if type_raw not in _NRRD_TYPES:
        raise ValueError(f"{name}: unsupported or missing NRRD type {type_raw!r}")
    base_dtype = np.dtype(_NRRD_TYPES[type_raw])

    if "dimension" not in fields or "sizes" not in fields:
        raise ValueError(f"{name}: NRRD header missing 'dimension' or 'sizes'")
    ndim = int(fields["dimension"])
    sizes = [int(s) for s in fields["sizes"].split()]
    if len(sizes) != ndim or any(s <= 0 for s in sizes):
        raise ValueError(f"{name}: invalid NRRD sizes {sizes!r} for dimension {ndim}")

    endian_raw = fields.get("endian", "little").strip().lower()
    if endian_raw not in ("little", "big"):
        raise ValueError(f"{name}: unsupported NRRD endianness {endian_raw!r}")
    endian_char = "<" if endian_raw == "little" else ">"
    dt = base_dtype.newbyteorder(endian_char) if base_dtype.itemsize > 1 else base_dtype

    encoding = fields.get("encoding", "raw").strip().lower()
    if encoding not in ("raw", "gzip", "gz", "ascii", "txt", "text"):
        raise ValueError(f"{name}: unsupported NRRD encoding {encoding!r}")

    kinds = _parse_nrrd_quoted_tokens(fields["kinds"]) if "kinds" in fields else None
    nrrd_axes = _assign_nrrd_axes(ndim, sizes, kinds, base_dtype)

    axis_spacings: list[float | None] = [None] * ndim
    if "spacings" in fields:
        parsed_sp = _parse_nrrd_spacings(fields["spacings"])
        for i in range(min(ndim, len(parsed_sp))):
            axis_spacings[i] = parsed_sp[i]
    if "space directions" in fields:
        parsed_sd = _parse_nrrd_space_directions(fields["space directions"])
        for i in range(min(ndim, len(parsed_sd))):
            if axis_spacings[i] is None:
                axis_spacings[i] = parsed_sd[i]

    space_units = _parse_nrrd_quoted_tokens(fields["space units"]) if "space units" in fields else []

    spacing_map: dict[str, float | None] = {}
    unit_map: dict[str, str] = {}
    for i, ax in enumerate(nrrd_axes):
        spacing_map[ax] = axis_spacings[i]
        if i < len(space_units) and space_units[i].strip():
            unit_map[ax] = space_units[i].strip()

    px = spacing_map.get("X")
    py = spacing_map.get("Y")
    pz = spacing_map.get("Z")
    pt = spacing_map.get("T")
    spatial_unit_raw = unit_map.get("X") or unit_map.get("Y") or unit_map.get("Z")
    spatial_unit = _normalize_unit(spatial_unit_raw) if spatial_unit_raw else None
    time_unit = unit_map.get("T")

    np_shape = [int(d) for d in reversed(sizes)]
    np_axes = list(reversed(nrrd_axes))
    if ndim == 1:
        np_shape = [1, int(sizes[0])]
        np_axes = ["Y", "X"]

    return {
        "magic": magic,
        "ndim": ndim,
        "sizes": sizes,
        "np_shape": np_shape,
        "axes": np_axes,
        "dtype": dt,
        "native_dtype": base_dtype,
        "encoding": encoding,
        "data_file": fields.get("data file") or fields.get("datafile"),
        "px": px,
        "py": py,
        "pz": pz,
        "pt": pt,
        "spatial_unit": spatial_unit,
        "time_unit": time_unit,
    }


def open_nrrd(path: str | os.PathLike[str]) -> ImagePlus:
    """Open an NRRD (`NRRD0004` / `NRRD0005`, `.nrrd`) file using pure Python + NumPy."""
    p = pathlib.Path(path)
    with open(p, "rb") as fh:
        meta = _parse_nrrd_header(fh, p.name)
        n_voxels = int(math.prod(meta["sizes"]))
        dt: np.dtype = meta["dtype"]
        encoding = meta["encoding"]

        if meta["data_file"]:
            # Contain the detached file to the header's directory before reading any bytes:
            # reject empty, absolute, drive/root-anchored and ".." paths under both POSIX and
            # Windows rules, then re-check the resolved path (symlink escapes) against p.parent.
            raw_df = str(meta["data_file"]).strip()
            posix_df = pathlib.PurePosixPath(raw_df.replace("\\", "/"))
            win_df = pathlib.PureWindowsPath(raw_df)
            if (
                not raw_df
                or any(q.is_absolute() or q.drive or q.root or ".." in q.parts for q in (posix_df, win_df))
            ):
                raise ValueError(f"{p.name}: NRRD data file {raw_df!r} must be a relative path inside the header directory")
            base_dir = p.parent.resolve()
            data_path = (p.parent / pathlib.Path(*posix_df.parts)).resolve()
            try:
                data_path.relative_to(base_dir)
            except ValueError:
                raise ValueError(f"{p.name}: NRRD data file {raw_df!r} escapes the header directory") from None
            payload = data_path.read_bytes()
        else:
            payload = fh.read()

    if encoding == "raw":
        n_bytes = n_voxels * dt.itemsize
        if len(payload) < n_bytes:
            raise ValueError(
                f"{p.name}: truncated NRRD raw payload (expected {n_bytes} bytes, got {len(payload)})"
            )
        arr = np.frombuffer(payload, dtype=dt, count=n_voxels).reshape(tuple(meta["np_shape"]))
        arr = np.ascontiguousarray(arr, dtype=arr.dtype.newbyteorder("="))
    elif encoding in ("gzip", "gz"):
        decompressed = gzip.decompress(payload)
        n_bytes = n_voxels * dt.itemsize
        if len(decompressed) < n_bytes:
            raise ValueError(
                f"{p.name}: truncated NRRD gzip payload (expected {n_bytes} bytes, got {len(decompressed)})"
            )
        arr = np.frombuffer(decompressed, dtype=dt, count=n_voxels).reshape(tuple(meta["np_shape"]))
        arr = np.ascontiguousarray(arr, dtype=arr.dtype.newbyteorder("="))
    else:
        text = payload.decode("utf-8", errors="replace").replace(",", " ")
        arr_1d = np.fromstring(text, dtype=meta["native_dtype"], sep=" ", count=n_voxels)
        if arr_1d.size < n_voxels:
            raise ValueError(
                f"{p.name}: truncated NRRD ASCII payload (expected {n_voxels} values, got {arr_1d.size})"
            )
        arr = np.ascontiguousarray(arr_1d.reshape(tuple(meta["np_shape"])))

    px, py, pz, pt = meta["px"], meta["py"], meta["pz"], meta["pt"]
    has_spatial = any(v is not None for v in (px, py, pz)) or meta["spatial_unit"] is not None
    pixel_sizes = (px, py, pz) if has_spatial else None
    cal_unit = meta["spatial_unit"] if meta["spatial_unit"] is not None else ("pixel" if has_spatial else None)

    imp = array_to_image_plus(
        p.name,
        arr,
        path=p,
        axes=meta["axes"],
        pixel_sizes=pixel_sizes,
        unit=cal_unit,
    )
    if pt is not None and pt > 0.0:
        imp.calibration.frame_interval = pt
        if meta["time_unit"]:
            imp.calibration.set_time_unit(meta["time_unit"])
    return imp


def _pil_frame_to_image_plus(title: str, im: Any) -> ImagePlus:
    if im.mode == "P":
        arr = np.asarray(im, dtype=np.uint8)
        raw_pal = im.getpalette()
        if raw_pal:
            n_entries = min(len(raw_pal) // 3, 256)
            pal = np.asarray(raw_pal[: n_entries * 3], dtype=np.uint8).reshape(n_entries, 3)
            return ImagePlus.from_array(title, arr, image_type=GRAY8, luts=[Lut(pal)])
        return ImagePlus.from_array(title, arr, image_type=GRAY8)
    if im.mode == "L":
        return ImagePlus.from_array(title, np.asarray(im, dtype=np.uint8), image_type=GRAY8)
    if im.mode == "1":
        arr = np.where(np.asarray(im, dtype=bool), np.uint8(255), np.uint8(0))
        return ImagePlus.from_array(title, arr, image_type=GRAY8)
    if im.mode.startswith("I;16"):
        arr = np.asarray(im, dtype=np.uint16)
        imp = ImagePlus.from_array(title, arr, image_type=GRAY16)
        opener.set_open_display_range(imp)
        return imp
    if im.mode == "F":
        arr = np.asarray(im, dtype=np.float32)
        imp = ImagePlus.from_array(title, arr, image_type=GRAY32)
        opener.set_open_display_range(imp)
        return imp
    rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)
    return ImagePlus.from_array(title, pack_rgb(rgb), image_type=COLOR_RGB)


def open_pillow(path: pathlib.Path) -> ImagePlus:
    """Open `.bmp`, `.dib`, or `.webp` via Pillow into an `ImagePlus`."""
    from PIL import Image, ImageSequence

    path = pathlib.Path(path)
    lower = path.name.lower()
    file_format = (
        opener.FORMAT_BMP if lower.endswith((".bmp", ".dib")) else opener.FORMAT_IMAGEIO
    )
    with Image.open(path) as im:
        n_frames = getattr(im, "n_frames", 1)
        if n_frames <= 1:
            im.load()
            imp = _pil_frame_to_image_plus(path.name, im)
        else:
            frames = []
            all_gray = True
            for frame in ImageSequence.Iterator(im):
                if frame.mode == "L":
                    frames.append(np.asarray(frame, dtype=np.uint8))
                else:
                    all_gray = False
                    frames.append(np.asarray(frame.convert("RGB"), dtype=np.uint8))
            if all_gray:
                imp = ImagePlus.from_array(
                    path.name, np.stack(frames, axis=0), image_type=GRAY8
                )
            else:
                rgb_frames = [
                    np.repeat(f[..., None], 3, axis=-1) if f.ndim == 2 else f
                    for f in frames
                ]
                imp = ImagePlus.from_array(
                    path.name,
                    np.stack([pack_rgb(f) for f in rgb_frames], axis=0),
                    image_type=COLOR_RGB,
                )
    imp.file_info = FileInfo(
        directory=_with_sep(str(path.resolve().parent)),
        file_name=path.name,
        file_format=file_format,
    )
    return imp


# --------------------------------------------------------------------------
# Optional vendor microscope readers (lazy-imported)
# --------------------------------------------------------------------------
def open_nd2(path: pathlib.Path) -> ImagePlus:
    """Open a Nikon `.nd2` file via the optional `nd2` package."""
    try:
        nd2 = importlib.import_module("nd2")
    except ImportError as exc:
        raise _missing_format_error(".nd2", "nd2", "nd2") from exc

    path = pathlib.Path(path)
    pixel_sizes = None
    channel_names: list[str | None] | None = None
    axes: list[str] | None = None

    nd2_file_cls = getattr(nd2, "ND2File", None)
    if nd2_file_cls is not None:
        with nd2_file_cls(str(path)) as f:
            arr = np.asarray(f.asarray())
            sizes = getattr(f, "sizes", None)
            if sizes is not None:
                if not isinstance(sizes, Mapping) or tuple(sizes.values()) != arr.shape:
                    raise ValueError(
                        f"ND2 axis sizes {sizes!r} do not match array shape {arr.shape}. "
                        "Check the ND2 dimension metadata."
                    )
                axes = list(sizes)
            voxel_fn = getattr(f, "voxel_size", None)
            if callable(voxel_fn):
                vs = voxel_fn()
                if vs is not None:
                    pixel_sizes = (
                        getattr(vs, "x", None),
                        getattr(vs, "y", None),
                        getattr(vs, "z", None),
                    )
            meta = getattr(f, "metadata", None)
            channels = getattr(meta, "channels", None) if meta is not None else None
            if channels:
                channel_names = [
                    getattr(getattr(ch, "channel", ch), "name", None) for ch in channels
                ]
    else:
        arr = np.asarray(nd2.imread(str(path)))

    return array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes,
        pixel_sizes=pixel_sizes,
        unit="µm" if pixel_sizes is not None else None,
        channel_names=channel_names,
    )


def _czi_pixel_sizes_from_xml(meta_xml: str | None) -> tuple[float | None, float | None, float | None] | None:
    if not meta_xml or not isinstance(meta_xml, str):
        return None
    try:
        root = ET.fromstring(meta_xml)
    except ET.ParseError:
        return None
    scales: dict[str, float] = {}
    for elem in root.iter():
        if _local_tag(elem.tag) == "Distance":
            axis_id = elem.attrib.get("Id", "").upper()
            if axis_id in ("X", "Y", "Z"):
                for child in elem:
                    if _local_tag(child.tag) == "Value" and child.text:
                        val = _parse_positive_float(child.text.strip())
                        if val is not None:
                            # CZI Distance values are stored in meters -> convert to µm.
                            scales[axis_id] = val * 1e6
    if not scales:
        return None
    return (scales.get("X"), scales.get("Y"), scales.get("Z"))


def _read_tzc_planes(
    shape: tuple[int, int, int],
    read_plane: Callable[[int, int, int], Any],
) -> tuple[np.ndarray, str]:
    """Assemble a stack from a backend that returns one YX or YXS plane per call."""
    stack = None
    for index in np.ndindex(shape):
        plane = np.asarray(read_plane(*index))
        if stack is None:
            if plane.ndim != 2 and not (plane.ndim == 3 and plane.shape[-1] in (1, 3)):
                raise ValueError(
                    f"Unexpected plane shape {plane.shape}. Expected YX or YXS with 1 or 3 samples."
                )
            stack = np.empty(shape + plane.shape, dtype=plane.dtype)
        elif plane.shape != stack.shape[3:] or plane.dtype != stack.dtype:
            raise ValueError(
                f"Inconsistent plane at TZC {index}: got {plane.shape} {plane.dtype}, "
                f"expected {stack.shape[3:]} {stack.dtype}"
            )
        stack[index] = plane
    if stack is None:
        raise ValueError(f"Expected at least one plane for TZC shape {shape}")
    return stack, "TZCYXS" if stack.ndim == 6 else "TZCYX"


_CZI_SUBBLOCK_APIS = ("filtered_subblock_directory", "subblock_directory", "subblocks", "subblock_metadata")

_CziBlock = tuple[dict[str, int], tuple[int, ...], bool]


class _CziNoSubblockApi(ValueError):
    """The backend offers no way to enumerate subblocks, as distinct from a file that fails validation."""


def _czi_field(entry: Any, *names: str, default: Any = None) -> Any:
    """The first of ``names`` present on a record, whether it is a mapping or an object."""
    for name in names:
        value = entry.get(name) if isinstance(entry, Mapping) else getattr(entry, name, None)
        if value is not None:
            return value
    return default


def _czi_axis(ax: Any) -> str:
    return (ax.decode() if isinstance(ax, bytes) else str(ax)).strip().upper()


def _czi_extent(raw: Any, n: int) -> tuple[int, ...]:
    """A libCZI rectangle (x, y, w, h) or size (w, h): an object, or an n-sequence."""
    if raw is None:
        return ()
    if not any(hasattr(raw, name) for name in ("w", "width")):
        return tuple(int(v) for v in raw)
    names = (("x",), ("y",), ("w", "width"), ("h", "height"))[-n:]
    return tuple(int(_czi_field(raw, *alias, default=0)) for alias in names)


def _czi_mosaic_index(entry: Any) -> int | None:
    is_valid = _czi_field(entry, "is_mindex_valid")
    if callable(is_valid) and not is_valid():
        return None
    m_index = _czi_field(entry, "mIndex", "m_index", "mosaic_index")
    return None if m_index is None else int(m_index)


def _czi_subblock(entry: Any) -> _CziBlock:
    """Normalize one czifile or libCZI subblock record to (coords, XY rectangle, is_pyramid).

    czifile's file API gives DirectoryEntryDV (one DimensionEntryDV1 per axis); its scene API
    gives entries with parallel ``dims``/``start``/``shape``/``stored_shape``; pylibCZIrw's
    enumeration gives SubBlockInfo (coordinate, logicalRect, physicalSize, mIndex).
    """
    entry = _czi_field(entry, "directory_entry", default=entry)
    dims = _czi_field(entry, "dimension_entries")
    if dims is not None:  # legacy czifile
        triples = [
            (_czi_axis(_czi_field(d, "dimension")), int(_czi_field(d, "start", default=0)),
             int(_czi_field(d, "size", default=1)), _czi_field(d, "stored_size"))
            for d in dims
        ]
        dims = [(ax, start, size, size if stored is None else int(stored)) for ax, start, size, stored in triples]
    elif _czi_field(entry, "dims") is not None:  # modern czifile scene directory entry
        axes = [_czi_axis(ax) for ax in _czi_field(entry, "dims")]
        starts = list(_czi_field(entry, "start", default=[0] * len(axes)))
        shape = list(_czi_field(entry, "shape", default=[1] * len(axes)))
        stored = list(_czi_field(entry, "stored_shape", default=shape))
        dims = list(zip(axes, map(int, starts), map(int, shape), map(int, stored), strict=True))
    if dims is not None:
        coords = {ax: start for ax, start, _, _ in dims}
        sizes = {ax: (size, stored) for ax, _, size, stored in dims}
        if "X" not in sizes or "Y" not in sizes:
            raise ValueError(f"CZI subblock lacks an X/Y extent: {sorted(coords)}. The file may be corrupt.")
        rect = (coords.pop("X"), coords.pop("Y"), sizes["X"][0], sizes["Y"][0])
        stored_xy = (sizes["X"][1], sizes["Y"][1])
    else:  # libCZI SubBlockInfo
        raw = _czi_field(entry, "coordinate")
        if raw is not None and not isinstance(raw, Mapping) and callable(getattr(raw, "to_dict", None)):
            raw = raw.to_dict()
        rect = _czi_extent(_czi_field(entry, "logicalRect", "logical_rect"), 4)
        if not isinstance(raw, Mapping) or len(rect) != 4:
            raise ValueError(f"Unrecognised CZI subblock record {entry!r}. The file may be corrupt.")
        coords = {_czi_axis(ax): int(v) for ax, v in raw.items()}
        stored_xy = _czi_extent(_czi_field(entry, "physicalSize", "physical_size"), 2) or rect[2:]
    m_index = _czi_mosaic_index(entry)
    if m_index is not None:
        coords["M"] = m_index
    pyramid_type = _czi_field(entry, "pyramid_type", "pyramidType", default=0)
    # A pybind11 enum may be truthy at every value, so compare its integer value instead.
    pyramid = (
        (pyramid_type is not None and int(getattr(pyramid_type, "value", pyramid_type)) != 0)
        or stored_xy[0] < rect[2]
        or stored_xy[1] < rect[3]
    )
    return coords, rect, pyramid


def _czi_subblocks(source: Any) -> list[_CziBlock] | None:
    """Every subblock ``source`` can enumerate, or None if it has no enumeration API."""
    blocks: list[_CziBlock] = []

    def collect(_index: int, info: Any) -> bool:
        # Normalize inside the callback: libCZI may reuse the info object between calls.
        blocks.append(_czi_subblock(info))
        return True

    enumerate_subset = getattr(source, "enumerate_subblocks_subset", None)
    if callable(enumerate_subset):  # pylibCZIrw >= 6.1
        enumerate_subset(collect, only_layer0=True)
        return blocks
    enumerate_all = getattr(source, "enumerate_subblocks", None)
    if callable(enumerate_all):
        enumerate_all(collect)
        return blocks
    levels = getattr(source, "levels", None)
    if levels:  # modern czifile scene: level 0 is full resolution
        entries = getattr(levels[0], "directory_entries", None)
        if entries is not None:
            return [_czi_subblock(e) for e in entries]
    for api in _CZI_SUBBLOCK_APIS:
        entries = getattr(source, api, None)
        if entries is not None:
            return [_czi_subblock(e) for e in (entries() if callable(entries) else entries)]
    return None


def _czi_tzc_ranges(*sources: Any, bounds: Mapping[str, Any] | None = None) -> tuple[range, range, range]:
    """Enumerate and validate full-resolution subblocks before any pixels are decoded."""
    for source in sources:
        subblocks = _czi_subblocks(source)
        if subblocks is not None:
            break
    else:
        raise _CziNoSubblockApi("CZI backend exposes no subblock directory; cannot verify planes before reading.")
    blocks = [(c, r) for c, r, pyramid in subblocks if not pyramid]
    if not blocks:
        raise ValueError("CZI contains no full-resolution subblocks. The file may be corrupt.")

    for ax in sorted({ax for coords, _ in blocks for ax in coords} - set("TZC0")):
        values = {coords.get(ax, 0) for coords, _ in blocks}
        if ax == "S" and len(values) > 1:
            raise ValueError(f"CZI contains {len(values)} scenes. Select a single scene before opening.")
        if ax == "M" and len(values) > 1:
            raise ValueError(f"CZI is a mosaic of {len(values)} tiles (M). Stitch or select one tile first.")
        if len(values) > 1:
            raise ValueError(
                f"Unsupported CZI axis {ax!r} of size {len(values)}. "
                "Select a single position on this axis before opening."
            )
    rects = {rect for _, rect in blocks}
    if len(rects) > 1:
        raise ValueError(f"CZI is a mosaic of {len(rects)} distinct XY regions. Stitch or select one tile first.")

    seen: set[tuple[int, int, int]] = set()
    for coords, _ in blocks:
        key = tuple(coords.get(ax, 0) for ax in "TZC")
        if key in seen:
            raise ValueError(f"CZI has duplicate subblocks at T, Z, C = {key}. The file may be corrupt.")
        seen.add(key)
    ranges = []
    for i, ax in enumerate("TZC"):
        values = [key[i] for key in seen]
        axis_range = range(min(values), max(values) + 1)
        if bounds and ax in bounds and tuple(bounds[ax]) != (axis_range.start, axis_range.stop):
            raise ValueError(f"CZI {ax} bounds {tuple(bounds[ax])} disagree with acquired subblocks {axis_range}.")
        ranges.append(axis_range)
    missing = [key for key in itertools.product(*ranges) if key not in seen]
    if missing:
        raise ValueError(
            f"CZI acquisition is sparse: {len(missing)} T, Z, C plane(s) were never acquired, "
            f"first {missing[0]}. The acquisition may have been interrupted."
        )
    return ranges[0], ranges[1], ranges[2]


def _read_pylibczi(doc: Any) -> tuple[np.ndarray, str]:
    """pylibCZIrw.read() defaults to the minimum coordinate on every plane axis."""
    scenes = getattr(doc, "scenes_bounding_rectangle", {})
    if len(scenes) > 1:
        raise ValueError(f"CZI contains {len(scenes)} scenes. Select a single scene before opening.")

    bounds = getattr(doc, "total_bounding_box", {})
    for ax, (start, stop) in bounds.items():
        if ax not in ("T", "Z", "C", "Y", "X") and stop - start != 1:
            raise ValueError(
                f"Unsupported CZI axis {ax!r} of size {stop - start}. "
                "Select a single position on this axis before opening."
            )

    # read() zero-fills planes and composites tiles, so the subblocks are the evidence.
    times, slices, channels = _czi_tzc_ranges(doc, bounds=bounds)
    shape = (len(times), len(slices), len(channels))

    def read_plane(t: int, z: int, c: int) -> np.ndarray:
        if shape == (1, 1, 1) and (times.start, slices.start, channels.start) == (0, 0, 0):
            return doc.read()
        return doc.read(plane={"T": times[t], "Z": slices[z], "C": channels[c]})

    arr, axes = _read_tzc_planes(shape, read_plane)
    if axes.endswith("S") and arr.shape[-1] == 3:
        # pylibCZIrw returns BGR, whereas pack_rgb expects RGB.
        arr = arr[..., ::-1]
    return arr, axes


def _read_czifile(cf: Any) -> tuple[np.ndarray, list[str]]:
    scenes = getattr(cf, "scenes", None)
    if scenes is not None:
        # The scene API separates scenes from the S (color samples) axis.
        if len(scenes) != 1:
            raise ValueError(f"CZI contains {len(scenes)} scenes. Select a single scene before opening.")
        scene = next(iter(scenes.values()))
        ranges = _czi_tzc_ranges(scene, cf)
        arr, axes = np.asarray(scene.asarray()), list(scene.dims)
    else:
        # The original file API labels scenes S and interleaved samples 0.
        ranges = _czi_tzc_ranges(cf)
        arr = np.asarray(cf.asarray())
        axes = getattr(cf, "axes", None)
        if axes is None:
            if arr.ndim != 2:
                raise ValueError(f"Missing CZI axes for shape {arr.shape}. Check the file metadata.")
            axes = "YX"
        axes = ["CZI scene (S)" if ax.upper() == "S" else ax for ax in axes]
    for ax, axis_range in zip("TZC", ranges, strict=True):
        size = arr.shape[axes.index(ax)] if ax in axes else 1
        if size != len(axis_range):
            raise ValueError(f"CZI decoded {ax} size {size} disagrees with {len(axis_range)} acquired subblock(s).")
    return arr, axes


def open_czi(path: pathlib.Path) -> ImagePlus:
    """Open a Zeiss `.czi` file via `pylibCZIrw` or `czifile`."""
    pyczi = None
    czifile = None
    try:
        pyczi_pkg = importlib.import_module("pylibCZIrw.czi")
        pyczi = pyczi_pkg
    except ImportError:
        try:
            czifile = importlib.import_module("czifile")
        except ImportError as exc:
            raise _missing_format_error(
                ".czi", "czifile (or pylibCZIrw)", "czifile"
            ) from exc

    path = pathlib.Path(path)
    axes: str | list[str]
    pixel_sizes = None

    if pyczi is not None:
        try:
            with pyczi.open_czi(str(path)) as doc:
                arr, axes = _read_pylibczi(doc)
                meta = getattr(doc, "raw_metadata", None)
                if isinstance(meta, str):
                    pixel_sizes = _czi_pixel_sizes_from_xml(meta)
        except _CziNoSubblockApi as exc:
            # Only a missing enumeration API falls back; a file that fails validation never does.
            try:
                czifile = importlib.import_module("czifile")
            except ImportError:
                raise ValueError(
                    "pylibCZIrw version lacks subblock enumeration; install pylibCZIrw>=6.1 or czifile."
                ) from exc
    if czifile is not None:
        with czifile.CziFile(str(path)) as cf:
            arr, axes = _read_czifile(cf)
            meta_fn = getattr(cf, "metadata", None)
            if callable(meta_fn):
                pixel_sizes = _czi_pixel_sizes_from_xml(meta_fn())

    return array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes,
        pixel_sizes=pixel_sizes,
        unit="µm" if pixel_sizes is not None else None,
    )


def open_lif(path: pathlib.Path) -> ImagePlus:
    """Open a Leica `.lif` file via the optional `readlif` package."""
    try:
        readlif_reader = importlib.import_module("readlif.reader")
    except ImportError:
        try:
            readlif_reader = importlib.import_module("readlif")
        except ImportError as exc:
            raise _missing_format_error(".lif", "readlif", "readlif") from exc

    lif_cls = getattr(readlif_reader, "LifFile", None)
    if lif_cls is None:
        raise _missing_format_error(".lif", "readlif", "readlif")

    path = pathlib.Path(path)
    lif = lif_cls(str(path))
    n_images = getattr(lif, "num_images", None)
    if n_images is None and hasattr(lif, "image_list"):
        n_images = len(lif.image_list)
    if n_images is not None and n_images != 1:
        raise ValueError(f"LIF contains {n_images} images. Select a single image before opening.")
    img = lif.get_image(0)
    dims = getattr(img, "dims", None)
    if getattr(dims, "m", 1) != 1:
        raise ValueError(f"LIF contains {dims.m} mosaic tiles. Select a single tile before opening.")
    # readlif.get_frame addresses X/Y, Z and time (dimension IDs 1..4).
    for dim, size in getattr(img, "dims_n", {}).items():
        if dim not in (1, 2, 3, 4) and size != 1:
            raise ValueError(
                f"Unsupported LIF dimension {dim} of size {size}. "
                "Select a single position on this dimension before opening."
            )
    n_z = max(1, int(getattr(dims, "z", 1)))
    n_t = max(1, int(getattr(dims, "t", 1)))
    n_c = max(1, int(getattr(img, "channels", 1)))

    arr, axes = _read_tzc_planes((n_t, n_z, n_c), lambda t, z, c: img.get_frame(z=z, t=t, c=c))

    pixel_sizes = None
    scale = getattr(img, "scale", None)
    if scale is not None and len(scale) >= 2:
        # readlif reports scale in pixels/µm (or None); invert positive values to µm/pixel.
        sx = (1.0 / float(scale[0])) if scale[0] and float(scale[0]) > 0 else None
        sy = (1.0 / float(scale[1])) if scale[1] and float(scale[1]) > 0 else None
        sz = (
            (1.0 / float(scale[2]))
            if len(scale) >= 3 and scale[2] and float(scale[2]) > 0
            else None
        )
        if any(v is not None for v in (sx, sy, sz)):
            pixel_sizes = (sx, sy, sz)

    return array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes,
        pixel_sizes=pixel_sizes,
        unit="µm" if pixel_sizes is not None else None,
    )


def _validate_ngff_dataset_path(ds_path: Any, base_dir: pathlib.Path | None = None) -> str:
    """Validate an OME-Zarr `datasets[i].path` stays relative within the store root."""
    if not isinstance(ds_path, str):
        raise ValueError(f"OME-Zarr dataset path must be a non-empty string; got {ds_path!r}")
    raw = ds_path.strip()
    if not raw:
        raise ValueError("OME-Zarr dataset path must be a non-empty string")
    posix_p = pathlib.PurePosixPath(raw.replace("\\", "/"))
    win_p = pathlib.PureWindowsPath(raw)
    if any(q.is_absolute() or q.drive or q.root or ".." in q.parts for q in (posix_p, win_p)):
        raise ValueError(f"OME-Zarr dataset path {ds_path!r} must be a relative path inside the store")
    if not posix_p.parts or posix_p.parts == (".",):
        raise ValueError(f"OME-Zarr dataset path {ds_path!r} must name a child dataset")
    if base_dir is not None:
        root_resolved = base_dir.resolve()
        target_resolved = root_resolved.joinpath(*posix_p.parts).resolve()
        try:
            target_resolved.relative_to(root_resolved)
        except ValueError:
            raise ValueError(f"OME-Zarr dataset path {ds_path!r} escapes the store directory") from None
    return "/".join(posix_p.parts)


def _extract_ngff_metadata(
    attrs: dict[str, Any],
    *,
    level: int = 0,
) -> tuple[
    str | None,
    list[str] | None,
    tuple[float | None, float | None, float | None] | None,
    str | None,
    list[str | None] | None,
    float | None,
    str | None,
    int,
    str | None,
    tuple[str, str, str] | None,
]:
    """Extract dataset path, axes, pixel sizes, unit, channel names, time, levels, version from OME-NGFF attrs.

    The last element is the per-axis ``(x, y, z)`` unit triple, or None when no spatial
    axis declares a unit (the default length unit then applies to all three). When any
    spatial axis declares one, an axis that does not is ``"pixel"`` rather than borrowing
    a neighbour's unit, and an axis absent from the image takes the X unit.
    """
    if not isinstance(attrs, dict):
        raise ValueError(f"OME-Zarr attributes must be a JSON object; got {type(attrs).__name__}")
    ome_root = attrs.get("ome") if isinstance(attrs.get("ome"), dict) else {}
    multiscales = attrs.get("multiscales")
    if not multiscales and ome_root:
        multiscales = ome_root.get("multiscales")

    ds_path: str | None = None
    axes_names: list[str] | None = None
    pixel_sizes: tuple[float | None, float | None, float | None] | None = None
    unit: str | None = None
    axis_unit_triple: tuple[str, str, str] | None = None
    time_increment: float | None = None
    time_unit: str | None = None
    n_levels = 1
    ome_version: str | None = None

    if ome_root and ome_root.get("version") is not None:
        ome_version = str(ome_root["version"])

    if isinstance(multiscales, list) and multiscales:
        ms = multiscales[0]
        if not isinstance(ms, dict):
            raise ValueError(f"OME-Zarr multiscales[0] must be a JSON object; got {type(ms).__name__}")
        if ome_version is None and ms.get("version") is not None:
            ome_version = str(ms["version"])
        raw_datasets = ms.get("datasets")
        if raw_datasets is None:
            datasets: list[Any] = []
        elif isinstance(raw_datasets, list):
            datasets = raw_datasets
        else:
            raise ValueError(
                f"OME-Zarr datasets must be a JSON array; got {type(raw_datasets).__name__}"
            )
        if datasets:
            n_levels = len(datasets)
            if level < 0 or level >= len(datasets):
                raise ValueError(
                    f"Requested OME-Zarr pyramid level {level} is out of range (0..{len(datasets) - 1})"
                )
            ds_entry = datasets[level]
            if isinstance(ds_entry, dict):
                ds_path = ds_entry.get("path")
        elif level != 0:
            raise ValueError(f"Requested OME-Zarr pyramid level {level}, but no datasets are declared")
        raw_axes = ms.get("axes")
        if raw_axes is not None:
            if not isinstance(raw_axes, list):
                raise ValueError(
                    f"OME-Zarr axes must be a JSON array; got {type(raw_axes).__name__}"
                )
            axes_names = []
            axis_units: dict[str, str] = {}
            for ax in raw_axes:
                if isinstance(ax, dict):
                    name = str(ax.get("name", "")).upper()
                    axes_names.append(name)
                    if ax.get("unit"):
                        axis_units[name] = str(ax["unit"])
                else:
                    axes_names.append(str(ax).upper())
            if datasets and isinstance(datasets[level], dict):
                raw_transforms = datasets[level].get("coordinateTransformations")
                if raw_transforms is None:
                    transforms: list[Any] = []
                elif isinstance(raw_transforms, list):
                    transforms = raw_transforms
                else:
                    raise ValueError(
                        "OME-Zarr coordinateTransformations must be a JSON array; "
                        f"got {type(raw_transforms).__name__}"
                    )
                for tr in transforms:
                    if isinstance(tr, dict) and tr.get("type") == "scale":
                        raw_scale = tr.get("scale")
                        if raw_scale is None:
                            scale: list[Any] = []
                        elif isinstance(raw_scale, list):
                            scale = raw_scale
                        else:
                            raise ValueError(
                                f"OME-Zarr scale transform must be a JSON array; got {type(raw_scale).__name__}"
                            )
                        if len(scale) == len(axes_names):
                            scale_map = dict(zip(axes_names, scale, strict=False))
                            px = _parse_positive_float(str(scale_map["X"])) if "X" in scale_map else None
                            py = _parse_positive_float(str(scale_map["Y"])) if "Y" in scale_map else None
                            pz = _parse_positive_float(str(scale_map["Z"])) if "Z" in scale_map else None
                            pt = _parse_positive_float(str(scale_map["T"])) if "T" in scale_map else None
                            if any(v is not None for v in (px, py, pz)):
                                pixel_sizes = (px, py, pz)
                                spatial = [ax for ax in "XYZ" if ax in axes_names]
                                if any(axis_units.get(ax) for ax in spatial):
                                    unit = axis_units.get("X") or ("pixel" if "X" in spatial else None)
                                    if unit is None:
                                        unit = next(axis_units[ax] for ax in spatial if axis_units.get(ax))
                                    y_unit, z_unit = (
                                        (axis_units.get(ax) or "pixel") if ax in spatial else unit
                                        for ax in "YZ"
                                    )
                                    axis_unit_triple = (unit, y_unit, z_unit)
                                else:
                                    unit = "µm"
                            if pt is not None:
                                time_increment = pt
                                time_unit = axis_units.get("T")
                        break

    channel_names: list[str | None] | None = None
    omero = attrs.get("omero") or (ome_root.get("omero") if ome_root else None)
    if isinstance(omero, dict) and isinstance(omero.get("channels"), list):
        channel_names = [
            ch.get("label") if isinstance(ch, dict) else None
            for ch in omero["channels"]
        ]

    return (
        ds_path,
        axes_names,
        pixel_sizes,
        unit,
        channel_names,
        time_increment,
        time_unit,
        n_levels,
        ome_version,
        axis_unit_triple,
    )


def _extract_ngff_omero_metadata(
    attrs: dict[str, Any],
    ome_root: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Parse `omero.channels` and `omero.rdefs.model` defensively from NGFF attributes."""
    if not isinstance(attrs, Mapping):
        return None
    resolved_ome = (
        ome_root
        if isinstance(ome_root, Mapping)
        else (attrs.get("ome") if isinstance(attrs.get("ome"), Mapping) else {})
    )
    omero = attrs.get("omero")
    if not isinstance(omero, Mapping) and isinstance(resolved_ome, Mapping):
        omero = resolved_ome.get("omero")
    if not isinstance(omero, Mapping):
        return None

    model: str | None = None
    rdefs = omero.get("rdefs")
    if isinstance(rdefs, Mapping):
        raw_model = rdefs.get("model")
        if isinstance(raw_model, str):
            norm_model = raw_model.strip().lower()
            if norm_model in ("color", "colour"):
                model = "color"
            elif norm_model in ("greyscale", "grayscale"):
                model = "greyscale"

    parsed_channels: list[dict[str, Any]] = []
    channels_raw = omero.get("channels")
    if isinstance(channels_raw, list):
        for ch in channels_raw:
            if not isinstance(ch, Mapping):
                parsed_channels.append(
                    {
                        "label": None,
                        "color": None,
                        "rgb": None,
                        "window": None,
                        "display_range": None,
                        "active": None,
                        "inverted": False,
                    }
                )
                continue

            raw_label = ch.get("label")
            label = raw_label.strip() if isinstance(raw_label, str) and raw_label.strip() else None

            parsed_color = _parse_hex_rgb(ch.get("color"))
            rgb, color_hex = parsed_color if parsed_color is not None else (None, None)

            window_dict: dict[str, float] | None = None
            display_range: tuple[float, float] | None = None
            win_raw = ch.get("window")
            if isinstance(win_raw, Mapping):
                w_start = _parse_finite_float(win_raw.get("start"))
                w_end = _parse_finite_float(win_raw.get("end"))
                w_min = _parse_finite_float(win_raw.get("min"))
                w_max = _parse_finite_float(win_raw.get("max"))
                win_clean: dict[str, float] = {}
                for k, v in (("min", w_min), ("max", w_max), ("start", w_start), ("end", w_end)):
                    if v is not None:
                        win_clean[k] = v
                if win_clean:
                    window_dict = win_clean
                if w_start is not None and w_end is not None and w_start <= w_end:
                    display_range = (w_start, w_end)
                elif w_min is not None and w_max is not None and w_min <= w_max:
                    display_range = (w_min, w_max)

            raw_active = ch.get("active")
            active = raw_active if isinstance(raw_active, bool) else None
            raw_inverted = ch.get("inverted")
            inverted = raw_inverted if isinstance(raw_inverted, bool) else False

            parsed_channels.append(
                {
                    "label": label,
                    "color": color_hex,
                    "rgb": rgb,
                    "window": window_dict,
                    "display_range": display_range,
                    "active": active,
                    "inverted": inverted,
                }
            )

    if not parsed_channels and model is None:
        return None
    return {"channels": parsed_channels, "model": model}


def _decode_zarr_fill_value(raw_val: Any, dtype: np.dtype) -> Any:
    if raw_val is None:
        return 0.0 if np.issubdtype(dtype, np.floating) else 0
    if isinstance(raw_val, str):
        lower = raw_val.lower()
        if lower == "nan":
            return float("nan")
        if lower == "infinity":
            return float("inf")
        if lower == "-infinity":
            return float("-inf")
    return raw_val


class _UnsupportedPureZarrCodec(ValueError):
    """A Zarr feature the pure-Python reader does not decode, found before any allocation.

    `open_zarr` hands such a store to the external `zarr` package when it is installed,
    and re-raises this error when it is not.
    """


_PURE_ZARR_COMPRESSORS: frozenset[str] = frozenset({"zlib", "gzip", "bz2", "lzma"})


def _zarr_chunk_array(
    buf: bytes,
    dtype: np.dtype,
    shape: tuple[int, ...],
    *,
    order: str = "C",
    where: str = "",
) -> np.ndarray:
    """View decoded chunk bytes as ``shape``, refusing a chunk of the wrong length."""
    expected = math.prod(shape) * dtype.itemsize
    if len(buf) != expected:
        raise ValueError(
            f"Zarr chunk {where or '?'} decodes to {len(buf)} bytes, expected {expected} "
            f"for shape {shape} of {dtype}. The store may be corrupt."
        )
    return np.frombuffer(buf, dtype=dtype).reshape(shape, order=order)


def _preflight_v2_codecs(meta: Mapping[str, Any]) -> str | None:
    """The v2 compressor id the pure reader will apply, or raise before anything is allocated."""
    filters = meta.get("filters")
    if filters:
        ids = [f.get("id") if isinstance(f, Mapping) else f for f in filters]
        raise _UnsupportedPureZarrCodec(f"Zarr v2 filters {ids!r} are not decoded by the pure-Python reader")
    compressor = meta.get("compressor")
    if compressor is None:
        return None
    if not isinstance(compressor, Mapping):
        raise ValueError(f"Malformed Zarr v2 compressor {compressor!r}")
    codec_id = str(compressor.get("id", "")).lower()
    if codec_id not in _PURE_ZARR_COMPRESSORS:
        raise _UnsupportedPureZarrCodec(
            f"Zarr v2 compressor {compressor.get('id')!r} is not decoded by the pure-Python reader"
        )
    if codec_id == "lzma" and (compressor.get("filters") or compressor.get("format") == lzma.FORMAT_RAW):
        raise _UnsupportedPureZarrCodec("Raw-format Zarr v2 lzma chunks are not decoded by the pure-Python reader")
    return codec_id


def _decompress_bytes(raw: bytes, codec_id: str | None) -> bytes:
    if not codec_id or codec_id == "raw":
        return raw
    cid = codec_id.lower()
    if cid == "zlib":
        return zlib.decompress(raw)
    if cid == "gzip":
        return gzip.decompress(raw)
    if cid == "bz2":
        return bz2.decompress(raw)
    if cid == "lzma":
        return lzma.decompress(raw)
    raise ValueError(f"Unsupported pure-Python Zarr compression codec: {codec_id!r}")


def _read_pure_zarr_v2_array(arr_dir: pathlib.Path) -> np.ndarray:
    meta = json.loads((arr_dir / ".zarray").read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError(f"{arr_dir}: Zarr v2 .zarray must be a JSON object, got {type(meta).__name__}")
    raw_shape = meta.get("shape")
    raw_chunks = meta.get("chunks")
    if not isinstance(raw_shape, list) or not isinstance(raw_chunks, list) or "dtype" not in meta:
        raise ValueError(f"{arr_dir}: Zarr v2 .zarray must declare list shape, list chunks, and dtype")
    try:
        shape = tuple(int(d) for d in raw_shape)
        chunk_shape = tuple(int(c) for c in raw_chunks)
        dtype = np.dtype(meta["dtype"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{arr_dir}: malformed Zarr v2 .zarray metadata: {exc}") from exc
    order = str(meta.get("order", "C"))
    sep = str(meta.get("dimension_separator", "."))
    fill_val = _decode_zarr_fill_value(meta.get("fill_value", 0), dtype)

    # Everything that can refuse the store is checked before `out` is allocated.
    if dtype.hasobject or dtype.fields is not None or dtype.kind == "V":
        raise _UnsupportedPureZarrCodec(f"Zarr v2 dtype {meta['dtype']!r} is not decoded by the pure-Python reader")
    if order not in ("C", "F"):
        raise ValueError(f"{arr_dir}: Zarr v2 order must be 'C' or 'F', got {order!r}")
    if len(chunk_shape) != len(shape) or any(c <= 0 for c in chunk_shape):
        raise ValueError(f"{arr_dir}: Zarr v2 chunks {chunk_shape} do not fit shape {shape}")
    codec_id = _preflight_v2_codecs(meta)

    out = np.full(shape, fill_val, dtype=dtype)
    if not shape:
        chunk_file = arr_dir / "0"
        if chunk_file.is_file():
            buf = _decompress_bytes(chunk_file.read_bytes(), codec_id)
            return _zarr_chunk_array(buf, dtype, (), order=order, where="0").copy()
        return out

    counts = [max(1, math.ceil(s / c)) for s, c in zip(shape, chunk_shape, strict=False)]
    for idx in itertools.product(*(range(n) for n in counts)):
        rel = sep.join(str(k) for k in idx)
        chunk_file = arr_dir.joinpath(*rel.split("/")) if "/" in rel else arr_dir / rel
        if not chunk_file.is_file():
            continue
        raw = _decompress_bytes(chunk_file.read_bytes(), codec_id)
        chunk_arr = _zarr_chunk_array(raw, dtype, chunk_shape, order=order, where=rel)
        slices = tuple(slice(k * c, min((k + 1) * c, s)) for k, c, s in zip(idx, chunk_shape, shape, strict=False))
        sub_slices = tuple(slice(0, sl.stop - sl.start) for sl in slices)
        out[slices] = chunk_arr[sub_slices]

    return np.ascontiguousarray(out, dtype=dtype.newbyteorder("="))


def _zarr_v3_dtype(data_type: str) -> np.dtype:
    mapping = {
        "bool": np.bool_,
        "int8": np.int8,
        "int16": np.int16,
        "int32": np.int32,
        "int64": np.int64,
        "uint8": np.uint8,
        "uint16": np.uint16,
        "uint32": np.uint32,
        "uint64": np.uint64,
        "float16": np.float16,
        "float32": np.float32,
        "float64": np.float64,
    }
    key = str(data_type).strip().lower()
    if key in mapping:
        return np.dtype(mapping[key])
    return np.dtype(data_type)


def _v3_codec_entry(codec: Any) -> tuple[str, Mapping[str, Any]]:
    if isinstance(codec, str):
        return codec.lower(), {}
    if isinstance(codec, Mapping):
        cfg = codec.get("configuration") or {}
        if not isinstance(cfg, Mapping):
            raise ValueError(f"Malformed Zarr v3 codec configuration {codec!r}")
        return str(codec.get("name", "")).lower(), cfg
    raise ValueError(f"Malformed Zarr v3 codec entry {codec!r}")


def _v3_transpose_order(cfg: Mapping[str, Any], ndim: int) -> tuple[int, ...]:
    raw = cfg.get("order")
    if raw == "C":  # early v3 drafts spelled the two memory orders as letters
        return tuple(range(ndim))
    if raw == "F":
        return tuple(reversed(range(ndim)))
    if (
        not isinstance(raw, (list, tuple))
        or not all(isinstance(x, int) and not isinstance(x, bool) for x in raw)
        or sorted(raw) != list(range(ndim))
    ):
        raise ValueError(f"Zarr v3 transpose order {raw!r} is not a permutation of {ndim} axes")
    return tuple(raw)


def _plan_v3_codecs(codecs: Any, ndim: int) -> tuple[list[tuple[int, ...]], str, list[str]]:
    """Validate a v3 codec chain as ``transpose* bytes compressor*`` before any chunk is read.

    Returns the transpose orders, the ``bytes`` endianness and the compressors, each in
    encoding order. A codec the pure reader cannot decode (``sharding_indexed``,
    ``blosc``, ``zstd``, ``crc32c``, ...) raises `_UnsupportedPureZarrCodec` so the store
    can go to the external `zarr` package; a chain that is malformed raises ValueError.
    """
    if not isinstance(codecs, list) or not codecs:
        raise ValueError(f"Zarr v3 codecs must be a non-empty list, got {codecs!r}")
    entries = [_v3_codec_entry(c) for c in codecs]
    for name, _ in entries:
        if name not in ("transpose", "bytes") and name not in _PURE_ZARR_COMPRESSORS:
            raise _UnsupportedPureZarrCodec(f"Zarr v3 codec {name!r} is not decoded by the pure-Python reader")

    transposes: list[tuple[int, ...]] = []
    endian: str | None = None
    compressors: list[str] = []
    for name, cfg in entries:
        if name == "transpose":
            if endian is not None:
                raise ValueError("Zarr v3 array->array codec 'transpose' must precede the 'bytes' codec")
            transposes.append(_v3_transpose_order(cfg, ndim))
        elif name == "bytes":
            if endian is not None:
                raise ValueError("Zarr v3 codec chain declares more than one array->bytes codec")
            endian = str(cfg.get("endian", "little")).lower()
            if endian not in ("little", "big"):
                raise ValueError(f"Zarr v3 bytes codec endian must be 'little' or 'big', got {endian!r}")
        else:
            if endian is None:
                raise ValueError(f"Zarr v3 bytes->bytes codec {name!r} must follow the 'bytes' codec")
            compressors.append(name)
    if endian is None:
        raise ValueError("Zarr v3 codec chain has no array->bytes codec")
    return transposes, endian, compressors


def _decode_v3_chunk(
    raw: bytes,
    codecs: list[dict[str, Any]],
    chunk_shape: tuple[int, ...],
    base_dtype: np.dtype,
    *,
    where: str = "",
) -> np.ndarray:
    """Undo a v3 codec chain: decompress, view at the *encoded* shape, then invert each transpose."""
    transposes, endian, compressors = _plan_v3_codecs(codecs, len(chunk_shape))
    data = raw
    for name in reversed(compressors):
        data = _decompress_bytes(data, name)

    array_dtype = base_dtype
    if array_dtype.itemsize > 1:
        array_dtype = array_dtype.newbyteorder("<" if endian == "little" else ">")

    # Encoding applied each transpose to the array before `bytes` serialised it in C order,
    # so the bytes describe the transposed shape, not `chunk_shape`.
    encoded_shape = tuple(chunk_shape)
    for perm in transposes:
        encoded_shape = tuple(encoded_shape[ax] for ax in perm)
    arr = _zarr_chunk_array(data, array_dtype, encoded_shape, where=where)
    for perm in reversed(transposes):
        arr = np.transpose(arr, np.argsort(perm))
    return arr


def _read_pure_zarr_v3_array(arr_dir: pathlib.Path) -> np.ndarray:
    meta = json.loads((arr_dir / "zarr.json").read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError(f"{arr_dir}: Zarr v3 zarr.json must be a JSON object, got {type(meta).__name__}")
    if meta.get("node_type") != "array":
        raise ValueError(f"{arr_dir}: expected Zarr v3 array node, got {meta.get('node_type')!r}")
    raw_shape = meta.get("shape")
    if not isinstance(raw_shape, list) or "data_type" not in meta:
        raise ValueError(f"{arr_dir}: Zarr v3 array zarr.json must declare list shape and data_type")
    try:
        shape = tuple(int(d) for d in raw_shape)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{arr_dir}: malformed Zarr v3 shape {raw_shape!r}") from exc
    try:
        dtype = _zarr_v3_dtype(meta["data_type"])
    except TypeError as exc:
        raise _UnsupportedPureZarrCodec(
            f"Zarr v3 data_type {meta['data_type']!r} is not decoded by the pure-Python reader"
        ) from exc
    raw_grid = meta.get("chunk_grid")
    if raw_grid is None:
        grid: dict[str, Any] = {}
    elif isinstance(raw_grid, dict):
        grid = raw_grid
    else:
        raise ValueError(
            f"{arr_dir}: Zarr v3 chunk_grid must be a JSON object, got {type(raw_grid).__name__}"
        )
    if str(grid.get("name", "regular")).lower() != "regular":
        raise _UnsupportedPureZarrCodec(f"Zarr v3 chunk grid {grid.get('name')!r} is not read by the pure-Python reader")
    if meta.get("storage_transformers"):
        raise _UnsupportedPureZarrCodec("Zarr v3 storage transformers are not applied by the pure-Python reader")
    grid_cfg = grid.get("configuration")
    if not isinstance(grid_cfg, dict):
        raise ValueError(f"{arr_dir}: Zarr v3 chunk_grid.configuration must be a JSON object")
    raw_chunk_shape = grid_cfg.get("chunk_shape")
    if not isinstance(raw_chunk_shape, list) or any(isinstance(c, bool) for c in raw_chunk_shape):
        raise ValueError(f"{arr_dir}: Zarr v3 chunk_grid.configuration.chunk_shape must be a JSON array")
    try:
        chunk_shape = tuple(int(c) for c in raw_chunk_shape)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{arr_dir}: malformed Zarr v3 chunk_shape {raw_chunk_shape!r}") from exc
    if len(chunk_shape) != len(shape) or any(c <= 0 for c in chunk_shape):
        raise ValueError(f"{arr_dir}: Zarr v3 chunk shape {chunk_shape} does not fit shape {shape}")
    raw_encoding = meta.get("chunk_key_encoding")
    if raw_encoding is None:
        encoding: dict[str, Any] = {"name": "default", "configuration": {"separator": "/"}}
    elif isinstance(raw_encoding, dict):
        encoding = raw_encoding
    else:
        raise ValueError(
            f"{arr_dir}: Zarr v3 chunk_key_encoding must be a JSON object, got {type(raw_encoding).__name__}"
        )
    enc_name = str(encoding.get("name", "default")).lower()
    if enc_name not in ("default", "v2"):
        raise _UnsupportedPureZarrCodec(f"Zarr v3 chunk key encoding {enc_name!r} is not read by the pure-Python reader")
    raw_enc_cfg = encoding.get("configuration")
    if raw_enc_cfg is None:
        enc_cfg: dict[str, Any] = {}
    elif isinstance(raw_enc_cfg, dict):
        enc_cfg = raw_enc_cfg
    else:
        raise ValueError(
            f"{arr_dir}: Zarr v3 chunk_key_encoding.configuration must be a JSON object, "
            f"got {type(raw_enc_cfg).__name__}"
        )
    sep = str(enc_cfg.get("separator", "/" if enc_name == "default" else "."))
    fill_val = _decode_zarr_fill_value(meta.get("fill_value", 0), dtype)
    codecs = meta.get("codecs") or [{"name": "bytes", "configuration": {"endian": "little"}}]
    _plan_v3_codecs(codecs, len(shape))  # refuse the chain before `out` is allocated

    native_dtype = dtype.newbyteorder("=")
    out = np.full(shape, fill_val, dtype=native_dtype)

    if not shape:
        rel = "c" if enc_name == "default" else "0"
        chunk_file = arr_dir / rel
        if chunk_file.is_file():
            arr = _decode_v3_chunk(chunk_file.read_bytes(), codecs, (), dtype, where=rel)
            return np.asarray(arr, dtype=native_dtype).copy()
        return out

    counts = [max(1, math.ceil(s / c)) for s, c in zip(shape, chunk_shape, strict=False)]
    for idx in itertools.product(*(range(n) for n in counts)):
        if enc_name == "default":
            parts = ["c"] + [str(k) for k in idx]
            rel = sep.join(parts)
        else:
            rel = sep.join(str(k) for k in idx)
        chunk_file = arr_dir.joinpath(*rel.split("/")) if "/" in rel else arr_dir / rel
        if not chunk_file.is_file():
            continue
        chunk_arr = _decode_v3_chunk(chunk_file.read_bytes(), codecs, chunk_shape, dtype, where=rel)
        slices = tuple(slice(k * c, min((k + 1) * c, s)) for k, c, s in zip(idx, chunk_shape, shape, strict=False))
        sub_slices = tuple(slice(0, sl.stop - sl.start) for sl in slices)
        out[slices] = chunk_arr[sub_slices]

    return np.ascontiguousarray(out, dtype=native_dtype)


def _discover_zarr_level_dirs(root: pathlib.Path, zarr_format: int) -> list[pathlib.Path]:
    marker = ".zarray" if zarr_format == 2 else "zarr.json"
    candidates: list[pathlib.Path] = []
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        if not child.is_dir():
            continue
        m_file = child / marker
        if not m_file.is_file():
            continue
        if zarr_format == 3:
            try:
                node = json.loads(m_file.read_text(encoding="utf-8"))
                if node.get("node_type") != "array":
                    continue
            except Exception:
                continue
        candidates.append(child)
    return candidates


_NgffMeta = tuple[Any, ...]


def _apply_omero_display(imp: ImagePlus, omero_meta: dict[str, Any] | None) -> ImagePlus:
    """Apply parsed `omero.channels` and `omero.rdefs.model` display metadata onto `imp`."""
    if not omero_meta or imp.image_type == COLOR_RGB:
        return imp
    ch_entries = omero_meta.get("channels") or []
    if not ch_entries:
        return imp

    n_c = max(1, int(imp.n_channels))
    existing_ranges = [(lut.min, lut.max) for lut in imp.luts]

    if n_c == 1:
        entry = ch_entries[0]
        rgb = entry.get("rgb")
        inverted = bool(entry.get("inverted"))
        dr = entry.get("display_range")
        if rgb is None and not inverted and dr is None:
            return imp
        lut = composite_image.lut_from_color(rgb) if rgb is not None else imp.luts[0].copy()
        if inverted:
            lut = lut.create_inverted_lut()
        if dr is not None:
            lo, hi = dr
            lut.min, lut.max = float(lo), float(hi)
            imp.luts = [lut]
            if lo < hi:
                imp.set_display_range(lo, hi)
        else:
            if existing_ranges and existing_ranges[0][0] is not None and existing_ranges[0][1] is not None:
                lut.min, lut.max = existing_ranges[0]
            imp.luts = [lut]
        imp._color_model = Lut(imp.luts[0].palette.copy(), min=imp.luts[0].min, max=imp.luts[0].max)
        return imp

    mode = (
        composite_image.GRAYSCALE
        if omero_meta.get("model") == "greyscale"
        else composite_image.COMPOSITE
    )
    imp = composite_image.wrap(imp, mode)
    has_custom = False
    for c in range(n_c):
        entry = ch_entries[c] if c < len(ch_entries) else {}
        rgb = entry.get("rgb")
        inverted = bool(entry.get("inverted"))
        dr = entry.get("display_range")
        if rgb is not None:
            lut = composite_image.lut_from_color(rgb)
            has_custom = True
        else:
            lut = imp.luts[c].copy()
        if inverted:
            lut = lut.create_inverted_lut()
            has_custom = True
        if dr is not None:
            lut.min, lut.max = float(dr[0]), float(dr[1])
        elif (
            c < len(existing_ranges)
            and existing_ranges[c][0] is not None
            and existing_ranges[c][1] is not None
        ):
            lut.min, lut.max = existing_ranges[c]
        imp.luts[c] = lut

    if has_custom:
        imp.custom_luts = True

    for c in range(min(len(ch_entries), len(imp.active_channels))):
        active = ch_entries[c].get("active")
        if active is not None:
            imp.active_channels[c] = bool(active)

    return imp


def _zarr_image_plus(
    path: pathlib.Path,
    arr: Any,
    meta: _NgffMeta,
    omero_meta: dict[str, Any] | None = None,
) -> ImagePlus:
    """Build the ImagePlus for an opened Zarr array with its NGFF calibration, per axis."""
    _, axes_names, pixel_sizes, unit, channel_names, time_inc, time_unit, _, _, axis_units = meta
    imp = array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes_names,
        pixel_sizes=pixel_sizes,
        unit=unit,
        channel_names=channel_names,
    )
    if axis_units is not None:
        cal = imp.calibration
        y_unit, z_unit = (_normalize_unit(u) for u in axis_units[1:])
        if y_unit != cal.unit:
            cal.set_y_unit(y_unit)
        if z_unit != cal.unit:
            cal.set_z_unit(z_unit)
    if time_inc is not None and time_inc > 0.0:
        imp.calibration.frame_interval = time_inc
        if time_unit:
            imp.calibration.set_time_unit(time_unit)
    return _apply_omero_display(imp, omero_meta)


def _open_pure_zarr(path: pathlib.Path, level_int: int) -> ImagePlus | None:
    """Open a Zarr v2/v3 store without the `zarr` package, or None if it is not one we can locate."""
    if path.is_dir() and (path / "zarr.json").is_file():
        root_meta = json.loads((path / "zarr.json").read_text(encoding="utf-8"))
        if not isinstance(root_meta, dict):
            raise ValueError(
                f"{path.name}: Zarr v3 zarr.json must be a JSON object, got {type(root_meta).__name__}"
            )
        raw_attrs = root_meta.get("attributes")
        if raw_attrs is None:
            attrs: dict[str, Any] = {}
        elif isinstance(raw_attrs, dict):
            attrs = raw_attrs
        else:
            raise ValueError(
                f"{path.name}: Zarr v3 attributes must be a JSON object, got {type(raw_attrs).__name__}"
            )
        omero_meta = _extract_ngff_omero_metadata(attrs)
        if root_meta.get("node_type") == "array":
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {path.name}")
            meta = _extract_ngff_metadata(attrs, level=0)
            return _zarr_image_plus(path, _read_pure_zarr_v3_array(path), meta, omero_meta=omero_meta)
        meta = _extract_ngff_metadata(attrs, level=level_int)
        ds_path = meta[0]
        if ds_path is not None:
            safe_ds = _validate_ngff_dataset_path(ds_path, path)
            arr_dir = path.joinpath(*safe_ds.split("/"))
        else:
            children = _discover_zarr_level_dirs(path, 3)
            if not children:
                raise ValueError(f"{path.name}: Zarr v3 group contains no arrays")
            if level_int >= len(children):
                raise ValueError(
                    f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(children) - 1})"
                )
            arr_dir = children[level_int]
        return _zarr_image_plus(path, _read_pure_zarr_v3_array(arr_dir), meta, omero_meta=omero_meta)

    if path.is_dir() and ((path / ".zgroup").is_file() or (path / ".zarray").is_file()):
        attrs = (
            json.loads((path / ".zattrs").read_text(encoding="utf-8"))
            if (path / ".zattrs").is_file()
            else {}
        )
        if not isinstance(attrs, dict):
            raise ValueError(
                f"{path.name}: Zarr v2 .zattrs must be a JSON object, got {type(attrs).__name__}"
            )
        omero_meta = _extract_ngff_omero_metadata(attrs)
        if (path / ".zarray").is_file():
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {path.name}")
            meta = _extract_ngff_metadata(attrs, level=0)
            return _zarr_image_plus(path, _read_pure_zarr_v2_array(path), meta, omero_meta=omero_meta)

        meta = _extract_ngff_metadata(attrs, level=level_int)
        ds_path = meta[0]
        if ds_path is not None:
            safe_ds = _validate_ngff_dataset_path(ds_path, path)
            ds_dir = path.joinpath(*safe_ds.split("/"))
            if (ds_dir / ".zarray").is_file():
                return _zarr_image_plus(path, _read_pure_zarr_v2_array(ds_dir), meta, omero_meta=omero_meta)
        if ds_path is None:
            children = _discover_zarr_level_dirs(path, 2)
            if children:
                if level_int >= len(children):
                    raise ValueError(
                        f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(children) - 1})"
                    )
                return _zarr_image_plus(path, _read_pure_zarr_v2_array(children[level_int]), meta, omero_meta=omero_meta)
    return None


def open_zarr(path: str | os.PathLike[str], level: int = 0) -> ImagePlus:
    """Open an OME-NGFF v0.4 / v0.5 `.ome.zarr` / `.zarr` store cleanly (pure-Python or via `zarr`).

    The pure-Python reader goes first. A store it cannot decode (a codec, filter or
    layout it refuses before allocating anything) goes to the `zarr` package when it is
    installed; when it is not, that refusal is re-raised with the install hint.
    """
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")

    path = pathlib.Path(path)

    unsupported: _UnsupportedPureZarrCodec | None = None
    try:
        imp = _open_pure_zarr(path, level_int)
    except _UnsupportedPureZarrCodec as exc:
        unsupported = exc
    else:
        if imp is not None:
            return imp

    try:
        zarr = importlib.import_module("zarr")
    except ImportError as exc:
        if unsupported is not None:
            raise _UnsupportedPureZarrCodec(
                f"{path.name}: {unsupported}. Install the `zarr` package (pip install zarr) to open it."
            ) from unsupported
        raise _missing_format_error(".ome.zarr / .zarr", "zarr", "zarr") from exc

    root = zarr.open(str(path), mode="r")
    attrs = dict(getattr(root, "attrs", {}) or {})
    meta = _extract_ngff_metadata(attrs, level=level_int)
    omero_meta = _extract_ngff_omero_metadata(attrs)
    ds_path = meta[0]

    if ds_path is not None:
        safe_ds = _validate_ngff_dataset_path(ds_path, path)
        arr = np.asarray(root[safe_ds])
    elif hasattr(root, "shape") and hasattr(root, "dtype"):
        if level_int != 0:
            raise ValueError(f"Requested level {level_int} on single Zarr array {path.name}")
        arr = np.asarray(root)
    elif hasattr(root, "keys"):
        keys = sorted(list(root.keys()))
        if not keys:
            raise ValueError(f"{path.name}: Zarr group contains no arrays")
        if level_int >= len(keys):
            raise ValueError(
                f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(keys) - 1})"
            )
        selected_key = str(level_int) if str(level_int) in keys else keys[level_int]
        arr = np.asarray(root[selected_key])
    else:
        arr = np.asarray(root)

    return _zarr_image_plus(path, arr, meta, omero_meta=omero_meta)


# --------------------------------------------------------------------------
# HandleExtraFileTypes dispatcher & idempotent registration
# --------------------------------------------------------------------------
def open_extra(path: str | os.PathLike[str]) -> ImagePlus | None:
    """Dispatch non-IJ1 scientific & microscope image formats; return `None` if unclaimed."""
    p = pathlib.Path(path)
    lower = p.name.lower()

    if lower.endswith((".npy", ".npz")):
        return open_numpy(p)
    if lower.endswith((".nii.gz", ".nii")):
        return open_nifti(p)
    if lower.endswith((".mrc", ".map")):
        return open_mrc(p)
    if lower.endswith(".nrrd"):
        return open_nrrd(p)
    if lower.endswith((".bmp", ".dib", ".webp")):
        return open_pillow(p)
    if lower.endswith(".nd2"):
        return open_nd2(p)
    if lower.endswith(".czi"):
        return open_czi(p)
    if lower.endswith(".lif"):
        return open_lif(p)
    if lower.endswith((".ome.zarr", ".zarr")):
        return open_zarr(p)
    return None


def open_virtual_tiff(path: str | os.PathLike[str], *, cache_size: int = 4) -> ImagePlus:
    """Open a TIFF or OME-TIFF lazily via `pyfiji.ext.virtual_stack.open_virtual_tiff`."""
    from pyfiji.ext.virtual_stack import open_virtual_tiff as _open_virtual_tiff

    return _open_virtual_tiff(path, cache_size=cache_size)


def _path_size_bytes(p: pathlib.Path) -> int:
    if p.is_file():
        return int(p.stat().st_size)
    if p.is_dir():
        total = 0
        for item in p.rglob("*"):
            if item.is_file():
                try:
                    total += int(item.stat().st_size)
                except OSError:
                    pass
        return total
    return 0


def _dims_from_shape_axes(shape: list[int] | None, axes: str | None) -> dict[str, int]:
    dims = {"x": 1, "y": 1, "z": 1, "c": 1, "t": 1}
    if not shape:
        return dims
    if axes and len(axes) == len(shape):
        for ax, size in zip(axes.upper(), shape, strict=False):
            val = int(size)
            if ax == "X":
                dims["x"] = val
            elif ax == "Y":
                dims["y"] = val
            elif ax in ("Z", "I", "Q"):
                dims["z"] = val
            elif ax in ("C", "S"):
                dims["c"] = val
            elif ax == "T":
                dims["t"] = val
    elif len(shape) == 2:
        dims["y"], dims["x"] = int(shape[0]), int(shape[1])
    elif len(shape) == 3:
        if shape[-1] in (3, 4):
            dims["y"], dims["x"], dims["c"] = int(shape[0]), int(shape[1]), int(shape[2])
        else:
            dims["z"], dims["y"], dims["x"] = int(shape[0]), int(shape[1]), int(shape[2])
    elif len(shape) == 4:
        dims["t"], dims["z"], dims["y"], dims["x"] = [int(v) for v in shape]
    elif len(shape) >= 5:
        dims["t"], dims["c"], dims["z"], dims["y"], dims["x"] = [int(v) for v in shape[-5:]]
    return dims


def _inspect_zarr_metadata(p: pathlib.Path) -> dict[str, Any]:
    is_v3 = (p / "zarr.json").is_file()
    if is_v3:
        root_meta = json.loads((p / "zarr.json").read_text(encoding="utf-8"))
        if not isinstance(root_meta, dict):
            raise ValueError(
                f"{p.name}: Zarr v3 zarr.json must be a JSON object, got {type(root_meta).__name__}"
            )
        node_type = root_meta.get("node_type")
        raw_attrs = root_meta.get("attributes")
        if raw_attrs is None:
            attrs: dict[str, Any] = {}
        elif isinstance(raw_attrs, dict):
            attrs = raw_attrs
        else:
            raise ValueError(
                f"{p.name}: Zarr v3 attributes must be a JSON object, got {type(raw_attrs).__name__}"
            )
        ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver, _ = (
            _extract_ngff_metadata(attrs, level=0)
        )
        if node_type == "array":
            arr_meta: Any = root_meta
            n_levels = 1
        else:
            safe_ds_dir: pathlib.Path | None = None
            if ds_path is not None:
                safe_ds = _validate_ngff_dataset_path(ds_path, p)
                candidate = p.joinpath(*safe_ds.split("/"))
                if (candidate / "zarr.json").is_file():
                    safe_ds_dir = candidate
            if safe_ds_dir is not None:
                arr_dir = safe_ds_dir
            else:
                children = _discover_zarr_level_dirs(p, 3)
                if children:
                    arr_dir = children[0]
                    n_levels = max(n_levels, len(children))
                else:
                    arr_dir = None
            arr_meta = (
                json.loads((arr_dir / "zarr.json").read_text(encoding="utf-8"))
                if arr_dir is not None and (arr_dir / "zarr.json").is_file()
                else None
            )
        if arr_meta is not None:
            if not isinstance(arr_meta, dict):
                raise ValueError(
                    f"{p.name}: Zarr v3 array metadata must be a JSON object, got {type(arr_meta).__name__}"
                )
            raw_shape = arr_meta.get("shape")
            if not isinstance(raw_shape, list) or "data_type" not in arr_meta:
                raise ValueError(
                    f"{p.name}: Zarr v3 array metadata must declare list shape and data_type"
                )
            try:
                shape = [int(d) for d in raw_shape]
                dtype = str(_zarr_v3_dtype(arr_meta["data_type"]).name)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{p.name}: malformed Zarr v3 array metadata: {exc}") from exc
        else:
            shape = None
            dtype = None
        zarr_format = 3
        has_ome = isinstance(attrs.get("ome"), dict) or bool(attrs.get("multiscales")) or "omero" in attrs
        if ome_ver is None and has_ome:
            ome_ver = "0.5"
    else:
        attrs = (
            json.loads((p / ".zattrs").read_text(encoding="utf-8"))
            if (p / ".zattrs").is_file()
            else {}
        )
        if not isinstance(attrs, dict):
            raise ValueError(
                f"{p.name}: Zarr v2 .zattrs must be a JSON object, got {type(attrs).__name__}"
            )
        ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver, _ = (
            _extract_ngff_metadata(attrs, level=0)
        )
        if (p / ".zarray").is_file():
            arr_meta = json.loads((p / ".zarray").read_text(encoding="utf-8"))
            n_levels = 1
        else:
            safe_ds_dir = None
            if ds_path is not None:
                safe_ds = _validate_ngff_dataset_path(ds_path, p)
                candidate = p.joinpath(*safe_ds.split("/"))
                if (candidate / ".zarray").is_file():
                    safe_ds_dir = candidate
            if safe_ds_dir is not None:
                arr_dir = safe_ds_dir
            else:
                children = _discover_zarr_level_dirs(p, 2)
                if children:
                    arr_dir = children[0]
                    n_levels = max(n_levels, len(children))
                else:
                    arr_dir = None
            arr_meta = (
                json.loads((arr_dir / ".zarray").read_text(encoding="utf-8"))
                if arr_dir is not None and (arr_dir / ".zarray").is_file()
                else None
            )
        if arr_meta is not None:
            if not isinstance(arr_meta, dict):
                raise ValueError(
                    f"{p.name}: Zarr v2 .zarray must be a JSON object, got {type(arr_meta).__name__}"
                )
            raw_shape = arr_meta.get("shape")
            if not isinstance(raw_shape, list) or "dtype" not in arr_meta:
                raise ValueError(
                    f"{p.name}: Zarr v2 .zarray must declare list shape and dtype"
                )
            try:
                shape = [int(d) for d in raw_shape]
                dtype = str(np.dtype(arr_meta["dtype"]).name)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{p.name}: malformed Zarr v2 .zarray metadata: {exc}") from exc
        else:
            shape = None
            dtype = None
        zarr_format = 2
        has_ome = bool(attrs.get("multiscales")) or "omero" in attrs
        if ome_ver is None and has_ome:
            ome_ver = "0.4"

    axes_str = "".join(axes_list) if axes_list else None
    dims = _dims_from_shape_axes(shape, axes_str)
    px, py, pz = pixel_sizes if pixel_sizes is not None else (None, None, None)
    channels = (
        [str(c) if c is not None else f"Channel {i + 1}" for i, c in enumerate(channel_names)]
        if channel_names is not None
        else None
    )
    fmt = "OME-ZARR" if (has_ome or p.name.lower().endswith(".ome.zarr")) else "ZARR"
    result: dict[str, Any] = {
        "path": str(p),
        "name": p.name,
        "format": fmt,
        "shape": shape,
        "dtype": dtype,
        "axes": axes_str,
        "dims": dims,
        "voxel_size": {"x": px, "y": py, "z": pz, "t": time_inc},
        "unit": unit,
        "time_unit": time_unit,
        "channels": channels,
        "pyramid_levels": int(n_levels),
        "ome_zarr_version": ome_ver,
        "zarr_format": zarr_format,
        "size_bytes": _path_size_bytes(p),
    }
    omero_meta = _extract_ngff_omero_metadata(attrs)
    if omero_meta and omero_meta.get("channels"):
        ch_colors = [
            f"#{ch['color']}" if ch["color"] is not None else None
            for ch in omero_meta["channels"]
        ]
        if any(c is not None for c in ch_colors):
            result["channel_colors"] = ch_colors
        ch_ranges = [
            list(ch["display_range"]) if ch["display_range"] is not None else None
            for ch in omero_meta["channels"]
        ]
        if any(r is not None for r in ch_ranges):
            result["channel_ranges"] = ch_ranges
    return result


def _inspect_tiff_metadata(p: pathlib.Path) -> dict[str, Any]:
    import tifffile

    with tifffile.TiffFile(str(p)) as tif:
        is_ome = bool(tif.is_ome)
        is_imagej = bool(tif.is_imagej)
        series0 = tif.series[0] if tif.series else None
        if series0 is not None:
            shape = [int(d) for d in series0.shape]
            dtype = str(np.dtype(series0.dtype).name)
            axes_str = str(series0.axes) if series0.axes else None
            pyramid_levels = max(1, len(getattr(series0, "levels", (series0,))))
        elif tif.pages:
            page0 = tif.pages[0]
            n_pages = len(tif.pages)
            shape = ([n_pages] + [int(d) for d in page0.shape]) if n_pages > 1 else [int(d) for d in page0.shape]
            dtype = str(np.dtype(page0.dtype).name)
            axes_str = ("Z" + str(page0.axes)) if (n_pages > 1 and page0.axes) else (str(page0.axes) or None)
            pyramid_levels = 1
        else:
            shape, dtype, axes_str, pyramid_levels = None, None, None, 1

        dims = _dims_from_shape_axes(shape, axes_str)
        px: float | None = None
        py: float | None = None
        pz: float | None = None
        pt: float | None = None
        unit: str | None = None
        time_unit: str | None = None
        channels: list[str] | None = None
        channel_colors: list[str | None] | None = None

        if is_ome and tif.ome_metadata:
            try:
                root = ET.fromstring(tif.ome_metadata)
                pixels = next((el for el in root.iter() if _local_tag(el.tag) == "Pixels"), None)
                if pixels is not None:
                    attr = pixels.attrib
                    dims = {
                        "x": _parse_positive_int(attr.get("SizeX"), dims["x"]),
                        "y": _parse_positive_int(attr.get("SizeY"), dims["y"]),
                        "z": _parse_positive_int(attr.get("SizeZ"), dims["z"]),
                        "c": _parse_positive_int(attr.get("SizeC"), dims["c"]),
                        "t": _parse_positive_int(attr.get("SizeT"), dims["t"]),
                    }
                    px = _parse_positive_float(attr.get("PhysicalSizeX"))
                    py = _parse_positive_float(attr.get("PhysicalSizeY"))
                    pz = _parse_positive_float(attr.get("PhysicalSizeZ"))
                    pt = _parse_positive_float(attr.get("TimeIncrement"))
                    unit_raw = attr.get("PhysicalSizeXUnit") or attr.get("PhysicalSizeYUnit") or attr.get("PhysicalSizeZUnit")
                    if unit_raw:
                        unit = _normalize_unit(unit_raw)
                    t_unit_raw = attr.get("TimeIncrementUnit")
                    if t_unit_raw:
                        time_unit = str(t_unit_raw)
                    ch_elems = [
                        child for child in pixels if _local_tag(child.tag) == "Channel"
                    ]
                    ch_names = [child.attrib.get("Name") for child in ch_elems]
                    if ch_names and any(ch_names):
                        channels = [
                            str(name) if name else f"Channel {i + 1}"
                            for i, name in enumerate(ch_names)
                        ]
                    parsed_colors = [
                        _parse_ome_color_int(child.attrib.get("Color")) for child in ch_elems
                    ]
                    if any(rgb is not None for rgb in parsed_colors):
                        channel_colors = [
                            f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}" if rgb is not None else None
                            for rgb in parsed_colors
                        ]
            except ET.ParseError:
                pass
        elif tif.pages:
            page0 = tif.pages[0]
            desc = getattr(page0, "description", None)
            ij_props, created_by_ij = opener.imagej_props(desc)
            if is_imagej or created_by_ij:
                if "channels" in ij_props or "slices" in ij_props or "frames" in ij_props:
                    dims["c"] = _parse_positive_int(ij_props.get("channels"), dims["c"])
                    dims["z"] = _parse_positive_int(ij_props.get("slices"), dims["z"])
                    dims["t"] = _parse_positive_int(ij_props.get("frames"), dims["t"])
                spacing: float | None = None
                if "spacing" in ij_props:
                    try:
                        parsed_spacing = abs(float(ij_props["spacing"]))
                    except (TypeError, ValueError):
                        parsed_spacing = None
                    if parsed_spacing is not None and math.isfinite(parsed_spacing) and parsed_spacing > 0.0:
                        spacing = parsed_spacing
                if spacing is not None:
                    pz = spacing
                finterval = _parse_positive_float(ij_props.get("finterval"))
                if finterval is not None:
                    pt = finterval
                if ij_props.get("unit"):
                    unit = _normalize_unit(ij_props["unit"])
                if ij_props.get("tunit"):
                    time_unit = ij_props["tunit"]

            tags = page0.tags
            if px is None and "XResolution" in tags:
                val = tags["XResolution"].value
                if isinstance(val, tuple) and len(val) == 2 and val[0] and val[1]:
                    px = float(val[1]) / float(val[0])
            if py is None and "YResolution" in tags:
                val = tags["YResolution"].value
                if isinstance(val, tuple) and len(val) == 2 and val[0] and val[1]:
                    py = float(val[1]) / float(val[0])
            if unit is None and "ResolutionUnit" in tags:
                res_u = int(tags["ResolutionUnit"].value)
                if res_u == 2:
                    unit = "inch"
                elif res_u == 3:
                    unit = "cm"

        result: dict[str, Any] = {
            "path": str(p),
            "name": p.name,
            "format": "OME-TIFF" if is_ome else "TIFF",
            "shape": shape,
            "dtype": dtype,
            "axes": axes_str,
            "dims": dims,
            "voxel_size": {"x": px, "y": py, "z": pz, "t": pt},
            "unit": unit,
            "time_unit": time_unit,
            "channels": channels,
            "pyramid_levels": int(pyramid_levels),
            "ome_zarr_version": None,
            "zarr_format": None,
            "size_bytes": _path_size_bytes(p),
        }
        if channel_colors is not None:
            result["channel_colors"] = channel_colors
        return result


def _inspect_pillow_metadata(p: pathlib.Path) -> dict[str, Any]:
    from PIL import Image

    with Image.open(p) as im:
        fmt = str(im.format or p.suffix.lstrip(".")).upper()
        if fmt == "JPG":
            fmt = "JPEG"
        width, height = int(im.size[0]), int(im.size[1])
        n_frames = max(1, int(getattr(im, "n_frames", 1)))
        mode = im.mode
        if mode in ("L", "P", "1"):
            dtype, n_c, channels = "uint8", 1, None
        elif mode.startswith("I;16"):
            dtype, n_c, channels = "uint16", 1, None
        elif mode == "I":
            dtype, n_c, channels = "int32", 1, None
        elif mode == "F":
            dtype, n_c, channels = "float32", 1, None
        elif mode == "RGB":
            dtype, n_c, channels = "uint8", 3, ["Red", "Green", "Blue"]
        elif mode == "RGBA":
            dtype, n_c, channels = "uint8", 4, ["Red", "Green", "Blue", "Alpha"]
        elif mode == "CMYK":
            dtype, n_c, channels = "uint8", 4, ["C", "M", "Y", "K"]
        else:
            dtype, n_c, channels = "uint8", 3, None

    if n_frames > 1:
        shape = [n_frames, height, width, n_c] if n_c > 1 else [n_frames, height, width]
        axes = "TYXS" if n_c > 1 else "TYX"
    else:
        shape = [height, width, n_c] if n_c > 1 else [height, width]
        axes = "YXS" if n_c > 1 else "YX"

    return {
        "path": str(p),
        "name": p.name,
        "format": fmt,
        "shape": shape,
        "dtype": dtype,
        "axes": axes,
        "dims": {"x": width, "y": height, "z": 1, "c": n_c, "t": n_frames},
        "voxel_size": {"x": None, "y": None, "z": None, "t": None},
        "unit": None,
        "time_unit": None,
        "channels": channels,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _inspect_avi_metadata(p: pathlib.Path) -> dict[str, Any]:
    from pyfiji.ij1 import avi_reader

    reader = avi_reader.AVI_Reader()
    try:
        reader.open_and_read_header(str(p))
    finally:
        reader.close_file(reader.ra_file)

    width = int(reader.dw_width)
    height = int(abs(reader.bi_height) or reader.dw_height)
    n_frames = max(1, int(reader.dw_total_frames or reader.dw_stream_length or 1))
    bit_count = int(reader.bi_bit_count)
    n_c = 3 if bit_count in (24, 32) else 1
    dtype = "uint16" if bit_count == 16 else "uint8"
    shape = [n_frames, height, width, 3] if n_c == 3 else [n_frames, height, width]
    axes = "TYXS" if n_c == 3 else "TYX"
    t_step = (float(reader.dw_micro_sec_per_frame) / 1e6) if reader.dw_micro_sec_per_frame > 0 else None
    return {
        "path": str(p),
        "name": p.name,
        "format": "AVI",
        "shape": shape,
        "dtype": dtype,
        "axes": axes,
        "dims": {"x": width, "y": height, "z": 1, "c": n_c, "t": n_frames},
        "voxel_size": {"x": None, "y": None, "z": None, "t": t_step},
        "unit": None,
        "time_unit": "s" if t_step is not None else None,
        "channels": ["Red", "Green", "Blue"] if n_c == 3 else None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _inspect_dicom_metadata(p: pathlib.Path) -> dict[str, Any]:
    from pyfiji.ij1 import dicom

    raw = p.read_bytes()
    h = dicom.DicomDecoder(raw, file_name=p.name).get_file_info()
    width = int(h.width)
    height = int(h.height)
    n_z = max(1, int(h.n_images))
    n_c = max(1, int(h.samples_per_pixel))
    ft = int(h.file_type)
    if ft in (dicom.GRAY8, dicom.COLOR8, dicom.RGB, dicom.RGB_PLANAR):
        dtype = "uint8"
    elif ft == dicom.GRAY16_SIGNED:
        dtype = "int16"
    elif ft == dicom.GRAY16_UNSIGNED:
        dtype = "uint16"
    elif ft == dicom.GRAY32_INT:
        dtype = "int32"
    elif ft == dicom.GRAY32_UNSIGNED:
        dtype = "uint32"
    elif ft == dicom.GRAY32_FLOAT:
        dtype = "float32"
    else:
        dtype = "uint16" if h.bits_allocated == 16 else ("uint8" if h.bits_allocated == 8 else "int32")

    if n_c > 1:
        shape = [n_z, height, width, n_c] if n_z > 1 else [height, width, n_c]
        axes = "ZYXS" if n_z > 1 else "YXS"
    elif n_z > 1:
        shape = [n_z, height, width]
        axes = "ZYX"
    else:
        shape = [height, width]
        axes = "YX"

    has_xy_cal = h.unit is not None
    px = float(h.pixel_width) if has_xy_cal and h.pixel_width > 0 else None
    py = float(h.pixel_height) if has_xy_cal and h.pixel_height > 0 else None
    pz = float(h.pixel_depth) if (has_xy_cal or h.pixel_depth != 1.0) and h.pixel_depth > 0 else None

    return {
        "path": str(p),
        "name": p.name,
        "format": "DICOM",
        "shape": shape,
        "dtype": dtype,
        "axes": axes,
        "dims": {"x": width, "y": height, "z": n_z, "c": n_c, "t": 1},
        "voxel_size": {"x": px, "y": py, "z": pz, "t": None},
        "unit": h.unit,
        "time_unit": None,
        "channels": ["Red", "Green", "Blue"] if n_c == 3 else None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _inspect_fits_metadata(p: pathlib.Path) -> dict[str, Any]:
    from pyfiji.ij1 import file_info as fi_mod, fits_reader

    resolved = p.resolve()
    fd = fits_reader.FitsDecoder(_with_sep(str(resolved.parent)), resolved.name)
    fi = fd.get_info()
    if fi is None:
        raise ValueError(f"{p.name}: invalid or unreadable FITS header")

    width = int(fi.width)
    height = int(fi.height)
    n_z = max(1, int(fi.n_images))
    if fi.file_type == fi_mod.GRAY8:
        dtype = "uint8"
    elif fi.file_type == fi_mod.GRAY16_SIGNED:
        dtype = "uint16" if (fd.bscale == 1.0 and fd.bzero == 32768.0) else "int16"
    elif fi.file_type == fi_mod.GRAY32_INT:
        dtype = "int32"
    elif fi.file_type == fi_mod.GRAY32_FLOAT:
        dtype = "float32"
    elif fi.file_type == fi_mod.GRAY64_FLOAT:
        dtype = "float64"
    else:
        dtype = "float32"

    shape = [n_z, height, width] if n_z > 1 else [height, width]
    axes = "ZYX" if n_z > 1 else "YX"
    has_cal = fi.unit is not None and fi.unit != "pixel"
    px = float(fi.pixel_width) if (has_cal or fi.pixel_width != 1.0) and fi.pixel_width > 0 else None
    py = float(fi.pixel_height) if (has_cal or fi.pixel_height != 1.0) and fi.pixel_height > 0 else None
    pz = float(fi.pixel_depth) if (has_cal or fi.pixel_depth != 1.0) and fi.pixel_depth > 0 else None

    return {
        "path": str(p),
        "name": p.name,
        "format": "FITS",
        "shape": shape,
        "dtype": dtype,
        "axes": axes,
        "dims": {"x": width, "y": height, "z": n_z, "c": 1, "t": 1},
        "voxel_size": {"x": px, "y": py, "z": pz, "t": None},
        "unit": fi.unit if has_cal else None,
        "time_unit": None,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _read_npy_header_info(stream: Any) -> tuple[list[int], str]:
    major, minor = np.lib.format.read_magic(stream)
    if (major, minor) not in ((1, 0), (2, 0), (3, 0)):
        raise ValueError(f"unsupported NPY format version {major}.{minor}")
    len_size, len_fmt = (2, "<H") if major == 1 else (4, "<I")
    raw_len = stream.read(len_size)
    if len(raw_len) != len_size:
        raise ValueError("truncated NPY header length")
    (header_len,) = struct.unpack(len_fmt, raw_len)
    if header_len > 10_000:
        raise ValueError(f"NPY header length {header_len} exceeds 10000-byte limit")
    raw = stream.read(header_len)
    if len(raw) != header_len:
        raise ValueError("truncated NPY header")
    try:
        header = ast.literal_eval(raw.decode("utf-8" if major == 3 else "latin1"))
        if not isinstance(header, dict) or "shape" not in header or "descr" not in header:
            raise ValueError("NPY header lacks 'shape' and 'descr'")
        raw_shape = header["shape"]
        if not isinstance(raw_shape, tuple) or any(
            not isinstance(d, int) or isinstance(d, bool) or d < 0 for d in raw_shape
        ):
            raise ValueError(f"invalid NPY shape: {raw_shape!r}")
        dtype = np.lib.format.descr_to_dtype(header["descr"])
    except (SyntaxError, ValueError, TypeError, RecursionError, UnicodeDecodeError) as exc:
        raise ValueError(f"malformed NPY header: {exc}") from exc
    return [int(d) for d in raw_shape], str(np.dtype(dtype).name)


def _inspect_numpy_metadata(p: pathlib.Path) -> dict[str, Any]:
    lower = p.name.lower()
    px: float | None = None
    py: float | None = None
    pz: float | None = None
    pt: float | None = None
    unit: str | None = None
    time_unit: str | None = None
    axes: str | None = None

    if lower.endswith(".npy"):
        with open(p, "rb") as fh:
            shape, dtype = _read_npy_header_info(fh)
        fmt = "NPY"
    else:
        with zipfile.ZipFile(p, "r") as zf:
            members = zf.namelist()
            keys = [m[:-4] if m.endswith(".npy") else m for m in members]
            if not keys:
                raise ValueError(f"{p.name}: NPZ archive contains no arrays")
            key = _select_npz_key(keys)
            member_name = f"{key}.npy" if f"{key}.npy" in members else key
            with zf.open(member_name, "r") as stream:
                shape, dtype = _read_npy_header_info(stream)
            if "__pyfiji_axes__.npy" in members:
                with zf.open("__pyfiji_axes__.npy", "r") as stream:
                    ax_arr = np.lib.format.read_array(stream, allow_pickle=False)
                axes = "".join(str(a) for a in np.asarray(ax_arr).ravel().tolist())
            if "__pyfiji_pixel_sizes__.npy" in members:
                with zf.open("__pyfiji_pixel_sizes__.npy", "r") as stream:
                    sizes = np.asarray(
                        np.lib.format.read_array(stream, allow_pickle=False), dtype=np.float64
                    ).ravel()
                if sizes.size >= 1 and math.isfinite(sizes[0]) and sizes[0] > 0.0:
                    px = float(sizes[0])
                if sizes.size >= 2 and math.isfinite(sizes[1]) and sizes[1] > 0.0:
                    py = float(sizes[1])
                if sizes.size >= 3 and math.isfinite(sizes[2]) and sizes[2] > 0.0:
                    pz = float(sizes[2])
                if sizes.size >= 4 and math.isfinite(sizes[3]) and sizes[3] > 0.0:
                    pt = float(sizes[3])
            if "__pyfiji_units__.npy" in members:
                with zf.open("__pyfiji_units__.npy", "r") as stream:
                    u_arr = np.asarray(
                        np.lib.format.read_array(stream, allow_pickle=False)
                    ).ravel().tolist()
                if len(u_arr) >= 1 and str(u_arr[0]):
                    unit = _normalize_unit(str(u_arr[0]))
                if len(u_arr) >= 4 and str(u_arr[3]):
                    time_unit = str(u_arr[3])
        fmt = "NPZ"

    if axes is None:
        axes = {2: "YX", 3: "ZYX", 4: "ZCYX", 5: "TZCYX"}.get(len(shape))
    dims = _dims_from_shape_axes(shape, axes)
    return {
        "path": str(p),
        "name": p.name,
        "format": fmt,
        "shape": shape,
        "dtype": dtype,
        "axes": axes,
        "dims": dims,
        "voxel_size": {"x": px, "y": py, "z": pz, "t": pt},
        "unit": unit,
        "time_unit": time_unit,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _inspect_nifti_metadata(p: pathlib.Path) -> dict[str, Any]:
    is_gz = _is_gzip_file(p, p.name.lower())
    opener_fn = gzip.open if is_gz else open
    with opener_fn(p, "rb") as fh:
        hdr = fh.read(348)
    meta = _parse_nifti_header(hdr, p.name)
    shape = meta["np_shape"]
    axes_str = "".join(meta["axes"])
    dims = _dims_from_shape_axes(shape, axes_str)
    dtype_name = "float32" if meta["has_scaling"] else str(meta["dtype"].newbyteorder("=").name)
    return {
        "path": str(p),
        "name": p.name,
        "format": "NIFTI",
        "shape": shape,
        "dtype": dtype_name,
        "axes": axes_str,
        "dims": dims,
        "voxel_size": {"x": meta["px"], "y": meta["py"], "z": meta["pz"], "t": meta["pt"]},
        "unit": meta["spatial_unit"],
        "time_unit": meta["temporal_unit"] if meta["pt"] is not None else None,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _inspect_mrc_metadata(p: pathlib.Path) -> dict[str, Any]:
    with open(p, "rb") as fh:
        hdr = fh.read(1024)
    meta = _parse_mrc_header(hdr, p.name)
    nx, ny, nz = meta["nx"], meta["ny"], meta["nz"]
    shape = [nz, ny, nx] if nz > 1 else [ny, nx]
    axes_str = "ZYX" if nz > 1 else "YX"
    has_cal = any(v is not None for v in (meta["px"], meta["py"], meta["pz"]))
    return {
        "path": str(p),
        "name": p.name,
        "format": "MRC",
        "shape": shape,
        "dtype": str(meta["dtype"].newbyteorder("=").name),
        "axes": axes_str,
        "dims": {"x": nx, "y": ny, "z": nz, "c": 1, "t": 1},
        "voxel_size": {"x": meta["px"], "y": meta["py"], "z": meta["pz"], "t": None},
        "unit": "Å" if has_cal else None,
        "time_unit": None,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def _inspect_nrrd_metadata(p: pathlib.Path) -> dict[str, Any]:
    with open(p, "rb") as fh:
        meta = _parse_nrrd_header(fh, p.name)
    shape = meta["np_shape"]
    axes_str = "".join(meta["axes"])
    dims = _dims_from_shape_axes(shape, axes_str)
    return {
        "path": str(p),
        "name": p.name,
        "format": "NRRD",
        "shape": shape,
        "dtype": str(meta["native_dtype"].name),
        "axes": axes_str,
        "dims": dims,
        "voxel_size": {"x": meta["px"], "y": meta["py"], "z": meta["pz"], "t": meta["pt"]},
        "unit": meta["spatial_unit"],
        "time_unit": meta["time_unit"] if meta["pt"] is not None else None,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def inspect_metadata(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Inspect image or OME-Zarr store metadata without opening a GUI or loading full pixels.

    Supports TIFF / OME-TIFF, OME-Zarr (v0.4 & v0.5), PNG, JPEG, GIF, BMP, WebP, AVI,
    DICOM, FITS, NPY/NPZ, NIfTI-1 (.nii/.nii.gz), MRC/CCP4 (.mrc/.map), and NRRD (.nrrd),
    returning a clean JSON-serializable metadata dictionary.
    """
    p = pathlib.Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Path does not exist: {p}")

    lower = p.name.lower()
    if p.is_dir() and (
        (p / "zarr.json").is_file()
        or (p / ".zgroup").is_file()
        or (p / ".zarray").is_file()
        or lower.endswith((".ome.zarr", ".zarr"))
    ):
        return _inspect_zarr_metadata(p)

    if lower.endswith((".npy", ".npz")):
        return _inspect_numpy_metadata(p)
    if lower.endswith((".nii.gz", ".nii")):
        return _inspect_nifti_metadata(p)
    if lower.endswith((".mrc", ".map")):
        return _inspect_mrc_metadata(p)
    if lower.endswith(".nrrd"):
        return _inspect_nrrd_metadata(p)

    if lower.endswith((".bmp", ".dib", ".webp")):
        return _inspect_pillow_metadata(p)

    file_type = opener.get_file_type(p)
    if file_type == opener.TIFF or lower.endswith((".tif", ".tiff", ".ome.tif", ".ome.tiff")):
        return _inspect_tiff_metadata(p)
    if file_type in (opener.DICOM, opener.TIFF_AND_DICOM) or lower.endswith(".dcm"):
        return _inspect_dicom_metadata(p)
    if file_type == opener.FITS or lower.endswith((".fits", ".fts", ".fits.gz", ".fts.gz")):
        return _inspect_fits_metadata(p)
    if file_type == opener.AVI or lower.endswith(".avi"):
        return _inspect_avi_metadata(p)
    if file_type in (opener.PNG, opener.JPEG, opener.GIF, opener.BMP) or lower.endswith(
        (".png", ".jpg", ".jpeg", ".gif")
    ):
        return _inspect_pillow_metadata(p)

    # Fallback: open via opener (with Layer-B extra readers) and extract ImagePlus metadata.
    install()
    imp = opener.open_image(p)
    if imp is None:
        raise ValueError(f"Unsupported or unreadable image format: {p}")
    try:
        cal = imp.calibration
        px = float(cal.pixel_width) if cal is not None and cal.pixel_width > 0 else None
        py = float(cal.pixel_height) if cal is not None and cal.pixel_height > 0 else None
        pz = float(cal.pixel_depth) if cal is not None and cal.pixel_depth > 0 else None
        pt = float(cal.frame_interval) if cal is not None and cal.frame_interval > 0 else None
        unit = cal.unit if cal is not None and cal.unit and cal.unit != "pixel" else None
        dtype_map = {GRAY8: "uint8", GRAY16: "uint16", GRAY32: "float32", COLOR_RGB: "uint8"}
        shape = [int(d) for d in imp.planes.shape]
        return {
            "path": str(p),
            "name": p.name,
            "format": opener.type_name(file_type).upper(),
            "shape": shape,
            "dtype": dtype_map.get(imp.image_type, "uint8"),
            "axes": "TZCYX",
            "dims": {
                "x": int(imp.width),
                "y": int(imp.height),
                "z": int(imp.n_slices),
                "c": int(imp.n_channels),
                "t": int(imp.n_frames),
            },
            "voxel_size": {"x": px, "y": py, "z": pz, "t": pt},
            "unit": unit,
            "time_unit": cal.time_unit if cal is not None and pt is not None else None,
            "channels": None,
            "pyramid_levels": 1,
            "ome_zarr_version": None,
            "zarr_format": None,
            "size_bytes": _path_size_bytes(p),
        }
    finally:
        imp.close()


def install() -> None:
    """Idempotently register all Layer-B readers and OME-TIFF enrichment into `opener`."""
    opener.register_extra_reader(open_extra)
    opener.register_tiff_postprocessor(enrich_ome_tiff)
    file_info_virtual_stack.register_tiff_postprocessor(enrich_ome_tiff)


def uninstall() -> None:
    """Unregister `pyfiji.ext.readers` callbacks from `opener`."""
    opener.unregister_extra_reader(open_extra)
    opener.unregister_tiff_postprocessor(enrich_ome_tiff)
    file_info_virtual_stack.unregister_tiff_postprocessor(enrich_ome_tiff)
