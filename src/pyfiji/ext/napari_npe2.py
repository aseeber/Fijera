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
    elements = next(readers._ome_tiff_images(xml), None)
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
    imp = fijera_api.from_napari_layer(data, meta_map, layer_type="image")
    if fmt == "zarr":
        out = fijera_api.save_ome_zarr(imp, path_str)
    else:
        out = fijera_api.save_ome_tiff(imp, path_str)
    return [str(out)]


def write_multiple(
    path: str | os.PathLike[str],
    data: Sequence[tuple[Any, Mapping[str, Any], str]],
) -> list[str]:
    """Save Napari images and integer labels to OME-TIFF or OME-Zarr."""
    path_str = os.fspath(path)
    if not path_str.strip():
        raise ValueError(f"path must be a non-empty path string; got {path!r}")

    layers = list(data)
    if not layers:
        raise ValueError("write_multiple requires at least one Napari layer tuple")

    fmt = _classify_writer_path(path_str)
    from fijera import api as fijera_api

    image_layers: list[tuple[Any, Mapping[str, Any]]] = []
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
            image_layers.append((layer_data, meta_map))
        elif ltype == "labels":
            label_layers.append((layer_data, meta_map))
        else:
            raise ValueError(
                f"Unsupported layer_type {layer_type!r} for Fijera writer; "
                "expected 'image' or 'labels'"
            )

    written: list[str] = []
    base_path = pathlib.Path(path_str)

    if fmt == "zarr":
        if len(image_layers) == 1:
            imp = fijera_api.from_napari_layer(
                image_layers[0][0], image_layers[0][1], layer_type="image"
            )
            out = fijera_api.save_ome_zarr(imp, base_path)
            written.append(str(out))
        elif len(image_layers) > 1:
            imps = [
                fijera_api.from_napari_layer(d, m, layer_type="image")
                for d, m in image_layers
            ]
            can_merge = all(
                i.n_channels == 1
                and i.image_type != 4  # COLOR_RGB
                and (i.n_frames, i.n_slices, i.height, i.width)
                == (imps[0].n_frames, imps[0].n_slices, imps[0].height, imps[0].width)
                for i in imps
            )
            if can_merge:
                merged = fijera_api.merge_channels(
                    imps,
                    channel_names=[i.title or f"Channel {k + 1}" for k, i in enumerate(imps)],
                )
                out = fijera_api.save_ome_zarr(merged, base_path)
                written.append(str(out))
            else:
                for idx, imp in enumerate(imps):
                    safe_n = _sanitize_layer_name(imp.title, f"image_{idx + 1}")
                    sub_path = _sidecar_zarr_path(base_path, safe_n)
                    written.append(str(fijera_api.save_ome_zarr(imp, sub_path)))

        used_lbl_names: set[str] = set()
        for idx, (l_data, l_meta) in enumerate(label_layers):
            lbl_arr = fijera_api.from_napari_layer(l_data, l_meta, layer_type="labels")
            base_lbl = _sanitize_layer_name(l_meta.get("name"), f"labels_{idx + 1}")
            lbl_name = base_lbl
            suffix = 2
            while lbl_name in used_lbl_names:
                lbl_name = f"{base_lbl}_{suffix}"
                suffix += 1
            used_lbl_names.add(lbl_name)
            fijera_api.save_ome_zarr_labels(lbl_arr, base_path, name=lbl_name)
        if not written and label_layers:
            written.append(str(base_path))
        return written

    # OME-TIFF output
    if len(image_layers) == 1:
        imp = fijera_api.from_napari_layer(
            image_layers[0][0], image_layers[0][1], layer_type="image"
        )
        written.append(str(fijera_api.save_ome_tiff(imp, base_path)))
    elif len(image_layers) > 1:
        imps = [
            fijera_api.from_napari_layer(d, m, layer_type="image")
            for d, m in image_layers
        ]
        can_merge = all(
            i.n_channels == 1
            and i.image_type != 4
            and (i.n_frames, i.n_slices, i.height, i.width)
            == (imps[0].n_frames, imps[0].n_slices, imps[0].height, imps[0].width)
            for i in imps
        )
        if can_merge:
            merged = fijera_api.merge_channels(
                imps,
                channel_names=[i.title or f"Channel {k + 1}" for k, i in enumerate(imps)],
            )
            written.append(str(fijera_api.save_ome_tiff(merged, base_path)))
        else:
            for idx, imp in enumerate(imps):
                safe_n = _sanitize_layer_name(imp.title, f"image_{idx + 1}")
                sub_path = _sidecar_tiff_path(base_path, safe_n)
                written.append(str(fijera_api.save_ome_tiff(imp, sub_path)))

    from pyfiji.ext.writers import save_ome_tiff_labels

    used_lbl_names = set()
    for idx, (l_data, l_meta) in enumerate(label_layers):
        base_lbl = _sanitize_layer_name(l_meta.get("name"), f"labels_{idx + 1}")
        lbl_name = base_lbl
        suffix = 2
        while lbl_name in used_lbl_names:
            lbl_name = f"{base_lbl}_{suffix}"
            suffix += 1
        used_lbl_names.add(lbl_name)
        target = (
            base_path if not image_layers and len(label_layers) == 1
            else _sidecar_tiff_path(base_path, lbl_name)
        )
        written.append(str(save_ome_tiff_labels(l_data, target, metadata=l_meta)))

    return written
