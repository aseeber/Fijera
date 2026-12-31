"""NOT A TRANSCRIPTION — cleanroom Layer-B QUAREP-LiMi-aligned reproducibility helpers.

Provides display-free session, dependency, citation, and image provenance reporting
aligned with QUAREP-LiMi microscopy reporting recommendations (#665 Phase 3):

  * `session_info(*, clock=None)`: PyFiji version, Python/platform metadata, UTC timestamp,
    installed core and optional scientific package versions, and `CITATION.cff` metadata.
  * `image_metadata(imp)`: structured image dimensions, bit depth, image type, physical
    and temporal calibration, channel names, overlay count, and LUT count.
  * `export_report(path, *, images=None, extra=None, clock=None)`: deterministic UTF-8 JSON
    export combining session provenance, image metadata, and optional user context.
  * `format_citation(*, style="bibtex", cff_path=None)`: BibTeX or plain-text software
    citation derived from `CITATION.cff` with version/metadata fallback.
  * `generate_methods_text(*, images=None, steps=None, extra=None, clock=None)`:
    deterministic QUAREP-LiMi-aligned Methods paragraph.
"""
from __future__ import annotations

import contextlib
import contextvars
import datetime
import importlib
import importlib.metadata
import json
import math
import os
import pathlib
import platform as _platform
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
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
    "ProvenanceRecorder",
    "export_report",
    "format_citation",
    "generate_methods_text",
    "image_metadata",
    "record_provenance",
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


def _collect_acceleration_info() -> dict[str, bool | int | str | None]:
    """Report native kernel availability and the two acceleration switches."""
    native_version = _package_version("fijera-accel", "fijera_accel", metadata_only=True)
    native_api_version = None
    try:
        # The companion only loads its C extension. Distribution metadata alone
        # cannot tell us whether that extension loads or which API it implements.
        native = importlib.import_module("fijera_accel")
    except (ImportError, OSError):
        native_installed = native_version is not None
    else:
        native_installed = True
        if native_version is None:
            version = getattr(native, "__version__", None)
            if isinstance(version, str) and version:
                native_version = version
        api_version = getattr(native, "API_VERSION", 1)
        if type(api_version) is int and api_version >= 0:
            native_api_version = api_version

    native_compatible = native_api_version is not None and native_api_version >= 2
    native_disabled = os.environ.get("FIJERA_NO_ACCEL") == "1"
    if not native_installed:
        native_mode = "unavailable"
    elif native_disabled:
        native_mode = "disabled"
    elif native_compatible:
        native_mode = "full"
    elif native_api_version is not None and native_api_version >= 1:
        # Some kernels still run on API v1. Keep native_enabled specific to full support.
        native_mode = "legacy_partial"
    else:
        native_mode = "incompatible"

    macro_jit_disabled = os.environ.get("FIJERA_NO_MACRO_JIT") == "1"
    return {
        "native_installed": native_installed,
        "native_version": native_version,
        "native_api_version": native_api_version,
        "native_compatible": native_compatible,
        "native_disabled_by_env": native_disabled,
        "native_enabled": native_mode == "full",
        "native_partial_legacy": native_mode == "legacy_partial",
        "native_mode": native_mode,
        "macro_jit_disabled_by_env": macro_jit_disabled,
        "macro_jit_enabled": not macro_jit_disabled,
    }


