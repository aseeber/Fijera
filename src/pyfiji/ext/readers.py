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
     `.ome.zarr` / `.zarr` (OME-NGFF via `zarr`).
   - Leica `.lif` via GPLv3 `readlif` uses the separate `fijera[lif-gpl]` extra.
2. `enrich_ome_tiff` and its page selector into `opener.register_tiff_postprocessor(...)`,
   decoding only the mapped IFDs in logical plane order and populating
   spatial calibration (`PhysicalSizeX/Y/Z`, units), time increment, hyperstack
   dimensions (`SizeC/Z/T`, `DimensionOrder`), and channel names from OME-XML
   when a TIFF carries OME-XML and does not already have an overriding ImageJ header.
"""
from __future__ import annotations

import concurrent.futures
import gzip
import importlib
import itertools
import json
import math
import os
import pathlib
import re
import struct
import threading
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import xml.parsers.expat as _expat
import zlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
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
    ".lsm",
    ".svs",
    ".qptiff",
)
OME_TIFF_EXTENSIONS: tuple[str, ...] = (".ome.tif", ".ome.tiff")
VENDOR_EXTENSIONS: tuple[str, ...] = (
    ".nd2",
    ".czi",
    ".lif",
    ".ome.zarr",
    ".zarr",
    ".ims",
    ".h5",
    ".hdf5",
)


def supported_extensions() -> tuple[str, ...]:
    """Return all extensions handled or enriched by `pyfiji.ext.readers`."""
    return OME_TIFF_EXTENSIONS + BUILTIN_EXTENSIONS + VENDOR_EXTENSIONS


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


def _with_sep(directory: str) -> str:
    return directory if directory.endswith(os.sep) else directory + os.sep


def _missing_format_error(
    ext: str,
    package_hint: str,
    pip_pkg: str,
    *,
    extra: str = "formats",
) -> ImportError:
    extra_desc = (
        "the optional microscope format readers"
        if extra == "formats"
        else f'the optional "{extra}" extras'
    )
    return ImportError(
        f"Opening {ext} files requires the optional {package_hint} package, which is "
        f"not installed. Install {extra_desc} with:\n"
        f'    pip install "fijera[{extra}]"\n'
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
# OME-TIFF metadata and logical page selection
# --------------------------------------------------------------------------
_OME_UNIT_ALIASES: dict[str, str] = {
    "pm": "pm",
    "picometer": "pm",
    "picometers": "pm",
    "picometre": "pm",
    "picometres": "pm",
    "um": "µm",
    "\u03bcm": "µm",  # Greek small letter mu + m -> micro sign + m
    "\u00b5m": "µm",
    "micron": "µm",
    "microns": "µm",
    "micrometer": "µm",
    "micrometers": "µm",
    "micrometre": "µm",
    "micrometres": "µm",
    "nm": "nm",
    "nanometer": "nm",
    "nanometers": "nm",
    "nanometre": "nm",
    "nanometres": "nm",
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "millimetre": "mm",
    "millimetres": "mm",
    "cm": "cm",
    "centimeter": "cm",
    "centimeters": "cm",
    "centimetre": "cm",
    "centimetres": "cm",
    "m": "m",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "km": "km",
    "kilometer": "km",
    "kilometers": "km",
    "kilometre": "km",
    "kilometres": "km",
    "in": "inch",
    "inch": "inch",
    "inches": "inch",
    "a": "Å",
    "å": "Å",
    "angstrom": "Å",
    "angstroms": "Å",
    "\u212b": "Å",
    "pixel": "pixel",
    "pixels": "pixel",
    "px": "pixel",
}


def _normalize_unit(unit: str | None) -> str:
    if unit is None:
        return "pixel"
    trimmed = unit.strip()
    if not trimmed:
        return "pixel"
    mapped = _OME_UNIT_ALIASES.get(trimmed.lower(), _OME_UNIT_ALIASES.get(trimmed, trimmed))
    return sanitize_unit(mapped)


def _calibration_units(x: str | None, y: str | None, z: str | None) -> dict[str, str]:
    """Normalize units from formats where unspecified Y and Z inherit X."""
    return {"x": _normalize_unit(x), "y": _normalize_unit(y or x), "z": _normalize_unit(z or x)}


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


# --------------------------------------------------------------------------
# Safe stdlib XML parser (forbids DOCTYPE / ENTITY expansion & size bombs)
# --------------------------------------------------------------------------
_MAX_XML_BYTES = 64 * 1024 * 1024  # 64 MiB safety ceiling for untrusted XML


def _safe_parse_xml(
    xml_source: str | bytes,
    *,
    max_bytes: int = _MAX_XML_BYTES,
) -> ET.Element:
    """Parse XML text or bytes while rejecting DOCTYPE/ENTITY declarations and oversized inputs."""
    raw = xml_source.encode("utf-8") if isinstance(xml_source, str) else bytes(xml_source)
    if len(raw) > max_bytes:
        raise ValueError(f"XML payload size ({len(raw)} bytes) exceeds {max_bytes}-byte limit")

    builder = ET.TreeBuilder()
    parser = _expat.ParserCreate(None, "}")
    parser.buffer_text = True
    parser.ordered_attributes = True
    names: dict[str, str] = {}

    def _fixname(key: str) -> str:
        cached = names.get(key)
        if cached is None:
            cached = f"{{{key}" if "}" in key else key
            names[key] = cached
        return cached

    def _forbid_dtd(*_args: Any, **_kwargs: Any) -> None:
        raise ValueError("XML DOCTYPE/ENTITY declarations are forbidden for security")

    def _start(tag: str, attrib_in: list[str]) -> None:
        tag = _fixname(tag)
        attrib: dict[str, str] = {}
        if attrib_in:
            for i in range(0, len(attrib_in), 2):
                attrib[_fixname(attrib_in[i])] = attrib_in[i + 1]
        builder.start(tag, attrib)

    def _end(tag: str) -> None:
        builder.end(_fixname(tag))

    def _forbid_ext_entity(*_args: Any, **_kwargs: Any) -> int:
        _forbid_dtd()
        return 0

    parser.StartDoctypeDeclHandler = _forbid_dtd
    parser.EntityDeclHandler = _forbid_dtd
    parser.UnparsedEntityDeclHandler = _forbid_dtd
    parser.ExternalEntityRefHandler = _forbid_ext_entity
    parser.StartElementHandler = _start
    parser.EndElementHandler = _end
    parser.CharacterDataHandler = builder.data

    try:
        parser.Parse(raw, True)
    except _expat.ExpatError as exc:
        err = ET.ParseError(str(exc))
        err.code = exc.code
        err.position = (exc.lineno, exc.offset)
        raise err from exc

    root = builder.close()
    if root is None:
        raise ET.ParseError("XML document is empty")
    return root


_OME_CHANNEL_STR_ATTRS: tuple[str, ...] = (
    "Name",
    "AcquisitionMode",
    "ContrastMethod",
    "EmissionWavelengthUnit",
    "ExcitationWavelengthUnit",
    "Fluor",
    "IlluminationType",
    "PinholeSizeUnit",
)
_OME_CHANNEL_FLOAT_ATTRS: tuple[str, ...] = (
    "EmissionWavelength",
    "ExcitationWavelength",
    "NDFilter",
    "PinholeSize",
)
_OME_CHANNEL_INT_ATTRS: tuple[str, ...] = (
    "Color",
    "PockelCellSetting",
    "SamplesPerPixel",
)
_OME_PLANE_INT_ATTRS: tuple[str, ...] = ("TheC", "TheZ", "TheT")
_OME_PLANE_FLOAT_ATTRS: tuple[str, ...] = (
    "DeltaT",
    "ExposureTime",
    "PositionX",
    "PositionY",
    "PositionZ",
)
_OME_PLANE_UNIT_ATTRS: tuple[str, ...] = (
    "DeltaTUnit",
    "ExposureTimeUnit",
    "PositionXUnit",
    "PositionYUnit",
    "PositionZUnit",
)
_OME_OBJECTIVE_STR_ATTRS: tuple[str, ...] = (
    "ID",
    "Model",
    "Manufacturer",
    "Immersion",
    "Correction",
    "WorkingDistanceUnit",
    "SerialNumber",
    "LotNumber",
)
_OME_OBJECTIVE_FLOAT_ATTRS: tuple[str, ...] = (
    "NominalMagnification",
    "CalibratedMagnification",
    "LensNA",
    "WorkingDistance",
)


def _extract_ome_rich_metadata(
    root: ET.Element | None,
    image_el: ET.Element | None,
    pixels_el: ET.Element,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    """Extract rich `<Channel>`, `<Plane>`, and `<Instrument>/<Objective>` metadata from OME-XML."""
    channels: list[dict[str, Any]] = []
    for child in pixels_el:
        if _local_tag(child.tag) != "Channel":
            continue
        attr = child.attrib
        entry: dict[str, Any] = {}
        for k in _OME_CHANNEL_STR_ATTRS:
            val = attr.get(k)
            if val is not None and val != "":
                entry[k] = val
        for k in _OME_CHANNEL_FLOAT_ATTRS:
            fval = _parse_finite_float(attr.get(k))
            if fval is not None:
                entry[k] = fval
        for k in _OME_CHANNEL_INT_ATTRS:
            raw = attr.get(k)
            if raw is not None:
                try:
                    entry[k] = int(raw.strip())
                except ValueError:
                    pass
        channels.append(entry)

    planes: list[dict[str, Any]] = []
    for child in pixels_el:
        if _local_tag(child.tag) != "Plane":
            continue
        attr = child.attrib
        p_entry: dict[str, Any] = {}
        for k in _OME_PLANE_INT_ATTRS:
            raw = attr.get(k)
            if raw is not None:
                try:
                    p_entry[k] = int(raw.strip())
                except ValueError:
                    pass
        for k in _OME_PLANE_FLOAT_ATTRS:
            fval = _parse_finite_float(attr.get(k))
            if fval is not None:
                p_entry[k] = fval
        for k in _OME_PLANE_UNIT_ATTRS:
            val = attr.get(k)
            if val is not None and val != "":
                p_entry[k] = val
        if p_entry:
            planes.append(p_entry)

    objective: dict[str, Any] | None = None
    if root is not None:
        img_target = image_el
        if img_target is None:
            for elem in root.iter():
                if _local_tag(elem.tag) == "Image":
                    img_target = elem
                    break
        obj_settings: ET.Element | None = None
        if img_target is not None:
            obj_settings = next(
                (el for el in img_target if _local_tag(el.tag) == "ObjectiveSettings"),
                None,
            )
        target_obj_id = obj_settings.attrib.get("ID") if obj_settings is not None else None
        all_objectives = [el for el in root.iter() if _local_tag(el.tag) == "Objective"]
        chosen_obj: ET.Element | None = None
        if target_obj_id:
            chosen_obj = next(
                (el for el in all_objectives if el.attrib.get("ID") == target_obj_id),
                None,
            )
        if chosen_obj is None and all_objectives:
            chosen_obj = all_objectives[0]
        if chosen_obj is not None or obj_settings is not None:
            obj_dict: dict[str, Any] = {}
            if chosen_obj is not None:
                oattr = chosen_obj.attrib
                for k in _OME_OBJECTIVE_STR_ATTRS:
                    val = oattr.get(k)
                    if val is not None and val != "":
                        obj_dict[k] = val
                for k in _OME_OBJECTIVE_FLOAT_ATTRS:
                    fval = _parse_finite_float(oattr.get(k))
                    if fval is not None:
                        obj_dict[k] = fval
                raw_iris = oattr.get("Iris")
                if isinstance(raw_iris, str) and raw_iris.strip().lower() in ("true", "false"):
                    obj_dict["Iris"] = raw_iris.strip().lower() == "true"
            if obj_settings is not None:
                ri = _parse_finite_float(obj_settings.attrib.get("RefractiveIndex"))
                if ri is not None:
                    obj_dict["RefractiveIndex"] = ri
                med = obj_settings.attrib.get("Medium")
                if med:
                    obj_dict["Medium"] = med
            if obj_dict:
                objective = obj_dict

    return channels, planes, objective


def _ome_is_external_uuid(
    uuid_el: ET.Element,
    root_uuid: str | None,
    file_name: str | None,
) -> bool:
    """Return True if an OME `<TiffData><UUID>` child points to an external TIFF file."""
    ref_name = uuid_el.get("FileName")
    ref_uuid = (uuid_el.text or "").strip() or None
    if not ref_name and not ref_uuid:
        return False
    if ref_uuid is not None and root_uuid is not None and ref_uuid != root_uuid:
        return True
    if ref_name is not None:
        if file_name is None:
            return not (ref_uuid is not None and root_uuid is not None and ref_uuid == root_uuid)
        norm_ref = ref_name.replace("\\", "/")
        if norm_ref.startswith("./"):
            norm_ref = norm_ref[2:]
        if norm_ref != file_name:
            return True
    return False


def _ome_pixels_packed_rgb(tif: Any, pixels: ET.Element) -> bool:
    """Return True when the first TIFF page referenced by `pixels` is packed 8-bit RGB/RGBA."""
    pages = getattr(tif, "pages", None)
    if not pages:
        return False
    n_pages = len(pages)
    ref_ifd = 0
    for el in pixels:
        if _local_tag(el.tag) == "TiffData":
            try:
                cand = int(el.get("IFD", "0"))
            except ValueError:
                cand = 0
            if 0 <= cand < n_pages:
                ref_ifd = cand
            break
    page = pages[ref_ifd]
    kf = getattr(page, "keyframe", page)
    bits = int(getattr(kf, "bitspersample", 8) or 8)
    spp = int(getattr(kf, "samplesperpixel", 1) or 1)
    return bits == 8 and spp in (3, 4)


def _ome_ifd_indexes(
    pixels: ET.Element,
    sizes: dict[str, int],
    *,
    n_ifds: int | None = None,
    root_uuid: str | None = None,
    file_name: str | None = None,
) -> np.ndarray:
    """Map physical TIFF IFD indices into canonical `(T, Z, C)` order."""
    order = (pixels.attrib.get("DimensionOrder") or "XYZCT").upper()
    axes = [a for a in reversed(order) if a in ("T", "Z", "C")]
    if sorted(axes) != ["C", "T", "Z"]:
        axes = ["T", "Z", "C"]
    shape = tuple(sizes[axis] for axis in axes)
    total = math.prod(shape)
    n_pages = total if n_ifds is None else int(n_ifds)
    runs = [el for el in pixels if _local_tag(el.tag) == "TiffData"]
    if any(
        _local_tag(child.tag) == "UUID"
        and _ome_is_external_uuid(child, root_uuid, file_name)
        for run in runs
        for child in run
    ):
        raise ValueError("OME TiffData references an external TIFF file")
    if total > n_pages:
        raise ValueError("OME TiffData requires more planes than available TIFF pages")
    # Expand runs in DimensionOrder (fastest axis last in a C-order array).
    if not runs:
        ifds = np.arange(total, dtype=np.intp)
    else:
        ifds = np.full(total, -1, dtype=np.intp)
        for run in runs:
            ifd = int(run.get("IFD", "0"))
            first = tuple(int(run.get(f"First{axis}", "0")) for axis in axes)
            if any(i < 0 or i >= dim for i, dim in zip(first, shape, strict=True)):
                raise ValueError("OME TiffData starts outside the logical plane range")
            start = int(np.ravel_multi_index(first, shape))
            default_count = 1 if "IFD" in run.attrib else n_pages
            count = int(run.get("PlaneCount", str(default_count)))
            if ifd < 0 or count < 0 or ifd + count > n_pages or start + count > total:
                raise ValueError("OME TiffData runs do not match the TIFF page range")
            if np.any(ifds[start : start + count] != -1):
                raise ValueError("OME TiffData assigns multiple IFDs to the same plane")
            if count:
                ifds[start : start + count] = np.arange(ifd, ifd + count, dtype=np.intp)
        if np.any(ifds == -1):
            raise ValueError("OME TiffData does not cover all planes")
        if np.unique(ifds).size != total:
            raise ValueError("OME TiffData reuses a physical IFD for multiple planes")
    return ifds.reshape(shape).transpose(tuple(axes.index(a) for a in "TZC")).ravel()


def _parse_ome_root(xml: str | None) -> ET.Element | None:
    if not xml:
        return None
    try:
        root = _safe_parse_xml(xml)
    except ET.ParseError:
        return None
    return root if _local_tag(root.tag) == "OME" else None


def _extract_ome_xml(tif: Any) -> ET.Element | None:
    """IFD 0 can carry OME-XML even when a trailing comment defeats tifffile's sniff."""
    if getattr(tif, "is_imagej", False):
        return None
    xml = tif.ome_metadata
    if xml:
        root = _parse_ome_root(xml)
        if root is None:
            # tifffile's suffix check also matches </SOME>. Prevent its
            # later series lookup from treating unrelated XML as OME.
            tif.is_ome = False
        return root
    description = tif.pages[0].description if tif.pages else None
    # Leave namespace prefix recognition to the XML parser.
    if (
        isinstance(description, str)
        and "OME" in description
        and description.lstrip("\ufeff \t\r\n").startswith("<")
    ):
        return _parse_ome_root(description)
    return None


_OmeElements = tuple[ET.Element, ET.Element, ET.Element]


def _ome_tiff_images(root: ET.Element | None) -> Iterator[_OmeElements]:
    """Yield the root, image and pixels for each data-bearing OME image."""
    if root is None:
        return
    for image in root:
        if _local_tag(image.tag) != "Image":
            continue
        pixels = next((ch for ch in image if _local_tag(ch.tag) == "Pixels"), None)
        if pixels is None or any(_local_tag(ch.tag) == "MetadataOnly" for ch in pixels):
            continue
        yield root, image, pixels


def _ome_channel_samples(pixels: ET.Element) -> int:
    """Return the number of samples stored together in each channel's IFD."""
    samples = [
        _parse_positive_int(ch.get("SamplesPerPixel"), 1)
        for ch in pixels if _local_tag(ch.tag) == "Channel"
    ]
    if not samples or max(samples) == 1:
        return 1
    if len(set(samples)) != 1 or sum(samples) != _parse_positive_int(pixels.get("SizeC")):
        raise ValueError("OME channel SamplesPerPixel must be uniform and sum to SizeC")
    return samples[0]


def _ome_tiff_ifds(
    pixels: ET.Element,
    n_ifds: int,
    *,
    packed_rgb: bool = False,
    root_uuid: str | None = None,
    file_name: str | None = None,
) -> np.ndarray | None:
    """Resolve physical pages in TZC order, with one C per biological channel."""
    size_c = _parse_positive_int(pixels.get("SizeC"))
    size_z = _parse_positive_int(pixels.get("SizeZ"))
    size_t = _parse_positive_int(pixels.get("SizeT"))
    spp = _ome_channel_samples(pixels)
    if packed_rgb and spp == 1:
        # Some RGB writers omit SamplesPerPixel but include the samples in SizeC.
        for count in (3, 4):
            if size_c % count == 0 and size_c * size_z * size_t == n_ifds * count:
                spp = count
                break
    size_c //= spp
    if size_c * size_z * size_t != n_ifds and not any(
        _local_tag(el.tag) == "TiffData" for el in pixels
    ):
        return None
    indexes = _ome_ifd_indexes(
        pixels,
        {"T": size_t, "Z": size_z, "C": size_c},
        n_ifds=n_ifds,
        root_uuid=root_uuid,
        file_name=file_name,
    )
    return indexes.reshape(size_t, size_z, size_c)


@dataclass(frozen=True, kw_only=True)
class OmeTiffSelection(opener.TiffPageSelection):
    elements: _OmeElements
    plane_tzc: tuple[int, int, int] | None = None


def _ome_tiff_selections(tif: Any, name: str | None) -> Iterator[OmeTiffSelection]:
    """Resolve and validate TiffData before tifffile can build series or open external files."""
    for elements in _ome_tiff_images(_extract_ome_xml(tif)):
        root, _, pixels = elements
        ifds = _ome_tiff_ifds(
            pixels, len(tif.pages),
            packed_rgb=_ome_pixels_packed_rgb(tif, pixels),
            root_uuid=root.get("UUID"), file_name=name,
        )
        yield OmeTiffSelection(ifds=ifds, elements=elements)


def select_ome_tiff_pages(
    tif: Any, name: str | None, slice_index: int | None = None,
) -> OmeTiffSelection | None:
    """Select a stack or one C-fastest logical plane against the original IFD count."""
    selection = next(_ome_tiff_selections(tif, name), None)
    if selection is None or selection.ifds is None or slice_index is None:
        return selection
    ifds = selection.ifds
    # RGB8 stays packed. Each RGB48 sample is a scalar ImagePlus channel.
    first = tif.pages[int(ifds.flat[0])]
    spp = _ome_channel_samples(selection.elements[2]) if opener._file_type(first) == opener.TYPE_RGB48 else 1
    count = ifds.size * spp
    if not 1 <= slice_index <= count:
        raise ValueError(f"N out of 1-{count} range")
    index, sample = divmod(slice_index - 1, spp)
    t, z, c = np.unravel_index(index, ifds.shape)
    return OmeTiffSelection(
        ifds=ifds.ravel()[index : index + 1],
        sample=sample if spp > 1 else None,
        elements=selection.elements,
        plane_tzc=(int(t), int(z), int(c)),
    )


def _ome_physical_size(pixels: ET.Element, axis: str) -> tuple[float | None, str | None]:
    """Each OME physical size independently defaults to micrometres."""
    key = f"PhysicalSize{axis}"
    size = _parse_positive_float(pixels.get(key))
    if size is None:
        return None, None
    unit = pixels.get(key + "Unit")
    return size, _normalize_unit(unit) if unit else "µm"


def _apply_ome_tiff_metadata(
    imp: ImagePlus,
    root: ET.Element | None,
    image_el: ET.Element | None,
    pixels: ET.Element,
    *,
    base_series: Any = None,
    plane_tzc: tuple[int, int, int] | None = None,
) -> ImagePlus:
    """Apply calibration and channel metadata after resolving the logical planes."""
    attrib = pixels.attrib
    fi = imp.file_info
    px, x_unit = _ome_physical_size(pixels, "X")
    py, y_unit = _ome_physical_size(pixels, "Y")
    pz, z_unit = _ome_physical_size(pixels, "Z")

    # XML overrides only the axes it describes. In particular, changing the
    # X unit must not silently relabel a Y resolution taken from the TIFF.
    cal = imp.get_local_calibration()
    if py is None:
        y_unit = cal.get_y_unit()
    if px is not None:
        cal.pixel_width = px
        cal.set_unit(x_unit)
    if py is not None:
        cal.pixel_height = py
    if px is not None or py is not None:
        cal.set_y_unit(y_unit if y_unit != cal.unit else None)
    if pz is not None:
        cal.pixel_depth = pz
        cal.set_z_unit(z_unit if z_unit != cal.unit else None)
    if base_series is not None:
        axes = base_series.axes.upper()
        if "X" in axes:
            cal.pixel_width *= base_series.shape[axes.index("X")] / imp.width
        if "Y" in axes:
            cal.pixel_height *= base_series.shape[axes.index("Y")] / imp.height

    time_inc = _parse_positive_float(attrib.get("TimeIncrement"))
    if time_inc is not None:
        cal.frame_interval = time_inc
        time_unit = attrib.get("TimeIncrementUnit")
        if time_unit:
            cal.set_time_unit(time_unit)

    channels, planes, objective = _extract_ome_rich_metadata(root, image_el, pixels)
    spp = _ome_channel_samples(pixels)
    if plane_tzc is not None:
        # TiffData and Plane.TheC refer to biological channels, including RGB48.
        # The extracted plane is the sole T, Z and C in the returned image.
        t, z, c = plane_tzc
        channels = channels[c : c + 1]
        if imp.image_type == GRAY16 and spp > 1 and channels:
            channels[0]["SamplesPerPixel"] = 1
        planes = [
            {**plane, "TheT": 0, "TheZ": 0, "TheC": 0}
            for plane in planes
            if (plane.get("TheT", 0), plane.get("TheZ", 0), plane.get("TheC", 0)) == (t, z, c)
        ]
    elif imp.image_type == GRAY16 and spp > 1 and len(channels) * spp == imp.n_channels:
        # Plane.TheC indexes biological channels. Each sample becomes a scalar
        # channel with its own index and a copy of the parent's acquisition data.
        scalar_channels = [range(c * spp, (c + 1) * spp) for c in range(len(channels))]
        channels = [
            {**channel, "SamplesPerPixel": 1}
            for channel, indices in zip(channels, scalar_channels, strict=True)
            for _ in indices
        ]
        planes = [
            {**plane, "TheC": c}
            for plane in planes
            if 0 <= (parent := plane.get("TheC", 0)) < len(scalar_channels)
            for c in scalar_channels[parent]
        ]
    _apply_channel_names(imp, [ch.get("Name") for ch in channels])
    channel_rgbs = [_parse_ome_color_int(ch.get("Color")) for ch in channels]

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

    if any(channels):
        imp.set_prop("OME.Channels", json.dumps(channels, ensure_ascii=False))
    if planes:
        imp.set_prop("OME.Planes", json.dumps(planes, ensure_ascii=False))
    if objective:
        imp.set_prop("OME.Objective", json.dumps(objective, ensure_ascii=False))
    return imp


