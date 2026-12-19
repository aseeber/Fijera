"""NOT A TRANSCRIPTION — Layer-B headless folder batch runner (`pyfiji.ext.batch`, ADR 0023).

Discovers microscopy files in a directory using deterministic sorted globs and runs an
ImageJ `.ijm` macro, `--eval` macro snippet, `.py` Python script, or registered menu
command headlessly across each file without touching Qt or `PySide6`.
"""
from __future__ import annotations

import csv
import fnmatch
import json
import math
import os
import pathlib
import shutil
import time
from collections.abc import Iterable
from typing import Any

import numpy as np

from pyfiji import api, ext
from pyfiji.ij1 import analyzer, executer, macro
from pyfiji.ij1.ij import IJ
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
}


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
) -> pathlib.Path | None:
    if resolved_out is None:
        return None
    try:
        rel = file_path.relative_to(resolved_input)
    except ValueError:
        rel = pathlib.Path(file_path.name)
    if norm_format is None:
        target_name = file_path.name
    else:
        stem = _strip_image_suffix(file_path.name)
        target_name = f"{stem}{_OUTPUT_FORMAT_EXT[norm_format]}"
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


def _read_json_dict(path: pathlib.Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _zarr_store_is_complete(store: pathlib.Path) -> bool:
    """True for an OME-Zarr store with root and level-0 metadata (v2 or v3 layout)."""
    if not store.is_dir():
        return False
    v3 = (store / "zarr.json", store / "0" / "zarr.json")
    if all(p.is_file() for p in v3):
        root = _read_json_dict(v3[0])
        attrs = root.get("attributes") if root is not None else None
        return (
            isinstance(attrs, dict)
            and "ome" in attrs
            and _read_json_dict(v3[1]) is not None
        )
    v2 = (store / ".zgroup", store / ".zattrs", store / "0" / ".zarray")
    if not all(p.is_file() for p in v2):
        return False
    zattrs = _read_json_dict(v2[1])
    return (
        _read_json_dict(v2[0]) is not None
        and zattrs is not None
        and "multiscales" in zattrs
        and _read_json_dict(v2[2]) is not None
    )


def _target_is_complete(target: pathlib.Path) -> bool:
    """True only when `target` is a non-empty file or a complete OME-Zarr store."""
    try:
        if target.is_dir():
            return target.name.lower().endswith(_ZARR_SUFFIXES) and _zarr_store_is_complete(target)
        return target.is_file() and target.stat().st_size > 0
    except OSError:
        return False


def _remove_stale_target(target: pathlib.Path) -> None:
    """Delete an earlier (possibly partial) artifact so a silent save failure cannot pass."""
    if target.is_dir():
        shutil.rmtree(target)
    elif target.exists() or target.is_symlink():
        target.unlink()


def _validate_batch_plan(
    files: list[pathlib.Path],
    resolved_input: pathlib.Path,
    resolved_out: pathlib.Path | None,
    norm_format: str | None,
) -> None:
    """Reject colliding or aliased output paths before any output is created."""
    if resolved_out is None:
        return
    owners: dict[str, pathlib.Path] = {}
    for file_path in files:
        target = _plan_target_output(file_path, resolved_input, resolved_out, norm_format)
        if target is None:
            continue
        if os.path.normcase(str(file_path.resolve())) == os.path.normcase(str(target.resolve())):
            raise ValueError(f"Output path would overwrite its own input: {file_path}")
        key = os.path.normcase(str(target.resolve())).casefold()
        if key in owners:
            raise ValueError(
                f"Output path collision: {owners[key]} and {file_path} both map to {target}"
            )
        owners[key] = file_path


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
    for imp in (
        list(WindowManager.images)
        + list(Interpreter.imageTable or ())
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


def _write_results_csv(
    csv_path: pathlib.Path,
    rows: list[dict[str, Any]],
) -> pathlib.Path:
    """Write aggregated batch rows to an RFC-4180 LF CSV file."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    base_cols = ["file", "rel_path", "row_index"]
    columns: list[str] = list(base_cols)
    seen: set[str] = set(base_cols)
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                columns.append(key)

    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=columns,
            lineterminator="\n",
            extrasaction="ignore",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {col: ("" if row.get(col) is None else row.get(col)) for col in columns}
            )
    return csv_path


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
) -> dict[str, Any]:
    """Run a macro, `--eval` snippet, `.py` script, or command across `input_dir` headlessly.

    Returns a JSON-serializable summary dict with overall counts, elapsed timing, and
    per-file metadata, results row counts, captured logs, and errors.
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

    if (
        macro_path is None
        and eval_code is None
        and script_path is None
        and run_command is None
        and norm_format is None
        and not dry_run
    ):
        raise ValueError(
            "At least one of macro_path, eval_code, script_path, run_command, or output_format must be provided"
        )
    if norm_format is not None and out_dir is None:
        raise ValueError("out_dir must be provided when output_format is specified")

    resolved_input = pathlib.Path(input_dir)
    resolved_out: pathlib.Path | None = pathlib.Path(out_dir) if out_dir is not None else None
    exclude_dirs: list[pathlib.Path] = []
    if resolved_out is not None:
        out_abs, in_abs = resolved_out.resolve(), resolved_input.resolve()
        if out_abs != in_abs and out_abs.is_relative_to(in_abs):
            exclude_dirs.append(resolved_out)
    files = discover_files(
        resolved_input, pattern=pattern, recursive=recursive, exclude_dirs=exclude_dirs
    )
    _validate_batch_plan(files, resolved_input, resolved_out, norm_format)
    if resolved_out is not None and not dry_run:
        resolved_out.mkdir(parents=True, exist_ok=True)

    ijm_text: str | None = None
    resolved_macro: pathlib.Path | None = None
    py_script_path: pathlib.Path | None = None
    py_code_obj: Any = None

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
        py_code_obj = compile(py_source, str(py_script_path), "exec")

    batch_start = time.perf_counter()
    file_entries: list[dict[str, Any]] = []
    aggregated_results: list[dict[str, Any]] = []
    qc_items: list[tuple[str, Any]] = []
    succeeded = 0
    failed = 0
    skipped = 0
    planned = 0

    if dry_run:
        for file_path in files:
            target_out = _plan_target_output(file_path, resolved_input, resolved_out, norm_format)
            if resume and target_out is not None and _target_is_complete(target_out):
                item_status = "skipped"
                skipped += 1
            else:
                item_status = "planned"
                planned += 1
            file_entries.append(
                {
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
            )
    else:
        ext.install(None)

        prev_batch_mode = macro.batch_mode
        prev_temp_show_mode = macro.temp_show_mode
        prev_log_listener = IJ.log_listener
        prev_file_path = Macro_Runner.file_path
        prev_env_input = os.environ.get("PYFIJI_INPUT_FILE")
        prev_env_output = os.environ.get("PYFIJI_OUTPUT_DIR")

        try:
            IJ.log_listener = None
            for file_path in files:
                target_out = _plan_target_output(file_path, resolved_input, resolved_out, norm_format)
                if resume and target_out is not None and _target_is_complete(target_out):
                    skipped += 1
                    file_entries.append(
                        {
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
                    )
                    continue

                item_start = time.perf_counter()
                imp = None
                title: str | None = None
                shape: list[int] | None = None
                error_msg: str | None = None
                status = "ok"

                _reset_item_state()
                macro.batch_mode = True
                arg_str = _build_macro_arg(file_path, resolved_out, macro_arg)
                os.environ["PYFIJI_INPUT_FILE"] = str(file_path)
                os.environ["PYFIJI_OUTPUT_DIR"] = (
                    str(resolved_out) if resolved_out is not None else ""
                )

                try:
                    imp = api.open_image(file_path, virtual=virtual)
                    WindowManager.set_current_image(imp)
                    title = imp.title
                    shape = [int(dim) for dim in imp.planes.shape]

                    if ijm_text is not None and resolved_macro is not None:
                        Macro_Runner.file_path = str(resolved_macro)
                        _run_ijm_code(ijm_text, arg_str)
                        _check_ij_abort_or_error()

                    if py_code_obj is not None and py_script_path is not None:
                        Macro_Runner.file_path = str(py_script_path)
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
                        }
                        exec(py_code_obj, py_ns)
                        _check_ij_abort_or_error()

                    if eval_code is not None:
                        _run_ijm_code(eval_code, arg_str)
                        _check_ij_abort_or_error()

                    if run_command is not None:
                        executer.run(run_command)
                        _check_ij_abort_or_error()

                    if norm_format is not None and target_out is not None:
                        out_imp = WindowManager.current_image or imp
                        target_out.parent.mkdir(parents=True, exist_ok=True)
                        if norm_format != "ome-zarr":
                            _remove_stale_target(target_out)
                        if norm_format == "ome-zarr":
                            from pyfiji.ext.zarr_writer import save_ome_zarr

                            save_ome_zarr(
                                out_imp,
                                target_out,
                                pyramid_levels=pyr_int,
                                downsample_mode=downsample_mode,
                                zarr_format=zarr_fmt_int,
                                overwrite=True,
                            )
                        elif norm_format == "ome-tiff":
                            api.save_ome_tiff(out_imp, target_out)
                        elif norm_format == "tiff":
                            IJ.save_as(out_imp, "Tiff", str(target_out))
                        elif norm_format == "png":
                            IJ.save_as(out_imp, "PNG", str(target_out))
                        _check_ij_abort_or_error()
                        if not _target_is_complete(target_out):
                            raise RuntimeError(
                                f"Export produced no complete output at {target_out}"
                            )

                    if qc_report_path is not None:
                        from pyfiji.ext.reporting import make_qc_preview

                        preview_imp = WindowManager.current_image or imp
                        if preview_imp is not None:
                            # Keep only the compact preview; full-res pixels die with the item.
                            qc_items.append(make_qc_preview(preview_imp, label=file_path.name))
                            preview_imp = None

                    succeeded += 1
                except Exception as exc:
                    status = "error"
                    error_msg = str(exc) or type(exc).__name__
                    failed += 1
                finally:
                    logs_snapshot = [str(entry) for entry in IJ.logs]
                    results_rows = int(analyzer.get_counter())
                    if status != "error" and (collect_results or results_csv_path is not None):
                        aggregated_results.extend(
                            _harvest_results_table(
                                analyzer.get_results_table(),
                                file_path,
                                resolved_input,
                            )
                        )
                    item_elapsed_ms = round((time.perf_counter() - item_start) * 1000.0, 3)

                    _close_all_session_images(imp)
                    _reset_item_state()

                    file_entries.append(
                        {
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
                    )

                if status == "error" and not continue_on_error:
                    break
        finally:
            if prev_env_input is None:
                os.environ.pop("PYFIJI_INPUT_FILE", None)
            else:
                os.environ["PYFIJI_INPUT_FILE"] = prev_env_input

            if prev_env_output is None:
                os.environ.pop("PYFIJI_OUTPUT_DIR", None)
            else:
                os.environ["PYFIJI_OUTPUT_DIR"] = prev_env_output

            Macro_Runner.file_path = prev_file_path
            IJ.log_listener = prev_log_listener
            macro.batch_mode = prev_batch_mode
            macro.temp_show_mode = prev_temp_show_mode

    csv_out: pathlib.Path | None = None
    if results_csv_path is not None and not dry_run:
        csv_out = _write_results_csv(pathlib.Path(results_csv_path), aggregated_results)

    total_elapsed_ms = round((time.perf_counter() - batch_start) * 1000.0, 3)
    summary: dict[str, Any] = {
        "input_dir": str(resolved_input),
        "output_dir": str(resolved_out) if resolved_out is not None else None,
        "pattern": pattern,
        "output_format": norm_format,
        "dry_run": bool(dry_run),
        "resume": bool(resume),
        "total": len(files),
        "succeeded": succeeded,
        "skipped": skipped,
        "planned": planned,
        "failed": failed,
        "elapsed_ms": total_elapsed_ms,
        "files": file_entries,
        "aggregated_results": aggregated_results,
        "results_csv": str(csv_out) if csv_out is not None else None,
    }

    if qc_report_path is not None and not dry_run:
        from pyfiji.ext.reporting import export_qc_report

        qc_path = export_qc_report(
            summary,
            qc_report_path,
            title=f"PyFiji Batch QC Report - {resolved_input.name}",
            images=qc_items,
        )
        summary["qc_report"] = str(qc_path)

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
        line = f"{status:<7} {rows:>5} {ms:>10.1f}  {shape_str:<18}  {name}"
        if entry.get("error"):
            line += f"  [error: {entry['error']}]"
        lines.append(line)

    return "\n".join(lines)