def _strip_yaml_quotes(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and (
        (text[0] == '"' and text[-1] == '"')
        or (text[0] == "'" and text[-1] == "'")
    ):
        return text[1:-1]
    return text


def _find_citation_cff() -> pathlib.Path | None:
    here = pathlib.Path(__file__).resolve()
    candidates: list[pathlib.Path] = [
        here.parents[1] / "CITATION.cff",  # bundled pyfiji/CITATION.cff in installed wheels
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = pathlib.Path(meipass)
        candidates.append(mp / "pyfiji" / "CITATION.cff")
        candidates.append(mp / "CITATION.cff")
    if len(here.parents) > 3:
        candidates.append(here.parents[3] / "CITATION.cff")  # repo checkout root
    candidates.append(pathlib.Path.cwd() / "CITATION.cff")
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

    if clock is not None and not callable(clock):
        raise TypeError(f"clock must be callable or None, got {type(clock).__name__}")

    now = clock() if clock is not None else datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    else:
        now = now.astimezone(datetime.timezone.utc)
    timestamp_utc = now.isoformat().replace("+00:00", "Z")

    version_str = str(getattr(pyfiji, "__version__", "unknown"))
    return {
        "fijera_version": version_str,
        "pyfiji_version": version_str,
        "python_version": _platform.python_version(),
        "platform": _platform.platform(),
        "timestamp_utc": timestamp_utc,
        "packages": packages,
        "acceleration": _collect_acceleration_info(),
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
    cal_dict: dict[str, Any]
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
        from pyfiji.ext import volumes as _volumes

        x_norm = _volumes._normalize_unit(cal.get_x_unit())
        y_norm = _volumes._normalize_unit(cal.get_y_unit())
        z_norm = _volumes._normalize_unit(cal.get_z_unit())
        if y_norm == x_norm and z_norm == x_norm:
            cal_dict = {
                "pixel_width": float(cal.pixel_width),
                "pixel_height": float(cal.pixel_height),
                "pixel_depth": float(cal.pixel_depth),
                "frame_interval": float(cal.frame_interval),
                "unit": str(cal.unit or "pixel"),
                "time_unit": str(cal.time_unit or "sec"),
            }
        else:
            try:
                (pd_conv, ph_conv, pw_conv), conv_unit = _volumes._spatial_calibration(
                    cal, z_active=_volumes._has_spatial_z(imp)
                )
                cal_dict = {
                    "pixel_width": pw_conv,
                    "pixel_height": ph_conv,
                    "pixel_depth": pd_conv,
                    "frame_interval": float(cal.frame_interval),
                    "unit": conv_unit,
                    "time_unit": str(cal.time_unit or "sec"),
                }
            except ValueError:
                cal_dict = {
                    "pixel_width": float(cal.pixel_width),
                    "pixel_height": float(cal.pixel_height),
                    "pixel_depth": float(cal.pixel_depth),
                    "frame_interval": float(cal.frame_interval),
                    "unit": str(cal.unit or "pixel"),
                    "y_unit": str(cal.get_y_unit() or cal.unit or "pixel"),
                    "z_unit": str(cal.get_z_unit() or cal.unit or "pixel"),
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
    """Write a deterministic UTF-8 JSON reproducibility report to `path`.

    `clock` optionally supplies the UTC timestamp callable forwarded to `session_info`.
    """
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


_DEFAULT_CITATION_TITLE = "Fijera"
_DEFAULT_CITATION_AUTHORS: tuple[dict[str, str], ...] = (
    {"family-names": "Seeber", "given-names": "A."},
)
_DEFAULT_CITATION_URL = "https://github.com/aseeber/Fijera"
_DEFAULT_CITATION_LICENSE = "LicenseRef-MITNC-1.0"
_CITATION_STYLES: tuple[str, ...] = ("bibtex", "text")
_STEP_NAME_KEYS: tuple[str, ...] = ("name", "step", "command", "action", "op")
_STEP_PARAM_KEYS: tuple[str, ...] = ("params", "parameters", "kwargs")


def _extract_year(date_str: str) -> str | None:
    match = re.match(r"^(\d{4})(?:-\d{2}(?:-\d{2})?)?$", date_str.strip())
    return match.group(1) if match else None


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _normalize_authors(raw_authors: Any) -> list[dict[str, str]]:
    if not isinstance(raw_authors, list) or not raw_authors:
        return [dict(a) for a in _DEFAULT_CITATION_AUTHORS]
    normalized: list[dict[str, str]] = []
    for entry in raw_authors:
        if isinstance(entry, Mapping):
            item = {str(k): str(v).strip() for k, v in entry.items() if v is not None and str(v).strip()}
            if item.get("family-names") or item.get("given-names") or item.get("name"):
                normalized.append(item)
        elif isinstance(entry, str) and entry.strip():
            normalized.append({"name": entry.strip()})
    return normalized or [dict(a) for a in _DEFAULT_CITATION_AUTHORS]


def _format_author_bibtex(author: Mapping[str, str]) -> str:
    family = author.get("family-names", "")
    given = author.get("given-names", "")
    if family and given:
        return f"{family}, {given}"
    if author.get("name"):
        return author["name"]
    return family or given


def _format_author_text(author: Mapping[str, str]) -> str:
    given = author.get("given-names", "")
    family = author.get("family-names", "")
    if given and family:
        return f"{given} {family}"
    if author.get("name"):
        return author["name"]
    return family or given


_BIBTEX_ESCAPES: dict[str, str] = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "%": r"\%",
    "&": r"\&",
    "#": r"\#",
    "$": r"\$",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _escape_bibtex_value(value: str) -> str:
    collapsed = " ".join(value.splitlines()).strip()
    return "".join(_BIBTEX_ESCAPES.get(ch, ch) for ch in collapsed)


def _escape_bibtex_url(url: str) -> str:
    collapsed = " ".join(url.splitlines()).strip()
    return collapsed.replace("{", r"\{").replace("}", r"\}").replace("%", r"\%").replace("#", r"\#")


def _normalize_images(images: Iterable[ImagePlus] | ImagePlus | None) -> list[ImagePlus]:
    if images is None:
        return []
    if isinstance(images, ImagePlus):
        return [images]
    return list(images)


def _format_value(value: Any) -> str:
    if isinstance(value, os.PathLike):
        return os.fspath(value)
    if isinstance(value, np.floating):
        return f"{float(value.item()):g}"
    if isinstance(value, np.generic):
        return str(value.item())
    if isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, np.ndarray):
        return str(value.tolist())
    return str(value)


def _format_step(step: str | Mapping[str, Any]) -> str:
    if isinstance(step, str):
        return step.strip()
    if not isinstance(step, Mapping):
        raise TypeError(f"Each step must be a string or mapping, got {type(step).__name__}")

    name: str | None = None
    used_keys: set[str] = set()
    for key in _STEP_NAME_KEYS:
        val = step.get(key)
        if val is not None and str(val).strip():
            name = str(val).strip()
            used_keys.add(key)
            break

    param_parts: list[str] = []
    for key in _STEP_PARAM_KEYS:
        if key in step and step[key] is not None:
            used_keys.add(key)
            pval = step[key]
            if isinstance(pval, Mapping):
                for pk in sorted(pval, key=str):
                    param_parts.append(f"{pk}={_format_value(pval[pk])}")
            elif isinstance(pval, str):
                if pval.strip():
                    param_parts.append(pval.strip())
            else:
                param_parts.append(_format_value(pval))

    for key in sorted(step, key=str):
        if key in used_keys or step[key] is None:
            continue
        param_parts.append(f"{key}={_format_value(step[key])}")

    if name is None:
        return ", ".join(param_parts) if param_parts else "unspecified step"
    if param_parts:
        return f"{name} ({', '.join(param_parts)})"
    return name


def _format_image_summary(meta: Mapping[str, Any]) -> str:
    title = str(meta["title"])
    dims = meta["dimensions"]
    width = dims["width"]
    height = dims["height"]
    n_c = dims["n_channels"]
    n_z = dims["n_slices"]
    n_t = dims["n_frames"]
    bit_depth = meta["bit_depth"]
    image_type = meta["image_type"]
    cal = meta["calibration"]
    channels = meta["channel_names"]

    ch_label = "channel" if n_c == 1 else "channels"
    details: list[str] = [
        f"{width}x{height} px",
        f"{n_c} {ch_label} [{', '.join(channels)}]",
    ]
    if n_z > 1:
        details.append(f"{n_z} Z-slices")
    if n_t > 1:
        details.append(f"{n_t} time frames")
    details.append(f"{bit_depth}-bit {image_type}")

    unit = str(cal["unit"] or "pixel")
    y_unit = str(cal.get("y_unit") or unit)
    z_unit = str(cal.get("z_unit") or unit)
    pw = float(cal["pixel_width"])
    ph = float(cal["pixel_height"])
    pd = float(cal["pixel_depth"])
    if n_z > 1:
        if all(math.isfinite(v) for v in (pw, ph, pd)):
            if y_unit == unit and z_unit == unit:
                cal_text = f"calibration {pw:g}x{ph:g}x{pd:g} {unit}"
            else:
                cal_text = f"calibration {pw:g} {unit} x {ph:g} {y_unit} x {pd:g} {z_unit}"
        else:
            cal_text = "calibration unspecified"
    elif math.isfinite(pw) and math.isfinite(ph):
        if y_unit == unit:
            cal_text = f"calibration {pw:g}x{ph:g} {unit}"
        else:
            cal_text = f"calibration {pw:g} {unit} x {ph:g} {y_unit}"
    else:
        cal_text = "calibration unspecified"
    fi = float(cal["frame_interval"])
    if math.isfinite(fi) and fi > 0.0:
        time_unit = str(cal["time_unit"] or "sec")
        cal_text += f", frame interval {fi:g} {time_unit}"
    details.append(cal_text)

    return f'"{title}" ({", ".join(details)})'


def format_citation(
    *,
    style: str = "bibtex",
    cff_path: str | os.PathLike[str] | None = None,
) -> str:
    """Format a software citation from `CITATION.cff` (with package metadata fallback).

    Parameters
    ----------
    style:
        Either ``"bibtex"`` (default) or ``"text"``.
    cff_path:
        Optional explicit path to a ``CITATION.cff`` file. When omitted, the
        repository root and current working directory are searched. If absent,
        canonical Fijera metadata and ``pyfiji.__version__`` are used.
    """
    if style not in _CITATION_STYLES:
        raise ValueError(
            f"Unknown citation style {style!r}; expected one of {', '.join(_CITATION_STYLES)}"
        )

    import pyfiji

    pkg_version = str(getattr(pyfiji, "__version__", "unknown"))
    parsed = _parse_citation_cff(pathlib.Path(cff_path) if cff_path is not None else None) or {}

    title = str(parsed.get("title") or "").strip() or _DEFAULT_CITATION_TITLE
    version = str(parsed.get("version") or "").strip() or pkg_version
    url = (
        str(parsed.get("repository-code") or "").strip()
        or str(parsed.get("url") or "").strip()
        or _DEFAULT_CITATION_URL
    )
    license_name = str(parsed.get("license") or "").strip() or _DEFAULT_CITATION_LICENSE
    raw_doi = str(parsed.get("doi") or "").strip()
    if raw_doi.lower().startswith("https://doi.org/"):
        doi = raw_doi[len("https://doi.org/"):].strip()
    elif raw_doi.lower().startswith("http://doi.org/"):
        doi = raw_doi[len("http://doi.org/"):].strip()
    elif raw_doi.lower().startswith("doi:"):
        doi = raw_doi[len("doi:"):].strip()
    else:
        doi = raw_doi
    year = _extract_year(str(parsed.get("date-released") or ""))
    authors = _normalize_authors(parsed.get("authors"))

    if style == "bibtex":
        bib_authors = " and ".join(_format_author_bibtex(a) for a in authors)
        first_family = (
            authors[0].get("family-names")
            or authors[0].get("name")
            or authors[0].get("given-names")
            or "author"
        )
        key_parts = [p for p in (_slugify(first_family), _slugify(title), year or "") if p]
        cite_key = "_".join(key_parts) or "fijera"
        fields: list[tuple[str, str]] = [
            ("author", _escape_bibtex_value(bib_authors)),
            ("title", _escape_bibtex_value(title)),
            ("version", _escape_bibtex_value(version)),
        ]
        if year is not None:
            fields.append(("year", year))
        if doi:
            fields.append(("doi", _escape_bibtex_value(doi)))
        if url:
            fields.append(("url", _escape_bibtex_url(url)))
        if license_name:
            fields.append(("license", _escape_bibtex_value(license_name)))
        body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
        return f"@software{{{cite_key},\n{body}\n}}"

    text_authors = [_format_author_text(a) for a in authors]
    if len(text_authors) == 1:
        author_str = text_authors[0]
    elif len(text_authors) == 2:
        author_str = f"{text_authors[0]} and {text_authors[1]}"
    else:
        author_str = ", ".join(text_authors[:-1]) + f", and {text_authors[-1]}"

    parts: list[str] = [f"{author_str} ({year})." if year is not None else f"{author_str}."]
    parts.append(f"{title} (version {version}) [Software].")
    if license_name:
        parts.append(f"{license_name} License.")
    if doi:
        parts.append(f"https://doi.org/{doi}.")
    if url:
        parts.append(f"{url}.")
    return " ".join(parts)


def generate_methods_text(
    *,
    images: Iterable[ImagePlus] | ImagePlus | None = None,
    steps: Iterable[str | Mapping[str, Any]] | None = None,
    extra: Mapping[str, Any] | None = None,
    clock: Callable[[], datetime.datetime] | None = None,
) -> str:
    """Generate a deterministic QUAREP-LiMi-aligned Methods paragraph.

    Relies on `session_info(clock=clock)` so optional and format-backend package
    versions are inspected via `importlib.metadata` only (`metadata_only=True`),
    without importing native libraries or Qt.
    """
    image_list = _normalize_images(images)
    image_metas = [image_metadata(imp) for imp in image_list]

    if steps is None:
        step_texts: list[str] = []
    elif isinstance(steps, (str, bytes, Mapping)):
        raise TypeError("steps must be an iterable of strings or mappings, not str/bytes/Mapping")
    else:
        step_texts = [t for t in (_format_step(s) for s in steps) if t]

    if extra is not None and not isinstance(extra, Mapping):
        raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")

    info = session_info(clock=clock)
    citation = info.get("citation") or {}
    repo_url = str(
        citation.get("repository-code") or citation.get("url") or _DEFAULT_CITATION_URL
    ).strip()
    fijera_version = info.get("fijera_version") or info["pyfiji_version"]
    python_version = info["python_version"]
    platform_str = info["platform"]
    timestamp_utc = info["timestamp_utc"]
    packages: Mapping[str, str] = info["packages"]

    sentences: list[str] = [
        (
            f"Image analysis was performed using Fijera (version {fijera_version}; "
            f"{repo_url}) under Python {python_version} on {platform_str} "
            f"({timestamp_utc})."
        )
    ]

    core_names = [name for name, _ in _CORE_PACKAGES if name in packages]
    extra_pkg_names = sorted(name for name in packages if name not in core_names)
    pkg_clauses: list[str] = []
    if core_names:
        pkg_clauses.append(", ".join(f"{name} {packages[name]}" for name in core_names))
    if extra_pkg_names:
        pkg_clauses.append(
            "optional/backend packages: "
            + ", ".join(f"{name} {packages[name]}" for name in extra_pkg_names)
        )
    if pkg_clauses:
        sentences.append(f"Software dependencies included {'; '.join(pkg_clauses)}.")

    if image_metas:
        noun = "image" if len(image_metas) == 1 else "images"
        summaries = "; ".join(_format_image_summary(m) for m in image_metas)
        sentences.append(f"Input data comprised {len(image_metas)} {noun}: {summaries}.")

    if step_texts:
        numbered = "; ".join(f"({idx}) {text}" for idx, text in enumerate(step_texts, start=1))
        sentences.append(f"Processing steps were applied in the following order: {numbered}.")

    if extra:
        extra_pairs = "; ".join(
            f"{key}={_format_value(extra[key])}" for key in sorted(extra, key=str)
        )
        sentences.append(f"Additional provenance details: {extra_pairs}.")

    sentences.append("Reporting follows QUAREP-LiMi recommendations.")
    return " ".join(sentences)


def write_methods_bundle(
    methods_path: str | os.PathLike[str],
    *,
    images: Iterable[ImagePlus] | ImagePlus | None = None,
    steps: Iterable[str | Mapping[str, Any]] | None = None,
    extra: Mapping[str, Any] | None = None,
    citation_style: str = "bibtex",
    clock: Callable[[], datetime.datetime] | None = None,
) -> pathlib.Path:
    """Write QUAREP-LiMi Methods prose and software citation to `methods_path` (UTF-8 LF)."""
    prose = generate_methods_text(images=images, steps=steps, extra=extra, clock=clock)
    bib = format_citation(style=citation_style)
    out_path = pathlib.Path(methods_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = (
        f"Methods\n"
        f"-------\n"
        f"{prose}\n\n"
        f"Citation ({citation_style})\n"
        f"-----------------\n"
        f"{bib}\n"
    )
    out_path.write_bytes(rendered.encode("utf-8"))
    return out_path


def _summarize_provenance_value(val: Any, *, _depth: int = 0) -> Any:
    """Convert step arguments/results into bounded JSON-safe provenance summaries."""
    if isinstance(val, np.generic):
        val = val.item()
    if isinstance(val, float) and not math.isfinite(val):
        return None
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, os.PathLike):
        return os.fspath(val)
    if isinstance(val, ImagePlus):
        return {
            "type": "ImagePlus",
            "title": str(val.title or ""),
            "shape": [int(d) for d in val.planes.shape],
            "dtype": str(val.planes.dtype),
        }
    if isinstance(val, np.ndarray):
        return {
            "type": "ndarray",
            "shape": [int(d) for d in val.shape],
            "dtype": str(val.dtype),
        }
    if _depth >= 3:
        return repr(val)
    if isinstance(val, Mapping):
        return {
            str(k): _summarize_provenance_value(v, _depth=_depth + 1)
            for k, v in val.items()
        }
    if isinstance(val, (list, tuple)):
        if len(val) > 16:
            return {
                "type": type(val).__name__,
                "length": len(val),
                "sample": [_summarize_provenance_value(v, _depth=_depth + 1) for v in val[:5]],
            }
        return [_summarize_provenance_value(v, _depth=_depth + 1) for v in val]
    return {"type": type(val).__name__, "repr": repr(val)}


class ProvenanceRecorder:
    """Context-managed provenance recorder for QUAREP-LiMi steps and images."""

    def __init__(
        self,
        title: str = "Fijera Analysis",
        *,
        steps: Iterable[str | Mapping[str, Any]] | None = None,
        report_path: str | os.PathLike[str] | None = None,
        methods_path: str | os.PathLike[str] | None = None,
        clock: Callable[[], datetime.datetime] | None = None,
    ) -> None:
        self.title = str(title)
        self.steps: list[dict[str, Any]] = []
        if steps is not None:
            if isinstance(steps, (str, bytes, Mapping)):
                raise TypeError("steps must be an iterable of strings or mappings, not str/bytes/Mapping")
            for item in steps:
                if isinstance(item, str):
                    self.steps.append({"name": item})
                elif isinstance(item, Mapping):
                    self.steps.append(dict(item))
                else:
                    raise TypeError(f"Each step must be a string or mapping, got {type(item).__name__}")
        self.images: list[ImagePlus] = []
        self._image_ids: set[int] = set()
        self._report_path = pathlib.Path(report_path) if report_path is not None else None
        self._methods_path = pathlib.Path(methods_path) if methods_path is not None else None
        self._clock = clock
        self._tokens: list[contextvars.Token[tuple[ProvenanceRecorder, ...]]] = []
        self._step_io: dict[int, dict[str, Any]] = {}
        self._output_obj_to_step: dict[int, int] = {}

    def _register_output_ids(self, obj: Any, step_idx: int) -> None:
        """Map live object identities of step outputs to `step_idx` for pipeline DAG export."""
        if obj is None or isinstance(obj, (bool, int, float, str, bytes)):
            return
        self._output_obj_to_step[id(obj)] = step_idx
        if isinstance(obj, tuple) and obj and isinstance(obj[0], (ImagePlus, np.ndarray)):
            self._output_obj_to_step[id(obj[0])] = step_idx

    def _match_input_refs(self, inputs: Any, cur_idx: int) -> dict[str, int] | list[int]:
        """Match live input object identities against outputs of earlier recorded steps."""
        if inputs is None:
            return []
        if isinstance(inputs, Mapping):
            matched: dict[str, int] = {}
            for k, v in inputs.items():
                src = self._output_obj_to_step.get(id(v))
                if src is not None and src < cur_idx:
                    matched[str(k)] = src
            return matched
        if isinstance(inputs, (list, tuple)):
            matched_list: list[int] = []
            for item in inputs:
                src = self._output_obj_to_step.get(id(item))
                if src is not None and src < cur_idx:
                    matched_list.append(src)
            return matched_list
        src = self._output_obj_to_step.get(id(inputs))
        if src is not None and src < cur_idx:
            return [src]
        return []

    def _link_step_io(
        self,
        step_idx: int,
        *,
        inputs: Any = None,
        outputs: Any = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> None:
        """Attach object-identity input/output links to an already-recorded step index."""
        if step_idx < 0 or step_idx >= len(self.steps):
            return
        info = self._step_io.setdefault(step_idx, {})
        if inputs is not None and "input_refs" not in info:
            refs = self._match_input_refs(inputs, step_idx)
            if refs:
                info["input_refs"] = refs
        if outputs is not None:
            self._register_output_ids(outputs, step_idx)
            if isinstance(outputs, Mapping) and "path" in outputs and isinstance(outputs["path"], (str, os.PathLike)):
                info.setdefault("output_path", os.fspath(outputs["path"]))
            elif isinstance(outputs, os.PathLike):
                info.setdefault("output_path", os.fspath(outputs))
        if extra_params:
            merged = dict(info.get("extra_params") or {})
            for k, v in extra_params.items():
                merged.setdefault(str(k), _summarize_provenance_value(v))
            info["extra_params"] = merged

    def add_image(self, imp: ImagePlus) -> None:
        """Register an `ImagePlus` once in order of appearance."""
        raw_imp: Any = imp
        if isinstance(raw_imp, ImagePlus) and id(raw_imp) not in self._image_ids:
            self._image_ids.add(id(raw_imp))
            self.images.append(raw_imp)

    def _collect_images(self, obj: Any, *, _depth: int = 0) -> None:
        if obj is None or _depth > 3:
            return
        if isinstance(obj, ImagePlus):
            self.add_image(obj)
            return
        if isinstance(obj, Mapping):
            for v in obj.values():
                self._collect_images(v, _depth=_depth + 1)
            return
        if isinstance(obj, (list, tuple)):
            for item in obj:
                self._collect_images(item, _depth=_depth + 1)

    def record_step(
        self,
        name: str,
        *,
        params: Mapping[str, Any] | None = None,
        inputs: Any = None,
        outputs: Any = None,
        elapsed_ms: float | None = None,
        images: Iterable[ImagePlus] | ImagePlus | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Record a single analysis step and any associated `ImagePlus` instances."""
        self._collect_images(images)
        self._collect_images(inputs)
        self._collect_images(outputs)

        now = (
            self._clock()
            if self._clock is not None
            else datetime.datetime.now(datetime.timezone.utc)
        )
        if now.tzinfo is None:
            now = now.replace(tzinfo=datetime.timezone.utc)
        else:
            now = now.astimezone(datetime.timezone.utc)
        timestamp_utc = now.isoformat().replace("+00:00", "Z")

        entry: dict[str, Any] = {
            "name": str(name),
            "timestamp_utc": timestamp_utc,
        }
        if params is not None:
            entry["params"] = _summarize_provenance_value(dict(params))
        if elapsed_ms is not None:
            entry["elapsed_ms"] = round(float(elapsed_ms), 3)
        if metadata is not None:
            entry["metadata"] = _summarize_provenance_value(dict(metadata))

        step_idx = len(self.steps)
        self.steps.append(entry)
        self._link_step_io(step_idx, inputs=inputs, outputs=outputs)
        return entry

    def __enter__(self) -> ProvenanceRecorder:
        stack = _PROVENANCE_STACK.get()
        token = _PROVENANCE_STACK.set((*stack, self))
        self._tokens.append(token)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._tokens:
            _PROVENANCE_STACK.reset(self._tokens.pop())
        if exc_type is None and (self._report_path is not None or self._methods_path is not None):
            self.export(self._report_path, methods_path=self._methods_path)

    def to_report(
        self,
        *,
        extra: Mapping[str, Any] | None = None,
        clock: Callable[[], datetime.datetime] | None = None,
    ) -> dict[str, Any]:
        """Return a QUAREP-LiMi-aligned report dict for this provenance session."""
        merged_extra: dict[str, Any] = {
            "title": self.title,
            "steps": list(self.steps),
        }
        if extra is not None:
            if not isinstance(extra, Mapping):
                raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")
            merged_extra.update(extra)
        return {
            "schema": "pyfiji.quarep-limi/v1",
            "session": session_info(clock=clock or self._clock),
            "images": [image_metadata(imp) for imp in self.images],
            "extra": merged_extra,
        }

    def methods_text(
        self,
        *,
        extra: Mapping[str, Any] | None = None,
        clock: Callable[[], datetime.datetime] | None = None,
    ) -> str:
        """Return deterministic QUAREP-LiMi Methods prose for recorded images and steps."""
        merged_extra: dict[str, Any] = {"title": self.title}
        if extra is not None:
            if not isinstance(extra, Mapping):
                raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")
            merged_extra.update(extra)
        return generate_methods_text(
            images=self.images,
            steps=self.steps,
            extra=merged_extra,
            clock=clock or self._clock,
        )

    def citation(
        self,
        *,
        style: str = "bibtex",
        cff_path: str | os.PathLike[str] | None = None,
    ) -> str:
        """Return software citation in `"bibtex"` or `"text"` format."""
        return format_citation(style=style, cff_path=cff_path)

    def to_pipeline_dict(
        self,
        *,
        name: str | None = None,
        variables: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Build a declarative `--pipeline` (`version: 1`) dict from recorded steps."""
        from pyfiji.ext import pipeline as _pipeline

        _OPEN_BUILTINS = frozenset({"path", "virtual", "level", "scene", "position", "title"})
        _PLACEHOLDER_TYPES = frozenset({"ImagePlus", "ndarray", "function", "builtin_function_or_method"})

        def _clean_param_val(val: Any) -> tuple[bool, Any]:
            if isinstance(val, np.generic):
                val = val.item()
            if val is None or isinstance(val, (bool, int, float, str)):
                return True, val
            if isinstance(val, os.PathLike):
                return True, os.fspath(val)
            if isinstance(val, Mapping):
                if (
                    "type" in val
                    and str(val.get("type")) in _PLACEHOLDER_TYPES
                    and set(val.keys()) <= {"type", "title", "shape", "dtype", "repr"}
                ):
                    return False, None
                cleaned_map: dict[str, Any] = {}
                for mk, mv in val.items():
                    ok, cv = _clean_param_val(mv)
                    if ok:
                        cleaned_map[str(mk)] = cv
                return True, cleaned_map
            if isinstance(val, (list, tuple)):
                cleaned_list: list[Any] = []
                for item in val:
                    ok, cv = _clean_param_val(item)
                    if ok:
                        cleaned_list.append(cv)
                return True, cleaned_list
            return False, None

        def _resolve_op(raw_name: str, params_map: Mapping[str, Any]) -> str:
            if raw_name in _pipeline._BUILTIN_STEPS or raw_name in _pipeline._CUSTOM_STEPS:
                return raw_name
            if raw_name.startswith("api."):
                return raw_name
            if raw_name == "open_image":
                if "path" in params_map and set(params_map.keys()) <= _OPEN_BUILTINS:
                    return "open"
                return "api.open_image"
            if _pipeline._resolve_api_callable(f"api.{raw_name}") is not None:
                return f"api.{raw_name}"
            return raw_name

        step_ids: list[str] = []
        used_ids: set[str] = set()
        for idx, step in enumerate(self.steps):
            raw_name = str(step.get("name") or step.get("op") or f"step_{idx + 1}").strip()
            base_slug = re.sub(r"[^A-Za-z0-9_]+", "_", raw_name.removeprefix("api.")).strip("_") or "step"
            cand = f"step_{idx + 1:02d}_{base_slug}"
            if not re.match(r"^[A-Za-z_]", cand):
                cand = f"step_{cand}"
            while cand in used_ids:
                cand = f"{cand}_dup"
            used_ids.add(cand)
            step_ids.append(cand)

        pipeline_steps: list[dict[str, Any]] = []
        for idx, step in enumerate(self.steps):
            raw_name = str(step.get("name") or step.get("op") or "step").strip()
            io_info = self._step_io.get(idx, {})

            raw_params: dict[str, Any] = {}
            if isinstance(step.get("params"), Mapping):
                raw_params.update(step["params"])
            raw_params.pop("step_id", None)
            if isinstance(io_info.get("extra_params"), Mapping):
                for ek, ev in io_info["extra_params"].items():
                    raw_params.setdefault(str(ek), ev)

            clean_params: dict[str, Any] = {}
            for pk, pv in raw_params.items():
                ok, cv = _clean_param_val(pv)
                if ok:
                    clean_params[str(pk)] = cv

            op_name = _resolve_op(raw_name, clean_params)
            if (
                op_name in _pipeline._SAVE_OPS
                and "path" not in clean_params
                and "output_path" not in clean_params
                and "zarr_path" not in clean_params
                and isinstance(io_info.get("output_path"), str)
            ):
                clean_params["path"] = io_info["output_path"]

            step_entry: dict[str, Any] = {
                "id": step_ids[idx],
                "op": op_name,
            }

            input_refs = io_info.get("input_refs")
            if isinstance(input_refs, Mapping) and input_refs:
                if len(input_refs) == 1:
                    only_src = next(iter(input_refs.values()))
                    step_entry["inputs"] = f"${{{step_ids[only_src]}}}"
                else:
                    step_entry["inputs"] = {
                        str(k): f"${{{step_ids[src_i]}}}" for k, src_i in input_refs.items()
                    }
            elif isinstance(input_refs, list) and input_refs:
                if len(input_refs) == 1:
                    step_entry["inputs"] = f"${{{step_ids[input_refs[0]]}}}"
                else:
                    step_entry["inputs"] = [f"${{{step_ids[src_i]}}}" for src_i in input_refs]

            if clean_params:
                step_entry["params"] = clean_params

            pipeline_steps.append(step_entry)

        spec: dict[str, Any] = {
            "version": 1,
            "name": str(name if name is not None else (self.title or "fijera_pipeline")),
        }
        if variables is not None:
            if not isinstance(variables, Mapping):
                raise TypeError(f"variables must be a mapping or None, got {type(variables).__name__}")
            if variables:
                spec["variables"] = dict(variables)
        spec["steps"] = pipeline_steps
        return spec

    def to_pipeline_yaml(
        self,
        path: str | os.PathLike[str] | None = None,
        *,
        name: str | None = None,
        variables: Mapping[str, Any] | None = None,
    ) -> str:
        """Serialize recorded provenance steps to a valid `--pipeline` (`version: 1`) YAML string.

        When `path` is provided, writes the UTF-8 LF YAML file and returns its contents.
        """
        from pyfiji.ext import pipeline as _pipeline

        spec = self.to_pipeline_dict(name=name, variables=variables)
        yaml_text = "\n".join(_pipeline._dump_yaml_lines(spec)) + "\n"
        if path is not None:
            out_path = pathlib.Path(path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(yaml_text.encode("utf-8"))
        return yaml_text

    def export(
        self,
        report_path: str | os.PathLike[str] | None = None,
        *,
        methods_path: str | os.PathLike[str] | None = None,
        extra: Mapping[str, Any] | None = None,
        clock: Callable[[], datetime.datetime] | None = None,
    ) -> dict[str, pathlib.Path]:
        """Write JSON provenance report and/or QUAREP-LiMi Methods + BibTeX file."""
        use_clock = clock or self._clock
        written: dict[str, pathlib.Path] = {}

        if report_path is not None:
            merged_extra: dict[str, Any] = {
                "title": self.title,
                "steps": list(self.steps),
            }
            if extra is not None:
                if not isinstance(extra, Mapping):
                    raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")
                merged_extra.update(extra)
            written["report"] = export_report(
                report_path,
                images=self.images,
                extra=merged_extra,
                clock=use_clock,
            )

        if methods_path is not None:
            methods_extra: dict[str, Any] = {"title": self.title}
            if extra is not None:
                if not isinstance(extra, Mapping):
                    raise TypeError(f"extra must be a mapping or None, got {type(extra).__name__}")
                methods_extra.update(extra)
            written["methods"] = write_methods_bundle(
                methods_path,
                images=self.images,
                steps=self.steps,
                extra=methods_extra,
                clock=use_clock,
            )

        return written


_PROVENANCE_STACK: contextvars.ContextVar[tuple[ProvenanceRecorder, ...]] = contextvars.ContextVar(
    "pyfiji_provenance_stack",
    default=(),
)
_PROVENANCE_SUPPRESS_DEPTH: contextvars.ContextVar[int] = contextvars.ContextVar(
    "pyfiji_provenance_suppress_depth",
    default=0,
)


def active_provenance() -> ProvenanceRecorder | None:
    """Return the innermost active `ProvenanceRecorder`, or `None` if inactive/suppressed."""
    if _PROVENANCE_SUPPRESS_DEPTH.get() > 0:
        return None
    stack = _PROVENANCE_STACK.get()
    return stack[-1] if stack else None


@contextlib.contextmanager
def suppress_provenance_steps() -> Iterator[None]:
    """Suppress nested `_record_provenance_step()` calls in the current context."""
    token = _PROVENANCE_SUPPRESS_DEPTH.set(_PROVENANCE_SUPPRESS_DEPTH.get() + 1)
    try:
        yield
    finally:
        _PROVENANCE_SUPPRESS_DEPTH.reset(token)


def _record_provenance_step(
    name: str,
    *,
    params: Mapping[str, Any] | None = None,
    inputs: Any = None,
    outputs: Any = None,
    elapsed_ms: float | None = None,
    images: Iterable[ImagePlus] | ImagePlus | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> bool:
    """Record a step into the active `record_provenance()` context if one is active."""
    if _PROVENANCE_SUPPRESS_DEPTH.get() > 0:
        return False
    rec = active_provenance()
    if rec is None:
        return False
    rec.record_step(
        name,
        params=params,
        inputs=inputs,
        outputs=outputs,
        elapsed_ms=elapsed_ms,
        images=images,
        metadata=metadata,
    )
    return True


def record_provenance(
    title: str = "Fijera Analysis",
    *,
    steps: Iterable[str | Mapping[str, Any]] | None = None,
    report_path: str | os.PathLike[str] | None = None,
    methods_path: str | os.PathLike[str] | None = None,
) -> ProvenanceRecorder:
    """Return a context manager that records Layer-B provenance steps and images."""
    return ProvenanceRecorder(
        title=title,
        steps=steps,
        report_path=report_path,
        methods_path=methods_path,
    )