def _safe_parse_xml_file(
    path: str | os.PathLike[str],
    *,
    max_bytes: int = _MAX_XML_BYTES,
) -> ET.Element:
    """Read and safely parse an XML file with size and DOCTYPE/ENTITY guards."""
    p = pathlib.Path(path)
    size = p.stat().st_size
    if size > max_bytes:
        raise ValueError(f"XML file {p.name!r} size ({size} bytes) exceeds {max_bytes}-byte limit")
    return _safe_parse_xml(p.read_bytes(), max_bytes=max_bytes)


# --------------------------------------------------------------------------
# OME-TIFF postprocessor (calibration, hyperstack dims, channel names)
# --------------------------------------------------------------------------
@opener.with_tiff_page_selector(select_ome_tiff_pages)
def enrich_ome_tiff(
    imp: ImagePlus,
    path: pathlib.Path | None,
    ome_xml: str | None,
    *,
    selection: OmeTiffSelection | None = None,
) -> ImagePlus | None:
    """Map an opened TIFF's physical planes and apply its OME-XML metadata."""
    fi = imp.file_info
    if fi is not None and isinstance(fi.description, str) and fi.description.startswith("ImageJ"):
        return None
    if selection is not None and selection.plane_tzc is not None:
        return _apply_ome_tiff_metadata(imp, *selection.elements, plane_tzc=selection.plane_tzc)
    elements = selection.elements if selection is not None else next(_ome_tiff_images(_parse_ome_root(ome_xml)), None)
    if elements is None:
        return None
    root, image_el, pixels = elements

    # The eager RGB48 decoder has already split each IFD into scalar planes.
    spp = _ome_channel_samples(pixels) if imp.image_type == GRAY16 else 1
    n_stack = imp.stack_size()
    if selection is not None:
        # The eager decoder already read exactly these pages in TZC order.
        ifds = selection.ifds
    else:
        file_name = path.name if path is not None else (fi.file_name if fi is not None and fi.file_name else None)
        ifds = _ome_tiff_ifds(
            pixels,
            n_stack // spp,
            packed_rgb=imp.image_type == COLOR_RGB,
            root_uuid=root.get("UUID"),
            file_name=file_name,
        )
    if ifds is not None:
        size_t, size_z, logical_c = ifds.shape
        eff_c = logical_c * spp
        reordered = selection is None and (
            n_stack != ifds.size * spp or not np.array_equal(ifds.ravel(), np.arange(ifds.size))
        )
        if reordered:
            indexes = ifds.ravel()
            if spp > 1:
                indexes = (indexes[:, None] * spp + np.arange(spp)).ravel()
            if imp.planes.is_virtual():
                if n_stack != indexes.size or not hasattr(imp.planes, "set_indexes"):
                    raise ValueError("Virtual stack cannot represent this OME TiffData mapping")
                imp.planes.set_indexes(indexes.tolist())
            else:
                flat = imp.planes.array.reshape(n_stack, imp.height, imp.width)
                imp.planes = ArrayPlanes(flat[indexes])
        if reordered or (eff_c, size_z, size_t) != (imp.n_channels, imp.n_slices, imp.n_frames):
            imp.set_dimensions(eff_c, size_z, size_t)
        if eff_c > 1 and imp.image_type != COLOR_RGB and (size_z > 1 or size_t > 1):
            imp.open_as_hyperstack = True

    return _apply_ome_tiff_metadata(imp, root, image_el, pixels)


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
    endian_char: Any = "<" if endian_raw == "little" else ">"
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
# Scene / position selection & remote URL helpers
# --------------------------------------------------------------------------
def is_ome_zarr_url(path_or_url: str | os.PathLike[str]) -> bool:
    """Return True if `path_or_url` is a remote `s3://`, `gs://`, `https://`, or `http://` `.ome.zarr`/`.zarr` URL."""
    if isinstance(path_or_url, os.PathLike):
        raw = os.fspath(path_or_url)
    elif isinstance(path_or_url, str):
        raw = path_or_url
    else:
        return False
    parsed = urllib.parse.urlparse(raw.strip())
    if parsed.scheme.lower() not in ("s3", "gs", "https", "http"):
        return False
    clean_path = parsed.path.rstrip("/").lower()
    return clean_path.endswith((".ome.zarr", ".zarr"))


def _is_remote_url(path_or_url: str | os.PathLike[str]) -> bool:
    raw_in: Any = path_or_url
    raw = os.fspath(raw_in).strip() if isinstance(raw_in, (str, os.PathLike)) else ""
    parsed = urllib.parse.urlparse(raw)
    return parsed.scheme.lower() in ("s3", "gs", "https", "http")


def _resolve_scene_arg(
    scene: int | str | None = None,
    position: int | str | None = None,
) -> int | str | None:
    """Resolve `scene` and `position` aliases, raising `ValueError` on conflicting values."""
    if isinstance(scene, bool):
        raise ValueError(f"scene must be an integer index or scene name string, got {scene!r}")
    if isinstance(position, bool):
        raise ValueError(f"position must be an integer index or scene name string, got {position!r}")
    if scene is not None and position is not None:
        raw_s: Any = scene
        raw_p: Any = position
        s_cmp = int(raw_s) if isinstance(raw_s, np.integer) else raw_s
        p_cmp = int(raw_p) if isinstance(raw_p, np.integer) else raw_p
        if s_cmp != p_cmp:
            raise ValueError(
                f"Conflicting scene={scene!r} and position={position!r}; pass only one or matching values."
            )
    val = scene if scene is not None else position
    if isinstance(val, np.integer):
        return int(val)
    return val


def _select_scene_index(scenes: Sequence[Mapping[str, Any]], selector: int | str) -> int:
    """Resolve a 0-based index or exact scene name/id against a `list_scenes()` list."""
    if isinstance(selector, bool):
        raise ValueError(f"scene must be an integer index or scene name string, got {selector!r}")
    if not scenes:
        raise ValueError("No scenes found")
    if isinstance(selector, (int, np.integer)):
        idx = int(selector)
        if idx < 0 or idx >= len(scenes):
            raise ValueError(f"Scene index {idx} out of range (0..{len(scenes) - 1})")
        return idx
    if isinstance(selector, str):
        for i, entry in enumerate(scenes):
            if entry.get("name") == selector or entry.get("id") == selector:
                return i
        available = [str(entry.get("name")) for entry in scenes]
        raise ValueError(f"Scene {selector!r} not found; available scenes: {available}")
    raise ValueError(f"scene must be an integer index or string name, got {type(selector).__name__}")


def _nd2_position_names(nd2_file: Any, n_pos: int) -> list[str]:
    names: list[str] = []
    pos_attr = getattr(nd2_file, "position_names", None)
    if isinstance(pos_attr, Sequence) and not isinstance(pos_attr, (str, bytes)):
        names = [str(x) for x in pos_attr[:n_pos]]
    if not names:
        exp = getattr(nd2_file, "experiment", None)
        if isinstance(exp, Sequence):
            for loop in exp:
                loop_type = type(loop).__name__
                if "XYPos" in loop_type or getattr(loop, "type", "") == "XYPosLoop":
                    params = getattr(loop, "parameters", None)
                    points = getattr(params, "points", None) if params is not None else None
                    if isinstance(points, Sequence):
                        for i, pt in enumerate(points[:n_pos]):
                            nm = getattr(pt, "name", None)
                            names.append(str(nm).strip() if isinstance(nm, str) and nm.strip() else f"Position {i}")
                        break
    while len(names) < n_pos:
        names.append(f"Position {len(names)}")
    return names


def _nd2_scenes_from_file(nd2_file: Any) -> tuple[list[dict[str, Any]], bool]:
    """Return `(scenes, has_p_axis)` from an open `ND2File` without decoding pixels."""
    sizes = getattr(nd2_file, "sizes", None)
    raw_shape = getattr(nd2_file, "shape", None)
    has_p = isinstance(sizes, Mapping) and "P" in sizes
    scene_shape: list[int] | None
    if isinstance(sizes, Mapping) and "P" in sizes:
        n_pos = max(1, int(sizes["P"]))
        scene_axes_list = [str(ax) for ax in sizes if ax != "P"]
        scene_shape = [int(v) for ax, v in sizes.items() if ax != "P"]
        axes_str = "".join(scene_axes_list) if scene_axes_list else None
    elif isinstance(sizes, Mapping):
        n_pos = 1
        scene_axes_list = [str(ax) for ax in sizes]
        scene_shape = [int(v) for v in sizes.values()]
        axes_str = "".join(scene_axes_list) if scene_axes_list else None
    else:
        n_pos = 1
        scene_shape = [int(v) for v in raw_shape] if raw_shape is not None else None
        axes_str = None

    names = _nd2_position_names(nd2_file, n_pos)
    dims = _dims_from_shape_axes(scene_shape, axes_str)
    scenes: list[dict[str, Any]] = []
    for idx in range(n_pos):
        scenes.append(
            {
                "index": idx,
                "id": str(idx),
                "name": names[idx],
                "shape": list(scene_shape) if scene_shape is not None else None,
                "axes": axes_str,
                "dims": dict(dims),
            }
        )
    return scenes, has_p


# --------------------------------------------------------------------------
# Optional vendor microscope readers (lazy-imported)
# --------------------------------------------------------------------------
def open_nd2(
    path: str | os.PathLike[str],
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open a Nikon `.nd2` file via the optional `nd2` package."""
    selected = _resolve_scene_arg(scene, position)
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
            sizes = getattr(f, "sizes", None)
            scenes, has_p = _nd2_scenes_from_file(f)
            if has_p and len(scenes) > 1 and selected is None:
                raise ValueError(
                    f"ND2 axis 'P' has size {len(scenes)} ({len(scenes)} positions). "
                    "Select a single scene/position before opening."
                )
            selected_idx: int | None = None
            if selected is not None:
                selected_idx = _select_scene_index(scenes, selected)

            arr: np.ndarray | None = None
            if has_p and selected_idx is not None and isinstance(sizes, Mapping):
                axes_all = list(sizes)
                p_axis = axes_all.index("P")
                to_dask = getattr(f, "to_dask", None)
                if callable(to_dask):
                    try:
                        darr = to_dask()
                        if tuple(getattr(darr, "shape", ())) == tuple(sizes.values()):
                            sl: list[Any] = [slice(None)] * len(axes_all)
                            sl[p_axis] = selected_idx
                            arr = np.asarray(darr[tuple(sl)])
                            axes = [ax for ax in axes_all if ax != "P"]
                    except Exception:
                        arr = None
                if arr is None:
                    read_frame = getattr(f, "read_frame", None)
                    if callable(read_frame) and "Y" in sizes and "X" in sizes:
                        loop_axes = [ax for ax in axes_all if ax not in ("C", "Y", "X", "S")]
                        frame_axes = [ax for ax in axes_all if ax in ("C", "Y", "X", "S")]
                        expected_frame_shape = tuple(int(sizes[ax]) for ax in frame_axes)
                        loop_dims = [int(sizes[ax]) for ax in loop_axes]
                        p_loop_pos = loop_axes.index("P")
                        other_ranges = [
                            range(int(sizes[ax])) if i != p_loop_pos else (selected_idx,)
                            for i, ax in enumerate(loop_axes)
                        ]
                        strides = [1] * len(loop_dims)
                        for i in range(len(loop_dims) - 2, -1, -1):
                            strides[i] = strides[i + 1] * loop_dims[i + 1]
                        out_loop_shape = tuple(
                            int(sizes[ax]) for ax in loop_axes if ax != "P"
                        )
                        frames_list: list[np.ndarray] = []
                        ok_lazy = True
                        for coords in itertools.product(*other_ranges):
                            seq_idx = sum(c * st for c, st in zip(coords, strides, strict=True))
                            fr = np.asarray(read_frame(seq_idx))
                            if fr.shape != expected_frame_shape:
                                ok_lazy = False
                                break
                            frames_list.append(fr)
                        if ok_lazy and frames_list:
                            stacked = np.stack(frames_list, axis=0)
                            arr = stacked.reshape(out_loop_shape + expected_frame_shape)
                            axes = [ax for ax in loop_axes if ax != "P"] + frame_axes

            if arr is None:
                arr = np.asarray(f.asarray())
                if sizes is not None:
                    if not isinstance(sizes, Mapping) or tuple(sizes.values()) != arr.shape:
                        raise ValueError(
                            f"ND2 axis sizes {sizes!r} do not match array shape {arr.shape}. "
                            "Check the ND2 dimension metadata."
                        )
                    axes = list(sizes)
                    if has_p and selected_idx is not None:
                        p_axis = axes.index("P")
                        arr = np.take(arr, selected_idx, axis=p_axis)
                        axes.pop(p_axis)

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
        if selected not in (None, 0):
            raise ValueError(f"Scene {selected!r} out of range (0..0)")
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
        root = _safe_parse_xml(meta_xml)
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


def _czi_xml_details(meta_xml: str | None) -> tuple[dict[int, str], list[str | None] | None, str | None]:
    """Extract `(scene_names_by_idx, channel_names, pixel_type)` from CZI XML metadata."""
    if not meta_xml or not isinstance(meta_xml, str):
        return {}, None, None
    try:
        root = _safe_parse_xml(meta_xml)
    except ET.ParseError:
        return {}, None, None

    scene_names: dict[int, str] = {}
    channel_names: list[str | None] = []
    pixel_type: str | None = None

    for elem in root.iter():
        tag = _local_tag(elem.tag)
        if tag == "PixelType" and elem.text and pixel_type is None:
            pt = elem.text.strip().lower()
            mapping = {
                "gray8": "uint8",
                "gray16": "uint16",
                "gray32float": "float32",
                "gray32": "int32",
                "bgr24": "uint8",
                "bgr48": "uint16",
            }
            pixel_type = mapping.get(pt, pt)
        elif tag == "Scenes":
            for idx_fallback, child in enumerate(elem):
                if _local_tag(child.tag) == "Scene":
                    idx_raw = child.attrib.get("Index")
                    try:
                        s_idx = int(idx_raw) if idx_raw is not None else idx_fallback
                    except ValueError:
                        s_idx = idx_fallback
                    nm = child.attrib.get("Name")
                    if not nm:
                        for sub in child:
                            if _local_tag(sub.tag) == "Name" and sub.text:
                                nm = sub.text.strip()
                                break
                    if nm and s_idx not in scene_names:
                        scene_names[s_idx] = nm
        elif tag == "Dimensions":
            for child in elem:
                if _local_tag(child.tag) == "Channels":
                    for ch in child:
                        if _local_tag(ch.tag) == "Channel":
                            nm = ch.attrib.get("Name") or ch.attrib.get("Id")
                            channel_names.append(nm.strip() if isinstance(nm, str) and nm.strip() else None)
                    break

    return scene_names, (channel_names if channel_names else None), pixel_type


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
    rect: tuple[int, ...]
    stored_xy: tuple[int, ...]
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


def _czi_tzc_ranges(
    *sources: Any,
    bounds: Mapping[str, Any] | None = None,
    scene_value: int | None = None,
    precomputed_subblocks: list[_CziBlock] | None = None,
) -> tuple[range, range, range]:
    """Enumerate and validate full-resolution subblocks before any pixels are decoded."""
    subblocks: list[_CziBlock] | None
    if precomputed_subblocks is not None:
        subblocks = precomputed_subblocks
    else:
        for source in sources:
            subblocks = _czi_subblocks(source)
            if subblocks is not None:
                break
        else:
            raise _CziNoSubblockApi("CZI backend exposes no subblock directory; cannot verify planes before reading.")
    blocks = [(c, r) for c, r, pyramid in subblocks if not pyramid]
    if not blocks:
        raise ValueError("CZI contains no full-resolution subblocks. The file may be corrupt.")

    if scene_value is not None:
        has_s = any("S" in coords for coords, _ in blocks)
        if has_s:
            filtered = [(c, r) for c, r in blocks if c.get("S", 0) == scene_value]
            if not filtered:
                raise ValueError(f"CZI scene {scene_value} contains no full-resolution subblocks.")
            blocks = filtered

    for ax in sorted({ax for coords, _ in blocks for ax in coords} - set("TZC0")):
        values = {coords.get(ax, 0) for coords, _ in blocks}
        if ax == "S":
            if len(values) > 1:
                raise ValueError(f"CZI contains {len(values)} scenes. Select a single scene before opening.")
            continue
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
        key = (coords.get("T", 0), coords.get("Z", 0), coords.get("C", 0))
        if key in seen:
            raise ValueError(f"CZI has duplicate subblocks at T, Z, C = {key}. The file may be corrupt.")
        seen.add(key)
    ranges = []
    for i, ax in enumerate("TZC"):
        axis_vals = [key[i] for key in seen]
        axis_range = range(min(axis_vals), max(axis_vals) + 1)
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


def _czi_shape_axes_from_blocks(blocks: list[tuple[dict[str, int], tuple[int, ...]]]) -> tuple[list[int] | None, str | None]:
    if not blocks:
        return None, None
    ts = {c.get("T", 0) for c, _ in blocks}
    zs = {c.get("Z", 0) for c, _ in blocks}
    cs = {c.get("C", 0) for c, _ in blocks}
    _, _, w, h = blocks[0][1]
    return [len(ts), len(zs), len(cs), int(h), int(w)], "TZCYX"


def _czi_scenes_from_pylibczi(
    doc: Any,
    scene_names: Mapping[int, str],
    *,
    subblocks: list[_CziBlock] | None = None,
) -> tuple[list[dict[str, Any]], list[int]]:
    scenes_rect = getattr(doc, "scenes_bounding_rectangle", {}) or {}
    bounds = getattr(doc, "total_bounding_box", {}) or {}
    if subblocks is None:
        subblocks = _czi_subblocks(doc)
    full_blocks = [(c, r) for c, r, pyr in subblocks if not pyr] if subblocks is not None else []

    if scenes_rect:
        s_keys = sorted(int(k) for k in scenes_rect)
    else:
        s_keys = sorted({int(c.get("S", 0)) for c, _ in full_blocks}) if full_blocks else [0]
        if "S" in bounds:
            s0, s1 = bounds["S"]
            if s1 - s0 > len(s_keys):
                s_keys = list(range(int(s0), int(s1)))

    scenes: list[dict[str, Any]] = []
    for idx, s_val in enumerate(s_keys):
        s_blocks = [b for b in full_blocks if b[0].get("S", 0) == s_val] if full_blocks else []
        if s_blocks:
            shape, axes_str = _czi_shape_axes_from_blocks(s_blocks)
        else:
            rect = scenes_rect.get(s_val)
            w_val = _czi_field(rect, "w", "width") if rect is not None else None
            h_val = _czi_field(rect, "h", "height") if rect is not None else None
            if w_val is None and "X" in bounds:
                w_val = bounds["X"][1] - bounds["X"][0]
            if h_val is None and "Y" in bounds:
                h_val = bounds["Y"][1] - bounds["Y"][0]
            n_t = (bounds["T"][1] - bounds["T"][0]) if "T" in bounds else 1
            n_z = (bounds["Z"][1] - bounds["Z"][0]) if "Z" in bounds else 1
            n_c = (bounds["C"][1] - bounds["C"][0]) if "C" in bounds else 1
            if w_val is not None and h_val is not None:
                shape = [int(n_t), int(n_z), int(n_c), int(h_val), int(w_val)]
                axes_str = "TZCYX"
            else:
                shape, axes_str = None, None
        scenes.append(
            {
                "index": idx,
                "id": str(s_val),
                "name": scene_names.get(s_val, f"Scene {s_val}"),
                "shape": shape,
                "axes": axes_str,
                "dims": _dims_from_shape_axes(shape, axes_str),
            }
        )
    return scenes, s_keys


def _czi_scenes_from_czifile(cf: Any, scene_names: Mapping[int, str]) -> tuple[list[dict[str, Any]], list[Any]]:
    scenes_map = getattr(cf, "scenes", None)
    if scenes_map is not None:
        keys = list(scenes_map.keys())
        scenes: list[dict[str, Any]] = []
        for idx, key in enumerate(keys):
            sc = scenes_map[key]
            raw_dims = getattr(sc, "dims", None)
            axes_str = "".join(str(d) for d in raw_dims) if raw_dims is not None else None
            raw_shape = getattr(sc, "shape", None)
            shape: list[int] | None
            if raw_shape is not None:
                shape = [int(v) for v in raw_shape]
            else:
                sub = _czi_subblocks(sc)
                full = [(c, r) for c, r, pyr in sub if not pyr] if sub else []
                shape, axes_fallback = _czi_shape_axes_from_blocks(full)
                if axes_str is None:
                    axes_str = axes_fallback
            try:
                s_idx_key = int(key)
            except (TypeError, ValueError):
                s_idx_key = idx
            name = scene_names.get(s_idx_key, str(key) if isinstance(key, str) else f"Scene {key}")
            scenes.append(
                {
                    "index": idx,
                    "id": str(key),
                    "name": name,
                    "shape": shape,
                    "axes": axes_str,
                    "dims": _dims_from_shape_axes(shape, axes_str),
                }
            )
        return scenes, keys

    subblocks = _czi_subblocks(cf)
    full_blocks = [(c, r) for c, r, pyr in subblocks if not pyr] if subblocks is not None else []
    s_values = sorted({int(c.get("S", 0)) for c, _ in full_blocks}) if full_blocks else [0]
    raw_axes = getattr(cf, "axes", None)
    raw_shape = getattr(cf, "shape", None)
    if len(s_values) == 1 and raw_axes is not None and "S" in str(raw_axes).upper() and raw_shape is not None:
        s_pos = str(raw_axes).upper().index("S")
        if s_pos < len(raw_shape) and int(raw_shape[s_pos]) > 1:
            s_values = list(range(int(raw_shape[s_pos])))

    scenes = []
    for idx, s_val in enumerate(s_values):
        s_blocks = [b for b in full_blocks if b[0].get("S", 0) == s_val] if full_blocks else []
        s_shape: list[int] | None
        s_axes_str: str | None
        if s_blocks:
            s_shape, s_axes_str = _czi_shape_axes_from_blocks(s_blocks)
        elif raw_shape is not None and raw_axes is not None:
            ax_list = [ax for ax in str(raw_axes)]
            sh_list = [int(v) for v in raw_shape]
            if "S" in [a.upper() for a in ax_list]:
                s_idx = [a.upper() for a in ax_list].index("S")
                ax_list.pop(s_idx)
                sh_list.pop(s_idx)
            s_shape = sh_list
            s_axes_str = "".join(ax_list)
        else:
            s_shape, s_axes_str = None, None
        scenes.append(
            {
                "index": idx,
                "id": str(s_val),
                "name": scene_names.get(s_val, f"Scene {s_val}"),
                "shape": s_shape,
                "axes": s_axes_str,
                "dims": _dims_from_shape_axes(s_shape, s_axes_str),
            }
        )
    return scenes, s_values


def _read_pylibczi(
    doc: Any,
    *,
    selected_scene: int | str | None = None,
    scene_names: Mapping[int, str] | None = None,
) -> tuple[np.ndarray, str]:
    """pylibCZIrw.read() defaults to the minimum coordinate on every plane axis."""
    scenes_rect = getattr(doc, "scenes_bounding_rectangle", {}) or {}
    bounds = getattr(doc, "total_bounding_box", {}) or {}

    if len(scenes_rect) > 1 and selected_scene is None:
        raise ValueError(f"CZI contains {len(scenes_rect)} scenes. Select a single scene before opening.")

    for ax, (start, stop) in bounds.items():
        if ax == "S":
            continue
        if ax not in ("T", "Z", "C", "Y", "X") and stop - start != 1:
            raise ValueError(
                f"Unsupported CZI axis {ax!r} of size {stop - start}. "
                "Select a single position on this axis before opening."
            )

    subblocks = _czi_subblocks(doc)
    if subblocks is None:
        raise _CziNoSubblockApi("CZI backend exposes no subblock directory; cannot verify planes before reading.")

    scenes_meta, s_keys = _czi_scenes_from_pylibczi(doc, scene_names or {}, subblocks=subblocks)
    if len(s_keys) > 1 and selected_scene is None:
        raise ValueError(f"CZI contains {len(s_keys)} scenes. Select a single scene before opening.")

    target_s: int | None = None
    if selected_scene is not None:
        idx = _select_scene_index(scenes_meta, selected_scene)
        target_s = s_keys[idx]

    # read() zero-fills planes and composites tiles, so the subblocks are the evidence.
    times, slices, channels = _czi_tzc_ranges(
        doc,
        bounds=bounds,
        scene_value=target_s,
        precomputed_subblocks=subblocks,
    )
    shape = (len(times), len(slices), len(channels))

    read_fn = doc.read
    try:
        import inspect

        read_sig = inspect.signature(read_fn)
        accepts_scene = "scene" in read_sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in read_sig.parameters.values()
        )
    except (TypeError, ValueError):
        accepts_scene = False

    def read_plane(t: int, z: int, c: int) -> np.ndarray:
        if (
            target_s is None
            and len(s_keys) <= 1
            and shape == (1, 1, 1)
            and (times.start, slices.start, channels.start) == (0, 0, 0)
        ):
            return read_fn()
        plane_dict: dict[str, int] = {"T": times[t], "Z": slices[z], "C": channels[c]}
        if target_s is not None and (len(s_keys) > 1 or scenes_rect):
            if accepts_scene:
                return read_fn(plane=plane_dict, scene=target_s)
            plane_dict["S"] = target_s
        return read_fn(plane=plane_dict)

    arr, axes = _read_tzc_planes(shape, read_plane)
    if axes.endswith("S") and arr.shape[-1] == 3:
        # pylibCZIrw returns BGR, whereas pack_rgb expects RGB.
        arr = arr[..., ::-1]
    return arr, axes


def _read_czifile(
    cf: Any,
    *,
    selected_scene: int | str | None = None,
    scene_names: Mapping[int, str] | None = None,
) -> tuple[np.ndarray, list[str]]:
    scenes = getattr(cf, "scenes", None)
    if scenes is not None:
        # The scene API separates scenes from the S (color samples) axis.
        if len(scenes) != 1 and selected_scene is None:
            raise ValueError(f"CZI contains {len(scenes)} scenes. Select a single scene before opening.")
        scenes_meta, keys = _czi_scenes_from_czifile(cf, scene_names or {})
        idx = 0 if selected_scene is None else _select_scene_index(scenes_meta, selected_scene)
        scene = scenes[keys[idx]]
        ranges = _czi_tzc_ranges(scene, cf)
        arr, axes = np.asarray(scene.asarray()), list(scene.dims)
    else:
        # The original file API labels scenes S and interleaved samples 0.
        scenes_meta, s_values = _czi_scenes_from_czifile(cf, scene_names or {})
        if len(s_values) > 1 and selected_scene is None:
            raise ValueError(f"CZI contains {len(s_values)} scenes. Select a single scene before opening.")
        target_idx: int | None = None
        target_s: int | None = None
        if selected_scene is not None:
            target_idx = _select_scene_index(scenes_meta, selected_scene)
            target_s = s_values[target_idx]
        ranges = _czi_tzc_ranges(cf, scene_value=target_s)
        arr_czi: np.ndarray | None = None
        axes = []
        # Lazy per-scene subblock slicing when multiple scenes exist and subblocks expose `.data()`
        raw_dir = getattr(cf, "filtered_subblock_directory", None)
        if target_s is not None and len(s_values) > 1 and raw_dir is not None:
            try:
                times, slices_r, channels = ranges
                matching: list[tuple[Any, dict[str, int]]] = []
                for entry in raw_dir:
                    if not callable(getattr(entry, "data", None)):
                        matching.clear()
                        break
                    coords, _rect, is_pyr = _czi_subblock(entry)
                    if is_pyr:
                        continue
                    if coords.get("S") != target_s:
                        continue
                    if _czi_mosaic_index(entry) is not None or "M" in coords:
                        matching.clear()
                        break
                    matching.append((entry, coords))
                if len(matching) == len(times) * len(slices_r) * len(channels) and matching:
                    t_map = {v: i for i, v in enumerate(times)}
                    z_map = {v: i for i, v in enumerate(slices_r)}
                    c_map = {v: i for i, v in enumerate(channels)}
                    first_data = np.asarray(matching[0][0].data())
                    if first_data.ndim >= 2:
                        has_s = first_data.ndim >= 3 and first_data.shape[-1] in (3, 4)
                        yx_shape = first_data.shape[-3:] if has_s else first_data.shape[-2:]
                        cube = np.empty(
                            (len(times), len(slices_r), len(channels), *yx_shape),
                            dtype=first_data.dtype,
                        )
                        seen_tzc: set[tuple[int, int, int]] = set()
                        ok_sbs = True
                        for idx_sb, (entry, coords) in enumerate(matching):
                            t_v = coords.get("T", times.start)
                            z_v = coords.get("Z", slices_r.start)
                            c_v = coords.get("C", channels.start)
                            if t_v not in t_map or z_v not in z_map or c_v not in c_map:
                                ok_sbs = False
                                break
                            key_tzc = (t_map[t_v], z_map[z_v], c_map[c_v])
                            if key_tzc in seen_tzc:
                                ok_sbs = False
                                break
                            seen_tzc.add(key_tzc)
                            plane = first_data if idx_sb == 0 else np.asarray(entry.data())
                            plane_s = plane.reshape(yx_shape) if plane.size == math.prod(yx_shape) else None
                            if plane_s is None:
                                ok_sbs = False
                                break
                            cube[key_tzc] = plane_s
                        if ok_sbs and len(seen_tzc) == len(matching):
                            arr_czi = cube
                            axes = list("TZCYX0" if has_s else "TZCYX")
            except Exception:
                arr_czi = None

        if arr_czi is None:
            arr_czi = np.asarray(cf.asarray())
            axes_raw = getattr(cf, "axes", None)
            if axes_raw is None:
                if arr_czi.ndim != 2:
                    raise ValueError(f"Missing CZI axes for shape {arr_czi.shape}. Check the file metadata.")
                axes_raw = "YX"
            axes = list(axes_raw)
            s_upper = [ax.upper() for ax in axes]
            if target_idx is not None and "S" in s_upper:
                s_pos = s_upper.index("S")
                arr_czi = np.take(arr_czi, target_idx, axis=s_pos)
                axes.pop(s_pos)
            else:
                axes = ["CZI scene (S)" if ax.upper() == "S" else ax for ax in axes]
        arr = arr_czi
    for ax, axis_range in zip("TZC", ranges, strict=True):
        size = arr.shape[axes.index(ax)] if ax in axes else 1
        if size != len(axis_range):
            raise ValueError(f"CZI decoded {ax} size {size} disagrees with {len(axis_range)} acquired subblock(s).")
    return arr, axes


def open_czi(
    path: str | os.PathLike[str],
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open a Zeiss `.czi` file via `pylibCZIrw` or `czifile`."""
    selected = _resolve_scene_arg(scene, position)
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
    channel_names: list[str | None] | None = None

    if pyczi is not None:
        try:
            with pyczi.open_czi(str(path)) as doc:
                meta = getattr(doc, "raw_metadata", None)
                scene_names, ch_names, _ = _czi_xml_details(meta if isinstance(meta, str) else None)
                arr, axes = _read_pylibczi(doc, selected_scene=selected, scene_names=scene_names)
                if isinstance(meta, str):
                    pixel_sizes = _czi_pixel_sizes_from_xml(meta)
                channel_names = ch_names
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
            meta_fn = getattr(cf, "metadata", None)
            meta_xml = meta_fn() if callable(meta_fn) else None
            scene_names, ch_names, _ = _czi_xml_details(meta_xml if isinstance(meta_xml, str) else None)
            arr, axes = _read_czifile(cf, selected_scene=selected, scene_names=scene_names)
            if isinstance(meta_xml, str):
                pixel_sizes = _czi_pixel_sizes_from_xml(meta_xml)
            channel_names = ch_names

    return array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes,
        pixel_sizes=pixel_sizes,
        unit="µm" if pixel_sizes is not None else None,
        channel_names=channel_names,
    )


