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
import os
import pathlib
import re
from collections.abc import Mapping, Sequence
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

#: Optional modules for each vendor extension, in reader preference order.
_VENDOR_BACKENDS = {
    ".nd2": ("nd2",),
    ".czi": ("pylibCZIrw.czi", "czifile"),
    ".lif": ("readlif",),
}

#: OME-Zarr stores have a built-in pure-Python reader and writer (`ext/readers.py`,
#: `ext/zarr_writer.py`), so they never need an extra; the optional `zarr` package only
#: adds external compressors.
_NATIVE_ZARR_EXTENSIONS = (".ome.zarr", ".zarr")

#: Cleanroom Layer-B commands that `ext.install()` registers into `executer.COMMANDS`.
#: Named here because `--doctor` must answer the same from a cold process that never
#: called `install()`.
_EXT_COMMANDS = ("Auto Threshold", "Auto Local Threshold")

#: Consume comments and strings as whole tokens before looking for call names.
_MACRO_TOKEN = re.compile(
    r'(?P<comment>//[^\n]*|/\*.*?(?:\*/|\Z))'
    r'''|(?P<string>"(?:[^"\\\n]|\\[^\n])*"|'(?:[^'\\\n]|\\[^\n])*')'''
    r'''|["'][^\n]*|\w+|[^\s]''',
    re.DOTALL,
)
_OPTION_PATH = re.compile(r'[^\s"=\[\]]+')


def _literal_argument(tokens: Sequence[re.Match[str]], delimiters: str) -> str | None:
    """Return the argument's source spelling when it is a single string token."""
    if len(tokens) >= 2 and tokens[0].lastgroup == "string" and tokens[1][0] in delimiters:
        return tokens[0][0][1:-1]
    return None


def _match_extension(path: str) -> str | None:
    """Longest known extension that `path` ends with, lowercased, or `None`."""
    low = path.lower()
    known = (
        set(CORE_EXTENSIONS)
        | set(_VENDOR_BACKENDS)
        | set(_NATIVE_ZARR_EXTENSIONS)
        | set(UNSUPPORTED_EXTENSIONS)
    )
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


