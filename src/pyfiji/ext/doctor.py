"""NOT A TRANSCRIPTION — static ImageJ (.ijm) macro compatibility preflight (`fijera --doctor`).

ij1 has no such tool: a macro's first contact with ImageJ is running it, and an
unregistered `run("...")` string is only discovered at the statement that reaches
`Executer`. That is fine for a desktop with every Fiji `.jar` on its class path and
wrong for Fijera, whose scope is **bare IJ1 in pure Python** — a user arriving with a
Fiji macro mostly wants to know, before running anything, which of its lines this
project can execute, which name an external Java plugin that will never be here, and
which name a refusal that is already written down with a reason.

So this module answers that question *statically*, by reading tables other modules
already own and inventing nothing:

* `executer.COMMANDS` — the registered command labels and the class each maps to; a
  class in `executer.REFUSALS` means the row is a documented refusal rather than a gap
  in this report. `executer.MECHANISM_GAPS`, `executer.NO_FAITHFUL_FORM` and
  `executer.LADDER_GAPS` supply the *reason* text those refusals carry.
* `pyfiji.ext.readers.BUILTIN_EXTENSIONS` / `OME_TIFF_EXTENSIONS` / `VENDOR_EXTENSIONS`
  — the Layer-B reader surface, for `open("...")` with a literal path.
* `pyfiji.ext.auto_threshold`'s cleanroom label, which is a registered command only
  after `ext.install()` and so has to be named here to be seen from a cold process.

**Two invariants this module must not break.** It never imports `PySide6` or
`pyfiji.ui` (the preflight is for headless and CI installs, which is where the question
gets asked), and it never writes to `executer.COMMANDS` or to the menus. A
Bio-Formats string is *reported*, never *registered*: registering it would make
`invented == 0` false and would promise a plugin that is not here.
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
from collections.abc import Sequence
from typing import Any

__all__ = [
    "BIOFORMATS_COMMANDS",
    "CORE_EXTENSIONS",
    "FIJI_JAR_PLUGINS",
    "UNSUPPORTED_EXTENSIONS",
    "check_macro_files",
    "check_macro_text",
    "format_doctor_text",
]

#: The Bio-Formats command family. These are the strings a Fiji macro recorder writes
#: for `Plugins ▸ Bio-Formats`; none of them is in bare IJ1, and none is registered
#: here — see the module docstring on `invented == 0`.
BIOFORMATS_COMMANDS = (
    "Bio-Formats Importer",
    "Bio-Formats Windowless Importer",
    "Bio-Formats Exporter",
    "Bio-Formats Macro Extensions",
    "Bio-Formats",
)

#: External Fiji Java plugins seen often enough in published macros to be worth naming
#: explicitly, so the report says *why* rather than merely "unrecognized".
FIJI_JAR_PLUGINS = (
    "TrackMate",
    "StarDist 2D",
    "Trainable Weka Segmentation",
    "Labkit",
    "BigDataViewer",
    "CLIJ2 Macro Extensions",
    "3D Manager",
    "Grid/Collection stitching",
)

#: Extensions ij1's own `Opener` handles plus the formats this project writes or reads
#: without any optional package. Ordered longest-first at match time so `.ome.tif`
#: beats `.tif` and `.nii.gz` beats `.gz`.
CORE_EXTENSIONS = (
    ".ome.tif", ".ome.tiff", ".tif", ".tiff",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    ".pgm", ".ppm", ".pbm",
    ".fits", ".dcm", ".dicom", ".avi",
    ".roi", ".zip", ".lut", ".txt", ".csv", ".ijm",
    ".nii.gz", ".nii", ".mrc", ".map", ".nrrd", ".npy", ".npz",
)

#: Proprietary slide/microscope formats with no Fijera reader and no optional package
#: that would add one. Bio-Formats reads these in Fiji; nothing here does.
UNSUPPORTED_EXTENSIONS = (".vsi", ".oir", ".ims", ".svs", ".ndpi", ".lsm", ".sld")

#: Optional-package backing for each vendor extension, as `pyfiji.ext.readers` uses it.
_VENDOR_BACKENDS = {
    ".nd2": "nd2",
    ".czi": "czifile",
    ".lif": "readlif",
    ".ome.zarr": "zarr",
    ".zarr": "zarr",
}

#: Cleanroom Layer-B commands that `ext.install()` registers into `executer.COMMANDS`.
#: Named here because `--doctor` must answer the same from a cold process that never
#: called `install()`.
_EXT_COMMANDS = ("Auto Threshold", "Auto Local Threshold")

_RUN_CALL = re.compile(
    r'\brun\s*\(\s*"((?:[^"\\]|\\.)*)"\s*(?:,\s*"((?:[^"\\]|\\.)*)"\s*)?\)'
)
_OPEN_CALL = re.compile(r'\bopen\s*\(\s*"((?:[^"\\]|\\.)*)"')
_OPTION_PATH = re.compile(r'[^\s"=\[\]]+')


def _strip_comments(text: str) -> str:
    """Blank out `//` and `/* */` comments, keeping every byte position and newline.

    Comment interiors become spaces rather than disappearing, so a finding's 1-based
    line number is the line number in the user's own file. `//` inside a double-quoted
    string literal is a path (`"http://..."`, `"C:\\\\x"`), not a comment, so the scan
    tracks string state exactly as the macro tokenizer would.
    """
    out = list(text)
    i, n = 0, len(text)
    in_string: str | None = None
    while i < n:
        ch = text[i]
        if in_string is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_string:
                in_string = None
            i += 1
            continue
        if ch in ('"', "'"):
            in_string = ch
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            out[i] = out[i + 1] = " "
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            if i < n:
                out[i] = " "
                if i + 1 < n:
                    out[i + 1] = " "
                i += 2
            continue
        i += 1
    return "".join(out)


def _line_of(text: str, offset: int) -> int:
    """1-based line number of a character offset."""
    return text.count("\n", 0, offset) + 1


def _match_extension(path: str) -> str | None:
    """Longest known extension that `path` ends with, lowercased, or `None`."""
    low = path.lower()
    known = set(CORE_EXTENSIONS) | set(_VENDOR_BACKENDS) | set(UNSUPPORTED_EXTENSIONS)
    try:
        from pyfiji.ext import readers

        known |= set(readers.OME_TIFF_EXTENSIONS)
        known |= set(readers.BUILTIN_EXTENSIONS)
        known |= set(readers.VENDOR_EXTENSIONS)
    except Exception:                                   # pragma: no cover - readers is core
        pass
    best: str | None = None
    for ext in known:
        if low.endswith(ext) and (best is None or len(ext) > len(best)):
            best = ext
    return best


def _backend_available(ext: str) -> bool:
    module = _VENDOR_BACKENDS.get(ext)
    if module is None:
        return False
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):                   # pragma: no cover - broken install
        return False


def _classify_extension(ext: str | None, path: str) -> tuple[str, str]:
    """Return `(status, message)` for a literal path's extension."""
    if ext is None:
        return (
            "unrecognized",
            f"no file extension recognised in {path!r}; "
            "Fijera dispatches on the extension, so this may fail at run time",
        )
    if ext in _VENDOR_BACKENDS:
        backend = _VENDOR_BACKENDS[ext]
        if _backend_available(ext):
            return (
                "supported",
                f"{ext} is read by pyfiji.ext.readers via the installed {backend!r} package",
            )
        return (
            "needs_extra",
            f"{ext} needs the optional {backend!r} package: "
            'pip install "fijera[formats]"',
        )
    if ext in UNSUPPORTED_EXTENSIONS:
        return (
            "unsupported_format",
            f"{ext} has no Fijera reader and no optional package that adds one "
            "(Fiji reads it through the Bio-Formats Java library)",
        )
    if ext in CORE_EXTENSIONS:
        return ("supported", f"{ext} is read by the core install")
    return (
        "supported",
        f"{ext} is handled by a registered pyfiji.ext.readers extension",
    )