def _lif_scenes_from_file(lif: Any) -> list[dict[str, Any]]:
    """Extract scene metadata from an open `readlif.reader.LifFile` without calling `get_frame`."""
    img_list = getattr(lif, "image_list", None)
    if isinstance(img_list, Sequence) and len(img_list) > 0:
        n_images = len(img_list)
    else:
        raw_n = getattr(lif, "num_images", None)
        n_images = int(raw_n) if raw_n is not None else 1

    scenes: list[dict[str, Any]] = []
    for idx in range(n_images):
        entry = img_list[idx] if (isinstance(img_list, Sequence) and idx < len(img_list)) else None
        img = lif.get_image(idx) if hasattr(lif, "get_image") else None
        dims = getattr(img, "dims", None) if img is not None else None

        if isinstance(entry, Mapping):
            name = str(entry.get("name") or f"Image {idx}")
            entry_dims = entry.get("dims")
            if dims is None and isinstance(entry_dims, Mapping):
                dims = type("_D", (), {str(k): v for k, v in entry_dims.items()})()
            n_c = int(entry.get("channels", getattr(img, "channels", 1) if img is not None else 1))
        else:
            name = str(getattr(img, "name", None) or f"Image {idx}")
            n_c = max(1, int(getattr(img, "channels", 1))) if img is not None else 1

        nx = max(1, int(getattr(dims, "x", 1))) if dims is not None else 1
        ny = max(1, int(getattr(dims, "y", 1))) if dims is not None else 1
        nz = max(1, int(getattr(dims, "z", 1))) if dims is not None else 1
        nt = max(1, int(getattr(dims, "t", 1))) if dims is not None else 1
        shape = [nt, nz, n_c, ny, nx]
        axes_str = "TZCYX"
        scenes.append(
            {
                "index": idx,
                "id": str(idx),
                "name": name,
                "shape": shape,
                "axes": axes_str,
                "dims": {"x": nx, "y": ny, "z": nz, "c": n_c, "t": nt},
            }
        )
    return scenes


def _lif_file_class() -> Any:
    """Resolve both readlif layouts for opening and metadata inspection."""
    def missing_reader() -> ImportError:
        return _missing_format_error(".lif", "readlif (GPLv3)", "readlif", extra="lif-gpl")

    try:
        reader = importlib.import_module("readlif.reader")
    except ImportError:
        try:
            reader = importlib.import_module("readlif")
        except ImportError as exc:
            raise missing_reader() from exc
    lif_cls = getattr(reader, "LifFile", None)
    if lif_cls is None:
        raise missing_reader()
    return lif_cls


