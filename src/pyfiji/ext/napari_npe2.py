"""NOT A TRANSCRIPTION — cleanroom Layer-B npe2 Napari reader and writer plugin entry points.

Provides pure-Python `npe2` manifest hooks (`get_reader`, `write_single_image`,
`write_multiple`) delegating lazily to `fijera.api` (`open_image`, `save_ome_tiff`,
`save_ome_zarr`, `save_ome_zarr_labels`, `to_napari_layer`, `from_napari_layer`) and
`writers.save_ome_tiff_labels` with zero `napari`, `npe2`, `PySide6`, or `executer` imports.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

__all__ = [
    "SUPPORTED_READER_EXTENSIONS",
    "SUPPORTED_WRITER_EXTENSIONS",
    "get_reader",
    "write_multiple",
    "write_single_image",
]

SUPPORTED_READER_EXTENSIONS: tuple[str, ...] = (
    ".ome.zarr",
    ".ome.tif",
    ".ome.tiff",
    ".nd2",
    ".czi",
    ".lif",
    ".lsm",
    ".svs",
    ".qptiff",
    ".ims",
)

SUPPORTED_WRITER_EXTENSIONS: tuple[str, ...] = (
    ".ome.tif",
    ".ome.tiff",
    ".ome.zarr",
)

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _normalize_path_list(path: Any) -> list[str] | None:
    if isinstance(path, (str, os.PathLike)):
        p_str = os.fspath(path)
        return [p_str] if isinstance(p_str, str) and p_str else None
    if isinstance(path, Sequence) and not isinstance(path, (bytes, bytearray)):
        if not path:
            return None
        out: list[str] = []
        for item in path:
            if not isinstance(item, (str, os.PathLike)):
                return None
            p_str = os.fspath(item)
            if not isinstance(p_str, str) or not p_str:
                return None
            out.append(p_str)
        return out
    return None


def _matches_reader_extension(path_str: str) -> bool:
    lower = path_str.rstrip("/\\").lower()
    if not any(lower.endswith(ext) for ext in SUPPORTED_READER_EXTENSIONS):
        return False
    if lower.endswith(".ome.zarr"):
        return True
    return not os.path.isdir(path_str)


def _discover_zarr_label_names(store_path: pathlib.Path) -> list[str]:
    """Read registered OME-NGFF label names from `<store>/labels/{.zattrs,zarr.json}`."""
    labels_dir = store_path / "labels"
    if not labels_dir.is_dir():
        return []
    for meta_name, is_v3 in (("zarr.json", True), (".zattrs", False)):
        meta_file = labels_dir / meta_name
        if not meta_file.is_file():
            continue
        try:
            doc = json.loads(meta_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(doc, dict):
            continue
        attrs = doc.get("attributes", {}) if is_v3 else doc
        if isinstance(attrs, dict):
            ome = attrs.get("ome")
            raw_labels = ome.get("labels") if isinstance(ome, dict) and "labels" in ome else attrs.get("labels")
            if isinstance(raw_labels, list):
                return [str(name) for name in raw_labels if isinstance(name, str) and name.strip()]
    return []


def _restore_ome_rgb_origin(imp: Any) -> None:
    """Restore pixel origins saved with an RGB image in Fijera's OME map annotation."""
    from pyfiji.ext import readers
    from pyfiji.ext.writers import _OME_ORIGIN_NAMESPACE

    xml = imp.file_info.description if imp.file_info else None
    if not isinstance(xml, str) or _OME_ORIGIN_NAMESPACE not in xml:
        return
    elements = next(readers._ome_tiff_images(readers._parse_ome_root(xml)), None)
    if elements is None:
        return
    root, image, _ = elements
    refs = {ref.attrib["ID"] for ref in image.findall("{*}AnnotationRef[@ID]")}
    for annotation in root.findall("{*}StructuredAnnotations/{*}MapAnnotation"):
        if annotation.get("Namespace") != _OME_ORIGIN_NAMESPACE or annotation.get("ID") not in refs:
            continue
        values = {m.get("K"): m.text or "" for m in annotation.findall("{*}Value/{*}M")}
        try:
            origin = tuple(float(values[key]) for key in ("x_origin", "y_origin", "z_origin"))
        except (KeyError, ValueError):
            continue
        if all(math.isfinite(v) for v in origin):
            cal = imp.calibration
            cal.x_origin, cal.y_origin, cal.z_origin = origin
            return


