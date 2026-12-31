"""NOT A TRANSCRIPTION — Layer-B headless folder batch runner (`pyfiji.ext.batch`, ADR 0023).

Discovers microscopy files in a directory using deterministic sorted globs and runs an
ImageJ `.ijm` macro, `--eval` macro snippet, `.py` Python script, or registered menu
command headlessly across each file without touching Qt or `PySide6`.
"""
from __future__ import annotations

import concurrent.futures
import csv
import fnmatch
import gzip
import hashlib
import inspect
import json
import math
import multiprocessing
import os
import pathlib
import pickle
import struct
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import numpy as np
import tifffile

from pyfiji import api, ext
from pyfiji.ext.readers import _ome_tiff_ifds, _safe_parse_xml
from pyfiji.ij1 import analyzer, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, DTYPE, GRAY16, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
from pyfiji.ij1.macro_runner import MACRO_CHARSET, Macro_Runner
from pyfiji.ij1.window_manager import WindowManager

__all__ = [
    "discover_files",
    "format_batch_text",
    "run_batch_folder",
]

_TEMP_SUFFIXES: tuple[str, ...] = (".tmp", ".part", ".swp", ".crdownload")
_ZARR_SUFFIXES: tuple[str, ...] = (".ome.zarr", ".zarr")
_COMPOUND_SUFFIXES: tuple[str, ...] = (".ome.tiff", ".ome.tif", ".ome.zarr", ".fits.gz", ".fts.gz")

_OUTPUT_FORMAT_ALIASES: dict[str, str] = {
    "ome-zarr": "ome-zarr",
    "ome_zarr": "ome-zarr",
    "zarr": "ome-zarr",
    ".ome.zarr": "ome-zarr",
    ".zarr": "ome-zarr",
    "ome-tiff": "ome-tiff",
    "ome_tiff": "ome-tiff",
    "ome-tif": "ome-tiff",
    "ome_tif": "ome-tiff",
    ".ome.tif": "ome-tiff",
    ".ome.tiff": "ome-tiff",
    "tiff": "tiff",
    "tif": "tiff",
    ".tif": "tiff",
    ".tiff": "tiff",
    "png": "png",
    ".png": "png",
}

_OUTPUT_FORMAT_EXT: dict[str, str] = {
    "ome-zarr": ".ome.zarr",
    "ome-tiff": ".ome.tif",
    "tiff": ".tif",
    "png": ".png",
    "jpeg": ".jpg",
    "nifti": ".nii",
    "mrc": ".mrc",
    "nrrd": ".nrrd",
}

_IJ_FILE_FORMATS = {"tiff": "Tiff", "png": "PNG", "jpeg": "Jpeg"}


def _normalize_output_format(output_format: str | None) -> str | None:
    if output_format is None:
        return None
    if not isinstance(output_format, str):
        raise ValueError(f"Unsupported output_format: {output_format!r}")
    key = output_format.strip().lower()
    if not key:
        return None
    if key not in _OUTPUT_FORMAT_ALIASES:
        raise ValueError(
            f"Unsupported output_format: {output_format!r}. "
            "Expected one of: ome-zarr, ome-tiff, tiff, png."
        )
    return _OUTPUT_FORMAT_ALIASES[key]


def _strip_image_suffix(name: str) -> str:
    lower = name.lower()
    for compound in _COMPOUND_SUFFIXES:
        if lower.endswith(compound):
            return name[: -len(compound)]
    return pathlib.Path(name).stem


def _plan_target_output(
    file_path: pathlib.Path,
    resolved_input: pathlib.Path,
    resolved_out: pathlib.Path | None,
    norm_format: str | None,
    *,
    scene_suffix: str | None = None,
) -> pathlib.Path | None:
    if resolved_out is None:
        return None
    try:
        rel = file_path.relative_to(resolved_input)
    except ValueError:
        rel = pathlib.Path(file_path.name)
    if norm_format is None:
        if scene_suffix:
            stem = _strip_image_suffix(file_path.name)
            ext_part = file_path.name[len(stem) :]
            target_name = f"{stem}{scene_suffix}{ext_part}"
        else:
            target_name = file_path.name
    else:
        stem = _strip_image_suffix(file_path.name)
        suffix = scene_suffix or ""
        target_name = f"{stem}{suffix}{_OUTPUT_FORMAT_EXT[norm_format]}"
    parent_rel = rel.parent
    if str(parent_rel) in ("", "."):
        return resolved_out / target_name
    return resolved_out / parent_rel / target_name


def _is_hidden_or_temp(rel_path: pathlib.Path) -> bool:
    """Return True if any relative path component is hidden or a temporary file."""
    for part in rel_path.parts:
        if part.startswith("."):
            return True
    name = rel_path.name
    lower = name.lower()
    if name.startswith("~$") or name.endswith("~"):
        return True
    return lower.endswith(_TEMP_SUFFIXES)


def _is_batch_target(path: pathlib.Path) -> bool:
    """Return True for regular files and directory-backed Zarr stores."""
    if path.is_file():
        return True
    if path.is_dir() and path.name.lower().endswith(_ZARR_SUFFIXES):
        return True
    return False


def discover_files(
    input_dir: str | os.PathLike[str],
    pattern: str = "*.tif*",
    *,
    recursive: bool = False,
    exclude_dirs: Iterable[str | os.PathLike[str]] | None = None,
) -> list[pathlib.Path]:
    """Return a deterministic sorted list of matching files inside `input_dir`.

    Supports comma-separated glob patterns (for example `"*.tif,*.tiff,*.ome.tif,*.npy"`),
    optional recursive traversal (`rglob`), deduplication across overlapping patterns,
    and filtering of hidden or temporary files. Zarr stores (`.zarr` / `.ome.zarr`) are
    matched as one target and never descended into; `exclude_dirs` names further directory
    trees (for example an `out_dir` nested under `input_dir`) that discovery must skip.
    """
    root = pathlib.Path(input_dir)
    if not root.exists():
        raise FileNotFoundError(f"Input directory does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {root}")

    patterns = [p.strip() for p in str(pattern).split(",") if p.strip()]
    if not patterns:
        raise ValueError("pattern must contain at least one non-empty glob")

    excluded = [pathlib.Path(d).resolve() for d in (exclude_dirs or ())]

    seen: dict[str, pathlib.Path] = {}
    for pat in patterns:
        if "/" not in pat and "\\" not in pat:
            pat_low = pat.lower()
            raw_iter = root.rglob("*") if recursive else root.iterdir()
            iterator = (
                p for p in raw_iter
                if fnmatch.fnmatchcase(p.name.lower(), pat_low)
            )
        else:
            iterator = root.rglob(pat) if recursive else root.glob(pat)
        for candidate in iterator:
            if not _is_batch_target(candidate):
                continue
            try:
                rel = candidate.relative_to(root)
            except ValueError:
                continue
            if _is_hidden_or_temp(rel):
                continue
            if any(part.lower().endswith(_ZARR_SUFFIXES) for part in rel.parts[:-1]):
                continue
            resolved_candidate = candidate.resolve()
            if any(resolved_candidate.is_relative_to(ex) for ex in excluded):
                continue
            dedup_key = os.path.normcase(str(resolved_candidate))
            if dedup_key not in seen:
                seen[dedup_key] = candidate

    return sorted(seen.values(), key=lambda p: p.relative_to(root).as_posix())


def _zarr_store_is_complete(store: pathlib.Path) -> bool:
    """True for an OME-Zarr store with root and level-0 metadata (v2 or v3 layout)."""
    from pyfiji.ext.zarr_writer import _read_json_dict, _read_zarr_marker, _zarr_markers

    if not store.is_dir():
        return False
    markers = _zarr_markers(store)
    if len(markers) != 1:
        return False
    root = _read_zarr_marker(markers[0])
    if root is None:
        return False
    if root["zarr_format"] == 3:
        attrs = root.get("attributes")
        if root["node_type"] != "group" or not isinstance(attrs, dict):
            return False
        ome = attrs.get("ome")
        level = _read_zarr_marker(store / "0" / "zarr.json")
        if level is None or level["node_type"] != "array":
            return False
    else:
        if markers[0].name != ".zgroup" or _read_zarr_marker(store / "0" / ".zarray") is None:
            return False
        ome = _read_json_dict(store / ".zattrs")
    scales = ome.get("multiscales") if isinstance(ome, dict) else None
    return isinstance(scales, list) and bool(scales) and isinstance(scales[0], dict)