def open_lif(
    path: str | os.PathLike[str],
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open a Leica `.lif` file via the optional `readlif` package."""
    selected = _resolve_scene_arg(scene, position)
    lif_cls = _lif_file_class()
    path = pathlib.Path(path)
    lif = lif_cls(str(path))
    scenes = _lif_scenes_from_file(lif)
    n_images = len(scenes)
    if n_images > 1 and selected is None:
        raise ValueError(f"LIF contains {n_images} images. Select a single image before opening.")
    idx = 0 if selected is None else _select_scene_index(scenes, selected)
    img = lif.get_image(idx)
    dims = getattr(img, "dims", None)
    m_tiles = getattr(dims, "m", 1)
    if m_tiles != 1:
        raise ValueError(f"LIF contains {m_tiles} mosaic tiles. Select a single tile before opening.")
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

    imp = array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes,
        pixel_sizes=pixel_sizes,
        unit="µm" if pixel_sizes is not None else None,
    )
    if scenes and idx < len(scenes) and scenes[idx].get("name"):
        imp.set_prop("Scene.Name", str(scenes[idx]["name"]))
    return imp


_SVS_MPP_RE = re.compile(
    r"\bMPP\s*=\s*([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)",
    re.IGNORECASE,
)


def _extract_svs_mpp(description: str | None) -> float | None:
    if not isinstance(description, str) or not description:
        return None
    m = _SVS_MPP_RE.search(description)
    if m is None:
        return None
    return _parse_positive_float(m.group(1))


def _extract_qptiff_channel_names(series: Any) -> list[str | None] | None:
    pages = getattr(series, "pages", None)
    if not pages:
        return None
    names: list[str | None] = []
    found_qpi = False
    for pg in pages:
        if pg is None:
            continue
        desc = getattr(pg, "description", None)
        if not isinstance(desc, str) or "PerkinElmer-QPI" not in desc:
            names.append(None)
            continue
        found_qpi = True
        try:
            root = _safe_parse_xml(desc)
        except ET.ParseError:
            names.append(None)
            continue
        name_el = next((el for el in root.iter() if _local_tag(el.tag) == "Name" and el.text and el.text.strip()), None)
        if name_el is None:
            name_el = next((el for el in root.iter() if _local_tag(el.tag) == "Biomarker" and el.text and el.text.strip()), None)
        names.append(name_el.text.strip() if name_el is not None and name_el.text else None)
    if not found_qpi or not any(names):
        return None
    return names


def _extract_tiff_resolution(page: Any) -> tuple[float | None, float | None, str | None]:
    tags = getattr(page, "tags", None)
    if tags is None:
        return None, None, None
    px: float | None = None
    py: float | None = None
    unit: str | None = None
    if "XResolution" in tags:
        val = tags["XResolution"].value
        if isinstance(val, tuple) and len(val) == 2 and val[0] and val[1]:
            px = _parse_positive_float(float(val[1]) / float(val[0]))
    if "YResolution" in tags:
        val = tags["YResolution"].value
        if isinstance(val, tuple) and len(val) == 2 and val[0] and val[1]:
            py = _parse_positive_float(float(val[1]) / float(val[0]))
    if "ResolutionUnit" in tags:
        try:
            res_u = int(tags["ResolutionUnit"].value)
        except (TypeError, ValueError):
            res_u = 0
        if res_u == 2:
            unit = "inch"
        elif res_u == 3:
            unit = "cm"
    return px, py, unit


def _extract_lsm_calibration(
    lsm_meta: Mapping[str, Any] | None,
) -> tuple[
    tuple[float | None, float | None, float | None] | None,
    str | None,
    float | None,
    str | None,
    list[str | None] | None,
]:
    if not isinstance(lsm_meta, Mapping):
        return None, None, None, None, None
    px_m = _parse_positive_float(lsm_meta.get("VoxelSizeX"))
    py_m = _parse_positive_float(lsm_meta.get("VoxelSizeY"))
    pz_m = _parse_positive_float(lsm_meta.get("VoxelSizeZ"))
    px = px_m * 1e6 if px_m is not None else None
    py = py_m * 1e6 if py_m is not None else None
    pz = pz_m * 1e6 if pz_m is not None else None
    pixel_sizes = (px, py, pz) if any(v is not None for v in (px, py, pz)) else None
    unit = "µm" if pixel_sizes is not None else None

    time_inc = _parse_positive_float(lsm_meta.get("TimeIntervall"))
    time_unit = "s" if time_inc is not None else None

    channel_names: list[str | None] | None = None
    ch_colors = lsm_meta.get("ChannelColors")
    if isinstance(ch_colors, Mapping):
        raw_names = ch_colors.get("ChannelNames")
        if isinstance(raw_names, (list, tuple)) and raw_names:
            cleaned = [str(n).strip() if isinstance(n, str) and n.strip() else None for n in raw_names]
            if any(cleaned):
                channel_names = cleaned
    return pixel_sizes, unit, time_inc, time_unit, channel_names


def _normalize_tifffile_axes(
    raw_axes: str | None,
    shape: tuple[int, ...],
    dtype: np.dtype,
) -> str | None:
    if not raw_axes or len(raw_axes) != len(shape):
        return None
    axes_chars = list(raw_axes.upper())
    for i, ch in enumerate(axes_chars):
        if ch in ("Q", "I"):
            axes_chars[i] = "Z" if "Z" not in axes_chars else ("T" if "T" not in axes_chars else "C")
        elif ch == "R":
            axes_chars[i] = "C"
        elif ch == "S" and (shape[i] != 3 or dtype != np.uint8):
            axes_chars[i] = "C" if "C" not in axes_chars else ("Z" if "Z" not in axes_chars else "T")
    return "".join(axes_chars)


def _tiff_scenes_from_tif(tif: Any) -> tuple[list[dict[str, Any]], list[OmeTiffSelection]]:
    """Keep each data-bearing OME image paired with its validated page mapping."""
    name = getattr(tif, "filename", None)
    selections = list(_ome_tiff_selections(tif, pathlib.Path(name).name if name else None))
    scenes: list[dict[str, Any]] = []
    series_list = list(getattr(tif, "series", ()) or ())
    if selections or series_list:
        # Generic TIFF series can include a thumbnail or merge same-shaped
        # images. The XML determines the scene count and order in either case.
        for idx in range(len(selections) or len(series_list)):
            series = series_list[idx] if idx < len(series_list) else None
            selection = selections[idx] if selections else None
            axes: str | None
            if selection is not None and selection.ifds is not None and (
                len(selections) != len(series_list) or getattr(series, "kind", None) != "ome"
            ):
                page = tif.pages[int(selection.ifds.flat[0])].aspage()
                axes = "".join(a for a, n in zip("TZC", selection.ifds.shape, strict=True) if n > 1)
                shape = [int(n) for n in selection.ifds.shape if n > 1] + list(page.shape)
                axes += page.axes
            elif series is not None:
                shape = [int(d) for d in series.shape]
                axes = str(series.axes) if getattr(series, "axes", None) else None
            else:
                raise ValueError(f"OME image {idx} has no corresponding TIFF pages")
            dims = _dims_from_shape_axes(shape, axes)
            scene_id, scene_name = str(idx), getattr(series, "name", None) or f"Series {idx}"
            if selection is not None:
                _, image, pixels = selection.elements
                scene_id = image.get("ID") or scene_id
                scene_name = image.get("Name") or scene_name
                for axis in dims:
                    dims[axis] = _parse_positive_int(pixels.get(f"Size{axis.upper()}"), dims[axis])
            scenes.append(
                {
                    "index": idx,
                    "id": scene_id,
                    "name": scene_name,
                    "shape": shape,
                    "axes": axes,
                    "dims": dims,
                    "pyramid_levels": len(getattr(series, "levels", ()) or (series,)),
                }
            )
    elif getattr(tif, "pages", None):
        page0 = tif.pages[0]
        n_pages = len(tif.pages)
        shape = ([n_pages] + [int(d) for d in page0.shape]) if n_pages > 1 else [int(d) for d in page0.shape]
        axes_str = ("Z" + str(page0.axes)) if (n_pages > 1 and page0.axes) else (str(page0.axes) or None)
        scenes.append(
            {
                "index": 0,
                "id": "0",
                "name": "Series 0",
                "shape": shape,
                "axes": axes_str,
                "dims": _dims_from_shape_axes(shape, axes_str),
                "pyramid_levels": 1,
            }
        )
    return scenes, selections


def _apply_ome_scene_metadata(
    imp: ImagePlus, tif: Any, selection: OmeTiffSelection, *, base_series: Any = None,
) -> ImagePlus:
    """Seed calibration from the scene's first logical IFD before XML overrides."""
    if selection.ifds is not None:
        # After series discovery a TiffFrame may share another IFD's keyframe.
        # Read the physical page's own tags, without decoding any pixels.
        page = tif.pages[int(selection.ifds.flat[0])].aspage()
        width, height, unit = opener.read_tiff_resolution(page)
        if unit is not None:
            cal = imp.get_local_calibration()
            cal.pixel_width, cal.pixel_height = width, height
            cal.set_unit(unit)
        if imp.file_info is not None:
            fi = imp.file_info
            fi.description = tif.pages[0].description
            fi.pixel_width, fi.pixel_height, fi.unit = width, height, unit
    return _apply_ome_tiff_metadata(imp, *selection.elements, base_series=base_series)


def open_ome_tiff_series(
    path: str | os.PathLike[str],
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
    level: int = 0,
) -> ImagePlus:
    """Open a specific series/scene and optional pyramid level from an OME-TIFF, pyramidal TIFF, SVS, or QPTIFF."""
    import tifffile

    selected = _resolve_scene_arg(scene, position)
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")
    p = pathlib.Path(path)
    lower = p.name.lower()
    with tifffile.TiffFile(str(p)) as tif:
        scenes, selections = _tiff_scenes_from_tif(tif)
        if not scenes:
            raise ValueError(f"{p.name}: TIFF contains no readable series or pages")
        idx = 0 if selected is None else _select_scene_index(scenes, selected)
        selection = selections[idx] if selections else None
        ome_ifds = selection.ifds if selection is not None and level_int == 0 else None
        series = None
        target_series = None
        if tif.series and idx < len(tif.series):
            series = tif.series[idx]
            levels = tuple(getattr(series, "levels", (series,)) or (series,))
            if level_int >= len(levels):
                raise ValueError(
                    f"level={level_int} is out of range for {p.name!r} "
                    f"(series {idx} has {len(levels)} level(s); pyramidal TIFF, SVS, QPTIFF, or OME-Zarr required)"
                )
            target_series = levels[level_int]

        raw_axes: str | None = None
        if ome_ifds is not None:
            pages_arr = [tif.pages[int(i)].asarray() for i in ome_ifds.ravel()]
            page0 = tif.pages[int(ome_ifds.flat[0])]
            kf0 = getattr(page0, "keyframe", page0)
            st, sz, sc = ome_ifds.shape
            p0_arr = pages_arr[0]
            if (
                p0_arr.ndim == 3
                and int(getattr(kf0, "planarconfig", 1) or 1) == 2
                and p0_arr.shape[0] == int(getattr(kf0, "samplesperpixel", 1) or 1)
            ):
                pages_arr = [np.moveaxis(a, 0, -1) for a in pages_arr]
                p0_arr = pages_arr[0]
            stacked = np.stack(pages_arr, axis=0)
            if p0_arr.ndim == 3:
                stacked = stacked.reshape(st, sz, sc, *p0_arr.shape)
                if stacked.dtype == np.uint16:
                    arr = np.moveaxis(stacked, -1, 3).reshape(
                        st, sz, sc * p0_arr.shape[-1], p0_arr.shape[0], p0_arr.shape[1]
                    )
                    raw_axes = "TZCYX"
                elif sc == 1:
                    arr = stacked[:, :, 0, :, :, :]
                    raw_axes = "TZYXS"
                else:
                    arr = stacked
                    raw_axes = "TZCYXS"
            else:
                arr = stacked.reshape(st, sz, sc, *p0_arr.shape)
                raw_axes = "TZCYX"
        elif target_series is not None:
            arr = np.asarray(target_series.asarray())
            raw_axes = str(target_series.axes) if getattr(target_series, "axes", None) else None
        else:
            if level_int != 0:
                raise ValueError(
                    f"level={level_int} is out of range for non-pyramidal TIFF {p.name!r} "
                    "(pyramidal TIFF, SVS, QPTIFF, or OME-Zarr required)"
                )
            arr = np.asarray(tif.asarray())
            raw_axes = None

        if raw_axes and "S" in raw_axes and "C" in raw_axes and arr.dtype == np.uint16:
            # Keep samples adjacent to their parent channel before merging C and S.
            c_axis = raw_axes.replace("S", "").index("C")
            arr = np.moveaxis(arr, raw_axes.index("S"), c_axis + 1)
            arr = arr.reshape(*arr.shape[:c_axis], -1, *arr.shape[c_axis + 2 :])
            raw_axes = raw_axes.replace("S", "")
        axes_for_imp = _normalize_tifffile_axes(raw_axes, arr.shape, arr.dtype)

        pixel_sizes = None
        unit = None
        time_inc = None
        time_unit = None
        channel_names: list[str | None] | None = None

        if selection is None:
            first_page = None
            if series is not None and getattr(series, "pages", None):
                first_page = next((pg for pg in series.pages if pg is not None), None)
            if first_page is None and getattr(tif, "pages", None):
                first_page = tif.pages[0]

            if bool(getattr(tif, "is_lsm", False)):
                pixel_sizes, unit, time_inc, time_unit, channel_names = _extract_lsm_calibration(
                    getattr(tif, "lsm_metadata", None)
                )
            if pixel_sizes is None and first_page is not None:
                desc = getattr(first_page, "description", None)
                if bool(getattr(tif, "is_svs", False)) or lower.endswith(".svs"):
                    mpp = _extract_svs_mpp(desc)
                    if mpp is not None:
                        pixel_sizes = (mpp, mpp, None)
                        unit = "µm"
                if pixel_sizes is None:
                    rx, ry, runit = _extract_tiff_resolution(first_page)
                    if rx is not None or ry is not None:
                        pixel_sizes = (rx, ry, None)
                        unit = runit
            if channel_names is None and series is not None and (
                bool(getattr(tif, "is_qpi", False)) or lower.endswith(".qptiff")
            ):
                qpi_names = _extract_qptiff_channel_names(series)
                if qpi_names:
                    channel_names = qpi_names
                    if axes_for_imp and "C" not in axes_for_imp and "Z" in axes_for_imp:
                        z_pos = axes_for_imp.index("Z")
                        if arr.shape[z_pos] == len(qpi_names):
                            axes_for_imp = axes_for_imp[:z_pos] + "C" + axes_for_imp[z_pos + 1 :]

        if level_int > 0 and pixel_sizes is not None and series is not None and target_series is not None:
            s0_axes = str(getattr(series, "axes", "") or "").upper()
            t_axes = str(getattr(target_series, "axes", "") or "").upper()
            if "X" in s0_axes and "Y" in s0_axes and "X" in t_axes and "Y" in t_axes:
                base_w = int(series.shape[s0_axes.index("X")])
                base_h = int(series.shape[s0_axes.index("Y")])
                lvl_w = int(target_series.shape[t_axes.index("X")])
                lvl_h = int(target_series.shape[t_axes.index("Y")])
                px, py, pz = pixel_sizes
                if px is not None and lvl_w > 0:
                    px = px * (base_w / lvl_w)
                if py is not None and lvl_h > 0:
                    py = py * (base_h / lvl_h)
                pixel_sizes = (px, py, pz)

        imp = array_to_image_plus(
            p.name,
            arr,
            path=p,
            axes=axes_for_imp,
            pixel_sizes=pixel_sizes,
            unit=unit,
            channel_names=channel_names,
            file_format=opener.FORMAT_TIFF,
        )
        if time_inc is not None:
            imp.calibration.frame_interval = time_inc
            if time_unit:
                imp.calibration.set_time_unit(time_unit)
        if scenes[idx].get("name"):
            imp.set_prop("Scene.Name", str(scenes[idx]["name"]))
        if selection is not None:
            imp = _apply_ome_scene_metadata(imp, tif, selection, base_series=series if level_int else None)
        return imp


def open_lsm(
    path: str | os.PathLike[str],
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open a Zeiss `.lsm` confocal microscopy file via `tifffile`."""
    import tifffile

    selected = _resolve_scene_arg(scene, position)
    p = pathlib.Path(path)
    with tifffile.TiffFile(str(p)) as tif:
        is_lsm = bool(getattr(tif, "is_lsm", False))
        lsm_meta = getattr(tif, "lsm_metadata", None) if is_lsm else None
        scenes, _ = _tiff_scenes_from_tif(tif)
        if not scenes:
            raise ValueError(f"{p.name}: LSM file contains no readable series or pages")

        # Handle multi-position LSM (`P` axis on series 0) as scenes if present.
        series0 = tif.series[0] if tif.series else None
        raw_axes0 = str(series0.axes).upper() if (series0 is not None and getattr(series0, "axes", None)) else ""
        if series0 is not None and "P" in raw_axes0 and series0.shape[raw_axes0.index("P")] > 1:
            p_axis = raw_axes0.index("P")
            n_pos = int(series0.shape[p_axis])
            pos_scenes = [
                {"index": i, "id": str(i), "name": f"Position {i}"}
                for i in range(n_pos)
            ]
            pos_idx = 0 if selected is None else _select_scene_index(pos_scenes, selected)
            arr_pos: np.ndarray | None = None
            raw_axes = raw_axes0[:p_axis] + raw_axes0[p_axis + 1 :]
            # Lazy multi-position page slicing: read only the TIFF pages for `P == pos_idx`.
            series_pages = [pg for pg in (getattr(series0, "pages", None) or ()) if pg is not None]
            if series_pages and len(raw_axes0) == len(series0.shape):
                prod = 1
                split_at = -1
                for k_ax in range(len(series0.shape)):
                    prod *= int(series0.shape[k_ax])
                    if prod == len(series_pages) and k_ax >= p_axis:
                        split_at = k_ax + 1
                        break
                if split_at > p_axis:
                    lead_shape = tuple(int(d) for d in series0.shape[:split_at])
                    tail_shape = tuple(int(d) for d in series0.shape[split_at:])
                    lead_strides = [1] * len(lead_shape)
                    for i_s in range(len(lead_shape) - 2, -1, -1):
                        lead_strides[i_s] = lead_strides[i_s + 1] * lead_shape[i_s + 1]
                    coord_ranges = [
                        (pos_idx,) if i_s == p_axis else range(lead_shape[i_s])
                        for i_s in range(len(lead_shape))
                    ]
                    sel_pages = [
                        series_pages[sum(c * st for c, st in zip(coords, lead_strides, strict=True))]
                        for coords in itertools.product(*coord_ranges)
                    ]
                    first_pg_arr = np.asarray(sel_pages[0].asarray())
                    if first_pg_arr.shape == tail_shape:
                        out_lead = tuple(
                            lead_shape[i_s] for i_s in range(len(lead_shape)) if i_s != p_axis
                        )
                        buf = np.empty((len(sel_pages), *tail_shape), dtype=first_pg_arr.dtype)
                        buf[0] = first_pg_arr
                        for i_pg in range(1, len(sel_pages)):
                            buf[i_pg] = np.asarray(sel_pages[i_pg].asarray())
                        arr_pos = buf.reshape(out_lead + tail_shape)
            if arr_pos is None:
                full_arr = np.asarray(series0.asarray())
                arr_pos = np.take(full_arr, pos_idx, axis=p_axis)
            arr = arr_pos
            scene_name = pos_scenes[pos_idx]["name"]
        else:
            idx = 0 if selected is None else _select_scene_index(scenes, selected)
            if tif.series and idx < len(tif.series):
                target_series = tif.series[idx]
                arr = np.asarray(target_series.asarray())
                raw_axes = str(target_series.axes).upper() if getattr(target_series, "axes", None) else ""
            else:
                arr = np.asarray(tif.asarray())
                raw_axes = ""
            scene_name = str(scenes[idx].get("name") or f"Series {idx}")

        # Strip any remaining non-canonical position/mosaic singleton or leading axes.
        for extra_ax in ("P", "M"):
            if extra_ax in raw_axes:
                ax_pos = raw_axes.index(extra_ax)
                arr = np.take(arr, 0, axis=ax_pos)
                raw_axes = raw_axes[:ax_pos] + raw_axes[ax_pos + 1 :]

        axes_for_imp = _normalize_tifffile_axes(raw_axes or None, arr.shape, arr.dtype)
        pixel_sizes, unit, time_inc, time_unit, channel_names = _extract_lsm_calibration(lsm_meta)
        if pixel_sizes is None and getattr(tif, "pages", None):
            rx, ry, runit = _extract_tiff_resolution(tif.pages[0])
            if rx is not None or ry is not None:
                pixel_sizes = (rx, ry, None)
                unit = runit

        imp = array_to_image_plus(
            p.name,
            arr,
            path=p,
            axes=axes_for_imp,
            pixel_sizes=pixel_sizes,
            unit=unit,
            channel_names=channel_names,
            file_format=opener.FORMAT_TIFF,
        )
        if time_inc is not None:
            imp.calibration.frame_interval = time_inc
            if time_unit:
                imp.calibration.set_time_unit(time_unit)
        if scene_name:
            imp.set_prop("Scene.Name", scene_name)
        return imp


# --------------------------------------------------------------------------
# Optional lazy h5py reader for Imaris (.ims) & generic HDF5 (.h5)
# --------------------------------------------------------------------------
_IMARIS_INDEX_RE = re.compile(r"(\d+)$")


def _import_h5py(ext: str) -> Any:
    try:
        return importlib.import_module("h5py")
    except ImportError as exc:
        raise _missing_format_error(ext, "h5py", "h5py", extra="science") from exc


def _decode_h5_attr(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace").strip("\x00 ")
    if isinstance(val, str):
        return val.strip("\x00 ")
    if isinstance(val, np.ndarray):
        if val.ndim == 0:
            return _decode_h5_attr(val.item())
        if val.dtype.kind in ("S", "U", "O"):
            parts: list[str] = []
            for item in val.ravel():
                if isinstance(item, (bytes, np.bytes_)):
                    parts.append(bytes(item).decode("utf-8", errors="replace"))
                else:
                    parts.append(str(item))
            return "".join(parts).strip("\x00 ")
        return str(val)
    return str(val).strip("\x00 ")


def _is_h5_group(obj: Any) -> bool:
    return hasattr(obj, "keys") and callable(obj.keys) and not (
        hasattr(obj, "shape") and hasattr(obj, "dtype")
    )


def _is_h5_dataset(obj: Any) -> bool:
    return hasattr(obj, "shape") and hasattr(obj, "dtype")


def _sorted_indexed_children(group: Any, prefix: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for key in group.keys():
        key_str = str(key)
        if not key_str.startswith(prefix):
            continue
        m = _IMARIS_INDEX_RE.search(key_str)
        if m is None:
            continue
        child = group[key]
        if _is_h5_group(child):
            out.append((int(m.group(1)), key_str))
    out.sort(key=lambda pair: pair[0])
    return out


def _is_imaris_h5(h5file: Any) -> bool:
    if "DataSet" not in h5file:
        return False
    ds_group = h5file["DataSet"]
    if not _is_h5_group(ds_group):
        return False
    return bool(_sorted_indexed_children(ds_group, "ResolutionLevel"))


def _imaris_info_calibration(
    h5file: Any,
    n_channels: int,
    base_zyx: tuple[int, int, int],
) -> tuple[
    tuple[float | None, float | None, float | None] | None,
    str | None,
    list[str | None] | None,
    list[tuple[int, int, int] | None],
    tuple[int | None, int | None, int | None],
]:
    pixel_sizes: tuple[float | None, float | None, float | None] | None = None
    unit: str | None = None
    channel_names: list[str | None] | None = None
    channel_rgbs: list[tuple[int, int, int] | None] = []
    declared_zyx: tuple[int | None, int | None, int | None] = (None, None, None)

    if "DataSetInfo" not in h5file or not _is_h5_group(h5file["DataSetInfo"]):
        return pixel_sizes, unit, channel_names, channel_rgbs, declared_zyx

    info = h5file["DataSetInfo"]
    if "Image" in info and _is_h5_group(info["Image"]):
        attrs = getattr(info["Image"], "attrs", {}) or {}
        dec_x = _parse_positive_int(_decode_h5_attr(attrs.get("X")), 0) or None
        dec_y = _parse_positive_int(_decode_h5_attr(attrs.get("Y")), 0) or None
        dec_z = _parse_positive_int(_decode_h5_attr(attrs.get("Z")), 0) or None
        declared_zyx = (dec_z, dec_y, dec_x)

        eff_z = dec_z if (dec_z is not None and dec_z <= base_zyx[0]) else base_zyx[0]
        eff_y = dec_y if (dec_y is not None and dec_y <= base_zyx[1]) else base_zyx[1]
        eff_x = dec_x if (dec_x is not None and dec_x <= base_zyx[2]) else base_zyx[2]

        ext_min_x = _parse_finite_float(_decode_h5_attr(attrs.get("ExtMin0")))
        ext_max_x = _parse_finite_float(_decode_h5_attr(attrs.get("ExtMax0")))
        ext_min_y = _parse_finite_float(_decode_h5_attr(attrs.get("ExtMin1")))
        ext_max_y = _parse_finite_float(_decode_h5_attr(attrs.get("ExtMax1")))
        ext_min_z = _parse_finite_float(_decode_h5_attr(attrs.get("ExtMin2")))
        ext_max_z = _parse_finite_float(_decode_h5_attr(attrs.get("ExtMax2")))

        px = (
            _parse_positive_float((ext_max_x - ext_min_x) / eff_x)
            if (ext_min_x is not None and ext_max_x is not None and eff_x > 0)
            else None
        )
        py = (
            _parse_positive_float((ext_max_y - ext_min_y) / eff_y)
            if (ext_min_y is not None and ext_max_y is not None and eff_y > 0)
            else None
        )
        pz = (
            _parse_positive_float((ext_max_z - ext_min_z) / eff_z)
            if (ext_min_z is not None and ext_max_z is not None and eff_z > 0)
            else None
        )
        if any(v is not None for v in (px, py, pz)):
            pixel_sizes = (px, py, pz)
            raw_unit = _decode_h5_attr(attrs.get("Unit"))
            unit = _normalize_unit(raw_unit or "µm")

    ch_names: list[str | None] = []
    for c_idx in range(n_channels):
        ch_key = f"Channel {c_idx}"
        if ch_key in info and _is_h5_group(info[ch_key]):
            c_attrs = getattr(info[ch_key], "attrs", {}) or {}
            cname = _decode_h5_attr(c_attrs.get("Name")) or None
            ch_names.append(cname)
            color_str = _decode_h5_attr(c_attrs.get("Color"))
            rgb_val: tuple[int, int, int] | None = None
            if color_str:
                parts = color_str.split()
                if len(parts) >= 3:
                    rgb_floats = [_parse_finite_float(parts[k]) for k in range(3)]
                    if rgb_floats[0] is not None and rgb_floats[1] is not None and rgb_floats[2] is not None:
                        r_f, g_f, b_f = float(rgb_floats[0]), float(rgb_floats[1]), float(rgb_floats[2])
                        scale = 255.0 if max(r_f, g_f, b_f) <= 1.0 else 1.0
                        rgb_val = (
                            max(0, min(255, int(round(r_f * scale)))),
                            max(0, min(255, int(round(g_f * scale)))),
                            max(0, min(255, int(round(b_f * scale)))),
                        )
            channel_rgbs.append(rgb_val)
        else:
            ch_names.append(None)
            channel_rgbs.append(None)
    if any(ch_names):
        channel_names = ch_names

    return pixel_sizes, unit, channel_names, channel_rgbs, declared_zyx


def _imaris_level_dims(
    level_group: Any,
    level_idx: int,
    declared_zyx: tuple[int | None, int | None, int | None],
) -> tuple[int, int, tuple[int, int, int], np.dtype, list[str], list[str]]:
    tps = _sorted_indexed_children(level_group, "TimePoint")
    if not tps:
        raise ValueError(f"Imaris ResolutionLevel {level_idx} contains no TimePoint groups")
    tp_keys = [k for _, k in tps]
    tp0 = level_group[tp_keys[0]]
    chs = _sorted_indexed_children(tp0, "Channel")
    if not chs:
        raise ValueError(f"Imaris {tp_keys[0]} contains no Channel groups")
    ch_keys = [k for _, k in chs]
    ch0 = tp0[ch_keys[0]]
    if "Data" not in ch0 or not _is_h5_dataset(ch0["Data"]):
        raise ValueError(f"Imaris {tp_keys[0]}/{ch_keys[0]} missing Data dataset")
    ds0 = ch0["Data"]
    raw_shape = tuple(int(d) for d in ds0.shape)
    if len(raw_shape) == 2:
        raw_zyx = (1, raw_shape[0], raw_shape[1])
    elif len(raw_shape) >= 3:
        raw_zyx = (raw_shape[-3], raw_shape[-2], raw_shape[-1])
    else:
        raise ValueError(f"Imaris Data dataset has unsupported shape {raw_shape}")

    ch_attrs = getattr(ch0, "attrs", {}) or {}
    attr_x = _parse_positive_int(_decode_h5_attr(ch_attrs.get("ImageSizeX")), 0) or None
    attr_y = _parse_positive_int(_decode_h5_attr(ch_attrs.get("ImageSizeY")), 0) or None
    attr_z = _parse_positive_int(_decode_h5_attr(ch_attrs.get("ImageSizeZ")), 0) or None
    if level_idx == 0:
        crop_z = attr_z or declared_zyx[0]
        crop_y = attr_y or declared_zyx[1]
        crop_x = attr_x or declared_zyx[2]
    else:
        crop_z, crop_y, crop_x = attr_z, attr_y, attr_x

    eff_z = crop_z if (crop_z is not None and crop_z <= raw_zyx[0]) else raw_zyx[0]
    eff_y = crop_y if (crop_y is not None and crop_y <= raw_zyx[1]) else raw_zyx[1]
    eff_x = crop_x if (crop_x is not None and crop_x <= raw_zyx[2]) else raw_zyx[2]
    return len(tp_keys), len(ch_keys), (eff_z, eff_y, eff_x), np.dtype(ds0.dtype), tp_keys, ch_keys


def _h5_discover_datasets(h5file: Any) -> list[tuple[str, Any]]:
    found_2d_plus: list[tuple[str, Any]] = []
    found_1d: list[tuple[str, Any]] = []

    def _walk(grp: Any, prefix: str) -> None:
        for key in sorted(str(k) for k in grp.keys()):
            obj = grp[key]
            full = f"{prefix}/{key}" if prefix else key
            if _is_h5_dataset(obj):
                dt = np.dtype(obj.dtype)
                if dt.kind not in ("b", "i", "u", "f"):
                    continue
                ndim = len(obj.shape)
                if ndim >= 2 and all(int(d) > 0 for d in obj.shape):
                    found_2d_plus.append((full, obj))
                elif ndim == 1 and int(obj.shape[0]) > 0:
                    found_1d.append((full, obj))
            elif _is_h5_group(obj):
                _walk(obj, full)

    _walk(h5file, "")
    pool = found_2d_plus if found_2d_plus else found_1d
    preferred = ("data", "image", "volume", "raw", "exported_data")

    def _rank(item: tuple[str, Any]) -> tuple[int, str]:
        name_low = item[0].lower()
        leaf = name_low.rsplit("/", 1)[-1]
        if leaf in preferred:
            return (preferred.index(leaf), item[0])
        return (len(preferred), item[0])

    pool.sort(key=_rank)
    return pool


def _extract_h5_dataset_meta(
    ds: Any,
    root: Any,
) -> tuple[
    str | None,
    tuple[float | None, float | None, float | None] | None,
    str | None,
    list[str | None] | None,
]:
    ds_attrs = getattr(ds, "attrs", {}) or {}
    root_attrs = getattr(root, "attrs", {}) or {}

    axes_str: str | None = None
    for key in ("axes", "dimension_order", "dimensionOrder"):
        raw = ds_attrs.get(key) if key in ds_attrs else root_attrs.get(key)
        decoded = _decode_h5_attr(raw)
        if decoded and len(decoded) == len(ds.shape):
            axes_str = decoded.upper()
            break

    pixel_sizes: tuple[float | None, float | None, float | None] | None = None
    unit: str | None = None
    for key, default_u in (
        ("element_size_um", "µm"),
        ("voxel_size", "µm"),
        ("spacing", "µm"),
        ("resolution", None),
    ):
        raw = ds_attrs.get(key) if key in ds_attrs else root_attrs.get(key)
        if raw is None:
            continue
        try:
            vals = [float(v) for v in np.asarray(raw, dtype=np.float64).ravel().tolist()]
        except (TypeError, ValueError):
            continue
        if len(vals) == 2:
            py = _parse_positive_float(vals[0])
            px = _parse_positive_float(vals[1])
            if px is not None or py is not None:
                pixel_sizes = (px, py, None)
                unit = default_u
                break
        elif len(vals) >= 3:
            pz = _parse_positive_float(vals[0])
            py = _parse_positive_float(vals[1])
            px = _parse_positive_float(vals[2])
            if any(v is not None for v in (px, py, pz)):
                pixel_sizes = (px, py, pz)
                unit = default_u
                break

    for ukey in ("unit", "units", "spatial_unit"):
        raw_u = ds_attrs.get(ukey) if ukey in ds_attrs else root_attrs.get(ukey)
        dec_u = _decode_h5_attr(raw_u)
        if dec_u:
            unit = _normalize_unit(dec_u)
            break

    channel_names: list[str | None] | None = None
    raw_ch = ds_attrs.get("channel_names") if "channel_names" in ds_attrs else root_attrs.get("channel_names")
    if raw_ch is not None:
        if isinstance(raw_ch, (list, tuple, np.ndarray)):
            ch_list = [_decode_h5_attr(v) or None for v in raw_ch]
            if any(ch_list):
                channel_names = ch_list

    return axes_str, pixel_sizes, unit, channel_names


def open_h5(
    path: str | os.PathLike[str],
    *,
    level: int = 0,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open an Imaris (`.ims`) or generic HDF5 (`.h5`) file via optional lazy `h5py`."""
    p = pathlib.Path(path)
    lower = p.name.lower()
    ext = ".ims" if lower.endswith(".ims") else ".h5"
    if isinstance(level, (bool, np.bool_)) or not isinstance(level, (int, np.integer)):
        raise ValueError(f"level must be a non-negative integer; got {level!r}")
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")
    selected = _resolve_scene_arg(scene, position)

    h5py = _import_h5py(ext)
    with h5py.File(str(p), "r") as h5f:
        if _is_imaris_h5(h5f):
            ds_group = h5f["DataSet"]
            levels = _sorted_indexed_children(ds_group, "ResolutionLevel")
            if level_int >= len(levels):
                raise ValueError(
                    f"level={level_int} is out of range for Imaris file {p.name!r} "
                    f"(file has {len(levels)} resolution level(s))"
                )
            _, lvl0_key = levels[0]
            _n_t0, n_c0, raw0_zyx, _dt0, _tp0, _ch0 = _imaris_level_dims(
                ds_group[lvl0_key], 0, (None, None, None)
            )
            pixel_sizes, unit, channel_names, channel_rgbs, declared_zyx = _imaris_info_calibration(
                h5f, n_c0, raw0_zyx
            )
            _, _, base_zyx, _, _, _ = _imaris_level_dims(ds_group[lvl0_key], 0, declared_zyx)
            scenes = [{"index": 0, "id": "0", "name": p.name}]
            if selected is not None:
                _select_scene_index(scenes, selected)

            lvl_num, lvl_key = levels[level_int]
            lvl_group = ds_group[lvl_key]
            n_t, n_c, (eff_z, eff_y, eff_x), dtype, tp_keys, ch_keys = _imaris_level_dims(
                lvl_group, lvl_num, declared_zyx
            )
            cube = np.empty((n_t, eff_z, n_c, eff_y, eff_x), dtype=dtype)
            for t_i, tp_k in enumerate(tp_keys):
                tp_grp = lvl_group[tp_k]
                for c_i, ch_k in enumerate(ch_keys):
                    ds = tp_grp[ch_k]["Data"]
                    if len(ds.shape) == 2:
                        cube[t_i, 0, c_i] = np.asarray(ds[:eff_y, :eff_x])
                    else:
                        cube[t_i, :, c_i] = np.asarray(ds[:eff_z, :eff_y, :eff_x])

            if level_int > 0 and pixel_sizes is not None:
                px, py, pz = pixel_sizes
                if px is not None and eff_x > 0:
                    px = px * (base_zyx[2] / eff_x)
                if py is not None and eff_y > 0:
                    py = py * (base_zyx[1] / eff_y)
                if pz is not None and eff_z > 0:
                    pz = pz * (base_zyx[0] / eff_z)
                pixel_sizes = (px, py, pz)

            imp = array_to_image_plus(
                p.name,
                cube,
                path=p,
                axes="TZCYX",
                pixel_sizes=pixel_sizes,
                unit=unit,
                channel_names=channel_names,
            )
            if imp.image_type != COLOR_RGB and any(rgb is not None for rgb in channel_rgbs[: imp.n_channels]):
                n_ch = max(1, int(imp.n_channels))
                if n_ch == 1 and channel_rgbs[0] is not None:
                    lut = composite_image.lut_from_color(channel_rgbs[0])
                    lut.min, lut.max = imp.luts[0].min, imp.luts[0].max
                    imp.luts = [lut]
                    imp._color_model = Lut(lut.palette.copy(), min=lut.min, max=lut.max)
                elif n_ch > 1:
                    if not imp.composite:
                        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
                    for c_i in range(n_ch):
                        rgb = channel_rgbs[c_i] if c_i < len(channel_rgbs) else None
                        if rgb is not None:
                            lut = composite_image.lut_from_color(rgb)
                            lut.min, lut.max = imp.luts[c_i].min, imp.luts[c_i].max
                            imp.luts[c_i] = lut
                    imp.custom_luts = True
            return imp

        datasets = _h5_discover_datasets(h5f)
        if not datasets:
            raise ValueError(f"{p.name}: HDF5 file contains no readable numeric image datasets")
        if level_int != 0:
            raise ValueError(
                f"level={level_int} is only supported for pyramidal Imaris (.ims) HDF5 files; got {p.name!r}"
            )
        scenes = [
            {"index": i, "id": ds_path, "name": ds_path}
            for i, (ds_path, _ds) in enumerate(datasets)
        ]
        idx = 0 if selected is None else _select_scene_index(scenes, selected)
        ds_path, ds = datasets[idx]
        arr = np.asarray(ds[...])
        axes_str, pixel_sizes, unit, channel_names = _extract_h5_dataset_meta(ds, h5f)
        imp = array_to_image_plus(
            p.name,
            arr,
            path=p,
            axes=axes_str,
            pixel_sizes=pixel_sizes,
            unit=unit,
            channel_names=channel_names,
        )
        imp.set_prop("Scene.Name", ds_path)
        return imp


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


@dataclass(frozen=True)
class _NgffMeta:
    path: str | None
    axes: list[str] | None
    pixel_sizes: tuple[float | None, float | None, float | None] | None
    unit: str | None
    channel_names: list[str | None] | None
    time_increment: float | None
    time_unit: str | None
    levels: int
    version: str | None
    axis_units: tuple[str, str, str] | None
    translation: dict[str, float]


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
    # Keep the ten fields consumed by annotations and metadata inspection.
    meta = _ngff_image_metadata(attrs, level=level)
    return (
        meta.path, meta.axes, meta.pixel_sizes, meta.unit, meta.channel_names,
        meta.time_increment, meta.time_unit, meta.levels, meta.version, meta.axis_units,
    )


def _ngff_transforms(
    axes: list[str], dataset: dict[str, Any], multiscale: dict[str, Any]
) -> tuple[dict[str, float], dict[str, float]]:
    """Compose dataset transforms followed by the transforms shared by all levels."""
    scale: dict[str, float] = {}
    translation: dict[str, float] = {}
    for node in (dataset, multiscale):
        transforms = node.get("coordinateTransformations")
        if transforms is None:
            continue
        if not isinstance(transforms, list):
            raise ValueError(
                "OME-Zarr coordinateTransformations must be a JSON array; "
                f"got {type(transforms).__name__}"
            )
        for tr in transforms:
            if not isinstance(tr, dict) or tr.get("type") not in ("scale", "translation"):
                continue
            kind = tr["type"]
            vector = tr.get(kind)
            if vector is None:
                continue
            if not isinstance(vector, list):
                raise ValueError(f"OME-Zarr {kind} transform must be a JSON array; got {type(vector).__name__}")
            if len(vector) != len(axes):
                continue
            for axis, raw in zip(axes, vector, strict=True):
                value = _parse_finite_float(raw)
                if value is None:
                    continue
                if kind == "translation":
                    translation[axis] = translation.get(axis, 0.0) + value
                elif value > 0:
                    scale[axis] = scale.get(axis, 1.0) * value
                    if axis in translation:
                        translation[axis] *= value
    return scale, translation


def _ngff_image_metadata(attrs: dict[str, Any], *, level: int) -> _NgffMeta:
    """Read the selected resolution, including the physical translation for image loaders."""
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
    translation: dict[str, float] = {}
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
                scale, translation = _ngff_transforms(axes_names, datasets[level], ms)
                px, py, pz = (scale.get(axis) for axis in "XYZ")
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
                time_increment = scale.get("T")
                if time_increment is not None:
                    time_unit = axis_units.get("T")

    channel_names: list[str | None] | None = None
    omero = attrs.get("omero") or (ome_root.get("omero") if ome_root else None)
    if isinstance(omero, dict) and isinstance(omero.get("channels"), list):
        channel_names = [
            ch.get("label") if isinstance(ch, dict) else None
            for ch in omero["channels"]
        ]

    return _NgffMeta(
        ds_path, axes_names, pixel_sizes, unit, channel_names,
        time_increment, time_unit, n_levels, ome_version, axis_unit_triple, translation,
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


_PURE_ZARR_COMPRESSORS: frozenset[str] = frozenset({"zlib", "gzip", "bz2", "lzma", "crc32c", "zstd", "blosc"})


def _make_crc32c_table() -> tuple[int, ...]:
    poly = 0x82F63B78
    table: list[int] = []
    for i in range(256):
        crc = i
        for _ in range(8):
            crc = (crc >> 1) ^ poly if (crc & 1) else (crc >> 1)
        table.append(crc)
    return tuple(table)


_CRC32C_TABLE: tuple[int, ...] = _make_crc32c_table()


def _crc32c(data: bytes) -> int:
    """Compute Castagnoli CRC-32C (polynomial `0x82F63B78`) in pure Python."""
    crc = 0xFFFFFFFF
    table = _CRC32C_TABLE
    for b in data:
        crc = table[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def _decode_crc32c(raw: bytes) -> bytes:
    if len(raw) < 4:
        raise ValueError(f"Zarr crc32c payload truncated ({len(raw)} bytes < 4)")
    payload = raw[:-4]
    (expected,) = struct.unpack("<I", raw[-4:])
    actual = _crc32c(payload)
    if actual != expected:
        raise ValueError(
            f"Zarr crc32c checksum mismatch: expected 0x{expected:08x}, got 0x{actual:08x}"
        )
    return payload


def _try_import_optional(name: str) -> Any | None:
    try:
        return importlib.import_module(name)
    except ImportError:
        return None


def _has_zstd_runtime() -> bool:
    return any(
        _try_import_optional(mod) is not None
        for mod in ("compression.zstd", "zstandard", "numcodecs.zstd", "imagecodecs", "pyzstd")
    )


def _has_lz4_runtime() -> bool:
    return any(
        _try_import_optional(mod) is not None
        for mod in ("lz4.block", "numcodecs.lz4", "imagecodecs")
    )


def _has_blosc_runtime() -> bool:
    return any(
        _try_import_optional(mod) is not None
        for mod in ("blosc", "blosc2", "numcodecs.blosc", "imagecodecs")
    )


def _decompress_zstd(raw: bytes) -> bytes:
    cz = _try_import_optional("compression.zstd")
    if cz is not None and hasattr(cz, "decompress"):
        return bytes(cz.decompress(raw))
    zstd_mod = _try_import_optional("zstandard")
    if zstd_mod is not None:
        return bytes(zstd_mod.ZstdDecompressor().decompress(raw))
    nc_zstd = _try_import_optional("numcodecs.zstd")
    if nc_zstd is not None and hasattr(nc_zstd, "Zstd"):
        return bytes(nc_zstd.Zstd().decode(raw))
    ic = _try_import_optional("imagecodecs")
    if ic is not None and hasattr(ic, "zstd_decode"):
        return bytes(ic.zstd_decode(raw))
    pyzstd_mod = _try_import_optional("pyzstd")
    if pyzstd_mod is not None:
        return bytes(pyzstd_mod.decompress(raw))
    raise _UnsupportedPureZarrCodec(
        "Zarr 'zstd' codec requires `zstandard`, `numcodecs`, or `imagecodecs` (pip install zstandard)"
    )


def _decompress_lz4_block(raw: bytes, expected_len: int) -> bytes:
    lz4_block = _try_import_optional("lz4.block")
    if lz4_block is not None:
        return bytes(lz4_block.decompress(raw, uncompressed_size=expected_len))
    nc_lz4 = _try_import_optional("numcodecs.lz4")
    if nc_lz4 is not None:
        return bytes(nc_lz4.LZ4().decode(struct.pack("<I", expected_len) + raw))
    ic = _try_import_optional("imagecodecs")
    if ic is not None and hasattr(ic, "lz4_decode"):
        return bytes(ic.lz4_decode(raw, out=expected_len))
    raise _UnsupportedPureZarrCodec(
        "Blosc 'lz4' payload requires `lz4`, `numcodecs`, or `blosc` (pip install lz4)"
    )


def _blosc_unshuffle(data: bytes, typesize: int) -> bytes:
    if typesize <= 1:
        return data
    n_elems = len(data) // typesize
    split_bytes = n_elems * typesize
    arr = np.frombuffer(data[:split_bytes], dtype=np.uint8).reshape(typesize, n_elems)
    out = np.ascontiguousarray(arr.T).tobytes()
    if split_bytes < len(data):
        out += data[split_bytes:]
    return out


def _blosc_bitunshuffle(data: bytes, typesize: int) -> bytes:
    if typesize <= 1:
        return data
    n_elems = len(data) // typesize
    n_groups8 = n_elems // 8
    chunks: list[bytes] = []
    if n_groups8 > 0:
        group_bytes = 8 * typesize
        arr = np.frombuffer(data[: n_groups8 * group_bytes], dtype=np.uint8).reshape(
            n_groups8, typesize * 8, 1
        )
        bits = np.unpackbits(arr, axis=2, bitorder="little")  # (G, typesize*8, 8)
        transposed = np.transpose(bits, (0, 2, 1))  # (G, 8, typesize*8)
        unpacked = np.packbits(transposed.reshape(n_groups8, 8, typesize, 8), axis=3, bitorder="little")
        chunks.append(np.ascontiguousarray(unpacked).tobytes())
    rem_offset = n_groups8 * 8 * typesize
    rem_elems = n_elems % 8
    if rem_elems > 0:
        rem_bytes = rem_elems * typesize
        chunks.append(_blosc_unshuffle(data[rem_offset : rem_offset + rem_bytes], typesize))
        rem_offset += rem_bytes
    if rem_offset < len(data):
        chunks.append(data[rem_offset:])
    return b"".join(chunks)


def _decode_blosc1_pure(raw: bytes) -> bytes:
    """Decode a Blosc1 compressed buffer using pure-Python framing + zlib/lz4/zstd."""
    if len(raw) < 16:
        raise ValueError(f"Blosc buffer truncated ({len(raw)} bytes < 16)")
    _version, _versionlz, flags, typesize, nbytes, blocksize, cbytes = struct.unpack_from("<4B3I", raw, 0)
    if typesize < 1:
        raise ValueError(f"Invalid Blosc typesize {typesize}")
    if len(raw) < cbytes or cbytes < 16:
        raise ValueError(f"Truncated Blosc buffer (got {len(raw)} bytes, header cbytes={cbytes})")
    if nbytes == 0:
        return b""
    if flags & 0x02:  # BLOSC_MEMCPYED
        if len(raw) < 16 + nbytes:
            raise ValueError("Truncated Blosc memcpy payload")
        return raw[16 : 16 + nbytes]

    compcode = (flags >> 5) & 0x07
    if blocksize == 0:
        blocksize = nbytes
    nblocks = (nbytes + blocksize - 1) // blocksize
    bstarts_end = 16 + 4 * nblocks
    if len(raw) < bstarts_end:
        raise ValueError("Truncated Blosc bstarts header")
    bstarts = struct.unpack_from(f"<{nblocks}i", raw, 16)
    dont_split = bool(flags & 0x10) or typesize == 1

    def _decomp_stream(comp_bytes: bytes, uncomp_len: int) -> bytes:
        if compcode == 3:  # zlib
            out = zlib.decompress(comp_bytes)
        elif compcode == 4:  # zstd
            out = _decompress_zstd(comp_bytes)
        elif compcode == 1:  # lz4
            out = _decompress_lz4_block(comp_bytes, uncomp_len)
        elif compcode == 0:
            raise _UnsupportedPureZarrCodec(
                "Blosc 'blosclz' payload requires `blosc`, `numcodecs`, or `imagecodecs` (pip install blosc)"
            )
        else:
            raise _UnsupportedPureZarrCodec(
                f"Blosc compressor code {compcode} requires `blosc`, `numcodecs`, or `imagecodecs`"
            )
        if len(out) != uncomp_len:
            raise ValueError(f"Blosc stream decoded to {len(out)} bytes, expected {uncomp_len}")
        return out

    out_blocks: list[bytes] = []
    for j in range(nblocks):
        b_uncomp = min(blocksize, nbytes - j * blocksize)
        pos = bstarts[j]
        if pos < bstarts_end or pos > cbytes:
            raise ValueError(f"Invalid Blosc block offset {pos}")
        if dont_split or (b_uncomp % typesize) != 0:
            nstreams = 1
            stream_lens = [b_uncomp]
        else:
            nstreams = typesize
            neblock = b_uncomp // typesize
            stream_lens = [neblock] * nstreams

        stream_parts: list[bytes] = []
        for s_len in stream_lens:
            if pos + 4 > cbytes:
                raise ValueError("Truncated Blosc stream length")
            (scbytes,) = struct.unpack_from("<i", raw, pos)
            pos += 4
            if scbytes == 0:
                stream_parts.append(b"\x00" * s_len)
            elif scbytes < 0 or scbytes == s_len:
                if pos + s_len > cbytes:
                    raise ValueError("Truncated Blosc raw stream")
                stream_parts.append(raw[pos : pos + s_len])
                pos += s_len
            else:
                if pos + scbytes > cbytes:
                    raise ValueError("Truncated Blosc compressed stream")
                stream_parts.append(_decomp_stream(raw[pos : pos + scbytes], s_len))
                pos += scbytes

        block_data = b"".join(stream_parts)
        if flags & 0x04:  # BLOSC_DOBITSHUFFLE
            block_data = _blosc_bitunshuffle(block_data, typesize)
        elif flags & 0x01:  # BLOSC_DOSHUFFLE
            block_data = _blosc_unshuffle(block_data, typesize)
        out_blocks.append(block_data)

    result = b"".join(out_blocks)
    if len(result) != nbytes:
        raise ValueError(f"Blosc buffer decoded to {len(result)} bytes, expected {nbytes}")
    return result


def _decompress_blosc(raw: bytes) -> bytes:
    blosc_mod = _try_import_optional("blosc")
    if blosc_mod is not None and hasattr(blosc_mod, "decompress"):
        return bytes(blosc_mod.decompress(raw))
    nc_blosc = _try_import_optional("numcodecs.blosc")
    if nc_blosc is not None and hasattr(nc_blosc, "decompress"):
        return bytes(nc_blosc.decompress(raw))
    ic = _try_import_optional("imagecodecs")
    if ic is not None and hasattr(ic, "blosc_decode"):
        return bytes(ic.blosc_decode(raw))
    blosc2_mod = _try_import_optional("blosc2")
    if blosc2_mod is not None and hasattr(blosc2_mod, "decompress"):
        return bytes(blosc2_mod.decompress(raw))
    return _decode_blosc1_pure(raw)


def _check_blosc_runtime(cname: str | None) -> None:
    if _has_blosc_runtime():
        return
    cname_norm = str(cname or "blosclz").strip().lower()
    if cname_norm == "zlib":
        return
    if cname_norm == "zstd" and _has_zstd_runtime():
        return
    if cname_norm in ("lz4", "lz4hc") and _has_lz4_runtime():
        return
    raise _UnsupportedPureZarrCodec(
        f"Zarr 'blosc' codec with cname={cname_norm!r} requires `blosc`, `numcodecs`, or `imagecodecs` "
        "(pip install numcodecs)"
    )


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
    order_any: Any = order
    return np.frombuffer(buf, dtype=dtype).reshape(shape, order=order_any)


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
    if codec_id == "lzma":
        import lzma

        if compressor.get("filters") or compressor.get("format") == lzma.FORMAT_RAW:
            raise _UnsupportedPureZarrCodec("Raw-format Zarr v2 lzma chunks are not decoded by the pure-Python reader")
    if codec_id == "zstd" and not _has_zstd_runtime():
        raise _UnsupportedPureZarrCodec(
            "Zarr v2 'zstd' compressor requires `zstandard`, `numcodecs`, or `imagecodecs` (pip install zstandard)"
        )
    if codec_id == "blosc":
        _check_blosc_runtime(compressor.get("cname"))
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
        import bz2

        return bz2.decompress(raw)
    if cid == "lzma":
        import lzma

        return lzma.decompress(raw)
    if cid == "crc32c":
        return _decode_crc32c(raw)
    if cid == "zstd":
        return _decompress_zstd(raw)
    if cid == "blosc":
        return _decompress_blosc(raw)
    raise ValueError(f"Unsupported pure-Python Zarr compression codec: {codec_id!r}")


def _read_pure_zarr_v2_array(arr_dir: pathlib.Path) -> np.ndarray:
    return _read_pure_zarr_v2_array_from_store(_LocalZarrStore(arr_dir), "")


def _read_pure_zarr_v2_array_from_store(store: _ZarrStore, prefix: str) -> np.ndarray:
    meta = store.read_json(_join_store_path(prefix, ".zarray"))
    if not isinstance(meta, dict):
        raise ValueError(f"{store.label}: Zarr v2 .zarray must be a JSON object, got {type(meta).__name__}")
    raw_shape = meta.get("shape")
    raw_chunks = meta.get("chunks")
    if not isinstance(raw_shape, list) or not isinstance(raw_chunks, list) or "dtype" not in meta:
        raise ValueError(f"{store.label}: Zarr v2 .zarray must declare list shape, list chunks, and dtype")
    try:
        shape = tuple(int(d) for d in raw_shape)
        chunk_shape = tuple(int(c) for c in raw_chunks)
        dtype = np.dtype(meta["dtype"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{store.label}: malformed Zarr v2 .zarray metadata: {exc}") from exc
    order = str(meta.get("order", "C"))
    sep = str(meta.get("dimension_separator", "."))
    fill_val = _decode_zarr_fill_value(meta.get("fill_value", 0), dtype)

    # Everything that can refuse the store is checked before `out` is allocated.
    if dtype.hasobject or dtype.fields is not None or dtype.kind == "V":
        raise _UnsupportedPureZarrCodec(f"Zarr v2 dtype {meta['dtype']!r} is not decoded by the pure-Python reader")
    if order not in ("C", "F"):
        raise ValueError(f"{store.label}: Zarr v2 order must be 'C' or 'F', got {order!r}")
    if len(chunk_shape) != len(shape) or any(c <= 0 for c in chunk_shape):
        raise ValueError(f"{store.label}: Zarr v2 chunks {chunk_shape} do not fit shape {shape}")
    codec_id = _preflight_v2_codecs(meta)

    out = np.full(shape, fill_val, dtype=dtype)
    if not shape:
        raw_bytes = store.read_bytes(_join_store_path(prefix, "0"))
        if raw_bytes is not None:
            buf = _decompress_bytes(raw_bytes, codec_id)
            return _zarr_chunk_array(buf, dtype, (), order=order, where="0").copy()
        return out

    counts = [max(1, math.ceil(s / c)) for s, c in zip(shape, chunk_shape, strict=False)]
    chunk_indices = list(itertools.product(*(range(n) for n in counts)))

    def _load_v2_chunk(idx: tuple[int, ...]) -> None:
        rel = sep.join(str(k) for k in idx)
        raw = store.read_bytes(_join_store_path(prefix, rel))
        if raw is None:
            return
        raw = _decompress_bytes(raw, codec_id)
        chunk_arr = _zarr_chunk_array(raw, dtype, chunk_shape, order=order, where=rel)
        slices = tuple(
            slice(k * c, min((k + 1) * c, s))
            for k, c, s in zip(idx, chunk_shape, shape, strict=False)
        )
        sub_slices = tuple(slice(0, sl.stop - sl.start) for sl in slices)
        out[slices] = chunk_arr[sub_slices]

    if len(chunk_indices) >= 8 and not store.is_remote:
        workers = min(8, os.cpu_count() or 1, len(chunk_indices))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_load_v2_chunk, idx) for idx in chunk_indices]
            for fut in futs:
                fut.result()
    else:
        for idx in chunk_indices:
            _load_v2_chunk(idx)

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


_DEFAULT_SHARD_INDEX_CODECS: list[dict[str, Any]] = [
    {"name": "bytes", "configuration": {"endian": "little"}},
    {"name": "crc32c"},
]


def _validate_v3_codec_chain(
    codecs: Any,
    ndim: int,
    *,
    chunk_shape: tuple[int, ...] | None = None,
) -> tuple[list[tuple[int, ...]], str, Mapping[str, Any], str | None, list[str]]:
    """Validate a Zarr v3 codec chain before any array allocation.

    Returns `(transposes, array_to_bytes_name, array_to_bytes_cfg, endian, compressors)`.
    """
    if not isinstance(codecs, list) or not codecs:
        raise ValueError(f"Zarr v3 codecs must be a non-empty list, got {codecs!r}")
    entries = [_v3_codec_entry(c) for c in codecs]
    for name, _ in entries:
        if name not in ("transpose", "bytes", "sharding_indexed") and name not in _PURE_ZARR_COMPRESSORS:
            raise _UnsupportedPureZarrCodec(f"Zarr v3 codec {name!r} is not decoded by the pure-Python reader")

    transposes: list[tuple[int, ...]] = []
    a2b_name: str | None = None
    a2b_cfg: Mapping[str, Any] = {}
    endian: str | None = None
    compressors: list[str] = []

    for name, cfg in entries:
        if name == "transpose":
            if a2b_name is not None:
                raise ValueError("Zarr v3 array->array codec 'transpose' must precede the array->bytes codec")
            transposes.append(_v3_transpose_order(cfg, ndim))
        elif name in ("bytes", "sharding_indexed"):
            if a2b_name is not None:
                raise ValueError("Zarr v3 codec chain declares more than one array->bytes codec")
            a2b_name = name
            a2b_cfg = cfg
            if name == "bytes":
                endian = str(cfg.get("endian", "little")).lower()
                if endian not in ("little", "big"):
                    raise ValueError(f"Zarr v3 bytes codec endian must be 'little' or 'big', got {endian!r}")
            else:
                raw_inner_shape = cfg.get("chunk_shape")
                if (
                    not isinstance(raw_inner_shape, (list, tuple))
                    or len(raw_inner_shape) != ndim
                    or any(isinstance(c, bool) or not isinstance(c, (int, np.integer)) or int(c) <= 0 for c in raw_inner_shape)
                ):
                    raise ValueError(
                        f"Zarr v3 sharding_indexed chunk_shape {raw_inner_shape!r} is invalid for {ndim} dimensions"
                    )
                inner_shape = tuple(int(c) for c in raw_inner_shape)
                if chunk_shape is not None:
                    encoded_shard = tuple(chunk_shape)
                    for perm in transposes:
                        encoded_shard = tuple(encoded_shard[ax] for ax in perm)
                    for s_dim, i_dim in zip(encoded_shard, inner_shape, strict=True):
                        if s_dim % i_dim != 0:
                            raise ValueError(
                                f"Zarr v3 sharding_indexed inner chunk_shape {inner_shape} does not evenly divide "
                                f"shard chunk shape {encoded_shard}"
                            )
                inner_codecs = cfg.get("codecs")
                _validate_v3_codec_chain(inner_codecs, ndim, chunk_shape=inner_shape)
                index_loc = str(cfg.get("index_location", "end")).lower()
                if index_loc not in ("start", "end"):
                    raise ValueError(f"Zarr v3 sharding_indexed index_location must be 'start' or 'end', got {index_loc!r}")
                index_codecs = cfg.get("index_codecs")
                if index_codecs is None:
                    index_codecs = _DEFAULT_SHARD_INDEX_CODECS
                idx_tr, idx_a2b, _, _, idx_comps = _validate_v3_codec_chain(index_codecs, ndim + 1)
                if idx_a2b != "bytes":
                    raise ValueError("Zarr v3 sharding_indexed index_codecs must use 'bytes'")
                if idx_tr:
                    raise ValueError("Zarr v3 sharding_indexed index_codecs does not support transpose")
                for icomp in idx_comps:
                    if icomp != "crc32c" and index_loc == "end":
                        raise ValueError(
                            f"Zarr v3 sharding_indexed index_codecs with variable-size {icomp!r} cannot use index_location='end'"
                        )
        else:
            if a2b_name is None:
                raise ValueError(f"Zarr v3 bytes->bytes codec {name!r} must follow the 'bytes' codec")
            if name == "lzma":
                import lzma

                if cfg.get("filters") or cfg.get("format") in ("raw", lzma.FORMAT_RAW):
                    raise _UnsupportedPureZarrCodec("Raw-format Zarr v3 lzma chunks are not decoded by the pure-Python reader")
            if name == "zstd" and not _has_zstd_runtime():
                raise _UnsupportedPureZarrCodec(
                    "Zarr v3 'zstd' codec requires `zstandard`, `numcodecs`, or `imagecodecs` (pip install zstandard)"
                )
            if name == "blosc":
                _check_blosc_runtime(cfg.get("cname"))
            compressors.append(name)

    if a2b_name is None:
        raise ValueError("Zarr v3 codec chain has no array->bytes codec")
    return transposes, a2b_name, a2b_cfg, endian, compressors


def _plan_v3_codecs(codecs: Any, ndim: int) -> tuple[list[tuple[int, ...]], str, list[str]]:
    """Validate a v3 codec chain before any chunk is read."""
    transposes, _a2b_name, _a2b_cfg, endian, compressors = _validate_v3_codec_chain(codecs, ndim)
    return transposes, (endian or "little"), compressors


def _decode_shard_index(
    raw_shard: bytes,
    grid_shape: tuple[int, ...],
    index_codecs: list[dict[str, Any]],
    index_location: str,
    *,
    where: str = "",
) -> tuple[np.ndarray, int]:
    index_shape = (*grid_shape, 2)
    _, _, _, _, idx_comps = _validate_v3_codec_chain(index_codecs, len(index_shape))
    fixed_len = math.prod(index_shape) * 8 + 4 * sum(1 for c in idx_comps if c == "crc32c")
    if index_location == "end":
        if len(raw_shard) < fixed_len:
            raise ValueError(f"Zarr v3 shard {where or '?'} truncated ({len(raw_shard)} < index size {fixed_len})")
        raw_index = raw_shard[len(raw_shard) - fixed_len :]
    else:
        if len(raw_shard) < fixed_len:
            raise ValueError(f"Zarr v3 shard {where or '?'} truncated ({len(raw_shard)} < index size {fixed_len})")
        raw_index = raw_shard[:fixed_len]
    idx_arr = _decode_v3_chunk(
        raw_index,
        index_codecs,
        index_shape,
        np.dtype(np.uint64),
        where=f"{where}:index",
    )
    return idx_arr, fixed_len


def _decode_v3_chunk(
    raw: bytes,
    codecs: list[dict[str, Any]],
    chunk_shape: tuple[int, ...],
    base_dtype: np.dtype,
    *,
    where: str = "",
    fill_value: Any = 0,
) -> np.ndarray:
    """Undo a v3 codec chain (including `sharding_indexed`, `crc32c`, `zstd`, `blosc`)."""
    transposes, a2b_name, a2b_cfg, endian, compressors = _validate_v3_codec_chain(
        codecs, len(chunk_shape), chunk_shape=chunk_shape
    )
    data = raw
    for name in reversed(compressors):
        data = _decompress_bytes(data, name)

    encoded_shape = tuple(chunk_shape)
    for perm in transposes:
        encoded_shape = tuple(encoded_shape[ax] for ax in perm)

    if a2b_name == "sharding_indexed":
        inner_shape = tuple(int(c) for c in a2b_cfg["chunk_shape"])
        inner_codecs = list(a2b_cfg["codecs"])
        index_codecs = list(a2b_cfg.get("index_codecs") or _DEFAULT_SHARD_INDEX_CODECS)
        index_location = str(a2b_cfg.get("index_location", "end")).lower()
        grid_shape = tuple(s // c for s, c in zip(encoded_shape, inner_shape, strict=True))
        idx_arr, _ = _decode_shard_index(data, grid_shape, index_codecs, index_location, where=where)

        native_dtype = base_dtype.newbyteorder("=")
        shard_arr = np.full(encoded_shape, fill_value, dtype=native_dtype)
        missing_sentinel = 0xFFFFFFFFFFFFFFFF
        shard_len = len(data)
        for inner_idx in itertools.product(*(range(g) for g in grid_shape)):
            off_key = (*inner_idx, 0)
            len_key = (*inner_idx, 1)
            offset = int(idx_arr[off_key])
            nbytes = int(idx_arr[len_key])
            if offset == missing_sentinel and nbytes == missing_sentinel:
                continue
            if offset < 0 or nbytes < 0 or offset + nbytes > shard_len:
                raise ValueError(
                    f"Zarr v3 shard {where or '?'} inner chunk {inner_idx} out of bounds "
                    f"(offset={offset}, nbytes={nbytes}, shard_len={shard_len})"
                )
            inner_raw = data[offset : offset + nbytes]
            inner_arr = _decode_v3_chunk(
                inner_raw,
                inner_codecs,
                inner_shape,
                base_dtype,
                where=f"{where}:{inner_idx}",
                fill_value=fill_value,
            )
            sl = tuple(
                slice(k * c, (k + 1) * c)
                for k, c in zip(inner_idx, inner_shape, strict=True)
            )
            shard_arr[sl] = inner_arr
        arr = shard_arr
    else:
        array_dtype = base_dtype
        if array_dtype.itemsize > 1:
            array_dtype = array_dtype.newbyteorder("<" if endian == "little" else ">")
        arr = _zarr_chunk_array(data, array_dtype, encoded_shape, where=where)

    for perm in reversed(transposes):
        arr = np.transpose(arr, tuple(int(a) for a in np.argsort(perm)))
    return arr


def _read_pure_zarr_v3_array(arr_dir: pathlib.Path) -> np.ndarray:
    return _read_pure_zarr_v3_array_from_store(_LocalZarrStore(arr_dir), "")


def _read_pure_zarr_v3_array_from_store(store: _ZarrStore, prefix: str) -> np.ndarray:
    meta = store.read_json(_join_store_path(prefix, "zarr.json"))
    if not isinstance(meta, dict):
        raise ValueError(f"{store.label}: Zarr v3 zarr.json must be a JSON object, got {type(meta).__name__}")
    if meta.get("node_type") != "array":
        raise ValueError(f"{store.label}: expected Zarr v3 array node, got {meta.get('node_type')!r}")
    raw_shape = meta.get("shape")
    if not isinstance(raw_shape, list) or "data_type" not in meta:
        raise ValueError(f"{store.label}: Zarr v3 array zarr.json must declare list shape and data_type")
    try:
        shape = tuple(int(d) for d in raw_shape)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{store.label}: malformed Zarr v3 shape {raw_shape!r}") from exc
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
            f"{store.label}: Zarr v3 chunk_grid must be a JSON object, got {type(raw_grid).__name__}"
        )
    if str(grid.get("name", "regular")).lower() != "regular":
        raise _UnsupportedPureZarrCodec(f"Zarr v3 chunk grid {grid.get('name')!r} is not read by the pure-Python reader")
    if meta.get("storage_transformers"):
        raise _UnsupportedPureZarrCodec("Zarr v3 storage transformers are not applied by the pure-Python reader")
    grid_cfg = grid.get("configuration")
    if not isinstance(grid_cfg, dict):
        raise ValueError(f"{store.label}: Zarr v3 chunk_grid.configuration must be a JSON object")
    raw_chunk_shape = grid_cfg.get("chunk_shape")
    if not isinstance(raw_chunk_shape, list) or any(isinstance(c, bool) for c in raw_chunk_shape):
        raise ValueError(f"{store.label}: Zarr v3 chunk_grid.configuration.chunk_shape must be a JSON array")
    try:
        chunk_shape = tuple(int(c) for c in raw_chunk_shape)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{store.label}: malformed Zarr v3 chunk_shape {raw_chunk_shape!r}") from exc
    if len(chunk_shape) != len(shape) or any(c <= 0 for c in chunk_shape):
        raise ValueError(f"{store.label}: Zarr v3 chunk shape {chunk_shape} does not fit shape {shape}")
    raw_encoding = meta.get("chunk_key_encoding")
    if raw_encoding is None:
        encoding: dict[str, Any] = {"name": "default", "configuration": {"separator": "/"}}
    elif isinstance(raw_encoding, dict):
        encoding = raw_encoding
    else:
        raise ValueError(
            f"{store.label}: Zarr v3 chunk_key_encoding must be a JSON object, got {type(raw_encoding).__name__}"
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
            f"{store.label}: Zarr v3 chunk_key_encoding.configuration must be a JSON object, "
            f"got {type(raw_enc_cfg).__name__}"
        )
    sep = str(enc_cfg.get("separator", "/" if enc_name == "default" else "."))
    fill_val = _decode_zarr_fill_value(meta.get("fill_value", 0), dtype)
    codecs = meta.get("codecs") or [{"name": "bytes", "configuration": {"endian": "little"}}]
    _validate_v3_codec_chain(codecs, len(shape), chunk_shape=chunk_shape)  # refuse before `out` is allocated

    native_dtype = dtype.newbyteorder("=")
    out = np.full(shape, fill_val, dtype=native_dtype)

    if not shape:
        rel = "c" if enc_name == "default" else "0"
        raw_chunk = store.read_bytes(_join_store_path(prefix, rel))
        if raw_chunk is not None:
            arr = _decode_v3_chunk(raw_chunk, codecs, (), dtype, where=rel, fill_value=fill_val)
            return np.asarray(arr, dtype=native_dtype).copy()
        return out

    counts = [max(1, math.ceil(s / c)) for s, c in zip(shape, chunk_shape, strict=False)]
    chunk_indices = list(itertools.product(*(range(n) for n in counts)))

    def _load_v3_chunk(idx: tuple[int, ...]) -> None:
        if enc_name == "default":
            parts = ["c"] + [str(k) for k in idx]
            rel = sep.join(parts)
        else:
            rel = sep.join(str(k) for k in idx)
        raw_chunk = store.read_bytes(_join_store_path(prefix, rel))
        if raw_chunk is None:
            return
        chunk_arr = _decode_v3_chunk(
            raw_chunk, codecs, chunk_shape, dtype, where=rel, fill_value=fill_val
        )
        slices = tuple(
            slice(k * c, min((k + 1) * c, s))
            for k, c, s in zip(idx, chunk_shape, shape, strict=False)
        )
        sub_slices = tuple(slice(0, sl.stop - sl.start) for sl in slices)
        out[slices] = chunk_arr[sub_slices]

    if len(chunk_indices) >= 8 and not store.is_remote:
        workers = min(8, os.cpu_count() or 1, len(chunk_indices))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_load_v3_chunk, idx) for idx in chunk_indices]
            for fut in futs:
                fut.result()
    else:
        for idx in chunk_indices:
            _load_v3_chunk(idx)

    return np.ascontiguousarray(out, dtype=native_dtype)


def _join_store_path(prefix: str, rel: str) -> str:
    p = prefix.strip("/")
    r = rel.strip("/")
    if not p:
        return r
    if not r:
        return p
    return f"{p}/{r}"


class _ZarrStore:
    """Minimal read-only Zarr store interface shared by local directories and HTTP URLs."""

    label: str
    root_path: pathlib.Path | None
    is_remote: bool

    def read_bytes(self, rel_path: str) -> bytes | None:
        raise NotImplementedError

    def read_json(self, rel_path: str) -> Any | None:
        raw = self.read_bytes(rel_path)
        if raw is None:
            return None
        return json.loads(raw.decode("utf-8"))

    def list_level_prefixes(self, prefix: str, zarr_format: int) -> list[str]:
        return []


_HTTP_ZARR_MAX_BYTES = 256 * 1024 * 1024  # 256 MiB per remote Zarr object/chunk
_HTTP_ZARR_MAX_REDIRECTS = 5


def _validate_zarr_rel_path(rel_path: str) -> list[str]:
    """Validate a Zarr store relative path and reject traversal (`..`), backslashes, or control chars."""
    if not isinstance(rel_path, str):
        raise ValueError(f"Zarr relative path must be a str, got {type(rel_path).__name__}")
    if any(ch in rel_path for ch in ("\x00", "\r", "\n", "\\")):
        raise ValueError(f"Invalid control character or backslash in Zarr path: {rel_path!r}")
    trimmed = rel_path.lstrip("/")
    if not trimmed:
        return []
    parts: list[str] = []
    for raw_seg in trimmed.split("/"):
        if not raw_seg or raw_seg == ".":
            continue
        decoded = urllib.parse.unquote(raw_seg)
        if (
            raw_seg == ".."
            or decoded == ".."
            or "/" in decoded
            or "\\" in decoded
            or any(ch in decoded for ch in ("\x00", "\r", "\n"))
        ):
            raise ValueError(f"Path traversal ('..') is not allowed in Zarr store path: {rel_path!r}")
        parts.append(raw_seg)
    return parts


class _SafeHttpRedirectHandler(urllib.request.HTTPRedirectHandler):
    """HTTP redirect handler enforcing http/https-only schemes and a bounded redirect count."""

    def __init__(self, *, max_redirects: int = _HTTP_ZARR_MAX_REDIRECTS) -> None:
        super().__init__()
        self._max_redirects = max(0, int(max_redirects))
        self_any: Any = self
        self_any.max_redirections = self._max_redirects

    def http_error_302(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
    ) -> Any:
        location = headers.get("location") or headers.get("uri")
        if location is not None:
            if any(ch in location for ch in ("\x00", "\r", "\n")):
                raise ValueError(f"Unsafe redirect target URL: {location!r}")
            loc_parts = urllib.parse.urlparse(location)
            if loc_parts.scheme and loc_parts.scheme.lower() not in ("http", "https"):
                raise ValueError(
                    f"Disallowed redirect target scheme {loc_parts.scheme!r}; "
                    "only 'http' and 'https' are permitted"
                )
        return super().http_error_302(req, fp, code, msg, headers)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        if any(ch in newurl for ch in ("\x00", "\r", "\n")):
            raise ValueError(f"Unsafe redirect target URL: {newurl!r}")
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError(
                f"Disallowed redirect target scheme {parsed.scheme!r}; only 'http' and 'https' are permitted"
            )
        count = int(getattr(req, "_fijera_redirect_count", 0)) + 1
        if count > self._max_redirects:
            raise urllib.error.HTTPError(
                newurl,
                code,
                f"Exceeded maximum HTTP redirect limit ({self._max_redirects})",
                headers,
                fp,
            )
        next_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if next_req is not None:
            next_req._fijera_redirect_count = count  # type: ignore[attr-defined]
        return next_req


class _LocalZarrStore(_ZarrStore):
    def __init__(self, root: pathlib.Path) -> None:
        self._root = pathlib.Path(root)
        self.root_path = self._root
        self._resolved_root = self._root.resolve()
        self._verified_dirs: frozenset[pathlib.Path] = frozenset({self._root})
        self._dir_lock = threading.Lock()
        self.label = str(self._root)
        self.is_remote = False

    def _verify_dir(self, directory: pathlib.Path, rel_path: str) -> None:
        verified = self._verified_dirs
        if directory in verified:
            return
        # Check ancestors from root downward once per unique directory to block
        # symlink/junction traversal without calling `Path.resolve()` on every chunk file.
        ancestors: list[pathlib.Path] = []
        cur = directory
        while cur not in verified:
            ancestors.append(cur)
            parent = cur.parent
            if parent == cur:
                break
            cur = parent
        for anc in reversed(ancestors):
            if os.path.islink(anc):
                if not anc.resolve().is_relative_to(self._resolved_root):
                    raise ValueError(f"Path traversal escapes Zarr store root: {rel_path!r}")
        if not directory.resolve().is_relative_to(self._resolved_root):
            raise ValueError(f"Path traversal escapes Zarr store root: {rel_path!r}")
        with self._dir_lock:
            self._verified_dirs = self._verified_dirs.union(ancestors)

    def _resolve(self, rel_path: str) -> pathlib.Path:
        parts = _validate_zarr_rel_path(rel_path)
        if not parts:
            return self._root
        target = self._root.joinpath(*parts)
        parent = target.parent
        if parent not in self._verified_dirs:
            self._verify_dir(parent, rel_path)
        if os.path.islink(target):
            if not target.resolve().is_relative_to(self._resolved_root):
                raise ValueError(f"Path traversal escapes Zarr store root: {rel_path!r}")
        return target

    def read_bytes(self, rel_path: str) -> bytes | None:
        target = self._resolve(rel_path)
        try:
            with open(target, "rb") as fh:
                return fh.read()
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            return None
        except PermissionError:
            if target.is_dir():
                return None
            raise

    def list_level_prefixes(self, prefix: str, zarr_format: int) -> list[str]:
        base = self._resolve(prefix)
        if not base.is_dir():
            return []
        self._verify_dir(base, prefix)
        return [
            _join_store_path(prefix, child.name)
            for child in _discover_zarr_level_dirs(base, zarr_format)
        ]


class _HttpZarrStore(_ZarrStore):
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 30.0,
        max_bytes: int = _HTTP_ZARR_MAX_BYTES,
        max_redirects: int = _HTTP_ZARR_MAX_REDIRECTS,
    ) -> None:
        raw_base: Any = base_url
        if not isinstance(raw_base, str) or any(ch in raw_base for ch in ("\x00", "\r", "\n")):
            raise ValueError(f"Invalid HTTP Zarr base URL: {base_url!r}")
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError(
                f"Unsupported Zarr URL scheme {parsed.scheme!r}; only 'http' and 'https' are allowed"
            )
        self.base_url = base_url.rstrip("/")
        self._parsed_base = urllib.parse.urlparse(self.base_url)
        self.label = base_url
        self.root_path = None
        self.is_remote = True
        self._timeout = float(timeout)
        self._max_bytes = max(1, int(max_bytes))
        self._max_redirects = max(0, int(max_redirects))
        opener_dir = urllib.request.OpenerDirector()
        opener_dir.add_handler(urllib.request.HTTPHandler())
        opener_dir.add_handler(urllib.request.HTTPSHandler())
        opener_dir.add_handler(_SafeHttpRedirectHandler(max_redirects=self._max_redirects))
        opener_dir.add_handler(urllib.request.HTTPErrorProcessor())
        opener_dir.add_handler(urllib.request.HTTPDefaultErrorHandler())
        self._opener = opener_dir

    def _url_for(self, rel_path: str) -> str:
        if "?" in rel_path or "#" in rel_path:
            raise ValueError(f"Query or fragment characters are not allowed in Zarr store path: {rel_path!r}")
        parts = _validate_zarr_rel_path(rel_path)
        if not parts:
            return self.base_url
        rel = "/".join(parts)
        joined_path = f"{self._parsed_base.path.rstrip('/')}/{rel}"
        url = urllib.parse.urlunparse(self._parsed_base._replace(path=joined_path))
        reparsed = urllib.parse.urlparse(url)
        if reparsed.scheme.lower() not in ("http", "https") or reparsed.netloc != self._parsed_base.netloc:
            raise ValueError(f"Resolved Zarr URL escaped base origin: {url!r}")
        return url

    def read_bytes(self, rel_path: str) -> bytes | None:
        url = self._url_for(rel_path)
        # URL scheme is validated as http/https in __init__ and _url_for, and self._opener
        # omits FileHandler/FTPHandler while enforcing redirect count & scheme checks.
        req = urllib.request.Request(url, method="GET")  # noqa: S310
        try:
            with self._opener.open(req, timeout=self._timeout) as resp:
                content_len = resp.headers.get("Content-Length") if resp.headers is not None else None
                if content_len is not None:
                    try:
                        declared = int(content_len)
                    except ValueError:
                        declared = -1
                    if declared > self._max_bytes:
                        raise ValueError(
                            f"Remote Zarr object {rel_path!r} Content-Length ({declared} bytes) "
                            f"exceeds {self._max_bytes}-byte limit"
                        )
                data = resp.read(self._max_bytes + 1)
                if len(data) > self._max_bytes:
                    raise ValueError(
                        f"Remote Zarr object {rel_path!r} response exceeds {self._max_bytes}-byte limit"
                    )
                return bytes(data)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise

    def list_level_prefixes(self, prefix: str, zarr_format: int) -> list[str]:
        marker = ".zarray" if zarr_format == 2 else "zarr.json"
        found: list[str] = []
        for idx in range(16):
            cand = _join_store_path(prefix, str(idx))
            doc = self.read_json(_join_store_path(cand, marker))
            if doc is None:
                if idx > 0:
                    break
                continue
            if zarr_format == 3 and isinstance(doc, dict) and doc.get("node_type") != "array":
                continue
            found.append(cand)
        return found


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

    active_channels = composite_image.get_active_channels(imp)
    for c in range(min(len(ch_entries), len(active_channels))):
        active = ch_entries[c].get("active")
        if active is not None:
            active_channels[c] = bool(active)

    return imp


def _zarr_store_name(path_or_url: pathlib.Path | str) -> str:
    if isinstance(path_or_url, pathlib.Path):
        return path_or_url.name
    parsed = urllib.parse.urlparse(str(path_or_url))
    tail = parsed.path.rstrip("/").rsplit("/", 1)[-1]
    return tail or str(path_or_url)


def _apply_ngff_metadata(imp: ImagePlus, meta: _NgffMeta) -> None:
    """Use the same axis units, pixel origins and channel names for eager and lazy images."""
    cal = imp.get_local_calibration()
    if meta.pixel_sizes is not None:
        px, py, pz = meta.pixel_sizes
        cal.pixel_width = px or 1.0
        cal.pixel_height = py or cal.pixel_width
        cal.pixel_depth = pz or 1.0
        cal.set_unit(_normalize_unit(meta.unit or "µm"))
    if meta.axis_units is not None:
        y_unit, z_unit = (_normalize_unit(u) for u in meta.axis_units[1:])
        if y_unit != cal.unit:
            cal.set_y_unit(y_unit)
        if z_unit != cal.unit:
            cal.set_z_unit(z_unit)
    cal.x_origin = -meta.translation.get("X", 0.0) / cal.pixel_width
    cal.y_origin = -meta.translation.get("Y", 0.0) / cal.pixel_height
    cal.z_origin = -meta.translation.get("Z", 0.0) / cal.pixel_depth
    if meta.time_increment is not None:
        cal.frame_interval = meta.time_increment
        if meta.time_unit:
            cal.set_time_unit(meta.time_unit)
    if meta.channel_names:
        _apply_channel_names(imp, meta.channel_names)


def _zarr_image_plus(
    path: pathlib.Path | str,
    arr: Any,
    meta: _NgffMeta,
    omero_meta: dict[str, Any] | None = None,
) -> ImagePlus:
    """Build the ImagePlus for an opened Zarr array with its NGFF calibration, per axis."""
    is_remote = isinstance(path, str) and _is_remote_url(path)
    title = _zarr_store_name(path)
    imp = array_to_image_plus(
        title,
        arr,
        path=None if is_remote else pathlib.Path(path),
        axes=meta.axes,
    )
    if is_remote:
        imp.file_info = FileInfo(
            directory=str(path),
            file_name=title,
            file_format=opener.FORMAT_UNKNOWN,
        )
    _apply_ngff_metadata(imp, meta)
    return _apply_omero_display(imp, omero_meta)


def _open_pure_zarr_from_store(
    store: _ZarrStore,
    store_name: str,
    path_ref: pathlib.Path | str,
    level_int: int,
    *,
    prefix: str = "",
) -> ImagePlus | None:
    """Open a Zarr v2/v3 group or array from `_ZarrStore`, or return None if unreadable."""
    zarr_json = store.read_json(_join_store_path(prefix, "zarr.json"))
    if zarr_json is not None:
        if not isinstance(zarr_json, dict):
            raise ValueError(
                f"{store_name}: Zarr v3 zarr.json must be a JSON object, got {type(zarr_json).__name__}"
            )
        raw_attrs = zarr_json.get("attributes")
        if raw_attrs is None:
            attrs: dict[str, Any] = {}
        elif isinstance(raw_attrs, dict):
            attrs = raw_attrs
        else:
            raise ValueError(
                f"{store_name}: Zarr v3 attributes must be a JSON object, got {type(raw_attrs).__name__}"
            )
        omero_meta = _extract_ngff_omero_metadata(attrs)
        if zarr_json.get("node_type") == "array":
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {store_name}")
            meta = _ngff_image_metadata(attrs, level=0)
            arr = _read_pure_zarr_v3_array_from_store(store, prefix)
            return _zarr_image_plus(path_ref, arr, meta, omero_meta=omero_meta)

        meta = _ngff_image_metadata(attrs, level=level_int)
        ds_path = meta.path
        if ds_path is not None:
            safe_ds = _validate_ngff_dataset_path(ds_path, store.root_path)
            arr_prefix = _join_store_path(prefix, safe_ds)
        else:
            children = store.list_level_prefixes(prefix, 3)
            if not children:
                raise ValueError(f"{store_name}: Zarr v3 group contains no arrays")
            if level_int >= len(children):
                raise ValueError(
                    f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(children) - 1})"
                )
            arr_prefix = children[level_int]
        arr = _read_pure_zarr_v3_array_from_store(store, arr_prefix)
        return _zarr_image_plus(path_ref, arr, meta, omero_meta=omero_meta)

    zgroup_doc = store.read_json(_join_store_path(prefix, ".zgroup"))
    zarray_doc = store.read_json(_join_store_path(prefix, ".zarray"))
    if zgroup_doc is not None or zarray_doc is not None:
        raw_attrs_v2 = store.read_json(_join_store_path(prefix, ".zattrs"))
        attrs = raw_attrs_v2 if raw_attrs_v2 is not None else {}
        if not isinstance(attrs, dict):
            raise ValueError(
                f"{store_name}: Zarr v2 .zattrs must be a JSON object, got {type(attrs).__name__}"
            )
        omero_meta = _extract_ngff_omero_metadata(attrs)
        if zarray_doc is not None:
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {store_name}")
            meta = _ngff_image_metadata(attrs, level=0)
            arr = _read_pure_zarr_v2_array_from_store(store, prefix)
            return _zarr_image_plus(path_ref, arr, meta, omero_meta=omero_meta)

        meta = _ngff_image_metadata(attrs, level=level_int)
        ds_path = meta.path
        if ds_path is not None:
            safe_ds = _validate_ngff_dataset_path(ds_path, store.root_path)
            ds_prefix = _join_store_path(prefix, safe_ds)
            if store.read_json(_join_store_path(ds_prefix, ".zarray")) is not None:
                arr = _read_pure_zarr_v2_array_from_store(store, ds_prefix)
                return _zarr_image_plus(path_ref, arr, meta, omero_meta=omero_meta)
        if ds_path is None:
            children = store.list_level_prefixes(prefix, 2)
            if children:
                if level_int >= len(children):
                    raise ValueError(
                        f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(children) - 1})"
                    )
                arr = _read_pure_zarr_v2_array_from_store(store, children[level_int])
                return _zarr_image_plus(path_ref, arr, meta, omero_meta=omero_meta)
    return None


