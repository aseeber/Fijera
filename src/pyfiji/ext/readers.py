"""NOT A TRANSCRIPTION — Layer-B microscope & scientific image readers wired into Opener's HandleExtraFileTypes seam.

This module sits on the extension side of PyFiji's one-way import boundary:
`pyfiji.ij1.opener` never imports `pyfiji.ext`. Calling `install()` registers:

1. `open_extra` into `opener.register_extra_reader(...)` (the `HandleExtraFileTypes`
   fallback seam), enabling GUI `File > Open...`, GUI Drag-and-Drop, `IJ.open()`,
   `IJ.openImage()`, `FolderOpener`, and CLI `--open` to open:
   - Built-in formats (using baseline dependencies `numpy` and `Pillow`):
     `.npy`, `.npz`, `.bmp`, `.dib`, `.webp`
   - Optional vendor microscope formats (lazy-imported; install `pyfiji[formats]`):
     `.nd2` (Nikon via `nd2`), `.czi` (Zeiss via `pylibCZIrw` or `czifile`),
     `.lif` (Leica via `readlif`), `.ome.zarr` / `.zarr` (OME-NGFF via `zarr`).
2. `enrich_ome_tiff` into `opener.register_tiff_postprocessor(...)`, populating
   spatial calibration (`PhysicalSizeX/Y/Z`, units), time increment, hyperstack
   dimensions (`SizeC/Z/T`, `DimensionOrder`), and channel names from OME-XML
   when a TIFF carries OME-XML and does not already have an overriding ImageJ header.
"""
from __future__ import annotations

import bz2
import importlib
import itertools
import json
import lzma
import math
import os
import pathlib
import xml.etree.ElementTree as ET
import zlib
import gzip
from typing import Any

import numpy as np

from pyfiji.ij1 import file_info_virtual_stack, opener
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

BUILTIN_EXTENSIONS: tuple[str, ...] = (".npy", ".npz", ".bmp", ".dib", ".webp")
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


def _parse_positive_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0.0 else None


def _parse_positive_int(value: str | None, default: int = 1) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _with_sep(directory: str) -> str:
    return directory if directory.endswith(os.sep) else directory + os.sep


