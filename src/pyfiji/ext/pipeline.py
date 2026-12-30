"""NOT A TRANSCRIPTION — Layer-B declarative headless pipeline runner (`pyfiji.ext.pipeline`).

Executes multi-step bioimaging workflows defined in JSON, a zero-dependency YAML subset,
or Python dictionaries headlessly without importing Qt (`PySide6`):

  * `PipelineStep` & `PipelineResult`: structured step and execution provenance records.
  * `register_step` / `unregister_step` / `list_steps`: extensible step registry with
    built-in I/O, IJ1 commands/macros, shading/deconvolution, registration, 3D analysis,
    colocalization, spot detection/tracking, QC reporting, and dynamic `api.<name>` steps.
  * `load_pipeline` & `save_pipeline`: JSON and pure-Python YAML-subset serialization.
  * `validate_pipeline`: schema, duplicate ID, unknown op, missing `${ref}`, disabled
    dependency, and cycle detection.
  * `run_pipeline`: `${var}` and `${step_id}` interpolation, dry-run planning, SHA-256
    input/output provenance checksums, per-step timing, and JSON report export.
"""
from __future__ import annotations

import datetime
import hashlib
import heapq
import inspect
import json
import math
import os
import pathlib
import re
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from typing import Any

import numpy as np

from pyfiji import api, ext
from pyfiji.ij1 import macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager

__all__ = [
    "PipelineResult",
    "PipelineStep",
    "clear_custom_steps",
    "format_pipeline_text",
    "list_steps",
    "load_pipeline",
    "parse_cli_variables",
    "pipeline_result_to_dict",
    "register_step",
    "run_pipeline",
    "save_pipeline",
    "unregister_step",
    "validate_pipeline",
]

_REF_PATTERN = re.compile(r"\$\{([A-Za-z0-9_.\-]+)\}")
_IDENT_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]*$")
_INT_PATTERN = re.compile(r"^[+-]?(?:0|[1-9][0-9]*)$")
_FLOAT_PATTERN = re.compile(
    r"^[+-]?(?:(?:0|[1-9][0-9]*)\.[0-9]*|\.[0-9]+|(?:0|[1-9][0-9]*)(?:[eE][+-]?[0-9]+)|(?:0|[1-9][0-9]*)\.[0-9]*(?:[eE][+-]?[0-9]+))$"
)

_URL_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://")
_OUTPUT_PATH_PARAM_NAMES: tuple[str, ...] = ("path", "output_path", "zarr_path", "out_path")

_SAVE_OPS = frozenset({
    "save",
    "save_ome_tiff",
    "save_ome_zarr",
    "export_qc_report",
    "api.save_ome_tiff",
    "api.save_ome_zarr",
    "api.save_ome_zarr_labels",
    "api.save_ome_zarr_plate",
    "api.save_rois",
    "api.save_nifti",
    "api.save_mrc",
    "api.save_nrrd",
    "api.export_report",
    "api.export_qc_report",
    "api.export_tracks_csv",
    "api.export_trackmate_xml",
})

_MULTI_IMAGE_PARAM_NAMES = frozenset({
    "arrays",
    "channels",
    "details",
    "doses",
    "emitters",
    "frames",
    "images",
    "lags",
    "negative_controls",
    "paths_or_names",
    "planes",
    "points",
    "points_a",
    "points_b",
    "positive_controls",
    "rois",
    "rows",
    "spots",
    "tile_grid",
    "tiles",
    "times",
    "traces",
    "tracks",
    "wells",
})

_SINGLE_IMAGE_PARAM_NAMES = frozenset({
    "above_focus",
    "acceptor",
    "arr",
    "below_focus",
    "binary_mask",
    "ch1",
    "ch2",
    "channel_a",
    "channel_b",
    "child_labels",
    "data",
    "donor",
    "frame0",
    "frame1",
    "image",
    "image_or_field",
    "images_or_summary",
    "imp",
    "imp_or_arr",
    "in_focus",
    "input",
    "intensity",
    "kymograph",
    "labels",
    "labels_a",
    "labels_b",
    "labels_or_mask",
    "mask",
    "moving",
    "nuclei_labels",
    "obj",
    "od",
    "parent_labels",
    "patch",
    "reference",
    "signal_image",
    "skeleton_mask",
    "source",
    "source_a",
    "source_b",
    "stack",
    "stain_concentration",
    "volume",
})


def _is_url_string(value: Any) -> bool:
    """Return True for URI/URL strings such as `https://`, `s3://`, `gs://`, or `file://`."""
    return isinstance(value, str) and bool(_URL_SCHEME_RE.match(value.strip()))

_CUSTOM_STEPS: dict[str, Callable[..., Any]] = {}


@dataclass
class PipelineStep:
    """Declarative specification for a single pipeline operation."""

    id: str
    op: str
    params: dict[str, Any] = field(default_factory=dict)
    inputs: dict[str, str] | list[str] | None = None
    output: str | None = None
    enabled: bool = True


@dataclass
class PipelineResult:
    """Structured execution result and provenance record from `run_pipeline`."""

    name: str
    steps: list[dict[str, Any]]
    artifacts: dict[str, str]
    outputs: dict[str, Any]
    elapsed_ms: float
    provenance: dict[str, Any]
    dry_run: bool = False


# ---------------------------------------------------------------------------
# Zero-dependency YAML subset parser & serializer
# ---------------------------------------------------------------------------


