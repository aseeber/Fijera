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
    "rewrite_bioformats_detailed",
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
    ".lif": "lif-gpl",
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
    """Use the interpreter's tokenizer, including its octal escape width rules."""
    from pyfiji.ij1.java_stream_tokenizer import StreamTokenizer

    tokenizer = StreamTokenizer(token_text)
    tokenizer.next_token()
    assert tokenizer.sval is not None
    return tokenizer.sval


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
        note = " (GPLv3, opt-in)" if extra == "lif-gpl" else ""
        return (
            "needs_extra",
            f"{ext} needs the optional {packages} package{note}: "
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
                "Bio-Formats is a Fiji Java plugin. For path-only imports use open(...). "
                "Check importer options with --doctor MACRO.ijm --rewrite-bioformats."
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
            note = " (includes GPLv3 readlif)" if "lif-gpl" in extras else ""
            footer += f'. To add the optional readers{note}, run pip install "fijera[{extra_list}]"'
        lines.append(footer)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Bio-Formats macro rewriter
# ---------------------------------------------------------------------------

# Consume every nonblank token. An unmatched quote/bracket or junk after a
# delimited path must fall through to the unknown-option case.
_BIOFORMATS_OPTION = re.compile(
    r"""open=(?:\[(?P<bracketed>[^\]]+)\]|"([^"]+)"|'([^']+)'|(?P<bare>[^\s\["']\S*))(?=\s|$)"""
    r"|view=(?:Standard ImageJ|\[Standard ImageJ\])(?=\s|$)|\S+"
)
_SAFE_BIOFORMATS_OPTIONS = frozenset({
    "autoscale", "roimanager", "windowless", "quiet",
    "color_mode=Default", "color_mode=Composite", "color_mode=Grayscale",
    "view=Hyperstack", "view=Standard ImageJ", "view=[Standard ImageJ]",
    "stack_order=XYCZT", "stack_order=Default",
})


def _parse_bioformats_options(options: str) -> tuple[str | None, str | None, list[str]]:
    """Recognize exactly one path and collect all unapproved options in source order."""
    path = None
    path_kind = None
    unsafe = []
    for match in _BIOFORMATS_OPTION.finditer(options):
        if match.lastindex and path is None and match[match.lastindex].strip():
            path = match[match.lastindex]
            path_kind = match.lastgroup
        elif match[0] not in _SAFE_BIOFORMATS_OPTIONS:
            unsafe.append(match[0])
    return path, path_kind, unsafe


def _extract_bioformats_open_path(options_token: str) -> str | None:
    """Allow the pipeline converter to promote only safe literal imports."""
    path, _, unsafe = _parse_bioformats_options(_unescape_macro_string(options_token))
    return None if unsafe else path


def _split_macro_call_args(
    tokens: Sequence[re.Match[str]],
    open_paren_idx: int,
) -> tuple[list[list[re.Match[str]]], int | None]:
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
    # Keep the command available for diagnostics even without a closing paren.
    args.append(cur)
    return args, None


def _bioformats_importer_command(
    macro_text: str, tokens: Sequence[re.Match[str]],
) -> str | None:
    """Identify literal importers and computed commands that may name one."""
    literals = "".join(_unescape_macro_string(t[0]) for t in tokens if t.lastgroup == "string")
    if "Bio-Formats" not in literals:
        return None
    # Fold literal concatenations for identification only. Other Bio-Formats
    # commands (e.g. the exporter) are outside the importer's rewrite scope.
    if len(tokens) % 2 and all(
        t[0] == "+" if i % 2 else t.lastgroup == "string" for i, t in enumerate(tokens)
    ):
        return literals if literals in _BIOFORMATS_IMPORTERS else None
    return macro_text[tokens[0].start() : tokens[-1].end()]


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
            terms.append(cur)
            cur = []
        else:
            cur.append(tok)
    terms.append(cur)
    return terms


def _is_bioformats_path_term(term: Sequence[re.Match[str]]) -> bool:
    """Accept a variable, a simple array lookup, or a directory lookup."""
    if not term[0][0].isidentifier():
        return False
    if len(term) == 1:
        return True
    if len(term) != 4:
        return False
    if term[1][0] == "[" and term[3][0] == "]":
        return term[2][0].isidentifier() or term[2][0].isdecimal()
    return (
        term[0][0] == "getDirectory" and term[1][0] == "("
        and term[2].lastgroup == "string" and term[3][0] == ")"
    )


def _extract_bioformats_dynamic_expr(
    macro_text: str,
    opt_tokens: Sequence[re.Match[str]],
) -> tuple[str | None, bool, list[str]]:
    """Validate the full options expression and recover a literal path or IJ1 expression.

    Substitute a non-whitespace marker for each variable term so the same parser
    checks literal and concatenated options. Only the path may contain markers.
    """
    marker = "\0"
    literals: list[str] = []
    expressions: list[str] = []
    for term in _split_top_level_plus(opt_tokens):
        if not term:
            return None, False, ["empty expression"]
        if len(term) == 1 and term[0].lastgroup == "string":
            literal = _unescape_macro_string(term[0][0])
            if marker in literal:
                return None, False, ["invalid NUL in options"]
            literals.append(literal)
        else:
            source = macro_text[term[0].start() : term[-1].end()]
            if not _is_bioformats_path_term(term):
                return None, False, [source]
            expressions.append(source)
            literals.append(marker)

    path, path_kind, unsafe = _parse_bioformats_options("".join(literals))
    if any(marker in option for option in unsafe):
        # Show the actual expression when an option depends on a runtime value.
        return None, False, [macro_text[opt_tokens[0].start() : opt_tokens[-1].end()]]
    if unsafe or path is None or path.count(marker) != len(expressions):
        return None, False, unsafe
    if not expressions:
        return path, False, []

    # A second variable can supply options regardless of how either is named.
    # Require brackets for compound paths, except for a single dynamic stem
    # followed by a literal file extension.
    if path_kind != "bracketed":
        single_variable = path == marker and expressions[0].isidentifier()
        has_extension = len(expressions) == 1 and re.search(r"\.[a-zA-Z0-9]+$", path)
        if path_kind != "bare" or not (single_variable or has_extension):
            return None, False, [expressions[-1]]

    parts = []
    for i, literal in enumerate(path.split(marker)):
        if i:
            parts.append(expressions[i - 1])
        if literal:
            parts.append(f'"{_escape_macro_string(literal)}"')
    return " + ".join(parts), True, []


def rewrite_bioformats(macro_text: str) -> tuple[str, list[dict[str, Any]]]:
    """Rewrite safe Bio-Formats imports, leaving all other calls verbatim."""
    rewritten, changes, _ = rewrite_bioformats_detailed(macro_text)
    return rewritten, changes


def rewrite_bioformats_detailed(
    macro_text: str,
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Return rewritten macro text, proposed changes, and skipped importer calls.

    Only a single `open=` path and explicitly supported options can become
    `open(...)`. Both lists include the source line, command and original call.
    """
    tokens = [m for m in _MACRO_TOKEN.finditer(macro_text) if m.lastgroup != "comment"]
    replacements: list[tuple[int, int, str]] = []
    changes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    line, offset = 1, 0
    next_token = 0

    for i, token in enumerate(tokens[:-2]):
        if i < next_token or token[0] != "run" or tokens[i + 1][0] != "(":
            continue
        if i and tokens[i - 1][0] == ".":
            continue
        call_args, close_idx = _split_macro_call_args(tokens, i + 1)
        if not call_args:
            continue
        cmd = _bioformats_importer_command(macro_text, call_args[0])
        if cmd is None:
            continue
        line += macro_text.count("\n", offset, token.start())
        offset = token.start()

        if close_idx is None:
            skipped.append({
                "line": line, "command": cmd, "original": macro_text[token.start():],
                "unsafe_options": [], "reason": "unterminated importer call",
            })
            break
        # A skipped call must stay verbatim even if it contains another run().
        next_token = close_idx + 1
        span_start = token.start()
        span_end = tokens[close_idx].end()
        has_semi = macro_text.startswith(";", span_end)
        if has_semi:
            span_end += 1
        call = {"line": line, "command": cmd, "original": macro_text[span_start:span_end]}
        if len(call_args[0]) != 1:
            skipped.append({**call, "unsafe_options": [], "reason": "computed importer command"})
            continue
        if len(call_args) != 2:
            skipped.append({
                **call, "unsafe_options": [], "reason": "expected one options argument with open=",
            })
            continue
        path_val, is_dynamic, unsafe = _extract_bioformats_dynamic_expr(macro_text, call_args[1])
        if path_val is None:
            reason = "unsafe or unknown importer options" if unsafe else "missing open= path"
            skipped.append({**call, "unsafe_options": unsafe, "reason": reason})
            continue
        argument = path_val if is_dynamic else f'"{_escape_macro_string(path_val)}"'
        new_stmt = f"open({argument})" + (";" if has_semi else "")
        replacements.append((span_start, span_end, new_stmt))
        changes.append(
            {
                **call,
                "path": path_val,
                "dynamic": is_dynamic,
                "replacement": new_stmt,
            }
        )

    if not replacements:
        return macro_text, [], skipped

    chunks: list[str] = []
    cursor = 0
    for start, end, new_stmt in replacements:
        chunks.append(macro_text[cursor:start])
        chunks.append(new_stmt)
        cursor = end
    chunks.append(macro_text[cursor:])
    return "".join(chunks), changes, skipped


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