def _reader_function(
    path: str | os.PathLike[str] | Sequence[str | os.PathLike[str]],
) -> list[tuple[Any, dict[str, Any], str]]:
    paths = _normalize_path_list(path)
    if not paths:
        return []

    from fijera import api as fijera_api
    from pyfiji.ij1.image_plus import COLOR_RGB

    layers: list[tuple[Any, dict[str, Any], str]] = []
    for p_str in paths:
        imp = fijera_api.open_image(p_str)
        lower = p_str.rstrip("/\\").lower()
        if imp.image_type == COLOR_RGB and lower.endswith((".tif", ".tiff")):
            _restore_ome_rgb_origin(imp)
        hyperstack = sum(d > 1 for d in (imp.n_frames, imp.n_slices, imp.n_channels)) > 1
        layers.append(fijera_api.to_napari_layer(imp, layer_type="image", hyperstack=hyperstack))

        if lower.endswith(".ome.zarr"):
            store_path = pathlib.Path(p_str)
            for lbl_name in _discover_zarr_label_names(store_path):
                lbl_arr, _ = fijera_api.open_ome_zarr_labels(store_path, name=lbl_name)
                layers.append(
                    fijera_api.to_napari_layer(lbl_arr, layer_type="labels", name=lbl_name)
                )
    return layers


def get_reader(
    path: str | os.PathLike[str] | Sequence[str | os.PathLike[str]],
) -> Callable[[str | os.PathLike[str] | Sequence[str | os.PathLike[str]]], list[tuple[Any, dict[str, Any], str]]] | None:
    """`npe2` reader entry point returning a Fijera reader callable, or `None` if unsupported."""
    paths = _normalize_path_list(path)
    if not paths:
        return None
    if not all(_matches_reader_extension(p) for p in paths):
        return None
    return _reader_function


def _classify_writer_path(path_str: str) -> str:
    lower = path_str.rstrip("/\\").lower()
    if lower.endswith((".ome.zarr", ".zarr")):
        return "zarr"
    if lower.endswith((".ome.tif", ".ome.tiff", ".tif", ".tiff")):
        return "tiff"
    raise ValueError(
        f"Unsupported Fijera Napari writer path {path_str!r}; "
        f"expected one of {SUPPORTED_WRITER_EXTENSIONS}"
    )


def _sanitize_layer_name(raw_name: Any, fallback: str) -> str:
    text = str(raw_name).strip() if raw_name is not None else ""
    cleaned = _SAFE_NAME_RE.sub("_", text).strip("._-")
    return cleaned or fallback


def _sidecar_tiff_path(base_path: pathlib.Path, suffix_name: str) -> pathlib.Path:
    name = base_path.name
    lower = name.lower()
    for ext in (".ome.tiff", ".ome.tif", ".tiff", ".tif"):
        if lower.endswith(ext):
            stem = name[: -len(ext)]
            return base_path.with_name(f"{stem}_{suffix_name}{ext}")
    return base_path.with_name(f"{base_path.stem}_{suffix_name}.ome.tif")


def _sidecar_zarr_path(base_path: pathlib.Path, suffix_name: str) -> pathlib.Path:
    name = base_path.name
    lower = name.lower()
    for ext in (".ome.zarr", ".zarr"):
        if lower.endswith(ext):
            stem = name[: -len(ext)]
            return base_path.with_name(f"{stem}_{suffix_name}{ext}")
    return base_path.with_name(f"{base_path.stem}_{suffix_name}.ome.zarr")