def _strip_inline_comment(line: str) -> str:
    """Strip `#` comments outside single or double quotes."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    """Split `text` by `sep` outside quotes and `[]` / `{}` nesting."""
    parts: list[str] = []
    buf: list[str] = []
    depth_sq = 0
    depth_cu = 0
    in_single = False
    in_double = False
    escaped = False
    for ch in text:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            buf.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            continue
        if not in_single and not in_double:
            if ch == "[":
                depth_sq += 1
            elif ch == "]":
                depth_sq = max(0, depth_sq - 1)
            elif ch == "{":
                depth_cu += 1
            elif ch == "}":
                depth_cu = max(0, depth_cu - 1)
            elif ch == sep and depth_sq == 0 and depth_cu == 0:
                parts.append("".join(buf).strip())
                buf.clear()
                continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def _find_key_colon(text: str) -> int:
    """Find the index of `:` separating a mapping key from its value outside quotes."""
    in_single = False
    in_double = False
    escaped = False
    depth_sq = 0
    depth_cu = 0
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "[":
                depth_sq += 1
            elif ch == "]":
                depth_sq = max(0, depth_sq - 1)
            elif ch == "{":
                depth_cu += 1
            elif ch == "}":
                depth_cu = max(0, depth_cu - 1)
            elif ch == ":" and depth_sq == 0 and depth_cu == 0:
                if idx + 1 == len(text) or text[idx + 1].isspace():
                    return idx
    return -1


def _parse_double_quoted(raw: str) -> str:
    """Decode a double-quoted YAML/JSON scalar string."""
    try:
        return str(json.loads(raw))
    except Exception:
        inner = raw[1:-1]
        return (
            inner.replace('\\"', '"')
            .replace("\\\\", "\\")
            .replace("\\n", "\n")
            .replace("\\t", "\t")
        )


def _parse_yaml_scalar(raw: str) -> Any:
    """Parse a scalar, inline list `[...]`, or inline dict `{...}`."""
    text = raw.strip()
    if not text:
        return ""
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return _parse_double_quoted(text)
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")

    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(item) for item in _split_top_level(inner) if item != ""]

    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        if not inner:
            return {}
        out: dict[str, Any] = {}
        for item in _split_top_level(inner):
            if not item:
                continue
            colon_idx = _find_key_colon(item)
            if colon_idx < 0:
                raise ValueError(f"Invalid inline mapping entry: {item!r}")
            k = _unquote_key(item[:colon_idx].strip())
            v = _parse_yaml_scalar(item[colon_idx + 1 :])
            out[k] = v
        return out

    lower = text.lower()
    if lower in ("true",):
        return True
    if lower in ("false",):
        return False
    if lower in ("null", "none", "~"):
        return None
    if lower in (".nan", ".inf", "+.inf", "-.inf"):
        return float("nan") if lower == ".nan" else float("-inf") if lower == "-.inf" else float("inf")
    if _INT_PATTERN.match(text):
        return int(text)
    if _FLOAT_PATTERN.match(text):
        return float(text)
    return text


def _unquote_key(raw: str) -> str:
    if len(raw) >= 2 and (
        (raw[0] == '"' and raw[-1] == '"') or (raw[0] == "'" and raw[-1] == "'")
    ):
        return str(_parse_yaml_scalar(raw))
    return raw


_BLOCK_SCALAR_HEADER_RE = re.compile(
    r"^(?P<style>[|>])(?:(?P<indent1>[1-9])(?P<chomp1>[-+])?|(?P<chomp2>[-+])(?P<indent2>[1-9])?)?$"
)


def _match_block_scalar_header(val_str: str) -> tuple[str, str, int | None] | None:
    """Parse an unquoted YAML block-scalar header (`|`, `|-`, `|+`, `>`, `>-`, `>+`)."""
    match = _BLOCK_SCALAR_HEADER_RE.match(val_str)
    if match is None:
        return None
    style = match.group("style")
    chomp = match.group("chomp1") or match.group("chomp2") or ""
    indent_str = match.group("indent1") or match.group("indent2")
    return style, chomp, (int(indent_str) if indent_str is not None else None)


def _next_yaml_line(raw_lines: list[str], pos: int) -> tuple[int, int, str] | None:
    """Advance to the next non-blank, non-comment, non-marker YAML line."""
    n = len(raw_lines)
    while pos < n:
        raw_line = raw_lines[pos]
        lead_len = len(raw_line) - len(raw_line.lstrip(" \t"))
        if "\t" in raw_line[:lead_len]:
            raise ValueError(f"Tabs are not permitted in YAML indentation: {raw_line!r}")
        cleaned = _strip_inline_comment(raw_line)
        stripped = cleaned.strip()
        if not stripped or stripped in ("---", "..."):
            pos += 1
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        return (pos, indent, stripped)
    return None


def _parse_yaml_block_scalar(
    raw_lines: list[str],
    start_pos: int,
    parent_indent: int,
    style: str,
    chomp: str,
    explicit_indent: int | None,
) -> tuple[str, int]:
    """Consume a YAML literal (`|`) or folded (`>`) block scalar starting at `start_pos`."""
    n = len(raw_lines)
    pos = start_pos
    block_indent: int | None = (
        parent_indent + explicit_indent if explicit_indent is not None else None
    )

    leading_blanks: list[str] = []
    if block_indent is None:
        while pos < n:
            line = raw_lines[pos]
            if line.strip(" ") == "":
                leading_blanks.append(line)
                pos += 1
                continue
            leading_spaces = len(line) - len(line.lstrip(" "))
            if leading_spaces <= parent_indent:
                if chomp == "+":
                    return ("\n" * len(leading_blanks), pos)
                return ("", pos)
            block_indent = leading_spaces
            for blank in leading_blanks:
                if len(blank) > block_indent:
                    raise ValueError(
                        "Block scalar leading blank line exceeds content indentation"
                    )
            break
        if block_indent is None:
            if chomp == "+":
                return ("\n" * len(leading_blanks), pos)
            return ("", pos)

    collected: list[tuple[bool, str]] = [(True, "") for _ in leading_blanks]
    while pos < n:
        line = raw_lines[pos]
        if line.strip(" ") == "":
            if len(line) <= block_indent:
                collected.append((True, ""))
            else:
                collected.append((False, line[block_indent:]))
            pos += 1
            continue
        leading_spaces = len(line) - len(line.lstrip(" "))
        if leading_spaces < block_indent:
            break
        collected.append((False, line[block_indent:]))
        pos += 1

    last_non_empty = -1
    for idx in range(len(collected) - 1, -1, -1):
        if not collected[idx][0]:
            last_non_empty = idx
            break

    if last_non_empty < 0:
        if chomp == "+":
            return ("\n" * len(collected), pos)
        return ("", pos)

    body_entries = collected[: last_non_empty + 1]
    trailing_empty = len(collected) - 1 - last_non_empty

    if style == "|":
        body = "\n".join(text for _is_empty, text in body_entries)
    else:
        parts: list[str] = []
        empty_run = 0
        prev_line: str | None = None
        for is_empty, text in body_entries:
            if is_empty:
                empty_run += 1
                continue
            if prev_line is None:
                if empty_run:
                    parts.append("\n" * empty_run)
                parts.append(text)
            else:
                prev_ind = prev_line[0] in (" ", "\t")
                curr_ind = text[0] in (" ", "\t")
                if prev_ind or curr_ind:
                    parts.append("\n" * (empty_run + 1))
                elif empty_run == 0:
                    parts.append(" ")
                else:
                    parts.append("\n" * empty_run)
                parts.append(text)
            prev_line = text
            empty_run = 0
        body = "".join(parts)

    if chomp == "-":
        return (body, pos)
    if chomp == "+":
        return (body + "\n" * (1 + trailing_empty), pos)
    return (body + "\n", pos)


def _tokenize_yaml_lines(text: str) -> list[tuple[int, str]]:
    """Return `(indent, content)` pairs skipping comments, blanks, and `---`/`...`."""
    raw_lines = text.splitlines()
    tokens: list[tuple[int, str]] = []
    pos = 0
    while True:
        nxt = _next_yaml_line(raw_lines, pos)
        if nxt is None:
            break
        line_idx, indent, stripped = nxt
        tokens.append((indent, stripped))
        pos = line_idx + 1
    return tokens


def _parse_yaml_block(
    raw_lines: list[str], pos: int, base_indent: int
) -> tuple[Any, int]:
    """Recursively parse an indented YAML mapping, sequence, or block scalar."""
    nxt = _next_yaml_line(raw_lines, pos)
    if nxt is None:
        return {}, len(raw_lines)
    line_idx, indent, first = nxt
    if indent < base_indent:
        return {}, pos
    header = _match_block_scalar_header(first)
    if header is not None:
        return _parse_yaml_block_scalar(
            raw_lines, line_idx + 1, base_indent, header[0], header[1], header[2]
        )
    if first == "-" or first.startswith("- "):
        return _parse_yaml_sequence(raw_lines, line_idx, indent)
    return _parse_yaml_mapping(raw_lines, line_idx, indent)


def _parse_yaml_sequence(
    raw_lines: list[str], pos: int, seq_indent: int
) -> tuple[list[Any], int]:
    items: list[Any] = []
    while True:
        nxt = _next_yaml_line(raw_lines, pos)
        if nxt is None:
            pos = len(raw_lines)
            break
        line_idx, indent, content = nxt
        if indent < seq_indent:
            break
        if indent != seq_indent or not (content == "-" or content.startswith("- ")):
            break

        raw_rest = content[1:] if len(content) > 1 else ""
        rest = raw_rest.strip()
        pos = line_idx + 1

        if not rest:
            peek = _next_yaml_line(raw_lines, pos)
            if peek is not None and peek[1] > seq_indent:
                val, pos = _parse_yaml_block(raw_lines, peek[0], peek[1])
                items.append(val)
            else:
                items.append(None)
            continue

        block_hdr = _match_block_scalar_header(rest)
        if block_hdr is not None:
            val, pos = _parse_yaml_block_scalar(
                raw_lines, pos, seq_indent, block_hdr[0], block_hdr[1], block_hdr[2]
            )
            items.append(val)
            continue

        colon_idx = _find_key_colon(rest)
        if colon_idx >= 0:
            item_indent = seq_indent + 1 + (len(raw_rest) - len(raw_rest.lstrip(" ")))
            k = _unquote_key(rest[:colon_idx].strip())
            v_str = rest[colon_idx + 1 :].strip()
            entry: dict[str, Any] = {}
            val_hdr = _match_block_scalar_header(v_str) if v_str else None
            if val_hdr is not None:
                entry[k], pos = _parse_yaml_block_scalar(
                    raw_lines, pos, item_indent, val_hdr[0], val_hdr[1], val_hdr[2]
                )
            elif v_str:
                entry[k] = _parse_yaml_scalar(v_str)
            else:
                peek = _next_yaml_line(raw_lines, pos)
                if peek is not None and peek[1] > item_indent:
                    entry[k], pos = _parse_yaml_block(raw_lines, peek[0], peek[1])
                elif (
                    peek is not None
                    and peek[1] == item_indent
                    and (peek[2] == "-" or peek[2].startswith("- "))
                ):
                    entry[k], pos = _parse_yaml_sequence(raw_lines, peek[0], item_indent)
                else:
                    entry[k] = None

            peek = _next_yaml_line(raw_lines, pos)
            if (
                peek is not None
                and peek[1] == item_indent
                and not (peek[2] == "-" or peek[2].startswith("- "))
            ):
                more, pos = _parse_yaml_mapping(raw_lines, peek[0], item_indent)
                entry.update(more)
            items.append(entry)
        else:
            items.append(_parse_yaml_scalar(rest))

    return items, pos


def _parse_yaml_mapping(
    raw_lines: list[str], pos: int, map_indent: int
) -> tuple[dict[str, Any], int]:
    mapping: dict[str, Any] = {}
    while True:
        nxt = _next_yaml_line(raw_lines, pos)
        if nxt is None:
            pos = len(raw_lines)
            break
        line_idx, indent, content = nxt
        if indent < map_indent:
            break
        if indent != map_indent or content == "-" or content.startswith("- "):
            break

        colon_idx = _find_key_colon(content)
        if colon_idx < 0:
            raise ValueError(f"Expected 'key: value' in YAML mapping, got {content!r}")
        key = _unquote_key(content[:colon_idx].strip())
        val_str = content[colon_idx + 1 :].strip()
        pos = line_idx + 1

        val_hdr = _match_block_scalar_header(val_str) if val_str else None
        if val_hdr is not None:
            mapping[key], pos = _parse_yaml_block_scalar(
                raw_lines, pos, map_indent, val_hdr[0], val_hdr[1], val_hdr[2]
            )
        elif val_str:
            mapping[key] = _parse_yaml_scalar(val_str)
        else:
            peek = _next_yaml_line(raw_lines, pos)
            if peek is not None and peek[1] > map_indent:
                mapping[key], pos = _parse_yaml_block(raw_lines, peek[0], peek[1])
            elif (
                peek is not None
                and peek[1] == map_indent
                and (peek[2] == "-" or peek[2].startswith("- "))
            ):
                mapping[key], pos = _parse_yaml_sequence(raw_lines, peek[0], map_indent)
            else:
                mapping[key] = None
    return mapping, pos


def _load_yaml_subset(text: str) -> dict[str, Any]:
    """Parse a clean YAML subset (dicts, lists, block scalars, comments, scalars) into a dict."""
    raw_lines = text.splitlines()
    first = _next_yaml_line(raw_lines, 0)
    if first is None:
        return {}
    parsed, next_pos = _parse_yaml_block(raw_lines, first[0], first[1])
    if not isinstance(parsed, dict):
        raise ValueError("Pipeline root YAML document must be a mapping")
    trailing = _next_yaml_line(raw_lines, next_pos)
    if trailing is not None:
        line_idx, _indent, content = trailing
        raise ValueError(f"Unexpected YAML content at line {line_idx + 1}: {content!r}")
    return parsed


def _format_yaml_scalar(value: Any) -> str:
    """Format a scalar value safely for zero-dep YAML subset round-tripping."""
    if isinstance(value, np.generic):
        value = value.item()
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and math.isnan(value):
        return ".nan"
    if isinstance(value, float) and math.isinf(value):
        return ".inf" if value > 0 else "-.inf"
    if isinstance(value, (int, float)):
        return repr(value)
    text = str(value)
    if text == "":
        return '""'
    lower = text.lower()
    needs_quote = (
        text != text.strip()
        or lower in ("true", "false", "null", "none", "~")
        or lower in (".nan", ".inf", "+.inf", "-.inf")
        or bool(_INT_PATTERN.match(text))
        or bool(_FLOAT_PATTERN.match(text))
        or text[0] in ("#", "-", "[", "{", '"', "'", "!", "&", "*", "|", ">", "%", "@", "`")
        or ": " in text
        or text.endswith(":")
        or " #" in text
        or "\n" in text
        or "\\" in text
        or "'" in text
    )
    if needs_quote:
        return json.dumps(text, ensure_ascii=False)
    return text


def _dump_yaml_lines(obj: Any, indent: int = 0) -> list[str]:
    prefix = " " * indent
    lines: list[str] = []
    if isinstance(obj, Mapping):
        if not obj:
            return [f"{prefix}{{}}"]
        for key, val in obj.items():
            k_str = _format_yaml_scalar(str(key))
            if isinstance(val, Mapping):
                if not val:
                    lines.append(f"{prefix}{k_str}: {{}}")
                else:
                    lines.append(f"{prefix}{k_str}:")
                    lines.extend(_dump_yaml_lines(val, indent + 2))
            elif isinstance(val, list):
                if not val:
                    lines.append(f"{prefix}{k_str}: []")
                elif all(not isinstance(item, (Mapping, list)) for item in val):
                    inline = ", ".join(_format_yaml_scalar(item) for item in val)
                    lines.append(f"{prefix}{k_str}: [{inline}]")
                else:
                    lines.append(f"{prefix}{k_str}:")
                    lines.extend(_dump_yaml_lines(val, indent + 2))
            else:
                lines.append(f"{prefix}{k_str}: {_format_yaml_scalar(val)}")
        return lines

    if isinstance(obj, list):
        if not obj:
            return [f"{prefix}[]"]
        for item in obj:
            if isinstance(item, Mapping):
                if not item:
                    lines.append(f"{prefix}- {{}}")
                else:
                    items_list = list(item.items())
                    first_k, first_v = items_list[0]
                    fk_str = _format_yaml_scalar(str(first_k))
                    if isinstance(first_v, Mapping) and first_v:
                        lines.append(f"{prefix}- {fk_str}:")
                        lines.extend(_dump_yaml_lines(first_v, indent + 4))
                    elif isinstance(first_v, list) and first_v and any(
                        isinstance(x, (Mapping, list)) for x in first_v
                    ):
                        lines.append(f"{prefix}- {fk_str}:")
                        lines.extend(_dump_yaml_lines(first_v, indent + 4))
                    elif isinstance(first_v, list):
                        inline = ", ".join(_format_yaml_scalar(x) for x in first_v)
                        lines.append(f"{prefix}- {fk_str}: [{inline}]")
                    else:
                        lines.append(f"{prefix}- {fk_str}: {_format_yaml_scalar(first_v)}")
                    if len(items_list) > 1:
                        rest_map = dict(items_list[1:])
                        lines.extend(_dump_yaml_lines(rest_map, indent + 2))
            elif isinstance(item, list):
                if not item:
                    lines.append(f"{prefix}- []")
                elif all(not isinstance(x, (Mapping, list)) for x in item):
                    inline = ", ".join(_format_yaml_scalar(x) for x in item)
                    lines.append(f"{prefix}- [{inline}]")
                else:
                    lines.append(f"{prefix}-")
                    lines.extend(_dump_yaml_lines(item, indent + 2))
            else:
                lines.append(f"{prefix}- {_format_yaml_scalar(item)}")
        return lines

    return [f"{prefix}{_format_yaml_scalar(obj)}"]


def _normalize_spec_dict(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Return a plain JSON/YAML-friendly copy of a pipeline mapping."""
    out = dict(spec)
    steps = out.get("steps")
    if isinstance(steps, Sequence) and not isinstance(steps, (str, bytes)):
        norm_steps: list[Any] = []
        for s in steps:
            if isinstance(s, PipelineStep):
                norm_steps.append(asdict(s))
            elif isinstance(s, Mapping):
                norm_steps.append(dict(s))
            else:
                norm_steps.append(s)
        out["steps"] = norm_steps
    return out


