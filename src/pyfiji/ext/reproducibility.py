"""NOT A TRANSCRIPTION — cleanroom Layer-B QUAREP-LiMi-aligned reproducibility helpers.

Provides display-free session, dependency, citation, and image provenance reporting
aligned with QUAREP-LiMi microscopy reporting recommendations (#665 Phase 3):

  * `session_info()`: PyFiji version, Python/platform metadata, UTC timestamp, installed
    core and optional scientific package versions, and `CITATION.cff` metadata.
  * `image_metadata(imp)`: structured image dimensions, bit depth, image type, physical
    and temporal calibration, channel names, overlay count, and LUT count.
  * `export_report(path, *, images=None, extra=None)`: deterministic UTF-8 JSON export
    combining session provenance, image metadata, and optional user context.
"""
from __future__ import annotations

import datetime
import importlib
import importlib.metadata
import json
import os
import pathlib
import platform as _platform
from collections.abc import Callable, Iterable, Mapping
from typing import Any

import numpy as np

from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
)

__all__ = [
    "export_report",
    "image_metadata",
    "session_info",
]

_CORE_PACKAGES: tuple[tuple[str, str], ...] = (
    ("numpy", "numpy"),
    ("Pillow", "PIL"),
    ("tifffile", "tifffile"),
)

_OPTIONAL_PACKAGES: tuple[tuple[str, str], ...] = (
    ("scipy", "scipy"),
    ("scikit-image", "skimage"),
    ("xarray", "xarray"),
    ("zarr", "zarr"),
    ("pandas", "pandas"),
)

# Codec and microscope-format backends. Looked up by distribution metadata only:
# importing them to read `__version__` would load native libraries (and, for some,
# GUI stacks), which a provenance report must never do.
_BACKEND_PACKAGES: tuple[tuple[str, str], ...] = (
    ("simplejpeg", "simplejpeg"),
    ("imagecodecs", "imagecodecs"),
    ("czifile", "czifile"),
    ("pylibCZIrw", "pylibCZIrw"),
    ("h5py", "h5py"),
    ("ome-types", "ome_types"),
    ("readlif", "readlif"),
    ("nd2", "nd2"),
)

_IMAGE_TYPE_NAMES: dict[int, str] = {
    GRAY8: "GRAY8",
    GRAY16: "GRAY16",
    GRAY32: "GRAY32",
    COLOR_256: "COLOR_256",
    COLOR_RGB: "COLOR_RGB",
}


def _package_version(
    dist_name: str, import_name: str, *, metadata_only: bool = False
) -> str | None:
    """Return installed version string for `dist_name`, or `None` if absent.

    With `metadata_only=True` only `importlib.metadata` is consulted; the module is
    never imported, so heavy native backends are not loaded by a version lookup.
    """
    try:
        return importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        pass
    if metadata_only:
        return None
    try:
        mod = importlib.import_module(import_name)
    except ImportError:
        return None
    ver = getattr(mod, "__version__", None)
    return str(ver) if ver is not None else "unknown"