def _target_is_complete(target: pathlib.Path) -> bool:
    """Check export headers and payload bounds without loading the image into memory."""
    try:
        if target.is_symlink():
            return False
        if target.is_dir():
            return target.name.lower().endswith(_ZARR_SUFFIXES) and _zarr_store_is_complete(target)
        if not target.is_file() or target.name.lower().endswith(_ZARR_SUFFIXES):
            return False
        size = target.stat().st_size
        if size == 0:
            return False
        suffix = target.suffix.lower()
        if suffix in (".tif", ".tiff"):
            with tifffile.TiffFile(target) as tif:
                if not tif.pages:
                    return False
                for page in tif.pages:
                    if not page.dataoffsets or any(
                        offset <= 0 or count <= 0 or offset + count > size
                        for offset, count in zip(page.dataoffsets, page.databytecounts, strict=True)
                    ):
                        return False
            return True
        if suffix == ".png":
            with target.open("rb") as fh:
                if fh.read(16) != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
                    return False
                fh.seek(-12, os.SEEK_END)
                return size > 45 and fh.read() == b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
        if suffix in (".jpg", ".jpeg"):
            with target.open("rb") as fh:
                if fh.read(2) != b"\xff\xd8":
                    return False
                fh.seek(-2, os.SEEK_END)
                return size > 4 and fh.read() == b"\xff\xd9"
        if suffix == ".nii" or target.name.lower().endswith(".nii.gz"):
            with gzip.open(target, "rb") if suffix == ".gz" else target.open("rb") as nifti:
                header = nifti.read(353)
                return len(header) == 353 and header[344:348] == b"n+1\x00"
        if suffix in (".mrc", ".map"):
            with target.open("rb") as fh:
                fh.seek(208)
                return size > 1024 and fh.read(4) == b"MAP "
        if suffix == ".nrrd":
            with target.open("rb") as fh:
                return size > 8 and fh.read(7) == b"NRRD000"
        return True
    except (OSError, EOFError, ValueError, IndexError, struct.error, tifffile.TiffFileError):
        return False


@contextmanager
def _staged_file(target: pathlib.Path, suffix: str) -> Iterator[pathlib.Path]:
    """Reserve a unique sibling and close its handle before handing it to a writer."""
    with tempfile.NamedTemporaryFile(
        dir=target.parent, prefix=".fijera-", suffix=suffix, delete=False
    ) as fh:
        staged = pathlib.Path(fh.name)
    try:
        yield staged
    finally:
        staged.unlink(missing_ok=True)


def _verify_payload_size(stream: Any, expected: int) -> None:
    """Read through EOF, including gzip checksums, without allocating a second volume."""
    remaining = expected
    while remaining > 0:
        block = stream.read(min(remaining, 1024 * 1024))
        if not block:
            raise ValueError(f"Truncated pixel payload, expected {expected} bytes")
        remaining -= len(block)
    if stream.read(1):
        raise ValueError(f"Pixel payload exceeds {expected} bytes")


def _verify_staged_volume(staged: pathlib.Path, imp: ImagePlus, fmt: str, dtype: np.dtype) -> None:
    from pyfiji.ext.readers import _parse_mrc_header, _parse_nifti_header, _parse_nrrd_header

    expected: tuple[int, ...] = (imp.width, imp.height, imp.n_slices, imp.n_frames, imp.n_channels)
    actual: tuple[int, ...]
    with gzip.open(staged, "rb") if staged.suffix == ".gz" else staged.open("rb") as fh:
        if fmt == "nrrd":
            meta = _parse_nrrd_header(fh, staged.name)
            if meta["data_file"] or meta["encoding"] not in ("raw", "gzip", "gz"):
                raise ValueError("Expected an embedded raw or gzip NRRD payload")
            dims = dict(zip(meta["axes"], meta["np_shape"], strict=True))
            if len(dims) != meta["ndim"] or not {"X", "Y"} <= dims.keys():
                raise ValueError("Invalid NRRD axes")
            actual = tuple(dims.get(axis, 1) for axis in "XYZTCS")
            expected = (*expected, 3 if imp.image_type == COLOR_RGB else 1)
        elif fmt == "nifti":
            meta = _parse_nifti_header(fh.read(348), staged.name)
            actual = tuple(meta["dims_raw"]) + (1,) * (5 - meta["ndim"])
            fh.seek(meta["vox_offset"])
        else:
            meta = _parse_mrc_header(fh.read(1024), staged.name)
            actual = (meta["nx"], meta["ny"], meta["nz"])
            # The MRC writer stores a time series as sections and promotes uint8 to mode 6.
            expected = (imp.width, imp.height, imp.stack_size())
            if dtype == np.uint8:
                dtype = np.dtype(np.uint16)
            fh.seek(meta["nsymbt"], os.SEEK_CUR)
        if actual != expected or meta["dtype"].newbyteorder("=") != dtype:
            raise ValueError(f"Volume is {actual} {meta['dtype']}, expected {expected} {dtype}")
        size = math.prod(expected) * dtype.itemsize
        if fmt == "nrrd" and meta["encoding"] in ("gzip", "gz"):
            with gzip.GzipFile(fileobj=fh, mode="rb") as payload:
                _verify_payload_size(payload, size)
        else:
            _verify_payload_size(fh, size)


def _verify_staged_export(staged: pathlib.Path, imp: ImagePlus, fmt: str) -> None:
    """Check the writer's payload against the image before publishing it."""
    if fmt in ("png", "jpeg"):
        from PIL import Image

        with Image.open(staged) as image:
            image.load()
            if image.format != fmt.upper() or image.size != (imp.width, imp.height):
                raise ValueError(f"Expected {fmt.upper()} size {(imp.width, imp.height)}, got {image.format} {image.size}")
        return

    rgb = imp.image_type == COLOR_RGB
    dtype = np.dtype(np.uint8 if rgb else DTYPE[imp.image_type])
    if fmt in ("nrrd", "nifti", "mrc"):
        _verify_staged_volume(staged, imp, fmt, dtype)
        return
    if fmt not in ("tiff", "ome-tiff"):
        return
    expected = imp.stack_size()
    # IJ's TIFF encoder packs the three labeled 16-bit composite planes into one RGB48 IFD.
    rgb48 = (
        fmt == "tiff" and imp.image_type == GRAY16 and imp.composite
        and expected == 3 and imp.slice_label(1) == "Red"
    )
    if rgb48:
        expected = 1
    shape = (imp.height, imp.width, 3) if rgb or rgb48 else (imp.height, imp.width)
    with tifffile.TiffFile(staged) as tif:
        # Count physical IFDs before consulting series metadata. A truncated chain can
        # still expose a perfectly readable first page or a synthetic ImageJ stack.
        offsets = set()
        for page in tif.pages:
            plane = page.asarray()
            if plane.shape != shape:
                raise ValueError(f"TIFF plane {page.index} has shape {plane.shape}, expected {shape}")
            if plane.dtype != dtype or page.dtype != dtype:
                raise ValueError(f"TIFF plane {page.index} has dtype {plane.dtype}, expected {dtype}")
            del plane
            offsets.add(page.offset)
        if len(offsets) != expected:
            raise ValueError(f"TIFF has {len(offsets)} decoded planes, expected {expected}")
        if fmt == "ome-tiff":
            description = tif.pages[0].tags.get("ImageDescription")
            if description is None or description.valueoffset + description.count > staged.stat().st_size:
                raise ValueError("Missing or truncated OME-XML description")
            try:
                root = _safe_parse_xml(tif.ome_metadata or tif.pages[0].description)
            except (ET.ParseError, ValueError) as exc:
                raise ValueError(f"Invalid OME-XML: {exc}") from exc
            pixels = root.findall("./{*}Image/{*}Pixels")
            if root.tag.rsplit("}", 1)[-1] != "OME" or len(pixels) != 1:
                raise ValueError("Expected one OME-XML Image with Pixels metadata")
            pixel_type = "float" if dtype == np.float32 else dtype.name
            if pixels[0].get("Type") != pixel_type:
                raise ValueError(f"OME-XML Type is {pixels[0].get('Type')!r}, expected {pixel_type}")
            # The OME writer flattens packed RGB channels into Z and stores three samples.
            sizes = {
                "SizeX": imp.width, "SizeY": imp.height, "SizeT": imp.n_frames,
                "SizeC": 3 if rgb else imp.n_channels,
                "SizeZ": imp.n_slices * imp.n_channels if rgb else imp.n_slices,
            }
            for key, size in sizes.items():
                actual = pixels[0].get(key)
                if actual != str(size):
                    raise ValueError(f"OME-XML {key} is {actual!r}, expected {size}")
            # Even an empty run must reference a real page. Resolve the remaining
            # mapping before tifffile can fall back to a generic series.
            for run in pixels[0].findall("./{*}TiffData"):
                if not 0 <= int(run.get("IFD", "0")) < len(tif.pages):
                    raise ValueError("OME TiffData IFD is outside the TIFF page range")
            ifds = _ome_tiff_ifds(
                pixels[0], len(tif.pages), packed_rgb=rgb,
                root_uuid=root.get("UUID"), file_name=staged.name,
            )
            if ifds is None or ifds.size != expected:
                raise ValueError("OME TiffData does not cover the expected planes")
        # Series can contain missing or repeated references even when the IFDs
        # themselves decode. Check coverage without materializing an entire stack.
        for series in tif.series:
            for reference in series:
                if reference is None or reference.offset not in offsets:
                    raise ValueError("TIFF series contains a missing or duplicate plane")
                offsets.remove(reference.offset)
        if offsets:
            raise ValueError("TIFF series omits decoded planes")


