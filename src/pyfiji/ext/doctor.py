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

import difflib
import importlib.util
import os
import pathlib
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

__all__ = [
    "BIOFORMATS_COMMANDS",
    "CORE_EXTENSIONS",
    "FIJI_JAR_PLUGINS",
    "FIJI_PLUGIN_TO_API",
    "UNSUPPORTED_EXTENSIONS",
    "check_macro_files",
    "check_macro_text",
    "debug_macro_session",
    "format_doctor_text",
    "rewrite_bioformats",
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

#: Suggested `fijera.api` replacements for common external Fiji plugins.
FIJI_PLUGIN_TO_API: dict[str, str] = {
    "TrackMate": "fijera.api.track_spots / detect_spots / link_tracks",
    "StarDist 2D": "fijera.api.segment_nuclei / labels_to_rois",
    "Trainable Weka Segmentation": (
        "fijera.api.train_pixel_classifier / predict_pixel_probabilities / predict_pixel_labels"
    ),
    "3D Manager": "fijera.api.analyze_objects_3d / analyze_morphology_3d / label_objects_3d",
    "Grid/Collection stitching": "fijera.api.stitch_grid",
    "CLIJ2 Macro Extensions": (
        "fijera.api (pure-Python 2D/3D filtering & morphology: "
        "gaussian_filter_3d, median_filter_3d, erode_3d, dilate_3d, deconvolve_rl)"
    ),
    "BigDataViewer": "fijera.api.open_image(..., virtual=True) / to_napari_layer(..., lazy=True)",
    "Labkit": "fijera.api.train_pixel_classifier / predict_pixel_labels / train_object_classifier",
    "Coloc 2": "fijera.api.colocalize / pearson_r / manders_coefficients / costes_threshold",
    "3D Objects Counter": "fijera.api.analyze_objects_3d / label_objects_3d",
    "BoneJ": "fijera.api.trabecular_metrics / local_thickness_3d / anisotropy_mil",
}

#: Extensions ij1's own `Opener` handles plus the formats this project writes or reads
#: without any optional package. Ordered longest-first at match time so `.ome.tif`
#: beats `.tif` and `.nii.gz` beats `.gz`.
CORE_EXTENSIONS = (
    ".ome.tif", ".ome.tiff", ".tif", ".tiff",
    ".svs", ".qptiff", ".lsm",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    ".pgm", ".ppm", ".pbm",
    ".fits", ".dcm", ".dicom", ".avi",
    ".roi", ".zip", ".lut", ".txt", ".csv", ".ijm",
    ".nii.gz", ".nii", ".mrc", ".map", ".nrrd", ".npy", ".npz",
)

#: Proprietary slide/microscope formats with no Fijera reader and no optional package
#: that would add one. Bio-Formats reads these in Fiji; nothing here does.
UNSUPPORTED_EXTENSIONS = (".vsi", ".oir", ".ndpi", ".sld")

#: Optional modules for each vendor extension, in reader preference order.
_VENDOR_BACKENDS = {
    ".nd2": ("nd2",),
    ".czi": ("pylibCZIrw.czi", "czifile"),
    ".lif": ("readlif",),
    ".ims": ("h5py",),
    ".h5": ("h5py",),
}

#: Optional pip extra name for extensions whose backend lives outside `fijera[formats]`.
_VENDOR_EXTRAS = {
    ".ims": "science",
    ".h5": "science",
}

#: OME-Zarr stores have a built-in pure-Python reader and writer (`ext/readers.py`,
#: `ext/zarr_writer.py`), so they never need an extra; the optional `zarr` package only
#: adds external compressors.
_NATIVE_ZARR_EXTENSIONS = (".ome.zarr", ".zarr")

#: Cleanroom Layer-B commands that `ext.install()` registers into `executer.COMMANDS`.
#: Named here because `--doctor` must answer the same from a cold process that never
#: called `install()`.
_EXT_COMMANDS = ("Auto Threshold", "Auto Local Threshold", "OME-TIFF...")

#: Non-Python script engines in `eval("<engine>", ...)` that Fiji hosts via Java/JVM
#: scripting jars and Fijera deliberately does not support.
_UNSUPPORTED_SCRIPT_ENGINES = frozenset({"js", "javascript", "bsh", "beanshell", "script"})

#: Plugin names registered by `pyfiji.ext.scripting.register_python_extensions()`.
_KNOWN_PYTHON_EXT_PLUGINS = frozenset(
    {"PythonExtensions", "Python", "Fijera", "fijera", "PyFiji", "pyfiji", "PythonExtension"}
)

#: Bio-Formats importer commands eligible for `rewrite_bioformats()`.
_BIOFORMATS_IMPORTERS = frozenset(
    {"Bio-Formats Importer", "Bio-Formats Windowless Importer"}
)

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


def _unescape_macro_string(token_text: str) -> str:
    """Decode a quoted ImageJ macro string literal token."""
    inner = token_text[1:-1]
    out: list[str] = []
    i = 0
    n = len(inner)
    while i < n:
        ch = inner[i]
        if ch == "\\" and i + 1 < n:
            nxt = inner[i + 1]
            if nxt == "n":
                out.append("\n")
            elif nxt == "r":
                out.append("\r")
            elif nxt == "t":
                out.append("\t")
            elif nxt in ('"', "'", "\\"):
                out.append(nxt)
            else:
                out.append("\\")
                out.append(nxt)
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _escape_macro_string(text: str) -> str:
    """Escape a string for inclusion inside double quotes in an `.ijm` macro."""
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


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
                    f"{ext} is read by fijera.ext.readers via the installed {package!r} package",
                )
        packages = " or ".join(repr(module.partition(".")[0]) for module in backends)
        extra = _VENDOR_EXTRAS.get(ext, "formats")
        return (
            "needs_extra",
            f"{ext} needs the optional {packages} package: "
            f'pip install "fijera[{extra}]"',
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
        f"{ext} is handled by a registered fijera.ext.readers extension",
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


def _extract_entry_point_labels(ep_name: str, payload: Any, depth: int = 0) -> list[str]:
    """Extract command labels from a loaded `fijera.plugins` / `pyfiji.plugins` payload."""
    if payload is None or depth > 3:
        return []
    from pyfiji.ext import entry_points

    if isinstance(payload, os.PathLike):
        p = pathlib.Path(payload)
        cfg = (p / "pyfiji.config") if p.is_dir() else p
        if cfg.is_file():
            try:
                return _parse_config_labels(cfg.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                return []
        return []
    if isinstance(payload, str):
        stripped = payload.strip()
        if stripped and "\n" not in stripped and "\r" not in stripped:
            cand = pathlib.Path(stripped)
            if cand.is_dir() or cand.is_file():
                return _extract_entry_point_labels(ep_name, cand, depth + 1)
        return _parse_config_labels(payload)
    if isinstance(payload, dict):
        raw_label = payload.get("label")
        if isinstance(raw_label, str) and raw_label:
            label, _, _ = entry_points._split_label_shortcut(raw_label)
            return [] if label == "-" else [label]
        return []
    if entry_points._is_descriptor_tuple(payload):
        label, _, _ = entry_points._split_label_shortcut(payload[1])
        return [] if label == "-" else [label]
    if entry_points._is_plugin_class_or_instance(payload):
        return [ep_name] if ep_name else []
    if callable(payload):
        if ep_name == "register_pyfiji_plugin" or entry_points._wants_menus_arg(payload):
            return []
        try:
            produced = payload()
        except Exception:
            return []
        return _extract_entry_point_labels(ep_name, produced, depth + 1)
    if isinstance(payload, Iterable) and not isinstance(payload, bytes):
        labels: list[str] = []
        for item in payload:
            labels.extend(_extract_entry_point_labels(ep_name, item, depth + 1))
        return labels
    return []


def _discover_entry_point_commands() -> dict[str, str]:
    """Discover installed `fijera.plugins` / `pyfiji.plugins` labels without mutating state."""
    try:
        from pyfiji.ext import entry_points

        eps = entry_points.discover()
    except Exception:
        return {}
    discovered: dict[str, str] = {}
    for ep in eps:
        ep_name = str(getattr(ep, "name", "plugin"))
        try:
            payload = ep.load()
        except Exception:
            continue
        for label in _extract_entry_point_labels(ep_name, payload):
            if label:
                discovered.setdefault(label, ep_name)
    return discovered


def _known_python_ext_functions() -> set[str]:
    """Return function names currently registered via `pyfiji.ext.scripting`."""
    try:
        from pyfiji.ext import scripting
    except Exception:
        return set()
    names = set(getattr(scripting, "_DECORATED_EXTENSIONS", {}).keys())
    active = getattr(scripting, "_ACTIVE_EXTENSION", None)
    if active is not None and hasattr(active, "_funcs"):
        names.update(getattr(active, "_funcs", {}).keys())
    return names


def _is_registered_ij_plugin(name: str) -> bool:
    """True when `name` is already registered in `IJ._plugins` (without mutating)."""
    try:
        from pyfiji.ij1.ij import IJ
    except Exception:
        return False
    plugins = getattr(IJ, "_plugins", None)
    return isinstance(plugins, Mapping) and name in plugins


def _suggest_commands(
    label: str,
    ijpath_commands: Mapping[str, str] | None = None,
    entry_point_commands: Mapping[str, str] | None = None,
) -> list[str]:
    """Return close command name matches using `difflib.get_close_matches`."""
    from pyfiji.ij1 import executer
    from pyfiji.ij1.ij import COMMAND_TABLE

    pool: dict[str, str] = {}
    for raw in executer.COMMANDS:
        cleaned = raw.strip()
        if cleaned:
            pool.setdefault(cleaned.lower(), cleaned)
    for raw in COMMAND_TABLE:
        cleaned = raw.strip()
        if cleaned:
            pool.setdefault(cleaned.lower(), cleaned)
    for raw in _EXT_COMMANDS:
        pool.setdefault(raw.lower(), raw)
    for mapping in (ijpath_commands, entry_point_commands):
        if mapping:
            for raw in mapping:
                cleaned = raw.strip()
                if cleaned:
                    pool.setdefault(cleaned.lower(), cleaned)
    matches = difflib.get_close_matches(label.strip().lower(), list(pool.keys()), n=3, cutoff=0.6)
    return [pool[m] for m in matches]


def _classify_run(
    label: str,
    options: str | None,
    ijpath_commands: Mapping[str, str] | None = None,
    entry_point_commands: Mapping[str, str] | None = None,
) -> tuple[str, str]:
    """Return `(status, message)` for one `run("label"[, "options"])` call."""
    from pyfiji.ij1.ij import IJ

    converted = IJ.convert(label)
    alias_note = f"{label!r} is a legacy alias for {converted!r}; " if converted != label else ""

    for candidate in (label, converted):
        if candidate in BIOFORMATS_COMMANDS:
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
            return ("bioformats_plugin", f"{alias_note}{hint}")

    for candidate in (label, converted):
        if candidate in FIJI_JAR_PLUGINS or candidate in FIJI_PLUGIN_TO_API:
            api_hint = FIJI_PLUGIN_TO_API.get(candidate)
            msg = (
                f"{alias_note}{candidate!r} is an external Fiji .jar plugin; Fijera is a "
                "pure-Python reimplementation of bare IJ1 and does not host Java plugins"
            )
            if api_hint:
                msg = f"{msg} (Python equivalent: {api_hint})"
            return ("fiji_jar_plugin", msg)

    for candidate in (label, converted):
        if candidate in _EXT_COMMANDS:
            return (
                "supported",
                f"{alias_note}{candidate!r} is a cleanroom Layer-B command registered by "
                "fijera.ext.install()",
            )

    entry, key = _lookup_command(converted)
    if entry is None and converted != label:
        entry, key = _lookup_command(label)

    if entry is None:
        for mapping, kind_desc in (
            (entry_point_commands, "installed entry-point plugin"),
            (ijpath_commands, "provided under --ijpath"),
        ):
            if not mapping:
                continue
            for cand in (converted, converted.strip(), label, label.strip()):
                if cand in mapping:
                    return (
                        "supported",
                        f"{alias_note}{cand!r} is {kind_desc} ({mapping[cand]})",
                    )
        suggestions = _suggest_commands(label, ijpath_commands, entry_point_commands)
        msg = (
            f"{alias_note}{label!r} is not a bare-IJ1 command; in Fiji it would come from a "
            "plugin (try --ijpath to point at an ImageJ folder, or --list-plugins)"
        )
        if suggestions:
            quoted = ", ".join(repr(s) for s in suggestions)
            msg = f"{msg}. Did you mean {quoted}?"
        return ("unrecognized", msg)

    from pyfiji.ij1 import executer

    cls = entry[0] if isinstance(entry, tuple) else entry
    if isinstance(cls, type) and issubclass(cls, executer.REFUSALS):
        return ("refuses", f"{alias_note}{_refusal_reason(key or converted, cls)}")
    return ("supported", f"{alias_note}{key!r} runs here ({getattr(cls, '__name__', cls)})")


def _classify_ext_call(
    fn_name: str,
    plugin_name: str | None,
    has_literal_arg: bool,
    ext_state: dict[str, str | None],
    *,
    ijpath_commands: Mapping[str, str] | None = None,
    entry_point_commands: Mapping[str, str] | None = None,
) -> tuple[str, str]:
    """Classify `Ext.install(...)` and `Ext.<fn>(...)` macro extension calls."""
    if fn_name == "install":
        if not has_literal_arg or plugin_name is None:
            ext_state["kind"] = "dynamic"
            ext_state["plugin"] = None
            return ("dynamic", "Ext.install() needs a literal plugin name for preflight")
        ext_state["plugin"] = plugin_name
        if plugin_name in _KNOWN_PYTHON_EXT_PLUGINS:
            ext_state["kind"] = "python"
            return ("supported", f"Ext.install({plugin_name!r}) loads Python macro extensions")
        if plugin_name in BIOFORMATS_COMMANDS:
            ext_state["kind"] = "bioformats"
            return (
                "bioformats_plugin",
                "Bio-Formats Macro Extensions is a Fiji Java plugin; use open(...) or "
                "fijera.api.open_image() / inspect_metadata()",
            )
        if plugin_name in FIJI_JAR_PLUGINS or plugin_name in FIJI_PLUGIN_TO_API:
            ext_state["kind"] = "fiji_jar"
            api_hint = FIJI_PLUGIN_TO_API.get(plugin_name)
            msg = (
                f"{plugin_name!r} is an external Fiji .jar macro extension and is not "
                "hosted by Fijera"
            )
            if api_hint:
                msg = f"{msg} (Python equivalent: {api_hint})"
            return ("fiji_jar_plugin", msg)
        if (
            (ijpath_commands and plugin_name in ijpath_commands)
            or (entry_point_commands and plugin_name in entry_point_commands)
            or _is_registered_ij_plugin(plugin_name)
        ):
            ext_state["kind"] = "registered"
            return ("supported", f"Ext.install({plugin_name!r}) matches a registered plugin")
        ext_state["kind"] = "unrecognized"
        return (
            "unrecognized",
            f"Ext.install({plugin_name!r}) names an unknown MacroExtension plugin; register "
            "Python extensions via fijera.api.register_python_extensions() or pass --ijpath",
        )

    known_py_fns = _known_python_ext_functions()
    installed_kind = ext_state.get("kind")
    installed_plugin = ext_state.get("plugin")
    if installed_kind == "bioformats":
        return (
            "bioformats_plugin",
            f"Ext.{fn_name}() depends on Bio-Formats Macro Extensions; use open(...) or "
            "fijera.api.inspect_metadata() / open_image()",
        )
    if installed_kind == "fiji_jar":
        api_hint = FIJI_PLUGIN_TO_API.get(installed_plugin or "")
        msg = f"Ext.{fn_name}() depends on Fiji .jar extension {installed_plugin!r}"
        if api_hint:
            msg = f"{msg} (Python equivalent: {api_hint})"
        return ("fiji_jar_plugin", msg)
    if installed_kind in ("python", "registered") or fn_name in known_py_fns:
        return (
            "supported",
            f"Ext.{fn_name}() is backed by installed Python/registered macro extensions",
        )
    if installed_kind == "unrecognized":
        return (
            "unrecognized",
            f"Ext.{fn_name}() calls unknown MacroExtension {installed_plugin!r}",
        )
    if installed_kind == "dynamic":
        return (
            "dynamic",
            f"Ext.{fn_name}() depends on a dynamic Ext.install() call",
        )
    return (
        "unrecognized",
        f"Ext.{fn_name}() has no preceding Ext.install(...) in this macro and is not a "
        "registered Python extension (use fijera.api.register_python_extensions)",
    )


def _check_macro_text(
    text: str,
    *,
    source: str = "<macro>",
    ijpath_commands: Mapping[str, str] | None = None,
    entry_point_commands: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    tokens = [m for m in _MACRO_TOKEN.finditer(text) if m.lastgroup != "comment"]
    findings: list[dict[str, Any]] = []
    ext_state: dict[str, str | None] = {"kind": None, "plugin": None}
    line, offset = 1, 0
    for i, token in enumerate(tokens[:-1]):
        kind = token[0]
        if kind == "Ext" and i + 3 < len(tokens):
            if i and tokens[i - 1][0] == ".":
                continue
            if (
                tokens[i + 1][0] == "."
                and tokens[i + 2].lastgroup is None
                and tokens[i + 3][0] == "("
            ):
                line += text.count("\n", offset, token.start())
                offset = token.start()
                fn_name = tokens[i + 2][0]
                ext_args = tokens[i + 4 : i + 8]
                plugin_name = _literal_argument(ext_args, ",)") if fn_name == "install" else None
                has_literal_arg = (
                    fn_name == "install"
                    and len(ext_args) >= 2
                    and ext_args[0].lastgroup == "string"
                    and ext_args[1][0] in ",)"
                )
                status, message = _classify_ext_call(
                    fn_name,
                    plugin_name,
                    has_literal_arg,
                    ext_state,
                    ijpath_commands=ijpath_commands,
                    entry_point_commands=entry_point_commands,
                )
                finding: dict[str, Any] = {
                    "line": line,
                    "kind": "ext",
                    "target": f"Ext.{fn_name}",
                    "status": status,
                    "message": message,
                }
                if fn_name == "install":
                    finding["plugin"] = plugin_name
                findings.append(finding)
            continue

        if kind not in ("run", "open", "eval") or tokens[i + 1][0] != "(":
            continue
        if i and tokens[i - 1][0] == ".":
            continue
        line += text.count("\n", offset, token.start())
        offset = token.start()
        args = tokens[i + 2 : i + 6]

        if kind == "eval":
            engine = _literal_argument(args, ",")
            if engine is None:
                continue
            low_engine = engine.lower()
            if low_engine in _UNSUPPORTED_SCRIPT_ENGINES:
                findings.append(
                    {
                        "line": line,
                        "kind": "eval",
                        "target": engine,
                        "status": "unsupported_script_engine",
                        "message": (
                            f"eval({engine!r}, ...) requires a Java/JVM script engine; "
                            "Fijera runs pure Python — rewrite in Python using `fijera.api` "
                            'or `eval("python", ...)`'
                        ),
                    }
                )
            elif low_engine == "python":
                findings.append(
                    {
                        "line": line,
                        "kind": "eval",
                        "target": engine,
                        "status": "supported",
                        "message": "eval('python', ...) runs native Python 3 in-process",
                    }
                )
            continue

        target = _literal_argument(args, ",)")
        finding = {"line": line, "kind": kind, "target": target}
        if kind == "run":
            has_options = len(args) >= 2 and args[1][0] == ","
            options = _literal_argument(args[2:], ")") if has_options else None
            finding["options"] = options
            dynamic_opts = target is not None and has_options and options is None
            if target is not None:
                status, message = _classify_run(
                    target,
                    options,
                    ijpath_commands=ijpath_commands,
                    entry_point_commands=entry_point_commands,
                )
                if dynamic_opts:
                    finding["dynamic_options"] = True
                    if status == "supported":
                        message = (
                            f"{message} (dynamic options: runtime arguments cannot be "
                            "statically verified)"
                        )
            else:
                status, message = "dynamic", "run() needs a literal command for preflight"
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
        "ok": all(
            f["status"] == "supported" and not f.get("dynamic_options")
            for f in findings
        ),
    }


def check_macro_text(
    text: str,
    *,
    source: str = "<macro>",
    ijpath: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Statically classify `run(...)`, `open(...)`, `eval(...)`, and `Ext.*(...)` calls.

    Returns `{"source", "findings", "counts", "ok"}`. `ok` requires every finding to
    be supported without dynamic options. A dynamic call or dynamic options leaves
    compatibility unverified and makes `ok` false.
    """
    return _check_macro_text(
        text,
        source=source,
        ijpath_commands=_discover_ijpath_commands(ijpath),
        entry_point_commands=_discover_entry_point_commands(),
    )


def check_macro_files(
    paths: Sequence[str | pathlib.Path],
    ijpath: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Run `check_macro_text` over each path; unreadable paths become `errors` rows."""
    ijpath_commands = _discover_ijpath_commands(ijpath)
    entry_point_commands = _discover_entry_point_commands()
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
        report = _check_macro_text(
            text,
            source=str(p),
            ijpath_commands=ijpath_commands,
            entry_point_commands=entry_point_commands,
        )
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
    "unsupported_script_engine": "SCRIPT  ",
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
    extras: set[str] = set()
    for one in files:
        lines.append(f"{one['source']}:")
        if not one["findings"]:
            lines.append("  (no run() or open() calls found)")
        for f in one["findings"]:
            if f["status"] == "needs_extra":
                extras.add(_VENDOR_EXTRAS.get(f["extension"], "formats"))
            tag = _STATUS_LABEL.get(f["status"], f["status"].upper())
            if f["kind"] == "ext":
                call_str = f"{f['target']}(...)"
            else:
                args = "..." if f["target"] is None else f'"{f["target"]}"'
                call_str = f"{f['kind']}({args})"
            lines.append(f"  line {f['line']:>4}  {tag}  {call_str}")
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
        footer = f"{prog} --doctor: see the hints above"
        if extras:
            extra_list = ",".join(sorted(extras))
            footer += f'. To add the optional readers, run pip install "fijera[{extra_list}]"'
        lines.append(footer)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Bio-Formats macro rewriter
# ---------------------------------------------------------------------------

_BIOFORMATS_OPEN_RE = re.compile(
    r'(?:^|\s)open=(?:\[([^\]]+)\]|"([^"]+)"|\'([^\']+)\'|([^\s]+))'
)
_BIOFORMATS_OPEN_PREFIX_RE = re.compile(r'(?:^|\s)open=(.*)$', re.DOTALL)


def _extract_bioformats_open_path(options_token: str) -> str | None:
    """Extract the `open=...` file path from a Bio-Formats options string literal."""
    opts = _unescape_macro_string(options_token)
    m = _BIOFORMATS_OPEN_RE.search(opts)
    if m is None:
        return None
    for group in m.groups():
        if group:
            return group
    return None


def _split_macro_call_args(
    tokens: Sequence[re.Match[str]],
    open_paren_idx: int,
) -> tuple[list[list[re.Match[str]]], int] | None:
    """Split tokens inside `(...)` starting at `open_paren_idx` into top-level argument token lists."""
    args: list[list[re.Match[str]]] = []
    cur: list[re.Match[str]] = []
    depth = 0
    for idx in range(open_paren_idx + 1, len(tokens)):
        tok = tokens[idx]
        text = tok[0]
        if text in ("(", "[", "{"):
            depth += 1
            cur.append(tok)
        elif text in (")", "]", "}"):
            if text == ")" and depth == 0:
                if cur or args:
                    args.append(cur)
                return args, idx
            depth = max(0, depth - 1)
            cur.append(tok)
        elif text == "," and depth == 0:
            args.append(cur)
            cur = []
        else:
            cur.append(tok)
    return None


def _split_top_level_plus(
    opt_tokens: Sequence[re.Match[str]],
) -> list[list[re.Match[str]]]:
    """Split an expression token slice on top-level `+` operators."""
    terms: list[list[re.Match[str]]] = []
    cur: list[re.Match[str]] = []
    depth = 0
    for tok in opt_tokens:
        text = tok[0]
        if text in ("(", "[", "{"):
            depth += 1
            cur.append(tok)
        elif text in (")", "]", "}"):
            depth = max(0, depth - 1)
            cur.append(tok)
        elif text == "+" and depth == 0:
            if cur:
                terms.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        terms.append(cur)
    return terms


def _extract_bioformats_dynamic_expr(
    macro_text: str,
    opt_tokens: Sequence[re.Match[str]],
) -> tuple[str, bool] | None:
    """Extract a literal path or dynamic `+`-concatenated path expression from Bio-Formats options.

    Returns `(path_or_expr, is_dynamic)` where `is_dynamic=False` means `path_or_expr` is
    a decoded literal path (to be quoted in `open("...")`) and `is_dynamic=True` means
    `path_or_expr` is a ready-to-emit IJ1 macro expression (for `open(<expr>)`).
    Returns `None` for opaque expressions without a recognizable `open=` literal prefix.
    """
    if not opt_tokens:
        return None
    if len(opt_tokens) == 1 and opt_tokens[0].lastgroup == "string":
        lit = _extract_bioformats_open_path(opt_tokens[0][0])
        return (lit, False) if lit else None

    terms = _split_top_level_plus(opt_tokens)
    if not terms:
        return None

    def _quote_lit(val: str) -> str:
        return f'"{_escape_macro_string(val)}"'

    for t_idx, term in enumerate(terms):
        if len(term) != 1 or term[0].lastgroup != "string":
            continue
        decoded = _unescape_macro_string(term[0][0])
        # Check if this single string term already contains a complete `open=...` literal
        m_full = _BIOFORMATS_OPEN_RE.search(decoded)
        m_pref = _BIOFORMATS_OPEN_PREFIX_RE.search(decoded)
        if m_pref is None:
            continue
        after_eq = m_pref.group(1)

        # Bracketed form: `open=[` + ... + `] ...`
        if after_eq.startswith("["):
            rest = after_eq[1:]
            close_pos = rest.find("]")
            if close_pos != -1:
                lit_path = rest[:close_pos]
                return (lit_path, False) if lit_path else None
            parts: list[str] = []
            if rest:
                parts.append(_quote_lit(rest))
            closed = False
            for nxt in terms[t_idx + 1 :]:
                if len(nxt) == 1 and nxt[0].lastgroup == "string":
                    nxt_dec = _unescape_macro_string(nxt[0][0])
                    cpos = nxt_dec.find("]")
                    if cpos != -1:
                        before_close = nxt_dec[:cpos]
                        if before_close:
                            parts.append(_quote_lit(before_close))
                        closed = True
                        break
                    if nxt_dec:
                        parts.append(_quote_lit(nxt_dec))
                else:
                    expr_src = macro_text[nxt[0].start() : nxt[-1].end()].strip()
                    if expr_src:
                        parts.append(expr_src)
            if not parts:
                return None
            if not closed and len(parts) == 1 and parts[0].startswith('"'):
                return None
            return " + ".join(parts), True

        # Quoted form inside options string: `open="` or `open='`
        if after_eq.startswith(('"', "'")):
            qch = after_eq[0]
            rest = after_eq[1:]
            close_pos = rest.find(qch)
            if close_pos != -1:
                lit_path = rest[:close_pos]
                return (lit_path, False) if lit_path else None
            parts = []
            if rest:
                parts.append(_quote_lit(rest))
            for nxt in terms[t_idx + 1 :]:
                if len(nxt) == 1 and nxt[0].lastgroup == "string":
                    nxt_dec = _unescape_macro_string(nxt[0][0])
                    cpos = nxt_dec.find(qch)
                    if cpos != -1:
                        before_close = nxt_dec[:cpos]
                        if before_close:
                            parts.append(_quote_lit(before_close))
                        break
                    if nxt_dec:
                        parts.append(_quote_lit(nxt_dec))
                else:
                    expr_src = macro_text[nxt[0].start() : nxt[-1].end()].strip()
                    if expr_src:
                        parts.append(expr_src)
            return (" + ".join(parts), True) if parts else None

        # Unbracketed form: `open=` + expr (+ `" autoscale..."`)
        # If there is whitespace inside `after_eq`, the path ended inside this literal term.
        ws_m = re.search(r"\s", after_eq)
        if ws_m is not None:
            if m_full is not None:
                for grp in m_full.groups():
                    if grp:
                        return grp, False
            return None

        parts = []
        if after_eq:
            parts.append(_quote_lit(after_eq))
        for nxt in terms[t_idx + 1 :]:
            if len(nxt) == 1 and nxt[0].lastgroup == "string":
                nxt_dec = _unescape_macro_string(nxt[0][0])
                nxt_ws = re.search(r"\s", nxt_dec)
                if nxt_ws is not None:
                    before_ws = nxt_dec[: nxt_ws.start()]
                    if before_ws:
                        parts.append(_quote_lit(before_ws))
                    break
                if nxt_dec:
                    parts.append(_quote_lit(nxt_dec))
            else:
                expr_src = macro_text[nxt[0].start() : nxt[-1].end()].strip()
                if expr_src:
                    parts.append(expr_src)
        return (" + ".join(parts), True) if parts else None

    return None


def rewrite_bioformats(macro_text: str) -> tuple[str, list[dict[str, Any]]]:
    """Rewrite literal and dynamic concatenated `Bio-Formats [Windowless] Importer` calls into `open(...)`.

    Handles both static string options (`"open=/path/a.nd2 autoscale"` -> `open("/path/a.nd2");`)
    and dynamic concatenated path expressions (`"open=[" + dir + file + "] ..."` -> `open(dir + file);`,
    `"open=" + path + " autoscale"` -> `open(path);`), while leaving comments, non-call string
    literals, and truly opaque expressions without an `open=` prefix (such as
    `run("Bio-Formats Importer", optsVar);`) untouched.

    Returns `(rewritten_text, changes)` where each change entry records `line`, `command`,
    `path`, `dynamic`, `original`, and `replacement`.
    """
    tokens = [m for m in _MACRO_TOKEN.finditer(macro_text) if m.lastgroup != "comment"]
    replacements: list[tuple[int, int, str]] = []
    changes: list[dict[str, Any]] = []
    line, offset = 1, 0

    for i, token in enumerate(tokens[:-1]):
        if token[0] != "run" or tokens[i + 1][0] != "(":
            continue
        if i and tokens[i - 1][0] == ".":
            continue
        line += macro_text.count("\n", offset, token.start())
        offset = token.start()

        split = _split_macro_call_args(tokens, i + 1)
        if split is None:
            continue
        call_args, close_idx = split
        if len(call_args) != 2 or len(call_args[0]) != 1 or call_args[0][0].lastgroup != "string":
            continue
        cmd = _unescape_macro_string(call_args[0][0][0])
        if cmd not in _BIOFORMATS_IMPORTERS:
            continue

        extracted = _extract_bioformats_dynamic_expr(macro_text, call_args[1])
        if extracted is None:
            continue
        path_val, is_dynamic = extracted

        span_start = token.start()
        has_semi = close_idx + 1 < len(tokens) and tokens[close_idx + 1][0] == ";"
        span_end = tokens[close_idx + 1].end() if has_semi else tokens[close_idx].end()
        if is_dynamic:
            new_stmt = f"open({path_val})" + (";" if has_semi else "")
        else:
            escaped = _escape_macro_string(path_val)
            new_stmt = f'open("{escaped}")' + (";" if has_semi else "")
        replacements.append((span_start, span_end, new_stmt))
        changes.append(
            {
                "line": line,
                "command": cmd,
                "path": path_val,
                "dynamic": is_dynamic,
                "original": macro_text[span_start:span_end],
                "replacement": new_stmt,
            }
        )

    if not replacements:
        return macro_text, []

    chunks: list[str] = []
    cursor = 0
    for start, end, new_stmt in replacements:
        chunks.append(macro_text[cursor:start])
        chunks.append(new_stmt)
        cursor = end
    chunks.append(macro_text[cursor:])
    return "".join(chunks), changes


# ---------------------------------------------------------------------------
# Headless MacroDebugger session runner
# ---------------------------------------------------------------------------


def _json_safe(value: Any) -> Any:
    """Convert nested values to JSON-safe Python primitives."""
    if isinstance(value, (str, bool, int)) or value is None:
        return value
    if isinstance(value, float):
        return value
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if isinstance(value, tuple):
        return [_json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    return repr(value)


def _resolve_macro_source(code_or_path: str | os.PathLike[str]) -> tuple[str, str | None]:
    """Return `(macro_code, resolved_file_path)` from inline code or `.ijm` path."""
    from pyfiji.ij1 import editor

    if isinstance(code_or_path, os.PathLike):
        p = pathlib.Path(code_or_path)
        if not p.is_file():
            raise FileNotFoundError(f"Macro file not found: {p}")
        text = p.read_text(encoding="utf-8", errors="replace")
        if "#include " in text or "// include " in text:
            text = editor.do_include(text, base_dir=str(p.parent))
        return text, str(p)

    text = str(code_or_path)
    if "\n" not in text and "\r" not in text:
        p = pathlib.Path(text)
        if p.is_file():
            src = p.read_text(encoding="utf-8", errors="replace")
            if "#include " in src or "// include " in src:
                src = editor.do_include(src, base_dir=str(p.parent))
            return src, str(p)
        if text.strip().lower().endswith(".ijm"):
            raise FileNotFoundError(f"Macro file not found: {text}")
    return text, None


def debug_macro_session(
    code_or_path: str | os.PathLike[str],
    arg: str = "",
    *,
    mode: str | int = "trace",
    breakpoints: Iterable[int] | None = None,
    watch: Iterable[str] | None = None,
    commands: Iterable[Any] | None = None,
    step_callback: Callable[..., Any] | None = None,
    max_steps: int | None = None,
) -> dict[str, Any]:
    """Run a headless `MacroDebugger` session over inline macro code or a `.ijm` file.

    Returns a JSON-serializable summary dict:
    `{"ok", "return_value", "events", "lines_visited", "final_variables", "logs", "error"}`.
    """
    from pyfiji.ij1 import macro as macro_module
    from pyfiji.ij1.debugger import MacroDebugger, resolve_debug_mode
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
    from pyfiji.ij1.macro_runner import Macro_Runner
    from pyfiji.ij1.shortfall import NotTranscribed

    code, file_path = _resolve_macro_source(code_or_path)
    resolved_mode = resolve_debug_mode(mode)

    prev_batch = macro_module.batch_mode
    prev_instance = Interpreter.instance
    prev_file_path = Macro_Runner.file_path
    prev_last_error = IJ.last_error_message
    log_start = len(IJ.logs)

    macro_module.batch_mode = True
    IJ.last_error_message = None
    if file_path is not None:
        Macro_Runner.file_path = file_path

    dbg = MacroDebugger(
        mode=resolved_mode,
        step_callback=step_callback,
        commands=commands,
        breakpoints=breakpoints,
        watch=watch,
        max_steps=max_steps,
    )
    interp = Interpreter()
    interp.set_debugger(dbg)
    interp.set_debug_mode(resolved_mode)

    return_value: str | None = None
    error: str | None = None
    ok = False

    raw_arg: Any = arg
    try:
        return_value = interp.run_with_argument(code, "" if raw_arg is None else str(raw_arg))
    except MacroError as exc:
        error = exc.detail()
        ok = False
    except MacroCanceled:
        error = IJ.last_error_message or "Macro canceled"
        ok = False
    except NotTranscribed as exc:
        error = str(exc)
        ok = False
    else:
        if dbg.max_steps_reached:
            error = f"Stopped after reaching max_steps={max_steps}"
            ok = False
        elif dbg.aborted:
            error = "Macro aborted"
            ok = False
        elif IJ.last_error_message:
            error = IJ.last_error_message
            ok = False
        else:
            dbg.finish()
            ok = True
    finally:
        logs = list(IJ.logs[log_start:])
        macro_module.batch_mode = prev_batch
        Interpreter.instance = prev_instance
        Macro_Runner.file_path = prev_file_path
        IJ.last_error_message = prev_last_error

    clean_events = [
        {
            "line": int(ev["line"]),
            "mode": int(ev["mode"]),
            "variables": [
                {
                    "name": v["name"],
                    "value": _json_safe(v["value"]),
                    "type": v["type"],
                    "global": bool(v.get("global", False)),
                }
                for v in ev.get("variables", [])
            ],
            "watches": _json_safe(ev.get("watches", {})),
            "breakpoint": bool(ev.get("breakpoint", False)),
        }
        for ev in dbg.events
    ]
    final_variables = [
        {
            "name": v["name"],
            "value": _json_safe(v["value"]),
            "type": v["type"],
            "global": bool(v.get("global", False)),
        }
        for v in dbg.get_variables(interp)
    ]
    return {
        "ok": ok,
        "return_value": return_value,
        "events": clean_events,
        "lines_visited": list(dbg.lines_visited),
        "final_variables": final_variables,
        "logs": logs,
        "error": error,
    }