def load_pipeline(path_or_dict: str | os.PathLike[str] | Mapping[str, Any]) -> dict[str, Any]:
    """Load a pipeline specification from a dict, `.json` file, or `.yaml`/`.yml` file."""
    if isinstance(path_or_dict, Mapping):
        return _normalize_spec_dict(path_or_dict)

    path = pathlib.Path(path_or_dict)
    if not path.is_file():
        raise FileNotFoundError(f"Pipeline file not found: {path}")

    raw_text = path.read_text(encoding="utf-8")
    stripped = raw_text.lstrip()
    if path.suffix.lower() == ".json" or stripped.startswith("{"):
        parsed = json.loads(raw_text)
    else:
        parsed = _load_yaml_subset(raw_text)

    if not isinstance(parsed, dict):
        raise ValueError(f"Pipeline specification must be a mapping, got {type(parsed).__name__}")
    return _normalize_spec_dict(parsed)


def save_pipeline(
    spec: Mapping[str, Any],
    path: str | os.PathLike[str],
) -> pathlib.Path:
    """Save a pipeline specification dict to `.json` or `.yaml`/`.yml` with LF line endings."""
    if not isinstance(spec, Mapping):
        raise TypeError(f"Pipeline spec must be a mapping, got {type(spec).__name__}")
    out_path = pathlib.Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    normalized = _normalize_spec_dict(spec)
    if out_path.suffix.lower() == ".json":
        text = (
            json.dumps(
                normalized,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
                default=lambda o: (
                    o.item()
                    if isinstance(o, np.generic)
                    else (_ for _ in ()).throw(
                        TypeError(f"Object of type {type(o).__name__} is not JSON serializable")
                    )
                ),
            )
            + "\n"
        )
    else:
        text = "\n".join(_dump_yaml_lines(normalized)) + "\n"
    out_path.write_bytes(text.encode("utf-8"))
    return out_path


# ---------------------------------------------------------------------------
# Built-in step implementations & registry
# ---------------------------------------------------------------------------


def _unwrap_image_value(obj: Any) -> Any:
    """Unwrap tuple outputs such as `(aligned_imp, shifts)` or `(labels, n)`."""
    if isinstance(obj, tuple) and obj and isinstance(obj[0], (ImagePlus, np.ndarray)):
        return obj[0]
    return obj


def _coerce_inputs(inputs: Any, params: Mapping[str, Any]) -> tuple[list[Any], dict[str, Any]]:
    """Split resolved `inputs` into positional args or keyword mapping."""
    if inputs is None:
        return [], dict(params)
    if isinstance(inputs, Mapping):
        merged = dict(inputs)
        merged.update(params)
        return [], merged
    if isinstance(inputs, (list, tuple)):
        return list(inputs), dict(params)
    return [inputs], dict(params)


def _pick_image(
    inputs: Any,
    params: Mapping[str, Any],
    *,
    keys: tuple[str, ...] = ("image", "imp", "mask", "input"),
    allow_current: bool = True,
) -> Any:
    pos, kw = _coerce_inputs(inputs, params)
    for key in keys:
        if key in kw and kw[key] is not None:
            return _unwrap_image_value(kw[key])
    if pos:
        return _unwrap_image_value(pos[0])
    if allow_current:
        return WindowManager.current_image
    return None


def _ensure_psf(psf: Any, params: Mapping[str, Any], image: Any) -> np.ndarray:
    """Resolve `psf` from an array, `ImagePlus`, dict spec, or `psf_sigma` fallback."""
    if isinstance(psf, ImagePlus):
        return api.to_numpy(psf)
    if isinstance(psf, Mapping):
        kind = str(psf.get("type") or psf.get("kind") or "gaussian").lower()
        shape = tuple(int(d) for d in psf.get("shape", (11, 11)))
        if kind == "airy":
            return api.airy_psf(
                shape,
                wavelength_nm=float(psf.get("wavelength_nm", 520.0)),
                na=float(psf.get("na", 1.4)),
                pixel_size_nm=float(psf.get("pixel_size_nm", 65.0)),
                z_step_nm=psf.get("z_step_nm"),
                ri=float(psf.get("ri", 1.515)),
            )
        sigma = psf.get("sigma", 1.5)
        return api.gaussian_psf(shape, sigma)
    if psf is not None:
        return np.asarray(psf, dtype=np.float64)

    sigma = params.get("psf_sigma", params.get("sigma"))
    if sigma is not None:
        arr = api.to_numpy(image) if isinstance(image, ImagePlus) else np.asarray(image)
        shape = tuple(params.get("psf_shape", (11,) * min(arr.ndim, 3)))
        return api.gaussian_psf(shape, sigma)
    raise ValueError("Deconvolution step requires 'psf' (or 'psf_sigma') parameter/input")


def _op_open_image(
    inputs: Any,
    params: Mapping[str, Any],
    output: str | None,
    _ctx: dict[str, Any],
) -> ImagePlus:
    pos, kw = _coerce_inputs(inputs, params)
    path = kw.get("path") or kw.get("file") or kw.get("input_path")
    if path is None and pos:
        path = pos[0]
    if path is None:
        raise ValueError("'open' step requires 'path'")
    virtual = bool(kw.get("virtual", False))
    open_target: str | pathlib.Path = path.strip() if _is_url_string(path) else pathlib.Path(path)
    open_kwargs: dict[str, Any] = {"virtual": virtual}
    if kw.get("level") is not None:
        open_kwargs["level"] = kw["level"]
    if kw.get("scene") is not None:
        open_kwargs["scene"] = kw["scene"]
    if kw.get("position") is not None:
        open_kwargs["position"] = kw["position"]
    imp = api.open_image(open_target, **open_kwargs)
    if kw.get("title"):
        imp.title = str(kw["title"])
    WindowManager.set_current_image(imp)
    return imp


def _infer_save_format(path: pathlib.Path, explicit: str | None) -> str:
    if explicit:
        return str(explicit).strip().lower()
    lower = path.name.lower()
    if lower.endswith((".ome.zarr", ".zarr")):
        return "ome-zarr"
    if lower.endswith((".ome.tif", ".ome.tiff")):
        return "ome-tiff"
    if lower.endswith((".nii", ".nii.gz")):
        return "nifti"
    if lower.endswith((".mrc", ".map")):
        return "mrc"
    if lower.endswith(".nrrd"):
        return "nrrd"
    if lower.endswith(".png"):
        return "png"
    return "tiff"