def _export_image_file(
    imp: ImagePlus,
    target: pathlib.Path,
    fmt: str,
    *,
    overwrite: bool,
    replace_empty_dir: bool = False,
) -> None:
    """Stage file-based batch and single-image exports using each writer's native suffix."""
    suffix = _OUTPUT_FORMAT_EXT[fmt]
    if fmt == "nifti" and target.name.lower().endswith(".nii.gz"):
        suffix = ".nii.gz"
    with _staged_file(target, suffix) as staged:
        if fmt == "ome-tiff":
            api.save_ome_tiff(imp, staged)
        elif fmt in _IJ_FILE_FORMATS:
            IJ.save_as(imp, _IJ_FILE_FORMATS[fmt], str(staged))
        elif fmt == "nifti":
            api.save_nifti(imp, staged)
        elif fmt == "mrc":
            api.save_mrc(imp, staged)
        elif fmt == "nrrd":
            api.save_nrrd(imp, staged)
        _check_ij_abort_or_error()
        if not _target_is_complete(staged):
            raise RuntimeError(f"Export produced no complete output at {target}")
        try:
            _verify_staged_export(staged, imp, fmt)
        except Exception as exc:
            raise RuntimeError(f"Invalid staged {fmt} export for {target}: {exc}") from exc

        if not overwrite:
            # Exclusive publication also protects files created after the CLI's initial check.
            if os.name == "nt":
                os.rename(staged, target)
            else:
                os.link(staged, target)
            return
        if target.is_symlink():
            raise ValueError(f"Refusing to overwrite a symbolic link: {target}")
        if target.is_dir():
            if not replace_empty_dir:
                raise IsADirectoryError(f"Refusing to overwrite directory with a file: {target}")
            target.rmdir()  # Only succeeds if still empty.
        os.replace(staged, target)


def _validate_batch_plan(
    protected_inputs: list[pathlib.Path],
    resolved_input: pathlib.Path,
    resolved_out: pathlib.Path | None,
    norm_format: str | None,
    *,
    work_items: list[tuple[pathlib.Path, int | str | None, str | None, str | None]],
    artifacts: Mapping[str, str | os.PathLike[str] | None],
) -> list[pathlib.Path | None]:
    """Plan targets once and reject aliases before any output is created."""
    inputs = {str(fp.resolve()).casefold() for fp in protected_inputs}
    owners: dict[str, str] = {}
    targets: list[pathlib.Path | None] = []
    for file_path, sc, _sc_name, sc_suffix in work_items:
        target = _plan_target_output(
            file_path, resolved_input, resolved_out, norm_format, scene_suffix=sc_suffix
        )
        targets.append(target)
        if target is None:
            continue
        resolved = target.resolve()
        key = str(resolved).casefold()
        if key in inputs or any(str(parent).casefold() in inputs for parent in resolved.parents):
            if key == str(file_path.resolve()).casefold():
                raise ValueError(f"Output path would overwrite its own input: {file_path}")
            raise ValueError(f"Output path would overwrite another input: {target}")
        if resolved.is_file() and resolved.stat().st_nlink > 1 and any(
            resolved.samefile(fp) for fp in protected_inputs
        ):
            raise ValueError(f"Output path aliases a batch input: {target}")
        owner_label = f"{file_path}[scene={sc}]" if sc is not None else str(file_path)
        if key in owners:
            raise ValueError(
                f"Output path collision: {owners[key]} and {owner_label} both map to {target}"
            )
        owners[key] = owner_label

    # Replacing a store also removes any program files kept inside it.
    if norm_format == "ome-zarr":
        for fp in protected_inputs:
            if any(str(parent).casefold() in owners for parent in fp.resolve().parents):
                raise ValueError(f"Output store would overwrite a batch input: {fp}")

    shared_files: dict[tuple[int, int], str] = {}
    for label, path in artifacts.items():
        if path is None:
            continue
        artifact = pathlib.Path(path).resolve()
        # A directory-backed image also owns the files below its root.
        for candidate in (artifact, *artifact.parents):
            key = str(candidate).casefold()
            if key in inputs:
                raise ValueError(f"{label} aliases a batch input: {artifact}")
            if key in owners:
                raise ValueError(f"{label} path collision with output for {owners[key]}: {artifact}")
        # resolve() follows symlinks but two hard links still have different names.
        if artifact.is_file():
            stat = artifact.stat()
            if stat.st_nlink > 1:
                identity = stat.st_dev, stat.st_ino
                if identity in shared_files:
                    raise ValueError(f"{label} aliases {shared_files[identity]}: {artifact}")
                shared_files[identity] = label
                if any(artifact.samefile(fp) for fp in protected_inputs):
                    raise ValueError(f"{label} aliases a batch input: {artifact}")
                if any(p is not None and p.exists() and artifact.samefile(p) for p in targets):
                    raise ValueError(f"{label} aliases an image output: {artifact}")
        owners[str(artifact).casefold()] = label
    return targets


def _format_macro_kv(key: str, value: str) -> str:
    if " " in value or "\t" in value:
        return f"{key}='{value}'"
    return f"{key}={value}"


def _build_macro_arg(
    file_path: pathlib.Path,
    out_dir: pathlib.Path | None,
    macro_arg: str | None,
) -> str:
    parts = [_format_macro_kv("input", file_path.as_posix())]
    if out_dir is not None:
        parts.append(_format_macro_kv("output", out_dir.as_posix()))
    if macro_arg:
        parts.append(macro_arg)
    return " ".join(parts)


def _close_all_session_images(opened_imp: Any) -> None:
    """Close `opened_imp` and any auxiliary images created during a batch item."""
    seen_ids: set[int] = set()
    candidates: list[Any] = []
    img_table: Any = getattr(Interpreter, "imageTable", None)
    for imp in (
        list(WindowManager.images)
        + list(img_table or ())
        + ([opened_imp] if opened_imp is not None else [])
    ):
        if imp is not None and id(imp) not in seen_ids:
            seen_ids.add(id(imp))
            candidates.append(imp)

    for imp in candidates:
        try:
            imp.close()
        except Exception:
            pass


def _reset_item_state() -> None:
    """Reset session-wide ImageJ state cleanly between batch files."""
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    macro.set_options(None)
    macro.temp_show_mode = False
    Interpreter.imageTable = None
    Interpreter.imageActivations = None
    Interpreter.instance = None


def _run_ijm_code(code: str, arg_str: str) -> Any:
    """Execute ImageJ macro text and propagate errors instead of swallowing them."""
    interp = Interpreter()
    try:
        return interp.run_with_argument(code, arg_str)
    except MacroError as exc:
        interp.done = True
        raise RuntimeError(exc.detail()) from exc
    except MacroCanceled as exc:
        interp.done = True
        raise RuntimeError(str(exc)) from exc


def _check_ij_abort_or_error() -> None:
    err = IJ.get_error_message()
    if err:
        raise RuntimeError(str(err))
    if macro.aborted():
        raise RuntimeError("Macro or command aborted")


_BATCH_COLUMNS = ("file", "rel_path", "row_index", "scene", "scene_name")


def _measurement_aliases(headings: Iterable[str]) -> dict[str, str]:
    """Reserve identity columns even when this item has no scene metadata."""
    used = set(headings)
    aliases = {}
    for key in _BATCH_COLUMNS:
        if key in used:
            name = f"result_{key}"
            while name in used:
                name = f"result_{name}"
            aliases[key] = name
            used.add(name)
    return aliases


def _harvest_results_table(
    rt: Any,
    file_path: pathlib.Path,
    resolved_input: pathlib.Path,
) -> list[dict[str, Any]]:
    """Snapshot rows from `rt` with batch file metadata and JSON-safe values."""
    if rt is None:
        return []
    n_rows = int(rt.size())
    if n_rows <= 0:
        return []

    try:
        rel_path = file_path.relative_to(resolved_input).as_posix()
    except ValueError:
        rel_path = file_path.name

    has_labels = rt._row_labels is not None
    live_cols: list[tuple[int, str]] = []
    for idx in range(int(rt.get_last_column()) + 1):
        if rt.column_exists(idx):
            heading = rt.get_column_heading(idx) or f"C{idx + 1}"
            live_cols.append((idx, heading))
    aliases = _measurement_aliases(heading for _, heading in live_cols)
    live_cols = [(idx, aliases.get(name, name)) for idx, name in live_cols]

    str_cols = rt._string_columns or {}
    harvested: list[dict[str, Any]] = []
    for row_idx in range(n_rows):
        row: dict[str, Any] = {
            "file": file_path.name,
            "rel_path": rel_path,
            "row_index": row_idx,
        }
        if has_labels:
            row["Label"] = rt.get_label(row_idx)
        for idx, heading in live_cols:
            s_col = str_cols.get(idx)
            if s_col is not None and row_idx < len(s_col) and s_col[row_idx] is not None:
                row[heading] = s_col[row_idx]
            else:
                val = float(rt.get_value_as_double(idx, row_idx))
                row[heading] = val if math.isfinite(val) else None
        harvested.append(row)
    return harvested


def _results_key(path: str, scene: int | str | None) -> tuple[str, str]:
    normalized = pathlib.PurePosixPath(path.replace("\\", "/")).as_posix()
    return normalized, "" if scene is None else str(scene)