def _open_pure_zarr(path: pathlib.Path, level_int: int) -> ImagePlus | None:
    """Open a local Zarr v2/v3 store without the `zarr` package, or None if not found."""
    if not path.is_dir():
        return None
    return _open_pure_zarr_from_store(_LocalZarrStore(path), path.name, path, level_int)


def _extract_zarr_group_attrs_from_store(store: _ZarrStore, prefix: str = "") -> tuple[int | None, dict[str, Any]]:
    zarr_json = store.read_json(_join_store_path(prefix, "zarr.json"))
    if isinstance(zarr_json, dict):
        attrs = zarr_json.get("attributes")
        return 3, dict(attrs) if isinstance(attrs, dict) else {}
    zgroup = store.read_json(_join_store_path(prefix, ".zgroup"))
    zarray = store.read_json(_join_store_path(prefix, ".zarray"))
    if zgroup is not None or zarray is not None:
        zattrs = store.read_json(_join_store_path(prefix, ".zattrs"))
        return 2, dict(zattrs) if isinstance(zattrs, dict) else {}
    return None, {}


def _extract_plate_dict(attrs: Mapping[str, Any]) -> Mapping[str, Any] | None:
    plate = attrs.get("plate")
    if isinstance(plate, Mapping):
        return plate
    ome = attrs.get("ome")
    if isinstance(ome, Mapping) and isinstance(ome.get("plate"), Mapping):
        return ome["plate"]
    return None