def _backend_available(ext: str, module: str) -> bool:
    try:
        if ext == ".czi":
            # Match open_czi's import test, including a missing native dependency.
            importlib.import_module(module)
            return True
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _classify_extension(ext: str | None, path: str) -> tuple[str, str]:
    """Return `(status, message)` for a literal path's extension."""
    if ext is None:
        return (
            "unrecognized",
            f"no file extension recognised in {path!r}; "
            "Fijera dispatches on the extension, so this may fail at run time",
        )
    if ext in _NATIVE_ZARR_EXTENSIONS:
        return (
            "supported",
            f"{ext} is read and written by the built-in pure-Python OME-Zarr "
            "reader/writer for supported codecs (optional 'zarr' package adds "
            "extra external compressors)",
        )
    if backends := _VENDOR_BACKENDS.get(ext):
        for module in backends:
            if _backend_available(ext, module):
                package = module.partition(".")[0]
                return (
                    "supported",
                    f"{ext} is read by pyfiji.ext.readers via the installed {package!r} package",
                )
        packages = " or ".join(repr(module.partition(".")[0]) for module in backends)
        return (
            "needs_extra",
            f"{ext} needs the optional {packages} package: "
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


def _is_non_function_shortcut(token: str) -> bool:
    """True when `token` matches a non-function-key `[x]` shortcut stripped by IJ1."""
    if len(token) == 2 and token[0] == "N":
        return token[1] in "0123456789/*-+."
    if len(token) != 1:
        return False
    ch = token[0]
    return ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9")


def _parse_config_labels(text: str) -> list[str]:
    """Extract quoted menu command labels from `pyfiji.config` / `plugins.config` text."""
    labels: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r")
        if len(line) < 3 or line.startswith("#"):
            continue
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        first_quote = s.find('"')
        if first_quote == -1:
            continue
        rest = s[first_quote:]
        if rest.startswith('"-"'):
            continue
        close_quote = rest.find('"', 1)
        if close_quote <= 1:
            continue
        if not rest[close_quote + 1 :].lstrip().startswith(","):
            continue
        label = rest[1:close_quote]
        if label == "-":
            continue
        if label.endswith("]"):
            open_bracket = label.rfind("[")
            if open_bracket > 0 and _is_non_function_shortcut(label[open_bracket + 1 : -1]):
                label = label[:open_bracket]
        if label:
            labels.append(label)
    return labels


def _discover_ijpath_commands(
    ijpath: str | os.PathLike[str] | None,
) -> dict[str, str]:
    """Scan `<ijpath>/plugins` and `<ijpath>/macros` on disk for plugin/script commands.

    Never imports `PySide6`, calls `prefs`, or mutates `executer.COMMANDS`.
    """
    if not ijpath:
        return {}
    base = pathlib.Path(ijpath)
    if not base.is_dir():
        return {}
    plugins_dir = base if base.name == "plugins" else base / "plugins"
    macros_dir = (base.parent / "macros") if base.name == "plugins" else (base / "macros")
    commands: dict[str, str] = {}
    if plugins_dir.is_dir():
        for cfg_name in ("pyfiji.config", "plugins.config"):
            try:
                cfg_paths = sorted(plugins_dir.rglob(cfg_name))
            except OSError:
                cfg_paths = []
            for cfg_path in cfg_paths:
                if not cfg_path.is_file():
                    continue
                try:
                    text = cfg_path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                try:
                    rel = cfg_path.relative_to(base).as_posix()
                except ValueError:
                    rel = str(cfg_path)
                for label in _parse_config_labels(text):
                    commands.setdefault(label, rel)
    for folder in (plugins_dir, macros_dir):
        if not folder.is_dir():
            continue
        try:
            file_paths = sorted(folder.rglob("*"))
        except OSError:
            continue
        for file_path in file_paths:
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in (".ijm", ".py"):
                continue
            if file_path.name == "__init__.py":
                continue
            try:
                rel = file_path.relative_to(base).as_posix()
            except ValueError:
                rel = str(file_path)
            cmd_name = file_path.stem.replace("_", " ").strip()
            if cmd_name:
                commands.setdefault(cmd_name, rel)
            commands.setdefault(file_path.name, rel)
    return commands


def _classify_run(
    label: str,
    options: str | None,
    ijpath_commands: Mapping[str, str] | None = None,
) -> tuple[str, str]:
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
        if ijpath_commands:
            for ij_key in (label, label.strip()):
                if ij_key in ijpath_commands:
                    return (
                        "supported",
                        f"{ij_key!r} is provided under --ijpath ({ijpath_commands[ij_key]})",
                    )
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


def _check_macro_text(
    text: str,
    *,
    source: str = "<macro>",
    ijpath_commands: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    tokens = [m for m in _MACRO_TOKEN.finditer(text) if m.lastgroup != "comment"]
    findings: list[dict[str, Any]] = []
    line, offset = 1, 0
    for i, token in enumerate(tokens[:-1]):
        kind = token[0]
        if kind not in ("run", "open") or tokens[i + 1][0] != "(":
            continue
        if i and tokens[i - 1][0] == ".":
            continue
        line += text.count("\n", offset, token.start())
        offset = token.start()
        args = tokens[i + 2:i + 6]
        target = _literal_argument(args, ",)")
        finding = {"line": line, "kind": kind, "target": target}
        if kind == "run":
            has_options = len(args) >= 2 and args[1][0] == ","
            options = _literal_argument(args[2:], ")") if has_options else None
            finding["options"] = options
            if target is not None and (not has_options or options is not None):
                status, message = _classify_run(target, options, ijpath_commands)
            else:
                status, message = "dynamic", "run() needs a literal command and options for preflight"
        else:
            ext = _match_extension(target) if target is not None else None
            finding["extension"] = ext
            if target is not None:
                status, message = _classify_extension(ext, target)
            else:
                status, message = "dynamic", "open() needs a literal path for preflight"
        findings.append(dict(finding, status=status, message=message))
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


def check_macro_text(
    text: str,
    *,
    source: str = "<macro>",
    ijpath: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Statically classify `run(...)` and `open(...)` calls in one macro.

    Returns `{"source", "findings", "counts", "ok"}`. `ok` requires every finding to
    be supported. A dynamic call leaves compatibility unverified and makes `ok` false.
    """
    return _check_macro_text(
        text,
        source=source,
        ijpath_commands=_discover_ijpath_commands(ijpath),
    )


def check_macro_files(
    paths: Sequence[str | pathlib.Path],
    ijpath: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Run `check_macro_text` over each path; unreadable paths become `errors` rows."""
    ijpath_commands = _discover_ijpath_commands(ijpath)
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
        report = _check_macro_text(text, source=str(p), ijpath_commands=ijpath_commands)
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
    "dynamic": "DYNAMIC ",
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
            args = "..." if f["target"] is None else f'"{f["target"]}"'
            lines.append(f"  line {f['line']:>4}  {tag}  {f['kind']}({args})")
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