def _prepare_image(data: Any, metadata: dict[str, Any]) -> Any:
    """Reject empty source arrays and empty converted images before planning writes."""
    import numpy as np

    from fijera import api as fijera_api

    arr = np.asarray(data)
    if not arr.size or 0 in arr.shape:
        raise ValueError(f"Image layers require a nonempty array, got shape {arr.shape}")
    imp = fijera_api.from_napari_layer(arr, metadata, layer_type="image")
    if imp.width <= 0 or imp.height <= 0 or imp.stack_size() <= 0:
        raise ValueError(f"Image layer {imp.title!r} must have nonempty planes and stack")
    return imp


def write_single_image(
    path: str | os.PathLike[str],
    data: Any,
    meta: Mapping[str, Any] | None,
) -> list[str]:
    """`npe2` single-image writer entry point saving to OME-TIFF or OME-Zarr via `fijera.api`."""
    path_str = os.fspath(path)
    if not path_str.strip():
        raise ValueError(f"path must be a non-empty path string; got {path!r}")

    fmt = _classify_writer_path(path_str)
    from fijera import api as fijera_api

    meta_map = dict(meta) if isinstance(meta, Mapping) else {}
    imp = _prepare_image(data, meta_map)
    if fmt == "zarr":
        out = fijera_api.save_ome_zarr(imp, path_str)
    else:
        out = fijera_api.save_ome_tiff(imp, path_str)
    return [str(out)]


def _prepare_labels(data: Any, metadata: dict[str, Any], fmt: str) -> Any:
    """Validate a label layer and prepare its local metadata copy for export."""
    import numpy as np

    from fijera import api as fijera_api

    source = np.asarray(data)
    labels = fijera_api.from_napari_layer(source, metadata, layer_type="labels")
    if not 2 <= labels.ndim <= 5 or not labels.size:
        raise ValueError(f"Labels require a nonempty 2D to 5D array, got {labels.shape}")
    if fmt == "zarr":
        return labels

    from pyfiji.ext.writers import _ome_label_metadata

    # Both preflight and the writer read scale, which may be a one-shot iterable.
    inner = metadata.get("metadata")
    scale = metadata.get("scale", inner.get("scale") if isinstance(inner, Mapping) else None)
    try:
        if scale is not None:
            metadata["scale"] = tuple(scale)
        _ome_label_metadata(labels.ndim, metadata)
    except (TypeError, AttributeError) as exc:
        raise ValueError("Invalid OME-TIFF label scale or unit") from exc

    # Napari promotes small integers to int32. Keep their original TIFF storage
    # width, and narrow 64-bit IDs only when save_ome_tiff_labels can do so losslessly.
    if source.dtype.itemsize <= 4:
        return source
    low, high = int(labels.min()), int(labels.max())
    if low >= 0 and high <= np.iinfo(np.uint32).max:
        return labels.astype(np.uint32)
    if low >= np.iinfo(np.int32).min and high <= np.iinfo(np.int32).max:
        return labels.astype(np.int32)
    raise ValueError(
        f"Label IDs [{low}, {high}] cannot be stored losslessly as 32-bit OME-TIFF "
        "integers. Use OME-Zarr (save_ome_zarr_labels) to preserve the IDs."
    )


def _plan_targets(
    base_path: pathlib.Path,
    fmt: str,
    image_names: Sequence[Any],
    label_names: Sequence[Any],
) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """Reserve distinct image paths and label files or groups before any writes."""
    sidecar = _sidecar_zarr_path if fmt == "zarr" else _sidecar_tiff_path
    used_targets: set[str] = set()

    def reserve_named(name: str, *, zarr_label: bool = False) -> pathlib.Path:
        suffix = 1
        while True:
            candidate = name if suffix == 1 else f"{name}_{suffix}"
            target = base_path / "labels" / candidate if zarr_label else sidecar(base_path, candidate)
            key = str(target.resolve()).casefold()
            if key not in used_targets:
                used_targets.add(key)
                return target
            suffix += 1

    primary_image = len(image_names) == 1
    lone_tiff_label = fmt == "tiff" and not image_names and len(label_names) == 1
    if primary_image or lone_tiff_label or (fmt == "zarr" and label_names):
        used_targets.add(str(base_path.resolve()).casefold())

    image_targets = [base_path] if primary_image else [
        reserve_named(_sanitize_layer_name(name, f"image_{idx}"))
        for idx, name in enumerate(image_names, 1)
    ]
    label_targets = [base_path] if lone_tiff_label else [
        reserve_named(_sanitize_layer_name(name, f"labels_{idx}"), zarr_label=fmt == "zarr")
        for idx, name in enumerate(label_names, 1)
    ]

    if fmt == "zarr":
        from pyfiji.ext.zarr_writer import _validate_store_destination

        for target in image_targets:
            _validate_store_destination(target, overwrite=True)
        # With no base image, labels are appended to a separate store. Otherwise
        # the image write replaces the entire store before creating label groups.
        if label_targets and not primary_image:
            _validate_store_destination(base_path, overwrite=True)
            _validate_store_destination(base_path / "labels", overwrite=True)
            for target in label_targets:
                _validate_store_destination(target, overwrite=True)
    else:
        for target in image_targets + label_targets:
            if target.exists() and not target.is_file():
                raise ValueError(f"Expected a file destination for OME-TIFF: {target}")
    return image_targets, label_targets