def _missing_format_error(ext: str, package_hint: str, pip_pkg: str) -> ImportError:
    return ImportError(
        f"Opening {ext} files requires the optional {package_hint} package, which is "
        f'not installed. Install all optional microscope format readers with:\n'
        f'    pip install "pyfiji[formats]"\n'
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
    """Reorder an array into canonical `(nT, nZ, nC, H, W)` (or `(nT, nZ, 1, H, W, 3)` RGB).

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

    axis_list = [a.upper() for a in (list(axes) if isinstance(axes, str) else axes)]
    if len(axis_list) != arr.ndim:
        return _normalize_axes_to_tzcyx(arr, None)

    # Squeeze non-spatial singleton axes (e.g. CZI's B, V, H, I, R, M, 0).
    keep_indices = []
    keep_axes = []
    for idx, ax in enumerate(axis_list):
        if ax in ("T", "Z", "C", "Y", "X"):
            keep_indices.append(idx)
            keep_axes.append(ax)
        elif ax in ("S", "0") and arr.shape[idx] == 3 and arr.dtype == np.uint8:
            keep_indices.append(idx)
            keep_axes.append("S")
        elif arr.shape[idx] == 1:
            continue
        else:
            # Fold any extra non-singleton dimension (e.g. scene/mosaic) into T if T absent,
            # else Z, else squeeze-error.
            if "T" not in keep_axes:
                keep_indices.append(idx)
                keep_axes.append("T")
            elif "Z" not in keep_axes:
                keep_indices.append(idx)
                keep_axes.append("Z")
            else:
                # Take index 0 of excess extra dimension rather than crashing.
                arr = np.take(arr, 0, axis=idx)
                return _normalize_axes_to_tzcyx(
                    arr, axis_list[:idx] + axis_list[idx + 1:]
                )

    # Drop squeezed axes cleanly.
    drop_axes = tuple(i for i in range(arr.ndim) if i not in keep_indices)
    if drop_axes:
        arr = np.squeeze(arr, axis=drop_axes)

    has_rgb = "S" in keep_axes
    target_order = ["T", "Z", "C", "Y", "X"] + (["S"] if has_rgb else [])
    for ax in target_order:
        if ax not in keep_axes:
            arr = np.expand_dims(arr, axis=0)
            keep_axes.insert(0, ax)

    perm = [keep_axes.index(ax) for ax in target_order]
    arr = np.transpose(arr, perm)
    return np.ascontiguousarray(arr), has_rgb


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
) -> None:
    """Enrich an opened TIFF `ImagePlus` with OME-XML calibration & channel metadata.

    Strictly preserves ImageJ-header TIFFs: returns immediately if `ome_xml` is absent
    or if the TIFF carries an ImageJ `ImageDescription` header.
    """
    if not ome_xml:
        return
    fi = imp.file_info
    if fi is not None and isinstance(fi.description, str) and fi.description.startswith("ImageJ"):
        return

    try:
        root = ET.fromstring(ome_xml)
    except ET.ParseError:
        return

    pixels = None
    for elem in root.iter():
        if _local_tag(elem.tag) == "Pixels":
            pixels = elem
            break
    if pixels is None:
        return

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

    # 3. Channel names from <Channel Name="..."> elements.
    channel_names: list[str | None] = []
    for child in pixels:
        if _local_tag(child.tag) == "Channel":
            channel_names.append(child.attrib.get("Name"))
    if channel_names:
        _apply_channel_names(imp, channel_names)


# --------------------------------------------------------------------------
# Built-in readers (numpy & Pillow — baseline dependencies)
# --------------------------------------------------------------------------
def open_numpy(path: pathlib.Path) -> ImagePlus:
    """Open a `.npy` or `.npz` numpy array into an `ImagePlus`."""
    path = pathlib.Path(path)
    lower = path.name.lower()
    if lower.endswith(".npy"):
        arr = np.load(str(path), allow_pickle=False)
    elif lower.endswith(".npz"):
        with np.load(str(path), allow_pickle=False) as archive:
            if not archive.files:
                raise ValueError(f"{path.name}: NPZ archive contains no arrays")
            key = archive.files[0]
            arr = np.array(archive[key], copy=True)
    else:
        raise ValueError(f"{path.name}: unsupported numpy extension")
    return array_to_image_plus(path.name, arr, path=path)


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
            if isinstance(sizes, dict) and len(sizes) == arr.ndim:
                axes = list(sizes.keys())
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
    axes: str | list[str] | None = None
    pixel_sizes = None

    if pyczi is not None:
        with pyczi.open_czi(str(path)) as doc:
            arr = np.asarray(doc.read())
            meta = getattr(doc, "raw_metadata", None)
            if isinstance(meta, str):
                pixel_sizes = _czi_pixel_sizes_from_xml(meta)
    else:
        with czifile.CziFile(str(path)) as cf:
            arr = np.asarray(cf.asarray())
            raw_axes = getattr(cf, "axes", None)
            if isinstance(raw_axes, str):
                axes = raw_axes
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
    img = lif.get_image(0)
    dims = getattr(img, "dims", None)
    n_z = max(1, int(getattr(dims, "z", 1)))
    n_t = max(1, int(getattr(dims, "t", 1)))
    n_c = max(1, int(getattr(img, "channels", 1)))

    planes = []
    for t in range(n_t):
        z_planes = []
        for z in range(n_z):
            c_planes = []
            for c in range(n_c):
                frame = img.get_frame(z=z, t=t, c=c)
                c_planes.append(np.asarray(frame))
            z_planes.append(np.stack(c_planes, axis=0))
        planes.append(np.stack(z_planes, axis=0))
    arr = np.stack(planes, axis=0)  # (nT, nZ, nC, H, W)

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
        axes=["T", "Z", "C", "Y", "X"],
        pixel_sizes=pixel_sizes,
        unit="µm" if pixel_sizes is not None else None,
    )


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
]:
    """Extract dataset path, axes, pixel sizes, unit, channel names, time, levels, version from OME-NGFF attrs."""
    ome_root = attrs.get("ome") if isinstance(attrs.get("ome"), dict) else {}
    multiscales = attrs.get("multiscales")
    if not multiscales and ome_root:
        multiscales = ome_root.get("multiscales")

    ds_path: str | None = None
    axes_names: list[str] | None = None
    pixel_sizes: tuple[float | None, float | None, float | None] | None = None
    unit: str | None = None
    time_increment: float | None = None
    time_unit: str | None = None
    n_levels = 1
    ome_version: str | None = None

    if ome_root and ome_root.get("version") is not None:
        ome_version = str(ome_root["version"])

    if isinstance(multiscales, list) and multiscales:
        ms = multiscales[0]
        if ome_version is None and isinstance(ms, dict) and ms.get("version") is not None:
            ome_version = str(ms["version"])
        datasets = ms.get("datasets") or []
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
        raw_axes = ms.get("axes") or []
        if raw_axes:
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
                transforms = datasets[level].get("coordinateTransformations") or []
                for tr in transforms:
                    if isinstance(tr, dict) and tr.get("type") == "scale":
                        scale = tr.get("scale") or []
                        if len(scale) == len(axes_names):
                            scale_map = dict(zip(axes_names, scale))
                            px = _parse_positive_float(str(scale_map["X"])) if "X" in scale_map else None
                            py = _parse_positive_float(str(scale_map["Y"])) if "Y" in scale_map else None
                            pz = _parse_positive_float(str(scale_map["Z"])) if "Z" in scale_map else None
                            pt = _parse_positive_float(str(scale_map["T"])) if "T" in scale_map else None
                            if any(v is not None for v in (px, py, pz)):
                                pixel_sizes = (px, py, pz)
                                unit = axis_units.get("X") or axis_units.get("Y") or axis_units.get("Z") or "µm"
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
    )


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
    shape = tuple(int(d) for d in meta["shape"])
    chunk_shape = tuple(int(c) for c in meta["chunks"])
    dtype = np.dtype(meta["dtype"])
    order = str(meta.get("order", "C"))
    sep = str(meta.get("dimension_separator", "."))
    fill_val = _decode_zarr_fill_value(meta.get("fill_value", 0), dtype)

    compressor = meta.get("compressor")
    codec_id = compressor.get("id") if isinstance(compressor, dict) else None

    out = np.full(shape, fill_val, dtype=dtype)
    if not shape:
        chunk_file = arr_dir / "0"
        if chunk_file.is_file():
            buf = _decompress_bytes(chunk_file.read_bytes(), codec_id)
            return np.frombuffer(buf, dtype=dtype).reshape((), order=order).copy()
        return out

    counts = [max(1, math.ceil(s / c)) for s, c in zip(shape, chunk_shape)]
    for idx in itertools.product(*(range(n) for n in counts)):
        rel = sep.join(str(k) for k in idx)
        chunk_file = arr_dir.joinpath(*rel.split("/")) if "/" in rel else arr_dir / rel
        if not chunk_file.is_file():
            continue
        raw = _decompress_bytes(chunk_file.read_bytes(), codec_id)
        chunk_arr = np.frombuffer(raw, dtype=dtype).reshape(chunk_shape, order=order)
        slices = tuple(slice(k * c, min((k + 1) * c, s)) for k, c, s in zip(idx, chunk_shape, shape))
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


def _decode_v3_chunk(
    raw: bytes,
    codecs: list[dict[str, Any]],
    chunk_shape: tuple[int, ...],
    base_dtype: np.dtype,
) -> np.ndarray:
    data: Any = raw
    array_dtype = base_dtype
    transpose_order: list[int] | None = None

    for codec in reversed(codecs):
        name = str(codec.get("name", "")).lower()
        cfg = codec.get("configuration") or {}
        if name in ("gzip", "zlib", "bz2", "lzma"):
            data = _decompress_bytes(data, name)
        elif name == "bytes":
            endian = str(cfg.get("endian", "little")).lower()
            if array_dtype.itemsize > 1:
                order_char = "<" if endian == "little" else ">"
                array_dtype = array_dtype.newbyteorder(order_char)
        elif name == "transpose":
            order_cfg = cfg.get("order")
            if isinstance(order_cfg, list):
                transpose_order = [int(x) for x in order_cfg]
        else:
            raise ValueError(f"Unsupported pure-Python Zarr v3 codec: {name!r}")

    if isinstance(data, (bytes, bytearray, memoryview)):
        arr = np.frombuffer(data, dtype=array_dtype).reshape(chunk_shape)
    else:
        arr = np.asarray(data, dtype=array_dtype).reshape(chunk_shape)

    if transpose_order is not None and len(transpose_order) == arr.ndim:
        inv_perm = [0] * len(transpose_order)
        for i, axis in enumerate(transpose_order):
            inv_perm[axis] = i
        arr = np.transpose(arr, inv_perm)
    return arr


def _read_pure_zarr_v3_array(arr_dir: pathlib.Path) -> np.ndarray:
    meta = json.loads((arr_dir / "zarr.json").read_text(encoding="utf-8"))
    if meta.get("node_type") != "array":
        raise ValueError(f"{arr_dir}: expected Zarr v3 array node, got {meta.get('node_type')!r}")
    shape = tuple(int(d) for d in meta["shape"])
    dtype = _zarr_v3_dtype(meta["data_type"])
    chunk_shape = tuple(int(c) for c in meta["chunk_grid"]["configuration"]["chunk_shape"])
    encoding = meta.get("chunk_key_encoding") or {"name": "default", "configuration": {"separator": "/"}}
    enc_name = str(encoding.get("name", "default")).lower()
    enc_cfg = encoding.get("configuration") or {}
    sep = str(enc_cfg.get("separator", "/" if enc_name == "default" else "."))
    fill_val = _decode_zarr_fill_value(meta.get("fill_value", 0), dtype)
    codecs = meta.get("codecs") or [{"name": "bytes", "configuration": {"endian": "little"}}]

    native_dtype = dtype.newbyteorder("=")
    out = np.full(shape, fill_val, dtype=native_dtype)

    if not shape:
        rel = "c" if enc_name == "default" else "0"
        chunk_file = arr_dir / rel
        if chunk_file.is_file():
            arr = _decode_v3_chunk(chunk_file.read_bytes(), codecs, (), dtype)
            return np.asarray(arr, dtype=native_dtype).copy()
        return out

    counts = [max(1, math.ceil(s / c)) for s, c in zip(shape, chunk_shape)]
    for idx in itertools.product(*(range(n) for n in counts)):
        if enc_name == "default":
            parts = ["c"] + [str(k) for k in idx]
            rel = sep.join(parts)
        else:
            rel = sep.join(str(k) for k in idx)
        chunk_file = arr_dir.joinpath(*rel.split("/")) if "/" in rel else arr_dir / rel
        if not chunk_file.is_file():
            continue
        chunk_arr = _decode_v3_chunk(chunk_file.read_bytes(), codecs, chunk_shape, dtype)
        slices = tuple(slice(k * c, min((k + 1) * c, s)) for k, c, s in zip(idx, chunk_shape, shape))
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


def open_zarr(path: str | os.PathLike[str], level: int = 0) -> ImagePlus:
    """Open an OME-NGFF v0.4 / v0.5 `.ome.zarr` / `.zarr` store cleanly (pure-Python or via `zarr`)."""
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")

    path = pathlib.Path(path)

    if path.is_dir() and (path / "zarr.json").is_file():
        root_meta = json.loads((path / "zarr.json").read_text(encoding="utf-8"))
        node_type = root_meta.get("node_type")
        attrs = root_meta.get("attributes") or {}
        if node_type == "array":
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {path.name}")
            ds_path, axes_names, pixel_sizes, unit, channel_names, time_inc, time_unit, _, _ = (
                _extract_ngff_metadata(attrs, level=0)
            )
            arr = _read_pure_zarr_v3_array(path)
        else:
            ds_path, axes_names, pixel_sizes, unit, channel_names, time_inc, time_unit, _, _ = (
                _extract_ngff_metadata(attrs, level=level_int)
            )
            if ds_path is not None:
                arr_dir = path / ds_path
            else:
                children = _discover_zarr_level_dirs(path, 3)
                if not children:
                    raise ValueError(f"{path.name}: Zarr v3 group contains no arrays")
                if level_int >= len(children):
                    raise ValueError(
                        f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(children) - 1})"
                    )
                arr_dir = children[level_int]
            arr = _read_pure_zarr_v3_array(arr_dir)

        imp = array_to_image_plus(
            path.name,
            arr,
            path=path,
            axes=axes_names,
            pixel_sizes=pixel_sizes,
            unit=unit,
            channel_names=channel_names,
        )
        if time_inc is not None and time_inc > 0.0:
            imp.calibration.frame_interval = time_inc
            if time_unit:
                imp.calibration.set_time_unit(time_unit)
        return imp

    if path.is_dir() and ((path / ".zgroup").is_file() or (path / ".zarray").is_file()):
        if (path / ".zarray").is_file():
            if level_int != 0:
                raise ValueError(f"Requested level {level_int} on single Zarr array {path.name}")
            attrs = (
                json.loads((path / ".zattrs").read_text(encoding="utf-8"))
                if (path / ".zattrs").is_file()
                else {}
            )
            _, axes_names, pixel_sizes, unit, channel_names, time_inc, time_unit, _, _ = (
                _extract_ngff_metadata(attrs, level=0)
            )
            arr = _read_pure_zarr_v2_array(path)
            imp = array_to_image_plus(
                path.name,
                arr,
                path=path,
                axes=axes_names,
                pixel_sizes=pixel_sizes,
                unit=unit,
                channel_names=channel_names,
            )
            if time_inc is not None and time_inc > 0.0:
                imp.calibration.frame_interval = time_inc
                if time_unit:
                    imp.calibration.set_time_unit(time_unit)
            return imp

        attrs = (
            json.loads((path / ".zattrs").read_text(encoding="utf-8"))
            if (path / ".zattrs").is_file()
            else {}
        )
        ds_path, axes_names, pixel_sizes, unit, channel_names, time_inc, time_unit, _, _ = (
            _extract_ngff_metadata(attrs, level=level_int)
        )
        arr_dir: pathlib.Path | None = None
        if ds_path is not None and (path / ds_path / ".zarray").is_file():
            arr_dir = path / ds_path
        elif ds_path is None:
            children = _discover_zarr_level_dirs(path, 2)
            if children:
                if level_int >= len(children):
                    raise ValueError(
                        f"Requested OME-Zarr pyramid level {level_int} is out of range (0..{len(children) - 1})"
                    )
                arr_dir = children[level_int]

        if arr_dir is not None:
            arr = _read_pure_zarr_v2_array(arr_dir)
            imp = array_to_image_plus(
                path.name,
                arr,
                path=path,
                axes=axes_names,
                pixel_sizes=pixel_sizes,
                unit=unit,
                channel_names=channel_names,
            )
            if time_inc is not None and time_inc > 0.0:
                imp.calibration.frame_interval = time_inc
                if time_unit:
                    imp.calibration.set_time_unit(time_unit)
            return imp

    try:
        zarr = importlib.import_module("zarr")
    except ImportError as exc:
        raise _missing_format_error(".ome.zarr / .zarr", "zarr", "zarr") from exc

    root = zarr.open(str(path), mode="r")
    attrs = dict(getattr(root, "attrs", {}) or {})
    ds_path, axes_names, pixel_sizes, unit, channel_names, time_inc, time_unit, _, _ = (
        _extract_ngff_metadata(attrs, level=level_int)
    )

    if ds_path is not None:
        arr = np.asarray(root[ds_path])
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

    imp = array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes_names,
        pixel_sizes=pixel_sizes,
        unit=unit,
        channel_names=channel_names,
    )
    if time_inc is not None and time_inc > 0.0:
        imp.calibration.frame_interval = time_inc
        if time_unit:
            imp.calibration.set_time_unit(time_unit)
    return imp


# --------------------------------------------------------------------------
# HandleExtraFileTypes dispatcher & idempotent registration
# --------------------------------------------------------------------------
def open_extra(path: str | os.PathLike[str]) -> ImagePlus | None:
    """Dispatch non-IJ1 scientific & microscope image formats; return `None` if unclaimed."""
    p = pathlib.Path(path)
    lower = p.name.lower()

    if lower.endswith((".npy", ".npz")):
        return open_numpy(p)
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
        for ax, size in zip(axes.upper(), shape):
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
        node_type = root_meta.get("node_type")
        attrs = root_meta.get("attributes") or {}
        ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver = (
            _extract_ngff_metadata(attrs, level=0)
        )
        if node_type == "array":
            arr_meta = root_meta
            n_levels = 1
        else:
            if ds_path is not None and (p / ds_path / "zarr.json").is_file():
                arr_dir = p / ds_path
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
        shape = [int(d) for d in arr_meta["shape"]] if arr_meta else None
        dtype = str(_zarr_v3_dtype(arr_meta["data_type"]).name) if arr_meta else None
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
        ds_path, axes_list, pixel_sizes, unit, channel_names, time_inc, time_unit, n_levels, ome_ver = (
            _extract_ngff_metadata(attrs, level=0)
        )
        if (p / ".zarray").is_file():
            arr_meta = json.loads((p / ".zarray").read_text(encoding="utf-8"))
            n_levels = 1
        else:
            if ds_path is not None and (p / ds_path / ".zarray").is_file():
                arr_dir = p / ds_path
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
        shape = [int(d) for d in arr_meta["shape"]] if arr_meta else None
        dtype = str(np.dtype(arr_meta["dtype"]).name) if arr_meta else None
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
    return {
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
                    ch_names = [
                        child.attrib.get("Name")
                        for child in pixels
                        if _local_tag(child.tag) == "Channel"
                    ]
                    if ch_names and any(ch_names):
                        channels = [
                            str(name) if name else f"Channel {i + 1}"
                            for i, name in enumerate(ch_names)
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
                spacing = _parse_positive_float(str(abs(float(ij_props["spacing"])))) if "spacing" in ij_props else None
                if spacing is not None:
                    pz = spacing
                finterval = _parse_positive_float(ij_props.get("finterval"))
                if finterval is not None:
                    pt = finterval
                if "unit" in ij_props and ij_props["unit"]:
                    unit = _normalize_unit(ij_props["unit"])
                if "tunit" in ij_props and ij_props["tunit"]:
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

        return {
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


def _inspect_numpy_metadata(p: pathlib.Path) -> dict[str, Any]:
    lower = p.name.lower()
    if lower.endswith(".npy"):
        arr = np.load(str(p), mmap_mode="r", allow_pickle=False)
        shape = [int(d) for d in arr.shape]
        dtype = str(arr.dtype.name)
        fmt = "NPY"
    else:
        with np.load(str(p), allow_pickle=False) as archive:
            if not archive.files:
                raise ValueError(f"{p.name}: NPZ archive contains no arrays")
            arr = archive[archive.files[0]]
            shape = [int(d) for d in arr.shape]
            dtype = str(arr.dtype.name)
        fmt = "NPZ"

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
        "voxel_size": {"x": None, "y": None, "z": None, "t": None},
        "unit": None,
        "time_unit": None,
        "channels": None,
        "pyramid_levels": 1,
        "ome_zarr_version": None,
        "zarr_format": None,
        "size_bytes": _path_size_bytes(p),
    }


def inspect_metadata(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Inspect image or OME-Zarr store metadata without opening a GUI or loading full pixels.

    Supports TIFF / OME-TIFF, OME-Zarr (v0.4 & v0.5), PNG, JPEG, GIF, BMP, WebP, AVI,
    DICOM, FITS, and NPY/NPZ, returning a clean JSON-serializable metadata dictionary.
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