def _lookup_command(label: str):
    """IJ1's command lookup: exact first, then the trailing-space menu-label form.

    `executer.COMMANDS` carries several labels that end in a space (`'AVI... '`,
    `'Macro... '`) because that is how the ij1 menu row spells them, and ij1 looks the
    recorded string up verbatim. A macro written by the recorder therefore carries the
    space too; one written by hand usually does not, so both forms are tried.
    """
    from pyfiji.ij1 import executer

    for key in (label, label + " ", label.strip()):
        if key in executer.COMMANDS:
            return executer.COMMANDS[key], key
    return None, None


def _refusal_reason(label: str, cls) -> str:
    from pyfiji.ij1 import executer

    name = getattr(cls, "__name__", str(cls))
    for table in ("NO_FAITHFUL_FORM", "MECHANISM_GAPS"):
        rows = getattr(executer, table, {})
        for key in (label, label + " ", label.strip()):
            if key in rows:
                return f"{name}: {rows[key]}"
    return name


def _classify_run(label: str, options: str | None) -> tuple[str, str]:
    """Return `(status, message)` for one `run("label"[, "options"])` call."""
    if label in BIOFORMATS_COMMANDS:
        hint = (
            'Bio-Formats is a Fiji Java plugin and is not part of Fijera; replace '
            'run("Bio-Formats Importer", "open=/path/img.nd2 ...") with open("/path/img.nd2")'
        )
        if options:
            ext = None
            for token in _OPTION_PATH.findall(options):
                ext = _match_extension(token)
                if ext is not None:
                    break
            if ext is not None:
                _, detail = _classify_extension(ext, options)
                hint = f"{hint} — {detail}"
        return ("bioformats_plugin", hint)
    if label in FIJI_JAR_PLUGINS:
        return (
            "fiji_jar_plugin",
            f"{label!r} is an external Fiji .jar plugin; Fijera is a pure-Python "
            "reimplementation of bare IJ1 and does not host Java plugins",
        )
    if label in _EXT_COMMANDS:
        return (
            "supported",
            f"{label!r} is a cleanroom Layer-B command registered by pyfiji.ext.install()",
        )
    entry, key = _lookup_command(label)
    if entry is None:
        return (
            "unrecognized",
            f"{label!r} is not a bare-IJ1 command; in Fiji it would come from a plugin "
            "(try --ijpath to point at an ImageJ folder, or --list-plugins)",
        )
    from pyfiji.ij1 import executer

    cls = entry[0] if isinstance(entry, tuple) else entry
    if isinstance(cls, type) and issubclass(cls, executer.REFUSALS):
        return ("refuses", _refusal_reason(key or label, cls))
    return ("supported", f"{key!r} runs here ({getattr(cls, '__name__', cls)})")