def write_multiple(
    path: str | os.PathLike[str],
    data: Sequence[tuple[Any, Mapping[str, Any], str]],
) -> list[str]:
    """Preflight all layers, then save and return each TIFF file or Zarr store once."""
    path_str = os.fspath(path)
    if not path_str.strip():
        raise ValueError(f"path must be a non-empty path string; got {path!r}")

    layers = list(data)
    if not layers:
        raise ValueError("write_multiple requires at least one Napari layer tuple")

    fmt = _classify_writer_path(path_str)
    from fijera import api as fijera_api
    from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus

    image_layers: list[ImagePlus] = []
    label_layers: list[tuple[Any, Mapping[str, Any]]] = []
    for idx, entry in enumerate(layers):
        raw_entry: Any = entry
        if not isinstance(raw_entry, (tuple, list)) or len(raw_entry) != 3:
            raise ValueError(
                f"Layer entry {idx} must be a 3-tuple (data, meta, layer_type); got {entry!r}"
            )
        layer_data, layer_meta, layer_type = raw_entry
        ltype = str(layer_type).lower()
        meta_map = dict(layer_meta) if isinstance(layer_meta, Mapping) else {}
        if ltype == "image":
            image_layers.append(_prepare_image(layer_data, meta_map))
        elif ltype == "labels":
            label_layers.append((_prepare_labels(layer_data, meta_map, fmt), meta_map))
        else:
            raise ValueError(
                f"Unsupported layer_type {layer_type!r} for Fijera writer; "
                "expected 'image' or 'labels'"
            )

    if len(image_layers) > 1:
        first = image_layers[0]
        can_merge = all(
            imp.n_channels == 1
            and imp.image_type != COLOR_RGB
            and (imp.n_frames, imp.n_slices, imp.height, imp.width)
            == (first.n_frames, first.n_slices, first.height, first.width)
            for imp in image_layers
        )
        if can_merge:
            merged = fijera_api.merge_channels(
                image_layers,
                channel_names=[imp.title or f"Channel {k + 1}" for k, imp in enumerate(image_layers)],
            )
            image_layers = [merged]

    base_path = pathlib.Path(path_str)
    image_targets, label_targets = _plan_targets(
        base_path,
        fmt,
        [imp.title for imp in image_layers],
        [meta.get("name") for _, meta in label_layers],
    )

    written: list[str] = []
    save_image = fijera_api.save_ome_zarr if fmt == "zarr" else fijera_api.save_ome_tiff
    for imp, target in zip(image_layers, image_targets, strict=True):
        written.append(str(save_image(imp, target)))
    for (labels, metadata), target in zip(label_layers, label_targets, strict=True):
        if fmt == "zarr":
            fijera_api.save_ome_zarr_labels(labels, base_path, name=target.name)
        else:
            from pyfiji.ext.writers import save_ome_tiff_labels

            written.append(str(save_ome_tiff_labels(labels, target, metadata=metadata)))

    if fmt == "zarr" and label_targets and base_path not in image_targets:
        written.append(str(base_path))
    return written