def _strip_yaml_quotes(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and (
        (text[0] == '"' and text[-1] == '"')
        or (text[0] == "'" and text[-1] == "'")
    ):
        return text[1:-1]
    return text


def _find_citation_cff() -> pathlib.Path | None:
    candidates = (
        pathlib.Path(__file__).resolve().parents[3] / "CITATION.cff",
        pathlib.Path.cwd() / "CITATION.cff",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _parse_citation_cff(path: pathlib.Path | None = None) -> dict[str, Any] | None:
    """Parse key metadata fields from `CITATION.cff` using pure Python (no PyYAML)."""
    cff_path = path if path is not None else _find_citation_cff()
    if cff_path is None or not cff_path.is_file():
        return None

    lines = cff_path.read_text(encoding="utf-8").splitlines()
    result: dict[str, Any] = {}
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw.startswith(" "):
            i += 1
            continue
        key, sep, rest = raw.partition(":")
        if not sep:
            i += 1
            continue
        key = key.strip()
        val = rest.strip()

        if val in (">-", "|", ">", "|-"):
            block_lines: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                if lines[i].strip():
                    block_lines.append(lines[i].strip())
                i += 1
            result[key] = " ".join(block_lines)
            continue

        if not val:
            items: list[Any] = []
            i += 1
            while i < len(lines):
                sub = lines[i]
                if not sub.strip():
                    i += 1
                    continue
                if not sub.startswith(" "):
                    break
                sub_s = sub.strip()
                if sub_s.startswith("- "):
                    item_body = sub_s[2:].strip()
                    if ":" in item_body:
                        k0, _, v0 = item_body.partition(":")
                        entry: dict[str, Any] = {k0.strip(): _strip_yaml_quotes(v0)}
                        i += 1
                        while i < len(lines):
                            cont = lines[i]
                            if not cont.strip():
                                i += 1
                                continue
                            if not cont.startswith("    "):
                                break
                            ck, csep, cv = cont.strip().partition(":")
                            if csep:
                                entry[ck.strip()] = _strip_yaml_quotes(cv)
                            i += 1
                        items.append(entry)
                        continue
                    items.append(_strip_yaml_quotes(item_body))
                i += 1
            result[key] = items
            continue

        result[key] = _strip_yaml_quotes(val)
        i += 1

    return result or None


def session_info(
    *, clock: Callable[[], datetime.datetime] | None = None
) -> dict[str, Any]:
    """Return QUAREP-LiMi-aligned session, environment, package, and citation metadata.

    `clock` optionally supplies the timestamp (a zero-argument callable returning a
    `datetime`); a naive result is taken as UTC. Default is the live UTC time.
    """
    import pyfiji

    packages: dict[str, str] = {}
    for dist_name, import_name in _CORE_PACKAGES:
        ver = _package_version(dist_name, import_name)
        if ver is not None:
            packages[dist_name] = ver
    for dist_name, import_name in _OPTIONAL_PACKAGES + _BACKEND_PACKAGES:
        ver = _package_version(dist_name, import_name, metadata_only=True)
        if ver is not None:
            packages[dist_name] = ver

    now = clock() if clock is not None else datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    else:
        now = now.astimezone(datetime.timezone.utc)
    timestamp_utc = now.isoformat().replace("+00:00", "Z")

    return {
        "pyfiji_version": str(getattr(pyfiji, "__version__", "unknown")),
        "python_version": _platform.python_version(),
        "platform": _platform.platform(),
        "timestamp_utc": timestamp_utc,
        "packages": packages,
        "citation": _parse_citation_cff(),
    }


def _resolve_channel_names(imp: ImagePlus) -> list[str]:
    n_c = max(1, int(imp.n_channels))
    prop = imp.get_prop("OME.ChannelNames")
    if not prop:
        prop = imp.get_property("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        valid_counts = (1, 3) if imp.image_type == COLOR_RGB else (n_c,)
        if len(parts) in valid_counts and any(parts):
            return [p if p else f"Channel {i + 1}" for i, p in enumerate(parts)]

    labels = imp.slice_labels
    if (
        n_c > 1
        and labels is not None
        and len(labels) >= n_c
        and all(isinstance(lbl, str) and lbl.strip() for lbl in labels[:n_c])
    ):
        first_cycle = [str(lbl).strip() for lbl in labels[:n_c]]
        n_total = imp.stack_size()
        if len(labels) == n_total and (
            n_total == n_c
            or all(
                isinstance(labels[i], str) and labels[i].strip() == first_cycle[i % n_c]
                for i in range(n_total)
            )
        ):
            return first_cycle

    return [f"Channel {i + 1}" for i in range(n_c)]


def image_metadata(imp: ImagePlus) -> dict[str, Any]:
    """Extract structured QUAREP-LiMi-aligned metadata from an `ImagePlus`."""
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")

    cal = imp.calibration
    if cal is None:
        cal_dict = {
            "pixel_width": 1.0,
            "pixel_height": 1.0,
            "pixel_depth": 1.0,
            "frame_interval": 0.0,
            "unit": "pixel",
            "time_unit": "sec",
        }
    else:
        cal_dict = {
            "pixel_width": float(cal.pixel_width),
            "pixel_height": float(cal.pixel_height),
            "pixel_depth": float(cal.pixel_depth),
            "frame_interval": float(cal.frame_interval),
            "unit": str(cal.unit or "pixel"),
            "time_unit": str(cal.time_unit or "sec"),
        }

    img_type_name = _IMAGE_TYPE_NAMES.get(imp.image_type, f"UNKNOWN({imp.image_type})")
    overlay_count = len(imp.overlay) if imp.overlay is not None else 0
    lut_count = len(imp.luts) if getattr(imp, "luts", None) is not None else 0

    return {
        "title": str(imp.title or "Untitled"),
        "dimensions": {
            "width": int(imp.width),
            "height": int(imp.height),
            "n_channels": int(imp.n_channels),
            "n_slices": int(imp.n_slices),
            "n_frames": int(imp.n_frames),
        },
        "bit_depth": int(imp.bit_depth()),
        "image_type": img_type_name,
        "calibration": cal_dict,
        "channel_names": _resolve_channel_names(imp),
        "overlay_count": int(overlay_count),
        "lut_count": int(lut_count),
    }


def _json_default(obj: Any) -> Any:
    if isinstance(obj, os.PathLike):
        return os.fspath(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, set):
        return sorted(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def export_report(
    path: str | os.PathLike[str],
    *,
    images: Iterable[ImagePlus] | ImagePlus | None = None,
    extra: Mapping[str, Any] | None = None,
    clock: Callable[[], datetime.datetime] | None = None,
) -> pathlib.Path:
    """Write a deterministic UTF-8 JSON reproducibility report to `path`."""
    if images is None:
        image_list: list[ImagePlus] = []
    elif isinstance(images, ImagePlus):
        image_list = [images]
    else:
        image_list = list(images)

    if extra is not None and not isinstance(extra, Mapping):
        raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")

    payload: dict[str, Any] = {
        "schema": "pyfiji.quarep-limi/v1",
        "session": session_info(clock=clock),
        "images": [image_metadata(imp) for imp in image_list],
        "extra": dict(extra) if extra is not None else {},
    }

    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(
        payload,
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
        default=_json_default,
    )
    out_path.write_bytes((rendered + "\n").encode("utf-8"))
    return out_path