def _read_results_csv(
    csv_path: pathlib.Path,
) -> tuple[list[str], dict[tuple[str, str], list[dict[str, Any]]]]:
    """Keep the original column order and cell text, including leading zeros."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    try:
        with csv_path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh, strict=True)
            columns = list(reader.fieldnames or ())
            if len(set(columns)) != len(columns):
                raise ValueError(f"Duplicate column names in results CSV: {csv_path}")
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError(f"Invalid results CSV row at {csv_path}:{reader.line_num}")
                path = row.get("rel_path") or row.get("file") or ""
                groups.setdefault(_results_key(path, row.get("scene")), []).append(row)
    except csv.Error as exc:
        raise ValueError(f"Cannot read results CSV {csv_path}: {exc}") from exc
    return columns, groups


def _write_results_csv(
    csv_path: pathlib.Path,
    rows: list[dict[str, Any]],
    prior_columns: list[str] | None = None,
) -> pathlib.Path:
    """Publish a complete LF CSV only after flushing and closing its sibling temp file."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    columns = list(prior_columns or ["file", "rel_path", "row_index"])
    seen = set(columns)
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                columns.append(key)

    with _staged_file(csv_path, ".tmp") as staged:
        with staged.open("w", encoding="utf-8", newline="") as fh:
            # csv only quotes characters in its dialect's terminator. Let it quote
            # both CR and LF, then change just the final CRLF of each encoded row.
            class LFRecords:
                def write(self, record: str) -> int:
                    return fh.write(record[:-2] + "\n")

            writer = csv.DictWriter(LFRecords(), fieldnames=columns, lineterminator="\r\n")
            writer.writeheader()
            writer.writerows(rows)
            fh.flush()
        os.replace(staged, csv_path)
    return csv_path