def _extract_well_dict(attrs: Mapping[str, Any]) -> Mapping[str, Any] | None:
    well = attrs.get("well")
    if isinstance(well, Mapping):
        return well
    ome = attrs.get("ome")
    if isinstance(ome, Mapping) and isinstance(ome.get("well"), Mapping):
        return ome["well"]
    return None


def _open_external_zarr_root(path_or_url: str | pathlib.Path) -> Any:
    try:
        zarr = importlib.import_module("zarr")
    except ImportError as exc:
        raise _missing_format_error(".ome.zarr / .zarr", "zarr", "zarr") from exc

    raw = str(path_or_url)
    if _is_remote_url(raw):
        try:
            fsspec = importlib.import_module("fsspec")
        except ImportError as exc:
            raise ImportError(
                f"Opening remote Zarr URL {raw!r} requires `fsspec` (and `s3fs`/`gcsfs` for cloud buckets). "
                'Install with `pip install "fijera[formats]" fsspec`.'
            ) from exc
        if hasattr(zarr, "storage") and hasattr(zarr.storage, "FsspecStore"):
            try:
                store = zarr.storage.FsspecStore.from_url(raw)
                return zarr.open_group(store=store, mode="r")
            except Exception:
                pass
        mapper = fsspec.get_mapper(raw)
        return zarr.open(mapper, mode="r")
    return zarr.open(raw, mode="r")


