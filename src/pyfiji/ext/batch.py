"""NOT A TRANSCRIPTION — Layer-B headless folder batch runner (`pyfiji.ext.batch`, ADR 0023).

Discovers microscopy files in a directory using deterministic sorted globs and runs an
ImageJ `.ijm` macro, `--eval` macro snippet, `.py` Python script, or registered menu
command headlessly across each file without touching Qt or `PySide6`.
"""
from __future__ import annotations

import json
import os
import pathlib
import time
from typing import Any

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
) -> list[pathlib.Path]:
    """Return a deterministic sorted list of matching files inside `input_dir`.

    Supports comma-separated glob patterns (for example `"*.tif,*.tiff,*.ome.tif,*.npy"`),
    optional recursive traversal (`rglob`), deduplication across overlapping patterns,
    and filtering of hidden or temporary files.
    """
    root = pathlib.Path(input_dir)
    if not root.exists():
        raise FileNotFoundError(f"Input directory does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {root}")

    patterns = [p.strip() for p in str(pattern).split(",") if p.strip()]
    if not patterns:
        raise ValueError("pattern must contain at least one non-empty glob")

    seen: dict[str, pathlib.Path] = {}
    for pat in patterns:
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
            dedup_key = os.path.normcase(str(candidate.resolve()))
            if dedup_key not in seen:
                seen[dedup_key] = candidate

    return sorted(seen.values(), key=lambda p: p.relative_to(root).as_posix())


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
) -> dict[str, Any]:
    """Run a macro, `--eval` snippet, `.py` script, or command across `input_dir` headlessly.

    Returns a JSON-serializable summary dict with overall counts, elapsed timing, and
    per-file metadata, results row counts, captured logs, and errors.
    """
    if (
        macro_path is None
        and eval_code is None
        and script_path is None
        and run_command is None
    ):
        raise ValueError(
            "At least one of macro_path, eval_code, script_path, or run_command must be provided"
        )

    resolved_input = pathlib.Path(input_dir)
    files = discover_files(resolved_input, pattern=pattern, recursive=recursive)

    resolved_out: pathlib.Path | None = None
    if out_dir is not None:
        resolved_out = pathlib.Path(out_dir)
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

    if py_script_path is not None:
        py_source = py_script_path.read_text(encoding=MACRO_CHARSET)
        py_code_obj = compile(py_source, str(py_script_path), "exec")

    ext.install(None)

    prev_batch_mode = macro.batch_mode
    prev_temp_show_mode = macro.temp_show_mode
    prev_log_listener = IJ.log_listener
    prev_file_path = Macro_Runner.file_path
    prev_env_input = os.environ.get("PYFIJI_INPUT_FILE")
    prev_env_output = os.environ.get("PYFIJI_OUTPUT_DIR")

    batch_start = time.perf_counter()
    file_entries: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0

    try:
        IJ.log_listener = None
        for file_path in files:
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

                succeeded += 1
            except Exception as exc:
                status = "error"
                error_msg = str(exc) or type(exc).__name__
                failed += 1
            finally:
                logs_snapshot = [str(entry) for entry in IJ.logs]
                results_rows = int(analyzer.get_counter())
                item_elapsed_ms = round((time.perf_counter() - item_start) * 1000.0, 3)

                _close_all_session_images(imp)
                _reset_item_state()

                file_entries.append(
                    {
                        "path": str(file_path),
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

    total_elapsed_ms = round((time.perf_counter() - batch_start) * 1000.0, 3)
    summary: dict[str, Any] = {
        "input_dir": str(resolved_input),
        "output_dir": str(resolved_out) if resolved_out is not None else None,
        "pattern": pattern,
        "total": len(files),
        "succeeded": succeeded,
        "failed": failed,
        "elapsed_ms": total_elapsed_ms,
        "files": file_entries,
    }

    if write_summary and resolved_out is not None:
        summary_file = resolved_out / "batch_summary.json"
        summary_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    return summary


def format_batch_text(summary: dict[str, Any]) -> str:
    """Format a `run_batch_folder` summary dict as a crisp human-readable table."""
    lines = [
        f"Batch input: {summary['input_dir']} (pattern: {summary['pattern']})",
        f"Output dir: {summary['output_dir'] or '(none)'}",
        (
            f"Summary: total={summary['total']} succeeded={summary['succeeded']} "
            f"failed={summary['failed']} elapsed={summary['elapsed_ms']:.1f} ms"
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
