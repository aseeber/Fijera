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

import importlib
import os
import pathlib
import xml.etree.ElementTree as ET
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


def _extract_ngff_metadata(attrs: dict[str, Any]) -> tuple[str | None, list[str] | None, tuple[float | None, float | None, float | None] | None, str | None, list[str | None] | None]:
    """Extract dataset path, axes, pixel sizes, unit, and channel names from OME-NGFF attrs."""
    multiscales = attrs.get("multiscales")
    if not multiscales and isinstance(attrs.get("ome"), dict):
        multiscales = attrs["ome"].get("multiscales")

    ds_path: str | None = None
    axes_names: list[str] | None = None
    pixel_sizes = None
    unit: str | None = None

    if isinstance(multiscales, list) and multiscales:
        ms = multiscales[0]
        datasets = ms.get("datasets") or []
        if datasets and isinstance(datasets[0], dict):
            ds_path = datasets[0].get("path")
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
            if datasets and isinstance(datasets[0], dict):
                transforms = datasets[0].get("coordinateTransformations") or []
                for tr in transforms:
                    if isinstance(tr, dict) and tr.get("type") == "scale":
                        scale = tr.get("scale") or []
                        if len(scale) == len(axes_names):
                            scale_map = dict(zip(axes_names, scale))
                            px = _parse_positive_float(str(scale_map["X"])) if "X" in scale_map else None
                            py = _parse_positive_float(str(scale_map["Y"])) if "Y" in scale_map else None
                            pz = _parse_positive_float(str(scale_map["Z"])) if "Z" in scale_map else None
                            if any(v is not None for v in (px, py, pz)):
                                pixel_sizes = (px, py, pz)
                                unit = axis_units.get("X") or axis_units.get("Y") or axis_units.get("Z") or "µm"
                        break

    channel_names: list[str | None] | None = None
    omero = attrs.get("omero")
    if isinstance(omero, dict) and isinstance(omero.get("channels"), list):
        channel_names = [
            ch.get("label") if isinstance(ch, dict) else None
            for ch in omero["channels"]
        ]

    return ds_path, axes_names, pixel_sizes, unit, channel_names


def open_zarr(path: pathlib.Path) -> ImagePlus:
    """Open an OME-NGFF `.ome.zarr` / `.zarr` store via the optional `zarr` package."""
    try:
        zarr = importlib.import_module("zarr")
    except ImportError as exc:
        raise _missing_format_error(".ome.zarr / .zarr", "zarr", "zarr") from exc

    path = pathlib.Path(path)
    root = zarr.open(str(path), mode="r")
    attrs = dict(getattr(root, "attrs", {}) or {})
    ds_path, axes_names, pixel_sizes, unit, channel_names = _extract_ngff_metadata(attrs)

    if ds_path is not None:
        arr = np.asarray(root[ds_path])
    elif hasattr(root, "shape") and hasattr(root, "dtype"):
        arr = np.asarray(root)
    elif hasattr(root, "keys"):
        keys = list(root.keys())
        if not keys:
            raise ValueError(f"{path.name}: Zarr group contains no arrays")
        first_key = "0" if "0" in keys else keys[0]
        arr = np.asarray(root[first_key])
    else:
        arr = np.asarray(root)

    return array_to_image_plus(
        path.name,
        arr,
        path=path,
        axes=axes_names,
        pixel_sizes=pixel_sizes,
        unit=unit,
        channel_names=channel_names,
    )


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