def _open_zarr_subpath(
    path_or_url: str | os.PathLike[str],
    subpath: str,
    level_int: int,
) -> ImagePlus:
    """Open a sub-group (such as an HCS plate field `<row>/<col>/<field>`) at `level_int`."""
    raw_str = os.fspath(path_or_url)
    is_remote = _is_remote_url(raw_str)
    parsed = urllib.parse.urlparse(raw_str) if is_remote else None
    scheme = parsed.scheme.lower() if parsed is not None else ""

    if not is_remote:
        base_path = pathlib.Path(raw_str)
        safe_sub = _validate_ngff_dataset_path(subpath, base_path)
        target = base_path.joinpath(*safe_sub.split("/"))
        return open_zarr(target, level=level_int)

    safe_sub = _validate_ngff_dataset_path(subpath, None)
    if scheme in ("http", "https"):
        store = _HttpZarrStore(raw_str)
        name = f"{_zarr_store_name(raw_str)}/{safe_sub}"
        unsupported: _UnsupportedPureZarrCodec | None = None
        try:
            imp = _open_pure_zarr_from_store(
                store, name, f"{raw_str.rstrip('/')}/{safe_sub}", level_int, prefix=safe_sub
            )
        except _UnsupportedPureZarrCodec as exc:
            unsupported = exc
        else:
            if imp is not None:
                return imp
        if unsupported is not None:
            try:
                root = _open_external_zarr_root(raw_str)
            except ImportError:
                raise _UnsupportedPureZarrCodec(
                    f"{name}: {unsupported}. Install the `zarr` package (pip install zarr) to open it."
                ) from unsupported
        else:
            root = _open_external_zarr_root(raw_str)
        grp = root[safe_sub]
    else:
        root = _open_external_zarr_root(raw_str)
        grp = root[safe_sub]

    attrs = dict(getattr(grp, "attrs", {}) or {})
    meta = _ngff_image_metadata(attrs, level=level_int)
    omero_meta = _extract_ngff_omero_metadata(attrs)
    ds_path = meta.path
    if ds_path is not None:
        safe_ds = _validate_ngff_dataset_path(ds_path, None)
        arr = np.asarray(grp[safe_ds])
    else:
        arr = np.asarray(grp[str(level_int)])
    return _zarr_image_plus(f"{raw_str.rstrip('/')}/{safe_sub}", arr, meta, omero_meta=omero_meta)


def _zarr_plate_entries(
    path_or_url: str | os.PathLike[str],
) -> list[dict[str, Any]]:
    """Return ordered HCS plate field entries `[{"row", "column", "well_path", "field", "field_path", "rel_path"}, ...]`."""
    raw_str = os.fspath(path_or_url)
    is_remote = _is_remote_url(raw_str)
    parsed = urllib.parse.urlparse(raw_str) if is_remote else None
    scheme = parsed.scheme.lower() if parsed is not None else ""

    store: _ZarrStore | None = None
    ext_root: Any = None
    if not is_remote:
        p = pathlib.Path(raw_str)
        if p.is_dir():
            store = _LocalZarrStore(p)
    elif scheme in ("http", "https"):
        store = _HttpZarrStore(raw_str)

    if store is not None:
        _, attrs = _extract_zarr_group_attrs_from_store(store, "")
        plate = _extract_plate_dict(attrs)
        if plate is None:
            return []
        rows_list = plate.get("rows") or []
        cols_list = plate.get("columns") or []
        wells_list = plate.get("wells") or []
        entries: list[dict[str, Any]] = []
        for w_entry in wells_list:
            if not isinstance(w_entry, Mapping):
                continue
            well_path = _validate_ngff_dataset_path(w_entry.get("path", ""), store.root_path)
            r_idx = w_entry.get("rowIndex")
            c_idx = w_entry.get("columnIndex")
            r_name = (
                str(rows_list[r_idx]["name"])
                if isinstance(r_idx, int) and 0 <= r_idx < len(rows_list) and isinstance(rows_list[r_idx], Mapping)
                else well_path.split("/")[0]
            )
            c_name = (
                str(cols_list[c_idx]["name"])
                if isinstance(c_idx, int) and 0 <= c_idx < len(cols_list) and isinstance(cols_list[c_idx], Mapping)
                else (well_path.split("/")[1] if "/" in well_path else "1")
            )
            _, w_attrs = _extract_zarr_group_attrs_from_store(store, well_path)
            well_meta = _extract_well_dict(w_attrs)
            images = well_meta.get("images") if isinstance(well_meta, Mapping) else None
            if not isinstance(images, list) or not images:
                images = [{"path": "0"}]
            for f_idx, img_entry in enumerate(images):
                if not isinstance(img_entry, Mapping):
                    continue
                f_path = _validate_ngff_dataset_path(
                    str(img_entry.get("path", f_idx)),
                    store.root_path.joinpath(*well_path.split("/")) if store.root_path else None,
                )
                entries.append(
                    {
                        "row": r_name,
                        "column": c_name,
                        "well_path": well_path,
                        "field_index": f_idx,
                        "field_path": f_path,
                        "rel_path": f"{well_path}/{f_path}",
                    }
                )
        return entries

    ext_root = _open_external_zarr_root(raw_str)
    attrs = dict(getattr(ext_root, "attrs", {}) or {})
    plate = _extract_plate_dict(attrs)
    if plate is None:
        return []
    rows_list = plate.get("rows") or []
    cols_list = plate.get("columns") or []
    entries = []
    for w_entry in plate.get("wells") or []:
        if not isinstance(w_entry, Mapping):
            continue
        well_path = _validate_ngff_dataset_path(w_entry.get("path", ""), None)
        r_idx = w_entry.get("rowIndex")
        c_idx = w_entry.get("columnIndex")
        r_name = (
            str(rows_list[r_idx]["name"])
            if isinstance(r_idx, int) and 0 <= r_idx < len(rows_list) and isinstance(rows_list[r_idx], Mapping)
            else well_path.split("/")[0]
        )
        c_name = (
            str(cols_list[c_idx]["name"])
            if isinstance(c_idx, int) and 0 <= c_idx < len(cols_list) and isinstance(cols_list[c_idx], Mapping)
            else (well_path.split("/")[1] if "/" in well_path else "1")
        )
        well_grp = ext_root[well_path]
        w_attrs = dict(getattr(well_grp, "attrs", {}) or {})
        well_meta = _extract_well_dict(w_attrs)
        images = well_meta.get("images") if isinstance(well_meta, Mapping) else None
        if not isinstance(images, list) or not images:
            images = [{"path": "0"}]
        for f_idx, img_entry in enumerate(images):
            if not isinstance(img_entry, Mapping):
                continue
            f_path = _validate_ngff_dataset_path(str(img_entry.get("path", f_idx)), None)
            entries.append(
                {
                    "row": r_name,
                    "column": c_name,
                    "well_path": well_path,
                    "field_index": f_idx,
                    "field_path": f_path,
                    "rel_path": f"{well_path}/{f_path}",
                }
            )
    return entries


def open_ome_zarr_plate(
    path: str | os.PathLike[str],
    *,
    row: str | None = None,
    column: str | None = None,
    field: int | str = 0,
    level: int = 0,
) -> dict[str, ImagePlus] | ImagePlus:
    """Open an OME-NGFF v0.4 or v0.5 HCS plate store (all wells/fields or a single `(row, column, field)`)."""
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")
    if (row is None) != (column is None):
        raise ValueError("Pass both `row` and `column`, or neither to load all wells.")

    entries = _zarr_plate_entries(path)
    if not entries:
        raise ValueError(f"{path}: not an OME-NGFF HCS plate (missing 'plate' metadata)")

    if row is not None and column is not None:
        r_str = str(row)
        c_str = str(column)
        well_entries = [
            e
            for e in entries
            if (e["row"] == r_str and e["column"] == c_str) or e["well_path"] == f"{r_str}/{c_str}"
        ]
        if not well_entries:
            raise ValueError(f"Well {r_str}/{c_str} not found in OME-Zarr plate {path}")
        if isinstance(field, bool):
            raise ValueError(f"field must be an integer index or field path string, got {field!r}")
        chosen: dict[str, Any] | None = None
        if isinstance(field, (int, np.integer)):
            f_idx = int(field)
            if f_idx < 0 or f_idx >= len(well_entries):
                raise ValueError(
                    f"Field index {f_idx} out of range for well {r_str}/{c_str} (0..{len(well_entries) - 1})"
                )
            chosen = well_entries[f_idx]
        else:
            f_str = str(field)
            for e in well_entries:
                if e["field_path"] == f_str:
                    chosen = e
                    break
            if chosen is None:
                raise ValueError(f"Field {f_str!r} not found in well {r_str}/{c_str}")
        imp = _open_zarr_subpath(path, chosen["rel_path"], level_int)
        imp.set_prop("OME.PlateWell", chosen["rel_path"])
        return imp

    out: dict[str, ImagePlus] = {}
    for e in entries:
        imp = _open_zarr_subpath(path, e["rel_path"], level_int)
        imp.set_prop("OME.PlateWell", e["rel_path"])
        out[e["rel_path"]] = imp
    return out