def check_macro_text(text: str, *, source: str = "<macro>") -> dict[str, Any]:
    """Statically classify every `run(...)` and literal `open(...)` in one macro.

    Returns `{"source", "findings", "counts", "ok"}`; `ok` is true when nothing in the
    macro is a refusal, an external plugin or an unreadable format.
    """
    stripped = _strip_comments(text)
    findings: list[dict[str, Any]] = []
    for m in _RUN_CALL.finditer(stripped):
        label, options = m.group(1), m.group(2)
        status, message = _classify_run(label, options)
        findings.append({
            "line": _line_of(stripped, m.start()),
            "kind": "run",
            "target": label,
            "options": options,
            "status": status,
            "message": message,
        })
    for m in _OPEN_CALL.finditer(stripped):
        path = m.group(1)
        ext = _match_extension(path)
        status, message = _classify_extension(ext, path)
        findings.append({
            "line": _line_of(stripped, m.start()),
            "kind": "open",
            "target": path,
            "extension": ext,
            "status": status,
            "message": message,
        })
    findings.sort(key=lambda f: (f["line"], f["kind"]))
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    return {
        "source": source,
        "findings": findings,
        "counts": counts,
        "ok": all(f["status"] == "supported" for f in findings),
    }


def check_macro_files(paths: Sequence[str | pathlib.Path]) -> dict[str, Any]:
    """Run `check_macro_text` over each path; unreadable paths become `errors` rows."""
    files: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    counts: dict[str, int] = {}
    for raw in paths:
        p = pathlib.Path(raw)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append({"source": str(raw), "error": str(exc)})
            continue
        report = check_macro_text(text, source=str(p))
        files.append(report)
        for key, value in report["counts"].items():
            counts[key] = counts.get(key, 0) + value
    return {
        "files": files,
        "errors": errors,
        "counts": counts,
        "ok": not errors and all(f["ok"] for f in files),
    }


_STATUS_LABEL = {
    "supported": "OK      ",
    "refuses": "REFUSES ",
    "bioformats_plugin": "BIO-FMT ",
    "fiji_jar_plugin": "PLUGIN  ",
    "unrecognized": "UNKNOWN ",
    "needs_extra": "EXTRA   ",
    "unsupported_format": "NO READER",
}


def format_doctor_text(report: dict[str, Any], *, prog: str = "fijera") -> str:
    """Render `check_macro_files`/`check_macro_text` output as a human report."""
    files = report.get("files")
    if files is None:
        files = [report]
    lines: list[str] = []
    for one in files:
        lines.append(f"{one['source']}:")
        if not one["findings"]:
            lines.append("  (no run() or open() calls found)")
        for f in one["findings"]:
            tag = _STATUS_LABEL.get(f["status"], f["status"].upper())
            lines.append(f"  line {f['line']:>4}  {tag}  {f['kind']}(\"{f['target']}\")")
            lines.append(f"              {f['message']}")
        lines.append("")
    for err in report.get("errors", []):
        lines.append(f"{err['source']}: error: {err['error']}")
    counts = report.get("counts", {})
    if counts:
        summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
        lines.append(f"summary: {summary}")
    else:
        lines.append("summary: nothing to check")
    if report.get("ok"):
        lines.append(f"{prog} --doctor: no compatibility problems found")
    else:
        lines.append(
            f'{prog} --doctor: see the hints above; optional readers come from '
            f'pip install "{prog}[formats]"'
        )
    return "\n".join(lines)