def _op_save_image(
    inputs: Any,
    params: Mapping[str, Any],
    output: str | None,
    _ctx: dict[str, Any],
) -> pathlib.Path:
    imp = _pick_image(inputs, params)
    if imp is None:
        raise ValueError("'save' step requires an input image")
    raw_path = params.get("path") or params.get("output_path") or output
    if not raw_path:
        raise ValueError("'save' step requires 'path' (or step 'output')")
    target = pathlib.Path(raw_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fmt = _infer_save_format(target, params.get("format"))

    if fmt in ("ome-zarr", "ome_zarr", "zarr"):
        return _op_save_ome_zarr(inputs, {**params, "path": target}, output, _ctx)
    if fmt in ("ome-tiff", "ome_tiff", "ome-tif", "ome_tif"):
        return _op_save_ome_tiff(inputs, {**params, "path": target}, output, _ctx)
    if fmt == "nifti":
        return api.save_nifti(imp, target, compress=params.get("compress"))
    if fmt == "mrc":
        return api.save_mrc(imp, target)
    if fmt == "nrrd":
        return api.save_nrrd(imp, target, encoding=str(params.get("encoding", "raw")))
    if fmt == "png":
        IJ.save_as(imp, "PNG", str(target))
        return target
    if fmt in ("tif", "tiff"):
        IJ.save_as(imp, "Tiff", str(target))
        return target
    IJ.save_as(imp, fmt, str(target))
    return target


def _op_save_ome_tiff(
    inputs: Any,
    params: Mapping[str, Any],
    output: str | None,
    _ctx: dict[str, Any],
) -> pathlib.Path:
    imp = _pick_image(inputs, params)
    if imp is None:
        raise ValueError("'save_ome_tiff' step requires an input image")
    raw_path = params.get("path") or params.get("output_path") or output
    if not raw_path:
        raise ValueError("'save_ome_tiff' step requires 'path' (or step 'output')")
    target = pathlib.Path(raw_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return api.save_ome_tiff(
        imp,
        target,
        compression=params.get("compression"),
        channel_names=params.get("channel_names"),
    )


def _op_save_ome_zarr(
    inputs: Any,
    params: Mapping[str, Any],
    output: str | None,
    _ctx: dict[str, Any],
) -> pathlib.Path:
    from pyfiji.ext.zarr_writer import save_ome_zarr as _save_ome_zarr

    imp = _pick_image(inputs, params)
    if imp is None:
        raise ValueError("'save_ome_zarr' step requires an input image")
    raw_path = params.get("path") or params.get("output_path") or output
    if not raw_path:
        raise ValueError("'save_ome_zarr' step requires 'path' (or step 'output')")
    target = pathlib.Path(raw_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    levels = int(params.get("pyramid_levels", params.get("levels", 1)))
    chunks = params.get("chunks")
    if chunks is not None:
        chunks = tuple(int(c) for c in chunks)
    return _save_ome_zarr(
        imp,
        target,
        pyramid_levels=levels,
        downsample_mode=str(params.get("downsample_mode", "mean")),
        zarr_format=int(params.get("zarr_format", 2)),
        chunks=chunks,
        channel_names=params.get("channel_names"),
        overwrite=bool(params.get("overwrite", True)),
    )


def _check_ij_status() -> None:
    err = IJ.get_error_message()
    if err:
        raise RuntimeError(str(err))
    if macro.aborted():
        raise RuntimeError("ImageJ command or macro aborted")


def _op_ij_exec(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> Any:
    command = params.get("command") or params.get("cmd")
    if not command:
        raise ValueError("'ij.run' step requires 'command'")
    options = str(params.get("options", params.get("args", "")))
    imp = _pick_image(inputs, params, allow_current=True)
    if imp is not None and bool(params.get("duplicate", params.get("copy", False))):
        imp = imp.duplicate()
        WindowManager.set_current_image(imp)
    elif imp is not None:
        WindowManager.set_current_image(imp)

    IJ.get_error_message()
    macro.reset_abort()
    rtn = api.run(str(command), options, imp=imp) if imp is not None else api.run(str(command), options)
    _check_ij_status()
    if isinstance(rtn, ImagePlus):
        return rtn
    if imp is not None:
        return imp
    if WindowManager.current_image is not None:
        return WindowManager.current_image
    return rtn


def _op_ij_macro(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> Any:
    code = params.get("code") or params.get("macro")
    if not code:
        raise ValueError("'ij.macro' step requires 'code'")
    arg = str(params.get("arg", ""))
    imp = _pick_image(inputs, params, allow_current=True)
    if imp is not None:
        WindowManager.set_current_image(imp)

    IJ.get_error_message()
    macro.reset_abort()
    rtn = IJ.run_macro(str(code), arg)
    _check_ij_status()
    if rtn is not None:
        return rtn
    return WindowManager.current_image if WindowManager.current_image is not None else imp


def _op_shading_correction(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> np.ndarray | ImagePlus:
    _, kw = _coerce_inputs(inputs, params)
    image = _pick_image(inputs, params)
    if image is None:
        raise ValueError("'shading_correction' step requires an input image")
    flatfield = kw.get("flatfield")
    if isinstance(flatfield, ImagePlus):
        flatfield = api.to_numpy(flatfield)
    darkfield = kw.get("darkfield")
    if isinstance(darkfield, ImagePlus):
        darkfield = api.to_numpy(darkfield)
    poly_order = kw.get("poly_order", 2)
    if poly_order is not None:
        poly_order = int(poly_order)
    return api.shading_correction(
        image,
        flatfield=flatfield,
        darkfield=darkfield,
        poly_order=poly_order,
        preserve_mean=bool(kw.get("preserve_mean", True)),
    )


def _op_deconvolve_rl(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> np.ndarray | ImagePlus:
    _, kw = _coerce_inputs(inputs, params)
    image = _pick_image(inputs, params)
    if image is None:
        raise ValueError("'deconvolve_rl' step requires an input image")
    psf = _ensure_psf(kw.get("psf"), kw, image)
    return api.deconvolve_rl(
        image,
        psf,
        iterations=int(kw.get("iterations", 15)),
        damping=float(kw.get("damping", 0.0)),
        tv_weight=float(kw.get("tv_weight", 0.0)),
        clip_nonneg=bool(kw.get("clip_nonneg", True)),
        boundary=str(kw.get("boundary", "reflect")),
    )


def _op_deconvolve_wiener(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> np.ndarray | ImagePlus:
    _, kw = _coerce_inputs(inputs, params)
    image = _pick_image(inputs, params)
    if image is None:
        raise ValueError("'deconvolve_wiener' step requires an input image")
    psf = _ensure_psf(kw.get("psf"), kw, image)
    return api.deconvolve_wiener(
        image,
        psf,
        balance=float(kw.get("balance", 0.01)),
        boundary=str(kw.get("boundary", "reflect")),
    )


def _op_register_stack(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> tuple[ImagePlus, list[tuple[float, float]]]:
    _, kw = _coerce_inputs(inputs, params)
    imp = _pick_image(inputs, params)
    if imp is None:
        raise ValueError("'register_stack' step requires an input ImagePlus")
    return api.register_stack(
        imp,
        reference=str(kw.get("reference", "first")),
        channel=int(kw.get("channel", 1)),
        upsample_factor=int(kw.get("upsample_factor", 10)),
        mode=str(kw.get("mode", "translation")),
        show=False,
    )


def _op_label_objects_3d(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> tuple[np.ndarray, int]:
    _, kw = _coerce_inputs(inputs, params)
    mask = _pick_image(inputs, params, keys=("mask", "image", "imp", "input"))
    if mask is None:
        raise ValueError("'label_objects_3d' step requires a mask or image")
    if "threshold" in kw and kw["threshold"] is not None:
        arr = api.to_numpy(mask) if isinstance(mask, ImagePlus) else np.asarray(mask)
        mask = arr >= float(kw["threshold"])
    return api.label_objects_3d(mask, connectivity=int(kw.get("connectivity", 26)))


def _op_measure_objects_3d(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> list[dict[str, Any]]:
    from pyfiji.ext.analysis3d import measure_objects_3d as _measure_objects_3d

    pos, kw = _coerce_inputs(inputs, params)
    labels = kw.get("labels")
    if labels is None:
        labels = kw.get("mask")
    if labels is None and pos:
        labels = pos[0]
    labels = _unwrap_image_value(labels)
    if labels is None:
        raise ValueError("'measure_objects_3d' step requires 'labels'")
    if isinstance(labels, ImagePlus):
        labels_arr = api.to_numpy(labels)
    else:
        labels_arr = np.asarray(labels)

    intensity = kw.get("intensity")
    if intensity is None:
        intensity = kw.get("image")
    if intensity is None and len(pos) > 1:
        intensity = pos[1]
    intensity = _unwrap_image_value(intensity)

    spacing = kw.get("spacing")
    unit = kw.get("unit")
    int_arr: np.ndarray | None = None
    if isinstance(intensity, ImagePlus):
        int_arr = api.to_numpy(intensity)
        cal_spacing, cal_unit = api._calibration_spacing_and_unit(intensity, int_arr.ndim)
        if spacing is None and cal_spacing is not None:
            spacing = cal_spacing
        if unit is None and cal_unit is not None:
            unit = cal_unit
    elif intensity is not None:
        int_arr = np.asarray(intensity)

    if spacing is None:
        resolved_spacing: tuple[float, ...] = (1.0, 1.0) if labels_arr.ndim == 2 else (1.0, 1.0, 1.0)
    else:
        resolved_spacing = tuple(float(v) for v in spacing)
    resolved_unit = "pixel" if unit is None else str(unit)
    return _measure_objects_3d(
        labels_arr,
        intensity=int_arr,
        spacing=resolved_spacing,
        unit=resolved_unit,
    )


def _op_colocalize(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> Any:
    pos, kw = _coerce_inputs(inputs, params)
    ch1 = _unwrap_image_value(kw.get("ch1"))
    ch2 = _unwrap_image_value(kw.get("ch2"))
    if ch1 is None and len(pos) >= 1:
        ch1 = _unwrap_image_value(pos[0])
    if ch2 is None and len(pos) >= 2:
        ch2 = _unwrap_image_value(pos[1])

    if ch1 is not None and ch2 is None:
        src = ch1
    elif ch1 is None and ch2 is None:
        raw_src = kw.get("image")
        if raw_src is None:
            raw_src = kw.get("imp")
        src = _unwrap_image_value(raw_src)
    else:
        src = None

    if ch2 is None and isinstance(src, ImagePlus) and int(src.n_channels) >= 2:
        c1_idx = int(kw.get("channel1", 1)) - 1
        c2_idx = int(kw.get("channel2", 2)) - 1
        arr5d = api.to_numpy(src, hyperstack=True)
        ch1 = np.squeeze(arr5d[:, :, c1_idx, :, :])
        ch2 = np.squeeze(arr5d[:, :, c2_idx, :, :])
    elif ch2 is None and isinstance(src, np.ndarray) and src.ndim >= 3 and src.shape[0] >= 2 and (
        "ch1" not in kw and len(pos) < 2
    ):
        c1_idx = int(kw.get("channel1", 1)) - 1
        c2_idx = int(kw.get("channel2", 2)) - 1
        ch1 = src[c1_idx]
        ch2 = src[c2_idx]

    if ch1 is None or ch2 is None:
        raise ValueError("'colocalize' step requires 'ch1' and 'ch2' (or a multi-channel image)")

    return api.colocalize(
        ch1,
        ch2,
        mask=_unwrap_image_value(kw.get("mask")),
        roi=kw.get("roi"),
        threshold1=kw.get("threshold1"),
        threshold2=kw.get("threshold2"),
        costes_randomizations=int(kw.get("costes_randomizations", 0)),
        psf_radius=kw.get("psf_radius", 3),
        seed=int(kw.get("seed", 0)),
        joint_threshold=bool(kw.get("joint_threshold", False)),
    )


def _op_detect_spots(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> Any:
    _, kw = _coerce_inputs(inputs, params)
    image = _pick_image(inputs, params)
    if image is None:
        raise ValueError("'detect_spots' step requires an input image")
    return api.detect_spots(
        image,
        radius=float(kw.get("radius", 2.0)),
        threshold=float(kw.get("threshold", 0.0)),
        method=str(kw.get("method", "log")),
        subpixel=bool(kw.get("subpixel", True)),
        min_separation=kw.get("min_separation"),
        is_3d=bool(kw.get("is_3d", False)),
    )


def _op_track_spots(
    inputs: Any,
    params: Mapping[str, Any],
    _output: str | None,
    _ctx: dict[str, Any],
) -> Any:
    _, kw = _coerce_inputs(inputs, params)
    image = _pick_image(inputs, params)
    if image is None:
        raise ValueError("'track_spots' step requires an input image")
    extra: dict[str, Any] = {}
    if kw.get("channel") is not None:
        extra["channel"] = int(kw["channel"])
    if "use_calibration" in kw and kw["use_calibration"] is not None:
        extra["use_calibration"] = bool(kw["use_calibration"])
    if kw.get("voxel_size") is not None:
        extra["voxel_size"] = tuple(float(v) for v in kw["voxel_size"])
    if "allow_splits" in kw and kw["allow_splits"] is not None:
        extra["allow_splits"] = bool(kw["allow_splits"])
    if "allow_merges" in kw and kw["allow_merges"] is not None:
        extra["allow_merges"] = bool(kw["allow_merges"])
    if kw.get("max_split_distance") is not None:
        extra["max_split_distance"] = float(kw["max_split_distance"])
    if kw.get("max_merge_distance") is not None:
        extra["max_merge_distance"] = float(kw["max_merge_distance"])
    if kw.get("max_gap_distance") is not None:
        extra["max_gap_distance"] = float(kw["max_gap_distance"])
    if kw.get("spacing") is not None:
        extra["spacing"] = tuple(float(v) for v in kw["spacing"])
    return api.track_spots(
        image,
        radius=float(kw.get("radius", 2.0)),
        threshold=float(kw.get("threshold", 0.0)),
        method=str(kw.get("method", "log")),
        max_distance=float(kw.get("max_distance", 10.0)),
        max_gap_frames=int(kw.get("max_gap_frames", 0)),
        min_track_length=int(kw.get("min_track_length", 2)),
        subpixel=bool(kw.get("subpixel", True)),
        is_3d=bool(kw.get("is_3d", False)),
        **extra,
    )


def _op_export_qc_report(
    inputs: Any,
    params: Mapping[str, Any],
    output: str | None,
    ctx: dict[str, Any],
) -> pathlib.Path:
    out_path = params.get("output_path") or params.get("path") or output
    if not out_path:
        raise ValueError("'export_qc_report' step requires 'output_path' (or 'path' / 'output')")

    collected: list[Any] = []
    if isinstance(inputs, Mapping):
        for label, item in inputs.items():
            unwrapped = _unwrap_image_value(item)
            if isinstance(unwrapped, (ImagePlus, np.ndarray)):
                collected.append((str(label), unwrapped))
    elif isinstance(inputs, (list, tuple)):
        for item in inputs:
            unwrapped = _unwrap_image_value(item)
            if isinstance(unwrapped, (ImagePlus, np.ndarray)):
                collected.append(unwrapped)
    elif inputs is not None:
        unwrapped = _unwrap_image_value(inputs)
        if isinstance(unwrapped, (ImagePlus, np.ndarray)):
            collected.append(unwrapped)

    if not collected and params.get("images") is not None:
        for item in params["images"]:
            unwrapped = _unwrap_image_value(item)
            if isinstance(unwrapped, (ImagePlus, np.ndarray)):
                collected.append(unwrapped)

    if not collected:
        for step_id, val in ctx["outputs"].items():
            unwrapped = _unwrap_image_value(val)
            if isinstance(unwrapped, (ImagePlus, np.ndarray)):
                collected.append((step_id, unwrapped))

    if not collected and WindowManager.current_image is not None:
        collected.append(WindowManager.current_image)

    return api.export_qc_report(
        collected,
        pathlib.Path(out_path),
        title=str(params.get("title", f"Fijera QC Report - {ctx['name']}")),
        include_montage=bool(params.get("include_montage", True)),
        include_histograms=bool(params.get("include_histograms", True)),
        include_bids_json=bool(params.get("include_bids_json", False)),
        metadata=params.get("metadata"),
    )


_BUILTIN_STEPS: dict[str, Callable[[Any, Mapping[str, Any], str | None, dict[str, Any]], Any]] = {
    "open": _op_open_image,
    "save": _op_save_image,
    "save_ome_tiff": _op_save_ome_tiff,
    "save_ome_zarr": _op_save_ome_zarr,
    "ij.run": _op_ij_exec,
    "ij.macro": _op_ij_macro,
    "shading_correction": _op_shading_correction,
    "deconvolve_rl": _op_deconvolve_rl,
    "deconvolve_wiener": _op_deconvolve_wiener,
    "register_stack": _op_register_stack,
    "label_objects_3d": _op_label_objects_3d,
    "measure_objects_3d": _op_measure_objects_3d,
    "colocalize": _op_colocalize,
    "detect_spots": _op_detect_spots,
    "track_spots": _op_track_spots,
    "export_qc_report": _op_export_qc_report,
}


def _resolve_api_callable(op_name: str) -> Callable[..., Any] | None:
    if not op_name.startswith("api."):
        return None
    attr = op_name[4:]
    if not attr or attr.startswith("_"):
        return None
    if hasattr(api, attr):
        candidate = getattr(api, attr)
        if callable(candidate):
            return candidate
    return None


def _invoke_callable(
    fn: Callable[..., Any],
    inputs: Any,
    params: Mapping[str, Any],
    output: str | None,
    *,
    unwrap_images: bool | None = None,
) -> Any:
    """Invoke a custom step or `api.<name>` callable cleanly from `inputs`/`params`."""
    sig = inspect.signature(fn)
    param_list = list(sig.parameters.values())
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in param_list)
    has_var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in param_list)
    param_names = {p.name for p in param_list}
    positional_params = [
        p
        for p in param_list
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]

    if unwrap_images is None:
        mod_name = str(getattr(fn, "__module__", ""))
        should_unwrap = mod_name.startswith(("pyfiji.api", "fijera.api", "pyfiji.ext.", "fijera.ext."))
    else:
        should_unwrap = bool(unwrap_images)

    def _maybe_unwrap(val: Any, param_name: str | None = None) -> Any:
        if not should_unwrap or param_name in _MULTI_IMAGE_PARAM_NAMES:
            return val
        return _unwrap_image_value(val)

    pos_args: list[Any] = []
    kw_args: dict[str, Any] = {}

    if isinstance(inputs, list):
        for idx, item in enumerate(inputs):
            p_name = positional_params[idx].name if idx < len(positional_params) else None
            pos_args.append(_maybe_unwrap(item, p_name))
    elif isinstance(inputs, tuple):
        if should_unwrap and _unwrap_image_value(inputs) is not inputs:
            # Distinguish a tuple-returning single-image output such as `(aligned_imp, shifts)`,
            # `(labels, n_objects)`, or `(all_in_focus, height_map)` from an explicit multi-image
            # positional tuple `(img1, img2)` for 2-image functions like `colocalize(ch1, ch2)`.
            all_images = len(inputs) >= 2 and all(
                isinstance(item, (ImagePlus, np.ndarray)) for item in inputs
            )
            takes_two_images = (
                len(positional_params) >= 2
                and positional_params[1].name in _SINGLE_IMAGE_PARAM_NAMES
            )
            if all_images and takes_two_images:
                for idx, item in enumerate(inputs):
                    p_name = positional_params[idx].name if idx < len(positional_params) else None
                    pos_args.append(_maybe_unwrap(item, p_name))
            else:
                p_name = positional_params[0].name if positional_params else None
                pos_args.append(_maybe_unwrap(inputs, p_name))
        else:
            for idx, item in enumerate(inputs):
                p_name = positional_params[idx].name if idx < len(positional_params) else None
                pos_args.append(_maybe_unwrap(item, p_name))
    elif isinstance(inputs, Mapping):
        if "inputs" in param_names and "params" in param_names and "inputs" not in inputs:
            return fn(inputs=dict(inputs), params=dict(params))
        for k, v in inputs.items():
            if k in param_names or has_var_kw:
                kw_args[k] = _maybe_unwrap(v, k)
            elif len(inputs) == 1 and param_list and param_list[0].kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            ):
                pos_args.append(_maybe_unwrap(v, param_list[0].name))
            else:
                kw_args[k] = _maybe_unwrap(v, k)
    elif inputs is not None:
        p_name = positional_params[0].name if positional_params else None
        pos_args.append(_maybe_unwrap(inputs, p_name))

    for k, v in params.items():
        if k in param_names or has_var_kw:
            kw_args[k] = _maybe_unwrap(v, k)
        elif not has_var_kw:
            kw_args[k] = _maybe_unwrap(v, k)

    bound_pos_names = {p.name for p in positional_params[: len(pos_args)]}
    if (
        output is not None
        and "output" in param_names
        and "output" not in kw_args
        and "output" not in bound_pos_names
    ):
        kw_args["output"] = output
    fn_name = str(getattr(fn, "__name__", ""))
    if output is not None and fn_name.startswith(("save_", "export_")):
        for out_key in _OUTPUT_PATH_PARAM_NAMES:
            if out_key in param_names:
                if out_key not in kw_args and out_key not in bound_pos_names:
                    kw_args[out_key] = output
                break

    if pos_args and not has_var_pos:
        # Avoid double-binding if kw_args also contains a positionally bound param name
        for p in positional_params[: len(pos_args)]:
            kw_args.pop(p.name, None)

    return fn(*pos_args, **kw_args)


def register_step(name: str, fn: Callable[..., Any], *, overwrite: bool = True) -> None:
    """Register a custom pipeline step callable under `name`."""
    raw_name: Any = name
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError("Step name must be a non-empty string")
    if not callable(fn):
        raise TypeError(f"Step handler for {name!r} must be callable")
    clean = name.strip()
    if clean.startswith("api."):
        raise ValueError(f"Step name {clean!r} cannot use reserved 'api.' prefix")
    if not overwrite and (clean in _CUSTOM_STEPS or clean in _BUILTIN_STEPS):
        raise ValueError(f"Step {clean!r} is already registered")
    _CUSTOM_STEPS[clean] = fn


def unregister_step(name: str) -> bool:
    """Remove a custom step registered via `register_step`. Returns `True` if removed."""
    return _CUSTOM_STEPS.pop(str(name).strip(), None) is not None


def clear_custom_steps() -> None:
    """Clear all custom steps registered via `register_step`."""
    _CUSTOM_STEPS.clear()


def list_steps() -> list[str]:
    """Return sorted names of all registered built-in and custom pipeline steps."""
    return sorted(set(_BUILTIN_STEPS) | set(_CUSTOM_STEPS))


def _is_known_op(op_name: str) -> bool:
    return (
        op_name in _CUSTOM_STEPS
        or op_name in _BUILTIN_STEPS
        or _resolve_api_callable(op_name) is not None
    )


# ---------------------------------------------------------------------------
# Reference extraction, validation, and variable expansion
# ---------------------------------------------------------------------------


def _symbolic_output_name(output: Any) -> str | None:
    """Return `output` if it is a bare symbolic identifier (not a path or `${var}`)."""
    if not isinstance(output, str):
        return None
    stripped = output.strip()
    if not stripped or "${" in stripped:
        return None
    if "/" in stripped or "\\" in stripped or "." in stripped:
        return None
    if _IDENT_PATTERN.match(stripped):
        return stripped
    return None


def _extract_refs_from_value(
    value: Any,
    *,
    in_inputs: bool = False,
    input_key: str | None = None,
) -> list[tuple[str, bool]]:
    """Return `(ref_token, is_explicit_template)` references found recursively in `value`."""
    refs: list[tuple[str, bool]] = []
    if isinstance(value, str):
        matches = _REF_PATTERN.findall(value)
        if matches:
            for tok in matches:
                refs.append((tok, True))
        elif (
            in_inputs
            and input_key not in ("path", "file", "output_path")
            and _IDENT_PATTERN.match(value.strip())
        ):
            refs.append((value.strip(), False))
    elif isinstance(value, Mapping):
        for k, v in value.items():
            refs.extend(_extract_refs_from_value(v, in_inputs=in_inputs, input_key=str(k)))
    elif isinstance(value, (list, tuple)):
        for item in value:
            refs.extend(_extract_refs_from_value(item, in_inputs=in_inputs, input_key=input_key))
    return refs


def _coerce_step_mapping(raw_step: Any, index: int) -> tuple[dict[str, Any] | None, str | None]:
    if isinstance(raw_step, PipelineStep):
        return asdict(raw_step), None
    if isinstance(raw_step, Mapping):
        return dict(raw_step), None
    return None, f"Step at index {index} must be a mapping or PipelineStep"


def _build_dependency_graph(
    steps: list[dict[str, Any]],
    step_ids: set[str],
    output_to_step: dict[str, str],
    known_vars: set[str],
) -> tuple[dict[str, set[str]], list[str]]:
    """Build step dependency edges `step_id -> set(upstream_step_ids)` and collect ref errors."""
    deps: dict[str, set[str]] = {str(s["id"]): set() for s in steps}
    enabled_map: dict[str, bool] = {str(s["id"]): bool(s.get("enabled", True)) for s in steps}
    errors: list[str] = []

    for step in steps:
        sid = str(step["id"])
        step_enabled = enabled_map[sid]
        raw_refs: list[tuple[str, bool]] = []
        raw_refs.extend(_extract_refs_from_value(step.get("inputs"), in_inputs=True))
        raw_refs.extend(_extract_refs_from_value(step.get("params"), in_inputs=False))
        raw_refs.extend(_extract_refs_from_value(step.get("output"), in_inputs=False))

        for token, is_template in raw_refs:
            base = token.split(".", 1)[0]
            # Same order as runtime `_lookup_binding`: step bindings beat variables,
            # exact token before dotted base.
            target_step: str | None = None
            shadowed_by_var = False
            for name in (token, base):
                if name in step_ids:
                    target_step = name
                elif name in output_to_step:
                    target_step = output_to_step[name]
                elif is_template and name in known_vars:
                    shadowed_by_var = True
                if target_step is not None or shadowed_by_var:
                    break
            if shadowed_by_var:
                continue

            if target_step is None:
                if is_template:
                    errors.append(f"Unknown reference '${{{token}}}' in step '{sid}'")
                else:
                    errors.append(f"Unknown input reference '{token}' in step '{sid}'")
                continue

            if step_enabled and not enabled_map.get(target_step, True):
                errors.append(
                    f"Enabled step '{sid}' depends on disabled step '{target_step}'"
                )
            deps[sid].add(target_step)

    return deps, errors


def _collect_output_aliases(
    steps: list[dict[str, Any]], step_ids: set[str]
) -> tuple[dict[str, str], list[str]]:
    """Map symbolic `output` aliases to step ids; flag duplicates and step-id collisions."""
    alias_to_step: dict[str, str] = {}
    errors: list[str] = []
    for step in steps:
        sid = str(step["id"])
        sym = _symbolic_output_name(step.get("output"))
        if sym is None or sym == sid:
            continue
        if sym in step_ids:
            errors.append(f"Step '{sid}' output '{sym}' collides with step id '{sym}'")
        elif sym in alias_to_step:
            errors.append(
                f"Duplicate output name '{sym}' declared by steps '{alias_to_step[sym]}' and '{sid}'"
            )
        else:
            alias_to_step[sym] = sid
    return alias_to_step, errors


def _topological_order(step_order: list[str], deps: dict[str, set[str]]) -> tuple[list[str], list[str]]:
    """Return `(ordered_ids, cycle_ids)` preserving declaration order for ties."""
    rank = {sid: idx for idx, sid in enumerate(step_order)}
    dependents: dict[str, list[str]] = {sid: [] for sid in step_order}
    indegree: dict[str, int] = {sid: 0 for sid in step_order}

    for sid, upstreams in deps.items():
        for up in upstreams:
            if up == sid:
                indegree[sid] += 1
                dependents[up].append(sid)
            else:
                indegree[sid] += 1
                dependents[up].append(sid)

    heap: list[tuple[int, str]] = [
        (rank[sid], sid) for sid in step_order if indegree[sid] == 0
    ]
    heapq.heapify(heap)
    ordered: list[str] = []
    while heap:
        _, cur = heapq.heappop(heap)
        ordered.append(cur)
        for nxt in dependents[cur]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                heapq.heappush(heap, (rank[nxt], nxt))

    cycle_ids = [sid for sid in step_order if sid not in set(ordered)]
    return ordered, cycle_ids


def validate_pipeline(
    spec: str | os.PathLike[str] | Mapping[str, Any],
    *,
    variables: Mapping[str, Any] | None = None,
) -> list[str]:
    """Validate a pipeline spec and return a list of problem descriptions (empty if valid)."""
    if isinstance(spec, (str, os.PathLike)):
        loaded = load_pipeline(spec)
    elif isinstance(spec, Mapping):
        loaded = _normalize_spec_dict(spec)
    else:
        return [f"Pipeline spec must be a mapping or path, got {type(spec).__name__}"]

    raw_steps = loaded.get("steps")
    if not isinstance(raw_steps, list) or len(raw_steps) == 0:
        return ["Pipeline 'steps' must be a non-empty list"]

    errors: list[str] = []
    valid_steps: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, raw_step in enumerate(raw_steps):
        step_dict, err = _coerce_step_mapping(raw_step, idx)
        if err is not None or step_dict is None:
            errors.append(err or f"Invalid step at index {idx}")
            continue

        sid = step_dict.get("id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"Step at index {idx} is missing a non-empty string 'id'")
            continue
        sid = sid.strip()
        step_dict["id"] = sid

        if sid in seen_ids:
            errors.append(f"Duplicate step id: '{sid}'")
            continue
        seen_ids.add(sid)

        op_name = step_dict.get("op")
        if not isinstance(op_name, str) or not op_name.strip():
            errors.append(f"Step '{sid}' is missing a non-empty string 'op'")
        elif not _is_known_op(op_name.strip()):
            errors.append(f"Unknown step operation '{op_name}' in step '{sid}'")

        valid_steps.append(step_dict)

    known_vars: set[str] = set()
    spec_vars = loaded.get("variables")
    if isinstance(spec_vars, Mapping):
        known_vars.update(str(k) for k in spec_vars.keys())
    if variables is not None:
        known_vars.update(str(k) for k in variables.keys())

    if valid_steps:
        output_to_step, alias_errors = _collect_output_aliases(valid_steps, seen_ids)
        errors.extend(alias_errors)
        deps, ref_errors =_build_dependency_graph(valid_steps, seen_ids, output_to_step, known_vars)
        errors.extend(ref_errors)
        order_ids = [str(s["id"]) for s in valid_steps]
        _, cycle_ids = _topological_order(order_ids, deps)
        if cycle_ids:
            errors.append(f"Dependency cycle detected involving steps: {', '.join(cycle_ids)}")

    return errors


def _lookup_binding(token: str, bindings: Mapping[str, Any], variables: Mapping[str, Any]) -> Any:
    if token in bindings:
        return bindings[token]
    if token in variables:
        return variables[token]
    if "." in token:
        base, attr = token.split(".", 1)
        if base in bindings:
            obj = bindings[base]
            if attr.isdigit() and isinstance(obj, (list, tuple)):
                return obj[int(attr)]
            if isinstance(obj, Mapping) and attr in obj:
                return obj[attr]
            if attr.isidentifier() and not attr.startswith("_") and hasattr(obj, attr):
                return getattr(obj, attr)
        if base in variables and isinstance(variables[base], Mapping) and attr in variables[base]:
            return variables[base][attr]
    raise ValueError(f"Unresolved reference '${{{token}}}'")


def _expand_value(
    value: Any,
    bindings: Mapping[str, Any],
    variables: Mapping[str, Any],
    *,
    in_inputs: bool = False,
    input_key: str | None = None,
) -> Any:
    if isinstance(value, str):
        exact = _REF_PATTERN.fullmatch(value)
        if exact is not None:
            return _lookup_binding(exact.group(1), bindings, variables)
        if _REF_PATTERN.search(value):
            def _sub(match: re.Match[str]) -> str:
                return str(_lookup_binding(match.group(1), bindings, variables))

            return _REF_PATTERN.sub(_sub, value)
        if (
            in_inputs
            and input_key not in ("path", "file", "output_path")
            and _IDENT_PATTERN.match(value.strip())
        ):
            tok = value.strip()
            if tok in bindings:
                return bindings[tok]
            if tok in variables:
                return variables[tok]
        return value
    if isinstance(value, Mapping):
        return {
            str(k): _expand_value(
                v,
                bindings,
                variables,
                in_inputs=in_inputs,
                input_key=str(k),
            )
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [
            _expand_value(item, bindings, variables, in_inputs=in_inputs, input_key=input_key)
            for item in value
        ]
    if isinstance(value, tuple):
        return tuple(
            _expand_value(item, bindings, variables, in_inputs=in_inputs, input_key=input_key)
            for item in value
        )
    return value


# ---------------------------------------------------------------------------
# Checksums, provenance, and JSON serialization helpers
# ---------------------------------------------------------------------------


def _sha256_path(target: pathlib.Path) -> str | None:
    """Compute SHA-256 hex digest for an existing file or directory store."""
    if target.is_file():
        digest = hashlib.sha256()
        with target.open("rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()
    if target.is_dir():
        digest = hashlib.sha256()
        children = sorted(
            (p for p in target.rglob("*") if p.is_file()),
            key=lambda p: p.relative_to(target).as_posix(),
        )
        for child in children:
            rel = child.relative_to(target).as_posix().encode("utf-8")
            digest.update(rel)
            digest.update(b"\x00")
            with child.open("rb") as fh:
                while True:
                    chunk = fh.read(65536)
                    if not chunk:
                        break
                    digest.update(chunk)
            digest.update(b"\x00")
        return digest.hexdigest()
    return None


def _summarize_value_json(val: Any, *, truncate: bool = True) -> Any:
    """Return a JSON-serializable summary for step outputs and provenance."""
    if isinstance(val, np.generic):
        val = val.item()
    if isinstance(val, float) and not math.isfinite(val):
        return None
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, pathlib.Path):
        return str(val)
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
    if is_dataclass(val) and not isinstance(val, type):
        return {
            f.name: _summarize_value_json(getattr(val, f.name), truncate=truncate)
            for f in fields(val)
        }
    if isinstance(val, Mapping):
        return {str(k): _summarize_value_json(v, truncate=truncate) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        if truncate and len(val) > 32:
            return {
                "type": type(val).__name__,
                "length": len(val),
                "sample": [_summarize_value_json(v, truncate=True) for v in val[:5]],
            }
        return [_summarize_value_json(v, truncate=truncate) for v in val]
    return {"type": type(val).__name__, "repr": repr(val)}


def pipeline_result_to_dict(result: PipelineResult) -> dict[str, Any]:
    """Convert a `PipelineResult` into a 100% JSON-serializable dictionary."""
    return {
        "name": result.name,
        "dry_run": bool(result.dry_run),
        "elapsed_ms": _summarize_value_json(result.elapsed_ms, truncate=False),
        "steps": [_summarize_value_json(s, truncate=False) for s in result.steps],
        "artifacts": _summarize_value_json(dict(result.artifacts), truncate=False),
        "outputs": {k: _summarize_value_json(v, truncate=True) for k, v in result.outputs.items()},
        "provenance": _summarize_value_json(result.provenance, truncate=False),
    }


def _is_zarr_store(p: pathlib.Path) -> bool:
    """True for a directory that is a Zarr store (`.zarr`/`.ome.zarr` suffix or Zarr metadata file)."""
    if not p.is_dir():
        return False
    return p.name.lower().endswith(".zarr") or any(
        (p / meta).is_file() for meta in ("zarr.json", ".zarray", ".zgroup")
    )


def _write_report(result: PipelineResult, report_path: str | os.PathLike[str]) -> None:
    rp = pathlib.Path(report_path)
    rp.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(pipeline_result_to_dict(result), indent=2, allow_nan=False) + "\n"
    rp.write_bytes(text.encode("utf-8"))


def _collect_existing_file_paths(value: Any) -> list[pathlib.Path]:
    paths: list[pathlib.Path] = []
    if isinstance(value, (str, pathlib.Path)):
        if _is_url_string(value):
            return paths
        try:
            p = pathlib.Path(value)
            if p.is_file() or _is_zarr_store(p):
                paths.append(p)
        except OSError:
            pass
    elif isinstance(value, Mapping):
        for v in value.values():
            paths.extend(_collect_existing_file_paths(v))
    elif isinstance(value, (list, tuple)):
        for item in value:
            paths.extend(_collect_existing_file_paths(item))
    return paths


def _build_provenance(
    name: str,
    variables: Mapping[str, Any],
    input_checksums: dict[str, str],
    output_checksums: dict[str, str],
    *,
    dry_run: bool,
) -> dict[str, Any]:
    from pyfiji.ext.reproducibility import session_info

    session = session_info()
    combined = dict(input_checksums)
    combined.update(output_checksums)
    return {
        "pipeline_name": name,
        "dry_run": bool(dry_run),
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        "fijera_version": session.get("fijera_version", session["pyfiji_version"]),
        "pyfiji_version": session["pyfiji_version"],
        "python_version": session["python_version"],
        "platform": session["platform"],
        "variables": {str(k): _summarize_value_json(v) for k, v in variables.items()},
        "input_checksums": dict(input_checksums),
        "output_checksums": dict(output_checksums),
        "checksums": combined,
        "session": session,
    }


def _planned_artifact_path(step: PipelineStep, resolved_params: Mapping[str, Any], resolved_output: Any) -> str | None:
    if step.op in _SAVE_OPS:
        raw = None
        for key in _OUTPUT_PATH_PARAM_NAMES:
            if resolved_params.get(key):
                raw = resolved_params[key]
                break
        if not raw:
            raw = resolved_output
        if raw:
            return str(pathlib.Path(raw))
    return None


def _execute_step_handler(
    step: PipelineStep,
    resolved_inputs: Any,
    resolved_params: Mapping[str, Any],
    resolved_output: Any,
    ctx: dict[str, Any],
) -> Any:
    op = step.op
    if op in _CUSTOM_STEPS:
        return _invoke_callable(
            _CUSTOM_STEPS[op],
            resolved_inputs,
            resolved_params,
            resolved_output,
            unwrap_images=False,
        )
    if op in _BUILTIN_STEPS:
        return _BUILTIN_STEPS[op](resolved_inputs, resolved_params, resolved_output, ctx)
    api_fn = _resolve_api_callable(op)
    if api_fn is not None:
        return _invoke_callable(
            api_fn,
            resolved_inputs,
            resolved_params,
            resolved_output,
            unwrap_images=True,
        )
    raise ValueError(f"Unknown pipeline step operation: {op!r}")


def _collect_pipeline_images(obj: Any, seen: set[int], out: list[ImagePlus], *, _depth: int = 0) -> None:
    if obj is None or _depth > 3:
        return
    if isinstance(obj, ImagePlus):
        if id(obj) not in seen:
            seen.add(id(obj))
            out.append(obj)
        return
    if isinstance(obj, Mapping):
        for v in obj.values():
            _collect_pipeline_images(v, seen, out, _depth=_depth + 1)
        return
    if isinstance(obj, (list, tuple)):
        for item in obj:
            _collect_pipeline_images(item, seen, out, _depth=_depth + 1)


def run_pipeline(
    spec: str | os.PathLike[str] | Mapping[str, Any],
    *,
    variables: Mapping[str, Any] | None = None,
    dry_run: bool = False,
    report_path: str | os.PathLike[str] | None = None,
    methods_path: str | os.PathLike[str] | None = None,
    quarep_report_path: str | os.PathLike[str] | None = None,
    release_intermediates: bool = False,
) -> PipelineResult:
    """Validate and execute a declarative pipeline headlessly.

    Expands `${var}` variables and `${step_id}` bindings, runs enabled steps in
    dependency order (or plans without mutating files when `dry_run=True`), records
    SHA-256 checksums for existing input/output paths, and optionally writes a JSON
    provenance report to `report_path`. If a step raises, the partial report (with
    the failing step recorded as `"status": "error"`) is written before the original
    exception propagates.

    With `release_intermediates=True`, a step's value is dropped from the bindings
    and from `result.outputs` once its last enabled consumer has finished, so
    only terminal (unconsumed) steps remain in `result.outputs`. The default keeps
    every step's output.
    """
    loaded = load_pipeline(spec)
    pipeline_name = str(loaded.get("name") or (pathlib.Path(spec).stem if isinstance(spec, (str, os.PathLike)) else "pipeline"))

    merged_vars: dict[str, Any] = {}
    if isinstance(loaded.get("variables"), Mapping):
        merged_vars.update(loaded["variables"])
    if variables is not None:
        merged_vars.update({str(k): v for k, v in variables.items()})

    errors = validate_pipeline(loaded, variables=merged_vars)
    if errors:
        raise ValueError("Invalid pipeline: " + "; ".join(errors))

    steps_by_id: dict[str, PipelineStep] = {}
    raw_steps_list: list[dict[str, Any]] = []
    declaration_order: list[str] = []

    for raw in loaded["steps"]:
        step_dict = dict(raw) if isinstance(raw, Mapping) else asdict(raw)
        sid = str(step_dict["id"]).strip()
        step_obj = PipelineStep(
            id=sid,
            op=str(step_dict["op"]).strip(),
            params=dict(step_dict.get("params") or {}),
            inputs=step_dict.get("inputs"),
            output=step_dict.get("output"),
            enabled=bool(step_dict.get("enabled", True)),
        )
        steps_by_id[sid] = step_obj
        declaration_order.append(sid)
        raw_steps_list.append({**step_dict, "id": sid, "op": step_obj.op})

    output_to_step, _ = _collect_output_aliases(raw_steps_list, set(declaration_order))
    deps, _ = _build_dependency_graph(
        raw_steps_list,
        set(declaration_order),
        output_to_step,
        set(merged_vars.keys()),
    )
    exec_order, _ = _topological_order(declaration_order, deps)

    start_total = time.perf_counter()
    step_records: list[dict[str, Any]] = []
    artifacts: dict[str, str] = {}
    outputs: dict[str, Any] = {}
    bindings: dict[str, Any] = {}
    input_checksums: dict[str, str] = {}
    output_checksums: dict[str, str] = {}

    if dry_run:
        for sid in exec_order:
            step = steps_by_id[sid]
            if not step.enabled:
                step_records.append({
                    "id": step.id,
                    "op": step.op,
                    "enabled": False,
                    "status": "skipped",
                    "elapsed_ms": 0.0,
                    "artifact": None,
                })
                continue

            res_inputs = _expand_value(step.inputs, bindings, merged_vars, in_inputs=True)
            res_params = _expand_value(step.params, bindings, merged_vars, in_inputs=False)
            res_output = _expand_value(step.output, bindings, merged_vars, in_inputs=False)
            for p in _collect_existing_file_paths({"inputs": res_inputs, "params": res_params}):
                sha = _sha256_path(p)
                if sha is not None:
                    input_checksums[str(p)] = sha

            planned_art = _planned_artifact_path(step, res_params, res_output)
            if planned_art is not None:
                artifacts[step.id] = planned_art
                bindings[step.id] = planned_art
            else:
                bindings[step.id] = f"<planned:{step.id}>"
            sym = _symbolic_output_name(step.output)
            if sym is not None:
                bindings[sym] = bindings[step.id]

            step_records.append({
                "id": step.id,
                "op": step.op,
                "enabled": True,
                "status": "planned",
                "elapsed_ms": 0.0,
                "params": _summarize_value_json(res_params),
                "artifact": planned_art,
            })

        total_ms = round((time.perf_counter() - start_total) * 1000.0, 3)
        provenance = _build_provenance(
            pipeline_name, merged_vars, input_checksums, output_checksums, dry_run=True
        )
        result = PipelineResult(
            name=pipeline_name,
            steps=step_records,
            artifacts=artifacts,
            outputs=outputs,
            elapsed_ms=total_ms,
            provenance=provenance,
            dry_run=True,
        )
        if report_path is not None:
            _write_report(result, report_path)
        return result

    ext.install(None)
    prev_batch_mode = macro.batch_mode
    prev_log_listener = IJ.log_listener
    macro.batch_mode = True
    IJ.log_listener = None
    ctx: dict[str, Any] = {
        "name": pipeline_name,
        "variables": merged_vars,
        "outputs": outputs,
        "artifacts": artifacts,
    }

    # Enabled consumers still to run per step (only used by `release_intermediates`).
    pending: dict[str, set[str]] = {sid: set() for sid in exec_order}
    for sid in exec_order:
        if steps_by_id[sid].enabled:
            for up in deps[sid]:
                pending[up].add(sid)

    provenance_images: list[ImagePlus] = []
    seen_prov_imp_ids: set[int] = set()
    method_steps: list[dict[str, Any]] = []

    from pyfiji.ext.reproducibility import (
        _record_provenance_step,
        export_report as _export_quarep_report,
        suppress_provenance_steps as _suppress_provenance_steps,
        write_methods_bundle as _write_methods_bundle,
    )

    try:
        for sid in exec_order:
            step = steps_by_id[sid]
            if not step.enabled:
                step_records.append({
                    "id": step.id,
                    "op": step.op,
                    "enabled": False,
                    "status": "skipped",
                    "elapsed_ms": 0.0,
                    "artifact": None,
                })
                continue

            step_start = time.perf_counter()
            res_inputs = _expand_value(step.inputs, bindings, merged_vars, in_inputs=True)
            res_params = _expand_value(step.params, bindings, merged_vars, in_inputs=False)
            res_output = _expand_value(step.output, bindings, merged_vars, in_inputs=False)

            for p in _collect_existing_file_paths({"inputs": res_inputs, "params": res_params}):
                sha = _sha256_path(p)
                if sha is not None:
                    input_checksums[str(p)] = sha

            try:
                with _suppress_provenance_steps():
                    step_val = _execute_step_handler(
                        step, res_inputs, res_params, res_output, ctx
                    )
            except Exception as exc:
                step_ms = round((time.perf_counter() - step_start) * 1000.0, 3)
                step_records.append({
                    "id": step.id,
                    "op": step.op,
                    "enabled": True,
                    "status": "error",
                    "elapsed_ms": step_ms,
                    "error": str(exc) or type(exc).__name__,
                })
                if report_path is not None:
                    try:  # a failing report write must never mask the step's own exception
                        _write_report(
                            PipelineResult(
                                name=pipeline_name,
                                steps=step_records,
                                artifacts=artifacts,
                                outputs=outputs,
                                elapsed_ms=round((time.perf_counter() - start_total) * 1000.0, 3),
                                provenance=_build_provenance(
                                    pipeline_name, merged_vars, input_checksums,
                                    output_checksums, dry_run=False,
                                ),
                                dry_run=False,
                            ),
                            report_path,
                        )
                    except Exception:
                        pass
                raise

            step_ms = round((time.perf_counter() - step_start) * 1000.0, 3)
            outputs[step.id] = step_val
            bindings[step.id] = step_val
            sym = _symbolic_output_name(step.output)
            if sym is not None and sym != step.id:
                bindings[sym] = step_val
                outputs[sym] = step_val

            artifact_str: str | None = None
            if isinstance(step_val, pathlib.Path) or (
                step.op in _SAVE_OPS and isinstance(step_val, str)
            ):
                art_path = pathlib.Path(step_val)
                if art_path.exists():
                    artifact_str = str(art_path)
                    artifacts[step.id] = artifact_str
                    sha = _sha256_path(art_path)
                    if sha is not None:
                        output_checksums[artifact_str] = sha

            step_records.append({
                "id": step.id,
                "op": step.op,
                "enabled": True,
                "status": "ok",
                "elapsed_ms": step_ms,
                "artifact": artifact_str,
                "output_summary": _summarize_value_json(step_val),
            })

            step_images: list[ImagePlus] = []
            step_seen: set[int] = set()
            _collect_pipeline_images(res_inputs, step_seen, step_images)
            _collect_pipeline_images(step_val, step_seen, step_images)
            for imp_item in step_images:
                if id(imp_item) not in seen_prov_imp_ids:
                    seen_prov_imp_ids.add(id(imp_item))
                    provenance_images.append(imp_item)

            summarized_params = _summarize_value_json(res_params)
            param_dict = summarized_params if isinstance(summarized_params, Mapping) else {}
            method_steps.append({
                "name": step.op,
                "step_id": step.id,
                "params": dict(param_dict),
            })
            _record_provenance_step(
                step.op,
                params={"step_id": step.id, **param_dict},
                inputs=res_inputs,
                outputs=step_val,
                elapsed_ms=step_ms,
                images=step_images,
                metadata={"pipeline": pipeline_name, "artifact": artifact_str},
            )

            if release_intermediates:
                for up in deps[step.id]:
                    pending[up].discard(step.id)
                    if not pending[up]:
                        for key in (up, _symbolic_output_name(steps_by_id[up].output)):
                            if key is not None:
                                bindings.pop(key, None)
                                outputs.pop(key, None)
    finally:
        macro.set_options(None)
        IJ.log_listener = prev_log_listener
        macro.batch_mode = prev_batch_mode

    total_ms = round((time.perf_counter() - start_total) * 1000.0, 3)
    provenance = _build_provenance(
        pipeline_name, merged_vars, input_checksums, output_checksums, dry_run=False
    )
    result = PipelineResult(
        name=pipeline_name,
        steps=step_records,
        artifacts=artifacts,
        outputs=outputs,
        elapsed_ms=total_ms,
        provenance=provenance,
        dry_run=False,
    )
    if report_path is not None:
        _write_report(result, report_path)
    if methods_path is not None:
        _write_methods_bundle(
            methods_path,
            images=provenance_images,
            steps=method_steps,
            extra={"pipeline_name": pipeline_name, "elapsed_ms": total_ms},
        )
    if quarep_report_path is not None:
        _export_quarep_report(
            quarep_report_path,
            images=provenance_images,
            extra={
                "pipeline_name": pipeline_name,
                "steps": step_records,
                "artifacts": artifacts,
                "provenance": provenance,
            },
        )
    return result


# ---------------------------------------------------------------------------
# CLI formatting & variable parsing
# ---------------------------------------------------------------------------


def parse_cli_variables(items: Iterable[str]) -> dict[str, Any]:
    """Parse repeatable CLI `--set KEY=VALUE` pairs into typed Python variables."""
    parsed: dict[str, Any] = {}
    for item in items:
        key, sep, raw_val = str(item).partition("=")
        clean_key = key.strip()
        if not sep or not clean_key:
            raise ValueError(f"Invalid --set assignment {item!r}; expected KEY=VALUE")
        parsed[clean_key] = _parse_yaml_scalar(raw_val)
    return parsed


def format_pipeline_text(result: PipelineResult) -> str:
    """Format a `PipelineResult` as a concise human-readable summary table."""
    mode = "DRY-RUN" if result.dry_run else "RUN"
    lines = [
        f"Pipeline: {result.name} ({mode})",
        f"Steps: {len(result.steps)} | Artifacts: {len(result.artifacts)} | Elapsed: {result.elapsed_ms:.1f} ms",
    ]
    if not result.steps:
        return "\n".join(lines)

    lines.append("")
    lines.append(f"{'STATUS':<8} {'TIME(ms)':>10}  {'ID':<20}  {'OP':<22}  ARTIFACT")
    lines.append(f"{'-' * 8} {'-' * 10}  {'-' * 20}  {'-' * 22}  {'-' * 24}")
    for entry in result.steps:
        status = str(entry.get("status", "")).upper()
        ms = float(entry.get("elapsed_ms", 0.0))
        sid = str(entry.get("id", ""))
        op = str(entry.get("op", ""))
        art = str(entry.get("artifact") or "")
        lines.append(f"{status:<8} {ms:>10.1f}  {sid:<20}  {op:<22}  {art}")
    return "\n".join(lines)