def open_zarr(
    path: str | os.PathLike[str],
    level: int = 0,
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open an OME-NGFF v0.4 / v0.5 `.ome.zarr` / `.zarr` store cleanly (local or remote URL).

    The pure-Python reader goes first (for local directories and `http://`/`https://`
    URLs). A store it cannot decode (or `s3://`/`gs://` URLs) goes to the `zarr` package
    when installed; otherwise `_UnsupportedPureZarrCodec` or `ImportError` is raised with
    an install hint.
    """
    selected = _resolve_scene_arg(scene, position)
    if isinstance(level, (bool, np.bool_)) or not isinstance(level, (int, np.integer)):
        raise ValueError(f"level must be >= 0; got {level!r}")
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")

    raw_str = os.fspath(path)
    is_remote = _is_remote_url(raw_str)
    parsed = urllib.parse.urlparse(raw_str) if is_remote else None
    scheme = parsed.scheme.lower() if parsed is not None else ""

    if selected is not None:
        plate_entries = _zarr_plate_entries(path)
        if plate_entries:
            scenes = [
                {
                    "index": idx,
                    "id": e["rel_path"],
                    "name": e["rel_path"],
                }
                for idx, e in enumerate(plate_entries)
            ]
            idx = _select_scene_index(scenes, selected)
            imp = _open_zarr_subpath(path, plate_entries[idx]["rel_path"], level_int)
            imp.set_prop("OME.PlateWell", plate_entries[idx]["rel_path"])
            return imp
        scenes = list_scenes(path)
        _select_scene_index(scenes, selected)

    if is_remote:
        store_name = _zarr_store_name(raw_str)
        unsupported: _UnsupportedPureZarrCodec | None = None
        if scheme in ("http", "https"):
            http_store = _HttpZarrStore(raw_str)
            _, attrs_check = _extract_zarr_group_attrs_from_store(http_store, "")
            if _extract_plate_dict(attrs_check) is not None:
                raise ValueError(
                    f"{store_name}: store is an OME-NGFF HCS plate; use `open_ome_zarr_plate(...)` or pass `scene=`."
                )
            try:
                pure_imp = _open_pure_zarr_from_store(http_store, store_name, raw_str, level_int)
            except _UnsupportedPureZarrCodec as exc:
                unsupported = exc
            else:
                if pure_imp is not None:
                    return pure_imp

        try:
            root = _open_external_zarr_root(raw_str)
        except ImportError:
            if unsupported is not None:
                raise _UnsupportedPureZarrCodec(
                    f"{store_name}: {unsupported}. Install the `zarr` package (pip install zarr) to open it."
                ) from unsupported
            raise
        attrs = dict(getattr(root, "attrs", {}) or {})
        if _extract_plate_dict(attrs) is not None:
            raise ValueError(
                f"{store_name}: store is an OME-NGFF HCS plate; use `open_ome_zarr_plate(...)` or pass `scene=`."
            )
        meta = _ngff_image_metadata(attrs, level=level_int)
        omero_meta = _extract_ngff_omero_metadata(attrs)
        ds_path = meta.path
        if ds_path is not None:
            safe_ds = _validate_ngff_dataset_path(ds_path, None)
            arr = np.asarray(root[safe_ds])
        elif hasattr(root, "shape") and hasattr(root, "dtype"):
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {store_name}")
            arr = np.asarray(root)
        elif hasattr(root, "keys"):
            keys = sorted(list(root.keys()))
            if not keys:
                raise ValueError(f"{store_name}: Zarr group contains no arrays")
            if level_int >= len(keys):
                raise ValueError(
                    f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(keys) - 1})"
                )
            selected_key = str(level_int) if str(level_int) in keys else keys[level_int]
            arr = np.asarray(root[selected_key])
        else:
            arr = np.asarray(root)
        return _zarr_image_plus(raw_str, arr, meta, omero_meta=omero_meta)

    local_path = pathlib.Path(raw_str)
    if local_path.is_dir():
        _, local_attrs = _extract_zarr_group_attrs_from_store(_LocalZarrStore(local_path), "")
        if _extract_plate_dict(local_attrs) is not None:
            raise ValueError(
                f"{local_path.name}: store is an OME-NGFF HCS plate; use `open_ome_zarr_plate(...)` or pass `scene=`."
            )

    unsupported = None
    try:
        local_imp = _open_pure_zarr(local_path, level_int)
    except _UnsupportedPureZarrCodec as exc:
        unsupported = exc
    else:
        if local_imp is not None:
            return local_imp

    try:
        zarr = importlib.import_module("zarr")
    except ImportError as exc:
        if unsupported is not None:
            raise _UnsupportedPureZarrCodec(
                f"{local_path.name}: {unsupported}. Install the `zarr` package (pip install zarr) to open it."
            ) from unsupported
        raise _missing_format_error(".ome.zarr / .zarr", "zarr", "zarr") from exc

    root = zarr.open(str(local_path), mode="r")
    attrs = dict(getattr(root, "attrs", {}) or {})
    if _extract_plate_dict(attrs) is not None:
        raise ValueError(
            f"{local_path.name}: store is an OME-NGFF HCS plate; use `open_ome_zarr_plate(...)` or pass `scene=`."
        )
    meta = _ngff_image_metadata(attrs, level=level_int)
    omero_meta = _extract_ngff_omero_metadata(attrs)
    ds_path = meta.path

    if ds_path is not None:
        safe_ds = _validate_ngff_dataset_path(ds_path, local_path)
        arr = np.asarray(root[safe_ds])
    elif hasattr(root, "shape") and hasattr(root, "dtype"):
        if level_int != 0:
            raise ValueError(f"Requested level {level_int} on single Zarr array {local_path.name}")
        arr = np.asarray(root)
    elif hasattr(root, "keys"):
        keys = sorted(list(root.keys()))
        if not keys:
            raise ValueError(f"{local_path.name}: Zarr group contains no arrays")
        if level_int >= len(keys):
            raise ValueError(
                f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(keys) - 1})"
            )
        selected_key = str(level_int) if str(level_int) in keys else keys[level_int]
        arr = np.asarray(root[selected_key])
    else:
        arr = np.asarray(root)

    return _zarr_image_plus(local_path, arr, meta, omero_meta=omero_meta)


# --------------------------------------------------------------------------
# HandleExtraFileTypes dispatcher & idempotent registration
# --------------------------------------------------------------------------
def open_extra(
    path: str | os.PathLike[str],
    *,
    scene: int | str | None = None,
    position: int | str | None = None,
    level: int = 0,
) -> ImagePlus | None:
    """Dispatch non-IJ1 scientific & microscope image formats; return `None` if unclaimed."""
    selected = _resolve_scene_arg(scene, position)
    if is_ome_zarr_url(path):
        return open_zarr(path, level=level, scene=selected)

    p = pathlib.Path(path)
    lower = p.name.lower()

    if lower.endswith((".svs", ".qptiff")):
        return open_ome_tiff_series(p, scene=selected, level=level)
    if lower.endswith(".lsm"):
        return open_lsm(p, scene=selected)
    if lower.endswith((".ome.tif", ".ome.tiff", ".tif", ".tiff")):
        if selected is not None or int(level) != 0:
            return open_ome_tiff_series(p, scene=selected, level=level)
        return None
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
        return open_nd2(p, scene=selected)
    if lower.endswith(".czi"):
        return open_czi(p, scene=selected)
    if lower.endswith(".lif"):
        return open_lif(p, scene=selected)
    if lower.endswith((".ims", ".h5", ".hdf5")):
        return open_h5(p, level=level, scene=selected)
    if lower.endswith((".ome.zarr", ".zarr")):
        return open_zarr(p, level=level, scene=selected)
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


def _inspect_zarr_store_metadata(
    store: _ZarrStore,
    store_name: str,
    path_str: str,
    *,
    prefix: str = "",
) -> dict[str, Any]:
    zarr_json = store.read_json(_join_store_path(prefix, "zarr.json"))
    is_v3 = zarr_json is not None
    if is_v3:
        if not isinstance(zarr_json, dict):
            raise ValueError(
                f"{store_name}: Zarr v3 zarr.json must be a JSON object, got {type(zarr_json).__name__}"
            )
        node_type = zarr_json.get("node_type")
        raw_attrs = zarr_json.get("attributes")
        if raw_attrs is None:
            attrs: dict[str, Any] = {}
        elif isinstance(raw_attrs, dict):
            attrs = raw_attrs
        else:
            raise ValueError(
                f"{store_name}: Zarr v3 attributes must be a JSON object, got {type(raw_attrs).__name__}"
            )
        ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver, axis_units = (
            _extract_ngff_metadata(attrs, level=0)
        )
        if node_type == "array":
            arr_meta: Any = zarr_json
            n_levels = 1
        else:
            arr_prefix: str | None = None
            if ds_path is not None:
                safe_ds = _validate_ngff_dataset_path(ds_path, store.root_path)
                cand = _join_store_path(prefix, safe_ds)
                if store.read_json(_join_store_path(cand, "zarr.json")) is not None:
                    arr_prefix = cand
            if arr_prefix is None:
                children = store.list_level_prefixes(prefix, 3)
                if children:
                    arr_prefix = children[0]
                    n_levels = max(n_levels, len(children))
            arr_meta = (
                store.read_json(_join_store_path(arr_prefix, "zarr.json"))
                if arr_prefix is not None
                else None
            )
        if arr_meta is not None:
            if not isinstance(arr_meta, dict):
                raise ValueError(
                    f"{store_name}: Zarr v3 array metadata must be a JSON object, got {type(arr_meta).__name__}"
                )
            raw_shape = arr_meta.get("shape")
            if not isinstance(raw_shape, list) or "data_type" not in arr_meta:
                raise ValueError(
                    f"{store_name}: Zarr v3 array metadata must declare list shape and data_type"
                )
            try:
                shape = [int(d) for d in raw_shape]
                dtype = str(_zarr_v3_dtype(arr_meta["data_type"]).name)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{store_name}: malformed Zarr v3 array metadata: {exc}") from exc
        else:
            shape = None
            dtype = None
        zarr_format = 3
        has_ome = (
            isinstance(attrs.get("ome"), dict)
            or bool(attrs.get("multiscales"))
            or "omero" in attrs
            or _extract_plate_dict(attrs) is not None
        )
        if ome_ver is None and has_ome:
            ome_ver = "0.5"
    else:
        raw_attrs_v2 = store.read_json(_join_store_path(prefix, ".zattrs"))
        attrs = raw_attrs_v2 if raw_attrs_v2 is not None else {}
        if not isinstance(attrs, dict):
            raise ValueError(
                f"{store_name}: Zarr v2 .zattrs must be a JSON object, got {type(attrs).__name__}"
            )
        ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver, axis_units = (
            _extract_ngff_metadata(attrs, level=0)
        )
        root_zarray = store.read_json(_join_store_path(prefix, ".zarray"))
        if root_zarray is not None:
            arr_meta = root_zarray
            n_levels = 1
        else:
            arr_prefix = None
            if ds_path is not None:
                safe_ds = _validate_ngff_dataset_path(ds_path, store.root_path)
                cand = _join_store_path(prefix, safe_ds)
                if store.read_json(_join_store_path(cand, ".zarray")) is not None:
                    arr_prefix = cand
            if arr_prefix is None:
                children = store.list_level_prefixes(prefix, 2)
                if children:
                    arr_prefix = children[0]
                    n_levels = max(n_levels, len(children))
            arr_meta = (
                store.read_json(_join_store_path(arr_prefix, ".zarray"))
                if arr_prefix is not None
                else None
            )
        if arr_meta is not None:
            if not isinstance(arr_meta, dict):
                raise ValueError(
                    f"{store_name}: Zarr v2 .zarray must be a JSON object, got {type(arr_meta).__name__}"
                )
            raw_shape = arr_meta.get("shape")
            if not isinstance(raw_shape, list) or "dtype" not in arr_meta:
                raise ValueError(
                    f"{store_name}: Zarr v2 .zarray must declare list shape and dtype"
                )
            try:
                shape = [int(d) for d in raw_shape]
                dtype = str(np.dtype(arr_meta["dtype"]).name)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{store_name}: malformed Zarr v2 .zarray metadata: {exc}") from exc
        else:
            shape = None
            dtype = None
        zarr_format = 2
        has_ome = (
            bool(attrs.get("multiscales"))
            or "omero" in attrs
            or _extract_plate_dict(attrs) is not None
        )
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
    fmt = "OME-ZARR" if (has_ome or store_name.lower().endswith(".ome.zarr")) else "ZARR"
    size_bytes = _path_size_bytes(store.root_path) if store.root_path is not None else None
    result: dict[str, Any] = {
        "path": path_str,
        "name": store_name,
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
        "size_bytes": size_bytes,
    }
    if axis_units is not None:
        result["voxel_units"] = _calibration_units(*axis_units)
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


def _inspect_zarr_metadata(p: pathlib.Path) -> dict[str, Any]:
    store = _LocalZarrStore(p)
    _, attrs = _extract_zarr_group_attrs_from_store(store, "")
    plate = _extract_plate_dict(attrs)
    if plate is not None:
        scenes = _zarr_plate_scenes_from_store(store, p.name)
        base = _inspect_zarr_store_metadata(store, p.name, str(p), prefix="")
        if scenes:
            first = scenes[0]
            first_meta = _inspect_zarr_store_metadata(store, p.name, str(p), prefix=first["id"])
            for k in ("shape", "dtype", "axes", "dims", "voxel_size", "unit", "time_unit", "channels", "pyramid_levels"):
                base[k] = first_meta[k]
            if "voxel_units" in first_meta:
                base["voxel_units"] = first_meta["voxel_units"]
        base["series_count"] = len(scenes)
        base["scenes"] = scenes
        return base
    return _inspect_zarr_store_metadata(store, p.name, str(p), prefix="")


def _inspect_remote_zarr_metadata(url: str) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(url)
    scheme = parsed.scheme.lower()
    store_name = _zarr_store_name(url)
    if scheme in ("http", "https"):
        store = _HttpZarrStore(url)
        _, attrs = _extract_zarr_group_attrs_from_store(store, "")
        plate = _extract_plate_dict(attrs)
        if plate is not None:
            scenes = _zarr_plate_scenes_from_store(store, store_name)
            base = _inspect_zarr_store_metadata(store, store_name, url, prefix="")
            if scenes:
                first_meta = _inspect_zarr_store_metadata(store, store_name, url, prefix=scenes[0]["id"])
                for k in ("shape", "dtype", "axes", "dims", "voxel_size", "unit", "time_unit", "channels", "pyramid_levels"):
                    base[k] = first_meta[k]
                if "voxel_units" in first_meta:
                    base["voxel_units"] = first_meta["voxel_units"]
            base["series_count"] = len(scenes)
            base["scenes"] = scenes
            return base
        return _inspect_zarr_store_metadata(store, store_name, url, prefix="")

    root = _open_external_zarr_root(url)
    attrs = dict(getattr(root, "attrs", {}) or {})
    ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver, axis_units = (
        _extract_ngff_metadata(attrs, level=0)
    )
    arr_node = root[ds_path] if ds_path is not None else (root["0"] if hasattr(root, "__getitem__") and "0" in root else root)
    raw_shape = getattr(arr_node, "shape", None)
    raw_dtype = getattr(arr_node, "dtype", None)
    shape = [int(d) for d in raw_shape] if raw_shape is not None else None
    dtype = str(np.dtype(raw_dtype).name) if raw_dtype is not None else None
    axes_str = "".join(axes_list) if axes_list else None
    dims = _dims_from_shape_axes(shape, axes_str)
    px, py, pz = pixel_sizes if pixel_sizes is not None else (None, None, None)
    channels = (
        [str(c) if c is not None else f"Channel {i + 1}" for i, c in enumerate(channel_names)]
        if channel_names is not None
        else None
    )
    result: dict[str, Any] = {
        "path": url,
        "name": store_name,
        "format": "OME-ZARR" if (ome_ver or store_name.lower().endswith(".ome.zarr")) else "ZARR",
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
        "zarr_format": 3 if isinstance(attrs.get("ome"), dict) else 2,
        "size_bytes": None,
    }
    if axis_units is not None:
        result["voxel_units"] = _calibration_units(*axis_units)
    return result


def _zarr_plate_scenes_from_store(store: _ZarrStore, store_name: str) -> list[dict[str, Any]]:
    _, attrs = _extract_zarr_group_attrs_from_store(store, "")
    plate = _extract_plate_dict(attrs)
    if plate is None:
        return []
    rows_list = plate.get("rows") or []
    cols_list = plate.get("columns") or []
    scenes: list[dict[str, Any]] = []
    idx = 0
    for w_entry in plate.get("wells") or []:
        if not isinstance(w_entry, Mapping):
            continue
        well_path = _validate_ngff_dataset_path(w_entry.get("path", ""), store.root_path)
        r_idx = w_entry.get("rowIndex")
        c_idx = w_entry.get("columnIndex")
        r_name = (
            str(rows_list[r_idx]["name"])
            if isinstance(r_idx, int) and 0 <= r_idx < len(rows_list) and isinstance(rows_list[r_idx], Mapping)
            else well_path.split("/")[0]
        )
        c_name = (
            str(cols_list[c_idx]["name"])
            if isinstance(c_idx, int) and 0 <= c_idx < len(cols_list) and isinstance(cols_list[c_idx], Mapping)
            else (well_path.split("/")[1] if "/" in well_path else "1")
        )
        _, w_attrs = _extract_zarr_group_attrs_from_store(store, well_path)
        well_meta = _extract_well_dict(w_attrs)
        images = well_meta.get("images") if isinstance(well_meta, Mapping) else None
        if not isinstance(images, list) or not images:
            images = [{"path": "0"}]
        for img_entry in images:
            if not isinstance(img_entry, Mapping):
                continue
            f_path = _validate_ngff_dataset_path(str(img_entry.get("path", "0")), None)
            rel_path = f"{well_path}/{f_path}"
            field_meta = _inspect_zarr_store_metadata(store, store_name, rel_path, prefix=rel_path)
            scenes.append(
                {
                    "index": idx,
                    "id": rel_path,
                    "name": f"{r_name}/{c_name}/{f_path}",
                    "shape": field_meta["shape"],
                    "axes": field_meta["axes"],
                    "dims": field_meta["dims"],
                }
            )
            idx += 1
    return scenes


def _inspect_tiff_metadata(p: pathlib.Path) -> dict[str, Any]:
    import tifffile

    lower = p.name.lower()
    with tifffile.TiffFile(str(p)) as tif:
        is_imagej = bool(tif.is_imagej)
        is_svs = bool(getattr(tif, "is_svs", False)) or lower.endswith(".svs")
        is_qpi = bool(getattr(tif, "is_qpi", False)) or lower.endswith(".qptiff")
        is_lsm = bool(getattr(tif, "is_lsm", False)) or lower.endswith(".lsm")
        scenes, selections = _tiff_scenes_from_tif(tif)
        series0 = tif.series[0] if tif.series else None
        level_shapes: list[list[int]] = []
        if series0 is not None:
            shape = [int(d) for d in series0.shape]
            dtype = str(np.dtype(series0.dtype).name)
            axes_str = str(series0.axes) if series0.axes else None
            series0_levels = tuple(getattr(series0, "levels", (series0,)) or (series0,))
            pyramid_levels = max(1, len(series0_levels))
            level_shapes = [[int(d) for d in lvl.shape] for lvl in series0_levels]
        elif tif.pages:
            page0 = tif.pages[0]
            n_pages = len(tif.pages)
            shape = ([n_pages] + [int(d) for d in page0.shape]) if n_pages > 1 else [int(d) for d in page0.shape]
            dtype = str(np.dtype(page0.dtype).name)
            axes_str = ("Z" + str(page0.axes)) if (n_pages > 1 and page0.axes) else (str(page0.axes) or None)
            pyramid_levels = 1
            level_shapes = [shape]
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
        voxel_units: Mapping[str, str | None] | None = None

        if selections:
            selection = selections[0]
            _, _, pixels = selection.elements
            attr = pixels.attrib
            dims = scenes[0]["dims"]
            shape = scenes[0]["shape"]
            axes_str = scenes[0]["axes"]
            level_shapes = [shape, *level_shapes[1:]]
            px, x_unit = _ome_physical_size(pixels, "X")
            py, y_unit = _ome_physical_size(pixels, "Y")
            pz, z_unit = _ome_physical_size(pixels, "Z")
            if selection.ifds is not None:
                page = tif.pages[int(selection.ifds.flat[0])].aspage()
                dtype = np.dtype(page.dtype).name
                if px is None or py is None:
                    rx, ry, runit = opener.read_tiff_resolution(page)
                    # Preserve the TIFF reader's single-space marker for ResolutionUnit.NONE.
                    tiff_unit = sanitize_unit(runit)
                    if px is None:
                        px, x_unit = rx, tiff_unit
                    if py is None:
                        py, y_unit = ry, tiff_unit
            unit = x_unit or y_unit or z_unit
            if unit:
                voxel_units = {"x": x_unit, "y": y_unit, "z": z_unit}
            pt = _parse_positive_float(attr.get("TimeIncrement"))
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
        elif bool(getattr(tif, "is_lsm", False)):
            lsm_px_sizes, lsm_unit, lsm_dt, lsm_tunit, lsm_ch = _extract_lsm_calibration(
                getattr(tif, "lsm_metadata", None)
            )
            if lsm_px_sizes is not None:
                px, py, pz = lsm_px_sizes
            unit = lsm_unit
            pt = lsm_dt
            time_unit = lsm_tunit
            if lsm_ch:
                channels = [str(n) if n else f"Channel {i + 1}" for i, n in enumerate(lsm_ch)]
        elif tif.pages:
            page0 = tif.pages[0]
            desc = getattr(page0, "description", None)
            if is_svs:
                mpp = _extract_svs_mpp(desc)
                if mpp is not None:
                    px, py, unit = mpp, mpp, "µm"
            if is_qpi and series0 is not None:
                qpi_names = _extract_qptiff_channel_names(series0)
                if qpi_names:
                    channels = [str(n) if n else f"Channel {i + 1}" for i, n in enumerate(qpi_names)]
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

            tags = getattr(page0, "tags", {})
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
            if ij_props.get("yunit") or ij_props.get("zunit"):
                voxel_units = _calibration_units(unit, ij_props.get("yunit"), ij_props.get("zunit"))

        if is_svs:
            fmt_name = "SVS"
        elif is_qpi:
            fmt_name = "QPTIFF"
        elif is_lsm:
            fmt_name = "LSM"
        elif selections:
            fmt_name = "OME-TIFF"
        else:
            fmt_name = "TIFF"

        result: dict[str, Any] = {
            "path": str(p),
            "name": p.name,
            "format": fmt_name,
            "shape": shape,
            "dtype": dtype,
            "axes": axes_str,
            "dims": dims,
            "voxel_size": {"x": px, "y": py, "z": pz, "t": pt},
            "unit": unit,
            "time_unit": time_unit,
            "channels": channels,
            "pyramid_levels": int(pyramid_levels),
            "level_shapes": level_shapes,
            "ome_zarr_version": None,
            "zarr_format": None,
            "size_bytes": _path_size_bytes(p),
            "series_count": max(1, len(scenes)),
            "scenes": scenes,
        }
        if voxel_units is not None:
            result["voxel_units"] = voxel_units
        if channel_colors is not None:
            result["channel_colors"] = channel_colors
        return result


def _inspect_h5_metadata(p: pathlib.Path) -> dict[str, Any]:
    lower = p.name.lower()
    ext = ".ims" if lower.endswith(".ims") else ".h5"
    h5py = _import_h5py(ext)
    with h5py.File(str(p), "r") as h5f:
        if _is_imaris_h5(h5f):
            ds_group = h5f["DataSet"]
            levels = _sorted_indexed_children(ds_group, "ResolutionLevel")
            _, lvl0_key = levels[0]
            _n_t0, n_c0, raw0_zyx, _dt0, _tp0, _ch0 = _imaris_level_dims(
                ds_group[lvl0_key], 0, (None, None, None)
            )
            pixel_sizes, unit, channel_names, channel_rgbs, declared_zyx = _imaris_info_calibration(
                h5f, n_c0, raw0_zyx
            )
            n_t, n_c, base_zyx, dtype, _tp_keys, _ch_keys = _imaris_level_dims(
                ds_group[lvl0_key], 0, declared_zyx
            )
            level_shapes: list[list[int]] = []
            for lvl_num, lvl_key in levels:
                lt, lc, l_zyx, _ldt, _ltp, _lch = _imaris_level_dims(
                    ds_group[lvl_key], lvl_num, declared_zyx
                )
                level_shapes.append([lt, l_zyx[0], lc, l_zyx[1], l_zyx[2]])
            shape = [n_t, base_zyx[0], n_c, base_zyx[1], base_zyx[2]]
            dims = {
                "x": base_zyx[2],
                "y": base_zyx[1],
                "z": base_zyx[0],
                "c": n_c,
                "t": n_t,
            }
            px, py, pz = pixel_sizes if pixel_sizes is not None else (None, None, None)
            channels = (
                [str(c) if c else f"Channel {i + 1}" for i, c in enumerate(channel_names)]
                if channel_names is not None
                else None
            )
            scenes = [
                {
                    "index": 0,
                    "id": "0",
                    "name": p.name,
                    "shape": shape,
                    "axes": "TZCYX",
                    "dims": dims,
                    "pyramid_levels": len(levels),
                }
            ]
            result: dict[str, Any] = {
                "path": str(p),
                "name": p.name,
                "format": "IMS",
                "shape": shape,
                "dtype": str(dtype.name),
                "axes": "TZCYX",
                "dims": dims,
                "voxel_size": {"x": px, "y": py, "z": pz, "t": None},
                "unit": unit,
                "time_unit": None,
                "channels": channels,
                "pyramid_levels": len(levels),
                "level_shapes": level_shapes,
                "ome_zarr_version": None,
                "zarr_format": None,
                "size_bytes": _path_size_bytes(p),
                "series_count": 1,
                "scenes": scenes,
            }
            if any(rgb is not None for rgb in channel_rgbs):
                result["channel_colors"] = [
                    f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}" if rgb is not None else None
                    for rgb in channel_rgbs
                ]
            return result

        datasets = _h5_discover_datasets(h5f)
        if not datasets:
            raise ValueError(f"{p.name}: HDF5 file contains no readable numeric image datasets")
        scenes = []
        for idx, (ds_path, ds) in enumerate(datasets):
            ds_shape = [int(d) for d in ds.shape]
            ds_axes, _ps, _u, _ch = _extract_h5_dataset_meta(ds, h5f)
            scenes.append(
                {
                    "index": idx,
                    "id": ds_path,
                    "name": ds_path,
                    "shape": ds_shape,
                    "axes": ds_axes,
                    "dims": _dims_from_shape_axes(ds_shape, ds_axes),
                }
            )
        _ds0_path, ds0 = datasets[0]
        shape0 = [int(d) for d in ds0.shape]
        axes0, pixel_sizes0, unit0, ch_names0 = _extract_h5_dataset_meta(ds0, h5f)
        px0, py0, pz0 = pixel_sizes0 if pixel_sizes0 is not None else (None, None, None)
        channels0 = (
            [str(c) if c else f"Channel {i + 1}" for i, c in enumerate(ch_names0)]
            if ch_names0 is not None
            else None
        )
        return {
            "path": str(p),
            "name": p.name,
            "format": "HDF5",
            "shape": shape0,
            "dtype": str(np.dtype(ds0.dtype).name),
            "axes": axes0,
            "dims": _dims_from_shape_axes(shape0, axes0),
            "voxel_size": {"x": px0, "y": py0, "z": pz0, "t": None},
            "unit": unit0,
            "time_unit": None,
            "channels": channels0,
            "pyramid_levels": 1,
            "level_shapes": [shape0],
            "ome_zarr_version": None,
            "zarr_format": None,
            "size_bytes": _path_size_bytes(p),
            "series_count": len(scenes),
            "scenes": scenes,
        }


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
        import ast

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
    voxel_units = None
    time_unit: str | None = None
    axes: str | None = None

    if lower.endswith(".npy"):
        with open(p, "rb") as fh:
            shape, dtype = _read_npy_header_info(fh)
        fmt = "NPY"
    else:
        import zipfile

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
                if len(u_arr) >= 2:
                    voxel_units = _calibration_units(
                        unit, str(u_arr[1]), str(u_arr[2]) if len(u_arr) >= 3 else None,
                    )
                if len(u_arr) >= 4 and str(u_arr[3]):
                    time_unit = str(u_arr[3])
        fmt = "NPZ"

    if axes is None:
        axes = {2: "YX", 3: "ZYX", 4: "ZCYX", 5: "TZCYX"}.get(len(shape))
    dims = _dims_from_shape_axes(shape, axes)
    result: dict[str, Any] = {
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
    if voxel_units is not None:
        result["voxel_units"] = voxel_units
    return result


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


def _inspect_nd2_metadata(p: pathlib.Path) -> dict[str, Any]:
    """Inspect Nikon `.nd2` metadata header-only without decoding full pixel cubes."""
    try:
        nd2 = importlib.import_module("nd2")
    except ImportError as exc:
        raise _missing_format_error(".nd2", "nd2", "nd2") from exc

    nd2_file_cls = getattr(nd2, "ND2File", None)
    if nd2_file_cls is None:
        raise _missing_format_error(".nd2", "nd2", "nd2")

    with nd2_file_cls(str(p)) as f:
        scenes, _has_p = _nd2_scenes_from_file(f)
        first = scenes[0]
        shape = first["shape"]
        axes_str = first["axes"]
        dims = dict(first["dims"])
        raw_dtype = getattr(f, "dtype", None)
        dtype = str(np.dtype(raw_dtype).name) if raw_dtype is not None else None

        px: float | None = None
        py: float | None = None
        pz: float | None = None
        voxel_fn = getattr(f, "voxel_size", None)
        if callable(voxel_fn):
            vs = voxel_fn()
            if vs is not None:
                px = _parse_positive_float(getattr(vs, "x", None))
                py = _parse_positive_float(getattr(vs, "y", None))
                pz = _parse_positive_float(getattr(vs, "z", None))

        channels: list[str] | None = None
        meta = getattr(f, "metadata", None)
        ch_objs = getattr(meta, "channels", None) if meta is not None else None
        if ch_objs:
            channels = [
                str(getattr(getattr(ch, "channel", ch), "name", None) or f"Channel {i + 1}")
                for i, ch in enumerate(ch_objs)
            ]

    return {
        "path": str(p),
        "name": p.name,
        "format": "ND2",
        "shape": shape,
        "dtype": dtype,
        "axes": axes_str,
        "dims": dims,
        "voxel_size": {"x": px, "y": py, "z": pz, "t": None},
        "unit": "µm" if any(v is not None for v in (px, py, pz)) else None,
        "time_unit": None,
        "channels": channels,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
        "series_count": max(1, len(scenes)),
        "scenes": scenes,
    }


def _inspect_czi_metadata(p: pathlib.Path) -> dict[str, Any]:
    """Inspect Zeiss `.czi` metadata header-only without decoding full pixel cubes."""
    pyczi = None
    czifile = None
    try:
        pyczi = importlib.import_module("pylibCZIrw.czi")
    except ImportError:
        try:
            czifile = importlib.import_module("czifile")
        except ImportError as exc:
            raise _missing_format_error(".czi", "czifile (or pylibCZIrw)", "czifile") from exc

    scenes: list[dict[str, Any]] = []
    meta_xml: str | None = None
    dtype: str | None = None

    if pyczi is not None:
        with pyczi.open_czi(str(p)) as doc:
            raw_meta = getattr(doc, "raw_metadata", None)
            if isinstance(raw_meta, str):
                meta_xml = raw_meta
            scene_names, ch_names, xml_dtype = _czi_xml_details(meta_xml)
            scenes, _ = _czi_scenes_from_pylibczi(doc, scene_names)
            get_pt = getattr(doc, "get_pixel_type", None)
            if callable(get_pt):
                try:
                    pt_val = str(get_pt(0)).lower()
                    dtype = {
                        "gray8": "uint8",
                        "gray16": "uint16",
                        "gray32float": "float32",
                        "bgr24": "uint8",
                        "bgr48": "uint16",
                    }.get(pt_val, pt_val)
                except Exception:
                    pass
            if dtype is None:
                dtype = xml_dtype
    else:
        assert czifile is not None
        with czifile.CziFile(str(p)) as cf:
            meta_fn = getattr(cf, "metadata", None)
            raw_meta = meta_fn() if callable(meta_fn) else None
            if isinstance(raw_meta, str):
                meta_xml = raw_meta
            scene_names, ch_names, xml_dtype = _czi_xml_details(meta_xml)
            scenes, _ = _czi_scenes_from_czifile(cf, scene_names)
            raw_dtype = getattr(cf, "dtype", None)
            dtype = str(np.dtype(raw_dtype).name) if raw_dtype is not None else xml_dtype

    first: dict[str, Any] = scenes[0] if scenes else {"shape": None, "axes": None, "dims": _dims_from_shape_axes(None, None)}
    pixel_sizes = _czi_pixel_sizes_from_xml(meta_xml)
    px, py, pz = pixel_sizes if pixel_sizes is not None else (None, None, None)
    channels = (
        [str(c) if c is not None else f"Channel {i + 1}" for i, c in enumerate(ch_names)]
        if ch_names
        else None
    )

    return {
        "path": str(p),
        "name": p.name,
        "format": "CZI",
        "shape": first["shape"],
        "dtype": dtype,
        "axes": first["axes"],
        "dims": dict(first["dims"]),
        "voxel_size": {"x": px, "y": py, "z": pz, "t": None},
        "unit": "µm" if pixel_sizes is not None else None,
        "time_unit": None,
        "channels": channels,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
        "series_count": max(1, len(scenes)),
        "scenes": scenes,
    }


def _inspect_lif_metadata(p: pathlib.Path) -> dict[str, Any]:
    """Inspect Leica `.lif` metadata header-only without calling `get_frame`."""
    lif_cls = _lif_file_class()
    lif = lif_cls(str(p))
    scenes = _lif_scenes_from_file(lif)
    img0 = lif.get_image(0) if hasattr(lif, "get_image") else None
    first = scenes[0]

    px: float | None = None
    py: float | None = None
    pz: float | None = None
    scale = getattr(img0, "scale", None) if img0 is not None else None
    if scale is not None and len(scale) >= 2:
        px = (1.0 / float(scale[0])) if scale[0] and float(scale[0]) > 0 else None
        py = (1.0 / float(scale[1])) if scale[1] and float(scale[1]) > 0 else None
        pz = (1.0 / float(scale[2])) if len(scale) >= 3 and scale[2] and float(scale[2]) > 0 else None

    bit_depth = getattr(img0, "bit_depth", None) if img0 is not None else None
    dtype: str | None = None
    if isinstance(bit_depth, (tuple, list)) and bit_depth:
        bd0 = int(bit_depth[0])
        dtype = "uint8" if bd0 <= 8 else ("uint16" if bd0 <= 16 else "float32")
    elif isinstance(bit_depth, (int, np.integer)):
        bd0 = int(bit_depth)
        dtype = "uint8" if bd0 <= 8 else ("uint16" if bd0 <= 16 else "float32")

    return {
        "path": str(p),
        "name": p.name,
        "format": "LIF",
        "shape": first["shape"],
        "dtype": dtype,
        "axes": first["axes"],
        "dims": dict(first["dims"]),
        "voxel_size": {"x": px, "y": py, "z": pz, "t": None},
        "unit": "µm" if any(v is not None for v in (px, py, pz)) else None,
        "time_unit": None,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
        "series_count": max(1, len(scenes)),
        "scenes": scenes,
    }


def list_scenes(path: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """List scenes/series/wells across OME-TIFF, `.nd2`, `.czi`, `.lif`, and OME-Zarr (including HCS plates).

    Each returned descriptor has keys:
    `{"index": int, "id": str, "name": str, "shape": list[int] | None, "axes": str | None, "dims": dict[str, int]}`.
    """
    if is_ome_zarr_url(path):
        url = os.fspath(path)
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme.lower() in ("http", "https"):
            store = _HttpZarrStore(url)
            store_name = _zarr_store_name(url)
            plate_scenes = _zarr_plate_scenes_from_store(store, store_name)
            if plate_scenes:
                return plate_scenes
        else:
            entries = _zarr_plate_entries(url)
            if entries:
                return [
                    {
                        "index": i,
                        "id": e["rel_path"],
                        "name": e["rel_path"],
                        "shape": None,
                        "axes": None,
                        "dims": _dims_from_shape_axes(None, None),
                    }
                    for i, e in enumerate(entries)
                ]
        meta = inspect_metadata(url)
        return [
            {
                "index": 0,
                "id": "0",
                "name": str(meta.get("name") or "0"),
                "shape": meta.get("shape"),
                "axes": meta.get("axes"),
                "dims": dict(meta.get("dims") or _dims_from_shape_axes(None, None)),
            }
        ]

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
        local_store = _LocalZarrStore(p)
        plate_scenes = _zarr_plate_scenes_from_store(local_store, p.name)
        if plate_scenes:
            return plate_scenes
        meta = _inspect_zarr_store_metadata(local_store, p.name, str(p), prefix="")
        return [
            {
                "index": 0,
                "id": "0",
                "name": str(meta.get("name") or p.name),
                "shape": meta.get("shape"),
                "axes": meta.get("axes"),
                "dims": dict(meta.get("dims") or _dims_from_shape_axes(None, None)),
            }
        ]

    if lower.endswith(".nd2"):
        return _inspect_nd2_metadata(p)["scenes"]
    if lower.endswith(".czi"):
        return _inspect_czi_metadata(p)["scenes"]
    if lower.endswith(".lif"):
        return _inspect_lif_metadata(p)["scenes"]
    if lower.endswith((".ims", ".h5", ".hdf5")):
        return _inspect_h5_metadata(p)["scenes"]
    if lower.endswith((".tif", ".tiff", ".ome.tif", ".ome.tiff", ".svs", ".qptiff", ".lsm")):
        return _inspect_tiff_metadata(p)["scenes"]

    meta = inspect_metadata(p)
    return [
        {
            "index": 0,
            "id": "0",
            "name": str(meta.get("name") or p.name),
            "shape": meta.get("shape"),
            "axes": meta.get("axes"),
            "dims": dict(meta.get("dims") or _dims_from_shape_axes(None, None)),
        }
    ]


def inspect_metadata(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Inspect image or OME-Zarr store metadata without opening a GUI or loading full pixels.

    When present, ``voxel_units`` gives the units of the individual X, Y and Z
    values in ``voxel_size``. The legacy ``unit`` field summarizes spatial calibration.

    Supports TIFF / OME-TIFF, OME-Zarr (v0.4 & v0.5, local and remote URLs), `.nd2`, `.czi`,
    `.lif`, PNG, JPEG, GIF, BMP, WebP, AVI, DICOM, FITS, NPY/NPZ, NIfTI-1 (.nii/.nii.gz),
    MRC/CCP4 (.mrc/.map), and NRRD (.nrrd), returning a clean JSON-serializable metadata dictionary.
    """
    if is_ome_zarr_url(path):
        return _inspect_remote_zarr_metadata(os.fspath(path))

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

    if lower.endswith(".nd2"):
        return _inspect_nd2_metadata(p)
    if lower.endswith(".czi"):
        return _inspect_czi_metadata(p)
    if lower.endswith(".lif"):
        return _inspect_lif_metadata(p)
    if lower.endswith((".ims", ".h5", ".hdf5")):
        return _inspect_h5_metadata(p)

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
    if lower.endswith((".svs", ".qptiff", ".lsm")):
        return _inspect_tiff_metadata(p)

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
        voxel_units = (
            _calibration_units(cal.unit, cal.y_unit, cal.z_unit)
            if cal is not None and (cal.y_unit or cal.z_unit)
            else None
        )
        dtype_map = {GRAY8: "uint8", GRAY16: "uint16", GRAY32: "float32", COLOR_RGB: "uint8"}
        shape = [int(d) for d in imp.planes.shape]
        result: dict[str, Any] = {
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
        if voxel_units is not None:
            result["voxel_units"] = voxel_units
        return result
    finally:
        imp.close()


def install() -> None:
    """Register the extra readers and the paired OME page selector and postprocessor."""
    opener.register_extra_reader(open_extra)
    opener.register_tiff_postprocessor(enrich_ome_tiff)
    file_info_virtual_stack.register_tiff_postprocessor(enrich_ome_tiff)


def uninstall() -> None:
    """Remove the extra readers and both stages of OME-TIFF handling."""
    opener.unregister_extra_reader(open_extra)
    opener.unregister_tiff_postprocessor(enrich_ome_tiff)
    file_info_virtual_stack.unregister_tiff_postprocessor(enrich_ome_tiff)