def _read_batch_state(path: pathlib.Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError(f"Refusing symbolic link for batch state: {path}")
    if not path.exists():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("version") != 1 or not isinstance(doc.get("outputs"), dict):
        raise ValueError(f"Invalid batch state: {path}")
    return doc["outputs"]


def _write_batch_state(path: pathlib.Path, outputs: dict[str, Any]) -> None:
    with _staged_file(path, ".tmp") as staged:
        data = json.dumps({"version": 1, "outputs": outputs}, sort_keys=True)
        staged.write_text(data + "\n", encoding="utf-8", newline="\n")
        os.replace(staged, path)


def _image_signature(target: pathlib.Path) -> list[int]:
    stat = target.stat()
    return [stat.st_ino, stat.st_size, stat.st_mtime_ns]


def _completion_record(
    target: pathlib.Path,
    rel_path: str,
    scene: int | str | None,
    csv_key: str | None,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "rel_path": rel_path, "scene": scene,
        "image": _image_signature(target),
    }
    if csv_key is not None:
        # Compare CSV text per item, ignoring blank cells introduced when another
        # item adds a column. An empty digest also records a real zero-row success.
        digest = hashlib.sha256()
        for row in rows:
            cells = {k: str(v) for k, v in row.items() if v is not None and str(v) != ""}
            digest.update(json.dumps(cells, sort_keys=True).encode("utf-8"))
        record["results_csv"] = csv_key
        record["rows"] = digest.hexdigest()
    return record


def _can_resume(
    target: pathlib.Path,
    rel_path: str,
    scene: int | str | None,
    csv_key: str | None,
    rows: list[dict[str, Any]],
    state: dict[str, Any],
    key: str,
) -> bool:
    if not _target_is_complete(target):
        return False
    if key not in state:
        # A legacy CSV must have rows for the item and be at least as recent
        # as the image. There is no evidence of an explicit scene.
        return scene is None and (
            csv_key is None
            or (bool(rows) and target.stat().st_mtime_ns <= pathlib.Path(csv_key).stat().st_mtime_ns)
        )
    saved = state[key]
    if not isinstance(saved, dict):  # Still pending publication.
        return False
    if csv_key is not None and saved.get("results_committed") is not True:
        return False
    current = _completion_record(target, rel_path, scene, csv_key, rows)
    return all(k in saved and saved[k] == v for k, v in current.items())


_POOL_SUPPORTS_MAX_TASKS = (
    "max_tasks_per_child"
    in inspect.signature(concurrent.futures.ProcessPoolExecutor.__init__).parameters
)
_WORKER_EXT_INSTALLED = False
_COMPILED_SCRIPT_CACHE: dict[tuple[str, int], Any] = {}


def _resolve_workers(workers: int | str) -> int:
    if isinstance(workers, str):
        stripped = workers.strip()
        if stripped.lower() == "auto":
            return max(1, os.cpu_count() or 1)
        try:
            val = int(stripped)
        except ValueError as exc:
            raise ValueError(
                f"workers must be an integer >= 1 or 'auto'; got {workers!r}"
            ) from exc
    elif isinstance(workers, (bool, np.bool_)) or not isinstance(workers, (int, np.integer)):
        raise ValueError(f"workers must be an integer >= 1 or 'auto'; got {workers!r}")
    else:
        val = int(workers)
    if val < 1:
        raise ValueError(f"workers must be >= 1 or 'auto'; got {workers!r}")
    return val


def _resolve_positive_int_opt(value: int | None, name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= 1; got {value!r}")
    ival = int(value)
    if ival < 1:
        raise ValueError(f"{name} must be >= 1; got {value!r}")
    return ival


def _emit_progress(
    done: int,
    total: int,
    file_path: pathlib.Path,
    status: str,
    progress: bool | Callable[[int, int, pathlib.Path, str], None],
    quiet: bool,
) -> None:
    if quiet:
        return
    if callable(progress):
        progress(done, total, file_path, status)
    elif progress:
        print(f"[{done}/{total}] {file_path.name}", file=sys.stderr, flush=True)


def _invoke_batch_fn(
    fn: Callable[..., Any],
    imp: ImagePlus,
    file_path: pathlib.Path,
    params: Mapping[str, Any] | None,
) -> Any:
    sig = inspect.signature(fn)
    param_list = list(sig.parameters.values())
    pos_params = [
        p
        for p in param_list
        if p.kind
        in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    has_var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in param_list)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in param_list)

    n_pos = 2 if (has_var_pos or len(pos_params) >= 2) else 1
    bound_pos_names = {p.name for p in pos_params[:n_pos]}
    kw_param_names = {
        p.name
        for p in param_list
        if p.kind
        in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    }

    kw_args: dict[str, Any] = {}
    if params:
        for k, v in params.items():
            if k in bound_pos_names:
                continue
            if k in kw_param_names or has_var_kw:
                kw_args[k] = v

    if n_pos >= 2:
        return fn(imp, file_path, **kw_args)
    return fn(imp, **kw_args)


def _execute_single_item(
    *,
    file_path: pathlib.Path,
    resolved_input: pathlib.Path,
    resolved_out: pathlib.Path | None,
    target_out: pathlib.Path | None,
    ijm_text: str | None,
    resolved_macro: pathlib.Path | None,
    py_source: str | None,
    py_script_path: pathlib.Path | None,
    py_code_obj: Any,
    has_scijava_params: bool,
    eval_code: str | None,
    run_command: str | None,
    macro_arg: str | None,
    pipeline_spec: dict[str, Any] | None,
    pipeline_vars: dict[str, Any] | None,
    fn: Callable[..., Any] | None,
    params: dict[str, Any] | None,
    virtual: bool,
    resume: bool,
    scene: int | str | None = None,
    scene_name: str | None = None,
    norm_format: str | None,
    pyr_int: int,
    zarr_fmt_int: int,
    downsample_mode: str,
    collect_results: bool,
    want_qc_preview: bool,
    want_image_meta: bool,
    env_vars: dict[str, str] | None,
) -> dict[str, Any]:
    """Execute one batch file headlessly and return its entry, rows, and optional preview."""
    item_start = time.perf_counter()
    imp = None
    title: str | None = None
    shape: list[int] | None = None
    error_msg: str | None = None
    status = "ok"
    qc_preview = None
    item_meta: dict[str, Any] | None = None
    fn_rows: list[dict[str, Any]] = []
    script_outputs_summary: dict[str, Any] | None = None

    try:
        rel_path = file_path.relative_to(resolved_input).as_posix()
    except ValueError:
        rel_path = file_path.name

    prev_batch_mode = macro.batch_mode
    prev_temp_show_mode = macro.temp_show_mode
    prev_log_listener = IJ.log_listener
    prev_file_path = Macro_Runner.file_path
    tracked_env: dict[str, str | None] = {
        "PYFIJI_INPUT_FILE": os.environ.get("PYFIJI_INPUT_FILE"),
        "PYFIJI_OUTPUT_DIR": os.environ.get("PYFIJI_OUTPUT_DIR"),
        "FIJERA_INPUT_FILE": os.environ.get("FIJERA_INPUT_FILE"),
        "FIJERA_OUTPUT_DIR": os.environ.get("FIJERA_OUTPUT_DIR"),
        "PYFIJI_SCENE": os.environ.get("PYFIJI_SCENE"),
        "FIJERA_SCENE": os.environ.get("FIJERA_SCENE"),
    }
    if env_vars:
        for k in env_vars:
            tracked_env[str(k)] = os.environ.get(str(k))

    _reset_item_state()
    macro.batch_mode = True
    IJ.log_listener = None
    arg_str = _build_macro_arg(file_path, resolved_out, macro_arg)
    out_dir_env = str(resolved_out) if resolved_out is not None else ""
    os.environ["PYFIJI_INPUT_FILE"] = str(file_path)
    os.environ["PYFIJI_OUTPUT_DIR"] = out_dir_env
    os.environ["FIJERA_INPUT_FILE"] = str(file_path)
    os.environ["FIJERA_OUTPUT_DIR"] = out_dir_env
    if scene is not None:
        os.environ["PYFIJI_SCENE"] = str(scene)
        os.environ["FIJERA_SCENE"] = str(scene)
    if env_vars:
        for k, v in env_vars.items():
            os.environ[str(k)] = str(v)

    logs_snapshot: list[str] = []
    results_rows = 0
    table_rows: list[dict[str, Any]] = []

    try:
        open_kwargs: dict[str, Any] = {"virtual": virtual}
        if scene is not None:
            open_kwargs["scene"] = scene
        imp = api.open_image(file_path, **open_kwargs)
        WindowManager.set_current_image(imp)
        title = imp.title
        shape = [int(dim) for dim in imp.planes.shape]

        if ijm_text is not None and resolved_macro is not None:
            Macro_Runner.file_path = str(resolved_macro)
            _run_ijm_code(ijm_text, arg_str)
            _check_ij_abort_or_error()

        if py_source is not None and py_script_path is not None:
            Macro_Runner.file_path = str(py_script_path)
            if has_scijava_params:
                from pyfiji.ext.scripting import (
                    parse_script_parameters,
                    run_fiji_python,
                )

                inputs_spec, output_names = parse_script_parameters(py_source)
                effective_params: dict[str, Any] = dict(params or {})
                for p in inputs_spec:
                    if (
                        p["type"].lower() in ("imageplus", "image_plus")
                        and p["name"] not in effective_params
                    ):
                        effective_params[p["name"]] = imp
                py_extra: dict[str, Any] = {
                    "__file__": str(py_script_path),
                    "input_path": file_path,
                    "output_dir": resolved_out,
                    "output_path": target_out,
                    "pyramid_levels": pyr_int,
                    "zarr_format": zarr_fmt_int,
                    "api": api,
                    "IJ": IJ,
                }
                script_res = run_fiji_python(
                    py_source,
                    arg=arg_str,
                    extra_globals=py_extra,
                    params=effective_params,
                )
                _check_ij_abort_or_error()
                if output_names:
                    from pyfiji.ext.pipeline import _summarize_value_json

                    script_outputs_summary = {
                        name: _summarize_value_json(script_res.get(name))
                        for name in output_names
                    }
                    if len(output_names) == 1 and isinstance(
                        script_res.get(output_names[0]), ImagePlus
                    ):
                        WindowManager.set_current_image(script_res[output_names[0]])
            else:
                if py_code_obj is None:
                    cache_key = (str(py_script_path), len(py_source))
                    py_code_obj = _COMPILED_SCRIPT_CACHE.get(cache_key)
                    if py_code_obj is None:
                        py_code_obj = compile(py_source, str(py_script_path), "exec")
                        _COMPILED_SCRIPT_CACHE[cache_key] = py_code_obj
                py_ns: dict[str, Any] = {
                    "__name__": "__main__",
                    "__file__": str(py_script_path),
                    "imp": imp,
                    "input_path": file_path,
                    "output_dir": resolved_out,
                    "output_path": target_out,
                    "pyramid_levels": pyr_int,
                    "zarr_format": zarr_fmt_int,
                    "api": api,
                    "IJ": IJ,
                    "getArgument": (lambda a=arg_str: a),
                    "params": dict(params or {}),
                }
                if params:
                    for k, v in params.items():
                        py_ns.setdefault(k, v)
                exec(py_code_obj, py_ns)  # noqa: S102  # intentional batch Python script execution
                _check_ij_abort_or_error()

        if pipeline_spec is not None:
            from pyfiji.ext.pipeline import run_pipeline

            vars_for_file: dict[str, Any] = {}
            if params:
                vars_for_file.update(params)
            if pipeline_vars:
                vars_for_file.update(pipeline_vars)
            vars_for_file["input"] = str(file_path)
            vars_for_file["output"] = str(target_out) if target_out is not None else ""
            vars_for_file["output_dir"] = str(resolved_out) if resolved_out is not None else ""
            if scene is not None:
                vars_for_file["scene"] = scene
            pipe_res = run_pipeline(pipeline_spec, variables=vars_for_file)
            _check_ij_abort_or_error()
            for step_rec in reversed(pipe_res.steps):
                if step_rec.get("status") == "ok":
                    last_val = pipe_res.outputs.get(step_rec["id"])
                    if isinstance(last_val, tuple) and last_val and isinstance(last_val[0], ImagePlus):
                        last_val = last_val[0]
                    if isinstance(last_val, ImagePlus):
                        WindowManager.set_current_image(last_val)
                    break

        if fn is not None:
            fn_ret = _invoke_batch_fn(fn, imp, file_path, params)
            _check_ij_abort_or_error()
            if isinstance(fn_ret, ImagePlus):
                WindowManager.set_current_image(fn_ret)
            elif isinstance(fn_ret, Mapping):
                fn_ret = [fn_ret]
            if (
                isinstance(fn_ret, (list, tuple))
                and fn_ret
                and all(isinstance(row, Mapping) for row in fn_ret)
            ):
                aliases = _measurement_aliases(str(k) for row in fn_ret for k in row)
                for row in fn_ret:
                    fn_rows.append(
                        {
                            "file": file_path.name,
                            "rel_path": rel_path,
                            "row_index": len(fn_rows),
                            **{aliases.get(str(k), str(k)): v for k, v in row.items()},
                        }
                    )

        if eval_code is not None:
            _run_ijm_code(eval_code, arg_str)
            _check_ij_abort_or_error()

        if run_command is not None:
            from pyfiji.ij1 import executer

            executer.run(run_command)
            _check_ij_abort_or_error()

        if norm_format is not None and target_out is not None:
            out_imp = WindowManager.current_image or imp
            target_out.parent.mkdir(parents=True, exist_ok=True)
            if norm_format == "ome-zarr":
                from pyfiji.ext.zarr_writer import save_ome_zarr

                save_ome_zarr(
                    out_imp,
                    target_out,
                    pyramid_levels=pyr_int,
                    downsample_mode=downsample_mode,
                    zarr_format=zarr_fmt_int,
                    overwrite=True,
                    _resume_incomplete=resume,
                )
                _check_ij_abort_or_error()
                if not _target_is_complete(target_out):
                    raise RuntimeError(f"Export produced no complete output at {target_out}")
            else:
                _export_image_file(out_imp, target_out, norm_format, overwrite=True, replace_empty_dir=True)

        if want_qc_preview:
            from pyfiji.ext.reporting import make_qc_preview

            preview_imp = WindowManager.current_image or imp
            if preview_imp is not None:
                preview_label = (
                    f"{file_path.name} [scene={scene}]" if scene is not None else file_path.name
                )
                qc_preview = make_qc_preview(preview_imp, label=preview_label)
                preview_imp = None

        if want_image_meta:
            from pyfiji.ext.reproducibility import image_metadata

            meta_imp = WindowManager.current_image or imp
            if meta_imp is not None:
                item_meta = image_metadata(meta_imp)
    except Exception as exc:
        status = "error"
        error_msg = str(exc) or type(exc).__name__
    finally:
        logs_snapshot = [str(entry) for entry in IJ.logs]
        table_counter = int(analyzer.get_counter())
        if status != "error" and (collect_results or fn_rows):
            if collect_results:
                table_rows = _harvest_results_table(
                    analyzer.get_results_table(),
                    file_path,
                    resolved_input,
                )
            table_rows.extend(fn_rows)
            for row_idx, row in enumerate(table_rows):
                row["row_index"] = row_idx
                if scene is not None:
                    row["scene"] = scene
                if scene_name is not None:
                    row["scene_name"] = scene_name
        results_rows = max(table_counter, len(fn_rows)) if fn_rows else table_counter
        item_elapsed_ms = round((time.perf_counter() - item_start) * 1000.0, 3)

        _close_all_session_images(imp)
        _reset_item_state()

        for env_key, prev_val in tracked_env.items():
            if prev_val is None:
                os.environ.pop(env_key, None)
            else:
                os.environ[env_key] = prev_val

        Macro_Runner.file_path = prev_file_path
        IJ.log_listener = prev_log_listener
        macro.batch_mode = prev_batch_mode
        macro.temp_show_mode = prev_temp_show_mode

    entry: dict[str, Any] = {
        "path": str(file_path),
        "output_path": str(target_out) if target_out is not None else None,
        "status": status,
        "elapsed_ms": item_elapsed_ms,
        "title": title,
        "shape": shape,
        "results_rows": results_rows,
        "logs": logs_snapshot,
        "error": error_msg,
    }
    if scene is not None:
        entry["scene"] = scene
    if scene_name is not None:
        entry["scene_name"] = scene_name
    if script_outputs_summary is not None:
        entry["outputs"] = script_outputs_summary

    return {
        "entry": entry,
        "rows": table_rows,
        "qc_preview": qc_preview,
        "image_meta": item_meta,
    }


def _process_batch_item_worker(task: dict[str, Any]) -> dict[str, Any]:
    """Top-level picklable worker entrypoint for spawned `ProcessPoolExecutor`."""
    global _WORKER_EXT_INSTALLED
    if not _WORKER_EXT_INSTALLED:
        ext.install(None)
        _WORKER_EXT_INSTALLED = True

    res = _execute_single_item(
        file_path=pathlib.Path(task["file_path"]),
        resolved_input=pathlib.Path(task["resolved_input"]),
        resolved_out=pathlib.Path(task["resolved_out"]) if task["resolved_out"] is not None else None,
        target_out=pathlib.Path(task["target_out"]) if task["target_out"] is not None else None,
        ijm_text=task["ijm_text"],
        resolved_macro=pathlib.Path(task["resolved_macro"]) if task["resolved_macro"] is not None else None,
        py_source=task["py_source"],
        py_script_path=pathlib.Path(task["py_script_path"]) if task["py_script_path"] is not None else None,
        py_code_obj=None,
        has_scijava_params=task["has_scijava_params"],
        eval_code=task["eval_code"],
        run_command=task["run_command"],
        macro_arg=task["macro_arg"],
        pipeline_spec=task["pipeline_spec"],
        pipeline_vars=task["pipeline_vars"],
        fn=task["fn"],
        params=task["params"],
        virtual=task["virtual"],
        resume=task["resume"],
        scene=task.get("scene"),
        scene_name=task.get("scene_name"),
        norm_format=task["norm_format"],
        pyr_int=task["pyr_int"],
        zarr_fmt_int=task["zarr_fmt_int"],
        downsample_mode=task["downsample_mode"],
        collect_results=task["collect_results"],
        want_qc_preview=task["want_qc_preview"],
        want_image_meta=task["want_image_meta"],
        env_vars=task["env_vars"],
    )
    res["worker_pid"] = os.getpid()
    return res


def run_batch_folder(
    input_dir: str | os.PathLike[str],
    *,
    macro_path: str | os.PathLike[str] | None = None,
    eval_code: str | None = None,
    script_path: str | os.PathLike[str] | None = None,
    run_command: str | None = None,
    macro_arg: str | None = None,
    pattern: str = "*.tif*",
    recursive: bool = False,
    out_dir: str | os.PathLike[str] | None = None,
    virtual: bool = False,
    scene: int | str | None = None,
    all_scenes: bool = False,
    continue_on_error: bool = True,
    write_summary: bool = False,
    dry_run: bool = False,
    resume: bool = False,
    report_path: str | os.PathLike[str] | None = None,
    qc_report_path: str | os.PathLike[str] | None = None,
    output_format: str | None = None,
    pyramid_levels: int = 1,
    zarr_format: int = 2,
    downsample_mode: str = "mean",
    collect_results: bool = False,
    results_csv_path: str | os.PathLike[str] | None = None,
    workers: int | str = 1,
    max_tasks_per_child: int | None = None,
    limit: int | None = None,
    pipeline_path: str | os.PathLike[str] | None = None,
    pipeline_vars: Mapping[str, Any] | None = None,
    fn: Callable[..., Any] | None = None,
    params: Mapping[str, Any] | None = None,
    methods_path: str | os.PathLike[str] | None = None,
    quarep_report_path: str | os.PathLike[str] | None = None,
    progress: bool | Callable[[int, int, pathlib.Path, str], None] = False,
    quiet: bool = False,
    env_vars: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Run a macro, `--eval` snippet, `.py` script, pipeline, callable, or command across `input_dir`.

    Supports single-process (`workers=1`) and spawned multi-process (`workers >= 2` or
    `"auto"`) execution while preserving deterministic input ordering across all outputs.
    On resume, successful items replace their prior CSV rows, including zero-row results.
    Skipped, failed and unstarted items keep their rows in work-item order, followed by
    any prior groups outside this run.

    Single-scene exports keep the original file stem. A hidden batch state file in
    the output directory tracks scene identity and committed image/CSV pairs.
    """
    norm_format = _normalize_output_format(output_format)
    if isinstance(pyramid_levels, (bool, np.bool_)) or not isinstance(pyramid_levels, (int, np.integer)):
        raise ValueError(f"pyramid_levels must be an integer >= 1; got {pyramid_levels!r}")
    pyr_int = int(pyramid_levels)
    if pyr_int < 1:
        raise ValueError(f"pyramid_levels must be >= 1; got {pyramid_levels!r}")
    if isinstance(zarr_format, (bool, np.bool_)) or not isinstance(zarr_format, (int, np.integer)):
        raise ValueError(f"zarr_format must be 2 or 3; got {zarr_format!r}")
    zarr_fmt_int = int(zarr_format)
    if zarr_fmt_int not in (2, 3):
        raise ValueError(f"zarr_format must be 2 or 3; got {zarr_format!r}")

    if isinstance(scene, (bool, np.bool_)):
        raise ValueError(f"scene must be an integer index or scene name string; got {scene!r}")
    all_scenes_bool = bool(all_scenes)
    if scene is not None and all_scenes_bool:
        raise ValueError("Cannot specify both scene and all_scenes")
    scene_val: Any = scene
    resolved_scene: int | str | None = (
        int(scene_val) if isinstance(scene_val, np.integer) else scene
    )

    workers_int = _resolve_workers(workers)
    max_tasks_int = _resolve_positive_int_opt(max_tasks_per_child, "max_tasks_per_child")
    limit_int = _resolve_positive_int_opt(limit, "limit")

    if fn is not None and not callable(fn):
        raise TypeError(f"fn must be callable; got {type(fn).__name__}")
    if fn is not None and workers_int > 1:
        try:
            pickle.dumps(fn)
        except Exception as exc:
            raise ValueError(
                "fn must be a picklable top-level callable when workers > 1 (or use workers=1)"
            ) from exc

    if (
        macro_path is None
        and eval_code is None
        and script_path is None
        and run_command is None
        and norm_format is None
        and pipeline_path is None
        and fn is None
        and not dry_run
    ):
        raise ValueError(
            "At least one of macro_path, eval_code, script_path, run_command, pipeline_path, fn, or output_format must be provided"
        )
    if norm_format is not None and out_dir is None:
        raise ValueError("out_dir must be provided when output_format is specified")

    resolved_input = pathlib.Path(input_dir)
    resolved_out: pathlib.Path | None = pathlib.Path(out_dir) if out_dir is not None else None
    exclude_dirs: list[pathlib.Path] = []
    if resolved_out is not None:
        out_abs, in_abs = resolved_out.resolve(), resolved_input.resolve()
        if out_abs.is_relative_to(in_abs):
            from pyfiji.ext.zarr_writer import _zarr_markers

            # Check before discovery can hide the store by excluding the output tree.
            for ancestor in (out_abs, *out_abs.parents):
                if _is_batch_target(ancestor) or (ancestor.is_dir() and _zarr_markers(ancestor)):
                    raise ValueError(f"Cannot use a batch input file or Zarr store as out_dir: {ancestor}")
                if ancestor == in_abs:
                    break
            if out_abs != in_abs:
                exclude_dirs.append(resolved_out)
    files = discover_files(
        resolved_input, pattern=pattern, recursive=recursive, exclude_dirs=exclude_dirs
    )
    work_items: list[tuple[pathlib.Path, int | str | None, str | None, str | None]] = []
    if all_scenes_bool:
        for file_path in files:
            try:
                scenes_info = api.list_scenes(file_path)
            except Exception:
                work_items.append((file_path, None, None, None))
                continue
            if not scenes_info:
                work_items.append((file_path, None, None, None))
                continue
            for idx_pos, sc in enumerate(scenes_info):
                sc_idx = sc.get("index", idx_pos)
                sc_name_raw = sc.get("name")
                sc_name_str = str(sc_name_raw) if sc_name_raw is not None else None
                work_items.append((file_path, sc_idx, sc_name_str, f"_scene{sc_idx}"))
    else:
        work_items = [(file_path, resolved_scene, None, None) for file_path in files]
    if limit_int is not None:
        work_items = work_items[:limit_int]

    state_path = resolved_out / ".fijera-batch-state.json" if resolved_out is not None else None
    programs = [pathlib.Path(p) for p in (macro_path, script_path, pipeline_path) if p is not None]
    targets = _validate_batch_plan(
        [*files, *programs],
        resolved_input,
        resolved_out,
        norm_format,
        work_items=work_items,
        artifacts={
            "--results-csv": results_csv_path,
            "--report": report_path,
            "--qc-report": qc_report_path,
            "--methods": methods_path,
            "--quarep-report": quarep_report_path,
            "batch state": state_path,
            "batch summary": (
                resolved_out / "batch_summary.json" if write_summary and resolved_out is not None else None
            ),
        },
    )
    if resolved_out is not None and not dry_run:
        resolved_out.mkdir(parents=True, exist_ok=True)

    ijm_text: str | None = None
    resolved_macro: pathlib.Path | None = None
    py_script_path: pathlib.Path | None = None
    py_source: str | None = None
    py_code_obj: Any = None
    has_scijava_params = False

    if macro_path is not None:
        resolved_macro = pathlib.Path(macro_path)
        if not resolved_macro.is_file():
            raise FileNotFoundError(f"Macro or script file not found: {resolved_macro}")
        if resolved_macro.suffix.lower() == ".py" and script_path is None:
            py_script_path = resolved_macro
        else:
            ijm_text = resolved_macro.read_text(encoding=MACRO_CHARSET)

    if script_path is not None:
        py_script_path = pathlib.Path(script_path)
        if not py_script_path.is_file():
            raise FileNotFoundError(f"Python script file not found: {py_script_path}")

    if py_script_path is not None and not dry_run:
        py_source = py_script_path.read_text(encoding=MACRO_CHARSET)
        from pyfiji.ext.scripting import parse_script_parameters

        in_spec, out_spec = parse_script_parameters(py_source)
        has_scijava_params = bool(in_spec or out_spec)
        if not has_scijava_params:
            py_code_obj = compile(py_source, str(py_script_path), "exec")

    pipeline_spec: dict[str, Any] | None = None
    resolved_pipeline_vars = {str(k): v for k, v in pipeline_vars.items()} if pipeline_vars else None
    resolved_params = {str(k): v for k, v in params.items()} if params else None
    if env_vars is not None:
        if not isinstance(env_vars, Mapping):
            raise TypeError(
                f"env_vars must be a mapping or None; got {type(env_vars).__name__}"
            )
        for k in env_vars:
            ks = str(k)
            if not ks or "=" in ks or "\x00" in ks:
                raise ValueError(f"Invalid environment variable name: {k!r}")
    resolved_env_vars = {str(k): str(v) for k, v in env_vars.items()} if env_vars else None

    if pipeline_path is not None:
        from pyfiji.ext.pipeline import load_pipeline, validate_pipeline

        resolved_pipeline = pathlib.Path(pipeline_path)
        if not resolved_pipeline.is_file():
            raise FileNotFoundError(f"Pipeline file not found: {resolved_pipeline}")
        pipeline_spec = load_pipeline(resolved_pipeline)
        check_vars: dict[str, Any] = {}
        if resolved_params:
            check_vars.update(resolved_params)
        if resolved_pipeline_vars:
            check_vars.update(resolved_pipeline_vars)
        check_vars.setdefault("input", "")
        check_vars.setdefault("output", "")
        check_vars.setdefault("output_dir", "")
        p_errors = validate_pipeline(pipeline_spec, variables=check_vars)
        if p_errors:
            raise ValueError("Invalid pipeline: " + "; ".join(p_errors))

    want_results = bool(collect_results or results_csv_path is not None)
    want_qc = qc_report_path is not None
    want_meta = bool(methods_path is not None or quarep_report_path is not None)

    batch_start = time.perf_counter()
    file_entries: list[dict[str, Any]] = []
    aggregated_results: list[dict[str, Any]] = []
    results_by_idx: dict[int, dict[str, Any]] = {}
    csv_path = pathlib.Path(results_csv_path) if results_csv_path is not None else None
    csv_out = csv_path if not dry_run else None
    csv_key = os.path.normcase(str(csv_path.resolve())) if csv_path is not None else None
    prior_columns: list[str] = []
    prior_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    if resume and csv_path is not None and csv_path.exists():
        prior_columns, prior_groups = _read_results_csv(csv_path)

    # Only the parent updates the manifest. Invalidate planned writes atomically
    # before dispatch, so even an interrupted worker or failed CSV leaves them pending.
    skip_indices: set[int] = set()
    pending: dict[int, tuple[str, str]] = {}
    prior_images: dict[int, list[int]] = {}
    if state_path is not None:
        state = _read_batch_state(state_path)
        check_existing = resume and (csv_path is None or bool(prior_columns))
        for idx, (file_path, item_scene, _, _) in enumerate(work_items):
            target = targets[idx]
            assert target is not None
            key = os.path.normcase(str(target.relative_to(state_path.parent)))
            rel_path = file_path.relative_to(resolved_input).as_posix()
            if check_existing:
                prior = prior_groups.get(_results_key(rel_path, item_scene), [])
                if _can_resume(target, rel_path, item_scene, csv_key, prior, state, key):
                    skip_indices.add(idx)
                    continue
            if not dry_run:
                # Without a built-in export, a macro or script may write the
                # planned image itself. Never certify an unchanged prior file.
                if norm_format is None and target.exists():
                    prior_images[idx] = _image_signature(target)
                pending[idx] = key, rel_path
                state[key] = None
        if pending:
            _write_batch_state(state_path, state)
    qc_items: list[Any] = []
    image_metas: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0
    skipped = 0
    planned = 0

    if dry_run:
        for idx, (file_path, item_scene, item_scene_name, _) in enumerate(work_items):
            target_out = targets[idx]
            if idx in skip_indices:
                item_status = "skipped"
                skipped += 1
            else:
                item_status = "planned"
                planned += 1
            dry_entry: dict[str, Any] = {
                "path": str(file_path),
                "output_path": str(target_out) if target_out is not None else None,
                "status": item_status,
                "elapsed_ms": 0.0,
                "title": None,
                "shape": None,
                "results_rows": 0,
                "logs": [],
                "error": None,
            }
            if item_scene is not None:
                dry_entry["scene"] = item_scene
            if item_scene_name is not None:
                dry_entry["scene_name"] = item_scene_name
            file_entries.append(dry_entry)
    elif workers_int == 1:
        ext.install(None)
        total_files = len(work_items)
        for idx, (file_path, item_scene, item_scene_name, _) in enumerate(work_items):
            target_out = targets[idx]
            if idx in skip_indices:
                skipped += 1
                skip_entry: dict[str, Any] = {
                    "path": str(file_path),
                    "output_path": str(target_out),
                    "status": "skipped",
                    "elapsed_ms": 0.0,
                    "title": None,
                    "shape": None,
                    "results_rows": 0,
                    "logs": [],
                    "error": None,
                }
                if item_scene is not None:
                    skip_entry["scene"] = item_scene
                if item_scene_name is not None:
                    skip_entry["scene_name"] = item_scene_name
                results_by_idx[idx] = {"entry": skip_entry}
                _emit_progress(idx + 1, total_files, file_path, "skipped", progress, quiet)
                continue

            item_res = _execute_single_item(
                file_path=file_path,
                resolved_input=resolved_input,
                resolved_out=resolved_out,
                target_out=target_out,
                ijm_text=ijm_text,
                resolved_macro=resolved_macro,
                py_source=py_source,
                py_script_path=py_script_path,
                py_code_obj=py_code_obj,
                has_scijava_params=has_scijava_params,
                eval_code=eval_code,
                run_command=run_command,
                macro_arg=macro_arg,
                pipeline_spec=pipeline_spec,
                pipeline_vars=resolved_pipeline_vars,
                fn=fn,
                params=resolved_params,
                virtual=virtual,
                resume=resume,
                scene=item_scene,
                scene_name=item_scene_name,
                norm_format=norm_format,
                pyr_int=pyr_int,
                zarr_fmt_int=zarr_fmt_int,
                downsample_mode=downsample_mode,
                collect_results=want_results,
                want_qc_preview=want_qc,
                want_image_meta=want_meta,
                env_vars=resolved_env_vars,
            )
            results_by_idx[idx] = item_res
            entry = item_res["entry"]
            _emit_progress(idx + 1, total_files, file_path, entry["status"], progress, quiet)
            if entry["status"] == "error" and not continue_on_error:
                break
    else:
        total_files = len(work_items)
        pending_tasks: list[tuple[int, pathlib.Path, dict[str, Any]]] = []
        done_count = 0

        for idx, (file_path, item_scene, item_scene_name, _) in enumerate(work_items):
            target_out = targets[idx]
            if idx in skip_indices:
                skipped += 1
                done_count += 1
                skip_entry = {
                    "path": str(file_path),
                    "output_path": str(target_out),
                    "status": "skipped",
                    "elapsed_ms": 0.0,
                    "title": None,
                    "shape": None,
                    "results_rows": 0,
                    "logs": [],
                    "error": None,
                }
                if item_scene is not None:
                    skip_entry["scene"] = item_scene
                if item_scene_name is not None:
                    skip_entry["scene_name"] = item_scene_name
                results_by_idx[idx] = {"entry": skip_entry}
                _emit_progress(done_count, total_files, file_path, "skipped", progress, quiet)
                continue

            task = {
                "file_path": str(file_path),
                "resolved_input": str(resolved_input),
                "resolved_out": str(resolved_out) if resolved_out is not None else None,
                "target_out": str(target_out) if target_out is not None else None,
                "ijm_text": ijm_text,
                "resolved_macro": str(resolved_macro) if resolved_macro is not None else None,
                "py_source": py_source,
                "py_script_path": str(py_script_path) if py_script_path is not None else None,
                "has_scijava_params": has_scijava_params,
                "eval_code": eval_code,
                "run_command": run_command,
                "macro_arg": macro_arg,
                "pipeline_spec": pipeline_spec,
                "pipeline_vars": resolved_pipeline_vars,
                "fn": fn,
                "params": resolved_params,
                "virtual": virtual,
                "resume": resume,
                "scene": item_scene,
                "scene_name": item_scene_name,
                "norm_format": norm_format,
                "pyr_int": pyr_int,
                "zarr_fmt_int": zarr_fmt_int,
                "downsample_mode": downsample_mode,
                "collect_results": want_results,
                "want_qc_preview": want_qc,
                "want_image_meta": want_meta,
                "env_vars": resolved_env_vars,
            }
            pending_tasks.append((idx, file_path, task))

        if pending_tasks:
            mp_ctx = multiprocessing.get_context("spawn")
            use_native_recycle = _POOL_SUPPORTS_MAX_TASKS and max_tasks_int is not None
            if max_tasks_int is not None and not _POOL_SUPPORTS_MAX_TASKS:
                chunk_size = max(1, workers_int * max_tasks_int)
                chunks = [
                    pending_tasks[start : start + chunk_size]
                    for start in range(0, len(pending_tasks), chunk_size)
                ]
            else:
                chunks = [pending_tasks]

            aborted_early = False
            for chunk in chunks:
                if aborted_early:
                    break
                pool_kwargs: dict[str, Any] = {
                    "max_workers": min(workers_int, len(chunk)),
                    "mp_context": mp_ctx,
                }
                if use_native_recycle:
                    pool_kwargs["max_tasks_per_child"] = max_tasks_int

                executor = concurrent.futures.ProcessPoolExecutor(**pool_kwargs)
                try:
                    future_to_meta = {
                        executor.submit(_process_batch_item_worker, task): (idx, fp)
                        for idx, fp, task in chunk
                    }
                    for fut in concurrent.futures.as_completed(future_to_meta):
                        idx, fp = future_to_meta[fut]
                        res = fut.result()
                        results_by_idx[idx] = res
                        done_count += 1
                        item_status = res["entry"]["status"]
                        _emit_progress(done_count, total_files, fp, item_status, progress, quiet)
                        if item_status == "error" and not continue_on_error:
                            aborted_early = True
                            for pending_fut in future_to_meta:
                                pending_fut.cancel()
                            break
                finally:
                    executor.shutdown(wait=True)

                if aborted_early:
                    # A running worker can commit an output after the first error. Shutdown
                    # waited for it, so collect every result that cancellation couldn't stop.
                    for fut, (idx, fp) in future_to_meta.items():
                        if idx in results_by_idx or fut.cancelled():
                            continue
                        res = fut.result()
                        results_by_idx[idx] = res
                        done_count += 1
                        _emit_progress(done_count, total_files, fp, res["entry"]["status"], progress, quiet)

    if not dry_run:
        for idx, (file_path, item_scene, _, _) in enumerate(work_items):
            previous: list[dict[str, Any]] = []
            if prior_groups:
                rel_path = file_path.relative_to(resolved_input).as_posix()
                previous = prior_groups.pop(_results_key(rel_path, item_scene), [])
            if idx not in results_by_idx:  # Not started due to fail-fast.
                aggregated_results.extend(previous)
                continue
            res = results_by_idx[idx]
            entry = res["entry"]
            file_entries.append(entry)
            if entry["status"] == "ok":
                succeeded += 1
                aggregated_results.extend(res["rows"])
                if res["qc_preview"] is not None:
                    qc_items.append(res["qc_preview"])
                if res["image_meta"] is not None:
                    image_metas.append(res["image_meta"])
            else:
                aggregated_results.extend(previous)
                if entry["status"] == "error":
                    failed += 1

    if csv_out is not None:
        for previous in prior_groups.values():
            aggregated_results.extend(previous)
        _write_results_csv(csv_out, aggregated_results, prior_columns)

    if pending and succeeded and state_path is not None:
        for idx, (key, rel_path) in pending.items():
            result = results_by_idx.get(idx)
            target = targets[idx]
            if result and result["entry"]["status"] == "ok" and target is not None and target.exists():
                record = _completion_record(target, rel_path, work_items[idx][1], csv_key, result["rows"])
                if record["image"] != prior_images.get(idx):
                    record["results_committed"] = csv_out is not None
                    state[key] = record
        _write_batch_state(state_path, state)

    total_elapsed_ms = round((time.perf_counter() - batch_start) * 1000.0, 3)
    summary: dict[str, Any] = {
        "input_dir": str(resolved_input),
        "output_dir": str(resolved_out) if resolved_out is not None else None,
        "pattern": pattern,
        "output_format": norm_format,
        "workers": workers_int,
        "dry_run": bool(dry_run),
        "resume": bool(resume),
        "total": len(work_items),
        "succeeded": succeeded,
        "skipped": skipped,
        "planned": planned,
        "failed": failed,
        "elapsed_ms": total_elapsed_ms,
        "files": file_entries,
        "aggregated_results": aggregated_results,
        "results_csv": str(csv_out) if csv_out is not None else None,
    }
    if resolved_scene is not None:
        summary["scene"] = resolved_scene
    if all_scenes_bool:
        summary["all_scenes"] = True
    if limit_int is not None:
        summary["limit"] = limit_int

    if qc_report_path is not None and not dry_run:
        from pyfiji.ext.reporting import export_qc_report

        qc_path = export_qc_report(
            summary,
            qc_report_path,
            title=f"Fijera Batch QC Report - {resolved_input.name}",
            images=qc_items,
        )
        summary["qc_report"] = str(qc_path)

    if (methods_path is not None or quarep_report_path is not None) and not dry_run:
        from pyfiji.ext.reproducibility import export_report, write_methods_bundle

        batch_steps: list[dict[str, Any]] = []
        if resolved_macro is not None and ijm_text is not None:
            batch_steps.append({"name": f"macro:{resolved_macro.name}"})
        if py_script_path is not None:
            batch_steps.append({"name": f"script:{py_script_path.name}", "params": resolved_params or {}})
        if pipeline_path is not None:
            batch_steps.append({"name": f"pipeline:{pathlib.Path(pipeline_path).name}"})
        if fn is not None:
            batch_steps.append({"name": f"callable:{getattr(fn, '__name__', type(fn).__name__)}"})
        if eval_code is not None:
            batch_steps.append({"name": "eval_macro"})
        if run_command is not None:
            batch_steps.append({"name": f"run:{run_command}"})
        if norm_format is not None:
            batch_steps.append({"name": f"export:{norm_format}"})

        batch_extra: dict[str, Any] = {
            "input_dir": str(resolved_input),
            "output_dir": str(resolved_out) if resolved_out is not None else None,
            "pattern": pattern,
            "output_format": norm_format,
            "workers": workers_int,
            "total": len(work_items),
            "succeeded": succeeded,
            "skipped": skipped,
            "failed": failed,
            "elapsed_ms": total_elapsed_ms,
            "image_metadata": image_metas,
            "steps": batch_steps,
        }
        if methods_path is not None:
            mp = write_methods_bundle(
                methods_path,
                steps=batch_steps,
                extra={
                    "input_dir": str(resolved_input),
                    "total": len(work_items),
                    "succeeded": succeeded,
                    "workers": workers_int,
                },
            )
            summary["methods_path"] = str(mp)
        if quarep_report_path is not None:
            qp = export_report(quarep_report_path, extra=batch_extra)
            summary["quarep_report"] = str(qp)

    if not dry_run:
        from pyfiji.ext.reproducibility import _record_provenance_step

        _record_provenance_step(
            "batch_folder",
            params={
                "input_dir": str(resolved_input),
                "pattern": pattern,
                "workers": workers_int,
                "output_format": norm_format,
            },
            elapsed_ms=total_elapsed_ms,
            metadata={
                "total": len(work_items),
                "succeeded": succeeded,
                "skipped": skipped,
                "failed": failed,
            },
        )

    if write_summary and not dry_run and resolved_out is not None:
        summary_file = resolved_out / "batch_summary.json"
        summary_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")

    if report_path is not None:
        resolved_report = pathlib.Path(report_path)
        resolved_report.parent.mkdir(parents=True, exist_ok=True)
        resolved_report.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")

    return summary


def format_batch_text(summary: dict[str, Any]) -> str:
    """Format a `run_batch_folder` summary dict as a crisp human-readable table."""
    extra_counts = ""
    if summary.get("skipped"):
        extra_counts += f" skipped={summary['skipped']}"
    if summary.get("planned"):
        extra_counts += f" planned={summary['planned']}"
    lines = [
        f"Batch input: {summary['input_dir']} (pattern: {summary['pattern']})",
        f"Output dir: {summary['output_dir'] or '(none)'}",
        (
            f"Summary: total={summary['total']} succeeded={summary['succeeded']} "
            f"failed={summary['failed']}{extra_counts} elapsed={summary['elapsed_ms']:.1f} ms"
        ),
    ]
    files = summary.get("files") or []
    if not files:
        lines.append("(no matching files)")
        return "\n".join(lines)

    lines.append("")
    lines.append(f"{'STATUS':<7} {'ROWS':>5} {'TIME(ms)':>10}  {'SHAPE':<18}  FILE")
    lines.append(f"{'-' * 7} {'-' * 5} {'-' * 10}  {'-' * 18}  {'-' * 24}")
    for entry in files:
        status = str(entry.get("status", "")).upper()
        rows = int(entry.get("results_rows", 0))
        ms = float(entry.get("elapsed_ms", 0.0))
        shape_val = entry.get("shape")
        shape_str = "x".join(str(d) for d in shape_val) if shape_val else "-"
        name = pathlib.Path(entry["path"]).name
        if entry.get("scene") is not None:
            name = f"{name} [scene={entry['scene']}]"
        line = f"{status:<7} {rows:>5} {ms:>10.1f}  {shape_str:<18}  {name}"
        if entry.get("error"):
            line += f"  [error: {entry['error']}]"
        lines.append(line)

    return "\n".join(lines)
